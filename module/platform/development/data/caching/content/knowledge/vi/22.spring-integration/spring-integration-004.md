# Thiết kế nhiều CacheManager và lựa chọn bằng CacheResolver

## 1. Vì sao một ứng dụng Spring cần nhiều CacheManager?

Trong module **DATA_CACHING**, cache được dùng để **giảm độ trễ và tải lên nguồn dữ liệu** nhưng phải kiểm soát đồng thời **tính đúng đắn, độ mới, dung lượng và chi phí vận hành**. Trong ứng dụng Spring Boot, các loại dữ liệu hiếm khi có cùng đặc tính:

- Cấu hình hiển thị ít thay đổi có thể giữ tại **Caffeine trong JVM** để trả kết quả cực nhanh.
- Catalog dùng chung giữa nhiều instance có thể hợp lý hơn ở **Redis**, với TTL và invalidation rõ ràng.
- Kết quả tìm kiếm lớn có thể không nên vào Caffeine vì chiếm heap, hoặc cần cache riêng với ngân sách trọng số.
- Dữ liệu theo tenant, quyền truy cập hay snapshot nhạy độ mới cần key/TTL/nguồn có thẩm quyền chặt chẽ hơn.
- Hệ thống triển khai nhiều vùng hoặc nhiều cụm Redis có thể cần chọn một backend theo **quy tắc định tuyến ổn định**, không phải theo cảm tính của từng method.

**`CacheManager`** cung cấp và quản lý các đối tượng cache theo tên. Một ứng dụng có thể định nghĩa nhiều `CacheManager` để mỗi nhóm cache sử dụng backend, cấu hình TTL, giới hạn dung lượng, serializer hoặc chính sách lỗi khác nhau.

**`CacheResolver`** quyết định **tập `Cache` thực tế** sẽ được dùng cho một cache operation ở một lời gọi cụ thể. Nó có thể dùng tên cache, metadata operation và tham số phương thức để chọn manager/cache phù hợp.

> **Điểm mấu chốt:** nhiều `CacheManager` là **nhiều kho cache có thể lựa chọn**; `CacheResolver` là **chính sách lựa chọn**. Việc có cả Caffeine và Redis không tự làm Spring đọc Caffeine trước rồi fallback Redis.

Bài thuộc chương **Tích hợp Spring** hướng dẫn cấu hình, thiết kế routing an toàn, đọc/ghi/invalidation, transaction, kiểm thử concurrency và đo hiệu quả khi phối hợp **Spring Cache, Caffeine, Redis**.

## 2. Bức tranh kiến trúc và ranh giới trách nhiệm

~~~mermaid
flowchart TD
    A["Controller / API"] --> P["Spring cache proxy"]
    P --> O["@Cacheable / @CachePut / @CacheEvict"]
    O --> Q{"CacheResolver"}
    Q -->|"Nhóm local"| L["CaffeineCacheManager"]
    Q -->|"Nhóm shared"| R["RedisCacheManager"]
    L --> C["Caffeine cache trong JVM"]
    R --> D[("Redis cache dùng chung")]
    O -->|"MISS hoặc method phải chạy"| S["Service / nguồn dữ liệu"]
    S --> DB[("Database có thẩm quyền")]
~~~

**Các ranh giới cần phân biệt:**

| Thành phần | Chịu trách nhiệm | Không tự làm |
| --- | --- | --- |
| `@Cacheable` | Yêu cầu tra cache, có thể bỏ qua method khi HIT | Chọn backend nếu chưa có manager/resolver |
| `@CachePut` | Chạy method rồi ghi kết quả theo cache operation | Đồng bộ transaction DB với mọi cache |
| `@CacheEvict` | Xóa key hoặc toàn cache theo rule | Tự tìm mọi derived key/instance chứa bản sao |
| `CacheManager` | Trả đối tượng `Cache` từ tên cache | Phối hợp mọi cache manager khác thành L1/L2 |
| `CacheResolver` | Chọn collection `Cache` cho operation | Tạo transaction nguyên tử, quyết định TTL, sinh key mặc định |
| `KeyGenerator` / SpEL `key` | Xác định key trong cache được chọn | Chọn backend có tính nhất quán |
| Caffeine | Lưu entry trong heap JVM, admission/eviction/expiration | Tự đồng bộ entry giữa các JVM |
| Redis | Cache truy cập qua mạng dùng chung giữa client | Tự bảo đảm bản sao đúng source version |
| Database/source | Lưu và kiểm tra trạng thái nghiệp vụ có thẩm quyền | Tự biết mọi bản sao cache cần xóa |

Tầng proxy Spring tính key và áp dụng cache operation với các cache được resolve. **Resolver chọn cache, không làm thay công việc xác định key**; nếu cần key đặc thù phải dùng `key`/KeyGenerator nhất quán ở tất cả đường đọc, put, evict.

## 3. Ví dụ nghiệp vụ: ba nhóm dữ liệu, ba chính sách khác nhau

Một dịch vụ `ProductService` được triển khai trên **8 Spring Boot replicas**. Giả sử có các dữ liệu:

| Dữ liệu | Mức tái sử dụng | Độ mới chấp nhận | Backend thử nghiệm | Lý do |
| --- | --- | --- | --- | --- |
| `featureConfigLocal` | Rất cao trong từng JVM | Có event/TTL ngắn | Caffeine | Tránh mạng với thông tin hiển thị |
| `productByIdShared` | Cao, nhiều replica cùng đọc | 60–120 giây tùy nghiệp vụ | Redis | Cùng cache entry giữa các instance |
| `productBySkuShared` | Cao, dùng chung | Theo source version/invalidation | Redis | Tra cứu nhiều đường dùng chung |
| `searchPreviewLocal` | Trung bình, value kích thước khác nhau | Rất ngắn | Caffeine weighted, hoặc bypass | Bảo vệ heap/p99 |
| `checkoutInventory` | Có nhu cầu tra, nhưng quyết định nhạy đúng đắn | Không chấp nhận stale cho giữ hàng | **Không dùng cache để chốt** | Cần transaction tại nguồn |

Tên cache là **hợp đồng logic**, không nhất thiết bằng tên table, Redis key hoặc cấu hình bean. Có thể giữ những cache đọc phổ thông ở Redis và những dữ liệu local dễ tái tạo ở Caffeine.

Đừng tạo resolver chọn backend dựa trên số lượng CPU rảnh hoặc “Redis đang chậm thì tự chuyển sang Caffeine” nếu hai backend **không có cách đồng bộ dữ liệu**. Chuyển tùy tiện giữa hai kho lưu trữ có thể biến một request thành HIT v7, request sau HIT v8 chỉ vì đường route đổi.

## 4. Khi chỉ cần chọn cố định: dùng @Cacheable(cacheManager = ...)

Cách đơn giản nhất để dùng nhiều manager là **chọn rõ ràng trong từng annotation**:

~~~java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "featureConfigLocal",
        cacheManager = "localCacheManager",
        key = "#p0"
    )
    public FeatureConfig feature(String region) {
        return repository.loadFeatureConfig(region);
    }

    @Cacheable(
        cacheNames = "productByIdShared",
        cacheManager = "sharedCacheManager",
        key = "#p0 + ':' + #p1"
    )
    public ProductSnapshot product(String tenantId, long productId) {
        return repository.loadProduct(tenantId, productId);
    }
}
~~~

Ở đây:

- `cacheManager` trỏ **tên Spring bean của CacheManager**, không phải hostname Redis.
- `cacheNames` xác định **cache logic bên trong manager được chọn**.
- `#p0`, `#p1` tránh phụ thuộc tên parameter Java có được build giữ lại hay không; vẫn phải kiểm tra định dạng key.
- `FeatureConfig`, `ProductSnapshot` và `ProductRepository` là các kiểu minh họa; cần triển khai thực tế.
- Cấu hình này **không cần custom CacheResolver** nếu mỗi method luôn dùng một manager cố định.

