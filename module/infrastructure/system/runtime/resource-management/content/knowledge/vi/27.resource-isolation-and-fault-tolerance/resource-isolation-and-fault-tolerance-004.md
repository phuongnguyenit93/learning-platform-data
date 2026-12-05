# Tránh dùng chung executor cho tác vụ có đặc tính chờ khác nhau

Executor là nơi tiếp nhận và điều phối task tới worker thread. Dùng một executor chung cho mọi workload có vẻ đơn giản, nhưng các task có thời gian chạy, tỷ lệ chờ I/O, mức ưu tiên và deadline khác nhau có thể cản trở lẫn nhau. Một nhóm request ngắn có thể phải chờ phía sau các batch job dài; tác vụ CPU-bound có thể không còn worker khi các worker khác đang block trên socket hoặc database; task điều khiển shutdown có thể bị mắc kẹt trong queue chứa hàng nghìn công việc nền.

Cách thiết kế phù hợp là phân loại workload theo hành vi tài nguyên rồi cô lập queue và worker cho những nhóm có đặc tính khác nhau. Ví dụ, tách CPU-bound, blocking I/O, batch và control-plane work; đặt giới hạn thread, queue, thời gian chờ và concurrency theo capacity thực tế. Tuy nhiên, mỗi executor vẫn chia sẻ CPU, heap, file descriptor và network của cùng process. Tách executor giúp giảm starvation và head-of-line blocking, nhưng không tạo thêm tài nguyên vật lý. Cần có ngân sách tổng và admission control ở cấp service.

## 1. Vì sao một executor chung có thể gây starvation?

Một executor có số worker hữu hạn. Khi tất cả worker đang bận, task mới phải chờ trong queue. Nếu các task đang chạy có đặc tính chờ khác nhau, một nhóm có thể chiếm worker trong thời gian dài và ngăn nhóm khác tiến triển.

Ví dụ một executor có 16 worker nhận:
- 8 tác vụ CPU-bound chạy tính toán liên tục.
- 6 tác vụ blocking I/O chờ remote service.
- 2 tác vụ batch giữ worker vài phút.

Nếu 8 tác vụ I/O cùng bị treo do downstream chậm, chỉ còn một phần nhỏ worker để xử lý request ngắn. Nếu queue là FIFO, task ưu tiên cao có thể nằm sau hàng nghìn batch task.

### 1.1. Head-of-line blocking

Head-of-line blocking xảy ra khi một task hoặc nhóm task ở đầu hàng đợi làm các task phía sau phải chờ dù chúng có thể chạy nhanh.

~~~text
Shared executor: 8 workers
+--------------------------------------------------+
| Worker 1..8: đang chờ socket/database hoặc batch |
+--------------------------------------------------+
                       |
                       v
                 Shared queue
     [request 5 ms] [health check] [batch] [request]
          tất cả phải chờ worker trống
~~~

Một request chỉ cần 5 ms CPU có thể chờ vài giây vì worker đang giữ bởi I/O timeout 3 giây. Latency của request khi đó bị chi phối bởi queue wait, không phải thời gian xử lý thực tế.

### 1.2. Thread starvation do blocking I/O

Blocking call giữ worker trong lúc chờ:
- Socket read hoặc connect.
- JDBC connection acquisition/query.
- HTTP response body.
- File I/O.
- Semaphore hoặc lock.
- Native call không trả về đúng hạn.

Trong thời gian chờ, worker không xử lý task khác. Nếu toàn bộ worker trong pool bị block, task mới không thể bắt đầu dù CPU có thể đang idle.

### 1.3. CPU-bound task làm chậm I/O completion

Chiều ngược lại cũng có thể xảy ra. Một lượng lớn CPU task chạy trong pool chung có thể chiếm core, làm chậm callback, timeout handler hoặc continuation cần CPU để hoàn tất I/O workflow. Queue chung không thể phân biệt task đang cần CPU với task đang cần được chạy để giải phóng resource.

### 1.4. Task nền có thể chiếm hết capacity

Batch export, báo cáo, reindex, cleanup hoặc retry có thể được submit với tốc độ cao. Nếu dùng chung executor với request interactive, workload nền có thể làm request người dùng vượt deadline dù tổng CPU vẫn chưa bão hòa.

Không chỉ thời gian chạy trung bình quan trọng. Cần xem p95/p99 task duration, thời gian block, queue residence time và mức độ burst.

## 2. Phân loại workload trước khi tách executor

Không nên tạo một pool cho mỗi class hoặc mỗi endpoint. Hãy nhóm theo cách workload sử dụng tài nguyên và yêu cầu latency.

