# Cấu hình TTL, tiền tố khóa và serializer theo vùng cache

## 1. Một `CacheManager` không có nghĩa mọi dữ liệu dùng chung một chính sách

Giả sử ứng dụng thương mại Spring Boot phục vụ ba loại dữ liệu:

- **Thông tin danh mục công khai** thay đổi vài lần mỗi ngày, có thể cache khoảng 30 phút.
- **Chi tiết giá sản phẩm** thay đổi thường xuyên và cần kiểm soát độ cũ chặt hơn, chỉ cache 2 phút.
- **Thông tin quyền truy cập** không được trả sai sau khi thu hồi, có thể cần TTL ngắn hoặc không dùng cache-aside thông thường.

Nếu cấu hình chung một TTL 30 phút cho mọi vùng, giá/quyền có nguy cơ cũ. Nếu cấu hình chung 10 giây, database/API nguồn phải gánh nhiều cache miss không cần thiết. Cùng lúc, nếu mọi giá trị được tuần tự hóa bằng một cơ chế Java mặc định không kiểm soát schema, đợt deploy mới có thể không đọc được entry của phiên bản trước. Một tiền tố khóa không phân biệt ứng dụng và môi trường còn có thể khiến hai service vô tình dùng chung key Redis.

Ba quyết định cần **tách biệt nhưng thiết kế cùng nhau**:

1. **TTL/expiration:** Một entry được coi là có hiệu lực bao lâu theo chính sách cache?
2. **Key prefix/namespace:** Key thuộc ứng dụng, môi trường, phiên bản và cache region nào?
3. **Serializer:** Key/value được chuyển thành byte hoặc object như thế nào, có tương thích sau deploy không?

Bài này thuộc chương **Tích hợp Spring** của module **DATA_CACHING**. Module hướng đến giảm độ trễ và tải nguồn dữ liệu, nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, dùng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành.

Sau bài học, bạn sẽ:

- Hiểu mối quan hệ giữa `@Cacheable`, `CacheManager`, cache region và key vật lý trong Redis.
- Cấu hình **`RedisCacheManager` với `RedisCacheConfiguration` riêng từng cache name**, bao gồm TTL, prefix và value serializer.
- Cấu hình **CaffeineCacheManager** với expiration/maximum size khác nhau theo cache.
- Phân biệt serializer cho **key**, **value**, và contract của DTO/schema sau rolling deploy.
- Thiết kế cache null/negative cache, xóa vùng cache, versioned namespace và migration an toàn.
- Viết integration test xác minh TTL, byte key, serialization, eviction, startup và ảnh hưởng lên nguồn.

## 2. Kiến trúc: từ lời gọi Spring tới key/value của provider

```mermaid
flowchart TD
    A["ProductService.getView(tenant, sku, locale)"] --> B["Spring Cache interceptor"]
    B --> C["Chọn cache region: productViewV3"]
    C --> D["Sinh logical key bằng key / SpEL / KeyGenerator"]
    D --> E["CacheManager + Cache provider"]
    E --> F["RedisCache: key prefix + key serialization"]
    E --> G["CaffeineCache: object key trong JVM"]
    F --> H["Redis lưu bytes của key và value + expiration"]
    G --> I["Caffeine giữ object tham chiếu + expiration"]
```

Ví dụ annotation:

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0 + ':' + #p1")
public ProductView findProduct(String tenantId, String sku) {
    return repository.loadView(tenantId, sku);
}
```

Lời gọi này xác định **logical region** là `productViewV3` và **logical key** do SpEL tính. Sau đó:

- Với **Caffeine**, key/value thường được giữ dưới dạng object Java trong heap một JVM; expiration do Caffeine điều khiển.
- Với **Spring Data Redis**, `RedisCache` thường xây key từ cache name + prefix + logical key, chuyển key/value qua serializer, và ghi kèm TTL nếu vùng đó cấu hình expiration.

**Cần phân biệt ba tên:** tên Java method không mặc nhiên là cache name; cache name không mặc nhiên là Redis key hoàn chỉnh; `key = ...` trong annotation không mặc nhiên là toàn bộ byte key gửi tới Redis.

### 2.1. Ví dụ logical key và physical key

Giả sử:

```text
cacheName       = productViewV3
logical key     = tenant-A:SKU-42
prefix function = name -> "commerce:prod:v3:" + name + "::"
serializer key  = UTF-8 string

Redis key:
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

Đây là **một hợp đồng minh họa**. Nếu đổi `StringRedisSerializer` sang serializer khác, hoặc cấu hình cache name prefix khác, byte key thực tế có thể khác. Hãy kiểm thử bằng provider thật, không suy từ chuỗi in log ra byte key.

### 2.2. Region là đơn vị policy

| Cache region | Giá trị | TTL ví dụ | Prefix/version | Serializer ví dụ |
| --- | --- | --- | --- | --- |
| `productViewV3` | `ProductView` theo tenant/SKU | 2 phút | `commerce:prod:v3:productViewV3::` | JSON typed `ProductView` |
| `catalogSummaryV2` | `CatalogSummary` công khai | 30 phút | `commerce:prod:v3:catalogSummaryV2::` | JSON typed `CatalogSummary` |
| `promotionRuleV4` | `PromotionRule` theo điều kiện | 30 giây | `commerce:prod:v3:promotionRuleV4::` | JSON typed `PromotionRule` |

Các TTL trên chỉ là **ví dụ để minh họa cấu hình**, không phải giá trị chuẩn cho mọi sản phẩm. Chọn TTL cần dựa trên độ mới chấp nhận được, tần suất update, miss cost, capacity và cơ chế invalidation.

## 3. Spring Cache không tự cung cấp TTL trong annotation

`@Cacheable` chủ yếu chỉ định **vùng cache, key và điều kiện**:

```java
@Cacheable(
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductView getView(String tenantId, String sku) {
    return repository.loadView(tenantId, sku);
}
```

Trong Spring Cache abstraction thông thường, **không có thuộc tính TTL tiêu chuẩn per-entry trên `@Cacheable`** tương đương `ttl = "2m"`. TTL được cung cấp bởi cấu hình và khả năng của cache provider (Redis, Caffeine, v.v.), hoặc bằng một adapter riêng có hợp đồng rõ.

**Không nhầm:**

- `unless = "#result == null"`: không đưa kết quả null vào cache sau khi method chạy; **không phải TTL**.
- `condition = ...`: chọn có dùng cache cho lời gọi không; **không gia hạn TTL**.
- `@CacheEvict`: xóa mapping theo chính sách; **không tự đặt expiration**.
- `@CachePut`: thực thi phương thức rồi cập nhật cache; nếu dùng Redis có TTL cấu hình, việc cập nhật thường **bắt đầu thời gian sống mới** theo chính sách ghi.

Muốn TTL khác nhau theo từng vùng, cần cung cấp **cấu hình từng cache name**, không bắt controller phải tự gọi `EXPIRE` sau `@Cacheable`.

## 4. Phân biệt TTL, TTI, invalidation và eviction

| Khái niệm | Khi nào bị ảnh hưởng? | Ví dụ |
| --- | --- | --- |
| **Time-to-live (TTL)** / expire after write | Đếm thời gian từ khi ghi/tạo entry theo provider | Giá trị hết hạn 120 giây sau put |
| **Time-to-idle (TTI)** / expire after access | Đếm từ lần truy cập cuối theo policy hỗ trợ | Entry ít được dùng bị loại sau 5 phút không đọc |
| **Explicit invalidation** | Ứng dụng biết nguồn đổi và chủ động xóa/đổi generation | Sau DB commit, invalidate `productViewV3` key tương ứng |
| **Size/weight eviction** | Provider loại entry để giữ ngân sách RAM | Caffeine `maximumSize`, Redis `maxmemory-policy` |
| **Version/fencing** | Từ chối bản cache thấp revision hoặc thế hệ hiện hành | Không publish revision 41 sau khi biết revision 42 |

**TTL không phải cam kết độ mới tuyệt đối.** Entry giá sản phẩm có TTL 2 phút vẫn có thể sai ngay 10 ms sau khi database commit thay đổi giá nếu không invalidation. Ngược lại, tăng TTL có thể cải thiện hit rate nhưng làm tăng khoảng stale tối đa khi invalidation thất bại.

### 4.1. Thời gian hết hạn không nhất thiết là thời gian dọn vật lý

Redis có thể phát hiện key đã hết hạn khi truy cập hoặc trong quy trình cleanup nền; Caffeine cũng có maintenance. Key **không còn hợp lệ để trả** có thể chưa được thu dọn vật lý ở đúng microsecond TTL chạm mốc. Đừng dựa vào số key còn thấy trong metric để suy entry luôn đọc được.

## 5. Mặc định của Spring Data Redis: phải biết trước khi chỉnh

Với nhiều phiên bản Spring Data Redis hiện hành, `RedisCacheConfiguration.defaultCacheConfig()` đưa ra một số mặc định phổ biến như:

| Thành phần | Ý nghĩa mặc định thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| TTL | Không đặt expiration tự động cho mỗi entry | Có nên đặt TTL để tránh key tồn tại quá lâu? |
| Null caching | Có thể cho phép lưu null qua biểu diễn nội bộ | Có cần chặn null hoặc cấu hình negative caching riêng? |
| Key prefix | Có tiền tố theo cache name, thường dạng `cacheName::` | Có cách ly app/environment/version chưa? |
| Key serializer | Thường dùng biểu diễn string cho key | Key có chuẩn hóa và encode nhất quán không? |
| Value serializer | Có thể dùng JDK serialization theo cấu hình mặc định | Có an toàn/tương thích/quan sát được không? |

**Đây là cơ sở tham khảo, không phải một cam kết bất biến giữa mọi phiên bản Spring Boot/Spring Data Redis.** Cấu hình tự động, bean do ứng dụng cung cấp, classpath và version có thể thay đổi mặc định. Đừng deploy dựa trên việc “framework chắc chắn đang set TTL 5 phút” khi chưa kiểm tra bean `RedisCacheManager` thực tế.

