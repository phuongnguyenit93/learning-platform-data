# Dừng consumer an toàn khi còn công việc đang xử lý trong RabbitMQ

## 1. Vì sao dừng consumer là một phần của độ tin cậy?

Một Billing Worker nhận message `ChargeInvoice` từ queue `billing.charge`. Sau khi nhận message, worker gọi hệ thống thanh toán, ghi database, rồi gửi consumer acknowledgement (ACK) về RabbitMQ. Đúng lúc giao dịch đang chạy, hệ thống orchestration gửi `SIGTERM` để triển khai phiên bản mới.

Nếu process tắt ngay, message có thể được broker giao lại sau khi connection đóng. Nếu giao dịch đã thành công nhưng ACK chưa được broker nhận, phiên bản mới có thể **thực hiện lại cùng một thanh toán**. Nếu ứng dụng ACK **trước** khi lưu dữ liệu rồi chết, broker có thể coi message đã xử lý dù nghiệp vụ chưa hoàn tất.

Vì thế, **dừng consumer an toàn** không đơn giản là gọi `channel.close()` hoặc dừng process. Cần điều phối ba việc:

1. **Ngừng nhận công việc mới** từ queue.
2. **Hoàn tất hoặc xử lý dứt điểm công việc đang thực hiện** với ACK/NACK đúng.
3. **Đóng channel/connection** trong khoảng thời gian dừng cho phép, và có kế hoạch đối phó redelivery nếu timeout.

Bài thuộc chương **Nhận thông điệp** trong module RabbitMQ, tiếp nối kiến thức về exchange, queue, binding, routing và Java/Spring AMQP. Những quyết định trong shutdown còn liên quan đến publisher confirm khi cần republish, retry/DLX, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `basic.cancel`, `basic.cancel-ok`, **consumer tag**, **delivery tag** và các delivery đang `unacknowledged`.
- Phân biệt **graceful drain**, **bounded shutdown** và **forced stop**.
- Viết một Java Client consumer nhận message bằng manual ACK, hủy đăng ký và hoàn tất message đã nhận trước khi đóng channel.
- Điều khiển listener container Spring AMQP bằng `RabbitListenerEndpointRegistry`; hiểu `shutdownTimeout`, `forceStop`, `forceCloseChannel` và prefetch.
- Xử lý `SIGTERM`/Kubernetes rolling update mà không biến shutdown thành vòng requeue liên tục.
- Áp dụng **idempotency**, timeout và quan sát để giảm rủi ro duplicate/loss.
- Kiểm chứng được hành vi thật bằng RabbitMQ Management UI, CLI và lab có kiểm soát.

> **Phạm vi bảo đảm:** Không một lời gọi `basicCancel` nào tự tạo “exactly-once business processing”. Với delivery at-least-once, ứng dụng phải chấp nhận khả năng **message được giao lại**, rồi bảo vệ nghiệp vụ bằng idempotency, transaction và chính sách retry rõ ràng.

## 2. Những tài nguyên liên quan trong lúc dừng

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X["Exchange"]
    X -->|"binding / routing"| Q["Queue billing.charge"]
    Q -->|"basic.deliver"| C["Consumer subscription<br/>consumerTag=T"]
    C -->|"handler gọi DB / API"| H["Đang xử lý"]
    H -->|"basic.ack(deliveryTag)"| Q
    H -.->|"basic.nack / reject"| Q
    S["SIGTERM / stop requested"] -->|"basic.cancel(T)"| C
~~~

Một queue có thể còn tồn tại nhiều ngày trong khi **consumer subscription** chỉ sống trong một phiên connection. Hãy phân biệt:

| Khái niệm | Ví dụ | Khi shutdown |
| --- | --- | --- |
| **Queue name** | `billing.charge` | Queue durable thường **không bị xóa** khi consumer dừng |
| **Consumer tag** | `amq.ctag-...` | Dùng để hủy đúng một subscription qua `basic.cancel` |
| **Delivery tag** | `42` | Số thứ tự trên **channel nhận** để ACK/NACK một delivery |
| **Channel** | Một AMQP channel trong connection | Có thể còn sống sau khi consumer đã cancel |
| **Connection** | TCP/AMQP connection | Đóng connection cũng đóng các channel/consumer thuộc nó |
| **Ready messages** | Chưa được giao cho consumer | Còn trong queue và có thể chờ instance khác |
| **Unacknowledged messages** | Đã giao nhưng chưa nhận ACK | Không tự ACK/NACK khi gọi `basic.cancel` |

Một consumer tag **không phải** delivery tag. Đừng truyền consumer tag vào `basicAck`; đừng truyền delivery tag vào `basicCancel`. Một queue có thể được đọc bởi nhiều consumer, mỗi consumer có tag riêng.

### 2.1. Một queue nhiều worker khác nhiều queue

Nếu có ba instance cùng consume `billing.charge`, chúng thường **chia nhau** các delivery. Dừng một instance không có nghĩa mọi message ngừng xử lý: hai instance còn lại tiếp tục nhận. Ngược lại, nếu ba service có ba queue được bind vào cùng exchange, mỗi queue có backlog và consumer lifecycle độc lập.

Mục tiêu shutdown của một instance là **ngừng đăng ký của chính nó**, không xóa queue hoặc thay exchange/binding chung.

## 3. `basic.cancel` ngừng subscription, không giải quyết in-flight

Theo RabbitMQ, client gửi:

~~~text
basic.cancel(consumerTag)
    -> broker hủy subscription
    -> basic.cancel-ok(consumerTag)
~~~

Khi hủy có hiệu lực, broker ngừng gửi những delivery **mới** cho subscription đó. Tuy nhiên message đã được broker gửi trước khi xử lý cancel có thể vẫn đang trong socket, callback dispatch hoặc handler nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant A as Consumer application
    participant B as RabbitMQ
    participant Q as Queue
    A->>B: basic.consume(queue, autoAck=false)
    B-->>A: basic.consume-ok(consumerTag=T)
    Q-->>A: basic.deliver(deliveryTag=81)
    A->>A: Bắt đầu xử lý delivery 81
    A->>B: basic.cancel(T)
    B-->>A: basic.cancel-ok(T)
    Note over A: Delivery 81 vẫn in-flight<br/>cancel không tự ACK/NACK
    A->>A: Hoàn tất nghiệp vụ
    A->>B: basic.ack(deliveryTag=81)
    A->>B: channel.close, connection.close
~~~

**Quy tắc rất quan trọng:** `basic.cancel` **không loại bỏ và cũng không requeue** các delivery đang unacknowledged. Những delivery ấy tiếp tục thuộc channel cho tới khi được ACK/NACK hoặc channel/connection kết thúc theo cơ chế broker.

### 3.1. Những tác động không nên gán cho cancel

| Hành động | `basic.cancel` có làm không? |
| --- | --- |
| Ngừng subscription với consumer tag được chỉ định | **Có** |
| Ngừng những consumer khác cùng queue | Không |
| Dừng publisher đang phát message | Không |
| Tự ACK các delivery đã nhận | Không |
| Tự NACK/requeue tất cả unacked | Không |
| Xóa backlog đang Ready | Không |
| Đóng channel hoặc connection ngay | Không |
| Xóa queue durable thông thường | Không |
| Di chuyển message sang DLQ | Không |
| Hoàn tất handler hoặc giao dịch DB | Không |

**Ngoại lệ vòng đời:** Nếu queue được cấu hình `autoDelete=true` và consumer vừa hủy là consumer cuối cùng sau khi queue đã từng có consumer, RabbitMQ có thể **xóa queue** theo quy tắc auto-delete. Với queue công việc quan trọng, thường cần durable, non-exclusive, non-auto-delete.

### 3.2. Race window khi cancel

Một số delivery đã được gửi trước thời điểm broker thực hiện `basic.cancel` có thể được callback tiếp nhận **trong lúc** ứng dụng đang chờ `basic.cancel-ok`. Nếu ứng dụng tự cài đặt executor bất đồng bộ, không được chỉ kiểm tra một biến `inFlight=0` rồi lập tức đóng connection khi vẫn còn callback có thể được dispatch vào executor.

Cần tính đến cả **delivery đang đợi trong client dispatch queue**, công việc đã nhận nhưng chưa chạy và công việc thực sự đang chạy. Framework listener container thường giải quyết phần điều phối này tốt hơn mã tự viết.

