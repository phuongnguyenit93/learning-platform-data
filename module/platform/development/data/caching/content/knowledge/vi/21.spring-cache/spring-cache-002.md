# CacheManager, Cache và cách ánh xạ tên vùng cache

> **Chương:** Spring Cache  
> **Module:** `DATA_CACHING`

## 1. Một tên `products` thực sự trỏ đến đâu?

Một dịch vụ Spring Boot có phương thức:

```java
@Cacheable(cacheNames = "products", key = "#p0")
public ProductView findProduct(String productId) {
    return repository.loadProduct(productId);
}
```

Đoạn code ngắn này **không nói dữ liệu nằm ở đâu**. Cùng tên `products` có thể được thực thi bằng:

- **Caffeine trong heap của một JVM**;
- **Redis** dùng chung cho nhiều instance;
- một cache provider khác triển khai abstraction của Spring;
- hoặc một vùng cache được truy xuất qua `CacheManager` do ứng dụng tự cấu hình.

Nếu dùng `CaffeineCacheManager`, vùng `products` có thể là một Caffeine cache local. Nếu dùng `RedisCacheManager`, cùng vùng logic `products` thường được ánh xạ thành các Redis keys có tiền tố theo tên vùng, chẳng hạn `products::P42` theo cấu hình mặc định thường gặp. Hai vùng này **không tự đồng bộ với nhau**, mặc dù tên logic trùng.

Để không nhầm cách Spring Cache hoạt động, cần trả lời ba câu hỏi:

1. Annotation `@Cacheable(cacheNames = "products")` **chọn tên vùng cache** theo cách nào?
2. **`CacheManager` nào** chịu trách nhiệm trả ra `Cache` của vùng đó?
3. `Cache` nhận key/value rồi **lưu vật lý ở đâu, với TTL/eviction/serialization và invalidation thế nào?**

Đây chính là chủ đề của bài học: **CacheManager, Cache và cách ánh xạ tên vùng cache**.

Trong module **DATA_CACHING**, chúng ta học giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và đo hiệu quả với **Caffeine, Redis, Spring Cache**. Một tên vùng cache đúng là bước đầu; thiết kế còn phải làm rõ scope dữ liệu, nơi lưu, độ mới, khả dụng và chi phí.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các vai trò `CacheManager`, `Cache`, `CacheResolver` và `@Cacheable`.
2. Giải thích luồng **Spring proxy → chọn vùng → lookup key → hit/miss → loader → put**.
3. Mô tả cách `cacheNames` ánh xạ tới Caffeine local, Redis remote và các cache regions riêng.
4. Phân biệt **tên vùng logic** với **Redis key prefix**, database, tenant và Redis Cluster hash slot.
5. Cấu hình nhiều vùng cache, TTL, maximum size/weight và key generation phù hợp.
6. Chọn CacheManager khi ứng dụng có nhiều backend mà không tạo xung đột/nhầm provider.
7. Thiết kế eviction, cache update, negative caching và invalidation mà không giả định có transaction DB–cache.
8. Viết integration tests, quan sát cache hit/miss/TTL và xử lý các lỗi tự gọi method, serialization, namespace migration.

## 2. Mô hình tư duy: vùng logic trước, backend sau

Spring Cache cung cấp **abstraction** cho việc sử dụng cache. Hai interface trung tâm:

- `org.springframework.cache.CacheManager`: tìm/trả một vùng cache theo **tên**.
- `org.springframework.cache.Cache`: thực hiện thao tác trên **entry có key**, ví dụ `get`, `put`, `evict`, `clear`.

Một vùng, hay **cache region**, là tập các entry được quản lý dưới cùng một tên logic như `products` hoặc `categories`.

```mermaid
flowchart TB
    API[ProductController] --> S[ProductService.findProduct]
    S --> A[Spring cache interceptor]
    A --> R[Chọn CacheManager / CacheResolver]
    R --> M[CacheManager.getCache products]
    M --> C[Cache products]
    C --> P{Backend do CacheManager cấu hình}
    P --> CF[Caffeine local JVM]
    P --> RD[Redis remote]
    P --> O[Provider khác]
    A -->|Cache miss| DB[(Repository / nguồn có thẩm quyền)]
```

**Đường trong sơ đồ biểu diễn các khả năng cấu hình, không phải tự động ghi đồng thời vào cả ba backend.** Tại một invocation cụ thể, resolver/manager và cache configuration quyết định những vùng cache nào được dùng.

### 2.1. Vì sao Spring không tự chọn Caffeine hay Redis?

`@Cacheable` diễn tả **ý định sử dụng cache** của phương thức. Nó không có đủ thông tin để quyết định:

- dùng memory local hay Redis remote;
- dữ liệu cần chia sẻ qua bao nhiêu JVM;
- TTL 30 giây hay 10 phút;
- giới hạn RAM/eviction theo nhóm key;
- loại serializer của value;
- có được dùng negative cache hoặc stale result không.

Những quyết định này nằm ở **CacheManager, provider configuration** và quy tắc nghiệp vụ. Spring Cache cho phép thay đổi cách triển khai mà không cần viết lại mọi method, **nhưng không làm biến mất giới hạn của provider**.

## 3. Hợp đồng của `CacheManager`

Interface `CacheManager` chủ yếu cung cấp hai khái niệm:

```java
// Chữ ký khái niệm của org.springframework.cache.CacheManager:
Cache getCache(String name);
Collection<String> getCacheNames();
```

Không cần tự khai báo lại interface khi dùng Spring. `getCache("products")` tìm đối tượng `Cache` cho vùng `products`; `getCacheNames()` cung cấp các tên vùng manager đang biết.

### 3.1. Các lưu ý quan trọng

1. **Một CacheManager có thể quản lý nhiều vùng**: `products`, `categories`, `productSearch`.
2. **Tên vùng không phải tên table** trong DB và không nhất thiết là một Redis key đơn.
3. `getCache(name)` **có thể trả `null`** khi tên không có hoặc manager không cho phép tạo động.
4. Một số manager **tạo cache động khi lần đầu gọi tên mới**, số khác chỉ cho phép danh sách cố định đã đăng ký.
5. `getCacheNames()` mô tả những vùng manager đang quản lý/biết đến; **không phải số lượng entry** và không chắc liệt kê mọi tên có thể tạo động trong tương lai.
6. Hai `CacheManager` khác nhau có thể cùng có vùng tên `products` nhưng **trỏ tới backend hoặc namespace khác**.

### 3.2. Ví dụ phân vùng theo chức năng

| Tên vùng | Dữ liệu | Mục tiêu | Policy minh họa |
| --- | --- | --- | --- |
| `productViews` | View sản phẩm theo tenant, locale | Giảm query catalog | TTL 2 phút, cache local nếu phù hợp |
| `categories` | Danh mục ít thay đổi | Hit cao, giảm latency | TTL 30 phút, invalidation khi sửa |
| `productSearch` | Kết quả tìm kiếm | Tránh query nặng, key nhiều biến | TTL 20 giây, bounded admission |
| `pricingPreview` | Giá tham khảo | Đọc nhanh, chấp nhận độ trễ hạn chế | TTL ngắn, version/freshness check |
| `negativeProductLookup` | ID đã xác minh không tồn tại | Giảm cache penetration | TTL 10 giây, xóa khi tạo sản phẩm |

Các TTL trên là **giả định để học cách cấu hình**, không phải khuyến nghị cho mọi nghiệp vụ. **Giá chốt thanh toán, quyền truy cập và tồn kho** thường đòi kiểm tra nguồn có thẩm quyền hoặc cơ chế consistency nghiêm ngặt hơn.

### 3.3. “Region” không đồng nghĩa security boundary

Đặt `products` và `pricingPreview` vào hai cache names không tự tạo ACL, cách ly tenant hoặc encryption. Nếu cache key thiếu tenant, user/locale hoặc scope quyền, entry có thể bị tái sử dụng sai dù tên vùng được chọn đúng.

Tên vùng giúp phân loại **policy, metric và namespace**, không thay thế authorization.

## 4. Hợp đồng của `Cache`: entry key/value và thao tác

Interface `org.springframework.cache.Cache` cung cấp các thao tác phổ biến:

```java
// Trích ý tưởng API, bỏ qua các overload/return types khác:
cache.get(key);             // Cache.ValueWrapper hoặc null
cache.get(key, ValueType.class);
cache.put(key, value);
cache.evict(key);
cache.clear();
```

