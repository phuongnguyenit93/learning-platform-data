# Xây dựng pipeline streaming có bounded buffer và backpressure

Pipeline streaming thường nhận dữ liệu nhanh từ file, socket, message broker hoặc một API rồi chuyển qua các bước parse, validate, transform và ghi kết quả. Nếu producer tạo dữ liệu nhanh hơn consumer xử lý, dữ liệu chờ sẽ tích lũy trong bộ nhớ. Một queue không giới hạn có thể khiến heap tăng đến khi GC hoạt động liên tục hoặc tiến trình hết bộ nhớ. Một queue có giới hạn nhưng không có chính sách khi đầy có thể làm mất dữ liệu, block nhầm event loop hoặc khiến shutdown không hoàn tất.

Trong bài thực hành này, chúng ta xây dựng pipeline có buffer giới hạn, điều tiết producer khi consumer chậm, theo dõi queue và thời gian chờ, đồng thời xử lý lỗi và dừng pipeline có kiểm soát. Pipeline được thiết kế cho quản lý tài nguyên runtime: số phần tử, kích thước dữ liệu, số worker, thời gian chờ và vòng đời tài nguyên đều có giới hạn.

Sau bài học, người học có thể:

- Chia một luồng xử lý thành producer, bounded buffer và consumer.
- Chọn giới hạn theo số phần tử và kích thước byte để kiểm soát memory budget.
- Áp dụng backpressure khi tốc độ đầu vào vượt khả năng xử lý.
- Chọn chính sách khi buffer đầy phù hợp với yêu cầu mất dữ liệu, độ trễ và độ tin cậy.
- Xử lý cancellation, lỗi producer/consumer, drain và graceful shutdown.
- Đo throughput, queue depth, wait time, memory và độ trễ để kiểm chứng pipeline.

## 1. Bài toán và yêu cầu thực hành

Giả sử một dịch vụ đọc các bản ghi từ nguồn đầu vào, giải mã và chuẩn hóa dữ liệu, sau đó ghi vào một sink. Nguồn có thể phát 20.000 bản ghi/giây trong khi sink chỉ ghi được 8.000 bản ghi/giây trong một khoảng thời gian. Nếu pipeline giữ tất cả bản ghi chờ trong một danh sách hoặc queue không giới hạn, backlog tăng khoảng 12.000 bản ghi mỗi giây. Khi payload trung bình 4 KiB, lượng dữ liệu chờ có thể tăng xấp xỉ 48 MiB mỗi giây, chưa tính object header, bản sao dữ liệu và overhead của collection.

Mục tiêu của bài thực hành:

1. Buffer có capacity hữu hạn và không thể tự tăng kích thước.
2. Kích thước mỗi chunk có giới hạn để capacity theo số phần tử chuyển thành một memory bound có thể ước lượng.
3. Khi buffer đầy, producer phải chậm lại hoặc nguồn upstream phải giảm phát dữ liệu.
4. Consumer xử lý theo luồng, không gom toàn bộ input vào heap.
5. Lỗi ở một phía phải dừng phía còn lại và giữ nguyên nguyên nhân gốc.
6. Shutdown có deadline, dừng nhận dữ liệu mới, drain phần dữ liệu đã nhận theo policy và giải phóng tài nguyên.
7. Có metric để xác nhận buffer không vượt giới hạn và backpressure thực sự được kích hoạt.

Pipeline mẫu dùng một producer và một consumer để làm rõ cơ chế. Khi mở rộng thành nhiều consumer, cần bổ sung chính sách phân phối, thứ tự xử lý và tín hiệu kết thúc cho từng worker.

## 2. Kiến trúc producer – bounded buffer – consumer

```mermaid
flowchart LR
    S[Source: file / socket / broker] --> P[Producer: read and chunk]
    P -->|offer / wait when full| Q[(Bounded queue)]
    Q -->|poll| C[Consumer: transform and write]
    C --> D[Destination / sink]
    Q -. queue depth and wait time .-> M[Metrics]
    P -. cancellation and failure .-> X[Lifecycle coordinator]
    C -. cancellation and failure .-> X
    X -. stop / drain .-> P
    X -. stop / drain .-> C
```

Producer đọc dữ liệu thành chunk có kích thước giới hạn rồi đưa vào queue. Consumer lấy từng chunk, xử lý và ghi kết quả. Queue là ranh giới bộ nhớ giữa hai tốc độ xử lý. Khi queue còn chỗ, producer tiếp tục. Khi queue đầy, producer chờ cho đến khi consumer lấy bớt dữ liệu hoặc đến khi thao tác bị hủy.

Backpressure là tín hiệu truyền ngược từ phần downstream đang quá tải về upstream để giảm tốc độ phát dữ liệu. Với queue blocking, việc producer không thể enqueue là tín hiệu đơn giản nhất. Trong một hệ thống có nhiều tầng, tín hiệu này cần truyền tiếp tới nguồn: tạm dừng đọc socket, giảm số message được yêu cầu từ broker, giảm demand trong reactive stream hoặc giảm tốc độ pull từ API.

