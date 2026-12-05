# Chọn executor theo tải CPU-bound và tải chờ I/O

Executor quyết định cách ứng dụng đưa tác vụ vào hàng đợi, phân công worker và giới hạn số công việc chạy đồng thời. Chọn executor phù hợp giúp sử dụng CPU hiệu quả, giữ độ trễ ổn định và bảo vệ các tài nguyên runtime như heap, native thread, socket, connection pool và buffer. Chọn sai có thể khiến CPU bị oversubscription, worker bị giữ trong lúc chờ I/O, queue phình to hoặc các dịch vụ phụ thuộc bị quá tải.

Hai nhóm workload cần được phân biệt trước tiên:

- **CPU-bound:** phần lớn thời gian của tác vụ dùng CPU để tính toán. Ví dụ: mã hóa, nén, xử lý ảnh, tính toán số hoặc biến đổi dữ liệu trong bộ nhớ.
- **I/O-bound:** phần lớn thời gian của tác vụ chờ database, network, file hoặc dịch vụ khác. Ví dụ: gọi HTTP, truy vấn database, đọc file hoặc chờ message broker.

Một executor tốt không chỉ có số thread phù hợp. Nó còn cần queue có giới hạn, chính sách khi quá tải, timeout, ownership và quy trình shutdown. Bài học này giúp người học chọn executor theo đặc tính công việc, ước lượng concurrency ban đầu và xác minh cấu hình bằng metrics thay vì dùng một con số thread cho mọi loại tải.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt CPU-bound, I/O-bound và workload hỗn hợp.
- Giải thích vai trò của worker, queue, corePoolSize, maximumPoolSize và rejection policy.
- Chọn fixed/bounded ThreadPoolExecutor cho tác vụ CPU-bound và blocking I/O.
- Hiểu khi nào ForkJoinPool, virtual thread hoặc non-blocking I/O phù hợp hơn.
- Ước lượng số worker ban đầu từ CPU hiệu dụng và tỷ lệ wait/compute.
- Giới hạn queue và concurrency theo deadline, heap, connection pool và năng lực downstream.
- Thiết kế backpressure và xử lý RejectedExecutionException.
- Quản lý ownership, shutdown và cancellation của executor.
- Đo throughput, p95/p99, queue wait, CPU, thread count và dependency latency để tinh chỉnh.

## 1. Phân loại workload trước khi chọn executor

### 1.1. CPU-bound

Tác vụ CPU-bound liên tục thực thi lệnh tính toán và ít nhường CPU cho I/O. Khi một worker đang xử lý, nó thường cần được scheduler cấp CPU trong phần lớn thời gian.

Ví dụ:

- Mã hóa/giải mã dữ liệu.
- Nén/giải nén.
- Resize hoặc biến đổi ảnh.
- Tính toán báo cáo lớn trong bộ nhớ.
- Phân tích dữ liệu, scoring hoặc xử lý số.
- Parse/transform payload lớn nếu chi phí CPU chiếm ưu thế.

Với CPU-bound, số worker hữu ích thường gần số CPU hiệu dụng được cấp cho process/container. Nếu số worker runnable vượt đáng kể số CPU, chúng phải luân phiên sử dụng CPU và có thể làm tăng context switch, run queue, cache miss và tail latency.

### 1.2. I/O-bound

Tác vụ I/O-bound thường xen kẽ giữa các đoạn xử lý CPU ngắn và thời gian chờ. Trong lúc một platform thread chờ database hoặc network, CPU có thể xử lý công việc khác.

Ví dụ:

- Gọi REST/gRPC service.
- Truy vấn database.
- Đọc/ghi file.
- Chờ message broker hoặc object storage.
- Chờ connection hoặc response từ dịch vụ phụ thuộc.

Vì worker thường không sử dụng CPU liên tục, số worker có thể lớn hơn số CPU hiệu dụng. Tuy nhiên, tăng worker chỉ hữu ích khi hệ thống phía sau có thể xử lý concurrency đó. Nếu database chỉ cho phép 30 connection, tạo 300 worker chờ database có thể làm queue và memory tăng mà không tăng throughput.

### 1.3. Workload hỗn hợp

Một request có thể gồm nhiều giai đoạn:

1. Nhận request và kiểm tra dữ liệu.
2. Đọc dữ liệu từ database.
3. Tính toán hoặc biến đổi payload.
4. Gọi dịch vụ bên ngoài.
5. Ghi kết quả.

Nếu một worker giữ nguyên thread trong toàn bộ chuỗi blocking, thời gian chờ I/O làm worker không thể xử lý công việc khác. Có thể tách giai đoạn CPU-bound và I/O-bound thành các executor riêng, nhưng việc tách phải tính đến chi phí chuyển task, queue, thứ tự và deadline.

Không phải lúc nào cũng cần nhiều executor. Chỉ tách khi workload có đặc tính tài nguyên khác nhau, cần isolation hoặc cần giới hạn concurrency riêng.

## 2. Executor quản lý những gì?

