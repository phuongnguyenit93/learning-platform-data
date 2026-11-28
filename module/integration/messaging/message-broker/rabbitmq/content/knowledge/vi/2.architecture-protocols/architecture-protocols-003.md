# Phân biệt AMQP 0-9-1, AMQP 1.0 và RabbitMQ Stream Protocol

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **giao thức truyền thông** với **loại tài nguyên lưu trữ** (queue/stream) và thư viện client khi làm việc với RabbitMQ.
- Giải thích mô hình exchange/queue/binding của AMQP 0-9-1; mô hình connection/session/link của AMQP 1.0; và mô hình log/offset của RabbitMQ Stream Protocol.
- Chọn giao thức phù hợp khi tích hợp các dịch vụ Java/Spring, xây dựng hàng đợi tác vụ, giao tiếp đa nền tảng hoặc cần đọc lại luồng sự kiện.
- Xác định chính xác phạm vi của publisher confirm, consumer acknowledgement, AMQP 1.0 settlement và cơ chế theo dõi offset.

## 1. Vì sao RabbitMQ có nhiều giao thức?

RabbitMQ là **message broker**: nhận thông điệp từ ứng dụng phát (*publisher/producer*), định tuyến hoặc lưu giữ thông điệp, rồi cung cấp chúng cho ứng dụng nhận (*consumer*). Broker có thể cho phép nhiều loại client truy cập, tùy giao thức mà client và broker cùng hỗ trợ.

Ba tên thường gặp trong hệ sinh thái RabbitMQ là:

1. **AMQP 0-9-1:** giao thức hướng thông điệp với các thao tác quen thuộc như khai báo exchange, queue, binding, publish và consume. Đây là giao thức gắn với nhiều ví dụ RabbitMQ Java Client và Spring AMQP.
2. **AMQP 1.0:** tiêu chuẩn AMQP có mô hình truyền thông khác, xây dựng trên connection, session và link. Nó hướng đến khả năng tương tác giữa các hệ thống hỗ trợ AMQP 1.0.
3. **RabbitMQ Stream Protocol:** giao thức riêng của RabbitMQ, được tối ưu để ghi và đọc **stream** theo vị trí (*offset*) trong một log có chính sách lưu giữ.

**Điểm cốt lõi:** AMQP 0-9-1 và AMQP 1.0 là **hai giao thức khác nhau trên đường truyền** (*wire protocol*), không phải “cùng API, chỉ đổi số phiên bản”. RabbitMQ Stream Protocol lại là một giao thức thứ ba, không phải tên gọi khác của AMQP 1.0.

### Phân biệt ba lớp khái niệm

| Lớp | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Giao thức** | Client và broker gửi những khung dữ liệu/lệnh gì, theo quy tắc nào? | AMQP 0-9-1, AMQP 1.0, RabbitMQ Stream Protocol |
| **Tài nguyên lưu trữ** | Thông điệp được giữ và cung cấp cho consumer theo mô hình nào? | Classic queue, quorum queue, stream |
| **Thư viện/API ứng dụng** | Lập trình viên gọi phương thức nào? | RabbitMQ Java Client, Spring AMQP, AMQP 1.0 client, RabbitMQ Java Stream Client |

Ví dụ, **quorum queue** là một loại queue có đặc tính sao chép và độ bền riêng; nó **không phải giao thức thứ tư**. Tương tự, “stream” có thể chỉ **loại tài nguyên lưu trữ** của RabbitMQ, còn “Stream Protocol” chỉ **cách client giao tiếp** với broker. Tùy phiên bản và tính năng hỗ trợ, một số loại tài nguyên có thể được truy cập qua nhiều giao thức; vì vậy không nên suy luận loại tài nguyên chỉ từ tên giao thức.

## 2. AMQP 0-9-1: exchange, binding và queue

### 2.1. Mô hình truyền thông