| Nhóm workload | Đặc tính | Cơ chế thường phù hợp |
| --- | --- | --- |
| CPU-bound | Dùng CPU liên tục, ít chờ I/O | Pool có worker gần số CPU khả dụng |
| Blocking I/O | Worker thường chờ socket, DB hoặc file | Pool riêng có giới hạn và timeout |
| Latency-sensitive | Request ngắn, deadline chặt | Queue nhỏ, admission nhanh, ít bị batch chen ngang |
| Batch/background | Công việc dài, có thể trì hoãn | Pool/queue riêng, concurrency thấp |
| Control-plane | Health, shutdown, renew lease, coordination | Capacity nhỏ được bảo vệ, không phụ thuộc batch queue |
| Scheduled/maintenance | Cleanup, refresh, periodic work | Scheduler riêng, task ngắn và không block scheduler thread |
| Native/device work | Có giới hạn handle/context hoặc thread affinity | Pool hoặc limiter theo capacity thiết bị |

### 2.1. CPU-bound

CPU-bound task chủ yếu tính toán: encode nặng, image processing, compression, cryptography, parsing lớn hoặc thuật toán. Thêm worker vượt số core có thể làm context switching tăng mà throughput không tăng.

Điểm bắt đầu thường là số worker gần số CPU core mà process được phép sử dụng. Điều chỉnh bằng benchmark, tính đến container CPU quota và các thread khác của JVM. Không giả định host có 64 core nghĩa là container được dùng 64 core.

### 2.2. Blocking I/O

Blocking I/O task có thể giữ thread trong lúc chờ, vì vậy số worker có thể lớn hơn số core. Nhưng pool vẫn cần bounded:
- Connection pool hoặc remote quota.
- Maximum concurrent request.
- Queue capacity.
- Connect/read/query timeout.
- Deadline tổng.
- Cancellation thực sự dừng operation.

Tăng worker mà không tăng capacity dependency chỉ chuyển queue từ executor sang connection pool hoặc server phía dưới.

### 2.3. Latency-sensitive

Request interactive cần queue ngắn và giới hạn chờ rõ. Nếu không còn worker trong ngân sách, reject sớm có thể tốt hơn nhận thêm task rồi để chúng hết deadline trong queue.

Không nhất thiết tạo pool riêng cho từng route. Có thể nhóm các route có cùng SLO, chi phí và downstream dependencies vào một bulkhead.

### 2.4. Batch và background

Batch thường có thể chạy chậm hơn, nhưng không được phép chiếm hết worker dành cho request. Đặt:
- Concurrency thấp.
- Queue có giới hạn.
- Rate limit theo dependency.
- Deadline hoặc maximum runtime.
- Pause/resume khi request interactive cần capacity.
- Quota riêng cho CPU, DB và object storage nếu cần.

### 2.5. Control-plane work

Một số tác vụ cần chạy để service tự phục hồi hoặc dừng an toàn: heartbeat, health signal, lease renewal, timeout handling, shutdown coordinator và metrics export. Nếu chúng dùng chung queue với batch hoặc blocking workload, service có thể không tự điều khiển được khi tải cao.

Giữ capacity control-plane nhỏ và được bảo vệ. Không đưa công việc nặng vào pool này; nó chỉ nên điều phối, phát tín hiệu hoặc chạy thao tác ngắn.

## 3. Executor isolation thực sự cô lập điều gì?

Tách executor thường cô lập:
- Worker thread và số worker.
- Work queue và queue capacity.
- Rejection policy.
- Scheduling order trong nhóm.
- Metrics và lifecycle.
- Mức độ một workload chiếm worker của workload khác.

Tách executor không tự cô lập:
- CPU core và CPU quota.
- Heap, direct memory và native memory.
- File descriptor và socket.
- Connection pool nếu các executor dùng chung.
- Database/remote service quota.
- Garbage collector và safepoint.
- Process-wide locks hoặc synchronized object.

~~~text
                    JVM process
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
     CPU executor    I/O executor   Batch executor
     workers + Q     workers + Q    workers + Q
          |              |              |
          +--------------+--------------+
                         |
               Shared CPU / heap / FD
                         |
             Shared downstream budgets
~~~

Do đó, executor isolation cần phối hợp với resource isolation: connection pool, semaphore, rate limiter, byte budget và dependency bulkhead.

## 4. Khi nào nên tách executor?

Tách executor khi có ít nhất một lý do vận hành rõ:
- Một workload có thể block lâu và làm starvation workload khác.
- Workload có deadline hoặc SLO khác biệt đáng kể.
- Workload nền có thể tạo burst lớn.
- Một dependency cần giới hạn concurrency riêng.
- Một nhóm task cần rejection policy hoặc queue policy khác.
- Task điều khiển phải tiếp tục chạy khi batch queue đầy.
- Cần quan sát và điều chỉnh capacity độc lập.

