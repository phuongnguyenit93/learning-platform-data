# Thời hạn acknowledgement và cách xử lý tác vụ kéo dài

Consumer trong RabbitMQ thường nhận message nhanh hơn thời gian hoàn thành công việc nghiệp vụ. Một message yêu cầu tạo báo cáo có thể cần 40 phút, dựng video mất hai giờ, hoặc gọi dịch vụ ngoài bị treo mà không phản hồi. Với chế độ **manual acknowledgement**, RabbitMQ giữ delivery ở trạng thái **chưa ACK (unacknowledged)** cho đến khi consumer xác nhận. Broker cũng có cơ chế **delivery acknowledgement timeout** để không cho consumer giữ message chưa xác nhận quá lâu trong những queue và phiên bản được hỗ trợ.

Nếu tác vụ thật sự kéo dài hơn thời hạn này, broker có thể **thu hồi delivery và cho giao lại**, trong khi tiến trình cũ **vẫn có khả năng tiếp tục thực thi side effect**. Việc chỉ tăng timeout, hoặc ACK ngay khi vừa nhận message, không tự động biến công việc kéo dài thành an toàn.

Bài học nằm trong chương **Xác nhận xử lý** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Trọng tâm là thời hạn ACK, hành vi khác nhau giữa các phiên bản RabbitMQ, cách lập kế hoạch tác vụ kéo dài bằng Java hoặc Spring AMQP và cách kết hợp publisher confirms, consumer ACK, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **delivery acknowledgement timeout** là gì, tại sao broker đặt giới hạn và vì sao ACK muộn có thể không còn hợp lệ.
- Phân biệt **RabbitMQ 4.2 trở về trước** với **RabbitMQ 4.3 trở lên** về queue type và phản ứng khi hết hạn ACK.
- Phân biệt thời hạn ACK với **heartbeat**, thời gian kết nối, consumer callback deadline, message TTL và publisher confirm timeout.
- Cấu hình `consumer_timeout`, policy `consumer-timeout` và optional argument `x-consumer-timeout` đúng đơn vị mili-giây.
- Xây dựng consumer xử lý lâu có **manual ACK, prefetch giới hạn, graceful shutdown, idempotency, lease/checkpoint và cơ chế khôi phục**.
- Chọn giữa **giữ unacked cho đến khi làm xong** và **ghi công việc vào kho bền vững rồi ACK sớm**.
- Chẩn đoán consumer bị cancel, lỗi `PRECONDITION_FAILED`, redelivery, backlog và tác vụ bị thực hiện lặp.

## 2. Vòng đời một delivery chưa xác nhận

Publisher gửi message bằng `basic.publish` tới exchange. Exchange dùng binding/routing key để đưa message đến queue. Consumer đăng ký với `autoAck=false` nhận message cùng **delivery tag** và xử lý nghiệp vụ. Chỉ sau khi kết quả cần thiết đã được commit, consumer mới gửi `basic.ack` trên **đúng channel chứa delivery tag**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ queue
    participant C as Consumer
    participant DB as Business database
    P->>R: basic.publish qua exchange/binding
    R->>C: basic.deliver(tag=41, autoAck=false)
    Note over R,C: Delivery đang unacknowledged
    C->>DB: Thực hiện tác vụ
    DB-->>C: COMMIT thành công
    C-->>R: basic.ack(tag=41, multiple=false)
    Note over R: Kết thúc trách nhiệm giao delivery 41
