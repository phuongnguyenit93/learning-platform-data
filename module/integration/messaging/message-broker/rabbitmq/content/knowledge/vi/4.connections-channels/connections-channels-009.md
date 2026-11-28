# Tái sử dụng kết nối và phân chia channel theo luồng xử lý

**Chương:** Kết nối và channel  
**Module:** RabbitMQ — thiết kế hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing; gửi nhận bằng Java/Spring AMQP và các cơ chế tin cậy như publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, kiểm soát tải, bảo mật, vận hành cụm.

Trong một ứng dụng gửi hàng nghìn thông điệp mỗi giây, việc tạo một kết nối TCP mới cho mỗi message gây tốn thời gian bắt tay, xác thực, TLS và tài nguyên ở cả client lẫn broker. Nhưng dùng **một channel duy nhất cho tất cả thread** cũng nguy hiểm: RabbitMQ Java client không bảo đảm mọi thao tác channel đều an toàn khi gọi đồng thời, và trộn publisher confirm với consumer acknowledgement làm việc theo dõi kết quả phức tạp hơn.

Cách tiếp cận thực dụng là **tái sử dụng connection lâu dài, phân chia channel theo luồng xử lý và quản lý vòng đời của mỗi channel rõ ràng**. Bài học giải thích khi nào nên dùng một connection, khi nào nên tách thêm connection, cách tổ chức Java client và Spring AMQP, và cách kiểm tra thực tế để điều chỉnh theo tải.

> **Phạm vi kỹ thuật:** các ví dụ trực tiếp dùng RabbitMQ **AMQP 0.9.1** và Java client `com.rabbitmq:amqp-client`. Thuật ngữ `Channel` của AMQP 0.9.1 khác với `Session/Link` của AMQP 1.0 và các API Stream.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa **Connection** (kết nối TCP đến broker) và **Channel** (phiên giao tiếp logic được multiplex trên connection).
- Xác định vòng đời connection/channel thích hợp cho publisher, consumer, topology manager và các worker chạy song song.
- Phân biệt **chia sẻ connection** với **chia sẻ channel**, đặc biệt khi có nhiều Java thread.
- Hiểu vì sao publisher confirm và delivery acknowledgement phải được xử lý trong phạm vi channel tương ứng.
- Viết ví dụ Java có một connection dùng chung và channel riêng cho publisher worker/consumer.
- Sử dụng `CachingConnectionFactory`, `RabbitTemplate` và `@RabbitListener` của Spring AMQP đúng mục đích.
- Nhận biết giới hạn `max_channels_per_connection`, hiện tượng channel churn/leak, connection flow control và cách quan sát trên broker.
- Ra quyết định khi cần tách thêm connection để cô lập producer và consumer, hay khi cần giới hạn số channel/worker.

## 2. Connection và channel có vai trò khác nhau

### 2.1. Một connection là một kết nối TCP

Khi Java client gọi `ConnectionFactory.newConnection()`, ứng dụng phải thiết lập kết nối mạng tới RabbitMQ, thương lượng tham số giao thức, xác thực và có thể thực hiện bắt tay TLS. Connection giữ thông tin host/node, vhost, user, heartbeat, trạng thái kết nối và kênh giao tiếp vật lý.

