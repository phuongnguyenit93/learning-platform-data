# Quản lý vòng đời bộ lập lịch và tác vụ nền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **bộ lập lịch (scheduler)** với **bộ thực thi (executor)** và xác định công việc nào được phép chạy trên từng loại thread.
- Thiết kế vòng đời tác vụ refresh cache từ lúc ứng dụng khởi động, lên lịch, xếp hàng, chạy, retry đến lúc dừng ứng dụng.
- Cấu hình **Caffeine, Spring TaskScheduler, ThreadPoolTaskExecutor** và Java ExecutorService với giới hạn thread, queue, timeout và shutdown rõ ràng.
- Gộp refresh theo key bằng **single-flight**, tránh tạo hàng nghìn future hoặc tác vụ trùng cho cùng một cache entry.
- Xử lý lỗi, rejection, cancellation, task treo, exception của tác vụ định kỳ và backpressure mà không làm cạn thread.
- Phân biệt refresh cục bộ trong một JVM với refresh phối hợp giữa nhiều instance, đồng thời bảo vệ khỏi worker cũ ghi đè version mới.
- Thiết kế startup warm-up, rolling deployment và graceful shutdown để không tạo cache stampede hoặc bỏ dở tác vụ không kiểm soát.
- Đo queue age, task duration, refresh success/failure, stale version, heap/GC và độ trễ để đánh giá hiệu quả vận hành.

## 1. Vì sao cache cần quản lý vòng đời tác vụ nền?

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Nhiều chiến lược cache cần công việc chạy ngoài request:

- Làm mới entry trước khi hết hạn (*refresh-ahead*).
- Refresh khi có request đọc một entry đã qua soft TTL (*stale-while-revalidate*).
- Warm-up một tập key nóng sau deploy.
- Nhận event invalidation rồi xóa hoặc làm mới entry.
- Đối soát version/generation khi một instance bị mất thông báo.
- Dọn metadata, retry tác vụ lỗi và phát metric.

Nếu mỗi request tự tạo một thread mới, hoặc mỗi key tạo một lịch chạy vô hạn mà không quản lý, hệ thống có thể gặp **thread leak, queue phình, GC pressure, refresh storm và shutdown không hoàn tất**. Một refresh nền vốn nhằm giảm tải database lại có thể tạo tải nền lớn hơn tải request ban đầu.

Một thiết kế tốt cần trả lời:

1. **Ai kích hoạt?** Request, timer, event hay một scheduler phân phối công việc?
2. **Ai thực thi?** Thread nào được phép làm I/O, serialize và cập nhật cache?
3. **Có bao nhiêu tác vụ đồng thời?** Giới hạn theo key, instance và toàn cụm ra sao?
4. **Nếu lỗi hoặc queue đầy?** Giữ stale, retry, bỏ qua refresh hay trả lỗi?
5. **Khi ứng dụng dừng?** Ngừng nhận việc mới, chờ tác vụ đang chạy bao lâu và đóng client lúc nào?

## 2. Scheduler và executor là hai trách nhiệm khác nhau

**Scheduler** quyết định *khi nào* một công việc cần được kích hoạt. **Executor** quyết định *thread nào và bao nhiêu công việc* được thực thi.

```text
                 Scheduler
             "Đã đến lúc kiểm tra?"
                     |
                     v
          Chọn key đến hạn / nhận event
                     |
                     v
             Bounded work queue
                     |
                     v
                 Executor
           "Có worker nào rảnh?"
                     |
                     v
         Refresh / load / update cache
                     |
                     v
         Metric, kết quả và retry state
```

Ví dụ:

- Scheduler chạy một lần mỗi 30 giây để lấy **một lượng key đến hạn có giới hạn** từ index.
- Executor có 4 worker để đọc nguồn và cập nhật cache.
- Nếu queue đầy, refresh không quan trọng có thể bị từ chối; entry cũ vẫn được phục vụ nếu còn hợp lệ.
- Request không tự tạo thread; request chỉ đọc cache hoặc yêu cầu coordinator đăng ký refresh.

### Đừng chạy I/O dài trên scheduler thread

Nếu một scheduler thread vừa kiểm tra lịch vừa thực hiện truy vấn database mất 5 giây, mọi việc khác được lên lịch trên thread ấy có thể bị trễ. Dùng scheduler để **dispatch công việc nhẹ**, rồi chuyển phần I/O sang executor có giới hạn.

Có thể dùng cùng một executor cho cả hai trong hệ thống rất nhỏ, nhưng phải hiểu queue và thread pool ấy đang gánh **cả việc định thời lẫn I/O**. Với refresh quan trọng hoặc latency nhạy cảm, tách scheduler và executor giúp giới hạn ảnh hưởng tốt hơn.

## 3. Vòng đời của một refresh task

