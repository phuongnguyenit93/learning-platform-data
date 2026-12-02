# Gửi nhận bất đồng bộ và giới hạn của gọi HTTP đồng bộ

Trong một hệ thống nhỏ, gọi HTTP từ dịch vụ này sang dịch vụ khác thường là cách dễ hiểu nhất để phối hợp công việc. Tuy nhiên, khi một yêu cầu phải đi qua nhiều dịch vụ, hoặc có những tác vụ kéo dài mà người dùng không cần chờ kết quả ngay, chuỗi lời gọi đồng bộ bắt đầu bộc lộ giới hạn. RabbitMQ giúp tách thời điểm **phát sinh công việc** khỏi thời điểm **xử lý công việc**, thông qua exchange, queue, binding và consumer.

Bài học này tập trung vào quyết định kiến trúc: **khi nào tiếp tục gọi HTTP đồng bộ, khi nào nên gửi thông điệp bất đồng bộ qua RabbitMQ, và điều gì phải bổ sung để hệ thống thực sự đáng tin cậy**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

- Phân biệt **giao tiếp đồng bộ/bất đồng bộ** với **giao thức HTTP/AMQP**; hiểu rằng HTTP cũng có thể được dùng cho quy trình bất đồng bộ.
- Giải thích giới hạn của chuỗi HTTP đồng bộ về độ trễ, phụ thuộc sẵn sàng, tài nguyên, timeout và tải đột biến.
- Mô tả luồng publisher → exchange → binding → queue → consumer trong RabbitMQ.
- Thiết kế luồng xử lý đơn hàng mà API trả phản hồi sớm, còn các tác vụ hậu xử lý được thực hiện riêng.
- Nhận biết các rủi ro của truyền thông điệp: gửi không thành công, định tuyến sai, xử lý lặp, xử lý chậm, thứ tự không chắc chắn và lỗi kéo dài.
- Chọn các biện pháp căn bản như publisher confirm, consumer acknowledgement, idempotency, transactional outbox, retry có giới hạn, dead-letter queue và quan sát hàng đợi.

## 2. Gọi HTTP đồng bộ hoạt động như thế nào?

Trong kiểu giao tiếp **request–response đồng bộ**, bên gọi gửi yêu cầu và chờ bên được gọi phản hồi trước khi tiếp tục phần công việc phụ thuộc vào kết quả đó.

Ví dụ, dịch vụ đơn hàng phải lần lượt gọi dịch vụ kho và dịch vụ thông báo trước khi trả kết quả cho khách hàng:

```mermaid
sequenceDiagram
    participant C as Khách hàng
    participant O as Order API
    participant I as Inventory API
    participant N as Notification API

    C->>O: POST /orders
    O->>I: HTTP kiểm tra/giữ hàng
    I-->>O: Kết quả giữ hàng
    O->>N: HTTP gửi email
    N-->>O: Kết quả gửi
    O-->>C: Phản hồi tạo đơn
```

Đây là cách hợp lý nếu **kết quả của từng bước thật sự cần thiết** để quyết định có chấp nhận yêu cầu hay không. Chẳng hạn, trước khi xác nhận một giao dịch thanh toán tức thời, API có thể cần biết ngay giao dịch đã được nhà cung cấp thanh toán chấp nhận hay từ chối.

Vấn đề nảy sinh khi những công việc không cần thiết cho phản hồi ban đầu, như gửi email hoặc cập nhật phân tích, cũng nằm trong đường xử lý đồng bộ.

### 2.1. Độ trễ bị cộng dồn

Giả sử một yêu cầu có ba bước tuần tự với thời gian minh họa như sau:

| Công việc | Thời gian giả định |
|---|---:|
| Tạo đơn hàng trong cơ sở dữ liệu | 80 ms |
| Gọi dịch vụ kho | 220 ms |
| Gọi dịch vụ email | 500 ms |
| **Tổng thời gian chờ tối thiểu (chưa tính mạng và xử lý khác)** | **800 ms** |

Nếu dịch vụ email đột ngột mất 5 giây để phản hồi, khách hàng có thể phải chờ thêm 5 giây mặc dù bản ghi đơn hàng đã tạo xong. Với các lời gọi song song, độ trễ thường phụ thuộc vào nhánh chậm nhất thay vì tổng tất cả nhánh; tuy nhiên yêu cầu vẫn phải chờ các kết quả mà API quy định là bắt buộc.

Quan trọng hơn, **độ trễ ở phân vị cao** (p95, p99) của các hệ thống phụ thuộc có thể khiến một tỷ lệ nhỏ yêu cầu trở nên rất chậm, ngay cả khi thời gian trung bình có vẻ tốt.

### 2.2. Sự cố lan truyền theo chuỗi phụ thuộc

Khi Order API bắt buộc phải gọi Inventory API và Notification API để hoàn tất một request, lỗi hoặc timeout ở một dịch vụ có thể khiến toàn bộ request thất bại.

Để hình dung, nếu bốn thành phần bắt buộc đều có xác suất thành công độc lập là 99% trong một yêu cầu, xác suất cả bốn cùng thành công chỉ khoảng:

```text
0,99 × 0,99 × 0,99 × 0,99 ≈ 96,06%
```

Đây chỉ là **mô hình minh họa**, vì xác suất lỗi thực tế thường có tương quan và khả năng retry, cân bằng tải, dự phòng cũng ảnh hưởng kết quả. Ý chính là: thêm phụ thuộc bắt buộc trên đường phản hồi có thể làm giảm khả năng thành công của toàn bộ thao tác.

### 2.3. Tốn tài nguyên khi chờ và khó chịu tải đột biến

Một HTTP request đang chờ có thể giữ các tài nguyên như kết nối, bộ nhớ, thread hoặc slot xử lý bất đồng bộ, tùy mô hình máy chủ. Khi hàng nghìn request cùng bị chậm bởi một dịch vụ phía sau, hệ thống có nguy cơ đầy connection pool, thread pool hoặc hàng chờ nội bộ. Nếu các thành phần tiếp tục retry dồn dập, hiện tượng quá tải có thể lan rộng.

Timeout là cần thiết để giới hạn thời gian chờ, nhưng cũng tạo ra tình huống khó xử lý:

> Client nhận timeout **không có nghĩa** thao tác ở server chắc chắn chưa diễn ra.

Ví dụ, server đã tạo đơn và commit dữ liệu, nhưng kết nối bị đứt trước khi gửi phản hồi. Nếu client gửi lại `POST /orders` mà không có khóa idempotency, hệ thống có thể tạo hai đơn giống nhau.

### 2.4. HTTP không đồng nghĩa với xử lý đồng bộ

HTTP chỉ là giao thức truyền yêu cầu và phản hồi. Một API HTTP hoàn toàn có thể:

1. Nhận tác vụ, lưu trạng thái và phản hồi `202 Accepted`.
2. Xử lý tác vụ ở worker riêng.
3. Cho client kiểm tra bằng `GET /jobs/{id}`, gửi webhook hoặc thông báo khi hoàn tất.

Vì thế, sự khác biệt cần nhận biết là **bên gọi có phải chờ công việc nghiệp vụ hoàn thành hay không**, chứ không phải cứ dùng HTTP là đồng bộ và cứ dùng RabbitMQ là bất đồng bộ.

## 3. RabbitMQ thay đổi luồng giao tiếp ra sao?

RabbitMQ là **message broker**: publisher gửi thông điệp đến một **exchange**; exchange áp dụng **binding** để định tuyến thông điệp đến một hoặc nhiều **queue**; consumer nhận thông điệp từ queue và xử lý.

Một thiết kế cho sự kiện `OrderCreated` có thể như sau:

```mermaid
flowchart LR
    C["Khách hàng"] -->|"POST /orders"| API["Order API"]
    API --> DB[("Đơn hàng + outbox")]
    DB --> P["Outbox publisher"]
    P -->|"order.created"| X{"Topic exchange<br/>orders.events"}
    X -->|"binding: order.created"| Q1[("inventory.reserve")]
    X -->|"binding: order.created"| Q2[("notification.email")]
    Q1 --> I["Inventory consumer"]
    Q2 --> N["Email consumer"]
```

Các khái niệm trong sơ đồ:

| Thành phần | Vai trò |
|---|---|
| **Publisher / producer** | Tạo và gửi thông điệp mô tả sự kiện hoặc yêu cầu xử lý. |
| **Exchange** | Nhận thông điệp từ publisher, xác định các queue đích theo loại exchange và binding. |
| **Routing key** | Giá trị publisher gắn vào thông điệp, ví dụ `order.created`, để exchange sử dụng khi định tuyến. |
| **Binding** | Quy tắc kết nối exchange với queue. Với topic exchange, binding có thể dùng mẫu như `order.*`. |
| **Queue** | Lưu thông điệp chờ consumer nhận, trong giới hạn tài nguyên và chính sách của broker. |
| **Consumer** | Nhận thông điệp, thực hiện nghiệp vụ và xác nhận kết quả xử lý với broker. |

Trong ví dụ này, hai queue khác nhau cùng được bind với routing key `order.created`. Một sự kiện tạo đơn có thể đi đến cả consumer kho lẫn consumer email. Các consumer hoạt động độc lập: email chậm không nhất thiết kéo dài thời gian Order API trả lời, và cũng không chặn việc xử lý của consumer kho.

Cần phân biệt hai cách thiết kế:

- **Một queue, nhiều consumer cùng đọc:** thông thường mỗi thông điệp được phân phối cho một consumer trong nhóm đang cạnh tranh xử lý. Cách này phù hợp để chia tải cho **cùng một loại công việc**.
- **Nhiều queue cùng nhận bản sao từ exchange:** mỗi queue nhận thông điệp được định tuyến đến nó, cho phép **nhiều nghiệp vụ độc lập** cùng phản ứng với sự kiện.

RabbitMQ có các exchange kiểu `direct`, `topic`, `fanout` và `headers`. Bài này dùng `topic` để thấy rõ mối quan hệ giữa routing key và binding; lựa chọn exchange cụ thể phụ thuộc cách phân phối mong muốn.

## 4. Luồng xử lý đơn hàng bất đồng bộ

