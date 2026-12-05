# Kiểm chứng eviction dưới tải và khi nguồn dữ liệu chậm

## 1. Vì sao phải kiểm chứng eviction trong điều kiện tải thực tế?

Cache giúp giảm số lần đọc database hoặc gọi dịch vụ downstream, nhưng hiệu quả đó phụ thuộc vào cách entry được thêm, truy cập, cập nhật, hết hạn và loại bỏ. Một cache hoạt động đúng trong unit test tuần tự có thể cư xử khác khi nhiều thread cùng ghi key, truy cập hot key, nạp hàng loạt cold key hoặc chờ một nguồn dữ liệu chậm.

Eviction dưới tải liên quan đến nhiều yếu tố cùng lúc:

- Số entry và tổng weight thay đổi liên tục.
- Nhiều request cùng truy cập hoặc cập nhật một key.
- Entry hết hạn trong lúc đang có request sử dụng value.
- Nguồn dữ liệu chậm khiến loader và waiter tồn tại lâu.
- Nhiều key khác nhau cùng cache miss, tạo ra nhiều lần load đồng thời.
- Executor, queue và callback xử lý eviction/refresh có thể bị nghẽn.

Mục tiêu kiểm thử không chỉ là chứng minh cache có loại entry khi đầy. Cần xác nhận cache vẫn giữ giới hạn đã cấu hình, request không bị nhân bản vô hạn khi source chậm, entry hợp lệ không bị mất ngoài dự kiến, dữ liệu cũ không ghi đè dữ liệu mới và memory/latency ổn định khi tải kéo dài.

## 2. Phân biệt eviction, expiration, invalidation và replacement

Các cơ chế này đều có thể khiến entry biến mất khỏi cache, nhưng nguyên nhân khác nhau:

| Cơ chế | Nguyên nhân | Hành vi mong đợi |
|---|---|---|
| Eviction | Cache vượt maximum size/weight hoặc policy chọn loại entry | Cache loại entry để duy trì giới hạn; lần đọc sau có thể phải load lại |
| Expiration | Entry vượt TTL hoặc idle timeout | Entry không còn được xem là hợp lệ theo chính sách thời gian |
| Invalidation | Ứng dụng chủ động xóa key hoặc toàn cache | Dữ liệu bị xóa theo sự kiện nghiệp vụ |
| Replacement | Cùng key được ghi giá trị mới | Giá trị cũ bị thay thế; giá trị mới tiếp tục được cache |
| Collection | Cache dùng weak/soft reference và object bị GC thu hồi | Entry biến mất do reference strength và GC |

Không gộp tất cả thành một metric `cache_remove_total`. Khi kiểm thử và vận hành, cần biết entry bị loại vì áp lực dung lượng, hết hạn, chủ động invalidate hay được thay thế.

## 3. Eviction không phải thao tác đồng bộ với từng lệnh put

Nhiều cache hiện đại tối ưu throughput bằng cách ghi nhận thay đổi rồi thực hiện một phần maintenance ở thời điểm phù hợp. Vì vậy, ngay sau một loạt `put()`, số entry/weight quan sát được có thể chưa phản ánh trạng thái sau maintenance hoàn tất.

Với Caffeine:

- `maximumSize` giới hạn số entry được giữ theo policy.
- `maximumWeight` giới hạn tổng weight do `Weigher` cung cấp.
- Eviction policy có tính thích nghi; không nên giả định một key cụ thể luôn bị loại trong mọi lịch truy cập.
- `cleanUp()` yêu cầu cache thực hiện maintenance đang chờ, hữu ích trong test và khi cần quan sát trạng thái sau cleanup.
- `estimatedSize()` là ước lượng tại thời điểm đọc; không phải phép đo heap chính xác.

Trong production, không gọi `cleanUp()` sau mỗi request chỉ để ép eviction chạy ngay. Hãy để cache thực hiện maintenance theo thiết kế thư viện; chỉ dùng cleanup tường minh ở nơi có lý do và đã đo chi phí.

## 4. Kiểm thử giới hạn size/weight

Test cơ bản nên xác nhận giới hạn tổng thể sau khi maintenance, thay vì phụ thuộc vào một key cụ thể bị loại:

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .executor(Runnable::run)
        .recordStats()
        .build();

