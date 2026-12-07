# Giới hạn hàng đợi, trạng thái và lượng dữ liệu đang xử lý

## Mục tiêu bài học

Trong **Dataflow Programming**, mỗi edge có thể giữ dữ liệu chờ consumer, mỗi operator có thể giữ state qua nhiều event, và mỗi asynchronous operation có thể giữ một hoặc nhiều record đang in-flight. Nếu không đặt giới hạn rõ ràng, một pipeline có thể tăng memory, disk, connection và thread usage cho tới khi process hoặc cluster mất ổn định.

Một queue có dung lượng lớn chỉ trì hoãn thời điểm quá tải nếu producer dài hạn nhanh hơn consumer. Một state store không có TTL hoặc retention có thể tăng theo số key và thời gian chạy. Một fan-out tạo nhiều future hoặc request đồng thời có thể nhân số record in-flight lên nhiều lần. Bài học này hướng dẫn thiết kế budget cho ba nhóm tài nguyên đó.

Sau bài học, người học có thể:

- Phân biệt queue capacity, state size và in-flight work.
- Đặt giới hạn theo số phần tử và số byte.
- Ước lượng backlog, thời gian đầy queue và memory budget.
- Dùng Little's Law để liên hệ throughput, latency và số công việc đang tồn tại.
- Giới hạn concurrency, fan-out, batch size và retry backlog.
- Thiết kế backpressure, admission control, spill và overflow policy.
- Quản lý state theo key/window bằng TTL, retention, compaction và checkpoint.
- Tránh memory leak do queue không giới hạn, reference giữ lâu hoặc task không hoàn tất.
- Kiểm thử tải, overload, cancellation, recovery và resource cleanup.
- Theo dõi queue age, in-flight count, state size và resource saturation.

## 1. Ba nhóm dữ liệu cần giới hạn

Một pipeline thường giữ dữ liệu ở ba nơi:

~~~mermaid
flowchart LR
    S["Source"] --> Q[("Queue / edge buffer")]
    Q --> O["Operator"]
    O --> I[("In-flight async work")]
    I --> X["External service"]
    O --> ST[("Operator state")]
    X --> D["Sink"]
~~~

| Nhóm | Dữ liệu được giữ | Nguyên nhân tăng |
|---|---|---|
| Queue/buffer | Record chờ consumer | Producer nhanh hơn consumer, downstream chậm |
| State | Aggregate, window, cache, join state | Nhiều key, window dài, TTL thiếu |
| In-flight | Future, request, callback, payload đang xử lý | Concurrency quá cao, timeout lâu, task bị treo |

Các nhóm này có thể cùng giữ reference tới một payload. Một record 1 MB có thể nằm trong broker client buffer, queue nội bộ, future closure, retry queue và state cache cùng lúc. Vì vậy, không thể lấy kích thước payload nhân với queue depth rồi coi đó là toàn bộ memory cost nếu không tính các bản sao/reference và overhead.

### Phân biệt số phần tử và dung lượng byte

Giới hạn 10.000 record không đủ nếu record có kích thước không đồng đều. 10.000 record 1 KB khác rất xa 10.000 record 2 MB.

Một queue nên có contract gồm:

- Capacity theo số phần tử.
- Capacity theo byte ước lượng hoặc byte thực.
- Maximum size của một record.
- Policy khi chạm ngưỡng.
- Metric cho queue depth, byte usage và oldest record age.

Giới hạn byte bảo vệ memory/disk; giới hạn phần tử bảo vệ metadata, object overhead và chi phí scheduling.

## 2. Tính budget bộ nhớ cho pipeline

Hãy chia memory budget theo process/worker thay vì chỉ đặt một con số tổng.

Ví dụ một worker có 2 GiB heap khả dụng cho workload:

| Thành phần | Budget minh họa |
|---|---:|
| Runtime, framework và object nền | 400 MiB |
| Queue giữa các stage | 500 MiB |
| In-flight request/payload | 300 MiB |
| Operator state/cache | 400 MiB |
| Serialization và temporary buffers | 150 MiB |
| Headroom cho burst/GC | 298 MiB |
| **Tổng** | **2 GiB** |

Đây là budget minh họa, không phải cấu hình mặc định. Cần đo heap, direct memory, native memory, container limit và overhead thực tế.

