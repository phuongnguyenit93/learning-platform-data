# Spring Cache: Cacheable, CachePut và CacheEvict

Spring Cache tách quy tắc sử dụng cache khỏi mã truy cập trực tiếp Redis. Ứng dụng mô tả phương thức nào có thể dùng kết quả đã lưu, phương thức nào luôn thực thi rồi cập nhật cache, và thao tác nào phải làm dữ liệu cache mất hiệu lực. Một `CacheManager` quyết định cách những quy tắc đó được hiện thực trên Redis.

Ba annotation chính là `@Cacheable`, `@CachePut` và `@CacheEvict`. Chúng có thời điểm thực thi khác nhau và không tự bảo đảm tính nhất quán tức thời giữa cơ sở dữ liệu với Redis. Hiểu đúng key, TTL, proxy, transaction và cạnh tranh giúp dùng abstraction này mà vẫn kiểm soát được hành vi dữ liệu.

Các ví dụ lấy Spring Boot 3.2, Spring Framework 6.1 và Spring Data Redis 3.2 làm mốc. Ví dụ dùng phương thức đồng bộ trả DTO; các kiểu Future hoặc reactive cần được xem xét theo khả năng của dòng framework và cache provider tương ứng.

## 1. Ba annotation có ba trách nhiệm

| Annotation | Có thể bỏ qua thân phương thức? | Tác động cache theo hành vi thông thường |
|---|---|---|
| `@Cacheable` | Có, nếu tìm được kết quả cache hợp lệ | Miss thì gọi phương thức và có thể lưu kết quả |
| `@CachePut` | Không; phương thức vẫn chạy | Đưa kết quả mới vào cache khi đủ điều kiện |
| `@CacheEvict` | Không phải cơ chế bỏ qua phương thức | Làm entry hoặc toàn cache mất hiệu lực |

Ví dụ với sản phẩm:

```text
findById(id)    -> có thể dùng @Cacheable
rename(id, ..) -> có thể dùng @CachePut nếu trả snapshot mới đầy đủ
remove(id)     -> có thể dùng @CacheEvict
```

`@CachePut` không phải một cách viết khác của `@Cacheable`. Một phương thức có tác dụng phụ vẫn được chạy khi dùng `@CachePut`, ngay cả khi entry đã có trong cache.

Không dùng `@Cacheable` để bao một thao tác mà caller yêu cầu tác dụng phụ xảy ra ở mọi lần gọi. Cache hit sẽ bỏ qua thân phương thức, bao gồm cả những kiểm tra hoặc ghi nhận được đặt bên trong đó.

## 2. Hạ tầng cần có

Một dự án Boot dùng Redis làm cache có thể thêm dependency theo BOM của dự án:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-cache")
implementation("org.springframework.boot:spring-boot-starter-data-redis")
```

Bật xử lý annotation:

```java
@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheConfiguration {
}
```

Connection Redis phải được cấu hình và truy cập được. Dependency không tự khởi động Redis server.

Luồng hoạt động:

```mermaid
flowchart LR
    C[Caller qua Spring proxy] --> I[Cache interceptor]
    I --> M[RedisCacheManager]
    M --> R[Redis]
    I --> S[Phương thức service khi cần]
    S --> D[Cơ sở dữ liệu nghiệp vụ]
