# Hành vi khi phương thức trả null hoặc phát sinh ngoại lệ

> **Chương:** Spring Cache  
> **Module:** `DATA_CACHING`

## 1. Hai kết quả nhìn giống nhau nhưng ý nghĩa hoàn toàn khác

Một API tra cứu sản phẩm sử dụng Spring Cache:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView findProduct(String id) {
    return repository.findView(id); // Có thể trả null hoặc throw exception
}
```

Khi sản phẩm `P42` tồn tại, method trả `ProductView`. Khi ID `P99` không tồn tại, repository trả `null`. Khi database timeout, repository ném `DataAccessException` hoặc một ngoại lệ ứng dụng.

Ba tình huống này **không được đối xử giống nhau**:

1. **Tìm thấy:** nhận một giá trị hợp lệ, thường là ứng viên tốt để cache.
2. **Đã xác nhận không tồn tại:** nhận `null` hoặc `Optional.empty()`. Có thể cache kết quả âm (*negative caching*) nếu hợp đồng cho phép, TTL phù hợp và key có đủ scope.
3. **Không xác định vì lỗi:** method ném ngoại lệ do timeout, mạng hoặc lỗi xử lý. **Không thể suy rằng dữ liệu không tồn tại**, và Spring Cache không tự biến exception thành một kết quả âm được cache.

Chỉ cần nhầm tình huống 2 và 3, hệ thống có thể biến một sự cố database 10 giây thành hàng phút trả 404 sai cho mọi người dùng.

Trong module **DATA_CACHING**, cache phải giúp giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này gắn cách Spring Cache xử lý `null`/exception với cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis và vận hành nhiều JVM.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cách `@Cacheable` xử lý một method trả object, `null` hoặc ném ngoại lệ.
- Phân biệt **cache miss** và **cache hit có giá trị null** qua `Cache.ValueWrapper`.
- Biết vai trò của `allowNullValues`, `unless` và sự khác biệt của Caffeine/Redis providers.
- Nhận diện `Optional.empty()`, tập rỗng và **negative cache** không đồng nghĩa lỗi nguồn.
- Phân biệt ngoại lệ từ **business/loader** với ngoại lệ từ **cache provider**, xác định khi nào `CacheErrorHandler` được gọi.
- Giải thích ảnh hưởng của exception tới `@CachePut`, `@CacheEvict` và thời điểm DB commit.
- Kiểm thử hành vi `sync = true`, async results, retry, fallback và nhiều instance.
- Đặt metric và chính sách cache không làm sai dữ liệu hoặc gây retry storm.

## 2. Ba tầng quyết định: annotation, Spring abstraction, cache provider

Spring Cache là **abstraction**, không phải một cache engine độc lập. Một request đi qua các thành phần:

```mermaid
flowchart TD
    A[Caller gọi Spring proxy] --> B[Cache interceptor]
    B --> C[Chọn CacheManager và Cache name]
    C --> D[Cache.get key]
    D --> E{Lookup result}
    E -- Hit có value --> F[Trả value, bỏ qua method]
    E -- Hit chứa null được hỗ trợ --> G[Trả null, bỏ qua method]
    E -- Miss --> H[Chạy method / source loader]
    E -- Provider error --> I[CacheErrorHandler / failure policy]
    I -->|Propagate| J[Trả exception]
    I -->|Ignore get error| H
    H --> K{Method result}
    K -- Value --> L[Put theo policy]
    K -- Null --> M[Put null nếu cho phép và không bị unless loại]
    K -- Exception --> N[Propagate; không put kết quả thành công]
    L --> O[Trả value]
    M --> P[Trả null]
```

Đây là sơ đồ **mô hình hóa đường xử lý thông thường**, không phải tài liệu nội bộ của một phiên bản Spring cụ thể. Cấu hình `condition`, `unless`, `sync`, provider error handling và async adapter có thể thay đổi nhánh.

### 2.1. Trách nhiệm của từng tầng

| Tầng | Chịu trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| `@Cacheable` | Khai báo vùng, key, điều kiện cache, quy tắc lưu kết quả | TTL, eviction, Redis replication, DB consistency |
| Spring cache interceptor | Quyết định hit/miss, gọi method khi cần, dùng `Cache` | Biết ngoại lệ nào là 404 hoặc 503 theo nghiệp vụ |
| `CacheManager` | Trả cache region theo tên | Mọi vùng tự được chia sẻ giữa các JVM |
| `Cache` implementation | Lưu/trả/xóa entry theo provider | Tính đúng đắn của key, business null/error semantics |
| Caffeine local | Lookup nhanh, TTL/eviction trong một JVM | Invalidation các JVM khác, durable source |
| Redis remote | Cache chia sẻ qua các JVM có cùng cấu hình | Read-after-write mạnh xuyên DB–Redis, không có lỗi mạng |
| Application | Phân biệt found/not-found/error, TTL, key scope, fallback | Có thể bỏ qua contract chỉ vì hit rate cao |

**Quy tắc thiết kế:** cơ chế cache có thể quyết định *có lưu được `null` hay không*; chỉ ứng dụng mới quyết định *lưu `null` có đúng nghiệp vụ hay không*.

## 3. `Cache.ValueWrapper`: hit-null khác cache miss

Một lỗi rất thường gặp là nghĩ:

```text
cache.get(key) == null  ⇔ method đã trả null
```

Điều này **không đúng** với API `Cache.get(Object key)` của Spring.

### 3.1. Hai cấp null

Spring dùng `Cache.ValueWrapper` để thể hiện có entry:

```java
Cache cache = cacheManager.getCache("productViews");
if (cache == null) {
    throw new IllegalStateException("Region not configured");
}

Cache.ValueWrapper wrapped = cache.get("tenantA:P99");
if (wrapped == null) {
    // MISS: chưa có entry hoặc entry đã hết hạn/evict.
} else {
    Object value = wrapped.get();
    if (value == null) {
        // HIT có giá trị null, NẾU provider cho phép lưu null.
    } else {
        // HIT với non-null value.
    }
}
```

| Kết quả `Cache.get(key)` | Ý nghĩa | Method body có cần chạy khi `@Cacheable` đọc không? |
| --- | --- | --- |
| Trả `null` wrapper | Cache miss | Thông thường **có** |
| Trả wrapper, `get()` non-null | Cache hit | Thông thường **không** |
| Trả wrapper, `get()` là `null` | Cache hit chứa null | Thông thường **không** |
| Throw runtime exception | Lỗi provider/cache access | Tùy `CacheErrorHandler`/failure policy |

**Không dùng trực tiếp `Cache.get(key, SomeType.class)` để đo hit-null vs miss** nếu typed value trả `null` ở cả hai trường hợp. Dùng wrapper hoặc đếm lượt loader thực thi.

### 3.2. Một ví dụ định lượng

Giả sử `P99` đã được DB xác nhận là không tồn tại. Nếu region **lưu null hợp lệ**:

```text
Request 1: Cache MISS → DB lookup P99 → null → cache null
Request 2: Cache HIT-NULL → trả null → không gọi DB
Request 3: Cache HIT-NULL → trả null → không gọi DB
```

Nếu region **không lưu null**:

```text
Request 1: Cache MISS → DB lookup P99 → null → không lưu
Request 2: Cache MISS → DB lookup P99 → null → không lưu
Request 3: Cache MISS → DB lookup P99 → null → không lưu
```

Hai hệ thống có **response null giống nhau** nhưng số DB calls khác hoàn toàn. Một cache hit-null có thể là cơ chế giảm **cache penetration**, song chỉ phù hợp khi not-found được xác nhận, TTL đủ ngắn và có invalidation khi tạo mới.

## 4. `@Cacheable` có tự cache null không?

Không có câu trả lời **đúng cho mọi provider/configuration**.

Spring Cache abstraction phân biệt việc có hay không có entry; **khả năng lưu null** do cache implementation/adapter và cấu hình quyết định.

### 4.1. Bảng hành vi khái quát

| Cấu hình | Method trả null | Tác động mong đợi |
| --- | --- | --- |
| Provider/adapter cho phép null; không có `unless` loại null | Có thể ghi một **null marker** | Lượt sau có thể hit-null, bỏ qua source |
| Provider không cho phép null | Không thể ghi null như entry bình thường | Có thể bị bỏ qua hoặc phát sinh lỗi khi put, tùy implementation |
| `@Cacheable(unless="#result == null")` | `unless` đúng | Không put null trong nhánh tính result bình thường |
| Method ném exception | Không có result hợp lệ | Không tạo entry từ result lỗi theo luồng `@Cacheable` thông thường |
| Method trả non-null wrapper mô tả `NOT_FOUND` | Đây là một object hợp lệ | Có thể cache object theo TTL/policy nếu không bị loại |

**Không suy từ riêng tên “Spring Cache” hoặc “Redis” rằng null sẽ được lưu hoặc bỏ qua.** Kiểm tra manager, cấu hình hỗ trợ null và provider version; viết test gọi hai lần, đo loader count.

### 4.2. Caffeine: native core không nhận null, adapter Spring có thể

Caffeine native `Cache<K,V>` không dùng `null` như value entry thông thường. Spring `CaffeineCache`/`CaffeineCacheManager` có thể **adapt null bằng một sentinel/`NullValue`** khi cấu hình cho phép.

Ví dụ cấu hình không cho lưu null qua Spring adapter:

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
class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews");
        manager.setAllowNullValues(false);
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats());
        return manager;
    }
}
```

