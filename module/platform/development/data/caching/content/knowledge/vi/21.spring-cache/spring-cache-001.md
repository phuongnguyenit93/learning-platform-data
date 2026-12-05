# Vai trò lớp trừu tượng Spring Cache và thư viện cung cấp cache

Một ứng dụng Spring Boot có thể ghi vài dòng `@Cacheable` và giảm đáng kể số lần truy vấn database. Tuy nhiên, annotation đó **không phải một bộ nhớ cache tự vận hành**. Nó là một phần của **lớp trừu tượng Spring Cache**: Spring nhận biết lời gọi phương thức, tìm khóa, tìm cache và quyết định có cần gọi phương thức hay không. Dữ liệu thực tế được lưu trong bộ nhớ JVM, Redis hoặc một hệ thống khác **nhờ thư viện/công nghệ cung cấp cache**.

Phân biệt hai vai trò này giúp tránh nhiều lỗi phổ biến: bật `@Cacheable` rồi tưởng dữ liệu tự hết hạn; chọn Redis nhưng nghĩ Spring bảo đảm dữ liệu mới nhất sau transaction; dùng hai `CacheManager` rồi tưởng đã có cache L1/L2; hoặc đặt kiểm tra quyền trong thân phương thức và vô tình bỏ qua nó khi cache hit.

Bài thuộc chương **Spring Cache** của module **DATA_CACHING**. Mục tiêu module là thiết kế cache để giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán bằng **Caffeine, Redis, Spring Cache**, rồi đo hiệu quả vận hành. Trong bài này, trọng tâm là **hợp đồng và ranh giới trách nhiệm của Spring Cache**, không phải cấu hình riêng một provider mà bỏ qua toàn bộ ngữ nghĩa nghiệp vụ.

## 1. Câu hỏi nền tảng: Spring Cache có lưu dữ liệu không?

**Spring Cache** là một abstraction trong Spring Framework với các giao diện như `Cache` và `CacheManager` cùng cơ chế annotation-based caching. Nó định nghĩa *ứng dụng tương tác với cache như thế nào*.

**Provider/thư viện cache** thực thi *dữ liệu nằm ở đâu, được quản lý dung lượng ra sao, khi nào hết hạn, có truy cập qua mạng hay không*.

```mermaid
flowchart TD
    HTTP[HTTP request] --> F[Business facade: xác thực, phân quyền]
    F --> P[Spring cache interceptor / AOP]
    P --> K[Tạo cache key và chọn cache]
    K --> CM[CacheManager / Cache adapter]
    CM --> CA[Caffeine: trong JVM]
    CM --> RE[Redis: từ xa dùng chung]
    P -->|Miss cần nạp| S[Service method]
    S --> DB[(PostgreSQL nguồn có thẩm quyền)]
```

Hai nhánh Caffeine và Redis trong hình là **hai khả năng cung cấp cache**, không mặc định được gọi nối tiếp. Một cấu hình Spring Cache bình thường chọn một `Cache` tương ứng cho từng cache operation.

### Phân công đúng

| Trách nhiệm | Spring Cache abstraction | Cache provider / ứng dụng |
| --- | --- | --- |
| Nhận biết method được cache | Có: interceptor + annotation | Không cần |
| Tính key theo tham số | Có: key expression, `KeyGenerator` | Có thể áp thêm key serializer/prefix |
| Chọn cache/manager | Có: `CacheResolver`, `CacheManager` | Provider tạo vùng lưu thực |
| Tra cứu HIT/MISS ở một cache | Gọi `Cache` API | Provider quyết định entry hiện hữu ra sao |
| Lưu value trong RAM/qua mạng | Không trực tiếp | Caffeine, Redis, nhà cung cấp khác |
| TTL/expiration cụ thể | Không có một TTL chung trên `@Cacheable` | Provider/config, hoặc adapter tùy biến |
| Eviction do đầy bộ nhớ | Không tự quyết định thuật toán | Caffeine/Redis policy |
| Serialization/replication/Cluster | Không tự bảo đảm | Redis driver/provider |
| Invalidation bằng annotation | Có thể gọi evict/clear | Provider chỉ xóa trong phạm vi nó quản lý |
| Nhất quán giữa Redis và DB | **Không tự bảo đảm** | Kiến trúc nghiệp vụ/outbox/version |
| Kiểm tra quyền và tenant scope | Không thay ứng dụng | Ứng dụng phải thực hiện trước hit |
| Chống stampede toàn cụm | Không mặc định | Coordination/loader/nguồn tùy thiết kế |

**Kết luận:** Spring Cache chuẩn hóa cách *gọi cache*, không thay thế chính sách dữ liệu hay trách nhiệm vận hành của cache.

## 2. Ba lớp nên phân biệt khi đọc một hệ thống Spring

Một hệ thống cache có thể được xem thành ba lớp:

1. **Business layer:** định nghĩa khi nào dữ liệu được phép cũ, key nào thuộc tenant nào, nguồn nào có thẩm quyền và dữ liệu nào phải xác minh lại.
2. **Spring Cache integration:** can thiệp vào lời gọi method, tạo key, tìm cache, gọi loader khi cần, phát lệnh `put`/`evict`.
3. **Cache implementation:** Caffeine/Redis quản lý entry, TTL, eviction, memory, I/O, serializer và khả dụng.

```text
Business contract
  "Product summary có thể cũ tối đa theo policy;
   giá chốt đơn phải xác minh ở nguồn"
          |
Spring Cache
  @Cacheable(cacheNames = ...)
  key SpEL / CacheManager
          |
Implementation
  CaffeineCache / RedisCache / custom Cache
          |
Runtime constraints
  heap/GC, Redis RAM/network, TTL, failover
```

Nếu lớp business chưa xác định **kết quả nào có thể cache** hoặc **điều kiện trả bản cũ**, việc đổi Caffeine thành Redis không làm hệ thống đúng hơn. Ngược lại, nếu quyết định đã rõ và chỉ muốn đổi engine, lớp trừu tượng giúp giảm code phụ thuộc provider.

## 3. Hai giao diện nền tảng: `Cache` và `CacheManager`

### `org.springframework.cache.Cache`

Giao diện `Cache` là hợp đồng để đọc, ghi và xóa dữ liệu trong **một vùng cache**. Một số phương thức thường thấy:

| API | Vai trò | Điều cần hiểu |
| --- | --- | --- |
| `get(key)` | Tìm entry theo key, trả wrapper hoặc dấu miss | Wrapper có thể bao giá trị null hợp lệ nếu provider hỗ trợ |
| `get(key, type)` | Lấy value dạng kiểu mong muốn | Cần tuân thủ type/conversion, null dễ mơ hồ |
| `get(key, Callable<T>)` | Tính giá trị khi không có entry qua loader | Đồng bộ tải phụ thuộc khả năng provider |
| `put(key, value)` | Ghi vào cache | Không tự chứng minh version mới hơn DB |
| `evict(key)` | Yêu cầu xóa key | Phạm vi xóa do provider quyết định |
| `clear()` | Yêu cầu xóa vùng cache | Có thể tốn kém và gây cold miss storm |

Đoạn Java tự dùng API thay vì annotation:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

class ManualProductCache {
    private final CacheManager cacheManager;
    private final ProductRepository repository;

    ProductCard read(ProductKey key) {
        Cache cache = cacheManager.getCache("productCard");
        if (cache == null) {
            throw new IllegalStateException("Unknown cache region: productCard");
        }
        return cache.get(key, () -> repository.loadCard(key));
    }
}
```

Đây là ví dụ *kiểu sử dụng*, các trường/constructor và kiểu domain cần bổ sung trong dự án. `get(key, Callable)` có thể làm giảm tải đồng thời tùy provider nhưng **không hứa một distributed single-flight toàn cụm**.

### `org.springframework.cache.CacheManager`

`CacheManager` trả về một `Cache` theo tên:

```java
Cache cache = cacheManager.getCache("productCard");
```

Tên `productCard` thường gọi là **cache name/region**. Với Caffeine, region có thể là một vùng dữ liệu tại JVM. Với Redis, region có thể tương ứng các key có prefix/TTL/serializer riêng trong dịch vụ Redis.

**Không đồng nhất cache name với Redis key.** Một Redis cache implementation có thể tạo key cuối dạng `productCard::tenant-A:p-42` hoặc một representation khác, phụ thuộc prefix/serializer.

## 4. Cơ chế annotation chạy qua interceptor, không phải “ma thuật trong method”

Spring Cache thường được kích hoạt bằng `@EnableCaching` hoặc cấu hình Boot tương ứng, và các lời gọi qua Spring AOP caching interceptor.

```mermaid
sequenceDiagram
    participant R as Caller
    participant P as Spring proxy/interceptor
    participant K as Cache
    participant M as Method body
    participant DB as Database
    R->>P: readProduct(tenant, id)
    P->>K: Lookup key
    alt Cache hit
        K-->>P: Value
        P-->>R: Value (method body không chạy)
    else Cache miss
        K-->>P: Missing entry
        P->>M: Invoke method
        M->>DB: SELECT product
        DB-->>M: Product
        M-->>P: Value
        P->>K: Cache put
        P-->>R: Value
    end
