# Cấu hình cache theo môi trường trong Spring Boot

> **Chương:** Tích hợp Spring  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Cấu hình đúng cache theo local, test, staging và production bằng Spring Boot profiles, Spring Cache, Caffeine và Redis; giữ hiệu năng, tính đúng đắn, độ mới, dung lượng và khả năng vận hành trong mọi môi trường.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cấu hình provider (Caffeine, Redis, NoOp), cấu hình chính sách (TTL, eviction, refresh, serializer) và hợp đồng dữ liệu (cache key, revision, invalidation).
2. Tổ chức `application.yml` và các file `application-{profile}.yml` để cấu hình đúng local, unit test, integration test, staging và production.
3. Hiểu phạm vi của `@EnableCaching`, `@Cacheable`, `CacheManager` và Spring Boot auto-configuration; tránh việc custom bean vô tình vô hiệu `spring.cache.type`.
4. Tách connection timeout, Redis command timeout, request deadline, source fallback và security/secret management.
5. Cấu hình TTL, cache names, key prefix, serializer, Caffeine memory budget và region-specific policy theo yêu cầu từng nhóm dữ liệu.
6. Test proxy caching, cache hit/miss, Redis serialization, invalidation sau DB commit, loader race và tính nhất quán xuyên JVM.
7. Đánh giá việc dùng Caffeine L1 kết hợp Redis L2 mà không coi `CompositeCacheManager` là một bộ cache hai tầng tự động.
8. Lập kế hoạch canary/rollback, metrics và kiểm thử sự cố khi thay provider hoặc thay cache policy.

## 1. Vì sao cấu hình cache phải khác nhau theo môi trường?

Một service Spring Boot đọc danh mục sản phẩm qua một method:

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSummary read(
        String tenantId,
        String productId,
        String locale) {
    return repository.load(tenantId, productId, locale);
}
```

Cùng method này có thể trải qua những đường xử lý rất khác:

- **Local:** Caffeine trong một JVM; hit không có network Redis.
- **Unit test:** NoOp CacheManager, mỗi lần gọi method đều thực hiện logic nguồn.
- **Integration test:** Redis cô lập để kiểm tra key prefix, TTL, serializer và exception path.
- **Staging:** Redis topology gần giống production, dùng để chạy benchmark và fault tests.
- **Production:** nhiều JVM, Redis HA/Cluster hoặc Caffeine L1 + Redis L2, có giới hạn tải và yêu cầu stale rõ ràng.

Sự khác nhau không chỉ ảnh hưởng latency. Ví dụ:

1. Key local thiếu tenant có thể không lộ lỗi vì developer chỉ dùng một tenant.
2. Production phục vụ nhiều tenant, cùng key gây trả nhầm dữ liệu.
3. Unit test dùng NoOp có thể luôn đọc DB và không phát hiện key sai.
4. Staging dùng serializer khác production có thể khiến value deserialize lỗi khi rolling upgrade.
5. Production dùng TTL 15 phút nhưng DB commit cứ 30 giây, dẫn đến dữ liệu cũ.
6. Redis timeout bị hiểu là cache miss, làm tất cả requests dồn xuống DB trong outage.

**Mục tiêu là thay đổi cơ chế lưu cache theo môi trường nhưng không thay đổi những ràng buộc correctness và security của nghiệp vụ.**

## 2. Ba lớp quyết định cấu hình

| Lớp | Câu hỏi phải trả lời | Có thể khác giữa môi trường? |
| --- | --- | --- |
| **Hợp đồng dữ liệu** | Key chứa gì? Value có revision? Ai là nguồn có thẩm quyền? Khi nào cần invalidate? | Không tùy tiện; mọi thay đổi phải có migration |
| **Chính sách cache** | TTL, maximumSize/Weight, refresh, negative cache, stale fallback, timeout | Có, nhưng phải giữ các SLO bắt buộc |
| **Triển khai** | Caffeine/Redis, endpoint, cluster nodes, TLS/ACL, pool, client options | Có, theo hạ tầng và năng lực vận hành |

Một quy tắc quan trọng: `spring.cache.redis.time-to-live=2m` chỉ đặt vòng đời cache Redis theo provider; nó không xác định source revision hoặc bảo đảm không trả kết quả cũ hơn một DB commit vừa xảy ra.

```mermaid
flowchart TD
    A["API request"] --> B["Spring caching proxy / Read coordinator"]
    B --> C{"Provider/config của môi trường"}
    C --> D["Caffeine local"]
    C --> E["Redis remote"]
    C --> F["NoOp test"]
    D --> G["DB/upstream khi miss"]
    E --> G
    F --> G
    H["Cache key, revision và source contract"] --> B
    I["Profiles, typed properties, TLS/timeout"] --> C
```

## 3. Ma trận lựa chọn theo môi trường

| Môi trường | Lựa chọn khởi đầu | Lý do | Cần kiểm chứng |
| --- | --- | --- | --- |
| Local | Caffeine nhỏ | Nhanh, ít phụ thuộc | Key scope, TTL, mutable object |
| Unit test | NoOp/fake | Logic nghiệp vụ ổn định | Không thay thế test cache thật |
| Integration test | Redis container | Đúng network/serialization/TTL | Cô lập và test proxy |
| Staging | Redis/Cluster tương đồng prod | Test load, failover, rollout | Namespace và credentials riêng |
| Production | Caffeine/Redis/HA/Cluster/hybrid được đo | Đáp ứng SLO và capacity | Source freshness, cost, p99, outage |

Đây chỉ là ma trận để bắt đầu thảo luận. Nếu service production chỉ dùng một JVM với hotset nhỏ, Caffeine local-only có thể là lựa chọn tối ưu. Nếu local cần kiểm tra Redis Lua hoặc hash slot, một Redis container local là cần thiết.

**Không biến số lượng pod thành tiêu chí duy nhất để chọn Redis Cluster.** Cần sharding khi memory/throughput của một primary là bottleneck thực sự và key distribution cho phép tăng trưởng.

## 4. Spring Cache abstraction: ai xử lý việc gì?

Spring Cache cung cấp annotation và interface, chẳng hạn:

- `@Cacheable`: tìm cache trước; khi hit hợp lệ, method nguồn có thể không chạy.
- `@CachePut`: chạy method rồi put kết quả theo advice.
- `@CacheEvict`: xóa mapping theo key hoặc theo scope được khai báo.
- `CacheManager`: tìm và cung cấp cache theo tên.
- `Cache`: abstraction của lookup, put, evict, get-with-loader.

Provider thực mới quyết định:

- Nơi lưu và network.
- TTL/expiry, eviction/admission, capacity.
- Serialization và schema.
- Đồng thời/sync semantics.
- Xử lý null, lỗi và refresh.
- Phạm vi local JVM hay nhiều JVM.

**Spring Cache không tự tạo transaction chung với DB, không tự gửi invalidate tới mọi pod và không tự bảo đảm read-your-writes.**

### @EnableCaching

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheFeatureConfiguration {
}
```

Annotation này bật caching advice. Khi dùng Spring AOP proxy mode thông dụng, method cần được gọi qua proxy; self-invocation như `this.read(...)` có thể bỏ qua caching advice.

## 5. Spring Boot auto-configuration và spring.cache.type

Trong hệ thống dùng Spring Boot cache auto-configuration, các thuộc tính thường gặp:

```yaml
spring:
  cache:
    type: caffeine
```

hoặc:

```yaml
spring:
  cache:
    type: redis
```

hoặc:

```yaml
spring:
  cache:
    type: none
```

| Type | Hành vi định hướng | Cạm bẫy |
| --- | --- | --- |
| `caffeine` | Cache trong heap của JVM | Không chia sẻ giữa các pod |
| `redis` | Cache sử dụng Redis ConnectionFactory | Redis network, serializer/TTL, outage |
| `none` | NoOp CacheManager | Unit test không thấy lỗi cache key/invalidation |

**Quan trọng:** nếu ứng dụng đã tự khai báo một `CacheManager` bean, Spring Boot auto-configuration có thể back off, và việc đổi `spring.cache.type` không tự thay bean custom đó. Tương tự, có Redis dependency trên classpath không đủ để khẳng định toàn bộ cache annotation chắc chắn dùng Redis.

### Chọn một nguồn sự thật

Có hai chiến lược hợp lệ:

1. **Auto-config thuần:** dùng `spring.cache.type` và provider properties khi nhu cầu đơn giản.
2. **Custom CacheManager:** quản lý bean bằng `@Profile` hoặc `@ConditionalOnProperty` khi cần per-region policy/serialization phức tạp.