Giả sử nghiệp vụ yêu cầu: lưu đơn hàng ngay, sau đó giữ hàng trong kho và gửi email. Việc hoàn tất gửi email **không phải** điều kiện để API xác nhận đã tạo bản ghi đơn.

Một luồng đáng tin cậy hơn có thể diễn ra như sau:

1. Client gửi `POST /orders`, kèm khóa idempotency nếu thao tác có nguy cơ gửi lại.
2. Order API kiểm tra dữ liệu, ghi bản ghi đơn hàng và một bản ghi **outbox event** trong **cùng giao dịch cơ sở dữ liệu**.
3. Khi giao dịch commit thành công, API trả kết quả tạo đơn với trạng thái nghiệp vụ phù hợp, ví dụ `PENDING_INVENTORY`.
4. Outbox publisher đọc sự kiện chưa gửi, publish đến exchange `orders.events` với routing key `order.created`.
5. RabbitMQ định tuyến sự kiện đến queue của kho và email qua các binding.
6. Mỗi consumer xử lý công việc riêng, lưu kết quả nghiệp vụ rồi xác nhận (ack) thông điệp. Nếu thất bại, hệ thống áp dụng chính sách retry hoặc dead-letter đã cấu hình.
7. Client có thể tra cứu trạng thái đơn hàng khi cần. Một sự kiện khác như `InventoryReserved` hoặc `InventoryRejected` có thể giúp dịch vụ đơn hàng cập nhật trạng thái tiếp theo.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant D as Order DB
    participant P as Outbox publisher
    participant R as RabbitMQ
    participant I as Inventory consumer
    participant N as Email consumer

    C->>O: POST /orders
    O->>D: Transaction: lưu order và outbox
    D-->>O: Commit thành công
    O-->>C: 201 Created, inventoryStatus=PENDING
    P->>D: Đọc outbox chưa gửi
    P->>R: Publish OrderCreated
    R-->>P: Publisher confirm
    R->>I: Giao thông điệp từ queue kho
    R->>N: Giao thông điệp từ queue email
    I->>I: Giữ hàng, chống xử lý lặp
    I-->>R: Consumer ack
    N->>N: Gửi email, chống xử lý lặp
    N-->>R: Consumer ack
```

Trong sơ đồ, trình tự hai consumer chỉ mang tính mô tả; việc xử lý thực tế có thể diễn ra song song hoặc khác thứ tự. Việc publisher nhận confirm cũng **không đồng nghĩa** consumer đã hoàn tất nghiệp vụ.

### 4.1. Trả mã HTTP nào?

Nếu tài nguyên đơn hàng **đã được tạo và lưu bền vững**, API có thể phản hồi:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{
  "orderId": 123,
  "inventoryStatus": "PENDING",
  "notificationStatus": "PENDING"
}
```

Nếu API **chỉ tiếp nhận yêu cầu để xử lý sau** và tài nguyên cuối cùng chưa được tạo, `202 Accepted` thường phù hợp hơn, kèm ID công việc hoặc đường dẫn để kiểm tra tiến độ. Không nên mặc định dùng `202` cho mọi hệ thống có RabbitMQ: mã HTTP phải phản ánh **điều đã hoàn tất tại thời điểm trả lời**.

### 4.2. Thiết kế nội dung thông điệp

Thông điệp nên đủ dữ liệu để consumer hiểu sự kiện, nhưng tránh đưa thông tin nhạy cảm hoặc toàn bộ đối tượng có thể thay đổi lớn. Ví dụ:

```json
{
  "eventId": "31c57d68-4fbd-4b89-83d1-6243baea62df",
  "eventType": "OrderCreated",
  "version": 1,
  "orderId": 123,
  "occurredAt": "2026-11-28T03:00:00Z",
  "correlationId": "req-77b",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
```

- `eventId`: định danh duy nhất của sự kiện để phát hiện xử lý lặp.
- `eventType` và `version`: xác định loại sự kiện và phiên bản hợp đồng thông điệp.
- `orderId`: khóa tham chiếu đến nghiệp vụ.
- `occurredAt`: thời điểm sự kiện phát sinh; không phải cam kết về thời điểm consumer sẽ xử lý.
- `correlationId`: hỗ trợ truy vết xuyên các dịch vụ.
- `items`: dữ liệu cần thiết cho consumer; chỉ đưa dữ liệu thực sự cần thiết.

Một **event** như `OrderCreated` mô tả điều đã xảy ra. Một **command** như `ReserveInventory` thể hiện yêu cầu một bên thực hiện hành động. Cả hai có thể truyền qua RabbitMQ, nhưng tên, trách nhiệm và cách xử lý thất bại cần phù hợp ngữ nghĩa nghiệp vụ.

## 5. Minh họa bằng Java và Spring AMQP

Ví dụ tối thiểu sau sử dụng Spring Boot với dependency `spring-boot-starter-amqp` và một RabbitMQ server đã cấu hình kết nối. Đoạn mã cho thấy cách khai báo exchange, queue, binding, publisher và consumer; phần xử lý nghiệp vụ, xác thực, outbox và chính sách retry sẽ do ứng dụng bổ sung.