Không tách chỉ vì hai task gọi hai service khác nhau nếu chúng có cùng latency, resource usage, failure mode và SLO. Tách quá nhiều pool làm tăng thread count, memory stack, scheduler overhead và số queue phải quản lý.

### 4.1. Ma trận quyết định

| Tình huống | Quyết định |
| --- | --- |
| CPU task và blocking JDBC cùng pool | Thường nên tách |
| Request ngắn và batch dài cùng queue | Nên tách hoặc dùng scheduler có priority/fairness rõ |
| Hai HTTP route cùng dependency và SLO | Có thể dùng chung pool với shared bulkhead |
| Hai dependency có quota độc lập | Cân nhắc bulkhead/pool riêng theo dependency |
| Health/shutdown task và batch queue | Bảo vệ control-plane capacity |
| Nhiều task ngắn cùng đặc tính | Có thể dùng chung executor bounded |
| Chỉ khác tên nghiệp vụ nhưng resource profile giống nhau | Không cần pool riêng |

## 5. Thiết kế bounded ThreadPoolExecutor

Một executor production cần xác định:
- Core/max worker count.
- Queue type và capacity.
- ThreadFactory và tên thread.
- Rejection policy.
- Task deadline.
- Shutdown behavior.
- Metrics.
- Owner chịu trách nhiệm đóng executor.

Ví dụ hai executor cho CPU và blocking I/O:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        cpuCount,
        cpuCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        namedThreadFactory("cpu-work"),
        new ThreadPoolExecutor.AbortPolicy());

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        32,
        32,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        namedThreadFactory("blocking-io"),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Các giá trị 32, 128 và 256 chỉ là ví dụ, không phải sizing mặc định. I/O pool cần được chọn theo thời gian chờ, connection limits và downstream capacity. CPU pool cũng phải tính các thread khác của process.

### 5.1. Vì sao queue cần bounded?

Queue unbounded có thể giữ task và payload vô hạn khi producer nhanh hơn worker. Khi queue tăng:
- Heap giữ closure và object graph.
- Deadline có thể hết trước khi task chạy.
- Latency tăng dù task duration không đổi.
- Shutdown phải xử lý backlog lớn.
- Rejection bị trì hoãn đến khi process thiếu memory.

Bounded queue tạo điểm admission rõ ràng. Khi đầy, caller phải xử lý rejection hoặc backpressure.

### 5.2. Queue unbounded làm maxPoolSize mất tác dụng như thế nào?

Với ThreadPoolExecutor, sau khi corePoolSize worker được tạo, executor thường ưu tiên enqueue task. Nếu queue unbounded luôn nhận được task, executor không cần tăng worker lên maxPoolSize. Vì vậy cấu hình core=8, max=64 nhưng queue unbounded có thể vẫn chỉ chạy 8 worker.

Nếu cần tăng worker khi queue đầy, dùng bounded queue và hiểu rõ thứ tự admission của ThreadPoolExecutor. Đừng tăng maxPoolSize mà không xem queue policy.

### 5.3. Chọn rejection policy

| Policy | Hành vi | Rủi ro |
| --- | --- | --- |
| AbortPolicy | Ném RejectedExecutionException | Caller phải xử lý và cleanup |
| CallerRunsPolicy | Thread submit chạy task | Có thể block event loop/request thread |
| DiscardPolicy | Bỏ task mới | Mất công việc và resource cleanup |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit | Có thể bỏ task quan trọng hoặc task giữ resource |

AbortPolicy thường là lựa chọn dễ quan sát nhất cho service request; caller có thể trả overload response hoặc áp dụng backpressure. CallerRuns chỉ phù hợp nếu submitter được phép thực thi loại task đó và không phải event loop/control thread.

Không dùng discard policy nếu task có ownership với ByteBuf, file, connection lease hoặc quota mà không có hook cleanup.

## 6. Sizing CPU pool và I/O pool

Không có một công thức duy nhất đúng cho mọi workload. Sizing phải bắt đầu từ CPU quota, service time, wait time, downstream limits và SLO.

### 6.1. CPU-bound pool

Điểm bắt đầu thường gần số core khả dụng. Nếu task có phần chờ nhỏ, worker count bằng core count hoặc thấp hơn có thể cho throughput tốt. Nếu JVM còn GC, Netty event loop, compiler, scheduler và framework threads, phải để headroom.

Tăng CPU worker quá cao có thể:
- Tăng context switching.
- Tăng run queue.
- Làm cache locality kém.
- Làm latency p99 xấu.
- Cạnh tranh với event loop và GC threads.

Đo CPU utilization, run queue, throughput và latency khi thay đổi từng bước.

### 6.2. Blocking I/O pool

Một heuristic thường dùng để ước lượng worker count:

~~~text
threads ≈ cores × (1 + wait_time / compute_time)
~~~