### 4.1. Kết quả `get` không chỉ đơn giản là một value

Với `Cache.get(Object key)`, Spring sử dụng `Cache.ValueWrapper` để phân biệt:

- **Không có entry:** wrapper là `null`.
- **Có entry chứa giá trị null theo provider/policy:** wrapper tồn tại, nhưng `wrapper.get()` có thể là `null`.
- **Có entry chứa object:** wrapper có value.

Không phải mọi provider đều cho phép cache null. Một số adapters có chế độ hỗ trợ null bằng một marker nội bộ; các manager có thể được cấu hình **không cache null values**.

```java
Cache products = cacheManager.getCache("products");
if (products == null) {
    throw new IllegalStateException("Unknown cache region: products");
}

Cache.ValueWrapper wrapped = products.get("tenantA:P42");
if (wrapped == null) {
    // Cache miss.
} else {
    Object cachedValue = wrapped.get();
    // Có entry; cachedValue còn có thể là null nếu policy cho phép.
}
```

**Cache miss không đồng nghĩa product không tồn tại.** Nó có thể do TTL, eviction, invalidation, key mismatch, cache lỗi hoặc chưa warm. Muốn cache 404/NOT_FOUND phải mô hình negative result có chủ đích.

### 4.2. Atomic loading là khả năng phụ thuộc provider

Một số thao tác như `Cache.get(key, Callable<T> valueLoader)` hỗ trợ mô hình lấy hoặc nạp value khi miss. Mức độ đồng bộ concurrent loader cho cùng key **phụ thuộc implementation của Cache provider**.

Không mặc định tất cả `CacheManager` có distributed single-flight. Caffeine có thể phối hợp load trong một JVM, nhưng hai JVM dùng hai vùng local trùng tên vẫn có thể cùng tải `P42` từ nguồn.

### 4.3. `getNativeCache()` dùng để làm gì?

`Cache.getNativeCache()` cho phép truy cập cache implementation phía dưới khi thực sự cần:

- với Caffeine, có thể truy cập native cache để đọc stats/policy nếu adapter cung cấp;
- với Redis, không nên giả định nó trả cùng một kiểu Java hoặc một object trong JVM giống Caffeine.

**Tránh để code nghiệp vụ phụ thuộc sâu vào native cache** nếu muốn giữ abstraction có thể đổi provider. Dùng native API trong adapter/infrastructure có kiểm soát.

## 5. Luồng chạy của `@Cacheable` từ request đến vùng cache

Giả sử service được Spring quản lý và caching đã được bật.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#p0")
    public ProductView find(ProductKey key) {
        return repository.loadView(key);
    }
}
```

`ProductKey`, `ProductView` và `ProductRepository` là các kiểu ứng dụng. Ví dụ này phù hợp với provider local hỗ trợ key object bất biến; nếu Redis được sử dụng, cần quy tắc chuyển key sang chuỗi Redis ổn định, sẽ xét ở phần sau.

### 5.1. Một lượt cache hit

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring Cache Interceptor
    participant M as CacheManager
    participant K as Cache productViews
    participant R as Repository
    C->>P: find(ProductKey)
    P->>M: getCache("productViews")
    M-->>P: Cache productViews
    P->>K: get(cacheKey)
    K-->>P: Cache hit ProductView
    P-->>C: Trả cached ProductView
    Note over R: Không gọi repository ở lượt hit
```

### 5.2. Một lượt cache miss

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring Cache Interceptor
    participant M as CacheManager
    participant K as Cache productViews
    participant R as Repository
    C->>P: find(ProductKey)
    P->>M: getCache("productViews")
    M-->>P: Cache productViews
    P->>K: get(cacheKey)
    K-->>P: Miss
    P->>R: Chạy method body / repository.loadView
    R-->>P: ProductView v8
    P->>K: put(cacheKey, ProductView v8)
    P-->>C: Trả ProductView v8
```

**Đây là mô hình khái niệm**. Spring cache interceptor còn xét `condition`, `unless`, lỗi provider, `sync` và các annotation khác. Nếu method body có nhiều downstream calls, miss có thể tạo nhiều origin calls; không suy **một miss = một SQL query**.

### 5.3. Tên vùng được quyết định lúc nào?

Ở mức annotation `@Cacheable(cacheNames = "productViews")`, Spring xác định tên logic từ metadata của operation. `CacheResolver` (hoặc cấu hình resolver mặc định dựa trên `CacheManager`) tìm cache thích hợp. `KeyGenerator` hoặc SpEL `key` quyết định **entry key bên trong vùng**.

Hai trục khác nhau:

```text
cacheName = "productViews"           // Chọn vùng
entryKey  = ProductKey("A", "P42")   // Chọn entry

identity của cache lookup ≈ (selectedCacheInstance, entryKey)
```

Không viết code chỉ dựa vào entry key mà bỏ qua vùng, vì `productViews` và `pricingPreview` có thể dùng cùng ID `P42` nhưng chứa **dữ liệu khác kiểu và khác policy**.

## 6. Ánh xạ cache name với Caffeine: vùng local trong mỗi JVM

### 6.1. Ví dụ cấu hình `CaffeineCacheManager`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
@EnableCaching
public class LocalCacheConfig {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productViews", "categories"
        );
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
        );
        return manager;
    }
}
```

Trong ví dụ:

- `productViews` và `categories` là **hai vùng cache logic** do cùng manager tạo.
- Mỗi vùng có **native Caffeine cache** riêng; value trong `productViews` không tự xuất hiện trong `categories`.
- Builder cấu hình chung `maximumSize(20_000)` và `expireAfterWrite(2m)` được áp cho mỗi vùng theo cách cấu hình của manager, **không phải quota tổng 20.000 entry cho cả hai vùng**.
- `recordStats()` bật thống kê để phân tích hit/miss/load/eviction theo provider.
- Tên vùng ở cấu hình này được chỉ định rõ; nếu method tham chiếu tên không được đăng ký, việc resolve có thể thất bại thay vì tạo region tùy ý.
- Mỗi JVM có một manager/cache instance riêng theo Spring application context; đây **không phải** Caffeine phân tán.

### 6.2. Static names và dynamic names

Một số `CacheManager`, bao gồm cấu hình thường dùng của `CaffeineCacheManager`, hỗ trợ:

- **Static mode:** đăng ký trước tên các vùng, chỉ những tên đó hợp lệ.
- **Dynamic mode:** tạo vùng cache khi lần đầu được yêu cầu theo tên chưa từng có.

| Cách quản lý tên | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Danh sách cố định | Bắt lỗi gõ sai `products`/`product` sớm; cấu hình rõ | Thêm vùng mới phải cập nhật config |
| Tạo động | Thuận tiện với số vùng biến đổi hợp lệ | Typo trong annotation có thể âm thầm tạo vùng mới; tăng vùng và memory |

Trong dịch vụ sản xuất có các cache names biết trước, **nên ưu tiên tên được kiểm soát rõ**. Đừng tạo vùng động theo từng user, productId hay requestId: **tên vùng** không phải chỗ chứa cardinality của entry key.

### 6.3. Hai vùng cần TTL khác nhau thì sao?

Ở ví dụ cấu hình một builder chung, cả `productViews` và `categories` có policy giống nhau. Nếu `categories` cần TTL 30 phút còn `productViews` 2 phút, có thể:

- cấu hình **native caches riêng từng vùng** trong CaffeineCacheManager khi API/version hỗ trợ;
- hoặc phân vùng theo các CacheManagers được cấu hình riêng và chọn đúng manager ở operation;
- hoặc dùng abstraction/adapters rõ ràng hơn nếu cần per-entry policy.

**Không đổi `cacheNames` đơn thuần rồi kỳ vọng Spring tự biết TTL của từng tên.** Phải xem provider configuration và cách vùng được tạo.

### 6.4. Tên trùng ở hai JVM

```text
JVM A: CaffeineCacheManager → productViews → P42 v7
JVM B: CaffeineCacheManager → productViews → P42 v8
```

Hai vùng cùng tên **không tự chia sẻ entry**, không có replication log, không tự broadcast invalidation. Nếu DB đổi, JVM A có thể còn v7 đến khi TTL, event hoặc version guard loại entry.

## 7. Ánh xạ cache name với Redis: vùng logic thành Redis keys