`setAllowNullValues(false)` cấu hình policy **ở adapter Spring**. Nếu method vẫn trả null mà annotation không dùng `unless`, phải kiểm thử **hành vi put-null của phiên bản adapter đang chạy**, kể cả khả năng báo lỗi, thay vì giả định mọi provider âm thầm bỏ qua.

Nếu chủ đích **không cache null**, cách biểu đạt tường minh tại annotation là `unless = "#result == null"`, kết hợp cấu hình provider nhất quán.

### 4.3. Redis: null marker và serializer quan trọng

`RedisCacheManager`/`RedisCacheConfiguration` có policy null và serializer riêng. Ví dụ cấu hình vùng không cache null:

```java
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
CacheManager cacheManager(RedisConnectionFactory connectionFactory) {
    RedisCacheConfiguration configuration =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofSeconds(30))
            .disableCachingNullValues();

    return RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(configuration)
        .build();
}
```

`disableCachingNullValues()` ngăn việc lưu null theo cấu hình Redis cache; cách phản hồi khi cố put null vẫn phải được xác minh trên **đúng phiên bản Spring Data Redis**. Nếu cho phép cache null, adapter cần representation/serializer tương thích với null marker mà nó sử dụng.

Không trộn serializer tùy tiện giữa `StringRedisTemplate`, `RedisTemplate` và `RedisCacheManager`: cùng key có thể ghi bytes mà provider khác không giải mã được, tạo lỗi dù logic Java trả null đúng.

### 4.4. Mỗi region có thể cần policy khác nhau

`productViews` có thể không cache null để tránh stale not-found, trong khi `missingProductIds` có negative TTL ngắn.

**Tên vùng cache** là nơi hữu ích để chia policy TTL/serializer/metrics. Nhưng vùng khác tên không tự tạo Redis node riêng; các keys vẫn chia sẻ tài nguyên theo deployment.

## 5. `unless="#result == null"`: không lưu null có chủ đích

Một cách dùng đơn giản:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    unless = "#result == null"
)
public ProductView findProduct(String productId) {
    return repository.findView(productId);
}
```

Khi method trả null, biểu thức `unless` nhận kết quả và chỉ thị **không ghi vào cache**. Trong luồng đồng bộ thông thường:

```text
P99 request #1:
  lookup miss → load DB → null
  unless true → skip cache put

P99 request #2:
  lookup miss → load DB → null
  unless true → skip cache put
```

### 5.1. `condition` khác `unless`

| Thuộc tính | Thời điểm đánh giá | Dữ liệu thường có | Ý nghĩa |
| --- | --- | --- | --- |
| `condition` | Trước khi xử lý cache | Method args, invocation context | Có áp dụng caching cho request này không? |
| `unless` | Sau khi method trả result | Method result (`#result`) và context | Có bỏ qua việc put result này không? |

Ví dụ:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0.productId()",
    condition = "#p0 != null && #p0.cacheEligible()",
    unless = "#result == null"
)
public ProductView find(ProductQuery query) {
    return repository.loadView(query);
}
```

`ProductQuery` là type do ứng dụng định nghĩa. Ví dụ chỉ hợp lệ nếu product ID là key đủ scope; trong hệ đa tenant/locale phải thêm các trường đó vào key, nếu không có thể trả dữ liệu sai dù null policy đúng.

### 5.2. `unless` không xóa những null entries đã tồn tại

Giả sử một triển khai cũ **đã cache null** dưới `P99`. Bản mới đổi annotation thêm `unless="#result == null"`. Khi request hit-null, method thường **không chạy**, nên `unless` không có kết quả method mới để đánh giá và **không tự xóa entry cũ**.

Cần nghĩ tới:

- Entry cũ hết TTL/evict khi nào.
- Thay đổi cache namespace/key version có hợp lý không.
- Có cần invalidation/migration controlled rollout không.
- Redis và Caffeine L1 ở các phiên bản JVM có thể dùng policy null khác nhau trong quá trình rollout.

**Đừng mặc định thêm `unless` sẽ sửa ngay toàn bộ dữ liệu đang cache trên production.**

### 5.3. `unless` không tự xử lý 404 của HTTP

Nếu phương thức trả `ResponseEntity.notFound().build()`, đây là một **object không-null**. `unless="#result == null"` **không** loại kết quả đó. Ngược lại, nếu service ném một `ResourceNotFoundException`, `unless` không biến exception thành null để cache.

Quyết định cache 404 phải diễn ra ở **lớp mô hình nghiệp vụ**: return một giá trị `NOT_FOUND` đã được xác nhận, hoặc explicit negative cache adapter có TTL ngắn và invalidation.

## 6. `Optional.empty()` và collection rỗng không có cùng ngữ nghĩa

### 6.1. `Optional<ProductView>`

Ví dụ:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public Optional<ProductView> findProduct(String id) {
    return repository.findById(id);
}
```

Spring Cache có hỗ trợ đặc biệt với `Optional` ở các phiên bản hiện đại: giá trị bên trong `Optional` có thể được dùng như cached value; `Optional.empty()` có thể được biểu diễn như một kết quả **null** theo adapter/abstraction. Khi cache hit, Spring có thể tái tạo dạng return thích hợp cho method.

**Hệ quả:** đừng suy `Optional.empty()` luôn được lưu như một object `Optional` thông thường trong native Caffeine hoặc Redis. Cần test trên **đúng Spring version, cache provider và serializer**, nhất là khi dùng `unless="#result == null"`; biểu thức `#result` trong cache SpEL có thể tham chiếu **business value đã được unwrap**, không phải wrapper nguyên dạng.

### 6.2. Collection rỗng là một giá trị hợp lệ

```java
@Cacheable(cacheNames = "productSearch", key = "#p0")
public List<ProductView> search(String query) {
    return repository.search(query); // Có thể trả List.of()
}
```

`List.of()` **không phải null**. Nó có thể biểu diễn một truy vấn hợp lệ nhưng không có kết quả và được cache như một value bình thường.

Tuy nhiên kết quả tìm kiếm rỗng có thể thay đổi khi sản phẩm mới xuất hiện. TTL, điều kiện admission và invalidation vẫn cần policy riêng; không áp TTL dài chỉ vì danh sách rỗng nhỏ.

### 6.3. Ngoại lệ business không phải null

```java
public ProductView requireProduct(String id) {
    return repository.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
```

Đây là method **ném exception** khi not found; `@Cacheable` thông thường không tự cache exception đó. Nếu nghiệp vụ muốn cache “đã xác nhận không tồn tại”, hãy dùng một **result type** hoặc cache adapter được thiết kế cho negative caching, không trông chờ provider tự hiểu exception subtype.

## 7. Negative caching: lưu `NOT_FOUND` có kiểm soát

Negative cache giúp giảm lượt truy vấn nguồn lặp lại cho các ID không tồn tại. Nhưng nó có điều kiện:

- Không tồn tại đã được **nguồn có thẩm quyền xác nhận**.
- TTL ngắn tương xứng khả năng đối tượng được tạo mới.
- Cache key có **tenant, permission scope, locale, schema** khi kết quả phụ thuộc các yếu tố đó.
- Có invalidation/đọc nguồn sau create hoặc read-your-writes theo hợp đồng.
- Không cache lỗi mạng/DB timeout thành `NOT_FOUND`.

### 7.1. Dùng result object rõ nghĩa

```java
enum LookupStatus {
    FOUND,
    NOT_FOUND
}

record ProductLookup(
    LookupStatus status,
    ProductView value,
    long sourceVersion
) {
    static ProductLookup found(ProductView value, long version) {
        return new ProductLookup(LookupStatus.FOUND, value, version);
    }

    static ProductLookup notFound(long version) {
        return new ProductLookup(LookupStatus.NOT_FOUND, null, version);
    }
}
```

`ProductLookup` là một **object non-null**, ngay cả khi `value` bằng null trong kết quả `NOT_FOUND`:

```java
@Cacheable(
    cacheNames = "productLookups",
    key = "#p0",
    unless = "#result == null"
)
public ProductLookup loadLookup(ProductKey key) {
    return repository.findView(key)
        .map(v -> ProductLookup.found(v, v.sourceVersion()))
        .orElseGet(() ->
            ProductLookup.notFound(repository.currentVersion(key)));
}
```

