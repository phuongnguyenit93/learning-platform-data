# TTL, tiền tố khóa và cấu hình RedisCacheManager

## 1. Chính sách cache gồm thời hạn, định danh và định dạng

Một ứng dụng thêm `@Cacheable("products")` rồi thấy dữ liệu xuất hiện trong Redis. Điều đó chưa trả lời ba câu hỏi quan trọng:

1. Entry được giữ bao lâu, và đọc có gia hạn thời gian sống không?
2. Hai môi trường hoặc hai phương thức có đang ghi vào cùng key không?
3. Ứng dụng có đọc được dữ liệu đã tồn tại sau khi đổi DTO hoặc serializer không?

`RedisCacheManager` tạo các cache của Spring Cache có Redis làm nơi lưu. `RedisCacheConfiguration` mô tả chính sách của một cache; `RedisCacheWriter` thực hiện đường đọc, ghi và dọn dữ liệu theo cấu hình. Cần nhìn các thành phần này như một hợp đồng dữ liệu và vận hành, không chỉ một bean để annotation hết báo lỗi.

Bài này dùng Java 17 và các API theo nhánh Spring Data Redis 3.5.x làm mốc cho ví dụ, với Jackson 2.x. Khi dự án dùng Spring Data/Boot thế hệ khác, chọn API và serializer tương thích với bộ dependency của dự án. Không lấy tên thuộc tính hoặc đoạn mã của một thế hệ rồi mặc định nó còn nguyên ở mọi phiên bản.

Sau bài này, người học có thể cấu hình TTL mặc định và theo cache, thiết kế prefix, chọn serializer, giới hạn tên cache, phân biệt TTL với TTI và kiểm tra chính sách trên Redis thực tế.

## 2. Luồng một lời gọi qua Spring Cache

```text
Lời gọi qua proxy Spring
    ↓
@Cacheable: chọn CacheManager → chọn cacheName → tạo logical key
    ↓
RedisCache: chuyển key thành String, ghép prefix, serialize key/value
    ↓
RedisCacheWriter → connection factory → driver → Redis
```

Khi cache hit, phương thức được cache có thể không chạy. Khi miss, phương thức chạy để tạo kết quả, sau đó kết quả được ghi theo chính sách cache nếu không bị điều kiện loại trừ.

`@Cacheable` không có một tham số TTL chuẩn để đặt trực tiếp cho từng annotation. TTL được giải quyết ở provider/configuration hoặc một chính sách TTL động phù hợp. Prefix cũng thuộc cách provider tạo key thực tế, không phải thuộc tính tự có của tên phương thức Java.

Annotation có tác dụng khi hạ tầng cache hoạt động và lời gọi đi qua đường interception tương ứng. Với proxy mode thông thường, gọi một phương thức cache từ chính bên trong cùng object không tự đi qua proxy. Các quy tắc tạo key và điều kiện cache được nêu trong [Spring Framework: caching annotations](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).

Một cache có tên `productById` trong ví dụ không phải một Hash Redis tên `productById` chứa mọi sản phẩm. Mỗi entry thường là một key Redis String riêng do prefix và logical key tạo thành. Tên cache giúp Spring xác định nhóm chính sách và namespace.

## 3. TTL trả lời “khi nào bằng chứng cache hết hiệu lực?”

TTL là thời gian sống của entry sau một lần ghi có đặt thời hạn. Với TTL 5 phút:

```text
12:00:00 ghi entry → deadline khoảng 12:05:00
12:02:00 đọc hit   → deadline không tự đổi trong chế độ TTL thông thường
12:04:00 ghi lại   → có thể cấp deadline mới khoảng 12:09:00 theo chính sách ghi
```

Tác động quan trọng:

- Một lần đọc hit thông thường không kéo dài TTL.
- Một lần ghi lại có thể làm mới thời hạn theo TTL cấu hình.
- Xóa entry, eviction hoặc lỗi dữ liệu có thể khiến cache miss trước khi TTL dự kiến hết.
- TTL không phải giới hạn tổng dung lượng Redis.

Đọc thời gian sống trong môi trường thử nghiệm:

```redis
TTL local:catalog:v1:productById::42
PTTL local:catalog:v1:productById::42
```

