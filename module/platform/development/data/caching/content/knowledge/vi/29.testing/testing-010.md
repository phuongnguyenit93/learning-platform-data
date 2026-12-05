# Kiểm thử tích hợp Redis bằng môi trường cô lập

## 1. Vì sao cache cần kiểm thử với Redis thật?

Một unit test mock `RedisTemplate` có thể chứng minh service đã gọi `get` hoặc `set`, nhưng **không chứng minh Redis thực sự lưu và trả dữ liệu đúng**. Giữa lời gọi Java và kết quả user nhận có nhiều lớp:

```text
HTTP / business service
    -> Spring Cache hoặc RedisTemplate
    -> Redis serializer / key prefix / TTL rules
    -> Lettuce hoặc Jedis client
    -> Network, connection pool và Redis server
    -> Dữ liệu được lưu
    -> Người dùng / pod khác đọc lại
```

Chỉ cần sai một điểm — serializer không tương thích, cache key thiếu tenant, TTL cấu hình nhầm đơn vị, `@CacheEvict` không chạy, Redis service không kết nối được hoặc hai requests ghi đè không đúng thứ tự — hệ thống có thể cho kết quả khác hoàn toàn so với unit test.

Ví dụ thực tế:

```text
Ngày 1: Unit test dùng MapCache -> tests xanh.
Ngày 2: Production dùng RedisCacheManager.
Khi deploy: field mới của DTO không deserialize được;
           key cache bị prefix hai lần;
           invalidation không xóa key đúng namespace;
           cache hit trả dữ liệu cũ cho tenant khác.
```

Để giảm loại rủi ro này, ta chạy **Redis thật trong một môi trường được cô lập** và kiểm tra hành vi tương tác với ứng dụng Java/Spring, thay vì giả định mock giống Redis.

Đây là bài thuộc chương **Kiểm thử** của module **DATA_CACHING** — học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới, dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis, Spring Cache và đo hiệu quả vận hành. Trọng tâm là **thiết kế, chạy, kiểm chứng, dọn dẹp và vận hành Redis integration tests cô lập**, không chỉ “test Redis có PONG”.

Sau bài, người học có thể:

1. Phân biệt unit test, integration test với Redis thật, component test và end-to-end test.
2. Khởi chạy Redis bằng Testcontainers, lấy host/port động và tích hợp với Spring Boot/JUnit 5.
3. Cô lập data/namespace/ứng dụng để tests không phụ thuộc trạng thái Redis chung.
4. Test key, serialization, TTL, expiration, cache-aside, `@Cacheable`, `@CachePut` và `@CacheEvict`.
5. Test concurrency, idempotency, conditional write/Lua, invalidation đa pod và lỗi timeout.
6. Hiểu giới hạn của Redis standalone khi production dùng Sentinel, Cluster, replication hoặc TLS.
7. Đưa tests vào CI an toàn: image pinning, readiness, cleanup, parallelism và bảo vệ dữ liệu.
8. Đánh giá bằng assertions về **dữ liệu đúng, số source loads, version/freshness và tài nguyên**, không chỉ HTTP 200.

## 2. “Môi trường cô lập” nghĩa là gì?

Một môi trường Redis integration test tốt cần ít nhất bốn mức cô lập:

| Mức | Điều cần bảo đảm | Vì sao |
| --- | --- | --- |
| **Hạ tầng** | Redis test không phải Redis staging/prod/chia sẻ tùy tiện | Không xóa/ghi vào dữ liệu thật |
| **Không gian dữ liệu** | Key namespace, database hoặc Redis instance riêng | Test song song không đụng dữ liệu nhau |
| **Cấu hình** | Client/serializer/TTL/scope được kiểm soát trong test | Test tái lập và phát hiện sai khác |
| **Vòng đời** | Tạo, kiểm tra readiness, dọn và đóng Redis sau test | Không còn state ngầm giữa runs |

“Redis chạy tại `localhost:6379`” **chưa phải môi trường cô lập**. Nó có thể là Redis của người phát triển, một service chung hoặc instance đang phục vụ local stack khác. Một test gọi `FLUSHALL` lên địa chỉ đó có thể xóa dữ liệu ngoài phạm vi test.

### 2.1. Những điều không nên làm

```text
Không:
  kết nối Redis production/staging để chạy test;
  hardcode port 6379 cho mọi test song song;
  giả định database index 15 luôn riêng;
  dùng FLUSHALL không kiểm chứng target là test instance;
  tái sử dụng container có dữ liệu cũ mà không cleanup;
  đặt password/tokens production trong test source hoặc logs.
```

### 2.2. Mục tiêu lý tưởng

```mermaid
flowchart LR
    T["JUnit 5 test class"] --> C["Testcontainers lifecycle"]
    C --> R["Redis container dành riêng cho test"]
    T --> S["Spring ApplicationContext test"]
    S -->|host + mapped port| R
    S --> O["Fake hoặc isolated source"]
    T --> A["Assertions về key/TTL/response"]
    A --> R
```

Container chỉ là một phương tiện. Với CI quản lý container bằng Docker Compose/Kubernetes namespace riêng cũng có thể được, miễn **đảm bảo isolation và lifecycle** tương đương. Testcontainers thuận tiện vì có API Java/JUnit và **host port động**.

## 3. Phân biệt các cấp kiểm thử

| Cấp | Redis có thật? | Kiểm tra tốt nhất | Không chứng minh |
| --- | --- | --- | --- |
| Unit test policy | Không | Cache key canonicalization, freshness decision, TTL calculation | Redis wire/serializer/command semantics |
| Unit test Spring service với mock | Không | Routing/fallback/error mapping | Cache interceptor/proxy và Redis behavior thực |
| **Redis integration test** | **Có** | GET/SET/TTL/serialization/Lua/Spring cache adapter | Production multi-node topology nếu chỉ standalone |
| Component test nhiều pod | Có, đa ứng dụng | L1/L2 invalidation, races, stale fill | Toàn bộ CDN/DB/traffic thật |
| Topology test Sentinel/Cluster | Có, đúng topology | Failover, MOVED/ASK, replica lag, auth/TLS | Mọi đặc tính production về capacity |
| End-to-end/staging | Có, nhiều dependency | Luồng người dùng qua gateway/DB/cache | Không thay thế unit tests deterministic |
| Load/chaos test | Có, có kiểm soát | Throughput/latency/fault handling | Không tự bảo đảm business correctness |

### 3.1. Test nào nên viết trước?

Một chiến lược hợp lý:

1. Unit tests thuần cho logic key, TTL/freshness, version guard và negative cache.
2. Integration tests với Redis standalone cho hành vi wire/serialization/expiration.
3. Component tests cho `@Cacheable`, invalidation và nguồn dữ liệu.
4. Test topology/failover khi production thực sự dùng Sentinel/Cluster/replica.
5. Load/chaos tests để kiểm tra behavior dưới contention và outage.

Không chạy mọi edge case qua một Docker integration test nặng. Unit tests rẻ giúp cover các boundary phức tạp; Redis integration tests cung cấp bằng chứng về **hợp đồng với Redis thật**.

## 4. Chuẩn bị môi trường và dependency

Ví dụ sử dụng:

- Java 17+;
- Spring Boot 3.x với `spring-boot-starter-data-redis`;
- Spring Cache nếu kiểm tra annotations;
- JUnit Jupiter;
- Testcontainers core/JUnit Jupiter integration;
- Docker hoặc một container runtime được Testcontainers hỗ trợ, sẵn sàng trên máy/CI.

Đây là lựa chọn minh họa. Version cụ thể cần lấy từ BOM của dự án và kiểm tra tương thích với Spring Boot/Testcontainers version đang dùng; không áp một số phiên bản ngẫu nhiên cho toàn hệ thống.

### 4.1. Maven dependencies (phần liên quan)

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-cache</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Mẫu chỉ hiển thị các dependency; **cần dependency management/BOM** cho các phiên bản. Nếu dự án không dùng Spring Boot Maven parent/BOM, khai báo versions tương thích theo hệ build của bạn. Testcontainers `junit-jupiter` cung cấp JUnit integration; `GenericContainer` thuộc Testcontainers core được kéo theo theo dependency phù hợp.

### 4.2. Gradle Kotlin DSL (tương đương)

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-cache")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

Nếu Gradle project dùng dependency management của Boot/BOM, version sẽ được quản lý tương ứng; đừng trộn các release lines không tương thích. **Chỉ là ví dụ cấu hình; không cần chạy Gradle để hoàn thành bài học này.**

### 4.3. Điều kiện bắt buộc của runtime

Trước khi chạy test thực tế trong dự án:

```text
Docker/container runtime:
  daemon truy cập được từ test process;
  cho phép pull image Redis đã duyệt;
  có tài nguyên CPU/memory phù hợp;
  kết nối giữa test JVM và mapped container port hoạt động;
  không gán host port cứng 6379;
  có cơ chế cleanup container sau suite.
```

Một CI không có Docker socket/container runtime sẽ **không thể chạy Testcontainers theo cấu hình đó**. Đây là blocker hạ tầng, không phải một lý do tự động chuyển qua Redis mock rồi tuyên bố integration test đạt.

## 5. Testcontainers: Redis standalone và mapped port

Redis test có thể bắt đầu bằng image cụ thể, ví dụ `redis:7.4-alpine`:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisSmokeIT {
    private static final int REDIS_PORT = 6379;

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(REDIS_PORT);

    @Test
    void containerHasDynamicallyMappedPort() {
        assertTrue(redis.isRunning());
        assertNotNull(redis.getHost());
        assertTrue(redis.getMappedPort(REDIS_PORT) > 0);
    }
}
```

**Image tag phải được pin/kiểm soát theo CI**, cân nhắc pin digest khi cần reproducibility; tag trong ví dụ không phải bảo đảm mãi là phiên bản mới nhất hay an toàn nhất. Với một project dùng Redis 8.x/Redis Stack/custom modules, chọn image tương thích với đặc tính production cần kiểm thử.

### 5.1. Vì sao không dùng `localhost:6379`?

`withExposedPorts(6379)` khai báo container port, còn Testcontainers gán **host port ngẫu nhiên**. Client Java chạy trên host/test runner dùng:

```java
String host = redis.getHost();
Integer port = redis.getMappedPort(6379);
```

Không tự suy `redis.getHost() == "localhost"`; nó phụ thuộc Docker host/CI remote runtime.

### 5.2. Readiness không phải chỉ là container process running

Container đang chạy chưa chắc Redis đã sẵn sàng nhận command. Testcontainers có readiness/wait strategy; với image chuẩn, có thể khai báo một wait strategy phù hợp và health check/Redis PING. **Đừng tự chèn sleep 3 giây cố định** để “chờ Redis”, vì máy CI nhanh/chậm khác nhau.

```java
import org.testcontainers.containers.wait.strategy.Wait;
import java.time.Duration;

// Bổ sung vào builder nếu phù hợp với Redis image đang dùng:
.waitingFor(
    Wait.forLogMessage(".*Ready to accept connections.*", 1)
        .withStartupTimeout(Duration.ofSeconds(30))
)
```

Đây là **fragment builder**, không phải một Java statement độc lập. Pattern log có thể thay đổi theo image/Redis version; readiness bằng Redis command PING qua mapped port có thể kiểm tra behavior thật hơn. Dùng một cơ chế có timeout và failure diagnostics, không đợi vô hạn.

### 5.3. Không bật reuse container tùy tiện

Testcontainers container reuse có cấu hình/vòng đời khác container mặc định và dễ giữ state giữa runs. Với bài kiểm thử **cô lập**, ưu tiên container bị dọn sau test run; chỉ bật reuse trong workflow phát triển có **isolation/reset explicit**, tuyệt đối không suy một container được reuse là sạch.

## 6. Kết nối Spring Boot bằng `@DynamicPropertySource`

Spring Boot 3.x cấu hình Redis qua `spring.data.redis.host`/`spring.data.redis.port` theo setup Redis auto-configuration thông thường.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class RedisTemplateIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.data.redis.host", REDIS::getHost);
        properties.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired
    StringRedisTemplate template;

    @Test
    void roundTripStringThroughRealRedis() {
        String key = "it:roundtrip:123";
        template.opsForValue().set(key, "hello");
        assertEquals("hello", template.opsForValue().get(key));
        template.delete(key);
    }
}
```

Với `@SpringBootTest` mặc định, dự án phải có một `@SpringBootConfiguration` / application class có thể phát hiện. Nếu suite ở package khác hoặc có nhiều cấu hình, hãy chỉ rõ `classes = YourApplication.class` hay một cấu hình test tối thiểu. Code giả định test chạy trong Spring Boot application đã có Redis starter và context phù hợp.

