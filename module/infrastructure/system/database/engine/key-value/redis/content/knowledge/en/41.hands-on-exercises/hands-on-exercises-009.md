# Tích hợp Spring Boot với cache, metrics và kiểm thử Redis

Bài thực hành xây một dịch vụ Spring Boot đọc sản phẩm qua Spring Cache, dùng Redis làm nơi lưu entry và Micrometer để quan sát. Kiểm thử tích hợp phải đi qua Spring proxy và Redis server thật, đồng thời kiểm tra dữ liệu, TTL, số lần tải nguồn và metric có ý nghĩa.

Một hệ thống có cache hit nhưng không biết nguồn bị gọi bao nhiêu lần vẫn khó chẩn đoán. Một test mock Redis rồi xác minh annotation có mặt cũng chưa chứng minh serializer, namespace và TTL hoạt động. Bài học nối các phần này trong một luồng có thể kiểm chứng từ đầu tới cuối.

Các ví dụ lấy Java 17, Spring Boot 3.2.5, Spring Data Redis 3.2 và Redis 7.2.4 làm mốc cụ thể. Đây là bộ mốc để giải thích API, không phải yêu cầu dùng nguyên các phiên bản đó cho mọi dự án. Nếu dùng dòng khác, cần đối chiếu dependency management và API tương ứng.

## 1. Mục tiêu và phạm vi bài

Ứng dụng cần:

1. Đọc sản phẩm theo ID qua một service do Spring quản lý.
2. Cache kết quả có sản phẩm và không tồn tại bằng envelope JSON tường minh.
3. Dùng TTL khác nhau cho hai loại kết quả.
4. Có một thao tác invalidation đi qua proxy.
5. Đo số lần tra cứu ở service facade, độ trễ và số lần tải nguồn.
6. Dùng Testcontainers chạy Redis thật cho integration test.
7. Kiểm chứng cache hit, negative hit, expiration, eviction và lỗi nguồn.

Nguồn sản phẩm trong bài là một adapter đơn giản hoặc mock có kiểm soát. Redis là server thật. Cách tách này giúp kiểm tra tích hợp cache mà không cần đưa mọi chi tiết database vào cùng bài; nó không chứng minh transaction database hoặc failover đã được kiểm thử.

## 2. Luồng thành phần

```mermaid
flowchart LR
    C[Controller hoặc test caller] --> F[ProductQueryFacade và metric]
    F --> P[Spring cache proxy]
    P --> S[ProductCacheService khi miss]
    S --> D[ProductSource]
    P --> M[RedisCacheManager]
    M --> R[Redis thật]
    F --> G[MeterRegistry]
    S --> G
```

Facade luôn được gọi nên đo được mọi lần tra cứu của đường này. Thân phương thức cache chỉ chạy khi cần tải nguồn, nên counter đặt ở đó có ý nghĩa khác.

Không gọi phương thức `@Cacheable` bằng `new` hoặc lời gọi nội bộ cùng bean rồi mong proxy tham gia theo chế độ mặc định.

## 3. Dependency và cấu hình môi trường

Với dự án đã dùng dependency management của Boot tương ứng:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

Các dependency không có version dựa vào cơ chế quản lý phiên bản đã cấu hình của dự án. Không tự ghép một tập Spring Data, Lettuce và Jackson không tương thích.

Cấu hình local minh họa:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST:127.0.0.1}
      port: ${REDIS_PORT:6379}
      connect-timeout: 2s
      timeout: 1s

management:
  endpoints:
    web:
      exposure:
        include: health,metrics
  endpoint:
    health:
      show-details: never
```

Nếu môi trường yêu cầu ACL/TLS, bổ sung cấu hình tương ứng và cấp credential qua nguồn phù hợp. Không ghi password vào source hoặc log URI đầy đủ.

Endpoint Actuator cần phạm vi truy cập đúng môi trường. Bài local dùng nó để quan sát; không suy ra mọi metric/health detail nên được công khai trong triển khai thật.

## 4. Model và nguồn sản phẩm

Các lớp ví dụ được đặt trong package mà application quét được.

```java
public record ProductView(String id, String displayName, long version) {
}

