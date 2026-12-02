# Stream lưu nhật ký nối tiếp khác queue truyền thống như thế nào?

RabbitMQ thường được giới thiệu bằng mô hình **producer → exchange → queue → consumer**: message được đưa vào queue, một consumer nhận và xử lý, sau đó ACK để broker có thể loại message đó khỏi queue. Mô hình này đặc biệt phù hợp với các **công việc cần phân phối để thực hiện** như xử lý đơn hàng, gửi lệnh thanh toán, retry tác vụ và điều phối workers.

Nhưng có những câu hỏi mà queue truyền thống không giải quyết thuận tiện: *“Một sự kiện đã được xử lý sáng nay có thể được đọc lại chiều nay để xây báo cáo mới không?”*, *“Mười hệ thống độc lập có thể cùng đọc toàn bộ lịch sử mà không cần mười bản sao queue không?”*, hoặc *“Khi một consumer bị lỗi hai ngày, làm sao đọc tiếp từ vị trí trước đó trong nhật ký?”*. RabbitMQ **Streams** được thiết kế cho những nhu cầu như vậy.

**Stream là một nhật ký ghi nối tiếp (append-only log), bền vững và được sao chép.** Producer **thêm** records vào cuối log; mỗi record có một **offset** biểu diễn vị trí trong stream; các consumers có thể đọc cùng records **nhiều lần**, chọn điểm bắt đầu độc lập, và việc đọc/ACK **không xóa record**. Dữ liệu được giữ cho tới khi **retention** theo thời gian/dung lượng loại bỏ các segments cũ, hoặc operator xóa stream.

Bài thuộc chương **Streams** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, bao quát nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, acknowledgements, retry, dead-lettering, quorum queue, flow control, bảo mật và cluster. Trọng tâm trực tiếp là **khác biệt giữa một stream lưu nhật ký nối tiếp và một queue truyền thống**, không phải hướng dẫn thay thế mọi queue trong hệ thống bằng stream.

> **Quy tắc nhớ:** **Queue truyền thống** trả lời “ai sẽ thực hiện công việc này?”. **Stream** trả lời “những sự kiện nào đã được ghi, và mỗi nhóm đọc đang ở đâu?”. Queue thường tiến về **rỗng** khi công việc hoàn thành; stream thường giữ một **cửa sổ lịch sử** để nhiều nhóm đọc lại.

## 1. Mục tiêu học tập và phạm vi

Sau bài này, người đọc có thể:

1. Vẽ được đường đi producer/consumer cho **classic hoặc quorum work queue** và **RabbitMQ stream**.
2. Giải thích **append-only**, offset, không xóa khi consume, replay và retention.
3. Phân biệt **delivery tag/consumer ACK** trong queue với **offset/credit và cursor** trong stream.
4. Giải thích tại sao nhiều subscribers có thể đọc **cùng dữ liệu** mà không tranh nhau một work item.
5. So sánh **classic queue, quorum queue và stream** về độ bền, replay, fan-out, ACK, giới hạn lưu trữ, DLX/TTL và tác dụng phụ.
6. Khai báo và đọc một stream qua **AMQP 0-9-1 Java client**; trải nghiệm **native RabbitMQ Stream Java client** với protocol riêng.
7. Chọn `first`, `next`, `last`, offset cụ thể hoặc timestamp một cách có chủ đích.
8. Đặt retention theo **dung lượng/thời gian/segment**, nhận diện trường hợp consumer tụt xa và mất cửa sổ replay.
9. Thiết kế offset checkpoint **sau business commit**, xử lý replay/idempotency và cách tránh xử lý sai thứ tự.
10. Giám sát disk, replica health, consumer lag, producer confirms và lập kế hoạch dùng stream hoặc queue đúng mục tiêu.

**Phạm vi version:** RabbitMQ Streams xuất hiện từ RabbitMQ 3.9; super streams và một số cơ chế quản lý subscriber có điều kiện phiên bản. Tài liệu chính thức hiện hành có thể bổ sung các protocol, feature flags và công cụ mới. Các code samples nêu rõ lúc nào là AMQP 0-9-1 và lúc nào là **native stream protocol**, tránh coi mọi tính năng như broker-side offset tracking hoặc producer dedup đều có trên hai đường kết nối.

## 2. Hai mô hình tư duy: hàng đợi công việc và nhật ký sự kiện

### 2.1. Queue truyền thống: mỗi message là một công việc cần hoàn tất

```mermaid
flowchart LR
    P["Producer<br/>CreateOrder command"] --> EX["Exchange"]
    EX --> Q["orders.work queue<br/>M1 M2 M3 M4"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 -->|"ACK M1"| REMOVE["Broker loại M1<br/>sau completion"]
    W2 -->|"ACK M2"| REMOVE
```

Một queue có hai competing consumers W1/W2 thường **phân công** deliveries giữa workers. Mỗi work message được một consumer nhận tại một thời điểm trong luồng giao bình thường; nếu consumer không ACK hoặc connection chết, message có thể **được giao lại**. Khi ACK hợp lệ, message **không còn là record có thể mở lại từ queue**.

**Lưu ý:** một message trong queue có thể được redeliver do retry/failure, nên “mỗi message chỉ xử lý đúng một lần” **không phải** bảo đảm mặc định. Điểm phân biệt là **ACK xóa/hoàn tất work item**, khác với việc lưu trữ lịch sử có thể đọc lại theo vị trí.

### 2.2. Stream: ghi một lần, nhiều consumer đọc độc lập

```mermaid
flowchart TB
    P["Order Event Producer"] --> LOG["orders.events.stream<br/>append-only log"]
    LOG --> A["offset 100<br/>OrderCreated"]
    LOG --> B["offset 101<br/>OrderPaid"]
    LOG --> C["offset 102<br/>OrderShipped"]
    A --> BILL["Billing reader<br/>cursor 100"]
    B --> BILL
    A --> AUD["Audit reader<br/>cursor 102"]
    B --> AUD
    C --> AUD
    C --> PROJ["Reporting reader<br/>cursor 100 → replay"]
```

Sơ đồ mô tả **các nhóm đọc độc lập**, không phải cơ chế đặt cursor mặc định của client. Billing có thể đã xử lý offset 100, Audit tới 102, trong khi Reporting vừa triển khai muốn đọc lại từ offset đầu còn được retention giữ. **Việc Billing đọc/commit không xóa offsets 100–102** và cũng không “đánh dấu đã đọc” cho Audit.

### 2.3. Bốn khác biệt trực giác

| Câu hỏi | Classic/quorum work queue | Stream |
| --- | --- | --- |
| Một consumer hoàn tất message thì sao? | ACK làm queue có thể loại message | Record vẫn được giữ cho tới retention |
| Consumer mới đến có xem lịch sử đã ACK không? | Không, nếu chỉ có queue đó | Có, trong cửa sổ retention và offset hợp lệ |
| Hai workers trên cùng nguồn xử lý thế nào? | Thường **chia work** | Có thể **đọc cùng dữ liệu** với offsets riêng |
| Khi backlog lớn kéo dài? | Work queue thường tối ưu cho việc được drain | Stream tối ưu giữ/log và đọc backlog lớn |

**Hai mô hình không loại trừ nhau:** một service có thể **phát events vào stream** để lưu lịch sử/fan-out, đồng thời **gửi commands vào quorum queue** cho workers xử lý hữu hạn, DLQ/retry và ACK theo work semantics.

## 3. Append-only log: chỉ thêm ở cuối, không sửa từng record

Một stream nhận chuỗi events:

```text
RabbitMQ stream: orders.audit

               append
                 ↓
offset:    250       251        252         253         254
record:    CREATED   PAID       PACKED      SHIPPED     REFUNDED
           └───────────────────────────────────────────────┘
                      lịch sử còn trong retention
```

- Producer **append** record mới; broker gán **offset** là vị trí của record trong stream.
- Offset là vị trí theo **một stream hoặc một partition stream**, không phải global ID mọi streams trên cluster.
- Record cũ không bị cập nhật “in place” vì một consumer xử lý xong. Nếu nghiệp vụ thay đổi, producer ghi **event mới**.
- Stream chứa **event history** được giữ trong giới hạn retention, không phải một bảng database cho phép `UPDATE WHERE eventId=...`.
- Record có thể được giao lại nhiều lần do replay hoặc consumer recovery, nên side effects phải **idempotent**.

### 3.1. Offset không phải event ID

| Trường | Ví dụ | Phạm vi/ý nghĩa |
| --- | --- | --- |
| Stream offset | `252` | Vị trí record trong **stream** |
| `eventId` | `evt-paid-42` | Định danh domain event để dedup/replay |
| Business operation ID | `paymentRequestId=pay-7` | Một hành động không được nhân đôi |
| AMQP consumer delivery tag | `17` | Delivery acknowledgement trên **channel** |
| Publisher confirmation sequence | `1042` | Số thứ tự publish trên **publishing channel** |
| Native stream producer publishing ID | `90015` | Publishing sequence của **named producer** nếu dùng stream-protocol dedup |
| Consumer group / subscription name | `reporting-v2` | Scope của tiến độ đọc/checkpoint |

**Không hoán đổi:** `deliveryTag` không phải offset; `eventId` không phải offset; native producer `publishing ID` không phải vị trí record. Một event có thể nằm ở offset 252 trong stream A và offset 900 trong stream B, hoặc xuất hiện hai lần do publisher retry.

### 3.2. Nhật ký sự kiện không tự là event sourcing đúng chuẩn

Một stream cung cấp **lưu trữ và replay**, nhưng event sourcing đòi hỏi thêm: domain event schema, version/ordering, snapshot, transaction boundary, retention/backup phù hợp thời hạn tái dựng, idempotency, historical migrations và business invariants. Nếu retention xóa record đầu, không thể tự dựng lại toàn bộ trạng thái từ stream đó nữa. **Stream không đồng nghĩa event store vĩnh viễn.**

## 4. Consume destructive so với consume non-destructive

### 4.1. Queue có vòng đời message theo consumer ACK

```text
Publish M1 → QUEUE READY
Deliver M1 → UNACKNOWLEDGED
Consumer COMMIT & basicAck(M1)
Broker hoàn tất/xóa M1 khỏi queue
```

Nếu consumer chết lúc M1 đang unacked, broker thường có thể redeliver. Trong queue, message có thể còn được tác động bởi TTL, max-length, dead-lettering, delivery-limit hoặc delete/purge.

### 4.2. Stream không xóa record vì ACK

```text
Append event E1(offset=100) → stream log
Reader Billing reads 100    → log vẫn giữ 100
Reader Billing acknowledges/commits progress
Reader Audit reads 100      → log vẫn giữ 100
Reader Rebuild reads 100    → log vẫn giữ 100
Retention removes old segment later → 100 có thể không còn
```

**Với AMQP 0-9-1 consumer trên stream**, vẫn cần `basicQos`/`basicAck` để điều tiết luồng và thỏa hợp đồng tiêu thụ stream: acknowledgements đóng vai trò **credit/flow-control**, không phải lệnh xóa log record. **Với native stream client**, tiến độ đọc thường được quản lý bằng **offset tracking/checkpoint** (broker-side hoặc application store), không dùng AMQP delivery tag để xóa event.

### 4.3. ACK và offset checkpoint là hai quyết định khác nhau

Giả sử một handler đọc offset 500 và ghi invoice:

```text
Read offset 500
  ↓
DB transaction apply invoice
  ↓
COMMIT
  ↓
Persist checkpoint 500 (hoặc committed-next = 501 theo contract)
```

Nếu process chết **sau DB commit trước checkpoint**, khi restart có thể đọc lại 500 → duplicate delivery **được xử lý bằng idempotency**. Nếu checkpoint trước DB commit rồi process chết, reader có thể **bỏ qua** 500 dù invoice chưa được tạo. Vì vậy định nghĩa **checkpoint chỉ sau business commit**, hoặc ghi business effect + checkpoint trong **cùng database transaction** nếu offset store nằm cùng database.

## 5. Bảng so sánh Classic Queue, Quorum Queue và RabbitMQ Stream

| Thuộc tính | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Mục tiêu thường gặp | Work items, RPC, routing | Work items cần replication/HA | Log sự kiện, replay, fan-out lớn, backlog |
| Mô hình lưu trữ | Queue, message rời đi sau hoàn tất | Queue replicated, message rời đi sau hoàn tất | Immutable **append-only log** |
| Consumer làm mất record khỏi nguồn? | ACK có thể xóa | ACK có thể xóa | **Không**; retention quyết định |
| Consumer mới đọc lại history đã xử lý? | Không | Không | **Có** trong retention window |
| Cùng queue nhiều consumers | Competing consumers chia deliveries | Competing consumers chia deliveries (có SAC nếu cấu hình) | Mỗi subscription có thể có offset riêng; native stream có các cơ chế nhóm đọc |
| Storage bền vững | Tùy queue/flags/persistence | Always durable, replicated | Always durable, replicated |
| Sao chép giữa nodes | Không tự replicate như quorum | Raft/quorum | Stream replication/quorum leader/followers |
| Replay lịch sử | Cần giữ ở nguồn khác/re-publish | Cần giữ ở nguồn khác/re-publish | Chọn offset/time trong retained log |
| TTL per-message | Có | Có theo queue semantics | **Không** theo cơ chế TTL queue; dùng retention |
| Dead-letter exchange | Có | Có | **Không** trên stream |
| Message priority | Có với priority classic | Không theo cơ chế classic priority | Không |
| Delivery-limit/poison-message | Theo queue type/policy | Có safeguards của quorum | Không có queue-style poison DLQ |
| Consumer ACK nghĩa là | Hoàn tất delivery, queue có thể xóa | Hoàn tất delivery, queue có thể xóa | Credit/progress, không xóa record |
| Thêm người đọc độc lập | Thường tạo queue/subscription riêng | Thường tạo queue/subscription riêng | Có thể tạo nhiều readers cùng stream |
| Backlog hàng triệu records | Có nhưng là hàng đợi cần drain | Có với tradeoffs | Được thiết kế cho retained backlog lớn |
| Retention age/bytes theo segment | Không theo stream segment retention | Không theo stream segment retention | **Có**, `max-age`/`max-length-bytes` |
| Streams native producer dedup | Không | Không | Có **khi dùng stream protocol, named producer và publishing ID** |
| Phù hợp tác vụ phải retry/DLQ từng item | Tốt | Tốt | Cần ứng dụng tự thiết kế side channel/retry state |

**Chú ý:** bảng tóm tắt semantics chính của RabbitMQ, không phải bảng đầy đủ mọi version/plugin. Streams có thể được thao tác qua AMQP 0-9-1 và các protocol khác; một số tính năng chuyên biệt **chỉ khả dụng với native RabbitMQ Stream protocol**.

## 6. Fan-out: nhiều consumer cùng đọc một bản log