### 6.1. Vì sao `@DynamicPropertySource` cần static?

Spring TestContext đọc properties khi tạo application context. Field container static `@Container` thường được khởi tạo trước thời điểm dynamic property supplier được sử dụng; khi lấy host/port sẽ có runtime mapping đúng.

### 6.2. Không trộn cả hai nguồn cấu hình Redis

Nếu ứng dụng định nghĩa custom `RedisConnectionFactory` bean riêng đọc một host hardcoded, `spring.data.redis.host` có thể **không còn chi phối kết nối**. Test phải inject cấu hình vào connection factory thật hoặc dùng test override có kiểm soát. Kiểm tra Redis mà test đang dùng bằng một marker ở **test container**, không chỉ thấy `template.opsForValue().get` trả đúng.

### 6.3. `@ServiceConnection` là một lựa chọn khác

Một số phiên bản Spring Boot hỗ trợ Testcontainers integration với `@ServiceConnection`/connection details, giảm việc tự map properties. Nhưng yêu cầu dependency phù hợp, cách nhận diện image/container và vòng đời phù hợp với phiên bản Boot cụ thể. Không trộn cả hai cách một cách không kiểm chứng và không tự động suy cấu hình Redis Sentinel/Cluster từ một standalone GenericContainer.

## 7. Test thực hiện trên Redis thật, không dùng mock `RedisTemplate`

Khi test Redis integration:

```text
Test action:
  App -> Lettuce/Jedis -> Redis container -> App

Không thay bằng:
  Mockito when(redisTemplate.get(...)).thenReturn(...)
```

Mock phù hợp cho unit test logic fallback, nhưng không bắt được lỗi:

- Serialization/deserialization JSON/JDK, default type hints;
- Key prefix/canonical encoding;
- TTL/expire/eviction command thực;
- Race khi nhiều client ghi/đọc;
- Lua atomicity và Redis error replies;
- Redis ACL hoặc client reconnection;
- Transaction/PIPELINE limitations.

### 7.1. Assertion phải kiểm chứng value và state thực

```java
String key = "it:product:42";
template.opsForValue().set(key, "rev=7");
assertEquals("rev=7", template.opsForValue().get(key));
assertEquals(Boolean.TRUE, template.hasKey(key));
assertEquals(Boolean.TRUE, template.delete(key));
assertEquals(Boolean.FALSE, template.hasKey(key));
```

Test này chứng minh roundtrip string cơ bản; nó **không** chứng minh serialization DTO hay Spring Cache annotation hoạt động. Mỗi assertion cần bám vào một contract cụ thể.

### 7.2. Không coi PING là chứng minh caching đúng

Redis PING có thể thành công trong khi serializer không deserialize value, client timeout cấu hình sai, key prefix khác hoặc cache eviction không chạy. Smoke test PING chỉ chứng minh Redis endpoint trả lời một command đơn giản.

## 8. Dọn dẹp dữ liệu: test phải độc lập, song song an toàn

**Mục tiêu:** thứ tự chạy tests không làm thay đổi kết quả.

Các cách:

1. **Per-test container** — cô lập mạnh, startup nhiều hơn.
2. **Per-class container + unique key namespace** — cân bằng tốc độ/cô lập.
3. **Per-suite container + per-test prefix/database** — nhanh hơn nhưng cần đảm bảo cleanup và không chia sẻ state ngầm.

### 8.1. Unique key cho từng test

```java
String runId = java.util.UUID.randomUUID().toString();
String key = "it:redis-template:" + runId + ":product:42";
```

Không dùng cùng literal key `it:product:42` trong nhiều tests song song mà không có isolation. Khi test cố tình kiểm tra key collision giữa tenants, tạo test namespace cố định **bên trong một container chỉ thuộc test** hoặc chứa run ID chung.

### 8.2. Cleanup theo keys do test sở hữu

```java
String key = "it:redis-template:" + runId + ":product:42";
try {
    template.opsForValue().set(key, "test");
    // assertions...
} finally {
    template.delete(key);
}
```

Nếu suite bị kill trước `finally`, container per-class/per-run mặc định bị dọn theo lifecycle. Key riêng cũng giúp ngăn đụng nhau khi dọn không thành công.

### 8.3. Đặc biệt thận trọng với `FLUSHDB`/`FLUSHALL`

`FLUSHDB` xóa **toàn bộ logical DB đang chọn**; `FLUSHALL` xóa **mọi logical DB của Redis instance**. Chỉ dùng khi bạn **chắc chắn Redis instance thuộc độc quyền test đó** và test không chạy song song vào cùng container. Không bao giờ chạy xóa rộng qua một host có thể trỏ đến Redis local/staging/prod.

### 8.4. Dùng database index khác nhau chưa đủ ở Redis Cluster

Redis Cluster thường chỉ hỗ trợ database 0; test không thể dựa vào `SELECT 1..15` để tách namespace. Ngay cả Redis standalone, logical DB chia sẻ CPU/memory/eviction policy trong một process. Unique prefix/per-container isolation chắc chắn hơn khi test parallel/capacity.

## 9. Container lifecycle và Spring TestContext cache

JUnit Testcontainers extension quản lý container theo scope của test class, nhưng Spring TestContext có thể cache/reuse `ApplicationContext` giữa các classes.

Một rủi ro:

```text
Class A starts Redis container mapped port 32771.
Spring context created with 32771, then cached.
Class A completes; Redis container stops.
Class B starts new Redis container mapped port 32798.
Class B accidentally reuses Spring context referencing 32771.
```

Điều này có thể xảy ra trong một số cách dùng static per-class container kết hợp cached Spring contexts có cấu hình tương đương. Cần thiết kế lifecycle rõ:

- Một Redis container chung cho suite/JVM, sống ít nhất lâu bằng các Spring contexts dùng nó;
- Hoặc buộc contexts không reuse sai (`@DirtiesContext` đúng nơi, chi phí startup lớn hơn);
- Hoặc mỗi test class có cấu hình context/connection details riêng và đúng lifecycle.

### 9.1. Không tự ý mix singleton container và `@Container`

Một singleton container được start thủ công trong static initializer có lifecycle riêng, còn `@Testcontainers` + `@Container` extension có thể **stop container sau test class**. Nếu muốn suite-wide shared container, đừng vô tình để extension tự stop ở giữa suite. Cần thiết kế và kiểm thử lifecycle thực trong build.

### 9.2. Không dùng global Redis duy nhất cho mọi job CI

CI workers chạy song song có thể đụng keys, dọn dữ liệu nhau và khác seed state. Mỗi job có container hoặc namespace/cấu hình network riêng; nếu share instance không thể tránh, cần isolation thật và tránh `FLUSH*`.

### 9.3. Cho phép build chạy không có Docker?

Có thể chia tag/profile cho Redis integration tests và chạy trong CI runner hỗ trợ Docker. Nếu local developer không có runtime, phải báo **skipped/blocked theo policy**; không tự coi tests pass. Các nhóm unit tests không phụ thuộc Docker vẫn có thể chạy độc lập.

## 10. Mẫu kiến trúc test: fake source nhưng Redis thật

Để kiểm chứng caching behavior mà không kéo thêm PostgreSQL vào mọi test, có thể dùng một repository in-memory **chỉ giả lập nguồn**:

```mermaid
flowchart LR
    T["JUnit integration test"] --> S["Spring service thật"]
    S --> P["Spring Cache proxy thật"]
    P --> R["Redis container thật"]
    S --> F["FakeProductRepository có counter"]
    T --> A["Assert response + source load counter + Redis state"]
```

Nhờ đó test chứng minh:

- Hai lần đọc cùng key -> loader thật chạy một lần khi hit;
- `@CacheEvict` làm lần đọc sau gọi source;
- Serializer/prefix/TTL thực sự hoạt động;
- Lỗi Redis không bị mock che.

Hạn chế: fake repository **không chứng minh DB transaction/outbox của production**. Những behavior đó cần component tests với DB/test messaging riêng.

## 11. Ví dụ service dùng Spring Cache với Redis thật

Đầu tiên định nghĩa một source có counter. Đây là thành phần **giả lập nguồn** được Spring quản lý, còn Redis vẫn là Redis thật.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class InMemoryProductSource {
    private final Map<String, String> products =
        new ConcurrentHashMap<>();
    private final AtomicInteger loadCount = new AtomicInteger();

    public String load(String id) {
        loadCount.incrementAndGet();
        return products.get(id);
    }

    public void upsert(String id, String value) {
        products.put(id, value);
    }

    public int reads() {
        return loadCount.get();
    }
}
```

Service công khai:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;

public class ProductCatalogService {
    private final InMemoryProductSource source;

    public ProductCatalogService(InMemoryProductSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public String findById(String id) {
        return source.load(id);
    }

    @CacheEvict(cacheNames = "products", key = "#p0")
    public void update(String id, String title) {
        source.upsert(id, title);
    }
}
```

**Điểm quan trọng:** `findById` là query không có side effect. `update` mới có side effect; nó phải thực hiện cập nhật nguồn trước rồi loại bỏ cached entry. Ví dụ source là in-memory nên không kiểm thử commit/rollback. Với database thật, cần xem việc evict **sau commit**, không mặc định `@CacheEvict` có tính transactional đồng bộ với DB.

### 11.1. Test configuration cho service và source

Trong test có thể định nghĩa:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;

@SpringBootConfiguration
@EnableAutoConfiguration
@EnableCaching
class RedisCacheTestConfiguration {
    @Bean
    InMemoryProductSource productSource() {
        return new InMemoryProductSource();
    }

    @Bean
    ProductCatalogService productCatalogService(
            InMemoryProductSource source) {
        return new ProductCatalogService(source);
    }
}
```

Trong Spring Boot application bình thường, `@SpringBootApplication` cùng `@EnableCaching` và component scanning có thể cung cấp cấu hình tương đương. Ở đây tách test configuration để **không tự quét toàn bộ production application**, tránh gọi các dependency không liên quan khi test Redis behavior.

### 11.2. Integration test Spring Cache đầy đủ

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    classes = RedisCacheTestConfiguration.class,
    properties = {
        "spring.cache.type=redis",
        "spring.cache.redis.time-to-live=PT5M",
        "spring.cache.redis.cache-null-values=false"
    })
class ProductCacheRedisIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProps(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired ProductCatalogService products;
    @Autowired InMemoryProductSource source;

    @Test
    void cacheHitSkipsSourceAndEvictionReloadsIt() {
        String id = "it-" + UUID.randomUUID();
        source.upsert(id, "First");
        int before = source.reads();

        assertEquals("First", products.findById(id));
        assertEquals("First", products.findById(id));
        assertEquals(before + 1, source.reads());

        products.update(id, "Second");
        assertEquals("Second", products.findById(id));
        assertEquals(before + 2, source.reads());
    }
}
```

**Test này chỉ đúng khi `ProductCatalogService` được tạo thành Spring bean, không phải `new ProductCatalogService(...)` trong test.** Spring Cache dùng proxy; method call từ bean khác đi qua interceptor. Với các cấu hình Spring Cache khác (multiple CacheManager, custom repository), phải điều chỉnh test configuration cho đúng production wiring.

`#p0` là tham chiếu tham số thứ nhất qua Spring SpEL, tránh phụ thuộc việc Java compiler giữ tên tham số qua `-parameters`. Counter `source.reads()` trong ví dụ là **global của bean test**: khi bật chạy song song các methods dùng cùng context, các phép đo baseline có thể bị request khác can thiệp. Chạy methods này tuần tự hoặc thay bằng per-key counter và test data scope độc lập.

### 11.3. Test không biết cache provider thật thì nguy hiểm

Nếu không ép `spring.cache.type=redis`, test có thể tình cờ dùng `ConcurrentMapCacheManager` do một config khác trong test. Khi đó test hit/miss vẫn xanh nhưng **chưa từng gọi Redis**. Có thể assert bean type/cache provider và kiểm tra Redis thực sự có entry (hoặc network command instrumentation), không chỉ xem source counter.

### 11.4. Không nhầm test source fake với database integration

Trong ví dụ source upsert là atomic map operation, không có transaction, isolation, rollback hoặc outbox. Để test `@CacheEvict` theo commit database, phải dùng **DB container thật hoặc data source transaction-aware** trong test riêng; không suy được từ map test.

## 12. Kiểm thử đúng Redis serialization

Một Redis value có thể là:

- String UTF-8;
- JSON/CBOR/MessagePack theo serializer;
- JDK serialization;
- binary compressed/encrypted;
- hash fields theo Redis data type;
- custom DTO có schema version.

Test phải dùng **đúng serializer/converter và RedisCacheManager** của production, vì một test `StringRedisTemplate` chỉ kiểm tra string serializer; nó không chứng minh Jackson converter của `RedisTemplate<String, ProductView>` hoạt động.