`TTL` trả giây, `PTTL` trả mili giây. `-1` nghĩa key đang tồn tại nhưng không có hạn sống; `-2` nghĩa key không tồn tại tại lần đọc đó. Một TTL dương là thời gian còn lại, không phải luôn bằng con số cấu hình vì thời gian đã trôi qua. Xem [lệnh TTL](https://redis.io/docs/latest/commands/ttl/).

### 3.1. Đừng dùng TTL để hứa hẹn nhất quán mạnh

TTL 5 phút không có nghĩa mọi reader chắc chắn nhìn thấy thay đổi database trong tối đa 5 phút ở mọi điều kiện. Cache fill có thể đọc từ replica chậm, dùng snapshot cũ hoặc kết thúc sau một khoảng xử lý dài rồi mới ghi cache.

Thời gian dữ liệu cũ còn được dùng phụ thuộc cả thời điểm lấy dữ liệu nguồn, thời điểm ghi, thứ tự cập nhật/invalidation và đường đọc. TTL là một giới hạn của entry đã ghi theo mô hình đó; yêu cầu thấy dữ liệu mới ngay cần một giao thức invalidation/version hoặc đọc nguồn authoritative phù hợp.

### 3.2. Không có TTL và TTL bằng 0 cần được hiểu theo API

Trong cấu hình Spring Data Redis 3.5.x, `Duration.ZERO` được dùng để biểu thị entry không tự hết hạn, không phải “bỏ qua cache” hoặc “xóa ngay”. TTL động trả thời lượng nhỏ hơn một mili giây cũng có thể đi vào hành vi persistent của writer. Không trả 0 khi ý định là từ chối cache một kết quả đã quá hạn. Quy tắc được mô tả trong [TtlFunction của RedisCacheWriter](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheWriter.java).

Muốn không cache một kết quả, dùng điều kiện/chính sách không ghi. Muốn xóa, dùng eviction. Giữ ba ý định “không ghi”, “ghi không hết hạn” và “xóa” tách biệt.

## 4. Prefix và logical key cùng tạo nên key thật

Một ví dụ:

```text
Namespace triển khai: local:catalog:v1:
Cache name:           productById
Dấu phân cách:        ::
Logical key:          42

Key Redis: local:catalog:v1:productById::42
```

Prefix giúp tránh đụng nhau giữa cache và hỗ trợ giới hạn phạm vi dọn dữ liệu. Mặc định provider có cơ chế prefix theo tên cache với dấu `::`; có thể thêm namespace hoặc tự tính prefix. Xem [CacheKeyPrefix](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/CacheKeyPrefix.java).

Một namespace thực tế thường chứa môi trường, dịch vụ và phiên bản hợp đồng, chẳng hạn:

```text
prod:catalog:v1:productById::42
staging:catalog:v1:productById::42
prod:pricing:v1:productById::42
```

Prefix không thay thế ACL, phân quyền tenant hoặc cô lập tài nguyên Redis. Một tài khoản Redis có quyền rộng vẫn có thể truy cập ngoài prefix. Hai môi trường cùng dùng một instance cũng vẫn chia sẻ bộ nhớ và năng lực xử lý dù key không trùng.

### 4.1. Giữ những tham số ảnh hưởng kết quả trong logical key

Nếu giá sản phẩm thay đổi theo tenant, tiền tệ hoặc locale, chỉ dùng `productId` có thể trả dữ liệu của ngữ cảnh khác. Key cần chứa đủ thông tin quyết định kết quả:

```text
productId=42, locale=vi-VN
productId=42, locale=en-US
```

Cần mã hóa/escape hoặc một key generator có quy tắc rõ; ghép các chuỗi tùy ý bằng `:` không tự bảo đảm không va chạm. Tránh dựa vào `toString()` của một object mutable làm hợp đồng key lâu dài.

Không tạo một cache name mới cho mọi user/query chỉ để chứa ngữ cảnh. Điều đó có thể tạo quá nhiều cache object và metric trong JVM. Thường giữ tập cache name hữu hạn, đặt định danh biến thiên trong logical key.

### 4.2. Cẩn thận với prefix trong Cluster

Một prefix như `{catalog}:productById::...` có hash tag giống nhau cho mọi sản phẩm, có thể tập trung chúng vào cùng slot. Không thêm dấu ngoặc nhọn chỉ vì muốn key trông có cấu trúc.

Nếu có yêu cầu thao tác nhiều key cùng slot, thiết kế hash tag theo ranh giới dữ liệu đó. Cache entry độc lập không nhất thiết cần một tag chung toàn cache.

## 5. Thiết kế ví dụ: hai cache cho cùng kiểu DTO

Giả sử ứng dụng có hai đường đọc cùng kiểu `ProductSummary`:

| Cache | TTL | Null | Mục đích minh họa |
| --- | --- | --- | --- |
| `productById` | 5 phút | Không ghi null | Tóm tắt sản phẩm ít thay đổi |
| `productBrief` | 30 giây | Không ghi null | Đường tóm tắt cần làm mới thường hơn |

Cả hai cache dùng cùng schema value và cùng prefix chính sách. Chúng có logical key khác nhau theo ID, nhưng cache name giúp chúng không ghi đè nhau.

Một DTO đơn giản, đặt trong file Java riêng của ứng dụng:

```java
public record ProductSummary(
    String productId,
    String displayName,
    long priceMinor,
    String currency,
    long revision
) {}
```

`priceMinor` là số nguyên đơn vị nhỏ nhất theo hợp đồng tiền tệ của ví dụ. Không đưa entity có lazy relation hoặc toàn bộ object graph ORM vào cache chỉ vì serializer có thể thử xử lý nó.

Các giá trị TTL trong bài là tham số minh họa. Cần chọn từ yêu cầu độ mới, chi phí nguồn, tần suất cập nhật, kích thước dữ liệu và tải miss thực tế.

## 6. Cấu hình RedisCacheManager tường minh

Ví dụ dùng Lettuce làm driver cho connection factory và chính sách dọn bằng scan. Bean `RedisConnectionFactory` được cấu hình ở hạ tầng ứng dụng; cấu hình này chỉ tạo cache manager, không tạo lại client cho từng request.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext.SerializationPair;
import org.springframework.data.redis.serializer.StringRedisSerializer;

import java.time.Duration;
import java.util.Map;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CatalogCacheConfiguration {

    @Bean("catalogCacheManager")
    RedisCacheManager catalogCacheManager(
            RedisConnectionFactory factory,
            @Value("${app.cache.namespace:local:catalog:v1}") String namespace) {

        if (!namespace.matches("[A-Za-z0-9:_-]+")) {
            throw new IllegalArgumentException("Invalid cache namespace");
        }

        Jackson2JsonRedisSerializer<ProductSummary> valueSerializer =
            new Jackson2JsonRedisSerializer<>(ProductSummary.class);

        RedisCacheConfiguration base = RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .disableCachingNullValues()
            .computePrefixWith(cacheName -> namespace + ":" + cacheName + "::")
            .serializeKeysWith(SerializationPair.fromSerializer(
                new StringRedisSerializer()
            ))
            .serializeValuesWith(SerializationPair.fromSerializer(
                valueSerializer
            ));

        Map<String, RedisCacheConfiguration> caches = Map.of(
            "productById", base,
            "productBrief", base.entryTtl(Duration.ofSeconds(30))
        );

        RedisCacheWriter writer = RedisCacheWriter.nonLockingRedisCacheWriter(
            factory, BatchStrategies.scan(1000)
        );

        return RedisCacheManager.builder(writer)
            .cacheDefaults(base)
            .withInitialCacheConfigurations(caches)
            .disableCreateOnMissingCache()
            .enableStatistics()
            .build();
    }
}
```

Những quyết định trong cấu hình:

- Đặt TTL, prefix và serializer vào một `base` dùng chung.
- Tạo cấu hình `productBrief` từ `base` rồi thay TTL, giữ các chính sách còn lại.
- Khai báo tên cache trước và tắt tạo cache không được khai báo.
- Chọn writer không khóa và scan theo lô cho thao tác dọn.
- Bật thống kê để có dữ liệu quan sát tại cache instance.

`RedisCacheConfiguration` là cấu hình bất biến theo API: lời gọi builder-like trả một cấu hình mới. Việc gọi `base.entryTtl(...)` không đổi biến `base` ở nơi khác. Chi tiết tùy chỉnh có thể đối chiếu trong [RedisCacheConfiguration 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheConfiguration.java).

Cấu hình này chuyên cho `ProductSummary`; không dùng cache mặc định đó để lưu tùy ý String, List hay DTO khác. Muốn nhiều kiểu, khai báo serializer/schema theo cache hoặc chọn một hợp đồng envelope phù hợp.

## 7. Vì sao cần giới hạn tên cache và kế thừa cấu hình đúng?

Mặc định một manager có thể cho tạo cache còn thiếu tại runtime. Nếu code viết nhầm `productsById` thay vì `productById`, manager có thể tạo một cache mới theo cấu hình mặc định thay vì phát hiện lỗi tên ngay theo kỳ vọng.

`disableCreateOnMissingCache()` làm manager không tạo cache chưa khai báo. Trong ví dụ, annotation trỏ tới tên sai sẽ không được đáp ứng bởi manager đó; cần sửa cấu hình/tên, không lặng lẽ tạo namespace khác. Các khả năng của builder được nêu trong [RedisCacheManager 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheManager.java).

Một lỗi cấu hình khác:

```java
Map.of("productBrief",
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(30))
);
```

Cấu hình riêng này không tự kế thừa prefix/serializer/null policy từ `cacheDefaults(base)` theo ý muốn. Nó là một cấu hình được xây từ default khác. Dùng `base.entryTtl(...)` nếu mục đích chỉ thay TTL.

Tên cache được khởi tạo trong manager cũng không có nghĩa Redis xuất hiện ngay một key trống cho cả cache. Không thấy dữ liệu trước lần ghi đầu tiên là bình thường.

## 8. Dùng cache manager đúng tại phương thức

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductCatalog catalog;

    public ProductQueryService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @Cacheable(
        cacheNames = "productById",
        cacheManager = "catalogCacheManager",
        key = "#root.args[0]",
        unless = "#result == null"
    )
    public ProductSummary findById(String productId) {
        return catalog.findSummary(productId);
    }

    @Cacheable(
        cacheNames = "productBrief",
        cacheManager = "catalogCacheManager",
        key = "#root.args[0]",
        unless = "#result == null"
    )
    public ProductSummary findBrief(String productId) {
        return catalog.findSummary(productId);
    }
}
```