public record ProductLookup(boolean found, ProductView product) {
    public ProductLookup {
        if (found && product == null) {
            throw new IllegalArgumentException("FOUND requires a product");
        }
        if (!found && product != null) {
            throw new IllegalArgumentException("ABSENT cannot contain a product");
        }
    }

    public static ProductLookup found(ProductView product) {
        return new ProductLookup(true, product);
    }

    public static ProductLookup absent() {
        return new ProductLookup(false, null);
    }
}
```

Nguồn:

```java
import java.util.Optional;

public interface ProductSource {
    Optional<ProductView> findById(String id);
}
```

Một adapter local có thể dùng ConcurrentHashMap chứa dữ liệu mẫu. Trong test tích hợp cache, ta sẽ thay ProductSource bằng một mock có kết quả và số lần gọi kiểm soát được.

Không dùng null hoặc exception để biểu diễn không tồn tại theo một cách mơ hồ. `Optional.empty()` là kết quả vắng mặt hợp lệ; exception là lỗi và không được biến thành negative cache.

## 5. Bật cache trên application

```java
@SpringBootApplication
@EnableCaching
public class RedisExerciseApplication {
    public static void main(String[] args) {
        SpringApplication.run(RedisExerciseApplication.class, args);
    }
}
```

Các annotation thuộc Spring Boot và Spring Cache. Bật cache tạo cơ chế interception; vẫn cần cache manager, connection và serializer phù hợp.

Trong bài chỉ có một loại view công khai của sản phẩm và một phạm vi tenant đã xác định. Nếu mở rộng sang nhiều tenant, locale hoặc phân quyền khác nhau, key phải bao gồm các đầu vào làm thay đổi kết quả và các kiểm tra truy cập phải được đặt đúng ranh giới.

## 6. Cấu hình RedisCacheManager, JSON và TTL theo kết quả

Ở Spring Data Redis 3.2, có thể dùng TTL function để chọn hạn theo entry:

```java
import java.time.Duration;
import java.util.Map;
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
public class ProductCacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        var keys = RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer());
        var values = RedisSerializationContext.SerializationPair
                .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(ProductLookup.class));

        RedisCacheWriter.TtlFunction ttl = (key, value) -> {
            if (!(value instanceof ProductLookup lookup)) {
                throw new IllegalArgumentException("Unexpected cache value");
            }
            return lookup.found()
                    ? Duration.ofSeconds(60)
                    : Duration.ofSeconds(5);
        };

        RedisCacheConfiguration config =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(ttl)
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "exercise:v1:" + name + "::")
                        .serializeKeysWith(keys)
                        .serializeValuesWith(values);

        RedisCacheWriter writer = RedisCacheWriter
                .nonLockingRedisCacheWriter(factory, BatchStrategies.scan(1000));

        return RedisCacheManager.builder(writer)
                .cacheDefaults(config)
                .withInitialCacheConfigurations(Map.of("productLookup", config))
                .disableCreateOnMissingCache()
                .enableStatistics()
                .build();
    }
}
```

Quyết định của cấu hình:

| Thành phần | Hợp đồng |
|---|---|
| Cache name | productLookup |
| Prefix | exercise:v1:productLookup:: |
| Key | String UTF-8 |
| Value | JSON ProductLookup |
| FOUND | TTL 60 giây |
| ABSENT | TTL 5 giây |
| Null | Không lưu |
| Cache không khai báo | Không tự tạo để che tên viết sai |

Null bị cấm nhưng ProductLookup.absent() vẫn là một object hợp lệ. Vì vậy, negative caching không dựa vào Java null marker.

Serializer của cache manager độc lập với một RedisTemplate khác trong ứng dụng. Nếu tự tạo manager như trên, đừng giả định mọi thuộc tính cache trong YAML tự được áp dụng thêm vào object này.

TTL ngắn giúp bài thực hành quan sát nhanh. Giá trị thật cần dựa trên độ cũ chấp nhận, invalidation và tải nguồn.

## 7. Service cache và counter gọi nguồn

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {
    private final ProductSource source;
    private final Counter sourceLookups;

    public ProductCacheService(ProductSource source, MeterRegistry registry) {
        this.source = source;
        this.sourceLookups = registry.counter("product.source.lookups");
    }

    @Cacheable(cacheNames = "productLookup", key = "#p0")
    public ProductLookup findById(String id) {
        sourceLookups.increment();
        return source.findById(id)
                .map(ProductLookup::found)
                .orElseGet(ProductLookup::absent);
    }

    @CacheEvict(cacheNames = "productLookup", key = "#p0")
    public void invalidate(String id) {
        // Invalidation là tác dụng do proxy thực hiện.
    }
}
```