### 5.1. Vì sao không để TTL mặc định vô hạn cho mọi cache?

Một vùng có key sinh từ tenant, locale và page có thể tăng số entry mãi khi người dùng liên tục truy cập dữ liệu mới. Dù Redis có `maxmemory` để eviction, bạn đang chuyển việc kiểm soát vòng đời sang cơ chế loại bỏ do áp lực bộ nhớ; cache có thể đẩy những hot entries ra vì nhiều key lạnh không hết hạn.

TTL có thể giúp giới hạn vòng đời, nhưng vẫn cần:

- TTL phù hợp với business freshness.
- Giới hạn sức chứa, key cardinality và size payload.
- Invalidation khi write.
- Giới hạn loader để tránh TTL đồng loạt tạo stampede.
- Theo dõi `used_memory`, `evicted_keys`, hit/miss và origin QPS.

## 6. Cấu hình nhiều Redis cache region với `RedisCacheManager`

Ví dụ sau chủ ý dùng **serializer có kiểu cụ thể theo region**; các class domain `ProductView`, `CatalogSummary`, `PromotionRule` là DTO bất biến đã định nghĩa ở ứng dụng và có thể được Jackson đọc/ghi. Giả định dự án dùng phiên bản Spring Data Redis cung cấp các API minh họa.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class RedisCacheRegionsConfig {
    private static final String PREFIX = "commerce:prod:v3:";

    @Bean("redisCacheManager")
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory factory,
            ObjectMapper objectMapper) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .serializeKeysWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(new StringRedisSerializer()))
                .computePrefixWith(name -> PREFIX + name + "::");

        RedisCacheConfiguration products = defaults
            .entryTtl(Duration.ofMinutes(2))
            .serializeValuesWith(jsonPair(objectMapper, ProductView.class));

        RedisCacheConfiguration catalog = defaults
            .entryTtl(Duration.ofMinutes(30))
            .serializeValuesWith(jsonPair(objectMapper, CatalogSummary.class));

        RedisCacheConfiguration promotions = defaults
            .entryTtl(Duration.ofSeconds(30))
            .serializeValuesWith(jsonPair(objectMapper, PromotionRule.class));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults.entryTtl(Duration.ofMinutes(5)))
            .withInitialCacheConfigurations(Map.of(
                "productViewV3", products,
                "catalogSummaryV2", catalog,
                "promotionRuleV4", promotions))
            .disableCreateOnMissingCache()
            .build();
    }

    private static <T>
    RedisSerializationContext.SerializationPair<T> jsonPair(
            ObjectMapper objectMapper, Class<T> type) {
        Jackson2JsonRedisSerializer<T> serializer =
            new Jackson2JsonRedisSerializer<>(
                objectMapper.copy(), type);
        return RedisSerializationContext.SerializationPair
            .fromSerializer(serializer);
    }
}
```

Đoạn cấu hình dùng `StringRedisSerializer` cho key, typed Jackson JSON cho từng loại value, prefix theo cache name, TTL khác nhau và không tự tạo region mới do lỗi đánh máy. Trong ứng dụng thực, namespace môi trường nên lấy từ **cấu hình deploy đã được xác thực** thay vì hard-code `prod` trong source.

**Chi tiết quan trọng của ví dụ:**

1. `cacheDefaults(...)` là chính sách cho những cache không có override; tuy nhiên `disableCreateOnMissingCache()` khiến tên cache mới không được tự tạo tùy ý. Như vậy, lỗi đánh máy trong `@Cacheable(cacheNames=...)` không âm thầm sinh một vùng với TTL/serializer khác dự định.
2. `withInitialCacheConfigurations(...)` ánh xạ từng **cache name** sang `RedisCacheConfiguration` tương ứng.
3. `entryTtl(Duration)` của từng vùng không làm các vùng khác đổi TTL.
4. `computePrefixWith` dùng tên vùng để tránh trộn key logic giữa `productViewV3` và `catalogSummaryV2`.
5. `serializeValuesWith` của từng vùng đảm bảo loader `ProductView` không bị deserialize bằng serializer `PromotionRule` nếu cấu hình/region đúng.
6. `disableCachingNullValues()` tránh lưu null như một hit thông thường; nếu muốn negative caching phải thiết kế riêng.
7. `ObjectMapper` phải được cấu hình để hỗ trợ các loại field thực tế (Java time, record, BigDecimal, enum, polymorphism có kiểm soát). Typed serializer không tự bảo đảm mọi DTO tương thích sau thay schema.

### 6.1. Vì sao chọn typed serializer ở ví dụ?

Một cache region trả một kiểu DTO ổn định thì typed JSON có thể dễ kiểm soát schema hơn so với serializer bật polymorphic typing toàn cục cho mọi kiểu Java.

Tuy nhiên, typed JSON **không phải một định dạng schema tự mô tả cho mọi trường hợp**:

- Cùng key region nhưng writer lưu `ProductViewV2` còn reader kỳ vọng `ProductViewV3` có thể không tương thích.
- Field Java time hoặc sealed types có thể cần module/config riêng.
- Các trường thay đổi tên, enum mới, field bắt buộc hoặc migration không có default có thể làm đọc cache lỗi.
- Không coi JSON là an toàn tuyệt đối chỉ vì “đọc được bằng mắt”; không dùng payload chưa được xác thực để tạo object thuộc lớp nguy hiểm.

Với các hệ Spring Data Redis mới hơn, class/API serializer có thể thay đổi hoặc được khuyến nghị nâng cấp; **giữ nguyên nguyên tắc typed/schema-bound, nhưng xác nhận API theo dependency thực tế của dự án**.

### 6.2. Ví dụ annotation trỏ đúng vùng

```java
@Service
public class CatalogReader {
    private final CatalogRepository repository;

    public CatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "catalogSummaryV2",
        key = "'home:' + #p0",
        unless = "#result == null"
    )
    public CatalogSummary homeCatalog(String localeTag) {
        return repository.loadHome(localeTag);
    }
}
```

Các type và repository giả định đã được định nghĩa trong domain. Cấu hình TTL 30 phút áp dụng cho `catalogSummaryV2` **dù annotation không chứa TTL**. Tương tự, method thuộc vùng `productViewV3` nhận 2 phút và serializer `ProductView`.

### 6.3. Tại sao hạn chế dynamic cache names?

Nếu code gõ nhầm `"productViewsV3"` thay vì `"productViewV3"`, một manager tạo cache động có thể cấp vùng dùng **default policy** thay vì policy riêng. Hậu quả có thể là:

- Serializer không đúng loại dữ liệu;
- TTL dài hơn mong muốn;
- Key namespace mới không có invalidation;
- Dashboard không theo dõi vùng mới;
- Tăng key cardinality và memory.

Giới hạn cache names có thể giúp lỗi này **fail fast**, nhưng chỉ nên bật khi ứng dụng thực sự biết trước các region cần có. Nếu kiến trúc yêu cầu tạo cache name động theo tenant, phải có cơ chế kiểm soát namespace, TTL, số vùng và cardinality chặt hơn.

## 7. Tiền tố khóa: không trùng nhau là điều kiện cần

Một Redis instance có thể được nhiều ứng dụng/môi trường dùng chung. Nếu hai ứng dụng cùng lưu:

```text
productView::SKU-42
```

thì có thể **đọc nhầm và ghi đè** dữ liệu dù mỗi app có `@Cacheable` đúng ở mức method. Một key namespace nên phản ánh những ranh giới cần tách:

```text
<application>:<environment>:<key-schema-version>:<cache-region>::<logical-key>

commerce:staging:v3:productViewV3::tenant-A:SKU-42
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

**Không nên chia sẻ Redis production/staging cho dữ liệu nhạy cảm chỉ nhờ một prefix**: còn cần network isolation, ACL, credential, policy vận hành và giới hạn blast radius. Prefix là điều kiện phân biệt tên, không phải một cơ chế phân quyền.

### 7.1. `computePrefixWith` và `prefixCacheNameWith`

Spring Data Redis hỗ trợ những cách đặt prefix khác nhau:

```java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .prefixCacheNameWith("commerce:prod:v3:");
```

Với pattern mặc định phổ biến, kết quả tương tự `commerce:prod:v3:<cacheName>::<key>`.

Khi muốn quy tắc hoàn toàn do mình định nghĩa:

```java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(cacheName ->
            "commerce:prod:v3:" + cacheName + "::");
```

**Không tự ghép thêm `cacheName::` trong cả hai lớp nếu điều đó tạo prefix kép ngoài ý muốn.** Viết test kiểm tra **byte key vật lý** của `RedisCache` đang dùng, nhất là sau khi đổi prefix function.

### 7.2. Tại sao không vội `disableKeyPrefix()`?

Nếu tắt prefix, hai vùng khác kiểu payload có cùng logical key `SKU-42` có thể đụng nhau trong Redis. Ngoài chuyện sai dữ liệu, thao tác `cache.clear()` của một vùng có thể ảnh hưởng phạm vi rộng hơn dự định tùy cấu hình writer/clear.

Chỉ bỏ prefix khi có một chiến lược định danh **thay thế, đã kiểm chứng và đủ phân vùng**. Với nhiều vùng và nhiều service, giữ cache name prefix thường là lựa chọn dễ kiểm soát.

### 7.3. Tiền tố Redis khác với nội dung `key` trong SpEL

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0")
public ProductView getView(String sku) { ... }
```

Trong ví dụ, `#p0` vẫn là key **logic**. Nếu config thêm prefix `commerce:prod:v3:productViewV3::`, không cần viết lại SpEL thành `"commerce:prod:v3:..." + #p0`, trừ khi đã thiết kế chủ đích như vậy. Lặp prefix có thể gây key không nhất quán giữa read/evict.

### 7.4. Không quên các chiều dữ liệu trong key