Đây là **mô hình ứng dụng minh họa**; `ProductKey`, `ProductView` và repository API do ứng dụng cung cấp. `repository.currentVersion(key)` có thể là một lượt nguồn bổ sung, không phải API Spring. Trong triển khai thật nên đọc đủ dữ liệu/version một cách nhất quán thay vì phát sinh race giữa hai truy vấn.

**Không cache `ERROR` thành một status trong `ProductLookup` ở cùng TTL chỉ vì nó cũng là object non-null.** Nếu muốn bao lỗi dưới dạng result, phải có policy riêng không đưa lỗi transient vào negative cache.

### 7.2. Positive và negative cần TTL riêng

| Loại kết quả | TTL minh họa | Vì sao khác nhau? |
| --- | --- | --- |
| `FOUND` | 120 giây | Dữ liệu có thể ổn định hơn |
| `NOT_FOUND` | 10 giây | Tránh giữ 404 lâu sau khi vừa tạo đối tượng |
| Timeout/5xx | Không cache như `NOT_FOUND` | Không chứng minh đối tượng không tồn tại |
| Permission denied | Không dùng một negative entry chia sẻ sai scope | Quyền có thể đổi theo user/tenant |

Đây là **giá trị giả định**, không phải quy chuẩn TTL chung. Có thể dùng **vùng cache riêng** với TTL khác nhau hoặc **per-entry expiry** trong provider (ví dụ Caffeine `Expiry`) khi thực sự cần; Spring Cache abstraction không tự gán TTL dựa vào Java enum.

### 7.3. Sau khi tạo sản phẩm

```text
t0:  find P99 → NOT_FOUND được cache 10s
t1:  INSERT P99 vào database → COMMIT
t2:  invalidate negative entry P99 ở các tầng liên quan
t3:  find P99 → đọc dữ liệu mới / >= source version yêu cầu
```

Nếu không invalidate, người dùng có thể tiếp tục nhận 404 đến khi negative TTL hết. Một số hệ thống chấp nhận cửa sổ eventual consistency ngắn; những hệ thống yêu cầu read-your-writes phải thiết kế min-version/bypass nguồn hoặc invalidation chắc chắn hơn.

### 7.4. Negative caching không được nhầm với tombstone

`NOT_FOUND` thông thường là **“nguồn hiện không thấy đối tượng”**. Tombstone có version lại có thể là **dấu xóa có chủ đích** nhằm chặn loader cũ ghi lại giá trị đã bị xóa (*resurrection*). Hai khái niệm liên quan nhưng không thể dùng thay thế không điều kiện.

## 8. Khi method ném ngoại lệ: đường `@Cacheable` thông thường

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView load(String id) {
    if (sourceUnavailable()) {
        throw new IllegalStateException("DB unavailable");
    }
    return repository.loadView(id);
}
```

Trên **cache miss**, khi method body ném exception:

1. Không có một result bình thường để Spring ghi từ invocation đó.
2. Exception thường được truyền ra caller qua Spring invocation.
3. Không có “negative null” tự động được tạo từ exception.
4. Lượt request tiếp theo có thể lại miss và gọi nguồn, trừ khi có chiến lược fallback/circuit breaker hoặc entry có sẵn hợp lệ.

**Spring Cache không cung cấp exception caching tự động chỉ bằng `@Cacheable`.** Nếu muốn lưu một kết quả thất bại có chủ đích, phải tự thiết kế semantics, TTL, quyền và recovery; không nên làm điều này cho lỗi nguồn transient.

### 8.1. Dòng thời gian của nguồn lỗi

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as Spring Cache / provider
    participant DB as Database
    participant B as Client B
    A->>C: get(P42)
    C-->>A: Miss
    A->>DB: load(P42)
    DB-->>A: Timeout exception
    Note over C: Không put một kết quả bình thường
    B->>C: get(P42)
    C-->>B: Miss
    B->>DB: load(P42) lần nữa
```

Nếu nhiều request cùng miss ngay lúc DB outage, không cache exception nghĩa là **nguồn có thể bị gọi lặp liên tục**. Đây là bài toán chống retry storm/cache stampede. Giải pháp không phải cache timeout như 404, mà là **deadline, circuit breaker, bounded retries, bulkhead, rate limit** hoặc stale-on-error nếu nghiệp vụ cho phép.

### 8.2. Nếu đã có entry trước khi nguồn lỗi?

Với `@Cacheable` và **cache hit hợp lệ**, method body thường **không chạy**, nên exception dự kiến của repository không xảy ra trên lượt đó.

Nhưng điều này **không đồng nghĩa an toàn về độ mới**: entry có thể là bản cũ, bị thu hồi quyền hoặc không đáp ứng min-version. Các đường cần dữ liệu tức thời có thể phải bypass cache, kiểm tra version hoặc đọc nguồn có thẩm quyền.

### 8.3. Exception trước hay sau khi method đã làm side effect?

Giả sử method:

```text
1. Ghi database thành công.
2. Gửi event không thành công và ném exception.
3. Spring không cache result của lần gọi bị lỗi.
```

Không put cache **không có nghĩa database đã rollback**. Phải tách giao dịch nguồn và cache lifecycle; mọi side effect cần được phân tích theo transaction boundary thật, đặc biệt khi có DB commit, event outbox và cache invalidation.

## 9. Ngoại lệ từ cache provider khác với ngoại lệ từ method nguồn

Có hai luồng lỗi độc lập:

**Lỗi nguồn/loader**:

```text
Cache miss → repository.load(P42) → DB timeout
```

**Lỗi cache provider**:

```text
@Cacheable → Cache.get(P42) → Redis timeout / serializer exception
```

Tình huống thứ hai có thể xảy ra **trước khi method được gọi**. Spring có interface `CacheErrorHandler` dùng để xử lý các lỗi phát sinh khi thao tác cache như get/put/evict/clear.

### 9.1. `CacheErrorHandler` dùng cho lỗi nào?

| Lỗi | Nhánh phát sinh | CacheErrorHandler có phải nơi xử lý chính? |
| --- | --- | --- |
| Repository ném `DataAccessException` | Method/loader | **Không**; xử lý ở service/fallback logic |
| Business validation ném exception | Method | **Không** |
| Redis `GET` timeout | Cache access | **Có thể** qua handler get-error |
| Redis `PUT` thất bại sau source load | Cache put | **Có thể** qua handler put-error |
| Cache evict thất bại | Cache invalidation | **Có thể** qua handler evict-error |
| Cache clear thất bại | Cache clear | **Có thể** qua handler clear-error |
| Value bị sai tenant dù cache hit | Business correctness | **Không** được handler tự phát hiện |

Handler không có phép màu phân loại lỗi nghiệp vụ. **Đừng coi `CacheErrorHandler` là global exception handler cho controller/repository.**

### 9.2. Chính sách mặc định và chính sách tùy biến

Trong cấu hình Spring Cache thông thường, handler mặc định kiểu `SimpleCacheErrorHandler` **truyền tiếp runtime exception của cache operation**. Điều này có nghĩa Redis bị lỗi có thể làm request thất bại **dù database còn khỏe**.

Có thể cấu hình handler bỏ qua lỗi GET để cho phép fallback xuống nguồn (*fail-open on cache read*) nhưng phải cân nhắc:

- Redis outage có thể biến toàn bộ hit thành miss, làm DB tăng QPS đột ngột.
- Nếu DB không chịu được tải, fail-open không có bulkhead có thể gây sự cố dây chuyền.
- Nếu application phải bảo đảm freshness/authorization qua version, fallback phải đúng hợp đồng.
- Khi cache PUT/evict lỗi, cách xử lý **khác GET**: bỏ qua evict lỗi có thể để lại stale value nghiêm trọng.

**Không áp dụng “ignore all cache errors” đồng loạt cho mọi thao tác.**

## 10. Ví dụ cấu hình handler đọc cache lỗi nhưng không che lỗi ghi/xóa

