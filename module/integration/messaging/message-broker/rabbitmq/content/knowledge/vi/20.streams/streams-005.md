# Đọc qua AMQP 0-9-1 và qua RabbitMQ Stream Protocol

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vì sao cùng một RabbitMQ Stream có thể được đọc bằng client AMQP 0-9-1 hoặc client RabbitMQ Stream Protocol.
- Cấu hình consumer AMQP 0-9-1 với `basic.consume`, `basic.qos`, `basic.ack` và tham số `x-stream-offset`.
- Dùng Java Stream Client đọc từ `first`, `next` hoặc một offset cụ thể; hiểu vai trò của offset tracking khi khởi động lại.
- Chọn giao thức phù hợp với yêu cầu tích hợp, replay, throughput và vận hành.

Trong module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, phần **Streams** mở rộng mô hình exchange–queue–binding đã học: thay vì coi thông điệp là công việc sẽ bị lấy khỏi hàng đợi sau khi xử lý, hãy coi stream là một **nhật ký ghi nối tiếp (append-only log)**, nơi nhiều ứng dụng có thể đọc lại dữ liệu độc lập.

## 1. Hai đường đọc trên cùng một stream

Giả sử dịch vụ đặt hàng ghi các sự kiện `OrderCreated` vào stream `orders.events`. Dịch vụ phân tích muốn đọc lại toàn bộ sự kiện để dựng báo cáo; dịch vụ cảnh báo chỉ quan tâm dữ liệu phát sinh từ thời điểm nó bắt đầu chạy.

`orders.events` vẫn là **một** tài nguyên trên RabbitMQ. Có hai cách truy cập chính trong bài:

1. **AMQP 0-9-1:** stream được khai báo dưới dạng queue có `x-queue-type=stream`. Consumer sử dụng API `basicConsume` quen thuộc và truyền tham số vị trí bắt đầu đọc.
2. **RabbitMQ Stream Protocol:** client kết nối đến cổng stream riêng, dùng API chuyên dụng để subscribe, lựa chọn offset, lưu tiến độ và tận dụng việc truyền dữ liệu theo chunk.

~~~mermaid
flowchart LR
    P["Producer / Exchange"] --> S[("RabbitMQ Stream\norders.events")]
    S --> A["AMQP 0-9-1 consumer\ncổng 5672\nbasic.consume"]
    S --> B["Stream Protocol consumer\ncổng 5552\nStream Java Client"]
    A --> X["Ứng dụng tích hợp hiện có"]
    B --> Y["Ứng dụng replay / phân tích"]
~~~

Đọc một message **không xóa** message khỏi stream. Dữ liệu chỉ bị loại khỏi nhật ký theo cấu hình **retention** (chẳng hạn `x-max-age`, `x-max-length-bytes`), hoặc khi xóa stream. Do đó hai consumer có thể đọc cùng một sự kiện mà không “tranh” nhau lấy message như mô hình work queue thông thường.

### So sánh nhanh

| Khía cạnh | AMQP 0-9-1 | RabbitMQ Stream Protocol |
| --- | --- | --- |
| Kết nối mặc định | TCP `5672`; TLS thường `5671` | TCP `5552`; TLS thường `5551` nếu cấu hình |
| Client Java | `com.rabbitmq:amqp-client` | `com.rabbitmq:stream-client` |
| Cách mở luồng đọc | `channel.basicConsume(queue, ...)` | `environment.consumerBuilder().stream(...)` |
| Chọn điểm bắt đầu | Consumer argument `x-stream-offset` | `OffsetSpecification` |
| Điều tiết lượng dữ liệu | `basicQos` + `basicAck`, tính theo message | Credit theo **chunk**, thường do stream client quản lý |
| Lưu vị trí để khôi phục | Ứng dụng tự lưu checkpoint ở nơi khác | Hỗ trợ offset tracking trên broker hoặc lưu ở nơi khác |
| Tính năng chuyên biệt | Truy cập stream qua API AMQP sẵn có | Hỗ trợ thêm deduplication producer, stream-specific API, super stream |
| Phù hợp nhất | Tận dụng ứng dụng AMQP hiện có, tải vừa phải | Replay quy mô lớn, throughput cao, đọc nhiều dữ liệu |

