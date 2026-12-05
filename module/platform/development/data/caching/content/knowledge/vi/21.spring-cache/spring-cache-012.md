# Các khả năng TTL và loại bỏ phụ thuộc thư viện cache

## 1. Vì sao cùng một `@Cacheable` mà cache sống khác nhau?

Trong chương **Spring Cache** của module **DATA_CACHING**, giả sử một dịch vụ Spring Boot dùng annotation:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#productId")
public ProductSnapshot findById(String productId) {
    return repository.load(productId);
}
~~~

Ở môi trường phát triển, ứng dụng dùng `ConcurrentMapCacheManager`; một sản phẩm được đọc hôm trước vẫn có thể tồn tại trong cache hôm sau nếu không bị xóa. Khi chuyển sang Caffeine với `expireAfterWrite(30s)`, request sau 30 giây có thể phải nạp lại. Khi chuyển sang Redis với TTL 120 giây, entry hết hạn ở Redis; nếu Redis thiếu bộ nhớ, key còn có thể bị loại **trước** TTL tùy eviction policy. **Method và annotation không đổi, nhưng vòng đời cache thay đổi.**

Đây là nguyên tắc cốt lõi: **Spring Cache định nghĩa giao diện truy cập cache và thời điểm gọi cache, còn TTL/expiration, giới hạn dung lượng, chiến lược eviction và nhiều tính chất vận hành khác phụ thuộc vào cache provider**.

Ba nhu cầu sau nghe giống nhau nhưng thực chất khác:

1. **TTL/expiration:** khi nào một entry không còn được xem là hợp lệ theo thời gian?
2. **Eviction do dung lượng:** khi cache đầy, entry nào bị loại để dành chỗ?
3. **Invalidation chủ động:** khi dữ liệu nguồn thay đổi, ứng dụng có chủ động gọi `@CacheEvict`, `Cache.evict` hoặc gửi event không?

Trong DATA_CACHING, cả ba cùng phục vụ mục tiêu **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một cache hit rất nhanh nhưng chứa giá cũ không phải thành công; một TTL rất ngắn làm mọi request chạm database cũng không đạt mục tiêu giảm tải.

### Mục tiêu sau bài học

- Phân biệt **Spring Cache abstraction** với **Caffeine, Redis, ConcurrentMapCache, JCache/Ehcache** hoặc provider cụ thể.
- Xác định provider có hỗ trợ `expireAfterWrite`, `expireAfterAccess`, variable TTL, refresh, maximum size/weight và eviction policy hay không.
- Cấu hình TTL theo **cache region** cho Caffeine và Redis; biết điểm nào Spring Boot property hỗ trợ, điểm nào cần bean.
- Hiểu chính xác `@CacheEvict`, `@CachePut`, `Cache.clear`, `beforeInvocation`, `allEntries` và giới hạn transactional consistency.
- Thiết kế expiration mà không vượt **freshness budget** của nguồn dữ liệu, kể cả khi dùng Caffeine L1 và Redis L2.
- Kiểm thử theo provider thật, đo hit/miss, expiration/eviction, heap/GC, Redis memory, DB QPS, p95/p99 và stale reads.

## 2. Ranh giới của Spring Cache abstraction

Spring Cache cung cấp các thành phần chủ yếu:

| Thành phần | Trách nhiệm | Điều không tự bảo đảm |
| --- | --- | --- |
| `@EnableCaching` | Kích hoạt cơ chế xử lý cache annotations theo cấu hình | Tạo TTL hay chọn provider phù hợp nghiệp vụ |
| `@Cacheable` | Tra cache; nếu miss, chạy method rồi đưa kết quả vào cache theo rule | Entry hết hạn sau một thời gian cụ thể |
| `@CachePut` | Chạy method và cập nhật cache bằng kết quả | Ghi DB + cache trong một transaction phân tán |
| `@CacheEvict` | Yêu cầu xóa entry hoặc toàn region theo key/allEntries | Tự chạy khi database đổi nếu không có đường gọi tương ứng |
| `@Caching` | Gom nhiều cache annotations | Tính nguyên tử của các caches khác nhau |
| `@CacheConfig` | Chia sẻ default cache names/key generator/resolver | TTL, eviction hay serializer của provider |
| `CacheManager` | Tìm/định nghĩa các cache theo tên | Tất cả cache managers có semantics giống nhau |
| `Cache` | Hợp đồng tra, put, evict, clear; có loading operation tùy implementation | Kích thước, refresh, persistence, replication, consistency mạnh |
| `CacheResolver` | Chọn cache động cho lời gọi | Không tạo tự động một hệ L1/L2 nhất quán |

Ví dụ:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#id")
public ProductSnapshot find(String id) {
    return repository.load(id);
}
~~~

Với cùng annotation, Spring xác định **key và logic kiểm tra hit/miss**; chính `CacheManager` quyết định implementation xử lý key/value. Nếu đổi `CacheManager` từ Caffeine sang Redis, không chỉ latency thay đổi mà còn serialization, TTL/eviction, sharing giữa pods, lỗi mạng, null handling và invalidation semantics.

### 2.1. Phân biệt logical cache name và physical key

`productDetails` là **cache name/region**, không nhất thiết là prefix Redis hoặc tên cấu trúc dữ liệu trên server nếu chưa biết provider configuration.

~~~text
@Cacheable(cacheNames="productDetails", key="'v4:t:' + #tenant + ':p:' + #id")
                   |
                   v
Spring CacheManager -> Cache object tương ứng
                   |
          +--------+----------+
          |                   |
       Caffeine             Redis
    key trong JVM      serialized Redis key có prefix,
                      TTL, codec và server policies
~~~

Key phải đủ tenant, locale, currency, authorization scope hoặc schema version **nếu những dimension ấy ảnh hưởng value**. TTL chỉ khiến một sai cache key hết hạn muộn hơn, không sửa được nguy cơ lẫn dữ liệu.

### 2.2. Không tìm tham số TTL trong `@Cacheable`

Spring Cache annotation chuẩn không cung cấp một tham số TTL thống nhất, chẳng hạn `@Cacheable(ttlSeconds=30)`, cho mọi provider. Nếu gặp annotation tương tự trong một hệ thống, có thể đó là custom annotation hoặc extension, không được mặc định coi là Spring Cache API.

Vì vậy:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#id")
~~~

**không có nghĩa** entry sống 30 giây, 5 phút hoặc mãi mãi. Hãy kiểm tra bean `CacheManager`/`CacheResolver`, cấu hình của region và provider thật trong môi trường chạy.

## 3. Ma trận TTL và eviction theo provider

| Provider thường gặp | TTL/expiration | Giới hạn dung lượng/eviction | Refresh/loader | Phạm vi |
| --- | --- | --- | --- | --- |
| Spring `ConcurrentMapCache` | Không có TTL tự động trong implementation cơ bản | Không có maximum size/weight policy chuyên dụng | Spring có thể gọi loader thông qua Cache API | Một JVM |
| **Caffeine** | `expireAfterWrite`, `expireAfterAccess`, expiry policy tùy entry | `maximumSize` hoặc `maximumWeight`, admission/eviction | LoadingCache, AsyncLoadingCache, `refreshAfterWrite` theo setup | Một JVM |
| **Redis** với `RedisCacheManager` | TTL của Redis key từ cache configuration; có thể cấu hình theo region | Redis `maxmemory` và `maxmemory-policy` quản lý ở server/deployment | Không tự tạo application refresh hoặc distributed single-flight | Shared giữa JVMs |
| **JCache/JSR-107 provider** | `ExpiryPolicy` nếu provider triển khai | Provider-specific limits/eviction | Phụ thuộc API/provider | Tùy provider |
| **Ehcache** | Có cơ chế expiration/lifecycle của Ehcache | Resource pools và eviction theo Ehcache configuration | Phụ thuộc phiên bản/mode | Tùy cấu hình |
| **Custom Cache** | Do implementation quyết định | Do implementation quyết định | Do implementation quyết định | Tùy thiết kế |

Một manager được thêm vào classpath không tự bảo đảm Spring chọn đúng nó. **Nếu có nhiều `CacheManager`**, phải xác định bean mặc định, qualifier, `cacheManager` attribute hoặc `CacheResolver`. Các phiên bản Spring Boot có cơ chế tự cấu hình provider theo dependencies và properties, nhưng một bean custom có thể thay đổi lựa chọn.

### 3.1. Không đánh đồng TTL với eviction

~~~text
ExpireAfterWrite 30s: entry không còn hợp lệ khi qua thời gian quy định.
MaximumSize 10.000: entry có thể bị loại sớm để giữ capacity.
CacheEvict P123: ứng dụng chủ động vô hiệu hóa khi biết dữ liệu thay đổi.
Redis maxmemory: Redis có thể loại key vì thiếu chỗ, dù key chưa hết TTL.
~~~

Một cache entry có thể tồn tại **ngắn hơn TTL** vì bị evict hoặc invalidated, nhưng nếu không có event invalidation thì TTL **không chứng minh dữ liệu nguồn chưa thay đổi**.

### 3.2. Giá trị nào được xem là “cũ”?

Hệ thống cần ít nhất một định nghĩa:

- **Tuổi kể từ cache write:** thời điểm Caffeine put/Redis SET gần nhất.
- **Tuổi kể từ source read:** lúc snapshot thực sự được lấy từ DB/source.
- **Tuổi kể từ source commit:** nguồn có revision/commit timestamp; phải hiểu clock và transaction semantics.
- **Revision thấp hơn dữ liệu mới đã biết:** local event/revision watermark.

Những mốc trên không tương đương. Chọn TTL đúng phải dựa vào **freshness contract**, không chỉ dùng một số giây “cảm giác nhanh”.

## 4. ConcurrentMapCache: rất tiện nhưng không có TTL tích hợp

Spring có `ConcurrentMapCacheManager` thường hữu ích cho học tập, test nhỏ hoặc dữ liệu có vòng đời gắn ứng dụng:

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SimpleCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager(
            "productDetails", "categoryNames"
        );
    }
}
~~~

`ConcurrentMapCache` dùng một concurrent map trong JVM. Entry thường ở lại cho tới khi bị `evict`/`clear`, object cache bị giải phóng hoặc process kết thúc. **Không có `expireAfterWrite(30s)` hay `maximumSize(10_000)` tự động** ở provider này.

### 4.1. Ba hệ quả dễ bỏ sót

1. **Stale không giới hạn theo thời gian:** database đổi nhưng application không evict thì cache vẫn có thể trả snapshot cũ.
2. **Memory growth:** query keys/tenant variants tăng làm map giữ thêm values, GC/heap chịu áp lực.
3. **Mỗi pod giữ một map riêng:** pod A evict không làm pod B tự xóa bản sao.

### 4.2. Null caching không giống native ConcurrentHashMap

Native `ConcurrentHashMap` không cho null value; nhưng Spring `ConcurrentMapCache` có thể dùng marker nội bộ để biểu diễn null khi cấu hình cho phép. Vì vậy, phải xem behavior thực của `CacheManager` thay vì suy ra từ kiểu map nền. Một null được cache như “không tìm thấy” có thể trở nên stale khi entity được tạo sau đó.

### 4.3. Trường hợp có thể chấp nhận

