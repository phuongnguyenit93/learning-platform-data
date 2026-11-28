# Lỗi ở cấp channel khác lỗi ở cấp connection như thế nào

Trong RabbitMQ, ứng dụng Java hoặc Spring AMQP kết nối đến broker để publish message vào **exchange**, định tuyến qua **binding** đến **queue**, rồi consume và xác nhận xử lý. Cùng là tình huống “RabbitMQ báo lỗi”, nhưng broker có thể đóng **một AMQP channel** hoặc **cả AMQP connection**. Hai trường hợp này có phạm vi ảnh hưởng, nguyên nhân và cách khôi phục khác nhau rõ rệt.

Bài học nằm trong chương **Kết nối và channel** của hệ thống nhắn tin bất đồng bộ RabbitMQ. Sau bài này, bạn có thể nhận biết lỗi từ `channel.close`, `connection.close` hoặc việc mất TCP/TLS; xử lý lỗi hợp lý trong RabbitMQ Java Client và Spring AMQP; đồng thời đánh giá ảnh hưởng lên publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành cluster.

## 1. Connection và channel là hai cấp khác nhau

Trong **AMQP 0-9-1**, một **connection** là phiên giao thức chạy trên một kết nối mạng, thường qua TCP hoặc TLS. Sau khi xác thực và chọn virtual host (*vhost*), ứng dụng có thể mở nhiều **channel** logic trên cùng connection. Mỗi channel mang lệnh publish, consume, declare, ack và trạng thái riêng như delivery tag hoặc publisher confirm sequence number.

```mermaid
flowchart TB
    APP["Ứng dụng Java / Spring AMQP"] --> TCP["TCP/TLS connection tới RabbitMQ node"]
    TCP --> AMQP["AMQP connection: xác thực, vhost, heartbeat"]
    AMQP --> CH1["Channel 1: publish"]
    AMQP --> CH2["Channel 2: consume"]
    AMQP --> CH3["Channel 3: khai báo topology"]
    CH1 --> BROKER["Exchange / queue / delivery phía broker"]
    CH2 --> BROKER
    CH3 --> BROKER
```

| Đặc điểm | Connection | Channel |
| --- | --- | --- |
| Đơn vị | Phiên AMQP gắn với socket mạng | Kênh logic *multiplexed* trong connection |
| Trạng thái | Xác thực, vhost, heartbeat, thương lượng thông số giao thức | Lệnh AMQP, consumer, delivery tag, publisher confirm của channel |
| Chi phí | Tương đối lớn: socket, TLS, xác thực và trạng thái kết nối | Nhẹ hơn; vẫn tốn tài nguyên broker và client |
| Lệnh đóng trong giao thức | `connection.close` / `connection.close-ok` | `channel.close` / `channel.close-ok` |
| Khi bị đóng do lỗi | Tất cả channel và consumer phụ thuộc connection không còn dùng được | Chỉ channel đó bị đóng; channel khác có thể tiếp tục nếu connection còn khỏe |
| Khả năng dùng lại | Connection đã đóng cần kết nối mới hoặc cơ chế recovery của client | Channel đã đóng cần tạo channel mới sau khi sửa nguyên nhân |

**Nguyên tắc:** channel thuộc về connection. Khi connection mất, mọi channel của nó mất theo. Khi một channel hỏng, connection thường vẫn sống và các channel khác không mặc nhiên hỏng. Tuy nhiên, lỗi channel lặp lại trên nhiều channel có thể vẫn làm ứng dụng ngừng hoạt động về mặt nghiệp vụ.

Ví dụ, cùng một connection có channel A dành cho publisher và channel B dành cho consumer. Lỗi khai báo queue trên A có thể đóng **chỉ A**, còn B tiếp tục nhận message. Ngược lại, mất TCP làm **A và B đều mất khả năng giao tiếp** với broker.

## 2. Phân loại lỗi theo phạm vi và tín hiệu

### 2.1. Lỗi cấp channel: AMQP operation không hợp lệ