Không phối hợp mơ hồ cả hai rồi đoán manager được chọn theo thứ tự classpath.

## 6. Tổ chức application.yml và profile-specific files

Một layout thông dụng:

```text
src/main/resources/
    application.yml
    application-local.yml
    application-staging.yml
    application-prod.yml

src/test/resources/
    application-test.yml
    application-redis-it.yml
```

- File chung giữ các default không gây rủi ro.
- File theo profile chỉ override những giá trị phù hợp môi trường.
- Deployment chọn profile qua environment/CLI/external config.
- Unit và integration test chủ động chọn profile riêng.
- Nhiều profile cùng active có thể làm properties hoặc bean conditions xung đột; cần validate.

Ví dụ chạy local:

```bash
java -jar product-service.jar --spring.profiles.active=local
```

Ví dụ deployment:

```text
SPRING_PROFILES_ACTIVE=prod
```

Đừng đặt `spring.profiles.active=prod` vào chính file `application-prod.yml` để tự kích hoạt nó. Trong Spring Boot hiện đại, activation/profile-specific config phải được khai báo theo cú pháp và vị trí hợp lệ.

## 7. Cấu hình chung an toàn trong application.yml

```yaml
spring:
  application:
    name: product-service
  cache:
    cache-names:
      - productSummary
      - tenantConfig

app:
  cache:
    schema-version: v3
    product-max-staleness: 30s
    config-max-staleness: 10m
```

Những thuộc tính `app.cache.*` là **custom application properties**, Spring Boot không tự diễn giải chúng thành TTL hay revision rule. Cần bean đọc properties và thực thi policy.

Ví dụ:

- `schema-version` ảnh hưởng key/value format.
- `product-max-staleness` là giới hạn nghiệp vụ từ source commit nếu hệ thống thực sự đo/áp được.
- `config-max-staleness` không nhất thiết là Redis TTL.

**Không công bố giới hạn stale 30 giây chỉ vì một property tên như vậy tồn tại.** Phải có kiểm tra source revision, invalidation, expiry và fault handling bảo đảm đường đọc tuân thủ.

## 8. application-local.yml: Caffeine có giới hạn

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productSummary
      - tenantConfig
    caffeine:
      spec: maximumSize=2000,expireAfterWrite=30s,recordStats
```

Giải thích:

- `maximumSize` giới hạn số entry theo chính sách Caffeine, không phải chính xác bytes trên heap.
- `expireAfterWrite` là thời gian sống từ lúc cache ghi thành công; không phải giới hạn staleness tính từ DB commit.
- `recordStats` bật thống kê trên cache được cấu hình đúng.
- Một spec chung có thể được áp cho cả hai cache regions.

Nếu `productSummary` cần TTL 30 giây còn `tenantConfig` cần 15 phút, **một Caffeine spec chung chưa đủ**. Phải đăng ký cache regions riêng hoặc custom CacheManager phù hợp.

### Không tạo cache theo request

```java
// Không dùng để chia sẻ cache giữa các request:
public ProductSummary read(ProductKey key) {
    var cache = Caffeine.newBuilder().maximumSize(1000).build();
    return cache.get(key, repository::load);
}
```

Đoạn trên tạo cache mới mỗi lượt gọi; cache có thể thread-safe nhưng hầu như không tái sử dụng data. Hãy dùng singleton bean/CacheManager có vòng đời rõ.

## 9. application-test.yml: NoOp có ích nhưng dễ che lỗi

```yaml
spring:
  cache:
    type: none
```

NoOp giúp test business method mà không bị kết quả cache từ lời gọi trước che khuất. Nhưng nó không kiểm tra:

- Tên/format key thiếu tenant hoặc locale.
- Hit/miss chính xác.
- TTL/eviction.
- Redis serialization/deserialization.
- `@CacheEvict` hoặc `@CachePut`.
- Concurrent load/single-flight.
- Cross-instance invalidation.

**Cần tách unit tests dùng NoOp và integration tests dùng cache thật.** Nếu custom CacheManager bean còn được tạo trong test, `spring.cache.type=none` có thể không đổi được provider. Assert manager thực tế trong Spring context, thay vì chỉ đọc property.

## 10. application-staging.yml: Redis cô lập

```yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 2m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "staging:product-service:v3:"
  data:
    redis:
      host: ${STAGING_REDIS_HOST}
      port: ${STAGING_REDIS_PORT:6379}
      connect-timeout: 1s
      timeout: 250ms
```

Ví dụ dùng namespace `spring.data.redis` của các phiên bản Spring Boot tương ứng. **Phải đối chiếu metadata cấu hình với đúng phiên bản đang dùng**; một số phiên bản cũ dùng namespace khác và TLS/client options cũng có thể khác.

Staging nên có:

1. Redis riêng hoặc vùng hạ tầng cô lập bằng network/ACL/credential.
2. Key prefix có environment, service và schema version.
3. Serializer tương ứng với production.
4. TTL/timeout gần production nếu muốn test performance/freshness.
5. Monitoring Redis commands, timeout, source fallback và stale age.
6. Fault injection có kiểm soát, không ảnh hưởng production.

Chỉ đặt prefix `staging:` trên cùng Redis production **không phải biện pháp cô lập bảo mật đủ mạnh**.

## 11. application-prod.yml: Redis có deadline và bảo mật

```yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 2m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "prod:product-service:v3:"
  data:
    redis:
      host: ${PROD_REDIS_HOST}
      port: ${PROD_REDIS_PORT}
      username: ${PROD_REDIS_USERNAME}
      password: ${PROD_REDIS_PASSWORD}
      connect-timeout: 1s
      timeout: 250ms
      ssl:
        enabled: true
```

Các variables được cấp lúc triển khai; credentials **không được commit vào repository**. TLS/ACL/cert/endpoint phải phù hợp managed provider, và property keys phải được xác minh theo Spring Boot version.

Đây là ví dụ cấu hình **Redis provider đơn giản**, chưa bao gồm:

- Per-region TTL khác nhau.
- Revision fencing, invalidation sau DB commit.
- Một L1 Caffeine đứng trước Redis.
- Retry/circuit breaker/source load budget.
- Bảo đảm Redis Cluster/Sentinel đã được cấu hình.
- Value serializer an toàn cho rolling deployment.
- SLO stale từ database.

**Đừng coi một YAML hợp lệ là bằng chứng kiến trúc cache đã đúng.**

## 12. Cluster, HA và standalone phải được phân biệt

| Redis topology | Nhu cầu chính | Điều cần kiểm tra |
| --- | --- | --- |
| Standalone | Shared cache một primary | Capacity, endpoint, restart policy |
| Primary–replica + Sentinel | HA/discovery/failover | Client Sentinel-aware, async replication |
| Managed Redis HA | HA có dịch vụ quản lý | Provider failover/endpoint/TLS policy |
| Redis Cluster | Shard theo 16.384 hash slots | Slot routing, MOVED/ASK, multi-key constraints |

Ví dụ cấu hình Cluster theo hình thức Spring Boot:

```yaml
spring:
  cache:
    type: redis
  data:
    redis:
      cluster:
        nodes:
          - ${REDIS_NODE_1}
          - ${REDIS_NODE_2}
          - ${REDIS_NODE_3}
      connect-timeout: 1s
      timeout: 250ms
```

Giá trị env vars là host:port của seed nodes. Redis server **phải thực sự đang chạy Cluster** với slot ownership và network addressing đúng; chỉ khai báo seed nodes trên client không chuyển standalone thành Cluster.

Replica chỉ nhân bản dataset của primary; nó không tự tăng logical keyspace. Nếu ứng dụng chỉ cần HA cho dataset vừa một primary, Redis HA có thể phù hợp hơn Cluster. **Sharding không chữa được một hot key duy nhất** và không làm transaction DB + cache thành atomic.


## 13. Secrets, TLS và quyền truy cập theo môi trường

Không lưu password thật trong file nguồn:

```yaml
# Anti-pattern: không commit credentials vào YAML.
spring:
  data:
    redis:
      password: "production-password-here"