Một map tên các mã quốc gia immutable nạp lúc startup, không chứa dữ liệu nhạy cảm, key cardinality nhỏ và process restart định kỳ có thể dùng `ConcurrentMapCache` nếu đã xác định rõ lifecycle. Nhưng đối với giá, tồn kho, quyền hoặc dữ liệu nguồn đổi thường xuyên, **thiếu TTL/size cap** là vấn đề thiết kế phải giải quyết, không thể chỉ thêm `@Cacheable`.

## 5. Caffeine: TTL và giới hạn dung lượng được cấu hình tại provider

Caffeine phù hợp làm **L1 cache trong JVM** với chính sách capacity/expiration cụ thể. Spring có adapter `CaffeineCacheManager` để `@Cacheable` làm việc với provider này.

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineConfiguration {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productDetails", "categoryNames"
        );
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
        );
        return manager;
    }
}
~~~

Giả định cache support đã được kích hoạt (`@EnableCaching` hoặc cơ chế cấu hình tương ứng) và dependency Caffeine/Spring cache integration có mặt. Ở ví dụ trên, hai cache names được tạo bởi cùng manager nên dùng **chính sách builder chung** 45 giây và capacity theo từng cache instance; không suy `maximumSize(20_000)` là quota tổng chia cho cả hai regions.

### 5.1. `expireAfterWrite`: hết hạn theo lần tạo/cập nhật entry

~~~text
00:00  @Cacheable miss -> method load v12 -> Caffeine put v12
00:20  @Cacheable hit  -> trả v12
00:44  @Cacheable hit  -> trả v12
00:45+ Entry quá hạn -> method có thể chạy lại và cache v13
~~~

Một lượt read hit **không tự gia hạn** `expireAfterWrite`. Nhưng một `put`/replacement được provider nhận có thể bắt đầu khoảng expiration mới. Nếu value mới được lấy từ một Redis L2 snapshot đã cũ 90 giây, tuổi Caffeine write **không bằng tuổi nguồn**.

### 5.2. `expireAfterAccess`: hết hạn khi không được sử dụng

~~~java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterAccess(Duration.ofMinutes(5))
    .recordStats();
~~~

Hot key được truy cập liên tục có thể sống rất lâu trong cache. Do đó `expireAfterAccess` thích hợp để loại các **key ít sử dụng**, nhưng **không phải một hard freshness bound** cho giá hoặc thông tin nghiệp vụ thay đổi.

### 5.3. Kết hợp expiration theo write và access

Một số trường hợp muốn **không dùng snapshot quá 60 giây kể từ write**, đồng thời **loại key không được dùng trong 10 giây** để tiết kiệm heap:

~~~java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .expireAfterAccess(Duration.ofSeconds(10));
~~~

Entry hết hạn khi chính sách expiration tương ứng cho thấy nó không còn hợp lệ. Không hiểu đây là “60 + 10 = 70 giây”. TTL chỉ là giới hạn ở tầng cache; nguồn có thể đổi trước hạn.

### 5.4. Per-entry expiry và deadline nghiệp vụ

Một số giá trị có hạn khác nhau, chẳng hạn flash-sale price 5 giây và product description 1 giờ. Caffeine hỗ trợ **variable expiration** qua API `Expiry<K,V>`. Khi dùng, tính duration từ thông tin đáng tin (`freshUntil`), tránh overflow/clock skew và định nghĩa behavior khi còn ≤ 0.

Đây là **chính sách trực tiếp của Caffeine**, không phải một thuộc tính TTL chuẩn trên Spring `@Cacheable`. Nếu ứng dụng không cần per-entry TTL, cấu hình fixed TTL theo cache region thường dễ kiểm thử hơn.

### 5.5. Logical expiration khác physical cleanup

Một entry expired không còn được trả như hit hợp lệ, nhưng thời điểm nó được **dọn vật lý khỏi heap**, khi removal listener chạy hoặc khi GC thu hồi object, phụ thuộc hoạt động truy cập và maintenance của cache. Không coi thời điểm deadline là lời hứa một background thread sẽ lập tức xóa object đúng mili-giây.

Nếu cần chủ động maintenance trong tình huống đặc biệt, Caffeine có API `cleanUp()` và các tùy chọn scheduling theo provider/version; nhưng gọi maintenance không phải chiến lược thay TTL đúng.

## 6. Caffeine eviction: `maximumSize` và `maximumWeight` không phải TTL

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats();
~~~

`maximumSize` yêu cầu Caffeine quản lý giới hạn số entries với cơ chế admission/eviction; **một entry có thể bị loại trước 2 phút** nếu cache đầy. Đổi lại, cache không cần giữ vô hạn các key hiếm được truy cập.

### 6.1. Khi các entry có kích thước rất khác nhau

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) -> estimateRetainedBytes(value))
        .build();
~~~

`estimateRetainedBytes` là hàm do ứng dụng định nghĩa, trả một số nguyên không âm và cần được kiểm thử; đây không phải một phương thức Caffeine có sẵn. `maximumWeight` quản lý **tổng trọng số do weigher tính**, không tự biết retained bytes thật từ Java heap. Với value mutable, weight đã đo khi insert có thể không phản ánh size sau khi object bị sửa; ưu tiên immutable value.

`maximumSize` và `maximumWeight` là **hai chính sách capacity thay thế**, không thiết kế như hai hạn độc lập trên cùng cache builder.

### 6.2. Caffeine admission và eviction ảnh hưởng hit ratio

Nếu 500 hot products chiếm phần lớn lượt đọc nhưng request search tạo hàng trăm nghìn keys một lần, cache không nên giữ toàn bộ long-tail. Eviction policy và giới hạn heap quyết định hot set có được giữ lại.

Đo:

- Caffeine hit/miss và eviction count.
- Estimated size/estimated weight theo provider.
- Heap used, GC pauses và container restarts.
- Source load QPS và p95/p99 sau cold miss/eviction.

Không suy một cache có hit rate 95% là an toàn về độ mới; stats không tự kiểm `sourceRevision`.

### 6.3. Refresh không phải loại bỏ

`refreshAfterWrite` của Caffeine làm một **loading cache** đủ điều kiện nạp mới khi được đọc sau một khoảng. Nó **không tự xóa key đúng hạn** và không phải cron quét mọi key.

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<ProductKey, ProductSnapshot> loading =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofMinutes(2))
        .build(key -> repository.loadSnapshot(key));
~~~

Đây là ví dụ **Caffeine LoadingCache trực tiếp**, không phải mặc định mọi `@Cacheable` sẽ dùng LoadingCache với refresh. Một cache tạo bằng `CaffeineCacheManager#setCaffeine` và đường Spring Cache annotation có thể có cơ chế loading khác; **không dùng `refreshAfterWrite` với cache thủ công không có loader rồi mặc định nó chạy**. Khi cần refresh, thiết kế rõ loader/reload executor, source budget, hard freshness deadline và test đúng version/provider.

### 6.4. Bảng phân biệt chính sách Caffeine

| Cơ chế | Khi nào xảy ra? | Entry có thể bị nạp lại? | Không bảo đảm |
| --- | --- | --- | --- |
| `expireAfterWrite` | Đến thời hạn từ write/replacement | Miss tiếp theo có thể load | DB chưa đổi trước hạn |
| `expireAfterAccess` | Không được truy cập đủ lâu | Miss tiếp theo có thể load | Tuổi tối đa của hot value |
| `maximumSize` | Cache chịu capacity/admission pressure | Sau eviction có thể miss/load | Giữ tất cả key tới TTL |
| `maximumWeight` | Tổng trọng số cần điều chỉnh | Sau eviction có thể miss/load | Đo byte heap tự động chính xác |
| `refreshAfterWrite` | Read một entry đủ điều kiện refresh | Có thể refresh nền | Mọi key tự refresh đúng giờ |
| `invalidate(key)` | Ứng dụng chủ động gọi | Lần read sau có thể load | Thông báo tự động tới JVM khác |

## 7. RedisCacheManager: TTL là chính sách Redis key, không phải annotation

Khi dùng Spring Data Redis, `RedisCacheManager` tạo các cache backed by Redis. Một cache entry thường là một Redis key cùng serialized value; Redis `EXPIRE`/`PEXPIRE` xác định vòng đời key theo configuration.

Ví dụ cấu hình Java:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachesConfiguration {
    @Bean
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(90))
                .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "productDetails", defaults.entryTtl(Duration.ofSeconds(30)),
            "categoryNames", defaults.entryTtl(Duration.ofMinutes(15)),
            "searchResults", defaults.entryTtl(Duration.ofSeconds(20))
        );

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(regions)
            .build();
    }
}
~~~

Các thời gian là **giá trị minh họa**. Cần xác định dựa trên tần suất thay đổi dữ liệu, stale budget, tải đọc/ghi, hit ratio và source QPS. Đoạn code minh họa API cấu hình thông dụng trong Spring Data Redis; kiểm tra phiên bản dependency trước khi áp dụng nguyên văn.

### 7.1. TTL theo cache name

Trong cấu hình trên:

| Cache name | TTL ví dụ | Mục đích |
| --- | ---: | --- |
| `productDetails` | 30 giây | Sản phẩm có thể thay đổi giá hiển thị |
| `categoryNames` | 15 phút | Tên category đổi ít hơn |
| `searchResults` | 20 giây | Result set phụ thuộc query và dữ liệu index thay đổi |
| Region không khai báo riêng | 90 giây | Default nếu manager cho phép dùng region động |

Việc `@Cacheable(cacheNames="categoryNames")` dùng 15 phút ở đây xuất phát từ **RedisCacheConfiguration của region**, không phải annotation. Nếu ứng dụng đổi manager sang Caffeine, map TTL này **không tự theo sang provider mới**.

### 7.2. Spring Boot property cho một policy đơn giản

Khi dùng Spring Boot auto-configuration và **không thay bằng bean quản lý custom**, có thể khai báo theo convention tương ứng phiên bản:

~~~yaml
spring:
  cache:
    type: redis
    cache-names: productDetails,categoryNames
    redis:
      time-to-live: 90s
      cache-null-values: false
~~~

Property `spring.cache.redis.time-to-live` có thể đặt TTL mặc định cho các cache được Boot auto-configure. Nó **không phải tự động cấu hình TTL riêng cho mọi cache name**. Muốn TTL khác nhau theo region, ví dụ dùng `RedisCacheManagerBuilderCustomizer`/`RedisCacheConfiguration` phù hợp phiên bản, hoặc bean manager explicit.

Nếu ứng dụng **đã có bean `CacheManager` custom**, đừng giả định property Boot phía trên vẫn override bean đó. Kiểm effective CacheManager/configuration ở runtime.

### 7.3. Một số lỗi TTL Redis thường gặp

~~~redis
SET product:K "snapshot-v12"
TTL product:K
EXPIRE product:K 60
TTL product:K
~~~

- `TTL` trả `-1` khi key tồn tại nhưng không có expiration; `-2` khi key không tồn tại.
- Nếu dùng Redis operations trực tiếp `SET key value` rồi `EXPIRE` thành **hai command**, client crash giữa chúng có thể để lại key không TTL. Dùng `SET ... EX`/`PX` hoặc atomic script/transaction khi cần.
- `RedisCacheManager` được cấu hình TTL khác với việc một method tùy ý dùng `StringRedisTemplate` ghi key; template writes **không tự thừa hưởng TTL của manager**.
- `RedisTemplate` có thể dùng key serializer/prefix khác `RedisCacheManager`. Không tự `DEL` một tên key do mình đoán nếu physical key được encode khác.
- Khi Redis key bị evict trước hạn, lần `@Cacheable` kế tiếp có thể load lại; không coi `TTL 30s` là lời hứa key sẽ luôn tồn tại đủ 30 giây.