RabbitMQ có thể gửi phương thức **`channel.close`** khi một lệnh trên channel vi phạm điều kiện của tài nguyên hoặc giao thức. Broker thường kèm **reply code**, **reply text**, và thông tin phương thức liên quan. Client gửi phản hồi `channel.close-ok`; channel đó không được dùng tiếp để publish hoặc ack.

Những ví dụ thường gặp:

- **`404 NOT_FOUND`**: publish tới exchange không tồn tại, hoặc `basic.consume` / `queue.declare-passive` nhắm vào queue không tồn tại trong vhost hiện tại.
- **`406 PRECONDITION_FAILED`**: khai báo lại một queue với thuộc tính không tương đương queue đã có, chẳng hạn `durable` khác nhau; hoặc gửi `basic.ack` với delivery tag không hợp lệ trên channel đó.
- **`403 ACCESS_REFUSED`**: thực hiện thao tác trên tài nguyên khi người dùng không có quyền tương ứng; phạm vi đóng tùy giai đoạn và phương thức phát sinh lỗi.

Một ví dụ lỗi khai báo queue:

```text
Channel shutdown: 406 PRECONDITION_FAILED
inequivalent arg 'durable' for queue 'billing.jobs' in vhost '/'
```

Giả sử `billing.jobs` đã tồn tại với `durable=true`, nhưng client tiếp tục khai báo cùng tên với `durable=false`: broker từ chối sự không tương đương và **đóng channel phát lệnh**. Không có chuyện broker tự đổi queue hiện hữu từ durable sang non-durable. Sau lỗi này, ứng dụng cần sửa khai báo/migration topology rồi mở channel mới; mở lại channel và gửi đúng lệnh sai cũ sẽ chỉ tái tạo lỗi.

**Phân biệt:** publish tới **exchange có tồn tại nhưng không có binding khớp** thường là *unroutable message*, không phải lỗi `404` do exchange mất. Với `mandatory=true`, broker có thể gửi `basic.return`; nếu publisher confirms được bật, vẫn cần xử lý confirm riêng. Không nên suy ra “không có queue nhận” chỉ từ việc channel vẫn mở hoặc publisher nhận confirm.

### 2.2. Lỗi cấp connection: phiên giao thức hoặc đường truyền không dùng được

RabbitMQ có thể phát **`connection.close`** khi có lỗi ở phạm vi connection, chẳng hạn các lỗi liên quan bắt tay, chính sách phiên hoặc một vi phạm giao thức nghiêm trọng. Client cũng có thể mất connection mà **không nhận được `connection.close`**, ví dụ TCP reset, tiến trình broker dừng, mạng đứt hoặc heartbeat timeout.

Các tình huống cần phân biệt:

1. **Lỗi khi thiết lập connection:** sai thông tin đăng nhập, vhost không được phép truy cập, sai thông số TLS hoặc không thương lượng được protocol. Connection có thể chưa đi tới trạng thái mở hoàn chỉnh. Chi tiết phản hồi phụ thuộc giai đoạn bắt tay.
2. **Broker chủ động đóng connection:** có thể thấy `connection.close` kèm mã/phần mô tả phù hợp. Nếu đóng theo giao thức, đôi bên trao đổi `connection.close` và `connection.close-ok` khi còn liên lạc được.
3. **Mất đường truyền:** socket bị đóng/timeout hoặc heartbeat không còn nhận được; không nhất thiết tồn tại mã lỗi AMQP từ broker.
4. **Ứng dụng chủ động đóng:** `connection.close()` trong client là quá trình đóng bình thường, không nên tự động ghi nhận như sự cố production.

```mermaid
flowchart TB
    C["AMQP connection"] --> A["Channel A: publisher"]
    C --> B["Channel B: consumer"]
    C --> D["Channel C: topology"]
    X["channel.close trên A"] -.->|"Chỉ A đóng"| A
    Y["connection.close / mất TCP"] -->|"Cả phiên kết thúc"| C
    style X stroke-dasharray: 5 5
```

