# Quản lý executor và tài nguyên của tác vụ bất đồng bộ

> **Chương:** Caffeine  
> **Module:** DATA_CACHING

Một dịch vụ Java/Spring Boot dùng **Caffeine `AsyncLoadingCache`** để nạp sản phẩm từ database. Lúc bình thường, cache hit cao và endpoint phản hồi nhanh. Sau một đợt invalidation hoặc triển khai phiên bản mới, hàng nghìn key cùng miss. Loader tạo rất nhiều `CompletableFuture`, thread pool xử lý nguồn bị bão hòa, queue tăng, JDBC connection pool cạn và request timeout. Đổi API từ đồng bộ sang bất đồng bộ **không tự tạo thêm năng lực xử lý**: nếu không quản lý executor, chỉ có vị trí xảy ra tắc nghẽn thay đổi.

**Executor** quyết định tác vụ nào được thực thi, bao nhiêu tác vụ có thể chạy hoặc chờ, công việc nào bị từ chối và việc shutdown diễn ra thế nào. Với Caffeine, phải phân biệt **executor nội bộ của cache**, **executor dùng chạy loader**, **thread của HTTP/RPC request** và **pool/connection của nguồn dữ liệu**. Chúng có thể là cùng một pool hoặc những pool riêng, nhưng mỗi lựa chọn mang chi phí và failure mode khác nhau.

Bài này thuộc module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành. Trong chương **Caffeine**, trọng tâm là cách thiết kế, đo và quản lý **tác vụ cache bất đồng bộ** để lợi ích hit rate không bị đánh đổi bằng queue vô hạn, deadlock hoặc nguồn dữ liệu quá tải.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **synchronous loading**, **asynchronous loading**, **executor handoff** và **I/O thực sự non-blocking**.
2. Giải thích vai trò của executor truyền cho Caffeine, executor thực thi loader và các thread dành cho request/Redis/JDBC.
3. Cấu hình `ThreadPoolExecutor` với **số thread, bounded queue, rejection policy, thread naming và shutdown**.
4. Dùng `AsyncLoadingCache` và `CompletableFuture` đúng cách, không chặn event loop hoặc vô tình hủy future dùng chung.
5. Kiểm soát concurrency của các key khác nhau; hiểu vì sao **một loader cho mỗi key** không đủ chống dồn tải toàn nguồn.
6. Phân biệt **deadline của caller**, **queue wait**, **timeout nguồn**, **refresh timeout** và **cancellation**.
7. Nhận diện starvation, deadlock, queue buildup, retry storm và stale repopulation.
8. Đo active threads, queue depth, task rejection, pending loads, GC/CPU và p95/p99, rồi kiểm thử các trạng thái lỗi.

## 2. Bốn nơi công việc diễn ra trong một đường đọc

~~~mermaid
flowchart LR
    R[HTTP / RPC request thread] --> A[Caffeine AsyncLoadingCache]
    A -->|Cache hit| V[Future / value có sẵn]
    A -->|Cache miss| E[Executor chạy loader]
    E --> S[Database / Redis / API client]
    S --> C[Hoàn tất CompletableFuture]
    C --> A
    C --> R
    A -. Maintenance / refresh scheduling .-> M[Cache executor / maintenance]
~~~

Một ứng dụng có thể có những pool khác nhau:

| Pool/thành phần | Công việc | Rủi ro khi bão hòa |
| --- | --- | --- |
| **HTTP request workers / event loop** | Nhận request, xây response, điều phối logic | Request không được phục vụ; event loop blocked làm ảnh hưởng nhiều kết nối |
| **Caffeine cache executor** | Một số tác vụ bất đồng bộ/maintenance/refresh theo cấu hình cache | Công việc cache bị chậm hoặc lỗi thực thi; phụ thuộc cách dùng executor và Caffeine API |
| **Application loader executor** | Code `repository.load`, remote API calls, mapping/serialization | Queue tăng, task rejection, thời gian chờ nguồn lớn |
| **JDBC connection pool / HTTP client pool** | Tài nguyên thật để giao tiếp nguồn | Thread có thể chờ permit/connection dù loader pool vẫn còn thread |

**Phân biệt phạm vi:** Caffeine dùng một `Executor` trong builder cho các công việc bất đồng bộ theo API và cấu hình. Loader có thể **sử dụng executor được truyền vào callback** hoặc **chủ động chọn một executor riêng**. Đừng giả định cứ viết `buildAsync(...)` là mọi `repository.load(...)` mặc nhiên chạy trên pool mình mong muốn.

## 3. Đồng bộ và bất đồng bộ khác nhau ở đâu?

### 3.1. Đồng bộ — caller thực hiện hoặc chờ phép tải

~~~java
Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

ProductDto product = cache.get(key, repository::load);
~~~

Khi miss, mapping function thực hiện theo semantics đồng bộ và caller có thể bị chặn cho tới khi load xong. Caffeine điều phối việc nạp theo key; những request khác cùng key có thể phải chờ.

### 3.2. Bất đồng bộ — caller nhận Future

~~~java
AsyncLoadingCache<ProductKey, ProductDto> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor));

CompletableFuture<ProductDto> future = asyncCache.get(key);
~~~

Ở đây `get(key)` trả về `CompletableFuture<ProductDto>` để caller có thể chờ theo mô hình async hoặc gắn callback. **Tuy nhiên repository.load vẫn là lời gọi blocking**, nó chỉ được chạy trên một thread khác nhờ `supplyAsync`. Nếu pool đó có 8 threads và tất cả 8 thread kẹt I/O, vẫn chỉ có tối đa 8 phép tải đang chạy trong pool ấy.

### 3.3. I/O non-blocking thực sự

Nếu database/API client có API non-blocking trả future:

~~~java
.buildAsync((key, executor) ->
    reactiveOrAsyncRepository.loadAsFuture(key));
~~~

Thao tác này **có thể** không chiếm một thread suốt thời gian chờ network, tùy thư viện/driver. Nhưng callback xử lý kết quả, decode, validation và cache population vẫn cần CPU/executor phù hợp. Không nên kết luận “async = không dùng thread”.

### Điểm cần nhớ

**Async là mô hình hoàn thành công việc, không phải cam kết tăng thông lượng.** Thông lượng bị giới hạn bởi CPU, network, database connections, quota, concurrency và khả năng điều tiết nguồn.

## 4. Executor mặc định và vì sao không nên phụ thuộc mù quáng

Trong nhiều cấu hình Caffeine, executor mặc định là **`ForkJoinPool.commonPool()`** cho các hoạt động bất đồng bộ. Đây là tài nguyên **dùng chung trong JVM** với những phần code/library cũng sử dụng common pool.

Đường đi dễ gặp:

~~~java
AsyncLoadingCache<Key, Value> cache =
    Caffeine.newBuilder()
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> blockingJdbcRead(key), executor));
~~~

Nếu executor do Caffeine cung cấp là common pool và loader chạy **blocking JDBC**, các worker pool dùng chung có thể bị chiếm lâu. Sự tranh chấp đó có thể ảnh hưởng những tác vụ bất đồng bộ không liên quan đến cache.

### Khi nào commonPool có thể hợp lý?

- Phép tính ngắn, chủ yếu CPU, workload vừa và đã được benchmark.
- Tác vụ nội bộ không giữ connection/lock quá lâu.
- Không có ràng buộc latency cô lập giữa cache và các tác vụ khác của JVM.

### Khi nào nên cấu hình riêng?

- Loader gọi **blocking JDBC, Redis, HTTP** hoặc I/O có thời gian chờ biến thiên.
- Cache miss theo batch có thể tạo nhiều load đồng thời.
- Ứng dụng có event loop, pool HTTP hoặc tác vụ quan trọng cần cách ly.
- Cần theo dõi **active tasks/queue/rejection** của cache load riêng.
- Cần chính sách **shutdown** để không để thread/resource sống sau khi ứng dụng dừng.

