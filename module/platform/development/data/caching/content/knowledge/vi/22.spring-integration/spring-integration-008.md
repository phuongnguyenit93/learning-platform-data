# Phương thức bất đồng bộ và phản ứng: xác minh hỗ trợ theo phiên bản

Một phương thức Java trả `CompletableFuture<ProductCard>` và một phương thức WebFlux trả `Mono<ProductCard>` có thể cùng mang ý nghĩa “trả thông tin sản phẩm”, nhưng **cơ chế thực thi, thời điểm có kết quả và cách kết quả được cache không giống method đồng bộ**. Nếu gắn `@Cacheable` theo thói quen mà không kiểm tra **phiên bản Spring Framework, cache provider và đường gọi thực tế**, ứng dụng có thể giữ nhầm một future/publisher thay vì giá trị, thực thi nhiều lần cùng một truy vấn, buffer cả luồng dữ liệu lớn hoặc tạo cache hit không bảo đảm điều kiện về độ mới.

Từ **Spring Framework 6.1**, Spring Cache bổ sung khả năng thích nghi rõ hơn với kết quả **`CompletableFuture` và kiểu phản ứng Reactor `Mono`/`Flux`**, theo hướng cache giá trị được tạo ra khi tác vụ hoàn tất. Cơ chế này **đòi cache implementation hỗ trợ truy cập bất đồng bộ phù hợp**. Trong môi trường cũ hoặc khi provider không hỗ trợ, đừng suy ra rằng annotation có cùng ngữ nghĩa. Một hệ thống vẫn có thể dùng `@Cacheable` cho method synchronous bình thường, nhưng caching cho các method trả future/publisher cần được thử riêng.

Bài **“Phương thức bất đồng bộ và phản ứng: xác minh hỗ trợ theo phiên bản”** thuộc chương **Tích hợp Spring**, module **DATA_CACHING**. Module hướng tới giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **cache key, TTL, eviction, invalidation, stampede, cache phân tán và tính đúng đắn** khi dùng **Caffeine, Redis, Spring Cache**. Bài sẽ đi từ semantics theo phiên bản, cấu hình provider, ví dụ Java/WebFlux, kiểm thử concurrency và thất bại cho tới quyết định khi nào **nên dùng annotation** và khi nào phải dùng **adapter bất đồng bộ/phản ứng tường minh**.

## 1. Ba loại phương thức, ba thời điểm có kết quả

Hãy phân biệt một method đồng bộ với một future và một publisher:

```java
ProductCard readSync(ProductKey key);

CompletableFuture<ProductCard> readAsync(ProductKey key);

Mono<ProductCard> readReactive(ProductKey key);
```

| Kiểu trả về | Khi method Java trả về | Khi nào có giá trị nghiệp vụ? | Vấn đề khi caching |
| --- | --- | --- | --- |
| `ProductCard` | Có value hoặc exception | Ngay khi method kết thúc | Cache value trực tiếp |
| `CompletableFuture<ProductCard>` | Có một handle đại diện tác vụ | Khi future **hoàn tất** | Cache **future** hay **ProductCard đã hoàn thành**? |
| `Mono<ProductCard>` | Có một Publisher, có thể chưa chạy I/O | Khi được subscribe và phát tối đa một giá trị | Cache **publisher** hay **signal/value đã phát**? |
| `Flux<ProductCard>` | Có Publisher phát 0..N giá trị | Khi stream phát và kết thúc | Cache **publisher** hay **toàn bộ dãy đã thu thập**? |

**Một method trả về nhanh không có nghĩa công việc nguồn đã hoàn tất.** `CompletableFuture` có thể chưa xong; `Mono.defer` có thể chưa thực hiện truy vấn nào trước khi subscriber đăng ký.

### Sơ đồ thời gian

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as Spring Cache proxy
    participant Source as Source task
    participant Cache as Cache provider
    Caller->>Proxy: readAsync(key)
    Proxy->>Cache: Lookup key
    Cache-->>Proxy: Miss
    Proxy->>Source: Tạo future / publisher
    Proxy-->>Caller: Handle bất đồng bộ
    Note over Source: Công việc nguồn chạy / được subscribe
    Source-->>Proxy: Kết quả hoàn tất theo adaptation
    Proxy->>Cache: Lưu value theo contract phiên bản
```

Đây là **sơ đồ ý niệm**, không khẳng định mọi provider đều giữ một interceptor chờ future hay dùng một thread riêng. Điều cần kiểm chứng là **thời điểm cache nhận value** và **thời điểm request nhìn thấy error/completion**.

## 2. Bước đầu tiên: xác nhận phiên bản đang chạy

Với Spring Cache, câu hỏi **“annotation này có cache `Mono` đúng không?”** không thể trả lời chỉ bằng việc nhìn mã nguồn có `@Cacheable`. Phải xác nhận **runtime version**, không chỉ file dependency dự kiến.

### Mốc phiên bản cần biết

| Phạm vi | Điểm cần ghi nhớ |
| --- | --- |
| Spring Framework trước **6.1** | Không mặc định giả định hỗ trợ **caching giá trị đã hoàn tất** của future/Reactor như trong 6.1+; publisher có thể được xử lý như một object trả về thông thường |
| Spring Framework **6.1 trở lên** | Có cơ chế adaptation cho `CompletableFuture`, Reactor `Mono` và `Flux` khi dùng cache/provider hỗ trợ phù hợp |
| Spring Boot | Boot mang theo một bộ phiên bản Spring, Data Redis, Reactor, Caffeine; **không đoán tính năng theo tên Boot một cách máy móc** |
| Caffeine | Có cache sync và async; Spring adapter cần được cấu hình đúng chế độ khi dùng async caching |
| Redis/Spring Data Redis | Async retrieval, writer và khả năng cache value có thể khác theo **phiên bản/cấu hình**; không coi mọi Redis cache manager là giống nhau |
| Cache provider khác/JCache/custom | Phải kiểm tra implementation riêng của `Cache`, đặc biệt các method async của SPI |

Bảng trên là **ranh giới về khả năng**, không phải tuyên bố mọi kết hợp Spring 6.1+ với bất kỳ Redis provider nào đều hoạt động đúng. Spring Framework tiếp tục phát triển sau mốc 6.1; hãy xác minh **bản đang chạy**, tài liệu API và test tích hợp, thay vì chốt đáp án chỉ theo một version prefix.

### In phiên bản tại test/diagnostic

```java
import org.springframework.boot.SpringBootVersion;
import org.springframework.core.SpringVersion;

System.out.println("Spring Framework = " + SpringVersion.getVersion());
System.out.println("Spring Boot = " + SpringBootVersion.getVersion());

var cache = cacheManager.getCache("productCardAsync");
System.out.println("Cache adapter = "
    + (cache == null ? "<missing>" : cache.getClass().getName()));
```

Mã trên giả định ứng dụng có Spring Boot và `cacheManager` đã được inject. Không log thông tin cấu hình nhạy cảm hoặc in diagnostic này trong mọi request.

Ngoài phiên bản Framework/Boot, ghi nhận **artifact version** của Spring Data Redis, Caffeine, Reactor, driver Lettuce/Jedis và implementation `Cache` thực tế. Manifest package version đôi khi trả `null`; dùng dependency report/runtime metadata phù hợp thay vì mặc định chuỗi ấy luôn có.

## 3. Tại sao caching `Publisher` như một object dễ sai?

Trước khi xét hỗ trợ mới, hãy hiểu rủi ro khi một framework chỉ lưu **đối tượng `Mono`/`Flux`**.

```java
Mono<ProductCard> read(ProductKey key) {
    return Mono.defer(() -> reactiveRepository.load(key));
}
```

`Mono.defer` là **cold publisher**: mỗi subscription thường tạo một lần gọi tới nguồn trong ví dụ này.

Nếu cache chỉ giữ **chính Mono object**:

```text
Call 1 -> trả Mono M; lưu M
Subscribe lần 1 lên M -> DB query 1

Call 2 -> cache hit, cũng trả Mono M
Subscribe lần 2 lên M -> DB query 2

Cache hit ở mức method/publisher object
    != DB query được tái sử dụng