cache.put("a", "alpha");
cache.put("b", "bravo");
cache.put("c", "charlie");
cache.cleanUp();

assertTrue(cache.estimatedSize() <= 2);
assertTrue(cache.stats().evictionCount() >= 1);
```

Test không nên khẳng định chính xác `a` hay `b` bị loại nếu mục tiêu chỉ là kiểm tra capacity. Caffeine dùng policy admission/eviction thích nghi; kết quả của một key cụ thể có thể phụ thuộc tần suất truy cập, lịch sử và version thư viện.

Với weight:

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumWeight(10)
        .weigher((String key, String value) -> value.length())
        .executor(Runnable::run)
        .recordStats()
        .build();

cache.put("short", "1234");
cache.put("other", "5678");
cache.put("large", "0123456789");
cache.cleanUp();

long retainedWeight = cache.policy().eviction()
        .orElseThrow()
        .weightedSize()
        .orElse(0L);
assertTrue(retainedWeight <= 10);
```

`Weigher` trong Caffeine trả `int`, nên ví dụ dùng độ dài chuỗi để minh họa. Trong ứng dụng, weight phải là estimator nhanh và nhất quán; test cần bao gồm entry lớn, cập nhật value, weight bằng 0 nếu policy cho phép và giá trị vượt giới hạn `int`.

## 5. Kiểm thử expiration bằng ticker giả

Không nên dùng `Thread.sleep()` để chờ TTL trong unit test. Sleep làm test chậm, phụ thuộc scheduler và có thể flaky trên CI. Caffeine cho phép truyền `Ticker` để test điều khiển thời gian:

```java
AtomicLong clock = new AtomicLong();
List<RemovalCause> causes = new CopyOnWriteArrayList<>();

Cache<String, String> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(5))
        .ticker(clock::get)
        .executor(Runnable::run)
        .removalListener((String key, String value, RemovalCause cause) ->
                causes.add(cause))
        .build();

cache.put("session-1", "value");
assertEquals("value", cache.getIfPresent("session-1"));

clock.addAndGet(Duration.ofMinutes(6).toNanos());
assertNull(cache.getIfPresent("session-1"));
cache.cleanUp();

assertTrue(causes.contains(RemovalCause.EXPIRED));
```

Ticker giả giúp tiến thời gian ngay lập tức mà không phải chờ thật. Executor trực tiếp trong test làm notification callback dễ quan sát; production thường nên dùng executor phù hợp với workload, không mặc định chạy listener nặng trên thread thực hiện cache operation.

## 6. Removal listener không phải nơi lưu dữ liệu nghiệp vụ

Removal listener hữu ích để ghi metric, log cause hoặc giải phóng resource có ownership rõ ràng. Tuy nhiên:

- Notification có thể được thực thi bất đồng bộ theo executor của cache.
- Callback có thể chạy sau thời điểm entry đã bị loại khỏi map.
- Callback có thể bị chậm nếu executor nghẽn.
- Listener có thể nhận cause `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED` hoặc `COLLECTED`.
- Không nên dùng listener như cơ chế duy nhất để ghi dữ liệu quan trọng hoặc đảm bảo side effect bền vững.

Nếu value là object thuần, listener thường chỉ cần đếm eviction. Nếu value giữ file handle, native buffer hoặc socket, việc đóng ngay khi cache evict có thể gây lỗi cho request vẫn đang dùng reference tới value. Resource có lifecycle phải có lease/reference counting riêng; cache removal chỉ giảm một ownership reference, không nhất thiết kết thúc toàn bộ resource lifecycle.

Trong test, có thể dùng `executor(Runnable::run)` để callback chạy trực tiếp, hoặc dùng `CountDownLatch`/future để đợi listener hoàn tất. Đừng giả định callback đã chạy ngay khi `invalidate()` hoặc `put()` trả về nếu executor không đồng bộ.

## 7. Kiểm thử eviction khi nhiều key cạnh tranh

Một workload thực tế thường trộn nhiều nhóm key:

- Hot keys được đọc lặp lại với tần suất cao.
- Warm keys được đọc định kỳ.
- Cold keys chỉ được đọc một lần.
- Scan workload tạo ra nhiều key mới liên tục.
- Key lớn có weight cao.
- Key thường xuyên được cập nhật hoặc invalidate.

Một bài test hữu ích nên phát lại workload hỗn hợp và quan sát:

1. Cache có giữ được nhóm hot key ở tỷ lệ hợp lý không?
2. Một đợt scan cold key có đẩy toàn bộ hot key ra khỏi cache không?
3. Entry lớn có làm giảm mạnh số entry nhỏ hữu ích không?
4. Tỷ lệ hit/miss thay đổi thế nào khi tăng concurrency?
5. Eviction rate có tăng đột biến khi source chậm không?
6. Estimated weight có ổn định sau khi tải giảm không?

Không assert một chuỗi key cụ thể sẽ luôn tồn tại sau eviction trừ khi test đang xác minh một policy do chính ứng dụng định nghĩa. Với cache có policy thích nghi, nên so sánh hit rate, miss rate, eviction rate và latency trên workload xác định, đồng thời kiểm tra giới hạn capacity.

## 8. Nguồn dữ liệu chậm làm thay đổi áp lực lên cache như thế nào?

Khi cache hit, request thường nhận value nhanh. Khi cache miss, loader phải truy cập database, HTTP service, filesystem hoặc một nguồn dữ liệu khác. Nếu source chậm, request giữ nhiều trạng thái lâu hơn:

- Thread hoặc future đang chờ kết quả load.
- Connection/socket và buffer của lời gọi downstream.
- Request context, deadline, trace và payload.
- Entry đang được tính toán nhưng chưa hoàn tất để đưa vào cache.
- Các waiter cùng cần một key hoặc nhiều key khác nhau.

Nếu nhiều key cùng miss và source chậm, số load in-flight có thể tăng dù cache có `maximumSize` nhỏ. `maximumSize` giới hạn entry được cache giữ, không tự giới hạn số loader đang chạy, số future hoặc số request đang chờ.

Đây là lý do cần kiểm thử cache cùng admission control và giới hạn concurrency của loader. Một cache bound không phải là bulkhead cho database/HTTP dependency.

## 9. Cùng một key và nhiều key khác nhau

Hai tình huống cần được kiểm thử riêng:

### 9.1. Nhiều request cùng miss một key

Nếu dùng loading cache hoặc `Cache.get(key, mappingFunction)` đúng contract, nhiều request cùng key có thể được phối hợp để tránh chạy nhiều phép tính giống nhau đồng thời cho cùng key. Đây thường được gọi là per-key single-flight.

Lợi ích:

- Một lần load chậm có thể phục vụ nhiều waiter.
- Giảm số truy vấn trùng tới source.
- Giảm allocation và connection dùng cho cùng một dữ liệu.

Nhưng waiter vẫn tồn tại và giữ request context cho đến khi load hoàn tất hoặc bị cancel/timeout. Single-flight không loại bỏ nhu cầu giới hạn số waiter và deadline.

### 9.2. Nhiều request miss nhiều key khác nhau

Single-flight theo key không gộp các key khác nhau. Nếu 2.000 request cùng truy cập 2.000 key chưa có trong cache, có thể có rất nhiều loader chạy đồng thời, tùy executor và cách cache được dùng.

Phải có giới hạn load concurrency tổng, queue bounded và timeout lấy slot. Nếu source chỉ chịu được 32 query đồng thời, loader bulkhead nên giới hạn gần mức capacity đó sau khi trừ ngân sách cho workload khác.

## 10. Ví dụ kiểm thử single-flight với nguồn chậm

Dùng latch để giữ loader ở trạng thái đang chạy, sau đó cho nhiều caller truy cập cùng key:

```java
AtomicInteger loadCount = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderToFinish = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .build(key -> {
            loadCount.incrementAndGet();
            loaderEntered.countDown();
            allowLoaderToFinish.await();
            return "value-for-" + key;
        });

ExecutorService callers = Executors.newFixedThreadPool(8);
CountDownLatch start = new CountDownLatch(1);
List<Future<String>> results = new ArrayList<>();

try {
    for (int i = 0; i < 8; i++) {
        results.add(callers.submit(() -> {
            start.await();
            return cache.get("same-key");
        }));
    }

    start.countDown();
    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
    assertEquals(1, loadCount.get());
    allowLoaderToFinish.countDown();

    for (Future<String> result : results) {
        assertEquals("value-for-same-key", result.get(2, TimeUnit.SECONDS));
    }
    assertEquals(1, loadCount.get());
} finally {
    allowLoaderToFinish.countDown();
    callers.shutdownNow();
}
```