**Không tự động coi `ForkJoinPool.commonPool` là lỗi.** Vấn đề là sử dụng pool chia sẻ cho công việc không phù hợp hoặc không có quota. Chọn pool riêng khi có lý do về isolation, resource control và số đo.

## 5. Ai sở hữu executor? Phân biệt hai kiểu cấu hình

### Kiểu A — dùng executor do Caffeine truyền vào loader

~~~java
ExecutorService cacheExecutor = Executors.newFixedThreadPool(8);

AsyncLoadingCache<ProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .executor(cacheExecutor)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor));
~~~

Builder `.executor(cacheExecutor)` chỉ định executor Caffeine sử dụng cho các công việc được API thực hiện bất đồng bộ; callback ở đây dùng chính tham số `executor` để offload load nguồn. **Ưu điểm:** đơn giản, một pool dễ nhận diện. **Nhược điểm:** loader blocking có thể tranh thread với những công việc cache/refresh/maintenance cũng cần executor này.

### Kiểu B — tách loader executor và maintenance executor

~~~java
ExecutorService maintenanceExecutor =
    Executors.newSingleThreadExecutor();

ExecutorService ioLoaderExecutor =
    Executors.newFixedThreadPool(8);

AsyncLoadingCache<ProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .executor(maintenanceExecutor)
        .buildAsync((key, ignoredExecutor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), ioLoaderExecutor));
~~~

Callback cố ý **không sử dụng** tham số `ignoredExecutor`, mà dùng pool riêng cho blocking source calls. Việc này làm ranh giới ownership rõ hơn. Tuy nhiên `newFixedThreadPool` dùng queue không giới hạn trong implementation Java phổ biến, nên **đoạn mẫu này chưa production-safe** khi số miss không được chặn.

**Lưu ý về tính năng:** không phải mọi tác vụ Caffeine đều được dispatch giống nhau trong mọi API/version; executor builder không phải scheduler tổng quát của ứng dụng. Cần xác minh từ **path thực sự đang dùng** (async load, refresh, maintenance) và quan sát pool, thay vì suy diễn rằng mọi thao tác cache chắc chắn chỉ ở một pool.

## 6. Ước lượng số load có thể đồng thời bằng Little's Law

Khi tải tăng, một công thức trực giác hữu ích là:

\[
L \approx \lambda W
\]

Trong đó:

- `L` là số công việc đang ở trong hệ thống (đang chạy **và đang chờ**, trong trạng thái ổn định).
- `\lambda` là tốc độ đến trung bình của các task load/giây.
- `W` là thời gian trung bình task lưu lại trong hệ thống (giây).

Ví dụ **giả định** 400 key khác nhau miss mỗi giây, mỗi source load mất trung bình 250 ms, bỏ qua wait queue:

\[
L \approx 400\times0.25=100
\]

Có khoảng **100 load đồng thời đang cần tiến độ** theo ước lượng. Pool chỉ có 8 threads không thể chạy đồng thời 100 phép JDBC blocking; phần lớn sẽ chờ queue, thời gian hoàn tất tăng lên. Nếu nguồn chậm từ 250 ms tới 1 giây, backlog còn có thể tăng nhanh.

### Một phép tính capacity đơn giản

Giả sử 8 worker threads, mỗi blocking load mất trung bình 200 ms và không có bottleneck khác:

\[
\text{Thông lượng lý thuyết tối đa}
\approx\frac{8}{0.2}=40\ \text{loads/s}
\]

Nếu có 100 **key khác nhau** cần tải mỗi giây liên tục, pool không thể giữ queue ổn định. Con số 40 loads/s là **mô hình trần lý tưởng**, không phải cam kết; JDBC pool, DB throughput, CPU mapping, retry và phân phối tail latency có thể làm nó thấp hơn nhiều.

**Quan trọng:** số request cache miss không nhất thiết bằng số source loads: những request **cùng key** được single-flight/coalescing có thể giảm số load, còn request **khác key** vẫn tiêu thụ budget.

## 7. ThreadPoolExecutor: cấu hình queue có giới hạn

Một pool có thể kiểm soát tài nguyên tốt hơn bằng:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

static ThreadPoolExecutor newBoundedCacheLoaderPool() {
    AtomicInteger threadId = new AtomicInteger();
    ThreadFactory namedThreads = task -> {
        Thread thread = new Thread(
            task, "cache-loader-io-" + threadId.incrementAndGet());
        thread.setDaemon(false); // Shutdown có quản lý vòng đời.
        return thread;
    };

    return new ThreadPoolExecutor(
        4,                       // corePoolSize
        8,                       // maximumPoolSize
        30, TimeUnit.SECONDS,    // keepAliveTime của worker vượt core
        new ArrayBlockingQueue<>(64),
        namedThreads,
        new ThreadPoolExecutor.AbortPolicy()
    );
}
~~~

Các giá trị **4/8 threads, queue 64** chỉ minh họa. Trong implementation `ThreadPoolExecutor` thông thường, task được xếp vào queue sau khi đủ core threads, và chỉ tăng từ core lên maximum khi queue đã đầy. Vì thế cấu hình `core=4,max=8` **không có nghĩa luôn chạy 8 task trước khi queue**.

### Vì sao bounded queue quan trọng?

Nếu nguồn bị chậm, mỗi miss có thể tạo object `Runnable/CompletableFuture` và tham chiếu tới key, context, payload. Với queue không giới hạn:

~~~text
8 threads đang blocking I/O
10.000 task đang chờ
 mỗi task giữ key, callbacks, references ...

=> memory tăng, deadline request hết nhưng task cũ vẫn có thể chạy
   => cache được nạp muộn, có thể từ snapshot lỗi thời
~~~

Bounded queue buộc hệ thống **ra quyết định khi quá tải**: từ chối, giảm lưu lượng, giới hạn nhóm key hoặc fallback; không ngầm nhận vô hạn công việc.

### Vì sao dùng AbortPolicy?

`AbortPolicy` ném `RejectedExecutionException` khi pool/queue đầy hoặc đã shutdown. Điều này tạo tín hiệu áp lực rõ ràng, có thể được đổi thành lỗi HTTP phù hợp hoặc fallback có kiểm soát. Đừng nuốt exception rồi trả `ABSENT` — nguồn **chưa được truy vấn**, không phải bản ghi không tồn tại.

`CallerRunsPolicy` có thể biến thread gọi `cache.get` thành nơi chạy blocking source load, kể cả **event-loop thread**; vô tình làm mất tính async và gây tail latency lớn. Chỉ dùng sau khi đã hiểu rõ luồng gọi và cho phép điều đó xảy ra.

## 8. Dùng bounded executor với AsyncLoadingCache

Đặt một loại key và kết quả có ngữ nghĩa rõ:

~~~java
record ProductKey(String tenantId, long productId) {}

sealed interface ProductLookup
        permits ProductLookup.Found, ProductLookup.Absent {
    record Found(ProductDto value) implements ProductLookup {}
    record Absent() implements ProductLookup {}
}
~~~

`Absent` biểu thị truy vấn **thành công nhưng không có record**; database timeout hoặc pool bị reject phải là **failure**, không phải `Absent`.

Ví dụ bean Spring (các import annotation, Caffeine và concurrent API được giả định có sẵn):

~~~java
@Configuration
class ProductCacheConfig {
    @Bean(name = "productCacheIoPool", destroyMethod = "shutdown")
    ThreadPoolExecutor productCacheIoPool() {
        return newBoundedCacheLoaderPool();
    }

    @Bean(name = "cacheMaintenancePool", destroyMethod = "shutdown")
    ExecutorService cacheMaintenancePool() {
        return Executors.newSingleThreadExecutor(
            r -> new Thread(r, "cache-maintenance"));
    }

    @Bean
    AsyncLoadingCache<ProductKey, ProductLookup> productLookupCache(
            ProductRepository repository,
            @Qualifier("productCacheIoPool") ThreadPoolExecutor ioPool,
            @Qualifier("cacheMaintenancePool") ExecutorService maintenance) {

        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .executor(maintenance)
            .recordStats()
            .buildAsync((key, ignoredExecutor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.lookup(key), ioPool));
    }
}
~~~

