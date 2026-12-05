# Nạp theo nhu cầu bằng LoadingCache

## 1. Vì sao nên nạp dữ liệu khi thực sự có người cần?

Trong chương **Caffeine** của module **DATA_CACHING**, giả sử một API Spring Boot phục vụ chi tiết của 500.000 sản phẩm. Chỉ vài nghìn sản phẩm được đọc thường xuyên; nạp toàn bộ danh mục vào heap ngay khi khởi động vừa tốn dung lượng, vừa tăng thời gian startup, lại có nguy cơ giữ nhiều bản sao không bao giờ được dùng.

**Nạp theo nhu cầu (*lazy loading*)** chọn hướng khác: key nào được truy cập mới tra cache; khi chưa có giá trị phù hợp, một loader tìm dữ liệu từ nguồn rồi đưa kết quả vào cache. Với Caffeine, `LoadingCache<K,V>` là một abstraction thuận tiện cho kiểu truy cập này:

~~~text
Request GET product P123
    |
    v
LoadingCache.get(key)
    | hit                     | miss / expired
    v                         v
 Trả snapshot              CacheLoader.load(key)
 đã có                         |
                               v
                         Repository / Redis / DB
                               |
                               v
                         Điền cache theo policy
                               |
                               v
                         Trả snapshot
~~~

Nếu nhiều thread **trong cùng một JVM** cùng miss một key, Caffeine có thể phối hợp computation để không để mỗi thread đều chạy một lần nạp giống hệt nhau. Đây là lợi ích lớn khi chống cache stampede cục bộ. Nhưng đó không phải một **distributed lock**, không tự đặt TTL nếu chưa cấu hình, không xác minh dữ liệu còn đúng sau DB commit, và không miễn trừ yêu cầu đo dung lượng, độ mới, latency.

Mục tiêu DATA_CACHING là **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Bài học này tập trung vào một primitive cụ thể: **khi nào dùng `LoadingCache`, cách cấu hình loader, cách xử lý miss/hit, exception, expiration, refresh, concurrency và vận hành**.

Sau bài, bạn sẽ có thể:

1. Phân biệt `Cache`, `LoadingCache` và `AsyncLoadingCache` trong Caffeine.
2. Cài loader có key đầy đủ, value immutable và chính sách giới hạn heap.
3. Phân biệt `get`, `getIfPresent`, `getAll`, `put` và `invalidate`.
4. Hiểu phối hợp nạp cùng key, và giới hạn khi source timeout hoặc loader trả lỗi.
5. Chọn TTL, expiration, refresh và policy cho kết quả không tìm thấy.
6. Kết hợp Caffeine L1, Redis L2, Spring Cache và event invalidation đúng phạm vi.
7. Kiểm thử concurrency, expiry, error path và đo cache hit/miss so với DB QPS.

## 2. Cơ chế của ba kiểu cache trong Caffeine

### 2.1. `Cache<K,V>`: application quyết định cách nạp

~~~java
Cache<ProductKey, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .build();

ProductSnapshot existing = cache.getIfPresent(key);
if (existing == null) {
    // Application tự quyết định cách nạp hoặc:
    ProductSnapshot loaded = cache.get(key, repository::load);
}
~~~

Trong ví dụ, `cache.get(key, mappingFunction)` sử dụng atomic computation để hợp nhất nạp cho key còn trống trong cache instance đó. `getIfPresent` chỉ đọc, **không tự gọi loader**.

### 2.2. `LoadingCache<K,V>`: một loader mặc định gắn với cache

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.load(key));

ProductSnapshot snapshot = cache.get(key);
~~~

`LoadingCache.get` trả entry đã có nếu hợp lệ; khi absent/expired, cache dùng `CacheLoader` đã cung cấp để nạp và lưu kết quả phù hợp. Caller không phải tự viết `if (miss) load; put` ở từng nơi.

### 2.3. `AsyncLoadingCache<K,V>`: loader trả kết quả bất đồng bộ

~~~java
AsyncLoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor
            )
        );

CompletableFuture<ProductSnapshot> future = cache.get(key);
~~~

Ví dụ cần các import Caffeine và `CompletableFuture` tương ứng. Async cache hữu ích khi kiến trúc muốn **không chặn caller trên cùng luồng** trong thời gian tải, nhưng không có nghĩa truy vấn JDBC blocking trở thành non-blocking I/O; ví dụ dùng thread pool để chạy công việc blocking. Phải quản lý executor capacity, cancellation, timeout và số in-flight tasks.

| Kiểu | Cách đọc khi miss | Phù hợp khi | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| `Cache` | `get(key, mappingFunction)` nếu muốn compute, hoặc tự dùng `getIfPresent` | Các đường đọc có loader riêng theo operation | Caller phải quản lý cách nạp, tránh `getIfPresent + put` có race |
| `LoadingCache` | `get(key)` tự gọi loader mặc định | Một logic nạp ổn định cho một loại value | Loader synchronous có thể chặn request thread |
| `AsyncLoadingCache` | `get(key)` trả future | Luồng bất đồng bộ và latency nguồn đáng kể | Executor, future lifecycle, failure và backpressure vẫn phải thiết kế |

**Không có “nạp trước tất cả key” chỉ vì sử dụng `LoadingCache`.** Cache thông thường vẫn cold lúc khởi động và key được tính khi request gọi `get`; có thể chủ động warmup chọn lọc nếu cần, nhưng đó là chiến lược riêng.

## 3. Ví dụ Java/Spring Boot: cấu hình LoadingCache và service đọc sản phẩm

Giả định hệ thống có PostgreSQL là nguồn chân lý, Spring Boot chạy nhiều pod và mỗi pod có cache Caffeine nội bộ. Mỗi sản phẩm được phân tách theo **tenant** và **mã sản phẩm**; giá chỉ dùng để hiển thị, phải kiểm tra lại ở điểm chốt đơn.

### 3.1. Khóa có kiểu, không dùng String tùy tiện

~~~java
import java.util.Objects;

public record ProductKey(String tenantId, String productId) {
    public ProductKey {
        tenantId = Objects.requireNonNull(tenantId).trim();
        productId = Objects.requireNonNull(productId).trim();
        if (tenantId.isEmpty() || productId.isEmpty()) {
            throw new IllegalArgumentException("Empty product cache key");
        }
    }
}
~~~

Đây là chuẩn hóa tối thiểu cho ví dụ. Trong thực tế phải xác định sản phẩm có phụ thuộc locale, currency, price segment, feature flag hoặc permission scope không; nếu có, các dimension ấy phải được đưa vào key hoặc tránh cache ở tầng này. **Không tự lower-case productId** nếu mã là case-sensitive, và không trộn tenant vì “cùng product ID”.

### 3.2. Value immutable có revision và hạn độ mới

~~~java
import java.time.Instant;

public record ProductSnapshot(
    String productId,
    long sourceRevision,
    long displayPriceMinor,
    String currency,
    Instant sourceReadAt,
    Instant freshUntil
) {}
~~~

`record` trong ví dụ chứa field bất biến (String, primitive, Instant). Nếu value có `List` hoặc đối tượng mutable lồng nhau, cần sao chép defensive; `record` không tự deep-copy object graph.

**Hai dạng độ mới khác nhau:** `freshUntil` kiểm soát **tuổi snapshot tối đa**; `sourceRevision` hỗ trợ so sánh trạng thái mới/cũ. Snapshot chưa đến deadline vẫn có thể stale khi DB vừa commit revision mới. Không coi một thuộc tính thay thế thuộc tính còn lại.

### 3.3. Cấu hình LoadingCache trong Spring Boot

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductCacheConfig {
    @Bean
    LoadingCache<ProductKey, ProductSnapshot> productLoadingCache(
        ProductRepository repository
    ) {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build(key -> Objects.requireNonNull(
                repository.loadSnapshot(key),
                "Repository returned null for " + key
            ));
    }
}
~~~

`ProductRepository` là interface của ứng dụng với method `loadSnapshot(ProductKey)` trả `ProductSnapshot` hoặc ném lỗi được định nghĩa. Đoạn này dùng Java và dependency Caffeine phù hợp; không tự bảo đảm repository được retry, đọc đúng transaction isolation hay có timeout. Cấu hình 20.000 entry/30 giây là **giá trị minh họa**, phải đo heap và freshness budget trước khi áp dụng.

### 3.4. Service gọi `get` đúng phạm vi

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Clock;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final LoadingCache<ProductKey, ProductSnapshot> cache;
    private final Clock clock;

    public ProductQueryService(
        LoadingCache<ProductKey, ProductSnapshot> cache,
        Clock clock
    ) {
        this.cache = cache;
        this.clock = clock;
    }

    public ProductSnapshot findForDisplay(
        String tenantId, String productId
    ) {
        ProductKey key = new ProductKey(tenantId, productId);
        ProductSnapshot snapshot = cache.get(key);

        // Giới hạn tuyệt đối từ nguồn, không reset khi cache được nạp.
        if (!clock.instant().isBefore(snapshot.freshUntil())) {
            // Dừng phục vụ stale. Caller có thể trả lỗi có hợp đồng
            // hoặc thực hiện revalidation qua đường chuyên biệt.
            throw new StaleSnapshotException("Freshness budget expired");
        }
        return snapshot;
    }
}
~~~

