# Cân nhắc yêu cầu thứ tự, thời gian, khôi phục và tài nguyên

## Mục tiêu bài học

Khi chọn mô hình thực thi cho một hệ thống dataflow, throughput không phải tiêu chí duy nhất. Một pipeline có thể xử lý rất nhanh nhưng vẫn sai nếu hoàn tất event không theo thứ tự nghiệp vụ, đóng window quá sớm, replay tạo side effect trùng hoặc giữ quá nhiều dữ liệu đang chờ. Ngược lại, ép toàn bộ pipeline chạy tuần tự có thể giữ thứ tự đơn giản nhưng lãng phí tài nguyên và không đáp ứng throughput.

Bài học này đưa ra cách lựa chọn mô hình thực thi từ bốn nhóm yêu cầu:

1. **Thứ tự:** cần giữ thứ tự toàn cục, theo key, theo partition hay không cần thứ tự?
2. **Thời gian:** xử lý theo processing time, event time, deadline, window hay lịch định kỳ?
3. **Khôi phục:** khi lỗi xảy ra, có thể mất bao nhiêu dữ liệu, replay ra sao và side effect có được áp dụng đúng một lần theo contract không?
4. **Tài nguyên:** giới hạn CPU, memory, queue, state, network, disk và concurrency là bao nhiêu?

Sau bài học, người học có thể:

- Chuyển yêu cầu nghiệp vụ thành ordering, time, recovery và resource contract có thể kiểm chứng.
- Phân biệt yêu cầu bắt buộc với tiêu chí tối ưu.
- Chọn giữa batch, micro-batch, CompletableFuture DAG, Reactive Streams, actor/mailbox và distributed stream processing.
- Nhận diện chi phí của serialization, reorder buffer, watermark, checkpoint và replay.
- Thiết kế bounded concurrency, backpressure và state retention theo ngân sách.
- Lựa chọn chiến lược idempotency, checkpoint, transaction và replay phù hợp.
- Đánh giá trade-off bằng decision matrix và workload thực tế.
- Kiểm thử các điều kiện thứ tự, thời gian, phục hồi và giới hạn tài nguyên trước khi triển khai.

## 1. Bắt đầu từ hợp đồng vận hành

Mô hình dataflow mô tả dependency giữa các bước xử lý. Mô hình thực thi quyết định dependency được lập lịch, chạy song song, giữ state và phục hồi như thế nào. Cùng một graph logic có thể chạy theo batch, futures, reactive stream hoặc distributed stream processor; mỗi lựa chọn tạo ra trade-off khác nhau.

~~~mermaid
flowchart TD
    R["Yêu cầu nghiệp vụ"] --> O["Ordering contract"]
    R --> T["Time contract"]
    R --> F["Recovery contract"]
    R --> C["Resource budget"]
    O --> G["Hard constraints"]
    T --> G
    F --> G
    C --> G
    G --> M["Chọn mô hình thực thi"]
    M --> V["Kiểm thử và benchmark"]
    V --> D["Triển khai / điều chỉnh"]
~~~

### 1.1. Hard constraints và optimization goals

Hard constraint là điều kiện mà hệ thống phải giữ. Ví dụ:

- Mọi thay đổi của cùng một account phải được áp dụng theo sequence number.
- Không được phát notification trước khi payment commit.
- Event hợp lệ trong cửa sổ 30 phút phải có cơ hội được ghép dù đến muộn.
- Sau restart, không được mất event đã ACK.
- Memory của worker không vượt quá 2 GiB.

Optimization goal là điều muốn cải thiện nhưng có thể đánh đổi trong giới hạn contract:

- Tăng throughput.
- Giảm p99 latency.
- Giảm chi phí compute hoặc network.
- Tăng parallelism.
- Giảm checkpoint duration.

Không dùng điểm benchmark để bù cho việc vi phạm hard constraint. Một mô hình không giữ được thứ tự bắt buộc hoặc không đáp ứng recovery contract phải bị loại trước khi chấm throughput.

### 1.2. Bảng câu hỏi đầu vào

| Nhóm | Câu hỏi phải trả lời |
|---|---|
| Thứ tự | Global, per-key, per-partition, causal hay unordered? |
| Thời gian | Event time hay processing time? Deadline? Window? Allowed lateness? |
| Khôi phục | RPO/RTO? Replay source? Checkpoint? Idempotent sink? |
| Tài nguyên | CPU, heap, disk, network, concurrency và queue budget? |
| Tải | Average/peak input rate? Burst duration? Key skew? Record size? |
| Kết quả | Append-only, update/retract hay materialized state? |

Nếu chưa trả lời được các câu hỏi này, lựa chọn kiến trúc vẫn đang dựa trên giả định.

## 2. Yêu cầu thứ tự: điều gì phải đến trước?

Không phải mọi pipeline đều cần giữ thứ tự toàn cục. Cần định nghĩa chính xác phạm vi ordering để tránh tuần tự hóa quá mức hoặc làm sai state.

### 2.1. Các loại ordering

