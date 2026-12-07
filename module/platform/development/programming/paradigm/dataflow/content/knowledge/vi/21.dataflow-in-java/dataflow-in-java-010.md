# Quản lý Executor, hàng đợi tác vụ và số lượng công việc đang xử lý

Trong một chương trình dataflow viết bằng Java, các operator thường chạy trên nhiều thread và có thể gọi dịch vụ bên ngoài bất đồng bộ. Nếu source phát dữ liệu nhanh hơn tốc độ xử lý, tác vụ sẽ tích tụ trong queue hoặc dưới dạng các request chưa hoàn tất. Khi số lượng công việc tăng không giới hạn, ứng dụng có thể tiêu thụ hết heap, cạn connection, tăng latency và cuối cùng không thể tiếp nhận dữ liệu mới.

`Executor` tách nơi gửi tác vụ khỏi nơi thực thi. `ExecutorService` quản lý lifecycle của worker và cung cấp khả năng shutdown, submit và theo dõi kết quả. `ThreadPoolExecutor` cho phép kiểm soát số worker, queue, thread factory và chính sách khi quá tải. Tuy nhiên, giới hạn thread chưa đủ: một tác vụ có thể nằm trong queue hoặc đang chờ I/O rất lâu mà chưa chiếm CPU.

Bài học này giải quyết ba câu hỏi vận hành:

1. Có bao nhiêu task được thực thi đồng thời?
2. Có bao nhiêu task được phép chờ trong queue hoặc chờ dependency?
3. Khi đạt giới hạn, hệ thống phản hồi thế nào để upstream giảm tốc, retry có kiểm soát hoặc từ chối dữ liệu?

Mục tiêu là thiết kế một pipeline có **bounded concurrency**, **bounded buffering** và **backpressure rõ ràng**. Đây là nền tảng để ghép `CompletableFuture` hoặc Reactive Streams mà không tạo ra lượng công việc đang chờ vô hạn.

## 1. Phân biệt thread, task, queue và in-flight work

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thread | Luồng thực thi của JVM | Worker thread `dataflow-io-3` |
| Task | Đơn vị công việc được submit cho executor | Parse một event |
| Queue | Nơi giữ task đã submit nhưng chưa được worker chạy | `ArrayBlockingQueue` |
| In-flight work | Công việc đã được nhận nhưng chưa hoàn tất | Task đang chạy, đang chờ queue hoặc chờ response từ service |
| Concurrency limit | Giới hạn số công việc được phép hoạt động cùng lúc | Tối đa 64 request enrichment |
| Backpressure | Tín hiệu điều tiết khi downstream không theo kịp | Giảm demand hoặc tạm dừng đọc source |

Một thread có thể chạy nhiều task nối tiếp theo thời gian. Một task có thể tạo ra nhiều request bất đồng bộ. Một request có thể đã rời thread nhưng vẫn chưa hoàn tất. Vì vậy, chỉ nhìn số thread đang active sẽ không cho biết toàn bộ lượng công việc hệ thống đang gánh.

### Một pipeline có nhiều lớp buffering

```mermaid
flowchart LR
    S["Source"] --> Q1["Source / edge buffer"]
    Q1 --> E["Executor queue"]
    E --> W["Worker threads"]
    W --> R["Async requests in flight"]
    R --> D["Downstream service"]
```

Nếu mỗi lớp đều có queue riêng, tổng lượng dữ liệu chờ có thể lớn hơn nhiều so với capacity của từng queue. Ví dụ source buffer giữ 1.000 event, executor queue giữ 500 task và operator đang chờ 300 HTTP request. Cần xem tổng admission budget của pipeline thay vì chỉ giới hạn một queue.

### In-flight là gì?

Trong bài này, in-flight work là mọi đơn vị công việc đã được nhận vào một giai đoạn nhưng chưa đạt trạng thái terminal như success, rejected, failed hoặc cancelled. Tùy kiến trúc, nó có thể gồm:

- Task đang chờ trong executor queue;
- Task đang chạy trên worker;
- Request I/O đã gửi và đang chờ response;
- Completion stage đang chờ một dependency khác;
- Message đã nhận từ source nhưng chưa được ack/commit.

Định nghĩa này cần được ghi rõ cho từng operator để metric và giới hạn không đếm thiếu hoặc đếm trùng.

## 2. Vai trò của Executor và ExecutorService

`Executor` có một contract nhỏ: nhận một `Runnable` để thực thi. Caller không cần biết task chạy trên thread hiện tại, thread pool hay một cơ chế khác.

```java
Executor executor = command -> new Thread(command).start();
executor.execute(() -> process(event));
```

Ví dụ này minh họa abstraction nhưng không phù hợp production: mỗi task tạo thread mới, không giới hạn số thread và không quản lý lifecycle tập trung.

`ExecutorService` mở rộng contract với:

- `submit`: gửi task và nhận `Future`;
- `shutdown`: ngừng nhận task mới, cho task đã nhận hoàn tất;
- `shutdownNow`: yêu cầu dừng và trả về task chưa bắt đầu;
- `awaitTermination`: chờ executor kết thúc trong thời hạn;
- `invokeAll`/`invokeAny`: chạy nhóm task theo các semantics tương ứng.

`ThreadPoolExecutor` là implementation có thể cấu hình:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    corePoolSize,
    maximumPoolSize,
    keepAliveTime,
    TimeUnit.SECONDS,
    workQueue,
    threadFactory,
    rejectionHandler
);
```

Các tham số xác định worker tối thiểu/tối đa, thời gian giữ worker dư, queue nhận task, cách tạo thread và hành vi khi không thể nhận thêm task.

### Executor là tài nguyên có lifecycle

Executor thường được tạo ở application/composition root hoặc tại ranh giới operator có lifecycle rõ ràng. Không tạo một pool mới cho từng event. Nhiều operator có thể dùng chung pool nếu chúng có cùng đặc tính tải và chia sẻ được capacity; nếu không, nên tách pool để một workload không chiếm hết worker của workload khác.

## 3. ThreadPoolExecutor nhận task theo thứ tự nào?

Với `ThreadPoolExecutor`, quy trình nhận task tiêu chuẩn là:

1. Nếu số worker hiện có trong pool nhỏ hơn `corePoolSize` (kể cả worker idle), thử tạo worker mới chạy task.
2. Nếu đã đạt core size, thử đưa task vào `workQueue`.
3. Nếu queue không nhận được task, thử tăng worker tới `maximumPoolSize`.
4. Nếu không thể tạo thêm worker, gọi `RejectedExecutionHandler`.

```mermaid
flowchart TD
    A["execute(task)"] --> B{"workers < core?"}
    B -->|Yes| C["Start core worker"]
    B -->|No| D["Offer task to queue"]
    D --> E{"Queue accepted?"}
    E -->|Yes| F["Task waits in queue"]
    E -->|No| G{"workers < max?"}
    G -->|Yes| H["Start extra worker"]
    G -->|No| I["Reject task"]