### Ước lượng queue memory

Một ước lượng ban đầu:

\[
M_{queue} \approx N \times (S_{payload} + S_{overhead})
\]

Trong đó:

- N là số record đang nằm trong queue.
- S_payload là kích thước payload trung bình hoặc percentile phù hợp.
- S_overhead gồm object header, reference, node/entry, metadata và alignment.

Với queue chứa 5.000 record, payload trung bình 64 KiB và overhead giả định 1 KiB:

\[
M_{queue} \approx 5.000 \times 65\,KiB \approx 317.4\,MiB
\]

Nếu queue giữ byte array, wrapper, header và bản sao serialized, memory thực tế có thể cao hơn đáng kể. Dùng heap histogram, allocation profiling và queue metrics để xác minh.

### Maximum record size

Một record cực lớn có thể chiếm phần lớn budget dù queue depth thấp. Hãy xác định:

- Maximum payload size được phép.
- Giới hạn decompressed size nếu nhận dữ liệu nén.
- Giới hạn số field/nesting depth cho JSON hoặc object graph.
- Giới hạn batch size và số record mỗi message.
- Policy reject/quarantine cho record vượt giới hạn.

Không giải nén dữ liệu không tin cậy vào memory mà không giới hạn kích thước sau giải nén.

## 3. Backlog và thời gian queue đầy

Khi tốc độ input lớn hơn output, backlog tăng theo chênh lệch tốc độ.

Giả sử:

- Producer phát 15.000 record/giây.
- Consumer xử lý 11.000 record/giây.
- Queue còn capacity 80.000 record.

Backlog tăng:

\[
15.000 - 11.000 = 4.000 \text{ record/giây}
\]

Thời gian để queue đầy nếu tốc độ chênh lệch giữ nguyên:

\[
80.000 / 4.000 = 20 \text{ giây}
\]

Queue lớn giúp hấp thụ burst trong khoảng thời gian ngắn. Nếu overload kéo dài, cần giảm tốc producer, tăng consumer capacity, mở rộng partition hoặc spill sang storage có budget riêng.

### Queue depth không cho biết toàn bộ độ trễ

Queue có 100 record nhưng mỗi record đã chờ 5 phút có thể nghiêm trọng hơn queue có 10.000 record mới vào trong vài mili giây. Theo dõi:

- Queue depth.
- Queue bytes.
- Oldest record age.
- Enqueue/dequeue rate.
- Producer blocked time.
- Consumer processing latency.
- Số lần queue chạm high-watermark.

### High/low watermark

Có thể dùng hai ngưỡng:

- High watermark: bắt đầu pause producer hoặc giảm demand.
- Low watermark: cho phép producer resume.

Hai ngưỡng khác nhau tránh trạng thái pause/resume liên tục khi queue dao động quanh một ngưỡng duy nhất.

## 4. Little's Law và in-flight work

Trong hệ thống ổn định:

\[
L = \lambda W
\]

- L: số công việc trung bình đang ở trong hệ thống.
- λ: throughput trung bình, đơn vị công việc/giây.
- W: thời gian trung bình một công việc ở trong hệ thống, đơn vị giây.

Ví dụ một stage xử lý 2.000 request/giây, latency trung bình 0,15 giây:

\[
L = 2.000 \times 0,15 = 300
\]

Stage cần khoảng 300 request in-flight trung bình để duy trì throughput đó. Đây không phải concurrency limit an toàn; cần thêm headroom, phân phối latency và quota của dependency.

### In-flight memory

Nếu mỗi request giữ trung bình 256 KiB payload/response/context, 300 request tương đương khoảng 75 MiB payload thô. Thực tế còn có future, callback, network buffer và object graph.

### Concurrency limit

Đặt semaphore/bulkhead hoặc giới hạn số request đồng thời. Không để source tạo hàng triệu future chỉ vì executor có queue không giới hạn.

### Timeout và task bị treo

Một request timeout ở client không bảo đảm remote operation đã dừng. Cần:

- Deadline tổng truyền qua các stage.
- Timeout riêng cho connection và response.
- Cancellation propagation nếu thư viện hỗ trợ.
- Giới hạn số operation không hoàn tất.
- Cleanup callback/resource khi timeout.
- Idempotency/reconciliation cho side effect có kết quả không rõ.

