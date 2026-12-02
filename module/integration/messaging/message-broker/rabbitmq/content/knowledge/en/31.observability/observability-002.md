# Ready, unacknowledged, total và ý nghĩa của số lượng tồn đọng

## Mục tiêu học tập

Một queue RabbitMQ có 10.000 message chưa chắc đã là “10.000 công việc đang chờ xử lý”. Một phần có thể **đang chờ giao cho consumer**, một phần đã được giao nhưng **chưa có ACK**. Hai trạng thái này cần cách xử lý sự cố hoàn toàn khác nhau. Ví dụ: tăng số worker có thể giúp khi backlog **ready** tăng, nhưng có thể làm tình hình tệ hơn nếu consumer đang giữ hàng nghìn delivery **unacknowledged** do database bị treo.

Bài này thuộc chương **Quan sát hệ thống** của module RabbitMQ, gắn với luồng exchange → binding → queue → consumer, publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và vận hành cụm. Bạn sẽ:

1. Hiểu chính xác ba chỉ số **Ready**, **Unacknowledged (Unacked)** và **Total** của một queue.
2. Diễn giải biến động các chỉ số khi publish, deliver, ACK, NACK, requeue và consumer mất kết nối.
3. Phân biệt **queue depth**, **công việc thực sự đang chờ**, **công việc đang xử lý**, **lưu lượng** và **độ trễ**.
4. Đọc các số liệu bằng RabbitMQ Management UI, `rabbitmqctl`, HTTP API và Prometheus/Grafana.
5. Tìm nguyên nhân khi Ready cao, Unacked cao, cả hai cao hoặc cả hai về 0.
6. Dùng prefetch, concurrency và ACK đúng cách để giảm backlog mà không tạo quá tải.
7. Viết lab Java Client/Spring AMQP chứng minh những lần chuyển trạng thái của message.
8. Đặt cảnh báo theo tốc độ tăng backlog, độ tuổi message, consumer capacity và SLO nghiệp vụ.

> **Phạm vi:** queue AMQP 0-9-1 trong RabbitMQ, đặc biệt classic queue và quorum queue. RabbitMQ Streams có offset/retention và metrics khác, không dùng ba số trên làm mô hình thay thế cho stream consumer lag. Các chỉ số là **ảnh chụp tại thời điểm thu thập**, không phải bằng chứng về exactly-once, durability tuyệt đối hay toàn bộ giao dịch nghiệp vụ đã hoàn tất.

## 1. Bắt đầu từ luồng message trong RabbitMQ

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E{{"Exchange"}}
    E -->|"binding / routing key"| Q[("Queue")]
    Q -->|"Ready → Deliver"| C["Consumer"]
    C -->|"ACK"| DONE["Message được loại khỏi queue"]
    C -->|"NACK, requeue=true"| Q
    C -->|"Reject / NACK false"| DLX{{"DLX nếu đã cấu hình"}}
    DLX --> DLQ[("DLQ")]
    C -. "Chưa ACK" .-> U["Unacknowledged<br/>delivery đang in-flight"]
```

Khi message vừa vào một queue và chưa được giao cho consumer, nó thường ở trạng thái **Ready**. Khi broker giao một delivery cho consumer ở **manual acknowledgement mode**, message chuyển thành **Unacknowledged**. Sau `basicAck` thành công, nó không còn được tính trong queue. Nếu consumer disconnect trước ACK, broker có thể đưa delivery chưa ACK về trạng thái Ready để giao lại.

**Mỗi queue có số liệu riêng.** Một publish tới topic/fanout exchange có thể được route vào hai queue khác nhau, nên một business event có thể được tính trong **hai queue**. Không cộng queue depth của nhiều queue rồi coi đó là số business event duy nhất trong hệ thống.

## 2. Ba chỉ số cốt lõi: Ready, Unacknowledged, Total

| Chỉ số trong Management UI | Trường API / `rabbitmqctl` | Định nghĩa | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **Ready** | `messages_ready` | Số message **đang sẵn sàng được giao** cho consumer | “Còn bao nhiêu message chưa được delivery?” |
| **Unacknowledged** (Unacked) | `messages_unacknowledged` | Số message **đã delivery nhưng broker chưa nhận ACK** trong chế độ cần acknowledgement | “Có bao nhiêu delivery đang in-flight hoặc bị giữ chưa ACK?” |
| **Total** | `messages` | **Ready + Unacknowledged** của queue | “Broker đang ghi nhận bao nhiêu message chưa rời queue?” |

Với cùng một queue và một ảnh chụp logic:

\[
\boxed{\text{Total} = \text{Ready} + \text{Unacknowledged}}
\]

Ví dụ:

```text
Queue: orders.billing.q

Ready           = 800
Unacknowledged  = 200
---------------------
Total           = 1000
```

**Cách đọc:** 800 message sẵn sàng giao, 200 delivery đã giao nhưng chưa ACK. Không đúng nếu nói “1000 message vẫn chưa có consumer nào nhận”. Cũng không đúng nếu nói “200 message chắc chắn đang chạy CPU”: chúng có thể nằm trong prefetch buffer phía client, chờ I/O, bị treo hoặc đã commit nghiệp vụ nhưng ACK chưa về broker.

### 2.1. Ready không có nghĩa “đang ở RAM”

Ready mô tả **trạng thái delivery**, không phải nơi lưu dữ liệu. Message ready có thể ở bộ nhớ hay đĩa; quorum queue còn có Raft log và metadata riêng. Các metric `messages_ready_ram`, `message_bytes_ready` hoặc memory/disk metrics giải đáp câu hỏi tài nguyên, không thay cho trạng thái ready.

### 2.2. Unacked không chứng minh consumer đã xử lý xong

Unacked xuất hiện ngay khi broker giao delivery cần ACK. Consumer có thể:

- Chưa bắt đầu handler vì prefetch nhiều hơn khả năng xử lý.
- Đang chạy business logic, chờ database/API hoặc transaction.
- Đã ghi database nhưng chưa gửi ACK.
- Đã gửi ACK nhưng broker chưa xử lý/xuất metric cập nhật.
- Bị network partition; broker chưa phát hiện channel/connection mất.

Vì thế Unacked là **in-flight deliveries theo góc nhìn broker**, không phải số request đang chạy thread hoặc số giao dịch thành công trong database.

### 2.3. Total không phải “tổng số đã từng publish”

`messages` là **gauge**, tăng/giảm theo thời gian. Nó **không** phải cumulative counter và không cho biết có bao nhiêu message được publish từ đầu ngày. Muốn biết tốc độ/khối lượng lịch sử, xem `message_stats.publish`, `deliver_get`, `ack` và Prometheus counters phù hợp.

Một queue có Total = 0 có thể đã xử lý hết, **hoặc** message đã expired/drop/dead-letter, bị auto-ack khi chưa xử lý xong, chưa từng được route vào queue hay queue vừa bị xóa/tạo lại. Phải đối chiếu với producer confirms, returns, DLQ và nghiệp vụ.

## 3. Message chuyển trạng thái như thế nào?

Tạm giả định **một queue**, không có TTL, DLX, drop-head hoặc consumer khác, và broker đã nhận publish thành công:

```mermaid
stateDiagram-v2
    [*] --> Ready: Publish được route vào queue
    Ready --> Unacknowledged: basic.consume / basic.get (autoAck=false)
    Unacknowledged --> [*]: basic.ack
    Unacknowledged --> Ready: basic.nack requeue=true / channel closes
    Unacknowledged --> [*]: basic.reject / basic.nack requeue=false
    Ready --> [*]: TTL expired / queue overflow / purge