```

**Đừng ACK khi mới nhận message** nếu công việc bắt buộc hoàn tất mà chưa có điểm lưu bền vững khác. Nếu process chết sau ACK nhưng trước DB commit, broker đã coi delivery được xử lý và không tự giao lại. Ngược lại, nếu DB commit xong nhưng ACK không đến broker, message có thể được **redeliver**, vì vậy consumer phải **idempotent**.

Các trạng thái thường gặp:

| Thời điểm | Trạng thái phía queue | Nếu consumer mất kết nối |
| --- | --- | --- |
| Message chưa được giao | `messages_ready` | Consumer khác có thể nhận khi có khả năng phục vụ |
| Message đã được giao, chưa ACK | `messages_unacknowledged` | Có thể requeue/redeliver theo ngữ nghĩa queue |
| Message đã được broker nhận ACK | Delivery không còn chờ ACK | Không tự redeliver do mất connection của consumer |
| Consumer ACK sai channel/tag hoặc ACK sau channel đã đóng | Không có ACK hợp lệ cho delivery cũ | Có thể nhận lỗi giao thức; không dùng tag cũ trên channel mới |

**Delivery tag là định danh của delivery trong một AMQP channel**, không phải ID message xuyên các lần retry. Tag `41` ở channel cũ không có ý nghĩa để ACK trên channel mới. Để nhận diện nghiệp vụ trùng lặp cần dùng `eventId`/`jobId` ổn định trong payload/properties.

## 3. Delivery acknowledgement timeout là gì?

RabbitMQ sử dụng **consumer delivery acknowledgement timeout** để phát hiện consumer giữ message chưa ACK quá lâu. Điều này giúp giới hạn các delivery bị treo, tăng khả năng xử lý lại công việc và tránh một số vấn đề giữ dữ liệu/giải phóng tài nguyên lưu trữ khi consumer mãi không xác nhận. **Giá trị mặc định được tài liệu RabbitMQ ghi nhận là 30 phút = 1.800.000 mili-giây.**

Hãy hình dung:

```text
T0:  RabbitMQ deliver M1, consumer bắt đầu xử lý báo cáo
T+25 phút: M1 vẫn unacknowledged
T+30 phút: M1 vẫn chưa ACK; có thể chạm giới hạn của broker
T+31 phút: broker xử lý timeout theo queue type, protocol và version
T+35 phút: worker cũ hoàn tất report và thử ACK
```

Lúc worker cũ định ACK, consumer có thể đã bị **cancel** hoặc channel đã bị **đóng**. Một consumer khác có thể đang xử lý lại M1. Vì vậy, **timeout không phải thao tác hủy code đang chạy trong JVM**.

### 3.1. Khác biệt quan trọng theo phiên bản RabbitMQ

**Hành vi RabbitMQ đã thay đổi từ phiên bản 4.3.** Khi vận hành, cần kiểm tra broker version và loại queue trước khi suy đoán lỗi.

| Yếu tố | RabbitMQ 3.12–4.2 (hành vi truyền thống) | RabbitMQ 4.3 trở lên (hành vi mới) |
| --- | --- | --- |
| Phạm vi consumer ACK timeout | Được kiểm tra trên các queue được hỗ trợ, bao gồm classic và quorum theo tài liệu phiên bản | **Chỉ còn hỗ trợ đối với quorum queue** trong RabbitMQ mã nguồn mở; classic queues và streams không đánh giá timeout này |
| AMQP 0-9-1 khi timeout | Broker **đóng channel** với `406 PRECONDITION_FAILED`; các delivery chưa ACK trên channel liên quan có thể được requeue | Nếu client hỗ trợ `consumer_cancel_notify`, broker **basic.cancel consumer bị timeout**, không cần đóng cả channel; nếu không, fallback đóng channel với `PRECONDITION_FAILED` |
| Phạm vi ảnh hưởng | Có thể tác động **mọi consumer trên cùng channel**, không chỉ consumer quá hạn | Có thể hạn chế vào **consumer bị timeout**, giúp consumer khác trên channel tiếp tục hoạt động |
| Sau timeout | Delivery chưa ACK có thể được giao lại | Delivery bị timeout được đưa lại về queue để redeliver |
| Giá trị mặc định | 30 phút | 30 phút |
| Per-queue timeout | Có từ RabbitMQ 3.12 | Có; thêm cấu hình per-consumer trong các phiên bản mới |

Đây là **khác biệt vận hành trọng yếu**. Ví dụ nói “mọi lần quá hạn ACK luôn làm channel đóng với 406” là không còn chính xác đối với RabbitMQ 4.3+ và client hỗ trợ consumer cancel notifications. Ngược lại, nói “timeout chỉ cancel một consumer” cũng **không đúng cho các broker 4.2 trở về trước**, hoặc client 4.3+ không hỗ trợ capability cần thiết.

> Xem tài liệu chính thức: [Consumers — Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers), [RabbitMQ 4.1 Consumers](https://www.rabbitmq.com/docs/4.1/consumers) và [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release). Với môi trường đang chạy, đối chiếu tài liệu theo **đúng release**; không áp một runbook duy nhất cho mọi phiên bản.

### 3.2. Broker không thể biết transaction đang “sắp xong”

RabbitMQ không quan sát được tiến độ bên trong một lệnh SQL hoặc request HTTP ở consumer. Việc ứng dụng ghi log `progress=90%`, gửi heartbeat AMQP hay cập nhật một bảng progress **không có nghĩa thời hạn ACK được reset**. Đừng tạo một “ACK heartbeat” bằng cách gọi `basic.ack` lặp lại cho cùng tag: ACK là thao tác **kết thúc delivery**, không phải gia hạn.

Nếu app vẫn khỏe nhưng giữ M1 unacked quá ngưỡng, RabbitMQ có thể thu hồi consumer/delivery theo phiên bản. Lúc ấy, app phải chấp nhận rằng **delivery có thể đã thuộc về consumer khác**, ngay cả khi thread cũ chưa dừng.

### 3.3. Timeout không nhất thiết kích hoạt đúng mili-giây

Trong các RabbitMQ release cũ như 4.1/4.2, kiểm tra ACK timeout được thực hiện **định kỳ**, tài liệu mô tả chu kỳ một phút. Do đó nếu cấu hình 30 phút thì không nên kỳ vọng luôn nhận lỗi chính xác lúc `T+30:00.000`. Trong phiên bản mới, cách kiểm tra đã được chuyển về queue; tiếp tục xem đây là **giới hạn bảo vệ**, không phải đồng hồ hẹn giờ xử lý nghiệp vụ chính xác đến mili-giây.

## 4. Đừng nhầm ACK deadline với các loại thời hạn khác

| Thời hạn/cơ chế | Dùng để làm gì? | Không làm gì? |
| --- | --- | --- |
| **Consumer acknowledgement timeout** | Giới hạn thời gian giữ delivery chưa ACK theo queue/version | Không tự hủy tác vụ DB/HTTP đang chạy |
| **AMQP heartbeat** | Phát hiện connection không còn hoạt động | Không reset thời hạn ACK và không chứng minh xử lý xong |
| **Connection/socket timeout** | Giới hạn bắt tay kết nối hoặc thao tác network cụ thể | Không giới hạn trực tiếp thời gian callback nghiệp vụ |
| **Publisher confirm timeout** | Publisher chờ broker xác nhận publish | Không phải consumer ACK; không biết consumer đã hoàn tất |
| **Message TTL / expiration** | Giới hạn tuổi message theo semantics của queue và policy | Không phải giới hạn thời gian xử lý một delivery đang diễn ra và không hủy side effect |
| **Application deadline** | Hạn cuối do hợp đồng nghiệp vụ quy định | Không tự làm broker ACK/NACK hay đóng channel |
| **HTTP/DB client timeout** | Tránh đợi downstream vô hạn | Không tự đồng bộ tình trạng delivery với broker |
| **Kubernetes termination grace period** | Cho container thời gian dừng có kiểm soát | Không bảo đảm mọi việc dài hàng giờ sẽ kịp hoàn tất |

Một thiết kế đúng cần chỉ ra rõ **ai chịu trách nhiệm** ở mỗi lớp. Ví dụ, một HTTP client timeout sau 20 giây chỉ giúp consumer không treo ở bước gọi HTTP; nó không thay thế thời hạn ACK của queue. Tương tự, consumer đang gửi AMQP heartbeats đều đặn có thể vẫn không ACK message suốt một giờ.

## 5. Cấu hình thời hạn ACK trong RabbitMQ

### 5.1. Cấu hình toàn node

Trong `rabbitmq.conf` của broker:

```ini
# Giá trị tính bằng mili-giây.
# 30 phút:
consumer_timeout = 1800000

