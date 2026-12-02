# Chênh lệch tốc độ giữa nguồn, bộ xử lý và nơi ghi kết quả

Một dịch vụ thanh toán phát **12.000 sự kiện/giây** vào pipeline Java. Khâu chuẩn hóa, lọc và gom nhóm xử lý được **10.000 sự kiện/giây**, nhưng database ở cuối chỉ ghi bền vững được kết quả tương đương **7.000 sự kiện/giây**. Trong vài phút đầu, hệ thống có thể trông như đang chạy tốt: CPU chưa cao, các API còn phản hồi và nhiều sự kiện đã được nhận vào hàng đợi. Tuy nhiên, **lượng dữ liệu chưa hoàn tất đang tăng**. Nếu không điều tiết, hàng đợi sẽ đầy, heap tăng, GC kéo dài, timeout xuất hiện, và các lần retry còn có thể làm tải nặng hơn.

Tình huống này thuộc chủ đề **“Chênh lệch tốc độ giữa nguồn, bộ xử lý và nơi ghi kết quả”** của chương **Điều tiết tải**, module **DATA_PROCESSING**. Trong một pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng **Java Collections và Stream API**, cần phân biệt tốc độ ở từng ranh giới, xác định điểm nghẽn thật, giới hạn bộ đệm, lan truyền **backpressure**, giữ tính đúng khi retry, và đối soát những sự kiện đã nhận, đã xử lý, đã ghi kết quả.

Không có phép tối ưu nào vừa cho phép nguồn phát vô hạn, vừa giữ toàn bộ backlog trong RAM hữu hạn, vừa buộc một sink chậm phải luôn theo kịp. Nếu tải đến **lớn hơn năng lực phục vụ trong thời gian đủ dài**, hệ thống cần **giảm tốc nguồn, tăng năng lực, đệm bền vững có ngân sách, thay đổi kế hoạch xử lý hoặc chính sách từ chối được công bố**.

## 1. Ba tốc độ không phải một tốc độ

Ta xét đường đi đơn giản:

```mermaid
flowchart LR
    A["Nguồn / broker"] -->|"λ: sự kiện được cung cấp"| B["Queue đầu vào có giới hạn"]
    B --> C["Validate → normalize → filter → group/join"]
    C -->|"μp: kết quả xử lý"| D["Queue đầu ra có giới hạn"]
    D --> E["Sink: DB / log / object storage"]
    E -->|"μs: ghi bền vững"| F["Kết quả đã commit"]
    D -. "Backpressure" .-> C
    B -. "Backpressure" .-> A
```

Ký hiệu trong một khoảng đo cố định:

- `λ` (*arrival rate*): tốc độ sự kiện **đầu vào nguồn muốn cấp**, ví dụ 12.000 events/s.
- `μp` (*processing capacity*): năng lực xử lý ổn định của khâu xử lý, đo bằng **events/s của đúng workload**.
- `μs` (*sink capacity*): năng lực ghi đầu ra bền vững, quy đổi theo **số sự kiện nguồn tương ứng mỗi giây** trong điều kiện đã xác định.
- `q_in`: số sự kiện đang chờ processor.
- `q_out`: số quyết định/kết quả đang chờ sink.
- `B_in`, `B_out`: sức chứa hữu hạn của từng hàng đợi, nên có cả hạn mức **số bản ghi và byte**.

**Lưu ý đơn vị:** không luôn đúng khi nói “sink ghi 7.000 dòng/s tương đương 7.000 events/s”. Một sự kiện nguồn có thể bị lọc, vào nhánh cách ly, join thành nhiều kết quả, hoặc được gộp trong một partial. Vì vậy cần xác định tỷ lệ chuyển đổi **output records per input event**, cũng như chi phí mỗi lần ghi. Trong mô hình trên, `μs` đã được **quy đổi về events đầu vào/giây**; nếu không quy đổi, không thể lấy các tốc độ khác đơn vị đem trừ trực tiếp.

### 1.1. Điểm nghẽn quyết định thông lượng dài hạn

Với một đường pipeline tuần tự và chi phí ổn định, thông lượng hoàn tất lâu dài xấp xỉ:

```text
effectiveThroughput <= min(
    sustainableSourceAdmission,
    processorCapacity,
    sinkEquivalentCapacity
)
```

Đây là **giới hạn trên định hướng**, không phải phương trình bảo đảm throughput. Thực tế còn có serialization, tranh chấp khóa, I/O, lỗi/retry, chi phí commit và hiệu ứng batching.

| Kịch bản | Tốc độ nguồn | Processor | Sink tương đương | Dấu hiệu chính |
| --- | ---: | ---: | ---: | --- |
| Cân bằng có dư công suất | 5.000/s | 8.000/s | 7.000/s | Hàng đợi có thể hấp thụ burst và giảm lại |
| Processor chậm nhất | 12.000/s | 7.000/s | 10.000/s | `q_in` tăng trước |
| Sink chậm nhất | 12.000/s | 10.000/s | 7.000/s | `q_out` đầy trước; áp lực truyền ngược về `q_in` |
| Source thấp hơn năng lực | 2.000/s | 10.000/s | 8.000/s | Worker có thời gian rảnh; không nhất thiết là lỗi |
| Sink lỗi hoàn toàn | 6.000/s | 10.000/s | 0/s tạm thời | Queue đầu ra đầy, processor phải dừng/giảm, nguồn cũng bị điều tiết |

**Không nên chỉ xem CPU của processor.** Nếu processor đang chờ sink, CPU thấp có thể là triệu chứng nghẽn ghi, không có nghĩa cần giảm số worker hay phần xử lý đang rảnh là vô dụng.

### 1.2. Sự kiện đi qua nhiều trạng thái

Một sự kiện có thể ở một trong những mốc:

```text
SOURCE_BACKLOG  (nguồn còn giữ, chưa giao cho consumer)
    ↓
ADMITTED        (được đưa vào queue hoặc inbox đã định nghĩa)
    ↓
PROCESSED       (đã có quyết định dữ liệu / kết quả tạm)
    ↓
SINK_COMMITTED  (quyết định/kết quả và dấu vết đã bền vững)
    ↓
SOURCE_COMMITTED (tiến độ nguồn được chốt tương ứng)
```

**`PROCESSED` không mặc nhiên là `SINK_COMMITTED`.** Processor có thể đã tính đúng tổng tiền trong RAM nhưng crash trước khi ghi database. **`ADMITTED` không mặc nhiên là đã lưu bền vững**, trừ khi hợp đồng ingress nói rõ việc nhận đã được ghi vào durable inbox/log. Không được công bố “đã xử lý đủ” chỉ vì số dòng đã poll bằng số dòng nguồn phát.

## 2. Chênh lệch tốc độ tạo backlog như thế nào?

Nếu nguồn muốn cấp ở tốc độ `λ` và tầng sau có thể phục vụ ở `μ` trong một giai đoạn ổn định, khi `λ>μ` và còn đủ dữ liệu để xử lý:

```text
backlogGrowthRate ≈ λ - μ
backlogAfter(t)  ≈ backlogAtStart + (λ - μ) × t
```

Ví dụ:

```text
λ = 12.000 events/s
μp = 10.000 events/s
μs = 7.000 events/s
nghẽn cuối: μ = 7.000 events/s (đã quy đổi)

backlog tăng ≈ 5.000 events/s
sau 60 giây ≈ 300.000 events chưa hoàn tất
sau 5 phút ≈ 1.500.000 events chưa hoàn tất
```

Nếu mỗi sự kiện đang chờ tốn trung bình **600 byte**, 300.000 sự kiện tương đương khoảng **180 MB dữ liệu** theo ước lượng thô, chưa tính overhead queue, `String`, buffer, object, state và khoảng trống GC.

Đây là **lượng việc chưa xong ở toàn hệ**, **không nhất thiết** là số event còn nằm trong JVM. Nếu có backpressure đúng, một phần lớn backlog có thể được giữ ở **broker hoặc storage**, trong khi queue trong RAM vẫn hữu hạn.

### 2.1. Khi queue đã đầy, công thức tăng thay đổi vị trí

Với queue có sức chứa `B=10.000`, khâu producer không được liên tục thêm khi queue đã đầy. Nếu processor/sink chỉ nhận được 7.000 events/s còn nguồn muốn gửi 12.000, cần một trong các hướng:

1. **Giảm/tạm dừng cấp dữ liệu** từ nguồn có khả năng giữ backlog.
2. **Đưa dữ liệu vào durable queue/spool** với chính sách dung lượng, retention và phục hồi.
3. **Tăng năng lực xử lý/ghi** nếu bottleneck có thể mở rộng.
4. **Từ chối có phản hồi** để producer retry theo hợp đồng.
5. **Giảm hoặc lấy mẫu dữ liệu** chỉ với loại dữ liệu được nghiệp vụ cho phép mất mát và có metric ghi nhận.

Nếu chỉ tăng `-Xmx` hay tăng sức chứa queue RAM từ 10.000 lên 100.000 khi `λ>μ` kéo dài, bạn **chỉ dời thời điểm queue đầy**. Tốc độ hoàn tất tối đa của sink vẫn không đổi.

### 2.2. Thời gian chờ thường tăng trước khi xảy ra OOM

Ngay cả khi chưa chạm giới hạn bộ nhớ, khách hàng có thể nhìn thấy dữ liệu chậm nhiều phút. Lưu lượng đầu ra càng nhỏ hơn lưu lượng đầu vào, các sự kiện cuối queue càng phải chờ lâu.

Trong **hệ ổn định** với thời gian quan sát đủ dài và ranh giới định nghĩa nhất quán, **Little’s Law** cho biết:

```text
L ≈ λ_completed × W

L: số công việc trung bình nằm trong hệ
λ_completed: throughput hoàn tất trung bình
W: thời gian một công việc ở trong hệ trung bình
```

Ví dụ nếu ổn định ở 2.000 events/s và trung bình có 6.000 sự kiện trong phạm vi chờ/xử lý, thời gian trung bình tương ứng khoảng **3 giây**. **Không áp trực tiếp công thức steady-state này cho backlog đang tăng không giới hạn**, vì hệ chưa ổn định; càng không dùng một tỷ lệ trung bình để phủ nhận p99 latency của event bị kẹt.

