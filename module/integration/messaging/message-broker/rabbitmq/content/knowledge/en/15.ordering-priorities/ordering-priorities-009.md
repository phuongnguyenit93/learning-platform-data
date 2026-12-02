# Phân biệt message priority với consumer priority

Một ứng dụng có ba loại công việc: **cập nhật trạng thái thanh toán khẩn cấp**, **gửi thông báo thông thường** và **tạo báo cáo nền**. Khi RabbitMQ nhận nhiều message, ứng dụng muốn xử lý thanh toán trước báo cáo. Đồng thời, đội vận hành muốn ưu tiên **consumer chuyên dụng** trong giờ làm việc nhưng vẫn để **consumer dự phòng** nhận việc khi consumer chính quá bận hoặc bị ngắt kết nối.

Hai nhu cầu đó thường bị gọi chung là “ưu tiên RabbitMQ” dù thuộc **hai cơ chế hoàn toàn khác nhau**:

- **Message priority** ưu tiên **message nào trong queue** sẽ được chọn để giao tiếp theo.
- **Consumer priority** ưu tiên **consumer nào đang đăng ký với queue** sẽ được chọn để nhận delivery tiếp theo.

Hai cơ chế có thể dùng riêng hoặc kết hợp; chúng **không thay thế nhau** và không tự bảo đảm độ trễ hay thứ tự hoàn tất nghiệp vụ.

Bài học thuộc chương **Thứ tự và ưu tiên** trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Nội dung tập trung vào **phân biệt message priority với consumer priority** của RabbitMQ AMQP 0-9-1, cách cấu hình qua RabbitMQ Java Client/Spring AMQP, ảnh hưởng của queue type và phiên bản, prefetch, ACK/NACK, retry, dead-letter, ordering, publisher confirms, giới hạn tải và vận hành cluster. Các ví dụ dùng vhost và queue riêng để thực hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đúng **`basic.properties.priority`** (thuộc message) và **`basic.consume` argument `x-priority`** (thuộc consumer).
2. Hiểu vai trò `x-max-priority` với **classic queue**, và giới hạn ưu tiên của **quorum queue theo phiên bản**.
3. Dự đoán delivery cho các message có priority khác nhau **khi chúng vẫn ở trạng thái ready**.
4. Giải thích khi nào một **consumer priority thấp** được phép nhận message dù consumer ưu tiên cao còn kết nối.
5. Nhận diện ảnh hưởng của **prefetch, competing consumers, requeue/redelivery, xử lý song song** đến thứ tự.
6. Viết Java Client producer có message priority, Java consumer đăng ký `x-priority` và ví dụ Spring AMQP tương ứng.
7. Thiết kế lab so sánh **chỉ message priority**, **chỉ consumer priority**, và **kết hợp hai cơ chế**.
8. Chọn kiến trúc ưu tiên có giới hạn, kiểm soát starvation, SLO, durability và idempotency.

## 2. Hai câu hỏi khác nhau: message nào, consumer nào?

~~~mermaid
flowchart LR
    P["Publisher"] -->|"properties.priority=0/2/4"| E{"Exchange"}
    E --> Q[("Priority-capable Queue<br/>Ready messages")]
    Q -->|"Bước 1: chọn message<br/>theo ưu tiên queue"| S["Delivery candidate"]
    S -->|"Bước 2: chọn consumer<br/>theo x-priority/credit"| H["Consumer H<br/>x-priority=10"]
    S -->|"Khi H blocked"| L["Consumer L<br/>x-priority=0"]
    H -.->|"ACK/NACK"| B["RabbitMQ broker"]
    L -.->|"ACK/NACK"| B
~~~

Sơ đồ biểu diễn **hai quyết định logic** của broker, không phải hai RPC riêng giữa các thành phần. Cách queue dispatch thực tế phụ thuộc kiểu queue, prefetch và sự có mặt của các consumer.

| Tiêu chí | **Message priority** | **Consumer priority** |
| --- | --- | --- |
| Câu hỏi | “Message **nào** nên được giao trước?” | “Consumer **nào** nên nhận delivery trước?” |
| Gắn với | **Message properties** của lần publish | **Đăng ký consumer** với `basic.consume` |
| Java Client | `new AMQP.BasicProperties.Builder().priority(4)` | `channel.basicConsume(queue, false, Map.of("x-priority",10), …)` |
| Cấu hình queue | Classic: `x-max-priority`; quorum: tùy phiên bản, không dùng argument này | **Không cần** `x-max-priority` |
| Giá trị mặc định | Classic: message không priority tương đương 0; quorum 4.3+: mặc định 4 | Consumer không khai báo tương đương 0 |
| Phạm vi | Những message còn được queue lựa chọn để **dispatch** | Các consumer đang đăng ký **cùng một queue** |
| Có thể khiến tác vụ đang chạy bị dừng? | **Không** | **Không** |
| Có bảo đảm hoàn tất nghiệp vụ đúng thứ tự? | **Không** | **Không** |
| Rủi ro | Low-priority latency, hoarding vì prefetch, chi phí queue | Consumer dự phòng thiếu lưu lượng, lệ thuộc consumer chính |

**Nhớ nhanh:** message priority ở phía **publisher và queue**; consumer priority ở phía **consumer subscription và broker dispatcher**.

## 3. Lifecycle và vị trí áp dụng priority

Một message đi qua các bước:

1. Publisher phát tới **exchange** với `routingKey` và có thể đặt `BasicProperties.priority`.
2. Exchange dùng **binding** để đưa message tới một hoặc nhiều queue; **priority không thay routing key**.
3. Mỗi queue tự áp dụng chính sách ưu tiên **message** theo **kiểu queue và phiên bản**.
4. Khi có message sẵn giao, broker xét các consumer hiện tại và ưu tiên **consumer** có `x-priority` cao mà đang **active**.
5. Message được gửi đi kèm **delivery tag** trên consuming channel; delivery ấy có thể đã bị loại khỏi vùng ready của queue.
6. Consumer xử lý rồi **ACK/NACK/reject**; nếu requeue/redelivery, thứ tự có thể thay đổi.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Queue
    participant H as High-priority Consumer
    participant L as Low-priority Consumer
    P->>E: Publish A (message priority=1)
    E->>Q: Route A
    P->>E: Publish B (message priority=4)
    E->>Q: Route B
    Note over Q: Nếu cả hai vẫn ready:<br/>queue có thể chọn B trước A
    Q->>H: Deliver B (H active, x-priority=10)
    Note over H: H đang giữ delivery, chạm prefetch
    Q->>L: Deliver A (L active, x-priority=0)
    H->>Q: Consumer ACK B
    L->>Q: Consumer ACK A
~~~

Không hiểu hình trên thành “broker luôn đợi message B rồi mới giao A”. **Nếu A đã được giao trước khi B tới, B không thể quay lại giành chỗ của A.**

## 4. Message priority của classic queue: ba thao tác bắt buộc

Với **classic queue**, để áp dụng ưu tiên khi chọn message:

1. **Khai báo queue với `x-max-priority`** ngay khi tạo. Chẳng hạn 4 nghĩa là queue có các mức 0–4.
2. Publisher đặt `priority` trong **AMQP BasicProperties** của từng message.
3. Đợi các message thực sự **nằm trong queue** hoặc có nhiều message sẵn để lựa chọn rồi quan sát thứ tự dispatch.

~~~java
import java.util.Map;

channel.queueDeclare(
    "lab.priority.classic.q",
    true,  // durable
    false, // exclusive
    false, // autoDelete
    Map.of("x-max-priority", 4)
);

var lowProps = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .priority(0).deliveryMode(2).build();

var highProps = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .priority(4).deliveryMode(2).build();
~~~

**Đây là queue argument, không phải consumer argument**. Dòng `x-max-priority` **không** đồng nghĩa với `x-priority`.

### Các trường hợp cần nhớ

