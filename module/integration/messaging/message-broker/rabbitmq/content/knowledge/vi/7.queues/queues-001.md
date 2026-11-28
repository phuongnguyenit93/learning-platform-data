# Queue lưu giữ thông điệp như thế nào và khi nào thông điệp bị loại bỏ

> **Chương:** Hàng đợi  
> **Chủ đề:** Queue lưu giữ thông điệp như thế nào và khi nào thông điệp bị loại bỏ  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ; thực hành exchange, queue, binding, routing, Java hoặc Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò của queue trong AMQP 0-9-1, từ khi một exchange định tuyến message vào queue đến khi message rời queue.
2. Giải thích ba chỉ số `Ready`, `Unacked`, `Total` và tác động của consumer acknowledgement, kết nối bị đóng, requeue.
3. Phân biệt **durable queue**, **persistent message**, **classic queue**, **quorum queue** và giới hạn của từng cơ chế về độ bền dữ liệu.
4. Nhận biết các trường hợp message bị loại khỏi queue: ACK, auto-ack, TTL hết hạn, reject/nack không requeue, giới hạn dung lượng, delivery limit, purge và delete.
5. Phân biệt **xóa message**, **giao lại message** và **dead-letter message**; biết DLX cần được cấu hình và có thể có rủi ro khi chuyển tiếp.
6. Quan sát hành vi bằng RabbitMQ Management UI, CLI, RabbitMQ Java Client và liên hệ với Spring AMQP.
7. Thiết kế hàng đợi có kiểm soát về backlog, retention, publisher confirm, idempotency, retry, phân quyền và tài nguyên.

## 2. Queue đứng ở đâu trong đường đi của message?

Trong RabbitMQ, publisher công bố message đến **exchange**. Exchange dùng **binding** và loại định tuyến (`direct`, `fanout`, `topic`, `headers`) để quyết định những **queue** nhận message. Mỗi queue giữ một luồng message riêng cho đến khi broker giao cho consumer và áp dụng quy tắc xác nhận hoặc loại bỏ.

```mermaid
flowchart LR
    P["Publisher\nJava / Spring AMQP"] -->|"basic.publish"| E{"Exchange"}
    E -->|"Routing theo binding"| Q[("Queue\nReady / Unacked")]
    Q -->|"basic.deliver / basic.get"| C["Consumer"]
    C -->|"basic.ack"| DONE["Xử lý hoàn tất"]
    C -->|"basic.nack / reject"| D{"requeue?"}
    D -->|"true"| Q
    D -->|"false"| DLX{"Dead-letter exchange\nnếu được cấu hình"}
    DLX --> DLQ[("Dead-letter queue\nnếu định tuyến được")]
```

**Queue không giữ message mãi mãi chỉ vì không có consumer.** Message có thể hết hạn, bị loại do giới hạn tải, queue có thể bị xóa, hoặc broker không còn lưu dữ liệu sau sự cố tùy cấu hình durability/persistence và loại queue.

### 2.1 Exchange không lưu backlog của queue

Nếu producer gửi sự kiện `orders.paid` tới một exchange nhưng không có queue đích và không có cơ chế định tuyến thay thế, broker không lưu nó trong exchange chờ queue được tạo sau. Nếu message được định tuyến tới hai queue khác nhau thì mỗi queue có trạng thái xử lý và chính sách lưu giữ độc lập.

Ví dụ:

- `billing.paid.q` được bind để dịch vụ Billing tạo hóa đơn.
- `shipping.paid.q` được bind để dịch vụ Shipping chuẩn bị giao hàng.

Sau một lần publish, Billing có thể ACK message và đưa queue của mình về rỗng, trong khi Shipping vẫn đang giữ một bản sao. **ACK ở queue này không xác nhận thay cho queue kia.**

### 2.2 Vòng đời khái quát

```mermaid
stateDiagram-v2
    [*] --> Ready: Exchange route vào queue
    Ready --> Unacked: basic.consume / basic.get với manual ack
    Ready --> Gone: TTL, overflow hoặc purge / delete
    Unacked --> Gone: basic.ack
    Unacked --> Gone: basic.reject / basic.nack với requeue=false
    Unacked --> Ready: basic.nack / basic.reject với requeue=true
    Unacked --> Ready: Channel / connection đóng trước ACK
    Gone --> [*]
```

Sơ đồ đã đơn giản hóa các thao tác nội bộ. Khi một message **dead-letter**, nó rời queue nguồn theo quy tắc dead-lettering và được publish tới DLX; nó **chỉ xuất hiện ở queue khác nếu DLX có route hợp lệ** và cơ chế chuyển tiếp thành công. Nếu không có DLX, một số đường loại bỏ sẽ làm message biến mất khỏi queue.

## 3. Ready, Unacked và Total thực chất là gì?

| Trạng thái | Tên trong Management UI | Tên metric/CLI thông dụng | Ý nghĩa |
|---|---|---|---|
| Chờ được giao | `Ready` | `messages_ready` | Message trong queue hiện có thể được giao cho consumer. |
| Đã giao nhưng chưa ACK | `Unacked` | `messages_unacknowledged` | Broker đã delivery nhưng consumer dùng manual ack chưa xác nhận/giải quyết delivery. |
| Tổng tồn đọng | `Total` | `messages` | Tổng message hiện đang ở hai trạng thái trên (trong một snapshot nhất quán). |

Trong bài lab chỉ có **một queue, một publisher, một consumer** và không có TTL/limit đặc biệt:

| Thời điểm | Ready | Unacked | Total | Ghi chú |
|---|---:|---:|---:|---|
| Queue mới, chưa có message | 0 | 0 | 0 | Queue rỗng. |
| Publish đúng một message, chưa có consumer | 1 | 0 | 1 | Message chờ xử lý. |
| Consumer nhận với `autoAck=false` | 0 | 1 | 1 | Message đang được xử lý/chờ ACK. |
| Consumer gửi ACK hợp lệ | 0 | 0 | 0 | Message đã rời queue. |
| Thay vì ACK, consumer bị ngắt kết nối | 1 | 0 | 1 | Broker có thể requeue message chưa ACK để giao lại. |

**Đọc số liệu đúng cách:**

- `Total` là số đang tồn tại, **không phải** tổng số message từng publish từ trước đến nay.
- Khi consumer nhận và ACK rất nhanh, bạn có thể không kịp nhìn thấy `Unacked=1`.
- UI lấy mẫu định kỳ, số liệu giữa các màn hình không nhất thiết cập nhật đồng thời; dùng CLI hoặc API để đối chiếu.
- `Consumers` là số consumer subscription, không phải số message đang xử lý; một lệnh `basic.get` có thể tạo delivery chưa ACK mà không tăng `Consumers`.

### 3.1 Cơ chế `basic.consume` so với `basic.get`

