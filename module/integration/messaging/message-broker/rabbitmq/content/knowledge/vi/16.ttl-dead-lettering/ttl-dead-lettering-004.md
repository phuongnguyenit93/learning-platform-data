# Dead Letter Exchange và các nguyên nhân dead lettering

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **dead lettering** trong RabbitMQ, phân biệt **Dead Letter Exchange (DLX)** với **Dead Letter Queue (DLQ)** và mô tả vòng đời message từ source queue tới đích lỗi.
- Nhận diện bốn nhóm nguyên nhân điển hình: **consumer reject/NACK với `requeue=false`**, **message TTL hết hạn**, **queue vượt giới hạn độ dài theo cách loại message**, và **quorum queue vượt delivery limit**.
- Chỉ rõ tình huống **không tự gây dead lettering**: `basicAck`, `basicNack(...,true)`, mất kết nối khiến message được requeue, publisher confirm NACK và exchange không có binding.
- Thiết kế DLX, routing key, bindings, queue đích, policy, permissions và retention an toàn, tránh tình trạng message **đã rời queue nguồn nhưng mất trên đường tới DLQ**.
- Đọc và diễn giải metadata **`x-death`**, nguyên nhân `rejected`, `expired`, `maxlen`, `delivery_limit` cùng các header first/last death khi được hỗ trợ.
- Thực hành Java Client và Spring AMQP, so sánh **at-most-once dead lettering mặc định** với cơ chế **at-least-once dead lettering cho quorum queue** khi được cấu hình và hỗ trợ.
- Tổ chức retry/delay/parking, giới hạn số lần thử, idempotency, bảo mật và giám sát để message lỗi có thể được xử lý hoặc điều tra có kiểm soát.

## 1. Dead lettering giải quyết vấn đề gì?

Order Service phát sự kiện `commerce.order.created.v1`, Billing Service đọc từ queue `billing.jobs`. Trong một hệ thống thực tế, không phải message nào cũng được xử lý thành công ngay:

1. Payload JSON không hợp lệ hoặc `schemaVersion` không được hỗ trợ.
2. Billing DB tạm không khả dụng.
3. Message đã nằm trong queue quá thời gian còn hữu ích.
4. Queue tích backlog quá giới hạn tài nguyên.
5. Một message ở **quorum queue** liên tục bị giao lại, vượt chính sách `delivery-limit`.

Nếu chỉ **ACK tất cả** để làm queue trống, ta có thể mất dữ liệu nghiệp vụ mà không có dấu vết. Nếu chỉ **NACK/requeue=true vô hạn**, poison message có thể chiếm tài nguyên và gây vòng lặp nóng. **Dead lettering** cho phép RabbitMQ đưa message bị loại khỏi queue nguồn vào một exchange khác để định tuyến tới nơi xử lý phù hợp.

```mermaid
flowchart LR
    P["Order Publisher"] --> E{"Main exchange"}
    E --> Q[("Billing work queue")]
    Q --> C["Billing consumer"]
    C -->|"Success → basic.ack"| B["Business DB"]
    C -->|"Reject / NACK không requeue"| Q
    Q -->|"Dead letter"| X{"Dead Letter Exchange"}
    X --> D[("Dead Letter Queue / Parking")]
    D --> O["Điều tra • sửa lỗi • replay có kiểm soát"]
```

**Điểm quan trọng:** RabbitMQ dead-letter **từ một queue nguồn**, không phải một trạng thái “lỗi của toàn exchange”. Exchange chính chịu trách nhiệm định tuyến message lúc publish; **DLX là exchange đích của một lần publish lại nội bộ do broker thực hiện sau khi queue quyết định dead-letter**.

### 1.1. Dead Letter Exchange khác Dead Letter Queue

| Thành phần | Vai trò | Điều phải cấu hình |
|---|---|---|
| **Source/work queue** | Queue đang giữ message và phát sinh điều kiện dead-letter | DLX name, tùy chọn dead-letter routing key qua policy/arguments |
| **Dead Letter Exchange (DLX)** | Exchange nhận bản message được broker publish lại nội bộ | Phải tồn tại/hoạt động tại thời điểm cần dead-letter; loại direct/topic/fanout... phù hợp |
| **Binding của DLX** | Chọn queue đích từ routing key | Binding giữa DLX và DLQ phải khớp |
| **Dead Letter Queue (DLQ)** | Queue thực sự giữ message cần điều tra, retry hoặc parking | Durable/retention/limits/access/monitoring, có thể quorum tùy yêu cầu |
| **Replay worker/operator** | Phân tích nguyên nhân và quyết định xử lý lại | Dedupe, backoff, max attempts, quyền và audit |

**Không có loại exchange đặc biệt tên “DLX” trong giao thức AMQP.** Một direct exchange thông thường trở thành DLX khi được source queue tham chiếu bởi `dead-letter-exchange`; **DLQ cũng là queue RabbitMQ bình thường**, không tự có cơ chế khôi phục hoặc thời hạn lưu vô hạn.

### 1.2. Một tên DLX có thể dùng cho nhiều source queues

Ví dụ:

```text
Billing work ──rejected──┐
Inventory work ─rejected─┤
Email work ────expired───┼──> dlx.events (topic/direct)
Import work ───maxlen────┘         │
                                  ├──> dlq.billing
                                  ├──> dlq.inventory
                                  └──> dlq.operations
```

Mỗi source queue có thể đặt routing key khác nhau để phân loại đích. Một DLX dùng chung giúp chuẩn hóa topology, nhưng cũng làm tăng yêu cầu **phân quyền, giới hạn dung lượng và tránh lỗi làm nghẽn mọi DLQ**.

## 2. Bốn nguyên nhân dead lettering cần nhớ

RabbitMQ dead-letter một message khi **source queue quyết định loại message khỏi đường xử lý thông thường** theo một trong những điều kiện được hỗ trợ.

| Nhóm | Sự kiện kích hoạt | Giá trị `reason` trong `x-death` thường gặp | Ghi chú |
|---|---|---|---|
| **Consumer từ chối không requeue** | `basic.reject(requeue=false)` hoặc `basic.nack(requeue=false)` | `rejected` | Lỗi payload vĩnh viễn, vượt chính sách retry ứng dụng |
| **Message TTL hết hạn** | Message đến hạn TTL tại queue | `expired` | TTL có thể từ policy/x-message-ttl hoặc per-message expiration |
| **Queue length limit** | Message bị loại do queue đã vượt `max-length` hoặc `max-length-bytes` với chính sách loại phù hợp | `maxlen` | Ví dụ overflow `drop-head`; không đồng nghĩa mọi chế độ overflow đều DLX |
| **Quorum queue delivery limit** | Message bị giao lại/vượt ngưỡng theo `delivery-limit` của quorum queue | `delivery_limit` | Thuộc tính đặc trưng quorum queue; tránh retry vô hạn |

**Phân biệt điều kiện với hậu quả:** có nguyên nhân dead-letter **không có nghĩa DLQ chắc chắn nhận được**. Thành công còn cần DLX tồn tại, routing hợp lệ, queue đích nhận được và chiến lược chuyển an toàn.

### 2.1. Cùng message, các đường đi khác nhau

```mermaid
flowchart TD
    Q[("Source queue")]
    Q -->|"Deliver"| C{"Consumer xử lý"}
    C -->|"Thành công"| A["ACK → hoàn tất"]
    C -->|"Lỗi vĩnh viễn"| R["Reject / NACK requeue=false"]
    C -->|"Lỗi tạm thời"| T["Retry có backoff / requeue theo policy"]
    Q -->|"TTL hết hạn"| E["expired"]
    Q -->|"Giới hạn chiều dài, drop-head"| M["maxlen"]
    Q -->|"Quorum delivery-limit"| L["delivery_limit"]
    R --> X{"DLX"}
    E --> X
    M --> X
    L --> X
    X --> D[("DLQ/parking")]
    D --> O["Điều tra / sửa / replay"]
    T --> Q
```

**Điểm không nên bỏ qua:** message đã nằm trong buffer của consumer và chưa ACK **không tự bị lấy lại chỉ vì TTL của message vừa hết**. TTL được broker quản lý đối với message tại queue; trạng thái delivery đang in-flight, ACK/requeue và hạn thời gian consumer là những cơ chế khác.

## 3. Nguyên nhân 1 — `basic.reject` hoặc `basic.nack` với `requeue=false`

Consumer AMQP 0-9-1 nhận một delivery với tag trên channel:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
```

Nếu hợp đồng message sai vĩnh viễn hoặc ứng dụng quyết định **không xử lý tiếp trên queue hiện tại**:

```java
channel.basicReject(tag, false);
// hoặc:
channel.basicNack(tag, false, false);
```

Ở đây:

- `basicReject(tag, false)` từ chối **một** delivery và không requeue.
- `basicNack(tag, false, false)` từ chối một delivery, không requeue.
- Đối số `multiple=false` của `basicNack` giúp chỉ ảnh hưởng delivery đó; `multiple=true` có thể NACK một nhóm outstanding delivery trên **cùng channel**.
- Nếu source queue có DLX/binding hợp lệ, broker cố chuyển message qua DLX.
- Nếu **không có DLX**, message bị từ chối không requeue thường **bị loại**, không tự tạo ra DLQ.

### 3.1. Ví dụ quyết định theo loại lỗi

| Lỗi khi consume | Nên làm gì? | Lý do |
|---|---|---|
| JSON sai định dạng/thiếu trường bắt buộc | Reject không requeue → parking/DLQ | Thử lại ngay không làm dữ liệu tự đúng |
| Schema version không được hỗ trợ | Parking + cảnh báo nâng consumer/hợp đồng | Có thể cần sửa code và replay |
| DB timeout nhất thời | Retry **có delay, giới hạn, idempotency** | Không nên requeue nóng |
| API trả lỗi rate limit | Backoff theo chính sách API | Tránh bão retry |
| Dữ liệu nghiệp vụ đã xử lý trước đó | ACK (duplicate đã xác minh) | Không phải một lần xử lý thất bại |
| Lỗi vĩnh viễn sau quá số lần thử | Parking/DLQ + alert | Tránh giữ vô hạn một poison message |

### 3.2. `requeue=true` không phải dead-letter

```java
channel.basicNack(tag, false, true);
```

Lệnh trên yêu cầu **requeue**. Message có thể được giao lại gần như ngay, có thể cho chính consumer hiện tại; nó **không** phát sinh sự kiện dead-letter chỉ vì là NACK. Với lỗi cố định, requeue nóng có thể chiếm CPU và làm chậm mọi message khác.

### 3.3. Mất kết nối chưa ACK không giống reject

Nếu consumer chết trước khi ACK, RabbitMQ có thể requeue những delivery unacked và giao lại khi có consumer phù hợp. **Đó không phải một `basic.reject(...,false)` do ứng dụng gửi**. Với quorum queue, những lần thất bại/redelivery còn có thể ảnh hưởng delivery count/limit; khi chạm ngưỡng, message mới có thể bị dead-letter theo **nguyên nhân delivery limit**, không phải `rejected`.

### 3.4. ACK không tạo DLX

```java
channel.basicAck(tag, false);
```

ACK là xác nhận hoàn tất delivery. Nếu code ACK một message dù xử lý thất bại, RabbitMQ không biết cần dead-letter. **Không dùng “ACK hết rồi hy vọng DLQ sẽ giữ bản sao”**: với thông điệp cần khôi phục, phải phân loại và xử lý lỗi trước khi ACK.

## 4. Nguyên nhân 2 — TTL của message hết hạn

**Time To Live (TTL)** giới hạn khoảng thời gian message được giữ trong queue trước khi trở thành không còn hợp lệ để giao bình thường. RabbitMQ hỗ trợ các cơ chế TTL khác nhau:

1. **Per-queue message TTL** thông qua policy hoặc argument `x-message-ttl`.
2. **Per-message TTL** qua thuộc tính AMQP `expiration` do publisher đặt (chuỗi số mili giây).

TTL có thể ảnh hưởng đến nhiều queue được route cùng một publish **khác nhau**, vì mỗi queue có chính sách riêng.

### 4.1. Queue message TTL

Ví dụ queue thử nghiệm:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5_000);
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
args.put("x-dead-letter-routing-key", "dead.expired");

channel.queueDeclare(
        "lab.dlx.expiring",
        true, false, false,
        args);
```

Một message không được giao trong thời gian TTL có thể bị queue đánh dấu **expired** và dead-letter qua DLX. **TTL=5000 ms không phải lời hứa rằng đúng mili giây thứ 5000, message đã xuất hiện ở DLQ**.

### 4.2. Per-message TTL của publisher

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-expiring-01")
                .deliveryMode(2)
                .expiration("5000") // chuỗi mili giây, không phải số int
                .build();