```

Một RedisTemplate được cấu hình JSON không tự quyết định định dạng của Spring Cache. `RedisCacheManager` có cấu hình serializer riêng. Khi có nhiều cache manager, cần xác định manager dùng cho annotation hoặc cấu hình mặc định rõ ràng.

## 3. Cấu hình namespace, TTL và serializer

Giả sử cache chỉ lưu một kiểu DTO:

```java
public record ProductView(
        String id,
        String displayName,
        long priceMinor,
        long version) {
}
```

Cấu hình sau khai báo cache `productById`, dùng key String và value JSON có kiểu cụ thể:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class ProductCacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        var keys = RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer());
        var values = RedisSerializationContext.SerializationPair
                .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(ProductView.class));

        RedisCacheConfiguration productCache =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(10))
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "shop:v1:" + name + "::")
                        .serializeKeysWith(keys)
                        .serializeValuesWith(values);

        RedisCacheWriter writer = RedisCacheWriter
                .nonLockingRedisCacheWriter(factory, BatchStrategies.scan(1000));

        return RedisCacheManager.builder(writer)
                .cacheDefaults(productCache)
                .withInitialCacheConfigurations(
                        Map.of("productById", productCache))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

Các lựa chọn có ý nghĩa riêng:

- Prefix tạo namespace như `shop:v1:productById::815`, tách cache và thế hệ định dạng.
- TTL mười phút là ví dụ về độ cũ và thời gian giữ được chấp nhận; không phải giá trị phù hợp cho mọi sản phẩm.
- Null không được lưu; phương thức trả null cần quy tắc loại trừ tương ứng.
- Value serializer được cấu hình cho `ProductView`, nên không dùng cache này cho các kiểu trả về khác.
- Không tự tạo cache lạ giúp phát hiện tên cache viết sai thay vì âm thầm tạo thêm namespace.
- Batch SCAN giới hạn từng lượt tìm key khi xóa toàn cache theo khả năng driver/topology; nó không làm thao tác clear trở thành nguyên tử.
- `transactionAware` phối hợp một số cập nhật cache với transaction Spring; nó không tạo transaction phân tán với cơ sở dữ liệu.

Nếu tự khai báo manager như trên, các thuộc tính cache trong YAML không tự được áp dụng vào mọi object được tạo thủ công. Cần biết cấu hình nào đang sở hữu TTL, serializer và writer.

TTL thông thường được thiết lập khi ghi và được cập nhật khi entry được ghi lại. Cache hit không mặc nhiên gia hạn TTL thành một thời gian sống trượt.

## 4. Cacheable: đọc cache trước, gọi nguồn khi miss

Ví dụ service:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "productById",
            key = "#p0",
            unless = "#result == null")
    public ProductView findById(String id) {
        return repository.findViewById(id);
    }
}
```

`ProductRepository` đại diện cho nguồn dữ liệu nghiệp vụ và trả null khi không có sản phẩm theo hợp đồng của ví dụ. `#p0` là tham số thứ nhất; cách viết này không phụ thuộc việc tên tham số Java có được giữ trong bytecode hay không.

Luồng gọi:

1. Interceptor tính cache name và key.
2. Nếu có entry đọc được, trả giá trị đó và không chạy `findById`.
3. Nếu miss, gọi repository qua thân phương thức.
4. Khi kết quả khác null, ghi cache theo cấu hình.
5. Trả kết quả cho caller.

`unless = "#result == null"` phù hợp với cấu hình không cache null. Nếu không loại null mà cache manager không cho lưu null, lần miss không tìm thấy có thể gây lỗi lúc đưa kết quả vào cache.

Không coi một lỗi Redis hoặc lỗi giải mã JSON là cache miss một cách mặc định. Đó là chính sách xử lý lỗi riêng, cần được định nghĩa rõ.

### 4.1. Chọn DTO thay vì đối tượng persistence tùy ý

Một DTO giúp giới hạn dữ liệu được lưu và ổn định hợp đồng JSON. Cache trực tiếp entity có proxy lazy hoặc quan hệ lớn có thể kéo theo nội dung không mong muốn, vòng tham chiếu và phụ thuộc trạng thái persistence.

Generic type và annotation không kiểm tra schema của byte đang nằm trong Redis. Mọi writer dùng cùng namespace phải tuân theo hợp đồng value.

## 5. Thiết kế key là một phần của tính đúng

Key phải bao gồm mọi đầu vào làm thay đổi kết quả có thể được chia sẻ.

Ví dụ, nếu sản phẩm được hiển thị theo tenant và ngôn ngữ, chỉ dùng `productId` có thể trả nhầm nội dung giữa các ngữ cảnh.

| Đặc điểm kết quả | Thành phần key cần cân nhắc |
|---|---|
| Khác theo tenant | Tenant ID |
| Khác theo ngôn ngữ | Locale đã chuẩn hóa |
| Khác theo tiền tệ | Currency |
| Khác theo phân quyền hoặc cá nhân hóa | Phạm vi chia sẻ được phép, hoặc không cache chung |
| Khác theo schema/logic triển khai | Namespace hoặc version thích hợp |

Spring có quy tắc tạo key mặc định, nhưng với hợp đồng Redis cần quan sát hoặc chia sẻ, key tường minh thường dễ quản lý hơn. Có thể dùng `KeyGenerator` riêng để chuẩn hóa một quy ước nhiều tham số.