Prefix theo cache region **không tự thêm tenant/currency/locale**. Nếu `ProductView` phụ thuộc tenant và locale, `key = "#sku"` vẫn thiếu chiều dữ liệu dù prefix có `commerce:prod:v3:`.

Ví dụ logical key có thể do `KeyGenerator` sinh:

```text
tenant-A | SKU-42 | vi-VN | VND
```

Cần chuẩn hóa/encode tránh delimiter collision, dùng immutable key và kiểm soát quyền truy cập tenant. Prefix giúp phân vùng **region/environment/schema**, còn key logic phân vùng **đầu vào nghiệp vụ**.

## 8. Serializer của key và value có nhiệm vụ khác nhau

| Thành phần | Công việc | Lỗi thường gặp |
| --- | --- | --- |
| Key serializer | Chuyển logical key thành Redis key bytes | Không tìm lại key sau deploy; đụng vùng; key có ký tự khó debug |
| Value serializer | Chuyển DTO thành bytes rồi phục hồi object | Sai kiểu, thiếu field, lỗi JavaTime/record, nguy cơ deserialization |
| Cache prefix | Phân biệt region và namespace | App/môi trường/schema đè key nhau |
| DTO schema | Mô tả nội dung và tương thích khi nâng version | App mới không giải mã value của app cũ |

**Một code path phải dùng cùng contract key serializer ở cả get, put và evict.** Nếu ghi bằng `StringRedisSerializer` nhưng đọc bằng `JdkSerializationRedisSerializer`, cùng logical key `SKU-42` sẽ tạo **dãy bytes khác nhau** và cache miss, thậm chí tích lũy key không dọn được.

### 8.1. Dạng key thông thường nên đơn giản, ổn định

```java
.serializeKeysWith(
    RedisSerializationContext.SerializationPair
        .fromSerializer(new StringRedisSerializer()))
```

Việc trả `String` từ `KeyGenerator` giúp format dễ quan sát và tương thích giữa nhiều version ứng dụng. Không dùng `Object.toString()` của DTO bất kỳ làm một serialization contract vì kết quả có thể thay đổi theo class/version hoặc chứa dữ liệu riêng tư.

### 8.2. Vì sao giá trị cần chính sách rõ hơn key?

Một value `ProductView` có thể chứa `BigDecimal`, `Instant`, `List<Tier>`, enum, nullable fields và nested DTO. Serializer phải hiểu **đúng graph dữ liệu**. Không nên dùng `Map<String, Object>` không schema cho mọi vùng rồi phụ thuộc runtime cast ở service, đặc biệt khi nhiều pod/version cùng chia sẻ Redis.

### 8.3. JSON hay JDK serialization?

| Cách | Ưu điểm | Nhược điểm/chú ý |
| --- | --- | --- |
| JDK native serialization | Có thể làm việc với object Java `Serializable` | Ràng buộc class/schema, bytes khó kiểm tra, rủi ro an ninh với dữ liệu không tin cậy, khó liên thông |
| Typed JSON | Dễ quan sát, schema DTO cụ thể, dễ liên thông | Cần Jackson modules, versioning, cấu hình kiểu, chi phí parse |
| Generic/polymorphic JSON | Hỗ trợ nhiều kiểu trong một cache region | Có metadata kiểu, policy type allowlist và nguy cơ deserialization khi mở rộng quá mức |
| Protobuf/Avro/CBOR hoặc codec chuyên dụng | Kích thước/hiệu năng/schema tùy thiết kế | Thêm schema registry/tooling, cần quản lý migration |

**Không có serializer “nhanh nhất và an toàn nhất” cho mọi workload.** Quyết định phải dựa vào DTO schema, phiên bản ứng dụng, khả năng truy cập Redis, yêu cầu quan sát, độ dài payload và benchmark với dữ liệu thật.

## 9. Typed JSON theo vùng cache: lợi ích và ranh giới

Ví dụ vùng `productViewV3` luôn cache `ProductView`, nên typed JSON có thể cấu hình rõ:

```java
Jackson2JsonRedisSerializer<ProductView> productJson =
    new Jackson2JsonRedisSerializer<>(
        objectMapper.copy(), ProductView.class);

RedisCacheConfiguration productCache =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(productJson));
```

**Điểm mạnh:** khi đọc, serializer biết kiểu gốc cần giải mã. Bạn có thể viết integration test riêng cho `ProductView` và fail fast khi cấu trúc dữ liệu không phù hợp.

**Giới hạn:**

- Không mặc nhiên tương thích mọi phiên bản `ProductView`.
- Nếu cùng region có nhiều kiểu con, cần chiến lược polymorphism có **allowlist**/schema rõ.
- Nếu DTO là record chứa `Instant`, object mapper cần cấu hình Java Time đúng.
- Nếu `ProductView` chứa mutable collection, JSON deserialize tạo object Java có thể **vẫn mutable**; nếu đẩy tiếp vào Caffeine L1, phải có immutable snapshot/defensive copy.
- JSON có thể chứa thông tin nhạy cảm ở dạng dễ đọc; bảo vệ Redis qua ACL/TLS/network isolation, logging và quyền vận hành.

### 9.1. ObjectMapper không được tùy tiện bật default typing

Kích hoạt polymorphic default typing trên toàn bộ ObjectMapper để “đọc được mọi class” có thể mở rộng bề mặt khai thác deserialization nếu attacker điều khiển bytes Redis. Chỉ cho phép các kiểu hợp lệ theo schema/allowlist và dùng codec theo domain; **không bật permissive typing để chữa lỗi format khi deploy**.

### 9.2. Một cache name nên có contract value riêng

Không đưa `ProductView` hôm nay và `byte[]` hoặc `Map<String,Object>` ngày mai vào cùng `productViewV3` mà không version hóa dữ liệu. Cùng key bytes nhưng serializer mới kỳ vọng type khác có thể gây runtime deserialize failure trên mọi hit — thậm chí dữ liệu cũ vẫn giữ TTL dài.

Khi đổi kiểu lớn, tạo namespace/version mới, chọn rollout và dọn TTL vùng cũ có kế hoạch.

## 10. Caffeine: cấu hình expiration và kích thước theo từng cache

Spring Cache abstraction không ép mọi provider có cùng ý nghĩa TTL. Caffeine cho phép cấu hình `expireAfterWrite`, `expireAfterAccess`, `maximumSize`/`maximumWeight` cho một cache native.

Ví dụ dùng `CaffeineCacheManager.registerCustomCache` để đăng ký hai vùng với chính sách khác nhau:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineRegionsConfig {
    @Bean("caffeineCacheManager")
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager();
        manager.setAllowNullValues(false);

        // Khai báo tập vùng đã biết; tránh tạo cache name tùy ý.
        manager.setCacheNames(List.of(
            "productViewV3", "catalogSummaryV2"));

        manager.registerCustomCache(
            "productViewV3",
            Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build());

        manager.registerCustomCache(
            "catalogSummaryV2",
            Caffeine.newBuilder()
                .maximumSize(200)
                .expireAfterWrite(Duration.ofMinutes(10))
                .recordStats()
                .build());

        return manager;
    }
}
```

Các TTL ngắn ở L1 được chọn làm **ví dụ**; không có quy tắc “L1 luôn phải ngắn hơn L2” áp dụng cho mọi kiến trúc. Chúng phụ thuộc cơ chế invalidation, sức chứa JVM, khả năng chấp nhận stale và tải nguồn.

**Caffeine khác Redis ở ba điểm quan trọng:**

1. Caffeine có thể giữ Java object **theo tham chiếu**; không có bước serialize/deserialize mặc định cho value như Redis.
2. Caffeine thường quản lý expiration theo thời gian/maintenance **trong một JVM**, còn Redis key expiration được Redis server điều khiển.
3. Một cache Caffeine ở pod A độc lập với pod B; xóa Redis key không tự xóa L1 ở mọi JVM.

### 10.1. `expireAfterAccess` không phải Redis TTL mặc định

`expireAfterAccess(5 phút)` của Caffeine có thể kéo dài thời gian sống của một entry được đọc nhiều, trong khi Redis `entryTtl(5 phút)` thông thường là thời gian hết hạn từ **lần ghi/cập nhật** và **GET đơn thuần không tự gia hạn TTL**.

Nếu muốn time-to-idle ở Redis, cần cơ chế read-path tác động expiration (ví dụ các phiên bản Spring Data Redis hỗ trợ TTI qua lệnh Redis thích hợp), thay vì giả định bật một TTL là cả hai provider có cùng policy.

## 11. Chọn cache manager khi có cả Redis và Caffeine

Một ứng dụng có thể khai báo hai bean `CacheManager`. Khi đó cần xác định **region nào do manager nào phục vụ**; không nên dựa vào sự lựa chọn bean mặc định khi cấu hình có thể thay đổi.

Ví dụ chỉ định rõ:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1"
)
public ProductView product(String tenant, String sku) {
    return productRepository.load(tenant, sku);
}

@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "catalogSummaryV2",
    key = "#p0"
)
public CatalogSummary catalog(String localeTag) {
    return catalogRepository.load(localeTag);
}
```

Ví dụ này chỉ định **một manager cho mỗi method**, **không** tạo cơ chế “đọc L1 Caffeine rồi tự chuyển sang L2 Redis” chỉ bằng việc hai manager cùng tồn tại.

### 11.1. `CompositeCacheManager` không mặc nhiên là cache hai tầng

`CompositeCacheManager` thường chọn một `Cache` từ danh sách manager theo thứ tự/region được tìm thấy. Nó **không tự thực hiện**:

```text
GET Caffeine L1 -> MISS -> GET Redis L2 -> MISS -> DB
và đồng thời điền lại L1/L2, xử lý invalidation giữa pod.
```

Muốn cache hai tầng, cần một cache adapter có hợp đồng read-through/fill/invalidation rõ, hoặc code service điều phối cụ thể; phải kiểm soát consistency, single-flight, TTL từng tầng và serialization.

