# Chống bỏ đói công việc ít ưu tiên và đo ảnh hưởng của prefetch trong RabbitMQ

## 1. Bối cảnh, bài toán và mục tiêu

Một hệ thống **Billing Service** xử lý hai nhóm công việc qua RabbitMQ:

- **HIGH:** khóa giao dịch, xác nhận thanh toán, phản hồi cho người dùng. Thời gian chờ mục tiêu thấp, lưu lượng có thể bùng nổ.
- **LOW:** tổng hợp báo cáo, đồng bộ thống kê, đối soát định kỳ. Không cần tức thì, nhưng **phải hoàn tất trong thời hạn** thay vì bị dời mãi.

Nhóm phát triển bật **message priority** để HIGH được ưu tiên. Khi nhiều message HIGH liên tục đến, các message LOW tăng tuổi chờ. Trong một thử nghiệm khác, message HIGH còn phải đợi những LOW đã được consumer lấy trước vì **prefetch quá lớn**. Hai hiện tượng nghe trái ngược: *LOW bị bỏ đói bởi HIGH* và *HIGH bị trì hoãn bởi LOW đã Unacked*. Cả hai đều có thể xảy ra vì ưu tiên chỉ hoạt động ở những điểm nhất định trên đường đi của message.

Chủ đề của bài là **“Chống bỏ đói công việc ít ưu tiên và đo ảnh hưởng của prefetch”**, thuộc chương **Thứ tự và ưu tiên** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Phạm vi bài học gắn với xây dựng hệ thống nhắn tin bất đồng bộ bằng exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, backpressure, bảo mật và vận hành cluster.

### Sau bài học, bạn có thể

1. Phân biệt **message priority** với **consumer priority**, và phân biệt ưu tiên với cam kết hoàn thành công việc.
2. Giải thích chính xác tại sao **quorum queue từ RabbitMQ 4.3** có thể bỏ đói LOW dưới **strict priority**, trong khi classic queue có cơ chế xen kẽ chống bỏ đói ở tầng queue.
3. Hiểu vì sao `basic.qos`/prefetch có thể che mất tác dụng ưu tiên khi message đã được deliver và đang **Unacked**.
4. Thiết kế **mức phục vụ tối thiểu** cho LOW bằng tách queue/pool, admission control, weighted scheduler hoặc cơ chế aging có kiểm soát.
5. Chọn giới hạn prefetch theo thời gian xử lý, RTT, số consumer, kích thước message và latency mục tiêu.
6. Viết lab Java so sánh thứ tự nhận với `prefetch=1` và `prefetch=8` trong cùng một classic priority queue.
7. Cấu hình Spring AMQP cho hai hàng đợi HIGH/LOW có concurrency riêng và xử lý an toàn.
8. Đo latency **từng mức ưu tiên**: thời gian chờ, p95/p99, tuổi message LOW già nhất, tỉ lệ hoàn tất và khoảng trống không được phục vụ.
9. Phân biệt cách điều tiết tải với consumer ACK, retry/DLX, publisher confirms và durability của quorum queue.
10. Đề xuất một chính sách starvation prevention có **SLO và phương pháp kiểm thử** rõ ràng.

> Phạm vi giao thức: **RabbitMQ AMQP 0-9-1**. Cơ chế priority phụ thuộc **loại queue và phiên bản broker**. Không mặc định áp dụng kết luận này cho RabbitMQ Streams hay một message broker khác.

## 2. “Bỏ đói” (starvation) nghĩa là gì?

**Starvation** là tình trạng một loại công việc *liên tục đủ điều kiện để xử lý* nhưng **không nhận được tài nguyên hoặc không được chọn xử lý trong thời gian không giới hạn**, bởi công việc khác luôn được ưu tiên.

Ví dụ:

```text
Tại t = 0:
  HIGH Ready = 0
  LOW Ready  = 200

Mỗi giây:
  HIGH mới đến = 100/s
  Hệ thống chỉ xử lý tối đa = 80/s

Nếu bộ chọn strict priority luôn lấy HIGH trước:
  HIGH backlog tăng
  LOW Ready tiếp tục nằm trong queue
  LOW có thể không được deliver trong thời gian quan sát.
```

Trong tình huống trên, `λ_high=100/s` và tổng công suất `μ=80/s`. Công suất **không đủ xử lý riêng HIGH**, nên với strict priority **không còn năng lực phục vụ LOW**. Đây là rủi ro thiết kế, không phải bug của RabbitMQ.

### 2.1. Starvation khác latency lớn thông thường

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Queueing delay** | Message đợi đến lượt vì hệ thống có backlog | LOW chờ 2 giây rồi vẫn được phục vụ |
| **Head-of-line blocking** | Công việc trước đang chiếm worker hoặc credit | HIGH đến nhưng consumer giữ tám LOW Unacked |
| **Starvation** | Công việc đủ điều kiện có thể bị trì hoãn vô hạn do chính sách phục vụ | HIGH tới liên tục, LOW không được chọn |
| **Overload** | Tổng arrival rate vượt capacity | Cả HIGH/LOW backlog đều tăng |
| **Priority inversion ở tầng ứng dụng** | HIGH phải chờ tài nguyên do LOW giữ | LOW giữ DB lock làm HIGH đợi |
| **Retry loop** | Một message được giao lại và lỗi liên tục | Poison LOW/ HIGH tiêu tốn credit |
| **Data loss** | Message không còn khả dụng để xử lý theo hợp đồng | TTL/max-length bỏ LOW, không có DLQ hợp lệ |

**Starvation không nhất thiết là message mất.** Một LOW có thể vẫn ở `Ready` trong queue và tăng tuổi chờ. Nhưng khi hết TTL, queue overflow hoặc người vận hành purge, hậu quả chuyển từ **chậm phục vụ** thành **mất khả năng xử lý sự kiện** theo hợp đồng.

### 2.2. Hai nơi dễ phát sinh starvation

1. **Message selection starvation:** Bộ chọn message ưu tiên HIGH ở queue; LOW ở trạng thái Ready quá lâu.
2. **Consumer/resource starvation:** Consumer ưu tiên cao chiếm mọi delivery, hoặc nhóm HIGH chiếm toàn bộ CPU/DB/API slots, làm LOW không có cơ hội chạy dù nó đã được deliver.

Hai trường hợp có cơ chế khắc phục khác nhau; chỉ giảm prefetch có thể giúp tình huống thứ nhất về **priority inversion**, nhưng **không đảm bảo** giải quyết LOW starvation dưới strict priority.

## 3. Message priority và consumer priority không giống nhau

### 3.1. Message priority: chọn **message nào** để deliver

AMQP BasicProperties có trường `priority`:

```java
AMQP.BasicProperties low =
    new AMQP.BasicProperties.Builder()
        .priority(0)
        .deliveryMode(2)
        .messageId("evt-low-1001")
        .build();

AMQP.BasicProperties high =
    new AMQP.BasicProperties.Builder()
        .priority(2)
        .deliveryMode(2)
        .messageId("evt-high-1002")
        .build();

channel.basicPublish(
    "work.events", "jobs.shared",
    true, high, highBody);
```

**Giá trị số càng cao, priority càng cao.** Nhưng priority chỉ tác động khi **queue hỗ trợ priority** và khi có **message Ready đang chờ chọn để deliver**. Một message LOW đã được deliver tới consumer không bị broker thu hồi tức thì chỉ vì HIGH mới đến.

### 3.2. Consumer priority: chọn **consumer nào** nhận

AMQP `basic.consume` hỗ trợ argument `x-priority` với RabbitMQ:

```java
Map<String, Object> args = Map.of("x-priority", 10);

channel.basicConsume(
    "work.jobs.q",
    false,  // autoAck=false
    "",
    false, // noLocal
    false, // exclusive
    args,
    deliverCallback,
    cancelCallback);
```

RabbitMQ ưu tiên gửi delivery tới consumer priority cao đang đủ điều kiện; consumer priority thấp chỉ được nhận khi nhóm cao bị chặn/hết credit hoặc không khả dụng. Nếu nhóm cao luôn ACK nhanh và tiếp tục nhận, **consumer priority thấp có thể không nhận message**.

Đây là **starvation giữa consumers**, hoàn toàn khác việc một message LOW ở Ready chờ HIGH. Đặt `x-priority` trên consumer **không làm tăng `priority` của message**.

### 3.3. Một bảng phân biệt

| Cơ chế | Điều được ưu tiên | Phạm vi | Rủi ro |
| --- | --- | --- | --- |
| Message `priority` | Message có mức cao hơn | Priority queue, phần **Ready** | LOW chờ lâu khi HIGH tới liên tục |
| Consumer `x-priority` | Consumer có giá trị cao hơn | Các subscriptions của **cùng queue** | Consumer priority thấp không nhận |
| `basic.qos(prefetch)` | Không xếp hạng priority; giới hạn inflight | Từng consumer theo RabbitMQ | Prefetch lớn khiến priority bị che bởi Unacked |
| Consumer count | Số đơn vị cạnh tranh nhận | Queue/subscription | Thêm consumers không tự tạo fairness |
| Single Active Consumer | Chỉ một active subscription | Queue | Không có parallelism; không tự đặt ngân sách LOW |
| Dedicated LOW pool | Đặt năng lực riêng cho LOW | Application/workload class | Tốn tài nguyên dự phòng, cần capacity planning |

## 4. Khác biệt then chốt theo RabbitMQ version và queue type

Đây là phần quan trọng nhất nếu bạn đang thiết kế **anti-starvation**.

### 4.1. Classic priority queue: có cơ chế xen kẽ

Với **classic queue**, priority queue được bật khi khai báo `x-max-priority`. RabbitMQ triển khai nhiều sub-queues theo mức priority. Tài liệu chính thức mô tả rằng mỗi **delivery cycle** đi từ mức ưu tiên cao xuống thấp; những HIGH mới đến giữa chu kỳ sẽ chờ chu kỳ tiếp theo. Nhờ đó **LOW không bị starvation hoàn toàn ở tầng chọn message** chỉ vì HIGH tiếp tục đến.