Test dùng một key chung và latch để điều khiển thời điểm loader hoàn tất. Các timeout trong `await()`/`get()` chỉ là guard cho test để CI không treo; chúng không phải timeout production của loader. Trong production, phải có deadline, timeout downstream và giới hạn waiter riêng.

## 11. Kiểm thử nhiều key với loader concurrency bị giới hạn

Để bảo vệ nguồn dữ liệu chậm, đặt bulkhead quanh loader. Ví dụ dưới đây giới hạn số lần gọi source đang hoạt động:

```java
Semaphore sourceSlots = new Semaphore(16, true);
AtomicInteger activeLoads = new AtomicInteger();
AtomicInteger peakLoads = new AtomicInteger();

String loadFromSource(String key) throws Exception {
    if (!sourceSlots.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new TimeoutException("Source load capacity is busy");
    }

    int active = activeLoads.incrementAndGet();
    peakLoads.accumulateAndGet(active, Math::max);
    try {
        return repository.fetch(key);
    } finally {
        activeLoads.decrementAndGet();
        sourceSlots.release();
    }
}
```

Loader của cache gọi `loadFromSource()` cho từng key. Test chạy nhiều key khác nhau cùng lúc, giữ source bằng latch và xác nhận `peakLoads` không vượt 16. Cần thêm giới hạn waiter hoặc fail-fast cho caller đang chờ semaphore; timeout đơn thuần không giới hạn số thread chờ.

Trong production, không nhất thiết phải tạo một semaphore mới trong mỗi cache loader. Dùng bulkhead được chia sẻ bởi các cache/operation cùng truy cập một downstream để tổng concurrency không vượt quota của source. Nếu có nhiều replica, giới hạn trong một JVM chỉ bảo vệ từng process; cần tính fleet-wide capacity.

## 12. AsyncLoadingCache khi nguồn dữ liệu chậm

Nếu không muốn block request thread trong lúc load, có thể dùng `AsyncLoadingCache` và executor riêng có queue bounded:

```java
ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());

AsyncLoadingCache<String, Profile> profiles = Caffeine.newBuilder()
        .maximumSize(20_000)
        .executor(loaderExecutor)
        .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                        () -> repository.fetchProfile(key), executor));
```

Ví dụ minh họa cách tách load khỏi request thread và giới hạn queue. Cần quản lý `loaderExecutor` theo lifecycle service: ngừng nhận load mới, chờ hoặc cancel công việc đang chạy theo deadline, rồi shutdown executor. Với `AbortPolicy`, khi queue đầy, submission có thể bị reject; caller phải chuyển rejection thành lỗi/fallback có kiểm soát và không giữ future/permit bị rò.

Async không đồng nghĩa không có waiter. Nhiều caller có thể giữ future chờ cùng kết quả; future, callback và request context vẫn tiêu thụ memory. Cần giới hạn số request in-flight, số loader khác key, queue capacity và thời gian chờ.

Nếu `repository.fetchProfile()` block trên JDBC hoặc HTTP, executor vẫn cần số worker hữu hạn và timeout ở client/driver. Không dùng common ForkJoinPool mặc định cho blocking I/O dài nếu chưa đánh giá ảnh hưởng đến tác vụ khác.

## 13. Cache stampede và slow source

Cache stampede xảy ra khi nhiều request cùng tải lại dữ liệu vì miss hoặc hết hạn gần nhau. Source càng chậm, thời gian nhiều request cùng chờ càng dài và xác suất tạo thêm tải càng lớn.

Các tình huống thường gặp:

- Nhiều key hết TTL cùng lúc.
- Cache bị invalidate hàng loạt sau deploy.
- Một hot key bị evict trong lúc traffic cao.
- Source timeout khiến loader thất bại, request tiếp tục retry.
- Nhiều replica cùng miss một key local cache.

Biện pháp kiểm soát:

- Per-key single-flight để gộp load cùng key trong một process.
- Global loader bulkhead để giới hạn load các key khác nhau.
- Bounded queue và waiter cap.
- Timeout/deadline cùng retry có backoff và jitter.
- Stale-while-revalidate nếu nghiệp vụ cho phép trả dữ liệu cũ trong một khoảng ngắn.
- Jitter expiration/refresh để tránh đồng loạt hết hạn.
- Negative caching ngắn hạn cho một số kết quả không tồn tại, nếu semantics cho phép.
- Distributed coordination nếu cần tránh stampede giữa nhiều replica; cân nhắc chi phí và failure mode của lock phân tán.