Executor là abstraction nhận task và quyết định khi nào, ở đâu task được thực thi. Với ThreadPoolExecutor, các thành phần quan trọng gồm:

- **Core workers:** số worker nền mà pool duy trì theo cấu hình.
- **Maximum workers:** giới hạn worker tối đa có thể tạo.
- **Work queue:** nơi giữ task đang chờ worker.
- **ThreadFactory:** tạo thread và cấu hình tên/thuộc tính.
- **Rejection handler:** xử lý task mới khi executor không thể nhận thêm.
- **Lifecycle:** trạng thái nhận task, shutdown và termination.

Luồng xử lý tổng quát:

~~~mermaid
flowchart TD
    A[Caller submit task] --> B{Executor đang chạy?}
    B -- Không --> R[Reject task]
    B -- Có --> C{Worker dưới core?}
    C -- Có --> D[Tạo worker chạy task]
    C -- Không --> E{Queue nhận task?}
    E -- Có --> F[Task chờ trong queue]
    E -- Không --> G{Worker dưới maximum?}
    G -- Có --> H[Tạo thêm worker chạy task]
    G -- Không --> R
~~~

Sơ đồ thể hiện logic điển hình của ThreadPoolExecutor. Sau khi task được queue nhận, executor còn kiểm tra trạng thái để xử lý race với shutdown; nếu không thể giữ task trong executor, task có thể bị remove và reject.

Executor không tự làm cho task nhanh hơn. Nó tổ chức concurrency, queue và lifecycle. Năng lực xử lý vẫn bị giới hạn bởi CPU, memory, network, connection pool và dependency.

## 3. Cách ThreadPoolExecutor quyết định tạo worker hay queue task

Thứ tự xử lý của ThreadPoolExecutor rất quan trọng khi chọn cấu hình:

1. Nếu số worker đang chạy nhỏ hơn corePoolSize, executor thường tạo worker mới để chạy task.
2. Khi đã đạt corePoolSize, executor thử đưa task vào queue.
3. Nếu queue không nhận được task, executor thử tạo worker mới cho đến maximumPoolSize.
4. Nếu queue đầy và pool đã đạt maximumPoolSize, task bị reject theo RejectedExecutionHandler.

Điều này có nghĩa queue capacity ảnh hưởng trực tiếp đến việc pool có mở rộng từ core lên maximum hay không.

### Ví dụ về unbounded queue

Executors.newFixedThreadPool(n) sử dụng số worker cố định nhưng queue mặc định không giới hạn. Khi tất cả worker bận, task mới tiếp tục được queue nhận. Vì queue không đầy, pool không cần mở rộng vượt core size và task có thể tích tụ vô hạn.

Executors.newSingleThreadExecutor() cũng dùng queue không giới hạn. Nó hữu ích cho xử lý tuần tự, nhưng không tự bảo vệ ứng dụng khỏi lượng task chờ tăng không giới hạn.

Unbounded queue có thể gây:

- Heap tăng do queue giữ Runnable/Callable và object mà task capture.
- Request chờ lâu hơn deadline.
- Latency tăng dù số worker không đổi.
- Native resource bị giữ nếu task đã acquire connection/buffer trước khi submit.
- OutOfMemoryError nếu tốc độ submit dài hạn vượt tốc độ xử lý.

Vì vậy, với workload có thể tăng không giới hạn, cần queue hữu hạn và chính sách overload rõ ràng.

### Ví dụ về SynchronousQueue

Executors.newCachedThreadPool() dùng SynchronousQueue, không giữ task trong queue theo cách thông thường; task cần được handoff trực tiếp cho worker. Pool có thể tạo rất nhiều platform thread khi tải tăng, với maximumPoolSize rất lớn.

Cached pool có thể phù hợp với một số workload ngắn, biến động và đã có giới hạn ở tầng khác. Nhưng nếu task block lâu hoặc traffic không được giới hạn, số native thread có thể tăng mạnh. Không dùng nó như lựa chọn mặc định cho mọi dịch vụ I/O.

## 4. Chọn executor cho CPU-bound

Với CPU-bound, baseline thường là số worker gần số CPU hiệu dụng. Có thể bắt đầu từ:

**CPU worker baseline ≈ số CPU hiệu dụng**

Runtime có thể cung cấp số processor khả dụng:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();
~~~

Giá trị này thường là điểm bắt đầu phù hợp trong JVM hiện đại có nhận biết container. Tuy nhiên, hãy xác minh CPU quota, cpuset, phiên bản JDK và cấu hình runtime. Với quota phân số hoặc môi trường phức tạp, availableProcessors() có thể không mô tả hoàn hảo ngân sách CPU theo thời gian.

Ví dụ container được cấp 4 CPU hiệu dụng thì có thể bắt đầu benchmark với 4 worker CPU-bound. Nếu tác vụ có critical section, memory bandwidth hoặc GC pressure, số worker tối ưu có thể thấp hơn hoặc khác một chút.

### Cấu hình CPU pool có queue giới hạn

