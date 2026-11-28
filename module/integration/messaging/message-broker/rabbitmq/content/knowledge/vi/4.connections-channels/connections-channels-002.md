# Vòng đời connection, channel và tài nguyên cần đóng trong RabbitMQ

## 1. Mục tiêu bài học

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, việc publisher gửi được một message hoặc consumer đọc được một message mới chỉ là một phần của vấn đề. Ứng dụng còn phải quản lý **connection**, **channel** và **consumer** trong suốt thời gian chạy, phát hiện lỗi mạng, dừng xử lý an toàn và giải phóng tài nguyên đúng thời điểm.

Bài thuộc chương **Kết nối và channel** của module RabbitMQ. Kiến thức này là nền tảng cho việc sử dụng Java Client hoặc Spring AMQP, đồng thời ảnh hưởng trực tiếp đến publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành broker theo cụm.

Sau bài học, bạn có thể:

1. Giải thích quan hệ giữa TCP connection, AMQP channel và consumer.
2. Mô tả vòng đời mở, sử dụng, gặp lỗi, phục hồi và đóng của connection và channel.
3. Xác định tài nguyên nào ứng dụng phải đóng, tài nguyên nào framework quản lý và tài nguyên nào tồn tại độc lập ở broker.
4. Phân biệt đóng channel với đóng connection và hủy đăng ký consumer.
5. Viết mã Java Client có giải phóng tài nguyên; sử dụng Spring AMQP đúng trách nhiệm sở hữu.
6. Phân tích hậu quả của việc đóng channel khi publisher confirm hoặc consumer acknowledgement còn dang dở.
7. Nhận diện rò rỉ connection/channel qua Management UI và lệnh quản trị.

## 2. Hiểu đúng ba tầng tài nguyên

Một ứng dụng AMQP 0-9-1 giao tiếp với RabbitMQ qua cấu trúc phân tầng:

~~~mermaid
flowchart LR
    subgraph APP["Ứng dụng Java"]
      P["Publisher"]
      C["Consumer"]
      CF["ConnectionFactory"]
      CH1["Channel #1<br/>publish"]
      CH2["Channel #2<br/>consume"]
      CH3["Channel #3<br/>publish khác"]
      CON["AMQP Connection<br/>TCP socket"]
      CF --> CON
      P --> CH1
      P --> CH3
      C --> CH2
      CH1 --> CON
      CH2 --> CON
      CH3 --> CON
    end
    CON <-->|"TCP / AMQP 0-9-1"| B["RabbitMQ Broker"]
~~~

- **Connection:** Kết nối AMQP chạy trên một TCP connection (hoặc TLS trên TCP khi được cấu hình). Connection mang thông tin xác thực, virtual host, heartbeat và các tham số được thương lượng với broker.
- **Channel:** Luồng giao tiếp logic được **multiplex** bên trong một connection. Mỗi channel có số định danh trong phạm vi connection, có trạng thái riêng và có thể gửi/nhận các phương thức AMQP.
- **Consumer:** Đăng ký nhận message từ queue **trên một channel**. Một channel có thể có nhiều consumer theo giao thức; listener container thường quản lý channel và consumer cho ứng dụng.
- **Queue, exchange, binding:** Tài nguyên **trên broker**, dùng để lưu trữ hoặc định tuyến message; không phải đối tượng socket phải `close()` sau mỗi thao tác.
- **ConnectionFactory:** Đối tượng phía client dùng cấu hình để **tạo** connection. Trong Java Client thuần, factory không tương đương với connection đã mở; trong Spring, `CachingConnectionFactory` còn chịu trách nhiệm quản lý và tái sử dụng tài nguyên.

Một connection có thể chứa nhiều channel, nhưng **một channel không thể tồn tại nếu không có connection chứa nó**. Đóng connection làm các channel và consumer thuộc connection đó không thể tiếp tục hoạt động.

### 2.1. Ví dụ hai chức năng trong cùng ứng dụng

Giả sử `Order Service` vừa publish sự kiện `OrderPlaced` vừa consume command `ReserveInventoryResult`:

~~~text
Order Service process
  └── AMQP connection (TCP tới node RabbitMQ)
      ├── Channel A: publish OrderPlaced
      ├── Channel B: publish từ luồng khác
      └── Channel C: consume ReserveInventoryResult
          └── Consumer subscription gắn với queue tương ứng
~~~

Mô hình này tiết kiệm chi phí TCP handshake so với việc tạo một connection cho từng message. Tuy vậy, **không nên cho nhiều thread cùng sử dụng một đối tượng `com.rabbitmq.client.Channel`** để publish đồng thời; nên dùng channel riêng cho từng thread hoặc một cơ chế channel pool được quản lý đúng.

## 3. Vòng đời của AMQP connection

### 3.1. Các giai đoạn

| Giai đoạn | Diễn biến | Cần chú ý |
| --- | --- | --- |
| **Cấu hình** | Đặt host, port, virtual host, username/password, TLS, heartbeat, timeout | `ConnectionFactory` mới là cấu hình, chưa đồng nghĩa với một TCP connection đã mở |
| **Thiết lập TCP/TLS** | Client kết nối tới broker qua TCP, bắt tay TLS nếu bật | Có thể thất bại vì DNS, firewall, port, chứng chỉ hoặc broker đang ngừng |
| **Bắt tay AMQP** | Client/broker thương lượng xác thực, tham số và mở virtual host | Bao gồm các phương thức như `connection.start`, `connection.tune`, `connection.open` |
| **Đang hoạt động** | Tạo channel, publish, consume và nhận heartbeat | Nên tái sử dụng connection lâu dài |
| **Gián đoạn** | Mất mạng, broker khởi động lại, thiếu tài nguyên hoặc lỗi protocol | Cần phân biệt lỗi tạm thời với đóng chủ động |
| **Phục hồi hoặc dừng** | Client/framework tái kết nối nếu có cấu hình; khi shutdown thì ngừng nhận việc mới và đóng tài nguyên | Không được coi retry/reconnect là bảo đảm message đã được xử lý |
| **Đã đóng** | Socket và các channel thuộc connection ngừng hoạt động | Connection đã đóng không được tiếp tục dùng như connection đang mở |