```

Nếu queue cũng có TTL, message bị ràng buộc bởi **giới hạn sớm hơn** trong những điều kiện áp dụng. Không nhầm `expiration` là timestamp Unix, deadline UTC hoặc độ dài giữ DLQ.

### 4.3. TTL không đồng nghĩa với bộ hẹn giờ chính xác

Đối với classic queues, message đã expired **có thể còn nằm trong queue một thời gian trước khi được thực sự loại/dead-letter**, đặc biệt khi nằm sau những message chưa tới hạn. Broker có thể xử lý khi message đến đầu queue hoặc vào những thời điểm thích hợp.

Vì vậy:

- Không dùng TTL queue như một hệ thống **hẹn giờ chính xác tới mili giây**.
- Khi dựng retry bằng TTL, chấp nhận **độ trễ do head-of-line và scheduling**.
- Nếu cần timer chính xác hoặc nhiều deadline độc lập, cân nhắc scheduler/delayed-message mechanism phù hợp và đo trong môi trường thực.
- Khi giám sát, message “đã quá hạn” có thể vẫn ảnh hưởng số lượng queue trong một thời gian.

### 4.4. Message đang in-flight và TTL

Khi message đã được broker **deliver cho consumer**, nó ở trạng thái unacked, chờ ACK/NACK. Message TTL của queue không phải timeout xử lý nghiệp vụ của consumer; RabbitMQ có cơ chế **consumer acknowledgement timeout** riêng tùy phiên bản/queue type.

**Không thiết kế theo giả định:** “callback chạy quá 5 giây thì TTL sẽ tự lấy message từ tay consumer và chuyển sang DLQ ngay”. Nếu callback xử lý quá lâu, cần worker timeout/transaction timeout, ACK/NACK/recovery và idempotency.

### 4.5. TTL trên DLQ cần cân nhắc riêng

Đặt TTL ngắn trên **DLQ/parking** có thể làm chứng cứ lỗi hết hạn trước khi đội vận hành kiểm tra. Ngược lại, không đặt retention/size giới hạn có thể làm DLQ đầy đĩa.

Nên xác định:

- Thời gian tối thiểu cần lưu message lỗi.
- Mức tải lỗi đột biến và giới hạn kích thước DLQ.
- Chính sách backup/export/redaction trước khi hết retention.
- Ai có quyền replay và điều kiện dừng retry.

**Đừng sử dụng một DLQ không có giám sát như kho lưu vĩnh viễn.**

## 5. Nguyên nhân 3 — queue vượt `max-length` / `max-length-bytes`

Source queue có thể giới hạn số lượng message hoặc tổng số byte chờ giữ:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-length", 2);
args.put("x-overflow", "drop-head");
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
args.put("x-dead-letter-routing-key", "dead.maxlen");

channel.queueDeclare(
        "lab.dlx.limited",
        true, false, false,
        args);
```

Giả sử **không có consumer**, queue `lab.dlx.limited` có `x-max-length=2` và publisher lần lượt gửi A, B, C. Với chính sách `drop-head`:

```text
Sau A: Queue ready = [A]
Sau B: Queue ready = [A, B]
Sau C: Queue ready = [B, C]
       A bị loại vì vượt chiều dài.
       Nếu DLX/binding hợp lệ, A được dead-letter: reason=maxlen.
```

**Cần phân biệt “queue loại một message đang giữ” với “broker từ chối publish mới”.** Các chế độ overflow có semantics khác nhau.

### 5.1. Các chế độ overflow không đồng nhất

| Kiểu overflow | Hành vi tổng quát | Điều không được suy luận |
|---|---|---|
| `drop-head` | Loại message cũ ở đầu queue khi cần nhường chỗ cho message mới; message bị loại có thể dead-letter nếu DLX đúng | Không có nghĩa source queue còn giữ A |
| `reject-publish` | Từ chối publish mới khi đạt điều kiện giới hạn | **Không** mặc nhiên nghĩa message mới bị dead-letter từ queue |
| `reject-publish-dlx` | Một số phiên bản/queue type có semantics mở rộng liên quan đến việc reject publish và DLX | Phải kiểm tra phiên bản và policy; không dùng như giả định chung |

Với **publisher confirms**, publish bị broker từ chối theo overflow có thể tạo NACK hoặc kết quả khác phụ thuộc khả năng queue/đích; publisher phải xử lý theo cơ chế confirms/returns và không chỉ tin vào việc `basicPublish` trả về.

> Nếu yêu cầu nghiệp vụ là **không bỏ mất message**, không thể đặt `x-max-length=2` + `drop-head` rồi hy vọng DLQ tự giải quyết mọi thứ. Khi có rủi ro mất trên đường dead-letter hoặc DLQ hết dung lượng, cần thiết kế backpressure, rejection, lưu outbox và kiểm thử đường lỗi.

### 5.2. Queue limit là chính sách tài nguyên, không phải retry counter

`x-max-length` giới hạn độ dài queue, còn `delivery-limit` của quorum queue liên quan đến số lần message bị giao lại/không được xác nhận thành công. Hai cơ chế không thay thế nhau.

Một message chưa từng được giao cho consumer vẫn có thể dead-letter vì **maxlen**. Ngược lại, một poison message có thể bị giao lại nhiều lần trên queue chưa đầy.

### 5.3. Giới hạn trong ví dụ là cố ý thấp

Lab dùng `2` để dễ nhìn thấy hành vi. Trong production, kích thước queue/retention phải được tính theo:

- Tốc độ publish và tốc độ xử lý thực tế.
- Kích thước message, overhead, disk/memory headroom.
- Mức độ sẵn sàng của consumer và thời gian phục hồi.
- Yêu cầu không mất nghiệp vụ, backpressure từ upstream.
- Cách xử lý DLQ và khả năng replay.

Giá trị giới hạn chỉ nên đổi sau khi đo và đánh giá tác động của kiểu overflow.

## 6. Nguyên nhân 4 — quorum queue vượt `delivery-limit`

Quorum queue được xây dựng trên cơ chế replication và có chính sách **delivery limit** nhằm tránh message bị giao đi giao lại vô hạn khi consumer liên tục thất bại.

Một chuỗi lỗi có thể là:

```text
Quorum queue có poison message P
  → Deliver cho consumer A
  → A mất connection trước ACK
  → Requeue / redeliver P
  → Deliver cho consumer B
  → B NACK P với requeue=true
  → ... tiếp tục
  → Vượt ngưỡng delivery-limit áp dụng
  → P bị dead-letter với reason=delivery_limit
    (nếu source queue có DLX) hoặc bị loại theo chính sách
```

### 6.1. Khác biệt so với consumer reject

| Nguyên nhân | Ai/quy tắc nào quyết định? | `x-death.reason` |
|---|---|---|
| `basicReject(tag,false)` | Ứng dụng chủ động từ chối không requeue | `rejected` |
| `basicNack(tag,false,true)` vài lần rồi chạm ngưỡng | Quorum queue áp dụng delivery limit | `delivery_limit` |
| Consumer crash trước ACK nhiều lần | Broker có thể requeue, quorum queue theo dõi unsuccessful delivery | Có thể cuối cùng `delivery_limit` |

**Không nói “mỗi lần `basicNack(...,true)` đều đi qua DLX”**. Ban đầu message có thể vẫn ở source queue; chỉ khi một điều kiện dead-letter thực sự kích hoạt mới bắt đầu đường DLX.

### 6.2. Cấu hình với policy khi cần

Ví dụ **minh họa** policy cho quorum queue riêng (không áp dụng vào queue lab khác đang dùng classic):

```bash
rabbitmqctl set_policy -p rabbitmq_lab qq-poison '^lab[.]quorum[.]jobs$' \
  '{"delivery-limit":5,"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.quorum"}' \
  --apply-to queues
```

**Điều kiện để chính sách có tác dụng:**

1. Queue `lab.quorum.jobs` thực sự là **quorum queue**, được tạo với `x-queue-type=quorum` hoặc default queue type tương ứng.
2. Exchange `lab.dlx.exchange` tồn tại và có binding cho `dead.quorum` vào queue parking.
3. Quyền và cấu hình tại source queue phù hợp.
4. Broker hỗ trợ semantics policy/delivery-limit theo phiên bản đã chạy.

Không tự giả định `delivery-limit=5` có nghĩa **đúng năm lần callback** trong mọi pattern requeue/crash: cách đếm unsuccessful deliveries, metadata và hiệu lực policy phụ thuộc version/queue semantics. Khi cần phân biệt attempted deliveries, consumer nên theo dõi cả trạng thái event ID của ứng dụng và metric broker.

### 6.3. Không tự chữa bằng delivery limit vô hạn

Tăng delivery-limit rất cao có thể chỉ chuyển vấn đề thành retry storm kéo dài. Với lỗi dữ liệu cố định, hãy park message và sửa schema; với lỗi tạm thời, áp dụng retry có backoff, giới hạn và quan sát.

**Quorum queue không tạo exactly-once consumer processing.** Nếu consumer DB commit nhưng ACK mất, message có thể redeliver; cần idempotency theo event ID và transaction ở ứng dụng.

## 7. Những tình huống **không** tạo dead lettering

Để tránh gỡ lỗi nhầm hướng, xem bảng phân biệt:

| Tình huống | Có tự dead-letter không? | Vì sao? |
|---|:---:|---|
| `basicAck(tag,false)` | **Không** | Consumer đã xác nhận hoàn tất |
| `basicReject(tag,true)` | **Không ngay** | Yêu cầu requeue thay vì loại khỏi source queue |
| `basicNack(tag,false,true)` | **Không ngay** | Requeue; quorum có thể về sau chạm delivery-limit |
| Consumer/channel mất kết nối khi còn unacked | **Không mặc nhiên** | Thông thường redelivery; quorum delivery-limit có thể về sau áp dụng |
| Publisher confirm `basic.nack` từ broker | **Không phải DLX event** | Xác nhận âm ở chiều publisher→broker, khác consumer reject |
| Publish tới exchange tồn tại nhưng không có binding | **Không** | Message chưa vào source queue; `mandatory/basic.return` mới là cơ chế phát hiện không route |
| Publish tới exchange không tồn tại | **Không** | Có thể lỗi channel `404 NOT_FOUND` |
| Queue bị `delete` hoặc `purge` thủ công | **Không mặc nhiên** | Không phải cơ chế dead-letter/recovery cho dữ liệu bị xóa |
| Queue hết `x-expires` (queue TTL) | **Không giống message TTL** | Queue có thể hết hạn/xóa; không mặc định mọi message được DLX |
| Message đang xử lý quá chậm | **Không chỉ vì wall-clock của callback** | Consumer timeout/ACK/recovery khác message TTL |
| Source queue bị maxlen `drop-head` | **Có thể** | Message bị loại do limit, reason=`maxlen` |
| Quorum queue vượt `delivery-limit` | **Có thể** | Message được dead-letter nếu DLX áp dụng |

**Câu kiểm tra nhanh:** “Message có **từng vào một source queue** và bị queue loại theo một điều kiện dead-letter hay không?” Nếu **chưa từng vào queue**, đừng điều tra DLX trước khi kiểm tra exchange, binding, returns và publisher confirms.

## 8. Đường đi từ source queue tới DLX và DLQ

Để một message dead-letter tới đúng nơi, cần đủ các bước:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Main Exchange
    participant Q as Source Queue
    participant C as Consumer
    participant X as Dead Letter Exchange
    participant D as DLQ / Parking
    P->>E: basic.publish
    E->>Q: Route theo binding
    Q-->>C: basic.deliver
    C->>Q: basic.reject(requeue=false)
    Note over Q: Kiểm tra DLX config và reason
    Q->>X: Broker publish lại nội bộ
    X->>D: Route theo dead-letter routing key
    Note over D: Chỉ có message nếu đích thực sự nhận
```

### 8.1. Các điểm bắt buộc phải xác minh

1. **DLX đã tồn tại** khi message cần dead-letter: khai báo tên DLX trên source queue không tự tạo exchange.
2. **DLX đúng vhost:** tên trùng nhưng nằm trong vhost khác không có tác dụng.
3. **Binding đích khớp routing key:** với direct exchange, binding key phải bằng routing key; với topic exchange, phải khớp pattern.
4. **Queue đích tồn tại:** exchange và binding không đảm bảo queue đích đang khả dụng nếu nó đã bị xóa/không còn quorum.
5. **Permissions:** user có quyền khai báo source và route dead-letter phù hợp với broker.
6. **Retention và khả năng lưu:** DLQ durable, message persistent, queue type, replica/disk phù hợp với nghiệp vụ.
7. **Giám sát:** nguồn dead-letter và DLQ cần metric/alert riêng.

### 8.2. Dead-letter routing key

Source queue có thể cấu hình:

```text
dead-letter-exchange    = lab.dlx.exchange
dead-letter-routing-key = dead.rejected
```

Khi đó broker dùng routing key override đã khai báo để gửi message qua DLX. Nếu không đặt override, RabbitMQ thường dùng routing keys gốc của message theo semantics giao thức/queue; **không nên dựa vào một routing key bí mật không có trong contract**, đặc biệt khi main exchange là topic/fanout còn DLX là direct.

Ví dụ:

```text
Source queue: lab.dlx.work
Main publish key: work
DLX: lab.dlx.exchange (direct)
Configured dead-letter key: dead.rejected

