# Tích hợp CaffeineCacheManager cho cache cục bộ

## Mục tiêu học tập

Trong chương **Tích hợp Spring** của module **DATA_CACHING**, bài học này hướng dẫn cách đưa **Caffeine** vào ứng dụng Spring thông qua `CaffeineCacheManager` để xây dựng cache **cục bộ trong bộ nhớ của từng JVM**. Mục đích là giảm độ trễ của các lượt đọc lặp lại và giảm số lời gọi database, Redis hoặc API nguồn, đồng thời kiểm soát **khóa cache, dung lượng, thời hạn, invalidation và tính đúng đắn**.

Sau bài học, bạn có thể:

- Giải thích ranh giới giữa **Spring Cache abstraction**, `CacheManager`, `CaffeineCache` và **Caffeine native cache**.
- Thêm dependency, bật `@EnableCaching` và chọn **cấu hình Spring Boot tự động** hoặc **tạo `CaffeineCacheManager` thủ công**.
- Cấu hình cache names, `maximumSize`, `maximumWeight`, `expireAfterWrite`, `expireAfterAccess` và `recordStats`; hiểu khi nào cần policy riêng cho từng cache.
- Viết service sử dụng `@Cacheable`, `@CachePut`, `@CacheEvict` với key thống nhất, xử lý kết quả null và ngữ nghĩa nạp dữ liệu.
- Phát hiện lỗi **self-invocation**, bean không qua Spring proxy, nhầm CacheManager, thiếu cache name hoặc cấu hình bị ghi đè.
- Hiểu giới hạn `@Cacheable(sync = true)` đối với việc gộp loader trong một JVM và các tình huống cache stampede.
- Phối hợp Caffeine L1 với Redis L2 hoặc database mà **không nhầm lẫn cache local với cache chia sẻ**; nhận diện nguy cơ stale data sau update hoặc invalidation.
- Viết integration test bằng Spring Test/JUnit/Mockito và kiểm tra cache hit/miss, TTL, eviction, key isolation, rollback và nhiều instance.
- Gắn stats/Micrometer, quan sát heap, GC, p95/p99 và origin QPS để quyết định kích thước, TTL và giá trị vận hành của cache.

## 1. CaffeineCacheManager đứng ở đâu trong kiến trúc Spring?

Spring Cache đưa ra các abstraction như `Cache` và `CacheManager` để application code dùng annotation mà không phụ thuộc hoàn toàn vào API cụ thể của provider.

```mermaid
flowchart TD
    A[REST controller / use case] --> B[Spring AOP Cache Interceptor]
    B --> C{CacheManager}
    C --> D[CaffeineCache wrapper]
    D --> E[(Caffeine native cache trong JVM)]
    B -->|Miss / update cần nguồn| F[Service method]
    F --> G[Repository / Redis / API nguồn]
```

Vai trò các thành phần:

| Thành phần | Chịu trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| `@Cacheable`, `@CachePut`, `@CacheEvict` | Khai báo hành vi cache của phương thức | Dữ liệu nhất quán giữa nhiều JVM |
| Spring cache interceptor | Intercept lời gọi qua cơ chế AOP phù hợp | Mọi lời gọi nội bộ `this.method()` đều được intercept |
| `CacheManager` | Tìm cache theo **tên** | Tự tạo chuỗi L1→L2 giữa nhiều provider |
| `CaffeineCacheManager` | Quản lý các Spring `CaffeineCache` trong process | Redis, replication hoặc invalidation toàn cluster |
| `CaffeineCache` | Adapter Spring `Cache` sang Caffeine | Transaction DB + cache nguyên tử |
| Caffeine native cache | Lưu entry, quản lý hit/miss, expiration, eviction | Biết nguồn dữ liệu đã đổi khi nào |

Vì **Caffeine lưu value trong RAM của process Java**, `CaffeineCacheManager` của Pod A và Pod B là **hai bộ nhớ khác nhau** dù dùng cùng cache name.

### 1.1. Đường đọc đơn giản

```text
GET /products/SKU-123
   |
   v
Spring @Cacheable
   |
   +-- Caffeine HIT  -> trả snapshot đã cache, có thể không gọi method
   |
   +-- Caffeine MISS -> gọi repository/source
                        -> ghi kết quả theo cache policy
                        -> trả response
```

Cache làm giảm chi phí đọc lặp lại nếu key có độ tái sử dụng cao. Nó cũng giữ object trong heap, có thể tăng GC và làm giá trị cũ tiếp tục được trả khi dữ liệu nguồn thay đổi.

**Lựa chọn sử dụng Caffeine L1 phải nằm trong ngân sách dung lượng và freshness của hệ thống**, không chỉ dựa trên mong muốn hit rate cao.

## 2. Phân biệt Spring Cache abstraction với Caffeine API

Có hai kiểu tích hợp phổ biến.

### 2.1. Đi qua Spring Cache

```java
@Cacheable(cacheNames = "productDetail", key = "#p0")
public ProductView findProduct(String id) {
    return repository.findProduct(id);
}
```

Với cấu hình `CaffeineCacheManager`, Spring cache interceptor sẽ sử dụng Caffeine thông qua adapter. Ưu điểm:

- Ít code cache-aside thủ công.
- Annotation dễ đọc với read method đơn giản.
- Dễ thay provider theo profile/kiến trúc nếu giữ hợp đồng tương thích.
- Có thể dùng chung cache names, key generator, cache resolver và metrics.

Đổi lại, những thao tác cần **sourceVersion compare-and-swap**, TTL riêng từng result hoặc nhiều tầng nhất quán có thể vượt khả năng của annotation cơ bản.

### 2.2. Sử dụng Caffeine trực tiếp

```java
import com.github.benmanes.caffeine.cache.Cache;

public ProductView read(String key) {
    return nativeCache.get(key, repository::findProduct);
}
```

Ví dụ này giả định `nativeCache` được inject và `repository.findProduct(String)` phù hợp về tham số. Ở đây code gọi native `Cache.get` trực tiếp, không đi qua Spring `@Cacheable` trên method đó.

Ưu điểm:

- Điều khiển rõ đường nạp và logic per-key.
- Có thể kết hợp version check, negative cache wrapper, admission và invalidation cụ thể.
- Phù hợp cho cache adapter chuyên biệt.

Đổi lại, bạn phải tự giữ key, TTL, metrics và error semantics nhất quán. Hai cách không loại trừ nhau trong cùng ứng dụng, nhưng **một key không nên có hai đường ghi không cùng hợp đồng**.

### 2.3. Khi nào dùng CaffeineCacheManager?

Đây là lựa chọn hợp lý khi đa số yêu cầu là:

- Một hoặc vài cache name có DTO đọc lặp lại.
- Dữ liệu có thể nạp lại từ nguồn.
- Chấp nhận local cache theo JVM và TTL/invalidation phù hợp.
- Muốn dùng `@Cacheable`/`@CacheEvict`.
- Có thể đo và kiểm soát heap, capacity, staleness.

Nếu yêu cầu cập nhật nguyên tử đa key, phân phối invalidation đáng tin hoặc lease/fencing qua nhiều pod, cần **thêm protocol/adapter** chứ không kỳ vọng CacheManager tự xử lý.

## 3. Chuẩn bị dependency cho Spring Boot

Với ứng dụng Gradle dùng Spring Boot quản lý phiên bản thư viện tương thích, có thể thêm:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")

    // Tùy nhu cầu giám sát:
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Ví dụ Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-cache</artifactId>
    </dependency>
    <dependency>
        <groupId>com.github.ben-manes.caffeine</groupId>
        <artifactId>caffeine</artifactId>
    </dependency>
</dependencies>
```

Các ví dụ giả định **Spring Boot đã có dependency management/BOM phù hợp**; nếu ứng dụng Spring thuần, bạn cần khai báo đầy đủ phiên bản và các dependency Spring Cache/Jackson/Micrometer thích hợp.

### 3.1. Bật annotation caching

Trong application configuration:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CachingConfiguration {
}
```

`@EnableCaching` kích hoạt cơ chế annotation-driven caching cho các bean được Spring quản lý. Chỉ thêm dependency Caffeine **không đồng nghĩa mọi phương thức có annotation sẽ tự dùng cache** nếu cơ chế caching chưa được bật theo cấu hình.

### 3.2. Những câu hỏi cần xác nhận trước khi chạy