Trong luồng AMQP 0-9-1 điển hình, producer **publish vào exchange**, không publish trực tiếp vào một consumer. Exchange xét **routing key** và các **binding** để quyết định thông điệp đi vào queue nào; consumer nhận thông điệp từ queue.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish + routing key| E{Exchange}
    E -->|binding A| Q1[(Queue A)]
    E -->|binding B| Q2[(Queue B)]
    Q1 --> C1[Consumer A]
    Q2 --> C2[Consumer B]
```

- **Connection:** kết nối mạng giữa client và broker.
- **Channel:** kênh logic chạy bên trong connection; các thao tác AMQP 0-9-1 được thực hiện trên channel.
- **Exchange:** thành phần nhận thông điệp để định tuyến. Kiểu thường gặp là `direct`, `topic`, `fanout` và `headers`.
- **Queue:** nơi thông điệp chờ được consumer nhận; cách lưu trữ phụ thuộc loại queue và cấu hình.
- **Binding:** quy tắc nối exchange với queue.
- **Routing key:** chuỗi đi kèm publish; exchange sử dụng theo quy tắc của từng loại exchange.

Các thao tác đại diện cho AMQP 0-9-1:

| Mục đích | Thao tác điển hình |
|---|---|
| Khai báo topology | `exchange.declare`, `queue.declare`, `queue.bind` |
| Gửi thông điệp | `basic.publish` |
| Đăng ký nhận | `basic.consume` |
| Xác nhận đã xử lý | `basic.ack`, hoặc từ chối với `basic.nack` / `basic.reject` |
| Giới hạn số thông điệp chưa xác nhận | `basic.qos` (prefetch) |
| Yêu cầu broker xác nhận publish | Bật chế độ publisher confirm bằng `confirm.select` |

Ví dụ: exchange `orders.events` kiểu `topic` nhận sự kiện có routing key `order.created`. Queue `billing.orders` có binding `order.created`; queue `analytics.orders` có binding `order.*`. **Cả hai queue** đều được định tuyến thông điệp phù hợp, mỗi nhóm tiêu thụ theo tiến độ riêng.

### 2.2. Ví dụ publisher bằng RabbitMQ Java Client

Ví dụ tối giản sau giả định RabbitMQ đang chạy ở `localhost`, cho phép client kết nối, và dự án có dependency `com.rabbitmq:amqp-client`:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class Amqp091Publisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("orders.events", "topic", true);
            channel.queueDeclare("billing.orders", true, false, false, null);
            channel.queueBind("billing.orders", "orders.events", "order.created");

            channel.confirmSelect();
            byte[] body = "order-123".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                    "orders.events",
                    "order.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

Ở đây:

- `queueDeclare(..., true, ...)` khai báo queue bền vững; `MessageProperties.PERSISTENT_TEXT_PLAIN` yêu cầu lưu thông điệp theo chế độ persistent.
- `confirmSelect` và `waitForConfirmsOrDie` cho publisher biết broker đã xác nhận các publish ở phạm vi liên quan.
- **Publisher confirm không đồng nghĩa consumer đã xử lý**. Nó cũng **không tự bảo đảm thông điệp được định tuyến đến đúng queue mong muốn**. Đối với trường hợp không có route, cần xử lý `mandatory` và `basic.return` hoặc thiết kế alternate exchange nếu thích hợp.
- Với consumer dùng xác nhận thủ công, chỉ gọi `basicAck(deliveryTag, false)` sau khi tác vụ nghiệp vụ thành công. Consumer có thể nhận lại thông điệp khi xảy ra sự cố trước khi ack; nghiệp vụ cần chống xử lý trùng.

**Spring AMQP** và Spring Boot thường bao bọc mô hình này bằng `RabbitTemplate`, `@RabbitListener`, các bean `Exchange`/`Queue`/`Binding`. Dù API Spring ngắn gọn hơn, hành vi cơ bản vẫn phụ thuộc giao thức và cấu hình RabbitMQ phía dưới.

### 2.3. Khi nào AMQP 0-9-1 phù hợp?

AMQP 0-9-1 là lựa chọn tự nhiên khi cần **work queue**, định tuyến theo routing key, phân phát sự kiện bằng nhiều queue, hoặc tích hợp Java/Spring với RabbitMQ theo mô hình exchange/queue/binding. Nó có hệ sinh thái thư viện, tài liệu và cơ chế hỗ trợ retry, dead-letter và publisher confirm rất quen thuộc với RabbitMQ.

Tuy nhiên, cách tiêu thụ queue thông thường **không được thiết kế như một event log có thể đọc lại tùy ý**: khi một thông điệp hoàn tất vòng đời tiêu thụ/ack, nó không tiếp tục tồn tại như bản ghi lịch sử để consumer mới đọc lại từ đầu.

## 3. AMQP 1.0: tiêu chuẩn với session và link

### 3.1. AMQP 1.0 không phải AMQP 0-9-1 “nâng cấp nhẹ”

AMQP 1.0 là một chuẩn giao thức riêng, có mô hình và định dạng khung truyền khác AMQP 0-9-1. Hai phía **phải cùng nói một giao thức tương thích** mới giao tiếp được. Không thể đổi tên client `amqp-client` sang “1.0” rồi giữ nguyên các lệnh `exchangeDeclare`, `queueBind`, `basicPublish` và kỳ vọng hoạt động.

Các khái niệm cốt lõi của AMQP 1.0:

- **Connection:** kết nối giữa hai thực thể AMQP.
- **Session:** ngữ cảnh trao đổi, có thể ghép nhiều session lên một connection.
- **Link:** kênh truyền thông điệp **một chiều**, được *attach* vào session. Có vai trò **sender** hoặc **receiver**.
- **Source / Target:** đầu nguồn/đích của link, thường xác định qua một **address** hoặc mô tả terminus.
- **Delivery / Settlement / Outcome:** trạng thái và kết quả cho từng lần chuyển giao thông điệp. Các kết quả thường gặp là *accepted*, *rejected*, *released*, *modified*.
- **Link credit:** receiver cấp quyền/khả năng nhận thêm delivery; sender không thể chuyển tùy ý vượt quá credit được cấp.

```mermaid
flowchart LR
    S[Ứng dụng gửi] -->|Sender link| B((AMQP 1.0 endpoint))
    B -->|Receiver link| R[Ứng dụng nhận]
    A[Connection] --- SS[Session]
    SS --- L[Sender / Receiver links]