| Queue | Message `priority` | Cách xử lý trong **classic queue** |
| --- | --- | --- |
| Không khai báo `x-max-priority` | 4 | Queue mặc định **không ưu tiên** message theo property này |
| `x-max-priority=4` | 4 | Mức ưu tiên 4 |
| `x-max-priority=4` | 1 | Mức ưu tiên 1 |
| `x-max-priority=4` | Không đặt | Xem như mức 0 |
| `x-max-priority=4` | 9 | Xem như mức tối đa 4 đối với queue |

AMQP `priority` thuộc basic properties kiểu số nguyên không dấu một byte (phạm vi **0–255**). Số càng cao nghĩa là priority càng cao; **không nên tạo 255 lớp ưu tiên vì chỉ muốn job khẩn**.

### Không cấu hình `x-max-priority` qua policy

RabbitMQ **không hỗ trợ** định nghĩa `x-max-priority` của classic queue qua runtime policy: cấu trúc ưu tiên của queue không phải một thiết lập an toàn để đổi động sau khi queue đã được tạo.

Nếu queue hiện hữu được tạo **không có** `x-max-priority`, việc gọi `queueDeclare` lại cùng tên nhưng thêm argument có thể gây **`PRECONDITION_FAILED`** do thuộc tính queue không tương đương. Đừng xóa queue production để “sửa lỗi”; hãy chuẩn bị queue mới/migration, kiểm tra backlog và luồng chuyển đổi.

## 5. Chi phí của nhiều mức ưu tiên với classic queue

Với classic priority queue, RabbitMQ cần quản lý các **sub-queues / trạng thái riêng theo mức priority**. Số mức càng nhiều làm tăng chi phí CPU, memory và công việc điều phối; nó không mang lại lợi ích nếu nghiệp vụ chỉ có vài lớp.

| Số lớp | Ví dụ | Đánh giá |
| ---: | --- | --- |
| 1 (không dùng ưu tiên) | Tất cả job ngang nhau | Đơn giản nhất |
| 2–4 | Low / Normal / High / Critical | Thường đủ để biểu diễn SLO nghiệp vụ |
| 10 | Nhiều phân cấp | Cần benchmark và tránh complexity |
| 100+ | Gần như mỗi khách hàng một mức | Thường khó vận hành, overhead cao |

RabbitMQ khuyến nghị **số mức nhỏ, lý tưởng 2–4** cho classic priority queues. Không biến `priority` thành “điểm khách hàng 0–100” chỉ vì API cho phép. Hãy gom vào một vài nhóm SLO và áp dụng rate limit/fairness riêng khi cần.

## 6. Message priority trên quorum queue: phụ thuộc phiên bản

**Không được khẳng định “quorum queue không hỗ trợ priority” cho mọi phiên bản**; cũng không được đem `x-max-priority` của classic queue áp vào quorum queue rồi mong kết quả giống hệt.

| RabbitMQ | Hành vi message priority của **quorum queue** |
| --- | --- |
| **3.13** | Không hỗ trợ message priority như classic queue |
| **4.0–4.2** | Mô hình **hai nhóm**, normal/high, tỷ lệ dispatch tương đối **2:1** giữa high và normal; **không** phải sắp xếp nghiêm ngặt theo 32 mức |
| **4.3 trở lên** | Hỗ trợ **32 mức ưu tiên 0–31**, strict priority ở hàng ready, có các ngoại lệ về prefetch và returned messages |

Theo tài liệu RabbitMQ 4.3+, quorum queue **luôn bật** dải priority 0–31. Argument `x-max-priority` **chỉ áp dụng classic queue** và **bị bỏ qua với quorum queue**; không cần dùng để kích hoạt message priority của quorum. Message priority lớn hơn 31 được ép về 31; **message không đặt priority** trong quorum 4.3+ được xử lý như mức **4**, khác classic queue mặc định 0.

~~~java
// Quorum queue: ưu tiên message theo semantics phiên bản.
channel.queueDeclare(
    "lab.priority.quorum.q",
    true, false, false,
    Map.of("x-queue-type", "quorum")
);
// KHÔNG đưa x-max-priority=4 vào để cấu hình quorum.
~~~

**Ảnh hưởng tới migration:** nếu đổi từ classic priority queue (`x-max-priority=4`, default 0) sang quorum RabbitMQ 4.3+ (default 4, tối đa 31), thứ tự ưu tiên tương đối của message **không đặt priority** có thể đổi. Cần kiểm tra phiên bản, đổi hợp đồng publish và test lại trước khi chuyển đổi topology.

### Requeue và TTL trên quorum 4.3+

Quorum queue 4.3+ xử lý **returned messages** (do nack/reject/requeue theo cơ chế tương ứng) trong luồng **returns queue theo thứ tự trả về**, không luôn theo priority gốc. Nó cũng có cơ chế quét message TTL theo các mức ưu tiên. **Không được thiết kế thuật toán lấy `priority` làm bất biến thứ tự sau mọi lần requeue**.

Tài liệu chính thức: [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) và [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues). Chi tiết này **nhạy cảm với phiên bản**; xác minh broker thật trước triển khai.

## 7. Priority chỉ ảnh hưởng message còn sẵn để dispatch

Giả sử queue **classic** bật `x-max-priority=4` và chưa có consumer.

| Thời điểm | Message được publish | Priority | Trạng thái trước khi consume |
| --- | --- | ---: | --- |
| T1 | L-1 | 0 | Ready |
| T2 | L-2 | 0 | Ready |
| T3 | H-1 | 4 | Ready |
| T4 | M-1 | 2 | Ready |

Khi một consumer **bắt đầu sau T4** và xử lý từng delivery, bạn có thể quan sát thứ tự dispatch dự kiến:

~~~text
H-1 (4) -> M-1 (2) -> L-1 (0) -> L-2 (0)
~~~

Trái lại, khi consumer đã active **trước T1**, L-1/L-2 có thể được giao ngay và trở thành unacked; H-1 đến sau **không lấy lại được** các delivery ấy.

~~~mermaid
flowchart TD
    A["L-1 được deliver rồi<br/>đang UNACKED"] --> C["Consumer đang xử lý L-1"]
    H["H-1 mới đến<br/>priority=4"] --> Q[("Ready queue")]
    Q --> F{"Consumer còn credit?"}
    F -->|"Có"| N["H-1 có thể được giao"]
    F -->|"Không"| W["H-1 phải chờ"]
    C -.->|"ACK L-1"| F
~~~

**Message priority không preempt** message đã giao, không hủy transaction đang chạy và không đảm bảo message khẩn nhất luôn có latency thấp nhất.

## 8. Prefetch có thể che mất hiệu ứng message priority

Một consumer với `prefetch=50` có thể được giao trước 50 message priority thấp. Sau đó publisher mới gửi message priority cao; message mới nằm ở queue nhưng consumer đã đạt quota unacked.

| Tình huống | Điều có thể xảy ra |
| --- | --- |
| `prefetch=1`, xử lý tuần tự | Hạn chế số message low đang ở consumer; high có cơ hội được chọn sớm hơn khi queue dispatch |
| `prefetch=10` | Một số low đã giao trước high, nhưng broker còn có thể ưu tiên high trong phần ready |
| `prefetch=50`, callback xử lý chậm | Nhiều low unacked; high đến muộn có thể phải đợi hết credit |
| Consumer chạy nhiều worker song song | Thứ tự **hoàn tất nghiệp vụ** có thể khác thứ tự **delivery** |

**Prefetch không tạo thêm worker threads.** Tăng prefetch có thể cải thiện throughput cho message nhanh nhưng cũng làm hàng đợi nội bộ của consumer dài hơn và gây **head-of-line blocking** cho message ưu tiên cao đến muộn.

Nếu SLO urgent nghiêm ngặt, cân nhắc **queue riêng** và worker capacity riêng thay vì dựa hoàn toàn vào message priority trong một queue chứa tải nền.

## 9. Consumer priority: `x-priority` trong đăng ký `basic.consume`

Consumer priority **không phải một thuộc tính của message**. Khi đăng ký consumer, application truyền một integer `x-priority` để broker chọn consumer ưu tiên cao trong **cùng queue**.