Một tác vụ nền nên có trạng thái quan sát được:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SCHEDULED: Có thời điểm chạy
    NEW --> QUEUED: Dispatch ngay
    SCHEDULED --> QUEUED: Đến hạn
    QUEUED --> RUNNING: Worker nhận việc
    QUEUED --> REJECTED: Queue đầy / executor đóng
    RUNNING --> SUCCEEDED: Nạp và ghi hợp lệ
    RUNNING --> FAILED: Timeout / exception
    RUNNING --> CANCELLED: Hủy hợp tác
    FAILED --> SCHEDULED: Retry theo backoff
    FAILED --> DEAD: Hết retry budget / lỗi vĩnh viễn
    REJECTED --> SCHEDULED: Thử lại sau nếu còn cần
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    DEAD --> [*]
```

Không phải mọi trạng thái đều phải lưu trong database. Nhưng hệ thống phải phân biệt:

- **Đã lên lịch** nhưng chưa đến giờ.
- **Đang chờ** trong queue.
- **Đang chạy** trên worker.
- **Đã bị từ chối** vì capacity.
- **Đã thất bại** do nguồn hoặc logic.
- **Đã hủy** vì entry bị invalidation hoặc ứng dụng shutdown.
- **Đã hoàn tất** và cache đã được ghi theo version/generation hợp lệ.

Nếu chỉ có một boolean `refreshing=true` mà không có timeout/cleanup, một worker chết hoặc callback không chạy có thể khiến key bị đánh dấu refresh mãi mãi.

## 4. Không tạo một scheduler hoặc thread cho mỗi key

Một anti-pattern thường gặp:

```java
// KHÔNG NÊN: mỗi request tạo một thread mới
public ProductView get(ProductKey key) {
    new Thread(() -> refresh(key)).start();
    return cache.getIfPresent(key);
}
```

Khi có 5.000 request cùng key, có thể tạo 5.000 thread. Hệ điều hành, stack memory, context switching và connection pool nhanh chóng trở thành bottleneck.

Một anti-pattern khác là tạo một lịch định kỳ riêng cho từng key:

```java
// KHÔNG NÊN: mỗi key sở hữu một lịch vô hạn không được quản lý
for (ProductKey key : allProducts) {
    scheduler.scheduleAtFixedRate(
        () -> refresh(key), 0, 30, TimeUnit.SECONDS);
}
```

Với hàng triệu key, số task và đối tượng schedule có thể lớn hơn nhiều so với số key thực sự được đọc. Nhiều lịch còn tiếp tục tồn tại sau khi key bị eviction.

### Cách tổ chức phù hợp hơn

- Một scheduler hoặc một số ít scheduler có pool cố định.
- Một executor có **số worker và queue hữu hạn**.
- Một index/danh sách **key thực sự cần refresh**, có giới hạn batch.
- Single-flight theo key để request lặp không tạo task trùng.
- Tác vụ hoàn tất thì xóa trạng thái in-flight và giải phóng reference.
- Key bị invalidation/eviction thì bỏ lịch hoặc để scheduler kiểm tra generation trước khi chạy.

Không cần refresh tất cả entry trong Caffeine đúng thời điểm hết soft TTL. Chỉ refresh **working set có nhu cầu**, trừ khi nghiệp vụ yêu cầu một tác vụ đồng bộ cụ thể.

## 5. Lên lịch định kỳ: fixed rate và fixed delay

Java cung cấp `ScheduledExecutorService` với các cách chạy phổ biến:

| Cơ chế | Ý nghĩa | Phù hợp khi |
| --- | --- | --- |
| `scheduleAtFixedRate` | Các lần chạy được căn theo mốc thời gian định kỳ; lần sau dựa trên lịch đã đặt | Công việc nhẹ cần cadence tương đối ổn định |
| `scheduleWithFixedDelay` | Chờ một khoảng sau khi lần trước kết thúc rồi mới bắt đầu lần tiếp | Polling hoặc quét batch không cần bắt kịp mốc cố định |
| `schedule` một lần | Chạy sau một delay cụ thể | Retry theo backoff, refresh được lên lịch riêng |

Ví dụ với fixed delay:

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

scheduler.scheduleWithFixedDelay(
    this::dispatchDueRefreshes,
    5,
    30,
    TimeUnit.SECONDS
);
```

Đoạn code trên minh họa cách dùng API JDK, **chưa phải cấu hình production** vì chưa thể hiện shutdown và xử lý lỗi đầy đủ.

### Fixed rate không có nghĩa worker luôn chạy đúng giờ

Nếu một tác vụ định kỳ mất 40 giây nhưng cadence là 30 giây, scheduler không thể làm cho nó hoàn thành trong 30 giây. Với `ScheduledExecutorService`, các lần chạy định kỳ của cùng một periodic task không chạy chồng lên nhau; nếu lần chạy lâu, lần sau bị trễ theo lịch. Nếu task chỉ dispatch một batch rồi trả về nhanh, các batch được chuyển sang executor **có thể chồng lấn** nếu executor còn capacity.

### Chọn fixed delay khi cần tránh polling dồn

Một vòng poll mất 8 giây và fixed delay 30 giây thường bắt đầu lần tiếp theo sau khi lần trước kết thúc cộng 30 giây. Đây là lựa chọn dễ dự đoán khi việc kiểm tra phụ thuộc kết quả lần trước.

### Jitter để tránh nhiều instance đồng bộ

Nếu 20 instance cùng khởi động và đều chạy refresh lúc giây thứ 0, chúng có thể đồng loạt gọi nguồn. Dùng **initial delay ngẫu nhiên có giới hạn**, hoặc jitter cadence theo instance/key, giúp phân tán tải. Jitter không thay thế giới hạn concurrency và không được làm vượt hard deadline nghiệp vụ.

## 6. Dùng scheduler để dispatch batch có giới hạn

Không quét toàn bộ cache để tìm mọi entry hết hạn trên mỗi tick. Hãy dùng một index công việc đến hạn hoặc một tập hot key được quản lý:

```java
@Component
public class RefreshDispatcher {
    private final DueKeyIndex dueKeys;
    private final RefreshCoordinator coordinator;

    public RefreshDispatcher(
            DueKeyIndex dueKeys,
            RefreshCoordinator coordinator) {
        this.dueKeys = dueKeys;
        this.coordinator = coordinator;
    }

    @Scheduled(fixedDelay = 30_000, initialDelay = 5_000)
    public void dispatchDueKeys() {
        // Chỉ lấy một batch hữu hạn; không tải toàn bộ key vào RAM.
        List<ProductKey> batch = dueKeys.claimBatch(200);
        for (ProductKey key : batch) {
            coordinator.requestRefresh(key);
        }
    }
}
```

`DueKeyIndex` là abstraction của ứng dụng; nó có thể dựa trên priority queue local, Redis sorted set hoặc một nguồn công việc bền. Cần xác định **claim** có atomic không, key có thể được lấy bởi nhiều instance không và xử lý thế nào nếu process chết sau claim.

Điều phối này chỉ dispatch; không chạy I/O nguồn trực tiếp trên scheduler thread. Nếu `requestRefresh` có thể block hoặc scan lớn, scheduler vẫn có nguy cơ bị chiếm lâu.

### Batch size và cadence