Ví dụ, task có 10 ms CPU và 90 ms chờ I/O, tỷ lệ wait/compute là 9. Với 4 core, heuristic cho khoảng 40 worker. Đây chỉ là điểm bắt đầu lý thuyết; nó không tính connection quota, downstream saturation, memory per task hay tail latency.

Không lấy con số heuristic làm max concurrency cuối cùng. Nếu database chỉ cho 20 connection, I/O pool 100 worker có thể tạo 80 thread chờ pool và giữ request context.

### 6.3. Giới hạn theo downstream trước

Ví dụ:
- JDBC pool tối đa 30 connection.
- Một operation chỉ cần một connection.
- Tối đa 30 query có thể giữ connection cùng lúc.
- I/O executor có thể có worker lớn hơn 30 nếu nhiều task làm bước khác trước/sau DB, nhưng phần gọi DB cần bulkhead 30 hoặc thấp hơn.

Nếu một task giữ connection trong khi chờ HTTP khác, cần xem lại thứ tự resource acquisition và tách phase để không giữ scarce connection lâu.

### 6.4. Container CPU quota

Runtime.availableProcessors() phụ thuộc JDK và cấu hình container support. Kiểm tra JVM version và container CPU limit thực tế. Trong môi trường có CPU quota fractional hoặc cgroup throttling, con số processor có thể không phản ánh hoàn toàn throughput có thể đạt.

Không so sánh worker count chỉ với số core của host.

## 7. Cô lập bằng executor hay bằng semaphore?

Executor giới hạn worker và queue của task. Semaphore giới hạn số operation được phép sử dụng một tài nguyên hoặc dependency.

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Không để blocking I/O chiếm CPU workers | Executor riêng |
| Giới hạn tối đa 20 query đang giữ connection | Semaphore hoặc connection pool limit |
| Giới hạn số task chờ | Bounded executor queue |
| Giới hạn số request/giây | Rate limiter |
| Giới hạn pending payload theo byte | Weighted semaphore/byte budget |
| Ngăn một dependency lỗi chiếm toàn service | Bulkhead + circuit breaker |
| Giữ control task chạy khi batch backlog lớn | Executor/control queue riêng |

Một I/O executor có 100 worker nhưng semaphore 20 cho database sẽ cho phép tối đa 20 operation vào DB. 80 worker còn lại có thể xử lý các phase khác hoặc chờ semaphore; nếu chúng chỉ đứng chờ, queue và worker sizing vẫn chưa hợp lý.

### 7.1. Đặt semaphore gần resource

Acquire permit ngay trước khi sử dụng scarce resource và release khi operation thực sự kết thúc. Không acquire từ đầu workflow rồi giữ permit trong khi xử lý CPU hoặc backoff nếu permit chỉ giới hạn active DB operation.

Với async operation, release permit khi Future/publisher hoàn tất hoặc cancellation đã dừng underlying operation. Không release chỉ vì caller đã nhận timeout.

## 8. Không dùng chung executor cho blocking và CPU work

Ví dụ anti-pattern:

~~~java
ExecutorService shared = Executors.newFixedThreadPool(16);

CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> computeHeavyResult(),
                shared)
        .thenApplyAsync(
                value -> blockingHttpCall(value),
                shared);
~~~

Nếu nhiều blockingHttpCall chiếm cả 16 worker, computeHeavyResult hoặc continuation khác có thể bị đói worker. Ngược lại, CPU task dài cũng có thể làm I/O completion chờ.

Tách theo đặc tính:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> computeHeavyResult(),
                cpuExecutor)
        .thenApplyAsync(
                value -> blockingHttpCall(value),
                ioExecutor);
~~~

Cần lưu ý:
- Mỗi stage chuyển executor là một async boundary.
- Payload được giữ giữa các stage.
- Exception và cancellation phải truyền qua chain.
- Queue của mỗi executor đều cần bounded.
- Nếu stage tiếp theo bị reject, resource đã tạo ở stage trước phải cleanup.

Không thêm async boundary chỉ để “cho chạy song song”. Mỗi boundary có queue và ownership cost.

## 9. CompletableFuture và common pool

Các overload async không truyền executor thường dùng ForkJoinPool.commonPool() theo contract của CompletableFuture. Common pool được chia sẻ với các thành phần khác của JVM/application; blocking call trong đó có thể ảnh hưởng công việc khác.

Ví dụ cần tránh khi callDependency là blocking:

~~~java
CompletableFuture.supplyAsync(() -> callBlockingDatabase());
~~~

Ưu tiên truyền executor dành cho blocking workload:

~~~java
CompletableFuture.supplyAsync(
        () -> callBlockingDatabase(),
        databaseExecutor);
~~~

