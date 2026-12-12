# TTL, expiration và đồng bộ thời gian chờ trong test

> **Chương:** Cache và Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học kết hợp JUnit, Spring TestContext, Redis và PostgreSQL Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm tra hành vi cache một cách ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **TTL (time to live)**, thời điểm hết hạn logic và cơ chế Redis xóa key, không coi một thời điểm hẹn giờ là một callback chính xác.
2. Đọc và diễn giải đúng kết quả `TTL`/`PTTL`: thời gian còn lại, `-1` không có expiration, `-2` không tồn tại.
3. Phân biệt **TTL của dữ liệu cache**, **time-to-idle**, **timeout kết nối/lệnh Redis**, **timeout HTTP**, **độ trễ hội tụ** và **deadline của JUnit test**.
4. Cấu hình TTL bằng Redis command và `RedisCacheManager`; hiểu ảnh hưởng của `SET`, `EXPIRE`, `PERSIST`, cache hit và `@CacheEvict` đến vòng đời key.
5. Viết JUnit/Spring Boot integration test chạy Redis thật bằng Testcontainers, dùng `Awaitility` hoặc polling có deadline để kiểm tra expiration mà **không dựa vào `Thread.sleep` cố định**.
6. Thiết kế bài test **PostgreSQL → service → Redis cache** để quan sát hit, dữ liệu cũ trong TTL, miss sau expiration và reload từ nguồn thật.
7. Kiểm soát namespace, cache pollution, context cache, race, timeout budget và báo cáo lỗi khi chạy song song trên CI.
8. Xác định ranh giới mà TTL test **chưa chứng minh**: tính nhất quán tức thời, hiệu lực trên mọi Redis node, sự kiện expiration đúng mili giây hoặc hoàn thành tác vụ downstream.

## 1. Tình huống: dữ liệu đúng nhưng test vẫn thất bại vì thời gian

Giả sử `Catalog API` đọc giá sản phẩm từ PostgreSQL và cache vào Redis trong **5 giây**:

```text
GET /catalog/BOOK-1/price
    -> CatalogController
    -> CachedPriceService
    -> Redis (cache-aside)
    -> PostgreSQL (khi cache miss)
```

Một kịch bản thực tế:

1. Lần đầu API đọc giá `1500` minor units từ database rồi lưu cache.
2. Admin đổi giá thành `2100` trong database.
3. Trong khoảng TTL cho phép, API có thể tiếp tục trả giá cũ `1500` theo chính sách cache-aside.
4. Khi cache entry hết hạn, request tiếp theo đọc lại giá mới `2100`.

Bài test viết vội:

```java
priceService.priceMinor(sku); // Warm cache.
jdbc.update("UPDATE catalog_prices SET price_minor = 2100 WHERE sku = ?", sku);
Thread.sleep(5000);
assertThat(priceService.priceMinor(sku)).isEqualTo(2100L);
```

có ít nhất bốn vấn đề:

- Không rõ mốc **bắt đầu TTL** là lúc nào: khi phương thức Java bắt đầu, khi database query hoàn thành hay khi Redis xử lý lệnh ghi?
- `Thread.sleep(5000)` không bảo đảm Redis đã nhận lệnh, network latency và scheduler ổn định đúng mốc; ngược lại nó cũng gây chậm test không cần thiết.
- Nếu Redis command bị timeout, cache bị xóa vì eviction hoặc test khác ghi trùng key, kết quả có thể giống “đã hết TTL” mà nguyên nhân khác.
- Nếu lần gọi cuối vẫn trả giá cũ, ta cần biết key còn TTL không, hay service trả dữ liệu sai từ một cache khác.

**Nguyên tắc:** Test cần kiểm tra **điều kiện quan sát được** trong một **deadline hữu hạn**, thay vì đoán thời gian chính xác dựa trên `sleep`.

## 2. TTL là hợp đồng về thời gian sống, không phải bộ hẹn giờ callback

### 2.1. Redis lưu thời điểm hết hạn

Redis có thể gắn thời điểm hết hạn cho một key. Khi thời điểm đó đã qua, key được xem là hết hạn. Redis có cơ chế **lazy expiration** khi key được truy cập và **active expiration** để dọn các key hết hạn theo chu kỳ.

Vì vậy cần phân biệt:

- **Hết hạn logic:** key không còn được trả như dữ liệu còn hiệu lực sau deadline.
- **Giải phóng bộ nhớ vật lý:** Redis có thể xóa key expired bằng đường lazy/active, không nhất thiết đúng mili giây của deadline.
- **Thông báo expiration:** nếu bật keyspace notifications, sự kiện `expired` phản ánh thời điểm Redis thực hiện xóa, không phải một lịch hẹn chính xác để ứng dụng dựa vào.

**Đối với integration test cache**, hãy ưu tiên hỏi “`GET` có còn trả dữ liệu không?” và “service có tải lại giá từ nguồn authoritative không?”, thay vì đo chính xác “key đã bị xóa khỏi bộ nhớ vào mili giây N?”.

### 2.2. Các lệnh liên quan

```redis
SET it:sku:1 "1500" EX 5
TTL it:sku:1
PTTL it:sku:1
GET it:sku:1
PERSIST it:sku:1
DEL it:sku:1
```

Ví dụ lệnh Redis CLI; **không chạy các lệnh này trên database dùng chung** nếu không sở hữu namespace.

| Lệnh / tùy chọn | Tác dụng | Ý nghĩa khi test |
| --- | --- | --- |
| `SET key value EX seconds` | Ghi giá trị và đặt TTL bằng giây | Sau lệnh, key có expiration |
| `SET key value PX milliseconds` | Ghi và đặt TTL bằng mili giây | Hữu ích cho TTL ngắn |
| `EXPIRE key seconds` | Gán/đổi TTL cho key hiện có | Có thể làm mới deadline |
| `PEXPIRE key milliseconds` | Gán TTL theo mili giây | Tránh làm tròn theo giây |
| `EXPIREAT` / `PEXPIREAT` | Đặt thời điểm hết hạn tuyệt đối | Phải hiểu đồng hồ và kiểu timestamp |
| `TTL key` | Thời gian còn lại theo **giây** | Không phù hợp so chính xác vài mili giây |
| `PTTL key` | Thời gian còn lại theo **mili giây** | Dùng để xem TTL ngắn và sentinel |
| `PERSIST key` | Bỏ expiration, giữ giá trị | TTL chuyển về không có hạn |
| `DEL key` | Xóa key ngay | Khác expiration tự nhiên |
| `GETEX key EX ...` | Đọc và đổi expiration trong một lệnh | Cơ sở cho một số chiến lược time-to-idle |
| `SET ... KEEPTTL` | Ghi đè giá trị nhưng giữ TTL hiện có | Phụ thuộc lệnh/phiên bản Redis được hỗ trợ |

### 2.3. Kết quả đặc biệt của `TTL` và `PTTL`