## 5. Admission control và backpressure

Admission control quyết định có nhận thêm công việc hay không trước khi tạo backlog vượt budget.

| Cơ chế | Hành vi | Phù hợp khi |
|---|---|---|
| Demand propagation | Downstream yêu cầu thêm khi sẵn sàng | Reactive Streams |
| Bounded queue | Chặn hoặc từ chối khi đầy | Producer có thể chờ |
| Semaphore/bulkhead | Giới hạn operation in-flight | External API, DB connection |
| Pause/resume source | Tạm ngừng nhận dữ liệu | Broker/consumer hỗ trợ flow control |
| Rate limit | Giới hạn tốc độ theo thời gian | Quota API hoặc tenant |
| Spill to disk | Đẩy backlog ra storage | Có storage budget và durability contract |
| Reject/DLQ | Từ chối hoặc bàn giao theo policy | Không thể nhận thêm hoặc record không hợp lệ |

### Backpressure end-to-end

~~~mermaid
flowchart LR
    S["Source"] --> Q1[("Bounded queue")]
    Q1 --> T["Transform"]
    T --> Q2[("Bounded queue")]
    Q2 --> X["Slow sink"]
    X -. "capacity signal" .-> Q2
    Q2 -. "pause / demand" .-> T
    T -. "pause / demand" .-> Q1
    Q1 -. "pause / demand" .-> S
~~~

Backpressure chỉ có hiệu quả khi tín hiệu được truyền ngược tới nơi có thể giảm input. Nếu một stage tiếp tục đẩy vào unbounded queue, áp lực chỉ bị dồn sang một vị trí khác.

### Drop có phải backpressure?

Drop là overflow policy, không phải bảo đảm producer được điều tiết. Chỉ dùng khi mất record được chấp nhận theo nghiệp vụ. Nếu cần giữ mọi event, chọn pause, block, durable queue hoặc reject có retry.

### Fairness giữa tenant

Một tenant phát lượng dữ liệu lớn có thể chiếm hết queue/concurrency. Cân nhắc:

- Queue hoặc quota theo tenant.
- Weighted fair scheduling.
- Per-tenant rate limit.
- Maximum in-flight per tenant.
- Giới hạn payload và batch size.

Không dùng tenant ID làm metric label nếu cardinality không được kiểm soát; có thể dùng top-N hoặc aggregation theo nhóm.

## 6. Giới hạn fan-out, batch và retry

### Fan-out multiplier

~~~mermaid
flowchart TD
    E["One input event"] --> A["Inventory request"]
    E --> B["Pricing request"]
    E --> C["Fraud request"]
    E --> D["Notification request"]
~~~

Một event tạo bốn request; nếu 5.000 event cùng lúc, có thể có 20.000 request in-flight. Tính concurrency theo số nhánh và số stage, không chỉ số event đầu vào.

### Batch size

Batch lớn giảm overhead per-record nhưng tăng memory cho batch, latency chờ đủ batch, kích thước retry khi một phần batch lỗi và chi phí serialization/network. Giới hạn cả max records, max bytes và max wait time cho batch.

### Retry backlog

Retry có thể làm tăng tải đúng lúc dependency đang quá tải. Cần:

- Retry budget theo operation/tenant.
- Exponential backoff và jitter.
- Maximum retry age.
- Separate retry queue hoặc delayed delivery.
- Dead-letter sau khi hết budget.
- Giới hạn số retry đang chờ và số retry in-flight.

Không đặt retry vô hạn trong memory. Retry queue cần capacity và retention riêng; record hết hạn phải được xử lý theo policy có thể quan sát.

### Circuit breaker và bulkhead

Circuit breaker tạm ngăn request khi dependency lỗi liên tục. Bulkhead giới hạn tài nguyên của một nhóm operation để lỗi ở nhóm đó không chiếm hết pool chung. Cả hai bổ sung cho timeout và retry, không thay thế chúng.

## 7. Quản lý operator state

Stateful operator có thể giữ dữ liệu qua nhiều record:

- Counter/accumulator theo key.
- Window aggregate.
- Stream join buffer.
- Deduplication store.
- Cache lookup.
- Session state.

### State growth

State có thể tăng theo số key khác nhau, kích thước state mỗi key, số window còn mở, allowed lateness, TTL/retention và tốc độ key mới xuất hiện.

