# Luồng ảo trong JDK 21 và giới hạn khi công việc nặng tính toán

> **Ý chính:** Virtual thread trong JDK 21 giúp viết chương trình đồng thời theo mô hình một thread cho mỗi task, đặc biệt hiệu quả khi task thường xuyên chờ I/O. Chúng không làm CPU chạy nhanh hơn và không thay thế việc thiết kế dataflow, giới hạn tải hay backpressure. Với công việc nặng tính toán, thông lượng vẫn bị giới hạn bởi số lõi CPU; tạo hàng triệu virtual thread không làm tăng năng lực tính toán và còn có thể làm cạn memory, queue hoặc tài nguyên downstream.

Bài học thuộc chương **Dataflow trong Java** của module **DATAFLOW_PROGRAMMING**. Nội dung đặt virtual thread vào mô hình đồ thị tác vụ: source tạo công việc, operator biến đổi hoặc gọi dịch vụ, edge chuyển kết quả, scheduler quyết định nơi chạy và sink ghi kết quả. Trọng tâm là hiểu virtual thread, carrier thread, blocking và pinning trong JDK 21; phân biệt I/O-bound với CPU-bound; chọn executor theo loại công việc; giới hạn số tác vụ đang bay; và kết hợp CompletableFuture mà không làm mất kiểm soát concurrency.

## 1. Virtual thread giải quyết vấn đề gì?

Ứng dụng server thường xử lý nhiều request đồng thời. Một request có thể:

1. Đọc message từ queue.
2. Tra cứu database.
3. Gọi một dịch vụ HTTP khác.
4. Chuyển đổi kết quả.
5. Ghi dữ liệu hoặc trả response.

Trong phần lớn thời gian chờ database hoặc network, thread truyền thống vẫn chiếm một platform thread. Platform thread gắn với thread của hệ điều hành và có chi phí tạo, stack và scheduling đáng kể. Nếu mỗi request giữ một platform thread, số request đồng thời thường bị giới hạn sớm bởi memory và số thread mà hệ thống có thể quản lý.

Virtual thread là thread nhẹ do JVM quản lý. JDK 21 hoàn tất tính năng này để có thể tạo nhiều thread cho nhiều task mà không cần giữ một platform thread riêng trong suốt thời gian task chờ I/O có hỗ trợ.

~~~mermaid
flowchart TD
    R["Incoming requests"] --> V["Virtual thread per task"]
    V --> I["Blocking I/O"]
    I --> C["Carrier platform thread"]
    C --> S["JVM virtual-thread scheduler"]
    S --> D["Database / HTTP service"]
~~~

Khi virtual thread thực hiện một thao tác blocking mà JDK có thể tháo nó khỏi carrier, carrier thread được giải phóng để chạy virtual thread khác. Khi I/O hoàn tất, virtual thread có thể tiếp tục trên một carrier phù hợp.

Điểm quan trọng: virtual thread làm giảm chi phí quản lý concurrency khi task chờ; chúng không tăng số phép tính CPU mà phần cứng có thể thực hiện đồng thời.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích virtual thread và carrier thread trong JDK 21.
2. Nhận diện workload I/O-bound và CPU-bound.
3. Chọn virtual thread cho blocking I/O và executor phù hợp cho CPU work.
4. Hiểu pinning khi virtual thread block trong một số vùng mã.
5. Giới hạn in-flight tasks, queue và tài nguyên downstream.
6. Kết hợp virtual thread với CompletableFuture theo từng stage.
7. Bảo toàn ordering, cancellation, timeout và failure semantics trong pipeline.

## 2. Virtual thread và platform thread

Java có hai loại thread thường gặp:

| Đặc điểm | Platform thread | Virtual thread |
| --- | --- | --- |
| Được lập lịch bởi | Hệ điều hành, phối hợp với JVM | JVM scheduler trên carrier thread |
| Quan hệ với OS thread | Thường gắn trực tiếp với OS thread | Có thể được mount lên và unmount khỏi carrier |
| Chi phí tạo | Cao hơn | Thấp hơn đáng kể |
| Phù hợp | CPU worker lâu dài, thread pool có giới hạn | Nhiều task đồng thời, thường chờ I/O |
| Có nên pool? | Thường có, để giới hạn worker | Thường không; tạo một virtual thread cho mỗi task |
| Khả năng chạy CPU | Bị giới hạn bởi lõi CPU | Cũng bị giới hạn bởi lõi CPU |

Virtual thread vẫn là một đối tượng Thread trong Java. Có thể dùng các API quen thuộc như Thread.currentThread(), interrupt() và join(). Tuy nhiên, không nên suy ra rằng virtual thread có cùng chi phí hoặc scheduling behavior với platform thread.

### 2.1. Tạo virtual thread

Có thể tạo trực tiếp:

~~~java
Thread thread = Thread.ofVirtual()
    .name("lookup-", 0)
    .start(() -> callBlockingService());

thread.join();
~~~