| Kết quả | Ý nghĩa | Cách hiểu trong test |
| --- | --- | --- |
| Số **không âm** | Thời gian còn lại, đơn vị giây hoặc ms | Key có expiration tại thời điểm Redis xử lý lệnh |
| `-1` | Key tồn tại nhưng **không có expiration** | Có thể cache entry được ghi không TTL, hoặc `PERSIST` đã chạy |
| `-2` | Key **không tồn tại** (bao gồm key đã hết hạn) | Điều kiện phù hợp để assert cache entry biến mất |
| `0` | Còn rất ít thời gian theo đơn vị/độ phân giải | Không đồng nghĩa Redis đã xóa key |

Redis `TTL` trả thời gian theo giây và có làm tròn/độ phân giải không phù hợp assertion quá sát. Với TTL hai giây, việc test nhìn thấy `TTL=1` sau một phần giây là bình thường. `PTTL` giúp kiểm tra độ phân giải tốt hơn nhưng vẫn **không** nên assert `PTTL == 2000` ngay sau lệnh ghi.

### 2.4. `PTTL` không phải “đồng hồ hoàn hảo”

Giả sử test ghi với `PX 3000` rồi đọc `PTTL`:

```text
SET key value PX 3000
(network + Redis scheduling + client runtime)
PTTL key  -> có thể trả 2992, 2920, 2400, ...
```

Expected tốt hơn là một **khoảng hợp lý** (chẳng hạn từ lớn hơn 0 đến không quá 3000ms, nếu đọc đủ sớm). Không dùng assert chính xác 3000ms, cũng không giả định máy CI sẽ luôn phản hồi dưới 10ms.

## 3. Những hành vi dễ làm TTL khác dự kiến

### 3.1. Ghi đè giá trị có thể bỏ TTL cũ

Trên Redis, lệnh `SET key newValue` thông thường **thay giá trị và bỏ expiration đang có**, trừ khi dùng tùy chọn giữ TTL hoặc đặt expiration mới. Vì vậy một service tưởng mình đã ghi TTL 5 giây nhưng sau đó có một lệnh SET không TTL có thể khiến key sống vô hạn.

```redis
SET it:price:1 "1500" EX 5
PTTL it:price:1
SET it:price:1 "2100"
PTTL it:price:1
```

Lần `PTTL` cuối có thể trả `-1`. Đây là kịch bản nên có test khi application dùng nhiều code path cùng ghi một key.

Ngược lại, một số lệnh thay đổi giá trị nhưng không thay key như `INCR` hay `HSET` có thể **giữ** thời hạn hiện có theo semantics Redis. Đừng áp dụng quy tắc `SET` cho mọi Redis command; test phải phản ánh lệnh thật của application.

### 3.2. Đọc bằng `GET` không tự gia hạn TTL

Một cache hit bằng `GET` thông thường **không làm mới TTL**. Nếu key được ghi lúc T0 với TTL 5s, nhiều lần đọc ở T1/T2/T3 không tự biến nó thành “5 giây kể từ lần đọc gần nhất”.

Đó là sự khác biệt giữa:

- **Time-to-live cố định từ lúc write/refresh:** hết hạn sau một thời gian kể từ lần đặt entry.
- **Time-to-idle (TTI, sliding expiration):** hết hạn sau một khoảng **không được truy cập**, nếu implementation có chủ đích refresh deadline khi đọc.

Spring Data Redis ở những phiên bản hỗ trợ có cơ chế TTI dựa trên lệnh như `GETEX`, cần Redis phiên bản hỗ trợ và cấu hình rõ (ví dụ `RedisCacheConfiguration.enableTimeToIdle()` khi API đó có mặt). **Không giả định Spring `@Cacheable` tự bật sliding expiration**.

### 3.3. TTL khác eviction

Một Redis key có thể biến mất **trước TTL** do:

- Ứng dụng chủ động `DEL` hoặc `@CacheEvict`.
- Memory policy/`maxmemory` eviction khi áp lực bộ nhớ.
- Namespace bị test khác dọn hoặc Redis được restart/reset.
- Cache key serialization/prefix thay đổi khiến application không còn tra đúng key.

Vì vậy một cache miss **không chứng minh** key hết TTL. Muốn test đúng TTL, phải có môi trường Redis cô lập và kiểm tra TTL của key mà test sở hữu.

### 3.4. Không dùng keyspace notification làm đồng hồ kiểm thử

Redis keyspace notifications không được bật mặc định trong mọi cấu hình; subscriber có thể bỏ lỡ notification khi không kết nối, và event `expired` gắn với lúc Redis thực sự xóa key. Nó không cung cấp lịch sự kiện bền vững như Kafka.

Nếu mục tiêu là expire key, nên assert `GET == null` / `PTTL == -2` bằng polling. Nếu mục tiêu nghiệp vụ là **xử lý một tác vụ chính xác lúc đến hạn**, dùng một scheduler/queue bền vững phù hợp thay vì xem Redis key expiration event là cơ chế đảm bảo delivery.

## 4. Năm loại “thời gian chờ” không được trộn lẫn

Trong integration test có HTTP API, Redis, PostgreSQL và đôi khi Kafka, ít nhất có các đồng hồ sau:

| Loại thời gian | Ví dụ | Có làm key Redis hết hạn không? |
| --- | --- | --- |
| **Cache TTL** | Giá cache sống 5s | Có, là policy sống của entry |
| **Client connect timeout** | Lettuce kết nối Redis tối đa 1s | Không; chỉ giới hạn kết nối |
| **Redis command/read timeout** | Một lệnh GET/SET tối đa 2s | Không; chỉ giới hạn chờ phản hồi |
| **HTTP request timeout** | API phải trả trong 4s | Không; có thể hủy request phía client |
| **Test deadline** | Awaitility đợi condition tối đa 12s | Không; chỉ giới hạn thời gian chứng minh điều kiện |
| **Downstream eventual consistency** | Outbox relay và consumer cần hội tụ | Không, là đặc tính workflow khác |

Một bài test dễ nhầm `spring.data.redis.timeout=2s` là “Redis cache entry có TTL 2s”. **Sai:** thuộc tính timeout này giới hạn thời gian giao tiếp/operation với Redis (tùy client/version), không phải thời gian sống của dữ liệu.

### 4.1. Ví dụ budget thời gian

Giả sử cache TTL 3s:

```text
Redis connect timeout:      1s
Redis command timeout:      2s
HTTP client timeout:        4s
Cache TTL:                  3s
Awaitility deadline:       10s
CI test task timeout:       > deadline + startup budget
```

Các giá trị chỉ là **ví dụ thiết kế**, không phải công thức chung. Mối quan hệ cần bảo đảm: deadline của test đủ bao trùm expiration, polling, network latency và một vài lần đọc lại; nhưng không được chờ vô hạn. Timeout liên lạc nên ngắn để lỗi hạ tầng được báo sớm, thay vì để test mãi tìm một key trên Redis không sẵn sàng.

Cần tính cả **thời gian khởi động container/context** tách khỏi deadline kiểm chứng expiration; nếu test chờ cả container boot dưới một `atMost` quá ngắn, sẽ thất bại vì startup chứ không phải TTL.

### 4.2. Cấu hình timeout và TTL là hai nơi khác nhau

Một file Spring Boot test profile có thể chứa:

```yaml
spring:
  data:
    redis:
      connect-timeout: 1s
      timeout: 2s
  cache:
    type: redis
    redis:
      time-to-live: 5s
      cache-null-values: false
```

**Lưu ý:** Thuộc tính `spring.cache.redis.time-to-live` áp dụng cho **Redis CacheManager do Spring Boot auto-configure theo điều kiện**. Nếu project tự tạo `RedisCacheManager` bean và cấu hình cacheDefaults riêng, không mặc nhiên cho rằng property này sẽ ghi đè TTL của bean tùy chỉnh.

`spring.data.redis.connect-timeout` và `spring.data.redis.timeout` là cấu hình client trong những phiên bản Spring Boot hỗ trợ; connection pool, socket, timeout của HTTP client hay broker có thể cần cấu hình riêng.

## 5. Chọn TTL theo nghiệp vụ, không theo tốc độ test

TTL là quyết định giữa **độ mới dữ liệu**, **độ tải database/upstream**, **khả năng chịu lỗi** và **rủi ro hiển thị dữ liệu cũ**.

| Dữ liệu | Hướng thiết kế | Vì sao |
| --- | --- | --- |
| Giá tham khảo hiển thị | TTL ngắn theo SLA và invalidation khi thay đổi | Có thể chấp nhận chậm cập nhật rất ngắn nếu contract cho phép |
| Quyền truy cập hoặc token revocation | Cẩn trọng với TTL; thường cần cơ chế thu hồi/kiểm tra mạnh | Dữ liệu cũ có thể gây lỗi bảo mật |
| Inventory có tranh chấp | Không lấy cache làm nguồn sự thật cho quyết định trừ hàng | Quyết định cuối cần transaction/locking ở nguồn authoritative |
| Catalog static ít thay đổi | TTL dài hơn hoặc invalidate theo event | Giảm tải nguồn |
| Negative cache (không tìm thấy SKU) | TTL riêng thường ngắn và có policy | Không để dữ liệu mới xuất hiện bị che quá lâu |
| Idempotency record | TTL gắn với thời hạn replay mà contract bảo đảm | Hết TTL quá sớm có thể phát sinh duplicate side effect |
| Session/security state | TTL và idle expiration theo hợp đồng phiên | Cần kiểm tra logout, refresh và concurrent access |

**Đừng** lấy TTL production hàng giờ rồi bắt JUnit `sleep` hàng giờ. Trong test profile có thể dùng TTL ngắn nhưng **cùng code path và cơ chế cấu hình**; đối với timeout đáng tin cậy, dùng polling và khoảng đệm hợp lý.

### 5.1. TTL không thay cho invalidation

Nếu business bắt buộc cập nhật giá **ngay sau khi admin sửa**, chỉ có TTL 5 giây sẽ cho phép dữ liệu cũ tồn tại trong 5 giây. Phải có chiến lược `@CacheEvict`/`@CachePut` hoặc invalidation event (và xét race với commit). TTL chỉ là **safety net** cho dữ liệu cache không được làm mới, không tự bảo đảm consistency tức thời.

### 5.2. Invalidation cần gắn với transaction boundary

Giả sử update database và xóa Redis key:

```text
BEGIN DB TRANSACTION
UPDATE catalog_prices ...
DEL Redis cache key
ROLLBACK DB TRANSACTION
```

Cache đã bị xóa, nhưng database rollback; lần đọc sau có thể repopulate giá cũ. Ngược lại, nếu key bị xóa **trước khi commit** mà request đọc song song repopulate từ database cũ, sau commit cache có thể lại chứa stale value.

Vì vậy phải thiết kế chính sách cache consistency có chủ đích: after-commit eviction, transactional event, outbox/invalidation event, versioned cache key hoặc cơ chế khác tùy yêu cầu. `@CacheEvict` và `@Transactional` gắn lên cùng method **không tự bảo đảm** thứ tự an toàn trong mọi AOP/advice configuration.

## 6. Kiểm tra TTL trong Redis Testcontainers: dùng `PTTL` và polling

### 6.1. Mục tiêu của bài low-level

Test cần chứng minh trên Redis thật:

1. Key `it:ttl:{UUID}` được ghi kèm expiration.
2. `PTTL` ban đầu không phải `-1`.
3. Trong thời hạn phù hợp, key có giá trị.
4. Sau deadline, `GET` không còn trả key và `PTTL` trả `-2`.
5. Cleanup chỉ xóa key do test tạo.

Đây là test **giao thức Redis**, chưa chứng minh `@Cacheable` hoặc business service đang đọc đúng cache.

### 6.2. Vì sao dùng Awaitility thay vì `Thread.sleep`?

Sai:

```java
redis.opsForValue().set(key, "marker", Duration.ofSeconds(3));
Thread.sleep(3000);
assertThat(redis.opsForValue().get(key)).isNull();
```

Đúng hướng hơn:

```java
redis.opsForValue().set(key, "marker", Duration.ofSeconds(3));

await().atMost(Duration.ofSeconds(8))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() ->
           assertThat(redis.opsForValue().get(key)).isNull());
```

Polling có thể pass ngay sau khi điều kiện đúng, không phải chờ thêm, và thất bại kèm deadline nếu Redis không expire. Nhưng **đừng đặt deadline nhỏ hơn TTL**: nếu TTL=3s mà `atMost=2s`, bài test sai từ đầu. Không nên sử dụng các lệnh đọc có side effect refresh TTL (ví dụ `GETEX`) trong vòng polling kiểm tra fixed TTL.

## 7. Integration test đầy đủ: Spring Cache → Redis + PostgreSQL

### 7.1. Hợp đồng và schema giả định

Ví dụ Spring Boot MVC/JDBC có bảng:

```sql
-- V1__create_catalog_prices.sql
CREATE TABLE catalog_prices (
    sku         VARCHAR(100) PRIMARY KEY,
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Trong ứng dụng mẫu:

- `CachedPriceReader.priceMinor(sku)` được đánh dấu `@Cacheable(cacheNames="catalogPrices")`.
- Nguồn authoritative là PostgreSQL; một cache miss thực thi `SELECT`.
- Spring Cache sử dụng `RedisCacheManager` với TTL 5 giây.
- Cache key mặc định có dạng `catalogPrices::{sku}` khi không tùy chỉnh prefix/key serializer.
- Khi database được update trực tiếp trong test, cache **không tự biết**; trong TTL, đọc có thể nhận giá cũ. Sau expiration, đọc lại từ DB và nạp cache mới.

**Đây là hợp đồng demo** nhằm kiểm chứng TTL/cache-aside, không phải gợi ý để production cho phép cập nhật giá trực tiếp mà không invalidate. Ở ứng dụng thật, hãy test thêm đường update có cache invalidation theo chính sách business.

### 7.2. Ví dụ một lớp test JUnit/Spring Boot

Mẫu dưới đây dùng Spring Boot 3.1+, Java 17+, Spring Data Redis/Lettuce, Spring Cache, Spring JDBC, Redis 7.x, PostgreSQL Testcontainers và Awaitility. Schema phải được tạo bằng migration của application trước khi test chạy.

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(CacheTtlIntegrationIT.CacheTestBeans.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CacheTtlIntegrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redisContainer =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.2-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host",
                redisContainer::getHost);
        registry.add("spring.data.redis.port",
                () -> redisContainer.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate redis;
    @Autowired JdbcTemplate jdbc;
    @Autowired CachedPriceReader priceReader;

    @TestConfiguration(proxyBeanMethods = false)
    @EnableCaching
    static class CacheTestBeans {

        @Bean
        RedisCacheManager cacheManager(RedisConnectionFactory factory) {
            RedisCacheConfiguration defaults =
                    RedisCacheConfiguration.defaultCacheConfig()
                            .entryTtl(Duration.ofSeconds(5))
                            .disableCachingNullValues();

            return RedisCacheManager.builder(factory)
                    .cacheDefaults(defaults)
                    .build();
        }

        @Bean
        CachedPriceReader cachedPriceReader(JdbcTemplate jdbc) {
            return new CachedPriceReader(jdbc);
        }
    }

    public static class CachedPriceReader {

        private final JdbcTemplate jdbc;

        public CachedPriceReader(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        @Cacheable(cacheNames = "catalogPrices", key = "#p0")
        public long priceMinor(String sku) {
            return jdbc.queryForObject("""
                    SELECT price_minor FROM catalog_prices
                    WHERE sku = ?
                    """, Long.class, sku);
        }
    }

    @Test
    void redisKeyExpiresAndPttlReportsMissingKey() {
        String key = "it:ttl:" + UUID.randomUUID();

        try {
            redis.opsForValue().set(
                    key, "marker", Duration.ofSeconds(3));

            assertThat(redis.opsForValue().get(key))
                    .isEqualTo("marker");

            Long ttlMs = redis.getExpire(
                    key, TimeUnit.MILLISECONDS);
            assertThat(ttlMs).isNotNull();
            assertThat(ttlMs).isBetween(1L, 3000L);

            await().atMost(Duration.ofSeconds(9))
                    .pollInterval(Duration.ofMillis(100))
                    .untilAsserted(() -> {
                        assertThat(redis.opsForValue().get(key))
                                .isNull();
                        assertThat(redis.getExpire(
                                key, TimeUnit.MILLISECONDS))
                                .isEqualTo(-2L);
                    });
        } finally {
            redis.delete(key);
        }
    }

    @Test
    void cacheReloadsFromPostgresAfterTtl() {
        String sku = "IT-" + UUID.randomUUID();
        String cacheKey = "catalogPrices::" + sku;

        jdbc.update("""
                INSERT INTO catalog_prices (sku, price_minor)
                VALUES (?, ?)
                """, sku, 1500L);

        try {
            // Cache miss đầu tiên: đọc PostgreSQL và ghi Redis.
            assertThat(priceReader.priceMinor(sku))
                    .isEqualTo(1500L);

            Long ttlMs = redis.getExpire(
                    cacheKey, TimeUnit.MILLISECONDS);
            assertThat(ttlMs).isNotNull();
            assertThat(ttlMs).isBetween(1L, 5000L);

            // Thay nguồn authoritative nhưng KHÔNG invalidate:
            // chủ đích kiểm chứng dữ liệu cũ trong fixed TTL.
            jdbc.update("""
                    UPDATE catalog_prices
                    SET price_minor = ?
                    WHERE sku = ?
                    """, 2100L, sku);

            assertThat(priceReader.priceMinor(sku))
                    .isEqualTo(1500L);

            // Poll điều kiện nghiệp vụ, không ngủ cố định.
            await().atMost(Duration.ofSeconds(12))
                    .pollInterval(Duration.ofMillis(100))
                    .untilAsserted(() ->
                        assertThat(priceReader.priceMinor(sku))
                                .isEqualTo(2100L));

            Long fromDb = jdbc.queryForObject("""
                    SELECT price_minor FROM catalog_prices
                    WHERE sku = ?
                    """, Long.class, sku);
            assertThat(fromDb).isEqualTo(2100L);
        } finally {
            // Không dùng FLUSHALL/FLUSHDB; chỉ dọn đúng key/row.
            redis.delete(cacheKey);
            jdbc.update("""
                    DELETE FROM catalog_prices WHERE sku = ?
                    """, sku);
        }
    }
}
```

### 7.3. Điều kiện để ví dụ hoạt động

- Cần một `@SpringBootApplication` thật trong project hoặc cấu hình `@SpringBootTest(classes=...)` tương ứng.
- PostgreSQL schema phải được Flyway/Liquibase migration tạo trước khi test. Test dùng `JdbcTemplate` và JDBC driver, không phải JPA.
- Redis client/spring-data-redis được Spring Boot auto-configure; `StringRedisTemplate` và `RedisConnectionFactory` phải hiện diện.
- `@EnableCaching` bật Spring Cache interception; `CachedPriceReader` phải được gọi **qua bean do Spring quản lý**, không qua `new CachedPriceReader(...)` hay self-invocation của cùng object.
- Bean `RedisCacheManager` trong `CacheTestBeans` tạo TTL 5s cho demo. Nó có thể xung đột với một `CacheManager` có sẵn trong ứng dụng; trong repository thật hãy chọn một cấu hình nguồn chủ và điều chỉnh `@Import`/bean name/`@Primary` nếu cần, **không dùng hai CacheManager bất định**.
- `@ServiceConnection` áp dụng cho PostgreSQL container ở các phiên bản Spring Boot hỗ trợ, còn Redis `GenericContainer` được nối bằng `@DynamicPropertySource`. Container không được mở port cố định.
- Nếu dự án thay đổi key prefix hoặc key serializer, `catalogPrices::` không còn là key thật. Test nên dùng đúng `RedisCacheConfiguration` và key policy đã công bố.
- `Long` được Spring Redis Cache mặc định có thể serialize bằng JDK serialization; test không cần tự giải mã bytes mà chỉ đo TTL của **Redis key** và gọi bean qua cache abstraction.
- Ví dụ không chạy HTTP server (`webEnvironment=NONE`) vì mục tiêu là **service → Redis → PostgreSQL**. Để kiểm tra cả HTTP contract, bổ sung bài `RANDOM_PORT` và test endpoint thực.

### 7.4. Chính xác test chứng minh gì?

| Bước | Bằng chứng có được | Không suy ra |
| --- | --- | --- |
| Redis `SET` + `PTTL > 0` | Key được gắn expiration thực | Key sẽ bị xóa vật lý đúng tại mốc 3.000ms |
| `GET` trả `null`, `PTTL=-2` | Key không còn tồn tại khi quan sát | Có keyspace notification đáng tin cậy |
| Lần đầu `priceMinor` trả 1500 | Service có thể đọc giá và trả kết quả | Một mình nó chưa chứng minh cache hit |
| DB đổi 2100, service vẫn trả 1500 trong TTL | Đã có dữ liệu cũ được phục vụ từ cache | TTL sẽ luôn là 5s chính xác trong mọi môi trường |
| Sau deadline, service trả 2100 | Cache miss/reload và dữ liệu PostgreSQL mới có hiệu lực | Update DB khác luôn được phản ánh ngay lập tức |
| Cleanup đúng key/row | Fixture test không để lại giá/key của nó | Mọi state của dependency khác đã được dọn |