Ví dụ event `OrderPaid(evt-42)` cần cho Billing, Audit, Analytics, Fraud Detection và Marketing.

### 6.1. Fan-out bằng queues truyền thống

```mermaid
flowchart LR
    P["Order Service"] --> EX["orders.events exchange"]
    EX --> Q1["billing.queue"]
    EX --> Q2["audit.queue"]
    EX --> Q3["analytics.queue"]
    EX --> Q4["fraud.queue"]
    Q1 --> B["Billing"]
    Q2 --> A["Audit"]
    Q3 --> D["Analytics"]
    Q4 --> F["Fraud"]
```

Mỗi queue có **bản sao logic của event** và backlog/retention/lifecycle riêng. Đây là kiến trúc hoàn toàn hợp lệ, nhất là khi các nhóm cần **retry, DLQ, max-length** và work semantics riêng. Nhưng với hàng chục/ hàng trăm subscribers và lượng lớn retained history, chi phí nhiều queue/replicas có thể tăng.

### 6.2. Fan-out bằng một stream

```mermaid
flowchart TB
    P["Order Service"] --> LOG["orders.events.stream<br/>persist + replicate once"]
    LOG --> B["Billing reader<br/>offset 150"]
    LOG --> A["Audit reader<br/>offset 300"]
    LOG --> D["Analytics reader<br/>offset 220"]
    LOG --> F["Fraud reader<br/>offset 290"]
    LOG --> R["New reader v2<br/>replay from offset 100"]
```

Các readers sử dụng **cùng log**; Billing chậm không bắt Audit phải chờ, miễn backlog của Billing còn trong retention. Cùng một event có thể được **đọc và xử lý riêng** trong mỗi nhóm. Vì vậy unique marker phải được scope theo `(consumerGroup, eventId)` hoặc `(projectionName, stream, offset)` phù hợp, không dùng một global `processed(eventId)` khiến Analytics chặn Billing.

### 6.3. Một stream không có nghĩa mọi read patterns đều miễn phí

Mỗi consumer vẫn tốn network, disk reads, CPU, memory/page cache và offset tracking. Nếu có một nghìn readers đọc lại hàng tháng lịch sử cùng lúc, disk và network có thể bị nghẽn. Streams giảm nhu cầu nhân bản toàn bộ storage cho mỗi queue fan-out, **không biến lượt đọc thành miễn phí**.

### 6.4. Khi dùng nhiều queue vẫn đúng hơn

Nếu các nhóm xử lý các **commands độc lập** và mỗi command cần **retry sau delay, DLQ/quarantine, priority hoặc work-stealing**, tạo quorum/classic queues cho từng nhóm có thể **đơn giản và đúng semantics hơn**. Streams không có queue-style DLX/TTL/priority; muốn tính năng tương tự cần tầng ứng dụng hoặc đưa công việc vào một queue thứ cấp.

## 7. Offset: địa chỉ đọc của một consumer trong nhật ký

Giả sử stream có record offsets 1.000–1.099 đang còn trong retention. Consumer `audit-v1` đang xử lý offset 1.099, `billing-v1` ở 1.050, consumer `report-v2` mới bắt đầu muốn đọc lại từ 1.000.

```text
offsets currently retained:
  1000 ─ 1001 ─ 1002 ─ ... ─ 1050 ─ ... ─ 1099
   ▲                           ▲             ▲
   |                           |             |
report-v2                   billing-v1     audit-v1

Mỗi consumer có một vị trí đọc/checkpoint riêng.
```

Một offset là **vị trí trong một stream cụ thể**. Từ đó không suy được `eventId`, `orderId`, consumer delivery tag hoặc status xử lý. Nếu dùng super stream có nhiều partitions, mỗi partition có log/offset riêng; **không có một offset tuyệt đối duy nhất đại diện cho toàn bộ partitions**.

### 7.1. Chọn điểm bắt đầu đọc (AMQP 0-9-1)

RabbitMQ dùng consumer argument `x-stream-offset`. Những giá trị chính:

| Giá trị | Ý nghĩa | Cảnh giác |
| --- | --- | --- |
| `"first"` | Đọc từ record đầu **còn giữ** trong stream | Không thể phục hồi record đã bị retention xóa |
| `"next"` | Đọc từ record được append **sau khi consumer attach** | **Không** đọc lại backlog lịch sử |
| Không khai báo argument | Mặc định giống `"next"` | Dễ tưởng subscriber mới sẽ thấy dữ liệu đã tồn tại |
| `"last"` | Bắt đầu từ **chunk ghi gần cuối**, có thể gồm nhiều records | **Không tương đương** “chính xác một record cuối cùng” |
| Offset số, ví dụ `5000` | Attach tại một offset cụ thể | Nếu ngoài vùng hiện có, RabbitMQ clamp về đầu/cuối khả dụng |
| `Date` timestamp | Tìm vị trí theo **thời điểm nhận tại broker** | AMQP 0-9-1 dùng độ chính xác giây, chunk boundary có thể nhận records sớm hơn |
| Relative interval, ví dụ `"1h"` | Attach từ khoảng thời gian tương đối gần đây | Phụ thuộc clock/broker arrival và retention window |

**Dễ sai nhất:** `last` nghĩa **chunk cuối**, không phải record cuối; `next` là **chỉ các records mới**, không phải “đọc record tiếp theo sau checkpoint cũ” trừ khi ứng dụng tự quản lý vị trí tiếp theo.

### 7.2. Chọn offset không tạo state hoàn tất cho consumer

Hai lần chạy:

```text
Lần 1:
  subscriber.offset(first) → xử lý 0..900, không lưu checkpoint

Lần 2:
  subscriber.offset(first) → lại xử lý 0..900...
```

Nếu muốn resume từ vị trí đã xử lý, cần **lưu checkpoint** ở nơi bền vững, hoặc bật **broker-provided offset tracking** qua native Stream client với consumer name ổn định. Chỉ dùng argument `first` rồi process restart **không tự nhớ** vị trí của lần chạy trước.

### 7.3. Offset được ghi khi append, không phải khi được đọc

Nếu B đã append tới offset 900, A mới đọc offset 500, **đọc/ACK không làm offset 500 biến thành 901**. Với truyền thống queue, delivery tags tăng theo channel/lần giao, không mang vị trí cố định trong nhật ký. Đây là lý do stream thích hợp cho **replay** và **rebuild projections**.

## 8. Retention: một stream không giữ lịch sử vô hạn

Append-only nếu không có giới hạn sẽ làm disk đầy. RabbitMQ Streams hỗ trợ retention theo:

- **Thời gian** `max-age`: ví dụ `7D` (7 ngày), `24h`, `30m`.
- **Dung lượng** `max-length-bytes`: ví dụ `5_000_000_000` bytes.
- Có thể kết hợp cả hai, dùng queue arguments khi khai báo hoặc policies. **Policy có ưu tiên hơn khai báo** cho thuộc tính retention mà nó áp dụng.

Trong AMQP 0-9-1, các queue arguments liên quan bao gồm:

```text
x-queue-type = stream
x-max-age = 7D
x-max-length-bytes = 5000000000
x-stream-max-segment-size-bytes = 100000000
```

### 8.1. Xóa theo segment, không nhất thiết đúng tới từng record

Stream lưu log thành **segments/chunks** để làm I/O hiệu quả. Retention loại **các segments cũ** theo age/size, không đi qua từng event gọi `basicAck` rồi xóa:

```text
Segment A          Segment B          Segment C
offset 0..999      1000..1999         2000..2499
[oldest]           [middle]           [newest]

Retention size/age reached → có thể xóa A theo segment policy.
Offset 0..999 không còn replay được.
```

Nhờ đặc điểm segment-based, số bytes và tuổi record thực tế có thể **không trùng chính xác** giá trị cấu hình. RabbitMQ giữ tối thiểu một segment khi nó còn dữ liệu theo semantics stream. Đừng giả định thời điểm đủ 7×24 giờ là **ngay lập tức và chính xác đến từng giây** mọi record cũ đã biến mất.

### 8.2. Retention không chờ consumer chậm

Một trường hợp nguy hiểm:

```text
09:00   Consumer Billing checkpoint offset=1000.
09:10   Billing tắt do lỗi.
Ngày 7  Stream retention dọn segment chứa offset 1001..7000.
Ngày 8  Billing khởi động lại và muốn đọc 1001.
        Nhưng earliest available offset đã lên 7001.
```

**Không thể yêu cầu RabbitMQ trả record đã bị retention xóa.** Một reader chậm không tự “khóa” retention để giữ dữ liệu cho mình. Ứng dụng phải phát hiện **retention gap** và chọn giải pháp nghiệp vụ: replay từ event archive khác, snapshot/batch repair, hoặc explicit fail/manual reconciliation. Không im lặng nhảy tới earliest offset rồi coi mọi việc đã xử lý.

### 8.3. Cửa sổ replay phải gắn với SLO

Ví dụ một consumer báo cáo cần chịu ngừng hoạt động **72 giờ** và cho phép catch-up **24 giờ**, trong khi producer liên tục append nhiều dữ liệu:

- Retention theo age nên lớn hơn **downtime + catch-up + biên dự phòng**.
- Retention theo **bytes** phải đủ cho throughput × message size × window, tính **replication/disk overhead** và peak rates.
- Nếu đồng thời đặt `max-age=7D` và `max-length-bytes=1GiB`, workload lớn có thể **chạm giới hạn dung lượng sớm hơn 7 ngày**.
- Khi stream chứa dữ liệu cần lưu nhiều năm, đừng coi retention broker là backup archive: cân nhắc object storage, data lake, database history hoặc backup/DR riêng.

### 8.4. Ví dụ ước lượng dung lượng sơ bộ

Nếu \(r\) là messages/giây, \(s\) là average encoded bytes/message, \(T\) là giây lưu lịch sử:

\[
\mathrm{logicalBytes} \approx r \times s \times T
\]

Ví dụ minh họa \(r=200\), \(s=1\,000\) bytes, \(T=86\,400\) (1 ngày):

\[
200 \times 1\,000 \times 86\,400 = 17.28\,\mathrm{GB}
\]

Con số là **logical payload estimate**, chưa gồm metadata/chunks/index/storage format, replicas, WAL, free space, segment overhead hoặc bursts. Một stream 3 replicas có thể cần xấp xỉ vài lần dung lượng logical, tùy nén/batching, file system và replication architecture. Phải benchmark và có disk-watermark alarm thật.

### 8.5. Không dùng message TTL như một bản sao của retention

RabbitMQ Streams không hỗ trợ **per-message TTL, DLX và priority queues** như classic/quorum queues. Cấu hình `x-max-age` là **stream retention** dùng để dọn dữ liệu cũ, **không** là delay queue, không tự đưa message hết hạn sang DLQ để retry từng công việc.

## 9. Replication và độ an toàn: stream khác cả classic lẫn quorum queue

RabbitMQ Streams là một **replicated data structure**: có leader (primary writer) và followers. Một stream nhiều replicas có thể hoạt động khi **quorum/majority** các thành viên còn có thể làm việc theo mô hình chịu lỗi được hỗ trợ.

```mermaid
flowchart TB
    P["Event Producer"] --> L["Stream leader<br/>node A, append log"]
    L --> R1["Stream replica<br/>node B"]
    L --> R2["Stream replica<br/>node C"]
    R1 --> L
    R2 --> L
    L -->|"Confirm sau quorum replicate"| P
    L --> C["Readers"]
    R1 --> C
```

Sơ đồ là khái quát: native client có thể khai thác read từ replica; traffic placement và leader discovery phụ thuộc broker/client/network. **Replica count không bằng consumer count**.

### 9.1. Majority arithmetic

| Stream members | Majority cần | Member failures chịu được khi phần còn lại kết nối |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Với **3 replicas trên 3 nodes**, khi mất một member vẫn còn 2/3 majority nếu phần còn lại liên lạc. Khi chỉ còn một member, không thể tiếp tục commit/publish an toàn như bình thường. **Một broker single-node khai báo stream không tạo khả năng chịu mất node** dù stream vẫn là loại persistent log.

### 9.2. Điểm khác rất quan trọng về fsync

Theo tài liệu RabbitMQ Streams hiện hành:

- **Stream publisher confirm**: broker phát khi dữ liệu đã được **sao chép tới quorum replicas**; streams lưu trên disk nhưng **không chủ động yêu cầu fsync dữ liệu tới media vật lý ở từng member cho mỗi confirm**, mà dựa vào OS page cache và cơ chế ghi xuống disk.
- **Quorum queue publisher confirm**: đòi hỏi quorum members đã **ghi và flush (fsync) xuống disk** trước khi xác nhận, theo bảo đảm của quorum queue.

Vì vậy **đừng nói stream publisher confirm = quorum queue publisher confirm về disk flush guarantee**. Streams ưu tiên use cases log throughput/fan-out với bộ tradeoff về storage và độ bền; quorum queues thường phù hợp hơn với **work item quan trọng yêu cầu đảm bảo fsync mạnh hơn**. Trường hợp crash cùng lúc nhiều nodes/storage hoặc sự cố vượt fault model có thể khác nhau.

### 9.3. Có leader nhưng không được tự giả định all replicas caught up

Publisher confirm của stream **không nhất thiết** chờ mọi replica. Một follower lag, vẫn có thể confirm nếu phần còn lại đạt quorum. Khi leader hỏng, follower được bầu theo rules; những records **chưa confirmed** có thể không còn, còn consumer phải sẵn sàng cho disconnect/re-attach/replay.

### 9.4. Thêm node cluster không tự thêm stream replica

Số replica và placement được quản lý riêng. Công cụ quản trị `rabbitmq-streams add_replica/delete_replica/stream_status` và cấu hình `x-initial-cluster-size` có điều kiện phiên bản; đừng tự thêm cluster node rồi tuyên bố mọi streams đã được replica mới bảo vệ. Việc thay thành viên có nguy cơ mất quorum nếu vận hành sai, phải theo runbook và chỉ thử trên lab.

## 10. RabbitMQ Streams có hai đường truy cập

Một stream có thể dùng với các clients **AMQP 0-9-1** như một queue được khai báo type `stream`, hoặc dùng **RabbitMQ Stream protocol** riêng với client thư viện chuyên biệt.