`ProductCatalog` là dependency truy vấn nguồn của ứng dụng, trả `ProductSummary` hoặc null theo hợp đồng ví dụ. Hai phương thức phải được gọi qua bean/proxy tương ứng để cache interception hoạt động.

`#root.args[0]` chọn đối số đầu tiên mà không phụ thuộc tên tham số được giữ trong bytecode. Định danh phải không null và đã có quy tắc hợp lệ ở lớp nhận yêu cầu.

Với namespace mặc định trong ví dụ, `findById("42")` ghi key:

```text
local:catalog:v1:productById::42
```

Khi có nhiều manager, chỉ rõ manager/resolver để tránh vô tình dùng cache local hoặc một manager khác. `cacheManager` và `cacheResolver` có vai trò khác nhau; không cấu hình cả hai trên cùng operation rồi mong chúng được hợp nhất.

## 9. Null policy: không cache null khác tự bỏ qua null

`disableCachingNullValues()` đặt quy tắc cache không nhận null. Nó không thay annotation thành “nếu null thì tự bỏ qua mọi đường ghi”. Ví dụ dùng thêm `unless = "#result == null"` để kết quả null từ phương thức không được đưa vào cache.

Nếu gọi trực tiếp `cache.put(key, null)` với cache không hỗ trợ null, có thể nhận lỗi. Cần phân biệt:

- Không có cache entry.
- Entry biểu diễn một kết quả “không tìm thấy”.
- Lỗi Redis không đọc được kết quả.
- Lỗi deserialize/schema.

Khi muốn negative caching, thiết kế một kết quả có kiểu rõ, chẳng hạn `found=false`, với TTL ngắn thích hợp. Nó cần serializer đúng schema và quy tắc invalidation khi đối tượng mới được tạo. Không dùng null cho cả lỗi mạng, không tồn tại và quyền truy cập bị từ chối.

Cũng không thể bật lại null policy trên một cache mà bỏ qua cách value serializer biểu diễn placeholder. Một generic serializer và một serializer chỉ đọc DTO cụ thể không nhất thiết có cùng hợp đồng cho mọi kiểu value.

## 10. Serializer quyết định dữ liệu đọc được sau lần triển khai tiếp theo

Cấu hình ví dụ dùng key UTF-8 và JSON typed `ProductSummary`. Jackson serializer có constructor nhận class mục tiêu trong nhánh API đã chọn; xem [Jackson2JsonRedisSerializer 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.java).

Các lưu ý thực tế:

- Generic của `RedisTemplate` không điều khiển serializer của `RedisCacheManager` riêng.
- Đổi serializer cache không tự biến đổi byte đã tồn tại.
- Entity hoặc class nội bộ đổi package có thể làm một định dạng phụ thuộc class mất tương thích.
- Với JSON typed, thêm/bớt/đổi kiểu field vẫn cần quy tắc schema.
- Không bật chế độ cho payload chỉ định class tùy ý chỉ để đọc được nhiều loại dữ liệu.

