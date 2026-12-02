# Connection timeout, handshake timeout và thời gian chờ thao tác

Một ứng dụng Java hoặc Spring AMQP gửi thông điệp qua RabbitMQ có thể gặp nhiều tình huống tưởng giống nhau: không mở được kết nối tới broker, socket đã nối nhưng quá trình bắt tay không hoàn thành, khai báo queue bị treo, publisher chờ xác nhận quá lâu hoặc một yêu cầu request/reply không có phản hồi. **Mỗi tình huống thuộc một giai đoạn và một loại timeout khác nhau.** Chỉ tăng một tham số `timeout` không bảo đảm giải quyết được tất cả.

Bài học thuộc chương **Kết nối và channel** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Mục tiêu là phân biệt **connection timeout**, **handshake timeout**, các loại **thời gian chờ thao tác (operation timeout)** và các cơ chế liên quan như AMQP heartbeat, publisher confirm, consumer acknowledgement. Từ đó, người học có thể cấu hình, đo đạc và xử lý lỗi khi xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, Java Client hoặc Spring AMQP.

## 1. Một connection được hình thành qua các giai đoạn nào?

Với AMQP 0-9-1, một ứng dụng thường đi qua các bước sau trước khi publish hoặc consume:

1. **Phân giải địa chỉ** broker, chọn host/port và thiết lập kết nối TCP.
2. **Bắt tay TLS** nếu sử dụng AMQPS, xác minh chứng chỉ và hoàn tất phiên mã hóa.
3. **Bắt tay AMQP 0-9-1**, gồm nhận diện giao thức, thương lượng tham số, xác thực và mở virtual host.
4. **Mở channel** trên connection đã tồn tại.
5. **Thực hiện thao tác**: khai báo exchange/queue, binding, publish, nhận thông điệp, ack, đợi confirm hoặc nhận phản hồi request/reply.

~~~mermaid
sequenceDiagram
    participant A as Java / Spring AMQP
    participant B as RabbitMQ
    Note over A,B: Giai đoạn 1: TCP connect
    A->>B: TCP SYN / thiết lập kết nối
    B-->>A: TCP đã thiết lập
    opt Bật TLS
        Note over A,B: Giai đoạn 2: TLS handshake
        A->>B: TLS ClientHello / trao đổi khóa
        B-->>A: TLS đã xác thực và mã hóa
    end
    Note over A,B: Giai đoạn 3: AMQP handshake
    A->>B: Protocol header
    B-->>A: connection.start
    A->>B: connection.start-ok
    B-->>A: connection.tune
    A->>B: connection.tune-ok, connection.open
    B-->>A: connection.open-ok
    Note over A,B: Giai đoạn 4-5: Channel và nghiệp vụ
    A->>B: channel.open
    B-->>A: channel.open-ok
    A->>B: exchange.declare / queue.declare
    B-->>A: declare-ok
    A->>B: basic.publish
    B-->>A: basic.ack (khi bật publisher confirms)
~~~

Sơ đồ lược bớt một số chi tiết giao thức. Điều quan trọng là **TCP đã kết nối không đồng nghĩa AMQP connection đã sẵn sàng**: bước TLS, xác thực, thương lượng heartbeat và mở vhost còn có thể thất bại.

## 2. Bảng phân biệt các loại timeout

| Loại | Bắt đầu khi nào? | Chờ điều gì? | Ví dụ cấu hình / API |
| --- | --- | --- | --- |
| **TCP connection timeout** | Client tạo socket đến host/port | Hoàn tất bước kết nối TCP | Java `setConnectionTimeout(5000)`; Spring `spring.rabbitmq.connection-timeout: 5s` |
| **TLS handshake timeout** | TCP đã kết nối, client/broker dùng TLS | Hoàn tất bắt tay TLS | Broker `ssl_handshake_timeout`, thiết lập TLS phía client tùy thư viện |
| **AMQP handshake timeout** | Khi thực hiện bước khởi tạo giao thức AMQP | Xác thực, thương lượng và mở AMQP connection | Java `setHandshakeTimeout(10000)`; broker `handshake_timeout = 10000` |
| **Channel RPC timeout** | Client gửi phương thức AMQP cần phản hồi đồng bộ | Nhận `*-ok` hoặc phản hồi RPC tương ứng | Java `setChannelRpcTimeout(15000)`; Spring `spring.rabbitmq.channel-rpc-timeout: 15s` |
| **Publisher confirm wait timeout** | Publisher đã bật confirms và chủ động đợi | Broker gửi ack/nack cho thông điệp đã publish | Java `waitForConfirmsOrDie(5000)` |
| **Request/reply timeout** | Ứng dụng gửi yêu cầu và đợi thông điệp trả lời | Consumer phía bên kia xử lý và gửi reply | Spring `spring.rabbitmq.template.reply-timeout: 5s` |
| **Channel cache checkout timeout** | Thread cần lấy channel từ cache đã đạt giới hạn | Có channel rảnh để mượn | Spring `spring.rabbitmq.cache.channel.checkout-timeout: 2s` |
| **Consumer delivery acknowledgement timeout** | Broker đã giao thông điệp cho consumer | Consumer xác nhận delivery trong giới hạn áp dụng | Broker `consumer_timeout`, tùy phiên bản/loại queue |
| **Heartbeat timeout** | Connection đã mở và thương lượng heartbeat | Phát hiện bên kia không còn trao đổi traffic | Java `setRequestedHeartbeat(30)`; Spring `spring.rabbitmq.requested-heartbeat: 30s` |