1. App có `@EnableCaching` hoặc cơ chế tương đương thực sự hoạt động chưa?
2. Có nhiều `CacheManager` bean gây chọn sai manager không?
3. Caffeine dependency có xuất hiện trong runtime classpath không?
4. Spring Boot đang chọn cache provider nào?
5. Cache name thực tế có đúng với annotation không?
6. Ứng dụng có được deploy thành nhiều pod/JVM không?
7. Value có thể được cache theo TTL và mức độ nhạy dữ liệu nào?

## 4. Cách A: để Spring Boot tự cấu hình CaffeineCacheManager

Với ứng dụng phù hợp auto-configuration, cách ngắn gọn là chỉ rõ provider và cấu hình chính sách chung trong `application.yml`:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productDetail
      - categoryList
    caffeine:
      spec: maximumSize=20000,expireAfterWrite=5m,recordStats
```

Ý nghĩa:

- `spring.cache.type: caffeine` yêu cầu dùng cache provider Caffeine khi Boot auto-config có thể tạo CacheManager.
- `spring.cache.cache-names` chỉ định các cache name cần thiết.
- `maximumSize=20000` giới hạn số entry theo chính sách Caffeine.
- `expireAfterWrite=5m`: tuổi từ lần ghi, không được kéo dài chỉ vì đọc.
- `recordStats`: yêu cầu Caffeine thu thập stats cần thiết cho quan sát.

**Đây là một profile chung cho các cache names** trong ví dụ. `productDetail` và `categoryList` đều có cùng size/expiration policy nếu không thêm cấu hình riêng.

### 4.1. Kiểm chứng manager nào thực sự được chọn

Spring Boot có nhiều loại `CacheManager` tương ứng với các thư viện trên classpath. Nếu ứng dụng đã định nghĩa một `@Bean CacheManager` riêng, auto-configuration có thể **nhường cho bean người dùng** và các properties trên không còn tác động theo cách bạn kỳ vọng.

Do đó:

- Xem Spring application context hoặc log ở startup.
- Kiểm tra runtime type của bean `CacheManager`.
- Kiểm tra `cacheManager.getCacheNames()` và cache instance thật.
- Viết integration test để xác minh cache hit/miss/TTL, không chỉ dựa vào file YAML.

### 4.2. Khi nào cấu hình qua properties đủ?

Hợp lý nếu:

- Số cache name ít và có cùng TTL/size.
- Không cần `weigher`, variable expiration hoặc removal listener tùy biến.
- Muốn thay TTL/size theo environment bằng externalized config.
- Ứng dụng chỉ dùng một `CacheManager` và đường đọc đơn giản.

Nếu product detail cần 5 phút nhưng query list chỉ nên sống 20 giây, dùng **một spec chung** có thể làm list stale lâu hoặc product hit rate thấp. Khi đó nên cấu hình từng cache riêng.

## 5. Cách B: tạo CaffeineCacheManager thủ công với chính sách chung

Có thể định nghĩa một Spring bean:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;

import java.time.Duration;

@Configuration
@EnableCaching
public class LocalCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "productDetail",
                "categoryList");

        manager.setAllowNullValues(false);

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());

        return manager;
    }
}
```

`CaffeineCacheManager` là lớp Spring, còn `Caffeine.newBuilder()` là API Caffeine native. Spring dùng builder này khi tạo các cache nằm trong manager.

### 5.1. Vì sao có cả `maximumSize` và `expireAfterWrite`?

Hai chính sách độc lập:

- **Capacity**: khi số entry quá lớn, Caffeine có thể evict value dù chưa hết TTL.
- **Expiration**: khi một entry quá tuổi, nó không còn hợp lệ để trả như hit dù cache vẫn còn chỗ.

Nếu chỉ đặt TTL, một triệu key được ghi trong vài giây vẫn có thể tiêu tốn bộ nhớ khổng lồ trước khi hết hạn. Nếu chỉ đặt maximumSize, một entry nóng có thể sống rất lâu mà nguồn đã đổi.

### 5.2. `setAllowNullValues(false)` có tác dụng gì?

Caffeine native cache không lưu value null. Spring Cache adapter có thể hỗ trợ null qua một **marker đặc biệt** nếu cấu hình cho phép.

`manager.setAllowNullValues(false)` thể hiện rằng cache của bài này **không lưu null**. Khi phương thức có thể trả null:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#p0",
    unless = "#result == null"
)
public ProductView findById(String productId) {
    return repository.find(productId);
}
```

`unless` giúp **bỏ việc cache result null**. Nếu muốn negative caching cho entity không tồn tại, hãy dùng wrapper trạng thái `FOUND/NOT_FOUND` không-null và TTL được thiết kế riêng; không coi DB timeout là NOT_FOUND.

### 5.3. Điểm cần kiểm tra với bean thủ công

Khi đã khai báo `@Bean CacheManager`, không mặc định các thuộc tính `spring.cache.caffeine.spec` vẫn áp dụng lên bean do bạn tạo. Bạn đã tự sở hữu cấu hình, cần thiết kế cách lấy các tham số từ properties nếu muốn quản lý theo environment.

Nếu nhiều cache managers:

- Dùng `@Primary` hoặc cơ chế lựa chọn rõ khi phù hợp.
- Có thể chỉ định `cacheManager` trên annotation.
- Không để injection tình cờ chọn manager khác với ý định, nhất là khi cùng cache name tồn tại ở Redis và Caffeine.

## 6. Tên cache và static/dynamic cache mode

`CaffeineCacheManager` có thể quản lý các cache theo tên được yêu cầu. Hai chế độ cần phân biệt:

- **Dynamic creation**: khi không cấu hình tập tên cố định, manager có thể tạo cache cho một tên chưa tồn tại khi ứng dụng hỏi `getCache(name)`.
- **Static names**: khi cấu hình danh sách tên như constructor `new CaffeineCacheManager("productDetail", "categoryList")` hoặc `setCacheNames(...)`, bạn kiểm soát tập cache được quản lý thông qua cơ chế thông thường.

### 6.1. Rủi ro dynamic cache name

Giả sử code sai:

```java
String name = "product-" + userProvidedId;
cacheManager.getCache(name);
```

Nếu tên thay đổi theo hàng triệu user IDs, manager có thể tạo ra nhiều **cache instances** khác nhau, mỗi instance có giới hạn entry riêng. Đây là vấn đề **cardinality ở cấp cache name**, không được giải quyết chỉ bằng `maximumSize=10000` trên từng cache.

Nên:

- Dùng cache name **tĩnh** như `productDetail`.
- Đưa product/tenant identity vào **key đã chuẩn hóa**, không phải tạo một cache name mới cho mỗi item.
- Chọn static names cho các domain cache được biết trước.
- Thêm kiểm tra startup hoặc test để phát hiện tên sai chính tả.

### 6.2. Tên cache không phải key

```text
Cache name: productDetail
Cache key:  tenant-42:SKU-123
Cache value: ProductView v42
```

Spring trước tiên tìm `Cache` theo cache name; bên trong cache đó mới dùng key. Hai cache names giống nhau trên hai pods **không trỏ vào chung một memory map** khi provider là Caffeine.

### 6.3. Dọn toàn cache có chi phí

`cache.clear()` hoặc `@CacheEvict(allEntries=true)` có thể làm lạnh toàn bộ entry của **một local cache**. Nếu cache là hot path, hành động này có thể tạo origin burst. Không gọi clear cho một cache rất lớn chỉ để cập nhật một SKU, trừ khi dependency thật sự yêu cầu.

## 7. Cấu hình riêng từng cache: registerCustomCache

Một ứng dụng có thể có các loại dữ liệu khác nhau:

- `productDetail`: DTO nhỏ, nóng, được phép cache vài phút.
- `categoryList`: danh sách dễ biến đổi, TTL ngắn.
- `negativeProduct`: NOT_FOUND marker, TTL rất ngắn.

Nếu áp một policy chung, một cache bị quá lớn hoặc quá cũ có thể ảnh hưởng phần còn lại. `CaffeineCacheManager` hỗ trợ đăng ký các cache native đã cấu hình riêng.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import java.time.Duration;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
            "productDetail",
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "categoryList",
            Caffeine.newBuilder()
                    .maximumSize(1_000)
                    .expireAfterWrite(Duration.ofSeconds(30))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "negativeProduct",
            Caffeine.newBuilder()
                    .maximumSize(5_000)
                    .expireAfterWrite(Duration.ofSeconds(15))
                    .recordStats()
                    .build());

    return manager;
}
```