| Đặc điểm | AMQP 0-9-1 (RabbitMQ core) | Native Stream protocol (plugin) |
| --- | --- | --- |
| Kết nối thường dùng | TCP 5672, TLS 5671 | TCP 5552, TLS 5551 khi cấu hình |
| Java client | `com.rabbitmq:amqp-client` | `com.rabbitmq:stream-client` |
| Tạo stream | `queueDeclare` với `x-queue-type=stream` | `Environment.streamCreator()` |
| Đọc từ vị trí | `x-stream-offset` consumer argument | `OffsetSpecification` |
| Consumer flow control | QoS prefetch và **ACK credit**, không xóa record | Native consumer API/credit và offset tracking |
| Lưu consumer offset vào broker | **Không** qua feature native tracking; tự dùng external store | **Có**, theo named consumer và tracking strategy |
| Dedup publish theo producer name + publishing ID | Không hỗ trợ built-in feature qua AMQP 0-9-1 | **Có**, phải cấu hình named producer/publishing IDs |
| Super streams/partitioned streams | Dùng topology thô, không full native client abstraction | Hỗ trợ native super streams |
| Single active consumer groups cho stream | Không phải feature đầy đủ native | Có trong phiên bản hỗ trợ |
| Hiệu năng chuyên biệt | Dùng giao diện AMQP truyền thống | Được tối ưu cho throughput, batching, log reads |
| Tương thích code cũ | Dễ thử nghiệm từ Spring AMQP/RabbitMQ client | Thêm library, protocol và vận hành listener |

**Quan trọng:** stream **không bắt buộc phải bật stream plugin mới khai báo được** qua AMQP 0-9-1 trên broker hỗ trợ loại stream. Nhưng để kết nối **native Stream protocol** và dùng broker offset tracking, publisher dedup, super streams như API client đầy đủ, phải bật/cấu hình `rabbitmq_stream` và các thành phần tương ứng.

### 10.1. Một stream vẫn bind được với exchange

Trong AMQP 0-9-1, stream vẫn được khai báo và bind như một queue:

```text
Order Publisher → orders.events exchange
                └── routing "order.*" → orders.events.stream
```

Exchange/binding quyết định **cái gì đi vào stream**. Chọn offset quyết định **consumer đọc từ đâu**, là vấn đề khác. Nếu routing key sai, stream không chứa record; replay không tạo lại message **chưa bao giờ được route vào đó**.

### 10.2. Interoperability có giới hạn định dạng

Streams lưu records theo một định dạng message tương thích AMQP 1.0; AMQP 0-9-1 clients được broker chuyển đổi định dạng khi cần. Một số tính năng như native sub-entry batch compression hoặc metadata đặc thù **không tương đương** khi chuyển qua clients/protocols. Dùng schema/interop tests thay vì giả định mọi headers, annotations và compression luôn hoạt động hệt nhau.

## 11. Khai báo một RabbitMQ stream qua Java AMQP 0-9-1

Ví dụ tối thiểu cho RabbitMQ có stream queue type hỗ trợ. Môi trường: broker development/test, vhost riêng, thư viện `com.rabbitmq.client` (AMQP 0-9-1).

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class DeclareOrderEventStream {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/streams-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                    "orders.events.stream",
                    true,  // durable
                    false, // non-exclusive
                    false, // non-autoDelete
                    Map.of(
                            "x-queue-type", "stream",
                            "x-max-age", "7D",
                            "x-max-length-bytes", 5_000_000_000L));

            channel.queueBind(
                    "orders.events.stream", "orders.events", "order.#");

            System.out.println("Stream declared and bound");
        }
    }
}
```

**Lưu ý trước khi chạy:**

- `/streams-lab` phải tồn tại và user được phân quyền thích hợp; code không tự tạo vhost.
- Queue **đã tồn tại** với type `classic`/`quorum` sẽ không đổi thành stream khi redeclare; thay đổi type/arguments có thể dẫn tới `PRECONDITION_FAILED (406)` đóng channel.
- Retention nên được review theo traffic, disk và business replay SLA; `7D`/`5GB` chỉ là **số liệu lab**.
- Trên single-node broker, stream không có khả năng HA chống mất node; cần cluster riêng nếu muốn thử replication.
- Nếu quản trị viên dùng policies để thay `max-age`/`max-length-bytes`, đối chiếu policy áp dụng thực tế.
- Production nên tách topology owner (`configure`) và publisher (`write`), không để mọi microservice tự redeclare topology không kiểm soát.

### 11.1. Không phải đổi một queue bằng một dòng cấu hình

Một work queue `orders.work` đang có 10.000 unacked/ready messages **không thể trở thành stream giữ được lịch sử đã ACK** bằng cách thay `x-queue-type`. Đó là **thay đổi mô hình dữ liệu và consumer contract**. Cần stream mới, schema events ổn định, cutover/replay strategy và test offset correctness.

## 12. Đọc stream qua Java AMQP 0-9-1: `x-stream-offset` và manual ACK

Một AMQP 0-9-1 client thông thường có thể subscribe stream bằng `basicConsume`, nhưng phải thiết lập **per-consumer prefetch** và manual acknowledgements. Khác với queue truyền thống, `basicAck` giúp luồng cấp credit/tiếp tục deliver **không xóa record khỏi stream log**.

### 12.1. Ví dụ chạy một consumer từ đầu retention

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class ReadStreamWithAmqp091 {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/streams-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Bắt buộc QoS prefetch per-consumer, KHÔNG global QoS.
            channel.basicQos(50);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                // Trong lab chỉ ghi log. Production phải:
                // validate event, commit business effect + checkpoint
                // ở store bền vững, rồi mới ACK để cấp credit.
                System.out.println("Read event: " + body);
                channel.basicAck(deliveryTag, false);
            };

            String consumerTag = channel.basicConsume(
                    "orders.events.stream",
                    false, // manual ACK, KHÔNG autoAck
                    Map.of("x-stream-offset", "first"),
                    onDelivery,
                    cancelled -> System.err.println(
                            "Consumer cancelled: " + cancelled));

            System.out.println("Consumer tag: " + consumerTag);
            Thread.sleep(10_000); // chỉ giữ demo sống 10 giây
        }
    }
}
```

Các class là của `com.rabbitmq.client` (AMQP 0-9-1), **không phải** native `com.rabbitmq.stream`. Có thể dùng `"next"`, `"last"`, một số offset hoặc timestamp thay `"first"` theo tài liệu.

**Cảnh báo trong production:**

- `Thread.sleep()` chỉ để demo; dùng lifecycle Spring/app framework và graceful shutdown thực tế.
- Nếu xử lý nghiệp vụ có thể throw exception, không ACK trong `finally`. Cần durable retry state/DLQ bên ngoài stream, vì stream **không hỗ trợ queue-style DLX**.
- `basicQos(50, true)` với **global QoS** không được dùng để consume stream; broker có thể trả channel error.
- `basicAck(deliveryTag,false)` **không** phải `commit offset=deliveryTag`. `deliveryTag` là AMQP channel-scoped tag, không phải offset của log.
- Không dùng một channel đồng thời để ACK từ nhiều threads không được phối hợp; delivery tag cũ **không hợp lệ** sau channel recovery.
- Vì không xóa log, mở consumer thứ hai với `"first"` vẫn thấy events mà consumer đầu đã ACK (nếu chưa bị retention loại).

### 12.2. Đọc từ một offset số hoặc timestamp

```java
// Cụ thể từ offset 5000 (nếu còn trong retention).
Map<String, Object> fromOffset = Map.of(
        "x-stream-offset", 5000L);

// Gần thời điểm một giờ trước theo broker arrival time.
Map<String, Object> fromTime = Map.of(
        "x-stream-offset",
        new java.util.Date(System.currentTimeMillis() - 3_600_000L));
```

Lưu ý khi dùng timestamp: AMQP 0-9-1 hỗ trợ mốc thời gian độ chính xác giây, RabbitMQ stream dùng **chunk** làm đơn vị đọc nên reader có thể nhận một số records xuất hiện **sớm hơn** thời điểm yêu cầu. Nếu cần boundary chính xác theo nghiệp vụ, consumer phải lọc dựa trên `event.occurredAt`/domain timestamp **và hiểu khác biệt giữa event time và broker arrival time**.

### 12.3. Spring AMQP có thể dùng AMQP-style stream consumer

Trong ứng dụng Spring AMQP, `@RabbitListener`/listener container dùng **AMQP 0-9-1** có thể truy cập một queue type `stream` với cấu hình prefetch và consumer argument thích hợp. Tuy nhiên, listener cấu hình thông thường **không tự cung cấp native broker-side offset tracking** chỉ vì queue là stream; muốn resume sau restart, cần **external checkpoint store** hoặc sử dụng integration/native Stream client.

Do các property/config API cho arguments phụ thuộc phiên bản Spring AMQP, ví dụ tập trung vào **AMQP Java API đã xác định rõ overload** ở trên. Khi dùng Spring, đừng nhầm **Spring AUTO ack** (container ACK khi listener return thành công) với **AMQP autoAck=true** và đừng coi container ACK là durable native stream checkpoint.

## 13. Native RabbitMQ Stream Java client: producer và consumer

Native stream client dùng **RabbitMQ Stream protocol** qua port thường là **5552**, cần broker bật `rabbitmq_stream` plugin và network/advertised host phù hợp. Nó không dùng `com.rabbitmq.client.Channel` hay `channel.confirmSelect()`; thay bằng `com.rabbitmq.stream.Environment`, `Producer`, `Consumer`, `OffsetSpecification` và API callbacks của client.

### 13.1. Cấu hình phát triển

1. RabbitMQ broker có stream type và plugin `rabbitmq_stream` được bật.
2. Listener stream TCP/TLS reachable từ ứng dụng, địa chỉ **advertised host/port** trả bởi broker cũng reachable.
3. User có quyền configure/write/read đúng vhost; không dùng guest credentials trong production.
4. Chọn dependency Maven `com.rabbitmq:stream-client` theo **version tương thích** với RabbitMQ/Spring stack. Tài liệu ví dụ dùng 0.16.0; không mặc định đây là bản mới nhất hoặc phiên bản bắt buộc.
5. Trong lab, có thể dùng local development broker; thử replication cần cluster có nhiều nodes.

### 13.2. Producer native có confirmation callback

```java
import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class NativeStreamPublishExample {
    public static void main(String[] args) throws Exception {
        String stream = "orders.events.native";

        try (Environment env = Environment.builder().build()) {
            env.streamCreator()
                    .stream(stream)
                    .maxLengthBytes(ByteCapacity.GB(1))
                    .create();

            try (Producer producer = env.producerBuilder()
                    .stream(stream)
                    .build()) {

                CountDownLatch confirmed = new CountDownLatch(1);
                byte[] payload = """
                    {"eventId":"evt-42","type":"OrderCreated"}
                    """.getBytes(StandardCharsets.UTF_8);

                producer.send(
                        producer.messageBuilder()
                                .addData(payload)
                                .build(),
                        context -> {
                            if (context.isConfirmed()) {
                                System.out.println(
                                        "Broker confirmed append");
                            } else {
                                System.err.println(
                                        "Publish not confirmed");
                            }
                            confirmed.countDown();
                        });

                if (!confirmed.await(10, TimeUnit.SECONDS)) {
                    // UNKNOWN: có thể append đã thành công nhưng reply mất.
                    throw new IllegalStateException(
                            "Stream publish outcome unknown");
                }
            }
        }
    }
}
```

Đây là ví dụ **một message** và `Environment` dùng local defaults để dễ học; khi production cần `host`, `port`, `username/password`, TLS, topology discovery, bounded in-flight, timeout/backoff và event identity từ **transactional outbox**. Một callback báo not confirmed phải được lưu/điều tra chứ không chỉ in console.

### 13.3. Consumer native đọc từ đầu log

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class NativeStreamReadExample {
    public static void main(String[] args) throws Exception {
        CountDownLatch seenThree = new CountDownLatch(3);

        try (Environment env = Environment.builder().build();
             Consumer consumer = env.consumerBuilder()
                     .stream("orders.events.native")
                     .offset(OffsetSpecification.first())
                     .messageHandler((context, message) -> {
                         System.out.printf(
                                 "offset=%d body=%s%n",
                                 context.offset(),
                                 new String(message.getBodyAsBinary(),
                                         StandardCharsets.UTF_8));
                         seenThree.countDown();
                     })
                     .build()) {
            seenThree.await(15, TimeUnit.SECONDS);
        }
    }
}
```

Nếu stream mới chỉ có **một** record, `seenThree` không đạt 0 và chương trình sẽ kết thúc sau thời gian await; đó là hành vi demo bình thường. Một subscriber production không nên đóng sau 15 giây, mà quản lý lifecycle, offset store và xử lý exceptions có owner. Các API builder thể hiện cấu trúc từ hướng dẫn Java Stream client chính thức.

### 13.4. Đọc lại từ đầu không xóa dữ liệu

Khởi chạy `NativeStreamReadExample` hai lần khi stream chưa bị retention dọn: cả hai lần đều có thể in **cùng offset và payload**. Điều này là **tính năng replay**, không phải broker giao trùng bất thường. Nếu handler thực hiện side effect, replay vẫn cần idempotency.

## 14. Offset tracking: nhớ đã xử lý tới đâu

Chọn `OffsetSpecification.first()` là **điểm attach**; nó không tự tạo state “consumer X đã hoàn thành offset 1000”. Native RabbitMQ Stream Java client hỗ trợ **named consumers** và broker-provided offset tracking; AMQP 0-9-1 core thường cần store progress bên ngoài.

### 14.1. Tracking thủ công với native client

Ví dụ API:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.util.concurrent.atomic.AtomicLong;

try (Environment env = Environment.builder().build()) {
    AtomicLong processed = new AtomicLong();

    try (Consumer consumer = env.consumerBuilder()
            .stream("orders.events.native")
            .name("reporting-service-v1")
            .offset(OffsetSpecification.first())
            .manualTrackingStrategy().builder()
            .messageHandler((ctx, message) -> {
                // 1. Validate event
                // 2. Commit result to durable store
                applyProjectionIdempotently(message);

                // Demo chỉ lưu offset mỗi 100 messages đã xử lý.
                if (processed.incrementAndGet() % 100 == 0) {
                    ctx.storeOffset();
                }
            })
            .build()) {
        // Keep process alive under application lifecycle.
        runUntilShutdown();
    }
}
```

`applyProjectionIdempotently` và `runUntilShutdown` là **hàm ứng dụng giả định**, phải tự triển khai; snippet tập trung giải thích API tracking, không phải một chương trình hoàn chỉnh copy-paste. Một consumer có `.name(...)` là điều kiện để broker biết **scope offset tracking**. **Tên phải ổn định khi restart**, không tự randomize tên mỗi lần Pod chạy.

Trong production, không chỉ `ctx.storeOffset()` sau **đếm 100 callbacks** mà còn cần:

- Chỉ checkpoint khi **business transaction của các records đó đã commit**.
- Nếu xử lý **song song**, chỉ checkpoint **highest contiguous completed offset**, không nhảy qua gaps.
- Cân nhắc lưu offset lúc graceful shutdown, đồng thời vẫn chấp nhận duplicate/replay sau crash.
- Chọn checkpoint frequency cân bằng **offset tracking writes** và **số events phải replay sau restart**.
- Khi consumer name/version đổi, quyết định rõ mục đích **resume cũ** hay **rebuild từ đầu**.

### 14.2. Restart từ stored offset