### 5.1. Khai báo topology

```java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {

    @Bean
    public TopicExchange orderEvents() {
        return ExchangeBuilder.topicExchange("orders.events")
                .durable(true)
                .build();
    }

    @Bean
    public Queue inventoryQueue() {
        return QueueBuilder.durable("inventory.reserve").build();
    }

    @Bean
    public Queue notificationQueue() {
        return QueueBuilder.durable("notification.email").build();
    }

    @Bean
    public Binding inventoryBinding(
            @Qualifier("inventoryQueue") Queue inventoryQueue,
            TopicExchange orderEvents) {
        return BindingBuilder.bind(inventoryQueue)
                .to(orderEvents)
                .with("order.created");
    }

    @Bean
    public Binding notificationBinding(
            @Qualifier("notificationQueue") Queue notificationQueue,
            TopicExchange orderEvents) {
        return BindingBuilder.bind(notificationQueue)
                .to(orderEvents)
                .with("order.created");
    }
}
```

Ở đây, `TopicExchange` nhận thông điệp có routing key `order.created` và định tuyến đến **hai queue**. `durable(true)` và `QueueBuilder.durable(...)` làm cho khai báo exchange/queue tồn tại qua lần khởi động lại broker theo khả năng lưu trữ của hệ thống; **chúng chưa đủ để bảo đảm mọi thông điệp được lưu bền vững**. Còn phải xét delivery mode của thông điệp, publisher confirm và cấu hình queue/broker.

### 5.2. Publisher gửi sự kiện

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String eventJson) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                eventJson
        );
    }
}
```

`eventJson` ở đây là chuỗi JSON đã được tạo và kiểm tra theo hợp đồng thông điệp. Khi truyền chuỗi như ví dụ, consumer có thể nhận `String` rồi tự parse; nếu chuyển sang gửi/nhận đối tượng Java, cần cấu hình message converter phù hợp.

**Lưu ý quan trọng:** phương thức `convertAndSend(...)` không tự bảo đảm rằng một nghiệp vụ ở consumer đã xử lý xong. Ở hệ thống production, publisher cần cơ chế theo dõi **publisher confirm**, phát hiện thông điệp **không được định tuyến** bằng mandatory return hoặc phương án tương đương, và retry an toàn khi publish thất bại.

### 5.3. Consumer nhận và xử lý

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryConsumer {
    private final InventoryService inventoryService;

    public InventoryConsumer(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(queues = "inventory.reserve")
    public void onOrderCreated(String eventJson) {
        inventoryService.reserveOnce(eventJson);
    }
}
```

`InventoryService.reserveOnce(...)` là **hàm nghiệp vụ do ứng dụng triển khai**, chịu trách nhiệm parse sự kiện, chống xử lý lặp và cập nhật kho. Với chế độ acknowledge `AUTO` thường dùng của Spring AMQP, listener container gửi acknowledgement sau khi listener xử lý thành công; nếu listener ném lỗi, hành vi từ chối, requeue hoặc dead-letter phụ thuộc cấu hình container và chính sách queue. Đừng nhầm `AUTO` của Spring container với chế độ broker `autoAck=true`, vì chúng có ý nghĩa khác nhau.

Khi yêu cầu kiểm soát chính xác thời điểm ack, có thể cấu hình acknowledgement thủ công, xử lý lỗi và gọi `basicAck` hoặc `basicNack` thông qua RabbitMQ Java client/Channel. Chỉ ack **sau khi** thay đổi nghiệp vụ cần thiết đã được ghi thành công.

### 5.4. Ví dụ về thời điểm trả lời

Ở thiết kế có outbox:

- Trong HTTP request: validate, lưu order và outbox bằng một giao dịch, rồi phản hồi.
- Ngoài HTTP request: publisher chuyển outbox thành thông điệp, consumer kho và email xử lý.
- Khi khách hàng hỏi trạng thái: Order API đọc dữ liệu trạng thái hiện tại; UI có thể hiển thị `PENDING`, `RESERVED` hoặc `REJECTED` theo nghiệp vụ.

Thao tác kho có thể thất bại sau khi HTTP trả `201`. Vì vậy, sản phẩm phải mô tả rõ rằng **đơn đã được tạo** chưa chắc đồng nghĩa **hàng đã được giữ thành công**.

## 6. So sánh HTTP đồng bộ và xử lý bất đồng bộ qua RabbitMQ