**Lưu ý:** ví dụ dùng API của các phiên bản Spring Framework có `registerCustomCache`. Nếu dự án dùng phiên bản cũ hoặc API khác, kiểm tra chữ ký phương thức của đúng dependency thay vì sao chép mù quáng.

### 7.1. Vì sao tách cache names?

| Cache | Đặc điểm | Chính sách minh họa |
| --- | --- | --- |
| `productDetail` | Value nhỏ, đọc lặp lại cao | 20.000 entry, write TTL 5 phút |
| `categoryList` | Aggregate/list thay đổi thường | 1.000 entry, write TTL 30 giây |
| `negativeProduct` | Marker nhỏ, key có thể sớm xuất hiện | 5.000 entry, write TTL 15 giây |

Các con số chỉ để giải thích cấu hình, **không phải khuyến nghị mặc định**. Cần đo workload, value size, nguồn cập nhật và độ cũ cho phép để chọn TTL/capacity.

### 7.2. Không trộn policy chung với custom cache vô ý

Nếu vừa gọi `setCaffeine(...)` chung vừa `registerCustomCache(...)`, một số cache sẽ dùng default builder, một số cache dùng custom instance. Đây là tính năng hữu ích nhưng dễ tạo hành vi khác nhau nếu người phát triển không biết cache nào có policy nào.

Nên có một bảng cấu hình/test liệt kê:

```text
cache_name      provider   maximum_size   TTL
productDetail   Caffeine   20000          5m
categoryList    Caffeine    1000          30s
negativeProduct Caffeine    5000          15s
```

Không tự suy dựa trên tên rằng tất cả cache đã `recordStats()` hoặc cùng khả năng invalidate.

## 8. maximumWeight, weigher và variable expiration

`maximumSize` giới hạn theo **số entry**, không phải số byte heap. Nếu một cache chứa query result từ 1 KiB tới 1 MiB, giới hạn 10.000 entry có thể giữ lượng memory rất khác nhau.

Caffeine cho phép xây native cache với `maximumWeight` và `weigher`; sau đó đăng ký với manager.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, SearchResult> nativeSearchCache =
        Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, SearchResult value) ->
                        value.estimatedBytes())
                .recordStats()
                .build();

manager.registerCustomCache("searchResult", nativeSearchCache);
```

Trong đoạn trên, `SearchResult` và method `estimatedBytes()` là các kiểu ứng dụng giả định. `weigher` trả về một **trọng số do ứng dụng định nghĩa**, không tự đo dung lượng object graph trong heap.

### 8.1. Hai lưu ý về weight

1. `maximumSize` và `maximumWeight` là hai cách cấu hình giới hạn dung lượng, không phải hai trần có thể tùy tiện kết hợp trên cùng Caffeine builder.
2. Value nên **bất biến**; nếu sau `cache.put` ai đó sửa collection bên trong value làm nó lớn gấp 10, trọng số đã ghi **không tự cập nhật**.

Nếu cần giới hạn từng entry riêng, thêm admission check: value quá lớn không đưa vào cache, hoặc giảm page size/query result size.

### 8.2. TTL theo từng entry

Caffeine native cache hỗ trợ `expireAfter(Expiry)` khi value cần thời hạn riêng:

```java
Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long nowNanos) {
                return value.isNotFound()
                        ? TimeUnit.SECONDS.toNanos(15)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long nowNanos, long currentDuration) {
                return value.isNotFound()
                        ? TimeUnit.SECONDS.toNanos(15)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long nowNanos, long currentDuration) {
                return currentDuration;
            }
        })
        .build();
```

Ví dụ cần imports Caffeine/`Expiry`/`TimeUnit`, và `LookupResult` là DTO có method `isNotFound()` do ứng dụng định nghĩa. Callback trả nanoseconds; `currentDuration` là duration còn lại. Không gọi DB/network bên trong `Expiry`.

**Điểm tích hợp:** nếu Spring annotation không thể biểu diễn TTL khác nhau theo result, hãy tạo native Caffeine cache với `Expiry` rồi đăng ký vào `CaffeineCacheManager`. Đừng kỳ vọng `@Cacheable` có thuộc tính `ttl` trực tiếp.

## 9. Service mẫu: cache kết quả đọc ProductView

Giả sử nguồn có một interface:

```java
public interface ProductRepository {
    ProductView findByTenantAndSku(String tenantId, String sku);
}
```

DTO snapshot bất biến:

```java
public record ProductView(
        String tenantId,
        String sku,
        long sourceVersion,
        long priceMinor,
        String currency
) {}
```

Service:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductReader {
    private final ProductRepository repository;

    public ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetail",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductView getProduct(String tenantId, String sku) {
        return repository.findByTenantAndSku(tenantId, sku);
    }

    @CacheEvict(
        cacheNames = "productDetail",
        key = "#p0 + ':' + #p1"
    )
    public void invalidateProduct(String tenantId, String sku) {
        // Không cần trả value; Spring xóa entry theo key.
    }
}
```

Khi gọi `getProduct("tenant-42", "SKU-123")` **qua Spring proxy**:

- Lần đầu cache miss → repository được gọi → value được put.
- Lần sau cache hit còn hiệu lực → method có thể không chạy.
- Sau `invalidateProduct(...)` qua proxy, lần read tiếp theo có thể đi lại repository.

### 9.1. Key ghép chuỗi chỉ phù hợp với ID đã chuẩn hóa

`#p0 + ':' + #p1` dễ đọc nhưng **có thể va chạm** nếu tenantId/SKU có dấu `:` không kiểm soát:

```text
tenantId="a:b", sku="c" -> a:b:c
tenantId="a", sku="b:c" -> a:b:c
```

Trong hệ thống thật, nên validate theo identity contract hoặc dùng `KeyGenerator`/key object bất biến có equality đúng. Key còn phải chứa locale, currency, permission scope nếu những yếu tố đó làm response khác nhau.

### 9.2. Null và negative caching

`unless="#result == null"` tránh cache value null, nhưng key không tồn tại có thể tiếp tục gọi DB nhiều lần. Nếu có cache penetration, cân nhắc wrapper:

```java
public record LookupResult(
        boolean found,
        ProductView product
) {
    public static LookupResult notFound() {
        return new LookupResult(false, null);
    }
}
```

Sau đó áp TTL ngắn cho NOT_FOUND, invalidation khi CREATE và phân biệt **nguồn xác nhận không tồn tại** với timeout/error. Không dùng một `null` để biểu diễn mọi outcome.

## 10. KeyGenerator dùng chung để tránh chênh key giữa các phương thức

Một lỗi phổ biến: phương thức đọc có hai tham số, phương thức update có ba tham số, rồi cả hai đều bỏ `key`.

```java
@Cacheable(cacheNames = "productDetail")
public ProductView getProduct(String tenantId, String sku) { ... }

@CachePut(cacheNames = "productDetail")
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }
```

Spring `SimpleKeyGenerator` mặc định có thể tạo:

```text
getProduct  -> SimpleKey(tenantId, sku)
updatePrice -> SimpleKey(tenantId, sku, newPriceMinor)
```

**Hai key khác nhau** khiến update put vào entry không được đường đọc dùng. Cần quy định **một logical key** cho cùng snapshot.

### 10.1. KeyGenerator được khai báo riêng

```java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;

@Bean("productKeyGenerator")
KeyGenerator productKeyGenerator() {
    return (Object target, Method method, Object... params) -> {
        if (params.length < 2) {
            throw new IllegalArgumentException(
                    "expected tenantId and sku");
        }
        String tenant = (String) params[0];
        String sku = (String) params[1];
        return new ProductKey(tenant, sku);
    };
}

public record ProductKey(String tenantId, String sku) {}
```

`ProductKey` được dùng làm Java object key trong **Caffeine local**; record có `equals/hashCode` phù hợp theo thành phần. Nếu muốn chia sẻ key sang Redis hoặc các service Java khác, phải định nghĩa **byte/string encoding chuẩn**; không mặc định `ProductKey.toString()` là key Redis portable.

Khai báo annotation:

```java
@Cacheable(
    cacheNames = "productDetail",
    keyGenerator = "productKeyGenerator"
)
public ProductView getProduct(String tenantId, String sku) { ... }

@CachePut(
    cacheNames = "productDetail",
    keyGenerator = "productKeyGenerator"
)
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }
```

Nếu cần xử lý method có thứ tự tham số khác, **không dùng generator trên mà không đổi contract**; nó giả định hai tham số đầu là tenant và SKU.