**Đơn vị đặc biệt dễ nhầm:** các API Java Client `setConnectionTimeout`, `setHandshakeTimeout`, `setChannelRpcTimeout` thường nhận **mili giây**, còn `setRequestedHeartbeat` nhận **giây**. Spring Boot hỗ trợ kiểu `Duration` như `5s`, `15s`, `30s`. Các con số trong bảng là **giá trị minh họa**, không phải một cấu hình tối ưu cho mọi môi trường.

Đối với Java Client 5.x, các giá trị mặc định được tài liệu API ghi nhận gồm TCP connect khoảng **60 giây**, AMQP handshake **10 giây** và channel RPC **10 phút**. Broker RabbitMQ có giới hạn handshake riêng, thường mặc định **10 giây**. Phải kiểm tra phiên bản thực tế trước khi dựa vào default.

## 3. Connection timeout: giới hạn thời gian thiết lập TCP

**Connection timeout** trong RabbitMQ Java Client chủ yếu giới hạn thời gian mở socket TCP tới RabbitMQ. Các ví dụ phổ biến:

- Host không thể truy cập được qua mạng: có thể gặp `SocketTimeoutException: connect timed out`.
- Port không có tiến trình lắng nghe: có thể gặp `ConnectException: Connection refused`, thường thất bại ngay thay vì chờ đủ timeout.
- DNS sai hoặc không phân giải được: có thể gặp `UnknownHostException`; thời gian phân giải tên có thể nằm ngoài phạm vi giới hạn riêng của bước TCP connect.
- Tường lửa, NAT, proxy hoặc security group chặn traffic: triệu chứng phụ thuộc cách mạng từ chối hay bỏ qua gói.

Ví dụ cấu hình Java:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setPort(5672);
factory.setConnectionTimeout(5_000); // ms: tối đa 5 giây cho TCP connect
~~~

Với Spring Boot:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    connection-timeout: 5s
~~~

### Cách tìm nguyên nhân trước khi tăng timeout

1. Kiểm tra cấu hình **hostname**, port **5672** (AMQP không TLS) hoặc listener TLS phù hợp, thường là **5671** nếu broker được cấu hình theo thông lệ này.
2. Kiểm tra tên miền có phân giải đúng IP không, đặc biệt trong Kubernetes hoặc Docker.
3. Thử kết nối TCP từ **chính môi trường chạy ứng dụng** đến listener broker.
4. Kiểm tra pod/container, service, firewall, network policy, load balancer và log listener RabbitMQ.
5. Đo thời gian kết nối thực tế theo môi trường; chỉ tăng giới hạn khi độ trễ mạng hợp lệ và có lý do.

Ví dụ trên Windows PowerShell:

~~~powershell
Test-NetConnection rabbitmq.internal -Port 5672
~~~

Ví dụ trên Linux, nếu có `nc`:

~~~bash
nc -vz -w 5 rabbitmq.internal 5672
~~~

Hai lệnh trên chỉ kiểm tra **khả năng thiết lập TCP**, không xác thực người dùng, vhost hoặc chứng minh AMQP handshake thành công.

**Tránh đặt timeout vô hạn:** một đường mạng lỗi có thể giữ thread chờ lâu, làm đầy worker pool hoặc khiến ứng dụng khởi động không đúng hạn. Ngược lại, timeout quá thấp sẽ tạo lỗi giả khi broker hoặc mạng chịu tải tạm thời.

## 4. Handshake timeout: TCP mở nhưng AMQP chưa sẵn sàng

Sau khi TCP được thiết lập và TLS (nếu có) đã hoàn tất, client và broker phải thực hiện **AMQP connection handshake**. Các bước tiêu biểu của AMQP 0-9-1 bao gồm `connection.start`, `connection.start-ok`, `connection.tune`, `connection.tune-ok`, `connection.open` và `connection.open-ok`.

Trong quá trình này, hai phía:

- Thống nhất thông số như `channel-max`, `frame-max`, heartbeat.
- Xác thực thông tin đăng nhập theo cơ chế broker chấp nhận.
- Xác minh quyền mở **virtual host** mà client yêu cầu.