### 12.1. Roundtrip DTO immutable

Một DTO được version hóa:

```java
import java.math.BigDecimal;

public record CachedPrice(
    int schemaVersion,
    String tenantId,
    String sku,
    long revision,
    BigDecimal displayPrice,
    String currency
) {}
```

Test thiết kế:

```text
Given:
  DTO CachedPrice(schema=3, tenant=A, sku=42,
                  revision=17, amount=99.90, currency=USD)
When:
  Write via production RedisTemplate/RedisCacheManager.
  Read via a NEW RedisTemplate/client with same serializer config.
Then:
  DTO fields identical and type reconstructed correctly.
  No ClassCastException, no rounding error.
  Redis physical bytes match expected format/version contract.
```

**Vì sao dùng client mới?** Một đối tượng trả từ cùng Java in-memory cache có thể là đúng tham chiếu trong JVM; cần ép read qua Redis wire/deserialize để bắt lỗi serializer, không chỉ so cùng object vừa tạo.

### 12.2. Test tương thích schema cũ/mới

```text
Old application serializes:
  {"schemaVersion":2,"sku":"42","amount":"99.90"}

New application expects:
  {"schemaVersion":3,"sku":"42","price":"99.90","currency":"USD"}
```

Nếu production rollout nhiều pod phiên bản cũ/mới cùng chạy, cần kiểm tra việc đọc/ghi chéo có an toàn không. Một số hướng:

- Key/region version mới để không đọc payload cũ;
- DTO decoder backward-compatible được kiểm thử;
- Cache invalidation theo thế hệ trong rollout;
- Không chấp nhận default deserializer âm thầm bỏ field critical.

### 12.3. Test precision, encoding và dữ liệu biên

Tối thiểu:

```text
BigDecimal 0.01, 999999999999.99
Unicode tiếng Việt, emoji, ký tự ':' '/'
Null/missing optional fields
Maximum expected payload size
Array/list ordering
Versioned DTO with unknown field
Corrupted/truncated payload
```

Nếu deserialize lỗi, nên phân loại là **cache invalid/serialization error**, invalidate key (trong đúng scope) rồi load source hoặc fail theo domain. Không trả DTO mặc định rỗng rồi nói cache hit thành công.

### 12.4. Test byte-level chỉ khi format là hợp đồng

Nếu Redis value là JSON chia sẻ với nhiều service, raw representation có thể là contract. Nếu Redis chỉ là internal cache của một service, test equality và compatibility cần thiết, nhưng không nên assert thứ tự field JSON khi serializer không bảo đảm thứ tự; điều đó gây test giòn vô nghĩa.

## 13. Cache key: test đủ namespace, tenant, variant và normalization

Ví dụ key logic:

```text
product:v3:tenant-A:sku-42:lang-vi
product:v3:tenant-B:sku-42:lang-vi
product:v3:tenant-A:sku-42:lang-en
```

Ba keys phải khác nếu dữ liệu phụ thuộc tenant/locale. Không chỉ test happy path một tenant.

### 13.1. Test collision do delimiter

Một builder naïve:

```text
tenantId + ":" + sku

tenantId="A:B", sku="C"  -> "A:B:C"
tenantId="A",   sku="B:C" -> "A:B:C"
```

Test canonical encoder với length-prefix, escaping hoặc typed serializer. Đừng giả định user input không bao giờ chứa `:` chỉ vì dữ liệu mẫu không có.

### 13.2. Key scoping không thay authorization

Một key có tenant prefix chỉ giúp tách representation; vẫn phải kiểm tra principal có quyền đọc resource. Test:

```text
Principal tenant-A asks for tenant-B SKU via forged header.
Cache has both A and B entries.

Expected:
  Request rejected based on authenticated identity.
  No B payload is returned to A even on cache HIT.
```

### 13.3. Test key format khi đổi code

Nếu `PriceKey` có field `currency` mới mà key generator vẫn chỉ lấy `sku`, USD/EUR có thể dùng chung cache. Test bằng **cùng SKU, các variants có giá khác nhau**, rồi gọi xen kẽ để phát hiện collision.

### 13.4. Không quét Redis shared instance để assert key

Test có thể kiểm tra các key cụ thể đã biết trong container riêng. Tránh dùng `KEYS *` trên instance chia sẻ/production vì scan toàn keyspace có thể ảnh hưởng latency; Testcontainers tests nên đọc theo exact known key hoặc region adapter.

## 14. TTL và expiration: thử kết quả không dựa vào mili giây chính xác

Redis TTL là behavior theo thời gian thực của server. Một test giòn:

```java
template.opsForValue().set(key, "value", Duration.ofMillis(300));
Thread.sleep(300);
assertNull(template.opsForValue().get(key));
```

Test có thể fail vì scheduling, CI overload và chênh lệch vài ms. Thiết kế tốt hơn:

1. Khẳng định key được lưu với TTL lớn hơn 0 và không phải persistent.
2. Đợi tối đa một khoảng hợp lý cho expiration xảy ra.
3. Assert key cuối cùng không còn; không yêu cầu đúng một ms.

### 14.1. Test TTL với Awaitility

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

String key = "it:ttl:" + UUID.randomUUID();
template.opsForValue().set(key, "v1", Duration.ofSeconds(2));

Long remainingMs = template.getExpire(key, TimeUnit.MILLISECONDS);
assertNotNull(remainingMs);
assertTrue(remainingMs > 0);
assertTrue(remainingMs <= 2_000);

await().atMost(Duration.ofSeconds(6))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertEquals(Boolean.FALSE, template.hasKey(key)));
```

Awaitility có thể được kéo theo bởi test starter hoặc cần test dependency riêng theo project. Con số 2/6 giây **minh họa**, chọn tolerance và máy CI phù hợp. Trong môi trường cực chậm, việc kiểm tra `getExpire` sau write có thể gặp key đã hết hạn; chọn TTL đủ lớn và tách test logic TTL tính toán khỏi integration test expiration.

### 14.2. Redis TTL trả sentinel

Redis `TTL/PTTL` có semantic thường dùng:

```text
-2: key không tồn tại
-1: key tồn tại nhưng không có expiry
>0: thời gian còn lại
```

Spring Data Redis `getExpire` trả `Long` theo đơn vị chỉ định và có thể có null khi không tính được. Không viết assertion `TTL > 0` rồi kết luận pass nếu key persistent; một key không TTL trả -1 phải bị phát hiện.

### 14.3. Test reset TTL trên update

Hai kiểu behavior cần test khác nhau:

```text
SET key value EX newTTL:
  reset expiration dựa trên lệnh mới.

Certain mutation commands:
  có thể giữ nguyên TTL hoặc thay TTL tùy command.
```

Nếu ứng dụng mong `@CachePut` làm sliding TTL, cần test cụ thể: timestamp nạp mới, sau cập nhật TTL có được reset đúng không? Không suy mọi Redis command tự reset expiry.

### 14.4. TTL expiration không phải đúng lúc event callback chạy

Redis key expiration có thể lazy hoặc active; key có thể hết hạn về logic trước khi một sự kiện keyspace notification được phát. Không dùng notification làm nguồn duy nhất cho nghiệp vụ trả hàng/quota; test business expiration với nguồn authoritative/ledger.

### 14.5. Tách unit test thời gian khỏi Redis integration test

Business boundary `now < expiresAt` nên được test bằng `Clock.fixed` ở unit level. Redis integration test kiểm tra **key có TTL và cuối cùng expire**, không cố thay thế unit test tại đúng nanosecond.

## 15. Test invalidation: cập nhật nguồn rồi cache phải biến mất

Với service mục 11:

```text
Given:
  source[sku-42] = "Old"
  GET sku-42 -> populate Redis cache "Old"

When:
  source changes to "New" through method update() with @CacheEvict

Then:
  next GET sku-42 -> "New"
  source read count increases exactly once for new value
  cache key in expected region no longer returns "Old"
```

### 15.1. Tránh test chỉ ở source fake

Test `source.upsert("sku-42","New")` nhưng không gọi `ProductCatalogService.update` chỉ đang sửa source ngoài Spring Cache interceptor. Nếu cache còn bản Old, đó là đúng với cấu hình cache-aside chưa nhận invalidation. Cần test đúng **đường writer thực tế** và sau-commit semantics.

### 15.2. `@CacheEvict(beforeInvocation = true)` có thể sai với transaction

Nếu xóa cache trước khi DB commit rồi writer rollback, request khác có thể nạp dữ liệu cũ hoặc tạo race. Test riêng:

```text
Writer begins transaction.
Writer tries update then rollback.
Cache invalidation must follow documented policy:
  do not publish phantom new revision;
  do not allow stale writer to re-populate after later commit.
```

Với nguồn in-memory mục 11, không test được transaction rollback. Bổ sung PostgreSQL/Testcontainers DB và outbox test khi correctness của application phụ thuộc commit.

### 15.3. Kiểm thử missed invalidation

Nếu ứng dụng có Caffeine L1 + Redis L2, evict Redis một lần không tự xóa L1 của pod khác. Test hai instances, tạm dừng event consumer của pod B, commit revision mới, rồi resume; verify:

- Nếu policy eventual, stale tối đa trong budget;
- Nếu strict minRevision, không trả bản cũ;
- Replayed events không ghi lùi revision.

### 15.4. Phân biệt cache eviction và domain invalidation

Redis có thể xóa key vì TTL/eviction/memory pressure, không chỉ khi writer cập nhật dữ liệu. Test source reload behavior sau cache miss; metrics nên tách causes nếu application biết, không gọi mọi miss là “đã nhận sự kiện thay đổi”.

## 16. Test cache-aside với negative caching

Khi source trả “không có SKU” có hai behavior khả thi:

1. Không cache null; mỗi miss gọi source.
2. Cache một marker `NOT_FOUND` với TTL ngắn và invalidation khi entity được tạo.

### 16.1. Phân biệt confirmed missing với lỗi nguồn

```text
Source returns 404 confirmed:
  may negative-cache within policy.

Source timeout or Redis unavailable:
  UNKNOWN, not NOT_FOUND.
```

Một test quan trọng:

```text
1. Redis misses K.
2. Source is simulated to timeout once.
3. Service returns degraded/error, does not cache NOT_FOUND.
4. Source recovers and returns value.
5. Next read gets value, not a poisoned negative cache entry.
```

### 16.2. Test negative cache key scope

`NOT_FOUND` của tenant A không chứng minh tenant B không có SKU cùng ID. Với auth-sensitive resources, negative caching cũng có thể làm lộ khác biệt tồn tại/không tồn tại qua timing; tuân API policy về `403`/`404`.

### 16.3. Test TTL marker

Nếu marker tồn tại 10 giây, tạo record trong DB sau 1 giây mà không invalidate sẽ khiến user tiếp tục thấy not found 9 giây. Cần xác định **stale negative budget** và test event invalidation hoặc TTL ngắn phù hợp.

## 17. Test atomic Redis operations: một lệnh khác nhiều lệnh

Redis xử lý từng command nguyên tử theo mô hình thực thi của nó, nhưng **một chuỗi GET rồi SET trong nhiều roundtrips không tự biến thành một transaction atomic**.

### 17.1. Race lost update

```text
Request A GET counter = 10.
Request B GET counter = 10.
A SET counter = 11.
B SET counter = 11.
Final counter = 11; expected 12.
```

Nếu bài toán chỉ cần counter nguyên tử, Redis `INCR`/`INCRBY` xử lý trong một command:

```java
String counterKey = "it:counter:" + UUID.randomUUID();
template.opsForValue().set(counterKey, "0");

Long next = template.opsForValue().increment(counterKey);
assertEquals(Long.valueOf(1L), next);

template.delete(counterKey);
```

### 17.2. Concurrency test tăng counter

```text
Given:
  Counter K initialized to 0.
When:
  20 threads each execute INCR K 100 times.
Then:
  Final counter == 2.000.
```

Test phải dùng Redis instance thật và điều phối start gần nhau (barrier), giới hạn số threads/futures và có timeout tổng. Không kết luận 100% chứng minh production durability/failover: `INCR` nguyên tử trên một Redis instance, nhưng replication async/failover có đặc tính khác.

### 17.3. Atomic không đồng nghĩa toàn hệ thống đúng

Dùng Redis `DECRBY` để giảm số lượng có thể nguyên tử, nhưng **không tự commit order DB**. Nếu Redis trả timeout sau khi lệnh đã thực hiện, retry mù có thể giảm hai lần; cần idempotency ledger/transaction chính xác. Test Redis command atomicity là một cấp, test nghiệp vụ đặt hàng cần thêm DB/saga/fault tests.

## 18. Redis transaction, pipeline và Lua phải được test riêng

Ba khái niệm khác nhau:

- **Pipeline:** gửi nhiều commands hiệu quả hơn, không tự đảm bảo atomic isolation của toàn batch.
- **MULTI/EXEC:** gom transaction Redis với semantics cụ thể; không cung cấp rollback kiểu RDBMS sau lỗi command.
- **Lua script:** thực thi logic nhất định nguyên tử trên Redis server (trong điều kiện Redis hỗ trợ), cần thiết kế keys/timeouts và Redis Cluster hash slot.

### 18.1. Ví dụ compare-and-delete lock bằng Lua

Không xóa lock của owner khác:

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
```

