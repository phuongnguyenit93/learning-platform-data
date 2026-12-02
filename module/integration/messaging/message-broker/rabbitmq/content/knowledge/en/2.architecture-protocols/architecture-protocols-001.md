# Tiến trình Erlang, node RabbitMQ và các thành phần bên trong

RabbitMQ là message broker phục vụ giao tiếp bất đồng bộ: ứng dụng phát sự kiện (*publisher*) gửi message tới broker, còn ứng dụng nhận (*consumer*) xử lý khi sẵn sàng. Để thiết kế và vận hành RabbitMQ đúng cách, cần hiểu một tầng ít xuất hiện trong mã Java hoặc Spring AMQP: RabbitMQ chạy trên máy ảo Erlang/OTP (BEAM), sử dụng nhiều **tiến trình Erlang** để thực hiện công việc bên trong **node RabbitMQ**.

Bài học thuộc phần **Kiến trúc và giao thức**, tập trung vào cấu trúc nội bộ tạo nền tảng cho exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, quorum queue và giới hạn tải. Sau bài này, bạn có thể:

- Phân biệt tiến trình Erlang với tiến trình hệ điều hành, RabbitMQ node, connection và channel AMQP.
- Mô tả những thành phần tham gia khi message đi từ publisher qua exchange đến queue và consumer.
- Giải thích vì sao một RabbitMQ cluster không đồng nghĩa với mọi queue đều có bản sao dự phòng.
- Dùng các chỉ số và lệnh chẩn đoán để xác định điểm nghẽn hoặc miền lỗi (*failure domain*).

## 1. Phân biệt các đơn vị thường bị nhầm lẫn

Trong RabbitMQ, từ “process”, “node”, “connection” và “queue” nói về những thứ khác nhau:

| Khái niệm | Bản chất | Vai trò thực tế |
| --- | --- | --- |
| **Tiến trình hệ điều hành (OS process)** | Tiến trình do Linux/Windows quản lý, có không gian địa chỉ của riêng nó | Chạy BEAM cùng các ứng dụng RabbitMQ bên trong một node |
| **Tiến trình Erlang (Erlang process)** | Đơn vị thực thi nhẹ do BEAM lên lịch, có trạng thái và mailbox riêng | Xử lý nhiều hoạt động đồng thời như kết nối, kênh giao thức và các thành phần của queue |
| **RabbitMQ node** | Một thực thể RabbitMQ đang chạy trên một Erlang runtime, có tên dạng `rabbit@mq1` | Cung cấp dịch vụ broker, lưu trạng thái/tài nguyên và có thể tham gia cluster |
| **AMQP connection** | Kết nối mạng của client đến broker, thường qua TCP hoặc TLS | Mang một hay nhiều channel của ứng dụng |
| **AMQP channel** | Kênh logic ghép trên một connection AMQP 0-9-1 | Gửi lệnh khai báo topology, publish, consume, ack và confirm |
| **Queue** | Tài nguyên logic giữ message chờ giao hoặc được xử lý | Có triển khai nội bộ tùy loại queue; không nên đồng nhất với đúng một Erlang process |
| **Virtual host (vhost)** | Không gian tên và ranh giới phân quyền logic | Tách exchanges, queues, bindings và quyền truy cập; không phải node hoặc máy ảo riêng |

Một ứng dụng Java có thể mở **một TCP connection và nhiều AMQP channel**. Phía broker có thể dùng nhiều Erlang process để phục vụ chúng, nhưng **không có quy tắc ánh xạ 1:1 cố định** giữa channel, queue và Erlang process trong mọi phiên bản, loại queue hay đường xử lý.

## 2. Vì sao RabbitMQ dùng Erlang/OTP và BEAM?

### 2.1. Erlang process hoạt động ra sao?

Mỗi Erlang process có định danh (PID), vùng trạng thái riêng và **mailbox** nhận thông điệp. Tiến trình nhận message, xử lý và cập nhật trạng thái theo vòng lặp. Chúng giao tiếp chủ yếu bằng cách gửi thông điệp; bộ lập lịch của BEAM phân phối nhiều tiến trình Erlang lên các luồng thực thi của runtime.

```mermaid
flowchart LR
    A["Erlang process A"] -->|"Gửi thông điệp"| M["Mailbox của B"]
    M --> B["Erlang process B"]
    B --> S["Xử lý và cập nhật trạng thái riêng"]
```