### 10.2. Key vs keyGenerator

Trong annotation, hãy chọn **một trong hai** `key` hoặc `keyGenerator` cho một operation; không khai báo cả hai rồi mong Spring quyết định thay bạn.

Với cache mang tenant scope, một key object/value đẹp là chưa đủ. Service vẫn phải **kiểm tra quyền truy cập** trước khi trả dữ liệu cho caller theo kiến trúc, đặc biệt khi cache interception có thể bỏ qua thân method trên hit.

### 10.3. Không để cache bypass authorization

Nếu `@Cacheable` được đặt trên method vừa **kiểm tra quyền** vừa đọc dữ liệu, cache hit có thể skip toàn bộ method, bao gồm kiểm tra quyền trong thân method.

Cách thiết kế an toàn hơn:

- Kiểm tra authentication/authorization ở lớp được thực thi trên **mọi request**.
- Cache phần snapshot có thể chia sẻ theo đúng scope.
- Đưa permission/visibility identity vào key khi kết quả thật sự phụ thuộc scope đó.
- Không chỉ dựa vào body của một `@Cacheable` method để quyết định ai được xem dữ liệu.

## 11. AOP proxy và self-invocation: nguyên nhân cache tưởng có nhưng không hoạt động

Cơ chế annotation thường đi qua Spring proxy. Ví dụ:

```java
@Service
public class ProductFacade {
    @Cacheable(cacheNames = "productDetail", key = "#p0")
    public ProductView find(String sku) {
        return repository.findBySku(sku);
    }

    public ProductView findFromInside(String sku) {
        return this.find(sku);
    }
}
```

Lời gọi `this.find(sku)` ở proxy mode phổ biến **không đi qua proxy**, nên interceptor có thể không sử dụng cache. Kết quả: repository được gọi nhiều lần dù code nhìn thấy `@Cacheable`.

### 11.1. Những tình huống khác

- Dùng `new ProductReader(...)` thay vì lấy bean từ Spring context.
- Method `private` hoặc non-overridable/final trong proxy mode không phù hợp.
- Cấu hình proxy type/interception khác với những gì developer giả định.
- Gọi method trong constructor hoặc pha init chưa qua proxy.
- Thiếu `@EnableCaching`.
- Annotation nằm ở nơi Spring không nhận diện trong cấu hình hiện hành.
- Có nhiều `CacheManager` nhưng service đang trỏ tới manager khác.

### 11.2. Cách xử lý

- Tách method annotated sang **Spring bean khác** rồi inject/call bean đó.
- Hoặc dùng explicit cache adapter trong application service.
- Test qua `ApplicationContext` và verify repository invocation count.
- Khi cần, kiểm tra startup logs, proxy class và cache operation metadata.

**Không chữa self-invocation bằng cách tăng maximumSize hoặc TTL**: đây là vấn đề interception, không phải cache hit policy.

## 12. @Cacheable, @CachePut, @CacheEvict và mối quan hệ với nguồn dữ liệu

Ba annotation thường được phối hợp:

```text
READ:
    @Cacheable -> HIT skip source / MISS load source

UPDATE:
    @CachePut  -> method vẫn chạy, put result mới
    hoặc
    @CacheEvict -> xóa key, lần đọc sau reload

DELETE / INVALIDATION:
    @CacheEvict -> remove key hoặc một cache namespace
```

### 12.1. @CachePut không nên đặt trên method trả boolean/void

```java
@CachePut(cacheNames = "productDetail", key = "#p0")
public boolean updatePrice(String id, long newPrice) {
    return repository.updatePrice(id, newPrice);
}
```

Ví dụ này có thể đưa **boolean** vào cache vốn chờ `ProductView`. Thay vào đó, nếu muốn `@CachePut`, method nên trả **snapshot nguồn đã cập nhật** đúng kiểu và scope.

Nếu method chỉ trả success flag/void, thường phù hợp hơn là `@CacheEvict` để lần read sau nạp lại.

### 12.2. @CacheEvict trước/sau invocation

Theo mặc định, `@CacheEvict` thường xóa sau khi method hoàn tất phù hợp. `beforeInvocation=true` có thể xóa trước method, kể cả method sau đó lỗi.

Chọn thời điểm theo transaction/consistency:

- Nếu xóa trước rồi DB update rollback, cache miss có thể làm nạp dữ liệu cũ và tạo race.
- Nếu xóa sau nhưng DB commit/Redis/L1 update xảy ra ngoài thứ tự, có thể có stale refill.
- Với data nghiêm về độ mới, dùng version/generation hoặc after-commit event/reconciliation.

Một annotation không thay thế transaction DB + cache.

### 12.3. Cập nhật list/search không tự xảy ra

Cập nhật `productDetail[SKU-123]` không tự invalidates:

- `categoryList[electronics]`.
- `searchResult[price<...>]`.
- `topProducts[...]`.
- `inventorySummary[...]`.

Nếu source thay đổi membership, rank hoặc aggregate, cần dependency invalidation theo domain event, TTL/generation hoặc xóa cache phù hợp. Không dùng `allEntries=true` quá rộng mà không xem ảnh hưởng cold-miss và source QPS.

## 13. Transaction: Spring Cache không tạo một ACID unit với database

Ví dụ:

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#p0")
public ProductView update(String id, UpdateCommand command) {
    return repository.updateAndReturnSnapshot(id, command);
}
```

Annotation cache và `@Transactional` đều thường được áp qua advice/proxy. **Không nên suy** thứ tự áp dụng luôn là “DB commit xong thì Caffeine put” ở mọi cấu hình.

Có thể xảy ra:

| Tình huống | Trạng thái DB | Caffeine | Hệ quả |
| --- | --- | --- | --- |
| Cache put trước commit, DB rollback | Giữ version cũ | Có thể giữ bản chưa commit | Reader sai |
| DB commit, process crash trước put | Bản mới | Vẫn bản cũ | Stale hit |
| DB commit, cache adapter lỗi | Bản mới | Không update | Stale/miss |
| Pod A put local L1 | DB mới | Pod B vẫn cache cũ | Nhiều pod không đồng bộ |
| Hai update v42/v43 hoàn tất ngoài thứ tự | v43 | Cache có thể trở về v42 | Ghi lùi dữ liệu |

### 13.1. Transaction-aware CacheManager

Spring cung cấp `TransactionAwareCacheManagerProxy` để một số thao tác `Cache.put/evict/clear` được phối hợp với **transaction synchronization** phù hợp.

Ví dụ cấu hình:

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;

@Bean
CacheManager transactionAwareCacheManager() {
    CaffeineCacheManager delegate = new CaffeineCacheManager(
            "productDetail");

    delegate.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5)));

    return new TransactionAwareCacheManagerProxy(delegate);
}
```

Điều này **có thể hoãn supported operations đến after-commit** nếu có transaction synchronization đang hoạt động. Nhưng:

- Không phải mọi method hay operation đều được defer như nhau.
- Không có atomic commit DB + Caffeine.
- Crash giữa DB commit và callback vẫn có thể bỏ mất cache update.
- Nếu không có transaction đang hoạt động, operation có thể thực hiện ngay.
- Không có cross-pod propagation tự động.

**Cache local có thể đơn giản hơn Redis ở network, nhưng không tự động có correctness mạnh hơn**.

### 13.2. Khi nào dùng outbox/invalidation?

Nếu thay đổi sản phẩm phải được phản ánh trên nhiều pods:

1. Ghi DB và outbox event trong cùng transaction.
2. Dispatcher/CDC phát event sau commit, có retry.
3. Consumer invalidate Caffeine L1 trên từng pod và/hoặc Redis L2 theo version/generation.
4. Reader kiểm tra SLA stale/read-after-write ở bước cần thiết.

Một `@TransactionalEventListener(AFTER_COMMIT)` chạy trong process giúp thời điểm phát sự kiện hợp lý hơn, nhưng **không tự durable qua crash** như transactional outbox.

## 14. @Cacheable(sync = true) và chống cache stampede theo key

Một hot key `SKU-123` vừa hết TTL, 500 request đến đồng thời. Nếu mỗi thread đều thấy miss rồi gọi DB, nguồn có thể nhận rất nhiều query trùng.