### 2.3. Burst khác quá tải kéo dài

| Kiểu tải | Đặc tính | Hướng xử lý |
| --- | --- | --- |
| **Burst ngắn** | Nguồn đột ngột gấp 5 lần trong vài giây rồi giảm | Bounded queue, batch write, hấp thụ burst và đo drain time |
| **Quá tải kéo dài** | `λ>μ` nhiều phút/giờ | Điều tiết nguồn hoặc nâng throughput bền vững |
| **Sink bị tạm ngắt** | `μs≈0` trong lúc bảo trì/lỗi | Dừng upstream, lưu bền vững có ngân sách, retry có backoff |
| **Hot key** | Một partition 80% event, phần còn lại rảnh | Partial combine, keyed partitioning phù hợp, tránh skew |
| **Long-tail payload** | Một vài record rất lớn/tốn CPU | Bound bytes/time, phân loại kích thước, kiểm thử p99 |
| **Retry storm** | Lỗi khiến số attempt tăng mạnh | Backoff+jitter, retry budget, circuit breaker phù hợp |

Một hệ thống chỉ dựa vào **tốc độ trung bình trong ngày** dễ thất bại trước burst, hot key hoặc tình trạng sink mất kết nối dù tổng ngày không vượt công suất.

## 3. Phân biệt hàng đợi, backpressure, rate limiting và load shedding

Những thuật ngữ này thường đi cùng nhau nhưng giải quyết vấn đề khác nhau.

| Cơ chế | Hành động | Dữ liệu có bị mất không? | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Buffer/queue** | Tạm giữ công việc trước tầng chậm | Không, nếu lưu đúng và không tràn | Queue RAM có hạn và không bền khi crash |
| **Backpressure** | Tầng sau phát tín hiệu giảm/tạm dừng đầu vào | Không phải mục tiêu bỏ dữ liệu | Phải truyền tín hiệu tới nơi có thể giảm hoặc giữ nguồn |
| **Rate limiting** | Hạn chế tốc độ yêu cầu vào hệ | Tùy giao thức, có thể từ chối | Producer cần biết retry/giảm tốc |
| **Batching** | Gom nhiều event vào một thao tác | Không theo bản chất | Có thể tăng throughput sink nhưng tăng latency mỗi event |
| **Load shedding** | Chủ động loại bớt việc | **Có thể mất dữ liệu** | Chỉ dùng khi được phép, có ghi nhận/trả lời minh bạch |
| **Autoscaling** | Tăng tài nguyên worker | Không trực tiếp | Vô ích nếu sink hoặc hot key vẫn là bottleneck |
| **Durable spool/inbox** | Đẩy backlog sang storage bền hơn | Không nếu retention/commit được bảo đảm | Disk, chi phí I/O và retention vẫn có hạn |

### 3.1. Backpressure là một tín hiệu theo chiều ngược dòng

```mermaid
sequenceDiagram
    participant S as Source
    participant Q1 as Input queue
    participant P as Processor
    participant Q2 as Output queue
    participant DB as Sink
    S->>Q1: Gửi batch
    Q1->>P: Chuyển event
    P->>Q2: Đưa kết quả
    Q2->>DB: Ghi
    DB-->>Q2: Ghi chậm / không còn năng lực
    Note over Q2: Output queue đạt giới hạn
    Q2-->>P: Không nhận thêm / chờ
    Note over P,Q1: Processor không thể rút queue đầu vào
    Q1-->>S: Queue đầu vào đầy, giảm/tạm dừng nhận
```

Nếu chỉ đặt `ArrayBlockingQueue` ở Q1 nhưng processor vẫn tiếp tục đẩy vô hạn sang Q2 không giới hạn, vấn đề không được giải quyết; nó **chuyển vị trí** sang Q2. Phải giới hạn **mọi chặng có tích lũy công việc** hoặc xác định một chặng lưu bền vững có ngân sách rõ.

### 3.2. Không đồng nhất “không drop trong RAM” với “không mất qua crash”

`queue.put(event)` có thể chờ tới khi có chỗ và không tự bỏ event. Nhưng nếu đã trả ACK cho producer trong khi event chỉ nằm ở RAM, crash vẫn có thể làm mất dữ liệu.

Một đường nhận an toàn theo hợp đồng **không mất đã chấp nhận** thường cần:

```text
Nguồn có replay
    -> durable inbox/log đã xác nhận
    -> processor có state/checkpoint
    -> sink ghi bền vững idempotent
    -> chốt tiến độ nguồn
```

**At-least-once delivery** có thể mang lại bản ghi trùng khi retry, do đó business event key và dedup/state idempotent vẫn cần thiết. Tín hiệu backpressure **không tự bảo đảm exactly-once effect**.

## 4. Ba vị trí nghẽn và cách chẩn đoán

### 4.1. Nguồn nhanh hơn processor

```text
source: 10.000 event/s
processor: 6.000 event/s
sink: 9.000 event/s tương đương
```

`q_in` tăng trước, processor bận, `q_out` có thể thấp. Đừng tăng số kết nối tới database nếu bottleneck là parse JSON, normalize timestamp, join lookup hoặc xử lý quá nhiều object. Hãy đo từng stage, giảm allocation, cân nhắc chunk, dùng worker pool có giới hạn, và xem có khóa nóng/race/shared lock hay không.

### 4.2. Processor nhanh hơn sink

```text
source: 8.000 event/s
processor: 11.000 event/s
sink: 4.000 event/s tương đương
```

`q_out` đầy rồi processor phải đợi, kéo theo `q_in` tăng. Nếu processor bận chờ `CompletableFuture.join()` của sink, tăng thread xử lý có thể chỉ làm **nhiều kết quả chờ ghi hơn**. Tập trung vào tối ưu sink: bulk write, transaction batch hợp lý, index/constraint, connection pool, giới hạn IOPS, kích thước payload, contention và idempotency.

### 4.3. Sink ổn nhưng nguồn phát không đều

Nguồn có thể gửi 20.000 event trong một giây rồi dừng 9 giây; throughput trung bình 2.000/s, nhưng queue vẫn cần đủ **khả năng hấp thụ burst** hoặc điều tiết. Đừng suy luận queue không bao giờ đầy chỉ từ trung bình 10 giây.

Với nguồn theo nhiều partition, cần đo **p95/p99 độ trễ, queue depth, processing rate và source lag từng partition**, không chỉ trung bình toàn hệ. Một partition kẹt có thể chứa tất cả event của tenant quan trọng.

## 5. Java Collections và Stream API: nơi nào cần giới hạn?

Các collection trong Java phục vụ các vai trò khác nhau:

| Collection/cơ chế | Vai trò | Cảnh báo |
| --- | --- | --- |
| `ArrayDeque<Event>` | Queue FIFO đơn luồng để mô phỏng pipeline | Không tự đặt capacity và không thread-safe |
| `ArrayBlockingQueue<Event>` | Queue đa luồng có **sức chứa cố định** | Cần xử lý `offer=false`, timeout, shutdown |
| `LinkedBlockingQueue<Event>` | Queue đa luồng, có thể cấu hình capacity | Không bỏ qua việc chọn capacity; default rất lớn |
| `ThreadPoolExecutor` | Giới hạn số worker và tùy biến queue task | `newFixedThreadPool` có thể có queue task không giới hạn |
| `Semaphore` | Giới hạn tổng in-flight hoặc số request sink | Phải luôn trả permit cả khi exception/cancellation |
| `Map<GroupKey, Stats>` | State nhóm/partial aggregate | Số khóa có thể tăng vô hạn nếu không có retention/spill |
| `CompletableFuture` | Phối hợp công việc bất đồng bộ | Tạo future không giới hạn vẫn tốn RAM dù thread pool hữu hạn |
| `Stream` / `Collector` | Biến đổi, nhóm, tổng hợp **tập hữu hạn** | `sorted`, `distinct`, `groupingBy` và `toList` có thể giữ nhiều state |

### 5.1. Queue đầy: đừng bỏ qua giá trị trả về

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

boolean admitted = queue.offer("event-E1");
if (!admitted) {
    // Chưa tiếp nhận: giữ ở nguồn/durable log hoặc trả retry theo hợp đồng.
    throw new IllegalStateException("INPUT_BACKPRESSURE");
}

boolean admittedAfterWait =
    queue.offer("event-E2", 200, TimeUnit.MILLISECONDS);
if (!admittedAfterWait) {
    // Không trả ACK đã nhận nếu event chưa được giữ an toàn.
    throw new IllegalStateException("ADMISSION_TIMEOUT");
}
```

Ví dụ chỉ cho thấy cách **giới hạn admission**, không phải giao thức bền vững hoàn chỉnh. `offer` thành công chỉ chứng minh đã vào **queue RAM**. Nếu cần ACK “đã nhận bền vững”, phải có durable handoff trước khi ACK.

### 5.2. Batching có thể làm sink nhanh hơn nhưng không tự chữa quá tải

Giả sử mỗi lần gọi database có 4 ms round-trip và mỗi event chỉ chiếm một phần nhỏ thời gian serialize. Ghi từng event có thể bị dominated bởi round-trip; gom 100 event trong một transaction có thể cải thiện throughput đáng kể. Tuy nhiên:

- Batch càng lớn càng tăng **thời gian chờ đủ batch**, kích thước payload và thời gian rollback.
- Batch write không nên giữ toàn bộ backlog trong `List` trước khi gửi.
- Database có thể có **lock contention, WAL/fsync, index, quota và IOPS**; batch quá lớn có thể chậm hơn batch vừa phải.
- Nếu một hàng trong batch lỗi, cần xác định **toàn bộ batch rollback** hay có partial success; không được tự giả định tất cả 100 đã commit.
- Khi retry, phải có `batchId`/`eventId` và sink upsert/idempotency để không cộng tiền hai lần.

Với pipeline tổng hợp, **partial aggregation trước sink** thường giảm số lượng row phải ghi: 10.000 event của cùng nhóm có thể tạo một bản `(GroupKey,count,sum)` thay vì 10.000 lần ghi. Nhưng cần merge partial đúng, tránh lặp partial sau retry, và không dùng cách này nếu downstream bắt buộc lưu **từng sự kiện chi tiết**.

### 5.3. Phân biệt đọc theo batch với công bố kết quả cuối

```java
// Ví dụ batch hữu hạn vừa RAM: nguồn phải cung cấp batch có giới hạn.
var partial = batch.stream()
    .filter(e -> e.status().equals("PAID"))
    .collect(java.util.stream.Collectors.groupingBy(
        Event::group,
        java.util.stream.Collectors.reducing(
            java.math.BigDecimal.ZERO,
            Event::amountVnd,
            java.math.BigDecimal::add
        )
    ));
