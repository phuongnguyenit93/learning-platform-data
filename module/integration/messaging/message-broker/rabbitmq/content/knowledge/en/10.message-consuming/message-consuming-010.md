# Giới hạn số luồng nghiệp vụ so với số consumer trong RabbitMQ

## 1. Mục tiêu bài học

Khi xây dựng **Billing Service** nhận sự kiện `order.created.v1` từ RabbitMQ, một câu hỏi thường xuất hiện: “Nếu ứng dụng có 8 consumer thì nó có chạy 8 luồng xử lý nghiệp vụ không?” Hoặc: “Nếu tăng thread pool từ 8 lên 32, RabbitMQ có tự phân phối 32 message song song không?”

**Câu trả lời là không thể suy ra trực tiếp.** Trong hệ thống AMQP 0-9-1, **consumer**, **connection**, **channel**, **thread gọi callback**, **business worker** và **số delivery chưa ack** là những khái niệm khác nhau. Cách chúng liên hệ phụ thuộc RabbitMQ Java client, mô hình listener container của Spring AMQP, prefetch và kiến trúc ứng dụng.

Bài thuộc chương **Nhận thông điệp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Chúng ta đặt việc điều chỉnh concurrency trong bối cảnh xây dựng luồng bất đồng bộ qua exchange, queue, binding và routing; đồng thời phối hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài, bạn có thể:

1. Phân biệt **số consumer đăng ký trên broker** với **số business task chạy thực sự**.
2. Hiểu cách Java client dispatch callback và sự khác nhau giữa Spring `SimpleMessageListenerContainer` (SMLC) với `DirectMessageListenerContainer` (DMLC).
3. Tính xấp xỉ nhu cầu xử lý từ throughput và thời gian xử lý, sau đó giới hạn theo tài nguyên downstream.
4. Dùng `basic.qos`/prefetch để giới hạn delivery chưa ack **mà không nhầm với số thread**.
5. Viết Java consumer sử dụng nhiều channel và một worker pool có giới hạn, ack/nack trên đúng channel.
6. Cấu hình Spring `@RabbitListener`, concurrency, prefetch và ack mode theo từng loại container.
7. Bảo toàn thứ tự, idempotency, retry/DLQ, backpressure và khả năng phục hồi khi tăng concurrency.
8. Chọn số lượng consumer và business worker dựa trên số đo, thay vì tăng vô hạn.

**Tình huống xuyên suốt:** Order Service publish tới `orders.events` với routing key `orders.created`. Binding đưa event tới `billing.order-created.q`. Billing có nhiều instance; mỗi instance vừa nhận message từ broker vừa ghi database và gọi Payment/Invoice API.

> Nội dung sử dụng **AMQP 0-9-1**, RabbitMQ Java client và Spring AMQP. Các cơ chế concurrency của Stream Protocol, AMQP 1.0 và những framework khác có thể không giống.

## 2. Bảy khái niệm phải tách riêng

| Khái niệm | Đơn vị | Vai trò | Có đồng nghĩa số business thread không? |
| --- | --- | --- | --- |
| **Connection** | TCP/AMQP connection | Kết nối ứng dụng tới RabbitMQ, có thể chứa nhiều channel | **Không** |
| **Channel** | AMQP channel trên connection | Đường logic để đăng ký consumer, publish, ack/nack | **Không** |
| **Consumer** | Subscription được tạo bằng `basic.consume` | Broker gửi delivery tới subscription này; có `consumerTag` | **Không luôn** |
| **Client dispatch thread** | Thread/executor của thư viện client | Gọi callback khi broker giao message | **Không luôn** |
| **Business worker** | Thread/tác vụ của ứng dụng | Validate, gọi DB/API, ghi hóa đơn, tạo side effect | **Không luôn bằng consumer** |
| **Prefetch** | Giới hạn Unacked theo consumer | Điều tiết số delivery broker có thể cấp khi chưa ack | **Không phải thread count** |
| **Replica/instance** | Process, JVM, container, pod | Chạy một hoặc nhiều consumer/worker | **Không phải một consumer mặc định** |

Một ứng dụng có thể dùng:

- **Một connection**, bốn channel và bốn consumer.
- Một **dispatcher/executor** do Java client quản lý để gọi callback.
- Một **business pool** có tối đa hai tác vụ được chạy song song.
- `prefetch=10` cho mỗi consumer, nên có thể có khoảng **40 delivery Unacked** chỉ từ bốn consumer đó, dù pool nghiệp vụ chỉ thực hiện hai tác vụ đồng thời.

Điều cuối chỉ là **khả năng tối đa theo prefetch**, không phải lúc nào broker cũng giao đủ 40. Nó phụ thuộc backlog, trạng thái consumer, nguồn tài nguyên và cấu hình hệ thống.

### 2.1. Tên gọi “consumer” có hai tầng

Trong giao thức AMQP, một `basic.consume` tạo **consumer subscription** với một `consumerTag`. Trên code Spring, người ta còn dùng từ “consumer” để chỉ **listener method**, **listener container** hoặc cả một **service instance**.

Khi thảo luận về sizing, cần phát biểu chính xác:

- “Có 4 **AMQP consumer subscriptions** trên queue”.
- “Có 2 **JVM instances**”.
- “Mỗi instance có 6 **business worker slots**”.
- “Mỗi consumer có `prefetch=8`”.

Nếu chỉ nói “có 8 consumer thread” mà không nêu thư viện và container, thông số rất dễ bị hiểu sai.

## 3. Sơ đồ tách luồng nhận và luồng xử lý nghiệp vụ

```mermaid
flowchart LR
    PUB["Order Service<br/>publisher"] --> EX["orders.events<br/>exchange"]
    EX --> Q["billing.order-created.q"]
    Q -->|"basic.deliver"| C1["Consumer A<br/>channel A"]
    Q -->|"basic.deliver"| C2["Consumer B<br/>channel B"]
    C1 --> D["Client dispatch<br/>callback execution"]
    C2 --> D
    D --> LIMIT{"Giới hạn<br/>business concurrency"}
    LIMIT --> W1["Worker 1<br/>DB / API"]
    LIMIT --> W2["Worker 2<br/>DB / API"]
    W1 -->|"ack/nack đúng channel A/B"| Q
    W2 -->|"ack/nack đúng channel A/B"| Q
```

Sơ đồ trên là **kiến trúc tổng quát**, không biểu diễn chính xác thứ tự thread và connection của mọi client. Điều cần hiểu:

1. **Broker** quyết định delivery tới consumer nào, theo queue, trạng thái consumer, prefetch/credit và các chính sách liên quan.
2. **Client/framework** quyết định thread nào thực thi callback.
3. **Ứng dụng** quyết định có xử lý trực tiếp trong callback hay chuyển sang một business executor khác.
4. **Ack** gắn với delivery tag trên **channel đã nhận**, không phải với tên thread.
5. **Prefetch** giới hạn số message đang chờ ack do broker cấp cho consumer; nó không tự tạo thread, không tự quản lý kết nối DB.

### 3.1. Một consumer có thể tạo nhiều business task

Nếu callback nhận message rồi `executor.submit(...)` sang pool có 16 worker, **một consumer** có thể có nhiều message **đang xử lý song song** (khi prefetch và năng lực nhận cho phép). Ngược lại, nếu callback xử lý đồng bộ trong một thread, một consumer thường chỉ xử lý **một callback nghiệp vụ tại một thời điểm** ở mô hình phổ biến.

