# Connection và channel trong RabbitMQ: vì sao nhiều channel dùng chung kết nối?

## Mục tiêu bài học

Trong chương **Kiến trúc và giao thức** của RabbitMQ, hai khái niệm thường bị nhầm lẫn là **connection** và **channel**. Một ứng dụng Java hoặc Spring AMQP có thể tạo một kết nối mạng tới RabbitMQ, rồi mở nhiều channel để publish, khai báo queue hoặc consume đồng thời. Bài học này giải thích cơ chế đó ở mức giao thức và đưa ra cách sử dụng an toàn.

Sau bài này, bạn có thể:

- Phân biệt TCP connection với AMQP channel và xác định phạm vi tài nguyên của mỗi loại.
- Giải thích **multiplexing**: nhiều luồng giao thức logic đi trên cùng một socket.
- Hiểu vì sao nên **tái sử dụng connection** và **quản lý channel theo vòng đời công việc/luồng thực thi**.
- Nhận biết những gì độc lập giữa các channel và những rủi ro khi chúng vẫn chia sẻ connection.
- Viết ví dụ Java client và cấu hình Spring AMQP không mở kết nối mới cho từng thông điệp.

> **Phạm vi:** Cơ chế connection/channel dưới đây tập trung vào **AMQP 0-9-1** mà RabbitMQ và Java client sử dụng phổ biến. Không áp đặt nguyên xi khái niệm channel của AMQP 0-9-1 lên AMQP 1.0, MQTT, STOMP hoặc RabbitMQ Streams; các giao thức đó có cấu trúc kết nối và phiên làm việc riêng.

## 1. Connection và channel khác nhau ở đâu?

**Connection** là kết nối TCP lâu dài từ client (publisher hoặc consumer) đến một nút RabbitMQ. Khi cấu hình TLS, dữ liệu AMQP chạy bên trong phiên TLS trên kết nối TCP đó. Trong quá trình kết nối, client và broker thương lượng các tham số giao thức, xác thực danh tính, chọn virtual host (vhost) và thiết lập heartbeat nếu được bật.

**Channel** là phiên giao tiếp **logic** của AMQP 0-9-1 nằm trong một connection. Client mở channel trên connection đã tồn tại để thực hiện các lệnh AMQP như `exchange.declare`, `queue.declare`, `basic.publish`, `basic.consume` và `basic.ack`. Channel có mã định danh riêng trong phạm vi connection; nó không tạo socket TCP mới.

```mermaid
flowchart LR
    subgraph APP["Một tiến trình Java"]
      P["Luồng publisher<br/>AMQP channel 1"]
      C1["Luồng consumer A<br/>AMQP channel 2"]
      C2["Luồng consumer B<br/>AMQP channel 3"]
    end
    subgraph NETWORK["Một kết nối mạng"]
      TCP["TCP socket<br/>(có thể bọc TLS)"]
    end
    subgraph RMQ["RabbitMQ broker"]
      MUX["Đọc khung AMQP<br/>phân kênh theo channel ID"]
      EX["Exchange"]
      QA["Queue A"]
      QB["Queue B"]
    end
    P --> TCP
    C1 <--> TCP
    C2 <--> TCP
    TCP <--> MUX
    MUX --> EX
    EX --> QA
    EX --> QB
    QA --> MUX
    QB --> MUX
```

Hình trên cho thấy ba channel logic dùng chung **một** socket. Khi có hai connection, mỗi connection có socket, phiên xác thực và tập channel của riêng nó. Một channel chỉ tồn tại bên trong connection đã tạo ra nó.

| Góc nhìn | Connection | Channel |
| --- | --- | --- |
| Bản chất | Kết nối TCP tới broker, có thể dùng TLS | Phiên AMQP logic trên connection |
| Cách tạo | `ConnectionFactory.newConnection()` | `Connection.createChannel()` |
| Chi phí | TCP/TLS/AMQP handshake, socket, bộ đệm, heartbeat, tài nguyên broker | Nhẹ hơn connection nhưng vẫn dùng bộ nhớ và trạng thái trên client/broker |
| Phạm vi | Xác thực, vhost, transport, heartbeat, tình trạng socket | Publish, consume, delivery tag, publisher confirm và trạng thái giao thức |
| Khi đóng | Mọi channel thuộc connection bị đóng | Thường chỉ channel đó bị đóng; connection có thể tiếp tục hoạt động |
| Dùng chung | Có thể phục vụ nhiều channel | Một channel nên có chủ sở hữu thực thi rõ ràng; tránh nhiều thread cùng dùng tùy tiện |
| Giới hạn | Broker/OS, tài nguyên, chính sách kết nối | Giới hạn `channel_max` thương lượng và tài nguyên thực tế |
| Quan sát | Số connection, socket, heartbeat, block, traffic | Số channel, tốc độ mở/đóng, consumer, unacked, lỗi giao thức |