- `basic.consume` đăng ký consumer dài hạn, broker đẩy các delivery khi có message và tín dụng/prefetch cho phép.
- `basic.get` lấy **một** message theo yêu cầu; hữu ích cho lab và tác vụ quản trị nhỏ, không phù hợp làm vòng polling throughput cao.
- Với manual acknowledgement, cả hai có thể khiến message chuyển từ Ready sang Unacked cho tới khi ACK/NACK hoặc channel/connection kết thúc.

### 3.2 Nếu nhiều consumer cùng một queue?

Trong mô hình **competing consumers**, mỗi lần giao một message thường được gửi đến **một** consumer, không phát bản sao cho tất cả consumer của cùng queue. Nếu consumer A chưa ACK rồi chết, message có thể trở lại queue và sau đó được giao cho B. Đây là **redelivery** của cùng message, không phải exchange phát thêm bản sao.

Thứ tự FIFO cũng không có nghĩa nghiệp vụ luôn hoàn tất theo thứ tự: nhiều consumer, prefetch, priority, requeue/redelivery và thời gian xử lý khác nhau có thể làm thứ tự nhận hoặc hoàn tất thay đổi.

## 4. Broker lưu message ở bộ nhớ và đĩa như thế nào?

Cách triển khai lưu trữ phụ thuộc **queue type**, trạng thái bộ nhớ, dung lượng đĩa, phiên bản RabbitMQ và cấu hình node. Ứng dụng nên dựa vào **ngữ nghĩa độ bền và xác nhận** được RabbitMQ công bố, thay vì giả định mỗi message luôn ở RAM hay luôn được fsync ngay khi được publish.

### 4.1 Hai khái niệm dễ nhầm: durable queue và persistent message

| Cấu hình | Ý nghĩa | Điều không tự bảo đảm |
|---|---|---|
| `queueDeclare(..., durable=true, ...)` | Định nghĩa queue được thiết kế để tồn tại qua broker restart theo semantics queue type. | Mọi message bên trong đều bền vững hoặc queue đã được nhân bản giữa node. |
| `deliveryMode=2` (persistent) | Đánh dấu message cần lưu persistent theo semantics AMQP/queue. | Publish chắc chắn đã được lưu/replicate nếu publisher chưa nhận confirm. |
| Publisher confirms | Broker xác nhận đã xử lý/chấp nhận publish theo queue type và điều kiện liên quan. | Consumer đã xử lý nghiệp vụ thành công. |
| Consumer manual ACK | Broker nhận xác nhận của consumer sau xử lý. | Nghiệp vụ đạt exactly-once khi có lỗi mạng giữa DB commit và ACK. |

Ví dụ Java khai báo durable queue và publish persistent message:

```java
channel.queueDeclare("orders.processing.q", true, false, false, null);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .deliveryMode(2) // persistent
        .messageId("evt-001")
        .build();

channel.confirmSelect();
channel.basicPublish("", "orders.processing.q", props, payload);
channel.waitForConfirmsOrDie(5_000);
```

**Một cấu hình bền vững cần được thiết kế từ đầu:** queue phải durable, message có thuộc tính persistent phù hợp và publisher theo dõi confirms. Khi ứng dụng publish xong nhưng connection đứt **trước confirm**, trạng thái publish có thể chưa biết; retry có thể dẫn đến trùng message. Consumer phải có idempotency.

### 4.2 Classic queue và quorum queue

| Tiêu chí | Classic queue | Quorum queue |
|---|---|---|
| Mô hình | Hàng đợi truyền thống của RabbitMQ | Hàng đợi replicated dựa trên đồng thuận Raft |
| Bảo vệ trước lỗi node | Một classic queue trên node đơn lẻ không tự có bản sao HA trên node khác | Có thể chịu lỗi một số node nếu đa số replica/quorum còn hoạt động |
| Cấu hình queue type | Thường dùng mặc định của vhost/broker hoặc `x-queue-type=classic` nếu hợp lệ | `x-queue-type=quorum` khi khai báo |
| Điều kiện và chi phí | Tùy cấu hình lưu trữ, thường đơn giản hơn cho workload thông thường | Có chi phí replication và I/O, cần đủ quorum và tài nguyên |
| Kỳ vọng khi broker restart | Phụ thuộc durability/persistence và trạng thái đĩa/node | Các message được chấp nhận/replicate theo semantics quorum có khả năng phục hồi khi đủ điều kiện quorum |
| Dead-letter / giới hạn delivery | Tùy policy và hỗ trợ của queue type | Có cơ chế delivery limit/poison-message và dead-lettering tương ứng |

Không thể đổi queue cùng tên từ `classic` sang `quorum` bằng cách khai báo lại với arguments khác khi queue đã tồn tại; đó có thể là lỗi `PRECONDITION_FAILED`. Thay đổi queue type cần kế hoạch migration và quản trị topology.

**Cluster không tự đồng nghĩa HA cho mọi queue.** Một cluster có nhiều node nhưng dùng classic queue không nhân bản vẫn có thể làm queue không sẵn sàng nếu node chứa queue gặp sự cố. Quorum queue giúp giải quyết một phần bài toán này, nhưng không thay thế backup, monitoring, publisher confirms và cơ chế xử lý trùng.

## 5. Khi nào message rời queue?

Những đường phổ biến nhất:

| Nguyên nhân | Message ở đâu trước sự kiện? | Kết quả | Có dead-letter tự động không? |
|---|---|---|---|
| Consumer gửi `basic.ack` | Unacked | Delivery được xác nhận và rời queue | **Không**. ACK là hoàn thành bình thường. |
| Consumer dùng `autoAck=true` | Ready trước khi giao | Broker coi message đã được xác nhận khi giao; không chờ nghiệp vụ hoàn tất | **Không**. Dễ mất công việc nếu consumer chết giữa xử lý. |
| `basic.reject(requeue=false)` / `basic.nack(..., requeue=false)` | Unacked | Message bị từ chối, rời hàng đợi nguồn | **Có thể**, nếu queue cấu hình DLX và có route hợp lệ. |
| Reject/NACK với `requeue=true` | Unacked | Message được đưa lại để nhận tiếp, có thể giao lại | **Không** trong lần requeue này. |
| Channel/connection mất trước ACK | Unacked | Broker xử lý delivery chưa ACK để giao lại theo cơ chế queue | **Không** mặc định vì đây là redelivery, không phải reject. |
| Message TTL hết hạn | Đang chờ trong queue | Message bị loại vì hết thời hạn | **Có thể**, nếu cấu hình DLX. |
| Queue length/size limit và overflow | Thường là các message đang Ready hoặc lần publish mới | Broker loại message cũ hoặc từ chối publish tùy policy | **Tùy** overflow mode và cấu hình DLX. |
| Quorum queue đạt delivery limit | Message đã bị giao lại nhiều lần | Message bị loại/dead-letter theo cấu hình queue | **Có thể**, nếu cấu hình DLX phù hợp. |
| `queue.purge` | Các message Ready | Xóa các message chờ trong queue | **Không**; purge không phải dead-letter. |
| `queue.delete`, queue auto-delete hoặc expires | Queue và message của nó | Queue bị xóa cùng message tồn tại | **Không** tự chuyển tất cả message qua DLX. |