Nếu ghép các thành phần bằng dấu `:`, phải kiểm soát delimiter và biểu diễn của từng thành phần để tránh va chạm. Không dùng `toString()` không ổn định của một object lớn làm key một cách vô tình.

Key không nên chứa mật khẩu, token hoặc dữ liệu cá nhân ngoài nhu cầu hợp lệ. Key thường xuất hiện trong log và công cụ vận hành.

### 5.1. condition và unless

```java
@Cacheable(
        cacheNames = "productById",
        key = "#p0",
        condition = "#p0 != null",
        unless = "#result == null")
```

- `condition` được đánh giá để quyết định áp dụng caching theo ngữ cảnh lời gọi.
- `unless` dùng kết quả sau khi phương thức chạy để quyết định có lưu hay không.

`#result` không có sẵn ở những thời điểm trước khi phương thức được thực thi, chẳng hạn key của một lần tra `@Cacheable`. Không dùng kết quả để tính key tra cứu ban đầu.

Điều kiện caching không thay thế validation nghiệp vụ. Nếu ID không hợp lệ, phương thức vẫn phải có hành vi đúng khi caching bị bỏ qua.

## 6. CachePut: luôn thực thi rồi cập nhật kết quả

Nếu thao tác đổi tên trả về một snapshot đầy đủ và đáng tin cậy:

```java
@CachePut(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null")
@Transactional
public ProductView rename(String id, String newName) {
    repository.rename(id, newName);
    return repository.findViewById(id);
}
```

Phương thức vẫn chạy ở mọi lần gọi qua proxy. Khi thành công và đủ điều kiện, kết quả được ghi vào key tương ứng, thay entry cũ và áp dụng TTL theo cấu hình.

`@Transactional` ở ví dụ dành cho transaction của nguồn dữ liệu nghiệp vụ đã cấu hình. Nó không tự làm Redis và cơ sở dữ liệu commit như một hệ thống duy nhất.

Chỉ dùng `@CachePut` khi kết quả thực sự là nội dung cache nên giữ. Nếu phương thức trả một mã trạng thái, số dòng cập nhật hoặc DTO không đầy đủ, ghi nó vào cache `ProductView` sẽ vi phạm hợp đồng.

Một lựa chọn khác là evict sau thay đổi để lần đọc kế tiếp tải lại từ nguồn sự thật. Lựa chọn giữa put và evict phụ thuộc chi phí đọc, độ đầy đủ của kết quả và các cache liên quan cần cập nhật.

Không kết hợp `@Cacheable` và `@CachePut` trên cùng phương thức theo cách mâu thuẫn: một annotation muốn có thể bỏ qua phương thức, annotation kia yêu cầu chạy nó. Nếu có trường hợp đặc biệt với điều kiện loại trừ nhau, phải chứng minh rõ điều kiện và thời điểm đánh giá; thiết kế tách phương thức thường dễ hiểu hơn.

## 7. CacheEvict: làm dữ liệu cache mất hiệu lực

Ví dụ xóa sản phẩm:

```java
@CacheEvict(cacheNames = "productById", key = "#p0")
@Transactional
public void remove(String id) {
    repository.deleteById(id);
}
```

Theo hành vi thông thường, eviction được thực hiện sau khi phương thức hoàn tất bình thường. Nếu phương thức ném exception, eviction sau lời gọi không được coi như đã thành công.

Nếu phương thức biểu diễn thất bại bằng một giá trị như `false` thay vì exception, cần xem điều kiện eviction. Việc phương thức trả về bình thường không tự chứng minh thay đổi nghiệp vụ đã xảy ra.

### 7.1. beforeInvocation

```java
@CacheEvict(
        cacheNames = "productById",
        key = "#p0",
        beforeInvocation = true)
```

Cấu hình này yêu cầu làm mất hiệu lực trước khi gọi phương thức, và không phụ thuộc việc thân phương thức sau đó thành công hay thất bại. Nó không có kết quả phương thức để dùng tại thời điểm eviction.

Đây không phải cách tự động bảo đảm nhất quán. Nếu xóa cache trước khi cơ sở dữ liệu được cập nhật, một request khác có thể miss và nạp lại dữ liệu cũ trong khoảng đó.