**Nguyên tắc chọn:** nếu phương thức A luôn dùng Caffeine còn phương thức B luôn dùng Redis, annotation `cacheManager` trực tiếp thường dễ review hơn một resolver dài. Chỉ thêm custom resolver khi **có quy tắc lựa chọn có ý nghĩa** hoặc muốn thống nhất chính sách định tuyến trên nhiều method.

## 5. Cấu hình hai CacheManager trong Spring Boot

Một cấu hình minh họa sử dụng **Caffeine local** và **Redis shared** với hai bean được đặt tên rõ ràng:

~~~java
@Configuration
@EnableCaching
public class MultiCacheConfiguration {
    @Bean("localCacheManager")
    public CacheManager localCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "featureConfigLocal", "searchPreviewLocal");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats());
        return manager;
    }

    @Bean("sharedCacheManager")
    public CacheManager sharedCacheManager(
            RedisConnectionFactory redisConnectionFactory) {

        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(90))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(defaults)
                .withInitialCacheConfigurations(Map.of(
                        "productByIdShared", defaults,
                        "productBySkuShared",
                        defaults.entryTtl(Duration.ofSeconds(120))))
                .disableCreateOnMissingCache()
                .build();
    }
}
~~~

Ví dụ cần imports tương ứng từ Spring Context/Spring Cache, `org.springframework.cache.caffeine.CaffeineCacheManager`, `org.springframework.data.redis.cache.*`, `org.springframework.data.redis.connection.RedisConnectionFactory`, Caffeine, `java.time.Duration` và `java.util.Map`. Đã lược bỏ credential/connection factory config và serializer để tập trung vào nhiều manager.

**Lưu ý production:**

- `CaffeineCacheManager` ở ví dụ được khai báo tên cache cố định để tránh typo tự sinh cache ngoài ý định.
- Redis manager sử dụng cấu hình cache cụ thể theo tên và có thể cấm tạo cache không khai báo. Cần kiểm tra API của phiên bản Spring Data Redis đang chạy.
- `RedisCacheConfiguration.defaultCacheConfig()` có default key prefix/serialization tùy phiên bản. **Phải chủ động cấu hình serializer, prefix, value schema và TTL theo hợp đồng ứng dụng**, không tùy tiện đưa Java serialization mặc định vào môi trường dùng chung nhiều service/version.
- Một `CacheManager` Caffeine dùng chung builder ở trên cho cả hai cache local với cùng `maximumSize`/TTL; nếu `searchPreviewLocal` cần **`maximumWeight` khác**, hãy cấu hình cache cụ thể hoặc manager/backend riêng, không dùng một builder mơ hồ.
- Hai bean không khiến Spring tự biết method chưa chỉ manager sẽ chọn ai. Cần **một default rõ ràng** hoặc chỉ định tại annotation.

Không copy ví dụ này với kỳ vọng kết nối Redis tự được cấu hình HA; Redis standalone, Sentinel và Cluster có topology/driver khác nhau.

## 6. Nhiều bean CacheManager: chọn default thế nào để tránh mơ hồ?

Khi Spring Cache có **nhiều manager**, một method chỉ viết:

~~~java
@Cacheable("productByIdShared")
public ProductSnapshot product(String tenantId, long productId) {
    return repository.loadProduct(tenantId, productId);
}
~~~

có thể rơi vào tình trạng không xác định được default cache manager/cache resolver hoặc sử dụng manager mặc định không đúng, tùy cách cấu hình ứng dụng và tự cấu hình của framework.

Các lựa chọn rõ ràng:

1. **Chỉ định `cacheManager="sharedCacheManager"`** ngay tại operation phù hợp.
2. Đặt một manager **`@Primary`** làm mặc định khi chính sách cache chung có ý nghĩa; các method ngoại lệ vẫn ghi rõ tên.
3. Cấu hình một **default `CacheResolver`** thông qua `CachingConfigurer` để chọn cache theo rule xác định.
4. Dùng `@CacheConfig(cacheManager="...")` cấp class làm default cho các method cùng nhóm, nhưng cho phép override rõ ở method.

Không nên sửa mơ hồ bằng cách đổi tên `cacheManager` ngẫu nhiên cho “hết lỗi”. Một default sai có thể đưa dữ liệu nhạy độ mới vào Caffeine local thay vì Redis shared, hoặc đưa object lớn vào heap không có weight budget.

### @CacheConfig giúp giảm lặp cho nhóm cố định

~~~java
@Service
@CacheConfig(
    cacheNames = "productByIdShared",
    cacheManager = "sharedCacheManager"
)
public class ProductQueryService {
    @Cacheable(key = "#p0 + ':' + #p1")
    public ProductSnapshot find(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }
}
~~~

`@CacheConfig` cung cấp **default cache name/manager/key generator** trong class; nó không trực tiếp thực hiện GET/PUT/EVICT. Nếu method có cấu hình cụ thể hơn, xem rules precedence của Spring. Không nhầm `@CacheConfig` với `@Caching`: một công cụ chia sẻ cấu hình, một công cụ chứa nhiều operation.

## 7. Tên cache trùng nhau không có nghĩa chia sẻ dữ liệu

Hai manager có thể đều trả một cache tên `productById`:

~~~text
localCacheManager.getCache("productById")
    -> Caffeine map trong heap JVM A

sharedCacheManager.getCache("productById")
    -> Redis keys dưới prefix productById:: (tùy cấu hình)
~~~

**Hai object Cache có thể cùng tên mà giữ hai dataset độc lập.** Nếu method đọc chọn local nhưng method evict chọn shared, eviction thành công trên Redis **không xóa entry Caffeine** đang được method đọc sử dụng.

Khi nhiều backend độc lập, tên khác nhau như `productByIdLocal` và `productByIdShared` thường giúp review dễ hơn. Nếu cố ý dùng tên logic giống nhau để tạo hai tầng, phải xây **một adapter phối hợp hai backend** và có test, không chỉ đặt cùng cache name.

Các câu hỏi cần trả lời trước khi dùng chung tên:

- Reader đang resolve ra manager nào? Writer và invalidator có resolve **cùng manager** không?
- Nếu cache name xuất hiện ở cả hai manager, rule nào chọn đúng cache?
- Cache key có cùng serialization/tenant/version dimensions không?
- Redis được cập nhật nhưng Caffeine L1 có còn hit stale value không?
- Khi một node mới restart, value trong cache local khác node cũ như thế nào?

## 8. CompositeCacheManager không phải bộ nhớ đệm L1 → L2

Spring cung cấp `CompositeCacheManager` để **thử nhiều CacheManager theo thứ tự** khi tìm cache theo tên.

~~~java
@Bean("compositeCacheManager")
public CacheManager compositeCacheManager(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared) {

    return new CompositeCacheManager(local, shared);
}
~~~

Về mặt ý tưởng:

~~~mermaid
flowchart TD
    R["CompositeCacheManager.getCache(name)"] --> A{"Local manager trả Cache object?"}
    A -->|"Có"| L["Chọn local Cache; kết thúc"]
    A -->|"Không"| B{"Redis manager trả Cache object?"}
    B -->|"Có"| S["Chọn Redis Cache"]
    B -->|"Không"| N["Không tìm thấy cache (hoặc fallback nếu bật)"]
~~~

**Đây là lựa chọn Cache object**, không phải thuật toán:

~~~text
GET key ở Caffeine L1
  -> nếu MISS, GET Redis L2
  -> nếu MISS, load DB
  -> populate Redis rồi Caffeine
~~~