### 7.4. TTL thay đổi theo từng entry

Một số phiên bản Spring Data Redis hỗ trợ **TTL function/dynamic TTL** để tính từ key/value. Đây là provider/version-specific API, không phải một tham số tiêu chuẩn của Spring Cache annotations. Phải kiểm đúng API (`TtlFunction` hoặc khả năng tương ứng), version Spring Data Redis/Redis server, semantics null/zero duration, overflow và serialization.

Nếu ứng dụng cần `freshUntil` riêng mỗi entity, một thiết kế khác là xây adapter với Redis operations explicit, dùng TTL từ **thời gian còn lại**:

~~~text
remaining = snapshot.freshUntil - trustedNow
effectiveRedisTtl = min(regionTtl, remaining)
if remaining <= 0:
    không publish snapshot như bản còn mới
~~~

**Không reset tuổi nguồn** chỉ vì snapshot vừa được ghi lại từ một tầng cache khác. Với Redis server vắng mặt trong vài giây và có replica stale, mốc `freshUntil` vẫn phải được kiểm ở service nếu correctness contract yêu cầu.

### 7.5. Time-to-idle trong Redis phải được xác nhận riêng

`expireAfterAccess` của Caffeine và TTL của Redis key **không mặc nhiên giống nhau**. Một Redis `GET` thường không tự gia hạn TTL đang có. Một số phiên bản Spring Data Redis hỗ trợ mô phỏng **time-to-idle** bằng command như `GETEX` khi Redis server hỗ trợ; cần bật cấu hình tương ứng và đánh giá chi phí/semantics.

Vì vậy không viết tài liệu kiểu “Redis TTL 60 giây được reset mỗi lần `@Cacheable` hit” nếu manager/command thực tế không làm như vậy.

## 8. Redis eviction do maxmemory: khác hoàn toàn TTL theo cache region

Redis quản lý bộ nhớ ở cấp instance/shard và có thể loại keys khi đạt `maxmemory` theo `maxmemory-policy`.

| Chính sách Redis | Ý nghĩa khái quát | Rủi ro cần hiểu |
| --- | --- | --- |
| `allkeys-lru` | Chọn keys để loại theo ước lượng độ gần đây truy cập | Key chưa hết TTL có thể mất |
| `allkeys-lfu` | Ưu tiên keys thường được dùng hơn, theo ước lượng | Không bảo đảm giữ mọi key nóng |
| `volatile-lru` | Chỉ xét keys có TTL khi cần evict | Keys không TTL có thể làm memory khó giải phóng |
| `volatile-ttl` | Ưu tiên keys có TTL ngắn trong tập eligible | Độ giá trị/cache cost không nhất thiết tương ứng TTL |
| `noeviction` | Không tự loại key để nhận writes vượt budget | Write/cache put có thể thất bại vì memory |

Các policy và chi tiết behavior phụ thuộc Redis version/cấu hình. **Spring `RedisCacheConfiguration.entryTtl(30s)` không chọn Redis `maxmemory-policy`**; một policy được quản trị ở server không tự được điều khiển từ annotation.

### 8.1. Vấn đề khi dùng chung Redis cho dữ liệu có mức rủi ro khác nhau

Nếu Redis giữ cả **cache product có thể tái tạo** và **state duy nhất của session/rate-limit/lock quan trọng**, `allkeys-lru` có thể evict keys có hậu quả nghiêm trọng. Nên tách workload hoặc thiết kế durability/correctness rõ. Redis cache loss là điều có thể chấp nhận khi source phục hồi được; Redis **không nên là nguồn duy nhất** cho dữ liệu nghiệp vụ không thể mất chỉ vì ứng dụng dùng RedisCacheManager.

### 8.2. Redis key eviction không tự xóa Caffeine L1

~~~text
Pod A Caffeine: key K -> v12
Redis L2:        key K -> v12
Redis evicts K vì maxmemory.
Pod A tiếp tục trả v12 nếu L1 hit.
~~~

Nếu chính sách yêu cầu L1 không phục vụ khi L2 key đã mất, cần invalidation/tracking/version check cụ thể. Ngược lại, nếu L1 vẫn được phép trả trong `freshUntil`, điều đó có thể làm giảm miss burst. **Không mặc định hai cache tiers có cùng eviction lifecycle**.

### 8.3. Expiration và eviction có thể gây cache stampede

1. 5.000 hot keys cùng hết TTL đúng thời điểm.
2. Nhiều pods đồng thời miss Redis và local cache.
3. Mỗi pod tự query DB, database bị quá tải.
4. Retry tăng làm latency kéo dài và lỗi lan rộng.

TTL jitter dưới hard freshness cap, per-key single-flight, nguồn có bulkhead và retry budget, rate-limited prewarm và event invalidation có kiểm soát giúp giảm rủi ro. **Giảm TTL** có thể tăng tính mới nhưng cũng tăng miss/load; phải đo.

### 8.4. Persistence và replication không biến TTL thành correctness guarantee

Một Redis primary có thể ACK cache write trước khi replica nhận, rồi failover mất entry/version mới nhất. Redis restore từ snapshot cũ cũng có thể làm value cũ quay lại. TTL server có thể giới hạn tuổi key, nhưng không tự chứng minh sourceRevision của value là mới nhất sau failover. Sử dụng metadata revision và source validation theo hợp đồng nghiệp vụ.

## 9. JCache, Ehcache và các provider khác: tên abstraction không tạo cùng chính sách

Spring có thể tích hợp với JCache/JSR-107 hoặc provider như Ehcache tùy phiên bản và cấu hình. Khi dùng các công nghệ này, TTL và eviction xuất phát từ **expiry policy, resource pools và behavior của provider**, không từ một phép suy luận rằng tất cả cache đều giống Caffeine/Redis.

### 9.1. JCache và `ExpiryPolicy`

JCache định nghĩa các khái niệm như expiry khi **creation**, **access** hoặc **update** qua `ExpiryPolicy`. Nhưng cần xác minh provider áp dụng chính sách nào, phạm vi cache manager nào và Spring đang dùng `JCacheCacheManager` hay một adapter khác. Mốc creation/access/update có thể khác semantics `expireAfterWrite` của Caffeine hoặc Redis key TTL.

Các câu hỏi trước khi triển khai:

1. Entry có hết hạn sau creation, access, update, hay kết hợp các mốc?
2. Có size/weight cap thực sự không, hay chỉ có expiration?
3. Provider quản lý cache ở heap, off-heap, disk hay cluster? Các tầng có chính sách eviction khác nhau không?
4. Cùng tên cache region ở hai deployments có dùng **cùng provider config** không?
5. Provider xử lý null, exceptions, listener callback và transaction awareness ra sao?

Không đưa một code sample `ExpiryPolicy` của phiên bản thư viện khác vào production nếu chưa kiểm package (`javax.cache`/tương thích Jakarta), dependency và provider version.

### 9.2. Ehcache và resource pools

Ehcache có cơ chế expiration và giới hạn tài nguyên riêng; cấu hình có thể dùng heap/off-heap/disk tùy setup. Một object được xem là expired theo policy không đồng nghĩa tất cả tier đã giải phóng storage đồng thời. Thay Spring `CacheManager` không tự đồng bộ các eviction policies này sang Redis hoặc Caffeine.

### 9.3. Custom implementation của Spring Cache

Spring cho phép viết adapter `Cache`/`CacheManager` riêng. Nếu tổ chức tạo “TwoLevelCacheManager” để dùng Caffeine + Redis, **các khả năng TTL/eviction/invalidation của nó là hành vi do code custom quyết định**. Chỉ thấy class implements `Cache` không chứng minh:

- L1 và L2 chia sẻ absolute freshness deadline.
- L1 invalidation được broadcast tới mọi pod.
- Ghi value vào cả hai tiers là một operation nguyên tử.
- Source loader được hợp nhất trên toàn cụm.
- `clear()` chỉ xóa đúng những keys thuộc region, an toàn với Redis Cluster.

Muốn dùng custom manager, phải có integration tests và tài liệu contract riêng, không dựa hoàn toàn trên annotation.

## 10. `@CacheEvict`: xóa chủ động, không phải eviction tự động vì bộ nhớ

Spring có annotation `@CacheEvict` để ứng dụng chủ động yêu cầu một hoặc nhiều entries bị loại khỏi cache.

~~~java
import org.springframework.cache.annotation.CacheEvict;

@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId"
)
public void invalidateProduct(String tenantId, String productId) {
    // Lời gọi được Spring cache interceptor xử lý.
}
~~~

**`@CacheEvict` là invalidation do application logic**, không phải `maximumSize`/`maxmemory` eviction. Nếu source database thay đổi qua một service khác mà không có lời gọi hoặc domain event, annotation này không tự chạy.

### 10.1. `allEntries = true`: vô hiệu hóa cả cache region

~~~java
@CacheEvict(cacheNames = "categoryNames", allEntries = true)
public void invalidateAllCategoryNames() {
    // Xóa toàn region được quản lý bởi provider.
}
~~~

Với Caffeine, xóa toàn local region có thể nhanh nhưng gây cold miss. Với Redis, provider phải xóa nhiều physical keys của region; chi phí và cách tìm keys phụ thuộc implementation, prefix, batch strategy và cluster topology. Không mặc định `allEntries=true` là một **single atomic Redis operation** hoặc một global broadcast tới các JVM khác có Caffeine riêng.

Khi đã dùng `allEntries=true`, key expression không được hiểu là “lọc một phần entries”; phải chỉ định phạm vi qua cache region/config hoặc một giao thức chọn lọc khác.

### 10.2. `beforeInvocation` mặc định và thời điểm xóa

~~~java
// Default: cache eviction được áp dụng sau method thành công.
@CacheEvict(
    cacheNames = "productDetails",
    key = "#id",
    beforeInvocation = false
)
public void invalidateAfterMethod(String id) {
    // ...
}

// Xóa trước khi method chạy, kể cả sau đó method thất bại.
@CacheEvict(
    cacheNames = "productDetails",
    key = "#id",
    beforeInvocation = true
)
public void invalidateBeforeMethod(String id) {
    // ...
}
~~~

Với `beforeInvocation=false` (mặc định), interceptor thường thực hiện eviction sau khi method kết thúc **thành công theo invocation semantics**. Với `true`, eviction chạy trước method và **không phụ thuộc method có thành công hay không**.

**Đừng suy “sau method thành công” luôn bằng “sau DB transaction commit”.** Thứ tự proxy advices, transaction boundary và transaction-aware cache wrappers có thể làm cache eviction xảy ra trước commit hoặc được trì hoãn theo provider/config; phải test trên cấu hình thực tế.

### 10.3. Một key trong annotation cần khớp key đã cache

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.find(tenantId, productId);
}

@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public void invalidate(String tenantId, String productId) {
    // ...
}
~~~