Các đặc tính đáng chú ý:

1. **Nhẹ hơn OS process:** BEAM có thể quản lý số lượng rất lớn Erlang process mà không cần tạo một tiến trình hệ điều hành cho từng cái.
2. **Cách ly trạng thái:** lỗi trong một Erlang process thường có thể được cô lập và xử lý mà không làm toàn bộ runtime dừng ngay lập tức.
3. **Message passing:** các thành phần nội bộ trao đổi bất đồng bộ thay vì dựa hoàn toàn vào bộ nhớ chia sẻ và khóa giữa mọi tác vụ.
4. **Lập lịch và thu gom rác:** BEAM phân phối công việc và quản lý bộ nhớ theo mô hình phù hợp với nhiều tác vụ đồng thời; việc có nhiều Erlang process không bảo đảm vô hạn thông lượng.

**Điểm quan trọng:** message giữa **các Erlang process bên trong broker** không phải là message nghiệp vụ trong **AMQP queue**. Mailbox của một process không thay thế queue lưu trữ bền vững, và việc một Erlang process nhận được thông điệp nội bộ không đồng nghĩa publisher đã nhận confirm.

### 2.2. OTP supervision: phát hiện lỗi và khởi động lại

Erlang/OTP cung cấp mô hình *supervisor* để giám sát các process con. Khi một process bị lỗi, thành phần giám sát có thể khởi động lại nó theo chiến lược được cấu hình. Đây là lý do RabbitMQ có khả năng phục hồi trước một số lỗi cục bộ mà không phải khởi động lại toàn bộ hệ thống.

Tuy nhiên, **restart process không tự động làm message trở nên bền vững**. Khả năng sống sót qua lỗi còn phụ thuộc vào loại queue, việc ghi dữ liệu, publisher confirms, replica và phần cứng. Supervisor cũng không thể bảo vệ hệ thống trước mọi sự cố như mất ổ đĩa hoặc mất đa số thành viên của quorum queue.

### 2.3. Erlang process không phải Java thread

Khi code `@RabbitListener` chạy trong ứng dụng Spring, phương thức listener được gọi trên luồng của **JVM phía consumer**. Các tiến trình Erlang xử lý kết nối, routing và queue chạy trong **BEAM phía broker**. Hai runtime giao tiếp qua giao thức mạng; Spring không trực tiếp tạo hay quản lý Erlang process của RabbitMQ.

## 3. RabbitMQ node chứa gì?

Một **RabbitMQ node** là một instance broker chạy trong Erlang runtime, thường được nhận diện bằng tên như `rabbit@mq1`. Node có thể nằm trên máy vật lý, máy ảo hoặc container. Nó mở các cổng/protocol listener, xử lý client, quản lý tài nguyên RabbitMQ, dữ liệu và trao đổi thông tin với các node trong cluster nếu đã cấu hình.

```mermaid
flowchart TB
    APP["Ứng dụng Java / Spring AMQP"] -->|"AMQP 0-9-1 qua TCP/TLS"| LIS
    subgraph NODE["RabbitMQ node: rabbit@mq1 / BEAM"]
        LIS["Protocol listeners và connection handlers"]
        CH["Channels / lệnh AMQP"]
        TOPO["Exchange, binding, vhost, phân quyền"]
        Q["Queue engines / delivery"]
        STORE["Lưu trữ dữ liệu và trạng thái"]
        OBS["Điều hành, metrics, diagnostics"]
        LIS --> CH
        CH --> TOPO
        TOPO --> Q
        Q <--> STORE
        OBS -.-> CH
        OBS -.-> Q
    end
    NODE <-->|"Phối hợp metadata và queue replication khi có"| OTHER["Node RabbitMQ khác"]
```

Sơ đồ trên biểu diễn **vai trò logic**, không khẳng định mỗi ô tương ứng với một process Erlang, một hệ điều hành process hay một thread cụ thể.