~~~java
int cpuWorkers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    namedThreadFactory("cpu-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Hai ví dụ pool dùng helper đặt tên worker sau đây. Tên có prefix theo loại workload giúp lọc thread dump và phân biệt CPU worker với I/O worker:

~~~java
static ThreadFactory namedThreadFactory(String prefix) {
    AtomicInteger sequence = new AtomicInteger();
    ThreadFactory delegate = Executors.defaultThreadFactory();

    return task -> {
        Thread thread = delegate.newThread(task);
        thread.setName(prefix + "-" + sequence.incrementAndGet());
        return thread;
    };
}
~~~

Helper cần các import ThreadFactory, Executors và AtomicInteger. Trong code sản phẩm, có thể bổ sung uncaught exception handler và thuộc tính daemon theo lifecycle của service.

Cấu hình này có:

- Số worker cố định gần số CPU hiệu dụng.
- Queue tối đa 128 task để hấp thụ burst ngắn.
- AbortPolicy để caller nhận RejectedExecutionException khi pool và queue đầy.

128 chỉ là giá trị minh họa. Cần chọn queue theo deadline và tốc độ xử lý. Nếu task CPU-bound mất 200 ms, queue 128 có thể tạo thời gian chờ lớn hơn deadline của nhiều request.

### Vì sao không tăng CPU pool lên hàng trăm worker?

Nếu container chỉ có 4 CPU, 100 worker CPU-bound không làm hệ thống tính toán song song trên 100 core. Nhiều worker sẽ cạnh tranh 4 CPU, tăng run queue, context switch và cache pressure. Throughput có thể đứng yên hoặc giảm trong khi p95/p99 tăng.

Nếu cần xử lý nhiều request, hãy giới hạn số tác vụ CPU đang chạy và dùng queue/admission control để điều tiết lượng chờ.

## 5. Chọn executor cho I/O-bound

Với I/O-bound dùng blocking API, worker có thể chờ trong thời gian dài. Số worker ban đầu có thể lớn hơn CPU count để bù thời gian chờ.

Một heuristic thường dùng:

**N_threads ≈ N_CPU × U_CPU × (1 + W/C)**

Trong đó:

- N_CPU: số CPU hiệu dụng.
- U_CPU: mức sử dụng CPU mục tiêu, nằm trong khoảng 0 đến 1.
- W: thời gian chờ trung bình của một tác vụ.
- C: thời gian CPU trung bình của một tác vụ.

Ví dụ:

- 8 CPU hiệu dụng.
- Mức sử dụng CPU mục tiêu 0,8.
- Mỗi tác vụ dùng 20 ms CPU.
- Mỗi tác vụ chờ I/O trung bình 80 ms.

Ước lượng:

**N_threads ≈ 8 × 0,8 × (1 + 80/20) = 32**

Có thể bắt đầu thử quanh 32 worker rồi đo. Đây là heuristic, không phải công thức bảo đảm tối ưu. Thời gian chờ có thể có phân bố đuôi dài; dependency có giới hạn connection; request có deadline; queue và memory cũng hữu hạn.

### Cấu hình I/O pool có giới hạn

~~~java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
    16,
    64,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(256),
    namedThreadFactory("io-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);

ioExecutor.allowCoreThreadTimeOut(true);
~~~

Ví dụ này cho phép pool tăng từ 16 lên tối đa 64 worker khi queue đầy. Worker vượt core có thể kết thúc sau thời gian idle; core worker cũng được phép timeout nhờ allowCoreThreadTimeOut(true).

Các giá trị 16, 64 và queue 256 chỉ minh họa. Nếu queue chưa đầy, pool sẽ queue task sau khi đạt core thay vì lập tức mở rộng lên 64. Hãy hiểu thứ tự queue-before-grow khi tinh chỉnh.

### Giới hạn theo dependency

Giả sử I/O pool có 64 worker nhưng database connection pool chỉ có 20 connection. Nếu tất cả 64 worker cùng cần database, tối đa 20 worker có thể sử dụng connection tại một thời điểm; phần còn lại có thể chờ connection và giữ thread, task context cùng object graph.

Có thể chọn một trong các cách:

- Giảm concurrency của đoạn truy cập database gần với connection capacity.
- Dùng semaphore để giới hạn số thao tác đồng thời.
- Tách executor theo dependency nếu cần isolation.
- Dùng async/non-blocking client nếu phù hợp.
- Đặt acquisition timeout và request deadline.

Không nên tăng số worker chỉ để che giấu thời gian chờ connection. Cần xem pool active, idle, pending, acquisition latency và database capacity.

## 6. Executor cho workload hỗn hợp

Một workload có bước CPU và bước I/O có thể dùng executor riêng để mỗi nhóm có ngân sách độc lập.

Ví dụ:

~~~java
CompletableFuture
    .supplyAsync(() -> loadFromRemote(id), ioExecutor)
    .thenApplyAsync(data -> transform(data), cpuExecutor)
    .thenComposeAsync(result -> saveResult(result), ioExecutor);
~~~

Ví dụ dùng I/O executor cho thao tác remote và CPU executor cho biến đổi dữ liệu. Trong ứng dụng thực tế, cần xử lý exception, timeout, cancellation và deadline xuyên suốt chuỗi future. Nếu không chỉ định executor ở các async stage, một số overload của CompletableFuture có thể dùng ForkJoinPool.commonPool().

Tách executor giúp:

- I/O worker không chiếm hết ngân sách CPU worker.
- CPU-bound task không bị backlog của network call làm chậm.
- Có metrics và queue limit riêng cho từng nhóm.
- Áp dụng rejection policy theo loại tác vụ.

Tuy nhiên, tách executor cũng tạo thêm queue và điểm chuyển task. Nếu một chuỗi gồm nhiều stage, mỗi queue có thể giữ payload hoặc context. Không truyền một object lớn qua nhiều queue nếu không cần; tránh giữ connection hoặc direct buffer trong lúc task chỉ đang chờ ở queue khác.

## 7. ForkJoinPool cho tác vụ chia nhỏ và work stealing

ForkJoinPool phù hợp với workload có thể chia thành các task nhỏ, độc lập hoặc đệ quy, ví dụ xử lý cây, parallel computation và một số pipeline dữ liệu CPU-bound.

Cơ chế work stealing cho phép worker rảnh lấy task từ queue của worker khác để cân bằng tải. Điều này hữu ích khi các nhánh tính toán có thời gian thực thi không đồng đều.

Ví dụ:

~~~java
ForkJoinPool pool = new ForkJoinPool(
    Runtime.getRuntime().availableProcessors()
);

try {
    Result result = pool.invoke(new ComputeTask(input));
    consume(result);
} finally {
    pool.shutdown();
}
~~~

ComputeTask ở đây là RecursiveTask hoặc RecursiveAction do ứng dụng định nghĩa. Pool có parallelism gần số CPU hiệu dụng là baseline thường dùng cho CPU-bound.

### Không đưa blocking I/O tùy tiện vào common pool

ForkJoinPool.commonPool() là pool dùng chung trong JVM và có thể được sử dụng bởi parallel streams hoặc CompletableFuture async stage không chỉ định executor. Nếu task trong common pool chờ database hoặc network lâu, worker có thể bị giữ và làm các tác vụ khác thiếu worker.

Với blocking operation:

- Dùng executor riêng cho blocking I/O.
- Dùng API async/non-blocking nếu phù hợp.
- Nếu cần blocking trong ForkJoinPool, xem xét ManagedBlocker và kiểm tra behavior của workload.
- Không để một tác vụ không kiểm soát chiếm common pool dùng chung.

Không dùng common pool làm executor mặc định cho mọi loại công việc trong ứng dụng server.

## 8. Virtual thread cho nhiều tác vụ blocking

Virtual thread được hỗ trợ chính thức từ JDK 21 và phù hợp với mô hình nhiều tác vụ blocking, đặc biệt khi code đang dùng API đồng bộ và cần giữ phong cách một task một thread.

Có thể tạo một virtual thread cho mỗi task:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> future = executor.submit(
        () -> httpClient.send(request, BodyHandlers.ofString())
    );

    Response response = future.get();
    process(response);
}
~~~

Ví dụ trên yêu cầu JDK 21 trở lên. ExecutorService hỗ trợ AutoCloseable từ JDK 19; try-with-resources sẽ đóng executor và chờ các task được quản lý kết thúc theo hợp đồng API.

Virtual thread không phải một platform thread pool có số worker cố định. JVM scheduler ánh xạ nhiều virtual thread lên carrier platform thread. Khi virtual thread block ở thao tác được runtime hỗ trợ, nó có thể nhường carrier để virtual thread khác chạy.

### Virtual thread không thay thế giới hạn tải

Tạo nhiều virtual thread không đồng nghĩa nên gửi vô hạn request đến database hoặc dịch vụ ngoài. Vẫn phải giới hạn:

- Database connection và transaction.
- HTTP connection/concurrent request.
- Socket và file descriptor.
- Direct buffer/native memory.
- Queue/pending task và heap giữ request context.
- Rate limit của dependency.

Có thể dùng Semaphore để giới hạn số thao tác đồng thời đến dependency:

~~~java
Semaphore databaseSlots = new Semaphore(20);

Response queryDatabase(Query query) throws InterruptedException {
    databaseSlots.acquire();
    try {
        return databaseClient.query(query);
    } finally {
        databaseSlots.release();
    }
}
~~~

Ví dụ giới hạn 20 thao tác database đồng thời. Trong code thực tế, cần áp dụng timeout/deadline cho acquire, xử lý interrupt và bảo đảm release đúng một lần. Nếu semaphore chỉ bảo vệ một thao tác cụ thể, không giữ permit trong lúc thực hiện công việc không liên quan.

Virtual thread giảm chi phí quản lý nhiều tác vụ chờ, nhưng không tăng CPU capacity và không làm dependency xử lý nhanh hơn.

## 9. Non-blocking I/O và event loop

Với non-blocking I/O, một số ít event-loop thread có thể theo dõi nhiều socket và tiếp tục xử lý khi có sự kiện sẵn sàng. Thread không bị giữ riêng cho mỗi thao tác I/O đang chờ.

Mô hình này có thể phù hợp với hệ thống nhiều kết nối đồng thời, nhưng yêu cầu:

- Không thực hiện blocking call trên event-loop thread.
- Không chạy CPU-bound task dài trên event loop.
- Chuyển công việc CPU nặng sang executor riêng.
- Giới hạn pending operation và buffer.
- Áp dụng backpressure khi downstream chậm.
- Quản lý cancellation và timeout của từng operation.

Một event loop có ít thread không có nghĩa hệ thống không có giới hạn concurrency. Socket, memory, request state, queue và downstream vẫn có thể cạn.

Không nên trộn blocking database call hoặc file I/O dài vào event loop vì một thread bị block có thể làm chậm nhiều kết nối khác.

## 10. Scheduled executor và tác vụ định kỳ

ScheduledThreadPoolExecutor phù hợp cho timer, delay và tác vụ định kỳ. Nó không nên trở thành nơi chạy các công việc CPU nặng hoặc I/O chậm mà không có kiểm soát.

Ví dụ:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
    this::refreshMetrics,
    0,
    30,
    TimeUnit.SECONDS
);
~~~

