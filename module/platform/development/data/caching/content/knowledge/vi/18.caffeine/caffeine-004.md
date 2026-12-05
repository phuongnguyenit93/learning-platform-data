# Nạp bất đồng bộ bằng AsyncCache và AsyncLoadingCache

> **Học phần:** DATA_CACHING · **Chương:** Caffeine

Trong một ứng dụng Java, cache thường giúp request trả lời nhanh khi có **cache hit**. Vấn đề xuất hiện khi **cache miss**: request phải đọc database, gọi API khác hoặc dựng một đối tượng tốn CPU. Nếu 100 request cùng hỏi một khóa đang thiếu, một cách viết vụng có thể tạo 100 lượt truy vấn giống nhau; còn nếu tất cả đợi trên thread HTTP bằng `join()`, server dễ cạn thread khi nguồn phản hồi chậm.

**Caffeine** cung cấp hai abstraction bất đồng bộ quan trọng: **`AsyncCache<K,V>`** và **`AsyncLoadingCache<K,V>`**. Chúng biểu diễn lượt nạp chưa hoàn thành bằng `CompletableFuture<V>`, có thể phối hợp các caller cùng key và tích hợp với pipeline không chặn thread chờ. Tuy nhiên, “bất đồng bộ” **không tự biến JDBC thành non-blocking I/O**, không tạo distributed lock giữa nhiều JVM và không bảo đảm dữ liệu vừa nạp luôn mới sau một mutation.