Điều này **không** có nghĩa:

- LOW có SLA chờ tối đa cố định.
- LOW nhận được tỷ lệ throughput bạn chọn, ví dụ chắc chắn 20%.
- LOW không bị nghẽn ở ứng dụng, DB pool hoặc external API.
- Không có data loss từ TTL/overflow hoặc lỗi consumer.

**Classic queue có anti-starvation ở cơ chế chọn message, không phải hợp đồng QoS/SLO end-to-end.** Cần đo tuổi và tỷ lệ LOW được commit thật.

### 4.2. Quorum queue từ RabbitMQ 4.3: strict priority

**RabbitMQ 4.3+** hỗ trợ **32 strict message priority levels từ 0 đến 31** trong quorum queues. Những HIGH có priority lớn hơn được chọn trước LOW đang Ready, theo những ngoại lệ/giới hạn liên quan đến prefetch và redelivery.

Nếu luồng HIGH liên tục khiến hàng HIGH không bao giờ cạn, LOW có thể **bị chờ vô hạn**. RabbitMQ chính thức khuyến nghị **tách queues theo priority class** nếu LOW cần một phần công suất được bảo đảm.

**Quorum queue luôn bật priority** trong phiên bản 4.3+, không cần `x-max-priority`; argument đó chỉ có ý nghĩa cho classic queues. Quorum clamping: priority lớn hơn 31 được xử lý ở mức 31.

**Điểm dễ bỏ sót:** Trong quorum queues từ 4.3, message **không có priority property** được coi như priority **4**, trong khi classic queue xem nó như priority **0**. Nếu LOW định nghĩa bằng priority 0, hãy đặt **tường minh**; không mặc định một message không gắn priority luôn là thấp nhất.

### 4.3. Quorum queue trước 4.3 không dùng strict 32 levels

Theo RabbitMQ:

- Trước RabbitMQ 4.0, quorum queues chưa hỗ trợ message priority.
- RabbitMQ 4.0–4.2 dùng hai nhóm **normal/high**, với tỷ lệ dispatch **2 HIGH : 1 normal** khi cả hai có backlog, để tránh starvation kiểu strict.
- Từ **4.3**, quorum queues chuyển sang **strict priority 0–31**, tạo rủi ro LOW bị bỏ đói khi HIGH liên tục tới.

**Không lấy hướng dẫn tỷ lệ 2:1 trên bản 4.2 áp dụng cho 4.3.** Và không khẳng định mọi queue trong một cluster có priority giống nhau nếu queue types/version hoặc client properties khác.

### 4.4. Classic queue khai báo priority như thế nào?

```java
Map<String, Object> queueArgs =
    Map.of("x-max-priority", 3);

channel.queueDeclare(
    "jobs.shared.priority.q",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    queueArgs);
```

Classic queue chấp nhận mức priority tối đa trong [1,255] khi khai báo, nhưng tài liệu khuyến nghị số mức ưu tiên nhỏ (thường 2–4 mức) để giảm Erlang process/CPU/memory overhead.

Không thể **bật priority queue đang tồn tại** bằng cách redeclare cùng tên với argument khác; có thể gặp `PRECONDITION_FAILED`. Cần topology migration có kiểm soát. Và **user policy không hỗ trợ bật x-max-priority cho classic queue**; dùng queue declaration arguments.

### 4.5. Bảng kiểm tra trước khi quyết định

| Thuộc tính | Classic priority queue | Quorum queue 4.0–4.2 | Quorum queue 4.3+ |
| --- | --- | --- | --- |
| Cần `x-max-priority` | **Có** | Không | Không |
| Số mức ưu tiên | Theo khai báo, tối đa 255 | Hai lớp normal/high | 32 mức 0–31 |
| Không đặt priority | 0 | Theo nhóm normal | 4 |
| Chính sách chọn | Các sub-queue theo chu kỳ | High/normal tỷ lệ 2:1 | **Strict priority** |
| LOW có thể bị starvation ở tầng chọn vì HIGH liên tục? | Cơ chế chu kỳ ngăn starvation hoàn toàn | Tỷ lệ nội bộ chống starvation | **Có** |
| Có guarantee LOW business p99? | **Không** | **Không** | **Không** |
| Dùng riêng quorum cho data safety? | Classic **không** replicated | Quorum replicated | Quorum replicated |

**Phiên bản là điều kiện của kết luận.** Luôn xác minh RabbitMQ broker version, queue type và priority effective trên môi trường thực tế.

## 5. Prefetch ảnh hưởng priority như thế nào?

Prefetch trong AMQP 0-9-1 được đặt bằng `basic.qos`. RabbitMQ thường áp `prefetchCount` **theo từng consumer** thay vì chia sẻ trong toàn channel.

```java
channel.basicQos(1);   // tối đa một delivery Unacked
channel.basicConsume("jobs.shared.priority.q",
                     false, deliverCallback, cancelCallback);
```

- `prefetch=1`: một consumer chỉ giữ một delivery chưa ACK ở thời điểm bình thường.
- `prefetch=8`: consumer có thể giữ tám message chưa ACK, kể cả tất cả là LOW.
- `prefetch=0`: không áp giới hạn QoS, **không phải** “không nhận”.
- `autoAck=true`: broker xem delivery là đã xác nhận khi gửi, nên prefetch **không tạo cửa sổ manual ACK cần thiết** cho bài toán ưu tiên.
- Prefetch không cho broker can thiệp vào một task đang chạy ở ứng dụng.

### 5.1. HIGH mới đến sau khi consumer đã prefetch LOW

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Priority queue
    participant C as Consumer (prefetch=8)
    P->>Q: 8 LOW
    Q-->>C: Deliver LOW-1...LOW-8
    Note over C: Đã giữ 8 LOW Unacked
    P->>Q: HIGH-1
    Note over Q: HIGH-1 đang Ready<br/>nhưng consumer hết credit
    C->>Q: ACK LOW-1
    Q-->>C: Có credit để deliver HIGH-1
    Note over C: Callback/app còn có thể<br/>đang xử lý các LOW được cấp trước
```

Ở tầng queue, HIGH sẵn sàng được chọn trước những LOW **còn Ready**. Nhưng tám LOW đã được deliver đang nằm ở phía client; broker không thể thu hồi chúng chỉ để chèn HIGH lên đầu hàng đợi nội bộ trong JVM.

**Kết quả:** HIGH vẫn có thể phải đợi một hoặc nhiều LOW đã prefetch, dù priority queue hoạt động chính xác.

### 5.2. Prefetch nhỏ giúp khả năng ưu tiên có cơ hội phát huy

Giả sử:

```text
LOW ban đầu = 8
HIGH đến sau = 3
Một consumer xử lý inline mỗi message trong 40ms.

Prefetch=1:
  trước khi HIGH đến, consumer có thể giữ 1 LOW
  khi ACK, HIGH đang Ready được xem xét ưu tiên

Prefetch=8:
  trước khi HIGH đến, consumer có thể đã nhận đủ 8 LOW
  callback xử lý theo thứ tự LOW đã được deliver
  HIGH vẫn chờ trong phần sau của chuỗi callback
```

Các con số là **mô hình**, không phải kết quả benchmark. **Classic queue chống starvation hoàn toàn của LOW không đồng nghĩa HIGH luôn chèn trước mọi LOW đã deliver.**

### 5.3. Prefetch=1 không bảo đảm HIGH có latency tuyệt đối thấp

Nếu một LOW đã được giao, task mất **30 giây** và consumer chỉ có một execution lane, HIGH tới ngay sau nó vẫn phải đợi LOW đó hoàn tất. Prefetch=1 chỉ giới hạn **số delivery đang giữ**, không preempt task.

Để HIGH có deadline nghiêm ngặt, nên có **worker riêng cho HIGH** hoặc deadline-aware scheduler có thể kiểm soát các tài nguyên thực tế ở tầng ứng dụng.

### 5.4. Trade-off về throughput

| Prefetch | Ưu điểm | Rủi ro |
| ---: | --- | --- |
| 1 | Ít LOW Unacked, priority queue dễ chọn HIGH mới đến | Có thể giảm throughput vì chờ delivery/ACK trên RTT lớn |
| 2–4 | Có pipeline vừa phải, giữ số inflight thấp | HIGH đôi khi vẫn xếp sau vài LOW đã deliver |
| 8–32 | Che độ trễ mạng, phù hợp task ngắn đồng đều hơn | Queue Ready có thể thấp dù client đang ôm nhiều LOW |
| Rất lớn | Có thể hữu ích trong vài benchmark đặc thù | Memory/GC, head-of-line delay, recovery burst |
| 0 (unlimited) | Không chặn số inflight bằng QoS | Dễ mất tác dụng priority, backlog chuyển vào client |

Không có giá trị prefetch tối ưu cho mọi message size, queue type, I/O latency, số consumers và SLA. Các dải trên là **điểm thử**, không phải cấu hình RabbitMQ khuyến nghị cho mọi workload.

## 6. Hai cơ chế “bỏ đói” cần được đo riêng

### 6.1. LOW Ready starvation

```text
LOW ở queue:
    ReadyLow = 1000
    OldestLowAge = 10 phút → 20 phút → 30 phút

HIGH vào đều đặn:
    λ_high >= năng lực phục vụ của strict priority queue

LOW được deliver trong 10 phút:
    0
```

Dấu hiệu: LOW chưa được broker chọn deliver. Giảm prefetch **có thể làm priority selection rõ hơn** nhưng **không tạo reserved capacity** cho LOW. Giải pháp là **tách queues, chia công suất hoặc scheduler có fairness**.

### 6.2. HIGH bị chặn sau LOW Unacked

```text
Queue:
    ReadyHigh = 50
    ReadyLow  = 0
