# Cache miss, cache hit và đường đọc dữ liệu thực tế

> **Chương:** Cache và Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài thực hành với JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ chính xác đường đọc **HTTP/API → service → cache Redis → PostgreSQL** trong các tình huống miss, hit, expired, evicted và Redis unavailable.
2. Phân biệt **cache hit**, **cache miss**, **database hit**, **cache warming**, **negative caching** và **cache stampede**; không suy luận hit/miss chỉ từ HTTP status hoặc thời gian phản hồi.
3. Định nghĩa oracle tích hợp chứng minh: miss có gọi PostgreSQL thật và ghi Redis; hit trả kết quả đúng từ Redis mà không cần thực thi lại truy vấn repository.
4. Tổ chức Spring Cache `@Cacheable`, `CacheManager`, `@EnableCaching` và Testcontainers với PostgreSQL + Redis, nắm các rủi ro của AOP proxy, key/serialization và cấu hình môi trường.
5. Thiết kế test khi DB đổi dữ liệu, cache bị stale, TTL hết hạn, cache bị evict hoặc nhiều client cùng miss; hiểu giới hạn transaction/after-commit của invalidation.
6. Biết quan sát và chẩn đoán những đường đọc thực tế khi chạy JUnit, Spring TestContext và CI, kể cả khi Redis, PostgreSQL hoặc background worker có lỗi.

## 2. Bài toán xuyên suốt: đọc sản phẩm từ catalog

Một API có endpoint:

~~~http
GET /api/products/BOOK-73
Accept: application/json
~~~

Response mong đợi:

~~~json
{
  "sku": "BOOK-73",
  "name": "Sách kiến trúc dữ liệu",
  "priceMinorUnits": 1995,
  "currency": "USD"
}
~~~

PostgreSQL là **nguồn dữ liệu có thẩm quyền** (*source of truth*); Redis là một bản sao tạm thời để tránh những lần đọc lặp. Với mô hình *cache-aside/read-through ở tầng ứng dụng*, hai yêu cầu giống nhau có thể đi theo hai nhánh:

~~~mermaid
flowchart TD
    A["GET /api/products/{sku}"] --> B[Controller / CatalogService]
    B --> C{"Redis GET theo cache key"}
    C -->|"HIT: có giá trị hợp lệ"| D[Deserialize cached ProductView]
    D --> H[HTTP 200 cùng nội dung nghiệp vụ]
    C -->|"MISS: không có entry"| E[Query PostgreSQL qua repository]
    E --> F{"Sản phẩm tồn tại?"}
    F -->|Có| G[Chuyển thành ProductView và Redis SET với TTL]
    G --> H
    F -->|Không| I[HTTP 404 hoặc negative-cache theo contract]
~~~

**Câu hỏi quan trọng:** Nếu cả request đầu và request thứ hai đều trả HTTP `200` cùng body, ta vẫn chưa biết nhánh nào đã chạy. Service có thể query PostgreSQL hai lần, cache có thể là in-memory thay vì Redis, hoặc một response proxy/HTTP cache có thể đã trả dữ liệu mà không đến service.

Để khẳng định **miss rồi hit**, integration test phải có bằng chứng từ **đúng những boundary**:

- Request lần đầu có cache key chưa tồn tại trong Redis.
- Repository thật thực hiện đọc từ PostgreSQL và trả hàng fixture.
- Cache sau đó thực sự chứa dữ liệu trong Redis đúng namespace/key.
- Request lần hai vẫn trả đúng dữ liệu nhưng **không thực hiện lại đọc PostgreSQL**, theo instrumentation/probe có scope.
- Xóa/expire key và đọc lần ba làm repository được gọi lại.

## 3. Từ vựng: hit và miss ở đâu?

| Thuật ngữ | Ý nghĩa chính xác | Điều không được tự suy ra |
|---|---|---|
| **Cache hit** | Có entry hợp lệ cho key trong cache đang kiểm tra | Không tự chứng minh dữ liệu còn mới như DB |
| **Cache miss** | Cache không tìm thấy entry được phép dùng | Không tự có nghĩa sản phẩm không tồn tại |
| **DB hit** | Truy vấn DB trả một row phù hợp | Không đồng nghĩa cache hit |
| **DB miss** | Truy vấn DB không thấy row theo contract | Không có nghĩa Redis cũng đang trống |
| **Cold cache** | Chưa có entry cho tập key cần đọc, ví dụ đầu test | Không có nghĩa Redis server trống tuyệt đối |
| **Warm cache** | Entry đã được tạo bởi đọc trước hoặc quá trình warm-up | Không bảo đảm entry hiện còn TTL hợp lệ |
| **Stale cache** | Entry còn nhưng không phản ánh dữ liệu có thẩm quyền hiện tại | Không nhất thiết là cache infrastructure bị lỗi |
| **Cache eviction** | Xóa entry theo key hoặc policy | Không đồng nghĩa xóa row PostgreSQL |
| **TTL expiration** | Entry hết hạn thời gian sống | Không bảo đảm có một callback xóa đồng bộ tại đúng mili-giây |
| **Negative caching** | Lưu kết quả “không tồn tại”/not-found có giới hạn | Không được nhầm với object `null` do framework hỗ trợ mặc định |

Với Redis:

~~~redis
GET catalog-products::BOOK-73
~~~

Một chuỗi trống `""` được Redis trả về là **giá trị đã lưu**, khác nil reply khi key không tồn tại. Trong Spring Cache, kết quả và representation còn qua lớp serializer/cache abstraction, nên **đọc Redis trực tiếp và đọc Spring Cache** có thể có quy tắc mapping/null khác nhau.

### 3.1. Cần nêu rõ loại cache nào đang được đo

Hệ thống thực tế có thể có nhiều tầng:

~~~mermaid
flowchart LR
    CLIENT[Client] --> CDN[CDN / HTTP reverse proxy]
    CDN --> WEB[WebFlux/MVC API]
    WEB --> LOCAL["L1 in-memory cache (nếu có)"]
    LOCAL --> REDIS[(Redis L2)]
    REDIS --> PG[(PostgreSQL)]
~~~

Nếu tồn tại L1, một “cache hit” mà API đo có thể **chưa hề đụng Redis**. Nếu HTTP client/proxy giữ response, request có thể **không đến API**. Bài học này chọn đường đọc **Spring Cache với Redis** và PostgreSQL; khi production thêm L1 hoặc CDN, phải thiết kế probe theo từng tầng thay vì dùng số lượng request HTTP để suy ra Redis hit.

## 4. Oracle kiểm thử: đo hành vi tại đúng ranh giới

Một kịch bản đơn giản có ba lần đọc cùng SKU:

~~~text
Given PostgreSQL có BOOK-73, Redis chưa có key thuộc BOOK-73

When GET BOOK-73 lần 1
Then trả ProductView đúng
 And repository được gọi 1 lần để đọc PostgreSQL
 And Redis có cache entry cho BOOK-73

When GET BOOK-73 lần 2
Then trả cùng ProductView đúng
 And repository vẫn chỉ được gọi tổng cộng 1 lần

When evict đúng Redis key rồi GET BOOK-73 lần 3
Then trả ProductView đúng
 And repository được gọi tổng cộng 2 lần
~~~

Tại sao cần **tổng số lần** hoặc **delta count** theo SKU? Một global counter có thể tăng bởi background worker/test khác, làm case flaky. Với key riêng từng test, có thể gắn instrumentation cho repository theo key hoặc dùng trace/query metrics có correlation rõ.

| Oracle | Chứng minh được | Không tự chứng minh được |
|---|---|---|
| HTTP `200` + body | API trả đúng payload | Request đã đi nhánh cache nào |
| `RedisTemplate.hasKey(key)` | Redis thật có key ở thời điểm đọc | ProductView bên trong có nghĩa đúng hay còn mới |
| Redis CacheManager đúng loại | Spring đang cấu hình cache backend Redis | Method đã đi qua interceptor và thực sự hit |
| Repository call count theo SKU | Có/không gọi đường đọc PostgreSQL ở repository | SQL trong repository có thành công hoặc DB row đúng không, nếu repository bị mock |
| Query độc lập vào PostgreSQL | Giá trị dữ liệu nguồn | Client HTTP đã nhận đúng body hay không |
| Kết hợp 4 oracle trên | Bằng chứng mạnh của miss → populate → hit | TTL/race/tính mới sau update nếu chưa test riêng |

**Đừng chỉ dùng timing:** thời gian response của PostgreSQL có thể nhỏ hơn Redis trong một lần đo; Redis có thể chậm do container startup hoặc load CI. Latency là chỉ số hiệu năng, không phải phép chứng minh duy nhất về logic hit/miss.

## 5. Các bước đọc thực tế với cache-aside

### 5.1. Cache miss

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Spring CatalogService
    participant R as Redis
    participant P as ProductReadRepository
    participant DB as PostgreSQL
    C->>S: GET BOOK-73
    S->>R: GET catalog-products::BOOK-73
    R-->>S: nil (MISS)
    S->>P: loadBySku(BOOK-73)
    P->>DB: SELECT ... WHERE sku = ?
    DB-->>P: Product row
    P-->>S: ProductView
    S->>R: SET key, serialized view, TTL
    S-->>C: HTTP 200 ProductView
~~~

Nhánh miss cần xử lý cả:

- Database trả row hợp lệ → map DTO, cache nếu policy cho phép.
- Database trả không có row → HTTP `404` hoặc result rỗng, có thể negative-cache theo policy riêng.
- Database lỗi → thông báo dependency error theo contract, **không cache một exception như sản phẩm hợp lệ** trừ khi hệ thống có chủ đích rõ.
- Redis lỗi trước DB → fail-fast hay fallback bypass cache phụ thuộc chính sách availability, không tự suy từ annotation.
- Redis lỗi ở bước populate → DB có thể vẫn trả dữ liệu đúng, nhưng Spring Cache operation có thể làm request lỗi nếu không có custom CacheErrorHandler/fallback.

### 5.2. Cache hit

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Spring CatalogService
    participant R as Redis
    participant P as ProductReadRepository
    participant DB as PostgreSQL
    C->>S: GET BOOK-73 lần 2
    S->>R: GET catalog-products::BOOK-73
    R-->>S: serialized ProductView (HIT)
    Note over S,P: ProductReadRepository KHÔNG được gọi
    Note over P,DB: Không có SELECT product cho lần này
    S-->>C: HTTP 200 ProductView
~~~

Đây là kỳ vọng khi cache key, serialization và TTL còn hợp lệ. Nếu test lấy bean bằng `new CatalogService(...)` thay vì Spring inject, `@Cacheable` trên method có thể **không được intercept**; hai lần đọc vẫn query DB dù method body giống nhau.

### 5.3. Expired hoặc evicted

Khi TTL hết hoặc test chủ động xóa đúng key, lần đọc tiếp trở lại nhánh miss. Việc xóa Redis key **không có nghĩa** PostgreSQL bị thay đổi. Muốn kiểm chứng refresh, hãy cập nhật row DB (đã commit), evict key, rồi đọc API để thấy giá trị mới.

## 6. Thiết kế cache key, value và TTL như một phần hợp đồng

Cache chỉ đúng khi key xác định duy nhất những yếu tố làm thay đổi response.

### 6.1. Key phải bao trùm toàn bộ inputs có ý nghĩa

| Loại dữ liệu | Key chưa đủ | Key nên bao gồm |
|---|---|---|
| Catalog chung theo SKU | `catalog` | `catalog-products::sku` |
| Giá phụ thuộc quốc gia | Chỉ `sku` | `sku + market/country` |
| Giá theo loại tiền tệ | Chỉ `sku` | `sku + currency` hoặc giá trị cache luôn có currency đúng |
| Quyền xem theo tenant | Chỉ `userId` | `tenantId + userId + scope` |
| Giá sau khuyến mại | Chỉ `sku` | Version/promotion context có liên quan |
| Localized description | Chỉ `productId` | `productId + locale` |

Không cache response chứa thông tin nhạy cảm theo key chỉ có SKU nếu hai người dùng có quyền nhìn khác nhau. Sai key có thể là **rò rỉ dữ liệu giữa tenant**, không chỉ stale cache.

### 6.2. Đừng coi Redis serialization là JSON API

Spring Redis Cache có thể dùng serializer khác JSON API, bao gồm JDK serialization mặc định nếu chưa được tùy biến. Các câu hỏi cần trả lời:

- Value trong Redis có cần đọc bởi service khác không?
- Java class có hỗ trợ serialization tương ứng không?
- Có đổi class name/package/version giữa các lần deploy không?
- Object có những field như tiền, timestamp, enum, null mà serializer có thể làm sai nghĩa không?
- Nếu dùng JSON, type metadata/allowlist có được kiểm soát an toàn không?

Trong một Spring Cache sử dụng Redis tự động, cache hit có thể thất bại vì class không Serializable hoặc cache value từ phiên bản cũ không deserialize được. Test phải dùng **đúng RedisCacheManager và serializer của application** khi kiểm chứng thật.

### 6.3. TTL là lựa chọn tính mới, không chỉ là con số tùy ý

~~~yaml
# Cấu hình ví dụ khi Spring Boot Redis cache auto-config được dùng.
spring:
  cache:
    type: redis
    redis:
      time-to-live: 5m
~~~

TTL quyết định khoảng thời gian entry có thể được dùng trước khi expired; nó **không thay thế** invalidation khi nghiệp vụ yêu cầu đọc dữ liệu mới ngay sau một update đã commit.

Với test chức năng miss/hit, nên dùng TTL đủ dài để không expire giữa hai lời gọi do CI tải cao. Với test expiration, dùng configuration/test clock/expiry probe riêng và timeout hữu hạn; tránh đặt TTL rất ngắn trên mọi test rồi gặp flaky vì scheduler, Docker hoặc JVM pause.

## 7. Spring Cache: ai thực sự gọi Redis?

Trong cấu hình Spring Cache thông thường:

~~~java
@Configuration
@EnableCaching
class CatalogCacheConfiguration {}

@Service
class CatalogService {
    private final ProductReadRepository repository;

    CatalogService(ProductReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalog-products", key = "#p0",
               unless = "#result == null")
    public ProductView getBySku(String sku) {
        return repository.loadBySku(sku);
    }
}
~~~

**Đường đi thật:** external caller → Spring AOP cache proxy → `CacheManager` → Redis → (nếu miss) target `getBySku` → repository → PostgreSQL → (nếu policy cache cho phép) Redis → caller.

`@Cacheable` không tự bảo đảm proxy được tạo:

- `@EnableCaching` hoặc cấu hình bật caching tương đương phải hoạt động.
- `CatalogService` phải là bean do Spring quản lý và lời gọi phải đi qua proxy.
- `CacheManager` đang dùng phải thực sự là Redis, không phải `ConcurrentMapCacheManager`/simple cache mặc định.
- `key = "#p0"` tham chiếu tham số đầu tiên, tránh phụ thuộc compiler metadata tên tham số.
- `unless = "#result == null"` không cache null result ở ví dụ; policy null/negative caching cần kiểm tra riêng.

### 7.1. Một bẫy self-invocation

~~~java
@Service
class CatalogService {
    @Cacheable("catalog-products")
    public ProductView getBySku(String sku) { ... }

    public ProductView getForCheckout(String sku) {
        return getBySku(sku); // self-invocation trong proxy mode.
    }
}
~~~

Nếu `getForCheckout` gọi method cùng object trực tiếp, lời gọi nội bộ không đi qua cache proxy áp cho `getBySku`. Query DB có thể thực thi mỗi lần dù Spring context đã chạy. Giải pháp là đưa read port/cache boundary sang bean khác hoặc gọi thông qua bean injected được cấu hình đúng; đừng viết test bằng `new` rồi kết luận Redis không hoạt động.

### 7.2. Cache abstraction không định nghĩa toàn bộ chính sách lỗi

Nếu Redis unavailable, `@Cacheable` có thể ném exception từ cache manager ngay trước khi target method chạy. Để ưu tiên availability bằng fallback sang DB, ứng dụng cần chính sách rõ như `CacheErrorHandler` và quan sát lỗi; **không được mặc định Redis fail thì framework tự bypass Redis**. Đường miss/hit và đường Redis failure phải được test tách biệt.

## 8. Schema và fixture cho đường đọc sản phẩm

Giả sử ứng dụng có một bảng catalog trong PostgreSQL:

~~~sql
create table cache_products (
    sku varchar(120) primary key,
    display_name varchar(255) not null,
    price_minor_units bigint not null
        check (price_minor_units >= 0),
    currency varchar(3) not null,
    updated_at timestamptz not null default now()
);
~~~

Các câu SQL và class dưới đây là **ví dụ minh họa**, không phải file đã tồn tại sẵn trong một ứng dụng cụ thể. Để chạy test, dự án thật phải có migration tạo bảng, Spring component scan phù hợp và endpoint tương ứng.

Một fixture test có thể dùng:

~~~sql
insert into cache_products (
    sku, display_name, price_minor_units, currency)
values (
    :sku, 'Sách kiến trúc dữ liệu', 1995, 'USD');
~~~

Đặt SKU là `"it-cache-" + UUID.randomUUID()` trong từng test, không cố định `BOOK-73` nếu suite cùng dùng một database. Việc dùng key riêng có ba lợi ích:

1. Không bị cache entry còn từ test trước làm “lần đọc đầu” thành hit giả.
2. Truy vấn/đếm số lần đọc theo SKU không bị test khác làm nhiễu.
3. Cleanup có thể xóa đúng một row PostgreSQL và đúng một cache entry Redis, không `FLUSHDB` hay `TRUNCATE` trên tài nguyên dùng chung.

### 8.1. Oracle dữ liệu cần xác minh

| Thuộc tính | Given PostgreSQL | Redis cache entry | Response |
|---|---|---|---|
| SKU | ID riêng của test | Nằm trong key và value theo policy | Giữ cùng định danh |
| Display name | Chuỗi UTF-8 có dấu | Bảo toàn qua serialization | Không mất dấu, không bị trim ngoài contract |
| Giá | `1995` minor units | Số nguyên cùng đơn vị | `1995`, không nhầm với `19.95` |
| Currency | `USD` | Bảo toàn | `USD` |
| Cache TTL | Không thuộc row dữ liệu | Entry có thời gian sống theo cấu hình | Không nhất thiết xuất hiện trong body |

Nếu giá phụ thuộc tenant, locale hoặc currency được yêu cầu, phải đưa các giá trị đó vào key/hợp đồng; chỉ dùng SKU khi mọi người dùng thực sự có cùng dữ liệu hiển thị.

## 9. Dựng PostgreSQL và Redis thật với Testcontainers

### 9.1. Môi trường

Ví dụ dùng:

- Java 17+, Spring Boot 3.1+ với tích hợp `@ServiceConnection`.
- Spring MVC, Spring JDBC, Spring Cache và Spring Data Redis.
- JUnit Jupiter, AssertJ, Spring Boot Test, Testcontainers PostgreSQL và một Redis container.
- Docker Engine hoặc môi trường có Docker API phù hợp; quyền pull các image cần thiết.
- PostgreSQL JDBC driver và Spring transaction manager phù hợp nếu có các test cập nhật.

Gradle Groovy DSL minh họa, trong dự án có Spring Boot BOM quản lý version:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Đây là tập phụ thuộc **mẫu**. Trong project thực, JDBC driver có thể đã nằm trong runtime scope; nếu dùng JPA hoặc R2DBC, phải chọn đúng starter/transaction manager. Phiên bản Redis/PostgreSQL/Testcontainers phải được pin/quản lý theo policy, không trộn nhiều BOM không tương thích.

### 9.2. Cấu hình hai container gắn với Spring TestContext

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class CatalogContainersITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }

    @Bean
    @ServiceConnection(name = "redis")
    GenericContainer<?> redis() {
        return new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);
    }
}
~~~

Khi Spring Boot version có `ContainerConnectionDetailsFactory` tương ứng, PostgreSQL container cung cấp datasource details và Redis container cung cấp Redis connection details. `name = "redis"` đặc biệt hữu ích với `GenericContainer<?>` vì framework không phải lúc nào cũng suy ra loại dịch vụ từ kiểu Java của bean.

**Giới hạn phiên bản:** Spring Boot 3.1 giới thiệu `@ServiceConnection`, nhưng danh sách factory, các thuộc tính connection details và tương thích Testcontainers có thể thay đổi giữa các phiên bản. Với Boot cũ hoặc dịch vụ/container không được factory nhận diện, dùng `@DynamicPropertySource` đúng endpoint:

~~~java
// Pseudocode fallback, chỉ dùng sau khi có static container
// được start/quản lý đúng vòng đời test.
@DynamicPropertySource
static void redisProps(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", redis::getHost);
    registry.add("spring.data.redis.port",
                 () -> redis.getMappedPort(6379));
}
~~~

Đoạn fallback giả định `redis` là một static Testcontainers object đã có lifecycle thích hợp; không thể sao chép riêng ba dòng vào project mà không khởi tạo và start container. Với Redis có auth/TLS, cần thêm thông tin tương ứng thay vì giả định client không mật khẩu.

### 9.3. Profile test và Redis CacheManager

~~~yaml
# Ví dụ cấu hình trong application-it.yml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 5m
      cache-null-values: false
~~~

Khi test đặt `spring.cache.type=redis` nhưng ứng dụng không có Redis CacheManager hoặc caching chưa bật, một số hành vi có thể không đúng dự kiến. **Không chỉ nhìn configuration file**: kiểm tra instance `CacheManager` thực sự thuộc Redis và thử đọc/ghi một key qua Spring Cache.

Nếu Spring Boot đang auto-config RedisCacheManager, giá trị có thể được serialize theo mặc định của Spring Data Redis. Ở ví dụ dưới đây, `ProductView` triển khai `Serializable` để tương thích với cấu hình dùng JDK serialization; với production JSON serializer, hãy cấu hình rõ schema/type policy và test với cùng serializer.

## 10. Domain và repository: instrumentation không thay database thật

### 10.1. DTO đơn giản, có thể lưu trong Redis

~~~java
import java.io.Serializable;

public record ProductView(
        String sku,
        String name,
        long priceMinorUnits,
        String currency
) implements Serializable {}
~~~

`ProductView` cố ý lưu `priceMinorUnits` bằng integer và currency riêng, tránh sai lệch giữa `1995` cent với `19.95` đơn vị tiền chính. Với DTO domain phức tạp, hãy xác định versioning và serializer phù hợp trước khi cache.

### 10.2. Repository thực sự chạy SQL, đếm theo SKU

~~~java
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductReadRepository {
    private final JdbcTemplate jdbc;
    private final ConcurrentMap<String, AtomicInteger> reads =
        new ConcurrentHashMap<>();

    public ProductReadRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public ProductView loadBySku(String sku) {
        // Instrumentation theo key để test không bị nhiễu
        // bởi những SKU thuộc các scenario khác.
        reads.computeIfAbsent(sku, ignored -> new AtomicInteger())
             .incrementAndGet();

        List<ProductView> found = jdbc.query(
            "select sku, display_name, price_minor_units, currency " +
            "from cache_products where sku = ?",
            (rs, rowNumber) -> new ProductView(
                rs.getString("sku"),
                rs.getString("display_name"),
                rs.getLong("price_minor_units"),
                rs.getString("currency")),
            sku);

        return found.isEmpty() ? null : found.get(0);
    }

    public int callsFor(String sku) {
        AtomicInteger counter = reads.get(sku);
        return counter == null ? 0 : counter.get();
    }
}
~~~

Điểm quan trọng của thiết kế này: **repository không phải Mockito mock**; mỗi invocation thật chạy `jdbc.query` vào PostgreSQL. Counter theo SKU chỉ hỗ trợ quan sát **số lần đường repository được đi qua**. Nó không phải một hệ thống metrics production và không tự chứng minh mọi query khác trong ứng dụng đều bị bỏ qua.

Trong một dự án đã có repository khác, có thể thay bằng decorator instrumented read-port, datasource/SQL query counter hoặc trace `cache → DB` có correlation. Tránh kiểm tra cache hit bằng `verify(mockRepository, times(1))` rồi kết luận Redis/PostgreSQL thực đã được sử dụng: mock chỉ chứng minh tương tác giả lập.

### 10.3. Service chỉ chứa đường đọc business

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductReadRepository repository;

    public CatalogService(ProductReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalog-products",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView getBySku(String sku) {
        return repository.loadBySku(sku);
    }
}
~~~

Một public method của bean Spring có thể được intercept bởi CacheInterceptor trước khi target được gọi. **Cache hit** thường khiến toàn bộ thân `getBySku` không chạy; vì vậy repository counter là một phép quan sát tốt.

Lưu ý: code này giả định catalog view có cùng ý nghĩa cho mọi caller có cùng SKU. Trong hệ thống đa tenant, phương thức cần nhận tenant/locale và cache key phải bao gồm chúng theo contract. Đừng dùng `#p0` nếu chỉ SKU không xác định duy nhất dữ liệu được phép xem.

### 10.4. HTTP controller (nếu kiểm tra API boundary)

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/products")
public class CatalogController {
    private final CatalogService service;

    public CatalogController(CatalogService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    public ResponseEntity<ProductView> get(@PathVariable String sku) {
        ProductView value = service.getBySku(sku);
        return value == null
            ? ResponseEntity.notFound().build()
            : ResponseEntity.ok(value);
    }
}
~~~

Ví dụ dùng `ResponseEntity.notFound()` cho DB miss. Một hệ thống thực có thể dùng exception handling, HTTP cache headers hoặc authorization riêng; test phải theo contract được công bố, không mặc định `404` là chính sách chung của mọi API.

## 11. JUnit integration test: chứng minh miss → populate → hit

Kịch bản sẽ gọi **qua Spring MVC** để bảo đảm đường đi controller → service proxy → Redis → repository → PostgreSQL. Test sử dụng SQL query thật và RedisCacheManager thật. Các class/service ở phần trước phải được Spring scan/import như một ứng dụng có cấu hình đầy đủ.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Import;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "spring.cache.type=redis",
    "spring.cache.redis.time-to-live=PT5M",
    "spring.cache.redis.cache-null-values=false"
})
@AutoConfigureMockMvc
@Import({
    CatalogContainersITConfig.class,
    CatalogCacheConfiguration.class
})
class CatalogCacheFlowIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ProductReadRepository repository;
    @Autowired CacheManager cacheManager;
    @Autowired StringRedisTemplate redis;

    @Test
    void firstReadMissesThenSecondReadHitsRealRedis()
            throws Exception {
        String sku = "it-cache-" + UUID.randomUUID();
        String name = "Sách kiến trúc dữ liệu";

        // Given: fixture đã commit bằng JDBC trước HTTP request.
        jdbc.update(
            "insert into cache_products(" +
            "sku, display_name, price_minor_units, currency) " +
            "values (?, ?, ?, ?)",
            sku, name, 1995L, "USD");

        Cache cache = cacheManager.getCache("catalog-products");
        assertThat(cacheManager).isInstanceOf(RedisCacheManager.class);
        assertThat(cache).isNotNull();

        // Có cache name mặc định theo quy ước RedisCacheManager.
        String redisKey = "catalog-products::" + sku;

        try {
            cache.evict(sku);
            int baseline = repository.callsFor(sku);
            assertThat(redis.hasKey(redisKey)).isFalse();

            // When 1: MISS -> JDBC thật -> Redis populate.
            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.name").value(name))
                .andExpect(jsonPath("$.priceMinorUnits").value(1995))
                .andExpect(jsonPath("$.currency").value("USD"));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 1);
            assertThat(redis.hasKey(redisKey)).isTrue();

            // When 2: HIT -> Redis trả về, không chạy JDBC query lần nữa.
            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.priceMinorUnits").value(1995));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 1);

            // When 3: explicit eviction -> MISS tiếp theo.
            cache.evict(sku);
            assertThat(redis.hasKey(redisKey)).isFalse();

            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value(name));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 2);
            assertThat(redis.hasKey(redisKey)).isTrue();
        } finally {
            // Đúng owner, không xóa cache/DB của test khác.
            cache.evict(sku);
            jdbc.update(
                "delete from cache_products where sku = ?", sku);
        }
    }
}
~~~