Nếu đổi hợp đồng không tương thích, có thể dùng namespace `v2` và giữ cửa sổ rollout/rollback rõ. Đổi prefix làm cache mới chưa có dữ liệu, có thể tạo đợt miss lớn; cần tính năng lực database và kế hoạch làm ấm có giới hạn.

Key cũ không biến mất khi manager mới dùng prefix khác. Nếu key cũ có TTL, nó sẽ hết hạn theo deadline cũ; nếu không TTL, cần kế hoạch dọn đúng namespace và quyền sở hữu. Không dùng `FLUSHDB` như một bước migration cache thông thường khi database logic còn dữ liệu khác.

## 11. TTL mặc định và TTL động

Một cache có TTL cố định phù hợp khi mọi entry có cùng mức độ mới chấp nhận được. Từ Spring Data Redis 3.2, `RedisCacheWriter.TtlFunction` cho phép tính TTL theo logical key/value ở thời điểm writer cần chính sách.

Ví dụ phân tán thời điểm hết hạn trong khoảng 240–300 giây cho một cache chỉ dùng TTL, không bật TTI:

```java
import org.springframework.data.redis.cache.RedisCacheWriter;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

enum ProductJitterTtl implements RedisCacheWriter.TtlFunction {
    INSTANCE;

    @Override
    public Duration getTimeToLive(Object key, Object value) {
        long seconds = ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds);
    }
}

// Biến thể cấu hình; thay TTL cố định của cache được chọn.
RedisCacheConfiguration jittered = base.entryTtl(ProductJitterTtl.INSTANCE);
```

Ví dụ đặt trần 300 giây thay vì cộng ngẫu nhiên vượt 5 phút khi chính sách yêu cầu trần đó. Jitter giúp một lô entry không cùng hết hạn một thời điểm, nhưng không tự bảo đảm mỗi key chỉ có một request tái tạo.

TTL function phải nhanh, không gọi database/HTTP/Redis và không giữ trạng thái request không an toàn trong singleton. Tính tới `value` có thể thiếu trong một số đường đọc/load của provider; không viết hàm luôn ép kiểu value rồi cho rằng mọi lời gọi đều có DTO.

Nếu TTL dựa vào deadline nghiệp vụ mà deadline đã qua, không trả `Duration.ZERO` để biểu thị “không còn cache”. Chặn ghi bằng một chính sách phù hợp hoặc dùng adapter riêng. Nếu cần deadline tuyệt đối không được kéo dài, cần kiểm chứng toàn bộ đường ghi và gia hạn, thay vì chỉ trừ hai timestamp rồi đưa kết quả có thể bằng 0 vào function.

## 12. TTI: đọc có thể làm mới hạn sống

TTI là chính sách hết hạn theo khoảng nhàn rỗi. Spring Data Redis có thể tạo hành vi tương tự bằng cách đọc kèm gia hạn TTL:

```java
RedisCacheConfiguration idleBased = base
    .entryTtl(Duration.ofMinutes(5))
    .enableTimeToIdle();
```

Ví dụ:

```text
12:00 ghi → hết hạn dự kiến 12:05
12:04 đọc qua đường TTI → hết hạn dự kiến 12:09
12:08 đọc qua đường TTI → hết hạn dự kiến 12:13
```