Nếu producer chỉ là một thread đọc file, block thread đó thường là lựa chọn hợp lý. Nếu producer chạy trên event loop dùng chung để phục vụ hàng nghìn kết nối, block event loop có thể làm nghẽn toàn bộ hệ thống. Khi đó cần pause/resume read, chuyển công việc sang worker có giới hạn hoặc dùng cơ chế demand bất đồng bộ.

## 3. Chọn giới hạn buffer theo memory budget

Giới hạn queue theo số phần tử là chưa đủ nếu mỗi phần tử có kích thước tùy ý. Một queue 1.000 phần tử có thể chỉ chiếm vài MiB khi payload nhỏ, nhưng có thể chiếm nhiều GiB khi payload lớn. Cần giới hạn cả capacity và kích thước chunk, hoặc dùng cơ chế budget theo byte.

Với một producer, một consumer, queue capacity `Q` và kích thước chunk tối đa `C`, phần payload do pipeline giữ có thể ước lượng:

\[
M_{payload} \leq (Q + 2) \times C
\]

Hai chunk cộng thêm là chunk producer đang tạo/đợi enqueue và chunk consumer đang xử lý. Công thức này chưa bao gồm object header, queue node, bản sao trong decoder, buffer của source/sink, TLS/native buffer và dữ liệu được thư viện downstream giữ lại. Hãy dành headroom cho các phần đó.

Ví dụ capacity 128 chunk và mỗi chunk tối đa 256 KiB:

\[
M_{payload} \leq 130 \times 256\ KiB = 32.5\ MiB
\]

Đây là giới hạn gần đúng cho payload đang nằm trong pipeline mẫu, không phải tổng memory của tiến trình. Nếu transform tạo thêm hai bản sao của mỗi chunk, memory thực tế có thể cao hơn đáng kể.

### 3.1. Cách ước lượng capacity ban đầu

Có thể bắt đầu từ thời gian buffer được phép hấp thụ một burst. Gọi `λ` là tốc độ đầu vào mục tiêu (item/s), `T` là khoảng thời gian muốn hấp thụ (s), `Q` là số item tối đa:

\[
Q \approx \lambda \times T
\]

Nếu muốn hấp thụ burst 200 ms ở 8.000 item/s, capacity ban đầu khoảng 1.600 item. Sau đó kiểm tra memory budget bằng kích thước item tối đa và overhead. Nếu kết quả vượt budget, phải giảm thời gian hấp thụ, giảm kích thước chunk, tăng tốc consumer hoặc điều tiết upstream sớm hơn.

Khi consumer có tốc độ xử lý trung bình `μ` thấp hơn tốc độ đầu vào `λ` trong thời gian dài, không có capacity hữu hạn nào giải quyết được mất cân bằng đó. Buffer chỉ hấp thụ burst ngắn. Hệ thống cần giảm offered load, tăng năng lực xử lý có giới hạn, từ chối công việc hoặc lưu backlog vào một hệ thống bền vững.

### 3.2. Các yếu tố phải tính vào budget

- Số producer và số consumer; mỗi worker có thể giữ ít nhất một item ngoài queue.
- Kích thước chunk trung bình, p95 và tối đa; dùng giới hạn tối đa để đảm bảo worst-case bound.
- Bản sao tạm thời khi parse, decompress, serialize hoặc mã hóa.
- Queue nội bộ của thư viện HTTP, broker, executor và database driver.
- Buffer direct/native, TLS, socket và memory mapping.
- Số pipeline chạy đồng thời trong một process và số replica trong toàn fleet.
- Headroom cho GC, request context, logging và các module runtime khác.

Nếu mỗi pipeline được cấp budget `B` và process có `N` pipeline đồng thời, tổng ngân sách cần kiểm tra ít nhất là `N × B` cộng với các thành phần dùng chung. Không cấu hình capacity chỉ dựa trên một pipeline chạy đơn lẻ.

## 4. Chọn chính sách khi buffer đầy