```

Điều này có một hệ quả quan trọng: với queue không giới hạn, executor thường xếp task vào queue sau khi đạt core size, nên không có lý do tăng worker tới `maximumPoolSize`. Do đó, đặt `maximumPoolSize` lớn không bảo đảm pool tự mở rộng nếu queue là unbounded.

### Core pool và maximum pool

- `corePoolSize`: số worker cơ sở mà executor duy trì theo quy tắc pool;
- `maximumPoolSize`: giới hạn trên khi queue không thể nhận task;
- `keepAliveTime`: thời gian worker vượt core size có thể idle trước khi bị thu hồi;
- `allowCoreThreadTimeOut(true)`: cho phép cả core worker timeout khi idle, nếu cấu hình phù hợp.

`prestartAllCoreThreads()` có thể khởi động trước các core worker. Điều này giảm latency tạo thread ở đợt tải đầu nhưng tiêu thụ tài nguyên ngay cả khi chưa có task.

## 4. Chọn kích thước pool theo loại workload

Không có một kích thước pool đúng cho mọi operator. Cần phân biệt CPU-bound và I/O-bound.

### CPU-bound

Task CPU-bound chủ yếu tính toán, parse, encode hoặc transform. Nếu có nhiều thread hơn số core hữu dụng, các thread cạnh tranh CPU và tăng context switch.

Điểm bắt đầu thường là số core được cấp cho process hoặc xấp xỉ số core đó. Có thể thử N hoặc N+1 tùy GC, blocking ngắn và đặc điểm workload, sau đó đo throughput và latency.

### I/O-bound

Task I/O-bound dành nhiều thời gian chờ network, database hoặc file. Pool có thể cần nhiều worker hơn số core để một task chờ không làm CPU idle. Một heuristic thường dùng:

\[
threads \approx cores \times \left(1 + \frac{wait\ time}{compute\ time}\right)
\]

Đây chỉ là điểm khởi đầu. Nếu database chỉ chịu được 40 request đồng thời, tăng pool lên 500 thread không làm database xử lý nhanh hơn; nó chỉ tăng lượng request chờ và áp lực connection.

### Tách pool theo đặc tính công việc

| Pool | Workload | Giới hạn cần quan sát |
| --- | --- | --- |
| CPU pool | Parse, validate, transform, aggregate | CPU utilization, task duration |
| Blocking I/O pool | JDBC, SDK blocking, file/network blocking | Connection, remote concurrency, queue wait |
| Scheduler | Timeout, delayed retry, periodic task | Số timer, task delay, scheduler saturation |
| Control-plane pool | Checkpoint, coordination, metadata | Không để data task chiếm hết worker |

Không nhất thiết tạo pool riêng cho từng operator. Tách pool khi workload có đặc tính hoặc SLA khác nhau và việc cô lập mang lại lợi ích rõ.

### Virtual threads

Java 21 cung cấp virtual thread và `Executors.newVirtualThreadPerTaskExecutor()` cho workload blocking I/O. Virtual thread giảm chi phí thread chờ so với platform thread, nhưng không làm dịch vụ ngoài có thêm capacity và không tự giới hạn số request đang in-flight.

Khi dùng virtual threads, vẫn cần giới hạn admission/concurrency theo database, API hoặc tài nguyên đích. Không dùng số lượng virtual thread lớn làm lý do bỏ bounded queue hoặc bulkhead.

## 5. Queue: buffer hữu hạn và vô hạn

Queue tách tốc độ submit khỏi tốc độ worker xử lý. Nó hấp thụ burst ngắn, nhưng không thể giải quyết tình trạng input lâu dài nhanh hơn output.

### Các loại queue thường gặp

| Queue | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| `ArrayBlockingQueue` | Capacity cố định, mảng liên tục | Cần bounded queue và memory dễ dự đoán |
| `LinkedBlockingQueue(capacity)` | Linked nodes, có thể giới hạn capacity | Cần queue bounded, chấp nhận overhead node |
| `LinkedBlockingQueue()` | Capacity mặc định rất lớn (`Integer.MAX_VALUE`) | Tránh dùng như unbounded buffer trong workload không kiểm soát |
| `SynchronousQueue` | Không lưu phần tử; handoff trực tiếp | `offer` thất bại nếu không có consumer chờ; executor có thể tạo worker hoặc reject task |
| `PriorityBlockingQueue` | Lấy task theo priority, không có capacity mặc định hữu hạn | Cần ưu tiên nhưng phải tự kiểm soát admission |

### Vì sao unbounded queue nguy hiểm?

Giả sử source tạo 2.000 task/giây nhưng executor chỉ xử lý 1.200 task/giây. Queue tăng khoảng 800 task mỗi giây. Sau 10 phút, có thể có gần 480.000 task chờ. Nếu mỗi task giữ payload và closure trung bình 4 KB, riêng phần tham chiếu/dữ liệu liên quan đã tạo áp lực bộ nhớ đáng kể.

Unbounded queue biến overload thành latency và memory growth. Khi heap đầy, hệ thống có thể GC liên tục hoặc OOM thay vì báo quá tải sớm.

### Capacity theo thời gian chờ

Little's Law cho hệ thống ổn định:

\[
L = \lambda \times W
\]

Với queue, dùng dạng `Lq = λ × Wq`: Lq là số task trung bình đang chờ, λ là throughput trung bình và Wq là queue wait trung bình. Nếu muốn queue wait khoảng 200 ms ở tốc độ 500 task/giây, số task trung bình trong queue tương ứng khoảng 100. Đây là ước lượng ban đầu; cần tính burst, variance và headroom.

Queue capacity nên phản ánh thời gian chờ tối đa chấp nhận được, không chỉ lượng RAM có thể cấp. Queue lớn có thể làm task chờ lâu đến mức deadline đã hết trước khi worker bắt đầu.

### Queue theo số lượng chưa chắc giới hạn được memory

Nếu task có payload size khác nhau rất lớn, queue 1.000 task không có nghĩa memory luôn ổn định. Với payload lớn, hãy cân nhắc:

- Giới hạn cả số task và tổng byte được giữ;
- Đưa payload sang storage bền vững, queue chỉ giữ reference;
- Giới hạn kích thước event;
- Tránh capture object graph lớn trong lambda;
- Release buffer sau khi task hoàn tất/cancel.

## 6. Chính sách khi executor quá tải

Khi queue đầy và pool đạt maximum size, executor gọi `RejectedExecutionHandler`.

| Policy | Hành vi | Trade-off |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller biết ngay task không được nhận |
| `CallerRunsPolicy` | Thread submit tự chạy task | Có thể làm chậm producer, nhưng caller có thể bị block |
| `DiscardPolicy` | Bỏ task mới, không báo lỗi | Dễ mất dữ liệu nếu không có accounting |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới | Có thể loại task cũ quan trọng, retry có thể vẫn thất bại |
| Custom handler | Thực hiện logic riêng | Có thể tích hợp backpressure, metric hoặc durable handoff |

### Chọn policy theo semantics

- Với event không được phép mất, ưu tiên reject rõ ràng để caller có thể retry/điều tiết hoặc ghi durable queue.
- Với dữ liệu telemetry có thể bỏ theo policy, discard có thể hợp lệ nếu đếm và quan sát được số bị bỏ.
- `CallerRunsPolicy` có thể tạo feedback nếu submitter là producer có thể chậm lại. Không dùng tùy tiện trên event loop, thread điều phối hoặc thread xử lý callback vì nó có thể block thread quan trọng.
- `DiscardOldestPolicy` chỉ phù hợp khi semantics thực sự cho phép bỏ phần tử cũ và có cách đo/ghi nhận việc đó.

Không để rejection handler âm thầm bỏ event nghiệp vụ. Nếu drop được phép, phải là một phần của data contract và có metric rõ.

### Rejection không đồng nghĩa lỗi xử lý

Task bị reject nghĩa là executor chưa nhận task để thực thi. Nó khác với task đã chạy nhưng thất bại. Caller cần phân biệt:

- Admission rejected: chưa được nhận;
- Execution failed: đã chạy nhưng ném exception;
- Timed out: caller hết deadline, task có thể vẫn đang chạy;
- Cancelled: có yêu cầu hủy, nhưng việc dừng thực tế phụ thuộc task/service;
- Completed: kết quả đã sẵn sàng.

Phân biệt này rất quan trọng để tránh retry một task đã chạy thành công nhưng phản hồi bị mất.

## 7. Dùng Executor rõ ràng với CompletableFuture

`CompletableFuture` cho phép mô tả chuỗi xử lý bất đồng bộ. Executor quyết định nơi các continuation bất đồng bộ chạy.

```java
CompletableFuture<ParsedEvent> parsed =
    CompletableFuture.supplyAsync(
        () -> parse(rawEvent),
        cpuExecutor
    );