## 4. Tại sao đóng channel sớm gây redelivery?

Khi channel/connection chứa delivery chưa ACK bị đóng hoặc mất, RabbitMQ thường đưa các delivery còn unacknowledged trở lại trạng thái có thể phân phối. Một consumer khác hoặc lần khởi động tiếp theo có thể nhận lại chúng.

~~~mermaid
flowchart TD
    R["Message được giao, chưa ACK"] --> P{"Service dừng thế nào?"}
    P -->|"Đợi xử lý thành công"| A["Commit nghiệp vụ rồi ACK"]
    A --> DONE["Đóng channel sau khi drain"]
    P -->|"Đóng channel trước ACK"| X["Broker có thể requeue"]
    X --> RE["Consumer khác nhận redelivery"]
    RE --> ID["Cần idempotency chống tác động lặp"]
    P -->|"Lỗi nghiệp vụ không thể sửa"| N["NACK requeue=false<br/>DLX nếu có cấu hình"]
~~~

### 4.1. Hai cửa sổ rủi ro thường gặp

**Cửa sổ A — ACK trước business commit**

~~~text
Consumer ACK -> broker xóa delivery
             -> DB commit thất bại / process chết
             => Có thể mất công việc ở tầng nghiệp vụ
~~~

**Cửa sổ B — Commit trước ACK**

~~~text
DB commit thành công -> process chết trước broker nhận ACK
                     -> broker redeliver
                     => Có thể xử lý nghiệp vụ lặp
~~~

Cửa sổ B thường phù hợp hơn với mô hình **at-least-once + idempotency**: giữ dữ liệu an toàn và ngăn tác động lặp ở business layer. Nếu cần phối hợp DB với publish event khác, cân nhắc **transactional outbox**. RabbitMQ ACK không phải transaction nguyên tử xuyên broker và một cơ sở dữ liệu độc lập.

### 4.2. ACK phải dùng đúng channel và delivery tag

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false); // false = ACK đúng một delivery
~~~

Delivery tag chỉ có ý nghĩa trên **channel giao message đó**. Đừng lưu delivery tag trong DB để ACK sau reconnect trên channel mới. Không bật `multiple=true` bừa bãi khi xử lý song song nhiều delivery, vì có thể ACK nhầm hoặc double-ACK.

## 5. Hai chiến lược dừng: drain hoặc trả việc lại queue

Không có một lựa chọn đúng cho mọi workload.

| Chiến lược | Cách thực hiện | Ưu điểm | Rủi ro / đánh đổi |
| --- | --- | --- | --- |
| **Drain in-flight** | Cancel, chờ handler hoàn tất, ACK/NACK rồi close | Giảm redelivery khi rollout; ít công việc lặp | Có thể vượt shutdown deadline nếu handler quá lâu |
| **Bounded drain + fallback** | Chờ tới deadline; nếu chưa xong thì đóng channel và chấp nhận requeue | Có giới hạn thời gian; phù hợp orchestration | Có thể redelivery và duplicate side effect |
| **Force stop** | Ngừng sau record hiện tại, requeue prefetched theo khả năng framework | Nhường công việc nhanh cho instance khác | Tăng redelivery, có thể phá thứ tự/độ trễ |
| **ACK trước rồi dừng** | ACK dù nghiệp vụ chưa xong | Có vẻ tắt nhanh | **Không an toàn** cho công việc quan trọng |

**Khuyến nghị tổng quát:** Với task ngắn, drain có thời hạn là mặc định hợp lý. Với job kéo dài hàng giờ, không nên buộc process sống đến hết job nếu hạ tầng chỉ cho vài chục giây; thiết kế **checkpoint, lease, idempotency và khả năng tiếp tục công việc**.

### 5.1. Deadline là ngân sách, không phải cam kết hoàn tất

Ví dụ workload: p99 của một handler là 8 giây, prefetch 5 và hai consumer. Nếu mỗi consumer xử lý callback tuần tự, phần đã prefetched có thể mất lâu hơn 8 giây để drain; nếu handler gọi API ngoài chậm đột biến thì thời gian còn tăng.

Hãy đo **thời gian từ stop request đến hết in-flight** trong điều kiện thực, rồi chọn shutdown timeout và orchestration grace period có khoảng dự phòng. Đừng sử dụng `Thread.sleep` vài giây trong production và xem đó là graceful shutdown.

## 6. Preconditions: ACK mode, prefetch và handler timeout

### 6.1. AMQP autoAck và Spring AUTO không giống nhau

| Cấu hình | Thời điểm broker xem message đã được xác nhận |
| --- | --- |
| Java Client `basicConsume(queue, true, ...)` | **Auto-ack AMQP**: không chờ nghiệp vụ xử lý |
| Java Client `basicConsume(queue, false, ...)` | Phải gọi `basicAck`/`basicNack`/`basicReject` |
| Spring `AcknowledgeMode.AUTO` | Container ACK sau khi listener thành công theo policy |
| Spring `AcknowledgeMode.MANUAL` | Listener phải ACK/NACK trên channel |
| Spring `AcknowledgeMode.NONE` | Không gửi manual ACK, tương ứng AMQP auto-ack |

Để có khả năng redelivery an toàn khi service chết giữa chừng, **không dùng AMQP autoAck=true cho tác vụ có side effect quan trọng**. Với Spring, `AUTO` có nghĩa khác; framework vẫn quản lý acknowledgement sau handler.

### 6.2. Prefetch giới hạn delivery chưa ACK

~~~java
channel.basicQos(5); // RabbitMQ thường áp dụng giới hạn theo consumer
channel.basicConsume(queueName, false, deliver, cancel);
~~~

Với 3 instance × 2 consumer/instance × prefetch 5, hệ thống có thể có tới khoảng **30 delivery chưa ACK** trước khi các consumer giảm nhận thêm. Đây là giới hạn theo **số message**, không phải byte; message lớn có thể gây áp lực bộ nhớ khi shutdown phải drain nhiều.

Với Spring AMQP, prefetch mặc định có thể khá lớn theo phiên bản (tài liệu hiện hành nêu 250 trong nhiều bản), nên **đặt chủ động mức phù hợp** cho task chậm hoặc payload lớn. Batching/AUTO ACK cũng có thể thay đổi thời điểm ACK; không suy luận chỉ từ prefetch.

### 6.3. Handler có timeout và khả năng hủy riêng

Tốt nhất mỗi tác vụ có timeout phù hợp cho:

- Kết nối tới database hoặc payment gateway.
- Gọi API bên ngoài.
- Khóa/transaction nghiệp vụ.
- Stream/file upload hoặc tác vụ CPU.
- Các lần retry nội bộ.

`basic.cancel` **không** ngắt một HTTP call đang treo hoặc tự interrupt Java thread. Nếu timeout handler lớn hơn shutdown grace period, cần lựa chọn rõ giữa kết thúc cưỡng bức và tiếp tục xử lý thông qua checkpoint/worker khác.

## 7. Quy trình graceful shutdown đề xuất

~~~mermaid
flowchart TD
    S["Nhận SIGTERM / stop"] --> R["Readiness=false / ngừng nhận request mới"]
    R --> I["Ngừng nhận delivery mới<br/>basic.cancel hoặc container.stop"]
    I --> W["Chờ handler in-flight hoàn tất<br/>deadline hữu hạn"]
    W --> C{"In-flight đã xong?"}
    C -->|"Có"| K["ACK/NACK đúng theo kết quả<br/>đảm bảo business commit"]
    K --> CLOSE["Đóng channel và connection"]
    C -->|"Chưa, deadline tới"| F["Ghi trạng thái dở dang, ngừng xử lý thêm<br/>đóng channel có kiểm soát"]
    F --> RE["Broker có thể redeliver<br/>consumer khác dùng idempotency"]
    RE --> CLOSE
    CLOSE --> EXIT["Process kết thúc"]
~~~

Các bước nên được thực hiện **một lần và có thể lặp lời gọi an toàn** (idempotent shutdown), vì cùng một ứng dụng có thể nhận yêu cầu stop từ Spring context, signal handler, quản trị viên hoặc watchdog.

### 7.1. Một bảng trách nhiệm

