# Quản lý tài nguyên khi cấu trúc hoặc khối lượng thay đổi

Trong một hệ thống dataflow, số lượng tác vụ, nhánh xử lý và tốc độ dữ liệu có thể thay đổi trong lúc hệ thống đang chạy. Một pipeline ban đầu chỉ có vài node có thể mở thêm nhánh khi gặp loại sự kiện mới; một phép `groupBy` có thể tạo thêm nhóm theo khóa; một đợt tải tăng đột biến có thể làm số task chờ và lượng dữ liệu trong buffer tăng nhanh.

**Quản lý tài nguyên động** là việc điều chỉnh CPU, bộ nhớ, worker, queue, kết nối và trạng thái xử lý theo nhu cầu thực tế, đồng thời giữ các giới hạn an toàn của hệ thống. Mục tiêu là duy trì throughput và latency phù hợp mà không để queue, state hoặc số tác vụ đang chạy tăng không kiểm soát.

Bài học thuộc chương **Luồng động** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào quản lý tài nguyên khi topology hoặc workload thay đổi: đo tải, lập ngân sách, giới hạn concurrency và buffer, backpressure, mở rộng/thu hẹp, di chuyển state và xử lý quá tải.

Một nguyên tắc cần nhớ: khi dữ liệu đến lâu dài nhanh hơn khả năng xử lý, hệ thống không thể vừa giữ mọi phần tử, vừa dùng bộ nhớ hữu hạn, vừa không điều tiết hoặc lưu trữ ở nơi khác. Phải có chính sách rõ ràng: giảm tốc nguồn, lưu bền vững, tăng năng lực, hoặc bỏ/giảm dữ liệu nếu nghiệp vụ cho phép.

## 1. Vì sao nhu cầu tài nguyên thay đổi trong dataflow?

Xét pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    S["Nguồn sự kiện"] --> V["Validate"]
    V --> R{"Loại đơn?"}
    R -->|Tiêu chuẩn| N["Xử lý thường"]
    R -->|Cần kiểm tra| F["Fraud check"]
    N --> M["Merge kết quả"]
    F --> M
    M --> W["Ghi dữ liệu"]
```

Khi tỷ lệ đơn cần kiểm tra gian lận tăng, nhánh `Fraud check` nhận nhiều dữ liệu hơn. Nếu nhánh này chậm, queue của nó có thể tăng dù các node khác vẫn còn CPU. Nếu một loại đơn mới xuất hiện và hệ thống tạo thêm nhánh, số worker, buffer và kết nối cần thiết cũng thay đổi.

Các nguyên nhân thường gặp:

- **Tốc độ nguồn biến động:** sự kiện tăng theo giờ cao điểm, chiến dịch hoặc đợt batch.
- **Kích thước dữ liệu thay đổi:** payload lớn, ảnh, log hoặc bản ghi có nhiều trường làm tăng bộ nhớ và network.
- **Topology thay đổi:** thêm/bớt nhánh, filter, join, partition hoặc node theo loại dữ liệu.
- **Cardinality tăng:** nhiều key, tenant, session hoặc window mới làm state phình to.
- **Độ trễ phụ thuộc:** một dịch vụ ngoài chậm khiến task và connection tồn tại lâu hơn.
- **Lỗi và retry:** downstream lỗi làm message bị giữ hoặc phát lại, tạo tải bổ sung.
- **Mức song song thay đổi:** số partition hoặc worker được tăng/giảm khi scale.

Vì vậy, chỉ nhìn CPU tổng thể không đủ. Một node có thể nghẽn do queue, memory, I/O, kết nối hoặc key nóng trong khi CPU toàn máy vẫn thấp.

## 2. Nhận diện các loại tài nguyên cần quản lý

| Tài nguyên | Nơi thường tiêu thụ | Chỉ số cần quan sát | Rủi ro khi không giới hạn |
|---|---|---|---|
| **CPU** | Transform, parse, join, nén/mã hóa | CPU utilization, processing time, run queue | Latency tăng, worker tranh chấp |
| **Heap / memory** | Queue, state, batch, object graph | Heap, allocation rate, GC pause, state bytes | GC kéo dài, OOM |
| **Thread / task** | Executor, async callback, blocking I/O | Active workers, pending tasks, in-flight | Context switching, queue task tăng |
| **Network** | RPC, broker, shuffle, state transfer | Bytes/s, connection count, retry, latency | Nghẽn mạng, timeout dây chuyền |
| **Disk / durable log** | Spill, checkpoint, replay, broker | IOPS, disk usage, write latency, lag | Hết dung lượng, backlog |
| **Connection** | Database, HTTP client, broker | Pool active/idle, wait time, rejected | Cạn connection, request chờ |
| **State** | Window, join, dedup, groupBy | Active keys, state bytes, state age | State tăng không giới hạn |
| **Queue / buffer** | Giữa các node và nguồn | Depth, bytes, oldest age | Bộ nhớ tăng, latency tích lũy |

Một hệ thống có thể còn CPU nhưng đã hết connection tới database. Tăng worker trong tình huống đó thường làm contention nặng hơn. Tương tự, thêm buffer giúp hấp thụ đợt tải ngắn nhưng không giải quyết được chênh lệch throughput kéo dài.

## 3. Đo tải theo từng node và từng cạnh

Để điều chỉnh đúng chỗ, cần theo dõi luồng dữ liệu qua từng stage:

```mermaid
flowchart LR
    A["Source"] --> QA["Queue A"]
    QA --> P["Processor"]
    P --> QB["Queue B"]
    QB --> S["Sink"]
    QA -.->|"Depth / age"| M["Metrics"]
    P -.->|"CPU / latency"| M
    QB -.->|"Depth / bytes"| M
    S -.->|"Throughput / errors"| M
