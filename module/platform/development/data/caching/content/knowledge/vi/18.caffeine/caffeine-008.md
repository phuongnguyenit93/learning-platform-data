# Gộp tải cho cùng khóa và giới hạn khi có nhiều JVM

Một API sản phẩm có thể nhận hàng nghìn request cùng hỏi một `productId` đúng lúc cache hết hạn. Nếu mỗi request tự đọc PostgreSQL thì **1.000 request giống nhau có thể tạo 1.000 lượt truy vấn**, gây cạnh tranh connection pool, tăng p99 latency và làm nguồn dữ liệu chậm hơn. Caffeine cung cấp các API giúp **gộp công việc nạp dữ liệu cho cùng một khóa trong phạm vi một cache instance**, thường được gọi là *single-flight*, *request coalescing* hoặc *load coalescing*.

Nhưng một ứng dụng Spring Boot chạy trên 20 JVM có **20 Caffeine cache độc lập**. Nếu cùng một key miss trên tất cả JVM, Caffeine có thể gộp hàng trăm request **bên trong mỗi JVM**, nhưng nguồn vẫn có thể nhận **20 lượt nạp trùng**. Đó là ranh giới cốt lõi cần hiểu trước khi thiết kế chống **cache stampede** cho hệ thống phân tán.

Bài này thuộc chương **Caffeine** trong module **DATA_CACHING**. Mục tiêu là hiểu cơ chế gộp tải bằng `Cache.get`, `LoadingCache`, `AsyncLoadingCache` và Spring Cache, phân biệt **gộp theo key trong một JVM** với **phối hợp toàn cụm**, biết khi nào dùng Redis L2, distributed lock, backpressure, refresh hoặc read-through, rồi đo được hiệu quả mà không đánh đổi **tính đúng đắn, độ mới, dung lượng và khả năng phục hồi**.

## 1. Vấn đề bắt đầu từ những cache miss đồng thời

Xét luồng cache-aside đơn giản:

```java
ProductView getProduct(ProductKey key) {
    ProductView cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    ProductView loaded = repository.loadProduct(key);
    cache.put(key, loaded);
    return loaded;
}
```

Đoạn code có vẻ đúng khi thử với một request. Nhưng khi nhiều thread cùng chạy:

```text
T=0ms   Request A: getIfPresent(k) -> miss
T=1ms   Request B: getIfPresent(k) -> miss
T=2ms   Request C: getIfPresent(k) -> miss
T=3ms   A gọi DB
T=4ms   B gọi DB
T=5ms   C gọi DB
T=150ms A, B, C ghi lại cùng kết quả
```

Ba request có thể cùng đọc một bản dữ liệu, nhưng đã tạo ba lần tải nguồn. Với key rất nóng, các request tới trong khoảng nguồn xử lý chưa xong sẽ tăng số lượt nạp trùng.

### Cache stampede là gì?

**Cache stampede** là tình trạng nhiều request đồng thời cố tải lại dữ liệu khi cache không có một entry hợp lệ. Tình huống thường gặp:

- Key vừa hết TTL.
- Writer vừa invalidate một hot key.
- Key bị eviction vì thiếu RAM.
- Redis/L1 bị mất dữ liệu sau restart/failover.
- Nhiều instance mới được autoscale và chưa có cache nóng.
- Nhiều người dùng truy cập cùng ID không tồn tại, làm lặp một truy vấn `NOT_FOUND`.

**Gộp tải** nhằm giảm **số công việc nguồn giống nhau đang đồng thời diễn ra**, chứ không biến một dữ liệu quá hạn thành hợp lệ hoặc làm giảm mọi lượt đọc hot key khi cache vẫn hit.

## 2. Định lượng áp lực khi cùng khóa bị miss

Giả sử một key nhận:

- \(\lambda_k=8.000\) request/giây.
- Thời gian tải nguồn \(L=0{,}25\) giây.
- Không có cache hit trong khoảng đầu và mọi request đều đi thẳng xuống DB.

Một ước lượng theo tải đều:

\[
N_{\text{request trong cửa sổ tải}}\approx\lambda_k\times L
\]

\[
N\approx8.000\times0{,}25=2.000
\]

Vậy khoảng **2.000 request** có thể đến trong 250 ms trước khi lần tải đầu tiên hoàn tất. Không phải mọi request chắc chắn tạo query DB vì hệ thống còn queue, scheduler hoặc một lớp cache khác; đây là **ước lượng áp lực đầu vào** để hiểu vì sao cache miss có thể khuếch đại thành hàng nghìn thao tác nguồn.

Nếu 20 JVM nhận tải tương đối đều:

```text
8.000 req/s / 20 JVM = ~400 req/s/JVM

Trong 250ms:
  ~100 request cùng key/JVM

Không gộp: có thể hàng nghìn lượt truy vấn toàn cụm
Gộp local: lý tưởng chỉ ~1 lượt nạp/JVM trong đợt miss
          -> khoảng 20 lượt nạp toàn cụm
Gộp phân tán: có thể ít hơn nữa nếu coordination hoạt động
```

**Hai giới hạn phải được nhìn riêng:** single-flight trong Caffeine giảm tải *trong một JVM*; giảm tải xuống **một lượt load cho toàn cụm** đòi một tầng dùng chung hoặc cơ chế phối hợp khác.

## 3. Bốn khái niệm không được nhầm lẫn

| Khái niệm | Câu hỏi được giải quyết | Caffeine làm được gì? |
| --- | --- | --- |
| **Cache hit** | Có entry còn hợp lệ để trả ngay không? | Đọc value trong JVM |
| **Single-flight / coalescing** | Nếu nhiều người cùng miss một key, có chia sẻ một lần load không? | Có, với API thích hợp, **trong cùng cache instance** |
| **Eviction / expiration** | Khi nào loại entry vì dung lượng hoặc thời gian? | Có `maximumSize`, `maximumWeight`, `expireAfter*` |
| **Invalidation / consistency** | Khi nguồn đổi, entry cũ còn được phép dùng không? | Có API xóa local entry, nhưng không tự biết commit DB hoặc fan-out sang JVM khác |

**Gộp tải không đồng nghĩa cache hit:** các follower có thể phải **chờ** một loader đang chạy. Nếu loader chậm, mọi follower cùng chịu latency; chỉ có số lượt truy vấn DB giảm.

**Gộp tải không đồng nghĩa tính đúng đắn:** một loader lấy dữ liệu từ replica trễ hoặc hoàn tất sau invalidation vẫn có thể mang bản cũ. Phải thiết kế freshness và version riêng.

## 4. `Cache.get(key, mappingFunction)`: lựa chọn đầu tiên

Caffeine có API lấy hoặc tính giá trị từ một hàm khi entry chưa tồn tại. Với các lời gọi **cùng key, cùng cache instance**, Caffeine phối hợp để tránh việc hàm tính bị gọi đồng thời trùng lặp không cần thiết.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductView(UUID productId, String name, long priceMinor,
                   long sourceRevision) {}