Các bước bắt tay có thể hình dung:

~~~mermaid
sequenceDiagram
    participant A as Java Client
    participant B as RabbitMQ
    A->>B: TCP connect (và TLS nếu cấu hình)
    A->>B: AMQP protocol header
    B-->>A: connection.start
    A->>B: connection.start-ok (xác thực)
    B-->>A: connection.tune
    A->>B: connection.tune-ok
    A->>B: connection.open (virtual host)
    B-->>A: connection.open-ok
    A->>B: channel.open
    B-->>A: channel.open-ok
    Note over A,B: Hoạt động: publish / consume / heartbeat
    A->>B: channel.close
    B-->>A: channel.close-ok
    A->>B: connection.close
    B-->>A: connection.close-ok
~~~

Sơ đồ thể hiện **đóng bình thường theo giao thức**. Khi ứng dụng bị kill, mất điện hoặc mất mạng đột ngột, chuỗi `close/close-ok` có thể không diễn ra; broker nhận biết kết nối chết thông qua socket, heartbeat hoặc timeout thay vì một lệnh đóng lịch sự.

### 3.2. Vì sao connection nên sống lâu?

Tạo connection mới phải trả chi phí TCP/TLS, xác thực, thương lượng AMQP, cấp phát socket và tài nguyên hệ điều hành. Nếu mỗi message đều gọi `newConnection()` rồi `close()`, độ trễ tăng và broker phải xử lý nhiều kết nối ngắn hạn.

Thực hành thông dụng:

- Tạo ít connection, **tái sử dụng cho nhiều operation** trong suốt vòng đời service.
- Tạo channel theo mức độ song song cần thiết; dùng kênh dài hạn hoặc pool thay vì mở/đóng dồn dập.
- Có thể tách connection publisher và consumer khi muốn cô lập tải hoặc xử lý tình huống broker block publisher.
- Đặt tên connection theo ứng dụng/instance để dễ quan sát thay vì chỉ thấy IP và port.

**Không có quy tắc “một ứng dụng chỉ được dùng một connection”.** Số lượng thích hợp phụ thuộc concurrency, isolation, thông lượng, giới hạn broker và kiến trúc client. Mục tiêu là hạn chế churn mà vẫn bảo đảm các luồng xử lý không giẫm lên nhau.

### 3.3. Heartbeat và phát hiện mất kết nối

RabbitMQ và client có thể thương lượng heartbeat timeout để phát hiện connection không còn phản hồi. Heartbeat giúp phát hiện mạng đứt hoặc peer không còn hoạt động mà TCP chưa báo lỗi ngay.

Lưu ý:

- Heartbeat **không phải** tín hiệu xác nhận xử lý message.
- Timeout quá ngắn trong môi trường mạng hay gián đoạn có thể gây đóng kết nối không cần thiết.
- Khi broker tạm thời mất kết nối, publisher không được mặc định rằng message cuối đã đến broker hay chưa; cần publisher confirm và cách đối soát phù hợp.
- Đóng connection chủ động bởi ứng dụng là **shutdown bình thường**, thường không kích hoạt tự phục hồi trong Java Client thuần.

## 4. Vòng đời của AMQP channel

Channel là đơn vị thực hiện các thao tác AMQP: declare queue, bind, publish, consume, ack/nack, confirm. Một connection có thể tạo nhiều channel có **số kênh khác nhau**. Số channel giới hạn bởi tham số `channel_max` đã thương lượng và tài nguyên sẵn có.

~~~text
Connection #1
   |
   +-- Channel #1 : open -> declare -> publish -> confirm -> close
   |
   +-- Channel #2 : open -> basic.consume -> deliveries -> cancel -> close
   |
   +-- Channel #3 : open -> protocol error -> broker closes channel
   |
Connection #1 : vẫn có thể đang mở sau lỗi riêng của Channel #3
~~~

### 4.1. Các thao tác làm thay đổi trạng thái channel

| Thao tác / tình huống | Kết quả |
| --- | --- |
| `connection.createChannel()` | Yêu cầu mở channel logic mới |
| `channel.queueDeclare(...)` hoặc `exchangeDeclare(...)` | Tạo/khai báo tài nguyên broker nếu hợp lệ; **không** tự đóng channel |
| `channel.basicPublish(...)` | Gửi message trên channel; lời gọi thành công chưa xác nhận consumer đã xử lý |
| `channel.basicConsume(...)` | Đăng ký consumer trên channel; trả về **consumer tag** để quản lý đăng ký |
| `channel.basicCancel(consumerTag)` | Hủy **một đăng ký consumer**; không nhất thiết đóng channel hoặc connection |
| `channel.close()` | Đóng channel; consumer và các thao tác chưa hoàn tất trên channel chịu ảnh hưởng |
| `connection.close()` | Đóng connection và các channel thuộc nó |
| Broker gửi channel exception | Channel lỗi bị đóng; connection có thể vẫn tiếp tục hoạt động |