```

Với `NACK requeue=false`, message có thể được **dead-letter** nếu queue có DLX phù hợp; dấu `[*]` ở đây nghĩa là **rời queue nguồn**, không có nghĩa message đã biến mất khỏi toàn bộ RabbitMQ.

### Ví dụ định lượng với bốn message

| Bước | Hành động | Ready | Unacked | Total |
| --- | --- | ---: | ---: | ---: |
| 0 | Queue rỗng | 0 | 0 | 0 |
| 1 | Publish thành công E1, E2, E3, E4 | 4 | 0 | 4 |
| 2 | Consumer nhận E1, E2, `autoAck=false` | 2 | 2 | 4 |
| 3 | Consumer ACK E1 | 2 | 1 | 3 |
| 4 | Consumer NACK E2, `requeue=true` | 3 | 0 | 3 |
| 5 | Consumer nhận lại E2 chưa ACK | 2 | 1 | 3 |
| 6 | Consumer ACK E2 | 2 | 0 | 2 |
| 7 | Consumer nhận và ACK E3/E4 | 0 | 0 | 0 |

**Điểm quan trọng:** chuyển Ready → Unacked **không làm Total giảm**. Chỉ việc message **rời queue** (ACK, auto-ack delivery, reject không requeue, TTL/drop/purge, v.v.) mới làm Total giảm.

### Consumer mất kết nối trước ACK

Giả sử ngay trước lỗi:

```text
Ready = 20, Unacked = 10, Total = 30
```

Khi broker phát hiện channel/connection của consumer đã đóng, tối đa 10 delivery chưa ACK có thể được requeue. Nếu không có biến động khác, trạng thái sau khi requeue:

```text
Ready = 30, Unacked = 0, Total = 30
```

Đây **không phải 10 message mới được publish**. Đó là 10 delivery cũ quay lại Ready. Khi consumer nhận lại, RabbitMQ có thể đặt flag `redelivered=true`; ứng dụng vẫn phải dùng **eventId/idempotency**, không dựa riêng vào flag vì nó không chứng minh side effect trước đó đã commit hay chưa.

**Lưu ý:** broker cần thời gian phát hiện disconnect bằng TCP/heartbeat; ở khoảng trước đó, số Unacked có thể còn cao. Metrics được lấy ở các thời điểm khác nhau cũng có thể biểu hiện khác bảng tính tức thời.

## 4. Chế độ ACK quyết định ý nghĩa Unacked

### 4.1. Manual acknowledgement

Với Java Client:

```java
channel.basicQos(10);
channel.basicConsume("orders.billing.q", false, deliverCallback, cancelCallback);
// false = autoAck tắt. Consumer phải ACK/NACK thủ công.
```

Khi broker đã gửi 10 delivery chưa ACK và prefetch=10, consumer thường không được giao thêm cho đến khi ACK một phần. Vì thế:

```text
Prefetch = 10, một consumer
Ready = 500
Unacked = 10
Total = 510