class CachedProductReader {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductView read(UUID tenantId, UUID productId) {
        ProductKey key = new ProductKey(tenantId, productId);
        return cache.get(key, repository::loadProduct);
    }
}
```

Ở đây, `ProductRepository` là một interface/kiểu giả định có phương thức `loadProduct(ProductKey)` trả `ProductView`. Lớp kiểm tra authorization phải chạy **trước** khi gọi `read`; không đặt phép kiểm tra quyền chỉ trong loader vì loader không chạy khi cache hit.

### Tại sao cách này khác `getIfPresent` rồi `put`?

Caffeine tổ chức phép tính nạp theo key khi dùng `get(key, mappingFunction)`; trong khi đoạn `getIfPresent → load → put` thủ công **không tạo một hợp đồng gộp tải nguyên tử** giữa các thread.

Mặt khác, không nên suy luận rằng Caffeine sẽ gộp **mọi dạng thao tác**. Nếu một code path dùng `get`, code path khác lại gọi repository rồi `put` độc lập, cả hai vẫn có thể chạy load đồng thời. **Tất cả đường nạp cùng loại dữ liệu nên đi qua một điểm điều phối rõ ràng.**

### Khi loader lỗi hoặc trả null

- Nếu loader ném exception, caller nhận lỗi theo cơ chế API; không tự tạo entry cache chứa một giá trị thành công.
- Nếu loader trả `null`, Caffeine không lưu một null như một cache hit bình thường; request sau có thể lại gọi nguồn.
- Nếu hàng trăm request cùng chờ một loader thất bại, chúng có thể cùng nhận lỗi rồi cùng retry ngay lập tức: **single-flight không tự ngăn retry storm sau thất bại**.
- Negative caching `NOT_FOUND` đòi một **sentinel/DTO rõ nghĩa** và TTL riêng, không đồng nhất với `null` hoặc timeout.

**Không bọc loader bằng `catch(Exception) { return null; }` rồi coi null là sản phẩm không tồn tại.** Điều này biến lỗi nguồn thành một quyết định nghiệp vụ sai.

## 5. Caffeine gộp tải theo key, không gộp tất cả key thành một hàng đợi

Nếu đồng thời tải ba key khác nhau:

```text
Thread A -> get(k1, loader)
Thread B -> get(k1, loader)
Thread C -> get(k2, loader)
Thread D -> get(k3, loader)
```

Lý tưởng:

- A và B chia sẻ công việc cho `k1`.
- C vẫn có thể tải `k2`.
- D vẫn có thể tải `k3`.

Caffeine không tự áp một mức **“tối đa 20 truy vấn DB đang chạy trên mọi key”**. Nếu một API nhận 20.000 key khác nhau cùng miss, single-flight theo key hầu như không giảm được số lượt load.

### Bảo vệ nguồn với bulkhead riêng

Một giới hạn đồng thời toàn nguồn:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class BoundedProductLoader {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(32);

    ProductView load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(80, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceOverloadedException("loader capacity exhausted");
            }
            return repository.loadProduct(key);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new SourceOverloadedException("interrupted", e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

Đây là **minh họa bulkhead trong một JVM** với tối đa 32 lần load nguồn đồng thời, không giới hạn toàn cụm. `tryAcquire` giới hạn thời gian **chờ permit**, chưa đặt timeout cho JDBC query đang chạy; phải cấu hình timeout nguồn/HTTP request riêng.

Nếu 20 JVM cùng có semaphore 32, toàn cụm vẫn có thể có tới **640 lượt load** đồng thời. Đừng lấy giới hạn tại JVM rồi gọi đó là “DB toàn cụm chỉ chịu 32 truy vấn”.

## 6. `LoadingCache` cho một loader thống nhất

Nếu mọi entry trong cache region được tải theo cùng phương thức, có thể dùng `LoadingCache<K,V>`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> products =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build(key -> boundedLoader.load(key));

ProductView view = products.get(new ProductKey(tenantId, productId));
```

Với một key và một cache instance, `LoadingCache.get` dùng cơ chế load của Caffeine. Nó giúp tập trung logic nạp nguồn, error handling và thống kê load.

Một số điều cần để ý:

1. **Không gọi repository từ nhiều đường bypass loader** nếu muốn có single-flight đáng tin.
2. **Tránh loader phụ thuộc context không nằm trong key**, ví dụ giá phụ thuộc locale nhưng key chỉ có ID.
3. **Không viết logic đệ quy tải cùng key** từ bên trong loader; có thể gây recursion/deadlock hoặc sai semantics tùy đường gọi.
4. **Không giữ lock ứng dụng trên toàn lời gọi loader** nếu lock đó còn bị đường DB/invalidation khác cần, tránh lock-order cycle.
5. **Không cho một value mutable bị caller sửa**, làm request khác đọc dữ liệu thay đổi bất ngờ.
6. **Không đồng nhất một loader thành công với việc đã đọc phiên bản hiện hành của nguồn** nếu đang dùng read replica trễ.

`LoadingCache` là một lựa chọn triển khai **load tự động tại JVM**. Nó không tạo network coordination giữa các instance.

## 7. `AsyncLoadingCache`: nhiều caller có thể chia sẻ future

Caffeine cũng hỗ trợ cache bất đồng bộ:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;

AsyncLoadingCache<ProductKey, ProductView> asyncProducts =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(() -> boundedLoader.load(key), executor));

CompletableFuture<ProductView> future =
    asyncProducts.get(new ProductKey(tenantId, productId));
```

Các lượt `get` cùng key trong một async cache có thể nhận **công việc bất đồng bộ đang tiến hành**, thay vì tạo một future/DB load mới cho từng caller.

### Lợi ích và chi phí

- **Không chặn thread gọi** trong lúc loader chạy, nếu caller xử lý future bất đồng bộ đúng.
- Có thể giảm số lượt nạp trùng theo key và chia sẻ completion.
- Cần quản lý **executor, queue capacity, cancellation, timeout và lỗi**.
- Một JDBC query blocking vẫn tiêu thụ thread ở executor; không trở thành non-blocking I/O chỉ vì bọc trong `CompletableFuture`.
- Nếu future hoàn tất bằng lỗi, phải kiểm tra cơ chế loại bỏ/khôi phục entry thất bại theo hợp đồng Caffeine và cách caller retry.
- Nếu một caller hủy một **future dùng chung**, ảnh hưởng có thể tùy cách tầng ứng dụng dùng/truyền future; tránh cho một HTTP request tùy tiện hủy công việc mà các follower khác vẫn cần.

### Timeout follower khác với timeout loader

Một request có deadline 100 ms có thể **ngừng chờ** future sau 100 ms, trong khi loader còn 200 ms nữa mới xong. Điều này không nhất thiết có nghĩa DB query đã bị hủy hoặc cache entry sẽ không được điền.

Thiết kế tốt cần tách:

- **Timeout chờ của request**.
- **Timeout thao tác đọc nguồn**.
- **Timeout tổng của tác vụ load**.
- **Chính sách hủy tác vụ khi không còn consumer**.
- **Số lượng follower đang chờ**.

Chúng tác động tới latency và tài nguyên theo cách khác nhau. Không cấp cho mỗi follower một retry DB mới ngay khi hết thời gian chờ, vì sẽ làm mất tác dụng coalescing.

## 8. Spring Cache `@Cacheable(sync=true)`: biết đúng phạm vi

Trong Spring:

```java
@Service
class ProductQueryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "localCaffeineCacheManager",
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.loadProduct(new ProductKey(tenantId, productId));
    }
}
```

Tham số `sync=true` yêu cầu Spring thử đồng bộ việc tính giá trị cho cùng key qua khả năng của cache provider. Với cấu hình Caffeine phù hợp, mục tiêu là tránh nhiều loader chạy đồng thời cho một entry **trong cache instance của JVM đó**.

**Không suy ra**:

- `sync=true` tạo Redis distributed lock.
- `sync=true` khiến toàn bộ 20 JVM chỉ chạy một query DB.
- `sync=true` bảo đảm nhận giá trị mới nhất sau DB commit.
- `sync=true` tự kiểm tra authorization khi cache hit.
- `sync=true` có thể tùy ý kết hợp mọi tùy chọn `unless`, nhiều cache region hoặc các cache operation khác mà không xét ràng buộc của Spring.

Trong Spring Cache, các tổ hợp với `sync=true` có những giới hạn cụ thể theo phiên bản/contract; kiểm tra tài liệu phiên bản chạy thật và viết integration test với `CacheManager` thật.

### Bẫy proxy và self-invocation

Nếu một method trong cùng bean gọi trực tiếp `this.read(...)`, lời gọi có thể **bỏ qua Spring cache interceptor/proxy**. Khi đó, `@Cacheable` không áp dụng và việc gộp tải mong đợi cũng không diễn ra.

Tương tự, nếu authorization nằm **bên trong method được cache**, một cache hit có thể bỏ qua thân method. Đặt kiểm tra quyền tại façade/lớp luôn chạy trước cache access, đồng thời key gồm tenant và những chiều ảnh hưởng kết quả.

### Cấu hình mẫu CaffeineCacheManager

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineConfig {
    @Bean("localCaffeineCacheManager")
    CacheManager localCacheManager() {
        var manager = new CaffeineCacheManager("productCard");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
```