Đọc và xóa dùng **cùng canonical key**. Nếu method find dùng `SimpleKey(tenant,id)` mặc định còn invalidate dùng String `tenant:id`, Spring có thể không tìm được mapping để xóa. Trong hệ có custom `KeyGenerator`, hãy tái sử dụng cùng generator/quy tắc rõ ràng.

### 10.4. `@CacheEvict` có thể điều kiện

~~~java
@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId",
    condition = "#tenantId != null"
)
public void invalidateIfScoped(String tenantId, String productId) {
    // ...
}
~~~

`condition` được đánh giá theo SpEL cache context. Nếu condition không thỏa, eviction có thể không xảy ra. Không dùng điều kiện bất cẩn trên đường invalidation quan trọng; kết hợp validation key và exception policy rõ hơn.

### 10.5. `Cache.evict` và `Cache.clear` trong code

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

void evictByManager(CacheManager manager, String key) {
    Cache cache = manager.getCache("productDetails");
    if (cache == null) {
        throw new IllegalStateException("Unknown cache region");
    }
    cache.evict(key);
}
~~~

API xóa theo key tiện khi event consumer nhận domain event. Nhưng `Cache.clear()` và các phương thức cải tiến theo version có thể khác về timing/atomicity của provider; cần kiểm behavior cụ thể. Không giả định xóa một Redis key còn tự xóa derived Caffeine entries ở những pods khác.

## 11. `@CachePut`, `@Caching` và sự khác nhau với TTL refresh

### 11.1. `@CachePut` chạy method rồi cập nhật cache

~~~java
@CachePut(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot recalculate(
    String tenantId, String productId
) {
    return repository.loadCurrentSnapshot(tenantId, productId);
}
~~~

`@CachePut` không chỉ lấy một entry đã tồn tại: nó thực thi method và đưa **return value** vào cache theo key. Nếu cache provider dùng expire-after-write, update có thể mở một cửa sổ TTL mới tính từ lúc cache write; nếu dùng Redis TTL configured per region, put có thể đặt lại TTL tương ứng.

**Đó không phải bảo đảm return value là DB revision mới nhất.** Nếu method đọc từ replica stale hoặc một callback cập nhật đến sai thứ tự, `@CachePut` vẫn có thể publish dữ liệu cũ hơn. Spring Cache annotation không tự hiểu `sourceRevision`.

### 11.2. `@Caching` gom nhiều thao tác, không tạo transaction toàn bộ

~~~java
import org.springframework.cache.annotation.Caching;

@Caching(evict = {
    @CacheEvict(cacheNames = "productDetails",
        key = "'v4:tenant:' + #tenantId + ':product:' + #productId"),
    @CacheEvict(cacheNames = "searchResults", allEntries = true)
})
public void invalidateProductAndSearch(
    String tenantId, String productId
) {
    // ...
}
~~~

Hai evictions có thể chạy tuần tự theo provider; nếu một operation lỗi mạng giữa chừng, có thể chỉ một region đã bị xóa. Không có một distributed transaction tự động giữa Caffeine, Redis, search index và database chỉ vì nhiều annotations được đặt cùng method.

### 11.3. Cache refresh, cache put và cache eviction khác nhau

| Cơ chế | Ai kích hoạt? | Entry cũ còn dùng được trong lúc chạy? | Tính đúng đắn cần bổ sung |
| --- | --- | --- | --- |
| `@CacheEvict` | App gọi method qua proxy | Sau eviction sẽ miss; request đã giữ reference không bị thu hồi | Commit timing, key đúng, fanout |
| `@CachePut` | App gọi method và ghi return | Tùy khi put hoàn tất; key có thể đang được đọc | Revision guard, transaction |
| Caffeine refresh | Provider khi entry đủ điều kiện/được đọc | Có thể trả value cũ trong lúc refresh | Hard freshness deadline, load errors |
| Redis TTL expiry | Redis theo mốc TTL | Entry hết hạn không là hit Redis hợp lệ | Source loader, stampede, data age |
| Capacity eviction | Caffeine/Redis theo memory budget | Bị loại có thể gây miss bất kỳ lúc nào | Fallback và nguồn chịu tải |

Những đường thao tác cache khác nhau có thể cùng ảnh hưởng một key. Khi writer/event/loader đến sai thứ tự, một thao tác `put` muộn có thể làm xuất hiện lại snapshot vừa invalidated; phải kiểm thử race, không chỉ kiểm thứ tự của các annotation trong source code.

## 12. Nhiều cache regions với TTL khác nhau trong cùng ứng dụng Spring

Một hệ thực tế có thể gồm:

- `productDetails`: nhiều lượt đọc, freshness budget 30 giây.
- `categoryNames`: ít thay đổi, cache 15 phút.
- `searchResults`: kết quả phụ thuộc query/filter và chỉ giữ 10 giây.
- `authorizationDecisions`: có thể cần kiểm tra nguồn mỗi lượt hoặc coherence chặt, không nên mặc định cache lâu.

Có **hai cách** thiết lập per-region policies, mỗi cách có đánh đổi.

### 12.1. Một CacheManager tùy biến có các Caffeine caches khác nhau

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;

@Configuration
@EnableCaching
class PerRegionCaffeineConfiguration {
    @Bean
    SimpleCacheManager cacheManager() {
        Cache products = new CaffeineCache(
            "productDetails",
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build()
        );

        Cache categories = new CaffeineCache(
            "categoryNames",
            Caffeine.newBuilder()
                .maximumSize(2_000)
                .expireAfterWrite(Duration.ofMinutes(15))
                .recordStats()
                .build()
        );

        Cache search = new CaffeineCache(
            "searchResults",
            Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(10))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(products, categories, search));
        return manager;
    }
}
~~~

Đoạn code dùng các types hỗ trợ `CaffeineCache`/`SimpleCacheManager` trong Spring Framework phù hợp. Mỗi `CaffeineCache` có **cache object riêng**, chính sách expiration/capacity riêng; Spring gọi qua cùng `CacheManager`. Bean được Spring quản lý sẽ được khởi tạo theo lifecycle của nó. Trong hệ thật, phải xét null caching, key generator, metrics exposure và test.

**Giới hạn:** cấu hình này là **L1 local per JVM**, không chia sẻ entries qua các pods. Một `@CacheEvict` trên pod A không evict Caffeine của pod B.

### 12.2. Nhiều CacheManagers: chọn rõ trong annotation

~~~java
@Bean("fastCacheManager")
CaffeineCacheManager fastCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productDetails");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30)));
    return manager;
}

@Bean("slowCacheManager")
CaffeineCacheManager slowCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("categoryNames");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(2_000)
        .expireAfterWrite(Duration.ofMinutes(15)));
    return manager;
}

@Cacheable(
    cacheManager = "fastCacheManager",
    cacheNames = "productDetails",
    key = "#p0"
)
public ProductSnapshot product(String productId) {
    return repository.load(productId);
}
~~~

Đây là các đoạn minh họa thuộc classes cấu hình/service có imports cần thiết. Khi có nhiều managers, cache interceptor phải biết **manager nào** thông qua annotation hoặc thiết lập global default. Nếu các manager cùng có cache name `productDetails`, một lựa chọn sai có thể làm TTL thay đổi âm thầm giữa environments.

### 12.3. Vì sao không cấu hình một TTL cho mọi data?

Áp cùng TTL 60 giây cho tên category, giá, search results và quyền:

- Tên category ít đổi phải reload quá nhiều.
- Giá có thể bị stale quá lâu nếu contract chỉ cho phép 5 giây.
- Search results có key cardinality cao, memory pressure khác product details.
- Quyền bị thu hồi có thể phải được xác minh ở nguồn tin cậy tại điểm quyết định.

Chọn policy theo **business impact, write/read ratio, data source load cost, size và acceptable staleness**. Provider chỉ thực thi con số/cơ chế; nó không biết quyết định nghiệp vụ nào đúng.

## 13. Annotation có hiệu lực khi nào? Proxy, key, null và exception

TTL được cấu hình đúng vẫn có thể **không được sử dụng** nếu method call không đi qua Spring cache interceptor.

### 13.1. Self-invocation bỏ qua proxy trong mode phổ biến

~~~java
@Service
class ProductService {
    public ProductSnapshot getForApi(String id) {
        return this.findCached(id); // Self-invocation, thường không qua proxy.
    }

    @Cacheable(cacheNames = "productDetails", key = "#id")
    public ProductSnapshot findCached(String id) {
        return repository.load(id);
    }
}
~~~

Trong **Spring proxy mode**, lời gọi trực tiếp `this.findCached(...)` từ cùng object thường không được cache interceptor xử lý. Kết quả là mỗi request có thể chạm DB và **không có entry được tạo**, khiến người học nhầm TTL quá ngắn. Cần gọi qua bean proxy đúng hoặc tách trách nhiệm vào bean khác; các proxy mode/AspectJ setups khác có thể có behavior khác.

### 13.2. Cache key mặc định và key tùy chỉnh

Khi không chỉ định `key`, Spring dùng key generator theo cấu hình, thường là `SimpleKeyGenerator` với semantics:

- Không có tham số: một key mặc định chung.
- Một tham số: chính tham số đó nếu hợp lệ.
- Nhiều tham số: composite key.

Đổi từ `find(id)` sang `find(tenantId,id)` hoặc thêm locale có thể thay key semantics. Dùng key expression rõ nếu scope quan trọng:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':locale:' + #p1 + ':p:' + #p2"
)
public ProductSnapshot find(
    String tenantId, String locale, String productId
) {
    return repository.load(tenantId, locale, productId);
}
~~~

Key tạo bằng String interpolation phải có quy tắc encode/canonicalization để các trường chứa delimiter không gây collision; nếu dữ liệu nhạy cảm, không in raw identifiers vào key/log. Cấu hình TTL không sửa được việc hai tenants vô tình cùng key.

### 13.3. Null caching và negative caching

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    unless = "#result == null"
)
public ProductSnapshot findMaybe(String id) {
    return repository.findOrNull(id);
}
~~~

`unless` có thể ngăn cache một kết quả null theo điều kiện; provider khác nhau có thể hỗ trợ biểu diễn null qua sentinel, cấm null hoặc tùy cấu hình. Nếu “not found” là kết luận DB đáng tin và muốn **negative cache**, nên dùng kiểu value riêng (`Found`/`NotFound`) với TTL ngắn/phù hợp, thay vì coi mọi `null` là nhau.

**Không biến exception/timeout thành NotFound**: nếu DB hoặc Redis unreachable, đó không phải bằng chứng entity không tồn tại. Caching lỗi tạm thời quá lâu có thể làm lỗi kéo dài ngay cả sau khi source phục hồi.

### 13.4. `condition` và `unless` không làm provider hiểu TTL

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    condition = "#id != null",
    unless = "#result == null"
)
public ProductSnapshot find(String id) { /* ... */ }
~~~

`condition` quyết định lời gọi có đủ điều kiện cache hay không, thường được đánh giá trước khi thực thi method; `unless` có thể veto việc đưa **kết quả** vào cache sau method. Cả hai **không** định nghĩa expiration, max size, memory eviction hay invalidate khi DB đổi.

### 13.5. `sync = true` và loader đồng thời

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    sync = true
)
public ProductSnapshot find(String id) {
    return repository.load(id);
}
~~~