### 11.2. Không để hai manager cùng tự tạo vùng động ngoài ý muốn

Nếu cả Redis và Caffeine manager đều tự tạo cache name tùy ý, một composite manager có thể luôn tìm thấy vùng ngay ở manager đầu tiên; ứng dụng tưởng đang dùng Redis TTL 2 phút nhưng thực tế bị route vào Caffeine mặc định. Nên khai báo region tường minh, chọn manager có chủ đích và test backend thực sự được gọi.

## 12. Null caching, giá trị không tồn tại và TTL âm

Không tìm thấy một sản phẩm có thể mang hai ý nghĩa khác nhau:

1. Nguồn **xác nhận không có bản ghi**.
2. Nguồn **không trả được kết quả** do timeout, lỗi kết nối hoặc vượt giới hạn tải.

Nếu cả hai được biến thành `null` rồi đưa vào cache, một lỗi nguồn tạm thời có thể trở thành “không tìm thấy” được phục vụ hàng phút. Do đó, cấu hình null caching phải gắn với **ngữ nghĩa domain**.

### 12.1. Không lưu null theo mặc định khi không có chính sách âm

```java
RedisCacheConfiguration products =
    RedisCacheConfiguration.defaultCacheConfig()
        .disableCachingNullValues()
        .entryTtl(Duration.ofMinutes(2));
```

Ở service:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#p0",
    unless = "#result == null"
)
public ProductView find(String sku) {
    return repository.findViewOrNull(sku);
}
```

Hai lớp chặn null ở ví dụ minh họa ý định **không cache kết quả vắng mặt**. Nếu repository trả null vì DB timeout thay vì ném lỗi phù hợp, đây vẫn là lỗi mô hình hóa: cache manager không thể suy đoán null nào là “not found thật”.

### 12.2. Negative cache có giá trị nhưng cần TTL riêng

Nếu request thường hỏi những SKU không tồn tại, không lưu kết quả âm sẽ khiến nguồn bị đọc lại nhiều lần. Có thể thiết kế một vùng riêng:

```text
cache region: missingProductV1
key: tenant + sku
value: MissingProductMarker (đã xác nhận vắng mặt)
TTL: 15–30 giây minh họa
```

**Quy tắc:** chỉ ghi marker sau khi nguồn có thẩm quyền xác nhận không có record. Khi record được tạo, invalidate key âm sau commit. TTL ngắn hơn giúp giảm độ trễ nhìn thấy record mới nhưng tăng miss/source load.

### 12.3. `Optional.empty()` không mặc nhiên là giải pháp portable

Spring Cache có thể xử lý `Optional` theo một quy tắc unwrap nhất định. Nhưng serializer, cache manager và cách xử lý giá trị vắng mặt ở Redis/Caffeine không phải cùng một API. Đừng coi `Optional.empty()` luôn được lưu/khôi phục thành một entry âm với TTL tùy ý. Viết integration test với cache provider thật, hoặc dùng **marker DTO có schema riêng** nếu muốn hợp đồng rõ.

### 12.4. Negative TTL không thay thế rate limit

Một attacker có thể tạo vô số SKU ngẫu nhiên:

```text
GET /products/unknown-001
GET /products/unknown-002
GET /products/unknown-003
...
```

Mỗi khóa khác nhau vẫn tạo miss dù có negative caching. Phải có validation, admission, quota, TTL và giới hạn cardinality; cache không thay thế bảo vệ nguồn.

## 13. Cách TTL Redis thay đổi sau ghi, đọc và restart

Giả sử entry được lưu tại thời điểm `t0` với TTL 120 giây:

```text
t0       Cache put(K, V41) → Redis lưu key với expiration
t0+30s   Cache get(K)      → vẫn còn ~90 giây (TTL kiểu expire-after-write)
t0+90s   Cache get(K)      → còn ~30 giây
t0+120s  Key hết hạn theo thời gian thực
t0+130s  Cache miss, loader có thể chạy lại
```

**Một GET thông thường của Redis không tự gia hạn TTL**. Khi `@CachePut` hoặc `Cache.put` ghi lại entry, policy per-region có thể đặt lại thời hạn từ lần ghi mới; khi đó giá trị cũ được thay và TTL bắt đầu lại.

### 13.1. Cách kiểm tra TTL trên Redis

Các lệnh sau minh họa khi kết nối đúng Redis instance và key:

```redis
TTL commerce:prod:v3:productViewV3::tenant-A:SKU-42
PTTL commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

Diễn giải giá trị:

| Kết quả | Ý nghĩa |
| --- | --- |
| Số nguyên không âm | Thời gian còn lại (giây với `TTL`, mili giây với `PTTL`) |
| `-1` | Key tồn tại **nhưng không có expiration** |
| `-2` | Key không tồn tại ở thời điểm kiểm tra |

Nếu một vùng được cấu hình `entryTtl(2 phút)` mà `TTL` trả `-1` sau một cache put đã xác minh, cần xem:

- Lệnh ghi có thật sự đi qua `RedisCacheManager` đó không?
- Có đoạn code `SET` thủ công ghi đè và xóa TTL?
- Cấu hình region có đúng cache name không?
- Một service khác có ghi key vật lý trùng mà không đặt expiration?
- Key được xem có đúng prefix/version/serializer không?

### 13.2. TTL không được reset khi Redis restart

Trong Redis, key có expiration được quản lý theo thời gian hết hạn. Sau downtime dài hơn TTL, dù persistence khôi phục được file, key đã hết hạn **không được coi như vừa bắt đầu TTL mới**. Điều này làm cache lạnh sau restore và có thể dồn tải xuống nguồn.

**Phục hồi file thành công chưa đồng nghĩa cache còn ấm**; định cỡ DB/API cho cold cache, dùng bounded warm-up và single-flight.

## 14. Time-to-idle (TTI) và cách không cấu hình nhầm

Trong Caffeine:

```java
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5))
    .maximumSize(1_000)
    .build();
```

Đây là policy **expire-after-access** trong JVM: entry được đọc có thể được giữ lại lâu hơn.

Trong Redis, `entryTtl(Duration.ofMinutes(5))` mặc định **không tạo TTI** chỉ vì tên gọi TTL giống nhau. Muốn gia hạn expiration mỗi lần đọc, cần đường đọc dùng lệnh hoặc capability phù hợp.

### 14.1. Redis GETEX và Spring Data Redis hỗ trợ TTI

Redis phiên bản hỗ trợ `GETEX` cho phép lấy giá trị và đổi TTL **trong cùng lệnh**:

```redis
GETEX commerce:prod:v3:productViewV3::tenant-A:SKU-42 EX 300
```

Một số phiên bản Spring Data Redis hỗ trợ cấu hình `RedisCacheConfiguration.enableTimeToIdle()`, giúp `RedisCache` dùng read-path cập nhật expiration tương ứng. **Phải xác minh phiên bản Spring Data Redis/Redis server đang chạy** và bảo đảm tất cả đường đọc tuân thủ policy; nếu nơi khác dùng `GET` thường, những đường đó không gia hạn TTL.

### 14.2. Vì sao TTI có thể sai với dữ liệu nhạy độ mới?

Nếu một giá trị bị đọc liên tục và mỗi lượt đọc làm gia hạn thêm 5 phút, nó có thể sống lâu dù nguồn đã thay đổi và invalidation bị lỡ. TTI giúp giữ **hot entries**, nhưng không đảm bảo freshness. Với giá/quyền, thường cần thêm **hard maximum age**, revision/generation hoặc invalidation đáng tin.

### 14.3. TTI làm read không còn “hoàn toàn chỉ đọc”

Khi dùng `GETEX`, một lệnh đọc cũng thay đổi metadata expiration. Điều này ảnh hưởng:

- Tải ghi/replication và một số mô hình replica read;
- Monitoring command types và chi phí Redis;
- Thời gian sống khi nhiều ứng dụng đọc cùng key nhưng không cùng chính sách;
- Khả năng tối ưu trên read replica (tùy topology và quyền write).

Không trộn các phương thức đọc `GET` và `GETEX` ngẫu nhiên rồi mong cùng ngữ nghĩa time-to-idle.

## 15. TTL thay đổi theo từng entry và jitter

Một TTL cố định theo region thường đủ và dễ kiểm chứng. Một số cache cần TTL phụ thuộc:

- Loại sản phẩm hoặc mức rủi ro của dữ liệu;
- Giá trị trả về: negative cache ngắn, positive cache dài;
- Thời điểm hard-expiry theo hợp đồng nguồn;
- Tránh nhiều khóa cùng hết hạn một lúc (*expiration herd*).

Các phiên bản Spring Data Redis cung cấp capability tính TTL động, ví dụ cấu hình dựa trên hàm tính TTL khi tạo entry, với API cụ thể phụ thuộc phiên bản. **Không coi `entryTtl(Duration)` cố định là một biểu thức đánh giá lại TTL trên mỗi request**.

### 15.1. Thêm jitter đúng cách

Một chính sách minh họa:

```text
TTL base = 120 giây
jitter   = ngẫu nhiên từ 0 đến 20 giây
TTL cho mỗi lần tạo entry = 120 + jitter giây
```

Jitter có thể giúp tránh 10.000 key được tạo cùng lúc hết hạn đồng loạt. Nhưng:

- Nếu **hard freshness limit là 120 giây**, thêm jitter dương làm vượt giới hạn; cần jitter âm trong khoảng có kiểm soát hoặc cách phân tán vẫn giữ hard max.
- TTL random theo mỗi read gây ra hành vi khó dự đoán nếu mục tiêu là expire-after-write.
- Jitter theo key/hash ổn định có thể dễ test hơn random tuyệt đối, nhưng vẫn cần chọn phân bố phù hợp.
- Nếu key schema/version bị đổi đồng loạt, dù TTL có jitter, nhiều key mới vẫn bị miss và nguồn cần quota.