**Một lưu ý về flakiness:** Assertion “vẫn trả 1500 ngay sau khi DB update” phụ thuộc test không bị hệ thống tạm dừng **lâu hơn 5s** giữa hai thao tác. Với CI rất chậm, có thể tách thành một test cache-hit có TTL dài hơn và một test expiration với TTL ngắn; không nên tăng `Thread.sleep`. Bài trên ưu tiên minh họa một hành trình đầy đủ, và cần điều chỉnh thời gian theo điều kiện CI thực tế.

### 7.5. Vì sao dùng key riêng?

Redis container có thể sống qua nhiều test method trong cùng class. Nếu cả hai method dùng `catalogPrices::BOOK-1`, thứ tự chạy có thể khiến method sau bắt đầu bằng một cache hit từ method trước. UUID riêng và cleanup trong `finally` làm giảm phụ thuộc thứ tự, hỗ trợ CI chạy song song và cho phép test phân tích đúng request/fixture.

## 8. Assertions TTL: đúng điều kiện và đúng thời điểm

### 8.1. Không assert `TTL == N`

Không nên:

```java
redis.opsForValue().set(key, "value", Duration.ofSeconds(3));
assertThat(redis.getExpire(key)).isEqualTo(3L);
```

`TTL` theo giây có thể đã giảm; network/scheduling và cách Redis làm tròn khiến assertion dễ fail dù hệ thống đúng. Nên dùng `PTTL`:

```java
Long ms = redis.getExpire(key, TimeUnit.MILLISECONDS);
assertThat(ms).isBetween(1L, 3000L);
```

Nếu test cần chứng minh **TTL đã được set** mà CI có thể bị pause dài, dùng TTL setup dài hơn hoặc thiết kế một assertion độc lập trên command/config thay vì áp dụng cửa sổ thời gian quá sát.

### 8.2. Không dùng `EXISTS` làm bằng chứng hoàn tất workflow

Một key biến mất có thể do expiration, explicit eviction, restart hoặc memory eviction. Nếu hệ thống sử dụng Redis để giữ trạng thái một order, việc key mất không chứng minh payment charge đã rollback, DB update đã commit hoặc event đã gửi Kafka.

**Tách bài test:**

- Redis TTL behavior: quan sát `PTTL`/`GET`.
- Application cache behavior: đo giá trị trả qua bean/API và nguồn PostgreSQL.
- Transaction consistency: đọc database sau commit.
- Messaging: Kafka broker/consumer test với correlation ID và deadline.

### 8.3. Polling là kiểm tra một điều kiện hội tụ

`Awaitility.await().untilAsserted(...)` lặp lại assertion cho đến khi pass hoặc hết deadline. Condition nên:

- **Dựa vào trạng thái thật**: key không tồn tại, giá mới được trả, read model đã cập nhật.
- **Idempotent khi đọc**: không dùng lệnh đọc có tác dụng phụ như refresh TTL vô ý.
- **Có deadline** và poll interval hợp lý.
- **Không nuốt lỗi hạ tầng một cách mù quáng**: nếu Redis không kết nối được, test nên báo lỗi hạ tầng thay vì cứ retry vô tận.
- **Có khóa định danh riêng** để không quan sát entry của test khác.

Đặc biệt, nếu mỗi lần polling gọi method **ghi lại cache với TTL mới**, điều kiện “key phải hết hạn” có thể không bao giờ đúng. Bài expiration nên poll bằng `GET`/`PTTL`, không phải một method tự tái tạo key, trừ khi mục tiêu là quan sát **giá trị nghiệp vụ** sau reload.

### 8.4. Không dùng clock giả để fast-forward Redis thật

`Clock.fixed(...)` hoặc `Clock.offset(...)` trong Java có thể điều khiển **business time** mà application sử dụng. Nhưng Redis server có **đồng hồ và cơ chế expiration riêng**; đổi `Clock` trong JVM không làm `PTTL` của Redis nhảy tới 0.

Nếu muốn test nhanh các chính sách dựa trên thời gian Java, có thể dùng fake Clock trong unit test. Nếu muốn chứng minh expiration của **Redis thật**, cần để Redis chạy với TTL thực và polling có deadline. Đây là ranh giới quan trọng giữa test logic và integration test.

## 9. Absolute TTL, sliding TTL và cache refresh

### 9.1. Fixed TTL

`cacheManager` của ví dụ dùng TTL 5s khi cache entry được ghi. Các cache hit thông thường không tự reset thời gian đó. Một timeline hợp lệ:

```text
T0       cache miss -> SET price=1500, TTL=5s
T0+1s    cache hit -> 1500, TTL còn ~4s
T0+3s    cache hit -> 1500, TTL còn ~2s
T0+5s    key hết hạn logic
T0+5.1s  cache miss -> query DB, SET value mới TTL=5s
```

Các mốc là **minh họa**, không phải assertion chính xác tới 100ms.

### 9.2. Sliding expiration (TTI)

Nếu hệ thống yêu cầu “session sống 30 phút kể từ hoạt động cuối”, fixed TTL không đủ. Phải chủ đích gia hạn expiration khi có activity phù hợp:

```text
T0       SET session, TTL=30m
T0+20m   GETEX session EX 30m -> deadline mới T0+50m
T0+40m   GETEX session EX 30m -> deadline mới T0+70m
```

Bài integration test cho TTI cần assert:

1. Đọc qua **đường code có refresh TTL**, không đọc qua lệnh GET thường và ngầm tin TTI.
2. `PTTL` tăng trở lại sau access (theo khoảng cho phép), không đòi chính xác 30 phút.
3. Khi không có access trong đủ khoảng, entry hết hạn.
4. Nếu một code path khác đọc mà không refresh, test phải phản ánh chính sách có chủ đích.

**Chú ý:** Không phải mọi loại cache phù hợp sliding expiration; nếu luồng traffic cao, key nóng có thể tồn tại rất lâu. Với dữ liệu buộc phải hết hạn tuyệt đối, cần giới hạn thêm một hard deadline.

### 9.3. TTL refresh sau cache put

Nhiều cache abstraction sẽ cấp lại TTL khi `put` được gọi. Nếu service đọc rồi ghi lại cùng key thường xuyên, TTL có thể **bị kéo dài do ghi**, dù read bình thường không refresh.

Bài test nên kiểm tra đường **read-only hit**, **cache put/refresh** và **evict** riêng nếu business contract phụ thuộc vào chúng.

## 10. Xử lý stale cache khi dữ liệu đổi

### 10.1. Cache-aside không bảo đảm read-your-writes ngay lập tức

`@Cacheable` trên method đọc tạo cache entry. Nếu một admin cập nhật PostgreSQL trực tiếp qua JDBC hoặc một code path không invalidate key:

```text
DB price=1500; Redis price=1500
DB price=2100; Redis price=1500 (vẫn còn TTL)
GET price      -> có thể trả 1500
Redis expired  -> GET price tải 2100 từ DB
```