Khi queue đầy, hệ thống cần hành vi xác định. Không có một policy phù hợp với mọi loại dữ liệu.

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Block/wait | Producer chờ đến khi có chỗ | Dữ liệu cần giữ đầy đủ và upstream có thể bị điều tiết | Thread producer bị chiếm; có thể gây deadlock nếu block sai thread |
| Timed offer + retry | Chờ theo từng khoảng hữu hạn, kiểm tra cancellation/deadline | Cần backpressure nhưng vẫn muốn quan sát timeout và dừng được | Phải xử lý timeout tổng và retry đúng cách |
| Reject/fail fast | Từ chối item hoặc fail pipeline | Request đồng bộ có thể trả lỗi và caller có thể retry | Caller cần xử lý rejection; retry storm có thể làm tải tăng |
| Drop newest | Bỏ item mới đến khi đầy | Telemetry hoặc sample không quan trọng | Mất dữ liệu mới nhất; cần đếm và cảnh báo |
| Drop oldest | Bỏ item cũ để giữ dữ liệu mới | Dashboard hoặc trạng thái gần thời gian thực | Mất lịch sử; có thể phá thứ tự hoặc tính đầy đủ |
| Spill to disk/durable broker | Chuyển backlog sang lưu trữ bền vững | Cần giữ dữ liệu nhưng memory budget nhỏ | Thêm I/O, disk budget, retry và vòng đời dữ liệu |

Với giao dịch, thanh toán, audit hoặc message cần xử lý đủ, không được âm thầm drop. Block, reject hoặc durable spill thường phù hợp hơn, tùy khả năng điều tiết upstream và yêu cầu latency. Với metric lấy mẫu, drop có thể hợp lý nếu hệ thống đếm số mẫu bị bỏ và cảnh báo khi tỷ lệ vượt giới hạn.

Timed offer không có nghĩa là cứ timeout thì bỏ item. Nó cho phép producer kiểm tra cancellation, deadline và trạng thái pipeline. Nếu yêu cầu bảo toàn dữ liệu, producer phải tiếp tục chờ hoặc chuyển sang durable fallback theo policy đã định nghĩa.

## 5. Thực hành 1: Tạo pipeline có queue giới hạn

Ví dụ Java dưới đây dùng `ArrayBlockingQueue`, có capacity cố định, một producer và một consumer. Nguồn cung cấp các chunk theo kiểu lazy; sink xử lý từng chunk. Pipeline từ chối chunk lớn hơn giới hạn, dùng `offer` có timeout để producer chờ khi queue đầy và dùng tín hiệu kết thúc để consumer thoát bình thường.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class BoundedStreamingPipeline implements AutoCloseable {
    public interface Source {
        Iterable<byte[]> chunks() throws Exception;
    }

    public interface Sink {
        void write(byte[] chunk) throws Exception;
    }

    private static final class Envelope {
        final byte[] bytes;
        final boolean end;

        private Envelope(byte[] bytes, boolean end) {
            this.bytes = bytes;
            this.end = end;
        }

        static Envelope data(byte[] bytes) {
            return new Envelope(bytes, false);
        }

        static Envelope end() {
            return new Envelope(null, true);
        }
    }

    private static final long OFFER_WAIT_MS = 100;
    private final BlockingQueue<Envelope> queue;
    private final int maxChunkBytes;
    private final Source source;
    private final Sink sink;
    private final ExecutorService executor = Executors.newFixedThreadPool(2);
    private final AtomicBoolean stopped = new AtomicBoolean();
    private final AtomicBoolean started = new AtomicBoolean();
    private final AtomicReference<Throwable> failure = new AtomicReference<>();
    private final FutureTask<Void> consumerTask;
    private final FutureTask<Void> producerTask;

    public BoundedStreamingPipeline(
            Source source, Sink sink, int capacity, int maxChunkBytes) {
        if (capacity <= 0 || maxChunkBytes <= 0) {
            throw new IllegalArgumentException("capacity and maxChunkBytes must be positive");
        }
        this.source = source;
        this.sink = sink;
        this.maxChunkBytes = maxChunkBytes;
        this.queue = new ArrayBlockingQueue<>(capacity);
        this.consumerTask = new FutureTask<>(() -> {
            runConsumer();
            return null;
        });
        this.producerTask = new FutureTask<>(() -> {
            runProducer();
            return null;
        });
    }

    public void start() {
        if (!started.compareAndSet(false, true)) {
            throw new IllegalStateException("Pipeline can only be started once");
        }
        executor.execute(consumerTask);
        executor.execute(producerTask);
    }

    private void runProducer() {
        try {
            for (byte[] chunk : source.chunks()) {
                if (chunk == null) {
                    throw new IllegalArgumentException("Source returned a null chunk");
                }
                if (chunk.length > maxChunkBytes) {
                    throw new IllegalArgumentException(
                            "Chunk exceeds maxChunkBytes: " + chunk.length);
                }
                if (!offerUntilAccepted(Envelope.data(chunk))) {
                    return;
                }
            }
            offerUntilAccepted(Envelope.end());
        } catch (InterruptedException interrupted) {
            if (!stopped.get()) {
                fail(interrupted, consumerTask);
            }
            Thread.currentThread().interrupt();
        } catch (Throwable error) {
            fail(error, consumerTask);
            if (error instanceof Error) {
                throw (Error) error;
            }
        }
    }

    private boolean offerUntilAccepted(Envelope item) throws InterruptedException {
        while (!stopped.get()) {
            if (queue.offer(item, OFFER_WAIT_MS, TimeUnit.MILLISECONDS)) {
                return true;
            }
        }
        return false;
    }

    private void runConsumer() {
        try {
            while (!stopped.get()) {
                Envelope item = queue.poll(OFFER_WAIT_MS, TimeUnit.MILLISECONDS);
                if (item == null) {
                    continue;
                }
                if (item.end) {
                    return;
                }
                sink.write(item.bytes);
            }
        } catch (InterruptedException interrupted) {
            if (!stopped.get()) {
                fail(interrupted, producerTask);
            }
            Thread.currentThread().interrupt();
        } catch (Throwable error) {
            fail(error, producerTask);
            if (error instanceof Error) {
                throw (Error) error;
            }
        }
    }

    private void fail(Throwable error, FutureTask<Void> otherTask) {
        failure.compareAndSet(null, error);
        stopped.set(true);
        otherTask.cancel(true);
    }

    public void await() throws InterruptedException {
        if (!started.get()) {
            throw new IllegalStateException("Pipeline has not been started");
        }
        try {
            join(producerTask);
            join(consumerTask);
        } catch (InterruptedException interrupted) {
            cancelTasks();
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        Throwable error = failure.get();
        if (error != null) {
            throw new IllegalStateException("Streaming pipeline failed", error);
        }
        if (stopped.get()) {
            throw new CancellationException("Streaming pipeline stopped before completion");
        }
    }

    private static void join(FutureTask<Void> task) throws InterruptedException {
        try {
            task.get();
        } catch (ExecutionException | CancellationException ignored) {
            // The original cause is retained in failure and reported by await().
        }
    }

    private void cancelTasks() {
        stopped.set(true);
        producerTask.cancel(true);
        consumerTask.cancel(true);
    }

    @Override
    public void close() throws InterruptedException {
        cancelTasks();
        queue.clear();
        executor.shutdownNow();
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Pipeline workers did not terminate in time");
        }
    }
}
```

`Source` và `Sink` là adapter của ứng dụng. Chúng không được đọc toàn bộ input vào một danh sách trước khi trả về `Iterable`; nguồn phải tạo chunk theo nhu cầu. Tài nguyên I/O thực như `InputStream`, channel hoặc client cần được đóng bởi owner bên ngoài theo đúng thứ tự. Nếu source hoặc sink không phản hồi interrupt, chúng cần timeout riêng hoặc cơ chế close để unblock; pipeline không thể cưỡng bức kết thúc một lời gọi I/O không thể hủy.

Ví dụ cách sử dụng:

```java
BoundedStreamingPipeline.Source source = () -> lazyChunkIterator(inputStream, 256 * 1024);
BoundedStreamingPipeline.Sink sink = chunk -> outputStream.write(chunk);