```

Đây là nguyên nhân một dashboard có thể trông như **hit rate tốt** nhưng **DB QPS không giảm** khi reactive publisher bị cache như một object lạnh.

### Ngược lại, cache sau khi Publisher phát value

Một implementation có nhận biết reactive return type có thể:

1. Nhận `Mono<ProductCard>` tại method return.
2. Theo dõi giá trị phát ra và completion.
3. Cache **`ProductCard`** sau khi hoàn tất thành công.
4. Khi cache hit, trả một Publisher mới phát lại **value đã cache**.

Với `Flux<T>`, hỗ trợ Spring Framework 6.1+ thường **thu thập dãy kết quả thành một List** trước khi cache; lần sau tái tạo Flux từ danh sách đã lưu.

**Hai mô hình khác nhau rất lớn** về số query, memory, streaming/backpressure và lỗi. Việc annotation compile thành công **không chứng minh mô hình nào đang được dùng**.

## 4. Spring Cache 6.1+: adaptation không thay đổi quy tắc của dữ liệu

Dù adaptation hỗ trợ kiểu async/reactive, Spring Cache vẫn phải trả lời những câu hỏi của mọi cache:

- Key có đúng tenant, user scope, locale, view version không?
- Value được xác minh từ nguồn khi nào?
- TTL/eviction do ai thực hiện?
- Cache put có thể xảy ra **sau** một commit/invalidation mới không?
- Có thể negative-cache `NOT_FOUND` không, TTL bao nhiêu?
- Cache miss có được gộp khi 100 request cùng key không?
- Nếu Redis unavailable, nguồn chịu được bao nhiêu fallback?
- Value/Publisher có thể lớn tới mức nào?

**Adaptation chỉ đổi cách hiểu kiểu kết quả trả về**, không thêm sẵn logic consistency, transaction hay distributed coordination. Một `Mono<ProductCard>` có source revision 17 được cache sau completion vẫn có thể stale nếu DB đã commit revision 18 trong lúc tác vụ chạy.

### Ba thời điểm cần đo

```text
T0  @Cacheable method được gọi
T1  Future hoàn tất / publisher phát và hoàn tất
T2  Cache put thực sự được nhìn thấy

T0 != T1; T1 và T2 cũng có thể khác do provider/async write.
```

Nếu tác vụ bị cancel, timeout hoặc lỗi trước T1, entry có thể **không được lưu như thành công**. Điều này phải được kiểm chứng với implementation, không tự suy ra từ kiểu chữ ký.

## 5. SPI của Spring Cache có đường lấy dữ liệu bất đồng bộ

Ngoài các thao tác quen thuộc như `Cache.get(key)` và `Cache.get(key, Callable)`, Spring Framework từ mốc 6.1 có đường SPI **asynchronous retrieval** như:

```java
CompletableFuture<?> retrieve(Object key);

<T> CompletableFuture<T> retrieve(
    Object key,
    Supplier<CompletableFuture<T>> valueLoader);
```

Ý tưởng: cache có thể trả về một future cho lookup/load, giúp caller phối hợp với công việc chưa hoàn thành thay vì phải chặn thread để lấy giá trị.

### Không nhầm “có method” với “được hỗ trợ đầy đủ”

Với đúng `Cache` implementation/phiên bản cần xác minh:

1. `retrieve(key)` có được triển khai thực sự hay vẫn báo unsupported?
2. Provider xử lý **immediate miss** và **late async miss** thế nào?
3. `retrieve(key, supplier)` có tránh gọi supplier nhiều lần cho cùng key?
4. Kết quả `null`/negative value được biểu diễn thế nào?
5. Future lỗi/cancel có bị lưu không?
6. Kết quả thực sự nằm trong cache sau completion khi nào?
7. Operation có blocking network round-trip trong một đường được quảng bá là async không?
8. Các request khác nhau có bị serialize vì khóa quá rộng không?

Đừng gọi `cache.retrieve(key).join()` vô điều kiện: tùy hợp đồng, một immediate miss có thể có biểu diễn riêng, và `join()` có thể chặn thread/event loop. Trong ứng dụng, **ưu tiên để Spring/provider xử lý adapter** hoặc viết một adapter có contract và integration test rõ ràng.

## 6. Cấu hình Caffeine để hỗ trợ async caching

Caffeine hỗ trợ async cache trong Java; với Spring, cần lựa chọn **chế độ cache bất đồng bộ** phù hợp thay vì chỉ khai báo Caffeine dependency.

Ví dụ Spring Framework có API `CaffeineCacheManager.setAsyncCacheMode(true)`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncCaffeineConfiguration {

    @Bean("asyncCaffeineCacheManager")
    CacheManager asyncCaffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productCardAsync",
            "productCardReactive",
            "searchPageReactive"
        );

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());

        manager.setAsyncCacheMode(true);
        return manager;
    }
}
```

**Phạm vi:** cấu hình trên tạo Caffeine cache tại **JVM/application context hiện tại**, không phải cache dùng chung nhiều instance. Để dùng API này, runtime phải có Spring/Caffeine version **có hỗ trợ tương thích** và `@EnableCaching` (hoặc cấu hình tương đương). Không tự suy rằng `CaffeineCacheManager` đặt async mode sẽ dùng executor phù hợp cho mọi loader blocking trong ứng dụng.

### Điều khác với Caffeine thông thường

| Cấu hình | Mục tiêu |
| --- | --- |
| `CaffeineCacheManager` với sync cache mode | Caching method đồng bộ, dữ liệu trên heap JVM |
| `CaffeineCacheManager` với `setAsyncCacheMode(true)` | Adapter dùng async cache phù hợp cho future/reactive adaptation ở phiên bản hỗ trợ |
| `Caffeine.newBuilder().maximumSize(...)` | Giới hạn entry theo số lượng, không phải bytes |
| `expireAfterWrite(...)` | Đặt thời hạn cư trú từ lần write/update theo policy |
| `recordStats()` | Thu thống kê provider nếu thao tác được provider ghi nhận |

**Async mode không đồng nghĩa mọi truy vấn DB trở thành non-blocking.** JDBC vẫn là blocking I/O; nếu chạy bên trong `CompletableFuture.supplyAsync`, nó chiếm thread của executor.

## 7. `CompletableFuture`: ví dụ service dùng executor có kiểm soát

Với nguồn JDBC blocking, một method bất đồng bộ có thể chủ động chạy công việc trên executor dành cho I/O blocking:

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name,
                   long priceMinor, long sourceRevision) {}

@Service
public class AsyncProductReader {
    private final ProductRepository repository;
    private final Executor productReadExecutor;

    public AsyncProductReader(ProductRepository repository,
                              Executor productReadExecutor) {
        this.repository = repository;
        this.productReadExecutor = productReadExecutor;
    }