| Nhóm thành phần | Nhiệm vụ chính | Điều cần nhớ |
| --- | --- | --- |
| **Listener và protocol handler** | Nhận kết nối, bắt tay protocol, xác thực, xử lý khung lệnh AMQP | AMQP 0-9-1 hoạt động trên connection và channel; TLS bảo vệ đường truyền khi bật |
| **Channel handling** | Điều phối `basic.publish`, `basic.consume`, `basic.ack`, khai báo exchange/queue/binding | Nhiều channel dùng chung một connection, nhưng channel có trạng thái giao thức riêng |
| **Exchange và binding** | Dựa trên loại exchange, routing key và điều kiện binding để chọn queue đích | Exchange thực hiện định tuyến logic; exchange **không phải** kho lưu message chờ consumer |
| **Queue engine** | Nhận message đã route, lưu/đệm, giao cho consumer, theo dõi message chưa ack | Cách lưu trữ và replication khác nhau giữa classic queue và quorum queue |
| **Metadata và phân quyền** | Quản lý vhost, người dùng, quyền, khai báo tài nguyên, chính sách | Các node trong cluster chia sẻ cấu hình/topology liên quan; dữ liệu message tuân theo loại queue |
| **Persistence và replication** | Duy trì dữ liệu cần thiết qua restart hoặc lỗi node theo cấu hình | `durable`, persistent message và quorum replication giải quyết các phần khác nhau của độ bền |
| **Management và diagnostics** | Xuất trạng thái node, connection, channel, queue và metrics | Management UI/plugin là công cụ quan sát, không phải thành phần bắt buộc để routing hoạt động |

### Node khác với cluster

Một node có thể hoạt động độc lập. **Cluster** là nhóm node RabbitMQ phối hợp để cung cấp một broker logic và chia sẻ thông tin tài nguyên. Trong cluster, client thường vẫn **kết nối đến một node cụ thể** thông qua địa chỉ mạng hoặc load balancer.

Điểm dễ hiểu sai: **thêm node vào cluster không tự động nhân bản mọi message lên mọi node**. Classic queue thông thường có một bản dữ liệu trên một node; quorum queue duy trì các thành viên sao chép bằng cơ chế đồng thuận. Khả năng chịu lỗi của message cần xem **loại queue và vị trí các thành viên**, không chỉ số node của cluster.

Khi triển khai cluster, cần phân biệt thông tin xác thực AMQP của ứng dụng với cơ chế xác thực giữa các Erlang node (chẳng hạn Erlang cookie); đó là hai lớp có mục đích khác nhau. Các kết nối nội bộ cũng cần được bảo vệ và cấu hình mạng phù hợp.

## 4. Message đi qua các thành phần như thế nào?

Giả sử hệ thống đặt hàng phát sự kiện `orders.created`; dịch vụ thanh toán nhận sự kiện từ queue `billing.order-created`. Topology có thể là:

- Exchange `events` loại `topic`.
- Binding từ `events` đến `billing.order-created` với binding key `orders.created`.
- Publisher gửi message bằng routing key `orders.created`.
- Consumer của dịch vụ thanh toán nhận và xử lý message từ queue.

```mermaid
flowchart LR
    P["Publisher: Order Service"] --> PC["AMQP connection + channel"]
    PC --> E["Topic exchange: events"]
    E -->|"Binding key: orders.created"| Q["Queue: billing.order-created"]
    Q --> CC["Consumer channel"]
    CC --> C["Consumer: Billing Service"]
```

**Các bước xử lý ở mức khái niệm:**

1. Publisher kết nối đến một RabbitMQ node, xác thực và chọn vhost; client mở AMQP channel.
2. Publisher gửi `basic.publish` kèm exchange, routing key, properties và payload. Broker nhận dữ liệu qua listener/protocol handler.
3. Broker tra cứu exchange và bindings thuộc **vhost đó**, sau đó tính toán queue đích. Một message có thể được route tới nhiều queue nếu có nhiều binding khớp.
4. Queue engine tiếp nhận message đã route; cơ chế lưu bền vững và/hoặc sao chép phụ thuộc loại queue cùng thuộc tính message.
5. Nếu publisher bật **publisher confirms**, broker xác nhận việc publish theo ngữ nghĩa confirm của queue/đường xử lý liên quan. Confirm **không nói rằng consumer đã xử lý xong**.
6. Broker phân phối message cho consumer đã đăng ký qua consumer channel, tuân theo khả năng nhận và giới hạn prefetch.
7. Khi consumer xử lý thành công và dùng manual acknowledgement, nó gửi `basic.ack`; broker ghi nhận delivery tương ứng đã được xác nhận. Với Spring AMQP ở chế độ ack tự động của container (`AcknowledgeMode.AUTO`), container thường ack sau khi listener hoàn thành bình thường.
8. Nếu consumer lỗi hoặc kết nối mất trước khi ack, message có thể được giao lại theo ngữ nghĩa queue và cách cấu hình requeue/retry. Vì vậy consumer cần **idempotency** để chịu được message trùng lặp.