try (BoundedStreamingPipeline pipeline =
        new BoundedStreamingPipeline(source, sink, 128, 256 * 1024)) {
    pipeline.start();
    pipeline.await();
}
```

`lazyChunkIterator` là adapter đọc input thành từng chunk tối đa 256 KiB; nó cần được triển khai sao cho không preload toàn bộ file. `inputStream` và `outputStream` trong ví dụ thuộc scope bên ngoài và phải được đóng bằng try-with-resources ở scope bao quanh pipeline. Trong ứng dụng thật, nên có một lifecycle coordinator đóng listener/source trước, chờ producer kết thúc, drain consumer, rồi mới đóng sink và dependency mà sink sử dụng.

### 5.1. Điều gì bảo đảm memory được giới hạn?

- `ArrayBlockingQueue` có capacity cố định; không thể tự mở rộng khi producer nhanh hơn consumer.
- `maxChunkBytes` từ chối payload quá lớn trước khi enqueue.
- Producer chỉ giữ chunk hiện tại trong lúc chờ; consumer chỉ xử lý một chunk tại một thời điểm.
- Không tạo một task executor mới cho mỗi chunk; hai worker sống lâu có số lượng cố định.
- `offer` có timeout để kiểm tra trạng thái dừng, tránh producer chờ vô hạn mà không quan sát cancellation.

Với cấu hình ví dụ, queue giữ tối đa 128 chunk, mỗi chunk không quá 256 KiB. Ước lượng payload trong queue là tối đa 32 MiB; cộng chunk producer và consumer đang giữ thì khoảng 32.5 MiB, chưa gồm overhead và buffer bên ngoài. Cần đo thực tế trong profiler và đặt capacity thấp hơn giới hạn lý thuyết để còn headroom.

Mẫu code là một skeleton đồng bộ để minh họa vòng đời. Khi đưa vào production, cần bổ sung metric, deadline tổng, adapter I/O có khả năng hủy, xử lý lỗi khi `executor.execute` thất bại và chính sách đóng source/sink rõ ràng. Nếu cần nhiều consumer, mỗi consumer cần cơ chế kết thúc riêng; một sentinel duy nhất chỉ kết thúc được một worker.

## 6. Thực hành 2: Quan sát backpressure khi consumer chậm

Tạo một sink chậm có chủ đích, ví dụ mỗi chunk mất 5 ms để ghi. Tăng tốc độ source và giảm queue capacity để queue nhanh chóng đầy. Quan sát producer chờ ở `offerUntilAccepted` và consumer tiếp tục rút item.

Các metric nên ghi theo chu kỳ:

| Metric | Ý nghĩa | Dấu hiệu cần quan sát |
|---|---|---|
| `queue_depth` | Số chunk đang chờ | Tăng đến gần capacity khi sink chậm; không vượt capacity |
| `queue_capacity` | Giới hạn queue | Hằng số theo cấu hình |
| `producer_wait_ms` | Tổng thời gian producer chờ enqueue | Tăng khi downstream không theo kịp |
| `producer_blocked_count` | Số lần offer timeout trước khi enqueue thành công | Tăng khi backpressure được kích hoạt |
| `produced_chunks_total` | Số chunk source tạo ra | Dùng so sánh với accepted/completed |
| `accepted_chunks_total` | Số chunk vào queue | Không vượt số chunk đã tạo |
| `completed_chunks_total` | Số chunk sink xử lý thành công | Chỉ tăng sau khi sink hoàn tất |
| `rejected_or_dropped_total` | Số chunk bị từ chối/bỏ | Phải bằng 0 nếu policy yêu cầu bảo toàn dữ liệu |
| `consumer_processing_ms` | Thời gian xử lý mỗi chunk | Phân biệt sink chậm với producer chậm |
| `pipeline_in_flight` | Chunk đã nhận nhưng chưa hoàn tất | Không vượt queue capacity cộng số worker đang xử lý |

Khi queue đạt capacity, producer phải chậm lại. Nếu queue giữ nguyên ở mức tối đa và `producer_wait_ms` tăng, backpressure đang hoạt động. Nếu queue tăng vượt cấu hình, implementation hoặc metric sai. Nếu producer tiếp tục chạy hết tốc lực và số item bị drop tăng, hệ thống đang dùng một overflow policy khác với yêu cầu bảo toàn dữ liệu.

### 6.1. Kiểm tra throughput và Little's Law

Ở steady state, nếu pipeline ổn định và không drop dữ liệu, throughput đầu ra xấp xỉ throughput đầu vào được chấp nhận. Với số item trung bình trong hệ thống `L`, throughput `λ` và thời gian lưu trung bình `W`:

\[
L = \lambda \times W
\]

Nếu consumer xử lý 8.000 chunk/s và trung bình mỗi chunk ở trong pipeline 20 ms, số chunk trung bình đang in-flight xấp xỉ 160. Đây là giá trị trung bình; capacity phải tính thêm burst và biến động service time. Nếu thời gian chờ tăng mà throughput không đổi, queue sẽ tăng cho tới capacity và producer bị điều tiết.

Không dùng queue capacity làm mục tiêu lấp đầy thường trực. Queue luôn đầy có nghĩa hệ thống đang chạy sát giới hạn và producer thường xuyên bị block. Có thể đó là hành vi cần thiết trong một workload có burst, nhưng nếu steady state luôn bão hòa, cần tăng năng lực consumer, giảm offered load hoặc chấp nhận latency/backlog cao hơn theo budget.

## 7. Thực hành 3: Kiểm tra overflow policy

Thử cùng một workload với ba cấu hình:

1. **Blocking:** producer đợi queue có chỗ. Kiểm tra tổng số chunk accepted và completed bằng số chunk source tạo ra sau khi drain.
2. **Reject:** nếu queue đầy, producer nhận rejection và báo lỗi upstream. Kiểm tra caller nhận được tín hiệu rõ ràng, không retry vô hạn.
3. **Drop có kiểm soát:** chỉ dùng với dữ liệu cho phép mất như telemetry sample. Đếm số item bị drop, ghi tỷ lệ drop và xác nhận metric cảnh báo khi vượt budget.

Với dữ liệu cần bảo toàn, blocking hoặc reject có phản hồi rõ ràng thường phù hợp hơn drop. Nếu nguồn không thể block, cần durable buffer như broker hoặc log append-only. Durable buffer cũng có budget về disk, retention, replication và tốc độ drain; chuyển backlog từ heap sang disk không làm mất nhu cầu quản lý tài nguyên.

Không chuyển một rejection thành retry ngay lập tức ở nhiều tầng. Nếu producer, API gateway và broker client cùng retry, tải có thể nhân lên. Dùng retry budget, exponential backoff, jitter và deadline tổng; đồng thời giữ idempotency để retry không tạo bản ghi trùng.

## 8. Truyền backpressure ngược về upstream

Blocking queue chỉ tạo backpressure trực tiếp giữa producer thread và consumer. Để kiểm soát toàn pipeline, cần biết nguồn có hỗ trợ điều tiết hay không.

| Nguồn | Cách truyền backpressure |
|---|---|
| File stream | Dừng đọc thêm; chỉ đọc chunk tiếp theo khi có chỗ |
| TCP socket | Tạm dừng application read hoặc ngừng phát sinh demand; TCP receive window có thể làm peer chậm lại khi buffer kernel đầy |
| HTTP request/response streaming | Dùng flow control của HTTP/2 hoặc cơ chế streaming của framework; giới hạn số response đang xử lý |
| Message broker | Giới hạn prefetch, pause partition/consumer hoặc chỉ request thêm message khi có capacity |
| Reactive Streams | Gọi `request(n)` theo số phần tử mà downstream sẵn sàng nhận |
| API pull/pagination | Giảm page size, giảm số request đồng thời hoặc đợi trước khi lấy page tiếp theo |

Không block event loop hoặc callback thread của broker trong khi chờ queue. Nếu thư viện yêu cầu callback trả về nhanh, hãy dùng pause/resume hoặc demand API. Cần kiểm tra semantics của từng connector: một số broker đã gửi message vào client buffer trước khi callback được gọi, vì vậy giới hạn queue ứng dụng chưa chắc giới hạn toàn bộ memory của consumer.

### 8.1. Backpressure với Reactive Streams

Reactive Streams dùng demand: subscriber yêu cầu số phần tử mà nó có thể xử lý bằng `request(n)`. Publisher chỉ được phát tối đa lượng demand còn lại. Cơ chế này truyền khả năng tiếp nhận từ downstream về upstream mà không cần block event loop.

Ví dụ khái niệm:

```java
subscription.request(32); // downstream hiện có thể nhận thêm 32 item