**Không đồng nhất “loại khỏi queue” với “mất dữ liệu”:** ACK là xóa có chủ đích khi xử lý thành công; dead-letter là chuyển message sang luồng xử lý khác nếu thành công; còn purge hoặc queue delete có thể làm dữ liệu không còn ở RabbitMQ.

### 5.1 Consumer ACK loại bỏ message khi nào?

Với `autoAck=false`, RabbitMQ giao message kèm **delivery tag** tăng trong phạm vi **channel nhận**. Sau khi xử lý thành công, consumer gọi:

```java
channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
```

ACK phải được gửi **trên đúng channel nhận delivery**. Gửi tag sai hoặc trên channel khác có thể gây lỗi giao thức, đóng channel. Không gọi ACK **trước khi** hoàn tất nghiệp vụ quan trọng như ghi DB hay gọi API có tác dụng phụ.

Cờ `multiple=true` có thể ACK nhiều delivery chưa được ACK đến tag đó; dùng không đúng dễ ACK luôn message chưa xử lý. Trong ví dụ đơn giản nên dùng `multiple=false`.

### 5.2 Auto-ack: message có thể biến mất trước khi nghiệp vụ xong

```java
channel.basicConsume("orders.processing.q", true, deliverCallback,
                     cancelCallback);
```

`autoAck=true` cho broker quyền coi delivery hoàn tất khi giao cho client. Nếu ứng dụng nhận message rồi crash trước khi ghi DB, queue có thể đã xóa message và không giao lại. Cách này có thể phù hợp cho dữ liệu ít quan trọng hoặc workload chấp nhận mất, nhưng không nên mặc định dùng cho thanh toán, đơn hàng hay tác vụ nghiệp vụ quan trọng.

### 5.3 Manual ACK và redelivery

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer A
    participant DB as Database
    participant D as Consumer B
    B->>C: deliver(eventId=evt-42, deliveryTag=7)
    C->>DB: Commit nghiệp vụ
    DB-->>C: Commit thành công
    Note over C,B: Connection đứt trước ACK
    B->>B: Requeue delivery chưa ACK
    B->>D: Redeliver(eventId=evt-42)
    D->>DB: Kiểm tra eventId đã xử lý
    DB-->>D: Đã xử lý, bỏ qua tác dụng phụ
    D-->>B: basic.ack
```

Trong trường hợp này, message bị giao lại mặc dù nghiệp vụ **đã commit**. RabbitMQ hỗ trợ hành vi kiểu **at-least-once** khi ứng dụng dùng ACK/retry phù hợp, nhưng ứng dụng có thể xử lý trùng. Cần lưu `eventId` với unique constraint/transaction khi thực hiện tác dụng phụ, rồi ACK sau commit.

Cờ `redelivered` là tín hiệu broker từng cố giao message, không thay cho deduplication bền vững ở tầng nghiệp vụ.

## 6. Message TTL: thông điệp hết hạn khi chờ

**TTL (Time To Live)** giới hạn khoảng thời gian message được phép ở trong queue. RabbitMQ có thể dead-letter hoặc loại message khi nó hết hạn. Một message đã giao cho consumer và đang **Unacked** không được xử lý như một message Ready mới chỉ vì TTL của nó vừa trôi qua.

Có hai cách phổ biến để đặt message TTL:

1. **TTL theo queue:** `x-message-ttl` (mili giây) hoặc policy `message-ttl`. Tác động tới các message trong queue.
2. **TTL theo message:** AMQP property `expiration` là **chuỗi biểu diễn số mili giây**, ví dụ `"5000"`. Chỉ áp dụng cho message đó.

Khi cả hai có hiệu lực, giới hạn ngắn hơn chi phối thời gian sống.

### 6.1 TTL theo queue

```java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5000); // 5 giây

channel.queueDeclare("lab.ttl.q", true, false, false, args);
```

Hệ quả: nếu queue không có consumer và message ở lại quá thời gian TTL, broker có thể loại/dead-letter message. **Thời điểm con số Ready giảm không nhất thiết chính xác đến mili giây**. Việc phát hiện/xử lý message hết hạn tùy queue type, hoạt động nội bộ và vị trí của message trong queue; message hết hạn có thể còn xuất hiện ngắn trong thống kê trước khi được dọn.

### 6.2 TTL theo message

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .expiration("5000") // AMQP property là string, không phải integer
        .build();

channel.basicPublish("", "lab.ttl.q", props, payload);
```

Message TTL không phải công cụ hẹn giờ chính xác để thực thi nghiệp vụ. Nếu cần xử lý retry sau delay, phải thiết kế luồng retry/delay và giới hạn số lần thử; không giả định đặt `expiration` sẽ làm consumer nhận lại đúng tại giây thứ năm.

### 6.3 Message TTL và queue expiration khác nhau

| Khái niệm | Tham số | Cái gì hết hạn? |
|---|---|---|
| **Message TTL** | `x-message-ttl`/policy `message-ttl`, hoặc property `expiration` | **Từng message** đang chờ trong queue. |
| **Queue expiration** | `x-expires`/policy `expires` | **Bản thân queue** khi không còn được dùng trong khoảng thời gian quy định. |
| **Auto-delete** | `autoDelete=true` khi declare | Queue có thể được xóa sau khi từng có consumer và consumer cuối cùng hủy đăng ký. |
| **Exclusive queue** | `exclusive=true` | Queue gắn với một connection và thường bị xóa khi connection chủ sở hữu đóng/mất. |

Queue expiration/auto-delete/exclusive có thể xóa cả queue và các message bên trong. Đây **không phải** sự kiện “mỗi message tự đi vào DLQ”.

### 6.4 Vì sao không nên đặt TTL quá nhỏ?

- Message chờ vì consumer đang chậm có thể bị hết hạn trước khi xử lý.
- Một queue chứa nhiều loại tác vụ có SLA khác nhau có thể làm các tác vụ quan trọng bị loại sớm.
- Nếu DLX không được cấu hình hoặc không định tuyến được, message hết TTL có thể mất khỏi luồng xử lý.
- Khi đặt TTL để retry, cần biết việc expired/dead-lettering có thể trễ và có phụ thuộc queue type, không dùng như scheduler bảo đảm thời điểm tuyệt đối.

## 7. Queue length limit, kích thước và overflow

RabbitMQ cho phép giới hạn backlog để tránh một consumer chậm khiến queue tăng không kiểm soát. Một số tham số thường gặp:

| Tham số | Ý nghĩa |
|---|---|
| `x-max-length` hoặc policy `max-length` | Giới hạn số message **Ready** trong queue theo semantics phù hợp. |
| `x-max-length-bytes` / policy `max-length-bytes` | Giới hạn tổng kích thước payload của các message theo cách queue đo lường. |
| `x-overflow=drop-head` | Khi vượt giới hạn, ưu tiên loại các message cũ ở đầu queue để cho phép message mới vào. |
| `x-overflow=reject-publish` | Khi đầy, từ chối publish mới thay vì đẩy message cũ ra; publisher cần xử lý kết quả xác nhận. |
| `x-overflow=reject-publish-dlx` | Một biến thể hành vi liên quan dead-letter khi bị từ chối, chỉ sử dụng khi phiên bản/queue type hỗ trợ. |

**Không đếm nhầm:** queue length limit thông dụng giới hạn message **Ready**; những message đã giao consumer nhưng đang Unacked không nằm trong cùng phép đếm Ready. Tổng `messages` có thể lớn hơn `x-max-length` khi có nhiều delivery chưa ACK. Giới hạn kích thước có các quy tắc đo riêng, không nên suy từ mỗi message JSON đã serialize có kích thước bao nhiêu.

### 7.1 Ví dụ queue chỉ giữ tối đa ba message chờ

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-length", 3);
args.put("x-overflow", "drop-head");

channel.queueDeclare("lab.length.q", true, false, false, args);
```

Nếu không có consumer và gửi lần lượt message M1, M2, M3, M4, queue có thể giữ **M2, M3, M4** ở trạng thái Ready; M1 bị loại khỏi queue nguồn do overflow. Nếu cấu hình DLX, M1 có thể được dead-letter; nếu không, nó không còn sẵn để xử lý ở queue nguồn.

Đây là ví dụ về semantics `drop-head`, không đồng nghĩa RabbitMQ luôn bảo đảm chính xác thứ tự FIFO trong mọi tình huống có priority, requeue hoặc nhiều consumer.

### 7.2 Khi nào chọn `reject-publish`?

Với thông điệp nghiệp vụ không thể bỏ message cũ để giữ mới, nên cân nhắc **từ chối publisher** thay cho `drop-head`. Khi vượt ngưỡng, producer phải nhận biết việc từ chối thông qua **publisher confirms** và logic tương ứng; có thể tạm ngừng gửi, retry có backoff, ghi ra outbox hoặc điều chỉnh throughput.

**Không mặc định:** một lệnh `basic.publish` trên client trả về không có exception nghĩa message đã vào queue. Với `reject-publish`, cần theo dõi confirms; nếu publish route đến nhiều queue và ít nhất một đích từ chối, phải hiểu semantics xác nhận ở tình huống nhiều queue.

**Gợi ý vận hành:** ưu tiên **RabbitMQ policy** cho giới hạn/TTL/DLX khi cần cập nhật mà không khai báo lại queue. Các arguments x-queue-type, exclusive, auto-delete và một số thuộc tính cấu trúc không thể thay thế chỉ bằng policy.

## 8. Dead-letter: message bị loại khỏi queue nguồn đi đâu?

**Dead-letter exchange (DLX)** là một exchange bình thường mà queue nguồn có thể sử dụng làm đích khi message được dead-letter. Broker republish message từ queue nguồn đến DLX, sau đó DLX định tuyến sang một hoặc nhiều queue khác theo binding.

```mermaid
flowchart LR
    X["orders.events"] --> Q[("orders.processing.q")]
    Q --> C["Order consumer"]
    C -->|"ACK thành công"| OK["Hoàn tất"]
    C -->|"Reject / NACK requeue=false"| D{"orders.dlx"}
    Q -.->|"TTL hết hạn / overflow / delivery limit"| D
    D -->|"routingKey=failed.order"| DLQ[("orders.failed.dlq")]
    DLQ --> OPS["Điều tra / sửa lỗi / replay có kiểm soát"]
```

### 8.1 Những nguyên nhân dead-letter thường gặp

- Consumer gửi `basic.reject` hoặc `basic.nack` với `requeue=false`.
- Message vượt thời gian TTL khi nằm trong queue.
- Queue vượt giới hạn độ dài và mode overflow cho phép dead-letter các message bị loại.
- Quorum queue xác định một message đã vượt **delivery limit**, theo cấu hình và hành vi phiên bản.

Dead-letter **không đồng nghĩa xóa queue**. `queue.purge` và `queue.delete` không có nghĩa sẽ tự republish toàn bộ dữ liệu sang DLQ.

### 8.2 Cấu hình queue nguồn và DLQ trong Java

Ví dụ topology dùng **direct DLX** với routing key cố định:

```java
channel.exchangeDeclare(
        "lab.orders.dlx", BuiltinExchangeType.DIRECT, true);

channel.queueDeclare(
        "lab.orders.dead.q", true, false, false, null);

channel.queueBind(
        "lab.orders.dead.q", "lab.orders.dlx", "failed.order");

Map<String, Object> sourceArgs = new HashMap<>();
sourceArgs.put("x-dead-letter-exchange", "lab.orders.dlx");
sourceArgs.put("x-dead-letter-routing-key", "failed.order");

channel.queueDeclare(
        "lab.orders.source.q", true, false, false, sourceArgs);
```

Khi một consumer reject message tại `lab.orders.source.q` với `requeue=false`, RabbitMQ có thể dead-letter sang `lab.orders.dlx` và route đến `lab.orders.dead.q`.

**Hai điều kiện cần nhớ:** queue nguồn **phải được cấu hình** DLX, và **DLX phải có đích định tuyến** để message xuất hiện trong DLQ. Nếu một trong hai thiếu, đừng khẳng định message lỗi được lưu an toàn. Những biến thể dead-letter theo cấu hình có thể có mức bảo đảm chuyển tiếp khác nhau; nếu cần bảo vệ cao với quorum queue, tìm hiểu chế độ **at-least-once dead-lettering** và các điều kiện hỗ trợ thay vì mặc định DLX là một giao dịch atomic giữa hai queue.

### 8.3 Headers cho biết lý do dead-letter

RabbitMQ có thể bổ sung header như `x-death` với thông tin về lần dead-letter (queue nguồn, reason, số lần xảy ra, exchange và dữ liệu liên quan). Những reason thường gặp là `rejected`, `expired`, `maxlen` và `delivery_limit` (tùy queue type/phiên bản).

Khi xây dựng retry flow, đọc metadata dead-letter giúp quan sát lý do, nhưng cần kiểm tra **phiên bản broker, header schema và semantics đếm thực tế**. Không lấy số lần nhận message từ một chỗ không phù hợp rồi kết luận toàn bộ số lần retry nghiệp vụ.

### 8.4 DLX không tự tạo retry có backoff

Một queue dead-letter không tự động đợi 5 giây rồi trả message về queue xử lý. Muốn retry trì hoãn, có thể thiết kế:

1. Consumer phân loại lỗi tạm thời, đưa message vào retry queue có TTL thích hợp.
2. Retry queue hết hạn → dead-letter trở lại exchange/queue xử lý.
3. Ứng dụng đếm số lần thử, gắn ID ổn định, giới hạn retry và đưa lỗi vĩnh viễn về DLQ điều tra.

Lưu ý nguy cơ **vòng lặp dead-letter** nếu routing giữa retry queue và source queue không có cơ chế dừng. Nguy cơ mất/thứ tự xử lý thay đổi cũng phải được cân nhắc.

## 9. Quorum queue và giới hạn số lần giao lại

Với workload quan trọng cần replication/HA, quorum queue hỗ trợ cơ chế giới hạn số lần một message bị giao lại trước khi được coi là poison message:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

// Có thể quản lý delivery-limit qua policy trong môi trường phù hợp.
channel.queueDeclare(
        "orders.quorum.q", true, false, false, args);
```