Consumer đang chạm giới hạn in-flight.
```

Nếu consumer đang kẹt I/O, tăng prefetch lên 100 có thể làm Unacked tăng lên 100 nhưng **không cải thiện số nghiệp vụ hoàn tất mỗi giây**.

### 4.2. Automatic acknowledgement (AMQP autoAck=true)

```java
channel.basicConsume("orders.billing.q", true, deliverCallback, cancelCallback);
// true = broker coi delivery đã được xác nhận khi gửi.
```

Với auto-ack, message có thể **rời queue ngay khi được giao**, không đi qua trạng thái unacked cần ACK. Vì vậy `Unacked ≈ 0` dù handler phía ứng dụng có thể **đang chạy hoặc đã lỗi**.

**Nguy cơ:** nếu consumer process chết sau khi broker giao nhưng trước khi xử lý xong, message có thể không được redeliver. Auto-ack không phù hợp cho công việc cần xử lý đáng tin cậy.

### 4.3. Spring AMQP: AUTO không giống AMQP autoAck=true

Trong Spring AMQP, `acknowledge-mode: auto` của listener container thường nghĩa là **container gửi ACK khi listener xử lý thành công**, không phải AMQP `autoAck=true`. Đừng nhầm hai tên gần giống nhau.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Nếu có hai consumer đang chạy và prefetch=10 cho mỗi consumer, Unacked có thể xấp xỉ **20** khi cả hai đều có đủ delivery và chưa ACK; khi autoscaling lên bốn consumer, giới hạn in-flight có thể xấp xỉ **40**. Đó là số delivery **có thể giữ**, không phải cam kết đúng 20/40 ở mọi thời điểm.

RabbitMQ áp dụng `basic.qos(prefetch)` theo **từng consumer** trong thiết lập phổ biến. Từ RabbitMQ 4.3, kiểu prefetch `global` (per-channel shared limit) đã deprecated và bị tắt mặc định; không dùng thiết lập global làm hướng dẫn tối ưu mới.

## 5. Sự khác biệt giữa backlog và throughput

Ba con số Ready/Unacked/Total trả lời “**còn bao nhiêu**”, nhưng không trả lời “**còn bao lâu**” hoặc “**đang xử lý nhanh chậm thế nào**”.

### 5.1. Gauge so với counter/rate

| Chỉ số | Kiểu | Cách đọc |
| --- | --- | --- |
| `messages_ready` | Gauge | Số đang chờ giao **tại thời điểm lấy mẫu** |
| `messages_unacknowledged` | Gauge | Số đã giao nhưng chưa ACK tại thời điểm lấy mẫu |
| `messages` | Gauge | Tổng của hai gauge trên |
| `publish` / `publish_details.rate` | Counter / rate | Số/lưu lượng publish quan sát được; cần xác định scope exchange hay queue |
| `deliver_get` / `deliver_get_details.rate` | Counter / rate | Tổng delivery/get được ghi nhận, có thể **bao gồm redelivery** |
| `ack` / acknowledged delivery counters | Counter / rate | Tiến độ xác nhận delivery; **không nhất thiết là số nghiệp vụ duy nhất thành công** |
| `redeliver` / redeliver rate | Counter / rate | Số delivery được giao lại, giúp tìm reconnect/NACK/duplicate |
| Consumer processing latency | Histogram/timer ở ứng dụng | Thời gian xử lý thật từ lúc nhận đến khi hoàn thành nghiệp vụ |

Một producer có thể publish một message tới **nhiều queue**. Vì vậy không được lấy `publish_in` của exchange trừ `ack` của một queue rồi coi kết quả là “queue depth phải tăng đúng bằng chênh lệch đó”.

### 5.2. Tính tốc độ tăng backlog

Giả sử queue `orders.billing.q` có:

| Thời điểm | Ready | Unacked | Total |
| --- | ---: | ---: | ---: |
| 09:00 | 1.200 | 100 | 1.300 |
| 09:05 | 2.700 | 100 | 2.800 |

Trong 5 phút:

\[
\Delta \text{Ready} = 2700 - 1200 = 1500
\]

\[
\text{Tốc độ tăng Ready trung bình} =
\frac{1500}{300\ \text{giây}} = 5\ \text{message/giây}
\]

**Diễn giải:** queue đang tích lũy trung bình thêm 5 message ready mỗi giây trong giai đoạn quan sát. Đó là dấu hiệu năng lực xử lý **không bắt kịp nhu cầu** hoặc consumer bị gián đoạn. Nó **không chứng minh** producer đã gửi 5 message/giây; tốc độ publish thực tế có thể lớn hơn nhiều.

Nếu consumer ACK ổn định 50 message/s và ingress **vào chính queue đó** là 55 message/s, backlog trung bình tăng xấp xỉ 5 message/s **nếu không có biến động khác như TTL, reject, requeue, drop, thay đổi in-flight hoặc nhiều tuyến routing**.

### 5.3. Ước lượng thời gian rút backlog

Một phép tính vận hành gần đúng:

\[
\text{Thời gian drain} \approx
\frac{\text{Ready hiện tại}}
{\text{Năng lực hoàn tất hiệu dụng} - \text{Tốc độ message mới đến queue}}
\]

Ví dụ Ready = 12.000; consumer xử lý/ACK **thực tế** 80 message/s; incoming 50 message/s. Nếu cả hai tốc độ tương đối ổn định:

\[
\frac{12000}{80-50}=400\ \text{giây}\approx 6\ \text{phút}\ 40\ \text{giây}
\]

**Điều kiện:** tốc độ xử lý phải cao hơn incoming. Nếu throughput xử lý **≤ incoming**, backlog sẽ **không tự drain** chỉ vì chờ thêm. Công thức bỏ qua retry, DLQ, nhiều queue, batching, message size khác nhau và thay đổi số consumer; chỉ dùng để lập giả thuyết và đo lại.

### 5.4. Số lượng ít không đồng nghĩa độ trễ thấp

Queue chỉ có 10 Ready nhưng mỗi message đã tồn tại **45 phút** có thể nghiêm trọng hơn queue có 10.000 Ready của hệ thống throughput cao trong vài giây. Phải đo:

- **Tuổi message chưa xử lý lâu nhất** (*oldest pending age*).
- **Processing latency** trung vị, p95/p99 từ lúc consumer nhận đến business commit.
- **End-to-end lag** từ lúc event phát sinh đến lúc nghiệp vụ downstream hoàn tất.
- Tỷ lệ event vượt SLA, outbox/inbox pending age và số event lỗi trong DLQ.

RabbitMQ không cung cấp một “oldest business event age” chuẩn tương đương cho mọi queue type, version và deployment. Tốt nhất truyền `occurredAt`/`eventId` trong contract và đo tại application/observability pipeline; nếu cần số đo từ broker phải xem metric thực sự được hỗ trợ ở phiên bản đang chạy.

## 6. Đọc kết hợp Ready và Unacked để tìm nguyên nhân

| Tình huống | Ready | Unacked | Giả thuyết ưu tiên |
| --- | --- | --- | --- |
| A | Cao và tăng | 0 | Không có consumer, listener chưa start, queue sai, binding chưa đúng hoặc consumer không nhận được delivery |
| B | Cao và tăng | Gần mức `prefetch × active consumers` | Consumer xử lý chậm/chặn I/O, đã đạt cửa sổ in-flight |
| C | Thấp hoặc 0 | Cao | Message đã giao nhưng chưa ACK: processing chậm, ack bị bỏ quên, prefetch quá lớn, connection bị treo |
| D | Cao | Cao | Vừa có backlog đang chờ vừa có nhiều delivery in-flight; cần xét cả producer rate và consumer health |
| E | 0 | 0 | Queue rỗng tại thời điểm đó **hoặc** không còn giữ message; chưa chứng minh xử lý thành công |
| F | Giảm nhanh | Tăng tương ứng | Broker đang giao thêm message; **Total có thể không đổi** |
| G | Tăng đột ngột | Giảm đột ngột | Delivery bị requeue sau consumer disconnect/NACK |
| H | Ổn định nhưng lớn | Ổn định | Ingress ≈ tốc độ rời queue; backlog không cải thiện |
| I | Rất thấp | Rất thấp | Có thể khỏe, hoặc producer không publish/không route được, hoặc auto-ack/drop |

### 6.1. Ready cao, Unacked = 0

Kiểm tra theo thứ tự:

1. `consumers` của queue bằng 0 hay lớn hơn 0?
2. Listener đã start và subscribe **đúng queue/vhost** chưa?
3. Có `ACCESS_REFUSED` hoặc channel exception khi `basic.consume` không?
4. Broker/queue có disk/memory alarm, leader thiếu quorum hoặc connection blocked không?
5. Có queue policy priority/single-active-consumer hoặc dispatch bị tạm ngừng không?
6. Nếu vừa khai báo topology, binding đã đúng và có message thực trong queue không?

**Không mặc định mở rộng số consumer** trước khi xác nhận có consumer hoạt động. Ready cao với `consumers=0` và Unacked=0 thường cần sửa **deployment/routing/ACL/startup**, không phải tăng prefetch.

### 6.2. Ready cao, Unacked chạm giới hạn

Giả sử prefetch=20, có 4 active consumers, Unacked≈80, Ready đang tăng. Các consumer đã nhận đủ cửa sổ in-flight nhưng chưa ACK. Cần đo:

- Thời gian xử lý message theo từng handler.
- Database pool, HTTP downstream latency, lock contention, GC/CPU.
- Số consumer thực sự active, thread pool, concurrent calls.
- Có đang dùng **manual ACK** nhưng quên ACK một nhánh exception không?
- Có bị retry nóng hoặc message poison khiến handler không thoát không?

Giải pháp có thể là sửa bottleneck, giảm prefetch quá cao, tăng consumer **sau khi downstream chịu được**, batching hợp lý hoặc tách workload. Đừng chỉ tăng prefetch để đẩy Ready xuống: bạn có thể chỉ đang chuyển backlog sang **Unacked**.

### 6.3. Ready = 0, Unacked cao

Đây là tình huống dễ gây hiểu nhầm nhất. Dashboard hiển thị Ready=0 khiến người vận hành nghĩ queue đã “hết việc”, trong khi Total vẫn có thể lớn.

Ví dụ:

```text
Ready    = 0
Unacked  = 5.000
Total    = 5.000
```

Nếu đã giao cho consumer với prefetch lớn, 5.000 delivery có thể nằm trong client buffers, đang chờ xử lý hoặc đang bị kẹt. Nếu consumer process chết sau đó, phần chưa ACK có thể quay lại Ready, làm xuất hiện một “đợt backlog mới” dù không có publish mới.

**Cần quan sát** ACK rate, processing latency, consumer health và redelivery; không chỉ Ready.

### 6.4. Ready = 0, Unacked = 0 nhưng nghiệp vụ vẫn thiếu event

Kiểm tra:

- Producer có **publisher confirms** và `mandatory returns` không?
- Exchange/routing key/binding có đúng? Event có thể **unroutable**.
- Message có bị TTL expire, queue max-length drop-head, NACK requeue=false, DLX hoặc `purge`?
- Có consumer dùng **AMQP auto-ack** rồi crash trước business commit?
- Có DLQ và alert không? Event nằm ở queue khác hay vhost khác?
- EventId có được ghi vào inbox/business DB không?

**Queue rỗng không đồng nghĩa toàn bộ nghiệp vụ thành công.** Đó chỉ là tình trạng ở queue đang đo.

## 7. Quan sát bằng RabbitMQ Management UI

Với `rabbitmq_management` plugin đã bật và tài khoản có quyền phù hợp, mở **Queues and Streams → chọn queue**. Tên tab có thể thay đổi theo phiên bản nhưng các số cốt lõi thường xuất hiện dưới **Messages**:

```text
Queue: orders.billing.q