Channel **không phải** một queue, và việc đóng channel **không tự xóa queue durable**. Queue chỉ bị xóa theo lệnh xóa rõ ràng hoặc theo vòng đời loại queue, chẳng hạn queue exclusive/auto-delete khi thỏa điều kiện.

### 4.2. Channel exception thường gặp

Một số vi phạm AMQP có thể khiến **broker đóng channel**, dù TCP connection vẫn mở:

| Mã lỗi AMQP | Tình huống minh họa | Phản ứng phù hợp |
| --- | --- | --- |
| `404 NOT_FOUND` | Consume queue không tồn tại hoặc publish vào exchange không tồn tại | Kiểm tra tên, vhost, thứ tự khai báo, topology |
| `406 PRECONDITION_FAILED` | Khai báo lại queue đã tồn tại nhưng thuộc tính không tương thích; ack sai delivery tag | Sửa hợp đồng topology hoặc logic ack, không retry y nguyên |
| `403 ACCESS_REFUSED` | User không có quyền trên tài nguyên | Kiểm tra quyền configure/write/read và vhost |
| `405 RESOURCE_LOCKED` | Truy cập exclusive queue do connection khác sở hữu | Kiểm tra phạm vi sử dụng exclusive queue |

Sau lỗi, **không tái sử dụng channel đã đóng**. Phải sửa nguyên nhân, tạo channel mới khi phù hợp và khôi phục trạng thái ứng dụng. Việc gọi API gây lỗi có thể không báo lỗi đồng bộ ngay vì broker gửi tín hiệu đóng channel bất đồng bộ.

### 4.3. Vì sao không share một Channel giữa các thread?

RabbitMQ Java Client khuyến cáo tránh dùng chung một `Channel` giữa nhiều thread. Đặc biệt, **publish đồng thời trên cùng channel** có thể gây xen kẽ frame không đúng, lỗi protocol, mất tính đúng đắn của publisher confirms; double-ack hoặc ack sai delivery tag cũng dễ xảy ra.

Các cách làm an toàn hơn:

- Mỗi thread publish sở hữu channel riêng trong thời gian sử dụng; hoặc mượn độc quyền một channel từ pool rồi trả lại.
- Consumer hoặc listener container quản lý channel nhận message và delivery tags tương ứng.
- Tránh lưu `Channel` trong singleton rồi dùng mọi request thread gọi `basicPublish` mà không kiểm soát concurrency.
- Không chia sẻ delivery tag giữa các channel: delivery tag chỉ có ý nghĩa trong **channel đã giao message đó**.

Channel tương đối nhẹ hơn TCP connection, nhưng không miễn phí. Số channel rất lớn gây tiêu tốn bộ nhớ và quản lý; quá nhiều channel mở/đóng liên tục tạo tải không cần thiết.

## 5. Phân biệt tài nguyên phải đóng và tài nguyên cần giữ

Đây là nguyên tắc quan trọng nhất khi thiết kế mã ứng dụng:

| Tài nguyên | Ai sở hữu? | Khi nào kết thúc? | Thao tác thường dùng |
| --- | --- | --- | --- |
| `com.rabbitmq.client.Connection` tạo trực tiếp | Mã Java tạo ra nó | Khi service hoặc đơn vị công việc sở hữu connection dừng | `connection.close()` |
| `com.rabbitmq.client.Channel` tạo trực tiếp | Mã Java tạo ra nó | Khi không còn dùng channel; thường cuối vòng đời owner | `channel.close()` |
| Consumer đăng ký bằng `basicConsume` | Mã đăng ký hoặc listener manager | Khi muốn ngừng nhận message mới | `channel.basicCancel(consumerTag)` rồi dừng channel đúng lúc |
| Callback/tác vụ xử lý còn chạy | Ứng dụng / executor | Khi đã xử lý xong hoặc được ngừng có kiểm soát | Drain, phối hợp thread, chờ kết thúc phù hợp |
| `ConnectionFactory` của Java Client | Ứng dụng | Thường giữ như object cấu hình; không phải connection riêng | Không gọi `connection.close()` trên factory |
| `CachingConnectionFactory` của Spring | Spring ApplicationContext hoặc chủ sở hữu bean | Khi Spring context đóng | Để framework hủy bean; không đóng connection vật lý từ mỗi publisher |
| `RabbitTemplate` của Spring | Spring | Theo vòng đời bean/context | Dùng lại bean, framework mượn/trả channel |
| `@RabbitListener` / listener container | Spring | Khi container stop/context shutdown | Framework hủy consumer và xử lý vòng đời channel |
| Queue/exchange/binding durable | RabbitMQ broker | Theo chính sách hoặc khi có lệnh xóa | `queueDelete`/`exchangeDelete` nếu thực sự muốn xóa, **không phải `close()`** |
| Virtual host / user | RabbitMQ broker | Theo quyết định quản trị | Quản trị độc lập, không xóa khi ứng dụng thoát |

Cần phân biệt thêm **đóng logic** với **đóng vật lý**:

- Với Java Client thuần, `channel.close()` thường gửi yêu cầu đóng channel AMQP thật.
- Với `CachingConnectionFactory` của Spring, một channel do framework quản lý khi “close” có thể được **trả lại cache** để tái sử dụng; ứng dụng không nên giả định socket hoặc channel vật lý đã bị đóng ngay.
- Nếu mã tự mượn channel từ factory/pool, phải **trả lại đúng cơ chế của chủ sở hữu**, không giữ tham chiếu vô thời hạn.