Với `RedisCacheManager`, tên vùng được sử dụng để **định danh nhóm key** trong Redis theo cache writer/configuration. Một quy tắc tên thường gặp là:

```text
logical cacheName = "productViews"
logical entryKey  = "tenantA:P42"

physical Redis key ≈ "productViews::tenantA:P42"
```

Chữ `≈` có nghĩa **phụ thuộc cấu hình**. Prefix, key conversion, serializer và version Spring Data Redis có thể làm full key khác. Không suy full key chỉ từ annotation mà không kiểm tra cấu hình thực tế.

### 7.1. Ví dụ `RedisCacheManager` với TTL theo vùng

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

import java.time.Duration;
import java.util.Map;

@Configuration
@EnableCaching
public class RedisCacheConfig {

    @Bean
    CacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productViews",
                defaults.entryTtl(Duration.ofMinutes(2)),
                "categories",
                defaults.entryTtl(Duration.ofMinutes(30))
            ))
            .build();
    }
}
```

Ví dụ dùng API Spring Data Redis phổ biến, cần **dependency, imports, cấu hình authentication/TLS/connection pooling và phiên bản tương thích**. Những TTL chỉ để minh họa. `entryTtl` áp policy expiration theo cache configuration; implementation thực tế đặt expiry cùng write qua Redis adapter tương ứng.

**Điều cần nhớ:**

- `productViews` và `categories` có thể **cùng Redis deployment** nhưng khác tiền tố key và TTL.
- Hai vùng không nhất thiết là **hai Redis databases, hai Redis shards, hai servers hoặc hai ACL scopes**.
- Cấu hình riêng tên vùng giúp policy rõ hơn; không tạo replica hay tính nhất quán mạnh.
- `disableCachingNullValues()` tắt lưu null cho các vùng dùng config đó; nếu cần negative caching, hãy thiết kế explicit result type hoặc policy riêng.
- Với Redis Cluster, mỗi full Redis key được băm vào slot; **tên cache không tự tạo slot độc lập**.

### 7.2. Redis namespace không phải database

```text
productViews::tenantA:P42
categories::tenantA:C1
productSearch::tenantA:q=phone
```

Ba key có prefix khác nhau nhưng có thể cùng Redis instance và chia chung `maxmemory`, eviction policy, CPU và network. Vùng logic là **namespace**, không phải đơn vị cô lập tài nguyên có quota cứng.

Trong Redis Cluster, các key trên có thể nằm ở các hash slots khác nhau. Muốn multi-key same-slot phải thiết kế **full Redis key/hash tag** phù hợp. Cache region name không tự xử lý `CROSSSLOT`.

### 7.3. Đừng tắt prefix một cách tùy tiện

Nếu bỏ tiền tố cache name, cùng key logic `P42` ở hai vùng có thể trở thành **cùng một Redis key vật lý**:

```text
productViews + P42 → P42
pricingPreview + P42 → P42
```

Khi đó cache này có thể ghi đè cache khác, dẫn tới **sai kiểu value, sai TTL hoặc lộ dữ liệu**. Nếu buộc thay prefix, cần quy tắc namespace ổn định và kiểm thử collision/migration trước khi triển khai.

### 7.4. Serializer là một phần của ánh xạ

Một Java `ProductKey` có thể trông như `ProductKey[tenant=A, id=P42]` khi gọi `toString()`, nhưng không được xem đó là một serialization contract lâu dài. Trong Redis:

- Key phải được chuyển thành **chuỗi/bytes ổn định giữa phiên bản ứng dụng**.
- Value cần serializer phù hợp (JSON, binary, JDK serialization hoặc schema khác).
- Hai service cùng dùng vùng/tên key mà serializer khác có thể không đọc được value.
- Thay schema value có thể cần **versioned namespace/key và migration**.

**Tách rõ “cache name” và “cache entry key”:** đổi một trong hai sẽ đổi identity/đường lookup, có thể gây cold misses hoặc để lại old keys.

## 8. Xây entry key đúng: tenant, locale, schema và phiên bản

Giả sử một sản phẩm có bản dịch và giá khác nhau theo tenant. Cache key `#productId` là chưa đủ.

Một immutable key trong Java:

```java
record ProductKey(String tenantId, String locale, String productId) {}
```

Với Caffeine, một record như vậy có `equals/hashCode` theo các trường, phù hợp cho local cache:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

Với Redis, nên có **canonical key string** rõ ràng và được kiểm tra:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0.tenantId() + ':' + #p0.locale() + ':' + #p0.productId() + ':v2'"
)
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

Đoạn SpEL minh họa khi các thành phần ID đã có định dạng an toàn và không thể chứa dấu phân cách tùy ý. Với dữ liệu có ký tự đặc biệt, hãy dùng **KeyGenerator/canonical encoder** kiểm soát escaping, normalization, độ dài và validation để tránh collision.

### 8.1. Mặc định `KeyGenerator` có làm đủ không?

Trong Spring Cache, `SimpleKeyGenerator` thông thường:

- Không tham số: tạo một key sentinel.
- Một tham số non-null: dùng chính tham số đó.
- Nhiều tham số: tạo `SimpleKey` chứa các tham số.

Đây là mặc định thuận tiện, nhưng không bảo đảm đã bao gồm **tenant từ security context, locale, schema version, currency hoặc permission scope** nếu chúng không nằm trong tham số method. Mỗi cache region cần một **hợp đồng key** được định nghĩa rõ.

### 8.2. `#p0` khác `#result`

`#p0` tham chiếu tham số đầu tiên của method, thường ổn định hơn tên tham số SpEL nếu Java compilation không giữ metadata tên tham số. `#result` chỉ có ở những thời điểm/ngữ cảnh annotation mà **kết quả đã được tính**, ví dụ một số trường hợp `unless`/`@CacheEvict` after invocation.

Không sử dụng `#result` làm lookup key của `@Cacheable` nếu operation cần tìm key **trước khi chạy method**.

### 8.3. Cache name cũng cần version khi đổi schema

```text
productViewsV1::tenantA:P42
productViewsV2::tenantA:P42
```

Tách vùng theo schema version có thể làm rollout an toàn hơn, nhưng chi phí là **hai bộ cached keys** cùng tồn tại, giảm hit rate sau đổi version và cần cleanup/TTL cho old namespace. Chọn version ở cacheName hay key phụ thuộc policy migration và sự chia sẻ giữa services.

## 9. Nếu ứng dụng có nhiều `CacheManager`

Một ứng dụng có thể muốn:

- `CaffeineCacheManager` cho `productViewsLocal`;
- `RedisCacheManager` cho `sharedProductViews`;
- hoặc các managers khác cho nhu cầu đặc thù.

Điểm cần tránh: **cùng một tên vùng ở hai managers không cho Spring biết tự chọn cái nào**.

### 9.1. Chọn theo tên bean ở annotation

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productViewsLocal",
    key = "#p0"
)
public ProductView getLocal(ProductKey key) {
    return repository.loadView(key);
}