| Tiêu chí | Gọi HTTP đồng bộ | RabbitMQ bất đồng bộ |
|---|---|---|
| Kết quả trả cho bên phát sinh | Thường nhận kết quả trực tiếp trong một request | Thường chỉ biết yêu cầu/sự kiện đã được chấp nhận ở một giai đoạn; kết quả nghiệp vụ đến sau |
| Mức phụ thuộc thời gian | Bên gọi thường chờ bên được gọi | Producer và consumer không cần chạy cùng thời điểm |
| Khi consumer chậm | Nếu nằm trong đường gọi, có thể làm client chậm theo | Thông điệp có thể chờ trong queue; độ trễ xử lý nghiệp vụ vẫn tăng |
| Tải tăng đột biến | Dễ gây quá tải chuỗi dịch vụ nếu thiếu kiểm soát | Queue có thể hấp thụ tải **trong giới hạn dung lượng**; vẫn cần giới hạn và mở rộng consumer |
| Lỗi tạm thời | Thường phải trả lỗi/timeout hoặc retry trực tiếp | Có thể retry sau, điều phối dead-letter và xử lý bù |
| Mở rộng nhiều chức năng | Cần gọi thêm service hoặc xây cơ chế riêng | Exchange/binding có thể đưa một sự kiện đến nhiều queue độc lập |
| Tính nhất quán | Dễ hỏi kết quả ngay hơn nhưng không tự tạo giao dịch phân tán | Thường cần chấp nhận **eventual consistency** giữa các dịch vụ |
| Khả năng quan sát | Request trace, latency, HTTP status | Thêm queue depth, delivery rate, unacked, retry, dead-letter, consumer lag |
| Độ phức tạp vận hành | Tập trung ở timeout, retry, circuit breaker, service discovery | Thêm broker, topology, durability, ack, publisher confirm, idempotency và quy trình xử lý backlog |

**Không có mô hình nào tốt hơn trong mọi trường hợp.** HTTP đồng bộ thường đơn giản và thích hợp khi bên gọi cần kết quả ngay; RabbitMQ hữu ích khi công việc có thể được xử lý sau, nhiều bên cần nhận sự kiện, hoặc tải cần được điều tiết giữa các hệ thống.

## 7. RabbitMQ giải quyết được gì, và giới hạn ở đâu?

### 7.1. Tách phụ thuộc theo thời gian

Producer có thể tiếp tục sau khi thông điệp được broker chấp nhận theo mức bảo đảm đã cấu hình, thay vì chờ consumer hoàn thành. Consumer có thể tạm ngừng rồi chạy lại để xử lý phần thông điệp còn trong queue, miễn broker và queue được cấu hình, vận hành đủ bền vững.

Tuy vậy, producer **vẫn có thể bị chậm hoặc lỗi** khi kết nối RabbitMQ gián đoạn, broker áp dụng flow control, queue đầy, hoặc ứng dụng chờ publisher confirm. Bất đồng bộ không làm chi phí và sự cố biến mất; nó chuyển ranh giới phụ thuộc sang một nơi khác.

### 7.2. Hấp thụ tải có giới hạn

Ví dụ, trong 60 giây hệ thống nhận 1.000 thông điệp/giây nhưng consumer chỉ xử lý 600 thông điệp/giây. Nếu bỏ qua overhead và lỗi, backlog tăng khoảng:

```text
(1.000 - 600) × 60 = 24.000 thông điệp
```

Khi tải vào giảm còn 200 thông điệp/giây và consumer vẫn xử lý 600 thông điệp/giây, backlog có thể giảm với tốc độ ròng 400 thông điệp/giây, nên cần khoảng 60 giây để xử lý hết 24.000 thông điệp tồn trước đó.

Đây là tính toán gần đúng để thấy queue **đổi tải đỉnh thành thời gian chờ**. Nếu tốc độ nhận liên tục cao hơn tốc độ xử lý, queue sẽ tăng không giới hạn về mặt lý thuyết và cuối cùng chạm giới hạn bộ nhớ, đĩa hoặc chính sách. Phải thiết lập ngưỡng cảnh báo, giới hạn queue, kiểm soát tốc độ phát, độ đồng thời, prefetch và năng lực consumer.

### 7.3. Không bảo đảm chỉ xử lý đúng một lần

Trong cơ chế delivery có acknowledgement, tình huống thường gặp là:

1. Broker giao thông điệp cho consumer.
2. Consumer đã commit thay đổi vào database.
3. Kết nối mất trước khi broker nhận được ack.
4. Broker giao lại thông điệp cho một consumer khác.

Nếu consumer cứ trừ tồn kho mỗi lần nhận, một đơn có thể bị giữ hàng hai lần. Vì vậy, hệ thống thường chọn **at-least-once delivery** với xử lý **idempotent**: cùng một `eventId` được xử lý lặp vẫn chỉ tạo ra một tác động nghiệp vụ mong muốn.

Ví dụ ở mức thiết kế:

```text
BEGIN TRANSACTION
  INSERT (consumer_name, event_id) vào bảng processed_events
  nếu bản ghi đã tồn tại -> bỏ qua tác động nghiệp vụ
  nếu bản ghi mới -> thực hiện giữ hàng cho order_id
COMMIT
ACK thông điệp
```

Bảng `processed_events` phải có ràng buộc duy nhất phù hợp, và ghi dấu sự kiện cùng cập nhật kho cần được thực hiện **nguyên tử trong cùng phạm vi giao dịch** nếu dùng một cơ sở dữ liệu giao dịch. Với tác vụ bên ngoài như gửi email hay gọi cổng thanh toán, cần thêm khóa idempotency hoặc cơ chế chống lặp ở hệ thống đích. RabbitMQ tự nó không cung cấp bảo đảm **exactly-once end-to-end** cho mọi tác dụng phụ nghiệp vụ.

### 7.4. Không tự bảo đảm đúng thứ tự nghiệp vụ