**Lưu ý:** đây là sự khác biệt giữa **giao thức truy cập**, không phải hai kiểu lưu trữ. Khi producer gửi thông điệp qua AMQP 0-9-1, RabbitMQ chuyển đổi nội dung sang định dạng lưu trữ AMQP 1.0 bên trong stream; client Stream Protocol vẫn có thể đọc body của message đó. Một số kiểu header AMQP phức tạp như bảng lồng nhau có hạn chế khi chuyển đổi, vì vậy ví dụ dùng body UTF-8 đơn giản.

## 2. Chuẩn bị môi trường thử nghiệm

Điều kiện thực hành:

- RabbitMQ đang hoạt động trên `localhost`; kết nối AMQP 0-9-1 qua `5672`.
- Để dùng **Stream Protocol**, kích hoạt plugin `rabbitmq_stream` và mở cổng `5552`. Tạo/đọc stream qua AMQP 0-9-1 không cần mở cổng này.
- JDK 17 trở lên và dự án Maven/Gradle có hai thư viện `com.rabbitmq:amqp-client`, `com.rabbitmq:stream-client` ở phiên bản tương thích với RabbitMQ đang dùng.
- Tài khoản có quyền `configure`, `write`, `read` trên vhost chứa stream. Tài khoản mặc định `guest/guest` chỉ dùng cho môi trường phát triển cục bộ.

Nếu chạy RabbitMQ trực tiếp trên máy:

~~~bash
rabbitmq-plugins enable rabbitmq_stream
~~~

Nếu chạy bằng Docker, thực hiện lệnh trên **trong container**, đồng thời publish cả hai cổng `5672` và `5552`. Trong môi trường cluster hoặc Docker có proxy/NAT, chú ý `stream.advertised_host` và `stream.advertised_port`: stream client dùng thông tin topology broker trả về để kết nối đến node chứa bản sao stream; địa chỉ được quảng bá phải truy cập được từ ứng dụng.

Để so sánh hai đoạn Java dưới đây, dùng cùng tên stream mới, ví dụ `orders.events.lab001`. Chạy **chương trình AMQP trước** để tạo stream và ghi ba message; sau đó chạy chương trình Stream Protocol để đọc lại chúng.

## 3. Đọc qua AMQP 0-9-1

### 3.1. Khai báo stream bằng API queue

Khi gọi `queueDeclare`, đặt:

- `x-queue-type = stream`: xác định loại queue.
- `durable = true`; `exclusive = false`; `autoDelete = false`: stream có tính bền vững, không phải queue độc quyền hoặc tạm thời.
- `x-max-age = 1h`: giữ dữ liệu theo tuổi tối đa một giờ để bài lab không tích lũy dữ liệu vô hạn. Việc dọn dữ liệu diễn ra theo segment và không nhất thiết đúng đến từng message hoặc giây.

Stream vẫn có thể bind vào exchange. Để đơn giản, bài lab gửi qua **default exchange** (tên `""`) với routing key bằng tên stream; RabbitMQ định tuyến đến stream đã khai báo.

### 3.2. Ví dụ Java đầy đủ: gửi dữ liệu và đọc lại

Tạo lớp `AmqpStreamReadDemo.java` trong dự án có phụ thuộc `amqp-client`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AmqpStreamReadDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab001";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                stream,
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-age", "1h"
                )
            );

            // Dữ liệu mẫu: stream luôn được append, không bị consume làm rỗng.
            channel.confirmSelect();
            for (int i = 1; i <= 3; i++) {
                byte[] body = ("OrderCreated#" + i)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    "", stream, MessageProperties.PERSISTENT_TEXT_PLAIN, body
                );
            }
            channel.waitForConfirmsOrDie(10_000);

            // Stream cần prefetch > 0 và acknowledgement thủ công.
            channel.basicQos(100);
            CountDownLatch readThree = new CountDownLatch(3);

            String consumerTag = channel.basicConsume(
                stream,
                false, // autoAck = false
                Map.of("x-stream-offset", "first"),
                (String tag, Delivery delivery) -> {
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    System.out.println("AMQP đọc: " + body);

                    // Ack để trả credit sau khi xử lý thành công.
                    channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false
                    );
                    readThree.countDown();
                },
                tag -> { }
            );

            if (!readThree.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Chưa đọc đủ 3 message");
            }
            channel.basicCancel(consumerTag);
        }
    }
}
~~~

