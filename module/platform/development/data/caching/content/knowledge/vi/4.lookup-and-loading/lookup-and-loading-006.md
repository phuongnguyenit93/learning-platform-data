# Gộp yêu cầu tải trùng khóa trong cùng tiến trình

> **Chương:** Tra cứu và nạp  
> **Module:** DATA_CACHING

Cache được dùng để giảm độ trễ và tải lên database, API hoặc dịch vụ tính toán. Nhưng khi một key phổ biến chưa được cache hoặc vừa hết TTL, hàng trăm request có thể cùng thấy **cache miss** rồi đồng loạt nạp **cùng một dữ liệu**. Nguồn dữ liệu chịu một đợt tải đột biến ngay lúc cache đáng lẽ phải bảo vệ nó. **Gộp yêu cầu tải trùng khóa trong cùng tiến trình** (*per-key request coalescing*, hay *single-flight*) xử lý vấn đề bằng cách để **một yêu cầu nạp**, còn những yêu cầu khác đến cùng thời điểm và cùng key **chờ chung kết quả**.

Bài học thuộc module **DATA_CACHING**, gắn mục tiêu giảm độ trễ, tải nguồn với kiểm soát tính đúng đắn, độ mới và dung lượng. Trọng tâm là gộp lượt nạp đồng thời theo key trong **một tiến trình**; liên hệ cache key, TTL, eviction, invalidation, chống cache stampede, cách sử dụng Caffeine, Redis và Spring Cache, rồi đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các lượt miss đồng thời trùng key và lý do chúng gây tải nguồn bất thường.
2. Mô tả cơ chế **leader–follower**: một yêu cầu tải, các yêu cầu còn lại chia sẻ tác vụ đang chạy.
3. Phân biệt **single-flight**, **cache**, giới hạn số tác vụ đồng thời và khóa phân tán.
4. Sử dụng API Caffeine, Spring Cache hoặc bảng in-flight cục bộ để gộp các lượt tải theo key.
5. Xử lý lỗi, timeout, null, not found, cancellation và race với invalidation.
6. Đo hiệu quả qua lượt tải nguồn tránh được, số follower, độ trễ chờ và mức sử dụng tài nguyên.

## 2. Một đợt miss có thể tạo bao nhiêu lượt tải?

Giả sử endpoint đọc sản phẩm `product:42`. Một lần đọc database mất khoảng 80 ms. Ngay khi key này hết TTL, 200 request đến gần như đồng thời.

**Không gộp tải:**

~~~text
Request A    -> MISS -> SELECT product:42 -> response
Request B    -> MISS -> SELECT product:42 -> response
Request C    -> MISS -> SELECT product:42 -> response
...
Request 200  -> MISS -> SELECT product:42 -> response

Nếu các lượt đọc đều chạy trước khi có entry mới,
có thể xảy ra gần 200 truy vấn trùng lặp.
~~~

**Có gộp theo key:**

~~~text
Request A    -> MISS -> LEADER -> SELECT product:42 ---------+
Request B    -> MISS -> FOLLOWER, chờ -----------------------+
Request C    -> MISS -> FOLLOWER, chờ -----------------------+ -> cùng kết quả
...
Request 200  -> MISS -> FOLLOWER, chờ -----------------------+

Một lần nạp nguồn cho đợt miss trùng key trong một tiến trình.
~~~

Gộp tải **giảm công việc dư thừa**, nhưng **không biến follower thành cache hit tức thì**. Follower vẫn đợi leader hoàn thành. Nếu leader mất 80 ms thì follower đến ngay sau leader có thể chờ gần 80 ms. Lợi ích chính là tránh hàng trăm truy vấn cạnh tranh tài nguyên nguồn, từ đó có thể cải thiện độ trễ đuôi và độ ổn định khi quá tải.

Ví dụ trên giả định các request **chồng thời gian**. Nếu chúng đến tuần tự sau khi loader kết thúc, single-flight một mình không lưu kết quả để tái sử dụng; khi đó **cache** mới giúp tránh lặp lại việc nạp.

## 3. Ba đường đi khi tra một key