Binding dead.rejected → lab.dlx.rejected
```

### 8.3. Header và body có thể được chuyển theo

Dead-lettering không đồng nghĩa message body được RabbitMQ tự giải mã, sửa schema hoặc loại thông tin nhạy cảm. Message có thể giữ body/properties/headers (với một số cập nhật như `x-death`, routing metadata và expiration). Vì vậy:

- Không publish lại payload lỗi trực tiếp vào queue nghiệp vụ trước khi sửa hoặc quyết định replay.
- Không xem DLQ như một nơi công khai; giới hạn read/configure access.
- Đặt event ID/trace ID để liên kết với outbox và consumer.
- Không dùng thông tin trong headers do client tự gửi như bằng chứng bảo mật tuyệt đối.

### 8.4. Phân biệt DLX nội bộ với publisher gửi trực tiếp tới DLQ

Ứng dụng có thể tự publish message sang exchange retry/parking, nhưng đó là **một lần publish mới của ứng dụng**, cần publisher confirms/returns và kiểm soát ACK message gốc. Không được gọi mọi kiểu republish sang queue lỗi là **dead lettering của broker**.

Nếu consumer tự publish message retry rồi ACK message gốc trước khi có confirm, có thể mất công việc; nếu retry publish đã được confirm nhưng ACK message gốc bị mất, có thể có bản sao trùng. **Idempotency và cơ chế publish an toàn vẫn cần thiết**.

## 9. Cấu hình DLX: policy so với queue arguments

RabbitMQ cho phép cấu hình dead-letter exchange và dead-letter routing key bằng **policy** hoặc optional arguments tại lúc khai báo queue.

### 9.1. Queue arguments: rõ ràng, dễ chạy lab nhưng khó thay đổi

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-dead-letter-exchange", "lab.dlx.exchange");
arguments.put("x-dead-letter-routing-key", "dead.rejected");

channel.queueDeclare(
        "lab.dlx.work",
        true, false, false,
        arguments);
```

Ưu điểm: ví dụ Java tự tạo topology và không phụ thuộc policy đã được operator cài trước. Nhược điểm:

- Optional arguments là một phần của **khai báo queue**; khai báo lại cùng tên với arguments không tương đương có thể lỗi `PRECONDITION_FAILED`.
- Sửa tên DLX/route thường đòi hỏi migration/thao tác vòng đời queue, không nên tùy tiện xóa queue đang có dữ liệu.
- Những x-arguments do client khai báo thường có **độ ưu tiên cao hơn user policy**; đặt policy không nhất thiết override được giá trị đã hardcode trong queue.

Vì vậy **lab dùng arguments để tự chứa**; production có thể thích **policy do hạ tầng quản lý** để chỉnh định tuyến lỗi mà không phải sửa code tất cả services.

### 9.2. Policy mẫu

Ví dụ chạy từ môi trường shell có `rabbitmqctl` và quyền quản trị đúng vhost:

```bash
rabbitmqctl set_policy -p rabbitmq_lab dlx-billing \
  '^billing[.]jobs$' \
  '{"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.rejected"}' \
  --apply-to queues
```

Chính sách này áp dụng cho queue có tên `billing.jobs` khớp regex trong vhost `rabbitmq_lab`, **nếu không bị một khai báo argument/policy ưu tiên khác chi phối**.

**Chú ý:**

1. Không chạy policy này trên source queue của lab Java phần sau, vì lab đã hardcode `x-dead-letter-exchange`/`x-dead-letter-routing-key`.
2. Tạo exchange và binding/queue đích trước khi dựa vào policy.
3. Kiểm tra effective policy và x-arguments thực tế trên Management UI/CLI.
4. Tránh regex quá rộng làm tất cả queue vô tình dead-letter về một queue không phù hợp.
5. Đặt policy theo cách quản lý cấu hình có kiểm soát, audit và rollback.

### 9.3. Cấu hình DLX không tự tạo topology đích

Đoạn:

```java
args.put("x-dead-letter-exchange", "lab.dlx.exchange");
```

**không khai báo** exchange `lab.dlx.exchange`. Nếu tên exchange chưa tồn tại **tại thời điểm dead-lettering**, broker không thể định tuyến như dự kiến; message có thể bị loại/mất theo semantics của queue và chiến lược chuyển.

Không chỉ kiểm tra bước khởi động source queue, mà cần **quan sát DLX/DLQ liên tục** vì operator có thể sửa/xóa binding hoặc target queue sau khi hệ thống đã chạy.

### 9.4. Quyền của user đối với DLX

RabbitMQ kiểm tra quyền liên quan tới dead-letter configuration khi khai báo queue: user cần có quyền tương ứng với source queue và DLX, bao gồm **read permission trên source queue** và **write permission trên dead-letter exchange**, bên cạnh quyền configure theo thao tác khai báo. Chi tiết regex permission và thao tác cần đối chiếu cấu hình broker.

Một topology có tên đúng nhưng service thiếu quyền vẫn có thể lỗi khi khai báo hoặc vận hành. Không cấp quyền `.*` toàn vhost cho mọi service chỉ để thử nhanh. Nên tạo sẵn DLX/queue bằng tài khoản hạ tầng và cấp **least privilege** cho producer/consumer.

## 10. Metadata `x-death`: nguồn gốc và lý do message bị loại

RabbitMQ ghi thông tin lịch sử dead lettering vào headers để hỗ trợ chẩn đoán. Khi một message được dead-letter qua source queue, metadata có thể chứa:

- `x-death`: danh sách các lần/chặng dead-letter, **có nhóm theo queue và reason**.
- `x-first-death-queue`, `x-first-death-exchange`, `x-first-death-reason`: dấu vết lần đầu.
- `x-last-death-queue`, `x-last-death-exchange`, `x-last-death-reason`: dấu vết lần gần nhất khi broker hỗ trợ.

### 10.1. Ví dụ mang tính minh họa

```json
{
  "headers": {
    "x-first-death-queue": "lab.dlx.work",
    "x-first-death-exchange": "lab.dlx.main",
    "x-first-death-reason": "rejected",
    "x-last-death-queue": "lab.dlx.work",
    "x-last-death-exchange": "lab.dlx.main",
    "x-last-death-reason": "rejected",
    "x-death": [
      {
        "queue": "lab.dlx.work",
        "reason": "rejected",
        "count": 1,
        "exchange": "lab.dlx.main",
        "routing-keys": ["work"]
      }
    ]
  }
}
```

Đây là **biểu diễn JSON đơn giản hóa** để giải thích; RabbitMQ Java Client trả headers bằng các kiểu AMQP khác (ví dụ `List`, `Map`, `LongString`, timestamp), không nhất thiết là JSON và field có thể thay đổi theo phiên bản/reason.

### 10.2. `x-death` không phải mảng vô hạn

RabbitMQ có thể **gộp/compress** những lần dead-letter cùng cặp `queue + reason`, tăng trường `count` thay vì thêm một entry mới cho từng lần. Những entry thường được sắp theo thông tin chết gần nhất.

Do đó:

- `x-death.length` **không** bằng tổng số lần retry.
- `count` của một entry chỉ liên quan **cặp queue/reason đó**, không đồng nhất với mọi attempt nghiệp vụ.
- Nếu message di chuyển giữa nhiều queue hoặc chết vì nhiều reasons, có thể có nhiều entry.
- Không dùng `x-death` như **duy nhất** nguồn truth cho retry count của ứng dụng khi consumer có thể **republish message mới** hoặc headers không được giữ nguyên.
- Không xem header do bên ngoài tự gửi là bảo chứng đáng tin cậy; quản lý riêng retry state và event ID khi cần.

### 10.3. Vì sao reason quan trọng?

Ví dụ `count=3` với `reason=expired` có ý nghĩa khác `count=3` với `reason=rejected`:

| Reason | Giả thuyết | Hướng điều tra |
|---|---|---|
| `rejected` | Consumer quyết định bỏ khỏi queue | Parse/schema, business validation, exception handler |
| `expired` | TTL không phù hợp hoặc consumer backlog | TTL, thời gian chờ, cấu trúc retry delay |
| `maxlen` | Queue đã phải loại message do dung lượng | Throughput, max-length policy, source backpressure |
| `delivery_limit` | Quorum queue chấm dứt retry kéo dài | Consumer crash loop, nack/requeue, recovery, delivery-limit |

**Không kết luận “expired = consumer đã chạy quá thời gian”**; message có thể chưa hề được giao.

### 10.4. Đọc headers an toàn bằng Java Client

```java
Map<String, Object> headers = response.getProps().getHeaders();
if (headers != null) {
    Object deaths = headers.get("x-death");
    System.out.println("x-death=" + deaths);
    System.out.println(
            "first reason=" + headers.get("x-first-death-reason"));
    System.out.println(
            "last reason=" + headers.get("x-last-death-reason"));
}
```

Biến `response` ở đây là một `GetResponse` từ `basicGet` trong inspector lab phần sau. Code **không cast mù** `x-death` thành một class Java cụ thể; khi xây ứng dụng production, phải kiểm tra types/nulls, giới hạn kích thước headers và version.

### 10.5. TTL gốc và metadata khi dead-letter

RabbitMQ có thể **loại bỏ expiration per-message gốc** khi dead-letter để message không tiếp tục hết hạn ngay ở queue đích; thông tin lịch sử có thể được giữ trong metadata như `original-expiration` hoặc các thuộc tính liên quan theo phiên bản.

Vì vậy không suy từ `BasicProperties.getExpiration()==null` ở DLQ rằng message ban đầu **không có TTL**. Hãy đọc reason/headers, cấu hình source queue và log producer.

### 10.6. Không sửa `x-death` tùy tiện để điều khiển retry

Trong các phiên bản RabbitMQ mới, broker có cơ chế xử lý/chuẩn hóa metadata dead-letter do broker quản lý; client tự gửi `x-death` không phải phương án đáng tin để “giả lập đã retry N lần”.

Để đếm retry của một **business event** qua những lần republish bởi ứng dụng, dùng:

- `eventId` không thay đổi.
- Field `attempt` rõ ràng trong outbox/retry state do ứng dụng quản lý.
- Thời gian thử tiếp theo và nguyên nhân lỗi.
- Idempotency key/unique constraint của consumer.

**Không biến routing metadata thành contract duy nhất quyết định tiền, hóa đơn hoặc giao hàng.**

## 11. Mức bảo đảm khi chuyển DLX → DLQ

Dead-lettering có một ranh giới tin cậy rất quan trọng: message rời source queue nhưng **DLX hoặc target queue có thể không chấp nhận được**.

### 11.1. At-most-once dead lettering mặc định

Trong chiến lược dead-letter mặc định phổ biến, broker chuyển message tới DLX mà **không giữ source message cho tới khi nhận publisher confirms từ tất cả target queues**. Hậu quả có thể là **mất message** nếu:

- DLX không tồn tại.
- DLX không route tới queue nào.
- Target queue bị xóa hoặc không khả dụng.
- Quorum DLQ mất quorum, không thể chấp nhận publish.
- Cơ chế đường chuyển gặp lỗi/gián đoạn.

```mermaid
flowchart LR
    S[("Source queue")] -->|"dead-letter loại khỏi source"| X{"DLX"}
    X -->|"Không có route/target unavailable"| L["Message có thể mất"]
    X -->|"Route hợp lệ"| D[("DLQ")]
```

**Đừng suy từ log `basicReject(tag,false)` rằng message chắc chắn nằm trong DLQ.** Consumer chỉ biết đã gửi reject; trạng thái DLQ phụ thuộc bước dead-letter ở broker.

### 11.2. At-least-once dead lettering với quorum source queue

RabbitMQ hỗ trợ **at-least-once dead-lettering** trong những điều kiện dành cho **quorum queues**: source queue giữ trách nhiệm với dead-lettered message cho đến khi đích xác nhận publish theo cơ chế được hỗ trợ.

Về nguyên tắc:

- **Source queue phải là quorum queue** có cấu hình chiến lược phù hợp.
- Cần policy/config `dead-letter-strategy=at-least-once` và overflow phù hợp như `reject-publish` theo tài liệu RabbitMQ.
- DLX phải tồn tại và có route tới target queue.
- Target queue phải sẵn sàng nhận message; nếu không, dead-lettered message có thể tiếp tục được giữ ở source queue và retry nội bộ.
- Có thể có **duplicate ở DLQ** khi tín hiệu xác nhận/chuyển bị gián đoạn, nên consumer xử lý DLQ phải idempotent.
- Một số phiên bản có prerequisites/feature flags cụ thể; kiểm tra tài liệu và broker thực tế.

Ví dụ **minh họa cấu hình policy**, không chạy trên classic queue:

```bash
rabbitmqctl set_policy -p rabbitmq_lab qq-safe-dlx \
  '^lab[.]quorum[.]jobs$' \
  '{"dead-letter-exchange":"lab.dlx.exchange","dead-letter-routing-key":"dead.quorum","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to queues
```

**Không được bỏ kiểm tra:** nguồn là quorum queue; DLX và target đã tồn tại; policy thực sự có hiệu lực; config/resource alarms không làm source queue giữ backlog dead-letter vô hạn. Trong các tình huống thiếu điều kiện hoặc chính sách đổi về at-most-once, bảo đảm thực tế cũng thay đổi.

### 11.3. At-least-once không nghĩa exactly-once ở DLQ

Nếu source broker đã publish message tới target nhưng confirm mất giữa chặng, cơ chế at-least-once có thể thử lại. Target queue có thể thấy bản sao của cùng event. Muốn tránh hai lần xử lý side effects:

- Lưu `eventId` hoặc key nhận diện sự kiện nghiệp vụ.
- Ghi processing state vào DB với unique key.
- ACK sau khi trạng thái xử lý/replay được commit.
- Khi replay về main exchange, xử lý publishing confirms và idempotency như thường lệ.

### 11.4. Source quorum có thể giữ thêm tài nguyên

Khi DLQ không sẵn sàng và chọn at-least-once dead lettering, source quorum queue còn phải giữ message đang chờ chuyển. Nếu DLQ down lâu:

- Disk/replication và backlog có thể tăng.
- Queue limits/overflow strategy ảnh hưởng khả năng tiếp nhận publish mới.
- Cần **cảnh báo độ trễ dead-letter và source storage pressure**, không chỉ đếm DLQ.

**Kết luận:** chiến lược an toàn hơn cần cả **thiết kế đích, monitoring, capacity và khả năng duplicate**; không chỉ bật một flag.

## 12. Dead-letter cycles và retry loops

Một topology rất dễ mắc lỗi:

```text
Work queue --DLX--> Retry queue
Retry queue --TTL/DLX--> Work queue
```

Cơ chế này có thể hữu ích để trì hoãn retry, nhưng cũng có thể tạo **vòng lặp vô hạn** nếu message luôn lỗi:

```mermaid
flowchart LR
    W[("Work queue")] -->|"Consumer reject"| X{"Retry DLX"}
    X --> R[("Retry queue TTL")]
    R -->|"TTL expired → DLX main"| M{"Main exchange"}
    M --> W
```

### 12.1. RabbitMQ có phát hiện vòng dead-letter

RabbitMQ có cơ chế **phát hiện dead-letter cycle** và có thể loại message nếu nó quay về cùng queue theo vòng mà **không có rejection phù hợp trong vòng**. Vì vậy không thể dựa vào một topology DLX tự quay để bảo đảm message tồn tại và retry vô hạn.

### 12.2. Retry phải có trạng thái, deadline và điểm dừng

Một thiết kế an toàn thường có:

1. **Tách lỗi tạm thời khỏi lỗi cố định**.
2. Retry với backoff/jitter và hạn số lần.
3. Giữ `eventId` qua mọi lần thử.
4. Khi hết retry → **parking/DLQ cuối cùng** (không tự vòng về source).
5. Alert/owner/SLA xử lý parking.
6. Replay có kiểm soát sau khi sửa lỗi, không tự đẩy lại nguyên một DLQ vô hạn.

### 12.3. Delayed retry qua TTL có hạn chế

Khi dùng retry queue TTL, phải cân nhắc:

- TTL không phải timer chính xác.
- Head-of-line expiration có thể tạo delay lệch so với dự định.
- Khi đưa message sang retry queue bằng **consumer republish**, cần confirms/returns và ACK source an toàn.
- Khi dùng **broker dead lettering**, bảo đảm đường chuyển tùy loại queue/chiến lược.
- TTL của DLQ/parking không được vô tình xóa dữ liệu trước khi người vận hành kiểm tra.

Không dùng cùng một queue vừa làm **reliable work queue**, vừa làm **retry scheduler**, vừa làm **parking audit history** mà không xác định rõ các hợp đồng retention và bảo đảm.

## 13. Lab Java Client — ba nguyên nhân trên ba source queues

Chúng ta sẽ tạo một topology **tự chứa** trong vhost RabbitMQ lab:

```mermaid
flowchart LR
    P["Java publisher"] --> M{"lab.dlx.main<br/>direct"}
    M -->|"work"| W[("lab.dlx.work")]
    M -->|"expiring"| E[("lab.dlx.expiring<br/>TTL=3000ms")]
    M -->|"limited"| L[("lab.dlx.limited<br/>max-length=2")]
    W -->|"reject, requeue=false"| X{"lab.dlx.exchange<br/>direct"}
    E -->|"expired"| X
    L -->|"maxlen / drop-head"| X
    X -->|"dead.rejected"| D1[("lab.dlx.rejected")]
    X -->|"dead.expired"| D2[("lab.dlx.expired")]
    X -->|"dead.maxlen"| D3[("lab.dlx.overflow")]
```

**Điểm thiết kế:** cùng một DLX nhận từ ba queue nhưng source queue **override dead-letter routing key khác nhau**, nên có thể tách message theo loại lab. Một DLQ thực tế có thể nhận nhiều `reason` khác nhau; routing key không đồng nghĩa với reason do broker ghi trong `x-death`.

### 13.1. Yêu cầu môi trường

- Java 17+ và dependency `com.rabbitmq:amqp-client` tương thích broker.
- RabbitMQ AMQP 0-9-1 ở `localhost:5672`, vhost `rabbitmq_lab`.
- Tài khoản `lab_student` có quyền tương ứng trên tiền tố `lab.dlx.`.
- Mật khẩu được truyền bằng `RABBITMQ_PASSWORD`; không ghi trực tiếp vào mã.
- Nếu RabbitMQ chạy trong container `rabbitmq-lab`, hãy dùng CLI qua `docker exec` để quan sát.

**Chỉ thực hành trên vhost lab riêng.** Việc source queue được tạo với fixed arguments có thể không tương thích nếu cùng tên đã tồn tại từ một lần lab khác với policy/x-arguments khác.

### 13.2. Publisher và topology đầy đủ

Lớp sau tạo exchange, source queues và DLQs, binding mọi route cần thiết, rồi publish **hai work events**, **một TTL event** và **ba limited events**:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class DlxLabPublisher {
    private static final String MAIN = "lab.dlx.main";
    private static final String DLX = "lab.dlx.exchange";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

            // 1. Consumer rejection route.
            channel.queueDeclare(
                    "lab.dlx.work", true, false, false,
                    sourceArgs("dead.rejected", null, null));

            // 2. Message TTL 3000 ms; không chạy consumer trên queue này.
            channel.queueDeclare(
                    "lab.dlx.expiring", true, false, false,
                    sourceArgs("dead.expired", 3_000, null));

            // 3. Max-length 2, drop-head; incoming thứ 3 sẽ đẩy
            // message cũ nhất ra khỏi source queue.
            channel.queueDeclare(
                    "lab.dlx.limited", true, false, false,
                    sourceArgs("dead.maxlen", null, 2));

            channel.queueDeclare(
                    "lab.dlx.rejected", true, false, false, null);
            channel.queueDeclare(
                    "lab.dlx.expired", true, false, false, null);
            channel.queueDeclare(
                    "lab.dlx.overflow", true, false, false, null);

            channel.queueBind("lab.dlx.work", MAIN, "work");
            channel.queueBind("lab.dlx.expiring", MAIN, "expiring");
            channel.queueBind("lab.dlx.limited", MAIN, "limited");

            channel.queueBind(
                    "lab.dlx.rejected", DLX, "dead.rejected");
            channel.queueBind(
                    "lab.dlx.expired", DLX, "dead.expired");
            channel.queueBind(
                    "lab.dlx.overflow", DLX, "dead.maxlen");

            AtomicInteger returned = new AtomicInteger(0);
            channel.addReturnListener(
                    (code, reason, exchange, key, properties, body) -> {
                        returned.incrementAndGet();
                        System.err.printf(
                                "RETURN code=%d exchange=%s key=%s %s%n",
                                code, exchange, key, reason);
                    });
            channel.confirmSelect();

            send(channel, "work", "work-ok-01", false);
            send(channel, "work", "work-bad-01", true);

            send(channel, "expiring", "ttl-01", false);

            send(channel, "limited", "limited-01", false);
            send(channel, "limited", "limited-02", false);
            send(channel, "limited", "limited-03", false);

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                        "Unexpected unroutable message count="
                                + returned.get());
            }
            System.out.println(
                    "Six test publishes acknowledged by the broker");
        }
    }

    private static Map<String, Object> sourceArgs(
            String deadKey, Integer messageTtl,
            Integer maxLength) {
        Map<String, Object> result = new HashMap<>();
        result.put("x-dead-letter-exchange", DLX);
        result.put("x-dead-letter-routing-key", deadKey);

        if (messageTtl != null) {
            result.put("x-message-ttl", messageTtl);
        }
        if (maxLength != null) {
            result.put("x-max-length", maxLength);
            result.put("x-overflow", "drop-head");
            result.put("x-queue-type", "classic");
        }
        return result;
    }

    private static void send(
            Channel channel, String routingKey,
            String eventId, boolean shouldReject)
            throws java.io.IOException {

        String body = """
                {"eventId":"%s","schemaVersion":1,
                 "shouldReject":%s}
                """.formatted(eventId, shouldReject);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .build();

        channel.basicPublish(
                MAIN, routingKey, true, properties,
                body.getBytes(StandardCharsets.UTF_8));
    }
}
```

**Tại sao có `x-queue-type=classic` ở limited queue?** Bài đang kiểm thử semantics max-length/drop-head của classic queue. Queue type của source queue khác có thể do default queue type tại vhost quyết định; trong production cần chọn rõ kiểu queue phù hợp và kiểm thử trước. Không sửa `x-queue-type` của queue đã tồn tại bằng cách redeclare.

### 13.3. Dự đoán trước khi chạy consumer

Với queue trống và không có consumer nào khác:

| Queue | Trạng thái sau publish | Dự đoán |
|---|---|---|
| `lab.dlx.work` | Có hai message | `work-ok-01`, `work-bad-01` ready |
| `lab.dlx.expiring` | Có `ttl-01` mới publish | Sau TTL xấp xỉ 3 giây có thể dead-letter |
| `lab.dlx.limited` | Đã publish ba message, max-length=2 | Thông thường còn `limited-02`, `limited-03` |
| `lab.dlx.overflow` | Nhận dead-letter từ limited source | Có thể chứa `limited-01` reason `maxlen` |
| `lab.dlx.expired` | Ban đầu rỗng; nhận sau khi TTL xử lý | Có thể chứa `ttl-01` reason `expired` |
| `lab.dlx.rejected` | Chưa có consumer reject | Ban đầu rỗng |

**Thời điểm TTL không chính xác tuyệt đối.** Đồng thời, nếu chạy publisher nhiều lần mà không reset/đọc queue lab, các thống kê sẽ tích lũy và `limited` có thể loại thêm các message cũ. Không dùng dữ liệu từ lần chạy cũ để kết luận phần nào của topology bị sai.

### 13.4. Consumer: manual ACK khi hợp lệ, reject khi cần dead-letter

Lớp sau đọc duy nhất source queue `lab.dlx.work`, minh họa **consumer reject**. Nó không consume `lab.dlx.expiring` và `lab.dlx.limited` để hai queue đó phát sinh nguyên nhân TTL/maxlen:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class DlxLabRejectConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        CountDownLatch observed = new CountDownLatch(2);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.basicQos(2);
            String consumerTag = channel.basicConsume(
                    "lab.dlx.work", false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        boolean reject;
                        try {
                            JsonNode root =
                                    MAPPER.readTree(delivery.getBody());
                            if (root == null || !root.isObject()
                                    || !root.path("eventId").isTextual()
                                    || root.path("eventId").asText().isBlank()
                                    || !root.path("schemaVersion").isInt()
                                    || root.path("schemaVersion").intValue() != 1
                                    || !root.path("shouldReject").isBoolean()) {
                                throw new IllegalArgumentException(
                                        "Invalid event contract");
                            }
                            reject = root.path("shouldReject").booleanValue();
                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            // Payload vĩnh viễn lỗi: reject/parking.
                            channel.basicReject(deliveryTag, false);
                            System.err.println(
                                    "REJECT invalid contract: "
                                            + invalid.getMessage());
                            observed.countDown();
                            return;
                        }

                        if (reject) {
                            channel.basicReject(deliveryTag, false);
                            System.out.println(
                                    "REJECT event="
                                    + delivery.getProperties().getMessageId());
                        } else {
                            // Demo: coi validate/log là xử lý hoàn tất.
                            // Production: DB transaction COMMIT trước ACK.
                            channel.basicAck(deliveryTag, false);
                            System.out.println(
                                    "ACK event="
                                    + delivery.getProperties().getMessageId());
                        }
                        observed.countDown();
                    },
                    tag -> System.err.println(
                            "Broker cancelled consumer " + tag));

            boolean completed = observed.await(30, TimeUnit.SECONDS);
            System.out.println("Two lab deliveries handled: " + completed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Đường đi dự kiến:**

- `work-ok-01` được ACK; không đi qua DLX.
- `work-bad-01` bị `basicReject(tag,false)`; broker cố dead-letter theo routing key `dead.rejected` tới `lab.dlx.rejected`.
- Khi message có schema sai, cùng nhánh reject cũng được dùng.

**Không nhầm ví dụ với xử lý tài chính thật:** chỉ kiểm tra JSON và in log, chưa ghi DB. Trong production, ACK phải đến **sau transaction commit**, và duplicate/redelivery cần xử lý theo `eventId`.

**Không catch exception của chính `basicAck` rồi gửi thêm `basicReject` cho cùng delivery.** ACK có thể đã đến broker hoặc channel đã đóng; reject lại có thể tạo lỗi protocol/nhầm tag.

### 13.5. Quan sát bằng RabbitMQ CLI

Với broker trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

Khi source đã dead-letter thành công, bạn có thể thấy:

```text
Queue                  Dự kiến trong lab sạch
lab.dlx.rejected       1 (work-bad-01)
lab.dlx.expired        1 (ttl-01, sau TTL)
lab.dlx.overflow       1 (limited-01)
```

Đây là **đáp án kỳ vọng**, không phải kết quả thực đo. Nếu queue còn dữ liệu từ trước hoặc broker chưa xử lý hết TTL, số có thể khác.

### 13.6. Inspector đọc `x-death` trên các DLQ

Ví dụ bên dưới lấy **tối đa một message trên mỗi DLQ**, in thông tin rồi **requeue** để không xóa chứng cứ trong lab:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;

public class DlxLabInspector {
    private static final String[] DEAD_QUEUES = {
            "lab.dlx.rejected",
            "lab.dlx.expired",
            "lab.dlx.overflow"
    };

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            for (String queue : DEAD_QUEUES) {
                GetResponse response = channel.basicGet(queue, false);
                if (response == null) {
                    System.out.println(queue + " is empty");
                    continue;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                System.out.println("QUEUE=" + queue);
                System.out.println(
                        "MESSAGE_ID=" + response.getProps().getMessageId());
                System.out.println(
                        "BODY=" + new String(
                                response.getBody(), StandardCharsets.UTF_8));

                Map<String, Object> headers =
                        response.getProps().getHeaders();
                if (headers != null) {
                    System.out.println(
                            "x-death=" + headers.get("x-death"));
                    System.out.println(
                            "first-death-reason="
                            + headers.get("x-first-death-reason"));
                    System.out.println(
                            "last-death-reason="
                            + headers.get("x-last-death-reason"));
                }

                // Chỉ lab: requeue để giữ message lại DLQ.
                // Có thể thay đổi thứ tự và redelivery metadata.
                channel.basicNack(tag, false, true);
            }
        }
    }
}
```

