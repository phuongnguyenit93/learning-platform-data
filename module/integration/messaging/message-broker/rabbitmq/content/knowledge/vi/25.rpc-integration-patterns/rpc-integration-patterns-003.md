# Định tuyến có chọn lọc với direct, topic và headers exchange trong RabbitMQ

Khi một ứng dụng gửi yêu cầu tính giá, xử lý thuế hoặc phát sự kiện đơn hàng, không phải consumer nào cũng nên nhận mọi message. **Selective routing** là cách để RabbitMQ phân phối message đến đúng queue dựa trên **routing key**, **mẫu binding key** hoặc **application headers**. Ba loại exchange phù hợp nhất cho mục tiêu này là `direct`, `topic` và `headers`.

Bài học thuộc chương **RPC và mẫu tích hợp** của module RabbitMQ. Ta sẽ dùng RabbitMQ Java Client (AMQP 0-9-1) để khai báo ba topology, gửi message minh họa và kiểm tra queue nhận. Sau đó kết nối kiến thức routing với mẫu **request/reply (RPC)** trong Java và Spring AMQP. Đây là bài về **định tuyến request/event**, không phải về đảm bảo exactly-once hay toàn bộ vòng đời một RPC client.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `direct` (khớp chính xác), `topic` (khớp pattern) và `headers` (khớp thuộc tính).
- Chọn đúng exchange theo tiêu chí định tuyến của nghiệp vụ và mức linh hoạt mong muốn.
- Viết binding với `routingKey`, wildcard `*`/`#` hoặc `x-match=all/any`.
- Khai báo, publish và kiểm tra đường đi của message bằng RabbitMQ Java Client.
- Hiểu tương quan giữa request exchange, request queue, `replyTo` và `correlationId` trong RPC.
- Phát hiện message không route được và xử lý bằng `mandatory`/publisher returns hoặc alternate exchange.
- Nhận diện giới hạn của header-based routing, version hóa routing key và bảo mật.

## 2. Mô hình: exchange quyết định **đưa message vào queue nào**

Một publisher gửi message đến **exchange** kèm routing key và các message properties. Exchange so sánh thông tin đó với những **binding** để đưa message vào **một hoặc nhiều queue**.

```mermaid
flowchart LR
    P["Producer / RPC client"] -->|"exchange + routing key<br/>headers + body"| X{{"Exchange"}}
    X -->|"binding rule A"| QA["Queue A"]
    X -->|"binding rule B"| QB["Queue B"]
    QA --> CA["Consumer A"]
    QB --> CB["Consumer B"]
```

Các thành phần rất dễ nhầm:

| Thành phần | Công dụng | Ví dụ |
| --- | --- | --- |
| **Exchange** | Điểm tiếp nhận và ra quyết định route | `rpc.requests`, `orders.events` |
| **Queue** | Nơi chứa delivery để một hoặc nhiều consumer đọc | `rpc.pricing`, `orders.audit` |
| **Binding** | Quy tắc nối exchange với queue | `pricing.quote`, `orders.*.paid` |
| **Routing key** | Chuỗi publisher truyền khi publish; được direct/topic sử dụng | `orders.vn.paid` |
| **Application headers** | Các cặp key/value do publisher gắn vào message; headers exchange sử dụng | `region=VN`, `format=pdf` |
| **Message body** | Nội dung nghiệp vụ, JSON/binary/text | `{"orderId":"O-101"}` |

**Lưu ý:** RabbitMQ không tự đọc `orderId` bên trong JSON body để chọn queue. Nếu muốn route theo `region` mà không dùng headers exchange, producer cần đưa thông tin ấy vào routing key hoặc xây thành phần xử lý trung gian.

Một message có thể khớp nhiều queue và tạo ra một bản trong **mỗi queue đích**. Nếu cùng một queue khớp nhiều binding, RabbitMQ không tạo một bản sao cho mỗi binding trên cùng queue. Nhiều consumer cùng đọc **một** queue sẽ cạnh tranh nhận delivery, khác với việc mỗi nhóm consumer có queue riêng.

## 3. `direct exchange` — khớp routing key chính xác

Với exchange loại `direct`, message được route đến những queue có **binding key đúng bằng routing key** được publish. Không có wildcard hoặc so khớp tiền tố.

**Trường hợp:** Một RPC gateway tiếp nhận yêu cầu:

- `pricing.quote` phải vào queue `rpc.pricing` để pricing service trả báo giá.
- `tax.calculate` phải vào queue `rpc.tax` để tax service tính thuế.