Consumer:
    UnackedLow = 20 (đã prefetch trước khi HIGH đến)
    RunningLow = 1, PendingClientLow = 19
```

HIGH không được phục vụ dù đang Ready do consumer hết credit hoặc callback nội bộ bị giữ bởi LOW. Giảm prefetch, dùng bounded workers và/hoặc tách HIGH/LOW queues là cách xử lý.

### 6.3. Consumer priority starvation

```text
Consumer A:
    x-priority=10
    ACK nhanh, thường luôn available

Consumer B:
    x-priority=0
    hiếm khi được broker deliver
```

Ở đây B có thể bị bỏ đói **dù message không gắn bất cứ priority nào**. Muốn mỗi nhóm workers được phân bổ một tỉ lệ việc, đừng giả định consumer priority tự biến thành weighted round-robin; hãy thiết kế **queue separation và scheduler** có chủ đích.

## 7. Công thức capacity để nhận diện rủi ro starvation

Đặt:

- `λH`: tốc độ HIGH đến (message/s).
- `λL`: tốc độ LOW đến.
- `μ`: công suất hoàn tất nghiệp vụ (message/s), sau khi tính giới hạn DB/API và số workers.
- `μH`, `μL`: công suất đã **dành riêng** cho từng nhóm nếu có partition/worker pools.
- `WH`, `WL`: thời gian chờ từ publish/enqueue đến lúc bắt đầu xử lý.
- `SH`, `SL`: thời gian xử lý thực tế.

### 7.1. Strict priority và HIGH không cạn hàng

Nếu `λH ≥ μ` liên tục, không còn dung lượng ổn định cho LOW: `WL` có thể tăng không giới hạn. Ngay cả khi `λH` thấp hơn `μ` trung bình, **HIGH bursts**, long-tail processing hoặc sự cố downstream vẫn khiến LOW chờ rất lâu.

Phải phân biệt:

\[
\lambda_H + \lambda_L < \mu
\]

là điều kiện ổn định trung bình cần trong mô hình đơn giản, **không phải cam kết p99 LOW hay giới hạn chờ tối đa**. Chính sách priority và phân phối thời gian xử lý mới quyết định trải nghiệm thực tế.

### 7.2. Đặt reserved capacity cho LOW

Ví dụ có 6 worker slots:

```text
HIGH có 4 slots riêng.
LOW có 2 slots riêng.

Nếu LOW chưa có việc:
  có thể thiết kế cơ chế "borrow" tài nguyên dư,
  nhưng phải có quy tắc trả slots khi LOW xuất hiện.

Nếu HIGH overload:
  LOW vẫn có 2 slots, không bị HIGH chiếm hết.
```

Để LOW ổn định theo mô hình trung bình, cần `λL < μL` **trên bottleneck thực** (DB/API/CPU), chứ không chỉ ở số Java threads. Nếu hai pool vẫn tranh một external API giới hạn 3 calls/s mà HIGH chiếm cả 3, “2 LOW threads riêng” **không bảo đảm** LOW có cơ hội gọi API.

### 7.3. Đo thời gian chờ thay vì chỉ counts

Với message `m`:

\[
W_\text{queue}(m)=t_\text{start}(m)-t_\text{enqueued}(m)
\]

\[
W_\text{end-to-end}(m)=t_\text{commit}(m)-t_\text{created}(m)
\]

Nếu timestamp đến từ các máy khác nhau có clock skew, phép đo one-way tuyệt đối có sai số; dùng NTP và/hoặc một nguồn thời gian có quan hệ rõ, kết hợp đồng hồ đơn điệu cho đo trong cùng process.

**SLO ví dụ**, do đội ứng dụng tự quyết định:

- HIGH: `p99(W_end-to-end) < 2 giây`.
- LOW: `p95(W_end-to-end) < 5 phút`, **không event nào chờ quá 30 phút** nếu không có lỗi được ghi nhận.
- HIGH/LOW đều phải có retry budget và không được discard âm thầm.

Không suy SLO từ `messages_ready=0`: message có thể đang Unacked, xử lý thất bại hoặc đã rời queue qua TTL/DLX.

## 8. Chọn công cụ chống starvation theo mục tiêu

| Giải pháp | Cứu LOW starvation? | Giảm HIGH delay do prefetched LOW? | Đánh đổi |
| --- | --- | --- | --- |
| Hạ prefetch 20 → 1 | **Không bảo đảm** dưới strict HIGH priority | **Thường có** | Có thể giảm throughput |
| Tăng số consumers chung | Không có reserved share | Có thể giảm khi còn tài nguyên | Tăng tải DB/API, vẫn cạnh tranh |
| Classic priority queue | Có queue-level cycling | Prefetch vẫn là vấn đề | Không replicated, không có SLO per class |
| Quorum strict priority 4.3+ | **Không tự chống** | Prefetch vẫn là vấn đề | Replication tốt, cần reserved LOW capacity |
| Hai queues HIGH/LOW + dedicated pools | **Có cơ sở bảo đảm tối thiểu** khi capacity đủ | **Có**, cô lập delivery | Thêm topology/monitoring |
| Weighted scheduler trên hai queues | Có nếu quota được cưỡng chế | Có thể điều phối | Phức tạp, cần bounded in-flight |
| Aging / deadline-based promotion | Có thể nếu scheduler thật sự chuyển lane đúng hạn | Có thể giúp slow/old công việc | Không phải tính năng tự động của RabbitMQ |
| TTL + DLX | **Không phải fairness** | Không làm HIGH chạy nhanh | Có thể loại hoặc chuyển message, tăng rủi ro mất |
| Consumer `x-priority` | **Không có min share** cho consumer priority thấp | Không trực tiếp | Nhóm consumer thấp có thể bị bỏ đói |
| Quorum queue delivery-limit | Hạn chế poison redelivery | Không ưu tiên công việc | Message có thể dead-letter/discard |

**Khuyến nghị thiết kế:** Nếu “LOW phải được xử lý ít nhất X message/s ngay cả khi HIGH overload” là một **hard requirement**, hãy chọn **năng lực dành riêng hoặc scheduler có quota cưỡng chế**, không chỉ giảm prefetch trên một strict priority queue.

## 9. Mô hình kiến trúc A — tách HIGH và LOW queues

### 9.1. Topology đề xuất

```mermaid
flowchart LR
    P["Publisher<br/>có outbox + confirms"] --> X["work.events<br/>direct/topic exchange"]
    X -->|"work.high"| HQ["work.high.q<br/>durable/quorum"]
    X -->|"work.low"| LQ["work.low.q<br/>durable/quorum"]
    HQ --> HC["HIGH worker pool<br/>4 slots"]
    LQ --> LC["LOW worker pool<br/>2 slots reserved"]
    HC --> D["DB / HTTP downstream"]
    LC --> D
    HQ -->|"retry/DLX"| HD["HIGH retry / DLQ"]
    LQ -->|"retry/DLX"| LD["LOW retry / DLQ"]
```

Mỗi queue có thể có:

- Số consumer và prefetch khác nhau.
- Resource quota riêng, timeout/retry/backoff khác nhau.
- DLX/DLQ và retention phù hợp.
- SLA riêng theo tính chất nghiệp vụ.
- Quorum queue khi cần replicated durability, không cần classic queue chỉ để có priority.

### 9.2. Cẩn thận: chia queue mà vẫn dùng chung bottleneck

Nếu HIGH và LOW cùng tranh 10 connection DB, HIGH có thể chiếm cả 10. Hai queue độc lập **không tự dành connection** cho LOW.

Các biện pháp:

1. Separate worker deployments/CPU quotas khi cần isolation cứng.
2. Separate DB pool hoặc **bulkhead/semaphore** với reserved permits.
3. Rate limiter/quotas theo class ở external HTTP API.
4. Không dùng một executor với unbounded queue chung.
5. Quan sát **pool wait** theo class và end-to-end completion.

### 9.3. Routing contract thay vì sửa priority động

Ví dụ exchange `work.events` kiểu direct:

```text
routingKey="work.high" → work.high.q
routingKey="work.low"  → work.low.q
```

**Class** nên được phân loại bằng business contract; không dựa vào hostname consumer hoặc ai gửi trước. Nếu publisher gửi LOW nhầm sang HIGH route, LOW có thể chiếm reserved HIGH slots.

Nên kiểm tra `mandatory=true`/returns và broker topology để message không bị drop do routing key không tồn tại.

### 9.4. Phân bổ ví dụ

| Thành phần | HIGH | LOW |
| --- | ---: | ---: |
| Queue | `work.high.q` | `work.low.q` |
| Min business slots | 4 | 2 |
| Prefetch mỗi consumer | 2 | 1 |
| SLO minh họa | p99 xử lý ≤ 2s | Không task nào chờ quá 30 phút |
| Rate limit downstream | Có cap HIGH | Có cap LOW độc lập |
| Retry | Nhanh, có backoff | Có thể chậm hơn, có deadline |
| Metrics | p95/p99 HIGH, error | max age LOW, zero-service gaps |

Các số là **giả định để thực hành**. Với workload thực tế, phải đo average service time, p99, CPU/DB/API capacity rồi sizing.

## 10. Mô hình kiến trúc B — weighted scheduling và aging

Nếu muốn HIGH “được ưu tiên” nhưng LOW **không bao giờ bị nhịn tài nguyên quá hạn**, application có thể triển khai một bộ lập lịch theo quota trên hai queues.

### 10.1. Weighted round-robin theo job count

Ví dụ chính sách `3 HIGH : 1 LOW` khi cả hai queues có backlog:

```text
Tick 1: lấy HIGH
Tick 2: lấy HIGH
Tick 3: lấy HIGH
Tick 4: lấy LOW
Lặp lại...

Nếu một queue rỗng:
  lấy queue còn việc, không idle vô lý.