Ví dụ còn cần import, constructor và `@EnableCaching` hoặc cấu hình tương ứng của dự án. Bật cache cho từng JVM **không làm cache trở thành singleton toàn cụm**.

## 9. Kịch bản hai JVM: mức trần gộp tải local

Giả sử có **hai JVM A và B**, mỗi JVM nhận 100 request cùng key `p-42` trong 200 ms, và DB load mất 300 ms.

```mermaid
sequenceDiagram
    participant A1 as Requests tại JVM A
    participant CA as Caffeine A
    participant B1 as Requests tại JVM B
    participant CB as Caffeine B
    participant DB as PostgreSQL
    A1->>CA: 100 request GET p-42
    B1->>CB: 100 request GET p-42
    CA->>DB: 1 load p-42 (local leader A)
    CB->>DB: 1 load p-42 (local leader B)
    DB-->>CA: ProductView
    DB-->>CB: ProductView
    CA-->>A1: Follower nhận giá trị
    CB-->>B1: Follower nhận giá trị
```

Nếu các request thực sự cùng overlap và đều qua API single-flight của Caffeine, tổng query DB trong ví dụ có thể giảm từ **200 xuống khoảng 2**. Đây là một **kết quả lý tưởng có điều kiện**: khi có eviction, TTL ngắn, lỗi loader, invalidate giữa chừng hoặc nhiều đường bypass, số load có thể cao hơn.

### Tổng số JVM là một giới hạn thô, không phải bảo đảm

Nếu có \(J\) JVM và mỗi JVM có một leader cho cùng key trong một đợt miss:

\[
N_{\text{load,cluster}}\approx J
\]

Nhưng \(J\) là con số lý tưởng cho **một cửa sổ nạp ổn định**. Không có bảo đảm số load cả cụm luôn nhỏ hơn hoặc bằng \(J\): fail/retry, nhiều đợt miss, cache invalidation trong khi load và instance mới khởi động có thể khiến số lượt load lớn hơn.

Nếu nguồn rất đắt hoặc chỉ cho phép một lượt tính toán toàn cụm, phải thêm một tầng phối hợp hoặc thay đổi chiến lược dữ liệu.

## 10. Redis L2 dùng chung giúp gì cho local Caffeine?

Mẫu hai tầng phổ biến:

```mermaid
flowchart LR
    A[API A] --> CA[Caffeine A]
    B[API B] --> CB[Caffeine B]
    C[API C] --> CC[Caffeine C]
    CA -->|miss| R[(Redis L2)]
    CB -->|miss| R
    CC -->|miss| R
    R -->|L2 miss| DB[(PostgreSQL)]
```

Ưu điểm:

- Nếu JVM A đã điền Redis L2, JVM B/C miss L1 sau đó có thể **hit L2**, không phải đọc DB.
- Redis sống độc lập với vòng đời API instance (tùy hạ tầng, TTL và availability), giúp giảm cold-load sau deploy.
- Redis có thể chia sẻ value giữa những JVM mà mỗi JVM ít đọc lại cùng key.
- Caffeine tiếp tục giảm số GET Redis cho key cực nóng.

Nhưng một **Redis key miss không tự tạo một loader duy nhất**:

```text
A: L1 miss, Redis miss -> query DB
B: L1 miss, Redis miss -> query DB
C: L1 miss, Redis miss -> query DB
```

Cả A, B, C có thể cùng miss Redis **trước khi A kịp ghi value**. Redis là shared cache, **không tự là distributed single-flight** cho cache-aside.

### Chi phí bổ sung của hai tầng

Cần xử lý:

- TTL L1 và TTL L2 khác nhau.
- Invalidation sau commit đến tất cả bản sao L1 và L2.
- Source revision và stale fill trong các loader đồng thời.
- Memory của nhiều bản Caffeine.
- Redis network failure, eviction, hot shard và replica lag.
- Mỗi tầng có admission/negative caching policy khác nhau.

**Không thêm Redis chỉ để “chữa mọi stampede”**. Hãy đo số lượt load nguồn trước/sau, xem Redis L2 có tăng reuse thực sự không và cần phối hợp phân tán đến mức nào.

## 11. Khi nào cần distributed single-flight?

Một distributed coordinator có chi phí và rủi ro riêng. Nên cân nhắc nếu:

1. Một key nóng bị miss trên nhiều JVM cùng lúc.
2. **Mỗi lần load nguồn rất đắt**: aggregation, báo cáo, query nặng, gọi third-party API có quota.
3. Dù Caffeine local đã gộp, tổng load khoảng số JVM vẫn **vượt khả năng nguồn**.
4. Có thể xác định một **khóa phối hợp an toàn theo tenant và representation**.
5. Có cơ chế timeout, rollback, version guard và degraded behavior khi coordinator lỗi.

Không nhất thiết cần distributed lock nếu:

- Một lượt load nguồn rẻ, 20 JVM load song song vẫn trong SLO/DB budget.
- L2 có hit rate cao và trùng miss hiếm.
- Dữ liệu không cần load từ nguồn mà có thể phát hành snapshot/prewarm.
- Chi phí phối hợp Redis cao hơn số query tránh được.

### Quyết định theo tải thực, không theo khẩu hiệu

| Số JVM đồng thời miss | Chi phí một load | Phương án cân nhắc |
| ---: | --- | --- |
| 2 | DB 2 ms, nguồn dư công suất | Caffeine single-flight có thể đủ |
| 20 | DB 5 ms, nguồn dư công suất | Thường ưu tiên L2 và giám sát |
| 40 | Aggregation 700 ms | Distributed coalescing có thể đáng giá |
| 100 | Dịch vụ ngoài giới hạn 5 req/s | Cần coordination + rate limit, có thể precompute |
| Bất kỳ | Load chứa side effect nghiệp vụ không idempotent | Không đặt side effect vào cache loader; thiết kế nguồn có thẩm quyền |

Các con số là **ví dụ định tính**, không phải ngưỡng cố định.

## 12. Distributed lock trong Redis: làm được gì và không làm được gì?

Một mô hình phối hợp đơn giản:

```text
1. GET cache key -> miss
2. Thử SET lock-key owner-token NX PX 3000
3. Giành được lock -> leader đọc nguồn
4. Leader ghi cache nếu version hợp lệ
5. Leader release lock theo owner token

Không giành được lock -> follower:
    chờ có giới hạn, đọc lại cache, backoff+jitter,
    hoặc fallback/degrade theo policy
```

Lệnh minh họa:

```redis
SET load-lock:{tenant-A:product-42} "unique-owner-token" NX PX 3000
```

`NX` chỉ tạo key nếu nó chưa tồn tại; `PX 3000` đặt lease thời hạn 3 giây. Token sở hữu phải **khác nhau giữa các lần giành lock** để không xóa nhầm lock của worker khác.

### Release an toàn theo token

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Không làm:

```redis
DEL load-lock:{tenant-A:product-42}
```

mà không kiểm tra owner. Nếu lease A hết hạn và B vừa giành lock mới, A không được xóa lock của B.

### Lock không tự bảo đảm chỉ một lần load trong mọi trường hợp

- Lease có thể hết hạn khi loader A vẫn chạy; B có thể giành lock và load cùng lúc.
- Client mất kết nối sau `SET NX` có thể **không biết chắc lock đã được tạo hay chưa**.
- Redis failover có thể làm state lock không xuất hiện tại primary mới tùy replication và thời điểm sự cố.
- Lock có thể bị giữ quá lâu nếu TTL quá lớn; follower phải có timeout.
- Một leader crash trước cache put thì follower cần phục hồi.
- Những đường code không dùng coordinator vẫn có thể load trùng.

Vì vậy, distributed lock này là **biện pháp giảm trùng công việc trong điều kiện vận hành**, không phải bằng chứng tuyệt đối rằng một thao tác side effect sẽ chỉ chạy đúng một lần toàn hệ thống.

**Không đặt quyết định tài chính, cấp quyền hay trừ tồn kho vào một loader rồi dựa riêng Redis lock để đạt exactly-once.** Dùng transaction, unique constraint, idempotency và cơ chế đồng bộ tại nguồn.

## 13. Race sau khi lock hết hạn: leader cũ ghi đè bản mới

Một tình huống thường bị bỏ qua:

```mermaid
sequenceDiagram
    participant A as Leader A
    participant DB as Database
    participant R as Redis lock/cache
    participant B as Leader B
    A->>R: Giành lock lease 3s
    A->>DB: Đọc product rev=17
    DB-->>A: rev=17
    Note over A: Worker A bị chậm hơn 3s
    Note over R: Lock A hết hạn
    B->>R: Giành lock mới
    B->>DB: Đọc product rev=18
    DB-->>B: rev=18
    B->>R: Cache put rev=18
    A->>R: Cache put rev=17 (muộn)
    Note over R: Stale overwrite nếu dùng SET vô điều kiện
```

Dù B là leader hợp lệ và đã ghi bản mới, A vẫn có thể tỉnh dậy sau lease. Lock có token an toàn khi release **không tự chặn lệnh cache put cũ**.

### Hàng rào phiên bản (revision guard/fencing)

Một hướng là lưu:

- `sourceRevision` trong payload.
- `minimumKnownRevision` hoặc **version floor** sau commit/invalidation.
- Logic `putIfFresh` so sánh và ghi **nguyên tử**.

Pseudo-contract:

```text
putIfFresh(key, candidateRev, candidateValue):
    if candidateRev < minimumKnownRevision(key):
        reject
    if existingValueRev(key) > candidateRev:
        reject
    otherwise:
        atomically write candidate and its expiration
```

Chú ý, chỉ so với **giá trị đang có trong cache** là **chưa đủ**: sau `DEL`/expire/evict, key có thể trống trong khi nguồn đã commit rev 18. Một reader cũ mang rev 17 sẽ không thấy bản rev 18 để so.

### Minh họa Lua với version floor cùng slot

Giả sử **source revision tăng đơn điệu theo object** và cache region có:

```text
product:{tenant-A:p-42}:floor
product:{tenant-A:p-42}:data
```

Hai key có cùng hash tag để thỏa Redis Cluster khi thao tác bằng một script.

```lua
-- KEYS[1]: version floor (mốc revision cao nhất đã biết)
-- KEYS[2]: cached data
-- ARGV[1]: candidate revision, chuỗi số nguyên
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL của data, milliseconds dương
local candidate = tonumber(ARGV[1])
local floor = tonumber(redis.call('GET', KEYS[1]) or '-1')

if not candidate or not floor or candidate < floor then
    return 0 -- từ chối bản đến muộn
end

-- floor được giữ để tránh mất thông tin revision sau DEL/data expiry.
redis.call('SET', KEYS[1], ARGV[1])
redis.call('SET', KEYS[2], ARGV[2], 'PX', ARGV[3])
return 1
```

**Quan trọng:** script minh họa này chỉ an toàn với *candidate revision đã được nguồn cấp đúng*, `floor` được nâng qua **mọi commit/invalidation cần bảo vệ**, và **một writer cao revision không bị đánh mất metadata floor**. Trong ứng dụng thật, cần validation cho TTL, phiên bản, schema, giá trị số nguyên lớn (Lua number precision), truy cập/expiration/retention của floor, xử lý DELETE/tombstone, replication và Redis failure. Nếu dùng revision 64-bit vượt giới hạn số nguyên biểu diễn chính xác của Lua number, so sánh phải đổi sang biểu diễn/logic tương thích. **Không coi đoạn code trên là giải pháp consistency mạnh hoàn chỉnh**.

Việc giữ `floor` không TTL có thể tăng cardinality và RAM; việc xóa floor sớm lại cho phép stale fill. Cần kế hoạch retention và nơi lưu đủ bền khi yêu cầu nhất quán nghiêm ngặt.

## 14. Bảo vệ load trong Redis Cluster và nhiều key

Redis Cluster ánh xạ key vào **hash slot**, nên các script/transaction nhiều key phải tuân thủ ràng buộc slot.

Một nhóm khóa cùng object:

```text
catalog:product:{t-A:p-42}:value
catalog:product:{t-A:p-42}:floor
catalog:product:{t-A:p-42}:load-lock
```

Cùng hash tag `{t-A:p-42}` cho phép chúng được đặt cùng slot. Nhưng không nên cho **mọi key của tenant** dùng chung hash tag `{tenant-A}`; khi tenant nóng, một slot/node có thể nhận quá nhiều tải.

### Topology change trong lúc lock/load

Khi Redis Cluster reshard hoặc failover:

- Client phải theo `MOVED`/`ASK`, refresh topology và retry có giới hạn.
- Timeout lúc acquire/release không tự cho biết lệnh đã thực thi hay chưa.
- Sau failover, một lock hoặc version floor chưa replication đầy đủ có thể không còn ở primary mới.
- Nếu script dùng nhiều key khác slot, `CROSSSLOT` là **lỗi thiết kế**, không sửa bằng retry.
- Không cho toàn bộ JVM bỏ qua coordination và xả xuống DB chỉ vì Redis đang chập chờn.

**Mục tiêu của distributed coalescing là tối ưu tải, không biến Redis thành nguồn giao dịch có thẩm quyền.**

## 15. Backpressure: phải giới hạn cả leader và follower

Single-flight theo key có thể giảm số truy vấn, nhưng không giải quyết mọi áp lực. Có hai loại tài nguyên:

1. **Leader/load:** truy vấn thực sự chiếm DB connection, CPU, network.
2. **Follower/waiter:** request đang chờ kết quả, chiếm thread, future, heap hoặc connection HTTP.