Nếu client gửi/nhận quá chậm, một phía ngừng phản hồi hoặc một lớp mạng can thiệp, handshake có thể hết hạn dù TCP đã kết nối được.

### 4.1. Giới hạn ở phía Java Client

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setConnectionTimeout(5_000); // TCP connect: 5 giây
factory.setHandshakeTimeout(10_000); // AMQP 0-9-1 handshake: 10 giây
~~~

`setHandshakeTimeout` áp dụng cho giai đoạn bắt tay AMQP; nó **không** giới hạn thời gian xử lý `basic.publish`, chờ publisher confirm hay xử lý message ở consumer.

### 4.2. Giới hạn ở phía RabbitMQ broker

Trong cấu hình **rabbitmq.conf**, quản trị viên có thể đặt:

~~~ini
# Giới hạn hoàn tất AMQP handshake, mili giây
handshake_timeout = 10000

# Giới hạn bắt tay TLS ở phía broker, mili giây
# Chỉ có tác dụng khi sử dụng TLS listener.
ssl_handshake_timeout = 5000
~~~

Đây là **hai giai đoạn khác nhau**: TLS handshake diễn ra trước AMQP handshake. Tham số ở phía broker không tự thay đổi timeout client. Nếu broker cho phép 10 giây nhưng client chờ 30 giây, broker vẫn có thể ngắt phiên bắt tay sau giới hạn của chính broker. Ngược lại, nếu client giới hạn ngắn hơn thì client có thể bỏ cuộc trước.

**Sai thông tin đăng nhập hoặc thiếu quyền vhost** thường dẫn tới lỗi xác thực/ủy quyền và đóng kết nối; không nên mặc định quy mọi lỗi kết nối sau TCP thành handshake timeout. Một số lỗi thường xuất hiện trong broker log dưới dạng `ACCESS_REFUSED`, còn lỗi hết hạn bắt tay có thông báo tương ứng với trạng thái đàm phán.

### 4.3. Khi nào cần tăng handshake timeout?

Chỉ cân nhắc khi đã xác nhận các client hợp lệ **thường xuyên không hoàn tất handshake trong giới hạn mặc định** do tài nguyên hoặc mạng thực sự bị ràng buộc. Hãy kiểm tra CPU, scheduler, TLS, proxy, tải broker, xác thực bằng backend bên ngoài và sự khác biệt thời gian giữa các giai đoạn. Tăng giới hạn vô điều kiện có thể che giấu sự cố khiến nhiều connection chưa hoàn tất được giữ lâu hơn.

## 5. Channel RPC timeout: chờ phản hồi từ thao tác AMQP đồng bộ

Sau khi connection mở thành công, ứng dụng tạo **channel**. Một connection có thể chứa nhiều channel; các channel chia sẻ TCP connection nhưng giữ trạng thái giao thức riêng. Các phương thức như `queueDeclare`, `exchangeDeclare`, `queueBind`, `channel.open` thường cần broker trả về phản hồi tương ứng.

Java Client có **channel RPC continuation timeout** để hạn chế thời gian chờ phản hồi cho kiểu thao tác này:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setChannelRpcTimeout(15_000); // ms

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    channel.queueDeclare("demo.jobs", true, false, false, null);
    System.out.println("Queue đã được broker xác nhận declare");
}
~~~

Khi RPC timeout, ứng dụng **không nên mặc định rằng broker chắc chắn chưa xử lý thao tác**. Có thể broker đã tạo queue hoặc binding nhưng phản hồi về trễ, thất lạc do đứt kết nối hoặc client đã ngừng chờ. Trước khi thử lại, cần kiểm tra trạng thái kết nối/channel và tính lặp an toàn của thao tác.

Đối với Spring Boot:

~~~yaml
spring:
  rabbitmq:
    channel-rpc-timeout: 15s
~~~

**Giới hạn quan trọng:** `channel-rpc-timeout` **không phải timeout cho mọi lệnh trên channel**. Ví dụ `basicPublish` chủ yếu gửi dữ liệu theo cơ chế bất đồng bộ; không có một phản hồi đồng bộ cho mỗi lệnh publish trừ khi ứng dụng bật và theo dõi publisher confirms theo cơ chế riêng.

## 6. Publisher confirm timeout: đã gửi nhưng broker xác nhận chậm

Trong hệ thống gửi thông điệp quan trọng, publisher thường bật **publisher confirms** để biết broker đã nhận trách nhiệm với bản tin theo cơ chế confirm. Với Java Client:

~~~java
channel.confirmSelect();
channel.basicPublish(
    "demo.events", "job.created",
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000); // ms
~~~