Có **hai loại xác nhận độc lập**:

| Tín hiệu | Ai gửi? | Xác nhận điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker → publisher channel | Broker đã xử lý publish tới mức cam kết theo ngữ nghĩa confirm | Consumer đã thực hiện nghiệp vụ hoặc message đã được xử lý đúng một lần |
| **Consumer acknowledgement (`basic.ack`)** | Consumer → broker channel | Consumer báo delivery đã được xử lý và broker có thể đánh dấu hoàn tất | Mọi hệ thống bên ngoài (DB/API) đã commit thành công nếu ứng dụng ack quá sớm |

Nếu không có binding phù hợp, message có thể **không được route đến queue nào**. Cờ `mandatory` cùng cơ chế `basic.return` hỗ trợ phát hiện tình huống không route được; publisher confirm một mình **không** phải tín hiệu chứng minh có consumer hoặc queue đích đã nhận message. Exchange mặc định có tên rỗng (`""`) là một trường hợp đặc biệt: nó định tuyến tới queue bằng routing key trùng tên queue, nhưng publisher vẫn đi qua exchange logic.

## 5. Queue engine, lưu trữ và miền lỗi

Để hiểu nội bộ node, cần hỏi: **message nằm ở đâu, ai phụ trách delivery và hệ thống làm gì khi node đó hỏng?**

| Khía cạnh | Classic queue | Quorum queue |
| --- | --- | --- |
| Mô hình lưu message | Dữ liệu của queue thông thường thuộc về một node | Một nhóm thành viên queue trên nhiều node theo cấu hình replication |
| Cơ chế phối hợp | Không có consensus replication cho từng classic queue mặc định | Dùng thuật toán đồng thuận Raft với leader và followers |
| Khi node chứa queue hỏng | Queue có thể không sẵn sàng dù các node khác trong cluster vẫn chạy | Có thể tiếp tục phục vụ khi vẫn đủ đa số thành viên và bầu được leader |
| Đổi lấy khả năng chịu lỗi | Ít chi phí replication hơn, nhưng node lưu dữ liệu là điểm lỗi cần xét | Tốn thêm tài nguyên mạng, CPU và đĩa để sao chép, xác nhận theo quorum |
| Ứng dụng phù hợp | Hàng đợi có yêu cầu và trade-off phù hợp với một bản lưu | Work queue cần chịu lỗi node và nhất quán qua replication |

Ví dụ, quorum queue có **3 thành viên** trên ba node cần ít nhất **2 thành viên** có thể phối hợp để đạt đa số. Nếu chỉ còn một thành viên khả dụng, queue không thể tiếp tục nhận ghi như khi có quorum, ngay cả khi node còn sống vẫn có BEAM và các Erlang process hoạt động. Đây là **giới hạn của đồng thuận**, không phải lỗi scheduler.

Phân biệt ba yếu tố khi bàn về độ bền:

1. **Durable queue:** định nghĩa queue có thể tồn tại qua broker restart; với classic queue, chỉ khai báo durable thôi chưa đủ để bảo đảm mọi message trong đó bền vững.
2. **Persistent message:** thuộc tính của message giúp broker xử lý theo đường lưu bền vững phù hợp; vẫn cần xét thời điểm broker xác nhận và rủi ro đĩa/phần cứng.
3. **Replicated quorum queue:** phân phối dữ liệu giữa các thành viên để tăng khả năng chịu lỗi node; không thay thế backup, xử lý idempotent hay thiết kế phục hồi thảm họa.

Metadata topology (exchange, queue, binding, policy, vhost...) và **dữ liệu message** không phải cùng một loại trạng thái. Cluster có thể vẫn hiển thị cấu hình queue dù queue đang không thể phục vụ vì thiếu quorum hoặc node giữ dữ liệu không khả dụng.

## 6. Mô hình tiến trình ảnh hưởng thế nào đến hiệu năng?

Ưu điểm BEAM là nhiều kết nối và tác vụ có thể được phục vụ đồng thời. Tuy nhiên, mỗi connection, channel, queue và delivery vẫn tiêu thụ tài nguyên. Không thể suy ra “nhiều Erlang process” tương đương “nhiều throughput vô hạn”.