~~~java
// RabbitMQ Java Client: map này truyền cho BASIC.CONSUME.
var consumerArguments = Map.<String, Object>of("x-priority", 10);

String consumerTag = channel.basicConsume(
    "lab.consumer.priority.q",
    false,             // manual ACK
    consumerArguments,
    deliverCallback,
    cancelCallback
);
~~~

Quy tắc:

- **Số lớn hơn = consumer được ưu tiên nhận delivery hơn** khi còn active.
- Không khai báo `x-priority` có giá trị **0**.
- Cho phép **số âm và dương**, ví dụ `-5`, `0`, `10`; không có ý nghĩa “ưu tiên ID message”.
- Nếu **nhiều consumer cùng mức cao nhất và đều active**, broker có thể phân phối tương đối **round-robin** trong nhóm ấy.
- Mức ưu tiên chỉ có ý nghĩa **giữa các consumer đăng ký cùng queue**. Consumer đọc queue A không tranh `x-priority` với consumer của queue B.

Đối với Java Client, `basicConsume(..., args, ...)` là nơi khai báo; không có `x-priority` trong `BasicProperties` của publisher.

## 10. “Active” và “blocked” quyết định consumer nào được giao

Một consumer `x-priority=10` chỉ được ưu tiên **khi nó active**, nghĩa là broker có thể giao thêm delivery cho nó mà không phải chờ. Nó có thể **blocked** khi:

- Đã đạt **giới hạn unacknowledged do `basicQos(prefetch)`**.
- Đường mạng hoặc trạng thái connection khiến nó **không thể nhận** tiếp.
- Các ràng buộc khác của scheduler/queue type tác động khả năng dispatch.

Khi consumer ưu tiên cao **blocked**, RabbitMQ có thể giao cho consumer ưu tiên thấp **đang active**. Nó **không nhất thiết đợi** consumer cao được giải phóng quota mới chịu gửi.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant H as H (x-priority=10, prefetch=1)
    participant L as L (x-priority=0, prefetch=1)
    Q->>H: Deliver M1
    Note over H: Đang xử lý M1,<br/>unacked=1 (blocked)
    Q->>L: Deliver M2
    L->>Q: basic.ack M2
    H->>Q: basic.ack M1
    Q->>H: Deliver M3 (H lại active)
~~~

### Ví dụ: đội chính và đội dự phòng

| Consumer | `x-priority` | Prefetch | Công suất giả định | Vai trò |
| --- | ---: | ---: | --- | --- |
| Main | 10 | 1 | 1 job/giây | Ưu tiên nhận khi còn credit |
| Backup | 0 | 1 | 4 job/giây | Nhận việc khi Main blocked |

Main không phải “chủ sở hữu” độc quyền của queue. Nếu Main đang giữ một message chưa ACK và hết quota, Backup có thể làm việc song song. Nếu cần **đúng một active consumer tại mọi thời điểm**, hãy xem tính năng **Single Active Consumer**, không dùng consumer priority như một khóa loại trừ tuyệt đối.

## 11. Consumer priority không bảo đảm dự phòng hoàn toàn nhàn rỗi

Hai mô hình rất khác nhau:

| Mong muốn | Có thể dùng `x-priority` không? | Lưu ý |
| --- | --- | --- |
| Ưu tiên các worker chính, worker khác giúp khi họ bận | **Có** | Main bị block bởi prefetch, Backup nhận việc |
| Chỉ một worker nhận tất cả cho tới khi nó chết | **Không chỉ bằng `x-priority`** | Cân nhắc Single Active Consumer |
| Worker A dành riêng cho message priority=4, B chỉ xử lý priority=0 | **Không** | `x-priority` không định tuyến dựa trên priority của message |
| Chuyển workload khẩn sang pool riêng | **Dùng queue/routing riêng** | Exchange route qua binding tới đúng queue |
| Thay đổi consumer priority khi queue có message chờ | Có thể đăng ký lại với argument mới | Cần cancel/reconsume/restart theo chiến lược an toàn |

**Cạm bẫy phổ biến:** tạo một consumer `x-priority=100` rồi mong message `priority=100` chỉ đến consumer ấy. RabbitMQ **không ghép hai con số này thành bộ lọc**.

## 12. Kết hợp cả hai: bốn tình huống cần phân biệt

Xét queue classic priority với `x-max-priority=4`, consumer H ưu tiên 10 và consumer L ưu tiên 0.

| Message đang **ready** | H có credit? | L có credit? | Điều thường xảy ra |
| --- | --- | --- | --- |
| High và Low | Có | Có | Queue ưu tiên **High**, broker giao cho **H** |
| High và Low | **Không** | Có | Queue ưu tiên **High**, broker có thể giao cho **L** |
| Chỉ Low | Có | Có | H nhận **Low** dù L đang chờ; không có filter theo loại message |
| High và Low | Không | Không | Không thể giao thêm cho đến khi quota/capacity mở ra |

~~~mermaid
flowchart TD
    Q[("Queue: High=4, Low=0")] --> M{"Message nào<br/>nên dispatch?"}
    M -->|"High còn ready"| HI["Chọn message High"]
    M -->|"Không có High"| LO["Chọn message Low"]
    HI --> C{"H có thể nhận?"}
    LO --> C
    C -->|"Có"| H["Consumer H, x-priority=10"]
    C -->|"Không; L active"| L["Consumer L, x-priority=0"]
~~~

Đây là **mô hình tư duy**, không phải mô tả một lịch dispatch mang tính nguyên tử có thể dùng để dự đoán mọi thứ tự giao thực tế. Prefetch, cạnh tranh consumer, requeue, queue type và thời điểm đến đều có thể thay đổi quan sát.

## 13. Không đánh đồng ưu tiên với bảo đảm thứ tự

Với message priority, một message tạo **sau** có priority cao có thể được **dispatch trước** message tạo trước nhưng priority thấp khi cả hai còn ready. Với consumer priority, consumer được ưu tiên nhận không đồng nghĩa **xử lý xong trước** một consumer khác.

~~~text
Publish:  order-A (priority=0) -> order-B (priority=4)
Dispatch: order-B -> order-A          (priority queue, cùng ready)
Complete: order-A -> order-B          (nếu workers xử lý thời gian khác nhau)
~~~

### Nếu cần thứ tự theo đơn hàng/tài khoản

Giả sử một order phải đi qua `CREATED → PAID → SHIPPED`. Message priorities có thể đưa `SHIPPED` lên trước `CREATED` khi priority khác nhau, làm projection nghiệp vụ sai nếu không có version check.

Các phương án phù hợp hơn:

1. **Sequence/version theo entity** và consumer kiểm tra version trước khi áp dụng trạng thái.
2. **Phân vùng routing** theo `orderId` tới queue/consumer có xử lý tuần tự phù hợp.
3. **Single Active Consumer** hoặc một consumer xử lý tuần tự theo queue khi cần ordering, với giới hạn throughput.
4. **Idempotency** cho redelivery và publisher retry; priority không loại duplicate.
5. **Compensating/reconciliation** khi event đến muộn hoặc out of order.

Một queue ưu tiên không phải FIFO toàn cục, và **Single Active Consumer không sửa được thứ tự business event đã bị thay đổi bởi message priority hoặc do publisher phát sai thứ tự**.

## 14. Single Active Consumer và consumer priority không đồng nghĩa

**Single Active Consumer (SAC)** được bật bằng queue argument `x-single-active-consumer=true`. Khi bật, queue chỉ có **một consumer active để nhận message tại một thời điểm**; consumer khác đợi chuyển giao khi active consumer không còn phù hợp.