Không giả định common pool tự tăng worker vô hạn khi blocking. ForkJoinPool có cơ chế compensation trong một số tình huống và hỗ trợ ManagedBlocker, nhưng đó không phải lý do để đưa mọi blocking I/O vào common pool.

Nếu dùng ForkJoinPool cho CPU-oriented fork/join work, giữ blocking I/O ở executor hoặc API phù hợp khác.

## 10. Virtual threads thay đổi cách quản lý thread, không xóa giới hạn resource

Virtual thread phù hợp với nhiều task blocking I/O vì chi phí mỗi thread thấp hơn platform thread. Có thể tạo một virtual thread cho mỗi task:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> future =
            executor.submit(() -> blockingHttpCall());
    Response response = future.get();
}
~~~

Không cần pool virtual thread như pool platform worker để tái sử dụng thread. Tuy nhiên, virtual thread không làm các tài nguyên sau trở nên vô hạn:
- Connection pool.
- Socket/file descriptor.
- Database session.
- Native memory.
- Remote service quota.
- CPU.
- Pending payload và request context.

### 10.1. Giới hạn bằng semaphore/bulkhead

Nếu database chỉ chịu 25 operation đồng thời, dùng semaphore hoặc pool connection để giới hạn DB access dù có hàng nghìn virtual thread.

~~~java
if (!databasePermits.tryAcquire()) {
    throw new RejectedExecutionException("database capacity exhausted");
}

try {
    return queryDatabase();
} finally {
    databasePermits.release();
}
~~~

Trong code thực tế, permit phải được giữ đến khi query thực sự kết thúc. Nếu operation được chuyển sang async callback, không release permit ngay khi method trả về Future.

### 10.2. Không biến virtual thread thành queue unbounded

Tạo hàng triệu virtual thread có thể vẫn giữ hàng triệu request object, payload và continuation. Admission control cần diễn ra trước khi tạo task hoặc capture payload lớn.

Virtual thread giảm chi phí thread scheduling trong nhiều trường hợp; nó không thay thế bounded ingress, queue, byte budget và downstream concurrency limit.

## 11. Cô lập scheduler và event loop

Một số framework có scheduler riêng cho CPU, blocking và event loop. Không đưa blocking work vào event loop hoặc scheduler chuyên xử lý callback ngắn.

### 11.1. Netty event loop

Event loop phục vụ nhiều channel. Một handler block vài trăm mili giây có thể làm chậm mọi channel gắn với loop đó. Chuyển blocking work sang worker executor bounded, rồi trả kết quả về event loop nếu cần cập nhật channel state.

Không tạo một executor unbounded cho mỗi channel. Dùng pool chia sẻ theo workload class với per-channel/per-connection admission nếu cần.

### 11.2. Reactor scheduler

Reactor cung cấp scheduler cho CPU-oriented và blocking-oriented workload. Có thể dùng publishOn/subscribeOn để chuyển execution context, nhưng mỗi boundary có thể giữ queue và prefetch.

Dùng scheduler bounded phù hợp; tránh tạo scheduler mới cho mỗi request. Quản lý dispose lifecycle của scheduler do application sở hữu. Không dispose scheduler shared do framework hoặc component khác sở hữu.

### 11.3. Scheduled executor

Scheduled executor nên thực hiện callback ngắn như trigger timeout hoặc enqueue công việc. Không chạy cleanup blocking, report generation hoặc network call dài trực tiếp trên scheduler thread; chuyển sang executor phù hợp.

Một periodic task bị block có thể làm trễ các scheduled task khác dùng chung scheduler.

## 12. Queue isolation và deadline

Tách worker mà vẫn dùng queue quá lớn không bảo vệ latency. Một latency-sensitive pool có queue 100.000 task có thể giữ request quá deadline trước khi worker bắt đầu.

### 12.1. Queue wait budget

Nếu deadline tổng là 500 ms và task đã chờ 450 ms, chỉ còn 50 ms cho execution và cleanup. Không bắt đầu task nếu remaining budget không đủ hữu ích.

Gắn deadline vào task context và kiểm tra:
- Khi submit.
- Khi worker dequeue/claim.
- Trước mỗi blocking phase.
- Trước retry hoặc downstream call.

### 12.2. Chọn queue capacity theo thời gian chờ cho phép

Nếu arrival rate trung bình là 200 task/giây và queue capacity là 1.000, backlog đầy có thể tương đương khoảng 5 giây chờ ở tốc độ đó. Đây chỉ là ước lượng đơn giản; khi service rate thấp hơn arrival rate, queue tiếp tục tăng và thời gian chờ lớn hơn.

Queue capacity nên bắt nguồn từ queue wait SLO và memory budget, không phải chỉ từ một số tròn lớn.

### 12.3. Bounded queue theo bytes