| Loại | Contract | Ví dụ |
|---|---|---|
| Global order | Mọi record theo cùng một sequence | Ledger đơn luồng, migration có thứ tự |
| Per-key order | Record cùng key giữ thứ tự; key khác chạy song song | Cập nhật account, order, device |
| Per-partition order | Chỉ giữ thứ tự trong một source partition | Consumer log partitioned |
| Causal order | Giữ quan hệ nhân quả giữa event phụ thuộc | Created trước Paid, Paid trước Shipped |
| Unordered | Kết quả có thể hoàn tất theo thứ tự bất kỳ | Resize ảnh độc lập, enrichment độc lập |
| Deterministic output order | Xử lý song song nhưng phát kết quả theo sequence đã định | Export file cần thứ tự ổn định |

### 2.2. Global order có chi phí

Để giữ global order, hệ thống thường cần một sequencer hoặc một execution lane. Nó tạo điểm tuần tự hóa, làm giảm parallelism và có thể gây head-of-line blocking: một event chậm giữ các event sau phải chờ.

Chỉ chọn global order khi consumer hoặc business rule thực sự cần. Nếu mỗi customer độc lập, per-customer order thường cho phép scale tốt hơn.

### 2.3. Per-key ordering

Partition theo key giúp mọi event của cùng entity tới cùng logical owner:

~~~mermaid
flowchart LR
    S["Input events"] --> P["Partition by accountId"]
    P --> A["Account A: sequential"]
    P --> B["Account B: sequential"]
    P --> C["Account C: sequential"]
    A --> O["Output"]
    B --> O
    C --> O
~~~

Các key khác nhau có thể chạy đồng thời. Trong cùng key, xử lý tuần tự hoặc dùng sequence gate. Cần xác định key normalization, null key, hash stability và hành vi khi rescale.

### 2.4. Ordering và concurrency không loại trừ nhau

Một stage có thể chạy song song nhiều key nhưng tuần tự trong từng key. Đây thường là điểm cân bằng tốt cho stateful dataflow:

- Parallelism giữa các key.
- Serialization trong cùng key.
- State có owner rõ ràng.
- Không cần reorder toàn bộ stream.

Nếu cùng một key được xử lý bởi nhiều worker không có coordination, state update có thể race hoặc hoàn tất sai thứ tự.

### 2.5. Reorder buffer

Khi công việc hoàn tất không theo thứ tự nhưng output cần ordered, gắn sequence number trước khi xử lý. Reorder buffer giữ kết quả đã hoàn tất cho tới khi sequence tiếp theo xuất hiện.

Buffer này cần:

- Maximum record count và byte size.
- Timeout hoặc gap policy khi sequence bị thiếu.
- Backpressure khi buffer đầy.
- Metric cho oldest pending sequence và reorder wait.
- Recovery state nếu kết quả đã hoàn tất nhưng chưa phát.

Không đặt reorder buffer không giới hạn: một task bị treo có thể khiến mọi kết quả sau nó tích lũy.

## 3. Java 17: tuần tự theo key, song song giữa các key

Ví dụ sau nối các tác vụ của cùng key vào một chuỗi CompletableFuture. Mỗi key có một tail riêng; các key khác nhau dùng chung executor để chạy song song.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public final class PerKeySerialExecutor<K> {
    private final Executor executor;
    private final Map<K, CompletableFuture<Void>> tails = new HashMap<>();

    public PerKeySerialExecutor(Executor executor) {
        this.executor = Objects.requireNonNull(executor);
    }

    public synchronized CompletionStage<Void> submit(
            K key,
            Runnable task) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(task);

        CompletableFuture<Void> previousTail = tails.getOrDefault(
            key,
            CompletableFuture.completedFuture(null)
        );

        CompletableFuture<Void> execution = previousTail
            .thenRunAsync(task, executor);
        tails.put(key, execution);
        execution.whenComplete((ignored, failure) -> {
            if (failure == null) {
                synchronized (PerKeySerialExecutor.this) {
                    if (tails.get(key) == execution) {
                        tails.remove(key);
                    }
                }
            }
        });
        return execution;
    }

    public synchronized void resumeAfterRecovery(K key) {
        Objects.requireNonNull(key);
        CompletableFuture<Void> failedTail = tails.get(key);
        if (failedTail == null) {
            return;
        }
        if (!failedTail.isCompletedExceptionally()) {
            throw new IllegalStateException(
                "Key can only resume after its failed tail has completed"
            );
        }
        tails.remove(key);
    }
}
~~~

Đoạn code thể hiện thứ tự theo thứ tự lời gọi submit được chấp nhận cho mỗi key. Nếu nhiều thread gọi submit đồng thời, thứ tự khóa monitor không nhất thiết là source sequence. Khi source có sequence number, hãy kiểm tra sequence trước khi submit hoặc partition source theo key.

Ví dụ chọn fail-closed: nếu task của một key thất bại, tail giữ trạng thái exceptional và các task tiếp theo cùng key không được thực thi. Caller phải quan sát CompletionStage để không ACK event lỗi. Sau khi pause source, xử lý/replay event chưa commit và xác nhận mọi future cũ đã hoàn tất, chỉ gọi resumeAfterRecovery để mở lại key. Không gọi phương thức này chỉ để bỏ qua lỗi; state phải được phục hồi trước.

Ví dụ này dùng map trong memory và không giới hạn số key đang hoạt động. Production cần bounded admission, cleanup key, timeout, executor queue hữu hạn và durable recovery. Không xem đoạn code là keyed state backend hoàn chỉnh.