CompletableFuture<EnrichedEvent> enriched =
    parsed.thenCompose(event -> lookupAsync(event));

CompletableFuture<Output> output =
    enriched.thenApplyAsync(
        this::transformForSink,
        cpuExecutor
    );
```

Các quy tắc quan trọng:

- `supplyAsync`/`runAsync` không nhận executor sẽ dùng default async facility của `CompletableFuture`, thường là `ForkJoinPool.commonPool()`.
- `thenApply`, `thenCompose` và các continuation không có hậu tố `Async` có thể chạy trên thread hoàn thành stage trước đó hoặc thread đăng ký continuation nếu stage đã hoàn tất.
- `thenApplyAsync`/`thenComposeAsync` không truyền executor cũng dùng default async facility.
- Truyền executor rõ ràng giúp tách CPU work khỏi blocking I/O và tránh vô tình chiếm common pool.

### Không block worker bằng join/get

Mẫu dễ gây starvation:

```java
executor.submit(() -> {
    Result result = anotherFuture.join();
    write(result);
});
```

Nếu mọi worker trong pool đều block chờ future mà continuation của future cũng cần chính pool đó, không còn worker để chạy continuation. Đây là dạng thread starvation/deadlock.

Ưu tiên composition bằng `thenCompose`, `thenApply` và `whenComplete` để nối các stage. Chỉ block tại boundary được thiết kế rõ, chẳng hạn main thread chờ shutdown hoặc test thread chờ kết quả.

### Không đưa blocking I/O vào CPU pool

Nếu một task gọi JDBC hoặc HTTP client blocking trong CPU pool, worker CPU có thể bị giữ trong lúc chờ network. Các phép transform phía sau cũng phải chờ. Dùng pool riêng cho blocking I/O hoặc API client bất đồng bộ; giới hạn concurrency theo capacity của dependency.

## 8. Giới hạn tổng số công việc đang xử lý

Executor queue giới hạn task đang chờ thực thi, nhưng một operator có thể submit request bất đồng bộ rồi trả thread ngay. Vì vậy số request chưa hoàn tất có thể lớn hơn số worker rất nhiều.

Một bulkhead/semaphore giới hạn tổng số operation được phép tồn tại trong giai đoạn đó:

```mermaid
flowchart TD
    I["Incoming event"] --> A{"Acquire permit?"}
    A -->|No| R["Reject / signal backpressure"]
    A -->|Yes| S["Submit request"]
    S --> W["Wait for actual completion"]
    W --> F["Release permit"]
    F --> O["Emit result"]
```

### Semaphore cho blocking operation

Ví dụ sau giới hạn tổng số lookup đã được nhận, gồm cả task đang chạy và task đang chờ trong executor queue:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

record LookupInput(String id) {}
record LookupResult(String id, String value) {}

interface BlockingLookup {
    LookupResult fetch(LookupInput input) throws Exception;
}

final class BoundedLookup {
    private final BlockingLookup lookup;
    private final Executor ioExecutor;
    private final Semaphore permits;

    BoundedLookup(
        BlockingLookup lookup,
        Executor ioExecutor,
        int maxInFlight
    ) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.lookup = lookup;
        this.ioExecutor = ioExecutor;
        this.permits = new Semaphore(maxInFlight);
    }

    CompletionStage<LookupResult> submit(LookupInput input) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("lookup capacity is full")
            );
        }

        try {
            CompletableFuture<LookupResult> future =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return lookup.fetch(input);
                    } catch (Exception error) {
                        throw new CompletionException(error);
                    }
                }, ioExecutor);

            future.whenComplete((value, error) -> permits.release());
            return future.thenApply(value -> value);
        } catch (RejectedExecutionException rejected) {
            permits.release();
            return CompletableFuture.failedFuture(rejected);
        }
    }
}
```