```

Mô hình link/terminus giúp AMQP 1.0 có thể được các sản phẩm nhắn tin khác nhau triển khai. **Chuẩn AMQP 1.0 không bắt mọi broker phải có cùng một API khai báo exchange/queue/binding như AMQP 0-9-1.** Khi kết nối vào RabbitMQ, địa chỉ của sender/receiver phải tuân theo **quy tắc ánh xạ địa chỉ mà phiên bản RabbitMQ và AMQP 1.0 client đang dùng hỗ trợ**.

### 3.2. Ví dụ luồng ở mức khái niệm

Đây là **mã giả** để minh họa tư duy AMQP 1.0, không phải API của một thư viện Java cụ thể:

```text
connect đến AMQP 1.0 endpoint
  └─ mở session
       ├─ attach sender link -> target address
       │    └─ transfer message, đợi outcome (ví dụ: accepted)
       └─ attach receiver link <- source address
            ├─ cấp link credit
            ├─ nhận delivery
            ├─ xử lý nghiệp vụ
            └─ settle/accept delivery theo chính sách ứng dụng
```

Ví dụ tích hợp Java có thể sử dụng một **AMQP 1.0 client** tương thích (một số API JMS có thể được hiện thực bằng AMQP 1.0). Chú ý: **JMS là API ở phía Java, không phải tên của giao thức mạng**; ứng dụng dùng JMS không tự động chứng minh kết nối của nó đang dùng AMQP 1.0.

AMQP 1.0 hỗ trợ cơ chế xác nhận trạng thái chuyển giao qua disposition/outcome. Tuy nhiên, *accepted* từ phía broker chỉ thể hiện kết quả ở **ranh giới chuyển giao đó**; không thể suy ra ứng dụng nghiệp vụ phía sau đã xử lý xong hay một giao dịch trong database đã commit. Cách bảo đảm và thời điểm settlement cần được kiểm tra theo client/broker cụ thể.

### 3.3. Vai trò của AMQP 1.0 trong RabbitMQ

RabbitMQ có khả năng hỗ trợ AMQP 1.0, nhưng **mức hỗ trợ, cách kích hoạt và cú pháp address phụ thuộc phiên bản broker và client**. Trong hệ thống thực tế cần kiểm tra phiên bản triển khai, listener/giao thức được bật, quyền truy cập, cách ánh xạ địa chỉ và những tính năng topology được client hỗ trợ.

Chọn AMQP 1.0 khi có yêu cầu **tương tác với hệ thống đã tiêu chuẩn hóa trên AMQP 1.0**, hoặc phải dùng thư viện giao tiếp AMQP 1.0 xuyên nhiều nền tảng. Đừng chọn chỉ vì số phiên bản “1.0” trông mới hơn “0-9-1”: lợi ích nằm ở **nhu cầu tương thích giao thức và mô hình tích hợp**, không nằm ở tên phiên bản.

## 4. RabbitMQ Stream Protocol: ghi và đọc log theo offset

### 4.1. Mô hình stream khác queue tác vụ thông thường

RabbitMQ **stream** là loại tài nguyên lưu dữ liệu theo mô hình **append-only log**: bản ghi mới được ghi nối vào cuối log. Consumer đọc theo **offset** (vị trí trong stream), có thể đọc từ vị trí cũ nếu dữ liệu tại đó vẫn còn trong phạm vi lưu giữ.

```mermaid
flowchart LR
    P[Producer] --> L["Stream log: [0] [1] [2] [3] [4] [5]"]
    L --> A["Consumer A: đang ở offset 5"]
    L --> B["Consumer B: đang ở offset 2"]
    L --> C["Consumer mới: đọc lại từ offset 0 nếu còn dữ liệu"]