Nếu task chạy lâu hơn chu kỳ, các lần chạy định kỳ của cùng task không chạy đồng thời với nhau trong scheduleAtFixedRate; lần sau có thể bắt đầu muộn. Với scheduleWithFixedDelay, khoảng delay được tính sau khi lần chạy trước hoàn tất.

Nếu một scheduled task gọi dependency chậm, nên cân nhắc chuyển phần xử lý sang executor phù hợp và giữ scheduler chỉ làm nhiệm vụ kích hoạt. Lưu ScheduledFuture để cancel khi component kết thúc.

## 11. Queue capacity, latency và backpressure

Queue hấp thụ burst ngắn, nhưng không tạo thêm năng lực xử lý. Nếu tốc độ đến dài hạn lớn hơn tốc độ xử lý, queue sẽ tiếp tục tăng cho đến khi đầy hoặc memory cạn.

Một số nguyên tắc:

- Dùng queue hữu hạn cho workload có thể tăng đột biến.
- Chọn capacity dựa trên burst size và deadline, không chọn càng lớn càng tốt.
- Đo queue wait time riêng với task execution time.
- Không giữ connection, file handle hoặc direct buffer khi task chỉ đang chờ trong queue.
- Không queue task đã hết deadline; bỏ sớm nếu kết quả không còn hữu ích.
- Khi queue đầy, từ chối, giảm tốc độ nhận hoặc áp dụng backpressure.