Spring Cache cho phép yêu cầu đồng bộ phép nạp:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#p0",
    sync = true
)
public ProductView getProduct(String id) {
    return repository.findProduct(id);
}
```

Khi provider hỗ trợ `Cache.get(key, Callable)` với semantics tính nguyên tử, Caffeine có thể gộp việc nạp cùng một key **trong phạm vi một cache object/JVM**.

### 14.1. Ba giới hạn quan trọng

1. **Không phải distributed single-flight**: 10 pod có thể đồng thời nạp cùng một key.
2. **Không giới hạn các key khác nhau**: 50.000 cold keys có thể tạo nhiều origin loads độc lập.
3. **Không tự bảo vệ nguồn khỏi lỗi/timeout**: waiter có thể chịu latency cao và cần deadline/backpressure.

Nếu nguồn có hard QPS quota, phải kết hợp rate/concurrency limit, queue bounded và cơ chế retry có jitter. Nếu cần coalescing toàn cluster, cần thiết kế coordination/fencing riêng, không chỉ bật `sync=true`.

### 14.2. Những ràng buộc của sync mode

Spring Cache đặt giới hạn cho `sync=true`, gồm:

- Chỉ một cache được chỉ định trong operation sync.
- Không dùng `unless` trong các tình huống sync mà Spring không hỗ trợ vì result-based veto không tương thích protocol đồng bộ.
- Không phối hợp tùy tiện thêm cache operations khác trên cùng method.
- Hiệu lực thực tế phụ thuộc khả năng provider hỗ trợ atomic loading.

Vì thế ví dụ `sync=true` ở đây **không có `unless`**, khác ví dụ đọc thông thường. Với kết quả null/negative cache, cần kiểm tra semantics provider/version và chọn wrapper phù hợp.

### 14.3. Atomic load không có nghĩa dữ liệu mới nhất

Nếu loader gọi một replica nguồn trễ, nhiều thread có thể cùng nhận một value stale nhưng “được nạp đúng một lần”. Cần sourceVersion, hard TTL/invalidation và chọn nguồn đọc theo consistency requirement; single-flight chỉ giải quyết **tải lặp**, không giải quyết freshness.

## 15. Caffeine L1 không phải Redis L2: ranh giới phân tán

Một hệ thống nhiều pod:

```mermaid
flowchart TD
    A[Pod A / Spring] --> B[Caffeine L1 A]
    C[Pod B / Spring] --> D[Caffeine L1 B]
    B -->|MISS| E[(Redis L2 shared)]
    D -->|MISS| E
    E -->|MISS| F[(Database / API nguồn)]
```

Cấu hình `CaffeineCacheManager` trên cả Pod A và Pod B **không tạo một cache được chia sẻ**. Mỗi instance có own:

- Key/value map và memory budget.
- Entry expiration/eviction state.
- Stats, cache warmup và load concurrency.
- Invalidation timing.
- Process lifecycle và GC.

### 15.1. @CacheEvict chỉ tác động tới CacheManager được chọn

Khi Pod A chạy:

```java
@CacheEvict(cacheNames = "productDetail", key = "#p0")
public void deleteProduct(String id) { ... }
```

Nếu manager là Caffeine local, Pod B có thể **vẫn giữ snapshot cũ** tới TTL hoặc khi nhận invalidation qua protocol riêng.

Nếu dùng `RedisCacheManager`, operation tác động Redis L2 nhưng không tự clear Caffeine L1 của các pod.

### 15.2. CompositeCacheManager không tự biến thành L1→L2

Spring có `CompositeCacheManager` cho phép **tìm một Cache theo tên** qua nhiều CacheManager theo thứ tự. Điều này **khác** với một cache hai tầng luôn:

```text
GET L1
  MISS -> GET L2
            MISS -> LOAD origin
                 -> PUT L2
                 -> PUT L1
```

Nếu manager đầu có thể tạo mọi cache name động, composite có thể luôn trả cache của manager đầu cho tên đó, khiến Redis manager sau **không bao giờ được hỏi** để lấy cache theo tên.

Muốn nhiều tầng thực sự, dùng **custom Cache adapter/CacheManager có orchestration xác định**, hoặc viết đường cache-aside riêng, với TTL/version/invalidation rõ ràng.

### 15.3. Đặt TTL L1 sao cho không kéo dài tuổi dữ liệu nguồn

Giả sử Redis L2 giữ `Product v41` đã được xác nhận từ nguồn 4 phút trước. Pod vừa đọc L2 và đưa vào L1 với `expireAfterWrite(5m)`; L1 có thể giữ value thêm 5 phút tính từ lúc ghi, dù hard freshness budget chỉ còn 1 phút.

Cần:

- Mang `sourceUpdatedAt`, `validUntil` hoặc sourceVersion metadata.
- Đặt **remaining TTL** bằng variable `Expiry` hoặc kiểm tra deadline ở đường đọc.
- Nếu nguồn đã hết hạn, bỏ qua L1 populate và đi đường revalidation phù hợp.
- Invalidation source → Redis/L1 theo SLA.

Chỉ so `TTL_L1 <= TTL_L2` về con số không đủ, vì TTL của L2 có thể đã chạy được một phần trước lúc populate L1.

## 16. Null values, errors và negative caching

Kết quả đọc có nhiều loại:

```text
FOUND             -> ProductView
NOT_FOUND         -> Nguồn xác nhận không có product
FORBIDDEN         -> Không được cấp quyền
TIMEOUT/ERROR     -> Nguồn không trả kết quả đáng tin
STALE_BUT_ALLOWED -> Snapshot cũ trong giới hạn nghiệp vụ
```

Không được gộp mọi trường hợp thành `null` rồi lưu vào cache.

### 16.1. Caffeine không lưu Java null trực tiếp

Native Caffeine cache có semantics không lưu value `null`. Spring adapter có thể mô phỏng null qua marker nếu `allowNullValues` được bật. Điều đó **khác** với negative caching có version, TTL riêng và invalidation khi CREATE.

Ví dụ wrapper:

```java
public enum LookupStatus { FOUND, NOT_FOUND }

public record LookupResult(
        LookupStatus status,
        ProductView product,
        long sourceVersion
) {}
```

Cùng domain có thể dùng cache name `negativeProduct` với TTL ngắn hoặc một native Caffeine cache có variable `Expiry` theo trạng thái.

### 16.2. Exception từ loader

Nếu repository throw:

- Không biến exception thành NOT_FOUND.
- Không tự ghi một value giả thành công vào cache.
- Trả lỗi/fallback theo SLA.
- Quan sát source timeout, load failures và origin concurrency.

`@Cacheable` có thể tránh gọi method trên cache hit, nhưng trên miss exception vẫn có thể đi ra caller. Cache errors khi provider operation fail cũng cần phân loại; `CacheErrorHandler` có thể điều khiển cách xử lý nhưng **không tạo dữ liệu đúng từ lỗi**.

### 16.3. Tránh đưa mutable entity vào cache

Một JPA entity có lazy associations, object graph lớn hoặc mutable fields có thể gây:

- Data race khi nhiều thread dùng chung Caffeine object.
- Serialization bất ngờ nếu chuyển sang Redis.
- Memory retention và GC cao.
- Giá trị bị sửa tại chỗ không đi qua cache put/version policy.

Ưu tiên **immutable DTO snapshot** với identity, sourceVersion và các fields cần phục vụ.

## 17. Capacity/expiration trong JVM và ảnh hưởng GC

Caffeine có thể rất nhanh ở đường HIT, nhưng dữ liệu nằm trong heap Java:

```text
L1 cache entries
  -> key objects
  -> value objects
  -> collection graphs
  -> Caffeine metadata
  -> live heap/GC pressure