Ví dụ mỗi key giữ 2 KiB state và có 2 triệu key đang hoạt động:

\[
2.000.000 \times 2\,KiB \approx 3.8\,GiB
\]

Con số này chưa gồm index, serialization, checkpoint overhead và compaction. State budget cần được tính theo key count và byte size.

### TTL và retention

TTL giới hạn thời gian state được giữ sau lần cập nhật cuối hoặc theo semantics runtime. Cần làm rõ:

- TTL bắt đầu từ lúc tạo hay lần truy cập/cập nhật cuối?
- Cleanup diễn ra eager hay lazy?
- Expired state có được xóa ngay hay chỉ khi compaction?
- Late event có được phép khôi phục state không?
- TTL có ảnh hưởng correctness/deduplication window không?

TTL quá ngắn có thể làm mất state cần cho late event hoặc replay. TTL quá dài làm state và checkpoint tăng.

### Window state

Window dài hoặc allowed lateness lớn làm nhiều window tồn tại đồng thời. Cần xác định window type (tumbling/sliding/session), window size/slide, watermark strategy, allowed lateness, trigger và cleanup policy.

### Join state

Stream join có thể giữ record từ một phía để chờ record tương ứng từ phía kia. Cần bounded time range, watermark, TTL và maximum state size. Nếu key không match hoặc stream bị lệch tốc độ, join buffer có thể tăng lâu dài.

## 8. Checkpoint, snapshot và spill storage

Checkpoint bảo vệ state khỏi process/worker failure nhưng bản thân checkpoint cũng tiêu thụ CPU để snapshot/serialize, memory tạm thời, disk/network bandwidth, storage capacity và thời gian alignment.

### Budget checkpoint

Theo dõi:

- State bytes trước và sau checkpoint.
- Checkpoint duration và size.
- Upload throughput.
- Failed/expired checkpoint.
- Restore duration.
- Số checkpoint được giữ.

Checkpoint quá thường xuyên tăng overhead; checkpoint quá thưa làm tăng lượng công việc phải replay và thời gian recovery. Chọn interval dựa trên RPO/RTO và tải thực tế.

### Spill to disk

Spill giúp giải phóng heap bằng cách ghi dữ liệu tạm ra disk. Nó không làm dung lượng vô hạn:

- Đặt quota cho spill directory.
- Theo dõi disk utilization và I/O latency.
- Có cleanup sau success/cancel/failure.
- Bảo vệ khỏi disk full.
- Phân biệt temporary spill với durable queue.

Nếu spill là dữ liệu tạm, crash có thể làm mất và cần recompute. Nếu dùng như durable handoff, phải có commit, recovery và retention semantics rõ.

## 9. Resource ownership và cleanup

| Resource | Owner thường gặp | Cleanup |
|---|---|---|
| Executor/thread pool | Application/runtime | Shutdown và await termination |
| DB connection | Connection pool | Return connection trong finally/try-with-resources |
| HTTP response/body | Request handler/client | Consume hoặc close body |
| Queue entry | Producer/consumer stage | Remove/ack sau khi settle |
| Timer/scheduled task | Operator/job | Cancel khi stop/rebalance |
| State handle | State backend/operator | Close snapshot/iterator/handle |
| Temporary file | Stage/job | Delete khi complete/cancel/failure |
| Trace/log scope | Callback/thread | Close/restore trong finally |

### Cancellation cleanup

Cancel future không bảo đảm operation bên ngoài dừng. Cleanup phải:

- Hủy timer và request nếu client hỗ trợ.
- Đóng stream/response body.
- Giải phóng permit/semaphore đúng một lần.
- Xóa reference tới payload lớn.
- Đưa record về trạng thái retry/replay nếu chưa settle.
- Không ACK khi durable outcome chưa rõ.

### Tránh reference retention

Một callback đăng ký lâu dài có thể giữ closure chứa payload, request context hoặc object lớn. Hãy kiểm tra listener/subscription có được unregister, future có giải phóng closure, cache có maximum size/TTL, static collection có giữ event và retry metadata có giữ payload lớn không cần thiết.

## 10. Java 17: giới hạn số request in-flight bằng Semaphore