**Phải bật `confirmSelect()` trước khi chờ confirms.** Nếu vượt quá 5 giây, API có thể báo timeout; sự kiện đó chỉ nói rằng **client chưa nhận được xác nhận đúng hạn**, không chứng minh RabbitMQ chưa nhận hoặc chưa lưu thông điệp. Nếu publisher gửi lại ngay, hệ thống có thể có **thông điệp trùng lặp**.

Để vận hành đúng:

1. Xác định timeout confirm dựa trên latency quan sát thực tế, loại queue (ví dụ quorum queue) và tình trạng tải.
2. Lưu `eventId` hoặc khóa nghiệp vụ ổn định để consumer có thể xử lý **idempotent**.
3. Khi nhận nack, mất connection hoặc quá hạn, đưa vào quy trình retry **có giới hạn và backoff**; kết quả publish lần trước có thể ở trạng thái không chắc chắn.
4. Sử dụng publisher returns/`mandatory` khi cần phát hiện thông điệp vào exchange nhưng **không có queue nhận**. Publisher confirm **không tự bảo đảm định tuyến** và **không có nghĩa consumer đã xử lý xong**.

Nếu ghi database rồi mới publish, còn cần xét **transactional outbox** hoặc cơ chế tin cậy tương ứng để không mất sự kiện trong khoảng giữa database commit và publish.

## 7. Request/reply timeout: chờ kết quả nghiệp vụ

Khi ứng dụng dùng RabbitMQ theo mô hình **request/reply**, publisher gửi yêu cầu và chờ một **reply message** từ phía xử lý. Đây là thời gian chờ ở tầng ứng dụng, khác với TCP connection, AMQP handshake, channel RPC và publisher confirms.

Spring AMQP hỗ trợ `RabbitTemplate.convertSendAndReceive(...)`. Cấu hình:

~~~yaml
spring:
  rabbitmq:
    template:
      reply-timeout: 5s
~~~

Ví dụ:

~~~java
Object reply = rabbitTemplate.convertSendAndReceive(
    "rpc.requests", "pricing.calculate", request
);
if (reply == null) {
    // Không nhận được reply đúng thời hạn;
    // chưa thể kết luận consumer chưa thực thi.
    throw new IllegalStateException("Pricing request timed out");
}
~~~

Trong đường xử lý thông thường của Spring AMQP, hết thời gian chờ reply có thể trả về `null` (trong các điều kiện khác cũng có thể ném exception). **Bên nhận vẫn có thể đang xử lý**, và reply đến muộn có thể bị bỏ qua. Vì vậy, request/reply qua broker không biến hệ thống thành một giao dịch đồng bộ có khả năng hủy công việc từ xa khi timeout.

Khi công việc mất nhiều thời gian, nên cân nhắc **job ID + thông báo kết quả bất đồng bộ**, thay vì chặn request HTTP và chờ reply quá lâu. Nếu retry yêu cầu, phải có khóa idempotency để tránh xử lý nghiệp vụ hai lần.

## 8. Consumer acknowledgement timeout và thời gian xử lý message

Consumer nhận message từ queue rồi mới ack hoặc nack. Thời gian xử lý có thể chịu ảnh hưởng của database, HTTP API bên ngoài và CPU. Cơ chế giới hạn thời gian consumer chưa ack do **broker** áp dụng là một loại timeout khác.

Trong `rabbitmq.conf`, tên cấu hình phổ biến là:

~~~ini
# Ví dụ giới hạn 30 phút, đơn vị mili giây
consumer_timeout = 1800000
~~~

**Hành vi phụ thuộc phiên bản RabbitMQ và loại queue.** Trong RabbitMQ 4.2 và trước đó, cơ chế delivery acknowledgement timeout được mô tả cho các consumer/queue hỗ trợ; broker có thể đóng channel với `PRECONDITION_FAILED` và các delivery chưa ack được đưa lại vào queue. **Từ RabbitMQ 4.3, tài liệu chính thức giới hạn cơ chế này cho quorum queues**; với AMQP 0-9-1, consumer có thể bị hủy hoặc channel đóng tùy khả năng client và cấu hình, các delivery sẽ được giao lại. Vì vậy cần kiểm tra đúng phiên bản broker đang dùng trước khi dựa vào cơ chế này.

Đây **không phải** cơ chế hẹn giờ hủy một Java method đang xử lý. Nếu xử lý database hoặc API bị treo, broker timeout có thể thu hồi delivery để giao lại trong khi tác vụ cũ chưa dừng. Do đó:

- Đặt timeout cụ thể cho HTTP client, database và các dependency mà consumer gọi.
- Chọn prefetch phù hợp để tránh giữ quá nhiều delivery chưa ack.
- Ack **sau** khi xử lý thành công theo chiến lược manual ack hoặc chế độ listener container phù hợp.
- Dùng idempotency để chịu được redelivery; áp dụng retry có giới hạn và DLQ với message lỗi.
- Với công việc thực sự rất dài, cân nhắc chia nhỏ công việc hoặc lưu job state, không chỉ tăng `consumer_timeout`.