```

### 17.1. Không đặt maximumSize theo cảm tính

Nếu mỗi value trung bình 2 KiB theo payload và có 50.000 entries:

```text
50.000 × 2 KiB = 100.000 KiB ≈ 97,7 MiB payload
```

Đây **không phải heap used thực**. Object headers, references, alignment, cache metadata, array backing và graph sharing khiến ước lượng heap khác nhiều.

Nếu một pod có `-Xmx=1GiB`, không nên giả định dành hết 1GiB cho cache được. Ứng dụng còn request DTO, JSON, buffers và GC headroom; container RSS còn bao gồm non-heap/native.

### 17.2. Chi phí mỗi JVM nhân theo số pod

Với 8 pod, mỗi pod giữ 100 MiB cache payload thì có thể có **8 bản sao hot set**, tổng payload khoảng 800 MiB trên fleet (chưa kể overhead). Redis L2 chia sẻ có profile memory khác.

Khi autoscaling từ 8 lên 32 pod:

- Tổng RAM dùng cho L1 tăng.
- Mỗi pod mới có L1 lạnh, Redis QPS có thể tăng.
- Hit rate và memory budget phải đánh giá theo fleet và theo pod.
- Không dùng `estimatedSize()` của một pod để đại diện mọi pod.

### 17.3. Eviction vs expiration

- `maximumSize`/`maximumWeight`: eviction do capacity.
- `expireAfterWrite`/`expireAfterAccess`/`Expiry`: entry hết hạn theo policy.
- `invalidate`/`clear`: loại do thao tác rõ.
- JVM GC: thu hồi object khi không còn strong reference; không đồng nghĩa TTL hết ngay.

Caffeine thực hiện maintenance theo hoạt động và tùy scheduling; `estimatedSize()` có thể chưa phản ánh ngay mọi expired entry. Trong tests dùng fake `Ticker` và `cleanUp()` có chủ đích, không ép `cleanUp()` chạy trên hot path mỗi request.

## 18. Gắn observability với CacheManager và Caffeine

Nếu đã bật `recordStats()`, có thể đọc số liệu native:

```java
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;

Cache springCache = cacheManager.getCache("productDetail");

if (springCache instanceof CaffeineCache caffeineCache) {
    CacheStats stats = caffeineCache.getNativeCache().stats();
    long hits = stats.hitCount();
    long misses = stats.missCount();
    long evictions = stats.evictionCount();
    double hitRate = stats.hitRate();
}
```

`cacheManager` là bean đã inject trong ứng dụng. `recordStats()` cần bật trên cache native tương ứng; nếu không, stats có thể không phản ánh lượng request thực tế.

### 18.1. Stats và đơn vị quan sát

- Caffeine stats phản ánh **lượt thao tác cache** trên cache object, không mặc định số HTTP requests.
- Một request có thể gọi nhiều cache keys.
- Một số cache được query từ background job, không phải user request.
- Mỗi JVM có một bộ stats riêng.
- Counter tích lũy nên được đổi ra rate/increase theo cùng cửa sổ thời gian.
- Nếu chưa có lượt lookup, hit rate theo thống kê/provider có thể mang giá trị mặc định; trong dashboard nên thể hiện **N/A khi mẫu số bằng 0**.

### 18.2. Micrometer / Spring Boot Actuator

Khi có Actuator/Micrometer và cache được bind phù hợp, hệ thống có thể xuất metrics theo cache name/provider. Tên/chỉ số phụ thuộc phiên bản Spring Boot và registry.

Một cách gắn native Caffeine cache minh họa:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
        meterRegistry,
        caffeineCache.getNativeCache(),
        "productDetail");
```

`meterRegistry` và `caffeineCache` là đối tượng đã có trong context. Nếu Spring Boot đã tự bind cache, **không đăng ký thủ công lần nữa** cho cùng cache/metric; kiểm tra instrumentation hiện có trước.

### 18.3. Cache tạo sau startup và metrics

Một số cơ chế auto-binding chỉ thấy cache đã tồn tại lúc khởi tạo monitoring. Nếu cache name được tạo **động về sau**, metrics có thể chưa xuất hiện cho cache mới trừ khi được đăng ký/bind phù hợp.

Điều này là thêm một lý do nên **định nghĩa cache names tĩnh trước startup** khi có thể.

### 18.4. Không dùng cache key làm metric label

Nên dùng nhãn thấp cardinality như:

```text
cache_name, tier, outcome, environment, application
```

Không gắn từng `sku`, `tenantId`, `userId`, query digest vào metric label cho mọi entry. Làm vậy có thể khiến số time series tăng rất lớn và có nguy cơ lộ dữ liệu.

## 19. Dashboard: cache tốt phải giảm chi phí mà vẫn đúng

Một bộ metric tối thiểu:

| Metric | Câu hỏi |
| --- | --- |
| Caffeine hit/miss theo cache name | Hot set có được phục vụ tại L1? |
| Evictions theo capacity | Cache budget có đẩy hot entries ra? |
| Expired removals | TTL có làm cache lạnh thường xuyên? |
| `estimatedSize` hoặc weight estimate | Có giữ quá nhiều data không? |
| JVM used heap / GC pause p95/p99 | Cache tăng live heap hay pause? |
| Redis L2 lookups/latency | L1 miss có tạo tải Redis lớn? |
| Origin calls/s, load time | L1/L2 đang tiết kiệm được bao nhiêu nguồn? |
| API p50/p95/p99 | Người dùng có thấy nhanh hơn? |
| DB error/retry/timeout | Miss storm có làm nguồn quá tải? |
| Invalidation lag / stale served | Dữ liệu có đạt SLA độ mới? |
| Cold-start time after deploy | L1 của pod mới mất bao lâu để ấm? |
| Cache put/evict errors | Cơ chế cập nhật có hoạt động? |

### 19.1. Mean hit rate không đủ

Giả sử hai cấu hình:

| Cấu hình | L1 hit | API mean | API p99 | Used heap |
| --- | ---: | ---: | ---: | ---: |
| A | 80% | 12 ms | 80 ms | 300 MiB |
| B | 90% | 9 ms | 250 ms | 780 MiB |

Số liệu là **giả lập**. B có hit rate và mean tốt hơn nhưng p99 tệ hơn nhiều, có thể do GC/lock/memory pressure. Nếu SLO yêu cầu p99 nhỏ hơn 100 ms, B **không đạt**.

Đừng chọn cache config chỉ vì hit rate cao; đo heap, GC, nguồn và tail latency.

### 19.2. Chọn TTL theo đúng freshness budget

Một cache product detail có TTL 5 phút không tự bảo đảm giá đúng ngay sau update. Nếu nghiệp vụ yêu cầu thấy giá mới trong vài giây:

- Có invalidation event hoặc version/revalidation.
- Chọn TTL bảo thủ nếu event có thể trễ.
- Không dùng `expireAfterAccess` làm cơ chế duy nhất cho hot data, vì truy cập liên tục có thể kéo dài tuổi entry.
- Không cấp full TTL mới cho value cũ được nạp từ Redis.

### 19.3. Tổng hợp hit rate toàn fleet

Không lấy trung bình đơn giản hit rate của các pod có số lookup khác nhau.

```text
Pod A: 9000 lookups, 9000 hits  -> 100%
Pod B: 1000 lookups,  100 hits  -> 10%

Fleet hit rate = (9000+100)/(9000+1000) = 91%
Không phải (100%+10%)/2 = 55%
```

Tổng **hit counts** và **lookup counts** trước rồi tính tỷ lệ. Cần cùng time window, cache name và workload scope.

## 20. Integration test qua Spring proxy: đọc cache và invalidation

Để kiểm chứng Caffeine thực sự hoạt động cùng Spring, test phải lấy bean qua Spring context. Ví dụ JUnit 5 + Spring Test + Mockito dưới đây là một test tự chứa; trong hệ thực, các kiểu có thể là top-level class.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = LocalCacheIntegrationTest.Config.class)
class LocalCacheIntegrationTest {
    record View(String tenant, String sku, long version) {}

    interface Repo {
        View find(String tenant, String sku);
    }

    static class Reader {
        private final Repo repo;

        Reader(Repo repo) {
            this.repo = repo;
        }

        @Cacheable(
            cacheNames = "productDetail",
            key = "#p0 + ':' + #p1"
        )
        public View get(String tenant, String sku) {
            return repo.find(tenant, sku);
        }

        @CacheEvict(
            cacheNames = "productDetail",
            key = "#p0 + ':' + #p1"
        )
        public void invalidate(String tenant, String sku) {
            // Cache interceptor evicts this key.
        }
    }

    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        CacheManager cacheManager() {
            CaffeineCacheManager manager =
                    new CaffeineCacheManager("productDetail");
            manager.setCaffeine(Caffeine.newBuilder()
                    .maximumSize(100)
                    .expireAfterWrite(Duration.ofMinutes(1))
                    .recordStats());
            return manager;
        }

        @Bean
        Repo repo() {
            return mock(Repo.class);
        }