Đường đọc này dùng `GETEX`, cần Redis từ 6.2 và quyền thực hiện lệnh tương ứng. `GETEX` đọc value đồng thời thay đổi hạn sống nên được Redis phân loại là lệnh ghi; không đối xử nó như một `GET` chỉ đọc khi cấu hình quyền hoặc replica routing. Xem [GETEX](https://redis.io/docs/latest/commands/getex/).

TTI không bảo đảm dữ liệu sẽ được tải lại sau mỗi 5 phút. Một entry luôn có người đọc có thể được gia hạn liên tục và vẫn chứa nội dung cũ nếu không có invalidation hoặc quy tắc độ mới khác.

Để hành vi nhàn rỗi nhất quán, các đường truy cập liên quan phải dùng cùng chính sách. Một `GET` trực tiếp qua StringRedisTemplate/CLI hoặc đường đọc khác không tự gia hạn; một lần ghi không TTL có thể làm thay đổi cả hợp đồng. Hướng dẫn TTL/TTI và giới hạn được trình bày trong [Spring Data Redis: Redis Cache](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-cache.html).

Với TTL function phụ thuộc value, đọc TTI có thể gọi tính TTL khi chưa có value. Cần hàm có hành vi hợp lệ cho đường đó; không trả 0 vô ý khiến key trở thành không hết hạn. Có thể đối chiếu đường `lookup` và tính TTL trong [RedisCache 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCache.java).

## 13. Cấu hình Spring Boot và cấu hình manager thủ công

Nếu dùng manager được Boot auto-configure, có các thuộc tính dành cho Redis cache, ví dụ theo bộ cấu hình tương ứng:

```yaml
spring:
  cache:
    type: redis
    cache-names:
      - productById
      - productBrief
    redis:
      time-to-live: 5m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "local:catalog:v1:"
```

Đây là một hướng cấu hình thay thế cho phần chung, không phải lời hứa rằng YAML trên tự áp vào mọi manager tự tạo. TTL mặc định của các thuộc tính này cũng chưa biểu diễn đầy đủ TTL 30 giây riêng cho `productBrief` trong ví dụ.

Với manager do Boot tạo, có thể dùng một builder customizer tương thích phiên bản để bổ sung cấu hình từng cache. Với manager tự khai báo như bài, hãy đặt chính sách trực tiếp vào bean hoặc một nguồn cấu hình được bean đọc rõ ràng.

Khi đã có bean `CacheManager` của ứng dụng, điều kiện auto-configuration có thể thay đổi. Chỉ sửa `spring.cache.redis.time-to-live` rồi không thấy TTL đổi có thể do manager thực tế không dùng cấu hình đó. Tài liệu [Spring Boot 3.5: Caching](https://docs.spring.io/spring-boot/3.5/reference/io/caching.html) mô tả auto-configuration và các cách tùy chỉnh.

Các thuộc tính kết nối `spring.data.redis.*` phục vụ kết nối, còn `spring.cache.redis.*` phục vụ chính sách cache. Đúng endpoint không chứng minh đúng TTL/prefix và đúng TTL không chứng minh ứng dụng đang dùng Redis provider.

## 14. Đổi cấu hình không tự sửa entry cũ

Giả sử đang chạy TTL 30 phút rồi deploy TTL 5 phút. Các entry đã tồn tại có thể tiếp tục giữ deadline trước đó cho tới khi bị ghi lại, gia hạn, xóa hoặc hết hạn theo cơ chế hiện hành.

Cần phân biệt:

| Thay đổi | Tác động thường cần xem xét |
| --- | --- |
| Đổi TTL cho các lần ghi mới | Entry mới/ghi lại dùng chính sách mới |
| Bật TTI | Đường đọc phù hợp có thể đặt lại hạn sống |
| Đổi prefix | Đọc/ghi chuyển sang namespace khác |
| Đổi value serializer | Reader mới có thể không giải mã được dữ liệu cũ |
| Đổi cache name | Có thể tạo cache/namespace khác hoặc báo thiếu cache |

Không tự quét toàn bộ và sửa TTL trong giờ cao điểm chỉ để làm mọi entry giống cấu hình mới. Nếu bắt buộc migration deadline, thiết kế theo lô, theo namespace, có giới hạn tải và giữ đúng ý nghĩa thời hạn.

Khi rollout nhiều instance cùng lúc, một số node có thể còn ghi TTL/prefix cũ. Chính sách phải tính giai đoạn cùng tồn tại, không coi deploy một instance là đã đổi toàn bộ dữ liệu.

## 15. Xóa một entry và dọn cả cache có chi phí khác nhau

Xóa một entry theo key biết trước thường rõ phạm vi hơn xóa mọi entry của cache. `@CacheEvict(allEntries=true)` yêu cầu provider tìm/dọn nhóm key tương ứng; prefix là ranh giới quan trọng để không đụng nhóm khác.

Writer trong ví dụ dùng `BatchStrategies.scan(1000)`. Con số là kích thước lô minh họa, không phải một trần tuyệt đối về thời gian hoặc số key của một lần scan. Cần kiểm tra hỗ trợ driver/topology; hướng dẫn 3.5 nêu khả năng scan của Lettuce và Jedis khác nhau theo chế độ triển khai.

Việc dọn bằng scan không tạo một snapshot hoặc một transaction xóa cả cache trong khi mọi writer khác dừng lại. Entry mới có thể xuất hiện trong lúc dọn. Writer không khóa giảm một số chi phí, nhưng không bảo đảm mọi operation nhiều bước hoặc load đồng thời đều nguyên tử; có thể xem cơ chế tại [DefaultRedisCacheWriter 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/DefaultRedisCacheWriter.java).

Không tắt prefix trên một keyspace dùng chung mà chưa đánh giá đường clear. Một pattern dọn quá rộng có thể tác động dữ liệu ngoài cache dự kiến. Locking writer cũng không tự thay thế distributed single-flight theo từng key hoặc một giao dịch giữa Redis và database.

## 16. Cập nhật database, transaction-aware và invalidation

Khi database là nguồn authoritative, cache nên phản ánh dữ liệu đã commit. `RedisCacheManager` có tùy chọn `transactionAware()` để phối hợp một số cache operation theo vòng đời transaction Spring.

Nó khác `RedisTemplate.setEnableTransactionSupport(true)`. Nó cũng không tạo commit nguyên tử chung cho database và Redis. Sau khi database commit, thao tác cache vẫn có thể lỗi hoặc tiến trình có thể chết trước khi thực hiện.

Đối với invalidation quan trọng, cần xác định yêu cầu rõ:

- Chấp nhận stale trong một khoảng có điều kiện rồi tái tạo.
- Ghi ý định invalidation/phát sự kiện bền bằng outbox hoặc cơ chế chuyển giao tương ứng.
- Dùng revision để phát hiện bản cache cũ hoặc ngăn ghi đè bằng kết quả fill muộn.
- Bảo vệ nguồn khi nhiều miss cùng xảy ra sau xóa/đổi prefix.

TTL không sửa ngay cache đang sai, còn transaction-aware không tự chống mọi race. Chọn chính sách theo yêu cầu độ mới, thay vì bật mọi tùy chọn rồi suy rằng cache đã nhất quán mạnh.

## 17. Bộ nhớ, hit rate và số liệu thực tế

TTL hữu hạn vẫn có thể dùng nhiều bộ nhớ nếu tốc độ tạo key mới cao. Với tốc độ ghi các key phân biệt `λ`, thời gian giữ trung bình `T` và kích thước trung bình `b`, một ước lượng dung lượng cần xét có dạng:

```text
số entry đang giữ ≈ λ × T
bộ nhớ dữ liệu tương ứng ≈ λ × T × b
```

Đây là mô hình sơ bộ khi tốc độ/phân bố ổn định; cần đo thêm overhead, buffer, retry, payload lớn và các key ngoài cache. TTL không giới hạn cardinality tức thời khi có burst lớn.

Những số đo nên theo dõi gồm hit/miss, lỗi đọc/ghi, latency, kích thước payload, số key/bộ nhớ theo namespace, eviction và tải tới database sau miss. Hit rate cao không chứng minh dữ liệu đúng; TTI hoặc TTL quá dài có thể tăng hit rate đồng thời tăng thời gian stale.

`enableStatistics()` cung cấp thống kê tại cache instance trong ứng dụng; không tự là tổng toàn cluster hoặc mọi JVM. Tổng hợp cần hiểu ranh giới đó và tránh dùng userId/key thật làm metric tag.

Khi Redis lỗi, không biến mọi exception thành miss mà không tính khả năng database chịu được tải fallback. Chính sách tiếp tục khi cache lỗi có thể phù hợp cho cache tái tạo, nhưng cần giới hạn tốc độ và thời gian chờ.

## 18. Thực hành xác minh chính sách bằng dữ liệu thật

Dùng môi trường thử nghiệm và TTL ngắn để quan sát nhanh; không thay đổi cấu hình sản xuất chỉ phục vụ bài tập.

1. Khởi động cấu hình manager và gọi phương thức qua bean Spring để tạo một entry.
2. Gọi lại cùng ID, xác nhận nguồn không bị gọi lại trong trường hợp hit.
3. Kiểm tra đúng key thực tế và TTL bằng CLI hoặc StringRedisTemplate.
4. Đọc lại trong chế độ TTL thông thường, xác nhận thời hạn giảm thay vì tự được đặt lại.
5. So sánh TTL hai cache với cùng logical ID.
6. Trả null từ nguồn, xác nhận `unless` ngăn ghi và không tạo lỗi put null ngoài dự kiến.
7. Viết nhầm tên cache trong bài thử để xác nhận chính sách không tạo cache chưa khai báo.
8. Đổi namespace trong một cấu hình thử khác, quan sát cache miss và key cũ vẫn còn theo deadline cũ.
9. Chuyển riêng một cache thử sang TTI trên server hỗ trợ, kiểm tra TTL sau một lần đọc qua cache và qua GET trực tiếp.
10. Thử reader với payload sai schema, xác nhận lỗi được phân loại thay vì che thành dữ liệu hợp lệ.

Ví dụ các lệnh kiểm tra, thay key theo namespace đang dùng:

```redis
TYPE local:catalog:v1:productById::42
GET local:catalog:v1:productById::42
PTTL local:catalog:v1:productById::42
```

Không dùng `GET` như bước xác nhận cuối rằng TTI gia hạn: GET trực tiếp không đi qua cache provider. Quan sát PTTL trước/sau đúng đường đọc muốn kiểm chứng.

Một test TTL nên dùng deadline chờ có giới hạn và polling phù hợp, tránh assertion bắt buộc TTL bằng chính xác một số mili giây. Mock cache manager chỉ chứng minh luồng gọi, không chứng minh key byte, serializer và lệnh hết hạn thực sự hoạt động.

## 19. Bảng chẩn đoán nhanh

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| TTL luôn `-1` | Cấu hình persistent/zero, manager khác hoặc đường ghi trực tiếp không TTL |
| TTL ngắn hơn cấu hình | Thời gian đã trôi, chính sách riêng cache hoặc writer khác |
| Đọc hit làm TTL tăng | TTI/GETEX hoặc đường đọc có gia hạn |
| Đổi property nhưng key cũ không đổi TTL | Entry cũ chưa được ghi lại; manager tự tạo có thể không dùng property |
| Cache name sai vẫn chạy | Runtime cache creation đang bật hoặc một manager khác được chọn |
| Key có đúng ID nhưng không đọc được | Prefix, serializer, cache name, database/endpoint khác |
| Deploy mới có decode error | DTO/serializer mới không tương thích byte cũ |
| Xóa một cache ảnh hưởng nhóm khác | Prefix/pattern hoặc tên cache không được cô lập đúng |
| Database tăng tải sau đổi prefix | Namespace mới còn lạnh, cần giới hạn rebuild |
| Cache hit cao nhưng dữ liệu cũ | TTL/TTI và invalidation không đáp ứng yêu cầu độ mới |

## 20. Câu hỏi tự kiểm tra

1. `cacheDefaults(base)` có tự bổ sung prefix/serializer vào một cấu hình riêng được tạo từ default khác không?
2. TTL 0 trong chính sách Spring Data Redis đã chọn có nghĩa là bỏ qua cache hay không hết hạn?
3. Prefix và logical key đóng vai trò khác nhau như thế nào?
4. Vì sao `disableCachingNullValues()` thường cần đi cùng điều kiện không ghi kết quả null ở annotation?
5. Đổi TTL cấu hình có tự cập nhật mọi entry đã tồn tại không?
6. TTI có bảo đảm dữ liệu luôn được tải lại từ database trong một khoảng cố định không?
7. Vì sao cache name động theo từng user có thể làm tăng chi phí tại JVM dù Redis chịu được nhiều key?
8. `transactionAware()` có làm database và Redis commit nguyên tử cùng nhau không?

Một cấu hình RedisCacheManager đầy đủ nêu rõ thời hạn, cách tạo key, schema value và phạm vi lỗi mà ứng dụng chấp nhận. Khi các chính sách được khai báo theo cache và kiểm tra trên byte/key thực tế, TTL và prefix trở thành những giới hạn có thể quan sát, thay vì các giả định ẩn sau annotation.