| Thứ tự | Thành phần chịu trách nhiệm | Dấu hiệu thành công |
| --- | --- | --- |
| 1 | Orchestrator / application lifecycle | Không còn cấp việc/request mới vào instance |
| 2 | Consumer manager | Cancel subscription; broker xác nhận / container dừng nhận |
| 3 | Handler/work executor | In-flight đã hoàn thành hoặc chuyển sang trạng thái có thể retry |
| 4 | Business transaction | Commit/rollback rõ ràng; idempotency record đã nhất quán |
| 5 | AMQP channel | Đã ACK/NACK delivery tương ứng hoặc đóng để broker requeue |
| 6 | Connection / resource manager | Không còn channel/connection leak |
| 7 | Monitoring | Ready/Unacked, redelivery, shutdown time và DLQ nằm trong ngưỡng |

**Không nên đảo bước 5 lên trước bước 4** cho công việc cần bảo đảm không mất message nghiệp vụ.

## 8. Java Client: lab an toàn với một message in-flight

Ví dụ dùng Java 11+, RabbitMQ Java Client (`com.rabbitmq:amqp-client`), broker lab `localhost:5672`. Cần cấu hình biến môi trường `RABBITMQ_USER`, `RABBITMQ_PASSWORD`. Chương trình:

1. Khai báo **queue server-named, non-durable, exclusive** để không chạm queue production.
2. Đăng ký consumer với **manual ACK**, prefetch 1.
3. Publish **hai message**: một đang xử lý, một ở trạng thái Ready.
4. Khi handler đầu tiên đang xử lý, gọi `basicCancel`.
5. Đợi handler ACK message đầu tiên rồi đóng channel.
6. Kiểm tra message thứ hai vẫn còn Ready, chưa bị mất do cancel.

### 8.1. Chương trình đầy đủ

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SafeConsumerShutdownLab {

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("graceful-stop-lab");
             Channel consumerChannel = connection.createChannel();
             Channel publisherChannel = connection.createChannel()) {

            // Queue tạm. exclusive=true giúp cleanup khi
            // declaring connection đóng, không dùng cho
            // dữ liệu cần lưu qua restart.
            AMQP.Queue.DeclareOk declared =
                consumerChannel.queueDeclare(
                    "", false, true, false, null);
            String queue = declared.getQueue();

            consumerChannel.basicQos(1);

            CountDownLatch handlerStarted =
                new CountDownLatch(1);
            CountDownLatch handlerFinished =
                new CountDownLatch(1);

            String consumerTag = consumerChannel.basicConsume(
                queue,
                false, // manual acknowledgement
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();

                    try {
                        handlerStarted.countDown();
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);

                        // Mô phỏng xử lý nghiệp vụ mất thời gian.
                        Thread.sleep(2_000L);
                        System.out.println("Processed " + body);

                        // ACK sau khi nghiệp vụ thành công.
                        consumerChannel.basicAck(deliveryTag, false);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        System.err.println("Handler interrupted");
                        // Không ACK khi xử lý chưa thành công.
                        // Channel close sẽ cho broker cơ hội requeue.
                    } catch (Exception e) {
                        System.err.println("Handler failed: " + e);
                        // Lab giữ unacked để khi channel đóng,
                        // RabbitMQ có thể redeliver.
                    } finally {
                        handlerFinished.countDown();
                    }
                },
                tag -> System.err.println(
                    "Broker cancelled unexpectedly: " + tag)
            );

            publisherChannel.confirmSelect();
            publisherChannel.basicPublish(
                "", queue, null,
                "task-1".getBytes(StandardCharsets.UTF_8));
            publisherChannel.basicPublish(
                "", queue, null,
                "task-2".getBytes(StandardCharsets.UTF_8));
            publisherChannel.waitForConfirmsOrDie(5_000);

            if (!handlerStarted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer did not start task-1");
            }

            // task-1 đang chạy; task-2 đang Ready vì prefetch=1.
            consumerChannel.basicCancel(consumerTag);
            System.out.println("Cancelled " + consumerTag);

            if (!handlerFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Handler did not finish before deadline");
            }

            // Với 1 task đã ACK, task-2 còn lại chưa được giao.
            AMQP.Queue.DeclareOk state =
                consumerChannel.queueDeclarePassive(queue);
            System.out.println(
                "Ready messages = " + state.getMessageCount());
        }
        // Connection đóng -> queue exclusive của lab bị xóa.
    }
}
~~~

### 8.2. Kết quả dự kiến

~~~text
Cancelled amq.ctag-...
Processed task-1
Ready messages = 1
~~~

Thứ tự hai dòng đầu có thể thay đổi theo scheduling, nhưng với các giả định của lab, ý nghĩa vẫn là:

- `basicCancel` kết thúc **subscription**, không làm mất `task-1` đang xử lý.
- Handler hoàn tất rồi ACK `task-1`; không cần requeue message đó.
- `task-2` vẫn Ready vì chưa được giao trước cancel với prefetch 1.
- Queue tạm tồn tại trong connection cho tới khi connection đóng; khi đóng, queue exclusive được xóa theo thiết kế lab.

**Đây là demo cố ý chỉ có một handler với hai message**, không phải implementation hoàn chỉnh cho một worker dùng nhiều handler thread. Không dùng queue exclusive tạm nếu muốn kiểm tra persistence/redelivery qua việc đóng connection: hãy dùng queue durable có tên lab riêng ở bài thử tương ứng.

### 8.3. Vì sao publisher dùng channel riêng?

Java Client khuyến nghị **không chia sẻ cùng một channel cho nhiều thread publish đồng thời**. Mã trên tạo `publisherChannel` và `consumerChannel` riêng để làm rõ ownership. Callback ACK bằng **consumerChannel đã nhận delivery**, không ACK bằng publisherChannel.

Trong production, cần sử dụng connection/channel tương đối lâu dài, thực hiện shutdown theo owner của resource và không đóng connection chung khi publisher hoặc consumer khác vẫn cần nó.

## 9. Java Client: khi worker xử lý bất đồng bộ trên executor

Với nhiều task song song, callback thường giao việc cho thread pool:

~~~text
RabbitMQ delivery callback
  -> nhận deliveryTag và payload
  -> đăng ký vào in-flight tracking
  -> enqueue bounded executor
  -> worker xử lý / commit
  -> ACK/NACK đúng channel
~~~

**Thách thức không chỉ là đếm thread đang chạy.** Một delivery có thể:

- Đã được broker gửi nhưng callback chưa dispatch.
- Callback đã gọi nhưng task chưa được executor chạy.
- Task đang xử lý.
- Business commit đã thành công nhưng chưa ACK.
- Đã ACK trên socket nhưng application chưa biết broker có nhận hay không vì lỗi connection.

### 9.1. Hợp đồng tối thiểu cho executor

1. Executor có **bounded queue** và rejection policy rõ; không tạo vô hạn backlog trong RAM.
2. In-flight tracking được đăng ký **trước khi** giao task cho executor.
3. Task bị từ chối enqueue phải được giải quyết bằng ACK/NACK đúng, hoặc giữ unacked để broker requeue khi channel đóng; tuyệt đối không đánh dấu “done” giả.
4. Không cho thread pool mới tiếp nhận task sau khi đã bước vào stop phase.
5. ACK từng delivery bằng `basicAck(tag, false)` trên đúng channel; cờ `multiple=true` không an toàn khi nhiều thread ACK song song không có điều phối.
6. Consumer callback và stop coordinator phải có **hàng rào đồng bộ** để biết không còn delivery đã dispatch nhưng chưa đăng ký in-flight.
7. Khi timeout, chấm dứt/rollback công việc an toàn rồi mới đóng channel; nếu không thể dừng business call, phải có cơ chế chống **hai worker cùng tạo side effect**.
8. Chủ sở hữu connection/channel chịu trách nhiệm close, không để mỗi task tự đóng resource dùng chung.

### 9.2. Pseudocode điều phối

~~~text
onDelivery(delivery):
  if stopping:
    # Không khởi động side effect mới khi shutdown.
    # Phải settle delivery hoặc để channel close => redelivery.
    return
  registerInFlight(deliveryTag)
  submitToBoundedExecutor:
    try:
      processIdempotently(eventId, body)
      ACK(deliveryTag) trên channel nhận
    catch PermanentError:
      NACK(deliveryTag, requeue=false) // DLX nếu cấu hình
    catch TransientError:
      NACK hoặc để broker redeliver theo chính sách có backoff
    finally:
      unregisterInFlight(deliveryTag)