Trong module **DATA_CACHING**, ta thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này hướng dẫn từ API Caffeine, luồng CompletableFuture, executor, timeout, TTL, refresh, cache stampede và invalidation đến Caffeine L1 – Redis L2, Spring Cache, đo lường và thử nghiệm có thể lặp lại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Cache`/`LoadingCache` đồng bộ với `AsyncCache`/`AsyncLoadingCache` bất đồng bộ.
2. Biết khi nào truyền loader vào từng lần `AsyncCache.get(key, mappingFunction)` và khi nào khai báo loader cố định với `buildAsync(loader)`.
3. Dùng `CompletableFuture` và `CompletionStage` để trả kết quả hoặc xử lý lỗi **không gọi `join()`/`get()` trên đường request cần non-blocking**.
4. Giải thích cơ chế **single-flight theo key trong một cache instance** và giới hạn khi có nhiều JVM.
5. Cấp executor đúng tính chất nguồn: blocking JDBC, HTTP async hoặc tính toán CPU; đặt deadline, bulkhead và giới hạn hàng đợi.
6. Định nghĩa hành vi khi loader trả lỗi, `null`, kết quả không tồn tại, timeout, cancellation và refresh thất bại.
7. Bảo vệ TTL, sourceVersion, generation và invalidation trước **stale fill** từ một load hoàn thành muộn.
8. Tích hợp an toàn với Caffeine L1, Redis L2, Spring Cache và đo p95/p99, cache hit, source QPS, thread/queue/heap.

## 2. Vì sao cần một API cache bất đồng bộ?

Với cache đồng bộ, code thường có dạng:

~~~java
CourseView view = cache.get(key, k -> repository.load(k));
return view;
~~~

Nếu `repository.load(k)` mất 200 ms, thread gọi `cache.get` có thể phải đợi tới khi có giá trị. Caffeine có thể gộp load cùng key, nhưng những request chờ vẫn đang chiếm các thread nếu chúng dùng API blocking.

Với cache bất đồng bộ:

~~~java
CompletableFuture<CourseView> future = asyncCache.get(
    key,
    (k, executor) ->
        CompletableFuture.supplyAsync(() -> repository.load(k), executor)
);
return future;
~~~

Code gọi nhận một **future** trước khi load hoàn tất. Nếu framework cho phép return `CompletionStage`/`CompletableFuture` hoặc callback không chặn, thread xử lý request có thể được trả lại pool. Khi future hoàn tất, pipeline sẽ tiếp tục xử lý response.

### 2.1. Luồng thời gian

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as API thread
    participant Cache as AsyncCache
    participant Pool as Loader executor
    participant DB as Source
    C->>A: GET /courses/735
    A->>Cache: get(K, async loader)
    Cache-->>A: CompletableFuture pending
    Note over C,A: Response còn pending, thread không cần block
    Pool->>DB: SELECT course 735
    DB-->>Pool: CourseView v42
    Pool->>Cache: Complete future v42
    Cache-->>A: Callback/completion stage
    A-->>C: HTTP 200 với v42
~~~

Sơ đồ diễn tả việc server có thể **không giữ thread chờ**. Nó không nói HTTP response đã hoàn tất trước khi DB trả lời. API vẫn phải đợi **kết quả logic** hoặc xử lý timeout; chỉ khác cách sử dụng thread và khả năng gộp tải.

### 2.2. Async khác concurrency khác non-blocking I/O

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Asynchronous API** | Hàm trả một handle cho kết quả tương lai | `CompletableFuture<CourseView>` |
| **Concurrent execution** | Nhiều tác vụ có thể chạy chồng lấp | Loader chạy trong thread pool |
| **Non-blocking wait** | Thread caller không đợi bằng `join()/get()` | Compose future rồi return |
| **Non-blocking I/O** | I/O dùng cơ chế async thực sự ở driver/network | Async HTTP/Redis client hỗ trợ |
| **Single-flight** | Nhiều lookup cùng key chia sẻ một load | `AsyncCache.get(K, loader)` |

`CompletableFuture.supplyAsync(() -> jdbcQuery())` **vẫn chặn một worker thread trong khi JDBC đợi**. Nó giúp không chặn event-loop/HTTP thread, nhưng không loại chi phí thread, connection pool và DB. Muốn I/O không chặn thật cần driver/protocol đáp ứng, và vẫn phải giới hạn in-flight requests.

## 3. Phân biệt AsyncCache và AsyncLoadingCache

| Thuộc tính | `AsyncCache<K,V>` | `AsyncLoadingCache<K,V>` |
| --- | --- | --- |
| Được tạo bằng | `Caffeine.newBuilder().buildAsync()` | `Caffeine.newBuilder().buildAsync(loader)` |
| Biết cách load ngay lúc tạo? | **Không bắt buộc** | **Có**, một loader được khai báo trước |
| Cách lấy value thiếu | `get(key, mappingFunction)` | `get(key)`, sử dụng loader cố định |
| Có thể làm refresh theo policy loader? | Cần tự tổ chức hoặc dùng abstraction phù hợp | Thích hợp cho `refreshAfterWrite` và `refresh(key)` theo API |
| Giá trị trả về | `CompletableFuture<V>` | `CompletableFuture<V>` |
| Phạm vi gộp load | Theo key trong một cache instance | Theo key trong một cache instance |
| Phù hợp | Từng use case muốn chọn cách load tại call-site | Mọi key của cache dùng cùng một quy tắc load |

**Không hiểu nhầm:** `AsyncLoadingCache` là một dạng cache bất đồng bộ có loader, không phải “Redis cache bất đồng bộ” hoặc “một worker background luôn chủ động nạp tất cả key”. Khi chưa ai gọi một key, cache thường không tự biết key đó cần được nạp.

### 3.1. Tại sao chọn loại cache lại quan trọng?

Nếu `course-public` luôn có một nguồn đọc và quy tắc dựng DTO ổn định, `AsyncLoadingCache` giảm trùng code tại call-site. Ngược lại, có operation cần loader khác tùy request/context, `AsyncCache` cho phép truyền mapping function rõ hơn.

Nhưng nếu hai request có **khác tenant, locale, quyền hoặc consistency requirement**, chúng không được ghép vào cùng key chỉ vì cùng `courseId`. Một shared future trả về **cùng một kết quả**, nên key và loader contract phải xác định chính xác phạm vi chia sẻ.

## 4. AsyncCache: nạp bất đồng bộ tại điểm gọi

Ví dụ một service dùng loader cho từng cache miss:

~~~java
import com.github.benmanes.caffeine.cache.AsyncCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

public final class CourseAsyncCache {
    private final CourseRepository repository;
    private final ExecutorService loaderPool;
    private final AsyncCache<String, CourseView> cache;

    public CourseAsyncCache(
            CourseRepository repository, ExecutorService loaderPool) {
        this.repository = repository;
        this.loaderPool = loaderPool;
        this.cache = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .executor(loaderPool)
                .recordStats()
                .buildAsync();
    }

    public CompletableFuture<CourseView> get(String key) {
        return cache.get(key, (k, executor) ->
                CompletableFuture.supplyAsync(
                        () -> repository.loadByCanonicalKey(k), executor));
    }
}
~~~

`CourseRepository` và `CourseView` là các kiểu miền giả định. Đây là ví dụ theo kiểu API Caffeine 3.x; khi sử dụng trong ứng dụng, kiểm tra chữ ký/generic và phiên bản thư viện thực tế, đặc biệt nếu tích hợp qua Spring Cache.

### 4.1. Tại sao dùng overload nhận executor?

Overload nhận `(key, executor)` tạo một future bất đồng bộ và sử dụng executor được cache cung cấp. Ở ví dụ trên ta cấu hình `.executor(loaderPool)`, nên đường nạp không vô tình chạy trong event loop. Thay vì sử dụng executor tùy tiện theo từng request, ta có **một nơi kiểm soát tài nguyên loader**.

Nếu dùng overload đồng bộ nhận `Function<K,V>` rồi gọi JDBC trực tiếp, việc tính giá trị có thể chạy trên thread gọi tùy overload/implementation; đừng cho rằng tên `AsyncCache` tự làm cho mọi mapping function thành non-blocking. Đường tải đắt nên được biểu diễn rõ bằng future hoặc API async thực sự.

### 4.2. Tại sao nên dùng canonical key?

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Tối thiểu cân nhắc:

- **Projection/contract version**: DTO công khai v3 khác DTO quản trị v3.
- **Tenant/locale/filter**: hai request có kết quả khác nhau cần key khác nhau.
- **Permission scope**: không gom một kết quả dành riêng user vào key dùng chung.
- **Source consistency**: request có `minVersion=43` không được nhận future đang nạp v42 như kết quả đủ mới chỉ vì key giống.

Nếu một request yêu cầu dữ liệu mới hơn, có thể kiểm tra version sau khi future hoàn thành và đọc lại nguồn đủ mới; hoặc tách đường/cache policy cho consistency requirement. **Không được dùng cache key sai để đánh đổi tính đúng đắn lấy tỷ lệ gộp tải.**

### 4.3. Thao tác put và kiểm tra version

`AsyncCache` có thể chứa future do ứng dụng đưa vào. Ví dụ một kết quả đã xác minh:

~~~java
cache.put(key, CompletableFuture.completedFuture(verifiedView));
~~~

Nhưng `put` vô điều kiện **có thể ghi đè** một entry mới khi loader cũ hoàn thành muộn; phải đặt điều kiện sourceVersion/generation ở đúng điểm publish. Khi cần so/ghi nguyên tử hoặc phối hợp nhiều tầng, không tự suy rằng một `put` đơn giản là an toàn chỉ vì future đã hoàn thành.

## 5. AsyncLoadingCache: khai báo loader một lần

Với một nguồn load thống nhất, code có thể gọn hơn:

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

AsyncLoadingCache<String, CourseView> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .executor(loaderPool)
        .recordStats()
        .buildAsync((String key, Executor executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadByCanonicalKey(key), executor));

CompletableFuture<CourseView> result =
    cache.get("course-public:v3:tenant=17:locale=vi:id=735");
~~~

Ở đây `buildAsync(loader)` đăng ký logic nạp chung. `get(key)` khởi động loader khi entry không có hoặc không còn hợp lệ theo provider; nếu entry đang được nạp, lookup khác cùng key có thể nhận lại future đã được chia sẻ.

### 5.1. Loader nhận Executor để làm gì?

`AsyncCacheLoader` có API nạp bất đồng bộ nhận key và executor. Executor giúp Caffeine truyền môi trường thực thi được cấu hình; cách bạn dùng nó vẫn quyết định có blocking hay không. Với HTTP client trả future không chặn, có thể trả future từ client thay vì tạo thêm một lớp `supplyAsync` không cần thiết. Với JDBC blocking, phải dành một pool phù hợp.

### 5.2. Loader phụ thuộc context động có nguy hiểm

Không nên để loader cố định đọc `ThreadLocal` của HTTP request để biết tenant hoặc quyền. Loader chạy trên thread khác có thể không có context đó, hoặc context bị dùng sai. Hãy đưa mọi tham số quyết định representation vào **canonical key** hoặc truyền context có kiểm soát vào operation, đồng thời kiểm tra authorization trước khi trả dữ liệu.

### 5.3. Khi dùng getAll?

Một số API `AsyncLoadingCache` cung cấp `getAll(keys)` để nhận future của nhiều value; việc nó dùng **batch loader thực sự** hay nhiều load riêng phụ thuộc loader/`asyncLoadAll` được hỗ trợ. Không nghĩ gọi `getAll(1000 keys)` là một DB round trip nếu loader chỉ biết `load(key)`. Cần đo số query thực và đặt giới hạn batch, concurrency và số key mỗi request.

### 5.4. So sánh ba cách tổ chức loader

| Cách | Đường nạp | Khi nào phù hợp |
| --- | --- | --- |
| `AsyncCache.get(key, asyncMapping)` | Mapping nhận ở lần gọi | Loader có thể thay đổi tại call-site theo contract |
| `AsyncLoadingCache.get(key)` | Loader khai báo trong cache | Một projection có nguồn nạp thống nhất |
| Cache sync `LoadingCache.get(key)` | Caller nhận value, có thể chờ | CLI, batch nhỏ hoặc thread blocking được phép |

Ngay cả khi dùng `AsyncLoadingCache`, một caller gọi `future.join()` trong thread HTTP blocking vẫn có thể gây cạn thread. **Lợi ích async phụ thuộc cả đường gọi, không chỉ class cache.**

## 6. Một key, nhiều caller: single-flight tại cache instance

Ví dụ có ba request đến cùng key K trong lúc nguồn chậm 200 ms:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant R3 as Request C
    participant Cache as Caffeine AsyncCache
    participant Pool as Loader pool
    participant DB as Database
    R1->>Cache: get(K, loader)
    Cache->>Pool: Khởi tạo một future nạp K
    R2->>Cache: get(K, loader)
    Cache-->>R2: Future đang pending
    R3->>Cache: get(K, loader)
    Cache-->>R3: Future đang pending
    Pool->>DB: SELECT K
    DB-->>Pool: v42
    Pool->>Cache: Hoàn tất future
    Cache-->>R1: v42
    Cache-->>R2: v42
    Cache-->>R3: v42
~~~

Đây là **request coalescing / single-flight** theo key trong cùng một cache. Nó giảm số lần truy vấn nguồn khi nhiều request cùng miss. Tuy nhiên cần lưu ý:

1. **Không phải lock toàn cluster.** Nếu có 8 JVM, mỗi JVM có một Caffeine cache, vẫn có thể có 8 loader cùng key.
2. Một key khác K2 có thể load song song với K1; không nên dùng global lock cho mọi miss.
3. Một future lỗi được chia sẻ có thể làm nhiều caller nhận cùng lỗi; không được chuyển thành NOT_FOUND.
4. Nếu value được load từ replica cũ, chia sẻ kết quả đó chỉ giúp giảm QPS, **không khiến value trở nên đúng hơn**.
5. Nếu caller tự `cancel()` future dùng chung, điều đó có thể ảnh hưởng những caller khác; phải tách deadline/cancellation của request với future cache.

### 6.1. Vì sao getIfPresent rồi load rồi put không đủ?

~~~java
CompletableFuture<CourseView> f = cache.getIfPresent(key);
if (f == null) {
    f = CompletableFuture.supplyAsync(() -> repository.load(key), pool);
    cache.put(key, f);
}
return f;
~~~

Đây là **anti-pattern minh họa**: giữa `getIfPresent` và `put`, nhiều thread có thể đều thấy miss rồi khởi động nhiều loader. Nên dùng API lookup+compute nguyên tử `cache.get(key, mappingFunction)` hoặc một cơ chế single-flight đã được kiểm chứng.

### 6.2. Single-flight không tự giới hạn tổng số key đang tải

Nếu 5.000 key khác nhau cùng miss, có thể cần 5.000 futures/tasks dù mỗi key chỉ có một loader. `maximumSize(20_000)` không phải bảo đảm “tối đa 20 lượt JDBC đang chạy”. Cần một **bulkhead/concurrency limit** cho source, queue có giới hạn và deadline.

## 7. Thiết kế CompletableFuture từ đầu đến cuối

Một endpoint không chặn thường làm các bước:

~~~text
HTTP handler
  -> cache.get(key)
  -> thenApply(map/transform)
  -> whenComplete(observe outcome)
  -> hoàn tất HTTP response khi future kết thúc
~~~

Ví dụ khái niệm:

~~~java
public CompletableFuture<CourseResponse> findCourse(
        long tenantId, long courseId, String locale) {
    String key = canonicalKey(tenantId, courseId, locale);
    return asyncCache.get(key)
        .thenApply(view -> CourseResponse.from(view));
}
~~~

Mã minh họa giả định `asyncCache` là `AsyncLoadingCache` và `canonicalKey` được khai báo. Nếu dùng Spring MVC, hỗ trợ async return type tùy controller/framework; với reactive stack, nên compose `Mono.fromFuture(...)`/adapter phù hợp thay vì `block()` trên event loop.

### 7.1. thenApply so với thenCompose

~~~java
CompletableFuture<CourseView> course = cache.get(key);

// Mapping đồng bộ, không sinh future lồng nhau:
CompletableFuture<CourseSummary> summary =
    course.thenApply(CourseSummary::from);

// Hàm tiếp theo cũng bất đồng bộ:
CompletableFuture<CourseDetails> details =
    course.thenCompose(view -> relatedService.loadDetailsAsync(view));
~~~

`thenApply` biến `V → U`; `thenCompose` làm phẳng `V → CompletionStage<U>`. Một lỗi phổ biến là dùng `thenApply` với hàm trả future, tạo `CompletableFuture<CompletableFuture<U>>` rồi quên xử lý lỗi/timing của future bên trong.

### 7.2. Callback có thể chạy ở thread nào?

Một callback `thenApply` không có hậu tố `Async` thường có thể chạy trên thread hoàn thành future hoặc thread đăng ký nếu future đã hoàn tất; không nên đặt công việc blocking nặng trong callback đó. Với bước cần I/O/CPU đáng kể, chọn executor phù hợp hoặc dùng API async thật.

### 7.3. Không được để exception biến mất

~~~java
return cache.get(key)
    .whenComplete((value, error) -> {
        if (error != null) {
            metrics.increment("course_load_failed");
        } else {
            metrics.increment("course_load_completed");
        }
    });
~~~

`whenComplete` thích hợp ghi nhận kết quả; bản thân nó **không mặc định chữa lỗi**. Muốn fallback/ánh xạ HTTP error, dùng một stage xử lý exception có mục đích. Không viết `exceptionally(error -> null)` rồi để null bị hiểu là “không có khóa học”.

## 8. Timeout và cancellation: bảo vệ từng request, không phá shared future

Giả sử cache đang nạp K trong 500 ms. Request A có deadline 100 ms, request B còn 800 ms. Nếu A gọi trực tiếp:

~~~java
cache.get(key).orTimeout(100, TimeUnit.MILLISECONDS);
~~~

thì `orTimeout` **biến đổi chính CompletableFuture được gọi**, và future đó có thể đang được các caller dùng chung qua Caffeine. Khi A hết hạn, nó có thể làm future shared hoàn tất lỗi và ảnh hưởng B, thậm chí ảnh hưởng entry cache.

### 8.1. Tạo future riêng cho thời hạn request

~~~java
CompletableFuture<CourseView> sharedLoad = cache.get(key);

// Derived future: timeout ở đây không mutate sharedLoad.
CompletableFuture<CourseView> requestResult =
    sharedLoad.thenApply(view -> view)
        .orTimeout(100, TimeUnit.MILLISECONDS);

return requestResult;
~~~

Hoặc dùng `copy()`/adapter tùy Java version. Đoạn này chỉ tách **timeout của người chờ**; việc timeout không tự hủy JDBC đang chạy trong loader. Phải đặt query timeout, HTTP timeout hoặc cancellation phù hợp **ở chính nguồn** để ngăn tác vụ bị treo.

### 8.2. Không cancel shared future vì một client ngắt kết nối

~~~text
Client A disconnect
  -> request A kết thúc / derived future cancelled
  -> shared loader K vẫn có thể phục vụ Client B
~~~

Nếu framework tự propagate cancellation, kiểm tra integration để không vô tình hủy future cache shared. Ngược lại, khi toàn bộ hệ thống shutdown hoặc loader hết deadline thực, có thể có policy hủy có kiểm soát, nhưng phải tôn trọng trạng thái nguồn và cleanup.

### 8.3. Deadline nhiều tầng

| Giới hạn | Áp dụng tại đâu | Mục đích |
| --- | --- | --- |
| **Client/request deadline** | Derived future | Tránh request chờ vô hạn |
| **Loader deadline** | Future nguồn hoặc I/O operation | Ngăn loader bị treo lâu |
| **DB statement/connection timeout** | JDBC/driver/pool | Bảo vệ thread, connection |
| **Queue wait limit** | ThreadPoolExecutor/bulkhead | Tránh backlog phình vô hạn |
| **Redis read timeout** | Redis client | Không giữ caller khi L2 lỗi |
| **Retry budget** | Toàn pipeline | Tránh retry storm sau một miss |

Thời gian chờ còn lại của request nên được truyền xuyên những call phụ thuộc; không cộng các timeout 200 ms qua 5 tầng thành request kéo dài hơn một giây ngoài dự kiến.

## 9. Executor: nền tảng thực sự của async loading

Đưa JDBC blocking sang `ForkJoinPool.commonPool()` theo mặc định có thể cạnh tranh với các tác vụ CPU khác và khó quan sát áp lực. Một loader pool riêng có **queue hữu hạn** dễ quản lý hơn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService loaderPool = new ThreadPoolExecutor(
    8,                       // core pool size
    16,                      // max pool size
    30, TimeUnit.SECONDS,    // keep alive
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Đây chỉ là **kích thước minh họa**; phải chọn theo DB connection pool, source capacity, thời gian tải, traffic và SLO. `AbortPolicy` từ chối khi queue/pool không nhận thêm việc; hãy chuyển điều đó thành phản hồi overload/fallback có kiểm soát, không âm thầm chạy loader trên thread request.

### 9.1. Vì sao CallerRunsPolicy có thể nguy hiểm?

`CallerRunsPolicy` có thể thực thi task ngay trên thread gọi khi pool quá tải. Nếu thread gọi là event loop hoặc HTTP request thread, tác vụ JDBC blocking sẽ **chặn chính thread mà thiết kế async muốn bảo vệ**. Chính sách rejection phải được chọn có hiểu đường gọi, không chỉ vì nó tránh exception.

### 9.2. Liên hệ DB connection pool

Nếu HikariCP chỉ có 10 connection và loaderPool mở 200 tác vụ JDBC đồng thời, nhiều tác vụ sẽ xếp hàng tại connection pool. Tăng thread không tự tăng DB capacity, đôi khi làm p99 tệ hơn. Hãy cân bằng:

~~~text
Max active DB loads <= ngân sách kết nối và sức chịu tải nguồn
Queue length         <= giới hạn có thể chờ trong SLO
Wait time            <= request/source deadline
~~~

### 9.3. Executor của Caffeine không phải toàn bộ chi phí nguồn

`Caffeine.newBuilder().executor(pool)` xác định executor cho những tác vụ Caffeine cần chạy bất đồng bộ theo API. Nếu loader tự gọi `CompletableFuture.supplyAsync(..., otherPool)`, công việc sẽ chạy trên `otherPool`; phải instrument **đúng pool thực tế**, không chỉ pool cấu hình trên builder.

### 9.4. Shutdown có chủ đích

Khi JVM dừng, loader pool và DB connections cần được đóng theo lifecycle của ứng dụng. Futures đang pending có thể hoàn tất lỗi; request cần cách nhận lỗi rõ ràng. Không tạo một `newFixedThreadPool` cho mỗi request, vì sẽ khiến số thread tăng không kiểm soát.

## 10. Khi loader hoàn tất lỗi hoặc trả null

Một lần đọc nguồn có thể có kết quả:

| Kết quả nguồn | Ý nghĩa cache | Hướng xử lý |
| --- | --- | --- |
| Trả DTO hợp lệ | Cache positive entry | Kiểm tra version/scope, đưa vào cache |
| Xác nhận không tồn tại | Có thể cache negative sentinel riêng | TTL ngắn, invalidation khi CREATE |
| Timeout/503/connection loss | **Lỗi tạm thời**, không phải NOT_FOUND | Future hoàn tất lỗi, fallback/retry có giới hạn |
| Lỗi deserialize/contract | Cache/source protocol error | Ghi metric, không giấu thành null |
| Trả `null` từ loader | Không phải value cache bình thường | Phân biệt rõ absent, tránh lẫn missing/error |
| Bị từ chối quyền | Authorization quyết định theo principal | Không cache chung như object không tồn tại |

Với Caffeine async loading, future hoàn tất lỗi hoặc không có value thành công không phải một positive cache entry bền vững; Caffeine có cơ chế loại bỏ những entry nạp thất bại theo API. Tuy vậy, cần thử hành vi cụ thể của version và đường đặt future (`get`/`put`/loader) vì timing cleanup có thể ảnh hưởng quan sát tức thời. Đừng tự viết cache lỗi lâu dài mà không định nghĩa negative policy.

### 10.1. Negative cache nên dùng kiểu kết quả rõ

Thay vì trả null cho cả “không có bản ghi” và “không đọc được nguồn”, có thể dùng:

~~~java
sealed interface LookupResult<T>
    permits LookupFound, LookupNotFound {}

record LookupFound<T>(T value) implements LookupResult<T> {}
record LookupNotFound<T>() implements LookupResult<T> {}
~~~

Đây là ví dụ Java 17+; ở code thực tế cần định nghĩa type và cách serialize tương ứng. Future lỗi vẫn phải là **exceptional completion**, không được biến thành `LookupNotFound`. Negative entry cần TTL riêng và phải bị invalidate nếu object được tạo sau đó.

### 10.2. Retry phải có ngân sách

Không viết:

~~~text
catch error:
    return cache.get(key)  # retry ngay, không giới hạn
~~~

Một loader lỗi và mọi caller retry đồng thời có thể tạo stampede tệ hơn ban đầu. Retry phải có số lần tối đa, exponential backoff/jitter khi phù hợp, một tổng deadline và cân nhắc circuit breaker/bulkhead. Không retry vô điều kiện các lỗi 400/403 hoặc lỗi validation.

## 11. TTL, expiration và refresh khi dùng AsyncLoadingCache

Caffeine có nhiều policy độc lập:

- `expireAfterWrite`: entry không còn hợp lệ sau tuổi viết/load theo ngữ nghĩa provider.
- `expireAfterAccess`: hạn dựa trên lần truy cập, có thể giữ hot key lâu hơn.
- `maximumSize`/`maximumWeight`: eviction để kiểm soát working set.
- `refreshAfterWrite`: entry của loading cache **đủ điều kiện làm mới** sau một khoảng, khác hẳn việc bắt buộc expire ngay.

### 11.1. Ví dụ refresh đủ điều kiện theo tuổi

~~~java
AsyncLoadingCache<String, CourseView> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(45))
        .expireAfterWrite(Duration.ofMinutes(2))
        .executor(loaderPool)
        .buildAsync((String key, Executor executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadByCanonicalKey(key), executor));
~~~

`refreshAfterWrite` không mặc định có một scheduler quét tất cả entry và refresh đúng giây thứ 45. Theo cách hoạt động thông dụng, **lượt truy cập khi entry đủ tuổi** có thể kích hoạt refresh. Trong lúc refresh, loader cache có thể tiếp tục trả value đã có nếu policy Caffeine cho phép; nếu entry đã hết hạn thực sự, đọc có thể thành miss và phải chờ nạp mới. Cần kiểm tra hành vi phiên bản/provider nếu business dựa vào một điểm thời gian chính xác.

### 11.2. Refresh không phải reload-on-miss

~~~text
Entry absent                  -> load mới, caller chờ future
Entry còn và eligible refresh -> có thể trả entry cũ, kích hoạt refresh
Entry hard-expired            -> không được phục vụ entry cũ theo policy
~~~

**Chỉ gọi `cache.get(key)` không có nghĩa luôn chạy loader**; với hit còn phù hợp, nhiều request không phải đọc nguồn. Ngược lại, một entry bị eviction vì maximumSize có thể miss **trước** khi tới TTL.

### 11.3. Soft TTL và business hard cutoff

Ví dụ metadata khóa học có envelope:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "hardExpiresAt": "2026-01-12T09:03:00Z",
  "value": {
    "title": "Thiết kế cache"
  }
}
~~~

Business có thể cho phép **stale-while-revalidate** (SWR) với dữ liệu công khai trong cửa sổ ngắn; `hardExpiresAt` cấm trả value quá tuổi dù cache vẫn còn giữ future thành công. Caffeine `refreshAfterWrite` và `expireAfterWrite` có ngữ nghĩa nhà cung cấp, không tự tạo đầy đủ SWR/SIE policy với quyền, lỗi nguồn và deadline này.

### 11.4. Refresh thất bại

Khi refresh gặp timeout, không reset `loadedAt` hoặc hard deadline của value cũ. Một số policy/provider có thể giữ entry cũ khi refresh lỗi; ứng dụng vẫn phải kiểm tra tuổi nguồn và xem có được serve stale hay không. Đừng biến mọi exception thành một value cũ có TTL mới. Nếu quá cutoff, trả lỗi hoặc load nguồn đủ mới theo hợp đồng.

### 11.5. Refresh một key có thể tự tạo tải nguồn

Với 8 instance, mỗi instance có một `AsyncLoadingCache` riêng, cùng key K có thể được refresh 8 lần khi đủ tuổi. Cần đo tổng load xuyên JVM, chứ không mặc định `AsyncLoadingCache` đã điều phối cả cluster.

## 12. Caffeine AsyncCache không phải distributed cache

~~~mermaid
flowchart TD
    C["API request"] --> L1["AsyncLoadingCache L1 trong JVM"]
    L1 -->|"Hit / pending future"| R["Response qua CompletionStage"]
    L1 -->|"Miss"| L2["Redis L2 dùng chung"]
    L2 -->|"Hit"| L1
    L2 -->|"Miss"| DB["DB / nguồn dữ liệu"]
    DB --> L2
~~~

Một `AsyncLoadingCache` trong JVM A **không chia sẻ future** với JVM B. Khi Redis L2 cũng miss, A và B có thể cùng load DB. Đây là giới hạn của single-flight cục bộ.

### 12.1. L1 có thể giữ object, L2 giữ bytes

| Tầng | Đặc điểm | Điều cần đo |
| --- | --- | --- |
| **Caffeine Async L1** | Future và object local, không network GET | Hit/miss, pending loads, heap, GC, executor |
| **Redis L2** | Value bytes qua mạng, dùng chung nhiều instance | RTT, serialization, memory, TTL, timeout |
| **DB/source** | Dữ liệu có thẩm quyền hoặc replica | Source QPS, pool wait, source version/lag |

Nếu Redis có v42, Caffeine L1 ở instance khác vẫn có thể giữ v41. **Redis DEL không tự xóa các L1**; phải có invalidation fan-out, TTL dự phòng, generation/resync hoặc kiểm tra consistency theo nhu cầu.

### 12.2. Không giữ pending future ngoài kiểm soát

Một async load không hoàn thành có thể khiến future tồn tại và nhiều caller tiếp tục chờ. Bảo vệ với source timeout, queue limit, request deadline và giám sát **in-flight loads**, không chỉ `maximumSize`. Cache hit ratio không phản ánh số task đang bị kẹt hoặc connection pool đang đợi.

### 12.3. Ví dụ loader kết hợp Redis và DB

~~~text
loadAsync(key):
    return redis.getAsync(key)
      .thenCompose(bytes ->
          if bytes exists and envelopeUsable(bytes):
              return completedFuture(decode(bytes))
          else:
              return loadSourceAsync(key)
                  .thenCompose(value ->
                      safePublishToRedisAsync(key, value)
                        .handle((ignored, cacheError) -> value)))
~~~

Đây là mã giả. Trong thực tế phải giữ **sourceVersion, loadedAt, hard cutoff**, không âm thầm bỏ qua lỗi nếu việc publish/validation cần cho consistency mạnh. Nếu Redis GET lỗi, fallback tới DB phải nằm trong **source concurrency budget**; không coi lỗi Redis là “key không tồn tại” về mặt nghiệp vụ.

## 13. Spring Cache và AsyncLoadingCache

`@Cacheable` làm việc qua `CacheManager` và một cache abstraction; nó không tự biến mọi method thành Caffeine `AsyncLoadingCache`. Với ứng dụng Spring, có hai hướng:

1. Dùng **Caffeine API trực tiếp** trong một service có loader/CompletableFuture rõ, kiểm soát exact Caffeine semantics.
2. Dùng **Spring Cache abstraction** nếu Spring Framework/CacheManager version đang triển khai hỗ trợ asynchronous retrieval/result adaptation phù hợp.

### 13.1. Ví dụ Caffeine qua service Spring

~~~java
@Service
public class CourseReadService {
    private final AsyncLoadingCache<String, CourseView> cache;

    public CourseReadService(
            CourseRepository repository, Executor loaderPool) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .executor(loaderPool)
            .buildAsync((String key, Executor executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadByCanonicalKey(key), executor));
    }

    public CompletableFuture<CourseView> findAsync(String key) {
        return cache.get(key);
    }
}
~~~

Ví dụ giả định `Executor loaderPool` được khai báo là bean đúng cách và Caffeine phụ thuộc đúng version. Tránh khởi tạo một thread pool mới theo mỗi request. Nếu một request có deadline riêng, lấy **derived future** trước khi áp timeout thay vì mutate `cache.get(key)` dùng chung.

### 13.2. @Cacheable với CompletableFuture

Một số phiên bản Spring Framework hiện đại (từ 6.1) hỗ trợ cache-aware adaptation cho `CompletableFuture` và một số kiểu reactive khi provider có khả năng phù hợp. Với `CaffeineCacheManager`, các chế độ async như `setAsyncCacheMode(true)` phụ thuộc phiên bản và cấu hình. Cần xác nhận **Spring Framework, Spring Boot, CacheManager, Cache.retrieve và semantics sync=true** trên dự án thật.

Ví dụ minh họa ý tưởng một method trả future:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    sync = true
)
public CompletableFuture<CourseView> findAsync(
        long tenantId, String locale, long courseId) {
    return CompletableFuture.supplyAsync(
        () -> repository.loadPublic(tenantId, courseId, locale),
        loaderPool);
}
~~~

**Không copy ví dụ vào ứng dụng rồi mặc định nó dùng Caffeine AsyncLoadingCache.** Spring Cache dùng cache mà manager cung cấp; có provider triển khai async retrieval khác nhau. Chỉ có **Caffeine API trực tiếp** hoặc cấu hình custom được kiểm tra mới đảm bảo semantics tương ứng với `buildAsync(loader)`.

### 13.3. Hai bẫy về proxy và transaction

- **Self-invocation:** gọi `this.findAsync(...)` từ một method khác trong cùng bean có thể bỏ qua interceptor `@Cacheable` ở cấu hình Spring proxy thông thường.
- **Transaction context:** đưa JDBC sang thread `supplyAsync` không tự chuyển `@Transactional`, persistence context, principal hay request ThreadLocal sang thread đó. Transaction được quản lý theo thread; phải mở boundary phù hợp trong worker/source service hoặc dùng công nghệ async transaction-aware đúng. Không gọi JPA entity lazy-loading ngoài transaction rồi ngạc nhiên khi thất bại.

### 13.4. Redis và CompositeCacheManager

Khi kết hợp Caffeine L1 và Redis L2, `CompositeCacheManager` thông thường **tìm manager có cache theo tên**, không tự hiện thực `L1 miss → L2 hit → fill L1`. Muốn pipeline nhiều tầng, cần service/decorator có hợp đồng rõ; async cache local chỉ là một mảnh của pipeline đó.

## 14. Kết quả đến muộn: invalidation và stale fill

Single-flight và future không biết database đã đổi khi loader đang chạy. Ví dụ:

~~~mermaid
sequenceDiagram
    participant R as Reader AsyncLoader A
    participant DB as Primary DB
    participant W as Writer
    participant Cache as Caffeine / Redis
    R->>DB: Load course v41
    Note over R: Future chưa hoàn tất
    W->>DB: UPDATE course, COMMIT v42
    W->>Cache: Invalidate / bump generation
    R->>Cache: Complete future với v41
    Note over Cache: Cần chặn v41 sống lại sau invalidation
~~~

Ngay cả khi `cache.invalidate(key)` được gọi, loader A vẫn có thể đang giữ value v41 ở phía ngoài cache, hoặc một pipeline manual `put`/Redis SET có thể hoàn tất sau invalidation. **Không được suy rằng một async future hoàn tất sau commit sẽ tự hợp lệ.**

### 14.1. Ba cơ chế khác nhau

| Vấn đề | Cách kiểm soát | Không thể thay bằng |
| --- | --- | --- |
| Nhiều request cùng load K | Per-key single-flight | TTL dài |
| Loader cũ ghi đè value mới | `sourceVersion` + compare-and-set nguyên tử, fencing | Chỉ có owner token của lock |
| Loader cũ ghi vào **key trống sau invalidation** | Generation/epoch hoặc minVersion/nguồn đủ mới | Chỉ so version với entry hiện có |

### 14.2. Một policy loader có version

~~~text
asyncLoad(key, requiredMinVersion):
    loaded = readSourceMeetingVersion(key, requiredMinVersion)
    if loaded.version < requiredMinVersion:
        return CONSISTENCY_NOT_SATISFIED
    return loaded

publish(key, loaded, generationAtStart):
    if generationAtStart != currentGeneration(key):
        REJECT_OLD_GENERATION
    else if loaded.version < currentMinimumSourceVersion(key):
        REJECT_STALE_SOURCE
    else:
        atomicConditionalStore(key, loaded)
~~~

Đây là ý tưởng thiết kế, không phải API Caffeine mặc định. Đối với một Redis L2 phân tán, kiểm tra/ghi cần nguyên tử trên backend có thẩm quyền. Trong Caffeine local, callback riêng có thể vẫn chạy sau khi key bị invalidate; application-level version/generation và chính sách response phải được thiết kế tường minh.

### 14.3. Cache write trước commit có thể lộ dữ liệu chưa commit

Một transaction thay đổi giá/khả năng truy cập ở DB nhưng lại đưa value mới vào cache trước `COMMIT` có thể khiến request khác thấy trạng thái chưa commit. Nếu DB rollback, cache không tự rollback. Đường thông thường là **commit nguồn → invalidate/refresh có kiểm soát**; với event tin cậy có thể dùng transactional outbox. Nhưng after-commit evict vẫn cần bảo vệ stale fill từ loader đã đọc snapshot cũ.

## 15. Read replica lag và tính nhất quán khi nạp bất đồng bộ

Một loader async có thể nạp từ read replica chậm:

~~~text
T0: Primary có course version 42.
T1: Writer COMMIT version 43 trên primary.
T2: Redis/Caffeine entry cũ bị invalidate.
T3: Async loader GET từ replica vẫn đang ở v42.
T4: Async cache được điền v42, TTL mới 120s.
T5: Replica bắt kịp v43 sau 1 giây.
~~~

Đây không phải lỗi do Caffeine dùng future. Nguồn đọc chưa đủ mới, và cache đã **khuếch đại replication lag ngắn thành stale dài**.

### 15.1. Các mức hợp đồng khác nhau

- **Eventual consistency:** metadata công khai có thể cho phép độ cũ đo được, với TTL và SLO rõ.
- **Read-your-writes:** sau mutation, client gửi `minSourceVersion=43`; cache hit/loader v42 không được thỏa yêu cầu này.
- **Monotonic reads:** một client đã thấy v43 không được thấy v42 ở lần đọc sau nếu hợp đồng yêu cầu.
- **Quyền truy cập, tồn kho/checkout:** quyết định quan trọng phải đọc/kiểm tra tại nguồn đủ tin cậy, không dựa vào future stale từ cache.

### 15.2. Nguồn đọc có thẩm quyền

Có thể đọc primary cho request yêu cầu phiên bản mới, hoặc chờ replica đã replay tới commit watermark tương ứng với một giới hạn timeout rồi fallback. Với một object có `sourceVersion`, kiểm tra version; với query nhiều hàng, version của một hàng **không chứng minh snapshot tổng hợp**. Một loader được đồng bộ rất tốt nhưng đọc nguồn sai freshness vẫn cho kết quả sai.

## 16. AsyncCache và negative caching

Một future trả về `null` hoặc hoàn tất lỗi không phải lựa chọn tốt để diễn đạt “đối tượng được xác nhận không tồn tại”.

~~~text
Source:
  SELECT thành công, 0 dòng        -> CONFIRMED_NOT_FOUND
  DB timeout / Redis unavailable  -> TRANSIENT_ERROR
  Replica chưa replay CREATE      -> CÓ THỂ LÀ SNAPSHOT CŨ
  Không có quyền                 -> AUTHORIZATION_DECISION
~~~

Nếu business cho phép negative caching, dùng kiểu kết quả rõ và TTL negative riêng (ví dụ 10 giây thay vì 120 giây cho positive entry). Cần invalidate negative cache sau CREATE/RESTORE; không cache 403 được che bằng 404 thành sentinel chia sẻ với mọi user.

### 16.1. Lỗi nguồn không được biến thành cache hit âm tính

Đoạn code nguy hiểm:

~~~java
return repository.loadAsync(key)
    .exceptionally(error -> null); // Lỗi nguồn bị ngụy trang thành không có
~~~

Hành vi đúng: future lỗi vẫn mang exceptional completion; tầng HTTP/ nghiệp vụ quyết định retry, overload, stale-if-error **có giới hạn** hoặc lỗi. Đừng ghi lỗi 503 vào cache như đối tượng không tồn tại.

## 17. Hiệu năng: số lượt load, latency và chi phí thread

Giả sử key K nhận `1.200 requests/s` và một lần load DB mất `100 ms`. Nếu không coalescing, số request có thể rơi vào cửa sổ miss xấp xỉ:

~~~text
1.200 requests/s × 0,100 s ≈ 120 request
~~~

Đây là ước lượng theo arrival rate trung bình, không tính burst/queue. Một `AsyncCache` có thể giảm **số loader trùng cho K trong một JVM**, nhưng các caller vẫn chờ cùng tương lai. Nếu source chậm lên 500 ms do quá tải, số waiter có thể tăng nhanh. Với 8 JVM, local single-flight vẫn có thể cho tối đa khoảng 8 loader cùng K nếu phân phối đều và cùng miss L2.

### 17.1. Async cải thiện điều gì và không cải thiện điều gì?

| Chỉ tiêu | Khả năng cải thiện | Điều kiện |
| --- | --- | --- |
| Thread HTTP bị giữ chờ | Có thể giảm mạnh | Framework thực sự hỗ trợ completion async |
| Source loads trùng cùng key | Có thể giảm | Dùng `get`/loader nguyên tử, không tự get/put rời rạc |
| Database query duration | **Không tự giảm** | Phải tối ưu query/index/source |
| Redis RTT | **Không tự giảm** | Có L2/driver network và connection tuning riêng |
| API p99 | Có thể cải thiện hoặc tệ hơn | Executor/queue/timeout/GC phải được đo |
| Heap | Có thể tăng vì future/queue/in-flight | Giới hạn pending tasks và maximumSize |
| Tính nhất quán | Không tự cải thiện | TTL/version/invalidation/nguồn đúng |

### 17.2. Chi phí của futures và callbacks

Mỗi future/callback có metadata, reference tới closure, request context và các dependent stages. Nếu 50.000 requests cùng chờ một loader nhưng mỗi request tạo nhiều stage, memory có thể tăng đáng kể. Hãy đo allocation, pending stages, request concurrency, queue và heap, không chỉ Caffeine cache size.

## 18. Metrics cần có

| Metric logic | Nhóm/đơn vị | Câu hỏi |
| --- | --- | --- |
| `caffeine_lookup_total` | hit/miss theo cache | Có bao nhiêu request tránh load? |
| `caffeine_load_total` | success/failure theo cache | Nguồn có lỗi, retry không? |
| `caffeine_load_duration_seconds` | p50/p95/p99 | Một loader mất bao lâu? |
| `async_inflight_keys` | Số unique keys đang load | Có nhiều key đồng thời miss? |
| `async_waiters_total` | Số caller đang chờ | Một key hot làm phình waiter? |
| `async_coalesced_total` | Số lượt chia sẻ loader | Single-flight có tác dụng không? |
| `loader_executor_active_threads` | Số thread | Pool có bão hòa? |
| `loader_executor_queue_depth` | Queue length | Có backlog? |
| `loader_rejected_total` | Count | Nguồn load bị từ chối vì overload? |
| `request_timeout_total` | Count theo endpoint | Deadline người dùng có hợp lý? |
| `source_db_reads_total` | QPS/primary/replica | Load trùng đã giảm? |
| `redis_get_duration_seconds` | p95/p99/timeout | L2 có gây bottleneck? |
| `stale_fill_rejected_total` | Count | Có loader cũ sau mutation? |
| `cache_eviction_total` | size/TTL nếu provider có cause | Memory/TTL đang tác động thế nào? |
| `jvm_gc_pause_seconds` | p95/p99 GC | Heap/future có làm GC xấu? |
| `api_request_duration_seconds` | p50/p95/p99 và lỗi | Người dùng có được lợi? |

Tên metric minh họa. Caffeine `recordStats()` và Micrometer/JFR/OpenTelemetry có thể hỗ trợ một phần, nhưng **không mặc định có mọi số như số waiter, số in-flight future hoặc nguyên nhân timeout**. Những metric đó cần instrumentation riêng. Không đưa raw cache key/user ID/token vào metric label cardinality cao; dùng trace lấy mẫu và masking nếu cần debug hot key.

### 18.1. Đo latency đúng tầng

~~~text
request_duration
  = time từ HTTP vào đến response hoàn tất

cache_hit_latency
  = lookup + mapping/serialization nếu có

loader_duration
  = từ bắt đầu thực sự load nguồn tới complete

queue_wait
  = thời gian task nằm trong executor queue
~~~

Không cộng riêng p99 của các thành phần thành p99 API; phải đo end-to-end với concurrency và arrival pattern đại diện. Một future trả ngay cho caller **không có nghĩa response latency bằng 0**.

## 19. Kiểm thử AsyncCache bằng future có thể điều khiển

Muốn xác minh single-flight, tốt hơn dùng một `CompletableFuture` chưa complete rồi cho nhiều request cùng get, thay vì dựa hoàn toàn vào `Thread.sleep()`.

### 19.1. Unit test single-flight theo key

~~~java
import com.github.benmanes.caffeine.cache.AsyncCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void manyLookupsShareOneLoadForSameKey() {
    AsyncCache<String, String> cache = Caffeine.newBuilder().buildAsync();
    AtomicInteger loadCalls = new AtomicInteger();
    CompletableFuture<String> gate = new CompletableFuture<>();

    List<CompletableFuture<String>> pending =
        IntStream.range(0, 100)
            .mapToObj(i -> cache.get("K", (key, executor) -> {
                loadCalls.incrementAndGet();
                return gate;
            }))
            .toList();

    assertEquals(1, loadCalls.get());
    assertTrue(pending.stream().noneMatch(CompletableFuture::isDone));

    gate.complete("v42");
    CompletableFuture.allOf(
        pending.toArray(new CompletableFuture<?>[0])).join();
    assertTrue(pending.stream().allMatch(f -> f.join().equals("v42")));
}
~~~

Đây là kiểm tra nhiều lookup khi **một load vẫn pending**, không phải stress test 100 threads chạy đúng cùng microsecond. Nó chứng minh ứng dụng không khởi tạo 100 loader cho cùng key trong scenario được mô phỏng. Cần thêm test multi-thread với barrier để xác minh đường đồng thời thực, và test các key khác nhau vẫn có thể nạp song song.

### 19.2. Test timeout không phá future dùng chung

~~~text
SETUP:
  Loader K trả về một future pending.
  Request A chờ tối đa 20 ms qua derived stage.
  Request B chờ tối đa 200 ms qua derived stage.

ASSERT:
  A nhận timeout theo deadline của A.
  Shared loader K vẫn pending, không bị complete exceptionally do A.
  Complete loader bằng v42 sau 50 ms.
  B nhận v42.
  Cache vẫn giữ value theo policy.
~~~

Không áp `orTimeout()` trực tiếp trên future gốc trong test; nếu làm, test phải chứng minh lỗi lan sang B để nhận diện anti-pattern. Dùng clock/latch hoặc scheduler điều khiển để test không phụ thuộc `sleep` quá sát thời điểm.

### 19.3. Ma trận test lỗi và concurrency

| Ca | Dàn dựng | Kỳ vọng |
| --- | --- | --- |
| Cache hit đã complete | K có value v42 | Không gọi source; future hoàn tất hợp lệ |
| Pending same-key lookup | 100 GET K trước khi loader complete | Một loader trong cùng cache instance |
| Two independent keys | K1/K2 cùng miss | Không có global lock làm chúng chặn vô cớ |
| Loader exceptional completion | DB timeout | Waiters nhận lỗi; cache không lưu lỗi như NOT_FOUND |
| Source returns no row | Nguồn xác nhận không có | Negative policy riêng, không lẫn timeout |
| Caller timeout | A deadline ngắn, B dài | A không mutate shared future của B |
| Caller cancellation | A disconnect | B vẫn nhận kết quả nếu loader còn hữu ích |
| Executor queue full | Bounded pool bão hòa | Có rejection/backpressure rõ, không block event loop |
| JDBC thread blocking | Source giữ connection 300 ms | Đo pool wait và số active threads |
| Refresh eligible | Entry tới ngưỡng refresh | Refresh theo API, hard cutoff không sai |
| Refresh failure | Nguồn lỗi tạm thời | Không gia hạn value cũ vô hạn |
| Async stale fill | Loader A v41, writer commit v42/evict | Không publish/serve v41 trái freshness SLO |
| Replica lag | Replica v41, primary v42 | Request minVersion=42 không nhận v41 |
| Redis L2 outage | Local miss, L2 unavailable | DB bulkhead/deadline hoạt động |
| Multi-instance burst | 8 JVM cùng miss key K | Local coalescing không bị nhầm là distributed lock |
| Tenant mismatch | Hai tenant cùng course ID | Không gộp future và cache sai phạm vi |
| Spring proxy call | Method tự gọi từ cùng bean | Test phát hiện interceptor bị bỏ qua |
| Transaction context | Async worker đọc JPA ngoài thread request | Có transaction đúng hoặc lỗi được phát hiện |
| JVM shutdown | Loader pool đóng khi còn pending | Future/HTTP lỗi rõ và cleanup |
| Large volume of unique keys | 10.000 keys miss | Source QPS và memory/pool trong giới hạn |

### 19.4. Test tích hợp với provider thật

Khi dùng Caffeine L1 + Redis L2 + PostgreSQL, chỉ mock repository chưa đủ để thấy các race qua network, Redis timeout, replica lag hoặc source transaction. Dùng môi trường tích hợp có hai request/connection nguồn độc lập và barrier để đặt mutation **giữa** thời điểm loader đọc version và future hoàn tất, rồi kiểm tra cache sau invalidation.

## 20. Bài tập tình huống

Một nền tảng học trực tuyến có:

- 8 instance Spring Boot, mỗi instance dùng Caffeine L1.
- Redis L2 dùng chung; PostgreSQL primary nhận update, replica phục vụ phần lớn cache misses.
- API `GET /courses/735` nhận **1.200 request/giây**.
- Mỗi source load mất khoảng **100 ms**, có lúc tăng lên 450 ms.
- `CourseView` hiện được nạp bằng `LoadingCache` đồng bộ từ JDBC.
- Nhóm muốn chuyển sang `AsyncLoadingCache` và giữ nguyên TTL 120 giây.
- Sau một lần admin sửa khóa học, primary commit v43 nhưng replica còn v42 trong 1,5 giây.
- Một số client yêu cầu **read-your-writes**, phải thấy tối thiểu v43.

Nhóm đề xuất:

1. Dùng `Caffeine.newBuilder().buildAsync(key -> repository.load(key))` rồi `join()` ngay trong controller.
2. Để tất cả JDBC loaders chạy trên common pool.
3. Áp `orTimeout(100ms)` trực tiếp lên `cache.get(key)`.
4. Cho rằng async local sẽ bảo đảm một loader trên cả 8 JVM.
5. Khi Redis miss, đọc replica rồi put value vô điều kiện.
6. Chỉ đo hit ratio trước và sau.

**Câu hỏi:**

1. Chuyển sang async nhưng gọi `join()` ở controller có giúp không giữ thread chờ không?
2. Với `1.200 req/s` và `100 ms`, có thể có khoảng bao nhiêu request rơi vào một cửa sổ miss nếu không gộp tải?
3. Chọn `AsyncCache` hay `AsyncLoadingCache` cho projection cố định này? Vì sao?
4. Tại sao cần executor dành riêng cho JDBC blocking, bulkhead và DB connection pool budget?
5. `orTimeout()` trực tiếp trên future cache có thể gây lỗi lan sang request khác thế nào?
6. Với 8 JVM, khoảng bao nhiêu loader cùng K có thể còn xảy ra dù từng JVM single-flight?
7. Vì sao replica v42 có thể khiến cache chứa value cũ suốt TTL mới sau commit v43?
8. Thiết kế luồng cần `minSourceVersion=43` và version/generation fencing như thế nào?
9. Đề xuất ít nhất sáu metrics và năm ca kiểm thử để đánh giá hiệu quả/correctness.

### 20.1. Gợi ý lời giải

**1.** Không. `join()` trên request thread vẫn chặn nó; API async chỉ có lợi khi framework compose/hoàn tất response qua future mà không giữ thread chờ.

**2.** Ước lượng `1.200 × 0,1 = 120 request`; nếu nguồn chậm 450 ms có thể khoảng `1.200 × 0,45 = 540 request` trong cửa sổ tương tự, chưa tính burst/queue.

**3.** `AsyncLoadingCache` phù hợp khi tất cả key của projection dùng cùng một loader; `AsyncCache` phù hợp khi muốn truyền mapping tại call-site. Cả hai trả `CompletableFuture`.

**4.** Blocking JDBC vẫn giữ worker thread và DB connection; common pool khó kiểm soát tải; phải đo queue/active threads, giới hạn concurrency, timeout và rejection.

**5.** `orTimeout` tác động chính shared future; A hết deadline có thể làm B nhận lỗi. Dùng derived future/copy cho deadline riêng.

**6.** Local single-flight giảm còn khoảng **một loader mỗi JVM** cho key đồng thời miss, nên 8 JVM vẫn có thể có khoảng 8 loader. Nếu L2 Redis hit, có thể không cần DB; muốn gộp xuyên JVM phải thêm policy coordination phù hợp.

**7.** Sau evict, async loader đọc replica v42 rồi SET v42 với TTL 120 giây, kéo dài độ cũ vượt 1,5 giây replication lag. Cần primary hoặc replica đã xác minh watermark/minVersion.

**8.** Với request cần v43, kiểm tra cache hit và result từ loader đạt v43; chọn nguồn đủ mới và chỉ publish khi generation/current minimum version hợp lệ. CAS chỉ so với key đang tồn tại không đủ khi key vừa bị evict và trống.

**9.** Đo local/cache hit/miss, source load started/coalesced, inflight keys, waiter count, executor active/queue/rejections, DB QPS/pool wait, p95/p99 HTTP, Redis RTT, timeouts, stale-fill rejects, sourceVersion lag. Test same-key single-flight, shared-future timeout, executor saturation, multi-JVM, replica lag, stale fill, negative cache và transaction context.

## 21. Checklist trước khi dùng async loading

~~~text
Cache có loader cố định (AsyncLoadingCache) hay per-call (AsyncCache)?
Đường request đã loại bỏ join/get blocking chưa?
Với JDBC, có executor riêng và DB timeout thật không?
Executor queue, max threads và rejection đã được giới hạn chưa?
Callback thenApply/whenComplete có vô tình block event loop không?
thenCompose có được dùng đúng cho future lồng nhau không?
Shared future có bị orTimeout/cancel trực tiếp bởi caller không?
Deadline request khác deadline source/Redis/queue thế nào?
Key đã đủ tenant, locale, projection, quyền và schema version?
Các caller có cùng requirement freshness mới được coalesce không?
One-key load có atomic mapping; có tránh getIfPresent rồi put rời?
Số unique keys đang inflight có vượt source concurrency budget không?
Lỗi/timeout có còn exceptional completion hay bị đổi thành NOT_FOUND?
Negative sentinel có TTL riêng và invalidation khi CREATE không?
RefreshAfterWrite có được hiểu là eligibility, không phải scheduler cứng?
Soft/hard TTL và stale-if-error có hard cutoff theo loadedAt không?
Loader từ replica có đáp ứng minVersion/commit watermark của request?
Loader cũ có thể hoàn tất sau invalidate/DB commit không?
Conditional put/generation có chặn stale fill kể cả key trống?
Spring @Cacheable có chạy qua proxy và async cache manager phù hợp?
Transaction/JPA context có bị mất khi code chuyển thread không?
Caffeine L1 có được invalidate khi Redis L2 thay đổi không?
Nếu Redis outage, source loads có bulkhead/circuit breaker không?
Metrics có loader latency, waiter, executor queue, GC và p99 HTTP?
Đã test async exception, cancellation, concurrency, crash và rollback?
Khi JVM shutdown, in-flight futures và executor được xử lý thế nào?
~~~

**Ghi nhớ:** `AsyncCache` nhận loader ở điểm gọi; `AsyncLoadingCache` giữ loader cho cache và phù hợp cho nạp/refresh theo một quy tắc thống nhất. Cả hai dùng `CompletableFuture` để tổ chức tải bất đồng bộ và **gộp các request cùng key trong một JVM**. Nhưng muốn hệ thống thực sự nhanh và đúng, phải **không block caller**, giới hạn executor/nguồn, tách timeout từng request khỏi shared future, phân biệt lỗi với NOT_FOUND và bảo vệ version/invalidation khi loader hoàn tất muộn. Bất đồng bộ chỉ là **cách thực thi**; tính mới, tải nguồn và consistency vẫn là hợp đồng cần thiết kế và đo lường.