```

Các chỉ số quan trọng:

- **Arrival rate (`λ`):** số phần tử hoặc byte đến mỗi giây.
- **Service rate (`μ`):** số phần tử hoặc byte node xử lý mỗi giây.
- **Queue depth:** số phần tử đang chờ.
- **Queue age:** thời gian phần tử cũ nhất đã chờ.
- **In-flight:** số phần tử/task đã được nhận nhưng chưa hoàn tất.
- **Processing latency:** thời gian xử lý ở một node.
- **End-to-end latency:** thời gian từ nguồn đến sink.
- **Error/retry rate:** tỷ lệ lỗi và số lần thử lại.
- **State size/cardinality:** số key và lượng state đang giữ.

Nếu `λ > μ` kéo dài, backlog tăng xấp xỉ:

```text
backlog growth ≈ λ - μ
```

Ví dụ một node nhận 1.500 event/giây nhưng xử lý được 1.200 event/giây. Nếu không có điều tiết hoặc drop:

```text
backlog growth = 1.500 - 1.200 = 300 event/giây
```

Queue capacity 9.000 event đang rỗng sẽ đầy sau khoảng 30 giây theo mô hình tốc độ không đổi. Thời gian thực tế còn phụ thuộc kích thước payload, burst, các queue khác và tốc độ xử lý biến động.

Đo **P95/P99 latency** bên cạnh trung bình. Một node có thời gian xử lý trung bình thấp nhưng thỉnh thoảng có request kéo dài có thể giữ worker và connection lâu, làm giảm năng lực xử lý khi tải tăng.

## 4. Lập ngân sách tài nguyên trước khi scale

Không nên đợi tới lúc OOM mới quyết định giới hạn. Hãy ước lượng tài nguyên tối đa theo từng thành phần.

### 4.1. Ngân sách bộ nhớ

Một ước lượng cho pipeline:

```text
M_total ≈ M_queues + M_state + M_batches
          + M_inflight + M_network + M_runtime_headroom