`sync=true` yêu cầu provider phối hợp load cho cùng key khi hỗ trợ. Không mặc định mọi provider hỗ trợ như nhau; Spring áp dụng một số giới hạn cho cách phối hợp `sync=true` với các tùy chọn annotation khác (ví dụ `unless` hoặc nhiều caches), tùy framework version.

**Không phải distributed lock.** Với Caffeine local ở 12 pods, mỗi pod vẫn có thể nạp cùng key một lần. Với Redis bị miss cùng lúc, source có thể nhận 12 requests; cần L2 coordination hoặc source bulkhead nếu tải không chấp nhận.

### 13.6. Cache errors và fallback

Một `CacheErrorHandler` custom có thể thay cách Spring xử lý cache read/write/evict errors so với mặc định. Nếu middleware **nuốt Redis timeout như miss** và để mọi request chạy loader, Redis outage có thể biến thành DB overload. Nếu nuốt lỗi **evict**, bản cũ có thể sống lâu hơn contract.

Phải phân biệt:

~~~text
CACHE_HIT         -> entry đúng policy, có value.
CACHE_MISS        -> không có entry hợp lệ trên provider.
CACHE_UNAVAILABLE -> timeout/connection/failover lỗi.
SOURCE_NOT_FOUND  -> DB/source xác nhận entity không tồn tại.
SOURCE_UNAVAILABLE -> DB/source không thể kết luận.
~~~

Thiết kế retry, timeout, circuit breaker và fallback theo trạng thái, không có một phép “cache fail → database query” vô điều kiện cho mọi lỗi.

## 14. Giao dịch database, `@CacheEvict` và race không do provider tự sửa

Caffeine và Redis có TTL/eviction, nhưng **không tham gia nguyên tử vào transaction PostgreSQL** của ứng dụng.

### 14.1. Evict trước commit có thể nạp lại dữ liệu cũ

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN, UPDATE P123 revision 21
    W->>C: EVICT P123 trước COMMIT
    R->>C: GET P123 -> miss
    R->>D: SELECT từ snapshot committed
    D-->>R: revision 20
    R->>C: PUT revision 20
    W->>D: COMMIT revision 21
    Note over C: Cache có thể giữ v20 tới lần vô hiệu hóa kế tiếp
~~~

Nếu transaction rollback, eviction trước commit cũng khiến cache bị xóa vô ích. **Đổi `beforeInvocation` không tự đồng bộ với DB transaction**, vì thứ tự proxy advices không đồng nhất với transaction commit boundary.

### 14.2. Evict sau commit tốt hơn nhưng vẫn có cửa sổ lỗi

Một đường hợp lý hơn:

~~~text
DB transaction:
    UPDATE product SET revision = 21
    INSERT outbox ProductChanged(revision=21)
    COMMIT cả hai hoặc ROLLBACK cả hai

After COMMIT:
    Relay/CDC publish event
    Consumer evict Redis L2
    Fanout invalidate Caffeine L1 ở các pods
~~~

**Transactional outbox** ghi event record **trước commit và trong cùng transaction** với cập nhật nguồn. Sau commit, publisher/relay xử lý sự kiện bền. Một `@TransactionalEventListener(phase=AFTER_COMMIT)` có thể hữu ích cho callback trong process, nhưng nếu process chết ngay sau commit trước khi callback/publish hoàn tất thì sự kiện vẫn có thể mất; muốn delivery đáng tin cậy cần outbox/CDC hoặc giao thức tương đương.

### 14.3. Read–invalidate–put: loader cũ đến muộn

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as DB
    participant W as Writer
    participant C as Caffeine/Redis
    A->>C: Read K -> miss
    A->>D: Load product K
    D-->>A: snapshot v20
    Note over A: Tạm dừng trước put
    W->>D: COMMIT v21
    W->>C: invalidate K
    A->>C: put v20
    Note over C: Bản cũ được tái đưa vào sau invalidation
~~~

`@Cacheable` không tự biết `sourceRevision` của snapshot. `Caffeine.maximumSize`, `expireAfterWrite` hoặc Redis `entryTtl` cũng không chặn được loader v20 ghi sau event v21.

Giải pháp tùy hợp đồng:

- **Versioned cache key**: dùng key gắn revision/epoch đáng tin, old loader ghi một key cũ không được reader mới dùng.
- **Revision watermark/fencing**: nơi publish kiểm phiên bản tối thiểu và không chấp nhận revision thấp; check và put phải nguyên tử tương đối với invalidation tương ứng.
- **Source validation**: ở điểm quyết định, xác minh DB/metadata đáng tin nếu cần consistency mạnh.
- **Freshness bound**: với dữ liệu được phép stale có giới hạn, TTL và absolute deadline để giới hạn tác hại; không ngộ nhận đây là read-after-write strict.

Với Redis, nếu watermark được lưu **chỉ trong key vừa bị DEL**, nó có thể mất khi xóa/expire/failover; không đủ để bảo vệ sau khi key không còn. Cần lifecycle metadata đáng tin hoặc nguồn để kiểm.

### 14.4. Cập nhật hai cache regions không nguyên tử

Product update có thể ảnh hưởng:

~~~text
productDetails[P123]
searchResults[tenant=42,filter=ssd,page=1]
categoryProducts[C17]
recommendations[segment=retail]
~~~

Evict chỉ `productDetails` không đảm bảo `searchResults` hay `categoryProducts` đã đúng. Một `@Caching(evict=...)` giúp diễn đạt nhiều vùng nhưng không tạo distributed transaction across managers. Cần một **dependency mapping** theo domain events hoặc chọn versioned cache namespaces khi query result có dependency khó xác định.

### 14.5. Rollback cần test trên database thật

~~~text
Given: DB product revision 20 và cache v20.
When: writer UPDATE revision 21 nhưng transaction ROLLBACK.
Then: DB vẫn v20, cache không được chứa v21 như bản committed.
~~~

Một `@CachePut` thực thi trong transaction và publish trước khi commit có thể lưu **uncommitted value** dù DB rollback. TTL 30 giây chỉ làm bản sai hết hạn sau 30 giây, không sửa tính đúng đắn tại thời điểm đã trả. Test giao thức commit/evict/put trong integration environment; đừng chỉ test method annotations bằng mock.

## 15. Caffeine L1 và Redis L2: hai TTL không tự cộng thành độ mới đúng

Một kiến trúc hay dùng:

~~~mermaid
flowchart TD
    Q["API request"] --> A{"Caffeine L1 hit?"}
    A -->|Có và hợp lệ| B["Trả local snapshot"]
    A -->|Không| R{"Redis L2 hit?"}
    R -->|Có và hợp lệ| P["Đưa snapshot vào L1"]
    P --> B
    R -->|Miss| L["Source loader có timeout/bulkhead"]
    L --> D["Database source of truth"]
    D --> V["Check revision + freshness"]
    V --> S["Publish L2 có điều kiện"]
    S --> P
    R -->|Redis unavailable| F["Bounded fallback / lỗi theo contract"]
~~~

Spring cung cấp các `CacheManager` cho từng provider, nhưng **hai beans** Caffeine và Redis không tự tạo luồng L1→L2 ở sơ đồ. Cần custom coordinator/adapter hoặc một multi-level cache implementation có contract và tests rõ.

### 15.1. TTL reset qua tầng là một bẫy

~~~text
10:00:00 Redis L2 nạp product v20 từ nguồn, TTL 120s.
10:01:59 Pod A Caffeine L1 miss, đọc v20 từ L2.
10:02:00 Redis L2 key hết hạn.
10:02:29 L1 TTL 30s (tính từ 10:01:59) mới hết.
~~~

Nếu **freshness budget từ source read** chỉ 120 giây, Caffeine đã kéo dài khả năng phục vụ snapshot lên ~149 giây. Cấu hình “L1 30s, L2 120s” **không tự chứng minh** mọi response không cũ quá 120 giây.

### 15.2. Mang `sourceRevision` và `freshUntil` xuyên tầng

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000,
    "currency": "VND"
  }
}
~~~

Khi nạp từ Redis lên Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Expiry = min(configuredL1Expiry, remaining)
if remaining <= 0:
    không phục vụ như fresh snapshot
~~~

Thời gian trong JSON chỉ để minh họa; ứng dụng thực phải chọn time source và xử lý clock skew/replication delay. Nếu provider TTL cố định không cho per-entry expiration, service cần **kiểm `freshUntil` ở điểm phục vụ** và loại/revalidate snapshot quá hạn, không dựa hoàn toàn vào TTL mới của L1.

### 15.3. Invalidation L2 không tự lan sang L1

~~~text
Pod A L1: v20
Pod B L1: v20
Redis L2: v21 sau writer update
~~~

Nếu L1 vẫn hit, pod A và B **không gọi Redis** để phát hiện v21. Có thể dùng domain event fanout, Redis client-side tracking với connection/reconnect đúng, TTL L1, revision validation hoặc kết hợp. Pub/Sub không replay khi subscriber offline; Streams consumer group chia việc chứ không tự broadcast tới mọi L1.

### 15.4. CacheManager khác nhau có eviction semantics khác nhau

Caffeine L1 có thể loại entry vì `maximumSize`, Redis L2 có thể evict vì `maxmemory`. Cùng một key có thể hit ở L1 nhưng miss ở Redis, hoặc ngược lại. Metrics cần phân biệt **L1 hit, L1 miss → L2 hit, L2 miss → source load**; không ghi “cache hit ratio” chung rồi không biết tầng nào đang tiết kiệm chi phí.

### 15.5. Failover và bộ nhớ lạnh

Khi Redis L2 failover mất một số keys hoặc 12 pods restart cùng lúc, có thể có **hàng nghìn concurrent L2 misses**. `@Cacheable(sync=true)` ở Caffeine có thể giảm duplicate work **trong một pod** nhưng không đảm bảo toàn cụm chỉ có một loader. Dùng source concurrency budget, single-flight, deadline, backoff+jitter và warmup hot-set có rate limit; không để Redis outage tự động dồn mọi request vào DB.

## 16. Đo TTL và eviction đúng cách trong vận hành

### 16.1. Bốn loại hiện tượng cần tách biệt

~~~text
L1 HIT:
    Caffeine trả value mà không gọi Redis.

L1 MISS -> L2 HIT:
    Caffeine không còn value nhưng Redis trả được.

L1 MISS -> L2 MISS -> SOURCE LOAD:
    Cả hai tiers thiếu entry và repository phải chạy.

CACHE UNAVAILABLE:
    Connection, serialization hoặc provider lỗi,
    không được mặc định là miss hợp lệ.
~~~

Nếu gộp cả ba loại miss/unavailable thành một “cache miss”, bạn không thể đánh giá policy TTL nào đang gây tải nguồn hoặc lỗi nào bị che giấu.

### 16.2. Các metric tối thiểu