Nếu LOW đang chờ:
  không cho HIGH sử dụng mãi toàn bộ quota.
```

Mô hình này chống **starvation ở cấp lựa chọn tác vụ** nếu scheduler cưỡng chế quota và workers có năng lực. Nhưng nó không bảo đảm LOW nhận đúng 25% **CPU time**: một LOW task có thể mất 10 giây còn HIGH chỉ 10ms. Với job times không đồng đều cần **weighted fair scheduling theo ước lượng cost/time**, hoặc dedicated lanes, không chỉ đếm job.

### 10.2. Vì sao không nên cố dùng `basic.get` như production scheduler ngay?

`basic.get` là request/response pull API, **không chịu consumer prefetch** và thường kém hiệu quả hơn long-lived `basic.consume`. Nếu dùng nó để thực thi lịch weighted, phải tự quản lý:

- Số delivery Unacked từng channel.
- Concurrency và hạn mức bytes.
- Kết quả timeout/connection loss.
- Không ACK sớm khi job chưa commit.
- Tốc độ poll để không busy-wait.
- Không biến client buffer thành hàng đợi vô hạn.

Một bản production thường nên có **hai consumer subscriptions push** nhận vào bounded staging buffers với prefetch thấp, sau đó scheduler cưỡng chế quota **trước khi phân việc**; hoặc đơn giản hơn dùng **dedicated worker pools**.

### 10.3. Aging có kiểm soát

**Aging** làm mức ưu tiên hiệu dụng tăng khi LOW đã chờ quá lâu. Ví dụ business policy:

```text
Normal LOW:
  đợi < 5 phút → chỉ dùng reserved LOW capacity

LOW đã chờ >= 5 phút:
  chuyển vào urgent-repair lane hoặc
  tăng quota LOW tạm thời

LOW đã chờ >= 15 phút:
  cảnh báo on-call, tạm giới hạn HIGH intake nếu hợp đồng cho phép
```

RabbitMQ **không tự tăng trường priority của message khi nó đang nằm trong queue** chỉ vì nó già đi. Muốn aging thật, cần scheduler/worker kiểm tra tuổi, routing hoặc republish một cách an toàn.

**Không ACK original trước khi đảm bảo bản được chuyển tuyến**: cần confirms/returns, idempotency và outbox/durable inbox. Nếu broker đã nhận bản mới mà original ACK thất lạc, có thể có duplicate. Chính sách aging vì vậy phải được thiết kế như **workflow migration/republish**, không như một thuộc tính magic.

### 10.4. Deadline khác priority

Priority mô tả mức quan trọng tương đối. Deadline mô tả **đến lúc nào phải xong**. Một LOW có deadline 5 phút đôi khi cần được phục vụ trước một HIGH mới mà có dư 10 phút; không thể hiện chính xác bằng một priority field cố định.

Nếu có deadline cứng, cân nhắc:

- Scheduler theo earliest deadline first (EDF) ở tầng ứng dụng.
- Reserved capacity + cảnh báo aged messages.
- Calendar/workflow engine có điều phối deadline.
- Một chiến lược degrade/admission control HIGH khi LOW vượt ngưỡng.

Không biến RabbitMQ priority queue thành một general-purpose deadline scheduler mà không thiết kế thêm.

## 11. Khả năng mất dữ liệu và độ đúng nghiệp vụ vẫn phải giữ

### 11.1. Publisher confirms và mandatory returns

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as work.events
    participant Q as work.low.q
    participant C as LOW consumer
    P->>X: Publish LOW (mandatory=true)
    X->>Q: Route theo binding
    X-->>P: Publisher confirm ACK
    Q-->>C: Deliver LOW
    C->>C: Commit transaction + eventId
    C->>Q: Consumer ACK
```

- Publisher confirm ACK không có nghĩa LOW đã được business xử lý.
- Publish unroutable vẫn có thể được confirm ACK; xử lý `basic.return`/NO_ROUTE khi `mandatory=true`.
- Consumer ACK phải sau business commit, hoặc sau khi lưu một durable inbox nếu dùng workflow async.
- Timeout publish confirm là **UNKNOWN**, không tự coi là NACK và sinh eventId mới.
- Starvation SLO tính đến **business commit**, không chỉ queue dispatch.

### 11.2. Retry và dead-letter có thể che mục tiêu starvation

Nếu một LOW poison message bị requeue liên tục, nó có thể chiếm LOW worker slot, khiến các LOW khác chờ. Nếu một LOW được nack `requeue=false` nhưng queue không có DLX, nó có thể bị discard — dashboard LOW backlog giảm nhưng công việc **không được hoàn thành**.

Phải có:

- Retry budget theo failure class.
- Backoff/delay và circuit breaker khi downstream lỗi.
- DLX/DLQ có exchange, binding, queue đích hợp lệ.
- Monitoring DLQ theo class; quy trình sửa và replay.
- Quorum delivery limit (khi dùng quorum queue) được hiểu như một đường dead-letter/discard tiềm năng.

**Một queue trống do TTL/overflow discard không phải bằng chứng starvation đã được xử lý.**

### 11.3. Message priority ảnh hưởng thứ tự nghiệp vụ

Priority queue có thể deliver HIGH mới trước LOW cũ. Nếu hai sự kiện thuộc cùng `aggregateId` bắt buộc xử lý theo `version`, không được gán priority khác nhau rồi mong RabbitMQ vẫn bảo toàn FIFO business.

Hướng an toàn:

- Gửi cùng aggregate qua **một ordered lane**.
- Dùng `eventId` idempotency và `aggregateVersion` guard.
- Tách priority theo **workload class** chỉ khi có thể xử lý đảo thứ tự hoặc có guard.
- Không dùng consumer priorities để “sửa” thứ tự events.


## 12. Lab Java: cùng priority queue, prefetch=1 so với prefetch=8

Lab này minh họa **priority inversion do delivery đã cấp trước**. Chúng ta không cần làm broker overload hay gửi hàng triệu messages. Thay vào đó, dùng một classic priority queue tạm và kiểm soát chính xác **thời điểm HIGH đến**.

### 12.1. Giả thuyết và giới hạn kiểm thử

Trong mỗi lần chạy:

1. Tạo một queue tạm với `x-max-priority=2`.
2. Bật manual ACK và đăng ký **một consumer**.
3. Publish **8 LOW** có `priority=0`.
4. Chờ consumer nhận đủ số delivery theo cửa sổ prefetch, nhưng **chưa ACK**.
5. Publish **3 HIGH** có `priority=2`.
6. Bắt đầu xử lý/ACK tuần tự từng delivery từ client buffer.
7. Quan sát thứ tự bắt đầu xử lý và thời gian HIGH phải chờ kể từ lúc publish.

Chạy hai kịch bản độc lập, `prefetch=1` và `prefetch=8`.

```mermaid
flowchart TD
    A["Tạo priority queue tạm"] --> B["Consumer manual ACK; QoS=P"]
    B --> C["Publish 8 LOW"]
    C --> D["Đợi min(P,8) LOW được deliver<br/>nhưng chưa ACK"]
    D --> E["Publish 3 HIGH"]
    E --> F["Client bắt đầu xử lý<br/>và ACK từng delivery"]
    F --> G["Ghi thứ tự HIGH/LOW<br/>và HIGH wait time"]
    G --> H["Lặp lại với P=1 và P=8"]
```

**Kỳ vọng đúng:**

- Với `prefetch=8`: **tám LOW đã được deliver trước khi HIGH được publish**, nên client xử lý chúng trước trong mô hình callback-buffer FIFO của lab. HIGH không thể vượt những delivery LOW đã tới client.
- Với `prefetch=1`: chỉ một LOW bị giữ trước, nên broker có cơ hội chọn HIGH đang Ready ở lần cấp tiếp theo. **Không khẳng định HIGH luôn được chọn hết trước mọi LOW** vì classic priority queue có chu kỳ chống bỏ đói; chỉ cần đo chúng có thể được ưu tiên sớm hơn.
- Đây **không phải benchmark về quorum strict priority**; sử dụng classic queue để tạo topology lab đơn giản, cô lập và diễn giải prefetch.

### 12.2. Chuẩn bị

- RabbitMQ local ở `localhost:5672`; broker cho phép user lab khai báo temporary queue.
- Java 17+, Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Phiên bản Java client nêu trên là **ví dụ API**, không phải yêu cầu cố định. Chọn bản tương thích/được duyệt trong dự án thật.

**Lab không ghi queue production:** sử dụng tên queue do broker cấp, `exclusive=true` và `durable=false`; queue tự bị xóa khi connection sở hữu đóng. Không chạy phần fault injection trên cluster nghiệp vụ.