Giả định `Clock` bean và `StaleSnapshotException` được khai báo bởi ứng dụng. **Điểm đáng chú ý:** `expireAfterWrite(30s)` áp dụng theo **lần put vào L1**; nó không tự biết nguồn đã nạp snapshot bao lâu trước đó. Service có phép kiểm `freshUntil` để không phục vụ bản đã vượt hạn. Đây là ví dụ **fail-closed ở đường hiển thị**; tùy hợp đồng nghiệp vụ có thể dùng một đường revalidation có giới hạn, không được lặp `get + invalidate` vô hạn.

Với **giá chốt đơn**, truy vấn phải xác minh ở transaction/source phù hợp, không chỉ dùng `findForDisplay` dù cache hit.

### 3.5. Đọc khi hit, nạp khi miss

~~~text
Lần 1: get(ProductKey[tenant=42, product=P123])
       -> L1 miss -> repository.loadSnapshot(K) -> put -> return.

Lần 2 trong hạn: get(K)
       -> L1 hit -> trả snapshot; repository không chạy.

Sau khi entry hết hạn hoặc bị invalidate:
       -> get(K) -> loader có thể chạy lại.
~~~

Ngữ nghĩa này xảy ra **trong một LoadingCache instance**. Khi pod restart, cache local trống. Trong cụm 8 pod, mỗi pod có thể gặp cold miss riêng.

## 4. `get`, `getIfPresent`, `getAll`, `put`, `invalidate`: khác nhau để làm gì?

| API | Khi entry chưa có/không còn hợp lệ | Mục đích |
| --- | --- | --- |
| `loadingCache.get(key)` | Dùng loader đã gắn để tải value | Đường đọc lazy-load chuẩn |
| `loadingCache.getIfPresent(key)` | Trả `null`, **không tải** | Kiểm tra nhanh không gây I/O |
| `loadingCache.getAll(keys)` | Nạp các key thiếu; có thể dùng bulk loader nếu hỗ trợ | Đọc nhiều key với API tập hợp |
| `loadingCache.put(key, value)` | Ghi value do ứng dụng cung cấp, không cần loader | Seed cache hoặc publish sau tính toán |
| `loadingCache.invalidate(key)` | Loại bỏ mapping theo key | Chủ động vô hiệu hóa bản sao |
| `loadingCache.invalidateAll()` | Vô hiệu hóa các entry liên quan trong instance | Reset cache local, dễ gây cold misses |
| `loadingCache.refresh(key)` | Kích hoạt refresh theo hợp đồng LoadingCache | Chủ động làm mới key, khác với invalidate |
| `loadingCache.estimatedSize()` | Chỉ phản ánh ước lượng số entry | Capacity/monitoring, không phải bảo đảm live entries |

### 4.1. Đọc không kích hoạt I/O

~~~java
ProductSnapshot maybe = cache.getIfPresent(key);
if (maybe == null) {
    // Cache chưa có value; KHÔNG có load nào được kích hoạt.
}
~~~

`getIfPresent` hữu ích cho đường muốn **không đụng tới database**, hoặc một bước kiểm tra trước khi đi tới shared L2. Nhưng nếu tự viết `getIfPresent` rồi gọi repository rồi `put`, nhiều thread có thể cùng thấy miss; khi mục tiêu là hợp nhất loader, hãy dùng `get` hoặc `Cache.get(key, function)`.

### 4.2. Nạp nhiều key với `getAll`

~~~java
Map<ProductKey, ProductSnapshot> snapshots =
    cache.getAll(List.of(keyA, keyB, keyC));
~~~

`getAll` trả các mapping tìm được/nạp được cho tập key. Nếu `CacheLoader` hỗ trợ **bulk loading** thông qua `loadAll`, Caffeine có thể sử dụng đường đó; nếu không, việc nạp key còn thiếu được thực hiện bằng cơ chế mặc định theo key. **Không suy ra** gọi `getAll` sẽ tạo đúng một SQL `WHERE id IN (...)` nếu loader chỉ có `load(key)`.

Bulk loading cần kiểm tra tenant scope, thứ tự key, kết quả thiếu, exception và kích thước batch. Không vì muốn gộp round trip mà gửi `IN` có hàng trăm nghìn key làm vượt giới hạn nguồn.

### 4.3. `put` không phải cách “bỏ qua” correctness

~~~java
cache.put(key, snapshotFromEvent);
~~~

Lệnh này thay value theo chính sách cache, nhưng Caffeine **không biết** `sourceRevision` của snapshot cũ/mới. Nếu event v11 tới sau v12, `put(v11)` vô điều kiện có thể đưa cache lùi phiên bản. Khi có nhiều writer/consumer, phải xây dựng conditional publish/revision validation tại nơi phù hợp.

## 5. Concurrent miss: LoadingCache giảm nạp trùng cùng key trong một JVM

Giả sử 200 thread trong một pod cùng gọi `cache.get(K)` khi `K` chưa có giá trị. Caffeine phối hợp việc tính mapping để chỉ một loader thành công cần thiết cho lần miss cùng key trong một cache instance, thay vì cả 200 thread đều tự gọi repository theo chuỗi `getIfPresent; load; put`.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant C as Thread C
    participant L as Caffeine LoadingCache
    participant D as Repository
    A->>L: get(K) -> miss
    L->>D: load(K)
    B->>L: get(K) cùng lúc
    C->>L: get(K) cùng lúc
    Note over B,C: Đợi computation cùng key
    D-->>L: Snapshot v12
    L-->>A: v12
    L-->>B: v12
    L-->>C: v12
~~~

**Phạm vi:** một key, một cache object, một JVM và một khoảng miss mà load hoàn tất phù hợp. Nó không có nghĩa:

- Mỗi key chỉ được load đúng một lần suốt đời process; sau expiration/eviction/invalidation có thể load lại.
- Một loader thất bại sẽ được cache thành công; một request khác sau lỗi có thể thử nạp lại.
- Các JVM khác sẽ tự dùng cùng loader; nếu 20 pods đồng loạt cold, có thể vẫn có 20 source loads.
- Một loader chậm không làm thread chờ; với `LoadingCache` synchronous, caller có thể phải chờ load.
- Một snapshot vừa nạp luôn là revision mới nhất sau khi DB đổi.

### 5.1. Sơ đồ thời điểm nhiều pod cùng cold miss

~~~text
Pod A: LoadingCache_A.get(K) -> DB load #1
Pod B: LoadingCache_B.get(K) -> DB load #2
Pod C: LoadingCache_C.get(K) -> DB load #3

Mỗi pod: nhiều thread cùng K được hợp nhất.
Toàn cụm: vẫn có 3 loaders do L1 không chia sẻ.
~~~

Muốn giảm tải tiếp, dùng **Redis L2** trước DB và cân nhắc một cơ chế phối hợp cấp cụm tại L2 miss, kết hợp giới hạn tải nguồn. Không tự coi `LoadingCache` là distributed lock.

### 5.2. Không khóa toàn bộ cache chỉ vì một key nóng

Một loader nạp `K1` lâu không nhất thiết phải chặn mọi `get(K2)` với key độc lập, nhưng sự tranh chấp nội bộ và các tài nguyên như DB pool vẫn có thể làm request khác chậm. **Per-key coalescing không thay bulkhead**: 10.000 key khác nhau cùng miss vẫn có thể sinh 10.000 source loads nếu ứng dụng không giới hạn concurrency ở repository.

## 6. Loader thất bại, trả null hoặc nguồn không tìm thấy

### 6.1. Exception thường không trở thành cached value hợp lệ

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder().maximumSize(20_000)
        .build(key -> repository.loadSnapshot(key));
~~~

Khi `repository.loadSnapshot(key)` ném lỗi, loader không tạo một value hợp lệ để lưu cho key đó. Exception được truyền theo semantics API của Caffeine và loại exception tương ứng. **Không nên giả định lỗi được cache như một snapshot bình thường.**

Nếu nhiều request cùng key đến trong lúc source đang lỗi, sau một load thất bại, một lượt miss khác vẫn có thể lại thử tải. Vì vậy **coalescing không phải retry budget**. Khi nguồn hỏng dài, cần breaker, timeout, backoff và giới hạn số load.

### 6.2. `null` không phải negative-cache entry

Nếu loader trả `null`, Caffeine không lưu null như một cached value; lần đọc khác có thể tiếp tục load. Chính sách cụ thể về return/exception cần được kiểm với version API, nhưng điểm quan trọng là **không tự diễn giải null thành “NotFound được cache 30 giây”**.