    @Cacheable(
        cacheManager = "asyncCaffeineCacheManager",
        cacheNames = "productCardAsync",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public CompletableFuture<ProductCard> read(
        UUID tenantId, UUID productId) {

        ProductKey key = new ProductKey(tenantId, productId);
        return CompletableFuture.supplyAsync(
            () -> repository.loadCard(key),
            productReadExecutor
        );
    }
}
```

Ví dụ giả định `ProductRepository.loadCard(ProductKey)` được định nghĩa và thực hiện blocking query. Với Spring 6.1+ và provider async phù hợp, kết quả cần cache là **`ProductCard` đã được future hoàn tất**, không phải một đối tượng `CompletableFuture` để sử dụng vô hạn.

### Executor phải có ngân sách

Không mặc định dùng `ForkJoinPool.commonPool()` cho lượng lớn JDBC I/O. Cần:

- Thread pool riêng có sizing theo connection pool và tài nguyên nguồn.
- Queue hữu hạn, rejection policy rõ.
- Timeout cho DB query **và** request.
- Số lượt load đồng thời toàn instance.
- Rate limit/circuit breaker khi Redis hay nguồn lỗi.
- Đo `executor.active`, queue depth, rejected tasks và task duration.

**Một cache hit async nhanh không làm biến mất tác động lên heap/GC hoặc nguồn ở wave cache miss.**

## 8. `@Async` và `@Cacheable` không phải một cơ chế

Hai annotation thường gặp:

- `@Async`: thay đổi **nơi/cách method được thực thi** qua async interceptor/executor.
- `@Cacheable`: thay đổi **cách kết quả method được lookup/lưu** qua cache interceptor.

Ví dụ dễ gây nhầm:

```java
@Async("productExecutor")
@Cacheable(cacheNames = "productCardAsync")
public CompletableFuture<ProductCard> read(ProductKey key) {
    return CompletableFuture.completedFuture(repository.loadCard(key));
}
```

**Không nên copy cấu hình này rồi mặc định đúng**. Cả hai đều có advice/proxy, thứ tự intercept, thread boundary và cách future được unwrap có thể làm behavior phụ thuộc cấu hình/phiên bản.

### Cách giảm mơ hồ

Một cấu trúc rõ:

```text
HTTP/API
  -> AuthorizedProductFacade
      -> CachedAsyncProductReader (@Cacheable, trả CompletableFuture)
          -> ProductLoader (chạy trên executor phù hợp)
              -> JDBC repository
```

Spring cache interceptor hoạt động trên method của cached reader; executor được chọn tường minh trong loader. Điều này giúp dễ test:

- Có hit cache không?
- Loader được gọi bao nhiêu lần?
- Future hoàn thành tại thread nào?
- Lỗi đi tới caller ra sao?
- Có chờ/block event-loop không?

Không dùng `this.readCached(...)` trong cùng bean nếu đó là đường gọi cần Spring AOP proxy; self-invocation trong proxy mode có thể bỏ qua cả caching lẫn async interception.

## 9. Kiểm tra kết quả cache sau khi future hoàn tất

Một test cần kiểm chứng **ngữ nghĩa thời gian**, không chỉ hai lời gọi tuần tự:

```text
T0: cache cold
T1: call read(K) -> CompletableFuture F1 chưa hoàn tất
T2: call read(K) -> F2, có thể chia sẻ load nếu provider/sync hỗ trợ
T3: complete source future thành ProductCard rev17
T4: F1/F2 hoàn tất thành công
T5: call read(K) lần nữa
T6: xác nhận không tạo load nguồn mới vì hit
```

Kiểm tra:

1. Trước T3, không được nhầm **future pending** với cached `ProductCard` hoàn chỉnh.
2. Sau T3, đợi các side effect caching bất đồng bộ hoàn tất theo contract hoặc dùng polling có deadline trong test, không `sleep` tùy ý.
3. Lần đọc T5 dùng **đúng cache key**.
4. Đếm source calls thay vì chỉ nhìn thời gian response.
5. Nếu loader lỗi, xác minh không có entry thành công giả.
6. Nếu gọi đồng thời T1/T2, đo single-flight **riêng**, không mặc định mọi provider đều làm.

### Tại sao “đã hoàn tất” quan trọng?

Một future có thể đã được tạo nhưng chưa có value. Nếu cache đánh dấu entry thành công quá sớm, caller khác có thể nhận một pending handle theo kiểu không được mong muốn, hoặc exception/cancellation của tác vụ đầu làm ảnh hưởng đến caller sau.

Tùy abstraction, việc chia sẻ pending future là một **kỹ thuật coalescing hợp lệ** nhưng phải có hợp đồng rõ về cancellation, timeout và xử lý lỗi. Caching **kết quả đã xác nhận** và chia sẻ **in-flight computation** là hai khái niệm liên quan nhưng khác nhau.

## 10. Reactor `Mono<T>`: một giá trị hoặc không có giá trị

`Mono<T>` phát nhiều nhất một element, có thể hoàn tất trống hoặc lỗi.

Ví dụ reactive repository:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveProductReader {
    private final ReactiveProductRepository repository;

    public ReactiveProductReader(ReactiveProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "asyncCaffeineCacheManager",
        cacheNames = "productCardReactive",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public Mono<ProductCard> read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndProductId(tenantId, productId)
            .map(entity -> new ProductCard(
                entity.productId(),
                entity.name(),
                entity.priceMinor(),
                entity.revision()
            ));
    }
}
```

Đây là snippet mẫu: `ReactiveProductRepository`, entity và method truy vấn phải được dự án định nghĩa. Trong hệ dùng **Spring Framework 6.1+ với cache provider async thực sự hỗ trợ**, cache adaptation hướng tới giữ **giá trị `ProductCard` phát ra**, không chỉ giữ object `Mono`.

### Cold vs hot publisher

- Một `Mono.defer(...)` tạo công việc mới tại mỗi subscription.
- Một `Mono.just(value)` đã có sẵn value và không cần nguồn ở subscription đó.
- Một Mono phản ánh promise/hot source có semantics riêng.
- `@Cacheable` không biến mọi publisher thành shared/hot stream có thể tự hủy an toàn.

Để đánh giá hiệu quả cache, **đếm actual source subscriptions/query executions**, không chỉ đếm số lần gọi Java method.

## 11. `Mono.empty()` không đồng nghĩa business `NOT_FOUND` được cache đúng

Một repository có thể trả `Mono.empty()` khi query không có row. Nhưng lúc đưa qua Spring Cache, phải phân biệt:

```text
Cache MISS:
    chưa có cache entry hợp lệ

Reactive source Mono.empty():
    một publisher đã hoàn thành mà không phát ProductCard

Business NOT_FOUND:
    nguồn có thẩm quyền xác nhận sản phẩm không tồn tại
    trong scope/điều kiện quyền của request

Cache UNAVAILABLE:
    cache provider không trả lời được
```

Một cache provider có thể xử lý empty completion qua cơ chế null/sentinel hoặc skip lưu entry tùy cấu hình. **Không giả định `Mono.empty()` tự trở thành negative cache với TTL ngắn**, cũng không biến lỗi DB thành `Mono.empty()`.

### Mô hình kết quả rõ trạng thái

```java
sealed interface ProductLookup
    permits ProductFound, ProductMissing {}

record ProductFound(ProductCard value) implements ProductLookup {}
record ProductMissing() implements ProductLookup {}
```

Một method có thể trả `Mono<ProductLookup>` với **một giá trị kết quả rõ nghĩa** sau khi truy vấn hợp lệ:

```java
public Mono<ProductLookup> readLookup(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndProductId(tenantId, productId)
        .<ProductLookup>map(entity ->
            new ProductFound(toProductCard(entity)))
        .defaultIfEmpty(new ProductMissing());
}
```

Tách biệt business `ProductMissing` giúp chính sách **negative TTL, invalidation sau CREATE** và metrics rõ hơn. Nếu cùng cache region chứa cả positive và negative, TTL per-result có thể cần **adapter chuyên biệt** vì `@Cacheable` không tự cung cấp hai TTL theo từng value.

## 12. Reactor `Flux<T>`: rủi ro gom toàn bộ stream

Ví dụ trả danh sách sản phẩm theo truy vấn:

```java
@Cacheable(
    cacheManager = "asyncCaffeineCacheManager",
    cacheNames = "searchPageReactive",
    key = "#p0.toString() + ':' + #p1.toString() + ':' + #p2"
)
public Flux<ProductCard> search(UUID tenantId, String category, int page) {
    return repository.findPage(tenantId, category, page)
        .map(this::toProductCard);
}
```

Với Spring Framework 6.1+ và provider phù hợp, caching một `Flux` thường **thu thập các element thành danh sách** để lưu khi publisher hoàn tất. Sau đó cache hit có thể phát lại các phần tử từ danh sách.

### Hệ quả thực tế

- Phải đợi **publisher hoàn tất** để có dãy kết quả đầy đủ cho entry.
- Giá trị cache có thể là **toàn bộ List**, không phải một element đơn lẻ.
- Không thích hợp cho stream **vô hạn hoặc không có giới hạn rõ**.
- Với một stream rất lớn, cần buffer dữ liệu và có thể tăng heap/network.
- Một `Flux` dùng để **push live updates** không nên được coi là một snapshot cache bình thường.
- Cache không tự hiểu backpressure ứng dụng, page boundary hay sự thay đổi giữa các emission.

### Ước lượng kích thước

Giả sử một `Flux` trang tìm kiếm phát 2.000 kết quả, mỗi DTO có footprint ước lượng **4 KiB**:

\[
B_{\text{payload}}\approx2.000\times4\text{ KiB}=8.000\text{ KiB}
\]

\[
8.000/1.024\approx7{,}8125\text{ MiB}
\]

Nếu 20 JVM cùng giữ một entry tương tự:

\[
20\times7{,}8125\approx156{,}25\text{ MiB}
\]

Đó chỉ là payload ước lượng, **chưa tính List/object overhead, key, cache metadata, transient allocations và GC**. Cache vài trăm query như vậy có thể tiêu thụ RAM rất lớn.

**Thường nên cache một trang có giới hạn** (`Mono<PageDto>` hoặc `Mono<List<ProductCard>>`) hơn là cache một `Flux` dài để streaming tự do.

## 13. Cache một Page DTO thay vì stream vô hạn

Một hướng rõ nghĩa:

```java
record ProductPage(
    java.util.List<ProductCard> items,
    int page,
    int size,
    long sourceRevision
) {}

@Cacheable(
    cacheManager = "asyncCaffeineCacheManager",
    cacheNames = "searchPageReactive",
    key = "#p0.toString() + ':' + #p1.toString() + ':' + #p2",
    sync = true
)
public Mono<ProductPage> searchPage(
    UUID tenantId, String category, int page) {

    int pageSize = 50;

    return repository.findPage(tenantId, category, page, pageSize)
        .map(this::toProductCard)
        .collectList()
        .map(items -> new ProductPage(
            java.util.List.copyOf(items),
            page,
            pageSize,
            revisionProvider.revisionFor(tenantId, category)
        ));
}
```

Mã trên là **minh họa kiến trúc**; `revisionProvider.revisionFor` phải được triển khai sao cho không gọi blocking API trên event loop và revision phải có nghĩa phù hợp với snapshot/query. Không tự gán revision “hiện hành” sau khi query cũ đã chạy rồi tuyên bố dữ liệu đủ mới.

Lợi ích:

- Mỗi entry có trần số phần tử.
- Có thể ước lượng memory và áp admission.
- API response dễ khớp một đơn vị snapshot.
- Có thể đưa source metadata/hard deadline vào envelope.
- Negative/empty list rõ ràng hơn: một `ProductPage(items=[])` là **kết quả thành công rỗng**, không phải cache miss.

### `sync=true` có hiệu quả với Mono này không?

Chỉ khi Spring/framework/provider có **async retrieval/coalescing phù hợp**. Dùng `sync=true` với một provider không hỗ trợ không tự tạo lock toàn cụm. Và với sync operation, **không dùng `unless`** hoặc cấu hình nhiều cache names không được hỗ trợ.

## 14. Vì sao `sync=true` phải được kiểm thử riêng với return type async?

Với method đồng bộ, `sync=true` thường làm Spring dùng `Cache.get(key, Callable)` để yêu cầu provider phối hợp load.

Với kết quả `CompletableFuture` hoặc Reactor trên phiên bản có adaptation, muốn gộp công việc *đang chưa hoàn thành* thì phải có **đường async retrieval** tương ứng; chỉ lock đoạn **tạo future/publisher** trong vài microsecond chưa đủ chứng minh DB load đã được gộp.

```text
Request A -> tạo Mono M1 rất nhanh -> method trả
Request B -> tạo Mono M2 rất nhanh -> method trả

Cả M1/M2 chỉ bắt đầu truy vấn khi subscribe.
Nếu sync chỉ bảo vệ method invocation:
    hai subscription vẫn có thể query DB đồng thời
```

Cần kiểm chứng **một lượt query nguồn** chứ không chỉ “method body invoked once” trong một test không subscribe.

### Giới hạn annotation vẫn tồn tại

Với `@Cacheable(sync=true)`, các giới hạn quen thuộc cần tuân thủ:

- Một cache cho operation.
- Không kết hợp với `unless`.
- Không ghép cache operation không được hỗ trợ trên cùng method.
- Cache provider phải hỗ trợ cơ chế phối hợp đang dùng.
- Không mặc định distributed lock giữa các JVM.

Ví dụ tránh:

```java
// KHÔNG DÙNG: sync + unless trong cùng @Cacheable
@Cacheable(
    cacheNames = "productCardReactive",
    sync = true,
    unless = "#result == null"
)
public Mono<ProductCard> read(UUID productId) {
    return repository.load(productId);
}
```

Nếu cần skip cache dựa trên kết quả, thiết kế **adapter/admission** hoặc mô hình kết quả phù hợp; không cố ghép cấu hình trái contract.

## 15. Redis Cache với kiểu async/reactive: không hứa khi chưa thử

Một ứng dụng có thể cấu hình `RedisCacheManager` thay Caffeine:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardL2",
    key = "#p0.toString() + ':' + #p1.toString()"
)
public Mono<ProductCard> read(UUID tenantId, UUID productId) {
    return reactiveRepository.findByTenantIdAndProductId(
        tenantId, productId).map(this::toProductCard);
}
```

**Không được suy ra** tất cả các phiên bản `RedisCache`/Spring Data Redis đều cung cấp `Cache.retrieve` hoặc behavior không chặn phù hợp với reactive cache adaptation. Hành vi còn phụ thuộc **writer, connection factory, driver, serializer, khả năng async retrieval và cấu hình thật**.

### Những câu hỏi bắt buộc cho Redis

1. Runtime dùng phiên bản Spring Framework/Spring Data Redis nào?
2. `Cache` implementation là loại nào, có hỗ trợ `retrieve`?
3. `RedisCacheWriter`/driver dùng async retrieval được không?
4. Trong đường gọi `Mono`, có **blocking Redis I/O** trên event-loop không?
5. Cache value khi completion được serialize thế nào?
6. `Mono.empty`/`Optional.empty` được lưu hay không, dưới dạng gì?
7. Cache lỗi timeout/redirect có bị diễn giải thành `Mono.empty` không?
8. Concurrent miss trên **hai JVM** có thực sự coalesce không?
9. Redis Cluster `MOVED`/`ASK`/failover được retry trong deadline nào?
10. TTL/hard deadline có được giữ khi copy Redis L2 lên Caffeine L1 không?

Nếu cần non-blocking Redis I/O thực sự trong WebFlux mà Spring Cache adapter hiện tại không đáp ứng, cân nhắc **`ReactiveRedisTemplate` hoặc reactive client tường minh** với contract cache-aside, bất đồng bộ và invalidation rõ, thay vì ép annotation tạo khả năng provider không có.

## 16. `ReactiveRedisTemplate` có nghĩa gì đối với Spring Cache annotation?

`ReactiveRedisTemplate` cung cấp API Redis dùng Reactor, nhưng **sự có mặt của bean này không tự chuyển `@Cacheable` sang một reactive Redis cache**.

Hai đường kiến trúc khác nhau:

```text
A) Annotation abstraction:
    @Cacheable -> Spring Cache -> CacheManager -> Cache adapter