`tryAcquire()` không block caller khi hết capacity; nó trả về lỗi admission để graph xử lý theo policy. Permit được release khi operation thực sự hoàn tất. Nếu executor từ chối task ngay lúc submit, permit cũng được trả lại.

Trong ví dụ, semaphore giới hạn cả task đang chạy và task nằm trong queue. Ví dụ cấu hình 16 worker, queue capacity 48 và `maxInFlight=64` tạo một admission budget tương ứng. Nếu có thêm một queue ở source hoặc edge, cần tính capacity tổng thể.

### Với client I/O bất đồng bộ

Nếu client trả về `CompletionStage` thay vì block thread, không cần chiếm I/O worker chỉ để chờ. Nhưng vẫn cần permit:

```java
CompletionStage<Response> callWithPermit(
    Request request,
    AsyncClient client,
    Semaphore permits
) {
    if (!permits.tryAcquire()) {
        return CompletableFuture.failedFuture(
            new RejectedExecutionException("remote concurrency limit reached")
        );
    }

    try {
        CompletionStage<Response> response = client.send(request);
        response.whenComplete((value, error) -> permits.release());
        return response.thenApply(value -> value);
    } catch (RuntimeException error) {
        permits.release();
        return CompletableFuture.failedFuture(error);
    }
}
```

Đây là snippet minh họa; các type `Request`, `Response` và `AsyncClient` do adapter ứng dụng định nghĩa. Permit được release khi stage của client kết thúc. Nếu client chỉ hoàn tất stage khi request thực sự dừng, phép đếm phản ánh đúng số request còn hoạt động.

### Timeout không tự động dừng công việc

Nếu gọi `orTimeout()` trên một future đại diện cho blocking task, future có thể hoàn tất exceptionally khi hết thời hạn trong khi callable vẫn tiếp tục chạy. Nếu permit được release theo future timeout, hệ thống có thể nhận thêm task dù operation cũ vẫn chiếm tài nguyên.

Hãy release permit khi underlying operation thực sự kết thúc hoặc khi client xác nhận đã hủy request. Deadline/timeout cần được truyền xuống service client để nó có thể dừng I/O nếu hỗ trợ.

## 9. Backpressure: điều tiết từ downstream về upstream

Backpressure là cơ chế để consumer báo cho producer biết khả năng tiếp nhận hiện tại. Khi worker queue hoặc in-flight limit gần đầy, upstream cần giảm tốc, dừng pull thêm dữ liệu hoặc giữ dữ liệu ở nguồn bền vững.

```mermaid
flowchart RL
    D["Downstream capacity"] -->|demand / permit| P["Operator"]
    P -->|request fewer events| S["Source"]
    S -->|bounded delivery| P
    P --> D
```

### Các cách điều tiết

- **Pull-based:** consumer yêu cầu thêm N item khi đã có capacity.
- **Reactive demand:** subscriber gọi `request(n)` để yêu cầu tối đa n item.
- **Pause/resume:** source connector tạm ngừng và tiếp tục đọc partition.
- **Bounded queue:** producer chỉ submit khi queue còn chỗ; queue đầy thì reject hoặc chờ theo policy.
- **Rate limiting:** giới hạn tốc độ theo thời gian, ví dụ số request/giây.
- **Concurrency limiting:** giới hạn số operation chưa hoàn tất cùng lúc.

Rate limit và concurrency limit giải quyết hai vấn đề khác nhau. Rate limit kiểm soát tần suất bắt đầu request; concurrency limit kiểm soát số request đang tồn tại. Cần cả hai nếu downstream có giới hạn theo cả QPS và số kết nối.

### Bounded queue là một phần của backpressure

Queue hữu hạn tạo điểm phát hiện overload. Nhưng nếu caller luôn submit và rejection bị bỏ qua, queue hữu hạn không đủ tạo backpressure. Caller phải xử lý kết quả admission bằng cách giảm demand, pause source, retry sau backoff hoặc ghi durable buffer.

### Backpressure qua nhiều stage

Nếu sink chậm, áp lực có thể truyền ngược qua operator:

1. Sink giảm tốc độ hoàn tất.
2. In-flight request tăng tới giới hạn.
3. Operator ngừng nhận thêm event hoặc báo không còn demand.
4. Edge buffer dần đầy.
5. Source pause/pull ít dữ liệu hơn.

Nếu source không thể pause, cần một policy khác như durable log, drop có kiểm soát hoặc scale capacity. Không thể tạo backpressure thật nếu producer không thể điều tiết và không có nơi lưu bền vững.

## 10. Reactive Streams và demand

Reactive Streams chuẩn hóa giao tiếp bất đồng bộ có backpressure qua các khái niệm `Publisher`, `Subscriber`, `Subscription` và `Processor`.

- `Publisher` phát dữ liệu;
- `Subscriber` nhận `onSubscribe`, `onNext`, `onError`, `onComplete`;
- `Subscription.request(n)` yêu cầu thêm tối đa n phần tử;
- `Subscription.cancel()` hủy subscription;
- `Processor` vừa là subscriber vừa là publisher.

### Demand là giới hạn phát, không phải số thread

Nếu subscriber gọi `request(32)`, publisher được phép phát tối đa 32 item theo demand hiện có cho đến khi có request mới. Nó không có nghĩa 32 thread chạy song song. Số item đang được xử lý song song còn phụ thuộc operator concurrency và runtime.

### Ví dụ khái niệm

```text
subscriber requests 32 items
publisher emits at most 32 items
operator processes within its concurrency limit
when capacity is available:
  subscriber requests more items
```

Trong một pipeline reactive, prefetch/buffer ở từng operator cũng cần giới hạn. Một operator có thể request trước nhiều item để tăng throughput; nếu mọi stage đều prefetch lớn, tổng buffer có thể tăng mạnh.

### Khi source không hỗ trợ pause

Một publisher hot hoặc callback source có thể phát dữ liệu độc lập với demand. Adapter phải chọn chính sách rõ:

- Buffer có capacity hữu hạn và báo overflow;
- Drop item theo semantics cho phép;
- Giữ dữ liệu trong broker/log bền vững;
- Tạm ngắt subscription hoặc upstream callback nếu nguồn hỗ trợ;
- Reject và phát tín hiệu lỗi để caller xử lý.

Không nên âm thầm chuyển backpressure thành unbounded buffer.

## 11. Queue capacity, in-flight limit và downstream capacity

Các giới hạn nên được thiết kế cùng nhau:

| Giới hạn | Bảo vệ điều gì? | Ví dụ |
| --- | --- | --- |
| Executor workers | Số task thực thi trên pool | 16 worker |
| Executor queue | Số task chờ worker | 48 task |
| In-flight permits | Số request/task đã nhận nhưng chưa hoàn tất | 64 operation |
| Connection pool | Số connection đồng thời | 32 connection |
| Reactive prefetch | Số item operator yêu cầu trước | 16 item |
| Source/edge buffer | Số event giữ giữa các stage | 128 event |

Các giới hạn không nên mâu thuẫn. Nếu in-flight permit cho phép 500 request nhưng connection pool chỉ có 32 connection, nhiều request sẽ chờ bên trong client/connection pool. Nếu queue đó không được quan sát, latency và memory vẫn tăng.

### Xác định bottleneck trước khi tăng capacity

Khi queue tăng, hãy kiểm tra:

- Worker có bận CPU hay đang block?
- Remote service có tăng latency hoặc rate limit?
- Connection pool có cạn?
- Một partition/key có skew?
- Output operator có chậm do serialization hoặc sink?
- Có retry storm làm tăng request gấp nhiều lần?

Tăng thread/queue khi bottleneck nằm ở database hoặc một hot key thường làm áp lực nặng hơn. Trước hết cần giới hạn admission và tìm stage chậm nhất.

## 12. Rejection, retry và durable handoff

Khi admission bị từ chối, retry ngay lập tức trên cùng thread thường tạo vòng lặp nóng: task bị reject, submit lại, lại reject. Điều này làm CPU tăng trong lúc downstream vẫn quá tải.

Chọn hành vi theo loại nguồn:

| Nguồn | Khi hết capacity | Hành động phù hợp |
| --- | --- | --- |
| Pull source | Chưa request thêm item | Chờ capacity rồi request tiếp |
| Broker có offset | Chưa ack/commit event | Pause partition hoặc retry sau backoff |
| Callback source có thể pause | Ngừng callback/registration tạm thời | Resume khi queue giảm |
| HTTP ingress | Không thể chờ lâu | Trả status quá tải/retry-after theo API contract |
| Telemetry có thể mất | Buffer ngắn rồi drop theo policy | Đếm dropped event và phát alert |
| Event nghiệp vụ quan trọng | Không drop âm thầm | Durable queue/outbox hoặc reject rõ ràng |

### Retry cần budget

Retry phải có maximum attempts, deadline, exponential backoff/jitter và concurrency limit riêng. Không để retry task chiếm toàn bộ pool của request mới. Có thể dùng retry scheduler riêng hoặc queue ưu tiên có quota, nhưng vẫn phải giới hạn số retry đang chờ.

### Durable handoff

Nếu source không thể pause đủ lâu, có thể ghi event vào broker/log hoặc storage bền vững trước khi xác nhận nhận dữ liệu. Durable handoff giúp hấp thụ burst lâu hơn memory queue, nhưng retention, disk capacity, consumer lag và replay semantics vẫn cần quản lý.

## 13. Cancellation, timeout và deadline

Một pipeline có giới hạn phải xử lý cả công việc không còn hữu ích. Ví dụ request của người dùng đã hết deadline nhưng task vẫn nằm trong queue; nếu vẫn chạy, nó chiếm capacity của request mới.

### Cancellation có tính hợp tác

`Future.cancel(true)` yêu cầu hủy và có thể interrupt thread đang chạy. Nhưng task phải kiểm tra interrupt hoặc gọi API có hỗ trợ cancellation thì mới dừng kịp. Với `CompletableFuture`, `cancel(true)` không bảo đảm interrupt underlying computation.

Đối với I/O:

- Dùng timeout/deadline ở HTTP/JDBC client;
- Dùng API cancellation của client nếu có;
- Không chỉ timeout future bên ngoài rồi giả định request đã dừng;
- Giữ permit tới khi operation thực sự kết thúc hoặc client xác nhận cancel.

### Deadline xuyên suốt pipeline

Một event có thể đi qua nhiều stage. Nếu mỗi stage tự đặt timeout đầy đủ, tổng thời gian có thể vượt SLA:

```text
End-to-end deadline: 2 seconds
  queue wait:          300 ms
  CPU transform:       100 ms
  remote lookup:       1,200 ms
  sink write:          700 ms
Total:                 2,300 ms  -> deadline exceeded
```

Truyền một deadline hoặc remaining budget qua các stage. Trước khi bắt đầu task trong queue, kiểm tra deadline còn hiệu lực; nếu đã hết, loại task khỏi công việc cần chạy và ghi nhận timeout/rejection phù hợp.

### Không retry task đã hết deadline

Nếu deadline đã hết, retry thường chỉ kéo dài queue và tăng tải. Chỉ retry khi remaining time đủ cho backoff, attempt và thời gian xử lý dự kiến.

## 14. ScheduledExecutorService và retry có trì hoãn

`ScheduledExecutorService` chạy task sau một khoảng delay hoặc theo chu kỳ. Nó phù hợp cho timeout, delayed retry và housekeeping nhỏ.

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(1);