```

`partial` là **số liệu của batch**, không tự là tổng vĩnh viễn của nhóm. Một `GroupKey` có thể xuất hiện ở các batch sau, nên output cần có cơ chế merge/update đúng. Trên stream vô hạn, `collect(groupingBy(...))` không tự tạo kết quả cuối ngay được; phải có keyed state/window và trigger theo hợp đồng.

## 6. Mô hình Java 17: sink chậm làm backpressure lan ngược

Ví dụ sau là **mô phỏng xác định theo các lượt `tick`**, không phải đo tốc độ thật theo giây. Mỗi tick mô phỏng ba bước theo thứ tự:

1. Sink hoàn tất nhiều nhất **2 quyết định** đang chờ ở queue đầu ra.
2. Processor xử lý nhiều nhất **3 sự kiện** từ queue đầu vào, nhưng **chỉ khi còn chỗ trong queue đầu ra**.
3. Nguồn cố cấp nhiều nhất **4 sự kiện**, nhưng chỉ được tăng con trỏ nguồn khi event **thực sự được admission** vào queue đầu vào.

Cấu hình:

| Thông số mô phỏng | Giá trị | Vai trò |
| --- | ---: | --- |
| `SOURCE_PER_TICK` | 4 | Mức nguồn muốn cấp mỗi tick |
| `PROCESSOR_PER_TICK` | 3 | Số record processor xử lý tối đa/tick |
| `SINK_PER_TICK` | 2 | Số outcome sink commit tối đa/tick |
| `INPUT_CAPACITY` | 5 | Số sự kiện chờ processor tối đa |
| `OUTPUT_CAPACITY` | 3 | Số outcome chờ sink tối đa |

Nguồn là một `List` bất biến nhỏ với **14 lượt nhận**, để phân biệt dữ liệu **chưa đưa vào queue** với dữ liệu **đã vào queue mà chưa ghi sink**. Trong thực tế, danh sách nguồn phải được thay bằng broker/log/inbox **có khả năng replay và lưu bền vững**, nếu hợp đồng yêu cầu không mất event.

### 6.1. Dữ liệu và hợp đồng

Mỗi lượt nhận có `(tenantId,eventId,status,amountVnd,eventTime)`. Tiền VND phải là **số nguyên không âm**. Khóa chống trùng là `(tenantId,eventId)`: cùng key và nội dung chuẩn hóa giống nhau được xem là duplicate; cùng key nhưng tiền khác là conflict bị cách ly. Nhóm doanh thu là `(businessDay,tenantId)`, ngày xác định từ `Instant` theo `Asia/Ho_Chi_Minh`.

| Loại dữ liệu | Số lượt | Ý nghĩa |
| --- | ---: | --- |
| 10 giao dịch `PAID` duy nhất | 10 | Tính vào doanh thu |
| 1 `CANCELLED` hợp lệ | 1 | Accepted nhưng excluded khỏi doanh thu |
| 1 delivery trùng `T1/E2` | 1 | Không cộng thêm doanh thu |
| 1 amount âm của `T1/E12` | 1 | Rejected do vi phạm hợp đồng |
| 1 conflict `T1/E1` cùng key nhưng tiền khác | 1 | Rejected, không ghi đè event đã chấp nhận |
| **Tổng lượt nhận** | **14** | **11 accepted unique + 1 duplicate + 2 rejected** |

Bốn nhóm doanh thu cuối:

| Ngày nghiệp vụ | Tenant | Count | Sum (VND) |
| --- | --- | ---: | ---: |
| 2026-11-28 | T1 | 1 | 250 |
| 2026-11-28 | T2 | 1 | 60 |
| 2026-11-29 | T1 | 5 | 580 |
| 2026-11-29 | T2 | 3 | 240 |
| **Tổng** | | **10** | **1.130** |

Điểm cốt lõi: **sink chậm không làm thay đổi phép tính**, vì khi queue đầy, source giữ lại sự kiện chưa được nhận, còn processor chỉ xử lý khi có chỗ cho outcome. Chương trình đếm số tick bị chặn, độ lớn queue tối đa và đối soát các quyết định.

### 6.2. Chương trình độc lập

Lưu thành `SourceProcessorSinkDemo.java` khi thực hành Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class SourceProcessorSinkDemo {
    static final int SOURCE_PER_TICK = 4;
    static final int PROCESSOR_PER_TICK = 3;
    static final int SINK_PER_TICK = 2;
    static final int INPUT_CAPACITY = 5;
    static final int OUTPUT_CAPACITY = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record EventKey(String tenant, String eventId) {}
    record GroupKey(LocalDate day, String tenant)
            implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0 ? d : tenant.compareTo(other.tenant);
        }
    }

    record Raw(String sourceRef, String tenant, String eventId,
               String status, String amountVnd, String eventTime) {}

    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, GroupKey group) {}

    record Decision(String sourceRef, String kind,
                    Event event, String reason) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        GroupKey group = new GroupKey(
            time.atZone(BUSINESS_ZONE).toLocalDate(), tenant);
        return new Event(
            new EventKey(tenant, id), status, amount, time, group);
    }

    // Bộ xử lý có state dedup trong RAM, chỉ phục vụ mô phỏng.
    static final class Processor {
        final Map<EventKey, Event> uniqueByKey = new HashMap<>();

        Decision decide(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem ex) {
                return new Decision(
                    raw.sourceRef(), "REJECTED", null, ex.getMessage());
            }
            Event previous = uniqueByKey.putIfAbsent(event.key(), event);
            if (previous == null) {
                return new Decision(
                    raw.sourceRef(), "ACCEPTED", event, "VALID_UNIQUE");
            }
            if (previous.equals(event)) {
                return new Decision(
                    raw.sourceRef(), "DUPLICATE", null, "SAME_EVENT");
            }
            return new Decision(
                raw.sourceRef(), "REJECTED", null,
                "CONFLICTING_EVENT_ID");
        }
    }

    // "Commit" chỉ là ghi vào state trong RAM để demo; production
    // phải dùng durable sink / transaction và có thể xử lý lại.
    static final class Sink {
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<String> audit = new ArrayList<>();
        long committed, accepted, duplicate, rejected, included, excluded;

        void commit(Decision decision) {
            audit.add(decision.sourceRef()
                + ":" + decision.kind() + ":" + decision.reason());
            committed++;
            switch (decision.kind()) {
                case "ACCEPTED" -> {
                    accepted++;
                    Event event = decision.event();
                    if (event.status().equals("PAID")) {
                        included++;
                        groups.merge(
                            event.group(),
                            new Stats(1, event.amountVnd()),
                            Stats::plus
                        );
                    } else {
                        excluded++;
                    }
                }
                case "DUPLICATE" -> duplicate++;
                case "REJECTED" -> rejected++;
                default -> throw new IllegalStateException(
                    "UNKNOWN_DECISION");
            }
        }

        long groupCount() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal groupSum() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    record Simulation(Sink sink, int ticks, int admitted,
                      int processed, int sourceBackpressureTicks,
                      int processorBackpressureTicks,
                      int peakInputQueue, int peakOutputQueue) {}

    static Simulation run(List<Raw> source) {
        // Chạy đơn luồng, ArrayDeque không được dùng làm queue đa luồng.
        ArrayDeque<Raw> input = new ArrayDeque<>();
        ArrayDeque<Decision> output = new ArrayDeque<>();
        Processor processor = new Processor();
        Sink sink = new Sink();
        int cursor = 0;
        int admitted = 0;
        int processed = 0;
        int ticks = 0;
        int sourceBlockedTicks = 0;
        int processorBlockedTicks = 0;
        int peakInput = 0;
        int peakOutput = 0;

        while (cursor < source.size()
                || !input.isEmpty() || !output.isEmpty()) {
            ticks++;

            // 1. Sink hoàn thành nhiều nhất 2 quyết định đã chờ.
            int toCommit = Math.min(SINK_PER_TICK, output.size());
            for (int i = 0; i < toCommit; i++) {
                sink.commit(output.removeFirst());
            }

            // 2. Chỉ xử lý nếu output queue còn chỗ.
            int processedThisTick = 0;
            while (processedThisTick < PROCESSOR_PER_TICK
                    && !input.isEmpty()
                    && output.size() < OUTPUT_CAPACITY) {
                Raw event = input.removeFirst();
                output.addLast(processor.decide(event));
                processedThisTick++;
                processed++;
            }
            if (processedThisTick < PROCESSOR_PER_TICK
                    && !input.isEmpty()
                    && output.size() == OUTPUT_CAPACITY) {
                processorBlockedTicks++;
            }

            // 3. Source chỉ tiến cursor cho bản ghi được admission.
            int desired = Math.min(
                SOURCE_PER_TICK, source.size() - cursor);
            int available = INPUT_CAPACITY - input.size();
            int actual = Math.min(desired, available);
            for (int i = 0; i < actual; i++) {
                input.addLast(source.get(cursor));
                cursor++;
                admitted++;
            }
            if (actual < desired) {
                sourceBlockedTicks++;
            }

            peakInput = Math.max(peakInput, input.size());
            peakOutput = Math.max(peakOutput, output.size());
            if (ticks > 1_000_000) {
                throw new IllegalStateException("NO_PROGRESS_GUARD");
            }
        }

        return new Simulation(
            sink, ticks, admitted, processed,
            sourceBlockedTicks, processorBlockedTicks,
            peakInput, peakOutput);
    }

    // Một đường kiểm tra tuần tự, không dùng hàng đợi hai tầng.
    static Sink recompute(List<Raw> raw) {
        Processor processor = new Processor();
        Sink reference = new Sink();
        for (Raw item : raw) {
            reference.commit(processor.decide(item));
        }
        return reference;
    }

    static void assertSame(Sink actual, Sink expected) {
        Set<GroupKey> keys = new TreeSet<>();
        keys.addAll(actual.groups.keySet());
        keys.addAll(expected.groups.keySet());
        for (GroupKey key : keys) {
            Stats a = actual.groups.get(key);
            Stats b = expected.groups.get(key);
            if (a == null || b == null
                    || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_RECONCILIATION_FAILED: " + key);
            }
        }
        if (actual.committed != expected.committed
                || actual.accepted != expected.accepted
                || actual.duplicate != expected.duplicate
                || actual.rejected != expected.rejected
                || actual.included != expected.included
                || actual.excluded != expected.excluded) {
            throw new IllegalStateException("COUNTER_MISMATCH");
        }
    }

    static Raw raw(int sequence, String tenant, String eventId,
                   String status, String amount, String time) {
        return new Raw(
            "events#" + sequence, tenant, eventId, status, amount, time);
    }

    public static void main(String[] args) {
        List<Raw> source = List.of(
            raw(1, "T1", "E1", "PAID", "100",
                "2026-11-29T00:01:00+07:00"),
            raw(2, "T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            raw(3, "T2", "E3", "PAID", "150",
                "2026-11-29T00:03:00+07:00"),
            raw(4, "T1", "E4", "PAID", "250",
                "2026-11-28T23:59:00+07:00"),
            raw(5, "T2", "E5", "PAID", "50",
                "2026-11-29T00:05:00+07:00"),
            raw(6, "T1", "E6", "PAID", "75",
                "2026-11-29T00:06:00+07:00"),
            raw(7, "T1", "E7", "PAID", "125",
                "2026-11-29T00:07:00+07:00"),
            raw(8, "T2", "E8", "PAID", "60",
                "2026-11-28T23:58:00+07:00"),
            raw(9, "T2", "E9", "PAID", "40",
                "2026-11-29T00:09:00+07:00"),
            raw(10, "T1", "E10", "PAID", "80",
                "2026-11-29T00:10:00+07:00"),
            raw(11, "T1", "E11", "CANCELLED", "500",
                "2026-11-29T00:11:00+07:00"),
            // Cùng E2/tenant, cùng Instant, chỉ khác cách viết status/time.
            raw(12, "T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            raw(13, "T1", "E12", "PAID", "-10",
                "2026-11-29T00:13:00+07:00"),
            raw(14, "T1", "E1", "PAID", "999",
                "2026-11-29T00:01:00+07:00")
        );

        Simulation result = run(source);
        Sink s = result.sink();
        assertSame(s, recompute(source));

        if (result.admitted() != source.size()
                || result.processed() != source.size()
                || s.committed != source.size()
                || s.committed != s.audit.size()
                || s.committed != s.accepted + s.duplicate + s.rejected
                || s.accepted != s.included + s.excluded
                || s.included != s.groupCount()
                || result.ticks() != 9
                || result.sourceBackpressureTicks() != 2
                || result.processorBackpressureTicks() != 5
                || result.peakInputQueue() > INPUT_CAPACITY
                || result.peakOutputQueue() > OUTPUT_CAPACITY
                || s.accepted != 11 || s.duplicate != 1
                || s.rejected != 2 || s.included != 10
                || s.excluded != 1
                || s.groups.size() != 4
                || s.groupSum().compareTo(
                    new BigDecimal("1130")) != 0) {
            throw new IllegalStateException(
                "DEMO_INVARIANT_FAILED");
        }

        System.out.printf(
            "ticks=%d admitted=%d processed=%d sinkCommitted=%d%n",
            result.ticks(), result.admitted(),
            result.processed(), s.committed);
        System.out.printf(
            "sourceBackpressureTicks=%d processorBackpressureTicks=%d%n",
            result.sourceBackpressureTicks(),
            result.processorBackpressureTicks());
        System.out.printf(
            "peakInputQueue=%d peakOutputQueue=%d%n",
            result.peakInputQueue(), result.peakOutputQueue());
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d total=%s%n",
            s.committed, s.accepted, s.duplicate,
            s.rejected, s.included, s.excluded,
            s.groupSum().toPlainString());
        s.groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(),
                stats.count(), stats.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Biên dịch và chạy khi thực hành bằng Java 17:

```text
javac SourceProcessorSinkDemo.java
java SourceProcessorSinkDemo
```

**Kết quả dự kiến:**

```text
ticks=9 admitted=14 processed=14 sinkCommitted=14
sourceBackpressureTicks=2 processorBackpressureTicks=5
peakInputQueue=5 peakOutputQueue=3
received=14 accepted=11 duplicate=1 rejected=2 included=10 excluded=1 total=1130
2026-11-28 | T1 | count=1 sum=250 VND
2026-11-28 | T2 | count=1 sum=60 VND
2026-11-29 | T1 | count=5 sum=580 VND
2026-11-29 | T2 | count=3 sum=240 VND
RECONCILIATION=PASS
```

### 6.3. Vì sao có 9 tick và các lần bị điều tiết?

Đầu tiên queue rỗng. Vì mỗi tick diễn ra theo thứ tự **sink → processor → source**, sink ở tick 1 chưa có outcome để ghi.

| Tick | Sink ghi trong tick | Processor xử lý trong tick | Source nhận thêm | Cuối tick: queue input/output | Source đã admission |
| ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 0 | 0 | 4 | 4 / 0 | 4 |
| 2 | 0 | 3 | 4 | 5 / 3 | 8 |
| 3 | 2 | 2 | 2 | 5 / 3 | 10 |
| 4 | 2 | 2 | 2 | 5 / 3 | 12 |
| 5 | 2 | 2 | 2 | 5 / 3 | 14 |
| 6 | 2 | 2 | 0 | 3 / 3 | 14 |
| 7 | 2 | 2 | 0 | 1 / 3 | 14 |
| 8 | 2 | 1 | 0 | 0 / 2 | 14 |
| 9 | 2 | 0 | 0 | 0 / 0 | 14 |

- Tick 3 và 4: nguồn **muốn đưa thêm 4**, nhưng queue input chỉ còn **2 chỗ**, nên đợi ở nguồn. Đó là **2 lần source backpressure**, không phải loại bớt 4 event.
- Tick 3 đến 7: sink chỉ giải phóng **2 chỗ mỗi tick** ở queue output, khiến processor không thể dùng đủ ngân sách 3 record dù queue input còn dữ liệu. Đó là **5 lần processor backpressure**.
- `peakInputQueue=5` và `peakOutputQueue=3` bằng đúng capacity, không vượt giới hạn.
- Tick 9: tất cả 14 decision cuối cùng đã được sink mô phỏng ghi nhận. Do vậy số `admitted=processed=sinkCommitted=14` sau khi hệ thống **drain xong**, không phải tại từng tick.

Mô phỏng dùng **tick như đơn vị bước tính**, không đại diện trực tiếp cho một giây thực tế, nên không thể suy từ `ticks=9` rằng hệ thật mất 9 giây. Nó minh họa **tính truyền ngược của nghẽn tải** và các bất biến; throughput/latency ngoài đời cần benchmark cùng tải thật.

### 6.4. Điều ví dụ chưa bảo đảm

1. `ArrayDeque` là queue **đơn luồng** trong demo; không dùng nó làm queue chung giữa nhiều producer/consumer không đồng bộ.
2. `Sink.commit` chỉ cập nhật **Map và List trong RAM**. Tên `committed` thể hiện một bước mô phỏng, **không phải durable commit** qua mất điện.
3. `Processor.uniqueByKey` cũng chỉ trong RAM. Crash/restart sẽ mất dedup state; sản xuất cần state/checkpoint bền vững hoặc inbox/idempotency khác.
4. Nguồn là `List` hữu hạn, được giữ nguyên cho đến hết chạy; một nguồn thật phải bảo đảm giữ những event **chưa được admission**, và cả những event đã admission nhưng chưa được ACK/commit theo hợp đồng.
5. Queue giới hạn **số phần tử**, chưa giới hạn **byte**; payload thực có thể quá lớn. `Sink.audit` và `Processor.uniqueByKey` vẫn tăng theo số event/khóa, vì thế **mô phỏng chưa có memory budget toàn hệ**.
6. `recompute` dùng cùng hàm chuẩn hóa như pipeline; nó bắt được sai khác do queue/flow nhưng không loại trừ **lỗi logic dùng chung**. Golden dataset và đối chiếu độc lập vẫn cần thiết.
7. Không mô phỏng lỗi sink, partial batch commit hoặc retry thật. Khi lỗi xảy ra, không thể đơn giản tiếp tục từ `cursor` RAM sau restart mà khẳng định exactly-once.

## 7. Khi lọc, join và gom nhóm làm thay đổi đơn vị tải

Trong pipeline DATA_PROCESSING, không phải mỗi event vào luôn tạo đúng một row kết quả.

### 7.1. Bộ lọc thay đổi số bản ghi đi tiếp

Ví dụ nguồn nhận 10.000 event/s:

```text
10.000 received / second
  -> 9.800 valid
  -> 9.300 unique
  -> 6.000 PAID included
  -> 3.300 valid but excluded