**Quy tắc sở hữu:** ai trực tiếp tạo và chịu trách nhiệm về vòng đời tài nguyên thì phải có đường cleanup tương ứng. Khi framework tạo và quản lý, đi qua API của framework và để framework đóng đúng thời điểm.

## 6. Ví dụ Java Client: mở và đóng tài nguyên đúng cách

### 6.1. Publisher hữu hạn dùng `try-with-resources`

Ví dụ dưới đây dành cho một chương trình command-line gửi message rồi kết thúc; **không phải mẫu tạo connection mới cho mỗi message** trong một service chạy liên tục.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class PublishOnce {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass-change-me");
        factory.setVirtualHost("/");

        // Tên connection giúp tìm được ứng dụng trong Management UI.
        try (Connection connection = factory.newConnection("rabbitmq-publish-lab");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.confirmSelect();

            byte[] payload = "create-job:42".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                "",                      // Default exchange
                "lab.jobs",              // Routing key
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                payload
            );

            // Chờ broker xác nhận publish trước khi kết thúc.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish da duoc broker confirm");
        } // Đóng channel trước, sau đó đóng connection.
    }
}
~~~

Cần hiểu đúng hành vi:

1. `newConnection(...)` tạo AMQP connection; `createChannel()` tạo channel con.
2. `queueDeclare(...)` khai báo queue durable trên broker.
3. `confirmSelect()` bật publisher confirms cho **channel này**.
4. `waitForConfirmsOrDie(...)` đợi phản hồi publisher confirm, hoặc ném exception khi nack/timeout.
5. `try-with-resources` gọi `close()` theo **thứ tự ngược** lúc tạo: channel rồi connection, kể cả khi có exception.

**Publisher confirm không có nghĩa consumer đã xử lý message.** Nó cũng không chứng minh message đã được route khi dùng exchange/routing không có đường đến queue; nếu cần phát hiện unroutable message, hãy kết hợp `mandatory` và publisher returns theo thiết kế hệ thống.

Nếu có exception hoặc timeout khi chờ confirm, trạng thái publish có thể **chưa biết chắc**; retry phải được thiết kế để chịu trùng. Chương trình thực tế cần idempotency key hoặc cách đối soát, không mặc định gửi lại sẽ chỉ tạo một bản xử lý.

### 6.2. Service chạy lâu không nên tạo connection cho từng lời gọi

Đoạn sau mô tả **anti-pattern**:

~~~java
// KHÔNG NÊN dùng trong mỗi HTTP request / mỗi message:
void publishBad(ConnectionFactory factory, byte[] payload) throws Exception {
    try (Connection conn = factory.newConnection();
         Channel channel = conn.createChannel()) {
        channel.basicPublish("", "lab.jobs", null, payload);
    }
}
~~~

Nó tạo TCP connection và channel mới cho **mỗi** lần gọi, làm tăng overhead và không chờ publisher confirm. Với service có nhiều request, nên duy trì connection dài hạn và lấy channel phù hợp theo thread/pool, hoặc dùng `RabbitTemplate` của Spring để framework quản lý.

Ví dụ quản lý một connection dài hạn ở một thành phần Java Client thuần:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitClientOwner implements AutoCloseable {
    private final Connection connection;

    public RabbitClientOwner(ConnectionFactory factory) throws Exception {
        this.connection = factory.newConnection("order-service");
    }

    // Mỗi caller sở hữu channel vừa tạo và phải đóng/trả đúng cách.
    public Channel openChannel() throws Exception {
        return connection.createChannel();
    }

    @Override
    public void close() throws Exception {
        connection.close(); // Khi toàn service ngừng.
    }
}
~~~

`RabbitClientOwner` minh họa **quyền sở hữu connection**, chưa phải pool/channel manager hoàn chỉnh. Caller phải đóng channel trả về bằng `try/finally`, không dùng đồng thời một channel trên nhiều thread, và owner phải phối hợp dừng các caller trước khi đóng connection.

### 6.3. Consumer chạy lâu: đăng ký, ack, hủy đăng ký, rồi đóng

Consumer không thể mở channel trong một `try-with-resources` ngắn rồi thoát hàm ngay: channel vừa đóng sẽ khiến consumer không còn nhận message.

Ví dụ tối giản cho ứng dụng console, chạy tới khi người dùng nhấn Enter:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class ConsumeUntilEnter {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername("labuser");
        factory.setPassword("labpass-change-me");

        try (Connection connection = factory.newConnection("rabbitmq-consume-lab");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.basicQos(10); // Giới hạn tối đa 10 unacked deliveries.
            
            DeliverCallback handle = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8
                );

                boolean processed = false;
                try {
                    System.out.println("Nhan: " + body);
                    // TODO: Thay bằng nghiệp vụ thực và idempotency.
                    processed = true;
                } catch (RuntimeException error) {
                    System.err.println("Xu ly that bai: " + error);
                }

                if (processed) {
                    channel.basicAck(tag, false);
                } else {
                    // Ví dụ cô lập lỗi: không requeue vô hạn.
                    channel.basicNack(tag, false, false);
                }
            };

            String consumerTag = channel.basicConsume(
                "lab.jobs", false, handle, tag ->
                    System.out.println("Consumer bi cancel: " + tag)
            );

            System.out.println("Nhan Enter de dung consumer...");
            System.in.read();
            channel.basicCancel(consumerTag);
            // Ứng dụng thật cần đợi các callback đang xử lý kết thúc.
        } // Sau khi xử lý đã dừng: channel.close(), connection.close().
    }
}
~~~

Các điểm cần lưu ý:

- `basicConsume(queue, false, ...)` chọn **manual acknowledgement**.
- `basicQos(10)` giới hạn message chưa ack mà consumer được phép giữ; không phải giới hạn tốc độ publish tổng thể.
- Delivery tag thuộc **channel hiện tại**, không được đem ack trên channel khác.
- `basicCancel(consumerTag)` yêu cầu hủy subscription. Nó **không xóa queue durable** và không có nghĩa mọi callback đang chạy đã kết thúc.
- Trong ví dụ console, hành động close đến ngay sau `basicCancel`. **Production cần có cơ chế drain/chờ in-flight work** trước khi đóng channel để tránh bỏ dở xử lý hoặc gửi ack sau khi channel đã đóng.
- `basicNack(..., requeue=false)` loại message khỏi lần giao hiện tại; nó chỉ được **dead-letter** nếu queue có DLX phù hợp, nếu không message có thể bị loại bỏ. Chính sách retry/DLQ phải được thiết kế riêng.
- Khi lỗi mạng làm channel/connection mất hiệu lực trước khi ack, message chưa ack có thể được broker giao lại sau khi connection chết; code nghiệp vụ phải chịu được xử lý trùng.

Consumer thực tế thường phù hợp hơn với **listener container** của Spring AMQP, nơi vòng đời consumer, callback, thread và channel đã được framework quản lý theo cấu hình.

## 7. Spring AMQP: ai đóng tài nguyên?

Với Spring Boot dùng `spring-boot-starter-amqp`, cấu hình cơ bản:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
~~~

`RabbitTemplate` và `@RabbitListener` có thể dùng chung connection factory được Spring Boot tạo tự động. Mật khẩu trong ví dụ chỉ dành cho lab; cấu hình thật phải lấy từ cơ chế quản lý secret phù hợp.

### 7.1. Spring quản lý connection và channel

Trong trường hợp phổ biến, Spring sử dụng `CachingConnectionFactory`:

- Tạo/tái sử dụng connection và cache channel khi publisher hoặc consumer cần.
- `RabbitTemplate` mượn channel để gửi/nhận và trả lại theo cơ chế framework sau operation.
- Listener container giữ tài nguyên cần thiết cho consumer trong thời gian listener chạy, stop lại khi ứng dụng dừng.
- Khi `ApplicationContext` shutdown, các bean có vòng đời quản lý sẽ được đóng/hủy theo quy trình framework.

Ví dụ:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;
import org.springframework.stereotype.Component;

@Configuration
class AmqpConfig {
    @Bean
    Queue jobQueue() {
        return QueueBuilder.durable("lab.jobs").build();
    }
}

@Service
class JobPublisher {
    private final RabbitTemplate rabbit;

    JobPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(String job) {
        rabbit.convertAndSend("", "lab.jobs", job);
        // KHÔNG tự close Connection/Channel nội bộ của RabbitTemplate.
    }
}

@Component
class JobListener {
    @RabbitListener(queues = "lab.jobs")
    public void onJob(String job) {
        System.out.println("Xu ly job: " + job);
        // Với Spring acknowledge-mode=AUTO, trả về bình thường
        // cho phép container ack khi xử lý thành công.
    }
}
~~~

Đối với `@RabbitListener`, **`AUTO` của Spring listener container** có nghĩa framework quyết định acknowledgement sau khi listener xử lý. Nó **không đồng nghĩa** với `autoAck=true` của AMQP client, vốn bỏ yêu cầu consumer gửi acknowledgement.

Không thực hiện những thao tác như sau trong method `publish` hoặc listener:

~~~java
// Sai về quyền sở hữu tài nguyên:
rabbit.getConnectionFactory().createConnection().close();
// Tự đóng connection qua framework ở mỗi request có thể
// làm gián đoạn các tác vụ khác và không mang lại lợi ích.
~~~

Nếu bạn tự lấy connection/channel từ một Spring connection factory, hãy đọc đúng hợp đồng của factory và **đóng/trả tài nguyên trong `finally`**. Việc đóng channel được framework wrap có thể là trả về cache, không phải đóng vật lý.

### 7.2. CachingConnectionFactory: cache không phải giới hạn mặc định

`CachingConnectionFactory` thường dùng một connection được chia sẻ và cache channel. Theo tài liệu Spring AMQP, `channelCacheSize` mặc định là **25** cho các phiên bản được mô tả; giá trị này thông thường xác định số channel nhàn rỗi có thể được giữ trong cache, **không mặc định giới hạn tổng số channel có thể được mở**.

Khi cấu hình `channelCheckoutTimeout` lớn hơn 0, `channelCacheSize` mới có thể hoạt động như một **giới hạn số channel được tạo trên connection** và caller sẽ chờ channel rảnh đến khi timeout.

Không nên điều chỉnh các giới hạn này tùy tiện. Hãy quan sát lượng channel đồng thời, lỗi hết channel, độ trễ và thông lượng trước khi thay đổi.

### 7.3. Không bật hai cơ chế recovery mà không kiểm soát

RabbitMQ Java Client phiên bản 4.x bật **automatic connection recovery** mặc định. Spring AMQP có cơ chế connection/channel recovery riêng và thường **tắt automatic recovery của Java Client bên dưới** để tránh hai cơ chế cạnh tranh.

Nếu tự tạo `com.rabbitmq.client.ConnectionFactory` rồi truyền vào `CachingConnectionFactory`, cần xem lại cấu hình recovery thay vì giả định mặc định vẫn giống Spring Boot auto-configuration. RabbitAdmin có thể khai báo lại các queue/exchange/binding được quản lý bằng bean khi kết nối được lập lại; đừng tự đăng ký consumer lặp làm phát sinh hai consumer hoặc xung đột.