### 12.3. Chương trình Java đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class PriorityPrefetchLab {
    private static final int LOW_COUNT = 8;
    private static final int HIGH_COUNT = 3;
    private static final int TOTAL = LOW_COUNT + HIGH_COUNT;

    record Delivery(long tag, String eventId, long dispatchedAtNs) {}

    static void publish(
            Channel publisher,
            String queue,
            String eventId,
            int priority) throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .priority(priority)
                        .contentType("text/plain")
                        .build();

        // Default exchange: routing key là tên queue.
        publisher.basicPublish(
                "", queue, true, props,
                eventId.getBytes(StandardCharsets.UTF_8));
    }

    static void scenario(Connection connection, int prefetch)
            throws Exception {

        try (Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Classic priority queue, chỉ phục vụ lab.
            Map<String, Object> arguments =
                    Map.of("x-max-priority", 2);

            String queue = publisher.queueDeclare(
                    "", false, true, false, arguments).getQueue();

            publisher.confirmSelect();
            consumer.basicQos(prefetch);

            // Buffer cố định đủ chứa 11 deliveries.
            // Production không dùng hàng đợi client vô hạn.
            BlockingQueue<Delivery> buffered =
                    new ArrayBlockingQueue<>(TOTAL);

            CountDownLatch initialLowDeliveries =
                    new CountDownLatch(Math.min(prefetch, LOW_COUNT));

            String consumerTag = consumer.basicConsume(
                    queue,
                    false, // manual acknowledgement
                    (tag, delivery) -> {
                        String eventId = new String(
                                delivery.getBody(),
                                StandardCharsets.UTF_8);

                        Delivery item = new Delivery(
                                delivery.getEnvelope().getDeliveryTag(),
                                eventId,
                                System.nanoTime());

                        if (!buffered.offer(item)) {
                            throw new IllegalStateException(
                                    "Bounded lab buffer unexpectedly full");
                        }

                        if (eventId.startsWith("LOW-")) {
                            initialLowDeliveries.countDown();
                        }
                    },
                    tag -> System.out.println(
                            "Consumer cancelled: " + tag));

            // Publish LOW trước, consumer đã active.
            for (int i = 0; i < LOW_COUNT; i++) {
                publish(publisher, queue, "LOW-" + i, 0);
            }
            publisher.waitForConfirmsOrDie(10_000);

            if (!initialLowDeliveries.await(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timed out waiting for initial LOW deliveries");
            }

            // HIGH tới SAU khi LOW đã lấp prefetch credit.
            for (int i = 0; i < HIGH_COUNT; i++) {
                publish(publisher, queue, "HIGH-" + i, 2);
            }
            publisher.waitForConfirmsOrDie(10_000);

            // Bắt đầu đo từ khi HIGH batch đã confirm.
            // Không phải tuổi message chính xác từ publish đầu.
            long highBarrierNs = System.nanoTime();

            List<String> observedOrder = new ArrayList<>();
            List<Long> highWaitMillis = new ArrayList<>();

            for (int i = 0; i < TOTAL; i++) {
                Delivery delivery =
                        buffered.poll(10, TimeUnit.SECONDS);

                if (delivery == null) {
                    throw new IllegalStateException(
                            "Missing delivery " + i);
                }

                long processingStartNs = System.nanoTime();
                observedOrder.add(delivery.eventId());

                if (delivery.eventId().startsWith("HIGH-")) {
                    long waitMs = TimeUnit.NANOSECONDS.toMillis(
                            processingStartNs - highBarrierNs);
                    highWaitMillis.add(waitMs);
                }

                // Mô phỏng xử lý đồng bộ 15 ms.
                Thread.sleep(15);
                consumer.basicAck(delivery.tag(), false);
            }

            consumer.basicCancel(consumerTag);

            System.out.println(
                    "prefetch=" + prefetch
                            + " processOrder=" + observedOrder);
            System.out.println(
                    "prefetch=" + prefetch
                            + " highWaitAfterBarrierMs="
                            + highWaitMillis);

            publisher.queueDelete(queue);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("priority-prefetch-lab")) {
            scenario(connection, 1);
            scenario(connection, 8);
        }
    }
}
```

### 12.4. Vì sao code này phản ánh prefetch?

Callback chỉ **đưa delivery vào bounded local buffer**, chưa ACK. Broker không thể tiếp tục cấp quá `prefetch` trên subscription khi Unacked đã đầy. Chúng ta cố ý chờ `min(prefetch, 8)` LOW được giao rồi mới publish HIGH.

Sau đó, **một thread chính** nhận từng item trong buffer và ACK qua consumer channel đúng delivery tag:

- Không có thread pool song song gây nhiễu thứ tự xử lý.
- `ACK(tag,false)` chỉ xác nhận một delivery, không ACK nhầm nhiều task.
- Với `prefetch=8`, callback đã có tám LOW trong buffer trước HIGH.
- Với `prefetch=1`, callback chỉ giữ một LOW; broker sẽ xem xét priority queue mỗi khi có credit mới.

Một cảnh báo: RabbitMQ Java client thường dispatch callbacks trên thread do thư viện quản lý, còn thread chính trong lab gửi ACK. ACK đơn lẻ từ thread khác được hỗ trợ trong các điều kiện sử dụng phù hợp; code **không có nhiều publisher threads chia sẻ consumer channel**. Trong production, cần quản lý channel lifetime và concurrent operations cẩn thận.

### 12.5. Cách đọc kết quả mà không ngụy tạo benchmark

Kết quả **minh họa có thể gặp**:

```text
prefetch=1:
  processOrder=[LOW-0, HIGH-0, HIGH-1, ..., LOW-1, ...]
  highWaitAfterBarrierMs=[15, 30, ...]

prefetch=8:
  processOrder=[LOW-0, LOW-1, ..., LOW-7, HIGH-0, ...]
  highWaitAfterBarrierMs=[120, 135, ...]
```

**Các số ở trên là ví dụ mô tả, không phải kết quả đã chạy.** Classic queue có priority scheduling theo chu kỳ và timing broker, nên kết quả thực tế của `prefetch=1` có thể xen kẽ HIGH/LOW khác ví dụ. Trong khi đó, với `prefetch=8`, điều kiện đã chờ tám LOW **được deliver** trước khi phát HIGH giúp phần đầu của local buffer là LOW.

Để báo cáo:

1. Chạy tối thiểu 10–30 lần mỗi kịch bản.
2. Ghi first-HIGH processing-start delay, p50/p95 HIGH delay.
3. Ghi số LOW đã được deliver/Unacked trước HIGH.
4. Giữ producer sequence, client code và số consumer không đổi giữa hai lượt.
5. Kiểm tra broker version và queue type.
6. Không suy từ lab 11 messages rằng production đạt SLO 10.000 messages/s.

### 12.6. Lab không chứng minh “không starvation LOW” trong quorum 4.3

Cấu hình trên dùng **classic queue** và HIGH chỉ xuất hiện một đợt nhỏ. Muốn kiểm tra starvation dưới quorum strict priority phải có **dòng HIGH liên tục trong một khoảng đo được**, kèm LOW tồn tại trước đó. Dùng lab giới hạn duration/max messages, theo dõi LOW completion và stop/cleanup khi xong.

**Không xây test “gửi HIGH cho đến khi LOW được nhận” mà không có timeout**, vì dưới strict priority với HIGH backlog không cạn, test có thể chạy vô hạn.

## 13. Java service pattern: hai queues, reserved LOW worker

Tách queue chỉ giúp anti-starvation khi **consumer và tài nguyên processing** cũng được chia công suất. Mẫu dưới đây đăng ký một consumer subscription trên mỗi channel, dùng manual ACK và một business service được inject từ application.

### 13.1. Provision topology tách biệt

Người vận hành/provisioner tạo trước:

```text
Exchange: work.events        (direct, durable)
  binding work.high → work.high.q
  binding work.low  → work.low.q

work.high.q: durable, cân nhắc quorum queue theo data-safety
work.low.q : durable, cân nhắc quorum queue theo data-safety

Cả hai queue có DLX/retry/DLQ được provision chính xác.
Runtime consumer dùng quyền read phù hợp, không cần configure topology.
```

Mã Java provisioner minh họa (chạy bởi identity có `configure`):

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

public final class PriorityTopology {
    public static void create(Channel admin) throws IOException {
        admin.exchangeDeclare("work.events", "direct", true);

        Map<String, Object> quorum =
                Map.of("x-queue-type", "quorum");

        admin.queueDeclare(
                "work.high.q", true, false, false, quorum);
        admin.queueDeclare(
                "work.low.q", true, false, false, quorum);

        admin.queueBind(
                "work.high.q", "work.events", "work.high");
        admin.queueBind(
                "work.low.q", "work.events", "work.low");

        // Production: provision DLX, binding, retry queues,
        // kiểm tra policy và permissions.
    }
}
```

**Quorum queue trên broker một node lab** vẫn cần hiểu khác biệt với cluster ba node; số thành viên và availability phụ thuộc topology thực. Không redeclare queue đã tồn tại với loại/arguments không tương thích.

### 13.2. Consumer với manual ACK theo transaction

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class PriorityLaneConsumer {

    @FunctionalInterface
    public interface BusinessHandler {
        // Chỉ return khi DB transaction/idempotency đã commit.
        void processAndCommit(String eventJson) throws Exception;
    }

    public static String register(
            Channel channel,
            String queue,
            int prefetch,
            BusinessHandler handler) throws IOException {

        channel.basicQos(prefetch);

        return channel.basicConsume(
                queue,
                false,
                (consumerTag, delivery) -> {
                    long tag =
                            delivery.getEnvelope().getDeliveryTag();
                    String event = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);

                    try {
                        handler.processAndCommit(event);
                    } catch (Exception failure) {
                        // Demo: reject không requeue.
                        // BẮT BUỘC provision DLX/queue retry hoặc DLQ,
                        // nếu không message có thể bị discard.
                        channel.basicNack(tag, false, false);
                        return;
                    }

                    // ACK chỉ SAU business handler commit.
                    channel.basicAck(tag, false);
                },
                consumerTag ->
                        System.out.println(
                                "Cancelled: " + consumerTag));
    }
}
```

**Không coi snippet này là production recovery hoàn chỉnh.** Đối với transient error cần retry/backoff có giới hạn, DLX topology rõ, circuit breaker và trạng thái xử lý. Nếu ACK/NACK I/O thất bại, trạng thái delivery có thể không chắc chắn và cần reconnect/idempotency; không tự gửi ACK lần hai trên channel mới.

### 13.3. Cấp capacity thực sự

Ứng dụng có thể dùng:

```text
HIGH deployment:
  4 pods, mỗi pod 1 consumer, prefetch 2

LOW deployment:
  2 pods, mỗi pod 1 consumer, prefetch 1

Nếu cả hai gọi cùng một hệ thống ngoài:
  HIGH quota/rate limit: 8 concurrent calls
  LOW  quota/rate limit: 2 concurrent calls
  Tổng giới hạn phía downstream: >= 10 calls nếu áp dụng được