| Trạng thái | Có entry hợp lệ trong cache? | Đã có tác vụ nạp key đó? | Hành động |
| --- | --- | --- | --- |
| **Hit** | Có | Không cần biết | Trả giá trị đã lưu. |
| **Miss, chưa ai nạp** | Không | Chưa | Đăng ký làm **leader**, tải nguồn. |
| **Miss, đã có người nạp** | Không | Có | Làm **follower**, chờ chung kết quả hoặc lỗi. |

Bảng công việc đang thực hiện thường gọi là **in-flight map**:

~~~text
inFlight = {
  "tenant:7:product:42" -> Future<Product> đang nạp,
  "tenant:7:product:43" -> Future<Product> đang nạp,
  "tenant:7:report"     -> Future<Report> đang nạp
}
~~~

**Đồng bộ theo key**, không khóa tất cả key: sản phẩm 42 và sản phẩm 43 có thể nạp song song. Nếu kết quả phụ thuộc tenant, locale, tiền tệ, quyền người dùng hoặc bộ lọc, key phải phân biệt đủ các ngữ cảnh này. Gộp sai key đồng nghĩa chia sẻ sai dữ liệu.

~~~mermaid
flowchart TD
    A[Request tra cache] --> B{Cache hit?}
    B -->|Có| C[Trả dữ liệu đã lưu]
    B -->|Không| D{Đã có loader in-flight cho key?}
    D -->|Có| E[Trở thành follower]
    D -->|Không| F[Đăng ký leader nguyên tử]
    F --> G[Kiểm tra lại cache khi cần]
    G --> H{Đã có dữ liệu?}
    H -->|Có| I[Hoàn thành tác vụ chung]
    H -->|Không| J[Tải nguồn và ghi cache]
    J --> I
    I --> K[Dọn in-flight]
    E --> L[Nhận kết quả hoặc lỗi chung]
    K --> L
~~~

Khi nhiều request cùng đến, thao tác chọn leader **phải nguyên tử**; việc kiểm tra `inFlight.get(key) == null` rồi mới đặt future bằng hai thao tác riêng có thể khiến hai request cùng làm leader. Trong luồng cache-aside, kiểm tra cache thêm lần nữa bên trong leader giúp tránh nạp thừa nếu một request khác vừa điền cache giữa hai bước kiểm tra.

## 4. Single-flight khác cache ở điểm nào?

| Cơ chế | Điều được giữ hoặc điều phối | Giải quyết |
| --- | --- | --- |
| **Cache** | Kết quả đã tải xong, còn hợp lệ theo TTL/eviction. | Tránh tải lại qua nhiều thời điểm. |
| **Single-flight** | **Tác vụ đang tải** cho cùng một key. | Gộp các request *đồng thời*. |
| **Semaphore** | Số lượt tải được chạy đồng thời. | Giới hạn tổng áp lực nguồn. |
| **Rate limiter** | Số request cho phép trong khoảng thời gian. | Giới hạn tốc độ, không tự chia sẻ kết quả. |
| **Distributed lock** | Quyền xử lý giữa nhiều tiến trình. | Điều phối xuyên instance với chi phí và rủi ro riêng. |

Dòng thời gian:

~~~text
10:00:00.000  A đến, cache MISS -> leader bắt đầu nạp
10:00:00.005  B đến, cache MISS -> follower chờ A
10:00:00.008  C đến, cache MISS -> follower chờ A
10:00:00.080  A hoàn thành, ghi cache, B/C nhận cùng kết quả
10:00:01.000  D đến -> cache HIT, không cần vào single-flight
10:05:00.000  TTL hết -> đợt miss mới có thể bắt đầu
~~~

Single-flight không thay thế TTL và invalidation. Nếu loader trả `null` mà cache không lưu được, hoặc nguồn thất bại, request đến sau khi tác vụ kết thúc có thể lại bắt đầu một đợt nạp mới.

## 5. Dùng Caffeine để gộp nạp theo key

**Caffeine** là cache trong bộ nhớ JVM. API `Cache.get(key, mappingFunction)` có ngữ nghĩa tính toán nguyên tử cho một key, vì vậy các request cạnh tranh cùng key trong một instance không cùng chạy nhiều mapping function độc lập.