Nếu Caffeine manager **tạo cache động cho mọi tên không biết trước**, nó có thể trả Cache object ngay ở bước đầu cho tên `productByIdShared`, khiến Redis manager **không bao giờ được chọn**. Vì vậy, Composite cần manager có **danh sách cache tĩnh rõ** hoặc chính sách riêng, và vẫn không cung cấp multi-tier read-through.

Một `CompositeCacheManager` có thể bật fallback `NoOpCacheManager` khi không tìm thấy tên. Chọn cách đó có chủ ý: typo tên cache có thể biến tính năng cache thành **no-op âm thầm**, khiến QPS nguồn tăng mà không tạo lỗi hiển nhiên.

**Không thể dùng CompositeCacheManager để yêu cầu “evict một key ở cả Caffeine và Redis”** nếu composite chỉ trả Cache object đầu tiên phù hợp.

## 9. CacheResolver giải quyết vấn đề gì hơn cacheManager tại annotation?

`@Cacheable(cacheManager="sharedCacheManager")` cố định **một manager** ngay trong annotation. `CacheResolver` linh hoạt hơn: dựa trên thông tin invocation, nó có thể chọn **một hoặc nhiều đối tượng Cache** từ các manager khác nhau.

Interface cơ bản:

~~~java
public interface CacheResolver {
    Collection<? extends Cache> resolveCaches(
            CacheOperationInvocationContext<?> context);
}
~~~

`CacheOperationInvocationContext` cung cấp thông tin về:

- **Cache operation** hiện tại, trong đó có danh sách `cacheNames`.
- **Target object** và **method** đang được cache interceptor xử lý.
- **Method arguments** của lời gọi, nếu rule định tuyến thật sự cần chúng.

Những thông tin đó có thể hữu ích khi:

- Chọn local/shared backend theo **tên cache logic** và rule thống nhất trên nhiều module.
- Chọn Redis region hoặc shard theo tenant có quy tắc ổn định, có kế hoạch migration.
- Chọn manager theo loại operation nếu phải áp chính sách riêng cho đọc/ghi, **với điều kiện tất cả đường liên quan vẫn tìm đúng bản sao và invalidation**.
- Trả collection `Cache` khi một operation được thiết kế dùng nhiều cache, với semantics cần kiểm chứng.

**Resolver không tự cấp TTL, không serialize object và không chuyển một loạt cache PUT/DEL thành transaction.** Các hành vi đó thuộc Cache implementation/backend và giao thức nghiệp vụ.

## 10. Chọn cấu hình theo độ phức tạp cần thiết

| Yêu cầu | Điểm bắt đầu nên thử | Vì sao |
| --- | --- | --- |
| Chỉ có một backend cache | Một `CacheManager` | Dễ vận hành nhất |
| Một số service dùng local, số khác shared | `@Cacheable(cacheManager=...)` | Tường minh tại nơi dùng |
| Mỗi class dùng một manager mặc định | `@CacheConfig(cacheManager=...)` | Ít lặp, vẫn đọc được |
| Nhiều tên cache chia ra hai manager theo tên | `CompositeCacheManager` với cache names tĩnh **hoặc** resolver có allowlist | Tránh nhầm/dynamic capture |
| Lựa chọn dựa trên method arguments/tenant class | Custom `CacheResolver` | Routing theo invocation |
| Một logical cache cần real Caffeine L1 → Redis L2 | `Cache` adapter đa tầng hoặc service cache-aside | Phải định nghĩa get/put/evict ở cả tier |
| Phối hợp nạp cùng key ở nhiều JVM | Local single-flight + distributed coordination nếu cần | Resolver không phải lock |
| Giao dịch nguồn và cập nhật cache cùng đúng phiên bản | Transaction/outbox/versioned publish | Resolver không tạo distributed atomicity |

**Nguyên tắc giảm độ phức tạp:** không viết custom resolver khi chỉ có hai method với lựa chọn manager cố định. Ngược lại, không copy/paste `cacheManager="..."` hàng trăm nơi nếu policy chọn region đã trở thành hợp đồng trung tâm cần giám sát và kiểm thử.

## 11. CacheResolver với quy tắc định tuyến rõ ràng

Khi nhiều CacheManager cùng tồn tại, resolver cần chọn đúng đối tượng Cache cho mỗi operation; tuyệt đối không coi việc đổi backend là cách tự động sửa tính nhất quán.

Một cách dễ kiểm chứng là dựng `CacheResolver` có **allowlist tên cache**. Khi tên thuộc nhóm local, chọn Caffeine; khi thuộc nhóm shared, chọn Redis; tên lạ phải báo lỗi thay vì tự tạo cache mới.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.interceptor.CacheOperationInvocationContext;
import org.springframework.cache.interceptor.CacheResolver;

public final class NamedRoutingCacheResolver implements CacheResolver {
    private static final Set<String> LOCAL =
            Set.of("featureConfigLocal", "searchPreviewLocal");
    private static final Set<String> SHARED =
            Set.of("productByIdShared", "productBySkuShared");

    private final CacheManager local;
    private final CacheManager shared;

    public NamedRoutingCacheResolver(
            CacheManager local, CacheManager shared) {
        this.local = local;
        this.shared = shared;
    }

    @Override
    public Collection<? extends Cache> resolveCaches(
            CacheOperationInvocationContext<?> context) {
        Collection<String> names =
                context.getOperation().getCacheNames();
        if (names.isEmpty()) {
            throw new IllegalStateException("No cache names specified");
        }

        List<Cache> result = new ArrayList<>(names.size());
        for (String name : names) {
            CacheManager manager;
            if (LOCAL.contains(name)) {
                manager = local;
            } else if (SHARED.contains(name)) {
                manager = shared;
            } else {
                throw new IllegalArgumentException(
                        "Unknown cache name: " + name);
            }

            Cache cache = manager.getCache(name);
            if (cache == null) {
                throw new IllegalStateException(
                        "Cache not configured: " + name);
            }
            result.add(cache);
        }
        return result;
    }
}
~~~

Đăng ký nó bằng hai manager đã khai báo trong cấu hình:

~~~java
@Bean("routingCacheResolver")
public CacheResolver routingCacheResolver(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared) {
    return new NamedRoutingCacheResolver(local, shared);
}
~~~

Đặt method `@Bean` trong một class `@Configuration`. Các import phù hợp là `org.springframework.context.annotation.Bean` và `org.springframework.beans.factory.annotation.Qualifier`.

Resolver này chỉ **trả danh sách Cache objects** cho Spring cache interceptor. Nó không tự GET/PUT/EVICT, không sửa TTL và không gộp các thao tác thành Redis `MULTI/EXEC`. Nếu một cache name không thuộc allowlist hoặc manager không chứa tên đó, nó **fail fast** thay vì âm thầm chuyển sang backend khác.

## 12. Sử dụng resolver trong các annotation của Spring Cache

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"
    )
    public ProductSnapshot find(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }

    @CachePut(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSnapshot forceRefresh(String tenantId, long id) {
        return repository.loadProduct(tenantId, id);
    }

    @CacheEvict(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"
    )
    public void invalidate(String tenantId, long id) {
    }
}
~~~

Ba method trên đều chọn Redis vì resolver gắn tên `productByIdShared` với `sharedCacheManager`. Điều quan trọng là **đường đọc, ghi và xóa phải chọn cùng nơi lưu bản sao**.

- `cacheResolver` là **tên bean CacheResolver**, không phải hostname hoặc tên Redis node.
- `cacheManager` và `cacheResolver` trên **cùng một cache operation là hai lựa chọn loại trừ nhau**; không cấu hình cả hai.
- `@CachePut` vẫn thực thi method, không phải asynchronous refresh.
- `unless` dùng result sau khi method trả về; **resolver không được cung cấp result** để route trước GET.
- `@CacheEvict` mặc định xảy ra sau method hoàn tất bình thường, không tự có nghĩa **sau DB commit** trong mọi cấu hình transaction.
- Lời gọi nội bộ `this.invalidate(...)` của cùng bean có thể bỏ qua Spring cache proxy trong proxy mode thông dụng.

