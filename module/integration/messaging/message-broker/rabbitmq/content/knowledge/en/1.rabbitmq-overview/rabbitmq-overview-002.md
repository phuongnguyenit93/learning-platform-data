# Vì sao cần môi giới thông điệp giữa các dịch vụ

Trong một hệ thống có nhiều dịch vụ, một thao tác nghiệp vụ thường kéo theo nhiều việc: lưu dữ liệu, kiểm tra tồn kho, gửi email, cập nhật thống kê, đồng bộ với hệ thống khác. Nếu mọi dịch vụ đều gọi trực tiếp và phải chờ nhau, một tác vụ chậm hoặc tạm ngừng có thể ảnh hưởng đến toàn bộ luồng xử lý. **Môi giới thông điệp (message broker)** giải quyết một phần vấn đề này bằng cách tiếp nhận, định tuyến và chuyển thông điệp giữa các bên gửi và nhận.

RabbitMQ là một message broker phổ biến, sử dụng mô hình **publisher → exchange → queue → consumer**. Bài này giải thích *vì sao* cần mô hình đó, bài toán nào nó giải quyết, các đánh đổi phải chấp nhận và những nguyên tắc cần nhớ trước khi triển khai bằng Java hoặc Spring AMQP.

## 1. Khi các dịch vụ gọi trực tiếp, điều gì xảy ra?

Giả sử một nền tảng bán hàng có các dịch vụ:

| Dịch vụ | Trách nhiệm |
| --- | --- |
| `Order Service` | Tiếp nhận và lưu đơn hàng |
| `Inventory Service` | Quản lý tồn kho |
| `Notification Service` | Gửi email hoặc thông báo |
| `Analytics Service` | Ghi nhận sự kiện phục vụ báo cáo |

Ở cách thiết kế đồng bộ đơn giản, sau khi ghi nhận đơn hàng, `Order Service` lần lượt gửi yêu cầu HTTP tới các dịch vụ còn lại:

~~~mermaid
sequenceDiagram
    participant C as Khách hàng
    participant O as Order Service
    participant I as Inventory Service
    participant N as Notification Service
    participant A as Analytics Service
    C->>O: POST /orders
    O->>I: HTTP: cập nhật tồn kho
    I-->>O: Kết quả
    O->>N: HTTP: gửi thông báo
    N-->>O: Kết quả
    O->>A: HTTP: ghi thống kê
    A-->>O: Kết quả
    O-->>C: Phản hồi
~~~

Sơ đồ này dễ hiểu và có thể phù hợp khi khối lượng nhỏ. Tuy nhiên, nếu tất cả bước đều nằm trên đường xử lý yêu cầu của khách hàng, hệ thống phải đối mặt với những loại phụ thuộc sau:

1. **Phụ thuộc thời gian:** dịch vụ gửi phải chờ dịch vụ nhận phản hồi; độ trễ của các bước cộng dồn.
2. **Phụ thuộc tình trạng hoạt động:** khi `Notification Service` ngừng hoạt động, `Order Service` phải quyết định chờ, thử lại, bỏ qua hay báo lỗi, dù đơn hàng có thể đã được lưu thành công.
3. **Phụ thuộc địa chỉ và giao diện:** bên gửi phải biết endpoint, định dạng yêu cầu và cách xử lý lỗi của từng bên nhận.
4. **Phụ thuộc năng lực xử lý:** một đợt tăng lưu lượng có thể dồn hàng nghìn yêu cầu đồng thời lên dịch vụ gửi email hoặc thống kê.
5. **Khó mở rộng chức năng:** mỗi khi bổ sung dịch vụ phát hiện gian lận, tìm kiếm hoặc chăm sóc khách hàng, mã nguồn của bên phát sinh sự kiện có thể phải thay đổi.

Ví dụ, gửi email xác nhận thường không cần hoàn thành trước khi hệ thống trả lời rằng đơn hàng *đã được tiếp nhận*. Việc buộc luồng tạo đơn chờ máy chủ email làm tăng độ trễ và tạo một điểm lỗi không cần thiết.