Test:

```text
Given:
  SET lock key value=owner-A NX PX 5000
When:
  owner-B invokes compare-and-delete -> result 0, key remains
  owner-A invokes compare-and-delete -> result 1, key absent
Then:
  B cannot delete A's lock.
```

Đoạn script giúp **release đúng owner**, không tự bảo đảm phân tán lock an toàn trước Redis failover/network partition/long GC pauses. Nếu lock bảo vệ ghi DB, cần đánh giá fencing token/transaction invariant; không tuyên bố mọi distributed lock đúng chỉ từ test Lua này.

### 18.2. Redis Cluster hash slot

Một Lua script tham chiếu nhiều keys trong Redis Cluster phải tuân yêu cầu cùng hash slot cho keys được xử lý cùng nhau. Standalone container không bắt được lỗi `CROSSSLOT`; test Cluster topology nếu production cần multi-key Lua/transaction.

### 18.3. Test lỗi trong transaction

Redis `MULTI/EXEC` có semantics riêng về lỗi queue-time và execution-time. Không suy toàn batch rollback như database khi một command runtime-error. Test đúng outcome của từng command, state sau `EXEC` và cách application bù trừ/khôi phục.

## 19. Test optimistic version và chống stale fill

Một integration test cache version guard rất giá trị:

```text
t0: Loader A reads source revision=7 and pauses.
t1: Writer commits revision=8.
t2: Invalidation/floor for key K becomes 8.
t3: Loader A resumes and tries to cache revision=7.
Expected: Conditional publish rejected; cache never reverts to 7.
```

### 19.1. Cần một thao tác nguyên tử

Một implementation sai:

```text
GET current cached revision -> 8
check incoming 7 < 8
// meanwhile other clients change state
SET value blindly
```

Cần compare-and-publish (Lua/CAS/atomic map operation) gắn version/generation và floor trong phạm vi tính đúng đắn. Test race bằng controlled pause/latches, không tin xác suất race tự xảy ra đủ thường xuyên.

### 19.2. Metrics phải phân biệt detected và served

Trong test trên, một lần `version_regression_rejected` có thể tăng, nhưng nếu người dùng không nhận revision 7 thì `stale_response_served` phải bằng 0. Một test chỉ assert “counter mismatch tăng” không chứng minh read path thực sự an toàn.

### 19.3. Phiên bản nguồn có phạm vi

Chỉ so revision của cùng tenant/resource/variant và epoch. Một giá retail 100 và một giá wholesale 110 không phải chỉ vì số revision khác mà dữ liệu stale; cache key và version metadata phải đủ ngữ cảnh.

## 20. Test invalidation theo sự kiện giữa nhiều process

Khi có Caffeine L1 ở nhiều pods và Redis L2 shared, test ít nhất hai service instances:

```mermaid
flowchart LR
    W["Writer -> DB commit"] --> O["Outbox / message broker"]
    O --> A["Spring Pod A + Caffeine L1"]
    O --> B["Spring Pod B + Caffeine L1"]
    A --> R["Shared isolated Redis"]
    B --> R
    T["Integration test controller"] --> A
    T --> B
```

Các bước:

```text
1. A và B cùng load revision 7 vào L1.
2. Writer commit revision 8; outbox event delivered.
3. A nhận event trước, B nhận sau.
4. GET trên A phải đạt revision 8 theo strict policy.
5. GET trên B trước event:
   - eventual display có thể stale theo budget;
   - strict minRevision 8 không được dùng 7.
6. B nhận event/replay; GET phải không ghi lùi.
```

**Không thể chứng minh bài test này bằng một JVM duy nhất** nếu mọi cache entries dùng chung một Caffeine instance; test phải thể hiện thực tế pod-level L1 isolation (ít nhất hai application contexts với L1 riêng), hoặc một harness mô phỏng cơ chế đó đủ trung thực.

### 20.1. Redis Pub/Sub mất event khi consumer offline

Pub/Sub thông thường không lưu message cho subscriber mất kết nối. Nếu production phụ thuộc durable invalidation, phải test với stream/outbox/queue/reconciliation đúng thiết kế, không suy Redis Pub/Sub cung cấp replay.

### 20.2. Không xóa toàn cache để “cho test pass”

Nếu test gọi `cacheManager.getCache("products").clear()` trên cả pod sau writer update, nó đã **thay thế cơ chế invalidation đang cần kiểm thử**, tạo false positive. Để writer/event thực thi; test chỉ quan sát và assert.

### 20.3. Out-of-order/duplicate events

```text
Receive PriceChanged revision=9
Receive PriceChanged revision=8 later
Receive revision=9 again
```

Floor phải giữ 9, không xuống 8. Duplicate event không làm state diverge. Test cả event consumer retries và crash window (ack trước/sau Redis write) theo kiến trúc.

## 21. Redis timeout và mất kết nối: phải test hành vi ứng dụng, không chỉ lỗi exception

Test với Redis thật thường xanh ở điều kiện lý tưởng. Production gặp network latency, connection pool exhaustion, failover/reconnect và command timeout. Một test tốt cần kiểm tra **response policy khi Redis không trả trong deadline**.

### 21.1. Fault cần mô phỏng

| Fault | Cách mô phỏng an toàn trong test | Điều cần assert |
| --- | --- | --- |
| Redis chưa khởi động | Client gọi khi container chưa ready | Startup policy có timeout và diagnostics |
| Redis process dừng | Stop container/test proxy | Không treo vô hạn, fail-open/closed theo domain |
| TCP bị cắt | Toxiproxy hoặc network test harness | Client timeout/reconnect không leak resources |
| Thêm latency | Network proxy injection | Request budget được tuân thủ |
| Redis command chậm | Test proxy/controlled Redis workload | Circuit breaker nhận diện slow calls |
| Pool exhausted | Giới hạn client connections và tạo concurrent requests | Bounded wait/rejection |
| DNS/host sai | Test connection config có kiểm soát | Khởi động lỗi rõ ràng hoặc degrade được định nghĩa |

**Không tạo lỗi bằng cách đổi `spring.data.redis.host` trỏ đến production hoặc shared Redis.** Mọi fault injection phải nhắm vào container/proxy test được sở hữu độc quyền.

### 21.2. Test degraded mode theo domain

```text
Given:
  Public catalog cached snapshot còn trong stale budget.
  Redis L2 timeout; source cũng chậm.

Expected:
  Có thể trả stale nếu đáp ứng tenant/schema/revision/hard deadline.

Given:
  Checkout cần giá chốt và tồn kho thật.
  Redis/source không trả dữ liệu có thẩm quyền.

Expected:
  Không xác nhận đơn chỉ từ stale cache.
  Trả degraded/error đúng hợp đồng và giữ idempotency.
```

**Một test “Redis down thì service vẫn trả 200” chưa đủ chứng minh chịu lỗi**. Có thể service đang vô tình trả thông tin critical sai hoặc bypass authorization.

### 21.3. Lỗi cache không phải cache miss

Khi Redis GET timeout, ứng dụng **không biết key có tồn tại**. Assert rằng hệ ghi outcome `CACHE_TIMEOUT`, không cache marker `NOT_FOUND` rồi khiến request sau bị kết luận vắng mặt sai.

### 21.4. Test thực sự giải phóng nguồn lực

Một request hết hạn 200ms nhưng Redis/DB task vẫn chạy 10 giây có thể làm connection/worker backlog. Kiểm tra active commands, pending tasks, executor queue và permits sau timeout. `Future.cancel(true)` không mặc nhiên hủy được I/O ở server.

## 22. Dùng network proxy để tiêm latency/drop packet

Testcontainers có thể phối hợp với một network proxy chuyên dụng (ví dụ Toxiproxy), đặt giữa client và Redis.

```mermaid
flowchart LR
    J["JUnit + Spring client"] --> TP["Fault-injection proxy"]
    TP --> R["Redis isolated container"]
    T["Test controls latency/bandwidth/cut"] --> TP
```

Thay vì stop Redis thật mỗi lần test, bạn điều chỉnh proxy:

```text
Normal:
  proxy passes traffic, Redis returns quickly.

Latency injection:
  proxy adds +400 ms to network path.

Connection cutoff:
  proxy refuses/drops traffic.

Recovery:
  proxy removes toxic; client reconnects.
```

### 22.1. Những điều cần test

1. Redis client command timeout nhỏ hơn request deadline chung.
2. Không retry vô hạn khi proxy drop packets.
3. Circuit breaker nhận slow/error và chuyển OPEN theo cấu hình test.
4. Khi Redis hồi phục, half-open probes không gây Redis/DB herd.
5. Application không cache lỗi thành business `NOT_FOUND`.
6. Có metrics `redis_timeout`, `redis_pool_wait`, fallback decision và source QPS.

### 22.2. Proxy phải là đường đi thực của test client

Nếu Spring app vẫn trỏ trực tiếp đến container Redis, bạn thêm toxic ở proxy mà tests vẫn xanh — đó là **lỗi wiring test**. Assert client endpoint host/port và chứng minh khi proxy bị ngắt, Redis commands thật **không thể đi qua**.

### 22.3. Test timeout với tolerance

```text
Request deadline configured = 800ms
Redis command timeout       = 100ms
Injected network latency    = 500ms

Expected:
  Redis attempt does not consume entire 800ms budget.
  Request finishes before acceptable hard bound (+ test tolerance).
```

Đừng dùng `assertElapsedTime == 100ms`; scheduling, CI load và JVM warm-up tạo jitter. Assert upper bound có ý nghĩa, log actual p95/p99 và số attempts để phân biệt lệnh bị timeout thật.

## 23. Redis standalone không đại diện cho Cluster/Sentinel/replica

Một Redis container standalone phù hợp:

- Basic string/hash/set/sorted set operations;
- TTL/expiration và serializer;
- Atomic operations/Lua trên một node;
- Spring cache lookup/invalidation cơ bản;
- Redis connection timeout/circuit behavior với lỗi đơn giản.

Nó **không kiểm thử đầy đủ**:

- Redis Cluster hash slot, `MOVED`/`ASK` redirects và topology refresh;
- Cross-slot multi-key operations;
- Sentinel discovery, primary promotion và client reconnect;
- Async replication lag/replica reads;
- Failover rollback/loss of acknowledged-but-not-replicated writes theo cấu hình;
- ACL/TLS/certificate rotation production nếu container không cấu hình tương tự;
- Redis memory eviction policy dưới production-sized load;
- Persistence/AOF/RDB recovery semantics nếu chỉ chạy transient memory.

### 23.1. Khi nào cần topology integration test?

Nếu production dùng **Redis Cluster**, ít nhất phải có một suite chạy đúng Redis Cluster topology để kiểm tra key hash tags, multi-key Lua và client redirects.

Nếu production dùng **Sentinel**, cần kiểm tra discovery/failover/reconnection khi primary bị down, không chỉ stop standalone Redis rồi restart cùng địa chỉ.

Nếu production đọc từ **replica**, test có trì hoãn replication/lag, quyền chọn replica và yêu cầu minRevision. Một Redis primary đơn không thể làm lộ những lỗi này.

### 23.2. Topology phù hợp với môi trường cô lập

Có thể tạo nhiều Redis containers trong một Testcontainers network, cấu hình Sentinel/Cluster/replica theo mục tiêu kiểm thử, hoặc sử dụng test harness được duy trì riêng. Cần quản lý announced addresses/ports để client từ host/container truy cập được; Redis Cluster có thể quảng bá địa chỉ nội bộ Docker không reachable bởi test JVM nếu topology cấu hình sai.

### 23.3. Đừng biến production incident thành test environment

Một suite cluster đắt không có nghĩa được chạy destructive tests trên Redis staging có khách hàng dùng. Tạo cluster **riêng cho CI/test job**, có quota, cleanup và image/config versions rõ ràng.

## 24. Test Redis Cluster: key hash tags và multi-key logic

Redis Cluster phân vùng keys theo hash slot. Hai keys khác slots không thể luôn được xử lý cùng một multi-key script/transaction theo cách standalone.