| Nhóm | Metric/tín hiệu | Câu hỏi vận hành |
| --- | --- | --- |
| Spring abstraction | Cache name, get/put/evict calls, cache manager đã chọn | Annotation có thực sự chạy và dùng đúng provider? |
| Caffeine | Hit/miss, eviction, estimated size, load success/failure | TTL/maximumSize có cân bằng load và memory không? |
| JVM | Heap retained size, allocation/GC pause, pod restart | Cache local có làm p99 tăng vì GC/OOM không? |
| Redis | Keyspace hits/misses, used_memory, evicted/expired keys, command latency | Redis TTL hay memory pressure đang làm key biến mất? |
| Redis routing | Timeout, reconnect, failover duration, replica lag | Redis unavailable có bị xử lý nhầm thành miss? |
| Source | DB QPS, query p95/p99, active connections, retries | Sau expiry/invalidation, tải nguồn có tăng quá budget? |
| Correctness | Stale-age, version mismatch, rejected stale fills | Cache có phục vụ snapshot quá hạn không? |
| Invalidation | Domain event lag, failed evicts, local fanout backlog | Các pods có bỏ lỡ thay đổi nguồn không? |
| User impact | API p50/p95/p99, error rate | Policy TTL mới có cải thiện end-to-end experience? |

Đối với Caffeine, `recordStats()` cho phép đọc các thống kê của provider; với Spring Boot/Micrometer có thể có cache metrics tùy dependency, cache visibility và auto-bind configuration. Không coi “bật `@Cacheable`” là tự sinh đầy đủ metrics, nhất là với custom CacheManager.

### 16.3. Không nhầm expired với evicted

Một key không còn ở Redis vì hết TTL, eviction vì `maxmemory` hoặc lệnh `DEL` từ domain event đều có thể dẫn tới cache miss, nhưng nguyên nhân khác nhau:

- **Expiration:** cần đánh giá TTL đã chọn có ngắn quá không.
- **Capacity eviction:** xem Redis memory budget và `maxmemory-policy`.
- **Explicit invalidation:** xem write rate, event fanout, key dependencies.
- **Cache clear/deploy:** xem warmup/rolling restart và concurrency.

`expired_keys` và `evicted_keys` là các số đếm Redis giúp chẩn đoán nhưng không thay thế điều tra theo cache region; Redis có thể chứa keys của nhiều regions/workloads.

### 16.4. Ước lượng hiệu quả hai tầng

Giả sử request rate `R`, L1 hit ratio `H_1` và L2 hit ratio **trên những request đã miss L1** là `H_2`. Bỏ qua refresh/retry/concurrent duplicate load:

\[
\mathrm{DBLoads/s} \approx R \times (1-H_1)\times(1-H_2)
\]

Ví dụ `R=1.000/s`, `H_1=0,80`, `H_2=0,90`:

\[
1.000 \times 0,20 \times 0,10 \approx 20
\text{ DB loads/giây}
\]

Đây chỉ là **xấp xỉ thiết kế**. Nếu Redis timeout, người dùng đọc một key nóng đồng loạt, background refresh đang chạy hay retry nhiều tầng, DB attempts có thể cao hơn. Nếu single-flight gộp request, loader calls có thể thấp hơn logical misses. Đo cả **requests, misses, loader invocations và source attempts** riêng.

### 16.5. TTL tuning là một tối ưu có nhiều mục tiêu

| Thay đổi | Lợi ích tiềm năng | Tác dụng phụ cần đo |
| --- | --- | --- |
| TTL dài hơn | Hit ratio tăng, source load giảm | Stale window lớn hơn, memory retained lâu |
| TTL ngắn hơn | Giảm tuổi tối đa của snapshot theo policy | Source QPS và miss latency tăng, stampede |
| Maximum size lớn hơn | Giữ được nhiều hot keys hơn | JVM heap/Redis memory tăng |
| Giới hạn size nhỏ hơn | Giảm footprint | Eviction/DB QPS/p99 có thể tăng |
| Prewarm hot keys | Giảm first-request latency | DB load burst nếu thiếu rate limit |
| Event-driven eviction | Giảm stale sau source update | Fanout/invalidation rate, races và replay |

Trong thử nghiệm, giữ **workload, read/write distribution, key skew, pod count và data freshness contract** giống nhau khi so hai TTL. Đừng so dữ liệu giờ thấp điểm với giờ cao điểm rồi kết luận chính sách tốt hơn.

### 16.6. Alert dựa trên hậu quả, không chỉ tham số

“Caffeine TTL = 30 giây” là cấu hình, không phải SLO. SLO có thể là:

~~~text
API p99 <= latency budget đã cam kết.
Stale product display age <= business freshness budget.
DB source QPS <= giới hạn bảo vệ dependency.
Heap usage/GC pause <= capacity budget của pod.
Redis evictions và cache misses không tạo retry storm.
Revoked permission không được quyết định chỉ từ cache stale.
~~~

Không dùng raw product IDs, user IDs hoặc cache keys làm labels metrics cho mỗi request: cardinality cao và có nguy cơ rò thông tin. Dùng cache region, provider, status, shard/zone và error category; điều tra key cụ thể qua sampled logs/traces có kiểm soát.

## 17. Kiểm thử TTL và eviction: sử dụng ticker giả và Redis thật

### 17.1. Test A — Caffeine hết hạn sau write