// Sau khi xử lý xong một batch, xin thêm đúng lượng capacity vừa giải phóng.
subscription.request(processedBatchSize);
```

Không gọi `request(Long.MAX_VALUE)` nếu mục tiêu là bounded demand. Nếu operator có prefetch hoặc buffer nội bộ, cần cấu hình giới hạn cho từng operator và cộng chúng vào memory budget. Một pipeline reactive có backpressure ở đầu vào nhưng chứa một operator `onBackpressureBuffer()` không giới hạn vẫn có thể hết bộ nhớ.

## 9. Xử lý lỗi, cancellation và graceful shutdown

Một pipeline có bounded queue vẫn có thể rò rỉ thread hoặc giữ payload nếu không dừng đúng cách. Lifecycle phải xác định thứ tự dừng và hành vi của dữ liệu đang chờ.

### 9.1. Khi producer lỗi

- Ngừng đọc nguồn mới.
- Lưu lỗi gốc và báo consumer dừng hoặc drain theo policy.
- Nếu dữ liệu đã enqueue phải được giữ, cho consumer xử lý hết trong deadline; nếu không thể hoàn tất, chuyển dữ liệu sang durable retry/dead-letter hoặc báo thất bại rõ ràng.
- Không tiếp tục phát sentinel hoặc dữ liệu sau khi pipeline đã chuyển sang trạng thái FAILED.

### 9.2. Khi consumer lỗi

- Ngừng producer để tránh queue tiếp tục đầy.
- Hủy hoặc unblock thao tác đọc nguồn.
- Xác định item đang xử lý dở có thể retry an toàn hay cần dead-letter.
- Không đánh dấu item hoàn tất trước khi sink commit thành công.
- Giữ lỗi consumer làm nguyên nhân chính; lỗi cleanup bổ sung phải được ghi riêng.

### 9.3. Khi shutdown bình thường

1. Chuyển pipeline sang trạng thái `STOPPING` và từ chối nguồn dữ liệu mới.
2. Tạm dừng upstream hoặc ngừng đọc thêm.
3. Chờ producer kết thúc và phát tín hiệu end-of-stream.
4. Cho consumer xử lý hết queue trong drain deadline.
5. Đóng sink và dependency theo thứ tự ngược với startup.
6. Đóng queue/worker/executor, chờ thread kết thúc và xác minh không còn resource thuộc pipeline.

Nếu drain deadline hết hạn, phải có chính sách cụ thể: hủy item còn lại, ghi checkpoint, chuyển sang durable storage hoặc fail shutdown. Không xóa queue một cách âm thầm nếu dữ liệu cần được bảo toàn. Trong ví dụ code, `close()` là đường hủy khẩn cấp và xóa phần tử còn chờ; ứng dụng production cần một phương thức `drainAndStop(deadline)` riêng cho shutdown bình thường.

### 9.4. Trạng thái vòng đời

Có thể mô hình hóa trạng thái:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNING: start
    RUNNING --> DRAINING: stop accepting input
    DRAINING --> STOPPED: queue empty and workers done
    RUNNING --> FAILED: producer or consumer error
    DRAINING --> FAILED: drain deadline exceeded
    FAILED --> STOPPED: cleanup completed
    STOPPED --> [*]
```