@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "sharedProductViews",
    key = "#p0.tenantId() + ':' + #p0.productId()"
)
public ProductView getShared(ProductKey key) {
    return repository.loadView(key);
}
```

Giả định ứng dụng đã có beans với các tên `localCacheManager` và `redisCacheManager` tương ứng. `cacheManager` trên annotation giúp chỉ định manager cụ thể cho operation, không phải chuyển value từ Caffeine sang Redis.

### 9.2. Khi không chỉ định manager?

Spring Cache cần một **manager mặc định có thể xác định được** hoặc cấu hình resolver rõ ràng. Khi có nhiều `CacheManager`, dùng cách phù hợp như:

- một manager được chọn làm mặc định theo cấu hình Spring/Boot;
- `@Primary` khi cơ chế chọn bean phù hợp;
- cấu hình caching qua `CachingConfigurer`;
- hoặc khai báo `cacheManager = "..."` cho từng operation quan trọng.

Tránh dựa vào thứ tự ngẫu nhiên của beans để chọn cache backend. Một deployment có thêm RedisCacheManager rồi vô tình đổi manager được chọn có thể dẫn tới **cold cache, sai serializer, khác TTL và tăng DB QPS**.

### 9.3. `CacheResolver` dùng khi nào?

`CacheResolver` giúp chọn **tập các Cache instances** cho operation dựa trên context (method, arguments, routing policy...). Ví dụ một số nhóm dữ liệu cần local, nhóm khác remote.

Tuy nhiên resolver không nên biến thành logic tùy tiện dễ làm cùng một key lúc đọc ở local, lúc ghi ở Redis mà không có quy tắc.

`cacheManager` và `cacheResolver` trong một cache operation thể hiện **hai cách chỉ định nơi resolve**; không nên cấu hình cả hai đối nghịch rồi mong Spring tự đoán. Nếu dùng resolver tùy biến, phải kiểm thử đường đọc/ghi/eviction nhất quán ở mọi nhánh.

### 9.4. `CompositeCacheManager` không phải L1 + L2 tự động

`CompositeCacheManager` có thể thử nhiều `CacheManager` theo thứ tự để tìm một vùng cache. Nó **không tự bảo đảm** semantics “tra Caffeine L1, miss thì tra Redis L2, miss nữa mới tra DB, rồi điền cả hai tầng”.

Nếu một manager có khả năng tạo động mọi tên, nó có thể trả cache ngay, khiến manager phía sau **không bao giờ được hỏi** cho vùng đó. Khi muốn L1/L2 đúng nghĩa, cần thiết kế **multi-tier Cache adapter**/read path, TTL, invalidation, refill và observability riêng.

## 10. `@CacheConfig` và quy ước tên vùng ở cấp class

Nếu nhiều method cùng dùng một vùng, `@CacheConfig` giúp khai báo mặc định tại class:

```java
@Service
@CacheConfig(cacheNames = "productViews")
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(key = "#p0")
    public ProductView get(ProductKey key) {
        return repository.loadView(key);
    }

    @CacheEvict(key = "#p0")
    public void invalidate(ProductKey key) {
        // Chỉ minh họa cache operation; không cập nhật DB ở method này.
    }
}
```

Trong ví dụ, `@CacheConfig(cacheNames = "productViews")` cung cấp tên mặc định cho các operation không khai báo riêng `cacheNames`. Một method vẫn có thể override cacheName/manager/key generator theo annotation tương ứng.

**`@CacheConfig` không tạo CacheManager** và không bắt buộc provider có sẵn vùng `productViews`; tên phải resolve được khi operation thực thi.

### 10.1. Quy ước đặt tên được khuyến nghị

Nên chọn quy ước nhất quán trong codebase:

```text
productViews
productSearchResults
categoryTree
missingProductIds
```

Tránh các tên mơ hồ:

```text
default
cache
data
stuff
```

Tên vùng nên phản ánh **loại dữ liệu và policy**, không theo ID từng entry:

```text
SAI: cacheName = "product:" + productId
ĐÚNG: cacheName = "productViews", entryKey = productId có scope phù hợp
```

Với hàng triệu product IDs, tạo hàng triệu cache regions sẽ làm monitoring/configuration/memory rối hơn nhiều so với giữ entry keys bên trong một vùng.

## 11. `@Cacheable`, `@CachePut`, `@CacheEvict` nhìn từ tên vùng

Các annotation thay đổi **khi nào cache được đọc/ghi**, không tự quyết định backend:

| Annotation | Luồng chính | Tác dụng trên cache region |
| --- | --- | --- |
| `@Cacheable` | Kiểm tra cache; hit thì thường không chạy method | Lookup theo cacheName + key; miss thì có thể put |
| `@CachePut` | Chạy method và put kết quả | Cập nhật entry theo cacheName + key |
| `@CacheEvict` | Evict entry hoặc toàn vùng theo option | Xóa key/vùng theo cacheName |
| `@Caching` | Gộp nhiều cache annotations khi cần | Có thể tác động nhiều vùng theo cấu hình |
| `@CacheConfig` | Đặt mặc định cacheName/manager/key generator cấp class | Không trực tiếp đọc/ghi entry |

### 11.1. Cùng tên vùng nhưng key phải tương thích

```java
@Cacheable(cacheNames = "productViews", key = "#p0.productId()")
ProductView get(ProductKey key) { ... }

@CacheEvict(cacheNames = "productViews", key = "#p0")
void invalidate(ProductKey key) { ... }
```

**Đây là một ví dụ sai có chủ đích.** `@Cacheable` lưu dưới key `productId` (String), còn `@CacheEvict` xóa key `ProductKey` (object). Eviction có thể “chạy thành công” nhưng **không xóa đúng entry**.

Sửa bằng cách dùng **cùng cacheName, cùng key generator/SpEL contract và cùng scope** cho đọc/ghi/xóa. Một quy tắc key được tập trung ở adapter/KeyGenerator giúp tránh lỗi hơn so với nhiều biểu thức khác nhau.

### 11.2. `@CachePut` không đồng nghĩa update an toàn

`@CachePut` gọi method để tạo result rồi ghi vào cache. Khi DB cũng thay đổi:

- Transaction DB có thể rollback trong khi cache put đã diễn ra.
- Cache put có thể thất bại sau DB commit.
- Concurrent writer hoặc loader cũ có thể ghi value stale sau value mới.
- Update một vùng không tự evict các vùng phụ thuộc như `productSearchResults`.

**Cần định nghĩa thứ tự commit, invalidation, version guard và fallback.** Đừng coi `@CachePut` như một distributed transaction hay cơ chế đồng bộ mọi cache regions.

### 11.3. `@CacheEvict(allEntries = true)` rất mạnh

```java
@CacheEvict(cacheNames = "productSearchResults", allEntries = true)
public void invalidateSearchCache() {
    // Khi method kết thúc thành công theo policy, yêu cầu xóa cả vùng.
}
```

`allEntries = true` không xóa “chỉ một entry”; nó yêu cầu clear toàn vùng. Với Redis, tùy cache writer/configuration, clear vùng có thể liên quan scan/điều kiện xóa nhiều keys, chi phí lớn và phát sinh miss storm. Với Caffeine local, nó chỉ clear vùng trong JVM hiện tại.

Không dùng clear toàn vùng chỉ vì chưa thiết kế được key invalidation; hãy đánh giá số entry, namespace, source QPS và khả năng hồi phục.

## 12. `condition`, `unless`, `sync` và ảnh hưởng lên mapping

Các option của `@Cacheable` cho phép điều chỉnh quy tắc cache:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    condition = "#p0 != null",
    unless = "#result == null"
)
public ProductView get(ProductKey key) {
    return repository.loadView(key);
}
```

- `condition` được đánh giá **trước** khi quyết định cache invocation; sai điều kiện thì có thể bypass caching.
- `unless` được đánh giá **sau** khi có result để quyết định không lưu entry.
- `sync = true` yêu cầu đồng bộ tính value khi provider hỗ trợ; không tự tạo distributed single-flight.

### 12.1. CacheName đúng nhưng `unless` làm tỷ lệ hit vẫn thấp

Nếu repository trả null cho `P99` và `unless="#result == null"`, kết quả null **không được cache**. Mỗi lần tìm `P99` có thể tiếp tục miss và gọi DB.

Để giảm cache penetration:

- Dùng explicit result wrapper biểu diễn `FOUND`, `NOT_FOUND` và lỗi;
- hoặc cache null nếu provider cho phép và policy TTL phù hợp;
- hoặc tạo vùng negative cache riêng có TTL ngắn hơn.

Không cache **timeout/5xx** như `NOT_FOUND`. Hãy xác định sự khác biệt giữa “DB đã chứng minh không tồn tại” và “nguồn hiện không phản hồi”.

### 12.2. Giới hạn `sync = true`

Trong Spring Cache, `sync = true` có các giới hạn hỗ trợ tùy cache provider, thường yêu cầu **một cache region** cho operation và không kết hợp một số cấu hình như `unless`. Cần kiểm tra phiên bản Spring và provider thực tế. Nó **không** bảo đảm:

- một loader duy nhất trên nhiều JVM dùng Caffeine;
- một loader duy nhất khi hai cacheManagers khác nhau;
- DB–Redis transaction nguyên tử;
- loader cũ không công bố phiên bản stale sau invalidation.

Muốn chống cache stampede toàn hệ thống, phải thiết kế single-flight/coalescing đúng phạm vi, bulkhead giới hạn số loader, TTL jitter/refresh và version guard nếu cần.

## 13. Khi nào một vùng tồn tại và khi nào nó bị mất?

### 13.1. Với Caffeine local

```text
JVM A chạy → CaffeineCacheManager tạo productViews
Load P42 → Caffeine giữ entry
JVM A restart → vùng local được tạo lại, entry cũ mất
JVM B vẫn có CacheManager riêng
```