Đặc biệt:

~~~text
DB xác nhận không có product P404  -> NotFound có thể negative-cache có TTL ngắn.
DB query timeout                    -> Không xác nhận NotFound.
Redis L2 unavailable                -> Không phải cache key chắc chắn vắng mặt.
Serialization lỗi                   -> Không phải entity không tồn tại.
~~~

### 6.3. Một result type tách Found và NotFound

~~~java
sealed interface ProductLookup permits Found, NotFound {}

record Found(ProductSnapshot value) implements ProductLookup {}
record NotFound() implements ProductLookup {}

LoadingCache<ProductKey, ProductLookup> lookups =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build(key -> repository.findSnapshot(key)
            .<ProductLookup>map(Found::new)
            .orElseGet(NotFound::new));
~~~

Giả định repository trả `Optional<ProductSnapshot>` và chỉ trả empty khi nguồn **xác nhận không tồn tại**. Lỗi mạng, timeout, mất connection phải ném exception và theo đường resilience; không được chuyển chúng thành `Optional.empty()`. Ví dụ dùng TTL chung 10 giây cho cả Found/NotFound để minh họa type an toàn; production thường cần **TTL khác nhau** hoặc vùng cache riêng, tránh để cache Found hết hạn quá nhanh chỉ vì NotFound.

### 6.4. Có nên cache exception hoặc “đang lỗi”?

Có hệ thống dùng **cooldown marker** hoặc circuit breaker để không đập vào nguồn đang lỗi. Đây là trạng thái resilience khác với dữ liệu nghiệp vụ; nếu chọn cache lỗi, phải giới hạn TTL, phân loại lỗi, không làm người dùng thấy `NotFound` giả, và có cơ chế hồi phục. Không tự biến “exception xảy ra một lần” thành bản ghi nguồn vĩnh viễn.

## 7. Expiration: LoadingCache không tự chọn TTL hộ nghiệp vụ

Một `LoadingCache` mới tạo bằng `Caffeine.newBuilder().build(loader)` không tự giới hạn tuổi của entry chỉ vì có loader. Nếu không đặt expiration và không có invalidation, một bản ghi có thể sống lâu cho đến khi eviction do policy khác hoặc cache bị hủy.

### 7.1. `expireAfterWrite`: giới hạn thời gian kể từ lần ghi

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .build(repository::loadSnapshot);
~~~

Một entry được nạp hoặc thay ở thời điểm `t0` sẽ không được xem là hit hợp lệ sau mốc `t0 + 45s` theo policy. Đọc nhiều lần **không gia hạn** thời hạn này, khác với expire-after-access. Khi entry đã expired, `get(key)` có thể thực hiện load mới.

**Quan trọng:** 45 giây là policy ở **L1**, không phải bảo đảm “trong 45 giây nguồn không thay đổi”. Nếu giá thay đổi sau 3 giây và không có invalidation, cache vẫn có thể trả bản cũ trong khoảng thời gian policy cho phép; muốn độ mới chặt hơn phải thêm event/version validation hoặc giảm TTL phù hợp.

### 7.2. `expireAfterAccess`: làm key ít dùng tự hết hạn

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(5))
        .build(repository::loadSnapshot);
~~~

Một hot key được đọc liên tục có thể vẫn nằm trong cache rất lâu. Vì vậy **expire-after-access không phải hard freshness bound** cho dữ liệu nghiệp vụ hay thay đổi; nó phù hợp hơn với mục tiêu giải phóng entries ít hoạt động. Có thể kết hợp các policy khi cần, nhưng phải phân tích semantics và đo.

### 7.3. Expired khi đọc khác thời điểm dọn vật lý

Caffeine có cơ chế maintenance để dọn entry expired. Entry **đã hết hạn logic** sẽ không được coi là hit hợp lệ, nhưng việc removal listener được gọi hoặc memory được thu hồi đúng khoảnh khắc deadline phụ thuộc activity/maintenance/scheduler. Đừng viết alert hoặc test giả định lúc `t=45.000s` mọi object đã biến mất khỏi heap nếu provider không cam kết.

Một reader vẫn có thể giữ reference đến snapshot đã lấy trước expiration; việc `invalidate`/expire không thu hồi được pointer đã trao cho request. Nếu hợp đồng yêu cầu kiểm độ mới tại thời điểm ra quyết định, phải kiểm lại ở đó.

### 7.4. TTL L1 phải liên hệ với tuổi dữ liệu nguồn

Giả sử Redis L2 nạp snapshot lúc 10:00:00, TTL 120 giây; lúc 10:01:59 Caffeine L1 miss và nhận snapshot ấy. Nếu L1 tự cấp 30 giây mới:

~~~text
10:00:00  Snapshot từ nguồn được ghi Redis L2.
10:01:59  Caffeine nạp snapshot cũ từ Redis; L1 TTL 30s.
10:02:00  Redis TTL hết.
10:02:29  Caffeine L1 mới hết hạn.
~~~

Snapshot có thể được phục vụ trong **149 giây từ lần nạp gốc**, dù L2 TTL chỉ 120 giây. Nếu nghiệp vụ quy định hard budget 120 giây từ sourceReadAt, L1 cần kiểm `freshUntil` hoặc có cơ chế variable expiration thích hợp; **không reset mốc freshness** khi nạp từ tầng khác.

### 7.5. Khi nào nên dùng expiration khác nhau theo entry?

Caffeine hỗ trợ chính sách expiration tùy entry qua API thích hợp, nhưng cần thiết kế theo `sourceReadAt`/`freshUntil` đáng tin, clock skew và trường hợp remaining TTL ≤ 0. Không tự đưa code tính `expiresAt - System.currentTimeMillis()` vào loader rồi bỏ qua overflow/đồng hồ lệch. Nếu không cần policy động, dùng expiration cố định **đủ ngắn hơn freshness budget** và check deadline tuyệt đối ở service có thể đơn giản, dễ kiểm thử.

## 8. `refreshAfterWrite` khác `expireAfterWrite`

Một nhu cầu khác là **làm mới nền** thay vì xóa entry đúng lúc hết hạn, để request đọc hot key không phải chịu toàn bộ thời gian load. Caffeine có `refreshAfterWrite` cho loading cache.

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(repository::loadSnapshot);
~~~

**Đọc đúng semantics:**

- `refreshAfterWrite(20s)` khiến entry **đủ điều kiện refresh** sau khoảng đó; không phải một cron tự refresh mọi key mỗi 20 giây.
- Một lượt truy cập sau ngưỡng có thể **kích hoạt refresh bất đồng bộ**, trong khi value cũ còn được phục vụ trong quá trình refresh, nếu chưa bị expiration loại khỏi cache.
- `expireAfterWrite(2m)` vẫn là giới hạn expiration riêng. Nếu refresh thất bại và entry hết hạn, một lượt `get` có thể phải load lại theo miss path.
- Hành vi đồng thời khi reload, hợp nhất refresh và exception phụ thuộc Caffeine/loader API đang dùng; test với đúng version.
- Cấu hình executor và refresh duration là một phần capacity planning. Nếu refresh gọi JDBC blocking, phải hạn chế background tasks/DB connections.

### 8.1. Refresh thất bại có nghĩa dữ liệu cũ luôn được trả mãi?

**Không.** Caffeine có thể duy trì value cũ qua một lần refresh failure nếu entry vẫn hợp lệ theo expiration policy; đừng coi đó là vô hạn. Với lỗi refresh lặp, cần theo dõi `refreshFailure`, tuổi snapshot, hard deadline, breaker và chọn fallback có điều kiện.

### 8.2. Expiration và refresh phục vụ hai mục tiêu

| Chính sách | Mục tiêu | Điều không bảo đảm |
| --- | --- | --- |
| `expireAfterWrite` | Không trả entry sau tuổi cache được cấu hình | Source không đổi trước khi hết hạn |
| `refreshAfterWrite` | Có cơ hội làm mới hot value khi đọc | Mọi key đều được làm mới đúng mốc hoặc refresh luôn thành công |
| `expireAfterAccess` | Giải phóng entry không còn được đọc | Tuổi tối đa của hot value |
| Event invalidation | Làm bản sao mất hiệu lực sớm khi biết thay đổi | Event luôn tới mọi pod, theo thứ tự, ngay lập tức |
| Revision/freshUntil validation | Chặn một số dữ liệu cũ theo hợp đồng | Nguồn revision metadata luôn mới nếu chính nó bị stale |

### 8.3. Làm mới không thay thế xác nhận giao dịch

Một product display snapshot có thể dùng refresh mềm. Nhưng khi chốt đơn hàng, giá/tồn kho cần được xác nhận bằng nguồn có transaction/consistency phù hợp; việc “Caffeine vừa refresh cách đây 1 giây” không phải bằng chứng dữ liệu đúng tại thời điểm quyết định.