Queue có thứ tự lưu và phân phối theo các quy tắc nhất định, nhưng nhiều consumer đồng thời, retry, redelivery và quá trình xử lý chênh lệch thời gian có thể làm **thứ tự hoàn thành** khác thứ tự phát sinh. Không nên giả định mọi sự kiện trên toàn hệ thống luôn được xử lý đúng thứ tự chỉ vì chúng đi qua RabbitMQ.

Nếu nghiệp vụ bắt buộc có thứ tự theo từng đơn hàng, hãy thiết kế phiên bản/sequence theo `orderId`, kiểm tra trạng thái trước khi áp dụng sự kiện, giới hạn song song theo khóa nghiệp vụ hoặc chọn cơ chế phân vùng/tuần tự thích hợp. Thứ tự là một yêu cầu nghiệp vụ cần xử lý rõ ràng.

### 7.5. Không tự bảo đảm dữ liệu không mất

Một publisher vừa commit đơn hàng vào database nhưng bị crash **trước khi publish** có thể khiến đơn tồn tại mà consumer không bao giờ nhận sự kiện. Gửi thông điệp trước khi commit database cũng có thể khiến consumer thấy sự kiện của một đơn chưa thực sự được ghi thành công.

Đó là lý do transactional outbox xuất hiện trong luồng ở Mục 4: order và bản ghi sự kiện được commit cùng nhau, sau đó publisher nền gửi lại an toàn. Outbox có thể gửi trùng khi chưa kịp ghi nhận confirm, vì vậy **outbox và idempotency ở consumer bổ trợ lẫn nhau**.

Độ bền sau khi publish còn phụ thuộc queue durable, thông điệp persistent, publisher confirm, kiểu queue (ví dụ quorum queue), tài nguyên, chính sách broker và vận hành cụm. Quorum queue giúp tăng khả năng chịu lỗi của queue nhờ sao chép dữ liệu giữa các node đủ điều kiện, nhưng đổi lại có chi phí và không thay thế cơ chế xử lý lỗi ở ứng dụng.

## 8. Những cơ chế tin cậy cần phân biệt

| Cơ chế | Giải quyết câu hỏi | Giới hạn cần nhớ |
|---|---|---|
| **Publisher confirm** | Broker đã chấp nhận/xử lý publish ở mức nào? | Không xác nhận consumer đã thực hiện nghiệp vụ; confirm dương không tự chứng minh có queue phù hợp nhận message |
| **Mandatory return / alternate exchange** | Thông điệp không được định tuyến vào queue mong muốn thì sao? | Cần bật/cấu hình và xử lý kết quả; chỉ gửi đến exchange hợp lệ chưa đủ |
| **Durable queue + persistent message** | Dữ liệu có khả năng được lưu qua sự cố broker không? | Cần xét xác nhận publish, kiểu queue, chính sách và failure mode cụ thể |
| **Consumer acknowledgement** | Broker có thể đánh dấu một delivery đã được xử lý và gỡ khỏi queue chưa? | Mất ack có thể dẫn đến redelivery; ack sớm có thể gây mất công việc |
| **Retry có giới hạn** | Lỗi tạm thời có được thử lại sau không? | Retry vô hạn gây vòng lặp, tăng tải và cản trở các thông điệp khác |
| **Dead-letter exchange/queue (DLX/DLQ)** | Thông điệp không xử lý được được chuyển đến đâu để điều tra/khắc phục? | Phải cấu hình routing và có quy trình theo dõi, xử lý hoặc phát lại |
| **Idempotency** | Giao lại thông điệp có gây nhân đôi tác động nghiệp vụ không? | Phải được thực thi ở tầng dữ liệu/ngoại vi phù hợp |
| **Transactional outbox** | Database đã commit nhưng publish bị lỗi thì xử lý thế nào? | Cần outbox relay, retry, cleanup, giám sát và idempotency |

**Publisher confirm khác consumer ack.** Confirm là phản hồi từ broker về thao tác publish; consumer ack là phản hồi về một lần giao thông điệp cho consumer. Hai cơ chế bảo vệ hai đoạn khác nhau của luồng dữ liệu.

### 8.1. Lỗi xử lý và chiến lược retry

Có thể phân loại:

- **Lỗi tạm thời:** API kho mất kết nối, database đang quá tải, dịch vụ phụ thuộc chưa sẵn sàng. Thử lại với backoff và số lần tối đa.
- **Lỗi lâu dài / không hợp lệ:** schema sai, đơn không tồn tại, dữ liệu không thể xử lý. Đưa vào luồng xử lý lỗi hoặc DLQ để điều tra thay vì lặp vô hạn.
- **Lỗi nghiệp vụ dự kiến:** không đủ hàng. Có thể là kết quả hợp lệ `InventoryRejected`, cần phát sự kiện/ghi trạng thái rõ ràng thay vì coi mọi lần từ chối đều là lỗi hệ thống.