Messages:
  Ready           2,700
  Unacknowledged    100
  Total           2,800

Consumers: 4
Consumer capacity: ...
Message rates: publish / deliver-get / ack ...
```

**Cách xem dashboard hiệu quả:** đặt biểu đồ Ready và Unacked cạnh nhau, cùng thời gian lấy mẫu, có thể thêm Total và rates. Khi Total tăng, biết nó tăng do **Ready** hay **Unacked** là bước đầu để phân loại sự cố.

### Những chỉ số nên xem ngay trên trang queue

| Chỉ số | Giá trị vận hành |
| --- | --- |
| `messages_ready` / Ready | Backlog đợi giao |
| `messages_unacknowledged` / Unacked | Delivery đang được giữ |
| `messages` / Total | Tổng tồn đọng phía queue |
| `consumers` | Có bao nhiêu consumer đang đăng ký |
| `consumer_capacity` | Gợi ý liệu queue có bị giới hạn bởi khả năng nhận delivery của consumers |
| Publish, deliver/get, ack rates | Ingress/egress/ACK tiến triển như thế nào |
| Redeliver rate | Dấu hiệu retry/requeue/reconnect |
| Queue type, leader/node, arguments, policy | Hành vi phụ thuộc classic/quorum/TTL/DLX/overflow |
| Memory, message bytes, node disk alarms | Rủi ro tài nguyên khi tồn đọng |

**Consumer capacity** (trước đây thường gọi consumer utilisation) là **gợi ý** về khả năng queue giao message ngay cho consumer. Nó có thể là 100% ngay cả khi queue **không có traffic**; không dùng một mình để kết luận consumers có đủ năng lực hoặc nghiệp vụ đang được xử lý nhanh.

### Đừng nhấn “Get messages” để kiểm tra production tùy tiện

Management UI cho phép lấy message từ queue, nhưng đó là **thao tác tiêu thụ**, không phải chỉ xem metric. Tùy cấu hình acknowledgement/requeue, thao tác này có thể làm thay đổi trạng thái/delivery và lộ payload nhạy cảm. Khi điều tra, ưu tiên metrics/read-only HTTP API; nếu buộc lấy message, dùng quy trình được phê duyệt.

## 8. Quan sát bằng rabbitmqctl

Lệnh chạy ở môi trường có RabbitMQ CLI và quyền truy cập node phù hợp:

```bash
# Trong vhost /, liệt kê ba số cho từng queue.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers

# Có thể xem thêm loại queue và số byte message nếu cần.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  message_bytes_ready message_bytes_unacknowledged
```

Ví dụ đầu ra minh họa:

```text
name                  messages_ready  messages_unacknowledged  messages  consumers
orders.billing.q       2700           100                      2800      4
orders.notifications.q 0              50                       50        1
orders.audit.q         0              0                        0         2
```

Lệnh `rabbitmqctl list_queues` đọc dữ liệu tại thời điểm truy vấn, không đảm bảo snapshot transaction đồng bộ tuyệt đối cho mọi queue trong cluster. Ở cluster lớn, hạn chế chạy quá thường xuyên và ưu tiên metrics pipeline phù hợp.

### Các trường số byte

- `message_bytes_ready`: tổng **body bytes** của những message đang ready.
- `message_bytes_unacknowledged`: tổng body bytes của delivery chưa ACK.
- `message_bytes`: tổng body bytes của message trong queue.

Những số này **không** gồm mọi metadata, index overhead, Raft replication hay lượng disk thực tế. 10.000 message nhỏ và 10.000 message lớn tạo áp lực tài nguyên khác nhau; monitor cả **count lẫn byte**, RAM/disk, và loại queue.

### RabbitMQ Java Client: queue.declare message_count không phải Total

Lời gọi `queueDeclarePassive(queue).getMessageCount()` hoặc `queue.declare-ok.message_count` theo AMQP 0-9-1 phản ánh **ready messages** trong queue, không phải Ready + Unacked. Tương tự, `basic.get-ok.message-count` là số message **ready còn lại** sau thao tác get; không phải số job đã ACK.

Đây là nguyên nhân phổ biến khiến script tự kiểm tra bằng AMQP báo “queue=0” nhưng Management UI vẫn hiển thị **Unacked > 0**.

## 9. Đọc metrics qua Management HTTP API

Ví dụ broker local lab bật Management UI ở cổng 15672, vhost `/`, queue `orders.billing.q`:

```bash
curl --fail --silent --show-error \
  -u "$RABBITMQ_MGMT_USER:$RABBITMQ_MGMT_PASSWORD" \
  'http://localhost:15672/api/queues/%2F/orders.billing.q'
```

Vhost `/` phải URL-encode thành `%2F`; queue name có ký tự đặc biệt cũng phải được encode. Chỉ ví dụ dùng HTTP trên lab, production ưu tiên HTTPS, token/credential an toàn và quyền read-only cho hệ thống monitoring.

Một response rút gọn:

```json
{
  "name": "orders.billing.q",
  "vhost": "/",
  "messages": 2800,
  "messages_ready": 2700,
  "messages_unacknowledged": 100,
  "consumers": 4
}
```

Trong thực tế, API còn chứa nhiều trường khác và có thể thiếu giá trị rate nếu stats collection chưa sẵn sàng. Cả tổng `/api/overview` lẫn `/api/queues` cũng có dữ liệu queue totals; cần phân biệt số **toàn hệ thống** với số **từng queue**. Một overview total không nói queue nào đang bị kẹt.

### Tránh lấy sample rồi đọc như một transaction

Giả sử exporter thu `messages_ready` lúc 09:00:00.000 và `messages_unacknowledged` lúc 09:00:00.500. Trong 500 ms đó có thể đã có hàng trăm deliveries/ACKs. Khi so sánh ở Grafana, chênh lệch nhỏ giữa tổng và phép cộng hai điểm có thể do **sampling lag/staleness**, không nhất thiết là broker đếm sai.

Để tính tốc độ, lấy nhiều mẫu trong khoảng thời gian hợp lý và dùng counter rates, không lấy snapshot ở hai lệnh thủ công rồi suy ngay một business failure.

## 10. Prometheus/Grafana: ba biểu đồ phải đi cùng nhau

RabbitMQ khuyến nghị dùng `rabbitmq_prometheus` plugin cho hệ thống quan sát thường xuyên, thay vì poll Management HTTP API quá dày. Plugin thường lắng nghe cổng **15692** trên từng RabbitMQ node (trừ khi đã cấu hình khác).

```bash
# Thực hiện trên node lab; trong cluster bật plugin phù hợp trên các node.
rabbitmq-plugins enable rabbitmq_prometheus