### Little's Law

Trong hệ thống ổn định, Little's Law mô tả:

**L = λ × W**

Trong đó:

- L là số công việc trung bình đang ở trong hệ thống.
- λ là throughput trung bình.
- W là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn thành 200 task/giây và thời gian trung bình từ lúc nhận đến lúc hoàn tất là 0,5 giây, số task trung bình trong hệ thống xấp xỉ 100. Con số này gồm task đang chạy và task đang chờ theo phạm vi đo đã chọn.

Little's Law giúp hiểu vì sao queue và latency tăng cùng nhau. Nó không cho biết queue capacity tối ưu, nhưng nhắc rằng giữ quá nhiều task đồng thời làm tăng lượng object và context đang tồn tại.

### Ước lượng thời gian chờ queue

Một ước lượng đơn giản khi pool bão hòa:

**Queue wait ≈ số task đứng trước / throughput xử lý tổng**

Nếu 8 worker xử lý trung bình 40 task/giây mỗi worker, throughput tổng gần 320 task/giây khi workload độc lập và CPU/dependency không phải bottleneck. Queue có 320 task phía trước có thể tạo thời gian chờ xấp xỉ một giây. Đây chỉ là ước lượng; service time biến động, task không đồng nhất và scheduling làm kết quả thực tế khác.

Queue capacity cần nhỏ hơn mức khiến task hết deadline trước khi bắt đầu.

## 12. Rejection policy và xử lý quá tải

Khi executor không thể nhận task, RejectedExecutionHandler được gọi. Các policy phổ biến:

| Policy | Hành vi | Khi phù hợp / rủi ro |
|---|---|---|
| AbortPolicy | Ném RejectedExecutionException | Phù hợp khi caller cần biết task bị từ chối và xử lý rõ ràng |
| CallerRunsPolicy | Caller tự chạy task nếu executor chưa shutdown | Có thể tạo backpressure cho caller; nguy hiểm nếu caller là event loop hoặc thread nhạy latency |
| DiscardPolicy | Bỏ task mới mà không báo lỗi | Chỉ phù hợp nếu mất task được chấp nhận và có metrics riêng |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Có thể làm mất task cũ; cần hiểu thứ tự và tính idempotency |

AbortPolicy thường là lựa chọn dễ quan sát vì overload được biểu diễn bằng exception. Caller phải bắt và chuyển thành response phù hợp, retry có giới hạn hoặc backpressure.