**Đừng suy luận “một consumer luôn bằng một thread”**: trong RabbitMQ Java client, callback được dispatch qua thread pool cấp connection; trong Spring SMLC có thread consumer riêng; trong Spring DMLC callback dùng thread của RabbitMQ client. Kết luận phải dựa vào implementation.

## 4. RabbitMQ Java client điều phối callback ra sao?

RabbitMQ Java client duy trì **executor** để dispatch callback từ các consumer. Mô hình phổ biến:

- Một `Connection` có thể chứa nhiều `Channel`.
- Mỗi `Channel` có thể đăng ký consumer bằng `basicConsume`.
- Deliveries trên **cùng channel** được đưa tới consumer handler theo thứ tự broker gửi trên channel đó.
- Deliveries thuộc **những channel khác nhau** có thể dispatch song song.
- Thư viện sử dụng `ExecutorService` để dispatch, thường một executor cho mỗi connection; có thể cấp executor tùy chỉnh hoặc cấu hình shared executor khi cần.

**Hệ quả:** Tạo 20 consumer trên 20 channel không bảo đảm **20 callbacks đang chạy đồng thời** nếu executor dispatch không đủ năng lực. Tương tự, cấp executor 20 threads không bắt buộc tạo 20 consumer.

### 4.1. Callback xử lý trực tiếp và callback chỉ dispatch

Hai kiểu thiết kế thường gặp:

| Kiểu | Đường đi | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Inline** | Broker → client callback → xử lý nghiệp vụ → ack | Đơn giản, dễ kiểm soát delivery tag và exception | Callback lâu có thể giữ bận thread dispatch; một consumer/channel chậm |
| **Delegate** | Broker → callback → bounded business executor → ack sau khi task hoàn tất | Tách thread xử lý, dễ giới hạn tác vụ | Phải có queue nội bộ hữu hạn/backpressure, quản lý async ACK và shutdown |

RabbitMQ Java client giữ **thứ tự dispatch trong cùng channel**; điều này **không bảo đảm thứ tự kết thúc business task** nếu callback chuyển việc sang pool xử lý song song.

### 4.2. Channel không phải tài nguyên dùng chung tùy ý giữa thread

RabbitMQ khuyên **tránh chia sẻ `Channel` một cách không kiểm soát giữa nhiều thread**, đặc biệt khi publish đồng thời. Nếu dùng executor khác để ack:

- **Giữ chính channel đã nhận delivery** và delivery tag gắn với channel đó.
- Gọi `basicAck(deliveryTag, false)` cho **một** delivery khi task thành công.
- Không dùng `multiple=true` khi nhiều worker hoàn tất **không theo thứ tự**, vì có nguy cơ ack lặp/ack một tag đang được worker khác xử lý.
- Không để task từ channel cũ tiếp tục ack vào channel mới sau reconnect.
- Quản lý thời điểm đóng channel/connection sao cho các task đang chạy được hoàn tất hoặc chấp nhận message redelivery theo cơ chế broker.

Cách đơn giản nhất để tránh nhầm là **xử lý và ack ngay trong callback của một consumer trên một channel**. Chỉ tách executor khi có nhu cầu thực tế và có thiết kế backpressure rõ.

## 5. Prefetch khác số business thread như thế nào?

Với manual acknowledgement, `basic.qos(prefetchCount)` giới hạn số delivery broker có thể gửi tới một consumer khi chúng chưa được ack. Trong RabbitMQ, chế độ phổ biến là **prefetch theo từng consumer subscription**, không phải một hạn mức tự động cho toàn bộ JVM.

```java
channel.basicQos(8); // Prefetch thông thường theo từng consumer.
channel.basicConsume(
        "billing.order-created.q",
        false, // manual ACK
        deliverCallback,
        cancelCallback);
```

Nếu một queue có 6 consumer và tất cả đều có prefetch 8, số message Unacked liên quan có thể tiến gần:

```text
6 consumers × 8 prefetch = 48 unacknowledged deliveries
```

**48 không có nghĩa 48 business threads.** Một worker pool chỉ có 4 threads có thể nhận trước 48 delivery nhưng vẫn chỉ xử lý được 4 task thực sự tại một thời điểm. Phần còn lại có thể chờ trong hàng đợi client hoặc executor của ứng dụng, tùy triển khai.

### 5.1. Bảng đối chiếu ba giới hạn

| Giới hạn | Điều khiển cái gì? | Cần cấu hình ở đâu? |
| --- | --- | --- |
| **Consumer count** | Số đăng ký nhận delivery từ broker | Số lời gọi `basicConsume`; Spring concurrency/consumers-per-queue |
| **Prefetch** | Số message chưa ack được cấp tới **mỗi consumer** | `basicQos`, Spring listener `prefetch` |
| **Business worker limit** | Số tác vụ xử lý nghiệp vụ cùng chạy | Executor pool, semaphore, synchronous listener concurrency, rate limiter |

Không có công thức “consumer count = prefetch = business threads” bắt buộc. Ba thông số phải được chọn cùng nhau theo nhu cầu.

### 5.2. Prefetch quá cao làm gì?

- Dữ liệu đang chờ ACK có thể chiếm nhiều bộ nhớ client/broker.
- Message đã cấp cho consumer đang chậm có thể không còn được chia đều cho consumer mới.
- Một instance chết có thể khiến nhiều message Unacked được redeliver cùng lúc.
- Thời gian chờ trong bộ đệm client tăng, tạo **head-of-line delay**.
- Với message lớn, việc giữ nhiều body làm tăng memory pressure.

Ví dụ:

```text
4 pods × 3 consumers/pod × prefetch 20
= tối đa xấp xỉ 240 delivery chưa ack.

Nếu trung bình mỗi body 256 KiB:
240 × 256 KiB = 60 MiB chỉ tính body,
chưa tính Java objects, headers, decoding, broker overhead.
```

Số liệu trên là **ví dụ tính toán công suất**, không phải ngưỡng khuyến nghị chung. Bộ nhớ thực tế có thể cao hơn đáng kể, và broker không nhất thiết giữ mọi body trong RAM.

### 5.3. Prefetch quá thấp cũng có chi phí

Khi xử lý nhanh và network latency đáng kể, `prefetch=1` có thể khiến consumer thiếu công việc giữa các ack. Nhiều consumer với prefetch thấp đôi khi cần nhiều round trip hơn. Tuy nhiên prefetch thấp hữu ích khi:

- Message lớn/khó xử lý.
- Cần giới hạn Unacked để bảo vệ bộ nhớ.
- Muốn phân phối tương đối đều giữa nhiều consumer có tốc độ xử lý khác nhau.
- Muốn giữ thứ tự chặt chẽ hơn trong một queue với ít consumer.

Bắt đầu từ con số nhỏ có đo đạc rồi tăng, thay vì sao chép cấu hình 250/1000 từ hệ thống khác mà không hiểu kích thước message và thời gian xử lý.

### 5.4. `global` prefetch và thay đổi RabbitMQ

RabbitMQ thường áp dụng `basicQos(prefetch, false)` **riêng cho mỗi consumer**. Chế độ global (giới hạn dùng chung ở cấp channel) có overhead và **đã bị deprecated, bị tắt mặc định từ RabbitMQ 4.3**; chỉ dùng nếu phiên bản/cấu hình broker cho phép và bạn hiểu tác động. Không dựa vào `global=true` làm bộ giới hạn concurrency chung cho ứng dụng.