### 15.2. Không sửa TTL bằng hai lệnh rời rạc nếu cần atomicity

Đừng biến annotation cache thành:

```text
SET key value
EXPIRE key 120
```

rồi giả định không có failure giữa hai lệnh. RedisCache thường sử dụng cách ghi có TTL theo chính sách provider; với code Redis thủ công, ưu tiên thao tác nguyên tử phù hợp như `SET key value EX 120` khi semantic cho phép.

## 16. Serializer và schema evolution qua rolling deploy

Đây là một trong những rủi ro lớn nhất khi **nhiều phiên bản Spring Boot cùng dùng Redis**.

Giả sử ứng dụng A lưu:

```json
{
  "sku": "SKU-42",
  "priceVnd": 1590000,
  "revision": 41
}
```

Sau đó phiên bản B đổi DTO thành:

```json
{
  "sku": "SKU-42",
  "currency": "VND",
  "amount": "1590000",
  "dataRevision": 41
}
```

Nếu B cố deserialize key cũ bằng class mới mà không có migration/compatibility mapping, lỗi có thể xuất hiện **chỉ trên cache hit**. Kết quả:

```text
Lần GET cache cũ → deserialize exception
Service không chạy method loader vì lỗi xảy ra ở bước đọc cache
Request có thể 500 hoặc fallback tùy CacheErrorHandler
```

Đừng kỳ vọng TTL tự sửa lỗi ngay nếu TTL còn dài hoặc key không có expiration. Kế hoạch deploy phải xử lý schema.

### 16.1. Chiến lược phiên bản namespace

```text
Ứng dụng A:
  region = productViewV2
  prefix = commerce:prod:cache-schema-v2:

Ứng dụng B:
  region = productViewV3
  prefix = commerce:prod:cache-schema-v3:
```

Trong rolling deploy, hai ứng dụng có thể tồn tại song song mà không cố deserialize payload của nhau. Đổi lại:

- Cache B bắt đầu **lạnh**, miss tăng.
- Key V2 tiếp tục chiếm RAM cho tới khi TTL/cleanup.
- DB/API phải đủ năng lực nạp hai thế hệ trong thời gian chuyển tiếp.
- Invalidation từ writer có thể cần phủ cả V2 và V3 khi cả hai còn phục vụ user.

**Version prefix giải quyết tương thích biểu diễn, không tự giải quyết freshness.** Một V3 cache có thể vẫn chứa revision 41 khi database đã tới 42.

### 16.2. Chiến lược đọc tương thích

Nếu không muốn đổi toàn bộ namespace, có thể dùng serializer đọc được **cả định dạng cũ lẫn mới** với quy tắc migration, nhưng điều này đòi hỏi:

1. Schema identification rõ (field version, header hoặc định dạng được nhận diện an toàn).
2. Mapping từ cũ sang mới được kiểm thử, không làm mất ý nghĩa nghiệp vụ.
3. Writer quyết định định dạng chuẩn khi publish.
4. Test song song hai bản ứng dụng, kể cả downgrade/rollback.
5. Cách dọn key đã migrate tránh keyspace phình.

Chọn cách này khi cần thực sự giảm cold-start, không chỉ vì muốn tránh đổi tên cache; complexity có thể cao hơn dùng versioned region.

### 16.3. Chuẩn hóa ObjectMapper

Ví dụ DTO record:

```java
import java.math.BigDecimal;
import java.time.Instant;

record ProductView(
    String sku,
    BigDecimal priceVnd,
    long dataRevision,
    Instant updatedAt
) {}
```

Nếu serializer Jackson chưa hỗ trợ `Instant`, việc cache/deserialize có thể lỗi. Với Spring Boot, có thể dùng một `ObjectMapper` đã được cấu hình Jackson Java Time module và tạo bản copy cho serializer riêng vùng để **không làm thay đổi global ObjectMapper ngoài ý muốn**. Test bắt buộc phải đi qua **RedisCache** thực, không chỉ gọi `objectMapper.writeValueAsString(...)` rồi cho rằng cache đã tương thích.

## 17. Cache clear: key prefix ảnh hưởng phạm vi xóa

Ví dụ:

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    allEntries = true
)
public void clearProductViewRegion() { }
```

`allEntries = true` nghĩa là clear toàn **cache region**, không phải chỉ một SKU. Với Redis, provider phải tìm/xóa những key thuộc prefix của region. Nếu cấu hình prefix sai hoặc bị tắt, phạm vi ảnh hưởng có thể rộng và khó kiểm soát.

**Không được coi xóa region là O(1) trong Redis cho mọi implementation.** Việc tìm nhiều key và xóa có thể cần quét keyspace hoặc thực hiện theo batch, gây chi phí CPU/IO/network và làm cache lạnh hàng loạt.

### 17.1. `KEYS` và `SCAN` trong quy trình clear

Một số cách clear RedisCache sử dụng pattern matching qua `KEYS`; với keyspace lớn, `KEYS` có thể gây ảnh hưởng vì xử lý tìm khóa đồng loạt. Một số phiên bản Spring Data Redis cho phép cấu hình writer dùng `SCAN` theo batch để giảm tác động của từng đợt:

```java
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;

RedisCacheWriter writer = RedisCacheWriter.nonLockingRedisCacheWriter(
    connectionFactory,
    BatchStrategies.scan(1_000)
);

RedisCacheManager manager = RedisCacheManager.builder(writer)
    .cacheDefaults(redisCacheDefaults)
    .build();
```

`connectionFactory` và `redisCacheDefaults` là các bean/biến giả định. Hỗ trợ/hiệu quả `SCAN` phụ thuộc driver (Lettuce/Jedis), topology (standalone/Cluster) và phiên bản thư viện; kiểm tra đúng hệ thống trước khi dùng. `SCAN` có thể trả nhiều batch và **không phải một snapshot khóa nguyên tử**: các client khác có thể tiếp tục tạo/xóa key trong lúc quét.

### 17.2. Non-locking cache writer và race khi clear

Một số thao tác cache writer không khóa có thể gồm nhiều lệnh Redis. Khi `Cache.clear()` đang quét/xóa, loader khác vẫn có thể nạp key mới vào vùng đó:

```text
T1: bắt đầu quét key cũ của productViewV3
T2: loader mới PUT key K
T1: quét/xóa theo batch, có thể xóa K hoặc bỏ sót K tùy timing
```

**Clear không tự là một barrier ngăn mọi stale fill.** Nếu cần loại bỏ toàn bộ thế hệ cache trước khi phục vụ traffic mới, cân nhắc:

- Versioned region/prefix mới thay vì clear toàn keyspace nóng.
- Generation marker kiểm tra tại lúc publish.
- Read/write fencing theo revision nguồn.
- Chuyển traffic có kiểm soát giữa các thế hệ.

Với cache phân tán nhiều pod, clear Redis L2 cũng không tự xóa mọi Caffeine L1 nếu không có invalidation/generation phù hợp.

### 17.3. Xóa một entry khác xóa toàn vùng

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#tenantId + ':' + #sku"
)
public void invalidateProduct(String tenantId, String sku) { }
```

Ví dụ này chỉ xóa **một logical key** do SpEL sinh. Nếu một product có nhiều locale/currency, phải xác định tập key cần invalidation hoặc thiết kế key/value để tránh phải xóa vô số variants. Không nhầm `allEntries` với “mọi bản dịch của đúng SKU này”.

## 18. Cache update và transaction database: độc lập với TTL/prefix

Giả sử service ghi DB rồi cập nhật Redis:

```text
T1  UPDATE products SET price=1690000, revision=42
T2  Spring @CachePut/Cache.evict thực hiện side effect cache
T3  DB COMMIT (hoặc rollback)
```

Nếu cache bị cập nhật **trước khi transaction thật sự commit** và sau đó DB rollback, Redis có thể chứa giá trị không tồn tại ở nguồn. Nếu DB đã commit nhưng Redis lỗi, entry cũ có thể tồn tại cho tới TTL và phục vụ stale.

### 18.1. Không suy rằng cùng annotation là một distributed transaction

`@Transactional` ở tầng Spring không mặc nhiên tạo XA/two-phase commit giữa database và Redis/Caffeine. Có thể cấu hình transaction-aware cache manager nhằm **trì hoãn một số thao tác cache đến sau commit**, nhưng nó không biến việc DB commit rồi cache update thành một thao tác không thể mất hoặc rollback hai phía.

Để bảo vệ:

1. Xác định **thời điểm** invalidation sau DB commit theo transaction synchronization/after-commit listener.
2. Khi không được mất sự kiện invalidation, dùng **transactional outbox** và consumer idempotent.
3. Bảo vệ loader cũ bằng revision/generation fence ở điểm publish.
4. Đặt TTL như **biện pháp giới hạn stale cuối cùng**, không phải cơ chế đồng bộ duy nhất.

### 18.2. Serializer khác không sửa được vấn đề giao dịch

Chuyển từ JDK serialization sang JSON hoặc đổi `prefix` không giải quyết việc Redis được cập nhật trước commit DB. TTL ngắn chỉ giảm một số cửa sổ stale; nếu nghiệp vụ không chấp nhận đọc sai ngay sau write, cần cơ chế consistency phù hợp.

## 19. Redis Cluster và prefix: phân vùng không đồng nghĩa hash slot

Trong Redis Cluster, key được phân bổ theo hash slot. Một prefix như:

```text
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

giúp phân biệt namespace nhưng **không buộc các key cùng SKU nằm chung slot**. Nếu một Lua script hoặc transaction cần thao tác nhiều key nguyên tử, chúng phải tuân thủ giới hạn slot/node hỗ trợ, thường dùng hash tag:

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:revisionFloor
```

Các key có chung `{tenant-A:SKU-42}` thuộc cùng slot theo cơ chế hash tag. Nhưng **đừng dùng chung một hash tag như `{all-products}` cho hàng triệu key** chỉ để dễ chạy script, vì sẽ dồn tải lên một shard.