```mermaid
flowchart LR
    C["RPC client"] -->|"routingKey=pricing.quote"| X{{"rpc.requests<br/>direct"}}
    X -->|"binding=pricing.quote"| P["rpc.pricing"]
    X -->|"binding=tax.calculate"| T["rpc.tax"]
```

| Routing key khi publish | Queue `rpc.pricing` | Queue `rpc.tax` |
| --- | :---: | :---: |
| `pricing.quote` | Có | Không |
| `tax.calculate` | Không | Có |
| `pricing.quote.v2` | Không | Không |
| `pricing.*` | Không | Không |

`pricing.*` **không phải wildcard** trong direct exchange; nó chỉ là chuỗi literal. Nếu bạn bind queue với `pricing.quote` nhưng publisher gửi `pricing.quote.v2`, không có route nào khớp trừ khi có binding khác. Routing key **phân biệt hoa/thường**: `Pricing.Quote` khác `pricing.quote`.

### Java Client API

```java
channel.exchangeDeclare("rpc.requests", BuiltinExchangeType.DIRECT, true);
channel.queueDeclare("rpc.pricing", true, false, false, null);
channel.queueDeclare("rpc.tax", true, false, false, null);
channel.queueBind("rpc.pricing", "rpc.requests", "pricing.quote");
channel.queueBind("rpc.tax", "rpc.requests", "tax.calculate");
```

Đây là mô hình tốt cho RPC có nhiều loại lệnh với **tên thao tác ổn định**, mỗi request chỉ nên đến một nhóm xử lý. Nếu nhiều replica cùng consume queue `rpc.pricing`, mỗi message được giao cho một consumer ở một thời điểm theo cơ chế phân phối queue; **direct exchange không chọn đích theo từng instance**.

## 4. `topic exchange` — khớp mẫu theo từng từ

Khi cần route theo **nhóm sự kiện**, topic exchange linh hoạt hơn direct. Routing key thường gồm các từ (word) phân cách bằng dấu chấm, ví dụ `orders.vn.paid`.

Hai wildcard chỉ có ý nghĩa trong **binding key**:

- `*` khớp **đúng một từ**, ví dụ `orders.*.paid` khớp `orders.vn.paid`.
- `#` khớp **không hoặc nhiều từ**, ví dụ `orders.#` khớp `orders`, `orders.paid` và `orders.vn.paid`.

**Trường hợp:** Hệ thống sự kiện:

- Billing quan tâm mọi message `orders.<region>.paid`.
- Audit quan tâm tất cả sự kiện thuộc miền `orders`.

```mermaid
flowchart LR
    P["Order service"] -->|"orders.vn.paid"| X{{"orders.events<br/>topic"}}
    X -->|"orders.*.paid"| BILL["billing.paid"]
    X -->|"orders.#"| AUDIT["audit.orders"]
```

| Routing key | `billing.paid` bind `orders.*.paid` | `audit.orders` bind `orders.#` |
| --- | :---: | :---: |
| `orders.vn.paid` | Có | Có |
| `orders.us.paid` | Có | Có |
| `orders.vn.failed` | Không | Có |
| `orders.paid` | Không | Có |
| `orders` | Không | Có |
| `payments.vn.paid` | Không | Không |

Vì `*` chỉ thay **một thành phần**, `orders.*.paid` không khớp `orders.vn.mobile.paid`. Nếu cần bao quát nhiều tầng khác nhau, hãy thiết kế pattern rõ ràng và dùng test, thay vì mở rộng bằng một `#` không kiểm soát rồi vô tình nhận quá nhiều message.

### Java Client API

```java
channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
channel.queueDeclare("billing.paid", true, false, false, null);
channel.queueDeclare("audit.orders", true, false, false, null);
channel.queueBind("billing.paid", "orders.events", "orders.*.paid");
channel.queueBind("audit.orders", "orders.events", "orders.#");
```

Nếu bind `#` đơn lẻ, queue có thể nhận mọi routing key, gần giống fanout theo cách sử dụng; nếu bind topic không có wildcard, cách khớp gần giống direct. Nhưng topic vẫn là **exchange khác loại**, không thể khai báo lại một exchange đã tồn tại từ direct sang topic bằng cùng tên.

### Thiết kế routing-key contract

Nên có quy ước ổn định, ví dụ:

```text
<domain>.<region>.<event>

orders.vn.created
orders.vn.paid
orders.us.failed
```

Không thay đổi ý nghĩa `region` hoặc vị trí từ giữa các service một cách tùy tiện. Việc bổ sung tầng mới như `orders.vn.mobile.paid` là một thay đổi **routing contract**: consumer bind `orders.*.paid` sẽ không còn nhận message tương ứng.