# Ví dụ tăng toàn node lên 1 giờ:
# consumer_timeout = 3600000
```

Cấu hình này áp dụng cho phạm vi và loại queue được **RabbitMQ release đang chạy** hỗ trợ. Không tăng toàn cluster chỉ để phục vụ một queue có job rất lâu nếu những queue khác đang cần phát hiện worker treo sớm. Một thay đổi cấu hình node cần được quản lý qua quy trình vận hành phù hợp; một số thay đổi yêu cầu reload/restart theo hướng dẫn release.

**Giá trị cần chọn theo SLA và phân phối thời gian xử lý thực tế**, không mặc định tăng từ 30 phút lên 24 giờ. Timeout quá dài khiến delivery bị treo giữ tài nguyên lâu và chậm phát hiện lỗi; timeout quá ngắn gây redelivery dù worker bình thường đang xử lý hợp lệ.

### 5.2. Cấu hình theo queue qua policy

Từ RabbitMQ 3.12, hỗ trợ policy `consumer-timeout` để điều chỉnh thời hạn theo queue. Với quorum queue và RabbitMQ phiên bản hiện hành, ví dụ:

```bash
rabbitmqctl set_policy -p / long_job_ack_timeout \
  "^longjobs\." '{"consumer-timeout":7200000}' \
  --apply-to quorum_queues
```

Lệnh minh họa đặt thời hạn **2 giờ** cho những quorum queue có tên phù hợp. Regex chỉ là ví dụ, cần lựa chọn tên thực tế; policy áp dụng cho queue đúng vhost, loại queue và quyền của tài khoản vận hành. Một số release cũ có cách áp dụng tương ứng cho classic queue; **không sao chép `--apply-to classic_queues` vào RabbitMQ 4.3+ với kỳ vọng bật lại cơ chế đã bỏ**.

Policy thích hợp khi cần điều chỉnh giá trị mà không muốn đặt cùng một optional argument cố định trong mọi service. Trước khi dùng, kiểm tra tính tương thích và precedence giữa queue arguments, policy và operator policy nếu được cấu hình.

### 5.3. Cấu hình `x-consumer-timeout` khi khai báo queue

Trong RabbitMQ Java Client, tạo **quorum queue mới**:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-consumer-timeout", 7_200_000); // 2 giờ, đơn vị ms.

channel.queueDeclare(
        "longjobs.render.v2", // Tên queue mới dành cho bài lab
        true,                 // durable
        false,                // non-exclusive
        false,                // non-auto-delete
        args);
```

Những queue đã được tạo với **arguments khác** có thể trả `406 PRECONDITION_FAILED` khi được khai báo lại không tương đương. Vì vậy, không bật `x-consumer-timeout` trực tiếp bằng cách sửa bean cùng tên queue production đang có dữ liệu mà chưa đối soát topology. Nếu cần migration, tạo queue mới và chuyển routing/consumer có kế hoạch.

### 5.4. Per-consumer timeout từ RabbitMQ 4.3

RabbitMQ 4.3 giới thiệu thứ tự ưu tiên cấu hình timeout cho quorum queue:

1. **Consumer argument** `x-consumer-timeout` khi đăng ký consumer (ưu tiên cao nhất).
2. **Queue argument** `x-consumer-timeout` khi khai báo queue.
3. **Queue policy** với key `consumer-timeout`.
4. **Global** `consumer_timeout` trong `rabbitmq.conf` (mặc định 1.800.000 ms).

Đây là khả năng **theo phiên bản**. Nếu ứng dụng dùng Java Client/Spring AMQP chưa hỗ trợ cách truyền consumer arguments phù hợp, hãy dùng queue argument/policy sau khi xác minh tương thích. Không giả định một cấu hình riêng ở consumer của RabbitMQ 4.3 sẽ hoạt động trên RabbitMQ 4.2.

## 6. Khi nào nên tăng timeout, khi nào nên thiết kế lại tác vụ?

Tăng thời hạn ACK là hợp lý khi **tác vụ được thực hiện trong một khoảng thời gian hữu hạn, có thể đo/giới hạn, idempotent và có cơ chế khôi phục**. Nhưng đối với công việc chạy hàng giờ, đẩy delivery chưa ACK trong suốt vòng đời job thường không phải lựa chọn hiệu quả nhất.

| Mô hình | Thời điểm ACK | Phù hợp | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Giữ delivery đến khi job hoàn tất** | Sau khi commit kết quả cuối | Job kéo dài vừa phải, không cần chuyển workflow qua nhiều tiến trình | Giữ unacked lâu; timeout, crash, redelivery, tài nguyên worker |
| **Chia job thành bước nhỏ** | ACK mỗi bước sau khi đã commit trạng thái và phát bước kế tiếp an toàn | Báo cáo nhiều giai đoạn, nhập dữ liệu theo lô | Cần state machine, outbox và chống trùng giữa các bước |
| **Durable handoff sang job store** | ACK sau khi transaction lưu job/payload tham chiếu vào DB bền vững | Job chạy nhiều giờ/ngày, cần theo dõi và tiếp tục sau crash | Phải tự quản lý lease, retry, recovery và timeout của job |
| **Workflow engine/orchestrator** | ACK khi workflow/tác vụ đã được ghi bền vững theo hợp đồng | Nhiều bước, đợi ngoại hệ thống, saga, có deadline | Thêm hạ tầng/quản trị trạng thái |
| **ACK ngay khi mới enqueue vào thread pool trong RAM** | Trước khi có trạng thái bền vững | **Không nên** cho việc quan trọng | Process crash làm mất công việc dù RabbitMQ đã ACK |

Một dấu hiệu cần xem lại kiến trúc: **thời gian xử lý tối đa không thể dự đoán**, hoặc consumer phải giữ connection/channel cùng delivery suốt nhiều giờ chỉ để đợi một API bên ngoài. Khi đó nên coi RabbitMQ là **bộ phân phối yêu cầu bắt đầu công việc**, còn một kho trạng thái bền vững chịu trách nhiệm theo dõi **tiến trình thực hiện**.

## 7. Phương án A — giữ manual ACK cho đến khi commit

### 7.1. Điều kiện để cách này an toàn tương đối

Giả sử một job xử lý ảnh mất 10–20 phút, queue có ACK timeout phù hợp (ví dụ 60 phút), consumer:

1. Nhận message với `autoAck=false`.
2. Xác thực schema, event ID, authorization và giới hạn kích thước.
3. Xử lý công việc **đồng bộ hoặc có future mà container chờ hoàn tất thật**.
4. Commit kết quả hoặc lưu checkpoint cần thiết vào database/object storage.
5. Chỉ khi commit thành công mới gửi `basicAck` trên đúng channel.
6. Nếu lỗi, phân loại để NACK, retry có delay hoặc dead-letter. Không requeue nóng vô hạn.

Ở đây, timeout phải dài hơn thời gian xử lý hợp lệ **bao gồm cả độ trễ bất thường được chấp nhận**, nhưng vẫn hữu hạn. Cần quan sát p95/p99/max của thời gian ACK và số job quá ngưỡng.

### 7.2. Java Client: một worker giữ ACK đến sau commit

Ví dụ mang tính hướng dẫn, với `renderService.renderAndCommit` là hàm **đồng bộ** tự triển khai, chỉ trả về sau khi kết quả được lưu bền vững. Code chạy trên queue đã provision với timeout phù hợp; không tự tạo queue production.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.io.IOException;
import java.util.concurrent.CountDownLatch;

public class LongTaskConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: cấu hình vhost, TLS, credentials và reconnect phù hợp.

        RenderService renderService = new RenderService(); // Lớp nghiệp vụ tự xây.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);  // Giữ số delivery chưa ACK nhỏ.
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    // Phải dùng jobId/eventId ổn định để chống xử lý trùng.
                    renderService.renderAndCommit(delivery.getBody());
                    // Gửi ACK trên channel đã nhận delivery, sau COMMIT.
                    channel.basicAck(tag, false);
                } catch (InvalidJobException invalid) {
                    // Chỉ an toàn nếu queue có DLX/quarantine phù hợp.
                    channel.basicNack(tag, false, false);
                } catch (TransientJobException transientFailure) {
                    // Không requeue nóng trong production; cấu hình delayed retry.
                    channel.basicNack(tag, false, false);
                } catch (IOException channelError) {
                    // Channel có thể đã đóng vì timeout/connection loss.
                    // Không ACK lại bằng channel mới với tag cũ.
                    System.err.println("ACK/NACK không xác định: " +
                            channelError.getClass().getSimpleName());
                }
            };

            channel.basicConsume(
                    "longjobs.render.v2", false, onDelivery,
                    consumerTag -> System.out.println("Consumer cancelled"));
            new CountDownLatch(1).await();
        }
    }
}
```

**Lưu ý cho code mẫu:**

- `RenderService`, `InvalidJobException`, `TransientJobException` là lớp/ngoại lệ nghiệp vụ giả định; người học phải định nghĩa và triển khai.
- Với `requeue=false`, **message có thể bị loại bỏ** nếu không có DLX hoặc cơ chế retry tương ứng. Production cần chủ động cấu hình DLX/delayed retry, monitoring và replay.
- Nếu callback ném một lỗi không dự kiến, ứng dụng cần cơ chế xử lý để **không giữ delivery unacked vô thời hạn**; việc đóng channel khiến những delivery chưa ACK có thể được giao lại.
- **Không dùng channel cũ sau khi đã bị đóng** và không ACK/NACK lại cùng tag. Khi callback tiếp tục chạy sau cancel, không được giả định broker còn giữ delivery chờ ACK.
- Không chia sẻ `Channel` tùy tiện giữa nhiều thread xử lý hoặc gửi multi-ACK; đây là ví dụ đơn giản một consumer, một channel.

### 7.3. Spring AMQP: không ACK trước khi tác vụ thật sự xong

Một listener `AcknowledgeMode.AUTO` của Spring AMQP thường cho container gửi `basic.ack` **sau khi method hoàn thành thành công**, khác với AMQP `autoAck=true`. Với tác vụ dài, đảm bảo method **chỉ hoàn thành khi commit cuối đã xảy ra**, hoặc dùng cơ chế async completion được phiên bản Spring hỗ trợ đúng cách.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RenderListener {
    private final RenderService service;

    public RenderListener(RenderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "longjobs.render.v2", ackMode = "AUTO")
    public void handle(byte[] payload) {
        // Đồng bộ: không return khi job vẫn đang chạy trong thread khác.
        service.renderAndCommit(payload);
        // Chỉ khi method return thành công container mới ACK theo cấu hình.
    }
}
```

Không làm như sau nếu không có quản lý async completion tương ứng:

```java
@RabbitListener(queues = "longjobs.render.v2", ackMode = "AUTO")
public void unsafeHandle(byte[] payload) {
    executor.submit(() -> service.renderAndCommit(payload));
    // Method return ngay: container có thể ACK trước khi thread pool commit.
}
```

Việc dùng `@Async` hoặc `CompletableFuture` cũng cần kiểm tra kiểu return được phiên bản Spring AMQP hỗ trợ và cách container xử lý hoàn tất/lỗi. Không chuyển sang asynchronous processing mà vẫn coi **method return** là **business completion** nếu thực tế chưa đúng.

### 7.4. Spring manual ACK

Khi cần phân loại lỗi hoặc điều khiển thời điểm ACK cụ thể:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualRenderListener {
    private final RenderService service;

    public ManualRenderListener(RenderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "longjobs.render.v2", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            service.renderAndCommit(message.getBody());
            channel.basicAck(tag, false);
        } catch (InvalidJobException invalid) {
            channel.basicNack(tag, false, false); // DLX nếu đã cấu hình.
        } catch (TransientJobException temporary) {
            channel.basicNack(tag, false, false); // Delayed retry nếu đã thiết kế.
        }
        // Production còn phải xử lý các exception ngoài dự kiến,
        // channel shutdown, timeout và shutdown có kiểm soát.
    }
}
```

Chế độ `MANUAL` không tự an toàn hơn `AUTO` khi developer quên ACK, ACK hai lần hoặc ACK quá sớm. Nếu code job kéo dài quá broker timeout, cả hai chế độ đều cần thiết kế cách giữ/thu hồi delivery phù hợp.

## 8. Phương án B — lưu job bền vững rồi ACK sớm

Với công việc chạy một hoặc nhiều giờ, cần chờ hệ thống bên ngoài hoặc phải tiếp tục sau nhiều lần restart, thường nên **tách “nhận yêu cầu” khỏi “thực thi job”**:

1. Consumer RabbitMQ nhận một message **nhỏ**, chứa `jobId`, `eventId`, loại công việc và tham chiếu tới payload (không chứa credential).
2. Trong một **transaction database**, ghi job vào bảng `jobs` hoặc xác nhận job đã tồn tại theo unique key.
3. **Chỉ sau khi commit bền vững**, consumer gửi ACK cho RabbitMQ.
4. Một worker riêng lấy job ở trạng thái `READY` và xử lý, cập nhật checkpoint/progress, lease và kết quả.
5. Khi worker crash, job store phát hiện lease hết hạn và cho worker khác tiếp tục/retry, kèm **fencing/idempotency** để tránh hai worker cùng commit side effect.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E --> Q["RabbitMQ job-request queue"]
    Q --> C["Receiver: validate + persist"]
    C -->|"DB transaction"| DB[("Durable jobs table")]
    C -.->|"basic.ack sau COMMIT"| Q
    DB --> W1["Job worker A"]
    DB --> W2["Job worker B"]
    W1 -.->|"checkpoint / progress"| DB
    W2 -.->|"lease / retry"| DB
    DB --> RESULT["Kết quả/report"]
```