**Những giới hạn của mẫu code:**

1. `ProductRepository`/DTO là API giả định; repository có **source timeout riêng**.
2. Bounded `ioPool` có thể ném `RejectedExecutionException` ngay khi dispatch; call site cần phân loại lỗi, không làm rơi response.
3. `maintenance` cũng phải được quản lý vòng đời. Một thread đơn là cấu hình minh họa, không khẳng định đủ cho mọi workload cache.
4. Caffeine `maximumSize` giới hạn **số entry**, không đặt quota cho số request đến, queue waiters hoặc memory của mọi source tasks.
5. Các bean method và injection là ví dụ Spring; phải kiểm tra định danh qualifier và lifecycle trong ứng dụng thật.
6. Chỉ một JVM có pool này; 20 pod cùng cấu hình có thể mở nhiều load hơn nhiều so với budget nguồn chung.

### Vì sao không dùng executor chung của toàn ứng dụng?

Nếu loader blocking và maintenance/HTTP/logic khác cùng một executor, một đợt cache miss có thể chiếm tài nguyên của các chức năng không liên quan. Tách pool giúp cô lập rủi ro và đặt quota, nhưng **quá nhiều pool nhỏ** cũng gây chi phí thread, context switch và mất khả năng chia sẻ capacity. Quyết định nên dựa trên workload/metrics.

## 9. Hiểu đường đi của một AsyncLoadingCache.get

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant K as AsyncLoadingCache
    participant Q as Bounded loader executor
    participant S as Source
    R->>K: get(ProductKey)
    alt Entry có future/value hợp lệ
        K-->>R: CompletableFuture có sẵn
    else Miss cần load
        K->>Q: Submit loader task
        alt Executor nhận
            K-->>R: CompletableFuture đang chờ
            Q->>S: repository.lookup
            S-->>Q: Found/Absent hoặc lỗi
            Q->>K: Complete future
        else Executor reject
            Q-->>K: RejectedExecutionException
            K-->>R: Lỗi cần được xử lý
        end
    end
~~~

**Tính nguyên tử theo key:** những `get(key)` chồng thời gian có thể nhận cùng quá trình tải (single-flight trong cache instance) thay vì dispatch nhiều loader. Nhưng nếu loader thất bại nhanh hoặc entry bị loại, những request tới **sau thời điểm hoàn tất** có thể tạo load mới. Đây là lý do **async cache không phải circuit breaker**.

**Không áp dụng hoàn toàn giống nhau cho mọi Caffeine API:** `AsyncCache.get(key, asyncMappingFunction)`, `AsyncLoadingCache.get(key)` và `LoadingCache.get(key)` có hợp đồng callback khác nhau; xem signature thật của API/phiên bản thay vì trộn lẫn synchronous function và future function.

## 10. Chi phí của callback sau khi hoàn tất

Nhiều lập trình viên chỉ đếm thread chạy `repository.lookup` mà quên callback:

~~~java
cache.get(key)
    .thenApply(this::validate)
    .thenApply(this::mapToResponse)
    .thenAccept(this::recordResult);
~~~

Các stage `thenApply`/`thenAccept` **không có hậu tố Async** có thể chạy ngay trên thread hoàn tất future (hoặc trên thread đăng ký callback nếu future đã hoàn tất). Nếu callback làm JSON serialize nặng, đọc Redis, hoặc chặn I/O, thread của source loader có thể bị giữ lâu sau khi database đã trả kết quả.

Đường khác:

~~~java
cache.get(key)
    .thenApplyAsync(this::expensiveMapping, cpuExecutor)
    .thenAccept(this::recordResult);
~~~

`thenApplyAsync` dùng executor được chỉ định để offload mapping. Nhưng tạo thêm task/queue; nếu callback nhẹ, chuyển thread mỗi bước có thể làm **CPU/context switch tăng**. Chọn executor riêng cho CPU-bound mapping khi có bottleneck thật, không phải cứ thêm `Async` là nhanh.

### Callback có thể chặn event loop

Nếu framework reactive/event-loop gọi `join()` hoặc `get()` chờ future, event loop bị block. Ngay cả callback `thenApply` cũng có thể chạy trên thread hoàn tất future vốn là event loop của một client network; đừng đặt blocking logic trong callback không rõ executor.

Nguyên tắc: **không chặn event-loop thread**, không chạy CPU-heavy mapping trên thread nhạy cảm và không tạo chuỗi executor handoff vô ích.

## 11. Refresh và maintenance không phải cùng loại với load lần đầu

Caffeine hỗ trợ `refreshAfterWrite` cho những cache có loader:

~~~java
AsyncLoadingCache<ProductKey, ProductLookup> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.lookup(key), executor));
~~~

Các tác vụ refresh được tổ chức theo API/loader/executor của cache. Khác expiration:

- `refreshAfterWrite(2m)` làm entry **đủ điều kiện refresh** sau thời gian kể từ write, **không bảo đảm tự refresh đúng phút thứ hai** nếu không có request hoặc tác nhân kích hoạt phù hợp.
- Trong refresh, bản cũ có thể tiếp tục được trả cho reader theo semantics của loading cache.
- Khi refresh thành công, cache thay giá trị theo policy.
- Khi refresh thất bại, cache thường **giữ giá trị cũ và ghi nhận/log lỗi** thay vì thay bằng exception như một value thành công.
- `expireAfterWrite(10m)` quy định expiration riêng; **refresh không thay thế hard freshness contract**.

### Vì sao executor của refresh cần giám sát?

Một batch warm-up 10.000 key với cùng thời điểm ghi có thể khiến nhiều key đủ điều kiện refresh trong một khoảng ngắn. Những refresh job ấy cạnh tranh nguồn với request miss thật. Nếu cùng executor, request critical có thể xếp sau công việc refresh nền.

Biện pháp: TTL/refresh jitter có kiểm soát, rate limit refresh, priority/quota theo loại công việc, giới hạn concurrent loads và đo **refresh attempts/failures** tách khỏi cold loads. Không xây một cron quét toàn bộ cache để refresh vô hạn nếu không có nhu cầu thực.

## 12. TTL không phải timeout của loader

Một lỗi thường gặp:

~~~java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30))
    .buildAsync((key, executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.lookup(key), executor));
~~~

Developer kỳ vọng “sau 30 giây source load sẽ bị hủy”. **Sai:** TTL nói về vòng đời mapping/value trong cache, **không phải deadline của JDBC/HTTP call**. Một loader bị treo có thể giữ source thread và future đang chờ quá lâu nếu không có timeout nguồn.

Phải thiết kế **nhiều đồng hồ**:

| Đồng hồ | Phạm vi | Khi hết hạn |
| --- | --- | --- |
| **Queue wait budget** | Task chờ trước khi được chạy | Có thể reject/bỏ task không còn nhu cầu nếu cơ chế cho phép |
| **Source I/O timeout** | JDBC/HTTP/API call thực sự | Source operation kết thúc bằng failure theo semantics client |
| **Caller deadline** | Một HTTP/RPC request | Caller ngừng chờ; không mặc định hủy shared future |
| **Refresh/load watchdog** | Công việc chung của cache | Theo dõi/kết thúc có kiểm soát, cleanup, không giữ future mãi |
| **Entry TTL** | Giá trị đã cache hợp lệ | Miss hoặc refresh theo chính sách |
| **Freshness hard deadline** | Tuổi/snapshot nguồn được phép phục vụ | Không trả như fresh khi quá hạn, dù cache key còn |

**Phân biệt:** `CompletableFuture.orTimeout(...)` thay đổi completion của future được gọi, nhưng không bảo đảm chấm dứt blocking I/O ở driver. Một timeout của caller cũng không nên được áp đặt trực tiếp lên future dùng chung nếu các follower khác vẫn đang chờ.