## 9. Size, weight và eviction: cache có bộ nhớ hữu hạn

Nếu chỉ dùng `LoadingCache` với expiration rất dài mà không có capacity policy, hàng triệu key có thể tích lũy trong heap của từng pod. Caffeine giúp giới hạn cache:

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(repository::loadSnapshot);
~~~

`maximumSize` là một giới hạn quản lý dựa trên số entry; cơ chế admission/eviction của Caffeine cố gắng giữ lại những key hữu ích hơn thay vì nhận và giữ mọi thứ. `estimatedSize()` có thể bao gồm trạng thái đang chờ maintenance và không nên xem là số live entries tuyệt đối ở mọi thời điểm.

### 9.1. Cache key dài đuôi có thể đẩy key nóng ra

~~~text
Nhóm nóng: 500 sản phẩm chiếm 80% request
Nhóm dài đuôi: 300.000 sản phẩm hiếm khi đọc
Capacity L1: 20.000 entries
~~~

Nếu tải long-tail tăng, các quyết định admission/eviction ảnh hưởng hit ratio và DB QPS. Không tối ưu chỉ theo `maximumSize`; cần nhìn phân phối key, tần suất đọc, cost của source load và retained heap.

### 9.2. `maximumWeight` khi value kích thước khác nhau

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((ProductKey key, ProductSnapshot value) ->
            estimateWeightBytes(value))
        .build(repository::loadSnapshot);
~~~

`estimateWeightBytes` là hàm **ước lượng** của ứng dụng, phải trả trọng số nguyên không âm theo contract. Ví dụ giới hạn tổng trọng số 64 MiB chỉ chính xác nếu `weigher` đo/ước lượng đúng footprint mà bạn cần quản lý; Caffeine **không tự biết byte heap thực**, và weight thường được tính ở lúc tạo/thay entry chứ không theo dõi từng mutation của object value. Vì thế nên dùng immutable snapshots và heap profiling.

**Không dùng `maximumSize` và `maximumWeight` đồng thời như hai giới hạn độc lập**; chọn một chiến lược capacity phù hợp với builder/provider. Các ví dụ minh họa là các cache config thay thế nhau, không phải ghép tất cả dòng vào cùng một builder.

### 9.3. Phân biệt eviction và invalidation

- **Eviction:** cache loại key vì policy dung lượng/admission, không có nghĩa nguồn đã thay đổi.
- **Expiration:** entry quá thời gian hợp lệ.
- **Invalidation:** ứng dụng chủ động xóa do thay đổi nghiệp vụ, sự kiện hoặc reset.
- **Refresh:** nạp bản mới, có thể giữ bản cũ tạm thời theo policy.

Từng hiện tượng tác động tới hit/miss và source load khác nhau. Caffeine có stats/removal notifications theo cấu hình giúp phân tích, nhưng vẫn cần đối chiếu DB QPS, API latency và stale reads.

## 10. Thiết kế cache key: lazy loading chỉ đúng khi key định danh đúng value

`LoadingCache` tin rằng cùng key có thể tái sử dụng cùng value. Nếu key thiếu dimension, cache có thể trả **sai dữ liệu với hit ratio rất đẹp**.

| Value phụ thuộc | Ví dụ cần cân nhắc trong key | Rủi ro nếu bỏ |
| --- | --- | --- |
| Tenant | `tenantId` | Lẫn dữ liệu khách hàng |
| Locale | `vi-VN` / `en-US` | Trả mô tả sai ngôn ngữ |
| Currency | `VND` / `USD` | Trả giá/đơn vị sai |
| Price segment | `retail` / `wholesale` | Lộ giá không đúng nhóm |
| Schema version | `v4` | Cache value cũ không còn tương thích code |
| Feature flags tác động value | Giá trị flag/version phù hợp | Kết quả giữa các biến thể bị trộn |
| Authorization scope | Scope hoặc tránh cache value nhạy cảm | Data leak giữa người dùng/role |

### 10.1. Canonical hóa ổn định

Hai cách biểu diễn cùng tenant/product phải ánh xạ cùng logical key **khi nghiệp vụ cho phép**:

~~~text
tenant:42:product:P123
tenant:042:product:P123
~~~

Nếu “042” chỉ là cách viết cùng ID 42, phải chuẩn hóa. Nếu ID là string và “042” là tenant khác “42”, không được tự strip leading zeros. **Domain schema quyết định canonicalization**, không phải một `toLowerCase()` tùy tiện.

### 10.2. Value object phải immutable

~~~java
record ProductDetails(
    String productId,
    long revision,
    List<String> tags
) {
    ProductDetails {
        tags = List.copyOf(tags);
    }
}
~~~

CHM/Caffeine bảo vệ cấu trúc map và cache operations, **không ngăn thread khác sửa một nested object mutable** mà nhiều reader đang giữ. Dùng immutable snapshot; nếu nested element mutable, `List.copyOf` không deep-copy.

### 10.3. Key bùng nổ làm cache không hiệu quả

`search:{query}:{sort}:{filters}:{page}:{locale}:{user}` có thể sinh hàng triệu key ít tái sử dụng. Lazy loading có lợi hơn eager prewarm trong trường hợp này nhưng vẫn phải áp dụng admission/size cap. Nếu một value gần như không bao giờ được đọc lần thứ hai, lưu vào cache có thể tốn heap và thao tác maintenance hơn lợi ích tránh source load.

## 11. Kết hợp Caffeine L1 và Redis L2: loader không nhất thiết đọc DB trực tiếp

Trong một cụm Spring Boot, cách sử dụng hữu ích là để `LoadingCache` đóng vai trò **L1**, còn loader **đọc Redis L2 trước**:

~~~mermaid
flowchart TD
    U["Request GET K"] --> L{"LoadingCache L1 get(K)"}
    L -->|Hit| H["Trả bản local"]
    L -->|Miss| R{"Loader đọc Redis L2"}
    R -->|Hit hợp lệ| P["Điền Caffeine L1"]
    P --> H
    R -->|Miss| D["Nguồn có timeout / load budget"]
    D --> V["Kiểm revision và freshness"]
    V --> S["Publish L2 có điều kiện"]
    S --> P
~~~

### 11.1. Skeleton loader nhiều tầng

~~~java
interface SharedSnapshotCache {
    ProductSnapshot readValid(ProductKey key);
    void publishIfAcceptable(ProductKey key, ProductSnapshot snapshot);
}

@Bean
LoadingCache<ProductKey, ProductSnapshot> productL1(
    SharedSnapshotCache redisL2,
    ProductRepository repository
) {
    return Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(15))
        .recordStats()
        .build(key -> {
            ProductSnapshot shared = redisL2.readValid(key);
            if (shared != null) return shared;

            ProductSnapshot loaded = repository.loadSnapshot(key);
            redisL2.publishIfAcceptable(key, loaded);
            return loaded;
        });
}
~~~

Đây là skeleton mô tả luồng. `SharedSnapshotCache`, `ProductRepository`, timeout, `readValid` và `publishIfAcceptable` phải được ứng dụng hiện thực; `publishIfAcceptable` không tự có trong Redis. Với event update đồng thời, phải quyết định revision validation ở đâu và khi nào một loader cũ được phép trả snapshot cho request.

### 11.2. Tại sao có Redis L2 mà vẫn có nhiều DB loads?

~~~text
8 pods đồng thời miss L1.
8 loaders kiểm Redis L2 cùng lúc -> miss.
8 loaders đều gọi PostgreSQL.
8 loaders cùng cố publish Redis.
~~~

L1 single-flight **chỉ gộp trong từng pod**. Để giảm duplicate DB loads cấp cụm, có thể chọn per-key Redis lease với owner token và **compare-token-and-delete**; loser chờ/recheck Redis có deadline + jitter. Nhưng Redis lock/failover không bảo đảm mutual exclusion mạnh cho giao dịch, và lease hết hạn không thể ngăn một loader cũ ghi snapshot sau đó.

### 11.3. Không để Redis lỗi trở thành “tất cả cùng đọc DB”

Khi `Redis GET` timeout, đó là **L2 unavailable**, không phải key chắc chắn không tồn tại. Nếu loader xử lý mọi lỗi Redis như một miss rồi gọi DB, sự cố Redis có thể gây bão tải nguồn. Cần bulkhead cho source, retry budget, breaker và fallback theo độ mới dữ liệu; đôi khi trả `503` là tốt hơn làm sập database.

### 11.4. Quản lý TTL qua hai tầng

Với snapshot có `freshUntil`, `readValid` phải từ chối dữ liệu quá hạn. Đường nạp Caffeine L1 cần kiểm lại absolute freshness ở điểm phục vụ; không để 15 giây L1 TTL cấp mới kéo dài một snapshot L2 gần hết hạn. Có thể dùng variable expiration hoặc các kiểm tra bắt buộc theo nghiệp vụ.