**Đừng chạy inspector này liên tục như một worker giám sát production.** `basicGet` polling không hiệu quả cho luồng dài hạn, và `basicNack(...,true)` lặp lại có thể gây churn/reordering. Trong production, dùng Management API/monitoring cho metric và **một công cụ điều tra có quyền/giới hạn riêng**, tránh in body chứa dữ liệu nhạy cảm lên log.

### 13.7. Bảng xác minh lý do trong `x-death`

| Message ID | Source queue | Nguyên nhân dự kiến | `x-death.reason` |
|---|---|---|---|
| `work-bad-01` | `lab.dlx.work` | Consumer reject không requeue | `rejected` |
| `ttl-01` | `lab.dlx.expiring` | TTL 3 giây hết hạn khi còn trong queue | `expired` |
| `limited-01` | `lab.dlx.limited` | Message bị drop-head do `x-max-length=2` | `maxlen` |

Nếu reason không như dự kiến, kiểm tra lại **queue declaration, policy ưu tiên, consumer khác, thời gian TTL, max-length, routing và trạng thái broker** trước khi kết luận thư viện Java có lỗi.

## 14. Spring AMQP — cấu hình DLX và listener có xử lý lỗi

Spring Boot với dependency `spring-boot-starter-amqp` cung cấp `Declarables`, `QueueBuilder`, `RabbitTemplate` và `@RabbitListener`. Cần tách rõ:

- **Broker topology:** source queue có dead-letter exchange/routing key, DLX và parking queue có binding.
- **Listener acknowledgement:** Spring container hoặc ứng dụng ACK/NACK theo chế độ.
- **Publisher:** xác nhận publish đến broker bằng confirms/returns, **không nhận tự động kết quả dead-letter xảy ra sau đó**.
- **Đường recovery:** consumer đọc parking queue, điều tra/replay có kiểm soát; không mặc định `@RabbitListener` trên DLQ để tiếp tục retry vô hạn.

### 14.1. Topology dành riêng cho Spring lab