Một cấu hình minh họa với Spring Cache:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.SimpleCacheErrorHandler;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheFailureConfiguration implements CachingConfigurer {
    private final CacheErrorHandler strict = new SimpleCacheErrorHandler();

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException exception, Cache cache, Object key) {
                // Chỉ minh họa: log + metric cache_get_error ở đây.
                // Không throw => có thể fallback sang method loader.
                // Phải kết hợp source bulkhead/rate limit.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException exception, Cache cache,
                    Object key, Object value) {
                strict.handleCachePutError(exception, cache, key, value);
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException exception, Cache cache, Object key) {
                strict.handleCacheEvictError(exception, cache, key);
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException exception, Cache cache) {
                strict.handleCacheClearError(exception, cache);
            }
        };
    }
}
```

**Đây là minh họa về phân loại lỗi**, giả định ứng dụng đã cấu hình một `CacheManager` phù hợp; không phải cấu hình production nên sao chép nguyên xi. Trong bản triển khai thực, log và metric phải ghi **lỗi + cacheName + provider + operation**, nhưng không ghi raw key chứa dữ liệu nhạy cảm. Có thể chọn chính sách put/evict khác nhau theo tính đúng đắn nghiệp vụ và khả năng retry/reconcile.

### 10.1. Bỏ qua lỗi GET thực sự làm gì?

Ở đường `@Cacheable` thông thường, khi handler không rethrow một lỗi GET, interceptor có thể **xử lý như cache miss để gọi method**. Nhưng:

- Source loader cũng có thể lỗi → exception nguồn vẫn truyền ra.
- Sau khi load thành công, cache PUT có thể lại lỗi → handler put quyết định outcome.
- Không có gì tự giới hạn số request cùng fallback; cần source concurrency budget.
- Cùng một key qua nhiều JVM có thể tạo burst khi Redis không truy cập được.

Đây là lý do cần **fault injection**: tắt Redis ở test/canary rồi đo DB QPS, p99 và tỷ lệ lỗi, không chỉ kiểm tra HTTP 200 một lần.

### 10.2. Tại sao xử lý lỗi PUT có thể quan trọng?

```text
DB load P42 → v8 thành công
Redis PUT P42 → timeout
```

Nếu propagate lỗi put, người dùng có thể nhận 500 **dù source đã trả dữ liệu đúng**. Nếu bỏ qua put failure, request có thể nhận v8 nhưng các request sau sẽ miss và DB chịu tải. Quyết định tùy **SLO, consistency và khả năng vận hành**; phải đo/ghi nhận cache_put_error và có kế hoạch phục hồi.

Không coi `put` thất bại là bằng chứng DB chưa commit; lưu cache và lưu DB là hai hoạt động khác nhau.

## 11. `@CachePut` khi method trả null hoặc ném ngoại lệ

`@CachePut` khác `@Cacheable`: nó **thường luôn gọi method** và cập nhật cache bằng result sau khi method chạy thành công, theo condition/unless/provider.

```java
@CachePut(
    cacheNames = "productViews",
    key = "#p0",
    unless = "#result == null"
)
public ProductView updateView(String id) {
    return repository.rebuildView(id); // Có thể trả null
}
```

### 11.1. Những trường hợp cần phân biệt

| Method outcome | `@CachePut` thông thường |
| --- | --- |
| Trả value hợp lệ | Cố gắng put value theo policy |
| Trả null, `unless="#result == null"` | Không put null |
| Trả null, provider cho phép null và không bị `unless` | Có thể put null marker |
| Trả null, provider cấm null và không bị loại | Phụ thuộc adapter: có thể lỗi hoặc xử lý khác |
| Ném exception | Không có result bình thường để put |
| Trả value thành công nhưng cache put lỗi | Tùy `CacheErrorHandler`: request có thể lỗi hoặc tiếp tục |

### 11.2. Cạm bẫy: skip PUT không xóa value cũ

```text
Cache hiện có P42=v7
updateView(P42) hoàn tất nhưng trả null
unless true → skip PUT
Cache vẫn có thể giữ P42=v7
```

**Không lưu null** không đồng nghĩa **invalidate entry cũ**. Nếu dữ liệu được xóa/không còn hợp lệ, phải có chiến lược **eviction/invalidation** đúng lúc sau DB commit. Điều này đặc biệt quan trọng nếu method update trả null vì “đã xóa” hoặc vì kết quả không có payload.

## 12. `@CacheEvict` và ngoại lệ: thời điểm xóa là một quyết định consistency

`@CacheEvict` thường dùng để loại entry sau thay đổi dữ liệu:

```java
@CacheEvict(cacheNames = "productViews", key = "#p0")
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

Mặc định `beforeInvocation = false`: eviction được thực hiện **sau khi method kết thúc thành công** theo cache interceptor.

### 12.1. Khi method throw exception

| Cấu hình | Method thành công | Method ném exception |
| --- | --- | --- |
| `@CacheEvict(beforeInvocation=false)` (mặc định) | Thường evict sau invocation | Thường **không evict** trên đường lỗi |
| `@CacheEvict(beforeInvocation=true)` | Evict trước method | **Đã evict** trước khi biết method thành công hay lỗi |

Ví dụ:

```java
@CacheEvict(
    cacheNames = "productViews",
    key = "#p0",
    beforeInvocation = true
)
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

`beforeInvocation=true` có thể giảm nguy cơ không evict khi method lỗi **sau khi đã thay đổi nguồn**, nhưng tạo rủi ro mới:

```text
t1: Evict P42 khỏi cache
t2: Request khác miss → đọc DB v7 (writer chưa commit)
t3: Cache được điền lại v7
t4: Writer commit DB v8
t5: Không còn eviction sau commit
→ Cache có thể giữ v7
```

**Không đổi `beforeInvocation=true` hàng loạt để “bảo đảm nhất quán”.** Đây là thay đổi thứ tự có trade-off, không giải quyết transaction race.

### 12.2. `@Transactional` và `@CacheEvict` không tự tạo giao dịch hai hệ thống

```java
@Transactional
@CacheEvict(cacheNames = "productViews", key = "#p0")
public void updateProduct(String id, UpdateCommand command) {
    repository.update(id, command);
}
```

Thứ tự execution của transaction advice và cache advice phải được kiểm tra theo cấu hình AOP. Không thể mặc định:

```text
Method returned  ⇒ DB đã COMMIT ⇒ Cache đã EVICT an toàn
```

Ngay cả khi eviction được đặt **sau commit**, vẫn tồn tại cửa sổ DB commit thành công nhưng process crash/Redis outage trước khi invalidate. Khi hợp đồng yêu cầu không mất invalidation:

- Sử dụng after-commit callback/event với semantics đã kiểm chứng.
- Dùng **transactional outbox**/durable invalidation record khi cần bảo đảm replay.
- Gắn sourceVersion/generation/tombstone để chặn loader cũ công bố stale.
- Với read-your-writes, bypass cache hoặc xác minh min-version ở đường đọc.

### 12.3. Evict failure không giống get failure

Không thể áp chính sách “cache lỗi thì bỏ qua và đọc DB” cho tất cả trường hợp. `Cache.get` lỗi còn có thể fallback source; **evict lỗi** có thể để lại **value cũ hợp lệ theo TTL nhưng sai theo nghiệp vụ**. Cần metric, retry/outbox/version và lựa chọn fail-closed khi yêu cầu.

## 13. Cache null trong Caffeine L1 và Redis L2: rủi ro khác biệt policy

Giả sử một service dùng L1 Caffeine và L2 Redis:

```mermaid
flowchart LR
    A[Request P99] --> L1[Caffeine L1 từng JVM]
    L1 -->|Miss| L2[Redis L2 chung]
    L2 -->|Miss| DB[(Database)]
    DB -->|NOT_FOUND đã xác nhận| L2
    L2 -->|Điền theo policy| L1
```

Nếu Redis L2 cho lưu null nhưng Caffeine L1 **không** cho phép, cùng một ID có thể:

- Hit-null ở L2 sau khi L1 miss.
- Không được điền vào L1.
- Tiếp tục tạo Redis GET cho mọi request dù nguồn DB được bảo vệ.

Ngược lại, nếu Caffeine L1 lưu negative lâu hơn Redis L2, **L1 có thể tiếp tục trả 404 cũ** sau khi Redis/DB đã thấy sản phẩm mới.

### 13.1. Nhất quán policy giữa các tầng

| Vấn đề | Câu hỏi bắt buộc |
| --- | --- |
| Null representation | L1 và L2 có cùng phân biệt miss/hit-null không? |
| Negative TTL | L1 có thể giữ 404 lâu hơn giới hạn nghiệp vụ không? |
| Invalidating create | INSERT P99 sau commit xóa negative ở tầng nào? |
| L1 multi-JVM | Mọi JVM có nhận invalidation không, hoặc có hard TTL/version? |
| Serialization | Redis có lưu NullValue/sentinel phù hợp với Java return type không? |
| Fallback | Redis outage làm L1 miss dồn hết về DB hay không? |
| Metrics | Có tách L1 negative hit, L2 negative hit và origin not-found không? |

Một `CompositeCacheManager` đơn thuần không tự thiết kế read-through L1→L2 hoặc đồng bộ null/exception semantics. Nếu dùng multi-tier adapter, cần **hợp đồng rõ cho put/evict/failure**, không chỉ lookup.

## 14. `sync = true` và ngoại lệ trong khi cùng key đang miss

`@Cacheable(sync = true)` yêu cầu Spring/provider điều phối việc tính value theo cách đồng bộ khi hỗ trợ:

```java
@Cacheable(
    cacheNames = "productViews",
    key = "#p0",
    sync = true
)
public ProductView find(String id) {
    return repository.loadView(id);
}
```

**Giới hạn thường gặp trong Spring Cache:**

- Chỉ một cache được dùng cho operation `sync`.
- Không hỗ trợ kết hợp `unless` theo semantics `sync=true`.
- Phạm vi đồng bộ tính value phụ thuộc provider; Caffeine local không tạo distributed single-flight trên mọi JVM.
- Không thay thế source concurrency limit khi nhiều key khác nhau cùng miss.

### 14.1. Khi loader thành công

Trên cùng một native cache instance, các caller đồng thời cùng miss một key có thể được gộp vào một loader invocation theo `Cache.get(key, Callable)`/provider hỗ trợ. Khi có response hợp lệ, các callers lấy cùng kết quả theo hợp đồng.

### 14.2. Khi loader ném ngoại lệ

```text
100 callers cùng miss P42
  ↓