Ví dụ hai key logic liên quan:

```text
quota:{campaign-42}:remaining
quota:{campaign-42}:reservation:order-001
```

Phần hash tag `{campaign-42}` làm các keys có cùng tag hash về cùng slot theo Redis Cluster key-slot rules. **Đây là kỹ thuật phân vùng, không phải cơ chế phân quyền/khóa toàn cluster.**

Test:

```text
Given:
  Redis Cluster test riêng với nhiều masters/slots.
When:
  Multi-key Lua reads quota and writes reservation keys.
Then:
  Script succeeds only with valid same-slot keys.
  Intentionally different-slot case gets expected error.
  Caller maps CROSSSLOT/redirect errors correctly.
```

### 24.1. Hash tag làm tăng hot-spot?

Đưa mọi keys vào một hash tag chung có thể tập trung tải vào một slot/node, mất lợi thế phân tán của Cluster. Test functional correctness và load distribution; không dùng `{global}` cho mọi campaign chỉ để multi-key script chạy.

### 24.2. Atomic trong một slot không giải quyết business transaction xuyên DB

Một Lua script giảm quota và tạo Redis reservation cùng slot có thể atomic ở Redis, nhưng order database commit ở hệ khác không cùng transaction. Test idempotency, compensation, retry sau ambiguous timeout và reconciliation riêng.

### 24.3. Thử topology refresh

Khi cluster topology thay đổi hoặc slot migrate, Redis client có thể nhận `MOVED`/`ASK`. Integration test phải chứng minh driver tự refresh topology/retry theo budget được thiết kế, không chuyển mọi Redis redirect thành unbounded HTTP retries.

## 25. Redis Sentinel: mô phỏng primary failover và reconnect

Với Sentinel topology, một test có thể:

```text
1. Start isolated primary + replica(s) + Sentinel nodes.
2. Connect application via Sentinel discovery.
3. Write key revision 17, confirm read.
4. Stop primary or isolate network per test harness.
5. Wait for Sentinel promotion under bounded test deadline.
6. Verify client reconnects to new primary.
7. Assert service behavior during failover.
8. Check whether acknowledged writes/data version survived.
```

**Không tự hứa dữ liệu nào đã ACK luôn tồn tại qua failover** nếu replica async chưa nhận write. Test cần đối chiếu Redis persistence/replication configuration và cơ chế phục hồi nguồn dữ liệu có thẩm quyền.

### 25.1. Test eventual vs strict read

Nếu client đọc replica hoặc failover về trạng thái chậm, `Redis GET success` có thể trả revision thấp. Với read-your-writes `minRevision`, phải reject hoặc lấy nguồn đủ version/fail-closed theo policy.

### 25.2. Cleanup phải stop cả topology

Không chỉ stop primary mà để Sentinel/repl containers sống giữa tests. Network, volumes và contexts cần dọn đúng scope; image/certs/ports dùng cho suite phải rõ chủ sở hữu.

## 26. Security integration tests cho Redis

Redis có bảo vệ ở tầng **service connection**, còn authorization người dùng thuộc ứng dụng. Hai lớp cần test riêng:

| Tầng | Điều kiểm thử | Không được suy |
| --- | --- | --- |
| Redis ACL | Credential đúng/không đúng, command/key scope | Redis ACL thay object-level user authorization |
| TLS | Client xác minh certificate, trust chain, timeout | TCP connect thành công đồng nghĩa TLS an toàn |
| Network | Chỉ service test được truy cập container | Mapped port tự động an toàn với mọi CI |
| Data cache | User A không xem cache của user/tenant B | Đúng Redis key là đủ authorization |
| Serialization | Không lưu token/password/plaintext PII không cần thiết | Mọi cache value vô hại vì ephemeral |
| Admin/debug | Không cho endpoint test leak raw Redis values | Redis chỉ nội bộ nên không cần audit |

### 26.1. Không dùng auth-less Redis standalone để chứng minh TLS/ACL

Image Redis mặc định có thể không bắt password và không bật TLS. Nếu production yêu cầu Redis ACL/TLS, một test kết nối không authentication chỉ chứng minh **data behavior**; cần một suite cấu hình certificate/ACL tương ứng, giữ test secrets riêng (không production credentials).

### 26.2. Test cached data sau quyền bị thu hồi

```text
1. A có quyền, GET -> Redis caches protected data.
2. Admin revokes A.
3. A GET again while Redis still HIT.
4. Authorization boundary must deny; no protected body.
```

Test này phải đi qua Spring-managed boundary, không chỉ gọi `RedisTemplate`. `@Cacheable` có thể return cached value trước method body, nên nếu code kiểm tra quyền nằm **bên trong method bị cache**, hit có thể bypass kiểm tra.

### 26.3. Key chứa PII

Khi inspect Redis keys, logs/metrics test không nên ghi raw email, access token, cookie hoặc user secrets. Dữ liệu test là synthetic, nhưng thói quen instrument phải giống chính sách production: bounded labels và redaction.

## 27. Test cùng một ứng dụng với Caffeine L1 và Redis L2

Khi service có multi-level cache:

```text
Request -> Caffeine (local per JVM) -> Redis (shared) -> DB
```

Test chỉ gọi `StringRedisTemplate` không chứng minh đường L1/L2 của Spring đã cấu hình đúng. Cần test:

1. First miss -> DB load -> populate L2 và L1 theo design;
2. Second request cùng pod -> L1 hit;
3. Một pod khác -> L1 miss, L2 hit;
4. Writer update/evict -> cả hai tầng không trả bản đã biết cũ;
5. Redis down -> L1 fresh hit vẫn có thể phục vụ; L1 miss thì đúng fallback;
6. Pod restart -> L1 cold, L2 warm, không tạo source stampede;
7. TTL L1/L2 khác nhau -> policy freshness vẫn đúng.

### 27.1. Spring Cache không tự tạo multi-level manager

Khai báo hai cache managers không tự làm Spring Cache truy vấn L1 rồi L2 đúng thứ tự. Cần một composite/multi-level cache adapter/manager có behavior định nghĩa rõ, hoặc service orchestration tường minh. Test phải chạm **implementation thật** của project; không tự giả định @Cacheable đa tầng.

### 27.2. Không để L1 lặng lẽ kéo dài stale

Redis L2 TTL 30 giây, Caffeine L1 retention 5 phút không đồng nghĩa có quyền dùng 5 phút dữ liệu cũ. Test snapshot `freshUntil`/`staleUntil` và source revision, không chỉ các TTL kỹ thuật.

### 27.3. Không làm mutation trên cached Java objects

Caffeine thường giữ object theo tham chiếu. Nếu DTO mutable, một request sửa field rồi request khác đọc sẽ thấy object bị thay. Test immutable snapshot/defensive copy và không redaction in-place. Redis serialize-deserialize có thể tạo object copy nên bug chỉ xuất hiện ở L1.

## 28. Test request deadline và giới hạn tải khi Redis chậm

Một cache-aside fallback implementation sai có thể:

```text
Redis timeout 500ms
Redis retry 500ms
DB timeout 1.000ms
DB retry 1.000ms
Response overhead 50ms
Total > 3s despite API deadline 800ms.
```

Test cần **budget chung** và bounded concurrency:

```text
Given:
  Redis latency injected 400ms.
  Source response latency 900ms.
  API deadline 800ms.
  Source concurrency limit=8 loads/pod.

When:
  500 concurrent requests arrive.

Then:
  No unbounded queue/futures.
  Source in-flight <= 8 per pod.
  Caller receives allowed stale or a degraded response.
  No business-critical operation is committed from stale cache.
  Underlying source work stops or remains bounded after timeout.
```

### 28.1. Không suy 8/pod là 8/cluster

Nếu có 20 pods, mỗi pod cho 8 nguồn calls có thể tạo 160 requests tới DB. Integration/load tests cần tính tổng cluster budget và các services khác dùng chung nguồn.

### 28.2. Circuit breaker phải phân biệt miss và slow call

Redis cache miss nhanh **không phải lỗi Redis**. Redis hit mất 500ms khi budget 100ms lại là slow call; test breaker thresholds/half-open probes dựa trên hành vi đúng, không chỉ exception count.

### 28.3. Retry budget và idempotency

Một Redis GET idempotent có thể retry giới hạn khi còn deadline; một Redis `DECRBY` hoặc order command không được retry mù sau timeout (lệnh có thể đã thực hiện). Test outcome/idempotency key và source ledger trong kiến trúc nghiệp vụ tương ứng.

## 29. Test resource cleanup và tránh leak sau failure

Một suite có nhiều Redis test classes có thể chạy xanh nhưng để lại:

- Container/process không được stop;
- Connection pool/Redis clients không được đóng;
- Scheduled refresh executor tiếp tục chạy;
- Shared flight registry còn future treo;
- Temporary files/volume/test certs không được dọn;
- Metrics với labels per-test-ID gây cardinality lớn;
- Spring contexts reuse connection factory trỏ đến port cũ.

### 29.1. Test sau fault recovery

```text
1. Start test service connected to Redis.
2. Inject cutoff/latency.
3. Trigger requests and timeouts.
4. Remove toxic/restart isolated Redis.
5. Run fresh GET/SET and verify success.
6. Verify client in-flight/queue returns to baseline.
7. Stop test and ensure no Redis/container leak.
```

Không coi một request thành công sau reconnect là đủ; pool/threads có thể vẫn leak và fail sau vài trăm requests.

### 29.2. Container logs và diagnostics

Khi test fail, thu thập container logs/safe Redis INFO counters, client exceptions và mapped address để debug. Không dump raw Redis values hoặc credentials vào CI logs. Nếu CI có retention dài, dữ liệu test cũng cần synthetic/anonymized.

### 29.3. Cố ý fail assertions để thử cleanup

Trong một test harness riêng, ép exception giữa `set` và `delete`, quan sát `finally` cleanup hoặc container lifecycle dọn đúng. Đừng dựa vào happy path cleanup mới tin tests độc lập.

## 30. Test repeatability: xác minh chạy lại và thay thứ tự vẫn xanh

Một test integration tốt phải:

```text
Run A: tests in declared order -> pass
Run B: randomized order -> pass
Run C: repeat same suite -> pass
Run D: 2 parallel CI jobs -> pass
Run E: after forced test failure -> next run pass
```

Nếu test chỉ pass khi `testCreate` chạy trước `testRead`, đó là test phụ thuộc trạng thái. Nếu hai jobs song song cùng xóa DB index 0, đó là lỗi isolation.

### 30.1. Nguyên tắc độc lập

- Mỗi test tự setup đủ dữ liệu và key namespaces.
- Không dựa vào data còn lại từ test trước.
- Không share mutable static state không được reset.
- Nếu cùng Redis container per-class, phân biệt keys bằng UUID.
- Nếu test cần predictable collision, dùng một namespace riêng và dọn đúng keys.
- Nếu test Spring context cache được reuse, quản lý bean state/Redis lifecycle tương ứng.

### 30.2. `@DirtiesContext` không xóa Redis data

Annotation `@DirtiesContext` buộc Spring TestContext loại bỏ/đóng application context theo scope, **không tự xóa Redis keys** ở container. Ngược lại, xóa Redis DB không tự dọn Spring bean caches/connections/threads. Cần xử lý cả hai nếu test isolation yêu cầu.

### 30.3. Đừng phụ thuộc Redis command order giữa threads

Redis xử lý mỗi command theo một thứ tự, nhưng test không nên mong hai worker threads sẽ đến server theo thứ tự source code tạo threads. Chỉ assert invariants (final count, no stale publication, winner outcome) trừ khi dùng latch/barrier kiểm soát sequence.

## 31. CI pipeline: chạy Redis integration tests trên runner có container runtime

Một pipeline có thể chia thành các lớp:

```text
Stage 1: Unit tests (không Docker)
  - Cache key canonicalization, TTL/freshness policy
  - Version guard và authorization decision

Stage 2: Redis standalone integration
  - Testcontainers Redis
  - RedisTemplate/Spring Cache/TTL/Lua/serialization

Stage 3: Topology-specific integration (khi cần)
  - Cluster/Sentinel/failover/replica lag
  - Multi-pod Caffeine invalidation

Stage 4: Performance / fault game day
  - Latency injection, connection stress
  - Recovery, bounded load, stale policy
```

### 31.1. Runner yêu cầu những gì?

1. Java/JDK và build dependencies phù hợp;
2. Docker/container runtime mà Testcontainers truy cập được;
3. Quyền pull Redis image đã duyệt;
4. Network/mapped ports hoạt động;
5. CPU/memory/disk đủ cho số containers song song;
6. Cleanup policy khi job fail/timeout;
7. CI logs/artifacts được bảo vệ.