Khi kết hợp prefix do `RedisCache` tự thêm và hash tag do `KeyGenerator` tạo, phải kiểm thử **key bytes thực tế**. Một prefix chứa hash tag không chủ đích có thể làm cả vùng cache dồn về một slot nếu thuật toán chọn tag sai.

### 19.1. Keys của cache và keys quản lý metadata

Nếu thêm Redis key để giữ revision floor, lock, generation hoặc TTL phụ, cần quy hoạch namespace/slot rõ:

```text
commerce:prod:v3:product:{tenant-A:SKU-42}:entry
commerce:prod:v3:product:{tenant-A:SKU-42}:floor
commerce:prod:v3:product:{tenant-A:SKU-42}:lock
```

Không assume `@Cacheable` mặc định biết tất cả các key phụ đó. Một Lua/CAS adapter cần tự quản lý hợp đồng và test concurrency; Spring Cache chỉ định region/key và đọc/ghi cache theo provider.

## 20. Bảo vệ namespace và serializer khỏi những lỗi bảo mật

Ba nguy cơ có thể xuất hiện dù TTL đúng:

**1. Đọc nhầm dữ liệu tenant.** Nếu key thiếu tenant hoặc quyền, một cache hit có thể trả dữ liệu của đối tượng khác. Prefix app/region không tự thay thế kiểm tra quyền.

**2. Deserialization của dữ liệu không tin cậy.** Nếu Redis dùng chung với thành phần không tin cậy hoặc bị lộ quyền ghi, một serializer Java tùy tiện hoặc polymorphic deserializer quá rộng có thể tạo rủi ro an toàn. Dùng typed DTO, validate schema, giới hạn quyền ghi, ACL/TLS và không bật default typing mở.

**3. Rò rỉ dữ liệu qua Redis key/log.** Key chứa raw email, access token hoặc query nhạy cảm có thể xuất hiện trong tracing, slowlog, admin tooling và metric. Dùng scope/ID có ý nghĩa và quy tắc bảo vệ dữ liệu phù hợp; hash không thay thế phân quyền.

| Lớp bảo vệ | Cần làm |
| --- | --- |
| Application | Authorize tenant/user trước cache access; không để caller tự chọn namespace trái phép |
| Cache key | Encode canonical, không chứa token/secrets, đủ chiều dữ liệu |
| Redis | ACL, TLS, private network, tách môi trường khi cần |
| Serializer | Schema/types cho phép rõ, tránh deserialization tùy ý |
| Logs/metrics | Không tag/ghi toàn bộ key, payload và PII |
| Invalidation | Tách scope clear theo region/environment; kiểm thử blast radius |

## 21. Đo hit rate, TTL, eviction và chi phí serializer theo vùng

Một dashboard cấp service chỉ hiển thị “Redis hit rate 95%” có thể che giấu:

- `productViewV3` hit 50%, gây 800 DB query/s;
- `catalogSummaryV2` hit 99,9%, áp đảo số request và làm dashboard tổng đẹp;
- `promotionRuleV4` có lỗi serializer khi deploy mới, nhưng không được đo riêng.

Đo theo **cache name / provider / service**, và so delta theo cửa sổ:

| Chỉ số gợi ý | Ý nghĩa |
| --- | --- |
| `cache_hits_total{cache=...}` / `cache_misses_total` | Tỷ lệ hit theo từng region |
| `cache_load_total` / `cache_load_errors_total` | Số loader thật và lỗi nguồn khi cache miss |
| `cache_deserialize_errors_total` | Reader không giải mã được value lưu |
| `cache_ttl_missing_total` | Key đáng lẽ có TTL nhưng xuất hiện `TTL=-1` trong kiểm tra mẫu |
| `cache_evictions_total` | Dung lượng/capacity policy gây loại bỏ entry |
| `cache_clear_total` | Số lần clear vùng, theo nguyên nhân được cấp phép |
| `cache_key_bytes` / `cache_value_bytes` | Kích thước key/value ảnh hưởng RAM và network |
| `redis_commands_duration_seconds` | Latency đường Redis, nhất là get/put/clear |
| `jvm_allocation_rate`, GC pause | Chi phí JSON encode/decode, DTO copy trên mỗi hit |
| `db_origin_qps` / source p95, p99 | Miss có đang đẩy tải lên nguồn? |
| `cache_revision_mismatch_total` | Hit nhưng không đáp ứng độ mới yêu cầu |

Các tên là **gợi ý thiết kế**, không phải tất cả đều có sẵn từ Spring Cache/Redis/Micrometer. Không tạo metric label theo từng SKU, user ID hoặc raw key: cardinality có thể rất cao.

### 21.1. TTL ảnh hưởng hiệu năng và dung lượng ra sao?

Giả sử 10.000 request/s tới một dữ liệu có 95% hit:

```text
Miss rate = 5% → 500 request miss/s
Giả sử mỗi miss = 1 DB load: ~500 DB loads/s

Nếu TTL dài hơn làm hit rate lên 99%:
Miss rate = 1% → ~100 DB loads/s
```

Đây là **mô hình giả định**; cache stampede, L1/L2, key distribution và loader coalescing có thể thay đổi số truy vấn DB thực. Chênh lệch hit rate có thể đáng kể, nhưng không được tăng TTL nếu làm vi phạm mức độ mới của dữ liệu.

### 21.2. Serializer có thể thay bottleneck mà không đổi hit rate

Hai vùng cùng hit 99% nhưng:

- Vùng A cache một DTO 1 KiB, JSON deserialize 0,1 ms;
- Vùng B cache object graph 500 KiB, deserialize 5 ms và cấp phát nhiều object.

Đây là số liệu **minh họa**, không phải benchmark. Dù cùng hit, chi phí CPU/GC/network khác nhau. Cần đo payload size, Micrometer timers và profiler/JMH phù hợp, không chỉ đo số GET Redis.

## 22. Runbook khi đổi cấu hình TTL/prefix/serializer

| Thay đổi | Rủi ro khi rollout | Kiểm soát |
| --- | --- | --- |
| TTL ngắn hơn | Miss tăng, nguồn bị tải đột ngột | Load test, ramp traffic, single-flight, quota |
| TTL dài hơn | Stale lâu hơn, key sống lâu | Invalidation/version, metric freshness |
| Prefix môi trường đổi | Cache cold, key cũ chiếm RAM | Version namespace, warm theo đợt, TTL cũ |
| Bỏ prefix | Collision giữa region/service | Tránh bỏ trừ khi có contract thay thế đã test |
| Đổi key serializer | App mới không tìm được key cũ, evict sai | Kiểm tra byte key, migration/version |
| Đổi value serializer | Deserialization exception hoặc sai DTO | Typed/schema/version, canary integration |
| Bật negative caching | Record vừa tạo không xuất hiện nhanh | TTL âm ngắn, invalidation sau create |
| Bật TTI | Hot key có thể sống quá lâu | Hard freshness/version, đo write-amplification |
| `allEntries=true` khi đang tải cao | Cold-cache stampede | Invalidate nhỏ hơn, generation/warm có quota |
| Thêm Caffeine L1 | Stale giữa các pod, RAM JVM | L1 invalidation, TTL, version guard |

### Một quy trình triển khai kiểm soát rủi ro

1. **Trước deploy:** chốt contract từng region, schema/version của value, prefix và TTL; xác minh trong integration test.
2. **Canary:** đưa một phần nhỏ traffic lên phiên bản mới; theo dõi deserialize errors, miss, DB QPS và p99.
3. **Rolling:** giữ namespace cũ/mới tách nhau khi schema khác; xử lý invalidation cho cả hai nếu cần.
4. **Warm-up:** tải hot set có quota, tránh preload toàn database khi chưa cần.
5. **Rollback:** đảm bảo app cũ không bị buộc đọc value mới không tương thích.
6. **Cleanup:** để TTL giải phóng phần lớn key cũ hoặc dùng quy trình xóa namespace có giới hạn và được kiểm chứng, không `FLUSHALL`.
7. **Sau deploy:** so sánh hit/miss, source load, value size, serializer errors và stale metrics với baseline.

**Không xem việc application startup thành công là xác nhận serializer tương thích.** Lỗi có thể chỉ xuất hiện ở lần cache hit đầu tiên trên key được tạo bởi bản trước.

## 23. Kiểm thử tích hợp theo vùng cache

Kiểm tra TTL, prefix và serializer bằng Redis dành riêng cho test, không kết nối production.

### 23.1. Test TTL và key vật lý trên Redis

Ví dụ JUnit 5 dùng Spring Boot Test, giả định bean `redisCacheManager` ở mục 6 đã được load, record `ProductView` có constructor như mục 16.3 và Redis test chứa đúng namespace minh họa:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
class RedisRegionIntegrationTest {
    @Autowired
    @Qualifier("redisCacheManager")
    CacheManager manager;

    @Autowired
    StringRedisTemplate redis;