```

Khác biệt quan trọng với queue tác vụ:

1. **Đọc không xóa bản ghi khỏi log:** consumer A đọc xong không làm consumer B mất quyền đọc cùng bản ghi.
2. **Vị trí đọc độc lập:** các nhóm consumer có thể tiến theo offset riêng, cho phép nhiều ứng dụng xử lý cùng một lịch sử sự kiện.
3. **Lưu giữ theo chính sách:** stream giữ dữ liệu theo giới hạn thời gian, dung lượng hoặc chính sách được hỗ trợ/cấu hình; dữ liệu **không phải tồn tại mãi mãi**.
4. **Đọc lại:** một consumer có thể khởi đầu từ vị trí đã biết, offset đã lưu, từ đầu hoặc mốc khác được client hỗ trợ; chỉ đọc lại được những bản ghi **chưa bị loại theo retention**.

**RabbitMQ Stream Protocol** là giao thức native của RabbitMQ cho workload này. Nó hỗ trợ các thao tác gắn với stream như publish hiệu quả, xác nhận publish, tiêu thụ theo offset và các khả năng liên quan đến lưu/khôi phục offset. RabbitMQ Java Stream Client là một lựa chọn khi viết ứng dụng Java; mặc định cổng cho stream listener không TLS thường là **5552** khi tính năng được bật và cấu hình mặc định.

### 4.2. Minh họa với RabbitMQ Java Stream Client

Giả sử đã kích hoạt hỗ trợ RabbitMQ streams, tạo stream `orders.stream` và thêm dependency của RabbitMQ Java Stream Client. Đoạn dưới minh họa hình dạng API thường dùng; phiên bản client cụ thể có thể có thêm tùy chọn:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;

// Tạo kết nối native Stream Protocol.
Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .build();

// Stream "orders.stream" được tạo sẵn.
Producer producer = environment.producerBuilder()
        .stream("orders.stream")
        .build();

producer.send(
        producer.messageBuilder()
                .addData("order-123".getBytes(StandardCharsets.UTF_8))
                .build(),
        confirmation -> {
            if (!confirmation.isConfirmed()) {
                // Ghi log và xử lý gửi lại theo chính sách.
            }
        });

Consumer consumer = environment.consumerBuilder()
        .stream("orders.stream")
        .offset(OffsetSpecification.first())
        .messageHandler((context, message) -> {
            // Xử lý record; theo dõi offset/ID nếu cần chống trùng.
        })
        .build();

// Trong ứng dụng chạy lâu dài, giữ các đối tượng này hoạt động.
// Khi dừng: đóng consumer, producer và environment.
```