### 11.1. Những bằng chứng đã có

| Mốc | Kết luận được hỗ trợ |
|---|---|
| `cacheManager instanceof RedisCacheManager` | Spring Cache đang sử dụng manager Redis, không phải simple in-memory |
| `hasKey(key) == false` trước lần đọc đầu | Cache key cụ thể vắng mặt trong Redis lúc setup |
| Repository count tăng `+1` | Nhánh miss chạy repository thật một lần |
| `hasKey(key) == true` sau lần 1 | Redis có entry đã populate |
| HTTP body từ lần 2 đúng, count không tăng | Có nhánh cache hit (trong cấu hình test đang dùng) |
| Evict đúng key rồi count tăng `+1` | Sau eviction đường DB được sử dụng lại |

**Điều kiện của test:** `redisKey = "catalog-products::" + sku` dựa trên **key prefix mặc định** của RedisCacheManager cùng cách sinh key `#p0`. Nếu ứng dụng cấu hình custom prefix/Redis key serializer, phải lấy thông tin đúng từ cấu hình thay vì hard-code key mẫu. Test cũng giả định `CatalogService`/`CatalogController` được Spring scan và database migration đã chạy.

### 11.2. Vì sao không chỉ nhìn thời gian phản hồi?

Nếu lần hai chạy nhanh hơn lần đầu, có thể do JVM JIT, connection warm-up, network cache hoặc OS page cache. Nếu lần hai chậm hơn, Redis vẫn có thể đã hit nhưng container/runner đang tải. **Repository count + Redis key + HTTP response** là bộ bằng chứng rõ ràng hơn latency.

### 11.3. Vì sao phải có `finally`?

Nếu assertion giữa chừng fail, bài test vẫn cần dọn row thuộc SKU của chính nó khi JVM còn hoạt động. Không dùng `redis.getConnectionFactory().getConnection().serverCommands().flushAll()` hoặc `delete from cache_products` không có điều kiện owner: những lệnh này có thể ảnh hưởng các scenario song song.

`finally` và `@AfterEach` không bảo đảm chạy khi CI kill JVM đột ngột. Khi container/database có khả năng tồn tại qua job, dùng TTL, key namespace theo run ID hoặc database riêng để thu hồi dữ liệu mồ côi.

### 11.4. Khi test phụ thuộc serialization

`ProductView implements Serializable` cho phép default JDK serializer lưu record trong Redis. Tuy nhiên:

- Nếu production dùng Jackson/JSON serializer, phải test theo serializer đó, không chuyển test sang JDK chỉ để chạy được.
- Với value từ deploy phiên bản khác, object/package/schema có thể không tương thích.
- Redis key tồn tại không có nghĩa deserialize thành công; **lần cache hit thực** mới kiểm chứng deserialize + DTO rendering.
- Nếu Redis ghi được nhưng cache hit ném serialization exception, bài test phải fail và cho thấy bug thật.

## 12. Database miss khác cache miss: sản phẩm không tồn tại

Giả sử `GET /api/products/NONEXISTENT`. Với cấu hình `unless = "#result == null"`:

~~~mermaid
flowchart TD
    API["GET /api/products/NONEXISTENT"] --> REDIS[GET Redis key]
    REDIS -->|Không có entry: cache MISS| PG[Query PostgreSQL]
    PG -->|Không có row: DB MISS| SERVICE["getBySku trả null"]
    SERVICE --> POLICY{"Có negative caching?"}
    POLICY -->|Không| HTTP[HTTP 404, không populate Redis]
    POLICY -->|Có| NEG["Cache trạng thái NOT_FOUND với TTL ngắn"]
    NEG --> HTTP
~~~

**Cache miss** chỉ nói rằng không có value trong cache ở thời điểm truy vấn. **DB miss** nói rằng nguồn dữ liệu không có row theo khóa. Hai khái niệm cần được đo riêng.

### 12.1. Test không cache null (theo chính sách của ví dụ)

~~~java
@Test
void nonexistentProductIsNotCached() throws Exception {
    String missingSku = "it-missing-" + UUID.randomUUID();
    Cache cache = cacheManager.getCache("catalog-products");
    assertThat(cache).isNotNull();

    try {
        cache.evict(missingSku);
        int before = repository.callsFor(missingSku);

        mvc.perform(get("/api/products/{sku}", missingSku))
            .andExpect(status().isNotFound());
        assertThat(repository.callsFor(missingSku))
            .isEqualTo(before + 1);

        mvc.perform(get("/api/products/{sku}", missingSku))
            .andExpect(status().isNotFound());
        // Không cache null -> truy vấn repository lại.
        assertThat(repository.callsFor(missingSku))
            .isEqualTo(before + 2);
    } finally {
        cache.evict(missingSku);
    }
}
~~~

Đây là một method **bổ sung vào `CatalogCacheFlowIT`** ở phần 11, dùng các field/injection đã khai báo ở class đó. Nó chỉ đúng nếu không có cache âm ở tầng khác, không có row mới được tạo cho SKU đó và `unless = "#result == null"` thực sự áp dụng.

### 12.2. Khi nào negative caching có ích?

Nếu rất nhiều request tìm một ID không tồn tại, lặp query DB có thể gây tải. Khi đó ứng dụng có thể lưu marker `NOT_FOUND` với TTL **ngắn và tách biệt**:

~~~text
Cache key: catalog-products::it-missing-XYZ
Value: NOT_FOUND marker
TTL: 30 giây (ví dụ policy, không phải khuyến nghị chung)
~~~

Nhưng marker phải có kiểu/serialization rõ, không trộn chuỗi `"NOT_FOUND"` với `ProductView` rồi gây deserialize lỗi. Negative caching còn có rủi ro: một sản phẩm được tạo ngay sau lần DB miss nhưng API vẫn trả `404` cho đến khi marker hết TTL hoặc được invalidate.

### 12.3. Những trường hợp bắt buộc test riêng

| Tình huống | Điều phải phân biệt |
|---|---|
| Product chưa tồn tại | DB miss có chủ đích |
| Product tồn tại sau khi vừa tạo | Entry negative-cache cũ phải được invalidated theo policy |
| Database timeout | **Không** được cache timeout thành product-not-found |
| Permission denied | Không cache response `403` như `404` chung cho mọi user |
| Redis error | Không thể coi Redis error là cache miss hợp lệ nếu chưa có fallback policy |
| Null returned by repository | Có thể là DB miss hoặc lỗi mapper, phải xác nhận |

Không cache mọi exception dưới nhãn “miss” chỉ để tăng hit ratio; điều đó có thể che lỗi database hoặc rò rỉ kết quả authorization.

## 13. Stale cache: dữ liệu còn nhưng không còn đúng

Giả sử lần đầu catalog trả giá `1995` minor units và Redis đã cache:

~~~text
PostgreSQL: BOOK-73.price_minor_units = 1995
Redis:      catalog-products::BOOK-73 -> 1995
~~~

Sau đó một tác vụ cập nhật giá hợp lệ:

~~~text
PostgreSQL: BOOK-73.price_minor_units = 2095 (đã COMMIT)
Redis:      catalog-products::BOOK-73 -> 1995 (chưa evict)
~~~

Cache hit tiếp theo vẫn có thể trả **1995**. Cache infrastructure đang hoạt động đúng nguyên lý hit, nhưng kết quả đã **stale** so với nguồn dữ liệu.

### 13.1. Test chủ động tạo stale value rồi evict

Một method mở rộng của `CatalogCacheFlowIT`:

~~~java
@Test
void returnsStaleValueUntilEvictedThenReloadsNewDatabaseValue()
        throws Exception {
    String sku = "it-price-" + UUID.randomUUID();
    jdbc.update(
        "insert into cache_products(" +
        "sku, display_name, price_minor_units, currency) " +
        "values (?, ?, ?, ?)",
        sku, "Tên sản phẩm", 1995L, "USD");

    Cache cache = cacheManager.getCache("catalog-products");
    assertThat(cache).isNotNull();

    try {
        cache.evict(sku);
        int before = repository.callsFor(sku);

        // Warm cache bằng DB value cũ.
        mvc.perform(get("/api/products/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.priceMinorUnits").value(1995));
        assertThat(repository.callsFor(sku))
            .isEqualTo(before + 1);

        // Simulate DB update đã commit nhưng CHƯA invalidate Redis.
        jdbc.update(
            "update cache_products set price_minor_units = ? " +
            "where sku = ?",
            2095L, sku);

        // Hit cache cũ: cố ý quan sát stale state.
        mvc.perform(get("/api/products/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.priceMinorUnits").value(1995));
        assertThat(repository.callsFor(sku))
            .isEqualTo(before + 1);

        // Invalidation đúng key, đọc DB mới.
        cache.evict(sku);
        mvc.perform(get("/api/products/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.priceMinorUnits").value(2095));
        assertThat(repository.callsFor(sku))
            .isEqualTo(before + 2);
    } finally {
        cache.evict(sku);
        jdbc.update(
            "delete from cache_products where sku = ?", sku);
    }
}
~~~