# Endpoint metrics tổng hợp (mặc định thường aggregated).
curl http://localhost:15692/metrics

# Metrics chi tiết theo queue, chọn đúng families để tránh output quá lớn.
curl 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'
```

### Tên metric chi tiết chính thức

Với endpoint `/metrics/detailed` và `queue_coarse_metrics`:

| Metric Prometheus | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Ready |
| `rabbitmq_detailed_queue_messages_unacked` | Unacknowledged |
| `rabbitmq_detailed_queue_messages` | Total = Ready + Unacked |

Chú ý tên Prometheus dùng **`unacked`**, còn RabbitMQ CLI/API thường dùng **`messages_unacknowledged`**. Không tự đổi tên metric khi viết PromQL.

Các truy vấn mẫu cho một queue:

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="orders.billing.q"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="orders.billing.q"
}
```

```promql
rabbitmq_detailed_queue_messages{
  vhost="/", queue="orders.billing.q"
}
```

Trên môi trường cluster, Prometheus cần scrape **các node phù hợp**; xem cách exporter gắn labels/ownership trước khi aggregate. Không được cộng bừa các series trùng một logical queue nếu pipeline scrape/replication khiến một gauge được export nhiều lần.

### Counter rate để hiểu throughput

Với endpoint detailed và family `queue_delivery_metrics`, metric counter:

```promql
# Tốc độ ACK delivery của queue trong 5 phút.
rate(rabbitmq_detailed_queue_messages_acked_total{
  vhost="/",queue="orders.billing.q"
}[5m])
```

```promql
# Tốc độ redelivery (delivery bị giao lại).
rate(rabbitmq_detailed_queue_messages_redelivered_total{
  vhost="/",queue="orders.billing.q"
}[5m])
```

Các counter thuộc **family khác** với `queue_coarse_metrics`, nên phải scrape cả `queue_delivery_metrics` nếu muốn dùng chúng. Đừng áp `rate()` trực tiếp lên Ready/Unacked/Total như một counter chỉ tăng: chúng là gauge **có thể tăng và giảm**. Muốn thấy trend backlog, có thể so sánh đầu-cuối cửa sổ, `delta()`/`deriv()` có chủ đích trên gauge và nhớ các giới hạn sampling.

### Dashboard tối thiểu đề xuất

```text
RabbitMQ / Queue: orders.billing.q

Hàng 1 — Queue depth
  [Ready]    [Unacked]    [Total]       [Consumers]

Hàng 2 — Rates
  [Queue ingress] [Deliver/get] [Ack] [Redeliver]

Hàng 3 — Health và latency
  [Consumer capacity] [Processing p95/p99] [Oldest pending age]

Hàng 4 — Safety
  [DLQ backlog] [Publisher confirms/returns] [Node disk/memory alarms]
```

Theo dõi queue theo `vhost`, `queue`, `queue type` và owner/team nhưng tránh nhãn chứa `messageId`/`eventId` trên metric — cardinality sẽ bùng nổ. Những ID này thuộc logs/traces (được kiểm soát quyền và retention), không phải Prometheus labels.

## 11. Consumer capacity, prefetch và khả năng tăng tải

RabbitMQ có metric **consumer capacity** (trước đây `consumer utilisation`) mô tả tỷ lệ thời gian queue có thể lập tức gửi delivery cho consumers. Khi dưới 100% trong bối cảnh có flow, queue có thể bị giới hạn bởi:

- Số consumer khả dụng.
- Thời gian consumer xử lý và ACK.
- Prefetch quá thấp khiến consumer chờ vòng round trip ACK.
- Broker/queue leader hoặc network path đang bị giới hạn.

**Nhưng:** consumer capacity thấp không tự động có nghĩa phải tăng concurrency; và capacity 100% không khẳng định ứng dụng đáp ứng SLO. Cần kết hợp ready backlog, ACK rate, latency, CPU, DB và network.

### Prefetch là giới hạn in-flight, không phải batch size nghiệp vụ

Ví dụ hai consumers, mỗi consumer prefetch=50:

```text
Ready = 3.000
Unacked = 100
Total = 3.100

Nếu ACK rate thấp, hai consumers đang giữ tối đa khoảng 100
delivery trước khi được giao thêm.
```

Giảm prefetch từ 50 xuống 10 có thể:

- Giảm lượng message đang giữ trên consumer và bộ nhớ phía client/broker.
- Làm Ready tăng tương ứng vì message ở lại queue chờ giao.
- Không tự làm **Total** tăng/giảm: việc chỉ chuyển giữa ready ↔ unacked không tạo message mới.
- Có thể giảm throughput nếu prefetch quá thấp so với latency xử lý/ACK.

Tăng prefetch có thể làm Ready giảm và Unacked tăng; nếu ACK rate không đổi, **không có tiến bộ về drain backlog**. Hãy điều chỉnh theo phép đo throughput/latency, không dựa trên hình thức biểu đồ Ready đẹp.

### Khi nào tăng số worker?

Chỉ tăng consumer replicas/concurrency khi:

1. Queue Ready tăng bền vững.
2. Consumer đang hoạt động và **có thể scale** (CPU hoặc I/O song song).
3. DB/API downstream còn năng lực; không tăng tải gây lỗi dây chuyền.
4. Không bị stuck ACK hoặc thread leak.
5. Event xử lý **idempotent**, có backpressure, retry/DLQ và giới hạn resource.

Với quorum queue, nếu queue leader hoặc disk/network Raft bottleneck, tăng worker cũng không luôn cải thiện throughput. Cần đo queue type, leader/member health và disk/memory alarms.

## 12. Java Client lab: quan sát Ready → Unacked → ACK → Requeue

Lab dùng RabbitMQ thật ở môi trường riêng; **không** publish/purge một queue production. Tạo queue độc lập (tên có UUID) rồi dùng **manual ACK**. Testcontainers có thể cấp broker tạm cho JUnit; ví dụ dưới dùng **Testcontainers Java 2.x**:

```xml
<!-- Thêm vào test dependencies của Maven project đã có JUnit Jupiter. -->
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
```