| Đặc điểm | Consumer priority thông thường | Single Active Consumer |
| --- | --- | --- |
| Có thể nhiều consumer nhận message cùng lúc? | **Có**, khi mức cao bị blocked, mức thấp có thể nhận | Thông thường **không**, một active consumer |
| Mục đích chính | Ưu tiên phân phối năng lực xử lý | Tránh dispatch song song và hỗ trợ takeover |
| Liên quan `x-priority` | Quy tắc chính khi chọn consumer đang active | Có tương tác phụ thuộc queue type/version |
| Bật ở đâu? | `basic.consume` argument `x-priority` | Queue argument `x-single-active-consumer=true` |
| Có tự bảo đảm hoàn tất theo thứ tự? | Không | Không nếu listener xử lý async/out-of-order hoặc nghiệp vụ thiếu sequencing |

### Chi tiết quan trọng theo queue type

- Với **quorum queue từ RabbitMQ 4.0**, khi bật SAC, một consumer mới đăng ký có `x-priority` cao hơn consumer active có thể được **chuyển làm active** sau khi những delivery cũ được ACK theo điều kiện tương ứng.
- Với **classic queue bật SAC**, đừng giả định một consumer mới ưu tiên cao sẽ giành vị trí active ngay giống quorum. Cần kiểm tra mô hình chọn consumer và failover thực tế; việc đăng ký đầu tiên và vòng đời active consumer có ý nghĩa.
- Với **quorum queue**, `exclusive consumer` không phải cách thay SAC cho yêu cầu một consumer active.

Đây là hành vi **SAC khác với điều phối competing consumers thường**. Nếu bài toán đơn giản là “worker dự phòng giúp lúc worker chính chạm prefetch”, không cần bật SAC. Nếu yêu cầu “chỉ một worker xử lý queue”, cần xem SAC và bảo đảm xử lý tuần tự.

## 15. Starvation, fairness và lựa chọn queue riêng

Cả hai cơ chế ưu tiên đều có thể làm một nhóm bị chờ:

1. **Message starvation**: message priority thấp chờ lâu khi message priority cao liên tục đến.
2. **Consumer starvation**: consumer `x-priority` thấp hầu như không nhận delivery vì consumer cao luôn active, còn credit.

### Starvation phụ thuộc queue type

- **Quorum queue RabbitMQ 4.3+** có strict message priority; luồng high priority liên tục **có thể làm low priority chờ vô thời hạn**.
- **Classic priority queue** có cách luân phiên theo các sub-queues nhằm tránh một số hình thức starvation tuyệt đối, nhưng **không tạo cam kết latency cho low priority**. Trong thực tế, low priority vẫn có thể chịu đợi lâu.
- **Quorum 4.0–4.2** dùng hai nhóm với tỷ lệ dispatch tương đối, khác hẳn strict 4.3+. Khi nâng cấp phải đo lại latency theo từng nhóm.
- **Consumer priority** chọn consumer, không bảo đảm “mọi consumer đều được giao một tỷ lệ cố định”. Backup có thể gần như không có traffic lúc main khỏe.

### Giải pháp khi có SLO độc lập

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Direct / Topic Exchange"}
    E -->|"order.urgent"| UH[("urgent.q")]
    E -->|"order.normal"| NO[("normal.q")]
    E -->|"report.background"| LO[("background.q")]
    UH --> C1["Reserved urgent workers"]
    NO --> C2["Normal workers"]
    LO --> C3["Limited background workers"]
~~~

**Tách thành nhiều queue** thường phù hợp hơn một priority queue khi:

- Công việc khẩn cần **năng lực xử lý tối thiểu được dành riêng**.
- Từng nhóm có retry/DLX/TTL khác nhau.
- Muốn đo trực tiếp p95/p99 latency và alert theo nhóm.
- Cần tạm dừng background mà không ảnh hưởng đường khẩn.
- Có quy tắc fairness/quota bắt buộc giữa các khách hàng.

Ưu điểm của một priority queue là **ít topology hơn** và consumer có thể dùng chung pool; nhược điểm là khó đảm bảo **tỷ lệ năng lực** hoặc deadline cho mọi nhóm. Quyết định nên dựa trên SLO và benchmark.

## 16. Java Client: khai báo topology riêng cho hai bài lab

Chúng ta dùng RabbitMQ Java Client 5.x (`com.rabbitmq:amqp-client`), Java 11+, broker `localhost:5672` và vhost `priority-lab` đã tạo. User lab có quyền cấu hình exchange/queue, publish, consume. **Không dùng queue production**.

Hai queue dùng chung durable direct exchange, nhưng **chức năng khác nhau**:

| Tài nguyên | Loại | Chức năng |
| --- | --- | --- |
| `lab.priority.events` | Durable direct exchange | Route các message test |
| `lab.priority.classic.q` | Classic queue, durable, `x-max-priority=4` | Thử **message priority** |
| `lab.consumer.priority.q` | Classic queue thường, durable | Thử **consumer priority**, không có message priority queue |
| Binding `message-demo` | Exchange → priority queue | Đường thử message priority |
| Binding `consumer-demo` | Exchange → thường queue | Đường thử consumer priority |

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class PriorityTopology {
    static final String EXCHANGE = "lab.priority.events";
    static final String MESSAGE_QUEUE = "lab.priority.classic.q";
    static final String CONSUMER_QUEUE = "lab.consumer.priority.q";

    private PriorityTopology() {}

    static void declare(Channel channel) throws IOException {
        channel.exchangeDeclare(
            EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
            MESSAGE_QUEUE, true, false, false,
            Map.of("x-max-priority", 4));
        channel.queueDeclare(
            CONSUMER_QUEUE, true, false, false, null);
        channel.queueBind(
            MESSAGE_QUEUE, EXCHANGE, "message-demo");
        channel.queueBind(
            CONSUMER_QUEUE, EXCHANGE, "consumer-demo");
    }
}
~~~

**Lưu `PriorityTopology` thành file riêng** nếu dùng Java project nhiều class. Thư viện RabbitMQ không tự tạo vhost hoặc user; cần cấu hình chúng trong broker lab trước.

### Không chỉnh thuộc tính queue hiện hữu bừa bãi

Nếu `lab.priority.classic.q` đã tồn tại mà không có `x-max-priority`, lời gọi khai báo không tương đương có thể bị từ chối và đóng channel. Dùng tên queue test mới hoặc migration an toàn; **không purge/xóa queue có dữ liệu thật** để vượt lỗi declare.

## 17. Java Client: publisher có message priority

Chương trình runnable sau dùng **publisher confirms** để biết broker đã xác nhận các publish attempts; `priority` là thuộc tính message, **không phải cấu hình consumer**. Có hai mode:

- `message`: gửi các message khác priority tới **priority queue**; chạy **trước khi bật consumer**.
- `consumer`: gửi một loạt message bình thường tới **non-priority queue** để kiểm chứng consumer priority.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class PriorityPublisherDemo {
    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "message" : args[0];
        if (!mode.equals("message") && !mode.equals("consumer")) {
            throw new IllegalArgumentException(
                "Usage: PriorityPublisherDemo message|consumer");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("priority-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            PriorityTopology.declare(channel);
            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.println(
                    "RETURN " + returned.getRoutingKey()
                    + " / " + returned.getReplyText());
            });
            channel.confirmSelect();
            String runId = UUID.randomUUID().toString();

            if (mode.equals("message")) {
                publish(channel, runId + "-L1", "message-demo", 0);
                publish(channel, runId + "-L2", "message-demo", 0);
                publish(channel, runId + "-H1", "message-demo", 4);
                publish(channel, runId + "-M1", "message-demo", 2);
            } else {
                for (int i = 1; i <= 12; i++) {
                    publish(channel, runId + "-N" + i, "consumer-demo", 0);
                }
            }

            channel.waitForConfirmsOrDie(10_000L);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable messages: " + returns.get());
            }
            System.out.println("Publish attempts confirmed");
        }
    }

    private static void publish(
            Channel channel, String eventId,
            String routingKey, int priority) throws Exception {
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .priority(priority) // MESSAGE priority
                .deliveryMode(2)
                .contentType("text/plain")
                .build();
        channel.basicPublish(
            PriorityTopology.EXCHANGE,
            routingKey,
            true, // mandatory: nhận return nếu unroutable
            props,
            eventId.getBytes(StandardCharsets.UTF_8));
        System.out.printf(
            "PUBLISH %s priority=%d key=%s%n",
            eventId, priority, routingKey);
    }
}
~~~