Một message liên tục bị consumer NACK/requeue hoặc consumer chết trước ACK có thể tăng số lần redelivery. Khi vượt **delivery limit** của quorum queue, RabbitMQ có thể loại/dead-letter message thay vì để một message lỗi làm tắc nghẽn vô hạn. Giá trị mặc định và cách cấu hình thay đổi theo phiên bản, vì vậy phải kiểm tra cấu hình **broker đang dùng**, không dùng một con số mặc định chung cho mọi hệ thống.

Hãy tách hai chính sách:

- **Lỗi nghiệp vụ tạm thời:** retry có backoff và số lần thử được ứng dụng quản lý.
- **Delivery limit ở broker:** một hàng rào để giảm vòng lặp giao lại không kiểm soát, không thay thế phân loại lỗi và chiến lược retry nghiệp vụ.

Trong một số cấu hình quorum queue, khi delivery limit bị vượt và nhiều message chưa ACK cùng chịu ảnh hưởng, có thể có nhiều message bị loại/dead-letter. Điều chỉnh prefetch và số lượng delivery đang xử lý sao cho phù hợp.

## 10. Queue có thể bị xóa khi không còn được dùng

Các tham số vòng đời queue khác với thời hạn của từng message.

### 10.1 Auto-delete

Queue khai báo `autoDelete=true` được thiết kế để tự xóa khi consumer cuối cùng hủy đăng ký **sau khi queue đã từng có consumer**. Nó phù hợp cho subscription tạm thời, nhưng không phù hợp nếu cần giữ backlog trong thời gian không có consumer.

### 10.2 Exclusive

Queue `exclusive=true` chỉ dành cho connection khai báo nó; thường bị xóa khi connection đó kết thúc. Hữu ích cho reply queues/subscription tạm thời, nhưng không dùng như nơi lưu công việc quan trọng dài hạn.

### 10.3 Queue expiration

`x-expires` hoặc policy `expires` đặt thời hạn **queue không được sử dụng**. Trong RabbitMQ, việc “được sử dụng” liên quan đến hoạt động như consumer đang subscribe, khai báo lại và thao tác `basic.get`; queue không được dùng đủ lâu có thể bị xóa cùng dữ liệu đang chứa. Việc xóa có thể xảy ra sau ngưỡng thời gian do hoạt động kiểm tra định kỳ.

**Cảnh báo:** queue expires khác hoàn toàn `x-message-ttl`; muốn giới hạn độ tuổi từng message, cấu hình **message TTL**, không cấu hình queue expiration.

### 10.4 Purge và delete là thao tác quản trị

- `queue.purge`: xóa **message Ready** khỏi queue, không trực tiếp thu hồi các delivery đang Unacked ở consumer.
- `queue.delete`: xóa **toàn bộ queue** cùng các message thuộc queue theo trạng thái và ngữ nghĩa server; có thể chấm dứt consumer.
- Không dùng purge/delete để thử nghiệm trên queue production hoặc queue đang có message thật.
- Xóa queue hay purge không phải một yêu cầu RabbitMQ “gửi mọi message sang dead-letter queue”.

Nếu muốn làm sạch một queue lab, hãy xác nhận **tên queue, vhost và quyền sở hữu dữ liệu**; lưu lại bằng chứng trước khi thực hiện.

## 11. Lab 1 — Gửi một message, giữ Unacked rồi ACK

Lab dưới đây giúp nhìn thấy vòng đời thực tế. Sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với Java 17+, RabbitMQ đã chạy và Management Plugin đã bật.

Giả định: broker ở `127.0.0.1:5672`, Management UI ở `http://127.0.0.1:15672`, vhost `/`. Với Docker hoặc máy chủ từ xa, cấu hình host/user/password theo môi trường của bạn. Tránh dùng `guest` ngoài loopback do giới hạn bảo mật mặc định.

### 11.1 Mô hình bài lab

```text
Java send → default exchange ("") → lab.queue.lifecycle.q
                                          │
                      GET với autoAck=false
                                          │
                              Java receive đang chờ Enter
                                          │
                                  basicAck(tag, false)
```

Queue `lab.queue.lifecycle.q` là **queue riêng cho bài lab**. Không dùng chung queue của hệ thống thật.

### 11.2 Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-queue-lifecycle</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dùng phiên bản dependency/phần mềm phù hợp với dự án thực tế; ví dụ chỉ minh họa các phương thức RabbitMQ Java Client 5.x.