B) Reactive Redis client explicit:
    service Mono/Flux -> ReactiveRedisTemplate -> Redis
                       -> reactive repository fallback
```

Đường B giúp code kiểm soát:

- `Mono.defer` để chỉ thực hiện I/O khi subscribe.
- Nonblocking Redis GET/SET theo driver tương ứng.
- Error classification/timeout/retry.
- Nil/empty/negative envelope.
- Coalescing trong JVM hoặc distributed coordination.
- Cache put sau khi source success.
- Freshness/version guard.

Đổi lại, ứng dụng phải tự viết hoặc dùng thư viện cache-aside tường minh. **Không có lựa chọn mặc định luôn tốt hơn**; nếu provider Spring Cache async thật sự hỗ trợ workload và test pass, annotation đơn giản hơn. Nếu yêu cầu streaming, nonblocking end-to-end hoặc CAS phức tạp, adapter tường minh thường dễ kiểm soát hơn.

## 17. Phạm vi single-flight: một JVM không phải toàn cụm

Giả sử có 16 Spring Boot JVM cùng chạy WebFlux. Mỗi JVM có Caffeine async cache riêng:

```mermaid
flowchart TD
    LB[Load balancer] --> A[JVM A]
    LB --> B[JVM B]
    LB --> C[JVM C]
    A --> CA[Caffeine Async A]
    B --> CB[Caffeine Async B]
    C --> CC[Caffeine Async C]
    CA --> DB[(PostgreSQL / nguồn)]
    CB --> DB
    CC --> DB
```

Nếu 100 request cùng key tới mỗi JVM lúc cache cold:

```text
JVM A: lý tưởng 100 caller -> 1 source load
JVM B: lý tưởng 100 caller -> 1 source load
...
JVM P: lý tưởng 100 caller -> 1 source load

Toàn cụm: có thể ~16 loads cho một wave
```

**Không có một lock toàn cụm** chỉ vì `sync=true` và Caffeine async mode. Redis L2 dùng chung giúp những JVM đến sau có thể hit, nhưng 16 JVM **cùng miss L2 trước khi có một lần put** vẫn có thể cùng nạp nguồn.

### Bài toán nhiều key

Nếu 10.000 key khác nhau cùng miss, dù mỗi key được coalesce hoàn chỉnh, nguồn vẫn có thể nhận **10.000 loads**. Vì thế cần:

- Bulkhead/rate limiter theo nguồn.
- Executor/connection pool budget.
- Bounded waiter/queue.
- TTL jitter, refresh policy hoặc prewarm có chọn lọc.
- Admission control và giới hạn value.
- Deadline tổng cho request, load và retry.

**Single-flight theo key không thay cho backpressure toàn nguồn.**

## 18. Reactive không đồng nghĩa không cần timeout và bulkhead

Với pipeline bất đồng bộ:

```java
return reactiveRepository.findByTenantIdAndProductId(tenantId, productId)
    .timeout(Duration.ofMillis(500));