Provider điều phối load cùng key
  ↓
Loader DB timeout
  ↓
Callers nhận lỗi/đường fallback theo implementation
  ↓
Không có cached success value
  ↓
Request đến sau có thể thử load lại
```

**Single-flight không phải circuit breaker.** Nếu loader lỗi liên tục, nhóm request tiếp theo có thể tạo một load thất bại nữa; nhiều key và nhiều JVM vẫn có thể gây tải nguồn lớn. Dùng bounded retry, deadline, bulkhead, backoff và graceful degradation khi phù hợp.

### 14.3. `sync=true` và null

Khi valueLoader trả null, kết quả còn tùy khả năng lưu null của provider và cách API đồng bộ trả result. Vì `unless` không được dùng để bỏ null cùng `sync=true` trong các mode phổ biến, **phải chọn cấu hình/policy hoặc một adapter khác** để có semantics mong muốn, và integration test trên provider thực.

Nếu cần negative TTL khác positive TTL, có thể tách hai vùng hoặc dùng provider expiry policy hỗ trợ; không suy `sync=true` tự thiết kế negative caching cho bạn.

## 15. Async và reactive return: exception có thể xuất hiện sau khi method trả

Trong ứng dụng hiện đại, method có thể trả:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public CompletableFuture<ProductView> findAsync(String id) {
    return repository.findAsync(id);
}
```

Method này có thể **trả một future thành công ngay**, nhưng future **hoàn tất lỗi sau đó**. Đó không giống một method synchronous trực tiếp `throw`.

Spring Framework các phiên bản hiện đại (đặc biệt từ **6.1** cho các dạng return bất đồng bộ/reactive được hỗ trợ) có cơ chế thích nghi cho `CompletableFuture` và một số Reactor types, **phụ thuộc cache implementation và cấu hình async mode**. Không suy mọi phiên bản Spring hoặc mọi `CacheManager` lưu future/result theo cùng semantics.

### 15.1. Những kịch bản phải test

| Trường hợp | Cần xác minh |
| --- | --- |
| Method throw trước khi tạo future | Không cache một result thành công |
| Future hoàn tất với value | Cache được value theo cơ chế phiên bản/provider |
| Future hoàn tất với null | Null policy/unless/serialization có áp đúng không |
| Future hoàn tất exceptionally | Không âm thầm lưu một “thành công” chứa failed result |
| Cache async GET timeout | Handler/fallback có chạy, exception nào đến caller |
| Hai future loaders cùng key | Có thực sự gộp loader theo provider không |
| Caller hủy future | Hủy có ảnh hưởng shared loader/cached value không |
| Retry sau timeout | Có duplicate calls/side effects không |

### 15.2. Reactor `Mono` và `Flux`

Với `Mono<T>`/`Flux<T>`, cần phân biệt:

- `Mono.empty()` là publisher hoàn tất không phát value, không tự đồng nhất với một Java `null` theo mọi cache adapter.
- `Mono.error(e)` là completion lỗi, không phải một `NOT_FOUND`.
- `Flux<T>` có thể chứa nhiều phần tử; cache adapter có thể cần collect/serialize theo implementation/version.
- Backpressure, cancellation và lazy execution khiến test “method được gọi mấy lần” chưa chắc bằng “nguồn được subscribe/chạy mấy lần”.

Không dùng `Thread.sleep` để đoán thời điểm future/reactive cache put xong. Test nên dùng completion signals, controlled schedulers hoặc reactive test utilities và provider thật; đo cả error/timeout path.

## 16. Cache lỗi không nên vô tình thay đổi HTTP semantics

Một API trả:

| Sự kiện | HTTP minh họa | Có nên cache? |
| --- | --- | --- |
| Product found | 200 | Có thể cache value hợp lệ |
| Product ID xác nhận không có | 404 | Có thể negative cache ngắn theo key scope |
| Dữ liệu source chưa sẵn sàng | 503 | Không gộp thành 404 cache dài |
| Repository timeout | 504/503 tùy gateway | Không coi timeout là NOT_FOUND |
| Permission denied | 403 | Tránh cache theo key thiếu user/permission |
| Input validation lỗi | 400 | Thường xử lý ngoài cache read-through |
| Cache Redis outage nhưng DB khỏe | Có thể 200 nếu fallback được | Phải giới hạn source load và ghi metric lỗi cache |

Các status chỉ là **minh họa theo mapping exception của từng ứng dụng**, không phải Spring Cache tự trả HTTP codes này. `@ControllerAdvice`/HTTP layer phân loại exception và response, trong khi cache layer quản lý key/value.

### 16.1. Không cache response object để bỏ qua authorization

Ngay cả khi một HTTP 404 được cache có chủ đích, nó có thể phụ thuộc tenant/locale/quyền. Một người dùng không được phép xem sản phẩm không đồng nghĩa sản phẩm không tồn tại đối với mọi người.

**Tránh key chỉ có productId** cho dữ liệu phân quyền; xác thực và phân quyền ở điểm cần thiết. CacheName/prefix không tự là security boundary.

## 17. Vì sao TTL ảnh hưởng độ mới của null/negative cache?

Giả sử một sản phẩm không tồn tại lúc t0 nhưng được tạo ở t1:

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as Cache negative P99
    participant DB as Database
    participant W as Writer
    A->>C: GET P99
    C-->>A: Miss
    A->>DB: find P99
    DB-->>A: NOT_FOUND
    A->>C: Cache NOT_FOUND TTL 30s
    W->>DB: INSERT P99
    DB-->>W: COMMIT
    A->>C: GET P99
    C-->>A: HIT NOT_FOUND nếu chưa invalidate
    Note over A,DB: DB đã có P99 nhưng cache còn trả âm
```

Nếu business chấp nhận tối đa 30 giây eventual consistency cho create, negative TTL 30 giây có thể đủ. Nhưng nếu creator phải **đọc được ngay** sản phẩm vừa tạo, cần invalidation/min-version/bypass sau commit.

### 17.1. TTL không thay thế lỗi loader race

Một loader đọc `NOT_FOUND` trước khi INSERT commit nhưng hoàn thành **sau invalidation** có thể ghi lại kết quả âm vào cache. `@Cacheable` không tự biết loader đã quan sát state cũ.

Giải pháp tùy ràng buộc:

- SourceVersion/generation, stale-write rejection.
- Tombstone/marker theo version nếu cần.
- Invalidation protocol có khả năng nhận biết loader in-flight.
- Đọc nguồn có thẩm quyền khi cần fresh-now.

Không tăng TTL để “giảm tỷ lệ gọi DB” trong lúc chưa giải quyết sự sai lệch dữ liệu này.

### 17.2. Provider-specific expiration

Caffeine local thường dùng `expireAfterWrite`/`expireAfterAccess` hoặc custom `Expiry`; Redis đặt TTL theo cache configuration và Redis server clock. Không giả định Spring `@Cacheable` quyết định thời gian hết hạn hay đồng hồ được dùng.

Để test Caffeine TTL, có thể inject `Ticker`; để test Redis TTL, dùng Redis test/server tương ứng. **Ticker JVM không làm Redis key hết hạn**.

## 18. Test null caching qua Spring-managed proxy

Đây là ví dụ tối giản **Spring Test + JUnit 5** để phân biệt hit-null và skip-null. Bộ test tạo `ConcurrentMapCacheManager` riêng nhằm kiểm chứng **hành vi Spring abstraction**; Redis/Caffeine có integration test riêng vì khả năng lưu null và serialization khác nhau.

### 18.1. Fixture test

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;

record ProductView(String id) {}

class FakeRepository {
    final AtomicInteger calls = new AtomicInteger();
    volatile ProductView result;
    volatile boolean fail;

    ProductView find(String id) {
        calls.incrementAndGet();
        if (fail) {
            throw new IllegalStateException("source failed");
        }
        return result;
    }
}

@Service
class ProductQueries {
    private final FakeRepository repository;

    ProductQueries(FakeRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "nullableProducts", key = "#p0")
    public ProductView nullable(String id) {
        return repository.find(id);
    }

    @Cacheable(
        cacheNames = "nonNullProducts",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView skipNull(String id) {
        return repository.find(id);
    }
}

@Configuration
@EnableCaching
class TestCacheConfig {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager(
            "nullableProducts", "nonNullProducts");
    }

    @Bean
    FakeRepository fakeRepository() {
        return new FakeRepository();
    }

    @Bean
    ProductQueries productQueries(FakeRepository repository) {
        return new ProductQueries(repository);
    }
}
```