Kết quả minh họa khi stream **mới và rỗng trước khi chạy**:

~~~text
AMQP đọc: OrderCreated#1
AMQP đọc: OrderCreated#2
AMQP đọc: OrderCreated#3
~~~

Điểm mấu chốt của ví dụ:

1. `queueDeclare(..., Map.of("x-queue-type", "stream", ...))` tạo stream. Nếu dùng lại tên queue có loại hoặc tham số khai báo không tương thích, RabbitMQ trả lỗi thay vì tự đổi queue sang stream.
2. `confirmSelect` và `waitForConfirmsOrDie` xác nhận các lần publish đã được broker phản hồi; không nên kết luận đã ghi thành công chỉ vì `basicPublish` trả về.
3. `basicConsume` là **subscription liên tục**, không phải yêu cầu lấy một message đơn lẻ.
4. `basicQos(100)` giới hạn số message chưa ack; `autoAck=false` cùng `basicAck` là cách sử dụng đúng cho stream qua AMQP 0-9-1.
5. `basicAck` giải phóng credit nhận dữ liệu, **không xóa message khỏi stream** và **không tự lưu checkpoint bền vững** để lần chạy sau tiếp tục.

Nếu chạy lại với cùng tên stream và `first`, ứng dụng sẽ **đọc lại message cũ trước**. Mỗi lần chạy chương trình còn ghi thêm ba sự kiện mới. Để lab dễ đối chiếu, đổi đối số tên stream mỗi lượt, ví dụ `orders.events.lab002`.

### 3.3. Chọn điểm bắt đầu bằng `x-stream-offset`

Đây là **consumer argument**, truyền lúc gọi `basicConsume`; không phải queue argument và không làm thay đổi vị trí của những consumer khác.

| Giá trị | Ý nghĩa khi consumer đăng ký |
| --- | --- |
| `"first"` | Đọc từ message đầu tiên **còn được giữ lại** theo retention. |
| `"last"` | Đọc từ **chunk cuối** đã ghi. Có thể nhận nhiều message cũ trong chunk đó; không đồng nghĩa “chỉ message cuối cùng”. |
| `"next"` hoặc bỏ trống | Chỉ đọc message mới được append **sau** khi subscription bắt đầu. |
| Số offset, ví dụ `5000L` | Bắt đầu từ offset được yêu cầu, được điều chỉnh vào biên dữ liệu hiện còn nếu nằm ngoài khoảng. |
| `java.util.Date` | Bắt đầu gần thời điểm broker nhận message; độ chính xác tìm theo chunk và timestamp giao thức AMQP 0-9-1 ở mức giây. |
| Khoảng thời gian, ví dụ `"10m"` | Bắt đầu từ dữ liệu tương ứng với thời điểm cách hiện tại khoảng mười phút. |

Ví dụ thay một đối số trong `basicConsume`:

~~~java
Map.of("x-stream-offset", "next") // chỉ chờ sự kiện mới
Map.of("x-stream-offset", 120L)   // đọc từ offset 120, nếu còn giữ
Map.of("x-stream-offset", new java.util.Date(
    System.currentTimeMillis() - 3_600_000
))                                 // khoảng 1 giờ trước
~~~

**Phân biệt offset với delivery tag:** offset là vị trí **trong stream**; delivery tag là số thứ tự delivery **trên AMQP channel** dùng để ack. Không lấy `delivery.getEnvelope().getDeliveryTag()` làm offset để lưu checkpoint. Muốn resume bền vững với AMQP 0-9-1, ứng dụng cần lưu offset hợp lệ cùng tiến độ xử lý trong kho lưu trữ riêng và dùng lại `x-stream-offset` khi đăng ký.