**Chú ý:** Prefetch trong `basic.consume` không áp dụng cho việc lấy từng message bằng `basic.get`. Nếu ứng dụng dùng pull API, phải tự giới hạn số message Unacked.

## 6. Công thức sizing: thông lượng, thời gian xử lý và điểm nghẽn

Không thể chọn số thread chỉ dựa trên số CPU. Nếu consumer gọi database hoặc HTTP API, phần lớn thời gian có thể là **chờ I/O**. Nếu consumer chủ yếu mã hóa/nén hoặc tính toán nặng, CPU mới là điểm nghẽn chính.

### 6.1. Ước tính ban đầu từ Little's Law

Đặt:

- `λ`: số message cần xử lý mỗi giây (message/giây).
- `W`: thời gian xử lý trung bình mỗi message (giây).
- `L`: số tác vụ cần đồng thời ở trạng thái đang xử lý để giữ được công suất yêu cầu.

Ước lượng trong trạng thái tương đối ổn định:

```text
L ≈ λ × W
```

Ví dụ minh họa:

```text
Tốc độ mong muốn  λ = 120 message/giây
Thời gian xử lý  W = 0,1 giây/message

L ≈ 120 × 0,1 = 12 tác vụ đồng thời
```

Đây chỉ là **mốc khởi đầu**. Nếu thời gian xử lý có đuôi dài, downstream bất ổn hoặc cần headroom, có thể cần thêm khoảng dự phòng sau khi đo p95/p99 và hiệu suất thực tế. Không dùng công thức này làm cam kết tuyệt đối về SLA.

### 6.2. Bị chặn bởi downstream dù thêm consumer

Giả sử Billing cần 200 message/giây và mỗi message chiếm một database connection trung bình 100 ms. Nhu cầu xấp xỉ là **20 hoạt động DB đồng thời**. Nếu database chỉ cho phép 8 kết nối phục vụ workload đó, thêm 32 consumer có thể làm **32 thread chờ pool 8 connection**; throughput không tăng như kỳ vọng, trong khi lock contention, timeout và redelivery có thể tăng.

Thực tế giới hạn xử lý hiệu quả thường gần:

```text
Effective business concurrency ≤
    min(
        available business worker slots,
        available DB/API capacity,
        CPU / memory / connection limits,
        number of work items available,
        other throughput bottlenecks
    )
```

Số consumer quyết định **nguồn nhận delivery**, còn worker slots và downstream capacity quyết định **bao nhiêu nghiệp vụ được thực hiện thực sự**.

### 6.3. Phân loại CPU-bound và I/O-bound

| Workload | Điểm nghẽn thường gặp | Hướng bắt đầu |
| --- | --- | --- |
| Parse/validate nhỏ rồi ghi DB | DB connections/transactions, locking | Giới hạn task theo connection pool và throughput DB |
| Gọi HTTP bên ngoài 200–800 ms | Downstream rate limit, timeout, thread wait | Bounded concurrency, timeouts, circuit breaker |
| Mã hóa/nén, xử lý ảnh nặng | CPU cores, heap/GC | Thread pool gần số core khả dụng, đo CPU |
| Chạy batch lâu theo một business key | Khóa nghiệp vụ và yêu cầu thứ tự | Partition/serialize theo key, không chỉ tăng consumer |
| Message lớn (hàng MB) | Network, heap và pressure queue | Prefetch nhỏ, kiểm soát memory |
| Nhiều instance nhưng queue ít message | Nguồn message không đủ | Không tăng consumer vô ích |

### 6.4. Đừng dùng một “con số ma thuật”

Một cấu hình nên được đưa ra dựa trên:

1. Throughput đến `λin` và SLA chấp nhận độ trễ.
2. Thời gian xử lý p50/p95/p99, thời gian DB/API.
3. Số replica, số channel và consumer trên mỗi replica.
4. Prefetch, số message Ready/Unacked.
5. Heap/GC, CPU, memory/disk alarms trên broker và client.
6. Tỷ lệ lỗi, requeue, retry, DLQ và độ trễ xử lý thực tế.
7. Giới hạn downstream và tốc độ downstream cho phép.

Nếu `λin` liên tục lớn hơn `λout`, backlog queue sẽ tăng dù ta đặt số consumer theo giá trị nào. Khi đó phải **giảm tốc độ phát, tăng năng lực xử lý an toàn hoặc tối ưu nghiệp vụ**, không mặc định cứ mở thêm consumer.

## 7. Ví dụ Java: bốn consumer trên bốn channel, xử lý inline

Ví dụ đầu tiên ưu tiên sự đơn giản: một JVM có một `Connection`, bốn `Channel`, mỗi channel có **một `basicConsume`**, xử lý trong callback và ack trên channel nhận message.

Trong môi trường thật, `billing.order-created.q` phải được khai báo trước bởi Billing hoặc hạ tầng với topology exchange/binding phù hợp. Ví dụ không tự tạo lại queue khi runtime service chỉ có quyền `read`.