Nếu một method luôn dùng một manager cố định, đặt `cacheManager` trực tiếp vẫn dễ đọc hơn custom resolver.

## 13. Khi nào định tuyến theo method arguments là hợp lý?

`CacheOperationInvocationContext` cung cấp context cho resolver:

~~~java
Method method = context.getMethod();
Object[] args = context.getArgs();
Object target = context.getTarget();
Collection<String> names =
        context.getOperation().getCacheNames();
~~~

Một ứng dụng nhiều tenant có thể dùng hai Redis deployments theo region. Một resolver có thể đọc `tenantId` từ arguments và tra bảng ánh xạ để chọn Redis manager:

~~~text
tenant t7 -> RedisCacheManagerEast
tenant t8 -> RedisCacheManagerWest

@Cacheable(cacheNames="tenantProducts",
           cacheResolver="tenantRegionResolver",
           key="#p0 + ':' + #p1")
getProduct(tenantId, productId)
~~~

Điều này chỉ đúng khi **routing policy là một hợp đồng dữ liệu**:

| Yêu cầu | Cách bảo đảm |
| --- | --- |
| Ổn định | Một tenant luôn tới cùng region trong cùng policy version |
| Đồng nhất giữa app instances | Các JVM cùng biết một routing table/version |
| Có migration | Khi chuyển tenant, giải quyết key ở region cũ/mới và invalidation |
| Hiệu năng | Không gọi HTTP/DB trên mỗi lookup chỉ để chọn backend |
| Cách ly tenant | Cache key vẫn có tenant; backend riêng không thay phân quyền |
| Lỗi rõ ràng | Redis east timeout không tự động route sang west chưa đồng bộ |
| Có số liệu | Đếm route, HIT/MISS và lỗi theo region, tránh label theo user ID |

**Resolver không thay thế Redis Sentinel hay Redis Cluster driver.** Sentinel/Cluster xử lý failover/topology trong phạm vi backend; chuyển request tới một kho cache khác đòi hỏi thiết kế nhất quán, không phải chỉ đổi endpoint.

## 14. Tại sao resolver không nên chọn nơi tra theo #result?

Ví dụ muốn chọn cache cho sản phẩm VIP theo `ProductSnapshot.priority()`. Nếu phải gọi `repository.loadProduct(id)` để biết priority rồi mới biết nên tra cache nào, lợi ích của `@Cacheable` đã mất.

`CacheResolver` xác định tập cache **trước khi cache lookup và trước khi biết result**. `#result` trong `unless` hoặc một số SpEL `key` hậu method của `@CachePut` chỉ phục vụ giai đoạn sau khi đã có kết quả; không làm `CacheResolver` tự có quyền dựa trên result.

Chọn đúng công cụ:

1. Định tuyến theo cache name, argument, vùng hoặc tenant tier có sẵn trước method.
2. Nếu hai nhóm dữ liệu thực sự khác chính sách, tách method và cache name.
3. Nếu chỉ muốn bỏ qua việc cache một result sau khi tải, dùng `unless`.
4. Nếu metadata route đổi theo thời gian, cần policy version và chuyển đổi có kiểm soát.
5. Dữ liệu nhạy đúng đắn có thể phải **bypass cache**, không phải route tới cache được gọi là “fresh”.

## 15. Trả nhiều Cache không tạo transaction hay cache L1 → L2

Custom resolver có thể trả hai object:

~~~text
Cache(productByIdLocal, backend=Caffeine)
Cache(productByIdShared, backend=Redis)
~~~

Nhưng **một collection Cache không tự là một cache nhiều tầng**:

- Spring interceptor xử lý cache operations theo hợp đồng framework/provider; không tạo transaction nguyên tử giữa hai CacheManager.
- Caffeine có thể giữ v7, Redis giữ v8; đổi nơi tra có thể làm dữ liệu quan sát thay đổi mà không có write nghiệp vụ mới.
- Một `@CachePut` có thể ghi Caffeine thành công nhưng Redis timeout; không có rollback xuyên hai backend.
- Một `@CacheEvict` tại JVM A không tự xóa Caffeine cùng tên ở JVM B.
- `@Cacheable(sync=true)` có các hạn chế: thường yêu cầu chỉ một cache, không phối hợp đồng thời với nhiều cache operations và không bảo đảm single-flight phân tán.
- Thứ tự collection không phải hợp đồng HA hoặc cơ chế “nếu Redis lỗi thì tự dùng local”.

Nếu yêu cầu thật sự là **GET L1 → MISS GET L2 → MISS load source → ghi L2 và L1**, hãy triển khai một `Cache` adapter đa tầng hoặc cache-aside service được test. Adapter phải xử lý TTL, version, invalidation, lỗi nguồn và late loader. `CompositeCacheManager` cũng không tự cung cấp thuật toán này.

## 16. Phân biệt @Caching, @CacheConfig và CacheResolver

Các tên tương tự nhưng phạm vi khác nhau:

| Công cụ | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| `@Caching` | Một method cần **nhiều thao tác cache** nào? | Evict by ID và by SKU |
| `@CacheConfig` | Default cache name/manager/generator của **class**? | ProductQueryService dùng shared |
| `CacheResolver` | **Cache objects nào** được chọn cho **operation/invocation**? | Chọn Redis theo cache name/tenant |
| `KeyGenerator` hoặc SpEL `key` | Entry **nào** trong cache đã chọn? | tenantId + productId |
| `CacheManager` | Lấy cache logic theo tên? | CaffeineCacheManager, RedisCacheManager |

Ví dụ khi một lệnh phải xóa hai view:

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productByIdShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p1"),
    @CacheEvict(
        cacheNames = "productBySkuShared",
        cacheResolver = "routingCacheResolver",
        key = "#p0 + ':' + #p2")
})
public void invalidate(
        String tenantId, long productId, String sku) {
}
~~~

`@Caching` nhóm **hai cache operations**; mỗi operation dùng resolver để chọn Redis cache đúng tên, sau đó sinh key riêng. Hai DEL không thành Redis `MULTI/EXEC`, pipeline hoặc all-or-nothing transaction chỉ vì xuất hiện cùng annotation container.

Nếu hai view có key khác nhau, đặt `@CacheEvict(cacheNames={"a","b"}, key="...")` với một biểu thức key duy nhất có thể xóa sai. Lựa chọn grouping phải bắt đầu từ **hợp đồng key**, không chỉ số annotation.

## 17. Chọn default bằng CachingConfigurer

Khi phần lớn code muốn dùng resolver thống nhất, có thể định nghĩa **default CacheResolver**:

~~~java
@Configuration
public class DefaultCachingPolicy implements CachingConfigurer {
    private final CacheResolver resolver;

    public DefaultCachingPolicy(
            @Qualifier("routingCacheResolver") CacheResolver resolver) {
        this.resolver = resolver;
    }

    @Override
    public CacheResolver cacheResolver() {
        return resolver;
    }
}
~~~

Giả sử `@EnableCaching` đã được bật ở một `@Configuration` khác. `CachingConfigurer` cung cấp các hook xác định default cache manager/resolver, key generator và error handler theo API Spring; method ở trên chỉ chọn resolver. Operation không khai báo lựa chọn cụ thể sẽ dùng default:

~~~java
@Cacheable(
    cacheNames = "productByIdShared",
    key = "#p0 + ':' + #p1"
)
public ProductSnapshot find(String tenantId, long id) {
    return repository.loadProduct(tenantId, id);
}
~~~