Không retry ngay lập tức khi source chậm hoặc loader bị reject. Retry không backoff có thể biến một source đang nghẽn thành overload kéo dài.

## 14. Refresh khác expiration

`expireAfterWrite` làm entry hết hạn theo thời gian kể từ khi ghi. Khi entry hết hạn, request tiếp theo có thể phải load lại.

`refreshAfterWrite` làm entry đủ điều kiện refresh sau một khoảng thời gian. Với loading cache, lần truy cập phù hợp có thể kích hoạt refresh; giá trị cũ có thể tiếp tục được trả trong khi refresh đang chạy, tùy cache type và trạng thái load. Refresh không phải TTL cứng và không nên được xem là bảo đảm rằng dữ liệu luôn mới đúng một thời điểm.

Khi source chậm:

- Refresh đang chạy có thể giữ task/future và tài nguyên downstream lâu hơn.
- Nhiều key cần refresh có thể tạo burst loader.
- Refresh thất bại cần policy giữ giá trị cũ, retry hoặc báo lỗi phù hợp với nghiệp vụ.
- Nếu dữ liệu cũ không được phép sử dụng, không dựa vào stale-while-refresh; dùng expiration và kiểm soát lỗi rõ ràng.

Test cần phân biệt `EXPIRED` với `REPLACED`/refresh replacement và kiểm tra giá trị caller nhận trong lúc refresh chậm.

## 15. Race giữa load, invalidate và cập nhật dữ liệu

Một race thường gặp:

1. Request A cache miss và bắt đầu load version 1 từ source.
2. Dữ liệu nguồn được cập nhật thành version 2.
3. Ứng dụng invalidate key hoặc request B load version 2.
4. Loader A hoàn tất muộn và cố ghi version 1 vào cache.

Nếu không có quy tắc nhất quán, giá trị cũ có thể xuất hiện lại sau invalidation hoặc ghi đè kết quả mới. Không nên giả định mọi cache library tự giải quyết mọi race nghiệp vụ.

Các cách bảo vệ:

- Gắn version/generation với key hoặc value và chỉ chấp nhận kết quả khớp generation hiện tại.
- Đồng bộ thao tác invalidate và publish bằng per-key state/lock nếu cần thứ tự chặt.
- Dùng source version/ETag/sequence number để loại response cũ.
- Đảm bảo loader không tự `put()` vào cache từ side path nếu cache đã quản lý kết quả load.
- Test trường hợp load cũ hoàn tất sau invalidate và sau load mới.

Nếu yêu cầu nhất quán nghiêm ngặt, cache phải là lớp tăng tốc có version fencing; source of truth vẫn quyết định dữ liệu hợp lệ.

## 16. Eviction khi value vẫn đang được request sử dụng

Eviction loại entry khỏi cache map nhưng không làm object biến mất ngay nếu request khác còn giữ strong reference. Đây là hành vi bình thường của garbage-collected heap.

Ví dụ request A lấy value ra, request B làm cache eviction value đó, request A vẫn có thể sử dụng object nếu object không bị mutate hoặc đóng từ listener. Do đó:

- Value cache nên immutable hoặc thread-safe.
- Không đóng resource ngay khi entry bị evict nếu borrower còn dùng.
- Nếu cache giữ resource có lifecycle, dùng lease/reference count để tách cache ownership khỏi borrower ownership.
- Theo dõi memory ngoài cache do request đang giữ value.

Cache weight/entry count phản ánh phần cache quản lý, không phải toàn bộ retained memory sau khi caller lấy value ra.

## 17. Kiểm thử removal cause và callback

Ghi nhận cause để biết vì sao entry rời cache:

```java
Map<RemovalCause, AtomicInteger> removals = new ConcurrentHashMap<>();

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .executor(Runnable::run)
        .removalListener((String key, String value, RemovalCause cause) ->
                removals.computeIfAbsent(cause, ignored -> new AtomicInteger())
                        .incrementAndGet())
        .build();

cache.put("a", "A");
cache.put("b", "B");
cache.put("c", "C");
cache.cleanUp();

assertTrue(removals.getOrDefault(RemovalCause.SIZE,
        new AtomicInteger()).get() >= 1);
```