Task có thể capture payload khác kích thước. Giới hạn queue theo item count chưa đủ. Cân nhắc byte budget:
- Reserve byte trước khi enqueue.
- Reject nếu không đủ budget.
- Giải phóng reservation sau completion, cancellation hoặc rejection cleanup.
- Giữ reservation trong khi worker vẫn dùng payload.
- Không đếm một allocation shared nhiều lần nếu chỉ có một vùng memory vật lý.

## 13. Rejection, cancellation và cleanup

Khi executor reject task, task có thể đã được tạo và đã giữ resource. Caller phải cleanup những resource chưa chuyển ownership.

Khi queued task bị cancel:
- Gỡ đúng task wrapper khỏi queue nếu API hỗ trợ.
- Ngăn worker bắt đầu task bằng atomic state transition.
- Cleanup payload/lease mà task sở hữu.
- Release byte budget và semaphore reservation.

Khi running task bị cancel:
- Gửi cancellation token/interrupt hoặc gọi API cancel chuyên dụng.
- Chờ operation ngừng sử dụng resource.
- Worker cleanup trong finally.
- Không close connection hoặc ByteBuf từ caller nếu worker vẫn đang dùng.

### 13.1. Không dùng DiscardPolicy cho task giữ resource

DiscardPolicy có thể bỏ task mà không thông báo đầy đủ cho code sở hữu resource. Nếu task giữ file, buffer hoặc lease, việc discard không cleanup sẽ gây leak.

AbortPolicy giúp caller xử lý rejection tường minh. Nếu dùng policy khác, cần rejection handler có hợp đồng cleanup rõ và không chạy blocking cleanup trên event loop.

### 13.2. CallerRunsPolicy có thể phá vỡ isolation

CallerRunsPolicy chạy task trên thread submit. Điều này có thể tạo backpressure trong một số ứng dụng, nhưng cũng có thể khiến:
- Event loop chạy blocking I/O.
- HTTP request thread chạy batch job dài.
- Scheduler thread bị block.
- Control-plane callback không hoàn tất đúng hạn.

Chỉ dùng khi mọi submitter đều được phép chạy workload đó và task có thời gian chạy được kiểm soát.

## 14. Tránh pool lồng nhau và dependency deadlock

Một task chạy trong executor A có thể submit task vào executor B rồi block chờ Future. Nếu B đầy hoặc B lại chờ A, có thể xảy ra starvation/deadlock.

Ví dụ:
- A có 4 worker.
- Cả 4 worker đều submit task vào B rồi gọi get().
- B có 4 worker nhưng các task B cần callback hoặc lock do A giữ.
- Không bên nào tiến triển.

Các biện pháp:
- Tránh block chờ task con trên worker pool nhỏ.
- Dùng composition async thay get/join nếu phù hợp.
- Không giữ lock hoặc scarce resource qua Future.get().
- Xác định thứ tự dependency giữa executor.
- Tránh circular wait giữa pool.
- Có deadline cho mọi wait.

### 14.1. Một executor cho mỗi tầng có thể tạo queue chain

Tách executor ở mọi method tạo chuỗi queue và context switch. Một task có thể chờ lần lượt ở CPU queue, I/O queue, transform queue và logging queue. Mỗi queue có capacity riêng nhưng tổng latency cộng dồn.

Tách theo resource contention thực tế, không theo cấu trúc package hoặc call graph một cách máy móc.

## 15. Context propagation giữa executor

Khi chuyển task sang executor khác, ThreadLocal không tự động được truyền theo cách ứng dụng mong muốn. Các context thường gặp:
- Trace/span.
- MDC/log correlation ID.
- Security principal.
- Tenant context.
- Locale.
- Request deadline/cancellation token.

Dùng wrapper/task decorator hoặc context propagation API của framework để capture khi submit và restore/clear trong worker. Luôn clear context sau task để không rò context của request trước sang task tiếp theo.

Không giữ toàn bộ request object graph trong ThreadLocal lâu hơn task. Context chỉ nên chứa dữ liệu cần thiết.

## 16. Lifecycle và shutdown của nhiều executor

Application owner tạo executor phải đóng chúng theo thứ tự phụ thuộc.

Một trình tự tổng quát:
1. Ngừng nhận request/task mới.
2. Dừng producer và scheduler tạo thêm work.
3. Drain latency-sensitive tasks trong deadline phù hợp.
4. Cancel hoặc persist batch/background tasks theo policy.
5. Chờ I/O operations kết thúc và trả connection/stream.
6. Shutdown executor con trước executor điều phối nếu có dependency.
7. Chờ worker kết thúc trong thời gian hữu hạn.
8. Cleanup task chưa chạy được trả về từ shutdownNow().
9. Đóng client, pool và resource owner sau khi worker không còn dùng.
10. Ghi nhận task/resource còn pending khi deadline shutdown hết.