## 4. Đọc bằng RabbitMQ Stream Protocol

### 4.1. Cơ chế khác gì AMQP 0-9-1?

Stream Protocol là giao thức nhị phân chuyên dụng đi qua plugin `rabbitmq_stream`. Client có thể tìm topology stream rồi kết nối đến node phù hợp; consumer nhận dữ liệu dưới dạng **chunk**. Cơ chế credit của giao thức tính theo chunk, còn Java Stream Client quản lý phần lớn việc cấp credit cho ứng dụng.

Vì vậy không dùng `basicConsume`, `basicQos` hay `basicAck` trong đoạn mã Stream Client. Thay vào đó, chọn `OffsetSpecification` và xử lý message qua `messageHandler`. Cơ chế lưu vị trí đọc (`storeOffset`) là một tính năng khác với acknowledgement trên AMQP.

### 4.2. Ví dụ Java: đọc lại ba message AMQP đã ghi

Tạo lớp `NativeStreamReadDemo.java` trong dự án có phụ thuộc `stream-client`. Trước đó phải chạy `AmqpStreamReadDemo` với cùng tên stream:

~~~java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class NativeStreamReadDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab001";
        CountDownLatch readThree = new CountDownLatch(3);

        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            Consumer consumer = environment.consumerBuilder()
                .stream(stream)
                .offset(OffsetSpecification.first())
                .messageHandler((context, message) -> {
                    String body = new String(
                        message.getBodyAsBinary(), StandardCharsets.UTF_8
                    );
                    System.out.printf(
                        "Stream Protocol offset=%d, body=%s%n",
                        context.offset(), body
                    );
                    readThree.countDown();
                })
                .build();

            try {
                if (!readThree.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Chưa đọc đủ 3 message");
                }
            } finally {
                consumer.close();
            }
        }
    }
}
~~~

Với stream mới được tạo bởi ví dụ AMQP, kết quả điển hình:

~~~text
Stream Protocol offset=0, body=OrderCreated#1
Stream Protocol offset=1, body=OrderCreated#2
Stream Protocol offset=2, body=OrderCreated#3
~~~

Ở ví dụ này, consumer native nhận lại **chính ba message đã được consumer AMQP đọc và ack**. Điều đó chứng minh đọc stream là **non-destructive**. Offset bắt đầu từ 0 ở stream mới trong ví dụ; trong hệ thống thật offset có thể không liên tiếp hoặc không còn bắt đầu từ 0 do retention và các chi tiết lưu trữ.

### 4.3. Chọn offset bằng Stream Client

Thay giá trị `.offset(...)` trong builder:

~~~java
.offset(OffsetSpecification.first())       // dữ liệu đầu tiên còn giữ
.offset(OffsetSpecification.last())        // bắt đầu ở chunk cuối
.offset(OffsetSpecification.next())        // chỉ dữ liệu mới
.offset(OffsetSpecification.offset(120L))  // từ offset được chọn
~~~

Ví dụ cho nghiệp vụ:

- **Dựng lại báo cáo tháng:** dùng `first()` hoặc offset tại mốc cần xử lý; chú ý retention có thể đã xóa phần dữ liệu cũ.
- **Theo dõi cảnh báo mới:** dùng `next()` để tránh xử lý lịch sử.
- **Khôi phục worker đang xử lý dở:** nạp offset từ checkpoint và đọc tiếp theo chính sách xử lý, thay vì mặc định `first()` mỗi lần.

### 4.4. Lưu vị trí đọc (offset tracking) để resume

Stream Protocol hỗ trợ lưu offset trên broker theo **tên consumer**. Cấu hình minh họa (phần builder, giả sử đã có `environment`, `stream` và hàm xử lý nghiệp vụ `process`):

~~~java
Consumer consumer = environment.consumerBuilder()
    .stream(stream)
    .name("billing-projection") // tên ổn định giữa các lần khởi động
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        process(message);     // chỉ lưu sau khi xử lý thành công
        context.storeOffset();
    })
    .build();