Một key nóng có thể có **một DB load duy nhất nhưng 50.000 follower chờ**. Nếu follower chờ bằng thread blocking, API vẫn có thể hết thread.

### Ngân sách mẫu

Giả sử:

```text
Mỗi JVM:
  tối đa 20 source loads in-flight (mọi key)
  tối đa 500 follower đang chờ tổng cộng
  tối đa 250ms chờ một leader
  tối đa 1.500ms cho một source load

Toàn cụm:
  16 JVM
  giới hạn local tối đa = 16 × 20 = 320 source loads
  DB budget thực đo chỉ 200 in-flight
```

Các số này **không phải khuyến nghị mặc định**. Ví dụ cho thấy **giới hạn mỗi JVM 20 chưa đủ** để cam kết toàn cụm dưới 200. Cần quota toàn service, coordination hoặc phân bổ budget theo năng lực thực tế.

### Follower vượt trần xử lý thế nào?

Tùy nghiệp vụ:

- Trả `503 Service Unavailable` hoặc mã retry phù hợp, có `Retry-After` nếu hợp đồng hỗ trợ.
- Trả giá trị **stale trong giới hạn cứng** nếu policy cho phép.
- Trả response degraded không mạo nhận trạng thái thật.
- Chờ có timeout rồi thử lại theo backoff/jitter, không busy-loop.
- Dùng queue bounded hoặc asynchronous API nếu tác vụ thực sự dài.
- Không tự tạo DB load mới cho mọi follower vượt trần.

**Gộp tải thành công không nhất thiết giữ p99 tốt**. Nếu leader rất chậm, mọi follower cùng chậm; cần đo leader duration và waiter p99 riêng.

## 16. Khi loader lỗi: chống làn sóng retry thứ hai

Tình huống:

```text
1.000 request cùng miss
  -> single-flight gộp về 1 loader
  -> loader DB timeout tại T=500ms
  -> 1.000 caller cùng nhận lỗi
  -> mọi caller retry ngay lập tức
  -> một vòng stampede mới
```

Gộp tải giúp vòng đầu, nhưng **không tự điều phối vòng sau**.

Các biện pháp:

- Exponential backoff **có jitter** và số lần thử tối đa.
- Circuit breaker khi nguồn đang lỗi liên tục.
- Có thể dùng **cooldown trạng thái lỗi ngắn hạn** để tránh retry storm, nhưng không biến nó thành `NOT_FOUND`.
- Bounded queue/waiter.
- Timeout tổng cho request và retry.
- Phân loại lỗi có thể retry và lỗi không thể retry.
- Với key cực nóng, dùng một coordinator refresh với delay có kiểm soát.
- Khả năng fail fast khi nguồn đã bão hòa.

**Không negative-cache DB timeout như vắng mặt của sản phẩm.** Negative cache chỉ hợp lý với kết luận `NOT_FOUND` xác thực trong đúng phạm vi tenant và nghiệp vụ, có TTL/invalidation rõ.

## 17. Gộp tải trong lúc refresh khác với lúc cache miss

Caffeine có `refreshAfterWrite` khi dùng loading cache phù hợp. Nó cho phép một entry **đủ điều kiện refresh** trước khi phải nạp lại do hết hạn:

```java
LoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> boundedLoader.load(key));
```

Cần phân biệt:

- **Cache miss bắt buộc nạp:** không có entry hợp lệ, caller có thể phải chờ.
- **Refresh khi còn trong hard deadline:** có thể thử nạp bản mới trong lúc caller tiếp tục dùng bản hiện có **nếu nghiệp vụ cho phép**.
- **Refresh chậm quá hạn:** không được tiếp tục coi bản cũ là hợp lệ chỉ vì có một tác vụ refresh đang chạy.
- **Refresh thất bại:** không gia hạn hard deadline nguồn từ một lần thử không xác minh thành công.

### Thời điểm bắt đầu refresh

`refreshAfterWrite(20s)` không có nghĩa một timer tự chạy chính xác tại giây 20 cho mọi key. Với `LoadingCache`, refresh thường được **kích hoạt khi truy cập sau ngưỡng**. Nếu không có request, key có thể không được refresh trước khi expire.

Đối với key nóng, refresh-on-access thường sớm được kích hoạt; với key lạnh, scheduled prewarm có thể không đáng chi phí. Nếu một scheduler trên 20 JVM cùng refresh một key, vẫn có thể tạo **20 lượt tải**, nên phải quản lý distributed ownership nếu nguồn đắt.

## 18. Consistency: single-flight không bảo đảm dữ liệu mới nhất

Ví dụ:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Caffeine
    A->>DB: SELECT product rev=17
    DB-->>A: rev=17
    W->>DB: UPDATE rev=18; COMMIT
    W->>C: invalidate(product)
    A->>C: kết quả rev=17 về muộn
    Note over C: Request có thể nhận bản cũ; stale fill cần chính sách
```

Caffeine có thể tránh loader trùng **cùng cache instance**; nó không bảo đảm database không thay đổi trong quá trình load. Cơ chế ghi cache sau `invalidate` phụ thuộc thao tác/đồng bộ cụ thể, nhưng **response đã nhận giá trị rev17** cũng có thể trở nên không đạt yêu cầu nếu caller cần rev18.

### Ba mức hợp đồng thường gặp

| Hợp đồng | Yêu cầu | Tác động tới cache |
| --- | --- | --- |
| **Eventual freshness có giới hạn** | Có thể cũ trong N giây | TTL, invalidation và đo commit-to-visible |
| **Read-your-writes** | Sau ghi rev18, actor phải đọc được tối thiểu rev18 | Truyền `minRevision`, bypass entry thấp hơn |
| **Quyết định giao dịch có thẩm quyền** | Giá cuối/trừ hàng/quyền nhạy cảm phải đúng | Không dựa riêng vào cache hit; kiểm tra ở DB/dịch vụ nguồn |

**Số query nguồn giảm** chỉ là thành công nếu response vẫn đáp ứng hợp đồng đã chọn.

### `minRevision` cho các request cần bản mới

```text
readProduct(key, minRevision=18):
    hit = Caffeine.getIfPresent(key)
    if hit != null and hit.revision >= 18 and notExpired(hardDeadline):
        return hit

    # Không sử dụng bản cache rev17 cho yêu cầu này.
    loaded = authoritativeSource.loadAtLeastRevision(key, 18)
    return loaded
```

Đây là pseudocode. Để có read-your-writes thật sự, source phải hỗ trợ lấy phiên bản đủ mới (ví dụ primary hoặc cơ chế chờ replica bắt kịp), và đường cache put phải tránh ghi lùi. **`cache.get(key, loader)` đơn thuần không nhận biết một `minRevision` bên ngoài key**; cần thiết kế method/validation phù hợp.

## 19. Phạm vi cache key và quyền truy cập không được bỏ qua

Gộp tải chỉ an toàn nếu những caller cùng key thật sự **được phép chia sẻ một kết quả**.

Ví dụ nguy hiểm:

```text
Key: product:42
Request A thuộc tenant-A
Request B thuộc tenant-B
Cùng productId=42 nhưng dữ liệu/giá khác nhau
```

Nếu cache dùng key `product:42`, single-flight có thể gộp cả hai request thành **một loader** và trả dữ liệu sai tenant.

Key phù hợp hơn:

```java
record ProductKey(UUID tenantId, UUID productId, String locale) {}
```

Nhưng quyền có thể còn phụ thuộc actor, role, một phiên bản chính sách hoặc feature flag. Không nhồi tùy tiện token/PII thô vào key; phải xác định **mọi chiều làm thay đổi value**, tách authorization khỏi lookup và dùng danh tính chuẩn hóa.

Một cấu trúc tốt:

```text
HTTP request
  -> xác thực actor
  -> kiểm tra quyền bắt buộc
  -> chuẩn hóa key theo tenant/view/locale
  -> Caffeine/Redis lookup
  -> trả response