Native tracking có thể hỗ trợ resume vị trí đã lưu dựa trên consumer name và cấu hình tracking strategy/client version. Hướng dẫn Java chính thức minh họa lấy saved offset và xây `OffsetSpecification` phù hợp thay vì luôn `first()`.

**Lưu ý off-by-one:** khi một API nói “last processed offset 1000”, ứng dụng cần hiểu nó sẽ **đọc lại 1000** hay **bắt đầu 1001** khi restart theo semantics của client. Không trộn checkpoint “last committed” và “next to consume”; kiểm thử với sequence 0..9 để phát hiện mất/lặp.

### 14.3. Lưu checkpoint ngoài broker

Nếu business projection và checkpoint cùng PostgreSQL:

```sql
CREATE TABLE projection_offsets (
    projection_name VARCHAR(100) NOT NULL,
    stream_name     VARCHAR(160) NOT NULL,
    last_offset     BIGINT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, stream_name)
);

CREATE TABLE processed_events (
    projection_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, event_id)
);
```

Một flow có thể:

```sql
BEGIN;
-- Validate eventId/schema/version.
-- Unique marker để chống replay cùng event.
-- Update reporting projection theo domain invariant.
-- Advance last_offset chỉ khi tất cả offsets trước đó đã commit.
COMMIT;
```

Khi **checkpoint và projection được cập nhật trong cùng DB transaction**, crash sau commit trước broker/native offset store update vẫn có thể replay nhưng **không lặp business effect**. Nếu lưu checkpoint broker-side tách DB transaction, vẫn phải coi crash giữa hai operations là **cửa sổ có thể replay**.

### 14.4. Hai lỗi checkpoint phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Checkpoint trước DB commit | Crash làm mất business event | Checkpoint sau commit hoặc cùng DB transaction |
| Parallel offset 103 hoàn thành, 101/102 chưa xong, checkpoint 103 | Restart bỏ qua 101/102 | High-water mark **liên tục**, gap buffer |
| Consumer name đổi mỗi deployment | Broker không thấy stored offset cũ | Stable name và migration policy |
| Restart luôn dùng `first()` | Replay toàn bộ retained log | Resume stored offset nếu mục tiêu là tiếp tục |
| Restart luôn dùng `next()` | Bỏ toàn bộ backlog trong outage | Chọn stored offset, không chọn tùy tiện |
| Checkpoint quá hiếm | Restart phải replay quá nhiều | Adaptive periodic checkpoint + idempotent processing |
| Retention xóa offset cần resume | Mất khả năng catch-up | Giám sát gap và có archive/recovery plan |

## 15. Publishing deduplication trong native Stream protocol

RabbitMQ Streams có thể hỗ trợ **lọc duplicate publishes** trên broker khi dùng **native Stream protocol**, **named producer** và **publishing ID tăng đơn điệu**. Tính năng **không bật mặc định** trong các client libraries chính thức và **không hoạt động chỉ bằng AMQP `messageId`**.

### 15.1. Broker theo dõi `(stream, producerName, publishingId)`

```text
Named producer: orders-outbox-relay-1
Stream:         orders.events.native

publish ID 100 -> được ghi
publish ID 101 -> được ghi
publish ID 102 -> được ghi
replay 101     -> broker nhận ra <= highest ID 102, lọc
publish ID 103 -> được ghi
```

Broker theo dõi **highest publishing ID** của named producer. Nếu một ID mới nhỏ hơn/hoặc bằng mốc này, broker có thể **lọc nó nhưng vẫn trả confirmation**. Vì vậy việc giữ **thứ tự ID tăng nghiêm ngặt** là yêu cầu correctness, không chỉ tối ưu.

### 15.2. Một sai lầm nghiêm trọng

```text
Named producer P:
  publish id=1  → confirmed
  publish id=2  → confirmed
  publish id=10 → confirmed
  publish id=4  → broker lọc vì 4 <= 10
```

**Message 4 có thể chưa từng được ghi trước đó** nhưng bị lọc nếu producer nhảy tới ID 10 rồi quay lại 4. Không được dùng publishing ID kiểu random hoặc nhiều instances cùng tên publish concurrently không phối hợp. Một named producer phải có **owner duy nhất cho chuỗi ID**, hoặc mỗi pipeline/partition phải dùng producer name/sequence riêng.

### 15.3. Dedup broker không thay business idempotency

Ngay cả khi broker loại duplicate với cùng producer name/publishing ID:

- Hai producers khác tên có thể phát **cùng business event**.
- Một producer khác tạo eventId mới cho cùng payment request.
- Consumer có thể **replay lại record** từ offset cũ và tạo side effect lần hai.
- Dedup broker không thực thi business invariants như “mỗi invoice chỉ phát hành một lần”.

Vì thế **consumer inbox/unique business operation key** vẫn cần khi side effects nghiêm trọng. Native producer dedup giảm duplicate *append*, không hứa exactly-once business processing.

### 15.4. Khi nào không nên bật broker producer dedup?

Nếu pipeline hiện tại có nhiều publisher instances **không thể cấp ID tăng đơn điệu duy nhất** cho cùng producer name, bật tính năng sai có thể **làm mất logical events vì broker lọc nhầm**. Trước tiên thiết kế outbox ordering/ownership, stable names, recovery ID high-water mark và unit tests. Nếu chưa đáp ứng, publish bình thường với stable `eventId` và downstream idempotency có thể **an toàn hơn**.

## 16. Spring AMQP: tích hợp native stream khác listener queue thông thường

Spring AMQP có module `spring-rabbit-stream` hỗ trợ RabbitMQ native Stream plugin, bao gồm `RabbitStreamTemplate`, `StreamListenerContainer` và `StreamRabbitListenerContainerFactory`. Đây là **những API khác** với `RabbitTemplate`/`SimpleRabbitListenerContainer` (AMQP 0-9-1), dù có thể dùng `@RabbitListener` ở cả hai trường hợp.

### 16.1. Hai cách sử dụng Spring trong một ứng dụng

| Mục tiêu | Gợi ý |
| --- | --- |
| Có sẵn listener AMQP 0-9-1 và muốn thử queue type stream | `RabbitTemplate`, `@RabbitListener`/AMQP container với offset consumer arguments; tự quản checkpoint |
| Cần native offset tracking, batching, producer dedup, super streams | `spring-rabbit-stream` + `RabbitStreamTemplate` + `StreamListenerContainer` |
| Chỉ muốn worker task có retry/DLQ | Classic/quorum queue với listener container truyền thống |
| Cần phát events để nhiều nhóm build projections | Stream + named consumers, retention và business dedup |

### 16.2. Spring configuration tối thiểu

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamIntegrationConfig {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")  // thay bằng địa chỉ broker lab
                .build();
    }

    @Bean
    RabbitStreamTemplate streamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "orders.events.native");
    }

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer>
    streamListenerContainerFactory(Environment env) {
        return new StreamRabbitListenerContainerFactory(env);
    }
}
```

**Kiểm phiên bản trước khi copy:** các package/names và dependency phải tương ứng phiên bản `spring-rabbit-stream` đang dùng. Spring AMQP documentation chính thức sử dụng `StreamRabbitListenerContainerFactory` và `RabbitStreamTemplate`. Ví dụ giả định broker stream plugin có listener reachable; credential/TLS/metadata advertised hosts và stream provisioning cần cấu hình production.

### 16.3. Native `@RabbitListener` và tracking

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Bean;

@Bean
RabbitListenerContainerFactory<StreamListenerContainer>
nativeOffsetFactory(Environment env) {
    StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(env);
    factory.setNativeListener(true);
    factory.setConsumerCustomizer((id, builder) -> {
        builder.name("audit-reader-v1")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy();
    });
    return factory;
}

@RabbitListener(
    id = "audit-reader",
    queues = "orders.events.native",
    containerFactory = "nativeOffsetFactory")
void onStreamEvent(Message message, Context context) {
    // Domain effect phải commit trước offset checkpoint.
    applyAuditProjectionIdempotently(message);
    context.storeOffset();
}
```

Đoạn này **phác họa cấu hình/handler bên trong Spring `@Configuration` và bean chứa listener**, không phải một Java file hoàn chỉnh. `applyAuditProjectionIdempotently` là business method tự triển khai. Việc `storeOffset()` trên từng event phục vụ minh họa; production thường batch checkpoints và xử lý gaps/parallel work phù hợp.

Theo tài liệu Spring AMQP về native stream listeners, không nên giả định mọi thuộc tính `@RabbitListener` của queue truyền thống (ví dụ `concurrency`) áp dụng y hệt với StreamListenerContainer: **một số chỉ tiêu/thuộc tính có giới hạn hoặc được cấu hình theo native consumer**.

### 16.4. Spring stream publish confirmation

`RabbitStreamTemplate.send(...)` trả về một `CompletableFuture<Boolean>` trong Spring Stream integration; ứng dụng cần **xem kết quả confirm, timeout và exception** chứ không chỉ gọi `send()` rồi coi event đã được broker commit.

```java
// Ví dụ khái niệm: event payload nên lấy từ outbox durable.
var future = streamTemplate.convertAndSend(orderEvent);
boolean confirmed = future.get(10, java.util.concurrent.TimeUnit.SECONDS);
if (!confirmed) {
    // Không đánh dấu outbox BROKER_CONFIRMED.
    scheduleRecovery();
}
```

`future.get` timeout có thể là outcome **UNKNOWN**, không chứng minh message chưa append. Stream producer cần idempotency key/sequence và consumer dedup ở tầng nghiệp vụ khi phải retry.

## 17. Ordering: append order không tự đồng nghĩa business completion order

Trong **một stream partition**, records được gán offset theo thứ tự append:

```text
offset 10 → OrderCreated(order-42)
offset 11 → OrderPaid(order-42)
offset 12 → OrderShipped(order-42)
```

Consumer đọc theo offset 10, 11, 12; tuy nhiên, nếu handler đưa mỗi record vào một thread pool, **completion có thể xảy ra theo 12, 10, 11**. Stream lưu một thứ tự log, nhưng không tự bắt mỗi business transaction commit theo đúng thứ tự khi ứng dụng xử lý song song.

### 17.1. Version gate theo aggregate

```sql
UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
```

Nếu incoming version 12 đến khi state đang 10, update 0 rows; không được **commit offset qua version 11 chưa xong** rồi bỏ event. Cần durable hold/gap buffer và logic reconcile. Phân biệt **offset** (thứ tự broker append) và **domain aggregate version** (thứ tự hợp lệ cho một entity).

### 17.2. Một stream vẫn có giới hạn throughput

Một stream có một append log và leader; nhiều consumers cùng đọc giúp fan-out nhưng không tự làm throughput **ghi** vô hạn. Khi cần partition:

```text
orders.super-stream
  ├── orders-0: orderId hash bucket 0 → offsets 0,1,2,...
  ├── orders-1: orderId hash bucket 1 → offsets 0,1,2,...
  └── orders-2: orderId hash bucket 2 → offsets 0,1,2,...
```

RabbitMQ **super streams** cung cấp một logical partitioned stream qua nhiều stream partitions, có routing theo key và consumer mechanisms trong native client. Trong thiết kế partitioned:

- Dùng **stable partition key** như `orderId` để giữ các events của một order trong **cùng partition**.
- Thứ tự được bảo toàn trong **một partition log**, không có total order toàn super stream.
- Khi tăng partition count/migration, key routing có thể đổi; cần **versioning/repartition strategy** và kiểm ordering.
- Mỗi partition có **offset domain riêng**; checkpoint phải scope theo `(consumerGroup, partitionStream, offset)`.
- Super stream tăng độ phức tạp; chỉ dùng khi bottleneck thật sự cần partitioning.

### 17.3. Single Active Consumer (SAC)

Native RabbitMQ Streams hỗ trợ **Single Active Consumer** (theo version) để một consumer trong cùng nhóm subscription active trên một stream/partition, những instances còn lại standby. SAC có thể cải thiện continuity/ordered processing, nhưng:

- Không bảo đảm side effect exactly-once khi consumer crash sau DB commit trước checkpoint.
- Không bảo đảm thứ tự business nếu handler vẫn fan-out async không có barrier.
- Không biến một partition stream thành work queue với DLX/TTL.
- Cần stable consumer name/group và checkpoint semantics để failover tiếp tục đúng vị trí.

## 18. Chọn stream hay queue theo mục đích, không theo “cái nào mới hơn”

### 18.1. Khi stream phù hợp

1. **Audit/event history:** nhiều readers truy cập cùng chuỗi facts trong một retention window.
2. **Rebuild projections:** deployment mới cần tính lại báo cáo từ event offsets cũ.
3. **Large fan-out:** hàng chục/một số lượng lớn subscribers muốn cùng records nhưng tại những tốc độ khác nhau.
4. **High-throughput ingestion:** logs/telemetry/events có volume lớn, lưu tuần tự theo segment.
5. **Long backlog hợp lệ:** downstream chậm tạm thời và cần catch-up từ checkpoint.
6. **Replay để sửa lỗi parser:** fix code rồi đọc lại cửa sổ dữ liệu chưa hết retention.
7. **Phân vùng theo key:** khi cần super stream để tăng throughput theo partition, chấp nhận không có total order giữa partitions.

### 18.2. Khi classic/quorum queue thích hợp hơn

1. **Command phải được một worker hoàn tất**: worker pool nhận mỗi việc, ACK khi xong.
2. **Retry message cụ thể**: delay, nack/requeue và dead-letter routing theo policy.
3. **Poison message**: cần DLQ/terminal case khi vượt attempts.
4. **Task priority**: với workload/version phù hợp và classic priority queue.
5. **RPC/callback ngắn hạn**: temporary/exclusive queues có thể phù hợp.
6. **Payment capture**: thường muốn durable work queue + operation idempotency, không cần để mọi worker tự replay capture.
7. **Giữ dữ liệu tới khi consumer xử lý, không xóa theo tuổi lịch sử**: queue work semantics bảo vệ backlog theo message lifecycle.

### 18.3. Ma trận lựa chọn đơn giản

| Câu hỏi quyết định | Nếu trả lời “có” | Nghiêng về |
| --- | --- | --- |
| Có cần đọc lại record đã xử lý không? | Có | **Stream** |
| Có cần nhiều readers nhận cùng history không cần mỗi reader một queue? | Có | **Stream** |
| Có thể chấp nhận retention xóa history theo age/bytes đã hợp đồng? | Có | **Stream** |
| Mỗi message là một công việc phải được hoàn tất bởi một worker? | Có | **Queue** |
| Cần TTL per-message, retry DLX, priority, poison handling ở broker? | Có | **Classic/quorum queue** tùy feature |
| Muốn consumer mới mặc định đọc backlog chưa ACK, không phải set offset? | Có | **Queue** |
| Dữ liệu cần được lưu nhiều năm bất chấp broker retention? | Có | **Event archive/database** bổ sung, không chỉ stream |
| Có yêu cầu durability fsync quorum theo queue semantics? | Có | **Quorum queue** |