Lựa chọn tại annotation như `cacheManager` hoặc `cacheResolver` tường minh có thể override default. Tránh cấu hình nhiều `CachingConfigurer` chồng chéo làm default mơ hồ; đặt policy ở một cấu hình trung tâm được review.

**Cách dùng thực tế:** nếu có nhiều manager nhưng chỉ một default `@Primary`, hãy kiểm tra rõ manager được chọn trong ứng dụng đang chạy, không dựa vào tên bean ngẫu nhiên. Trong integration test, nên xác minh chính xác backend nhận GET/PUT/EVICT.

## 18. Caffeine và Redis có TTL, eviction, serialization riêng

`CacheResolver` chọn cache nhưng **không đặt lại TTL** cho từng entry. TTL/capacity được quyết định bởi backend:

| Thuộc tính | Caffeine trong JVM | Redis dùng chung |
| --- | --- | --- |
| Bộ nhớ | Heap JVM, theo từng replica | Redis data node, qua mạng |
| TTL | `expireAfterWrite`, `expireAfterAccess` | Redis expiration, entry TTL |
| Capacity | `maximumSize`, `maximumWeight` + weigher | `maxmemory`, eviction policy |
| Chi phí HIT | Rất thấp, không đi qua mạng | Network, deserialize, Redis server work |
| Độ mới | Mỗi JVM có bản sao/TTL khác nhau | Chung keyspace nhưng có replication/failover lag |
| Invalidation | `invalidate` trong mỗi JVM | `DEL`/cache evict ở Redis |
| Serialization | Có thể giữ Java object trực tiếp | Key/value serializer phải tương thích |
| Khi node lỗi | L1 của node mất theo process | Redis timeout/failover có thể gây miss burst |

`maximumWeight(64 MiB)` của Caffeine không bảo đảm Java heap dùng đúng 64 MiB; weight do ứng dụng tự định nghĩa và không tự được cân lại khi mutate value. Redis `maxmemory` cũng không dùng chung weight với JVM.

Một `@Cacheable` route sang Redis thay vì Caffeine có thể làm giảm heap nhưng tăng Redis QPS và latency. Chọn backend cần đo **p95/p99, hit rate, source QPS, GC, Redis memory và network**, không chỉ chạy được annotation.

## 19. Key/serializer và dữ liệu cũ khi chuyển CacheManager

Cùng một cache name không bảo đảm các backend dùng cùng **key schema**, **serializer** hoặc **value version**. Ví dụ:

~~~text
cacheName: productByIdShared
Spring key SpEL: tenant:t7:id:42
Redis physical key: productByIdShared::tenant:t7:id:42
value: serialized ProductSnapshot v3
~~~

Redis physical prefix là chi tiết từ `RedisCacheConfiguration`, không nhất thiết là key mà SpEL đã tạo. Caffeine có thể dùng trực tiếp Java `String` và giữ reference tới object. Khi refactor resolver, kiểm tra:

- READ/PUT/EVICT có **resolve cùng manager** và dùng cùng key không?
- Key có đủ schema version, tenantId, productId, locale, permission dimension nếu cần?
- Redis serializer tương thích giữa các app version không? Có làm nhầm type hoặc tạo value không đọc được?
- Caffeine có đang giữ mutable value rồi bị thay đổi tại chỗ không?
- NOT_FOUND có được phân biệt với MISS, lỗi backend và thiếu quyền không?
- Nếu loader cũ chạy trước một transaction, có thể PUT version cũ sau invalidation không?

Một hợp đồng tham khảo:

~~~yaml
# Mô tả thiết kế, không phải cấu hình Spring Boot chạy trực tiếp.
cacheName: productByIdShared
backendRoute: sharedCacheManager
keyDimensions: [schemaVersion, tenantId, productId, locale]
value: immutable-snapshot-with-source-version
serializer: versioned-compatible-format
ttl: based-on-freshness-budget
invalidation: after-source-commit
staleLoader: version-aware-conditional-publish
~~~

Không ghi raw token, password hoặc thông tin nhạy cảm vào key/log. Resolver chọn đúng chỗ lưu không thay thế kiểm tra authorization khi trả dữ liệu.

## 20. @Transactional và @CacheEvict: lựa chọn manager không tạo after-commit

Một method thường được viết:

~~~java
@Transactional
@CacheEvict(
    cacheNames = "productByIdShared",
    cacheResolver = "routingCacheResolver",
    key = "#p0 + ':' + #p1"
)
public void rename(String tenantId, long id, String name) {
    repository.rename(tenantId, id, name);
}
~~~

`@CacheEvict` mặc định chạy sau khi **method body** hoàn tất bình thường, nhưng không thể suy ra Redis eviction luôn chạy **sau database commit**. Thứ tự AOP advice, transaction manager và transaction-aware cache configuration ảnh hưởng thời điểm thực tế.

~~~mermaid
sequenceDiagram
    participant A as Writer / transaction
    participant DB as Database
    participant R as Redis
    participant B as Reader
    A->>DB: UPDATE product=v8, chưa commit
    A->>R: DEL K quá sớm
    B->>R: GET K -> MISS
    B->>DB: SELECT K -> v7
    DB-->>B: v7
    B->>R: SET K=v7
    A->>DB: COMMIT v8
    Note over R: Cache giữ v7 sau commit
~~~

Thiết kế cần **invalidation sau commit**. Một cách là publish event trong transaction và nhận tại `@TransactionalEventListener(phase=AFTER_COMMIT)`. Nhưng event chỉ nằm trong memory có thể mất khi process crash sau DB commit; với yêu cầu bền vững cần **transactional outbox**, retry idempotent và reconciliation.

`TransactionAwareCacheManagerProxy` hoặc cấu hình cache manager hỗ trợ transaction awareness có thể trì hoãn một số put/evict/clear tới sau commit, nhưng **không biến DB và Redis/Caffeine thành một atomic distributed transaction**. Nếu DB commit rồi Redis evict thất bại, dữ liệu cũ có thể còn và phải được xử lý riêng.

## 21. Loader đến muộn: đúng backend nhưng sai source version

Một race điển hình:

~~~text
T0: JVM A Redis GET K -> MISS; SELECT nguồn.
T1: A nhận snapshot version 7, pause trước Redis SET.
T2: JVM B commit source version 8.
T3: B evict Redis K và invalidation Caffeine L1.
T4: A tiếp tục Redis SET K=version 7.
T5: JVM C GET Redis K -> HIT v7.
~~~

Đây là **stale resurrection**: loader cũ publish giá trị đã lỗi thời sau invalidation. Cấu hình nhiều CacheManager, `CacheResolver` định tuyến đúng hoặc `@Cacheable(sync=true)` **không tự chặn** race này.

Nếu nghiệp vụ chỉ yêu cầu eventual consistency, có thể chấp nhận giới hạn độ cũ bằng TTL/invalidation và đo stale window. Nếu cần tính đúng đắn mạnh hơn:

1. Dùng source version và **conditional publish** so sánh phiên bản nguyên tử tại nơi nhận kết quả.
2. Với warm-up dataset lớn, dùng generation staging và active pointer có version tăng.
3. Bảo vệ thao tác quyết định tại database/service có thẩm quyền.
4. Xét read replica lag và Redis failover: primary mới có thể thiếu write đã ACK.
5. Đặt fallback/retry có backoff, không để worker v7 ghi đè v8 vì timeout.

**Thêm field `version` vào value chưa đủ** nếu đường ghi/đọc không thật sự kiểm tra phiên bản ở ranh giới phù hợp.

## 22. Cache stampede và giới hạn của sync=true khi chọn backend