```

Không đặt authorization chỉ bên trong loader, vì **cache hit và follower đang chờ shared load không chạy loader của riêng họ**. Mỗi request phải được kiểm tra quyền theo hợp đồng của request đó.

## 20. Negative hot key: nhiều request cùng hỏi ID không tồn tại

Giả sử bot liên tục gọi:

```text
GET /products/nonexistent-123
10.000 request/giây
```

Nếu loader luôn trả `null` và kết quả không được cache, single-flight trong một khoảng ngắn có thể giảm truy vấn trùng, nhưng sau khi loader kết thúc, đợt request kế tiếp **lại miss**.

Có thể cân nhắc negative caching:

```java
sealed interface ProductLookup permits Found, NotFound {}

record Found(ProductView value) implements ProductLookup {}
record NotFound() implements ProductLookup {}
```

Với những request vào cùng `ProductKey`, `NotFound` là **một value cache rõ nghĩa** nếu DB có thẩm quyền thực sự xác nhận không tồn tại. Chọn TTL ngắn và invalidation sau CREATE.

Các ràng buộc:

- Không cache `FORBIDDEN` của actor thành dấu âm chia sẻ tùy tiện.
- Không biến timeout/Redis outage thành `NotFound`.
- Không cache vô hạn hàng triệu ID random, vì key cardinality có thể làm tràn L1/L2.
- Sau khi tạo dữ liệu mới, dấu âm phải hết hạn/invalidate theo freshness SLO.
- Một loader vắng mặt đã đọc trước CREATE có thể điền dấu âm sau invalidation; cần version/generation hoặc chấp nhận stale có giới hạn.

**Negative caching là một lựa chọn nhất quán nghiệp vụ**, không phải mặc định của `cache.get` khi nhận `null`.

## 21. Khi có hai tầng cache, đừng nhân đôi tuổi bản cũ

Giả sử:

```text
T=0s   Redis L2 lưu product rev17, TTL=60s
T=55s  JVM A miss L1, đọc rev17 từ Redis
T=55s  JVM A cache vào Caffeine, expireAfterWrite=20s
T=60s  Redis L2 hết hạn
T=70s  Caffeine A vẫn có thể hit rev17
```

TTL của L1 bắt đầu khi **ghi vào L1**, không tự phản ánh thời điểm bản đã được nguồn xác nhận. Vì vậy, **TTL L1=20s và TTL L2=60s không có nghĩa tuổi nguồn tối đa 60s**.

Một envelope nên mang:

```json
{
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42","name":"Balo"}
}
```

Từ L2 lên L1, giữ `hardExpiresAt`. Khi phục vụ hit, kiểm tra deadline; có thể đặt thời gian cư trú L1 tối đa bằng thời gian còn lại tới hạn. Không reset metadata nguồn chỉ vì một request **đọc từ Redis** thành công.

Nếu TTL sử dụng monotonic ticker trong từng JVM nhưng truyền timestamp qua nhiều node, phải cân nhắc clock skew và cách tính hard deadline. **Không so `System.nanoTime()` giữa hai JVM**.

## 22. Invalidation fan-out: 20 JVM giữ 20 bản cache

Một writer commit rev18 rồi gọi `invalidate(k)` trên Caffeine tại JVM A.

```mermaid
flowchart TD
    W[Writer: DB COMMIT rev18] --> IA[Invalidate Caffeine A]
    W --> IR[Invalidate Redis L2]
    IA --> A[Caffeine A: key mất]
    IR --> R[Redis: key mất]
    B[Caffeine B: rev17 còn tồn tại] --> U[Request B có thể nhận rev17]
    C[Caffeine C: rev17 còn tồn tại] --> U