Các chuyển trạng thái cần thread-safe. `start()` không được chạy lại sau `STOPPED` trừ khi contract cho phép tạo một lifecycle mới. `stop()` phải idempotent. Khi lỗi xảy ra, lưu lỗi gốc trước khi bắt đầu cleanup để không bị lỗi đóng socket hoặc executor che mất nguyên nhân.

## 10. Thực hành 4: Đo memory và kiểm tra giới hạn

Chạy cùng một workload với các queue capacity khác nhau, ví dụ 16, 64 và 128 chunk; giữ `maxChunkBytes` không đổi. Đo heap used, allocation rate, RSS, queue depth, producer wait và throughput.

Kết quả mong đợi:

- Tăng capacity làm tăng memory tối đa mà queue có thể giữ.
- Khi sink chậm, queue depth tiến đến capacity nhưng không vượt nó.
- Producer wait tăng khi queue đầy.
- Throughput ổn định gần năng lực consumer khi offered load cao hơn consumer capacity.
- Không có số thread tăng theo số chunk vì pipeline không tạo task cho từng item.
- Khi drain hoàn tất, queue về 0, active work về 0 và thread của pipeline kết thúc.

Đo cả chunk size distribution. Nếu chunk tối đa 256 KiB nhưng source đôi khi tạo chunk 10 MiB, pipeline phải reject hoặc chia nhỏ chunk trước khi enqueue. Không tăng capacity để che một chunk bất thường.