```

`timeout` đặt giới hạn chờ theo Reactor pipeline, nhưng **không tự chứng minh backend query đã bị hủy** hoặc side effect nguồn không tiếp tục. Điều này phụ thuộc driver và cancellation support.

Nếu cache path sử dụng JDBC blocking được bọc `supplyAsync`, Reactor `timeout` bên ngoài cũng **không tự dừng** thread/JDBC call đang chạy trừ khi có cơ chế cancel/timeout thực sự.

### Tách ba deadline

| Deadline | Đo cái gì? | Hậu quả nếu thiếu |
| --- | --- | --- |
| **Request deadline** | Người dùng đợi tới khi nào? | Thread/future chờ quá lâu |
| **Loader/source deadline** | I/O nguồn có được cắt đúng hạn không? | Nguồn tiếp tục tiêu tài nguyên sau khi caller bỏ cuộc |
| **Cache/coalescing wait deadline** | Follower đợi leader bao lâu? | Một leader chậm giữ hàng nghìn follower |

Ngoài ra cần giới hạn **số loader in-flight**, **số follower đang chờ** và **retry budget**. Không gắn `retry()` vô hạn sau cache miss/error; một outage có thể tạo vòng stampede mới.

## 19. Hệ quả của cancellation với future/publisher dùng chung

Gộp tải thường dựa trên một công việc nguồn được chia sẻ. Khi một caller cancel:

```text
Caller A và Caller B cùng chờ load K
A timeout/cancel vì deadline 100ms
B vẫn muốn kết quả ở deadline 400ms
```

Nếu tầng cache/ứng dụng để **A hủy thẳng shared task**, B có thể bị lỗi dù vẫn còn budget. Ngược lại, nếu công việc tiếp tục không ai cần, nó có thể tốn tài nguyên.

**Không có một quy tắc cancellation chung đúng cho mọi provider.** Phải kiểm tra:

- Future `cancel(true)` có chạm tới loader gốc không?
- Returned future của follower là future riêng hay cùng object?
- `Mono` cancellation có cancel source subscription được chia sẻ không?
- Cache entry pending bị xóa hay giữ sau cancel?
- Có orphan load tiếp tục sau mọi subscriber đã dừng không?
- Completion thành công đến muộn có được cache theo hợp đồng không?

Khi dùng adapter tùy biến, có thể tách **“ngừng đợi của một request”** khỏi **“hủy loader dùng chung”**, giữ refcount hoặc chính sách ownership phù hợp. Tránh đưa một shared `CompletableFuture` trực tiếp cho caller tùy ý `complete`/`cancel` nếu nó ảnh hưởng tới consumer khác mà không có contract.

## 20. Cache errors khác kết quả nguồn vắng mặt

Một reactive pipeline có nhiều cách hoàn tất:

```text
onNext(ProductCard) + onComplete
    -> FOUND hợp lệ

onComplete mà không onNext
    -> empty source result; cần diễn giải business

onError(databaseTimeout)
    -> source failure, không phải NOT_FOUND

onError(redisUnavailable)
    -> cache/provider failure, chưa biết source state

onCancel
    -> request ngừng đợi, không phải cache MISS
```

Đoạn code nguy hiểm:

```java
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

Nó có thể biến **DB timeout** thành **không có sản phẩm**, sau đó bị cache như kết quả âm/empty theo policy ngoài ý muốn.

Đúng hơn:

```java
return repository.findById(id)
    .onErrorMap(DatabaseDriverException.class,
        error -> new SourceUnavailableException("DB unavailable", error));
```

Lớp exception chỉ để minh họa; kiểu lỗi cụ thể phải theo driver. Tầng API quyết định fallback có giới hạn hay trả `503`. **Negative cache chỉ hợp lệ khi nguồn đã xác minh `NOT_FOUND`**, không dùng để che lỗi driver.

### Lỗi Spring Cache provider

Spring Cache có cơ chế xử lý lỗi cache qua `CacheErrorHandler` cho những thao tác tương ứng, nhưng handler đó **không mặc định kiểm soát mọi lỗi xảy ra bất đồng bộ sau method return** hoặc mọi loại reactive signal. Cần integration test để biết error đi tới subscriber, async future, metrics và fallback như thế nào.

## 21. Null, empty, negative và “cache value” trong async mode

Những trạng thái phải tách:

| Trạng thái | Ví dụ | Có cache như value không? |
| --- | --- | --- |
| `CACHE_MISS` | Không có key hợp lệ | Cần nạp nguồn |
| `FOUND(ProductCard)` | Nguồn trả object | Có thể cache |
| `FOUND("")` | String rỗng hợp lệ | Có thể cache |
| `FOUND([])` | Search thành công, không có kết quả | Có thể cache |
| `NOT_FOUND` | Nguồn xác nhận không có object | Chỉ cache âm có TTL/invalidation phù hợp |
| `Mono.empty()` | Publisher hoàn tất không phát element | Phải xác định cách mapping sang domain/entry |
| `CompletableFuture.completedFuture(null)` | Future hoàn thành bằng null | Provider/Spring null policy phải được kiểm thử |
| `UNAVAILABLE` | Redis/DB timeout | Không cache thành `NOT_FOUND` |
| `CANCELLED` | Caller ngừng theo dõi | Không đồng nghĩa dữ liệu vắng mặt |

### `unless` và `sync`

Với `@Cacheable(sync=true)`, Spring có giới hạn không kết hợp `unless`. Vì vậy không chuyển:

```java
@Cacheable(cacheNames = "productCard", unless = "#result == null")
```

sang:

```java
@Cacheable(
    cacheNames = "productCard",
    unless = "#result == null",
    sync = true
)
```

rồi mong vẫn là một cấu hình hợp lệ. Dùng **outcome type/admission adapter** nếu cần kiểm soát positive/negative/null sau khi kết quả async hoàn tất.

Với `@Cacheable` không sync và return type async, **cách `#result` được diễn giải sau completion** có thể phụ thuộc feature/version; không đoán từ synchronous path mà phải test.

## 22. Reactive Context và phân quyền: không để hit bỏ qua security

Trong reactive stack, thông tin security/tenant có thể nằm trong **Reactor Context**, không nhất thiết nằm trong ThreadLocal tại thời điểm method Java được gọi. Spring cache interceptor lại thường xây key dựa trên **tham số method tại thời điểm invocation**.

Ví dụ nguy hiểm:

```java
@Cacheable(cacheNames = "productCardReactive", key = "#productId")
public Mono<ProductCard> read(UUID productId) {
    return ReactiveSecurityContextHolder.getContext()
        .flatMap(ctx -> authorization.assertCanRead(ctx, productId))
        .then(reactiveRepository.load(productId));
}
```

Nếu cache hit và method body bị bỏ qua, đoạn kiểm tra quyền **bên trong Publisher của method** có thể không chạy. Key chỉ có productId cũng thiếu tenant/actor scope.

### Tách authorization khỏi cached reader

```java
@Service
class AuthorizedReactiveProductFacade {
    private final ReactiveAuthorization authorization;
    private final ReactiveProductReader reader;

    Mono<ProductCard> read(Authentication actor,
                           UUID tenantId, UUID productId) {
        return authorization.assertCanRead(actor, tenantId, productId)
            .then(Mono.defer(() -> reader.read(tenantId, productId)));
    }
}
```

Ý tưởng:

1. Mỗi subscription qua façade phải **kiểm tra quyền**.
2. Sau khi xác minh, mới gọi cached reader.
3. Key của reader chứa **tenantId/productId** và những chiều ảnh hưởng value.
4. Nếu payload khác theo role, locale, pricing tier hoặc feature flag, key/architecture cũng cần phân biệt.
5. Không chuyển raw JWT, email hoặc PII vào cache key/metric label chỉ để lấy context.

Mã trên là **minh họa cấu trúc**, cần imports/constructor và `ReactiveAuthorization` trả `Mono<Void>` hoặc contract tương ứng. Các method caching thực tế phải là lời gọi qua Spring bean/proxy.

**Một reactive cache hit nhanh nhưng trả dữ liệu sai tenant là lỗi bảo mật.** Phiên bản framework không tự khắc phục key sai.

## 23. Bẫy AOP, self-invocation và method trả publisher

Giả sử:

```java
@Service
class ProductService {
    public Mono<ProductCard> read(UUID tenantId, UUID productId) {
        return this.readCached(tenantId, productId);
    }

    @Cacheable(cacheNames = "productCardReactive")
    public Mono<ProductCard> readCached(UUID tenantId, UUID productId) {
        return reactiveRepository.load(tenantId, productId);
    }
}
```

Trong chế độ Spring proxy thông thường, `this.readCached(...)` là **self-invocation**, không đi qua cache interceptor. Kết quả là annotation có thể không hoạt động dù có framework/provider hỗ trợ async tốt.

Những lỗi tương tự:

- Tạo service bằng `new` thay vì Spring bean.
- Gọi method không được proxy intercept.
- Cache annotation được đặt sai method/class và không thấy ở proxy.
- Dùng `@Async` cùng `@Cacheable` nhưng không biết advice order.
- Trả publisher lạnh rồi test **method call count** thay vì **subscription count**.

### Test đúng ranh giới

- Chạy Spring application context thật.
- Lấy service qua dependency injection/proxy.
- Subscribe vào Mono/Flux hoặc `join` future theo test deadline.
- Đếm actual source query/subscription.
- Kiểm tra value được lưu sau completion.
- Lặp với provider và version giống production.

Không kết luận từ việc code compile hay từ unit test gọi trực tiếp `new ProductService(...)`.

## 24. Reactive transaction và invalidation sau commit

Một cache result có thể được nạp trong lúc writer đang thay đổi dữ liệu:

```mermaid
sequenceDiagram
    participant R as Reactive Reader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    R->>DB: Đọc product revision=17
    DB-->>R: Revision 17
    W->>DB: UPDATE revision=18; COMMIT
    W->>C: Invalidate product key
    R->>C: Async load hoàn tất, put revision=17
    Note over C: Stale fill nếu thiếu version guard
```