```

Muốn giới hạn stale trên mọi JVM:

- **TTL L1 ngắn** nếu nghiệp vụ chịu được khoảng cũ tương ứng.
- **Fan-out invalidation** cho mọi JVM có thể giữ key.
- **Generation/minRevision check** khi cần bảo đảm mức mới hơn.
- **Reconciliation** khi một node bỏ lỡ event hoặc reconnect.
- **Bỏ L1 cho đường dữ liệu cần kiểm chứng ngay** nếu chi phí nhất quán quá cao.

Kafka với tất cả instance cùng một consumer group **không tự broadcast** mỗi event tới mọi JVM; thông thường record chỉ tới một consumer của group theo phân vùng. Redis Pub/Sub phát tới subscriber đang online nhưng không đảm bảo subscriber offline có thể replay. Nếu freshness chặt, dùng hệ thống phát sự kiện/đồng bộ có tính phục hồi hoặc một đường kiểm chứng phiên bản.

### Event sau commit

Xóa cache **trước** khi DB commit có thể khiến reader miss và nạp bản cũ trước commit, sau đó ghi lại vào cache. Do đó, invalidation thường được phát **sau commit**, kèm xử lý race/stale fill. Với sự kiện phải đến nơi, cân nhắc **transactional outbox** hoặc CDC và cơ chế retry/idempotency.

Đừng dùng `invalidateAll()` toàn cụm cho mỗi update nhỏ. Nó tạo cold miss storm, làm mất hiệu quả Caffeine và có thể khiến Redis/DB tăng tải đột biến.

## 23. Lựa chọn giữa local-only, L1+L2 và coordination phân tán

Một bảng quyết định:

| Tình huống | Giải pháp thường nên thử trước | Điều kiện |
| --- | --- | --- |
| Một JVM, nhiều thread cùng đọc key | `Cache.get`/`LoadingCache` | Loader không có side effect, key đủ scope |
| 20 JVM, Redis L2 có hit tốt | Caffeine L1 + Redis L2 | Invalidation/TTL đủ đúng |
| 20 JVM, key miss cực nóng, DB query rất đắt | Local single-flight + Redis L2 + distributed coordination | Có lock budget, version guard, fallback |
| Nhiều key khác nhau cùng miss | Bulkhead/concurrency limits | Single-flight theo key không đủ |
| Một hot key có rất nhiều **hit Redis** | Caffeine L1, giảm payload | Lock không giảm số GET khi hit |
| Dữ liệu tham khảo, được phép stale ngắn | Soft refresh/stale-while-revalidate có hard deadline | Có freshness SLO rõ |
| Giá chốt đơn/tồn kho giao dịch | Nguồn giao dịch có thẩm quyền | Cache không quyết định cuối |
| Dữ liệu lớn, hiếm lặp | Projection/pagination/object storage hoặc bypass | Không nhân bản trên heap |
| Redis unavailable toàn cụm | Giới hạn load nguồn và degrade | Không coi timeout là miss thông thường |

Thứ tự giải quyết khôn ngoan là **đo nút thắt → chọn biện pháp đơn giản nhất đáp ứng SLO → kiểm thử tải/sự cố → chỉ thêm distributed coordination nếu số nguồn load trùng còn quá cao**.

## 24. Đo hiệu quả gộp tải: hit rate chưa đủ

Một hệ thống có thể đạt 99% cache hit nhưng mỗi lần miss vẫn gây một đợt 500 query DB. Ngược lại, gộp tải tốt có thể giảm query DB rất mạnh trong khi cache hit rate của những request đầu tiên không thay đổi nhiều.

### Metrics nên có

| Tín hiệu | Câu hỏi |
| --- | --- |
| `caffeine_requests_total` hit/miss theo region/instance | Tỷ lệ truy cập được giải quyết tại L1? |
| `loader_invocations_total` theo cache region/top-K có kiểm soát | Bao nhiêu công việc nạp nguồn thực sự chạy? |
| `coalesced_waiters_total` hoặc custom counter | Bao nhiêu request đã dùng chung một lần load? |
| `loader_inflight`, `loader_concurrency_max` | Có đang vượt budget tải nguồn? |
| `loader_duration_seconds` p50/p95/p99 | Leader có chậm làm follower chờ không? |
| `waiter_duration_seconds` p95/p99 | Người dùng bị chờ bao lâu dù DB load giảm? |
| `waiter_timeout_total`, `queue_rejected_total` | Có bị bão hòa follower/queue? |
| `redis_l2_get_rate` và hit/miss | L1 có giảm Redis GET và Redis có giảm DB miss? |
| `distributed_lock_acquired/contended/expired` | Coordination có hoạt động hay gây tranh chấp? |
| `source_query_qps`, `source_pool_wait` | Nguồn có thực sự được giải tải không? |
| `cache_put_rejected_older_total` | Có stale loader bị chặn nhờ version policy? |
| `commit_to_visible_lag`, stale-read sampling | Độ mới có được giữ? |
| JVM heap/GC, Redis latency/network | Giá trị cache có làm tăng áp lực tài nguyên? |

**Không giả định Caffeine `CacheStats` tự có trường “coalesced waiters”**. Các chỉ số follower, lock contention và leader count thường phải instrument tại adapter/loader của ứng dụng. Đừng gắn mọi raw `productId`, token hoặc tenant ID làm label metric vô hạn.

### Chỉ số gộp tải định hướng

Có thể định nghĩa:

\[
R_{\text{coalescing}}
=1-\frac{\text{source load executions}}
{\text{request misses needing that source}}
\]

Ví dụ trong một đợt:

```text
1.000 request bị cache miss
20 source loader executions
R = 1 - 20/1.000 = 98%
```

Đây là **tỷ số theo đợt và cách đếm đã xác định**; không nên áp công thức lên mọi workload nếu có negative result, một load phục vụ nhiều đối tượng, early failure, refresh nền hoặc cache L2. Muốn so trước/sau, phải định nghĩa denominator nhất quán.

## 25. Benchmark theo số JVM: nhìn nguồn thay vì chỉ nhìn cache stats

Một thí nghiệm có kiểm soát:

**Dữ liệu:** một sản phẩm `p-42`; loader giả lập chi phí 300 ms, không có side effect; source được đếm bằng counter.

**Các bước:**

1. Chạy 1 JVM, làm trống cache, gửi 100 request cùng key đồng thời.
2. Chạy 5 JVM, mỗi JVM 100 request, tất cả cùng miss.
3. Chạy 20 JVM, mỗi JVM 100 request, tất cả cùng miss.
4. Lặp lại với Redis L2 dùng chung.
5. Lặp lại với distributed coordination có timeout.
6. Lặp lại khi leader crash, Redis timeout, key expire và DB chậm gấp 3.
7. So request latency p95/p99, số load thực, in-flight load và event freshness.

### Kỳ vọng định tính

| Cấu hình | Tổng request | Source loads lý tưởng trong một đợt miss cùng key |
| --- | ---: | ---: |
| 1 JVM, `getIfPresent → load → put` không phối hợp | 100 | Có thể gần 100 |
| 1 JVM, Caffeine `get(key, loader)` | 100 | Khoảng **1** |
| 5 JVM, Caffeine local | 500 | Khoảng **5** |
| 20 JVM, Caffeine local | 2.000 | Khoảng **20** |
| 20 JVM, Redis L2 nhưng cùng lúc miss | 2.000 | Vẫn có thể khoảng **20** hoặc nhiều hơn tùy luồng |
| 20 JVM, phối hợp phân tán thành công | 2.000 | Có thể gần **1**, nhưng không bảo đảm tuyệt đối |

Các con số mang tính lý tưởng **trong một wave** và giả định tất cả request chồng lấn đúng một lần load, không có retry/failure/invalidation giữa chừng. Không được biến bảng thành bảo đảm “Caffeine luôn đúng 1 query trên JVM” trong mọi lịch thực thi.

### Một test concurrency dùng latch/barrier

```java
@Test
void sameKeyLoadsOnceInsideOneCacheInstance() throws Exception {
    AtomicInteger loads = new AtomicInteger();
    CountDownLatch loaderStarted = new CountDownLatch(1);
    CountDownLatch allowLoadToFinish = new CountDownLatch(1);

    Cache<String, String> cache = Caffeine.newBuilder().build();

    ExecutorService pool = Executors.newFixedThreadPool(16);
    try {
        List<Future<String>> futures = new ArrayList<>();

        for (int i = 0; i < 16; i++) {
            futures.add(pool.submit(() ->
                cache.get("same-key", key -> {
                    loads.incrementAndGet();
                    loaderStarted.countDown();
                    try {
                        if (!allowLoadToFinish.await(2, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("test loader timeout");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "value";
                })));
        }

        assertTrue(loaderStarted.await(2, TimeUnit.SECONDS));
        allowLoadToFinish.countDown();

        for (Future<String> result : futures) {
            assertEquals("value", result.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        allowLoadToFinish.countDown();
        pool.shutdownNow();
    }
}
```

Mã test dùng JUnit và cần imports tương ứng. Nó kiểm tra **gộp load trong một cache instance** dưới concurrency; để đánh giá tải thực, cần thêm barrier bảo đảm request overlap, đo latency và chạy nhiều JVM/containers thật. Một test đơn JVM **không thể chứng minh distributed single-flight**.

## 26. Ma trận kiểm thử lỗi và giới hạn

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| 100 thread cùng key, cùng JVM | Coalesce thành một tác vụ load hợp lệ trong wave |
| 100 thread với 100 key khác nhau | Không bị khóa toàn bộ cache theo một key; vẫn cần bulkhead nguồn |
| 20 JVM cùng miss một key | Không mặc định tổng load chỉ còn 1 |
| Loader trả value hợp lệ | Entry được sử dụng đúng TTL và scope |
| Loader trả `null` | Không biến thành negative entry hợp lệ tự động |
| Loader ném exception | Error không bị ghi thành `NOT_FOUND`; retry có giới hạn |
| Loader chậm 2 giây | Follower timeout/queue budget đúng, không chờ vô hạn |
| Follower timeout nhưng leader còn chạy | Không tạo retry storm hoặc hủy nhầm công việc dùng chung |
| Leader crash khi giữ distributed lock | Lease và follower recovery hoạt động |
| Redis lock hết hạn trước khi load hoàn tất | Worker cũ không ghi đè rev mới |
| Redis failover giữa acquire/release | Không giả định lock hoặc ACK có exactly-once guarantee |
| Floor và value trên Redis Cluster khác slot | Phát hiện `CROSSSLOT` và sửa key design |
| Một hot key hit liên tục ở Redis | Đánh giá L1/bytes, không coi lock là thuốc chữa |
| Writer commit khi loader đang chạy | Version/invalidation policy không cho stale fill vượt hợp đồng |
| `@Cacheable(sync=true)` trên 2 JVM | Phạm vi phối hợp chỉ theo provider thực, không mặc định distributed |
| `@Cacheable` self-invocation | Kiểm tra proxy behavior bằng integration test |
| Key thiếu tenant | Test fail, không trộn dữ liệu giữa tenant |
| Actor bị thu hồi quyền khi value vẫn cache | Mọi request vẫn được authorization |
| Negative cache rồi CREATE | Dấu âm hết hạn/invalidate đúng SLO |
| TTL L2=60s, copy vào L1 ở 55s | Không phục vụ vượt hard deadline nguồn |
| Redis outage + 20.000 request/s | Bulkhead/rate limit ngăn DB overload |
| 50.000 unique keys cùng miss | Gộp theo key không đủ; concurrency source vẫn được giới hạn |
| Refresh từ replica đang trễ | Không coi bản cũ được nạp là mới nhất |
| Ramping từ 5 tới 50 JVM | Đo tổng source loads, heap và refresh duplication |

**Trọng tâm kiểm thử là thứ tự sự kiện và số công việc thật**, không chỉ “API trả 200”. Dùng latch/barrier, clock/ticker điều khiển được và fault injection để tái hiện race mà test tuần tự bỏ sót.

## 27. Bài tập tình huống: flash sale trên 24 JVM

Một nền tảng thương mại có:

```text
24 API instance Spring Boot
Caffeine local: productCard, expireAfterWrite=15s
Redis L2: TTL=60s
PostgreSQL: authoritative primary

Hot key: product p-42
  12.000 GET/s toàn cụm
  Payload: 3 KiB
  Source load p95: 250ms, p99: 800ms

Yêu cầu:
  Giá hiển thị tham khảo được cũ trong giới hạn SLO đã công bố
  Giá chốt đơn và giữ hàng phải xác minh tại nguồn
  Khi Redis outage, DB chịu an toàn tối đa 200 concurrent loads
```

Tại T0, writer commit rev18 và invalidate Redis. Mọi JVM có một Caffeine độc lập; vài JVM chưa nhận event invalidation, những JVM còn lại miss và đọc Redis. Redis cũng miss. Một worker bị chậm trong khi các worker khác đã nạp rev18.

### Câu hỏi

1. Tại 12.000 GET/s và load p95=250ms, có khoảng bao nhiêu request tới trong 250ms?
2. Nếu traffic chia đều trên 24 JVM, mỗi JVM nhận bao nhiêu request trong 250ms?
3. Caffeine `get(key, loader)` có thể giảm số DB loads trong wave này từ mức nào xuống mức nào **trên mỗi JVM**?
4. Vì sao toàn cụm vẫn có thể nhận khoảng 24 DB loads dù mọi instance đã gộp local?
5. Redis L2 có tự đồng bộ các loader khi cùng miss không?
6. Khi nào distributed coordination có ích, và khi nào nó không đáng chi phí?
7. Nếu Redis lock TTL=300ms nhưng loader p99=800ms, cần phòng race gì?
8. Nếu một leader có rev17 nhưng một instance khác đã ghi rev18, làm sao ngăn stale overwrite?
9. Nếu một instance vẫn hit Caffeine rev17, Redis invalidation đã đủ chưa?
10. Nếu Redis outage, tổng bộ nhớ/connection của follower và concurrent source loads cần giới hạn thế nào?
11. Có được đưa toàn bộ kiểm tra quyền vào method `@Cacheable` để tiết kiệm CPU không?
12. Nên đo những metric gì để chứng minh giảm DB load nhưng không tăng stale-read?
13. Nếu loader thất bại, nên retry đồng loạt hay có cooldown/backoff và deadline?
14. Khi nào key/payload 3 KiB nên ở L1, và khi nào có thể bypass vì cần dữ liệu mới nhất?

### Gợi ý tính toán và kiến trúc

Trong 250 ms, với lưu lượng không đổi:

\[
12.000\times0{,}25=3.000\text{ requests}
\]

Trên 24 JVM phân tải đều:

\[
3.000/24=125\text{ requests/JVM}
\]

Với một wave miss thật sự cùng key, Caffeine local có thể gộp khoảng 125 request/JVM thành một loader/JVM, tức toàn cụm còn **khoảng 24 source loads** thay vì hàng nghìn. Đây là kết quả lý tưởng, không bao gồm retry, eviction, loader failure hoặc multiple waves. Distributed coordination có thể giảm hơn nữa khi DB load đắt, nhưng phải có **timeout/owner token/version guard** và fallback an toàn.

Đối với giá hiển thị, có thể sử dụng Caffeine L1 nếu **TTL, invalidation, hard deadline và revision policy** đáp ứng freshness SLO. Giá chốt đơn và giữ hàng vẫn phải dùng nguồn giao dịch có thẩm quyền. Khi Redis unavailable, single-flight địa phương không thay thế **DB bulkhead** toàn hệ thống.

### Checklist triển khai

- [ ] Đã phân biệt `getIfPresent → load → put` với `cache.get(key, loader)`.
- [ ] Tất cả code path nạp cùng key đi qua một coordinator/cache loader thống nhất.
- [ ] Key chứa tenant và những chiều ảnh hưởng value; authorization chạy trước cả hit/follower.
- [ ] Đã biết `Cache`, `LoadingCache` và `AsyncLoadingCache` phù hợp trường hợp nào.
- [ ] Không coi Spring `@Cacheable(sync=true)` là distributed lock.
- [ ] Đã đo load per key **trên mỗi JVM và toàn cụm**.
- [ ] Có timeout loader, timeout waiter, bounded queue và nguồn bulkhead.
- [ ] Có chiến lược retry/backoff khi loader lỗi, không tạo vòng stampede thứ hai.
- [ ] Nếu dùng Redis coordination, có owner token/lease, release an toàn và follower recovery.
- [ ] Có source revision/CAS/fencing hoặc chính sách stale rõ, nhất là khi lock hết hạn.
- [ ] Invalidation sau commit bao phủ tất cả các tầng/instance theo freshness SLO.
- [ ] L1 không gia hạn tuổi nguồn khi copy một value cũ từ L2.
- [ ] Negative caching phân biệt vắng mặt xác thực với timeout/forbidden.
- [ ] Đã test đa JVM, Redis failover, stale fill, nguồn chậm và hot key.
- [ ] Đo loader count, waiter latency, source QPS, p95/p99, memory và commit-to-visible.

## Kết luận

**Caffeine có thể gộp những lượt nạp cùng khóa bằng `Cache.get(key, loader)`, `LoadingCache` hoặc `AsyncLoadingCache`, nhưng phạm vi phối hợp chỉ ở cache instance trong một JVM.** Với nhiều JVM, mỗi instance vẫn có thể tạo một loader riêng cho cùng key; Redis L2 chia sẻ value sau khi nạp nhưng **không tự đồng bộ mọi cache miss**. Khi số load toàn cụm còn vượt ngân sách nguồn, cân nhắc distributed coordination hoặc precompute, đồng thời giữ **timeout, backpressure, retry budget, single-flight và cơ chế phục hồi**.

Gộp tải chỉ giải quyết **trùng công việc**, không tự giải quyết **độ mới, invalidation, race với commit hoặc quyền truy cập**. Một hệ thống đáng tin cần kiểm tra **tenant key, source revision, hard deadline, stale-fill guard và nguồn có thẩm quyền** song song với giảm tải. Hiệu quả cuối cùng phải được chứng minh qua **số source loads thực, số follower chờ, p95/p99 latency, Redis/DB QPS, memory và commit-to-visible**, chứ không chỉ cache hit rate.