**Connection không phải queue, channel cũng không phải queue.** Queue và exchange là các thực thể do broker quản lý trong vhost. Chúng có thể được khai báo qua channel A rồi được truy cập qua channel B, miễn là tên, tham số khai báo và quyền truy cập phù hợp.

## 2. Vì sao RabbitMQ cho nhiều channel dùng chung một connection?

Giả sử Order Service có tám công việc thực thi song song: bốn tác vụ phát sự kiện và bốn tác vụ nhận phản hồi. Nếu mỗi công việc mở riêng một TCP connection, broker cần quản lý tám socket và tám phiên AMQP. Nếu các công việc dùng một connection với tám channel, broker chỉ duy trì một transport TCP, trong khi vẫn phân biệt tám phiên AMQP logic.

Cách này gọi là **multiplexing (ghép kênh)**:

1. Client và broker duy trì **một connection TCP**.
2. Client mở nhiều **AMQP channel** trên connection đó.
3. Mỗi AMQP frame có thông tin **channel number** trong header.
4. Phía nhận đọc các byte từ socket, xác định frame thuộc channel nào, rồi xử lý bằng trạng thái của channel đó.
5. Frame của nhiều channel có thể xen kẽ trên cùng đường truyền; chương trình vẫn nhìn thấy các phiên làm việc logic riêng biệt.

Ví dụ minh họa cách các frame đi qua cùng TCP connection (chỉ là sơ đồ ý tưởng, không phải bản ghi gói tin đầy đủ):

```text
TCP connection duy nhất
  ├─ channel=1  basic.publish   (Order Service phát order.created)
  ├─ channel=1  content-header
  ├─ channel=1  content-body
  ├─ channel=2  basic.deliver   (consumer nhận từ billing.orders.q)
  ├─ channel=2  content-header
  ├─ channel=2  content-body
  ├─ channel=1  basic.ack       (broker xác nhận publisher confirm)
  └─ channel=2  basic.ack       (consumer xác nhận xử lý delivery)
```

Một số thuộc tính của AMQP 0-9-1 rất quan trọng:

- **Channel 0** dành cho các phương thức ở cấp connection; các phiên giao tiếp thông thường sử dụng channel có mã khác 0.
- **Delivery tag của consumer** có phạm vi **channel**. Consumer phải ack hoặc nack trên đúng channel đã nhận delivery; gửi delivery tag ở một channel khác có thể dẫn tới lỗi giao thức `PRECONDITION_FAILED` và channel bị đóng.
- **Publisher confirm sequence number** cũng gắn với channel publish đã bật confirm mode. Không thể lấy kết quả confirm của channel A để suy ra trạng thái một publish trên channel B.
- **Thứ tự xử lý giữa các channel** không có một bảo đảm toàn cục. Hai channel dùng chung socket không biến chúng thành một luồng nghiệp vụ tuần tự.
- AMQP có giới hạn số channel được thương lượng qua `channel_max`; không thể mở vô hạn channel chỉ vì chúng nhẹ hơn connection.

### Lợi ích thực tế

Một connection mới có thể phải thực hiện TCP handshake, TLS handshake (nếu bật), AMQP handshake, xác thực và chọn vhost. Từng connection còn cần file descriptor/socket, bộ đệm mạng, bộ nhớ và xử lý heartbeat ở hai phía.

Mở channel trên connection có sẵn **ít tốn kém hơn** so với mở thêm transport và lặp lại toàn bộ chu trình thiết lập. Giữ connection lâu dài còn giảm connection churn (liên tục kết nối/ngắt kết nối), vốn có thể làm broker và hệ điều hành tốn CPU, bộ nhớ, log và thời gian chờ.