Ví dụ JUnit 5 dùng ticker giả để không chờ thời gian thật:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineTtlTest {
    @Test
    void expiresAfterThirtySecondsOfWriteTime() {
        AtomicLong fakeNanos = new AtomicLong();
        Cache<String, String> local = Caffeine.newBuilder()
            .ticker(fakeNanos::get)
            .maximumSize(100)
            .expireAfterWrite(30, TimeUnit.SECONDS)
            .build();

        local.put("P123", "revision-12");
        assertEquals("revision-12", local.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(29));
        assertEquals("revision-12", local.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertNull(local.getIfPresent("P123"));
    }
}
~~~

Test kiểm **logical expiry trên lượt đọc**, không đòi `estimatedSize()` lập tức bằng zero tại đúng nanosecond hạn hết. Caffeine có thể dọn vật lý theo maintenance.

### 17.2. Test B — expire-after-access khác expire-after-write

~~~text
1. Cache A cấu hình expireAfterWrite=30s.
2. Cache B cấu hình expireAfterAccess=30s.
3. Cùng put K ở t=0.
4. Đọc K mỗi 10s tới t=60s.
5. Cache A hết hạn theo write deadline.
6. Cache B có thể tiếp tục hit nhờ mỗi lần đọc reset idle interval.
~~~

Điều cần chứng minh: `expireAfterAccess` không đặt một giới hạn độ tuổi cứng cho **hot value**.

### 17.3. Test C — Redis TTL trên cache entry thật

Trong **Redis test/local** (không production):

~~~redis
SET lab:ttl:P123 "v12" EX 3
TTL lab:ttl:P123
GET lab:ttl:P123
~~~

Sau khi đồng hồ thật vượt expiration và Redis xử lý key, `GET` sẽ trả nil. Với Spring RedisCacheManager integration test, cần:

1. Cấu hình region `productDetails` TTL ngắn ở test.
2. Gọi method qua **Spring proxy**, kiểm method loader chạy lần đầu.
3. Gọi lại trước expiry, kiểm hit/loader không chạy.
4. Sau expiry, gọi lại và kiểm loader chạy mới.
5. Kiểm physical Redis key/TTL qua đúng serializer/prefix hoặc đo ở adapter đã cấu hình; không tự đoán tên key.

**Không dùng sleep dài trong unit test** nếu có ticker giả của provider. Redis TTL test là integration test với server thật hoặc test setup điều khiển thời gian phù hợp; tránh biến nó thành flaky assertion đúng một mili-giây.

### 17.4. Test D — eviction do capacity chứ không do TTL

~~~text
Given:
  Caffeine maximumSize=100, TTL=1 giờ.
When:
  Ghi 100 hot keys rồi đọc chúng theo một workload xác định.
  Ghi thêm 10.000 long-tail keys.
Then:
  Cache không giữ vô hạn toàn bộ 10.100 logical keys.
  Theo dõi eviction count, hit ratio và source loads.
~~~

Không assert **chính xác key nào** bị evict theo thứ tự FIFO/LRU tuyệt đối nếu provider không hứa. Admission/eviction policy có thể thay đổi behavior theo access frequency/maintenance; kiểm invariants đúng tầm provider và kết quả workload.

### 17.5. Test E — hai cache regions không dùng chung TTL

~~~text
Given:
  productDetails expireAfterWrite=30s.
  categoryNames expireAfterWrite=15m.
When:
  Lưu mỗi region một entry lúc t=0.
  Tiến thời gian provider giả tới t=31s.
Then:
  ProductDetails không còn trả entry cũ như hit.
  CategoryNames vẫn là hit hợp lệ nếu không bị evict/invalidate.
~~~

Nếu test dùng Spring `SimpleCacheManager` chứa hai Caffeine instances, phải inject ticker giả **vào từng Caffeine instance** để kiểm deterministic. Nếu test chỉ gọi service mock không đi qua Spring proxy, nó không chứng minh configuration region đã được sử dụng.

### 17.6. Test F — `@CacheEvict` đúng key

~~~text
1. Gọi find(tenant=42, id=P123) lần đầu -> repositoryCalls=1.
2. Gọi find lần nữa -> repositoryCalls vẫn =1.
3. Gọi invalidate(tenant=42,id=P123) qua Spring proxy.
4. Gọi find lần nữa -> repositoryCalls=2.
5. Kiểm P124 và tenant=99 không bị xóa nhầm.
~~~

Nếu read cache dùng `SimpleKey(tenant,id)` còn evict dùng String ghép khác, bước 4 có thể vẫn trả cached entry cũ. Đây là lỗi **cache key mismatch**, không phải TTL lỗi.

### 17.7. Test G — `beforeInvocation` và exception

~~~text
Given: cache chứa K = v12.
Case 1: @CacheEvict(beforeInvocation=false), method ném exception.
Expected: không xóa theo default after-success path.

Case 2: @CacheEvict(beforeInvocation=true), method ném exception.
Expected: eviction đã được yêu cầu trước method.
~~~

Test với **provider thật** để kiểm thứ tự và khả năng lỗi của eviction. Đặc biệt với Redis, network failure khi evict có thể dẫn tới exception hoặc custom CacheErrorHandler behavior khác.

### 17.8. Test H — rollback DB không được publish dữ liệu chưa commit

~~~text
1. DB product revision 20, Redis/Caffeine chứa revision 20.
2. Start transaction: UPDATE product revision 21.
3. Giả lập lỗi buộc ROLLBACK.
4. Assert DB vẫn revision 20.
5. Assert cache không phục vụ revision 21 như committed state.
~~~

Nếu annotation `@CachePut` vô tình ghi value mới trước rollback, test sẽ phát hiện. Nếu một `@CacheEvict` chạy sớm khiến cache miss, reader có thể nạp lại v20; điều này không phải sai revision, nhưng có thể lãng phí load và tạo race khi writer commit sau đó.

### 17.9. Test I — read–invalidate–put

~~~text
Reader A cache miss, đọc DB revision 20.
Pause A trước bước cache publish.
Writer B commit DB revision 21 và phát invalidation.
Handler xử lý invalidate K.
Release A để put snapshot revision 20.

Assert theo contract:
  Nếu cấm stale-fill sau event, publish v20 phải bị từ chối,
  hoặc reader mới không được dùng key revision cũ.
~~~

Sử dụng latch/barrier hoặc fault-injection adapter để tạo timeline xác định. **Không trông chờ Thread.sleep() tạo race một cách ngẫu nhiên.** Test cần đo response revision, không chỉ “cache size hiện tại”.

### 17.10. Test J — Redis failover và source protection

~~~text
1. Redis L2 chứa một hot set, Caffeine L1 các pods cũng warm.
2. Inject Redis timeout/connection loss hoặc promote replica ở lab.
3. Theo dõi số L1 misses, DB attempts, retries và connection pool usage.
4. Khi Redis phục hồi, xác minh snapshot revision và stale age.
5. Assert source load concurrency/retry budget không bị vượt.
~~~

Thử một trường hợp Redis restore snapshot cũ: DB revision 21 nhưng Redis trả v20 còn thời gian sống. Test phải chứng minh policy sourceRevision/freshUntil/validation được thực thi đúng; chỉ xác minh Redis `PING` thành công là chưa đủ.

### 17.11. Test K — concurrency với `@Cacheable(sync=true)`

~~~text
Given:
  Caffeine provider hỗ trợ sync loading theo key.
  K chưa được cache.
When:
  100 threads đồng thời gọi cùng proxied @Cacheable method K.
Then:
  Trong một cache instance, không sinh 100 source loads giống nhau
  chỉ vì cùng một key miss, với loader hoàn thành thành công.
Next:
  Chạy test ở 8 pods để chứng minh phạm vi không tự lan toàn cụm.
~~~

Số source loads **trong một JVM** cần được kiểm với provider và framework version cụ thể. Nếu loader ném exception hoặc key bị invalidated liên tục, có thể có nhiều lần thử mới; đừng assert “suốt đời ứng dụng load đúng một lần”.

### 17.12. Test L — invalidation nhiều cache regions

~~~text
1. Cache productDetails[P123] và searchResults[query=ssd,page=1].
2. DB commit sửa P123 khiến search membership thay đổi.
3. Consumer evict productDetails P123 và search results liên quan.
4. Inject lỗi evict giữa hai regions.
5. Kiểm retry/reconciliation/version strategy cho region còn stale.
~~~

Đừng giả định `@Caching(evict=...)` tạo atomic transaction giữa Caffeine, Redis và search index. Test failure paths thay vì chỉ “happy path cả hai evict đều thành công”.

## 18. Chẩn đoán khi TTL/eviction có vẻ “không hoạt động”

### 18.1. Cây quyết định điều tra

~~~mermaid
flowchart TD
    A["Cache trả dữ liệu quá cũ / không tự mất?"] --> B{"Method có đi qua Spring interceptor?"}
    B -->|Không / chưa rõ| P["Kiểm @EnableCaching, proxy, self-invocation"]
    B -->|Có| C{"CacheManager/CacheResolver nào đang chạy?"}
    C -->|ConcurrentMapCache| M["Không có TTL tự động, chọn provider phù hợp"]
    C -->|Caffeine| F["Kiểm expireAfterWrite/Access, region, ticker"]
    C -->|Redis| R["Kiểm RedisCacheConfiguration, prefix, TTL key"]
    C -->|Provider khác| O["Kiểm expiry policy và provider contract"]
    F --> V{"Snapshot từ nguồn có còn trong freshness budget?"}
    R --> V
    M --> V
    O --> V
    V -->|Không| I["Thêm event/revision/freshUntil guard"]
    V -->|Có| S["Đo hit/miss, eviction, p99 và source QPS"]
~~~

### 18.2. Tình huống: cấu hình TTL Spring Boot nhưng key không hết hạn

Kiểm lần lượt:

1. Bean hiện hành có thật là **RedisCacheManager do Boot auto-configure** không? Có bean custom override không?
2. Cache region được method sử dụng có phải tên bạn đã cấu hình không?
3. Method có đi qua proxy và đã cache một entry chưa?
4. Physical Redis key được tạo bằng prefix/serializer nào? Có đang kiểm sai key bằng redis-cli không?
5. Có code khác dùng `StringRedisTemplate` ghi đè vào cùng physical key mà không đặt TTL không?
6. Có operation nào gọi `PERSIST`, `SET` không kèm expiry hoặc thay key format làm mất deadline không?
7. Redis key có tồn tại thực và `TTL` là `-1`, hay key đã mất (`-2`)?

Không đổi TTL trong file YAML rồi kỳ vọng một bean CacheManager do code tạo tự động nhận nó nếu bean không đọc property ấy.

### 18.3. Tình huống: Caffeine eviction tăng mạnh dù TTL dài

Nếu cache `maximumSize(1_000)` nhưng workload có 100.000 distinct keys và hot set vượt 1.000, provider có thể evict trước TTL. Quan sát `evictionCount` và key distribution; TTL dài không cứu được capacity quá nhỏ.

Ngược lại, nếu cache `expireAfterAccess(10m)` và một hot key được đọc mỗi giây, key đó có thể ở lại rất lâu dù DB đã cập nhật. Hãy dùng `expireAfterWrite`, event invalidation hoặc source version checks theo freshness requirement.

### 18.4. Tình huống: `@CacheEvict` được gọi nhưng read vẫn hit

Các nguyên nhân thường gặp:

- Invalidate method bị gọi trực tiếp trong cùng bean nên không qua proxy.
- `cacheNames` khác giữa `@Cacheable` và `@CacheEvict`.
- Key expression khác: `SimpleKey` vs String, tenant/locale bị bỏ quên.
- Evict trên manager A, read dùng manager B.
- Redis L2 bị evict nhưng Caffeine L1 vẫn giữ snapshot.
- Request in-flight nạp lại bản cũ sau invalidation.
- Transaction/callback/event bị lỗi hoặc delivery trễ.
- Condition chặn evict, custom CacheErrorHandler che lỗi.

Không vội thêm `allEntries=true` để “giải quyết” một key mismatch. Xóa toàn region có thể tạo stampede và ảnh hưởng dữ liệu của nhiều tenants không liên quan.

### 18.5. Tình huống: cache hit ratio cao mà API vẫn chậm

Caffeine read hit thường rẻ, nhưng API có thể chậm vì:

- Value quá lớn và serialization/DTO mapping tốn CPU.
- Cache nằm ở Redis, không phải local; mỗi hit vẫn có round trip.
- Provider thiếu pool/connection capacity.
- Nhiều requests bị block tại loader cho một hot key vừa expire.
- Heap/GC pressure làm tăng p99.
- Application còn làm một truy vấn khác ngoài phần được cache.

Phải đo **end-to-end latency**, cache get/put/evict time và source QPS. Một benchmark `map.get()` nanoseconds không phản ánh API p99.

### 18.6. Runbook ngắn khi vừa đổi cache provider

~~~text
1. Ghi lại provider đang chạy trước và sau thay đổi.
2. Kiểm tên regions, serializers, keys và TTL/expiry thực tế.
3. Đo per-region hit/miss và số loader calls.
4. Kiểm expiration vs capacity eviction.
5. Kiểm correctness: revision, freshUntil, tenant isolation.
6. Gây một DB update và quan sát invalidation ở mọi pod.
7. Thử restart/Redis outage rồi kiểm DB QPS và p99.
8. Chỉ kết luận khi SLO và business freshness đều đạt.
~~~

Không thử `FLUSHALL`/`FLUSHDB` trên production để kiểm TTL hoặc đổi provider; dùng test namespace và fault injection có kiểm soát.

## 19. Bài thực hành: chọn TTL và eviction cho các cache regions

### 19.1. Bối cảnh

Một hệ thương mại điện tử có **8 Spring Boot pods**, PostgreSQL là nguồn chân lý. Hiện tại mọi service dùng chung:

~~~java
@Bean
CacheManager cacheManager() {
    return new ConcurrentMapCacheManager(
        "productDetails", "categoryNames",
        "searchResults", "availability"
    );
}
~~~

Mỗi pod giữ khoảng 150.000 cached entries sau một ngày. Product details và search results thường bị stale; heap tăng tới mức GC pause dài. Team muốn dùng Caffeine ở L1, có thể thêm Redis L2 cho những keys đọc thường xuyên giữa pods.

Các giả định bài tập:

| Loại dữ liệu | Phân phối đọc/ghi | Freshness contract minh họa | Hệ quả nếu sai |
| --- | --- | --- | --- |
| Product description | Read-heavy, write hiếm | Cho phép stale tối đa 60 giây từ source read | UI hiện thông tin cũ |
| Display price | Read-heavy, flash-sale writes | Cho phép stale tối đa 5 giây ở UI | Hiển thị giá cũ; checkout vẫn phải xác minh DB |
| Category names | Read-heavy, ít thay đổi | Cho phép stale tối đa 15 phút | Nhãn danh mục chậm cập nhật |
| Search results | Nhiều query variants, write/index updates | Cho phép stale tối đa 20 giây | Product mới/đã ẩn có thể còn trong result |
| Availability at checkout | Write/read tranh chấp | Yêu cầu source transaction đúng tại chốt đơn | Bán quá tồn kho |

**Đây là budget giả định để học**, không phải khuyến nghị mặc định cho mọi sản phẩm. Với availability hoặc quyền truy cập, không suy TTL ngắn đủ để đáp ứng invariant nghiêm ngặt.

### Nhiệm vụ A — phân loại trách nhiệm

Với mỗi dòng, xác định:

1. Có nên cache trong JVM hay không?
2. Nếu cache, provider nào phù hợp và vì sao?
3. Cache region riêng có giúp policy rõ hơn không?
4. TTL nào là **giới hạn từ cache write**, deadline nào dựa trên **sourceReadAt**?
5. Đặt `maximumSize`/`maximumWeight` theo memory budget ra sao?
6. Khi DB update, event nào invalidates entry hoặc derived query caches?

Một phương án thử nghiệm ban đầu:

| Region | Caffeine L1 | Redis L2 | Chính sách bổ sung |
| --- | --- | --- | --- |
| Product description | TTL write 20s, size cap | TTL ≤ 60s | Mang `freshUntil`, domain event khi đổi |
| Display price | TTL write 2s, size cap | TTL ≤ 5s | Kiểm revision, checkout đọc nguồn |
| Category names | TTL write 5m | TTL ≤ 15m | Invalidate khi tên đổi |
| Search results | TTL write 5s, cap chặt | TTL ≤ 20s | Query-key canonicalization, invalidate query dependencies |
| Checkout availability | Bypass cache hoặc chỉ dùng tham khảo | Không làm source quyết định | DB transaction/conditional stock update |

Những con số chỉ là **đề xuất cần benchmark**, không tự chứng minh hard freshness budget. Nếu L1 lấy snapshot từ L2 gần hết hạn, vẫn phải kiểm `freshUntil`; các TTL trong hai tầng không được cộng thành tuổi cho phép.

### Nhiệm vụ B — đổi provider và định nghĩa region

Thực hiện trong project lab:

1. Định nghĩa một `SimpleCacheManager` có ba Caffeine regions, mỗi region có TTL/size cap riêng.
2. Hoặc định nghĩa `RedisCacheManager` với `withInitialCacheConfigurations(...)` cho các names tương ứng.
3. Đảm bảo `@Cacheable(cacheNames=...)` thực sự chọn đúng manager.
4. Tạo value immutable có `sourceRevision`, `sourceReadAt` và `freshUntil`.
5. Đặt cache key có tenant/locale/currency/feature variants khi payload phụ thuộc.
6. Kiểm service methods đi qua Spring proxy; không test bằng self-invocation.

**Không lấy đoạn cấu hình Redis TTL áp vào Caffeine và mong cùng semantics.** Viết riêng expectation mỗi provider.

### Nhiệm vụ C — thử hit, miss, expiry và capacity

Chạy các ca:

~~~text
T1: Request product P123 lần 1 -> repositoryCalls = 1.
T2: Request P123 lần 2 trước TTL -> repositoryCalls vẫn = 1.
T3: Fake ticker đi qua TTL Caffeine -> lần request sau reload.
T4: 100.000 distinct search keys -> kiểm capacity eviction và heap.
T5: Redis TTL ngắn test -> sau expiration, @Cacheable reload.
T6: Redis memory pressure có kiểm soát -> key có thể mất trước TTL.
T7: Redis unavailable -> không đưa tất cả misses xuống DB vô giới hạn.
~~~

Thu thập `cache hit/miss`, actual loader counts, DB QPS, Redis GET rate, JVM heap/GC và API p95/p99. Một policy mà tỷ lệ hit tăng nhưng request quá hạn cũng tăng **không đạt**.

### Nhiệm vụ D — thử transaction/invalidation

~~~text
T8: Writer commit revision 21 -> productDetails v20 phải hết hiệu lực.
T9: Writer rollback revision 22 -> không publish value v22.
T10: Reader đọc revision 20, bị pause;
     writer commit v21 và invalidate;
     reader tiếp tục put v20 -> verify stale-fill guard.
T11: Writer đổi product category -> searchResults/category views
     cũng phải invalidate hoặc có versioned representation.
T12: Pod B offline khi domain event phát -> reconnect/revalidate/TTL policy.
~~~

Không chỉ kiểm HTTP 200. Đối chiếu **sourceRevision, freshness deadline, local and Redis cache state và source QPS**.

### Nhiệm vụ E — so sánh hiệu năng trước và sau

| Chỉ số | ConcurrentMapCache trước | Caffeine/Redis sau |
| --- | --- | --- |
| API p50/p95/p99 | Đo trên workload chuẩn | Đo cùng workload |
| Cache hit/miss | Tự instrument nếu thiếu stats | Bật Caffeine stats và đo Redis |
| Heap retained / GC pause | Baseline | Kiểm capacity policy |
| Redis GET QPS | Không có hoặc baseline khác | Đo tải remote |
| DB QPS/load concurrency | Baseline | Đo miss, TTL, invalidation và retry |
| Stale response age | Đo từ source metadata | Phải nằm trong budget |
| Number of expired/evicted entries | Provider không tự hỗ trợ | Đo theo provider |
| Fault recovery | Thử restart | Thử Redis failover/pod restart |

Nếu giới hạn Caffeine quá thấp, Redis GET tăng; nếu Redis TTL quá ngắn, DB QPS tăng; nếu TTL quá dài, business freshness vi phạm. **Đáp án tốt** là một thiết kế được đo và hiệu chỉnh theo nhu cầu, không phải một con số TTL phổ quát.

### Nhiệm vụ F — viết một quyết định kiến trúc

Tạo một đoạn ADR ngắn trả lời:

~~~text
Decision:
  L1 cache provider, L2 provider, cấu hình vùng cache.

Why:
  Read/write ratio, acceptable staleness, source cost, heap budget.

Contract:
  Source of truth, sourceRevision, freshUntil, cache keys,
  expired/evicted/missing/unavailable semantics.

Failure handling:
  DB rollback, invalidation lag, stale loader, Redis outage,
  pod restart, multi-tenant isolation.

Measurements:
  Hit/miss, p99, DB QPS, stale age, heap/GC, Redis memory.

Trade-offs:
  Complexity, cost, retry policy và residual stale window.
~~~

Một ADR cho phép người vận hành sau này hiểu vì sao TTL 5 giây được chọn cho giá hiển thị thay vì tự đổi thành 5 phút chỉ để tăng hit rate.

## 20. Checklist, nhầm lẫn thường gặp và câu hỏi tự kiểm tra

### 20.1. Checklist trước khi triển khai cache provider

| Kiểm tra | Câu hỏi |
| --- | --- |
| Spring activation | Đã bật caching và method call có đi qua interceptor/proxy? |
| Actual CacheManager | Đang dùng ConcurrentMapCache, Caffeine, Redis hay provider nào? |
| Cache names | Tên region ở annotation có đúng với manager và policy không? |
| Cache key | Tenant, locale, currency, schema version và authorization scope có đúng? |
| Provider TTL | `expireAfterWrite`/`entryTtl`/expiry policy có đúng version, đúng bean? |
| TTL semantics | Tính từ cache put, source read hay source commit? |
| Absolute deadline | Value có `freshUntil`/revision khi stale budget yêu cầu không? |
| Capacity | Caffeine maximum size/weight, Redis maxmemory/eviction policy đã đo? |
| Null/NotFound | Có phân biệt missing data, negative cache và timeout? |
| Evict | `@CacheEvict` đúng key, region, manager và thời điểm? |
| All entries | Có biết chi phí clear cả region và nguy cơ cache stampede? |
| Transaction | Ghi DB và evict/put có đúng commit/rollback semantics? |
| Async/failures | Source có timeout/bulkhead/retry budget; cache error không bị nuốt? |
| Multi-pod | L1 invalidation có fanout/replay/TTL fallback? |
| Multi-tier | Redis L2 TTL không bị reset nguồn khi nạp lại Caffeine L1? |
| Race handling | In-flight loader có thể stale-fill sau invalidate không? |
| Metrics | Đã đo hit/miss, expired/evicted, DB QPS, p99, stale-age và heap/GC? |
| Fault testing | Đã thử Redis loss/failover, pod restart, DB rollback, event missing? |

### 20.2. Những nhầm lẫn cần loại bỏ

1. **“`@Cacheable` có TTL mặc định 5 phút.”** Không có TTL chung do annotation chuẩn bảo đảm; kiểm provider.
2. **“`ConcurrentMapCacheManager` sẽ tự evict khi heap đầy.”** Không có một size/weight eviction policy chuyên dụng được cấu hình như Caffeine.
3. **“`@CacheEvict` là cùng hành vi với maximumSize eviction.”** Một cái là application invalidation, một cái do capacity policy.
4. **“Caffeine `expireAfterAccess` giới hạn tuổi hot value.”** Không; lượt đọc có thể kéo dài inactivity deadline.
5. **“`refreshAfterWrite` tự refresh mọi key mỗi N giây.”** Không; refresh phụ thuộc loading-cache behavior và access.
6. **“Cấu hình `spring.cache.redis.time-to-live` đổi TTL mọi CacheManager.”** Không; chỉ có hiệu lực trong setup auto-configuration tương ứng.
7. **“Redis `entryTtl(30s)` bảo đảm key không mất trước 30s.”** Không; Redis eviction/invalidation/failover có thể làm key mất sớm.
8. **“TTL của Redis được reset ở mọi lần GET.”** Không mặc định; TTI/GETEX cần support/config riêng.
9. **“`allEntries=true` là xóa một tập con key matching pattern.”** Không; nó nhắm cả cache region theo provider.
10. **“`beforeInvocation=false` chắc chắn chạy sau DB commit.”** Không tự suy được; transaction boundary và proxy order phải kiểm.
11. **“`@CachePut` chỉ ghi snapshot mới nhất.”** Không; source replica/stale loader có thể trả revision cũ.
12. **“Spring `@Caching` tạo giao dịch xuyên Redis và Caffeine.”** Không; các operations không tự atomic across providers.
13. **“Hai CacheManagers Caffeine/Redis tự tạo hai tầng.”** Không; cần coordinator hoặc implementation rõ.
14. **“L1 TTL 30s + L2 TTL 120s bảo đảm snapshot cũ tối đa 120s.”** Không khi L1 nạp L2 gần hết hạn mà reset TTL.
15. **“`sync=true` là khóa phân tán.”** Không; phạm vi phụ thuộc cache provider.
16. **“Hit ratio cao chứng minh dữ liệu đúng.”** Không; phải đo source revision và freshness contract.

### 20.3. Câu hỏi tự kiểm tra

1. Spring Cache abstraction thực sự phụ trách những thao tác nào, và policy TTL đến từ đâu?
2. Tại sao cùng một `@Cacheable` có thể giữ entry mãi ở `ConcurrentMapCache` nhưng expire ở Caffeine?
3. `expireAfterWrite` và `expireAfterAccess` khác gì với một key được đọc liên tục?
4. Khi cache có cả TTL và `maximumSize`, key có thể bị loại trước TTL không?
5. `maximumWeight` cần thêm thành phần gì và vì sao không tự bằng retained heap bytes?
6. `refreshAfterWrite` có tự chạy với cache không có loader phù hợp không?
7. Redis `entryTtl` tác động lên loại key nào, và `maxmemory-policy` do tầng nào quản lý?
8. Khi Spring Boot có bean CacheManager custom, vì sao property TTL auto-config có thể không còn được dùng?
9. Cấu hình TTL theo `productDetails` và `categoryNames` trong một manager cần làm thế nào?
10. `@CacheEvict(beforeInvocation=true)` và mặc định khác nhau khi method ném exception ra sao?
11. Vì sao `@CacheEvict` sau method thành công chưa chắc xảy ra sau DB commit?
12. `@CachePut` khác `@Cacheable` ở việc có chạy method khi cache hit không?
13. Nếu Redis L2 key đã cập nhật revision 21, vì sao pod A vẫn có thể hit Caffeine L1 revision 20?
14. Nếu Redis snapshot đã 119 giây tuổi và freshness budget là 120 giây, L1 có được cấp TTL 30 giây mới không?
15. Vì sao một loader revision 20 vẫn có thể put sau event invalidate revision 21?
16. Spring proxy self-invocation có thể khiến cache annotation không hoạt động theo cách nào?
17. Vì sao Redis timeout không được coi là NotFound hoặc cache miss vô điều kiện?
18. Nếu source update gây ảnh hưởng cả product details và search results, cần invalidation ra sao?
19. Những test nào xác minh TTL, eviction, rollback, stale-fill và failover đúng provider?
20. Những chỉ số nào chứng minh chính sách cache vừa giảm latency/source QPS, vừa không vượt heap và stale budget?

### 20.4. Kết luận

**Spring Cache thống nhất cách ứng dụng truy cập cache, không thống nhất vòng đời, TTL và eviction của mọi thư viện.** `ConcurrentMapCache` đơn giản nhưng không tự expire; Caffeine có expiration, capacity và cơ chế loading/refresh theo cấu hình; Redis có key TTL, maxmemory eviction và failure modes của cache phân tán; JCache/Ehcache có expiry/resource policies riêng. `@CacheEvict` là **vô hiệu hóa do ứng dụng kích hoạt**, không phải eviction tự động khi đầy bộ nhớ.

Khi triển khai **DATA_CACHING**, hãy xác định cache provider và region đang chạy, chọn TTL dựa trên freshness contract, giới hạn dung lượng, giữ `sourceRevision`/`freshUntil` qua các tầng, phối hợp invalidation với DB commit và bảo vệ source trước stampede. Chỉ kết luận chính sách thành công khi đã kiểm thử provider thật và đo **cache hit/miss, expiration/eviction, p95/p99, DB QPS, heap/GC và stale reads**—từ đó giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