Trong một node RabbitMQ, **memory/disk alarm** có thể kích hoạt cơ chế chặn publisher connection (*connection.blocked*). Đây là **flow control**, không đồng nghĩa connection đã bị đóng. Tương tự, client chậm, `prefetch` nhỏ hoặc queue backlog tăng là dấu hiệu hiệu năng, chưa đủ để kết luận lỗi channel/connection.

### 2.3. So sánh nhanh qua các tình huống

| Tình huống | Cấp lỗi thường gặp | Ảnh hưởng ngay lập tức | Bước xử lý đầu tiên |
| --- | --- | --- | --- |
| Publish tới exchange chưa tồn tại | Channel, thường `404 NOT_FOUND` | Channel phát lệnh bị đóng | Kiểm tra exchange, vhost, thứ tự khai báo/deployment |
| Khai báo lại queue với thuộc tính không tương đương | Channel, thường `406 PRECONDITION_FAILED` | Channel declare bị đóng | So sánh `durable`, `exclusive`, `autoDelete`, arguments/policy |
| Ack bằng delivery tag không thuộc channel hoặc đã ack | Channel, thường `406 PRECONDITION_FAILED` | Channel ack bị đóng; delivery chưa được ack an toàn | Xem cách quản lý delivery tag và consumer threading |
| Consumer để delivery quá hạn xác nhận theo cấu hình broker | Channel, có thể `406 PRECONDITION_FAILED` | Channel consumer đóng; message chưa ack có thể được requeue | Kiểm tra thời gian xử lý, timeout, prefetch |
| Sai mật khẩu/vhost khi bắt tay | Thiết lập connection | Connection không mở thành công | Kiểm tra credentials, permission trên vhost, TLS và log |
| Broker restart hoặc TCP reset | Connection/transport | Mọi channel thuộc connection mất | Kiểm tra broker/network và cơ chế reconnect |
| Broker gửi `connection.blocked` do alarm | **Không phải lỗi đóng** | Publishing có thể bị chặn, consuming/giám sát tùy trạng thái | Kiểm tra memory/disk alarm và tốc độ xử lý |
| Consumer `basic.nack(requeue=false)` hợp lệ | **Không phải lỗi giao thức** | Delivery được reject; có thể đi DLX nếu cấu hình | Theo dõi dead-letter và retry của ứng dụng |

Lưu ý: bảng mô tả hành vi **thường gặp trong AMQP 0-9-1**, không phải quy tắc rằng mọi trường hợp có cùng reply code đều luôn đóng ở một cấp. Cần đọc **phương thức đóng, giai đoạn xảy ra lỗi và log thực tế**.

## 3. Vì sao broker chỉ đóng một channel trong nhiều trường hợp?

AMQP multiplexing cho phép các channel độc lập chia sẻ một connection. Một phương thức không hợp lệ trên channel A thường không bắt buộc phá hủy channel B. Cách phân cấp này giúp cô lập lỗi logic của một luồng publish/consume, giảm chi phí reconnect toàn bộ TCP/TLS và cho phép ứng dụng xử lý có chủ đích.

Tuy vậy, **channel không phải ranh giới bảo mật tuyệt đối hoặc giao dịch biệt lập giữa các service**. Các channel trên cùng connection chia sẻ định danh đã xác thực, vhost và kết nối mạng. Nếu vhost sai, broker process chết hoặc đường truyền lỗi thì mọi channel cùng chịu ảnh hưởng.

Khi thiết kế ứng dụng, cần lưu ý:

- **Tài nguyên queue/exchange thuộc vhost**, không thuộc channel. Một channel bị đóng vì declare sai không làm queue tự mất đi.
- **Delivery tag có phạm vi channel**. Ack trên channel khác hoặc ack trùng tag có thể khiến broker đóng channel vì `unknown delivery tag`.
- **Publisher confirm sequence number cũng có phạm vi channel**. Không trộn trạng thái confirm giữa các channel, nhất là khi channel được tạo lại.
- **Consumer gắn với channel đăng ký nhận**. Khi channel đóng, consumer đó bị hủy; các message đã giao nhưng chưa ack thường trở lại trạng thái có thể giao lại theo cơ chế của queue khi broker xử lý đóng channel.
- **Queue bền vững không có nghĩa channel bền vững**. Classic/quorum queue quyết định cách lưu và chịu lỗi message; channel vẫn là phiên giao tiếp tạm thời.