Dù vậy, channel **không miễn phí**. Mỗi channel có trạng thái và sử dụng tài nguyên broker; tạo hàng nghìn channel không cần thiết cũng gây áp lực lên hệ thống.

## 3. Những gì độc lập, những gì vẫn được chia sẻ?

Một thiết kế đúng cần thấy cả hai mặt của multiplexing.

| Đặc điểm | Phạm vi channel | Phạm vi connection |
| --- | --- | --- |
| `basic.publish`, `basic.consume`, `basic.ack` | Lệnh chạy trong channel được chỉ định | Frame dùng chung socket truyền tải |
| Delivery tag | Riêng từng channel | Không sử dụng để ack chéo channel |
| Publisher confirm | Riêng từng channel đã bật confirms | Sự cố connection có thể khiến nhiều confirm chưa ngã ngũ |
| Lỗi giao thức | Nhiều lỗi đóng channel có vấn đề | Một số lỗi nghiêm trọng hoặc hỏng transport đóng cả connection |
| Xác thực, vhost | Channel kế thừa context từ connection | Được thiết lập ở cấp connection |
| TCP/TLS, heartbeat | Không có socket/heartbeat riêng | Dùng chung kết nối và các điều kiện mạng |
| Tài nguyên/áp lực | Có trạng thái, quota và hoạt động riêng | Cùng dùng băng thông/socket; flow control hoặc block ở connection có thể ảnh hưởng nhiều channel |
| Queue và exchange | Được thao tác thông qua channel | Thực thể thuộc broker/vhost, không sở hữu bởi channel |

**Độc lập về trạng thái giao thức không đồng nghĩa độc lập về đường truyền và lỗi.** Nếu một socket bị ngắt, tất cả channel trên connection đó đều mất. Nếu broker chặn một connection đang publish vì áp lực tài nguyên, các publish đi qua các channel thuộc connection đó cùng chịu ảnh hưởng. Với các nhóm workload cần cách ly lỗi hoặc lưu lượng, nhiều connection có thể hợp lý hơn.

### Connection cũng có vòng đời

```mermaid
sequenceDiagram
    participant A as Java application
    participant B as RabbitMQ broker
    A->>B: Mở TCP/TLS; AMQP handshake và xác thực
    B-->>A: Connection ready (vhost, heartbeat, channel_max)
    A->>B: channel.open (channel 1)
    B-->>A: channel.open-ok
    A->>B: channel.open (channel 2)
    B-->>A: channel.open-ok
    A->>B: basic.publish (channel 1)
    B-->>A: basic.ack publisher confirm (channel 1)
    B->>A: basic.deliver (channel 2)
    A->>B: basic.ack consumer delivery (channel 2)
    A->>B: channel.close (channel 2)
    A->>B: channel.close (channel 1)
    A->>B: connection.close
```

Sơ đồ mô tả đường đi thông thường, không biểu thị rằng broker bắt buộc giao message ngay sau confirm. **Publisher confirm** báo broker đã xử lý publish theo cam kết giao thức; **consumer acknowledgement** báo consumer hoàn thành delivery. Hai cơ chế xác nhận nằm ở hai hướng giao tiếp và có thể dùng channel khác nhau.

RabbitMQ và client còn có **heartbeat** để phát hiện connection không còn phản hồi; heartbeat hoạt động ở mức connection. Heartbeat không cho biết một listener đang xử lý nghiệp vụ đúng hay sai. Nếu một connection chết, client cần xây dựng lại connection, mở lại channel và khôi phục consumer subscription (framework có thể tự hỗ trợ các bước này).

## 4. Ví dụ Java: một connection, hai channel