Hoặc dùng executor theo mô hình một virtual thread cho mỗi task:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customer =
        executor.submit(() -> loadCustomer(customerId));

    Customer result = customer.get();
}
~~~

Executors.newVirtualThreadPerTaskExecutor() tạo virtual thread mới cho mỗi task được submit. Executor này không phải một pool có số worker cố định. Khi đóng executor, chương trình chờ các task đã submit hoàn tất theo lifecycle của ExecutorService.

### 2.2. Không pool virtual thread như platform thread

Một thread pool platform thường tái sử dụng một số worker cố định để tránh tạo quá nhiều OS thread. Với virtual thread, mục tiêu thiết kế là tạo một virtual thread cho từng task và kết thúc thread khi task hoàn tất.

Không cần tạo pool nhỏ gồm 100 virtual thread để tái sử dụng. Nếu cần giới hạn số request tới database hoặc API, hãy giới hạn tài nguyên đó bằng semaphore, connection pool, rate limiter hoặc admission control. Số virtual thread và số thao tác được phép đồng thời là hai khái niệm khác nhau.

## 3. Carrier thread và cơ chế mount/unmount

Virtual thread không chạy trực tiếp trên một OS thread riêng. Khi được thực thi, nó được mount lên một platform thread gọi là carrier thread.

Có thể hình dung:

1. Scheduler chọn một virtual thread sẵn sàng chạy.
2. Virtual thread được mount lên carrier.
3. JVM thực thi code của virtual thread trên carrier.
4. Nếu virtual thread gặp blocking operation có thể unmount, nó nhường carrier.
5. Khi operation hoàn tất, virtual thread trở lại trạng thái runnable và được scheduler chọn chạy tiếp.

~~~mermaid
sequenceDiagram
    participant V as Virtual thread
    participant C as Carrier thread
    participant IO as I/O service
    V->>C: Mount and execute
    C->>IO: Start blocking I/O
    Note over V,C: Virtual thread unmounts
    C->>C: Run another virtual thread
    IO-->>V: I/O completes
    Note over V,C: Virtual thread becomes runnable
    V->>C: Mount on an available carrier
    C-->>V: Continue task
~~~

Carrier thread được tái sử dụng cho nhiều virtual thread theo thời gian. Vì vậy, không nên lưu thông tin nghiệp vụ gắn với carrier thread hoặc giả định một virtual thread luôn tiếp tục trên cùng OS thread.

### 3.1. Blocking có thể giải phóng carrier

Nhiều thao tác blocking trong các API JDK, đặc biệt một số thao tác network I/O, được tích hợp để virtual thread unmount trong lúc chờ. Điều này giúp một ứng dụng có thể giữ nhiều request đang chờ mà không cần một platform thread cho từng request.

Tuy nhiên, không phải mọi thư viện native, foreign call hoặc thao tác blocking đều có thể unmount. Cần kiểm tra thư viện được dùng và đo trong môi trường thực tế.

## 4. Phân biệt I/O-bound và CPU-bound

Đây là quyết định quan trọng nhất khi chọn virtual thread.

| Loại workload | Phần lớn thời gian dùng vào | Ví dụ | Chiến lược thường phù hợp |
| --- | --- | --- | --- |
| **I/O-bound** | Chờ network, database, file hoặc service | Gọi HTTP, truy vấn DB, đọc socket | Virtual thread per task |
| **CPU-bound** | Thực hiện phép tính liên tục | Nén dữ liệu, mã hóa, tính toán ảnh, scoring | Pool platform thread giới hạn theo CPU |
| **Mixed** | Xen kẽ tính toán và chờ I/O | Validate, enrich qua API, tính giá | Tách stage theo loại công việc |

Một request có thể vừa I/O-bound vừa CPU-bound. Ví dụ đọc customer profile từ database rồi chạy thuật toán scoring. Không nên mặc định toàn bộ request đều thuộc cùng một loại workload.

### 4.1. I/O-bound

Một task có thể dành 5 ms xử lý CPU và 200 ms chờ database. Khi chờ, virtual thread có thể unmount, giải phóng carrier để task khác chạy.

Nếu có nhiều request như vậy, virtual thread giúp tăng số request đồng thời mà không cần tạo số platform thread tương ứng.

### 4.2. CPU-bound

Một task tính toán liên tục không block sẽ tiếp tục chiếm carrier trong lúc chạy. Virtual thread không tự nhường carrier chỉ vì nó đã chạy lâu hoặc có nhiều virtual thread khác đang chờ.

Nếu máy có 8 lõi CPU khả dụng, số tác vụ CPU có thể thực sự chạy đồng thời vẫn bị giới hạn gần mức năng lực của 8 lõi, tùy tải và runtime. Tạo 100.000 virtual thread chạy vòng lặp CPU không biến 8 lõi thành 100.000 lõi.

### 4.3. Công thức capacity gần đúng

Nếu mỗi tác vụ cần trung bình t_cpu giây CPU và có N lõi hiệu dụng, throughput CPU lý tưởng bị chặn gần:

\[
Throughput_{max} \approx \frac{N}{t_{cpu}}
\]

Đây chỉ là cận trên đơn giản, chưa tính memory bandwidth, lock contention, garbage collection, scheduler và phần CPU dành cho hệ điều hành. Tăng số virtual thread không làm tăng N.

## 5. Vì sao virtual thread không tăng tốc công việc nặng tính toán?

Virtual thread là mô hình concurrency, không phải cơ chế tăng năng lực tính toán.

Với CPU-bound task:
- Code không block nên virtual thread thường tiếp tục chạy trên carrier.
- Nhiều virtual thread CPU-bound cạnh tranh cùng một nhóm carrier.
- Tạo và quản lý nhiều task có thể làm tăng scheduling overhead.
- Các task I/O-bound khác có thể chờ carrier nếu carrier bị chiếm lâu.
- Memory của task và dữ liệu đang giữ vẫn tăng theo số tác vụ được tạo.

Ví dụ không hiệu quả:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Image image : images) {
        executor.submit(() -> computeExpensiveTransform(image));
    }
}
~~~

Nếu danh sách có hàng triệu ảnh, chương trình có thể tạo rất nhiều virtual thread và task cùng lúc. CPU vẫn có giới hạn, trong khi object task, future, input và output đang chờ làm tăng memory.

Một chiến lược tốt hơn là:
1. Giới hạn số CPU worker.
2. Giữ queue có capacity hữu hạn.
3. Chỉ đưa một lượng công việc vừa đủ vào hệ thống.
4. Đẩy kết quả sang stage tiếp theo khi có capacity.
5. Đo CPU utilization, queue wait và latency để điều chỉnh.

## 6. Executor phù hợp cho từng loại công việc

Không nên dùng một executor cho mọi stage nếu các stage có đặc tính khác nhau.

| Stage | Executor gợi ý | Lý do |
| --- | --- | --- |
| Blocking HTTP/database | Virtual-thread-per-task executor | Task có thể unmount khi chờ I/O |
| CPU transform | Fixed/bounded platform-thread executor | Giới hạn worker theo năng lực CPU |
| Scheduling định kỳ | Scheduled executor phù hợp | Quản lý thời điểm chạy |
| Công việc có thứ tự theo key | Serial executor hoặc partition worker | Bảo toàn thứ tự trong cùng key |
| Tác vụ cần giới hạn downstream | Executor kết hợp admission control | Không làm cạn connection/rate limit |

### 6.1. Bounded CPU executor

Ví dụ tạo pool CPU có số worker cố định và queue hữu hạn:

~~~java
int cpuWorkers = Runtime.getRuntime().availableProcessors();
int queueCapacity = 500;

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    Thread.ofPlatform().name("cpu-", 0).factory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Queue hữu hạn giúp hệ thống có thể từ chối hoặc điều tiết khi producer gửi việc nhanh hơn tốc độ CPU xử lý. AbortPolicy ném RejectedExecutionException; caller cần xử lý bằng retry có giới hạn, trả lỗi quá tải hoặc dừng nhận dữ liệu.

Không nên thay queue hữu hạn bằng queue vô hạn nếu hệ thống không có giới hạn memory và admission policy rõ ràng.

### 6.2. Không để CPU stage chiếm executor I/O

Nếu một CPU stage chạy lâu trên cùng executor phục vụ blocking I/O, nó có thể làm chậm các request cần carrier hoặc worker để tiếp tục. Tách executor theo loại workload giúp giới hạn ảnh hưởng và quan sát từng stage dễ hơn.

## 7. Pinning trong JDK 21

Một virtual thread có thể bị **pinned** vào carrier trong một số vùng thực thi. Khi bị pinned, virtual thread không thể unmount khỏi carrier trong lúc blocking. Carrier vì vậy vẫn bị giữ lại.

Trong JDK 21, tình huống thường gặp là virtual thread thực hiện blocking operation khi đang giữ monitor của synchronized, hoặc đang ở trong native/foreign call mà JVM không thể unmount an toàn.

Ví dụ:

~~~java
synchronized (lock) {
    return blockingHttpCall();
}
~~~

Nếu blockingHttpCall() chờ lâu, virtual thread có thể bị pinned trong lúc giữ monitor. Nhiều task như vậy có thể làm giảm số carrier còn sẵn sàng chạy các virtual thread khác.

### 7.1. Giảm nguy cơ pinning

- Không giữ monitor qua thao tác I/O dài.
- Thu nhỏ critical section của synchronized.
- Thực hiện I/O bên ngoài vùng đồng bộ.
- Cân nhắc ReentrantLock cho vùng cần khóa mà task có thể phải chờ, sau khi kiểm tra semantics và cách sử dụng lock.
- Kiểm tra thư viện native/foreign có thể giữ carrier khi block.
- Theo dõi pinning bằng Java Flight Recorder và kiểm thử tải.

Ví dụ tách I/O khỏi critical section:

~~~java
Request request;