## 4. Yêu cầu thời gian: event xảy ra lúc nào?

Dataflow có thể xử lý theo nhiều khái niệm thời gian. Chọn sai time semantics thường gây lỗi khó phát hiện: event hợp lệ bị loại, window đóng quá sớm hoặc deadline bị trễ.

### 4.1. Processing time

Processing time là thời điểm worker thực thi event. Phù hợp khi:

- Quyết định dựa trên thời điểm hệ thống nhận/xử lý.
- Timeout cho request hoặc retry.
- Cache TTL và operational housekeeping.
- Latency cần phản ánh thời gian thực của worker.

Processing time dễ triển khai nhưng kết quả có thể thay đổi theo tải, network delay và lịch scheduler.

### 4.2. Event time

Event time là timestamp gắn với sự kiện tại nguồn. Phù hợp cho:

- Báo cáo theo thời điểm nghiệp vụ xảy ra.
- Window aggregation.
- Join hai luồng theo khoảng thời gian.
- Phân tích event đến muộn hoặc out-of-order.

Event-time processing cần watermark hoặc một completeness policy để quyết định khi nào có thể đóng window và dọn state.

### 4.3. Deadline và timer

Deadline là thời điểm một operation phải hoàn thành hoặc bị xem là quá hạn. Cần phân biệt:

- Timeout của caller: caller ngừng chờ.
- Cancellation của task: computation thực sự được yêu cầu dừng.
- Timeout của dependency: HTTP/database operation bị giới hạn.
- Business deadline: event phải được xử lý trước một mốc nghiệp vụ.

Hủy CompletableFuture không bảo đảm mọi tác vụ bên dưới tự dừng. Cần truyền cancellation tới client hoặc task, đóng resource và xác định kết quả nếu remote operation đã commit.

### 4.4. Watermark và late data

Watermark biểu thị tiến độ event time theo policy của runtime/source. Nó không phải bằng chứng toán học rằng không bao giờ còn event cũ hơn. Allowed lateness và late-data policy xác định event tới sau watermark được cập nhật kết quả, route riêng hay reject.

Với nhiều input, watermark chung thường bị chi phối bởi input chậm nhất. Idle partition, clock skew hoặc source lag có thể làm watermark đứng yên và giữ state lâu hơn dự kiến.

### 4.5. So sánh time model

| Yêu cầu | Cơ chế phù hợp | Rủi ro cần quản lý |
|---|---|---|
| Timeout API | Processing-time timeout | Remote call có thể vẫn chạy sau khi caller timeout |
| Báo cáo theo ngày nghiệp vụ | Event-time window | Late event và watermark |
| Ghép order với payment trong 30 phút | Event-time interval join | Join state và cleanup |
| Retry sau lỗi tạm thời | Backoff timer | Retry storm và deadline tổng |
| Cache hết hạn sau 10 phút | TTL/clock policy | Clock jump và invalidation |
| Cron reconciliation | Scheduled batch | Job overlap và missed run |

## 5. Yêu cầu khôi phục: lỗi xảy ra thì điều gì được giữ?

Khôi phục không chỉ là restart process. Cần xác định dữ liệu đã nhận, state đã cập nhật, output đã commit và offset đã ACK có nhất quán không.

### 5.1. RPO và RTO

- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất sau sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

RPO gần 0 thường cần durable input và checkpoint/transaction phù hợp. RTO thấp cần state restore nhanh, checkpoint hợp lý, parallel recovery và automation. Hai mục tiêu này có thể làm tăng chi phí storage, network và compute.

### 5.2. Replay từ durable log

Một nguồn log bền vững cho phép đọc lại event sau offset đã commit. Replay hữu ích khi:

- Process crash trước khi commit state.
- Consumer cần rebuild materialized view.
- Deploy phiên bản logic mới và cần backfill.
- Reconcile kết quả với nguồn dữ liệu chuẩn.

Replay yêu cầu handler idempotent hoặc sink có transaction/deduplication. Nếu replay một event đã gửi email hoặc charge payment, side effect có thể lặp.

### 5.3. Checkpoint

Checkpoint lưu một consistent snapshot của source position và operator state. Khi restore, runtime tiếp tục từ snapshot đó và replay phần input sau checkpoint.

Checkpoint chỉ đúng khi state và source position được chụp nhất quán. External side effect cần transaction hoặc idempotency protocol riêng.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant O as Operator state
    participant K as Checkpoint
    participant D as Durable sink
    S->>O: Event e1
    O->>D: Commit output e1
    S->>K: Source position
    O->>K: State snapshot
    Note over S,K: Snapshot phải đại diện cùng một consistent cut
    S->>O: Event e2
    Note over O,D: Crash và restore có thể replay e2
~~~

### 5.4. Delivery và effect semantics

| Semantics | Ý nghĩa | Điều cần có |
|---|---|---|
| At-most-once | Có thể mất event, không retry gây duplicate | ACK sớm hoặc bỏ qua lỗi; chấp nhận loss |
| At-least-once | Event được giao lại cho tới khi xác nhận | Idempotent handler/sink hoặc dedup |
| Exactly-once processing | Runtime kiểm soát state/input replay trong phạm vi checkpoint | Checkpoint và source integration |
| Exactly-once effect | External effect được quan sát một lần theo contract | Transactional sink, idempotency key hoặc outbox/inbox |