```

Dùng secret manager/Kubernetes Secret/Vault và quy trình rotation phù hợp. Secret có thể được expose qua environment variables hoặc mounted files, nhưng vẫn phải giới hạn quyền đọc và tránh log.

Những biện pháp cần có:

1. Local/test không dùng Redis production.
2. Staging và production có ACL credentials khác nhau.
3. Kết nối phải dùng TLS đúng yêu cầu, kiểm tra certificate và hostname; không tắt verification để tránh lỗi test.
4. Network policies/security groups chỉ cho workload được phép tới Redis.
5. Không log Redis URI nếu có password, raw key/value có thông tin nhạy cảm hoặc token.
6. Đổi secret phải tính tới connection pooling/reconnect và rolling restart.
7. Key prefix chỉ là namespace, **không phải hàng rào bảo mật** nếu ACL vẫn cho phép đọc key khác.
8. Cần kiểm tra liệu dữ liệu cache có cần encryption at rest/retention/persistence theo chính sách của tổ chức.

Không đặt fallback kiểu `${PROD_REDIS_HOST:localhost}` trong production nếu điều đó làm lỗi config bị che; thiếu host phải fail fast khi dịch vụ yêu cầu Redis.

## 14. Property precedence: file có thể bị override

Spring Boot đọc cấu hình từ nhiều nguồn, như packaged YAML, external config, environment variables, command-line arguments và test property sources. Nguồn ưu tiên cao có thể ghi đè cấu hình trong `application-prod.yml`.

Ví dụ:

```text
application-prod.yml:
  spring.data.redis.timeout = 250ms

Environment:
  SPRING_DATA_REDIS_TIMEOUT = 100ms

CLI:
  --spring.data.redis.timeout=80ms
```

Trong nhiều cấu hình Boot thông dụng, CLI thắng environment, environment thắng packaged file; nhưng thứ tự chi tiết còn phụ thuộc Config Data imports và cơ chế triển khai. **Đo/kiểm chứng effective configuration khi startup**, không chỉ review YAML trong Git.

Một số anti-pattern:

- Cùng lúc bật `local,prod` và nhận hai bean CacheManager.
- Dùng một property name cho nhiều mục đích (ví dụ `timeout` bị hiểu nhầm là TTL).
- Đặt `spring.profiles.active` trong profile-specific document.
- Override schema version mà không thay key namespace.
- Dùng external config động nhưng cache instance vẫn giữ TTL cũ từ lúc khởi tạo.
- Copy credentials/staging endpoint sang production bằng template deployment.

**Startup validation:** kiểm tra active profiles, CacheManager type, cache region names, TTL hợp lệ, namespace và Redis mode. Không log secrets.

## 15. Typed application policy với @ConfigurationProperties

Thay vì rải hardcoded TTL trong nhiều bean, có thể dùng một object cấu hình:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record CachePolicyProperties(
    Duration productTtl,
    Duration tenantConfigTtl,
    long localMaximumEntries,
    Duration maximumAllowedStaleness
) {}
```

Đăng ký với Spring:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(CachePolicyProperties.class)
public class CachePolicyRegistration {}
```

Và dữ liệu:

```yaml
app:
  cache:
    product-ttl: 30s
    tenant-config-ttl: 15m
    local-maximum-entries: 20000
    maximum-allowed-staleness: 30s
```

**Lưu ý bắt buộc:** `app.cache.*` là custom properties. Chúng **không tự điều khiển** Caffeine/Redis khi chưa có config bean tiêu thụ các giá trị này.

Nên kiểm tra tại startup hoặc dùng Bean Validation:

- TTL lớn hơn 0 và không vượt ranh giới được cấp phép.
- Max entries/weight có giới hạn.
- Production namespace không rỗng.
- Không có hai môi trường xung đột cùng active.
- Region quan trọng đã đăng ký và có source policy.
- Những profile cần Redis có endpoint/credentials phù hợp.

Một bean typed giúp hệ thống dễ test, nhưng không tự thay đổi provider nếu không có selection logic rõ ràng.

## 16. Auto-config hay custom CacheManager?

**Auto-configuration** hợp lý nếu:

- Mỗi môi trường có một provider.
- Tất cả cache regions có thể dùng chung TTL/eviction config.
- Không cần value serializer đặc biệt hoặc chính sách theo từng region.
- Không cần cache hai tầng.

**Custom CacheManager** thường cần nếu:

- `productSummary` có TTL 30 giây, `tenantConfig` TTL 15 phút.
- Các cached value dùng serializer/schema khác nhau.
- Có key prefix theo environment/service/version.
- Muốn từ chối cache name không được khai báo.
- Caffeine regions có size/weight/refresh khác nhau.
- Cần multi-level coordinator hoặc read guard đặc biệt.

**Nguyên tắc:** chỉ có một cơ chế chính chọn cache provider. Nếu tạo RedisCacheManager bean vô điều kiện trong code, việc thêm `spring.cache.type=caffeine` vào local YAML có thể không làm local dùng Caffeine.

Có thể điều kiện hóa custom beans:

```java
@Configuration
@EnableCaching
public class CacheSelectionConfiguration {

    @Bean
    @Profile("local")
    CacheManager localCacheManager() {
        return buildCaffeineManager();
    }

    @Bean
    @Profile({"staging", "prod"})
    CacheManager remoteCacheManager(
            RedisConnectionFactory connectionFactory) {
        return buildRedisManager(connectionFactory);
    }
}
```

Đây là **khung code kiến trúc**: hai builder methods do ứng dụng triển khai. Cần import đầy đủ khi dùng thực, và phải kiểm tra behavior khi không có profile hoặc nhiều profiles. Nếu muốn test NoOp bằng `spring.cache.type=none`, test phải đảm bảo custom beans không ghi đè lựa chọn đó.

Có thể dùng `@ConditionalOnProperty(prefix="app.cache", name="provider", havingValue="redis")` thay cho profile, nhưng vẫn cần validation cấm hai provider đồng thời.

## 17. RedisCacheManager: TTL và prefix theo cache region

Một property global:

```yaml
spring:
  cache:
    redis:
      time-to-live: 5m
```

không đủ nếu mỗi region cần TTL khác. Ví dụ cấu hình RedisCacheManager trực tiếp:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
public CacheManager cacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration base =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .disableCachingNullValues()
            .computePrefixWith(name ->
                "prod:product-service:v3:" + name + "::");

    Map<String, RedisCacheConfiguration> regions = Map.of(
        "productSummary",
        base.entryTtl(Duration.ofSeconds(30)),
        "tenantConfig",
        base.entryTtl(Duration.ofMinutes(15))
    );

    return RedisCacheManager.builder(factory)
        .cacheDefaults(base)
        .withInitialCacheConfigurations(regions)
        .disableCreateOnMissingCache()
        .build();
}
```

Code này minh họa cách **gắn policy khác nhau theo region**, không phải cấu hình production đầy đủ. Nó chưa chọn value serializer hoặc inject prefix qua properties.

**Production phải bổ sung:** typed serializer với schema/version phù hợp; không nên tin tưởng Java native serialization mặc định khi có dữ liệu không đáng tin. Kiểm tra các builder APIs theo Spring Data Redis version của dự án.

Các lỗi thường gặp:

- Hardcode `prod` rồi để bean này chạy ở staging.
- Một region bị typo, manager tự tạo cache với TTL mặc định không mong muốn.
- Một phương thức `@Cacheable` ghi value type khác vào cùng region.
- Đặt TTL quá dài cho dữ liệu nguồn cập nhật thường xuyên.
- Dùng value serializer hỗ trợ dynamic polymorphic types không có allowlist.
- Quên kiểm tra Redis key prefix khi rolling schema upgrade.

### TTL không là freshness SLO

Một Redis cache value vừa ghi có TTL 5 phút nhưng DB commit revision mới sau 1 giây vẫn có thể phục vụ bản cũ khi invalidation trễ. Redis TTL chỉ giới hạn tuổi từ cache write **theo các giả định về đường nạp**, không chứng minh source không đổi.

## 18. Caffeine: mỗi cache region có thể cần policy khác nhau

Nếu local/prod L1 có nhiều data types, một Caffeine spec chung không phải lúc nào phù hợp.

Ví dụ custom caches:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager caffeineManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
        "productSummary",
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build()
    );

    manager.registerCustomCache(
        "tenantConfig",
        Caffeine.newBuilder()
            .maximumSize(500)
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats()
            .build()
    );
    return manager;
}
```

Đoạn code cần Spring Framework version hỗ trợ `registerCustomCache`. Nếu API khác trong version của dự án, dùng cách registration tương ứng đã được xác minh.

Nhớ rằng:

- `maximumSize` là số entry, không phải chính xác RAM bytes.
- `maximumWeight`/`weigher` hữu ích khi các value có kích thước chênh lệch, nhưng weight chỉ là ước lượng.
- `refreshAfterWrite` yêu cầu loading cache/loader phù hợp; không phải cron tự refresh.
- Caffeine trong một JVM không được chia sẻ giữa 12 pods.
- Một object cached mutable có thể bị nhiều thread sửa dù map container thread-safe.

Nếu đã khai báo custom CaffeineCacheManager bean, đừng kỳ vọng Spring Boot `spring.cache.caffeine.spec` tự override mọi custom cache bạn tự register.

## 19. Key prefix và phạm vi tenant: đúng hơn là ngắn

Một định dạng logic nên biểu diễn những input làm thay đổi kết quả:

```text
{environment}:{service}:{keySchema}:{cacheRegion}:{tenant}:{id}:{locale}