```

Với queue có capacity theo số phần tử:

```text
M_queue ≈ queueCapacity × averageRetainedBytesPerItem
```

Ví dụ 3 queue, mỗi queue tối đa 2.000 event, mỗi event giữ trung bình 2 KiB payload:

```text
3 × 2.000 × 2 KiB = 12.000 KiB ≈ 11,72 MiB payload
```

Đây chỉ là payload. Object header, tham chiếu, node của queue, metadata, bản sao khi serialize và buffer của thư viện làm mức sử dụng thực tế lớn hơn. Nếu kích thước event thay đổi mạnh, dùng max bytes hoặc percentile cao thay vì chỉ dựa trên average.

### 4.2. Ngân sách concurrency

Nếu một node có `W` worker, mỗi worker xử lý trung bình `μ_w` event/giây, năng lực lý tưởng gần:

```text
capacity ≈ W × μ_w
```

Nhưng năng lực thật còn bị giới hạn bởi CPU, database, network, rate limit và các node tiếp theo. Tăng worker vượt quá bottleneck chỉ tăng task chờ hoặc tranh chấp tài nguyên.

Với tác vụ CPU-bound, số worker thường bắt đầu gần số core có thể dùng rồi điều chỉnh theo đo đạc. Với I/O-bound, có thể cần nhiều tác vụ đang chờ hơn số core, nhưng phải giới hạn connection và số request in-flight. Virtual threads giảm chi phí thread trong một số workload blocking; chúng **không làm database, network hoặc downstream có thêm capacity**.

### 4.3. Ngân sách tổng thay vì từng queue độc lập

Nếu mỗi queue đều được cấp capacity lớn, tổng memory có thể vượt heap ngay cả khi từng queue riêng lẻ có vẻ an toàn. Hãy cộng tất cả queue, state, batch, retry, task và buffer ở mọi stage. Chừa headroom cho GC, thread stack, direct memory và hoạt động phục hồi.

## 5. Giới hạn queue, task và dữ liệu đang xử lý

Mọi ranh giới bất đồng bộ đều có thể trở thành nơi tích lũy dữ liệu:

- Queue của executor.
- Buffer giữa hai operator.
- Batch đang gom và batch đang gửi.
- Task đang chờ RPC.
- State của join/window/groupBy.
- Retry queue và dead-letter queue.

Mỗi nơi cần xác định:

1. Capacity tối đa theo **số phần tử**.
2. Capacity tối đa theo **byte** nếu payload thay đổi.
3. Số task hoặc request đang in-flight.
4. Thời gian chờ tối đa.
5. Hành vi khi đầy: chờ, từ chối, spill, retry hay drop.

Một queue không giới hạn có thể che giấu bottleneck trong một thời gian, nhưng backlog sẽ tiếp tục tăng nếu nguồn nhanh hơn sink. Khi queue đã lớn, latency đầu cuối cũng tăng vì event phải chờ lâu hơn trước khi được xử lý.

### Bounded queue trong Java

`ArrayBlockingQueue` hoặc `LinkedBlockingQueue` có capacity xác định có thể giới hạn số phần tử đang chờ. Với executor, cần chú ý: `Executors.newFixedThreadPool(n)` dùng queue chờ không giới hạn theo triển khai thông dụng của JDK. Giới hạn số thread không tự giới hạn số task pending.

## 6. Backpressure và admission control

**Backpressure** truyền thông tin về khả năng tiếp nhận từ downstream ngược về upstream. Với Reactive Streams, subscriber cấp demand bằng `Subscription.request(n)`; publisher chỉ phát trong giới hạn demand còn lại.

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> J["Join"]
    J --> W["Write"]
    W -.->|"Demand / capacity"| J
    J -.->|"Backpressure"| P
    P -.->|"Backpressure"| S
```

Dữ liệu đi xuôi, tín hiệu điều tiết đi ngược. Cơ chế chỉ có tác dụng nếu các operator và nguồn tôn trọng demand. Nếu một node nhận event rồi chuyển ngay vào queue không giới hạn, áp lực chỉ bị chuyển sang queue đó.

**Admission control** quyết định có nhận thêm công việc hay không trước khi tiêu thụ tài nguyên. Ví dụ:

- Từ chối request mới khi số task pending đạt ngưỡng.
- Giới hạn số request tới database.
- Áp quota riêng theo tenant hoặc loại tác vụ.
- Dùng timeout để không giữ worker chờ vô hạn.
- Đưa yêu cầu vào durable queue nếu nguồn không thể chờ.

Với `Publisher<PaymentEvent>`, `request(100)` cho phép phát tối đa 100 event. Với `Publisher<List<PaymentEvent>>`, cùng lệnh đó là 100 batch, không phải 100 record hay 100 byte. Demand phải được kết hợp với giới hạn kích thước batch và số byte in-flight.

## 7. Điều chỉnh mức song song của từng node

Không phải mọi node cần cùng số worker. Một pipeline có thể có:

- Parse: CPU-bound.
- Enrich: I/O-bound gọi dịch vụ ngoài.
- Aggregate: stateful, partition theo key.
- Sink: bị giới hạn bởi số connection hoặc throughput của database.

Mỗi node cần cấu hình riêng về concurrency, queue và timeout. Nếu sink chỉ ghi được 500 record/giây, tăng parse worker từ 4 lên 32 không làm throughput cuối tăng; nó có thể chỉ làm queue trước sink lớn hơn.

### Tăng và giảm worker