Nếu mỗi tick lấy 200 key và chạy 30 giây một lần, throughput dispatch lý thuyết là khoảng:

\[
200/30 \approx 6.67\ \text{key/giây}.
\]

Đây chỉ là **tốc độ dispatch**, không phải tốc độ refresh thành công. Nếu nguồn chỉ chịu được 5 refresh/giây, phải giảm batch/concurrency hoặc tăng khoảng poll; nếu queue tồn đọng, đo **queue age** và bỏ/ưu tiên key theo mức độ quan trọng.

## 7. Executor phải có giới hạn thread và queue

Không dùng pool không giới hạn cho refresh. Một cấu hình JDK minh họa:

```java
AtomicInteger sequence = new AtomicInteger();
ThreadFactory threadFactory = runnable -> {
    Thread thread = new Thread(
        runnable, "cache-refresh-" + sequence.incrementAndGet());
    thread.setDaemon(false);
    return thread;
};

ExecutorService refreshExecutor = new ThreadPoolExecutor(
    4, 8, 30, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(500),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

Ví dụ có 4 core worker, tối đa 8 worker và queue 500 task. Các con số phải dựa trên latency nguồn, connection pool và ngân sách tải; chúng không phải giá trị mặc định.

### Vì sao queue cần hữu hạn?

Nếu nguồn chậm 10 lần nhưng ứng dụng cứ enqueue vô hạn, task có thể chờ nhiều phút rồi mới chạy, lúc ấy key đã bị invalidation hoặc hard-expired. Queue lớn chỉ trì hoãn sự cố và giữ nhiều object/future trong heap.

Queue bounded giúp hệ thống có điểm **backpressure**:

- Queue còn chỗ: nhận refresh.
- Queue đầy: từ chối hoặc bỏ qua refresh không cấp thiết.
- Request vẫn có thể trả stale nếu còn hợp lệ.
- Nếu đã hard-expired, đường đọc phải load có giới hạn hoặc trả lỗi; không được dùng queue đầy làm lý do phục vụ stale quá hạn.

### Chính sách rejection

`AbortPolicy` báo lỗi khi không nhận được task; ứng dụng bắt rejection, ghi metric và lên lịch retry có backoff nếu còn cần.

`CallerRunsPolicy` chạy task trên thread gọi submit. Nếu thread gọi là scheduler hoặc request thread, nó có thể biến công việc nền thành I/O blocking ngay trên đường chính. Chỉ dùng khi đã hiểu rõ caller và chấp nhận semantics đó.

Không tạo thread mới trong rejection handler; điều đó phá vỡ giới hạn pool.

## 8. Cấu hình executor và scheduler trong Spring

Spring cung cấp `ThreadPoolTaskExecutor` và `ThreadPoolTaskScheduler` để tích hợp lifecycle của task với application context.

```java
@Configuration
public class CacheTaskConfiguration {

    @Bean(name = "cacheRefreshExecutor")
    public ThreadPoolTaskExecutor cacheRefreshExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("cache-refresh-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Bean(name = "cacheScheduler")
    public ThreadPoolTaskScheduler cacheScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("cache-scheduler-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(20);
        return scheduler;
    }
}
```

`ThreadPoolTaskExecutor` và `ThreadPoolTaskScheduler` được Spring quản lý lifecycle khi là bean. Các thuộc tính shutdown ở đây yêu cầu chờ tác vụ trong khoảng cấu hình; hành vi chính xác cần xác minh theo phiên bản Spring và loại task thực tế.

Kích hoạt scheduling:

```java
@Configuration
@EnableScheduling
class SchedulingConfiguration {
}
```

Một scheduler riêng không bắt buộc phải được tạo nếu ứng dụng chỉ dùng scheduler mặc định của Spring, nhưng **phải biết pool nào đang thực thi `@Scheduled`**. Tránh để công việc refresh I/O dài chạy trên pool scheduler quá nhỏ.

### Error handler cho tác vụ định kỳ

Đối với `ScheduledExecutorService` của JDK, nếu một periodic execution kết thúc bằng exception không được xử lý, các lần chạy tiếp theo của periodic task đó có thể bị suppress. Với Spring scheduler, error handling có thể được cấu hình theo loại task và phiên bản; đừng dựa vào giả định “exception sẽ tự được log và task luôn chạy lại”.

Một phương thức poll nên phân loại lỗi, log có ngữ cảnh và không để lỗi một key làm dừng toàn bộ batch:

```java
@Scheduled(fixedDelay = 30_000)
public void poll() {
    try {
        dispatchBatch();
    } catch (Exception ex) {
        log.error("Cache refresh dispatch failed", ex);
        metrics.incrementDispatchFailure();
    }
}
```

`dispatchBatch()` vẫn cần bắt lỗi riêng từng key hoặc chuyển lỗi về coordinator; catch ngoài cùng chỉ bảo vệ vòng poll khỏi exception thoát ra, không được nuốt lỗi mà không metric/alert.

## 9. Single-flight: một key chỉ có một refresh đang chạy trong JVM

Nếu 1.000 request cùng đọc key `product:42` đã qua soft TTL, không nên tạo 1.000 task. Một registry in-flight có thể gộp các yêu cầu:

```java
public class RefreshCoordinator {
    private final ConcurrentMap<ProductKey, CompletableFuture<ProductView>>
        inFlight = new ConcurrentHashMap<>();

    private final Executor refreshExecutor;
    private final ProductRepository repository;

    public RefreshCoordinator(
            Executor refreshExecutor,
            ProductRepository repository) {
        this.refreshExecutor = refreshExecutor;
        this.repository = repository;
    }