Giả sử 200 request cùng đọc một hot key ngay sau khi TTL hết hạn. Nếu mỗi request tra Caffeine L1 của một trong tám JVM, chúng có thể đồng thời MISS, khiến cùng một sản phẩm được nạp từ Redis L2 hoặc database nhiều lần.

~~~mermaid
flowchart TD
    U["200 request cùng key K"] --> A{"L1 HIT?"}
    A -->|"HIT"| R["Trả nhanh từ Caffeine"]
    A -->|"MISS"| C["Single-flight theo key trong từng JVM"]
    C --> S["Redis shared L2"]
    S -->|"MISS"| D["Nguồn có giới hạn QPS"]
    D --> P["Cache-fill với TTL/version"]
~~~

`@Cacheable(sync=true)` yêu cầu provider hỗ trợ đồng bộ nạp theo key. Với Caffeine, nó có thể gom những caller cùng MISS trong một cache instance. Nhưng:

- Tám JVM vẫn có tám đối tượng Caffeine khác nhau; mỗi JVM có thể tự load K.
- Với Redis provider, phải kiểm tra semantics thực tế theo version, không coi `sync=true` là distributed lease/fencing tuyệt đối.
- Khi resolver trả nhiều Cache objects, `sync=true` có giới hạn của Spring (thường chỉ dùng với **một cache**).
- Nếu resolver định tuyến cùng key qua hai backend khác nhau vì rule không ổn định, sẽ có **hai nhóm loader**.
- Capacity quá nhỏ gây eviction liên tục: single-flight giảm nạp trùng nhưng không giải quyết thiếu dung lượng.

Bảo vệ nguồn bằng TTL jitter cho nhiều key, local single-flight, rate limiter, bounded concurrency và distributed coordination **khi đo được** cần thiết. Với dữ liệu chốt giá, giữ hàng và quyền bị thu hồi, kiểm tra nguồn có thẩm quyền vẫn quan trọng hơn việc giảm miss.

## 23. CacheErrorHandler và lỗi từng backend

Khi resolver chọn Redis, có ít nhất ba kết quả cần phân biệt:

~~~text
CACHE_HIT(value)           -> có bản sao; áp policy freshness
CACHE_MISS                 -> có thể load nguồn rồi populate
CACHE_FAILURE/TIMEOUT      -> backend lỗi; không đồng nghĩa NOT_FOUND
~~~

Trong Spring Cache, `CacheErrorHandler` có thể xử lý lỗi get/put/evict/clear theo cấu hình và provider. Nhưng nó **không phải nơi tự động thay manager** trừ khi đã thiết kế rõ một fallback nhất quán.

| Tình huống | Phương án nên cân nhắc | Sai lầm cần tránh |
| --- | --- | --- |
| Redis GET timeout | Circuit breaker, bounded fallback nguồn | Biến timeout thành NOT_FOUND |
| Redis SET không rõ đã thành công | Idempotent/versioned retry hoặc reconcile | Retry snapshot v7 đè v8 |
| Redis DEL/evict thất bại | Outbox retry, metric invalidation lag | Tuyên bố cache đã nhất quán |
| Redis failover trả READONLY | Driver Sentinel/Cluster-aware reconnect, giới hạn retry | Dùng endpoint primary cũ mãi |
| Caffeine heap/GC cao | Giảm `maximumSize` hoặc weighted admission | Chuyển mọi thứ sang heap L1 |
| Unknown cache name | Resolver fail fast, config test | No-op silently tăng DB QPS |
| Routing mismatch giữa JVM | Dừng/repair rollout, cùng policy version | Tự route sang nơi có dữ liệu cũ |

**Không để cache outage biến thành source outage**. Nếu Redis tạm unavailable, hàng trăm caller miss cần giới hạn DB QPS; không chỉ “catch exception rồi gọi DB” ở mọi request. Nếu cache là thành phần bắt buộc cho một endpoint, việc trả lỗi có kiểm soát có thể đúng hơn fake cache MISS.

## 24. Redis L2 và Caffeine L1 cần một giao thức invalidation riêng

Khi ứng dụng đa instance dùng hai tầng, một update từ JVM A có thể làm Redis L2 bị xóa, nhưng JVM B vẫn HIT Caffeine L1 cũ:

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Source
    participant R as Redis L2
    participant L as Caffeine L1 của B
    W->>DB: COMMIT product v8
    W->>R: DEL K
    W-->>L: Event invalidate (có thể trễ/mất)
    L->>L: Nếu chưa invalidate, GET vẫn HIT v7
~~~

Các lựa chọn để giữ độ mới:

1. **TTL L1 ngắn** là cơ chế hội tụ dự phòng khi ứng dụng cho phép stale ngắn.
2. **Invalidation fanout sau commit** tới các JVM giữ local key; nếu event không bền, cần cơ chế đối soát/lifecycle.
3. **Source version/generation** nếu không thể cho stale loader tạo lại bản cũ.
4. **Read-your-writes** với minimum version hoặc source-authoritative read cho người vừa cập nhật.
5. **Bỏ L1** với dữ liệu nhạy độ mới mà chi phí đồng bộ vượt lợi ích latency.
6. Khi Redis failover, xem xét **replication lag và mất ghi**; cache hit không chứng minh source đúng.

`CompositeCacheManager`, `@Caching`, `@CacheConfig` và `CacheResolver` không có chức năng tự phát invalidation event giữa nhiều JVM. Chúng là những công cụ khác nhau của Spring, cần được kết nối với một giao thức nhất quán được thiết kế rõ.

## 25. Đo hiệu năng và chi phí của chính sách định tuyến

Việc có thêm CacheResolver có thể làm code gọn hơn, nhưng chỉ có ý nghĩa nếu kết quả vận hành tốt hơn. Cần đo theo từng manager/cache group, không lấy một hit rate tổng che mất những đường đọc khác nhau.

| Metric | Phân đoạn nên dùng | Ý nghĩa |
| --- | --- | --- |
| L1 HIT/MISS | Cache name, JVM, endpoint | Có giảm Redis round trip nhờ Caffeine? |
| Redis HIT/MISS | Cache name, node/region | Có giảm source QPS thật không? |
| Route count | Resolver policy version, local/shared/region | Có đi đúng backend dự kiến? |
| Unknown route/error | Cache name/type lỗi đã được kiểm soát | Có typo hoặc chưa khai báo cache? |
| Cache put/evict failure | Provider và operation | Có partial invalidation? |
| Source QPS | Loại query và endpoint | Cache miss có gây tải nguồn quá mức? |
| Caffeine heap/GC/eviction | JVM/CacheManager | L1 có ăn quá nhiều heap? |
| Redis p95/p99, memory | Redis topology | Shared cache có thành bottleneck? |
| Invalidation lag | Source commit → hết stale | Cửa sổ kết quả cũ bao lâu? |
| Version mismatch | Read by ID/SKU/L1/L2 | Các biểu diễn có hội tụ cùng version? |
| API p95/p99 và 5xx | Endpoint và rollout version | Người dùng được lợi hay chịu lỗi? |

Một mô hình tải để tính nhanh: \(\lambda\) là request/s, \(h_1\) là hit rate Caffeine trên toàn traffic, \(h_2\) là hit rate Redis **có điều kiện trên tập L1 MISS**.

\[
Q_{\mathrm{Redis}}\approx\lambda(1-h_1),\qquad
Q_{\mathrm{DB}}\approx\lambda(1-h_1)(1-h_2).
\]

Giả sử **10.000 request/s**, \(h_1=80\%\), \(h_2=90\%\): xấp xỉ **2.000 Redis lookups/s** và **200 source lookups/s** trong mô hình đơn giản, bỏ qua retry, prefetch, negative cache và coalescing.

Nếu route nhầm một cache hot từ local sang shared, Redis GET QPS có thể tăng mạnh; nếu chuyển nhầm từ shared sang local, Redis QPS giảm nhưng **độ mới giữa các JVM** có thể xấu đi. Phải đánh giá cả latency **và** stale-read.