### 11.3 Mã `src/main/java/demo/QueueLifecycleLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class QueueLifecycleLab {
    private static final String QUEUE = "lab.queue.lifecycle.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!"send".equals(args[0])
                && !"receive".equals(args[0]))) {
            System.err.println("Usage: QueueLifecycleLab send|receive");
            System.exit(2);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Durable queue, không exclusive, không auto-delete.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("send".equals(args[0])) {
                String text = "First message " + UUID.randomUUID();

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .messageId(UUID.randomUUID().toString())
                                .build();

                channel.confirmSelect();
                channel.basicPublish(
                        "", QUEUE, properties,
                        text.getBytes(StandardCharsets.UTF_8));
                channel.waitForConfirmsOrDie(5000);
                System.out.println("Published: " + text);

            } else {
                GetResponse response = channel.basicGet(QUEUE, false);
                if (response == null) {
                    System.out.println("Queue empty.");
                    return;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                String text = new String(
                        response.getBody(), StandardCharsets.UTF_8);

                System.out.println("Received: " + text);
                System.out.println("Redelivered: "
                        + response.getEnvelope().isRedeliver());
                System.out.println("Message now UNACKED.");
                System.out.println(
                        "Observe queue in Management UI; press Enter to ACK...");
                System.in.read();

                channel.basicAck(tag, false);
                System.out.println("ACK sent.");
            }
        }
    }
}
```

**Vì sao dùng `basicGet`?** Chương trình cố ý nhận đúng một message và giữ connection/channel mở khi chờ Enter để bạn quan sát `Unacked=1`. Production nên dùng `basicConsume`, Spring `@RabbitListener` và manual acknowledgement/framework policy tương ứng khi cần xử lý liên tục.

### 11.4 Chạy từng bước

1. Đảm bảo queue lab trống và không có consumer khác; không purge nếu không chắc dữ liệu.
2. Từ thư mục chứa `pom.xml`, chạy mode gửi:

   ```bash
   mvn -q compile exec:java -Dexec.mainClass=demo.QueueLifecycleLab -Dexec.args=send
   ```

3. Mở Management UI → **Queues and Streams** → `lab.queue.lifecycle.q`; quan sát `Ready=1, Unacked=0, Total=1`.
4. Chạy mode nhận ở terminal khác:

   ```bash
   mvn -q compile exec:java -Dexec.mainClass=demo.QueueLifecycleLab -Dexec.args=receive
   ```

5. **Chưa nhấn Enter.** Refresh queue: `Ready=0, Unacked=1, Total=1`.
6. Quay lại terminal và nhấn Enter. Sau một nhịp cập nhật, queue về `Ready=0, Unacked=0, Total=0`.

Windows PowerShell nên quote các thuộc tính Maven như:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueLifecycleLab" "-Dexec.args=send"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueLifecycleLab" "-Dexec.args=receive"
```

**Thử redelivery (tùy chọn):** gửi message mới, chạy `receive` rồi **đóng process trước khi Enter**. Khi connection kết thúc và broker xử lý delivery chưa ACK, message có thể trở lại `Ready`. Chạy `receive` thêm lần nữa, quan sát `Redelivered: true` trong tình huống thường gặp. Hoàn tất ACK để trả queue về rỗng.

## 12. Lab 2 — TTL và dead-letter một message

Dùng **queue lab riêng**, không chỉnh policy hay arguments của queue đang phục vụ ứng dụng thật. Ví dụ sau tạo một queue nguồn có TTL 5 giây và một DLQ:

```java
// Đoạn mã bên trong một Channel đang mở.
channel.exchangeDeclare(
        "lab.queue.dlx", BuiltinExchangeType.DIRECT, true);

channel.queueDeclare(
        "lab.queue.dead.q", true, false, false, null);

channel.queueBind(
        "lab.queue.dead.q", "lab.queue.dlx", "expired.msg");

Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5000);
args.put("x-dead-letter-exchange", "lab.queue.dlx");
args.put("x-dead-letter-routing-key", "expired.msg");

channel.queueDeclare(
        "lab.queue.ttl.source.q", true, false, false, args);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("text/plain")
        .deliveryMode(2)
        .build();

channel.confirmSelect();
channel.basicPublish(
        "", "lab.queue.ttl.source.q", props,
        "This message should expire".getBytes(StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5000);
```

Đoạn mã cần import `java.util.Map`, `java.util.HashMap`, `java.nio.charset.StandardCharsets`, `com.rabbitmq.client.AMQP` và `com.rabbitmq.client.BuiltinExchangeType`; nó minh họa thao tác trên channel, có thể đặt vào phương thức lab riêng trong dự án Java ở trên.

**Trình tự quan sát:**

1. Xác nhận cả `lab.queue.ttl.source.q` và `lab.queue.dead.q` trống, **chưa có consumer đọc source**.
2. Gửi một message. Source queue có thể hiện `Ready=1`.
3. Sau khi TTL và hoạt động xử lý expiry đã có hiệu lực, source queue giảm về 0.
4. DLQ tăng lên một message nếu DLX được định tuyến thành công.
5. Dùng UI Get messages trên DLQ để quan sát payload và headers như `x-death` nếu có.

**Đừng coi “sau đúng 5.000 ms” là SLA xử lý:** RabbitMQ có thể xử lý expiry không đồng bộ, các message hết hạn ở phía sau message khác có thể không được dọn ngay theo cách bạn tưởng tượng. Kiểm chứng bằng state thực tế của source/DLQ.

**Nếu trước đó queue nguồn đã tồn tại với arguments khác**, `queueDeclare` có thể thất bại và đóng channel. Dùng queue lab mới hoặc quản lý topology có chủ đích; không sửa khai báo queue production chỉ để chạy thử nghiệm.

## 13. Quan sát qua CLI và Management HTTP API

### 13.1 RabbitMQ CLI

Trên node RabbitMQ:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Nếu chạy Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Khi đang chờ Enter trong Lab 1:

```text
name                  messages_ready messages_unacknowledged messages consumers durable
lab.queue.lifecycle.q 0              1                       1        0         true
```

`consumers=0` vẫn hợp lý vì `basicGet` không đăng ký một consumer dài hạn. Nếu dùng `basicConsume` thì queue có thể hiển thị consumer subscription đang hoạt động.

### 13.2 HTTP API