Test này chứng minh **khả năng stale và cơ chế refresh sau eviction**, không phải test chấp nhận stale một cách mặc định trong sản phẩm. Trong test thực về cập nhật catalog, hãy gọi **API/service cập nhật production**, rồi assert invalidation xảy ra theo consistency contract được xác định, thay vì dùng SQL trực tiếp thay thế hành vi ứng dụng.

### 13.2. Khi nào được trả stale?

| Loại dữ liệu | Chính sách thường cần xem xét | Điều phải ghi rõ trong test |
|---|---|---|
| Tên/ảnh catalog | Có thể chấp nhận độ trễ trong một số sản phẩm | Thời gian stale tối đa hoặc cơ chế refresh |
| Giá bán áp dụng checkout | Thường phải xác minh lại ở boundary đặt hàng | Giá nguồn dùng để tính đơn và lúc chốt |
| Quyền truy cập/permission | Stale có thể là rủi ro bảo mật | Invalidation/TTL và fail behavior |
| Tồn kho | Đọc stale được với hiển thị nhưng không dùng để commit vượt số lượng | Atomic update/lock tại transaction checkout |
| Feature flag | Có thể có độ trễ công bố | Version/TTL policy và rollout semantics |

Một cache nhanh hơn không có nghĩa là một cache đủ nhất quán cho quyết định nghiệp vụ. Với **tồn kho**, giá trị cache có thể dùng để hiển thị “còn hàng” nhưng thao tác đặt hàng thực tế vẫn phải bảo vệ bất biến trong PostgreSQL bằng transaction, conditional update hoặc locking tương đương.

## 14. Invalidation an toàn hơn sau transaction commit

### 14.1. Tại sao evict quá sớm có thể sai?

Giả sử service cập nhật giá:

~~~text
T1 BEGIN
  UPDATE cache_products SET price=2095 (chưa commit)
  EVICT Redis key
  [client B cache MISS và đọc DB đang commit price=1995]
  [client B populate Redis với price=1995]
T1 COMMIT

DB = 2095
Redis = 1995 (stale lại sau commit)
~~~

Đây là một race có thể xảy ra nếu cache bị evict **trước khi dữ liệu mới được commit**. Ngay cả khi DB update và cache evict đều thành công, thứ tự không phù hợp có thể cho kết quả stale.

### 14.2. Một hướng thiết kế: event sau commit

Ở một Spring application dùng JDBC transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CatalogProductUpdated(String sku) {}

@Service
class ProductPriceService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    ProductPriceService(
            JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void changePrice(String sku, long priceMinorUnits) {
        if (priceMinorUnits < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        int changed = jdbc.update(
            "update cache_products " +
            "set price_minor_units = ?, updated_at = now() " +
            "where sku = ?",
            priceMinorUnits, sku);
        if (changed != 1) {
            throw new IllegalStateException("Product not found");
        }

        // Transaction-bound event listener sẽ xử lý sau COMMIT.
        events.publishEvent(new CatalogProductUpdated(sku));
    }
}
~~~

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductUpdated(CatalogProductUpdated event) {
        Cache cache = cacheManager.getCache("catalog-products");
        if (cache == null) {
            throw new IllegalStateException("Catalog cache missing");
        }
        cache.evict(event.sku());
    }
}
~~~

Lời gọi từ caller phải đi qua **Spring-managed proxy** cho `ProductPriceService.changePrice` để `@Transactional` hoạt động. Khi transaction đã commit, listener `AFTER_COMMIT` được kích hoạt theo cơ chế Spring transaction event. Nếu listener là synchronous theo cấu hình, eviction có thể xảy ra trước khi lời gọi service proxy hoàn toàn trả về; nếu dùng async event processing, phải test bằng mốc hoàn tất thích hợp.

**Giới hạn quan trọng:** PostgreSQL COMMIT và Redis EVICT **không nguyên tử với nhau**. Nếu JVM chết giữa commit và eviction, cache vẫn stale cho đến TTL/repair; một exception ở listener có thể khiến caller thấy lỗi sau khi DB thực tế **đã commit**. Đây là lý do không suy từ HTTP `500` rằng DB không đổi. Với yêu cầu nhất quán mạnh, cần versioned cache key, distributed invalidation hoặc outbox/CDC/reconciliation có giám sát tương ứng.

### 14.3. Test hướng đến hợp đồng sau update

~~~gherkin
Scenario: Update giá có hiệu lực với cache sau commit
  Given PostgreSQL có SKU S với giá 1995 cent
    And Redis đã cache giá 1995 cho S
  When gọi Spring bean ProductPriceService.changePrice(S, 2095)
    And transaction cập nhật giá đã commit
  Then PostgreSQL có giá 2095
    And API GET S trả 2095 theo consistency contract
    And repository được gọi lại khi cache entry bị invalidated
    And không có key/cache value cũ còn được dùng cho S
~~~

Trong test này, **không** gắn `@Transactional` lên toàn test method nếu mục tiêu là `AFTER_COMMIT`; test-managed rollback có thể ngăn listener chạy. Nếu implementation dùng async invalidation, đợi theo điều kiện có timeout thay vì `Thread.sleep` cố định. Nếu ràng buộc consistency cho phép stale trong một khoảng, assertion phải phản ánh **SLA stale window** thực tế thay vì đòi cập nhật tức thời không có trong hợp đồng.

### 14.4. Vì sao `@CacheEvict` trên method cập nhật chưa chắc đủ?

~~~java
@CacheEvict(cacheNames = "catalog-products", key = "#p0")
@Transactional
public void updatePrice(String sku, long newPrice) { ... }
~~~

Hai annotation trên đều là AOP advice và **thứ tự advice/điểm chạy eviction so với commit** cần được hiểu theo cấu hình. Không tự khẳng định eviction luôn diễn ra sau DB COMMIT chỉ vì cả hai annotation nằm trên cùng method. Test phải chủ động tạo race/quan sát sau commit theo contract; nếu cần bảo đảm mốc sau commit, triển khai cơ chế tương ứng.

## 15. TTL: hết hạn không phải lúc nào cũng là xóa tức thì

### 15.1. TTL khi tạo key

Với Redis entry có TTL:

~~~text
SET key value EX 300
  -> Entry có thời gian sống khoảng 300 giây.

TTL key
  -> Số giây còn lại theo Redis, hoặc mã trạng thái nếu
     key không tồn tại / không có expiration.
~~~

Trong Spring Cache, TTL thường được cấu hình trên `RedisCacheManager`. Một số phiên bản Spring Data Redis mới hỗ trợ các kiểu TTL động/Time-to-Idle tùy cấu hình; **không mặc định mỗi cache hit sẽ reset TTL**. Test phải biết ứng dụng đang dùng fixed TTL, sliding expiration hay policy khác.

### 15.2. Test TTL nên kiểm tra những gì?

1. Sau cache miss, key đã được populate và có expiration theo policy.
2. Khi key còn hiệu lực, lời gọi là hit và repository count không tăng.
3. Sau khi TTL thực sự hết (hoặc dùng cơ chế thay thế hợp lệ trong test), lời gọi tiếp là miss và repository count tăng.
4. Cache value mới tương ứng trạng thái DB đã commit.

Không assert `TTL == 300` ở một thời điểm tùy ý: thời gian sẽ giảm từ khi Redis tạo key. Hãy dùng một khoảng dung sai hợp lý khi cần kiểm tra TTL, ví dụ `0 < TTL <= configuredSeconds`, và phân biệt key không tồn tại với key tồn tại nhưng không có expiration.

### 15.3. Tránh flaky do `sleep`

Test TTL 100 ms có thể fail ngẫu nhiên khi Docker/CI scheduler chậm; test TTL 5 phút bằng `Thread.sleep` thì quá đắt. Những lựa chọn tốt hơn:

- Test riêng với TTL vài giây và kiểm tra expiry bằng polling có timeout hữu hạn.
- Đơn vị kiểm thử kiểm tra rule tính TTL bằng fake clock nếu cache abstraction được thiết kế cho phép injection.
- Với integration test cần kiểm tra “expired → DB reload” nhưng không nhất thiết xác minh thời gian trôi, chủ động `cache.evict(key)` và đặt một test TTL riêng.
- Đọc TTL qua Redis khi test chính sách expiration, nhưng không phụ thuộc số giây bằng tuyệt đối.

Một lần `DEL` chủ động chỉ chứng minh eviction path, **không chứng minh TTL auto-expiration hoạt động**. Phải phân biệt hai mục tiêu.

### 15.4. TTL không thay version check

Với price/permission/stock thay đổi nhanh, một TTL ngắn chỉ thu hẹp *stale window*. Nếu hợp đồng yêu cầu “ngay sau commit phải thấy giá mới”, cần cơ chế invalidation/versioning và test đúng mốc, không tuyên bố một TTL ngắn là bằng chứng nhất quán mạnh.

## 16. Cache stampede: nhiều request cùng miss

Một cache key hết hạn đúng lúc nhiều client cùng đọc:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant R as Redis
    participant DB as PostgreSQL
    A->>R: GET hot-product
    B->>R: GET hot-product
    R-->>A: MISS
    R-->>B: MISS
    A->>DB: SELECT product
    B->>DB: SELECT product
    DB-->>A: ProductView
    DB-->>B: ProductView
    A->>R: SET hot-product
    B->>R: SET hot-product
~~~

Đây là *stampede* hoặc *thundering herd*: cùng một cache miss dẫn đến nhiều lần query PostgreSQL. Nếu chỉ test tuần tự, bạn sẽ không thấy vấn đề này.

### 16.1. Bất biến của test concurrent miss