### 18.4. Kiến trúc lai thường hiệu quả nhất

```mermaid
flowchart TB
    API["Order Service"] --> TX["DB business transaction + outbox"]
    TX --> PUB["Event publisher"]
    PUB --> EX["orders.events exchange"]
    EX --> STREAM["orders.history.stream<br/>retained log"]
    STREAM --> ANALYTICS["Analytics reader"]
    STREAM --> AUDIT["Audit reader"]
    STREAM --> REBUILD["Reporting rebuild reader"]
    EX --> QUEUE["orders.fulfillment.work<br/>quorum queue"]
    QUEUE --> WORKERS["Fulfillment workers<br/>ACK + retry/DLQ"]
```

**Tuy nhiên:** một exchange route tới cả stream và queue vẫn **không** biến broker fan-out thành distributed atomic business transaction. Cần publisher confirms, topology contract checks, stable event IDs, outbox và idempotent consumers. Nếu một trong hai đích không đáp ứng yêu cầu, phải xử lý outcome không rõ theo policy.

## 19. Không có DLQ trong stream: retry và poison events được giải quyết thế nào?

Một queue truyền thống thường xử lý:

```text
Consume → handler fails → retry delay queue / DLX / DLQ → manual review
```

Stream **không hỗ trợ queue-style dead-letter exchange**. Khi một event ở offset 150 gây lỗi parsing, không thể đơn giản `basicReject(false)` rồi mong broker đưa nó tới DLQ. Các chiến lược:

1. **Transient infrastructure error:** giữ/checkpoint chưa advance, retry có backoff/timeout hữu hạn, tránh consumer hot loop cùng offset.
2. **Permanent schema/validation error:** ghi một **durable error case** hoặc publish thông tin lỗi tới **quarantine queue** (với publisher confirm), rồi quyết định có được skip/checkpoint offset nguồn hay không.
3. **Independent retry worker:** transform event thành một **retryable command** với stable operation ID trong database/outbox rồi enqueue vào quorum queue có DLX/retry.
4. **Version gap:** đưa record vào durable inbox/hold store, ACK/commit source progress sau durable handoff, xử lý lại khi các versions thiếu đến.
5. **Operator replay:** khi parser sửa, attach consumer vào offset cũ nếu dữ liệu còn trong retention; giữ side effects idempotent.

### 19.1. Tránh vô hạn tại một poison offset

```text
Reader at offset 150
  → JSON parse fails
  → immediate restart from 150
  → fails again, loop forever
```

Hãy phân loại permanent/transient, đặt **retry budget/deadline**, lưu error case bền vững và alert. Không làm `storeOffset(150)` trước khi đã **lưu đầy đủ trách nhiệm xử lý** hoặc có quyết định skip được audit.

### 19.2. Retry lane không được đánh mất event identity

Nếu chuyển sang `orders.retry.work` queue, giữ:

```text
sourceStream = orders.history.stream
sourceOffset = 150
eventId = evt-42
consumerGroup = billing-v1
businessOperationId = invoice-order-42-final
```

Đây là identity để đối soát và tránh duplicate side effects. **Không dùng riêng sourceOffset=150 làm khóa duy nhất giữa mọi streams/groups**.

## 20. Publisher confirms, retry và khả năng phát trùng vào stream

Một stream bền vững vẫn cần **publisher confirms** nếu ứng dụng muốn biết record đã được broker tiếp nhận theo mô hình bảo đảm của stream. Với native client, dùng **confirmation callback/future**; với AMQP 0-9-1 bật `channel.confirmSelect()` và nhận `basic.ack`/`basic.nack`.

### 20.1. Ba mức trạng thái phải phân biệt

```text
DB_COMMITTED:
  Order đã commit, sự kiện/ý định publish nằm trong outbox.

BROKER_CONFIRMED:
  Stream append được xác nhận bởi broker theo semantics stream.

BUSINESS_PROCESSED:
  Một consumer/projection/effect đã commit kết quả nghiệp vụ.
```

**BROKER_CONFIRMED không đồng nghĩa mọi subscribers đã đọc**, cũng không đồng nghĩa một business operation đã thực hiện thành công. Vì streams giữ log và nhiều consumer đọc độc lập, mỗi consumer group cần trạng thái completion riêng.

### 20.2. `PUBLISH_UNKNOWN` sau timeout

```mermaid
sequenceDiagram
    participant P as Outbox publisher
    participant S as RabbitMQ stream
    participant C as Reader
    P->>S: Append eventId=evt-42
    S->>S: Replicate to quorum
    S-->>P: Confirm sent, network drops response
    P->>P: Timeout → PUBLISH_UNKNOWN
    P->>S: Retry same eventId=evt-42
    S-->>C: One or two records depending on dedup
    C->>C: Business idempotency prevents duplicate effect
```

Nếu không bật **native producer dedup**, hai attempts có thể tạo **hai offsets khác nhau** chứa cùng logical eventId. Nếu đã bật dedup đúng với stable named producer/increasing publishing ID, broker có thể lọc retry. Dù vậy **consumer replay từ offset cũ vẫn có thể xử lý event lại**, nên business idempotency vẫn cần.

### 20.3. AMQP 0-9-1 routing còn có `mandatory` returns

Khi publish qua exchange và binding vào stream:

- **`mandatory=false`**: message không route tới queue nào có thể bị drop nhưng publisher vẫn nhận ACK vì broker xử lý publish.
- **`mandatory=true`**: broker gửi `basic.return` cho hoàn toàn unroutable message; kết quả business publisher **không được coi là delivered** chỉ vì confirm ACK.
- Nếu event lẽ ra route tới stream và một quorum work queue, nhưng **chỉ một queue match**, `mandatory` **không phát hiện thiếu queue còn lại**; phải kiểm topology contract.

Không vì stream được gọi “nhật ký” mà bỏ kiểm exchange/bindings trước khi phát.

### 20.4. Outbox là nguồn khôi phục khi publisher mất kết nối

Producer tạo record `eventId` + payload **một lần** trong transaction business, lưu vào outbox. Relay publish, chờ confirm, rồi đánh dấu `BROKER_CONFIRMED`. Nếu relay crash sau khi broker accepted nhưng trước DB update, relay mới có thể retry **cùng eventId**; người đọc dùng dedup theo `(consumerGroup,eventId)` và business operation key để tránh double side effect.

**Tránh hiểu nhầm:** native producer dedup với publishing IDs có thể giúp producer publish **effectively once vào log** trong phạm vi producer/stream/sequence contract, nhưng không làm một PostgreSQL business transaction và một external payment API tự trở thành distributed exactly-once transaction.

## 21. Giám sát stream cần quan sát vị trí đọc, retention và tài nguyên

Với work queue, đội vận hành thường nhìn `messages_ready`, `messages_unacknowledged`, consumers và ACK rate để biết backlog. Với stream, **message vẫn còn sau khi đã xử lý**, nên chỉ nhìn số record retained hoặc “queue depth” **không cho biết consumer có bị chậm không**.

### 21.1. Ba vị trí cần quan sát

```text
earliest retained offset (E) = 4000
latest appended offset (L)  = 6000
consumer last committed (C) = 5500

retained range: [4000..6000]
consumer lag (approx records) = L - C = 500
retention headroom = C - E = 1500 records
```

Đây là **minh họa khi offsets liên tục và phép đếm tương ứng**. Trên thực tế, records/chunks, internal tracking metadata và các offset gaps có thể làm phép trừ không phản ánh chính xác số domain events chưa xử lý. Để đo lag đáng tin cần kết hợp:

- **Offset-based lag** theo từng consumer group/stream partition (khi có API thu thập).
- **Time-based lag**: tuổi event gần nhất chưa xử lý, event time/arrival time.
- **Backlog bytes**, throughput append so với throughput processing.
- **Earliest retained offset** và thời gian còn lại trước khi checkpoint lọt khỏi retention.
- **Consumer checkpoint age**, restart/replay counts, repeated errors.

### 21.2. Metrics gợi ý

| Metric/đại lượng | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Stream append rate | Dòng events mới vào | Capacity, producer confirm SLO |
| Stream read throughput theo group | Consumer đọc/hoàn tất | Phát hiện readers chậm |
| Reader committed offset | Tiến độ bền vững | Kiểm checkpoint persistence |
| Consumer lag/age | Khoảng cách tới tail | Alert trước retention gap |
| Earliest retained offset | Đầu history còn lưu | Đối chiếu checkpoint |
| Retained bytes & age | Dung lượng lịch sử | Dự báo disk/cost |
| Disk I/O latency | Đọc/ghi/replication | Đánh giá page cache/disk bottleneck |
| Node/replica online | Quorum health/leader | HA, failover readiness |
| Producer confirm latency & timeout | Data accepted/unknown | Outbox retry/backpressure |
| Error-case backlog | Poison/invalid records chưa xử lý | Triage mà không chặn mọi readers |
| Replayed records/effects | Replay có tạo duplicate effect không? | Idempotency bugs |
| Stream protocol connection failures | Metadata/advertised host/TLS errors | Networking, service discovery |

Các tên không phải đều là **built-in metric names** của broker; tạo metrics application riêng cho business checkpoints, lag và side effects. Không dùng `eventId`, `userId`, `orderId` làm Prometheus labels không giới hạn cardinality.

### 21.3. Quản trị stream bằng CLI read-only

```bash
# Kiểm cluster/node health.
rabbitmq-diagnostics cluster_status

# Kiểm type stream và số consumers theo vhost.
rabbitmqctl list_queues -p /streams-lab \
  name type consumers messages_ready messages_unacknowledged

# Stream leader/replica status (tùy phiên bản hỗ trợ).
rabbitmq-streams stream_status -p /streams-lab orders.events.stream

# Kiểm exchanges/bindings nếu publish qua AMQP.
rabbitmqctl list_bindings -p /streams-lab \
  source_name destination_name routing_key

# Broker disk/memory alarms.
rabbitmq-diagnostics alarms
```

Các lệnh trên là **đọc-only**. CLI flags/field names có thể thay đổi theo phiên bản; dùng `rabbitmq-streams help` để xác nhận. Không tự chạy `delete_replica`, `restart_stream`, delete/purge hoặc thay policies trên production khi chỉ đang điều tra độ trễ consumer.

### 21.4. Management UI không phải lúc nào cũng đếm chính xác logical messages

Tài liệu RabbitMQ lưu ý thông tin **offset tracking** lưu nội bộ trong stream có thể làm một số message-count metrics/UI nhỉnh hơn số user records thực tế. **Đừng lấy một số count từ dashboard làm bằng chứng “số event còn lại chính xác”**. Với hệ thống cần audit, đối chiếu source event IDs, application checkpoints và data-quality counters.

### 21.5. Kernel page cache là phần quan trọng của hiệu năng

Stream log lưu trên disk và phụ thuộc mạnh vào OS page cache cho reads. Một container memory graph bình thường không chứng minh storage performance tốt; xem **page cache pressure, read IOPS, disk throughput, replication traffic, file system space**. Số replicas và lưu lâu ngày tăng disk/network footprint, dù stream dùng ít RAM broker-managed hơn nhiều use cases của queue.

## 22. Runbook: consumer restart nhưng không nhận lại history mong đợi

Một reader `reporting-v2` restart rồi chỉ nhận events mới, không thấy backlog đã publish. Có ít nhất ba nguyên nhân:

1. Client **mặc định attach `next`** thay vì resume checkpoint hoặc `first`.
2. Checkpoint/cursor đã được lưu **quá xa**, ví dụ handler commit offset trước DB commit.
3. Records cần đọc đã **bị retention xóa**.

### Bước 1 — Xác định transport và cách attach

- AMQP 0-9-1 `basicConsume` với `x-stream-offset`?
- Native Stream protocol `OffsetSpecification`?
- Spring AMQP native `StreamRabbitListenerContainerFactory` hay classic `@RabbitListener`?
- Consumer name có ổn định và đang đọc **đúng stream/vhost**?
- Offset đang được store ở broker hay external DB? Theo semantics “last processed” hay “next to consume”?

### Bước 2 — So sánh positions

```text
stream=orders.events.stream
consumerGroup=reporting-v2
lastCommittedOffset=2000
earliestRetainedOffset=1500
latestAppendedOffset=3900

Resume từ 2001 có thể thực hiện vì 2001 còn trong retained range.
```

Nếu `earliestRetainedOffset=2500` trong khi consumer muốn resume 2001, đã có **retention gap**. Đừng âm thầm attach từ 2500 rồi tự tuyên bố hệ thống không mất event. Quy trình: stop/mark degraded, đối soát event archive/snapshot, repair theo owner và sau đó mới cập nhật checkpoint có audit.

### Bước 3 — Kiểm routing và publisher

- Stream có đúng exchange binding không?
- Publisher `mandatory`/confirm và outbox events có ghi nhận accepted?
- Có queue khác nhận event nhưng stream không match routing?
- Stream có tương thích payload/version? AMQP 0-9-1 → AMQP 1.0 conversion có bỏ unsupported headers không?
- Có native producer dedup bị cấu hình **publishing ID sai thứ tự** khiến một số event không append?

### Bước 4 — Kiểm trạng thái replication và storage

- Leader/followers còn quorum không?
- Disk alarms và replication lag có ảnh hưởng reads/writes không?
- Retention age/bytes/chunk size có thay đổi sau deployment?
- Có operator thay policy retention rút lịch sử từ 30 ngày xuống 1 ngày?

### Bước 5 — Phục hồi

1. Nếu **checkpoint sai nhưng history còn**, chọn offset đúng, replay trong **isolated consumer scope** và kiểm idempotent business effect.
2. Nếu **history hết retention**, dùng archive/outbox/event store khác để sửa dữ liệu hoặc rebuild từ snapshot.
3. Nếu publish bị miss do topology, sửa binding và **re-publish từ nguồn sự thật** theo migration procedure.
4. Nếu native producer ID reuse/sai monotonic, dừng pipeline đó, đối soát các IDs bị lọc, sửa owner/sequence logic trước khi mở lại.
5. Xác nhận checkpoint sau commit và đặt alert trước khi consumer lag vượt retention window.

**Không xóa stream/redeclare với type khác để “cứu offset”.** Hành động đó thường làm mất thêm dữ liệu và không tạo lại record đã retention xóa.

## 23. Runbook: backlog log tăng quá nhanh, disk sắp đầy

Một stream được lưu theo append-only nên storage tăng cho tới khi retention loại segments. **Consumer ACK nhiều hơn không làm giảm disk sử dụng ngay** như queue. Khi disk tăng:

1. **Kiểm chính xác current retention policies** (`max-age`, `max-length-bytes`) và segment size.
2. Kiểm append rate, payload size, replication factor, số partitions, các stream khác chia disk.
3. Đo age/bytes thực, page cache, free disk và disk alarms.
4. Xác định retention đang không cấu hình, quá rộng, hay chưa dọn segment theo mốc dự kiến.
5. Đánh giá tối thiểu history cần giữ theo consumer downtime/replay/SLO, backup archive.
6. Nếu muốn giảm retention, phải có **approval/impact assessment** vì xóa segments cũ có thể làm consumer chậm **không bao giờ catch-up được**.
7. Với payload rất lớn, cân nhắc external object storage và publish reference/checksum; vẫn phải quản lifecycle của object.
8. Giảm producer admission rate khi broker gần resource alarm; không mở thêm publisher connections vô hạn.
9. Kiểm lại consumer earliest required offset so với earliest retained offset sau mọi thay đổi.
10. Theo dõi dung lượng/logical record count nhưng **không cố ép `basicAck` để “dọn ổ cứng”**.

### 23.1. Recovery sau retention change

Nếu retention đã xóa records cũ, **tăng cấu hình `max-age` về 30D không khôi phục các segments bị xóa**. Cần nguồn dữ liệu khác (backup/archived events) hoặc tái dựng từ snapshot. Đối với stream giữ sự kiện tài chính/compliance, hoạch định archival trước khi điều chỉnh retention.

### 23.2. Kiểm leader/replica khi disk đầy

Replication cần disk và network. Nếu một replica đầy disk rồi offline, stream có thể mất độ dự phòng; nếu mất majority thì availability bị ảnh hưởng. Không xóa thủ công các segment files trong RabbitMQ data directory để lấy chỗ: có thể phá log/replica consistency. Dùng công cụ/policy hỗ trợ và runbook được phê duyệt.

## 24. Chuyển từ work queue sang stream: không phải đổi `x-queue-type` tại chỗ

Một hệ thống đang có `orders.work` (quorum queue) và muốn tạo báo cáo có thể replay lịch sử. Đổi queue type trực tiếp không cung cấp các records **đã ACK và bị xóa** trong những tháng trước. Cần xác định **phạm vi dữ liệu lịch sử**, topology mới, message schema và cách cutover:

### 24.1. Kế hoạch migration theo từng bước

1. **Mục tiêu:** cần replay 7 ngày, 30 ngày hay mọi history? Đây là yêu cầu business, không nên chọn `7D` vì code mẫu.
2. **Nguồn dữ liệu:** events đã bị queue ACK có tồn tại trong PostgreSQL/outbox/archive hay không?
3. **Schema:** thiết kế `eventId`, `eventType`, `schemaVersion`, `aggregateId`, `aggregateVersion`, `occurredAt`, `tenantId` và payload contract.
4. **Provision:** tạo stream mới `orders.history.stream` với retention age/bytes, replication group và binding/producer route.
5. **Publish path:** dùng transactional outbox và **dual-route hoặc chuyển fan-out có kiểm soát** để tránh gap ở thời điểm cutover.
6. **Backfill:** nếu cần history trước đó, import từ nguồn sự thật với **event IDs, ordering và nguồn xuất xứ** được bảo toàn; không khẳng định `queue` cũ tự cung cấp records đã ACK.
7. **Consumer mới:** tạo reporting/audit readers với stable name và offset checkpoint, test idempotency.
8. **Canary:** xác minh một batch event IDs có cả broker confirm và được các consumers thích hợp đọc/commit.
9. **Đánh giá riêng commands:** giữ `orders.fulfillment.work` nếu job vẫn cần ACK/retry/DLQ theo work semantics.
10. **Cutover và rollback:** tách khả năng rollback publishing route khỏi rewind business effects. Ghi rõ cách quay lại queue/workers không tạo tác vụ trùng.

### 24.2. Ví dụ topology sau migration

```mermaid
flowchart TB
    API["Order API"] --> TX["DB transaction + outbox"]
    TX --> RELAY["Publisher relay"]
    RELAY --> EX["orders.events exchange"]
    EX --> HIST["orders.history.stream<br/>30D retained log"]
    EX --> WORK["fulfillment.work<br/>quorum queue"]
    HIST --> READER1["Analytics v2 reader"]
    HIST --> READER2["Audit reader"]
    HIST --> READER3["Fraud model replay"]
    WORK --> WORKERS["Fulfillment workers<br/>ACK/retry/DLQ"]
```

**Không dùng stream làm queue thay thế chỉ để tránh quản lý DLQ:** khi một handler PaymentCapture gặp poison event cần stop budget, việc có retained history không giải quyết yêu cầu **retry đúng một command**; giữ queue hoặc thiết kế durable retry layer.

### 24.3. Bảo vệ dữ liệu khi dual-route

Nếu một exchange route tới cả stream và queue, publisher confirms và mandatory returns giúp xác nhận broker acceptance nhưng **không** là transaction nghiệp vụ giữa hai queues. Nếu một target thất bại sau target kia đã accepted, publish retry có thể nhân duplicate ở target thành công. Do đó:

- Stable `eventId` từ outbox.
- Mỗi consumer group có unique marker `(group,eventId)`.
- Business operations không thực hiện lại khi stream replay.
- Monitoring/binding tests cho **từng target**; `mandatory=true` chỉ phát hiện message hoàn toàn unroutable.
- Migration nên có **reconciliation report** so sánh event IDs ở source archive và readers.

## 25. Bộ bài thực hành so sánh stream với queue

**Chỉ dùng môi trường lab cô lập:** vhost riêng `/streams-lab`, RabbitMQ test, dữ liệu giả, consumers không gọi payment/email thật. Không xóa queues/disk files thật, không thử mất quorum trên production. Phần test replication cần **cluster test có ít nhất ba nodes**; phần đọc lại và offset có thể chạy trên single-node dev broker với giới hạn HA được giải thích.

### Bài 1 — ACK trong queue xóa work item

1. Tạo một classic hoặc quorum work queue **trong lab**.
2. Publish `work-1`, `work-2`, `work-3`.
3. Consumer manual ACK từng message sau xử lý giả lập.
4. Dừng consumer rồi tạo consumer mới đọc cùng queue.
5. Kiểm messages đã ACK **không còn để đọc lại** từ queue.

**PASS:** phân biệt ACK/destructive work semantics.

### Bài 2 — ACK trên stream không xóa record

1. Tạo `orders.events.stream` với `x-queue-type=stream`.
2. Publish ba events giả.
3. AMQP consumer A đọc từ `"first"`, `basicQos(10)` rồi ACK.
4. Đóng consumer A; mở consumer B cũng dùng `"first"`.
5. Kiểm B vẫn đọc được ba events nếu còn retention.

**PASS:** non-destructive consumption được chứng minh bằng hai lượt đọc.

### Bài 3 — Không khai báo offset mặc định chỉ nhận dữ liệu mới

1. Publish năm events trước khi consumer C attach.
2. Subscribe stream bằng `basicConsume` không cung cấp `x-stream-offset`.
3. Đợi ngắn, xác minh năm events cũ **không xuất hiện** qua subscription mặc định.
4. Publish event mới, kiểm C nhận nó.
5. Khởi động consumer D với `"first"`, kiểm D đọc events cũ.

**PASS:** biết mặc định giống `"next"`, không tự resume backlog.

### Bài 4 — `"last"` không phải record cuối chính xác

1. Publish một batch nhiều events để hình thành stream chunks.
2. Attach consumer mới với `"last"`.
3. Ghi offsets/events được nhận.
4. So sánh với `"next"` và `"first"`.
5. Giải thích tại sao `"last"` có thể bắt đầu từ **chunk cuối** chứ không phải đúng một message.

**PASS:** không nhầm last chunk với latest single event.

### Bài 5 — Attach từ offset số

1. Publish chuỗi 10 events và đọc/log offsets 0..9 nếu stream mới.
2. Attach native consumer ở `OffsetSpecification.offset(5)` **khi API client hỗ trợ** hoặc AMQP `x-stream-offset=5`.
3. Kiểm các events từ offset chỉ định được đọc nếu retained.
4. Thử offset ngoài vùng retained và quan sát clamp behavior.
5. Đặt checkpoint là last processed, tránh off-by-one lúc restart.

**PASS:** offset là vị trí stream, không phải deliveryTag.

### Bài 6 — Timestamp attach và event time

1. Publish hai batches cách nhau theo thời gian lab.
2. Chọn `Date` timestamp giữa hai batches qua AMQP.
3. Quan sát consumer có thể nhận records trước requested time do chunk boundaries.
4. So sánh `event.occurredAt` trong payload với **broker arrival time**.
5. Tạo bộ lọc nghiệp vụ để tránh bỏ sót/đếm trùng khi replay theo thời gian.

**PASS:** hiểu chunk timestamps và business time khác nhau.

### Bài 7 — Hai consumer groups đọc cùng record

1. Tạo `billing-test` và `audit-test` readers trên một stream.
2. Cho Billing đọc từ `"first"`, Audit từ một offset muộn hơn.
3. Bắt cả hai đọc event `evt-7` với checkpoints riêng.
4. Kiểm Billing ACK/offset commit **không di chuyển** Audit checkpoint.
5. Ghi business markers có scope `(group,eventId)`.

**PASS:** cùng event được xử lý độc lập trong hai groups.

### Bài 8 — Checkpoint trước DB commit làm mất xử lý

1. Consumer đọc offset 8; lưu checkpoint 8 **trước** khi ghi DB.
2. Inject crash sau checkpoint nhưng trước business commit.
3. Restart từ checkpoint và kiểm event có thể bị skip.
4. Sửa transaction: business commit trước checkpoint hoặc lưu cả hai trong cùng DB.
5. Dùng unique marker để chịu replay khi crash sau commit.

**PASS:** nhận diện hai failure windows đối lập.

### Bài 9 — Hai threads hoàn thành lệch thứ tự

1. Consumer nhận offsets 9, 10, 11.
2. Worker xử lý 11 xong trước khi 9/10 xong.
3. Thử checkpoint 11 ngay và quan sát nguy cơ mất 9/10 sau crash.
4. Cài high-water mark **contiguous completed**.
5. Chỉ advance checkpoint khi 9/10 cũng commit thành công.

**PASS:** không checkpoint vượt một gap chưa xử lý.

### Bài 10 — Native broker offset tracking

1. Bật `rabbitmq_stream` plugin trên lab.
2. Chạy native consumer `.name("reporting-lab")`.
3. Dùng manual tracking và `ctx.storeOffset()` sau commit.
4. Restart với **cùng name**, dùng resume saved position phù hợp client.
5. Đổi consumer name, quan sát đó là scope tracking khác.

**PASS:** phân biệt start offset, stored offset và consumer identity.

### Bài 11 — Native producer dedup đúng

1. Tạo named producer `"orders-lab-producer"` trên stream lab.
2. Publish IDs 1, 2, 3 theo thứ tự, ghi broker confirmations.
3. Simulate lost confirm của ID 3, publish lại 3.
4. Quan sát broker có thể lọc duplicate mà vẫn confirm ID 3.
5. Ghi count retained records/IDs và stable producer name.

**PASS:** dedup phụ thuộc producer name + publishing ID, không chỉ `messageId`.

### Bài 12 — Native producer dedup sai thứ tự

1. Trên stream test riêng, publish IDs 1, 2, 10 với cùng named producer.
2. Thử publish ID 4 sau ID 10.
3. Quan sát broker **có thể lọc 4** dù chưa từng publish 4 trước đó.
4. Không thử với business events thật.
5. Thiết kế lại owner của sequence để luôn tăng.

**PASS:** hiểu high-watermark dedup có thể **mất event hợp lệ** nếu dùng sai.

### Bài 13 — Retention theo bytes vượt age trước thời hạn

1. Cấu hình stream lab age dài nhưng max-length-bytes rất thấp.
2. Publish nhiều records giả đủ làm hết byte budget.
3. Ghi earliest retained offset trước/sau rotation.
4. Consumer chậm thử replay offset đã bị xóa.
5. Chuyển sang recovery from archive hoặc alert retention gap.

**PASS:** retention không chờ consumer và có thể bị ràng buộc bởi size trước age.

### Bài 14 — ACK không giải phóng disk như work queue

1. Publish records vào stream với retention đủ dài.
2. Cho consumer A đọc/ACK toàn bộ.
3. Quan sát retained offsets và disk/data vẫn còn theo retention.
4. So sánh với work queue lab sau ACK.
5. Ghi chú stream segment cleanup không theo individual ACK.

**PASS:** giải thích nguyên nhân khác biệt storage lifecycle.

### Bài 15 — Stream không có queue-style DLX

1. Tạo poison event `evt-bad-json` trong stream test.
2. Consumer parse lỗi và retry immediate 3 lần bằng mock.
3. Chặn hot loop; ghi durable error case.
4. Publish retryable command vào **quorum retry work queue** đã provision (có confirms).
5. Chỉ checkpoint stream sau khi handoff được commit.
6. Kiểm không giả định source stream tự dead-letter.

**PASS:** thiết kế error lane riêng, không tuyên bố stream hỗ trợ DLX.

### Bài 16 — Super stream partitions và ordering

1. Tạo super stream **trên lab** khi native protocol hỗ trợ.
2. Partition events theo stable `orderId`.
3. Publish events cho order-1 và order-2 xen kẽ.
4. Kiểm từng order giữ **per-partition append order**.
5. Đọc offsets ở từng partition, giải thích không có global total order.
6. Kiểm checkpoint scope gồm partition name.

**PASS:** scale-out không được nhầm với một global offset.

### Bài 17 — Một follower outage vẫn còn majority

1. Tạo cluster stream test 3 replicas, đọc `rabbitmq-streams stream_status`.
2. Dừng/partition **một follower** trong lab có kiểm soát.
3. Đo producer confirms và readers khi leader + follower khác còn quorum.
4. Phục hồi follower, quan sát catch-up.
5. Không chạy test trên shared/production cluster.

**PASS:** hiểu HA điều kiện còn majority, không đòi tất cả replicas sẵn sàng.

### Bài 18 — Crash sau DB commit trước checkpoint

1. Consumer nhận `evt-18` từ offset đã ghi.
2. Ghi business projection + unique marker trong DB transaction.
3. Inject crash sau COMMIT nhưng trước `storeOffset()`.
4. Restart từ saved checkpoint, đọc lại `evt-18`.
5. Unique marker ngăn business effect trùng.
6. Advance checkpoint sau đã xác nhận effect completed.

**PASS:** duplicate replay không làm duplicate business outcome.

### Bài 19 — Routing mismatch vào stream

1. Tạo exchange/binding `order.*` → stream trong lab.
2. Publish `payment.received` qua exchange và `mandatory=true`.
3. Quan sát return nếu **không có target nào** match.
4. Bind một queue khác match nhưng stream không match; xác nhận mandatory **không** bắt thiếu stream.
5. Thêm topology contract test và đối soát event IDs.

**PASS:** append-only log không sửa được lỗi exchange routing.

