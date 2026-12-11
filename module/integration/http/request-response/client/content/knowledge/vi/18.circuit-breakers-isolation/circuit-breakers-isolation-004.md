# Giới hạn hàng chờ và từ chối sớm khi quá tải

## 1. Bài toán: hàng chờ không thể làm hệ thống có thêm năng lực xử lý

Bài thuộc chương **Ngắt mạch và cô lập** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Một HTTP client tin cậy cần xây dựng request đúng, xác thực, đặt timeout, retry, quản lý kết nối và xử lý các tình huống mạng bất thường. Nhưng ngay cả khi từng request được cấu hình đúng, ứng dụng vẫn có thể sụp khi **số request đồng thời vượt khả năng xử lý** của thread pool, connection pool hoặc upstream.

Giả sử Order Service gọi Inventory API. Inventory chỉ xử lý ổn định 100 request/giây, nhưng trong một đợt cao điểm, Order Service phát 400 request/giây. Nếu ứng dụng cứ nhận tất cả và xếp vào một hàng chờ không giới hạn, request có thể nằm đợi nhiều giây hoặc nhiều phút. Trong thời gian đó, người dùng đã hết deadline, caller đã hủy, hoặc dữ liệu không còn hữu ích; nhưng request vẫn chiếm bộ nhớ và cuối cùng vẫn dồn tải sang Inventory.

**Giới hạn hàng chờ và từ chối sớm (bounded queue + fail-fast rejection)** là cách bảo vệ tài nguyên bằng cách đặt giới hạn rõ ràng cho số công việc đang chờ và số công việc đang chạy. Khi không còn chỗ, hệ thống từ chối có kiểm soát thay vì âm thầm nhận thêm việc.

Sau bài học, bạn có thể:

- Phân biệt hàng chờ ứng dụng, bulkhead, connection pool pending queue, rate limiter và circuit breaker.
- Chọn giới hạn đồng thời, queue capacity và thời gian chờ dựa trên throughput, latency và deadline.
- Dùng `ThreadPoolExecutor` với hàng chờ hữu hạn và chính sách từ chối rõ ràng.
- Cấu hình Resilience4j Bulkhead/ThreadPoolBulkhead và Reactor Netty connection pool.
- Phân biệt overload nội bộ với lỗi HTTP từ upstream, ánh xạ thành 429/503 theo hợp đồng.
- Tránh retry khi bị từ chối do quá tải, tránh `CallerRunsPolicy` trên event loop và tránh giữ công việc đã hết hạn trong queue.
- Kiểm thử burst load, queue saturation, cancellation và khả năng phục hồi sau khi upstream chậm.

**Phạm vi minh họa:** Java 17+, Spring Boot 3.x, Spring Framework 6.x, Resilience4j và Reactor Netty. API cấu hình cần đối chiếu với dependency/BOM cụ thể của dự án. Các con số trong ví dụ chỉ là điểm bắt đầu để đo, không phải cấu hình tối ưu chung.

## 2. Vì sao queue vô hạn làm sự cố nặng hơn?

Một hàng chờ hấp thụ burst ngắn khi tốc độ đến tạm thời cao hơn tốc độ xử lý. Nhưng nếu tốc độ đến liên tục lớn hơn năng lực xử lý, queue sẽ tăng không ngừng.

```mermaid
flowchart TD
    A[Request đến] --> B[Admission control]
    B --> C{Còn slot xử lý?}
    C -->|Có| D[Đang chạy / in-flight]
    C -->|Không| E{Còn chỗ trong bounded queue?}
    E -->|Có| F[Đưa vào queue hữu hạn]
    E -->|Không| G[Từ chối sớm]
    F --> H{Còn deadline khi được lấy ra?}
    H -->|Có| D
    H -->|Không| I[Hủy / loại bỏ công việc hết hạn]
    D --> J[HTTP upstream]
    G --> K[429 hoặc 503 theo hợp đồng]
```

Giả sử worker có thể xử lý 100 request/giây nhưng nhận liên tục 400 request/giây:

- Sau mỗi giây, lượng công việc mới đến tăng thêm khoảng 300 request so với năng lực xử lý.
- Nếu queue không giới hạn, số request đang chờ tăng mãi.
- Mỗi request chờ giữ context, object graph, tracing metadata, payload hoặc tài nguyên liên quan.
- Người dùng timeout rồi gửi lại; request cũ vẫn nằm trong queue, khiến một intent có thể tạo nhiều công việc.
- Khi upstream hồi phục, hàng loạt request cũ được phát ra cùng lúc, tạo **recovery surge** và làm upstream quá tải trở lại.

**Queue không tạo thêm throughput.** Nó chỉ thay đổi thời điểm xử lý request và hấp thụ dao động ngắn. Khi overload kéo dài, phải từ chối một phần công việc, giảm tải đầu vào, cache/fallback theo hợp đồng hoặc tăng năng lực xử lý thực tế.

### 2.1. Phân biệt các lớp hàng chờ

Một outbound HTTP call có thể chờ ở nhiều nơi:

| Lớp | Công việc đang chờ | Giới hạn cần quan tâm |
|---|---|---|
| Ingress/server request queue | Request inbound chưa được ứng dụng xử lý | Worker/request concurrency, server backlog và giới hạn kết nối |
| Application executor queue | Tác vụ blocking chờ worker thread | Queue capacity, thời gian chờ, deadline |
| Bulkhead semaphore | Caller chờ quyền vào vùng tài nguyên | Max concurrent calls, max wait |
| HTTP connection pool pending queue | Request chờ mượn connection | Max connections, pending acquire count/timeout |
| Event loop / reactive demand | Công việc hoặc signals cần được xử lý | Backpressure, concurrency, không blocking event loop |
| Message broker queue | Job bền vững chờ worker xử lý | Retention, consumer concurrency, lag, redelivery policy |

Không phải queue nào cũng có cùng mục tiêu. Queue trong executor giữ một `Runnable`; pending acquire trong connection pool giữ một yêu cầu xin socket; message broker lưu công việc bền vững để xử lý sau. Cần quan sát và giới hạn **từng lớp**, vì một queue hữu hạn ở application layer không ngăn queue khác vô hạn.

### 2.2. Queue có thể giữ request đã hết hạn