Exactly-once processing không tự động biến API bên ngoài thành exactly-once effect. Nếu gọi payment API rồi crash trước khi ghi checkpoint, lần replay có thể gọi lại API. Idempotency key hoặc transaction ở hệ thống đích mới giải quyết được ranh giới đó.

### 5.5. State migration và schema version

Khi deploy phiên bản mới, state cũ có thể cần chuyển đổi:

- Version schema của serialized state.
- Default value cho field mới.
- Mapping key/partition khi thay đổi parallelism.
- Compatibility khi rollback.
- Retention của tombstone và deduplication marker.

Không xóa state hoặc đổi key format mà không có kế hoạch savepoint/migration và test restore.

## 6. Ngân sách tài nguyên: hệ thống chịu được bao nhiêu?

Chọn mô hình cần budget cho toàn bộ pipeline, không chỉ CPU.

| Tài nguyên | Câu hỏi | Cơ chế kiểm soát |
|---|---|---|
| CPU | Transform có CPU-bound hay blocking? | Worker pool, parallelism, CPU quota |
| Heap | Record, object và in-flight future chiếm bao nhiêu? | Max record size, bounded queue, batch limit |
| Queue | Burst kéo dài bao lâu trước khi đầy? | Backpressure, admission control |
| State | Key/window/join state tăng ra sao? | TTL theo semantics, state budget, eviction policy |
| Disk | Checkpoint, spill và compaction cần bao nhiêu? | Quota, retention, capacity alert |
| Network | Shuffle, fan-out và remote call có bao nhiêu? | Partitioning, batching, concurrency limit |
| Threads | Blocking task chiếm worker bao lâu? | Dedicated bounded pool, timeout |
| Connection | Downstream chịu được bao nhiêu request? | Connection pool, semaphore, rate limit |

### 6.1. Little's Law và in-flight work

Với hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó L là số công việc trung bình đang ở trong hệ thống, λ là throughput (record/giây) và W là thời gian trung bình từ lúc vào tới lúc hoàn thành (giây).

Ví dụ 2.000 request/giây và thời gian hoàn thành trung bình 0,2 giây:

\[
L = 2.000 \times 0,2 = 400
\]

Pipeline cần giữ trung bình khoảng 400 request đang in-flight. Nếu latency tăng gấp đôi mà input rate không đổi, số in-flight cũng tăng gấp đôi nếu không có admission control.

### 6.2. Ước lượng memory của queue

Ước lượng payload queue:

\[
M_{queue} \approx Q \times S_{retained}
\]

Q là capacity theo record và S là bytes thực tế được giữ mỗi record, gồm object graph, wrapper, callback và metadata nếu nằm trong heap.

Ví dụ queue 10.000 task, mỗi task giữ trung bình 32 KiB:

\[
M_{queue} \approx 10.000 \times 32\,KiB \approx 312,5\,MiB
\]

Chưa tính thread stack, executor bookkeeping, state operator, GC overhead và response buffer. Queue capacity phải nằm trong tổng heap budget.

### 6.3. Burst và thời gian queue đầy

Nếu arrival rate λ lớn hơn service rate μ, queue tăng với tốc độ xấp xỉ λ − μ. Thời gian để queue capacity Q đầy:

\[
T_{full} \approx \frac{Q}{\lambda-\mu}
\]

Ví dụ arrival 5.000 record/s, xử lý 4.000 record/s và queue capacity 60.000 record:

\[
T_{full} \approx \frac{60.000}{1.000}=60\ seconds
\]

Queue chỉ hấp thụ burst trong khoảng này. Muốn hệ thống ổn định lâu dài, cần giảm arrival, tăng service capacity hoặc áp dụng backpressure/admission policy.

### 6.4. State retention

Với state tăng theo rate và retention:

\[
N_{state} \approx \lambda \times T_{retention}
\]

Window dài hơn, allowed lateness lớn hơn hoặc watermark bị kẹt đều có thể làm state tăng. Chọn event-time semantics cần đi cùng state budget và late-data policy.

## 7. So sánh các mô hình thực thi

Ma trận sau dùng để sàng lọc lựa chọn. Runtime cụ thể có thể có semantics khác nhau; cần xác minh tài liệu và cấu hình của implementation được chọn.

| Mô hình | Ordering thường dùng | Time model | Recovery | Resource behavior |
|---|---|---|---|---|
| Sequential/batch | Thứ tự vòng lặp hoặc sort rõ ràng | Batch time, processing time | Rerun batch, checkpoint theo job | Dễ giới hạn; giữ batch có thể tốn memory |
| Micro-batch | Thứ tự trong batch; giữa batch theo commit | Processing time theo chu kỳ, có thể gắn event time | Commit/checkpoint theo batch | Burst theo batch, latency chờ batch |
| CompletableFuture DAG | Không bảo đảm completion order; dependency rõ | Deadline/timeout và processing time | Tự thiết kế replay/state/sink | Cần bounded executor và in-flight limit |
| Reactive Streams | Theo tín hiệu demand; order tùy publisher/operator | Processing time; event-time cần operator/runtime | Phụ thuộc source, processor và sink | Backpressure qua request(n) |
| Actor/mailbox | Thường tuần tự trong một actor/mailbox | Timer và processing time; event time cần logic riêng | Mailbox/state persistence tùy framework | Cần bounded mailbox và supervision |
| Distributed stream processor | Thường per-key/partition, có thể reorder giữa partition | Event time, watermark, window | Checkpoint, replay và state backend | State/queue/network/disk phân tán |
| Synchronous Dataflow | Theo token rate và schedule đã biết | Logical step/cycle | Tùy runtime; state/schedule xác định | Predictable khi rate/static graph hợp lệ |
| Kahn Process Network | FIFO channel, process đọc/ghi theo token | Thứ tự token; timing phụ thuộc runtime | Phải bổ sung persistence/checkpoint | Channel unbounded trong mô hình cổ điển; triển khai cần giới hạn |

