# Đo cùng bài toán theo thực hiện tuần tự, song song và streaming

> **Mục tiêu dự án:** Xây dựng ba cách xử lý cùng một tập event thanh toán: tuần tự, song song bằng CompletableFuture và streaming bằng Flow/SubmissionPublisher. Cả ba dùng chung phép biến đổi và phép tổng hợp theo thiết bị, sau đó phải tạo ra kết quả tương đương. Bạn sẽ đo thời gian thực thi, throughput, queue/backpressure và tài nguyên; giải thích vì sao streaming không đồng nghĩa với parallelism; và xác định cách so sánh công bằng giữa ba mô hình.

Bài thực hành thuộc chương **Dự án thực hành** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu mô hình lập trình dataflow, trong đó quan hệ phụ thuộc được biểu diễn bằng đồ thị; học thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Dự án này dùng một workload có thể tái lập để so sánh ba execution model, đồng thời nhấn mạnh rằng correctness là điều kiện bắt buộc trước khi kết luận về hiệu năng.

## 1. Bối cảnh bài toán

Một hệ thống nhận event thanh toán từ nhiều thiết bị. Mỗi event chứa:
- ID duy nhất.
- ID thiết bị.
- Giá trị đo hoặc giá trị thanh toán dạng số nguyên.

Pipeline cần chuẩn hóa giá trị, sau đó tổng hợp theo thiết bị:
- Số event.
- Tổng giá trị sau chuẩn hóa.
- Checksum xác định để đối soát kết quả.

Cùng một tập input sẽ được xử lý theo ba cách:

1. **Sequential:** một luồng duyệt toàn bộ input và cập nhật aggregate cục bộ.
2. **Parallel:** chia input thành các chunk; CompletableFuture xử lý chunk độc lập trên fixed thread pool; kết quả partial được merge.
3. **Streaming:** SubmissionPublisher phát từng event; Subscriber yêu cầu dữ liệu theo batch thông qua Flow.Subscription.request(n), xử lý và cập nhật aggregate.

~~~mermaid
flowchart TD
    I["Same immutable input dataset"] --> S["Sequential loop"]
    I --> P["Parallel chunks"]
    I --> R["Streaming Publisher"]
    P --> F["CompletableFuture tasks"]
    F --> M["Merge partial aggregates"]
    R --> Q["Bounded publisher buffer"]
    Q --> D["Subscriber demand"]
    S --> O["Aggregate by device"]
    M --> O
    D --> O
    O --> V["Compare exact results"]
    V --> B["Benchmark and resource metrics"]
~~~

### Mục tiêu học tập

Sau dự án, bạn có thể:

1. Định nghĩa một workload deterministic và dùng chung cho nhiều execution model.
2. Tạo baseline tuần tự để làm mốc correctness và performance.
3. Chia workload thành chunk và xử lý song song bằng CompletableFuture.
4. Merge partial aggregate bằng phép gộp có tính kết hợp và giao hoán.
5. Xây dựng streaming publisher/subscriber với bounded buffer và demand.
6. Phân biệt streaming, asynchronous execution, concurrency và parallelism.
7. Đo elapsed time, throughput, latency và resource usage.
8. Kiểm tra kết quả, duplicate, lỗi và giới hạn backpressure.
9. Viết báo cáo benchmark có workload, cấu hình và giới hạn rõ ràng.

## 2. Hợp đồng xử lý chung

Để so sánh có ý nghĩa, cả ba implementation phải dùng cùng:
- Danh sách input, không tạo lại dữ liệu trong vùng đo.
- Thuật toán normalize.
- Công thức aggregate.
- Số thiết bị và phân phối key.
- Kết quả đầu ra.
- Quy tắc xử lý lỗi.

Không để mỗi implementation dùng một phép tính khác nhau. Nếu parallel version bỏ qua validation hoặc streaming version dùng payload nhỏ hơn, benchmark không còn so sánh cùng bài toán.

### 2.1. Input và output

Dùng record:

~~~java
record Reading(long id, int deviceId, long rawValue) {}

record Aggregate(long count, long sum, long checksum) {
    Aggregate plus(Aggregate other) {
        return new Aggregate(
            count + other.count,
            sum + other.sum,
            checksum + other.checksum
        );
    }
}
~~~

Mỗi event tạo một partial aggregate:
- count = 1.
- sum = normalized value.
- checksum = normalized value XOR event ID.

Kết quả cuối là Map từ deviceId sang Aggregate. Record và map kết quả bất biến sau khi hoàn tất giúp so sánh bằng equals.