## 5. `headers exchange` — so khớp application headers

Headers exchange không dựa vào routing key. Thay vào đó, nó so khớp những **cặp key/value trong message headers** với các điều kiện được khai báo trong **binding arguments**.

Đây là lựa chọn phù hợp nếu tiêu chí định tuyến gồm nhiều thuộc tính khó thể hiện gọn bằng một routing key, chẳng hạn:

- `region=VN` và `format=pdf`.
- `tier=premium` **hoặc** `region=SG`.

Các điều kiện được xác định bằng `x-match`:

| Binding arguments | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `x-match=all` | **Tất cả** các điều kiện còn lại phải khớp (AND) | `region=VN` **và** `format=pdf` |
| `x-match=any` | **Ít nhất một** điều kiện khớp (OR) | `tier=premium` **hoặc** `region=SG` |

Ví dụ khai báo hai queue:

```java
channel.exchangeDeclare("reports.headers", BuiltinExchangeType.HEADERS, true);
channel.queueDeclare("reports.vn.pdf", true, false, false, null);
channel.queueDeclare("reports.special", true, false, false, null);

channel.queueBind(
        "reports.vn.pdf", "reports.headers", "",
        Map.of("x-match", "all", "region", "VN", "format", "pdf"));

channel.queueBind(
        "reports.special", "reports.headers", "",
        Map.of("x-match", "any", "tier", "premium", "region", "SG"));
```

Tham số thứ ba của `queueBind` vẫn là chuỗi routing key vì chữ ký API yêu cầu, nhưng với headers exchange nó **không tham gia vào quyết định route**; ta thường truyền `""`.

### So khớp mẫu

| Application headers của message | `reports.vn.pdf` (all) | `reports.special` (any) |
| --- | :---: | :---: |
| `region=VN, format=pdf, tier=standard` | Có | Không |
| `region=VN, format=csv, tier=premium` | Không | Có |
| `region=SG, format=pdf, tier=standard` | Không | Có |
| `region=VN, format=pdf, tier=premium` | Có | Có |
| `region=TH, format=csv, tier=standard` | Không | Không |

Đặt message properties trong Java Client:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .headers(Map.of("region", "VN", "format", "pdf", "tier", "standard"))
        .build();

channel.basicPublish(
        "reports.headers",
        "",                       // Routing key bị headers exchange bỏ qua.
        props,
        jsonBytes);
```

**Các lưu ý kỹ thuật quan trọng:**

1. Headers exchange so khớp **`BasicProperties.headers`**, không tự dùng `BasicProperties.contentType`, `deliveryMode`, `correlationId` hoặc các field bên trong JSON body như một application header.
2. Cần thống nhất **tên trường, kiểu và giá trị**. Chuỗi `"1"` có thể không tương đương số nguyên `1`, và `"VN"` khác `"vn"`.
3. Trong AMQP table, tên field và một số kiểu dữ liệu có quy tắc biểu diễn riêng. Tránh dùng giá trị phức tạp hoặc ngầm chuyển kiểu giữa các thư viện khác ngôn ngữ mà chưa test.
4. `x-match` là **binding argument**, không phải message header bắt buộc. Đừng nhầm giữa cấu hình điều kiện và dữ liệu do publisher gửi.
5. Headers được producer tự điền có thể bị giả mạo. **Không dùng routing bằng headers như cơ chế xác thực hoặc phân quyền**; cần kiểm tra identity và quyền ở tầng bảo mật/nghiệp vụ.

## 6. So sánh ba kiểu để chọn đúng

| Tiêu chí | Direct | Topic | Headers |
| --- | --- | --- | --- |
| Căn cứ route | Routing key khớp **chính xác** | Routing key khớp **pattern** | Application headers khớp binding arguments |
| Toán tử | Không có wildcard | `*` = một từ; `#` = 0+ từ | `x-match=all/any` |
| Độ dễ đọc binding | Rất rõ cho command cố định | Rõ khi naming convention ổn định | Phù hợp logic AND/OR của nhiều thuộc tính |
| Ví dụ | `pricing.quote` → pricing handler | `orders.*.paid` → billing | `region=VN AND format=pdf` → PDF worker |
| Đổi tiêu chí | Phải cập nhật binding key | Có thể mở rộng bằng wildcard | Thêm/thay điều kiện headers |
| Lưu ý | Không khớp prefix hoặc wildcard | Dễ bind quá rộng, đổi token làm mất route | Type mismatch, thiếu header, điều kiện phức tạp khó theo dõi |
| RPC request | Phù hợp với API command cố định | Phù hợp dispatch theo miền/phiên bản | Phù hợp route theo capabilities hoặc vùng/định dạng |