### 7.1. Sequential hoặc batch

Chọn khi:

- Input có thể gom thành tập hữu hạn.
- Throughput đáp ứng được với một hoặc ít worker.
- Dễ tái chạy và đối soát quan trọng hơn latency thấp.
- Có cửa sổ bảo trì hoặc lịch chạy định kỳ.

Ưu điểm là thứ tự và recovery dễ hiểu. Nhược điểm là latency theo batch, thời gian xử lý dài và có thể phải đọc lại nhiều dữ liệu.

### 7.2. CompletableFuture DAG

Chọn khi:

- Một request cần ghép kết quả từ nhiều dependency bất đồng bộ.
- Graph tương đối nhỏ và có thể biểu diễn rõ bằng stages.
- Cần fan-out/fan-in, timeout và composition.
- Có thể tự quản lý executor, cancellation và error propagation.

Future không tự cung cấp durable stream state, watermark hoặc replay. Những yêu cầu này cần source và persistence layer khác.

### 7.3. Reactive Streams

Chọn khi:

- Producer và consumer có tốc độ khác nhau.
- Cần truyền demand và backpressure qua pipeline.
- Dữ liệu đến liên tục, consumer xử lý theo chuỗi operator.
- Cần giới hạn in-flight elements.

Reactive Streams quy định protocol Publisher/Subscriber và demand; nó không tự cung cấp distributed checkpoint, exactly-once sink hoặc event-time window.

### 7.4. Actor và mailbox

Chọn khi:

- State thuộc về một entity/actor.
- Message processing theo thứ tự trong mailbox là đủ.
- Có nhiều entity độc lập chạy song song.
- Supervision và isolation theo actor giúp quản lý lỗi.

Mailbox phải có giới hạn hoặc policy khi đầy. Persistence, replay và delivery guarantee tùy framework và cấu hình.

### 7.5. Distributed stream processor

Chọn khi:

- Input liên tục và lớn.
- Cần event-time window/join, watermark và stateful processing.
- Cần partition theo key và scale nhiều worker.
- Cần checkpoint, replay, state restore và observability ở runtime.

Chi phí là vận hành cluster, state backend, network shuffle, checkpoint storage và schema/state migration.

### 7.6. Synchronous Dataflow và Kahn Process Network

SDF phù hợp khi production rate/consumption rate của actor được biết trước, cho phép tính schedule và buffer requirement tĩnh. KPN phù hợp khi process giao tiếp qua FIFO channel và dependency được biểu diễn bằng token flow; nhưng channel unbounded trong mô hình cổ điển có thể không phù hợp trực tiếp với resource-constrained production.

Nếu rate thay đổi theo input hoặc có external I/O không dự đoán được, cần kiểm tra liệu giả định schedule tĩnh còn đúng hay phải dùng runtime dynamic.

## 8. Decision matrix: chọn theo hard constraints

Ma trận dưới đây giúp chọn nhóm mô hình để thử nghiệm. Dấu phù hợp là gợi ý ban đầu, không thay thế kiểm tra semantics.

| Nhu cầu chính | Mô hình nên đánh giá đầu tiên | Điều kiện cần bổ sung |
|---|---|---|
| Global order nghiêm ngặt, input hữu hạn | Sequential/batch hoặc single partition | Durable input và checkpoint theo batch |
| Per-key order, nhiều key độc lập | Keyed actor hoặc partitioned stream processor | Stable key, state ownership và rescale |
| Fan-out/fan-in trong một request | CompletableFuture DAG | Bounded executor, timeout, cancellation |
| Continuous flow với demand/backpressure | Reactive Streams | Durable source/sink nếu cần recovery |
| Event-time window/join và late data | Distributed stream processor | Watermark, allowed lateness, state budget |
| Rate cố định, graph tĩnh | Synchronous Dataflow | Validate production/consumption rate |
| Pipeline process qua FIFO channels | Kahn Process Network | Bounded channel và deadlock analysis |
| Replay và stateful recovery quan trọng | Durable log + checkpointed stream runtime | Idempotent/transactional effect |
| Tài nguyên rất hạn chế | Bounded batch hoặc bounded streaming | Explicit queue, state và record-size limits |

### 8.1. Thứ tự ra quyết định

1. Loại mô hình không đáp ứng ordering contract.
2. Loại mô hình không biểu diễn được time semantics cần thiết.
3. Loại mô hình không đáp ứng RPO/RTO và effect semantics.
4. Loại cấu hình vượt resource budget.
5. Benchmark các phương án còn lại trên workload đại diện.