Counter sourceLookups đếm attempt tải nguồn đi qua thân phương thức, gồm cả attempt sau đó lỗi. Nó không phải tổng số request và không được diễn giải như số lần đọc thành công.

Khi ProductSource ném lỗi, phương thức không trả ProductLookup.absent(); vì thế lỗi nguồn không được lưu thành negative entry qua đường này.

`invalidate` cần được gọi qua bean Spring, không tự gọi trong cùng object rồi bỏ qua proxy theo chế độ thông thường.

## 8. Facade đo mọi lần tra cứu

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryFacade {
    private final ProductCacheService cache;
    private final MeterRegistry registry;

    public ProductQueryFacade(
            ProductCacheService cache, MeterRegistry registry) {
        this.cache = cache;
        this.registry = registry;
    }

    public ProductLookup find(String id) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalArgumentException("Invalid product ID");
            }
            ProductLookup result = cache.findById(id);
            outcome = result.found() ? "found" : "absent";
            return result;
        } finally {
            sample.stop(registry.timer("product.lookup", "outcome", outcome));
        }
    }
}
```

Timer đếm và đo thời gian mọi lời gọi đi qua facade, gồm cả cache hit. Label outcome chỉ có một số giá trị hữu hạn.

Không đưa product ID, key đầy đủ hoặc exception message tùy ý vào metric label. Những giá trị đó có thể tạo rất nhiều chuỗi thời gian và làm tăng chi phí quan sát.

`product.lookup` không tự là metric HTTP. Nếu controller gọi facade, một request HTTP còn có metric và thời gian của tầng web riêng. Test gọi facade trực tiếp không nên assert rằng đã tạo một request HTTP.

## 9. Quan sát bằng Actuator

Sau khi chạy ứng dụng local và phát một số lời gọi, xem danh sách metric được đăng ký qua endpoint metrics, rồi mở đúng metric theo tên thực tế.

Hai metric tự tạo trong bài có tên trong MeterRegistry:

```text
product.lookup
product.source.lookups
```

Timer còn có nhiều phép đo như count và tổng thời gian theo registry/exporter. Không tự cộng trừ percentile của các metric khác nhau để suy ra một percentile mới.

Cấu hình `enableStatistics()` bật thống kê cache cục bộ của RedisCacheManager. Actuator/Micrometer có thể bind metric cache theo auto-configuration và các thành phần thực tế. Cần xác minh cache đã được bind và tên/tag thật, không đoán một tên metric rồi coi dữ liệu thiếu là hit rate bằng không.

Cache được khởi tạo trước trong cấu hình giúp việc đăng ký rõ hơn. Cache được tạo động sau đó có thể cần được đăng ký theo cơ chế phù hợp.

Các thống kê cục bộ của một manager không tự là thống kê tổng của mọi instance ứng dụng. Nếu cần tổng hợp, phải thiết kế cách scrape và cộng đúng phạm vi.

## 10. Dựng Redis thật cho integration test

Test cần runtime container tương thích, khả năng có image và host/port truy cập được. Ví dụ:

```java
@Testcontainers
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ProductCacheIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
                () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.client-type", () -> "lettuce");
    }

    @Autowired ProductQueryFacade queries;
    @Autowired ProductCacheService cache;
    @Autowired StringRedisTemplate strings;
    @Autowired MeterRegistry metrics;

    @MockBean ProductSource source;
}
```

Các annotation và lớp thuộc Spring Boot Test, Spring Test, Testcontainers và Spring Data Redis tương ứng. Test có thể import JUnit, AssertJ, Mockito và Awaitility từ các dependency test phù hợp của dự án.

Mock ProductSource là có chủ đích để kiểm soát kết quả và số lần nguồn được gọi. Redis, cache manager, proxy và serializer vẫn là thật trong đường kiểm thử.

Container và application context phải có vòng đời tương thích. Không để context được tái sử dụng với một port container đã dừng hoặc thay đổi. Không hard-code host port 6379 khi container ánh xạ ngẫu nhiên.

## 11. Test cache hit và metric bằng delta

Một test có thể thêm vào lớp trên:

```java
@Test
void positiveHitAvoidsAnotherSourceLookup() {
    String id = "test-" + UUID.randomUUID();
    String physicalKey = "exercise:v1:productLookup::" + id;
    ProductView view = new ProductView(id, "Keyboard", 1);
    when(source.findById(id)).thenReturn(Optional.of(view));

    Counter sourceCounter = metrics.counter("product.source.lookups");
    Timer foundTimer = metrics.timer("product.lookup", "outcome", "found");
    double beforeSource = sourceCounter.count();
    long beforeQueries = foundTimer.count();

    try {
        ProductLookup first = queries.find(id);
        ProductLookup second = queries.find(id);

        assertThat(first.product()).isEqualTo(view);
        assertThat(second.product()).isEqualTo(view);
        verify(source, times(1)).findById(id);
        assertThat(sourceCounter.count()).isEqualTo(beforeSource + 1);
        assertThat(foundTimer.count()).isEqualTo(beforeQueries + 2);

        assertThat(strings.type(physicalKey)).isEqualTo(DataType.STRING);
        assertThat(strings.getExpire(physicalKey, TimeUnit.MILLISECONDS))
                .isPositive()
                .isLessThanOrEqualTo(60_000L);
    } finally {
        strings.delete(physicalKey);
    }
}
```

Đo delta tránh phụ thuộc counter tích lũy từ các test hoặc thao tác trước trong cùng context. ID ngẫu nhiên giúp test không hit dữ liệu cũ ngoài ý định.

Test vẫn có ngân sách thời gian môi trường: nếu tiến trình bị pause lâu hơn TTL, dữ liệu có thể hết hạn trước assertion. Cần timeout CI phù hợp và log rõ thay vì dùng TTL quá ngắn cho mọi ca.

Việc cleanup StringRedisTemplate dùng đúng key UTF-8 đã xác định. Không dùng một pattern xóa rộng hoặc FLUSHDB trên Redis có thể được chia sẻ.

## 12. Test negative cache và expiration

Với ID mới và nguồn trả Optional.empty():

1. Gọi facade hai lần ngay trong TTL.
2. Cả hai trả ProductLookup có found=false.
3. Nguồn chỉ được gọi một lần.
4. JSON tồn tại trong Redis và PTTL thuộc cửa sổ negative entry.
5. Poll có deadline tới khi key hết hạn.
6. Gọi lại, nguồn được tải lần nữa.

Ví dụ phần chờ:

```java
await().atMost(Duration.ofSeconds(15))
        .until(() -> !Boolean.TRUE.equals(strings.hasKey(physicalKey)));