~~~

Trong ứng dụng thực tế, **không nên ghi checkpoint sau từng message** nếu không cần thiết; thường ghi theo lô hoặc theo thời gian để giảm chi phí I/O. Với consumer có tên và offset đã lưu, Java Stream Client có thể đọc lại checkpoint đó lúc tái kết nối/khởi động, ưu tiên vị trí đã lưu hơn `first()`. Tùy mô hình xử lý, lưu offset trong cùng giao dịch với kết quả nghiệp vụ ở database có thể bảo đảm khôi phục chặt chẽ hơn.

**Cảnh báo đúng/sai:** lưu offset quá sớm (trước khi ghi DB hoàn tất) có thể bỏ sót công việc khi crash. Nếu xử lý DB thành công nhưng crash trước khi lưu offset thì lần chạy sau có thể gặp lại message. Vì vậy consumer phải **idempotent** (ví dụ dùng `eventId` và unique constraint để chống ghi trùng); offset tracking đơn thuần không biến toàn bộ hệ thống thành exactly-once.

## 5. Các điểm dễ nhầm khi so sánh hai cách đọc

### 5.1. ACK, offset và retention là ba khái niệm riêng

| Thao tác | Tác động | Không có tác động |
| --- | --- | --- |
| AMQP `basicAck(deliveryTag, false)` | Cho broker biết delivery đã xử lý, trả credit theo prefetch | Không xóa sự kiện khỏi stream, không tự lưu offset khôi phục |
| Stream Client `context.storeOffset()` | Lưu vị trí đọc của named consumer theo cơ chế tracking | Không xóa message; không thay thế giao dịch nghiệp vụ |
| Retention `x-max-age` / `x-max-length-bytes` | Loại các segment dữ liệu cũ theo giới hạn | Không phụ thuộc việc consumer đã ack hoặc checkpoint xong |

Ví dụ: một consumer chậm 2 giờ trong khi stream chỉ giữ dữ liệu 1 giờ có thể mất khả năng đọc lại phần đã hết hạn. Chọn retention dựa trên **độ trễ lớn nhất cần phục hồi**, dung lượng dữ liệu và ngân sách đĩa; giám sát tốc độ tăng dung lượng, thời gian giữ dữ liệu thực tế và lag của consumer.

### 5.2. Không áp dụng máy móc hành vi của classic/quorum queue

- Stream luôn durable và không hỗ trợ exclusive/auto-delete như queue tạm thời.
- Stream không có message priority hay dead-letter exchange của queue thông thường. Khi xử lý thất bại, nên thiết kế retry, lưu lỗi và vị trí xử lý ở tầng ứng dụng; không giả định `basicNack(requeue=true)` tạo vòng retry giống classic queue.
- Với AMQP 0-9-1, stream yêu cầu prefetch dương và ack thủ công. Global QoS (`basicQos(..., true)`) không được hỗ trợ cho stream; hãy dùng prefetch theo consumer.
- `last` thường là **chunk cuối**, không phải đúng một message cuối. Nếu cần ranh giới sự kiện chính xác, hãy dùng offset hoặc checkpoint cụ thể.
- Tạo tên stream mới khi lặp lại bài lab; `first` cố ý đọc toàn bộ lịch sử còn giữ nên có thể hiển thị nhiều message hơn dự đoán.

### 5.3. Chọn giao thức theo bài toán

**Tiếp tục dùng AMQP 0-9-1** khi hệ thống Java/Spring AMQP đã tích hợp RabbitMQ, cần đưa thêm stream vào pipeline và lưu lượng đọc vừa phải; chấp nhận tự quản lý checkpoint và các hạn chế của AMQP adapter.

**Ưu tiên Stream Protocol** khi cần replay khối lượng lớn, nhiều subscriber độc lập, thông lượng cao, offset tracking trên broker, producer deduplication hoặc super streams. Trong cluster, kiểm tra khả năng kết nối tới địa chỉ node do broker quảng bá và cấu hình TLS/ACL tương ứng. Với Spring, có thể dùng API RabbitMQ Stream Java Client hoặc phần tích hợp stream thích hợp thay cho giả định một `@RabbitListener` trên queue thường hỗ trợ mọi tính năng stream.