**Lưu ý:** có `waitForConfirmsOrDie` không có nghĩa consumer đã xử lý xong, và một publish có thể được broker confirm **dù không route tới queue đích** nếu không xử lý returns. Ví dụ có return listener và binding được tạo trước.

## 18. Java Client: consumer truyền `x-priority` trong `basic.consume`

Chương trình tiếp theo nhận bốn đối số: tên queue, consumer priority, prefetch, delay giả lập. Dùng mỗi JVM/process một consuming channel để tránh lẫn delivery tags, và `basicAck(tag,false)` **sau khi xử lý**.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class PriorityConsumerDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "Usage: PriorityConsumerDemo <queue> <xPriority>"
                + " <prefetch> <delayMs>");
        }
        String queue = args[0];
        int consumerPriority = Integer.parseInt(args[1]);
        int prefetch = Integer.parseInt(args[2]);
        long delayMs = Long.parseLong(args[3]);
        if (prefetch < 1 || delayMs < 0) {
            throw new IllegalArgumentException(
                "prefetch must be >= 1; delayMs >= 0");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("priority-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch);
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                Integer messagePriority =
                    delivery.getProperties().getPriority();

                System.out.printf(
                    "RECEIVED consumerPriority=%d messagePriority=%s"
                    + " tag=%d id=%s redelivered=%s%n",
                    consumerPriority, messagePriority, tag, body,
                    delivery.getEnvelope().isRedeliver());

                try {
                    // Mô phỏng xử lý đồng bộ: không phải transaction DB.
                    Thread.sleep(delayMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Không ACK công việc chưa hoàn tất; channel sẽ
                    // đóng khi kết thúc process, message có thể redeliver.
                    return;
                }

                channel.basicAck(tag, false);
                System.out.printf(
                    "ACK consumerPriority=%d id=%s%n",
                    consumerPriority, body);
            };

            // Tham số Map này thuộc CONSUMER, không thuộc message.
            String consumerTag = channel.basicConsume(
                queue, false, Map.of("x-priority", consumerPriority),
                onDelivery,
                cancelled -> System.err.println(
                    "Consumer cancelled: " + cancelled));

            System.out.printf(
                "Registered %s x-priority=%d prefetch=%d; Enter to stop%n",
                consumerTag, consumerPriority, prefetch);
            System.in.read();
            channel.basicCancel(consumerTag);
            // Lab: dừng nhanh có thể còn unacked; chúng sẽ được
            // giải quyết khi channel/connection đóng.
        }
    }
}
~~~

### Vì sao mã này thể hiện đúng hai ưu tiên?

- `messagePriority` là property do **publisher** đặt, có thể null nếu không đặt.
- `consumerPriority` là argument của **đăng ký consumer**, không được thay đổi bởi từng delivery.
- `basicQos(prefetch)` giới hạn số message outstanding theo consumer, cho phép consumer priority thấp nhận khi consumer cao **blocked**.
- `basicAck(tag,false)` chỉ ack delivery đã xử lý và gửi trên **chính channel nhận message**.
- Không dùng `basicAck(tag,true)` chỉ vì tag cao đã hoàn tất khi giao sang worker pool; sẽ ACK nhầm các delivery thấp hơn chưa xử lý.

Chương trình là **lab, không phải consumer production**: chưa có transaction/idempotency, retry phân loại, DLX, healthcheck, shutdown drain hoặc bảo vệ payload. Khi callback bị interrupt, delivery không ACK có thể bị giữ đến khi channel kết thúc; production cần quy trình cancel/close và xử lý lỗi rõ ràng.

## 19. Lab A: chứng minh message priority mà không cần consumer priority

**Điều kiện:** queue `lab.priority.classic.q` **trống, không có consumer** trước lúc publish. Nếu cần dữ liệu sạch, tạo vhost/queue lab mới; không purge queue có dữ liệu người khác.

### Các bước

1. Khởi chạy `PriorityPublisherDemo message`. Producer sẽ tạo topology và lần lượt gửi L1/L2 (priority 0), H1 (priority 4), M1 (priority 2).
2. **Sau khi publisher nhận đủ confirms**, chạy một `PriorityConsumerDemo` đọc `lab.priority.classic.q` với `x-priority=0, prefetch=1`.
3. Ghi nhận thứ tự `RECEIVED`. Không có consumer khác tranh queue và không requeue.
4. Lặp lại với một queue classic **không** `x-max-priority` để so sánh thứ tự gần FIFO.

~~~text
# Terminal 1: publisher, chạy xong rồi dừng.
java PriorityPublisherDemo message

# Terminal 2: consumer bắt đầu SAU khi publish xong.
java PriorityConsumerDemo lab.priority.classic.q 0 1 100
~~~

### Kết quả mong đợi

| Thứ tự publish | Priority | Thứ tự dispatch dự kiến khi cả 4 ready |
| --- | ---: | --- |
| L1 | 0 | Sau H1, M1 |
| L2 | 0 | Sau H1, M1 |
| H1 | **4** | Trước nhóm priority thấp |
| M1 | 2 | Sau H1, trước L1/L2 |

Một thứ tự dự kiến là **H1 → M1 → L1 → L2**. Không viết assertion rằng thứ tự này luôn đúng nếu bạn để consumer chạy **trước khi publish**, queue khác loại, có nhiều consumer, requeue hoặc lưu lượng đồng thời.

**Phân biệt:** đổi `x-priority` của consumer duy nhất từ 0 sang 10 không có consumer khác tranh sẽ **không giải thích** sự thay đổi thứ tự message. Thứ tự này đến từ **message priority** của classic queue.

## 20. Lab B: chứng minh consumer priority mà không có priority queue

Queue `lab.consumer.priority.q` là **classic queue thường**, không có `x-max-priority`. Hai process cùng đọc queue:

~~~text
# Terminal 1: consumer ưu tiên cao nhưng xử lý chậm
java PriorityConsumerDemo lab.consumer.priority.q 10 1 1500

# Terminal 2: consumer ưu tiên thấp nhưng xử lý nhanh
java PriorityConsumerDemo lab.consumer.priority.q 0 1 100

# Terminal 3: sau khi cả hai đã đăng ký
java PriorityPublisherDemo consumer
~~~

### Kỳ vọng cần quan sát

1. Khi H (`x-priority=10`) còn credit, broker ưu tiên giao cho H.
2. Khi H giữ một delivery chưa ACK và **prefetch=1** đã hết quota, L (`x-priority=0`) có thể nhận message tiếp theo.
3. Khi H ACK và có credit trở lại, H lại có thể được ưu tiên.
4. **Cùng message priority=0** được gửi tới H hoặc L; RabbitMQ không “đọc priority=0 rồi chọn consumer priority=0”.

Thứ tự cụ thể và tỷ lệ H/L **phụ thuộc timing, processing delay, prefetch, network và lúc consumer đăng ký**. Đo **số message từng consumer thực nhận** thay vì hứa mỗi 12 message phải chia theo một tỷ lệ cố định.

### Biến thể để chứng minh starvation

Thử `prefetch=10` cho H, vẫn để L có `prefetch=1`, gửi lượng message nhỏ hơn hoặc bằng quota của H. Có thể thấy H nhận phần lớn hoặc tất cả message trước khi L có cơ hội. Điều này **không** có nghĩa L bị lỗi; đó là hệ quả mong muốn của ưu tiên consumer khi H active.

### Khi H chết

Đóng **đúng process H của lab** khi H còn delivery chưa ACK. Sau khi broker phát hiện connection đóng, các delivery chưa ACK có thể được requeue, rồi L tiếp tục nhận. Cần quan sát `redelivered` và **idempotency** nếu nghiệp vụ giả lập được thay bằng DB thật.

## 21. Lab C: kết hợp hai cơ chế mà không đánh đồng chúng