synchronized (lock) {
    request = createRequestFromSharedState();
}

Response response = blockingHttpCall(request);

synchronized (lock) {
    applyResponse(response);
}
~~~

Việc tách này chỉ đúng nếu nghiệp vụ cho phép state thay đổi trong thời gian I/O. Nếu cần bảo vệ invariant xuyên suốt thao tác, phải thiết kế transaction/version hoặc protocol phù hợp, không chỉ bỏ lock.

### 7.2. Đừng loại bỏ mọi synchronized

Pinning không có nghĩa synchronized luôn sai. Vùng đồng bộ ngắn, không blocking thường vẫn phù hợp. Vấn đề là giữ monitor trong lúc thực hiện thao tác có thể chờ lâu.

Trong JDK 21, JFR có event jdk.VirtualThreadPinned để hỗ trợ phát hiện một số tình huống pinning kéo dài. Có thể dùng event này cùng thread dump và profiling để xác định nguyên nhân.

## 8. Virtual thread không tự tạo backpressure

newVirtualThreadPerTaskExecutor() tạo một virtual thread cho mỗi task được submit. Nó không tự đặt giới hạn số task đang chờ hoặc số request đồng thời tới database.

Nếu producer phát 1 triệu task và submit tất cả ngay:
- Có thể tạo rất nhiều virtual thread.
- Có thể giữ nhiều request, payload và future trong memory.
- Có thể làm cạn connection pool hoặc quota API.
- Downstream chậm khiến lượng task chờ tăng.
- Latency và thời gian shutdown tăng.

Backpressure cần một cơ chế kiểm soát lượng công việc được nhận so với khả năng xử lý.

~~~mermaid
flowchart LR
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded in-flight tasks"]
    Q --> V["Virtual threads"]
    V --> D["Database / HTTP"]
    D --> R["Results"]
    R --> S["Sink"]
    A -. "Capacity full: wait or reject" .-> P
~~~

### 8.1. Các cách giới hạn tải

- **Bounded in-flight:** chỉ submit tối đa K task chưa hoàn tất.
- **Semaphore:** giới hạn số thao tác đồng thời tới resource.
- **Connection pool:** giới hạn số kết nối DB thực tế.
- **Rate limiter:** giới hạn request trên một đơn vị thời gian.
- **Bounded queue:** giới hạn số item chờ xử lý.
- **Admission control:** từ chối hoặc trì hoãn công việc khi vượt capacity.
- **Deadline/timeout:** ngừng giữ task đã quá hạn hữu ích.

Không nên chỉ đặt semaphore bên trong mỗi task rồi submit vô hạn. Khi đó hàng loạt virtual thread vẫn có thể được tạo và chờ permit. Nếu cần kiểm soát cả memory và số task, hãy acquire capacity trước khi submit hoặc dùng cửa sổ in-flight hữu hạn.

## 9. Ví dụ: giới hạn số tác vụ I/O đang bay

Ví dụ sau chỉ cho phép tối đa maxInFlight request được submit nhưng chưa hoàn tất. ExecutorCompletionService lấy kết quả theo thứ tự hoàn tất, giúp producer tiếp tục submit khi một slot được giải phóng.

~~~java
static void processBounded(
    List<Request> requests,
    int maxInFlight
) throws Exception {
    if (maxInFlight <= 0) {
        throw new IllegalArgumentException("maxInFlight must be positive");
    }

    try (ExecutorService ioExecutor =
             Executors.newVirtualThreadPerTaskExecutor()) {

        CompletionService<Response> completed =
            new ExecutorCompletionService<>(ioExecutor);

        Iterator<Request> input = requests.iterator();
        int inFlight = 0;

        while (input.hasNext() || inFlight > 0) {
            while (input.hasNext() && inFlight < maxInFlight) {
                Request request = input.next();
                completed.submit(() -> blockingFetch(request));
                inFlight++;
            }

            Response response = completed.take().get();
            persist(response);
            inFlight--;
        }
    }
}
~~~

Ví dụ này có các đặc điểm:
- Tối đa maxInFlight task I/O đang chạy hoặc chờ.
- Producer chỉ đọc thêm input khi có slot.
- Kết quả được xử lý theo completion order.
- Khi cần giữ thứ tự source, cần gắn sequence/index và có bước reorder bounded trước sink.
- Nếu một task thất bại, get() ném ExecutionException; caller cần định nghĩa retry, DLQ hoặc dừng pipeline.

Danh sách requests trong ví dụ đã nằm trong memory. Với nguồn lớn hoặc vô hạn, nên thay bằng iterator/cursor/streaming source và chỉ giữ cửa sổ in-flight cùng buffer kết quả có giới hạn.

### 9.1. Khi nào dùng Semaphore?

Semaphore hữu ích để giới hạn một resource dùng chung, ví dụ tối đa 40 request tới một API. Hãy lấy permit trước khi gọi API và luôn release trong finally.

~~~java
Semaphore apiPermits = new Semaphore(40);