**Lưu ý:** không phải mọi tương tác đều nên chuyển sang bất đồng bộ. Những quyết định phải biết kết quả ngay, chẳng hạn xác thực quyền truy cập hoặc kiểm tra một điều kiện cần thiết trước khi chấp nhận giao dịch, vẫn có thể cần HTTP/gRPC đồng bộ. Chọn cách giao tiếp theo yêu cầu nghiệp vụ, không theo một quy tắc chung cho mọi lời gọi.

## 2. Message broker thay đổi luồng giao tiếp như thế nào?

Thay vì gọi trực tiếp từng dịch vụ, `Order Service` **phát hành (publish)** một thông điệp mô tả điều vừa xảy ra, ví dụ `order.created`. RabbitMQ nhận thông điệp thông qua **exchange**, xác định **queue** đích theo các **binding**, rồi giao thông điệp cho **consumer** đang xử lý queue đó.

~~~mermaid
flowchart LR
    O["Order Service<br/>(publisher)"] -->|"order.created"| X{"Exchange<br/>orders.events"}
    X -->|"binding: order.created"| Q1[("notification.q")]
    X -->|"binding: order.created"| Q2[("analytics.q")]
    Q1 --> N["Notification Service<br/>(consumer)"]
    Q2 --> A["Analytics Service<br/>(consumer)"]
~~~

Các khái niệm cốt lõi:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Publisher** | Ứng dụng tạo và gửi thông điệp | `Order Service` |
| **Exchange** | Nhận thông điệp, áp dụng quy tắc định tuyến | `orders.events` |
| **Queue** | Giữ các thông điệp chờ consumer nhận và xử lý | `notification.q` |
| **Binding** | Liên kết exchange với queue và quy tắc khớp | Binding key `order.created` |
| **Routing key** | Giá trị publisher cung cấp để exchange dùng khi định tuyến | `order.created` |
| **Consumer** | Ứng dụng nhận và xử lý thông điệp từ queue | `Notification Service` |

Với `direct exchange`, routing key phải khớp binding key; với `topic exchange`, binding có thể dùng các mẫu như `order.*`; `fanout exchange` phát đến mọi queue đã bind mà không xét routing key. Đây là các lựa chọn định tuyến phổ biến, không phải ba mô hình hệ thống riêng biệt.

Một thông điệp có thể được định tuyến đến **nhiều queue**. Mỗi dịch vụ sở hữu queue riêng sẽ nhận bản sao phù hợp với mình. Ngược lại, khi **nhiều consumer cùng đọc một queue**, RabbitMQ phân phối các thông điệp giữa chúng để chia tải; mặc định mỗi thông điệp trong queue được giao cho một consumer tại một thời điểm.

Đối chiếu hai trường hợp:

- **Nhiều chức năng cùng cần biết một sự kiện:** `notification.q` và `analytics.q` đều được bind vào `orders.events`, mỗi queue nhận một bản sao của sự kiện `order.created`.
- **Nhiều bản chạy của cùng một chức năng:** ba instance của `Notification Service` cùng tiêu thụ `notification.q` để xử lý các thông điệp khác nhau và tăng thông lượng.

RabbitMQ vì thế giúp bên gửi **không phải biết cụ thể ai đang tiêu thụ**, trong khi bên nhận có thể triển khai, tạm dừng, nâng cấp hoặc tăng số instance tương đối độc lập.

## 3. Lợi ích thực tế: tách rời, đệm tải và phục hồi

### 3.1. Tách rời thời điểm xử lý

Trong giao tiếp trực tiếp, bên nhận thường phải sẵn sàng đúng lúc bên gửi gọi. Khi dùng queue, bên gửi có thể bàn giao công việc cho broker, còn consumer xử lý sau.