## 12. Khi loader chậm: timeout, bulkhead và thời gian chờ của request

Một `LoadingCache` synchronous đơn giản chạy loader trên đường lấy value; nếu loader chặn ở database, request gọi `get` có thể chờ. Nhiều request cùng key có thể chia sẻ một computation thay vì đồng loạt đọc DB, nhưng **số thread chờ** và **latency người dùng** vẫn là chi phí thật.

### 12.1. Tách ba thời gian

~~~text
Request deadline: toàn bộ thời gian cho một API response.
Loader timeout: giới hạn thời gian truy vấn Redis/DB/HTTP nguồn.
Cache expiration: khoảng thời gian value được xem là có thể dùng.
~~~

Chúng không đồng nghĩa. Một TTL 30 giây **không giới hạn loader 30 giây**, và source timeout 500 ms **không quy định snapshot hợp lệ trong 500 ms**.

Ví dụ ngân sách request giả định 900 ms:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Validate + authorization | 80 ms |
| Đọc L1/L2 | 70 ms |
| Loader/source (gồm retry nếu được phép) | 600 ms |
| Serialize/response margin | 150 ms |

Nếu một request đã dùng 600 ms trước khi vào `cache.get`, không được cho loader thêm 600 ms như thể request vừa bắt đầu. Khi có nhiều tầng, phải truyền **remaining deadline** hoặc chặn tại nơi phát sinh I/O.

### 12.2. Bulkhead bảo vệ source giữa các key khác nhau

~~~mermaid
flowchart TD
    A["Nhiều L1 miss ở các key khác nhau"] --> B["LoadingCache theo từng key"]
    B --> C{"Có suất trong source bulkhead?"}
    C -->|Có| D["Truy vấn nguồn có timeout"]
    D --> E["Snapshot/revision validation"]
    E --> F["Điền cache"]
    C -->|Không| G["Fail/bounded wait/fallback theo policy"]
~~~

L1 coalescing chỉ gộp cùng key, không giới hạn số key khác nhau cùng được nạp. Nếu 10.000 key miss đồng thời và DB chịu được 40 truy vấn active từ cả service, cần một giới hạn cấp dependency/cụm được thiết kế đúng; `Semaphore(40)` **trên mỗi pod** khi có 10 pod có thể cho tới 400 truy vấn đồng thời.

### 12.3. Retry trong loader có thể tạo bão

~~~text
500 keys bị miss và database timeout.
Mỗi loader retry 3 lần bổ sung.
Tối đa 500 × (1 + 3) = 2.000 source attempts.
~~~

Nếu API gateway, service và database driver cũng retry độc lập, số attempts còn có thể nhân nhau. Một policy lành mạnh phải phân loại lỗi transient, giới hạn attempts, dùng exponential backoff + jitter, deadline tổng, retry budget và source concurrency cap. **Jitter chỉ phân tán retry theo thời gian, không giảm tổng số attempts tối đa.**

### 12.4. Dùng async cache có tự giải quyết block không?

`AsyncLoadingCache` trả `CompletableFuture`, giúp caller tiếp tục công việc khác hoặc kết hợp bất đồng bộ. Nhưng nếu dùng `supplyAsync` chạy JDBC blocking, số thread/connection vẫn hữu hạn. Hủy future chưa chắc hủy được truy vấn JDBC đang chạy; cần timeout ở driver/dependency và executor/bulkhead có giới hạn. Không chuyển từ sync sang async chỉ để tạo vô hạn future cho các key đang miss.

## 13. Invalidation và phiên bản: loader không thể tự biết DB vừa đổi

`LoadingCache` biết khi nào một entry absent/expired và cách gọi loader, nhưng **không quan sát trực tiếp transaction của database**. Một snapshot được load không nhất thiết giữ được tính đúng đắn sau khi một writer khác commit dữ liệu mới.

### 13.1. Hai đường thời gian khác nhau

~~~mermaid
sequenceDiagram
    participant R as Reader + LoadingCache
    participant D as Database
    participant W as Writer
    participant E as Invalidation
    R->>D: Load P123 từ nguồn
    D-->>R: Snapshot revision 10
    Note over R: Computation còn đang chạy
    W->>D: COMMIT revision 11
    W->>E: ProductChanged revision 11
    E->>R: Yêu cầu invalidation L1
    Note over R: Giá trị đọc trước commit có thể vẫn tồn tại trong đường xử lý
~~~

**Không được kết luận** “vì `cache.get` là nguyên tử theo key, mọi read sau DB commit chắc chắn nhận revision mới”. Thứ tự của cache computation, local invalidation và publication cụ thể còn phụ thuộc giao thức và provider; bên ngoài JVM, sự kiện invalidation có thể trễ/mất. Một loader đã có snapshot v10 cũng có thể được caller khác dùng hoặc được publish bằng một API khác sau khi nguồn chuyển v11.

Với các đường tự viết `getIfPresent -> load -> put` hoặc `put` sau khi nhận sự kiện, nguy cơ **read–invalidate–put** càng rõ:

~~~text
Reader bắt đầu nạp v10.
Writer commit v11 rồi invalidates cache.
Reader nạp xong v10 và put lại sau invalidation.
~~~

Để tránh stale fill, cần một giao thức version/epoch tương ứng với **tất cả đường put**; Caffeine không tự hiểu revision của nghiệp vụ.

### 13.2. Thứ tự cập nhật nguồn và cache

Đối với cache-aside:

~~~text
DB transaction:
    UPDATE product SET revision = 11 ...
    INSERT outbox ProductChanged(revision=11)
    COMMIT cả hai

Sau commit:
    Relay/CDC publish event
    Consumer invalidate/update Redis L2
    Fanout invalidation/revision tới các Caffeine L1
~~~

Nếu không dùng outbox, callback after-commit có thể **mất sự kiện** khi process chết sau commit nhưng trước publish. Nếu chọn outbox, event vẫn có thể tới trễ hoặc lặp; consumer phải xử lý idempotent và version.

**Không evict cache trước khi transaction commit** rồi tuyên bố đã cập nhật: request khác có thể miss và nạp bản DB cũ trước khi transaction hoàn thành, hoặc transaction rollback.

### 13.3. Chống publish bản thấp hơn revision tối thiểu

Một thiết kế khái niệm:

~~~text
On event ProductChanged(K, revision=11):
    atomically relative to local publish(K):
        minKnownRevision[K] = max(minKnownRevision[K], 11)
        invalidationEpoch[K]++
        invalidate L1[K]

On loader completion(K, snapshot v10):
    atomically relative to invalidation(K):
        if snapshot.revision < minKnownRevision[K]:
            reject snapshot, bounded reload or fail
        else if epoch changed since loader started:
            revalidate/reject as policy requires
        else:
            allow put
~~~

**Phải nguyên tử tương đối với thao tác local publish**: nếu chỉ kiểm epoch rồi ở một bước khác put, event có thể chen giữa. Có thể dùng per-key gate, một state machine versioned hoặc primitive phù hợp. Metadata epoch cũng phải được quản lý vòng đời và dung lượng; giữ một map epoch vô hạn sẽ tạo leak khác.

Ngay cả khi local guard đúng, nếu **event chưa đến** pod thì local epoch chưa biết revision 11. Với quyết định consistency mạnh, phải kiểm source/metadata đủ nhất quán ở điểm quyết định.

### 13.4. Phạm vi invalidation trong cụm

~~~text
Pod A: Caffeine LoadingCache A — revision 10
Pod B: Caffeine LoadingCache B — revision 10
Redis L2: revision 10
DB commit: revision 11
~~~

Gọi `cache.invalidate(key)` trong pod A **không xóa cache của pod B**. Xóa key trong Redis L2 cũng không tự xóa mọi L1. Muốn fanout, cần sự kiện đến từng pod, hoặc một đường đọc xác minh revision; với Redis Pub/Sub, pod offline có thể bỏ lỡ event. Một Redis Streams consumer group chung cho mọi pod có semantics **chia việc**, không tự broadcast mỗi event tới từng JVM.

### 13.5. Invalidation trên dữ liệu nhạy cảm

Không dùng Caffeine local snapshot và TTL như chứng minh quyền vừa thu hồi không còn hiệu lực ngay, hay giá chốt đơn vẫn đúng sau update. Với các điểm quyết định ấy, nguồn chân lý và transaction/version guard theo nghiệp vụ là bắt buộc; cache chỉ là một tối ưu đã được giới hạn mức stale.

## 14. Caffeine trực tiếp và Spring Cache annotation: hai lớp khác nhau

Ví dụ trước dùng bean `LoadingCache<ProductKey, ProductSnapshot>` được inject trực tiếp. Spring Cache abstraction dùng `CacheManager`, `@Cacheable`, `@CacheEvict` và các adapter. Có thể dùng cả hai, nhưng không được cho rằng **mọi bean Caffeine đều tự trở thành cache được annotation quản lý**.