Thứ tự cụ thể phải theo dependency graph: dừng producer và upstream executor trước; giữ executor downstream còn hoạt động trong lúc task upstream vẫn có thể submit sang nó. Chỉ drain và shutdown executor đích sau khi upstream đã quiesce. Nếu shutdown pool đích quá sớm, continuation hoặc cleanup task được submit muộn sẽ bị reject.

### 16.1. shutdown và shutdownNow

shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy. shutdownNow() cố gắng interrupt worker và trả về danh sách task chưa bắt đầu; nó không bảo đảm task đang chạy đã dừng.

Phải cleanup resource do task chưa chạy sở hữu. Với task đang chạy, worker phải hoàn tất cleanup sau khi operation dừng.

### 16.2. Không shutdown executor shared do component khác sở hữu

Một component được inject executor thường chỉ được submit task. Owner cấp application hoặc framework mới quyết định shutdown. Đóng executor shared có thể làm các component khác nhận RejectedExecutionException.

### 16.3. Shutdown deadline

Không chờ executor vô hạn. Đặt graceful timeout, sau đó gửi cancellation và xử lý never-started tasks. Nếu operation không thể dừng, ghi nhận trạng thái stuck và để process termination policy xử lý; không tuyên bố resource đã cleanup thành công khi worker vẫn đang dùng nó.

## 17. Observability theo từng workload class

Mỗi executor nên có metric riêng:
- Active worker count.
- Pool size và largest pool size.
- Queue depth và remaining capacity.
- Queue wait duration.
- Task execution duration.
- Rejected task count.
- Cancelled-before-start count.
- Running cancellation request/completion.
- Completed/failed task count.
- Long-running task count.
- Shutdown drain duration.

Kết hợp metrics resource:
- CPU utilization và throttling.
- JVM heap và allocation rate.
- Direct/native memory.
- Open file descriptors và sockets.
- Connection pool active/idle/pending.
- Downstream latency và error rate.
- Retry rate và circuit breaker state.

### 17.1. Queue depth cần đi cùng queue age

Queue depth thấp nhưng oldest task age cao có thể chỉ ra worker bị block hoặc task priority/fairness kém. Queue depth cao nhưng age thấp có thể là burst ngắn đang được xử lý.

Theo dõi p50/p95/p99 queue wait và task duration theo workload class.

### 17.2. Tên thread giúp điều tra

Dùng ThreadFactory đặt tên có cấu trúc:
- cpu-work-1.
- blocking-db-1.
- blocking-http-1.
- batch-export-1.
- control-plane-1.

Thread name hữu ích trong thread dump, JFR và log. Không đặt tên chứa request ID hoặc dữ liệu nhạy cảm.

### 17.3. Phát hiện starvation

Dấu hiệu:
- Queue wait tăng nhưng CPU không cao.
- Worker thread dump chủ yếu WAITING/BLOCKED trong cùng dependency.
- Task ngắn chờ lâu phía sau task dài.
- Rejection tăng trong khi throughput thấp.
- Control-plane heartbeat hoặc scheduled task bị trễ.
- Connection pool pending tăng cùng executor queue.

Phân biệt executor starvation với downstream saturation và lock contention trước khi tăng worker count.

## 18. Ví dụ kiến trúc executor theo workload

Một service có thể quản lý các nhóm sau:

~~~text
Application task admission
        |
        +--> CPU pool (bounded queue)
        |       +--> transform / compression
        |
        +--> DB I/O pool (bounded queue)
        |       +--> DB bulkhead / connection pool
        |
        +--> HTTP I/O pool (bounded queue)
        |       +--> per-dependency semaphore
        |
        +--> Batch pool (small concurrency)
        |       +--> rate limit / pause
        |
        +--> Control scheduler (small protected capacity)
                +--> timeout / heartbeat / shutdown signals
~~~

Mỗi pool có:
- Owner và shutdown lifecycle.
- Worker limit.
- Queue capacity và byte budget nếu cần.
- Rejection policy.
- Deadline/cancellation semantics.
- Metrics.
- Downstream resource budget.

Không nhất thiết phải có đủ năm pool. Đây là cách chia theo workload class khi các nhóm thực sự có failure mode hoặc SLO khác nhau.

## 19. Quy trình thiết kế và tuning

1. Liệt kê task classes và đánh dấu CPU time, blocking time, payload size, deadline.
2. Xác định dependency và resource mà mỗi task giữ.
3. Tìm nhóm task có thể block hoặc làm starvation lẫn nhau.
4. Chọn các executor/bulkhead cần tách.
5. Đặt worker count theo CPU quota và downstream limits.
6. Đặt bounded queue theo queue wait SLO và memory budget.
7. Chọn rejection policy phù hợp thread submitter.
8. Propagate deadline và cancellation qua các stage.
9. Bảo đảm rejection/cancel/shutdown cleanup resource đúng owner.
10. Load test với dependency chậm, burst và batch backlog.
11. Theo dõi queue wait, task duration, CPU throttling và pool pending.
12. Điều chỉnh từng giới hạn một và xác minh p95/p99.
13. Kiểm tra toàn fleet khi autoscaling và rolling deployment.