### 7.4. Dừng listener đúng thời điểm

Trong Spring Boot, khi ứng dụng nhận tín hiệu shutdown, framework thường dừng listener container và hủy subscription theo vòng đời quản lý. Với công việc dài, cần cân nhắc giới hạn chờ xử lý đang chạy trước khi tiến trình bị dừng cưỡng bức.

Đối với consumer có nhiều việc xử lý đồng thời:

1. Ngừng nhận thêm công việc mới từ HTTP/scheduler hoặc nguồn gọi bên ngoài.
2. Ngừng hoặc pause listener/container theo API và quy trình của ứng dụng.
3. Chờ các handler còn đang xử lý hoàn tất trong thời hạn shutdown cho phép.
4. Đảm bảo ack/nack được thực hiện trước khi channel được đóng, hoặc chấp nhận redelivery nếu chưa ack.
5. Đóng context/connection manager sau cùng.

Không nên gọi `System.exit(...)` hoặc đóng connection vật lý bất ngờ bên trong một listener bình thường.

## 8. Graceful shutdown: thứ tự dừng quan trọng hơn lệnh close

Đóng socket lập tức có thể làm mất dấu kết quả publish và khiến message đã giao chưa được ack phải giao lại.

~~~mermaid
flowchart TD
    S["Yêu cầu dừng ứng dụng"] --> A["Dừng tiếp nhận tác vụ publish mới"]
    A --> B["Dừng nhận delivery mới<br/>cancel/stop consumer"]
    B --> C["Chờ các tác vụ in-flight hoàn thành<br/>có timeout rõ ràng"]
    C --> D["Hoàn tất ack/nack trên channel còn mở"]
    D --> E["Chờ publisher confirms còn chờ<br/>hoặc lưu trạng thái chưa chắc chắn"]
    E --> F["Đóng channel do ứng dụng sở hữu"]
    F --> G["Đóng connection / context sở hữu"]
    G --> H["Tiến trình thoát"]
~~~

Sơ đồ mô tả **nguyên tắc**, không bắt mọi ứng dụng phải chạy chính xác từng lệnh theo một thứ tự duy nhất: hệ thống có thể có publisher và consumer tách biệt. Quan trọng là **không đóng tài nguyên mà một tác vụ đang phụ thuộc**.

### 8.1. Khi publisher đang có message chưa được confirm

Giả sử publisher gọi `basicPublish`, sau đó ứng dụng đóng channel trước khi có publisher confirm:

- Message có thể đã đến broker hoặc chưa.
- Ứng dụng chưa biết broker đã xác nhận nó hay chưa.
- Retry sau khi khởi động lại có thể gây trùng.

Với message quan trọng, theo dõi confirms, lưu lại message chưa xác nhận, giới hạn thời gian drain và có cơ chế retry/idempotency hoặc outbox. **Không nên coi `channel.close()` là một kiểu publisher confirm.**

### 8.2. Khi consumer còn message chưa ack

Ví dụ có ba message đã được giao đến consumer, một message xử lý xong và ack, hai message chưa ack. Nếu connection bị đóng hoặc mất kết nối:

- Message đã ack không còn chờ delivery trong queue tương ứng.
- Message chưa ack thường được RabbitMQ đưa lại vào trạng thái có thể giao và có thể được consumer khác nhận.
- Nếu handler đã ghi database thành công nhưng ack chưa đến broker, cùng message có thể xử lý **lần nữa**.

Đó là lý do consumer cần **idempotency**. Ngoài ra, khi broker đưa message trở lại queue, thứ tự delivery có thể thay đổi; không dựa tuyệt đối vào thứ tự sau sự cố.

### 8.3. Cancel consumer không đồng nghĩa delete queue

| Lệnh/hành vi | Ý nghĩa | Tác động lên queue |
| --- | --- | --- |
| `basicCancel(consumerTag)` | Ngừng một subscription | Queue durable thông thường vẫn còn |
| `channel.close()` | Đóng kênh và consumer trên kênh đó | Queue durable thông thường vẫn còn |
| `connection.close()` | Đóng socket/kết nối và toàn bộ channel con | Queue durable thông thường vẫn còn |
| `queueDelete(...)` | Yêu cầu xóa queue | Queue bị xóa nếu operation hợp lệ |
| `queue auto-delete` | Queue tự xóa khi điều kiện liên quan đến consumer cuối được thỏa | Có thể biến mất sau khi consumer dừng |
| `queue exclusive` | Queue gắn với quyền sở hữu của connection khai báo | Thường bị xóa khi connection sở hữu đóng/mất |

Với **exclusive queue**, dừng connection có thể làm mất queue. Với queue auto-delete, các quy tắc tự xóa phụ thuộc vào việc queue từng có consumer và khi consumer cuối biến mất. Điều này ảnh hưởng đến request/reply và các queue tạm.

Không nên dùng exclusive/auto-delete cho queue công việc cần tồn tại độc lập với một instance của ứng dụng trừ khi đó là chủ đích thiết kế.

## 9. Lỗi kết nối và phục hồi tự động

### 9.1. Phân biệt các tình huống