Vấn đề giống caching đồng bộ, nhưng **khoảng thời gian giữa invocation và completion dài hơn** nên race càng cần được test.

### Transactional event có điểm đặc thù trong reactive stack

Với transaction imperative, `@TransactionalEventListener(phase = AFTER_COMMIT)` là một mẫu phổ biến khi event được publish trong transaction phù hợp. Với **reactive transaction**, context transaction được truyền qua **Reactor Context** chứ không phải một ThreadLocal truyền thống. Phiên bản Spring hỗ trợ reactive transactional events có yêu cầu về cách mang context vào event, ví dụ thông qua **`TransactionalEventPublisher`** theo API phù hợp.

Vì vậy, không copy nguyên một listener imperative sang reactive transaction rồi mặc định event được phát đúng sau commit. Phải test:

- Khi transaction commit, event có được xử lý không?
- Khi rollback, có event invalidation nhầm không?
- Trong event pipeline, có mang revision/aggregate id chính xác không?
- Khi consumer/Redis lỗi, event có được retry hay bị mất?
- Khi process crash sau commit, invalidation có đường phục hồi không?

**After-commit listener trong process không phải event queue bền vững.** Với freshness nghiêm ngặt, cân nhắc transactional outbox/CDC + consumer idempotent, retry và reconciliation.

## 25. Cập nhật có phiên bản để ngăn async stale fill

Một cách đơn giản hơn `@Cacheable` thuần là cache payload có metadata:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 18,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo"
  }
}
```

Trong một luồng async có thể có:

```text
T0 load A bắt đầu, đọc rev17
T1 writer COMMIT rev18
T2 cache được invalidate
T3 load B đọc rev18, cache put rev18
T4 load A về muộn, muốn cache put rev17
```

**`sync=true` không tự ngăn A từ JVM khác hoặc một đường loader khác ghi lùi.** Cần cơ chế tương ứng mức nhất quán:

- **Eventual freshness có giới hạn:** TTL/hard deadline và invalidation sau commit.
- **Read-your-writes:** truyền `minRevision` cho request sau write.
- **CAS/put-if-newer:** so và ghi nguyên tử với revision hợp lệ.
- **Version floor/tombstone:** nhớ mốc revision ngay cả khi cached value bị DEL/expire.
- **Nguồn có thẩm quyền:** giao dịch tài chính, trừ tồn kho, quyền cần thu hồi tức thì.

Với Redis Cluster, multi-key value+revision floor trong Lua/transaction phải cùng slot theo hash tag thích hợp. Với Caffeine, `asMap().compute` nguyên tử theo key **trong một JVM**, không thay thế đồng bộ đa JVM.

**Cache put sau future completion phải có cùng consistency contract như một cache put đồng bộ, không được nới lỏng chỉ vì API bất đồng bộ.**

## 26. Hai tầng Caffeine L1 và Redis L2: tuổi dữ liệu không reset

Một lộ trình:

```mermaid
flowchart LR
    API[WebFlux API] --> L1{Caffeine async L1}
    L1 -->|Miss| L2{Redis L2}
    L2 -->|Miss| DB[(Nguồn dữ liệu)]
    L2 -->|Hit| P[Promote có deadline/version]
    P --> L1
    DB --> W[Version-aware cache fill]
    W --> L2
    W --> L1
```

**Không mặc định khai báo hai `CacheManager` sẽ tự tạo lộ trình này.** Cần adapter nhiều tầng hoặc code orchestration tường minh.

Giả sử:

```text
T=0   PostgreSQL được xác minh, value rev18, hard deadline T=60
T=55  Redis L2 hit, JVM A promote vào Caffeine L1
       với expireAfterWrite 20s
T=60  Hard freshness từ nguồn kết thúc
T=70  Caffeine vẫn có thể còn value vật lý
```

Nếu chỉ nhìn TTL L1, có thể trả dữ liệu quá hạn. Phải giữ `hardExpiresAt`/revision từ nguồn và kiểm tra hạn khi hit, hoặc giới hạn cư trú L1 theo thời gian còn lại.

### Reactive Redis outage

Khi L1 miss và Redis timeout:

- Không biến timeout thành `Mono.empty()` hoặc `ProductMissing`.
- Chỉ fallback DB trong concurrency/rate budget.
- Nếu hợp đồng cho phép stale, chỉ trả bản stale **trong hard deadline đã định**.
- Nếu nguồn cũng lỗi và dữ liệu phải đúng tức thì, trả lỗi/degrade có kiểm soát.
- Không để mỗi subscriber tự retry vô hạn và nhân source load.

## 27. Kiểm thử `CompletableFuture` với provider thật

Một test cần dùng:

- Spring context có `@EnableCaching`.
- `asyncCaffeineCacheManager` với async mode bật.
- Reader được gọi **qua proxy**.
- Repository fake hoặc mock có thể giữ một future chưa hoàn tất.
- Cache region/key mới cho mỗi test để bảo đảm cold.
- Bộ đếm **số lần gọi thực đến nguồn**.

Khung ví dụ:

```java
@Test
void cachesCompletedFutureValue() {
    UUID tenant = UUID.randomUUID();
    UUID product = UUID.randomUUID();

    ProductCard card = new ProductCard(
        product, "Balo", 250000L, 17L);

    CompletableFuture<ProductCard> pending = new CompletableFuture<>();
    AtomicInteger sourceCalls = new AtomicInteger();

    fakeRepository.onRead(key -> {
        sourceCalls.incrementAndGet();
        return pending;
    });

    // cachedReader là Spring bean thật, không phải new Class().
    CompletableFuture<ProductCard> first =
        cachedReader.read(tenant, product);

    pending.complete(card);
    assertEquals(card, first.join());

    // Dùng cache adapter/condition phù hợp để chờ write hoàn tất.
    CompletableFuture<ProductCard> second =
        cachedReader.read(tenant, product);

    assertEquals(card, second.join());
    assertEquals(1, sourceCalls.get());
}
```

Đây là **pseudocode tích hợp theo Java/JUnit**, không phải một fixture có thể compile độc lập: `fakeRepository.onRead` phải được xây dựng sao cho khớp chữ ký loader thật và cơ chế completion, các field/constructor cần được triển khai, cùng imports/test configuration phù hợp.

**Đừng làm test chỉ có future đã completed ngay từ đầu**, vì nó khó phát hiện trường hợp cache giữ nhầm pending handle hoặc cache put bị trì hoãn. Và đừng dùng `Thread.sleep` làm cơ chế đồng bộ chính; dùng promise/latch và deadline có kiểm soát.

### Kiểm chứng concurrent same-key riêng

Giữ future pending, gửi 16 caller cùng key qua cache proxy, rồi mới complete; **đếm sourceCalls trước completion**. Nếu provider hỗ trợ single-flight, kỳ vọng giảm số loader. Nếu chỉ test hai lần gọi tuần tự sau completion, bạn đang đo cache hit, không chứng minh in-flight coalescing.

## 28. Kiểm thử `Mono` bằng subscription count

Đối với Reactor, test cần đếm **subscription vào nguồn**, không chỉ số lần method trả `Mono`.

Ví dụ concept:

```java
AtomicInteger subscriptions = new AtomicInteger();

Mono<ProductCard> source = Mono.defer(() -> {
    subscriptions.incrementAndGet();
    return Mono.just(card);
});

fakeReactiveRepository.returnFor(key, source);

// reader là bean qua Spring caching proxy.
StepVerifier.create(reader.read(tenant, product))
    .expectNext(card)
    .verifyComplete();

StepVerifier.create(reader.read(tenant, product))
    .expectNext(card)
    .verifyComplete();

assertEquals(1, subscriptions.get());
```

Đoạn mẫu cần `reactor-test`, fixture fake repository tương ứng và cache không bị ảnh hưởng bởi test khác. Nếu kết quả cache được ghi **bất đồng bộ**, test nên chờ điều kiện cache đã cập nhật theo deadline thay vì giả định timing tức thời.

### Tại sao test này phát hiện khác biệt phiên bản?

Nếu cache chỉ giữ **đối tượng Mono lạnh**, hai lần subscribe vẫn có thể gọi nguồn hai lần dù lần gọi method thứ hai hit cache. Khi adaptation cache **giá trị đã hoàn tất** hoạt động, request sau completion có thể được phục vụ từ value đã cache mà không subscribe nguồn lần nữa.

**Đó là hành vi cần chứng minh, không phải suy ra từ phiên bản được ghi trên pom/build.**

## 29. Kiểm thử `Flux`: giá trị, completion và giới hạn kích thước

Với `Flux<ProductCard>`, kiểm tra:

1. Source thực sự phát bao nhiêu element?
2. Cache chỉ nhận entry sau **completion hợp lệ**?
3. Khi hit, element được phát lại với thứ tự/hợp đồng mong muốn?
4. Khi upstream `onError` sau khi đã phát một phần dữ liệu, có vô tình cache danh sách không hoàn chỉnh không?
5. Khi subscriber cancel sớm, có lưu snapshot dở dang không?
6. Khi Flux vô hạn, có rủi ro buffer vô hạn không?
7. Cache memory/serialization của List như thế nào?
8. Query key có pagination/filter/sort đầy đủ không?

Một test:

```java
StepVerifier.create(reader.searchPage(tenant, "backpacks", 1))
    .expectNextMatches(page -> page.items().size() == 2)
    .verifyComplete();