Với 10 request cùng key, hãy phân biệt:

- **Bất biến dữ liệu:** mọi request đều nhận ProductView đúng, không có dữ liệu sai tenant/giá/currency.
- **Hiệu năng/tải:** DB không bị quá tải; số lần load có thể nhiều hơn một nếu chưa có single-flight.
- **Chính sách single-flight nếu có:** một request load và những request khác chờ/kế thừa kết quả.
- **Kết quả cache cuối:** Redis chứa entry hợp lệ, TTL hợp lệ.

Không tự assert “đúng một lần DB query” nếu implementation chỉ dùng `@Cacheable` thông thường và **không có bảo đảm chống stampede xuyên các instance**. Mọi request đồng thời có thể nhìn thấy Redis miss trước khi bất kỳ request nào populate key.

### 16.2. `sync = true` không tự là distributed lock đa instance

Spring Cache có `@Cacheable(sync = true)` để yêu cầu provider thực hiện đồng bộ việc load cùng key khi hỗ trợ. Nhưng mức đảm bảo cụ thể phụ thuộc cache provider, phiên bản, cấu hình và phạm vi process. Không mặc định một annotation mang lại **single-flight phân tán** giữa nhiều JVM hoặc pod, hay Redis lock bền vững trước crash.

Nếu sản phẩm đòi chính xác một backend load toàn cụm, cần một thiết kế riêng như distributed lock có timeout/fencing, coalescing theo key, preload hoặc stale-while-revalidate có kiểm soát, và test nhiều application instances thật. Không coi local concurrent test là chứng minh đầy đủ tính phân tán.

### 16.3. Kỹ thuật đồng bộ test

Một test concurrency nên sử dụng `CountDownLatch` hoặc barrier để nhiều thread cùng bắt đầu GET, có timeout hữu hạn và key mới:

~~~java
int clients = 8;
CountDownLatch ready = new CountDownLatch(clients);
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(clients);

List<Future<ProductView>> futures = new ArrayList<>();
for (int i = 0; i < clients; i++) {
    futures.add(pool.submit(() -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Start barrier timed out");
        }
        return catalogService.getBySku(sku);
    }));
}

try {
    if (!ready.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Workers not ready");
    }
    start.countDown();

    for (Future<ProductView> f : futures) {
        assertThat(f.get(10, TimeUnit.SECONDS).sku())
            .isEqualTo(sku);
    }
} finally {
    pool.shutdownNow();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Workers did not terminate");
    }
}
~~~

Đây là đoạn **mở rộng bên trong class integration test đã có `catalogService` và `sku` fixture**; cần import collections/concurrency/JUnit phù hợp và thực hiện setup/cleanup đúng vòng đời. Nó khởi động đồng thời nhiều lời gọi qua Spring-managed service bean, **không bảo đảm mọi thread đều đạt Redis GET cùng mili-giây**. Nếu cần chứng minh chính xác một race, thêm hook/barrier ở **ranh giới backend loader** do test kiểm soát, không dựa vào `Thread.sleep` ngẫu nhiên.

### 16.4. TTL jitter và hot keys

Nhiều key cùng được tạo một lúc với TTL cố định có thể expire đồng loạt. TTL jitter hoặc proactive refresh có thể giảm spike, nhưng phải thiết kế cho bộ cache manager và hợp đồng tính mới thực tế. Với cache là nguồn cho quyết định nhạy cảm như quyền truy cập/giá chốt đơn, không áp dụng stale-while-revalidate một cách tự động khi business không cho phép.

## 17. Race nguy hiểm hơn: miss cũ ghi đè sau invalidation

Ngay cả khi invalidation chạy **sau commit**, còn một cửa sổ khác:

~~~text
T0: Redis không có key SKU-S
T1: Reader A cache MISS
T2: Reader A SELECT PostgreSQL -> price = 1995 (kết quả cũ)
T3: Writer B UPDATE PostgreSQL -> price = 2095; COMMIT
T4: Writer B EVICT Redis key SKU-S
T5: Reader A SET Redis key -> 1995 (giá cũ đã được đọc ở T2)
T6: Reader C cache HIT -> 1995 (stale sau T3)
~~~

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant R as Redis
    participant DB as PostgreSQL
    participant B as Writer B
    A->>R: GET SKU-S -> MISS
    A->>DB: SELECT -> 1995
    Note over A: Chưa kịp populate Redis
    B->>DB: UPDATE price=2095; COMMIT
    B->>R: EVICT SKU-S
    A->>R: SET SKU-S=1995
    Note over R: Stale entry xuất hiện lại
~~~

Một transaction after-commit listener **không tự loại bỏ hoàn toàn** race này. Nếu consistency contract yêu cầu không được đọc cũ sau một mốc xác định, cần thiết kế thêm:

- **Versioned cache key** gắn với version dữ liệu hoặc epoch: reader cũ chỉ ghi key của version cũ, reader mới dùng key version mới.
- **Cache entry có version + conditional write/check** để dữ liệu có version cũ không ghi đè entry đã mới hơn.
- **Transactional event/outbox** phục vụ invalidation bền vững và reconciliation, đồng thời xử lý thứ tự sự kiện.
- **Short TTL + xác minh lại tại điểm commit nghiệp vụ** khi chỉ cần eventual consistency.
- Một số chiến lược double-delete/delayed invalidation có thể giảm xác suất nhưng **không phải chứng minh tuyệt đối** nếu không có bound/tính toán concurrency rõ.

### 17.1. Thiết kế test tái hiện race có kiểm soát

Thay vì `sleep` ở hai thread, đặt một barrier tại điểm **repository đã đọc 1995 nhưng trước cache put**, bằng test-only adapter cho `CacheWriter` hoặc một loader có hook:

~~~text
Thread A (read):
  Redis miss
  SELECT DB -> 1995
  signal oldValueRead
  await allowCachePut

Thread B (update):
  await oldValueRead
  UPDATE DB -> 2095; COMMIT
  EVICT Redis key
  signal allowCachePut

Thread A:
  PUT Redis 1995

Assert:
  - Nếu contract chỉ eventual consistency: ghi nhận stale và TTL/repair.
  - Nếu contract strong freshness: thiết kế bảo vệ version
    phải ngăn stale put hoặc khiến reader mới bỏ qua nó.
~~~

Không thể dễ dàng đặt barrier ở **giữa target method return và CacheInterceptor put** chỉ bằng cách chèn `Thread.sleep` trong repository. Nếu test cần kiểm soát chính xác, phải có abstraction/hook thích hợp ở tầng cache writer hoặc dùng test component riêng. Đó là lý do một bài integration test không nên giả vờ “đã tái hiện race” chỉ vì hai thread được submit cùng lúc.

## 18. Redis unavailable: cache là tối ưu hóa hay dependency bắt buộc?

Mô hình đọc có hai chính sách phổ biến:

### 18.1. Fail-closed

~~~text
Redis GET -> connection timeout/error
       -> request lỗi có kiểm soát
       -> repository có thể chưa được gọi
~~~

Policy này có thể hợp lý khi Redis giữ state bắt buộc (session, token revocation hoặc rate limit) và bypass Redis gây rủi ro bảo mật/consistency. Nhưng nếu Redis chỉ cache catalog public, fail-closed làm mất availability không cần thiết khi PostgreSQL còn khỏe.

### 18.2. Fail-open / bypass cache

~~~text
Redis GET -> timeout/error
       -> ghi metric/log cache failure
       -> đọc PostgreSQL trực tiếp
       -> trả response đúng nếu DB khỏe
       -> tùy policy: bỏ qua cache PUT, tránh timeout lặp
~~~

Với `@Cacheable`, fallback không được mặc định đảm bảo khi Redis throw exception. Ứng dụng có thể cấu hình `CacheErrorHandler` hoặc một resilience adapter ở read path, với phân loại **read error, write error, serialization error** rõ. Không âm thầm swallow mọi exception vì sẽ che lỗi cache nghiêm trọng và gây bùng tải DB.

### 18.3. Test lỗi Redis nên tránh phá hạ tầng của suite

Không `stop()` một Redis container **đang được nhiều Spring TestContext/test class chia sẻ** rồi để nó tắt cho các bài còn lại. Một test Redis outage có thể dùng:

- Dedicated Spring context + container riêng, không ảnh hưởng suite khác.
- Network fault proxy như Toxiproxy ở môi trường test cô lập, với cleanup/restore.
- Error-injection adapter tại cache boundary cho logic fallback (test này không tự chứng minh kết nối Redis, nên cần test Redis thật khác).
- Testcontainers riêng cho hạ tầng failure, có timeout hữu hạn và log.

### 18.4. Những assertion cần có

| Policy | Khi Redis unavailable | Điều cần chứng minh |
|---|---|---|
| Fail-open | API có thể trả dữ liệu DB đúng | Đã có DB read, body đúng, cache error được ghi nhận |
| Fail-closed | API trả lỗi kiểm soát | Không báo 404 giả, không lộ stack trace/secret |
| Circuit breaker | Bypass/cache reconnect theo policy | Không chờ Redis timeout trên mọi request trong thời gian breaker mở |
| Cache write error | DB đã trả ProductView, Redis PUT thất bại | Kết quả HTTP/fallback phù hợp, không biến DB read thành “not found” |
| Deserialization error | Entry tồn tại nhưng value không decode được | Xóa/quarantine hoặc fail theo policy; không trả object mặc định sai |

