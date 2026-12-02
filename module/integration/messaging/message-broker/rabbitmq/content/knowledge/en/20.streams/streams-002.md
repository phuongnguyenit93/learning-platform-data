# Chọn stream cho lưu giữ lịch sử, phát lại và nhiều nhóm đọc

> **Chương:** Streams  
> **Bài học:** Chọn stream cho lưu giữ lịch sử, phát lại và nhiều nhóm đọc  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, hiểu exchange, queue, binding, routing và gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Bài toán: cùng một lịch sử sự kiện phục vụ nhiều nhu cầu

Một hệ thống thương mại phát sự kiện `order.created`, `order.paid` và `order.cancelled`. Ba bộ phận cần xem các sự kiện ấy:

- **Fulfillment:** xử lý đơn mới gần thời gian thực.
- **Analytics:** tổng hợp đơn theo ngày, đôi khi cần tính lại báo cáo tháng trước.
- **Fraud/audit:** lưu vết và tái dựng diễn biến một đơn khi điều tra.

Với một **work queue** thông thường, khi một message được consumer xử lý và ACK, message bị loại khỏi queue; nhiều workers cùng đọc một queue theo mô hình **competing consumers**, mỗi delivery chủ yếu thuộc về một worker. Muốn ba bộ phận đều có bản sao, hệ thống thường bind ba queues vào exchange. Muốn analytics đọc lại lịch sử đã ACK, phải có một kho lưu lịch sử khác hoặc cơ chế tạo lại events.

**RabbitMQ Stream** là một lựa chọn khác: message được append vào **log trên disk**; việc đọc **không xóa message**, nên nhiều consumers có thể đọc độc lập từ các offsets khác nhau. Lịch sử vẫn chịu **retention** và khả năng lưu trữ thực tế, không phải vô hạn.

```mermaid
flowchart LR
    P["Order service\nlogical event IDs"] --> E["RabbitMQ Stream\norders.history"]
    E --> L["Append-only replicated log\n0,1,2,..."]
    L --> F["Fulfillment\ncursor near tail"]
    L --> A["Analytics\ncursor older / replay"]
    L --> U["Audit/Fraud\nindependent cursor"]
    A -->|"rebuild projection"| DB[("Analytics DB")]
    F -->|"business effects"| FD[("Fulfillment DB")]
```

**Câu hỏi kiến trúc của bài:** khi nào stream đáng được chọn thay classic/quorum queue, làm sao chọn retention và vị trí bắt đầu đọc, và làm thế nào hỗ trợ **nhiều nhóm đọc độc lập** mà không lẫn “offset tracking” với “business exactly-once”?

### 1.1 Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích RabbitMQ stream là **persistent, replicated, append-only log** với **non-destructive reads**.
2. Phân biệt stream với classic/quorum queue qua lifetime của message, consumer ACK, replay, DLX, TTL, priority và workload.
3. Đặt được câu hỏi quyết định: **cần lịch sử đọc lại không, bao lâu, bao nhiêu nhóm, throughput, compliance và replay window?**
4. Hiểu và sử dụng vị trí đọc `first`, `last`, `next`, offset số, timestamp và interval; giải thích các bẫy ở chunk boundaries.
5. Thiết kế cursor/offset **riêng cho mỗi nhóm đọc**, biết rằng nhiều instances cùng tên không mặc nhiên là một load-balanced consumer group.
6. Chọn retention theo `max-age` và `max-length-bytes`, tính dung lượng sơ bộ và hiểu xóa dữ liệu theo **segment**.
7. Phân biệt **server-side offset tracking** của RabbitMQ Stream protocol với quản lý offset bên ngoài và `x-stream-offset` của AMQP 0-9-1.
8. Thực hành native Stream Java Client qua TCP `5552`: publish có confirmations, đọc lại từ đầu, tạo hai tên reader độc lập, lưu offset và tiếp tục sau restart.
9. Hiểu lúc nào cần **super stream** để phân vùng/tăng thông lượng và các giới hạn ordering theo partition.
10. Thiết kế consumer idempotent, checkpoint **sau business processing** và replay an toàn dù offset bị lưu chậm hoặc bị retention cắt.
11. Giám sát stream disk usage, offset lag, slowest reader, producer confirms, retention deletion và capacity/SLO.
12. Xây dựng runbook khi reader không theo kịp retention, stream unavailable, publisher outcome UNKNOWN hoặc cần rebuild dữ liệu.

### 1.2 Tiêu chí nghiệm thu

Trong lab, publish ba events vào `lab.streams.002.orders`, chạy reader **analytics-v1** từ `first` thấy ba events; chạy reader **audit-v1** độc lập từ `first` cũng thấy cùng ba events. Reader analytics lưu offset rồi khi chạy lại sẽ tiếp tục từ sau offset đã lưu. Một reader replay không có tên/tracking có thể đọc lại từ đầu **mà không làm stream mất message**. Reader `next` chỉ đợi events **mới được append sau khi subscribe**.

**Kết luận cần diễn đạt đúng:** “Hai nhóm đọc đã đọc cùng history” là kết quả mong muốn; không thể suy “đã exactly-once cập nhật database” chỉ từ việc broker lưu offset hoặc producer được confirm.

## 2. Stream là log được append và đọc không phá hủy

RabbitMQ Streams được giới thiệu từ RabbitMQ 3.9. Stream là một cấu trúc dữ liệu **persistent, replicated**, trong đó producer **append** messages, broker gán **offset** theo vị trí trong log, consumer attach ở một vị trí và đọc tiến về cuối. Consumer có thể chủ động quay lại vị trí cũ khi dữ liệu còn được retention giữ.

```mermaid
flowchart LR
    P["Producer"] --> O0
    subgraph HIST ["Stream: lab.streams.002.orders"]
      direction LR
      O0["offset 0\nE0"] --> O1["offset 1\nE1"]
      O1 --> O2["offset 2\nE2"]
      O2 --> O3["offset 3\nE3"]
      O3 --> O4["offset 4\nE4"]
    end
    O0 --> R1["Reader A\nstarts at 0"]
    O3 --> R2["Reader B\nstarts at 3"]
    O4 -.-> R3["Reader C\nwaits for next"]
```

**Lưu ý sơ đồ:** offsets 0..4 là ví dụ đơn giản. Trong Stream protocol, offset **tăng đơn điệu nhưng có thể không liên tiếp** khi có entries metadata/offset tracking hoặc các dạng records khác. Không nên đồng nhất “offset 500” với “message thứ 501”.

### 2.1 Đọc message không xóa nó

```text
T0: producer append E0, E1, E2
T1: fulfillment đọc E0..E2 và cập nhật DB
T2: analytics bắt đầu từ offset đầu, đọc lại E0..E2
T3: audit bắt đầu sau, cũng đọc E0..E2
T4: analytics rebuild projection, đọc E0..E2 lần nữa

Đúng: các reader độc lập, miễn dữ liệu chưa bị retention xóa.
Sai: ACK của fulfillment sẽ xóa E0..E2 khỏi stream.
```

**Phạm vi “không xóa”:** consume/ACK không trực tiếp remove message như work queue, nhưng stream **không phải nơi lưu vô hạn**. Retention `max-age`/`max-length-bytes` có thể xóa **các segment cũ**; xóa stream/administrative actions cũng có thể xóa toàn bộ dữ liệu.

### 2.2 Consumer offset khác message ID

| Khái niệm | Ý nghĩa | Không phải |
|---|---|---|
| **Stream offset** | Vị trí của record trong log tại stream/partition. | Business event ID; không bảo đảm liên tiếp. |
| **Consumer name / cursor** | Danh tính offset tracking của một logic reader cho một stream. | Bằng chứng database đã commit. |
| **Stored offset** | Vị trí reader đã checkpoint để lần sau tiếp tục. | Message bị xóa; dấu exactly-once xuyên DB. |
| **Event ID** | Định danh nghiệp vụ ổn định của logical event. | Stream offset, RabbitMQ delivery tag. |
| **Publishing ID** | Số trình tự producer sử dụng với producer name để dedupe stream publish. | Event ID mà consumer tự động đọc từ body. |
| **Partition key** | Khóa route vào partition trong super stream. | Thứ tự tuyệt đối trên mọi partitions. |

Một event có thể xuất hiện ở nhiều offsets nếu producer retry mà không dùng đúng publisher deduplication. Một offset cụ thể cũng chỉ có ý nghĩa **bên trong stream/partition đó**, không phải global sequence cho toàn bộ cluster.

### 2.3 Vì sao không gọi stream là “quorum queue để lâu”?

Quorum queue dùng Raft và có nhiều replica, nhưng hướng đến **queue semantics**: messages cuối cùng được ACK và loại khỏi queue, hỗ trợ retry/dead-letter và xử lý cạnh tranh giữa workers. Stream cũng replicated, nhưng thiết kế cho **append-only history**, nhiều readers và replay. Hai loại cùng dùng replication **không có nghĩa chung semantics** của consumer.

## 3. So sánh classic queue, quorum queue và stream

| Tiêu chí | Classic queue | Quorum queue | Stream |
|---|---|---|---|
| Đơn vị trừu tượng | Work queue truyền thống. | Raft-replicated work queue. | Append-only persistent log. |
| Sau consumer ACK thành công | Message được xóa khỏi queue. | Message được xử lý, loại khỏi queue state. | Message **vẫn còn** đến khi retention/delete. |
| Replay lịch sử đã xử lý | Không có qua queue đó; cần nguồn khác. | Không có qua queue đó; cần nguồn khác. | **Có**, nếu segments còn lưu. |
| Nhiều người cùng cần toàn bộ events | Dùng exchange + nhiều queues. | Dùng exchange + nhiều quorum queues. | Nhiều independent readers một stream. |
| Cách phân phối work | Competing consumers. | Competing consumers, nhiều failure controls. | Readers độc lập; single active/partitioning nếu muốn chia việc. |
| Offset/cursor | Không phải mô hình lịch sử. | Không phải mô hình lịch sử. | Offset theo stream/partition. |
| Producer confirms | Có. | Có, với replication semantics. | Có, kể cả native stream confirmations. |
| Replication mặc định | Không cùng kiểu multi-member quorum. | Raft group theo queue. | Stream replicas; availability/safety phụ thuộc topology. |
| TTL cho từng message | Có theo loại/cấu hình. | Có theo loại/cấu hình. | **Không cùng cơ chế**; dùng retention của log. |
| DLX và poison handling kiểu queue | Có. | Có, quorum delivery limit và DLX. | **Không hỗ trợ DLX semantics truyền thống**. |
| Priority | Có tùy classic config. | Không phải kiểu priority queue tổng quát. | **Không hỗ trợ message priority**. |
| Retention theo thời gian/dung lượng log | Không phải mục tiêu chính. | Không phải non-destructive history log. | `max-age` và `max-length-bytes`, theo segments. |
| Truy cập bằng AMQP 0-9-1 | Có. | Có. | Có, với stream caveats. |
| Native Stream protocol/TCP 5552 | Không. | Không. | Có khi bật `rabbitmq_stream` plugin. |
| Thường phù hợp | Task queues đơn giản. | Task queues cần HA/data safety/retry. | History, replay, audit stream, nhiều projections, high-throughput fan-out. |

**Đừng biến bảng thành quy tắc tuyệt đối:** có thể dùng RabbitMQ exchange để fan-out tới **nhiều queues** rồi lưu audit ở DB. Lúc đó stream không nhất thiết là lựa chọn đúng nếu history là ít event, retention dài hơn năng lực broker, cần DLX/TTL/priority theo message hoặc tổ chức đã có durable event store khác.

### 3.1 Các câu hỏi trước khi chọn

1. **Có bắt buộc người đến sau đọc lại events cũ?** Nếu có, stream có lợi thế rõ.
2. **Bao nhiêu reader groups cần mỗi event?** Một work queue không tự broadcast tới nhiều nhóm; stream cung cấp independent cursors.
3. **Có cần “ACK xong biến mất” hay cần “đọc xong vẫn còn”?** Đây là khác biệt lớn nhất.
4. **Cần đọc trong bao lâu?** 1 giờ, 7 ngày, 90 ngày, nhiều năm? Dung lượng và retention quyết định khả năng.
5. **Reader chậm nhất có thể tụt bao xa?** Nếu chậm hơn retention, sẽ mất phần lịch sử khỏi broker.
6. **Cần DLX/poison delivery limit/priority/per-message TTL?** Nếu bắt buộc, task queue thường tự nhiên hơn.
7. **Một log partition có đủ throughput?** Nếu không, cân nhắc super stream/partition key.
8. **Cần ordering nào?** Stream bảo toàn log order **trong một partition**, không tự bảo toàn xử lý song song trên toàn workflow.
9. **Có cần kết hợp external business DB?** Offset checkpoint không tạo distributed transaction; phải idempotent/transactional.
10. **Ai chịu trách nhiệm quản lý retention, metadata, quota, restore và audit?** Stream không là data warehouse vô hạn.

## 4. Decision tree: chọn stream hay queue?

```mermaid
flowchart TD
    A["Một logical event phát sinh"] --> B{"Nhiều nhóm cần đọc cùng lịch sử\nhoặc cần replay sau nhiều ngày?"}
    B -->|"Không"| C{"Cần HA/retry/DLX cho\ncompeting workers?"}
    C -->|"Có"| D["Quorum queue"]
    C -->|"Không"| E["Classic queue khi phù hợp"]
    B -->|"Có"| F{"Retention có thể chứa\nreplay horizon và disk budget?"}
    F -->|"Không"| G["External event store / object storage\nvà queue chỉ làm delivery"]
    F -->|"Có"| H{"Cần DLX/priority/message TTL\ntruyền thống làm yêu cầu chính?"}
    H -->|"Có"| I["Xem lại hybrid stream + work queues\nhoặc fan-out nhiều queues"]
    H -->|"Không"| J{"Một stream partition đủ throughput?"}
    J -->|"Có"| K["RabbitMQ Stream"]
    J -->|"Không"| L["Super Stream / partitioning\nchọn stable partition key"]
```

### 4.1 Ví dụ nên chọn stream

**Rebuild analytics:** ứng dụng cập nhật projection dashboard, phát hiện một phép tính trong tháng trước sai. Với history còn trên stream, có thể chạy reader `analytics-rebuild-v2` từ offset/timestamp cũ, xây projection mới rồi cutover sau đối soát.

**Fraud detector mới:** một nhóm security được triển khai sau khi hệ thống đã có dữ liệu. Nó có thể bắt đầu đọc events từ `first` hoặc timestamp 7 ngày trước mà không ảnh hưởng fulfillment consumer.

**Debug sản xuất:** replay một time window vào **isolated staging projection** để tái hiện lỗi, với quyền truy cập và masking phù hợp. Không replay trực tiếp vào payment side effect có thể charge lại.

### 4.2 Ví dụ thường nên chọn queue

**Gửi email transactional một lần** có retry budget, dead-letter và worker pool. Giữ mỗi email 90 ngày trong một log chỉ để gửi email có thể tốn disk hơn cần thiết; một quorum queue và audit ở DB thường đơn giản hơn.

**Job cập nhật tồn kho** với DLX/poison handling cần ranh giới “one worker processes the task”, manual ACK rồi loại bỏ. Quorum queue tự nhiên hơn nếu không có yêu cầu replay lịch sử.

**Ưu tiên job mức cao** bằng priority queues hoặc phân luồng queues. Stream không hỗ trợ priority ordering kiểu classic queue.

### 4.3 Hybrid là lựa chọn có chủ đích