Ví dụ Java với `ProductDto` và `ProductRepository` là kiểu do ứng dụng định nghĩa:

~~~java
Cache<String, ProductDto> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto getProduct(String tenantId, long productId) {
    String key = tenantId + ":product:" + productId;
    return productCache.get(key, ignored ->
        repository.loadProduct(tenantId, productId)
    );
}
~~~

Các điểm cần hiểu:

- Có entry còn hiệu lực: `get` trả giá trị cache mà không nạp lại.
- Chưa có entry: loader chạy cho key; các lời gọi cạnh tranh cùng key được đồng bộ.
- Hai key khác nhau có thể được tính riêng; không cần một khóa toàn cục.
- `expireAfterWrite`, `maximumSize` quyết định thời gian sống và số entry được giữ, **không phải** cơ chế bảo đảm kết quả mới nhất khi database thay đổi.
- Loader ném exception không tạo một giá trị cache thành công. Request sau có thể nạp lại.
- Caffeine không lưu mapping `null`. Nếu loader trả null, đợt gọi kế tiếp sau khi lần tính kết thúc có thể tiếp tục miss.

### Kết quả không tìm thấy cần biểu diễn riêng

Nếu database trả not found hợp lệ, muốn tránh query lặp phải trả một giá trị **không-null** như `Absent`:

~~~java
sealed interface LookupResult
    permits LookupResult.Found, LookupResult.Absent {
    record Found(ProductDto product) implements LookupResult {}
    record Absent() implements LookupResult {}
}

Cache<String, LookupResult> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

LookupResult findProduct(String tenantId, long productId) {
    String key = tenantId + ":product:" + productId;
    return productCache.get(key, ignored ->
        repository.find(tenantId, productId)
            .<LookupResult>map(LookupResult.Found::new)
            .orElseGet(LookupResult.Absent::new)
    );
}
~~~

Ở đây `repository.find` trả `Optional<ProductDto>` sau khi truy vấn **thành công**, và ném exception khi database lỗi. `Absent` có nghĩa “nguồn xác nhận không có sản phẩm”, **không có nghĩa timeout**. Ví dụ dùng chung TTL để ngắn gọn; trong thực tế negative cache thường cần TTL riêng, giới hạn dung lượng và invalidation khi đối tượng được tạo.

### LoadingCache và AsyncLoadingCache

`LoadingCache.get(key)` dùng loader đã cấu hình, phù hợp cho nạp đồng bộ. Với nguồn trả `CompletableFuture`, `AsyncLoadingCache` hỗ trợ chia sẻ future nạp theo key:

~~~java
AsyncLoadingCache<String, ProductDto> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            repository.loadAsync(key)
        );

CompletableFuture<ProductDto> result =
    asyncCache.get("tenant7:product:42");
~~~

`repository.loadAsync` là phương thức giả định của ứng dụng, trả future thực sự đại diện cho lượt nạp. Nếu một request HTTP hủy chờ, đừng tự động `cancel` future được chia sẻ cho các follower khác. Tách deadline của từng request khỏi timeout I/O nguồn và giới hạn số công việc đang chạy.

## 6. Khi cần tự quản lý tác vụ in-flight

Giả sử cache-aside dùng Redis và các thao tác `GET`/`SET` cơ bản. Hai request gọi `GET` gần nhau có thể cùng miss; Redis không tự gộp hai lời gọi đọc database của ứng dụng. Có thể đặt một bảng `ConcurrentHashMap<K, CompletableFuture<V>>` **trong JVM** để chia sẻ lượt tải.

Mẫu Java 17 sau dùng `putIfAbsent` để chọn leader:

~~~java
import java.util.concurrent.*;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();

    public V execute(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> own = new CompletableFuture<>();
        CompletableFuture<V> existing = inFlight.putIfAbsent(key, own);

        if (existing == null) { // Leader
            try {
                V value = loader.call();
                own.complete(value);
                return value;
            } catch (Throwable failure) {
                own.completeExceptionally(failure);
                if (failure instanceof Error error) throw error;
                if (failure instanceof Exception ex) throw ex;
                throw new RuntimeException(failure);
            } finally {
                // Chỉ xóa tác vụ mà lượt này sở hữu.
                inFlight.remove(key, own);
            }
        }

        // Follower: nhận kết quả hoặc nguyên nhân lỗi của leader.
        try {
            return existing.get();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        } catch (ExecutionException wrapped) {
            Throwable cause = wrapped.getCause();
            if (cause instanceof Error error) throw error;
            if (cause instanceof Exception ex) throw ex;
            throw new RuntimeException(cause);
        }
    }
}
~~~