    public CompletableFuture<ProductView> requestRefresh(ProductKey key) {
        CompletableFuture<ProductView> current = inFlight.get(key);
        if (current != null) {
            return current;
        }

        CompletableFuture<ProductView> promise = new CompletableFuture<>();
        current = inFlight.putIfAbsent(key, promise);
        if (current != null) {
            return current;
        }

        try {
            refreshExecutor.execute(() -> {
                try {
                    promise.complete(repository.load(key));
                } catch (Throwable error) {
                    promise.completeExceptionally(error);
                } finally {
                    inFlight.remove(key, promise);
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, promise);
            promise.completeExceptionally(rejected);
        }
        return promise;
    }
}
```

Đây là **mẫu minh họa**, chưa phải coordinator production hoàn chỉnh:

- `inFlight` cần giới hạn số key đang chạy và dọn trạng thái khi submit bị rejection.
- Đặt placeholder vào map trước khi submit giúp tránh race khi task hoàn tất ngay lập tức trước lúc mapping function trả về.
- Nếu executor reject task, phải xóa đúng placeholder và hoàn tất future exceptionally để caller không chờ mãi.
- Cleanup dùng cặp key/future để callback cũ không xóa nhầm future mới.
- Cần timeout cho I/O ở repository/client; timeout ở future không đảm bảo socket/query thực sự bị hủy.
- Nếu refresh cần cập nhật cache, phải kiểm tra sourceVersion/generation trước khi put.
- Nếu nhiều request cùng key, tất cả cùng nhận future; không có nghĩa mọi request đều phải chờ. Với SWR, caller có thể trả stale ngay trong khi future chạy.

### Phân biệt single-flight và distributed lock

Single-flight trên `ConcurrentHashMap` chỉ gộp trong **một JVM**. Với 6 instance, tối đa vẫn có thể có 6 refresh cùng key. Nếu chi phí refresh cao và nguồn cần một lượt toàn cụm, có thể thêm distributed lease hoặc công việc được claim từ queue chung.

Distributed lock lại có failure mode riêng: lease hết hạn không dừng worker cũ; worker cũ có thể tiếp tục ghi. Vì vậy **sourceVersion/CAS/fencing ở nơi nhận ghi** vẫn cần thiết khi stale writer có thể làm sai dữ liệu.

## 10. Caffeine: refresh nội bộ và executor của cache

Caffeine hỗ trợ expiration và refresh, nhưng cần phân biệt:

- `expireAfterWrite`: entry hết hạn theo thời gian từ lần ghi.
- `refreshAfterWrite`: entry đủ điều kiện refresh sau một thời gian; với cache loading, refresh thường được kích hoạt khi entry được truy cập, không phải scheduler quét mọi key chính xác theo giây.
- `executor`: executor dùng cho các tác vụ bất đồng bộ theo cấu hình cache; cần hiểu pool thực tế, tránh dùng chung một executor không giới hạn hoặc bị nghẽn.
- `recordStats`: cung cấp thống kê hit/miss/load/eviction; không thay thế metric về version và độ mới nguồn.

Ví dụ dùng `AsyncLoadingCache`:

```java
AsyncLoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofMinutes(1))
        .expireAfterWrite(Duration.ofMinutes(5))
        .executor(refreshExecutor)
        .recordStats()
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor
            )
        );
```

Ở đây `refreshExecutor` là executor có giới hạn do ứng dụng quản lý; `ProductKey`, `ProductView` và `repository` là thành phần của ứng dụng. Với async cache, API đọc trả về `CompletableFuture<ProductView>`; controller/service phải xử lý deadline, cancellation và exception phù hợp.

**Không dùng một common pool mặc định mà không đo** nếu workload refresh có blocking I/O. ForkJoinPool được tối ưu cho một số dạng tác vụ, không tự trở thành connection pool hoặc bulkhead cho database/HTTP. Dùng executor riêng và cấu hình timeout tại client nguồn.

### Refresh thất bại

Caffeine có thể giữ value hiện tại khi refresh thất bại thay vì thay bằng một value lỗi. Tuy nhiên **hard TTL, invalidation và policy nghiệp vụ vẫn phải được kiểm tra**. Không được coi việc entry vẫn tồn tại là bằng chứng nó còn được phép phục vụ.

### Scheduler expiration không phải scheduler refresh

Caffeine có thể dùng cơ chế scheduler cho maintenance/expiration trong một số cấu hình. Việc dọn entry hết hạn khỏi cấu trúc nội bộ **khác** với việc chủ động đọc nguồn để refresh. Đừng gắn một lịch quét toàn bộ cache chỉ để “làm mới mọi thứ” khi `refreshAfterWrite` và loader đã đáp ứng nhu cầu theo truy cập.

## 11. Timeout và cancellation: dừng future không chắc dừng I/O

Một task refresh có thể bị treo do database, DNS, HTTP hoặc Redis. Cần deadline rõ:

```text
refresh deadline:
  queue wait budget       = 500 ms
  source connect timeout  = 300 ms
  source request timeout  = 2 s
  total task budget       = 3 s
```

Đây là **ví dụ phân bổ ngân sách**, cần điều chỉnh theo latency thực tế và SLO.

`CompletableFuture.orTimeout` có thể làm future hoàn thành exceptionally sau thời hạn, nhưng **không đảm bảo** underlying blocking JDBC/HTTP call bị hủy. Vì vậy:

- Đặt connect/read/request timeout tại client nguồn.
- Dùng cancellation token hoặc interrupt nếu thư viện hỗ trợ.
- Đóng/cancel query hoặc HTTP request khi có API phù hợp.
- Giải phóng semaphore/permit đúng một lần trong `finally`.
- Không đánh dấu task thành công chỉ vì caller ngừng chờ.
- Nếu task đã mất quyền hoặc generation đổi, bỏ kết quả khi nó hoàn tất.

### Cancellation là cooperative

`Future.cancel(true)` yêu cầu interrupt/cancel, nhưng code đang chạy phải hợp tác. Một thư viện bỏ qua interrupt hoặc một request đã gửi tới server có thể tiếp tục xử lý. **Version guard tại nơi ghi** bảo vệ dữ liệu ngay cả khi cancellation đến muộn.

Không xóa in-flight marker chỉ vì caller timeout nếu task nền thực tế vẫn chạy và còn có thể ghi. Nếu cho phép task mới chạy đồng thời, cần version/generation để ngăn task cũ ghi lùi.

## 12. Retry và backoff phải tách khỏi lịch refresh bình thường

Không để mọi request hoặc mỗi lần scheduler tick thử lại một key đang lỗi. Lưu trạng thái retry riêng:

```text
RefreshState:
  inFlight
  failedAttempts
  lastFailureAt
  nextRetryAt
  lastFailureClass
  lastSuccessAt