Ví dụ dùng thư viện `com.rabbitmq:amqp-client`, RabbitMQ đang chạy ở `localhost:5672` với quyền kết nối phù hợp. Một channel tạo topology và publish; channel khác nhận và xác nhận thông điệp.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class SharedConnectionDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Một kết nối TCP cho ứng dụng demo.
        try (Connection connection = factory.newConnection("shared-connection-demo");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Khai báo topology qua channel publisher; queue thuộc broker.
            publisher.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);
            publisher.queueDeclare(
                    "billing.orders.q", true, false, false, null);
            publisher.queueBind(
                    "billing.orders.q", "orders.events", "orders.created");

            publisher.confirmSelect(); // Publisher confirms theo channel.
            consumer.basicQos(5);      // Giới hạn delivery chưa ack.

            CountDownLatch processed = new CountDownLatch(1);

            // Listener dùng channel consumer riêng.
            consumer.basicConsume(
                    "billing.orders.q",
                    false, // Manual acknowledgement.
                    (consumerTag, delivery) -> {
                        String payload = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);
                        System.out.println("Received order: " + payload);

                        // Trong thực tế: chỉ ack sau khi nghiệp vụ đã commit.
                        consumer.basicAck(
                                delivery.getEnvelope().getDeliveryTag(), false);
                        processed.countDown();
                    },
                    consumerTag ->
                            System.out.println("Consumer cancelled: " + consumerTag)
            );

            // Publisher phát trên channel khác, nhưng cùng connection TCP.
            publisher.basicPublish(
                    "orders.events",
                    "orders.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-123".getBytes(StandardCharsets.UTF_8)
            );

            // Broker xác nhận publish, không phải consumer đã xử lý.
            publisher.waitForConfirmsOrDie(5_000);

            if (!processed.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Consumer did not finish in time");
            }
        }
    }
}
```

Điều cần quan sát:

1. `factory.newConnection()` được gọi **một lần**.
2. `connection.createChannel()` được gọi **hai lần** và tạo hai phiên AMQP riêng trên cùng socket.
3. Exchange, queue và binding được khai báo qua `publisher`, nhưng `consumer` vẫn truy cập được queue vì topology thuộc broker/vhost.
4. `publisher.waitForConfirmsOrDie()` đợi confirm của **channel publisher**; `consumer.basicAck()` dùng **delivery tag của channel consumer**.
5. `try-with-resources` đóng các channel và connection khi ví dụ kết thúc. Trong một dịch vụ thực tế, connection thường sống suốt thời gian tiến trình chạy.

Ví dụ ưu tiên tính dễ hiểu: chỉ in chuỗi, không có transaction database, idempotency, retry hay DLQ. Khi áp dụng vào nghiệp vụ thanh toán, phải xử lý lỗi và xác nhận **sau khi** kết quả nghiệp vụ được lưu an toàn. Nếu consumer crash trước khi ack, thông điệp có thể được giao lại.

### Có thể dùng chung một channel cho nhiều thread không?

**Không nên tự động dùng chung `Channel` của RabbitMQ Java client giữa các thread.** Đặc biệt, nhiều publisher gọi `basicPublish` đồng thời trên cùng channel có thể gây xen kẽ frame không mong muốn hoặc các lỗi khó truy vết; ứng dụng phải tự đồng bộ hóa nếu thật sự chia sẻ. Khuyến nghị phổ biến là **mỗi thread phát song song có channel riêng**, trong khi các channel cùng dùng một hoặc một số connection được quản lý lâu dài.

Consumer cũng cần quản lý quyền sở hữu channel: `deliveryTag` của message phải được ack trên đúng channel. Khi chuyển việc xử lý message sang executor khác, cần kiểm soát vòng đời channel và tránh dùng `multiple=true` để ack hàng loạt từ các thread không phối hợp, vì có thể ack nhầm delivery khác.

**Không tạo channel mới cho từng thông điệp** trong hot path khi có thể tái sử dụng hoặc cache channel. Mở/đóng channel liên tục tăng round trip và channel churn.

## 5. Spring AMQP quản lý connection và channel như thế nào?

Khi dùng `spring-boot-starter-amqp`, ứng dụng thường làm việc với `RabbitTemplate` và `@RabbitListener` thay vì tự tạo `Connection`/`Channel` cho mọi lần gửi nhận.

Thành phần **`CachingConnectionFactory`** của Spring AMQP quản lý connection lâu dài và **cache các channel** để giảm chi phí mở/đóng. Với chế độ thông dụng `CacheMode.CHANNEL`, nhiều channel lấy từ cache có thể sử dụng cùng shared connection. Spring sẽ cấp phát channel khi cần và đưa channel còn dùng được trở lại cache sau khi hoàn tất.

Ví dụ cấu hình Spring Boot:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      channel:
        size: 20
        checkout-timeout: 2s
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Giải thích đúng ý nghĩa:

- `spring.rabbitmq.cache.channel.size` là kích thước cache channel. **Chỉ đặt `size` không mặc nhiên giới hạn tuyệt đối** số channel có thể được tạo khi tải tăng.
- Với `checkout-timeout` dương trong `CachingConnectionFactory`, `channelCacheSize` còn được áp dụng như **giới hạn số channel được mượn/tạo trong mỗi connection**; tác vụ phải đợi channel được trả về trong khoảng timeout.
- `prefetch`, `concurrency`, `max-concurrency` kiểm soát hành vi listener container; đây không phải tham số số socket TCP.
- Con số 20 và các thiết lập concurrency chỉ để minh họa; cần đo tải thực tế và cân đối số listener, publisher và nhu cầu channel của ứng dụng.
- Cấu hình xác thực, TLS, vhost và heartbeat vẫn nằm ở **cấp connection**, không nằm trên từng channel.

Ví dụ publisher và consumer của Spring:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void orderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", orderId);
    }
}

@Component
class BillingListener {
    @RabbitListener(queues = "billing.orders.q")
    void onOrderCreated(String orderId) {
        // Chỉ return bình thường sau khi xử lý nghiệp vụ thành công.
        System.out.println("Processing " + orderId);
    }
}
```