Ví dụ caller có deadline 800 ms. Request chờ trong executor 1.200 ms rồi mới được worker lấy ra. Nếu code vẫn gọi upstream, nó đang thực hiện một HTTP call mà caller không còn chờ kết quả. Kết quả có thể:

- Tốn connection và thread cho một response không còn ai sử dụng.
- Tạo side effect dù client đã nhận timeout.
- Kích hoạt retry của caller, trong khi công việc cũ vẫn chạy.
- Làm p95/p99 tăng thêm và khiến queue càng dài.

Vì vậy, **queue wait phải nằm trong deadline tổng**. Khi công việc bắt đầu chạy, kiểm tra thời gian còn lại; nếu hết hạn, bỏ qua HTTP call.

## 3. Admission control: quyết định nhận việc trước khi chiếm tài nguyên

**Admission control** là điểm quyết định một request có được phép đi vào vùng xử lý hay không. Một cơ chế đơn giản có ba trạng thái:

1. Có slot chạy: nhận và xử lý ngay.
2. Hết slot chạy nhưng queue còn chỗ và thời gian chờ phù hợp: nhận vào queue.
3. Hết slot và queue đã đầy, hoặc deadline không đủ: từ chối sớm.

Admission control nên đặt **trước** các tài nguyên đắt như blocking worker, HTTP connection, buffer lớn hoặc downstream request. Nếu chỉ phát hiện overload sau khi đã đọc toàn bộ request body hoặc tạo nhiều object, hệ thống vẫn phải chịu chi phí đã phát sinh.

### 3.1. Bounded queue khác unbounded queue

| Queue | Đặc điểm | Khi nào dùng |
|---|---|---|
| Unbounded queue | Không có giới hạn số phần tử; có thể tăng tới khi hết bộ nhớ | Chỉ phù hợp khi workload có ràng buộc ngoài đủ mạnh và đã chứng minh không thể tăng vô hạn; thường không phù hợp cho outbound overload |
| Bounded queue | Có capacity rõ; khi đầy sẽ từ chối hoặc áp dụng policy | Mặc định nên cân nhắc cho tác vụ HTTP blocking và các vùng tài nguyên hữu hạn |
| Synchronous handoff | Không lưu hàng chờ; worker rảnh mới nhận trực tiếp | Fail-fast mạnh, độ trễ dễ kiểm soát nhưng burst bị từ chối nhiều hơn |
| Durable queue | Lưu công việc bền vững ngoài process | Job bất đồng bộ có thể xử lý sau response; không phù hợp để che timeout của request/response đồng bộ |

**Đừng dùng queue bền vững để giả lập HTTP response đồng bộ.** Nếu nghiệp vụ thực sự có thể trả `202 Accepted` và xử lý sau, hãy thiết kế operation ID, trạng thái, retry, idempotency và endpoint tra cứu. Nếu người gọi cần kết quả trong 500 ms, đưa công việc vào broker rồi chờ consumer vẫn không giải quyết deadline.

### 3.2. Fail-fast không phải lúc nào cũng từ chối ngay lập tức

Có hai cách admission phổ biến:

- **Immediate rejection:** nếu không có slot thì từ chối ngay. Phù hợp endpoint có deadline ngắn, downstream đang quá tải hoặc không có giá trị khi chờ.
- **Short bounded wait:** cho phép chờ một khoảng nhỏ, ví dụ 20–50 ms, khi xác suất worker sắp rảnh cao và deadline còn đủ. Phải giới hạn số waiter và thời gian chờ.

Một queue hữu hạn có thể hấp thụ burst ngắn; thời gian chờ có giới hạn giúp tránh từ chối quá sớm khi chỉ có dao động nhỏ. Nhưng nếu caller đã hết ngân sách, chờ thêm là lãng phí.

## 4. Chọn queue capacity từ throughput và deadline

Một cách suy nghĩ ban đầu dựa trên **Little’s Law**:

```text
L = λ × W

L: số công việc trung bình trong hệ thống
λ: throughput (công việc/giây)
W: thời gian trung bình trong hệ thống (giây)
```

Nếu một pool xử lý 80 request/giây và mục tiêu chờ trong queue tối đa khoảng 100 ms, ước lượng sơ bộ số vị trí queue theo năng lực xử lý:

```text
μ ≈ 80 requests/second
Wq_budget = 0.1 second

Q ≈ μ × Wq_budget
  ≈ 80 × 0.1
  ≈ 8 waiting requests
```

Đây chỉ là **ước lượng ban đầu**, không phải định luật bảo đảm thời gian chờ tối đa. Little’s Law dùng quan hệ trung bình trong hệ thống ổn định; nó không cho p99 queue wait khi service time biến động mạnh, nhiều request có kích thước khác nhau hoặc một phần worker bị treo.

Nếu có 8 worker và thời gian xử lý trung bình 100 ms, năng lực lý thuyết gần 80 calls/giây. Queue 8 phần tử tương đương khoảng một nhịp công việc trung bình. Nhưng khi latency tăng lên 500 ms, throughput giảm còn khoảng 16 calls/giây; queue 8 lúc đó có thể làm thời gian chờ tăng đáng kể.

### 4.1. Queue phải phù hợp với deadline còn lại

Giả sử:

- Deadline end-to-end còn lại khi request tới outbound gateway: 300 ms.
- Dành 50 ms cho deserialize, mapping và trả response.
- Per-attempt timeout cần ít nhất 150 ms để có cơ hội hoàn tất.
- Queue wait tối đa còn có thể chịu: 100 ms.

Nếu 8 request đang đợi và worker xử lý 20 request/giây, queue wait ước lượng có thể khoảng 400 ms. **Không nhận request vào queue đó**, dù queue còn slot, vì request khó có thể hoàn thành trong deadline.

Quy tắc admission có thể diễn đạt:

```text
remaining_budget
  > estimated_queue_wait
  + minimum_useful_attempt
  + response_reserve

Nếu không thỏa: reject hoặc dùng fallback được hợp đồng cho phép.
```

Không nhất thiết phải tính queue wait chính xác cho từng request; có thể dùng giới hạn bảo thủ dựa trên queue depth, service-time EWMA/percentile và số worker khả dụng. Nếu không có ước lượng đáng tin cậy, **giới hạn thời gian chờ ngắn và kiểm tra deadline khi task bắt đầu**.