Thứ tự này tránh chọn một runtime nhanh nhưng sau đó phải thêm nhiều lớp tự xây để vá semantics còn thiếu.

## 9. Kết hợp các mô hình khi một pipeline có nhiều loại stage

Một hệ thống không nhất thiết dùng một execution model duy nhất. Ví dụ:

~~~mermaid
flowchart LR
    B["Durable event log"] --> S["Distributed stream processor"]
    S --> K["Per-key stateful stage"]
    K --> R["Reactive bounded connector"]
    R --> F["CompletableFuture remote enrichment"]
    F --> T["Transactional sink / outbox"]
    T --> B
~~~

- Durable log giữ khả năng replay.
- Distributed stream processor quản lý partition, state và event time.
- Reactive connector truyền demand để bảo vệ downstream.
- CompletableFuture điều phối một nhóm remote calls độc lập.
- Transactional sink/outbox bảo vệ external effect.

Tại mỗi boundary, cần định nghĩa rõ ownership của ordering, timeout, retry, cancellation và ACK. Không để hai tầng cùng retry mà không có idempotency key, vì retry lồng nhau có thể nhân số lần gọi.

## 10. Tình huống 1 — Cần giữ thứ tự cập nhật theo account

Một hệ thống ledger nhận debit/credit liên tục. Hai event của cùng account phải áp dụng theo sequence number; account khác có thể xử lý song song.

### Yêu cầu

- Per-account order.
- Không chấp nhận sequence gap.
- Event đã ACK phải phục hồi sau restart.
- Không để một account nóng làm cạn memory.

### Lựa chọn

Keyed partition hoặc actor per account là lựa chọn đầu tiên. Source partition theo accountId, hoặc operator dùng sequence gate. State và offset cần checkpoint nhất quán.

CompletableFuture fan-out toàn bộ event mà không per-key sequencing không phù hợp. Một executor nhiều thread có thể hoàn tất event sequence 12 trước sequence 11.

### Kiểm thử

- Gửi sequence 10, 12, 11 và xác minh gap policy.
- Gửi song song nhiều account và xác minh mỗi account giữ thứ tự.
- Crash sau state update nhưng trước ACK.
- Restore và replay để chứng minh debit/credit không bị áp dụng hai lần.

## 11. Tình huống 2 — Ghép event theo thời gian

Một nền tảng giao hàng ghép PickupScanned và Delivered theo shipmentId. Event có thể tới trễ do thiết bị offline. Nghiệp vụ cho phép ghép event trong một khoảng thời gian và có late-data policy.

### Yêu cầu

- Event-time semantics.
- Interval join theo shipmentId.
- Allowed lateness 10 phút.
- State cleanup có giới hạn.
- Correction được sink hỗ trợ hoặc late event được route riêng.

### Lựa chọn

Distributed stream processor có event-time, watermark và state backend phù hợp hơn một nhóm CompletableFuture thuần. Future phù hợp cho remote enrichment của một shipment, nhưng không thay thế watermark và persistent join state.

### Kiểm thử

- Event đến đúng thứ tự và đảo thứ tự.
- Event tới trước/sau watermark.
- Partition idle rồi hoạt động lại.
- Worker restart khi join state còn unmatched.
- State size khi một phía dừng phát.

## 12. Tình huống 3 — Fan-out API với deadline ngắn

Một API cần gọi song song inventory, price và eligibility rồi ghép thành quote. Mỗi dependency có timeout riêng và request có deadline tổng.

### Yêu cầu

- Kết quả chỉ trả khi các dependency bắt buộc hoàn tất hoặc deadline hết.
- Thứ tự hoàn tất không quan trọng.
- Request bị hủy phải truyền cancellation tới dependency khi có thể.
- Số request đồng thời và connection có giới hạn.

### Lựa chọn

CompletableFuture DAG phù hợp cho fan-out/fan-in. Dùng bounded ThreadPoolExecutor hoặc async client có connection pool giới hạn, timeout, bulkhead và cancellation.

Nếu inventory update liên tục và cần backpressure giữa nhiều stage, có thể dùng Reactive Streams cho ingestion pipeline; không cần biến một request fan-out đơn giản thành distributed stream job.

### Kiểm thử

- Một dependency chậm, một dependency lỗi.
- Caller cancel trước khi remote call hoàn tất.
- Executor/connection pool đầy.
- Timeout xảy ra sau khi remote service đã commit.
- Retry không tạo duplicate side effect.

## 13. Tình huống 4 — Xử lý batch định kỳ có thể chạy lại

Một báo cáo hằng đêm đọc dữ liệu ngày trước, tính tổng và ghi file. Không cần kết quả dưới giây; cần khả năng chạy lại và đối soát.

### Lựa chọn

Batch sequential hoặc parallel batch phù hợp. Dùng partition theo key/file để xử lý song song nếu aggregate merge được. Output nên ghi vào file tạm/versioned path rồi publish atomically khi job hoàn tất.

Nếu dùng streaming chỉ để xử lý một batch hữu hạn, cần chứng minh chi phí vận hành và state runtime có lợi hơn batch.

### Kiểm thử