**Fanout** là lựa chọn khác nếu muốn gửi tới *mọi* queue đã bind bất kể routing key/headers. Khi chỉ muốn chọn một số consumer dựa trên điều kiện, direct/topic/headers rõ nghĩa hơn.

## 7. Ví dụ Java đầy đủ: khai báo và publish thử cả ba exchange

Ví dụ dưới đây chạy với dependency Maven `com.rabbitmq:amqp-client` và Java 11+ (sử dụng `Map.of`). Cần có RabbitMQ AMQP 0-9-1 chạy trên `localhost:5672` hoặc đặt biến môi trường `RABBITMQ_URI` tới một **vhost test**.

Class `SelectiveRoutingDemo.java` tạo các exchange/queue/binding với tên `demo.*` để tránh nhầm với hệ thống thật. Chương trình chỉ publish, **không chạy consumer**, giúp bạn quan sát routing dễ hơn qua Management UI.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SelectiveRoutingDemo {
    private static final String RPC_DIRECT = "demo.rpc.direct";
    private static final String ORDERS_TOPIC = "demo.orders.topic";
    private static final String REPORT_HEADERS = "demo.reports.headers";

    private static void queue(Channel channel, String name) throws IOException {
        channel.queueDeclare(name, true, false, false, null);
    }

    private static void publish(
            Channel channel,
            String exchange,
            String routingKey,
            Map<String, Object> headers,
            String json) throws IOException {

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .messageId(UUID.randomUUID().toString())
                .headers(headers)
                .build();

        channel.basicPublish(
                exchange, routingKey, properties,
                json.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI", "amqp://guest:guest@localhost:5672/%2F");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // DIRECT: dispatch RPC request theo tên thao tác.
            channel.exchangeDeclare(RPC_DIRECT, BuiltinExchangeType.DIRECT, true);
            queue(channel, "demo.rpc.pricing");
            queue(channel, "demo.rpc.tax");
            channel.queueBind("demo.rpc.pricing", RPC_DIRECT, "pricing.quote");
            channel.queueBind("demo.rpc.tax", RPC_DIRECT, "tax.calculate");

            // TOPIC: route sự kiện theo miền / vùng / trạng thái.
            channel.exchangeDeclare(ORDERS_TOPIC, BuiltinExchangeType.TOPIC, true);
            queue(channel, "demo.orders.billing");
            queue(channel, "demo.orders.audit");
            channel.queueBind(
                    "demo.orders.billing", ORDERS_TOPIC, "orders.*.paid");
            channel.queueBind(
                    "demo.orders.audit", ORDERS_TOPIC, "orders.#");

            // HEADERS: lọc theo nhiều thuộc tính độc lập với routing key.
            channel.exchangeDeclare(
                    REPORT_HEADERS, BuiltinExchangeType.HEADERS, true);
            queue(channel, "demo.reports.vn.pdf");
            queue(channel, "demo.reports.special");
            channel.queueBind(
                    "demo.reports.vn.pdf", REPORT_HEADERS, "",
                    Map.of("x-match", "all", "region", "VN", "format", "pdf"));
            channel.queueBind(
                    "demo.reports.special", REPORT_HEADERS, "",
                    Map.of("x-match", "any", "tier", "premium", "region", "SG"));

            // Xác nhận broker xử lý publish.
            channel.confirmSelect();

            publish(channel, RPC_DIRECT, "pricing.quote", Map.of(),
                    "{\"requestId\":\"r-001\",\"sku\":\"BOOK-1\"}");

            publish(channel, ORDERS_TOPIC, "orders.vn.paid", Map.of(),
                    "{\"eventId\":\"e-001\",\"orderId\":\"O-101\"}");

            publish(channel, REPORT_HEADERS, "",
                    Map.of("region", "VN", "format", "pdf", "tier", "standard"),
                    "{\"reportId\":\"rep-001\"}");

            publish(channel, REPORT_HEADERS, "",
                    Map.of("region", "TH", "format", "csv", "tier", "premium"),
                    "{\"reportId\":\"rep-002\"}");

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Declared topology and published 4 messages");
        }
    }
}
```

**Kết quả mong đợi** nếu không có consumer đang chạy:

| Queue | Số message mới dự kiến | Vì sao |
| --- | ---: | --- |
| `demo.rpc.pricing` | 1 | `pricing.quote` khớp direct binding |
| `demo.rpc.tax` | 0 | Không publish `tax.calculate` |
| `demo.orders.billing` | 1 | `orders.vn.paid` khớp `orders.*.paid` |
| `demo.orders.audit` | 1 | `orders.vn.paid` khớp `orders.#` |
| `demo.reports.vn.pdf` | 1 | `rep-001` có `region=VN` và `format=pdf` |
| `demo.reports.special` | 1 | `rep-002` có `tier=premium` |