### 7.1. Mã Java minh họa

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public class InlineBillingConsumers {
    private static final String QUEUE = "billing.order-created.q";
    private static final int CONSUMERS = 4;
    private static final int PREFETCH = 8;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: setVirtualHost, username, password/TLS từ config an toàn.

        try (Connection connection = factory.newConnection("billing-inline")) {
            List<Channel> channels = new ArrayList<>();

            for (int i = 0; i < CONSUMERS; i++) {
                final Channel channel = connection.createChannel();
                channels.add(channel);

                channel.basicQos(PREFETCH);

                channel.basicConsume(
                        QUEUE,
                        false, // Manual acknowledgements
                        (consumerTag, delivery) -> {
                            long deliveryTag =
                                    delivery.getEnvelope().getDeliveryTag();

                            boolean processed = false;

                            try {
                                String body = new String(
                                        delivery.getBody(),
                                        StandardCharsets.UTF_8);

                                // Thực tế: validate, idempotency và
                                // commit database trước khi ack.
                                System.out.println(
                                        consumerTag + " processing " + body);

                                processed = true;
                            } catch (Exception businessError) {
                                System.err.println(
                                        "Business error: " + businessError);
                            }

                            if (processed) {
                                channel.basicAck(deliveryTag, false);
                            } else {
                                // Cần DLX phù hợp; nếu không có có thể mất message.
                                channel.basicNack(deliveryTag, false, false);
                            }
                        },
                        consumerTag ->
                                System.out.println("Cancelled " + consumerTag)
                );
            }

            System.out.println("Registered " + channels.size() + " consumers");
            new CountDownLatch(1).await(); // Service chạy cho đến khi dừng.
        }
    }
}
```

**Cần hiểu đúng những gì mã làm:**

- Đăng ký **4 consumer subscriptions**, không tuyên bố JVM chỉ có đúng 4 thread.
- Mỗi consumer trên channel riêng, với prefetch 8; có thể có khoảng **32 delivery Unacked** trong tổng bốn consumer nếu có backlog.
- Business code trong callback là **đồng bộ**. Với một consumer/channel, callback sau trên cùng channel không vượt qua callback trước theo thứ tự dispatch.
- Các channel khác nhau có thể có callback chạy đồng thời, nhưng mức concurrency thực còn phụ thuộc Java client dispatcher/executor và thời gian xử lý.
- Không dùng `basicAck(..., true)`; mỗi delivery được ack riêng.
- Đoạn `System.out.println` chỉ là placeholder; **không phải commit nghiệp vụ**.
- `CountDownLatch` giúp chương trình chạy dài hạn cho lab. Trong service production, cần lifecycle và shutdown có kiểm soát, đóng channel/connection sau khi xử lý những task đang chạy.

Nếu bốn callback liên tục block hàng giây trong HTTP/DB, hãy **đo khả năng điều phối callback của Java client** và thời gian chờ. Có thể cần tách business worker pool, nhưng không tự suy ra phải tăng `setSharedExecutor` theo số consumer.

### 7.2. Khi nào mô hình inline là lựa chọn tốt?

- Business logic nhanh và có thể giới hạn bằng số consumer.
- Muốn ack dễ hiểu: xử lý xong, ack ngay trên channel trong callback.
- Không cần xử lý nhiều message song song **trên cùng consumer**.
- Tài nguyên downstream có thể chịu được tổng số consumer đang chạy.
- Độ phức tạp của async executor không đem lại lợi ích rõ ràng.

Để tăng concurrency, có thể tăng số consumer/channel **có kiểm soát**, hoặc thêm replicas, nhưng phải nhìn cả tổng consumer trên toàn cụm.

## 8. Ví dụ Java: một consumer, một business executor có giới hạn

Một chiến lược khác là **tách callback nhận message khỏi business task**. Hãy xem một consumer trên channel với prefetch 4 và một business pool tối đa 4 task đồng thời.

Để tránh business executor nhận vô hạn task, ví dụ dùng `Semaphore` và **chỉ submit sau khi giữ được permit**. Số task được nhận vào executor theo cách này **không vượt quá bốn**, dù `Executors.newFixedThreadPool` có internal queue. Callback sẽ chờ khi đang bận thay vì tạo hàng triệu task ở client.

### 8.1. Mã mô phỏng bounded concurrency

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;

public class BoundedBusinessWorkers {
    private static final String QUEUE = "billing.order-created.q";
    private static final int MAX_BUSINESS_TASKS = 4;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        ExecutorService workers =
                Executors.newFixedThreadPool(MAX_BUSINESS_TASKS);

        Semaphore slots = new Semaphore(MAX_BUSINESS_TASKS);

        try (Connection connection = factory.newConnection("billing-bounded");
             Channel channel = connection.createChannel()) {

            // Giới hạn delivery Unacked bên broker:
            channel.basicQos(MAX_BUSINESS_TASKS);

            channel.basicConsume(
                    QUEUE,
                    false,
                    (consumerTag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        try {
                            // Callback chờ khi hết business slots.
                            slots.acquire();
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            channel.basicNack(deliveryTag, false, true);
                            return;
                        }

                        try {
                            workers.submit(() -> {
                                boolean success = false;

                                try {
                                    String body = new String(
                                            delivery.getBody(),
                                            StandardCharsets.UTF_8);

                                    // Thay bằng business transaction thật:
                                    // validate + idempotency + commit DB.
                                    System.out.println("Process " + body);

                                    success = true;
                                } catch (Exception businessError) {
                                    System.err.println(
                                            "Process failed: " + businessError);
                                } finally {
                                    try {
                                        if (success) {
                                            channel.basicAck(deliveryTag, false);
                                        } else {
                                            // Không requeue vòng lặp nóng;
                                            // giả sử đã có DLX phù hợp.
                                            channel.basicNack(
                                                    deliveryTag, false, false);
                                        }
                                    } catch (Exception ackError) {
                                        // Channel có thể đã đóng khi reconnect.
                                        // Broker sẽ quyết định redelivery.
                                        System.err.println(
                                                "ACK/NACK failed: " + ackError);
                                    } finally {
                                        slots.release();
                                    }
                                }
                            });
                        } catch (RejectedExecutionException shuttingDown) {
                            slots.release();
                            channel.basicNack(deliveryTag, false, true);
                        }
                    },
                    consumerTag ->
                            System.out.println("Cancelled " + consumerTag)
            );

            System.out.println("Business slots = " + MAX_BUSINESS_TASKS);
            new CountDownLatch(1).await(); // Ví dụ service dài hạn.
        } finally {
            workers.shutdown();
        }
    }
}
```

**Mẫu này có mục đích giảng giải về giới hạn, chưa phải thư viện consumer production hoàn chỉnh.** Có một số trách nhiệm quan trọng:

- `basicQos(4)` giới hạn message Unacked mà **consumer này** được broker giao; `Semaphore(4)` giới hạn số tác vụ được nhận vào business executor. Hai cơ chế bổ sung nhau.
- Việc gọi `basicAck(tag, false)` từ worker thread khác callback được Java client hỗ trợ cho ack **đơn lẻ**; **không dùng `multiple=true`** khi hoàn tất song song. Tránh dùng channel này để publish đồng thời từ nhiều worker.
- Nếu xử lý không theo thứ tự, ack có thể xảy ra không theo thứ tự; đây không phải lỗi nếu mỗi tag chỉ ack một lần.
- Nếu channel/connection mất khi task còn chạy, **ack có thể thất bại**; message có thể được broker redeliver. Cần idempotency theo event ID.
- Khi shutdown production, cần **ngừng đăng ký/nhận mới, đợi task đang chạy, xử lý timeout**, rồi mới đóng channel và connection. Đoạn `shutdown()` sau khi connection đóng không phải quy trình graceful shutdown đầy đủ.
- Nếu task xử lý lâu, xem xét consumer acknowledgement timeout; đừng giữ message Unacked không giới hạn thời gian.
- `basicNack(..., requeue=false)` cần DLX phù hợp nếu không muốn message lỗi bị discard.

### 8.2. Tại sao không tự tạo hàng đợi nội bộ vô hạn?

Một anti-pattern thường gặp:

```java
// Không có giới hạn số task đang đợi.
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
        "billing.order-created.q", false,
        (tag, delivery) -> pool.submit(() -> process(delivery)),
        tag -> {});
```

**Sai lệch nguy hiểm ở đây không chỉ là thiếu ack** trong đoạn rút gọn. `newFixedThreadPool` có hàng đợi nội bộ **không giới hạn dung lượng**; với prefetch quá lớn/nhiều consumer, message có thể nằm lâu trong client, gây heap pressure và làm khó phân phối lại cho instance khác.

Một thiết kế đúng cần **prefetch hữu hạn, giới hạn task có thể chấp nhận, chiến lược khi đầy, ack trên đúng channel, timeout và shutdown**. Business pool không tự “bảo vệ” hệ thống chỉ vì số thread của nó được cố định.

## 9. Spring AMQP: số consumer và số thread phụ thuộc container

Spring AMQP cung cấp hai listener container phổ biến:

- **`SimpleMessageListenerContainer` (SMLC)**.
- **`DirectMessageListenerContainer` (DMLC)**.

Cả hai nhận message bằng `basic.consume` qua RabbitMQ Java client, nhưng đường đi tới listener và cách cấu hình concurrency khác nhau.

### 9.1. SMLC: consumer có thread xử lý chuyên dụng

SMLC dùng một hàng đợi trung gian trong client và **thread riêng cho mỗi consumer** của container để gọi listener. Nó cho phép đặt:

- `concurrentConsumers`: số consumer ban đầu/tối thiểu.
- `maxConcurrentConsumers`: số consumer tối đa khi auto-scale theo tải.
- `concurrency="2-4"`: cách viết ngắn trong `@RabbitListener` cho khoảng 2 đến 4 consumer.
- `prefetchCount`: giới hạn Unacked của mỗi consumer.
- `taskExecutor`: executor cung cấp thread cho container, cần đủ khả năng đáp ứng consumer count.

Ví dụ Spring Boot:

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
        acknowledge-mode: auto
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventListener {

    @RabbitListener(queues = "billing.order-created.q")
    public void handle(String json) {
        // Validate + idempotency + transaction DB.
        // Không được return thành công nếu chưa hoàn tất nghiệp vụ.
        System.out.println("Billing event: " + json);
    }
}
```

Trong SMLC ở cấu hình này:

- Bắt đầu khoảng **2 consumer** cho listener, có thể mở rộng tới **4** theo thuật toán theo dõi tải của container; không phải cứ có backlog là tăng ngay tức thời.
- Listener chạy **đồng bộ** trong thread consumer của SMLC, nên số invocation nghiệp vụ đồng thời thường đi theo số consumer hoạt động, nếu không tự delegate.
- `prefetch=8` cho phép mỗi consumer có nhiều delivery Unacked; **không phải mỗi consumer có tám thread**.
- `acknowledge-mode: auto` của **Spring container** thường nghĩa là container ack sau khi listener hoàn thành thành công theo cấu hình, **không phải AMQP `autoAck=true`**.

**Quan trọng:** Nếu listener tự `CompletableFuture.runAsync(...)` rồi return ngay, không được tự động kết luận Spring biết khi nào task thật hoàn thành và ack đúng lúc. Với async return types được framework hỗ trợ, hãy dùng đúng hợp đồng và ack mode tương ứng; còn với tự submit fire-and-forget, cần cấu hình manual ack hoặc thay đổi thiết kế, tránh ack trước commit.

### 9.2. DMLC: consumer per queue, listener chạy trên client thread

DMLC invoke listener **trực tiếp trên thread dispatch của RabbitMQ Java client**, không dùng cùng hàng đợi trung gian/thread chuyên dụng như SMLC. Concurrency thường được điều khiển bằng:

- `consumersPerQueue`: số consumer **cho mỗi queue**.
- `prefetchCount`.
- Executor của client/connection factory; thread được dùng chung ở mức độ tùy cấu hình.

Ví dụ Spring Boot:

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 8
        acknowledge-mode: auto
```

Với listener đăng ký **ba queue** và `consumers-per-queue: 2`, tổng subscription có thể là **3 × 2 = 6** trên container đó. Điều này **không đồng nghĩa sáu OS threads chuyên dụng cho listener**.

DMLC không sử dụng `concurrentConsumers`/`maxConcurrentConsumers` như SMLC; việc mở rộng/giảm tự động bằng cùng thuật toán của SMLC cũng không có sẵn theo cách tương đương. Có thể điều chỉnh số consumer per queue theo API phù hợp.

### 9.3. `@RabbitListener(concurrency=...)` cần biết container loại nào

```java
// Với SimpleMessageListenerContainer:
// 2 consumer tối thiểu, tối đa 4.
@RabbitListener(
        queues = "billing.order-created.q",
        concurrency = "2-4")
public void handleSimple(String event) {
    processEvent(event);
}
```

```java
// Với DirectMessageListenerContainer:
// Một số nguyên là consumersPerQueue.
// Không dùng cú pháp "2-4" ở DMLC.
@RabbitListener(
        queues = "billing.order-created.q",
        concurrency = "2")
public void handleDirect(String event) {
    processEvent(event);
}
```

**Đây là hai phương án tách biệt**, không khai báo cả hai listener cùng tiêu thụ một queue trong ứng dụng thật trừ khi bạn cố ý tạo hai nhóm competing consumers.

### 9.4. Bảng so sánh SMLC và DMLC

| Đặc điểm | SMLC | DMLC |
| --- | --- | --- |
| Đường callback | Java client → queue nội bộ của container → consumer thread | Java client → listener trên dispatch thread |
| Thread cho mỗi consumer | Có dedicated consumer thread | Client threads có thể được chia sẻ |
| Concurrency chính | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| `concurrency="2-4"` | Có ý nghĩa min–max | **Không hợp lệ** theo nghĩa min–max; dùng số nguyên |
| Khi nghe nhiều queue | Consumer thread có thể phục vụ tập queue cấu hình | Số consumer tính theo **mỗi queue** |
| Auto-scaling theo độ hoạt động | Hỗ trợ cơ chế tăng/giảm consumer | Không có cơ chế tương đương SMLC |
| Context switch nội bộ | Có thêm một bước qua queue | Tránh bước đó |
| Phù hợp | Worker thông dụng, thích ứng theo tải | Cần thêm/bớt queue linh hoạt, mô hình dispatch đơn giản |

Việc chọn container **không thay thế** yêu cầu business backpressure. DMLC có thể block dispatch thread khi listener đợi HTTP lâu; SMLC có thể block dedicated consumer thread. Cả hai vẫn phải được giới hạn theo DB/API capacity.

## 10. Một deployment có nhiều replica: tính tổng consumer đúng cách

Giả sử Kubernetes có:

```text
billing-service:
    replicas = 3
    SMLC consumer concurrency per replica = 4
    prefetch per consumer = 10
```

Khi không có giới hạn single-active và tất cả hoạt động bình thường:

```text
Tổng consumer subscriptions ≈ 3 × 4 = 12
Tổng số delivery Unacked có thể lên tới ≈ 12 × 10 = 120
```

Nếu mỗi replica còn mở một **business executor 8 threads** để xử lý task riêng, ứng dụng có tổng **24 worker slots** trên cả ba replica, không phải 12. Nếu listener xử lý inline không delegate, invocation business đồng thời **thường gần số consumer đang hoạt động**, không phải prefetch × consumers.

| Cấu hình | Tổng subscriptions | Business capacity |
| --- | --- | --- |
| 3 replicas × 4 SMLC consumers, inline | 12 | Thường tối đa ~12 listener invocations đồng thời |
| 3 replicas × 4 consumers, mỗi instance pool 2 với gate | 12 | Tối đa 6 task nghiệp vụ theo gate |
| 3 replicas × 1 consumer, mỗi instance async pool 8 với gate | 3 | Tối đa 24 task, nếu prefetch/dispatcher còn khả năng cấp |
| 3 replicas × 4 consumers, prefetch 20 | 12 | **Không có nghĩa 240 threads**; 240 là Unacked capacity xấp xỉ |

Đây là các **cấu hình minh họa**, không phải công thức đảm bảo công suất. Với cùng một queue, consumer cũng tranh các message đầu vào. Nếu queue không đủ backlog, sẽ có nhiều worker nhàn rỗi.

### Số consumer có thể bị giới hạn bởi broker và queue

- Broker có giới hạn connections/channels, queue count và tài nguyên node; nhiều subscription/threads không miễn phí.
- RabbitMQ có cấu hình `consumer_max_per_channel` để giới hạn số consumer một channel có thể đăng ký, nhưng **đó không phải giới hạn số business thread trong JVM**.
- Quorum queue có leader và đặc điểm phân phối trên cụm; nhiều consumer vào một queue không tự nhân bản công suất của một leader hay loại bỏ giới hạn storage/replication.
- Nếu queue bật **Single Active Consumer (SAC)**, chỉ có **một consumer active** tại một thời điểm, các consumer còn lại chờ failover; mở 20 consumer không tạo 20 luồng delivery active cho queue đó.