| Sự cố | Phạm vi thường bị ảnh hưởng | Hướng xử lý |
| --- | --- | --- |
| Ứng dụng chủ động gọi `connection.close()` | Connection và mọi channel con | Đây là shutdown bình thường; mở lại khi cần khởi động service |
| Mạng bị đứt hoặc broker restart | Connection và các channel của nó | Recovery/reconnect, khôi phục topology theo cơ chế client/framework |
| Broker đóng channel do `404`/`406` | Channel gây lỗi | Sửa thao tác hoặc hợp đồng topology; tạo channel mới, không retry lỗi cũ vô hạn |
| Hết channel theo `channel_max` | Không mở thêm được channel | Kiểm tra rò rỉ hoặc concurrency; điều chỉnh pool/giới hạn |
| Broker thiếu RAM/disk, connection bị block | Publisher có thể bị chặn/đình trệ | Theo dõi resource alarms, backpressure, tách publisher/consumer khi thích hợp |
| Credential/vhost sai lúc kết nối ban đầu | Connection chưa mở thành công | Sửa cấu hình bảo mật; không trông chờ retry tự động giải quyết sai mật khẩu |

### 9.2. Recovery của Java Client thuần

Trong Java Client RabbitMQ 4.x, automatic connection và topology recovery được bật theo mặc định; có thể cấu hình rõ ràng:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setUsername("labuser");
factory.setPassword("labpass-change-me");
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
~~~

Khi lỗi mạng xảy ra sau một connection đã mở, cơ chế recovery có thể:

- Kết nối lại đến broker.
- Mở lại các channel cần phục hồi.
- Khôi phục thiết lập như `basic.qos` và publisher confirms.
- Khai báo lại queue/exchange/binding và consumer mà client đang theo dõi cho topology recovery.

**Các giới hạn quan trọng:**

1. **Không tự khắc phục lỗi kết nối lần đầu.** Nếu `newConnection()` thất bại ngay lúc khởi động, ứng dụng cần chính sách retry/backoff ở tầng ứng dụng hoặc framework.
2. **Không khôi phục channel đã đóng do lỗi protocol.** Ví dụ một channel đóng vì `404 NOT_FOUND` không tự sống lại nhờ connection recovery.
3. **Không buffer và gửi lại mọi publish trong lúc mất mạng.** Message publish trong lúc connection xuống hoặc đang phục hồi phải được ứng dụng theo dõi; cần publisher confirms và retry an toàn.
4. **Delivery tag có thể thay đổi khi channel phục hồi.** Message chưa ack phải có khả năng được giao lại; không dựa vào delivery tag cũ sau recovery.
5. **Đừng phục hồi consumer hai lần.** Khi topology recovery đã tự đăng ký lại consumer, mã ứng dụng cố tự đăng ký chồng lên có thể gây lỗi hoặc xử lý trùng.
6. Với Java Client sử dụng topology recovery và channel trực tiếp, **không đóng quá sớm channel đã khai báo topology cần được phục hồi**; việc đóng channel có thể khiến thông tin phục hồi liên quan không còn được giữ như mong muốn.

Trong Spring AMQP, áp dụng chiến lược của framework; không bê nguyên cấu hình Java Client trực tiếp sang Spring mà bỏ qua cơ chế của Spring.

## 10. Quan sát và nhận diện rò rỉ connection/channel

### 10.1. Theo dõi từ Management UI

Khi RabbitMQ Management Plugin được bật, thường có các mục:

- **Connections:** Tên connection, client properties, user, vhost, trạng thái kết nối, số channel.
- **Channels:** Channel trên connection nào, consumer, tốc độ publish/ack và unacknowledged deliveries.
- **Queues and Streams:** Consumer count, `messages_ready` và `messages_unacknowledged`.
- **Overview:** Tổng quan số connection, channel, queue, message và tốc độ xử lý.

Trong lab, hãy đặt tên connection theo ứng dụng bằng `factory.newConnection("order-publisher")` để biết connection nào thuộc thành phần nào. Không đưa mật khẩu hoặc thông tin nhạy cảm vào connection name.

### 10.2. Lệnh quản trị

Nếu broker trong container tên `rabbitmq-lab`:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_connections name state channels
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

Với Docker Compose có service `rabbitmq`, có thể thay phần đầu thành `docker compose exec rabbitmq`.

Các lệnh này chỉ quan sát trạng thái broker; chúng không xóa message hay đóng tài nguyên. Tên trường/chi tiết hỗ trợ có thể khác giữa các phiên bản; khi gặp lỗi, xem trợ giúp của `rabbitmqctl` tương ứng.

### 10.3. Dấu hiệu cần điều tra

| Quan sát | Khả năng xảy ra | Cần kiểm tra |
| --- | --- | --- |
| Connection count tăng liên tục theo request | Mỗi request tạo connection mới, không đóng | Tìm lời gọi `newConnection()` trong đường xử lý request |
| Channel count tăng đến giới hạn | Tạo channel nhưng không trả/đóng, pool không cân bằng | Quyền sở hữu channel, finally, listener concurrency |
| Số connection liên tục lên/xuống | Crash/reconnect loop, heartbeat quá thấp, lỗi cấu hình | Log app và broker; socket, timeout, memory/disk alarms |
| Consumer count về 0 khi service vẫn chạy | Consumer bị cancel, channel đóng hoặc listener chưa hồi phục | Lỗi `404/406`, log listener, topology |
| `messages_unacknowledged` tăng | Handler chậm, quên ack hoặc prefetch/concurrency không phù hợp | Ack logic, thread pool, downstream database |
| Publish bị treo/độ trễ tăng | Connection bị block do resource alarms; queue đầy hoặc broker chậm | Memory/disk, blocked connections, queue depth |

**Không được kết luận mọi connection tồn tại lâu là rò rỉ.** Connection và channel RabbitMQ được thiết kế để sống lâu. Dấu hiệu đáng lo là số lượng **tăng không kiểm soát** hoặc tài nguyên không được trả khi một owner thực sự kết thúc.