**Mẫu này chỉ minh họa đồng bộ trong một tiến trình.** Nó chưa chứa cache, timeout chờ, giới hạn số key hoặc xử lý overload. `putIfAbsent` làm thao tác đăng ký leader nguyên tử. `remove(key, own)` bảo đảm chỉ xóa future mà leader sở hữu, hạn chế xóa nhầm một lần nạp mới trong implementation mở rộng. `completeExceptionally` truyền nguyên nhân lỗi cho các follower; `finally` giúp dọn task để request về sau có thể retry.

Lưu ý ba trường hợp quan trọng:

- **Loader đệ quy gọi `execute` cùng key**: leader có thể biến thành follower của chính future mà nó chưa hoàn thành, gây deadlock. Tránh recursion này hoặc phát hiện nó trước khi chờ.
- **Leader bị kẹt ở I/O vô thời hạn**: future tiếp tục tồn tại và follower tiếp tục chờ; cần timeout của client gọi nguồn và cơ chế giám sát/dọn dẹp tương ứng.
- **Một follower bị ngắt**: request đó ngừng chờ, nhưng leader và các follower khác có thể tiếp tục. Không tự coi việc một follower bỏ chờ là lý do xóa task chung.

### Ghép single-flight với cache-aside dùng Redis

~~~java
private final SingleFlight<String, ProductDto> flights =
    new SingleFlight<>();

ProductDto getProduct(String key) throws Exception {
    ProductDto cached = redisCache.getProduct(key);
    if (cached != null) return cached;

    return flights.execute(key, () -> {
        // Double-check sau khi đã vào nhóm leader/follower.
        ProductDto alreadyLoaded = redisCache.getProduct(key);
        if (alreadyLoaded != null) return alreadyLoaded;

        ProductDto loaded = repository.loadProduct(key);
        redisCache.putProduct(key, loaded, Duration.ofMinutes(5));
        return loaded;
    });
}
~~~

Ví dụ giả định `getProduct` của Redis adapter trả null **chỉ khi key không tồn tại**, còn repository trả `ProductDto` không-null nếu thành công. Nếu nghiệp vụ có giá trị null hoặc not found, phải dùng kiểu kết quả/sentinel rõ ràng, tránh nhầm miss với dữ liệu. Lỗi kết nối Redis cũng không phải cache miss; cần xử lý và đo riêng.

**Giới hạn:** trường `flights` ở trên sống trong **một JVM**. Nếu bốn instance cùng miss key Redis, mỗi instance có thể trở thành một leader riêng và tất cả cùng tải nguồn.

## 7. Spring Cache với @Cacheable(sync = true)

Spring Cache cho phép `@Cacheable(sync = true)` yêu cầu cache provider **đồng bộ lượt nạp cho cùng key** khi provider hỗ trợ. Đây là hint ở lớp trừu tượng, không phải lời hứa đồng bộ giữa mọi instance.

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("products");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0", sync = true)
    public ProductDto getProduct(Long productId) {
        return repository.loadProduct(productId);
    }
}
~~~

Trong ví dụ, khi nhiều lời gọi cùng đi qua **Spring proxy** và cùng key, backend Caffeine có thể gộp việc tính một giá trị. Cần lưu ý:

- `sync = true` chỉ hỗ trợ một tập tính năng giới hạn; không dùng chung với `unless` và không dùng đồng thời nhiều cache name.
- Provider khác nhau có thể có cách thực hiện khác nhau; cần kiểm thử với CacheManager cụ thể.
- Với proxy Spring mặc định, **self-invocation** (một phương thức trong cùng object gọi `getProduct`) có thể bỏ qua interceptor.
- Caffeine cục bộ là cache riêng từng instance. Cache và đồng bộ theo key không tự lan qua các node.
- Nếu sản phẩm thuộc từng tenant, `key = "#p0"` chỉ an toàn khi productId là duy nhất xuyên tenant; nếu không, phải thêm tenant vào key.