## 4. Tác động đến publish và publisher confirms

Publisher confirm cho biết broker đã xử lý lệnh publish theo mức cam kết của đường dữ liệu liên quan; nó không xác nhận consumer đã commit nghiệp vụ.

Khi **channel publisher bị đóng** trước khi ứng dụng quan sát đủ confirm, những publish còn chờ xác nhận trở nên **không chắc chắn**: một số có thể đã được broker nhận/lưu, số khác có thể chưa. Đóng channel **không chứng minh toàn bộ các message chưa confirm đều thất bại**, và cũng không bảo đảm chúng đã thành công.

Khi **connection bị mất**, tình thế tương tự áp dụng cho mọi publisher channel nằm trên connection. Dù client có tự reconnect, việc mở lại connection/channel **không tự khôi phục được đầy đủ kết quả của từng publish đang chờ**.

Một chiến lược publisher đáng tin cậy thường cần:

1. Tạo **ID ổn định** cho message hoặc event nghiệp vụ.
2. Theo dõi các publish đang chờ confirm theo từng channel, xử lý **ack/nack/return** theo semantics tương ứng.
3. Khi channel/connection mất trước confirm, đưa message chưa rõ kết quả vào quy trình **retry có kiểm soát** hoặc outbox; tránh đánh dấu “đã gửi chắc chắn” khi chưa có căn cứ.
4. Thiết kế consumer **idempotent**, vì retry message đã được broker nhận có thể tạo delivery trùng.
5. Theo dõi queue đích, binding/routing key, quyền và vhost; với message cần đảm bảo route, bật và xử lý **mandatory return** phù hợp.

**Ví dụ:** Order Service publish `order.created` rồi connection đứt ngay trước lúc callback confirm chạy. Nếu retry cùng event, Billing Service có thể nhận hai lần. Cần dùng `eventId`/`orderId` để bảo đảm xử lý một lần ở cấp nghiệp vụ, chẳng hạn lưu dấu ID đã xử lý cùng transaction database. Đừng coi “broker chỉ trả một confirm” là bảo đảm exactly-once từ đầu đến cuối.

## 5. Tác động đến consumer acknowledgement, retry và dead-letter

Delivery đã gửi tới consumer nhưng **chưa được broker ghi nhận ack** vẫn có khả năng được giao lại khi channel hoặc connection đóng. Điều này quan trọng ở cả classic queue lẫn quorum queue, dù chi tiết lưu trữ và chính sách delivery khác nhau.

Giả sử Billing Service đọc message, ghi database xong rồi mất connection **trước khi `basic.ack` tới broker**. Broker không có bằng chứng message đã được xử lý; message có thể được giao lại. Đây là hành vi hợp lệ theo mô hình *at-least-once*, không phải lỗi “RabbitMQ gửi trùng vô lý”.

Nếu consumer sử dụng manual acknowledgement:

- Gọi **`basic.ack(deliveryTag, false)`** sau khi kết quả cần thiết đã được commit. Delivery tag phải lấy từ delivery của **đúng channel**.
- Dùng **`basic.nack`** hoặc **`basic.reject`** để từ chối delivery khi phù hợp. `requeue=true` có thể đưa message trở lại để xử lý; dùng liên tục dễ tạo vòng lặp lỗi.
- Với **`requeue=false`**, message có thể được chuyển tới dead-letter exchange (DLX) **nếu có cấu hình và điều kiện dead-letter phù hợp**; nếu không có đích thích hợp, message có thể bị loại bỏ.
- Nếu channel đã bị broker đóng, **không ack/nack lại trên channel đó**. Phần mềm cần tái lập consumer/channel rồi để broker quyết định redelivery theo trạng thái message.