Điểm then chốt: **ACK sớm là an toàn chỉ sau khi đã có một hệ thống bền vững khác chịu trách nhiệm khôi phục công việc**. ACK ngay sau khi enqueue vào thread pool hoặc một queue trong RAM **không đủ**, bởi process crash sẽ mất việc.

### 8.1. Hợp đồng message ngắn gọn

```json
{
  "eventId": "evt-4d3e",
  "jobId": "job-8ab1",
  "jobType": "report.generate",
  "schemaVersion": 1,
  "payloadRef": "object://secure-bucket/report-input/job-8ab1",
  "requestedAt": "2026-11-28T04:00:00Z"
}
```

`payloadRef` là tham chiếu minh họa; quyền đọc, mã hóa, retention, checksum và chủ sở hữu của object storage phải được quản lý riêng. Không gửi mật khẩu, API key hay URL chứa token dài hạn trong body hoặc headers. Hạn chế ghi payload vào log hoặc DLQ không được kiểm soát.

### 8.2. Bảng trạng thái job (minh họa)

```sql
CREATE TABLE jobs (
    job_id          VARCHAR(100) PRIMARY KEY,
    event_id        VARCHAR(100) NOT NULL UNIQUE,
    job_type        VARCHAR(120) NOT NULL,
    payload_ref     VARCHAR(500) NOT NULL,
    status          VARCHAR(32) NOT NULL,
    lease_owner     VARCHAR(100),
    lease_until     TIMESTAMP,
    fencing_epoch   BIGINT NOT NULL DEFAULT 0,
    progress_step   INTEGER NOT NULL DEFAULT 0,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL
);
```

Các trạng thái ví dụ: `READY` → `RUNNING` → `SUCCEEDED`, hoặc `RUNNING` → `RETRY_WAIT` → `RUNNING`, và `FAILED_PERMANENTLY` sau khi hết retry budget. Đây là **schema minh họa**, cần xây dựng indexes, transaction boundaries, concurrency control, retention và dữ liệu phiên bản phù hợp DB thực tế.

**Trình tự nhận và xác nhận:**

```text
RabbitMQ delivers M(jobId)
  -> validate schema/authorization
  -> INSERT job nếu chưa có (idempotent theo jobId/eventId)
  -> COMMIT transaction DB
  -> basic.ack của delivery M

Job worker, độc lập với AMQP delivery:
  -> claim job READY bằng transaction/lease + fencing_epoch
  -> xử lý từng bước, ghi checkpoint bền vững
  -> gia hạn lease của job store theo điều kiện
  -> hoàn tất/commit kết quả đúng fencing_epoch
  -> nếu crash: hệ thống job store cho phép recovery sau lease expiry
```

Điểm khác biệt là **lease của job store có thể được gia hạn bằng logic riêng**, còn **RabbitMQ delivery acknowledgement không được gia hạn bằng cách gửi ACK một phần hoặc lặp ACK**.

### 8.3. Vì sao cần lease và fencing?

Nếu worker A lấy job, mất kết nối DB một lúc và lease hết hạn, worker B có thể lấy job đó. Khi A kết nối lại, **cả hai có khả năng tiếp tục chạy**. Chỉ có lease timestamp là chưa đủ để bảo đảm A không ghi kết quả sau khi quyền đã chuyển.

Một cách là tăng `fencing_epoch` mỗi khi claim job mới và yêu cầu mọi lệnh commit kết quả kiểm tra **epoch hiện hành**. Ví dụ B có epoch 8, A còn epoch 7; DB/đích xử lý từ chối commit mang epoch 7. Nếu đích là dịch vụ ngoài không hỗ trợ fencing, cần idempotency key hoặc phương án đối soát khác.

**Đây là chống trùng ở tầng nghiệp vụ, không phải tính năng sẵn có của ACK RabbitMQ.**

## 9. Chia công việc dài thành bước nhỏ, có checkpoint

Một báo cáo mất hai giờ có thể gồm: tải dữ liệu → chuẩn hóa → tính toán → xuất file → công bố. Thay vì giữ một delivery unacked hai giờ, ứng dụng có thể tạo **các job con**, mỗi job hoàn thành nhanh và có trạng thái riêng.

```mermaid
flowchart LR
    START["Generate report"] --> STEP1["Step 1: Fetch data"]
    STEP1 -->|"Checkpoint + outbox"| STEP2["Step 2: Transform"]
    STEP2 -->|"Checkpoint + outbox"| STEP3["Step 3: Aggregate"]
    STEP3 -->|"Checkpoint + outbox"| STEP4["Step 4: Publish result"]
    STEP4 --> DONE["Report ready"]
```

Mỗi bước có thể được thực hiện như sau:

1. Consumer nhận `Step-N` theo manual ACK.
2. Kiểm tra `jobId`, `stepId` và phiên bản trạng thái; nếu bước đã hoàn tất, ACK mà không làm lại side effect.
3. Xử lý bước, commit checkpoint và ghi **outbox event yêu cầu bước kế tiếp trong cùng transaction**, khi mô hình dữ liệu cho phép.
4. ACK bước hiện tại sau commit.
5. Outbox publisher gửi bước tiếp theo với publisher confirms/mandatory returns và retry có giới hạn.