```

Nếu bước sink chỉ ghi **bản ghi doanh thu PAID**, tải ghi nghiệp vụ có thể là 6.000 rows/s, nhưng vẫn còn các đầu ra **audit, duplicate metric, quarantine, checkpoint**; chúng cũng tiêu thụ I/O. Không tính phần tải này có thể đánh giá quá cao năng lực sink.

Lọc trước bước đắt tiền thường tiết kiệm tài nguyên, nhưng phải giữ hợp đồng:

- **Validation/normalization** phải xác định lý do từ chối và nguồn gốc, không âm thầm bỏ record lỗi.
- **Dedup** phải loại delivery lặp trước khi tính doanh thu, nhưng một revision hợp lệ khác không phải là duplicate của bản cũ.
- **Quy tắc lọc** phải phù hợp chỉ số: nếu chỉ PAID tạo doanh thu, CANCELLED có thể hợp lệ mà bị loại khỏi metric này, không phải lỗi dữ liệu.
- **Audit/quarantine** phải có đường ghi bền vững phù hợp; chuyển toàn bộ record lỗi sang bộ nhớ chờ vô hạn chỉ dời điểm nghẽn.

### 7.2. Join có thể khuếch đại số hàng

Với inner join theo khóa `k`:

```text
joinOutputPairs = sum_k (leftCount(k) × rightCount(k))
```

Nếu 100 thanh toán cùng `customerId=C1` ghép với **3 row** tham chiếu C1, số cặp là **300**, không phải 100. Nếu mục tiêu là một phân khúc khách tại một thời điểm, cần sửa **uniqueness/as-of join**, không chỉ tăng capacity sink để chịu dữ liệu nhân ba.

**Ngược lại**, một hash aggregate `(count,sum)` có thể làm giảm hàng nghìn sự kiện xuống vài chục partial. Nhưng việc nén tải đầu ra phụ thuộc **cardinality nhóm**, yêu cầu lưu chi tiết, correction và khả năng merge. Không thể lấy tỷ lệ “mỗi 10.000 sự kiện chỉ ghi 1 row” của tuần trước áp cho ngày có hàng triệu khóa mới.

### 7.3. Chi phí ghi kết quả còn phụ thuộc nội dung

Một row 100 byte và một row chứa JSON 100 KB có chi phí khác nhau. Hai lệnh ghi cùng “100 rows/s” có thể khác:

- Số byte serialization, nén, mã hóa và network;
- WAL/fsync, commit, index và constraint;
- Số khóa tranh chấp, số transaction đồng thời;
- Số phiên bản upsert/retraction;
- Phân bố kích thước batch và row;
- Điều kiện retention, replication và độ bền được cấu hình.

Vì vậy ngoài **events/s**, cần đo **input bytes/s, output bytes/s, write transactions/s, sink latency p95/p99 và storage IOPS**.

## 8. Chọn nơi đặt bộ đệm và ranh giới bền vững

### 8.1. Buffer RAM: nhanh nhưng phải nhỏ và có đường thoát

RAM queue hữu ích để hấp thụ dao động trong vài tích tắc, giảm round-trip giữa các stage. Nhưng RAM queue:

- Có capacity cố định theo thiết kế để tránh OOM;
- Cần được giám sát `queueDepth`, `queueBytes`, `oldestAge`;
- Có thể bị mất nếu process crash;
- Không tự bảo đảm source chưa commit có thể replay;
- Không thay thế DLQ hoặc durable inbox nếu yêu cầu lưu chứng cứ nhận dữ liệu.

Trong Java, `ArrayBlockingQueue` có thể là một phần của thiết kế đa luồng. Tuy nhiên cần kiểm soát cả **queue task của executor, future, retry, map state và batch đang giữ**; một queue hữu hạn chưa đủ nếu bộ đệm khác vẫn không giới hạn.

### 8.2. Broker/durable log: tách tốc độ nhưng không vô hạn

Một broker có thể nhận dữ liệu nhanh và cho consumer pull chậm hơn, giúp nguồn không phải đợi processor mỗi lần. Nhưng dữ liệu cần được giữ đủ lâu:

```text
source -> durable log -> processor -> sink
           backlog ↑ nếu consumer < producer