Theo [RabbitMQ Connections](https://www.rabbitmq.com/docs/connections), giao thức được tối ưu cho **kết nối lâu dài**. Không nên tạo connection cho từng yêu cầu HTTP, từng message hoặc từng lần callback consumer.

### 2.2. Channel là luồng logic bên trong connection

Sau khi mở connection, ứng dụng gọi `connection.createChannel()` để có một channel AMQP 0.9.1. Trên channel, bạn có thể:

- Khai báo exchange, queue, binding.
- Publish message và bật publisher confirm.
- Đăng ký consumer và nhận delivery.
- Gửi consumer ack/nack/reject.
- Đặt `basicQos` để giới hạn số delivery đang chờ xử lý.

Nhiều channel được **multiplex** trên cùng TCP connection, vì vậy chi phí tạo channel thường nhẹ hơn tạo connection. Dù vậy channel không miễn phí: mỗi channel chiếm tài nguyên ở broker và có giới hạn tổng số được mở.

```mermaid
flowchart TB
    APP["Ứng dụng Java"]
    APP --> CF["ConnectionFactory: cấu hình host, TLS, credentials"]
    CF --> C["Connection: 1 TCP socket / heartbeat"]
    subgraph CH["Các channel trên cùng connection"]
      P1["Channel 1: Publisher worker A"]
      P2["Channel 2: Publisher worker B"]
      R1["Channel 3: Consumer worker A"]
      R2["Channel 4: Consumer worker B"]
    end
    C --> P1
    C --> P2
    C --> R1
    C --> R2
    P1 --> X["RabbitMQ broker"]
    P2 --> X
    X --> R1
    X --> R2
```

Trong sơ đồ, bốn channel dùng chung socket. Các thao tác vẫn có phạm vi riêng theo channel như delivery tag, confirm sequence và lỗi giao thức; nhưng **cùng chịu vòng đời và khả năng truyền tải của một connection**.

### 2.3. So sánh hai cấp tài nguyên

| Tiêu chí | Connection | Channel |
|---|---|---|
| Bản chất | TCP connection tới một node RabbitMQ | Luồng AMQP logic trên connection |
| Chi phí mở | Cao hơn: mạng, xác thực, TLS/heartbeat | Thấp hơn nhưng vẫn có trao đổi giao thức và tài nguyên broker |
| Mục đích | Duy trì giao tiếp với broker | Thực hiện publish, consume, khai báo topology, ack |
| Mức chia sẻ | Có thể dùng chung giữa các thread của ứng dụng | **Tránh dùng đồng thời từ nhiều thread** |
| Khi gặp lỗi | Mất connection có thể ảnh hưởng **mọi** channel nằm trong nó | Nhiều lỗi protocol đóng **chỉ channel** gặp lỗi |
| Khi đóng | Các channel thuộc connection đều không còn dùng được | Connection vẫn có thể giữ các channel khác hoạt động |
| Giới hạn | Số kết nối, socket, file descriptor, tài nguyên node | `max_channels_per_connection` và tài nguyên channel/node |
| Khả năng cô lập | Có thể tách connection theo publisher/consumer hoặc workload | Có thể tách channel theo worker/chức năng nhưng vẫn dùng chung socket |

Ví dụ: một publisher gửi vào exchange không tồn tại có thể nhận `404 NOT_FOUND` và channel bị đóng. Connection có thể vẫn còn mở, nên channel của consumer khác không nhất thiết bị đóng. Ngược lại, khi TCP connection mất, mọi channel trên đó mất theo và client phải phục hồi.

## 3. Vì sao cần tái sử dụng connection?

Giả sử mỗi request của Order API phải publish một sự kiện `OrderCreated`.

**Thiết kế không phù hợp:**

```java
public void publishOneMessage(ConnectionFactory factory, byte[] body)
        throws Exception {
    try (Connection connection = factory.newConnection();
         Channel channel = connection.createChannel()) {
        channel.basicPublish(
                "orders.events", "order.created", null, body);
    }
}
```

Nếu phương thức trên được gọi cho mỗi đơn hàng, ứng dụng tạo/đóng TCP connection liên tục. Khi lượng đơn hàng tăng, chi phí handshake, heartbeat, tài nguyên socket và log connection churn cũng tăng mạnh. Nếu gửi xong rồi đóng connection mà không kiểm tra publisher confirm, ứng dụng còn chưa có bằng chứng đáng tin cậy về việc broker đã chấp nhận message.

**Thiết kế phù hợp hơn:**

1. Khi ứng dụng khởi động, tạo một connection dài hạn cho nhóm công việc phù hợp.
2. Tạo channel cho từng **worker lâu dài** hoặc lấy channel từ cache/pool có quản lý.
3. Gửi nhiều message qua channel được worker sở hữu; theo dõi publisher confirm trên channel đó.
4. Tạo kênh riêng cho các consumer có vòng đời dài.
5. Khi ứng dụng dừng có kiểm soát, ngừng nhận tác vụ mới, kết thúc xử lý và chờ confirm cần thiết, rồi đóng channel và connection.

```mermaid
sequenceDiagram
    participant APP as Ứng dụng
    participant C as Connection
    participant P as Publisher channel
    participant R as Consumer channel
    participant B as RabbitMQ

    APP->>B: Mở TCP/TLS, xác thực
    B-->>APP: Connection được thiết lập
    APP->>C: Tái sử dụng kết nối
    C->>P: Mở channel publisher
    C->>R: Mở channel consumer
    loop Nhiều tác vụ
        P->>B: basicPublish(...)
        B-->>P: Publisher confirm
        B->>R: basicDeliver(...)
        R-->>B: basicAck(...)
    end
    APP->>P: Hoàn tất tác vụ và đóng
    APP->>R: Cancel consumer và đóng
    APP->>C: Đóng connection
```

Tái sử dụng connection còn giúp theo dõi tên kết nối, heartbeat, trạng thái phục hồi và giới hạn kết nối từ một nơi. Không phải vì thế mà **càng ít connection càng tốt trong mọi tình huống**: nếu producer có thể bị flow control hoặc hệ thống cần cô lập nguồn tải, tách connection có thể hợp lý (Mục 6).

## 4. Nguyên tắc quan trọng nhất: không chia sẻ channel đồng thời giữa các thread

Theo [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), `Connection` có thể được nhiều thread sử dụng để tạo channel, nhưng **không nên để nhiều thread dùng đồng thời một `Channel`**.

### 4.1. Rủi ro khi nhiều publisher dùng chung một channel

Một lần publish AMQP 0.9.1 có thể gồm nhiều frame (method, content header và body). Nếu nhiều thread đồng thời gọi `basicPublish` trên cùng channel, frame có thể đan xen sai thứ tự, gây protocol exception và broker đóng connection. Kể cả khi phần publish được đồng bộ hóa, các publisher vẫn phải phối hợp mapping confirm/sequence trên cùng channel; sự phức tạp không đáng có.

**Anti-pattern:**

```java
// KHÔNG dùng theo cách này: nhiều thread đồng thời publish qua một Channel.
Channel sharedChannel = connection.createChannel();
ExecutorService pool = Executors.newFixedThreadPool(8);

for (int i = 0; i < 8; i++) {
    pool.submit(() ->
            sharedChannel.basicPublish("orders.events",
                    "order.created", null, "{}".getBytes()));
}
```

Ngoài tranh chấp, ví dụ còn thiếu đóng tài nguyên, xử lý checked exception và publisher confirm; đoạn mã cố ý minh họa **mô hình sai**, không phải chương trình hoàn chỉnh để chạy.

**Hướng an toàn:** dùng một channel riêng cho mỗi publisher worker đang thao tác, hoặc để `RabbitTemplate` cùng connection factory/cache cấp phát channel phù hợp cho từng lần sử dụng. Channel có thể chuyển chủ sở hữu theo thiết kế, nhưng phải bảo đảm không có truy cập đồng thời; cách dễ kiểm soát nhất là gắn channel với một worker lâu dài.

### 4.2. Consumer cũng không nên dùng chung channel tùy tiện

Một channel có thể đăng ký nhiều consumer, nhưng callback trên cùng channel chịu những ràng buộc điều phối và thứ tự. Nếu consumer có xử lý chậm, việc dùng chung channel thường khó quan sát hơn. Với nhiều consumer xử lý song song, **một channel riêng cho mỗi consumer xử lý độc lập** là thiết kế dễ quản lý.

Giả sử một consumer nhận `deliveryTag = 42` trên channel A. Delivery tag có hiệu lực **chỉ trên channel A**. Gọi:

```java
channelB.basicAck(42L, false);
```

sẽ không xác nhận delivery tương ứng trên A; broker có thể báo `PRECONDITION_FAILED - unknown delivery tag` và đóng channel B. Khi chuyển việc xử lý sang thread khác, cần giữ đúng channel nhận delivery để ack.

### 4.3. Cẩn trọng với `multiple=true` và callback đa luồng

`channel.basicAck(tag, true)` có nghĩa ack **tất cả delivery chưa ack có tag không lớn hơn `tag` trên cùng channel**. Nếu bạn giao nhiều delivery trên một channel cho các thread xử lý độc lập, thread hoàn thành sau chưa chắc có tag lớn hơn một cách phù hợp; ack `multiple=true` có thể xác nhận cả message chưa xử lý hoặc dẫn đến ack trùng.

Với consumer xử lý đa luồng, mẫu an toàn hơn là:

- Channel consumer gắn với luồng điều phối/worker xác định.
- Chỉ ack qua **đúng channel** đã nhận delivery.
- Khi cần ack từ worker khác, dùng `multiple=false` và thiết kế rõ thứ tự, vòng đời channel và xử lý lỗi.
- Không chia sẻ channel cho nhiều publisher thread, không truyền channel như biến toàn cục để mọi handler gọi tùy ý.

Mã tương ứng cho một delivery:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

try {
    processIdempotently(delivery.getBody());  // nghiệp vụ do ứng dụng tự triển khai
    receivingChannel.basicAck(tag, false);   // chỉ ack delivery này
} catch (BusinessException error) {
    receivingChannel.basicNack(tag, false, false);
    // Nếu queue có DLX, message có thể được dead-letter theo cấu hình.
}
```

Đây là **minh họa**, chưa phải handler hoàn chỉnh: chính sách retry/DLQ, lỗi tạm thời và trường hợp `basicAck`/`basicNack` thất bại cần được thiết kế riêng. `nack(requeue=false)` khi queue không có DLX phù hợp có thể làm message bị loại bỏ.

## 5. Phân chia channel theo luồng xử lý

Từ “luồng xử lý” ở đây bao gồm worker Java, consumer của một queue, pipeline publisher hoặc một thành phần quản trị topology. Không nhất thiết tương đương 1:1 với một HTTP request.

| Luồng xử lý | Ai sở hữu channel? | Vòng đời đề xuất | Vì sao cần tách? |
|---|---|---|---|
| Publisher worker A | Worker A hoặc channel thuê từ pool | Lâu dài/theo phiên công việc, sau đó trả pool | Tránh publish đồng thời trên channel của worker B |
| Publisher worker B | Worker B | Tương tự | Confirm sequence và tác vụ của B độc lập |
| Consumer đơn hàng | Consumer/listener container A | Theo vòng đời consumer | Ack đúng delivery tag và xử lý backpressure riêng |
| Consumer email | Consumer/listener container B | Theo vòng đời consumer | Email chậm không trực tiếp khóa callback đơn hàng |
| Khai báo topology/admin | Thành phần setup hoặc channel tạm có quản lý | Khi khai báo, có thể đóng sau khi hoàn tất | Lỗi khai báo không nên làm hỏng channel consumer lâu dài |
| Tác vụ bảo trì một lần | Một channel riêng, được đóng đúng cách | Ngắn hạn theo thao tác | Tránh can thiệp channel production đang nhận/gửi |

### 5.1. Khi nào dùng một channel mỗi worker, khi nào dùng pool?

**Một channel cho mỗi worker lâu dài** dễ hiểu khi số worker cố định hoặc không nhiều. Chẳng hạn, 4 thread publisher liên tục gửi và 6 consumer xử lý: có thể có khoảng 10 channel hoạt động, phân bố theo số connection phù hợp. Đây là **ví dụ bố trí**, không phải ngưỡng hiệu năng chuẩn.

**Channel pool/cache** phù hợp khi có nhiều request ngắn không cần giữ channel suốt vòng đời request. Các thread mượn channel, thực hiện tác vụ, rồi trả lại. Điều kiện bắt buộc là **một channel không được cho hai caller mượn đồng thời**. Channel phải được trả về kể cả khi callback ném lỗi.

**Không nên mở/đóng channel cho từng message** nếu có thể dùng lại; tạo channel vẫn là thao tác tốn tài nguyên và round trip.

### 5.2. Channel không đồng nghĩa với worker hoặc tốc độ xử lý

Tạo 100 channel không tự động làm ứng dụng xử lý nhanh hơn 10 lần. Hiệu quả còn phụ thuộc số consumer thực, tốc độ business logic, prefetch, CPU, database, giới hạn mạng, broker flow control và topology. Nhiều channel nhàn rỗi chỉ tạo thêm tài nguyên phải quản lý.

### 5.3. Prefetch và giới hạn số message đang xử lý

Khi consumer dùng manual acknowledgement, `basicQos(n)` giới hạn số message được broker giao nhưng chưa ack theo phạm vi áp dụng. RabbitMQ thường áp dụng giá trị prefetch cho **từng consumer** trong AMQP 0.9.1 theo hành vi RabbitMQ, vì vậy cần hiểu chính xác cấu hình nếu đặt nhiều consumer trên một channel.

Ví dụ:

```java
Channel consumerChannel = connection.createChannel();
consumerChannel.basicQos(10); // Giới hạn delivery đang chờ ack.
consumerChannel.basicConsume("orders.work", false, callback, cancelCallback);
```

Nếu có 4 consumer với prefetch 10, số delivery đang chờ ack ở mức xấp xỉ tối đa **40** cho nhóm đó khi không có giới hạn khác, nhưng không có nghĩa 40 message được xử lý CPU đồng thời. Cần tính năng lực xử lý và dung lượng downstream trước khi tăng concurrency/prefetch.

## 6. Chọn số connection: mặc định dùng chung hay tách publisher/consumer?

RabbitMQ cho phép nhiều channel trên một connection; trong ứng dụng nhỏ có thể bắt đầu bằng **một connection dài hạn**. Tuy nhiên, tất cả channel trên connection đó đều chia sẻ TCP socket, heartbeat và trạng thái kết nối.

### 6.1. Mẫu A — Một connection, nhiều channel

```mermaid
flowchart LR
    subgraph APP["Ứng dụng đơn giản"]
        CP["Publisher channel"]
        CC["Consumer channel"]
        CA["Admin channel"]
    end
    CP --> CN["1 TCP connection"]
    CC --> CN
    CA --> CN
    CN <--> R["RabbitMQ node"]
```

Ưu điểm: ít socket, dễ quản lý lifecycle, phù hợp lab hoặc dịch vụ tải nhẹ/ổn định.

Giới hạn: mất connection khiến cả producer/consumer trên connection đó phải phục hồi; flow control từ publisher có thể ảnh hưởng những thao tác khác sử dụng chung connection.

### 6.2. Mẫu B — Tách connection cho publisher và consumer

```mermaid
flowchart LR
    subgraph APP["Ứng dụng vừa/đang chịu tải"]
        P1["Publisher channel A"]
        P2["Publisher channel B"]
        C1["Consumer channel A"]
        C2["Consumer channel B"]
    end
    P1 --> PC["Publisher connection"]
    P2 --> PC
    C1 --> CC["Consumer connection"]
    C2 --> CC
    PC --> R["RabbitMQ broker/cluster"]
    CC --> R
```

Theo [RabbitMQ Connections — Flow Control](https://www.rabbitmq.com/docs/connections), khi publisher tạo tải cao, broker có thể áp dụng flow control lên connection gửi. Tách connection cho publisher và consumer giúp giảm nguy cơ luồng publish gây ảnh hưởng tới các thao tác nhận/ack trên connection consumer.

Ưu điểm: phân vùng nguồn tải, dễ quan sát và đặt tên, có thể quản lý cấu hình phục hồi/circuit breaker riêng; giảm một số ảnh hưởng chéo do flow control.

Đổi lại: tăng socket, TLS sessions, file descriptors, bộ nhớ, số callback thread. Không tạo hàng nghìn connection chỉ để tăng throughput khi bottleneck thật nằm ở database hoặc queue.

### 6.3. Mẫu C — Nhiều nhóm connection theo nhiệm vụ đặc biệt

Một hệ thống lớn có thể tách connection cho publisher bulk, publisher giao dịch cần xác nhận chặt, consumer độ trễ thấp và consumer batch. Chỉ làm khi có **bằng chứng vận hành** như flow control, độ trễ confirm, độ trễ ack, giới hạn tài nguyên hoặc yêu cầu cô lập.

Không gộp các thông điệp có SLA và quyền truy cập khác nhau một cách tùy tiện. Khi cần quyền/vhost riêng, sử dụng connection với credentials/vhost phù hợp, vì một connection gắn với một vhost xác định.

**Quy tắc ra quyết định:**

1. Bắt đầu với connection dài hạn và channel riêng cho từng luồng thực thi.
2. Đo số channel, tốc độ tạo/đóng channel, publisher confirm latency, consumer lag, `unacked` và trạng thái flow control.
3. Tách publisher/consumer connection nếu thấy tranh chấp hoặc muốn cô lập tác vụ gửi nhận; thay đổi concurrency và cache dựa trên phép đo.
4. Giữ số connection/channel đủ dùng và đặt giới hạn có kiểm soát; quá nhiều channel không giải quyết được sự thiếu năng lực ở consumer.

## 7. Ví dụ Java hoàn chỉnh: một connection, các publisher worker dùng channel riêng

Ví dụ tạo **hai publisher worker**, mỗi worker dùng một channel trong suốt vòng gửi **ba message**, và một consumer nhận trên channel riêng. Tổng cộng sáu message được gửi/nhận qua một TCP connection.

### 7.1. Môi trường thử nhanh

Cần JDK tương thích Java client, dependency `com.rabbitmq:amqp-client` dòng được hỗ trợ, và RabbitMQ AMQP 0.9.1 đang chạy trên `localhost:5672`. Nếu chưa có broker lab, có thể chạy **một RabbitMQ container riêng chỉ cho bài này**:

```shell
docker run -d --name rabbitmq-channels-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=labuser -e RABBITMQ_DEFAULT_PASS=labpass rabbitmq:4.4.1-management
```

Port có thể phải đổi nếu đã có broker khác chiếm cổng; đồng thời cập nhật host port trong client. Tài khoản trên chỉ dùng cho lab cô lập, không dùng làm mật khẩu thực tế. Docker image chính thức có Erlang đi kèm; việc chọn và kiểm tra phiên bản RabbitMQ/Erlang phù hợp được thực hiện trong bài về môi trường lab.

Dependency Maven cho Java thuần (ví dụ một bản Java client 5.x tại thời điểm bài học):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 7.2. Chương trình minh họa

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ChannelsPerWorkerLab {
    private static final String QUEUE = "lab.channels.work";
    private static final int PUBLISHERS = 2;
    private static final int MESSAGES_PER_PUBLISHER = 3;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "labuser"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "labpass"));

        // Một TCP connection dùng chung, đặt tên để quan sát trên Management UI.
        try (Connection connection = factory.newConnection("lab-channels-app");
             Channel consumerChannel = connection.createChannel()) {

            consumerChannel.queueDeclare(QUEUE, true, false, false, null);
            consumerChannel.basicQos(10);

            CountDownLatch received =
                    new CountDownLatch(PUBLISHERS * MESSAGES_PER_PUBLISHER);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                String text = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("Received: " + text);

                // Callback dùng đúng channel nhận message.
                consumerChannel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
                received.countDown();
            };

            // autoAck=false: consumer tự xác nhận sau khi xử lý.
            consumerChannel.basicConsume(
                    QUEUE, false, onDelivery, consumerTag -> { });

            ExecutorService workers =
                    Executors.newFixedThreadPool(PUBLISHERS);
            try {
                List<Future<?>> jobs = new ArrayList<>();

                for (int workerId = 1; workerId <= PUBLISHERS; workerId++) {
                    final int id = workerId;

                    jobs.add(workers.submit(() -> {
                        // Channel này chỉ được worker hiện tại sử dụng.
                        try (Channel publisherChannel =
                                     connection.createChannel()) {

                            publisherChannel.confirmSelect();

                            for (int n = 1; n <= MESSAGES_PER_PUBLISHER; n++) {
                                String text = "worker-" + id + "/task-" + n;
                                publisherChannel.basicPublish(
                                        "", QUEUE,
                                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                                        text.getBytes(StandardCharsets.UTF_8));
                            }

                            // Mỗi worker theo dõi confirm trên channel của mình.
                            publisherChannel.waitForConfirmsOrDie(5000);
                        } catch (Exception error) {
                            throw new IllegalStateException(
                                    "Publish worker " + id + " failed", error);
                        }
                    }));
                }

                // Chuyển lỗi publisher về main thread.
                for (Future<?> job : jobs) {
                    job.get(10, TimeUnit.SECONDS);
                }

                if (!received.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Consumer chưa nhận đủ 6 message trong 15 giây");
                }
                System.out.println("DONE: published and acknowledged 6");
            } finally {
                workers.shutdown();
            }
        }
    }
}
```

Kết quả mong đợi là sáu dòng `Received: worker-X/task-Y` (thứ tự có thể khác nhau) và:

```text
DONE: published and acknowledged 6
```

**Tại sao thiết kế này an toàn hơn việc chia sẻ một channel?**

- `connection` được tạo **một lần** và dùng chung trong toàn bộ lab.
- Mỗi publisher task tạo **một channel cho toàn bộ lô ba message**, không tạo channel cho từng message; không có hai thread publish trên cùng channel.
- Publisher confirm được bật và chờ **trên đúng channel** đã publish. Confirm không khẳng định consumer đã xử lý xong.
- Consumer nhận trên channel riêng; callback gọi `basicAck(tag, false)` trên chính channel nhận.
- `CountDownLatch` chỉ hỗ trợ kiểm tra bài học; trong ứng dụng thật, vòng đời consumer thường kéo dài đến lúc ứng dụng dừng.
- Đoạn mã chưa triển khai retry, dead-letter, idempotency và xử lý lỗi callback; chưa phải mẫu production hoàn chỉnh.

**Lưu ý:** ví dụ dùng consumer xử lý cực nhanh bằng cách in log. Khi thay bằng tác vụ DB/HTTP thật, cần bao lỗi xử lý, chỉ ack sau khi cập nhật nghiệp vụ cần thiết và có kế hoạch xử lý poison message. Nếu consumer callback ném exception, latch có thể không giảm và bài lab sẽ timeout — đó là tín hiệu lỗi cần kiểm tra.

### 7.3. Nếu có 20 publisher worker?

Với pool 20 worker, cách tổ chức tương tự có thể mở khoảng 20 publisher channel hoạt động đồng thời, cộng các channel consumer/admin. Nếu hệ thống chỉ gửi lô nhỏ rồi worker kết thúc, có thể dùng pool/cache để tái sử dụng channel giữa các tác vụ. Nếu worker liên tục xử lý sự kiện, giữ channel lâu dài có thể hiệu quả hơn.

Không nhất thiết cần 20 TCP connections. Hãy đo channel churn và độ trễ publisher confirm trước khi thay đổi mô hình.

## 8. Spring AMQP: để framework quản lý connection/channel

Với Spring Boot, ứng dụng thường dùng `RabbitTemplate` để publish và `@RabbitListener` để consume. Spring AMQP sử dụng `ConnectionFactory`, thường là `CachingConnectionFactory`, để quản lý connection và cache channel. Điều này giúp nhiều request cùng dùng một bean `RabbitTemplate` mà không buộc bạn giữ một `Channel` toàn cục.

### 8.1. CachingConnectionFactory hoạt động thế nào?

Theo [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html):

- Chế độ mặc định `CacheMode.CHANNEL` thường chia sẻ một connection và quản lý cache channel.
- Channel được framework lấy ra để thực hiện công việc rồi trả về cache; listener container giữ channel theo vòng đời consumer.
- `channelCacheSize` mặc định dùng để quy định **số channel rảnh có thể cache**, chứ **không mặc định là giới hạn cứng số channel đang dùng**.
- Nếu cấu hình `channelCheckoutTimeout` lớn hơn 0, cách giới hạn/đợi channel khả dụng sẽ thay đổi; phải kiểm tra kỹ trước khi đặt ngưỡng.
- Khi dùng `CacheMode.CONNECTION`, framework có thể cache nhiều connection; số lượng connection và giới hạn phải được thiết kế riêng.

Vì vậy, thấy `channelCacheSize=25` **không có nghĩa broker không bao giờ có hơn 25 channel**. Một ứng dụng có 40 tác vụ concurrent vẫn có thể tạo hơn 25 channel hoạt động nếu không đặt giới hạn theo cơ chế hỗ trợ.

### 8.2. Cấu hình ứng dụng Spring Boot

Ví dụ `application.yml` cho một lab Spring Rabbit/AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Mật khẩu lấy từ biến môi trường SPRING_RABBITMQ_PASSWORD
    cache:
      channel:
        size: 25
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
```

Trong ví dụ, password không được lưu vào mã nguồn; đặt biến môi trường `SPRING_RABBITMQ_PASSWORD` phù hợp tài khoản lab trước khi chạy. Spring Boot tự ánh xạ biến môi trường vào cấu hình `spring.rabbitmq.password`.

**Ý nghĩa:**

- `listener.simple.concurrency=2`: khởi động với hai consumer đồng thời trong `SimpleRabbitListenerContainerFactory` khi cấu hình phù hợp.
- `max-concurrency=4`: có thể mở rộng đến bốn consumer theo các quy tắc của listener container; không mặc định luôn có bốn.
- `prefetch=10`: giới hạn số delivery chưa ack được broker gửi trước khi consumer hoàn thành, theo scope của container.
- `acknowledge-mode=auto`: **Spring container ack sau khi listener hoàn tất thành công**. Đây **không phải** broker `autoAck=true`; nếu listener lỗi, hành vi reject/requeue/dead-letter phụ thuộc cấu hình container.

Tên starter cần đúng phiên bản Spring Boot. Chẳng hạn ở dòng Spring Boot 3.x thường là `spring-boot-starter-amqp`; với Spring Boot 4.2 và RabbitMQ AMQP 0.9.1, sử dụng `spring-boot-starter-rabbitmq` theo tài liệu phiên bản tương ứng. Không thay starter AMQP 0.9.1 bằng starter AMQP 1.0 vì trùng chữ “AMQP”.

### 8.3. Gửi và nhận bằng Spring

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Configuration
class WorkQueueConfiguration {
    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("lab.channels.work").build();
    }
}

@Service
class WorkPublisher {
    private final RabbitTemplate template;

    WorkPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) {
        template.convertAndSend("", "lab.channels.work", payload);
    }
}

@Component
class WorkConsumer {
    @RabbitListener(queues = "lab.channels.work")
    public void receive(String payload) {
        // Chỉ hoàn tất sau khi nghiệp vụ đã xử lý thành công.
        System.out.println("Spring received: " + payload);
    }
}
```

Nếu hai HTTP request đồng thời gọi `WorkPublisher.publish(...)`, `RabbitTemplate` sẽ làm việc với channel được factory cấp phát/quản lý theo phạm vi lời gọi; ứng dụng không nên tự tạo `static Channel` để chia sẻ cho toàn bộ request. Ở phía consumer, listener container quản lý consumer và channel, nên lập trình viên tập trung vào xử lý nghiệp vụ và cấu hình concurrency/prefetch.

Trong production, nếu yêu cầu biết broker có chấp nhận publish và message được route vào queue hay không, cấu hình **correlated publisher confirms** và **publisher returns** phù hợp, thay vì suy điều đó chỉ từ việc `convertAndSend(...)` không ném lỗi.

### 8.4. Có cần tự tạo một CachingConnectionFactory cho mỗi thread?

Thông thường **không**. Một factory có quản lý cache đã xử lý nhu cầu dùng chung connection và cấp phát channel. Việc tạo factory/connection cho mỗi request hoặc mỗi thread làm ứng dụng tốn tài nguyên và mất lợi ích tái sử dụng.

Khi cần tách publisher connection khỏi consumer connection, Spring AMQP có hỗ trợ mô hình connection factory riêng cho publisher; nên cấu hình qua cơ chế chính thức của framework, không tự nhân bản `ConnectionFactory` trong từng service tùy tiện.

### 8.5. Lưu ý channel và transactions

Để tăng độ tin cậy, một số hệ thống sử dụng RabbitMQ publisher confirms, AMQP transaction, hoặc Spring transaction integration. Các cơ chế này khác nhau; cần biết channel có thể được cấu hình **confirm mode hoặc transactional mode**, không trộn tùy tiện. Khi giao việc qua thread khác hoặc dùng transaction synchronization, vòng đời channel còn chịu scope của transaction và listener container. Không truyền channel quản lý bởi framework ra ngoài để giữ lâu sau khi phạm vi callback đã kết thúc.

## 9. Publisher confirm và consumer ack phải thuộc đúng channel

Hai cơ chế này đều dùng “ack”, nhưng ở hai đầu khác nhau:

| Cơ chế | Phía phát sinh | Phạm vi | Xác nhận điều gì? |
|---|---|---|---|
| **Publisher confirm** | Broker gửi về publisher | Channel đã publish, dùng publish sequence/delivery tag của confirm | Broker đã nhận/xử lý publish theo semantics của queue và broker |
| **Consumer acknowledgement** | Consumer gửi về broker | Channel nhận delivery, dùng delivery tag của message | Broker được phép đánh dấu delivery đã xử lý theo xác nhận của consumer |

Ví dụ:

```mermaid
sequenceDiagram
    participant P as Publisher channel P
    participant B as RabbitMQ
    participant C as Consumer channel C
    P->>B: publish(seq=1, message M)
    B-->>P: confirm ack(seq=1)
    Note over P,B: Mốc broker xác nhận publish
    B->>C: deliver(tag=7, message M)
    C->>C: Ghi dữ liệu nghiệp vụ
    C-->>B: basicAck(tag=7, multiple=false)
    Note over B,C: Mốc consumer xác nhận xử lý
```

Seq `1` của publisher confirm và tag `7` của consumer là hai giá trị **khác miền**, dù cả hai cùng là số. Không dùng seq publisher để ack consumer hoặc ngược lại.

Mất connection trước khi nhận publisher confirm gây trạng thái **không chắc broker đã lưu message hay chưa**. Ứng dụng có thể phải publish lại, dẫn tới delivery trùng; vì thế consumer idempotent và transactional outbox thường cần thiết. Không có cách “bảo đảm exactly once nghiệp vụ” chỉ bằng cách mở thêm channel.

## 10. Lỗi, phục hồi và lifecycle của connection/channel

### 10.1. Lỗi ở channel

Các thao tác có thể đóng channel gồm:

- Khai báo queue đã tồn tại nhưng dùng thuộc tính `durable` hoặc arguments không tương thích (`406 PRECONDITION_FAILED`).
- Consume từ queue chưa tồn tại (`404 NOT_FOUND`).
- Không có quyền truy cập tài nguyên (`403 ACCESS_REFUSED`).
- Ack một delivery tag không tồn tại trên channel (`406 PRECONDITION_FAILED`).

Sau khi channel bị đóng bởi protocol error, **không tiếp tục dùng channel đó**. Phải xử lý nguyên nhân, tạo channel mới và thiết lập lại consumer/confirm/topology tùy tình huống. Không retry cùng một lệnh lỗi liên tục trên channel khác khi cấu hình vẫn sai.

### 10.2. Lỗi connection

Mất mạng, broker restart, heartbeat timeout, TLS/certificate error hoặc node bị ngắt có thể khiến connection mất, kéo theo các channel.

RabbitMQ Java client có khả năng **automatic connection/topology recovery** khi được cấu hình phù hợp, nhưng ứng dụng vẫn phải hiểu giới hạn: thao tác đang thực hiện có thể thất bại, confirm có thể bị mất, một số tình huống lỗi kết nối ban đầu hoặc lỗi giao thức không được tự giải quyết. Consumer có thể nhận redelivery sau khi reconnect.

Thiết kế cần xử lý:

1. Nhận diện connection/channel đã đóng và log nguyên nhân.
2. Ngừng publish/ack qua channel không còn hiệu lực.
3. Khôi phục connection và channel theo cơ chế client/framework hoặc logic quản lý đã thống nhất.
4. Khai báo lại topology và đăng ký consumer khi cần.
5. Xem lại những publish chưa có confirm và những delivery chưa ack; chấp nhận khả năng xử lý lặp.
6. Theo dõi thời gian phục hồi và backlog thay vì chỉ kiểm tra ứng dụng còn chạy.

### 10.3. Dừng ứng dụng có kiểm soát

Quy trình chung:

```mermaid
flowchart TD
    A["Nhận tín hiệu shutdown"] --> B["Ngừng nhận tác vụ publish mới"]
    B --> C["Cancel hoặc dừng consumer theo cơ chế đang dùng"]
    C --> D["Hoàn tất nghiệp vụ đang xử lý và ack/nack phù hợp"]
    D --> E["Chờ các publisher confirm cần thiết trong giới hạn shutdown"]
    E --> F["Đóng channel"]
    F --> G["Đóng connection"]
```

Không cần mọi ứng dụng phải thực hiện từng thao tác bằng tay; Spring listener container và connection factory có vòng đời đóng riêng. Điểm chung là **không đóng connection trong khi worker còn đang dùng channel**, nếu không có thể gây mất confirm hoặc redelivery.

## 11. Giới hạn channel, cache và backpressure

### 11.1. Channel có giới hạn được thương lượng

RabbitMQ có cấu hình `max_channels_per_connection` (một số phiên bản/tài liệu cũng dùng `channel_max`). Server và client thương lượng giới hạn số channel trong một connection. Tùy phiên bản, giá trị mặc định phía server thường cao (ví dụ 2047), nhưng hướng vận hành là **đặt giới hạn hợp lý theo nhu cầu và tài nguyên**.

Ví dụ cấu hình broker cho một lab được kiểm soát:

```ini
# rabbitmq.conf — chỉ minh họa, không áp dụng nguyên xi cho mọi workload
max_channels_per_connection = 64
```

Java client cũng có thể yêu cầu giới hạn thấp hơn:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setRequestedChannelMax(32);
```

Giới hạn thực tế phụ thuộc thương lượng hai phía; client không thể yêu cầu dùng nhiều channel hơn server cho phép. Tạo channel vượt ngưỡng có thể dẫn đến lỗi protocol và đóng connection, vì vậy đừng tăng giới hạn chỉ để che dấu **channel leak**.

### 11.2. Channel cache không phải luôn là hard limit

Với Spring `CachingConnectionFactory`:

- `channelCacheSize` điều khiển số channel idle được giữ để dùng lại.
- Khi `channelCheckoutTimeout=0` theo hành vi mặc định, ứng dụng có thể tạo thêm channel trong lúc số channel đang dùng tăng.
- Khi đặt `channelCheckoutTimeout` dương, cache size có thể trở thành giới hạn số channel được checkout theo cơ chế của factory, và caller chờ hoặc timeout khi không có channel.
- Listener container thường giữ channel cho consumer trong suốt vòng đời của nó; hãy tính phần channel này khi chọn cache size và concurrency.

**Ví dụ minh họa:** 8 consumer lâu dài + 16 publish request đồng thời có thể cần nhiều channel hơn con số cache idle 10. Nếu bạn đặt hard limit nhỏ hơn nhu cầu thực mà không thiết kế timeout và tải, ứng dụng có thể chậm hoặc ném lỗi dù RabbitMQ broker vẫn khỏe.

### 11.3. Phân biệt thiếu channel và broker bị tải

| Hiện tượng | Khả năng nguyên nhân | Đo gì? |
|---|---|---|
| Channel count tăng liên tục sau mỗi request, không giảm khi tải dừng | Không đóng/trả channel, tạo channel trong vòng lặp | Channel count và churn rate theo thời gian |
| TCP connection count tăng theo số message | Tạo connection mỗi publish hoặc mỗi HTTP request | Connection opens/closes, socket/file descriptors |
| Channel count ổn định nhưng publish chậm | Broker flow control, queue đích chậm, confirm latency cao | Connection state=flow/blocked, queue depth, confirm latency |
| Queue ready tăng, unacked cao | Consumer xử lý chậm, prefetch/concurrency không phù hợp | Ready/unacked, consumer count, processing time |
| Nhiều consumer nhưng throughput không tăng | DB/API downstream nghẽn, lock hoặc ordering bắt buộc | CPU, DB pool, latency nghiệp vụ, consumer utilisation |
| Lỗi `unknown delivery tag`, channel đóng | Ack nhầm channel/ack lặp/`multiple=true` sai | Log exception, delivery tags và channel number |
| Sau reconnection thấy message trùng | Publish confirm mơ hồ hoặc consumer mất ack | eventId, idempotency log, redelivery flag |

Khi broker áp dụng **publisher flow control** do tài nguyên hoặc tốc độ xử lý của queue, thêm channel publish trên cùng connection không nhất thiết giúp nhanh hơn. Có khi cần giảm tốc độ phát, tối ưu consumer hoặc tách connection producer/consumer.

## 12. Quan sát connection và channel trên RabbitMQ

### 12.1. Management UI

Mở RabbitMQ Management UI, mục **Connections** và **Channels** để xem:

- Số connection, user/vhost, client-provided name, node đang kết nối.
- Số channel gắn với từng connection và trạng thái channel.
- Số consumer, số message unacknowledged, publisher confirm khi có.
- Tốc độ message, trạng thái flow/blocked của connection, mở/đóng connection đột biến.

Một mẫu hợp lý khi chạy code Mục 7: **một connection tên `lab-channels-app`**, có channel consumer lâu dài và các channel publisher được mở trong lúc hai worker gửi; sau khi worker xong, channel publisher sẽ được đóng. Quan sát trực tiếp trong UI có thể bỏ lỡ channel ngắn hạn, nên dùng số liệu theo thời gian nếu cần.

### 12.2. CLI chỉ-đọc

Trên host có RabbitMQ CLI tương thích:

```shell
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Nếu RabbitMQ chạy trong container, thêm tiền tố `docker exec <tên-container>` trước lệnh. Ví dụ:

```shell
docker exec rabbitmq-channels-lab rabbitmqctl list_connections name user vhost state channels
```

Những lệnh này chỉ truy vấn trạng thái broker. Hãy đặt tên connection theo ứng dụng/pod/role để kết nối số liệu trên RabbitMQ với log và metric ứng dụng.

### 12.3. Bốn chỉ số cần theo dõi cùng nhau

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| **Open connections** | Có mở quá nhiều TCP connection so với số instance và vai trò không? |
| **Open channels + churn rate** | Có channel leak hoặc mở/đóng theo message/request không? |
| **Publisher confirm latency và connection flow** | Publisher đang bị broker hay queue phía sau kìm tốc độ không? |
| **Ready, unacked, consumers, processing latency** | Năng lực xử lý có theo kịp tốc độ publish không? |

Không có “số channel tốt nhất” áp dụng cho mọi hệ thống. Số lượng channel nên phản ánh nhu cầu worker thật và được kiểm tra bằng metric.

## 13. Những cách thiết kế cần tránh

### 13.1. Connection trên mỗi HTTP request

```text
HTTP request 1 → new TCP connection → new channel → publish → close
HTTP request 2 → new TCP connection → new channel → publish → close
HTTP request 3 → new TCP connection → new channel → publish → close
```

Làm connection churn cao, tăng TLS/auth handshake và tốn tài nguyên. Thay bằng connection dùng chung với channel do worker/pool quản lý hoặc `RabbitTemplate`.

### 13.2. Một channel static cho toàn bộ publisher đa luồng

```java
// Không an toàn cho nhiều publisher thread:
static Channel publisherChannel;
```

Thread cùng gọi `basicPublish` có thể làm hỏng frame ordering, khiến confirm khó phân định. Thay bằng channel riêng cho publisher worker; chỉ chia sẻ Connection được quản lý đúng cách.

### 13.3. Một channel mới cho mỗi message

```text
Connection chung
  ├─ create channel → publish message A → close
  ├─ create channel → publish message B → close
  └─ create channel → publish message C → close
```

Mô hình này tốt hơn tạo TCP connection mỗi lần nhưng vẫn gây channel churn không cần thiết. Dùng lại channel trong worker hoặc cache.

### 13.4. Consumer ack trên channel khác

Delivery tag nằm trong phạm vi receiving channel. Truyền tag đến một channel khác có thể gây `unknown delivery tag`, đóng channel và redelivery. Không dùng biến channel toàn cục để ack mọi message.

### 13.5. Tăng concurrency/prefetch vô hạn để “đốt hết queue”

Nhiều consumer/channel có thể tăng số message chờ ack, gây quá tải database, API bên ngoài và memory. Thiết kế theo throughput bền vững, retry/backoff, giới hạn tài nguyên và SLA thay vì chỉ tăng số worker.

### 13.6. Dựa vào automatic recovery để bỏ qua lỗi nghiệp vụ

Mất kết nối và mở lại channel không thể tự biết một message đã được xử lý nghiệp vụ hay chưa. Phải có idempotency, confirm/ack đúng scope và chiến lược retry/outbox khi cần.

## 14. Bài thực hành: so sánh ba cách phân chia tài nguyên

**Bối cảnh:** dịch vụ nhận yêu cầu tạo đơn, publish `OrderCreated` và có consumer ghi nhận sự kiện. Mục tiêu là quan sát tài nguyên, không phải benchmark sản phẩm cuối cùng.

### Thí nghiệm A — Một connection và channel riêng cho từng worker

1. Khởi động RabbitMQ lab và chương trình Java ở Mục 7.
2. Quan sát số connection và channel bằng Management UI/CLI.
3. Kiểm tra sáu message được gửi, confirm và ack thành công.
4. Lặp lại chương trình vài lần; ghi nhận số connection/channel trong và sau khi chạy.

**Kết quả mong đợi:** trong một lần chạy, chương trình dùng một connection nhưng nhiều channel. Channel publisher được đóng sau khi xong, consumer channel tồn tại trong thời gian ứng dụng chạy.

### Thí nghiệm B — Tạo channel theo từng message

Trong **một nhánh code lab riêng**, sửa publisher để mỗi message mở/đóng channel một lần, vẫn giữ cùng connection. Chạy cùng số message, bật đo thời gian và quan sát channel open/close rate.

**Dự đoán:** broker ghi nhận nhiều sự kiện tạo/đóng channel hơn. Với quá ít message, chênh lệch thời gian có thể không rõ; tăng số lượng trong môi trường lab có kiểm soát để nhìn xu hướng, không chạy tải vô hạn.

**Sau thí nghiệm:** trả lại thiết kế channel theo worker và giải thích vì sao nó có ít channel churn hơn.

### Thí nghiệm C — Tách connection publisher và consumer

Sửa chương trình để tạo hai connection dài hạn: `publisherConnection` và `consumerConnection`. Các publisher worker vẫn có channel riêng thuộc `publisherConnection`; consumer channel thuộc `consumerConnection`.

```java
try (Connection publisherConnection =
             factory.newConnection("lab-publisher");
     Connection consumerConnection =
             factory.newConnection("lab-consumer")) {

    // Publisher workers tạo channel từ publisherConnection.
    // Consumer tạo channel từ consumerConnection.
}
```

**Kết quả mong đợi:** broker hiển thị hai connection với tên khác nhau. Việc tách này tạo ranh giới tài nguyên giữa các chức năng, nhưng không tự làm tăng tốc độ xử lý nếu consumer hoặc database mới là nút nghẽn.

### Thí nghiệm D — Quan sát ack và lỗi channel

1. Dùng đúng `basicAck(deliveryTag, false)` trên consumer channel, xác nhận `unacked` giảm về 0.
2. Trên một **queue thử nghiệm riêng**, tái hiện tình huống ack sai channel có kiểm soát: tạo delivery ở channel A, gửi ack của tag đó trên channel B, quan sát broker đóng B và log lỗi. Chỉ làm ở lab, không làm với queue nghiệp vụ thật.
3. Khởi tạo lại channel B nếu cần; giải thích vì sao đổi channel không sửa được một delivery tag thuộc A.
4. Dùng queue thử và kiểm tra việc consumer đứt kết nối trước ack có thể gây redelivery; quan sát cờ `redelivered` và ghi nhận nhu cầu idempotency.

**Kết quả cần nộp:** bảng so sánh:

| Mô hình | TCP connections | Channels hoạt động | Channel churn | Ưu điểm/giới hạn quan sát |
|---|---:|---:|---|---|
| A: 1 connection, 1 channel/worker | ... | ... | ... | ... |
| B: 1 connection, 1 channel/message | ... | ... | ... | ... |
| C: 2 connection, channels/worker | ... | ... | ... | ... |

Ghi rõ số liệu đo, version RabbitMQ/Java client, số message, số worker và điều kiện lab. Không kết luận từ một lần chạy hay các số giả định.

## 15. Câu hỏi tự kiểm tra

1. Vì sao mở connection mới cho mỗi message có chi phí cao hơn giữ connection dài hạn?
2. Một connection có nhiều channel có nghĩa publisher trên channel 1 chắc chắn không ảnh hưởng tới consumer trên channel 2 không? Tại sao?
3. Đâu là rủi ro nếu 10 publisher thread cùng dùng một `Channel`?
4. Vì sao `basicAck(42, false)` trên channel B không ack được delivery 42 đã nhận trên channel A?
5. Khi dùng Spring `CachingConnectionFactory` với `channelCacheSize=25`, broker có thể có hơn 25 channel đang dùng không?
6. Khi nào tách publisher và consumer thành hai TCP connection có lợi?
7. Nếu publisher nhận timeout lúc chờ confirm, có được khẳng định message chưa tới broker không?
8. Nếu channel bị đóng do `406 PRECONDITION_FAILED`, có nên tiếp tục publish trên chính channel đó không?
9. Vì sao nhiều channel không tự động tăng throughput nếu database là nút nghẽn?
10. Những metric nào giúp phân biệt channel leak, connection churn và flow control?

**Gợi ý:** muốn trả lời đúng, hãy suy luận theo **vòng đời, phạm vi channel và nguồn tải thực tế** thay vì chỉ đếm số connection/channel.

## 16. Checklist khi thiết kế ứng dụng thật

- [ ] Duy trì connection đủ lâu; không mở connection per request/message.
- [ ] Có chính sách rõ ràng cho việc chia sẻ Connection và sở hữu Channel.
- [ ] Không publish đồng thời từ nhiều thread trên cùng Channel nếu không có thiết kế đồng bộ hóa được chứng minh.
- [ ] Publisher confirm được quản lý theo đúng publisher channel.
- [ ] Consumer ack/nack dùng delivery tag và đúng receiving channel, chú ý `multiple=true`.
- [ ] Consumer concurrency, prefetch và năng lực xử lý phía sau được đo và giới hạn.
- [ ] Spring dùng RabbitTemplate/listener container và channel cache theo vòng đời framework.
- [ ] Biết `channelCacheSize` khác hard limit khi chưa cấu hình checkout timeout.
- [ ] Có chiến lược xử lý lỗi channel, connection recovery và shutdown có kiểm soát.
- [ ] Khi publisher bị flow control, đã cân nhắc tách publisher/consumer connection.
- [ ] Có giám sát connection/channel count, churn, confirm latency, queue backlog và unacked.
- [ ] Có idempotency, retry/DLQ, publisher confirm và bảo mật kết nối phù hợp yêu cầu.

## 17. Tổng kết và tài liệu đọc thêm

**Ghi nhớ cốt lõi:**

- **Connection là TCP socket lâu dài; channel là luồng giao thức logic chạy trên socket đó.**
- **Chia sẻ connection được; tránh dùng đồng thời một channel cho nhiều thread.** Ưu tiên channel riêng theo worker hoặc cache/pool quản lý quyền sử dụng.
- **Publisher confirm và consumer acknowledgement có phạm vi channel riêng**, không thể thay thế nhau và không nên nhầm delivery tag.
- **Tách connection cho producer/consumer** khi cần cô lập flow control và trách nhiệm xử lý; một connection chung vẫn có thể phù hợp cho workload đơn giản.
- **Tăng channel/concurrency phải dựa trên số liệu**, vì broker, database, queue và consumer đều có giới hạn; mở nhiều channel không tạo ra bảo đảm độ tin cậy hoặc hiệu năng.

Tài liệu chính thức:

1. [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): vòng đời TCP connection, multiplexing và flow control.
2. [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): chi phí channel, giới hạn và channel-level errors.
3. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifespan, thread safety, automatic recovery.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tag và confirm theo từng channel.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): vòng đời consumer và prefetch.
6. [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): `max_channels_per_connection` và giới hạn broker.
7. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, cache mode, publisher connections.
8. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, listener container, confirmations.
9. [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): các metric và cách quan sát broker.

Khi nắm vững **connection reuse** và **channel ownership**, bạn có nền tảng để thiết kế các luồng RabbitMQ vừa tiết kiệm tài nguyên vừa xử lý publisher confirm, acknowledgement, retry, dead-letter và mở rộng consumer một cách có kiểm soát.