**Không nhầm với publisher confirm:** confirm được broker gửi cho bên publish, còn acknowledgement được consumer gửi cho broker sau khi nhận delivery.

## 9. Heartbeat không thay thế connection và operation timeout

**AMQP heartbeat** được thương lượng trong quá trình mở connection và dùng để phát hiện peer hoặc đường truyền không còn phản hồi. Với RabbitMQ Java Client:

~~~java
factory.setRequestedHeartbeat(30); // giây, không phải mili giây
~~~

Trong Spring Boot:

~~~yaml
spring:
  rabbitmq:
    requested-heartbeat: 30s
~~~

Heartbeat được thương lượng giữa hai phía, nên thời gian thực tế có thể khác giá trị client đề nghị. Khi connection nhàn rỗi, các heartbeat frame giúp duy trì lưu lượng; cơ chế này cũng hỗ trợ phát hiện kết nối chết do mất mạng hoặc proxy.

| Hiện tượng | Heartbeat có giải quyết trực tiếp không? |
| --- | --- |
| Broker không thể mở socket TCP ngay từ đầu | **Không**; dùng connection timeout và chẩn đoán mạng |
| AMQP handshake không hoàn tất | **Không**; dùng handshake timeout và kiểm tra xác thực/giao thức |
| `queueDeclare` chờ phản hồi quá lâu | **Không**; dùng channel RPC timeout |
| Consumer còn kết nối nhưng xử lý một message 15 phút | **Không**; heartbeat không giới hạn thời gian nghiệp vụ |
| Connection mất kết nối ngầm sau khi mở | **Có thể phát hiện** qua mất heartbeat, kết hợp TCP/network recovery |
| Publisher đợi confirm quá lâu | **Không**; cần timeout confirm riêng |

Giá trị heartbeat quá thấp có thể tạo **false positive** khi GC pause, scheduler thiếu CPU, mạng tắc nghẽn hoặc broker bị flow control. RabbitMQ khuyến cáo không tùy tiện hạ xuống vài giây hoặc tắt heartbeat. Một heartbeat timeout khoảng **5–20 giây** phù hợp với nhiều môi trường, nhưng vẫn phải kiểm chứng theo tải và độ ổn định mạng thực tế.

## 10. Ví dụ đầy đủ với RabbitMQ Java Client

Ví dụ dưới đây dùng AMQP 0-9-1 Java Client. Giả định broker đã có virtual host **/lab** và user được phép khai báo topology. Mọi giá trị timeout đều được đặt tường minh để dễ quan sát; **không nên sao chép các giá trị này như một chuẩn production**.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RabbitTimeoutDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        factory.setConnectionTimeout(5_000);     // TCP connect: 5s
        factory.setHandshakeTimeout(10_000);     // AMQP handshake: 10s
        factory.setChannelRpcTimeout(15_000);    // Declare/bind RPC: 15s
        factory.setRequestedHeartbeat(30);       // Heartbeat: 30s

        try (Connection connection = factory.newConnection("timeout-demo");
             Channel channel = connection.createChannel()) {

            // Các lệnh declare/bind chờ phản hồi AMQP đồng bộ.
            channel.exchangeDeclare("lab.events", "direct", true);
            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.queueBind("lab.jobs", "lab.events", "jobs.created");

            // Publisher confirm là một cơ chế riêng.
            channel.confirmSelect();
            byte[] body = "JOB-2026-001".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                "lab.events", "jobs.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN, body
            );
            channel.waitForConfirmsOrDie(5_000); // 5s chờ confirm

            System.out.println("Broker confirmed publication");
        }
    }
}
~~~

Phải cấp biến môi trường **RABBITMQ_USER** và **RABBITMQ_PASSWORD** cho tiến trình Java. Ví dụ tạo một connection và channel trong một luồng, đóng chúng bằng `try-with-resources`. Trong ứng dụng chạy liên tục, nên **tái sử dụng connection**, mở/đóng channel hợp lý hoặc dùng connection/channel cache của Spring AMQP, thay vì mở một TCP connection cho mỗi message.

### Đọc kết quả đúng

| Trường hợp | Ý nghĩa |
| --- | --- |
| Timeout tại `newConnection()` trước TCP | Không thiết lập được đường TCP trong thời gian cho phép |
| Timeout tại `newConnection()` trong AMQP handshake | TCP/TLS có thể đã xong nhưng AMQP connection chưa mở hoàn chỉnh |
| Timeout khi `exchangeDeclare` hoặc `queueBind` | Channel RPC chưa nhận phản hồi đúng hạn |
| Timeout tại `waitForConfirmsOrDie` | Chưa thấy publisher confirm đúng hạn; trạng thái publish có thể chưa xác định |
| In được `Broker confirmed publication` | Broker đã confirm; chưa có nghĩa consumer xử lý thành công |