Nếu Redis không hoạt động nhưng test chỉ kiểm tra PostgreSQL bằng một query trực tiếp, test **chưa** kiểm chứng application read path và cũng chưa biết Spring Cache xử lý exception như thế nào.

## 19. Quan sát cache hit/miss trong môi trường chạy thật

### 19.1. Những số liệu hữu ích

| Metric/tín hiệu | Hỏi điều gì? | Phạm vi đo cần ghi rõ |
|---|---|---|
| Application cache hit/miss count | Bao nhiêu lần cache abstraction tìm thấy/mất entry? | Cache name, service/pod, time window |
| DB query count/load count | Cache có giảm số lần query database không? | Repository method, SQL, SKU/tenant |
| Redis GET/SET/DEL latency | Redis có trở thành bottleneck không? | Command, node, network |
| Cache hit ratio | Tỷ lệ hit so với tổng lookup | Denominator, warm-up period, traffic mix |
| Eviction/expiration rate | Vì sao key biến mất? | TTL, memory pressure, manual invalidation |
| Redis memory usage | Có vượt ngân sách cache không? | Keyspace và eviction policy |
| Cache stale-age | Dữ liệu trả có mới như contract không? | Product version, updatedAt, event offset |
| Fallback/error rate | Có đang bypass Redis và đẩy tải vào DB? | Cache read/write/deserialize failures |

Với Redis server, `INFO stats` có các số đếm như `keyspace_hits`/`keyspace_misses`, nhưng đây thường là **server-level counters** của nhiều client/key, không mặc nhiên là hit ratio riêng của một `@Cacheable` method. Trong integration test chia sẻ Redis, không dùng tăng `keyspace_hits` chung như oracle duy nhất cho SKU của mình.

Spring Actuator/Micrometer có thể xuất cache metrics khi cache manager/provider hỗ trợ và được cấu hình phù hợp; không giả định cache hit/miss metrics **luôn hiện sẵn** với mọi phiên bản/cấu hình RedisCacheManager. Cần xác minh metrics thực được bật, đặc biệt statistics RedisCache nếu ứng dụng muốn đo ở lớp Spring Cache.

### 19.2. Trace một request cụ thể

Một trace hữu ích có:

~~~text
traceId=...  GET /api/products/it-cache-a1
    CatalogService.getBySku
    CacheLookup name=catalog-products key=it-cache-a1 outcome=MISS
    ProductReadRepository.loadBySku
      SELECT cache_products WHERE sku=?
    CacheWrite name=catalog-products result=OK
    HTTP 200
~~~

Lần sau:

~~~text
traceId=...  GET /api/products/it-cache-a1
    CacheLookup name=catalog-products key=it-cache-a1 outcome=HIT
    HTTP 200
~~~

Đây là **mô hình log/trace mong muốn**, không phải output mặc định mà Spring Cache luôn phát ra. Muốn có log này, phải thêm instrumentation phù hợp và kiểm soát dữ liệu được ghi log (không lộ PII hoặc secret trong cache key).

### 19.3. Thước đo hiệu năng khác test hành vi

Sau khi chứng minh correctness bằng functional integration tests, có thể dùng load test riêng đo hit ratio, p95/p99 latency, DB QPS, connection pool và Redis memory dưới workload thực tế. **Không cố assert “HTTP phải dưới 5 ms” trong một JUnit integration test thông thường** trên runner nhiều biến động; đó dễ trở thành kiểm thử hiệu năng flaky thay vì kiểm tra đường đọc.

## 20. Ma trận test cần có cho đường đọc Redis → PostgreSQL

| ID | Given | When | Then cần quan sát | Boundary |
|---|---|---|---|---|
| CACHE-01 | Redis key chưa có; DB có sản phẩm | GET lần đầu | DB query một lần, Redis populate, HTTP đúng | API + Redis + DB |
| CACHE-02 | Redis có entry hợp lệ | GET cùng key lần hai | Repository không được gọi lại, body đúng | Cache proxy + Redis |
| CACHE-03 | Redis entry bị evict | GET lại | Repository được gọi thêm một lần, cache được ghi lại | Redis + DB |
| CACHE-04 | Key không tồn tại ở DB/cache | GET hai lần | HTTP `404`; với policy no-negative-cache, DB đọc hai lần | Cache miss vs DB miss |
| CACHE-05 | Redis có giá cũ, DB đã commit giá mới | GET trước invalidation | Stale được phát hiện bằng version/expected value | Consistency contract |
| CACHE-06 | Update qua service phát invalidation sau commit | GET sau commit | Giá mới theo SLA và key/version policy | Transaction + cache |
| CACHE-07 | TTL được cấu hình | Chờ expiry hoặc điều khiển policy test | Key hết hạn, DB reload, TTL mới hợp lệ | Redis expiration |
| CACHE-08 | Nhiều request cùng cold key | Chạy đồng thời có barrier | Body đúng, tải DB trong mức contract | Concurrent miss |
| CACHE-09 | Redis unreachable | GET sản phẩm tồn tại | Fail-open/closed theo policy, không biến lỗi thành 404 giả | Cache resilience |
| CACHE-10 | Redis có payload không deserialize được | GET | Reject/evict/fallback theo contract, không trả object sai | Serialization |
| CACHE-11 | DB unavailable, Redis entry còn hợp lệ | GET | Hit vẫn có thể trả dữ liệu nếu policy cho phép; ghi rõ freshness | Availability |
| CACHE-12 | Cùng SKU ở hai tenant | GET với hai tenant | Không lẫn value/authorization | Cache key design |
| CACHE-13 | Event cập nhật giá đến muộn hoặc lặp | Invalidation nhiều lần | Không hồi sinh giá cũ; eventual repair đúng | Messaging/invalidation |
| CACHE-14 | Test chạy lại/parallel | Nhiều SKU fixture riêng | Không phụ thuộc thứ tự, không xóa key/row của người khác | CI isolation |

Phân biệt mục tiêu **CACHE-05** và **CACHE-06**: một test chủ động tạo stale value nhằm chứng minh nguy cơ, test kia dùng service update thật để chứng minh chính sách xử lý. Đừng coi việc CACHE-05 trả dữ liệu stale là “hành vi mong muốn” của production trừ khi hợp đồng có quy định thời gian stale cho phép.

### 20.1. Test database down nhưng cache hit

Nếu yêu cầu của sản phẩm cho phép cache hit trong lúc DB unavailable, một phép thử riêng có thể:

1. Warm đúng key từ PostgreSQL khi DB còn khỏe.
2. Cố ý làm repository không truy cập được DB **trong môi trường test cô lập**.
3. Gọi API và chứng minh entry Redis hợp lệ vẫn trả kết quả đúng.
4. Evict key rồi gọi lại để xem DB failure được xử lý theo chính sách.

Không dừng một PostgreSQL Testcontainers instance đang được toàn bộ suite dùng chung mà không có phương án phục hồi. Test này còn phải xét dữ liệu có thể stale: việc Redis hit trả giá cũ khi DB đang down **không luôn được phép** với nghiệp vụ checkout, authorization hoặc ràng buộc an toàn khác.

### 20.2. Test nhiều tenant/locale bằng key thực

~~~gherkin
Scenario: Hai tenant có cùng SKU nhưng giá khác nhau
  Given tenant A có SKU S giá 1995
    And tenant B có SKU S giá 2995
  When tenant A GET S lần đầu rồi tenant B GET S
  Then tenant A nhận giá 1995
    And tenant B nhận giá 2995
    And Redis cache không dùng chung entry của A cho B
~~~

Nếu API auth/tenant context thay đổi kết quả, cache key phải bao gồm tenant hoặc ứng dụng phải cấu trúc cache không thể lẫn tenant. Việc kiểm chứng body và repository count riêng chưa đủ nếu có security data leakage; cần test cả authorization và cấu hình cache key thực.

## 21. Lỗi phổ biến khi viết test cache

| Anti-pattern | Vì sao sai hoặc yếu | Cách thay thế |
|---|---|---|
| Chỉ gọi endpoint hai lần, assert body giống nhau | Không chứng minh có hit | Repository count + Redis key + HTTP body |
| Đo “lần 2 nhanh hơn lần 1” | JIT, DB warm-up và CI jitter gây nhiễu | Assertion hành vi; benchmark tách riêng |
| Mock `RedisTemplate`/repository rồi gọi là Redis integration | Không có Redis/PostgreSQL thật | Testcontainers và SQL/Redis probe |
| Test dùng `new CatalogService` | Không đi qua Spring Cache AOP proxy | Inject Spring-managed bean |
| Self-invocation vào `@Cacheable` | Bỏ qua advice theo proxy mode | Tách cache boundary sang bean khác |
| Cache key chỉ có SKU trong hệ thống đa tenant | Rò dữ liệu giữa tenant | Key gồm mọi thuộc tính ảnh hưởng response |
| `redis.flushAll()` trong `@BeforeEach` | Xóa key của test/process khác | Evict đúng key theo owner |
| `delete from cache_products` không có WHERE | Xóa dữ liệu ngoài phạm vi | Cleanup theo SKU fixture |
| `@Transactional` bao toàn test rồi kiểm chứng after-commit | Test rollback che mốc commit/evict | Seed commit, service transaction thật, probe độc lập |
| Chỉ assert key Redis tồn tại | Value có thể lỗi serializer hoặc stale | Cache-hit read thật + version/value assertion |
| Đặt TTL 20 ms cho mọi test | Flaky dưới CI tải cao | TTL dài cho hit/miss, TTL test riêng |
| `Thread.sleep` để đợi invalidation/event | Không xác nhận completion | Poll có điều kiện và timeout |
| Dừng container dùng chung để giả lập Redis outage | Phá các test sau | Failure test với container/context riêng |
| Test nhận `404` khi Redis error rồi PASS | Nhầm cache infrastructure error với DB not found | Xác định fail-open/fail-closed contract |
| Bắt mọi Redis error rồi nuốt không log | Che lỗi, tăng tải DB ngoài ý muốn | Metrics/alerts/cache error policy |
| Mặc định `sync=true` đồng nghĩa lock toàn cluster | Provider có thể chỉ hỗ trợ local semantics | Distributed concurrency test nếu đó là yêu cầu |
| Chỉ nhìn `INFO keyspace_hits` server | Không gắn với đúng key/cache method | Instrument theo key/cache, đối chiếu DB reads |