ScheduledFuture<?> retry = scheduler.schedule(
    () -> submitAgain(event),
    500,
    TimeUnit.MILLISECONDS
);
```

Không dùng scheduler như một queue vô hạn chứa mọi retry. Nếu hàng trăm nghìn task cùng schedule retry, delayed queue có thể giữ nhiều object và retry dồn vào một thời điểm.

### Exponential backoff và jitter

Khoảng chờ có thể tăng theo cấp số nhân:

\[
delay_n = \min(cap,\ base \times 2^{n-1}) + jitter
\]

Jitter phân tán thời điểm retry để tránh nhiều worker cùng gọi lại dependency sau một outage.

### Scheduler phải nhẹ

Scheduled task nên chỉ quyết định thời điểm hoặc gửi tín hiệu tiếp tục. Không chạy blocking I/O dài trực tiếp trên scheduler thread. Hãy submit công việc thực tế sang pool phù hợp sau khi kiểm tra admission capacity.

### Hủy scheduled task

Giữ reference `ScheduledFuture` khi cần cancel retry đã không còn phù hợp. Với `ScheduledThreadPoolExecutor`, cân nhắc `setRemoveOnCancelPolicy(true)` để task đã cancel được loại khỏi delayed queue sớm hơn. Vẫn cần giới hạn số retry được schedule và đo queue size.

## 15. Quản lý lifecycle và shutdown

Executor là tài nguyên của ứng dụng. Nếu không shutdown đúng cách, worker thread có thể giữ JVM sống hoặc task bị bỏ dở khi deploy.

### Shutdown graceful

Một trình tự thường dùng:

1. Ngừng nhận event mới hoặc pause source.
2. Ngừng tạo retry mới và hủy timer không còn cần thiết.
3. Chờ các stage/in-flight operation hoàn tất trong deadline.
4. Gọi `shutdown()` để executor không nhận task mới.
5. Chờ `awaitTermination()` trong thời hạn.
6. Nếu hết hạn, gọi `shutdownNow()` và yêu cầu hủy công việc còn lại.
7. Khôi phục interrupt flag nếu thread điều phối bị interrupt.

Không gọi `shutdown()` ngay khi vẫn còn continuation cần submit sang executor đó. Hãy đóng source/admission trước, drain pipeline, rồi shutdown các pool theo dependency order.

### Ví dụ shutdown

```java
static void shutdownGracefully(
    ExecutorService executor,
    long timeout,
    TimeUnit unit
) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(timeout, unit)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(timeout, unit)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` chỉ yêu cầu dừng và interrupt worker; nó không thể ép một task bỏ qua interrupt hoặc dừng một thư viện blocking không hỗ trợ cancellation.

### Ownership của executor

Ghi rõ ai tạo và ai đóng executor:

- Application sở hữu pool dùng chung: application đóng khi dừng;
- Operator sở hữu pool riêng: operator đóng trong lifecycle close;
- Thư viện nhận executor từ caller: thư viện không tự shutdown executor đó;
- Adapter tạo client/pool riêng: adapter đóng đúng resource mà nó sở hữu.

Tránh để nhiều thành phần cùng nghĩ mình là owner rồi shutdown executor của nhau.

## 16. Ví dụ Java 17: pipeline với CPU pool, I/O pool và bounded in-flight

Ví dụ dưới đây thể hiện một pipeline có queue hữu hạn ở hai executor và giới hạn số lookup chưa hoàn tất. Service được truyền qua interface; caller nhận `CompletionStage` để ghép tiếp mà không block worker.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

record RawEvent(String id, String customerId, long amount) {}
record NormalizedEvent(String id, String customerId, long amount) {}
record EnrichedEvent(String id, String customerId, long amount, String tier) {}

interface BlockingCustomerService {
    String findTier(String customerId) throws Exception;
}

final class DataflowRuntime implements AutoCloseable {
    private final ThreadPoolExecutor cpuExecutor;
    private final ThreadPoolExecutor ioExecutor;
    private final Semaphore inFlight;
    private final BlockingCustomerService customerService;

    DataflowRuntime(
        int cpuWorkers,
        int cpuQueueCapacity,
        int ioWorkers,
        int ioQueueCapacity,
        int maxInFlight,
        BlockingCustomerService customerService
    ) {
        if (cpuWorkers <= 0 || ioWorkers <= 0
                || cpuQueueCapacity <= 0 || ioQueueCapacity <= 0
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("invalid capacity");
        }
        if (maxInFlight > ioWorkers + ioQueueCapacity) {
            throw new IllegalArgumentException(
                "maxInFlight must not exceed I/O workers plus queue capacity"
            );
        }
        this.customerService = java.util.Objects.requireNonNull(customerService);
        this.cpuExecutor = new ThreadPoolExecutor(
            cpuWorkers,
            cpuWorkers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(cpuQueueCapacity),
            namedFactory("dataflow-cpu"),
            new ThreadPoolExecutor.AbortPolicy()
        );
        this.ioExecutor = new ThreadPoolExecutor(
            ioWorkers,
            ioWorkers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(ioQueueCapacity),
            namedFactory("dataflow-io"),
            new ThreadPoolExecutor.AbortPolicy()
        );
        this.inFlight = new Semaphore(maxInFlight);
    }

    CompletionStage<EnrichedEvent> process(RawEvent raw) {
        CompletableFuture<NormalizedEvent> normalized;
        try {
            normalized = CompletableFuture.supplyAsync(
                () -> normalize(raw),
                cpuExecutor
            );
        } catch (RejectedExecutionException rejected) {
            return CompletableFuture.failedFuture(rejected);
        }

        return normalized.thenCompose(this::lookup);
    }

    private CompletionStage<EnrichedEvent> lookup(NormalizedEvent event) {
        if (!inFlight.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("in-flight limit reached")
            );
        }

        try {
            CompletableFuture<EnrichedEvent> operation =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        String tier = customerService.findTier(event.customerId());
                        return new EnrichedEvent(
                            event.id(), event.customerId(), event.amount(), tier
                        );
                    } catch (Exception error) {
                        throw new CompletionException(error);
                    }
                }, ioExecutor);

            operation.whenComplete((value, error) -> inFlight.release());
            // Return a dependent stage so caller cancellation does not release
            // the permit before the underlying blocking operation completes.
            return operation.thenApply(value -> value);
        } catch (RejectedExecutionException rejected) {
            inFlight.release();
            return CompletableFuture.failedFuture(rejected);
        }
    }

    private static NormalizedEvent normalize(RawEvent raw) {
        if (raw.id() == null || raw.customerId() == null) {
            throw new IllegalArgumentException("missing identity");
        }
        return new NormalizedEvent(
            raw.id().trim(),
            raw.customerId().trim().toUpperCase(java.util.Locale.ROOT),
            raw.amount()
        );
    }

    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
            task,
            prefix + "-" + sequence.incrementAndGet()
        );
    }

    @Override
    public void close() {
        shutdownGracefully(cpuExecutor, 10, TimeUnit.SECONDS);
        shutdownGracefully(ioExecutor, 10, TimeUnit.SECONDS);
    }

    private static void shutdownGracefully(
        ExecutorService executor,
        long timeout,
        TimeUnit unit
    ) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(timeout, unit)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(timeout, unit)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ sử dụng:

```java
BlockingCustomerService fakeService = customerId -> "GOLD";