Thí nghiệm này dùng `lab.priority.classic.q` có `x-max-priority=4` và **hai consumer đăng ký cùng queue**:

~~~text
# Đảm bảo queue chưa có message cũ; bật hai consumer.
java PriorityConsumerDemo lab.priority.classic.q 10 1 1500
java PriorityConsumerDemo lab.priority.classic.q 0 1 100

# Sau khi cả hai subscribe, gửi nhiều message test.
java PriorityPublisherDemo message
~~~

**Cần chú ý:** vì hai consumer đã active trước khi publish, một số L1/L2 có thể được giao ngay trước lúc H1 đến; các message đã dispatch **không được sắp xếp lại**. Nếu muốn tách rõ tác động message priority, hãy **publish đủ message trước rồi mới start consumers**, như Lab A.

### Bảng đối chiếu khi quan sát

| Quan sát | Cơ chế giải thích |
| --- | --- |
| H1 được dispatch trước L1/L2 đang cùng ready | **Message priority** |
| Consumer H nhận delivery trong lúc H còn credit | **Consumer priority** |
| Consumer L nhận message high | H có thể đang blocked, hoặc timing khác; **không có filter theo message priority** |
| Consumer H nhận message low | H là consumer được ưu tiên; message low vẫn hợp lệ |
| L1 đã unacked trước khi H1 đến | Không preempt delivery đã giao |
| Thứ tự `ACK` khác thứ tự `RECEIVED` | Xử lý song song / thời gian thực thi khác nhau |

Lập bảng với **thời điểm publish, lúc nhận, lúc bắt đầu xử lý và lúc commit** thay vì chỉ một danh sách tên message. Khi có cạnh tranh và retry, “thứ tự” là nhiều khái niệm khác nhau.

## 22. Spring AMQP: đặt message priority ở `RabbitTemplate`

Trong Spring Boot với `spring-boot-starter-amqp`, có thể khai báo classic queue priority qua Spring AMQP:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityQueueConfig {
    @Bean
    Queue messagePriorityQueue() {
        return QueueBuilder.durable("lab.priority.classic.q")
            .withArgument("x-max-priority", 4)
            .build();
    }

    @Bean
    DirectExchange priorityEvents() {
        return new DirectExchange("lab.priority.events", true, false);
    }

    @Bean
    Binding priorityMessageBinding(
            Queue messagePriorityQueue, DirectExchange priorityEvents) {
        return BindingBuilder.bind(messagePriorityQueue)
            .to(priorityEvents)
            .with("message-demo");
    }
}
~~~

Với Spring, đặt message priority ở `MessageProperties`:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringPriorityPublisher {
    private final RabbitTemplate template;

    public SpringPriorityPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String eventId, String payload, int priority) {
        if (priority < 0 || priority > 4) {
            throw new IllegalArgumentException("Lab supports 0..4");
        }
        template.convertAndSend(
            "lab.priority.events", "message-demo", payload,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setPriority(priority); // MESSAGE priority
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            });
        // Phương thức trả về KHÔNG phải publisher confirm.
    }
}
~~~

Ví dụ dùng tài nguyên đã được khai báo phù hợp; nếu ứng dụng chạy chung vhost và queue hiện hữu có argument khác, Spring/RabbitAdmin cũng có thể gặp lỗi redeclare. Production cần **publisher confirms, returns, outbox và idempotency**; phương thức `send` ngắn trên chỉ minh họa property ưu tiên.

### Quorum queue trong Spring

Quorum queue **không khai báo `x-max-priority`**. Với RabbitMQ 4.3+, message priority vẫn có thể được gửi bằng `props.setPriority(...)`, nhưng dải queue hỗ trợ **0–31**, giá trị lớn hơn bị clamp và mặc định khi thiếu property là 4. Đừng nhầm việc Spring cho phép đặt priority=100 với việc quorum queue có 101 lớp ưu tiên.

## 23. Spring AMQP: đặt consumer priority qua `@RabbitListener`

Trong Spring AMQP, thuộc tính `priority` của `@RabbitListener` có thể thiết lập **consumer priority cho endpoint listener**. Đây là một thuộc tính **khác hoàn toàn** với `MessageProperties.priority`.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: priority-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 1

app:
  consumer:
    priority: 10
    name: main
~~~

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PreferredTaskListener {
    private final TaskProcessor processor;

    public PreferredTaskListener(TaskProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.consumer.priority.q",
        priority = "${app.consumer.priority:0}")
    public void receive(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        Integer messagePriority =
            message.getMessageProperties().getPriority();
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "consumer got event=%s messagePriority=%s%n",
            eventId, messagePriority);
        processor.processIdempotently(eventId, payload);
        // Spring AUTO: container ACK sau khi listener thành công.
    }
}
~~~

`TaskProcessor` là service nghiệp vụ giả định và cần được triển khai riêng. Chạy **hai instance/process** của ứng dụng với `app.consumer.priority=10` và `0` để kiểm chứng competing consumers. Mỗi process chỉ cần một listener đăng ký cùng queue; **đừng chạy hai class consumer vô tình trong cùng process nếu muốn đo độc lập**.

**Chi tiết Spring cần lưu ý:**

- `@RabbitListener.priority` **không đổi priority mặc định cho mọi listener container**; nó áp dụng cho endpoint tương ứng theo phiên bản/framework.
- Spring có thể hỗ trợ cấu hình `x-priority` trực tiếp qua `SimpleMessageListenerContainer.setConsumerArguments(Map.of("x-priority",10))`. Khi cần policy đồng nhất cho toàn bộ container, dùng phương án này và xác minh consumer arguments thực nhận.
- Trong Spring, `acknowledge-mode: auto` nghĩa **container ACK sau listener thành công** theo semantics Spring; **khác** AMQP `autoAck=true`.
- Với listener xử lý async, không coi việc method return sớm là nghiệp vụ đã commit nếu chưa sử dụng API/mode hỗ trợ async ACK phù hợp.
- Để so sánh priority, đặt `prefetch=1`; mặc định prefetch của Spring có thể lớn hơn và ảnh hưởng mạnh tới phân phối.

### Không nên dùng `priority` để điều khiển thread scheduling trong JVM

`@RabbitListener(priority="10")` không phải Java `Thread.setPriority` và không làm code xử lý nhanh hơn. Nó chỉ chuyển thông tin **ưu tiên khi đăng ký consumer với RabbitMQ**.

## 24. Publisher confirm và consumer ACK vẫn bắt buộc

Cả hai loại priority đều là **gợi ý điều phối delivery**, không phải cơ chế durability:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant C as Preferred Consumer
    participant DB as Database
    P->>B: Publish eventId=E1, priority=4
    B-->>P: Publisher confirm ACK
    B->>C: Deliver E1 (x-priority=10)
    C->>DB: Transaction idempotent E1
    DB-->>C: COMMIT OK
    C->>B: Consumer basicAck(deliveryTag,false)
~~~

| Cơ chế | Giải quyết | **Không** giải quyết |
| --- | --- | --- |
| Message priority | Thứ tự lựa chọn message còn ready | Mất message do publish không confirm |
| Consumer priority | Consumer nào được ưu tiên nhận delivery | Consumer crash sau DB commit |
| Publisher confirms | Broker xác nhận publish attempt | Consumer commit nghiệp vụ |
| `mandatory`/returns | Phát hiện publish không route vào queue cuối | Tác vụ đã xử lý đúng |
| Manual ACK | Cho broker biết delivery đã xử lý theo hợp đồng client | Exactly-once side effect |
| Durable/quorum queue | Mức độ tồn tại và chịu lỗi node theo cấu hình | Khử trùng publisher retry |
| EventId/idempotency | Tránh tác dụng nghiệp vụ lặp trong phạm vi khóa/transaction | Thứ tự delivery tự động |

Nếu publisher timeout sau khi broker đã nhận, retry có thể tạo **hai message có cùng eventId** nhưng priority bất kỳ; RabbitMQ **không tự deduplicate `messageId`**. Nếu consumer crash sau commit trước ACK, broker có thể **redeliver**. Vì thế consumer cần **idempotency và ACK sau commit** bất kể priority.