Nếu runner dùng Docker-in-Docker, rootless Docker hay daemon từ xa, cần kiểm tra cách Testcontainers xác định host/mapped port. Không giả định `localhost` luôn là Docker host từ bên trong CI runner.

### 31.2. Không cho test runner quyền truy cập Redis thật

Một nguy cơ:

```yaml
# SAI nếu host này thực sự là staging/production Redis.
spring:
  data:
    redis:
      host: redis-staging.internal
      port: 6379
```

Integration tests phải dùng connection info **từ container vừa tạo**, hoặc Redis test instance độc quyền cho job. Có thể thêm guard trong test profile:

```text
Fail-fast nếu:
  Redis host thuộc forbidden/prod DNS suffix;
  container chưa start hoặc không có mapped endpoint;
  destructive cleanup đang nhắm tới non-test connection;
  runtime profile là production.
```

Guard chỉ giảm rủi ro; CI tốt nhất **không có production secrets hoặc network route tới Redis production**.

### 31.3. Image pinning, resource cleanup và reproducibility

`redis:7.4-alpine` chỉ là ví dụ. Với CI reproducible:

- Pin version/digest theo policy, không dùng `latest` vô điều kiện.
- Quản lý CVE và thử nâng Redis/client versions có kế hoạch.
- Dùng image phù hợp với Redis modules/Redis Stack nếu ứng dụng cần.
- Không mở fixed host port 6379 cho các jobs song song.
- Giữ Testcontainers cleanup/resource-reaper hoạt động; không tắt chỉ để làm pipeline xanh rồi để container treo.
- Tách topology chaos tests nặng khỏi smoke suite nhanh, nhưng bắt buộc chạy khi thay failover/cluster code.

### 31.4. Hậu tố test class không tự định nghĩa build lifecycle

Một dự án Maven có thể dùng Surefire cho `*Test`, Failsafe cho `*IT`. Gradle có thể dùng `test` hoặc một task `integrationTest` riêng. Phải cấu hình đúng build tool; nếu bỏ sót tests vì naming convention, pipeline xanh **không đồng nghĩa integration tests đã chạy**.

Ví dụ lệnh người phát triển có thể chạy trong dự án đã cấu hình tương ứng:

```bash
./mvnw verify
./mvnw -Dtest=RedisTemplateIT test
./gradlew test
./gradlew integrationTest
```

Các lệnh là **hướng dẫn minh họa, không được thực thi trong công việc biên soạn bài này**. Nếu CI không có Docker, phải báo test suite bị blocked/skipped theo chính sách, không chuyển tự động sang Redis mock rồi khẳng định pass.

### 31.5. Phân loại thất bại pipeline

```text
Docker daemon unreachable  -> TEST INFRA FAILURE
Redis image pull failed    -> TEST INFRA FAILURE
Cache value wrong on GET   -> PRODUCT BUG
TTL exact-ms flaky         -> TEST DESIGN BUG
Spring context old port    -> TEST LIFECYCLE BUG
```

Không bắt mọi exception rồi skip/`assertTrue(true)` để làm pipeline xanh. Cần log failure class và nguyên nhân đủ để sửa đúng tầng.

## 32. Những assertions cần có ngoài `assertEquals`

| Đối tượng | Assertion thực dụng | Chứng minh |
| --- | --- | --- |
| Value | Redis roundtrip đúng type/fields | Serializer/wire contract |
| Key | Đúng namespace/tenant/variant | Không collision |
| TTL | Có expiration, eventually absent | Redis TTL thực thi |
| Miss | Lần đầu load source, lần hai hit | Cache-aside behavior |
| Evict | Writer update -> read sau lấy mới | Invalidation path |
| Negative | Timeout không tạo NOT_FOUND | Lỗi nguồn không poison cache |
| Atomic ops | INCR final count chính xác | Single-command atomicity |
| Lua | Wrong owner không xóa lock | Compare-and-delete semantics |
| Version | Revision thấp không đè cao | Chống stale fill |
| Multi-pod | Pod B không trả known-bad version | L1/L2 consistency contract |
| Fault | Redis timeout không treo API | Deadline/circuit/fallback |
| Resources | Inflight/queues về baseline | Không leak |
| Metrics | Hit/miss/rejected/stale đúng điểm | Observability chính xác |

### 32.1. Chỉ assert response là chưa đủ

Kết quả hai lần GET cùng là `"Old"` có thể đến từ Redis hit thật, database trả cùng value, Caffeine L1 hit, biến static hoặc HTTP client cache. Để chứng minh Redis path, kiểm tra **source load counter, cache provider identity, Redis state hoặc trace outcome** theo scope đúng.

### 32.2. Không dùng một phép đo latency làm benchmark

Assertion `elapsed < 5ms` giòn và phụ thuộc CI scheduling. Kiểm tra functional hit bằng source calls, còn throughput/p95/p99 đo trong load test có nhiều mẫu, warm-up và môi trường ổn định.

### 32.3. Test sau loader exception

Nếu source ném exception, test request kế tiếp sau khi nguồn hồi phục lấy được dữ liệu mới, không bị marker lỗi hay `null` poisoned cache giữ trong Redis.

## 33. Quan sát integration test bằng metrics và logs

Một test không nhất thiết chạy Prometheus server; có thể assert Micrometer `MeterRegistry` hoặc test recorder gắn vào Spring context:

```text
cache.lookup_total{tier=l2,outcome=hit}
cache.lookup_total{tier=l2,outcome=miss}
cache.timeout_total{tier=l2}
cache.publish_rejected_total{reason=below_floor}
cache.stale_served_total{region=public-catalog}
source.load_total{outcome=success}
source.load_rejected_total{reason=bulkhead}
```

Đây là **metric names gợi ý cho ứng dụng**, không mặc định Spring Cache/Redis đã tự xuất.

### 33.1. Đếm tại đúng điểm

Một request miss L1 rồi hit L2:

```text
L1 miss += 1
L2 hit += 1
Final response fresh += 1
Source load += 0
```

Không tăng `source.load_total` chỉ vì cache miss; không tăng `stale_served` khi một candidate bị reject rồi DB trả fresh.

### 33.2. Cardinality, audit và log

Không gắn `cache.key=SKU-42` hoặc `tenantId=<UUID>` lên metrics labels; cardinality và privacy risks lớn. Chỉ dùng `tier`, `region`, `outcome`, `dependency_class` bounded.

Khi test fail, lưu bounded Redis container logs, test ID, mapped host/port, serializer config, source call count, exception class. **Không in Redis password, raw PII hay toàn cache value** ra CI logs.

## 34. Flaky Redis tests: nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Connection refused ngẫu nhiên | Redis chưa ready, context dùng port cũ | Readiness + lifecycle chính xác |
| TTL test fail sát ranh giới | `Thread.sleep`/scheduler jitter | Eventual assertion, TTL đủ dài |
| Source read count sai khi parallel | Shared fake source/static counter | Unique keys + baseline + isolation |
| Evict pass riêng, fail toàn suite | Key từ test trước | Per-test namespace/container scope |
| Redis key absent nhưng response cached | Caffeine L1 trả value | Tách L1/L2 hoặc đo đúng tier |
| Container không pull được image | Registry/network/quota | Image mirror/cache và CI preflight |
| Connection trỏ localhost sai | Remote Docker host | `getHost()` + mapped port |
| Context giữ Redis port đã stop | Spring context caching | Shared container lifecycle hoặc dirty context |
| Concurrency test luôn pass | Race chưa được ép xảy ra | Barrier/latch, controlled pause |
| Cluster CROSSSLOT | Multi-key keys khác hash slots | Hash tags/schema, test đúng topology |
| Failover mất write đã ACK | Replication async hoặc persistence config | Đo và làm rõ durability contract |
| Metric hit rate lệch | L1 + L2/duplicate hooks | Tách tiers/mẫu số, instrumentation owner |

### 34.1. Retry tests không phải sửa flakiness

Nếu một integration test fail 20% rồi CI retry ba lần khiến build xanh, cần giữ logs của lần fail và sửa nguyên nhân thật. Một race do thiết kế có thể bị che bởi retries; tăng timeout vô hạn chỉ làm suite chậm chứ không sửa correctness.

### 34.2. Không phụ thuộc thứ tự test methods

Một test chỉ pass vì test khác đã populate cache là test sai cấu trúc. Mỗi test phải tự seed input/expected state. Nếu cần kiểm thử workflow theo nhiều pha, đặt trong **một test** có các bước rõ, không dùng ordering annotation như cơ chế truyền dữ liệu.

### 34.3. Fake clock khác Redis server time

Một `Clock.fixed(...)` trong JVM chỉ điều khiển logic business của Java. Redis server expiration vẫn dùng đồng hồ Redis thật, nên không thể tua `Clock.fixed` để ép key Redis expire. Dùng unit test cho policy thời gian và integration test eventual expiration riêng.

### 34.4. Tests timeout của kết nối phải có deadline riêng

Nếu Redis driver command timeout chưa được cấu hình, một test cố tình drop TCP có thể treo rất lâu. Đặt test-level timeout, client I/O timeout và harness cleanup; test-level timeout chỉ kết thúc người chờ, không chứng minh underlying Redis client/socket đã giải phóng.

## 35. Bài thực hành tổng hợp: giá flash sale với ba tầng cache

Một API có:

```text
Pricing DB: authoritative source
Caffeine L1: per application pod
Redis L2: shared
Outbox/broker: invalidation events
Spring application: cache reader + pricing policy
HTTP display endpoint + checkout command
```

Hợp đồng:

- Trang sản phẩm có thể cho phép stale hiển thị ngắn theo policy, kèm `dataAsOf`.
- Checkout không chốt một phiên bản giá đã biết sai; dùng quote/source policy có thẩm quyền.
- Mỗi tenant/price list/currency là một cache variant.
- Redis lỗi không được đẩy unlimited misses xuống DB.

### 35.1. Kịch bản nhiều pha

```text
Phase A:
  DB revision=17, price=100000 VND.
  Populate Redis L2 và Caffeine L1 trên Pod A/B.

Phase B:
  DB COMMIT revision=18, price=90000 VND.
  Pause Pod B invalidation consumer.

Phase C:
  Read Pod A with minRevision=18 -> rev>=18.
  Read Pod B with minRevision=18 -> reject stale rev17.

Phase D:
  Resume Pod B consumer; deliver event 18 then 17 (out of order).
  Neither pod may regress to rev17.

Phase E:
  Inject Redis latency, source slow.
  Public display may serve bounded stale by policy;
  checkout never commits unverified stale price.

Phase F:
  Remove faults, recover with bounded cache warm-up.
```

### 35.2. Bảng nghiệm thu

| Bất biến | Bằng chứng test |
| --- | --- |
| Isolation | Tenant, price list và currency không đọc chéo |
| TTL | Redis key có expiry và eventually expires |
| Serialization | DTO revision/amount/currency roundtrip |
| Freshness | minRevision=18 không nhận rev17 |
| Outbox | Event phát sau commit, replay idempotent |
| Event order | Event 17 không hạ floor 18 |
| L1 per pod | Pod B không trả known-bad khi event trễ |
| Cache outage | Redis failure không bypass quote validation |
| Capacity | Origin loads giới hạn khi Redis slow |
| Observability | Detected/rejected/stale-served phân biệt |

### 35.3. Không tự xóa cache cho test pass

Nếu test gọi `cache.clear()` trên mọi pod sau writer commit, nó đã **thay cơ chế invalidation của ứng dụng bằng test code**. Hãy để writer/outbox/consumer thực hiện; test quan sát và assert. Chỉ cleanup test keys sau khi test hoàn tất.

### 35.4. Ghi phạm vi môi trường vào report

```text
Redis topology/image/config
Which dependencies are real vs fake
Source and cached revisions
Expected vs observed results
Number of source calls
Fault injected and recovery duration
Metrics/reject reasons
Cleanup outcome
```

Một Redis standalone test không chứng minh Sentinel failover, Cluster slot redirects, CDN caching hoặc DB transactional outbox. Mỗi claim phải gắn với môi trường test đã thực sự dùng.

## 36. Ma trận tối thiểu cho một suite Redis standalone

| Nhóm | Happy path | Failure/edge case |
| --- | --- | --- |
| Connectivity | PING, GET/SET | Startup delay/refused connection |
| Serializer | DTO roundtrip | Unknown schema/corruption |
| Key builder | Tenant/variant distinct | Delimiter collision/forged tenant |
| TTL | Key expires | Persistent key/expiration boundary |
| Invalidation | Update -> fresh reload | Wrong key/rollback |
| Negative cache | Confirmed NOT_FOUND | Timeout không thành NOT_FOUND |
| Atomic ops | INCR correct total | GET+SET lost update demonstration |
| Lua | Owner-safe release | Wrong owner/missing key |
| Spring proxy | @Cacheable HIT | Self-invocation/other CacheManager |
| Version guard | Newer publish wins | Late loader old revision |
| Fault handling | Redis healthy | Timeout/reconnect/retry budget |
| Cleanup | Unique keys removed | Exception mid-test, repeat run |