Các thao tác eviction tức thời cũng khác các thao tác được decorator transaction-aware có thể hoãn tới sau commit. Không suy luận rằng bật `transactionAware` sẽ trì hoãn mọi biến thể của eviction, kể cả eviction được yêu cầu xảy ra ngay trước lời gọi.

### 7.2. allEntries

```java
@CacheEvict(cacheNames = "productById", allEntries = true)
public void invalidateProductCache() {
}
```

`allEntries = true` làm mất hiệu lực toàn cache được chỉ định; key riêng không còn là phạm vi lựa chọn cho thao tác đó. Nó không phải lệnh xóa một sản phẩm và có thể gây nhiều cache miss cùng lúc.

Việc clear phụ thuộc writer và chiến lược tìm/xóa key. Một cấu hình dùng `KEYS` trên namespace lớn có thể gây vấn đề độ trễ; SCAN theo batch giảm cách gom tìm key nhưng không tạo snapshot nguyên tử khi có writer đồng thời.

Giữ key prefix rõ ràng. Tắt prefix có thể làm việc xóa cache ảnh hưởng tới phạm vi key rộng hơn dự định. Với thay đổi lớn về dữ liệu hoặc schema, một thế hệ namespace mới có thể là lựa chọn thích hợp hơn clear một tập key đang có nhiều truy cập.

## 8. Annotation chỉ có hiệu lực qua cơ chế interception

Trong chế độ proxy thông thường, lời gọi phải đi qua Spring proxy để cache interceptor chạy.

Ví dụ tự gọi trong cùng bean:

```java
public ProductView detail(String id) {
    return findById(id); // Lời gọi nội bộ không đi qua proxy thông thường.
}
```

Dù `findById` có `@Cacheable`, lời gọi nội bộ trên không mặc nhiên áp dụng caching theo mô hình proxy. Một caller từ bean khác gọi service qua đối tượng Spring quản lý sẽ đi qua đường interception phù hợp.

Các giới hạn còn phụ thuộc chiến lược proxy, visibility và khả năng override phương thức. Thiết kế dễ hiểu là đặt phương thức cache ở service được Spring quản lý và gọi qua ranh giới bean rõ ràng.

Không kiểm tra annotation bằng cách `new ProductService(...)` rồi gọi trực tiếp và mong cache hoạt động. Cũng không dựa vào lời gọi trong constructor hoặc giai đoạn khởi tạo chưa có đầy đủ proxy để kết luận cấu hình caching đã đúng.

## 9. Transaction-aware không phải commit nguyên tử Redis–database

Với cache manager transaction-aware, những thao tác cache được hỗ trợ có thể được hoãn tới sau khi transaction Spring hiện tại commit thành công. Điều này tránh một số trường hợp ghi cache kết quả của transaction bị rollback.

Nhưng vẫn có các giới hạn:

- Cơ sở dữ liệu có thể đã commit trong khi Redis sau đó không cập nhật hoặc evict được.
- Một entry cũ có thể được đọc trong lúc transaction nghiệp vụ đang chạy.
- Không phải mọi API cache tức thời đều có thể được hoãn.
- Trạng thái transaction và thứ tự interceptor phải đúng với cấu hình Spring thực tế.

Nếu cần bảo đảm invalidation không bị mất sau commit, có thể ghi một ý định invalidation vào outbox cùng transaction nghiệp vụ rồi có bộ xử lý retry. Cơ chế đó vẫn cần idempotency và giám sát; nó không tự làm cache trở thành nguồn dữ liệu nhất quán tức thời.

Nếu ứng dụng trả lỗi vì cập nhật cache sau commit thất bại, caller có thể retry một nghiệp vụ đã thành công. Vì vậy cần phân biệt lỗi nghiệp vụ với lỗi đồng bộ cache và bảo vệ thao tác ghi bằng quy tắc idempotent thích hợp.

## 10. Cạnh tranh có thể đưa dữ liệu cũ trở lại cache

Một race của cache-aside:

```text
T1: cache miss, đọc Product version 1 từ database
T2: cập nhật database thành version 2 và evict cache
T1: ghi version 1 vào cache sau eviction
```

Sau đó cache có thể giữ version 1 tới khi hết TTL hoặc được làm mới. Dùng `@CachePut` ở T2 cũng không tự chặn T1 ghi đè kết quả cũ sau đó.