try (DataflowRuntime runtime = new DataflowRuntime(
        4, 128,
        16, 48,
        64,
        fakeService
)) {
    CompletionStage<EnrichedEvent> result =
        runtime.process(new RawEvent("E-1", "C-7", 2500));

    result.thenAccept(System.out::println);
}
```

Ví dụ trên là Java 17. Các điểm cần chú ý:

- CPU pool có 4 worker và queue 128; I/O pool có 16 worker và queue 48.
- Semaphore giới hạn tối đa 64 lookup đã được nhận, tương ứng 16 worker + 48 queue slot.
- Executor dùng `AbortPolicy`; rejection trở thành failed stage để caller xử lý.
- Permit được release khi operation trên I/O executor hoàn tất, không phải ngay khi caller ngừng chờ.
- Caller cần drain các stage trước khi đóng runtime trong ứng dụng thật; đoạn `try` chỉ minh họa ownership/lifecycle và không thay thế quy trình stop source rồi drain.
- `customerService` phải có timeout ở client để một request không giữ worker/permit vô hạn.
- Ví dụ uppercase customer ID giả định domain không phân biệt hoa/thường; bỏ normalization đó nếu ID phân biệt case.

Đây là ví dụ khung, không phải một runtime dataflow hoàn chỉnh. Nó chưa triển khai source pause/resume, checkpoint, retry scheduler, metrics registry hoặc durable handoff.

## 17. Tuning pool và queue theo số đo

Không chọn pool size và queue capacity chỉ bằng cảm tính. Hãy bắt đầu từ SLA, tải đại diện và capacity của dependency, sau đó điều chỉnh từng tham số.

### Quy trình tuning

1. Đo baseline: throughput, p50/p95/p99 latency, CPU, memory, queue wait và remote service latency.
2. Xác định bottleneck: CPU, lock, connection, network, disk hay downstream service.
3. Chọn worker count theo loại workload và quota thực tế.
4. Đặt queue capacity theo thời gian chờ tối đa, memory budget và burst dự kiến.
5. Đặt in-flight limit không vượt capacity an toàn của dependency.
6. Chọn rejection/backpressure policy theo semantics dữ liệu.
7. Chạy load test với burst, slow consumer, timeout và failure.
8. Kiểm tra queue có trở về mức bình thường sau burst hay tiếp tục tăng.

### Tính queue budget minh họa

Giả sử:

```text
Target service rate:        400 tasks/second
Maximum queue wait target:  250 ms
Average queued tasks:       400 x 0.25 = 100
Initial queue capacity:     150 tasks (headroom for bursts)
```

Capacity 150 chỉ là giá trị thử ban đầu. Nếu task có payload lớn, service time biến động hoặc deadline ngắn, cần giảm capacity. Nếu burst thường xuyên kéo dài hơn khả năng drain, cần scale worker/dependency hoặc dùng durable buffer.

### Không tối ưu theo throughput đơn lẻ

Tăng queue có thể làm throughput nhìn ổn trong một khoảng ngắn nhưng p99 latency tăng mạnh. Tăng thread có thể tăng context switching hoặc làm database quá tải. Mục tiêu là throughput ổn định trong giới hạn latency, memory và dependency capacity.

## 18. Metrics và quan sát saturation

Một executor nên được quan sát như một tài nguyên có capacity hữu hạn.

### Metrics của ThreadPoolExecutor

| Metric | Ý nghĩa |
| --- | --- |
| `poolSize` | Số worker hiện tại |
| `activeCount` | Số worker đang thực thi task tại thời điểm lấy mẫu |
| `corePoolSize` / `maximumPoolSize` | Cấu hình giới hạn worker |
| `queue.size()` / `remainingCapacity()` | Số task đang chờ và chỗ còn trống |
| `taskCount` | Tổng số task đã được schedule theo bộ đếm của executor |
| `completedTaskCount` | Số task đã hoàn tất theo bộ đếm của executor |
| Rejection count | Số task bị từ chối, cần metric riêng trong handler |
| Queue wait duration | Thời gian từ submit đến lúc worker bắt đầu |
| Execution duration | Thời gian task thực thi |

`activeCount`, `queue.size()` và các bộ đếm của executor là số đo gần đúng tại thời điểm đọc; chúng không phải snapshot nguyên tử của toàn pool.

### Metrics của pipeline

- In-flight operation count và permit utilization;
- Số request đang chờ/đang chạy theo dependency;
- Connection pool active, idle, pending và timeout;
- Source lag, pause duration và số lần resume;
- Reactive demand, prefetch, buffer occupancy và overflow;
- Admission rejected, retry scheduled, retry exhausted và dropped event;
- End-to-end latency, queue wait và service latency;
- Throughput input/output và số event đang pending ack/commit.

### Cách đọc dấu hiệu

| Dấu hiệu | Khả năng cần điều tra |
| --- | --- |
| Queue tăng liên tục, worker active gần maximum | Arrival rate lớn hơn service rate |
| Queue nhỏ nhưng latency cao | Task block lâu hoặc dependency chậm |
| CPU thấp, I/O pool active cao | Worker chờ remote service/connection |
| CPU cao, queue tăng | CPU-bound stage không đủ capacity hoặc transform quá đắt |
| Rejection tăng nhưng queue không đầy lâu | Burst vượt admission budget hoặc queue drain nhanh theo đợt |
| Một task/partition lâu hơn nhiều phần còn lại | Hot key, skew hoặc dependency riêng bị chậm |
| Retry tăng cùng lúc với timeout | Retry storm có thể làm overload nặng hơn |
| In-flight thấp nhưng queue client tăng | Giới hạn đặt sai tầng hoặc có buffering ẩn trong client |

### Đo queue wait và execution time riêng

Latency tổng có thể tách:

\[
total\ latency = queue\ wait + execution\ time + downstream\ wait
\]

Gắn timestamp khi task được submit và khi bắt đầu chạy để đo queue wait. Gắn thêm timestamp ở lúc gọi dependency và lúc nhận response để phân biệt thời gian CPU với thời gian chờ I/O.

Đừng chỉ log mỗi event; dùng histogram/summary và tag theo operator, pool, dependency, partition hoặc workload class. Tránh dùng event ID làm metric label có cardinality cao.

## 19. Kiểm thử overload và backpressure

Đường chạy bình thường không chứng minh pool được cấu hình đúng. Cần kiểm tra cả lúc source nhanh hơn downstream và lúc dependency ngừng phản hồi.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Producer burst ngắn | Queue hấp thụ burst rồi drain về bình thường |
| Producer nhanh liên tục | Queue không vượt capacity; admission bị điều tiết |
| Remote service chậm | In-flight limit được giữ; memory không tăng không giới hạn |
| Executor queue đầy | Rejection được quan sát và caller xử lý đúng |
| Connection pool cạn | Request không chờ vô hạn; timeout và metrics hoạt động |
| Task ném exception | Completion stage thất bại; permit vẫn được release |
| Executor từ chối sau khi permit acquire | Permit được trả lại, không rò capacity |
| Caller cancel future | Underlying operation được xử lý theo cancellation contract; permit không được release quá sớm |
| Deadline hết khi task đang queue | Task hết hạn không chiếm tài nguyên sau khi bắt đầu |
| Shutdown khi còn task | Source ngừng nhận mới, task được drain hoặc hủy theo deadline |
| Một partition bị hot key | Task khác vẫn tiến triển; skew được quan sát |
| Retry sau outage | Backoff/jitter tránh dồn request vào dependency |

### Kiểm tra invariant

Trong test, có thể theo dõi số operation đồng thời lớn nhất:

```text
active = active + 1
maxObserved = max(maxObserved, active)
try:
    execute operation