## 25. Retry, dead-letter, TTL và ưu tiên

Priority ảnh hưởng **khi nào broker giao** một message; retry và DLX thay đổi **vị trí/vòng đời** của message.

| Cơ chế | Tương tác với ưu tiên |
| --- | --- |
| `basicNack(tag,false,true)` | Requeue; thứ tự có thể đổi, đặc biệt quorum 4.3+ có returns queue |
| `basicNack(tag,false,false)` | Có thể dead-letter nếu queue có DLX; không tự tạo DLQ |
| TTL/per-message expiration | Message có thể hết hạn khi chờ; quét expiry tùy queue type/version |
| Retry qua exchange/queue khác | Là **lần publish mới**; phải quyết định priority trên lần gửi đó |
| Quorum delivery limit | Có thể dead-letter/loại poison message khi vượt giới hạn theo phiên bản/policy |
| Publisher retry sau confirm UNKNOWN | Có thể tạo duplicate, **priority không chống trùng** |

### Bảo toàn SLO khi retry

Không mặc định giữ `priority=4` mãi nếu sự kiện **đã quá deadline** và việc xử lý trễ vô nghĩa. Nhưng cũng không tự hạ priority của lệnh thanh toán quan trọng mà chưa có hợp đồng nghiệp vụ. Quy tắc cần rõ:

1. Giữ `eventId` ổn định qua retry để consumer idempotent.
2. Có metadata `attemptCount`, `firstSeenAt`, `deadlineAt` đáng tin.
3. Retry theo **backoff/jitter**, không `nack(requeue=true)` nóng vô hạn.
4. Khi hết lượt hoặc quá deadline, **quyết định nghiệp vụ**: xử lý muộn, reject/audit, DLQ hoặc compensation.
5. Giám sát latency theo **priority class** và theo **consumer**; không chỉ nhìn tổng throughput.

### Classic priority queue, TTL và max-length

Classic queue có các lưu ý về thời điểm message TTL được xử lý khi các priority sub-queues hoạt động; message priority thấp có thể hiện diện trong thống kê một thời gian ngay cả khi đã expired, trước lúc được quét/loại. Ngoài ra, **max-length với `drop-head` không mặc nhiên “chỉ drop message priority thấp”**. Nếu muốn bảo đảm không loại lệnh khẩn, hãy chọn topology/policy phù hợp và test trực tiếp trên phiên bản broker đang chạy.

## 26. Tối ưu prefetch, quota và tránh làm nghẽn consumer thấp

### Những vấn đề thường gặp

- **Prefetch quá cao ở H:** H có thể giữ rất nhiều delivery unacked; L ít nhận việc, trong khi một số message chờ lâu tại H.
- **Prefetch quá thấp ở H:** H nhanh nhưng chờ vòng ACK/network, L có thể nhận nhiều message hơn dự kiến.
- **DB/API downstream bão hòa:** tăng số consumer hoặc priority không biến database thành hệ thống nhanh hơn.
- **Priority message cao liên tục:** low-priority latency và age tăng, đặc biệt với quorum 4.3+ strict priorities.
- **Nhiều mức classic priority:** overhead bộ nhớ/CPU có thể tăng dù business chỉ cần vài nhóm.

### Hướng thiết kế thực dụng

| Workload | Thiết kế để thử | Metric chủ đạo |
| --- | --- | --- |
| Một queue, vài mức khẩn/normal | Classic priority queue 2–4 mức | p95 wait theo priority, ACK rate |
| Quorum chịu lỗi, cần strict priorities | RabbitMQ 4.3+, dùng 0–31 hợp đồng rõ | Quorum health, per-priority backlog |
| Main/backup cùng năng lực, backup giúp khi main bận | Consumer `x-priority` main > backup, prefetch có giới hạn | H/L deliveries, blocked theo dấu hiệu gián tiếp |
| Luôn đúng một active consumer | SAC, xử lý tuần tự; kiểm tra queue type | Hành vi takeover, unacked, reorder |
| SLO urgent bắt buộc, background có thể trễ | **Queue riêng + capacity reserved** | p99 urgent và backlog từng queue |
| Cần xử lý events theo entity sequence | Version/ordering check, partitioning | Out-of-order violations, duplicate suppression |

**Consumer priority không phải thuật toán load balancing đảm bảo công bằng**; nếu muốn “70% job cho đội A, 30% cho đội B”, cần routing/quota/scheduler hoặc phân bổ queue/workload, không chỉ đặt `x-priority=70/30`.

### Chặn lạm dụng mức ưu tiên

Trong hệ thống nhiều tenant, đừng tin một giá trị `priority=255` do caller ngoài gửi lên rồi chuyển thẳng vào RabbitMQ. **Ứng dụng publisher phải xác thực quyền, ánh xạ SLA/loại công việc sang một nhóm ưu tiên được phép, giới hạn tốc độ và ghi audit.** RabbitMQ không tự hiểu quyền kinh doanh của người gửi từ `BasicProperties.priority`. Tương tự, việc một worker tự đặt `x-priority=100` không thay thế ACL, xác thực consumer, TLS hoặc chính sách tổ chức; các tài khoản runtime nên có quyền **read/write/configure** tối thiểu phù hợp vhost và trách nhiệm.

## 27. Giám sát và troubleshooting

Một dashboard chỉ có `messages_ready` tổng không đủ. Khi ưu tiên được bật, cần hiểu **ai đang chờ và ai đang nhận**:

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| High-priority message không được xử lý ngay | Message đã được giao trước, prefetch đầy, consumer chậm | Giảm hoarding, đo internal wait, cân nhắc queue riêng |
| L không nhận message nào | H vẫn active và được ưu tiên | Đây có thể là hành vi đúng; xác minh vai trò L |
| L nhận message dù H còn sống | H blocked bởi QoS/network | Kiểm tra unacked, prefetch, ACK latency |
| Priority=4 nhưng classic queue vẫn gần FIFO | Quên `x-max-priority` khi tạo queue | Kiểm tra queue arguments; migrate an toàn |
| Thử `x-max-priority` lên quorum không tác dụng | Argument chỉ dành cho classic | Kiểm tra RabbitMQ version và quorum semantics |
| Sau upgrade quorum, low-priority wait tăng | 4.3+ strict priority khác mô hình 4.0–4.2 | Đo per-priority age, tách queue nếu cần |
| ACK rate cao nhưng DB lặp giao dịch | Publisher duplicate/consumer redelivery | Idempotency theo eventId |
| Channel đóng do `PRECONDITION_FAILED` | Queue arguments không tương đương, double ACK hoặc topology sai | Đọc broker error, không xóa queue production |
| DLQ tăng nhanh | Poison message, TTL, NACK không requeue | Phân loại retry và điều tra DLX |
| Queue ready giảm nhưng unacked tăng | Consumer prefetch/processing bị kẹt | Giảm prefetch, kiểm tra worker/DB |

### Log ứng dụng mẫu