ProductLookup afterExpiry = queries.find(id);
assertThat(afterExpiry.found()).isFalse();
verify(source, times(2)).findById(id);
```

`await` là static method của Awaitility. Phần setup và cleanup theo cùng mô hình ID riêng của test trước.

Không chỉ sleep đúng năm giây rồi yêu cầu một notification đã được nhận. Điều đang kiểm tra là entry hết hiệu lực và lần đọc sau tải nguồn lại, không phải lịch phát sự kiện keyspace.

Negative entry phải có object tường minh; nó không được hình thành từ lỗi nguồn hoặc một JSON không giải mã được.

## 13. Test invalidation qua proxy

Thiết lập nguồn trả version 1 ở lượt tải đầu, version 2 ở lượt tải sau:

```java
when(source.findById(id)).thenReturn(
        Optional.of(new ProductView(id, "Old name", 1)),
        Optional.of(new ProductView(id, "New name", 2)));
```

Trình tự:

```text
queries.find(id) -> version 1, tải nguồn
queries.find(id) -> version 1, cache hit
cache.invalidate(id) qua bean Spring
queries.find(id) -> version 2, tải nguồn lần hai
```

Xác minh source được gọi hai lần và dữ liệu cache mới đúng kiểu/TTL.

Ví dụ này kiểm tra eviction theo lời gọi proxy. Nó chưa chứng minh invalidation được thực hiện đúng sau commit database. Nếu thêm thao tác cập nhật thật, phải thiết kế transaction và đường invalidation bền vững theo yêu cầu.

Cũng cần nêu race cache-aside: loader đã đọc dữ liệu cũ có thể publish sau một lần update/evict. Bộ test tuần tự không loại bỏ được race đó. Nếu cần mức nhất quán chặt hơn, phải bổ sung cơ chế phiên bản/phối hợp và test cạnh tranh tương ứng.

## 14. Test lỗi nguồn không thành dữ liệu âm

Với một ID mới:

```java
when(source.findById(id))
        .thenThrow(new IllegalStateException("fixture source unavailable"));