**Test fixture chỉ dành cho môi trường test** và giả định các imports/dependencies tương thích Spring Framework/JUnit đang dùng. `ConcurrentMapCacheManager` mặc định thường hỗ trợ lưu null bằng cách adapt marker; hãy xác minh option `allowNullValues` trên phiên bản thực tế. Khi đã khai báo `@Bean ProductQueries`, annotation `@Service` ở class trên chỉ có tác dụng mô tả service, không phải bắt buộc để tạo hai bean trùng nhau; **không đồng thời bật component scanning cho cùng class nếu nó gây duplicate bean**.

### 18.2. JUnit 5: null được cache là hit

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(TestCacheConfig.class)
class NullCachingTest {
    @Autowired ProductQueries queries;
    @Autowired FakeRepository repository;
    @Autowired CacheManager manager;

    @BeforeEach
    void reset() {
        manager.getCache("nullableProducts").clear();
        manager.getCache("nonNullProducts").clear();
        repository.calls.set(0);
        repository.result = null;
        repository.fail = false;
    }

    @Test
    void storesNullWhenProviderAllowsIt() {
        assertNull(queries.nullable("P99"));
        assertNull(queries.nullable("P99"));

        assertEquals(1, repository.calls.get());
        var wrapped =
            manager.getCache("nullableProducts").get("P99");
        assertNotNull(wrapped);      // Entry tồn tại.
        assertNull(wrapped.get());   // Entry chứa null.
    }

    @Test
    void unlessSkipsNullCaching() {
        assertNull(queries.skipNull("P99"));
        assertNull(queries.skipNull("P99"));

        assertEquals(2, repository.calls.get());
        assertNull(manager.getCache("nonNullProducts").get("P99"));
    }

    @Test
    void exceptionDoesNotCreateSuccessEntry() {
        repository.fail = true;
        assertThrows(IllegalStateException.class,
            () -> queries.nullable("P42"));

        repository.fail = false;
        repository.result = new ProductView("P42");
        assertEquals(new ProductView("P42"), queries.nullable("P42"));
        assertEquals(2, repository.calls.get());
    }
}
```

Test này bắt buộc gọi `queries` **qua Spring-managed bean** để proxy/interceptor hoạt động. Nếu gọi `new ProductQueries(...)` trực tiếp, annotation không tự thực thi.

### 18.3. Một lưu ý về thứ tự test và trạng thái cache

Không dựa vào thứ tự chạy các `@Test`. Mỗi test phải tự reset vùng cache và repository; nếu chạy test song song trong cùng Spring context, việc gọi `clear()` có thể gây nhiễu test khác. Nên cô lập contexts/fixtures hoặc tắt song song cho nhóm test chia sẻ cache state.

## 19. Test với Caffeine và Redis thật để biết provider làm gì

Test abstraction bằng `ConcurrentMapCacheManager` **không chứng minh** mọi provider giống nó.

### 19.1. Caffeine integration test

1. Tạo `CaffeineCacheManager` với `allowNullValues = true`, TTL ngắn và cache name hợp lệ.
2. Gọi method trả null hai lần, đếm repository invocations.
3. Kiểm tra `Cache.ValueWrapper` và native cache stats nếu cần.
4. Chạy lại với `allowNullValues = false`; ghi nhận chính xác null put outcome (skip/error).
5. Thêm `unless="#result == null"`; kiểm tra không tạo null entry.
6. Dùng `Ticker` test TTL trước/sau ngưỡng mà không chờ thật.
7. Kiểm tra Caffeine L1 trên hai JVM **không chia sẻ** negative entries.

### 19.2. Redis integration test

1. Dùng Redis test instance/cluster với namespace riêng và `RedisCacheManager` thật.
2. Kiểm tra có/không có `disableCachingNullValues()`.
3. Verify full Redis key/prefix và serializer cho cả value lẫn null marker.
4. Gọi hai lần cùng key; đếm DB invocations và tra Redis TTL/P TTL bằng server time.
5. Thử Redis timeout ở `GET`/`PUT`, ghi nhận response khi handler default vs custom.
6. Thử method throw: không để Redis lưu lỗi nguồn như `NOT_FOUND`.
7. Kiểm tra negative invalidation sau INSERT commit và trường hợp retry do cache timeout.
8. Nếu Redis Cluster, kiểm tra hash slots/routing khi có nhiều keys được xử lý chung.

Không chạy `FLUSHALL` hoặc làm gián đoạn Redis production để test. Sử dụng test namespace/Redis riêng, fault injection có kiểm soát.

### 19.3. Test handler với một cache lỗi giả

Có thể tạo fake `Cache` implementation có chủ đích throw ở `get` hoặc `put` và đăng ký qua test `CacheManager`, sau đó xác minh:

| Bài test | Điều cần quan sát |
| --- | --- |
| `get` throw, handler default | Exception từ cache tới caller |
| `get` throw, handler ignore | Interceptor fallback gọi method và source |
| `get` ignore nhưng source throw | Exception nguồn vẫn tới caller |
| `put` throw, handler propagate | Source đã load, request có thể thất bại |
| `put` throw, handler ignore | Response có thể thành công nhưng lần sau vẫn miss |
| `evict` throw | Invalidation có thể thiếu, cần recovery |
| Source timeout sau negative hit | Test phân biệt source chưa được gọi do hit và source lỗi thật |

Trong kiểm thử handler, giữ **cùng phiên bản Spring Cache** và đường AOP với production; không suy kết quả chỉ từ một unit test gọi trực tiếp method `handleCacheGetError`.

## 20. Ma trận hành vi để quyết định policy

| Tình huống | Có nên cache result? | Có nên fallback nguồn? | Cần chú ý |
| --- | --- | --- | --- |
| Found v8 hợp lệ | Thường có | Không cần khi hit | TTL, key scope, version |
| Not found đã xác nhận | Có điều kiện | Khi negative miss/expire | TTL ngắn, invalidate sau create |
| Java null nhưng không rõ nguyên nhân | **Chưa nên** | Phải làm rõ semantic | Không biến timeout thành 404 |
| `Optional.empty()` hợp lệ | Có điều kiện | Khi hết hạn | Unwrap/NullValue semantics theo Spring/provider |
| Empty list hợp lệ | Có thể | Khi miss | Search query cardinality và freshness |
| Repository timeout/503 | Không cache như NOT_FOUND | Theo deadline và circuit breaker | Tránh retry storm |
| Business exception | Không theo mặc định | Tùy hợp đồng | Không tự cache Throwable |
| Redis GET timeout | Không có lookup result chắc chắn | Có thể fail-open với budget | CacheErrorHandler |
| Redis PUT timeout | Không chắc entry đã được ghi | Tùy policy | Idempotent retry, source result |
| Redis EVICT timeout | Có thể còn stale entry | Reconcile/outbox/version | Không coi ignore là an toàn |
| Method update throw sau DB commit | Không có cache result bình thường | Đọc lại source/kiểm tra transaction | Eviction có thể bị bỏ |
| Null cached ở Caffeine L1 | Có thể hit-null | Không gọi Redis/DB trên hit | Negative TTL và L1 invalidation |
| Null cached ở Redis L2 | Có thể hit-null | Không gọi DB trên hit | Serializer, cross-JVM visibility |

### 20.1. Quy tắc thực dụng khi thiết kế

Hãy chọn một trong ba chính sách một cách tường minh:

1. **Skip-null:** mọi null result không được cache; đơn giản nhưng có thể gây DB load lặp.
2. **Cache confirmed NOT_FOUND:** chỉ kết quả âm có xác minh, TTL ngắn và invalidation.
3. **Use result envelope:** mọi outcome nghiệp vụ được mô hình hóa rõ, lỗi transient vẫn phải được xử lý riêng.

Không nên để **provider default** vô tình quyết định nghiệp vụ chỉ vì “mặc định lưu được null”.

## 21. Đo lường: hit-null có thể giúp DB nhưng làm 404 kéo dài

Một dashboard cache chỉ có `hit_rate` thường không đủ:

```text
cache_lookup_total{cache_name,tier,result=hit_value|hit_null|miss|error}
cache_method_total{operation,outcome=value|null|exception}
cache_put_total{cache_name,outcome=success|skip_null|error}
cache_evict_total{cache_name,outcome=success|error}
negative_cache_hit_total{data_group}
origin_read_calls_total{dependency,reason}
origin_read_duration_seconds{dependency}
api_request_duration_seconds{endpoint}
api_error_total{endpoint,category}
stale_response_total{data_group}
cache_invalidation_delay_seconds{data_group}
```

Đây là **gợi ý tên metric tự instrument**, không phải các metric Spring tự động xuất ra toàn bộ với cùng nhãn. Một số provider không trực tiếp báo `hit_null` tách với `hit_value`; ứng dụng có thể phải ghi outcome tại cache adapter/service.

### 21.1. Đừng gộp các mẫu số khác nhau

Giả sử trong 1 phút:

```text
API requests          = 10.000
Valid positive hits   = 6.000
Confirmed negative hits = 2.000
Cache misses          = 1.500
Cache provider errors =   500
Origin calls thực tế  = 2.100 (có refresh/retry)
```

```text
Healthy lookup hit rate
  = (6.000 + 2.000) / (6.000 + 2.000 + 1.500)
  ≈ 84,21%