### 10.1. So sánh capacity và memory

| Capacity | Chunk tối đa | Payload tối đa trong queue | Ước lượng queue + producer + consumer |
|---:|---:|---:|---:|
| 16 | 256 KiB | 4 MiB | 4.5 MiB |
| 64 | 256 KiB | 16 MiB | 16.5 MiB |
| 128 | 256 KiB | 32 MiB | 32.5 MiB |
| 256 | 256 KiB | 64 MiB | 64.5 MiB |

Các con số chỉ tính payload của pipeline một producer/một consumer. Cộng thêm overhead object, bản sao transform, buffer source/sink, pool và các pipeline đồng thời. Chọn capacity theo burst budget và latency budget, không chọn capacity lớn nhất có thể cấp phát.

### 10.2. Phân biệt queue bounded với memory bounded

Một queue bounded chỉ giới hạn số phần tử. Để có memory bound thực tế, cần một hoặc nhiều điều kiện:

- Mỗi item có kích thước tối đa được kiểm tra trước khi enqueue.
- Dùng fixed-size chunk để kích thước payload có thể dự đoán.
- Dùng weighted semaphore hoặc byte budget để cấp phép theo số byte đang in-flight.
- Giới hạn số bản sao và buffer nội bộ của transform/sink.
- Kiểm soát prefetch ở source, broker client và reactive operator.

Nếu kích thước item rất biến động và không thể đặt một max chunk nhỏ, byte budget thường chính xác hơn capacity theo item. Khi dùng weighted semaphore, phải release đúng số permit sau khi item hoàn tất hoặc bị hủy; mọi nhánh exception, rejection và shutdown đều phải giải phóng permit để tránh deadlock.

## 11. Thực hành 5: Kiểm thử backpressure và failure

Thiết kế test để chứng minh giới hạn và semantics, không chỉ xác nhận pipeline trả về kết quả đúng trong trường hợp nhanh.

| Test | Cách thực hiện | Điều kiện pass |
|---|---|---|
| Queue không vượt capacity | Làm sink chậm, tăng tốc producer và ghi max queue depth | `max(queue_depth) <= capacity` |
| Chunk không vượt byte limit | Gửi chunk lớn hơn `maxChunkBytes` | Pipeline fail rõ ràng trước khi enqueue chunk đó |
| Backpressure kích hoạt | Dùng offered rate cao hơn sink service rate | Producer wait tăng, queue bounded và không drop nếu policy là block |
| Throughput ổn định | Chạy steady state đủ lâu | Completed throughput gần service capacity; backlog không tăng vô hạn |
| Consumer failure | Sink ném exception ở một chunk xác định | Producer bị dừng; lỗi gốc được trả về; không có worker treo |
| Producer failure | Source ném exception sau một số chunk | Consumer dừng hoặc drain theo policy; không còn thread sống |
| Cancellation khi queue đầy | Gọi stop trong lúc producer đang chờ offer | Producer thoát trong deadline; không block vĩnh viễn |
| Shutdown khi sink đang xử lý | Dùng latch giữ sink rồi gọi drain/stop | Hành vi drain/cancel đúng policy và không đóng dependency quá sớm |
| Không rò rỉ thread | Lặp nhiều lần tạo pipeline trong cùng JVM | Số worker sau mỗi vòng trở về baseline đã định nghĩa |
| Không tích lũy dữ liệu | Lặp pipeline với cùng workload | Queue, in-flight và resource registry trở về 0 sau stop |