Standalone tests không thay Cluster hash-slot, Sentinel failover, replica lag hoặc application security tests khi production dùng chúng. Một test plan tốt ghi **capability nào đã được chứng minh** thay vì chỉ gắn nhãn “Redis tested”.

## 37. Runbook khi Redis integration test thất bại

### 37.1. Xác nhận đang kết nối đúng môi trường

1. Kiểm tra Redis container có thuộc test job và đã ready.
2. Kiểm tra Spring `RedisConnectionFactory` dùng host/mapped port từ container.
3. Xác nhận không có custom connection factory hardcode host khác.
4. Kiểm tra test namespace và liệu container đang bị reuse/shared ngoài ý muốn.
5. Không thử `FLUSHALL` như bước debug đầu tiên.

### 37.2. Tách lỗi source và cache

```text
If source reads count unexpectedly high:
  Inspect key builder, TTL, Spring proxy, cache manager, eviction.

If response stale after update:
  Inspect writer commit, @CacheEvict, outbox/event lag, L1/L2 state.

If deserialization fails:
  Inspect serializer/schema/version and raw cached representation.

If test hangs:
  Inspect Redis command timeouts, connection pool, container readiness.
```

### 37.3. Kiểm tra tính xác định

Lặp lại test trong cùng lớp, test class với thứ tự khác, chạy song song có quota. Nếu fail chỉ ở CI, đối chiếu Docker host mapping/resource limits/CPU starvation. Không kết luận bug ở Redis vì test ngủ 300ms quá ranh giới.

### 37.4. Nếu issue chỉ xuất hiện ở production topology

Xác nhận Redis production là standalone, Cluster hay Sentinel; có replica reads, TLS/ACL và failover policy gì. Thiết lập topology test cô lập tương đương trước khi khẳng định đã fix. **Không tạo test bằng cách dùng thẳng production Redis**.

### 37.5. Kết luận phải có evidence

```text
Issue classification: infrastructure / product / flaky test design
Container image and topology:
Spring/Data Redis/Testcontainers versions:
Actual client endpoint (redacted if needed):
Expected contract:
Reproduction steps:
Failing assertion and logs:
Root cause:
Fix + regression test:
```

Không đính kèm bearer token, Redis password hoặc dữ liệu cá nhân thật vào issue; test nên dùng synthetic data và logs được redacted.

## 38. Những nhầm lẫn phổ biến khi kiểm thử Redis

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Mockito RedisTemplate đủ thay Redis.” | Không bắt serializer/TTL/Lua/network | Integration test phải gọi Redis thật |
| “Redis chạy ở localhost:6379 là đã cô lập.” | Đụng Redis developer hoặc service chung | Per-test container/mapped port |
| “Dùng DB index 15 là chắc không xóa nhầm.” | Index có thể chia sẻ process, Cluster không hỗ trợ nhiều DB | Namespace/container độc quyền |
| “`FLUSHALL` trước mỗi test làm mọi thứ an toàn.” | Xóa data người khác nếu nhầm instance | Unique namespace + scoped cleanup |
| “Testcontainers luôn map Redis sang port 6379.” | Port conflict và sai kết nối trên CI | Dùng `getMappedPort(6379)` |
| “Container running là Redis ready.” | Startup race | Readiness strategy/command check |
| “Tôi bật container reuse nên mọi test luôn sạch.” | Data giữ qua runs | Explicit reset/isolation hoặc không reuse |
| “Spring context không bao giờ được reuse.” | Port cũ sau per-class container stop | Quản lý TestContext + container lifecycle |
| “`@SpringBootTest` luôn dùng RedisCacheManager.” | Có thể dùng Map/other CacheManager | Verify provider và Redis state |
| “Cùng kết quả hai lần chứng minh cache hit.” | Source có thể trả cùng value | Assert source call count/tier |
| “`@Cacheable` annotation chạy dù tôi gọi method qua `this`.” | Proxy advice có thể bị bypass | Test bean boundary thật |
| “Test string GET/SET đủ cho DTO JSON.” | Lỗi type/precision/schema không bị bắt | Test production serializer |
| “Nếu key có tenant prefix, không cần check quyền.” | Tenant forged và cross-tenant exposure | Auth tại boundary + key scoping |
| “Redis TTL=0 là vẫn còn key mãi.” | Có thể đang sát expire/no key | Hiểu TTL/PTTL sentinel và units |
| “`Thread.sleep(300)` đủ để test TTL 300ms.” | CI flaky | Awaitility/eventual assertion |
| “`Clock.fixed` làm Redis key expire theo thời gian giả.” | Redis server clock vẫn chạy thật | Fake clock unit, real expiration integration |
| “Redis expiration event luôn phát đúng mili giây.” | Lazy/active expiry behavior | Không dựa event notification làm ledger |
| “`@CacheEvict` tự atomic với DB COMMIT.” | Race rollback/late fill | Transaction/outbox tests |
| “Redis timeout là cache miss.” | Negative cache poisoning | UNKNOWN/timeout khác MISS |
| “Một lệnh INCR đúng là đủ chứng minh mọi lock/quota.” | Thao tác xuyên hệ vẫn rủi ro | Idempotency/ledger tests |
| “GET+SET giống một lệnh INCR.” | Lost update khi race | Test concurrency và atomic command |
| “Pipeline nhiều lệnh là một transaction atomic.” | Intermediate states/races | Phân biệt pipeline/MULTI/Lua |
| “MULTI/EXEC rollback mọi command như SQL.” | Hiểu sai error handling | Test Redis transaction semantics |
| “Lua lock release đúng nghĩa lock chịu failover an toàn.” | Lost lock/fencing risk | Test owner+TTL+fencing theo workload |
| “Redis standalone test đủ cho Cluster/Sentinel.” | Không bắt redirects/CROSSSLOT/failover | Topology-specific suite |
| “Dùng hash tag chung mọi key càng tốt.” | Hot slot/nút thắt | Đo phân bố slots và thiết kế key |
| “Stop Redis container là đủ test network latency.” | Không mô phỏng slow but alive | Proxy latency/drop packet tests |
| “Future timeout chắc chắn dừng Redis/DB work.” | Resource leak sau caller timeout | Test I/O timeout/cancel thực |
| “Redis failover không thể mất write đã ACK.” | Replication async có risk | Kiểm tra durability/consistency contract |
| “Xóa cache trong test chứng minh event invalidation.” | Test thay logic ứng dụng | Để writer/event xử lý, test quan sát |
| “Caffeine và Redis tự nhất quán giữa pods.” | Pod missed event giữ stale | Multi-pod tests + revision guard |
| “AuthZ trong method `@Cacheable` luôn chạy khi HIT.” | Lộ dữ liệu sau revoke | Boundary authorize ngoài cache method |
| “Retry test 3 lần cho xanh là đã sửa flakiness.” | Race/lifecycle bug bị che | Ghi failure, sửa nguyên nhân |
| “Tests xanh khi skip Docker nghĩa Redis integration đạt.” | Không có Redis thực | Báo skipped/blocked minh bạch |
| “Cần đo latency bằng một request dưới 5ms.” | CI scheduling gây kết quả nhiễu | Functional assertions + benchmark riêng |
| “Mọi số trong Redis logs có thể public.” | Secrets/PII/keys lộ | Redact và giới hạn CI artifacts |

## 39. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao unit test mock `RedisTemplate` không chứng minh Redis TTL/serializer chạy đúng?

**Câu 2.** “Redis cô lập” cần tách những khía cạnh nào ngoài việc nó đang chạy?

**Câu 3.** Vì sao không nên dùng `localhost:6379` và `FLUSHALL` trong test integration thông thường?

**Câu 4.** `withExposedPorts(6379)` có đồng nghĩa host port 6379 không?

**Câu 5.** Từ Testcontainers, lấy địa chỉ client trong test runner như thế nào?

**Câu 6.** Container process running có đủ làm readiness của Redis không?

**Câu 7.** `@DynamicPropertySource` giải quyết việc gì với Spring Boot?

**Câu 8.** Vì sao custom `RedisConnectionFactory` hardcode host có thể làm test sai môi trường?

**Câu 9.** Testcontainers per-class container kết hợp Spring TestContext caching có rủi ro gì?

**Câu 10.** Khi nào có thể dùng fake repository cùng Redis thật? Điều gì chưa được chứng minh?

**Câu 11.** Trong Spring Cache, làm sao chứng minh cache hit thực sự bỏ qua source loader?

**Câu 12.** Vì sao `new ProductCatalogService(...)` không tương đương Spring-managed bean đối với `@Cacheable`?

**Câu 13.** Một key cached DTO cần test những trường hợp schema nào?

**Câu 14.** Làm sao test cùng SKU nhưng hai tenant hoặc currencies không đụng cache key?

**Câu 15.** `key=tenant+":"+sku` có thể collision theo cách nào?

**Câu 16.** Redis `TTL/PTTL=-1` nghĩa là gì? `-2` nghĩa là gì?

**Câu 17.** Vì sao test TTL bằng `Thread.sleep(TTL)` có thể flaky?

**Câu 18.** Có thể tua `Clock.fixed` phía Java để Redis server expire key ngay không?

**Câu 19.** Cập nhật source rồi call `@CacheEvict` đúng, test nào cần để kiểm tra invalidation?

**Câu 20.** Test source transaction rollback có thể chứng minh bằng fake in-memory map không?

**Câu 21.** Vì sao Redis timeout không được negative-cache thành `NOT_FOUND`?

**Câu 22.** `INCR` khác `GET + SET` như thế nào khi nhiều threads tăng cùng counter?

**Câu 23.** Redis pipeline có tự làm cả batch atomic không?

**Câu 24.** Lua compare-and-delete lock cần kiểm tra điều gì trước `DEL`?

**Câu 25.** Script đúng trên Redis standalone có đủ chứng minh multi-key script chạy trên Redis Cluster không?

**Câu 26.** Hai keys hash tag `{campaign-42}` có đặc tính gì trong Redis Cluster?

**Câu 27.** Vì sao Redis lock release đúng owner chưa đủ bảo đảm nghiệp vụ tồn kho/order?

**Câu 28.** Loader rev=7 cố put sau khi writer nâng floor=8. Test phải assert gì?

**Câu 29.** Có thể dùng một Redis instance và một JVM để chứng minh invalidation giữa 20 pods Caffeine độc lập không?

**Câu 30.** Redis Pub/Sub có tự phát lại event cho pod offline không?

**Câu 31.** Vì sao Redis standalone không thể chứng minh Redis Sentinel primary promotion?

**Câu 32.** Redis replication/failover có thể khiến một read trả revision cũ dù lệnh GET thành công không?

**Câu 33.** Nếu Redis mất kết nối còn checkout cần giá/tồn kho, có nên trả stale cache và chốt đơn cho nhanh không?

**Câu 34.** Test nào chứng minh quyền truy cập được re-check sau khi cache populated và user bị revoke?

**Câu 35.** Hai CI jobs dùng chung Redis DB index 0 và cùng `FLUSHDB` sẽ ra sao?

**Câu 36.** `@DirtiesContext` có tự xóa Redis keys không?

**Câu 37.** Một test concurrency pass nhưng không tạo race có ý nghĩa gì?

**Câu 38.** Test Redis fault timeout cần kiểm tra gì ngoài HTTP response time?

**Câu 39.** Cache hit rate 95% có chứng minh dữ liệu còn mới so với DB không?

**Câu 40.** Vì sao metrics test không nên dùng raw SKU/userId làm labels?

**Câu 41.** Test environment thiếu Docker; có nên fallback sang Mockito rồi báo integration passed không?

**Câu 42.** Điểm khác nhau giữa Redis test “có kết nối” và test “đúng theo nghiệp vụ” là gì?

### Đáp án gợi ý