Ví dụ: vào lúc 9:00, hệ thống tiếp nhận 5.000 đơn hàng trong vài phút, nhưng dịch vụ email chỉ xử lý ổn định 100 thông báo mỗi giây. Queue giữ phần công việc chưa được nhận; dịch vụ email tiếp tục tiêu thụ theo năng lực của mình. Đây là **đệm tải (buffering)**, không phải cách làm biến mất giới hạn tài nguyên.

Nếu tốc độ gửi vào luôn lớn hơn tốc độ xử lý ra, backlog vẫn tăng. Queue đầy, dung lượng đĩa, bộ nhớ và thời gian chờ sẽ trở thành rủi ro. Cần giám sát độ dài queue, tốc độ publish/consume, tuổi thông điệp và áp dụng giới hạn tải hoặc điều tiết bên gửi.

### 3.2. Giảm lan truyền sự cố

Nếu dịch vụ thông báo tạm ngừng, các thông điệp đã được RabbitMQ tiếp nhận và lưu phù hợp với cấu hình có thể nằm trong queue chờ consumer khôi phục. `Order Service` không phải trực tiếp thực hiện mọi lần gửi lại tới dịch vụ thông báo.

Điều này chỉ có ý nghĩa khi thiết kế **độ bền thông điệp** và **xử lý lỗi** đúng cách. Một broker không được cấu hình phù hợp vẫn có thể mất thông điệp; broker bị quá tải hoặc mất kết nối cũng khiến việc publish thất bại.

### 3.3. Mở rộng và bổ sung bên nhận

Khi nhu cầu gửi thông báo tăng, có thể tăng số instance consumer của queue tương ứng, với điều kiện hệ thống đích và tài nguyên RabbitMQ đủ đáp ứng. Khi thêm một dịch vụ phân tích mới, có thể tạo queue và binding riêng mà không bắt `Order Service` phải gọi một HTTP endpoint mới.

### 3.4. Phân tách đường xử lý người dùng và công việc nền

Những việc như gửi email, tạo thumbnail, đồng bộ báo cáo hoặc lập chỉ mục tìm kiếm thường phù hợp để xử lý nền. API có thể phản hồi rằng **yêu cầu đã được tiếp nhận** khi công việc đã được ghi nhận an toàn theo thiết kế; API không nên nói rằng công việc nền *đã hoàn tất* khi consumer chưa xử lý xong.

## 4. So sánh: gọi đồng bộ hay qua message broker?

| Tiêu chí | HTTP/gRPC đồng bộ | Message broker bất đồng bộ |
| --- | --- | --- |
| Mô hình | Gửi yêu cầu và chờ kết quả | Phát thông điệp, xử lý ở thời điểm khác |
| Phù hợp | Đọc dữ liệu tức thời, cần kết quả để quyết định ngay | Công việc nền, sự kiện nghiệp vụ, xử lý có thể trì hoãn |
| Khi bên nhận gián đoạn | Lời gọi thường lỗi hoặc hết thời gian chờ | Có thể giữ thông điệp trong queue nếu broker đã nhận và cấu hình lưu trữ phù hợp |
| Chịu đột biến tải | Phải xử lý qua timeout, retry, giới hạn đồng thời | Queue hỗ trợ đệm tải nhưng cần kiểm soát backlog |
| Mở rộng bên nhận | Bên gửi thường biết từng địa chỉ/đích gọi | Có thể thêm queue/binding và consumer độc lập |
| Tính nhất quán dữ liệu | Có kết quả ngay của lời gọi, nhưng không tự tạo giao dịch phân tán | Thường phải chấp nhận **nhất quán cuối cùng (eventual consistency)** |
| Gỡ lỗi và vận hành | Theo dõi chuỗi request và timeout | Cần theo dõi queue, consumer, retry, lỗi định tuyến và thông điệp tồn |
| Độ phức tạp | Dễ bắt đầu với ít dịch vụ | Cần vận hành broker và xử lý trùng lặp, thứ tự, mất kết nối |

Không có lựa chọn luôn tốt hơn. Một luồng nghiệp vụ thường dùng **cả hai**: xác thực hoặc kiểm tra điều kiện cần thiết theo cách đồng bộ; phát sự kiện cho các tác vụ độc lập theo cách bất đồng bộ.