- Chạy lại cùng input snapshot cho cùng output.
- Crash giữa các partition và resume.
- Input thay đổi trong lúc job chạy.
- Output publish hai lần.
- Partition rỗng và partition lớn bất thường.

## 14. Tình huống 5 — Thiết bị phát telemetry với rate biến động

Hàng nghìn thiết bị gửi telemetry. Consumer có thể chậm do downstream storage. Cần giới hạn memory và không để một thiết bị chiếm hết tài nguyên.

### Lựa chọn

Reactive Streams hoặc distributed streaming với bounded buffers, per-device partitioning, demand propagation và quota theo tenant/device. Nếu event cần replay, kết hợp durable broker.

Cần xác định loss policy: telemetry nào có thể sample/drop, telemetry nào bắt buộc giữ. Không áp dụng drop policy chung cho mọi loại event.

### Kiểm thử

- Burst lớn hơn service rate.
- Downstream ngừng đọc.
- Một device phát rate bất thường.
- Buffer đầy và source pause.
- Broker retention đầy hoặc consumer lag tăng.

## 15. Đánh giá bằng điểm số sau khi qua hard gates

Khi còn nhiều phương án đáp ứng contract, có thể chấm điểm để so sánh. Dùng thang 1–5, trong đó 5 là phù hợp nhất với workload. Trọng số phải do chủ hệ thống xác định.

Ví dụ trọng số:

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Ordering support | 25% |
| Time semantics | 20% |
| Recovery/effect guarantee | 25% |
| Resource efficiency | 20% |
| Operational complexity | 10% |

Điểm tổng:

\[
Score = \sum_i weight_i \times rating_i
\]

Không dùng score để hợp thức hóa một hard constraint bị vi phạm. Nếu hệ thống yêu cầu event-time join và một candidate không có watermark/state semantics cần thiết, candidate đó bị loại dù throughput cao.

### Ví dụ cách chấm

Giả sử một pipeline cần per-key order, event-time window, checkpoint/replay và giới hạn memory. Hai candidate còn lại là:

- Candidate A: CompletableFuture service với durable log tự xây.
- Candidate B: Distributed stream processor có keyed state và event-time runtime.

A có thể đơn giản hơn cho fan-out request nhưng phải tự xây window, watermark và state recovery. B có thể phù hợp hơn về semantics stream nhưng chi phí vận hành lớn hơn. Cần benchmark và đánh giá năng lực vận hành của đội trước khi quyết định.

## 16. Các anti-pattern khi lựa chọn mô hình

| Anti-pattern | Vì sao gây vấn đề | Hướng xử lý |
|---|---|---|
| Chọn theo throughput benchmark duy nhất | Có thể vi phạm order/time/recovery | Hard gates trước benchmark |
| Global ordering cho mọi key | Tạo bottleneck và head-of-line blocking | Per-key order nếu nghiệp vụ cho phép |
| Future cho mọi event stream | Không có durable state/watermark mặc định | Chọn runtime stream khi cần semantics đó |
| Reactive Streams đồng nghĩa exactly-once | Demand không phải transaction/recovery | Bổ sung durable source và idempotent sink |
| Checkpoint đồng nghĩa side effect exactly-once | External API nằm ngoài checkpoint | Transaction/outbox/idempotency |
| Queue không giới hạn để hấp thụ burst | Backlog và heap tăng không giới hạn | Bounded queue và backpressure |
| TTL ngắn để giảm state | Có thể xóa dữ liệu còn hợp lệ | TTL theo time contract |
| Tăng worker để xử lý chậm | Có thể tăng contention/downstream overload | Đo bottleneck, concurrency quota |
| Retry ở nhiều tầng | Retry storm và duplicate | Một retry owner, budget và idempotency |
| Không tính state migration | Upgrade/rescale mất hoặc sai state | Versioned state và restore test |
| Chọn actor nhưng mailbox unbounded | Một actor chậm giữ vô hạn message | Bounded mailbox và overflow policy |
| Dùng SDF khi rate không ổn định | Static schedule không còn đúng | Dynamic scheduling hoặc model khác |

## 17. Quy trình lựa chọn và kiểm chứng

Thực hiện theo trình tự:

1. Liệt kê event, entity key và dependency của pipeline.
2. Viết ordering contract cho từng stage.
3. Chọn time semantics và định nghĩa window, deadline, watermark, lateness.
4. Xác định RPO/RTO, replay source, checkpoint và external effect guarantee.
5. Đo workload: average/peak rate, burst, record size, key skew và latency.
6. Lập budget cho queue, in-flight, state, heap, disk, network và connections.
7. Loại candidate không qua hard gates.
8. Xây prototype nhỏ cho các candidate còn lại.
9. Chạy correctness tests trước benchmark.
10. Benchmark workload đại diện và fault scenarios.
11. Thử checkpoint/restore, rescale, backpressure và overload.
12. Triển khai canary, theo dõi invariant và có rollback.

### Bộ kiểm thử bắt buộc

| Nhóm | Test |
|---|---|
| Ordering | Reorder input, duplicate, concurrent same-key updates, missing sequence |
| Time | Late event, watermark stall, idle partition, timeout, clock skew |
| Recovery | Crash trước/sau commit, replay, checkpoint restore, state migration |
| Resources | Queue full, state limit, hot key, downstream slowdown, disk quota |
| Side effects | Retry sau commit, timeout không rõ outcome, idempotency key |
| Performance | Peak load, sustained load, burst, p99 latency, GC và checkpoint duration |