### 4.2. Queue size lớn có thể làm p99 xấu đi

Tăng queue capacity thường làm tỷ lệ từ chối tức thời giảm, nhưng có thể làm:

- Queue wait và p99 latency tăng.
- Nhiều request hết deadline trước khi được xử lý.
- Số request đã bị caller timeout nhưng vẫn đang chờ tăng.
- Heap usage và GC pressure tăng.
- Khi upstream hồi phục, backlog được xả ra gây burst thứ hai.

Đánh giá capacity theo **latency distribution, deadline và cost của mỗi queued task**, không theo mục tiêu “không bao giờ trả 503”.

## 5. Blocking HTTP client: ThreadPoolExecutor với queue hữu hạn

Khi dùng JDK HttpClient blocking, Spring RestClient hoặc Feign đồng bộ, có thể cô lập outbound calls vào một executor chuyên biệt. Ví dụ dưới đây dùng 8 worker và tối đa 16 task chờ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

ThreadFactory threadFactory = new ThreadFactory() {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "inventory-http-" + sequence.incrementAndGet());
        thread.setDaemon(false);
        return thread;
    }
};

ThreadPoolExecutor inventoryExecutor = new ThreadPoolExecutor(
        8,                         // corePoolSize
        8,                         // maximumPoolSize
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(16), // bounded queue
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Ý nghĩa:

- Tối đa 8 task được thực thi đồng thời trong executor này.
- Tối đa 16 task chờ trong queue.
- Task thứ 25 (khi cả 8 worker bận và 16 slot queue đầy) bị từ chối bằng `RejectedExecutionException`.
- `AbortPolicy` làm overload hiển thị ngay cho caller để ánh xạ theo hợp đồng.
- Executor riêng cho Inventory giúp sự cố của Inventory không chiếm toàn bộ worker dùng cho Pricing hoặc Payment.

Trong ứng dụng Spring, đăng ký executor thành bean có lifecycle shutdown rõ ràng. Nếu cần chờ worker kết thúc có kiểm soát, triển khai shutdown/await termination phù hợp; không tạo executor trong từng request.

### 5.1. Gửi task và ánh xạ rejection

Ví dụ gateway trả `CompletableFuture`:

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public final class InventoryAsyncGateway {
    private final ThreadPoolExecutor executor;
    private final BlockingInventoryClient client;

    public InventoryAsyncGateway(
            ThreadPoolExecutor executor,
            BlockingInventoryClient client) {
        this.executor = executor;
        this.client = client;
    }

    public CompletableFuture<Stock> getStock(
            String sku, Duration remainingBudget) {

        // Tạo mốc trước khi submit để thời gian nằm trong queue
        // cũng tiêu thụ cùng ngân sách của operation.
        long deadline = System.nanoTime() + remainingBudget.toNanos();
        try {
            return CompletableFuture.supplyAsync(() -> {
                long left = deadline - System.nanoTime();

                if (left <= 0) {
                    throw new DeadlineExceededException();
                }

                // Adapter phải áp timeout còn lại vào HTTP request thật.
                return client.getStock(sku, Duration.ofNanos(left));
            }, executor);
        } catch (RejectedExecutionException rejected) {
            return CompletableFuture.failedFuture(
                    new OutboundOverloadedException(
                            "Inventory outbound capacity is full",
                            rejected));
        }
    }
}
```

Đây là mẫu minh họa ranh giới admission. Trong ứng dụng thật:

- Tạo deadline ở **đầu operation**, trước khi vào executor, và truyền cùng deadline qua các tầng. Mẫu trên nhận `remainingBudget` từ caller rồi tạo mốc cục bộ tương ứng.
- Khi task bắt đầu, tính lại thời gian còn lại; không dùng nguyên budget cũ sau thời gian nằm trong queue.
- `BlockingInventoryClient` phải áp timeout vào HTTP transport; nếu chỉ truyền `Duration` vào Java adapter mà không dùng nó để cấu hình request, giới hạn không có tác dụng.
- Bắt rejection ở đúng ranh giới, không catch `Exception` rộng rồi chuyển thành giá trị stock bằng 0.
- `CompletableFuture.supplyAsync` có thể ném `RejectedExecutionException` ngay khi submit; do đó try/catch cần bao quanh thao tác submit.
- Hủy `CompletableFuture` không bảo đảm task blocking đã dừng. Nếu cần cancellation có kiểm soát, phải nối cancel tới `Future`/task và transport; không coi việc caller hết chờ là I/O đã kết thúc.

### 5.2. Vì sao không dùng `CallerRunsPolicy` một cách tùy tiện?

`CallerRunsPolicy` yêu cầu thread gọi thực thi task khi executor đầy. Cách này đôi khi tạo backpressure tự nhiên cho producer đồng bộ, nhưng với HTTP server có event loop hoặc thread nhạy thời gian, nó có thể khiến:

- Netty event-loop chạy blocking HTTP call.
- Thread xử lý request inbound bị chặn lâu.
- Các request khác trên cùng event loop không được xử lý.
- Overload của một upstream lan sang các API khác.

Đặc biệt **không dùng CallerRunsPolicy trên Reactor Netty event-loop** khi task có blocking I/O. Với Spring MVC, caller có thể là servlet worker; vẫn phải đánh giá nguy cơ cạn servlet threads và không để rejection policy che overload.

`DiscardPolicy`/`DiscardOldestPolicy` cũng không phù hợp cho nghiệp vụ request/response cần kết quả: task bị bỏ có thể không hoàn tất future hoặc caller không biết công việc đã bị loại. Nếu chủ động drop, phải có một contract rõ ràng và hoàn tất trạng thái caller bằng lỗi tương ứng.

### 5.3. Queue wait cũng ăn deadline

Task chỉ nên gọi HTTP nếu còn đủ ngân sách:

```java
long remainingNanos = deadlineAtNanos - System.nanoTime();
if (remainingNanos <= minimumUsefulAttempt.toNanos()) {
    throw new DeadlineExceededException();
}
Duration requestTimeout = Duration.ofNanos(remainingNanos);
return jdkHttpClient.send(
        requestWithTimeout(requestTimeout),
        HttpResponse.BodyHandlers.ofString());
```

Đoạn trên là ý tưởng áp dụng cho JDK HttpClient; cần xây request mới với `.timeout(requestTimeout)` trước khi gọi `send`. Nếu task đã chờ queue 250 ms trong budget 300 ms, không nên gửi một HTTP request mới chỉ vì executor cuối cùng có worker rảnh.

**Task hết hạn trước khi chạy** nên bị loại khỏi queue nếu có cơ chế quản lý task cụ thể. Với `ThreadPoolExecutor`, có thể giữ `FutureTask`/`Runnable` tham chiếu để gọi `remove(task)` hoặc gọi `purge()` để dọn các FutureTask đã cancel. Không giả định `CompletableFuture.cancel()` tự động xóa task khỏi `ArrayBlockingQueue` hoặc dừng HTTP request đang chạy.

## 6. Resilience4j Bulkhead: giới hạn đồng thời ở ranh giới dependency

Bulkhead cô lập tài nguyên của từng dependency để một dịch vụ chậm không chiếm hết tài nguyên của toàn ứng dụng. Resilience4j cung cấp hai kiểu thường gặp:

- **SemaphoreBulkhead:** giới hạn số lời gọi đồng thời bằng semaphore; không tạo worker thread riêng.
- **ThreadPoolBulkhead:** có executor/worker pool và queue hữu hạn để cô lập tác vụ blocking.

### 6.1. Semaphore bulkhead và từ chối sớm

Ví dụ cấu hình Java:

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(20)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead inventoryBulkhead = Bulkhead.of("inventory", config);
```

Khi có tối đa 20 permits, call mới được phép đi vào. Khi hết permits, `maxWaitDuration(Duration.ZERO)` khiến caller bị từ chối ngay thay vì chờ thêm. Đây là **giới hạn in-flight**, không phải một queue hữu hạn 20 task chờ. Nếu muốn chờ, cấu hình max wait phải ngắn và vẫn tính vào deadline; semaphore waiters không thay thế một queue công việc có capacity/metrics riêng.

Dùng decorator hoặc `executeSupplier` tùy API Resilience4j đã khóa:

```java
Stock stock = inventoryBulkhead.executeSupplier(
        () -> blockingInventoryClient.getStock(sku));
```

Nếu bulkhead đầy, Resilience4j thường ném `BulkheadFullException`. Ánh xạ nó thành lỗi overload có kiểu rõ ràng; không retry ngay cùng dependency vì việc đó chỉ tạo thêm request cạnh tranh permit.

### 6.2. ThreadPoolBulkhead với queue capacity

Nếu cần chạy blocking calls trên pool riêng, cấu hình ThreadPoolBulkhead:

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.ThreadPoolBulkhead;
import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;

ThreadPoolBulkheadConfig config = ThreadPoolBulkheadConfig.custom()
        .coreThreadPoolSize(8)
        .maxThreadPoolSize(8)
        .queueCapacity(16)
        .keepAliveDuration(Duration.ofSeconds(20))
        .build();

ThreadPoolBulkhead inventoryBulkhead =
        ThreadPoolBulkhead.of("inventory", config);
```

`queueCapacity(16)` giới hạn task đang chờ trong bulkhead pool. Khi worker và queue đều bận, việc submit bị từ chối (thường qua `BulkheadFullException` hoặc lỗi tương ứng của phiên bản tích hợp). Dùng API `submit`/`executeSupplier` theo version; ví dụ:

```java
java.util.concurrent.CompletionStage<Stock> result =
        inventoryBulkhead.submit(
                () -> blockingInventoryClient.getStock(sku));
```

**Chú ý:** ThreadPoolBulkhead là cơ chế cô lập **blocking task**. Không bọc một pipeline WebClient non-blocking vào ThreadPoolBulkhead chỉ để tăng thread count. Với reactive I/O, dùng giới hạn concurrency/backpressure và connection pool phù hợp.

### 6.3. Bulkhead, queue và circuit breaker giải quyết việc khác nhau

| Cơ chế | Câu hỏi nó trả lời | Ví dụ hành vi |
|---|---|---|
| Bounded queue | Có bao nhiêu task được phép chờ? | Tối đa 16 task pending. |
| Bulkhead | Có bao nhiêu call được phép chiếm tài nguyên đồng thời? | Tối đa 20 call đang chạy. |
| Circuit breaker | Dependency có đang thất bại nhiều đến mức nên ngừng gọi tạm thời? | Mở mạch sau ngưỡng lỗi, trả lỗi/fallback nhanh. |
| Rate limiter | Trong một đơn vị thời gian, có bao nhiêu call được phép bắt đầu? | Tối đa 100 call/giây. |
| Retry | Khi lỗi tạm thời, có nên thực hiện attempt khác? | Tối đa 2 retries, backoff và deadline. |
| Timeout | Một bước được phép chờ bao lâu? | Attempt tối đa 300 ms, toàn operation 800 ms. |

Các cơ chế này có thể phối hợp nhưng không thay thế nhau. Ví dụ circuit breaker đóng (CLOSED) vẫn có thể quá tải vì concurrency; bulkhead có thể từ chối khi mạch chưa mở; rate limiter có thể chặn lưu lượng dù queue còn chỗ.

## 7. WebClient và Reactor Netty: giới hạn pending connection acquire

WebClient non-blocking không cần một worker thread riêng cho mỗi request, nhưng vẫn có giới hạn connection pool và tài nguyên upstream. Với Reactor Netty, `ConnectionProvider` cho phép giới hạn số connection, số pending acquire và thời gian chờ lấy connection.

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class InventoryWebClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(100))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            ConnectionProvider inventoryPool) {

        HttpClient httpClient = HttpClient.create(inventoryPool);

        return builder
                .baseUrl("https://inventory.example.com")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

Ý nghĩa:

- `maxConnections(40)`: giới hạn số connection được pool cấp phát theo pool key/host và cấu hình provider.
- `pendingAcquireMaxCount(80)`: giới hạn số yêu cầu đang chờ connection. Khi vượt giới hạn, acquisition bị từ chối.
- `pendingAcquireTimeout(100ms)`: giới hạn thời gian chờ một connection rảnh.
- `destroyMethod = "dispose"`: giải phóng provider khi Spring context shutdown.

Các giới hạn trên **không đồng nghĩa chỉ có tối đa 40 publisher đang tồn tại**. Publisher có thể chờ trước khi acquire, có thể chạy trên nhiều endpoint/pool key, hoặc nằm trong queue ở tầng ứng dụng. Cần kiểm soát concurrency của pipeline nữa.

### 7.1. Giới hạn số HTTP calls đang chạy bằng `flatMap` concurrency

Khi xử lý một danh sách items, `flatMap` có tham số concurrency để giới hạn số inner publishers được subscribe đồng thời:

```java
Flux<Stock> stocks = Flux.fromIterable(skus)
        .flatMap(
                sku -> inventoryWebClient.get()
                        .uri("/stock/{sku}", sku)
                        .retrieve()
                        .bodyToMono(Stock.class),
                24 // tối đa 24 inner publishers đang active
        );
```

Con số 24 là giới hạn concurrency của `flatMap` trong pipeline này, không phải giới hạn toàn hệ thống. Nếu có 10 subscriptions đồng thời, mỗi subscription có concurrency 24, tổng active calls có thể lớn hơn 24. Khi cần quota global theo upstream, dùng bulkhead/reactive semaphore hoặc admission control dùng chung.

`limitRate` điều chỉnh demand/prefetch giữa các publishers; nó hữu ích cho backpressure nhưng **không phải lúc nào cũng là giới hạn trực tiếp số HTTP calls đồng thời**. Với outbound calls được tạo trong `flatMap`, hãy dùng concurrency parameter và kiểm tra số subscriptions thực tế.

### 7.2. Không block event loop để chờ queue

WebClient được thiết kế non-blocking. Không gọi `.block()` trên Netty event-loop để chờ một slot, semaphore hoặc HTTP response. Nếu event loop bị block:

- Nhiều connection/response trên cùng event loop bị chậm.
- Queue pending tăng dù CPU có thể chưa cao.
- Timeout xuất hiện dây chuyền và tạo thêm retries.
- Một dependency có thể làm các endpoint khác cùng event loop bị ảnh hưởng.

Nếu phải gọi thư viện blocking, cô lập nó bằng bounded executor/bulkhead và giới hạn concurrency. Đừng dùng `boundedElastic` như một queue vô hạn; cấu hình scheduler, concurrency và backlog theo version, đồng thời kiểm tra giới hạn tài nguyên.

## 8. Từ chối sớm ở HTTP API: 429 hay 503?

Khi không nhận thêm được công việc, response cần phản ánh nguyên nhân phù hợp với hợp đồng API:

- **429 Too Many Requests:** thường phù hợp khi caller/tenant vượt rate limit hoặc quota được áp dụng theo caller.
- **503 Service Unavailable:** phù hợp khi dịch vụ hiện không đủ năng lực hoặc dependency nội bộ quá tải và request không thể được xử lý.
- **504 Gateway Timeout:** khi gateway không nhận được response kịp từ upstream trong vai trò gateway; không phải mã mặc định cho queue đầy trước khi gọi upstream.
- **409 Conflict:** dành cho xung đột trạng thái nghiệp vụ, không nên dùng làm mã chung cho mọi rejection kỹ thuật.

Một API có thể chọn cách ánh xạ khác theo contract, nhưng phải nhất quán và có tài liệu. Không trả 200 với payload “busy” nếu client không được thiết kế để hiểu trạng thái đó.

### 8.1. Ví dụ ánh xạ rejection trong Spring MVC

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OverloadExceptionHandler {

    @ExceptionHandler(OutboundOverloadedException.class)
    ResponseEntity<ProblemDetail> overloaded(
            OutboundOverloadedException error) {

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Inventory dependency is temporarily at capacity.");

        body.setTitle("Outbound capacity exhausted");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "1")
                .body(body);
    }
}
```

Ví dụ dùng `Retry-After: 1` chỉ hợp lý nếu service có cơ sở để khuyến nghị caller thử lại sau khoảng một giây. Nếu queue đầy và upstream đang quá tải kéo dài, `Retry-After` quá ngắn có thể khiến mọi caller retry cùng lúc. Có thể trả header theo trạng thái hệ thống hoặc bỏ nếu không thể ước lượng. Với per-tenant rate limit, 429 thường hợp hơn.

`ProblemDetail` thuộc Spring Framework 6; nếu phiên bản thấp hơn, dùng DTO lỗi theo hợp đồng. Không đưa tên host nội bộ, stack trace, pool details hoặc thông tin credential vào body public.

### 8.2. WebFlux: ánh xạ lỗi overload mà không block

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.server.ServerResponse;
import reactor.core.publisher.Mono;

Mono<ServerResponse> handleOverload(Throwable error) {
    if (error instanceof OutboundOverloadedException) {
        return ServerResponse.status(HttpStatus.SERVICE_UNAVAILABLE)
                .bodyValue("Temporarily unavailable");
    }
    return Mono.error(error);
}
```

Đây là helper minh họa cho functional endpoint. Với annotation controller, có thể dùng `@ExceptionHandler` trả `Mono<ResponseEntity<...>>`. Điểm quan trọng là rejection phải trở thành lỗi có kiểu rõ ràng và được ánh xạ ở biên HTTP; không block để đợi queue trống.

## 9. Retry khi queue đầy thường làm overload tệ hơn

Giả sử Inventory pool đã đầy. Caller nhận 503, rồi retry ngay sau 10 ms. Hàng trăm caller cùng làm như vậy sẽ tạo thêm một đợt burst. Nếu retry được cấu hình ở nhiều tầng, lượng request có thể nhân lên nhanh hơn năng lực phục hồi.

**Không retry rejection cục bộ ngay lập tức.** Đây là dấu hiệu ứng dụng đã hết năng lực admission hiện tại. Hành động phù hợp thường là:

1. Trả lỗi overload nhanh, có thể kèm `Retry-After` nếu có căn cứ.
2. Để caller retry theo exponential backoff + jitter, chỉ khi operation có thể retry an toàn.
3. Áp rate limit hoặc retry budget để giới hạn tổng traffic quay lại.
4. Khi upstream phục hồi, tăng tải từ từ thay vì xả queue cũ cùng lúc.
5. Không giữ retries trong cùng queue đang đầy; nếu phải lên lịch retry, cần ngân sách và hàng chờ riêng có giới hạn.

**Circuit breaker mở** cũng thường trả lỗi/fallback nhanh. Không đưa request vào queue chờ cho đến khi circuit đóng nếu deadline của request ngắn; khi mạch half-open, chỉ một lượng probe nhỏ nên được phép thử.

## 10. Cô lập theo dependency và tenant

Một pool chung cho Inventory, Pricing và Payment có thể khiến Inventory chậm chiếm hết worker/connection, làm Payment cũng thất bại dù Payment đang khỏe. **Bulkhead theo dependency** tạo ranh giới tài nguyên:

```mermaid
flowchart TD
    A[Order Service] --> B[Admission control]
    B --> C[Inventory bulkhead]
    B --> D[Pricing bulkhead]
    B --> E[Payment bulkhead]
    C --> F[Inventory HTTP pool]
    D --> G[Pricing HTTP pool]
    E --> H[Payment HTTP pool]
```

Ví dụ:

| Dependency | Worker/active cap | Queue cap | Lý do |
|---|---:|---:|---|
| Inventory | 8 | 16 | Nhiều GET ngắn, chịu được burst ngắn |
| Pricing | 6 | 8 | Latency biến động, không muốn backlog dài |
| Payment | 4 | 0 hoặc rất nhỏ | Side effect nhạy cảm; fail-fast và idempotency/operation status |
| Reporting | 2 | 4 | Request dài, không để chiếm tài nguyên giao dịch |

Các số chỉ minh họa. Không lấy bảng làm cấu hình production mà không đo SLO, latency, throughput và quota upstream.

### 10.1. Tenant fairness

Nếu một tenant gửi 90% lưu lượng, queue chung có thể khiến tenant khác bị đói tài nguyên. Có thể áp dụng:

- Rate limit/quota theo tenant.
- Giới hạn in-flight theo tenant.
- Queue/fair scheduler có trọng số khi nghiệp vụ cần fairness.
- Giới hạn tổng toàn dependency để các tenant không cộng dồn vượt khả năng upstream.
- Ưu tiên request quan trọng theo business policy, không chỉ theo thứ tự đến.

Cần cẩn thận với **một queue riêng cho mỗi tenant** nếu số tenant lớn hoặc không giới hạn: tổng capacity và bộ nhớ có thể tăng vượt dự kiến. Có thể dùng shared bounded queue kết hợp per-tenant permits/quotas.

### 10.2. Ưu tiên không có nghĩa bỏ deadline

Nếu request thanh toán được ưu tiên hơn request báo cáo, vẫn phải áp deadline và giới hạn concurrency. Một hàng chờ ưu tiên có thể khiến request ưu tiên thấp chờ vô hạn; cần fairness/aging hoặc giới hạn thời gian chờ. Không để task đã hết deadline tiếp tục đứng trong queue chỉ vì có priority thấp.

## 11. Circuit breaker, bulkhead và queue: phối hợp đúng thứ tự

Một mô hình outbound gateway có thể dùng:

1. Kiểm tra deadline còn đủ.
2. Kiểm tra rate limit/quota.
3. Kiểm tra circuit breaker có cho phép call không.
4. Thử admission vào bulkhead hoặc executor bounded queue.
5. Mượn HTTP connection trong pool với pending wait ngắn.
6. Thực hiện HTTP attempt với connect/response timeout.
7. Retry chỉ theo policy và deadline còn lại.
8. Release response/connection và ghi metrics.

Thứ tự chính xác giữa circuit breaker, retry và bulkhead phụ thuộc mục tiêu đo lường. Ví dụ circuit breaker đặt ngoài retry có thể ghi nhận kết quả của toàn chuỗi; đặt bên trong retry có thể ghi từng attempt. Hãy quyết định và test, không copy một annotation stack mà không hiểu mỗi decorator đo gì.

```mermaid
flowchart TD
    A[Outbound request] --> B{Deadline còn đủ?}
    B -->|Không| X[Fail fast: deadline]
    B -->|Có| C{Rate quota cho phép?}
    C -->|Không| R[429 / quota exceeded]
    C -->|Có| D{Circuit breaker cho phép?}
    D -->|Không| S[503 / fallback]
    D -->|Có| E{Bulkhead slot / queue còn chỗ?}
    E -->|Không| T[503 / overload]
    E -->|Có| F[Connection pool acquire]
    F --> G{Acquire thành công?}
    G -->|Không| U[Pool saturation]
    G -->|Có| H[HTTP request]
    H --> I{Kết quả}
    I -->|Thành công| J[Release + response]
    I -->|Lỗi tạm thời và retry an toàn| K[Backoff trong deadline]
    K --> B
    I -->|Lỗi cuối| L[Trả lỗi]
```

**Đừng để mỗi lớp queue chờ lâu theo mặc định.** Nếu application queue chờ 500 ms, bulkhead wait 300 ms, connection pool pending 500 ms và response timeout 1 giây, một request có thể chờ hơn 2 giây trước khi hoàn tất. Tốt hơn là tổng hợp ngân sách chờ và đặt từng lớp ngắn theo remaining deadline.

## 12. Quan sát queue và overload

Chỉ nhìn CPU không đủ để phát hiện queue đang gây latency. Theo dõi tối thiểu:

| Metric | Ý nghĩa |
|---|---|
| `active_workers` | Số worker đang xử lý |
| `queue_depth` | Số task đang chờ |
| `queue_capacity` | Giới hạn queue |
| `queue_wait_seconds` | Thời gian chờ trước khi worker bắt đầu |
| `oldest_queued_task_age` | Tuổi task lâu nhất; cảnh báo request sắp hết hạn |
| `rejected_total` | Tổng task bị từ chối |
| `in_flight_calls` | Số HTTP calls đang thực thi |
| `pool_leased`, `pool_available`, `pool_pending` | Trạng thái HTTP connection pool |
| `bulkhead_available_permits` | Số slot đồng thời còn lại |
| `upstream_latency` p50/p95/p99 | Phân biệt worker thiếu với upstream chậm |
| `deadline_expired_before_start` | Task đã hết deadline khi lấy khỏi queue |
| `retry_attempts` và `retry_after` | Đánh giá retry có làm tăng overload không |

**Queue depth không kể hết câu chuyện.** Queue 10 task có thể rất nguy hiểm nếu oldest age đã 5 giây trong khi deadline chỉ 500 ms. Ngược lại queue depth 10 với worker rất nhanh có thể được giải phóng tức thì. Hãy kết hợp depth, age, wait duration và service-time distribution.

### 12.1. Tránh cardinality không giới hạn

Metric label nên có giá trị ổn định như `dependency=inventory`, `outcome=rejected`, `route=/stock/{sku}`. Không dùng user ID, request ID, SKU, URL đầy đủ hay tenant ID không giới hạn làm tag. Các ID cụ thể có thể xuất hiện trong trace/log có quyền truy cập và retention phù hợp.

Log một sự kiện rejection nên gồm dependency, loại giới hạn bị chạm (bulkhead, executor queue, pool acquire), remaining deadline đã được phân loại theo bucket, correlation ID và retry policy decision. Không ghi body/Authorization.

## 13. Kiểm thử overload: xác minh queue không tăng vô hạn

### 13.1. Test deterministic với executor

Với `ThreadPoolExecutor` 1 worker và queue capacity 1, dùng latch để giữ worker bận:

1. Submit task A, task A chờ trên latch.
2. Submit task B, B nằm trong queue.
3. Submit task C, executor phải từ chối ngay.
4. Assert active count 1, queue size 1, rejection count 1.
5. Release latch, xác nhận A rồi B hoàn thành.
6. Kiểm tra một request mới có thể được nhận sau khi tài nguyên được giải phóng.

Không dùng `Thread.sleep` để đo timing chính xác; dùng `CountDownLatch`, `CyclicBarrier` hoặc test hook để kiểm soát thứ tự. Đảm bảo release latch trong `finally` để test không treo nếu assertion thất bại.

### 13.2. Test deadline hết khi còn ở queue

1. Tạo deadline 100 ms cho task B.
2. Giữ worker bận lâu hơn 100 ms bằng latch.
3. Submit B vào queue.
4. Chờ deadline hết, sau đó release worker.
5. Assert B bị loại/không gọi HTTP upstream khi được worker lấy ra.
6. Đếm server request để chứng minh task hết hạn không gửi HTTP call.

Test này quan trọng vì **rejection và timeout là hai outcome khác nhau**: task có thể được nhận lúc queue còn chỗ nhưng hết deadline trước khi chạy.

### 13.3. Test Reactor Netty pool saturation

Dựng server local giữ response mở để làm đầy pool:

- Cấu hình `maxConnections(2)`, `pendingAcquireMaxCount(1)`, `pendingAcquireTimeout(100ms)`.
- Gửi hai request và giữ body chưa hoàn tất để chiếm hai connections.
- Gửi request thứ ba, nó được phép pending.
- Gửi request thứ tư, acquisition bị từ chối vì pending queue đã đầy.
- Hoàn tất/hủy các request đầu, xác minh request mới có thể acquire connection.
- Đo leased/idle/pending và kiểm tra cancellation/response cleanup.

Không kết luận `maxConnections(2)` nghĩa chỉ có hai publisher được tạo; nó giới hạn pool connection. Cần test cả tầng concurrency của pipeline.

### 13.4. Ma trận tình huống production

| Kịch bản | Kỳ vọng |
|---|---|
| Burst ngắn vượt active cap nhưng queue còn slot | Nhận tối đa capacity; queue wait vẫn trong deadline. |
| Burst vượt cả active cap và queue cap | Rejection nhanh, queue không tăng quá giới hạn. |
| Upstream chậm kéo dài | Queue age tăng rồi rejection; memory và worker không tăng vô hạn. |
| Upstream phục hồi | Backlog được giải phóng có kiểm soát; không xả retry storm. |
| Caller cancel khi task đang chờ | Task được loại khỏi queue nếu cơ chế hỗ trợ; không gọi upstream sau cancel. |
| Deadline hết trước khi worker chạy | Không phát HTTP request; metric deadline-before-start tăng. |
| Pool connection pending đầy | Lỗi pool-acquire được phân biệt với HTTP 503 từ server. |
| Một dependency bão hòa | Các bulkheads khác vẫn phục vụ request. |
| Một tenant gửi burst lớn | Quota/fairness ngăn tenant chiếm toàn bộ capacity. |
| Circuit breaker OPEN | Không xếp request chờ dài để đợi mạch đóng. |
| Retry gặp local rejection | Không retry ngay; trả overload theo contract. |
| Shutdown ứng dụng khi còn queue | Ngừng nhận việc, xử lý hoặc từ chối task pending theo policy, đóng client/pool. |

## 14. Chọn chiến lược theo loại công việc

| Công việc | Chiến lược phù hợp |
|---|---|
| GET nội bộ cần response trong 300–800 ms | Bulkhead nhỏ, queue 0 hoặc rất ngắn, deadline rõ, fail-fast khi full |
| POST tạo payment/reservation | Admission nghiêm, idempotency key, không retry khi UNKNOWN nếu chưa có contract; có operation status |
| Download/export lớn | Pool/concurrency riêng, queue nhỏ, deadline dài theo nghiệp vụ, giới hạn disk và bytes |
| Background reconciliation | Durable queue/outbox có retention, consumer concurrency và retry policy riêng |
| WebClient non-blocking request | Reactor concurrency, connection pool pending cap/timeout, không block event loop |
| Batch fan-out nhiều downstream | Giới hạn `flatMap` concurrency, bulkhead theo dependency và deadline chung |
| Tenant có quota riêng | Rate limiter + per-tenant concurrency, thêm global bulkhead để bảo vệ upstream |

**Đồng bộ hay bất đồng bộ là quyết định hợp đồng.** Nếu client cần kết quả ngay, queue phải ngắn và phù hợp deadline. Nếu có thể chấp nhận xử lý sau, trả `202 Accepted` cùng operation ID và dùng queue bền vững; không giữ một HTTP request mở để chờ job hàng phút.

## 15. Bài thực hành: bảo vệ Order Service khi Inventory quá tải

**Bối cảnh:** Order Service gọi Inventory qua HTTP blocking client. Inventory thường xử lý 100 request/giây, p95 120 ms, nhưng đôi khi chậm 1–2 giây. Order API có deadline 700 ms, tải burst lên tới 300 request/giây. Pricing và Payment có SLO riêng và không được ảnh hưởng khi Inventory quá tải.

Hãy thực hiện:

1. Tạo executor riêng cho Inventory với worker cố định và queue hữu hạn; bắt rejection bằng exception có kiểu.
2. Chọn `maxConcurrent`, queue capacity và queue wait từ throughput/latency/deadline; ghi rõ giả định và cách đo.
3. Khi task bắt đầu, tính remaining deadline và không gửi HTTP nếu không còn đủ minimum useful attempt.
4. Cấu hình HTTP pool riêng, acquire timeout ngắn và connect/response timeout phù hợp; phân biệt pool pending với upstream response.
5. Thử SemaphoreBulkhead và ThreadPoolBulkhead; giải thích khi nào cần worker riêng và khi nào chỉ cần giới hạn concurrent calls.
6. Tạo một WebClient thay thế dùng Reactor Netty pending acquire cap và `flatMap` concurrency.
7. Khi queue đầy, trả 503 hoặc 429 theo hợp đồng; không retry rejection nội bộ ngay lập tức.
8. Đo queue depth, oldest age, wait time, rejected count, pool leased/pending, p95/p99 và deadline expired before start.
9. Dùng load test tạo burst rồi giữ upstream chậm; chứng minh memory/queue có giới hạn và Pricing/Payment vẫn hoạt động.
10. Hủy caller khi task đang queue; xác minh task không phát request sau khi hết deadline hoặc cancel.
11. Khôi phục Inventory từ chậm sang bình thường; xác minh không có backlog cũ gây burst thứ hai.

**Tiêu chí đạt:** Queue có capacity hữu hạn; concurrency có giới hạn; request không chờ quá deadline; overload được từ chối nhanh và ánh xạ rõ; cancellation/expired task không gọi upstream; dependency khác không bị ảnh hưởng; metrics cho thấy cả wait và rejection.

## 16. Sai lầm thường gặp

- **Dùng queue vô hạn để tránh 503.** Nó biến overload tức thời thành backlog, tăng memory và latency rồi có thể OOM.
- **Tăng queue capacity để tăng throughput.** Queue chỉ tăng số việc chờ, không làm worker xử lý nhanh hơn.
- **Chỉ giới hạn worker mà không giới hạn connection pool pending.** Một queue khác vẫn có thể tăng quá mức.
- **Chỉ giới hạn pool mà không giới hạn publisher/concurrency.** Nhiều requests vẫn có thể chờ bên ngoài pool.
- **Đặt timeout sau khi đã chờ queue nhưng không tính queue wait vào deadline.** Task hết hạn vẫn gửi HTTP.
- **Dùng `CallerRunsPolicy` trên Netty event loop.** Blocking call có thể làm nghẽn nhiều request không liên quan.
- **Dùng `DiscardPolicy` mà không hoàn tất caller bằng lỗi.** Caller có thể chờ mãi hoặc không biết task đã bị bỏ.
- **Retry ngay khi bị bulkhead/queue rejection.** Tạo thêm tải đúng lúc hệ thống đã hết capacity.
- **Coi pool acquire timeout là HTTP 503.** Đây là lỗi tài nguyên cục bộ, chưa chắc upstream nhận request.
- **Dùng `limitRate` như giới hạn concurrent HTTP calls.** Backpressure demand và concurrency của inner publishers là khái niệm khác nhau.
- **Dùng một bulkhead chung cho mọi dependency.** Một upstream chậm có thể chiếm hết permits của upstream khỏe.
- **Chỉ đo queue depth.** Bỏ qua oldest age, wait time và deadline.
- **Giữ công việc background quan trọng trong executor queue volatile.** Process restart có thể làm mất; dùng durable queue/outbox khi cần xử lý bền vững.
- **Để queue ưu tiên thấp chờ vô hạn.** Cần deadline/fairness/aging.
- **Dùng queue để chờ circuit breaker đóng.** Request đồng bộ có deadline ngắn nên fail-fast/fallback.

## 17. Ghi nhớ và câu hỏi tự kiểm tra

**Ghi nhớ:** Queue hữu hạn hấp thụ burst ngắn; bulkhead giới hạn số calls đồng thời; connection pool giới hạn sockets/pending acquire; circuit breaker ngừng gọi dependency đang lỗi; rate limiter giới hạn tốc độ; timeout/deadline giới hạn thời gian. Khi tất cả capacity đã đầy, **từ chối sớm là một hành vi bảo vệ hệ thống**, không phải lỗi thiết kế.

Một queue tốt phải đủ nhỏ để request có cơ hội hoàn thành trước deadline. Queue wait phải được trừ vào ngân sách; task hết hạn khi lấy ra khỏi queue không được gửi HTTP. Retry sau local rejection thường làm overload nặng hơn. Dùng queue bền vững chỉ khi hợp đồng nghiệp vụ cho phép xử lý bất đồng bộ.

**Tự kiểm tra:**

1. Nếu upstream xử lý 80 request/giây và bạn cho queue 800 task, thời gian chờ ước lượng có thể ra sao? Vì sao capacity lớn không tạo thêm throughput?
2. Khác nhau giữa `maxConnections`, `pendingAcquireMaxCount` và `flatMap(..., concurrency)` là gì?
3. Vì sao task được nhận vào queue khi deadline còn 300 ms nhưng không nên gọi HTTP nếu khi bắt đầu chỉ còn 20 ms?
4. Vì sao `CallerRunsPolicy` có thể nguy hiểm với WebFlux/Netty?
5. Khi bulkhead từ chối, tại sao retry ngay thường làm sự cố nặng hơn?
6. Khi nào trả 429, khi nào trả 503? `Retry-After` có thể gây retry storm trong trường hợp nào?
7. Vì sao queue depth cần được đo cùng oldest task age và wait duration?
8. Nếu cần xử lý reconciliation sau khi caller đã disconnect và qua process restart, executor queue có đủ không?