onShutdown:
  markNotReady()
  stopping = true
  basicCancel(consumerTag)
  waitForCallbackDispatchQuiescence()
  waitForAllRegisteredTasksWithinDeadline()
  if deadlineExpired:
    stop/reject new side effects; close channel; accept redelivery
  else:
    close channel
  close owning connection
~~~

Pseudocode trên là **mô hình thiết kế**, không thể copy biên dịch trực tiếp. Nếu bạn dùng một shared channel cho nhiều worker threads, phải kiểm tra các ràng buộc concurrency của Java Client; có thể cần serialize ACK operations trong một luồng quản lý channel. **Không dùng ACK multiple=true** cho deliveries được xử lý lệch thứ tự.

### 9.3. Cần chờ cả callback dispatch

Ví dụ bạn gọi `basicCancel` rồi thấy `inFlightCount=0`. Không thể lập tức kết luận tất cả message đã xử lý vì một callback đã được broker gửi trước cancel có thể chưa kịp được client dispatch.

Trong hệ thống có executor riêng, bạn phải có cách biết **điểm mà không còn callback cũ nào có thể đăng ký task mới**; cơ chế cụ thể phụ thuộc dispatcher/client và việc cancel được đồng bộ thế nào. Nếu không thể chứng minh điều này, dùng listener container đã được thiết kế cho lifecycle hoặc đóng channel và để RabbitMQ redeliver bằng idempotency.

## 10. Nếu shutdown timeout thì nên làm gì?

Một deadline hữu hạn có thể hết vì DB treo, API không phản hồi, task CPU dài hoặc một message đặc biệt lớn.

### 10.1. Không ép ACK để tắt nhanh

Sai:

~~~java
// Anti-pattern: ACK khi nghiệp vụ có thể chưa xong.
channel.basicAck(deliveryTag, false);
future.cancel(true);
~~~

Broker có thể đã xóa delivery, trong khi task bị hủy giữa chừng. Điều này tạo **rủi ro mất công việc**.

### 10.2. Không retry ngay bằng vòng nóng

Nếu xử lý bị gián đoạn, requeue ngay vào cùng queue dưới tải cao có thể làm message liên tục quay lại. Đặc biệt với quorum queue, cần xem delivery-limit, delayed retry/backoff và DLX theo phiên bản/config. Với lỗi không thể sửa, nên reject/dead-letter theo chính sách nghiệp vụ.

### 10.3. Cách xử lý khi đến hạn

Tùy hệ thống:

- Thử dừng các tác vụ có khả năng hủy an toàn bằng context cancellation/interrupt.
- Dành một khoảng ngắn cho các transaction đã gần commit được hoàn tất.
- Ghi trạng thái dở dang vào telemetry, không ghi payload nhạy cảm.
- Đóng channel có kiểm soát khi không thể tiếp tục, để broker có thể redeliver những message chưa ACK.
- Để instance mới **kiểm tra idempotency** trước khi gọi API/ghi database lại.
- Nếu job rất dài, dùng checkpoint/progress record để tiếp tục từ trạng thái đã xác nhận, không restart toàn bộ vô điều kiện.

Trong môi trường container, khi orchestration gửi `SIGKILL` sau grace period, ứng dụng không còn cơ hội chạy callback shutdown. Bởi vậy **khả năng phục hồi sau crash** quan trọng ngang với graceful shutdown trong đường đi bình thường.

## 11. Spring AMQP: container mới là chủ sở hữu consumer

Với Spring Boot và `spring-boot-starter-amqp`, consumer được tạo bởi listener container. Ứng dụng thường không gọi `basicConsume` và `basicCancel` trực tiếp cho từng listener.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(
        id = "billingChargeListener",
        queues = "billing.charge",
        containerFactory = "drainingRabbitListenerFactory"
    )
    public void consume(String eventJson) {
        // Validate / parse / xử lý idempotently.
        processBusiness(eventJson);
    }

    private void processBusiness(String json) {
        // Triển khai transaction nghiệp vụ tại đây.
    }
}
~~~

`billingChargeListener` là **Spring listener endpoint ID**, không phải AMQP consumer tag. Một container có thể chạy nhiều consumer registrations tùy `concurrency`.

Nếu listener sử dụng `AcknowledgeMode.AUTO`, Spring sẽ gửi ACK theo kết quả handler/container policy. Nếu handler ném exception, việc requeue hay DLX phụ thuộc exception type và error handler/requeue policy; không được coi mọi exception đều tự vào DLQ.

### 11.1. Khai báo queue đúng lifecycle

`@RabbitListener(queues="billing.charge")` không bảo đảm queue đã có sẵn. Queue/exchange/binding phải do RabbitAdmin hoặc provisioning/IaC chuẩn bị. Với dữ liệu nghiệp vụ cần giữ backlog trong lúc app offline, dùng queue durable, non-exclusive, non-auto-delete và message persistence/confirm phù hợp.

Không nên dừng consumer bằng cách xóa queue hoặc unbind exchange khi mục tiêu chỉ là shutdown một instance.

## 12. Cấu hình Spring: prefetch nhỏ và thời gian dừng rõ ràng

Spring AMQP có hai container chính cho AMQP 0-9-1: **SimpleMessageListenerContainer (SMLC)** và **DirectMessageListenerContainer (DMLC)**. Cả hai có lifecycle và shutdown semantics; các setting cụ thể và thời điểm được hỗ trợ phụ thuộc phiên bản.

Ví dụ dùng `SimpleRabbitListenerContainerFactory` trong Spring AMQP tương thích:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DrainingListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory
    drainingRabbitListenerFactory(ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);

        factory.setContainerCustomizer(container -> {
            container.setShutdownTimeout(30_000L);
            container.setForceStop(false);
            container.setForceCloseChannel(true);
        });

        return factory;
    }
}
~~~

**Điểm cần hiểu:**

- `setPrefetchCount(5)` giúp giảm số delivery chưa ACK/đã buffer cho mỗi consumer.
- `setShutdownTimeout(30_000L)` đặt thời gian chờ khi container dừng (**milliseconds**).
- `setForceStop(false)`: hành vi mặc định trong các phiên bản có property này là cố **xử lý các message đã prefetch** khi dừng.
- `setForceCloseChannel(true)`: khi hết shutdown timeout mà consumer chưa đáp ứng, container có thể đóng channel, khiến unacked messages được requeue.
- Ví dụ có hai consumer trong **một instance**; cần tính cả số instance và SMLC/DMLC semantics của phiên bản ứng dụng.

Tài liệu Spring AMQP nêu `shutdownTimeout` mặc định khoảng **5 giây** ở các phiên bản được hỗ trợ trong dòng tài liệu tham khảo; **không nên dựa vào mặc định** cho handler cần 20–30 giây. Tham số này **không tự tăng timeout của API ngoài hoặc Kubernetes grace period**.

### 12.1. Spring Boot YAML cơ bản

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
~~~

Cấu hình này điều chỉnh **simple container mặc định** trong Spring Boot nếu listener sử dụng factory tương ứng. Khi listener chỉ rõ `containerFactory="drainingRabbitListenerFactory"`, các setting trong bean tùy chỉnh mới là nguồn cấu hình cần kiểm tra; đừng nghĩ YAML và custom factory luôn được merge tự động.

### 12.2. `forceStop=false` và `forceStop=true`

| Thuộc tính | Hành vi stop điển hình | Khi phù hợp |
| --- | --- | --- |
| `forceStop=false` | Container cancel consumer rồi xử lý hết các delivery đã prefetch nếu trong thời hạn | Task ngắn, cần giảm redelivery trong rollout |
| `forceStop=true` | Dừng sau message hiện tại được xử lý; phần prefetched còn lại được requeue | Muốn chuyển việc nhanh, đặc biệt exclusive / Single Active Consumer |
| `forceCloseChannel=true` | Nếu shutdown quá thời hạn, đóng channel còn treo, requeue unacked | Bảo vệ shutdown deadline |
| `shutdownTimeout` | Giới hạn thời gian chờ in-flight lúc stop | Chọn theo p99 xử lý, prefetch và grace period |