        @Bean
        Reader reader(Repo repo) {
            return new Reader(repo);
        }
    }

    @Autowired Reader reader;
    @Autowired Repo repo;

    @Test
    void hitSkipsRepositoryAndEvictForcesReload() {
        View v41 = new View("t1", "SKU-123", 41);
        View v42 = new View("t1", "SKU-123", 42);

        when(repo.find("t1", "SKU-123")).thenReturn(v41, v42);

        assertEquals(v41, reader.get("t1", "SKU-123"));
        assertEquals(v41, reader.get("t1", "SKU-123"));
        verify(repo, times(1)).find("t1", "SKU-123");

        reader.invalidate("t1", "SKU-123");

        assertEquals(v42, reader.get("t1", "SKU-123"));
        verify(repo, times(2)).find("t1", "SKU-123");
    }
}
```

### 20.1. Điều test này chứng minh

- Bean `Reader` được Spring tạo và gọi **qua proxy**.
- Lượt đọc thứ hai hit cache, không gọi repository thêm.
- Invalidation theo key làm lượt đọc tiếp theo reload.
- Caffeine cache name và Spring Cache annotation được nối đúng.

### 20.2. Điều test chưa chứng minh

- TTL thật được áp đúng (cần fake ticker hoặc test riêng).
- Hai pod được invalidate đồng thời (không đúng nếu chỉ dùng Caffeine local).
- DB transaction và cache invalidation atomic.
- Cache vẫn đúng dưới concurrency/refresh ngoài thứ tự.
- Với Docker/Kubernetes, TTL và GC có phù hợp tải thật không.

Mỗi loại yêu cầu cần test phù hợp, không dùng một test “hit rồi evict” làm bằng chứng cho toàn kiến trúc.

## 21. Kiểm thử TTL, eviction và thời gian giả lập

Một test dựa trên `Thread.sleep(60_000)` vừa chậm vừa dễ flake. Caffeine có `Ticker` cho phép điều khiển thời gian trong test.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nowNanos = new AtomicLong();
Ticker fakeTicker = nowNanos::get;

Cache<String, String> nativeCache = Caffeine.newBuilder()
        .maximumSize(10)
        .expireAfterWrite(Duration.ofSeconds(10))
        .ticker(fakeTicker)
        .build();

nativeCache.put("K", "v41");
assert "v41".equals(nativeCache.getIfPresent("K"));

nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(11));
assert nativeCache.getIfPresent("K") == null;

nativeCache.cleanUp();
```

### 21.1. Phối hợp với Spring CacheManager

Có thể đăng ký cache native sử dụng fake ticker vào `CaffeineCacheManager` trong test, sau đó gọi service annotated qua Spring proxy và verify repository invocation count.

**Test hai lớp khác nhau:**

1. Test Caffeine native: expiration/eviction semantics.
2. Test Spring integration: key, interceptor, cache name, method invocation.

Việc tách này giúp phân biệt lỗi chính sách provider với lỗi cấu hình Spring.

### 21.2. Đừng viết test FIFO/LRU giả định

Caffeine có chính sách admission/eviction phức tạp, không hứa “entry thêm đầu tiên chắc chắn bị loại đầu tiên” trong mọi workload. Nên kiểm tra:

- Cache không tăng vô hạn.
- Sau maintenance, số entry được kiểm soát bởi policy.
- Entry quá hạn không được trả như hit.
- Hot-set hit rate tốt trong benchmark có kiểm soát.
- Origin QPS không vượt budget khi eviction/expiration.

### 21.3. Ticker chỉ điều khiển thời gian Caffeine

Nếu `Expiry` còn dùng `Clock.systemUTC()` để tính epoch deadline, fake `Ticker` không tự điều khiển wall clock đó. Inject một `Clock` testable để test nguồn deadline/cross-tier freshness nhất quán.

## 22. Ma trận kiểm thử Spring + Caffeine

| Kịch bản | Điều kiện PASS |
| --- | --- |
| Thiếu dependency Caffeine | Startup/test phát hiện provider sai, không âm thầm nhận cấu hình khác |
| Quên `@EnableCaching` | Test phát hiện method luôn gọi repository |
| Cache name sai chính tả | Với static names, kiểm tra tên không tồn tại và fail-fast phù hợp |
| `@Cacheable` gọi lần đầu | Miss → method/repository chạy |
| `@Cacheable` gọi lần hai cùng key | Hit → method có thể được skip |
| Cache key khác tenant | Không chia sẻ entry giữa tenant |
| Key generator read/update | Hai phương thức dùng cùng logical key |
| Method tự gọi qua `this` | Test bộc lộ proxy bypass |
| Bean được tạo bằng `new` | Không giả định annotation có hiệu lực |
| Method trả null | Không lưu null nếu cấu hình policy nói không |
| Negative marker | FOUND/NOT_FOUND TTL khác và CREATE invalidation |
| Cache vượt `maximumSize` | Không giữ vô hạn, eviction được quan sát |
| Hết `expireAfterWrite` | Không được tiếp tục hit sau mốc TTL |
| `expireAfterAccess` | Hot key có thể sống qua nhiều reads; hard freshness riêng |
| `@Cacheable(sync=true)` | Cùng key trong JVM được coalesced khi provider hỗ trợ |
| 1000 key khác nhau miss | Global concurrency/rate limiter bảo vệ nguồn |
| `@CachePut` trên update | Method luôn chạy; put result đúng kiểu/scope |
| DB rollback | Cache không chứa snapshot chưa commit theo thiết kế |
| DB commit rồi cache put error | Fallback/retry/reconciliation, metric rõ |
| Update giá thay đổi list/search | Dependency invalidation đúng phạm vi |
| Pod A evict L1, Pod B chưa evict | Multi-pod freshness contract được kiểm tra |
| Redis L2 hit với value cũ | L1 không reset hard source deadline |
| Pod mới cold cache | Redis/origin QPS trong ngân sách |
| Caffeine stats per pod | Fleet hit ratio tính theo counts, không trung bình percentages |
| Memory leak do dynamic cache names | Static cache names/metric alert chặn cardinality |
| Record immutable vs JPA entity | Không share object mutable sai cách |
| Actuator metrics | Cache được bind đúng, không duplicate meters |

### 22.1. Test theo đường dữ liệu end-to-end

Một kiểm thử thực tế tốt nên đi qua:

```text
HTTP/API call
   -> Spring controller
   -> Spring service proxy
   -> CaffeineCacheManager
   -> Repository mock/test database
   -> return DTO
```

Đồng thời quan sát:

- Số lần repository được gọi.
- Đối tượng cache native có đúng key không.
- TTL/size của cache thực sự là policy mong muốn.
- Response không trả nhầm tenant/locale/permission.
- Lỗi nguồn và lỗi cache được phân loại riêng.

## 23. Sự cố thường gặp khi tích hợp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Có annotation nhưng repository luôn chạy | Quên `@EnableCaching`, self-invocation, bean tạo bằng `new` | Test qua proxy, kiểm tra configuration |
| Cache không hết hạn | Chưa áp spec, manager khác, custom cache policy khác | Kiểm tra native Caffeine cache/TTL test |
| Cache hit 0% | Key không ổn định, query params thay đổi, cold cache | Log key đã redacted, stats theo name |
| Dữ liệu tenant A sang tenant B | Key thiếu tenant/permission scope | Golden key tests, security review |
| `@CachePut` không làm mới read | Key read/write lệch, khác cache name | So key generator và CacheManager |
| Entry vẫn cũ sau update từ pod khác | Caffeine local, thiếu invalidation phân tán | Theo dõi event/TTL/version |
| Redis mới nhưng L1 cũ | Không invalidate Caffeine hoặc reset source age | L1 sourceVersion/validUntil checks |
| Heap/GC tăng mạnh | Cache quá lớn, value graph lớn, nhiều cache names động | Heap profile, max size/weight, RSS |
| Metrics không hiện | Chưa `recordStats()`/bind, cache tạo sau startup | Native stats, Actuator cache binding |
| Duplicated metrics | Auto-bind và manual monitor cùng cache | Kiểm tra MeterRegistry names/tags |
| Không cache null dù muốn negative cache | `allowNullValues=false`/`unless` | Dùng wrapper trạng thái riêng |
| Error bị cache thành NOT_FOUND | Loader chuyển timeout thành null | Tách error handling và negative TTL |
| Sync=true không chống overload đa pod | Chỉ coalesce trong một JVM | Rate/concurrency limit, distributed policy |
| Cache clear làm DB tăng QPS | Evict toàn namespace quá rộng | Invalidate theo key/group, warmup |
| Boot properties không có tác dụng | Đã định nghĩa custom CacheManager | Kiểm tra beans và code config |
| Multiple managers chọn sai provider | Bean selection/annotation cacheManager | Xác định manager name, `@Primary` |
| Native Caffeine key từ record không khớp Redis | Không có encoding chuẩn cross-provider | Key contract và adapter riêng |
| GC pause làm p99 tăng dù hit cao | Heap/cache object footprint lớn | Heap, allocation, GC, p99 |
| Cached snapshot cũ sau refresh | Update ngoài thứ tự, thiếu version fencing | Versioned conditional publish |