```

**Không tự bảo đảm tỷ lệ 4:2 chỉ bằng số consumer**: mỗi job có service time khác nhau, pods có CPU khác nhau và downstream có giới hạn toàn cục. Để LOW có min capacity, reserve cả **worker slots và bottleneck resources**.

## 14. Spring AMQP: hai listener containers có concurrency và prefetch riêng

Với `spring-boot-starter-amqp`, một cấu hình rõ ràng là tạo **hai SimpleRabbitListenerContainerFactory** (SMLC) dùng chung connection factory nhưng giới hạn subscribers/prefetch riêng.

### 14.1. Khai báo hai listener factories

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityListenerConfiguration {

    @Bean("highListenerFactory")
    SimpleRabbitListenerContainerFactory highListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(2);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("lowListenerFactory")
    SimpleRabbitListenerContainerFactory lowListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Khi chạy **một instance**:

- HIGH có 4 consumer subscriptions với `prefetch=2`.
- LOW có 2 subscriptions với `prefetch=1`.
- Tất cả vẫn có thể dùng chung CPU/DB pool trong JVM, nên muốn cô lập mạnh hơn cần tách deployment/resource pools.

Nếu có **3 pods** chạy class trên, cấu hình toàn deployment có thể tạo **12 HIGH và 6 LOW subscriptions**, không chỉ 4/2. Capacity planning phải tính cả replicas.

### 14.2. Listener gọi nghiệp vụ đồng bộ

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PriorityBillingListeners {

    private final PriorityBillingService service;

    public PriorityBillingListeners(PriorityBillingService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "work.high.q",
        containerFactory = "highListenerFactory")
    public void high(String body) {
        // Service validate, commit DB, idempotent theo eventId.
        service.processHighAndCommit(body);
    }

    @RabbitListener(
        queues = "work.low.q",
        containerFactory = "lowListenerFactory")
    public void low(String body) {
        service.processLowAndCommit(body);
    }
}
```

`PriorityBillingService` là business service **do ứng dụng cung cấp**. Ví dụ cố ý không giả tạo database transaction. Trong Spring `AcknowledgeMode.AUTO`, container thường ACK khi listener hoàn thành thành công, khác với AMQP broker `autoAck=true`.

**Quan trọng về lỗi:** `defaultRequeueRejected=false` khiến exception thường đi theo đường reject không requeue; **nếu không cấu hình DLX, message có thể bị discard**. Production cần Spring Retry/backoff/recoverer hoặc retry/DLX topology, phân loại lỗi tạm thời và vĩnh viễn, alert DLQ.

### 14.3. Lưu ý Spring SMLC vs DMLC

- `SimpleMessageListenerContainer` (SMLC) dùng các consumer threads chuyên biệt và có cơ chế thay đổi concurrency.
- `DirectMessageListenerContainer` (DMLC) dùng client dispatch threading model và cấu hình `consumersPerQueue` thay vì SMLC min/max concurrency.
- Không lấy số callback threads làm bằng chứng một class có reserved CPU.
- Framework defaults của `prefetch` có thể phù hợp throughput cao nhưng không phù hợp message chậm/không đồng đều; đặt tường minh.
- Nếu listener gọi `runAsync`/`CompletableFuture` rồi return trước commit, message có thể bị ACK sớm nếu chưa dùng contract async return phù hợp với phiên bản Spring.

### 14.4. Khi yêu cầu fairness thật sự nghiêm ngặt

Để LOW có min throughput ngay cả khi HIGH overload:

1. Tách HIGH và LOW thành **hai deployments** với CPU/memory requests/limits và scaling policy phù hợp.
2. Áp **bulkhead/rate limiter riêng** ở dependency chung.
3. Giữ min LOW replicas không bị autoscaler thu về 0 khi LOW có backlog.
4. Không cho HIGH chiếm toàn bộ external API quota/DB connections.
5. Tạo báo động khi LOW oldest age hoặc zero-service gap vượt SLO.

Bản thân hai `@RabbitListener` trong cùng process **chưa là một hệ thống phân bổ tài nguyên cứng**.

## 15. Đo đúng tác động của prefetch và starvation

### 15.1. Phải đo theo priority class

Không dùng một metric chung “queue processing latency” rồi kết luận LOW khỏe. Khi HIGH chiếm 99% traffic, một p99 chung có thể che phần lớn vấn đề của LOW hoặc ngược lại, tùy mẫu đo.

Tối thiểu nên ghi:

| Metric | Phân theo | Giải thích |
| --- | --- | --- |
| `ready_high`, `ready_low` | priority class | Backlog còn chờ broker dispatch |
| `unacked_high`, `unacked_low` | priority class, consumer | Message đã giao nhưng chưa ACK |
| `queue_wait_p50/p95/p99` | HIGH/LOW | Đợi từ enqueue đến business start |
| `end_to_end_p95/p99` | HIGH/LOW | Từ event created đến DB commit |
| `oldest_low_age_seconds` | LOW | Chỉ số starvation rất nhạy |
| `low_completed_rate` | LOW | LOW có thật sự được phục vụ? |
| `high_completed_rate` | HIGH | LOW reservation có ảnh hưởng HIGH SLA? |
| `low_zero_service_gap_seconds` | LOW | Khoảng liên tiếp không LOW nào được commit |
| `consumer_prefetch` | consumer/channel | Cửa sổ inflight thực |
| `messages_ready`, `messages_unacknowledged` | queue | Phân biệt Ready và Unacked tổng |
| `client_executor_pending` | service | Backlog đang bị giữ trong JVM |
| `db_pool_wait_p95`, `http_429_rate` | class/resource | Downstream có chặn LOW không? |
| `redelivery_rate`, `dlq_count` | class | Retry/lỗi có che sự thật completion? |
| `broker_memory/disk_alarm` | broker | Flow control từ broker |

Tên metric ở đây là **gợi ý instrument ứng dụng**, không phải cam kết RabbitMQ exporter có sẵn đúng tên.

### 15.2. Quorum 4.3 có thông tin per-priority trong Management UI

Tài liệu RabbitMQ 4.3+ cho biết quorum queue expose **message counts theo priority** trong Management UI. Chúng giúp kiểm tra LOW còn Ready trong khi HIGH được cấp liên tục.

Với classic priority queue và các phiên bản khác, **đừng giả định** mọi exporter tự cung cấp histogram/oldest age theo mức. Có thể cần publisher gắn `workClass`/`createdAt`, consumer ghi start/commit, và database/outbox theo dõi event chưa xử lý.

**Không thường xuyên “Get messages” từ Management UI trên production để đo tuổi LOW**; thao tác đọc message có thể ảnh hưởng delivery và quan sát. Dùng metrics và nguồn sự kiện có cấu trúc.

### 15.3. Ba định nghĩa “wait time” đừng nhầm

```text
t_created: event được commit ở nguồn (outbox)
t_published: publisher thực sự publish
t_delivered: client nhận delivery
t_started: worker bắt đầu nghiệp vụ
t_committed: transaction nghiệp vụ hoàn tất

publish_lag       = t_published - t_created
broker_queue_wait = t_delivered - t_published
client_wait       = t_started - t_delivered
business_time     = t_committed - t_started
end_to_end        = t_committed - t_created
```

Để tìm HIGH bị chặn bởi prefetch LOW, cần quan sát **client_wait** hoặc khoảng HIGH không được deliver dù Ready. Để tìm LOW starvation strict priority, quan sát **broker_queue_wait/oldest LOW Ready age** và LOW completion rate.

Timestamp lấy từ nhiều host có thể chịu clock skew; đồng bộ NTP và dùng `System.nanoTime()` cho phép đo trong một process.

### 15.4. Chỉ số “LOW zero-service gap” rất hữu ích

Định nghĩa:

```text
low_zero_service_gap =
  now - timestamp của lần LOW business commit gần nhất
  (chỉ xét khi LOW backlog > 0)
```

Ví dụ:

```text
LOW Ready = 400
HIGH Ready = 1200
low_zero_service_gap = 180 seconds

=> Có 400 LOW đang chờ và 3 phút không LOW nào commit.
   Cần điều tra starvation/capacity, không đợi trung bình che mất.
```

Không dùng gap nếu không có LOW backlog: không xử lý LOW khi LOW không có việc **không phải starvation**.

### 15.5. Đo min service share

Trong cửa sổ 60 giây:

\[
\text{LOW service share} =
\frac{\text{LOW commits}}{\text{LOW commits} + \text{HIGH commits}}
\]

Nếu SLA yêu cầu tối thiểu 10% *job count* cho LOW khi cả hai backlog dương, nên theo dõi share đó trong các cửa sổ liên tiếp. Nhưng tỉ lệ job count không phản ánh tài nguyên khi mỗi class có thời gian khác nhau.

Nên đo thêm:

- % CPU time, DB connections/requests, HTTP tokens tiêu thụ bởi từng class.
- LOW `p95/p99` và max age.
- Overall capacity và errors/retries.
- % low tasks **hoàn tất đúng deadline**, không chỉ đã deliver.


## 16. Ma trận benchmark để kiểm tra fairness và prefetch

Không so sánh hai giá trị prefetch bằng một mẫu 10 messages rồi áp ngay cho production. Phải có **mô hình tải, số đo, ngưỡng thất bại và thời gian kết thúc test**.

### 16.1. Những biến phải cố định

- Cùng RabbitMQ version, queue type, exchange, bindings và message priority.
- Cùng số consumer, số replicas, resource quotas và CPU/DB/API constraints.
- Cùng payload size và phân phối thời gian xử lý (không chỉ trung bình).
- Cùng arrival rate HIGH/LOW, burst duration và tỷ lệ errors/retries.
- Manual ACK sau commit, publisher confirms và xử lý mandatory returns nếu bắt buộc route đúng.
- Warm-up, nhiều lần chạy, ghi số mẫu p95/p99; không tổng hợp các class làm một.

### 16.2. Bốn thử nghiệm cốt lõi