```

Nếu tốc độ nguồn trung bình **12.000 event/s**, tốc độ bền vững cuối **7.000 event/s**, sau 10 phút backlog tăng xấp xỉ **3 triệu event**. Với 600 byte/event, phần payload tương đương **1,8 GB** (đơn vị thập phân), chưa tính overhead, replica, index và metadata.

Broker có retention 30 phút **không** có nghĩa consumer chắc chắn bắt kịp sau 30 phút; điều đó phụ thuộc **backlog/age, công suất bù và thời gian lỗi**. Đo `oldestUnprocessedAge` và ngưỡng nguy cơ vượt retention, không chỉ số event trong queue.

### 8.3. Bảng chọn cách lưu chờ

| Chặng | Công việc cần giữ | Chính sách nên có |
| --- | --- | --- |
| Ingress push | Request đã xác thực, chưa được worker xử lý | Durable inbox trước ACK nếu cam kết đã nhận bền vững |
| Consumer pull | Offset/partition chưa xử lý xong | Không commit vượt hiệu ứng bền vững; nguồn giữ replay |
| Queue processor | Event chờ normalize/join | Bound records/bytes và feedback upstream |
| Pending join | Event đợi dữ liệu tham chiếu | Durable pending, deadline, watermark, audit |
| Output queue | Kết quả hoặc quyết định chờ sink | Bound in-flight, idempotent write, retry policy |
| Partial/spill | Aggregate của batch/partition | Run ID, attempt/commit status, checksum, merge đúng một lần |
| DLQ/quarantine | Record lỗi theo chính sách | SourceRef, reason, retention, replay và kiểm soát quyền |

**Chốt ACK/offset quá sớm** có thể mất dữ liệu khi downstream lỗi. **Chốt quá muộn** có thể gây phát lại, nhưng phát lại chỉ an toàn nếu dedup/state/sink biết áp **một hiệu ứng logic**.

## 9. Chống hiệu ứng khuếch đại do retry

Khi database chậm, client timeout. Nếu mọi worker ngay lập tức retry và tăng concurrency, database sẽ thấy **nhiều request hơn cho cùng một lượng công việc**, làm tình trạng nghẽn nặng hơn.

Một retry policy phù hợp cần:

1. **Phân loại lỗi:** mạng/timeout/đứt kết nối có thể retry; record sai schema vĩnh viễn cần audit/quarantine, không retry vô tận.
2. **Exponential backoff có jitter:** tránh mọi client thử lại đúng cùng một thời điểm.
3. **Retry budget:** giới hạn attempt, tổng thời gian và số request đồng thời.
4. **Idempotency:** bản retry không tạo một dòng tiền thứ hai; lưu logical event ID/output key/version.
5. **Circuit breaker** nếu phù hợp: giảm gọi tới dịch vụ đang lỗi, nhưng vẫn phải giữ/dừng công việc theo hợp đồng.
6. **Dead-letter và replay:** sau một ngưỡng cần có đường xử lý riêng, không âm thầm bỏ giao dịch chưa được đối soát.

### 9.1. Phân biệt lỗi dữ liệu và lỗi hạ tầng

| Tình huống | Cách xử lý | Có nên tăng số lần retry ngay? |
| --- | --- | --- |
| `amountVnd=-10` trong schema không cho âm | REJECTED có audit bền vững | Không; dữ liệu không tự thay đổi |
| Chưa tìm thấy reference nhưng dimension đang tải chậm | PENDING/retry có hạn hoặc join state | Không kết luận vĩnh viễn là lỗi dữ liệu |
| Sink trả timeout, không biết đã commit hay chưa | Kiểm tra idempotency key/transaction status rồi retry | Có kiểm soát, tránh ghi đôi |
| Broker không đọc được một partition | Dừng/đợi với backoff, báo lag | Không tạo vòng poll nóng |
| Payload vượt giới hạn bytes | Từ chối theo hợp đồng, ghi reason | Không giữ vô hạn trong RAM |
| Database báo quota/429 | Giảm tốc, tôn trọng retry-after nếu có | Không gửi dồn ngay |

**Nếu timeout xảy ra sau khi sink thực sự commit**, retry một lệnh `INSERT` không idempotent có thể tạo row trùng. Tương tự, retry một câu lệnh `UPDATE total = total + 100` sẽ cộng hai lần. Nên dùng thiết kế sự kiện/partial có khóa và hiệu ứng áp đúng một lần, hoặc transaction/upsert có version.

### 9.2. Không biến một lần xử lý thành nhiều lần đóng góp

Một giao dịch `T1/E1` có thể xuất hiện:

```text
delivery attempt #1 -> sink timeout
delivery attempt #2 -> sink retry
delivery attempt #3 -> producer gửi lại event
```

Nếu nghiệp vụ yêu cầu mỗi `(tenantId,eventId)` chỉ góp một lần, **ba delivery không đồng nghĩa ba giao dịch**. Cần giữ:

```text
logicalBusinessKey = (tenantId, eventId)
sourceRef / deliveryAttempt
processingDecision
outputKey / outputVersion
checkpoint / committedPosition
```

Khi một event có **revision** thì `(tenantId,orderId)` là khóa state, revision phân biệt các thay đổi hợp lệ; khi đó chỉ dedup theo eventId không đủ để thực hiện retract/correction đúng. Chính sách idempotency phải phù hợp loại nguồn và ngữ nghĩa chỉ số.

## 10. Batch, streaming và phân tán nhìn tải khác nhau

### 10.1. Batch hữu hạn

Với một batch chốt sẵn 1 triệu event, có thể xử lý theo chunk 10.000 dòng, tính partial `count/sum` và bulk write. Nếu sink chậm, job có thể **giảm số batch đồng thời**, thay vì mở vô hạn future. Mục tiêu là hoàn tất **toàn bộ snapshot** với bộ nhớ và I/O nằm trong ngân sách.

Một chiến lược batch đúng cần:

- Chốt tập nguồn/file version, không trộn output các lần chạy;
- Giới hạn `chunkSize` theo **records và bytes**;
- Đối soát count/sum trước sau partial merge;
- Chỉ công bố output sau khi các partial cần thiết đã commit;
- Dùng `runId`/`attemptId` và overwrite/upsert có version để retry không nhân đôi;
- Nếu số nhóm cuối vượt RAM, dùng external merge hoặc state backend thay vì `TreeMap` vô hạn.

**Thay đổi batch size không được đổi kết quả nghiệp vụ.** Nếu phí được yêu cầu làm tròn sau khi tổng hợp theo nhóm, không làm tròn từng chunk rồi cộng; cùng snapshot phải cho cùng tổng.

### 10.2. Streaming liên tục

Với streaming:

- Không có điểm kết thúc tự nhiên, nên queue và keyed state phải có **giới hạn/vòng đời**;
- Consumer pull có thể **giảm poll/in-flight** nhưng backlog vẫn tăng trong broker nếu nguồn nhanh;
- Ingress push phải có **admission control** và durable handoff đúng hợp đồng;
- Event time phải giữ nguyên khi chờ lâu, không chuyển sang processing time chỉ vì backlog;
- Window state được chốt theo watermark/allowed lateness, không theo tick hệ thống đơn giản;
- Sink có thể phát **upsert** và **retraction** khi sự kiện muộn/correction xuất hiện;
- Checkpoint kết hợp state và source progress để replay không làm tăng số liệu trùng.

Một event `eventTime=10:03` có thể được xử lý lúc `10:20` sau khi sink hồi phục. Nếu metric theo cửa sổ `[10:00,10:05)` thì event vẫn thuộc cửa sổ này về mặt ngữ nghĩa, bất kể nó còn được **tiếp nhận sau cleanup** hay phải đi tuyến late-event/backfill. Watermark là tiến độ event time theo giả định, không bảo đảm tuyệt đối không còn event cũ.

### 10.3. Xử lý phân tán

Một cluster có 20 worker nhưng sink chỉ chịu được 50.000 write/s không tự tăng capacity lên 1 triệu write/s. Cần phân tích công suất ở **mọi tài nguyên chung**:

| Tài nguyên | Nguy cơ khi scale worker | Hướng kiểm tra |
| --- | --- | --- |
| Database | Connection và write contention tăng | Pool/transaction/WAL/lock và bulk write |
| Broker | Consumer throughput, partition skew | Lag từng partition, retention và quota |
| Network shuffle | Dữ liệu nhân bởi join/window | Partial combine, key partitioning, bytes |
| State backend | Nhiều checkpoint và ghi state | State size, compaction, checkpoint duration |
| Shared API join lookup | Rate limit/timeout | Cache versioned, batching, lookup quota |
| Hot key | Một partition nhận phần lớn input | Partial/salting đúng khi có merge và state consistency |

Với một `GroupKey` nóng nhận 80% sự kiện, một owner của key có thể bị nghẽn dù nhiều worker rảnh. Với `sum/count` có thể partial aggregate phía trước rồi merge, miễn mỗi logical event được tính đúng một lần và các partial được commit nhất quán. **Không áp salting tùy ý cho chuỗi revision của cùng order** nếu việc thay state đòi hỏi thứ tự.

### 10.4. Lan truyền backpressure xuyên nhiều tầng

```text
Source → Parse/Validate → Join lookup → Window state → Sink
          |               |              |            |
       Q_parse         Q_pending      Q_window      Q_sink