    @Test
    void productRegionHasTtlPrefixAndTypedJson() {
        Cache cache = Objects.requireNonNull(
            manager.getCache("productViewV3"));

        String logicalKey = "test-tenant:SKU-42";
        String physicalKey =
            "commerce:prod:v3:productViewV3::" + logicalKey;
        ProductView value = new ProductView(
            "SKU-42",
            new BigDecimal("1590000"),
            41L,
            Instant.parse("2026-12-05T03:00:00Z"));

        try {
            cache.put(logicalKey, value);
            assertTrue(Boolean.TRUE.equals(redis.hasKey(physicalKey)));

            Long ttl = redis.getExpire(physicalKey, TimeUnit.SECONDS);
            assertNotNull(ttl);
            assertTrue(ttl > 0 && ttl <= 120);

            String rawJson = redis.opsForValue().get(physicalKey);
            assertNotNull(rawJson);
            assertTrue(rawJson.contains("SKU-42"));

            ProductView readBack =
                cache.get(logicalKey, ProductView.class);
            assertNotNull(readBack);
            assertEquals(value.sku(), readBack.sku());
            assertEquals(value.priceVnd(), readBack.priceVnd());
            assertEquals(value.dataRevision(),
                readBack.dataRevision());
            assertEquals(value.updatedAt(), readBack.updatedAt());
        } finally {
            cache.evict(logicalKey);
        }
    }
}
```

**Không trỏ integration test vào Redis production.** Cần instance/namespace test cô lập, credential đúng và dọn đúng key. Tiền tố `prod` ở code trên chỉ khớp cấu hình demo; trong dự án thật hãy dùng namespace test truyền bằng configuration.

Không so `ttl == 120`: thời gian đã trôi qua từ `put` tới `TTL`, cộng thêm làm tròn giây và network delay. Kiểm tra `0 < ttl <= 120` bớt flaky hơn. Đọc lại **qua Cache.get** chứng minh typed JSON có thể khôi phục DTO, không chỉ chứng minh string JSON chứa SKU.

### 23.2. Test TTL vùng `catalogSummaryV2`

Thêm method vào cùng test class, giả định đã có fixture `sampleCatalogSummary()`:

```java
@Test
void catalogRegionHasIndependentTtl() {
    Cache cache = Objects.requireNonNull(
        manager.getCache("catalogSummaryV2"));
    String key = "home:vi-VN";
    String physical =
        "commerce:prod:v3:catalogSummaryV2::" + key;

    CatalogSummary fixture = sampleCatalogSummary();
    try {
        cache.put(key, fixture);
        Long ttl = redis.getExpire(physical, TimeUnit.SECONDS);
        assertNotNull(ttl);
        assertTrue(ttl > 0 && ttl <= 1800);

        CatalogSummary readBack =
            cache.get(key, CatalogSummary.class);
        assertNotNull(readBack);
        assertEquals(fixture, readBack);
    } finally {
        cache.evict(key);
    }
}
```

`assertEquals(fixture, readBack)` giả định DTO có value equality; nếu không, so sánh các field thực. Kiểm tra thêm `manager.getCache("productViewsV3") == null` khi đã gọi `disableCreateOnMissingCache()`, để phát hiện sai tên region thay vì im lặng dùng default TTL/serializer.

### 23.3. Test null, value lỗi schema và invalidation

```text
Test A:
  @Cacheable có unless="#result == null";
  cache disableCachingNullValues.
  Source trả null -> không có Redis key mới.

Test B:
  Test ghi JSON sai schema vào Redis riêng,
  gọi Cache.get(key, ProductView.class).
  Xác minh error handling, không tạo dữ liệu giả hợp lệ.

Test C:
  App mới đọc value do app cũ ghi trong rolling deploy.
  Có migration tương thích hoặc tách namespace version.

Test D:
  Spring @CacheEvict gọi qua proxy xóa đúng physical key,
  không xóa key của region khác.
```

**Không biến mọi deserialize exception thành cache miss rồi gọi DB không giới hạn.** Một vùng có nhiều payload sai schema có thể đẩy hàng loạt request xuống nguồn và gây outage thứ cấp; thêm error metric, source quota và quyết định fail-safe theo business.

## 24. Kiểm thử Caffeine expiration bằng đồng hồ giả

Caffeine hỗ trợ ticker tùy biến, giúp test TTL mà không cần `Thread.sleep`:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

@Test
void productL1ExpiresAfterWrite() {
    AtomicLong clock = new AtomicLong();
    Cache<String, String> l1 = Caffeine.newBuilder()
        .ticker(clock::get)
        .expireAfterWrite(Duration.ofSeconds(45))
        .maximumSize(100)
        .build();

    l1.put("tenant-A:SKU-42", "revision-41");
    assertEquals("revision-41",
        l1.getIfPresent("tenant-A:SKU-42"));

    clock.addAndGet(TimeUnit.SECONDS.toNanos(46));
    assertNull(l1.getIfPresent("tenant-A:SKU-42"));
}
```

Đây là unit test **native Caffeine**, chưa chứng minh method `@Cacheable` đã qua Spring proxy. Muốn kiểm tra annotation, cần tạo Spring context và gọi bean đã được cache intercept.

### 24.1. Hai tầng TTL không có nghĩa hai tầng tự đồng bộ

```text
t0       L1 Caffeine + L2 Redis giữ revision 41
t0+45s   L1 expire; Redis L2 có thể vẫn hit 41
t0+120s  Redis L2 expire nếu không có ghi mới/TTI
```

Nếu database đã commit revision 42 ở `t0+10s` mà invalidation thất bại, **cả hai tầng có thể stale**. Phải có version/invalidation contract, không chỉ đặt L1 TTL ngắn hơn L2.

## 25. Ma trận kiểm thử sự cố khi đổi TTL, prefix và serializer

| Kịch bản | Điều cần xác minh |
| --- | --- |
| App A ghi JSON V2, app B đọc cùng prefix với V3 | B migrate đúng hoặc báo lỗi có kiểm soát, không trả object sai |
| App B đổi prefix/region lên V3 | B không đọc nhầm V2 và không xóa namespace V2 ngoài kế hoạch |
| Rollback B về A | A vẫn đọc được namespace hợp lệ của mình |
| Caffeine L1 giữ DTO mutable | Caller sửa object có làm dữ liệu request khác thay đổi không |
| Redis clear vùng lớn | Redis p99, DB miss spike và source quota có vượt ngưỡng không |
| TTI bật nhưng client khác dùng GET thường | TTL có tuân theo policy xuyên mọi đường đọc không |
| DB commit rồi Redis outage | Invalidation có được phát lại và loader cũ có bị fence không |
| 20 pod cùng đổi namespace | Có single-flight, rate/concurrency limit bảo vệ nguồn không |
| Negative caching | Bản ghi vừa tạo có xuất hiện đúng sau event/TTL không |
| Tenant A và B có cùng SKU | Không có collision hoặc rò dữ liệu giữa tenant |

### 25.1. Canary khi thay TTL

```text
Baseline:
  productView TTL = 5 phút
  hit rate = 98%
  DB origin = 100 query/s

Canary:
  productView TTL = 1 phút
  hit rate có thể giảm, DB QPS có thể tăng

Quyết định:
  nếu freshness yêu cầu TTL ngắn, giữ đúng yêu cầu;
  bổ sung invalidation, single-flight và source quota.
  Không tăng TTL chỉ để dashboard đẹp hơn.
```

Số liệu chỉ **minh họa**. Workload thực tế, phân phối hot keys, null cache, jitter, Caffeine L1 và Redis L2 có thể thay đổi đáng kể kết quả.

### 25.2. Prefix chứa hash tag Redis Cluster

```text
commerce:{all-products}:prod:productViewV3::SKU-1
commerce:{all-products}:prod:productViewV3::SKU-2
```

Những key này có thể cùng slot vì hash tag `{all-products}`. Một prefix đúng về namespace vẫn có thể **sai về phân tán tải**. Cần test phân bố slot và tránh dồn mọi sản phẩm vào một shard nóng.

## 26. Bảng quyết định policy theo loại dữ liệu

| Dữ liệu | TTL minh họa | Cache region | Serializer | Invalidation / lưu ý |
| --- | --- | --- | --- | --- |
| Danh mục công khai | 30 phút | `catalogSummaryV2` | Typed `CatalogSummary` JSON | Sau xuất bản; có thể warm-up |
| Thông tin sản phẩm | 2–5 phút | `productViewV3` | Typed `ProductView` JSON | Sau DB commit, data revision |
| Giá theo tenant | 30–120 giây | `priceViewV4` | Typed `PriceView` JSON | Key đủ tenant, currency, tier |
| Negative product lookup | 10–30 giây | `missingProductV1` | Marker typed | Confirmed absent; evict sau create |
| Kết quả search/filter | Tùy domain | `searchV2` | DTO/schema theo query | Canonicalize filter, page/sort |
| Authorization/permission | Rất ngắn hoặc không cache | Scope/version rõ | Typed DTO hạn chế | Revocation cần cơ chế mạnh hơn TTL |
| Caffeine L1 hot products | 30–60 giây | Region riêng JVM | Immutable Java object | RAM bound, invalidation/generation |

**Không sao chép TTL của bảng này vào production như tiêu chuẩn.** TTL phù hợp là kết quả của giới hạn stale, miss cost, measured source capacity, đặc tính truy cập và độ tin cậy của invalidation.

## 27. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “`@Cacheable` có TTL mặc định 5 phút.” | TTL do cache provider/region quyết định, không phải thuộc tính annotation tiêu chuẩn. |
| “Một RedisCacheManager chỉ đặt được một TTL.” | Có thể gán `RedisCacheConfiguration` khác nhau cho từng cache name. |
| “Prefix ứng dụng đủ để bảo vệ dữ liệu multi-tenant.” | Prefix không thay authorize, không tự đưa tenant vào logical key. |
| “SpEL `key` chính là key Redis đầy đủ.” | RedisCache có thể thêm prefix vùng rồi serialize key thành bytes. |
| “Redis GET tự gia hạn TTL.” | GET thường không đổi TTL; TTI cần read-path tương ứng như GETEX. |
| “TTL reset sau Redis restart.” | Expiration theo thời điểm hết hạn; downtime không tạo TTL mới. |
| “Typed JSON luôn tương thích qua refactor DTO.” | Schema/enum/field thay đổi có thể làm deserialize lỗi. |
| “JSON nào deserialize cũng an toàn.” | Polymorphism và dữ liệu không tin cậy cần kiểm soát loại/class. |
| “Caffeine và Redis có cùng object semantics.” | Caffeine thường giữ reference; Redis có bước serialize/deserialize. |
| “Hai CacheManager tạo sẵn là L1 + L2 hoạt động.” | Cần adapter read-through/fill/invalidation, không chỉ composite lookup. |
| “Tắt prefix chỉ tiết kiệm vài bytes.” | Có thể đụng key giữa vùng và mở rộng phạm vi clear. |
| “`allEntries=true` xóa mọi bản dịch của một SKU.” | Nó xóa **toàn cache region** được chọn. |
| “SCAN là snapshot atomic để clear.” | Keyspace có thể thay đổi trong quá trình quét. |
| “Null nghĩa là không có record.” | Timeout và lỗi nguồn phải khác confirmed absence. |
| “Đổi namespace là đủ chống stale.” | Cần invalidation, revision/generation fence và xử lý race. |
| “TTL giảm không ảnh hưởng database.” | TTL ngắn có thể tăng miss và origin QPS rất mạnh. |
| “Đổi key serializer không ảnh hưởng evict.” | Key bytes khác làm get/evict không trúng entry cũ. |
| “App startup được là JSON cũ chắc đọc được.” | Lỗi có thể chỉ xuất hiện khi gặp một cache hit. |