Ví dụ sau giới hạn tối đa số lời gọi đồng thời tới dependency. Permit được trả lại trong finally kể cả khi request lỗi.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedRemoteStage {
    private final Semaphore permits;
    private final Executor executor;

    BoundedRemoteStage(int maxInFlight, Executor executor) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
        this.executor = executor;
    }

    CompletableFuture<String> call(String eventId) {
        return CompletableFuture.supplyAsync(() -> {
            boolean acquired = false;
            try {
                acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
                if (!acquired) {
                    throw new IllegalStateException("Remote stage is saturated");
                }
                return invokeRemote(eventId);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting", error);
            } finally {
                if (acquired) {
                    permits.release();
                }
            }
        }, executor);
    }

    private String invokeRemote(String eventId) {
        return "accepted:" + eventId;
    }
}
~~~

Semaphore giới hạn phần thân operation sau khi permit được cấp. Tuy nhiên, nếu gọi call() hàng triệu lần, vẫn có thể tạo hàng triệu CompletableFuture đang chờ trong executor queue. Vì vậy, cần bounded executor queue hoặc admission control trước khi tạo task, kết hợp với semaphore.

Không giữ permit chỉ để chờ một operation remote có thể treo vô hạn. Dùng timeout/deadline ở client, và bảo đảm permit được release khi operation thực sự kết thúc hoặc cancellation đã giải phóng resource theo contract.

## 11. Java 17: bounded ThreadPoolExecutor

Executor có bounded queue giúp giới hạn số task chờ. Khi queue đầy, rejection policy phải được xử lý như một phần của flow control.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(() -> processRecord(record));
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    // Pause source, retry admission hoặc route theo overload policy.
    recordAdmissionRejection(rejected);
}
~~~

`AbortPolicy` làm việc submit thất bại rõ ràng khi queue đầy. `CallerRunsPolicy` có thể tạo backpressure bằng cách chạy task trên caller, nhưng cần thận trọng nếu caller là event loop hoặc thread nhạy latency. Không dùng `DiscardPolicy` nếu record không được phép mất.

Khi shutdown, ngừng nhận task mới, drain hoặc cancel task đang chờ theo policy, rồi chờ worker kết thúc trong deadline.

## 12. Java 17: kiểm thử queue và concurrency budget