## 13. Caller timeout khác shared-future timeout

Giả sử A và B cùng đọc `product:42`. A còn 100 ms trong HTTP deadline, B còn 1 giây; source load mất 300 ms:

~~~text
t=0ms      A gọi cache.get(K) -> shared future F.
t=10ms     B gọi cache.get(K) -> cùng F.
t=100ms    A hết deadline, ngừng chờ và trả timeout.
t=300ms    F hoàn tất thành công, B nhận value.
~~~

Nếu A gọi:

~~~java
cache.get(key).orTimeout(100, TimeUnit.MILLISECONDS);
~~~

thì nó đã áp **timeout lên chính CompletableFuture dùng chung**, có thể làm B cùng nhận lỗi. Nếu A gọi `cancel(true)` lên future ấy khi client disconnect, B cũng có thể mất kết quả. **Không mặc định một caller sở hữu future mà nhiều caller đang dùng.**

### Tạo completion riêng cho từng caller

Một mẫu Java tạo **future wrapper** không sửa shared future:

~~~java
import java.time.Duration;
import java.util.concurrent.*;

static <T> CompletableFuture<T> withCallerTimeout(
        CompletableFuture<T> shared,
        Duration deadline,
        ScheduledExecutorService scheduler) {

    CompletableFuture<T> caller = new CompletableFuture<>();

    ScheduledFuture<?> alarm = scheduler.schedule(
        () -> caller.completeExceptionally(
            new TimeoutException("Caller deadline exceeded")),
        deadline.toNanos(),
        TimeUnit.NANOSECONDS);

    shared.whenComplete((value, failure) -> {
        if (failure == null) {
            caller.complete(value);
        } else {
            caller.completeExceptionally(failure);
        }
    });

    caller.whenComplete((value, failure) -> alarm.cancel(false));
    return caller;
}
~~~

Mẫu giả định `deadline` dương, nằm trong giới hạn `toNanos()` và `scheduler` còn hoạt động. Khi timeout thắng, `caller` hoàn tất bằng lỗi nhưng `shared` vẫn tiếp tục, có thể phục vụ B và populate cache. Nếu A cancel `caller`, nó không tự cancel `shared`.

**Giới hạn:** callback `shared.whenComplete` có thể giữ tham chiếu tới caller tới khi shared hoàn thành, kể cả sau khi timeout. Nếu nguồn treo vô hạn, callback có thể làm tăng retained heap. Production cần **source timeout thực**, giới hạn số waiters và cách dọn observation theo framework.

### Deadline scheduler cũng là tài nguyên

Không chạy `Thread.sleep(...)` trong loader pool chỉ để đếm timeout. Sử dụng một scheduler có vòng đời quản lý, không có blocking work trong alarm callback. Scheduler có queue, memory và thread; nếu mỗi giây có hàng chục nghìn request, cần đo và tối ưu cách áp deadline.

## 14. Timeout nguồn phải được cấu hình ở client thật

Một `Future` báo timeout không chắc chắn đã ngừng JDBC query hoặc HTTP call:

~~~text
HTTP caller timeout:           300 ms
Shared future timeout:         500 ms
JDBC query timeout:              ?    (không đặt)

Caller ngừng chờ nhưng loader thread có thể còn mắc I/O.
~~~

Hậu quả:

- Loader pool còn thread bị chiếm; queue tăng cho các key khác.
- DB connection pool cạn dù nhiều HTTP request đã trả 504.
- Task hoàn tất rất muộn, có thể cố populate cache bằng snapshot cũ.
- In-flight future, callbacks và request context có thể bị giữ lâu.

Chính sách nên phân biệt:

1. **Connection acquisition timeout:** chờ một DB/HTTP connection được cấp.
2. **Connect/read/query timeout:** áp tại client/driver thực sự.
3. **Total load deadline:** tổng ngân sách kể cả queue wait và retry.
4. **Caller deadline:** riêng từng request, không tự hủy work chung.
5. **Cancellation hỗ trợ driver:** yêu cầu stop nhưng không mặc định interrupt sẽ hủy mọi I/O.
6. **Version/generation fencing:** task đến muộn không ghi đè dữ liệu mới.

Không có một bộ con số timeout áp dụng cho mọi sản phẩm; chọn theo SLO và ngân sách nguồn.

## 15. Rejection là backpressure, không phải cache miss

Khi pool đầy:

~~~text
Core workers:      4
Maximum workers:   8
Queue capacity:   64
Workers và queue đều bận.
Task mới -> RejectedExecutionException.
~~~

Nếu code tự coi rejection là cache miss và chạy repository trên request thread:

~~~java
try {
    return cache.get(key);
} catch (RejectedExecutionException ex) {
    return CompletableFuture.completedFuture(repository.load(key));
}
~~~

thì bounded executor **không còn bảo vệ nguồn**. Với reactive/event loop, fallback blocking như vậy còn có thể làm hỏng toàn bộ event-loop throughput.

### Xử lý theo hợp đồng

~~~java
CompletableFuture<ProductLookup> lookupAsync(ProductKey key) {
    try {
        return cache.get(key);
    } catch (RejectedExecutionException rejected) {
        metrics.cacheLoadRejected().increment();
        return CompletableFuture.failedFuture(
            new SourceBusyException(
                "Cache load capacity exceeded", rejected));
    }
}
~~~

`cache`, `metrics` và `SourceBusyException` là abstraction minh họa. `failedFuture` có từ Java 9. Ngoài rejection ném trực tiếp khi dispatch, một số đường async có thể trả **future hoàn tất exceptionally**; adapter cần đo/handle cả hai.

Có thể trả `503/429` theo service contract, stale-if-error khi được phép, giảm warm-up/refresh, hoặc giới hạn queue ở ingress. **Không biến rejection/timeout thành `ABSENT`/`EMPTY`/`null` thành công**: nguồn chưa xác nhận giá trị nghiệp vụ.

## 16. Giới hạn executor chưa đủ: phải kiểm soát distinct keys

Một cache đặt `maximumSize(20_000)` vẫn có thể gặp 100.000 **distinct miss** trong thời gian ngắn nếu key chứa timestamp/filter không chuẩn hóa:

~~~text
Cache maximumSize = 20.000 entries.
Load executor = 8 threads + 64 queued tasks.
Input = 100.000 distinct keys/minute.

Rất nhiều get miss có thể tạo pending futures/callbacks,
dù cache chỉ giữ giới hạn entry hoàn tất.
~~~

**Cache capacity không phải in-flight capacity.** Để bảo vệ:

- Chuẩn hóa key; không cache request ID/nonce hoặc key hầu như không bao giờ đọc lại.
- Giới hạn admission cho key lạnh hoặc value quá lớn.
- Đặt semaphore/rate limit cho tổng **source loads across distinct keys**.
- Giới hạn pending waiters/callbacks, không nhận vô hạn request đang đợi hot key.
- Xét tuổi job trong queue; job hết deadline không nên luôn chạy tiếp như chưa có gì xảy ra.
- Dùng backpressure ngay ở ingress khi cần, nhất là khi cache miss không được phép gây DB overload.

Với 30 pods, mỗi pod có 8 loader threads thì tối đa có thể có **240 loaders** đang chạy toàn cụm nếu mọi pool đều được dùng hết. Connection pool và source capacity chung phải chịu được hoặc có quota cấp cụm.

## 17. Single-flight xử lý trùng key, không xử lý overload nhiều key

~~~text
100 request cùng product:42 trong một JVM:
    Caffeine có thể chia sẻ một load/future đang chạy.

100 request tới 100 key khác nhau:
    Có thể có 100 loader tasks riêng.
    8 workers chạy, nhiều task phải chờ/reject.
~~~

Caffeine gộp load **theo key trong cache instance**; Pod khác vẫn có Caffeine và leader riêng. Redis L2 có thể giảm source loads nếu giá trị đã có; khi Redis miss, nhiều pod có thể cùng truy vấn database.