Trong ví dụ này, Spring và listener container điều phối việc mượn/cấp channel. Nếu để acknowledge mode mặc định là `AUTO` của Spring, container sẽ ack khi listener hoàn tất thành công theo cấu hình; **đừng nhầm với AMQP auto-ack**, tức broker coi như đã ack ngay khi giao. Có thể cấu hình `MANUAL` nếu cần tự gọi ack/nack.

Spring hỗ trợ các cấu hình connection factory hoặc publisher connection riêng cho những trường hợp cần cách ly publish với consume. Khi tối ưu hiệu năng hoặc độ tin cậy, nên kiểm tra **cấu hình framework thực tế và metrics**, thay vì mặc định rằng cả ứng dụng luôn chỉ có một connection.

## 6. Khi nào dùng nhiều channel, khi nào cần nhiều connection?

Một ứng dụng đơn giản thường bắt đầu với **một connection lâu dài, nhiều channel vừa đủ cho các luồng làm việc**. Không có một tỷ lệ “tối ưu” cho mọi hệ thống. Quyết định phụ thuộc số publisher đồng thời, số consumer, tốc độ message, băng thông, thời gian xử lý, khả năng chịu lỗi và các giới hạn từ broker.

| Tình huống | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Một tiến trình publish nhiều loại sự kiện tuần tự | Tái sử dụng một connection và channel an toàn, hoặc pool/cache channel | Tránh liên tục mở kết nối và channel |
| Nhiều thread cùng publish | Mỗi thread/công việc song song có channel riêng; dùng chung connection nếu phù hợp tải | Tránh chia sẻ `Channel` Java client không an toàn giữa thread |
| Một dịch vụ có nhiều consumer song song | Listener/container quản lý các consumer và channel tương ứng | Giữ ack, delivery tag và trạng thái xử lý rõ ràng |
| Publisher cần tách khỏi consumer có workload lớn | Cân nhắc connection riêng cho nhóm publisher | Giảm việc cùng phụ thuộc một socket và cơ chế block/flow control |
| Hai vhost hoặc thông tin xác thực khác nhau | Cần connection khác nhau | Vhost và xác thực nằm ở cấp connection |
| Lưu lượng cao, băng thông của một connection thành điểm nghẽn | Đo throughput, kiểm tra client/broker; cân nhắc thêm connection có kiểm soát | Multiplexing không tạo thêm băng thông vật lý cho socket |
| Kết nối qua mạng không ổn định | Dùng reconnect/recovery và khởi tạo lại channel/consumer theo client | Mất connection làm mất mọi channel thuộc nó |

**Đừng gộp mọi tác vụ vào một connection duy nhất bằng mọi giá.** Multiplexing chủ yếu tiết kiệm tài nguyên và chi phí quản lý. Nếu hai nhóm lưu lượng cần độc lập về lỗi, giới hạn kết nối hoặc mức ưu tiên vận hành, việc tách connection là một lựa chọn kiến trúc hợp lý.