Vhost `/` trong URL phải được encode thành `%2F`. Dùng tài khoản đã được cấp quyền truy cập Management HTTP API:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.lifecycle.q"
```

Đọc các trường `messages`, `messages_ready`, `messages_unacknowledged`, `consumers` và `arguments`. Đây là snapshot; đồng bộ số liệu phụ thuộc nhịp thu thập thống kê. Nếu user không có quyền hoặc password sai, response `401`/`403` không nói queue bị xóa.

Các khu vực Management UI hữu ích:

| Trang | Cần quan sát |
|---|---|
| **Queues and Streams** → queue cụ thể | Ready, Unacked, Total, consumer count, queue type, arguments/policy, trạng thái và rates. |
| **Exchanges** | Đường đi tới DLX, exchange source và bindings. |
| **Connections / Channels** | Kết nối/consumer đang hoạt động, xác định channel khi có nhiều Unacked. |
| **Overview / Nodes** | Memory/disk alarms, trạng thái node và thông tin cluster. |

### 13.3 Khi các con số không khớp kỳ vọng

| Triệu chứng | Khả năng | Bước kiểm tra |
|---|---|---|
| Ready về 0 rất nhanh sau publish | Có consumer nhận/ACK, hoặc TTL/limit làm message biến mất. | Xem Unacked, DLQ, consumers, TTL/overflow policies. |
| Total vẫn 1 dù consumer đã in “Received” | Consumer chưa ACK, ACK lỗi hoặc UI cập nhật chậm. | Xem `messages_unacknowledged` và channel/connection. |
| Message bị giao lại sau restart consumer | Delivery cũ chưa ACK khi connection/channel mất. | Xem cờ redelivered, logs và triển khai idempotency. |
| Message hết TTL không thấy trong DLQ | Không có DLX, binding sai, chính sách dead-letter chưa được áp hoặc chuyển tiếp thất bại. | Kiểm tra x-dead-letter-* / policy, exchange, routing key, logs. |
| Queue trống dù vừa publish | Publisher publish tới exchange/routing key khác, không có binding hoặc queue đã bị xóa. | Kiểm tra vhost/exchange/binding, publisher confirms và returns. |
| Queue không hết hạn như tưởng | Nhầm `x-expires` với `x-message-ttl`, hoặc queue vẫn được sử dụng. | Xem arguments/policy và thời điểm hoạt động của queue. |
| Xóa queue mà message không vào DLQ | Xóa queue không phải dead-letter từng message. | Dùng reject/TTL/giới hạn nếu muốn luồng dead-letter có chủ đích. |
| Broker báo disk/memory alarm | Backlog vượt khả năng lưu trữ, nhiều queue/replica, consumers chậm. | Xem alarms, rates, disk free, queue depth và chính sách giới hạn tải. |

## 14. Kết nối với Spring AMQP

Trong Spring Boot, `RabbitTemplate` là publisher và `@RabbitListener` thường được container quản lý để nhận message. Những trạng thái Ready/Unacked/ACK vẫn thuộc RabbitMQ; Spring chỉ giúp điều phối kết nối, mapping payload và lifecycle.

### 14.1 Khai báo queue và DLX

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueTopologyConfig {

    @Bean
    public DirectExchange deadLetterExchange() {
        return new DirectExchange("lab.spring.dlx", true, false);
    }

    @Bean
    public Queue deadLetterQueue() {
        return QueueBuilder.durable("lab.spring.dead.q").build();
    }

    @Bean
    public Binding deadLetterBinding() {
        return BindingBuilder.bind(deadLetterQueue())
                .to(deadLetterExchange())
                .with("failed");
    }

    @Bean
    public Queue processingQueue() {
        return QueueBuilder.durable("lab.spring.processing.q")
                .withArgument("x-message-ttl", 60000)
                .deadLetterExchange("lab.spring.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }
}
```

Ví dụ dùng RabbitMQ policy thay thế arguments cứng trong hệ thống thực khi cần điều chỉnh TTL/DLX; nên xác định rõ thành phần nào chịu trách nhiệm khai báo topology để tránh xung đột thuộc tính queue.