Đoạn mã là **mảnh minh họa trong ngữ cảnh ứng dụng**, không phải lớp `main` đầy đủ; khi triển khai cần quản lý lifecycle, khởi tạo stream và cấu hình offset tracking/khôi phục phù hợp. `OffsetSpecification.first()` yêu cầu bắt đầu từ đầu phần lịch sử **hiện còn lưu**, không bảo đảm đọc được dữ liệu đã hết hạn retention.

### 4.3. Khi nào Stream Protocol phù hợp?

- Gửi và đọc **lượng lớn sự kiện** theo thứ tự trong một stream hoặc một phân vùng, khi khả năng throughput/retention/replay là yêu cầu chính.
- Nhiều nhóm consumer cần đọc **độc lập** cùng lịch sử thông điệp.
- Ứng dụng phân tích, đồng bộ dữ liệu theo sự kiện hoặc cần đọc lại sau khi sửa logic xử lý.
- Workload phù hợp với stream và client native có thể sử dụng các khả năng tối ưu như batching, quản lý offset hoặc **super streams** (phân chia dữ liệu để mở rộng, với đánh đổi về thứ tự toàn cục).

Stream có mô hình vận hành, lưu giữ, sao chép và mở rộng riêng. Không nên thay thế mọi work queue bằng stream: với công việc cần “một worker nhận một job và hoàn tất”, queue thông thường thường diễn đạt đúng nghiệp vụ và dễ quản lý vòng đời hơn.

**Lưu ý:** RabbitMQ có thể cung cấp cách truy cập stream qua các giao thức khác trong những phiên bản/cấu hình hỗ trợ. Điều đó **không làm AMQP 0-9-1 hoặc AMQP 1.0 trở thành RabbitMQ Stream Protocol**; những khác biệt về API, tính năng và hiệu năng vẫn cần kiểm tra.

## 5. Bảng so sánh ba giao thức

| Tiêu chí | AMQP 0-9-1 | AMQP 1.0 | RabbitMQ Stream Protocol |
|---|---|---|---|
| Bản chất | Chuẩn giao thức AMQP thế hệ 0-9-1 | Chuẩn AMQP 1.0, khác wire protocol với 0-9-1 | Giao thức native của RabbitMQ cho streams |
| Mô hình client | Connection → channel → publish/consume | Connection → session → sender/receiver link | Producer/consumer tương tác với stream và offset |
| Khái niệm định tuyến nổi bật | Exchange, binding, routing key, queue | Source/target, address, link; ánh xạ do broker quy định | Ghi vào stream; đọc từ offset trong stream |
| Phân phối quen thuộc | Queue cạnh tranh tiêu thụ hoặc nhiều queue fanout | Phụ thuộc endpoint, address và broker triển khai | Log tồn tại theo retention; consumer theo vị trí riêng |
| Phản hồi khi gửi | Publisher confirms khi bật | Outcome/settlement của delivery | Publisher confirmation của stream client |
| Phản hồi khi nhận | `basic.ack`/`basic.nack` và prefetch | Disposition/settlement và link credit | Tiến độ đọc/offset tracking; không “ack để xóa record” |
| Đọc lại lịch sử | Không phải cơ chế chính của queue thông thường | Phụ thuộc loại nguồn và broker | Phù hợp khi lịch sử còn trong retention |
| Java/Spring điển hình | RabbitMQ Java Client, Spring AMQP | AMQP 1.0 client hoặc API được AMQP 1.0 hiện thực | RabbitMQ Java Stream Client |
| Chọn khi | Task queue, routing, microservice event fanout | Cần tương tác AMQP 1.0 giữa các hệ thống | Cần throughput lớn, offset và replay |
| Cần kiểm tra | Exchange/binding, prefetch, ack/confirm, queue type | Client, address, settlement, tương thích broker | Stream listener, retention, offset, replay, partition |