`@Cacheable(sync = true)` gộp lượt tải khi miss; `@CacheEvict` và transaction vẫn cần được thiết kế đúng để kiểm soát độ mới. Việc đồng bộ nạp **không bảo đảm** chống mọi race giữa đọc và cập nhật.

## 8. Xử lý lỗi, timeout và hủy request

Một leader thất bại có thể khiến **nhiều follower cùng nhận lỗi**. Đây là hành vi hợp lý khi nguồn không khả dụng, nhưng không được biến lỗi thành kết quả rỗng hoặc not found rồi cache dài hạn.

| Sự kiện | Hành vi nên có | Điều cần tránh |
| --- | --- | --- |
| Leader nạp thành công | Hoàn thành future và ghi kết quả hợp lệ. | Ghi sai key hoặc giá trị đã cũ. |
| Leader ném exception | Truyền lỗi cho follower; xóa in-flight. | Cache lỗi như `[]`, null hoặc `ABSENT` giả. |
| Leader rất chậm | Giới hạn thời gian chờ và timeout nguồn. | Request hoặc task tồn tại mãi. |
| Follower hết deadline | Dừng chờ ở request đó, giữ tác vụ chung nếu còn người cần. | Hủy future chung vì một follower. |
| Mất kết nối Redis | Ghi nhận lỗi cache, fallback theo chính sách. | Coi mọi lỗi Redis như miss bình thường. |
| Nguồn hồi phục sau lỗi | Request mới có cơ hội tải lại. | Giữ future lỗi vĩnh viễn trong in-flight. |

Một negative result `ABSENT` chỉ hợp lệ sau khi **nguồn đã xác nhận không có đối tượng**. Nếu database timeout, kết quả đúng là **FAILURE**, không phải `ABSENT` hay `EMPTY`.

Phân biệt **timeout chờ follower** với **timeout công việc nguồn**. Thay `existing.get()` bằng `existing.get(timeout, unit)` giới hạn **thời gian chờ của follower**, nhưng **không dừng loader đang chạy**. Tác vụ nguồn vẫn cần HTTP/SQL client timeout, circuit breaker hoặc kiểm soát hủy phù hợp. Khi dùng future dùng chung, không dùng `cancel` của follower để phá vỡ nhu cầu của follower khác.

Không nên chặn giữ lock tổng thể trong suốt I/O. Nếu áp dụng async, dùng future/promise để request khác có thể đăng ký callback mà không chiếm một thread chờ đồng bộ, cùng với giới hạn số công việc đang chạy.

## 9. Single-flight theo key không giải quyết mọi tải đồng thời

Giả sử 10.000 request cùng lúc cho **10.000 key khác nhau**. Không có công việc trùng key để gộp; hệ thống vẫn có thể bắt đầu 10.000 lượt tải. Vì vậy cần kết hợp:

| Biện pháp | Giải quyết |
| --- | --- |
| **Single-flight theo key** | Gộp các request chồng thời gian cho cùng key. |
| **Concurrency limit / semaphore** | Giới hạn tổng lượt truy vấn nguồn đồng thời. |
| **Bounded queue / backpressure** | Giới hạn số request chờ và bộ nhớ tiêu thụ. |
| **TTL jitter** | Tránh hàng loạt key cùng hết hạn một thời điểm. |
| **Refresh sớm** | Phân bố tải cập nhật trước khi key hết hiệu lực, nếu độ mới cho phép. |
| **Stale-while-revalidate** | Giảm chờ trên đường đọc bằng bản cũ, nếu nghiệp vụ cho phép. |
| **Prewarming key nóng** | Chuẩn bị trước kết quả hay được truy cập khi cold start. |

Đừng chọn TTL dài hoặc trả stale chỉ để đạt hit rate cao mà vi phạm giới hạn độ mới. Với tồn kho, số dư hoặc quyền truy cập, việc xác nhận tại nguồn có thẩm quyền ở bước giao dịch có thể vẫn là bắt buộc.