Khi tăng parallelism:

1. Xác nhận bottleneck nằm ở node có thể mở rộng.
2. Kiểm tra downstream còn capacity.
3. Tăng dần số worker/partition.
4. Quan sát throughput, latency, queue và lỗi.
5. Dừng tăng nếu lợi ích giảm hoặc contention tăng.

Khi giảm parallelism:

1. Ngừng nhận hoặc phân công task mới cho worker sẽ dừng.
2. Đợi task in-flight hoàn tất hoặc hủy theo chính sách.
3. Lưu checkpoint/state nếu cần.
4. Giải phóng connection và buffer.
5. Bàn giao partition cho worker còn lại.

Không dừng worker tùy tiện khi nó đang giữ state hoặc transaction chưa commit.

## 8. Scale out và scale in khi topology thay đổi

**Scale out** thêm worker hoặc partition để xử lý nhiều dữ liệu song song. **Scale in** giảm worker khi tải thấp để tiết kiệm tài nguyên.

```mermaid
flowchart TD
    G["Theo dõi tải và backlog"] --> D{"Vượt ngưỡng ổn định?"}
    D -->|Có| C{"Có thể mở rộng node?"}
    C -->|Có| O["Scale out / thêm partition"]
    C -->|Không| A["Admission control / giảm tải"]
    D -->|Không| L{"Tải thấp đủ lâu?"}
    L -->|Có| I["Drain và scale in"]
    L -->|Không| W["Giữ cấu hình hiện tại"]
    O --> V["Đo lại throughput, latency, state"]
    A --> V
    I --> V
    W --> V
```

### Scale out không chỉ là thêm thread

Với node stateless, việc chia công việc cho worker mới thường đơn giản hơn. Với node có state như join theo key, window hoặc dedup, cần chuyển quyền sở hữu state và dữ liệu đang chờ.

Một cách thường gặp:

1. Xác định partition key và mapping key → worker.
2. Chụp checkpoint của state hiện tại.
3. Tạm dừng hoặc phối hợp việc phát dữ liệu cho partition đang di chuyển.
4. Chuyển state và offset/tiến độ tương ứng sang worker mới.
5. Khôi phục state, xác nhận sẵn sàng rồi mới chuyển traffic.
6. Theo dõi event trễ, retry và ordering sau khi chuyển.

Nếu state và offset không nhất quán, worker mới có thể xử lý lại event hoặc bỏ qua event chưa được commit. Khi cần giữ thứ tự theo key, tất cả event của key đó phải được xử lý theo một quy tắc ownership rõ ràng trong lúc rebalance.

### Scale in cần drain

Khi bỏ worker, không nên xóa ngay container hoặc thread. Hãy đánh dấu worker không nhận partition mới, đợi task hoàn tất, checkpoint state, chuyển partition, rồi mới giải phóng tài nguyên. Nếu không thể drain trong thời hạn, cần chính sách hủy và replay an toàn.

## 9. Thay đổi topology có kiểm soát

Dynamic dataflow có thể thêm hoặc bỏ node/edge dựa trên cấu hình hoặc loại dữ liệu. Điều này tạo ra rủi ro nếu topology mới được bật mà chưa có đủ tài nguyên.

Trước khi kích hoạt một nhánh mới, nên:

- Kiểm tra schema và kiểu token ở hai đầu cạnh.
- Kiểm tra cycle, dependency và điều kiện khởi tạo nếu có feedback.
- Ước lượng worker, queue, state, connection và network cần thêm.
- Đặt capacity và timeout trước khi nhận traffic.
- Có phiên bản topology/config để biết event nào chạy theo cấu trúc nào.
- Dùng rollout từng phần và khả năng rollback.
- Thu hồi state, timer, subscription và buffer khi node bị loại bỏ.

Nếu một event tạo thêm node hoặc task con, phải có giới hạn fan-out và độ sâu. Nếu không, một input nhỏ có thể sinh ra lượng công việc lớn hơn nhiều lần và làm topology tăng không giới hạn.

## 10. Autoscaling: tín hiệu, ngưỡng và ổn định

Autoscaler thường dựa trên một hoặc nhiều chỉ số:

| Tín hiệu | Điều nó cho biết | Hạn chế |
|---|---|---|
| CPU utilization | Mức sử dụng CPU | Không phát hiện đầy queue do I/O |
| Queue depth | Số công việc đang chờ | Không phản ánh kích thước mỗi event |
| Queue age | Thời gian event cũ nhất chờ | Cần định nghĩa SLA theo loại event |
| Consumer lag | Khoảng cách giữa dữ liệu đến và đã xử lý | Có thể tăng do partition skew |
| In-flight requests | Số request đang xử lý | Không tự cho biết thời gian còn lại |
| State bytes / active keys | Bộ nhớ state | Cần tính TTL và cardinality |
| P95/P99 latency | Chất lượng phục vụ | Tăng muộn hơn khi queue đã tích tụ |
| Error/rejection rate | Tình trạng quá tải hoặc lỗi downstream | Cần phân biệt lỗi tạm thời và lỗi dữ liệu |

Một chính sách autoscaling tốt cần:

- **Min/max replicas:** tránh scale về 0 khi vẫn cần xử lý và tránh tăng vô hạn.
- **Hysteresis:** ngưỡng scale out và scale in khác nhau để tránh dao động.
- **Cooldown/stabilization window:** không scale liên tục theo một đợt burst ngắn.
- **Step size:** tăng/giảm theo bước vừa phải.
- **Scale-in drain:** chỉ giảm khi task/state có thể bàn giao an toàn.
- **Downstream awareness:** không tăng worker nếu sink hoặc database đã nghẽn.

Ví dụ, có thể scale out khi queue age vượt SLA trong vài chu kỳ đo liên tiếp và scale in chỉ khi queue thấp, latency ổn định trong thời gian dài. Các con số ngưỡng phải dựa trên tải và SLA thực tế, không sao chép một giá trị cố định cho mọi node.

Autoscaling không sửa được một bottleneck không thể mở rộng, như một database đơn có giới hạn throughput hoặc một key nóng buộc xử lý tuần tự. Trong trường hợp đó, cần tối ưu truy vấn, batch, partition, cache, quota hoặc thiết kế lại phép tính.

## 11. Xử lý quá tải: chờ, lưu, từ chối hay giảm dữ liệu?

Khi đã đạt capacity, hệ thống phải áp dụng một chính sách rõ ràng.

| Chính sách | Khi phù hợp | Đánh đổi |
|---|---|---|
| **Backpressure / chặn nguồn** | Nguồn có thể chờ hoặc điều tiết | Có thể làm tăng latency phía producer |
| **Durable queue / spill-to-disk** | Không được mất dữ liệu và nguồn không thể dừng | Cần quản lý dung lượng, retention, replay |
| **Reject / fail fast** | Caller có thể retry hoặc báo lỗi | Tác vụ không được tiếp nhận ở lần đó |
| **Drop newest** | Dữ liệu mới không bắt buộc lưu | Mất mẫu mới |
| **Drop oldest / latest-only** | Chỉ cần trạng thái gần nhất | Mất lịch sử/trạng thái trung gian |
| **Sampling / coalescing** | Telemetry hoặc cập nhật tần suất cao | Kết quả không còn chứa mọi sự kiện |
| **Degrade gracefully** | Có thể bỏ bước phụ không thiết yếu | Chất lượng/độ đầy đủ giảm theo chính sách |

Không áp dụng drop cho thanh toán, audit hoặc lệnh nghiệp vụ phải bảo toàn nếu chưa có cơ chế bền vững khác. Với nhiều tenant, nên có quota để một tenant phát quá nhiều không chiếm toàn bộ queue và worker của tenant khác.

## 12. Retry, timeout và circuit breaker

Khi downstream chậm hoặc lỗi, retry có thể làm tải tăng thêm. Nếu nhiều worker cùng retry ngay lập tức, hệ thống có thể tạo **retry storm**.

Các biện pháp:

- Retry có giới hạn số lần và tổng thời gian.
- Exponential backoff và jitter để tránh đồng bộ retry.
- Timeout cho RPC, queue wait và task.
- Circuit breaker để tạm ngừng gọi downstream đang lỗi.
- Dead-letter/quarantine cho message lỗi không thể phục hồi.
- Idempotency ở sink để retry không lặp side effect.
- Giới hạn số request retry in-flight.

Timeout không tự hủy một thao tác bên ngoài nếu client hoặc server không hỗ trợ cancellation. Cần hiểu rõ thao tác có thể tiếp tục chạy sau khi caller đã timeout hay không; nếu có, retry có thể tạo hai lần thực thi đồng thời.

## 13. Ví dụ Java 17: executor có queue hữu hạn và điều chỉnh worker