Negative hit share among all API requests
  = 2.000 / 10.000 = 20%
```

**Không kết luận nguồn giảm đúng 84,21%**: source calls có thể do miss, bypass, refresh, retries, fan-out và coalescing. Ngoài ra, negative hit rate cao có thể là truy vấn bot/ID sai, không phải tín hiệu tất cả 404 đều nên cache lâu.

### 21.2. Metric lỗi cần tách đúng nguyên nhân

Nếu repository timeout, đó là **origin exception**; nếu Redis GET timeout, đó là **cache provider error**. Nếu source trả NOT_FOUND, đó là **business negative result**. Ba trường hợp có action khác nhau.

Không gắn `productId`, cache key thô hoặc email làm metric label: cardinality cao và có nguy cơ lộ dữ liệu.

## 22. Cache stampede sau nguồn lỗi và cách phòng vệ

Giả sử service nhận 2.000 RPS với 90% cache hit thông thường; nguồn khoảng 200 miss requests/s nếu mỗi request miss nạp nguồn đúng một lần.

Khi Redis lỗi và handler **bỏ qua toàn bộ cache GET errors**, lượng request cần nguồn có thể tăng gần 2.000/s, gấp **10 lần** dòng miss trước đó, trước khi tính Caffeine L1, single-flight hoặc các cơ chế khác.

```text
RPS = 2.000
Normal miss rate = 10% → ~200 miss requests/s
Cache outage     = 100% cache unusable → ~2.000 fallback requests/s
```

Nếu DB chỉ chịu được 500 read/s, đường fail-open không giới hạn có thể làm outage lan rộng.

### 22.1. Những lớp bảo vệ bổ sung

- **Single-flight per-key** trong phạm vi instance/provider để giảm concurrent duplicate loads.
- **Global bulkhead** cho tổng số key đang nạp, không chỉ cùng key.
- **Deadline** cache GET và origin load tách nhau; không dành hết timeout budget cho Redis trước khi fallback.
- **Circuit breaker** tránh liên tục thử gọi Redis hoặc DB đang hỏng.
- **Bounded retries** với jitter và chính sách idempotency; không retry vô hạn.
- **Stale-on-error** chỉ khi hợp đồng nghiệp vụ cho phép và có hard limit/sourceVersion.
- **Throttled warm-up/refresh** để không tạo thêm origin QPS khi service phục hồi.

Không tự động cache exception để chặn stampede; cách đó có thể chuyển một lỗi ngắn thành lỗi kéo dài với quyền/freshness sai.

## 23. Runbook khi thấy null hoặc exception “kỳ lạ”

### Trường hợp A — Method trả null lần đầu, lần hai không gọi DB

1. Kiểm tra provider có cho phép cached null không.
2. Đọc `Cache.ValueWrapper` để xác nhận **hit-null**.
3. Xem annotation có `unless="#result == null"` không.
4. Xác định null có thực sự là **confirmed NOT_FOUND** không.
5. Kiểm tra TTL, key scope và invalidation sau create.

### Trường hợp B — Method luôn gọi DB cho ID không tồn tại

1. Xem `unless` đang skip null hay provider cấm null.
2. Xem cache miss thực sự hay proxy không chạy (self-invocation).
3. Xem key có thay đổi mỗi request/không chuẩn hóa không.
4. Cân nhắc negative result object/region với TTL ngắn.
5. Đo source calls và tránh cache lỗi transient thành negative.

### Trường hợp C — Redis hỏng làm API 500 dù DB còn khỏe

1. Phân biệt lỗi `Cache.get` với lỗi repository.
2. Xem `CacheErrorHandler` mặc định/custom.
3. Đặt deadline và đo provider error rate.
4. Nếu chọn fail-open, **giới hạn số fallback loads**.
5. Test Redis failover/cold start và source saturation.

### Trường hợp D — Update thành công nhưng cache còn dữ liệu cũ

1. Kiểm tra DB **thực sự commit** chưa.
2. Kiểm tra `@CachePut` null result có bị `unless` skip trong khi old value còn không.
3. Kiểm tra `@CacheEvict` đúng cacheName/entry key/selected manager.
4. Xác minh `beforeInvocation`, transaction advice và after-commit timing.
5. Kiểm tra loaders đang chạy, Redis L2 và mọi Caffeine L1.
6. Dùng version/outbox/invalidation retry khi cần.

### Trường hợp E — Test pass local nhưng production khác

1. Local test có đang dùng `ConcurrentMapCacheManager`, production dùng Caffeine/Redis không?
2. Native cache có null marker/serializer khác không?
3. Có khác Spring Framework/Boot/Data Redis versions không?
4. Request có đi qua Spring proxy không?
5. Có multiple JVM, Redis replica lag, TTL/eviction hoặc cache timeout không?

## 24. Bài thực hành: thiết kế chính sách khi nguồn trả null hoặc lỗi

### 24.1. Bối cảnh

Một service có:

```text
productViews (Caffeine L1 + Redis L2)
  - Product view được đọc nhiều
  - Negative result có thể phát sinh khi ID không tồn tại
  - Người dùng có thể tạo product mới sau khi vừa nhận 404
  - DB có thể timeout vài giây khi bảo trì
  - API p99 SLO và source QPS có giới hạn