### Đừng khóa quá rộng

Một khóa `synchronized` toàn cục quanh mọi lần tải khiến `product:42` phải đợi `product:43` dù không liên quan. Đúng hơn là **mỗi key một tác vụ in-flight**, có thể kết hợp semaphore để giới hạn tổng tài nguyên.

### Đừng để bảng in-flight phình vô hạn

Future tồn tại cũng chiếm bộ nhớ. Nếu loader bị kẹt hoặc có quá nhiều key không trùng, bảng này có thể phình lớn. Giới hạn I/O, số key đang xử lý, hàng đợi và thời gian chờ; dọn trạng thái khi tác vụ hoàn thành; đo số key in-flight và follower đang đợi.

## 10. Race giữa single-flight và invalidation

Gộp lượt tải **không tự đảm bảo nhất quán** khi dữ liệu nguồn thay đổi:

~~~text
T1  Request A: cache MISS, leader đọc sản phẩm version 8.
T2  Request B: ghi database version 9, commit.
T3  Request B: invalidate product:42.
T4  Request A: hoàn thành phép đọc cũ và ghi version 8 vào cache.
T5  Request C: cache HIT version 8 mặc dù nguồn là version 9.
~~~

Đây là **stale repopulation**. Single-flight chỉ bảo đảm có ít lượt tải trùng key, không điều phối **thứ tự của cập nhật và công bố kết quả tải**.

Các lựa chọn tùy yêu cầu consistency:

1. Nếu cho phép độ cũ hữu hạn: TTL và invalidation sau commit giúp giảm thời gian bản cũ tồn tại, nhưng phải chấp nhận khả năng race.
2. Nếu phải tránh ghi đè bản mới: áp dụng **generation/version per key** và điều kiện ghi nguyên tử; leader chỉ công bố kết quả nếu version/generation chưa đổi.
3. Nếu yêu cầu nghiêm ngặt: tuần tự hóa load và update theo key hoặc thiết kế giao thức cập nhật cache có thứ tự.
4. Với transaction: tránh invalidate **trước commit** khiến request khác nạp lại phiên bản chưa commit.

Chỉ đưa trường `version` vào dữ liệu mà **không kiểm tra điều kiện trước khi ghi** chưa chặn được race. Việc phối hợp còn phải cân nhắc phạm vi cache cục bộ hay phân tán.

## 11. Một tiến trình khác với nhiều instance

Giả sử bốn JVM phía sau load balancer cùng dùng Redis:

~~~text
                  Redis: product:42 chưa tồn tại
                             |
              +--------------+--------------+
              |              |              |
          Instance A     Instance B     Instance C ... D
            leader A       leader B       leader C     leader D
              |              |              |           |
              +--------------+--------------+-----------+
                             |
                    Database / upstream
~~~

Mỗi JVM chỉ thấy future trong `inFlight` của chính nó. Nếu cả bốn instance đều có request cùng miss, **có thể có bốn leader**, thay vì một leader toàn cụm. Redis dùng chung không tự biến thao tác `GET` thành distributed single-flight.

Muốn phối hợp toàn cụm, có thể nghiên cứu distributed lock, nạp tập trung hoặc refresh phân tán. Nhưng distributed lock cần thời hạn, nhận diện chủ sở hữu, giải phóng khóa an toàn, xử lý lease hết hạn và **kiểm tra lại cache sau khi giành quyền nạp**. Nếu nguồn chấp nhận một số lượt đọc trùng giới hạn, single-flight cục bộ + giới hạn đồng thời + TTL jitter thường đơn giản hơn.

Đừng báo “mỗi key chỉ tải một lần” mà không nêu **phạm vi**. Phát biểu đúng là “tối đa một lượt tải đồng thời cho cùng key **trong cùng bảng in-flight của một tiến trình**”, với các giả định về implementation và thời gian chồng request.

## 12. Đo hiệu quả vận hành