```

Nếu `Q_sink` đầy, `Window state` không thể xả kết quả mới; nếu tiếp tục nhận vô hạn từ `Join lookup`, `Q_window` sẽ tăng. Một pipeline vận hành an toàn phải có **giới hạn tại từng boundary** và chính sách **giảm/tạm dừng** khi downstream không thể nhận.

Các queue và pending state có thể nằm ở **những máy khác nhau**; cần quan sát end-to-end, không chỉ một JVM. Một `sink p99` tăng ở cluster có thể gây `source lag` tăng ở broker vài phút sau, khiến chẩn đoán thiếu liên kết khó tìm đúng điểm nghẽn.

## 11. Checkpoint, commit và phát lại khi sink chậm

Xét trường hợp:

```text
1. Consumer lấy batch offsets [100,150).
2. Processor tạo partial revenue P100_150.
3. Sink ghi P100_150 nhưng ACK/response bị mất.
4. Consumer crash trước khi commit nextOffset=150.
5. Sau restart, batch [100,150) được đọc lại.
```

Nếu chỉ làm `UPDATE revenue = revenue + delta` một lần nữa, cùng 50 record bị tính hai lần. Chênh lệch tốc độ không phải lý do làm mất tính đúng; **retry dưới tải cao** càng yêu cầu giao thức nhất quán.

### 11.1. Các mốc cần lưu cùng nhau

| Metadata | Ý nghĩa |
| --- | --- |
| `sourceSnapshot/partition/startOffset/endOffset` | Phạm vi dữ liệu đã xử lý |
| `batchId` hoặc `partialId` | Danh tính logic của partial, ổn định qua retry |
| `attemptId` | Danh tính lần chạy cụ thể, có thể thay đổi |
| `schema/ruleVersion` | Quy tắc normalize, filter, join, group, rounding |
| `stateCheckpointId` | State bền vững đã chốt |
| `sinkOutputVersion` / `commitStatus` | Hiệu ứng nào được công bố |
| `checksum/count/sum` | Đối soát partial và chứng cứ phạm vi |

Hai cách tiếp cận phổ biến:

1. **Atomic/transactional commit** của những thành phần được engine/sink hỗ trợ: cập nhật output/state và tiến độ có giao thức nhất quán.
2. **Idempotent effect**: sink chỉ áp một `partialId/outputVersion` đúng một lần, source có thể retry từ offset cũ; khi phát lại, cùng logical operation không cộng thêm tiền.

Không thể khẳng định exactly-once effect chỉ bằng cách gọi `commitOffset()` sau `db.write()`, vì crash có thể xảy ra **giữa hai hành động**. Tính đúng phụ thuộc transactional boundary hoặc idempotency được triển khai thực sự.

### 11.2. Khi sink lỗi giữa batch

Giả sử batch có 100 dòng, database xác nhận 70 dòng rồi trả lỗi 30 dòng. Nếu application retry lại 100 dòng mà không xác định phần đã commit, có thể sinh 70 bản trùng. Chính sách cần rõ:

- **All-or-nothing transaction**, hoặc
- **Per-row idempotent upsert** với khóa/phiên bản, hoặc
- **Partial success result** có danh sách hàng đã ghi, cập nhật tiến độ và retry có chọn lọc.

Đừng coi `executeBatch()` thành công một phần là “đã commit cả batch” nếu API/sink không bảo đảm điều đó. Mỗi lỗi phải có `sourceRef`, `batchId` và trạng thái xử lý để có thể khôi phục hoặc cách ly.

## 12. Lập ngân sách tài nguyên và ngưỡng điều tiết

Một thiết kế backpressure đáng tin không chỉ đặt `new ArrayBlockingQueue<>(1000)` rồi kết thúc. Cần xác định **sức chứa theo record, bytes, công suất, độ trễ, retention và mức lỗi được chấp nhận**.

### 12.1. Tính queue theo burst và thời gian drain

Giả sử pipeline có khả năng phục vụ ổn định `μ=7.000 event/s`, nguồn thường là 5.000 event/s nhưng có thể burst 12.000 event/s trong 10 giây. Trong burst, backlog tăng tối đa theo mô hình đều:

```text
excessDuringBurst = (12.000 - 7.000) × 10
                  = 50.000 events
```

Nếu sau burst nguồn trở về 5.000 events/s và sink vẫn phục vụ 7.000/s, năng lực xả backlog là:

```text
drainRate = 7.000 - 5.000 = 2.000 events/s
drainTime ≈ 50.000 / 2.000 = 25 seconds
```

**50.000 event là ước lượng backlog toàn đường** khi không có điều tiết từ nguồn, không phải hướng dẫn cứ tạo queue RAM 50.000. Nếu muốn bound memory ở 10.000 record, 40.000 event dư phải **chờ ở nguồn hoặc durable storage**, hoặc phải có cách tăng công suất thực tế. Để chọn cấu hình, cộng headroom cho phân bố kích thước, latency, checkpoint và biến động tải, đồng thời kiểm thử với burst thực.

### 12.2. Giới hạn record khác giới hạn byte

```text
queueCapacityRecords = 10.000
avgBytesPerRecord    = 500 B
estimatedPayload     = 5 MB (decimal)
```

Chỉ là **ước lượng trung bình**. Nếu p99 record size 50 KB, 10.000 record tệ hơn nhiều so với mức tính từ trung bình; chưa kể queue node, JSON object, `String`, `BigDecimal`, metadata và chi phí GC.

Nên có:

- `maxQueuedRecords` và `maxQueuedBytes`;
- `maxEventBytes` và giới hạn độ dài trường;
- `maxConcurrentBatches` và `maxPendingSinkRequests`;
- `maxStateKeys`, `maxStateBytes` (dedup, join, window);
- `maxRetryPending` và `maxRetryAge`;
- `minFreeDiskBytes` cho durable spool/temp spill.

Nếu gặp một bản ghi đơn lẻ lớn hơn hạn mức, không nên cấp phát vô hạn rồi hy vọng GC xử lý: phải có **quy tắc từ chối/cách ly, liên kết dữ liệu lớn ngoài băng hoặc nâng hợp đồng payload**. Giới hạn theo byte phải được kiểm tra **trước hoặc trong khi parse** theo cơ chế nguồn để tránh đọc hết payload vào RAM trước khi kiểm tra.

### 12.3. Ngưỡng mềm, ngưỡng cứng và phản hồi có độ trễ

Một chính sách minh họa:

```text
Queue sử dụng < 60%:
    nhận bình thường nếu sink khỏe

Queue sử dụng 60–85%:
    giảm prefetch/batch admission, theo dõi xu hướng

Queue sử dụng 85–100%:
    tạm dừng hoặc giảm rõ rệt input, giữ dữ liệu tại nguồn

Queue đạt hard limit:
    không nhận thêm vào RAM; giữ/retry ở nguồn

Queue giảm xuống ngưỡng mở lại:
    tăng dần admission để tránh dao động bật/tắt liên tục