Response callApi(Request request) throws Exception {
    apiPermits.acquire();
    try {
        return blockingApiCall(request);
    } finally {
        apiPermits.release();
    }
}
~~~

Nếu task chạy trên virtual thread, việc chờ permit có thể nhường carrier. Tuy nhiên, producer vẫn cần giới hạn số task đã submit nếu không muốn tạo một lượng lớn virtual thread đang chờ semaphore.

## 10. Giới hạn CPU stage bằng platform thread pool

Với tác vụ nặng tính toán, dùng executor có số worker cố định gần số lõi CPU khả dụng. Ví dụ:

~~~java
int workers = Runtime.getRuntime().availableProcessors();

try (ExecutorService cpuExecutor =
         Executors.newFixedThreadPool(workers)) {

    List<Future<Score>> futures = records.stream()
        .map(record -> cpuExecutor.submit(() -> computeScore(record)))
        .toList();

    for (Future<Score> future : futures) {
        consume(future.get());
    }
}
~~~

Đây là ví dụ đơn giản, nhưng newFixedThreadPool dùng queue không giới hạn. Với producer nhanh hoặc lượng record lớn, nên dùng ThreadPoolExecutor với bounded queue như phần trước và kiểm soát rejection.

Nếu task CPU có thời gian chạy rất khác nhau, cần benchmark số worker và chiến lược chia partition. Nhiều worker hơn số lõi không tự động tăng throughput; có thể tăng context switching, cache miss và contention.

### 10.1. Parallel stream có thay thế được CPU executor không?

Parallel stream là một lựa chọn cho các phép tính có thể chia nhỏ và kết hợp đúng. Nó thường dùng ForkJoinPool chung. Không nên dùng parallel stream như một cách điều phối blocking I/O hoặc thay thế một pipeline cần queue, cancellation, rate limit và backpressure rõ.

Nếu cần cô lập tải CPU với các tác vụ khác, executor riêng có thể dễ kiểm soát hơn. Nếu dùng parallel stream, phải bảo đảm reduction associative và không có shared mutable state không an toàn.

## 11. Kết hợp virtual thread và CPU executor trong một pipeline

Một graph thực tế có thể tách stage theo workload:

~~~mermaid
flowchart LR
    S["Input source"] --> C["CPU validation / transform"]
    C --> V["Virtual-thread I/O enrichment"]
    V --> A["CPU aggregation"]
    A --> K["Sink"]
~~~

Ví dụ dùng CompletableFuture:

~~~java
CompletableFuture<EnrichedOrder> pipeline =
    CompletableFuture
        .supplyAsync(
            () -> normalizeAndScore(order),
            cpuExecutor
        )
        .thenCompose(normalized ->
            CompletableFuture.supplyAsync(
                () -> blockingCustomerLookup(normalized),
                ioExecutor
            )
        );
~~~

- CPU transform chạy trên bounded platform executor.
- Blocking lookup chạy trên virtual-thread-per-task executor.
- thenCompose nối stage bất đồng bộ và làm phẳng CompletionStage lồng nhau.
- Nếu một stage lỗi, future tổng hợp hoàn tất exceptional trừ khi có recovery stage.

Không nên bỏ executor khỏi supplyAsync cho blocking hoặc CPU task nếu không chủ đích. Overload không chỉ định executor thường dùng common pool, có thể gây cạnh tranh với những tác vụ khác.

### 11.1. Continuation chạy ở đâu?

thenApply hoặc thenCompose không có hậu tố Async có thể chạy trên thread hoàn tất stage trước hoặc thread gọi continuation nếu stage đã hoàn tất. Không giả định continuation luôn chạy trên một executor riêng.

Nếu một continuation có CPU work nặng hoặc blocking I/O, hãy chọn rõ executor bằng thenApplyAsync/thenComposeAsync với executor tương ứng.

~~~java
CompletableFuture<Result> result =
    fetchAsync(request, ioExecutor)
        .thenApplyAsync(this::computeResult, cpuExecutor);
~~~

### 11.2. Lỗi và timeout

Dùng exceptionally, handle hoặc whenComplete theo mục đích:
- exceptionally: chuyển lỗi thành fallback/result khác.
- handle: nhận cả kết quả và lỗi để ánh xạ thành một kết quả.
- whenComplete: quan sát completion, thường dùng logging/metric.

Timeout của một CompletableFuture không đảm bảo thao tác I/O bên dưới đã bị dừng. Cần dùng timeout ở client/socket/database API, cancellation và interrupt theo khả năng của thư viện; không được giả định orTimeout tự hủy mọi side effect đang chạy.

## 12. Ordering khi nhiều virtual thread xử lý cùng key

Tạo một virtual thread cho mỗi event có thể làm nhiều event cùng entity chạy đồng thời. Nếu thứ tự là một phần của nghiệp vụ, cần giữ ordering ở đúng ranh giới.

Ví dụ:

~~~text
OrderCreated(order-42, version=1)
PaymentCaptured(order-42, version=2)
OrderShipped(order-42, version=3)
~~~