```

Điểm đặc biệt: **khi hit, thân method có thể không được thực thi**. Điều này ảnh hưởng:

- Kiểm tra phân quyền chỉ đặt bên trong method.
- Logging/tracing/counter được thực hiện trong thân method.
- Side effect bị bỏ qua.
- Transaction annotation và scope thực thi.
- Các kiểm tra phiên bản nguồn chỉ chạy ở loader.

**Chỉ nên memoize các hàm đọc/tính toán có hợp đồng rõ.** Một method tạo đơn hàng, trừ tồn kho hoặc ghi audit bắt buộc không nên được `@Cacheable` rồi có nguy cơ bị bỏ qua khi hit.

## 5. Ví dụ tối thiểu: `@EnableCaching` và `@Cacheable`

Cấu hình nền:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheFeatureConfiguration {
}
```

Đọc dữ liệu được cache:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name, long priceMinor) {}

@Service
class ProductCardReader {
    private final ProductRepository repository;

    ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findCard(tenantId, productId)
            .orElse(null);
    }
}
```

Phần `ProductRepository` là interface của ứng dụng, cần được triển khai. Với key dùng `#p0` và `#p1`, không phụ thuộc vào việc runtime có giữ tên tham số Java để SpEL biết `tenantId` hay `productId`; vẫn cần phân tích chuỗi key và type khi đưa vào Redis.

### Điều gì xảy ra với hai request?

```text
Request 1: read(A, p42)
  -> cache miss
  -> repository.findCard(A, p42)
  -> cache put
  -> response

Request 2: read(A, p42)
  -> cache hit
  -> KHÔNG gọi repository
  -> response
```

Tuy nhiên, nếu cấu hình không có `CacheManager` phù hợp hoặc annotation interceptor chưa được bật, ví dụ có thể **không caching như dự định**. Đừng chỉ dựa vào sự hiện diện của `@Cacheable` trên source code; phải chạy integration test đếm lượt gọi repository.

## 6. Đầu ra `@Cacheable` là kết quả method, không phải phản hồi HTTP

Spring Cache thường cache **giá trị trả về của method**, không tự cache cả mọi thành phần HTTP response.

Ví dụ:

```text
@GetMapping("/products/{id}")
  -> Controller gọi ProductCardReader.read(...)
  -> Spring Cache trả ProductCard
  -> Controller/HTTP layer xây ResponseEntity và serialize JSON
```

Điều này nghĩa là:

- Nếu view phụ thuộc locale, tenant, feature flag hoặc role, key phải phản ánh điều đó.
- Nếu giá trị trả về là object mutable, caller có thể làm thay đổi value được giữ trong local cache.
- Không mặc định một cache hit bảo đảm response HTTP có đúng headers/status/chính sách authorization.
- Dữ liệu trả từ Redis có thể được deserialize thành object mới, trong khi Caffeine có thể trả chính object tham chiếu trong heap.

**Không dùng cache như một tấm màn che các thay đổi nghĩa dữ liệu** giữa method và response. Cache ở ranh giới nào thì phải có contract và test ở ranh giới đó.

## 7. `condition` và `unless`: có khác nhau không?

Hai điều kiện trên `@Cacheable` có thời điểm đánh giá khác nhau:

- `condition`: điều kiện quyết định **có áp dụng cache cho lời gọi này** hay không, dựa trên context trước kết quả.
- `unless`: điều kiện **không lưu kết quả sau khi method chạy**, thường dựa trên `#result`.

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0.toString() + ':' + #p1",
    condition = "#p1.length() <= 100",
    unless = "#result == null || #result.size() > 500"
)
public List<ProductCard> search(UUID tenantId, String query) {
    return repository.search(tenantId, query);
}
```

Ví dụ này thể hiện:

- Query quá dài có thể **bypass cache**.
- Kết quả `null` hoặc danh sách rất lớn không được lưu.
- `List.of()` có size bằng 0, **không bị loại** bởi điều kiện kích thước nếu truy vấn thành công và cho phép cache empty result.

**Cần lưu ý** một điểm tinh tế: khi cache **đã hit**, method không chạy nên `unless` không được dùng như một bộ lọc cho mỗi value đã tồn tại. Không đặt policy authorization hoặc hard freshness chỉ trong `unless` với kỳ vọng nó luôn kiểm tra trước mọi hit.

### `unless` không thay TTL/eviction

`unless` có thể bỏ qua việc ghi một value lớn, nhưng không tự đặt TTL ngắn cho negative result hay giới hạn tổng bộ nhớ. Việc đó cần provider configuration hoặc adapter riêng.

## 8. Cache key: một trong những quyết định quan trọng nhất

Một key đúng phải tương ứng với **những tham số thực sự quyết định giá trị được cache**.

```text
productById("tenant-A", "p-42", "vi")
    => catalog:prod:product:v3:t:A:id:p-42:lang:vi
```

Nếu dùng key chỉ là `productId`:

```text
tenant-A / p-42 -> 250.000đ
tenant-B / p-42 -> 175.000đ
Redis key "p-42" dùng chung -> có thể trả sai tenant
```

Đây là lỗi **tính đúng đắn và bảo mật**. Với Spring, một cache hit có thể bỏ qua code query có điều kiện `tenantId` trong repository, nên không thể trông cậy repository luôn lọc đúng khi key sai.

### Key phải xét đầy đủ các chiều

| Chiều | Khi nào phải đưa vào key |
| --- | --- |
| Tenant/organization | Khi dữ liệu bị phân vùng tenant |
| ID đối tượng | Khi giá trị phụ thuộc một object |
| Locale | Khi văn bản/format có dịch |
| Role/visibility tier | Khi representation khác theo quyền |
| Filter/sort/page | Khi cache query/list result |
| View/schema version | Khi serializer hoặc DTO thay đổi |
| Feature flags | Khi làm thay đổi nội dung |
| Currency/pricing context | Khi ảnh hưởng giá hiển thị |
| Environment/service namespace | Khi nhiều môi trường/dịch vụ dùng Redis |

Không đưa raw access token, email, số điện thoại hoặc PII thô vào key chỉ để tránh xung đột. Dùng định danh chuẩn hóa hoặc cấu trúc quyền phù hợp và bảo vệ log/metrics.

### Đúng key chưa đủ thay authorization

Nếu user mất quyền đọc sau khi cache được điền, key có tenant chưa tự ngăn caller không còn quyền đọc. **Authorization phải được đánh giá tại ranh giới luôn chạy**, trước cả khi cache interceptor quyết định hit.

## 9. Default key generator và custom `KeyGenerator`

Spring có mặc định `SimpleKeyGenerator` theo nguyên tắc tương ứng với tham số của method:

- Không có tham số → một `SimpleKey.EMPTY`.
- Một tham số → có thể dùng chính tham số làm key.
- Nhiều tham số → tạo `SimpleKey` chứa các tham số.

Việc dùng tham số phức tạp/mutable làm key có thể dẫn tới thay đổi `hashCode()/equals`, lỗi serializer hoặc key có representation khó kiểm soát khi chuyển từ Caffeine sang Redis.

### Một key generator tập trung

```java
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductKeyConfiguration {

    @Bean("productKeyGenerator")
    KeyGenerator productKeyGenerator() {
        return (target, method, params) -> {
            if (params.length < 2) {
                throw new IllegalArgumentException("Expected tenantId and productId");
            }

            String tenant = params[0].toString();
            String product = params[1].toString();

            return "catalog:product:v3:t:" + tenant + ":id:" + product;
        };
    }
}
```

Và dùng:

```java
@Cacheable(
    cacheNames = "productCard",
    keyGenerator = "productKeyGenerator"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

Đoạn mã minh họa một method signature cụ thể; trong dự án thật, cần chuẩn hóa/escape key parts, validation và quyết định ai sở hữu namespace. **Không khai báo đồng thời `key` và `keyGenerator` cho cùng cache operation**; đây là hai cách chọn key thay thế nhau.

### Phân biệt application key và physical Redis key

Provider Redis có thể thêm prefix `productCard::` vào output của key generator. Do đó, khi thiết kế hash tag Redis Cluster hoặc migration key, phải kiểm tra **serialized key bytes cuối cùng**, không chỉ giá trị object Java trả về từ `KeyGenerator`.

## 10. Provider đầu tiên: Caffeine ở trong JVM

Caffeine là thư viện in-process cache, phù hợp để giữ những value **nhỏ, nóng, được đọc lặp nhiều lần trong cùng JVM**.

Cấu hình `CaffeineCacheManager` riêng:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineProviderConfig {

    @Bean("caffeineCacheManager")
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaryL1");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());

        return manager;
    }
}
```

Đường sử dụng:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductCard readLocal(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

**Cấu hình được áp dụng trên từng application context/JVM.** Nếu triển khai 20 instance:

```text
API JVM A -> Caffeine A
API JVM B -> Caffeine B
API JVM C -> Caffeine C
...
API JVM T -> Caffeine T
```

Mỗi JVM giữ entry, TTL, eviction và thống kê riêng. Lệnh `Cache.evict(key)` ở A **không tự xóa** value ở B hoặc C.

### Khi nào chọn Caffeine?

- Value nhỏ, hot, chi phí round-trip Redis/DB đáng kể.
- Có thể chấp nhận stale trong TTL/invalidation policy đã định.
- Heap có headroom, GC không tăng quá nhiều.
- Cần single-flight theo key trong một JVM.
- Không yêu cầu cache entry sống qua restart của ứng dụng.

Caffeine không tự đảm bảo toàn cụm chỉ có một loader, không tự phát event invalidation và không làm DB transaction atomic với cache.

## 11. Provider thứ hai: Redis dùng chung từ xa

Redis cache đưa dữ liệu **ra ngoài JVM**, cho phép nhiều API instance chia sẻ cùng vùng cache và hạn chế nhân bản mọi value lên heap.

Một cấu hình Spring Data Redis tiêu biểu:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisProviderConfig {

    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productSummaryL2", productConfig))
            .build();
    }
}
```