Một cache region name **không đảm bảo persistence** qua JVM restart. Khi rolling deployment, JVM mới có thể tạo nhiều cold misses, khiến database chịu tải cao đột ngột.

### 13.2. Với Redis remote

```text
App A restart → Redis keys còn hay không tùy TTL, eviction, Redis lifecycle
App B cùng Redis config + namespace → có thể đọc các keys đã ghi
```

Nhưng khả năng chia sẻ phụ thuộc vào:

- Cùng Redis deployment, database/cluster route, cache name prefix.
- Cùng key conversion và serializer/schema.
- Tương thích version dữ liệu và TTL.
- Chính sách đọc primary/replica, replication lag và quyền truy cập.

Redis key có thể hết TTL, bị eviction hoặc mất trong failover; cache region name không làm giá trị bền vững như dữ liệu nguồn.

### 13.3. Vùng có cùng tên qua các deployments

Nếu staging và production cùng dùng một Redis namespace mà không có cách ly đúng, cache keys có thể **va chạm nguy hiểm**. Namespacing theo environment/version có thể giảm nhầm lẫn, nhưng production isolation nên còn dựa trên credentials, network, ACL, deployment/topology và secrets management, không chỉ một chuỗi prefix.

## 14. Invalidation sau cập nhật DB: mapping không giải quyết consistency

Một database transaction cập nhật `P42` từ v7 thành v8. Trong các vùng cache có thể tồn tại:

```text
productViews::tenantA:P42       → v7
productSearchResults::tenantA:q → danh sách có P42 cũ
categoryTree::tenantA:C1        → phụ thuộc quan hệ với P42
```

Evict đúng key `productViews` chưa chắc xóa **các vùng cache phụ thuộc**. Và với Caffeine trong ba JVM, evict local ở JVM A không tự xóa trên JVM B/C.

### 14.1. Một timeline cần quan sát

```mermaid
sequenceDiagram
    participant W as Write service
    participant DB as Database
    participant C as Cache region productViews
    participant A as Request A
    W->>DB: Update P42 v8 trong transaction
    DB-->>W: COMMIT
    W->>C: Evict P42
    A->>C: get P42
    C-->>A: Miss hoặc value theo thời điểm
    A->>DB: Load source P42 v8
    A->>C: Put v8
```

Mô hình bình thường là **DB commit trước rồi invalidation cache**; thực hiện evict trước commit có thể dẫn đến một loader đọc dữ liệu cũ khi transaction chưa commit và repopulate stale.

**Tuy nhiên:** ghi DB thành công rồi cache evict vẫn có **cửa sổ stale** giữa commit và evict; nếu ứng dụng crash ở đó, event có thể mất. Dùng `@CacheEvict` gắn lên một method `@Transactional` không tự bảo đảm cache eviction chỉ thực thi **sau DB commit thành công** trong mọi cách phối hợp AOP/advisor; phải kiểm chứng thứ tự/transaction semantics.

### 14.2. Chiến lược chắc chắn hơn

- Thực hiện invalidation sau commit bằng cơ chế transaction synchronization hoặc event `AFTER_COMMIT` được triển khai/kiểm thử đúng.
- Nếu cần bảo đảm không mất invalidation khi process chết, dùng **transactional outbox**/durable event/replay.
- Gắn **sourceVersion**/generation vào cached value hoặc key để chặn loader/writer cũ.
- Với dữ liệu bắt buộc read-your-writes, dùng min-version, bypass cache hoặc đọc nguồn có thẩm quyền.
- Với cache nhiều tầng, có chính sách phân phối invalidation tới Caffeine L1 và Redis L2; TTL là lớp fallback, không phải chứng minh consistency mạnh.

Không có annotation Spring Cache đơn lẻ nào thay thế toàn bộ giao thức này.

## 15. TTL, eviction và cách đặt policy theo tên vùng

### 15.1. TTL là độ tuổi của **entry**, không phải tuổi của CacheManager

Khi nói vùng `productViews` TTL 2 phút, thường có nghĩa **mỗi entry** được cấu hình hết hạn sau khoảng thời gian tương ứng, tính theo policy provider. Một cache region có thể tồn tại hàng tháng trong process, trong khi các entry bên trong liên tục expire/reload.

### 15.2. Đừng áp một TTL cho mọi vùng

| Vùng | Tần suất cập nhật | Read pattern | Policy minh họa |
| --- | --- | --- | --- |
| `categories` | Thấp | Nhiều lượt đọc lặp | TTL dài hơn, invalidate khi sửa |
| `productViews` | Trung bình | Hot product | TTL vừa, version guard |
| `productSearchResults` | Cao/cardinality lớn | Nhiều one-hit queries | TTL ngắn, bounded size/admission |
| `missingProductIds` | Có thể chuyển từ absent sang present | Đọc lặp ID không có | Negative TTL ngắn, evict sau create |
| `pricingPreview` | Nhạy cảm độ mới | Đọc cao | TTL rất ngắn/bypass theo nghiệp vụ |

Tất cả đều là **giả định có điều kiện**, không có một TTL chuẩn duy nhất. Tăng TTL để cải thiện hit rate có thể làm stale response rate tăng.

### 15.3. Eviction thuộc provider

Caffeine có `maximumSize`/`maximumWeight` và cơ chế eviction local theo cache instance. Redis có `maxmemory`/eviction policy và tài nguyên theo Redis node/instance; một cache region **không tự có RAM quota riêng** chỉ vì được tạo tên mới.

Trong Redis Cluster, các key của một region có thể trải nhiều shards; một shard có thể eviction nhiều dù toàn cụm còn memory. Theo dõi phân bố và hot keys thay vì chỉ nhìn hit rate tổng.

### 15.4. Những trường hợp cacheName đổi TTL không đổi ngay tất cả entry

Thay RedisCacheManager TTL hoặc Caffeine config rồi deploy có thể tác động khác nhau:

- Entry cũ ở Redis có thể vẫn mang thời hạn đã được đặt khi ghi cũ cho tới khi thay/expire.
- Cache local trong JVM mới bắt đầu với cấu hình mới và dữ liệu rỗng.
- JVM cũ có thể tiếp tục dùng config trước trong lúc rollout.
- Những vùng version mới có thể nạp lại toàn bộ key gây cold-start burst.

Kế hoạch rollout phải dựa vào **hành vi provider và lifecycle**, không suy TTL mới áp ngay cho mọi key đang tồn tại.

## 16. Các lỗi thường gặp khi chọn sai tên vùng

### 16.1. Typo tạo vùng khác

```java
@Cacheable(cacheNames = "productViews", key = "#p0") // đúng
ProductView find(ProductKey key) { ... }

@CacheEvict(cacheNames = "productsViews", key = "#p0") // sai: thừa s
void invalidate(ProductKey key) { ... }
```

Hệ quả:

- Với manager static, có thể nhận lỗi do không tìm được vùng.
- Với manager tạo vùng động, `productsViews` có thể được tạo thành một vùng khác, evict chạy **nhưng không xóa entry** trong `productViews`.

Giải pháp: định nghĩa tên vùng tập trung như constants, có test xác minh, hạn chế dynamic region names.

### 16.2. Cùng cacheName nhưng hai managers

```text
localCacheManager  → productViews (Caffeine)
redisCacheManager  → productViews (Redis)
```

Spring không tự copy entries giữa hai vùng. Nếu một method `@Cacheable(cacheManager="localCacheManager")` và một method `@CacheEvict(cacheManager="redisCacheManager")` cùng dùng `productViews`, invalidation **không tới đúng vùng chứa entry**.

### 16.3. Trùng key khi thay prefix

`productViews::tenantA:P42` và `pricingPreview::tenantA:P42` an toàn ở namespace riêng nếu serialization và scope phù hợp. Tắt prefix khiến cả hai thành `tenantA:P42`, có thể bị ghi đè hoặc đọc sai kiểu.

### 16.4. Gõ sai key SpEL

`key="#id"` có thể không resolve đúng nếu tên tham số Java không được giữ, hoặc method có tên khác. `#p0` thường rõ hơn khi nói tới tham số đầu; với nhiều trường nên dùng KeyGenerator hoặc phương thức canonical key rõ ràng.

### 16.5. Tạo quá nhiều vùng động

`@Cacheable(cacheNames = "product:"+productId)` không phải cú pháp annotation tĩnh thông thường; nhưng một custom resolver gọi `getCache("product:"+id)` theo mỗi request có thể tạo vô số cache instances. Nên giữ **một vùng `productViews`** và dùng `productId` làm entry key.