Test có thể thêm case `invalidate()` để kiểm tra `EXPLICIT`, ghi lại cùng key để kiểm tra `REPLACED`, và fake ticker để kiểm tra `EXPIRED`. Nếu dùng weak/soft references, test `COLLECTED` cần cẩn trọng vì GC không deterministic; không nên dựa vào `System.gc()` như một đồng hồ kiểm thử.

## 18. Kiểm thử tải hỗn hợp

Một bài load test nên tạo nhiều loại hành vi cùng lúc:

| Nhóm traffic | Mục đích |
|---|---|
| Hot-key reads | Đo khả năng giữ dữ liệu thường dùng |
| Cold-key reads | Đo cache pollution và admission |
| Large-value writes | Kiểm tra weight bound và entry quá lớn |
| Updates | Kiểm tra replacement và weight recalculation |
| Expiration/refresh | Kiểm tra TTL và refresh burst |
| Invalidation | Kiểm tra race với loader đang chạy |
| Slow source | Kiểm tra waiter, load concurrency và deadline |
| Source errors/timeouts | Kiểm tra retry, negative cache và recovery |

Đo throughput, p50/p95/p99 latency, hit ratio, miss ratio, eviction cause, cache weight, loader in-flight, waiter count, source concurrency, timeout/rejection, heap/direct memory và GC pause.

Chạy warm-up trước khi đo để tránh nhầm chi phí class loading/JIT với cache behavior. Chạy cả burst test và soak test: burst tìm giới hạn tức thời; soak test phát hiện memory/queue/future tích lũy theo thời gian.

## 19. Kiểm thử failure injection với source chậm hoặc lỗi

Mô phỏng source có các hành vi:

- Trả kết quả ngay.
- Trễ có kiểm soát trước khi trả.
- Trả lỗi transient như timeout hoặc connection reset.
- Trả lỗi permanent như validation/not found.
- Trả payload lớn hoặc value có weight cao.
- Trả kết quả cũ sau khi key đã invalidate.
- Không hoàn tất cho đến khi test chủ động release latch.

Xác nhận:

1. Loader concurrency không vượt bulkhead.
2. Waiter và in-flight future không tăng vô hạn.
3. Deadline kết thúc request đúng thời gian.
4. Retry có backoff và số lần thử hữu hạn.
5. Source phục hồi thì cache có thể load lại.
6. Entry lỗi không bị cache lâu nếu policy không cho phép.
7. Load cũ không ghi đè version mới.
8. Executor queue đầy dẫn tới rejection có kiểm soát.
9. Cancel không để task hoặc connection downstream bị giữ vô hạn.
10. Cache vẫn giữ size/weight bound sau khi tải kết thúc và maintenance chạy.

Không dùng `Thread.sleep()` để tạo độ trễ chính trong unit test. Dùng latch, fake ticker, controllable future hoặc mock server có điều khiển. Sleep ngắn chỉ nên là phần của integration/load test khi cần mô phỏng thời gian thực và có timeout tổng.

## 20. Metrics và cảnh báo

Theo dõi cache và source cùng lúc:

| Metric | Ý nghĩa |
|---|---|
| `cache_entries` / `cache_estimated_weight` | Cardinality và weight cache |
| `cache_hit_total` / `cache_miss_total` | Hit/miss |
| `cache_eviction_total` | Tổng eviction |
| `cache_eviction_by_cause` | Eviction theo cause SIZE/EXPIRED/... |
| `cache_load_in_flight` | Số loader đang chạy |
| `cache_load_waiters` | Số caller đang chờ load |
| `cache_load_duration` | Thời gian load |
| `cache_load_failure_total` | Loader failure |
| `cache_load_timeout_total` | Loader timeout |
| `cache_load_rejected_total` | Load bị reject do bulkhead/queue |
| `cache_refresh_in_flight` | Refresh đang chạy |
| `cache_stale_served_total` | Số lần trả stale value nếu có policy |
| `source_active_requests` | Số lời gọi source đang active |
| `source_pending_requests` | Số lời gọi source đang chờ |
| `source_latency` | Latency của source |
| `source_timeout_total` | Source timeout |
| `loader_executor_queue_depth` | Task đang chờ loader executor |