Nếu consumer liên tục `nack(requeue=true)` ngay khi lỗi, cùng một thông điệp có thể quay lại lập tức và tạo **vòng lặp nóng**. Retry có độ trễ có thể được xây bằng queue retry + TTL + dead-letter routing, bộ lập lịch ở ứng dụng hoặc cơ chế hỗ trợ khác; cần xác định rõ số lần thử và điểm đến cuối cùng. Dead-letter không xuất hiện tự động nếu queue chưa được cấu hình tương ứng.

### 8.2. Mốc an toàn khi gửi và nhận

Phác thảo một số tình huống:

| Sự cố | Hậu quả có thể xảy ra | Biện pháp trọng tâm |
|---|---|---|
| Order DB commit, publisher crash | Sự kiện chưa được gửi | Transactional outbox và relay thử lại |
| Publisher gửi, mất phản hồi confirm | Không chắc broker đã nhận hay chưa | Publish lại an toàn, eventId cố định, consumer idempotent |
| Exchange nhận nhưng không có binding phù hợp | Không queue nào xử lý sự kiện | Kiểm tra topology, mandatory return/alternate exchange, theo dõi unroutable |
| Consumer xử lý thành công rồi mất kết nối trước ack | Thông điệp có thể được giao lại | Idempotency và ack sau commit |
| Consumer gặp lỗi dữ liệu liên tục | Backlog tăng hoặc thông điệp lặp vô hạn | Retry có giới hạn, DLQ, cảnh báo và công cụ replay có kiểm soát |
| Consumer chậm hơn tốc độ publish | Queue depth và thời gian chờ tăng | Giám sát, tăng năng lực xử lý, giới hạn tải, điều chỉnh prefetch |

## 9. Quan sát, bảo mật và vận hành trong thực tế

RabbitMQ có tác dụng khi đội vận hành biết **thông điệp đang ở đâu, mất bao lâu và vì sao không tiến triển**. Ít nhất nên theo dõi:

- Số thông điệp `ready` (đang chờ nhận) và `unacked` (đã giao nhưng chưa ack).
- Tốc độ publish, deliver, ack, redelivery và tốc độ xử lý thực tế của consumer.
- Độ tuổi thông điệp hoặc thời gian xử lý từ lúc phát sinh sự kiện đến khi nghiệp vụ hoàn tất.
- Số lượng consumer, mức sử dụng tài nguyên của broker, cảnh báo memory/disk alarm và dấu hiệu flow control.
- Số thông điệp vào DLQ, số lần retry, tỷ lệ lỗi nghiệp vụ và số outbox chưa gửi.
- `eventId`, `orderId`, `correlationId` trong log/trace để nối một HTTP request với toàn bộ luồng xử lý sau đó.

Độ sâu queue là một tín hiệu quan trọng nhưng **không đủ**: queue rỗng cũng có thể do publisher không gửi được; queue lớn có thể là tải đỉnh dự kiến hoặc consumer bị lỗi. Cần đối chiếu với tốc độ vào/ra và thời gian chờ mục tiêu.

Trong môi trường triển khai thực tế, cũng cần:

- Sử dụng tài khoản có quyền tối thiểu và vhost phù hợp; hạn chế truy cập management UI.
- Bảo vệ kết nối bằng TLS khi cần, quản lý secret tập trung, không hard-code mật khẩu vào mã nguồn.
- Đặt giới hạn queue, chính sách lưu trữ, TTL và dead-letter phù hợp với yêu cầu nghiệp vụ.
- Hiểu sự khác nhau giữa queue truyền thống và quorum queue khi cân nhắc độ bền, khả năng chịu lỗi, chi phí lưu trữ và vận hành cụm.
- Kiểm thử các tình huống broker mất kết nối, consumer crash, message trùng, message sai schema, backlog tăng và khởi động lại dịch vụ.

## 10. Nên chọn HTTP đồng bộ hay RabbitMQ?

Quyết định theo **yêu cầu kết quả** chứ không theo sở thích công nghệ.

| Tình huống | Hướng tiếp cận thường phù hợp | Lý do |
|---|---|---|
| Đăng nhập và cần biết thông tin xác thực ngay | HTTP đồng bộ | Client cần kết quả để quyết định bước tiếp theo |
| Tra cứu sản phẩm và số dư tồn kho hiện thời | HTTP đồng bộ hoặc cơ chế truy vấn chuyên biệt | Bên gọi cần dữ liệu để hiển thị ngay; phải xác định mức nhất quán |
| Gửi email sau khi tạo đơn | RabbitMQ bất đồng bộ | Không nên để thời gian gửi email chặn phản hồi tạo đơn |
| Cập nhật analytics khi khách hàng xem sản phẩm | RabbitMQ bất đồng bộ | Không cần thành công trước khi trả trang |
| Tạo đơn và giữ hàng | Kết hợp HTTP và sự kiện/command qua RabbitMQ | Có thể tạo đơn trạng thái chờ, sau đó cập nhật khi có kết quả giữ hàng |
| Xác thực khoản thanh toán để chấp nhận giao dịch tức thời | Thường cần bước đồng bộ có kiểm soát, hoặc quy trình trạng thái chờ rõ ràng | Không được thông báo “thanh toán thành công” khi hệ thống chưa có chứng cứ nghiệp vụ |
| Đồng bộ thay đổi sang nhiều hệ thống độc lập | RabbitMQ với queue riêng theo từng nghiệp vụ | Giảm phụ thuộc trực tiếp và cho phép mở rộng consumer |