Một method có thể dùng cache đó:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductCard readShared(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

Các đoạn Java là **ví dụ cấu hình để học**, cần imports, constructor, quản lý connection factory, TLS/ACL, serializer, error policy và đúng phiên bản Spring Boot/Spring Data Redis của dự án.

### Redis thay đổi điều gì?

- Cache hit cần network, Redis server processing, serialize/deserialize.
- TTL và eviction được quản lý theo Redis/config vùng cache.
- Một logical key có thể được đọc từ nhiều JVM.
- Redis Cluster có hash slot, routing, reshard/failover.
- Cache entry có thể còn khi API restart, nhưng không được giả định bền vững mãi.
- Cần xử lý Redis outage, timeout, failover và replica lag.

**Redis chung không tự bảo đảm dữ liệu đúng nhất so với PostgreSQL**. Nguồn cập nhật và cache invalidation là hai hệ thống khác nhau, cần thiết kế consistency.

## 12. So sánh abstraction với provider bằng một bảng trách nhiệm

| Tiêu chí | Spring Cache | Caffeine provider | Redis provider |
| --- | --- | --- | --- |
| Nhận biết `@Cacheable` | Có | Không | Không |
| Intercept lời gọi qua proxy | Có | Không | Không |
| Tạo key SpEL | Có | Nhận key kết quả | Nhận key kết quả |
| Bộ nhớ dữ liệu | Không phải engine | Heap JVM | Redis RAM |
| TTL cụ thể | Không có một TTL chuẩn cho annotation | `expireAfterWrite/Access` | `entryTtl` / Redis expiry |
| Eviction | Không quyết định thuật toán | Size/weight/window admission/eviction | `maxmemory` policy và expiry |
| Hit latency | Phụ thuộc provider và interceptor | Thường thấp, không network | Có network |
| Scope | Được chọn qua manager | Cache instance trong JVM | Shared remote region/Cluster |
| Serialization | Không tự giải quyết toàn bộ | Có thể giữ object Java trực tiếp | Key/value codecs bắt buộc rõ |
| Mất cache khi API restart | Tùy provider | Có | Redis có thể vẫn còn |
| Multi-JVM invalidation | Không tự broadcast | Không | Key L2 chung, L1 riêng vẫn phải fan-out |
| Source consistency | Không tự đảm bảo | Không | Không |
| Cache miss coalescing | Phụ thuộc provider | Có API local theo key | Không mặc định distributed single-flight |
| Outage | Có cách xử lý lỗi tích hợp | Heap/GC/cold start | Mạng, server, failover |

**Một abstraction không xóa bỏ các thuộc tính vật lý của provider.** Lúc chuyển Caffeine sang Redis, API annotation có thể giữ nguyên, nhưng serialization, latency, privacy, failure mode và deployment topology đã thay đổi.

## 13. Chọn `CacheManager` khi có hơn một provider

Khi ứng dụng có **hai bean `CacheManager`**, Spring cần biết operation nào dùng manager nào. Có thể định danh tường minh:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0 + ':' + #p1"
)
public ProductCard readFast(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0 + ':' + #p1"
)
public ProductCard readShared(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

Hai phương thức trên minh họa **hai lựa chọn riêng biệt**. Chúng **chưa phải** một lớp L1→L2 với một lần gọi method tự động thử Caffeine rồi Redis.

### `CacheResolver` là gì?

`CacheResolver` có thể chọn một hoặc nhiều cache dựa trên context của operation. Nó hữu ích khi cần routing cache theo đặc điểm lời gọi; nhưng một resolver chọn cache **không tự định nghĩa**:

- Đọc Caffeine trước, Redis sau.
- Promote dữ liệu từ L2 lên L1.
- TTL hard deadline xuyên tầng.
- Invalidation đầy đủ ở mọi bản sao.
- Atomic version guard giữa các tầng.

Những việc đó cần một **cache adapter/tiered cache provider có semantics rõ** hoặc quy trình ứng dụng tự thiết kế.

### `CompositeCacheManager` có tự tiering không?

**Không.** `CompositeCacheManager` có thể thử nhiều cache manager để **tìm cache có tên phù hợp**. Nó không phải một engine làm lookup fallthrough theo từng **cache miss dữ liệu** rồi ghi/promote cả hai tầng.

Đừng coi việc đặt `CaffeineCacheManager` trước `RedisCacheManager` trong composite là bằng chứng đã có L1→L2. Cần integration test thực sự kiểm tra đường miss, promotion, TTL và invalidation nếu muốn dùng nhiều tầng.

## 14. Boot auto-configuration và việc chọn provider

Spring Boot có khả năng **auto-configure cache** tùy dependency, bean và property. Khi có nhiều provider trên classpath hoặc tự định nghĩa `CacheManager`, lựa chọn có thể khác so với bạn nghĩ.

Một cấu hình minh họa khi chủ đích dùng Caffeine:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productCard
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=15s,recordStats
```

Tùy Spring Boot version và bean đã được định nghĩa, properties/auto-configuration áp dụng khác nhau. Nếu tự tạo bean `CacheManager`, hãy **xác minh bean nào thực sự được sử dụng**; không ngầm tin property luôn ghi đè lên bean thủ công.

### Các bước kiểm tra

1. Spring application context có `@EnableCaching`/cache interceptor hoạt động chưa?
2. Có bao nhiêu `CacheManager` bean và bean nào được chọn mặc định?
3. `cacheNames` đã được tạo đúng hay được tạo động khi lookup?
4. Provider thực tế là Caffeine, Redis hay fallback khác?
5. `@Cacheable(cacheManager="...")` đã trỏ đúng bean?
6. TTL/serializer/eviction có được áp trên **đúng region** không?
7. Gọi hai lần cùng key có thực sự chỉ tải nguồn một lần?

**Đừng suy luận từ build.gradle/Maven dependency rằng cache đang chạy đúng provider.** Cần test runtime configuration; bài này không yêu cầu đọc hoặc thay đổi file build.

## 15. TTL, refresh và eviction không phải thuộc tính chung của `@Cacheable`

Một annotation:

```java
@Cacheable(cacheNames = "productCard")
public ProductCard read(...) { ... }
```

**không mang một TTL chuẩn**. TTL phụ thuộc nơi lưu và cách cấu hình:

| Cách | Ví dụ policy | Phạm vi |
| --- | --- | --- |
| Caffeine | `expireAfterWrite(15s)` | Từng local cache instance |
| Caffeine | `expireAfterAccess(30s)` | Entry hết hạn sau thời gian không truy cập |
| Caffeine | `refreshAfterWrite(20s)` | Loading cache đủ điều kiện refresh, không phải hard expiry |
| Redis | `RedisCacheConfiguration.entryTtl(60s)` | Redis cache region |
| Redis | `EX`/`PX` trên command | Key được ghi trực tiếp với thời hạn |
| Adapter tùy biến | `hardExpiresAt` trong envelope | Chính sách freshness xuyên tầng |

**TTL không đồng nghĩa eviction:** một entry có thể bị loại vì thiếu memory trước khi hết hạn.

### Freshness khác physical expiration

Nếu giá sản phẩm thay đổi tại DB ngay sau khi value được cache, entry có thể **cũ** dù TTL còn 50 giây. Physical TTL chỉ giới hạn một phần độ cũ; muốn phản ánh thay đổi sớm hơn có thể cần **invalidation sau commit, CDC, source revision hoặc read-your-writes token**.

### Caffeine `expireAfterAccess` có thể nguy hiểm với hot key

Một key bị đọc liên tục có thể không bao giờ “nhàn rỗi đủ lâu” để hết hạn vì access policy, dù nguồn đã đổi. Với dữ liệu phải refresh trong một khoảng cứng, nên dùng write-based expiration/hard deadline và cơ chế invalidation phù hợp.

## 16. `@CachePut` và `@CacheEvict`: Spring gọi thao tác cache, không sửa DB

Ba annotation thông dụng có mục đích khác nhau:

| Annotation | Hành vi chính | Rủi ro |
| --- | --- | --- |
| `@Cacheable` | Có thể bỏ qua thân method khi hit, lưu kết quả khi miss | Có thể bỏ qua side effect/authorization |
| `@CachePut` | Thực thi method và yêu cầu cập nhật cache bằng kết quả | Không tự so phiên bản hoặc DB transaction |
| `@CacheEvict` | Yêu cầu xóa key/cache theo operation | Không tự đồng bộ mọi JVM hoặc bảo đảm after-commit |

Ví dụ:

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()"
)
public void invalidateShared(UUID tenantId, UUID productId) {
    // Chỉ là minh họa hành vi cache evict.
}
```

**Đừng coi body rỗng với annotation là pipeline invalidation đủ tin cậy**. Cần biết method được gọi khi nào so với transaction commit, retry khi Redis lỗi, các derived keys và Caffeine L1.

### `beforeInvocation` có nghĩa gì?

Với `@CacheEvict`, có thể chọn `beforeInvocation=true` để yêu cầu eviction trước khi method chạy, hoặc hành vi mặc định eviction sau **method invocation thành công theo cache interceptor**.

**“Sau method” không mặc nhiên bằng “sau DB COMMIT”**. Nếu proxy caching và proxy transaction lồng nhau theo thứ tự khác hoặc method phát transaction nội bộ, có thể có cửa sổ cache bị xóa trước/sau commit không như kỳ vọng.

Một test integration phải kiểm tra **thứ tự thực sự** giữa commit và invalidation cho cấu hình production, thay vì suy diễn từ tên annotation.

## 17. Transaction ở PostgreSQL và cache là hai vùng nguyên tử khác nhau

Giả sử method update giá:

```text
BEGIN DB TRANSACTION
UPDATE product SET price = ...
Spring Cache EVICT
COMMIT DB TRANSACTION
```

Nếu eviction đến **trước commit**, một reader có thể miss rồi đọc DB **bản cũ**, ghi cache bản cũ, sau đó writer commit bản mới. Ngược lại, nếu DB commit thành công nhưng Redis eviction lỗi thì bản cache cũ vẫn còn.

### Một hướng tiếp cận: invalidation sau commit

Có thể phát domain event và dùng:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Component
class ProductInvalidationListener {
    private final ProductCacheInvalidator invalidator;

    ProductInvalidationListener(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        invalidator.invalidate(event.tenantId(), event.productId(),
                               event.revision());
    }
}
```

Đây là **khung minh họa**; event phải được publish từ transaction phù hợp, injection và invalidator cần triển khai, và logic after-commit không mặc định bền vững khi process crash.

### Vì sao after-commit event chưa phải giải pháp hoàn chỉnh?

- Process có thể chết sau DB commit nhưng trước khi listener chạy.
- Redis có thể không sẵn sàng ngay lúc cần invalidation.
- Caffeine của các JVM khác có thể không biết event.
- Cache-aside reader cũ có thể ghi lại value sau khi key đã bị evict.
- Một product update có thể ảnh hưởng list/search/count cache ở nhiều key.

Khi cần đáng tin hơn, cân nhắc **transactional outbox**, CDC/event consumer có retry/idempotency, reconciliation và revision guard. Spring Cache là một mắt xích, không phải transaction coordinator đa hệ thống.

## 18. Stale fill: cache miss coalescing không đủ bảo đảm revision

Một race điển hình:

```mermaid
sequenceDiagram
    participant R as Reader cũ
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    R->>DB: SELECT product rev17
    DB-->>R: rev17
    W->>DB: UPDATE rev18; COMMIT
    W->>C: Evict key
    R->>C: Put rev17 sau khi key đã bị xóa
    Note over C: Bản cũ có thể hồi sinh
```

Spring `@Cacheable` không tự biết bản rev17 này đã lỗi thời. Thậm chí `@CacheEvict` chạy đúng key cũng có thể không ngăn một loader đang chạy hoàn tất muộn.

### Những cấp độ bảo vệ

1. **Cho phép stale có giới hạn:** TTL ngắn, invalidation sau commit và đo commit-to-visible.
2. **Versioned value:** mỗi cache payload có `sourceRevision`, so phiên bản khi ghi.
3. **Version floor/tombstone:** giữ mốc revision đã biết để chặn stale fill ngay cả khi value key đã bị DEL/expire.
4. **Per-request `minRevision`:** khi actor vừa ghi rev18, không trả bản cache dưới rev18.
5. **Đọc nguồn có thẩm quyền:** cho giá chốt đơn, trừ tồn kho, quyền cần thu hồi tức thì.

Một thao tác `GET version` rồi `SET value` qua **hai round-trip riêng** không phải CAS nguyên tử. Với Redis có thể cần Lua/transaction trên **cùng hash slot** hoặc provider đã hỗ trợ semantics đó; với Caffeine có thể dùng atomic operation theo key trong JVM nhưng không bảo vệ các JVM khác.

**Không coi cache provider là source-of-truth.** Nếu mất version floor khi Redis failover/eviction, cam kết không ghi lùi phải được đánh giá lại hoặc dùng nguồn bền vững hơn.

## 19. Cache hit không được bỏ qua quyền truy cập

Đây là một lỗi nghiêm trọng với annotation caching:

```java
@Cacheable(cacheNames = "productCard", key = "#p1")
public ProductCard read(UserPrincipal actor, UUID productId) {
    authorization.assertCanRead(actor, productId);
    return repository.loadVisibleProduct(actor, productId);
}
```

Nếu key chỉ gồm productId và value đã được nạp từ request trước, lần sau có thể **hit cache và bỏ qua** `authorization.assertCanRead` trong thân method. Nếu người dùng khác có quyền khác, có thể bị rò rỉ dữ liệu.

### Tách façade xác thực/ủy quyền và cached reader

```java
@Service
class ProductQueryFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    ProductQueryFacade(ProductAuthorization authorization,
                       CachedProductReader reader) {
        this.authorization = authorization;
        this.reader = reader;
    }

    public ProductCard read(UserPrincipal actor,
                            UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.readCached(tenantId, productId);
    }
}