## 11. Sắp xếp thứ tự, SAC và xử lý đồng thời theo khóa nghiệp vụ

Đa consumer và multi-thread có thể làm **thứ tự hoàn tất** khác thứ tự event được publish/enqueue.

Ví dụ:

```text
Queue: order-1001 version 1 → version 2

Consumer A nhận v1, gọi DB 600 ms.
Consumer B nhận v2, gọi DB 40 ms.

Consumer B có thể commit v2 trước khi A commit v1.
```

Nếu business cần xử lý theo thứ tự cho từng `orderId`, tăng consumer có thể phá giả định nghiệp vụ. Các lựa chọn:

1. Dùng **một consumer, xử lý tuần tự** nếu throughput thấp và cần thứ tự toàn cục đơn giản.
2. Dùng **Single Active Consumer** trên classic/quorum queue, nhưng vẫn phải **tránh chạy business task song song không kiểm soát** phía ứng dụng nếu yêu cầu thứ tự hoàn tất.
3. Partition theo khóa nghiệp vụ (ví dụ tập queue/shard) và serialize xử lý trong từng partition; cần thiết kế routing và ownership rõ.
4. Dùng **version/sequence** trong payload để consumer phát hiện xử lý ngược thứ tự và cập nhật có điều kiện trong DB.
5. Khi có redelivery, bảo toàn idempotency và kiểm tra version.

### 11.1. SAC khác exclusive consumer

- **Exclusive consumer:** với classic queue, một consumer chiếm quyền nhận; application phải tự đảm bảo đăng ký lại khi consumer chết.
- **Single Active Consumer:** nhiều consumer đăng ký, broker chỉ chọn một active và có thể chuyển sang consumer dự phòng khi active không còn; hỗ trợ classic/quorum theo tính năng RabbitMQ.

SAC không phải “có một thread trong cả hệ thống” nếu listener active lại tự delegate nhiều task song song. Nó là giới hạn **consumer được broker cấp delivery**, không phải bộ khóa business process.

## 12. Ack/nack an toàn khi concurrency tăng

### 12.1. Publisher confirm và consumer ACK khác nhau

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer / worker
    P->>R: basic.publish(event)
    R-->>P: Publisher confirm ACK
    R->>C: Deliver to consumer
    C->>C: Validate + idempotency + DB commit
    C->>R: Consumer basic.ack(deliveryTag)
```

Publisher confirm chỉ liên quan broker nhận/ghi nhận publish theo cơ chế confirms; không chứng minh consumer đã xử lý.

Consumer ACK chỉ hợp lệ **sau khi nghiệp vụ được xử lý an toàn** theo hợp đồng. Tăng concurrency mà ack sớm sẽ làm tăng nguy cơ mất nghiệp vụ khi worker crash.

### 12.2. Ack trên cùng channel, không phải cùng OS thread

Trong Java client, delivery tag có phạm vi **channel**. Worker async có thể ack đơn lẻ trên channel nhận theo hướng dẫn client; **không dùng channel khác**.

**Không dùng `basicAck(tag, true)` với nhiều worker hoàn tất out-of-order.** `multiple=true` ack tất cả delivery đến một tag trên channel; có thể vô tình ack message còn đang được task khác xử lý và tạo lỗi double-ack.

Ví dụ:

```text
Channel C nhận delivery tag 10, 11, 12.
Worker cho tag 12 xong đầu tiên.

basicAck(12, true)  → có thể ack cả 10,11,12, dù 10/11 chưa xong.
basicAck(12, false) → chỉ ack tag 12, an toàn hơn.
```

### 12.3. Failure giữa commit và ACK

```text
T1: Consumer xử lý eventId=evt-1001.
T2: Commit DB thành công.
T3: Connection mất trước khi RabbitMQ nhận ACK.
T4: Broker requeue delivery chưa ack.
T5: Consumer khác nhận lại evt-1001.
```

Đây là lý do **idempotent processing** bắt buộc đối với side effect quan trọng. Một cách thường dùng:

- Lưu `eventId` vào bảng processed-events có unique constraint trong cùng DB transaction với thay đổi nghiệp vụ.
- Nếu event đã được xử lý, không thực hiện side effect lần hai; ack delivery mới đúng tag.
- Không lưu delivery tag làm business ID: tag thuộc channel và thay đổi sau reconnect.

### 12.4. Retry và dead-letter dưới tải cao

Tăng số thread cũng làm tăng số lỗi đồng thời khi downstream chết. Nếu mọi worker lập tức `basicNack(requeue=true)`, queue có thể vào **requeue loop**.

Phân loại:

| Lỗi | Phản ứng đề xuất |
| --- | --- |
| Payload/schema không hợp lệ | Reject không requeue; DLX/DLQ nếu đã thiết kế |
| Downstream timeout thoáng qua | Retry có backoff và số lần hữu hạn |
| DB quá tải/connection pool cạn | Giảm concurrency, backpressure và có thể điều chỉnh tốc độ publisher |
| Consumer shutdown khi task đang chạy | Drain có timeout, redelivery và idempotency |
| Message redelivered nhiều lần | Xem poison-message, quorum delivery limit và DLQ |

`basicNack(tag, false, false)` chỉ đưa message qua DLX khi queue được cấu hình thích hợp; nếu không có tuyến DLX, message có thể bị discard. Không sao chép cơ chế nack vào production mà chưa định nghĩa kết quả mong muốn.

## 13. Backpressure thực sự nằm ở đâu?

Một hệ thống có thể có nhiều hàng chờ liên tiếp:

```mermaid
flowchart LR
    Q["RabbitMQ queue<br/>messages_ready"] --> P["Consumer prefetch<br/>Unacked"]
    P --> E["Executor queue<br/>pending tasks"]
    E --> W["Business worker slots"]
    W --> DB["DB / HTTP service<br/>rate & connections"]
```

Nếu business worker chỉ có 4 slot nhưng RabbitMQ cấp trước 200 message và executor queue nhận vô hạn, backlog bị chuyển từ **queue broker** sang **hàng chờ trong JVM**. Điều này không làm tăng throughput, nhưng làm broker nhìn thấy nhiều message Unacked và gây memory pressure phía client.

Để backpressure hữu hiệu:

1. **Giữ business queue nội bộ có giới hạn** (hoặc không dùng queue riêng).
2. Đặt **prefetch phù hợp** với số task thực sự xử lý và mức buffering cho phép.
3. Chọn số consumer sao cho tổng tải không vượt DB/API capacity.
4. Khi quá tải, **đừng ack trước** và đừng requeue nóng liên tục.
5. Sử dụng timeout, circuit breaker, rate limiter và retry có backoff.
6. Quan sát đồng thời broker backlog, Unacked, task queue depth, active worker count và downstream latency.

### 13.1. Một quy tắc bắt đầu hữu ích

Với listener inline, hãy thử cấu hình ban đầu:

```text
consumers per replica = min(số tác vụ nghiệp vụ đồng thời cho phép,
                            giới hạn tài nguyên / số replicas)