### 14.1. Dùng Caffeine trực tiếp

~~~java
@Service
final class ProductReadService {
    private final LoadingCache<ProductKey, ProductSnapshot> local;

    ProductReadService(LoadingCache<ProductKey, ProductSnapshot> local) {
        this.local = local;
    }

    ProductSnapshot find(ProductKey key) {
        return local.get(key);
    }
}
~~~

Bạn chủ động chọn key type, loader, thời điểm `get` và điểm `invalidate`, dễ đo từng lời gọi. Code phải quản lý exception/freshness và fanout.

### 14.2. Dùng `@Cacheable` với `CaffeineCacheManager`

~~~java
@Bean
CaffeineCacheManager caffeineCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productSnapshots");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    return manager;
}

@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(new ProductKey(tenantId, productId));
}
~~~

Đây là hai đoạn minh họa cần được đặt trong các class cấu hình/service cùng imports Spring/Caffeine phù hợp và bật caching qua cấu hình ứng dụng. Với annotation, phương thức trở thành **đường loader** ở cache abstraction khi miss; với bean `LoadingCache` trực tiếp, loader được khai báo ở `build(loader)`. Đây **không mặc nhiên là cùng một cache instance**.

### 14.3. Ý nghĩa của `sync = true`

`sync=true` yêu cầu cache provider phối hợp một phép tải cùng key khi provider hỗ trợ; nó **không tự trở thành distributed lock** giữa các JVM. Semantics thực tế phụ thuộc `CacheManager`/provider, Spring proxy và version framework.

Trong Spring proxy mode, self-invocation từ method khác trong **cùng bean** thường bỏ qua interceptor. Nếu một method gọi `this.find(...)`, annotation có thể không hoạt động như mong đợi. Cần integration test và tracing thực, không chỉ đọc annotation.

### 14.4. `ConcurrentMapCacheManager` không tự có TTL

~~~java
@Bean
CacheManager cacheManager() {
    return new ConcurrentMapCacheManager("productSnapshots");
}
~~~

Spring `ConcurrentMapCacheManager` dùng cấu trúc concurrent map local, không tự cung cấp `expireAfterWrite`/`maximumSize` chỉ vì bạn gắn `@Cacheable`. Khi cần TTL và capacity trong JVM, phải chọn provider như Caffeine và cấu hình rõ.

### 14.5. Tránh double caching không có chủ đích

Nếu `@Cacheable` bao quanh một method mà bên trong lại gọi bean `LoadingCache.get`, bạn có thể vô tình tạo **hai L1 caches** có TTL, key format và invalidation khác nhau. Điều này làm số liệu hit/miss khó giải thích và có thể kéo dài tuổi snapshot. Chỉ giữ đa tầng có chủ đích với thứ tự rõ, ví dụ `Caffeine L1 → Redis L2 → DB` và policy freshness xuyên tầng.

## 15. Quan sát và tối ưu LoadingCache bằng số liệu

Trong cấu hình `recordStats()`, `LoadingCache.stats()` trả các thống kê cache có thể đọc:

~~~java
import com.github.benmanes.caffeine.cache.stats.CacheStats;

CacheStats stats = cache.stats();
double hitRate = stats.hitRate();
long hitCount = stats.hitCount();
long missCount = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long evictionCount = stats.evictionCount();
long loadNanos = stats.totalLoadTime();
~~~

Dữ liệu là số đếm tích lũy/đo trong phạm vi cache instance và instrumentation được bật; khi báo tỷ lệ theo phút cần tính **delta giữa hai thời điểm**, phân biệt counters sau pod restart.

### 15.1. Metrics không được nhầm ý nghĩa

| Metric | Câu hỏi | Cảnh báo |
| --- | --- | --- |
| Cache hit/miss | Bao nhiêu `get` tránh load local? | Hit cao không chứng minh value đủ mới |
| Load success/failure | Loader chạy thành công hay lỗi bao nhiêu lần? | Không mặc nhiên bằng số request hay số source attempts khi loader có retries |
| Total load time | Loader tốn bao lâu tổng cộng? | Muốn p95/p99, cần timer/histogram theo operation |
| Eviction count/weight | Có pressure từ capacity không? | Không tự tương đương số invalidation |
| Estimated size | Cache giữ khoảng bao nhiêu entry? | Maintenance/expiration làm số ước lượng lệch live entries |
| Java heap/GC | L1 có ăn quá heap làm tăng pause không? | Không chỉ đo `maximumSize` |
| Redis GET QPS | L1 có thật giảm round trip L2 không? | L1 miss tăng có thể khiến Redis nghẽn |
| DB QPS, connections | Có giảm tải nguồn không? | Refresh/retry cũng tiêu thụ nguồn |
| Source revision / data age | Bản được trả có đúng policy không? | Không có sẵn trong Caffeine CacheStats |
| API p50/p95/p99 | Cache cải thiện thời gian người dùng thế nào? | P50 tốt nhưng p99 có thể xấu do cold misses |

### 15.2. Công thức xấp xỉ tải nguồn của cache hai tầng

Giả sử request rate `R`, hit ratio L1 là `H_1`, hit ratio L2 **trong những request miss L1** là `H_2`. Nếu bỏ qua refresh, retry, multi-key operations và duplicate loads:

\[
\text{DB loads/s} \approx R(1-H_1)(1-H_2)
\]

Ví dụ `R=1.200/s`, `H_1=80\%` và `H_2=90\%`:

\[
1.200\times0,2\times0,1\approx24\text{ DB loads/s}
\]

Nhưng nếu loader có retries, cache stampede hay prewarm, DB attempts thực có thể cao hơn. Nếu có single-flight/coalescing, load operations thấp hơn số request miss. Vì thế phải đo **logical miss**, **actual loader invocation**, **source attempt** và **retry** riêng biệt.

### 15.3. Cardinality của metrics

Không dùng toàn bộ `tenantId`, `productId` hay raw cache key làm labels trong hệ thống metrics cho từng request: số series có thể tăng tới hàng triệu. Dùng `cacheName`, `loadStatus`, `dependency`, `zone`, `deploymentVersion`; muốn điều tra key cụ thể thì dùng trace/log được lấy mẫu và kiểm soát quyền truy cập.

## 16. Kiểm thử LoadingCache theo những bảo đảm thực sự cần

Không chỉ viết test “get trả được value”. Một cache được xem là có ích khi **miss đúng thì load, hit đúng thì không load, lỗi không bị diễn giải sai, TTL không bị gia hạn tùy tiện và concurrency không tạo bão nguồn**.

### 16.1. Test A — hai lần get cùng key chỉ tải một lần khi còn hiệu lực

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LoadingCacheBasicsTest {
    @Test
    void loadsOnlyOnMissAndReusesTheHit() {
        AtomicInteger loaderCalls = new AtomicInteger();
        LoadingCache<String, String> cache =
            Caffeine.newBuilder().maximumSize(100)
                .build(k -> "value-" + loaderCalls.incrementAndGet());

        assertEquals("value-1", cache.get("P123"));
        assertEquals("value-1", cache.get("P123"));
        assertEquals(1, loaderCalls.get());
    }
}
~~~

Test không cần database thật để xác nhận primitive của cache. Muốn xác nhận tổng source calls trong hệ đa tầng, dùng integration test với Redis/repository thật hoặc một adapter có counter rõ.

### 16.2. Test B — 24 thread cùng key, một loader thành công

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LoadingCacheConcurrencyTest {
    @Test
    void coalescesOneSuccessfulLoadForSameKey() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch releaseLoader = new CountDownLatch(1);

        LoadingCache<String, String> cache =
            Caffeine.newBuilder().maximumSize(100).build(key -> {
                calls.incrementAndGet();
                loaderEntered.countDown();
                if (!releaseLoader.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test loader timed out");
                }
                return "revision-12";
            });

        ExecutorService pool = Executors.newFixedThreadPool(24);
        try {
            List<Future<String>> results = new ArrayList<>();
            for (int i = 0; i < 24; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    return cache.get("P123");
                }));
            }

            start.countDown();
            assertTrue(loaderEntered.await(5, TimeUnit.SECONDS));
            releaseLoader.countDown();

            for (Future<String> result : results) {
                assertEquals(
                    "revision-12", result.get(5, TimeUnit.SECONDS)
                );
            }
            assertEquals(1, calls.get());
        } finally {
            releaseLoader.countDown();
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Điều test chứng minh:** với một cache instance, một key vắng mặt, loader thành công và không có concurrent invalidation, các thread có thể tái sử dụng cùng kết quả. **Không** chứng minh khi loader timeout, nhiều pod cold start hoặc Redis failover thì toàn cụm chỉ có một DB load.

### 16.3. Test C — hết hạn bằng ticker giả, không dùng sleep

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class LoadingCacheExpirationTest {
    @Test
    void reloadsAfterExpireAfterWrite() {
        AtomicLong tickerNanos = new AtomicLong();
        AtomicInteger loads = new AtomicInteger();

        LoadingCache<String, String> cache =
            Caffeine.newBuilder()
                .ticker(tickerNanos::get)
                .expireAfterWrite(30, TimeUnit.SECONDS)
                .build(key -> "v" + loads.incrementAndGet());

        assertEquals("v1", cache.get("P123"));
        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(29));
        assertEquals("v1", cache.get("P123"));
        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertEquals("v2", cache.get("P123"));
        assertEquals(2, loads.get());
    }
}
~~~