Không retry ngay lập tức khi bị reject. Retry nóng sẽ tăng tải lên chính executor đang đầy. Nếu retry phù hợp, cần deadline, backoff và jitter; nhiều trường hợp nên từ chối request sớm để caller điều chỉnh.

CallerRunsPolicy không nên dùng trên event-loop thread hoặc thread phục vụ nhiều request khác nếu chạy task có thể block lâu. Nó có thể làm chậm caller và tạo backpressure hữu ích trong một số pipeline, nhưng phải đánh giá đường gọi.

## 13. Đặt timeout và deadline cho task

Timeout giúp giới hạn thời gian một tác vụ chờ hoặc chạy. Cần phân biệt:

- **Queue wait timeout:** thời gian task được phép chờ trước khi bắt đầu.
- **Execution timeout:** thời gian task được phép thực thi.
- **Dependency timeout:** thời gian chờ database/network/file operation.
- **Request deadline:** tổng thời gian từ nhận request đến hoàn tất response.

Một request có deadline 2 giây không nên chờ queue 3 giây rồi mới bắt đầu xử lý. Khi submit, truyền deadline hoặc thời gian còn lại vào task; trước mỗi bước I/O, tính lại budget còn lại.

Future.get(timeout) chỉ giới hạn thời gian caller chờ kết quả. Nó không tự dừng task đang chạy. Nếu timeout, cần gọi cancel(true) hoặc cơ chế cancellation phù hợp, và task phải phản ứng với interrupt/cancellation token.

Không dùng timeout riêng lẻ ở từng tầng mà không tính tổng deadline. Ví dụ ba dependency đều có timeout 2 giây có thể khiến request mất gần 6 giây nếu gọi tuần tự.

## 14. Không giữ tài nguyên đắt tiền trong lúc task chờ queue

Queue giữ tham chiếu đến task. Nếu task capture request context, payload, buffer hoặc service object, các object đó tiếp tục reachable cho đến khi task hoàn tất hoặc bị loại khỏi queue.

Một lỗi nghiêm trọng là acquire connection hoặc direct buffer trước khi submit:

~~~java
Connection connection = dataSource.getConnection();
executor.submit(() -> process(connection));
~~~

Nếu task phải chờ lâu trong queue, connection bị giữ dù chưa dùng. Nhiều task như vậy có thể làm cạn connection pool.

Cách tốt hơn là acquire tài nguyên gần thời điểm sử dụng bên trong task, đồng thời đặt timeout:

~~~java
executor.submit(() -> {
    try (Connection connection = dataSource.getConnection()) {
        process(connection);
    }
});
~~~

Ví dụ giả định acquisition có timeout được cấu hình ở pool. Cần xử lý exception và deadline phù hợp. Nếu task bị reject trước khi chạy, không có connection nào cần trả.

Nguyên tắc tương tự áp dụng với file handle, socket, direct buffer lease và semaphore permit. Chỉ acquire khi task sắp sử dụng, và release trong finally/try-with-resources.

## 15. Chọn executor theo từng nhóm workload

| Workload | Lựa chọn ban đầu | Concurrency | Điểm cần kiểm soát |
|---|---|---|---|
| CPU-bound độc lập | Fixed ThreadPoolExecutor | Gần CPU hiệu dụng | Queue hữu hạn, CPU saturation, rejection |
| CPU-bound chia nhỏ/đệ quy | ForkJoinPool | Parallelism gần CPU hiệu dụng | Không block tùy tiện, task granularity |
| Blocking I/O với platform thread | Bounded ThreadPoolExecutor | Có thể lớn hơn CPU theo wait/compute | Connection cap, timeout, queue, native thread |
| Nhiều tác vụ blocking đồng thời | Virtual-thread-per-task executor | Số task lớn nhưng có admission control | Semaphore, downstream limits, memory |
| Network event-driven | Non-blocking I/O/event loop | Nhiều socket trên ít event-loop thread | Không block event loop, buffer và backpressure |
| Timer/periodic trigger | ScheduledThreadPoolExecutor | Ít scheduler thread | Cancel task, chuyển việc nặng sang executor khác |
| Tuần tự hóa theo thứ tự | Single-thread executor hoặc queue chuyên dụng | Một worker cho luồng tuần tự | Queue bounded, task không block lâu |

Đây là điểm bắt đầu, không phải luật cứng. Một service có thể cần nhiều executor theo dependency hoặc loại công việc, nhưng số pool nên đủ ít để quản lý được ownership, queue và shutdown.

## 16. Ví dụ tổng hợp: service xử lý ảnh và lưu database

Một API nhận ảnh, thay đổi kích thước và lưu metadata:

- Đọc ảnh từ request hoặc object storage: I/O-bound.
- Decode, resize, encode: CPU-bound.
- Ghi metadata: database I/O-bound.

Có thể tổ chức:

1. Admission control giới hạn số request đang xử lý ảnh.
2. I/O executor hoặc virtual thread thực hiện thao tác đọc.
3. CPU executor có worker gần CPU hiệu dụng thực hiện resize/encode.
4. I/O executor thực hiện lưu metadata.
5. Connection pool giới hạn số transaction database đồng thời.
6. Buffer pool giới hạn direct memory và lease duration.
7. Deadline xuyên suốt request, không để task chờ queue quá lâu.
8. Rejection được chuyển thành response quá tải có thể quan sát.
9. Shutdown dừng nhận request, drain task và đóng tài nguyên theo thứ tự.

~~~mermaid
flowchart TD
    A[Nhận request] --> B[Admission control]
    B --> C[I/O: đọc ảnh]
    C --> D[CPU executor: decode/resize/encode]
    D --> E[I/O: ghi metadata]
    E --> F[Trả response]
    C -. timeout/reject .-> X[Hủy hoặc báo quá tải]
    D -. timeout/reject .-> X
    E -. timeout/reject .-> X
~~~

Nếu CPU pool có 8 worker và mỗi ảnh cần 100 ms CPU, năng lực xử lý CPU có giới hạn. Tăng I/O worker không làm resize nhanh hơn. Nếu database pool chỉ có 20 connection, tăng I/O concurrency lên 200 có thể chỉ tạo thêm 180 task chờ connection.

Mỗi giai đoạn cần đo queue wait và execution time riêng để xác định bottleneck. Đừng chỉ nhìn latency tổng rồi tăng tất cả thread pool cùng lúc.

## 17. Metrics cần theo dõi khi chọn executor

### Executor metrics

- Pool size, core size và maximum size.
- Active worker count.
- Queue depth và queue wait time.
- Task submission rate, completion rate và execution duration.
- Rejected task count.
- Completed task count.
- Shutdown/termination state.

### JVM và OS metrics

- Platform thread count và thread state distribution.
- Virtual thread/task count nếu có.
- CPU utilization, run queue, context switch và throttling.
- Heap usage, allocation rate và GC pause.
- Native memory/RSS và thread stack budget.
- Container memory limit và pids limit.

### Dependency metrics

- Connection pool active/idle/pending.
- Connection acquisition latency và timeout.
- HTTP in-flight request, response latency và error rate.
- Socket/file descriptor count.
- Direct buffer pool count/capacity/memory used.
- Retry rate và deadline exceeded.

### Đọc tín hiệu

| Quan sát | Khả năng | Hướng điều tra |
|---|---|---|
| CPU gần bão hòa, queue CPU tăng | CPU pool thiếu năng lực hoặc task quá nặng | CPU profile, thuật toán, số worker |
| CPU cao, throughput không tăng khi tăng worker | Oversubscription hoặc contention | Run queue, context switch, lock |
| I/O pool active cao, connection pending tăng | Dependency/pool là bottleneck | Connection cap, query latency, concurrency |
| Queue tăng liên tục, rejection tăng | Arrival rate vượt service rate | Backpressure, admission control, capacity |
| Thread count/RSS tăng cùng pool max | Pool mở rộng quá lớn hoặc task bị block | Thread dump, native stack, timeout |
| Queue thấp, CPU thấp, latency cao | Chờ dependency hoặc lock ngoài executor | Thread dump, dependency latency |
| Rejection tăng nhưng dependency còn khỏe | Queue/worker sizing hoặc burst policy chưa phù hợp | Task duration, queue wait, arrival pattern |

## 18. Quy trình benchmark để chọn số worker

1. Phân loại workload và xác định phần trăm thời gian CPU so với thời gian chờ.
2. Xác định CPU hiệu dụng, memory limit, pids limit và dependency capacity.
3. Chọn baseline worker: gần CPU count cho CPU-bound; dùng wait/compute heuristic cho blocking I/O.
4. Đặt queue hữu hạn và rejection policy có thể quan sát.
5. Giữ nguyên dữ liệu, JDK, JVM flags, CPU quota, memory limit và dependency khi so sánh.
6. Warm-up JVM, JIT, connection pool và cache trước khi đo.
7. Thử một dải concurrency có kiểm soát, ví dụ 1, 2, 4, 8, 16, 32 tùy ngân sách.
8. Ghi throughput, p50/p95/p99, queue wait, execution time, CPU, thread count, GC, rejection và dependency latency.
9. Lặp lại mỗi cấu hình đủ lâu để giảm nhiễu.
10. Chọn vùng cấu hình đáp ứng SLO với headroom, không chỉ cấu hình có throughput đỉnh cao nhất.
11. Kiểm tra burst, dependency chậm, timeout, cancellation và shutdown.

Không thay đổi đồng thời số worker, queue size và CPU limit nếu mục tiêu là xác định nguyên nhân. Mỗi lần thử nên thay đổi một nhóm tham số có chủ đích.

### Tiêu chí dừng tăng worker

Dừng tăng concurrency khi:

- Throughput không tăng đáng kể.
- p95/p99 bắt đầu xấu đi.
- CPU đã bão hòa hoặc throttling tăng.
- Queue wait tăng nhanh.
- Dependency latency hoặc connection pending tăng.
- Rejection/timeout tăng.
- Native memory hoặc thread count tiến gần giới hạn.