Tùy product SLA, cửa sổ stale có thể **được chấp nhận** hoặc là bug nghiêm trọng. TTL test phải dựa trên **hợp đồng freshness**, không giả định mọi cache đều cần cập nhật tức thì.

### 10.2. Invalidation sau update

Nếu yêu cầu “update giá xong, request sau phải thấy giá mới”, nên xây dựng kịch bản:

1. Cache giá ban đầu.
2. Gọi **API update thật** (không chỉ update DB ngoài luồng).
3. Đợi transaction commit và hành động evict/invalidate theo cơ chế thiết kế.
4. Gọi API get qua HTTP thật.
5. Assert giá mới và trạng thái DB.
6. Nếu invalidation bất đồng bộ qua Kafka, dùng deadline/polling và correlation ID, không kỳ vọng ngay khi HTTP update trả mà không có contract tương ứng.

Một annotation `@CacheEvict(cacheNames="catalogPrices", key="#p0")` có thể giúp, nhưng phải bảo đảm method đi qua Spring proxy và thứ tự evict/commit đúng. Không mặc định `@CacheEvict` gọi trong cùng class (self-invocation) vẫn được AOP intercept.

### 10.3. Cache stampede sau expiration

Khi cùng một key rất phổ biến hết TTL, nhiều request đồng thời có thể cùng miss và tải PostgreSQL, gây **cache stampede**. Một bài test concurrency có thể:

- Đặt cache key cho SKU riêng và cho hết TTL.
- Gửi N request đồng thời qua HTTP/bean.
- Assert tất cả response **đúng giá**, không xuất hiện giá/ID sai.
- Đo số lần truy cập DB qua metric/test probe nếu có yêu cầu coalescing.
- Xác minh không oversell/vi phạm transaction nếu thao tác không chỉ là đọc.

`@Cacheable(sync=true)` có thể giảm duplicate loads tùy cache provider và điều kiện hỗ trợ, nhưng không tự chứng minh có khóa phân tán đúng trên **nhiều instance/pod**. Nếu business đòi single-flight liên instance, cần thiết kế và test ở đúng ranh giới.

## 11. HTTP ↔ cache ↔ database: kiểm thử tích hợp theo tầng

| Phạm vi | Công cụ | Điều chứng minh được | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Redis primitive | `StringRedisTemplate` + Redis Testcontainers | Lệnh SET/PTTL/GET/expire hoạt động | Spring Cache key/serialization đúng |
| Spring Cache → Redis | `@Cacheable` + `RedisCacheManager` + Redis thật | Cache hit/miss/TTL trên bean Spring | HTTP request mapping hoặc business transaction |
| Service → DB → Redis | JDBC/JPA + PostgreSQL và Redis Testcontainers | Nguồn authoritative và cache nhất quán theo policy | Embedded HTTP server thực |
| API → service → DB/cache | `@SpringBootTest(RANDOM_PORT)` + HTTP client + containers | HTTP và persistence/cache qua server thật | Production ingress/TLS/browser |
| Invalidation qua event | Outbox + Kafka Testcontainers + consumer | Event tới consumer và cache được xóa/refresh | Mọi downstream khác nếu chưa quan sát |
| Multi-instance cache coherence | Nhiều app instances + Redis shared | Race/freshness giữa các instance | Mọi vùng/cluster nếu môi trường chưa tương đương |

Một test `@SpringBootTest(webEnvironment=NONE)` vẫn có thể là integration test **thật** nếu service gọi Redis và PostgreSQL thật. Nhưng nếu mục tiêu là xác minh HTTP contract, phải gửi request qua MockMvc/WebTestClient hoặc server RANDOM_PORT theo ranh giới phù hợp.

### 11.1. Lựa chọn phản hồi HTTP khi Redis lỗi

Nếu Redis chỉ là cache, một số ứng dụng chọn fallback tới DB khi Redis timeout. Khi đó test cần kiểm tra:

- Redis bị ngắt/timeout theo một kịch bản có kiểm soát.
- API trả dữ liệu **đúng từ DB** hoặc lỗi rõ theo policy, không trả giá sai/đã quá hạn.
- Timeout của Redis không vượt toàn bộ HTTP deadline.
- Hệ thống không tạo duplicate business side effect khi retry.
- Sau Redis phục hồi, cache có thể được nạp lại đúng.

Không có một đáp án chung “Redis hỏng luôn trả 503” hay “luôn fallback DB”. Quyết định thuộc availability, consistency, load shedding và bảo mật của ứng dụng.

## 12. Negative test: timeout và lỗi không được che bởi TTL

### 12.1. Redis command timeout khác key expired

Hai tình huống đều có thể gây cache miss ở application, nhưng bản chất khác:

```text
A. Key expired:
   Redis trả NIL/không tồn tại; DB có thể được truy vấn.

B. Redis timeout:
   Client không nhận được câu trả lời từ Redis;
   không được tự kết luận key đã hết TTL.
```

Một implementation cache có thể fallback DB ở B, hoặc báo lỗi, tùy policy. Test phải **phân loại exception** và kiểm tra response/error contract.

### 12.2. Thử lỗi có kiểm soát

Trong môi trường Testcontainers riêng, nhóm có thể dùng network proxy như Toxiproxy hoặc một fault-injection layer để mô phỏng tăng latency/đứt mạng giữa app và Redis. Lợi ích:

- Không phụ thuộc vào kill container giữa các test đang dùng chung.
- Dễ tạo lỗi có deadline, tái hiện ổn định.
- Có thể kiểm tra Redis connection timeout, command timeout và hồi phục.

Đây là **bài test khác với TTL expiration**. Không nên dùng container restart làm cách duy nhất ép cache miss rồi tuyên bố TTL hoạt động.

### 12.3. HTTP timeout không hủy tác dụng phụ đã commit

Nếu client HTTP timeout trong lúc application đang cập nhật DB và cache, transaction DB có thể đã commit trước/đồng thời với timeout. Cần idempotency key, query state sau response/timeouts và chính sách retry rõ ràng. TTL cache không phải cơ chế rollback business transaction.

## 13. Những tình huống Redis thời gian dễ bỏ sót

### 13.1. `TTL=-1` ngoài ý muốn

Một key còn tồn tại nhưng `PTTL=-1` có thể là bug khi tất cả cache entry bắt buộc sống tối đa 5s. Nguyên nhân có thể là code path ghi `SET` không EX/PX, `PERSIST` hoặc dùng CacheManager khác.

**Test:** Với key riêng, đi qua đúng code path ghi cache, kiểm tra TTL dương. Đừng chỉ kiểm tra lần đọc trả đúng giá.

### 13.2. `TTL=-2` ngay sau write

Có thể do TTL bằng 0/âm, key bị evict/xóa, serializer tạo key khác, hoặc code write thật không được gọi. Trước khi tăng timeout, cần kiểm tra:

- Tên cache/key prefix và key serializer.
- Lệnh Redis thực thi, thuộc tính TTL có hiệu lực.
- Redis host/port/database index và namespace.
- Transaction/cache AOP có thực sự chạy không.
- Có test/background worker khác đang xóa cùng key không.