**Không có giao thức nào tự bảo đảm exactly-once end-to-end.** Ở cả ba mô hình, một thao tác nghiệp vụ có thể thực hiện xong nhưng phản hồi xác nhận bị mất, dẫn đến producer gửi lại hoặc consumer xử lý lại. Cần thiết kế idempotency dựa trên message ID/event ID và trạng thái nghiệp vụ.

## 6. Ba tình huống chọn giao thức

### Tình huống A: Xử lý email sau khi đặt hàng

Ứng dụng Đơn hàng phát lệnh `email.send`; nhiều worker cùng đọc queue để gửi email. Mỗi lệnh chỉ nên được một worker thực thi, lỗi tạm thời cần retry, lỗi dai dẳng cần dead-letter.

**Gợi ý:** AMQP 0-9-1 với exchange/queue/binding, consumer manual ack, prefetch, retry và DLQ. Dù RabbitMQ có cơ chế phát lại khi chưa ack, worker vẫn cần ngăn gửi email trùng khi thông điệp bị redeliver.

### Tình huống B: Kết nối với một nền tảng bên ngoài chỉ chấp nhận AMQP 1.0

Một hệ thống đối tác đã dùng AMQP 1.0, đưa ra địa chỉ endpoint và yêu cầu xác nhận delivery bằng trạng thái settlement. Ứng dụng Java cần giao tiếp theo hợp đồng đó.

**Gợi ý:** AMQP 1.0 client tương thích, kiểm tra địa chỉ source/target, xử lý outcome, link credit và security. Không dùng trực tiếp `com.rabbitmq.client.Channel#basicPublish` để nói chuyện AMQP 1.0.

### Tình huống C: Nhiều ứng dụng đọc lại sự kiện đơn hàng

Hệ thống phân tích, audit và đồng bộ dữ liệu cần đọc sự kiện `order.created`, `order.paid` độc lập. Sau khi sửa thuật toán tổng hợp, nhóm phân tích muốn xử lý lại dữ liệu trong một khoảng thời gian còn lưu giữ.

**Gợi ý:** RabbitMQ streams và native Stream Protocol, với retention đủ dài, chiến lược quản lý offset và cơ chế replay rõ ràng. Nếu cần phân vùng throughput, đánh giá super streams và bảo đảm thứ tự theo từng phân vùng.

## 7. Độ tin cậy: những cơ chế không nên đánh đồng

### 7.1. Xác nhận ở ba điểm khác nhau

```mermaid
flowchart LR
    P[Producer] -->|1: gửi dữ liệu| B[(RabbitMQ)]
    B -->|2: chuyển tới consumer| C[Consumer]
    C -->|3: ghi DB / thực thi nghiệp vụ| D[(Database hoặc API)]
```

1. **Broker nhận publish:** AMQP 0-9-1 publisher confirm, AMQP 1.0 transfer outcome hoặc Stream Protocol publisher confirmation xác nhận ở **ranh giới tương ứng**, không phải bằng chứng nghiệp vụ đã hoàn tất.
2. **Consumer nhận delivery:** giao thức quyết định cách cấp quyền nhận và cách phản hồi. AMQP 0-9-1 có `basic.ack`; AMQP 1.0 có settlement; stream consumer tiến theo offset.
3. **Nghiệp vụ hoàn tất:** ghi DB hoặc gọi API là trách nhiệm của ứng dụng. Nếu kết quả đã lưu nhưng mất kết nối trước khi xác nhận, phải dự kiến khả năng xử lý trùng.