`ticker` mô phỏng thời gian bên trong cache, phù hợp để test expiration mà không ngủ thật. Nó **không điều khiển đồng hồ database, Redis hay `Instant.now()`**; nếu code có `freshUntil` riêng, inject `Clock` hoặc một time source kiểm soát được cho service và kiểm thử logic tuổi nguồn tách biệt.

### 16.4. Test D — loader lỗi không biến thành NotFound

~~~text
Given: Loader GET product P123 ném timeout từ database.
When: LoadingCache.get(P123).
Then:
  Request nhận failure theo contract, không phải NotFound.
  Không có snapshot giả được ghi vì timeout.
  Một request sau có thể cố load lại khi được policy cho phép.
  Breaker/retry budget phải ngăn bão requests khi lỗi kéo dài.
~~~

Test thêm trường hợp nguồn xác nhận `NotFound` thật. Nếu sử dụng value type `ProductLookup` với `NotFound`, xác nhận entry đó có TTL phù hợp và bị invalidated khi sản phẩm được tạo sau đó.

### 16.5. Test E — `getIfPresent` không tải nguồn

~~~java
AtomicInteger loads = new AtomicInteger();
LoadingCache<String, String> cache = Caffeine.newBuilder()
    .build(key -> "v" + loads.incrementAndGet());

assertNull(cache.getIfPresent("P123"));
assertEquals(0, loads.get());

assertEquals("v1", cache.get("P123"));
assertEquals(1, loads.get());
~~~

Ví dụ cần các imports/assertions thông thường từ JUnit 5. Kiểm thử này quan trọng nếu code sử dụng `getIfPresent` để tránh I/O trong một đường fallback.

### 16.6. Test F — refresh đủ điều kiện nhưng không phải cron

~~~text
1. Dùng fake ticker, LoadingCache refreshAfterWrite=20s.
2. Load K thành công, giữ v10.
3. Tăng ticker tới 21s nhưng KHÔNG gọi get(K).
4. Kiểm tra không giả định loader tự chạy theo cron.
5. Gọi get(K), chờ async refresh được kích hoạt/hoàn tất.
6. Khi refresh trả v11, kiểm tra cache được cập nhật theo policy.
7. Cho reload lỗi; kiểm tra behavior của entry cũ còn trong expiry
   và bảo đảm hard freshness deadline không bị vi phạm.
~~~

Nếu refresh dựa trên executor bất đồng bộ, test nên dùng executor/ticker điều khiển được, futures và deadline rõ, **không dựa vào sleep ngẫu nhiên**. Test với API và phiên bản Caffeine được ứng dụng dùng vì callback reload/maintenance có thể thay đổi cách quan sát timing.

### 16.7. Test G — dữ liệu mới hơn không bị bản cũ ghi đè

~~~text
1. Loader A bắt đầu đọc product v10 rồi dừng trước publish.
2. Writer commit v11, phát invalidation/revision event.
3. Pod xử lý event, cập nhật minimumRevision=11.
4. Cho A tiếp tục.
5. Nếu contract cấm regression, không được publish v10
   sau khi pod đã biết revision 11.
6. Đo response thực sự, không chỉ kiểm số lần invalidate.
~~~

Chạy thêm test với **hai pod** và một pod offline khi sự kiện được gửi; local guard chỉ chặn được event đã quan sát. Dùng latch/barrier hoặc fake adapters để ép lịch race, không phụ thuộc tốc độ máy.

## 17. Chọn lazy loading hay prewarm/async theo workload

`LoadingCache` phù hợp khi một tập key có tần suất truy cập lặp lại, nguồn nạp có độ trễ đáng kể và ứng dụng muốn dùng heap để giảm số lần đọc. Nhưng không phải mọi dataset đều nên được giữ ở L1.

### 17.1. Bốn tình huống

**A. Catalog có 500 hot keys và 300.000 long-tail keys.** Lazy loading với `maximumSize` và TTL hợp lý có thể giữ phần lớn hot set, tránh prewarm toàn bộ. Đo miss/eviction trước khi tăng cache size.

**B. Endpoint có tải tập trung ngay sau deploy.** Pod mới cold cache có thể đón nhiều request cùng key. `LoadingCache` gộp load trong một JVM; Redis L2 giúp giữa pod. Có thể prewarm **một số hot keys** có kiểm soát, nhưng không để mọi pod cùng prewarm xuống DB trong cùng một thời điểm.

**C. Source có p99 3 giây hoặc hay timeout.** Sync `LoadingCache.get` có thể khiến request thread chờ lâu. Có thể chọn `AsyncLoadingCache` cùng executor bounded, timeout/bulkhead, stale fallback theo nghiệp vụ hoặc đường trả lỗi nhanh. Không giải quyết vấn đề bằng việc tăng TTL vượt freshness budget.

**D. Kết quả gần như không bao giờ được dùng hai lần.** Cache miss liên tục cộng memory/maintenance cost có thể khiến Caffeine không đáng. Cần phân tích admission, key cardinality và chi phí source; đôi khi đọc nguồn trực tiếp hoặc batch query hợp lý hơn.

### 17.2. Một bảng quyết định

| Câu hỏi | Tín hiệu dùng LoadingCache | Khi nào cần giải pháp khác/bổ sung |
| --- | --- | --- |
| Có nhiều lượt đọc cùng key? | Caffeine hit ratio có ý nghĩa | Query key unique liên tục thì giảm hiệu quả |
| Load source có thể chặn request? | Sync loader trong budget | Async/timeout/circuit breaker khi I/O lâu |
| Value có tuổi dùng hữu hạn? | Expiration + freshness metadata | Quyết định nghiêm ngặt cần source check |
| Có nhiều pod? | Mỗi pod có L1 giảm latency | Redis L2/coordination nếu cụm cùng miss |
| Có cập nhật nguồn thường xuyên? | TTL có thể đủ nếu stale budget cho phép | Domain event, version/fencing, invalidation |
| Value lớn và không đồng đều? | Có thể đặt maximumWeight + weigher | Đo heap, admission và serialization |
| Cần bulk load? | `getAll` có thể hỗ trợ | `CacheLoader.loadAll` và batch SQL phù hợp |
| Nguồn trả NotFound hoặc timeout? | Result type/exception policy rõ | Negative caching TTL, không giấu lỗi mạng |

### 17.3. Tác động tới cache warmup

Lazy loading chuyển một phần chi phí từ **startup** sang **first request**, nên p99 sau deploy có thể tăng dù p50 ổn định sau warmup. Để cân bằng:

1. Chọn hot keys dựa trên traffic quan sát, không dựa vào toàn bộ số key.
2. Rate-limit prewarm và giới hạn đồng thời của source.
3. Phân tán thời điểm warmup giữa các pod bằng jitter.
4. Khi L2 đã warm, ưu tiên nạp Caffeine từ Redis thay vì DB.
5. Giữ `freshUntil`/revision; không tạo hạn mới cho snapshot cũ.
6. Theo dõi memory và evictions để prewarm không đẩy hot set đang phục vụ ra ngoài.

## 18. Bài thực hành: xây LoadingCache cho catalog trên nhiều pod

### 18.1. Bối cảnh

Một hệ thống có:

- 8 pod Spring Boot, mỗi pod chạy Caffeine L1; Redis L2 dùng chung; PostgreSQL là nguồn chân lý.
- 200.000 sản phẩm, trong đó 500 sản phẩm nóng chiếm 75% lượt đọc.
- API nhận trung bình 1.000 request/giây, peak 3.000 request/giây. Đọc DB mất p50 20 ms, p99 180 ms.
- Mỗi product snapshot có các thuộc tính: `tenantId`, `productId`, `locale`, `sourceRevision`, `sourceReadAt`, `freshUntil`, `displayPriceMinor`.
- Mô tả/giá **hiển thị** cho phép stale trong một khoảng do nghiệp vụ quy định; giá **chốt đơn** không được quyết định chỉ bằng cache.
- Redis L2 có lúc mất một số hot keys vì TTL, eviction hoặc failover; update sản phẩm phát domain event sau DB commit.

### Nhiệm vụ A — dựng cache và key chuẩn