Java Client cũng có cơ chế automatic connection recovery ở các phiên bản hỗ trợ. Recovery giúp dựng lại connection/topology trong một số tình huống, **không tự biến một publish đang chờ confirm thành exactly-once**. Lỗi khởi tạo connection lần đầu cần được xử lý bằng chiến lược retry phía ứng dụng hoặc cơ chế khởi động thích hợp.

## 11. Cấu hình Spring Boot / Spring AMQP

Với `spring-boot-starter-amqp`, ví dụ `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}

    connection-timeout: 5s
    channel-rpc-timeout: 15s
    requested-heartbeat: 30s

    # Bật publisher confirms/returns cho luồng cần theo dõi kết quả.
    publisher-confirm-type: correlated
    publisher-returns: true

    template:
      reply-timeout: 5s
      mandatory: true

    cache:
      channel:
        size: 20
        checkout-timeout: 2s
~~~

Hai placeholder username/password phải được thay bằng tham chiếu biến môi trường hoặc secret thực tế; không hardcode thông tin nhạy cảm vào file được commit.

Trong ví dụ:

- **connection-timeout** giới hạn thiết lập TCP connection.
- **channel-rpc-timeout** giới hạn thời gian chờ phản hồi của các phương thức RPC trên channel.
- **requested-heartbeat** yêu cầu giá trị heartbeat khi thương lượng.
- **publisher-confirm-type** bật correlated publisher confirms; ứng dụng vẫn cần sử dụng `CorrelationData`/callback hoặc future theo API đang dùng để quan sát kết quả.
- **publisher-returns** và **template.mandatory** hỗ trợ phát hiện message không định tuyến được; ứng dụng vẫn phải xử lý return callback/trạng thái thích hợp.
- **template.reply-timeout** áp dụng cho thao tác request/reply như `convertSendAndReceive`, **không phải timeout chung của `convertAndSend`**.
- **cache.channel.checkout-timeout** là thời gian **chờ lấy channel trong ứng dụng** khi cache đã đạt giới hạn và được cấu hình giới hạn, không phải chờ RabbitMQ trả lời.

**Handshake timeout phía client Java** có thể cần cấu hình qua customizer hoặc tùy biến native `com.rabbitmq.client.ConnectionFactory` trong ứng dụng Spring Boot, tùy phiên bản autoconfiguration. Không nên nhầm nó với `spring.rabbitmq.connection-timeout`; nếu không có property trực tiếp trong phiên bản Boot đang dùng, cần kiểm tra khả năng tùy biến connection factory tương ứng.

### 11.1. Phân biệt local channel checkout và channel RPC

Giả sử Spring có `cache.channel.size: 20` và `checkout-timeout: 2s` dương. Khi tối đa 20 channel được cấp theo chính sách cache và không có channel rảnh, một thread chờ lấy channel có thể quá hạn sau 2 giây **trước khi gửi bất kỳ lệnh AMQP nào**. Lúc này, tăng `channel-rpc-timeout` sẽ không giải quyết nguyên nhân.

Ngược lại, nếu đã mượn được channel nhưng broker không phản hồi `queue.declare`, cần điều tra channel RPC, tình trạng connection, broker load hoặc quy tắc quyền. Hãy xem số lượng connection/channel, mức sử dụng cache và stack trace trước khi đổi cấu hình.

## 12. Thiết kế timeout theo ngân sách thời gian nghiệp vụ

Một request HTTP có thể đặt yêu cầu trả lời trong 2 giây, trong khi một thao tác request/reply qua RabbitMQ lại chờ 30 giây. Nếu request HTTP chờ trực tiếp kết quả đó, thiết kế sẽ vượt quá giới hạn của API.

Với luồng đồng bộ có deadline tổng `B`, hãy phân bổ ngân sách cho các bước cần chờ:

\[
B \ge T_{\mathrm{connect}} + T_{\mathrm{handshake}} + T_{\mathrm{operation}} + T_{\mathrm{retry/backoff}} + T_{\mathrm{overhead}}
\]

Đây là **mô hình ngân sách trong trường hợp đường đi tuần tự**, không phải khẳng định mọi lần giao tiếp đều phải đi qua cả ba timeout: khi connection đã được tái sử dụng, connect/handshake thường không nằm trên đường xử lý message. Các hoạt động song song cũng có thời gian tổng khác phép cộng đơn giản.

Ví dụ: nếu API bắt buộc trả kết quả sau 3 giây nhưng phải gọi RPC xử lý 8 giây, tăng `reply-timeout` lên 15 giây chỉ khiến thread chờ lâu hơn. Có thể chuyển thành mô hình **trả job ID ngay → xử lý nền → thông báo kết quả khi hoàn tất**.

Khi chọn timeout:

1. Đo **p50/p95/p99** latency của từng giai đoạn, kể cả lúc broker chịu tải và lúc chuyển node.
2. Lấy giới hạn từ yêu cầu nghiệp vụ: API cần phản hồi nhanh, còn việc chạy nền có thể chịu trễ lâu hơn.
3. Tính số lần retry, exponential backoff, jitter và thời gian recovery vào tổng ngân sách.
4. Đặt giới hạn ở mọi dependency mà consumer gọi; một lệnh HTTP/SQL không timeout có thể giữ delivery chưa ack rất lâu.
5. Thiết kế idempotency khi timeout để xử lý **kết quả không chắc chắn**.
6. Theo dõi timeout theo nhóm nguyên nhân; tăng timeout chỉ khi có số liệu cho thấy công việc hợp lệ thường xuyên hoàn tất muộn.

### Kịch bản cần đặc biệt chú ý: retry sau timeout

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    P->>R: Publish eventId=E-001
    R->>C: Deliver E-001
    Note over P,R: Confirm về trễ hoặc mất kết nối
    P--xR: Hết hạn chờ confirm
    P->>R: Retry E-001
    R->>C: Có thể deliver E-001 lần nữa
    Note over C: Dùng eventId/idempotency để tránh tác dụng phụ kép
~~~

**Timeout chỉ xác định thời gian người gọi sẵn sàng chờ; nó không tự hủy thao tác ở broker hoặc consumer.** Vì vậy, retry mà không có deduplication có thể tạo đơn hàng, thanh toán hoặc thông báo trùng lặp.

## 13. Chẩn đoán timeout bằng log và chỉ số

| Triệu chứng quan sát | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| `Connect timed out` | DNS, route, firewall, port/listener, tải kết nối | Xử lý đường mạng, đo TCP connect thực tế |
| `Connection refused` | Broker/listener chưa chạy hoặc cổng sai | Kiểm tra host/port và listener |
| `UnknownHostException` | DNS, service discovery | Kiểm tra tên và bản ghi DNS |
| `SSLHandshakeException` | CA, chứng chỉ, hostname, TLS version | Kiểm tra TLS độc lập với AMQP |
| AMQP `handshake timeout` | Broker log handshake, tải broker, backend xác thực | Xác định bên đóng kết nối và giai đoạn bị chậm |
| `ACCESS_REFUSED` | User/password, vhost, quyền configure/write/read | Sửa định danh/quyền đúng phạm vi |
| `channel RPC timeout` | Phương thức declare/bind, trạng thái channel, broker log | Kiểm tra phản hồi RPC và quyền/tải |
| `publisher confirm timeout` | Unconfirmed messages, disk alarm, replication, mạng | Điều tra broker và xử lý retry có idempotency |
| Request/reply trả `null` | Reply queue, correlation, consumer latency, `reply-timeout` | Kiểm tra đường reply và deadline nghiệp vụ |
| `AmqpTimeoutException` khi mượn channel | Spring channel cache và `checkout-timeout` | Kiểm tra channel leak, concurrency và giới hạn cache |
| Consumer delivery timeout | Delivery chưa ack, độ dài job, phiên bản/loại queue | Kiểm tra xử lý lâu, prefetch, ack và redelivery |
| Mất connection vì heartbeat | GC pause, event loop bị nghẽn, mạng, proxy, broker flow control | Kiểm tra heartbeat đã thương lượng và thời gian mất traffic |

Những lệnh quản trị thường hữu ích khi có quyền trên broker:

~~~bash
# Kiểm tra broker đang mở listener AMQP/TLS nào.
rabbitmq-diagnostics listeners

# Xem connection/channel hiện có và trạng thái hoạt động.
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged

# Theo dõi queue đang chờ xử lý và delivery chưa ack.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Trong Docker, có thể chạy lệnh qua `docker exec <container> ...`; trong Kubernetes, dùng cơ chế truy cập pod được tổ chức cho phép. Lệnh CLI phụ thuộc quyền và phiên bản RabbitMQ.

Khi điều tra, nên log/trace ít nhất **tên broker, vhost, connection name, loại thao tác, thời gian bắt đầu, elapsed time, exception class, correlation ID hoặc eventId**. Không ghi password, token hay nội dung message chứa dữ liệu nhạy cảm.

### Kiểm thử có chủ đích

Trong môi trường lab tách biệt:

- Thử hostname không tồn tại hoặc port không lắng nghe để phân biệt lỗi DNS, refused và connect timeout.
- Thử tài khoản hoặc vhost sai để thấy lỗi xác thực/ủy quyền, không nhầm với timeout.
- Tạm dừng xử lý reply của một consumer để kiểm tra `reply-timeout`; quan sát reply muộn.
- Gây chậm broker hoặc mạng **có kiểm soát** để quan sát publisher confirm timeout và trạng thái publish không chắc chắn.
- Dùng listener xử lý chậm để kiểm tra backlog, `messages_unacknowledged` và cơ chế ack timeout phù hợp phiên bản/queue.

Không thử nghiệm phá mạng, tắt node hay xóa tài nguyên trên cluster production nếu chưa có quy trình vận hành và phạm vi cho phép.

## 14. Các hiểu lầm thường gặp

**“Chỉ cần tăng connection timeout là hết mọi lỗi chậm.”** Sai: giới hạn TCP connect không điều chỉnh thời gian chờ AMQP handshake, channel RPC, publisher confirm hoặc reply.

**“TCP đã kết nối nghĩa là RabbitMQ đã chấp nhận ứng dụng.”** Sai: TLS, authentication, AMQP negotiation và vhost authorization có thể chưa hoàn tất.

**“Publisher confirm timeout nghĩa là message chắc chắn bị mất.”** Sai: timeout nghĩa là chưa nhận được kết quả đúng hạn; broker có thể đã xử lý. Cần có retry phù hợp và consumer idempotent.

**“Heartbeat 30 giây sẽ hủy consumer xử lý quá 30 giây.”** Sai: heartbeat kiểm tra tình trạng connection, không phải deadline xử lý message.

**“Đã có channel RPC timeout thì `basicPublish` cũng tự đợi ack.”** Sai: publish và confirm là cơ chế riêng.

**“Hết reply timeout thì consumer dừng công việc.”** Sai: bên nhận có thể tiếp tục xử lý và gửi reply muộn.

**“Consumer ack timeout có cùng hành vi ở mọi phiên bản RabbitMQ.”** Sai: cơ chế và phạm vi queue áp dụng có thay đổi giữa các phiên bản, đặc biệt từ RabbitMQ 4.3.

## 15. Câu hỏi tự đánh giá

1. Một client báo `connect timed out\). Đã có bằng chứng AMQP handshake bắt đầu chưa? Bạn sẽ kiểm tra thành phần nào trước?
2. TCP kết nối tới broker thành công nhưng `connection.open-ok` không đến. Sự cố nằm ở loại timeout nào, và hai phía có thể cấu hình độc lập ra sao?
3. `channel.queueDeclare` hết hạn 15 giây. Có thể khẳng định queue chưa được tạo không? Vì sao?
4. Publisher không nhận confirm trong 5 giây rồi gửi lại. Consumer có thể thấy điều gì? Thiết kế nào giúp giảm tác dụng phụ trùng lặp?
5. `RabbitTemplate.convertSendAndReceive` trả về `null` do timeout. Nó có chứng minh tác vụ phía consumer chưa hoàn tất không?
6. Một consumer giữ message 10 phút trong khi heartbeat là 30 giây. Heartbeat có bắt buộc ngắt xử lý không? Cơ chế ack timeout phụ thuộc những điều kiện nào?
7. Khi thread chờ mượn channel trong cache Spring AMQP, tăng `channel-rpc-timeout` có giúp gì không?
8. Hãy đề xuất cách đo lường và phân bổ deadline khi API HTTP có giới hạn 2 giây nhưng việc xử lý nền có thể mất 30 giây.