Test queue nên lấy high-water mark trong suốt lần chạy, không chỉ chụp một snapshot cuối khi queue đã rỗng. Test backpressure cần đo cả thời gian producer bị block và số item được source phát; nếu chỉ nhìn queue depth, có thể bỏ sót việc producer bị giảm tốc trước khi queue tăng.

## 12. Chẩn đoán khi pipeline bị nghẽn

Khi pipeline chậm, tìm tầng đang giới hạn tốc độ:

- Queue luôn đầy và producer wait cao: consumer hoặc sink chậm hơn nguồn.
- Queue thường rỗng và consumer idle: source, network hoặc producer đang chậm.
- Queue dao động nhưng latency tăng: service time biến động, lock contention hoặc downstream có tail latency cao.
- Queue không đầy nhưng memory tăng: source/sink có buffer nội bộ, transform giữ bản sao hoặc có queue thứ hai không giới hạn.
- Producer blocked nhưng upstream vẫn tăng memory: backpressure chưa truyền tới nguồn; dữ liệu đang tích lũy ở tầng trước queue.
- Throughput giảm và CPU cao: transform tốn CPU, contention, GC hoặc throttling.
- Throughput giảm và CPU thấp: I/O wait, pool wait, network hoặc downstream timeout.

Theo dõi histogram thời gian `sink.write`, thời gian chờ enqueue, queue depth, active worker, pool wait, GC pause và network I/O trên cùng timeline. Dùng trace hoặc correlation ID để nối một chunk từ source tới sink. Tránh log toàn bộ payload; chỉ ghi size, sequence, owner và kết quả xử lý.

## 13. Mở rộng sang nhiều consumer

Thêm consumer có thể tăng throughput nếu công việc độc lập và sink có thể xử lý song song. Tuy nhiên, tăng worker làm tăng số chunk in-flight, memory và áp lực lên downstream. Nếu có `W` consumer, ước lượng payload tối đa cần cộng thêm `W × C` cho các chunk đang xử lý, bên cạnh queue và producer.

Trước khi tăng worker, xác định:

- Thứ tự dữ liệu có cần được bảo toàn không? Nếu có, partition theo key hoặc dùng một consumer cho mỗi partition.
- Sink có thread-safe và chịu được concurrency đó không?
- Connection pool downstream có đủ capacity không?
- Có giới hạn worker và queue task ở từng tầng không?
- Khi một consumer lỗi, pipeline dừng toàn bộ hay chỉ partition đó được retry?
- Khi kết thúc, có phát đủ tín hiệu kết thúc cho từng consumer không?

Không tạo một executor với queue task không giới hạn rồi submit một Runnable cho mỗi chunk. Dùng worker cố định và bounded queue, hoặc cơ chế demand của framework. Nếu downstream đã bão hòa, thêm consumer chỉ làm contention và pending work tăng nhanh hơn.

## 14. Checklist hoàn tất bài thực hành

- [ ] Source tạo dữ liệu theo chunk lazy và có kích thước tối đa.
- [ ] Queue có capacity hữu hạn, được cấu hình theo memory budget.
- [ ] Tính cả chunk producer/consumer đang giữ và buffer nội bộ của source/sink.
- [ ] Policy khi queue đầy được xác định rõ: block, timed wait, reject, drop hoặc durable spill.
- [ ] Backpressure truyền về upstream bằng cơ chế phù hợp với loại nguồn.
- [ ] Không block event loop hoặc callback thread dùng chung.
- [ ] Worker và executor có số lượng hữu hạn; không tạo task không giới hạn cho từng item.
- [ ] Producer/consumer failure và cancellation không để lại thread hoặc item bị giữ ngoài policy.
- [ ] Shutdown có drain deadline, xử lý dữ liệu còn lại và đóng tài nguyên đúng thứ tự.
- [ ] Metric có queue depth/high-water mark, producer wait, throughput, processing time, drop/reject và in-flight.
- [ ] Test chứng minh queue không vượt capacity, memory có giới hạn và backpressure thực sự hoạt động.
- [ ] Lặp lại pipeline trong cùng JVM để kiểm tra thread, buffer và resource registry trở về baseline.

Một pipeline streaming an toàn phải giới hạn được lượng dữ liệu đang chờ và làm cho áp lực downstream quay trở lại upstream. Bounded buffer bảo vệ memory; backpressure bảo vệ toàn hệ thống khỏi việc tiếp tục nhận công việc nhanh hơn khả năng xử lý. Hai cơ chế chỉ phát huy tác dụng khi đi cùng byte budget, policy overflow, cancellation, timeout, observability và lifecycle cleanup rõ ràng.