Nếu ba event được submit độc lập, OrderShipped có thể hoàn tất trước PaymentCaptured. Dùng virtual thread không tự bảo đảm thứ tự theo key.

Các lựa chọn:
- Partition source theo entity key và xử lý tuần tự trong mỗi partition.
- Dùng serial executor/actor mailbox cho từng key hoặc key-group.
- Gắn sequence/version và từ chối hoặc buffer event đến sai thứ tự.
- Chỉ chạy song song giữa các key độc lập.
- Dùng optimistic version check hoặc transaction khi nhiều worker có thể cập nhật cùng state.

Đừng tạo một thread riêng cho mỗi event rồi giả định scheduler sẽ giữ đúng thứ tự source.

## 13. Cancellation, interruption và deadline

Virtual thread hỗ trợ interruption theo mô hình Thread của Java. Khi task bị hủy hoặc request hết hạn, code cần phản ứng với interrupt và đóng resource đúng cách.

Ví dụ:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
~~~

Không nên nuốt InterruptedException rồi tiếp tục chạy như chưa có gì xảy ra. Việc khôi phục interrupt flag giúp tầng gọi phía trên nhận biết yêu cầu dừng.

Một pipeline nên có:
- Deadline tổng cho request.
- Timeout riêng cho mỗi dependency.
- Cancellation propagation giữa các stage.
- Cleanup resource khi task bị hủy.
- Idempotency cho side effect có thể đã được gửi trước timeout.

Timeout không chứng minh remote server chưa thực hiện thao tác. Với lệnh ghi hoặc thanh toán, cần idempotency key hoặc truy vấn trạng thái trước khi retry.

## 14. ThreadLocal và context trong virtual thread

Virtual thread hỗ trợ ThreadLocal, nhưng tạo rất nhiều thread có thể làm tăng chi phí nếu mỗi thread giữ object lớn hoặc cache riêng.

Nên cân nhắc:
- Không đặt cache lớn trong ThreadLocal.
- Không dùng ThreadLocal như một kho state nghiệp vụ.
- Xóa giá trị tạm thời khi cần.
- Truyền context rõ ràng qua parameter hoặc context abstraction phù hợp.
- Kiểm tra thư viện logging/tracing/security có gắn context vào ThreadLocal hay không.

Virtual thread không phải carrier thread dùng chung cho state ứng dụng. Dữ liệu đặt trong ThreadLocal của virtual thread thuộc virtual thread đó; không được kỳ vọng nó tồn tại qua nhiều task khác nhau.

## 15. Virtual thread và Reactive Streams

Virtual thread và Reactive Streams giải quyết những vấn đề liên quan nhưng khác nhau.

| Khía cạnh | Virtual thread | Reactive Streams |
| --- | --- | --- |
| Mô hình | Thread-per-task | Publisher/Subscriber và demand |
| Chờ I/O | Có thể block theo kiểu tuần tự, virtual thread unmount | Thường biểu diễn bằng callback/operator không block |
| Backpressure | Không tự có; cần admission control | Có demand protocol qua request(n) |
| Đọc code | Có thể gần với code tuần tự | Pipeline bất đồng bộ theo operator |
| Giới hạn tài nguyên | Semaphore, bounded queue, connection pool | Demand, buffer limit, concurrency limit |
| Phù hợp | Nhiều tác vụ blocking I/O | Luồng dữ liệu bất đồng bộ, streaming và demand rõ |

Có thể dùng virtual thread để gọi một API blocking bên trong service được điều phối bởi Reactive Streams, nhưng phải tránh block event-loop thread. Cần đưa blocking work sang scheduler/executor phù hợp và giữ giới hạn concurrency.

Virtual thread không tự biến một nguồn dữ liệu thành stream có demand. Nếu producer có thể phát nhanh vô hạn, chương trình vẫn cần giới hạn queue và lượng công việc được nhận.

## 16. Tài nguyên downstream mới là giới hạn thực tế

Virtual thread giúp tạo nhiều task chờ, nhưng database và service ngoài vẫn có capacity hữu hạn.

Ví dụ:
- Database chỉ cho phép 100 connection.
- API đối tác chỉ cho 500 request/giây.
- Object store có giới hạn throughput.
- Bộ nhớ chỉ đủ cho một lượng payload đang xử lý nhất định.

Nếu tạo 50.000 virtual thread cùng gọi một database có 100 connection, 49.900 task còn lại có thể chờ connection. Chúng nhẹ hơn platform thread nhưng vẫn giữ stack state, request context và dữ liệu liên quan.

Hãy giới hạn concurrency theo capacity downstream, không theo số virtual thread có thể tạo.

### 16.1. Queueing và latency

Khi arrival rate lớn hơn service rate trong thời gian dài, queue sẽ tăng. Thêm thread chỉ thay đổi cách biểu diễn các task đang chờ, không giải quyết chênh lệch throughput.