```

Các mốc **60/85% chỉ là ví dụ**, không phải cấu hình phù hợp mọi hệ. Đặt ngưỡng theo `queueBytes`, tuổi event chờ, latency và công suất thay vì chỉ `queue.size()`. Có thể dùng **hysteresis** (ngưỡng đóng cao hơn ngưỡng mở lại) và giới hạn tốc độ điều chỉnh để tránh luân phiên “mở hết – đầy – đóng hết”.

### 12.4. Rate limiter và điều khiển số request sink

Rate limiter kiểu **token bucket** có thể hạn chế số request vào sink mỗi giây, cho phép burst nhỏ tới `bucketCapacity`. Tuy nhiên nếu mỗi request chứa số event hoặc kích thước rất khác, token phải được định nghĩa theo chi phí tương ứng (**request, row, byte hoặc units of work**), không chỉ “một request = một token” một cách máy móc.

Một `Semaphore` có thể giới hạn số lệnh sink đồng thời, nhưng:

- Nhiều request nhỏ không chắc tốt hơn một batch vừa phải;
- Giới hạn concurrency thấp quá làm lãng phí năng lực sink;
- Giới hạn cao quá gây lock contention/timeout;
- Permit cần được trả trong `finally`;
- Khi service lỗi, giảm concurrency có thể giúp, nhưng vẫn phải bảo vệ backlog và retry.

Nên sử dụng **số liệu p95/p99 sink latency, error rate và throughput hoàn tất** để hiệu chỉnh tốc độ, thay vì tăng concurrency vô hạn khi latency đang tăng.

## 13. Quan sát tải theo từng ranh giới

Một metric `eventsPerSecond` tổng thể không đủ để tìm bottleneck. Tối thiểu cần một **bảng thông lượng – backlog – latency – lỗi** cho mỗi stage.

| Metric | Tác dụng | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `source_offered_rate` | Nguồn muốn cấp nhanh tới đâu | Tăng đột ngột hoặc vượt công suất dài hạn |
| `admission_rate` | Nguồn được pipeline nhận bao nhiêu | Thấp hơn offered do backpressure |
| `processor_completed_rate` | Quyết định dữ liệu đã tạo ra | Thấp hơn admission, input queue tăng |
| `sink_committed_rate` | Hiệu ứng đã ghi bền vững | Thấp hơn processor, output queue tăng |
| `source_backlog_records/bytes` | Còn bao nhiêu dữ liệu chưa admission | Tăng dù queue JVM đã ổn định |
| `input_queue_records/bytes` | Event chờ processor | Gần capacity hoặc tuổi chờ tăng |
| `output_queue_records/bytes` | Outcome chờ sink | Bị chặn bởi database/storage |
| `oldest_unprocessed_age` | Sự kiện cũ nhất chưa hoàn tất chờ bao lâu | Nguy cơ vượt retention/SLO |
| `sink_latency_p50/p95/p99` | Độ trễ ghi, cả đuôi phân bố | Tăng khi DB bị lock hoặc giới hạn I/O |
| `sink_errors/timeouts/retries` | Phần tải bị khuếch đại do lỗi | Retry storm, hiệu ứng trùng |
| `retry_queue_depth` | Việc phải gửi lại | Tăng không giới hạn dù input mới giảm |
| `checkpoint_age/duration/failures` | Tính bền vững và thời gian khôi phục | Chậm commit, replay nhiều |
| `dedup_state_bytes` / `active_group_keys` | State có tăng theo khóa không | OOM dù queue hữu hạn |
| `source_lag` / `watermark_lag` | Tiến độ giữa nguồn và kết quả event time | Cửa sổ chưa chốt, late correction tăng |
| `rejected_by_reason` / `quarantine_failures` | Tính đầy đủ của nhánh dữ liệu lỗi | Lỗi bị nuốt hoặc không thể commit |
| `reconciliation_diff_count/sum` | Output có khớp nguồn ở cùng cutoff? | Mất, lặp, join fanout hoặc round sai |

### 13.1. Cần phân biệt “đang chạy” và “đã hoàn tất”

```text
admitted > processed > sinkCommitted
```

không phải lúc nào cũng là lỗi — đây có thể là pipeline đang có **công việc in-flight**. Nhưng nếu các khoảng cách trên tăng mãi, cần xem capacity, queue, backlog và khả năng phục hồi.

Trong ví dụ Java, ở các tick giữa, `admitted` lớn hơn `sinkCommitted`; sau khi drain xong thì bằng nhau. **So counters khi cùng tick/chặng mà không tính queue đang chờ** có thể tạo cảnh báo mất dữ liệu giả.

### 13.2. Metric và đơn vị phải nhất quán

- `events/s` đo số sự kiện logic, không tự bằng `deliveries/s` vì retry.
- `rows/s` của sink cần nêu rõ số row công bố, row audit hay partial.
- `bytes/s` phản ánh kích thước thật, hữu ích khi payload biến động.
- `queueDepth` tính theo record, `queueBytes` tính theo byte; cần theo dõi cả hai.
- `sourceLag` tính theo offset hoặc số record, còn `eventTimeLag` đo độ chậm so với thời điểm nghiệp vụ.
- `commitLatency` khác `processLatency`: một event parse xong nhanh vẫn có thể chờ sink nhiều phút.

Với báo cáo tài chính, cần hiển thị riêng **độ mới của số liệu** và **mức độ đầy đủ của dữ liệu nguồn**; một dashboard phản hồi nhanh nhưng còn backlog lớn không nên được coi là đã cập nhật đủ.

## 14. Đối soát xuyên toàn pipeline

Giả sử mỗi event sau khi nhận an toàn có đúng một quyết định cuối (`ACCEPTED`, `DUPLICATE` hoặc `REJECTED`), và mọi quyết định đều được sink/audit bền vững:

```text
sinkCommittedDecisions
    = acceptedUnique + duplicateDeliveries + rejected

acceptedUnique = includedByRule + excludedByRule
sum(group.count) = includedByRule
sum(group.sum)   = sum(amountVnd của included logical events)
```

Đây là các bất biến **tại cùng phạm vi nguồn và checkpoint sau khi hoàn tất**. Trong lúc queue còn chờ, cần tính thêm:

```text
admitted = processed + inputQueueSize
processed = sinkCommitted + outputQueueSize