prod:product-service:v3:productSummary:t42:p17:vi-VN
```

Spring Redis cache có cơ chế prefix theo cache name; cấu hình custom prefix cần tránh lặp tên region hoặc tạo khóa không tương thích giữa releases.

| Thành phần | Vai trò |
| --- | --- |
| Environment | Namespace vận hành, không thay network isolation |
| Service | Tách keys giữa các hệ thống |
| Key schema version | Chuyển format key/inputs |
| Cache region | Policy và value type |
| Tenant | Chặn trả dữ liệu tenant khác |
| Locale/currency | Tách các biến thể nội dung |
| Permission scope | Nếu kết quả phụ thuộc quyền truy cập |
| Source revision | Metadata về bản ghi nguồn, không thay key schema |

Ví dụ SpEL:

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSummary find(String tenantId, String productId,
                           String locale) {
    return repository.load(tenantId, productId, locale);
}
```

**Một lỗi thiếu tenant trong key có thể gây rò dữ liệu xuyên tenant**. TTL ngắn hoặc Redis Cluster không sửa lỗi identity này. Không cache token/PII dưới dạng raw key hoặc log nếu không cần.

## 20. Serializer: Caffeine object khác Redis bytes

Trong Caffeine, app có thể giữ reference tới một DTO Java. Với Redis, dữ liệu qua network phải được serialize, nên cần chính sách rõ:

- Payload schema/version.
- Java record/class compatibility.
- Trường mới/xóa/đổi tên.
- Decimal precision, timestamp/timezone, null/missing.
- Type metadata và deserialization security.
- Dữ liệu được đọc bởi nhiều phiên bản ứng dụng lúc rolling deploy.
- Memory/network size và CPU để encode/decode.

**Không dựa vào default serializer mà chưa biết nó là gì.** Với Spring Data Redis, native Java serialization có thể là default trong một số config, nhưng không phù hợp khi payload không đáng tin, kém linh hoạt cho cross-version migration và có rủi ro bảo mật.

Một lựa chọn là JSON/binary theo schema cụ thể, kiểu DTO allowlist, có `schemaVersion` trong envelope và version trong key namespace. Tránh bật polymorphic deserialization tùy tiện.

### Lịch sử migration

```text
Code A đọc key v2, value DTO v2
Code B đọc key v3, value DTO v3

Trong rolling deploy:
  A và B có thể cùng tồn tại.
Sau rollback:
  A vẫn phải có đường đọc hợp lệ.
```

Nếu cùng key `productSummary:t42:p17` chứa value type mới không tương thích, pods cũ có thể deserialize lỗi. Dùng versioned key schema, backward-compatible serializer hoặc migration có kiểm soát.

**Deserialize error khác NOT_FOUND**. Không cache exception thành negative lookup.

## 21. @Cacheable, @CachePut, @CacheEvict và tính đúng đắn

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary read(String tenantId, String id) { ... }

@CachePut(cacheNames = "productSummary",
          key = "#result.tenantId + ':' + #result.id")
public ProductSummary updateAndReturn(...) { ... }

@CacheEvict(cacheNames = "productSummary",
            key = "#tenantId + ':' + #id")
public void invalidate(String tenantId, String id) { ... }
```

Ví dụ chỉ mô tả annotation semantics, không phải triển khai transaction hoàn chỉnh.

- `@Cacheable` có thể không gọi method khi hit.
- `@CachePut` chạy method rồi đưa kết quả vào cache.
- `@CacheEvict` xóa mapping theo key/cache.
- Với các method update, key giữa read/update/delete phải cùng format.
- Với transaction DB, cache update có thể chạy không đúng thứ tự commit nếu không thiết kế advisor/transaction boundary rõ.
- Một failed Redis evict sau DB commit có thể để bản cũ tồn tại.
- Một loader đang chạy có thể put revision cũ sau invalidation.

**Không dùng @CachePut/@CacheEvict như bằng chứng DB+Redis là một ACID transaction.**

## 22. After-commit invalidation: cần tính đến durability

Một cách thể hiện ý định invalidate sau DB commit:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidator {
    private final ProductCachePort cache;

    public ProductCacheInvalidator(ProductCachePort cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.productId());
    }
}
```

Giả định event được publish đúng trong transaction, ProductCachePort và ProductChanged do ứng dụng định nghĩa.

**Hạn chế:**

- JVM crash giữa DB commit và listener → event/invalidation có thể mất.
- Listener local không tự notify mọi JVM khác.
- Consumer có thể nhận event trùng/đảo thứ tự.
- Loader cũ đã đọc rev10 vẫn có thể hoàn tất sau commit rev11.
- Redis cache và DB vẫn là hai hệ thống trạng thái riêng biệt.

Với nghiệp vụ cần bảo đảm không mất event, dùng transactional outbox/consumer idempotent có retry, source revision/generation và khả năng reconcile. Outbox không tự giải quyết mọi race nếu cache population vẫn `SET` mù.