Sử dụng BOM Testcontainers 2.x tương thích với project và không trộn với module `org.testcontainers:rabbitmq` của Testcontainers 1.x. Với 2.x, class là `org.testcontainers.rabbitmq.RabbitMQContainer`; khi dùng 1.x phải sửa lại artifact/package.

### JUnit 5 test

```java
package com.example.rabbitmq.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class QueueDepthStatesTest {

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Test
    void readyAndUnackedAreDifferent() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(RABBIT.getHost());
        factory.setPort(RABBIT.getAmqpPort());
        factory.setUsername(RABBIT.getAdminUsername());
        factory.setPassword(RABBIT.getAdminPassword());

        String queue = "lab.obs." + UUID.randomUUID();

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {

            ch.queueDeclare(queue, true, false, false, null);
            try {
                ch.confirmSelect();

                for (int i = 1; i <= 4; i++) {
                    ch.basicPublish(
                            "", queue, true,
                            MessageProperties.PERSISTENT_TEXT_PLAIN,
                            ("E" + i).getBytes(StandardCharsets.UTF_8));
                }
                ch.waitForConfirmsOrDie(10_000);

                // Đếm theo queue.declare: chỉ Ready.
                assertEquals(4,
                        ch.queueDeclarePassive(queue).getMessageCount());

                // Nhận hai delivery nhưng chưa ACK.
                GetResponse first = ch.basicGet(queue, false);
                GetResponse second = ch.basicGet(queue, false);
                assertNotNull(first);
                assertNotNull(second);
                assertEquals(2, second.getMessageCount());

                // Quan sát trên Management UI/CLI lúc này:
                // Ready=2, Unacked=2, Total=4.

                ch.basicAck(
                        first.getEnvelope().getDeliveryTag(), false);
                // Ready=2, Unacked=1, Total=3.

                ch.basicNack(
                        second.getEnvelope().getDeliveryTag(),
                        false, true);
                // Ready=3, Unacked=0, Total=3
                // (sau khi broker đã xử lý NACK).
                assertEquals(3,
                        ch.queueDeclarePassive(queue).getMessageCount());
            }
            finally {
                // Queue chỉ thuộc test, tránh để lại tài nguyên.
                ch.queueDelete(queue);
            }
        }
    }
}
```

**Vì sao test đúng ý nghĩa?**

- `basicPublish` tới default exchange `""` với routing key bằng tên queue, tạo bốn message trên queue test.
- `confirmSelect` và `waitForConfirmsOrDie` dùng để xác nhận publisher; không nhầm confirm với consumer ACK.
- `basicGet(queue, false)` thực hiện delivery cần ACK, đưa message từ Ready sang Unacked.
- `GetResponse.getMessageCount()` và `queueDeclarePassive(...).getMessageCount()` thể hiện **ready**, không phải Total.
- `basicAck` khiến một delivery được loại khỏi queue; `basicNack(..., requeue=true)` đưa một delivery quay lại Ready.
- `queueDelete` trong `finally` chỉ dùng cho **queue test riêng**, tuyệt đối không áp lên queue production.

Các comment là kết quả lý thuyết sau khi broker xử lý từng thao tác; metrics UI/scrape có thể cập nhật trễ. Để **nhìn thấy** trạng thái trung gian, đặt breakpoint giữa các bước hoặc thêm probe **read-only** có deadline, không dùng `Thread.sleep` cố định làm bằng chứng đúng/sai.

### Thực hành đóng channel khi còn Unacked

Tạo test thứ hai:

1. Publish hai message vào queue test.
2. Dùng một channel lấy một message với `autoAck=false`, **không ACK**.
3. Đóng channel/connection đó.
4. Quan sát Unacked giảm, Ready tăng sau khi broker requeue.
5. Mở consumer mới, đọc lại event và kiểm tra redelivery, sau đó ACK bằng **delivery tag thuộc channel mới**.

Đừng dùng delivery tag như eventId nghiệp vụ; mỗi channel có namespace delivery tag riêng. Kết quả redelivery cần kiểm tra logic xử lý trùng theo eventId/unique constraint, không chỉ cờ `redelivered`.

## 13. Spring Boot: đo in-flight và xử lý ACK rõ ràng

Ví dụ Spring AMQP với **manual ACK**, hợp cho bài lab quan sát trạng thái. Với Spring Boot 3.x/4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Với Spring Boot 4.2+ và RabbitMQ AMQP 0-9-1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Không thêm cả hai starter chỉ vì nâng cấp nếu chúng đại diện cho nhánh/framework integration khác nhau; kiểm tra BOM và dependency tree.