1. Xây `ProductKey` immutable gồm đúng các dimension ảnh hưởng payload; kiểm tra tenant isolation và locale.
2. Viết `ProductSnapshot` immutable có revision, absolute freshness deadline và payload.
3. Cấu hình `LoadingCache` với `maximumSize`, `expireAfterWrite` và `recordStats` theo một số **giả định ban đầu** có thể điều chỉnh bằng đo lường.
4. Viết loader đọc Redis L2 trước; chỉ L2 miss mới gọi PostgreSQL.
5. Phân biệt Redis `MISS` với `UNAVAILABLE`: không cho mọi request tự đọc DB khi Redis lỗi.

### Nhiệm vụ B — chứng minh coalescing trong phạm vi một pod

~~~text
Given: cache K chưa có, source load tốn 150 ms.
When: 200 thread cùng gọi LoadingCache.get(K) trên một instance.
Then: với loader thành công và không có invalidation chen ngang,
      không có 200 source loads; kiểm số loaderCalls thật.

Next: chạy cùng test qua 8 pod cold.
Then: xác định số tải nguồn còn lại sau Caffeine và Redis L2.
~~~

Kết quả cần tách:

- `originalRequests`: 200 hoặc nhiều hơn.
- `L1Misses`: những lời gọi không tìm được L1 value hợp lệ.
- `actualL1LoaderInvocations`: số lần loader thật chạy.
- `RedisHits`, `RedisMisses`.
- `DBSourceAttempts`, gồm retry nếu có.

Không đồng nhất số miss của từng thread với số DB queries. Nếu cùng một loader đang chạy, nhiều callers có thể bị tính là miss nhưng không tự chạy load riêng.

### Nhiệm vụ C — chọn TTL và refresh theo độ mới

Giả định nguồn đọc snapshot v12 lúc 10:00:00, `freshUntil=10:02:00`, Caffeine `expireAfterWrite=15s`. Một pod L1 miss lúc 10:01:59 và đọc snapshot v12 từ Redis.

1. Tính khoảng thời gian **còn được phép** dùng v12 theo `freshUntil` (chỉ khoảng một giây).
2. Giải thích tại sao không thể phục vụ 15 giây chỉ vì L1 vừa mới put.
3. Nếu dùng `refreshAfterWrite(10s)`, mô tả lúc nào refresh được kích hoạt và dữ liệu nào được phục vụ khi refresh đang chạy.
4. Thử refresh lỗi liên tiếp; xác định khi nào phải ngừng phục vụ stale theo hard deadline.
5. Nêu sự khác nhau giữa “TTL ngắn vì freshness” và “evict vì thiếu heap”.

### Nhiệm vụ D — thiết kế lỗi và kiểm thử

Tạo các test/fault injection:

~~~text
T1: Loader thành công -> cùng key hit, không gọi DB lại.
T2: Loader ném exception -> không cache thành NotFound giả.
T3: Source trả NotFound thật -> negative caching theo TTL riêng.
T4: Fake ticker vượt expireAfterWrite -> get thực hiện load mới.
T5: 100 concurrent threads cùng miss -> số loader giảm mạnh.
T6: 8 pods cold + Redis miss -> đo duplicate DB calls toàn cụm.
T7: Redis unavailable -> DB fallback chịu quota/bulkhead.
T8: DB commit v13, loader v12 hoàn tất muộn -> chặn stale publish.
T9: Một pod bỏ lỡ event invalidation -> xử lý reconnect/freshness.
T10: Long-tail requests tăng mạnh -> maximumSize/heap/GC nằm trong budget.
~~~

Không chỉ kiểm HTTP response status. Cần đối chiếu `sourceRevision`, `freshUntil`, số loader thật, DB QPS, Caffeine hit ratio và p95/p99 trước/trong/sau mỗi sự cố.

### Nhiệm vụ E — so sánh ba chiến lược

| Phương án | Lợi thế | Giới hạn/rủi ro |
| --- | --- | --- |
| Tự dùng `ConcurrentHashMap.get/put` | Đơn giản, ít dependency | Tự phải làm TTL, eviction, single-flight; dễ load trùng |
| Caffeine `LoadingCache` mỗi pod | Lazy loading, coalescing local, TTL/capacity/stats | Loader có thể block; pod khác vẫn miss; cần invalidation |
| Caffeine L1 + Redis L2 + loader có budget | Giảm round trip và chia sẻ hot set giữa pod | Phức tạp hơn: distributed miss, failover, version, source protection |

So sánh trên **cùng workload**, không chỉ đo tốc độ `HashMap.get` nanosecond. Với cache provider có thêm overhead nhưng giảm số lần DB query và ổn định heap, end-to-end latency có thể tốt hơn nhiều.

## 19. Checklist triển khai và câu hỏi tự kiểm tra

### 19.1. Checklist trước khi đưa vào production

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| Key correctness | Key có đủ tenant/locale/currency/segment/schema và được canonicalize đúng? |
| Value safety | Snapshot immutable? Có revision và deadline nguồn nếu cần? |
| Loader ownership | Một logic nạp rõ ràng? Có phân biệt L2 hit, miss và unavailable? |
| Timeout | Lệnh Redis/DB có timeout phù hợp với request deadline? |
| Coalescing | Đã test nhiều thread cùng key trong một JVM? |
| Distributed misses | Đã đánh giá nhiều pod cùng L2 miss và DB capacity? |
| Failure semantics | Exception, `null`, NotFound, timeout có được phân biệt? |
| Negative cache | NotFound có TTL riêng, không giữ lỗi nguồn tạm thời? |
| Expiration | `expireAfterWrite`/`expireAfterAccess` được chọn theo nghiệp vụ? |
| Refresh | Hiểu rằng `refreshAfterWrite` không phải cron? Có budget background? |
| Memory | Có `maximumSize` hoặc `maximumWeight` theo heap budget? |
| Invalidation | DB commit, outbox/event và L1 fanout có giao thức rõ? |
| Stale loader | Có revision/epoch check ở điểm publish khi policy yêu cầu? |
| Spring integration | Dùng đúng CacheManager hoặc direct LoadingCache, không double caching? |
| Instrumentation | CacheStats, DB attempts, p95/p99, heap/GC, data age có đủ? |
| Resilience | Đã test Redis outage, source timeout, pod restart, event mất? |

### 19.2. Câu hỏi tự kiểm tra

1. `LoadingCache.get(key)` khác `getIfPresent(key)` như thế nào khi key chưa có?
2. Tại sao `LoadingCache` được gọi là lazy loading, không phải preload toàn bộ danh mục?
3. `Cache.get(key, mappingFunction)` khác `getIfPresent; load; put` về atomicity ra sao?
4. Nhiều thread cùng miss trong một JVM có thể được hợp nhất thế nào? Vì sao nhiều pod vẫn load trùng?
5. Một mapping function ném exception hoặc trả `null` có tự tạo entry cache hợp lệ không?
6. NotFound được xác minh khác timeout hoặc Redis unavailable ở điểm nào?
7. `getAll(keys)` có chắc chắn gọi một truy vấn batch SQL không? Điều kiện để dùng bulk loader là gì?
8. Vì sao `expireAfterWrite` không bảo đảm dữ liệu nguồn chưa đổi giữa hai lần cache load?
9. `expireAfterAccess` có phù hợp làm hard freshness limit cho hot key không?
10. `refreshAfterWrite` có chạy tự động theo lịch cho key không được đọc không?
11. Nếu refresh thất bại, có được trả bản cũ mãi không? Vai trò của `freshUntil`?
12. Tại sao một snapshot L2 gần hết hạn không được cấp TTL mới đầy đủ ở L1?
13. Khi value lớn nhỏ khác nhau, tại sao có thể dùng `maximumWeight` với weigher?
14. L1 `LoadingCache` có bảo đảm pod B nhận được invalidation từ pod A không?
15. Tại sao Caffeine không tự chặn revision 10 nếu writer đã commit revision 11?
16. `@Cacheable(sync=true)` có tương đương `LoadingCache` tự động hoặc một distributed lock không?
17. Nếu 10.000 key khác nhau miss cùng lúc, single-flight theo key đã đủ bảo vệ DB chưa?
18. Những chỉ số nào chứng minh lazy loading vừa nhanh, vừa giảm tải nguồn, **vừa đúng độ mới**?

**Tiêu chí hoàn thành:** bạn sử dụng được **Caffeine `LoadingCache` để nạp theo nhu cầu**, phân biệt chính xác hit/miss, `get` và `getIfPresent`, hiểu khả năng phối hợp các loader cùng key trong một JVM và giới hạn của nó. Bạn cấu hình TTL/refresh/capacity dựa trên yêu cầu nghiệp vụ, phân loại NotFound với lỗi nguồn, triển khai loader có timeout/budget và hiểu khi nào cần Redis L2 hay invalidation. Cuối cùng, bạn chứng minh kết quả bằng test concurrency/expiration, cache hit/miss, DB QPS, p95/p99, heap và stale reads—để **DATA_CACHING** giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