Ví dụ dưới đây dùng `ThreadPoolExecutor` để minh họa một node xử lý có số worker và queue được giới hạn. Khi queue đầy và pool đã đạt số worker tối đa, tác vụ mới bị từ chối; ứng dụng phải quyết định retry, chờ, lưu bền vững hoặc trả lỗi.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class DynamicResourceDemo {
    static ThreadPoolExecutor createPool() {
        return new ThreadPoolExecutor(
                2,                         // core workers
                4,                         // maximum workers
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(32), // bounded pending tasks
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    static void resize(ThreadPoolExecutor pool,
                       int targetCore,
                       int targetMax) {
        if (targetCore < 0 || targetMax <= 0 || targetCore > targetMax) {
            throw new IllegalArgumentException("Pool size không hợp lệ");
        }

        // Khi tăng max, tăng max trước để core không vượt max hiện tại.
        // Khi giảm max, giảm core trước để max không thấp hơn core.
        if (targetMax > pool.getMaximumPoolSize()) {
            pool.setMaximumPoolSize(targetMax);
            pool.setCorePoolSize(targetCore);
        } else {
            pool.setCorePoolSize(targetCore);
            pool.setMaximumPoolSize(targetMax);
        }
    }

    static void process(int eventId) {
        try {
            // Mô phỏng một bước xử lý có thời gian hữu hạn.
            Thread.sleep(40);
            System.out.println("Processed event " + eventId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor pool = createPool();

        try {
            // Đợt tải đầu: giới hạn worker và pending task.
            for (int id = 1; id <= 80; id++) {
                final int eventId = id;
                try {
                    pool.execute(() -> process(eventId));
                } catch (RejectedExecutionException rejected) {
                    // Không âm thầm bỏ dữ liệu: ghi nhận để upstream xử lý.
                    System.out.println("Rejected event " + eventId);
                }
            }

            // Giả lập điều chỉnh capacity sau khi quan sát tải.
            resize(pool, 3, 6);

            System.out.println("Workers active: " + pool.getActiveCount());
            System.out.println("Queue depth: " + pool.getQueue().size());
            System.out.println("Pool size: " + pool.getPoolSize());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Lưu thành `DynamicResourceDemo.java`, sau đó chạy `javac DynamicResourceDemo.java` và `java DynamicResourceDemo` (Java 17 trở lên).

**Các điểm cần quan sát:**

- Pool có 2 worker cốt lõi, tối đa 4 worker và queue chờ tối đa 32 task.
- Khi worker cốt lõi bận, task được đưa vào queue. Khi queue đầy, pool có thể tăng worker tới maximum; sau đó `AbortPolicy` ném `RejectedExecutionException`.
- Ứng dụng bắt lỗi rejection để có thể áp dụng admission control hoặc chuyển công việc sang durable queue. Ví dụ chỉ in thông báo để minh họa ranh giới quyết định; hệ thống thật phải bảo đảm event không bị mất nếu yêu cầu nghiệp vụ là lossless.
- `resize` tăng maximum trước khi tăng core, và giảm core trước khi hạ maximum để tránh cấu hình tạm thời không hợp lệ.
- `getActiveCount()`, `getQueue().size()` và `getPoolSize()` là các số liệu tức thời để quan sát, không phải phép đo chính xác tuyệt đối tại mọi thời điểm.

Ví dụ này điều chỉnh concurrency trong **một JVM**. Scale một dataflow phân tán còn phải di chuyển partition/state, cập nhật topology, phối hợp checkpoint và giữ ordering. Tăng số thread không tự tăng capacity của downstream.

## 14. Quy trình quản lý tài nguyên khi tải hoặc topology thay đổi

Một quy trình vận hành có thể áp dụng:

1. **Đo baseline:** throughput, latency, queue age/depth, state bytes, CPU, memory, connection và lỗi theo node.
2. **Tìm bottleneck:** xác định node/edge gây backlog; không scale toàn pipeline chỉ dựa trên CPU tổng.
3. **Ước lượng giới hạn:** tính capacity theo worker, byte, queue, state, connection và downstream quota.
4. **Chọn hành động:** backpressure, thêm worker, repartition, tăng batch, tối ưu node, spill hoặc load shedding.
5. **Kiểm tra topology:** xác nhận nhánh mới có schema, capacity, lifecycle và giới hạn fan-out.
6. **Scale out có kiểm soát:** tăng dần, chuyển state/partition khi cần và quan sát kết quả.
7. **Scale in an toàn:** drain task, checkpoint, bàn giao state và giải phóng resource.
8. **Kiểm tra phục hồi:** thử restart, retry, node failure và replay để bảo đảm không mất hoặc lặp side effect ngoài hợp đồng.
9. **Điều chỉnh ngưỡng:** dùng dữ liệu vận hành để cập nhật min/max, cooldown, quota và cảnh báo.

Mỗi thay đổi nên có tiêu chí thành công: queue age giảm, throughput tăng, P99 latency đạt SLA, state không tăng ngoài ngân sách và error/rejection không tăng bất thường.

## 15. Bài tập vận dụng

Một pipeline nhận ba loại sự kiện:

- `OrderCreated`: 800 event/giây.
- `PaymentConfirmed`: 400 event/giây.
- `Telemetry`: 1.800 event/giây.

Node `Enrich` có thể xử lý 1.500 event/giây. Node `DatabaseSink` chỉ ghi được 1.000 event/giây. Mỗi event trung bình 1 KiB payload. Queue trước sink có capacity 5.000 event. Hệ thống không được mất `OrderCreated` và `PaymentConfirmed`; telemetry có thể lấy mẫu.

**Câu hỏi:**

1. Tổng tốc độ vào Enrich là bao nhiêu? Enrich có đủ capacity theo số liệu trung bình không?
2. Với Enrich xử lý tối đa 1.500 event/giây, queue trước sink nhận tối đa bao nhiêu event/giây? Backlog tại queue đó tăng bao nhiêu mỗi giây?
3. Queue 5.000 event trước sink đang rỗng sẽ đầy sau khoảng bao lâu nếu Enrich chạy đủ công suất và tốc độ ổn định? Queue phía trước Enrich có vấn đề gì?
4. Payload trong queue lúc đầy chiếm khoảng bao nhiêu MiB, chưa tính overhead?
5. Nên áp dụng chính sách nào cho telemetry và hai loại sự kiện nghiệp vụ?
6. Nếu scale out Enrich lên gấp đôi nhưng DatabaseSink vẫn chỉ xử lý 1.000 event/giây, bottleneck nằm ở đâu?
7. Khi scale in một worker có state theo `orderId`, cần làm gì trước khi dừng worker?

**Đáp án gợi ý:**

1. Tổng vào Enrich là 800 + 400 + 1.800 = 3.000 event/giây; cao hơn capacity 1.500 event/giây khoảng 1.500 event/giây.
2. Enrich chỉ chuyển được tối đa 1.500 event/giây; sink xử lý 1.000 event/giây nên queue trước sink tăng khoảng 1.500 - 1.000 = 500 event/giây.
3. Queue trước sink đầy sau khoảng 5.000 / 500 = 10 giây. Đồng thời, nguồn đưa 3.000 event/giây nhưng Enrich chỉ xử lý 1.500, nên backlog phía trước Enrich tăng khoảng 1.500 event/giây nếu không có backpressure hoặc durable buffering. Cần điều tiết nguồn hoặc lưu bền vững phần dữ liệu chờ.
4. 5.000 × 1 KiB = 5.000 KiB ≈ 4,88 MiB payload, chưa tính object/queue overhead.
5. Telemetry có thể sampling/coalescing theo hợp đồng; OrderCreated và PaymentConfirmed cần backpressure, durable queue hoặc cơ chế retry lossless.
6. DatabaseSink vẫn là bottleneck nếu output Enrich vượt 1.000 event/giây; cần tối ưu/tăng năng lực sink hoặc điều tiết upstream.
7. Ngừng cấp partition mới, drain task, checkpoint state theo orderId, bàn giao partition/state và offset cho worker khác, xác nhận owner mới sẵn sàng rồi mới giải phóng worker.

### Ghi nhớ

**Quản lý tài nguyên động phải bao phủ cả node, cạnh và state.** Đo tốc độ đến/ra, queue age, in-flight, state bytes và latency để tìm đúng bottleneck; đặt giới hạn cho worker, queue, batch, connection và fan-out; dùng backpressure hoặc admission control để giữ tải trong khả năng phục vụ. Khi scale out/in hoặc thay topology, phải phối hợp checkpoint, partition ownership, state migration và drain để giữ đúng thứ tự, không mất dữ liệu và không lặp side effect ngoài hợp đồng.