## 11. Tình huống thiết kế và bài tập tự thực hành

### Tình huống A — API gọi publish 500 lần mỗi giây

Lập trình viên đặt `newConnection()` và `createChannel()` trong method xử lý mỗi HTTP request. RabbitMQ hiển thị nhiều connection mở/đóng liên tục.

**Phân tích:** Mỗi lần bắt tay TCP/AMQP gây overhead, tăng độ trễ và tiêu tốn socket. Giải pháp thường là connection dùng chung có quản lý, channel phù hợp theo luồng hoặc `RabbitTemplate` với caching; thêm publisher confirms nếu cần bảo đảm nhận publish.

### Tình huống B — hai thread cùng publish trên một channel

Hai request thread dùng một biến static `Channel` để gửi đồng thời. Thỉnh thoảng xuất hiện channel/connection exception.

**Phân tích:** Java Client không khuyến nghị dùng chung channel để publish đồng thời; frame có thể xen kẽ sai. Thay bằng channel riêng cho thread/công việc hoặc pool với quyền sở hữu độc quyền trong lúc sử dụng.

### Tình huống C — đóng connection khi callback còn chạy

Consumer đã ghi thành công vào database nhưng connection đóng trước khi `basicAck` được broker nhận. Sau khởi động, RabbitMQ giao lại message.

**Phân tích:** Đây là tình huống có thể xảy ra với delivery chưa ack. Cần idempotency dựa trên message ID hoặc business key, và shutdown có drain để giảm số tác vụ dở dang.

### Tình huống D — app Spring cố đóng channel sau mỗi `RabbitTemplate.convertAndSend`

Lập trình viên cố lấy channel vật lý bên dưới template rồi gọi `close()` sau khi gửi.

**Phân tích:** `RabbitTemplate` đã mượn và trả channel theo cơ chế framework. Can thiệp vào connection/channel nội bộ có thể phá vỡ vòng đời được quản lý và ảnh hưởng publisher/consumer khác.

### Tình huống E — RabbitMQ restart giữa lúc có publisher confirm

Publisher không nhận được confirm do mạng bị ngắt, tự động retry cùng command tạo đơn mà không có idempotency key.

**Phân tích:** Không có confirm nghĩa là trạng thái chưa chắc chắn, không chứng minh publish lần đầu thất bại. Thiết kế retry cần idempotency hoặc outbox và cơ chế đối soát.

### Bài tập với RabbitMQ cục bộ

1. Khởi chạy RabbitMQ có Management Plugin bằng Docker/Compose từ phần lab setup; mở trang **Connections** và **Channels**.
2. Chạy chương trình `PublishOnce`. Quan sát connection xuất hiện trong lúc chương trình chạy và biến mất sau khi thoát. Chương trình có thể hoàn thành rất nhanh nên quan sát bằng log/tên connection hoặc lặp phép thử có kiểm soát.
3. Chạy `ConsumeUntilEnter`. Quan sát một connection còn mở, channel đang hoạt động và consumer trên queue `lab.jobs`.
4. Dùng Management UI publish một vài message đến `lab.jobs`, quan sát chúng được consumer nhận và ack.
5. Nhấn Enter để dừng consumer, kiểm tra consumer count giảm; queue durable vẫn tồn tại.
6. Khi chỉ đang chạy trong **lab**, thử tạo một channel rồi khai báo lại queue cùng tên nhưng khác thuộc tính để quan sát lỗi `406 PRECONDITION_FAILED`. Không làm thí nghiệm này trên dữ liệu production.
7. Trả lời: vì sao channel lỗi do `406` không thể tiếp tục dùng, dù connection có thể vẫn mở?

**Tiêu chí hoàn thành:** Bạn chỉ ra được tài nguyên có vòng đời gắn với Java process, tài nguyên có vòng đời do Spring quản lý và tài nguyên được RabbitMQ giữ; đồng thời giải thích được hậu quả của đóng channel/connection khi publisher confirm hoặc consumer acknowledgement chưa hoàn tất.

## 12. Các quy tắc nên nhớ

- **Connection** là kết nối AMQP trên TCP, nên sống lâu và được dùng lại phù hợp với quy mô ứng dụng.
- **Channel** là kênh logic trên connection; không chia sẻ một `Channel` Java Client cho nhiều publisher thread chạy đồng thời.
- **Consumer** là subscription trên channel; `basicCancel` ngừng subscription nhưng không xóa queue durable thông thường.
- **Đóng channel** ảnh hưởng consumer và các operation trên channel; **đóng connection** ảnh hưởng mọi channel con.
- **Chủ sở hữu tạo tài nguyên chịu trách nhiệm đóng hoặc trả tài nguyên**. Với `RabbitTemplate`/`@RabbitListener`, để Spring quản lý vòng đời.
- **Publisher confirms, consumer acknowledgements và shutdown** phải được phối hợp để giảm message chưa biết kết quả và giảm redelivery ngoài ý muốn.
- **Tự động reconnect không phải bảo đảm exactly-once**; việc publish lại và xử lý trùng thuộc trách nhiệm ứng dụng.
- **Queue/exchange/binding** là tài nguyên broker. Đóng connection không đồng nghĩa xóa queue durable; exclusive và auto-delete có quy tắc riêng.
- Theo dõi connection/channel count, consumer count, unacked messages và lỗi broker để phát hiện rò rỉ hoặc kẹt tài nguyên.

### Tài liệu tham khảo

- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