```mermaid
flowchart LR
    P["Producer"] --> S[("History Stream\norders.history")]
    S --> R["Projection updater\nidempotent"]
    S --> W["Task dispatcher"]
    W --> Q[("Quorum work queue\nretry, DLX, manual ACK")]
    R --> DB[("Read model DB")]
    Q --> C["Side-effect worker"]
    C --> API["Partner API"]
```

Stream phục vụ history/replay, quorum queue phục vụ work queue và retry. Tuy nhiên hybrid **thêm một bước phát message**; cần transactional outbox/publisher confirms ở điểm bàn giao từ stream sang queue nếu tính bền vững quan trọng, không tự giả định publish chuyển tiếp atomic.

## 5. Lưu giữ lịch sử: offset, segments và retention

### 5.1 Stream không xóa message khi reader tiến lên

Stream được lưu dưới dạng log trên disk, chia thành **segments**, mỗi segment có index để tra offset/timestamp. Đọc không làm xóa records cũ. Khi retention có hiệu lực, broker loại **những segments cũ** để kiểm soát dung lượng/tuổi dữ liệu.

```mermaid
flowchart LR
    S1["Segment 1\nold offsets"] --> S2["Segment 2\nmiddle"] --> S3["Segment 3\nrecent"]
    RET["Retention max-age / max-length-bytes"] -.->|"Delete old whole segments"| S1
    R["Slow reader\nstill needs segment 1"] -.-> S1
    CAP["Fast reader at tail"] --> S3
```

**Bẫy lớn:** reader còn checkpoint trong segment sắp bị xóa **không ngăn stream retention**. Khi quay lại, reader có thể chỉ bắt đầu từ **offset sớm nhất còn khả dụng**; phần lịch sử đã xóa khỏi stream không khôi phục được từ cursor. Nếu phải bảo đảm người đọc chậm nhất không bỏ sót, chọn retention đủ lớn hoặc lưu archive bên ngoài.

### 5.2 Hai tham số chính

| Thiết lập | Ý nghĩa | Ví dụ |
|---|---|---|
| `x-max-age` hoặc policy `max-age` | Giữ log tối đa theo tuổi segment/message theo semantics retention. | `7D`, `24h`. |
| `x-max-length-bytes` hoặc policy `max-length-bytes` | Giới hạn tổng dung lượng log theo size budget. | `1073741824` (xấp xỉ 1 GiB). |
| `x-stream-max-segment-size-bytes` | Kích thước mục tiêu segment, ảnh hưởng mức hạt retention. | `100000000` (~100 MB). |

Có thể kết hợp **age và size**; khi một điều kiện yêu cầu bỏ segments cũ thì **replay horizon thực tế** có thể ngắn hơn giá trị còn lại. Policy có thể ưu tiên hơn queue arguments tùy thiết lập và được cập nhật động; hãy kiểm tra **effective settings** thay vì chỉ đọc DDL ban đầu.

### 5.3 Không kỳ vọng xóa đúng từng message khi hết tuổi

Retention được áp dụng theo **các segment đã đóng/đủ điều kiện**, nên `max-age=7D` không phải đồng hồ hẹn giờ chính xác tới từng message. Segment hiện hành vẫn được giữ trong một số tình huống; khi stream ít traffic, segment chưa rollover, dữ liệu có thể lưu lâu hơn kỳ vọng. Ngược lại khi size limit chạm trước max-age, dữ liệu cũ có thể bị loại trước bảy ngày.

**Không dùng retention như chứng cứ pháp lý “mọi dữ liệu đều đã xóa sau đúng 7 ngày”** nếu chưa có cơ chế xóa/verification theo policy và biết hạn chế segment.

### 5.4 Ước tính dung lượng trước khi chọn

Giả sử:

- `r` = số events/giây.
- `s` = kích thước trung bình của một event tính theo bytes (**bao gồm** serialization/headers theo ước tính).
- `T` = thời gian lưu dự kiến tính bằng giây.
- `k` = số replicas.
- `h` = hệ số overhead/segment/index và capacity headroom.

Dung lượng cơ sở:

\[
B_{\text{logical}}\approx r\times s\times T
\]

Dự phòng vật lý sơ bộ:

\[
B_{\text{cluster}}\approx B_{\text{logical}}\times k\times h
\]

Ví dụ 500 events/s, 1 KiB/event, 7 ngày:

\[
500\times1024\times(7\times86400)=309{,}657{,}600{,}000\ \text{bytes}
\]

Tương đương xấp xỉ **288 GiB logical**; ba replicas cần **ít nhất khoảng 864 GiB** trước index/headers/overhead/headroom, theo phân bố storage và dữ liệu khác trong cluster.

**Bảng kiểm dung lượng:** cần xét write amplification, disk fsync/page cache, multi-stream co-location, reserved disk, retention segment size, egress network cho nhiều readers, replay bursts và HA failure domains. Không chọn retention chỉ vì một ổ disk hôm nay còn trống.

### 5.5 Slowest reader là một cam kết dịch vụ

```text
Stream giữ lịch sử từ T0 tới T7 theo max-age=7D.
Analytics xử lý theo kịp, cursor nằm T7.
Audit bị dừng 10 ngày, cursor còn tại T-3.
Audit restart -> phần lịch sử T-3..T0 không còn trên broker.
Kết luận: "offset cũ còn lưu" != "events cũ còn sẵn để đọc".
```

Nếu yêu cầu replay 30 ngày sau incident, retention bảy ngày không đủ. Giải pháp: lưu 30+ ngày với disk budget phù hợp, hoặc archiving sang object storage/data lake rồi có công cụ backfill, hoặc chấp nhận mất history theo business contract.

## 6. Bắt đầu đọc: first, last, next, số offset, timestamp, interval

### 6.1 Điểm attach có ý nghĩa khác nhau

| Offset specification | Khi sử dụng | Cần nhớ |
|---|---|---|
| `first` | Đọc từ record đầu tiên **còn giữ lại**. | Không bao gồm segments đã bị retention xóa. |
| `last` | Attach ở **chunk cuối đã ghi**, có thể đọc một số messages hiện có. | **Không tương đương** `next`; chunk là nhiều messages. |
| `next` | Chỉ nhận records append **sau lúc subscribe**. | Không được dùng để “replay mọi records đang có”. |
| Số offset | Backfill từ vị trí biết trước. | Có thể không liên tiếp hoặc đã hết retention. |
| Timestamp | Backfill từ gần một mốc thời gian broker ingest. | Có thể attach ở chunk boundary và nhận messages sớm hơn mốc. |
| Relative interval | Đọc lại khoảng gần đây, ví dụ một giờ. | Có ngữ nghĩa attach theo broker, không bảo đảm exactly timestamp. |

### 6.2 Ví dụ AMQP 0-9-1 `x-stream-offset`

Khi khai báo stream qua AMQP với `x-queue-type=stream`, consumer có thể truyền argument:

```java
Map<String, Object> args = Map.of(
    "x-stream-offset", "first"
);

channel.basicQos(100); // Per-consumer QoS, global=false
channel.basicConsume(
    "lab.streams.002.orders",
    false, // manual ACK (credit flow; not delete)
    args,
    (consumerTag, delivery) -> {
        try {
            process(delivery.getBody());
            channel.basicAck(
                delivery.getEnvelope().getDeliveryTag(),
                false);
        } catch (Exception failure) {
            // Application policy; don't create a requeue hot loop.
        }
    },
    consumerTag -> { });
```

`process(...)` là logic ứng dụng cần cung cấp; code trên **minh họa** API callback, không phải project Java standalone. Trong AMQP stream, `basicAck` cần cho **credit/flow control**, **không có nghĩa message bị xóa khỏi log**. `basicQos` phải được cấu hình; tránh `global=true` vì stream không hỗ trợ global QoS.

### 6.3 Offset số không nhất thiết là số thứ tự message

Offset là vị trí log; records metadata như persisted consumer offset có thể chiếm vị trí trong stream storage. Vì vậy offsets có thể **không liên tiếp**. Một consumer nhận offsets 0,1,4 không chứng minh có hai business messages đã mất; cần kiểm tra storage layout, filtering và các record types theo client protocol.

### 6.4 Native client và offset lưu trước đó

Native Stream client có `OffsetSpecification.first()`, `next()`, `last()`, `offset(long)` và `timestamp(...)`. Nếu dùng **named consumer với server-side offset tracking** và đã lưu offset, lần subscribe sau **có thể tiếp tục theo stored offset**, cho dù builder có `OffsetSpecification.first()`. Đó là cơ chế resume, không phải bug.

**Muốn replay từ đầu có chủ đích:** dùng reader **không có tên/không tracking** với `first()`, dùng tên tracking **mới** (độc lập), hoặc lập quy trình reset/rebuild checkpoint có audit. Không đổi tên của consumer thanh toán thật để vô tình thực hiện lại side effects.

## 7. Nhiều nhóm đọc độc lập — nhưng không mặc nhiên là Kafka consumer group

### 7.1 Ba logic readers, ba tiến độ

```text
Stream: orders.history (offsets 0 ... 10000)

fulfillment-v1:
  last processed: offset 9998
  cần tiếp tục gần tail

analytics-v1:
  last processed: offset 8700
  đang backfill

audit-v1:
  last processed: offset 3000
  đọc lại điều tra theo yêu cầu

Đọc của fulfillment KHÔNG xóa offset 3000 cho audit.
Checkpoint của analytics KHÔNG sửa checkpoint fulfillment.
```

**RabbitMQ Stream client** có server-side offset tracking dựa vào **consumer name trong stream**. Đây là một lựa chọn nhận diện **logical reader**: `analytics-v1` và `audit-v1` có cursors khác nhau.

**Nhưng:** đặt hai tiến trình cùng `name("analytics-v1")` không có nghĩa chúng tự chia đều messages như Kafka consumer group. Nếu muốn chỉ một instance active cho logical reader, dùng **Single Active Consumer (SAC)** với cấu hình phù hợp. Nếu cần song song theo khóa, dùng **super stream** để chia partitions.

### 7.2 Nhiều consumers và nhiều replicas

| Thiết kế | Tác động |
|---|---|
| Hai readers khác tên cùng một stream | Mỗi người có thể đọc mọi records, lưu tiến độ riêng. |
| Cùng logical reader có active + standby với SAC | Chỉ một active trong nhóm; standby nhận quyền khi active mất. |
| Nhiều non-SAC consumers cùng đọc stream | Có thể nhận cùng records; cần tự điều phối nếu không muốn duplicate effects. |
| Super stream nhiều partitions, mỗi partition một active consumer per group | Có thể scale-out consumption, giữ order trong từng partition. |
| Một stream duy nhất + một consumer single-thread | Dễ kiểm soát total order, throughput bị giới hạn bởi partition/processing. |

**Không nhầm fan-out và load-balancing:** fulfillment và audit **đều cần E1** là fan-out theo logical group. Hai replicas của fulfillment có thể cần **chỉ một replica xử lý E1** là load-sharing; một tên group mà không có SAC/partition coordination chưa tạo load-sharing đó.

### 7.3 Khi thêm một nhóm mới

Nếu `risk-v1` được tạo ngày thứ 10 của hệ thống và muốn xem 7 ngày trước, cần:

- Stream retention thực tế giữ đủ 7 ngày.
- Consumer có offset specification theo timestamp hoặc `first` trong phạm vi retention.
- Schema registry/serializer hỗ trợ tất cả schema versions trong window.
- Business read model tách biệt, không động vào fulfillment effects.
- Catch-up throughput đủ để theo kịp tail trước deadline.
- Monitoring lag/retention risk và permission giới hạn group mới.

**Đừng nói “thêm consumer là lịch sử tự xuất hiện”** nếu retention đã xóa hoặc quyền truy cập không có.

## 8. AMQP 0-9-1 stream access và native Stream protocol

RabbitMQ stream **là một loại queue resource** trong broker, có thể bind vào exchange như các queues khác. Nhưng nó cũng hỗ trợ một **binary protocol riêng** thông qua plugin `rabbitmq_stream`. Hai cách truy cập có cùng dữ liệu log nhưng **khác mức độ tính năng**.

```mermaid
flowchart LR
    AMQPP["AMQP Publisher\nTCP 5672"] --> EX["Exchange / binding"]
    EX --> STR[("Stream resource\norders.history")]
    AMQPC["AMQP Consumer\nx-stream-offset"] <-->|"AMQP 0-9-1\nTCP 5672"| STR
    NSP["Native Stream Publisher\nTCP 5552"] --> STR
    NSC["Native Stream Consumers\nnames, offset tracking"] <-->|"Stream protocol\nTCP 5552"| STR
```

| Khía cạnh | AMQP 0-9-1 / Core | Native Stream protocol + Java client |
|---|---|---|
| Port thông thường | `5672` (TLS tùy config `5671`). | `5552` (TLS thường `5551` khi cấu hình). |
| Broker plugin `rabbitmq_stream` | Không bắt buộc chỉ để khai báo/đọc stream qua AMQP theo core features. | **Bắt buộc** để bật stream protocol listener. |
| Publish | `basicPublish`, exchanges/bindings, publisher confirms. | Native producer builder, confirmations, stream routing APIs. |
| Consume | `basicConsume` với `x-stream-offset`; manual ACK/QoS. | Native consumer builder + `OffsetSpecification`. |
| Offset tracking | Ứng dụng quản lý checkpoint ngoài broker khi cần durable group state. | Server-side offset tracking theo named consumer **hoặc** external store. |
| Producer dedupe native | Không hỗ trợ stream-specific producer name/publishing ID dedupe qua core AMQP. | Có với stable producer name + publishing IDs. |
| Super streams | Không phải abstraction core AMQP. | **Có**, client hỗ trợ partitioned super streams. |
| Single Active Consumer stream | Cần đọc tài liệu capability theo protocol/version. | Hỗ trợ với named group + SAC. |
| Throughput features | AMQP interoperability. | Batching, compression, topology discovery, dedicated credit flow. |

**Chọn truy cập nào?** Nếu code Java/Spring AMQP hiện hữu chỉ cần **append + đọc từ first/next** và tự quản offset, AMQP có thể đủ. Nếu mục tiêu là **long-lived readers, replay, named offset tracking, super streams và producer deduplication**, native Stream client thường là lựa chọn tự nhiên hơn.

### 8.1 Tạo stream qua AMQP 0-9-1

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "stream",
    "x-max-age", "7D",
    "x-max-length-bytes", 1_073_741_824L
);

channel.queueDeclare(
    "lab.streams.002.orders",
    true,    // durable: stream luôn durable
    false,   // not exclusive
    false,   // not auto-delete
    args
);
```

**Không redeclare một classic/quorum queue cùng tên** với `x-queue-type=stream`. Queue type và một số arguments có equivalence requirements; một redeclaration không tương đương sẽ nhận `406 PRECONDITION_FAILED` và channel đóng. Để migrate cần topology/versioned names, dual write/replay plan và cutover, không đổi loại bằng cách sửa một annotation trong production.

### 8.2 Tạo stream bằng native client

```java
try (Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .username("guest")
        .password("guest")
        .build()) {

    environment.streamCreator()
        .stream("lab.streams.002.orders")
        .maxAge(Duration.ofDays(7))
        .maxLengthBytes(ByteCapacity.GB(1))
        .create();
}
```

Các lớp `Environment` và `ByteCapacity` thuộc thư viện `com.rabbitmq:stream-client`, **không** phải `com.rabbitmq:amqp-client`. Đây là đoạn ví dụ nằm trong class/method Java có imports phù hợp; chương trình hoàn chỉnh ở mục lab phía sau.

### 8.3 Cần bật plugin cho native protocol

```bash
# Chỉ trên node lab/đã được phê duyệt:
rabbitmq-plugins enable rabbitmq_stream