**Không ACK bước N chỉ vì đã gọi `basic.publish` gửi bước N+1**, nếu chưa có bằng chứng/chính sách bảo đảm yêu cầu chuyển bước đã được lưu bền vững. Nếu ACK xong rồi publish thất bại, chuỗi xử lý có thể bị đứt. Transactional outbox hoặc workflow engine giúp lấp khoảng trống này.

Các bước nhỏ giúp đặt **ACK timeout vừa phải**, cô lập lỗi, retry có phạm vi và lưu checkpoint. Đổi lại, cần state machine, versioning và thiết kế idempotency giữa các bước.

## 10. Tác vụ kéo dài, prefetch và resource pressure

**Prefetch** giới hạn số delivery được giao nhưng chưa ACK theo cách RabbitMQ áp dụng cho AMQP 0-9-1 (thường theo consumer khi gọi `basic.qos` với `global=false`). Nếu worker xử lý một job 45 phút nhưng `prefetch=100`, broker có thể giao nhiều message và giữ chúng unacked dù callback không thực sự xử lý song song.

Ví dụ:

```java
channel.basicQos(1, false); // Một delivery unacked trên mỗi consumer.
channel.basicConsume("longjobs.render.v2", false, callback, cancelCallback);
```

| Prefetch | Hành vi với job dài | Nguy cơ |
| --- | --- | --- |
| `1` | Worker giữ tối đa một delivery đang chờ ACK | Throughput thấp nếu công việc I/O dài |
| `5` | Có thể giữ năm message unacked dù xử lý tuần tự | Một số job phải đợi trong client, có thể chạm ACK timeout |
| `50` | Dồn nhiều message vào phía consumer | Memory, thời gian chờ và khối lượng redelivery khi failover tăng |
| `0` | Không giới hạn prefetch ở tầng `basic.qos` theo protocol | Đặc biệt rủi ro với job dài, dù loại queue có thể có giới hạn riêng |

**Time-to-ACK** của một delivery có thể bao gồm **thời gian chờ trong client**, không chỉ thời gian thực thi hàm nghiệp vụ. Với một thread và prefetch 10, message thứ mười có thể phải đợi nhiều job trước khi bắt đầu xử lý. Vì vậy, tăng `consumer_timeout` mà không giảm prefetch có thể chỉ che giấu vấn đề.

Hãy đo **số delivery unacked, thời gian nhận→bắt đầu, thời gian xử lý, thời gian commit→ACK**, cùng throughput và memory. Một quorum queue có giới hạn khác classic queue; phiên bản mới cũng có thay đổi về prefetch và các semantics liên quan. Không chọn prefetch chỉ vì một benchmark không đại diện.

## 11. Graceful shutdown khi còn delivery đang xử lý

Khi deploy hoặc scale xuống, container nhận yêu cầu dừng. Nếu tiến trình bị kill ngay, những delivery chưa ACK có thể được giao lại; đó là tình huống consumer phải hỗ trợ. Nhưng một shutdown có kiểm soát có thể giảm công việc lặp:

1. **Ngừng nhận delivery mới:** cancel/stop listener theo API của framework; với Spring, dùng lifecycle/container stop phù hợp, không chỉ đổi readiness HTTP.
2. **Dừng claim thêm job mới** trong job store hoặc thread pool.
3. **Cho các tác vụ in-flight hoàn tất** trong ngân sách shutdown hợp lý.
4. **Commit checkpoint/kết quả** và ACK những delivery đã hoàn tất trên đúng channel còn mở.
5. Với job không kịp, lưu trạng thái bền vững, dừng side effect nếu an toàn rồi để broker redeliver hoặc thực hiện NACK theo chính sách.
6. **Đóng channel/connection** sau khi xử lý giới hạn thời gian dừng; không cố ACK tag từ channel đã đóng.

Nếu task kéo dài hai giờ nhưng Kubernetes termination grace period chỉ một phút, **không thể trông chờ graceful shutdown đủ để hoàn tất job**. Điều đó là tín hiệu nên thiết kế checkpoint/lease và durable handoff.

### Cancel consumer không phải dừng thread ngay lập tức

Ở RabbitMQ 4.3+, một consumer bị broker cancel vì ACK timeout có thể tiếp tục chạy tác vụ trong JVM nếu framework/app không hủy nó. Đừng tưởng `basic.cancel` nghĩa là mọi DB transaction trong worker đã rollback. Cần cơ chế **cancellation token/cooperative interruption**, fencing/idempotency và timeout downstream để tránh tiến trình cũ tiếp tục commit sau khi quyền xử lý đã chuyển.

## 12. Phân loại lỗi: timeout không phải poison message

| Tình huống | Cách hiểu | Hành động |
| --- | --- | --- |
| Job hợp lệ mất 50 phút, ACK timeout 30 phút | Cấu hình không phù hợp với thời gian xử lý | Điều chỉnh theo queue/version hoặc tách job thành bước |
| Callback treo do API không trả lời | Lỗi downstream hoặc thiếu client timeout | Thêm timeout/retry có giới hạn, circuit breaker, stop/cancel |
| DB commit xong nhưng ACK thất bại vì consumer đã bị cancel | Kết quả nghiệp vụ có thể đã xong, delivery có thể được giao lại | Idempotency và kiểm tra trạng thái trước khi làm lại |
| JSON sai schema, không thể xử lý | Poison message, retry cùng payload có thể vô ích | Reject không requeue, DLQ/quarantine nếu đã cấu hình |
| Quorum queue thiếu đa số thành viên | Queue chưa đủ điều kiện phục vụ | Khắc phục cluster/quorum; tăng consumer không giải quyết |
| Publisher confirm thiếu | Không chắc broker đã nhận publish | Outbox/retry với event ID ổn định; không nhầm với ACK timeout |
| Consumer giữ 100 unacked nhưng chỉ xử lý một việc | Prefetch/worker scheduling không phù hợp | Giảm prefetch/concurrency, tách queue/worker |
| Tác vụ lâu nhưng tiến độ hợp lệ, có checkpoint | Nên chọn job store hoặc workflow nhiều bước | ACK sau handoff/step commit; phục hồi bằng lease/checkpoint |