## 23. sync=true không tự là distributed single-flight

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductSummary read(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

`sync=true` yêu cầu cache provider phối hợp concurrent misses theo key theo khả năng API. Caffeine có thể gom loaders cùng key trong **một cache instance**.

Nó không tự:

- Gom cold miss của cùng key giữa 10 pods.
- Giới hạn 10.000 **key khác nhau** cùng miss.
- Bảo vệ source khi Redis outage.
- Ngăn loader cũ put dữ liệu thấp hơn source revision.
- Tạo lock phân tán cho Redis-backed CacheManager trong mọi cấu hình.

**Tách per-key coalescing và global source-load budget**. Một cơ chế chỉ giảm duplicate loads cùng key, cơ chế kia ngăn DB bị quá tải bởi nhiều key hoặc nhiều instances.

## 24. L1 Caffeine + L2 Redis không tự có qua CompositeCacheManager

Một cấu hình nhiều managers:

```java
new CompositeCacheManager(caffeineManager, redisManager);
```

không tự tạo read pipeline:

```text
Caffeine MISS -> Redis HIT -> populate Caffeine -> return
```

`CompositeCacheManager` về cơ bản chọn/delegate cache theo tên và thứ tự providers. Muốn L1→L2 thật cần read coordinator/custom cache adapter được kiểm thử.

Một đường đọc hợp lý:

```mermaid
flowchart TD
    A["Read(key, minRevision)"] --> B{"L1 Caffeine hợp lệ?"}
    B -- "Có" --> Z["Return"]
    B -- "Không" --> C{"Redis L2 hợp lệ?"}
    C -- "Có" --> D["Populate L1 với deadline/version phù hợp"]
    D --> Z
    C -- "MISS" --> E["DB load trong source budget"]
    C -- "ERROR" --> F["Fallback có giới hạn hoặc fail fast"]
    E --> G["Version-aware publish"]
    G --> Z
    F --> H["Không biến ERROR thành NOT_FOUND"]
```

Những điểm cần giải quyết trước triển khai:

1. L1 và L2 có TTL khác nhau, không tự truyền remaining TTL.
2. Caffeine ở nhiều JVM không tự nhận Redis invalidation.
3. Redis replica có thể lag dù L1 refill thành công.
4. DB publication delay có thể khiến cả hai tầng cùng stale.
5. Cache errors phải phân biệt MISS/STALE/ERROR.
6. Tất cả đường publish phải chống ghi lùi revision.
7. Khi L2 unavailable, không được đẩy toàn bộ traffic xuống DB không giới hạn.


## 25. TTL nhiều tầng: không cấp lại tuổi dữ liệu sai cách

Một kịch bản:

```text
t=0s   DB rev10, Redis L2 lưu rev10 với TTL 30s
t=1s   DB COMMIT rev11 nhưng invalidation đến trễ
t=28s  JVM A Caffeine L1 miss, GET Redis rev10 còn 2s TTL
t=28s  App vô tình cấp L1 TTL mới 60s cho rev10
t=30s  Redis rev10 hết hạn
t=70s  Caffeine A có thể vẫn hit rev10 nếu không có guard
```

Đây là vấn đề **kéo dài vòng đời một bản cũ xuyên các tầng**. Cần phân biệt:

- `cacheWrittenAt`: mốc của thao tác put tại tầng hiện hành.
- `remainingTtl`: thời gian còn lại tại tầng đã đọc.
- `sourceRevision`: phiên bản từ DB/upstream.
- `sourceUpdatedAt`: mốc update nguồn nếu đồng hồ đủ tin cậy.
- `minimumRevision`: ràng buộc caller yêu cầu.
- `maxStaleness`: policy nghiệp vụ sau source update.

Nếu cần giới hạn vòng đời từ L2, không tự reset full TTL L1 khi đọc Redis sắp hết hạn. Tuy nhiên, **remaining TTL Redis cũng không chứng minh DB chưa thay đổi**; read-your-writes và source freshness cần version/invalidation riêng.

Một TTL ngắn có thể giảm *thời gian tồn tại của mapping*, nhưng nếu loader lại lấy bản cũ từ replica DB/Redis và gia hạn TTL, tuổi nguồn vẫn có thể vượt dự kiến.

## 26. Expiration và refresh của Caffeine không phải một cấu hình giống Redis

Một Caffeine loading cache có thể dùng:

```java
LoadingCache<ProductKey, ProductSummary> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .build(repository::load);
```

Phân biệt:

- `refreshAfterWrite`: entry đủ tuổi sẽ có thể refresh khi được truy cập hoặc trigger qua API; **không phải scheduled job làm mới mọi key**.
- `expireAfterWrite`: sau ngưỡng, entry không được dùng làm cache hit hợp lệ theo policy.
- `expireAfterAccess`: expiry do idle; một hot key được đọc liên tục không tự nạp source mới chỉ nhờ access expiry.
- Refresh có thể phục vụ bản cũ trong lúc source load, nếu bản đó còn hợp lệ theo policy.
- Refresh lỗi không có nghĩa được cấp lại TTL cho bản cũ mãi mãi.
- Đường refresh phải có executor/source budget và version guard.

Spring Cache annotation `@Cacheable` **không tự tạo LoadingCache** chỉ vì có `spring.cache.caffeine.spec=refreshAfterWrite=...`. Cần loader/provider integration phù hợp và test trên phiên bản Spring/Caffeine thực.

**Không áp refresh cùng một cách cho dữ liệu hiển thị và quyết định giao dịch.** Trả stale khi refresh có thể làm p99 đẹp hơn nhưng vi phạm freshness contract của dữ liệu quan trọng.

## 27. Redis connection timeout không phải command timeout

Một request có thể mất thời gian ở:

1. DNS/TCP/TLS connection establishment.
2. Pool acquisition (nếu dùng borrowed connection).
3. Redis command request/response.
4. Serialization/deserialization.
5. App queue/executor.
6. Source fallback.
7. Response mapping.

```text
HTTP deadline: 350ms
  Parse + auth:          25ms
  Pool wait (nếu có):   25ms
  Redis GET:            90ms
  DB fallback:         150ms
  Response + margin:    60ms
  --------------------------
  Tổng minh họa:       350ms
```

Đây là **ngân sách xử lý một tuyến** chứ không phải năm timeout độc lập. Mỗi bước phải dùng **thời gian deadline còn lại**. Không khởi chạy DB fallback 150 ms khi caller chỉ còn 20 ms.

### Lettuce và Jedis khác nhau

- Lettuce thường cho regular commands multiplex qua shared native connection; không nhất thiết phải pool một connection cho mỗi HTTP thread.
- Jedis synchronous API thông dụng dùng borrowed connection từ pool và cần trả bằng try-with-resources.
- Pool acquire timeout khác Redis command timeout.
- Redis server idle-client timeout khác client GET timeout.
- Redis Cluster có topology/redirect; một GET có thể phải đổi node.
- TLS và reconnect storm cần budget và monitor riêng.

**Không tăng pool size hoặc timeout mù quáng khi p99 tăng.** Nếu Redis đang CPU/network saturated, tăng concurrent work có thể làm lỗi nặng hơn.

## 28. Redis error khác cache miss: phải bảo vệ DB fallback

Một Redis GET có thể trả:

| Kết quả | Ý nghĩa | Xử lý |
| --- | --- | --- |
| Hit hợp lệ | Value tồn tại, đúng schema/revision | Trả hoặc populate L1 |
| Miss | Key thật sự vắng/expired | Cho phép source load trong budget |
| Stale | Có value, revision thấp | Fallback primary/source theo minRevision |
| Timeout | Không biết GET có trả đúng được không | Đường lỗi/circuit breaker, không giả 404 |
| Deserialize error | Payload không tương thích/hỏng | Bypass/repair có giới hạn, alert |
| Connection failure | Redis unavailable | L1 hợp lệ, bounded source fallback hoặc fail fast |
| Negative hit hợp lệ | Nguồn đã xác nhận không tồn tại | Trả 404 trong scope/TTL phù hợp |

Giả sử:

- 20.000 API lookups/s.
- Caffeine L1 hit 75%.
- Redis L2 hit 92% trong số L1 misses.

Khi bình thường:

\[
Q_{\mathrm{L2}}=20.000(1-0{,}75)=5.000/s
\]

\[
Q_{\mathrm{DB}}=5.000(1-0{,}92)=400/s
\]

Nếu Redis outage và toàn bộ 5.000 L1 misses/s rơi thẳng xuống DB, source load có thể tăng **12,5 lần**. Với DB chỉ chịu thêm 800 reads/s, toàn tuyến có thể sụp trước khi Redis phục hồi.

### Bảo vệ

- L1 valid hit vẫn phục vụ được.
- Circuit breaker và retry budget có giới hạn.
- Global/per-JVM/per-tenant source QPS budget.
- Per-key single-flight ở JVM, phối hợp thêm khi cần phân tán.
- Không retry Redis timeout vô hạn.
- Bounded queue và load shedding khi hết permit.
- Chỉ trả stale nếu nghiệp vụ cho phép.
- Dữ liệu nhạy cảm cần đọc nguồn đủ thẩm quyền hoặc fail closed.

**Không đổi profile Redis→NoOp làm biện pháp fallback sản xuất tự động** nếu chưa tính DB capacity.

## 29. Health, readiness và liveness: Redis lỗi chưa chắc phải restart JVM

Trong production, khi Redis outage:

- API không phụ thuộc cache có thể vẫn hoạt động.
- Caffeine L1 có thể tiếp tục hit một phần.
- Endpoint yêu cầu current revision có thể phải báo lỗi.
- Source DB có thể có một ngân sách fallback nhỏ.
- Restart pods hàng loạt sẽ làm L1 mất nóng và tạo thêm cold misses.

Nên phân biệt:

| Tín hiệu | Câu hỏi |
| --- | --- |
| **Liveness** | Process/JVM còn sống và có thể hoạt động không? |
| **Readiness** | Instance có đủ điều kiện nhận traffic đang định route không? |
| **Redis health** | Kết nối/command Redis có hoạt động đúng không? |
| **App degraded mode** | Chức năng nào vẫn an toàn khi Redis lỗi? |
| **Source health** | DB/upstream còn headroom cho fallback không? |

Spring Boot Actuator health indicators là công cụ hữu ích, nhưng **một Redis health check xanh không chứng minh cache data mới nhất** và một check đỏ không nhất thiết chứng minh JVM phải bị kill.

Thiết kế liveness/readiness theo hợp đồng dịch vụ thay vì phụ thuộc tất cả Redis PINGs vào liveness.

## 30. Metrics: quan sát từng tầng và cấu hình thực

| Nhóm | Metric hoặc dữ liệu | Mục đích |
| --- | --- | --- |
| Effective config | Active profiles, CacheManager type, cache regions | Biết runtime có đúng provider/policy |
| Caffeine | Hits/misses/load time/evictions | Đo local hiệu quả và memory pressure |
| Redis | GET/SET p95/p99, timeout, reconnect | Đo network/server costs |
| Pool | Active/idle/waiters/borrow time | Phân biệt pool exhausted với server chậm |
| Cluster | MOVED/ASK, slot owner, replication lag | Tìm topology changes |
| L1/L2 | Conditional hit rates | Biết bao nhiêu request thật sự vào Redis/DB |
| Source | DB QPS, query p99, connection pool | Giữ fallback trong budget |
| Consistency | Stale-served, revision rejected, event lag | Đo correctness |
| JVM | Heap/GC pause, allocation rate | Tác động L1 |
| API | Requests/s, p50/p95/p99, errors | SLO cuối cùng |

Không đưa Redis key, raw user ID, product ID hoặc token vào metric labels vì high cardinality/PII.

### Trace ví dụ

```text
HTTP GET /products/17    152ms
  Caffeine L1 lookup       0.2ms
  Redis pool wait          8ms
  Redis GET               90ms
  Decode/validation       7ms
  Source load              0ms (Redis hit)
  Map response            12ms
  Other/queue             34.8ms
```

Nếu Redis p99 tăng, có thể do pool, network, serialization, server CPU hoặc cluster redirects. **Không tăng TTL chỉ vì GET chậm** nếu nguyên nhân là connection setup/large payload.

## 31. Unit test dùng NoOp: nên kiểm tra điều gì?

Trong test business logic không phụ thuộc cache, có thể bật:

```java
@SpringBootTest
@ActiveProfiles("test")
class ProductBusinessTest {
    // Profile test cấu hình spring.cache.type=none
    // khi không có custom CacheManager can thiệp.

    @Test
    void businessLogicRunsIndependentlyOfCache() {
        // Assert kết quả nghiệp vụ từ repository fixture.
    }
}
```

Nên assert:

1. CacheManager thực tế là loại dự kiến trong test context.
2. Business method trả đúng khi không có hit.
3. Validation/authorization vẫn chạy theo đường method được cache.
4. Không có side effect dựa vào giả định method chỉ chạy một lần.
5. Test không kết nối hạ tầng production.

**Giới hạn:** NoOp không kiểm tra cache hit, key scope, eviction hoặc serialization. Đừng dùng nó như bằng chứng chức năng caching đã đúng.

## 32. Redis integration test với Testcontainers

Một khung JUnit 5 + Testcontainers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@ActiveProfiles("redis-it")
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
        registry.add("spring.cache.type", () -> "redis");
    }

    @Test
    void cacheRoundTripEvictionAndRevision() {
        // Gọi qua Spring proxy, source spy, CacheManager.
        // 1st call -> source, 2nd -> Redis hit.
        // UPDATE -> invalidate, then read correct revision.
    }
}
```

Đây là **test skeleton**, chưa có fixture/service assertions. Cần:

- Pin Redis image version/digest theo project, không để thay đổi không kiểm soát.
- Dependency Testcontainers/JUnit/Spring Boot tương thích.
- CacheManager/serializer/key prefix được config trong profile `redis-it`.
- Redis container được cô lập; cleanup keys theo namespace.
- Test thật hit/miss và invalidation qua Spring proxy.
- Test TTL bằng PTTL với margin, tránh sleep/flaky race.
- Nếu production là Redis Cluster, có thêm suite cluster/reshard/failover; một Redis container standalone không kiểm tra MOVED/ASK.

**Không dùng Redis production endpoint trong CI** dù chỉ để đọc key test.

## 33. Test Spring proxy và self-invocation

Một lỗi rất phổ biến:

```java
@Service
class ProductService {
    @Cacheable(cacheNames = "productSummary", key = "#id")
    ProductSummary read(String id) {
        return repository.load(id);
    }