### Bài 20 — Capacity: fan-out readers và page cache

1. Tạo stream test có retention/số events cố định.
2. Đo đọc từ 1 consumer vs 5 consumers độc lập.
3. Quan sát disk throughput, kernel page cache pressure, network và CPU.
4. Giới hạn fetch/read concurrency và compare latency.
5. Tính retained bytes × replication factor; không tuyên bố một stream “fan-out miễn phí”.

**PASS:** nhận diện tradeoffs storage/network/disk khi tăng readers.

### Bài 21 — Migration và replay lịch sử

1. Tạo work queue lab và một stream history mới.
2. Publish event vào cả hai qua đúng topology.
3. Cho work consumer ACK; đọc lại stream từ `first`.
4. Giả lập một consumer reporting mới rebuild projection từ log.
5. Kiểm side effects của worker queue **không bị chạy lại** do replay.
6. Không cố chuyển queue type tại chỗ hay phục hồi messages đã ACK chỉ từ queue.

**PASS:** chứng minh kiến trúc lai kết hợp work semantics và history replay.

### Ma trận nghiệm thu

| Hạng mục | Kết quả mong đợi |
| --- | --- |
| Append-only | Records cũ không bị sửa/xóa do consumer read |
| Queue ACK | Work item biến mất khỏi queue sau ACK |
| Stream ACK | Dùng credit, không xóa log |
| `first`/`next`/`last` | Điểm attach đúng semantics |
| Retention | Segment cleanup và offset gap được phát hiện |
| Checkpoint | Chỉ advance sau commit, không vượt gaps |
| Multiple groups | Cùng log được đọc độc lập |
| Native client | Offset tracking với stable consumer name |
| Native producer dedup | Strictly increasing IDs; không làm mất event hợp lệ |
| Ordering | Per-partition order, không giả định global |
| Reliability | Publisher confirm, outbox, consumer idempotency |
| Error handling | Có durable error lane thay cho stream DLX |
| Ops | Phát hiện lag/disk pressure trước data loss |
| Migration | Work queue và stream giữ nhiệm vụ rõ ràng |

## 26. Case study: đổi sang stream để replay, nhưng báo cáo bị thiếu sự kiện

Một công ty thương mại điện tử trước đây gửi `OrderPaid` vào `billing.work` quorum queue. Sau khi xử lý, consumer ACK và event không còn trong queue. Đội Analytics muốn triển khai báo cáo mới với khả năng tính lại kết quả khi thay công thức nên tạo `orders.history.stream` với retention **7 ngày** và `x-max-length-bytes=2GB`.

Nhóm tưởng rằng chỉ cần `@RabbitListener(queues="orders.history.stream")`, rồi sau khi restart consumer sẽ tự động nhận các events chưa được báo cáo. Họ không cấu hình `x-stream-offset`/native offset tracking, và hệ thống có đợt traffic tăng gấp 10 lần.

### 26.1. Timeline minh họa

```text
Ngày 1, 09:00   orders.history.stream được tạo, retention age=7D, bytes=2GB.
Ngày 1, 09:10   Stream có offsets 0..50_000.
Ngày 1, 09:20   Analytics reader chạy, không khai báo offset
                 → mặc định "next", chỉ nhận events append từ đó trở đi.
Ngày 2, 11:00   Analytics report chứa thiếu events 0..50_000.
Ngày 2, 11:30   Team đổi reader thành "first", chạy replay từ đầu retained log.
Ngày 2, 12:00   Handler làm "revenue += amount" mỗi lần đọc,
                 không có unique processed event marker.
                 → Revenue cho events đã xử lý bị cộng hai lần.
Ngày 3, 08:00   Burst traffic làm stream chạm 2GB trước khi đủ 7 ngày.
                 Retention xóa oldest segments.
Ngày 3, 09:00   Reader chậm restart và muốn xử lý offset 55_000
                 nhưng earliest retained offset đã lớn hơn 55_000.
                 → Không thể phục hồi gap chỉ từ stream.
```

Timeline/các số liệu là **mô phỏng lỗi thiết kế**, không phải phép đo RabbitMQ thực. Sự cố này cho thấy **ba nguyên nhân độc lập**:

1. **Sai điểm attach**: không khai báo offset → mặc định `next`, mất backlog đã tồn tại đối với subscriber mới.
2. **Không idempotent khi replay**: handler cộng dồn trực tiếp → cùng event được áp dụng hai lần.
3. **Retention không đủ**: `max-length-bytes` xóa segments sớm hơn window `max-age`, consumer không thể catch-up từ offset đã bị xóa.

### 26.2. Giải pháp kiến trúc

```mermaid
flowchart TD
    API["Order API"] --> O["Transactional outbox<br/>eventId + orderVersion"]
    O --> P["Publisher confirms"]
    P --> S["orders.history.stream<br/>capacity + retention SLA"]
    S --> A["Analytics reader<br/>stable name + checkpoint"]
    S --> B["Audit reader<br/>independent checkpoint"]
    A --> DB["DB transaction<br/>processed_events + projection + offset"]
    S --> ARCH["Archive/export pipeline<br/>long-term storage"]
    ARCH --> REPAIR["Gap recovery / rebuild"]
    DB --> MON["Lag and retention headroom alerts"]
```

**Các thay đổi cần làm:**

- `eventId` từ outbox, stable qua publisher retries; consumer marker `(projectionName,eventId)`.
- Consumer khởi tạo **có chủ đích**: lần đầu `first`, sau đó resume checkpoint; không mặc định `next` cho dữ liệu cần catch-up.
- Khi tính doanh thu, dùng **unique event dedup + transaction** với aggregate projection, không cộng lại khi replay.
- Retention theo **age và bytes** được tính từ peak traffic, cộng thời gian outage/catch-up và margin.
- Đặt alert nếu `checkpoint < earliestRetainedOffset` hoặc lag time gần retention threshold.
- Nếu record đã bị retention xóa, dùng archive/source event store/snapshot để repair; không im lặng bỏ gap.
- Phân biệt `orders.history.stream` dùng cho history/rebuild và `billing.work` quorum queue dùng cho command/retry/DLQ; **không cho replay stream tự chạy lại payment captures**.
- Định nghĩa SLA `APPEND_CONFIRMED`, `PROJECTION_COMMITTED` và `REPORT_UP_TO_DATE` riêng.

### 26.3. Regression tests sau sửa

| Test | Kỳ vọng |
| --- | --- |
| Stream có history trước khi reader attach | `first` lấy được history còn giữ |
| Consumer mặc định không offset | Chỉ nhận records mới; test chỉ ra lý do |
| Reader crash sau DB commit trước checkpoint | Replay không nhân doanh thu |
| Consumer B xử lý tới tail, A chậm | A/B checkpoints độc lập |
| Retention size hit trước 7D | Gap alert; không auto-skip |
| Dùng timestamp attach | Không nhầm event occurredAt và broker arrival/chunk boundary |
| Publisher confirm timeout rồi retry | Stable eventId, consumer dedup |
| Native dedup ID 10 rồi ID 4 | Kiểm ID 4 có nguy cơ bị lọc, fix strictly increasing |
| Replay toàn history để rebuild v2 | Projection scope v2; không phát tác dụng phụ thu tiền |

### 26.4. Bài học kiến trúc

**Stream làm cho replay khả thi, nhưng không tự đảm bảo dữ liệu luôn đủ để replay hoặc side effect lũy đẳng.** Một hệ thống stream thành công phải có **retention SLA, offset/checkpoint policy, idempotent projection và recovery từ archive khi gap đã xảy ra**.

## 27. Những nhầm lẫn thường gặp khi chuyển từ queue sang stream

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Consumer ACK stream sẽ xóa message” | Stream non-destructive | ACK dùng credit; retention dọn segments |
| “Stream không cần ACK khi dùng AMQP 0-9-1” | AMQP stream consumer yêu cầu QoS và manual ACK | `basicQos` per consumer và `basicAck` phù hợp |
| “Không đặt offset = đọc lại từ lần trước” | AMQP core mặc định `next` | Dùng explicit start/checkpoint |
| “`last` là đúng một record cuối” | Bắt đầu từ **last chunk** | Kiểm offsets và filtering |
| “Offset cũng là delivery tag” | Hai namespace/semantics khác | Không dùng deliveryTag làm checkpoint |
| “Một consumer ACK rồi consumer khác không thấy event” | Mỗi reader có vị trí độc lập | Per-group offset và idempotency |
| “Một stream có thể giữ mọi history vĩnh viễn” | Retention/disk/operation constraints | Capacity + archive/DR |
| “Retention 7D nghĩa chắc chắn đủ 7 ngày” | Byte cap có thể loại history sớm | Tính cả age/bytes và burst |
| “Retention dọn từng message ngay khi quá tuổi” | Segment-based cleanup | Chấp nhận segment granularity |
| “Consumer chậm sẽ khóa retention” | Retention không chờ readers | Alert lag/earliest offset |
| “Tăng retention sẽ phục hồi dữ liệu đã xóa” | Segments đã mất không tái tạo được | Restore archive/source/snapshot |
| “Sao chép stream = quorum queue fsync guarantee” | Stream confirm không yêu cầu cùng fsync semantics | Chọn durability theo fault model |
| “3 replicas trên một broker là 3 failure domains” | Mất node vẫn mất tất cả | Placement trên nodes/failure domains độc lập |
| “Bật `rabbitmq_stream` là bắt buộc để AMQP khai báo stream” | Core AMQP stream queue type hoạt động độc lập plugin | Bật plugin khi cần native features |
| “AMQP `messageId` tự bật stream producer dedup” | Native dedup cần named producer + publishing ID | Cấu hình native đúng hoặc app dedup |
| “Publishing ID có thể random/đảo thứ tự” | Broker nhớ highest ID, lọc ID nhỏ hơn | Strictly increasing sequence + owner |
| “Producer dedup loại bỏ nhu cầu consumer idempotency” | Consumer vẫn replay cùng record | Inbox/unique business key |
| “Stream tự dead-letter poison event” | Không queue-style DLX | Durable error/retry lane riêng |
| “Quorum queue có thể đổi sang stream tại chỗ” | Type/lifecycle khác, records đã ACK không trở lại | Migration/new stream/backfill |
| “Super stream có một global offset” | Mỗi partition có offset riêng | Checkpoint theo partition |
| “Append order đảm bảo transaction completion order” | Async handler có thể đảo thứ tự hoàn tất | Version guard/contiguous checkpoint |
| “Dùng một global processed(eventId) cho mọi readers” | Mỗi consumer effect độc lập | Scope dedup theo consumer group |
| “Stream giúp fan-out mà không tăng tài nguyên đọc” | Nhiều readers vẫn dùng disk/network | Benchmark và giới hạn catch-up load |
| “Producer confirm = business effect completed” | Chỉ broker accepted theo semantics | Downstream projection/operation metrics |
| “Management count chính xác từng business event” | Nội bộ offset tracking có thể ảnh hưởng counters | Application record/checkpoint metrics |
| “Work queue vẫn nên thay bằng stream vì throughput cao” | Commands/retry/DLQ semantics khác | Chọn queue/stream theo business intent |

### Một công thức review nhanh

Trước khi thay một queue bằng stream, trả lời **đủ năm câu**:

1. **Replay để làm gì**, và trong bao lâu?
2. **Nếu retention xóa record** mà reader còn chậm, nguồn nào cứu được?
3. **Nếu reader xử lý lại offset**, side effect có lũy đẳng không?
4. **Nếu event lỗi**, ai sở hữu retry/error case và có DLQ ở đâu?
5. **Nếu cần partition**, quy tắc key/ordering/checkpoint là gì?

Chỉ khi các câu này có lời giải rõ ràng mới nên chọn stream vì lợi ích nghiệp vụ, không chỉ vì thông lượng quảng bá.

## 28. Câu hỏi ôn tập và bài tập thiết kế

1. Một RabbitMQ stream lưu dữ liệu theo mô hình nào? Vì sao gọi là append-only log?
2. Sự khác nhau cơ bản giữa consumer ACK trên work queue và đọc một stream là gì?
3. Stream có xóa record khi consumer A đã xử lý xong không? Khi nào record cũ bị loại?
4. Consumer mới muốn đọc các events đã publish từ sáng phải chọn offset nào nếu history còn trong retention?
5. Nếu AMQP consumer không cung cấp `x-stream-offset`, nó có mặc định đọc từ đầu stream không?
6. `"last"` khác `"next"` và `"first"` như thế nào? Vì sao `last` không đồng nghĩa đúng một record cuối?
7. Offset 500 trong stream A có bằng offset 500 trong stream B không?
8. Vì sao `deliveryTag` của AMQP không phải stream offset?
9. Một stream có thể cho Billing và Audit cùng đọc một event không? Checkpoint của họ có ảnh hưởng nhau không?
10. Trong fan-out bằng queues, vì sao số queues và replicated storage có thể tăng theo subscriber count?
11. Streams dùng retention `max-age` và `max-length-bytes` như thế nào?
12. Nếu đặt `max-age=7D` và `max-length-bytes=1GB`, liệu mọi record luôn tồn tại đủ 7 ngày không?
13. Vì sao segment-based retention không loại đúng từng message theo tuổi?
14. Consumer muốn resume offset 300 nhưng earliest retained offset là 500. Có thể yêu cầu broker phát lại offset 300 từ stream hiện tại không?
15. Khi xảy ra retention gap, tại sao không nên tự động nhảy tới earliest offset và báo đã xử lý xong?
16. Offset checkpoint nên được ghi trước hay sau business DB commit?
17. Nếu consumer crash sau DB commit nhưng trước checkpoint, điều gì xảy ra khi restart?
18. Một consumer xử lý song song hoàn tất offset 103 trước 101/102, có thể checkpoint 103 không?
19. Native Stream client hỗ trợ lưu offset vào broker như thế nào? Tại sao cần stable consumer name?
20. AMQP 0-9-1 stream consumer cần thiết lập `basicQos` và manual ACK không? ACK mang nghĩa gì?
21. Làm sao biết ứng dụng đang dùng **AMQP core** hay **native Stream protocol**?
22. RabbitMQ Stream plugin thường lắng nghe ở port nào? Tại sao advertised host/port ảnh hưởng client?
23. Spring `RabbitStreamTemplate`/`StreamListenerContainer` khác `RabbitTemplate`/queue listener thế nào?
24. Có thể tạo một stream bằng `queueDeclare` với `x-queue-type=stream` khi chưa bật native stream protocol plugin không?
25. Có thể đổi một classic queue đã tồn tại thành stream chỉ bằng redeclare argument không?
26. Vì sao stream không hỗ trợ queue-style DLX/TTL/priority?
27. Nếu một record lỗi schema làm reader kẹt ở offset 150, xử lý thế nào mà không lặp vô hạn và không mất công việc?
28. Native producer dedup dựa trên những giá trị nào? Có bật mặc định không?
29. Tại sao publishing ID phải tăng nghiêm ngặt cho một named producer?
30. Khi broker đã thấy ID 10 rồi client gửi ID 4 chưa từng gửi, vì sao ID 4 có thể bị lọc?
31. Native producer dedup có thay consumer idempotency khi reader replay record cũ không?
32. RabbitMQ stream dùng replication/quorum không? Cần bao nhiêu members cho nhóm 3 replicas?
33. Điểm khác biệt của stream và quorum queue về fsync tại thời điểm publisher confirm là gì?
34. Nếu một follower stream bị chậm nhưng leader + follower khác đủ quorum, có thể tiếp tục confirmed publishing không?
35. Thêm một RabbitMQ node vào cluster có tự thêm replica của mọi streams cũ không?
36. Khi consumer replay từ offset cũ, có bảo đảm side effects không bị nhân đôi không?
37. Một event `OrderShipped` có thể nằm ở vị trí log đúng nhưng ứng dụng commit version sai không? Vì sao?
38. Super stream có một global order/offset duy nhất xuyên mọi partitions không?
39. Dùng partition key nào nếu muốn giữ các events của một `orderId` trong một partition?
40. Single Active Consumer có loại bỏ nhu cầu idempotency khi crash/restart không?
41. Vì sao stream không nên mặc định được dùng thay payment capture work queue có retry/DLQ?
42. Mô hình kết hợp stream + quorum work queue đem lại lợi ích gì?
43. `mandatory=true` có thể phát hiện missing binding tới stream khi một queue khác vẫn match không?
44. Publisher confirm ACK có nghĩa mọi consumers của stream đã hoàn tất không?
45. Khi outbox relay timeout sau khi stream đã append, replay cùng eventId có thể tạo hai offsets không?
46. Những metric nào phản ánh consumer lag tốt hơn chỉ số retained message count?
47. Vì sao kernel page cache và disk throughput quan trọng cho stream performance?
48. Nếu management UI báo messages count lớn hơn logical count, cần kiểm thông tin gì?
49. Khi migration từ queue đã ACK history sang stream mới, có thể khôi phục mọi records cũ từ queue hiện tại không?
50. Nêu ba bằng chứng cần có để kết luận một reader đã xử lý đầy đủ cửa sổ sự kiện cần thiết.