sourceSnapshotSize = admitted + sourceNotYetAdmitted
```

Hai phương trình queue trong ví dụ giả định **mỗi input tạo đúng một outcome**, không có retry/requeue và không có task đang xử lý ngoài hai queue vào **thời điểm cuối tick**. Một engine thật có task in-flight, pending join, output fanout và commit theo batch nên cần mở rộng phương trình cho đủ các trạng thái đó.

### 14.1. Không so các phạm vi nguồn khác nhau

Đối soát đúng thường cần:

```text
sourceSnapshot / topic-partition-offset vector
schemaVersion / filterRuleVersion / joinReferenceVersion
businessTimezone / eventTimeWindowConfig
checkpointId / sinkOutputVersion
```

Không so tổng full rebuild đọc tới offset 10.000 với incremental mới commit tới offset 9.000 rồi kết luận có 1.000 event mất. Nếu nguồn có nhiều partition, một offset toàn cục không mô tả chính xác phạm vi. Nếu có event time window, dữ liệu đến muộn và retraction phải được đối soát tại **cùng phiên bản cửa sổ**.

### 14.2. Count khớp chưa chứng minh sum đúng

Job có thể bỏ event 100 VND và nhân đôi event 100 VND khác: `count` và `sum` đều khớp nhưng **logical identity sai**. Cần kiểm tra:

- Danh sách/manifest `eventId` hoặc checksum có phạm vi nguồn;
- Các `GroupKey` có thiếu/thừa hay bị chuyển sai timezone/segment;
- `count/sum` từng nhóm, không chỉ tổng toàn hệ;
- Bản ghi rejected/duplicate/pending theo `reasonCode`;
- `runId`/`partialId` và trạng thái commit để tránh merge nhiều attempt.

Với sliding windows, một logical event có thể góp vào nhiều nhóm cửa sổ: `sum(group.count)` bằng **số window membership hợp lệ**, không tự bằng số event. Với join một–nhiều, còn cần kiểm tra bội số output có đúng hợp đồng hay không.

## 15. Bộ kiểm thử về tốc độ, độ bền và tính đúng

| Kịch bản | Kỳ vọng bắt buộc |
| --- | --- |
| Nguồn thấp hơn processor/sink | Hệ thống rảnh theo đúng tải, không busy-spin/poll vô hạn |
| Nguồn nhanh hơn processor | Input queue đạt giới hạn rồi có backpressure rõ ràng |
| Sink chậm hơn processor | Output queue đầy và nghẽn lan ngược, không tạo queue vô hạn |
| Sink dừng 60 giây | Dữ liệu được giữ/retry theo hợp đồng, không ACK sai |
| Nguồn burst 10× trong 5 giây | Không vượt RAM budget, lag có thể phục hồi nếu công suất dài hạn đủ |
| Record kích thước rất lớn | Giới hạn bytes và xử lý trường hợp vượt ngưỡng |
| Retry sau khi sink đã ghi nhưng timeout | Hiệu ứng không bị áp hai lần |
| Crash sau ghi sink trước commit offset | Replay được xử lý idempotent |
| Partial batch thành công một phần | Retry đúng phần chưa commit hoặc dùng transaction |
| Event gửi lại cùng key | Không cộng trùng một logical event |
| Bản sai schema | Quarantine/audit bền trước khi chốt tiến độ |
| Reference join tạm lỗi | Pending/retry, không biến lỗi hạ tầng thành dữ liệu sai |
| Hot key chiếm 90% | Phát hiện skew, không chỉ tăng worker mù quáng |
| Lateness tăng sau backlog | Vẫn giữ event time và có đường cập nhật/bù |
| Tăng số processor khi sink chậm | Không giả định throughput tự tăng; đo sink và queue |
| Thay batch size/concurrency | Cùng snapshot cho cùng count/sum theo nhóm |
| Drain và shutdown | Không mất event đang in-flight; checkpoint/ACK đúng |
| Broker backlog gần retention | Cảnh báo và phương án catch-up/backfill trước khi mất khả năng replay |

### 15.1. Quy trình kiểm thử tải có thể lặp lại

1. Chốt **snapshot dữ liệu**, phân bố amount/status, payload bytes, cardinality, join fanout và tỷ lệ duplicate.
2. Đo **baseline** khi `λ<μ`: thông lượng, p95/p99 latency, CPU, heap, sink I/O.
3. Tăng tải **theo từng bậc** và giữ đủ lâu để phát hiện backlog tăng liên tục.
4. Tạo burst rồi giảm về mức thấp hơn năng lực để đo **drain time**.
5. Giảm công suất sink giả lập, kiểm tra queue đầu ra đầy và **backpressure đến nguồn**.
6. Tiêm timeout/retry/crash vào các mốc **trước/sau sink commit**, đối soát không mất hoặc nhân đôi.
7. Chạy với **high cardinality, hot key, payload p99 lớn, late events** thay vì chỉ workload đồng đều.
8. So mọi kết quả sau drain/catch-up với **full recompute từ cùng snapshot/offset/ruleVersion**, đối chiếu theo khóa và định danh.

Đừng đo throughput trong 30 giây rồi tuyên bố hệ có thể chịu tải đó **cả ngày** nếu queue vẫn đang tăng. Một kết quả benchmark chỉ được xem là năng lực bền vững khi **input và output ổn định theo phạm vi**, backlog không tăng vô hạn, và các điều kiện về độ trễ/lỗi/độ bền đều đạt.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng đúng |
| --- | --- | --- |
| Đo `processor_rate` thay cho hoàn tất end-to-end | Sink có thể chậm hơn nhiều | Đo `sink_committed_rate` và lag nguồn |
| Trừ `rows/s` của sink khỏi `events/s` nguồn | Hai số có thể khác đơn vị | Quy đổi theo selectivity, fanout và chi phí ghi |
| Chỉ tăng `-Xmx` và queue capacity | Trì hoãn đầy bộ nhớ, không tăng throughput | Backpressure, durable backlog, tối ưu bottleneck |
| Dùng executor fixed pool và nghĩ queue task đã bounded | Nhiều executor có queue unbounded | Giới hạn queued tasks, in-flight records/bytes |
| Bỏ qua `offer=false` | Drop âm thầm khi queue đầy | Phản hồi nguồn, retry/durable handoff |
| Trả ACK trước khi ghi nhận bền vững | Crash làm mất event được báo thành công | Chốt theo hợp đồng durable ingress |
| Commit offset ngay sau poll | Crash trước sink gây mất kết quả | Phối hợp state–sink–source progress |
| Retry `UPDATE total=total+amount` vô hạn | Double count khi timeout sau commit | Idempotent upsert/transaction theo event/partial ID |
| Thấy sink chậm liền tăng worker | Áp lực connection/lock nặng thêm | Đo sink, batch/IOPS/DB quota |
| Buffer hết backlog trong RAM | OOM với quá tải kéo dài | Lưu bền vững có giới hạn, điều tiết nguồn |
| Batching quá lớn | p99 latency, batch rollback và RAM tăng | Benchmark size/bytes/maxWait |
| Chỉ theo dõi queue depth | Không thấy payload lớn/age/retention | Queue bytes và oldest age |
| Dùng processing time khi event đến muộn | Sai cửa sổ nghiệp vụ | Event time, watermark, allowed lateness |
| Tưởng source lag ở broker là đã mất dữ liệu | Backlog vẫn có thể được giữ bền | Đo retention và khả năng bắt kịp |
| Loại mọi event để giữ tốc độ | Mất dữ liệu không theo hợp đồng | Load shedding chỉ khi được phép và audit |
| Tổng tiền cuối khớp nên coi đủ | Có thể thiếu/thừa nhóm hoặc ID bù trừ | So key, count, sum, sourceRef và version |

## 17. Bài tập vận dụng

**Bài 1 — Tính backlog.** Nguồn gửi 12.000 event/s, processor xử lý 10.000/s, sink ghi bền vững tương đương 7.000/s. Sau 60 giây và 5 phút, backlog có thể tăng bao nhiêu event nếu không điều tiết? Nếu trung bình 600 byte/event, phần payload của backlog 60 giây khoảng bao nhiêu MB theo đơn vị thập phân?

**Bài 2 — Chẩn đoán bottleneck.** `q_in` tăng trong khi `q_out` thấp và CPU processor gần tối đa. Giai đoạn nào cần kiểm tra trước? Điều gì thay đổi nếu `q_out` luôn đầy, processor chờ sink còn CPU chỉ 20%?

**Bài 3 — Tính thời gian drain.** Nguồn burst 12.000/s trong 10 giây, sink chỉ làm được 7.000/s, rồi nguồn trở lại 5.000/s. Backlog dư và thời gian xả backlog khoảng bao nhiêu nếu các giả định còn giữ nguyên?

**Bài 4 — Admission đúng.** Một nguồn gửi event E1 vào `ArrayBlockingQueue` đầy. `offer(E1)` trả `false`. Vì sao không thể trả HTTP `200` với nghĩa “nhận an toàn” nếu chưa có durable inbox? Hãy nêu hai phản hồi hoặc đường xử lý an toàn theo hợp đồng.

**Bài 5 — Batch/sink rate.** 10.000 event/s chỉ có 60% PAID, nhưng tất cả event phải có audit. Sink ghi 6.000 row doanh thu/s và 10.000 row audit/s sẽ cần bao nhiêu thao tác row/s nếu các đầu ra được ghi riêng? Có thể giảm bằng aggregate/batching không, và giới hạn về tính đúng là gì?

**Bài 6 — Join fanout.** 100 fact cùng customer C1 khớp 3 dimension row. Tính số cặp inner join. Nếu hợp đồng chỉ cho một dimension row theo thời điểm giao dịch, nên sửa ở bước nào thay vì chỉ scale sink?

**Bài 7 — Java demo.** Vì sao chương trình có `sourceBackpressureTicks=2`, `processorBackpressureTicks=5` và `ticks=9`? `peakInputQueue`, `peakOutputQueue` lần lượt bằng bao nhiêu? Điều gì khiến queue không bao giờ vượt capacity?

**Bài 8 — Đối soát dữ liệu.** Với 14 delivery của ví dụ, hãy tính `acceptedUnique`, `duplicate`, `rejected`, `included`, `excluded`, số nhóm và tổng VND. Vì sao delivery trùng E2 không làm doanh thu tăng nhưng E1 cùng ID và tiền khác lại bị xem là conflict?

**Bài 9 — Retry sau sink commit.** Một worker ghi partial `P=[offset 100,150)` thành công nhưng timeout khiến nó retry. Làm sao dùng `partialId`, `attemptId` và `commitStatus` để không cộng partial hai lần?

**Bài 10 — Bản ghi lớn.** Queue giới hạn 10.000 event, kích thước trung bình 500 B nhưng một số payload có thể 20 MB. Tại sao chỉ giới hạn số phần tử chưa đủ? Nên đặt ngưỡng ở đâu để tránh parser đọc hết payload vào RAM trước khi từ chối?

**Bài 11 — Streaming và lateness.** Event time 10:03, do sink chậm chỉ xử lý lúc 10:20. Nếu report cửa sổ `[10:00,10:05)` theo event time, event thuộc cửa sổ nào? Cần watermark/allowed lateness và cơ chế bù như thế nào nếu cửa sổ đã cleanup?

**Bài 12 — Load test đúng.** Một hệ nhận 20.000 event/s trong 30 giây nhưng chỉ commit 12.000/s. Có thể tuyên bố “chịu được 20.000/s” không? Hãy mô tả cách kiểm thử tải bền vững và kiểm tra backlog/retention trước khi kết luận.

**Gợi ý tự đối chiếu:** Bài 1 sau 60 giây khoảng **300.000**, sau 5 phút **1.500.000 event**, payload 60 giây khoảng **180 MB**; Bài 2 processor là bottleneck trong trường hợp đầu, sink trong trường hợp thứ hai; Bài 3 backlog burst **50.000**, drain khoảng **25 giây**; Bài 4 không ACK sai, giữ tại nguồn hoặc ghi durable inbox/từ chối có retry; Bài 5 nếu ghi riêng tương đương **16.000 row/s** chưa tính checkpoint/metadata, aggregate có thể giảm row doanh thu nhưng audit vẫn phải bảo đảm; Bài 6 **300 cặp**, cần sửa uniqueness/as-of join; Bài 7 hai tick đầu nguồn không đầy nhưng tick 3/4 thiếu chỗ, queue tối đa **5 và 3**, sink cuối chậm nên processor còn bị chặn; Bài 8 `14=11+1+2`, `11=10+1`, **4 nhóm, tổng 1.130 VND**; Bài 9 phải áp mỗi logical partial một lần và chỉ lấy attempt đã commit; Bài 10 dùng limit theo bytes ngay ở ingress/parser; Bài 11 vẫn là window 10:00–10:05 và có thể phải backfill/correction; Bài 12 backlog tăng **8.000 event/s**, một thử nghiệm bền vững phải chứng minh queue/lag không tăng không giới hạn.

### Ghi nhớ

- **Nguồn, processor và sink có ba năng lực khác nhau**. Thông lượng hoàn tất bị ràng buộc bởi điểm nghẽn, sau khi đã thống nhất đơn vị đo; processor xử lý nhanh không có nghĩa kết quả đã được sink ghi bền vững.
- Khi `λ>μ` kéo dài, **backlog phải được giữ ở đâu đó**. Queue RAM và bộ nhớ JVM hữu hạn nên cần backpressure, durable buffering có ngân sách, tối ưu bottleneck hoặc chính sách từ chối rõ ràng.
- **Backpressure là điều tiết, không phải làm mất dữ liệu.** Admission, ACK, retry, checkpoint và source progress phải thống nhất với cam kết lưu trữ và hiệu ứng nghiệp vụ.
- **Batching, partial aggregation, partitioning và tăng worker** có thể cải thiện throughput, nhưng phải xét selectivity, join fanout, hot keys, bytes, sink capacity và chi phí commit; mọi tối ưu đều phải giữ cùng count/sum theo khóa.
- Trong **batch, streaming và xử lý phân tán**, cần đo offered/admitted/processed/committed rate, queue bytes, tuổi backlog, event-time lag, p99 sink latency và đối soát theo **cùng snapshot/offset/version** để vừa chịu tải vừa bảo toàn tính đúng của pipeline.