@Service
class CachedProductReader {
    private final ProductRepository repository;

    CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public ProductCard readCached(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Như vậy, **mọi request đều đi qua authorization** ở façade trước khi vào cache interceptor. Dù có Caffeine hay Redis, security boundary không được bỏ qua do cache hit.

**Điều kiện:** đoạn ví dụ giả định payload `ProductCard` là cùng một view cho mọi actor đã có quyền đọc. Nếu content khác theo role, actor, pricing tier, locale thì key và model phải phản ánh chiều đó hoặc không dùng cache chia sẻ theo cách này.

## 20. Null, empty và negative cache: trách nhiệm giữa Spring và provider

Một lần Redis `GET` có thể trả nil vì key vắng mặt; một key có value chuỗi rỗng vẫn là key tồn tại. Ở Spring Cache abstraction, `null` có nhiều ngữ nghĩa tùy kiểu gọi/serializer/provider.

Cần phân biệt:

| Trạng thái | Ý nghĩa | Không được nhầm với |
| --- | --- | --- |
| `CACHE_MISS` | Chưa có entry hợp lệ trong cache | Source `NOT_FOUND` |
| `HIT_FOUND("")` | Đã cache một chuỗi rỗng hợp lệ | Cache miss |
| `HIT_FOUND([])` | Truy vấn danh sách thành công, kết quả rỗng | `NOT_FOUND` của tài nguyên |
| `HIT_NOT_FOUND` | Negative cache được nguồn xác nhận | Redis nil |
| `CACHE_UNAVAILABLE` | Redis timeout/connection error | Source `NOT_FOUND` |
| `DECODE_ERROR` | Value có mặt nhưng serializer không đọc được | Miss thông thường |

Spring có thể xử lý cached null thông qua value wrapper/sentinel tùy provider và cấu hình. `RedisCacheConfiguration.disableCachingNullValues()` là một lựa chọn **không lưu null**, không phải một chiến lược negative cache hoàn chỉnh.

### `unless = "#result == null"`

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.findCard(tenantId, productId).orElse(null);
}
```

Một ID không tồn tại sẽ có thể bị nạp lặp mỗi lần gọi vì `null` không được cache. Nếu negative lookup tốn nhiều tài nguyên, ứng dụng có thể cache một **marker tường minh** `NOT_FOUND` với **TTL ngắn riêng**, đồng thời invalidate sau CREATE và chống cardinality explosion.

Không dùng timeout, `FORBIDDEN` hoặc lỗi deserialize như marker `NOT_FOUND`. **Negative cache là kết luận nghiệp vụ**, không phải phương án che lỗi provider.

## 21. `Optional.empty()` và null caching phải được kiểm thử thực tế

Một method trả `Optional<Product>` có thể được Spring Cache xử lý thông qua cơ chế unwrap/conversion của phiên bản Spring đang chạy.

```java
@Cacheable(cacheNames = "productById")
public Optional<ProductCard> find(UUID productId) {
    return repository.findCard(productId);
}
```

**Không nên mặc định**:

- `Optional.empty()` luôn tạo một Redis key âm.
- `Optional.empty()` luôn là miss.
- Một JSON `null` được decode thành null sẽ vẫn giữ thông tin key đã tồn tại.
- Caffeine và Redis có null/Optional semantics giống hệt nhau.

Nếu nghiệp vụ cần phân biệt `FOUND`, `NOT_FOUND` và `MISS` chính xác, một envelope kiểu `DomainLookup`/`CacheRead` có thể rõ hơn. Cần integration-test **cache manager + serializer + annotation + loại kết quả thực tế**, nhất là khi thay provider hoặc nâng cấp Spring.

## 22. Đồng thời: `sync = true` và ranh giới của single-flight

`@Cacheable` có một tùy chọn:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

`sync=true` yêu cầu Spring phối hợp tính value cho cùng key thông qua khả năng của provider. Với Caffeine phù hợp, có thể giảm các loader đồng thời **trong một cache instance/JVM**.

Nhưng:

- **Không mặc định** có một lock phân tán trên 20 JVM.
- Nếu Redis cache-aside cùng miss trước khi ai kịp điền, vẫn có thể có nhiều DB loaders.
- Không thay source bulkhead khi nhiều key **khác nhau** miss cùng lúc.
- Không bảo đảm giá trị loader đọc được là phiên bản mới nhất.
- Có ràng buộc với một số tổ hợp `unless`/nhiều cache/operation; phải xem contract theo Spring version đang dùng.
- Self-invocation bỏ qua proxy cũng có thể bỏ qua cả `sync=true`.

**Single-flight làm giảm trùng công việc**, không bảo đảm p99 tốt nếu leader rất chậm và mọi follower cùng phải đợi. Với nhiều JVM, có thể cần Redis L2, distributed coordination, refresh hoặc precompute tùy chi phí nguồn.

## 23. Spring proxy: vì sao self-invocation làm annotation “không chạy”?

Giả sử:

```java
@Service
class ProductService {
    public ProductCard readControllerPath(UUID tenantId, UUID productId) {
        return this.readCached(tenantId, productId);
    }