## 17. Self-invocation: CacheManager đúng nhưng interceptor không chạy

Một lỗi phổ biến là gọi method cacheable từ một method khác **trên cùng bean**, khi dùng Spring proxy mode:

```java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productViews", key = "#p0")
    public ProductView find(String id) {
        return repository.loadProduct(id);
    }

    public ProductView findInternal(String id) {
        return find(id); // Self-invocation: thường bỏ qua cache advice
    }
}
```

Trong mode proxy thông thường, lời gọi `this.find(...)` không đi qua proxy Spring, nên `@Cacheable` có thể không được xử lý:

- `CacheManager.getCache(...)` không được interceptor gọi ở đường đó.
- Repository bị gọi mỗi lần, dù annotation nhìn đúng.
- Dashboard cache hit/miss ở provider không thấy lookup tương ứng.

Giải pháp:

- Tách cacheable method sang một bean được gọi **qua Spring proxy**;
- hoặc đưa việc sử dụng Cache abstraction vào adapter tường minh;
- kiểm tra wiring/proxy trong integration test.

Không kết luận vùng cache bị lỗi chỉ vì method có annotation nhưng không có hit. Kiểm tra **lời gọi có thật sự đi qua interceptor không** trước.

## 18. Multi-tier Caffeine + Redis: một tên vùng hay hai?

Thiết kế:

```text
Request
   ↓
Caffeine L1 mỗi JVM
   ↓ miss
Redis L2 dùng chung
   ↓ miss
Database
```

Spring Cache abstraction **không tự tạo pipeline L1→L2** khi bạn đăng ký hai managers cùng tên vùng. Một multi-tier cache thật sự cần:

1. Lookup L1, rồi L2 khi L1 miss.
2. Load nguồn khi cả hai miss, có concurrency limit.
3. Điền L2 và L1 với value/version/TTL phù hợp.
4. Invalidate cả hai tầng sau dữ liệu nguồn đổi.
5. Xử lý Redis outage, fallback và stale policy.
6. Theo dõi metrics **riêng từng tầng** để không trộn mẫu số.

Có thể đặt hai vùng riêng `productViewsL1`/`productViewsL2` trong adapter, hoặc triển khai một `Cache` tổng hợp dưới tên `productViews` theo hợp đồng rõ ràng. Chọn cách nào cần đảm bảo thao tác `put`/`evict` và error handling đúng, không chỉ đường `get`.

### 18.1. Hit rate của từng tầng

Giả sử:

```text
10.000 request qua ứng dụng:
  Caffeine L1: 6.000 hits, 4.000 misses
  Redis L2 nhận 4.000 lookups: 2.800 hits, 1.200 misses

L1 hit rate = 6.000/10.000 = 60%
L2 hit rate = 2.800/4.000 = 70% (trên những request đến L2)
Effective hit rate = (6.000+2.800)/10.000 = 88%
```

Không cộng `60% + 70%` thành hit rate 130%. Cũng không kết luận source QPS đúng 1.200/chu kỳ nếu có single-flight, refresh, bypass, retry hoặc fan-out.

### 18.2. Vì sao cache names cần đi kèm metric labels?

Nếu dashboard chỉ hiển thị “cache hit rate 90%” mà không có `cacheName`, `CacheManager`/provider và `tier`, bạn không biết đó là:

- Caffeine local trên JVM A;
- Redis L2;
- vùng `categories` vốn dễ hit hơn `productSearchResults`;
- hay dữ liệu được lấy từ một provider khác.

Metric cần rõ **ngữ cảnh và mẫu số**, không phải chỉ một phần trăm.

## 19. Quan sát và kiểm chứng ánh xạ trong production

### 19.1. Những câu hỏi phải trả lời được

| Câu hỏi | Cách kiểm chứng |
| --- | --- |
| Operation dùng cacheName nào? | Xem annotation, `@CacheConfig`, custom resolver |
| Operation dùng CacheManager nào? | Xem bean configuration, `cacheManager`/`cacheResolver` |
| Vùng có tồn tại không? | `getCache(name)`, `getCacheNames()`, test mode static/dynamic |
| Cache local hay remote? | Provider type, connection config, environment |
| Full Redis key là gì? | Prefix, key conversion và serialization trong integration test |
| TTL/size theo vùng là bao nhiêu? | Provider configuration, thực nghiệm trước/sau expiry |
| Evict có xóa đúng entry không? | Test same region + same key trước/sau mutation |
| Có cache hit nhưng sai dữ liệu? | Tenant/scope validation, sourceVersion và freshness |
| Có cold miss khi scale-out không? | JVM restart/deployment metrics, source QPS |
| Một vùng tạo bao nhiêu backend keys? | Trace/cache adapter, sampling an toàn, Redis metrics |

### 19.2. Dashboard đề xuất

```text
cache_lookup_total{cache_name,provider,tier,result=hit|miss|error}
cache_load_total{cache_name,result=success|failure}
cache_eviction_total{cache_name,cause}
cache_operation_duration_seconds{cache_name,operation}
cache_entry_expiration_total{cache_name}
api_request_duration_seconds{endpoint}
origin_read_calls_total{dependency,reason}
stale_response_total{data_group}
cache_invalidation_delay_seconds{cache_name}
```

Đây là **tên metric gợi ý do ứng dụng tự instrument**, không phải một danh sách được Spring/Redis/Caffeine tự động xuất ra nguyên vẹn. Built-in Caffeine stats, Redis `INFO` và Micrometer meters có naming/độ chi tiết khác tùy provider và phiên bản.

### 19.3. Tránh nổ metric cardinality

`cache_name` là nhãn tốt **khi danh sách vùng cố định và nhỏ**. Không đưa `productId`, `tenantId` tuỳ ý, raw Redis key, email hoặc query string vào label. Hàng triệu label values gây tốn RAM/CPU ở monitoring và có thể lộ dữ liệu nhạy cảm.

### 19.4. Đừng nhầm Redis server stats với app cache stats

Redis `keyspace_hits`/`keyspace_misses` đếm key lookups theo semantics của Redis server, có thể gồm nhiều namespaces, không phản ánh Caffeine hits. Để đánh giá `productViews`, đo tại ứng dụng/provider theo vùng và **tổng hợp cùng cửa sổ**.

## 20. Kiểm thử bằng Spring context và provider thật

### 20.1. Test ánh xạ tên vùng

Một kiểm thử logic cấu hình:

```java
// Trích phần thân của một test JUnit 5 trong Spring test context.
@Autowired
CacheManager cacheManager;

@Test
void regionsAreRegistered() {
    assertNotNull(cacheManager.getCache("productViews"));
    assertNotNull(cacheManager.getCache("categories"));

    assertTrue(cacheManager.getCacheNames().contains("productViews"));
    assertTrue(cacheManager.getCacheNames().contains("categories"));
}
```

Chú ý `getCacheNames()` chỉ phản ánh vùng manager biết và hành vi dynamic/static. Với manager dynamic, gọi `getCache` trong test có thể **tạo vùng** ngay lúc kiểm tra; vì vậy test phải biết đây có phải kết quả mong muốn không. Với manager static, thêm test tên sai **không được âm thầm tồn tại**.

### 20.2. Test cache hit qua Spring proxy

```text
Arrange:
  fakeRepository.loadView(P42) trả v7, tăng sourceCallCount
  dùng Spring-managed ProductQueryService
  xóa vùng test trước mỗi scenario theo cách có kiểm soát

Act:
  service.find(P42) → v7
  service.find(P42) → v7

Assert:
  sourceCallCount == 1
  selected CacheManager.getCache("productViews") có entry P42
```

Nếu gọi `new ProductQueryService(repository)` thủ công thay vì Spring-managed bean/proxy, annotation không tự được áp dụng. Test cần thật sự đi qua interception.

### 20.3. Test tên vùng và key cho eviction

```text
1. Gọi find(P42) hai lần → source gọi một lần.
2. Cập nhật nguồn thành v8 theo giả lập có commit.
3. Thực hiện invalidation đúng manager + đúng vùng + đúng key.
4. Gọi find(P42) lần tiếp → source gọi lần hai và trả v8.
5. Xác minh không còn phục vụ v7 ở đường API được kiểm thử.
```