Chỉ số hit rate không đủ: các request follower có thể **đều nhìn thấy miss** nhưng chỉ một request thật sự đọc nguồn. Nên đo riêng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Số request trúng cache hoặc đi vào đường miss. |
| `singleflight_leader_total` | Số lần có tác vụ nạp mới. |
| `singleflight_join_total` | Số request tham gia một tác vụ đang chạy. |
| `inflight_keys` | Số key đang có tác vụ nạp. |
| `singleflight_wait_duration` | Thời gian follower chờ (p50/p95/p99). |
| `load_started_total` / `load_failure_total` | Số lượt nạp nguồn thực sự và số lần thất bại. |
| `source_load_duration` | Thời gian load và phân phối đuôi. |
| `origin_qps`, CPU, database I/O | Tải nguồn trước/sau. |
| `cache_eviction_total`, memory | Miss do thiếu dung lượng hoặc key churn. |

Ví dụ, trong một đợt có 100 request **cùng key và thật sự concurrent**, một leader và 99 follower nghĩa là giảm được tối đa 99 lượt nạp so với cách mọi request tự load. Nhưng 99 follower **không nhất thiết là cache hit**; chúng đã đi vào nhánh miss và chờ leader.

Một tỷ lệ mô tả là:

~~~text
coalesced_fraction =
    joined_followers / (joined_followers + leaders)

Ví dụ: 99 / (99 + 1) = 99% trên một đợt.
~~~

Đây là tỷ lệ lượt yêu cầu được gộp **trong luồng single-flight**, không phải hit rate toàn ứng dụng. Cần quan sát thêm số load nguồn, p95/p99 request latency, tỷ lệ lỗi/timeout và CPU/bộ nhớ của bảng in-flight. Không dùng từng cache key/user ID làm metric label vì cardinality lớn và rủi ro lộ dữ liệu.

## 13. Ma trận kiểm thử concurrency

Thử nghiệm phải tạo được **request chồng thời gian**. Chạy các request tuần tự rồi thấy chỉ một lượt tải là chưa đủ: đó có thể chỉ là cache hit sau lần đầu.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| 20 request cùng miss **một key** | Một leader, các follower chia sẻ kết quả; nguồn chỉ có một load trong tiến trình. |
| 20 request cùng miss **20 key khác nhau** | Key độc lập vẫn có thể được tải song song, trong giới hạn capacity. |
| Loader chậm 200 ms | Các follower không mở thêm truy vấn trùng key. |
| Loader ném exception | Lỗi truyền tới các follower, in-flight được dọn; lần sau có thể retry. |
| Loader trả `null` | Hành vi được xác định rõ theo cache provider, không nhầm miss với null hợp lệ. |
| Repository xác nhận not found | Không tự coi đó là lỗi; có sentinel/negative TTL nếu cần. |
| Một follower hết deadline | Không cancel tác vụ chung của những người còn lại. |
| Loader treo | Có I/O timeout và không tích tụ vô hạn future. |
| Invalidation khi leader đang nạp | Không ghi đè bản mới theo yêu cầu nhất quán đã chọn. |
| Hai instance cùng miss Redis | Có thể xuất hiện một leader **mỗi instance**. |
| ID giống nhau ở hai tenant | Không dùng chung tác vụ hoặc cache value sai phạm vi. |

Trong Java, có thể dùng `CountDownLatch` hoặc `CyclicBarrier` để đồng bộ điểm xuất phát của nhiều request. Cho loader chờ một latch khác đến khi các follower đã vào luồng miss, rồi mới nhả kết quả. Kiểm tra trực tiếp **số lần gọi repository** thay vì suy đoán từ thời gian chạy.

## 14. Những lỗi triển khai thường gặp

1. **Check-then-act không nguyên tử:** hai request cùng không thấy future và tự tạo hai leader.
2. **Bỏ qua kiểm tra cache lần hai:** leader tải thừa dù key vừa được request khác điền.
3. **Không dọn in-flight khi lỗi:** request sau mắc kẹt hoặc nhận lỗi cũ.
4. **Khóa toàn bộ cache:** key độc lập phải chờ nhau, giảm throughput.
5. **Không hạn chế key đang load:** hàng nghìn key khác nhau vẫn gây quá tải.
6. **Hủy shared future tùy tiện:** một follower làm hỏng kết quả của cả nhóm.
7. **Sai cache key:** tenant hoặc filter khác nhau nhận chung dữ liệu.
8. **Loader gọi lại cùng key:** dễ tự chờ chính mình.
9. **Nhầm gộp tải với consistency:** không xử lý race load–invalidate.
10. **Nhầm phạm vi cục bộ với phân tán:** nhiều instance vẫn tạo nhiều leader.