### 23.1. Quy trình debug tối thiểu

1. Xác minh annotation caching thực sự đã bật.
2. In/inspect danh sách `CacheManager` beans và provider thực tế.
3. Kiểm tra `cacheName`, key generator và input scope.
4. Xem cache object native và stats.
5. Gọi read hai lần, verify repository invocation count.
6. Thử invalidate qua external Spring bean/proxy call.
7. Kiểm tra TTL bằng fake ticker hoặc integration test ngắn, không suy từ cấu hình.
8. Kiểm tra cache hit trên **mỗi pod**.
9. Kiểm tra freshness metadata/sourceVersion khi data thay đổi.
10. Quan sát heap/GC, Redis/origin QPS và API p99.

## 24. Bài tập tình huống

Một nền tảng bán hàng chạy **8 pod Spring Boot**, mỗi pod có Caffeine L1. Database là nguồn có thẩm quyền; hệ thống còn có Redis L2 để giảm tải database. Đội ngũ mới bổ sung:

```yaml
spring:
  cache:
    type: caffeine
    cache-names: productDetail, categoryList
    caffeine:
      spec: maximumSize=50000,expireAfterAccess=30m,recordStats
```

Service:

```java
@Cacheable(cacheNames = "productDetail")
public ProductView getProduct(
        String tenantId, String sku) { ... }

@CachePut(cacheNames = "productDetail")
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }

public ProductView getFromInside(String tenantId, String sku) {
    return this.getProduct(tenantId, sku);
}
```

Hiện tượng:

- Một vài pod có p99 xấu sau nhiều ngày chạy.
- Giá sản phẩm nguồn đổi nhưng key nóng liên tục được truy cập vẫn trả bản cũ.
- Update giá trên Pod A không làm mới Pod B.
- Một số lượt đọc từ method `getFromInside` luôn gọi repository.
- Cache `categoryList` rất nhiều entry lớn, làm heap tăng.
- Redis L2 vẫn có key sau khi Pod A evict Caffeine L1; một số key Redis đã cũ theo sourceVersion.
- Actuator hiển thị stats không đầy đủ cho một số cache tạo lúc chạy.

### 24.1. Câu hỏi

1. Vai trò của `CaffeineCacheManager` khác `RedisCacheManager` ở điểm nào quan trọng nhất?
2. `@EnableCaching` có chức năng gì? Chỉ có Caffeine trên classpath đã đủ chưa?
3. Với `expireAfterAccess=30m`, vì sao một hot SKU có thể nằm trong cache rất lâu dù giá đổi?
4. Vì sao `maximumSize=50000` không bảo đảm heap dưới một lượng MiB cố định?
5. Vì sao cấu hình chung không phù hợp nếu `productDetail` nhỏ và `categoryList` lớn/TTL khác?
6. Đề xuất cấu hình `registerCustomCache` có TTL/size riêng cho hai cache.
7. Nếu `@Cacheable` và `@CachePut` đều dùng default key, tại sao key update có thể khác key read?
8. Viết một `KeyGenerator` dùng tenant + SKU để hai method dùng cùng key; cần validate điều gì?
9. Vì sao `this.getProduct(...)` có thể không dùng cache dù `@Cacheable` hiện diện?
10. Nếu Spring Boot đã có một `@Bean CacheManager` custom, properties `spring.cache.caffeine.spec` có luôn được áp dụng không?
11. `@Cacheable(sync=true)` giúp gì khi 500 request đồng thời miss cùng một SKU? Nó không bảo vệ được gì trên 8 pods?
12. Một method trả `null` khi database không có SKU. `setAllowNullValues(false)` và `unless="#result == null"` có nghĩa gì?
13. Nếu SKU có thể được CREATE 2 giây sau NOT_FOUND, thiết kế negative caching như thế nào?
14. Khi Pod A `@CacheEvict`, Pod B có nhận được invalidation tự động không?
15. `CompositeCacheManager` có tự tạo đường Caffeine L1→Redis L2 không? Vì sao?
16. Vì sao copy value từ Redis với full TTL mới có thể kéo dài độ cũ của nguồn?
17. `TransactionAwareCacheManagerProxy` giải quyết một phần race nào và không giải quyết điều gì?
18. Cần đo gì để biết tăng maximumSize có đáng chi phí heap/GC?
19. Golden test và integration test nào chứng minh đúng key, cache hit và eviction?
20. Nếu triển khai thêm 16 pod, chi phí RAM của L1 và thời gian cold-start thay đổi thế nào?

### 24.2. Gợi ý đối chiếu

1. Caffeine local trong từng JVM, Redis shared qua mạng; Spring CacheManager chọn provider/cache name.
2. Bật annotation interception trên managed beans; classpath dependency một mình không đủ.
3. Access TTL được gia hạn bởi hit, hot key có thể sống lâu; cần write TTL/hard deadline/invalidation.
4. Entry count không đo size của object graph; cần maximumWeight/weigher và heap profiling.
5. Mỗi cache có value size, hot set, source update và freshness budget khác nhau; cấu hình riêng sẽ dễ kiểm soát.
6. Ví dụ `productDetail maximumSize=20000 expireAfterWrite=5m`; `categoryList maximumSize=1000 expireAfterWrite=30s`, sau đó benchmark.
7. Read có hai arguments còn update có ba; default `SimpleKeyGenerator` thường tạo các key khác nhau.
8. Có thể dùng immutable `ProductKey(tenantId,sku)`; validate null, canonical identity và permission scope.
9. Self-invocation trong proxy mode bypass interceptor.
10. Không; custom bean thường làm Boot auto-config không tự tạo/áp một manager mới.
11. Gộp cùng-key load trong một Caffeine cache khi provider hỗ trợ; không gộp đa pod/các key khác nhau và không tạo global source budget.
12. Không lưu null; `unless` bỏ cache result null, nhưng không phải negative caching.
13. Wrapper NOT_FOUND, TTL ngắn, event invalidation sau CREATE; không cache timeout thành NOT_FOUND.
14. Không; mỗi JVM có cache riêng, cần event/TTL/generation cross-pod.
15. Không. Nó chọn CacheManager theo tên cache, không tự thực hiện từng-key L1 miss→L2→origin.
16. TTL của value nguồn có thể đã chạy ở Redis trước khi copy; dùng remaining hard deadline.
17. Có thể defer supported operations tới after-commit; không tạo atomic DB+cache và không bảo đảm cross-pod.
18. L1 hit rate, Redis/DB QPS, heap/RSS, GC pause p99, eviction, API p99, stale violations.
19. Test qua Spring context, key cùng scope, get hai lần repository một lần, evict rồi reload, TTL bằng fake ticker.
20. Thêm 16 bản L1 có thể tăng tổng RAM, các pod mới lạnh làm Redis L2 chịu tải; cần quan sát fleet hot set và warmup.

## Ghi nhớ

**`CaffeineCacheManager` là adapter đưa Caffeine native cache vào Spring Cache trên từng JVM**, chứ không phải Redis hoặc một cache phân tán. Với Spring Boot, có thể dùng `spring.cache.type=caffeine` và `spring.cache.caffeine.spec` khi auto-configuration phù hợp, hoặc tạo bean `CaffeineCacheManager` để cấu hình rõ cache names, `maximumSize/maximumWeight`, TTL và stats. Khi mỗi cache có đặc tính khác nhau, dùng `registerCustomCache` với policy riêng. Để annotation có tác dụng, cần `@EnableCaching`, lời gọi qua **Spring proxy** và **key contract nhất quán** giữa đọc/ghi/evict; `@Cacheable(sync=true)` chỉ giúp gộp loader theo phạm vi provider và không thay distributed coordination. **Cache cục bộ không tự đồng bộ qua các pod**, TTL không thay invalidation/version, và Spring Cache không tạo transaction DB + cache nguyên tử. Hãy kiểm chứng bằng Spring integration tests, fake Ticker, Caffeine stats/Micrometer, cùng số liệu heap/GC, Redis/origin QPS, p95/p99 và freshness trước khi đưa Caffeine L1 vào production.