Một lỗi timeout **không tự động đưa message vào DLQ** trong mọi cấu hình. Việc timeout dẫn đến cancel/channel close có thể khiến delivery được **requeue**. DLX, delivery limit, TTL và delayed retry có semantics riêng theo queue type/phiên bản; cần thiết kế rõ khi nào retry, khi nào dead-letter và khi nào cảnh báo vận hành.

Trong RabbitMQ 4.3 quorum queue, cơ chế phân loại **return vs failed delivery** thay đổi so với các phiên bản trước; không suy mọi lần return/requeue đều làm tăng cùng một poison-message delivery count. Đọc thông tin của đúng release trước khi dùng số lần giao lại làm tiêu chí xoá message.

## 13. Vận hành: nhận biết ACK quá hạn và tác vụ treo

Các lệnh dưới đây giúp kiểm tra broker và queue mà không cần đọc body:

```bash
# Phiên bản, tình trạng node và thông số tổng quát.
rabbitmq-diagnostics status

# Thông tin queue theo vhost; kiểm tra type và arguments.
rabbitmqctl list_queues -p / name type arguments messages_ready messages_unacknowledged consumers

# Số consumer, danh tính và prefetch theo CLI của phiên bản đang chạy.
rabbitmqctl list_consumers -p /

# Trạng thái connection và channel khi consumer bị cancel/đóng.
rabbitmqctl list_connections name state channels
rabbitmqctl cluster_status
```

Kiểm tra luôn log RabbitMQ và log ứng dụng **theo cùng mốc thời gian**. Với RabbitMQ 4.2 trở về trước, tìm thông báo `PRECONDITION_FAILED` liên quan consumer acknowledgement timeout và channel shutdown. Với RabbitMQ 4.3+, tìm consumer cancellation và các log timeout của quorum queue; nếu client không hỗ trợ `consumer_cancel_notify`, vẫn có thể gặp channel closure fallback.

### Metrics nên theo dõi

| Metric/tín hiệu | Gợi ý nguyên nhân |
| --- | --- |
| `messages_unacknowledged` tăng lâu | Worker nhận nhiều hơn khả năng xử lý; job treo; ACK không được gửi |
| `messages_ready` tăng | Đầu vào vượt throughput, consumer thiếu hoặc queue không thể giao |
| Consumer cancel rate/channel close rate | Timeout, lỗi kết nối, lỗi giao thức hoặc shutdown |
| Delivery-to-ACK latency p50/p95/p99 và maximum | Chọn timeout thực tế, phát hiện phần đuôi thời gian xử lý |
| Job progress age, last checkpoint time | Phân biệt job còn tiến triển với job thực sự bị treo |
| Redelivery rate, retry count, DLQ growth | Phát hiện job trùng, poison message hoặc retry loop |
| Quorum availability/leader changes | Phân biệt lỗi broker với thời gian chạy job nghiệp vụ |
| Pending job leases và số epoch bị từ chối | Phát hiện worker cũ cố commit sau failover |

### Runbook khi consumer bị thu hồi vì ACK timeout

1. **Xác minh phiên bản RabbitMQ và queue type** (classic/quorum). Không dựa vào một hướng dẫn 4.1 cho broker 4.3+.
2. **Xác định triệu chứng thật:** broker gửi `basic.cancel`, đóng channel `PRECONDITION_FAILED` hay connection mất? Ghi consumer tag, channel ID, queue/vhost, delivery tag khi có.
3. **Xem cấu hình timeout hiệu lực:** `consumer_timeout` node, policy, `x-consumer-timeout` của queue và consumer (nếu release hỗ trợ). Đơn vị là mili-giây.
4. **Đo tuổi delivery:** thời điểm nhận, bắt đầu xử lý, checkpoint cuối, thời điểm cố ACK, p99 và độ dài backlog.
5. **Kiểm tra logic công việc:** liệu consumer thực sự đang chạy job hợp lệ, bị kẹt DB/HTTP hay giữ nhiều message do prefetch?
6. **Không ACK lại trên channel/tag cũ:** khi channel đã đóng hoặc consumer đã bị cancel, cần xử lý trạng thái và subscription/recovery đúng API.
7. **Đối soát side effect:** DB/file đã được ghi chưa? Nếu job redeliver, idempotency/fencing phải ngăn commit lần thứ hai.
8. **Sửa nguyên nhân:** giới hạn downstream timeout, giảm prefetch, điều chỉnh ACK deadline khi hợp lý hoặc chuyển sang durable handoff/checkpoint.
9. **Kiểm thử lại:** worker dừng trước commit, sau commit nhưng trước ACK, broker cancel ở 4.3+, node failover và nhiều worker cùng tranh job.
10. **Giám sát sau deploy:** ack latency, redelivery, lease expiry, DLQ và số job quá SLA, không chỉ queue depth.

**Không khắc phục bằng cách tắt timeout toàn cục một cách tùy tiện.** Điều đó có thể che giấu các consumer treo, làm tăng backlog unacked và trì hoãn phục hồi.

## 14. Các tình huống thực hành

### Tình huống A — Báo cáo 45 phút và RabbitMQ 4.2

Consumer giữ M1 unacked 45 phút, broker đặt timeout 30 phút. Khi quá hạn, RabbitMQ 4.2 có thể đóng channel với `PRECONDITION_FAILED`; delivery chưa ACK trên channel bị requeue. Tác vụ A vẫn có thể ghi file sau đó, trong khi B nhận lại M1. Bạn cần **checkpoint/idempotency**, điều chỉnh thời hạn nếu tiếp tục giữ unacked hoặc thiết kế job store thay thế.

### Tình huống B — Cùng job trên RabbitMQ 4.3 quorum queue

Broker và client hỗ trợ `consumer_cancel_notify`. Khi timeout, broker có thể **basic.cancel consumer quá hạn**, channel khác hoặc consumer khác trên channel vẫn còn hoạt động. Message trả về queue cho redelivery. Bạn có thể tiếp tục dùng delivery tag cũ để ACK trên một subscription đã cancel không? Cần xử lý code cũ còn chạy như thế nào?

### Tình huống C — RabbitMQ 4.3 classic queue