## 16. Tài liệu tham khảo

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): kết nối, TCP, TLS và handshake timeout.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): giới hạn cấp node/connection và các giá trị mặc định.
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats): thương lượng và phát hiện kết nối chết.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): delivery acknowledgement timeout và khác biệt phiên bản.
- [RabbitMQ Java Client — ConnectionFactory API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ConnectionFactory.html): API client cho connection/handshake/channel RPC timeout.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): các thuộc tính `spring.rabbitmq.*`.
- [Spring AMQP — Request/Reply](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): reply timeout.

### Ghi nhớ

**Connection timeout** giới hạn bước tạo TCP socket; **handshake timeout** giới hạn quá trình hoàn tất bắt tay AMQP sau khi kết nối mạng phù hợp được thiết lập; còn **operation timeout** phụ thuộc loại việc đang chờ, như channel RPC, publisher confirm, request/reply hoặc lấy channel từ cache. **Heartbeat** phát hiện kết nối chết và **consumer acknowledgement timeout** kiểm soát delivery chưa được xác nhận theo phiên bản/kiểu queue; cả hai không thay thế deadline nghiệp vụ. Hệ thống RabbitMQ đáng tin cậy cần quan sát đúng giai đoạn lỗi, chọn timeout theo ngân sách thời gian và kết hợp publisher confirms, consumer acknowledgements, retry có giới hạn, dead-letter, idempotency, giới hạn tải, bảo mật và vận hành cluster.