Cấu hình tốt thường nằm trong một vùng ổn định, không phải một điểm tối ưu mong manh.

## 19. Ownership và shutdown executor

Mỗi executor cần có owner rõ ràng. Owner chịu trách nhiệm:

- Tạo executor và đặt tên thread.
- Cấu hình worker, queue và rejection policy.
- Theo dõi task và xử lý lỗi.
- Ngừng nhận task mới khi shutdown.
- Hủy hoặc drain task đang chờ theo chính sách.
- Chờ task đang chạy hoàn tất trong deadline.
- Cleanup dependency sau khi worker không còn sử dụng.
- Ghi nhận task không dừng đúng hạn.

Nếu component được inject một executor dùng chung, component chỉ là borrower. Nó không được shutdown executor của owner; nó chỉ hủy task do mình submit nếu hợp đồng cho phép.

Ví dụ graceful shutdown:

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordUnstartedTasks(neverStarted);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordUnstartedTasks(neverStarted);
    Thread.currentThread().interrupt();
}
~~~

shutdown() ngừng nhận task mới và cho task đã nhận tiếp tục chạy. shutdownNow() yêu cầu interrupt task đang chạy và trả về task chưa bắt đầu; nó không bảo đảm mọi task lập tức dừng. Task phải hỗ trợ interruption/cancellation và cleanup tài nguyên trong finally.

## 20. Những anti-pattern thường gặp

- Dùng một executor duy nhất cho cả CPU-bound, blocking I/O và scheduled work.
- Dùng unbounded queue mà không đo queue wait hoặc heap retention.
- Dùng cached thread pool cho workload có thể tăng đồng thời vô hạn.
- Tăng maximumPoolSize nhưng không hiểu queue-before-grow behavior.
- Dùng common ForkJoinPool cho blocking I/O kéo dài.
- Dùng CallerRunsPolicy trên event-loop hoặc thread phục vụ request nhạy latency.
- Retry ngay khi task bị reject.
- Acquire connection hoặc direct buffer trước khi task được thực thi.
- Đặt timeout riêng lẻ mà không có deadline tổng.
- Tạo executor theo request và quên shutdown.
- Shutdown executor dùng chung do component khác sở hữu.
- Tăng số worker mà không đo dependency capacity.
- Chỉ xem CPU utilization mà bỏ qua queue wait và p95/p99.
- Dùng virtual thread nhưng không giới hạn số request đến dependency.

## 21. Checklist chọn executor

- [ ] Đã xác định workload CPU-bound, I/O-bound hay hỗn hợp.
- [ ] Số CPU hiệu dụng và CPU quota đã được xác minh.
- [ ] CPU worker có baseline gần CPU hiệu dụng và được benchmark.
- [ ] I/O concurrency được ước lượng từ wait/compute và bị giới hạn theo dependency.
- [ ] Đã hiểu thứ tự core worker → queue → maximum worker → rejection.
- [ ] Queue có giới hạn và capacity phù hợp deadline.
- [ ] Rejection policy được xử lý rõ ràng.
- [ ] Không dùng common pool cho blocking I/O kéo dài tùy tiện.
- [ ] Virtual thread được dùng cho workload phù hợp và có admission control.
- [ ] Event loop không bị block bởi tác vụ dài.
- [ ] Task không giữ connection/buffer khi còn chờ queue.
- [ ] Có queue wait, execution time, active worker, rejection và dependency metrics.
- [ ] Có timeout/deadline và cancellation hợp tác.
- [ ] Executor có owner, ThreadFactory và shutdown rõ ràng.
- [ ] Benchmark dùng cùng workload và giới hạn tài nguyên.
- [ ] Cấu hình đạt throughput và tail latency mục tiêu với headroom.

## Kết luận

CPU-bound và I/O-bound cần cách chọn executor khác nhau. CPU-bound thường bắt đầu với số worker gần CPU hiệu dụng vì thêm worker vượt năng lực CPU dễ gây oversubscription. Blocking I/O có thể cần nhiều worker hơn do thời gian chờ, nhưng concurrency phải bị giới hạn bởi connection pool, socket, memory, deadline và năng lực dependency.

ThreadPoolExecutor phải được hiểu cùng queue và rejection policy: sau khi đạt core size, executor thường queue task trước; chỉ khi queue không nhận được task mới thử mở rộng đến maximum size. Queue không giới hạn có thể giữ task và object graph vô hạn. ForkJoinPool phù hợp với tác vụ chia nhỏ CPU-bound; virtual thread hữu ích cho nhiều tác vụ blocking; non-blocking I/O phù hợp với event-driven workload khi event loop không bị block.

Hãy chọn baseline, đo queue wait, execution time, throughput, p95/p99, CPU, thread/native memory và dependency latency rồi tinh chỉnh. Executor có queue hữu hạn, backpressure, deadline, ownership và shutdown rõ ràng giúp kiểm soát tài nguyên runtime khi tải tăng.