Đối chiếu với heap used/committed, allocation rate, GC pause, thread count, connection pool active/pending và container RSS. Nếu cache weight ổn định nhưng memory tăng, kiểm tra loader futures, queue, response body và request đang giữ value.

Tránh metric label theo cache key, URL đầy đủ hoặc tenant ID có cardinality không giới hạn. Dùng cache name, route template và cause có tập giá trị hữu hạn.

## 21. Những sai lầm thường gặp

- **Chỉ test eviction tuần tự:** bỏ sót race và queue pressure. Thêm concurrency và mixed workload.
- **Assert chính xác key bị evict:** phụ thuộc policy/admission và lịch truy cập. Assert bound/cause hoặc kiểm thử hit rate theo workload.
- **Coi put trả về là maintenance đã hoàn tất:** trạng thái quan sát có thể cần `cleanUp()` trong test. Không ép cleanup sau mọi request production.
- **Dùng sleep để test TTL:** test chậm và flaky. Dùng fake ticker.
- **Tin removal listener chạy ngay:** callback có thể bất đồng bộ. Dùng executor/latch trong test.
- **Dùng listener để ghi dữ liệu nghiệp vụ bền vững:** notification không phải transaction log. Dùng durable event/outbox.
- **Cho rằng maximumSize giới hạn loader:** nhiều key miss vẫn tạo nhiều load. Có bulkhead và bounded queue.
- **Cho rằng single-flight giải quyết mọi stampede:** chỉ gộp cùng key trong phạm vi cơ chế đó. Giới hạn nhiều key và nhiều replica.
- **Không giới hạn waiter:** source chậm giữ nhiều thread/future/context. Có waiter cap và deadline.
- **Retry ngay khi source timeout:** tạo retry storm. Backoff, jitter và retry budget.
- **Không kiểm thử invalidate/load race:** kết quả cũ có thể xuất hiện lại. Dùng version fencing hoặc synchronization.
- **Đóng value ngay khi eviction:** borrower còn dùng có thể bị lỗi. Dùng immutable data hoặc lease/reference ownership.
- **Không quan sát executor:** queue có thể đầy dù cache size nhỏ. Theo dõi loader executor và source concurrency.

## 22. Checklist kiểm chứng eviction

- Đã kiểm tra size bound và weight bound sau maintenance chưa?
- Có phân biệt SIZE, EXPIRED, EXPLICIT, REPLACED và COLLECTED không?
- TTL có được kiểm thử bằng fake ticker không?
- Removal listener có được kiểm thử với async/sync executor đúng semantics không?
- Workload có hot key, cold scan, large value, update và invalidation không?
- Test có nhiều caller cùng miss một key không?
- Test có nhiều key khác nhau miss đồng thời không?
- Loader concurrency, waiter và executor queue có giới hạn không?
- Source chậm có deadline, timeout và retry budget không?
- Refresh có được phân biệt với expiration không?
- Load cũ hoàn tất sau invalidate có bị chặn khỏi publish không?
- Value bị evict nhưng borrower còn giữ reference có an toàn không?
- Metrics có cache weight, eviction cause, load in-flight, waiter và source latency không?
- Đã chạy burst test, failure injection và soak test chưa?

## 23. Kết luận

Eviction phải được kiểm chứng trong bối cảnh cache nhận truy cập, cập nhật và cache miss đồng thời. Test tuần tự chỉ xác nhận một phần hành vi; cần kiểm tra size/weight bound sau maintenance, expiration bằng ticker giả, removal cause, callback và workload hỗn hợp hot/cold/large values.

Khi nguồn dữ liệu chậm, giới hạn cache không giới hạn số loader, waiter hoặc future đang chờ. Hãy kết hợp per-key single-flight với global loader bulkhead, bounded executor queue, waiter cap, timeout/deadline và retry có backoff. Kiểm thử race giữa load, invalidate và refresh; dùng version fencing nếu dữ liệu cũ không được phép ghi lại. Theo dõi cache eviction cùng source latency, loader concurrency, queue, heap và connection pool để xác nhận cache vừa giữ được giới hạn memory vừa bảo vệ downstream khi tải tăng hoặc nguồn dữ liệu suy giảm.