Ví dụ với idempotency: mỗi sự kiện có `eventId`. Consumer ghi `eventId` vào bảng sự kiện đã xử lý có ràng buộc unique, cùng transaction với thay đổi dữ liệu nghiệp vụ nếu có thể. Khi sự kiện được gửi lại, ứng dụng nhận biết đã xử lý và bỏ qua tác dụng phụ trùng.

### 7.2. Durability và quorum queue là câu chuyện khác giao thức

**Durable queue**, **persistent message**, **publisher confirm**, **quorum queue**, **stream replication** và **retention** giải quyết các khía cạnh khác nhau. Không thể kết luận “dùng AMQP 1.0 thì bền hơn AMQP 0-9-1” hay “chỉ cần Stream Protocol là không mất dữ liệu”. Cần xét loại tài nguyên, cấu hình broker, tình huống sự cố, replication, chính sách lưu giữ và khả năng phục hồi thực tế.

Quorum queue là loại queue RabbitMQ dành cho một số nhu cầu an toàn dữ liệu và chịu lỗi; nó không đồng nghĩa có replay kiểu stream. Stream giữ dữ liệu theo retention và cho phép consumer đọc lại, nhưng record đã bị xóa theo retention thì cũng không thể replay từ broker.

### 7.3. Điều tiết tải theo từng mô hình

- **AMQP 0-9-1:** dùng `basic.qos`/prefetch và giới hạn số worker để tránh quá nhiều delivery đang xử lý nhưng chưa ack.
- **AMQP 1.0:** kiểm soát nhịp chuyển giao qua **link credit**, mức độ đồng thời và giới hạn tài nguyên ở client/broker.
- **Stream Protocol:** cân bằng tốc độ publish và tốc độ đọc, theo dõi **consumer lag**, retention, disk I/O, dung lượng lưu và phân vùng/super streams khi cần.

Đừng coi hàng đợi hay stream là bộ đệm vô hạn. Khi producer liên tục gửi nhanh hơn khả năng xử lý hoặc khả năng lưu trữ, độ trễ và sử dụng tài nguyên sẽ tăng cho đến khi chạm giới hạn.

## 8. Kết nối và vận hành cần kiểm tra gì?

### 8.1. Listener, cổng và thư viện

- **AMQP 0-9-1:** RabbitMQ thường lắng nghe TCP **5672** ở cấu hình thông dụng; kết nối TLS có thể dùng **5671** nếu được bật và cấu hình.
- **AMQP 1.0:** kiểm tra rõ phiên bản RabbitMQ, listener/khả năng nhận diện giao thức, yêu cầu kết nối và thư viện AMQP 1.0. Không giả định cùng cổng đồng nghĩa cùng wire protocol.
- **Stream Protocol:** stream listener mặc định thường dùng TCP **5552** nếu hỗ trợ stream được bật; TLS và cổng tương ứng phụ thuộc cấu hình.

Những con số trên là **cổng thường gặp**, không phải hợp đồng bất biến: môi trường Docker/Kubernetes, proxy, load balancer, TLS và chính sách mạng có thể ánh xạ cổng khác. Cần dùng endpoint thực tế và chỉ mở giao thức cần thiết.

### 8.2. Bảo mật và khả năng quan sát

Cho dù chọn giao thức nào, hãy thiết kế xác thực, quyền truy cập theo vhost/tài nguyên khi được hỗ trợ, giới hạn mạng và TLS phù hợp. Theo dõi:

- **AMQP 0-9-1:** số message sẵn sàng/chưa ack, publish/deliver/ack rate, unroutable returns, redelivery, retry/DLQ.
- **AMQP 1.0:** connection/session/link health, credit, settlement/outcome lỗi, throughput và tài nguyên đích.
- **Stream Protocol:** publish confirm, consumer lag/offset, retention, dung lượng đĩa, replication và tải giữa các node.

Khi triển khai cụm, kiểm tra khả năng chịu lỗi của **tài nguyên đang dùng** (queue type/stream) và cách client khôi phục kết nối. Giao thức chỉ mô tả cách trao đổi; nó không thay thế thiết kế HA, giám sát và quy trình vận hành.