## 18. Metrics để xác nhận lựa chọn vẫn phù hợp

### Ordering

- Sequence gap và out-of-order count.
- Per-key queue depth.
- Reorder buffer size và oldest wait.
- Head-of-line blocking duration.

### Time

- Event-time lag.
- Watermark lag theo input/partition.
- Late event và dropped/side-output count.
- Deadline timeout và cancellation count.

### Recovery

- Checkpoint duration/size/failure.
- Replay lag và recovery duration.
- Duplicate effect/dedup hit.
- Outbox age và pending count.
- Restore failure và state migration duration.

### Resources

- CPU utilization và saturation.
- Heap, allocation rate và GC pause.
- Queue records/bytes và rejection.
- In-flight requests và connection usage.
- State bytes, disk usage và checkpoint storage.
- Network shuffle, retry và downstream saturation.

Metric phải gắn với SLO và threshold. Chỉ nhìn CPU thấp không chứng minh pipeline khỏe nếu queue, state hoặc event-time lag đang tăng.

## 19. Checklist quyết định

### Thứ tự

- [ ] Đã xác định global/per-key/per-partition/causal/unordered chưa?
- [ ] Có sequence number hoặc stable key khi cần không?
- [ ] Reorder buffer có giới hạn và gap policy không?
- [ ] Rescale có giữ state ownership và ordering không?

### Thời gian

- [ ] Đã phân biệt event time và processing time chưa?
- [ ] Deadline, timeout và cancellation có semantics riêng không?
- [ ] Window/interval/watermark/allowed lateness đã định nghĩa chưa?
- [ ] Idle partition và late event có policy không?

### Khôi phục

- [ ] RPO/RTO có con số mục tiêu không?
- [ ] Source có durable replay không?
- [ ] Checkpoint có consistent source position và operator state không?
- [ ] Sink có transaction hoặc idempotency cho side effect không?
- [ ] State schema migration và tombstone retention đã được tính chưa?

### Tài nguyên

- [ ] Queue có giới hạn record và byte không?
- [ ] In-flight work có concurrency budget không?
- [ ] State có retention và maximum size không?
- [ ] Disk/checkpoint/network/connection pool có quota không?
- [ ] Backpressure có truyền tới source hoặc admission boundary không?

### Vận hành

- [ ] Có correctness tests cho order/time/replay/overflow không?
- [ ] Benchmark có workload peak và skew không?
- [ ] Metrics có thể phát hiện contract violation không?
- [ ] Có canary và rollback criteria không?

## 20. Bài tập vận dụng

### Bài 1 — Ordering contract

Một pipeline xử lý 10 triệu account. Event của cùng account phải theo thứ tự, nhưng account khác độc lập. Chọn partitioning và scheduling strategy; giải thích vì sao global order lãng phí tài nguyên.

### Bài 2 — Event time hay processing time?

Một dashboard hiển thị doanh thu theo ngày phát sinh giao dịch, nhưng API phải trả lời trong 200 ms. Phân chia stage nào cần event-time stream, stage nào cần low-latency query.

### Bài 3 — Recovery

Worker ghi output vào external API rồi crash trước khi checkpoint. Mô tả cách replay tạo duplicate và thiết kế idempotency/outbox để bảo vệ effect.

### Bài 4 — Queue budget

Input 6.000 record/s, service 5.000 record/s, queue capacity 30.000 record. Tính thời gian queue đầy nếu tốc độ giữ nguyên. Nêu hành động trước khi queue đầy.

### Bài 5 — Model selection

Một request gọi ba service độc lập, cần kết quả trong 300 ms, không có state lâu dài. So sánh CompletableFuture DAG với distributed stream processor.

### Bài 6 — Streaming recovery

Một pipeline cần event-time interval join 15 phút, allowed lateness 5 phút và checkpoint mỗi 30 giây. Chọn runtime capability cần có và các state/resource metrics phải theo dõi.

### Bài 7 — Mailbox overflow

Actor xử lý một key bị chậm trong khi producer tiếp tục gửi. Đề xuất bounded mailbox policy và giải thích khi nào pause, reject hoặc dead-letter phù hợp.

### Bài 8 — Static dataflow

Một graph audio có production/consumption rate cố định. Giải thích khi nào SDF có thể tính buffer size tĩnh và điều gì thay đổi nếu một node có I/O latency không xác định.

## 21. Tổng kết

Lựa chọn mô hình thực thi dataflow bắt đầu từ semantics cần bảo vệ. Ordering xác định mức tuần tự hóa; time semantics xác định window, timer và thời điểm cleanup; recovery contract quyết định durable source, checkpoint, replay và idempotent effect; resource budget quyết định queue, concurrency, state và backpressure.

Batch, CompletableFuture, Reactive Streams, actor, distributed stream processor, SDF và KPN giải quyết những phần khác nhau của bài toán. Hãy loại candidate vi phạm hard constraints trước, rồi benchmark các phương án còn lại trên workload và failure scenario đại diện. Mô hình phù hợp là mô hình đáp ứng contract với chi phí tài nguyên và vận hành mà hệ thống có thể kiểm soát.