## 5. Phân biệt sự kiện và mệnh lệnh

Nội dung thông điệp quyết định mức độ kết dính giữa các dịch vụ.

**Sự kiện (event)** thông báo một việc *đã xảy ra*, chẳng hạn `order.created`, `payment.completed`. Publisher không cần chỉ định từng bên sẽ làm gì với sự kiện; các bên nhận chọn đăng ký sự kiện liên quan. Sự kiện phù hợp cho mở rộng chức năng, nhưng tên và dữ liệu phải phản ánh đúng trạng thái thực tế.

**Mệnh lệnh (command)** yêu cầu thực hiện một công việc, ví dụ `send.order.confirmation` hoặc `generate.invoice`. Command thường có một chức năng chịu trách nhiệm xử lý, dù có thể có nhiều instance chia tải trên cùng một queue.

Ví dụ: nếu đơn hàng mới *chỉ vừa được ghi nhận*, nên phát sự kiện `order.created`. Không được phát `payment.completed` khi thanh toán chưa hoàn thành. Đặt tên rõ ràng giúp tránh việc consumer thực hiện sai hành động nghiệp vụ.

Thông điệp trong hệ thống thực tế thường cần các trường như `eventId` (định danh duy nhất), `eventType`, `schemaVersion`, `occurredAt`, `orderId` và `traceId`. Không truyền dữ liệu bí mật hoặc toàn bộ bản ghi người dùng nếu bên nhận không cần.

## 6. Một luồng xử lý bất đồng bộ từ đầu đến cuối

Xét yêu cầu tạo đơn hàng, với điều kiện hệ thống được thiết kế cho phép gửi thông báo và ghi analytics sau:

1. `Order Service` tiếp nhận yêu cầu, kiểm tra điều kiện nghiệp vụ và lưu đơn hàng ở trạng thái phù hợp.
2. Ứng dụng chuẩn bị sự kiện `order.created` với định danh sự kiện và đơn hàng.
3. Publisher gửi sự kiện tới exchange `orders.events` kèm routing key `order.created`.
4. Exchange áp dụng binding và định tuyến tới `notification.q` và `analytics.q`.
5. Consumer của mỗi queue nhận thông điệp, thực hiện việc riêng và xác nhận xử lý thành công bằng **acknowledgement (ack)**.
6. Nếu một consumer gặp lỗi, hệ thống áp dụng chính sách retry hoặc chuyển thông điệp sang **dead-letter queue (DLQ)** để phân tích và xử lý sau.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant N as Notification Consumer
    O->>R: Publish order.created
    R-->>O: Publisher confirm (nếu bật)
    R->>N: Deliver message
    alt Xử lý thành công
        N->>N: Gửi thông báo
        N-->>R: Consumer ack
    else Lỗi có thể thử lại
        N-->>R: Reject/nack theo chính sách
        Note over R,N: Retry có giới hạn hoặc chuyển DLQ
    end
~~~

**Hai loại xác nhận phải phân biệt rõ:**

- **Publisher confirm** cho publisher biết broker đã nhận trách nhiệm với thông điệp theo cơ chế confirm. Nó **không chứng minh** consumer đã xử lý xong.
- **Consumer acknowledgement** cho RabbitMQ biết việc giao/tiêu thụ thông điệp đã được consumer xác nhận. Với xử lý thủ công, nên ack sau khi công việc cần thiết thành công; ack trước có thể khiến công việc thất bại nhưng thông điệp đã bị loại khỏi queue.

Đồng thời, publisher confirm **không tự đảm bảo thông điệp đã tới đúng queue**. Nếu không có binding phù hợp, thông điệp có thể không được định tuyến; bên gửi cần cân nhắc `mandatory` và publisher returns, hoặc thiết kế alternate exchange. Đối với trường hợp phải tránh mất sự kiện, cần xem cả cấu hình exchange, queue, lưu trữ, định tuyến và xác nhận.