### 19.1. Khi nào tăng worker?

Tăng worker có thể hợp lý nếu:
- Queue wait cao.
- Worker thường chờ I/O.
- Dependency còn capacity.
- Connection pool còn slot.
- Memory per task còn trong budget.
- CPU chưa bị throttling nghiêm trọng.

Không tăng worker nếu:
- Downstream đã bão hòa.
- Pool pending tăng vì connection thiếu.
- CPU throttling/run queue cao.
- Task giữ resource lâu do lock hoặc deadlock.
- Queue chứa task hết deadline.
- Retry đang khuếch đại tải.

### 19.2. Khi nào giảm queue?

Giảm queue khi latency-sensitive task chờ quá lâu, payload lớn hoặc task thường hết deadline trước khi chạy. Queue nhỏ hơn có thể tăng rejection nhưng giữ hệ thống phản hồi và bảo vệ memory.

Queue lớn chỉ hợp lý khi workload có burst hữu hạn, payload nhỏ và deadline đủ dài.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng một executor cho CPU và blocking I/O | Worker starvation | Tách workload classes |
| Dùng queue unbounded | Heap và latency tăng không giới hạn | Bounded queue/admission |
| Chỉ tăng maxPoolSize nhưng queue unbounded | Pool có thể vẫn chỉ dùng core workers | Hiểu queue admission của ThreadPoolExecutor |
| Tách pool cho mọi endpoint | Quá nhiều thread và queue | Nhóm theo resource profile/SLO |
| Tăng I/O worker vượt downstream quota | Nhiều waiter và connection pressure | Bulkhead theo dependency |
| Dùng common pool cho blocking I/O | Ảnh hưởng công việc chung | Executor riêng hoặc API phù hợp |
| CallerRuns trên event loop | Event loop bị block | Reject hoặc dedicated worker |
| Dùng DiscardPolicy cho task giữ resource | Payload/lease leak | Cleanup-aware rejection |
| Tạo virtual thread vô hạn mà không admission | Giữ request/payload và quá tải dependency | Semaphore, bounded admission |
| Chỉ đo active thread | Bỏ sót queue wait và starvation | Queue depth, age, task duration |
| Shutdown pool trước resource nó đang dùng | Worker truy cập resource đã đóng | Drain worker trước dependency |
| Giữ lock khi chờ Future ở pool khác | Deadlock/starvation | Async composition và dependency order |

## 21. Checklist triển khai

- [ ] Phân loại CPU-bound, blocking I/O, latency-sensitive, batch và control-plane.
- [ ] Chỉ tách executor khi có khác biệt workload/SLO/failure mode thực tế.
- [ ] CPU pool được sizing theo CPU quota và headroom.
- [ ] I/O pool được sizing theo wait time và downstream capacity.
- [ ] Mỗi executor có bounded queue và rejection policy rõ.
- [ ] Queue capacity dựa trên queue wait SLO và memory budget.
- [ ] Có byte budget cho task giữ payload lớn.
- [ ] Có semaphore/bulkhead theo connection hoặc dependency.
- [ ] Không đưa blocking work vào event loop hoặc common pool tùy tiện.
- [ ] Virtual thread vẫn có admission và resource concurrency limit.
- [ ] Deadline/cancellation được truyền qua các async stage.
- [ ] Rejection, cancellation và shutdown cleanup resource đúng ownership.
- [ ] Không giữ lock/connection/permit khi block chờ pool khác hoặc backoff.
- [ ] Context propagation không để rò ThreadLocal.
- [ ] Executor owner và shutdown order rõ ràng.
- [ ] Theo dõi queue wait, queue age, execution duration và rejection.
- [ ] Load test dependency slow, burst, batch backlog và shutdown.

Không dùng chung executor cho workload có đặc tính chờ khác nhau khi chúng có thể làm starvation hoặc phá SLO của nhau. Tách CPU-bound, blocking I/O, batch và control-plane theo nhu cầu thực tế; đặt giới hạn worker, queue và downstream concurrency riêng; giữ một ngân sách tổng cho CPU, memory, file descriptor và dependency. Executor isolation giúp một nhóm task không chiếm worker của nhóm khác, nhưng chỉ bounded admission, deadline, cancellation và resource ownership mới giúp toàn service tiếp tục ổn định khi tải tăng hoặc dependency suy giảm.