### Gợi ý trả lời trọng tâm

| Câu | Tóm tắt |
| --- | --- |
| 1 | Log bền vững ghi nối tiếp, không mutate mỗi record khi đọc |
| 2 | Work ACK hoàn tất/xóa delivery; stream ACK/progress không xóa log |
| 3 | Không; retention age/bytes/segment hoặc operator delete |
| 4 | `first` hoặc offset cụ thể có hợp đồng |
| 5 | Không, mặc định `next` |
| 6 | First = oldest retained, next = new appends, last = last chunk |
| 7 | Không; offsets theo stream/partition |
| 8 | DeliveryTag theo channel/delivery, offset theo log |
| 9 | Có; checkpoints độc lập theo group |
| 10 | Mỗi queue lưu/replicate backlog riêng |
| 11 | Dọn old segments theo time/size |
| 12 | Không; byte budget có thể hết trước |
| 13 | Segment là đơn vị cleanup/storage |
| 14 | Không; phải lấy nguồn archive khác |
| 15 | Làm mất phần data chưa xử lý trong nghiệp vụ |
| 16 | Sau commit, hoặc atomic với projection |
| 17 | Replay có thể lặp delivery; cần idempotency |
| 18 | Không; cần contiguous completion |
| 19 | Named consumer + broker offset tracking; name ổn định |
| 20 | Có; ACK điều tiết credit, không delete record |
| 21 | AMQP 0-9-1 trên 5672 vs native Stream protocol trên 5552 |
| 22 | 5552; metadata topology phải trỏ địa chỉ reachable |
| 23 | Native library/container và tracking khác queue API |
| 24 | Có trên broker stream type hỗ trợ; plugin cho native protocol |
| 25 | Không; cần migration/new stream |
| 26 | Vì non-destructive append log, retention khác TTL/DLX |
| 27 | Error case/retry lane bền vững, checkpoint sau handoff |
| 28 | Named producer + publishing ID; không tự bật |
| 29 | Broker giữ highest ID, ID nhỏ hơn có thể bị lọc |
| 30 | 4 <= highest 10, broker loại dù 4 chưa tồn tại |
| 31 | Không; replay consumer vẫn lặp business effect nếu không có marker |
| 32 | Có; nhóm 3 members cần 2/3 |
| 33 | Stream không yêu cầu fsync theo confirm như quorum queue |
| 34 | Có khi majority khỏe |
| 35 | Không; replica membership riêng |
| 36 | Không, cần idempotency/business unique constraints |
| 37 | Có; append order ≠ async business commit order |
| 38 | Không; offsets/order theo partition |
| 39 | Stable `orderId`/partition key |
| 40 | Không, crash sau commit trước checkpoint vẫn có replay |
| 41 | Work queue có ACK/retry/DLX phù hợp, stream thiếu các semantics đó |
| 42 | Replay/fan-out history song song work completion |
| 43 | Không; mandatory chỉ phát hiện hoàn toàn unroutable |
| 44 | Không; broker acceptance khác consumer completion |
| 45 | Có nếu native producer dedup không bật/không đúng |
| 46 | Last checkpoint, latest offset, age/time lag, earliest retained |
| 47 | Stream disk I/O heavy, read performance dùng page cache |
| 48 | Tracking metadata, version và application event count |
| 49 | Không; queue đã loại records sau ACK |
| 50 | Checkpoint/retained-range/gap audit, idempotent business DB outcome |

## 29. Checklist triển khai RabbitMQ Streams trong production

| Câu hỏi kiểm tra | Điều kiện nghiệm thu |
| --- | --- |
| Có lý do **replay/fan-out/log backlog** rõ ràng? | Có use case khác work queue thuần túy |
| Đã chọn loại queue chính xác? | Stream vs classic/quorum theo business contract |
| Có xác định `x-queue-type=stream` tại declaration? | Có, không redeclare classic queue sai type |
| Có tách work commands khỏi history events khi cần? | Có topology owners riêng |
| Có `eventId`, schema version và aggregate version? | Có stable event identity, tests |
| Có hiểu offsets thuộc từng stream/partition? | Có, không dùng delivery tag như offset |
| Consumer có điểm attach lần đầu đúng? | `first`, `next`, `last`, timestamp hoặc offset rõ ràng |
| AMQP consumer có per-consumer QoS và manual ACK? | Có, không dùng global QoS |
| Native stream plugin, host/port đã cấu hình? | Có, advertised host reachable, TLS khi cần |
| Có xác định AMQP core hay native stream client? | Có, không trộn các tính năng độc quyền |
| Spring AMQP stream module version tương thích? | Có, listener container/Template đúng package |
| Consumer name có ổn định giữa deployments? | Có, không đổi scope checkpoint ngoài ý muốn |
| Checkpoint được lưu sau business commit? | Có, failure-window tests |
| Parallel processing có contiguous checkpoint barrier? | Có, không skip in-flight offsets |
| Business effects có unique event/operation key? | Có, replay không nhân side effect |
| Mỗi consumer group có offset và processed marker riêng? | Có, Billing/Audit không chặn nhau |
| Có retention `max-age` theo yêu cầu business? | Có, downtime + catch-up + margin |
| Có retention bytes dựa trên peak append rate? | Có disk/storage sizing và stress test |
| Có hiểu retention xóa theo segment? | Có, không coi 7D là TTL chính xác từng event |
| Có alert trước khi consumer checkpoint lọt khỏi retention? | Có earliest-retained/lag-age check |
| Có archive/backup cho history cần vượt retention? | Có source of truth ngoài broker |
| Có kịch bản phục hồi khi offset đã bị xóa? | Có runbook, không auto-skip |
| Có monitoring leader/replica/membership? | Có stream_status, alert majority loss |
| Có member placement qua failure domains độc lập? | Có HA review |
| Có hiểu stream confirm khác quorum queue fsync guarantee? | Có durability requirements riêng |
| Có xử lý publisher confirm timeout `UNKNOWN`? | Có outbox, stable ID và retry an toàn |
| Native producer dedup dùng strictly increasing IDs? | Có single sequence owner, test ID gaps/out-of-order |
| Có giới hạn in-flight writes/readers và backpressure? | Có bounded buffers/workers |
| Có kiểm interoperability AMQP headers/annotations? | Có schema contract tests |
| Có error-case/retry lane thay cho stream DLX? | Có durable queue/store + triage owner |
| Có kiểm poison record không tạo hot loop? | Có max attempts/backoff/terminal policy |
| Có version/ordering guard khi xử lý async? | Có aggregate version và gap buffer |
| Có kế hoạch super stream khi throughput một stream không đủ? | Có stable partition key và checkpoint theo partition |
| Có tránh super stream complexity không cần thiết? | Có benchmark trước khi partition |
| Có định nghĩa SAC/failover semantics nếu dùng? | Có stable group name/restart tests |
| Có tách `BROKER_CONFIRMED` và `BUSINESS_PROCESSED`? | Có metrics/status độc lập |
| Có kiểm exchange bindings/mandatory returns? | Có topology contract và deployment checks |
| Có monitoring page cache, disk IO và replication network? | Có dashboards và capacity SLO |
| Có biết management record count có thể lệch vì offset tracking metadata? | Có source/event counters riêng |
| Có quyền tối thiểu, vhost isolation và TLS? | Có RBAC/security/config review |
| Có giữ PII trong stream đúng retention/compliance? | Có policy lưu/xóa/audit |
| Có kiểm rolling deploy/consumer name migration? | Có resume/rebuild decision và rollback |
| Có migration plan không mất events từ queue cũ? | Có dual-route/backfill từ DB/outbox/archive |
| Có unit/integration/chaos tests cho crash + replay? | Có bằng chứng không mất hoặc nhân business effects |
| Có runbook retention gap và disk pressure? | Có owner, escalation và bước phục hồi |

### Kiểm tra pull request của một stream reader mới

Khi reviewer thấy một reader dùng `OffsetSpecification.first()` hay `x-stream-offset="next"`, hãy hỏi:

1. **Đây là initial replay, resumed processing hay chỉ events mới?** Điểm attach có đúng mục đích không?
2. **Checkpoint lưu ở đâu**, theo consumer name và partition nào?
3. **Khi DB commit thành công nhưng checkpoint thất lạc**, handler có lũy đẳng không?
4. **Khi một record lỗi**, ai giữ nó? Có durable error case hay chỉ in log rồi skip?
5. **Khi lag vượt retention**, ứng dụng phát hiện và báo lỗi hay âm thầm bỏ history?
6. **Nếu version events đến sai thứ tự**, projection có điều kiện update không?
7. **Nếu native named producer dedup được bật**, publishing IDs có strict monotonic owner không?
8. **Nếu stream bị mất quorum hoặc disk đầy**, publisher có backpressure/outbox không?
9. **Nếu reader replay lúc deploy**, có thể gọi lại payment/email API không?
10. **Có số liệu kiểm chứng end-to-end** từ event source tới committed business state không?

Nếu chưa trả lời được, chưa nên gắn nhãn stream-based pipeline là đã có replay/recovery đáng tin cậy.

## 30. Tổng kết

**RabbitMQ stream là nhật ký sự kiện ghi nối tiếp, không phải hàng đợi công việc kiểu truyền thống.** Producer append records; broker gán offset theo stream/partition; nhiều consumer có thể đọc cùng records từ những vị trí riêng; read/ACK **không xóa history**, mà **retention age/bytes theo segments** quyết định khoảng dữ liệu còn replay được.

**Classic/quorum queues** thường hợp lý khi cần chia công việc cho workers, ACK để hoàn tất message, TTL/retry, DLX/poison handling và một business operation được xử lý theo work lifecycle. **Streams** phù hợp cho replay, audit, rebuild projections, large fan-out, throughput lớn và backlog lịch sử. Chúng **bổ sung**, không thay thế nhau: nhiều hệ thống dùng stream để phân phối **facts** và quorum queue để điều phối **commands**.

Trong code Java/Spring, phải phân biệt **AMQP 0-9-1 stream queue access** (`x-queue-type=stream`, `x-stream-offset`, `basicQos/basicAck` credit) với **native RabbitMQ Stream protocol** (`Environment`, `Producer`, `Consumer`, `OffsetSpecification`, offset tracking, producer dedup). Native broker-side dedup yêu cầu **named producer + publishing ID tăng đơn điệu**, không tự kích hoạt khi có `messageId`.

**Ba giới hạn quyết định correctness:** (1) retention có thể xóa record trước khi reader chậm kịp bắt lại; (2) replay có thể tạo duplicate side effects nếu thiếu idempotency/checkpoint đúng transaction; (3) stream publisher confirms, replication và disk persistence có fault model khác quorum queue fsync confirms. Vì vậy thiết kế tốt cần **retention SLO, committed offset, durable error lane, producer outbox, consumer inbox, business version guards, metrics và archive/recovery plan**.

Thước đo đúng không phải “stream còn bao nhiêu messages”, mà là **mỗi reader đã xử lý đầy đủ những offsets mà nghiệp vụ yêu cầu, không mất records do retention gap và không nhân đôi business side effects khi replay**.

### Tài liệu tham khảo chính thức

- [RabbitMQ – Streams and Superstreams](https://www.rabbitmq.com/docs/streams): append-only log, non-destructive consuming, offset arguments, retention, replication và super streams.
- [RabbitMQ – Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): AMQP 0-9-1/native protocol khác nhau ở offset tracking, publishing dedup và batching.
- [RabbitMQ – Stream Plugin](https://www.rabbitmq.com/docs/stream): stream listener/port, native protocol, TLS, advertised host/port.
- [RabbitMQ – Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): kết nối leader/replicas và metadata.
- [RabbitMQ – Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering): server-side filtering và giới hạn khi consume.
- [RabbitMQ – Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): kỹ thuật kết hợp offset và publishing IDs, giới hạn hợp đồng.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): destructive queue lifecycle, delivery order và ACK.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): độ tin cậy publish/consume.
- [RabbitMQ – Reliable Publishing (Java tutorial)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): confirms và failure windows.
- [RabbitMQ – Java Stream Tutorial: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): native `Environment`, Producer, Consumer.
- [RabbitMQ – Java Stream Tutorial: Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): stored offsets và manual tracking.
- [RabbitMQ – Streams Java Client](https://github.com/rabbitmq/rabbitmq-stream-java-client): client implementation/API.
- [Spring AMQP – Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate`, `StreamListenerContainer`, native listeners.
- [RabbitMQ – Networking](https://www.rabbitmq.com/docs/networking): cluster/node ports và stream protocol network requirements.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, resources, alerts.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và pressure.
- [RabbitMQ – Data Safety / Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): so sánh replication và durability với work queues.