| Biện pháp | Bảo vệ chính |
| --- | --- |
| Single-flight theo key | Trùng source call cùng key |
| Source semaphore/bulkhead | Quá nhiều key khác nhau tải cùng lúc |
| Bounded executor queue | Work được nhận vào chờ vượt memory budget |
| Retry budget/backoff | Retry storm khi nguồn thất bại |
| TTL jitter | Nhiều key hết hạn đồng loạt |
| Circuit breaker | Không gọi nguồn đang lỗi liên tục |
| Distributed coordination | Load trùng giữa JVM nếu thật sự cần |

Đừng nhầm “đã dùng async” với “đã có backpressure”; mỗi lớp kiểm soát phạm vi khác nhau.

## 18. Retry loader có thể nhân tải nguồn lên

~~~text
100 key khác nhau, mỗi key có một leader.
Mỗi loader retry 3 attempts khi timeout.
=> Có thể có tới 300 source calls trong một đợt.
~~~

Nếu client HTTP cũng retry, số attempts có thể cao hơn. Cần:

- Retry chỉ lỗi transient, không retry schema/constraint không thể hồi phục.
- Exponential backoff + jitter và giới hạn attempts/tổng deadline.
- Tất cả retries tuân thủ **budget nguồn** như attempt đầu.
- Circuit breaker khi nguồn lỗi diện rộng; không cache exception thành value nghiệp vụ.
- Phân biệt `load_failure` với `cache_write_failure` sau source success.

`Thread.sleep(...)` trong loader executor để chờ backoff **giữ worker không làm việc**. Nếu backoff dài, scheduling riêng có thể tiết kiệm thread, nhưng lại tạo state/timers phải quản lý bounded.

### Không giữ lỗi vô hạn

Một `AsyncLoadingCache` thất bại không cài value thành công. Caller đang giữ future lỗi tiếp tục quan sát failure, trong khi request đến sau có thể tải lại. Nếu muốn **failure dampening** vài giây, dùng lớp policy riêng với điều kiện hồi phục, không lưu `Throwable` dài hạn dưới key nghiệp vụ.

## 19. Deadlock và thread-pool starvation

Ví dụ pool có hai worker:

~~~text
T1: load A, bên trong gọi cache.get(B).join().
T2: load C, bên trong gọi cache.get(D).join().
Load B và D phải được xếp vào chính pool hai worker đó.

Không còn worker rảnh để chạy B, D -> starvation/deadlock.
~~~

Rủi ro tương tự với loader gọi lại cache cho **chính key đang tính** hoặc vòng phụ thuộc A→B→A. Tùy API/call path có thể xảy ra block, exception hoặc cập nhật đệ quy không hợp lệ.

Quy tắc:

1. Loader nên là lời gọi nguồn có timeout, **không phụ thuộc đệ quy vào chính cache key đó**.
2. Không `join()`/`get()` chặn một executor nếu future được đợi cũng phải dùng cùng executor.
3. Dùng `thenCompose`/composition bất đồng bộ khi cần phối hợp future, nhưng biết nơi callback thực thi.
4. Nếu có phụ thuộc nhiều key, quy định thứ tự/hướng đồ thị không tạo chu trình.
5. Test với pool rất nhỏ và queue gần đầy, không chỉ máy phát triển nhàn rỗi.

## 20. Completion callbacks cũng tiêu thụ thread

~~~java
CompletableFuture<ProductLookup> future = cache.get(key);
future.whenComplete((value, error) -> {
    // Không thực hiện blocking I/O dài ở đây khi chưa biết
    // callback đang chạy trên thread nào.
});
~~~

`whenComplete` và `thenApply` không có hậu tố Async có thể chạy trên thread hoàn tất future hoặc ngay trên thread đăng ký nếu future đã xong. Một callback nặng có thể giữ loader worker sau khi source đã trả dữ liệu.

Với stage CPU-heavy:

~~~java
cache.get(key)
    .thenApplyAsync(this::expensiveMapping, cpuExecutor)
    .thenAccept(this::recordResult);
~~~

Chọn executor riêng cho mapping khi số đo chỉ ra bottleneck. Với callback rất nhẹ, chuyển mọi stage qua pool khác có thể làm **queue/context switch/CPU tăng**. Không chạy blocking logic trên event loop, maintenance thread hoặc callback nhạy cảm.

## 21. Memory và GC của các tác vụ đang chờ

Cache value không phải thứ duy nhất chiếm bộ nhớ. Một pending task/future có thể giữ:

~~~text
CompletableFuture và chuỗi callbacks
Cache key/tenant context và captured variables
Runnable, Callable, source request state
Buffer/DTO đang xử lý
Trace/span metadata
Request-specific references nếu lambda capture sai
~~~

Ví dụ **ước lượng giả định**:

~~~text
10.000 pending tasks/futures
× 4 KiB retained data trung bình do closures/context
= khoảng 40.000 KiB ≈ 39,1 MiB

Chưa tính payload, thread stacks, driver buffers,
queue nodes và object graph thật.
~~~

`4 KiB` chỉ là giả định để minh họa, **không phải kích thước mặc định của CompletableFuture**. Đo bằng JFR allocation sampling, heap profiler, heap histogram/dump được phép và bộ nhớ container, không đoán theo class name.

### Không capture toàn bộ HTTP request

~~~java
// Dễ giữ request và nhiều tham chiếu không cần thiết:
CompletableFuture.supplyAsync(
    () -> repository.lookup(parseKeyFrom(httpRequest)), pool);
~~~

Nên trích `ProductKey`, request tenant/locale hoặc snapshot metadata tối thiểu **trước khi submit**. Không capture raw request, session/token hoặc object graph lớn vào task có thể nằm chờ lâu. Authorization được kiểm tra theo mỗi caller; kết quả cache chỉ được chia sẻ giữa những caller có key/ngữ nghĩa tương đương.

## 22. Lifecycle: shutdown executor khi application dừng

Một executor tự tạo nhưng **không shutdown** có thể giữ thread, connection và tài nguyên khi ứng dụng redeploy. Với Spring:

~~~java
@Bean(destroyMethod = "shutdown")
ThreadPoolExecutor cacheLoaderPool() {
    return newBoundedCacheLoaderPool();
}
~~~

`shutdown()` dừng nhận task mới, nhưng **không có nghĩa chờ tất cả load hoàn thành**. Một phương thức đóng có giới hạn:

~~~java
void stopPool(ThreadPoolExecutor pool) {
    pool.shutdown();
    try {
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            pool.shutdownNow(); // Request interrupt, I/O có thể vẫn còn.
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Đây là logic minh họa. Khi đã dùng `@Bean(destroyMethod="shutdown")` và còn custom lifecycle method, cần thống nhất **owner và thứ tự đóng**; đừng trông chờ hai callback tự phối hợp giúp task hoàn tất.

### Trình tự shutdown cân nhắc

1. Ngừng nhận traffic mới/readiness hạ xuống theo cấu hình deployment.
2. Không khởi động thêm warm-up/refresh jobs.
3. Chặn submit nguồn mới, đợi tác vụ đang chạy trong một **grace period có giới hạn**.
4. Khi quá hạn, ngừng chờ/hủy theo chính sách và ghi metric cho task chưa hoàn tất.
5. Đóng DB/HTTP clients **sau** các loader còn sử dụng chúng khi có thể.
6. Kiểm tra non-daemon threads và scheduler đã được đóng; process cần thoát trong deadline container.

Nếu Spring dừng datasource **trước** loader pool, các tasks đang chạy có thể nhận lỗi không cần thiết. Quản lý lifecycle theo phụ thuộc bean/phases. **Executor dùng chung do framework sở hữu không được một cache service tự shutdown** nếu vẫn còn thành phần khác sử dụng.

## 23. Invalidation và task hoàn tất muộn

Khi nguồn thay đổi, loader đang chạy có thể trả bản cũ:

~~~text
T1  Async loader A bắt đầu đọc product v8.
T2  Writer B commit product v9.
T3  B invalidate Caffeine/Redis.
T4  Loader C mới nạp v9 và publish.
T5  Loader A hoàn tất chậm với v8.
~~~

**Single-flight theo key không tự bảo đảm độ mới.** Cần hiểu semantics Caffeine khi một future đang load bị invalidated/replace, đồng thời có guard ở tầng ứng dụng để không trả hoặc ghi v8 nếu contract yêu cầu ≥v9.

Các biện pháp:

- **Key generation/fencing:** task gắn generation tại lúc bắt đầu; generation đổi sau invalidation, task cũ không publish dưới key mới.
- **Version-aware publication:** kiểm tra version và ghi nguyên tử tại store khi cần tránh ghi lùi.
- **Source watermark:** chỉ đọc primary/replica đã áp dụng mốc cần thiết.
- **Read-your-writes barrier:** request mang `minVersion=9` từ chối v8 dù một future cũ vừa hoàn thành.
- **After-commit invalidation:** không publish DTO trong transaction chưa commit; rollback không được để lại value sai.
- **Hard deadline:** bản copy Redis L2 → Caffeine L1 không được reset tuổi nguồn tùy tiện.

### Async không tự truyền transaction qua thread

Transaction của Spring thường gắn với thread. Một `CompletableFuture.supplyAsync` chạy trên thread pool khác **không tự kế thừa** transaction context của HTTP caller. Nếu code đọc/truy vấn nguồn trong loader, phải xác định transaction boundary mới phù hợp và không giả định annotation `@Transactional` của caller vẫn áp dụng.

## 24. Propagate trace, security và tenant đúng phạm vi

Thread pool tái sử dụng thread, trong khi `ThreadLocal` của request có thể không hiện diện ở loader thread:

~~~text
Request thread:
  traceId, tenantId, securityContext, transaction context.

Loader thread:
  những ThreadLocal có thể trống hoặc khác context.
~~~

**Không dựa vào ThreadLocal một cách mù quáng để tạo cache key.** Chuyển các trường dữ liệu cần thiết như tenant, locale/market, schema/permission scope thành **key tường minh**. Authorization vẫn được xác minh trên từng request; follower không được hưởng quyền của leader vì cùng product ID.

Khi thực sự cần propagate trace/observation/security context, sử dụng cơ chế context propagation hoặc executor task decorator tương thích với framework; **cleanup** sau task để không rò context sang công việc kế tiếp. Không tự `SecurityContextHolder.setContext` rồi quên clear trong thread tái sử dụng.

Các nguyên tắc bảo vệ dữ liệu:

- Capture tối thiểu tenant/key/version, không giữ raw token hoặc toàn bộ session.
- Không cache response chứa correlation ID, exception/stack trace hay bí mật request riêng.
- Key đã chuẩn hóa theo tenant/role/filter cần thiết, hạn chế cardinality cao.
- Không đưa raw cache key, user ID hoặc token vào labels metric.

## 25. Spring Cache: @Cacheable(sync = true) không phải @Async

Ví dụ Spring Cache:

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1",
           sync = true)
public ProductDto getDetail(String tenantId, Long productId) {
    return repository.load(new ProductKey(tenantId, productId));
}
~~~

`sync=true` yêu cầu provider hỗ trợ đồng bộ load theo key khi miss; với Caffeine phù hợp, nó giúp giảm phép tính trùng **trong một cache instance**. Nhưng:

- Không mặc nhiên offload method sang loader executor hoặc trả `CompletableFuture`.
- Không mặc nhiên định nghĩa timeout, retry budget, rejection hay circuit breaker.
- Không giới hạn tổng số key khác nhau cùng miss.
- Với Spring proxy mặc định, **self-invocation** có thể bỏ qua cache interceptor.
- Hỗ trợ `CompletableFuture`/reactive return type và các giới hạn của `sync=true` còn phụ thuộc phiên bản Spring Cache/provider, cần test thực tế.

`@Async` lại yêu cầu thực thi qua một Spring executor. Đặt `@Cacheable` và `@Async` trên cùng method không tự bảo đảm thứ tự interception, nơi kết quả được cache và semantics khi thất bại. Khi có yêu cầu khắt khe, nên tách service quản lý cache và service loader, kiểm thử **success, rejection, timeout và future cancellation** thay vì suy diễn từ annotation.

## 26. Đo executor, cache và nguồn trên cùng timeline

Chỉ số hit rate không đủ để đánh giá tác vụ async. Một cache có hit rate 95% vẫn có thể bị queue bão hòa nếu 5% miss là những loader chậm, hoặc một hot key failure khiến nhiều caller chờ cùng future rồi timeout.

| Chỉ số | Ý nghĩa | Dấu hiệu nguy hiểm |
| --- | --- | --- |
| `cache_loader_active_threads` | Threads đang thực thi load | Gần max kéo dài |
| `cache_loader_pool_size` | Số workers hiện có | Phình tới max nhưng vẫn backlog |
| `cache_loader_queue_depth` | Task chưa được chạy | Tăng liên tục, không hồi về |
| `cache_loader_rejections_total` | Executor từ chối task | Tăng trong đợt miss/deploy |
| `cache_loader_submissions_total` | Số tác vụ được định dispatch | Cao bất thường theo distinct key |
| `cache_loader_queue_wait_seconds` | Thời gian chờ trước khi task bắt đầu | p95/p99 vượt request deadline |
| `cache_loader_run_seconds` | Thời gian thực thi loader trên thread | Tail I/O chậm hoặc CPU mapping đắt |
| `cache_inflight_keys` | Các key có future đang tải | Tăng không giảm sau lỗi |
| `cache_waiters_per_key` (aggregate/histogram) | Có bao nhiêu followers chờ | Một hot key ảnh hưởng hàng nghìn caller |
| `cache_load_failure_total` | Loader thất bại theo loại nguyên nhân | Retry storm/circuit open |
| `cache_requests_affected_by_failure_total` | Một completion lỗi ảnh hưởng bao nhiêu caller | Failure fan-out |
| Caffeine hit/miss/load time/evictions | Chất lượng cache và admission | Churn/TTL quá ngắn |
| Source connection pool active/pending | Nút cổ chai downstream | Loader threads chờ connection |
| JVM heap/GC/CPU và Redis RTT | Chi phí thực tế | Queue/callback giữ bộ nhớ và CPU |
| HTTP p95/p99/error rate | Trải nghiệm người dùng | Hit rate tốt nhưng tail latency tệ |

### Đọc ThreadPoolExecutor metrics

~~~java
ThreadPoolExecutor ioPool = newBoundedCacheLoaderPool();

int active = ioPool.getActiveCount();
int poolSize = ioPool.getPoolSize();
int queued = ioPool.getQueue().size();
long completed = ioPool.getCompletedTaskCount();
long submittedApprox = ioPool.getTaskCount();
~~~

Đây là **snapshot gần đúng** dưới concurrency; các giá trị `getActiveCount` và `getTaskCount` không phải transactional counters hoàn toàn nhất quán. Đừng dùng `submittedApprox - completed` để thay thế chính xác số future đang chờ, đặc biệt khi có rejected/cancelled tasks. Cần instrument **lúc submit, bắt đầu, hoàn tất và reject** nếu phải tính wait và run latency chính xác.

### Caffeine stats có gì và thiếu gì?

`recordStats()` cùng `cache.stats()` hỗ trợ các phép đo hit/miss/load success/failure/load time/evictions theo API. Tuy nhiên `stats()` **không tự là dashboard của executor**; active threads, queue wait, rejection, waiters và shared failure fan-out cần instrumentation riêng.

Trong Spring Boot, có thể công bố gauge/counter/timer bằng Micrometer hoặc framework observability đang dùng. Tên metric phụ thuộc cấu hình/phiên bản, nên xác minh dữ liệu thực thay vì giả định mọi metric đều có sẵn. Labels nên là cache group, service, lỗi đã phân loại, region — **không dùng raw key/user ID/token**.

## 27. CPU, GC, context switch và tổng chi phí bất đồng bộ

Async loading có thể giảm việc block request thread, nhưng nó thêm task, callback, queue, executor transitions và đôi khi nhiều object sống lâu:

~~~text
Request -> Future -> queue entry -> loader thread
        -> DB row/DTO -> callback chain -> HTTP response
~~~

Các tài nguyên cần quan sát:

- **CPU source loader:** mapping, deserialize, serialize cache value.
- **CPU scheduler/threads:** tạo task, dispatch, context switch, contention và callbacks.
- **JVM allocation:** future/callback/context/DTO/temporary buffers.
- **Retained heap:** pending tasks và cache entries giữ object còn sống.
- **GC pause và concurrent GC CPU:** có thể tăng khi nhiều tasks/futures tồn tại.
- **Thread stacks:** nhiều worker tăng virtual memory/resident memory tùy runtime.
- **JDBC/HTTP connections:** loader pool thread không thay thế giới hạn connection pool.

### Khi nào thêm nhiều threads làm tệ hơn?

Nếu DB cho phép 16 connections và có 128 loader threads, rất nhiều thread có thể chỉ ngồi đợi connection. Context switch và bộ nhớ thread tăng, nhưng **throughput không tăng**. Nếu nguồn đã bão hòa, tăng threads còn có thể tăng queue ở DB và p99.

### Một phép đo nên có

So sánh ở cùng request mix và key distribution:

~~~text
Config A: 8 loader workers, queue 64.
Config B: 16 loader workers, queue 64.

Đo:
  Source QPS và timeout rate
  Average/p95 queue wait và run duration
  Executor reject rate
  JDBC connection wait
  JVM CPU/GC/heap
  HTTP p95/p99 và error rate
~~~

Nếu B tăng DB timeouts và p99 dù ít rejections hơn, B không nhất thiết tốt hơn. **Giảm rejection không phải mục tiêu nếu đổi lại là làm quá tải nguồn.**

## 28. Kiểm thử đồng thời với nguồn bị giữ bởi latch

Một test đơn giản nhưng có kiểm soát:

~~~text
1. Tạo một AsyncLoadingCache trống cho key K.
2. Loader tăng counter và trả một CompletableFuture chưa hoàn tất.
3. Gọi cache.get(K) từ nhiều caller trước khi future hoàn tất.
4. Xác minh chỉ có một lần khởi động loader cho cùng key.
5. Hoàn tất future bằng value, tất cả caller quan sát result.
6. Lặp lại bằng completeExceptionally; caller đã join nhận failure.
7. Sau khi cleanup xử lý failure, request mới có thể thử loader mới.
~~~

Ví dụ JUnit 5 (giả định import JUnit/Caffeine/CompletableFuture đã có):

~~~java
@Test
void sameKeyReadersShareAnInflightLoad() {
    AtomicInteger loads = new AtomicInteger();
    CompletableFuture<String> pending = new CompletableFuture<>();

    AsyncLoadingCache<String, String> cache = Caffeine.newBuilder()
        .buildAsync((key, executor) -> {
            loads.incrementAndGet();
            return pending;
        });

    CompletableFuture<String> a = cache.get("K");
    CompletableFuture<String> b = cache.get("K");

    assertEquals(1, loads.get());
    pending.complete("value");
    assertEquals("value", a.join());
    assertEquals("value", b.join());
}
~~~

Đoạn test bảo đảm A và B được gọi **trước lúc completion**. Không nên dùng nó để kết luận “tất cả requests đến gần nhau trong mọi trường hợp chỉ có một load”: sau một failure nhanh, entry có thể bị loại, request mới có thể bắt đầu load khác.

### Test failure fan-out

~~~java
@Test
void failurePropagatesToExistingReaders() {
    AtomicInteger loads = new AtomicInteger();
    CompletableFuture<String> pending = new CompletableFuture<>();

    AsyncLoadingCache<String, String> cache = Caffeine.newBuilder()
        .buildAsync((key, executor) -> {
            loads.incrementAndGet();
            return pending;
        });

    CompletableFuture<String> a = cache.get("K");
    CompletableFuture<String> b = cache.get("K");
    assertEquals(1, loads.get());

    pending.completeExceptionally(
        new IllegalStateException("source unavailable"));

    assertThrows(CompletionException.class, a::join);
    assertThrows(CompletionException.class, b::join);
}
~~~

**Không assert request tiếp theo lúc future lỗi đã cleanup bắt buộc phải nhận cùng exception**; Caffeine không phải nơi giữ lỗi nguồn vô hạn.

## 29. Kiểm thử queue đầy, timeout và shutdown

### Test rejection có kiểm soát

Một bounded pool chỉ có một worker và một slot queue:

~~~java
@Test
void saturatedPoolRejectsNewTask() throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    ThreadPoolExecutor pool = new ThreadPoolExecutor(
        1, 1, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(1),
        new ThreadPoolExecutor.AbortPolicy());
    try {
        pool.execute(() -> {
            entered.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        assertTrue(entered.await(3, TimeUnit.SECONDS));

        pool.execute(() -> { }); // Đang chờ trong queue.
        assertThrows(RejectedExecutionException.class,
            () -> pool.execute(() -> { }));
    } finally {
        release.countDown();
        pool.shutdownNow();
    }
}
~~~

Ví dụ JUnit cần các import cho concurrent APIs và assertions. Nó cho thấy rejection xuất hiện **trước khi JVM tiêu thụ bộ nhớ không giới hạn**. Bước tiếp theo là test adapter biến rejection thành lỗi/backpressure đúng contract, không chạy loader ngoài pool hoặc cache `Absent`.

### Test deadline/cancellation

~~~text
Given: shared future F đang chờ nguồn 300 ms.
       caller A deadline 50 ms, caller B deadline 1 s.
When: A ngừng chờ sau 50 ms.
Then:
  A timeout; F không bị cancel.
  B nhận kết quả khi F hoàn tất.
  Source call count vẫn là 1 nếu cả hai cùng flight.
~~~

Khi test thời gian, dùng scheduler/fake clock có thể kiểm soát thay vì `Thread.sleep` tùy ý, tránh flaky tests. Luôn có timeout test để không treo CI.

### Test shutdown

~~~text
Given: loader executor đang có một task chạy và một task chờ.
When: ứng dụng bắt đầu shutdown.
Then:
  Không nhận task mới.
  Task đang chạy được cho graceful period có giới hạn.
  Task quá hạn được xử lý theo policy, không treo process.
  JDBC/client resources được đóng theo thứ tự an toàn.
  Metrics/log phản ánh số task còn pending/rejected.
~~~

### Test refresh/starvation

Giữ nhiều refresh task rồi submit một live cache miss; nếu dùng chung pool, live miss có bị chờ vượt SLO không? So sánh khi tách pool/quota hoặc hạn chế refresh. Test này phát hiện một hệ thống có hit rate ổn nhưng latency p99 tệ khi refresh hàng loạt.

## 30. Ma trận sự cố cần thiết kế trước production

| Sự cố | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| Bounded queue đầy | `RejectedExecutionException` | Backpressure, metric, fallback có điều kiện |
| Loader JDBC treo | Active threads max, queue tăng | Query/connect timeout thật, watchdog, source health |
| Một caller hết deadline | HTTP 504, future chung còn chạy | Wrapper per-caller; không cancel shared |
| Nhiều distinct keys miss | Loads toàn cụm quá nhiều | Source bulkhead/rate limit, key admission |
| Hot key miss | Nhiều followers chờ một leader | Single-flight, follower wait budget |
| Loader lỗi nhanh liên tục | Nhiều lần tính nối tiếp | Circuit breaker, retry budget, failure dampening |
| Refresh hàng loạt | Live load bị chậm | Throttle/priority/separate refresh budget |
| Loader dùng chung commonPool với blocking I/O | Tác vụ JVM khác bị starvation | Isolated bounded I/O executor |
| Callback `thenApply` nặng | Loader thread bị giữ sau source success | Chọn executor CPU-bound phù hợp |
| Nested `join` cùng pool | Deadlock/starvation | Future composition, tránh blocking và vòng phụ thuộc |
| Async task giữ raw request | Heap/PII retention tăng | Capture key/context tối thiểu |
| Task hoàn tất sau invalidation | Stale repopulation | Generation/version-aware publication |
| Source transaction rollback | Cache chứa giá trị chưa commit | Publish/invalidate theo ranh giới transaction |
| Redis L2 unavailable | Nhiều JVM bypass thẳng DB | Global/source load limit và fallback rõ |
| Shutdown không đóng executor | Threads sống dai, pod treo | Single ownership, graceful stop có deadline |
| Tăng max threads nhưng DB pool nhỏ | CPU/GC tăng, latency xấu | Benchmark source capacity, giữ headroom |

## 31. Bài tập thực hành

### A. Một pool “async” nhưng source vẫn bị nghẽn

`AsyncLoadingCache` dùng `supplyAsync(() -> repository.load(k), executor)`. Executor có 8 worker; `repository.load` là JDBC blocking mất 500 ms. Nếu 100 key khác nhau cùng miss, throughput lý thuyết tối đa theo mô hình đơn giản là bao nhiêu load/giây?

**Gợi ý:** `8 / 0,5 = 16` loads/s, giả sử không có bottleneck khác. Queue backlog tăng nếu arrival rate lớn hơn tốc độ phục vụ. Async không biến JDBC thành non-blocking.

### B. Vì sao CallerRunsPolicy nguy hiểm?

Một API reactive gọi `cache.get(key)` trên event-loop thread; load executor đầy và dùng `CallerRunsPolicy`. Điều gì có thể xảy ra?

**Gợi ý:** task blocking load chạy trực tiếp trên event loop, trì hoãn nhiều kết nối khác. Cân nhắc reject/backpressure và bounded source budget.

### C. Cancellation làm hỏng follower

Hai request lấy cùng shared future F; request A disconnect và gọi `F.cancel(true)`. B vẫn cần dữ liệu. Cần thiết kế lại ra sao?

**Gợi ý:** tạo future wrapper/deadline riêng cho A; không cancel future chung. Source timeout phải được áp ở driver/chủ sở hữu task.

### D. Thêm thread có tăng throughput?

DB pool chỉ cho 12 connections và DB đã ở gần capacity. Tăng loader pool từ 8 lên 64 workers có bảo đảm 8 lần throughput không?

**Gợi ý:** không; phần lớn worker có thể chờ connections, làm tăng contention/CPU/GC, thậm chí làm p99 tệ hơn.

### E. TTL không dừng loader

Caffeine `expireAfterWrite(30s)`; loader đang chờ network đã 2 phút. Có thể nói timeout load là 30 giây không?

**Gợi ý:** không. TTL của entry khác timeout nguồn và caller. Đặt deadline tại client và coordinator.

### F. Exception sau khi pool đầy

Cache loader không thể submit vì `RejectedExecutionException`. Developer catch rồi lưu `ProductLookup.Absent()` trong cache 5 phút. Vì sao sai?

**Gợi ý:** chưa truy vấn nguồn nên không biết product có tồn tại. Trả lỗi backpressure/fallback rõ, không cache dữ liệu vắng mặt giả.

### G. Refresh và live traffic

5.000 key cùng eligible refresh; các refresh tasks chiếm hết source executor. Một hot key vừa miss và phải đợi lâu. Cách giảm rủi ro?

**Gợi ý:** refresh jitter, bounded concurrency, priority hoặc budget riêng, selective refresh và đo queue wait/p99.

### H. Shutdown

Ứng dụng redeploy nhưng loader executor tạo bằng `newFixedThreadPool` không đóng. Có thể có rủi ro gì, đặc biệt với non-daemon threads?

**Gợi ý:** thread/resource leak, process không thoát đúng deadline, connection còn sống. Cần owner và shutdown có graceful timeout.

### I. Source data version

Task A load version 8, writer commit version 9 và invalidate, task A hoàn tất muộn rồi put v8. Quản lý executor tốt đã đủ chưa?

**Gợi ý:** chưa. Cần generation/fencing/version-aware publication và đường đọc đủ mới, không thể chỉ điều chỉnh thread pool.

## 32. Checklist triển khai production

- [ ] Xác định chính xác thread/pool chạy loader, Caffeine internal tasks, HTTP workers và callback chain.
- [ ] Không đặt blocking JDBC/HTTP trên event loop hoặc commonPool dùng chung thiếu kiểm soát.
- [ ] Bounded loader executor có core/max threads, bounded queue và rejection policy đã kiểm thử.
- [ ] Không dùng `CallerRunsPolicy` để âm thầm chạy blocking loader trên thread nhạy cảm.
- [ ] Có owner rõ ràng cho executor; Spring beans/lifecycle/shutdown trong deadline container.
- [ ] Source client có connection/query/read timeout thực; không lấy TTL làm timeout.
- [ ] Phân biệt source deadline, queue wait, caller deadline và hard freshness deadline.
- [ ] Caller timeout/cancel không mặc định hủy shared future của follower khác.
- [ ] Executor overload trả rejection/backpressure đúng contract, không biến thành `ABSENT`/`EMPTY`.
- [ ] Có source concurrency/rate budget trên distinct keys, tính cả tổng nhiều JVM.
- [ ] Cache key đầy đủ tenant, filter, permission, schema và các tham số ảnh hưởng dữ liệu.
- [ ] Không capture raw HTTP request, token hoặc context lớn vào queued tasks.
- [ ] Async callback không làm blocking I/O hoặc mapping nặng trên thread không phù hợp.
- [ ] Không `join` nested futures trên chính bounded pool hoặc gọi lại same key trong loader.
- [ ] Có retry budget/backoff/jitter và circuit breaker, không cache Throwable vô hạn.
- [ ] Refresh/warm-up có quota, không cướp capacity của live requests.
- [ ] Có generation/version barrier chống loader chậm publish dữ liệu stale sau invalidation.
- [ ] Không publish kết quả transaction nguồn chưa commit; kiểm tra Spring transaction boundary.
- [ ] Đo active/pool size, queue depth, queue wait, run time, rejections, inflight/followers.
- [ ] Đo Caffeine hit/miss/load success/fail, source QPS, error rate, CPU/GC và p95/p99.
- [ ] Test shared success/failure, caller cancellation, rejection, pool starvation, shutdown và race.
- [ ] Bảo đảm cache value/metadata giữ đúng TTL, memory capacity và source freshness contract.

## Tổng kết

**Quản lý executor và tài nguyên của tác vụ bất đồng bộ** là phần không thể thiếu khi dùng Caffeine `AsyncLoadingCache` hoặc refresh: một `CompletableFuture` không làm mất chi phí I/O, CPU, memory hay số kết nối nguồn. Cần chọn **pool phù hợp với loại công việc**, phân biệt Caffeine maintenance executor với blocking loader executor, đặt **bounded queue, rejection và source concurrency budget**, đồng thời quản lý thread/callback và lifecycle shutdown.

Đối với cache miss cùng key, Caffeine có thể gộp công việc đang tải, nhưng **không chặn số lượng key khác nhau cùng miss** và không tự giải quyết retry storm. Timeout phải tách **caller, queue, source và freshness**; một request hủy không được mặc định hủy future còn phục vụ request khác. Trong môi trường nhiều JVM, Spring Cache/Redis L2, cần thêm **version/generation, invalidation sau commit và giới hạn tải toàn cụm** để bảo đảm tính đúng đắn. Hãy kết luận hiệu quả bằng **queue wait, task rejection, origin QPS, CPU/GC, memory, request p95/p99 và độ mới dữ liệu**, không chỉ cache hit rate.