| Test | Kịch bản | Câu hỏi |
| --- | --- | --- |
| **A — Prefetch hoarding** | Classic queue, 8 LOW đến trước rồi 3 HIGH; prefetch 1/8 | HIGH bị chặn sau LOW Unacked bao lâu? |
| **B — Strict HIGH flood** | Quorum ≥4.3, HIGH arrival duy trì ≥ capacity; LOW backlog có sẵn | LOW có bị chờ không giới hạn trong thời gian đo? |
| **C — Classic cycling** | Classic priority queue, backlog HIGH/LOW duy trì, prefetch nhỏ | Có LOW deliveries xen kẽ và đạt business SLO không? |
| **D — Reserved LOW pool** | Hai queues, chia 4 HIGH + 2 LOW slots, HIGH flood như B | LOW còn min completion rate và max age chấp nhận được không? |

**Test B phải có timeout hữu hạn**, giới hạn total messages/bytes, memory/disk guardrail và cleanup. Không chạy vòng HIGH tới khi LOW được phục vụ vì dưới strict priority LOW có thể không được chọn trong suốt thời gian HIGH không cạn.

### 16.3. Mẫu bảng ghi kết quả

| Test | Prefetch | HIGH p99 wait (ms) | LOW p99 wait (ms) | Oldest LOW (s) | Max LOW gap (s) | LOW commit/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 classic | 1 | Đo | Đo | Đo | Đo | Đo |
| A2 classic | 8 | Đo | Đo | Đo | Đo | Đo |
| B quorum strict | 1 | Đo | Đo | Đo | Đo | Đo |
| C classic cycling | 1 | Đo | Đo | Đo | Đo | Đo |
| D separate queues | 1–2 | Đo | Đo | Đo | Đo | Đo |

Không điền số tưởng tượng rồi trình bày như dữ liệu benchmark. Cần ghi broker/client version, queue type, network latency, message size, percentile method và khoảng quan sát.

### 16.4. Khi nào kết luận cấu hình đạt?

SLO **minh họa**, do nhóm nghiệp vụ tự quyết định:

```text
HIGH:
  p99 end-to-end <= 2 giây

LOW:
  p95 end-to-end <= 5 phút
  max pending age <= 30 phút
  khi LOW còn backlog trong mọi cửa sổ 60 giây:
    có ít nhất 1 LOW business commit

RELIABILITY:
  không mất event vì route sai hoặc DLX thiếu
  retry duplicate xử lý idempotent
```

SLO phải dựa trên **business commit** hoặc durable inbox commit theo contract; không xem broker deliver thành công đồng nghĩa event đã hoàn tất.

## 17. Lỗi, retry và quorum queue có thể thay đổi phép đo

### 17.1. Một LOW “biến mất” không có nghĩa đã được phục vụ

Nếu LOW có TTL 10 phút nhưng starvation kéo dài 15 phút, message có thể hết hạn rồi bị dead-letter hoặc discard. `messages_ready` giảm nhưng **LOW commit rate vẫn bằng 0**.

Cần:

- TTL, retention và DLQ phù hợp thời hạn.
- Báo động tuổi message trước TTL.
- DLX exchange, binding và queue đích thực sự hợp lệ.
- Quy trình sửa và replay sau khi điều tra.
- Không dùng max-length/overflow âm thầm drop những event quan trọng.

### 17.2. Quorum 4.3 returned/requeued messages

Quorum queues có delivery limit để xử lý poison messages sau nhiều lần redelivery. Message vượt giới hạn có thể dead-letter/discard tùy cấu hình.

Với **quorum 4.3**, RabbitMQ có đường xử lý riêng cho returned/requeued messages: tài liệu mô tả chúng được thêm vào returned-message queue và được phục vụ theo thứ tự return, **không giữ thứ tự strict original priority như các Ready deliveries mới**. Vì thế khi benchmark phải tách **first deliveries** và **redeliveries**.

### 17.3. NACK requeue=true không tự tạo backoff

```java
// ANTI-PATTERN khi downstream liên tục lỗi:
catch (Exception failure) {
    channel.basicNack(tag, false, true);
}
```

Một poison event HIGH có thể được giao lại nhanh, tiếp tục chiếm quota HIGH. Một LOW lặp lỗi cũng có thể làm LOW pool dành riêng không hoàn thành các LOW khác. Cần retry có delay, circuit breaker, attempts budget và DLQ.

### 17.4. Priority và thứ tự theo business key

Nếu event v1 được đánh dấu LOW, v2 cùng `orderId` được đánh dấu HIGH, v2 có thể được giao/commit trước v1. Dùng ordered lane hoặc `aggregateVersion` guard, durable inbox chờ gap.

**Không hy sinh tính đúng đắn của state machine để nâng thứ tự ưu tiên message.**

## 18. Theo dõi bằng RabbitMQ Management và ứng dụng

### 18.1. CLI chẩn đoán

```bash
# Quan sát queue backlog và consumer count.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Consumer subscriptions; kiểm tra priority/prefetch
# theo field mà broker version cung cấp.
rabbitmqctl list_consumers -p /

# Số delivery chưa ACK trên channels.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Xác minh routing, tránh nhầm mất LOW vì binding sai.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# Chính sách DLX, TTL, quorum hoặc giới hạn theo queue.
rabbitmqctl list_policies -p /
```

Các field và lệnh hỗ trợ tùy broker version/vhost. Dùng `rabbitmqctl help` của phiên bản thực. Với quorum priority trên RabbitMQ 4.3+, Management UI có thể hiển thị **per-priority message counts**; những phiên bản và exporter khác không nhất thiết cung cấp cùng trường.

### 18.2. Consumer capacity không phải fairness metric

Consumer capacity (tên cũ consumer utilisation) phản ánh khả năng queue deliver ngay cho consumers theo thời gian. Nó không trả lời LOW đã chờ bao lâu, có được business commit không, hay có bị expired.

Kết hợp:

- Ready/Unacked theo queue và class nếu có.
- LOW oldest age và zero-service gap.
- HIGH/LOW business p95/p99 latency.
- Client pending tasks, CPU, GC và downstream DB/API wait.
- Retry/redelivery và dead-letter counts.
- Publisher confirm latency/returns/UNKNOWN.

### 18.3. Log có cấu trúc, không lộ payload nhạy cảm

```text
eventId=evt-low-1001
workClass=LOW
priority=0
queue=work.low.q
consumerTag=low-worker-2
prefetch=1
redelivered=false
createdAt=2026-11-28T03:00:00Z
startedAt=2026-11-28T03:01:20Z
committedAt=2026-11-28T03:01:20.4Z
queueWaitMs=80000
businessDurationMs=400
result=COMMITTED
```

Thời gian một chiều giữa host có thể sai do lệch đồng hồ; đồng bộ NTP và ghi thời điểm ở nguồn nhất quán. Không log toàn payload chứa PII, token, số thẻ hoặc secrets chỉ để debug fairness.

## 19. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| LOW Ready tăng, HIGH luôn tồn | Quorum 4.3 strict priority | Tách queues + reserved LOW service |
| HIGH đến nhưng đợi sau nhiều LOW | LOW đã được prefetch/Unacked | Hạ prefetch, tách HIGH lane |
| Consumer x-priority thấp không nhận | Consumer x-priority cao luôn available | Bỏ ưu tiên consumer hoặc dùng queue riêng |
| Classic priority LOW vẫn chậm | Queue cycling không đủ bảo đảm SLA; downstream nghẽn | Đo LOW commits, reserved capacity |
| LOW p95 tốt nhưng một số chờ giờ | Tail cực đoan bị percentile che | Max age, zero-service gap, deadline alert |
| Ready thấp, Unacked cao | Client đã ôm backlog | Bounded executor, giảm prefetch |
| LOW Ready giảm mà commits=0 | TTL/overflow/DLX/ACK sớm | Kiểm tra dropped/DLQ và nghiệp vụ |
| HIGH flood làm LOW HTTP call chờ | Shared downstream quota | Bulkhead/reserved permits |
| Priority không đặt nhưng LOW đến sai mức | Quorum default priority 4 | Set priority tường minh |
| Retry tăng mạnh, throughput giảm | Requeue storm/poison event | Backoff, circuit breaker, DLQ |
| Upgrade 4.2 lên 4.3 làm LOW chờ lâu | Quorum đổi ratio sang strict | Test version-specific, tách queues |
| Reserved LOW làm HIGH p99 xấu | HIGH thiếu capacity | Điều chỉnh sizing, tối ưu downstream |

## 20. Những anti-pattern cần tránh

1. Cho rằng `x-max-priority` điều khiển priority quorum 4.3; argument này áp cho classic queue.
2. Cho rằng classic queue bảo đảm LOW nhận đúng 25% **business throughput**.
3. Đặt `prefetch=0` với ý “không nhận LOW”; thực tế đây là unlimited QoS.
4. Dùng broker autoAck cho task cần commit bền.
5. Tăng prefetch để HIGH nhanh hơn khi nhiều LOW đã được deliver.
6. Hạ prefetch về 1 rồi tuyên bố LOW hết starvation dưới strict HIGH flood.
7. Tách Java threads nhưng để một HTTP limiter/DB pool dùng chung không quota.
8. Dùng consumer priority như weighted scheduler có guaranteed share.
9. Cho rằng RabbitMQ tự aging priority trong Ready queue.
10. ACK original trước khi publish retry/aging copy được xác nhận.
11. Chỉ nhìn queue Ready, bỏ qua Unacked, backlog trong client và DLQ.
12. Gộp HIGH/LOW vào một percentile rồi bỏ qua LOW tail latency.
13. Coi DLX như một backup an toàn mặc định mà không kiểm tra binding.
14. Đếm số consumer như số tasks thực sự chạy.
15. Scale LOW worker deployment về 0 khi vẫn còn LOW backlog.
16. Cố preempt tác vụ thấp ưu tiên đang commit mà không hỗ trợ cancellation.
17. Benchmark strict priority bằng một vòng HIGH không giới hạn và không có deadline.
18. Dùng message priority làm cách thay thế version guard cho sự kiện cùng aggregate.