**Tránh metric label theo từng product ID, user ID, token hay tenant ID tùy ý**, vì cardinality cao và nguy cơ lộ thông tin. Dùng cache name, backend class, region, policy version, nhóm request/tenant class.

## 26. Bộ kiểm thử dành riêng cho nhiều CacheManager và CacheResolver

### A. Định tuyến tĩnh đúng manager

1. Tạo `localCacheManager` và `sharedCacheManager` độc lập trong integration test.
2. Gọi method `@Cacheable(cacheManager="localCacheManager")`; xác minh local nhận GET/PUT, Redis không bị gọi.
3. Gọi method shared; xác minh Redis nhận thao tác phù hợp.
4. Kiểm tra cache name chưa khai báo bị từ chối, không tự sinh cache ngoài ý định.

### B. Kiểm thử resolver theo allowlist

1. Dùng fake CacheManager/Cache để ghi lại cache names được resolve.
2. Gọi `resolveCaches` với cache local, shared và unknown.
3. Xác minh đúng manager được hỏi; unknown tạo lỗi rõ.
4. Khi một manager trả `null` cho tên cache không tồn tại, resolver phải fail fast.
5. Đo resolver không thực hiện network hay repository lookup ở hot path.

### C. Đọc và evict phải đến cùng nơi lưu

1. Nạp product v7 qua `@Cacheable(cacheResolver=...)` vào Redis.
2. Cho method invalidation dùng cùng resolver, cùng key contract.
3. Xác minh GET sau đó MISS và source trả version mới.
4. Thay invalidator route nhầm sang Caffeine, xác minh stale entry ở Redis còn để chứng minh nguy cơ.
5. Dùng cả key tenant khác để chắc chắn không xóa nhầm.

### D. CompositeCacheManager và tên trùng nhau

1. Cấu hình Caffeine manager có cache names động và Redis manager có `productByIdShared`.
2. Đặt Caffeine trước trong Composite; kiểm tra manager nào trả object Cache.
3. Thử Caffeine có tên tĩnh đúng nhóm, xác minh lựa chọn thay đổi.
4. Không chỉ assert `getCache(name) != null`; kiểm tra **backend thực nhận GET/PUT/EVICT**.

### E. Transaction commit/rollback và late loader

1. Warm cache v7, chạy transaction update rồi rollback.
2. Nếu policy là after-commit, xác minh không có invalidation vì rollback.
3. Commit thành công và quan sát invalidation thật sự đến Redis/L1.
4. Cho loader A giữ v7, pause trước PUT; writer commit v8 và evict; thả A.
5. Kiểm tra version/generation chặn stale resurrection nếu hợp đồng yêu cầu.

### F. Nhiều JVM, định tuyến theo tenant và thay đổi policy

1. Dựng hai Spring Boot JVM với cùng routing table version.
2. Kiểm tra tenant t7 ở cả hai JVM dùng cùng Redis region.
3. Đổi mapping chỉ trên một JVM, quan sát cache hit/miss và stale read lệch.
4. Triển khai version/migration plan, kiểm tra dual invalidation hoặc namespace switching.
5. Thử Redis region outage, xác minh không tự đọc một vùng khác chưa đồng bộ.

### G. Redis outage và source amplification

1. Warm Caffeine/Redis rồi mô phỏng Redis timeout có kiểm soát.
2. Cho nhiều request cùng cache MISS; đo DB QPS và connection pool.
3. Đặt rate limit/circuit breaker và retry budget rồi so p95/p99, 5xx.
4. Phân biệt CACHE_FAILURE với MISS và NOT_FOUND.
5. Kiểm tra `CacheErrorHandler` không nuốt lỗi eviction quan trọng mà thiếu telemetry.

### H. Self-invocation và lựa chọn mặc định

1. Gọi method `@Cacheable` qua Spring proxy, xác minh cache HIT.
2. Gọi trực tiếp `this.method()` từ cùng bean, quan sát advice có thể bị bỏ qua.
3. Cấu hình hai CacheManager nhưng không chọn default; kiểm tra hành vi và cấu hình rõ ràng.
4. Bật `CachingConfigurer`, kiểm tra operation không override dùng resolver dự kiến.

**Mỗi test phải chứng minh ba lớp:** tên cache và backend được chọn đúng, entry đúng và được xóa đúng, và hệ thống vẫn đáp ứng SLO/consistency khi có đồng thời hoặc lỗi. Một unit test chỉ trả `Cache` đúng object chưa đủ cho triển khai nhiều replica.

## 27. Case study: catalog nhiều replica dùng Caffeine và Redis

Một nền tảng bán hàng có **8 Spring Boot replicas**, Redis shared cache và database sản phẩm. Các endpoint:

~~~text
GET /features/region/vi-VN       -> featureConfigLocal (Caffeine)
GET /products/id/42              -> productByIdShared (Redis)
GET /products/sku/P-42           -> productBySkuShared (Redis)
POST /products/42/change-sku     -> transaction nguồn, rồi invalidate
~~~

Khi một sản phẩm đổi từ SKU `P-42` sang `P-42-B`, hai cached views theo ID và SKU phải hội tụ về source version mới. Nếu còn danh sách theo category/locale, chúng cũng phải có kế hoạch invalidation riêng.

**Thiết kế lựa chọn backend:**

1. Định nghĩa `localCacheManager` cho `featureConfigLocal`, TTL và capacity theo từng JVM; không dùng local config cho quyết định quyền nhạy cảm.
2. Định nghĩa `sharedCacheManager` cho `productByIdShared` và `productBySkuShared` với Redis serializer/prefix/TTL nhất quán.
3. Dùng `NamedRoutingCacheResolver` có allowlist; cùng cache name được route giống nhau cho `@Cacheable`, `@CachePut` và `@CacheEvict`.
4. Trên command, đọc cả **oldSku** lẫn **newSku** trong transaction source và tạo event có sourceVersion sau commit.
5. Consumer nhận sự kiện after-commit/outbox và gọi bean `@Caching(evict=...)` qua proxy, xóa key theo ID, SKU cũ và SKU mới.
6. Những Caffeine L1 khác được invalidated nếu có giữ sản phẩm, hoặc chọn không đưa sản phẩm vào L1 để giảm bài toán nhất quán.
7. Khi loader cũ đọc v7 rồi PUT sau commit v8, cơ chế version-aware publish hoặc source-authoritative read phải bảo vệ theo freshness contract.
8. Kiểm thử 8 JVM cùng GET, Redis failover, rollback DB, late loader, duplicate event và cache key theo tenant.
9. Quan sát cache hit rate, Redis GET/DEL QPS, source QPS, API p99 và chênh lệch version của ID/SKU.
10. Nếu một region Redis quá tải, sửa capacity/routing/migration có kiểm soát; không tự “trượt” sang Caffeine và gọi đó là HA.

Một record event minh họa:

~~~java
public record ProductSkuChanged(
        String tenantId,
        long productId,
        String oldSku,
        String newSku,
        long sourceVersion) {}
~~~

Một bean invalidation với **cùng resolver**:

~~~java
@Service
public class ProductCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(
            cacheNames = "productByIdShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.productId()"),
        @CacheEvict(
            cacheNames = "productBySkuShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.oldSku()"),
        @CacheEvict(
            cacheNames = "productBySkuShared",
            cacheResolver = "routingCacheResolver",
            key = "#p0.tenantId() + ':' + #p0.newSku()")
    })
    public void invalidate(ProductSkuChanged event) {
    }
}
~~~