### Listener với prefetch và ACK sau khi commit

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
```

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    private final BillingService service;

    public BillingConsumer(BillingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.billing.q",
            ackMode = "MANUAL")
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // processOnce: transaction/inbox theo eventId,
            // chỉ return khi nghiệp vụ đã commit thành công.
            service.processOnce(message.getBody());
        }
        catch (NonRetryableBillingException invalid) {
            // Chỉ dùng khi queue có DLX/quarantine phù hợp.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception temporary) {
            // NACK không requeue trực tiếp: giao retry cho DLX
            // hoặc retry topology có giới hạn.
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

`BillingService` và `NonRetryableBillingException` là các thành phần do ứng dụng triển khai. Đây là **minh họa ACK lifecycle**, không phải một project runnable độc lập. Production cần strategy phân loại lỗi, transaction/commit, retry với backoff, giới hạn attempts, DLX/DLQ và schema validation.

**Cảnh báo về metric:**

- Khi `processOnce` đang chạy hoặc chờ DB, message vẫn **Unacked**.
- Khi `basicAck` đến broker và được xử lý, Unacked và Total giảm.
- Nếu process chết sau khi database commit nhưng ACK chưa tới broker, message có thể quay lại Ready; xử lý lần hai phải idempotent.
- Nếu một exception bị bắt rồi listener return thành công trong ACK mode `AUTO`, Spring container có thể ACK dù nghiệp vụ thất bại. Không swallow lỗi rồi tưởng Unacked giảm là tín hiệu tốt.
- Với cấu hình mẫu `basicNack(..., requeue=false)`, message rời queue nguồn; nếu thiếu DLX phù hợp, message có thể bị mất. Thay vì retry nóng trong một queue, hãy thiết kế retry topology rõ ràng.

## 14. Trường hợp đặc biệt: quorum queue, TTL, DLX và giới hạn queue

### 14.1. Quorum queue không thay đổi công thức ba metric

Với queue AMQP dạng quorum, người vận hành vẫn cần đọc Ready, Unacked và Total. Nhưng quorum queue có **leader và replica members**; nếu mất leader hoặc không đủ majority, delivery/confirm có thể tạm ngừng. Đừng kết luận “consumer chậm” chỉ từ Ready cao nếu queue đang không có leader reachable.

Đọc thêm `rabbitmq-queues quorum_status`, node health, leader changes và publisher confirms. Khi leader failover, Unacked có thể chuyển về Ready và redelivery xảy ra; đó không nhất thiết là publish mới.

### 14.2. Queue max-length không nhất thiết giới hạn Total

Theo tài liệu RabbitMQ:

- Với **classic queue**, `max-length` chủ yếu tính message **ready**.
- Với **quorum queue**, giới hạn còn tính một số message delayed (bao gồm delayed retries) và message chờ at-least-once dead-lettering.
- **Unacknowledged** không tính vào giới hạn queue length theo cơ chế này.

Do đó một classic queue có `max-length=1000` vẫn có thể báo **Total lớn hơn 1000** nếu còn nhiều Unacked. Không nhầm `max-length` với giới hạn tuyệt đối tổng RAM/disk hoặc số message nghiệp vụ.

### 14.3. TTL hoặc overflow có thể làm Total giảm mà không có ACK

Giả sử Ready giảm từ 3.000 xuống 500, trong khi ACK rate ≈ 0. Nếu queue có `message-ttl`, `overflow=drop-head` hoặc dead-letter routing, phần giảm đó có thể do **expired/drop/DLX**, **không phải consumer xử lý thành công**.

Phải đối chiếu:

- `message-ttl`, `expires`, `max-length`, `overflow`.
- DLX/DLQ bindings và `x-death` reason.
- Publisher NACK/returns (ví dụ `reject-publish`).
- Event IDs còn pending trong outbox/inbox và logs nghiệp vụ.

Queue TTL (`expires`) có thể xóa **cả queue** khi không được sử dụng; việc queue biến mất không chứng minh workload đã hoàn thành.

### 14.4. Bytes và tài nguyên hệ thống

```text
Queue A: 100.000 message × 0,5 KiB  ≈ 50 MiB body
Queue B:  10.000 message × 100 KiB  ≈ 977 MiB body
```

Số count của B nhỏ hơn A nhưng body bytes lớn hơn nhiều. Chưa tính metadata, queue index, replication và overhead. Đặt alert theo **count và bytes**, memory/disk alarms, không chỉ Ready.

## 15. Thiết kế cảnh báo không gây nhiễu

Chỉ dùng threshold “Ready > 1000” cho mọi queue thường gây alert giả: queue high throughput có thể dao động bình thường, còn queue thanh toán chỉ chậm vài chục message đã vi phạm SLA.

### Ba lớp cảnh báo đề nghị

**Lớp 1 — Availability/routing:** consumer count bất thường, queue không tồn tại, publisher returns/NACK, quorum leader unavailable, connection failures.

**Lớp 2 — Backlog:** Ready tăng liên tục trong một cửa sổ, Total không drain, Unacked chạm mức dự kiến, consumer capacity xấu trong lúc có flow.

**Lớp 3 — Tác động nghiệp vụ:** oldest pending event age, tỷ lệ event vượt SLO, consumer processing p95/p99, DLQ tăng, outbox pending age.

Ví dụ bảng giả định cần hiệu chỉnh theo hệ thống:

| Dịch vụ | Cảnh báo ví dụ | Hành động đầu tiên |
| --- | --- | --- |
| Billing | Ready tăng liên tục 10 phút **và** oldest pending > 2 phút | Kiểm tra consumer/DB/prefetch, leader |
| Notifications | Unacked ổn định ở ngưỡng prefetch 5 phút | Kiểm tra API downstream, retry, handler stuck |
| Auditing | Total không giảm sau khi dừng ingress | Đo ACK rate, TTL/drop, consumer errors |
| Bất kỳ queue có dữ liệu bắt buộc | Ready/Total giảm nhưng không có ACK tương ứng | Kiểm tra DLX, expire, overflow, auto-ack |
| DLQ | Có message mới hoặc tăng quá ngưỡng đã thống nhất | Điều tra reason, event IDs, tránh replay mù |

Ngưỡng trên chỉ để minh họa; chọn dựa trên **business SLA, baseline traffic, message size, độ ưu tiên và thời gian khôi phục**. Nên dùng nhiều mẫu liên tiếp/hysteresis, tránh alert khi mới deploy consumer trong vài giây.

### Cảnh báo bằng PromQL — ví dụ

```promql
# Ready tồn đọng vượt 1000 trong phần lớn cửa sổ 10 phút:
avg_over_time(
  rabbitmq_detailed_queue_messages_ready{
    vhost="/",queue="orders.billing.q"
  }[10m]
) > 1000
```

```promql
# Unacked trung bình lớn hơn 80 trong 5 phút:
avg_over_time(
  rabbitmq_detailed_queue_messages_unacked{
    vhost="/",queue="orders.billing.q"
  }[5m]
) > 80
```

Hai ngưỡng không có ý nghĩa riêng nếu không biết số consumer và prefetch; hãy ghép với latency và trạng thái ứng dụng trong alert rule. Nếu một queue bị xóa hoặc series biến mất, phép so sánh không tự phát cảnh báo “queue missing” — cần kiểm tra **absence** và topology theo yêu cầu riêng.

## 16. Runbook phân tích backlog trên production

Khi nhận cảnh báo queue tồn đọng, theo thứ tự:

1. **Xác nhận queue/vhost/owner:** có nhầm queue của môi trường khác hoặc vhost khác không?
2. **Chụp ba gauge:** Ready, Unacked, Total, cùng timestamp và trend 5–30 phút.
3. **Kiểm tra consumers:** số active consumers, listener running, container errors, prefetch/concurrency.
4. **Đo rates:** ingress vào queue, deliver/get, ACK, redeliver; nhớ redelivery không phải business event mới.
5. **Đo latency:** p95 processing, DB/API/GC/thread pool; so sánh với SLA.
6. **Kiểm tra broker health:** queue type, leader/replica, disk/memory alarms, blocked connection, network partition.
7. **Kiểm tra loss paths:** publisher confirms/returns, TTL, max-length/overflow, DLX, DLQ, purge.
8. **Chọn can thiệp tối thiểu:** sửa consumer lỗi, ổn định DB, thêm worker có giới hạn, chỉnh prefetch theo đo đạc; không xóa queue hoặc purge để “đưa dashboard về 0”.
9. **Theo dõi sau sửa:** Ready trend giảm, ACK rate > ingress hiệu dụng, oldest age giảm, DLQ không tăng ngoài dự kiến.
10. **Đối soát event IDs:** bảo đảm nghiệp vụ xử lý đủ và idempotent, không kết luận chỉ từ Total trở về 0.

### Không thực hiện các thao tác phá dữ liệu

Các lệnh `purge_queue`, `delete_queue`, đổi TTL xuống rất ngắn hoặc set `overflow=drop-head` có thể làm số Ready/Total giảm nhanh, **nhưng đó là loại message**, không phải giải quyết backlog theo nghiệp vụ. Nếu buộc có data loss theo quyết định sản phẩm, phải có phê duyệt, backup/outbox và runbook rõ ràng.

## 17. Bài thực hành

**Bài 1 — Xác định ba trạng thái.** Với Ready=750, Unacked=50, tính Total. Giải thích vì sao không nói “800 message chưa có consumer nào nhận”.

**Bài 2 — Manual ACK.** Publish 10 message vào queue test, `basicGet(..., false)` hai message, so sánh UI và `rabbitmqctl` trước/sau khi ACK một message.

**Bài 3 — Requeue.** Tạo 5 Unacked, đóng channel nhận, quan sát Unacked giảm/Ready tăng sau recovery. Xác nhận Total không tăng chỉ vì redelivery.

**Bài 4 — AutoAck.** Dùng consumer `autoAck=true` trên queue test, cố ý dừng xử lý sau delivery và xem Unacked vẫn gần 0. Nêu rủi ro mất xử lý.

**Bài 5 — Prefetch.** Một consumer `prefetch=5`, handler giữ ACK tạm thời. Publish 100 message, dự đoán Ready/Unacked; tăng prefetch lên 20 và quan sát liệu **ACK rate** có đổi không.

**Bài 6 — Consumer downtime.** Dừng listener Spring Boot, publish thêm 100 message, quan sát Ready tăng; start lại và đo backlog drain theo thời gian.

**Bài 7 — Dead-letter.** NACK `requeue=false` với DLX hợp lệ; xem Total nguồn giảm trong khi DLQ tăng. Giải thích vì sao tổng message **toàn broker** khác queue nguồn.

**Bài 8 — Queue max-length.** Đặt `max-length=10` trên queue lab, chọn overflow `drop-head` hoặc `reject-publish`. Phân biệt queue depth giảm do drop và do ACK.

**Bài 9 — Management API.** Gọi `GET /api/queues/%2F/{queue}`, trích `messages`, `messages_ready`, `messages_unacknowledged`, `consumers`; xác minh quan hệ tổng ở một snapshot.

**Bài 10 — Prometheus.** Bật plugin lab, scrape `/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics`, vẽ ba gauge cùng ACK/redelivery rates.

**Bài 11 — Kế hoạch cảnh báo.** Với queue thanh toán và queue analytics, chọn hai bộ threshold khác nhau theo latency SLO và backlog growth; không dùng cùng ngưỡng số lượng.

**Bài 12 — Đối soát nghiệp vụ.** Tạo ca Ready=0, Unacked=0 nhưng có event không được route vào queue; dùng mandatory returns/publisher confirms và event ID để tìm gap.

### Ma trận kiểm chứng cuối bài

| Tác động | Ready | Unacked | Total | Cần quan sát thêm |
| --- | --- | --- | --- | --- |
| Publish được route vào queue chưa có consumer | Tăng | Giữ nguyên | Tăng | Publisher confirm, routing |
| Deliver manual ACK chưa ACK | Giảm | Tăng | Giữ nguyên | Consumer, prefetch |
| ACK thành công | Giữ nguyên hoặc tiếp tục dispatch | Giảm | Giảm | Business commit |
| NACK requeue=true | Tăng (sau requeue) | Giảm | Giữ nguyên | Redeliver rate |
| Channel đóng với unacked | Tăng sau broker phát hiện lỗi | Giảm | Thường giữ nguyên | Heartbeats/reconnect |
| NACK requeue=false + DLX | Nguồn không nhận lại | Giảm | Nguồn giảm | DLQ, x-death |
| TTL expire ở queue nguồn | Giảm | Thường không đổi | Giảm | DLQ/expire |
| AMQP autoAck delivery | Giảm | Không giữ in-flight | Giảm | Application completion |

## 18. Checklist vận hành

- [ ] Hiểu chính xác `Total = Ready + Unacknowledged` của **cùng queue**.
- [ ] Phân biệt Ready backlog với Unacked in-flight, không gọi Total là “chưa nhận”.
- [ ] Không nhầm queue.declare `message_count` với Total từ Management API.
- [ ] Khi Ready=0 không vội kết luận xử lý xong; kiểm tra Unacked, DLQ, publisher returns.
- [ ] Có consumer count, prefetch, concurrency, processing latency và ACK/redelivery rates.
- [ ] Monitor cả message count, byte size, memory/disk alarms và queue type.
- [ ] Queue quan trọng có publisher confirms/returns, consumer ACK và idempotency.
- [ ] Cảnh báo theo xu hướng, SLA age/latency, không chỉ threshold cố định.
- [ ] Quorum queue có giám sát leader/member availability và replication state.
- [ ] Biết được nào là TTL expire/drop/dead-letter khiến Total giảm mà không do ACK.
- [ ] Dashboard phân biệt `rabbitmq_detailed_queue_messages_unacked` với tên CLI `messages_unacknowledged`.
- [ ] Sử dụng Prometheus scrape phù hợp, không gọi HTTP API quá thường xuyên gây tải cao.
- [ ] Khi xử lý sự cố có runbook, không purge/delete queue chỉ để giải quyết dashboard.
- [ ] Kết thúc sự cố bằng đối soát event IDs và business outcomes, không chỉ Total=0.

## Câu hỏi tự kiểm tra

1. Nếu Ready=800, Unacked=200, Total bằng bao nhiêu và 200 Unacked cho biết điều gì?
2. Một consumer `basic.get(autoAck=false)` lấy 3 message mà chưa ACK; Ready, Unacked, Total chuyển thế nào?
3. `queue.declare-ok.message_count` phản ánh Ready hay Total?
4. Vì sao Ready=0 vẫn có thể còn 5.000 message chưa hoàn tất nghiệp vụ?
5. Khi một consumer giữ 10 Unacked rồi mất connection, vì sao Ready có thể tăng dù producer không publish gì mới?
6. AMQP `autoAck=true` khác gì Spring `acknowledge-mode=auto`?
7. Tại sao tăng prefetch có thể làm biểu đồ Ready đẹp hơn nhưng không cải thiện ACK throughput?
8. Nếu publisher dùng fanout exchange, có thể cộng depth hai queue để tính số **eventId duy nhất** không?
9. Vì sao Total có thể giảm khi ACK rate=0?
10. Trong RabbitMQ Prometheus detailed metrics, tên gauge Unacked có phải `messages_unacknowledged` không?
11. Vì sao gauge Ready không dùng `rate()` như một cumulative counter?
12. Nếu Ready tăng 1.500 trong 300 giây, tốc độ tăng trung bình bao nhiêu message/s?
13. Nếu backlog 12.000, ACK throughput 80/s và incoming 50/s ổn định, ước lượng drain time bao lâu?
14. Một queue có 10 Ready nhưng oldest pending 45 phút có thể vi phạm SLA dù depth nhỏ không?
15. Vì sao cần kiểm tra `x-death` và DLQ khi queue nguồn giảm nhanh?
16. Điều gì khác nhau về queue max-length đối với Ready và Total?
17. Những dữ liệu nào ngoài RabbitMQ queue metrics cần đối soát để chắc chắn business event đã xử lý đủ?

## Tài liệu tham khảo

- [RabbitMQ — Monitoring: Queue Metrics, Ready, Unacknowledged, Total](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — RabbitMQ CLI: list_queues, messages_ready, messages_unacknowledged, messages](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Queues: Message States và Queue Length](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Queue Length Limits and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Asynchronous Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