| Hiện tượng | Giải thích từ góc nhìn kiến trúc | Hành động kiểm tra |
| --- | --- | --- |
| Quá nhiều connection ngắn hạn | Lặp lại bắt tay mạng, xác thực và quản lý trạng thái broker | Tái sử dụng connection phù hợp; dùng channel/pool theo khuyến nghị của client library |
| Một queue quá nóng | Năng lực queue engine, leader, mạng hoặc thiết bị lưu trữ có thể trở thành điểm nghẽn | Quan sát publish/deliver rate, queue leader, CPU, disk I/O; cân nhắc phân vùng workload |
| `messages_ready` tăng | Message vào nhanh hơn khả năng consumer nhận/xử lý | Kiểm tra số consumer, tốc độ xử lý, prefetch và lỗi downstream |
| `messages_unacknowledged` tăng | Message đã được giao nhưng đang chờ consumer ack | Kiểm tra listener bị treo, xử lý lâu, prefetch quá cao hoặc ack sai thời điểm |
| Broker báo memory/disk alarm | RabbitMQ có thể áp dụng flow control hoặc chặn publisher connection để bảo vệ node | Kiểm tra mức RAM/đĩa, tốc độ vào-ra, chính sách giới hạn và kích thước backlog |
| Quorum queue không sẵn sàng | Thiếu đa số thành viên, leader chưa thể được bầu hoặc kết nối giữa node gặp sự cố | Kiểm tra `cluster_status`, sức khỏe các node và thành viên queue |

**Prefetch** giới hạn lượng delivery chưa ack được gửi cho consumer, giúp tránh dồn quá nhiều việc về phía ứng dụng. Prefetch không làm message “biến mất” khỏi queue; message đã phát nhưng chưa ack thuộc nhóm *unacknowledged*. Giới hạn độ dài queue, TTL, dead-letter exchange, retry có kiểm soát và publisher flow control là những cơ chế khác nhau, cần kết hợp theo yêu cầu vận hành.

Một nguyên tắc hữu ích: tránh coi `nack(requeue=true)` liên tục là cơ chế retry hoàn chỉnh. Message độc hại có thể bị giao lại ngay, gây vòng lặp nóng. Dùng retry có giới hạn và dead-letter theo chính sách ứng dụng; với quorum queue, xem xét các cơ chế giới hạn lần giao phù hợp cấu hình.

## 7. Ví dụ tối thiểu với Spring AMQP

Ví dụ sau giúp nối topology của broker với code ứng dụng; các annotation, method Java chạy **ngoài BEAM**, tại JVM của service.

```java
@Configuration
class MessagingTopology {
    @Bean
    TopicExchange eventsExchange() {
        return new TopicExchange("events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.order-created").build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue, TopicExchange eventsExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(eventsExchange)
                .with("orders.created");
    }
}
```

Publisher gửi JSON dưới dạng `String` để ví dụ không phụ thuộc cấu hình message converter cho đối tượng Java:

```java
@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void orderCreated(String eventJson) {
        rabbitTemplate.convertAndSend("events", "orders.created", eventJson);
    }
}
```

Consumer nhận message từ queue:

```java
@Component
class BillingEventListener {
    @RabbitListener(queues = "billing.order-created")
    public void handle(String eventJson) {
        // Kiểm tra event ID đã xử lý để tránh ghi nhận giao dịch trùng.
        // Chỉ trả về thành công sau khi công việc cần thiết đã commit.
        processIdempotently(eventJson);
    }

    private void processIdempotently(String eventJson) {
        // Triển khai nghiệp vụ và xử lý lỗi theo yêu cầu ứng dụng.
    }
}
```

Để chạy ví dụ, ứng dụng cần dependency Spring AMQP, thông tin kết nối RabbitMQ hợp lệ và các import tương ứng. Spring có thể khai báo topology qua các bean khi được cấu hình phù hợp. **Đây là classic durable queue theo mặc định của cách khai báo trên**, không phải quorum queue. Nếu cần quorum queue, phải khai báo loại queue tương ứng bằng cấu hình/arguments thích hợp và thiết kế số thành viên theo cluster.