Các đoạn code dùng record, Flow và SubmissionPublisher; sử dụng JDK 17 trở lên để chạy project thống nhất.

### 2.2. Điều kiện tính deterministic

Hàm normalize chỉ phụ thuộc rawValue và trả về cùng kết quả cho cùng input. Aggregate không dùng thời gian hiện tại, random không seed hoặc biến global.

Phép plus cộng ba trường. Trong workload này, giá trị được giới hạn để tổng không tràn long. Phép cộng số nguyên có tính kết hợp và giao hoán trong miền không overflow, nên thứ tự merge partial aggregate không làm thay đổi kết quả.

## 3. Chuẩn bị workload có thể tái lập

Dùng một dataset cố định, ví dụ:
- 100.000 event.
- 32 device ID.
- ID tăng tuần tự.
- rawValue sinh từ công thức deterministic.
- Cùng một phân phối input cho mọi implementation.

~~~java
static List<Reading> generateInput(int size, int deviceCount) {
    List<Reading> input = new ArrayList<>(size);

    for (int i = 0; i < size; i++) {
        int deviceId = i % deviceCount;
        long rawValue = (i * 17L) % 1_000_003L;
        input.add(new Reading(i, deviceId, rawValue));
    }

    return List.copyOf(input);
}
~~~

Sinh input trước khi đo. Không tính thời gian tạo dataset vào một implementation nhưng lại loại nó khỏi implementation khác.

### 3.1. Dataset cần phản ánh workload thật

Sau baseline đều key, có thể tạo thêm profile:
- Uniform: các device nhận số event gần bằng nhau.
- Skewed: một vài device nhận phần lớn event.
- Small payload và large payload.
- Dataset nhỏ hơn cache và dataset lớn hơn heap/cache budget.
- Input có event lỗi hoặc duplicate theo một policy được xác định.

Bắt đầu bằng một workload cố định để kiểm tra correctness. Chỉ thay đổi một đặc tính mỗi lần khi nghiên cứu bottleneck.

## 4. Hàm xử lý dùng chung

Dùng một phép tính CPU-bound vừa đủ để thấy chi phí transform. Hàm sau lặp một phép trộn số nguyên có kết quả deterministic:

~~~java
static long normalize(long input) {
    long value = input + 0x9E3779B97F4A7C15L;

    for (int i = 0; i < 80; i++) {
        value ^= value >>> 30;
        value *= 0xBF58476D1CE4E5B9L;
        value ^= value >>> 27;
        value *= 0x94D049BB133111EBL;
        value ^= value >>> 31;
    }

    return value & 0xFFFFFL;
}
~~~

Các phép nhân long có thể overflow theo arithmetic của Java; đây là chủ ý của phép trộn bit. Kết quả cuối được mask về miền nhỏ để tổng aggregate trong dataset không overflow.

Hàm accumulate dùng chung:

~~~java
static void accumulate(
        Map<Integer, Aggregate> state,
        Reading reading) {

    long normalized = normalize(reading.rawValue());

    Aggregate one = new Aggregate(
        1L,
        normalized,
        normalized ^ reading.id()
    );

    state.merge(reading.deviceId(), one, Aggregate::plus);
}
~~~

Không thêm I/O, log payload hoặc gọi đồng hồ trong hàm này. Các chi phí đó sẽ làm lệch mục tiêu so sánh execution model.

## 5. Implementation 1: xử lý tuần tự

Sequential là baseline đơn giản nhất. Một thread duyệt input theo thứ tự và cập nhật map cục bộ:

~~~java
static Map<Integer, Aggregate> sequential(List<Reading> input) {
    Map<Integer, Aggregate> result = new HashMap<>();

    for (Reading reading : input) {
        accumulate(result, reading);
    }

    return Map.copyOf(result);
}
~~~

Ưu điểm:
- Không có scheduling hoặc coordination overhead giữa worker.
- Dễ debug và xác định thứ tự xử lý.
- Không cần merge partial state.
- Dùng ít thread và thường có memory footprint dễ dự đoán.

Giới hạn:
- Một core thực hiện transform.
- Không tận dụng parallelism cho workload CPU-bound.
- Nếu có I/O blocking, thread tuần tự bị giữ trong thời gian chờ.

Sequential không phải lúc nào cũng chậm. Với dataset nhỏ hoặc transform nhẹ, overhead tạo task và merge có thể khiến parallel version chậm hơn.

## 6. Implementation 2: song song bằng CompletableFuture