Cần theo dõi:
- Arrival rate và completion rate.
- In-flight count.
- Queue wait time.
- Service time và tail latency.
- Connection pool wait.
- Rejection/timeout rate.
- Memory của request và response đang chờ.

## 17. Quan sát và chẩn đoán

Các tín hiệu hữu ích khi vận hành virtual thread:

- Số virtual thread đang sống và số task hoàn tất.
- Carrier utilization và CPU utilization.
- Thời gian task chờ I/O so với CPU time.
- Số lượng request đang chờ connection/permit.
- Pinning event và stack trace liên quan.
- Queue depth, in-flight count và rejection rate.
- p50/p95/p99 latency.
- Timeout, cancellation và retry count.
- Allocation rate, heap usage và garbage collection.

Dùng Java Flight Recorder, thread dump và profiler để xác định task đang chờ I/O, bị pinning hay thực sự tiêu thụ CPU. Một thread dump có nhiều virtual thread không tự chứng minh hệ thống bị lỗi; cần kết hợp trạng thái, thời gian chờ và throughput.

## 18. Các sai lầm thường gặp

### 18.1. Dùng virtual thread cho mọi phép tính

CPU-bound task không được tăng tốc nhờ virtual thread. Dùng CPU executor có số worker hữu hạn.

### 18.2. Submit vô hạn vì virtual thread rẻ

Task, payload, future và context vẫn tiêu tốn memory. Giới hạn in-flight và admission.

### 18.3. Nhầm virtual thread với backpressure

Virtual thread không tự điều tiết producer theo consumer. Dùng bounded queue, semaphore hoặc demand protocol.

### 18.4. Giữ synchronized khi gọi dịch vụ chậm

Trong JDK 21, blocking khi giữ monitor có thể pin virtual thread vào carrier. Thu nhỏ critical section hoặc thay đổi thiết kế đồng bộ.

### 18.5. Dùng common pool cho blocking I/O

Blocking task có thể làm thiếu worker cho các công việc khác trong ForkJoinPool. Dùng executor phù hợp và chỉ định rõ.

### 18.6. Giả định thứ tự hoàn tất giống thứ tự submit

Nhiều task chạy đồng thời có thể hoàn tất theo thứ tự khác nhau. Dùng partitioning, sequence hoặc reorder buffer nếu ordering cần thiết.

### 18.7. Dùng timeout như bằng chứng side effect chưa xảy ra

Request có thể đã được remote service xử lý trước khi client timeout. Dùng idempotency và tra cứu trạng thái.

### 18.8. Giữ dữ liệu lớn trong ThreadLocal

Số virtual thread lớn có thể làm chi phí context và memory tăng. Truyền dữ liệu cần thiết một cách rõ ràng.

## 19. Quy trình thiết kế một dataflow dùng virtual thread

1. **Vẽ graph:** xác định source, operator, edge và sink.
2. **Phân loại stage:** I/O-bound, CPU-bound hay mixed.
3. **Chọn executor:** virtual thread cho blocking I/O; bounded platform pool cho CPU.
4. **Định nghĩa capacity:** giới hạn connection, API rate, queue và in-flight task.
5. **Bảo toàn ordering:** xác định key, partition và sequence/version.
6. **Định nghĩa failure:** retry, timeout, cancellation, fallback và DLQ.
7. **Kiểm tra pinning:** tìm blocking trong synchronized/native call.
8. **Kiểm tra context:** ThreadLocal, tracing và security context.
9. **Đo tải:** throughput, latency, CPU, memory, queue và downstream wait.
10. **Thử nghiệm giới hạn:** tăng tải có kiểm soát, quan sát saturation và rejection.
11. **Điều chỉnh:** thay concurrency/window/queue theo capacity thật.
12. **Kiểm chứng:** restart, cancellation, lỗi dependency và duplicate side effect.

Mỗi stage nên có một hợp đồng vận hành: loại executor, concurrency limit, queue capacity, timeout, retry policy, ordering và metric.

## 20. Ví dụ thực hành: xử lý đơn hàng có I/O và CPU work

Một pipeline nhận đơn hàng và thực hiện:
- Kiểm tra cấu trúc và tính điểm rủi ro (CPU).
- Tra cứu thông tin khách hàng từ dịch vụ ngoài (I/O).
- Tính phí giao hàng (CPU).
- Ghi kết quả vào database (I/O).

Yêu cầu:
1. CPU stage chạy với số worker hữu hạn.
2. HTTP lookup dùng virtual thread.
3. Không có quá 80 lookup đang in-flight.
4. Mỗi request có deadline.
5. Event của cùng order phải giữ đúng version.
6. Khi database/API quá tải, pipeline phải giảm nhận việc hoặc từ chối có kiểm soát.

Hãy thiết kế graph và trả lời:

1. Vì sao không dùng một virtual thread executor cho tất cả stage?
2. Nên đặt giới hạn 80 ở trước submit, trong task hay tại HTTP client?
3. Nếu dùng semaphore trong task nhưng submit 100.000 task ngay, vấn đề nào còn tồn tại?
4. Khi một lookup timeout, có thể khẳng định service chưa xử lý request không?
5. Cách nào bảo đảm event version 3 không cập nhật trước version 2?
6. Nếu CPU queue đầy, producer nên làm gì?
7. Metric nào cho biết hệ thống đang bị giới hạn bởi CPU, database hay API?

<details>
<summary>Gợi ý lời giải</summary>

Dùng bounded platform executor cho các bước CPU để giới hạn số worker theo năng lực máy. Dùng virtual-thread-per-task executor cho HTTP blocking I/O, nhưng giới hạn in-flight trước khi submit hoặc bằng một admission window. Semaphore bên trong task giới hạn số request thực sự vào API nhưng nếu submit vô hạn thì vẫn tạo rất nhiều virtual thread đang chờ permit và giữ request context.

Timeout chỉ cho biết client ngừng chờ; remote service có thể đã nhận hoặc thực hiện request. Cần idempotency key và truy vấn trạng thái cho side effect. Bảo toàn thứ tự theo order bằng partition/serial processing hoặc sequence/version check. Khi CPU queue đầy, block producer theo cơ chế có giới hạn, trả overload hoặc lưu durable backlog theo hợp đồng; không đẩy sang queue vô hạn. Dùng CPU utilization/queue wait, connection pool wait, API latency/rate limit, in-flight count và p99 để tìm bottleneck.

</details>

### Câu hỏi tự kiểm tra

1. **Virtual thread phù hợp nhất với workload nào?** Nhiều task đồng thời thường xuyên chờ blocking I/O.
2. **Virtual thread có làm CPU-bound task nhanh hơn không?** Không; CPU throughput vẫn bị giới hạn bởi lõi và năng lực phần cứng.
3. **Carrier thread là gì?** Platform thread mà virtual thread được mount lên để thực thi.
4. **Pinning là gì?** Virtual thread không thể unmount khỏi carrier trong một số vùng như blocking khi giữ monitor trong JDK 21.
5. **Có nên pool virtual thread không?** Thường không; tạo một virtual thread cho mỗi task.
6. **Virtual thread executor có backpressure không?** Không; cần admission control và giới hạn in-flight.
7. **Vì sao tách CPU và I/O executor?** Để giới hạn CPU worker và tránh công việc tính toán làm ảnh hưởng stage chờ I/O.
8. **CompletableFuture continuation không có Async chạy ở đâu?** Có thể chạy trên thread hoàn tất stage trước hoặc thread gọi nếu stage đã xong.
9. **Timeout có hủy remote side effect không?** Không bảo đảm; cần timeout/cancellation ở client và idempotency.
10. **Virtual thread có phải Reactive Streams không?** Không; nó là mô hình thread-per-task, không có demand protocol mặc định.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Virtual thread** | Thread nhẹ do JVM quản lý, phù hợp cho nhiều task đồng thời |
| **Platform thread** | Thread gắn với OS thread |
| **Carrier thread** | Platform thread thực thi virtual thread khi virtual thread được mount |
| **Mount/unmount** | Gắn virtual thread lên carrier và tháo ra khi có thể |
| **Pinning** | Virtual thread bị giữ trên carrier trong vùng không thể unmount |
| **I/O-bound** | Công việc chủ yếu chờ I/O |
| **CPU-bound** | Công việc chủ yếu tiêu thụ CPU |
| **Thread-per-task** | Tạo một thread riêng cho mỗi task |
| **Admission control** | Kiểm soát việc nhận task mới theo capacity |
| **In-flight** | Task đã nhận nhưng chưa hoàn tất |
| **Backpressure** | Điều tiết tốc độ upstream theo khả năng downstream |
| **Bounded queue** | Queue có capacity giới hạn |
| **ForkJoinPool** | Pool dùng để thực thi và chia nhỏ tác vụ, thường dùng trong parallel computation |
| **Idempotency key** | Định danh ổn định giúp nhận diện request gửi lại |
| **Deadline** | Thời điểm cuối mà kết quả còn hữu ích |
| **Reactive Streams** | Giao thức Publisher/Subscriber có demand và backpressure |

## 22. Kết luận

Virtual thread trong JDK 21 làm cho mô hình một thread cho mỗi task trở nên khả thi ở quy mô lớn, đặc biệt khi task thường xuyên chờ blocking I/O. Chúng giúp giảm chi phí platform thread và làm code tuần tự dễ tổ chức hơn, nhưng không tạo thêm năng lực CPU, không giới hạn số task được submit và không tự cung cấp backpressure.

Hãy phân loại workload trước khi chọn executor: virtual thread cho blocking I/O, bounded platform pool cho CPU-bound work, và admission control cho mọi resource hữu hạn. Cần quan sát pinning, queue, downstream capacity, ordering, cancellation và timeout. Khi kết hợp đúng các cơ chế này, virtual thread trở thành một lựa chọn thực thi hữu ích trong graph dataflow mà không làm mất kiểm soát tải và semantics của chương trình.