1. Mock chỉ giả kết quả phương thức; không đi qua wire protocol/Redis server/serializer/TTL thực.
2. Hạ tầng, data/namespace, config/version và vòng đời setup/cleanup.
3. Có thể trỏ nhầm Redis khác và xóa dữ liệu; dùng container độc quyền, mapped port động, cleanup theo scope.
4. Không. Nó là container port, host port do runtime map động.
5. `redis.getHost()` và `redis.getMappedPort(6379)`.
6. Không. Cần readiness probe/WaitStrategy có timeout hoặc Redis command health.
7. Inject host/port tạo động vào Spring application context trước khi kết nối.
8. Properties test không override custom bean đó, client vẫn có thể kết nối Redis ngoài container.
9. Spring context cũ có thể giữ connection factory trỏ tới mapped port của container đã stop.
10. Có thể test cache behavior mà không cần DB container; chưa chứng minh transaction/rollback/outbox/SQL thật.
11. So source load counter trước/sau hai requests cùng key và xác nhận provider Redis đúng.
12. Spring Cache annotation thường dùng proxy; object `new` không qua interceptor.
13. Current version roundtrip, nullable fields, precision, unknown/missing fields, old/new schema, corrupted payload.
14. Seed cùng SKU nhưng giá khác theo tenant/currency, gọi xen kẽ, assert không bị cross-variant hit.
15. Tenant `A:B` + SKU `C` và tenant `A` + SKU `B:C` đều có thể tạo `A:B:C`.
16. `-1`: key tồn tại không expiry. `-2`: key không tồn tại.
17. Scheduling, network, GC và CI load khiến assertion tại đúng ms không ổn định.
18. Không. Redis server clock/expiration độc lập với fake clock của JVM.
19. Populate cache Old, update qua service writer thực, read lại New và kiểm tra source call count/Redis state.
20. Không. Fake map không có commit/rollback semantics; cần database integration riêng.
21. Timeout là unknown, không chứng minh bản ghi không tồn tại.
22. `INCR` là một Redis command nguyên tử; `GET + SET` nhiều roundtrips có lost update race.
23. Không. Pipeline giúp batching/giảm RTT, không tự làm transaction.
24. Token/owner hiện tại trong Redis phải bằng owner request; không xóa lock của người khác.
25. Không; Redis Cluster có hash slots/CROSSSLOT/redirects, cần test topology thật.
26. Cùng hash tag tạo cùng hash slot, giúp một số multi-key operations, nhưng có thể hot-spot.
27. Lock có lease timeout/failover; phải có fencing/idempotency/ledger hay transaction cho nghiệp vụ.
28. Conditional publish reject rev 7, cached version không lùi, metric `publish_rejected` tăng, không serve strict stale.
29. Không đầy đủ; phải có nhiều contexts/pods với Caffeine L1 độc lập và event delivery/catch-up.
30. Không; Redis Pub/Sub bình thường không durable replay khi subscriber offline.
31. Standalone không có Sentinel discovery/leader election/promotion semantics.
32. Có. Replica lag/failover rollback có thể để lộ state cũ tùy setup.
33. Không. Command critical cần nguồn/quote/atomic reservation có thẩm quyền hoặc fail-closed.
34. Populate cache dưới user A có quyền, revoke, đọc lại cùng key trên HIT và assert không có body.
35. Xóa data của nhau, test flaky/cross-job contamination; cần container/namespace riêng.
36. Không. Nó dọn/đóng Spring context, không xóa Redis server keys.
37. Không chứng minh race safety; cần barrier/latch để điều phối đồng thời thực.
38. Client/server I/O cancellation, queue/connection permits, retry attempts, source QPS và correctness fallback.
39. Không. Hit không có nghĩa source revision mới nhất hay authorization/business policy đúng.
40. Cardinality tăng rất lớn, tốn lưu trữ/query và có thể làm lộ identifiers.
41. Không. Báo blocked/skipped minh bạch, chạy suite trên runner có container runtime.
42. PING/GET thành công mới là connectivity; test nghiệp vụ kiểm chứng key/TTL/invalidation/version/permission/failure behavior.

## 40. Checklist trước khi đưa Redis integration tests vào CI và release

### 40.1. Môi trường và cách ly

- [ ] Redis dùng cho tests do Testcontainers/runner quản lý độc quyền, không phải production hoặc shared staging.
- [ ] Redis image/version/digest và Redis client/Spring Boot/Testcontainers versions được quản lý rõ.
- [ ] Docker/container runtime truy cập được từ CI runner, có image pull/network/CPU/memory/disk phù hợp.
- [ ] Client kết nối bằng `getHost()`/`getMappedPort` hoặc connection details hợp lệ, không hardcode localhost:6379.
- [ ] Có readiness check với timeout, không phụ thuộc sleep cố định.
- [ ] Test data là synthetic; không đẩy PII/secrets thật vào Redis container hoặc CI logs.
- [ ] Có per-test unique namespace hoặc per-test container; test parallel không đụng key.
- [ ] Cleanup keys và container theo ownership; không gọi `FLUSHALL` trên Redis chưa được kiểm chứng là độc quyền.
- [ ] Không dùng Redis DB index đơn thuần như biện pháp phân lập khi có Cluster hoặc process shared.
- [ ] Spring contexts không reuse connection factory trỏ vào container đã dừng.
- [ ] Không bật container reuse không kiểm soát; mỗi run phải có state rõ ràng.

### 40.2. Tính đúng đắn của cache

- [ ] Test Redis GET/SET/hasKey/delete và RedisTemplate thật.
- [ ] Test production serializer trên DTO có schema version, BigDecimal, Unicode và dữ liệu biên.
- [ ] Test invalid/corrupted/old-schema payload không được dùng âm thầm.
- [ ] Test key canonicalization, namespace, tenant, currency, locale, price list và delimiter collision.
- [ ] Test cache miss gọi source, cache hit không gọi lại source và đúng CacheManager provider.
- [ ] Test `@Cacheable`/`@CacheEvict` đi qua Spring proxy thật, không tự new bean.
- [ ] Test expiration theo eventually consistent time, không assert chính xác milliseconds.
- [ ] Test Redis `TTL/PTTL` sentinel và key persistent bị phát hiện nếu không đúng policy.
- [ ] Test negative caching phân biệt confirmed absence và source timeout/error.
- [ ] Test invalidation sau cập nhật nguồn, version/generation guard và stale-loader publication.
- [ ] Test không có cross-tenant data hoặc sensitive field leak khi hit.
- [ ] Test authorization vẫn được thực hiện sau revoke dù Redis/Caffeine hit.

### 40.3. Concurrency, atomic operations và distributed behavior

- [ ] Test Redis `INCR/INCRBY` dưới concurrency, không chỉ gọi tuần tự.
- [ ] Test lost update nếu code đang dùng GET+SET, hoặc thay bằng atomic command thích hợp.
- [ ] Test Lua compare-and-delete đúng owner, missing key và error cases.
- [ ] Test transaction/MULTI/pipeline theo semantics Redis thực, không giả rollback kiểu RDBMS.
- [ ] Test distributed lock/fencing/idempotency ở cấp nghiệp vụ khi dùng để bảo vệ DB updates.
- [ ] Test single-flight hot key và cap global loads khi nhiều keys.
- [ ] Test Redis L2 invalidation/catch-up với ít nhất hai Caffeine L1 độc lập nếu production đa pod.
- [ ] Test outbox duplicate/out-of-order/lost event theo guarantee đã chọn.
- [ ] Test strict minRevision chặn stale candidate, không chỉ đếm detected mismatches.
- [ ] Nếu dùng Redis Cluster, có test hash slots, MOVED/ASK, multi-key Lua/CROSSSLOT.
- [ ] Nếu dùng Sentinel, có test primary promotion và client reconnect với topology thật.
- [ ] Nếu dùng read replica, có test replica lag và policy stale/read-your-writes.

### 40.4. Fault tolerance và capacity

- [ ] Test Redis connection refusal, command timeout, network latency/drop và recovery.
- [ ] Test Redis timeout không biến thành cache miss/NOT_FOUND.
- [ ] Test client I/O timeout khác request-level future timeout; không leak underlying work.
- [ ] Test circuit breaker phân biệt fast MISS với slow/error Redis call.
- [ ] Test retry có deadline/backoff/jitter và không nhân tải nguồn.
- [ ] Test Redis outage không bypass authorization/checkout/stock/quota validation.
- [ ] Test graceful degraded mode chỉ phục vụ stale trong hard age/tenant/revision policy.
- [ ] Test bounded source concurrency/QPS/queues khi Redis bị bypass.
- [ ] Test cold cache sau restart và warm-up không tạo DB load spike.
- [ ] Test đúng behavior Redis recovery và không có thread/connection/future leak.

### 40.5. CI, observability và vận hành

- [ ] Unit tests chạy độc lập với Redis; integration suite chỉ pass khi Redis thật hoạt động.
- [ ] Maven/Gradle task discovery thực sự chạy các lớp `*IT` theo pipeline.
- [ ] Docker/pull failures không bị ghi thành integration test pass.
- [ ] Test result phân biệt infra failure, product bug và flaky test design.
- [ ] Logs khi fail có container ID/port/test scope và exception, không chứa secrets/PII.
- [ ] Metrics có bounded labels; phát hiện hit/miss/timeout/source load/stale rejection đúng tầng.
- [ ] Test suite có timeout tổng, readiness timeout và resource cleanup sau failure.
- [ ] Test lặp lại, thứ tự ngẫu nhiên và parallel CI jobs vẫn độc lập.
- [ ] Có fault/game-day suite riêng cho production topology và release-triggered changes.
- [ ] Có owner cho Redis test image upgrades, serializer migration, key-schema changes và flakiness.
- [ ] Có quy trình chứng minh bug cache đã sửa bằng regression test **thực sự đi qua Redis**.
- [ ] Không coi biên soạn STEP 4 là đã chạy QA học thuật chuyên sâu hoặc chạy toàn bộ dự án; các bước tiếp theo phải thực hiện theo điều phối Prime.

## 41. Kết luận: môi trường cô lập là cách chứng minh cache đúng trước khi chịu tải thật

Một luồng kiểm thử có giá trị:

```mermaid
flowchart TD
    P["Định nghĩa hợp đồng DATA_CACHING"] --> I["Khởi tạo Redis test container riêng"]
    I --> S["Spring context + Redis client thật"]
    S --> D["Seed test data và unique keys"]
    D --> H["Happy path: serializer/key/TTL/HIT/MISS"]
    H --> E["Edges: invalidate/negative/error/schema"]
    E --> R["Race: INCR/Lua/stale fill/multi-pod"]
    R --> F["Faults: latency, timeout, failover theo topology"]
    F --> V["Assert dữ liệu, nguồn tải, metrics, cleanup"]
    V --> C["CI report + regression evidence"]
```

Trong module **DATA_CACHING**, các quyết định cache key, TTL, eviction, invalidation, single-flight, Caffeine L1, Redis L2 và Spring Cache đều có thể mang lỗi chỉ xuất hiện ở môi trường phân tán hoặc khi client giao tiếp với Redis thực tế. Môi trường cô lập cho phép lặp lại những điều kiện đó **mà không động vào Redis production**, điều chỉnh latency, kiểm soát dữ liệu và xác nhận các bất biến bằng assertions rõ ràng.

Đặc biệt, cần ghi nhớ:

- **Redis chạy thật** mới chứng minh serializer, commands, TTL và behavior wire; mock vẫn hữu ích cho unit tests logic thuần.
- **Testcontainers mapped port + namespace riêng** là công cụ phân lập, nhưng cần quản lý cả Spring TestContext lifecycle, secrets và cleanup.
- **Một Redis standalone test không đại diện cho mọi topology.** Cluster, Sentinel, replication lag và TLS/ACL phải có suite phù hợp nếu production sử dụng.
- **Assertion phải chứng minh đường đi thật**: cache hit không load lại nguồn, writer invalidation không cần test tự clear, stale loader không ghi lùi và Redis outage không biến dữ liệu sai thành đúng.
- **Tính đúng đắn quan trọng hơn HTTP 200 hay cache hit rate**: giá checkout, quyền truy cập, quota và tồn kho cần nguồn có thẩm quyền; staleness chỉ được dùng trong hợp đồng business rõ ràng.
- **CI xanh chỉ có ý nghĩa khi test đã thực sự chạy** trên môi trường hợp lệ, không bị skip/đổi sang mock; thất bại hạ tầng và flakiness phải được báo cáo minh bạch.

**Kết luận cốt lõi:** Kiểm thử tích hợp Redis bằng môi trường cô lập không chỉ hỏi “Redis có kết nối không?”, mà phải trả lời “ứng dụng có lưu, đọc, hết hạn, invalidated, phục hồi và bảo vệ dữ liệu đúng khi Redis thật hoạt động — kể cả dưới concurrency, lỗi mạng và cập nhật phiên bản hay không?”. Khi kết hợp unit tests deterministic, Testcontainers/Redis thật, topology tests theo production, fault injection, observability và CI cleanup, chúng ta có thể tăng tốc hệ thống bằng cache mà vẫn giữ được **độ mới, tính đúng đắn và khả năng vận hành**.