### 13.3. TTL thay đổi sau lần đọc

Nếu thấy TTL tăng mỗi lần GET, code path có thể đang gọi `GETEX`/refresh, hoặc `@CachePut`/đường reload đang thực hiện write. Đây không phải fixed TTL thuần túy; test phải phân biệt TTI và refresh-by-write.

### 13.4. Redis key hết hạn nhưng API vẫn trả giá cũ

Có thể do:

- Cache L1 in-memory trong ứng dụng.
- CacheManager khác hoặc local Caffeine cache đứng trước Redis.
- DB chưa commit giá mới hoặc service đọc replica lag.
- API/cache key lấy từ phiên bản SKU khác.
- HTTP response cache hoặc gateway giữ response cũ.

Vì vậy khi test Redis `PTTL=-2` pass nhưng business response vẫn stale, tiếp tục kiểm tra **toàn bộ đường đọc**, không gộp mọi lỗi thành Redis TTL.

### 13.5. Redis client retry sau timeout

Nếu Redis command timeout và client tự retry, latency và hành vi có thể khác giả định. Với lệnh ghi/idempotency, việc retry có thể thay đổi TTL hoặc dẫn tới dữ liệu bị ghi lại. Test cần xác minh policy retry, loại lệnh có tính idempotent và deadline tổng thể, không chỉ property timeout riêng lẻ.

## 14. Đồng bộ thời gian chờ trong test chạy song song và CI

### 14.1. Một deadline đủ rộng, nhưng hữu hạn

Với key TTL 3s, ví dụ:

```text
0 ms      SET key
0–500 ms  assert key tồn tại và PTTL dương
0–9000ms  poll GET/PTTL, chờ key không còn
9000 ms   fail có chẩn đoán nếu điều kiện chưa đạt
```

Chỉ **minh họa**, không cam kết runtime luôn nằm trong khoảng 500ms. Nếu CI có thể bị tạm dừng dài, nên dùng TTL dài hơn cho test kiểm chứng trạng thái ngay sau ghi, và đặt một test riêng cho expiration. Khi chọn poll interval, đừng poll Redis mỗi 1ms gây tải không cần thiết; 50–200ms thường đủ cho bài TTL vài giây.

### 14.2. Không dùng chung cache key giữa test

Dùng `it:ttl:{UUID}` hoặc `catalogPrices::{UUID}`, và chỉ xóa key do test tạo. Nếu toàn suite dùng một Redis container, cần tránh:

- `FLUSHDB`/`FLUSHALL` ở `@AfterEach`.
- Reuse key `BOOK-1` giữa các test không liên quan.
- Một test kiểm tra fixed TTL nhưng test khác liên tục refresh TTL của cùng key.
- Xóa Redis database khi test song song đang chạy.

Nếu cần thật sự chứng minh behavior multi-tenant, namespace phải được đưa vào **chính key policy của application**, không chỉ thay key ở test.

### 14.3. Vòng đời Spring context và Testcontainers

`static @Container` trong JUnit thường được quản lý theo test class. Spring TestContext có thể cache context lâu hơn, khiến RedisConnectionFactory hoặc datasource cached trỏ tới container đã dừng của class khác.

Các cách xử lý:

- `@DirtiesContext(AFTER_CLASS)` khi container sống theo class, chấp nhận thời gian tạo context lại.
- Shared container theo suite với vòng đời được quản lý rõ, cộng chiến lược namespace/DB isolation.
- Tránh dùng lại một context với dynamic properties trỏ vào một Redis instance mới nhưng bean connection factory cũ chưa bị tái tạo.

### 14.4. Redis Testcontainers sẵn sàng trước khi ứng dụng bind property

Khi dùng `@DynamicPropertySource`, supplier có thể đọc `redisContainer.getMappedPort(6379)` khi Spring tạo connection factory. Container phải được start theo lifecycle đúng; Testcontainers JUnit extension/Boot orchestration được cấu hình phù hợp. Không lấy mapped port trước khi container khởi động hoặc hardcode `localhost:6379` trên CI.

### 14.5. Đừng lạm dụng thời gian ảo

Reactor `StepVerifier.withVirtualTime` và fake `Clock` hữu ích để kiểm tra toán tử hoặc deadline ở **phần logic Java**. Chúng **không di chuyển clock của Redis server** đang chạy trong container. Kết hợp virtual time với Redis expiration thật mà mong key hết hạn ngay là một anti-pattern.

### 14.6. Báo cáo lỗi dễ chẩn đoán

Khi TTL test fail, report nên có:

```text
Test: CacheTtlIntegrationIT.cacheReloadsFromPostgresAfterTtl
Cache: catalogPrices
Redis key: catalogPrices::IT-<safe-id>
Configured TTL: 5s
Observed PTTL: 318ms / -1 / -2
Observed service value: 1500
Authoritative DB value: 2100
Await deadline: 12s
Redis endpoint: test container (host/port non-secret)
Failure category: TTL / wrong key / timeout / DB commit / stale cache
```

Không in password, authorization token, PII hay toàn bộ dữ liệu người dùng. Giá trị PTTL là **ảnh chụp tại thời điểm log**, không phải thời điểm đầu bài test.

## 15. Bài tập: TTL của Enrollment read model

**Bối cảnh:** `Enrollment API` ghi PostgreSQL và outbox, Kafka consumer cập nhật read model; API `GET /enrollments/{id}/summary` cache summary trong Redis 4 giây. Sau khi giảng viên thay trạng thái khóa học, consumer có thể invalidate key bằng event, nhưng cũng có TTL làm safety net.

### 15.1. Các kịch bản bắt buộc

| Case | Hành động | Bằng chứng |
| --- | --- | --- |
| R01 — cache miss ban đầu | GET summary lần đầu | DB/read model được đọc, Redis key có PTTL dương |
| R02 — cache hit | GET lần hai trước TTL | Giá trị đúng và tránh đọc nguồn thêm nếu policy yêu cầu |
| R03 — fixed TTL expiration | Không truy cập/refresh key đủ thời gian | GET key trở về null, PTTL=-2; API reload |
| R04 — database đổi nhưng cache chưa invalidate | Update authoritative state | Trong TTL có thể còn stale theo policy; sau expire nhận giá mới |
| R05 — invalidation event | Publish/consume event đúng correlation ID | Key bị evict/refresh theo contract, API trả state mới |
| R06 — replay event | Event nhận lại | Không phát sinh side effect sai hoặc kéo dài TTL vô hạn |
| R07 — Redis không kết nối được | Fault injection trên Redis riêng | API fallback/503 theo hợp đồng trong HTTP deadline |
| R08 — hai test song song | Hai enrollment ID và cache keys khác nhau | Không lẫn state, cleanup độc lập |
| R09 — TTI nếu được bật | Đọc có chủ đích giữa các lần | PTTL được refresh; key hết hạn khi thực sự idle |
| R10 — key ghi thiếu TTL | Code path dùng SET không expiry | Phát hiện PTTL=-1, không được coi là pass |

### 15.2. Nhiệm vụ thực hành