## 9. Sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “AMQP 1.0 là bản cập nhật tương thích với AMQP 0-9-1.” | Hai wire protocol khác nhau; cần client và cách kết nối tương ứng. |
| “AMQP 1.0 luôn nhanh hơn vì số phiên bản lớn hơn.” | Hiệu năng phụ thuộc workload, client, broker và cấu hình; cần đo thực tế. |
| “AMQP 1.0 có cùng lệnh exchange/queue/binding của 0-9-1.” | AMQP 1.0 định nghĩa link, address, settlement; topology do hệ thống cụ thể ánh xạ. |
| “Stream là giao thức AMQP 1.0.” | Stream là loại tài nguyên; Stream Protocol là giao thức native riêng. |
| “RabbitMQ Stream Protocol chỉ là queue có thời gian sống dài hơn.” | Điểm khác biệt là log, offset, replay và nhiều tiến độ tiêu thụ độc lập. |
| “Publisher confirm/accepted nghĩa là consumer đã xử lý xong.” | Đây là xác nhận tại ranh giới gửi/nhận tương ứng, không phải giao dịch nghiệp vụ cuối cùng. |
| “Đã có ack thì không bao giờ nhận trùng.” | Kết nối có thể mất trước khi ack đến broker; luôn tính đến redelivery/idempotency. |
| “Dùng stream thì có thể đọc lại mọi thông điệp từ trước đến nay.” | Chỉ có thể đọc dữ liệu còn trong phạm vi retention. |

## 10. Bài tập tự kiểm tra

**Câu 1.** Một hệ thống cần phân phối lệnh xử lý ảnh cho 20 worker; mỗi lệnh chỉ cần một worker xử lý. Nên bắt đầu bằng mô hình nào?

**Gợi ý:** AMQP 0-9-1 với một work queue, nhiều competing consumer, manual ack, prefetch và chính sách lỗi hợp lý.

**Câu 2.** Một đối tác cung cấp AMQP 1.0 endpoint và yêu cầu sender link, receiver link, settlement. Có thể thay bằng Spring AMQP `RabbitTemplate` không?

**Gợi ý:** Không thể giả định như vậy. `RabbitTemplate` thường dùng mô hình RabbitMQ AMQP 0-9-1; cần client AMQP 1.0 phù hợp và kiểm tra contract với đối tác.

**Câu 3.** Hai dịch vụ phân tích muốn xử lý lại sự kiện của bảy ngày trước mà không ảnh hưởng offset của nhau. Loại tài nguyên và giao thức nào đáng đánh giá?

**Gợi ý:** RabbitMQ stream và native Stream Protocol với retention đủ dài, offset riêng cho mỗi nhóm và cơ chế chống xử lý trùng.

**Câu 4.** Publisher vừa nhận được confirm, nhưng consumer chưa cập nhật database. Có thể hiển thị “nghiệp vụ hoàn tất” chưa?

**Gợi ý:** Chưa. Confirm chỉ phản ánh giai đoạn publish tương ứng; cần theo dõi kết quả xử lý nghiệp vụ từ consumer.

## 11. Tổng kết và định hướng thực hành

**AMQP 0-9-1** phù hợp với luồng RabbitMQ cổ điển: exchange, queue, binding, routing và tác vụ bất đồng bộ với Spring AMQP/Java Client. **AMQP 1.0** là một giao thức riêng dựa trên connection, session, link và settlement, hữu ích khi cần tương tác giữa các hệ thống hỗ trợ chuẩn này. **RabbitMQ Stream Protocol** dành cho việc ghi/đọc log theo offset, lưu giữ và đọc lại thông điệp qua RabbitMQ streams.

Khi lựa chọn, hãy xuất phát từ **hợp đồng tích hợp**, **mô hình tiêu thụ**, **nhu cầu replay**, **khả năng khôi phục**, **độ tương thích client** và **chi phí vận hành**. Ở các bài tiếp theo, việc học sâu về topology, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queues và giới hạn tải sẽ giúp biến lựa chọn giao thức thành một hệ thống nhắn tin an toàn và vận hành được.