# Nếu muốn tích hợp thông tin stream trong Management:
rabbitmq-plugins enable rabbitmq_stream_management
```

Stream plugin dùng TCP `5552` theo default; stream clients có thể **khám phá leader/replica node addresses** và kết nối trực tiếp đến node thích hợp. Trong Docker/Kubernetes, hostname broker **advertise** cần resolvable từ client, không chỉ mở cổng `5552`. Lỗi điển hình là client connect được tới entry point nhưng bị đưa sang hostname nội bộ không truy cập được.

**Không expose 5552 ra Internet không có TLS/auth/ACL.** Các ports replication giữa RabbitMQ nodes phải phân biệt với client ports; xem Networking guide theo phiên bản.

### 8.4 Interoperability không đồng nghĩa semantics đồng nhất

Cùng một stream có thể được accessed qua AMQP 0-9-1 hoặc Stream protocol. Tuy nhiên:

- AMQP consumer vẫn cần manual ACK và QoS, nhưng ACK trong stream **phục vụ flow credit**, **không xóa message**.
- Named offset tracking và publishing dedupe là các tính năng stream-native.
- Không dùng `basic.get` như API “peek lịch sử” cho stream: dùng **subscription + offset**.
- AMQP message encoding/metadata có bridging; kiểm thử tương thích format khi một producer dùng native Stream, consumer dùng Spring AMQP.
- Việc stream hỗ trợ binding vào exchange **không tự tạo replay/group offset** cho queues thường bind cùng exchange.

## 9. Producer confirms và native publisher deduplication

### 9.1 Confirm callback là điều kiện cần, không phải “chỉ gửi là đủ”

Trong Stream Java Client, `producer.send(message, callback)` **bất đồng bộ**. Nếu process đóng ngay sau `send` mà không đợi confirm, message có thể chưa được broker lưu bền vững.

```java
CountDownLatch confirmed = new CountDownLatch(1);
AtomicBoolean success = new AtomicBoolean(false);

producer.send(
    producer.messageBuilder()
        .addData("event-001".getBytes(StandardCharsets.UTF_8))
        .build(),
    status -> {
        success.set(status.isConfirmed());
        confirmed.countDown();
    });

if (!confirmed.await(15, TimeUnit.SECONDS) || !success.get()) {
    throw new IllegalStateException(
        "Publish not positively confirmed; reconcile before retry");
}
```

**Timeout ≠ chắc chắn message chưa append.** Publisher có thể đã được broker confirm nhưng network làm callback không tới trước deadline. Với at-least-once workflow, retry có thể đưa cùng logical event vào log hai lần nếu không có dedupe.

### 9.2 Hai kiểu danh tính khác nhau

**Business event ID:** `evt-order-2026-0001`, bất biến cho logical event, được lưu trong payload/metadata; consumer dùng để dedupe tác động nghiệp vụ.

**Native stream publishing ID:** sequence number đi với **producer name** để broker lọc retry duplicate ở publish path. Publishing ID không tự trở thành field body; consumer muốn business ID vẫn phải nhận ID riêng trong message.

### 9.3 Native deduplication không tự bật khi không có producer name

```java
Producer producer = environment.producerBuilder()
    .stream("lab.streams.002.orders")
    .name("order-service-producer-v1")
    .build();

long publishingId = 42L;

producer.send(
    producer.messageBuilder()
        .publishingId(publishingId)
        .addData(body)
        .build(),
    confirm -> {
        if (!confirm.isConfirmed()) {
            // Log failed/unknown, retry preserving identity.
        }
    });
```

Để dedupe đúng cần **stable producer name** và publishing ID **tăng đơn điệu** theo một publisher logic; chỉ một publisher instance/thread sở hữu sequence cho một name tại một thời điểm. Nếu producer B dùng cùng name mà đã gửi ID 100 trước producer A gửi ID 99, broker có thể lọc ID 99 như bản cũ → **mất business event**. Không để nhiều writers tùy ý chia sẻ một producer name.

### 9.4 Sau producer restart

Một producer được định danh có thể truy vấn last publishing ID từ broker:

```java
Producer producer = environment.producerBuilder()
    .stream("lab.streams.002.orders")
    .name("order-service-producer-v1")
    .build();