Một test có thể xác minh executor từ chối task vượt capacity bằng CountDownLatch để giữ worker bận:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedExecutorTest {
    @Test
    void rejectsWhenWorkerAndQueueAreFull() throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.AbortPolicy()
        );
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));
            executor.execute(() -> {});

            assertThrows(
                RejectedExecutionException.class,
                () -> executor.execute(() -> {})
            );
        } finally {
            release.countDown();
            executor.shutdown();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
~~~

Test giữ worker bận, lấp đầy queue một phần tử rồi xác minh task tiếp theo bị reject. Đây là test cho admission behavior của executor; cần integration/load test để kiểm tra source thực sự pause hoặc retry khi bị reject.

## 13. Resource isolation và fairness

Một pipeline dùng chung executor hoặc connection pool có thể để stage/tenant này chiếm hết tài nguyên của stage/tenant khác.

### Bulkhead theo stage

- Tách pool cho CPU-bound và blocking I/O.
- Giới hạn concurrent request theo dependency.
- Không dùng chung queue không giới hạn cho mọi stage.
- Đặt deadline để task không giữ slot quá lâu.
- Theo dõi rejection và queue age theo stage.

### Fairness theo tenant

Nếu một tenant tạo burst lớn:

- Giới hạn queue bytes/records theo tenant.
- Rate limit theo tenant.
- Dùng weighted fair queue nếu yêu cầu fairness.
- Giới hạn số operation in-flight trên từng tenant.
- Đảm bảo một tenant không chiếm hết connection pool.

### Resource budget theo graph

| Stage | Max queue records/bytes | Max in-flight | State budget | Overload policy |
|---|---:|---:|---:|---|
| Source | 2.000 / 64 MiB | 500 | 0 | Pause/poll slower |
| Transform | 5.000 / 128 MiB | 200 | 0 | Bounded queue |
| Join | 10.000 / 256 MiB | 100 | 1 GiB | TTL + spill |
| External sink | 1.000 / 32 MiB | 50 | 0 | Reject/retry/backoff |

Đây là số liệu giả định để minh họa cách lập budget. Capacity thật phải dựa trên payload size, throughput, latency, heap/container limit và quota của dependency.

## 14. Bảo vệ tài nguyên trước dữ liệu không tin cậy

Resource exhaustion có thể đến từ bug, traffic burst hoặc input cố tình gây tốn tài nguyên.

### Giới hạn input

- Maximum message size.
- Maximum decompressed size.
- Maximum collection length.
- Maximum nesting depth.
- Maximum string length.
- Schema validation trước khi tạo object graph lớn.

### Giới hạn computation

- Deadline cho mỗi event và toàn workflow.
- Maximum fan-out count.
- Maximum join candidates per key.
- Maximum regex/parse complexity nếu nhận expression không tin cậy.
- CPU quota hoặc worker pool riêng cho tác vụ nặng.

### Giới hạn state và cache

- Maximum entries/bytes.
- TTL và eviction policy.
- Per-tenant quota.
- Maximum cardinality của key.
- Giới hạn cache miss/concurrent refresh.

### Giới hạn external resources

- Connection pool size.
- HTTP concurrent request.
- File descriptor và temporary file quota.
- Database query timeout.
- Broker producer buffer và pending publish count.

Không dựa vào heap limit làm biện pháp duy nhất. Khi heap cạn, process có thể dừng trước khi có cơ hội xử lý graceful overload.

## 15. Kiểm thử overload và resource lifecycle

### Load test

- Tăng input rate theo từng bậc.
- Đo throughput, latency, queue depth và oldest age.
- Xác định điểm queue bắt đầu tăng liên tục.
- Xác định khi nào admission control kích hoạt.
- Kiểm tra latency/error sau khi giảm tải.

### Soak test

Chạy workload ổn định trong thời gian dài để phát hiện state tăng không giới hạn, cache không eviction, subscription/listener bị giữ lại, connection không được trả về pool, temporary file không được xóa và retry record tồn đọng.

### Fault/overload test

- Làm sink chậm hơn source.
- Làm broker mất kết nối.
- Làm state backend chậm.
- Tăng kích thước record.
- Tạo hot key.
- Hết disk spill quota.
- Làm executor queue đầy.
- Cancel workflow khi có task in-flight.

### Recovery test

Sau khi overload kết thúc:

- Queue có giảm về mức bình thường không?
- Retry backlog có drain được không?
- State/checkpoint có phục hồi đúng không?
- Executor/connection pool có trả lại capacity không?
- Có record bị drop ngoài policy không?
- Có duplicate side effect do replay không?

## 16. Metrics và cảnh báo tài nguyên

| Metric | Dùng để phát hiện |
|---|---|
| queue_depth | Backlog theo số phần tử |
| queue_bytes | Memory/storage pressure theo byte |
| oldest_record_age | Record bị chờ quá lâu |
| enqueue_rate / dequeue_rate | Producer-consumer imbalance |
| in_flight | Số operation đang chạy |
| executor_active_threads | Worker utilization |
| executor_queue_remaining | Capacity còn lại |
| executor_rejected_total | Admission bị từ chối |
| state_size_bytes | State growth |
| active_keys | Cardinality/state key growth |
| checkpoint_bytes / duration | Snapshot overhead |
| spill_bytes / disk_free | Disk pressure |
| connection_pool_pending | Chờ connection |
| retry_queue_depth | Retry backlog |
| cancellation_total | Work bị hủy |

### Cảnh báo theo xu hướng

Đừng chỉ alert khi queue đạt 100%. Cân nhắc queue utilization trên ngưỡng trong một khoảng thời gian, oldest record age vượt SLA, enqueue rate liên tục cao hơn dequeue rate, state growth tăng đều qua nhiều checkpoint, executor rejection tăng, disk free giảm dưới safety threshold hoặc in-flight operation vượt budget.

### Cardinality

Không tạo metric label theo event ID, customer ID hoặc request ID. Dùng dimension bounded như stage, result, dependency class và tenant tier; ID cụ thể nằm trong trace/log có kiểm soát.

## 17. Những lỗi quản lý tài nguyên thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Unbounded queue | Heap tăng tới OOM | Bounded queue và admission control |
| Chỉ giới hạn record count | Record lớn vẫn làm cạn memory | Giới hạn bytes và max record size |
| Tạo future không giới hạn | Nhiều task/closure giữ payload | Bounded executor và semaphore |
| Fan-out không giới hạn | Số request tăng theo hệ số nhánh | Max fan-out và concurrency budget |
| Retry vô hạn | Backlog và tải dependency tăng | Retry budget, deadline, DLQ |
| State không có TTL | State/checkpoint tăng mãi | TTL, retention, cleanup |
| Join không giới hạn time range | Buffer giữ record không match | Watermark, time bound và eviction |
| Spill không có quota | Disk full | Disk budget và cleanup |
| Không release permit | Concurrency tụt dần | try/finally và lifecycle test |
| Cancel nhưng giữ reference | Memory không được giải phóng | Unregister/clear closure/resource |
| Dùng chung pool cho mọi stage | Một stage làm nghẽn toàn graph | Bulkhead và pool isolation |
| Chỉ theo dõi queue depth | Bỏ sót queue age/byte pressure | Metrics theo byte và thời gian chờ |

## 18. Bài tập vận dụng

### Bài 1 — Queue memory budget

Một queue giữ 8.000 record, payload trung bình 48 KiB và overhead 2 KiB. Ước lượng memory thô. Nêu các yếu tố khiến memory thực tế cao hơn.

### Bài 2 — Queue saturation

Source phát 18.000 record/giây, sink xử lý 12.000 record/giây, queue còn 90.000 record capacity. Tính thời gian queue đầy và đề xuất admission policy.

### Bài 3 — Little's Law

Một stage xử lý 3.000 event/giây với latency trung bình 80 ms. Ước lượng in-flight trung bình. Đề xuất cách chọn concurrency limit có headroom.

### Bài 4 — Fan-out

Mỗi event tạo 6 request. Source nhận 2.000 event/giây. Tính tốc độ request tối đa trước khi tính retry. Đề xuất bulkhead cho từng dependency.

### Bài 5 — State growth

Một keyed operator giữ 3 KiB/key và có 1,5 triệu active key. Ước lượng state thô và đề xuất TTL/eviction/partition strategy.

### Bài 6 — Retry backlog

Dependency lỗi trong 3 phút và 30.000 event được retry. Thiết kế retry budget, delayed queue, jitter và DLQ để tránh retry storm khi dependency phục hồi.

### Bài 7 — Executor saturation

Một executor có 4 worker và queue 100 task. Mô tả cách test khi task thứ 105 được submit và policy cần áp dụng cho source.

### Bài 8 — Resource leak

Một flow bị cancel nhưng memory không giảm. Liệt kê reference, subscription, future, timer, response body và temporary resource cần kiểm tra.

### Checklist giới hạn queue, state và in-flight data

- Mỗi queue có giới hạn cả records và bytes chưa?
- Maximum record/decompressed size đã được đặt chưa?
- Memory budget có tính object overhead, copies và temporary buffers chưa?
- Enqueue/dequeue rate, queue age và high/low watermark có được theo dõi không?
- Producer có nhận backpressure hoặc admission rejection không?
- In-flight work có giới hạn theo stage và dependency không?
- Fan-out, batch và retry có maximum size/concurrency/age không?
- State có budget theo key, byte, window và TTL không?
- Join có time bound, watermark và eviction policy không?
- Checkpoint/spill có storage quota, retention và cleanup không?
- Cancel/timeout có giải phóng permit, connection, timer và reference không?
- Resource pool có bulkhead/fairness giữa tenant/stage không?
- Input không tin cậy có giới hạn kích thước và computation không?
- Load/soak/fault test có xác minh recovery và không mất dữ liệu không?
- Metrics/alerts có theo dõi queue bytes, oldest age, state size và rejection không?

Giới hạn tài nguyên trong dataflow cần bao phủ toàn bộ vòng đời của dữ liệu: từ lúc source nhận record, qua queue, operator state và asynchronous request, tới khi sink xác nhận hoặc record được bàn giao lỗi. Bounded queue, admission control, concurrency limit, state TTL và cleanup phải phối hợp với nhau. Khi budget được đo bằng record, byte, thời gian và số operation in-flight, pipeline có thể hấp thụ burst có kiểm soát, phản ứng rõ ràng khi quá tải và phục hồi mà không làm mất dữ liệu.