## 7. Ví dụ tối giản bằng Java và Spring AMQP

Ví dụ sau minh họa đường đi của một sự kiện đơn hàng. Dùng một chuỗi `orderId` làm payload để tập trung vào cơ chế routing; thực tế nên dùng một event schema có version và định danh sự kiện.

**Khai báo exchange, queue và binding** (các import được lược bỏ):

~~~java
@Configuration
public class RabbitMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "notification.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding notificationBinding(Queue notificationQueue,
                                TopicExchange ordersExchange) {
        return BindingBuilder.bind(notificationQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

Exchange `orders.events` và queue `notification.q` đều được khai báo **durable** để định nghĩa tài nguyên tồn tại sau khi broker khởi động lại; thuộc tính này **không đồng nghĩa** mọi thông điệp đều được bảo vệ trước mọi sự cố. Độ bền của chính thông điệp, kiểu queue và cơ chế publisher confirm vẫn quan trọng.

**Publisher** gửi sự kiện:

~~~java
@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void orderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                RabbitMessagingConfig.EXCHANGE,
                RabbitMessagingConfig.ROUTING_KEY,
                orderId
        );
    }
}
~~~

**Consumer** nhận sự kiện từ queue:

~~~java
@Component
public class OrderNotificationConsumer {
    private final NotificationService notificationService;