## 22. Bài tập thực hành

### Bài tập A — Suy luận đường đọc theo các lần gọi

Ban đầu:

~~~text
PostgreSQL: product S -> {name:"A", price:1995}
Redis: không có catalog-products::S
Policy: @Cacheable + TTL 5 phút, no negative caching
~~~

Chuỗi:

1. `GET S` lần 1.
2. `GET S` lần 2.
3. SQL ngoài service cập nhật `price = 2095` và commit, **không evict**.
4. `GET S` lần 3.
5. Evict Redis key `S`.
6. `GET S` lần 4.

Hãy điền bảng:

| Lần GET | Cache hit/miss | Giá trả dự kiến | Số lần repository đã gọi (tích lũy) |
|---|---|---:|---:|
| 1 | Miss | 1995 | 1 |
| 2 | Hit | 1995 | 1 |
| 3 | Hit (stale) | 1995 | 1 |
| 4 | Miss sau evict | 2095 | 2 |

**Điều kiện:** Không có cache layer khác, không có TTL expiration trong khoảng này, request cùng một key, không có writer/reader khác và Redis thành công. Đây là kịch bản **chủ động cho thấy stale cache**, không phải thiết kế production lý tưởng.

### Bài tập B — Chứng minh Redis thật, không phải cache trong bộ nhớ

Một bài test hiện tại:

~~~java
var p1 = service.getBySku(sku);
var p2 = service.getBySku(sku);
assertThat(p2).isEqualTo(p1);
~~~

**Nhiệm vụ:** cải tiến để:

1. Dùng Spring-managed service bean qua proxy.
2. Assert `CacheManager` là RedisCacheManager theo cấu hình test.
3. Seed SKU riêng trong PostgreSQL Testcontainers; evict đúng cache key trước When.
4. Lần 1 kiểm tra repository count `+1`, Redis key tồn tại, body đúng.
5. Lần 2 kiểm tra repository count **không tăng**; deserialize Redis value thành ProductView đúng.
6. Evict key, đọc lần 3 và kiểm tra repository count `+1`.
7. Cleanup đúng Redis key/DB row kể cả khi assertion thất bại.

**Gợi ý:** có thể lấy `CatalogCacheFlowIT` ở phần 11 làm khung. Không thay Redis thật bằng Mockito mock, và không dùng dữ liệu `BOOK-73` chung cho toàn suite.

### Bài tập C — Chọn chính sách với data quan trọng

Đối với từng đối tượng, trả lời có được dùng giá trị stale không và tại boundary nào phải kiểm tra PostgreSQL:

| Dữ liệu | Câu hỏi hướng dẫn |
|---|---|
| Tên sản phẩm | Cho phép stale 30 giây có ảnh hưởng kinh doanh đáng kể? |
| Tồn kho hiển thị | UI có thể stale nhưng checkout có bảo vệ oversell bằng SQL atomic? |
| Giá khi chốt đơn | Có kiểm tra lại giá/khuyến mại trước commit không? |
| Quyền xem dữ liệu tenant | Key và invalidation có ngăn lộ dữ liệu sau khi quyền bị thu hồi? |
| Trạng thái thanh toán | Khi nào được hiển thị “đã thanh toán” theo sự kiện đã commit? |

Không có câu trả lời duy nhất cho mọi sản phẩm. Kết quả phụ thuộc hợp đồng consistency/SLA và rủi ro. Bài kiểm thử phải phản ánh quyết định ấy, thay vì ngầm xem cache hit là đúng cho mọi dữ liệu.

### Bài tập D — Cache stampede và race sau commit

Thiết kế hai bài khác nhau:

**Bài 1: Concurrent miss.** Tám client cùng đọc key S chưa có trong Redis. Dùng barrier cho thời điểm bắt đầu, kiểm tra body đúng và đếm số DB load. Nếu contract không có distributed single-flight, đừng assert đúng một load.

**Bài 2: Stale repopulation race.** Reader A đã đọc giá cũ nhưng chưa put cache; writer B commit giá mới và evict; reader A put giá cũ. Dùng hook/barrier tại **ranh giới đúng**, không dùng sleep. Đề xuất version-aware cache value/key hoặc consistency strategy khác để test có oracle mạnh.

### Bài tập E — Redis outage

Một team muốn Redis là **tối ưu hóa có thể bỏ qua** cho public catalog. Hãy xác định:

- Nếu Redis GET timeout còn PostgreSQL khỏe, API cần trả status/body gì?
- Nếu Redis PUT timeout sau khi SQL đọc thành công, có nên biến request thành `500` không?
- Nếu cả Redis và PostgreSQL đều lỗi, client nhận gì theo contract?
- Tăng tải DB khi bypass Redis có được circuit breaker/rate limiting bảo vệ không?
- Test nào dùng Redis/container thật và test nào có thể dùng fault-injection adapter?

**Gợi ý:** fail-open phải được triển khai bằng error policy rõ, có metrics/log và thử nghiệm; không tự có vì cache nằm trước repository. Kết quả và status phụ thuộc SLA của sản phẩm.

## 23. Checklist đánh giá integration test cache trước khi đưa vào CI

- [ ] Có **đường đọc được vẽ rõ**: client/API → Spring Cache → Redis → repository → PostgreSQL.
- [ ] Phân biệt cache miss với database miss, cache hit với HTTP cache/CDN hit.
- [ ] Seed fixture có SKU/key riêng trước test và bảo đảm PostgreSQL đã commit trước request.
- [ ] Spring-managed service được gọi qua proxy; caching đã bật và `CacheManager` là Redis thật.
- [ ] Redis và PostgreSQL chạy qua Testcontainers, driver/connection details trỏ đúng endpoint.
- [ ] Test đầu tiên bắt đầu từ Redis key không tồn tại, không tin rằng “container mới” luôn có cache rỗng.
- [ ] Sau miss, assert ProductView đúng, repository đọc PostgreSQL và Redis có entry.
- [ ] Sau hit, assert repository không bị gọi lại, body/value vẫn giữ nguyên ý nghĩa.
- [ ] Test eviction và expiration là **hai trường hợp khác nhau**.
- [ ] Có test sản phẩm không tồn tại và policy negative caching/null rõ ràng.
- [ ] Có test cập nhật DB và invalidation **sau commit**, cùng giới hạn consistency/stale.
- [ ] Có quy tắc key cho tenant/currency/locale/quyền truy cập, tránh cache dữ liệu của người khác.
- [ ] Có test Redis failure theo fail-open/fail-closed policy, không nhầm lỗi connection thành `404`.
- [ ] Có test serialization thật qua Redis và khả năng đọc lại value sau khi cache hit.
- [ ] Có test concurrency khi sản phẩm cần chống stampede hoặc stale repopulation.
- [ ] Counter/metrics có scope theo key/cache name; không dùng latency hoặc global Redis INFO làm oracle duy nhất.
- [ ] Không `FLUSHALL`, `FLUSHDB` hay `TRUNCATE` tài nguyên dùng chung để cleanup một scenario.
- [ ] Không dùng `@Transactional` trên test khi cần xác minh service commit và after-commit eviction.
- [ ] Redis/database container lifecycle không lệch Spring TestContext cache; Docker runner đủ tài nguyên.
- [ ] Có timeout hữu hạn, correlation ID, log SQL/Redis phù hợp và diagnostics khi CI fail.
- [ ] Build/CI thực sự chạy class `*IT`; kết quả xanh không chỉ do integration suite bị skip.

## 24. Tổng kết

**Cache miss và cache hit là hai nhánh đọc khác nhau, không phải hai kiểu HTTP response.** Với cache-aside trong Spring, lần miss đi từ `@Cacheable` proxy tới Redis, rồi xuống repository và PostgreSQL thật trước khi populate cache; lần hit lấy value đã serialize từ Redis và có thể bỏ qua truy vấn database. Integration test đáng tin cần chứng minh **cả nội dung nghiệp vụ lẫn nguồn đọc thực tế** bằng Redis key, repository/query counter theo owner và SQL probe độc lập — không chỉ dùng thời gian phản hồi hay so sánh hai JSON giống nhau.

Giá trị cache còn phải đúng theo hợp đồng tính mới, tenant, currency và transaction boundary. Update sau commit, eviction, TTL, negative caching, concurrent miss, stale repopulation, Redis outage và serializer có thể làm dữ liệu sai dù cache vẫn “hit”. Kết hợp JUnit, Spring TestContext, PostgreSQL + Redis Testcontainers, fixture cô lập và những assertion theo ranh giới giúp phát hiện sớm các lỗi này và giữ bộ integration test ổn định trong CI.