```

Backoff ví dụ:

\[
delay(n)=\min(30\,000,\;250\times2^{n-1})\ \text{ms}
\]

Thêm jitter để nhiều instance không cùng retry. Cần giới hạn cả **số lần**, **tổng tuổi sự kiện** và **số tác vụ đồng thời**.

| Kết quả | Cách xử lý |
| --- | --- |
| Timeout/5xx tạm thời | Retry có backoff nếu entry còn cần refresh |
| Version đọc được thấp hơn floor | Không put; chờ nguồn đủ mới hoặc route sang primary |
| 404 có thẩm quyền/xóa record | Invalidate/tombstone theo hợp đồng; không retry vô hạn |
| Schema lỗi/deserialize lỗi | Lỗi vĩnh viễn cho payload hiện tại; alert và xử lý version |
| Executor queue đầy | Rejected/backpressure; không tạo thread mới |
| Entry đã invalidation hoặc generation cũ | Hủy/loại task; không ghi kết quả cũ |
| Application shutdown | Ngừng dispatch, chờ task trong grace period, bỏ kết quả không còn hợp lệ |

**Refresh lỗi không được gia hạn hard TTL.** Retry state thay đổi; thời điểm tải nguồn thành công cuối không thay đổi.

## 13. Startup và warm-up: đừng tạo một đợt stampede khi deploy

Khi 10 instance mới cùng khởi động:

- Caffeine L1 đều rỗng.
- Nếu mỗi instance warm-up toàn bộ 50.000 key, có thể tạo 500.000 lượt đọc nguồn/L2.
- Redis L2 có thể vẫn ấm, nhưng 10 instance cùng tải một tập value từ Redis và tạo network/CPU burst.
- Nếu Redis cũng vừa failover hoặc deploy namespace mới, nguồn có thể nhận lượng miss lớn.

### Quy tắc startup

1. **Không warm-up toàn bộ dữ liệu mặc định.** Chọn hot set có bằng chứng sử dụng.
2. Chờ ứng dụng qua bước khởi tạo kết nối, cấu hình và readiness phù hợp.
3. Dùng initial delay và jitter theo instance.
4. Warm-up theo batch nhỏ, giới hạn concurrency và QPS.
5. Ưu tiên key có giá trị cao, không tải key lạnh/cardinality lớn.
6. Warm-up lỗi phải retry theo backoff, không block startup vô hạn.
7. Theo dõi thời gian đạt warm state, source QPS và heap.

### Không làm readiness phụ thuộc vào việc cache đầy

Một ứng dụng có thể phục vụ request hợp lệ ngay cả khi L1 còn lạnh, miễn là L2/nguồn và backpressure đáp ứng. Nếu readiness chỉ chuyển sang healthy khi toàn bộ cache được warm, deploy có thể bị treo hoặc tạo áp lực nguồn. Chỉ đặt warm-up thành điều kiện readiness khi **SLO và kiến trúc thực sự yêu cầu**, với deadline và phạm vi key xác định.

## 14. Graceful shutdown: ngừng lên lịch trước khi đóng nguồn

Khi Spring application context dừng hoặc pod nhận tín hiệu termination:

1. Ngừng nhận request mới theo readiness/drain policy.
2. Ngừng tạo lịch refresh mới và dừng polling/dispatch.
3. Không claim thêm batch công việc.
4. Cho task đang chạy một khoảng grace period để hoàn tất nếu có thể.
5. Hủy task còn lại theo cooperative cancellation; không chờ vô hạn.
6. Đóng Redis/database/HTTP client **sau khi** worker đã dừng hoặc hết thời gian chờ.
7. Khi khởi động lại, khôi phục công việc cần thiết từ outbox/due index hoặc tính lại; không phụ thuộc lịch chỉ tồn tại trong RAM.

Nếu đóng Redis client trước khi refresh executor dừng, các worker đang chạy có thể nhận hàng loạt exception. Nếu chờ executor vô hạn, shutdown vượt thời gian orchestrator cho phép và process bị kill cưỡng bức.

### Ví dụ shutdown cho executor JDK

```java
public static void stopExecutor(
        ExecutorService executor, Duration grace) {
    executor.shutdown(); // từ chối task mới, cho task đã nhận tiếp tục
    try {
        if (!executor.awaitTermination(
                grace.toMillis(), TimeUnit.MILLISECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            // Ghi metric/log số task chưa bắt đầu.
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow` cố gắng interrupt worker và trả về task chưa bắt đầu; nó **không bảo đảm mọi I/O đang chạy đã dừng**. Các tác vụ phải có timeout ở client và kiểm tra generation/lease trước khi ghi.

### Spring bean lifecycle

`ThreadPoolTaskExecutor`/`ThreadPoolTaskScheduler` có lifecycle và thuộc tính chờ task khi shutdown. Hãy xác minh:

- Bean nào tạo task và bean nào đóng nó.
- Scheduler dừng dispatch trước executor hay không.
- Executor có đợi task quá lâu không.
- Client Redis/DB có bị đóng trước worker không.
- Các task định kỳ có bị tiếp tục lên lịch trong lúc application context đang đóng không.

Với thứ tự phức tạp, dùng `SmartLifecycle` hoặc cơ chế shutdown orchestration có phase rõ ràng thay vì dựa vào thứ tự ngẫu nhiên giữa các bean.

## 15. Lịch định kỳ trong nhiều instance: tránh cùng lúc làm một việc

`@Scheduled` trong mỗi JVM thường tạo một lịch **riêng cho từng instance**. Nếu có 8 replica và mỗi replica chạy poll mỗi phút:

- Có thể có 8 lần poll cùng lúc.
- Mỗi lần có thể chọn trùng key và tạo refresh trùng.
- Nếu tất cả dùng cùng initial delay, tải có tính chu kỳ rõ rệt.

Các lựa chọn:

| Cơ chế | Phạm vi | Khi phù hợp |
| --- | --- | --- |
| Local scheduler + jitter | Mỗi JVM độc lập | Công việc có thể lặp hoặc chỉ xử lý working set local |
| Local single-flight | Một JVM/key | Gộp request/refresh trong instance |
| Distributed lease | Nhiều JVM cùng resource | Giảm refresh trùng toàn cụm, chấp nhận failure model của lease |
| Durable queue/claim | Nhiều worker theo partition | Công việc cần retry/replay và quan sát backlog |
| Một scheduler leader | Một chủ thể dispatch | Công việc global cần tránh nhiều scheduler, nhưng phải xử lý failover leader |

**Không cần distributed lock cho mọi refresh.** Nếu refresh idempotent, rẻ và nguồn đủ capacity, vài lượt trùng có thể đơn giản hơn chi phí điều phối. Nếu cần chỉ một refresh toàn cụm, dùng lease/claim có giới hạn, nhưng nhớ rằng lease hết hạn không dừng worker cũ.

### Fencing và version vẫn quan trọng

Worker A nhận lease và đọc v17, bị pause; lease hết hạn, worker B refresh v18; A tỉnh lại và put v17. Một distributed lock đơn thuần không ngăn A. Kết quả ghi phải có **sourceVersion/generation guard** tại nơi nhận cache write hoặc nguồn có thẩm quyền.

## 16. Tránh scheduler drift và tác vụ chồng lấn

Một periodic task có thể bắt đầu muộn do:

- Scheduler pool quá nhỏ.
- Một task blocking I/O.
- GC pause hoặc CPU throttling.
- Queue dispatch đầy.
- Một batch mất lâu hơn chu kỳ.

Đo **scheduled time → actual start time** để biết drift. Đo **queue wait** riêng với task duration; nếu chỉ đo thời gian từ lúc worker bắt đầu, queue backlog có thể bị bỏ sót.

### Chồng lấn do dispatch bất đồng bộ

Scheduler có thể chạy nhanh:

```text
Tick 1: dispatch batch A -> return ngay
Tick 2: dispatch batch B -> return ngay
Tick 3: dispatch batch C -> return ngay

Executor:
  batch A vẫn đang chạy
  batch B đã xếp hàng
  batch C tiếp tục được thêm
```

Dù periodic method không chạy chồng theo scheduler semantics, **các batch worker được dispatch có thể chồng lấn**. Cần:

- Một cờ/bộ điều phối in-flight cho toàn batch hoặc partition.
- Giới hạn queue/concurrency.
- Không claim key đã có refresh đang chạy.
- Xử lý key bị invalidation trong lúc queue.
- Không dispatch batch mới khi backlog vượt ngưỡng.

## 17. Truyền context, trace và dữ liệu nhạy cảm

Tác vụ nền chạy trên thread khác nên không tự kế thừa mọi context từ request:

- **MDC/log correlation ID** có thể không xuất hiện trên worker.
- Security context hoặc tenant context có thể không được truyền đúng.
- Request-scoped object không còn hợp lệ sau khi request kết thúc.
- Transaction context của thread request không tự đi theo executor.

Không capture toàn bộ `HttpServletRequest`, session hoặc token vào một task sống lâu. Thay vào đó, truyền **dữ liệu tối thiểu và bất biến**:

```java
record RefreshCommand(
    ProductKey key,
    String tenantId,
    long expectedGeneration,
    String correlationId
) {}
```

Worker nên tự xác thực/đọc quyền cần thiết theo service identity và chính sách; không dựa vào một request context đã hết vòng đời. Khi propagate MDC, dùng decorator/wrapper để **set trước và clear sau** trên worker thread; nếu không clear, context của request trước có thể rò sang request/task sau.

Transaction mở trên thread request không tự bao phủ tác vụ async. Nếu task cần chạy sau commit, hãy gửi command/event hậu commit hoặc dùng outbox, không chia sẻ một transaction thread-local.

## 18. Tác vụ nền phải chịu được kết quả không rõ

Một worker gửi lệnh refresh/ghi cache rồi timeout có thể không biết server đã thực hiện hay chưa. Vì thế:

- Refresh đọc nguồn thường có thể retry, nhưng write cache phải có version/generation guard.
- Một lệnh `INCR` hoặc side effect nghiệp vụ không được retry mù nếu có thể đã chạy.
- Outbox event có thể được publish nhiều lần; consumer phải idempotent.
- Ghi metadata `refreshCompleted` phải phản ánh **tác dụng phụ thực sự đã hoàn tất**, không chỉ task Java đã return.
- Nếu tác vụ bị dừng giữa chừng, trạng thái claim/lease cần hết hạn hoặc được phục hồi có kiểm soát.

Với cache refresh, một quy tắc hữu ích là **cùng sourceVersion có thể được nạp lặp**, nhưng không được ghi version thấp hơn floor đã được chấp nhận. Nếu cùng version mà payload khác nhau, phải xem đó là lỗi nguồn/schema hoặc định nghĩa lại version semantics.

## 19. Backpressure theo key, nguồn và instance

Giới hạn một pool 8 thread chưa đủ nếu mỗi thread có thể mở 50 request nguồn đồng thời hoặc mỗi instance có 8 thread trong 100 instance.

Nên có nhiều lớp giới hạn:

| Giới hạn | Phạm vi | Mục đích |
| --- | --- | --- |
| Single-flight | Một key/JVM | Không refresh trùng một key trên instance |
| Per-tenant quota | Tenant hoặc nhóm tenant | Ngăn một tenant chiếm toàn bộ refresh capacity |
| Executor worker count | Một JVM | Giới hạn thread thực thi |
| Queue capacity | Một JVM | Giới hạn task đang chờ và memory |
| Source semaphore/bulkhead | Một nguồn/instance | Giới hạn truy vấn đồng thời tới DB/API |
| Global rate/concurrency | Toàn cụm hoặc partition | Không vượt năng lực nguồn khi scale-out |
| Retry budget | Key/partition/time window | Ngăn retry storm |

Nếu 20 instance mỗi instance có 8 worker, mức đồng thời lý thuyết có thể lên tới 160 tác vụ refresh, chưa tính các đường đọc trực tiếp. Hãy so sánh con số đó với connection pool, rate limit và năng lực nguồn thực tế.

## 20. Metric và cảnh báo cho vòng đời scheduler

| Metric | Câu hỏi |
| --- | --- |
| `scheduler_last_success_timestamp` | Poll/scheduler có còn chạy không? |
| `scheduler_drift_ms` | Task bắt đầu trễ bao nhiêu so với lịch? |
| `refresh_scheduled_total` | Có bao nhiêu task được lên lịch? |
| `refresh_queue_depth` / `queue_wait_ms` | Công việc đang tồn bao lâu? |
| `refresh_inflight` | Bao nhiêu task đang chạy? |
| `refresh_rejected_total` | Queue/pool có từ chối công việc? |
| `refresh_success/failure/cancel_total` | Kết quả task ra sao? |
| `refresh_duration_p95/p99` | Nguồn hoặc worker chậm tới đâu? |
| `refresh_timeout_total` / `source_timeout_total` | Timeout phát sinh ở lớp nào? |
| `refresh_retry_attempts` / `retry_age` | Retry có kéo dài vượt budget? |
| `refresh_coalesced_requests` | Single-flight gộp được bao nhiêu yêu cầu? |
| `refresh_stale_write_rejected` | Có worker cũ bị chặn bởi version/generation? |
| `cache_age_at_serve_ms` / `version_mismatch_rate` | Tác vụ nền có giữ dữ liệu đủ mới? |
| `executor_active_threads` / `pool_size` | Pool có bão hòa liên tục? |
| `executor_completed_tasks` | Throughput worker thực tế |
| `executor_shutdown_duration_ms` | Dừng ứng dụng có chờ quá lâu? |
| `jvm_heap_used` / `gc_pause_p99` | Queue/task/future có gây áp lực heap? |
| `origin_qps` / `origin_latency_p99` | Refresh có làm quá tải nguồn? |

Metric nên gắn nhãn theo cache name, task type, outcome, instance/partition và failure class có cardinality kiểm soát. Không đưa cache key/productId/userId không giới hạn vào label. Khi điều tra một key, dùng trace/log lấy mẫu với correlation ID.

### Cảnh báo nên có

- Scheduler không có lần chạy thành công mới trong khoảng thời gian dự kiến.
- Queue age vượt ngân sách hoặc queue liên tục gần đầy.
- Rejection tăng đột ngột.
- Refresh timeout/failure tăng cùng source p99.
- Worker in-flight lâu hơn task deadline.
- Stale version bị từ chối tăng mạnh sau deploy/reshard.
- Shutdown vượt grace period.
- Heap/GC tăng sau khi bật refresh-ahead hoặc tăng số task.

## 21. Kiểm thử vòng đời và lỗi có điều khiển

| Test | Cách tạo tình huống | Kết quả cần xác nhận |
| --- | --- | --- |
| **Pool bounded** | Submit nhiều hơn queue + worker capacity | Rejection/backpressure được đo; không sinh thread vô hạn |
| **Scheduler drift** | Giữ scheduler thread lâu hơn chu kỳ | Drift được ghi nhận; task không silently disappear |
| **Periodic exception** | Cho một lần poll ném exception | Lần chạy tiếp theo còn hoạt động theo error policy |
| **Single-flight** | 1.000 request cùng key | Một refresh local đang chạy; không có 1.000 task |
| **Many keys** | 100.000 key qua soft TTL | Queue và batch giới hạn, không tạo lịch từng key |
| **Refresh timeout** | Source không trả response | Task kết thúc trong budget; underlying client có timeout |
| **Cancel stale task** | Invalidation xảy ra khi worker đang chạy | Worker cũ không ghi value sai generation |
| **Rejected refresh** | Queue đầy khi key qua soft TTL | Entry stale vẫn chỉ được phục vụ trong hard deadline |
| **Retry backoff** | Source trả 503 liên tục | Không retry ở mọi request/tick |
| **Cluster synchronized start** | Khởi động nhiều instance cùng lúc | Jitter và rate limit phân tán tải |
| **Graceful shutdown** | Dừng app khi worker đang refresh | Không nhận task mới, chờ có giới hạn, client đóng đúng thứ tự |
| **Forced shutdown** | Task không hợp tác cancel | Shutdown có timeout; kết quả muộn không ghi lùi |
| **Redis timeout unknown result** | Script đã chạy nhưng ACK mất | Retry không gây side effect sai |
| **Caffeine refresh failure** | Loader ném exception | Entry cũ chỉ còn được phục vụ theo TTL/policy |
| **Replica lag** | Loader trả version thấp hơn floor | Không put; retry/route theo policy |
| **Tenant isolation** | Hai tenant cùng product ID | Task/key không trộn context |
| **Context leak** | Chạy task liên tiếp với MDC khác nhau | Worker thứ hai không nhận correlation/security context của task trước |

### Test shutdown mẫu

```text
Given:
    4 refresh workers đang chạy
    200 tasks đang chờ
    grace period = 20 seconds
When:
    Application begins shutdown
Then:
    scheduler stops dispatching new batches
    executor rejects new submissions
    in-flight tasks may finish within grace
    remaining tasks are cancelled/interrupted after grace
    Redis/DB clients close after worker shutdown sequence
    late task results cannot overwrite a newer cache generation
```

Không chỉ kiểm tra log “Application stopped”. Hãy xác nhận **thread không còn chạy**, queue được xử lý/ghi nhận, connection pool không bị đóng sớm và tác vụ cũ không ghi cache sau shutdown hoặc sau khi process mới đã tạo version mới.

## 22. Bài tập thực hành: refresh-ahead cho Product Catalog

Một Product API chạy **8 instance Spring**, mỗi instance có Caffeine L1, Redis L2 dùng chung và PostgreSQL Catalog làm nguồn chuẩn. Một tập hot key khoảng 20.000 sản phẩm được đọc thường xuyên. Đội vận hành muốn refresh trước khi entry qua hard TTL:

- Soft TTL L1: 45 giây.
- Hard TTL nguồn: 5 phút.
- Refresh executor: 4 core worker, tối đa 8 worker, queue 500 mỗi instance.
- Scheduler: poll một batch tối đa 200 key mỗi 30 giây.
- Request peak: 8.000 lượt/giây.
- p95 truy vấn nguồn: 250 ms, đôi khi timeout 3 giây.

**Diễn biến:**

1. Cả 8 instance khởi động sau rolling deployment.
2. Một hot key `product42` được 1.000 request cùng đọc sau soft TTL.
3. Redis chậm trong 4 giây, khiến một số refresh task timeout.
4. Queue refresh tại instance A đầy.
5. Database commit `product42` version 19 và invalidation event tới B, nhưng worker cũ tại A vẫn đang chạy với version 18.
6. Ứng dụng bắt đầu graceful shutdown khi A còn 2 task in-flight.

**Yêu cầu:**

1. Vẽ luồng scheduler → due key index → bounded queue → executor → source → version guard → cache.
2. Tính tổng worker refresh tối đa lý thuyết của 8 instance; giải thích vì sao cần so với connection pool và năng lực nguồn.
3. Ước lượng tốc độ dispatch lý thuyết nếu mỗi instance lấy 200 key/30 giây. Vì sao đây không phải throughput refresh thành công?
4. Thiết kế single-flight để 1.000 request cùng key chỉ tạo một refresh local; request được phép stale có cần chờ future không?
5. Khi queue đầy, nên từ chối refresh thế nào? Vì sao không dùng `CallerRunsPolicy` một cách mặc định?
6. Nêu cách phân tán startup warm-up giữa 8 instance và giới hạn tổng tải nguồn.
7. Nếu refresh của A đọc v18 nhưng invalidation v19 tới trong lúc A chạy, điều kiện nào ngăn A ghi lùi?
8. Nếu `CompletableFuture.orTimeout` hết hạn, underlying JDBC/HTTP call có chắc đã dừng không? Cần đặt timeout ở đâu?
9. Khi shutdown, thứ tự dừng scheduler, executor và đóng Redis/DB client ra sao? Nếu hết grace period thì xử lý thế nào?
10. Viết tối thiểu 8 metric để theo dõi scheduler drift, queue age, rejection, in-flight, refresh failure, stale rejection, source QPS và shutdown duration.
11. Xác định các test fault injection cần chạy trước rollout và tiêu chí dừng canary.

**Gợi ý:** 8 instance × 8 worker tối đa = 64 refresh worker toàn cụm theo cấu hình giả định, chưa kể request thread và tác vụ khác. Local single-flight chỉ gộp trong một JVM. Queue đầy nên tạo backpressure và metric; stale chỉ được trả trước hard deadline. Một worker cũ phải bị version/generation guard từ chối tại nơi ghi. Graceful shutdown cần ngừng dispatch trước, chờ in-flight có giới hạn rồi mới đóng client.

## 23. Checklist trước khi đưa vào production

- [ ] Scheduler chỉ định thời điểm/dispatch; executor thực thi I/O trên pool có giới hạn.
- [ ] Không tạo thread hoặc periodic schedule riêng cho mỗi request/key mà không có lifecycle.
- [ ] Có số worker, queue capacity, timeout, rejection policy và backpressure rõ ràng.
- [ ] Task định kỳ không để exception làm mất các lần chạy sau; error handling có metric/alert.
- [ ] Batch dispatch hữu hạn; không quét toàn bộ cache không kiểm soát.
- [ ] Có single-flight theo key và cleanup in-flight đúng cặp future.
- [ ] Local single-flight không bị hiểu nhầm là coordination toàn cụm.
- [ ] Caffeine async refresh dùng executor phù hợp, không để blocking I/O làm nghẽn common pool.
- [ ] Retry có exponential backoff, jitter, budget và phân loại lỗi.
- [ ] Queue wait, task duration, timeout và source client timeout được đo riêng.
- [ ] Cancellation không bị coi là bảo đảm underlying I/O đã dừng.
- [ ] Worker kiểm tra version/generation trước khi ghi; task cũ không làm sống lại cache đã invalidation.
- [ ] Startup warm-up có batch, jitter, giới hạn concurrency và không block readiness vô hạn.
- [ ] Scheduler/dispatch dừng trước executor; executor kết thúc trước khi đóng Redis/DB client.
- [ ] Grace period hữu hạn; task chưa dừng được xử lý và ghi nhận rõ.
- [ ] Đã test nhiều instance, queue full, Redis/source lỗi, failover, shutdown và context propagation.
- [ ] Dashboard có scheduler drift, queue age, rejection, in-flight, refresh outcome, stale rejection, heap/GC và origin QPS.

## Kết luận

**Scheduler quyết định khi nào refresh cần chạy; executor kiểm soát refresh chạy ở đâu và với mức tải nào.** Quản lý vòng đời đúng giúp tránh thread leak, queue vô hạn, retry storm, scheduler drift và shutdown dở dang. Caffeine có refresh/expiration riêng, Spring có task scheduler/executor tích hợp lifecycle, còn Redis hỗ trợ phối hợp giữa instance nhưng không tự ngăn worker cũ ghi lùi sau khi lease hết hạn. Hãy dùng pool hữu hạn, single-flight, backpressure, timeout ở client nguồn, retry có giới hạn, version/generation guard và shutdown có thứ tự. Hiệu quả phải được xác nhận bằng queue age, task duration, rejection, source QPS, độ mới dữ liệu, heap/GC và khả năng phục hồi khi ứng dụng dừng hoặc khởi động lại.