StepVerifier.create(reader.searchPage(tenant, "backpacks", 1))
    .expectNextMatches(page -> page.items().size() == 2)
    .verifyComplete();

verify(fakeRepository, times(1))
    .findPage(eq(tenant), eq("backpacks"), eq(1), anyInt());
```

Đây là ví dụ test `Mono<ProductPage>` đã thu thập một trang hữu hạn. Với `Flux` trực tiếp, cần thêm test số emission và source subscription, không chỉ repository method invocation.

### Bộ nhớ và backpressure

Với một `Flux` streaming realtime, có thể có hàng triệu element hoặc không bao giờ complete. Caching dựa trên **collect-to-list** không phù hợp. Nên cân nhắc:

- Cache metadata hoặc **snapshot hữu hạn**.
- Paginate kết quả.
- Cache một `Mono<List<T>>` có kích thước giới hạn.
- Dùng store/event stream chuyên biệt cho luồng liên tục.
- Không cache nếu giá trị ít reuse hoặc có lifetime quá ngắn.

## 30. Ma trận test hỗ trợ theo phiên bản/provider

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Spring Framework trước 6.1, trả `Mono.defer` | Cache object publisher hay value? Hai subscription có lặp nguồn không? |
| Spring Framework 6.1+ với Caffeine async mode | Lưu value sau completion đúng contract |
| Caffeine manager chưa bật async mode | Có hỗ trợ async retrieval không, lỗi gì? |
| `CompletableFuture` pending | Không coi pending là cached business value hoàn chỉnh |
| `CompletableFuture` completed thành công | Lần tiếp theo hit, không chạy loader mới |
| Future hoàn tất exceptionally | Không lưu như cache value thành công |
| Future bị cancel | Không biến thành `NOT_FOUND` hoặc cache lỗi sai |
| `Mono.just(value)` | Value được đọc đúng và cache theo semantics |
| `Mono.defer(source)` | Đếm subscription nguồn, không chỉ method calls |
| `Mono.empty()` | Null/negative policy được xác minh |
| `Mono.error(timeout)` | Không bị biến thành empty/NOT_FOUND |
| `Flux` hữu hạn | Thu thập/emission replay đúng thứ tự/kích thước |
| `Flux` lỗi sau emission thứ hai | Không cache một snapshot hoàn chỉnh giả |
| `Flux` không bao giờ complete | Không buffer/cache vô hạn |
| `@Cacheable(sync=true)` cùng key trong một JVM | Coalescing theo provider trên công việc *thật* |
| `sync=true` với `unless` | Không dùng kết hợp không được hỗ trợ |
| Two cache names + `sync=true` | Phát hiện giới hạn operation |
| `@Async` cùng `@Cacheable` | Advice order và thread execution theo runtime |
| Self-invocation | Phát hiện proxy không intercept |
| Reactor Context có actor/tenant | Không bỏ authorization khi cache hit |
| Hai tenant cùng product ID | Không trả cross-tenant value |
| RedisCache provider/version | `Cache.retrieve` thực sự được hỗ trợ không |
| Redis timeout/Cluster redirect | CACHE_UNAVAILABLE, không phải business miss |
| Hai JVM cùng L2 miss | Không giả distributed single-flight |
| Caffeine L1 promote value sắp hết hard deadline | Không gia hạn tuổi nguồn |
| Writer COMMIT sau khi loader đọc bản cũ | Version guard/floor theo policy |
| Reactive transaction event sau commit | Event tới đúng thời điểm và có context |
| Autoscale/restart cold cache | Source budget không bị vượt |
| Cache memory dưới value lớn | Heap/GC/eviction đạt ngân sách |
| Provider nâng phiên bản | Tái chạy compatibility/concurrency tests |

Nên chạy các test **theo ma trận triển khai thực**: Framework + Boot + Reactor + provider + serializer/driver. Không cần test mọi tổ hợp phiên bản trên thế giới; chỉ cần các tổ hợp doanh nghiệp đang chạy và tổ hợp chuẩn bị nâng cấp.

## 31. Thực hành xác minh khả năng hỗ trợ của provider

Một checklist runtime ngắn cho mỗi cache region bất đồng bộ:

```text
1. Ghi nhận Framework version, Boot version, provider version.
2. Xác định CacheManager và Cache implementation runtime.
3. Xác minh Cache.retrieve có được hỗ trợ đúng use case.
4. Tạo một key mới, làm cho loader trả pending Future/Mono.
5. Gửi nhiều request same-key trong lúc loader pending.
6. Đếm actual source loads/subscriptions.
7. Hoàn tất thành công -> xác nhận cache hit ở lượt sau.
8. Lặp với exception, null/empty, cancel và timeout.
9. Lặp với different-key để phát hiện khóa quá rộng.
10. Lặp với hai JVM và Redis thật nếu có multi-instance.
11. Đo memory, source QPS, waiter p99 và commit-to-visible.
12. Chỉ bật production bằng canary khi behavior đạt SLO.
```

### Test truy cập cache SPI trực tiếp khi phù hợp

```java
org.springframework.cache.Cache cache =
    cacheManager.getCache("productCardReactive");

if (cache == null) {
    throw new IllegalStateException("Unknown cache region");
}

// Chỉ chạy trong môi trường test/diagnostic:
// Cache.retrieve(key) có thể báo UnsupportedOperationException;
// immediate miss có semantics riêng theo Cache SPI.
try {
    var asyncLookup = cache.retrieve(testKey);
    // Không tự join/block trên event-loop.
    // Test tiếp theo phải đọc kết quả theo contract provider.
} catch (UnsupportedOperationException unsupported) {
    // Đánh dấu provider/region hiện không hỗ trợ async retrieve.
}
```

**Không coi một lần `retrieve` không throw là đủ**. Phải test load, completion, concurrency, null/error và behavior trong request thực. Một adapter có thể có method nhưng vẫn thực hiện blocking work hoặc dùng khóa quá rộng.

## 32. Khi nào dùng annotation, khi nào tự viết reactive cache-aside?

| Yêu cầu | `@Cacheable` với provider hỗ trợ | Adapter reactive tường minh |
| --- | --- | --- |
| Đọc snapshot nhỏ, hữu hạn | Thường phù hợp | Có thể nhưng tốn code hơn |
| `CompletableFuture<T>` đơn giản | Phù hợp nếu adapter 6.1+ hoạt động đúng | Khi cần custom cancellation/admission |
| `Mono<T>` single value | Phù hợp nếu test source subscription pass | Khi cần nonblocking cache I/O/provider không hỗ trợ |
| `Flux<T>` streaming vô hạn | Thường **không phù hợp** collect-to-list | Có thể cache từng snapshot/page, không toàn stream |
| Negative TTL khác positive | Cần custom region/adapter | Dễ tường minh hóa outcome + TTL |
| CAS theo source revision | Annotation đơn thuần không đủ | Thường cần adapter/version-aware put |
| Multi-tier L1/L2 promotion | Hai manager không tự tạo tiering | Thường cần orchestration |
| Cross-JVM single-flight | Không mặc định | Cần coordinator riêng nếu đáng chi phí |
| Chính sách lỗi Redis phức tạp | Hook có giới hạn, phải kiểm tra | Phân loại lỗi/fallback trực tiếp rõ hơn |
| Tập trung vào tốc độ phát triển | Rất hữu ích khi semantics đơn giản | Tùy chi phí duy trì |

**Điểm chọn không phải “reactive luôn cần code thủ công”.** Nếu Spring/provider hỗ trợ kiểu kết quả và contract đơn giản, annotation có thể an toàn và gọn. Nhưng khi có hard deadline, CAS, multi-tier hoặc stream thật, code tường minh thường dễ test hơn.

## 33. Quan sát sau khi triển khai

Để biết caching async/reactive có thực sự giảm tải, không chỉ lấy số hit từ Spring:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/unavailable"}` | Cache có hit thật không? |
| `source_subscription_total` | Số subscription/query thực đến reactive nguồn |
| `source_future_started_total` | Số tác vụ async được khởi tạo |
| `source_future_completed_total{result="success/error/cancel"}` | Thành công/lỗi/cancel |
| `loader_inflight` và `loader_duration_seconds` | Số công việc nguồn đang chạy, p99 leader |
| `cache_waiter_inflight`, `cache_wait_duration_seconds` | Chờ single-flight có tăng p99? |
| `executor_active_threads`, `executor_queue_depth` | JDBC async wrapper có làm nghẽn executor? |
| `reactive_subscriber_cancel_total` | Tỷ lệ subscriber bỏ cuộc |
| `flux_elements_collected` / payload bytes | Có buffer stream quá lớn không? |
| `cache_load_error_total` | Exception/serialization fail |
| `redis_get_rate`, Redis latency/timeout | Redis L2 được giảm tải hay lỗi tăng? |
| `db_query_qps`, DB pool wait | Cache có giảm source work thật không? |
| `caffeine_estimated_size`, JVM heap/GC | Value/future/Lists chiếm bao nhiêu RAM? |
| `commit_to_visible_lag`, revision gap | Kết quả có stale vượt SLO không? |