Những con số này là **message mới của một lần chạy trong vhost test sạch**; chạy lại chương trình sẽ tích lũy message nếu không có consumer/TTL, nên số tổng ở Management UI có thể lớn hơn. Việc publisher nhận confirm không tự chứng minh một message đã route đến queue mong muốn.

## 8. Gắn selective routing với RPC request/reply

Trong hệ thống RPC qua RabbitMQ, có **hai bài toán riêng biệt**:

1. Đưa **request** đến đúng service xử lý. Ví dụ, client gửi `pricing.quote` tới direct exchange `rpc.requests`, rồi exchange route vào queue `rpc.pricing`.
2. Đưa **response** về đúng client và đúng request. Server không suy ra địa chỉ trả lời từ binding key; nó dựa vào hai thuộc tính `replyTo` và `correlationId`.

```mermaid
sequenceDiagram
    participant C as Pricing RPC client
    participant X as rpc.requests (direct)
    participant Q as rpc.pricing
    participant W as Pricing worker
    participant R as Callback queue
    C->>R: Tạo queue reply / đăng ký consumer
    C->>X: routingKey=pricing.quote<br/>replyTo=callbackQueue<br/>correlationId=req-123
    X->>Q: Khớp binding pricing.quote
    Q->>W: Delivery request
    W->>R: Publish reply qua default exchange<br/>routingKey=replyTo<br/>correlationId=req-123
    R->>C: Response req-123
```

| Thành phần RPC | Mục đích | Ví dụ |
| --- | --- | --- |
| Request exchange và key | Chọn nhóm worker thực hiện lệnh | `rpc.requests` + `pricing.quote` |
| Request queue | Chứa request cho worker có năng lực phù hợp | `rpc.pricing` |
| `replyTo` | Địa chỉ queue/endpoint nhận response | `amq.gen-...` |
| `correlationId` | Ghép response về request đang chờ | `req-123` |
| Timeout/deadline | Tránh client chờ mãi khi worker hoặc reply bị lỗi | 3 giây |
| Request ID nghiệp vụ | Giúp idempotency khi request bị phát lại | UUID ổn định |

### Ví dụ Java gửi request

Đoạn sau giả định `channel` là channel đã mở, và direct exchange `rpc.requests`/queue `rpc.pricing` đã được khai báo. Đây là ví dụ minh họa địa chỉ request và reply, chưa phải RPC client production với pending futures và timeout.

```java
String callbackQueue = channel.queueDeclare().getQueue();
String correlationId = UUID.randomUUID().toString();

// Đăng ký consumer reply trước khi gửi request.
channel.basicConsume(
        callbackQueue,
        true,
        (tag, reply) -> {
            if (correlationId.equals(reply.getProperties().getCorrelationId())) {
                System.out.println("RPC response: " +
                        new String(reply.getBody(), StandardCharsets.UTF_8));
            }
        },
        tag -> { });

AMQP.BasicProperties requestProps = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .replyTo(callbackQueue)
        .correlationId(correlationId)
        .messageId(correlationId)
        .build();

channel.basicPublish(
        "rpc.requests", "pricing.quote", requestProps,
        "{\"sku\":\"BOOK-1\"}".getBytes(StandardCharsets.UTF_8));
```

Khi worker nhận request, nó lấy `replyTo` và `correlationId` trong message properties rồi gửi kết quả:

```java
// Giả sử delivery là request đã nhận tại pricing worker.
String replyQueue = delivery.getProperties().getReplyTo();
String requestCorrelation = delivery.getProperties().getCorrelationId();

if (replyQueue != null && !replyQueue.isBlank()) {
    AMQP.BasicProperties responseProps = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .correlationId(requestCorrelation)
            .build();

    // Default exchange tự route bằng tên queue trong replyTo.
    channel.basicPublish(
            "", replyQueue, responseProps,
            "{\"priceMinor\":129900}".getBytes(StandardCharsets.UTF_8));
}
```

Những lưu ý khi triển khai thật:

- Dùng **một callback queue trên một RPC client** cho nhiều request thường tốt hơn tạo queue cho mỗi request; dùng map `correlationId -> pending future` để quản lý response.
- Client cần timeout, dọn trạng thái của request hết hạn và bỏ qua response đến muộn hoặc trùng.
- Worker phải xử lý request **idempotent** vì broker có thể giao lại nếu lỗi trước khi ack. Cần xác nhận cách gửi reply trước khi ack request, tùy yêu cầu tin cậy.
- Queue callback do `queueDeclare()` không tham số tạo là **exclusive, auto-delete, non-durable**; nó biến mất khi connection sở hữu đóng.
- **Direct Reply-To** là một tính năng tối ưu đường reply của RabbitMQ (`amq.rabbitmq.reply-to`), **khác** với loại `direct exchange` dùng để route request.

RPC có coupling thời gian: client thường cần đợi worker trả lời. Nếu kết quả không cần ngay, pipeline sự kiện bất đồng bộ có thể phù hợp hơn việc giữ một request chờ lâu.

## 9. Cấu hình tương đương với Spring AMQP

Với Spring Boot `spring-boot-starter-amqp`, có thể khai báo ba loại exchange, queue và binding bằng bean; `RabbitAdmin` phụ trách auto-declare khi kết nối và cấu hình phù hợp.

```java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.HeadersExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SelectiveRoutingTopology {
    @Bean
    DirectExchange rpcDirect() {
        return new DirectExchange("demo.rpc.direct", true, false);
    }

    @Bean
    Queue pricingQueue() {
        return QueueBuilder.durable("demo.rpc.pricing").build();
    }

    @Bean
    Binding pricingBinding() {
        return BindingBuilder.bind(pricingQueue())
                .to(rpcDirect()).with("pricing.quote");
    }

    @Bean
    TopicExchange ordersTopic() {
        return new TopicExchange("demo.orders.topic", true, false);
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable("demo.orders.audit").build();
    }

    @Bean
    Binding auditBinding() {
        return BindingBuilder.bind(auditQueue())
                .to(ordersTopic()).with("orders.#");
    }

    @Bean
    HeadersExchange reportsHeaders() {
        return new HeadersExchange("demo.reports.headers", true, false);
    }

    @Bean
    Queue vnPdfQueue() {
        return QueueBuilder.durable("demo.reports.vn.pdf").build();
    }

    @Bean
    Binding vnPdfBinding() {
        return new Binding(
                vnPdfQueue().getName(),
                Binding.DestinationType.QUEUE,
                reportsHeaders().getName(),
                "",
                Map.of("x-match", "all", "region", "VN", "format", "pdf"));
    }
}
```

Đây là một tập binding tối thiểu để thấy cú pháp cho từng loại, không phải toàn bộ topology của ví dụ Java Client ở phần 7. Các lần gọi method `@Bean` nội bộ hoạt động như truy cập bean khi giữ `@Configuration` mặc định (`proxyBeanMethods=true`); nếu tắt proxy, dùng dependency injection để tránh khởi tạo instance phụ.

Spring `RabbitTemplate` gửi message qua exchange/key. Với headers exchange, dùng message post-processor để gắn headers:

```java
rabbitTemplate.convertAndSend(
        "demo.reports.headers",
        "",
        "{\"reportId\":\"rep-001\"}",
        message -> {
            message.getMessageProperties().setContentType("application/json");
            message.getMessageProperties().setHeader("region", "VN");
            message.getMessageProperties().setHeader("format", "pdf");
            return message;
        });
```

Trong hệ thống thật, dùng `MessageConverter` JSON đã thống nhất, validation và schema version phù hợp. Với RPC Spring AMQP, `RabbitTemplate.convertSendAndReceive(...)` hỗ trợ request/reply; cấu hình timeout, cơ chế correlation và đường reply theo nhu cầu thay vì tự quản lý mọi callback queue khi không cần thiết.

## 10. Phát hiện message không route được

Không có binding phù hợp là tình huống khác với broker mất kết nối. Nếu exchange tồn tại nhưng không route được message tới queue nào:

- `mandatory=false` (mặc định): broker có thể bỏ message; nếu có alternate exchange, message có thể được route theo đường đó.
- `mandatory=true`: broker gửi `basic.return` cho publisher khi không có queue đích phù hợp; ứng dụng phải đăng ký returned-message callback.
- Publisher confirm xác nhận broker đã xử lý publish, **không tự chứng minh message được route đến queue cần thiết**. Một message unroutable vẫn có thể được confirm.

Ví dụ Java Client dùng returned-message listener:

```java
// Thiết lập callback trước khi publish. Channel đang mở.
channel.addReturnListener((
        int replyCode, String replyText,
        String exchange, String routingKey,
        AMQP.BasicProperties properties, byte[] body) -> {
    System.err.printf(
            "UNROUTABLE exchange=%s routingKey=%s code=%d reason=%s%n",
            exchange, routingKey, replyCode, replyText);
});

channel.confirmSelect();
channel.basicPublish(
        "demo.rpc.direct",
        "unknown.command",
        true, // mandatory
        new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .messageId(UUID.randomUUID().toString())
                .build(),
        "{\"requestId\":\"r-unroutable\"}"
                .getBytes(StandardCharsets.UTF_8));

channel.waitForConfirmsOrDie(5_000);
```

Đăng ký listener trước khi gửi và dùng `messageId`/correlation ID để liên hệ kết quả. Trong production, cần lưu message không route vào luồng xử lý lỗi hoặc outbox/retry có kiểm soát, không chỉ log. Với Spring Boot, có thể bật `spring.rabbitmq.publisher-returns=true` và `spring.rabbitmq.template.mandatory=true` rồi cấu hình callback ở `RabbitTemplate`.

**Lưu ý:** Publish vào **exchange không tồn tại** gây lỗi AMQP ở cấp channel; đó không phải trường hợp `basic.return` của một exchange có tồn tại nhưng không có route. Sau lỗi channel, cần sửa topology và mở channel mới.

## 11. Thiết kế và vận hành an toàn

### Routing contract phải ổn định

Mỗi nhóm service nên thống nhất tên exchange, **loại exchange**, cấu trúc routing key, danh mục header, giá trị cho phép, kiểu dữ liệu và ownership của queue/binding. Đổi `orders.vn.paid` thành `orders.vn.mobile.paid` mà không thay binding `orders.*.paid` sẽ làm consumer billing không còn nhận sự kiện tương ứng.

### Routing không phải phân quyền

Publisher có thể tự gắn header `region=VN` hay `tier=premium`. Headers exchange chỉ dùng chúng để định tuyến, **không chứng minh** client có quyền truy cập một tenant hay thao tác đặc quyền. Cần kiểm tra quyền vhost/exchange, TLS, identity, authorization và validation ở consumer.

### Durability không tự bảo đảm xử lý thành công

`durable=true` làm định nghĩa exchange/queue tồn tại qua broker restart, nhưng độ tin cậy message còn phụ thuộc message persistence, queue type, publisher confirms, acknowledgements và chính sách retry. Với sự kiện hoặc RPC request quan trọng, nên kết hợp:

1. Queue durable hoặc quorum queue nếu phù hợp đặc tính replication và vận hành.
2. Persistent messages cùng publisher confirms.
3. `mandatory`/return hoặc alternate exchange khi không được phép route rỗng.
4. Manual ack hoặc container ack sau khi xử lý thành công.
5. Idempotency, retry hữu hạn và DLQ để cách ly lỗi.

Direct dễ quản lý cho thao tác cố định; topic phù hợp với routing-key convention; headers tiện cho điều kiện AND/OR nhưng dễ mismatch kiểu. Không nên mặc định headers luôn nhanh/chậm hơn các loại khác: benchmark dựa trên số binding, kiểu dữ liệu và tải thực.

## 12. Chẩn đoán lỗi định tuyến

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Direct không route | Chuỗi khác chính tả/chữ hoa, tưởng có wildcard | So sánh đúng từng ký tự routing key và binding |
| Topic không nhận `orders.vn.mobile.paid` | `orders.*.paid` chỉ khớp đúng một token | Đếm các từ tách bằng dấu chấm |
| Topic nhận quá nhiều | Bind `#` hoặc `orders.#` quá rộng | Kiểm tra binding trên Management UI |
| Headers không route | Thiếu header, `x-match` sai, loại/giá trị không khớp | Đối chiếu `headers` và binding arguments |
| Publisher confirm nhưng queue rỗng | Có thể message không route hoặc consumer đã lấy ngay | Kiểm tra returns, binding, queue và consumer |
| RPC timeout | Request không route, worker lỗi, `replyTo` sai hoặc reply trễ | Kiểm tra cả request và response path |
| Hai nhóm cần bản độc lập nhưng không thấy | Cùng dùng một queue nên consumer cạnh tranh | Tạo queue riêng cho mỗi nhóm |
| `406 PRECONDITION_FAILED` khi declare | Exchange cùng tên đã có loại/thuộc tính khác | Sửa hợp đồng topology, migration có kiểm soát |
| `404 NOT_FOUND` và channel đóng | Exchange/queue không tồn tại | Xác minh vhost, bootstrap, tạo channel mới |