~~~json
{
  "eventId": "evt-urgent-1001",
  "queue": "lab.priority.classic.q",
  "messagePriority": 4,
  "consumerPriority": 10,
  "consumerTag": "amq.ctag-example",
  "deliveryTag": 8,
  "redelivered": false,
  "processingMs": 120,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

Đây là **log minh họa do ứng dụng tạo**, RabbitMQ không tự gắn consumerPriority vào mỗi message body. `ACK_REQUESTED` cũng không chứng minh broker đã nhận ACK nếu connection vừa đứt. **Không dùng eventId/messageId/deliveryTag làm nhãn metric Prometheus** vì high cardinality; nên tổng hợp theo queue, priority class, consumer group, loại kết quả và môi trường.

### CLI kiểm tra lab

~~~bash
rabbitmqctl list_queues -p priority-lab name messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_consumers -p priority-lab
~~~

Quorum queue 4.3+ có thể có thêm thông tin counts theo priority trong Management UI, tùy phiên bản/tính năng; đối chiếu broker thực tế. **Không suy diễn “active/blocked” của consumer priority chỉ từ cờ `active` trong CLI**: cờ này còn có semantics riêng cho SAC/quorum và không biểu diễn đầy đủ trạng thái scheduling priority từng thời điểm.

## 28. Runbook triển khai và kiểm thử ưu tiên an toàn

### Trước triển khai

1. Xác định **ưu tiên đang nói về message hay consumer**; viết ra một ví dụ mà bên kia không giải quyết được.
2. Kiểm tra queue type và phiên bản RabbitMQ: classic `x-max-priority` khác quorum 4.3+.
3. Chốt **2–4 mức priority nghiệp vụ** nếu dùng classic, không cấp priority tùy ý cho mọi caller.
4. Xác định SLO p95/p99 cho high và low; có chính sách không để background starvation vượt ngưỡng.
5. Chọn prefetch/concurrency theo DB capacity; đo ready/unacked, end-to-end latency.
6. Bật publisher confirms, mandatory/returns khi cần; consumer ACK sau commit và idempotency.
7. Chuẩn bị migration nếu queue đang tồn tại thiếu `x-max-priority`. Không thay args “nóng” rồi xóa queue.

### Khi chạy lab/staging

1. **Lab A**: publish hết message trước khi mở consumer để quan sát riêng message priority.
2. **Lab B**: dùng queue thường, hai consumers khác `x-priority` với prefetch1 để quan sát H blocked → L nhận.
3. **Lab C**: kết hợp hai cơ chế, ghi log cả message priority và consumer priority.
4. Mô phỏng consumer chậm, requeue, channel close và workload high liên tục; kiểm tra starvation/duplicate.
5. Nếu chọn quorum, thử phiên bản triển khai thật và quay lại test khi nâng cấp.

### Khi production có độ trễ bất thường

1. Kiểm tra ready/unacked và tỷ lệ ACK của từng consumer.
2. Tách **delivery order** khỏi **business completion order** khi đọc log.
3. Xem priority class nào bị backlog, consumer nào còn credit và DB/API có bão hòa không.
4. Throttle nguồn phát priority cao nếu nó chiếm toàn bộ capacity nhưng còn quota nghiệp vụ cần bảo vệ cho nhóm thấp.
5. Nếu một queue không thể thỏa nhiều SLO, tách queues và điều phối capacity riêng bằng exchange/binding.

## 29. Checklist review trước production

- [ ] Đã phân biệt **message priority** từ `BasicProperties.priority` với **consumer priority** từ `basic.consume x-priority`.
- [ ] Classic priority queue khai báo `x-max-priority` khi **tạo queue**, không dựa vào policy.
- [ ] Số mức classic ưu tiên nhỏ, có benchmark CPU/RAM.
- [ ] Nếu dùng quorum, đã kiểm tra phiên bản: **4.0–4.2 hai nhóm**, **4.3+ strict 0–31**.
- [ ] Hiểu giá trị mặc định priority của classic và quorum 4.3+ khác nhau.
- [ ] Không cho rằng publisher đặt priority sẽ thay đổi routing key hoặc exchange/binding.
- [ ] Không cho rằng consumer priority là bộ lọc message priority.
- [ ] Thử nghiệm khi message low đã delivered trước message high.
- [ ] Thử nghiệm cùng queue với H active, H blocked và H disconnected.
- [ ] Có prefetch phù hợp, không dồn nhiều message low unacked ở consumer chậm.
- [ ] Nếu cần một consumer active, đánh giá Single Active Consumer thay vì consumer priority thông thường.
- [ ] Nếu cần order theo entity, có version/sequence/idempotency chứ không chỉ dựa priority.
- [ ] Retry/requeue/DLX/TTL được test trên đúng queue type/version.
- [ ] Có publisher confirm/return, manual consumer ACK hoặc Spring AUTO đúng semantics, idempotency sau crash.
- [ ] Có cảnh báo low-priority age/starvation và p95/p99 từng lớp message.
- [ ] Chọn queue riêng/capacity riêng nếu SLO urgent và background xung đột.
- [ ] Có ACL theo vhost, TLS phù hợp, bảo vệ credentials và không log payload nhạy cảm.
- [ ] Không làm thử nghiệm ưu tiên trên queue production đang chứa đơn hàng/thanh toán thật.

## 30. Câu hỏi tự đánh giá

1. Trong RabbitMQ, `message priority` được đặt ở đâu? `consumer priority` được đặt ở đâu?
2. Khi classic queue **không** có `x-max-priority`, publisher gửi `priority=4` thì có được ưu tiên dispatch không?
3. Với `x-max-priority=4`, message priority 10 được xử lý ở mức nào?
4. Vì sao RabbitMQ không khuyến khích classic priority queue có hàng trăm mức?
5. Sự khác nhau giữa quorum queue RabbitMQ 4.2 và 4.3 khi có message priority?
6. Trong quorum 4.3+, message **không đặt priority** có mặc định giống classic queue không?
7. Khi L1 đã được giao cho consumer, sau đó H1 priority cao đến, H1 có thu hồi được L1 không?
8. Khi H `x-priority=10` và L `x-priority=0` cùng đọc queue, trường hợp nào L vẫn nhận delivery?
9. Vì sao `prefetch=1` giúp lab quan sát consumer priority rõ hơn prefetch50?
10. Một consumer H nhận message priority=0. Điều đó có mâu thuẫn với `x-priority=10` không?
11. Hai consumer H/L có được dùng `x-priority` để lọc “H chỉ xử lý urgent” không?
12. Single Active Consumer giải quyết khác gì so với consumer priority thông thường?
13. Với quorum bật SAC, điều gì có thể xảy ra nếu consumer priority cao hơn được đăng ký sau?
14. Vì sao message priority cao liên tục có thể gây starvation, nhất là quorum 4.3+ strict priority?
15. Lúc nào nên **tách urgent/background thành hai queue** thay vì cấu hình một priority queue?
16. Publisher confirm ACK có chứng minh consumer ưu tiên cao đã commit database không?
17. Sau requeue hoặc consumer crash, có nên giả định message sẽ giữ chính xác vị trí priority cũ không?
18. Thiết kế hai bài lab độc lập để chứng minh `BasicProperties.priority` và `x-priority` không phải một cơ chế.

## 31. Tài liệu tham khảo

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): message priority, classic `x-max-priority`, quorum 4.3+ và các ngoại lệ.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): `x-priority`, active/blocked và consumer scheduling.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer và hành vi khi failover.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): message/consumer priorities, quorum delivery và giới hạn.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): thứ tự giao, requeue và nguyên tắc queue lifecycle.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): quota unacked per-consumer và `basicQos`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm, ACK/NACK và delivery tag.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject, TTL, overflow, DLX/DLQ.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicConsume` arguments, `basicQos`, `basicAck`.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): consumer priority và listener containers.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `MessageProperties.priority` và `@RabbitListener`.

### Ghi nhớ

**Message priority quyết định message nào trong queue còn ready được ưu tiên dispatch; consumer priority quyết định consumer active nào được ưu tiên nhận delivery.** Classic queue chỉ áp dụng message priority khi khai báo `x-max-priority`, nên dùng ít mức. Với quorum, phải kiểm tra phiên bản: RabbitMQ **4.0–4.2 có hai nhóm**, từ **4.3 có strict priority 0–31**, không dùng `x-max-priority`. Consumer priority truyền bằng `basic.consume` argument `x-priority`; consumer thấp **vẫn nhận được** khi consumer cao blocked do prefetch/network. Hai cơ chế **không lọc message theo consumer**, không thu hồi delivery đã giao và không bảo đảm business completion order. Hãy kết hợp prefetch hợp lý, ACK sau commit, publisher confirms, idempotency, retry/DLQ, giám sát starvation; nếu các nhóm có SLO độc lập, **queue riêng với capacity riêng** thường dễ kiểm soát hơn một queue ưu tiên chung.