```

### 24.2. Yêu cầu

1. Chọn cách biểu diễn `FOUND`, `NOT_FOUND` và `ERROR` ở service boundary.
2. Chọn skip-null hay negative cache; giải thích TTL/invalidation khi INSERT.
3. Chỉ ra cách kiểm tra `Cache.ValueWrapper` để nhận diện cached null.
4. Cấu hình Caffeine hoặc Redis để thử cho phép/cấm null; test thực trên từng provider.
5. Dùng `unless="#result == null"` và chứng minh hai request null tạo **hai source calls** khi không cache.
6. Viết test loader ném ngoại lệ rồi nguồn hồi phục, bảo đảm exception không bị cache như success.
7. Viết test lỗi Redis GET, đo default handler và custom fallback policy.
8. Viết test PUT/evict error sau DB commit, xác định rủi ro stale.
9. So sánh `@CacheEvict(beforeInvocation=true)` và mặc định qua một timeline concurrency.
10. Thử `sync=true` với nhiều concurrent callers; giải thích phạm vi single-flight theo provider.
11. Thêm Caffeine L1 ở hai JVM; kiểm tra negative invalidation sau create và hard freshness limit.
12. Đo origin calls, cache positive/negative hits, errors, p95/p99, memory/eviction và TTL.

### 24.3. Ma trận nghiệm thu

| Scenario | Kết quả đạt |
| --- | --- |
| Null + provider cho phép + không có `unless` | Lượt đầu load, lượt sau có thể hit-null |
| Null + `unless="#result == null"` | Không lưu null; source được gọi lại |
| `Optional.empty()` | Semantics unwrap/null được xác minh trên Spring/provider thực |
| Empty list | Được nhận diện là business value, không mặc nhiên như null |
| Loader exception | Không tạo entry thành công; exception/response đúng contract |
| Cache GET failure | Handler policy rõ, fallback không gây DB quá tải |
| Cache PUT failure | Request outcome/metric phản ánh lỗi, không bỏ qua dữ liệu stale |
| Cache EVICT failure | Có retry/reconciliation/consistency policy |
| Update method return null | Old cached value không được giữ trái hợp đồng |
| Negative cache sau create | Entry NOT_FOUND được invalidate/expire đúng SLO |
| Loader cũ sau invalidation | Không publish/serve stale version trái contract |
| Multi-JVM Caffeine | Không giả định cached null tự chia sẻ hoặc invalidate chéo |
| Redis null marker | Serializer/key schema tương thích nhiều JVM |
| Async future lỗi | Không bị coi là một kết quả thành công đã cache |
| Cache outage | API p99 và source QPS nằm trong ngân sách fallback |

## 25. Những sai lầm thường gặp

**Sai lầm 1: “Method trả null thì `@Cacheable` luôn bỏ qua.”** Provider/adapter có thể hỗ trợ cached null; phải kiểm tra cấu hình.

**Sai lầm 2: “`Cache.get(key)` trả null giống `ValueWrapper.get()` trả null.”** Một bên thường là miss, bên kia có thể là hit-null.

**Sai lầm 3: “Caffeine không hỗ trợ null nên Spring CaffeineCacheManager cũng không thể lưu null.”** Spring adapter có thể sử dụng null marker khi được cấu hình.

**Sai lầm 4: “`unless="#result == null"` xóa mọi null entries cũ ngay sau deploy.”** `unless` quyết định put mới; hit cũ có thể tồn tại đến expiry/invalidation.

**Sai lầm 5: “`Optional.empty()` chắc chắn được cache nguyên object Optional.”** Spring có cơ chế adaptation; cần test unwrap/serializer.

**Sai lầm 6: “Trả `List.of()` giống trả null.”** Danh sách rỗng là một non-null business value.

**Sai lầm 7: “DB timeout tức sản phẩm không tồn tại.”** Lỗi không chứng minh NOT_FOUND; cache 404 từ timeout làm sai dữ liệu.

**Sai lầm 8: “`@Cacheable` tự cache exception để request sau chạy nhanh.”** Exception của loader thông thường không được cache như result.

**Sai lầm 9: “`CacheErrorHandler` bắt mọi exception của repository.”** Nó phục vụ lỗi thao tác cache; lỗi business/source cần đường xử lý khác.

**Sai lầm 10: “Ignore Redis GET exception luôn an toàn vì DB là nguồn.”** Cache outage có thể tạo fallback storm vượt capacity.

**Sai lầm 11: “Bỏ qua PUT error không có tác động.”** Request hiện tại có thể đúng nhưng lượt sau miss và nguồn chịu tải.

**Sai lầm 12: “Bỏ qua eviction error giống bỏ qua GET error.”** Eviction lỗi có thể giữ dữ liệu stale nguy hiểm.

**Sai lầm 13: “`@CachePut(unless="#result == null")` tự xóa value cũ.”** Skip put không phải evict.

**Sai lầm 14: “`@CacheEvict(beforeInvocation=true)` luôn nhất quán hơn.”** Evict sớm có thể làm loader khác nạp lại bản DB chưa commit.

**Sai lầm 15: “`@Transactional` + `@CacheEvict` là distributed transaction.”** Không; cần xác minh advice order, after-commit/outbox và races.

**Sai lầm 16: “`sync=true` bảo đảm một loader trong toàn cluster.”** Phạm vi tùy provider và nhiều JVM; cần bulkhead/source limits.

**Sai lầm 17: “Negative TTL càng dài càng tiết kiệm nguồn.”** Có thể giữ 404 sau INSERT hoặc vi phạm read-your-writes.

**Sai lầm 18: “Cùng null policy ở Redis và Caffeine thì invalidation tự đồng bộ.”** Hai tầng và nhiều JVM vẫn cần nhất quán key/version/invalidation.

**Sai lầm 19: “Method trả future không throw, nghĩa kết quả chắc thành công.”** Future có thể complete exceptionally sau đó.

**Sai lầm 20: “Hit rate cao là đủ chứng minh cache đúng.”** Cần valid hit, positive/negative outcome, freshness và sourceVersion.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** `Cache.get(key)` trả null wrapper và `Cache.get(key).get()` trả null khác nhau ra sao?

*Gợi ý:* Wrapper null thường là miss; wrapper tồn tại nhưng chứa null là hit-null nếu provider cho phép.

**Câu 2.** Nếu một ID không tồn tại và provider cache null, ba request liên tiếp có thể gọi repository mấy lần?

*Gợi ý:* Thường một lần khi entry chưa hết hạn, nếu không có lỗi/invalidation và lookup/put đúng.

**Câu 3.** Thêm `unless="#result == null"` làm hai request not-found gọi source bao nhiêu lần?

*Gợi ý:* Hai lần nếu không có cache negative khác; null không được put.

**Câu 4.** Tại sao native Caffeine `Cache<K,V>` không lưu null nhưng Spring Caffeine adapter có thể?

*Gợi ý:* Adapter dùng marker/sentinel cho cached null khi policy cho phép.

**Câu 5.** `Optional.empty()` được Spring Cache thích nghi như thế nào và cần test điều gì?

*Gợi ý:* Có thể unwrap thành null representation; test `#result`/`unless` và provider/serializer thực.

**Câu 6.** Repository ném DB timeout. `@Cacheable` có tự cache exception hoặc biến thành NOT_FOUND không?

*Gợi ý:* Không trong luồng thông thường; exception propagate, không có cached success result.

**Câu 7.** Phân biệt exception của repository và Redis `GET` timeout. Lỗi nào thuộc `CacheErrorHandler`?

*Gợi ý:* Redis GET là cache operation; repository timeout là source/loader exception.

**Câu 8.** Nếu custom handler bỏ qua lỗi cache GET, request sẽ luôn thành công không?

*Gợi ý:* Không; loader/fallback DB vẫn có thể lỗi hoặc quá tải.

**Câu 9.** Vì sao không nên bỏ qua mọi lỗi `evict` như lỗi `get`?

*Gợi ý:* Eviction thất bại có thể giữ data stale đến TTL, gây sai nghiệp vụ.

**Câu 10.** `@CachePut(unless="#result == null")` trên update trả null có xóa old value khỏi cache không?

*Gợi ý:* Không; skip put không tự evict old entry.

**Câu 11.** `@CacheEvict(beforeInvocation=true)` có thể tạo stale read theo race nào?

*Gợi ý:* Evict trước commit, request khác miss và nạp bản DB cũ, writer commit sau đó.

**Câu 12.** `@CacheEvict` mặc định có chắc chạy nếu method throw sau DB commit không?

*Gợi ý:* Không; after-invocation eviction thường bị bỏ trên đường method exception.

**Câu 13.** Vì sao `sync=true` không thay thế circuit breaker?

*Gợi ý:* Nó có thể gộp loaders cùng key trong phạm vi provider; nguồn lỗi vẫn có thể bị gọi lại cho nhiều key/JVM.

**Câu 14.** Một negative entry tồn tại khi sản phẩm vừa INSERT. Cần làm gì để đạt read-your-writes?

*Gợi ý:* Invalidate đúng tầng sau commit, kiểm tra min-version hoặc bypass nguồn có thẩm quyền.

**Câu 15.** Có thể test Redis null caching chỉ bằng `ConcurrentMapCacheManager` không?

*Gợi ý:* Không; cần RedisCacheManager thật cho serialization/TTL/provider error semantics.

**Câu 16.** Nếu cache hit-null 2.000 lần trong 10.000 request, đó là dấu hiệu tốt hay xấu?

*Gợi ý:* Cần biết not-found có chính đáng, tỷ lệ tạo mới, freshness, hiệu quả tránh nguồn và mục tiêu nghiệp vụ.

**Câu 17.** Method trả `CompletableFuture` rồi complete exceptionally. Điều cần test khác method throw đồng bộ là gì?

*Gợi ý:* Cache completion behavior, async adapter/provider, future error/cancellation và retry.

**Câu 18.** Redis GET lỗi và custom handler cho fallback khiến DB từ 200 reads/s lên gần 2.000 reads/s. Rủi ro chính?

*Gợi ý:* Source overload, p99 tăng, circuit breaker/bulkhead/limit fallback cần được áp dụng.

## Ghi nhớ

**Một kết quả `null` không mặc nhiên là cache miss, còn một ngoại lệ không phải là kết quả “không tồn tại”.** Với Spring Cache, `Cache.get(key)` trả **null wrapper** thường nghĩa miss; wrapper tồn tại nhưng `get() == null` có thể là **cached null hit** nếu provider hỗ trợ. `@Cacheable` có thể lưu null theo adapter/configuration; `unless="#result == null"` ngăn put null trong luồng thích hợp, nhưng không tự xóa null cũ. `Optional.empty()`, tập rỗng và business `NOT_FOUND` phải được mô hình hóa theo semantics thật, không nhầm với timeout.

**Method nguồn ném exception thông thường không được `@Cacheable` lưu như một result thành công.** Lỗi Redis/Caffeine cache operation có đường xử lý qua `CacheErrorHandler`; bỏ qua GET lỗi có thể fallback nguồn nhưng phải giới hạn tải. `@CachePut` skip null **không evict bản cũ**; `@CacheEvict` trước/sau invocation có trade-off với DB commit và loader race, không tự là distributed transaction. Trong **DATA_CACHING**, hãy quyết định rõ **cache/skip confirmed NOT_FOUND, TTL âm, key scope, after-commit invalidation, version và fallback**; sau đó kiểm chứng bằng **provider integration tests, valid positive/negative hit rate, source QPS, p95/p99, cache errors và freshness** để tối ưu tốc độ **mà không kéo dài dữ liệu sai hoặc che giấu sự cố nguồn**.