### Một tình huống phân tích

Billing Service có 4 consumer xử lý `orders.created`, 2 thread publish `invoice.created` và một job tạo báo cáo.

- Có thể dùng một connection tới RabbitMQ và các channel riêng cho consumer, publisher; framework cache channel khi phù hợp.
- Vì publish và consume có đặc tính tải khác nhau, nhóm publisher có thể được cấu hình connection riêng nếu đo đạc cho thấy nghẽn hoặc ảnh hưởng lẫn nhau.
- Nếu consumer hoặc publisher đang dùng một channel xảy ra lỗi giao thức, thường chỉ channel đó cần được khôi phục. Nhưng nếu TCP connection gặp lỗi, toàn bộ channel thuộc connection đều phải tạo lại.
- Dù bao nhiêu channel, tất cả tác vụ chung connection vẫn cùng dùng một danh tính/vhost của connection đó.

Không thể suy ra số connection/channel tối ưu chỉ từ số message mỗi giây; cần đo cả độ trễ, CPU, lượng message unacked, nhịp mở/đóng channel và khả năng xử lý của consumer.

## 7. Vòng đời và lỗi thường gặp

```mermaid
flowchart TD
    A["Tạo connection"] --> B["Mở channel"]
    B --> C["Publish hoặc consume"]
    C --> D{"Có lỗi?"}
    D -->|"Không"| E["Tái sử dụng channel / tiếp tục công việc"]
    E --> C
    D -->|"Lỗi chỉ ở channel"| F["Đóng hoặc khôi phục channel<br/>không dùng channel đã đóng"]
    F --> B
    D -->|"Mất connection"| G["Các channel cùng connection đều mất"]
    G --> H["Khôi phục connection<br/>mở lại channel, consumer"]
    H --> B
```

**Các trường hợp cần phân biệt:**

1. **Đóng channel trong khi connection còn sống.** Channel đó không còn dùng được. Những channel khác trên connection thường vẫn hoạt động; không phải tạo lại TCP connection nếu không có lỗi ở mức connection.
2. **Broker đóng channel vì thao tác sai.** Ví dụ khai báo một queue đang tồn tại nhưng với thuộc tính không tương thích có thể gây `PRECONDITION_FAILED`. Sửa lỗi cấu hình khai báo và tạo channel mới; lặp lại lệnh trên channel đã đóng không giải quyết vấn đề.
3. **TCP connection bị đứt hoặc heartbeat timeout.** Mọi channel trên connection đều không còn khả dụng. Các delivery chưa được ack có thể được queue giao lại, còn các publish chưa nhận confirm có trạng thái chưa chắc chắn. Ứng dụng cần reconnect, khôi phục topology/consumer theo cơ chế client và xử lý trùng lặp đúng cách.
4. **Channel leak.** Code liên tục `createChannel()` nhưng không đóng/trả về pool làm số channel tăng. Kết quả có thể là lỗi giới hạn `channel_max`, tăng bộ nhớ và khó vận hành.
5. **Connection churn.** Tạo `ConnectionFactory.newConnection()` cho mỗi tin nhắn làm tăng handshake, socket, CPU và tải lên broker. Tái sử dụng connection thường phù hợp hơn.
6. **Ack trên sai channel.** Delivery tag chỉ có ý nghĩa trong channel giao message; ack từ channel khác hoặc ack trùng có thể đóng channel vì delivery tag không hợp lệ.
7. **Nhầm publisher confirm với consumer ack.** Publisher confirm không đồng nghĩa consumer đã hoàn thành; phải dùng sự kiện kết quả hoặc giao thức phản hồi riêng nếu nghiệp vụ cần điều đó.

### Theo dõi ở môi trường vận hành

Khi số channel tăng bất thường hoặc ứng dụng lỗi kết nối, xem các dấu hiệu:

- **Connections/channels:** số lượng, xu hướng tăng, số channel mỗi connection, tốc độ mở/đóng.
- **Consumer và delivery:** số consumer, message ready/unacked, ack rate, redelivery rate, prefetch và độ trễ xử lý.
- **Transport:** socket, TLS/heartbeat timeout, reconnect, băng thông và connection blocked.
- **Broker resources:** CPU, RAM, file descriptors, giới hạn channel và tình trạng resource alarms.
- **Logs:** `PRECONDITION_FAILED`, channel exception, connection closed, authentication failure và lỗi timeout.