### 14.2 Listener và ACK

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class OrderQueueConsumer {

    @RabbitListener(queues = "lab.spring.processing.q")
    public void handle(String payload) {
        // Parse và validate message; xử lý idempotent.
        // Commit nghiệp vụ thành công rồi mới để listener hoàn tất.
        System.out.println("Handled: " + payload);
    }
}
```

Với acknowledge mode `AUTO` phổ biến của listener container, Spring ACK sau khi listener hoàn tất thành công. Nếu listener ném exception, việc requeue/reject phụ thuộc retry advice, error handler và cấu hình container. Với `MANUAL`, ứng dụng gửi ACK/NACK đúng channel và delivery tag.

**Không mặc định mọi exception sẽ đi DLQ:** nếu container mặc định requeue message lỗi liên tục, poison message có thể tạo vòng lặp. Cấu hình error handling, retry backoff, DLX và giới hạn tải theo bài toán thật.

### 14.3 Khi cần giảm Unacked hoặc tăng throughput

- Giới hạn `prefetch` theo khả năng xử lý, tránh quá nhiều message in-flight.
- Chọn concurrency của listener container dựa trên tốc độ xử lý và thứ tự cần thiết.
- Đo `messages_ready`/`messages_unacknowledged`, publish/ack rates và thời gian xử lý.
- Tránh tối ưu bằng cách bật autoAck cho message nghiệp vụ quan trọng chỉ để làm giảm Unacked.
- Nếu cần HA, cân nhắc quorum queue với đủ replica và capacity; vẫn phải có consumer idempotent.

## 15. Quyết định retention và độ tin cậy trong hệ thống thật

**Ví dụ:** dịch vụ Order phát message vào queue Payment. Consumer Payment gọi dịch vụ thanh toán bên ngoài. Có lúc downstream chậm hoặc ngừng hoạt động trong một giờ.

Nếu không có chính sách, backlog Ready có thể tăng, broker thiếu disk, publisher bị chặn bởi alarm, rồi nhiều dịch vụ cùng chịu ảnh hưởng. Giải pháp cần quyết định theo yêu cầu nghiệp vụ:

| Câu hỏi | Quyết định ví dụ | Trade-off |
|---|---|---|
| Message tối đa được chờ bao lâu? | TTL theo SLA, hoặc không đặt TTL cho tác vụ không được phép mất | TTL bảo vệ backlog nhưng có thể loại message chưa xử lý. |
| Queue đầy thì ưu tiên cũ hay mới? | Với giao dịch quan trọng, tránh mặc định `drop-head`; xem `reject-publish` | Cần flow control ở publisher/outbox. |
| Cần chịu mất một node không? | Quorum queue với replication phù hợp | Tốn I/O, dung lượng và cần quorum. |
| Consumer lỗi tạm thời thì sao? | Retry có backoff và số lần thử tối đa | Tăng độ trễ, cần quản lý retry/DLX. |
| Message lỗi vĩnh viễn thì sao? | DLQ/quarantine cùng cảnh báo và quy trình replay | Cần bảo mật/retention và xử lý vận hành. |
| Publisher mất connection trước confirm? | Retry có kiểm soát, giữ nguyên eventId, consumer idempotent | Có thể duplicate delivery. |
| Khi nào consumer ACK? | Sau khi commit nghiệp vụ | Có thể redeliver nếu ACK thất lạc. |
| Quan sát điều gì? | Ready, Unacked, age, redeliveries, DLQ depth, alarms | Cần dashboard và threshold phù hợp. |

**Giới hạn tải** không chỉ là `x-max-length`. Quản lý cả tốc độ publisher, concurrency consumer, prefetch, độ trễ xử lý, disk/memory alarm, quota của vhost/người dùng và khả năng phục hồi sau sự cố.

### 15.1 Đừng sử dụng queue như kho lưu trữ dữ liệu lâu dài vô hạn

Queue phục vụ giao công việc và buffer giữa các thành phần. Muốn lưu toàn bộ lịch sử sự kiện hoặc đọc lại từ offset, cân nhắc các giải pháp log/stream hoặc lưu dữ liệu trong hệ thống chuyên dụng theo nhu cầu. Xóa do TTL/overflow, ACK và queue lifecycle là đặc điểm cốt lõi của queue, không phù hợp nếu yêu cầu retention vĩnh viễn mà không có hệ thống lưu trữ khác.

### 15.2 Bảo mật và vận hành

- Cấp quyền `configure`/`write`/`read` theo vhost và theo vai trò, không sử dụng tài khoản admin chung cho mọi service.
- Dùng TLS cho AMQP khi kết nối từ xa; bảo vệ Management UI và HTTP API.
- Không đưa dữ liệu nhạy cảm không cần thiết vào message body hay headers vì DLQ, log và màn hình quản trị có thể hiển thị payload.
- Thiết lập retention và quyền truy cập riêng cho DLQ; tránh để dữ liệu lỗi tích lũy không có người xử lý.
- Theo dõi node/cluster, quorum status, resource alarms và backup/restore theo RPO/RTO của hệ thống.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách đúng |
|---|---|---|
| “Durable queue là đủ, mọi message đều không mất” | Queue tồn tại không chứng minh persistent message và confirm thành công. | Thiết kế durability + persistence + confirms + giám sát theo queue type. |
| “Message nằm hoàn toàn trong RAM” | Đơn giản hóa sai cơ chế storage, khó dự đoán disk pressure. | Hiểu semantics queue type và theo dõi RAM/disk, paging, backlog. |
| “Total luôn tăng sau mỗi publish” | ACK, TTL và nhiều consumer có thể làm tổng giảm ngay. | Phân biệt backlog và publish rate. |
| “Unacked nghĩa broker đã mất message” | Broker còn theo dõi delivery chưa ACK. | Quan sát channel, chờ ACK hoặc redelivery sau lỗi. |
| “ACK trước rồi xử lý sau cho nhanh” | Có thể mất công việc khi ứng dụng lỗi. | ACK sau nghiệp vụ thành công và có idempotency. |
| “Requeue=true vô hạn cho mọi lỗi” | Poison message nóng CPU, không có thời gian chờ. | Phân loại lỗi, retry có backoff/giới hạn, DLQ. |
| “NACK false chắc chắn nằm trong DLQ” | Thiếu DLX/binding hoặc chuyển tiếp thất bại có thể làm message mất. | Kiểm tra routing/độ tin cậy dead-letter và monitor DLQ. |
| “TTL là scheduler chính xác” | Expiry có thể xử lý trễ hoặc theo thứ tự queue. | Dùng cơ chế delay/retry phù hợp, không cam kết chính xác mili giây. |
| “Xóa queue sẽ chuyển hết dữ liệu sang DLQ” | Purge/delete không phải các trigger dead-letter thông thường. | Xử lý dữ liệu theo quy trình trước khi xóa queue. |
| “Có cluster thì tất cả queue đã replicated” | Queue type và replication thực tế mới quyết định HA. | Chọn quorum queue và kiểm tra leader/replicas/quorum. |
| “Max-length=100 nghĩa Total không vượt 100” | Unacked có thể nằm ngoài phép đếm Ready limit. | Phân biệt ready backlog, in-flight và từng loại limit. |
| “Publisher được confirm nghĩa consumer đã xử lý” | Confirm thuộc phía publish, không phải consumer ACK. | Theo dõi cả publisher confirms, returns và consumer processing. |

## 17. Bài tập tự kiểm tra

1. Exchange route một message vào queue nhưng chưa có consumer. Message thường đang ở trạng thái gì?
2. Message đã giao cho consumer với `autoAck=false`, chưa ACK. `Ready`, `Unacked` và `Total` thay đổi thế nào?
3. Nếu consumer commit DB nhưng connection mất trước ACK, RabbitMQ có thể làm gì? Ứng dụng cần giải pháp nào?
4. `durable=true` của queue và `deliveryMode=2` của message khác nhau ở điểm nào?
5. RabbitMQ cluster có ba node, dùng một classic queue không replication. Có thể mặc định chịu lỗi một node không?
6. Vì sao `x-message-ttl` không giống `x-expires`?
7. Consumer reject một message với `requeue=false` khi queue chưa có DLX: message sẽ tự đến DLQ không?
8. Với `x-max-length=3`, `drop-head`, không có consumer, gửi M1..M4 sẽ thường giữ message nào?
9. Nếu chọn `reject-publish` cho queue đầy, publisher cần theo dõi cơ chế nào?
10. Purge có loại các delivery đang Unacked hay không? Xóa queue có giống purge không?
11. Message persistent đã publish nhưng publisher chưa nhận confirm khi mất connection: có được kết luận message chưa tới broker không?
12. Quorum queue có delivery limit giải quyết tình huống gì? Có thay được retry nghiệp vụ không?
13. Vì sao TTL hết hạn không bảo đảm message xuất hiện ngay trong DLQ tại đúng thời điểm đã đặt?
14. Khi listener Spring AMQP ném exception, message chắc chắn bị loại khỏi queue không?
15. Để quyết định retention cho đơn hàng quan trọng, những chỉ số/tình huống nào cần theo dõi?

**Gợi ý đáp án:** (1) Ready. (2) Ready giảm một, Unacked tăng một, Total thường giữ nguyên. (3) Requeue/redeliver; idempotency theo eventId. (4) Một cái về định nghĩa queue, một cái về độ bền message. (5) Không; phải xét queue type/replication. (6) Một cái là TTL message, một cái là thời gian queue không được sử dụng. (7) Không. (8) M2, M3, M4 trong ví dụ đơn giản. (9) Publisher confirms và trạng thái từ chối. (10) Purge chủ yếu xóa Ready; delete xóa cả queue. (11) Không, kết quả chưa biết. (12) Chặn poison/redelivery vô hạn, không thay retry có backoff. (13) Xử lý expiry không nhất thiết đồng bộ/chính xác từng mili giây. (14) Tùy acknowledge mode/error handler/requeue policy. (15) Backlog, age, Ready/Unacked, rate, TTL/limits/DLX, alarms, SLA và HA.

## 18. Tài liệu tham khảo

Các tài liệu chính thức để đào sâu cơ chế lưu giữ và loại message:

- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, durable, auto-delete, exclusive và thuộc tính queue.
- [RabbitMQ Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — TTL theo message/queue và thời hạn queue.
- [RabbitMQ Queue Length Limits](https://www.rabbitmq.com/docs/maxlength) — giới hạn queue và overflow.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — nguyên nhân, cấu hình và cách đọc dead-letter metadata.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — ACK/NACK, publisher confirms và redelivery.
- [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit và dead-lettering.
- [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability) — các tình huống lỗi và bảo đảm giao nhận.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready/Unacked, rates, memory/disk alarms.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — APIs publish, consume, queue declaration.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — queue builder, RabbitTemplate, listener containers và acknowledgement.

> **Ghi nhớ:** queue lưu message theo **queue type**, **durability/persistence** và các **chính sách vòng đời**. Một message rời queue khi được ACK, hết hạn, bị reject không requeue, vượt giới hạn, bị purge hoặc queue bị xóa; trong một số trường hợp, nó được dead-letter sang một luồng khác nếu đã cấu hình và định tuyến thành công. Thiết kế RabbitMQ đáng tin cậy phải kết hợp publisher confirms, consumer acknowledgements, idempotency, retry/DLQ, kiểm soát backlog và giám sát tài nguyên.