Để tránh xung đột với queue arguments của Java lab, ta dùng tên `lab.spring.dlx.*`:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringDlxTopology {

    @Bean
    Declarables dlxDeclarations() {
        DirectExchange main = new DirectExchange(
                "lab.spring.dlx.main", true, false);
        DirectExchange dead = new DirectExchange(
                "lab.spring.dlx.exchange", true, false);

        Queue work = QueueBuilder
                .durable("lab.spring.dlx.work")
                .deadLetterExchange("lab.spring.dlx.exchange")
                .deadLetterRoutingKey("work.rejected")
                .build();

        Queue parking = QueueBuilder
                .durable("lab.spring.dlx.parking")
                .build();

        return new Declarables(
                main, dead, work, parking,
                BindingBuilder.bind(work)
                        .to(main).with("order.created"),
                BindingBuilder.bind(parking)
                        .to(dead).with("work.rejected")
        );
    }
}
```

**Đọc topology:** tất cả message `order.created` đi vào `lab.spring.dlx.work`; nếu queue dead-letter, chúng được gửi qua `lab.spring.dlx.exchange` với routing key `work.rejected` tới `lab.spring.dlx.parking`.

**Lưu ý:** routing key override `work.rejected` là **cấu hình source queue**, không có nghĩa mọi message ở parking đều có `x-death.reason=rejected`. Nếu về sau source thêm TTL hoặc max-length, reason có thể là `expired` hoặc `maxlen` dù vẫn cùng dead-letter routing key. **Phải đọc `x-death` khi cần phân biệt nguyên nhân.**

### 14.2. Manual ACK listener container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DlxListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory dlxManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

Với `MANUAL`, listener phải chịu trách nhiệm ACK/NACK/reject cho từng delivery đã xử lý. `prefetch=5` có thể cho mỗi consumer tối đa khoảng 5 unacked theo RabbitMQ per-consumer QoS thông thường, nhưng **không phải năm thread DB đang chạy đồng thời**.

**Không nhầm:** Spring `AcknowledgeMode.AUTO` thường ACK khi listener trả về thành công; nó **khác AMQP `autoAck=true`/Spring `NONE`**. Ví dụ ở đây chọn `MANUAL` để thao tác reject/ACK hiển thị rõ.

### 14.3. SQL: lưu dấu chống xử lý trùng

Ví dụ PostgreSQL:

```sql
CREATE TABLE processed_order_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE billing_order_audit (
    order_id VARCHAR(120) PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Trên một database cùng transaction manager:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreatedEvent(String eventId, String orderId) {}

@Service
class DlxBillingService {
    private final JdbcTemplate jdbc;

    DlxBillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(OrderCreatedEvent event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_order_events
                    (consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """, event.eventId());

        if (inserted == 0) {
            return; // Event đã xử lý, không tạo audit row lần hai.
        }

        jdbc.update(
                """
                INSERT INTO billing_order_audit (order_id)
                VALUES (?)
                """, event.orderId());
        // DB lỗi → rollback cả dấu processed_order_events.
    }
}
```

**Giới hạn của ví dụ:** `billing_order_audit` chỉ mô phỏng side effect trong DB, không lập hóa đơn/thanh toán thật. Với tác dụng phụ ngoài DB, cần outbox, idempotency key và đối soát riêng. Unique constraint trên `order_id` giúp phát hiện hai event ID khác nhau cố xử lý cùng một order.

### 14.4. Listener phân loại payload và thao tác ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidOrderPayloadException extends RuntimeException {
    InvalidOrderPayloadException(String reason) {
        super(reason);
    }
    InvalidOrderPayloadException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class DlxOrderListener {
    private final ObjectMapper mapper;
    private final DlxBillingService billing;

    DlxOrderListener(ObjectMapper mapper, DlxBillingService billing) {
        this.mapper = mapper;
        this.billing = billing;
    }

    @RabbitListener(
            queues = "lab.spring.dlx.work",
            containerFactory = "dlxManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreatedEvent event;

        try {
            event = parse(message);
        } catch (InvalidOrderPayloadException invalid) {
            // Lỗi hợp đồng không thể sửa bằng requeue tức thì.
            channel.basicReject(tag, false);
            return;
        }

        try {
            billing.process(event); // Transaction commit trước khi return.
        } catch (DataAccessException dbFailure) {
            // Chỉ lab: đưa lỗi DB đến parking để điều tra.
            // Production: retry transient có delay, giới hạn, backoff;
            // lỗi vĩnh viễn phải có alert/manual remediation.
            channel.basicReject(tag, false);
            return;
        }

        // Thành công hoặc duplicate đã xác minh → ACK đúng channel/tag.
        channel.basicAck(tag, false);
    }

    private OrderCreatedEvent parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new InvalidOrderPayloadException("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidOrderPayloadException("Invalid body length");
        }

        JsonNode root;
        try {
            root = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidOrderPayloadException("Malformed JSON", ex);
        }

        if (root == null || !root.isObject()
                || !root.path("eventId").isTextual()
                || root.path("eventId").asText().isBlank()
                || !root.path("orderId").isTextual()
                || root.path("orderId").asText().isBlank()
                || !root.path("schemaVersion").isIntegralNumber()
                || !root.path("schemaVersion").canConvertToInt()
                || root.path("schemaVersion").intValue() != 1) {
            throw new InvalidOrderPayloadException("Invalid event contract");
        }
        return new OrderCreatedEvent(
                root.path("eventId").asText(),
                root.path("orderId").asText());
    }
}
```

**Quy trình của listener:**

1. Nhận delivery và tag trên **channel hiện tại**.
2. Parse/validate message trước khi transaction.
3. Payload sai → `basicReject(tag,false)`; source queue sẽ cố đưa message vào DLX.
4. Lỗi database trong **mẫu lab** → parking để điều tra, tránh requeue nóng; production nên có phân loại lỗi transient/permanent và retry có delay.
5. Transaction thành công hoặc duplicate đã xử lý → `basicAck(tag,false)`.
6. Nếu **ACK mất sau DB commit**, RabbitMQ có thể redeliver; unique key trong DB giúp không tạo tác dụng phụ thứ hai.

**Không đặt `basicAck` trong `finally`**: làm vậy sẽ ACK cả message lỗi. Cũng không bọc cả `basicAck` trong `catch(Exception) { basicReject(tag,false); }` vì ACK có thể đã đến broker trước khi exception được quan sát; reject lại tag cũ có thể gây lỗi hoặc xử lý sai.

### 14.5. Dùng Spring `AUTO` thay vì MANUAL

Trong Spring listener container dùng `AcknowledgeMode.AUTO`, có thể ném `AmqpRejectAndDontRequeueException` cho lỗi không thể phục hồi:

```java
throw new org.springframework.amqp.AmqpRejectAndDontRequeueException(
        "Unsupported schema; dead-letter this delivery");
```

Container thường sẽ reject/nack với `requeue=false` theo error handling; **source queue phải có DLX thực sự** thì mới có đường parking. Đây là **mô hình thay thế**, không trộn cùng ví dụ `MANUAL` ở trên. Với retry interceptor, fatal exception handler hoặc converter failures, semantics cụ thể phải kiểm tra theo phiên bản/configuration Spring AMQP đang dùng.

### 14.6. Spring Boot publisher confirms không thông báo DLX trong tương lai

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Publisher có thể dùng `RabbitTemplate` với `CorrelationData(eventId)` để biết publish vào main exchange được broker ACK hoặc bị return nếu không route. **Nhưng** sau khi source queue chấp nhận message, consumer reject vì schema mới và broker dead-letter tới DLQ là **một sự kiện sau đó**, không tự tạo publisher confirm mới về Order Service.

Muốn Order Service biết Billing cuối cùng thất bại hay hoàn tất, cần **business outcome event/status query/tracing** riêng; không dựa vào publisher ACK như một end-to-end workflow status.

### 14.7. Spring nhận metadata `x-death`

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ParkingObserver {
    @RabbitListener(queues = "lab.spring.dlx.parking")
    public void observe(Message message) {
        Object deaths =
                message.getMessageProperties().getHeaders().get("x-death");
        String eventId =
                message.getMessageProperties().getMessageId();

        System.out.println(
                "PARKED eventId=" + eventId + " x-death=" + deaths);
    }
}
```

**Lưu ý:** nếu bật observer này, container có thể **ACK và lấy message khỏi parking queue** sau khi method log xong. Đây chỉ là ví dụ về API đọc header, **không phải công cụ bảo toàn chứng cứ**. Production nên dùng observer có **lưu thông tin điều tra bền vững trước ACK**, hoặc không gắn consumer tự động vào parking mà dùng công cụ review/manual replay.

## 15. Retry có delay, DLQ và trạng thái nghiệp vụ

Dead lettering chỉ là **một cơ chế chuyển queue**, không phải một chính sách retry hoàn chỉnh.

### 15.1. Chia ba loại kết quả

| Phân loại | Ví dụ | Phương án xử lý |
|---|---|---|
| **Thành công** | DB commit hóa đơn, hoặc event trùng đã xử lý | ACK message gốc |
| **Lỗi tạm thời** | DB/HTTP timeout, rate limit | Retry có delay/backoff và số lần giới hạn |
| **Lỗi vĩnh viễn** | JSON hỏng, thiếu field không thể sửa, business contract vi phạm | Reject không requeue, parking/DLQ, alert |

Không coi tất cả exception là “lỗi broker”, cũng không đưa mọi message failed thẳng vào queue retry không có điểm dừng.

### 15.2. Sơ đồ retry có điểm dừng

```mermaid
flowchart LR
    W[("Work queue")] --> C["Consumer"]
    C -->|"Success"| A["ACK"]
    C -->|"Permanent error"| P[("Parking DLQ")]
    C -->|"Transient failure"| S{"Attempt / deadline"}
    S -->|"Còn lượt, delayed retry an toàn"| R[("Retry store/queue")]
    S -->|"Hết lượt"| P
    R -->|"Delay hết"| W
    P --> O["Điều tra • sửa • manual replay"]
```

**Mẫu trên chỉ mô tả topology tổng quát.** Nếu ứng dụng tự publish message retry, nó phải phối hợp confirms/returns với ACK message gốc và chấp nhận khả năng duplicate; nếu broker dùng DLX qua TTL/requeue, bảo đảm chuyển phụ thuộc queue type/strategy và có thể gặp dead-letter cycles.

### 15.3. Retry counter và `x-death`

Nếu message đi vòng Work → Retry → Work bằng dead-lettering ở cả hai chặng, `x-death` có thể lưu history gộp theo `queue+reason`. Nhưng:

- Một lần publish retry mới từ ứng dụng có thể không giữ toàn bộ metadata cũ.
- `x-death` không chứng minh business operation đã chạy N lần.
- Một message có thể bị expired nhiều lần khi chưa được consumer xử lý.
- Không dùng số `x-death` entry làm điều kiện duy nhất để trừ tiền, gửi email hay phá vòng retry.

**Production nên lưu retry state có thẩm quyền**: event ID, attempt, status, nextAttemptAt, lastError, deadline, cùng idempotency key.

### 15.4. DLQ và nghiệp vụ còn nợ xử lý

Ví dụ Billing message lỗi đã vào parking. Điều đó không đồng nghĩa Order Service đã hoàn tất yêu cầu lập hóa đơn. Cần một workflow theo dõi:

```text
ORDER_CREATED
    ↓
BILLING_PENDING
    ↓ retry/transient
BILLING_SUCCEEDED
    hoặc
BILLING_BLOCKED_IN_PARKING → alert → manual repair/replay
```

Một hệ thống yêu cầu mọi hóa đơn cuối cùng được tạo phải có **quy trình xử lý backlog DLQ có trách nhiệm và deadline**, không chỉ dừng ở “đã có DLX”.

## 16. Vận hành DLX/DLQ: metric, cảnh báo và bảo mật

### 16.1. Không chỉ đo “DLQ có bao nhiêu message”

Một DLQ rỗng có thể mang hai ý nghĩa rất khác nhau:

1. Không có message lỗi nào bị dead-letter.
2. Message bị dead-letter nhưng **đã mất vì DLX/binding/target queue không khả dụng**.

Vì vậy cần quan sát **cả source queue, cơ chế dead-letter và DLQ**:

| Nhóm metric/sự kiện | Tác dụng |
|---|---|
| Source `messages_ready` | Backlog message chưa giao |
| Source `messages_unacknowledged` | Delivery đang chờ ACK; có thể tồn tại consumer kẹt |
| Reject/NACK với `requeue=false` | Số sự kiện consumer chủ động loại khỏi đường xử lý |
| TTL expirations | Nhận diện message hết hạn, TTL không phù hợp, backlog lâu |
| Max-length/overflow events | Phát hiện mất message do giới hạn queue |
| Quorum delivery-limit events | Phát hiện poison message/crash loop |
| DLX publish/routing errors | Thấy dead-letter không đến đích, cần kiểm tra logs/broker monitoring |
| DLQ `messages_ready` | Backlog parking cần điều tra hoặc replay |
| Tuổi message DLQ lâu nhất | Đo SLA xử lý những việc đang bị chặn |
| Retry rate, số lần thử/event | Phát hiện retry storm |
| Consumer business outcome | Cần biết hóa đơn/job **thật sự hoàn tất** hay chưa |
| Broker memory/disk alarms, quorum health | Đánh giá khả năng source/DLQ tiếp tục nhận dữ liệu |

**Không đặt alert duy nhất là “DLQ > 1000”**. Với một lệnh thanh toán lỗi quan trọng, **DLQ chỉ có 1 message** cũng có thể cần xử lý ngay. Nên phân loại độ nghiêm trọng theo event type, tuổi tồn đọng và SLO.

### 16.2. Lệnh quan sát trên broker lab

Ví dụ với container `rabbitmq-lab` và vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
```

Trong production, có thể dùng **RabbitMQ Management API/Prometheus exporter** để đo theo thời gian, thay vì liên tục gọi CLI quản trị. Không cấp quyền `administrator` cho application chỉ để hiển thị queue depth.

### 16.3. Các trường log nên giữ

```json
{
  "service": "billing-service",
  "eventId": "evt-order-9001-001",
  "sourceQueue": "billing.jobs",
  "deadLetterExchange": "billing.dlx",
  "deadLetterRoutingKey": "dead.rejected",
  "deadLetterReason": "rejected",
  "schemaVersion": 1,
  "errorCategory": "INVALID_PAYLOAD",
  "traceId": "trace-lab-01",
  "occurredAt": "2026-11-28T09:00:00Z"
}
```

Đây là **log ứng dụng minh họa**, không phải log mà RabbitMQ tự sinh với mọi field. Mỗi lần reject cần ghép được với event ID/trace và lỗi nghiệp vụ; khi đọc DLQ, dùng `x-death` để kiểm tra broker reason.

**Giữ dữ liệu tối thiểu:** không log toàn bộ body chứa email, số điện thoại, số thẻ, credential, token, thông tin y tế... khi không cần. DLQ và outbox có thể chứa payload nhạy cảm như main queue.

### 16.4. Quyền và cách ly môi trường

- Tách vhost test/staging/production; không dùng chung parking queue giữa môi trường.
- Producer chỉ có `write` trên exchange cần publish; consumer có `read` trên queue cần consume; team vận hành nắm `configure`/policy theo quy trình.
- DLQ có thể cần **read permission hẹp hơn** source queue vì chứa message lỗi chưa được lọc.
- Dùng TLS khi kết nối qua mạng không tin cậy; credential qua secrets manager/biến môi trường.
- Không cho phép bất kỳ user/worker nào tự replay tất cả message tài chính mà không có audit, idempotency và quyền được kiểm soát.
- Xác định trách nhiệm xử lý DLQ: ai xem, ai sửa, ai phê duyệt replay, ai xác nhận hoàn tất.

### 16.5. Kiểm tra trước khi thay đổi DLX

Checklist triển khai:

1. DLX và DLQ đích tồn tại trên đúng vhost.
2. DLX binding khớp routing key thực tế.
3. Source queue áp dụng đúng policy hoặc arguments, không bị cấu hình ưu tiên khác ghi đè.
4. Target queue durable/persistent/quorum tùy mục tiêu, không áp TTL quá ngắn.
5. Consumer reject đúng ý định: `requeue=false` cho lỗi cần park.
6. Publisher/client có confirms/returns để bảo vệ đường gửi ban đầu.
7. DLQ được giám sát; có kế hoạch retry/replay và người phụ trách.
8. Có kiểm thử trường hợp DLX thiếu, DLQ thiếu, target không khả dụng và policy thay đổi trong **lab**.
9. Nếu chọn at-least-once DLX từ quorum queue, xác minh **source giữ message khi target down** và các prerequisites theo phiên bản.
10. Việc đổi topology không phá các queue có backlog đang hoạt động.

## 17. Troubleshooting: vì sao message không tới DLQ?

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Consumer log reject nhưng DLQ rỗng | Source queue chưa có DLX | Xem queue arguments/policy hiệu lực |
| Có `x-dead-letter-exchange` nhưng DLQ rỗng | DLX không tồn tại | Xem list_exchanges, đúng vhost/tên |
| DLX tồn tại nhưng DLQ rỗng | Binding/routing key không khớp | Xem list_bindings và `x-dead-letter-routing-key` |
| Consumer dùng `basicNack(...,true)` | Đang requeue chứ không dead-letter | Chọn branch permanent error rõ ràng |
| Consumer dùng Spring `NONE` | Không có manual ACK/reject như kỳ vọng | Kiểm tra acknowledge mode/container factory |
| Consumer dùng Spring `AUTO` nhưng catch exception và return | Listener hoàn tất thành công, container ACK | Ném exception phù hợp hoặc xử lý MANUAL chính xác |
| Message chưa hết TTL | Time elapsed chưa đủ hoặc còn consumer | Kiểm tra `x-message-ttl`/expiration, thời điểm publish |
| Message đã quá TTL nhưng chưa chuyển | Việc loại expired chưa được xử lý ngay/head-of-line | Kiểm tra queue type, chờ/quan sát; không dùng TTL làm timer chính xác |
| Overflow không tạo `maxlen` | `reject-publish` thay vì `drop-head` hoặc limit chưa chạm | Kiểm tra overflow mode và publisher confirms |
| Quorum message không vào DLQ | Chưa vượt delivery limit hoặc chưa có DLX | Xem quorum policy, delivery counters và logs |
| `delivery_limit` xuất hiện bất ngờ | Consumer crash/requeue nhiều lần | Kiểm tra consumer failures, retry policy, quorum limit |
| Có message trong DLQ nhưng `x-death` không đọc được như JSON | Java AMQP headers là `List/Map/LongString` | In types/null-safe và parse AMQP headers đúng |
| `x-death.count` không giống số lần HTTP retry | Count gộp theo queue/reason; client republish khác broker DLX | Lưu retry state riêng theo event ID |
| DLQ message biến mất sau khi chạy Spring observer | Listener AUTO ACK sau log | Không gắn observer tiêu thụ nếu chưa persist audit |
| Source mất message khi DLQ down | Dead lettering mặc định không bảo đảm xác nhận target | Đánh giá quorum at-least-once DLX và capacity |
| DLX tạo cycle và message bị loại | Topology Work→Retry→Work không có điều kiện dừng | Thiết kế max attempts/parking |
| Declaring queue bị `PRECONDITION_FAILED` | Arguments mới không tương đương queue cũ | Quản lý policy/migration, không xóa queue dữ liệu |
| Producer nhận ACK nhưng Billing không thấy event | Không route vào Billing hoặc message dead-letter về sau | Kiểm tra routing/returns, source/DLQ và business status |
| Quorum DLQ không nhận do mất quorum | Target không thể chấp nhận message | Kiểm tra replica health, lưu trữ, source strategy |
| DLQ đầy đĩa | Không có giới hạn retention/owner, lỗi kéo dài | Incident response, tăng capacity theo policy, phân loại/replay |

### 17.1. Quy trình điều tra một event cụ thể

Giả sử khách hàng hỏi “`evt-1001` đã được Billing xử lý chưa?”. Không chỉ tìm một log reject:

```text
1. Tra Order outbox / publish event ID
2. Kiểm tra publisher ACK/return/timeout
3. Xác minh source exchange + binding vào Billing queue
4. Tìm consumer delivery và kết quả DB transaction
5. Nếu reject/NACK/expired/maxlen/delivery_limit:
   tra DLX/parking + x-death reason
6. Nếu đã vào DLQ:
   kiểm tra trạng thái điều tra/replay và số attempt
7. Kiểm tra Billing DB/business outcome cuối cùng
```

**Câu trả lời đúng** phải nói rõ bước nào được xác nhận và bước nào chưa, không rút gọn “broker ACK” thành “Billing hoàn tất”.

## 18. Ma trận kiểm thử DLX và các nguyên nhân

| ID | Kịch bản | Kết quả cần xác minh |
|---|---|---|
| T1 | Consumer nhận message hợp lệ, `basicAck` | Message hoàn tất, không dead-letter chỉ vì ACK |
| T2 | Consumer `basicReject(tag,false)`, DLX đúng | Source loại message, DLQ có message reason `rejected` |
| T3 | Consumer `basicNack(tag,false,false)`, DLX đúng | Dead-letter với reason `rejected` |
| T4 | Consumer `basicReject(tag,true)` | Requeue, không dead-letter tức thì |
| T5 | Consumer `basicNack(tag,false,true)` | Requeue, có thể redeliver nhanh |
| T6 | Consumer mất connection khi còn unacked | Thông thường requeue/redelivery; không coi ngay là `rejected` |
| T7 | Queue có TTL=3000ms, không có consumer | Message hết hạn và có thể tới DLQ với `expired` |
| T8 | Per-message `expiration="3000"` | Hết hạn theo semantics TTL và cấu hình queue |
| T9 | Queue TTL 5000ms, message expiration 2000ms | Giới hạn ngắn hơn tác động trong điều kiện áp dụng |
| T10 | Classic queue còn message expired bị chắn phía sau | Không giả định deadline = thời điểm xuất hiện chính xác trong DLQ |
| T11 | Queue `max-length=2`, `drop-head`, publish A/B/C | A có thể dead-letter `maxlen` |
| T12 | `reject-publish` khi queue đầy | Publish mới có thể bị từ chối; không tự coi là DLQ message |
| T13 | DLX chưa được tạo khi source queue declare | Khai báo source có thể thành công, dead-letter về sau có thể mất |
| T14 | DLX tồn tại nhưng không binding đích | Message không vào DLQ; phải sửa route |
| T15 | DLQ bị xóa giữa lúc vận hành | Quan sát mất/không nhận dead-letter theo strategy |
| T16 | Consumer reject không requeue nhưng source chưa có DLX | Message bị loại, không tự tạo queue lỗi |
| T17 | DLX dùng direct key `dead.rejected` | Binding tương ứng mới nhận, không phụ thuộc original main key |
| T18 | Source không override dead-letter routing key | Kiểm tra routing keys gốc/đường thay thế theo config |
| T19 | `x-death` chứa nhiều entry cùng/different queue-reason | Không lấy array length làm tổng attempt |
| T20 | Client republish cùng eventId thành message mới | Consumer vẫn cần idempotency dù redelivered=false |
| T21 | Quorum queue còn dưới delivery limit | Có thể redeliver; chưa phải reason `delivery_limit` |
| T22 | Quorum queue vượt delivery limit với DLX | Dead-letter theo reason `delivery_limit` nếu điều kiện đúng |
| T23 | Quorum at-most-once DLX, target down | Có nguy cơ mất message trên đường dead-letter |
| T24 | Quorum at-least-once DLX đủ prerequisites, target down | Source có thể giữ trách nhiệm và retry chuyển |
| T25 | At-least-once DLX target nhận nhưng confirm mất | Có thể duplicate trong DLQ; consumer DLQ phải idempotent |
| T26 | Retry TTL Work→Retry→Work không có giới hạn | Có nguy cơ vòng lặp/cycle detection/drop, cần parking |
| T27 | Spring MANUAL parse lỗi rồi `basicReject(false)` | Dead-letter nếu source có DLX/binding |
| T28 | Spring AUTO throw `AmqpRejectAndDontRequeueException` | Container có thể reject không requeue theo policy |
| T29 | Spring listener log message parking rồi return với AUTO | Parking message có thể bị ACK và biến mất |
| T30 | Quản trị thay policy source queue khi đã có x-arguments | Effective config có thể vẫn theo x-arguments ưu tiên |
| T31 | Consumer ACK trước DB commit rồi DB rollback | Message mất cơ hội xử lý lại; DLX không tự cứu |
| T32 | Consumer DB commit rồi ACK mất | Message có thể redeliver; xử lý trùng phải an toàn |
| T33 | TTL của DLQ ngắn hơn thời gian xử lý incident | Chứng cứ có thể hết hạn trước khi operator điều tra |
| T34 | Queue bị purge/delete | Không coi đây là lý do dead-letter tự động |
| T35 | Publish tới exchange có thật nhưng không có binding | Chưa vào source queue; `basic.return` mới liên quan |

**Chỉ kiểm thử T13–T16, T23–T26 và queue deletion trên môi trường test cô lập.** Không cố ý làm DLQ hoặc quorum broker production unavailable và không xóa message có giá trị nghiệp vụ để “xem chuyện gì xảy ra”.

## 19. Bài thực hành mở rộng — quorum `delivery-limit`

Phần 13 dùng classic queue để quan sát `maxlen`. Để hiểu nguyên nhân thứ tư, có thể tạo **một quorum source queue riêng trong cluster lab**:

```java
// Đoạn trích chạy sau khi đã tạo connection/channel/DLX
// và kiểm tra broker/vhost hỗ trợ quorum queue.
Map<String, Object> quorumArgs = new HashMap<>();
quorumArgs.put("x-queue-type", "quorum");
quorumArgs.put("x-delivery-limit", 5);
quorumArgs.put("x-dead-letter-exchange", "lab.dlx.exchange");
quorumArgs.put("x-dead-letter-routing-key", "dead.quorum");

channel.queueDeclare(
        "lab.quorum.jobs", true, false, false, quorumArgs);
channel.queueDeclare(
        "lab.dlx.quorum.parking", true, false, false, null);
channel.queueBind(
        "lab.dlx.quorum.parking",
        "lab.dlx.exchange",
        "dead.quorum");
```

**Đây là fragment**, không phải class Java độc lập. Nó giả định `lab.dlx.exchange` đã được tạo trước (như lab phần 13) và các import `Map`/`HashMap` đã có.

### 19.1. Chuỗi thử nghiệm gợi ý

1. Dùng publisher riêng publish một message có `eventId=qq-poison-01` tới `lab.quorum.jobs` qua route hợp lệ, với confirms và mandatory returns.
2. Một consumer **manual ACK** nhận message rồi chủ động NACK với `requeue=true` trong lab cô lập.
3. Theo dõi số lần delivery và đặc điểm message sau mỗi vòng.
4. Khi broker áp dụng delivery limit, kiểm tra DLQ `lab.dlx.quorum.parking` và `x-death.reason`.
5. Đối chiếu với một message **reject ngay `requeue=false`**: reason dự kiến `rejected` chứ không phải `delivery_limit`.

**Không khuyến khích cố tình crash broker hoặc hàng loạt connection để “đốt” delivery-limit.** Thử bằng một consumer lab và giới hạn tốc độ, tránh loop nóng.

### 19.2. Delivery limit không thay thế business retry count

Một event có thể:

- Được consumer nhận/requeue vài lần.
- Được publisher retry thành **message mới** với cùng event ID.
- Được dead-letter rồi một operator replay.

Quorum delivery limit thuộc **message tại source quorum queue**, còn `attempt` nghiệp vụ thuộc **event/workflow**. Chúng có thể khác nhau. Trong production, cần theo dõi cả broker reason, business event ID, retry count, xử lý thành công và trạng thái parking.

### 19.3. At-least-once dead-lettering trên quorum source

Để kiểm tra bảo đảm chuyển message **an toàn hơn** khi target DLQ tạm unavailable, chỉ làm trên cluster lab có quyền và cấu hình tương thích:

1. Thiết lập source là quorum queue.
2. Cấu hình policy `dead-letter-strategy=at-least-once` và overflow `reject-publish` theo phiên bản được hỗ trợ.
3. Đảm bảo DLX và target đã tạo và từng nhận message bình thường.
4. Giả lập target không khả dụng trong môi trường test.
5. Quan sát source giữ trách nhiệm/chờ chuyển, disk pressure và target nhận sau phục hồi.
6. Kiểm tra duplicate khi phục hồi; consumer DLQ phải idempotent.

Không tuyên bố “at-least-once DLX sẽ không bao giờ mất dữ liệu” nếu operator đổi policy, xóa queue, broker mất dữ liệu không phục hồi, hoặc hệ thống vượt khả năng lưu trữ. Đây là bảo đảm **trong những giả định và điều kiện đã được kiểm chứng**.

## 20. Bài tập thực hành có đáp án

### Bài 1 — Chọn nguyên nhân

Consumer nhận JSON thiếu `orderId` và gọi:

```java
channel.basicReject(tag, false);
```

**Câu hỏi:** nếu source đã cấu hình DLX, `x-death.reason` thường là gì?

**Đáp án:** `rejected`. Message được chuyển qua DLX nếu exchange/binding/target hợp lệ.

### Bài 2 — NACK nhưng DLQ trống

Consumer gọi:

```java
channel.basicNack(tag, false, true);
```

**Câu hỏi:** tại sao DLQ không nhận message ngay?

**Đáp án:** `requeue=true` yêu cầu đưa message về queue, không phải reject không requeue. Với quorum source, nhiều unsuccessful deliveries có thể về sau chạm `delivery-limit`, đó là trường hợp khác.

### Bài 3 — TTL không phải deadline callback

Queue có `x-message-ttl=5000`. Một consumer đã nhận message, xử lý trong 15 giây và chưa ACK.

**Câu hỏi:** có chắc tới giây 5 message đã vào DLQ?

**Đáp án:** Không. Message đang in-flight của consumer, TTL message không phải timer tự thu hồi delivery; cần chính sách timeout/ACK/recovery riêng.

### Bài 4 — Queue giới hạn hai phần tử

Classic queue `x-max-length=2`, overflow `drop-head`, chưa có consumer. Publisher gửi A, B, C.

**Đáp án:** Source thường giữ B và C; A bị loại do chiều dài và có thể tới DLQ với reason `maxlen` nếu DLX hoạt động.

### Bài 5 — Thay `drop-head` bằng `reject-publish`

**Câu hỏi:** Có thể khẳng định message C lúc queue đầy sẽ có reason `maxlen` tại DLQ không?

**Đáp án:** Không. Chế độ này có thể **reject publish mới**; publisher cần đọc confirms và lưu event để retry. Không mặc định DLX chứa message chưa được queue chấp nhận.

### Bài 6 — DLX tồn tại, DLQ vẫn trống

`lab.dlx.exchange` là direct exchange; source dead-letter với key `dead.rejected` nhưng DLQ chỉ bind `dead.expired`.

**Đáp án:** Routing không khớp. Phải sửa binding/key; đừng kỳ vọng broker tự tạo binding vì source đã có `x-dead-letter-exchange`.

### Bài 7 — `x-death` đếm retry

Một message có `x-death` gồm hai entries:

```text
queue=retry.5s  reason=expired   count=3
queue=work      reason=rejected  count=3
```

**Câu hỏi:** có thể nói “message được ứng dụng xử lý đúng hai lần” vì có hai entries không?

**Đáp án:** Không. Entries gộp theo queue/reason, không phải số lần callback/transaction. Cần business retry state và event ID để xác nhận.

### Bài 8 — Nguồn và đích không có cùng bảo đảm

Source queue là quorum, DLQ cũng là quorum, nhưng source dùng **dead-lettering mặc định at-most-once**.

**Câu hỏi:** chỉ vì cả hai queue đều quorum có thể kết luận chuyển DLX→DLQ là at-least-once không?

**Đáp án:** Không. Phải cấu hình **at-least-once dead-letter strategy ở source quorum queue** theo điều kiện hỗ trợ, không suy ra từ queue type đích.

### Bài 9 — Replay từ parking về work

Operator muốn đưa lại 100 message parking vào main exchange sau khi sửa schema.

**Yêu cầu:** nêu tối thiểu ba biện pháp an toàn.

**Đáp án gợi ý:** kiểm tra payload/schema và event ID; publish với confirms/mandatory returns; giới hạn tốc độ và số lần; ghi audit; không ACK/delete DLQ trước khi có bằng chứng target nhận; consumer work có idempotency; replay trước một subset canary.

### Bài 10 — Dead-letter cycle

Work DLX→Retry, Retry TTL→Work, consumer luôn reject Work. Không có max attempts.

**Đáp án:** Có thể retry loop kéo dài và có nguy cơ broker cycle detection/drop trong những điều kiện phù hợp. Phải có attempt budget, backoff, parking cuối và cơ chế theo dõi.

### Bài 11 — Spring `AUTO` vs `MANUAL`

Một `@RabbitListener` dùng `AUTO`, method catch mọi exception rồi return bình thường.

**Câu hỏi:** RabbitMQ có thấy reject không requeue tự động không?

**Đáp án:** Thường không; container xem listener hoàn tất và có thể ACK. Nếu muốn parking lỗi, cần ném exception phù hợp cho error handler hoặc dùng manual reject với mode `MANUAL`.

### Bài 12 — Lỗi DB tạm thời

Billing DB mất kết nối 10 phút. Một worker liên tục `basicNack(...,true)`, redelivery rate và CPU tăng mạnh.

**Gợi ý:** retry có delay/backoff/jitter và cap, giám sát, parking sau deadline; kiểm soát producer rate và consumer prefetch; khi retry/replay phải duy trì event ID và idempotency.

### Bài 13 — DLQ chỉ có một message

DLQ chứa đúng một event thanh toán không thể xử lý đã hơn 30 phút.

**Câu hỏi:** có thể bỏ qua vì dưới ngưỡng cảnh báo “DLQ > 500” không?

**Đáp án:** Không. Cảnh báo cần dựa vào **độ quan trọng sự kiện, tuổi message và deadline/SLO**, không chỉ queue depth.

### Bài 14 — Missing source queue

Publisher gửi event tới exchange có thật nhưng routing key không khớp binding. Consumer không nhận, DLQ cũng không có event.

**Đáp án:** Message chưa vào source queue nên không thể dead-letter. Cần `mandatory/basic.return`, publisher confirms và kiểm thử topology.

### Bài 15 — Cập nhật policy trong khi queue vẫn chứa dữ liệu

Đội vận hành muốn đổi DLX từ `dlx-old` sang `dlx-new`. Source queue đã được ứng dụng tạo với `x-dead-letter-exchange=dlx-old`.

**Câu hỏi:** chỉ chạy `set_policy` mới đã đủ chưa?

**Đáp án:** Chưa chắc. Queue x-arguments có thể ưu tiên hơn user policy. Cần kiểm tra effective config và migration, tuyệt đối không xóa/purge queue production để “cập nhật cho nhanh”.

### Bài 16 — Khả năng trùng khi at-least-once DLX

Target DLQ nhận message nhưng tín hiệu xác nhận nội bộ tới source quorum queue bị gián đoạn. Source thử chuyển lại.

**Đáp án:** DLQ có thể nhận duplicate. Dùng event ID/unique key ở worker xử lý parking/replay, không quảng bá chiến lược này là exactly-once.

## 21. Câu hỏi ôn tập nhanh

**Câu 1.** DLX có phải một queue đặc biệt tên “dead letter” không?

**Đáp án:** Không. DLX là **exchange** nhận message được broker chuyển từ source queue; DLQ là **queue đích** được binding tới DLX.

**Câu 2.** Nêu bốn nguyên nhân dead lettering thường gặp.

**Đáp án:** Consumer reject/NACK với `requeue=false`, message TTL hết hạn, queue loại message do chiều dài/overflow tương ứng, và quorum queue vượt delivery limit.

**Câu 3.** `basicAck(tag,false)` có làm message sang DLQ không?

**Đáp án:** Không. ACK là xác nhận hoàn tất delivery, message không được dead-letter chỉ vì ACK.

**Câu 4.** `basicNack(tag,false,true)` có tạo `x-death.reason=rejected` ngay không?

**Đáp án:** Không. `requeue=true` yêu cầu phát lại trong queue; nếu quorum về sau chạm delivery limit thì reason có thể là `delivery_limit`.

**Câu 5.** Nếu source queue chưa cấu hình DLX, `basicReject(tag,false)` đi đâu?

**Đáp án:** Message có thể bị loại, RabbitMQ không tự tạo DLQ.

**Câu 6.** Khai báo `x-dead-letter-exchange` có tự tạo exchange đó không?

**Đáp án:** Không. Exchange và bindings đích phải tồn tại/được hạ tầng tạo.

**Câu 7.** `x-dead-letter-routing-key` ảnh hưởng gì?

**Đáp án:** Nó override routing key dùng khi broker dead-letter qua DLX, giúp chọn đích tương ứng.

**Câu 8.** Message TTL là timeout của callback consumer?

**Đáp án:** Không. Message đã được giao và còn unacked không tự được DLX đúng lúc TTL hết theo cách một callback timeout; cần timeout và ACK/recovery riêng.

**Câu 9.** `expiration="3000"` có nghĩa gì?

**Đáp án:** Per-message TTL **3.000 mili giây** dưới dạng chuỗi AMQP; không phải Unix timestamp.

**Câu 10.** Vì sao TTL 3 giây không hứa message sẽ xuất hiện ở DLQ đúng giây thứ ba?

**Đáp án:** Xử lý expired messages phụ thuộc queue type/head-of-line và scheduling; dead-letter còn cần routing/target.

**Câu 11.** Với `x-max-length=2` và `drop-head`, message nào có thể bị dead-letter sau publish A,B,C?

**Đáp án:** A, do queue cần nhường chỗ cho C; reason thường là `maxlen` nếu DLX hoạt động.

**Câu 12.** `reject-publish` có đồng nghĩa publish mới vào DLQ không?

**Đáp án:** Không. Nó có thể từ chối publish mới; publisher phải xử lý confirms và thử lại/ghi outbox phù hợp.

**Câu 13.** `x-death` có phải bộ đếm chính xác số lần code xử lý message?

**Đáp án:** Không. History được broker tổng hợp theo queue/reason và không bao phủ mọi lần republish/attempt ứng dụng.

**Câu 14.** `x-death.reason=delivery_limit` cho biết gì?

**Đáp án:** Quorum queue đã áp dụng ngưỡng unsuccessful deliveries theo cơ chế/phiên bản tương ứng, không phải consumer chủ động reject không requeue ngay lần đầu.

**Câu 15.** DLX chuyển mặc định có chắc message đã lưu an toàn tại DLQ?

**Đáp án:** Không. At-most-once dead lettering có thể mất message nếu DLX/target không nhận.

**Câu 16.** Có thể đạt at-least-once dead lettering bằng việc chỉ tạo DLQ là quorum không?

**Đáp án:** Không. Chiến lược at-least-once phải được cấu hình **ở source quorum queue** và đáp ứng các điều kiện broker/overflow/routing.

**Câu 17.** At-least-once dead lettering có ngăn duplicate tại DLQ không?

**Đáp án:** Không. Khi chuyển/confirm có kết quả chưa rõ, target có thể nhận bản sao trùng; consumer DLQ cần idempotency.

**Câu 18.** Nếu publisher gửi đến exchange không có binding, message có được DLX tự cứu không?

**Đáp án:** Không. Message chưa tới source queue; dùng `mandatory/basic.return`, confirms và kiểm tra topology.

**Câu 19.** Đặt policy mới có chắc override `x-dead-letter-exchange` đã hardcode vào queue không?

**Đáp án:** Không. Queue arguments có thể có độ ưu tiên cao hơn user policy; phải kiểm tra effective policy/arguments.

**Câu 20.** Có nên gọi `basicReject(tag,false)` cho mọi lỗi DB tạm thời không?

**Đáp án:** Không nếu mục tiêu là tự phục hồi. Cần phân loại lỗi, delayed retry/backoff và số lần thử phù hợp; parking có thể dùng khi hết retry hoặc cần manual intervention.

**Câu 21.** Một observer Spring `@RabbitListener` gắn vào DLQ và chỉ log body có thể gây rủi ro gì?

**Đáp án:** Container `AUTO` có thể ACK và lấy message khỏi DLQ trước khi điều tra; phải lưu chứng cứ bền vững hoặc dùng công cụ chỉ quan sát phù hợp.

**Câu 22.** Tại sao phải monitor cả source queue khi dùng at-least-once DLX?

**Đáp án:** Khi target không sẵn sàng, source có thể giữ message đang chờ chuyển, làm tăng storage pressure/backlog, dù DLQ depth chưa tăng.

**Câu 23.** Dead-letter cycle Work→Retry→Work có an toàn vô hạn không?

**Đáp án:** Không. Có thể gây retry storm, hết retention/delivery limit hoặc bị RabbitMQ cycle detection loại message; cần deadline, max attempts và parking.

**Câu 24.** RabbitMQ có tự sửa JSON sai schema khi dead-letter không?

**Đáp án:** Không. Body không được tự chuyển đổi sang schema mới; operator/worker phải sửa hoặc có consumer tương thích trước khi replay.

## 22. Tài liệu tham khảo

Nên đối chiếu các hành vi theo **RabbitMQ version, queue type, AMQP client** và **Spring AMQP** đang triển khai; chính sách dead-letter/overflow/TTL có khác biệt giữa classic và quorum queues.

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): bốn nguyên nhân dead lettering, policy/arguments, dead-letter routing, cycle detection và an toàn đường chuyển.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message expiration, head-of-line và thời điểm loại message expired.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow `drop-head` và `reject-publish`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, at-least-once dead lettering, overflow requirements, replication và các giới hạn vận hành.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): cấu hình policies và precedence so với client-provided arguments.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicNack`/`basicReject`, delivery tag và publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, retransmission, durability và duplicate/idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): message returns, exchange missing, unroutable publishes và publisher flow.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicConsume`, return callbacks, acknowledgements, recovery.
- [Spring AMQP — Dead Lettering and Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException`, fatal errors, container error handlers.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, returns và `CorrelationData`.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual/AUTO/NONE ACK, retry/error handling và prefetch.

### 22.1. Checklist tra cứu theo câu hỏi

| Cần xác minh | Ưu tiên đọc |
|---|---|
| Vì sao một message vào DLQ | RabbitMQ DLX + `x-death` metadata |
| Bao lâu message TTL mới chuyển | RabbitMQ TTL docs + queue metrics |
| Queue limit có drop hay reject publish | RabbitMQ Queue Length Limit |
| Quorum delivery-limit và at-least-once transfer | RabbitMQ Quorum Queues |
| Spring listener throw exception nhưng vẫn requeue | Spring error handling + ACK mode |
| Publisher ACK nhưng DLQ không có message | RabbitMQ Publishers + DLX topology |
| Chọn độ bền và replay strategy | RabbitMQ Reliability, Quorum Queues, application outbox |

## 23. Tổng kết

**Dead Letter Exchange (DLX)** là exchange nhận message do **source queue** dead-letter; **Dead Letter Queue (DLQ)** là queue được DLX định tuyến tới. Bốn nguyên nhân trọng tâm là **consumer reject/NACK với `requeue=false`, message TTL hết hạn, queue length limit loại message (ví dụ `drop-head`), và quorum queue vượt `delivery-limit`**. `basicAck`, NACK có `requeue=true`, mất connection trước ACK hay publisher không route được vào queue **không tự đồng nghĩa một dead-letter event**.

Để triển khai tin cậy, phải cấu hình **source queue → DLX → binding → DLQ** đồng bộ, quyết định giữa policy và queue arguments, kiểm tra permissions, reason `x-death`, TTL/overflow, giới hạn lưu trữ và tránh dead-letter cycles. **Dead-lettering mặc định có thể mất message trên đường tới DLQ**; at-least-once dead lettering của quorum source queue giúp giảm rủi ro trong những điều kiện được hỗ trợ nhưng vẫn cần chấp nhận duplicate và giám sát nguồn/đích.

Với RabbitMQ Java Client hay Spring AMQP, hãy **ACK sau transaction thành công**, **reject không requeue cho lỗi vĩnh viễn**, dùng **retry có delay/backoff và giới hạn** cho lỗi tạm thời, giữ `eventId` và idempotency khi xử lý lại. Một hệ thống hoàn chỉnh cần đo cả **nguyên nhân dead-letter, tuổi/tốc độ tăng DLQ, khả năng chuyển an toàn, backlog nguồn, thời gian phục hồi và kết quả nghiệp vụ cuối cùng**. Mục tiêu của DLX không chỉ là “đưa message lỗi sang queue khác”, mà là bảo đảm các công việc chưa hoàn tất **được phát hiện, điều tra và khôi phục có kiểm soát**.