Lỗi `406 PRECONDITION_FAILED - unknown delivery tag` thường là tín hiệu kỹ thuật rằng logic ack đang sai, chẳng hạn dùng tag từ consumer này trên channel khác hoặc ack cùng tag hai lần. **Tăng số lần retry hoặc tự reconnect không sửa được lỗi logic đó.**

Ở hệ thống nhiều message, giới hạn **prefetch** ngăn consumer giữ quá nhiều delivery chưa ack. Nếu logic xử lý lâu hơn giới hạn timeout acknowledgement của broker, RabbitMQ có thể đóng channel tiêu thụ; khi đó cần kiểm tra độ dài xử lý, timeout đã cấu hình và cách chia nhỏ tác vụ, thay vì vô điều kiện nâng timeout.

## 6. Ví dụ RabbitMQ Java Client: một channel hỏng, connection vẫn sống

Ví dụ sau dùng RabbitMQ Java Client (AMQP 0-9-1). Nó cố ý khai báo một queue hai lần với thuộc tính `durable` khác nhau. Bản khai báo thứ hai bị broker từ chối và **channel A** đóng; **channel B** vẫn có thể thực hiện `queueDeclarePassive` nếu connection hoạt động bình thường.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;

public class ChannelErrorDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Thay bằng host và cấu hình xác thực thực tế.

        try (Connection connection = factory.newConnection()) {
            Channel channelA = connection.createChannel();
            Channel channelB = connection.createChannel();

            connection.addShutdownListener(signal ->
                    System.out.println("CONNECTION shutdown: " + signal.getReason()));
            channelA.addShutdownListener(signal ->
                    System.out.println("CHANNEL A shutdown: " + signal.getReason()));

            channelA.queueDeclare("demo.jobs", true, false, false, null);

            try {
                // Queue này đã tồn tại với durable=true -> cố ý tạo 406.
                channelA.queueDeclare("demo.jobs", false, false, false, null);
            } catch (IOException expected) {
                System.out.println("Declare trên A thất bại: " + expected);
            }

            System.out.println("Connection open: " + connection.isOpen());
            System.out.println("Channel A open: " + channelA.isOpen());
            System.out.println("Channel B open: " + channelB.isOpen());

            // Vẫn truy vấn được queue bằng B khi connection còn khỏe.
            channelB.queueDeclarePassive("demo.jobs");
        }
    }
}
```

Trước khi chạy, chuẩn bị broker có thể truy cập tại `localhost:5672` với credentials/vhost hợp lệ và dependency RabbitMQ Java Client. Mẫu dùng tên queue `demo.jobs`; **chỉ chạy trong môi trường thử nghiệm**, vì lệnh khai báo chủ đích gây `PRECONDITION_FAILED`. Ở production, cần sửa cấu hình khai báo hoặc thực hiện kế hoạch migration thay đổi thuộc tính queue; không nên xoá queue có message để làm hết lỗi.

Trong Java Client, `ShutdownSignalException` cung cấp thông tin về tín hiệu đóng, gồm `getReason()` và `isHardError()`; `isHardError()` giúp phân biệt shutdown ở cấp **connection (hard error)** với **channel (soft error)** khi có shutdown signal tương ứng. Dù vậy, một lần lỗi TCP có thể xuất hiện dưới dạng `IOException`/shutdown ở nhiều vị trí; luôn đọc nguyên nhân gốc và phân biệt shutdown do ứng dụng chủ động gọi `close()`.

### Sau lỗi, có thể mở channel mới được không?

Nếu connection còn mở và **nguyên nhân đã được sửa**, có thể tạo một channel mới bằng `connection.createChannel()` để tiếp tục. Không có API nào “hồi sinh” chính channel đã bị broker đóng. Nếu connection đã đóng, phải tạo connection mới hoặc sử dụng cơ chế phục hồi phù hợp của client.

Đặc biệt, **không dùng cùng một Channel Java Client đồng thời từ nhiều thread** nếu thiếu thiết kế đồng bộ/đảm bảo phù hợp. Java Client khuyến nghị tránh chia sẻ channel tùy tiện giữa các thread, nhất là khi publish đồng thời; việc dùng chung sai có thể gây xen kẽ frame, lỗi xác nhận hoặc hoạt động khó dự đoán. Với consumer, phải bảo đảm ack đi trên channel phát delivery và không ack trùng.

## 7. Spring AMQP xử lý lỗi channel và connection ra sao?

Trong Spring AMQP, ứng dụng thường dùng **`CachingConnectionFactory`**, `RabbitTemplate` và listener container. Framework quản lý connection/channel thay cho việc mỗi lời gọi nghiệp vụ tự tạo socket. Channel lỗi có thể bị loại khỏi cache và được thay bằng channel mới, tùy cơ chế quản lý và cấu hình. **Điều đó không có nghĩa framework tự sửa sai topology, quyền, routing hay logic ACK**.

Ví dụ khai báo topology:

```java
@Configuration
class MessagingConfig {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Binding orderBinding(Queue billingQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

Nếu service khác từng khai báo `billing.jobs` với thuộc tính không tương đương, các thao tác declare của Spring có thể gặp **`406 PRECONDITION_FAILED`**. Khi đó cần kiểm tra definitions/policies hiện có và thống nhất cấu hình giữa các service. Khởi động lại listener nhiều lần không làm broker đổi thuộc tính queue đang tồn tại.

Ví dụ consumer manual ACK; lưu ý callback lấy đúng delivery tag từ message và ack qua **channel nhận message**:

```java
@Component
class BillingListener {
    private final BillingService billingService;

    BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs", ackMode = "MANUAL")
    public void handle(org.springframework.amqp.core.Message message,
                       com.rabbitmq.client.Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            billingService.processIdempotently(message.getBody());
        } catch (BusinessProcessingException ex) {
            // requeue=false: đi DLX nếu topology cấu hình phù hợp.
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

`BillingService` và `BusinessProcessingException` là các thành phần nghiệp vụ cần tự định nghĩa. Đây là mẫu minh hoạ cho **trường hợp lỗi xử lý có chủ đích đưa sang DLX**; cần phân loại riêng lỗi tạm thời để retry phù hợp. Nếu `basicAck` ném lỗi do channel hoặc connection đã đóng, **không tiếp tục `basicNack` trên chính channel bị đóng**. Redelivery có thể xảy ra nên nghiệp vụ vẫn phải idempotent. Khi dùng ack tự động của listener container (`AcknowledgeMode.AUTO`), container thường ack sau khi listener hoàn thành thành công; `AUTO` của Spring không đồng nghĩa AMQP `autoAck=true`.

### Connection recovery khác với sửa lỗi channel

Khi mạng mất, connection có thể được tái lập và listener container của Spring khởi tạo lại consumer. RabbitMQ Java Client cũng có cơ chế automatic network recovery với điều kiện cấu hình phù hợp; khi dùng Spring AMQP, cần tuân theo cách quản lý recovery của **phiên bản Spring đang dùng**, tránh cấu hình hai cơ chế recovery xung đột.

Không nên coi việc **automatic recovery** là giải pháp cho lỗi lệnh AMQP sai như `404` exchange không tồn tại, `406` queue declare mismatch hay ack sai delivery tag. Những lỗi này cần **sửa code, topology, permission hoặc cách quản lý channel**. Trong mọi trường hợp, ứng dụng vẫn phải xử lý trạng thái publish chưa confirm và redelivery sau recovery.

## 8. Quan sát và chẩn đoán ở broker

Muốn biết lỗi thuộc cấp nào, hãy đọc **tín hiệu đóng đầu tiên**, sau đó kiểm tra sự kiện phát sinh gần thời điểm đó. Không nên chỉ nhìn dòng “RabbitMQ connection lost” chung ở lớp framework.

Với RabbitMQ CLI trên node có quyền thích hợp, có thể kiểm tra:

```bash
# Node đang sống và tình trạng runtime.
rabbitmq-diagnostics status

# Connection hiện có; connection đã đóng sẽ không còn trong danh sách.
rabbitmqctl list_connections name state channels

# Các channel hiện tồn tại; channel đã đóng cũng không còn trong danh sách.
rabbitmqctl list_channels connection name number consumer_count

# Kiểm tra topology và khả năng nhận message trong vhost mặc định.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged consumers

# Nếu sự cố liên quan mất node hoặc failover.
rabbitmqctl cluster_status
```

Tên cột lệnh CLI có thể khác giữa các release; dùng trợ giúp của đúng phiên bản RabbitMQ nếu một tham số không được hỗ trợ. Log broker thường hữu ích nhất để xem **reply code, vhost, tên queue/exchange, tài khoản, channel/connection và thông báo heartbeat**. Management UI (nếu bật) hỗ trợ quan sát connection, channel, consumer, throughput và resource alarms, nhưng các thực thể đã đóng có thể biến mất khỏi danh sách hiện thời; cần đối chiếu log trước đó.

### Cách đọc tín hiệu trong log

| Dấu hiệu | Suy luận hợp lý | Không nên vội kết luận |
| --- | --- | --- |
| `channel.close`, `NOT_FOUND`, tên exchange/queue | Kiểm tra topology trong đúng vhost | Không phải cứ có lỗi channel là TCP đã mất |
| `channel.close`, `PRECONDITION_FAILED`, `inequivalent arg` | Tài nguyên đã tồn tại với thuộc tính khác | Không phải broker tự động sửa cấu hình |
| `unknown delivery tag` | ACK/NACK dùng tag sai phạm vi hoặc lặp | Không phải nên retry ack trên channel mới với tag cũ |
| `connection.close` kèm reply code | Broker đóng ở phạm vi connection | Không phải chắc chắn mọi queue đang lỗi |
| `missed heartbeats`, socket reset hoặc I/O timeout | Connection mạng không còn dùng được | Không chắc publish cuối cùng đã thất bại hay thành công |
| `connection.blocked` / alarm | Broker đang giới hạn tốc độ vì tài nguyên | Không đồng nghĩa connection đã bị đóng |

### Khi cluster có nhiều node

Client gắn với một RabbitMQ node cụ thể cho mỗi connection, dù có load balancer phía trước. Khi node đó hỏng, **connection đến node hỏng bị gián đoạn**; việc ứng dụng kết nối sang node khác không bảo đảm queue nào cũng sẵn sàng. Phải kiểm tra loại queue và trạng thái dữ liệu: **quorum queue** cần đa số thành viên khả dụng, trong khi classic queue thông thường không tự động có bản sao trên mọi node.

Lỗi `404` khi client chuyển node không nên bị quy kết ngay cho replication: cũng có thể do vhost khác, tài nguyên chưa khai báo, quyền hoặc thứ tự khởi động. Sức khỏe cluster và vấn đề lỗi channel là **hai lớp chẩn đoán cần xem cùng nhau**.

## 9. Runbook xử lý theo tình huống

### A. Chỉ một channel bị đóng do `404` hoặc `406`

1. Trích xuất **reply code**, tên resource, vhost, phương thức phát sinh lỗi và stack trace đầu tiên.
2. So sánh topology/arguments/permissions giữa code, cấu hình Spring và broker hiện hữu. Với `unknown delivery tag`, kiểm tra luồng nhận và ACK.
3. Sửa nguyên nhân: tạo đúng exchange/queue, chỉnh binding, thống nhất kiểu queue, sửa permission hoặc ack trên đúng channel.
4. Tạo channel mới/khởi động lại thành phần cần thiết theo framework, thử một publish/consume nhỏ và quan sát log.
5. Xử lý publish chưa confirm hoặc consumer delivery chưa ack theo cơ chế retry + idempotency.

### B. Connection bị đóng hoặc mất TCP

1. Phân biệt **application close**, **server-initiated close**, lỗi bắt tay và **network loss** qua log/time stamp.
2. Kiểm tra host/port, DNS, firewall, TLS, credentials, vhost, heartbeat, broker health và load balancer.
3. Dùng cơ chế reconnect/recovery có giới hạn, exponential backoff và jitter phù hợp; không mở connection mới trong vòng lặp nóng không kiểm soát.
4. Tạo lại consumer/channel/topology theo trách nhiệm của client/framework; kiểm tra queue availability và quyền trên node mới.
5. Đối soát publish chưa confirm, message có thể redeliver và trạng thái nghiệp vụ đã commit.

### C. Không có `close`, nhưng message bị chậm

Kiểm tra `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rate, prefetch, số consumer, memory/disk alarm, connection blocked và độ trễ downstream. Nếu message vẫn được publish nhưng thiếu route, kiểm tra `mandatory` returns và bindings. **Latency hoặc backlog tăng tự nó chưa phải lỗi channel/connection**.

## 10. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Một channel lỗi thì mọi channel đều bị đóng.” | Lỗi channel thường chỉ đóng channel đó; lỗi connection mới ảnh hưởng toàn bộ channel thuộc connection. |
| “Reconnect sẽ sửa mọi `PRECONDITION_FAILED`.” | Reconnect không thay đổi thuộc tính queue đã tồn tại hoặc delivery tag bị dùng sai. |
| “Channel mới có thể ACK delivery của channel cũ.” | Delivery tag có phạm vi channel; channel mới không sở hữu tag cũ. |
| “Publisher mất connection tức là message cuối chưa tới broker.” | Kết quả của publish chưa confirm là không chắc chắn; retry có thể dẫn đến trùng. |
| “Publisher confirm thành công nghĩa là consumer đã hoàn tất.” | Confirm của broker và consumer acknowledgement là hai giai đoạn độc lập. |
| “`basic.nack` là lỗi protocol.” | NACK là phương thức điều khiển delivery hợp lệ; việc sử dụng sai tag mới có thể gây lỗi. |
| “Chỉ cần quorum queue thì không cần recovery phía client.” | Quorum giúp chịu lỗi dữ liệu khi còn đa số, không giữ sống connection TCP hoặc xóa nhu cầu xử lý retry/duplicate. |

## 11. Tự kiểm tra bằng tình huống

1. Một ứng dụng có một connection, ba channel. Channel khai báo `orders.queue` với `durable=false` trong khi queue đã tồn tại với `durable=true`. Channel nào bị ảnh hưởng? Bạn sửa gì trước khi mở channel mới?
2. Publisher nhận callback lỗi connection ngay sau `basic.publish`, trước khi nhận confirm. Có thể kết luận message chưa được broker lưu không? Làm thế nào tránh trùng khi gửi lại?
3. Consumer xử lý xong database rồi ACK bằng delivery tag lấy từ một channel khác. Broker có thể phản ứng ra sao? Vì sao mở channel mới và gửi lại tag cũ không giải quyết được lỗi?
4. Trong cluster ba node, một node restart làm client mất TCP. Tại sao cần kiểm tra cả recovery của connection **và** tình trạng quorum queue?
5. Broker báo `connection.blocked` khi vượt memory watermark nhưng chưa `connection.close`. Có nên coi đây là mất connection không? Nên kiểm tra số liệu nào?
6. Spring AMQP liên tục báo `PRECONDITION_FAILED` khi tự khai báo queue. Restart pod có khắc phục triệt để không? Cần kiểm tra cấu hình nào ở client và broker?

**Ghi nhớ:** **Channel error** thường là lỗi thao tác AMQP trong phạm vi một channel, cần sửa lệnh, topology hoặc cách ACK rồi tạo channel mới. **Connection error** làm mất phiên giao thức và tất cả channel liên quan, đòi hỏi kiểm tra đường truyền, xác thực, broker và cơ chế reconnect. Cả hai đều có thể khiến publish chưa confirm hoặc delivery chưa ack rơi vào trạng thái phải đối soát; vì vậy **publisher confirm, consumer acknowledgement, retry có kiểm soát, idempotency và giám sát** là các phần không thể tách rời khi vận hành RabbitMQ tin cậy.