Thứ tự điều tra hiệu quả: **vhost → exchange name/type → bindings → routing key/headers thực tế → queue → consumer**.

## 13. Bài thực hành

**Chuẩn bị:** RabbitMQ test, Java 11+ cùng `com.rabbitmq:amqp-client` hoặc Spring Boot `spring-boot-starter-amqp`, một vhost riêng và Management UI nếu có.

### Thực hành A — Direct

1. Chạy `SelectiveRoutingDemo`; kiểm tra `demo.rpc.direct` loại direct.
2. Gửi `pricing.quote`, `tax.calculate`, `pricing.quote.v2`.
3. Ghi nhận queue nào nhận từng message, vì sao `pricing.quote.v2` không tự khớp `pricing.quote`.
4. Bật mandatory và return listener cho key không tồn tại, kiểm tra returned message.

### Thực hành B — Topic

1. Gửi `orders.vn.paid`, `orders.us.failed`, `orders.paid`, `orders.vn.mobile.paid`.
2. Dự đoán và đối chiếu kết quả theo `orders.*.paid` và `orders.#`.
3. Thay một binding bằng `orders.#` trong vhost test, quan sát phạm vi message thay đổi.

### Thực hành C — Headers

1. Gửi các trường hợp trong bảng so khớp phần 5.
2. Với `x-match=all`, xác nhận thiếu `format` sẽ không route.
3. Với `x-match=any`, xác nhận `tier=premium` hoặc `region=SG` đủ để route.
4. Đổi `region=VN` thành `region=vn` hoặc đổi loại dữ liệu của header; kiểm tra kết quả khác nhau.
5. Giữ nguyên JSON body nhưng thay headers để chứng minh broker route theo headers, **không parse body**.

### Thực hành D — Request/reply

1. Tạo worker giả lập ở `demo.rpc.pricing`.
2. Tạo callback queue, gửi request với `replyTo` và `correlationId`.
3. Worker publish reply qua default exchange đến queue được chỉ định trong `replyTo`.
4. Client lọc theo correlation ID, bổ sung timeout và xử lý duplicate response.
5. Mô phỏng worker ngừng trước reply và giải thích vì sao client phải có timeout.

**Tiêu chí đạt:** Bạn dự đoán đúng queue được chọn cho từng message, phân biệt direct/topic/headers, và giải thích được request routing khác reply routing.

## 14. Câu hỏi tự kiểm tra

1. Vì sao direct không hiểu `pricing.*` như wildcard?
2. `orders.*.paid` và `orders.#` khớp những key nào khác nhau?
3. Trong topic exchange, `#` có thể khớp **0 từ** không?
4. Headers exchange có dùng `contentType` hay nội dung JSON body để match `format=pdf` không?
5. `x-match=all` và `x-match=any` khác nhau thế nào?
6. Vì sao `"VN"` và `"vn"` không được coi là giống nhau?
7. Một queue có hai binding cùng khớp một message thì có nhận hai bản không?
8. Hai service muốn nhận bản độc lập nên chia sẻ một queue hay tạo queue riêng?
9. Routing key request, `replyTo` và `correlationId` có trách nhiệm gì khác nhau?
10. Vì sao publisher confirm thành công không chứng minh message tới đúng queue?
11. Khi nào nên dùng `mandatory=true` và return handler?
12. Vì sao routing bằng header không phải cơ chế phân quyền tenant?

## Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): các loại exchange, bindings và default exchange.
- [RabbitMQ — Routing tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchange và exact-match routing.
- [RabbitMQ — Topics tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java): wildcard `*` và `#`.
- [AMQP 0-9-1 specification](https://www.rabbitmq.com/resources/specs/amqp0-9-1.pdf): headers exchange, `x-match=all/any` và bỏ qua routing key.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `exchangeDeclare`, `queueBind`, `basicPublish` và returns.
- [RabbitMQ — RPC tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): request/reply, `replyTo` và `correlationId`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, publisher confirms và unroutable.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): khai báo topology với Java beans và `RabbitAdmin`.

**Ghi nhớ:** **Direct** chọn queue theo routing key chính xác, **topic** dùng wildcard `*`/`#` trên các từ phân cách bằng dấu chấm, còn **headers** khớp thuộc tính theo `x-match=all/any`. Trong RPC, exchange giúp chọn **worker nhận request**, còn `replyTo` và `correlationId` xác định **đường reply và cách ghép kết quả**. Selective routing phải đi cùng kiểm soát unroutable, confirms, acknowledgements và idempotency để vận hành đáng tin cậy.