Mẫu code **không bảo đảm consumer đã chạy sau commit, không tự lưu bền event và không giao dịch nguyên tử giữa các DEL**. Phần nghiệp vụ cần triển khai outbox/event delivery, retry có giới hạn, version guard và các cache derived ngoài ba key minh họa.

Nếu chỉ dùng `@CacheEvict` với resolver trên ID mà quên SKU cũ, người dùng có thể đọc bản v7 qua URL SKU cũ dù đường ID trả v8. Đây là lỗi mô hình phụ thuộc cache, **không phải lỗi chính sách định tuyến của Spring**.

## 28. Checklist thiết kế trước khi phát hành

~~~yaml
# Hợp đồng kiến trúc minh họa, không phải cấu hình có thể chạy trực tiếp.
service: DATA_CACHING
framework: spring-cache
managers:
  localCacheManager:
    backend: caffeine-per-jvm
    cacheNames: [featureConfigLocal, searchPreviewLocal]
    capacity: bounded
    ttl: freshness-and-cost-budget
  sharedCacheManager:
    backend: redis
    cacheNames: [productByIdShared, productBySkuShared]
    serialization: explicitly-versioned
    ttl: explicitly-configured
resolver:
  beanName: routingCacheResolver
  inputs: cacheNames-and-stable-arguments
  policy: allowlist-with-fail-fast
  unknownCache: error
  tenantRoute: versioned-if-sharded
cacheKey:
  dimensions: [schemaVersion, tenantId, entityId, locale]
  readPutEvictAgreement: required
consistency:
  sourceOfTruth: database
  invalidation: after-source-commit
  events: durable-when-required
  lateLoader: conditional-publish-when-required
  multiJVM: explicit-l1-invalidation-policy
resilience:
  cacheFailure: distinct-from-cacheMiss
  fallback: bounded-by-source-budget
  stampede: local-coalescing-and-conditional-distributed-coordination
observe:
  - per-backend-hit-miss
  - resolver-routing
  - source-qps
  - redis-latency-and-errors
  - jvm-heap-and-gc
  - invalidation-lag
  - source-version-mismatch
  - api-p95-p99
~~~

**Kiểm tra trước deploy:**

1. Có bao nhiêu `CacheManager` beans và manager **default** là gì?
2. Method nào route bằng `cacheManager`, method nào bằng `cacheResolver`? Có khai báo cả hai trên cùng annotation không?
3. `CacheResolver` có trả đúng Cache object và báo lỗi cache name lạ không?
4. Nếu dùng `CompositeCacheManager`, manager có tự tạo tên cache động và bắt nhầm request không?
5. Đường READ, PUT, EVICT dùng cùng manager/key/version/serializer cho một data contract chưa?
6. Cache local ở bao nhiêu JVM? Có nhân ngân sách heap theo số replica và invalidation đa instance không?
7. Cache shared có TTL, maxmemory, replica lag, failover và policy lỗi rõ không?
8. Nếu tenant đổi region, đã có migration/dual invalidation/generation chưa?
9. `@Transactional` có thực sự giữ invalidation sau commit hay cần outbox?
10. Loader cũ có thể PUT v7 sau khi writer commit v8 không? Nếu có, cửa sổ stale có được chấp nhận không?
11. `@Cacheable(sync=true)` có dùng đúng số cache/provider và có bị hiểu nhầm thành distributed lock không?
12. Khi Redis lỗi, có rate limiter bảo vệ DB và phân biệt cache miss với timeout không?
13. Cache key có phân tách tenant/locale/quyền và value có immutable/serializer phù hợp không?
14. Đã kiểm thử nhiều JVM, rollback, late loader, failover và ghi/xóa một phần chưa?
15. Đã đo p99, hit rate, source QPS, memory, GC, invalidation lag và dữ liệu cũ trước/sau thay đổi chưa?

## 29. Câu hỏi tự kiểm tra

1. Tại sao một ứng dụng Spring Boot có thể cần nhiều CacheManager?
2. `CacheManager` khác `CacheResolver` về trách nhiệm và thời điểm sử dụng ra sao?
3. Khi nào `@Cacheable(cacheManager="localCacheManager")` tốt hơn custom CacheResolver?
4. Hai manager cùng có cache name `productById` có dùng chung giá trị không?
5. `CompositeCacheManager` làm gì khi manager đầu tiên trả Cache object? Nó có tự gọi Redis khi Caffeine MISS không?
6. Vì sao manager tạo tên cache động ở vị trí đầu Composite có thể chặn manager phía sau?
7. `@CacheConfig`, `@Caching` và CacheResolver khác nhau thế nào?
8. Khi định nghĩa một custom CacheResolver, phương thức nào phải implement và nhận context gì?
9. Vì sao resolver phải reject unknown cache name thay vì tự tạo một Caffeine cache khác?
10. Có thể đặt `cacheManager` và `cacheResolver` đồng thời trên một `@Cacheable` không?
11. Resolver có nên chọn Redis/Caffeine dựa trên `#result` của chính method `@Cacheable` không? Vì sao?
12. Khi một tenant đổi region cache, cần làm gì để không chia dữ liệu của tenant ra hai backend lệch nhau?
13. Trả hai Cache objects từ resolver có bảo đảm atomic put/evict hoặc L1→L2 không?
14. Nếu Redis DEL thành công nhưng JVM B vẫn HIT Caffeine, vấn đề thuộc ranh giới nào?
15. Vì sao `@CacheEvict` sau method không đồng nghĩa sau database commit?
16. Event `AFTER_COMMIT` và transactional outbox khác nhau về độ tin cậy khi process crash thế nào?
17. Nếu loader đọc v7 rồi PUT sau khi commit v8, CacheResolver có chặn được không?
18. `sync=true` có bảo đảm một lần load trên tám JVM không?
19. Redis GET timeout khác cache MISS và NOT_FOUND ở điểm nào?
20. Với \(\lambda=10{,}000\), L1 HIT 80%, Redis HIT 90% trên L1 MISS, ước lượng Redis GET và source QPS?
21. Tại sao đổi routing từ Caffeine sang Redis có thể làm p99 tăng dù memory JVM giảm?
22. Hãy đề xuất bài test đảm bảo read và invalidation cùng resolve ra đúng backend.

## 30. Kết luận: lựa chọn backend minh bạch và nhất quán

**Nhiều `CacheManager`** giúp ứng dụng Spring phân tách bộ nhớ cache local, cache chia sẻ và các chính sách TTL, eviction, serializer, tài nguyên khác nhau. **`CacheResolver`** là cách xác định tập Cache objects cho cache operation dựa trên tên cache, method và arguments, nhất là khi cần áp dụng một quy tắc định tuyến thống nhất.

Tuy nhiên, **chọn đúng cache không đồng nghĩa dữ liệu đúng ở mọi thời điểm**: `CompositeCacheManager` không tự tạo L1→L2; resolver không có giao dịch đa manager; `@Cacheable`, `@CachePut`, `@CacheEvict` còn chịu ảnh hưởng của Spring proxy, transaction boundary, cache key và provider. Các vấn đề **stale loader, replication lag, cache stampede và invalidation đa JVM** phải được giải quyết theo hợp đồng dữ liệu.

Trong **DATA_CACHING**, hãy ưu tiên lựa chọn đơn giản khi cố định, dùng resolver khi policy phức tạp thật sự, fail fast với route sai, và đo **p95/p99, hit/miss, nguồn QPS, heap/GC, Redis latency và độ cũ**. Đối với quyết định nghiệp vụ quan trọng, nguồn có thẩm quyền vẫn là nơi giữ bất biến.

**Thiết kế nhiều CacheManager thành công không chỉ là method trỏ đúng bean: đó là tất cả đường đọc, ghi và xóa cùng tuân theo một hợp đồng routing, độ mới và phục hồi được chứng minh bằng kiểm thử cùng số liệu vận hành.**