Các biện pháp tùy yêu cầu có thể gồm:

- TTL giới hạn khoảng cũ được chấp nhận.
- Không cache một số dữ liệu yêu cầu đọc nhất quán chặt tại thời điểm quyết định.
- Kiểm tra version ở bước đọc hoặc áp dụng kết quả.
- Cơ chế cập nhật cache có kiểm tra phiên bản, thay vì ghi đè mù.
- Luồng cập nhật/invalidation có thứ tự và đường đối soát rõ.

Một kỹ thuật xóa lại sau một khoảng chờ có thể giảm một số race nhưng không là chứng minh loại bỏ mọi race khi thời gian xử lý không bị chặn trên. Cần nêu rõ mức nhất quán và giới hạn được chấp nhận thay vì chỉ nói “đã evict nên luôn mới”.

## 11. sync=true và cache stampede

Nhiều request cùng miss có thể đồng thời gọi repository. `@Cacheable(sync = true)` yêu cầu cơ chế đồng bộ tải kết quả theo khả năng provider:

```java
@Cacheable(cacheNames = "productById", key = "#p0", sync = true)
public ProductView findExistingProduct(String id) {
    return repository.findRequiredViewById(id);
}
```

Ví dụ giả định phương thức luôn trả một value hợp lệ hoặc ném lỗi; nó không dùng `unless`. Tại mốc API nêu trên, chế độ sync có các giới hạn như không kết hợp `unless`, chỉ dùng một cache cho thao tác và không ghép tùy ý với các thao tác cache khác trên cùng phương thức.

Không coi `sync=true` là một distributed lock mặc định cho mọi instance ứng dụng. Phạm vi và hiệu quả thực sự phụ thuộc cache provider, RedisCacheWriter, cấu hình locking và phiên bản. Cần kiểm chứng với nhiều instance nếu mục tiêu là chỉ có một lượt tải nguồn toàn hệ thống.

Ngay cả khi giảm được tải trùng theo key, vẫn cần giới hạn concurrency của repository, TTL phù hợp và chính sách khi nguồn chậm. Cache đồng loạt hết hạn hoặc một lần allEntries eviction có thể tạo đột biến tải rất lớn.

## 12. Cache lỗi phải có chính sách theo vai trò dữ liệu

Mặc định, lỗi truy cập cache có thể được truyền về caller theo cơ chế xử lý lỗi của Spring Cache. Có thể tùy chỉnh `CacheErrorHandler`, nhưng không nên nuốt mọi lỗi chỉ để request có vẻ thành công.

Cần phân biệt:

| Lỗi | Câu hỏi chính sách |
|---|---|
| Get cache lỗi | Có được đọc nguồn sự thật thay thế không? Nguồn có chịu nổi tải không? |
| Put cache lỗi | Có thể trả kết quả nghiệp vụ và ghi metric/retry không? |
| Evict cache lỗi sau cập nhật | Dữ liệu cũ còn được đọc bao lâu? Ai retry invalidation? |
| Serializer lỗi | Có sai schema hoặc triển khai không tương thích không? |
| Lỗi nguồn dữ liệu nghiệp vụ | Phải truyền đúng lỗi nghiệp vụ, không giả làm lỗi cache |

Nếu cache là tùy chọn, fallback vẫn cần bảo vệ nguồn sự thật bằng hạn mức và giới hạn tải. Một Redis gián đoạn có thể chuyển toàn bộ request sang database.

Với eviction thất bại, chỉ bỏ qua lỗi có thể để dữ liệu cũ tồn tại tới TTL. Nếu khoảng cũ đó không chấp nhận được, cần cơ chế invalidation bền vững hoặc thiết kế khác.

Không log payload, credential hoặc dữ liệu nhạy cảm tùy tiện khi cache lỗi. Các metric như cache name, loại thao tác, mã lỗi và độ trễ thường đủ để phát hiện; định danh chi tiết đi vào log theo phạm vi cần thiết.

## 13. Null, Optional và negative caching

Cache miss và một kết quả “không tồn tại” của nguồn là hai tình huống khác nhau. Nếu không lưu kết quả không tồn tại, mỗi request cho một ID không có thật có thể lại gọi database.