Một ứng dụng tốt thường **kết hợp cả hai**. Client tiếp tục dùng HTTP để gửi yêu cầu và đọc trạng thái. Phần công việc độc lập hoặc có thể chờ được chuyển sang thông điệp bất đồng bộ.

### Bộ câu hỏi trước khi thiết kế

1. Kết quả nào người dùng **bắt buộc** phải biết trước khi HTTP trả lời?
2. Nếu tác vụ phụ thất bại, tác vụ chính có còn hợp lệ không? Nếu có, trạng thái chờ/thất bại được thể hiện thế nào?
3. Nếu cùng một thông điệp được giao hai lần, dữ liệu có bị trừ, cộng, gửi hoặc thanh toán hai lần không?
4. Nếu publisher hoặc broker không hoạt động, thông điệp được lưu ở đâu và ai chịu trách nhiệm gửi lại?
5. Backlog tối đa chấp nhận được là bao nhiêu, và sẽ báo động ở ngưỡng nào?
6. Cần xử lý đúng thứ tự theo đơn hàng, tài khoản hoặc khóa nghiệp vụ nào?
7. Ai theo dõi retry, DLQ và thực hiện replay sau khi sửa lỗi?

Nếu chưa trả lời được các câu hỏi này, việc thêm RabbitMQ có thể chỉ chuyển lỗi đồng bộ thành lỗi khó quan sát hơn.

## 11. Bài thực hành định hướng

**Bối cảnh:** một cửa hàng đang gọi HTTP đến hệ thống email ngay trong `POST /orders`. Khi email service chậm 10 giây, khách hàng cũng chờ 10 giây.

Hãy thực hiện theo thứ tự:

1. **Đo luồng hiện tại:** ghi nhận thời gian phản hồi `POST /orders` khi email service bình thường, chậm và không thể kết nối. Tách thời gian lưu DB khỏi thời gian gọi email.
2. **Chuyển email sang RabbitMQ:** tạo topic exchange `orders.events`, queue `notification.email` và binding `order.created`. Sau khi order và sự kiện outbox commit, trả HTTP response; outbox publisher gửi sự kiện cho consumer email.
3. **Kiểm tra tách phụ thuộc:** dừng consumer email trong lúc vẫn tạo đơn. Quan sát rằng đơn hàng được lưu, queue tích lũy thông điệp, rồi consumer tiếp tục xử lý khi chạy lại.
4. **Mô phỏng xử lý trùng:** để consumer thực hiện một phần công việc và mất kết nối trước ack. Xác minh cùng `eventId` không gây tác dụng phụ lặp nhờ idempotency.
5. **Mô phỏng message lỗi:** gửi payload thiếu trường bắt buộc; áp dụng retry có giới hạn và đưa sang DLQ theo cấu hình; kiểm tra log có `eventId` và lý do lỗi.
6. **Kiểm tra áp lực tải:** phát một đợt thông điệp nhanh hơn tốc độ nhận, theo dõi `ready`, `unacked`, tốc độ ack và thời gian xử lý; xác định ngưỡng cảnh báo, chính sách giới hạn và cách tăng năng lực consumer.

**Kết quả mong đợi:** khi email bị chậm hoặc ngừng, thời gian phản hồi HTTP không còn phụ thuộc trực tiếp vào thời gian gửi email; công việc đang chờ vẫn được quan sát và xử lý khi consumer phục hồi, trong phạm vi bảo đảm và cấu hình của hệ thống. Nếu chưa có outbox, publisher confirm, xử lý trả về khi unroutable và idempotency, hãy ghi rõ đó là những khoảng trống cần khắc phục trước khi triển khai production.

## 12. Những điều cần ghi nhớ

- **Đồng bộ** nói về việc bên gọi phải chờ kết quả; **HTTP** là giao thức có thể phục vụ cả quy trình đồng bộ lẫn bất đồng bộ.
- RabbitMQ tách producer khỏi consumer nhờ **exchange, binding và queue**. Producer không nhất thiết chờ consumer hoàn tất công việc.
- Đổi sang bất đồng bộ thường làm giảm thời gian phản hồi cho các tác vụ không bắt buộc, nhưng đổi lại phải quản lý **trạng thái chờ, eventual consistency và lỗi phát sinh sau phản hồi**.
- **Publisher confirm**, **consumer ack**, **outbox**, **retry/DLQ** và **idempotency** có trách nhiệm khác nhau; không cơ chế đơn lẻ nào bảo đảm toàn bộ luồng xử lý chính xác trong mọi tình huống.
- Queue giúp đệm tải trong **giới hạn**. Hệ thống chỉ vận hành tốt khi có quan sát backlog, năng lực consumer, chính sách bảo mật và quy trình xử lý thông điệp thất bại.

Trong các bài tiếp theo của module RabbitMQ, những khái niệm này là nền tảng để đi sâu vào exchange, queue, binding, routing, publisher confirm, acknowledgement, retry, dead-letter, quorum queue, hiệu năng và vận hành cụm.