prefetch per consumer = nhỏ, hữu hạn (ví dụ 4–16)
```

Đây chỉ là **điểm bắt đầu để đo**, không phải quy tắc RabbitMQ. Nếu message rất lớn hoặc business task rất chậm, nên giảm prefetch. Nếu message nhỏ và xử lý cực nhanh, có thể tăng dần.

Với mô hình delegate sang async worker pool, prefetch nên được cân nhắc theo **tổng capacity của worker + buffer có giới hạn**. Việc tổng consumer × prefetch vượt xa task capacity không tự làm xử lý nhanh hơn.

## 14. Quan sát và benchmark đúng thông số

Để biết đã tăng concurrency hiệu quả chưa, không chỉ đếm thread hay số consumer. Hãy đo ít nhất:

| Metric | Cần trả lời câu hỏi gì? |
| --- | --- |
| `messages_ready` | Queue đang tích backlog chưa được deliver? |
| `messages_unacknowledged` | Có bao nhiêu delivery đang giữ, chờ ack? |
| Consumer count | Broker đang có bao nhiêu subscription? |
| Consumer active flag | Với SAC, consumer nào thực sự active? |
| Delivery/ack rates | Throughput thực tế có tăng sau khi tune? |
| Redelivery/requeue rate | Tăng concurrency có khiến lỗi/retry loop nhiều hơn? |
| Business active workers | Có bao nhiêu task nghiệp vụ đang chạy thật? |
| Executor queue depth | Công việc đang dồn trong JVM hay ở broker? |
| DB pool utilization/wait time | Downstream có trở thành điểm nghẽn? |
| HTTP latency / timeout | Có đang làm nghẽn dịch vụ phụ thuộc? |
| CPU, heap, GC, threads | Tăng thread có tạo pressure client? |
| Broker memory/disk alarms | Resource alarms có đang chặn publish/delivery? |
| p95/p99 end-to-end latency | Event đến muộn dù ack rate cao? |

Ví dụ lệnh CLI khi có quyền quản trị:

```bash
# Thống kê Ready, Unacked, consumers của các queue trong vhost /.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Danh sách consumer đã đăng ký.
rabbitmqctl list_consumers -p /

# Kết nối và channel đang hoạt động.
rabbitmqctl list_connections name user vhost channels state
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Tên field được hỗ trợ có thể khác giữa các phiên bản RabbitMQ; dùng `rabbitmqctl help` và Management UI/Prometheus tương ứng nếu cần điều chỉnh. Metrics của broker có thể không thể hiện số business threads đang chạy: hãy **instrument ứng dụng** để đo active workers, executor queue và thời gian xử lý.

### 14.1. Quy trình thử tải có kiểm soát

1. Dựng queue test đúng loại (classic/quorum), kích thước message và lỗi giả lập.
2. Cố định tốc độ publisher, kích thước event, số replicas và downstream capacity.
3. Chạy baseline với ví dụ 1 replica, 2 consumers, prefetch 4.
4. Đo throughput, latency, Ready/Unacked, CPU/heap, worker slots và DB wait.
5. Tăng **một biến mỗi lần**: consumer count hoặc prefetch hoặc business pool.
6. Chạy đủ lâu để thấy backlog và GC, không chỉ đo vài giây đầu.
7. Tạo lỗi giả lập: DB chậm, mất connection, kill một replica, redelivery.
8. So sánh kết quả; giữ mức cấu hình nhỏ nhất thỏa SLA và có headroom.

**Không chạy benchmark phá tải trên cluster đang phục vụ sản xuất**. Khi đánh giá quorum queue, cần xét replication, disk và failover cùng với broker node health.

## 15. Những lỗi thiết kế thường gặp

| Tình huống | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “8 consumer = 8 Java threads” | Java client/DMLC có executor dispatch; SMLC mới có dedicated thread theo consumer | Đo theo loại client/container và thread dump |
| “Prefetch 50 = 50 business threads” | Prefetch giới hạn delivery chưa ack, không sinh thread | Giới hạn worker pool riêng |
| “Tăng threads là tăng throughput” | DB/API hoặc CPU có thể đã bão hòa | Đo downstream, rate limit và SLA |
| 20 consumers trên một channel và callback chậm | Cùng channel dispatch theo thứ tự, callback chậm có thể ảnh hưởng callback khác | Một consumer/channel khi cần concurrency độc lập |
| Chia sẻ một channel cho nhiều thread publish | Nguy cơ interleaving và lỗi confirms | Channel riêng/pool được quản lý |
| `basicAck(tag, true)` từ worker async hoàn tất không theo thứ tự | Ack nhiều delivery chưa xử lý, double-ack | Dùng `multiple=false`, đúng channel/tag |
| `newFixedThreadPool` với queue nội bộ vô hạn | Công việc dồn trong JVM, OOM/latency | Semaphore/bounded executor và prefetch hữu hạn |
| SMLC listener trả về ngay sau `runAsync` | Container có thể ack trước khi task thật hoàn tất | Synchronous processing hoặc async API/manual ack có quản lý |
| Sử dụng `concurrency="2-8"` cho DMLC | DMLC dùng `consumersPerQueue` là số nguyên | Phân biệt DMLC/SMLC |
| 10 pods × 8 consumers nhưng DB chỉ chịu 16 tác vụ đồng thời | Tổng tải vượt downstream | Gate global/rate limit và giảm concurrency |
| SAC bật mà mong 10 consumer xử lý cùng lúc | Chỉ có một active consumer nhận delivery | Chọn SAC cho thứ tự/failover, không để scale song song |
| Requeue mãi khi DB chết | Redelivery loop và tải khuếch đại | Backoff, retry có giới hạn, DLQ và circuit breaker |
| Không idempotency | Crash giữa DB commit và ack gây xử lý trùng | Dedupe bằng event ID/unique constraint |
| Tạo thêm queue cho mỗi business thread | Tăng topology/chi phí mà không cần | Dùng shared work queue và competing consumers |
| Chỉ đo `consumers`, không đo `Unacked`/worker depth | Không thấy backlog chuyển vào JVM | Quan sát broker lẫn ứng dụng |

## 16. Bài tập thực hành và đáp án

**Câu 1 — Prefetch và thread.** Một app có 3 AMQP consumers, mỗi consumer prefetch 10, business pool tối đa 4 task. Có chắc 30 task nghiệp vụ chạy đồng thời không?

**Đáp án:** Không. Tối đa xấp xỉ **30 delivery Unacked** có thể được broker cấp, nhưng pool chỉ có 4 worker slots nếu mọi tác vụ đều đi qua gate đó. Các delivery còn lại có thể nằm chờ và tăng latency.

**Câu 2 — Nhiều replicas.** Có 5 Billing pods, mỗi pod 2 consumers với prefetch 8. Tổng subscription và số Unacked tiềm năng là bao nhiêu?

**Đáp án:** **10 subscriptions** và tối đa xấp xỉ **80 delivery Unacked** khi đủ backlog, các consumer đều hoạt động và không có giới hạn khác. Không có nghĩa 80 threads.

**Câu 3 — Spring container.** `@RabbitListener(concurrency="3-6")` chạy trên SMLC có ý nghĩa gì?

**Đáp án:** SMLC có thể bắt đầu 3 consumers và tăng tới 6 theo cơ chế scaling cấu hình. Prefetch vẫn là số delivery chưa ack **mỗi consumer**.

**Câu 4 — DMLC khác gì?** Với DMLC nghe hai queue và `consumersPerQueue=3`, có thể có bao nhiêu subscriptions?

**Đáp án:** **6 subscriptions** trên container, vì 3 cho mỗi queue. Không suy ra sáu dedicated listener threads; client dispatch executor có thể chia sẻ thread.