Negative caching có thể giảm tải nhưng cần TTL và contract riêng. Nếu lưu “không có sản phẩm” quá lâu rồi sản phẩm mới được tạo, người dùng có thể tiếp tục thấy không tồn tại tới khi entry bị làm mất hiệu lực.

Ví dụ trong bài chọn không cache null bằng cả cấu hình và `unless`. Nếu dùng marker, envelope hoặc một cache riêng cho kết quả không tồn tại, cần serializer tương thích và đường invalidation khi dữ liệu được tạo.

Các kiểu wrapper như Optional có quy tắc xử lý của Spring Cache theo phiên bản; `#result` có thể tham chiếu business value sau khi được xử lý thay vì chính wrapper như người viết đoán. Không chuyển một ví dụ null sang Optional mà bỏ qua hợp đồng annotation và serializer.

## 14. TTL và nhiều cache liên quan

Một thao tác đổi tên sản phẩm có thể ảnh hưởng:

```text
productById
productSearchResults
categoryProducts
homepageFeaturedProducts
```

Evict một key ở `productById` không tự sửa những cache còn lại. Cần xác định tập phụ thuộc, chọn cập nhật, invalidation theo nhóm hoặc TTL khác nhau.

Có thể dùng `@Caching` để mô tả nhiều thao tác cache khi phạm vi đã biết rõ. Tuy nhiên, một tập annotation không tự làm các thao tác trên nhiều key trở thành một transaction Redis nguyên tử, nhất là khi chúng nằm ở nhiều slot.

TTL nên theo mức cũ có thể chấp nhận và chi phí tải lại. Các cache khác kiểu value cần cấu hình serializer riêng, không dùng mặc định `ProductView` của ví dụ cho mọi cache.

Khi đổi schema, prefix version như `shop:v2:` giúp tách dữ liệu cũ khỏi reader mới. Đổi serializer của manager không tự chuyển byte đang tồn tại. Cũng cần tính giai đoạn pod cũ và mới cùng chạy, tránh chúng ghi các định dạng khác nhau vào cùng namespace.

## 15. Kiểm chứng bằng hành vi qua proxy và Redis thật

Những kiểm tra có ý nghĩa gồm:

1. Hai lần gọi `findById` qua proxy: lần hai có thể hit và không gọi repository lại.
2. Một lời gọi nội bộ cùng bean: hiểu rõ có đi qua caching hay không theo cấu hình.
3. Null từ nguồn không bị ghi khi cấu hình đã cấm null.
4. `@CachePut` vẫn gọi repository và ghi snapshot mới đúng key.
5. `@CacheEvict` mặc định không được coi như thành công khi thân phương thức ném lỗi.
6. `beforeInvocation=true` có tác động ngay cả khi phương thức sau đó thất bại.
7. Transaction rollback không để một cache update được hoãn lại vẫn bị áp dụng như commit.
8. Redis lỗi sau database commit được phân biệt và có đường retry hoặc mức cũ đã chấp nhận.
9. Race giữa cache loader cũ và cập nhật mới cho kết quả nằm trong cam kết nhất quán.
10. Nhiều instance cùng miss kiểm chứng phạm vi thực tế của sync và writer.
11. Key, prefix, JSON và TTL trên Redis đúng hợp đồng.
12. allEntries eviction có phạm vi và tải thực tế đúng dự kiến.

Không chỉ kiểm tra annotation có mặt bằng reflection hoặc gọi trực tiếp một object tự tạo. Điều cần kiểm chứng là interceptor, cache manager, serializer, transaction và Redis phối hợp ra hành vi mong muốn.

Các chỉ số nên theo dõi gồm hit/miss theo cache, độ trễ nguồn khi miss, lỗi get/put/evict, số entry bị làm mất hiệu lực và tải nguồn sau clear hoặc Redis outage. Số liệu cục bộ từ một manager không tự trở thành thống kê toàn bộ cluster ứng dụng.

Spring Cache giúp đặt quy tắc cache gần phương thức nghiệp vụ, còn RedisCacheManager hiện thực key, byte và TTL. Khi giữ rõ vai trò của Cacheable, CachePut và CacheEvict, đồng thời thiết kế proxy, transaction và race theo yêu cầu, ứng dụng có thể giảm tải đọc mà vẫn nêu được dữ liệu có thể cũ ở đâu và được phục hồi như thế nào.