Queue classic có `consumer_timeout=1800000` ở cấu hình node, nhưng sau 40 phút vẫn không thấy timeout consumer theo cơ chế trên. Vì sao? Hãy chỉ ra thay đổi phạm vi hỗ trợ từ 4.3 và đề xuất cơ chế application-level health/deadline phù hợp thay vì dựa vào timer của broker.

### Tình huống D — Prefetch 20, mỗi job 10 phút

Một consumer nhận 20 delivery rồi xử lý tuần tự. Job thứ 10 có thể phải đợi rất lâu trước khi được bắt đầu. Dù mỗi job chỉ mất 10 phút, nhiều message có thể quá hạn ACK. Giải pháp là giảm prefetch, giới hạn concurrency phù hợp hoặc tách workflow; chỉ tăng broker timeout có thể vẫn giữ khối lượng unacked không cần thiết.

### Tình huống E — `@Async` trả về ngay

Spring listener chạy `ackMode=AUTO` nhưng chỉ gọi `executor.submit(...)` rồi return. Container có thể ACK trước khi job được ghi vào storage. Nếu JVM crash, công việc có thể mất. Hãy chuyển sang đợi kết quả đồng bộ/async completion được framework hỗ trợ, hoặc ghi job bền vững trước ACK.

### Tình huống F — Hai worker sau lease expiry

Worker A đang render, lease job hết hạn vì A mất kết nối đến DB. Worker B claim job với `fencing_epoch=9`; A quay lại với epoch 8 và muốn commit. Thiết kế DB/object-storage writer phải từ chối epoch 8 hoặc dùng idempotency/đối soát phù hợp, thay vì tin rằng RabbitMQ chỉ có một consumer active sẽ chặn A.

### Tình huống G — Shard job thành nhiều bước

Một import 120 phút được chia thành 12 bước, mỗi bước 10 phút. Bạn sẽ lưu checkpoint, outbox cho bước kế tiếp và ACK theo thứ tự nào để không mất bước tiếp theo khi DB commit thành công nhưng publisher mất kết nối?

### Tình huống H — Graceful shutdown trong Kubernetes

Pod có termination grace period 45 giây, trong khi job còn 30 phút. Bạn cần làm gì trước khi pod chết? Nếu chỉ tăng ACK timeout lên 3 giờ, cơ chế nào vẫn thiếu để tiếp tục job an toàn sau deploy?

## 15. Câu hỏi tự kiểm tra

1. Delivery acknowledgement timeout bảo vệ tài nguyên nào và được áp dụng từ thời điểm nào trong vòng đời một message?
2. `consumer_timeout=1800000` tương ứng bao nhiêu phút? Nó có phải timeout mạng/heartbeat hay publisher confirm không?
3. Tại sao RabbitMQ 4.2 có thể đóng cả channel khi một consumer quá hạn ACK, còn RabbitMQ 4.3 có thể chỉ cancel consumer đó?
4. Từ RabbitMQ 4.3, timeout ACK còn được áp dụng cho classic queue theo cơ chế này không? Queue type nào được hỗ trợ?
5. Bốn mức cấu hình timeout ở RabbitMQ 4.3 có thứ tự ưu tiên ra sao?
6. Nếu consumer gửi heartbeat AMQP đều đặn nhưng không ACK message, thời hạn ACK có được làm mới không?
7. Vì sao không thể “gia hạn ACK” bằng cách gọi `basicAck` lặp lại cho cùng delivery tag?
8. Tại sao một worker có thể tiếp tục commit DB ngay cả sau khi broker đã cancel consumer của nó?
9. Prefetch 20 có làm tăng thời gian chờ ACK cho message cuối nếu worker xử lý tuần tự không?
10. Điều gì nguy hiểm khi Spring listener `AUTO` chỉ enqueue công việc vào thread pool RAM rồi return?
11. Khi nào ACK ngay sau khi nhận message được coi là an toàn? Kho bền vững nào đã nhận trách nhiệm công việc?
12. Lease của job store khác RabbitMQ ACK timeout như thế nào? Vì sao cần fencing epoch?
13. Vì sao split job thành các bước vẫn cần transactional outbox ở ranh giới chuyển bước?
14. Nếu worker commit xong mà ACK tới broker bị mất, làm sao tránh side effect trùng khi redelivery?
15. Producer confirm, consumer ACK, quorum replication, DLX và retry xử lý các giai đoạn nào khác nhau?

## 16. Tài liệu tham khảo chính thức

- [RabbitMQ — Consumers / Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers): phạm vi queue type, thời hạn mặc định và cấu hình theo node/queue.
- [RabbitMQ 4.1 — Consumers](https://www.rabbitmq.com/docs/4.1/consumers): hành vi truyền thống đóng channel vì ACK quá hạn và kiểm tra định kỳ.
- [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): thay đổi timeout đối với quorum queue, consumer cancel notifications và cấu hình per-consumer.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, manual ACK, prefetch, redelivery và sự độc lập giữa consumer ACK với publisher confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, failover, timeout và cơ chế xử lý các lần delivery theo phiên bản.

## 17. Ghi nhớ

**Delivery acknowledgement timeout giới hạn thời gian consumer giữ một message chưa ACK; nó không phải thời hạn xử lý nghiệp vụ hay cơ chế hủy thread tự động.** RabbitMQ 4.2 trở về trước có thể đóng channel với `PRECONDITION_FAILED` khi consumer quá hạn; **từ RabbitMQ 4.3, timeout này được hỗ trợ cho quorum queue** và AMQP 0-9-1 thường nhận `basic.cancel` riêng consumer nếu client hỗ trợ consumer cancel notifications, nếu không broker có thể đóng channel.

Với tác vụ có thời gian hữu hạn, manual ACK sau commit, prefetch nhỏ, timeout có cơ sở đo đạc và consumer idempotent có thể phù hợp. **Với tác vụ chạy hàng giờ, nên cân nhắc durable handoff, chia nhỏ bước, checkpoint, lease/fencing và workflow orchestration** thay vì giữ một delivery unacked vô hạn. Publisher confirm bảo vệ phía gửi, consumer ACK bảo vệ phía nhận, còn **idempotency và lưu trạng thái bền vững** là nền tảng để xử lý an toàn khi job bị giao lại sau timeout hoặc failover.