    public OrderNotificationConsumer(NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @RabbitListener(queues = RabbitMessagingConfig.QUEUE)
    public void handle(String orderId) {
        notificationService.sendOrderCreatedNotice(orderId);
    }
}
~~~

Ở chế độ xác nhận tự động thông dụng của listener container Spring AMQP, framework sẽ ack khi phương thức listener hoàn thành thành công; nếu ném exception, việc retry/requeue/reject phụ thuộc cấu hình container. Không nên nuốt exception rồi trả về bình thường nếu công việc bắt buộc chưa hoàn tất.

**Giới hạn của ví dụ:** lệnh `convertAndSend` không tự chứng minh consumer đã xử lý hay thông điệp được lưu an toàn. Mã minh họa chưa cấu hình publisher confirm/returns, dead-letter, retry có giới hạn, idempotency hay xử lý đồng bộ giữa database và publish. Đây là các phần bắt buộc phải thiết kế khi đưa luồng quan trọng lên môi trường production.

## 8. Những đảm bảo nào không tự có khi thêm RabbitMQ?

### 8.1. Giao thông điệp có thể lặp lại

Ví dụ consumer gửi email thành công, nhưng mất kết nối trước khi ack. RabbitMQ có thể giao lại thông điệp sau khi kết nối phục hồi. Nếu consumer thực hiện lại một thao tác không an toàn, khách hàng có thể nhận hai email hoặc bị ghi nhận hai lần.

Vì vậy, với xử lý theo mô hình **at-least-once**, consumer cần **idempotency**: cùng một `eventId` được xử lý nhiều lần nhưng không tạo thêm tác dụng nghiệp vụ ngoài ý muốn. Có thể lưu dấu event đã xử lý trong một kho dữ liệu với ràng buộc duy nhất, và phối hợp ghi dấu với thay đổi nghiệp vụ trong một transaction khi phù hợp.

RabbitMQ không tự cung cấp chính xác một lần xử lý nghiệp vụ (**exactly-once end-to-end**) chỉ bằng cách bật ack hoặc confirm.

### 8.2. Thứ tự không luôn giữ nguyên đến cuối luồng

Queue có thứ tự giao nhận, nhưng nhiều consumer, retry, redelivery hoặc công việc mất thời gian khác nhau có thể khiến **thứ tự hoàn tất nghiệp vụ** khác thứ tự publish. Nếu cập nhật trạng thái đơn hàng phụ thuộc thứ tự sự kiện, cần thiết kế serialization theo khóa nghiệp vụ, version/check trạng thái hoặc cơ chế loại bỏ sự kiện cũ.

### 8.3. Retry thiếu giới hạn có thể làm nghẽn hệ thống

Một sự kiện hỏng dữ liệu sẽ không thành công chỉ vì được thử lại liên tục. Vòng requeue ngay lập tức có thể làm CPU tăng, log tràn và chặn thông điệp lành mạnh. Nên giới hạn số lần thử, có khoảng chờ/backoff, phân biệt lỗi tạm thời với lỗi vĩnh viễn và đưa thông điệp thất bại sang DLQ.

**Dead-letter exchange (DLX)** và DLQ giúp cô lập thông điệp lỗi, nhưng không tự xác định nguyên nhân hay tự khôi phục dữ liệu. Cần quy trình theo dõi, kiểm tra và replay có kiểm soát, tránh phát lại gây tác dụng phụ.

### 8.4. Queue bền không có nghĩa hệ thống đã chịu lỗi đầy đủ

Cấu hình thường phải xét đồng thời:

| Mục tiêu | Cơ chế cần cân nhắc |
| --- | --- |
| Broker nhận thông điệp đáng tin cậy | Publisher confirms, xử lý nack/mất kết nối và publish lại có kiểm soát |
| Tránh gửi vào exchange mà không tới queue | Binding chính xác; publisher returns với `mandatory` hoặc alternate exchange |
| Giữ thông điệp qua khởi động lại | Durable queue/exchange phù hợp, persistent messages và chính sách lưu trữ |
| Chịu lỗi của node trong cụm | **Quorum queue** cho các luồng cần sao chép dữ liệu giữa nhiều node, theo điều kiện quorum |
| Không mất việc khi consumer chết | Manual ack hoặc ack sau khi xử lý thành công; prefetch hợp lý |
| Ngăn thông điệp lỗi lặp vô hạn | Retry giới hạn, backoff, DLX/DLQ |
| Điều tiết khi tải tăng | Prefetch, giới hạn publisher/consumer, theo dõi backlog và giới hạn tài nguyên |

Quorum queue có thêm chi phí lưu trữ, đồng bộ và yêu cầu về số node đang sẵn sàng để duy trì quorum. Nó không thay thế backup, giám sát hay thiết kế xử lý nghiệp vụ đúng.

### 8.5. Ghi database và publish là hai thao tác khác nhau

Một lỗi khó thấy: `Order Service` commit đơn hàng vào database, rồi ứng dụng chết trước khi publish `order.created`. Database có đơn hàng nhưng RabbitMQ không có sự kiện. Đảo thứ tự cũng không giải quyết triệt để: publish trước rồi commit thất bại có thể tạo sự kiện cho đơn hàng không tồn tại.

Giải pháp phổ biến là **transactional outbox**: ghi dữ liệu nghiệp vụ và một bản ghi sự kiện vào bảng outbox *trong cùng transaction database*; một tiến trình riêng gửi các bản ghi outbox lên RabbitMQ và đánh dấu tiến độ sau khi có xác nhận phù hợp. Cách này giảm khoảng trống giữa commit và publish nhưng vẫn phải xử lý trường hợp gửi lặp.

## 9. Trách nhiệm vận hành và bảo mật

Đưa broker vào kiến trúc có nghĩa bổ sung một hạ tầng cần quan sát và bảo vệ. Với RabbitMQ, nên xác định:

- **Theo dõi:** số thông điệp sẵn sàng trong queue, số thông điệp đang được giao nhưng chưa ack, tốc độ publish/deliver/ack, số lần redelivery, thông điệp trong DLQ, kết nối, dung lượng đĩa và bộ nhớ. Queue tăng liên tục là tín hiệu consumer chậm hoặc có sự cố.
- **Giới hạn tải:** đặt prefetch phù hợp để tránh một consumer giữ quá nhiều thông điệp chưa xử lý; thiết kế giới hạn đồng thời, dung lượng queue và hành vi khi broker kích hoạt flow control.
- **Bảo mật:** dùng TLS khi cần bảo vệ kết nối, định danh và phân quyền theo nguyên tắc ít quyền nhất, tách virtual host khi phù hợp, quản lý secret an toàn và hạn chế truy cập management UI.
- **Triển khai cụm:** lựa chọn kiểu queue, số replica và tài nguyên dựa trên yêu cầu chịu lỗi; kiểm tra cách ứng dụng tái kết nối và khôi phục consumer khi một node ngừng hoạt động.
- **Quan sát xuyên dịch vụ:** gắn `traceId`/correlation ID vào metadata để nối request ban đầu với log của publisher và consumer; đo thời gian từ publish tới xử lý thành công.

Với thao tác nghiệp vụ quan trọng, cần kiểm thử cả các trường hợp broker tạm không sẵn sàng, consumer xử lý trùng, queue đầy, thông điệp sai schema và kết nối bị ngắt giữa lúc ack.

## 10. Khi nào nên và không nên dùng message broker?

**Thường nên cân nhắc RabbitMQ khi** một công việc có thể xử lý sau, nhiều dịch vụ độc lập cần phản ứng với cùng một sự kiện, có đợt tăng tải cần đệm, hoặc cần retry/điều phối công việc nền với cơ chế phân phối qua queue. RabbitMQ đặc biệt hữu ích khi cần routing linh hoạt bằng exchange, queue và binding.

**Chưa nhất thiết cần broker khi** ứng dụng còn đơn giản, toàn bộ thao tác phải phản hồi ngay, yêu cầu nghiệp vụ cần giao dịch nguyên tử trong cùng database, hoặc chi phí vận hành hạ tầng lớn hơn lợi ích tách rời. Với truy vấn đồng bộ hoặc yêu cầu cần nhận kết quả tức thời, HTTP/gRPC có thể là lựa chọn rõ ràng hơn.

Nếu mục tiêu chính là lưu lịch sử sự kiện dài hạn và cho nhiều bên đọc lại theo offset, cần xem xét thêm các hệ thống event streaming chuyên dụng; RabbitMQ theo mô hình queue thông dụng hướng đến định tuyến và xử lý thông điệp, không mặc nhiên là một kho sự kiện lưu giữ và replay vô hạn.

## 11. Tự kiểm tra hiểu biết

1. Một API đã lưu đơn hàng thành công nhưng dịch vụ gửi email đang tắt. Vì sao publish `order.created` vào queue có thể giúp luồng tạo đơn ổn định hơn? Điều kiện nào cần có để không mất thông điệp?
2. Hai dịch vụ thông báo và thống kê đều phải nhận mỗi sự kiện tạo đơn. Nên cho chúng đọc **cùng một queue** hay mỗi dịch vụ có **queue riêng**? Vì sao?
3. Nếu consumer gửi email xong nhưng mất kết nối trước khi ack, điều gì có thể xảy ra khi nó hoạt động lại? Cần xử lý ở tầng nghiệp vụ như thế nào?
4. Publisher nhận được confirm có chứng minh rằng email đã gửi thành công không? Nếu không, tín hiệu đó có ý nghĩa gì?
5. Nếu mỗi phút có 10.000 thông điệp mới nhưng consumer chỉ xử lý 6.000, backlog sẽ biến đổi như thế nào? Cần quan sát và điều tiết những thành phần nào?

### Điểm cần ghi nhớ

RabbitMQ giúp **tách rời bên phát sinh công việc khỏi bên thực hiện**, **phân phối thông điệp theo quy tắc routing**, **đệm tải** và **hỗ trợ phục hồi khi dịch vụ nhận tạm gián đoạn**. Những lợi ích này chỉ bền vững khi thiết kế thêm xác nhận gửi/nhận, retry, idempotency, giới hạn tải, tính nhất quán dữ liệu, bảo mật và vận hành. Hiểu rõ lý do cần message broker là nền tảng để đi sâu vào exchange, queue, binding, routing, Spring AMQP, publisher confirm, consumer acknowledgement, dead-letter và quorum queue trong các bài tiếp theo.