## 15. Tình huống thực hành

**Bài 1 — một key nóng.** Một instance nhận 100 request cùng lúc cho `product:42`, cache trống, mỗi lượt tải nguồn mất 120 ms. Nếu gộp thành công, bao nhiêu lần đọc nguồn xảy ra trong đợt miss? Follower có được phản hồi ngay trong 1 ms không?

*Gợi ý:* Một lượt nạp nguồn, các follower chờ cùng kết quả nên độ trễ của follower vẫn phụ thuộc leader.

**Bài 2 — nhiều key độc nhất.** Có 2.000 request cùng lúc cho 2.000 key khác nhau. Vì sao single-flight gần như không giảm tổng số lần load? Cần thêm cơ chế gì?

*Gợi ý:* Không có tác vụ trùng key; cần concurrency limit, backpressure, giới hạn bộ nhớ, tối ưu nguồn hoặc batch.

**Bài 3 — bốn instance.** Mỗi instance nhận 30 request cùng miss một key Redis. Nếu chỉ có single-flight cục bộ, tối đa bao nhiêu lượt nạp đồng thời từ các instance này?

*Gợi ý:* Có thể lên tới bốn leader, một ở mỗi JVM; không được khẳng định một lượt load toàn cụm.

**Bài 4 — nguồn thất bại.** Loader bắt timeout rồi trả `List.of()`; kết quả được cache 10 phút. Điều gì sai, dù các request đã được gộp?

*Gợi ý:* Lỗi bị ngụy trang thành kết quả rỗng hợp lệ. Để lỗi nổi lên và xử lý theo chính sách failure, không cache như dữ liệu.

**Bài 5 — bản cũ quay lại.** Leader đọc version 8; request cập nhật commit version 9 và invalidate; leader ghi version 8 sau đó. Gộp tải có giải quyết được không?

*Gợi ý:* Không. Cần generation/version được kiểm tra khi ghi hoặc phối hợp thứ tự giữa load và update.

## 16. Checklist triển khai

- Key đủ phân tách mọi ngữ cảnh làm khác kết quả.
- Chọn leader nguyên tử **theo key**, không khóa toàn cục.
- Có TTL/eviction phù hợp và cache giá trị hợp lệ sau khi nạp thành công.
- Không lẫn kết quả null/not found với cache miss và lỗi nguồn.
- Future được hoàn thành và dọn đúng khi thành công hoặc thất bại.
- Timeout/cancellation có chính sách riêng cho leader và follower.
- Giới hạn số key đang tải, số kết nối nguồn và số request chờ.
- Kiểm tra race với invalidation/transaction theo mức nhất quán yêu cầu.
- Hiểu phạm vi một instance và chi phí khi mở rộng nhiều node.
- Có số liệu trước/sau: load started, follower count, source QPS, p95/p99, lỗi, eviction và bộ nhớ.

## Tổng kết

**Single-flight theo key trong một tiến trình** cho phép nhiều request đồng thời dùng chung **một tác vụ nạp đang diễn ra**, giảm lượt tải trùng, hạn chế cache stampede và bảo vệ nguồn dữ liệu. Nó **bổ sung** cho cache: single-flight gộp công việc đang chạy, cache lưu kết quả đã hoàn thành. Caffeine cung cấp phép nạp nguyên tử theo key qua `get(key, loader)`; Spring Cache có `@Cacheable(sync = true)` khi provider hỗ trợ; ứng dụng Redis cache-aside có thể thêm bảng future in-flight cục bộ. Cần xử lý null, lỗi, timeout, giới hạn đồng thời và race với invalidation; đồng thời không nhầm một bảng in-flight JVM với cơ chế phối hợp toàn cụm. Hiệu quả phải được xác minh qua **lượt tải nguồn tránh được, số follower, độ trễ và tính đúng đắn**, chứ không chỉ cache hit rate.