Với nhiều vùng phụ thuộc, test tất cả các vùng cần invalidate; không chỉ nhìn một key.

### 20.4. Test Caffeine local khác Redis remote

| Test | CaffeineCacheManager | RedisCacheManager |
| --- | --- | --- |
| Cache hit trong cùng instance | Có | Có |
| Cùng tên vùng qua hai JVM chia sẻ value | **Không** | Có thể, nếu cùng Redis config/key/serializer |
| Restart JVM giữ cached value | Không | Tùy key còn trong Redis và TTL |
| TTL chạy theo đồng hồ local cache | Có, test bằng Ticker | Redis server TTL; Ticker local không điều khiển |
| Cùng tên tự tạo cùng key physical với Java object | Dựa `equals/hashCode` của Java key | Dựa converter/serializer + prefix |
| `evict` ở một JVM tác động tới JVM khác | Không tự động | Có thể nếu cùng Redis physical key |
| Redis Cluster hash slot cần quan tâm | Không | Có, với multi-key và routing |
| Caffeine stats/provider API | Có | Không phải native Caffeine stats |

**Không kiểm thử Redis TTL bằng cách advance Caffeine Ticker**. Nếu dùng Redis thật hoặc container test, TTL do Redis tính. Dùng môi trường phù hợp, tránh làm thay đổi cache production chỉ để test.

### 20.5. Ma trận test tổng hợp

| Tình huống | Kỳ vọng |
| --- | --- |
| CacheManager static, tên hợp lệ | Resolve đúng vùng |
| CacheManager static, tên sai | Không tạo nhầm vùng; lỗi được phát hiện |
| Dynamic manager, tên sai | Test bắt được vùng mới không mong muốn |
| Hai CacheManagers có cùng tên | Operation dùng đúng manager chỉ định |
| `@CacheConfig` default và override | Tên vùng được chọn đúng từng method |
| `#p0` vs default key | Key lookup/evict nhất quán |
| Key thiếu tenant/locale | Test phát hiện scope mismatch |
| Redis prefix bật/tắt | Không collision giữa regions |
| Thay serializer/schema | Không silently đọc sai kiểu/value cũ |
| Caffeine TTL/size | Entry expire/evict theo policy, JVM heap phù hợp |
| Redis TTL | Entry expire theo Redis server clock |
| Null/negative result | Không nhầm NOT_FOUND với timeout |
| Self-invocation | Test nhận diện proxy bypass |
| `@CacheEvict` sau DB commit | Không invalidate sớm/sót, theo hợp đồng |
| Loader cũ sau invalidation | Không ghi/serve phiên bản bị cấm |
| Local JVM A/B | Không giả định Caffeine state chia sẻ |
| Cache outage | Bounded fallback, source không bị stampede |
| All-entries eviction | Không làm cold miss kéo sập nguồn |

## 21. Quy trình xử lý sự cố “`@Cacheable` không hoạt động”

**Bước 1 — Kiểm tra interception.** Có `@EnableCaching` hoặc auto-configuration phù hợp không? Method được gọi qua Spring proxy hay self-invocation? Bean có được Spring quản lý không?

**Bước 2 — Xác minh annotation và cacheName.** Tên trong `@Cacheable`, `@CachePut`, `@CacheEvict` có giống nhau? `@CacheConfig` có override? Có typo hoặc đặt `cacheNames` trong resolver tùy biến khác kỳ vọng?

**Bước 3 — Xác minh manager/resolver.** Có nhiều managers? Operation nào đang được chọn? Cache instance có đúng Caffeine hay Redis? `CompositeCacheManager` có manager dynamic đứng trước?

**Bước 4 — Xác minh entry key.** `#p0`, `#id`, key generator, tenant, locale, schema version có được tạo giống nhau giữa get/put/evict?

**Bước 5 — Xác minh policy.** `condition` có bypass? `unless` có ngăn put? TTL quá ngắn? Value null không được cache? Entry bị eviction do memory pressure?

**Bước 6 — Xác minh Redis.** Full Redis key sau prefix/serializer; endpoint/cluster/db đã đúng chưa? Có lỗi mạng, auth, TLS, Redis Cluster redirect, replica lag, serialization exception?

**Bước 7 — Đo nguồn.** Repository thực sự được gọi bao nhiêu lần? Có single-flight, refresh, retry, background jobs không? Cache hit rate có cùng mẫu số với API request không?

**Bước 8 — Test correctness.** Dù hit, value có đúng tenant, version và độ mới không? Có event invalidation bị mất hoặc loader ghi muộn không?

**Không giải quyết bằng cách tăng TTL vô hạn hoặc `clear()` toàn production** khi chưa biết nguyên nhân; cách đó có thể che lỗi cấu hình, gây stale hoặc cache stampede.

## 22. Thực hành: hai vùng, hai backend, một hợp đồng dữ liệu

### 22.1. Bài toán

Một service có các thao tác:

- Đọc mô tả sản phẩm để hiển thị: nhiều lượt đọc lặp, được phép cache local ngắn.
- Đọc cây danh mục: dùng chung giữa nhiều JVM, ít thay đổi.
- Cập nhật giá sản phẩm: phải invalidate kết quả liên quan và không phục vụ giá chốt đơn chỉ từ cache stale.

Thiết kế sơ bộ:

```text
productViewsLocal → CaffeineCacheManager, TTL 2 phút, bounded
categoryTree      → RedisCacheManager, TTL 30 phút
source-of-truth   → Database
```

TTL chỉ là input giả định để thực hành, cần sửa theo SLA/freshness thực tế.

### 22.2. Yêu cầu

1. Cấu hình hai CacheManagers có **bean names rõ ràng**.
2. Đặt mỗi operation `@Cacheable` chọn đúng `cacheManager` và `cacheNames`.
3. Thiết kế key sản phẩm có tenant, locale, ID và version phù hợp.
4. Xác minh vùng Caffeine là local và Redis region là shared qua hai JVM.
5. Đặt TTL/size theo từng vùng đúng provider.
6. Viết test hai lượt đọc cùng key → loader chỉ chạy một lần trong cache instance.
7. Viết test cùng tên entry key ở hai regions → không collision.
8. Mô phỏng update DB commit và invalidate đúng vùng/key; kiểm tra loader cũ.
9. Đo hit/miss mỗi vùng, source QPS, p95/p99, memory/GC và stale response.
10. Thử một Redis outage và một Caffeine cold restart; kiểm tra đường fallback không làm database quá tải.

### 22.3. Các phép tính quan sát

Giả sử trong 5 phút:

```text
productViewsLocal:  8.000 hits, 2.000 misses (một JVM)
categoryTree Redis: 3.000 hits, 1.000 misses (lượt thực đến Redis)
API total requests: 15.000
```

```text
productViewsLocal hit rate = 8.000 / 10.000 = 80%
categoryTree Redis hit rate = 3.000 / 4.000 = 75%
```

**Không thể cộng 80% + 75%** để tính hit rate toàn hệ thống, vì đây có thể là **hai vùng, hai loại request và hai mẫu số khác nhau**. Cũng không suy nguồn chỉ được gọi 3.000 lần nếu các request bypass/refresh/retry/fan-out khác. Muốn tính tỷ lệ tránh nguồn phải đo **origin calls thực và baseline cùng scope**.

### 22.4. Tiêu chí nghiệm thu

- CacheManager lựa chọn **quyết định được**, không phụ thuộc thứ tự bean tình cờ.
- Cùng cacheName/key được giải nghĩa đúng trong từng provider.
- Không có dữ liệu tràn tenant hoặc serializer mismatch.
- Các vùng TTL, eviction và policy null/negative rõ ràng.
- Invalidation không nhầm key hoặc manager; có xử lý lỗi giữa DB commit và cache evict.
- Caffeine không bị hiểu nhầm là replica Redis.
- Cache timeout/failure không bị ngụy trang thành cache miss thông thường.
- Monitoring chỉ ra được từng `cacheName`, provider/tier và source load.
- Không dùng all-entries clear trên production làm bài test.

## 23. Những sai lầm thường gặp

**Sai lầm 1: “`@Cacheable(cacheNames="products")` nghĩa Spring sẽ tự tạo Redis cache.”** Annotation chọn tên logic; backend phụ thuộc CacheManager được resolve.

**Sai lầm 2: “`CacheManager` là nơi lưu mọi key/value.”** CacheManager tìm/quản lý các vùng; `Cache` cùng provider phía dưới thực thi lookup/storage.