## 6. Bài thực hành tự kiểm tra

1. Bật plugin stream, mở cổng `5552`, tạo dự án Java có hai dependency nói trên.
2. Chạy `AmqpStreamReadDemo` với tên mới `orders.events.lab001`. Xác nhận ba message được gửi thành công và được đọc/ack qua AMQP.
3. Chạy `NativeStreamReadDemo` với **chính tên đó**. Xác nhận lại ba nội dung `OrderCreated#1..3` và quan sát các offset.
4. Chạy lại `NativeStreamReadDemo` với `OffsetSpecification.next()`: ứng dụng sẽ chờ vì chưa có message mới; đồng thời chạy lại producer AMQP để tạo dữ liệu mới và kiểm tra chỉ các message mới được nhận. Khi chạy với `next()` mà không có producer, timeout của ví dụ là kết quả dự kiến.
5. Thử `OffsetSpecification.offset(1L)`: consumer bắt đầu tại sự kiện thứ hai của stream mới. Sau đó thử `first()` để chứng minh các message cũ vẫn còn cho đến khi retention xóa.
6. Nâng cấp ví dụ native thành consumer có tên, lưu offset **sau** khi xử lý; tắt và chạy lại để so sánh điểm bắt đầu đọc với một consumer chưa từng lưu offset.

**Tiêu chí hoàn thành:** giải thích được vì sao hai reader cùng nhận một message, vì sao AMQP ack không xóa dữ liệu, điểm khác nhau giữa `first`/`last`/`next`, và khi nào phải tự quản lý checkpoint.

## 7. Chẩn đoán sự cố thường gặp

| Triệu chứng | Kiểm tra và cách xử lý |
| --- | --- |
| AMQP báo lỗi khi khai báo stream | Kiểm tra `x-queue-type=stream`, `durable=true`, `exclusive=false`, `autoDelete=false`; tên đã tồn tại với kiểu/arguments khác hay chưa. |
| AMQP consumer không nhận dữ liệu cũ | Có đang bỏ `x-stream-offset` (mặc định giống `next`) hay đã hết retention không? Thử `first` với stream mới có dữ liệu. |
| AMQP consumer đứng lại sau một số delivery | Kiểm tra `basicQos`, `autoAck=false` và callback có thực hiện `basicAck` sau xử lý thành công hay không. |
| Native client không kết nối cổng `5552` | Kiểm tra `rabbitmq_stream` đã enable, cổng có mở, host/credentials/vhost/ACL và địa chỉ quảng bá có truy cập được. |
| Native consumer khởi động lại mà không đọc từ `first` | Kiểm tra có cấu hình `.name(...)` và offset tracking từ lần chạy trước hay không: checkpoint đã lưu có thể được ưu tiên. |
| Thấy message trùng sau khởi động lại | Kiểm tra thời điểm lưu offset so với ghi kết quả nghiệp vụ; áp dụng idempotency và checkpoint sau khi xử lý. |
| Dữ liệu không còn để replay | Kiểm tra retention, kích thước segment, độ trễ consumer và dung lượng lưu trữ. |

## Tài liệu tham khảo

- [RabbitMQ Streams — khái niệm, AMQP 0-9-1 và retention](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ Stream Plugin — cổng, credit flow và topology](https://www.rabbitmq.com/docs/stream)
- [RabbitMQ Core vs Stream Plugin — ma trận tính năng và khả năng đọc chung](https://www.rabbitmq.com/docs/stream-core-plugin-comparison)
- [Java Stream tutorial: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream)
- [Java Stream tutorial: Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream)

> **Ghi nhớ:** Với RabbitMQ Streams, lựa chọn AMQP 0-9-1 hay Stream Protocol quyết định **cách client truy cập và theo dõi việc đọc**. Cả hai cùng đọc một append-only log; message không biến mất chỉ vì một consumer đã xử lý xong.