**`CacheStats` của Caffeine không mặc định cho mọi metric ở bảng.** Những metric như source subscriptions, waiter count, cancellation và commit-to-visible thường phải instrument ở ứng dụng/adapter.

Không đưa raw cache key, email, actor ID hoặc tenant ID không giới hạn vào metric labels. Dùng cache region, provider, outcome, aggregate và sampling có kiểm soát.

### Đừng nhầm cache method-call hit với source reuse

Ví dụ một `Mono.defer` bị cache như object có thể tạo:

```text
Spring-level method cache hit: 90%
Actual DB subscriptions giảm: 0%
```

Đây là tình huống hoàn toàn có thể xảy ra khi adaptation không phù hợp. **Actual source query count** là tín hiệu quyết định lợi ích kỹ thuật, còn freshness/security là điều kiện để lợi ích ấy hợp lệ.

## 34. Bài tập tình huống: WebFlux catalog trên 16 JVM

Một hệ thống giả định:

```text
16 Spring Boot JVM chạy WebFlux
Spring Framework version: phải kiểm tra runtime
Caffeine L1: local, muốn dùng async mode
Redis L2: dùng chung, có thể Cluster
PostgreSQL: nguồn có thẩm quyền

API:
  GET /products/{id} -> Mono<ProductCard>
  GET /search?page=... -> Flux<ProductCard>
  loadCardAsync(...) -> CompletableFuture<ProductCard>

Lưu lượng:
  Hot product p-42: 8.000 GET/s
  Source load p95: 250ms
  Mỗi JVM có cache cold sau rolling deployment

Ràng buộc:
  ProductCard chỉ được stale trong giới hạn đã công bố
  Giá chốt đơn phải xác minh tại nguồn
  Tenant A và B có thể dùng cùng product ID
  Redis outage không được làm PostgreSQL quá tải
```

### Câu hỏi kiểm tra hiểu biết

1. Vì sao Spring Framework trước 6.1 có thể cho kết quả caching `Mono` khác hành vi 6.1+?
2. Nếu Spring giữ một `Mono.defer` như object, tại sao hai subscription vẫn có thể thực hiện hai DB queries?
3. Từ mốc 6.1, `CompletableFuture` nên cache object Future hay giá trị đã hoàn tất theo cơ chế adaptation?
4. Với Caffeine, cấu hình nào cần kiểm tra để dùng async cache mode?
5. `Cache.retrieve(key)` tồn tại có chứng minh provider không block và coalesce đúng không?
6. Tại sao một `Flux` streaming vô hạn không phù hợp mô hình cache collect-to-list?
7. Nếu một trang có 2.000 DTO × 4 KiB, payload khoảng bao nhiêu MiB trên một JVM?
8. Với 16 JVM cùng lưu trang ấy, tổng payload ước lượng khoảng bao nhiêu MiB?
9. Hai request cùng key trên một JVM được coalesce thì có chắc 16 JVM chỉ còn một loader không?
10. `Mono.empty()` có tự động đồng nghĩa một negative cache với TTL 5 giây không?
11. Nếu Redis timeout, có nên dùng `onErrorResume(err -> Mono.empty())` để “ổn định API” không?
12. `@Async` cùng `@Cacheable` cần xác minh những thứ gì về proxy/advice order?
13. Tại sao không đặt authorization chỉ trong thân method `@Cacheable`?
14. Khi method dùng Reactor Context để tìm tenant nhưng cache key chỉ có productId, nguy cơ gì?
15. Sau khi writer commit rev18, loader rev17 hoàn tất muộn: cần cơ chế gì?
16. Khi Redis L2 hit ở T=55 một value có hard deadline T=60, L1 có được đặt TTL mới tới T=75 không?
17. Nếu cache hit method nhưng source subscription vẫn tăng, cần xem lại điều gì?
18. Khi một follower cancel shared future, cần kiểm tra ảnh hưởng tới các follower khác như thế nào?
19. Những metric nào chứng minh caching thực sự giảm query và không tăng p99/heap?
20. Tiêu chí gì khiến bạn chọn annotation hoặc explicit reactive cache-aside?

### Gợi ý định lượng

Trong 250 ms, tải hot key:

\[
8.000\times0{,}25=2.000\text{ requests}
\]

Tải chia đều 16 JVM:

\[
2.000/16=125\text{ requests/JVM}
\]

Nếu mỗi JVM coalesce same-key load hiệu quả và mọi request nằm trong cùng một wave, tổng nguồn có thể giảm từ hàng nghìn tới **khoảng 16 loads**. Đây là mô hình lý tưởng, **không phải distributed one-load guarantee**. Nếu Redis L2 đã có value hợp lệ, số nguồn load có thể thấp hơn; nếu loader lỗi/retry, có thể cao hơn.

Với trang 2.000 phần tử × 4 KiB: **8.000 KiB ≈ 7,8125 MiB/JVM**; trên 16 JVM khoảng **125 MiB** payload, chưa tính overhead/GC. Khi số trang nóng tăng hoặc Flux không giới hạn, memory có thể là nút thắt trước cả DB.

### Checklist nghiệm thu

- [ ] Đã ghi nhận version thực của Spring Framework, Boot, provider, Reactor/driver.
- [ ] Hiểu khác biệt cache publisher object với cache value sau completion.
- [ ] Có test `CompletableFuture` pending/success/error/cancel.
- [ ] Có test `Mono.defer` dựa trên **source subscription count**.
- [ ] Có test `Mono.empty`, negative/null và error classification.
- [ ] Chỉ cache `Flux` hữu hạn với giới hạn bộ nhớ rõ; ưu tiên page snapshot.
- [ ] Caffeine async mode bật nếu đúng provider/API phiên bản.
- [ ] Redis `Cache.retrieve`/writer/driver behavior được xác minh, không suy đoán.
- [ ] `sync=true` tuân thủ giới hạn annotation và test same-key coalescing.
- [ ] Có test khác-key và nhiều JVM để biết phạm vi locking.
- [ ] Không dựa vào self-invocation/`@Async` advice order chưa kiểm chứng.
- [ ] Executor/JDBC connection pool và follower budget có giới hạn.
- [ ] Không biến cache/DB error hoặc cancellation thành `NOT_FOUND`.
- [ ] Authorization luôn chạy và key đúng tenant/view/locale.
- [ ] Invalidation sau commit phù hợp reactive transaction context.
- [ ] Có revision guard/hard deadline nếu freshness SLO yêu cầu.
- [ ] Không tự coi hai CacheManager là L1/L2 orchestration.
- [ ] Đo DB queries, subscriptions, cache hit, p99, memory và freshness.
- [ ] Đã thử Redis timeout/failover và canary nâng phiên bản.

## Kết luận

**Caching cho phương thức bất đồng bộ và phản ứng phải được xác minh theo phiên bản Spring Framework và khả năng thật của cache provider.** Từ Spring Framework 6.1, cache abstraction có cơ chế thích nghi với `CompletableFuture`, Reactor `Mono` và `Flux` theo hướng cache giá trị **sau khi hoàn tất**; với Flux hữu hạn, điều này thường đồng nghĩa thu thập dãy kết quả trước khi lưu. Caffeine cần cấu hình async cache mode tương ứng; Redis và provider khác phải được kiểm chứng dựa trên `Cache.retrieve`, driver/writer và integration test, không chỉ nhìn tên thư viện.

**`@Cacheable` không tự khiến mọi Publisher thành non-blocking, không bảo đảm một loader duy nhất trên nhiều JVM và không tự xử lý transaction/invalidation, quyền truy cập hay source revision.** Để đáp ứng mục tiêu DATA_CACHING, hãy kiểm tra **runtime version, proxy path, actual source subscriptions, completion/error/cancel, TTL, hard deadline, giới hạn RAM, tải nguồn và fallback khi Redis lỗi**. Chỉ khi các phép thử chứng minh **giảm query thật, p95/p99 tốt và dữ liệu vẫn đúng phạm vi/đủ mới** mới nên coi tích hợp async/reactive cache là sẵn sàng vận hành.