```

Kỳ vọng:

- Facade truyền lỗi phù hợp, không trả found=false.
- Redis không chứa negative entry do lỗi đó.
- Metric outcome=error tăng.
- Counter source attempt tăng.
- Lần gọi sau có thể gọi nguồn lại; lỗi không bị lưu như một kết quả nghiệp vụ.

Fixture exception chỉ để tạo tình huống có kiểm soát. Trong sản phẩm, cần phân loại timeout, kết nối, lỗi nghiệp vụ và quyền theo adapter nguồn thật.

Không viết `catch (Exception) { return ProductLookup.absent(); }` để làm test API có vẻ thành công. Nó biến outage thành dữ liệu sai có thời hạn.

## 15. Kiểm tra byte JSON và cấu hình đang có hiệu lực

Dùng StringRedisTemplate hoặc công cụ được phép để đọc một key fixture, sau đó parse JSON bằng mapper test phù hợp. Kiểm tra found và các field ProductView theo schema, không chỉ tìm substring tùy tiện trong một định dạng có thể đổi khoảng trắng/thứ tự field.

Cần xác minh:

```text
key đúng prefix và ID
TYPE là String
JSON là object ProductLookup, không phải JSON String encode hai lần
FOUND có ProductView
ABSENT có found=false và product=null
TTL đúng loại entry
```

Nếu template khác đã được cấu hình JSON nhưng cache manager vẫn dùng serializer khác, test byte này sẽ làm lộ sự không thống nhất.

Nếu môi trường test profile trỏ nhầm Redis local, cần sửa binding và lifecycle trước khi kết luận serializer lỗi. Ghi endpoint/config không nhạy cảm khi điều tra, không in secret.

## 16. Kiểm thử HTTP là một lớp riêng

Có thể thêm controller GET sản phẩm gọi facade và trả 200 hoặc 404 theo kết quả. Khi đó dùng một HTTP test thực sự, chẳng hạn random-port server với client test, để kiểm tra status, body và metric tầng web.

Không suy ra từ một test gọi facade rằng route, validation HTTP hoặc `http.server.requests` đã được kiểm chứng.

Ngược lại, một HTTP response 200 không chứng minh có cache hit. Cần cùng xem số source calls, trạng thái Redis và metric của đường cache.

Nếu nhiều người dùng có quyền thấy dữ liệu khác nhau, kiểm thử authorization và key scope là bắt buộc theo hợp đồng. Cache hit có thể bỏ qua thân phương thức cache; không đặt mọi kiểm tra quyền chỉ ở phần thân bị bỏ qua đó.

## 17. Concurrency và lỗi Redis là phần mở rộng có chủ đích

Spring Cache trong cấu hình cơ sở không được xem là một distributed single-flight. Nhiều request cùng miss có thể cùng tải nguồn.

Một bài mở rộng có thể:

- Phát nhiều request trên hai instance cùng Redis.
- Đo số source calls và độ trễ khi key lạnh/hết hạn.
- Bổ sung cơ chế phối hợp nạp theo yêu cầu.
- Giới hạn tổng tải nguồn khi Redis gián đoạn.
- Kiểm tra timeout chưa rõ và lỗi cache sau khi nguồn đã trả dữ liệu.

`sync=true` cũng không nên được coi là một distributed lock mặc định cho mọi cache provider và writer. Muốn cam kết số loader, phải kiểm chứng phạm vi thực tế.

Khi Redis lỗi, chính sách fallback phải theo vai trò cache và năng lực nguồn. Nuốt mọi cache error có thể chuyển toàn bộ traffic sang database mà không có giới hạn, đồng thời che một triển khai serializer sai.

## 18. Quan sát metric theo đúng ý nghĩa

Một phiên chạy đơn giản có thể cho:

```text
10 lời gọi facade cho cùng ID tồn tại trước TTL
product.lookup count tăng 10 với outcome=found
product.source.lookups tăng 1 trong ca tuần tự không lỗi
```

Đây là bằng chứng đường cache đã giảm số attempt nguồn trong ca đó. Nó không tự là hit rate toàn hệ thống trong mọi điều kiện, vì còn có negative entry, lỗi, concurrency và các đường gọi khác.

Cần quan sát thêm:

- Positive/negative result và lỗi theo phạm vi.
- Độ trễ facade và nguồn khi miss.
- Cache hit/miss từ binding thực tế nếu đã đăng ký đúng.
- Lỗi get/put/evict/deserialize.
- Tải nguồn tăng sau clear, expiration hoặc Redis outage.

Không dùng tổng các Timer count của nhiều tầng như số request duy nhất. Một request có thể đi qua nhiều meter, còn source attempt có thể xảy ra nhiều lần nếu retry.

## 19. Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
|---|---|
| Cấu hình kết nối | Test lấy host/mapped port từ Redis container |
| Proxy tham gia | Gọi bean Spring qua facade, không tạo service bằng new |
| Serializer đúng | Readback JSON và kiểu Redis theo namespace đã định |
| Positive cache | Hai lần đọc tuần tự, một lần tải nguồn |
| Negative cache | Không tồn tại được lưu tạm, không cần tải nguồn mỗi lần |
| TTL theo kết quả | Dương/âm có hạn khác nhau, expiration được poll với deadline |
| Invalidation | Evict qua proxy làm lần đọc sau tải dữ liệu mới |
| Lỗi nguồn | Không tạo ABSENT và có metric error |
| Metrics | So delta tổng facade với source attempts đúng ý nghĩa |
| Isolation | Key riêng, cleanup phạm vi nhỏ, lifecycle context/container rõ |
| Giới hạn | Nêu rõ chưa chứng minh transaction, stampede toàn cụm hoặc failover |

Không cần thêm nhiều test lặp lại cùng một đường chỉ để tăng số lượng. Mỗi test nên bảo vệ một hợp đồng mà test khác chưa chứng minh, đặc biệt ở ranh giới Spring, byte và Redis thật.

Một tích hợp cache đáng tin cậy có thể giải thích được dữ liệu nào đang lưu, khi nào nó hết hạn, nguồn được gọi bao nhiêu lần và lỗi nào còn được nhìn thấy. Khi cache, metrics và test cùng phản ánh một hợp đồng như vậy, ứng dụng Spring Boot vừa dễ vận hành hơn vừa tránh những kết luận sai từ một cache hit hoặc một suite xanh đơn thuần.