long nextId = producer.getLastPublishingId() + 1L;
```

Nhưng phải đối chiếu với **nguồn sự thật của events** (ví dụ outbox DB). Không được tạo “event mới ID=nextId” mà bỏ qua một outbox row cũ chưa rõ trạng thái. Publishing IDs phải phản ánh thứ tự thật của logical source, không tạo gaps/misordering do nhiều threads hoặc multiple instances với cùng tên.

**Không trộn** client-assigned publishing IDs và application-assigned IDs trong cùng một producer nếu chưa hiểu cách sequence state hoạt động.

### 9.5 Tại sao broker dedupe vẫn chưa đủ cho business exactly-once?

- Dedupe chỉ trong phạm vi producer name/publishing ID của stream, không nhận diện **cùng logical event** từ hai producer names.
- Replay stream sẽ **chủ động đọc lại cùng event**, kể cả message chỉ append một lần.
- Consumer có thể COMMIT database rồi crash trước khi lưu checkpoint.
- Khi mở nhóm mới để rebuild, business code có thể chạy lại side effects nếu không tách read models.
- Khi source of truth có thêm producer outbox hoặc migration, có thể xuất hiện những events tương đương nhưng IDs khác.

**Vì vậy:** vẫn cần stable event ID, inbox/unique constraint và idempotent business handler; native dedupe là một lớp bảo vệ **publish path**, không phải chứng minh exactly-once toàn hệ thống.

## 10. Offset checkpoint và tính đúng đắn nghiệp vụ

### 10.1 Server-side offset tracking

Native Stream client có thể dùng consumer name và manual tracking:

```java
Consumer consumer = environment.consumerBuilder()
    .stream("lab.streams.002.orders")
    .name("analytics-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy().builder()
    .messageHandler((context, message) -> {
        processEvent(message);
        context.storeOffset();
    })
    .build();
```

`processEvent` là logic ứng dụng cần triển khai và bảo đảm **thực sự hoàn tất** trước khi checkpoint; đoạn code trên là skeleton, không phải chương trình compile độc lập.

**Caveat quan trọng:** thường không checkpoint sau **mỗi message** ở throughput production; lưu quá thường xuyên làm thêm metadata entries/disk writes. Có thể checkpoint theo batches/hàng trăm-hàng nghìn messages và flush interval, đổi lại restart có thể replay các records vừa xử lý nhưng chưa checkpoint. Chính vì vậy idempotency vẫn phải có.

### 10.2 Đặt checkpoint quá sớm có thể làm mất tác động nghiệp vụ

```text
SAI:
  nhận offset=500
  storeOffset(500)
  DB UPDATE thất bại / process crash
  restart ở offset >500
  -> event 500 không được business apply

ĐÚNG HƠN:
  nhận offset=500
  BEGIN DB transaction
    INSERT inbox(group,eventId) UNIQUE
    UPDATE business state
  COMMIT
  storeOffset(500)
  -> crash giữa COMMIT và storeOffset chỉ gây replay, không nhân đôi effect
```

Cần nói chính xác: server-side offset tracking và business DB **không atomic với nhau**. Luồng trên chủ động chọn **at-least-once replay + idempotent side effects** chứ không hứa “offset đúng tuyệt đối”.

### 10.3 Cấu trúc inbox cho nhiều reader groups

```sql
CREATE TABLE IF NOT EXISTS stream_consumer_inbox (
    reader_group varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    payload_sha256 char(64) NOT NULL,
    processed_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (reader_group, event_id)
);

CREATE TABLE IF NOT EXISTS stream_projection_rows (
    reader_group varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    order_id varchar(128) NOT NULL,
    observed_status varchar(32) NOT NULL,
    PRIMARY KEY (reader_group, event_id)
);
```

Trong **cùng DB transaction**, insert marker và cập nhật projection; nếu lỗi thì rollback cả hai. **Scope theo logical reader group** quan trọng: analytics và audit **đều cần một effect riêng** cho cùng event ID, không được dùng unique `event_id` toàn bộ hệ thống rồi chặn nhóm thứ hai.

### 10.4 External checkpoint cùng database có lợi thế gì?

Nếu consumer lưu **read model + checkpoint** trong **cùng DB transaction**, có thể xử lý atomic trong một database:

```sql
CREATE TABLE IF NOT EXISTS stream_group_offsets (
    reader_group varchar(100) NOT NULL,
    stream_name varchar(200) NOT NULL,
    last_processed_offset bigint NOT NULL,
    PRIMARY KEY (reader_group, stream_name)
);
```

```text
BEGIN SQL
  INSERT inbox(group,eventId) ON CONFLICT DO NOTHING
  IF new: UPSERT projection
  UPDATE stream_group_offsets
    SET last_processed_offset = max(last_processed_offset, currentOffset)
COMMIT SQL
```

Nhưng cần lưu ý:
- Nếu xử lý **song song** và checkpoint vượt qua một message còn lỗi ở offset nhỏ hơn, có thể **skip** event đó khi resume. Không dùng `max` một cách máy móc khi có out-of-order completion.
- Nếu event xử lý thất bại, không checkpoint vượt qua nó trừ khi được bàn giao bền vững vào một exception work queue/outbox theo contract.
- Khi dùng external DB store, native client có `subscriptionListener` để chọn `OffsetSpecification.offset(lastCommittedOffset+1)` ở mỗi lần subscribe; không bật server tracking đồng thời nếu không có nguyên tắc ưu tiên rõ.
- Offset liên quan **stream/partition và logical group**; super stream phải giữ offset **từng partition**.
- Khi source retention xóa offset cũ, DB checkpoint vẫn tồn tại nhưng message tương ứng không còn; cần phát hiện gap và xử lý từ archive.

### 10.5 Retention xóa dữ liệu **không** có “auto catch-up miracle”

Nếu reader checkpoint 1000, nhưng earliest retained offset bây giờ là 5000, restart không thể đọc lại 1001..4999 từ stream. Tùy protocol, attach có thể bị clamp về đầu log còn giữ hoặc trả lỗi/giới hạn theo version/client; **đừng coi restart chạy lại được là chứng minh không mất dữ liệu**.

Mô hình chịu trách nhiệm **detect gap** bằng metrics/metadata, đối soát sự kiện từ source/archive, báo data-loss/partial-rebuild theo business SLA. Không ghi “processed” cho những events không thực sự nhận được.

## 11. Replay: thiết kế để đọc lại an toàn

### 11.1 Có ba mục đích replay khác nhau

1. **Resume sau crash:** cùng reader group tiếp tục từ stored offset; dữ liệu vừa xử lý có thể replay nếu checkpoint lag.
2. **Backfill khoảng lịch sử:** reader mới attach từ timestamp/offset để bổ sung những events đã có.
3. **Rebuild projection:** tạo bảng projection v2 hoặc isolated shadow environment, quét lại nhiều ngày/tháng rồi cutover.

Mỗi mục đích có **phạm vi side effect** khác nhau. Không dùng “replay” như một lệnh làm lại thanh toán, gửi email, hoặc giao hàng nếu nghiệp vụ cấm lặp.

### 11.2 Rebuild một analytics projection v2

```mermaid
flowchart TD
    S[("Stream log\nretained history")] --> OLD["analytics-v1\nproduction projection"]
    S --> NEW["analytics-rebuild-v2\nfrom first/timestamp"]
    NEW --> SHADOW[("projection_v2")]
    SHADOW --> VERIFY["Compare counts, sums,\nwatermark, schema version"]
    VERIFY -->|"Pass"| CUT["Read switch / cutover"]
    VERIFY -->|"Fail"| FIX["Repair mapping, replay isolated"]
    CUT --> MON["Monitor v2, keep rollback plan"]
```

**Quy trình:**

1. Xác định source event types/schema versions và expected time window.
2. Kiểm tra stream retention thực tế bao phủ toàn window, không chỉ policy khai báo.
3. Tạo **reader identity mới** và bảng target riêng (shadow projection); không reset checkpoint production đang chạy.
4. Tách tất cả **external side effects** khỏi rebuild job; chỉ ghi read model/báo cáo.
5. Replay từ `first`/timestamp; kiểm tra offset gap và những events schema cũ.
6. Bắt kịp tail, đo lag và tính nhất quán với source-of-truth.
7. Cutover traffic đọc sau khi reconcile/bằng chứng đúng, giữ khả năng rollback.
8. Dọn reader group, shadow data, checkpoint theo retention/audit policy; không xóa stream gốc để “giải phóng” ngay.

### 11.3 Replay không phải tự động re-delivery lỗi kiểu queue

Trong work queue, `NACK requeue=true` có thể đưa message tới consumer khác theo retry semantics; DLX giữ poison messages. Stream reader **tự quyết định vị trí đọc**. Khi gặp poison event ở offset 500:

- Nếu bỏ qua và checkpoint 501, bạn có thể làm mất business effect của 500.
- Nếu cứ xử lý lại offset 500 ngay, có thể tạo **hot loop**.
- Nếu ghi record 500 vào **durable quarantine DB/work queue** trong transaction và cho phép advance theo business policy, cần lưu bằng chứng payload/offset/schema/error/owner.
- Nếu yêu cầu không được skip, **pause logical group**, alert, fix schema/consumer rồi replay từ checkpoint.

**Không áp dụng thẳng** `basicReject(requeue=false)` và DLX semantics của quorum queue cho stream: streams không có DLX/poison handling cùng mô hình.

### 11.4 Replay và GDPR/PII

Một stream giữ history đồng nghĩa giữ nhiều payload cũ. Kiểm tra: secrets/PII có nằm trong event body không; ai có quyền tạo reader `first`; độ dài retention; encryption at rest/in transit; log sanitation; right-to-erasure và data classification. Nếu dữ liệu cần xóa riêng một người ngay lập tức, append-only retention theo segments có thể không đáp ứng được mà thiếu cryptographic deletion/tokenization hoặc kho chuyên dụng.

## 12. Khi một stream không đủ: super streams và thứ tự

### 12.1 Một stream partition có giới hạn scaling

Một stream thông thường có **một log order**. Tăng số readers khác tên tạo **fan-out** nhưng không tự phân phối workload của một read model thành nhiều partitions. Nếu event rate hoặc projection update capacity vượt khả năng một partition/active reader, có thể dùng **super stream**.

Super stream là một **logical stream gồm nhiều stream partitions**, được client stream-native quản lý, dựa trên topology exchange/queue/bindings. Producer dùng partition/routing key để chọn partition; consumer group có thể xử lý partitions song song.

```mermaid
flowchart LR
    P["Producer\npartition key=orderId"] --> X["Super stream routing"]
    X --> S0[("orders-0\nordered offsets")]
    X --> S1[("orders-1\nordered offsets")]
    X --> S2[("orders-2\nordered offsets")]
    S0 --> C0["Reader group A\npartition 0"]
    S1 --> C1["Reader group A\npartition 1"]
    S2 --> C2["Reader group A\npartition 2"]
```

### 12.2 Ordering là **theo partition**, không toàn cục

Với stable partition key `orderId`, events của một đơn thường được đưa vào cùng partition để giữ thứ tự append trong partition đó. Nhưng:

- Không có **một offset global** cho toàn super stream; mỗi partition có offset riêng.
- Events của order A và B ở các partitions khác nhau có thể được xử lý không theo một thứ tự tổng quát.
- Repartitioning khi tăng số partitions có thể làm mapping key→partition thay đổi, cần migration/ordering plan.
- Các callbacks song song trong **một partition** vẫn có thể hoàn tất out of order nếu ứng dụng tự dispatch tasks; bảo toàn append order không tự bảo toàn completion order.
- Nếu business cần strict total order across all events, parallel partitions có thể không phù hợp.

### 12.3 Single Active Consumer hỗ trợ continuity, không tạo distributed transaction

SAC với named consumer khiến một instance active theo group/stream hoặc partition, standby thay thế khi active chết. Nhưng:

- Active có thể DB COMMIT rồi crash trước checkpoint → successor replay event.
- Consumer group vẫn cần idempotent read-model writes.
- Với external checkpoint, ứng dụng phải cung cấp đúng offset khi partition trở thành active; có thể dùng `consumerUpdateListener`.
- Standby failover có delay; không tự bảo đảm zero duplicates.
- Reader group tên dùng cho SAC không đồng nghĩa broker bỏ qua những events nhóm đó đã đọc nếu chưa checkpoint đúng.

### 12.4 Khi nào không dùng super stream?

Nếu throughput hiện tại chỉ vài trăm messages/s và cần một total order đơn giản, super stream làm tăng số partitions/checkpoints/routing complexity không cần thiết. Bắt đầu với **một stream**, đo publish/consume throughput, disk IO, replay lag và requirements; chỉ partition khi scale và ordering trade-off được định lượng.

## 13. Replication, safety, availability và độ dài lịch sử

Streams là persistent/replicated và dùng cơ chế majority để bảo vệ dữ liệu trong failure model. Nhưng **có đủ replica không đồng nghĩa luôn available** khi mất leader, không có majority, disk đầy hoặc network phân vùng. Stream cũng không phải backup vĩnh viễn.

| Tình huống | Điều kỳ vọng | Lưu ý ứng dụng |
|---|---|---|
| Healthy leader/replicas | Append/read theo protocol bình thường. | Confirm + group offset tracking. |
| Một replica offline nhưng majority còn | Có thể tiếp tục và catch up sau. | Monitoring replication/member health. |
| Leader đổi | Có cửa sổ gián đoạn/recovery. | Retry idempotent publish, consumer reconnect/resume. |
| Mất majority của stream | Có data trên disk vẫn có thể không serve. | Khôi phục network/members, không force-copy minority. |
| Publish confirm lost | Outcome **UNKNOWN**. | Stable event ID/native dedupe/outbox. |
| Reader checkpoint lost/lag | Replay một số events. | Idempotent business processing. |
| Retention xóa old segments | Replay old offsets không còn. | Archive và data-loss gap detection. |
| Stream bị delete hoặc data dir mất | Replication không thay backup/DR. | Backup/restore, source-of-truth rebuild. |
| Disk pressure | Retention may not free space ngay theo chunk/segments. | Alerts và capacity headroom. |

**Không nhập nhằng với quorum queue:** cả hai có concepts leader/replica/majority, nhưng stream có **non-destructive read** và **retention**, quorum queue hướng tới work queue ACK semantics, dead-letter và retry.

### 13.1 Broker durability không bao database nghiệp vụ

Một message publisher-confirmed tồn tại trong stream không chứng minh analytics DB đã COMMIT. Nếu ứng dụng đọc rồi cập nhật DB, checkpoint quá sớm vẫn làm mất effect; checkpoint quá muộn làm replay. Đó là lý do consumer inbox/outbox, idempotency và business reconciliation **vẫn cần** ngay cả khi stream được replicate.

### 13.2 Retention và DR có thể mâu thuẫn

Replay từ broker chỉ khả thi trong **window còn dữ liệu**. Backup của stream không nên thay một backup của source-of-truth domain DB, và việc restore log/consumer offsets cần được thiết kế theo recovery point objectives. Khi cần lưu tài chính/kiểm toán nhiều năm, stream + object storage archive/event store có thể tốt hơn đẩy retention nhiều năm lên broker chung.

## 14. Quan sát thiết kế stream trước khi triển khai lab

Một số giả định phải được chốt trước khi coding:

| Quyết định | Mẫu chọn cho lab | Production cần kiểm tra |
|---|---|---|
| Stream name | `lab.streams.002.orders` | Naming convention, vhost, ACL, ownership, lifecycle. |
| Retention | 7 ngày và 1 GiB | Peak rate, size, disk replicas, replay SLA, compliance. |
| Group names | `analytics-v1`, `audit-v1` | Stability/versioning, one active per group, checkpoint scope. |
| Producer | Unnamed trong lab để nhìn duplicates nếu publish lại. | Stable name/publishing ID nếu bật broker dedupe. |
| Native port | `5552` | Advertised host/port, TLS, discovery and load balancer. |
| Replay | `first`/numeric/`next` | Archived history, migration, side-effect isolation. |
| Consumer processing | In payload + stored offset cho demo. | DB transaction, idempotent inbox, partition-aware checkpoints. |
| Failure strategy | Lab không fault-inject production. | Unknown outcomes, retries, SLA, on-call runbook. |

Mục đích lab **không** là chứng minh production exactly-once, mà là thấy bằng chứng **một log có nhiều readers độc lập và có replay**. Các ví dụ nâng cao sau sẽ nối thêm caveats về dữ liệu nghiệp vụ, retention và tính nhất quán.

## 15. Lab environment: RabbitMQ Stream protocol trên máy thử nghiệm

### 15.1 Phạm vi và điều kiện an toàn

Lab chỉ dùng **một RabbitMQ node local** để minh họa offset/history/replay. **Không** dùng nó để đánh giá HA/majority availability: một node đơn lẻ không chịu được node failure. Dùng vhost/stream có prefix `lab.streams.002` và dữ liệu event giả.

Cần Java 17+, Maven 3.9+ (hoặc Maven Wrapper), Docker Engine hoặc RabbitMQ dev node có quyền bật plugin, port localhost `5552` trống, cùng các port `5672`/`15672` nếu cần AMQP/Management.

**Nếu dùng cluster/Kubernetes**, cấu hình advertised host/port đúng với địa chỉ từ phía client; demo một node không phản ánh tình huống nhiều replicas/failover.

### 15.2 Dựng broker test qua Docker

**Bash trên Linux/macOS:**

```bash
# Chỉ lab: tên container và volume riêng để giữ history.
docker run -d --name lab-streams-002 \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v lab_streams_002_data:/var/lib/rabbitmq \
  rabbitmq:4-management

docker exec lab-streams-002 \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management

docker exec lab-streams-002 rabbitmq-diagnostics listeners
```

**Windows PowerShell:** dùng dấu backtick (ký hiệu nối dòng) ở cuối mỗi dòng lệnh:

```powershell
docker run -d --name lab-streams-002 `
  -p "127.0.0.1:5552:5552" `
  -p "127.0.0.1:5672:5672" `
  -p "127.0.0.1:15672:15672" `
  -e "RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS=-rabbitmq_stream advertised_host localhost" `
  -v "lab_streams_002_data:/var/lib/rabbitmq" `
  rabbitmq:4-management

docker exec lab-streams-002 rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
docker exec lab-streams-002 rabbitmq-diagnostics listeners
```

**Version:** `rabbitmq:4-management` là tag minh họa từ RabbitMQ tutorials; production cần **pin patch/version/digest**. Nếu tên container/ports đã có, không xóa dịch vụ người khác để chạy ví dụ — đổi tên và ports trong môi trường lab được phép.

**Tài khoản lab:** broker dev trên localhost có thể dùng `guest/guest`. Không dùng mặc định này trong production hoặc expose `5552/15672` ra Internet. Management UI thường ở `http://127.0.0.1:15672`.

**Kiểm tra:** `rabbitmq-diagnostics listeners` cho thấy Stream protocol listener trên `5552`. Native client có thể connect được tới entry point nhưng thất bại ở topology discovery nếu broker quảng cáo hostname nội bộ Docker; cấu hình `advertised_host localhost` giải quyết cách bố trí host-side client trong lab.

### 15.3 Nếu RabbitMQ dev đã được cài trên host

```bash
# Chỉ trên broker DEV có quyền thay đổi:
rabbitmq-plugins enable rabbitmq_stream
rabbitmq-plugins enable rabbitmq_stream_management
rabbitmq-diagnostics listeners
rabbitmqctl list_queues -p / name type arguments
```

Tránh bật plugin hay thay đổi listeners trên production khi chưa đánh giá security/rollout. Nếu không được phép đổi broker config, hãy dùng broker test được cấp.

### 15.4 Cấu trúc Maven

```text
rabbitmq-stream-history-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── StreamHistoryLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-stream-history-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>stream-client</artifactId>
            <version>1.13.1</version>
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

Dùng `stream-client` thay vì nhầm `amqp-client`: ở lab này chương trình kết nối native protocol TCP 5552, sử dụng named readers và server-side offsets.

**Dependency caveat:** `1.13.1` là phiên bản hiển thị ở tài liệu Stream Java Client stable khi soạn bài; kiểm tra artifact/release policy ở môi trường học. Production phải làm dependency security scanning và pin versions được hỗ trợ, không tự coi ví dụ này là bản approved.

### 15.5 Các mode sẽ có trong Java lab

| Command | Mục tiêu |
|---|---|
| `setup` | Tạo stream retention 7 ngày, tối đa 1 GiB. |
| `publish <prefix> <count>` | Publish một batch event với confirmations, không thoát ngay sau `send`. |
| `read <group> <count>` | **Named reader**: lần đầu từ `first`, lần sau tiếp tục từ stored offset của group. |
| `replay <count>` | Unnamed reader từ `first`, đọc lại không sửa group offsets. |
| `offset <offset> <count>` | Unnamed reader từ numeric offset, không giả định offset liên tiếp. |
| `tail <count>` | Unnamed reader từ `next`, đợi message mới append sau khi subscribe. |
| `help` | In usage, không thao tác broker. |

**Không có mode xóa/reset stream.** Chủ lab có thể dừng container mà giữ volume để xem history, không dùng lệnh xóa volume hoặc purge khi chưa biết dữ liệu có còn cần đối soát hay không.

## 16. Java 17 native Stream Client — chương trình hoàn chỉnh

**Cách lắp mã:** nối nguyên vẹn ba khối Java ở `16.1`, `16.2` và `16.3` **theo thứ tự** vào **một file** `src/main/java/demo/StreamHistoryLab.java`. Chỉ khối đầu có `package`/imports và mở class; khối cuối đóng class. Những đoạn Java minh họa ở các mục trước không cần chèn vào file này.

### 16.1 Imports, cấu hình, tạo stream và producer

```java
package demo;

import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerBuilder;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.NoOffsetException;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class StreamHistoryLab {

    private static final String STREAM =
            "lab.streams.002.orders";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static Environment environment() {
        return Environment.builder()
                .host(env("STREAM_HOST", "localhost"))
                .port(Integer.parseInt(
                        env("STREAM_PORT", "5552")))
                .username(env("STREAM_USER", "guest"))
                .password(env("STREAM_PASSWORD", "guest"))
                .virtualHost(env("STREAM_VHOST", "/"))
                .build();
    }

    private static void safeName(String label, String name) {
        if (name == null
                || !name.matches("[A-Za-z0-9._-]{1,70}")) {
            throw new IllegalArgumentException(
                    label + " must be 1..70 safe ASCII chars");
        }
    }

    private static int count(String value) {
        int number = Integer.parseInt(value);

        if (number < 1 || number > 10_000) {
            throw new IllegalArgumentException(
                    "count must be 1..10000");
        }
        return number;
    }

    private static void setup(Environment environment) {
        environment.streamCreator()
                .stream(STREAM)
                .maxAge(Duration.ofDays(7))
                .maxLengthBytes(ByteCapacity.GB(1))
                .maxSegmentSizeBytes(ByteCapacity.MB(100))
                .create();

        System.out.println(
                "Stream created or already exists: " + STREAM);
        System.out.println(
                "Retention requested: 7 days, about 1 GB. "
                + "Verify broker effective settings.");
    }

    private static void publish(
            Environment environment,
            String prefix, int messageCount)
            throws Exception {

        safeName("event prefix", prefix);

        CountDownLatch replies =
                new CountDownLatch(messageCount);

        AtomicInteger negative =
                new AtomicInteger();

        Producer producer = environment.producerBuilder()
                .stream(STREAM)
                // Unnamed in this lab:
                // no producer-name deduplication.
                .build();

        try {

            for (int i = 1; i <= messageCount; i++) {
                String eventId = prefix + "-" + i;

                // Synthetic JSON: prefix was validated.
                String payload = """
                    {"eventId":"%s",
                     "eventType":"order.created",
                     "schemaVersion":1,
                     "orderId":"order-%s-%d"}
                    """.formatted(
                            eventId, prefix, i).trim();

                producer.send(
                    producer.messageBuilder()
                            .addData(payload.getBytes(
                                    StandardCharsets.UTF_8))
                            .build(),
                    status -> {
                        if (!status.isConfirmed()) {
                            negative.incrementAndGet();
                        }
                        replies.countDown();
                    });
            }

            // Stream send() is ASYNCHRONOUS.
            boolean gotAllReplies =
                    replies.await(30, TimeUnit.SECONDS);

            if (!gotAllReplies) {
                throw new IllegalStateException(
                    "UNKNOWN publish outcome for "
                    + replies.getCount()
                    + " messages; do not assume absent.");
            }

            if (negative.get() > 0) {
                throw new IllegalStateException(
                    "Non-confirmed messages: "
                    + negative.get()
                    + ". Retry using stable event IDs.");
            }

            System.out.printf(
                    "PUBLISH CONFIRMED stream=%s count=%d "
                    + "prefix=%s%n",
                    STREAM, messageCount, prefix);
        } finally {
            producer.close();
        }
    }
```

**Producer lab:** dùng một unnamed producer theo mỗi invocation. Chạy lại `publish demo 3` có thể append thêm ba records có **cùng business event IDs**; đây là hành vi có chủ đích để học về duplicate/replay. Nếu muốn broker-side native deduplication phải dùng stable producer name + strictly increasing publishing IDs như mục 9.

**Không coi callback timeout là chắc chắn broker chưa lưu.** Khi retry, giữ **cùng logical event ID và payload** và dùng consumer idempotency; production cần outbox/source-of-truth giúp biết chính xác events phải retry.

### 16.2 Consumer theo group, replay và offset numeric

```java
    private static void consume(
            Environment environment,
            OffsetSpecification start,
            String group,
            int wanted,
            boolean tracking) throws Exception {

        CountDownLatch seenLatch =
                new CountDownLatch(wanted);

        AtomicInteger seen =
                new AtomicInteger(0);

        AtomicLong first = new AtomicLong(-1);
        AtomicLong last = new AtomicLong(-1);

        ConsumerBuilder builder =
                environment.consumerBuilder()
                        .stream(STREAM)
                        .offset(start);

        if (tracking) {
            // Server-side cursor keyed by (stream, group).
            safeName("reader group", group);

            builder.name(group)
                    .manualTrackingStrategy()
                    .checkInterval(Duration.ofSeconds(1))
                    .builder();
        }

        Consumer consumer = builder
                .messageHandler((context, message) -> {

                    // This is a serial, synthetic demo handler.
                    // A real app must commit business effects
                    // before asking to store an offset.
                    int ordinal = seen.incrementAndGet();

                    if (ordinal > wanted) {
                        return; // Don't advance checkpoint beyond limit.
                    }

                    long offset = context.offset();

                    first.compareAndSet(-1, offset);
                    last.set(offset);

                    String body = new String(
                            message.getBodyAsBinary(),
                            StandardCharsets.UTF_8);

                    System.out.printf(
                            "READER group=%s offset=%d body=%s%n",
                            tracking ? group : "<no-tracking>",
                            offset, body);

                    if (tracking) {
                        // LAB: logging is the only effect.
                        // In business code: store after DB COMMIT.
                        context.storeOffset();
                    }

                    seenLatch.countDown();
                })
                .build();

        try {
            boolean reached =
                    seenLatch.await(20, TimeUnit.SECONDS);

            System.out.printf(
                    "FINISH group=%s received=%d/%d "
                    + "firstOffset=%d lastOffset=%d%n",
                    tracking ? group : "<no-tracking>",
                    Math.min(seen.get(), wanted),
                    wanted, first.get(), last.get());

            if (!reached) {
                System.out.println(
                        "No sufficient events in 20 s. "
                        + "For tail, publish AFTER listener started.");
            }

            if (tracking && last.get() >= 0) {
                // Request a final checkpoint then try to
                // observe that broker stored the offset.
                consumer.store(last.get());

                boolean observed = false;
                long until = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(6);

                while (System.nanoTime() < until) {
                    try {
                        long stored = consumer.storedOffset();

                        if (stored >= last.get()) {
                            observed = true;
                            System.out.printf(
                                    "CHECKPOINT group=%s "
                                    + "storedOffset=%d%n",
                                    group, stored);
                            break;
                        }

                    } catch (NoOffsetException notYetStored) {
                        // Normal if tracking was never stored.
                    }

                    Thread.sleep(100);
                }

                if (!observed) {
                    System.err.println(
                            "CHECKPOINT not yet confirmed. "
                            + "Restart may replay; process "
                            + "idempotently.");
                }
            }

        } finally {
            consumer.close();
        }
    }
```

**Cách gọi:**

- `read analytics-v1 3`: reader có tên `analytics-v1` và checkpoint server-side.
- `read audit-v1 3`: reader tên khác, checkpoint **khác**.
- `replay 3`: `OffsetSpecification.first()`, **không named tracking**, luôn thử đọc lịch sử còn lưu.
- `offset 10 3`: đọc từ offset log 10 (không nhất thiết ba messages bắt đầu ở 10,11,12).
- `tail 2`: `OffsetSpecification.next()`, chờ **hai events mới append**.

**Caveat production:** trong lab, xử lý chỉ là `System.out.printf` nên checkpoint sau print nhằm minh họa API, không chứng minh dữ liệu nghiệp vụ đã commit. Thực tế hãy **commit DB/side effect hoặc durable handoff trước `context.storeOffset()`**. Persisted offset request có thể chậm/được batch; khi restart vẫn cần idempotency. Không ghi offset mỗi message ở throughput production nếu không có lý do: lưu nhiều offsets tạo thêm metadata records và disk overhead.

**Caveat named group:** khi group đã có checkpoint, client sẽ resume theo stored offset **thay vì nhất thiết đọc từ `first`**, dù builder gọi `.offset(OffsetSpecification.first())`. Muốn replay bất chấp checkpoint, dùng mode `replay` không tên hoặc group mới trong lab.

### 16.3 Main và command parsing

```java
    private static void usage() {
        System.out.println("""
            StreamHistoryLab commands:
              setup
              publish <prefix> <count>
              read <group> <count>
              replay <count>
              offset <offset> <count>
              tail <count>
              help

            Connection env:
              STREAM_HOST=localhost
              STREAM_PORT=5552
              STREAM_USER=guest
              STREAM_PASSWORD=guest
              STREAM_VHOST=/

            Notes:
              read uses a NAMED consumer cursor;
              replay/offset/tail use NO tracking.
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || "help".equals(args[0])) {
            usage();
            return;
        }

        String command = args[0];

        boolean correctCount = switch (command) {
            case "setup" -> args.length == 1;
            case "publish", "read", "offset" ->
                    args.length == 3;
            case "replay", "tail" -> args.length == 2;
            default -> false;
        };

        if (!correctCount) {
            usage();
            return;
        }

        try (Environment environment = environment()) {
            switch (command) {
                case "setup" -> setup(environment);

                case "publish" ->
                    publish(
                        environment,
                        args[1], count(args[2]));

                case "read" ->
                    consume(
                        environment,
                        OffsetSpecification.first(),
                        args[1], count(args[2]),
                        true);

                case "replay" ->
                    consume(
                        environment,
                        OffsetSpecification.first(),
                        null, count(args[1]),
                        false);

                case "tail" ->
                    consume(
                        environment,
                        OffsetSpecification.next(),
                        null, count(args[1]),
                        false);

                case "offset" -> {
                    long offset = Long.parseLong(args[1]);

                    if (offset < 0) {
                        throw new IllegalArgumentException(
                                "offset must be nonnegative");
                    }

                    consume(
                        environment,
                        OffsetSpecification.offset(offset),
                        null, count(args[2]),
                        false);
                }

                default -> usage();
            }
        }
    }
}
```

### 16.4 Những giới hạn của lab cần biết

- **Lab không có business DB:** việc in ra console không phải domain transaction. Muốn kiểm thử effectively-once cần thêm inbox/ledger/side-effect DB và fault injection ở transaction boundary.
- **Không có super stream/SAC setup:** phần super stream là thiết kế và skeleton, không có mã tạo partitions production trong chương trình này.
- **Không có producer dedupe:** deliberately unnamed producer để minh họa publish lặp cùng ID vẫn có thể append. Mục 9 giải thích tên + publishing IDs.
- **Không có TTL/simulation time travel:** retention 7 ngày và 1 GiB không bị kích hoạt bởi vài messages nhỏ; không dựa vào việc không thấy xóa trong lab để kết luận retention bị vô hiệu.
- **Checkpoint theo từng message chỉ hợp lý cho lab nhỏ:** production có chi phí metadata và cần batch/flush strategies.
- **Chưa có benchmark:** throughput phụ thuộc broker disk, network, compression, batching, size, clients, replicas và topology.
- **Một node không HA:** không dùng docker lab này để kết luận stream có thể chịu network partition/majority failure.
- **Không dùng credentials mặc định trong production:** configure TLS, RBAC, vhost isolation và secret management.
- **Không có bằng chứng code đã biên dịch/chạy khi soạn bài:** người học cần tạo Maven project riêng, chạy và kiểm tra trên RabbitMQ test theo các bước.

## 17. Thực hành từng kịch bản: history, replay, nhiều nhóm đọc

### 17.1 Chuẩn bị và xác minh stream

Bash từ thư mục `rabbitmq-stream-history-lab`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args=setup

docker exec lab-streams-002 \
  rabbitmqctl list_queues -p / name type arguments
```

Kỳ vọng `lab.streams.002.orders` có type `stream`, retention settings theo `setup` hoặc **effective policy** khác nếu broker admin đã áp dụng. Không redeclare một queue tên trùng nhưng type khác; lỗi `406 PRECONDITION_FAILED` cần xử lý ở topology/vhost/naming, không xóa queue production.

### 17.2 Scenario A — append ba events có confirm

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoA 3"
```

Kỳ vọng:

```text
PUBLISH CONFIRMED stream=lab.streams.002.orders count=3 prefix=demoA
```

Ba records chứa `eventId=demoA-1`, `demoA-2`, `demoA-3`. Offsets thường bắt đầu gần 0 nếu stream mới và chưa có tracking entries, **nhưng không nên hardcode** chúng luôn là 0/1/2 sau nhiều lần chạy.

Nếu callback timeout/negative, chương trình sẽ không in `PUBLISH CONFIRMED`; phân loại outcome theo messages đã confirmed hay chưa thay vì assume log không nhận.

### 17.3 Scenario B — nhóm analytics đọc từ lịch sử đầu

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read analytics-v1 3"
```

Ví dụ:

```text
READER group=analytics-v1 offset=0 body={"eventId":"demoA-1",...}
READER group=analytics-v1 offset=1 body={"eventId":"demoA-2",...}
READER group=analytics-v1 offset=2 body={"eventId":"demoA-3",...}
FINISH group=analytics-v1 received=3/3 firstOffset=0 lastOffset=2
CHECKPOINT group=analytics-v1 storedOffset=2
```

Offsets/rows minh họa, không phải output bắt buộc 100%. Khi H2/app DB chưa có, log nhận event chỉ chứng minh client nhận bytes và checkpoint, không chứng minh business side effects.

### 17.4 Scenario C — nhóm audit cũng đọc *cùng ba events*

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read audit-v1 3"
```

**PASS:** `audit-v1` đọc được **demoA-1..demoA-3**, dù `analytics-v1` đã lưu offset và process hoàn thành. Đây là bằng chứng **non-destructive read** và independent logical readers.

**Bẫy:** nếu đã chạy lab trước đó trên cùng volume và group name, `analytics-v1` có thể đã có stored offset; `read analytics-v1 3` sẽ resume từ đó thay vì `first`. Để làm bài một cách có kiểm soát, dùng group mới `analytics-lab2`/`audit-lab2` hoặc dùng `replay` không tracking. Không xóa offset/stream của nhóm production để “làm lại từ đầu”.

### 17.5 Scenario D — nhóm analytics tiếp tục chỉ events mới

Publish thêm hai events:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoB 2"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="read analytics-v1 2"
```

Vì `analytics-v1` đã lưu checkpoint, lần này **thường** nhận `demoB-1`/`demoB-2`, không phải `demoA`. Chạy `read audit-v1 2` cho audit độc lập; hai group offsets không phụ thuộc nhau.

**Nếu một vài messages cũ xuất hiện lại:** stored offset có thể lag hoặc checkpoint chưa persisted khi process đóng. Đây là bài học về at-least-once replay: đừng dựa vào “không có duplicates” để thiết kế side effect, hãy dùng inbox/idempotency.

### 17.6 Scenario E — replay lịch sử mà không sửa group checkpoints

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="replay 5"
```

`replay` tạo unnamed consumer bắt đầu từ **first retained offset**, không dùng `analytics-v1`/`audit-v1`. Nó có thể thấy năm events `demoA-1..demoB-2`. Sau đó chạy `read analytics-v1` với count phù hợp, không có chuyện replay unnamed đã “đẩy” checkpoint analytics tới cuối.

**PASS:** replay người điều tra không ảnh hưởng nhóm production đang theo dõi tail.

### 17.7 Scenario F — đọc từ numeric offset

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="offset 2 2"
```

Kỳ vọng đọc từ vị trí 2 hoặc offset khả dụng theo broker/client; **đừng kết luận** đó luôn là event thứ ba. Server-side tracking records, gaps, retained segment boundaries và nhiều lần chạy làm ordinal message khác offset số.

### 17.8 Scenario G — `next` chỉ đợi messages **mới**

Mở **terminal A**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="tail 2"
```

Khi consumer đã subscribe từ `OffsetSpecification.next()`, terminal A **đợi new publishes**. Mở **terminal B**, gửi events mới:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.StreamHistoryLab \
  -Dexec.args="publish demoC 2"
```

Terminal A nhận `demoC-1`/`demoC-2` nếu được append **sau lúc subscription đã active**. Nếu publisher gửi quá sớm khi terminal A chưa attach, những records ấy **không phải next records**, vì `next` không đọc lại preexisting history; chạy thử lại với prefix mới khi cần.

### 17.9 Scenario H — kiểm tra retention không được vượt quá khả năng

Stream đã được khai báo `max-age=7D` và `max-length-bytes=1GiB`. Với vài events nhỏ, **không** có điều kiện xóa segments: người học sẽ thấy history vẫn được replay sau khi readers đã hoàn tất.

Để kiểm tra retention thật sự, dùng **một stream test khác** được phép, cấu hình segment size/age/size nhỏ hợp lý và generate đủ dữ liệu để rollover; theo dõi **earliest retained offset** và disk segments. Không dùng `purge` hay `delete` trên stream nguồn thật để minh họa retention. Không yêu cầu đổi system clock hoặc thay policy production chỉ để chứng minh TTL.

**Điều cần giải thích trong báo cáo:** khi retention xóa segment chứa offset 0, không reader nào có thể khôi phục record đó từ riêng stream, dù `storedOffset`/cursor còn giữ số 0.

### 17.10 PowerShell commands trên Windows

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=publish demoA 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=read analytics-v1 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=read audit-v1 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=replay 3"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=offset 1 2"

mvn -q compile exec:java "-Dexec.mainClass=demo.StreamHistoryLab" "-Dexec.args=tail 2"
```

Trong PowerShell dùng quote quanh `-Dexec.args=...` chứa spaces, không dùng `\` nối dòng kiểu Bash. Chạy `tail` ở một terminal riêng, sau khi đã active mới `publish` events từ terminal thứ hai.

### 17.11 Bảng nghiệm thu

| Scenario | Hành động | Reader kỳ vọng | Message có bị xóa sau consume? |
|---|---|---|---|
| Publish A1..A3 | Producer confirms thành công. | Chưa cần reader. | Không. |
| Analytics đọc 3 | `read analytics-v1 3`. | Nhận A1..A3, lưu cursor analytics. | **Không.** |
| Audit đọc 3 | `read audit-v1 3`. | **Cũng** nhận A1..A3, lưu cursor audit. | **Không.** |
| Publish B1..B2 | Append events mới. | Cả nhóm có thể resume độc lập. | Không. |
| Analytics resume | `read analytics-v1 2`. | Thường B1,B2 nếu checkpoint A3 đã lưu. | Không. |
| Unnamed replay | `replay 5`. | A1..B2 vẫn còn nếu retention giữ. | Không. |
| Numeric offset | `offset X N`. | Đọc từ vị trí log, không phải ordinal. | Không. |
| Tail next | `tail 2` rồi publish C1,C2. | Chỉ nhận records append sau subscribe. | Không. |
| Retention cắt segment cũ | Dữ liệu cũ hết budget/age. | Replay từ earliest retained, có thể mất window. | **Có xóa bởi retention**, không bởi ACK. |

**Kết luận lab:** multiple readers + named offsets/replay là tính năng cốt lõi của stream. Cả ba groups đều đọc được cùng records còn retained; không nhóm nào có quyền “ACK xóa lịch sử” của nhóm kia. Kiểm soát retention và checkpoint correctness là trách nhiệm kiến trúc.

## 18. Spring AMQP: phân biệt AMQP listener với Stream listener

Một ứng dụng Spring có hai hướng tích hợp:

- **Spring AMQP `RabbitTemplate` / `@RabbitListener` với AMQP 0-9-1:** truy cập resource type `stream`, dùng `x-stream-offset` và QoS/ACK theo stream semantics, tự quản durable checkpoint nếu cần.
- **Spring Stream integration `spring-rabbit-stream`:** dùng native `RabbitStreamTemplate` và `StreamListenerContainer`/`StreamRabbitListenerContainerFactory` để có native offset tracking, producer dedupe và advanced stream capabilities.

**Đừng áp dụng mù các settings của `SimpleRabbitListenerContainerFactory` cho native Stream listener:** một số thuộc tính `@RabbitListener` như `concurrency` có thể không được xử lý giống AMQP container; xem Spring AMQP version đang dùng.

### 18.1 Khai báo stream qua `QueueBuilder` hoặc `StreamAdmin`

Với Spring AMQP (ví dụ tên khác để không trùng Java lab):

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamQueueConfiguration {

    @Bean
    Queue orderHistoryStreamQueue() {
        return QueueBuilder
                .durable("lab.streams.002.spring.orders")
                .stream()
                .withArgument("x-max-age", "7D")
                .withArgument(
                    "x-max-length-bytes", 1073741824L)
                .build();
    }
}
```

`QueueBuilder.stream()` đặt `x-queue-type=stream`. Tuy nhiên **RabbitAdmin** thường trigger declaration khi AMQP connection được tạo; ứng dụng **chỉ dùng native Stream plugin** có thể không tự chạy RabbitAdmin như kỳ vọng. Dùng `StreamAdmin`/IaC/provisioning riêng cho stream native.

Ví dụ với `StreamAdmin`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.rabbit.stream.support.StreamAdmin;
import org.springframework.context.annotation.Bean;

@Bean
StreamAdmin nativeStreamAdmin(Environment env) {
    return new StreamAdmin(env, creator -> {
        creator.stream("lab.streams.002.spring.orders")
            .maxAge(java.time.Duration.ofDays(7))
            .create();
    });
}
```

Đây là snippet đặt trong một Spring `@Configuration` class, không phải file standalone. Xác minh method signatures trong **Spring AMQP version được chọn**, đồng thời tránh provision cùng tên từ RabbitAdmin và StreamAdmin với arguments khác nhau.

### 18.2 Native listener với server-side offset tracking

Một skeleton cấu hình:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class StreamReaderConfiguration {

    @Bean("analyticsNativeFactory")
    RabbitListenerContainerFactory<StreamListenerContainer>
            analyticsNativeFactory(Environment env) {

        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(env);

        factory.setNativeListener(true);
        factory.setConsumerCustomizer((listenerId, builder) -> {
            builder.name("analytics-spring-v1")
                    .offset(OffsetSpecification.first())
                    .manualTrackingStrategy();
        });

        return factory;
    }
}
```

Listener:

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsStreamListener {

    private final AnalyticsProjectionService projection;

    public AnalyticsStreamListener(
            AnalyticsProjectionService projection) {
        this.projection = projection;
    }

    @RabbitListener(
        id = "analytics-native-reader",
        queues = "lab.streams.002.spring.orders",
        containerFactory = "analyticsNativeFactory")
    public void onEvent(Message message, Context context) {

        // Service Spring @Transactional:
        // atomic inbox marker + projection write;
        // method trả về sau DB COMMIT qua proxy.
        projection.applyOnce(message.getBodyAsBinary());

        // Stream offset tracking is separate from DB COMMIT.
        context.storeOffset();
    }
}
```

`AnalyticsProjectionService` là service ứng dụng cần tạo và tích hợp đúng transaction manager; skeleton không phải project Spring hoàn chỉnh. Nếu service ném exception, **không** store offset vượt event lỗi. Cần error handlers/retry/reconciliation và tránh tạo hot loop ở một poison event.

**Quan trọng:** nếu `analytics-spring-v1` đã có stored offset, `.offset(first())` không nhất thiết phát lại từ đầu, vì named offset tracking được ưu tiên. Đừng reset consumer name production để làm lại side effects ngoài ý muốn.

### 18.3 Gửi bằng `RabbitStreamTemplate`

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Bean
RabbitStreamTemplate historyTemplate(Environment env) {
    RabbitStreamTemplate template = new RabbitStreamTemplate(
        env, "lab.streams.002.spring.orders");

    template.setProducerCustomizer(
        (name, builder) ->
            builder.name("order-history-spring-producer"));

    return template;
}
```

Ứng dụng có thể gọi `RabbitStreamTemplate.convertAndSend(payload)` và kiểm tra `CompletableFuture<Boolean>`; **không** coi lời gọi gửi asynchronous trả về thành công là broker đã confirm. Khi bật stable producer name, cần quản lý publishing IDs/ownership theo native dedupe rules (mục 9), đặc biệt nếu nhiều instances cùng chạy.

### 18.4 Một reader group không mặc nhiên “chỉ một writer vào projection”

Nếu có hai `@RabbitListener` instances cùng name `analytics-spring-v1` mà không dùng SAC/partition coordination, cùng event có thể được xử lý lặp. Dùng:

- Một active reader cho nhóm (hoặc SAC với cấu hình phù hợp).
- Unique `(reader_group,event_id)` trong DB.
- Correct checkpoint ordering, không vượt qua offset có business error.
- Super stream nếu cần parallel partitions theo stable key.
- Dedicated connection/queue naming, metrics và ownership.

## 19. Giám sát, capacity và vận hành Stream

### 19.1 Không chỉ đo queue Ready/Unacked

Work queue thường xem Ready và Unacked để biết backlog. Stream là **persistent history log** nên các câu hỏi vận hành khác:

- Tổng byte/segments đang được giữ trong log.
- Earliest và latest retained offset/timestamp.
- Reader `analytics-v1` đã xử lý tới offset nào?
- Độ chậm thời gian **event time đến processing completion** của từng reader.
- Tốc độ append và tốc độ read/s theo groups, disk/network egress.
- Dữ liệu cũ bao lâu nữa sẽ bị retention xóa; reader chậm nhất có nguy cơ gap không?
- Có nhiều readers/replays làm saturate disk IO/page cache/replica network không?
- Publisher confirms đang có latency/NACK/UNKNOWN bất thường không?

**Một stream có log rất dài không phải tự động “backlog lỗi”**: history dài là mục tiêu; bottleneck nằm ở **reader lag so với tail và retention horizon**, không nằm ở việc message chưa bị ACK xóa.

### 19.2 Metric/SLO gợi ý

| Metric đề xuất | Ý nghĩa | Điều cần cảnh báo |
|---|---|---|
| `stream_append_rate_per_sec` | Producer append throughput. | Đột biến vượt capacity. |
| `stream_publish_confirm_latency_seconds` | Thời gian tới confirm. | p95/p99 tăng, unknown publishes. |
| `stream_publish_confirm_unknown_total` | Client timeout/disconnect, outcome uncertain. | Reconciliation backlog, retry storm. |
| `stream_disk_bytes` | Dung lượng segment trên các replicas. | Gần disk free threshold. |
| `stream_segments_count` | Segment rollover và retention. | Segment quá lớn làm retention chậm. |
| `stream_retained_earliest_offset` | Earliest readable log position. | Reader checkpoint nằm trước offset đầu. |
| `stream_retained_latest_offset` | Tail/watermark gần nhất. | So với group progress. |
| `stream_group_last_processed_offset` | Checkpoint từng reader group/partition. | Lag tăng; reader stuck. |
| `stream_group_event_time_lag_seconds` | Delay theo event timestamp đến DB commit. | Trễ SLO business. |
| `stream_group_retention_headroom_seconds` | Thời gian dự kiến trước khi chậm hơn oldest retained data. | Risk mất replay window. |
| `stream_group_duplicate_events_total` | Replay duplicates bị inbox suppression. | Crash/offset lag bất thường. |
| `stream_group_poison_event_total` | Schema/processing lỗi. | Một partition bị chặn/hot loop. |
| `stream_consumer_reconnections_total` | Leader switch/network. | Churn tăng. |
| `stream_replica_member_online` | HA/safety. | Mất quorum/redundancy. |
| `stream_replay_bytes_per_sec` | Replay burst I/O. | Ảnh hưởng live consumers. |
| `stream_snapshot_restore_gap_total` | Gap sau archival/restore. | Thiếu lịch sử. |

Đây là **tên đặt cho dashboard/derived application metrics**, không khẳng định RabbitMQ/Prometheus exporter tự cung cấp tất cả dưới đúng các tên trên. Xác minh metrics thực ở Stream plugin/Management theo version, và tạo consumer-specific metrics trong ứng dụng.

### 19.3 Tránh label cardinality quá cao

Không gắn mọi `eventId`, `orderId` hoặc raw payload hash vào Prometheus labels; hàng triệu giá trị làm metrics backend quá tải và rủi ro privacy. Dùng dimensions có giới hạn: `stream`, `reader_group` (với số groups được kiểm soát), `partition`, `environment`, `outcome`, và log/traces có phân quyền để tra event IDs cụ thể.

### 19.4 CLI/Management UI quan sát

```bash
# Broker test:
rabbitmq-diagnostics listeners

# Kiểm tra stream resource type và arguments:
rabbitmqctl list_queues -p / \
  name type arguments state

# Tổng quan cluster, nodes running:
rabbitmq-diagnostics cluster_status

# Plugin đang bật:
rabbitmq-plugins list -e
```

Management UI → **Queues and Streams**, mở `lab.streams.002.orders`. Kiểm tra type=stream, retention/effective policy, leader/replicas, resource usage và stream metrics nếu plugin/edition/version hiển thị.

Management HTTP API đọc metadata (URL encode vhost `/` thành `%2F`):

```bash
curl --user guest \
  "http://127.0.0.1:15672/api/queues/%2F/lab.streams.002.orders"
```

Đầu ra minh họa:

```json
{
  "name": "lab.streams.002.orders",
  "vhost": "/",
  "type": "stream",
  "arguments": {
    "x-queue-type": "stream"
  }
}
```

**Không** coi `messages_ready=0` là stream không giữ history nếu Management API không biểu diễn backlog giống queue; đọc offset/retention metadata và dùng **test reader `first`** trong môi trường được phép để xác minh.

### 19.5 Disk và page cache

Stream lưu trên disk, tận dụng **filesystem page cache** để đọc hiệu quả. Trong container, memory accounting/page cache và disk I/O có thể ảnh hưởng latency. Tăng retention làm tăng disk requirement; nhiều nhóm đọc lại cùng log làm tăng network egress và read IO, nhất là khi dữ liệu không còn cache.

Một capacity plan tốt có:

- Peak publish events/s và average/p99 payload size.
- Number of replicas và failure-domain placement.
- N readers + replay concurrency + maximum catch-up rate.
- Segment size và retention max age/max length.
- Disk free alarm threshold, compaction/rollover behavior.
- Read throughput khi leader/replica failover.
- Compression choices (CPU vs disk/network).
- Quota/tenant isolation để replay một nhóm không làm chậm producer/nhóm khác.

### 19.6 Hai kiểu lag cần phân biệt

**Offset lag** = vị trí tail − group stored offset, hữu ích để đánh giá tiến độ nhưng có thể gây hiểu lầm khi offsets **không liên tiếp**.

**Time lag** = hiện tại − timestamp của event đã xử lý gần nhất (hoặc ingest timestamp), liên quan trực tiếp hơn tới freshness SLA. Nếu reader chỉ đọc một subset bằng filtering, không nên đo lag bằng phép trừ offset tổng đơn giản.

Khi retention đã cắt dữ liệu, **lag giảm do mất history** không được báo là consumer đã catch up. Cần metric riêng `retention gap` hoặc missing-window detection.

## 20. Runbook: reader bị tụt, replay lỗi, stream không phục vụ

### 20.1 Reader chậm hơn retention

```mermaid
flowchart TD
    A["Reader lag tăng"] --> B{"Stored cursor còn trong retained window?"}
    B -->|"Có"| C["Đo catch-up capacity\nCPU/DB/network/disk"]
    C --> D["Scale reader nếu đúng topology\nhoặc giảm replay contention"]
    B -->|"Không"| E["RETENTION GAP: không thể replay đầy đủ\nchỉ từ RabbitMQ"]
    E --> F["Lấy archive/source-of-truth\nhoặc rebuild partial có phê duyệt"]
    F --> G["Đối soát business effects\nvà ghi data completeness"]
    D --> H["Theo dõi time lag và retention margin"]
    G --> H
```

1. Ghi stream/partition, reader group, stored offset, earliest retained offset, latest tail, schema versions và timestamps.
2. Tính window bị hụt; **không** nhảy cursor tới tail rồi đánh dấu “đã xử lý đủ”.
3. Xác minh archive/object storage hoặc source event store có đủ dữ liệu missing.
4. Nếu có archive, backfill **idempotently** vào projection riêng rồi tiếp tục stream, đối soát ordering/dedupe.
5. Nếu không có, escalate data gap với business owner và cập nhật completeness flags/reporting.
6. Điều chỉnh retention/capacity cho tương lai; không thể khôi phục segments đã xóa chỉ bằng cách tăng `max-age` sau sự cố.

### 20.2 Replay làm ảnh hưởng live traffic

Nếu reader rebuild đẩy read IO cao, publisher confirms tăng latency:

- Giới hạn số concurrent replay readers và batch sizes.
- Dùng replica reads/client topology awareness nếu deployment hỗ trợ.
- Theo dõi disk IO/page cache, network bandwidth, leader/replica health.
- Xem xét tách workload/stream cluster cho analytical backfills lớn.
- Ưu tiên live SLO, cho replay chạy chậm hơn với progress/checkpoint rõ.
- Không tự xóa history để “giảm tải nhanh” khi chưa có archive/approval.

### 20.3 Publisher UNKNOWN sau network reset

Khi producer không nhận confirm, giữ logical event IDs, original body và stable publishing ID khi native dedupe được cấu hình đúng. Không phát lại bằng ID mới cho cùng logical event. Kiểm tra producer outbox/last publishing ID, log và consumer inbox; retry có budget/backoff. Không dùng `producer.send()` return làm chứng cứ đã committed.

### 20.4 Group checkpoint tồn tại nhưng không có business effect

Thường do store offset trước DB COMMIT, transaction proxy sai, async side-effect chưa durable, hoặc lỗi business SQL bị swallow rồi checkpoint vẫn chạy. Tạm dừng group, xác định affected offsets/events, backfill từ retained history hoặc archive, sửa consumer code để **commit effect rồi checkpoint**, và thêm inbox. Nếu history đã bị retention xóa, đó là incident về tính toàn vẹn dữ liệu, không giải quyết bằng retry client.

### 20.5 Poison event chặn một group

- Không dùng DLX/`basicReject` kiểu work queue như phương án mặc định cho stream.
- Quarantine event body/metadata/error dưới một **durable record** (DB/work queue) theo chính sách, rồi quyết định skip/stop.
- Nếu nghiệp vụ đòi không bỏ sót, ngừng checkpoint tại event lỗi và alert.
- Nếu projection là derived/rebuildable, có thể bỏ qua event theo policy đã duyệt và ghi lại gap với original offset.
- Không chặn toàn bộ producer khác trong stream chỉ vì một reader xử lý lỗi.

### 20.6 Khi stream leader/quorum unavailable

Kiểm tra node connectivity, stream members, leader, disk alarms, resource pressure, advertised addresses, client reconnection/topology discovery. Khôi phục member/network **trước** khi làm destructive changes. Mất majority có thể làm stream tạm unavailable dù dữ liệu còn trên disk. Publisher confirms timeout vẫn là UNKNOWN; consumer reconnect phải resume đúng offset và dedupe.

### 20.7 Retention đổi sau một thay đổi policy

Khi admin thay `max-age` từ 30 ngày xuống 7 ngày hoặc giảm `max-length-bytes`, reader chậm có thể mất replay window. Trước khi apply:

1. Inventory tất cả groups/readers và stored offsets.
2. Ước tính earliest retained timestamp sau policy.
3. Kiểm tra legal/audit retention và downstream SLA.
4. Tạo archive/backfill plan, notify owners, schedule rollout.
5. Monitor first segment deletion và group lag.
6. Nếu retention giảm gây mất history, không hứa revert policy sẽ khôi phục dữ liệu đã xóa.

### 20.8 Bảo mật và quyền truy cập dữ liệu lịch sử

Stream replay cho phép reader mới nhìn **nhiều dữ liệu cũ**, nên quyền `read` vào stream có thể nhạy cảm hơn read vào work queue ngắn hạn. Dùng vhost/permissions least privilege, TLS, credential rotation, client identity/traceability, data minimization, restricted retention, encryption at rest khi cần và audit replay. Không cho một debugging account quyền đọc lại PII nhiều năm mà không có mục đích.

## 21. Bảng chẩn đoán: chọn sai mô hình hoặc cấu hình thiếu

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Reader audit không thấy events cũ dù stream còn | Reader bắt đầu từ `next` hoặc named consumer có stored offset gần tail. | Dùng `first`/timestamp/unnamed replay hoặc group mới, kiểm tra cursor. |
| Reader audit mới tạo chỉ thấy events từ hôm nay | Retention đã xóa segments trước đó. | Xác định earliest retained offset, backfill từ archive/source. |
| Analytics đọc xong nhưng fulfillment cũng thấy cùng event | **Đúng** với independent readers. | Không xem là duplicate nếu thuộc hai logical groups khác nhau. |
| Hai analytics instances cùng xử lý event gây double-count | Không có SAC/partition coordination, dedupe business thiếu. | Một active/group/partition và unique inbox. |
| Consumer store offset rồi DB write fail | Checkpoint trước business COMMIT. | Đổi thứ tự: DB COMMIT trước store offset; reconcile gap. |
| Consumer DB COMMIT rồi crash trước store offset | Replay theo at-least-once. | Inbox/unique business effect, checkpoint khi retry. |
| `read analytics-v1 3` không bắt đầu từ first | Named consumer đã stored offset, ưu tiên hơn builder first. | Dùng group mới hoặc unnamed replay, không reset production tùy tiện. |
| Stream offset 4 tới offset 7 không có offset 5,6 | Offset có thể không liên tiếp; metadata/tracking entries, filtering. | Không suy data loss chỉ từ số nhảy. Đối chiếu source/reader records. |
| `last` trả vài messages cũ | `last` attach từ **last chunk**, không phải `next`. | Dùng `next` nếu chỉ muốn new appends. |
| `next` đứng im dù stream có lịch sử | `next` chỉ đợi records mới sau subscription. | Dùng `first`/offset để replay. |
| Timestamp attach thấy message trước mốc | Index/transport theo chunk boundaries. | Filter application timestamps nếu cần time window chính xác. |
| Retention 7 ngày nhưng segment 9 ngày vẫn còn | Xóa theo segment; last active segment được giữ, rollover chưa xảy ra. | Kiểm tra segment size/rollover và effective policies. |
| Dữ liệu 3 ngày tuổi đã bị xóa với `max-age=7D` | `max-length-bytes`/policy size chạm trước. | Kiểm tra cả age và size, tăng capacity/archiving. |
| Tăng retention sau incident nhưng không có data cũ | Segments cũ đã bị xóa, không thể tái tạo bằng sửa policy. | Archive/backup/source-of-truth backfill. |
| Disk đầy dù consumers đã đọc hết | Đọc không xóa stream log; retention chưa dọn đủ. | Điều chỉnh retention/segment/capacity, không tăng ACK để “dọn”. |
| Management `messages_ready=0` mà replay đọc được | Stream metrics không map 1:1 sang work queue backlog. | Kiểm tra stream log/offset/retention, không suy stream trống. |
| `406 PRECONDITION_FAILED` khi tạo stream | Queue cùng tên tồn tại loại khác hoặc arguments không tương đương. | Dùng tên/vhost mới/migration, không delete production. |
| AMQP consumer không nhận stream | Chưa `basicQos`, thiếu manual ACK, wrong `x-stream-offset` hoặc bindings. | Per-consumer QoS, manual ACK/credit, route/permissions. |
| `basicGet` hoạt động không như queue bình thường | Streams được thiết kế subscription/offset; không dùng polling get như history browser. | `basicConsume` với x-stream-offset hoặc native Stream client. |
| Server-side offset tracking không hoạt động | Dùng AMQP 0-9-1 core thay native plugin, hoặc unnamed consumer. | Native `rabbitmq_stream`, `.name(group)` + tracking strategy, hoặc external DB. |
| Two readers same name ảnh hưởng checkpoint nhau | Cùng logical consumer identity, không thật sự independent groups. | Đặt names riêng per group/stream, audit thay đổi. |
| Một stream thường không scale read-model theo nhiều workers | Fan-out độc lập không phải partition load-sharing. | SAC/partitioned super stream hoặc giải pháp downstream song song có ordering control. |
| Super stream xử lý events khác thứ tự tổng quát | Ordering chỉ theo partition, không global. | Chọn stable partition key, thiết kế domain sequence. |
| Producer send returns nhưng message không có | `send` async, process đóng trước broker confirm. | Đợi callback/confirm, producer outbox nếu cần. |
| Producer timeout rồi retry tạo duplicate | Confirm lost, unnamed producer hoặc IDs mới. | Stable event ID, named publishing ID/consumer dedupe. |
| Broker dedupe làm “mất” event mới | Hai publisher instances dùng cùng producer name, sequence IDs xung đột. | Single owner per name/thread, monotonic sequence, audit producer identity. |
| Native client connect port 5552 rồi mất kết nối | Stream plugin chưa bật, advertised address không reachable, TLS mismatch. | Listeners/plugin/advertised host/TLS/network check. |
| AMQP 5672 hoạt động nhưng Java Stream Client không | Stream plugin/listener 5552 khác AMQP listener. | Bật plugin, expose 5552, verify topology discovery. |
| Stream plugin bật nhưng new reader không được đọc | Vhost/permissions, authorization, consumer name/stream name sai. | Least privilege ACL, auth errors, correct vhost. |
| Publish confirmed nhưng business DB thiếu data | Confirm broker không có nghĩa consumer transaction đã commit. | Inbox/checkpoint order, application error handling, lag metrics. |
| Replay làm DB projection nhân đôi | Replay xử lý lại non-idempotent aggregate update. | Unique group-event marker hoặc rebuild vào projection v2. |
| Poison event gây hot loop | Retry ngay cùng offset không backoff/quarantine. | Pause reader, durable error record, retry budget/isolated repair. |
| Stream mất leader, một replica còn files | Majority/replica membership hoặc disk/network lỗi. | Khôi phục quorum, không force-promote minority. |
| Thêm node cluster, stream không tự có replica mới | Membership/placement không đồng bộ theo mong muốn. | Dùng supported member management/reconciliation, kiểm tra actual members. |
| `read group` chờ hết timeout trong lab | Không đủ new events sau checkpoint hoặc retention gap. | Publish more events, dùng replay/group mới, kiểm tra earliest/latest offsets. |
| Audit reader cần dữ liệu 2 năm, retention chỉ 30 ngày | Kiến trúc/budget không đáp ứng replay SLA. | Archive/object storage + backfill; không hứa stream là lưu trữ pháp lý. |
| Stream có nhiều nhóm nhưng vẫn chậm | Disk read IO/page cache/network, một partition, downstream DB bottleneck. | Measure live/replay throughput, partition/cache/quota, tune. |
| Cần DLX/priority để xử lý “job lỗi” | Stream không hỗ trợ các semantics truyền thống này. | Dùng quorum/classic work queue hoặc hybrid. |

### 21.1 Quy trình hỏi đúng trước khi sửa

```mermaid
flowchart TD
    A["Reader không thấy sự kiện"] --> B{"Đang dùng offset nào?"}
    B -->|"next"| C["Không đọc history\nchỉ new appends"]
    B -->|"named stored offset"| D["Đối chiếu group cursor\nvà retained earliest"]
    B -->|"first/offset/timestamp"| E["Kiểm tra retention\npermissions/stream name"]
    D --> F{"Cursor trước earliest retained?"}
    F -->|"Có"| G["DATA GAP / archive backfill"]
    F -->|"Không"| H["Consumer state/handler/DB/flow"]
    E --> H
    C --> I["Chọn first/replay nếu cần"]
    H --> J["Nếu business effect thiếu,\nkiểm tra checkpoint-before-COMMIT"]
```

**Chẩn đoán theo thứ tự:** stream existence → plugin/protocol → offset specification/name → retention window → consumer handler/DB → broker resources; không dừng ở một câu “RabbitMQ không giao message”.

## 22. Checklist chọn và triển khai stream production

### 22.1 Decision checklist

- [ ] Có yêu cầu **non-destructive history/replay** thật, không chỉ đơn thuần job queue.
- [ ] Nhiều logical reader groups phải nhận cùng logical events.
- [ ] Có xác định **replay horizon** tối đa của reader chậm nhất và incident response.
- [ ] Retention age/size/disk/replicas đáp ứng horizon với headroom.
- [ ] Đã so sánh classic/quorum queues, multi-queue fan-out và external event store.
- [ ] Không phụ thuộc DLX/per-message TTL/priority semantics mà stream không hỗ trợ.
- [ ] Đã xác định một partition đủ throughput hay cần super stream.
- [ ] Ordering requirement được viết theo domain key và partition, không tưởng có global total order khi scale-out.
- [ ] Đã đánh giá privacy/GDPR/PII/audit của replay history.
- [ ] Có archive/DR strategy khi retention cắt hoặc broker mất dữ liệu vĩnh viễn.

### 22.2 Publisher and protocol checklist

- [ ] Chọn native Stream client nếu cần offset tracking, producer dedupe, super stream.
- [ ] Stream plugin đã bật và TLS/advertised hostname/port được xác minh từ **client network**.
- [ ] Producer đợi positive confirms; không coi asynchronous `send` return là persisted.
- [ ] Log pending confirm/timeout là **UNKNOWN**, không giả định publish absent.
- [ ] Stable business `eventId` và original payload được giữ qua retries.
- [ ] Nếu bật native dedupe: stable producer name, một owner, strictly increasing publishing IDs, không trộn auto và custom sequence.
- [ ] Producer outbox hoặc source-of-truth có thể replay events sau process crash.
- [ ] Broker plugin/client versions, authentication, vhost permissions và TLS được pin/test.

### 22.3 Consumer/reader groups checklist

- [ ] Mỗi logical group có consumer identity/offset store riêng, tránh tên bị reuse nhầm.
- [ ] Biết khi nào `first`, `next`, `last`, numeric/timestamp được dùng, đặc biệt named checkpoint ưu tiên.
- [ ] Business processing **COMMIT trước checkpoint**, không lưu offset trước khi side effect bền vững.
- [ ] Có inbox/unique constraints, handler idempotency và collision checks.
- [ ] Offset theo stream/partition và group, không global across super stream.
- [ ] Nếu xử lý song song, checkpoint không nhảy qua event offset nhỏ hơn chưa hoàn tất.
- [ ] Có chính sách poison event: pause/retry budget/quarantine record, không hot loop.
- [ ] Có bước restore/checkpoint khi reader failover hoặc deployment rolling upgrade.
- [ ] Có nhóm riêng để replay/rebuild và không thực hiện lại external side effects ngoài ý muốn.
- [ ] Không dựa vào AMQP stream ACK để suy message bị xóa.
- [ ] Có test crash sau DB COMMIT trước store offset và test restart duplicate.

### 22.4 Retention, operations và security checklist

- [ ] Effective policy `max-age/max-length-bytes` và segment size đã được đọc từ broker.
- [ ] Có đo earliest retained vs slowest group checkpoint, cảnh báo **retention gap**.
- [ ] Disk usage per replica, page cache, segment count và replay IO được monitor.
- [ ] Có alert producer confirm UNKNOWN, consumer lag, schema errors và checkpoint stalls.
- [ ] Reader permissions/PII minimization, TLS/at-rest encryption, audit replay được thiết kế.
- [ ] Có SLO riêng cho live processing và offline replay.
- [ ] Có giới hạn concurrent replay jobs và rate limits để không đánh sập live traffic.
- [ ] Có schema evolution plan cho events còn giữ trong log.
- [ ] Có backup/archive và business reconciliation plan khi retention đã xóa dữ liệu.
- [ ] Khi đổi retention/group names/partitions, có migration, rollback và owner approval.
- [ ] Cluster có enough replica/member placement và recovery test đúng failure domains.

### 22.5 Lưu đồ lựa chọn sau khi làm thử

```text
Nhu cầu chính = xử lý job một lần, ACK và xóa?
    -> Classic hoặc Quorum queue.

Nhu cầu chính = nhiều nhóm cùng đọc, giữ history và replay?
    -> RabbitMQ Stream nếu retention/disk/SLO đáp ứng.

Nhu cầu cả hai?
    -> Stream history + work queue cho side effects,
       có outbox/confirm/idempotency ở chỗ chuyển giao.

Nhu cầu history lâu hơn budget broker hoặc compliance đặc biệt?
    -> Event archive/data lake/source-of-truth
       + stream như recent-history transport.

Nhu cầu throughput/partition parallelism cao?
    -> Super Stream với stable key và per-partition checkpoints.
```

## 23. Bài tập thực hành và case-study

### Bài tập A — Chọn đúng abstraction

Xét bốn yêu cầu:

1. Gửi email marketing cho từng khách, retry lỗi và DLQ message hỏng; không cần đọc lại emails đã gửi.
2. Ba nhóm Analytics, Fraud, Audit cần mọi `order.created` trong 30 ngày gần nhất, kể cả nhóm mới triển khai.
3. Một worker pool xử lý PDF, ACK xong bỏ job và cần ưu tiên jobs khẩn cấp.
4. Cập nhật dashboard hiện tại nhưng thỉnh thoảng phải rebuild projection từ sự kiện bảy ngày trước.

**Yêu cầu:** chọn classic queue, quorum queue, stream, super stream, hoặc hybrid cho từng mục; nêu **đặc tính buộc phải có** và điều gì làm phương án còn lại kém phù hợp.

**PASS:** không chọn stream chỉ vì từ “bất đồng bộ”; nhận diện replay history và non-destructive consumption là điều kiện quyết định quan trọng.

### Bài tập B — Hai readers độc lập trên cùng stream

Trong dedicated lab:

1. `setup` và `publish lessonB 3`.
2. `read analytics-B 3` và ghi offsets.
3. `read audit-B 3` và ghi offsets.
4. Chạy `replay 3`; xác minh các records còn retained.
5. Giải thích vì sao `audit-B` vẫn thấy events sau khi `analytics-B` checkpoint.

**PASS:** hai groups đều đọc được events của cùng một stream, checkpoints không ảnh hưởng nhau và message không bị ACK xóa.

### Bài tập C — `first`, `last`, `next` khác nhau thế nào?

1. Publish 5 events khi không có reader.
2. Chạy `replay 5`.
3. Chạy `tail 2` và **chưa** publish thêm; ghi kết quả.
4. Publish 2 events ở terminal khác sau khi `tail` active.
5. Đọc tài liệu `last` và giải thích vì sao `last` có thể trả một phần **last chunk** cũ.
6. Chỉ ra vì sao `next` không phải “xem lại event mới nhất”.

**PASS:** phân biệt first=replay earliest retained, next=new appended after subscribe, last=last stored chunk.

### Bài tập D — Numeric offset không liên tiếp

Publish một batch, dùng named readers lưu offsets, rồi đọc lại các offsets xuất hiện ở log. Hãy quan sát nếu có gaps và giải thích tại sao không được tính `number of messages = lastOffset - firstOffset + 1` khi có tracking/metadata entries.

**PASS:** nhận ra offset là vị trí log chứ không nhất thiết ordinal message.

### Bài tập E — Ước tính retention capacity

Giả sử peak rate 2000 events/s, average payload+headers 2 KiB, muốn lưu 14 ngày, ba replicas, overhead/headroom factor 1.35. Hãy:

1. Tính logical bytes và cluster bytes sơ bộ theo công thức mục 5.
2. So với disk capacity từng RabbitMQ node và disk alarm headroom.
3. Đề xuất `max-age`, `max-length-bytes` và segment size policy.
4. Kiểm tra nếu size policy có thể cắt history sớm hơn 14 ngày.
5. Thêm chi phí replay reader nhóm thứ tư quét lại 14 ngày trong 6 giờ.

**PASS:** công thức có replication/headroom và nhận diện throughput read/IO, không tính chỉ raw size một bản.

### Bài tập F — Nhóm đọc chậm hơn retention

Analytics đã checkpoint offset 1000 và tắt 10 ngày; retention chỉ 7 ngày. Sau restart, earliest retained offset của stream là 9000.

- Có được coi analytics đã xử lý 1001..8999 không?
- Vì sao stored offset còn không đồng nghĩa messages còn?
- Những cách khôi phục nào phù hợp (archive/backfill/source-of-truth)?
- Sau incident cần thêm metrics/alerts nào?

**PASS:** tuyên bố rõ **retention gap**, không silently skip và không tự gọi “replay thành công” khi thiếu window.

### Bài tập G — Crash giữa business COMMIT và store offset

Một reader lấy offset 500, ghi order analytics vào DB và COMMIT thành công, rồi chết trước `context.storeOffset()`. Sau restart, event 500 được nhận lại.

Hãy viết SQL schema inbox với `PRIMARY KEY(reader_group,event_id)` và pseudocode transaction. Chỉ ra vị trí checkpoint an toàn, xử lý duplicate payload hợp lệ và collision cùng ID khác nội dung.

**PASS:** chỉ một business effect committed, duplicate replay được ACK/checkpoint theo semantics, không update lần hai.

### Bài tập H — Producer dedupe theo name và publishing ID

Producer A dùng `name="order-prod"`, phát IDs 0..99. Producer B vô tình dùng **cùng name** và gửi ID 120; A sau đó gửi ID 100.

1. Event ID 100 của A có thể bị broker lọc thế nào?
2. Vì sao không để hai live publishers dùng cùng name?
3. Giải thích sequence increasing/ownership, cách dùng `getLastPublishingId()` và outbox DB.
4. Vì sao native dedupe vẫn không thay consumer idempotency?

**PASS:** chỉ một owner theo name/stream, monotonic publishing IDs và stable business ID riêng.

### Bài tập I — Super stream theo `orderId`

Có 3 partitions; mỗi order phải giữ `created → paid → shipped` theo thứ tự, nhưng order khác được xử lý song song.

- Chọn partition key gì?
- Khi order A đi partition 1, order B partition 2, có cần global ordering không?
- Checkpoint database schema theo group/partition như thế nào?
- Khi thêm partition thứ tư, có nguy cơ order key đổi partition không?
- Nếu một partition có poison event, policies và lag monitoring nên thế nào?

**PASS:** stable key, per-partition ordering/offsets, không hứa global total order.

### Bài tập J — Rebuild projection v2 không tạo double charge

Payment events trong stream còn 30 ngày. Analytics muốn sửa một công thức báo cáo và build `revenue_projection_v2`.

1. Tạo reader group mới hay reset checkpoint của production?
2. Đích ghi dữ liệu có nên là bảng v1 hay v2 riêng?
3. Có nên gọi lại payment gateway khi replay events không?
4. Làm sao biết đã catch up tail và đủ schema versions?
5. Nêu acceptance criteria trước cutover.

**PASS:** isolated side-effect-free rebuild, idempotent projection, verification, cutover/rollback plan.

### Bài tập K — AMQP hay native Stream protocol?

Một ứng dụng Spring Boot hiện có `RabbitTemplate`, chỉ muốn stream một event mỗi phút cho log audit. Một ứng dụng khác muốn hàng triệu messages/s, consumer offsets server-side và super streams.

Yêu cầu chọn API/protocol cho từng ứng dụng, ports, plugin requirements, offset management và monitoring consequences.

**PASS:** AMQP 5672 có thể dùng stream basic features; native Stream protocol 5552 cho advanced features và offset tracking.

### Bài tập L — Checkpoint và parallel processing

Một reader nhận offsets 5,6,7. Work item 7 hoàn thành trước 5,6; code lưu checkpoint 7 ngay khi 7 xong. Process crash trước khi 5,6 COMMIT.

- Điều gì xảy ra khi resume?
- Nếu dùng batch/parallel workers, lưu “highest contiguous processed offset” thế nào?
- Có thể thay thế bằng idempotent inbox + external checkpoint trong cùng DB transaction không?
- Những metadata per partition nào phải theo dõi?

**PASS:** không skip holes, không dùng `MAX(lastOffset)` khi có unfinished lower offsets.

### Bài tập M — Security và retention

Stream có event body chứa địa chỉ giao hàng. Audit yêu cầu 90 ngày; người dùng có quyền yêu cầu xóa dữ liệu theo policy.

1. Đặt quyền read/replay của nhóm Fraud/Audit/Developers thế nào?
2. Có nên lưu địa chỉ raw trong stream 90 ngày không?
3. Phân biệt retention xóa segment và xóa một record theo person ID.
4. Đề xuất tokenization/PII minimization và archive deletion policy.
5. Khi nào cần một kho lưu khác thay stream làm system of record?

**PASS:** không coi `max-age` là cơ chế selective erasure theo từng khách hàng.

### Bài tập N — Theo dõi slowest group

Thiết kế dashboard:

- Earliest retained offset/time, latest tail offset/time.
- Last processed offset/time từng `reader_group + partition`.
- Producer confirm latency, UNKNOWN outcomes.
- Group lag, retention safety margin và data gap incidents.
- Append/read bytes/s, disk/page cache/segment count, replication health.
- Replay jobs và impact lên live SLO.
- Business transaction commit/error/duplicate metrics.

**PASS:** dashboard phát hiện được nhóm có cursor trước earliest retained và không đánh dấu “đã catch up” chỉ vì metrics Ready thấp.

### Biểu mẫu nghiệm thu

```text
Ngày giờ / người thực hiện:
RabbitMQ version / Stream Java Client version:
Vhost / stream / protocol port:
Stream type, replica leader/members:
Retention configured / effective:
Segment size:
Producer event IDs / publishing name/ID:
Publisher confirm ACK/NACK/UNKNOWN:
Group analytics name / first / stored offset:
Group audit name / first / stored offset:
Unnamed replay result:
Tail(next) before/after publish:
Numeric offset attach:
Earliest retained offset / latest tail:
Reader lag / retention gap:
Business DB COMMIT + idempotency evidence (nếu có):
Concurrent consumers/SAC:
Super stream partition key (nếu có):
Security and PII scope:
Artifacts (screenshots / logs / SQL):
PASS / FAIL / uncertainty / owner:
```

## 24. Tự kiểm tra kiến thức

1. RabbitMQ stream khác classic queue ở điều gì quan trọng nhất?
2. Consumer ACK của work queue thường dẫn tới điều gì?
3. Đọc một record trong stream có xóa record đó không?
4. Stream có giữ history vô hạn không?
5. Stream retention xóa dữ liệu theo per-message hay per-segment?
6. `max-age` và `max-length-bytes` có thể cùng áp dụng không?
7. Vì sao 7 ngày retention theo age không bảo đảm lịch sử đủ 7 ngày nếu size limit nhỏ?
8. Vì sao retention có thể không xóa đúng từng message ngay khi đủ tuổi?
9. Consumer checkpoint cũ có ngăn broker xóa segments không?
10. Earliest retained offset tăng vượt group cursor báo hiệu gì?
11. `first` bắt đầu từ message đầu tiên từng tồn tại hay đầu tiên còn retained?
12. `last` có đồng nghĩa `next` không?
13. `next` có đọc messages đã append trước subscription không?
14. Numeric offset có nhất thiết bằng ordinal message không?
15. Vì sao numeric offsets có thể không liên tiếp?
16. Timestamp attach có thể nhận records sớm hơn requested time không?
17. Stream group `analytics-v1` và `audit-v1` có thể đọc cùng event không?
18. Reader audit checkpoint có làm reader analytics tiến lên không?
19. Hai instances cùng consumer name tự chia đều load như Kafka group không?
20. Khi cần một active reader per group, tính năng nào hữu ích?
21. Super stream dùng để giải bài toán gì?
22. Thứ tự trong super stream được bảo đảm theo phạm vi nào?
23. Tại sao cần stable partition key như `orderId`?
24. Tăng số partitions có thể thay mapping key không?
25. Có một global offset duy nhất cho mọi super-stream partition không?
26. AMQP 0-9-1 stream access thường qua port nào?
27. Native Stream protocol thường qua port nào?
28. Plugin nào phải bật để dùng native Stream protocol?
29. AMQP 0-9-1 stream consumers có cần `basicQos`/manual ACK không?
30. AMQP `basicAck` trên stream có xóa message khỏi log không?
31. AMQP stream access có built-in named server-side offset tracking như native plugin không?
32. Spring AMQP `RabbitTemplate` và `RabbitStreamTemplate` khác gì?
33. `RabbitAdmin` có nhất thiết tự declare stream khi ứng dụng chỉ dùng native components không?
34. Native `Producer.send` có đồng bộ đợi confirm không?
35. Publisher confirm callback timeout chứng minh message chưa append không?
36. Native stream broker dedupe dựa vào hai thành phần nào?
37. Stable business `eventId` có phải native publishing ID không?
38. Tại sao chỉ một owner/instance nên dùng cùng producer name?
39. Publishing ID cần monotonic thế nào?
40. `getLastPublishingId()` dùng để giúp việc gì?
41. Named consumer có stored offset thì `OffsetSpecification.first()` luôn được ưu tiên không?
42. Vì sao checkpoint trước DB COMMIT nguy hiểm?
43. Nếu DB COMMIT xong nhưng offset chưa lưu, nguy cơ nào xảy ra?
44. Inbox unique key nên có scope theo gì khi nhiều nhóm cùng cần xử lý?
45. External DB checkpoint có thể atomic với business write không?
46. Nếu xử lý offsets song song, có nên checkpoint offset lớn nhất đã hoàn thành không?
47. Replay để rebuild dashboard có được gọi lại payment API không?
48. Stream có hỗ trợ DLX/priority giống quorum/classic queue không?
49. Khi cần queue retry/DLX nhưng cũng cần history, chọn mô hình gì?
50. Stream replicated có thay backup/archiving không?
51. Vì sao TCP 5552 mở vẫn có thể lỗi kết nối do advertised host?
52. Vì sao nhiều readers có thể làm tăng read IO/network dù producer rate giữ nguyên?
53. Metrics Ready=0 có chứng minh stream không còn history không?
54. Vì sao offset lag đơn thuần có thể sai lệch trong stream có metadata/filtering?
55. Ba tiêu chí quan trọng nhất để quyết định chọn stream là gì?

**Đáp án gợi ý:** (1) Append-only, đọc không phá hủy, replay. (2) Xóa delivery đã ACK khỏi queue. (3) Không. (4) Không, có retention. (5) Segments. (6) Có. (7) Size limit có thể xóa trước. (8) Segment rollover/granularity. (9) Không. (10) Retention gap/data loss risk cho group. (11) Earliest retained. (12) Không, last chunk vs new only. (13) Không. (14) Không. (15) Metadata/offset tracking entries. (16) Có, chunk boundaries. (17) Có. (18) Không. (19) Không mặc định. (20) Single Active Consumer. (21) Scale-out bằng partitions. (22) Per partition. (23) Giữ events một entity cùng partition. (24) Có. (25) Không, per partition. (26) 5672. (27) 5552. (28) `rabbitmq_stream`. (29) Có. (30) Không, credit/flow. (31) Không theo native tracking; external store. (32) AMQP vs native Stream client/template. (33) Không; có thể cần StreamAdmin. (34) Không, async. (35) Không, UNKNOWN. (36) Producer name + publishing ID. (37) Không. (38) Tránh sequence conflict/dedupe nhầm. (39) Tăng đơn điệu. (40) Resume publishing sequence sau restart. (41) Không; stored offset có thể ưu tiên. (42) Có thể skip uncommitted business work. (43) Replay duplicates. (44) Reader group/handler + event ID. (45) Có trong cùng DB, nếu thiết kế đúng. (46) Không nếu lower offsets chưa commit. (47) Không; isolate side effects. (48) Không như queue thông thường. (49) Hybrid history stream + work queue. (50) Không. (51) Broker quảng cáo unreachable node address. (52) Mỗi reader có thể đọc lại cùng bytes, tăng egress/disk. (53) Không. (54) Offsets không liên tiếp và filtering. (55) Nhu cầu replay/history; số readers độc lập; retention/disk/SLO và semantics trade-off.

## 25. Tài liệu tham khảo chính thức và đọc sâu

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams) — định nghĩa append-only, non-destructive reads, retention segments, AMQP `x-stream-offset`, feature matrix và super streams.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream) — bật plugin, listener `5552`, TLS, advertised host/port và topology discovery.
- [RabbitMQ — Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison) — AMQP interoperability vs native protocol, offset tracking/publishing deduplication/super streams.
- [RabbitMQ — Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering) — filter values, chunk-based filtering và client-side post-filtering.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits) — retention limits và giới hạn cấu hình broker.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — lựa chọn queue semantics/ordering và sự khác biệt work queue vs stream.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — broker confirms, consumer acknowledgements và unknown outcomes.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — network failures, client recovery và at-least-once patterns.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking) — ports AMQP/Stream client/replication, firewall và TLS.
- [RabbitMQ — Management/Monitoring](https://www.rabbitmq.com/docs/monitoring) — giám sát resources, metrics và alerts.
- [RabbitMQ — Java Stream Client Documentation](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/) — `Environment`, producer confirms, `ConsumerBuilder`, offsets, manual tracking, native deduplication, super streams.
- [RabbitMQ Tutorial — Java Stream Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream) — Maven/client setup, async producer, non-destructive consumer.
- [RabbitMQ Tutorial — Java Stream Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream) — `first/next/offset`, named consumers và resume.
- [Spring AMQP — Using RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html) — `RabbitStreamTemplate`, `StreamAdmin`, `StreamListenerContainer`, `QueueBuilder.stream()`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — transaction management, listener behavior, integration patterns.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — database unique constraints khi một event được nhận lại.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — bảo vệ producer business transaction → message publication.

> **Ghi nhớ:** Hãy chọn **RabbitMQ Stream** khi yêu cầu trọng tâm là **giữ lịch sử trong một khoảng có kiểm soát, đọc lại theo offset/timestamp và để nhiều logical reader groups cùng đọc một log mà không xóa dữ liệu của nhau**. Chọn **quorum/classic queue** khi yêu cầu trọng tâm là task delivery, manual ACK rồi loại khỏi queue, retry/DLX và các semantics work queue. Stream **không giữ dữ liệu mãi mãi**: retention xóa segments dù reader còn chậm; mỗi group phải lưu/checkpoint offset đúng, và database effects cần idempotent vì replay/crash có thể lặp. Khi stream cần scale-out dùng super stream với **thứ tự theo partition**, khi cần cả history và task processing dùng hybrid với outbox/confirm/idempotency ở các ranh giới.