Một bộ metric tốt giúp phân biệt **nhiều channel hợp lệ do tăng concurrency** với **channel leak** hoặc **connection churn**.

## 8. Các ngộ nhận cần tránh

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Mỗi channel tạo một TCP socket mới.” | **Sai** | Nhiều channel cùng một connection dùng chung socket. |
| “Một connection chỉ có một consumer.” | **Sai** | Một connection có thể có nhiều channel và consumer. |
| “Một channel là một queue.” | **Sai** | Channel là phiên giao thức; queue là tài nguyên trên broker. |
| “Nhiều channel luôn nhanh hơn nhiều connection.” | **Sai** | Channel giúp giảm chi phí, nhưng vẫn chia sẻ băng thông và điểm lỗi connection; cần đo tải. |
| “Channel độc lập nghĩa là connection chết cũng không sao.” | **Sai** | Một connection chết thì mọi channel của nó mất. |
| “Có thể ack message bằng channel nào cũng được.” | **Sai** | Delivery tag thuộc channel nhận message. |
| “Nên mở connection và channel mới cho mỗi message.” | **Sai trong đa số ứng dụng** | Tái sử dụng hoặc cache thường hiệu quả hơn, đồng thời tránh churn. |
| “Spring AMQP thường quản lý channel cho RabbitTemplate và listener.” | **Đúng** | Connection factory/container đảm nhận vòng đời và cache theo cấu hình. |

## 9. Câu hỏi tự kiểm tra

**Câu 1.** Một ứng dụng Java có một `Connection` và năm `Channel`. Theo AMQP 0-9-1, thông thường có bao nhiêu socket TCP tới broker do nhóm đối tượng này tạo ra?

**Đáp án:** Một socket TCP cho connection đó; năm channel là năm phiên AMQP logic cùng dùng socket này.

**Câu 2.** Một consumer nhận message trên channel 3 rồi cố ack delivery tag đó bằng channel 4. Tại sao sai?

**Đáp án:** Delivery tag có phạm vi channel. Broker không thể xác nhận delivery của channel 3 bằng tag ở channel 4; nếu tag không hợp lệ trên channel 4, broker có thể đóng channel báo lỗi giao thức.

**Câu 3.** Mở thêm channel có giúp ứng dụng có thêm băng thông vật lý khi cùng dùng một connection không?

**Đáp án:** Không tự động. Multiplexing giảm chi phí mở connection và cho phép nhiều phiên AMQP logic; các channel vẫn chia sẻ cùng đường truyền TCP của connection.

**Câu 4.** Tại sao Java client thường khuyên mỗi thread phát song song dùng một channel riêng?

**Đáp án:** `Channel` không được thiết kế để nhiều thread tùy ý publish đồng thời. Channel riêng giúp kiểm soát frame, publisher confirms và vòng đời trạng thái, trong khi vẫn chia sẻ connection lâu dài.

**Câu 5.** Dịch vụ chạy trên hai vhost RabbitMQ khác nhau có nên chỉ tạo channel mới trên một connection đang kết nối vhost thứ nhất không?

**Đáp án:** Không. Vhost được chọn khi mở connection; truy cập vhost khác cần connection riêng.

## Ghi nhớ

**Connection là đường truyền TCP/TLS; channel là phiên AMQP logic được ghép kênh trên đường truyền đó.** Nhiều channel chia sẻ một connection vì việc tạo và giữ TCP connection đắt hơn so với việc mở phiên AMQP logic. Channel giúp tổ chức publish, consume và xác nhận theo từng luồng công việc, nhưng mọi channel trên cùng connection vẫn chia sẻ socket, vhost, thông tin xác thực và số phận khi connection bị lỗi.

Với ứng dụng RabbitMQ dùng Java hoặc Spring AMQP, hãy giữ connection lâu dài, sử dụng channel đúng phạm vi thực thi, để framework cache khi phù hợp, giám sát tài nguyên và tách connection khi cần cách ly tải hoặc lỗi. Kiến thức này là nền để hiểu các bài tiếp theo về publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

### Tham khảo

- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats)
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