`convertAndSend` hoàn thành không tự chứng minh dữ liệu đã được xử lý bởi consumer. Trong hệ thống yêu cầu độ tin cậy cao, publisher cần cấu hình và theo dõi **publisher confirms**, xử lý unroutable message; consumer cần ack phù hợp, idempotency và kế hoạch retry/dead-letter. Spring listener ở chế độ `AUTO` của container thường ack sau khi phương thức trả về không lỗi; nếu có ngoại lệ, việc reject/requeue phụ thuộc cấu hình container và xử lý lỗi.

## 8. Quan sát node và chẩn đoán sự cố

Các lệnh dưới đây chạy tại môi trường có RabbitMQ CLI và quyền phù hợp; tên node, vhost và quyền truy cập phải tương ứng với triển khai thực tế:

```bash
# Trạng thái của node đang kiểm tra
rabbitmq-diagnostics status

# Các node của cluster và trạng thái liên quan
rabbitmqctl cluster_status

# Các connection cùng số channel đang mở
rabbitmqctl list_connections name state channels

# Backlog và consumer của từng queue trong vhost mặc định
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Ví dụ: `messages_ready = 5000`, `messages_unacknowledged = 0`, `consumers = 0` gợi ý queue đang tích backlog vì **không có consumer đăng ký**. Nếu `consumers > 0` và `messages_unacknowledged` cao, điều tra listener, thời gian xử lý, kết nối, prefetch và ACK. Nếu cluster còn node nhưng quorum queue mất khả năng ghi, cần kiểm tra **quorum của chính queue đó**, không dừng ở việc thấy ít nhất một broker process còn chạy.

Khi dùng giao diện Management (nếu plugin được bật), nên đặt cạnh nhau các chỉ số connection/channel, publish rate, deliver/ack rate, queue depth, unacked deliveries, tài nguyên node và tình trạng replica/leader. Đừng suy từ một số liệu đơn lẻ rằng nguyên nhân nằm ở Erlang process hay logic nghiệp vụ.

## 9. Tình huống luyện tư duy kiến trúc

**Tình huống A — Node vẫn chạy nhưng consumer không nhận:** Publisher publish thành công tới `events`, tuy nhiên `billing.order-created` không tăng. Cần kiểm tra exchange cùng vhost, routing key, binding và trạng thái unroutable. Nếu publisher confirm đã thành công, điều đó **chưa loại trừ lỗi định tuyến**.

**Tình huống B — Cluster ba node, một node hỏng:** Queue nằm trên node hỏng. Nếu đó là classic queue với một bản dữ liệu, các node còn lại không tự cung cấp bản sao của message. Nếu đó là quorum queue ba thành viên đặt trên ba node và còn đa số khỏe mạnh, queue có thể tiếp tục sau khi leader được bầu/ổn định.

**Tình huống C — Consumer ghi DB rồi mất kết nối trước khi ack:** Broker có thể phát lại cùng message. Giải pháp không phải “tăng số Erlang process”; consumer phải kiểm soát tính idempotent, thứ tự commit và acknowledgement.

**Tình huống D — Nhiều ứng dụng mở hàng nghìn connection:** RabbitMQ tiêu tốn tài nguyên để quản lý connection/protocol state. Cần xem lại chiến lược dùng connection/channel của client và giới hạn tài nguyên trước khi tăng số node.

## 10. Tự kiểm tra

1. Vì sao Erlang process bên trong BEAM khác với OS process chạy RabbitMQ node? Một AMQP channel có phải một process Erlang không?
2. Khi broker restart một process xử lý nội bộ, liệu message có chắc chắn còn hay không? Những cấu hình nào quyết định độ bền?
3. Publisher confirm và `basic.ack` của consumer phản hồi cho **hai phía** nào và bảo đảm điều gì?
4. Vì sao cluster có ba RabbitMQ node vẫn có thể mất khả năng phục vụ một queue sau khi một node hỏng?
5. Nếu `messages_ready` và `messages_unacknowledged` cùng tăng, bạn sẽ quan sát thành phần nào trước?

**Ghi nhớ:** Erlang/OTP cung cấp cơ chế thực thi đồng thời và giám sát lỗi bên trong RabbitMQ; **node** là đơn vị broker chạy trên BEAM; **connection/channel** là giao diện giao thức với ứng dụng; **exchange/binding** quyết định routing; còn **queue engine, lưu trữ và replication** quyết định cách message được giữ, giao và phục hồi. Hiểu đúng ranh giới này giúp chọn topology, acknowledgement, quorum queue và chiến lược vận hành phù hợp cho hệ thống nhắn tin bất đồng bộ.