**Câu 5 — Tài nguyên downstream.** Worker có 20 consumer nhưng DB chỉ có thể xử lý bền vững 6 query/transaction đồng thời. Tăng lên 40 consumer có chắc giảm backlog?

**Đáp án:** Không. Có thể tăng số thread chờ DB, timeout và redelivery. Nên tune theo DB pool/throughput, tối ưu nghiệp vụ hoặc mở rộng DB có kế hoạch.

**Câu 6 — Ack sau xử lý không theo thứ tự.** Channel nhận tags 5, 6, 7. Task tag 7 hoàn thành trước. Có nên `basicAck(7, true)`?

**Đáp án:** Không. Nó có thể ack cả 5 và 6 dù hai task chưa hoàn thành. Chỉ ack `basicAck(7, false)` trên chính channel đó.

**Câu 7 — Vấn đề async.** SMLC listener nhận message, gọi `CompletableFuture.runAsync(...)` rồi return ngay; container đang dùng `AcknowledgeMode.AUTO`. Có rủi ro nào?

**Đáp án:** Container có thể coi listener đã hoàn tất và ack trước khi task bất đồng bộ commit. Hãy dùng cơ chế async return được framework hỗ trợ đúng cách hoặc thiết kế manual ack với lifecycle và error handling; không fire-and-forget.

**Câu 8 — Single Active Consumer.** Queue bật SAC với 5 consumer đăng ký. Khi consumer active mất, điều gì xảy ra?

**Đáp án:** Broker có thể chọn consumer khác làm active để tiếp tục nhận delivery; không có năm consumer cùng nhận song song. Các message Unacked của connection cũ có thể được giao lại, cần idempotency.

**Câu 9 — Queue đầy Ready.** Broker báo `messages_ready` tăng, nhưng app `activeWorkers=4/4` và `dbWaitP95` cao. Nên tăng consumer trước không?

**Đáp án:** Thường không. Điểm nghẽn nằm ở business pool/DB. Đo và giải quyết upstream/downstream, giảm tốc độ nhận hoặc nâng DB capacity; tăng consumer có thể làm tình hình xấu hơn.

**Câu 10 — Nhiều consumer một channel.** Java client có 4 consumers trên cùng một channel, một callback mất 2 giây. Callback khác có thể bị ảnh hưởng không?

**Đáp án:** Có. Callback deliveries cùng channel được dispatch giữ thứ tự; callback lâu có thể chặn tiến trình dispatch callback trên channel đó. Tách channel nếu cần độc lập.

**Câu 11 — Nhiều thread nhưng không giới hạn task.** Một consumer dùng `Executors.newFixedThreadPool(8)` rồi submit vô hạn, prefetch rất lớn. Rủi ro?

**Đáp án:** Hàng đợi executor có thể phình to, message nằm lâu trong JVM, tăng Unacked, OOM và redelivery lớn sau crash. Cần bounded task acceptance, prefetch hữu hạn và quan sát.

**Câu 12 — Không chắc chắn khi ack.** DB commit thành công, worker gọi ACK nhưng network mất trước khi broker nhận. Nên làm gì?

**Đáp án:** Chấp nhận có khả năng redelivery và **idempotent processing** theo event ID. Đừng dùng delivery tag cũ ở channel mới; xử lý delivery mới với tag mới.

**Câu 13 — P99 latency.** Throughput tăng sau khi nâng từ 2 lên 10 consumer, nhưng p99 end-to-end latency cũng tăng mạnh. Có thể do đâu?

**Đáp án:** Downstream contention, queueing nội bộ, message bị giữ Unacked lâu, thread scheduling, GC, retry hoặc resource alarms. Cần xem p95/p99 DB/API, executor queue depth và Unacked trước khi tăng thêm.

**Câu 14 — QoS.** Gọi `basicQos(1)` rồi dùng vòng lặp `basicGet(queue,false)` nhiều lần không ack. Số message nhận có bị chặn ở 1 không?

**Đáp án:** Không theo cơ chế prefetch. RabbitMQ không áp prefetch cho `basic.get`; client phải tự giới hạn inflight. Prefetch phát huy tác dụng với consumer subscription.

## 17. Checklist cấu hình consumer an toàn

- **Đã định nghĩa rõ** số connection, channel, consumer subscriptions, client dispatch threads và business worker slots?
- **Đã biết loại Spring container**: SMLC hay DMLC, và đúng thuộc tính concurrency?
- **Đã tính tổng consumer trên toàn deployment**, không chỉ một pod?
- **Đã xác định throughput/SLA và bottleneck**: CPU, DB, HTTP, broker?
- **Đã chọn prefetch hữu hạn** theo kích thước message, độ dài nghiệp vụ và giới hạn RAM?
- **Có bounded executor/semaphore** nếu listener delegate sang nhiều business tasks?
- **Đã tránh chia sẻ channel để publish đồng thời** và tránh ack `multiple=true` từ async workers?
- **Có manual ack hoặc Spring AUTO hợp lệ**, đảm bảo xử lý nghiệp vụ trước ACK?
- **Có idempotency** và chiến lược xử lý redelivery, retry hữu hạn, DLX/DLQ?
- **Có bảo đảm thứ tự** theo business key nếu cần; SAC/serialization/versioning được đánh giá?
- **Đã cấu hình thread/connection pools thực tế** đáp ứng mức consumer đã chọn?
- **Đã đo Ready/Unacked và activeWorkers**, executor queue depth, DB wait, errors và p99 latency?
- **Đã kiểm thử reconnect/shutdown** để hiểu các task đang chạy và message Unacked sẽ ra sao?
- **Đã rà soát bảo mật, vhost và permissions**, không mở rộng quyền chỉ để tăng consumer?
- **Đã hiểu quorum queue/cluster/resource alarms**, không coi số consumer là bảo đảm độ tin cậy?

## 18. Tổng kết

**Số AMQP consumer không phải số luồng nghiệp vụ.** Consumer quyết định nơi RabbitMQ giao delivery, Java client/Spring AMQP quyết định cách callback được dispatch, còn ứng dụng quyết định mức độ thực thi song song của nghiệp vụ và sức chịu tải của downstream.

Các nguyên tắc nhớ nhanh:

1. **Phân biệt consumer, callback thread, business worker, channel và prefetch.**
2. **Tính công suất từ throughput × thời gian xử lý**, rồi giới hạn bởi database/API/CPU, không chỉ tăng số consumer.
3. **Prefetch giới hạn message Unacked, không tạo thêm threads**; cần bounded executor nếu delegate business task.
4. **SMLC và DMLC có mô hình thread khác nhau**: SMLC dùng thread consumer chuyên dụng, DMLC invoke listener trên Java client dispatch threads.
5. **Ack theo đúng channel/tag và sau commit; không dùng multiple ACK khi worker hoàn tất out-of-order.**
6. **Thứ tự, idempotency, retry/DLQ và graceful shutdown** là bắt buộc khi mở rộng concurrency cho nghiệp vụ quan trọng.

Tuning consumer chỉ là một phần của hệ thống RabbitMQ đáng tin cậy. Nó phải phối hợp với topology exchange–binding–queue, publisher confirms, consumer acknowledgements, quorum queue, backpressure, bảo mật và quan sát cụm.

### Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide: Consumer Dispatch, Thread Safety](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers: Single Active Consumer, Priorities, Limits](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Channels and Resource Usage](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