1. Dùng Redis Testcontainers, PostgreSQL Testcontainers và Kafka Testcontainers nếu phạm vi bao gồm consumer thực.
2. Khai báo TTL trong Spring CacheManager; đảm bảo code dùng bean thật qua Spring proxy.
3. Tạo `enrollmentId`, cache key và correlation ID riêng cho từng test.
4. Với kịch bản expiration, dùng `PTTL` cùng `Awaitility`, tuyệt đối không assert TTL bằng đúng một số mili giây.
5. Với invalidation event, xác minh **hai điều kiện**: event được consume và summary trả trạng thái mới. Một key biến mất không đủ chứng minh consumer business handler hoàn tất.
6. Với kết nối Redis bị lỗi, đặt command/HTTP timeouts và deadline tường minh, phân loại lỗi Redis với lỗi PostgreSQL/Kafka.
7. Dọn đúng key/row/topic được test sở hữu, không flush toàn bộ Redis.
8. Ghi rõ kết quả nào là **TTL expiration** và kết quả nào là **explicit eviction**.

### 15.3. Gợi ý assertion cốt lõi

```java
String key = "it:enrollment:" + UUID.randomUUID();

redis.opsForValue().set(key, "ENROLLED",
        Duration.ofSeconds(3));

Long pttl = redis.getExpire(key, TimeUnit.MILLISECONDS);
assertThat(pttl).isBetween(1L, 3000L);

await().atMost(Duration.ofSeconds(9))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() -> {
           assertThat(redis.opsForValue().get(key)).isNull();
           assertThat(redis.getExpire(
                   key, TimeUnit.MILLISECONDS)).isEqualTo(-2L);
       });
```

Đoạn code là **thân method minh họa** cho Redis key đơn lẻ; nó chưa chứng minh Spring Cache hay Enrollment API. Cần thêm integration test gọi endpoint thật, đối chiếu PostgreSQL/read model và dùng chính key policy của ứng dụng.

### 15.4. Câu hỏi tự đánh giá

1. **`PTTL=-1` khác `PTTL=-2` thế nào?** `-1`: key tồn tại nhưng không có expiration; `-2`: key không tồn tại.
2. **`GET` có tự làm mới TTL không?** Không, trừ khi code dùng lệnh/cơ chế TTI hoặc ghi lại key.
3. **Vì sao key còn trong bộ nhớ sau deadline không nhất thiết là lỗi?** Redis có lazy/active expiration; quan trọng là trạng thái hợp lệ khi key được truy cập.
4. **`spring.data.redis.timeout=2s` có đặt TTL=2s không?** Không; đó là timeout giao tiếp Redis.
5. **`Thread.sleep(ttl)` có bảo đảm expiration test ổn định không?** Không; cần polling theo điều kiện với deadline.
6. **`@Cacheable` có tự cập nhật khi DB thay đổi không?** Không; cần TTL hoặc invalidation/refresh theo policy.
7. **Key biến mất có chứng minh expiration không?** Không nhất thiết; có thể explicit eviction, Redis restart hoặc memory eviction.
8. **Đổi `Clock` của Java có làm Redis key hết hạn ngay không?** Không, Redis server dùng thời gian của chính nó.
9. **Vì sao TTI có thể giữ key nóng rất lâu?** Vì mỗi lần đọc có thể gia hạn expiration.
10. **Vì sao outbox event không chứng minh cache consumer đã invalidate?** Vì relay, broker và consumer là các ranh giới bất đồng bộ riêng.

## 16. Checklist trước khi hoàn tất Redis TTL integration test

- [ ] Tôi biết key do application dùng, cache prefix, serializer và Redis database index.
- [ ] TTL được cấu hình ở đúng nơi: Redis command hoặc `RedisCacheManager`, không nhầm với client command timeout.
- [ ] Tôi hiểu `TTL` theo giây, `PTTL` theo mili giây và các sentinel `-1`/`-2`.
- [ ] Tôi không assert `PTTL` bằng chính xác giá trị ban đầu khi có network/scheduling delay.
- [ ] Tôi kiểm tra key tồn tại trong thời gian hợp lệ và không còn được trả sau expiration theo deadline.
- [ ] Tôi phân biệt fixed TTL, TTI, refresh-by-write, explicit eviction và memory eviction.
- [ ] Polling chỉ đọc trạng thái, không vô tình gia hạn TTL bằng `GETEX`/put.
- [ ] Test dùng Redis thật qua Testcontainers, không dùng mock `RedisTemplate` khi mục tiêu là expiration Redis.
- [ ] Nếu test Spring Cache, `@Cacheable` được gọi qua Spring-managed proxy và đúng CacheManager.
- [ ] Nếu test freshness, tôi so kết quả với PostgreSQL authoritative state hoặc oracle độc lập.
- [ ] Tôi không coi Redis key miss là bằng chứng database đã commit hoặc Kafka consumer đã xử lý.
- [ ] Tôi dùng business key/UUID riêng cho từng invocation, tránh phụ thuộc thứ tự test.
- [ ] Cleanup chỉ xóa key/row mà test sở hữu, không `FLUSHDB`/`FLUSHALL` khi chia sẻ instance.
- [ ] Test timeout budget bao trùm TTL, command latency, polling và thời gian CI; không chờ vô hạn.
- [ ] Connection/command timeout có chính sách fail-fast và được phân biệt với TTL.
- [ ] Với Redis fault injection, tôi kiểm tra fallback/error contract thay vì nói “cache đã hết hạn”.
- [ ] Nếu có invalidation async qua messaging, tôi đợi consumer/read model bằng deadline và correlation ID.
- [ ] Tôi không dùng Java fake Clock hoặc Reactor virtual time để giả vờ thay đổi đồng hồ Redis thật.
- [ ] Spring TestContext cache và container lifecycle khớp nhau; mapped port không hardcode.
- [ ] Lỗi trên CI báo cache key an toàn, configured TTL, observed PTTL, expected/actual value và nguồn DB.
- [ ] Không log secret, token, session data hay thông tin cá nhân.
- [ ] Kết luận ghi rõ ranh giới đã xác minh: Redis TTL, Spring Cache, service→DB hay API/messaging.

## Ghi nhớ

**TTL** mô tả thời hạn hiệu lực của một cache entry, còn **expiration** trong Redis là cơ chế khiến entry không còn được trả sau deadline; việc xóa vật lý và phát keyspace notification không phải lịch hẹn chính xác. `TTL`/`PTTL` cung cấp tín hiệu hữu ích nhưng có sentinel `-1`/`-2` và phụ thuộc thời điểm quan sát. Test không nên chờ cứng bằng `Thread.sleep` hay nhầm cache TTL với Redis command timeout và HTTP timeout. Kết hợp **Redis Testcontainers, PostgreSQL thật, Spring Cache, JUnit và polling có deadline** để chứng minh key có expiration, dữ liệu cũ được phục vụ đúng cửa sổ cho phép, cache reload khi hết TTL và trạng thái nghiệp vụ cuối cùng đúng. Với namespace riêng, cleanup có sở hữu và timeout budget rõ ràng, integration test TTL sẽ đáng tin cậy hơn khi chạy lại hoặc chạy song song trong CI.