Chia input thành các chunk. Mỗi task xử lý một đoạn độc lập và trả về partial map. Thread điều phối merge kết quả sau khi futures hoàn tất.

~~~java
static Map<Integer, Aggregate> processRange(
        List<Reading> input,
        int from,
        int to) {

    Map<Integer, Aggregate> partial = new HashMap<>();

    for (int i = from; i < to; i++) {
        accumulate(partial, input.get(i));
    }

    return partial;
}

static Map<Integer, Aggregate> parallel(
        List<Reading> input,
        Executor executor,
        int parallelism) {

    if (input.isEmpty()) {
        return Map.of();
    }

    int chunkCount = Math.min(input.size(), parallelism * 4);
    int chunkSize = (input.size() + chunkCount - 1) / chunkCount;

    List<CompletableFuture<Map<Integer, Aggregate>>> futures =
        new ArrayList<>();

    for (int start = 0; start < input.size(); start += chunkSize) {
        int from = start;
        int to = Math.min(input.size(), from + chunkSize);

        futures.add(CompletableFuture.supplyAsync(
            () -> processRange(input, from, to),
            executor
        ));
    }

    Map<Integer, Aggregate> result = new HashMap<>();

    for (CompletableFuture<Map<Integer, Aggregate>> future : futures) {
        future.join().forEach(
            (deviceId, aggregate) ->
                result.merge(deviceId, aggregate, Aggregate::plus)
        );
    }

    return Map.copyOf(result);
}
~~~

### 6.1. Vì sao không cập nhật một map mutable dùng chung?

Mỗi chunk sở hữu một map riêng. Sau khi future hoàn tất, thread điều phối merge các map. Cách này:
- Tránh contention trên một map dùng chung.
- Giảm số thao tác đồng bộ.
- Tạo boundary rõ giữa partial result và final result.
- Cho phép task chạy độc lập.

Phép merge phải có semantics đúng. Với Aggregate.plus hiện tại, các trường được cộng nên kết quả không phụ thuộc thứ tự merge trong miền giá trị đã chọn.

### 6.2. Chọn parallelism

Tạo fixed thread pool trước vùng benchmark:

~~~java
int parallelism = Math.max(
    1,
    Math.min(8, Runtime.getRuntime().availableProcessors())
);

ExecutorService parallelExecutor =
    Executors.newFixedThreadPool(parallelism);
~~~

Parallelism không nên lớn hơn capacity CPU một cách tùy tiện với CPU-bound workload. Với I/O-bound workload, concurrency có thể cao hơn nhưng cần giới hạn theo connection pool, remote quota, memory và in-flight budget.

Chunk quá nhỏ làm tăng scheduling/merge overhead. Chunk quá lớn giảm khả năng cân bằng tải nếu thời gian xử lý mỗi phần tử không đồng đều. Hãy benchmark nhiều chunk count thay vì mặc định một giá trị là tối ưu.

### 6.3. Lỗi và cancellation

Nếu một future thất bại, join có thể ném CompletionException. Ứng dụng thực tế cần:
- Xác định có hủy các task còn lại hay không.
- Quy định retry theo chunk hoặc theo event.
- Không commit partial aggregate khi toàn bộ job chưa đạt contract.
- Làm side effect idempotent nếu task có ghi ra ngoài.

Project hiện chỉ tính toán trong memory nên có thể fail toàn bộ lần chạy khi một future lỗi.

## 7. Implementation 3: streaming bằng Flow và SubmissionPublisher

Streaming xử lý từng phần tử khi publisher phát dữ liệu. Subscriber khai báo demand bằng request(n). SubmissionPublisher có buffer hữu hạn; khi subscriber chậm, producer có thể bị chặn khi buffer không còn chỗ.

Trong project này, một subscriber nhận theo batch 64 phần tử và cập nhật aggregate cục bộ. Subscriber xử lý tuần tự các callback của một subscription; streaming ở đây thể hiện asynchronous handoff và backpressure, không tự tạo parallelism cho phép tính.