Đây là mô tả **theo tài liệu Spring AMQP**, không phải cam kết mọi message đều xử lý xong khi stop. `forceStop` cần phiên bản Spring AMQP hỗ trợ (xuất hiện trong các dòng 2.4.14/3.0.6 trở lên cho container); kiểm tra API của phiên bản dự án trước khi copy.

### 12.3. ACK theo batch ảnh hưởng drain

Với SMLC, `batchSize`/transaction settings có thể làm container đợi đủ điều kiện rồi mới ACK; với DMLC có `messagesPerAck` và `ackTimeout`. Khi cần shutdown nhanh/định danh chính xác message đã hoàn tất, cần hiểu **chế độ ACK thực tế** chứ không nhìn mỗi method `@RabbitListener`.

Nếu một message đã xử lý trong Java nhưng ACK vẫn còn chờ batch, process chết có thể khiến delivery được giao lại. Idempotency phải xử lý trường hợp đó.

## 13. Spring: start/stop bằng `RabbitListenerEndpointRegistry`

Nếu muốn dừng một listener mà không tắt toàn bộ application context, dùng **Spring listener container ID**:

~~~java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class BillingConsumerController {
    private final RabbitListenerEndpointRegistry registry;

    public BillingConsumerController(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pause() {
        MessageListenerContainer container =
            requireContainer();
        container.stop();
    }

    public void resume() {
        MessageListenerContainer container =
            requireContainer();
        container.start();
    }

    public boolean running() {
        return requireContainer().isRunning();
    }

    private MessageListenerContainer requireContainer() {
        MessageListenerContainer container =
            registry.getListenerContainer("billingChargeListener");
        if (container == null) {
            throw new IllegalStateException(
                "Missing listener billingChargeListener");
        }
        return container;
    }
}
~~~

`container.stop()` giúp framework điều phối cancel, các delivery prefetched và shutdown timeout. Nếu bạn cần đợi **stop thật sự hoàn tất** trong một thủ tục điều phối bất đồng bộ phức tạp, hãy dùng API lifecycle callback phù hợp với container và phiên bản đang chạy, rồi mới đóng resource phụ thuộc.

Không gọi `Channel.basicCancel` thủ công trên channel do Spring listener container đang quản lý: bạn có thể phá vỡ lifecycle/recovery mà framework chịu trách nhiệm.

### 13.1. Dừng theo nhóm

Một ứng dụng có thể có nhiều `@RabbitListener`. `RabbitListenerEndpointRegistry` có thể liệt kê container IDs hoặc dừng registry theo lifecycle. Khi orchestrator chuẩn bị tắt **toàn instance**, cần đảm bảo không còn listener nào đang nhận việc mới. Khi chỉ bảo trì một workflow, dừng đúng listener của workflow đó để giảm gián đoạn.

### 13.2. Registry ID khác consumer tag

Spring endpoint ID `billingChargeListener` giúp tìm container. AMQP consumer tag (ví dụ `amq.ctag-...`) định danh một subscription thực của broker. Khi container restart, consumer tag có thể khác. Đừng hardcode tag lấy từ log vào code Spring để start/stop listener.

## 14. Spring MANUAL ACK: những lưu ý khi dừng

Nếu nghiệp vụ cần tự ACK/NACK, listener có thể khai báo:

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class ManualBillingListener {

    @RabbitListener(
        id = "manualBillingListener",
        queues = "billing.manual",
        ackMode = "MANUAL"
    )
    public void receive(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        try {
            processIdempotently(payload);
            channel.basicAck(deliveryTag, false);
        } catch (Exception problem) {
            // Nếu lỗi không hồi phục: DLX sẽ nhận nếu
            // queue có cấu hình dead-letter phù hợp.
            channel.basicNack(deliveryTag, false, false);
            System.err.println(
                "Processing failed (do not requeue): " + problem);
        }
    }

    private void processIdempotently(String payload) {
        // Business transaction + deduplication here.
    }
}
~~~

Đây là **skeleton**: hàm nghiệp vụ chưa được cài đặt. Không sao chép chính sách `requeue=false` một cách máy móc; với lỗi tạm thời có thể dùng retry qua DLX/TTL/delayed retry để tránh requeue nóng.

### 14.1. Với xử lý bất đồng bộ

Nếu listener trả về ngay nhưng giao công việc cho một executor khác, `AcknowledgeMode.AUTO` có thể ACK **quá sớm** nếu framework không được cấu hình theo cơ chế async listener hỗ trợ. Cần sử dụng return type async và framework version phù hợp, hoặc **MANUAL** với quản lý ACK/timeout chặt chẽ.

Không tự mở thread rồi trả về từ `@RabbitListener` và kỳ vọng container biết task còn chạy. Đây là một lỗi shutdown lẫn độ tin cậy thường gặp.

### 14.2. ACK/NACK khi channel đang đóng

Ngay cả khi business commit thành công, `basicAck` có thể thất bại nếu connection đã mất. Không thể kết luận “commit chưa xảy ra” từ lỗi ACK. Khi consumer mới nhận lại event, nó phải đối chiếu idempotency record rồi ACK mà không thực hiện side effect lần nữa.

## 15. Single Active Consumer, exclusive consumer và việc nhường quyền

Có những queue yêu cầu tối đa một consumer active tại một thời điểm:

- **Single Active Consumer (SAC):** broker có thể giữ consumer khác ở trạng thái standby và chọn active consumer.
- **Exclusive consumer:** một subscription được yêu cầu đọc độc quyền trên classic queue theo điều kiện broker.
- **Một consumer đơn lẻ:** ứng dụng tự đặt concurrency=1 nhưng có thể vẫn có instance khác nhận từ cùng queue nếu không có SAC.

Khi rolling update:

1. Instance cũ đang active.
2. Instance mới sẵn sàng/đăng ký (với SAC, có thể standby).
3. Dừng active consumer cũ theo thủ tục stop.
4. Broker cho consumer mới nhận công việc theo cơ chế queue.

~~~mermaid
sequenceDiagram
    participant Old as Old consumer (active)
    participant B as RabbitMQ queue
    participant New as New consumer (standby)
    New->>B: basic.consume
    Note over B: SAC giữ New standby
    Old->>B: basic.cancel
    B-->>Old: basic.cancel-ok
    Note over Old: Xử lý/ACK in-flight theo policy
    B-->>New: Delivery mới khi được active
    Note over New: Kiểm tra idempotency cho redelivery
~~~

Với SAC và yêu cầu failover nhanh, `forceStop=true` trong Spring có thể hợp lý để nhường prefetched messages cho consumer mới sau message hiện tại; với draining lâu, consumer cũ có thể giữ nhiều message chưa xử lý. Tuy nhiên, SAC và quorum queue không bảo đảm mọi side effect đều đúng một lần. Cần kiểm tra **thứ tự xử lý**, delivery limit và ACK policy thực tế.

## 16. Rolling deployment với nhiều instance

Giả sử có ba instance Worker A/B/C cùng consume queue `billing.charge`. Trong một lần deploy, chỉ instance A dừng:

~~~text
T0: A, B, C đều consume queue
T1: A bị đánh dấu NotReady
T2: A cancel subscription, xử lý nốt in-flight
T3: B, C vẫn nhận message mới
T4: A đóng channel và exit
T5: Instance D mới đã Ready và consume
~~~

**Không cần dừng publisher hoặc xóa queue** để cho A shutdown. Nếu ứng dụng chỉ có một consumer tổng cộng, backlog có thể tăng trong khoảng không có consumer; cần đủ retention và capacity.

### 16.1. Đừng nhầm readiness với consumer stop

Đặt HTTP readiness=false giúp load balancer ngừng gửi HTTP request mới tới instance, **nhưng RabbitMQ không tự ngừng gửi AMQP delivery vì readiness probe thất bại**. Phải stop listener/cancel consumer hoặc kết thúc connection theo lifecycle thực tế.

Thứ tự khuyến nghị:

1. Bắt đầu quá trình ngừng instance.
2. Chặn nhận request hoặc nhiệm vụ mới từ các nguồn khác nếu có.
3. Dừng/cancel các RabbitMQ listener.
4. Drain handler với deadline phù hợp.
5. Đóng resource liên quan rồi exit.

Spring Boot có thể tự dừng các listener thông qua lifecycle khi ApplicationContext shutdown; nếu bạn thêm logic stop thủ công, cần tránh **stop hai lần không phối hợp**.

## 17. SIGTERM, Kubernetes và thời gian grace period

Trong Kubernetes, việc chấm dứt Pod có thể bao gồm `preStop` hook, gửi `SIGTERM`, sau đó cưỡng bức dừng bằng `SIGKILL` khi hết `terminationGracePeriodSeconds`.

Ví dụ Kubernetes YAML mang tính minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: billing-worker
          image: example.registry/billing-worker:VERSION
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
~~~

Đây **không** phải manifest triển khai hoàn chỉnh; thay image, resources, secrets, health endpoint và RBAC theo dự án. `terminationGracePeriodSeconds: 60` là một **ngân sách ví dụ**, không có số chuẩn cho mọi handler.

### 17.1. Tính ngân sách shutdown

Giả sử tổng grace period 60 giây:

| Thành phần | Ví dụ ngân sách |
| --- | ---: |
| Phản ứng signal và readiness | 3 giây |
| Dừng subscription/callback dispatch | 5 giây |
| Chờ handler xử lý, commit và ACK | 40 giây |
| Đóng connection/resource và flush metrics | 5 giây |
| Dự phòng scheduling/network | 7 giây |
| **Tổng** | **60 giây** |

Các con số chỉ là **ví dụ tính ngân sách**. Nếu cấu hình Spring `shutdownTimeout=30s` trong khi hạ tầng cho 10s, container có thể bị kill trước khi graceful drain hoàn thành. Nếu dùng `preStop` chờ lâu, thời gian đó **vẫn tính trong grace period**, không được cộng ngoài ngân sách.

### 17.2. Spring Boot graceful shutdown và RabbitMQ

Spring Boot có graceful shutdown cho web server, nhưng điều đó không tự chứng minh mọi RabbitMQ handler đã xong. RabbitListener containers là **SmartLifecycle components** và được Spring context quản lý; cần xác định thứ tự dừng và timeout theo phiên bản.

Nếu consumer đồng thời nhận HTTP và AMQP, hãy xác định dependency: có nên dừng listener trước khi tắt DB connection pool/HTTP client, để handler in-flight còn dùng được tài nguyên? Đừng đóng database trước khi listener hoàn tất transaction.

### 17.3. SIGKILL là tình huống phải chịu được

Nếu process nhận `SIGKILL` hoặc container/node crash, shutdown hook không chạy. Khi broker phát hiện connection mất (có thể cần thời gian xác định mất kết nối), message unacked thường được đưa lại để phân phối. Vì vậy:

- Transaction nghiệp vụ phải idempotent.
- Consumer cần xử lý cờ `redelivered` nhưng không dùng nó làm dedupe key duy nhất.
- Backend gọi ngoài nên có idempotency key nếu hỗ trợ.
- Quá trình recovery phải kiểm tra trạng thái đã commit trước khi tạo side effect.

## 18. Retry, dead-letter và poison message khi shutdown

Một lỗi xử lý thực sự **khác** với process dừng trong khi đang xử lý.

| Tình huống | Hành động thường phù hợp | Lưu ý |
| --- | --- | --- |
| Handler thành công | Commit rồi ACK | ACK sai channel có thể gây lỗi |
| Lỗi dữ liệu không thể sửa | NACK/reject requeue=false | Đưa DLX nếu đã cấu hình |
| Lỗi tạm thời được phép retry | Retry có backoff/giới hạn | Tránh requeue nóng |
| Timeout shutdown trước business commit | Không ACK giả; đóng channel sau xử lý dở dang an toàn | Chấp nhận broker redeliver |
| Commit thành công nhưng ACK thất bại | Để redelivery, consumer mới kiểm tra idempotency | Không đảo ngược commit chỉ vì ACK fail |
| Queue không có DLX nhưng NACK requeue=false | Message có thể bị loại bỏ | Cần cấu hình lỗi phù hợp trước production |

Nếu triển khai delayed retry qua retry queue và DLX, quá trình stop **không được xóa retry queue/DLQ**. Consumer chỉ cần ngừng subscription; giữ topology độc lập.

### 18.1. Quorum queue và delivery limit

Quorum queue có thể áp dụng **delivery limit**, dead-letter strategy và chính sách retry riêng theo phiên bản. Khi process bị kill nhiều lần trong cùng một message, delivery count có thể tăng, cuối cùng message bị dead-letter hoặc drop theo cấu hình. Bài toán shutdown liên tục vì một poison event cần được giải quyết ở handler/DLQ, không phải bằng cách tăng vô hạn retries.

### 18.2. Consumer acknowledgement timeout theo phiên bản

Tài liệu RabbitMQ **4.3 trở lên** nêu cơ chế acknowledgement timeout áp dụng cho **quorum queues**: khi delivery không được ACK quá thời hạn, broker có thể hủy consumer AMQP 0-9-1 có hỗ trợ consumer-cancel-notify, nếu không có thể đóng channel, và message được trả lại để redeliver. Timeout mặc định được tài liệu nêu là 30 phút, nhưng có thể cấu hình qua policy/arguments và phiên bản broker.

Với phiên bản RabbitMQ cũ, phạm vi và cách xử lý timeout có thể **khác**, vì vậy không áp một kết luận chung cho mọi classic/quorum queue. Kiểm tra phiên bản thực tế và effective configuration trước khi dựa vào timeout để giám sát.

**Timeout broker không phải shutdown timeout của ứng dụng.** Đừng chọn handler timeout dài hơn thời gian broker cho phép giữ unacked delivery; nếu không consumer có thể bị hủy giữa lúc đang xử lý.

## 19. Idempotency và xử lý trùng sau redelivery

Sự cố khó tránh:

~~~text
T1: Consumer xử lý eventId=evt-103 và COMMIT DB
T2: SIGTERM -> channel đóng trước khi broker nhận ACK
T3: Broker giao lại evt-103 cho consumer khác
T4: Consumer mới phải nhận biết nghiệp vụ đã hoàn tất
~~~

### 19.1. Khóa dedupe theo nghiệp vụ

Publisher nên tạo `eventId` hoặc business operation ID ổn định khi tạo **logical message**, giữ nguyên qua retry. Consumer không dùng deliveryTag hoặc consumerTag để dedupe.

Một thiết kế transactional inbox:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Pseudocode transaction:

~~~text
BEGIN DATABASE TRANSACTION

INSERT (consumer_name, event_id) INTO processed_events
  -- unique violation => sự kiện đã xử lý trước đó

Nếu chưa từng xử lý:
  Cập nhật business state trong CÙNG transaction.
  COMMIT.
  Sau commit, gửi RabbitMQ ACK.

Nếu đã xử lý:
  Bỏ qua side effect.
  ACK delivery RabbitMQ.
~~~

Với một consumer cần gửi API ngoài như payment gateway, transaction DB **không bao trùm** API ngoài. Dùng idempotency key ở API, outbox/operation status và reconciliation để ngăn duplicate side effect khi app chết ở ranh giới.

### 19.2. `redelivered=true` không phải bằng chứng duy nhất

Flag `redelivered` cho biết broker đang giao lại một delivery đã từng được giao theo semantics AMQP. Có những cách tạo duplicate logic **không phải** do broker redeliver, ví dụ publisher gửi lại cùng event ID vì mất confirm. Vì vậy dedupe dựa trên **event/business ID**, không chỉ cờ redelivered.

## 20. Publisher confirm và consumer shutdown

Producer và consumer có hai cơ chế xác nhận độc lập:

- **Publisher confirm:** broker xác nhận publish.
- **Consumer acknowledgement:** consumer xác nhận delivery đã xử lý/đã quyết định kết quả.

Nếu consumer trong quá trình shutdown cần **republish message** sang retry exchange hoặc một queue mới, phải cân nhắc:

1. Publish mới với ID ổn định và properties phù hợp.
2. Bật publisher confirms và kiểm tra **mandatory returns** khi đích có thể không route.
3. Chỉ ACK message cũ khi republish mới đã được xác nhận theo mức tin cậy mong muốn.
4. Chấp nhận trường hợp republish thành công nhưng ACK cũ thất bại: có thể tạo hai bản logic, cần idempotency.
5. Không lấy một `basicPublish` trả về không exception làm bằng chứng message đã tới queue mới.

Trong hầu hết shutdown thông thường, **không cần tự republish mọi message chưa ACK**. Đóng channel giúp broker xử lý redelivery theo semantics; một pipeline republish thủ công làm tăng số trạng thái cần theo dõi.

## 21. Quan sát khi dừng: nhìn cả Ready, Unacked và consumer count

### 21.1. RabbitMQ Management UI

Nếu Management Plugin chạy ở `http://localhost:15672`:

1. Mở **Queues and Streams** và queue `billing.charge`.
2. Ghi lại `Consumers`, `Ready` và `Unacked` trước khi stop.
3. Yêu cầu dừng một consumer/instance.
4. Quan sát consumer count giảm; `Unacked` có thể vẫn tồn tại trong lúc handler hoàn tất.
5. Nếu channel đóng khi còn unacked, quan sát redelivery và biến động Ready/Unacked.
6. Xem ACK/NACK rates, queue depth, consumer capacity, DLQ và connection/channel closures.
7. Kiểm tra consumer count ở **các instance khác**, không suy luận từ một process.

Đừng dùng nút **Purge** hoặc **Delete Queue** để “dừng worker”; đó là thao tác dữ liệu/topology không tương đương `basicCancel`.

### 21.2. CLI trên broker lab

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Nếu ứng dụng dùng virtual host khác `/`, chỉ định đúng vhost khi cần. Tên field/cú pháp chi tiết có thể khác theo phiên bản RabbitMQ; xem `rabbitmqctl ... --help` trên broker đang chạy.

### 21.3. Metrics ứng dụng nên có

| Metric / log field | Mục đích |
| --- | --- |
| `consumer_shutdown_requested_total` | Bao nhiêu lần có stop request |
| `consumer_shutdown_duration_seconds` | Thời gian hoàn tất shutdown thực tế |
| `consumer_inflight_tasks` | Số task đã nhận nhưng chưa quyết định ACK/NACK |
| `consumer_cancel_total` | Số subscription được cancel, phân biệt chủ động/bất ngờ |
| `consumer_ack_total` / `nack_total` | Tình trạng kết thúc delivery |
| `consumer_redelivery_total` | Mức tăng xử lý lại sau deploy/crash |
| `consumer_processing_duration_seconds` | p50/p95/p99 handler latency |
| `consumer_dedup_hits_total` | Số event trùng được phát hiện |
| `consumer_shutdown_timeout_total` | Số lần vượt deadline |
| `rabbitmq_ready` / `rabbitmq_unacked` | Backlog và delivery đang chờ |
| `dlq_depth` / `retry_depth` | Message lỗi hoặc đang chờ retry |
| `broker_memory_disk_alarm` | Áp lực tài nguyên broker |

Đây là **tên metric gợi ý cho ứng dụng/dashboard**, không khẳng định tất cả đều là metric native của RabbitMQ. Khi ghi log, nên dùng `eventId`, `consumerTag`, `deliveryTag`, `queue` và `shutdownPhase`, không đưa payload/secret nhạy cảm vào log.

## 22. Bài thực hành: graceful stop và forced stop

### 22.1. Chuẩn bị

Dùng RabbitMQ local Docker/Compose, Java Client hoặc Spring Boot, một **queue lab durable có tên riêng** nếu muốn kiểm tra redelivery qua connection restart. Không thao tác trên queue production.

Tạo các message test có `eventId` rõ và body nhỏ. Đặt prefetch thấp (1–2) để dễ đếm in-flight.

### 22.2. Thí nghiệm A — Drain thành công

1. Đăng ký consumer `autoAck=false` và prefetch=1.
2. Publish hai message `evt-1`, `evt-2`.
3. Cho handler của `evt-1` xử lý trong vài giây.
4. Khi handler đang chạy, yêu cầu cancel.
5. Chờ handler commit + ACK `evt-1`.
6. Kiểm tra `evt-2` vẫn Ready, consumer đã ngừng và không có side effect trùng.
7. Đăng ký consumer mới, nhận và ACK `evt-2`.

**Kết luận kỳ vọng:** Cancel không làm mất message đã có trong queue; delivery đã nhận vẫn cần xử lý và ACK.

### 22.3. Thí nghiệm B — Connection đóng trước ACK

1. Dùng queue durable riêng và persistent messages, publisher confirms.
2. Consumer nhận `evt-3` với manual ACK nhưng cố ý **chưa ACK**.
3. Đóng channel/connection consumer trong lab.
4. Đăng ký một consumer mới lên **cùng queue**.
5. Quan sát `evt-3` có thể được redeliver, flag `redelivered` và event ID không đổi.
6. Thực hiện idempotency check, rồi ACK event.

**Kết luận kỳ vọng:** At-least-once khiến redelivery là bình thường; duplicate logic phải do ứng dụng kiểm soát.

### 22.4. Thí nghiệm C — Spring `forceStop`

1. Tạo listener với prefetch 5, handler mỗi message mất khoảng 2 giây.
2. Publish 10 message vào queue lab.
3. Chạy với `forceStop=false` và một shutdown timeout đủ lớn; ghi số message được xử lý trước khi container stopped.
4. Chạy lại trên queue lab mới/cùng tập event IDs được reset có kiểm soát, đặt `forceStop=true`.
5. Quan sát container xử lý message hiện tại rồi trả các prefetched message còn lại cho broker; consumer khác có thể tiếp tục nhận.
6. So sánh thời gian stop, Ready/Unacked và số lần redelivery.

**Lưu ý:** Kết quả phụ thuộc số consumer, tốc độ handler, thời điểm stop và phiên bản Spring. Ghi giá trị thực tế, đừng suy luận một con số luôn cố định.

### 22.5. Thí nghiệm D — SIGTERM / Kubernetes

1. Chạy 2–3 worker instance với cùng queue.
2. Gửi signal stop tới **một** instance có in-flight.
3. Kiểm tra instance đó stop nhận delivery mới và các instance còn lại tiếp tục xử lý.
4. Đo `shutdown_duration` và so với grace period.
5. Lặp lại với handler chậm hơn timeout, quan sát redelivery/dedupe.
6. Đọc log broker và consumer để giải thích các message chưa ACK.

### 22.6. Phiếu kết quả

| Kịch bản | Prefetch | In-flight khi stop | Thời gian stop | Ready sau stop | Redelivery | ACK đúng? |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| Drain Java | … | … | … | … | … | … |
| Channel close trước ACK | … | … | … | … | … | … |
| Spring forceStop=false | … | … | … | … | … | … |
| Spring forceStop=true | … | … | … | … | … | … |
| SIGTERM timeout | … | … | … | … | … | … |

## 23. Tình huống khó và cách quyết định

### 23.1. Message mất 30 phút xử lý, grace period 60 giây

Không thể buộc handler hoàn tất trong 60 giây chỉ bằng `basicCancel` hoặc tăng prefetch. Cân nhắc chia nhỏ job, checkpoint kết quả, idempotency và resume. Nếu cần giữ một reservation/lease ngoài broker, phải có TTL và cơ chế takeover an toàn. `consumer_timeout` của broker và shutdown timeout của orchestration cần được tính cùng nhau.

### 23.2. Một payment đã thành công nhưng ACK thất bại

Không rollback thanh toán chỉ vì ACK fail. Khi message được giao lại, check `paymentOperationId` với ledger/gateway; nếu đã xử lý, ghi nhận trạng thái idempotent rồi ACK. Nếu không thể xác định chắc chắn, đưa vào reconciliation, không phát sinh charge mới mù quáng.

### 23.3. Queue không còn consumer sau rollout

Queue durable vẫn giữ backlog theo policy, nhưng disk/queue limits có thể tạo backpressure. Theo dõi Ready/oldest message age; đảm bảo ít nhất một instance sẵn sàng trước khi dừng toàn bộ service nếu yêu cầu availability cao.

### 23.4. Poison message gây shutdown liên tục

Nếu một message làm consumer crash lặp lại, broker redeliver nhiều lần. Áp dụng retry limit, DLQ/quarantine và điều tra payload/schema, không chỉ tăng grace period hoặc số instance.

### 23.5. Consumer bị broker chủ động cancel

RabbitMQ có **consumer cancel notifications**; queue bị xóa hoặc một tình huống broker/quorum timeout có thể làm broker hủy subscription. Phân biệt việc này với stop có chủ đích. Không tự động đăng ký lại vô hạn trong callback khi queue không còn hợp lệ hoặc administrator đang bảo trì topology.

### 23.6. Connection tự phục hồi khi ứng dụng đã muốn stop

Java Client/Spring AMQP có thể tự recovery subscriptions sau connection loss. Khi bắt đầu shutdown, **ngăn logic recovery tự tạo consumer mới**, hoặc điều phối nó thông qua lifecycle owner. Không đồng thời có hai cơ chế tự register lại một subscription.

## 24. Sai lầm thường gặp

| Sai lầm | Hậu quả | Thực hành đúng |
| --- | --- | --- |
| Đóng connection ngay khi nhận SIGTERM | Unacked redeliver; có thể duplicate | Cancel, drain với deadline rồi close |
| Nghĩ `basicCancel` tự ACK/NACK | Message vẫn unacked | Xử lý từng delivery đã nhận |
| Dùng AMQP `autoAck=true` để tắt nhanh | Có thể mất công việc khi handler fail | Manual ACK hoặc Spring AUTO theo handler |
| ACK trước business commit | Có thể mất side effect | Commit rồi ACK + idempotency |
| ACK bằng channel khác | `UNKNOWN_DELIVERY_TAG`, channel close | ACK đúng channel nhận |
| Dùng `basicAck(tag,true)` với nhiều worker thread | Double ACK / sai tập delivery | ACK từng tag với `multiple=false` |
| Xem Ready=0 là hết in-flight | Còn Unacked | Theo dõi cả Ready/Unacked và handler tracking |
| Tin rằng readiness=false tự dừng AMQP | Broker vẫn giao message | Stop listener/cancel consumer |
| Timeout của Spring lớn hơn Pod grace period | Bị SIGKILL khi đang drain | Phối hợp ngân sách timeout |
| Spring `AUTO` bị hiểu là AMQP autoAck | Hiểu sai mất/reroute message | Phân biệt hai semantics |
| `forceStop=true` nhưng kỳ vọng drain hết prefetch | Delivery prefetched có thể requeue | Chọn mode theo mục tiêu |
| Listener tự offload thread rồi return ngay | Framework có thể ACK sớm | Async API hỗ trợ hoặc MANUAL ACK |
| Hủy consumer bằng cách xóa queue | Mất message hoặc ảnh hưởng instance khác | Dừng subscription/container |
| Dùng queue auto-delete cho work queue cần backlog | Queue có thể biến mất khi consumer cuối rời đi | Durable, non-auto-delete |
| Retry một poison message bằng requeue vô hạn | Hot loop, queue/CPU quá tải | DLQ, backoff, delivery limit |
| Dedupe bằng deliveryTag | Tag không bền xuyên channel/recovery | Event ID/business operation ID |
| Tin rằng graceful stop loại bỏ hoàn toàn duplicate | Vẫn có crash ở thời điểm ACK | Thiết kế at-least-once + idempotency |

## 25. Câu hỏi ôn tập và checklist

### 25.1. Câu hỏi

1. `basic.cancel` khác `channel.close` như thế nào với các delivery chưa ACK?
2. Consumer tag và delivery tag được dùng ở đâu và có phạm vi nào?
3. Vì sao `basic.cancel-ok` không chứng minh toàn bộ handler đã hoàn tất?
4. Nếu queue còn 5 message Unacked sau cancel, cần làm gì trước khi close channel?
5. Vì sao commit DB trước ACK có thể dẫn đến redelivery và duplicate?
6. Spring `AcknowledgeMode.AUTO` khác AMQP `autoAck=true` thế nào?
7. Prefetch ảnh hưởng thời gian drain ra sao khi message xử lý chậm?
8. Sự khác biệt giữa `forceStop=false` và `forceStop=true` của Spring container?
9. `shutdownTimeout` của Spring liên hệ thế nào với `terminationGracePeriodSeconds` của Kubernetes?
10. Vì sao readiness=false không tự ngăn RabbitMQ gửi delivery?
11. Trường hợp nào nên chọn single active consumer và `forceStop=true`?
12. Khi worker gọi API thanh toán thành công nhưng ACK thất bại, làm sao tránh charge trùng?
13. Broker RabbitMQ 4.3 áp dụng delivery acknowledgement timeout cho loại queue nào theo tài liệu hiện hành?
14. Khi Spring listener giao việc cho thread pool rồi trả về ngay, nguy cơ ACK là gì?
15. Khi timeout shutdown, vì sao không nên ACK tất cả message để “dọn sạch”?
16. Queue durable có bị xóa khi consumer cancel không? Trường hợp auto-delete thì sao?
17. Nếu publisher vẫn gửi trong lúc tất cả consumer dừng, metrics nào cần quan sát?
18. Vì sao delivery `redelivered=false` vẫn có thể trùng nghiệp vụ với một logical event đã xử lý?
19. Quorum queue, DLX và delivery limit ảnh hưởng redelivery sau crash như thế nào?
20. Bạn cần những dấu hiệu nào để xác nhận rolling deployment không làm ngừng xử lý quá lâu?

### 25.2. Checklist production

- [ ] Queue công việc quan trọng có lifecycle bền vững, không auto-delete ngoài ý muốn.
- [ ] Manual ACK hoặc Spring AUTO được cấu hình theo kết quả nghiệp vụ.
- [ ] Có idempotency key ổn định và transaction/dedupe phù hợp.
- [ ] Có thời gian timeout cho database/API/handler, không chờ vô hạn.
- [ ] Prefetch/concurrency phù hợp payload, downstream và drain budget.
- [ ] Stop signal được điều phối một lần; ngừng nhận delivery mới trước khi close.
- [ ] Có cách theo dõi cả callback đang dispatch, task queued và task đang chạy.
- [ ] Chờ in-flight hoàn tất trong deadline và ACK/NACK đúng channel/tag.
- [ ] Có fallback khi timeout: không ACK giả, chấp nhận redelivery có kiểm soát.
- [ ] Spring container `shutdownTimeout`, `forceStop`, `forceCloseChannel` được lựa chọn có chủ đích.
- [ ] Pod grace period lớn đủ cho drain, stop resource và khoảng dự phòng.
- [ ] Readiness được phối hợp với listener lifecycle chứ không dùng thay cancel.
- [ ] Retry có backoff, DLQ/delivery limit và quy trình giải quyết poison message.
- [ ] Có publisher confirms/returns khi shutdown cần republish sang retry topology.
- [ ] Có giám sát Ready, Unacked, consumer count, shutdown duration, redelivery và dedupe.
- [ ] Xử lý connection loss/SIGKILL giống các tình huống có thể xảy ra thật.
- [ ] Không log token/PII/payload đầy đủ trong sự kiện shutdown.
- [ ] Đã kiểm thử drain, forced close, Spring forceStop và rolling deployment trong lab riêng.

## 26. Kết luận

Để **dừng consumer an toàn khi còn công việc đang xử lý**, cần coi shutdown là một giao thức nhiều bước:

1. **Ngừng cấp việc mới** cho instance: cancel consumer hoặc stop listener container.
2. **Đợi công việc đã nhận** hoàn tất trong một thời hạn rõ ràng.
3. **Commit/rollback nghiệp vụ rồi ACK/NACK** trên channel nhận message.
4. **Đóng channel/connection**, có phương án cho redelivery khi timeout/crash.
5. **Theo dõi Ready, Unacked và event ID** để đối soát, phát hiện xử lý trùng hoặc backlog.

RabbitMQ bảo đảm `basic.cancel` không tự xóa/requeue những delivery đang in-flight; Spring AMQP bổ sung listener container lifecycle với `shutdownTimeout`, `forceStop` và `forceCloseChannel`. Nhưng cả hai không thể thay thế **idempotency, ACK đúng thời điểm, bounded retries, DLQ, quota tài nguyên và quy trình triển khai an toàn**.

Với một worker xử lý nghiệp vụ, shutdown tốt không nhất thiết là shutdown nhanh nhất; đó là shutdown có thể **giải thích kết quả của từng message**, xử lý được tình huống process chết giữa chừng và giúp instance mới tiếp tục mà không gây side effect sai.

### Tài liệu tham khảo

- [RabbitMQ — Consumers: Cancelling a Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