finally:
    active = active - 1

assert maxObserved <= configuredLimit
assert active == 0 after all work completes
```

Counter test phải thread-safe, ví dụ `AtomicInteger`. Kiểm tra cả success, exception, rejection và cancellation để phát hiện permit leak hoặc release hai lần.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng unbounded queue | Latency và heap tăng không giới hạn | Queue hữu hạn và admission policy |
| Chỉ giới hạn thread | Async request vẫn có thể tăng vô hạn | In-flight limit/bulkhead |
| Đặt maximum pool lớn với unbounded queue | Pool thường không mở rộng quá core size | Dùng bounded queue hoặc thiết kế pool phù hợp |
| Dùng `newFixedThreadPool`/`newSingleThreadExecutor` mà không kiểm soát queue | Queue mặc định không có capacity hữu hạn thực tế | Tạo `ThreadPoolExecutor` với bounded queue |
| Dùng `newCachedThreadPool` cho tải không kiểm soát | Số platform thread có thể tăng rất lớn | Giới hạn worker/admission hoặc virtual thread kèm bulkhead |
| Chạy blocking I/O trên CPU pool | CPU worker bị giữ và stage khác starvation | Tách pool hoặc dùng async client |
| Gọi `join()` trong worker chờ stage cùng pool | Thread starvation/deadlock | Compose stage bất đồng bộ |
| Retry ngay khi bị reject | Busy loop và overload nặng hơn | Backoff, demand control và retry budget |
| Dùng `CallerRunsPolicy` trên event loop | Block thread điều phối | Reject hoặc signal backpressure không block |
| Timeout future rồi release permit sớm | Underlying request vẫn chạy ngoài budget | Release khi operation thực sự kết thúc |
| Cancel nhưng không xử lý interrupt | Task vẫn chiếm worker | Cancellation-aware client và cooperative task |
| Shutdown pool trước khi drain graph | Continuation bị reject, mất output | Stop source, drain, rồi shutdown theo dependency |
| Dùng scheduler làm retry queue vô hạn | Delayed task tích tụ | Giới hạn retry và durable handoff |
| Không đo queue wait | Không phân biệt queueing với execution chậm | Đo riêng queue wait và service time |

## 21. Bài tập tự kiểm tra

**Câu 1.** Vì sao `maximumPoolSize=100` không làm pool tăng tới 100 worker khi dùng queue không giới hạn?

*Đáp án:* Sau khi đạt `corePoolSize`, executor tiếp tục enqueue task. Queue không từ chối nên không có điều kiện để tăng worker tới maximum.

**Câu 2.** Một operator dùng `CompletableFuture` gửi 10.000 request rồi trả thread ngay. Vì sao pool 16 worker chưa đủ bảo vệ hệ thống?

*Đáp án:* Thread chỉ thực thi phần submit; 10.000 request có thể vẫn đang in-flight. Cần giới hạn concurrency/permit và queue admission riêng.

**Câu 3.** Khi nào `CallerRunsPolicy` có thể tạo backpressure và khi nào nguy hiểm?

*Đáp án:* Nó làm chậm producer nếu submitter có thể chạy task an toàn. Nó nguy hiểm trên event loop/control thread vì task có thể block thread quan trọng.

**Câu 4.** Vì sao rate limit không thay thế concurrency limit?

*Đáp án:* Rate limit giới hạn số request bắt đầu trong một khoảng thời gian; concurrency limit giới hạn số request chưa hoàn tất. Request chậm có thể tích tụ dù QPS không cao.

**Câu 5.** `CompletableFuture.orTimeout()` hoàn tất timeout. Có thể giả định underlying blocking call đã dừng và release permit không?

*Đáp án:* Không. Future có thể timeout trong khi callable vẫn chạy. Cần cancellation ở client/task và chỉ release capacity khi operation thực sự dừng.

**Câu 6.** Khi shutdown, tại sao cần stop source và drain stage trước khi shutdown executor?

*Đáp án:* Stage đang chạy có thể cần submit continuation sang executor. Shutdown quá sớm làm continuation bị reject và pipeline không hoàn tất dữ liệu đã nhận.

## Ghi nhớ

`Executor` quyết định nơi task chạy; worker count giới hạn số task dùng thread; bounded queue giới hạn số task chờ; in-flight limit giới hạn tổng operation chưa hoàn tất; backpressure điều tiết upstream khi downstream không còn capacity. Các giới hạn này phải khớp với connection pool, service quota, source buffer và SLA.

Với Java, hãy chọn `ThreadPoolExecutor` và queue hữu hạn theo workload, truyền executor rõ ràng cho `CompletableFuture`, tránh block worker bằng `join/get`, giới hạn request bằng semaphore/bulkhead và dùng Reactive Streams demand khi cần backpressure theo luồng. Khi quá tải, reject hoặc pause theo contract; khi shutdown, stop admission rồi drain. Đo queue wait, execution time, in-flight, rejection và downstream latency để tuning bằng số liệu thay vì chỉ tăng thread hoặc queue.