~~~java
static final class AggregatingSubscriber
        implements Flow.Subscriber<Reading> {

    private static final int BATCH_SIZE = 64;

    private final Map<Integer, Aggregate> state = new HashMap<>();
    private final CompletableFuture<Map<Integer, Aggregate>> completed =
        new CompletableFuture<>();

    private Flow.Subscription subscription;
    private int remaining;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        this.remaining = BATCH_SIZE;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(Reading reading) {
        try {
            accumulate(state, reading);

            remaining--;
            if (remaining == 0) {
                remaining = BATCH_SIZE;
                subscription.request(BATCH_SIZE);
            }
        } catch (RuntimeException error) {
            subscription.cancel();
            completed.completeExceptionally(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        completed.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        completed.complete(Map.copyOf(state));
    }

    CompletableFuture<Map<Integer, Aggregate>> result() {
        return completed;
    }
}
~~~

Hàm chạy streaming:

~~~java
static Map<Integer, Aggregate> streaming(
        List<Reading> input,
        Executor executor) {

    AggregatingSubscriber subscriber = new AggregatingSubscriber();

    try (SubmissionPublisher<Reading> publisher =
            new SubmissionPublisher<>(executor, 256)) {

        publisher.subscribe(subscriber);

        for (Reading reading : input) {
            publisher.submit(reading);
        }

        publisher.close();
        return subscriber.result().join();
    }
}
~~~

### 7.1. Đọc semantics của streaming implementation

- Publisher phát Reading.
- Subscriber nhận Subscription và yêu cầu 64 phần tử đầu.
- Subscriber xử lý từng phần tử.
- Sau khi xử lý đủ 64 phần tử, subscriber yêu cầu thêm 64.
- Publisher dùng buffer tối đa 256 phần tử theo cấu hình.
- Khi subscriber không tiêu thụ kịp, submit có thể chờ capacity.
- close báo kết thúc nguồn; future hoàn tất khi subscriber nhận onComplete.

Buffer capacity và demand batch là hai tham số khác nhau. Demand là lượng phần tử subscriber yêu cầu; buffer là khả năng giữ phần tử đang chờ. Không tăng cả hai vô hạn để che downstream chậm.

### 7.2. Streaming không tự động nhanh hơn

Trong ví dụ này chỉ có một subscriber và một luồng aggregate. Nó thể hiện:
- Xử lý incrementally.
- Không cần tạo danh sách output trung gian.
- Demand/backpressure.
- Chi phí dispatch và queue.
- Có thể bắt đầu xử lý trước khi producer phát hết input.

Nó không chứng minh parallel compute. Muốn streaming song song, cần thiết kế nhiều partition/subscriber hoặc operator concurrency có giới hạn, rồi merge state với semantics xác định.

## 8. Điều phối executor và vòng đời

Tạo executor ngoài vùng đo để không tính chi phí khởi tạo thread pool vào một implementation nhưng bỏ qua ở implementation khác.

~~~java
int parallelism = Math.max(
    1,
    Math.min(8, Runtime.getRuntime().availableProcessors())
);

ExecutorService parallelExecutor =
    Executors.newFixedThreadPool(parallelism);

ExecutorService streamExecutor =
    Executors.newSingleThreadExecutor();

try {
    // Run correctness checks and benchmarks here.
} finally {
    parallelExecutor.shutdown();
    streamExecutor.shutdown();
}
~~~

Trong ứng dụng thực tế, cần awaitTermination với timeout và xử lý shutdown khi còn task. Không gọi shutdown trước khi future hoặc subscriber hoàn tất.

Không dùng cùng một single-thread executor cho cả parallel tasks và subscriber nếu code có thể chờ lẫn nhau; điều đó có thể tạo starvation hoặc deadlock.

### 8.1. Ghép các implementation thành chương trình chạy được

Các đoạn code ở trên là những method và nested type đặt trong cùng một class Java, ví dụ DataflowBenchmark. Đoạn main sau nối input, executor, correctness check và benchmark:

~~~java
public static void main(String[] args) {
    int size = 100_000;
    int deviceCount = 32;
    int parallelism = Math.max(
        1,
        Math.min(8, Runtime.getRuntime().availableProcessors())
    );

    List<Reading> input = generateInput(size, deviceCount);

    ExecutorService parallelExecutor =
        Executors.newFixedThreadPool(parallelism);
    ExecutorService streamExecutor =
        Executors.newSingleThreadExecutor();

    try {
        Map<Integer, Aggregate> expected = sequential(input);

        java.util.function.Supplier<Map<Integer, Aggregate>> parallelRun =
            () -> parallel(input, parallelExecutor, parallelism);
        java.util.function.Supplier<Map<Integer, Aggregate>> streamingRun =
            () -> streaming(input, streamExecutor);

        if (!expected.equals(parallelRun.get())) {
            throw new AssertionError("Parallel result mismatch");
        }
        if (!expected.equals(streamingRun.get())) {
            throw new AssertionError("Streaming result mismatch");
        }

        long sequentialNanos =
            measureNanos(() -> sequential(input), expected, 5);
        long parallelNanos =
            measureNanos(parallelRun, expected, 5);
        long streamingNanos =
            measureNanos(streamingRun, expected, 5);

        printResult("Sequential", sequentialNanos, size);
        printResult("Parallel", parallelNanos, size);
        printResult("Streaming", streamingNanos, size);
    } finally {
        parallelExecutor.shutdown();
        streamExecutor.shutdown();
    }
}

static void printResult(String name, long elapsedNanos, int eventCount) {
    double elapsedMs = elapsedNanos / 1_000_000.0;
    double throughput = eventCount / (elapsedNanos / 1_000_000_000.0);

    System.out.printf(
        Locale.ROOT,
        "%s median=%.3f ms throughput=%.0f events/s%n",
        name,
        elapsedMs,
        throughput
    );
}
~~~

Thêm import tương ứng ở đầu file:

~~~java
import java.util.*;
import java.util.concurrent.*;
~~~

Khi chạy trên máy thật, hãy ghi lại JDK, số CPU hiệu dụng và giới hạn memory cùng kết quả. Đoạn main kiểm tra output trước, sau đó warm-up và lấy median năm lần; nó là harness học tập, chưa thay thế JMH hoặc load test production.

## 9. Xác minh correctness trước khi đo tốc độ

Chạy sequential trước để tạo expected result. Sau đó chạy parallel và streaming rồi so sánh map kết quả:

~~~java
Map<Integer, Aggregate> expected = sequential(input);

Map<Integer, Aggregate> parallelResult =
    parallel(input, parallelExecutor, parallelism);

Map<Integer, Aggregate> streamingResult =
    streaming(input, streamExecutor);

if (!expected.equals(parallelResult)) {
    throw new AssertionError("Parallel output differs from sequential baseline");
}

if (!expected.equals(streamingResult)) {
    throw new AssertionError("Streaming output differs from sequential baseline");
}
~~~

Kiểm tra:
- Số device trong output.
- Count theo từng device.
- Sum theo từng device.
- Checksum theo từng device.
- Tổng count trên mọi device bằng input size.

### 9.1. Vì sao chỉ so tổng count là chưa đủ?

Một event bị mất và event khác bị xử lý hai lần có thể khiến tổng count vẫn bằng input size. So sánh map theo từng key và checksum giúp phát hiện nhiều lỗi hơn. Với hệ thống production, nên đối soát theo event ID hoặc sequence và kiểm tra duplicate/missing rõ ràng.

### 9.2. Reproducibility

Chạy cùng input nhiều lần:
- Sequential phải cho cùng expected result.
- Parallel phải cho cùng result dù task hoàn tất khác thứ tự.
- Streaming phải cho cùng result dù producer/consumer scheduling khác nhau.

Nếu kết quả thay đổi theo parallelism, hãy tìm shared mutable state, phép gộp không associative, timestamp/random không kiểm soát hoặc side effect lặp.

## 10. Đo elapsed time và throughput

Đo thời gian bằng System.nanoTime(). Input generation và executor creation nằm ngoài vùng đo.

~~~java
static long measureNanos(
        java.util.function.Supplier<Map<Integer, Aggregate>> operation,
        Map<Integer, Aggregate> expected,
        int iterations) {

    operation.get(); // warm-up

    List<Long> samples = new ArrayList<>();

    for (int i = 0; i < iterations; i++) {
        long started = System.nanoTime();
        Map<Integer, Aggregate> actual = operation.get();
        long elapsed = System.nanoTime() - started;

        if (!expected.equals(actual)) {
            throw new AssertionError("Output mismatch during measurement");
        }

        samples.add(elapsed);
    }

    Collections.sort(samples);
    return samples.get(samples.size() / 2);
}
~~~

Throughput gần đúng:

\[
Throughput = \frac{NumberOfEvents}{ElapsedSeconds}
\]

Nếu input có 100.000 event và một lần chạy mất 0,5 giây, throughput xấp xỉ 200.000 event/s.

Latency ở đây là elapsed time của cả lần xử lý dataset. Nó không phải latency per-event p99. Để đo p95/p99 từng event, cần instrument timestamp ở từng boundary hoặc dùng benchmark framework phù hợp.

### 10.1. Median và nhiều lần chạy

Dùng median của nhiều iteration để giảm ảnh hưởng của một lần chạy bất thường. Tuy vậy, vòng đo đơn giản này vẫn chịu ảnh hưởng của JIT, GC, CPU frequency, OS scheduling và thứ tự chạy benchmark.

Không xem kết quả một lần chạy là kết luận. Luân phiên thứ tự mode, chạy nhiều process fork và dùng JMH cho benchmark micro-level nghiêm túc.

## 11. Ghi nhận resource metrics

Với mỗi mode, ghi cùng các nhóm chỉ số:

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| CPU | Process CPU time/utilization | Mức CPU sử dụng |
| CPU | CPU time per event | Chi phí tính toán trung bình |
| Memory | Heap used và peak | Memory trong JVM |
| Memory | Allocation rate và GC pause | Chi phí tạo object/thu gom rác |
| Queue | Queue depth và oldest item age | Mức chờ trong pipeline |
| Streaming | Publisher lag, submit wait và subscriber demand | Tình trạng subscriber theo kịp |
| Parallel | Active worker, task queue và completion | Executor có bão hòa không |
| Output | Count, sum, checksum | Correctness |

Không phải mọi metric đều có API portable chung. Dùng JMX/JFR hoặc runtime metrics cho JVM; dùng executor instrumentation cho task queue; dùng metric của framework cho runner khi workload được triển khai trên engine thật.

Với SubmissionPublisher, có thể lấy ước lượng lag bằng estimateMaximumLag(). Đo thời gian quanh lời gọi submit để ước lượng thời gian producer phải chờ; đo số phần tử được request và số phần tử đã xử lý để hiểu demand. Đây là số đo quan sát, không phải phép đo latency từng event tại sink.

### 11.1. Cách đọc kết quả

- Parallel nhanh hơn nhưng CPU gần bão hòa: workload có thể CPU-bound và tận dụng nhiều core.
- Parallel chậm hơn: chunk quá nhỏ, merge overhead, contention hoặc parallelism vượt capacity.
- Streaming chậm hơn nhưng memory thấp và freshness tốt: chi phí dispatch được đổi lấy incremental processing và backpressure.
- Streaming buffer tăng liên tục: consumer không theo kịp producer hoặc demand không được phát đúng.
- Cả ba đều chậm: transform, dataset, CPU quota hoặc môi trường có thể là bottleneck.
- Kết quả khác nhau: correctness chưa đạt, không được dùng timing để kết luận.

## 12. Thiết kế thí nghiệm công bằng

Giữ cố định:
- Dataset và thứ tự input.
- Thuật toán normalize và aggregate.
- JVM/JDK version.
- CPU/memory quota.
- Warm-up policy.
- Số iteration.
- Điều kiện máy chạy.
- Kiểm tra output.

Chỉ thay đổi execution model hoặc một tham số được nghiên cứu. Ghi lại:
- Dataset size.
- Device count và key distribution.
- Parallelism và chunk count.
- Streaming buffer capacity và demand batch.
- Median elapsed time.
- Throughput.
- CPU/memory/GC.
- Queue depth và backpressure events.
- Correctness result.

### 12.1. Tránh benchmark sai

Không:
- Tạo input bên trong vùng đo cho một mode nhưng ngoài vùng đo cho mode khác.
- Chỉ đo một lần.
- Bỏ warm-up JIT.
- Dùng output không được đọc khiến JIT tối ưu bỏ computation.
- So sánh CPU-bound sequential với I/O-bound parallel.
- Dùng dataset khác nhau.
- Chỉ nhìn throughput mà bỏ latency và memory.
- Chạy các benchmark đồng thời trên cùng máy rồi so kết quả.
- Dùng một vòng nanoTime đơn giản thay cho JMH khi cần độ chính xác cao.

## 13. Thí nghiệm mở rộng

### 13.1. Thay đổi dataset size

Chạy với 1.000, 10.000, 100.000 và 1.000.000 event. Quan sát điểm mà chi phí task/stream setup bắt đầu được bù bởi lợi ích xử lý.

### 13.2. Thay đổi parallelism

Thử 1, 2, 4 và 8 worker. Vẽ throughput theo worker count. Nếu throughput ngừng tăng hoặc giảm, xem CPU saturation, memory bandwidth, merge và scheduling overhead.

### 13.3. Thay đổi chunk size

Thử số chunk bằng parallelism, 2 lần, 4 lần và 8 lần parallelism. Chunk nhỏ cải thiện load balance nhưng tăng số future và merge overhead.

### 13.4. Thay đổi streaming demand và buffer

Thử demand batch 1, 16, 64, 256; buffer capacity 32, 128, 256, 1024. Quan sát:
- Producer wait time.
- Subscriber lag.
- Memory.
- Throughput.
- Latency.
- Khả năng hấp thụ burst.

Buffer lớn có thể tăng throughput trong burst ngắn nhưng cũng giữ nhiều object hơn và tăng thời gian chờ trước khi phát hiện overload.

### 13.5. Thêm downstream chậm

Chèn một delay có kiểm soát vào bước xử lý streaming. Kiểm tra producer bị điều tiết thế nào khi subscriber yêu cầu chậm. Với parallel version, giới hạn executor queue/in-flight task để so sánh backpressure/admission control.

## 14. Bài kiểm tra âm và tình huống lỗi

Thêm các scenario:
1. Input rỗng: cả ba mode trả map rỗng.
2. Một device: count/sum/checksum phải khớp.
3. Nhiều device: key grouping đúng.
4. Duplicate event ID: xác định policy là reject, dedup hay tính cả hai; áp dụng giống nhau cho mọi mode.
5. Transform ném exception: lần chạy không được trả kết quả thành công một phần.
6. Executor từ chối task: parallel mode phải báo lỗi rõ.
7. Subscriber onError: streaming future phải hoàn tất exceptionally.
8. Subscriber chậm: publisher buffer không tăng vô hạn.
9. Cancellation: dừng nhận thêm dữ liệu theo contract.
10. Dataset lớn: memory không vượt budget.
11. Input đảo thứ tự: aggregate vẫn giống nhau vì phép gộp không phụ thuộc order.
12. Parallelism thay đổi: output không đổi.

Mục tiêu là kiểm tra cả correctness, error propagation, resource bound và recovery behavior.

## 15. Báo cáo kết quả

Dùng bảng sau để ghi số đo thực tế:

| Metric | Sequential | Parallel | Streaming |
| --- | ---: | ---: | ---: |
| Median elapsed time | Đo | Đo | Đo |
| Throughput | Đo | Đo | Đo |
| CPU utilization | Đo | Đo | Đo |
| Peak heap | Đo | Đo | Đo |
| Allocation/GC | Đo | Đo | Đo |
| Queue/buffer peak | Không áp dụng hoặc input iterator | Task queue | Publisher buffer |
| Backpressure wait | Không áp dụng | Rejection/admission | Submit/demand |
| Output equality | PASS/FAIL | PASS/FAIL | PASS/FAIL |

Không điền số liệu giả định như thể đã đo trên máy. Ghi môi trường, cấu hình và kết quả thực nghiệm sau khi chạy.

### 15.1. Mẫu kết luận

Một kết luận tốt trả lời:
- Mode nào nhanh nhất với dataset này?
- Chênh lệch có lớn hơn variance giữa các lần chạy không?
- Parallelism có cải thiện gần tuyến tính không?
- Streaming đổi throughput lấy memory/freshness/backpressure ra sao?
- Bottleneck ở CPU, scheduling, queue hay merge?
- Kết quả có giữ nguyên khi đổi input order và parallelism không?
- Mode nào phù hợp yêu cầu latency, memory và vận hành của workload?

Không kết luận một mô hình luôn nhanh hơn mô hình khác từ một dataset và một máy.

## 16. Tiêu chí nghiệm thu

- [ ] Cả ba mode dùng cùng immutable input dataset.
- [ ] Cả ba mode dùng cùng normalize và accumulate.
- [ ] Sequential tạo expected result.
- [ ] Parallel chia chunk và chạy bằng CompletableFuture.
- [ ] Parallel merge partial aggregate, không dùng shared mutable map.
- [ ] Streaming dùng Publisher/Subscriber và demand.
- [ ] Buffer streaming có capacity hữu hạn.
- [ ] Cả ba output map bằng nhau.
- [ ] Tổng count bằng số input event.
- [ ] Benchmark có warm-up và nhiều iteration.
- [ ] Ghi elapsed time và throughput cho từng mode.
- [ ] Ghi resource/queue metric có thể quan sát.
- [ ] Negative tests cho lỗi và cancellation.
- [ ] Báo cáo phân biệt streaming với parallelism.
- [ ] Không khẳng định benchmark đơn giản thay thế JMH/load test production.

## 17. Bài tập mở rộng

1. Thay transform CPU-bound bằng thao tác I/O giả lập có timeout; so sánh executor riêng cho I/O.
2. Chạy dataset key skew và đo thời gian chunk nếu phân vùng theo key.
3. Thêm partitioning theo device và merge kết quả theo partition.
4. Tạo nhiều subscriber và phân phối event theo key; bảo đảm cùng key có ordering cần thiết.
5. Thêm bounded queue trước CompletableFuture executor và xác định rejection policy.
6. Dùng JMH benchmark riêng normalize và Aggregate.plus.
7. Dùng JFR để so sánh allocation, CPU sample và thread park.
8. Đo producer wait khi SubmissionPublisher buffer đầy.
9. Inject subscriber failure và kiểm tra publisher/producer shutdown.
10. Chạy soak test và quan sát heap, GC, queue sau nhiều vòng.
11. So sánh map aggregate với columnar arrays cho workload có key cố định.
12. Viết báo cáo trade-off giữa throughput, latency, memory và complexity.

## 18. Câu hỏi tự kiểm tra

1. **Sequential là baseline vì sao?** Dễ kiểm chứng, không có scheduling/merge overhead và tạo expected result.
2. **Parallel version chia dữ liệu thế nào?** Chia thành chunk độc lập, mỗi future trả partial aggregate.
3. **Vì sao không dùng shared mutable map?** Tránh contention và race; merge partial result rõ ràng hơn.
4. **Phép merge cần tính chất nào?** Tính kết hợp; tính giao hoán nếu thứ tự merge thay đổi.
5. **CompletableFuture có tự giới hạn task không?** Không; cần executor/queue/in-flight policy.
6. **SubmissionPublisher làm gì?** Phát phần tử bất đồng bộ tới subscriber và quản lý buffer.
7. **request(n) có ý nghĩa gì?** Subscriber báo số phần tử có demand.
8. **Streaming có đồng nghĩa parallel không?** Không; ví dụ này xử lý callback của một subscriber tuần tự.
9. **Vì sao buffer phải hữu hạn?** Để giới hạn memory và làm lộ overload thay vì tích lũy vô hạn.
10. **Vì sao cần so sánh output trước timing?** Nhanh nhưng sai không phải tối ưu hợp lệ.
11. **Elapsed time có phải p99 event latency không?** Không; nó là thời gian cả dataset, cần instrument riêng cho latency từng event.
12. **Khi nào cần JMH?** Khi cần benchmark JVM/microbenchmark nghiêm túc với warm-up, fork và measurement được kiểm soát.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Sequential execution** | Thực thi tuần tự trên một luồng điều khiển |
| **Parallel execution** | Nhiều phần công việc chạy đồng thời trên nhiều resource |
| **Streaming execution** | Xử lý phần tử khi dữ liệu đến thay vì chờ toàn bộ batch |
| **CompletableFuture** | Abstraction biểu diễn kết quả hoàn tất trong tương lai |
| **Publisher** | Thành phần phát phần tử trong Reactive Streams |
| **Subscriber** | Thành phần nhận phần tử |
| **Subscription** | Hợp đồng request/cancel giữa publisher và subscriber |
| **Demand** | Số phần tử subscriber yêu cầu |
| **Backpressure** | Điều tiết upstream theo khả năng downstream |
| **Bounded buffer** | Buffer có capacity hữu hạn |
| **Chunk** | Một phần input được xử lý độc lập |
| **Partial aggregate** | Kết quả tổng hợp cục bộ của một chunk |
| **Merge** | Gộp partial result thành kết quả cuối |
| **Throughput** | Số event hoàn tất trên một đơn vị thời gian |
| **Elapsed time** | Thời gian từ bắt đầu đến kết thúc một lần chạy |
| **Warm-up** | Giai đoạn ổn định JIT, cache và runtime |
| **JMH** | Framework benchmark JVM |
| **Coordinated omission** | Sai lệch đo latency khi load generator giảm phát request lúc hệ thống chậm |

## 20. Kết luận

Dự án xử lý cùng một workload theo ba execution model. Sequential cung cấp baseline đơn giản; CompletableFuture chia công việc thành chunk và merge partial aggregate; Flow/SubmissionPublisher xử lý dữ liệu incrementally với demand và bounded buffer. Correctness được kiểm tra bằng cách so sánh toàn bộ aggregate theo device trước khi dùng timing để đánh giá.

Không có mode nào luôn nhanh nhất. Parallel có thể tăng throughput cho CPU-bound workload đủ lớn nhưng phải trả scheduling và merge overhead. Streaming hỗ trợ xử lý incrementally và backpressure nhưng không tự tạo parallelism. Sequential có thể hiệu quả với workload nhỏ. Hãy đo cùng input, cùng phép tính, warm-up rõ, nhiều iteration và resource metric; sau đó chọn execution model theo throughput, latency, memory, correctness và yêu cầu vận hành.