**Sai lầm 3: “Tên vùng bằng tên bảng database.”** Chúng có thể trùng chữ nhưng không có quan hệ bắt buộc; region là nhóm entry cache.

**Sai lầm 4: “Tạo hai Caffeine caches cùng tên ở hai JVM là một cache chia sẻ.”** Các JVM giữ state local độc lập.

**Sai lầm 5: “Redis `productViews` là một Redis database hoặc shard riêng.”** Thường là namespace/prefix key trong cùng deployment, chịu chung tài nguyên node.

**Sai lầm 6: “Dùng hai managers cùng tên thì một lần `evict` xóa cả hai.”** Evict thao tác trên cache instance được operation chọn, không tự broadcast.

**Sai lầm 7: “`CompositeCacheManager` chính là L1/L2 cache-aside.”** Nó giải quyết việc lựa chọn cache giữa các managers, không tự làm một pipeline nhiều tầng chuẩn.

**Sai lầm 8: “Một CacheManager có policy size=20.000 thì tổng mọi vùng chỉ có 20.000 entry.”** Với Caffeine manager cấu hình builder chung, mỗi native cache region có budget riêng theo implementation.

**Sai lầm 9: “`@Cacheable` và `@CacheEvict` cùng tên vùng là đủ.”** Entry key phải giống nhau và chọn đúng manager/provider.

**Sai lầm 10: “`@CacheEvict` đảm bảo atomic với DB transaction.”** Không. Cần after-commit, failure handling, outbox/version khi đúng đắn yêu cầu.

**Sai lầm 11: “`Cache.get` trả null nghĩa DB không có đối tượng.”** Null có thể nghĩa miss; cached null còn phụ thuộc wrapper/provider.

**Sai lầm 12: “Bỏ Redis cache prefix giúp key ngắn hơn mà không có tác dụng phụ.”** Dễ collision giữa regions và serializer schemas.

**Sai lầm 13: “Đổi cacheName hoặc serializer không ảnh hưởng vận hành.”** Nó có thể tạo cold misses, old keys/stale data và tăng source QPS.

**Sai lầm 14: “Spring method có annotation thì chắc proxy luôn chặn.”** Self-invocation hoặc bean không được Spring quản lý có thể bypass.

**Sai lầm 15: “`sync=true` nghĩa một loader toàn cluster.”** Phạm vi tùy provider; Caffeine local không tạo distributed single-flight.

**Sai lầm 16: “Hit rate cao chứng tỏ giá/permission đúng.”** Cần key scope, version, invalidation và kiểm tra nguồn khi cần.

**Sai lầm 17: “Mỗi productId nên là một cacheName riêng.”** Tên vùng nên ít và ổn định; product IDs là **entry keys**, không phải regions.

**Sai lầm 18: “`@Cacheable` tự làm multi-key Redis transaction.”** Mỗi operation cache có semantics của cache provider; multi-key atomic cần API/giao thức phù hợp và hash-slot constraints.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Vai trò khác nhau của `CacheManager` và `Cache` là gì?

*Gợi ý:* Manager tìm vùng theo tên; Cache thao tác trên entries trong vùng.

**Câu 2.** `@Cacheable(cacheNames="productViews")` có cho biết cache nằm ở Redis không?

*Gợi ý:* Không; cần biết CacheManager/provider đã cấu hình.

**Câu 3.** Với CaffeineCacheManager được cấu hình `productViews` và `categories`, `maximumSize(20_000)` là tổng quota cả hai vùng không?

*Gợi ý:* Không mặc định. Các vùng có native caches riêng; kiểm tra per-cache policy.

**Câu 4.** Hai Spring Boot instances dùng Caffeine cùng tên `productViews` có tự share entry không?

*Gợi ý:* Không; local per JVM.

**Câu 5.** Khi RedisCacheManager dùng tên `productViews` và key `tenantA:P42`, full Redis key thường có dạng nào và vì sao phải kiểm tra config?

*Gợi ý:* Thường là `productViews::tenantA:P42`, nhưng prefix/serializer có thể thay đổi.

**Câu 6.** Tại sao tắt cache-name prefix có thể gây lỗi ngay cả khi hai regions chứa object khác nhau?

*Gợi ý:* Cùng entry key có thể trở thành cùng physical Redis key và ghi đè/sai serializer.

**Câu 7.** Nếu có hai CacheManagers cùng cung cấp `productViews`, annotation nào có thể giúp chọn rõ manager?

*Gợi ý:* `@Cacheable(cacheManager="beanName", cacheNames="productViews")`.

**Câu 8.** `CompositeCacheManager` có tự đọc L1 miss rồi L2 hit và điền L1 không?

*Gợi ý:* Không; muốn multi-tier cần adapter/read path riêng.

**Câu 9.** Vì sao key `productId` có thể không đủ cho một view đa tenant/locale?

*Gợi ý:* Khác tenant/locale có thể trả dữ liệu khác; key phải chứa scope đúng.

**Câu 10.** `@Cacheable` lưu bằng key String nhưng `@CacheEvict` xóa bằng object `ProductKey`. Điều gì có thể xảy ra?

*Gợi ý:* Evict không trúng entry dù cùng cacheName.

**Câu 11.** Khi nào `Cache.ValueWrapper` tồn tại nhưng `wrapper.get()` lại null?

*Gợi ý:* Provider/policy cho phép cached null; khác với wrapper null nghĩa miss.

**Câu 12.** Tại sao `@Transactional` và `@CacheEvict` trên cùng method không mặc nhiên bảo đảm eviction sau commit DB?

*Gợi ý:* Thứ tự AOP/advice và transaction boundaries phải được xác minh; cần after-commit/outbox khi yêu cầu.

**Câu 13.** Vì sao self-invocation khiến repository chạy mỗi lần dù method có `@Cacheable`?

*Gợi ý:* Lời gọi trong cùng bean thường không qua Spring proxy.

**Câu 14.** Một cache region Redis có quota RAM riêng và hash slot riêng chỉ vì tên khác region khác không?

*Gợi ý:* Không; key namespace không phải tài nguyên độc lập hay shard.

**Câu 15.** Khi đổi cache name từ `productViewsV1` sang `productViewsV2`, điều gì xảy ra với hit rate và old keys?

*Gợi ý:* Vùng mới thường cold; old keys có thể còn đến TTL/cleanup, làm tăng dung lượng.

**Câu 16.** Cache miss ở Caffeine rồi Redis L2 hit được tính thế nào cho mỗi tầng?

*Gợi ý:* L1 miss, L2 hit; hit rate mỗi tầng có mẫu số khác nhau.

**Câu 17.** `@CacheEvict(allEntries=true)` trên Redis region có thể gây rủi ro gì?

*Gợi ý:* Xóa nhiều keys, tăng origin QPS, cache stampede và latency; cân nhắc API/scan behavior.

**Câu 18.** Vì sao một vùng cache hit 99% vẫn có thể vi phạm nghiệp vụ?

*Gợi ý:* Có thể hit dữ liệu stale, sai tenant/quyền hoặc schema; hit kỹ thuật khác valid hit.

## Ghi nhớ

**Spring Cache quản lý cache theo tên vùng logic, không theo vị trí lưu vật lý.** `CacheManager` nhận tên như `productViews` và trả đối tượng `Cache`; cache interceptor sử dụng đối tượng đó để tìm/lưu/xóa một **entry key**. `@Cacheable` chỉ mô tả operation, còn **CaffeineCacheManager** tạo vùng local trong mỗi JVM và **RedisCacheManager** thường ánh xạ vùng thành namespace/prefix của Redis keys. **Tên vùng không phải Redis database, shard, ACL hoặc ranh giới transaction.**

Trong **DATA_CACHING**, hãy quản lý **cacheName, selected manager, key generation, TTL, eviction, serializer và invalidation** như một hợp đồng thống nhất. Khi có nhiều managers, chỉ rõ routing; khi có nhiều JVM, đừng giả định Caffeine tự đồng bộ; khi DB thay đổi, cần after-commit, version/outbox và fallback theo yêu cầu consistency. Đo **hit/miss theo vùng và tầng, origin QPS, p95/p99, memory/GC, stale responses và lỗi provider**. Một cache region được đặt tên đúng chỉ thực sự có giá trị khi **đọc đúng key, trả đúng dữ liệu và giảm tải nguồn trong ngân sách vận hành**.