    ProductSummary readInternally(String id) {
        return this.read(id); // Có thể bypass caching proxy.
    }
}
```

Ở Spring proxy mode thông dụng, method gọi qua `this` trong cùng bean không đi qua proxy, nên caching advice có thể không chạy. Test gọi trực tiếp một POJO cũng không kiểm tra advice.

Integration test nên:

1. Inject service từ Spring context.
2. Gọi method qua proxy từ một bean khác.
3. Đếm số repository loads lần thứ nhất/thứ hai.
4. Update/invalidate key qua đường proxy/event thật.
5. Kiểm tra kết quả revision sau write.
6. Test với key của hai tenants khác nhau để không bị trả chéo.

Không chỉ assert response đúng một lần; cache key bug có thể chỉ xuất hiện sau lần gọi thứ hai với input khác.

## 34. Test TTL: fake ticker của Caffeine không áp được Redis

Với Caffeine có thể kiểm soát thời gian trong unit test:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong now = new AtomicLong();
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(now::get)
    .expireAfterWrite(Duration.ofSeconds(10))
    .build();

cache.put("K", "V");
now.set(Duration.ofSeconds(9).toNanos());
// getIfPresent(K) là hit.
now.set(Duration.ofSeconds(10).toNanos());
// getIfPresent(K) không còn là hit hợp lệ.
```

Redis TTL do Redis server quản lý nên không thể dùng `ticker` Caffeine để tua thời gian Redis. Với Redis integration test:

- Đọc `PTTL` ngay sau set và assert một khoảng hợp lý.
- Dùng TTL ngắn có margin thực tế, không sleep tùy tiện sát mốc 1 ms.
- Kiểm tra expiry của từng cache region.
- Kiểm tra NOT_FOUND/negative cache nếu có.
- Test loader chậm sau invalidation, không chỉ hết hạn.
- Test source revision để chứng minh read-your-writes.

**Một test TTL pass không chứng minh after-commit invalidation hoặc data freshness.**

## 35. Test concurrency, stampede và source load budget

Có ít nhất ba kịch bản:

**A. Cùng key trong một JVM**

```text
100 threads -> get(K) cùng lúc
              -> mong chỉ một load phù hợp theo API/provider
              -> các caller có thể chờ cùng computation
```

**B. Nhiều key khác nhau**

```text
1000 threads -> get(K1...K1000), cùng cold
               -> 1000 source loads có thể bị kích hoạt
               -> phải có global budget/queue bound
```

**C. Nhiều JVM**

```text
10 pods cùng miss K
 -> Mỗi Caffeine local có single-flight riêng
 -> Có thể vẫn xuất hiện nhiều loads tới Redis/DB
```

Dùng `CountDownLatch`/controlled Future để điều khiển race thay vì trông chờ `Thread.sleep`. Test:

- Loader A đọc rev10, writer commit rev11, invalidate, A hoàn tất muộn.
- Event invalidation đến sau một cache refresh.
- DELETE rồi CREATE cùng ID, negative cache còn ở L2.
- 10.000 unique keys cùng expire.
- Redis outage khiến tất cả L1 misses có nguy cơ xuống DB.
- Source semaphore hết permit: request phải fail/shed đúng policy.

Một cache thread-safe không tự bảo đảm source consistency hoặc bounded DB QPS.

## 36. Failure-injection staging cần tương đồng production

| Sự cố | Điều phải quan sát |
| --- | --- |
| Redis chậm hoặc không phản hồi | Client timeout và HTTP deadline |
| Redis primary failover | Reconnect, cache miss, source fallback |
| Redis Cluster reshard | MOVED/ASK, multi-key, p99 |
| Redis replica lag | Minimum revision/read-your-writes |
| Invalidating event bị mất | Repair/reconcile và stale SLO |
| Serialization mismatch giữa releases | Schema compatibility/rollback |
| Caffeine L1 cold sau restart | Redis/DB refill budget |
| Hot key bị eviction | Stampede/single-flight |
| Many-key expiry đồng loạt | Global source QPS |
| Staging secrets bị rotate | Connection lifecycle, không log secret |
| Source DB chậm trong khi Redis lỗi | Load shedding/fail-fast |
| Pool exhausted | Không chờ vượt API deadline |

**Không chạy fault injection phá dữ liệu/availability trên production để chứng minh config đúng.** Dùng staging hoặc môi trường kiểm thử có ràng buộc nguồn và rollback rõ.

## 37. Hot reload cấu hình: startup bean không tự đổi

Thay YAML/ConfigMap/environment variable khi JVM đang chạy **không mặc nhiên** thay đổi một Caffeine cache đã build tại startup:

- TTL/maximumSize có thể đã được gắn vào builder/cache.
- RedisCacheManager có thể đã tạo cache regions với config cũ.
- ConnectionFactory có thể đang dùng host/credential cũ.
- Rolling deployment có thể tồn tại song song pods với hai policies.
- Spring Cloud Config refresh/custom dynamic config có semantics riêng và không tự áp cho mọi cache object.

Nên phân loại:

| Cấu hình | Cần kiểm tra khi thay |
| --- | --- |
| Redis endpoint/TLS | ConnectionFactory reconnect/restart |
| Cache type | Bean selection/restart |
| Serializer | Schema compatibility và key namespace |
| TTL/expiry | Effective cache instance policy |
| Cache regions | Manager registration |
| Source revision rule | Compatibility của reader/writer |
| Key prefix | Tồn tại song song namespace, memory cleanup |

**Không coi việc cập nhật ConfigMap là bằng chứng ứng dụng đã áp dụng TTL mới.** Phải test effective configuration và đo hành vi.

## 38. Canary rollout và rollback an toàn

Một kế hoạch chuyển Caffeine local-only sang Redis L2:

1. Baseline L1 hit rate, DB QPS, API p95/p99 và stale-served.
2. Tạo Redis L2 cô lập, có security/timeout/metrics.
3. Định nghĩa cache keys/serializer/source revision.
4. Canary một nhóm traffic theo cùng key schema.
5. Với L1 miss, thử Redis rồi mới DB (trong budget).
6. Populate Redis/L1 có version guard.
7. Tăng traffic dần, theo dõi Redis CPU/memory/network và DB QPS.
8. Kiểm tra Redis outage và failover trong staging.
9. Giữ rollback về đường đọc nguồn/L1 nếu correctness SLO vi phạm.
10. Dọn key thế hệ cũ theo TTL/controlled cleanup, không `FLUSHALL`.

### Rollback không chỉ là đổi image tag

Nếu code v3 ghi value JSON schema v3 vào cùng Redis key mà code v2 vẫn đọc như Java object v2, rollback có thể deserialize lỗi. Nên có:

- Versioned key namespace hoặc backward-compatible serializer.
- Safe coexistence hai schema trong rollout.
- Event/invalidation backward compatibility.
- Memory headroom cho hai generations.
- Fallback hợp lệ khi gặp schema mismatch.
- Test v2 đọc dữ liệu do v3 tạo nếu yêu cầu rollback như vậy.

**Đổi profile mà không tính data migration/cold cache có thể làm DB avalanche.**

## 39. Case study: ba môi trường của hệ thống catalog

Giả sử một dịch vụ có:

- Local: một JVM, Caffeine 2.000 entry, TTL 30 giây.
- Staging: ba JVM, Redis standalone cô lập, TTL 60 giây.
- Production: 12 JVM, Redis HA L2; nhóm endpoint nóng có Caffeine L1 riêng.
- DB commit tạo source revision.
- Product update 100 lần/giây ở peak.
- GET ngay sau PUT phải trả ít nhất revision vừa commit.
- DB chỉ chịu thêm 1.000 fallback reads/s.
- API p95 mục tiêu dưới 50 ms trong workload được công bố.

### Local

Cấu hình Caffeine để developer thấy hiệu ứng cache. Test key tenant/locale, mutable value, local expiry và single-flight. Có thể dùng Redis container khi test serialization.

### Staging

Chạy Redis với TLS/key prefix/serializer giống prod, thử failover nếu topology hỗ trợ. Kiểm tra event invalidation, revision floor và lỗi loader hoàn tất muộn.

### Production

Dùng shared Redis có HA, đo Redis p99/DB QPS và source commit→API freshness. Nếu có Caffeine L1, đường đọc phải kiểm revision và lifetime, không kéo dài stale. Redis errors kích hoạt circuit breaker/source bulkhead đúng policy.

**Không thể kết luận TTL 120 giây của production an toàn chỉ vì staging TTL 60 giây đã test pass.** Freshness contract phải được áp ngay cả khi event trễ hoặc cache được refill bằng replica cũ.


## 40. Bài tập tính toán: cache type, QPS và memory

Một ứng dụng Spring Boot production có:

- 10 pods, mỗi pod có Caffeine L1.
- 30.000 logical cache lookups/s tại peak.
- Tỷ lệ L1 hit: 80%.
- Tỷ lệ Redis L2 hit: 95% **trong các lượt L1 miss**.
- Mỗi Redis value trả về khi hit trung bình 4 KiB payload.
- Mỗi JVM Caffeine giữ 25.000 entries, footprint giả định 1,5 KiB/entry.
- Redis outage kéo dài 120 giây.
- DB chỉ có thể nhận thêm 1.000 reads/s mà vẫn đạt SLO.
- Có một người dùng vừa PUT product rev56; GET sau đó phải trả ít nhất rev56.
- Một nhóm test dùng `spring.cache.type=none`.

### Câu hỏi

1. Bao nhiêu Redis L2 lookups/s khi hai tầng hoạt động bình thường?
2. Bao nhiêu DB source loads/s theo mô hình cache miss lý tưởng?
3. Bao nhiêu MiB payload Redis→app mỗi giây nếu chỉ L2 hits trả value 4 KiB?
4. Heap payload Caffeine ước lượng trên mỗi JVM và trên 10 JVM là bao nhiêu?
5. Khi Redis outage, nếu mọi L1 miss chuyển sang DB, tải tăng tới bao nhiêu? Có vượt ngân sách không?
6. `spring.cache.type=none` trong unit test có kiểm tra cache key đúng tenant hay không?
7. Nếu tự khai báo RedisCacheManager bean vô điều kiện, `spring.cache.type=caffeine` trong local có chắc chuyển manager không?
8. Nếu Redis rev56 nhưng Caffeine L1 rev55 vẫn còn TTL 30 giây, GET sau PUT có thể được trả rev55 không?
9. `spring.cache.redis.time-to-live=2m` có ảnh hưởng TTL của Caffeine provider active không?
10. Nếu ứng dụng v3 thay serializer và rollback về v2, cần kiểm tra điều gì?
11. Redis replication có tự sửa source consistency khi event từ DB commit bị mất không?
12. Chọn các metric và tests cần có trước khi canary lên 100%.

### Gợi ý đáp án

**1. L2 lookups:**

\[
Q_{\mathrm{L2}}=30.000(1-0{,}80)=6.000/s
\]

**2. Source loads trong mô hình:**

\[
Q_{\mathrm{source}}=6.000(1-0{,}95)=300/s
\]

Chưa tính refresh, prefetch, duplicate loaders và negative caching.

**3. Redis payload bytes:**

\[
Q_{\mathrm{L2-hit}}=6.000\times0{,}95=5.700/s
\]

\[
B=5.700\times4\ \mathrm{KiB}
=22.800\ \mathrm{KiB/s}
\approx22{,}27\ \mathrm{MiB/s}
\]

Chưa tính Redis protocol, request bytes, TLS, retry hoặc replication.

**4. L1 footprint theo giả định:**

\[
M_{\mathrm{pod}}=25.000\times1{,}5\ \mathrm{KiB}
=37.500\ \mathrm{KiB}\approx36{,}62\ \mathrm{MiB}
\]

Mười pods ≈366,21 MiB theo giả định; không phải số heap đo chính xác do object layout/metadata/GC.

**5. Outage:** 6.000 L1 misses/s sẽ muốn đi nguồn, vượt DB extra budget 1.000/s gấp 6 lần. Cần source bulkhead/circuit breaker/valid stale hoặc fail fast.

**6. NoOp:** không; key không được dùng để lưu mapping, nên test khác tenant vẫn có thể gọi source hai lần và cho kết quả đúng, che bug của cache.

**7. Custom bean:** không. Khi CacheManager bean do ứng dụng tạo, Spring Boot auto-selection có thể không override bean đó.

**8. Read-your-writes:** có nguy cơ trả rev55 nếu chỉ kiểm TTL; cần minimumRevision, invalidation hoặc authoritative read đủ version.

**9. TTL:** Redis TTL property không tự áp cho Caffeine cache; phải cấu hình provider đang hoạt động.

**10. Rollback:** schema/versioned key/serializer compatibility, event compatibility, negative cache, source revision và headroom của hai cache generations.

**11. Replication:** không; Redis replica chỉ nhân bản trạng thái primary, không biết DB vừa commit revision mới khi không có publication/invalidation.

**12. Quan sát:** CacheManager type/profile, L1/L2 conditional hit, DB QPS, Redis command p99/errors, stale-served/revision rejects, heap/GC; test Redis outage, after-commit invalidation, loader race, multi-tenant key, serializer rolling upgrade và Redis integration thật.

## 41. Bài thực hành: thiết kế chính sách cho từng cache region

Bạn được giao bốn loại dữ liệu:

1. `productSummary`: đọc nhiều, cập nhật thường xuyên, có tenant + locale.
2. `catalogPage`: danh sách ID có filter/sort, dễ invalidation diện rộng.
3. `tenantConfig`: thay đổi ít, được publish nguyên snapshot/version.
4. `checkoutPrice`: dùng để xác định số tiền thanh toán.

Hãy tạo bảng cho mỗi loại dữ liệu gồm:

- Cache key đầy đủ và namespace version.
- Giá trị có revision/generation hay không.
- Local TTL/maximumSize hoặc điều kiện admission.
- Redis TTL/freshness policy và serializer.
- Có dùng Caffeine L1/Redis L2 hay bỏ cache ở bước quyết định.
- Đường invalidate sau DB commit.
- Negative caching có an toàn không.
- Redis outage response policy.
- Mỗi metric và test chứng minh correctness.

### Gợi ý hướng giải quyết