## 28. Bài tập tự kiểm tra

**Câu 1.** Ứng dụng có catalog, product price và permission. Vì sao dùng TTL 30 phút cho cả ba vùng có thể sai?

**Câu 2.** `@Cacheable(cacheNames="products", key="#p0")` có tự tạo Redis key vật lý bằng đúng `#p0`, không thêm gì không?

**Câu 3.** Có thể coi `RedisCacheConfiguration.defaultCacheConfig()` đã cấu hình sẵn TTL 2 phút cho mọi cache không? Tại sao cần kiểm tra bean `RedisCacheManager` thực tế?

**Câu 4.** Làm thế nào để `productViewV3` có TTL 2 phút và `catalogSummaryV2` có TTL 30 phút trong cùng một manager?

**Câu 5.** Đổi key serializer từ string sang JDK serializer, vì sao `@CacheEvict` có thể không xóa entry từng được ghi?

**Câu 6.** `StringRedisSerializer` làm nhiệm vụ gì? Nó có khiến giá trị `ProductView` bất biến và tương thích schema hay không?

**Câu 7.** Redis `TTL key` trả `-1` và `-2` tương ứng với những trạng thái nào?

**Câu 8.** Một hot key được đọc liên tục; expire-after-write và time-to-idle có thể cho vòng đời khác nhau thế nào?

**Câu 9.** Vì sao TTI không đủ để bảo vệ tính mới của dữ liệu giá hoặc quyền nếu invalidation bị lỡ?

**Câu 10.** Sau rolling deploy, ứng dụng mới cố đọc JSON cũ vào DTO đã đổi tên field. Hai chiến lược tương thích có thể dùng là gì?

**Câu 11.** Vì sao `CompositeCacheManager` không tự tạo đường đọc Caffeine L1 → Redis L2 → database?

**Câu 12.** Vì sao `@CacheEvict(allEntries=true)` trên Redis có thể khiến database query/s và Redis p99 tăng?

**Câu 13.** Redis timeout có nên bị lưu thành `MissingProductMarker` như một xác nhận không tồn tại không?

**Câu 14.** Prefix có hash tag chung `{all-products}` cho mọi sản phẩm trong Redis Cluster có rủi ro gì?

**Câu 15.** `@Transactional` cùng với `@CachePut` có tạo transaction nguyên tử giữa database và Redis không?

**Câu 16.** Sau khi giảm TTL product từ 5 phút còn 1 phút, dashboard cần theo dõi ít nhất những nhóm chỉ số nào?

**Câu 17.** Một lần `Cache.put` đặt TTL 2 phút nhưng bạn đọc `TTL=-1` trên key vật lý. Nêu ba nguyên nhân khả dĩ.

**Câu 18.** App A dùng RedisCache với typed JSON, app B dùng CaffeineCache cùng region. Kết quả `get` trả về có thể khác nhau thế nào về reference/object identity?

**Câu 19.** Khi viết integration test TTL, vì sao `assertEquals(120, ttlSeconds)` dễ flaky hơn kiểm tra khoảng?

**Câu 20.** Tại sao nên dùng namespace/schema version và canary khi thay một serializer trong Redis dùng chung cho nhiều pod?

### Đáp án gợi ý

1. Độ mới và chi phí miss khác nhau. TTL dài có thể làm permission stale, còn TTL ngắn làm catalog load không cần thiết.
2. **Không chắc.** `#p0` tạo logical key; RedisCache còn có thể thêm prefix và serializer.
3. **Không.** Mặc định của provider và config/version khác nhau; nhiều cấu hình Spring Data Redis không tự đặt TTL. Cần test bean được ứng dụng sử dụng.
4. Tạo `RedisCacheConfiguration` riêng với `entryTtl(...)` cho từng region và đăng ký bằng `withInitialCacheConfigurations(...)`.
5. Key đã ghi là một dãy byte khác key được tạo khi evict sau đổi serializer; entry cũ có thể không tìm thấy.
6. Chuyển **key** thành bytes dạng string; không kiểm soát bất biến/value schema của DTO.
7. `-1`: key tồn tại nhưng không có expiration. `-2`: không có key.
8. Expire-after-write có thể hết hạn dù nhiều hit; TTI được gia hạn khi có access qua đường hỗ trợ.
9. Hot entry có thể được gia hạn mãi dù database đã thay đổi; cần hard freshness, invalidation hoặc version.
10. Versioned region/prefix mới hoặc migration/serializer đọc được cả schema cũ và mới, có test hai chiều khi rollout/rollback.
11. Composite chọn manager/cache theo region và thứ tự; không tự triển khai protocol multi-level fill/invalidation.
12. Clear có thể quét/xóa hàng loạt key và tạo nhiều cache miss đồng thời; nguồn có thể quá tải.
13. **Không.** Timeout không chứng minh record vắng mặt; cần lỗi/fallback có giới hạn.
14. Nhiều key vào một slot/shard, tạo hot shard và mất lợi ích phân tán.
15. **Không.** DB và Redis là hai hệ thống commit riêng; cần after-commit/outbox/version khi yêu cầu.
16. Hit/miss theo vùng, origin QPS/errors, Redis p99, API p95/p99, eviction, memory và stale/version mismatch.
17. Có thể writer ghi ngoài cache rồi mất TTL; chọn sai cache manager/config; xem nhầm physical key; hoặc cache name động nhận default policy.
18. Caffeine có thể trả **cùng object reference** nếu entry chưa thay; Redis thường deserialize value thành Java object mới trên đường đọc.
19. Network/processing time làm TTL giảm và Redis có độ phân giải giây; kiểm tra `0 < ttl <= 120` phản ánh policy hơn.
20. Nhiều app version có thể cùng đọc key; namespace tách định dạng, canary giúp phát hiện lỗi deserialize/hit-rate/origin load trước rollout rộng.

## 29. Checklist trước production

- [ ] Mỗi region có **TTL, key prefix, serializer, null policy và giới hạn dung lượng** được tài liệu hóa.
- [ ] TTL được chọn theo freshness budget và đo source capacity, không sao chép giá trị ví dụ.
- [ ] Annotation chọn đúng cache name/manager; có test phát hiện tên region sai.
- [ ] Prefix có app/environment/schema version phù hợp nhưng không thay thế bảo mật hoặc tenant authorization.
- [ ] Logical key đủ tenant/locale/currency/scope quyền khi value phụ thuộc các chiều này.
- [ ] Key serializer và value serializer được cấu hình riêng, dùng chung contract ở read/put/evict.
- [ ] Value schema/types rõ, Jackson modules cần thiết được kiểm chứng; không bật unrestricted polymorphic typing.
- [ ] Có test deserialize dữ liệu từ phiên bản ứng dụng trước, gồm rolling và rollback.
- [ ] Đổi namespace có kế hoạch warm-up và dọn key cũ bằng TTL/cleanup an toàn.
- [ ] Null và negative cache chỉ phản ánh confirmed absence, có TTL/invalidation riêng.
- [ ] Redis TTL, Redis TTI và Caffeine expire-after-access không bị đánh đồng.
- [ ] Có integration test Redis thật về physical prefix, `TTL/PTTL`, JSON payload và readback.
- [ ] Có test Caffeine expiration với ticker giả, không phụ thuộc `Thread.sleep`.
- [ ] Có policy lỗi deserialize/cache outage và quota cho fallback tới nguồn.
- [ ] `allEntries=true` và clear region được kiểm soát; không clear rộng gây database stampede.
- [ ] Redis Cluster hash tag/prefix không gây dồn mọi key vào một slot.
- [ ] Nếu có L1 Caffeine + L2 Redis, có cache adapter/invalidation/version phù hợp; không chỉ ghép hai CacheManager.
- [ ] Invalidation sau DB commit có outbox/replay/fencing nếu cần bảo đảm.
- [ ] Dashboard theo region có hit/miss, origin QPS, p95/p99, TTL anomalies, serializer error, eviction và memory.
- [ ] Có kế hoạch rollback nếu serializer/prefix mới làm cache lạnh hoặc gây lỗi đọc dữ liệu.

**Kết luận:** Trong **DATA_CACHING**, cấu hình Spring Cache theo từng vùng là cách cân bằng **độ mới, độ trễ, chi phí nguồn và dung lượng**. `RedisCacheManager` với `RedisCacheConfiguration` có thể cấp **TTL, key prefix và value serializer** riêng cho từng region; Caffeine cho phép quy định expiration và kích thước theo cache native trong JVM. Để triển khai đúng, phải phân biệt **logical key**, **key vật lý Redis** và **schema value**, xử lý null rõ nghĩa, version hóa namespace/serializer qua rolling deploy và không nhầm TTL với invalidation hay transaction database. Chỉ khi kiểm thử trên provider thật, theo dõi tải nguồn và có quy trình phục hồi khi cache lạnh/serializer lỗi, mỗi vùng cache mới thực sự giảm độ trễ mà không đánh đổi tính đúng đắn.