## 21. Bài tập tình huống có đáp án

**Câu 1.** Quorum queue RabbitMQ 4.3 còn HIGH Ready liên tục và LOW đang chờ. LOW có thể bị chờ vô hạn không?

**Đáp án:** Có. Strict priority 0–31 có thể khiến LOW không được chọn khi HIGH backlog không cạn. Cần min LOW capacity hoặc scheduler fair.

**Câu 2.** Classic priority queue có cùng strict priority với quorum 4.3 không?

**Đáp án:** Không. Classic dùng các sub-queue và delivery cycles chống starvation hoàn toàn ở tầng chọn message, nhưng không hứa business SLA.

**Câu 3.** Quorum RabbitMQ 4.2 khác 4.3 ở việc ưu tiên thế nào?

**Đáp án:** 4.2 có hai nhóm normal/high với tỉ lệ 2 HIGH : 1 normal trong điều kiện phù hợp; 4.3 có strict 32 levels.

**Câu 4.** Quorum 4.3 nhận LOW priority 0 và một message không đặt property priority. Message thứ hai có priority bao nhiêu?

**Đáp án:** 4, cao hơn LOW 0. Classic không đặt priority được coi là 0.

**Câu 5.** Prefetch=20, consumer đã giữ 20 LOW Unacked rồi HIGH đến. Broker có thu hồi 20 LOW không?

**Đáp án:** Không. Message đã deliver không bị preempt chỉ vì HIGH mới đến.

**Câu 6.** Prefetch=1 có bảo đảm HIGH xử lý ngay dưới 1 ms không?

**Đáp án:** Không. HIGH vẫn có thể đợi một LOW đang chạy, RTT và downstream latency.

**Câu 7.** `basic.qos(0)` nghĩa gì?

**Đáp án:** Không áp giới hạn prefetch count (unlimited); không phải tắt consume.

**Câu 8.** Consumer priority 10 ACK rất nhanh, consumer priority 0 có chắc nhận 10% messages không?

**Đáp án:** Không. Consumer priority thấp có thể bị bỏ đói vì nhóm cao liên tục available.

**Câu 9.** Muốn LOW luôn hoàn tất ít nhất 5/s khi HIGH quá tải thì cần gì?

**Đáp án:** Dedicated LOW capacity hoặc scheduler quota cưỡng chế, đồng thời reserve downstream bottleneck và đo LOW commits/s.

**Câu 10.** Có LOW workers riêng nhưng HIGH chiếm mọi DB connections. LOW đã có min service guarantee chưa?

**Đáp án:** Chưa. Phải giới hạn cạnh tranh ngay tại DB/API bottleneck.

**Câu 11.** RabbitMQ có tự tăng priority LOW đã chờ 10 phút không?

**Đáp án:** Không. Aging cần cơ chế của ứng dụng/workflow, republish/migration an toàn và idempotency.

**Câu 12.** Ready=0 có chứng minh cả HIGH/LOW đã xử lý không?

**Đáp án:** Không. Message có thể Unacked, trong client, expired/dead-lettered hoặc ACK sớm.

**Câu 13.** LOW p95 chờ một phút nhưng oldest LOW age hai giờ. Có thể tuyên bố không starvation?

**Đáp án:** Không. Phải theo dõi max/oldest age, zero-service gap và deadline misses.

**Câu 14.** Hạ prefetch 8→1 giúp HIGH p99 nhưng làm tổng throughput giảm. Có nên rollback luôn?

**Đáp án:** Không nhất thiết. Đánh giá cả HIGH/LOW SLO; có thể dùng queue separation hoặc tăng capacity.

**Câu 15.** Vì sao `newFixedThreadPool(4)` không đủ để bảo vệ memory khi prefetch lớn?

**Đáp án:** Fixed thread pool Java thường có unbounded task queue. Cần semaphore/bounded executor và prefetch phù hợp.

**Câu 16.** LOW bị nack `requeue=false` nhưng không có DLX. Có tự động lưu LOW vào DLQ không?

**Đáp án:** Không. Message có thể bị discard; cần DLX route và queue đích hợp lệ.

**Câu 17.** Tại sao test “gửi HIGH cho tới khi LOW hoàn tất” là nguy hiểm?

**Đáp án:** Dưới strict priority, test có thể không dừng và làm quá tải broker. Cần duration/message cap và cleanup.

**Câu 18.** Hai HIGH consumers và một LOW consumer ở mỗi pod, có bốn pods. Tổng subscription tối đa theo cấu hình?

**Đáp án:** Tám HIGH và bốn LOW khi tất cả listeners active. Phải tính downstream quotas toàn deployment.

**Câu 19.** v1 LOW và v2 HIGH cùng một orderId. Có bảo đảm version order trong một priority queue không?

**Đáp án:** Không. Dùng ordered lane, aggregateVersion guard hoặc durable inbox xử lý gap.

**Câu 20.** Vì sao classic queue có anti-starvation nhưng LOW business commit vẫn có thể ngưng lâu?

**Đáp án:** Worker lỗi/chậm, dependency bị HIGH chiếm, retry hoặc thiếu quota; queue-level fairness không đồng nghĩa business completion guarantee.

**Câu 21.** Báo cáo chỉ có HIGH p99=150 ms, không đo LOW. Đã đủ chọn prefetch production chưa?

**Đáp án:** Chưa. Cần LOW oldest age, latency, commit rate, high/low backlog và downstream saturation.

**Câu 22.** Quorum 4.3 requeued messages luôn được dispatch theo priority gốc không?

**Đáp án:** Không. Returned messages có đường xử lý riêng theo returned order; cần tách first delivery và redelivery khi đo.

## 22. Checklist trước khi đưa vào production

- Đã xác minh **RabbitMQ version, queue type và priority behavior** theo phiên bản?
- Đã đặt priority **tường minh**, đặc biệt khi quorum default cho message không có property là 4?
- Có SLO riêng HIGH/LOW, gồm p95/p99, oldest LOW age và deadline?
- Phân biệt LOW Ready starvation với HIGH bị giữ sau LOW Unacked?
- Có prefetch hữu hạn, không hiểu `0` là “không cấp”?
- Đã benchmark prefetch 1/2/4/8 với workload thật và nhiều lần chạy?
- Có giới hạn bounded executor, message bytes và inflight?
- Nếu LOW cần guaranteed share, có queue/pool riêng hoặc scheduler với quota cưỡng chế?
- Có reserved **DB/API/CPU** capacity cho LOW ở bottleneck thực?
- Có min LOW replicas/slots khi autoscaling và HIGH traffic tăng?
- Đã thử HIGH flood trên quorum 4.3 và đo LOW starvation?
- Đã đánh giá classic cycling không đồng nghĩa business SLA?
- Nếu dùng consumer priority, đã hiểu nhóm consumer ưu tiên thấp có thể đói?
- Có metrics theo class: Ready, Unacked, p99, oldest age, zero-service gap, commits/s?
- Có publisher confirms, mandatory returns và outbox khi hợp đồng yêu cầu?
- Consumer ACK sau commit, idempotency theo eventId và version guard khi cần?
- Có retry delay/budget, DLX/DLQ hợp lệ, không có requeue storm?
- TTL/overflow có phù hợp retention và không drop âm thầm?
- Đã thử connection loss, consumer cancel và quorum failover trong môi trường riêng?
- Có quyền tối thiểu, TLS, secrets management và bảo mật dữ liệu trong DLQ?
- Có ngưỡng alert và runbook khi LOW oldest age vượt SLO?
- Có rollback plan khi thay prefetch/quota khiến HIGH hoặc LOW xấu đi?

## 23. Tổng kết

**Đối với RabbitMQ, priority là chính sách chọn message để deliver, không phải cam kết mọi message đều hoàn tất trong thời hạn.** Phải phân biệt hai vấn đề:

- **LOW starvation:** Với **quorum queues từ RabbitMQ 4.3**, strict priority 0–31 có thể khiến LOW chờ vô hạn khi HIGH luôn Ready. Classic priority queue dùng cơ chế cycling chống starvation ở tầng queue, nhưng vẫn phải đo business SLA.
- **HIGH bị trì hoãn bởi LOW đã prefetched:** Những LOW đã được broker deliver và đang Unacked không tự bị thu hồi khi HIGH mới đến. Hạ prefetch giúp broker có cơ hội chọn HIGH trong những lần cấp tiếp theo, nhưng không preempt task đang chạy.

Để bảo đảm phục vụ cả HIGH và LOW, nên:

1. Đặt **prefetch hữu hạn**, đo ảnh hưởng với cùng workload và theo từng priority class.
2. Chọn **reserved LOW capacity** hoặc scheduler fair khi LOW có giới hạn tuổi chờ/min throughput bắt buộc.
3. Dành quota ở **downstream bottlenecks**, không chỉ ở số consumer threads.
4. Đo **LOW oldest age, zero-service gaps, HIGH/LOW p95/p99 và business commits**, không chỉ queue length.
5. Giữ publisher confirms, manual/Spring AUTO ACK sau commit, retry/DLX, quorum durability và idempotency để starvation không biến thành mất event.

**Câu hỏi vận hành quan trọng:** *Khi HIGH đến liên tục, LOW có một lượng tài nguyên xử lý tối thiểu và một chỉ số chứng minh đã được xử lý, hay chúng ta chỉ biết broker đang giao nhiều HIGH hơn?*

### Tài liệu tham khảo chính thức

- [RabbitMQ — Priority Support in Queues: Classic vs Quorum, Starvation, Prefetch](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Quorum Queues: Strict Priorities 4.3+, Returned Messages](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — RabbitMQ 4.3 Release Highlights (2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