    @Cacheable(cacheNames = "productCard")
    public ProductCard readCached(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Trong mô hình proxy interception thông thường, lời gọi `this.readCached(...)` bên trong cùng object **không đi qua caching proxy**, nên annotation có thể không được áp dụng. Tương tự, method không được proxy intercept vì visibility/lifecycle cũng có thể làm caching không hoạt động như dự định.

### Cách tránh

- Đặt cached reader trong **một Spring bean riêng**, gọi qua bean do Spring quản lý.
- Bảo đảm method được gọi qua proxy và có visibility/phương thức hỗ trợ tương ứng.
- Không tự `new ProductService(...)` rồi nghĩ annotation có hiệu lực.
- Viết integration test với ApplicationContext thật, gọi qua service boundary đúng.
- Nếu chọn weaving/AspectJ thay proxy, đó là mô hình khác và cần cấu hình/kiểm thử cụ thể.

**Annotation nằm trong source file không phải bằng chứng runtime đang dùng cache**. Phải kiểm chứng số lần loader gọi và cache hit trên đường thực tế.

## 24. Serialization: khác biệt lớn khi đổi Caffeine thành Redis

Caffeine thường giữ Java objects trực tiếp trong heap. Redis lưu dạng bytes/strings/data structures theo serializer được chọn. Vì vậy khi thay provider:

- Đối tượng phải được serialize/deserialize tương thích.
- Kiểu dữ liệu và schema version phải rõ.
- Cần tránh Java native serialization không phù hợp với chính sách bảo mật/khả năng tương thích của hệ thống.
- Không để nhiều phiên bản app ghi cùng key bằng codec không tương thích.
- Key prefix/serializer ảnh hưởng Redis Cluster hash slot.
- Payload quá lớn có thể tăng network/CPU dù cache hit.

Một namespace versioned:

```text
catalog:prod:productCard:v3:t:tenant-A:id:p-42
catalog:prod:productCard:v4:t:tenant-A:id:p-42
```

Trong rolling deployment, v3/v4 có thể cùng tồn tại trong Redis đến khi hết TTL hoặc được cleanup an toàn. Khi đổi cache provider/serializer, phải quan sát tăng memory do overlap và xử lý event invalidation cho các representation phù hợp.

### Lỗi deserialize không đồng nghĩa cache miss

Nếu Redis chứa JSON v3 nhưng service v4 chỉ hiểu một schema khác, việc parse thất bại **không chứng minh product không tồn tại**. Adapter cần ghi metrics `decode_error` và có policy regenerate/bypass an toàn; tránh `catch(Exception){ return null; }` làm rò lỗi sang nghiệp vụ.

## 25. Kết hợp Caffeine L1 + Redis L2 không tự xuất hiện từ annotation

Kiến trúc nhiều tầng mong muốn:

```mermaid
flowchart TD
    REQ[Request] --> AUTH[Authorization]
    AUTH --> L1{Caffeine L1}
    L1 -->|HIT hợp lệ| RETURN[Return]
    L1 -->|MISS| L2{Redis L2}
    L2 -->|HIT hợp lệ| PROMOTE[Admission + copy L2 -> L1]
    PROMOTE --> RETURN
    L2 -->|MISS| DB[(PostgreSQL)]
    DB --> PUT[Version-aware put L2 / L1]
    PUT --> RETURN
```

Đây là **đường điều phối ứng dụng phải triển khai hoặc chọn provider hỗ trợ**, không phải kết quả của việc:

```java
@Bean CacheManager caffeineCacheManager() { ... }
@Bean CacheManager redisCacheManager() { ... }
```

### Những câu hỏi phải trả lời trước khi ghép tầng

1. Nếu L1 miss nhưng L2 hit, ai **promote** entry lên L1?
2. Nếu value L2 chỉ còn 3 giây hard freshness, L1 có được đặt TTL mới 15 giây không?
3. Nếu writer commit, xóa Redis L2 có đủ xóa 20 Caffeine L1 không?
4. Nếu L2 outage, ai phân biệt unavailable với miss và giới hạn tải DB?
5. Nếu loader rev17 về sau rev18, ai chặn stale overwrite?
6. Nếu một cache region chứa negative result, L1/L2 có cùng business semantics không?
7. Nếu một key lớn 10 MiB, có cần đưa vào L1 không?
8. Redis Cluster reshard/failover có thay đổi coherence/invalidation ra sao?

Một `CompositeCacheManager` thường chỉ giúp **tra cứu region ở một trong nhiều manager**, không tự đáp ứng các câu hỏi trên.

## 26. Bảo vệ nguồn khi cache miss hoặc Redis không sẵn sàng

Một cache giúp giảm QPS nguồn lúc hoạt động tốt nhưng có thể **khuếch đại tải** trong sự cố.

Giả sử:

```text
Traffic: 15.000 requests/s
Caffeine L1 hit: 80%
Redis L2 nhận: ~3.000 lookups/s
DB an toàn: ~300 source loads/s
```

Khi Redis L2 unavailable, nếu mọi L1 miss đều truy vấn DB, khoảng **3.000 request/giây** có thể đổ về nguồn, cao gấp 10 lần ngưỡng minh họa. Spring `@Cacheable` không tự có global source rate limiter hay distributed single-flight.

Các biện pháp cần ở architecture:

- **Single-flight theo key** ở local/provider.
- **Bulkhead/semaphore** giới hạn concurrent loads.
- **Bounded queue** và timeout follower.
- **Retry budget + backoff/jitter**, không retry vô hạn.
- **Stale-while-revalidate** chỉ khi dữ liệu còn trong hard deadline và nghiệp vụ cho phép.
- **Fail-closed** cho dữ liệu phải xác minh tại nguồn nếu không thể đọc.
- **Circuit breaker** và degraded response rõ nghĩa khi Redis hoặc DB đang lỗi.

### Cache error ≠ cache miss

Redis connection timeout, Cluster redirect không được xử lý hoặc serialization error **không phải** key bị miss thật. Cần thiết kế `CacheErrorHandler`/adapter hoặc đường đọc explicit để không âm thầm biến mọi lỗi thành `NOT_FOUND`.

Khi cache quan trọng đến mức mất nó làm hỏng SLO, một strategy fallback phải được **test với tải thật**, không chỉ unit test một exception.

## 27. `CacheErrorHandler` và giới hạn của cách che lỗi

Spring Cache có hook như `CacheErrorHandler` để xử lý các lỗi provider trên các cache operation tương ứng.

Nguyên tắc:

- **Log/metrics rõ ràng** theo operation `get/put/evict/clear` và cache region.
- Nếu business cho phép cache-aside fallback, có thể bỏ qua một cache-get error **trong ngân sách tải nguồn**, không phải vô điều kiện.
- Nếu eviction sau commit lỗi, không nên coi event đã được xử lý tin cậy chỉ vì cache handler không ném exception.
- Một lỗi serializer/key schema có thể là bug cần alert và fail fast, không giống timeout tạm thời.
- Với dữ liệu nhạy cảm, có thể cần **fail-closed** để tránh trả một giá trị không xác minh được.
- Handler ở cấp Spring Cache **không tự cung cấp bulkhead DB, circuit breaker hoặc durable retry queue**.

Tối ưu dễ gây hại:

```java
catch (RuntimeException redisError) {
    return null; // tất cả lỗi trở thành cache miss / NOT_FOUND
}
```

Đúng hơn, xây dựng lớp kết quả phân biệt:

```text
CACHE_HIT(value)
CACHE_MISS
CACHE_UNAVAILABLE(reason)
CACHE_PROTOCOL_ERROR(reason)
```

Sau đó business áp quyết định phù hợp. Không phải mọi use case cần tự viết wrapper lớn, nhưng **hợp đồng của lỗi phải rõ** trước khi chọn cách swallow exception.

## 28. Tính đúng đắn khác với hit rate: định nghĩa SLO

Ví dụ một API product summary:

- Cần giảm DB QPS.
- p95 API dưới ngưỡng nghiệp vụ.
- Thông tin mô tả có thể chậm cập nhật trong một khoảng.
- Giá cuối chốt đơn phải lấy từ quote/nguồn có thẩm quyền.
- Tenant không được truy cập dữ liệu của tenant khác.

Một cache có hit rate 99% nhưng **trả giá sai** khi giao dịch vẫn là lỗi nghiêm trọng.

### Những loại SLO nên đo

| Nhóm | Câu hỏi |
| --- | --- |
| Cache hit | Bao nhiêu request đọc được entry hợp lệ? |
| API latency | p50/p95/p99 qua cache, source và serialization? |
| Source load | DB QPS, connection usage, query latency? |
| Freshness | Commit → người dùng thấy bản mới mất bao lâu? |
| Consistency | Cache sourceRevision thấp hơn nguồn bao nhiêu lần? |
| Security | Cache hit có bị truy cập sai tenant/role không? |
| Capacity | Caffeine heap/GC, Redis used memory/eviction? |
| Resilience | Redis timeout/failover có gây source overload không? |

Không chỉ báo cáo `@Cacheable` có bao nhiêu lần hit rồi tuyên bố thành công. Spring abstraction chỉ là công cụ, **mục tiêu cuối cùng là latency, tải nguồn và độ đúng của kết quả**.

## 29. Ví dụ công thức hit rate của hai tầng

Giả sử một endpoint nhận 10.000 request/s.

- \(H_{L1}=0{,}85\): 85% request hit Caffeine.
- \(H_{L2\mid L1miss}=0{,}90\): trong số **miss L1**, 90% hit Redis.

Khi đó:

\[
Q_{L2}=10.000(1-0{,}85)=1.500\ \text{lookups/s}
\]

\[
Q_{\text{source}}\approx1.500(1-0{,}90)=150\ \text{loads/s}
\]

Tỷ lệ toàn hệ thống giải quyết trước nguồn:

\[
H_{\text{total}}
=0{,}85+0{,}15\times0{,}90=0{,}985=98{,}5\%
\]

**Không cộng 85%+90%=175%**; mẫu số của hit L2 là những request đã miss L1. Phép tính bỏ qua refresh, retry, batch, prefetch, negative results và khả năng nhiều request được coalesce thành một load nguồn.

### Spring Cache tự đo những số nào?

Spring Cache abstraction không mặc nhiên cung cấp một dashboard gồm tất cả p99 API, stale-read, source QPS và Redis network bytes. Nhiều chỉ số đến từ **provider metrics, Spring Boot Actuator/Micrometer (nếu cấu hình), client telemetry và instrumentation ứng dụng**.

Nếu cần biết **hai tầng**, phải có metric ở cả L1, L2 và source. Một hit ratio duy nhất từ provider không đủ để suy ra tải database.

## 30. Dung lượng và chi phí vẫn do provider quyết định

### Caffeine trên nhiều JVM

Giả sử 20 JVM, mỗi JVM giữ 10.000 object với footprint trung bình đo được là 2 KiB/entry:

\[
M_{L1,\text{cluster}}
\approx20\times10.000\times2\text{ KiB}
=400.000\text{ KiB}
\approx390{,}6\text{ MiB}
\]

Đây là ước lượng memory cư trú, chưa tính GC/overhead ngoài ước lượng và peak transient allocations. Caffeine `maximumSize` kiểm soát số entry; `maximumWeight` dùng **weigher do ứng dụng định nghĩa**, không tự đo heap chính xác.

### Redis dùng chung

Redis L2 có thể tránh nhân payload nóng ở mọi JVM nhưng phải tính:

- Memory của key/value và data structure overhead.
- `maxmemory`, eviction policy và TTL.
- Allocator fragmentation, RSS và các buffer.
- Replication factor và failover.
- Network/serialization CPU.
- Redis Cluster skew theo slot/primary, hot key/hot shard.

**Bộ nhớ Redis là theo node/shard**, không phải một bể RAM tự cộng. Khi một primary eviction nhiều dù node khác dư memory, phải kiểm tra slot distribution và key-size distribution.

### Quyết định chi phí phải xét lợi ích biên

Nếu tăng Caffeine từ 64 MiB lên 128 MiB/JVM chỉ giảm Redis GET rất ít nhưng tăng GC p99, đó có thể là quyết định xấu. Nếu dùng Redis cho value hiếm lặp, cache có thể tốn tiền mà không giảm nhiều DB QPS. Đo **hit-rate curve theo memory budget** và workload thật.

## 31. Serialization và cache key trong Redis Cluster

Redis Cluster ánh xạ key theo **16.384 hash slot**. Một key được băm CRC16/XMODEM theo toàn bộ key hoặc **hash tag** hợp lệ trong dấu ngoặc nhọn.

Ví dụ:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:revision-floor
```

Hai key có cùng hash tag nên cùng slot, phù hợp khi một Lua/CAS cần cập nhật nguyên tử cả value và revision floor tại một primary.

Nhưng nếu Spring Redis Cache thêm một prefix khác có hash tag sớm hơn, hoặc serializer tạo key bytes khác mong đợi, **khả năng cùng-slot có thể bị phá**. Phải kiểm tra **key cuối trong Redis**, không chỉ annotation key expression.

### Cẩn trọng khi đặt hash tag quá rộng

```text
product:{tenant-A}:p1
product:{tenant-A}:p2
product:{tenant-A}:p3
...
```

Nhóm này đưa mọi key tenant A vào cùng slot. Một tenant nóng có thể làm primary quá tải, giảm lợi ích sharding. Chỉ co-locate các key **thật sự cần multi-key atomicity**.

Spring Cache không tự làm lệnh Redis xuyên nhiều hash slot thành transaction nguyên tử. Một `@CacheEvict(allEntries=true)` có thể phải xóa nhiều key theo cách của provider; semantics, độ trễ, rủi ro khi Cluster có nhiều shard và chiến lược scan/clear phải được kiểm chứng. Không coi `clear()` là một transaction nguyên tử toàn cụm.

## 32. Kiểm thử ở đâu để chứng minh abstraction và implementation hoạt động?

Một bài test tốt nên đi qua **Spring ApplicationContext thật**, không chỉ gọi trực tiếp một method Java.

| Test case | Điều cần chứng minh |
| --- | --- |
| Request đầu tiên gọi cached reader | Miss → loader được gọi → put |
| Request thứ hai cùng key | Cache hit → loader không chạy lần hai |
| Hai tenant cùng product ID | Không chia sẻ sai entry |
| Đổi locale/filter | Key khác nếu representation khác |
| `condition=false` | Bypass cache đúng |
| `unless=true` sau method | Không lưu kết quả |
| Kết quả danh sách `[]` | Có thể cache empty hợp lệ |
| Return `null`/`Optional.empty()` | Đúng null/negative semantics provider |
| Self-invocation `this.readCached` | Phát hiện proxy không intercept |
| @Cacheable hit khi quyền bị thu hồi | Authorization vẫn được thực thi tại façade |
| @CacheEvict sau DB commit | Đúng thứ tự commit/invalidation thực tế |
| Redis eviction/failover | Cache unavailable được phân loại, fallback đúng |
| 100 thread cùng key trên Caffeine | Loader coalescing trong một JVM |
| 10 JVM cùng key miss | Không giả distributed single-flight |
| Value lớn hơn memory budget | Admission/eviction/GC đúng |
| Thay serializer trong rolling deploy | Không đọc nhầm key schema khác |
| L1 có bản cũ, L2 đã invalidate | Freshness policy giới hạn stale |
| Loader cũ ghi sau invalidation | Version guard/floor khi yêu cầu |
| Redis Cluster `MOVED`/`ASK` | Driver route đúng, không coi là miss |
| DB replica lag | Không trả bản dưới `minRevision` |

**Không chỉ mock `CacheManager` trả value rồi coi như đã test Redis/Caffeine.** Mock hữu ích để test logic phối hợp, nhưng TTL thật, serializer, proxy, connection timeout và Cluster routing cần **integration test provider thật hoặc môi trường đại diện**.

## 33. Ví dụ test đếm lượt gọi repository

Mã minh họa dùng Spring Boot test và repository mock:

```java
@SpringBootTest
class SpringCacheIntegrationTest {

    @Autowired ProductCardReader reader;
    @MockBean ProductRepository repository;

    @Test
    void repeatedReadUsesCache() {
        UUID tenant = UUID.randomUUID();
        UUID product = UUID.randomUUID();

        ProductCard value = new ProductCard(product, "Balo", 250000L);
        when(repository.findCard(tenant, product))
            .thenReturn(Optional.of(value));

        assertEquals(value, reader.read(tenant, product));
        assertEquals(value, reader.read(tenant, product));

        verify(repository, times(1)).findCard(tenant, product);
    }
}
```

Mẫu sử dụng `@MockBean` là cách quen thuộc trong nhiều phiên bản Spring Boot; ở các phiên bản mới có thể có API replacement khác. Phải chọn annotation mocking phù hợp với **phiên bản đang chạy**. Đảm bảo test tạo cache mới hoặc key unique để không bị ô nhiễm giữa các test.

Test này xác minh caching trên đường proxy nếu bean được Spring quản lý và interceptor đã bật, nhưng **không chứng minh**:

- Dữ liệu không stale sau writer commit.
- Redis Cluster hoạt động đúng trong failover.
- Multi-JVM invalidation lan đủ.
- Đã dùng provider đúng như production nếu test profile khác.
- API cuối vẫn kiểm tra authorization.

Cần thêm test TTL, event after-commit và fault injection để có độ tin cậy toàn hệ thống.

## 34. Tình huống tổng hợp: chọn Spring abstraction hay dùng API provider trực tiếp?

Giả sử có ba vùng dữ liệu:

| Region | Mục tiêu | Chính sách gợi ý |
| --- | --- | --- |
| `catalogCard` | Value nhỏ, rất nóng, đổi vài lần/giờ | Caffeine local, TTL/hard deadline phù hợp |
| `productDetail` | Value lớn hơn, nhiều JVM cùng dùng | Redis shared, TTL/serializer/schema key |
| `checkoutQuote` | Giá cuối có hạn và cần bảo đảm ở giao dịch | Quote/nguồn có thẩm quyền; cache chỉ hint khi cho phép |

### Khi nào annotation đủ?

`@Cacheable` thường hợp lý khi:

- Method là phép đọc pure theo tham số key.
- Nguồn loader có chi phí đủ lớn so với cache.
- Cache key và null semantics đơn giản.
- TTL/invalidation provider đáp ứng freshness.
- Không cần custom CAS/fencing hoặc luồng nhiều tầng phức tạp.
- Dễ integration-test đúng Spring proxy behavior.

### Khi nào dùng adapter/API tường minh?

Có thể tốt hơn khi:

- Cần **L1→L2→source** với promotion/admission.
- Cần `minRevision`/source revision guard cho từng request.
- Phải giữ `hardExpiresAt` xuyên tầng.
- Có nhiều trạng thái `FOUND/NOT_FOUND/UNAVAILABLE`.
- Cần custom single-flight/distributed coordination.
- Phải phân loại lỗi Redis để bounded fallback.
- Muốn kiểm soát việc ghi cache tương ứng transaction commit và CDC event.

**Không có quy tắc “luôn dùng annotation” hoặc “luôn tránh annotation”.** Lựa chọn dựa trên độ phức tạp của cache semantics và khả năng test.

## 35. Quy trình triển khai an toàn với Spring Cache

### Giai đoạn 1 — định nghĩa hợp đồng

- Dữ liệu nguồn là gì, ai có quyền đọc?
- Độ mới tối đa được chấp nhận là bao nhiêu?
- Cache theo tenant, actor, locale và view version như thế nào?
- Có negative caching không?
- Dữ liệu nào không được quyết định bằng cache hit?

### Giai đoạn 2 — chọn provider và phạm vi

- Caffeine local nếu value nhỏ/hot per JVM.
- Redis shared nếu cần reuse giữa nhiều JVM.
- Không dùng L1 nếu coherence phức tạp hơn lợi ích.
- Nếu hai tầng, xác định một adapter thực sự điều phối L1/L2.

### Giai đoạn 3 — khai báo cache behavior

- `@EnableCaching`/interceptor.
- `@Cacheable` và key strategy.
- `CacheManager` explicit khi nhiều provider.
- TTL/size/eviction theo provider.
- Serializer/versioned namespace khi Redis.
- Null/empty/negative outcome contract.

### Giai đoạn 4 — bảo đảm tính đúng đắn

- Authorization trước cache.
- Invalidation sau commit; event/retry/fan-out đáng tin theo SLO.
- Chặn stale overwrite/fill bằng revision/floor khi cần.
- Không reset tuổi nguồn khi promote L2→L1.
- Fallback/bulkhead khi Redis/nguồn lỗi.

### Giai đoạn 5 — đo và điều chỉnh

- Hit/miss theo cache region/provider.
- Redis GET/s, DB QPS, p95/p99 API.
- Caffeine heap/GC, Redis memory/eviction.
- Cache loader count, error rate, Redis latency/failover.
- Commit-to-visible và security validation.
- Canary + rollback khi thay TTL/serializer/provider.

**Nếu triển khai mới, bắt đầu với kiến trúc đơn giản đáp ứng SLO rồi tăng độ phức tạp theo số đo.** Không biến mọi method đọc thành `@Cacheable` chỉ vì annotation ngắn.

## 36. Những hiểu lầm phổ biến và cách nhận biết

| Hiểu lầm | Vì sao sai | Kiểm chứng đúng |
| --- | --- | --- |
| “Có `@Cacheable` nghĩa là dữ liệu chắc chắn được cache.” | Có thể thiếu interceptor/manager hoặc self-invocation | Test repository call count qua Spring bean |
| “Spring Cache tự đặt TTL.” | TTL nằm ở provider/adapter | Đo expire thật theo region |
| “Caffeine và Redis chỉ khác config.” | Scope, I/O, serialization, failure khác | Đo p99, network, GC và outage |
| “Hai CacheManager tạo L1+L2.” | Không có promotion/invalidation mặc định | Trace từng tầng, test L1 miss/L2 hit |
| “`sync=true` chặn mọi JVM load trùng.” | Không mặc định distributed lock | Test đồng thời nhiều JVM |
| “Cache hit vẫn chạy authorization trong method.” | Method body có thể bị bỏ qua | Test permission revoked khi key hit |
| “`@CacheEvict` chạy sau DB commit.” | Method timing và commit timing khác nhau | Test transaction/event sequencing |
| “Redis là nguồn dữ liệu mới nhất.” | Commit–invalidation gap, failover, stale fill | Đo sourceRevision/commit-to-visible |
| “`null` luôn nghĩa là không có trong DB.” | Có miss, negative, JSON null hoặc lỗi | Explicit outcome type |
| “Cache hit rate cao là đủ.” | Có thể stale/sai tenant/GC quá tải | Đồng đo latency, nguồn, freshness, security |
| “Evict tất cả key cho an toàn.” | Dễ gây cold miss storm/DB overload | Invalidate có mục tiêu + bounded warmup |
| “Redis Cluster hash slot tự tạo transaction xuyên shard.” | Atomicity bị giới hạn theo slot/node | Test CROSSSLOT/transaction contract |

## 37. Bài tập thực hành: catalog trên 12 Spring Boot instance

Hệ thống giả định:

```text
12 Spring Boot API instances
PostgreSQL: dữ liệu có thẩm quyền
Caffeine L1: 15s expireAfterWrite, 64 MiB weight/JVM
Redis L2: 60s TTL, shared
Spring Cache @Cacheable: dùng cho catalog summary

Traffic:
  10.000 GET/s
  85% hit Caffeine
  90% trong L1 miss hit Redis L2

Yêu cầu:
  Cache key phân biệt tenant + product + locale + schemaVersion
  Product summary có freshness SLO
  Giá cuối lúc checkout xác minh tại nguồn
  Redis lỗi không được làm DB quá tải

Sự cố cần kiểm thử:
  Writer commit product rev18
  Một JVM vẫn có Caffeine rev17
  Một reader đã đọc rev17 trước commit rồi trả chậm
  Redis tạm timeout/Cluster redirect
```

### Câu hỏi

1. Spring Cache chịu trách nhiệm gì và Caffeine/Redis chịu trách nhiệm gì trong hệ thống này?
2. `CacheManager.getCache("productCard")` trả về cái gì? Có đảm bảo đó là Redis không?
3. Nếu có hai `CacheManager` bean, làm sao chọn đúng provider cho một method?
4. Vì sao hai manager không tự tạo L1→L2?
5. Khi `@Cacheable` hit, thân method có chạy không? Điều đó tác động authorization ra sao?
6. Với `@CacheEvict` trong method transaction, có được mặc định event luôn phát **sau COMMIT** không?
7. TTL 15s của Caffeine và 60s của Redis có bảo đảm tuổi nguồn không vượt 60s khi promote không?
8. Khi reader rev17 điền cache sau khi rev18 đã commit/evict, rủi ro gì?
9. Nếu Spring có `@Cacheable(sync=true)`, tổng 12 JVM có chắc chỉ chạy một DB load không?
10. Một `ProductCard` 200 KiB, được đọc một lần trên mỗi JVM, có đáng nạp lên L1 không?
11. `Optional.empty()` và Redis nil có phải một ý nghĩa không?
12. Chọn key thế nào để tenant-A và tenant-B cùng product ID không chia nhầm entry?
13. Nếu Redis timeout và code trả `null`, API có thể đưa ra kết luận sai gì?
14. Để đếm hit rate toàn hệ thống, cần tổng hợp từ những nguồn metrics nào?
15. Nếu chuyển Caffeine sang Redis, phải kiểm tra thêm serializer, key bytes và failure mode nào?

### Gợi ý phép tính

Với tổng 10.000 GET/s, 85% hit L1:

\[
Q_{L2}=10.000\times0{,}15=1.500\ \text{GET/s}
\]

Trong số đó 90% hit L2; nguồn nhận khoảng:

\[
Q_{\text{source}}\approx1.500\times0{,}10=150\ \text{loads/s}
\]

Đây là mô hình đơn giản hóa, không tính refresh, retry, duplicate loader và multi-key. Nếu Redis outage, **1.500 lượt/s** có thể cố bypass xuống DB nếu không có source bulkhead. Cần kiểm soát theo ngân sách DB thực tế, không chỉ bật cache annotation.

**Freshness:** nếu L2 nạp rev17 ở T=0 và L1 copy ở T=55, L1 TTL=15s có thể phục vụ tới T=70, dù L2 hết hạn ở T=60. Phải giữ `hardExpiresAt`/source revision xuyên tầng nếu policy đòi hạn nguồn.

**Authorization:** kiểm tra trước cached reader, không chỉ trong thân method. **Transaction:** invalidation sau commit với retry/durable event tùy SLO. **Provider:** chọn rõ Caffeine/Redis, versioned key/serializer và kiểm nghiệm thống kê thực.

### Checklist nghiệm thu

- [ ] Hiểu Spring Cache là abstraction, không phải Redis/Caffeine engine.
- [ ] Phân biệt `Cache`, `CacheManager`, `CacheResolver` và cache provider.
- [ ] Bật caching interceptor và test qua Spring bean/proxy.
- [ ] Biết khi nào `@Cacheable` bỏ qua thân method.
- [ ] Key phản ánh tenant, locale, role/view và schema version khi ảnh hưởng kết quả.
- [ ] Authorization vẫn chạy trên cache hit.
- [ ] Có `CacheManager` chỉ định rõ khi nhiều provider.
- [ ] Không coi `CompositeCacheManager` tự tạo tiering.
- [ ] TTL/expiration/eviction được cấu hình và test trên đúng provider.
- [ ] Null/empty/negative/miss/unavailable được phân biệt.
- [ ] Có thiết kế transaction commit → invalidation phù hợp.
- [ ] Có source revision/hard deadline/version guard khi cần.
- [ ] `sync=true` được kiểm thử theo phạm vi provider.
- [ ] Có backpressure/timeout/fallback khi Redis lỗi.
- [ ] Có serializer/schema version khi dùng Redis.
- [ ] Đo hit/miss, DB QPS, API p99, Redis network, Caffeine heap/GC và freshness.
- [ ] Có integration test self-invocation, multi-instance, failover và stale fill.

## Kết luận

**Spring Cache cung cấp lớp trừu tượng cho phép ứng dụng khai báo cache ở mức phương thức thông qua `@Cacheable`, `@CachePut`, `@CacheEvict`, cùng các giao diện `Cache` và `CacheManager`.** Spring quyết định cách intercept lời gọi, chọn key/cache và có thể bỏ qua thân method khi hit; **Caffeine, Redis hoặc provider khác** mới thực sự lưu value, quản lý TTL/eviction, bộ nhớ, network và failure mode.

Sự tách lớp này giúp code dễ thay thế engine hơn, nhưng **không xóa bỏ tính chất vật lý và rủi ro nhất quán của từng provider**. Caffeine là local per JVM; Redis là remote shared; hai manager không tự hình thành L1/L2; cache hit không tự kiểm tra quyền trong thân method; cache eviction không tự thành thao tác sau commit bền vững. Một hệ thống DATA_CACHING đáng tin phải kết hợp **cache key đúng scope, TTL, invalidation, version guard, nguồn có thẩm quyền, chống stampede và quan sát hit/miss–latency–tải nguồn–độ mới** để bảo đảm Spring Cache thực sự giúp tăng hiệu năng mà vẫn giữ tính đúng đắn.