**productSummary:** có thể dùng L1 nhỏ + Redis L2, key theo tenant/ID/locale/schema. Value immutable có source revision. DB update invalidates dependent keys; GET sau PUT kiểm minimum revision.

**catalogPage:** cache theo canonicalized filter/sort/page/locale/tenant và version của search index khi cần. Nếu dependency invalidation phức tạp, TTL ngắn là lớp giảm rủi ro nhưng không là strong guarantee.

**tenantConfig:** immutable snapshot theo `rulesVersion`/generation, có thể giữ ở Caffeine L1; reader cần biết version hiện hành từ nguồn tin cậy, không chỉ chờ TTL.

**checkoutPrice:** cache giúp hiển thị nhưng điểm quyết định cuối phải xác minh giá/hạn mức/discount từ nguồn hoặc transaction có thẩm quyền. Stale fallback không được phép làm thay đổi số tiền chốt đơn.

**Kết luận bài tập:** một `spring.cache.redis.time-to-live` global không phải policy hợp lệ cho mọi dữ liệu. Có thể dùng nhiều regions, nhiều providers hoặc bỏ cache khi consistency quan trọng hơn latency.

## 42. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm? | Thay thế |
| --- | --- | --- |
| Local trỏ Redis production | Rò dữ liệu/thay key thật | Secrets/network isolation |
| Test luôn dùng NoOp | Không phát hiện key, serializer, invalidation | Caffeine/Redis integration tests |
| Tự tạo CacheManager vô điều kiện nhưng kỳ vọng `spring.cache.type` đổi provider | Effective provider sai | Một cơ chế selection duy nhất |
| Một global TTL cho mọi cache region | Dữ liệu thay đổi nhịp khác nhau | Per-region policies |
| `@Cacheable` luôn chạy kể cả self-invocation | Proxy có thể bị bypass | Test gọi qua Spring bean |
| `CompositeCacheManager` tự tạo L1→L2 | Không có cascading semantics tự động | Read coordinator/custom Cache |
| Key không có tenant/locale | Cross-tenant và sai biến thể | Canonical key |
| Key prefix thay cho ACL | Prefix không phải boundary bảo mật | ACL + network policies |
| Default serialization không được đánh giá | Migration/security issue | Typed/versioned serializer |
| TTL 30 giây = source stale tối đa 30 giây | DB event lag và loader race | Revision/invalidation |
| `@CachePut` nghĩa là DB+Redis atomic | Có cửa sổ rollback/crash | After-commit/outbox/version |
| `sync=true` là distributed lock | Nhiều pods vẫn load | Source budget/distributed design |
| Redis error bị coi là MISS | DB avalanche | Phân loại error/timeout |
| Retry mọi Redis command khi timeout | Write outcome unknown, nhân tải | Bounded/idempotent retry |
| Bật hai profiles xung đột | Bean hoặc property override sai | Profile validation |
| Đổi ConfigMap rồi coi TTL đã đổi runtime | Bean đang dùng config cũ | Controlled restart/reconfigure |
| Dùng staging key prefix trên Redis prod rồi xem là cô lập | Credential vẫn có quyền rộng | Redis/ACL/network isolation riêng |
| Rollback mà quên cache schema v3 | Deserialize error/stale | Versioned namespace/migration |
| Tăng TTL để giảm DB load bất chấp freshness | Trả dữ liệu cũ | Budget và revision-aware policy |
| Restart toàn fleet khi Redis lỗi | Mất Caffeine hotset, tăng DB QPS | Readiness/fallback phù hợp |

## 43. Runbook khi cache sai sau triển khai

Khi production có p99 tăng, cache hit bất thường hoặc user báo dữ liệu cũ:

1. **Xác minh active profiles:** chỉ những profile được phép đang active?
2. **Xác minh CacheManager thực:** provider đúng Caffeine/Redis/NoOp? Có custom bean override?
3. **Xác minh key/region:** tenant, locale, schema version, prefix và các phương thức có dùng cùng format?
4. **Xác minh source revision:** DB hiện có revision nào? Redis/L1 đang trả revision nào?
5. **Kiểm tra invalidation:** event sau commit có được phát, nhận, retry và xử lý đúng thứ tự?
6. **Kiểm tra TTL:** Caffeine vs Redis, có gia hạn bản cũ từ L2 sang L1?
7. **Kiểm tra serializer:** có pods v2/v3 đọc chung value không tương thích?
8. **Kiểm tra Redis:** timeout, TLS, pool, network, cluster MOVED/ASK, replica lag.
9. **Đo heap/GC/source QPS:** cache evictions hay outage đang làm DB quá tải?
10. **Điều tiết fallback:** ngăn retries/DB avalanche trước khi scale toàn bộ.
11. **Cân nhắc rollback:** chỉ rollback khi old reader còn đọc được key generation thích hợp.
12. **Bổ sung test tái hiện:** proxy, profile selection, loader race, after-commit hoặc schema migration.

**Không `FLUSHALL` toàn Redis vì một cache region có lỗi** nếu chưa xác định blast radius và warm-up/source capacity. Controlled invalidation theo namespace/version thường an toàn hơn.

## 44. Checklist nghiệm thu cấu hình cache theo môi trường

- [ ] Có ma trận local/test/staging/prod và yêu cầu của từng môi trường.
- [ ] `application.yml` chỉ giữ những default có phạm vi rõ.
- [ ] Profile-specific config không tự kích hoạt `spring.profiles.active` sai chỗ.
- [ ] CacheManager thực được xác minh qua Spring context và startup logs đã redact.
- [ ] Không có hai manager beans xung đột khi nhiều profiles active.
- [ ] `spring.cache.type` không bị custom CacheManager vô điều kiện vô hiệu.
- [ ] Unit test NoOp và integration test cache thật đều tồn tại.
- [ ] Có integration test Spring proxy/self-invocation và `@CacheEvict`.
- [ ] Caffeine local đúng maximumSize/Weight, TTL, stats và heap budget.
- [ ] Redis regions có TTL/serializer/prefix đúng policy.
- [ ] Key có tenant/locale/schema/version và không chứa secret không cần thiết.
- [ ] Value immutable hoặc có defensive copy, không cache managed mutable JPA entities.
- [ ] Serializer được kiểm tra compatibility giữa rolling releases và rollback.
- [ ] Staging/prod dùng Redis riêng hoặc security isolation đủ mạnh.
- [ ] TLS, ACL, DNS/host, certificates và secret rotation được kiểm tra.
- [ ] Redis standalone/Sentinel/Cluster topology phù hợp deployment.
- [ ] Cluster-aware client xử lý MOVED/ASK và same-slot constraints khi cần.
- [ ] Redis client timeout/pool acquisition tôn trọng request deadline.
- [ ] Retry/circuit breaker/source fallback có global budget.
- [ ] Redis timeout không được chuyển thành MISS/NOT_FOUND.
- [ ] Source revision/after-commit invalidation/outbox được thiết kế theo correctness.
- [ ] Có minRevision/read-your-writes khi endpoint yêu cầu.
- [ ] `sync=true` không bị hiểu nhầm thành distributed single-flight.
- [ ] L1+L2 do read coordinator/custom adapter quản lý, không chỉ ghép CacheManager.
- [ ] L1 không gia hạn nguồn stale quá vòng đời khi populate từ Redis.
- [ ] Có metrics hit rate có điều kiện, Redis p99, DB QPS, heap/GC và stale-served.
- [ ] Test Redis outage, loader race, replica lag và bulk expiry trên staging.
- [ ] Có test config fail fast cho prod dùng cache type sai/secret thiếu/region typo.
- [ ] Có migration plan cho thay serializer/key schema/provider.
- [ ] Canary, rollback và controlled cleanup có tài liệu/runbook.
- [ ] Sau triển khai, đã đo hiệu quả thật thay vì chỉ xác nhận app khởi động.

## Kết luận

**Cấu hình cache theo môi trường trong Spring Boot không chỉ là đổi một dòng `spring.cache.type`.** Cùng một nghiệp vụ có thể dùng Caffeine local, NoOp test hoặc Redis staging/production, nhưng key identity, source revision, freshness policy, serialization và invalidation vẫn phải chính xác.

Một hệ thống DATA_CACHING vận hành an toàn cần **profiles tách biệt, CacheManager thực được xác minh, chính sách per-region, Redis security và timeout có ngân sách, test NoOp lẫn cache thật, kiểm soát source QPS, revision-aware invalidation, metrics p95/p99 và triển khai có thể rollback**. Chỉ khi các lớp này được kiểm thử đồng thời, việc tối ưu cache mới giảm độ trễ và tải nguồn mà không đánh đổi tính đúng đắn, độ mới hoặc dung lượng.
