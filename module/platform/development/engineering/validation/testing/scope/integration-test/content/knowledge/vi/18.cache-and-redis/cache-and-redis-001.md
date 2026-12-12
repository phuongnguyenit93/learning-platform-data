# Chọn ranh giới kiểm tra giữa ứng dụng, cache và nguồn dữ liệu

## 1. Vấn đề: trả đúng kết quả không có nghĩa cache hoạt động đúng

Một nền tảng học tập thường cần trả lời nhanh câu hỏi “khóa học này còn mở để ghi danh không?”. Trạng thái gốc nằm trong PostgreSQL, nhưng đọc lại database ở mọi request có thể tạo tải lớn. Ứng dụng Spring Boot dùng Redis để lưu tạm kết quả `CourseAvailabilityService.isOpen(courseId)`.

Hãy tưởng tượng ba bài kiểm thử:

1. Test gọi service một lần, nhận `true` và pass. Nhưng nó **không chứng minh Redis đã được sử dụng**: service có thể truy vấn PostgreSQL mỗi lần.
2. Test gọi service hai lần, đều nhận `true` và pass. Nhưng nó **không chứng minh cache hit**: hai lượt truy vấn DB cũng trả cùng kết quả.
3. Test đóng khóa học, sau đó gọi service và nhận `false`. Nhưng nếu test luôn xóa Redis trước mỗi lần đọc, nó **không chứng minh cơ chế invalidation của ứng dụng**.

Ngược lại, một bài test chỉ assert `redisTemplate.hasKey(key)` cũng chưa chứng minh nghiệp vụ chính xác: Redis có thể giữ giá trị của một khóa học khác, dùng sai TTL hoặc không được xóa khi transaction cập nhật database commit.

Vì vậy, khi kiểm thử tích hợp cache, câu hỏi đầu tiên không phải “dùng annotation nào?”, mà là:

> **Cần chứng minh hợp đồng ở ranh giới nào: ứng dụng ↔ cache, ứng dụng ↔ database, hay cả chuỗi ứng dụng ↔ Redis ↔ PostgreSQL?**

Bài này thuộc chương **Cache và Redis** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **source of truth**, cache, cache abstraction và các bean ứng dụng sử dụng chúng.
2. Chọn phạm vi test phù hợp cho cache key, hit/miss, invalidation, TTL, serializer, transaction và failure.
3. Viết integration test dùng **Spring Cache + Redis Testcontainers + PostgreSQL Testcontainers** với assertion độc lập ở cả hai hệ thống.
4. Phát hiện bug cập nhật DB nhưng Redis giữ dữ liệu cũ, kể cả race giữa commit và invalidation.
5. Thiết kế cache-aside, phân vùng dữ liệu, cleanup và test song song mà không dùng `FLUSHALL` tùy tiện.
6. Hiểu giới hạn của test chạy một instance khi hệ thống triển khai nhiều instance, Kafka listener hoặc external HTTP adapter.
7. Biết cách chẩn đoán test “xanh giả” và đưa các test thích hợp vào CI.

## 2. Ba vai trò khác nhau: ứng dụng, cache và nguồn dữ liệu

Một cache không nên được đối xử như “database thứ hai” nếu kiến trúc của nó chỉ nhằm tăng tốc các truy vấn. Ví dụ:

| Thành phần | Vai trò | Dữ liệu lưu | Đặc điểm đáng kiểm tra |
| --- | --- | --- | --- |
| **Spring application/service** | Thực thi nghiệp vụ, quyết định lúc nào đọc/ghi/invalidate | DTO, command, domain objects | Đúng key, đúng thời điểm gọi cache/DB, transaction |
| **Spring Cache abstraction** | Giao diện `CacheManager`/`Cache` và các interceptor `@Cacheable`, `@CacheEvict` | Cấu hình cache name, key và semantics | Proxy/AOP, SpEL key, null, eviction |
| **Redis** | Cache store ngoài process, có TTL và serializer | Key–value, expiry, metadata | Key thực, giá trị thực, TTL, khả năng kết nối |
| **PostgreSQL** | Nguồn dữ liệu gốc (*source of truth*) | Course, enrollment và quan hệ nghiệp vụ | Schema, ràng buộc, commit/rollback, truy vấn |

```mermaid
flowchart LR
    Client["HTTP client"] --> MVC["Controller"]
    MVC --> Service["CourseAvailabilityService<br/>Spring bean"]
    Service --> Interceptor["Spring Cache interceptor"]
    Interceptor -->|HIT| Redis[("Redis Testcontainer")]
    Interceptor -->|MISS| Query["JDBC/Repository"]
    Query --> PG[("PostgreSQL Testcontainer")]
    PG --> Query
    Query --> Interceptor
    Interceptor -->|Cache put| Redis
    Interceptor --> Service
    Service --> MVC
    MVC --> Client
```

Sơ đồ thể hiện mẫu **cache-aside/read-through bằng Spring Cache abstraction**: lời gọi method được interceptor xử lý trước khi gọi tới logic truy vấn DB. Redis lưu bản sao tạm. PostgreSQL quyết định giá trị lâu dài.

Không phải hệ thống nào cũng dùng mẫu này. Có ứng dụng dùng write-through, write-behind, cache làm nguồn dữ liệu chính, hoặc Redis cho distributed lock/session. Bài học này lấy **PostgreSQL làm nguồn sự thật, Redis làm cache đọc**, sau đó chỉ ra cách mở rộng phạm vi nếu hợp đồng khác.

### Cache đúng phải bảo vệ hai loại hợp đồng

- **Hợp đồng chức năng:** trả đúng trạng thái khóa học, quyền của người dùng, giá hoặc nội dung; không trả dữ liệu sai/mất quyền khi cache tồn tại.
- **Hợp đồng caching:** giảm đọc DB khi hit; chọn đúng key; cập nhật/evict đúng lúc; hết hạn trong giới hạn; xử lý Redis không khả dụng theo chính sách.

Một bài test có thể kiểm tra một trong hai hoặc cả hai. Hãy nêu rõ điều đang kiểm chứng thay vì mặc định “service trả đúng” nghĩa “cache hoạt động đúng”.

## 3. Lựa chọn ranh giới theo rủi ro cần phát hiện

| Ranh giới test | Điểm vào và dependency | Phát hiện tốt | Không đủ để chứng minh |
| --- | --- | --- | --- |
| **Unit test logic tạo key** | Gọi hàm thuần, fake repository/cache | Key có tenant/course/version đúng, không hoán đổi ID | Redis serializer, Spring proxy, PostgreSQL |
| **Spring Cache component test** | Service bean qua Spring context + in-memory cache + fake DB | `@Cacheable`, SpEL key, eviction cơ bản | Redis wire protocol, TTL Redis, serialization của provider |
| **Ứng dụng ↔ Redis** | Service thật + Redis Testcontainers + data source giả được kiểm soát | Key, serializer, TTL, cache hit/miss ở Redis | SQL/transaction/migration PostgreSQL |
| **Ứng dụng ↔ PostgreSQL** | Repository/service thật + PostgreSQL Testcontainers, cache off | Truy vấn, commit, constraint, cập nhật nguồn dữ liệu | Cache invalidation hoặc TTL |
| **Ứng dụng ↔ Redis ↔ PostgreSQL** | Service thật, hai container thật, Spring Cache thật | Hit/miss, cập nhật DB, invalidation, readback, tương tác transaction | HTTP/security nếu không đi qua controller |
| **HTTP → ứng dụng → Redis/DB** | `MockMvc` hoặc HTTP server thật, hai container thật | Hợp đồng API và trạng thái cache/DB sau request | Transport TCP/TLS nếu chỉ dùng `MockMvc` |
| **Nhiều instance ↔ Redis chung** | Hai context/process dùng cùng Redis/PostgreSQL | Key chia sẻ, invalidation xuyên instance, cache coherence | Không thể suy từ một `ApplicationContext` duy nhất |
| **Redis outage/recovery** | Redis container bị ngắt hoặc fault proxy, DB vẫn chạy | Fail-open/fail-closed/retry/circuit breaker theo policy | Không thể suy từ mock luôn trả cache miss |

**Quy tắc chọn:** dùng bài test rẻ nhất có thể bắt chính xác lỗi mục tiêu, nhưng bổ sung một số bài integration thật tại những ranh giới mà unit/slice test cố ý bỏ qua. Không kéo Kafka, PostgreSQL và Redis vào một test chỉ kiểm tra cách tạo key; cũng không dùng fake cache để tuyên bố đã kiểm tra TTL Redis thật.

## 4. Định nghĩa hợp đồng cache trước khi viết test

Giả sử endpoint:

```text
GET /api/courses/{courseId}/availability
  200 {"courseId":"...","open":true|false}
  404 khi course không tồn tại

PATCH /api/courses/{courseId}/close
  204 No Content khi đóng thành công
  403 nếu người gọi không đủ quyền
```

PostgreSQL có bảng `courses(id, code, status)`, `status` là `OPEN` hoặc `CLOSED`. Service `isOpen` đọc Redis cache `course-open` với key là UUID khóa học. Khi miss, truy vấn PostgreSQL; khi hit, dùng giá trị Redis. Khi admin đóng course thành công, cache phải được vô hiệu hóa theo chính sách. Cache TTL là **5 phút** trong ví dụ.

Đây là hợp đồng minh họa, không phải cấu hình có sẵn của dự án nào. Một hệ thống có thể chọn TTL ngắn hơn, event-driven invalidation hoặc cache key gồm tenant ID; bài test phải bám hợp đồng thực tế.

### Ma trận Given–When–Then

| Kịch bản | Given | When | Then |
| --- | --- | --- | --- |
| **Cold read** | Redis không có key, DB = `OPEN` | Gọi `isOpen(id)` | Trả true, cache chứa giá trị ứng với ID |
| **Cache hit** | Redis đã có giá trị đúng | Gọi `isOpen(id)` lần nữa | Trả đúng từ cache; không đọc lại DB theo chính sách |
| **Không trộn key** | Course A OPEN, B CLOSED | Gọi cả A và B | Kết quả độc lập; mỗi ID có cache entry riêng |
| **Update + eviction** | A đã được cache OPEN | Đóng A qua service thật | DB CLOSED, cache entry cũ bị evict, đọc lại false |
| **Transaction rollback** | A cached OPEN | Thao tác đóng A rollback | DB vẫn OPEN; cache không chuyển sang trạng thái trái DB |
| **TTL** | Key đã được cache với thời gian sống | Đợi TTL hết theo policy | Miss trở lại và truy vấn nguồn dữ liệu |
| **Redis outage** | DB vẫn hoạt động, Redis mất kết nối | Gọi đọc | Hành vi fail-open/fail-closed theo contract |
| **Unknown course** | DB không có ID | Gọi đọc | Lỗi theo contract; policy negative caching rõ |
| **Multi-tenant** | Tenant A/B trùng business ID | Gọi theo từng tenant | Không rò dữ liệu giữa tenant |
| **Chạy song song** | Nhiều test dùng Redis/DB | Đọc/ghi khác key | Không ảnh hưởng lẫn nhau, không `FLUSHDB` toàn cục |

### Chọn oracle độc lập

Đối với mỗi kịch bản, xác định **dấu hiệu không phụ thuộc vào chính logic đang kiểm tra**:

- Redis key/value và TTL: quan sát qua Redis client hoặc `CacheManager` thật.
- DB state: `JdbcTemplate`/repository thật truy vấn PostgreSQL theo ID.
- Số lần truy vấn DB: SQL instrumentation/metrics có phạm vi rõ, hoặc thay đổi DB trực tiếp **chỉ trong test chẩn đoán cache hit**.
- HTTP: `MockMvc`/client thật với status và JSON.
- Async invalidation: dấu hiệu xử lý sự kiện, timeout và quan sát trạng thái cuối.

Một phép kiểm chỉ `assertThat(isOpen(id)).isTrue()` không đủ để khẳng định đó là hit hay miss.

## 5. Mẫu kiến trúc: Spring Cache đọc Redis, PostgreSQL là nguồn sự thật

### 5.1. Cấu hình Spring Cache minh họa

Trong ứng dụng dùng Spring Boot có `spring-boot-starter-cache` và `spring-boot-starter-data-redis`:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheConfiguration {
    // Spring Boot tự cấu hình CacheManager khi dependencies
    // và các properties thích hợp được cung cấp.
}
```

Khi cần Redis cache qua Spring Boot 3.x, một cấu hình minh họa:

```yaml
spring:
  cache:
    type: redis
    cache-names: course-open
    redis:
      time-to-live: 5m
      cache-null-values: false
  data:
    redis:
      host: localhost
      port: 6379
```

Đây là cấu hình giải thích các **khóa property**, không phải file để tạo trong bài học. Trong integration test, `host`/`port` phải được override bằng cổng động của Redis Testcontainers, **không hardcode localhost:6379**. Với Spring Boot 2.x, prefix property Redis có thể khác (ví dụ `spring.redis.*`); kiểm tra theo phiên bản của dự án.

**Lưu ý:** `@EnableCaching` kích hoạt Spring Cache interception; cấu hình cache provider và `RedisCacheManager` phụ thuộc dependencies/autoconfiguration. Nếu vô tình dùng `ConcurrentMapCacheManager` trong test, kết quả hit/miss đó **không phải bằng chứng Redis integration**.

### 5.2. Service đọc dữ liệu

```java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
class CourseAvailabilityService {
    private final JdbcTemplate jdbc;

    CourseAvailabilityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "course-open", key = "#p0")
    public boolean isOpen(UUID courseId) {
        String status = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class, courseId
        );
        return "OPEN".equals(status);
    }
}
```

`#p0` lấy tham số thứ nhất của method, hữu ích khi metadata tên tham số không được giữ trong bytecode. Method nhận UUID và trả boolean. Nếu không tìm thấy row, `JdbcTemplate.queryForObject` có thể ném `EmptyResultDataAccessException`; ví dụ này giả định controller advice chuyển thành `404`. Spring Cache thông thường không ghi một kết quả thành công khi method ném exception.

**Điều cần kiểm tra:** interceptor chỉ chạy khi lời gọi đi qua **Spring-managed proxy**. Test làm `new CourseAvailabilityService(jdbc)` hoặc service tự gọi `this.isOpen(...)` có thể bỏ qua `@Cacheable` trong chế độ proxy Spring AOP thông thường.

### 5.3. Admin cập nhật DB và phát sự kiện sau thay đổi

```java
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CourseClosed(UUID courseId) {}

@Service
class CourseAdministrationService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    CourseAdministrationService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void closeCourse(UUID courseId) {
        int updated = jdbc.update(
            "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
            courseId
        );
        if (updated != 1) {
            throw new IllegalArgumentException("Unknown course");
        }
        events.publishEvent(new CourseClosed(courseId));
    }
}
```

Thao tác publish event ở đây tạo **Spring application event trong tiến trình**, không phải Kafka record. Event listener ở phần tiếp theo chạy sau commit để không evict dữ liệu khi transaction rollback.

### 5.4. Invalidation sau commit

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CourseCacheInvalidator {
    private final CacheManager cacheManager;

    CourseCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCourseClosed(CourseClosed event) {
        Cache cache = cacheManager.getCache("course-open");
        if (cache == null) {
            throw new IllegalStateException("course-open cache missing");
        }
        cache.evict(event.courseId());
    }
}
```

Với lời gọi `closeCourse` qua Spring proxy, listener có thể được kích hoạt ở giai đoạn **AFTER_COMMIT** của transaction tương ứng. Nó giúp tránh evict cache **do một transaction cuối cùng rollback**. Tuy nhiên, Redis và PostgreSQL **không được commit nguyên tử**: có một khoảng thời gian sau DB commit, trước/during invalidation, mà request khác có thể đọc cache cũ. Nếu Redis mất kết nối lúc evict, database đã commit và cần cơ chế retry/reconciliation theo mức nhất quán yêu cầu.

Đặc biệt, khi test có `@Transactional` và rollback mặc định, event `AFTER_COMMIT` có thể **không chạy**. Vì vậy, muốn kiểm tra behavior production “đóng course → invalidation” thì **không bọc toàn bộ bài test bằng test-managed transaction**.

## 6. Tại sao phải kiểm tra đúng key và namespace?

Một lỗi cache key có thể nguy hiểm hơn một cache miss. Giả sử course ID giống nhau trong hai tenant; nếu key chỉ là `courseId`, tenant A có thể đọc giá trị từ tenant B. Với dữ liệu quyền truy cập hoặc giá theo người dùng, đó còn là vấn đề bảo mật.

### Thiết kế key theo dữ liệu ảnh hưởng kết quả

| Truy vấn | Key không đủ | Key đúng ý nghĩa |
| --- | --- | --- |
| Trạng thái khóa học global | Không có ID hoặc key cố định | `courseId` |
| Trạng thái khóa học theo tenant | `courseId` | `tenantId + courseId` |
| Quyền học tập theo người dùng | `courseId` | `tenantId + userId + courseId + policyVersion` theo contract |
| Giá theo tiền tệ | `productId` | `productId + currency + priceListVersion` |
| Tìm kiếm có filter | `searchText` | Tất cả filter/sort/page có ảnh hưởng kết quả |

Nếu key có tenant/user, phải tạo **hai fixture cùng course ID ở hai tenant khác nhau** và assert kết quả độc lập. Chỉ tạo một tenant không đủ để phát hiện key bị thiếu partition.

### Naming và key prefix trong Redis

Với cấu hình Redis CacheManager mặc định thông dụng của Spring Data Redis, một cache tên `course-open` có thể dùng key dạng:

```text
course-open::11111111-1111-4111-8111-111111111111
```

**Đây là convention mặc định minh họa**, có thể thay đổi do `RedisCacheConfiguration.computePrefixWith(...)`, converter, serializer hoặc custom key generator. Test dựa vào Redis raw key cần biết chính xác cấu hình production; đừng hardcode key convention khi đã bật prefix khác.

**Không** dùng `KEYS *` hoặc `FLUSHALL` trong một Redis chia sẻ để “kiểm tra cache”: các lệnh đó có thể ảnh hưởng toàn hệ thống. Redis Testcontainers dành riêng hoặc namespace/key của chính test là lựa chọn an toàn hơn.

## 7. Xây dựng hạ tầng tích hợp: hai container thật

Để kiểm tra đồng thời Redis cache và PostgreSQL source of truth, bài test chạy:

- PostgreSQL Testcontainers: schema `courses` được Flyway/Liquibase migration của ứng dụng tạo.
- Redis Testcontainers: `redis:7.4-alpine` (ví dụ) với port 6379 được map động.
- Spring Boot `ApplicationContext`: bean service, `CacheManager`, `JdbcTemplate` và transaction manager thật.
- JUnit Jupiter: method có UUID riêng, không phụ thuộc thứ tự test.

### 7.1. Contract schema giả định

```sql
-- Cấu trúc minh họa do migration của ứng dụng sở hữu.
CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('OPEN', 'CLOSED'))
);
```

Đừng để test tự chạy DDL từ một phiên bản khác với production rồi suy ra migration thật đúng. Trong dự án dùng Flyway, test nên khởi tạo DB sạch, chạy migration application sau khi container ready, rồi mới seed fixture.

### 7.2. Cấu hình Spring Boot + Testcontainers trong JUnit

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Tag("integration")
@Tag("cache")
@Testcontainers
@SpringBootTest(properties = {
    "spring.cache.type=redis",
    "spring.cache.cache-names=course-open",
    "spring.cache.redis.time-to-live=PT5M",
    "spring.cache.redis.cache-null-values=false"
})
@ActiveProfiles("test")
class CourseCacheRedisPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void containerProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        properties.add(
            "spring.datasource.username", postgres::getUsername);
        properties.add(
            "spring.datasource.password", postgres::getPassword);

        properties.add("spring.data.redis.host", redis::getHost);
        properties.add(
            "spring.data.redis.port", redis::getFirstMappedPort);
    }
}
```

Ví dụ giả định Spring Boot 3.x, Java/JUnit Jupiter, Spring Cache, Spring Data Redis (ví dụ Lettuce), Spring JDBC, PostgreSQL driver, Testcontainers JUnit/PostgreSQL và Docker runtime phù hợp. Nếu có Redis password/TLS/cluster, phải cấu hình test tương ứng với rủi ro cần kiểm tra. `GenericContainer` chỉ khởi động Redis; không tự chọn Redis `CacheManager` nếu Spring cache auto-configuration bị thay bằng bean khác.

### 7.3. Xác nhận test đang dùng Redis chứ không phải cache trong bộ nhớ

```java
@Autowired CacheManager cacheManager;

@Test
void usesRedisCacheManager() {
    assertThat(cacheManager)
        .isInstanceOf(RedisCacheManager.class);
}
```

Cần import `CacheManager`, `RedisCacheManager`, `Autowired`, JUnit và AssertJ. Assertion này giúp bắt nhầm `ConcurrentMapCacheManager` hoặc `NoOpCacheManager`, nhưng **chưa đủ** để chứng minh Redis thực sự lưu, TTL hoạt động hoặc DB được truy vấn. Các bài sau bổ sung bằng chứng ở từng ranh giới.

## 8. Integration test: cache miss và cache hit có thể quan sát

Một test “gọi hai lần cùng kết quả” chưa chứng minh hit. Ta cần vừa xác minh Redis lưu key, vừa quan sát service **không lấy lại dữ liệu từ PostgreSQL khi key vẫn còn**.

### 8.1. Chuẩn bị fixture độc lập

Bổ sung field và setup vào `CourseCacheRedisPostgresIT`:

```java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;

@Autowired JdbcTemplate jdbc;
@Autowired StringRedisTemplate redisTemplate;
@Autowired CacheManager cacheManager;
@Autowired CourseAvailabilityService availability;
@Autowired CourseAdministrationService administration;

private UUID courseId;

@BeforeEach
void prepareCourse() {
    courseId = UUID.randomUUID();
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "course-" + courseId, "OPEN"
    );
}

@AfterEach
void cleanupOwnData() {
    if (courseId != null) {
        Cache cache = cacheManager.getCache("course-open");
        if (cache != null) {
            cache.evict(courseId);
        }
        jdbc.update("DELETE FROM courses WHERE id = ?", courseId);
    }
}

private String redisKey() {
    // Chỉ đúng với Spring Data Redis prefix/serialization
    // mặc định theo giả định của ví dụ.
    return "course-open::" + courseId;
}
```

Đây là **các thành viên thêm vào cùng lớp test**, không phải đoạn Java top-level độc lập. Cần import `Cache` và các class tương ứng. Nếu project có bảng phụ thuộc `courses`, cleanup cần xóa theo thứ tự foreign key hoặc dùng schema riêng. Khi test chạy song song, mỗi method có UUID khác nhau; tránh `redisTemplate.getConnectionFactory().getConnection().serverCommands().flushDb()` vì nó xóa key của các test khác.

### 8.2. Kiểm tra cold miss làm ấm Redis

```java
@Test
void coldReadLoadsDatabaseValueIntoRedis() {
    assertThat(redisTemplate.hasKey(redisKey())).isFalse();

    boolean open = availability.isOpen(courseId);

    assertThat(open).isTrue();
    assertThat(redisTemplate.hasKey(redisKey())).isTrue();

    Cache cache = cacheManager.getCache("course-open");
    assertThat(cache).isNotNull();
    assertThat(cache.get(courseId, Boolean.class)).isTrue();
}
```

**Bằng chứng:** trước lời gọi Redis chưa có key của fixture; sau lời gọi key tồn tại và giá trị ứng với `courseId` là `true`. Để thêm bằng chứng dữ liệu xuất phát từ PostgreSQL, query `SELECT status FROM courses WHERE id=?` trực tiếp và assert `OPEN`.

**Không nên suy ra:** Redis đã giảm số lần SQL chỉ vì có một key. Điều này cần đo SQL call/query count hoặc thử một tình huống kiểm tra hit.

### 8.3. Phát hiện hit bằng cách thay nguồn dữ liệu ngoài cache

Trong **một test riêng dành cho cache hit**, có thể chủ động cập nhật PostgreSQL bằng `JdbcTemplate` mà **bỏ qua luồng invalidation của ứng dụng**, sau đó quan sát cache tiếp tục trả bản sao:

```java
@Test
void warmKeyIsReadFromRedisRatherThanDatabase() {
    assertThat(availability.isOpen(courseId)).isTrue();

    // Chỉ dùng trong test hit: sửa source of truth trực tiếp,
    // cố tình KHÔNG gọi business service để giữ cache cũ.
    jdbc.update(
        "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
        courseId
    );

    assertThat(jdbc.queryForObject(
        "SELECT status FROM courses WHERE id = ?",
        String.class, courseId
    )).isEqualTo("CLOSED");

    // Bằng chứng về cache hit, KHÔNG phải hành vi nhất quán mong muốn
    // sau một thao tác cập nhật của ứng dụng.
    assertThat(availability.isOpen(courseId)).isTrue();
}
```

Đây là **kỹ thuật chẩn đoán** để phân biệt cache hit với DB read, không phải một kịch bản business update thành công. Trong production, cập nhật qua repository/database ngoài luồng invalidation mà không có cơ chế CDC/event/policy sẽ làm cache stale. Test chứng minh đúng điều đó.

Một cách khác là instrument số lần query SQL hoặc dùng spy tại ranh giới data access **trong khi cache/Redis vẫn thật**, nhưng cần tránh dùng mock repository thay cho DB khi mục tiêu là kiểm tra PostgreSQL.

## 9. Kiểm chứng invalidation: không để fixture xóa hộ bug production

### Tình huống cần chứng minh

1. Cơ sở dữ liệu có course `OPEN`.
2. Service đọc, Redis lưu `true`.
3. Admin gọi `closeCourse` qua Spring bean, PostgreSQL commit `CLOSED`.
4. Application listener xóa giá trị cached sau commit.
5. Lời gọi tiếp theo tới `isOpen` đọc source of truth mới và trả `false`.

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Av as Availability proxy
    participant Redis as Redis
    participant Admin as Admin service proxy
    participant PG as PostgreSQL
    participant Listener as AFTER_COMMIT invalidator

    Test->>Av: isOpen(courseId)
    Av->>Redis: GET key → MISS
    Av->>PG: SELECT status → OPEN
    Av->>Redis: SET key=true, TTL
    Av-->>Test: true
    Test->>Admin: closeCourse(courseId)
    Admin->>PG: BEGIN; UPDATE CLOSED; COMMIT
    Admin->>Listener: CourseClosed AFTER_COMMIT
    Listener->>Redis: Evict key
    Admin-->>Test: completed
    Test->>Av: isOpen(courseId)
    Av->>Redis: GET → MISS
    Av->>PG: SELECT status → CLOSED
    Av->>Redis: SET key=false
    Av-->>Test: false
```

### Bài integration test

```java
@Test
void closingCourseEvictsStaleValueAfterDatabaseCommit() {
    // Arrange: warm Redis with OPEN.
    assertThat(availability.isOpen(courseId)).isTrue();
    assertThat(redisTemplate.hasKey(redisKey())).isTrue();

    // Act: production path, transaction + AFTER_COMMIT listener.
    administration.closeCourse(courseId);

    // Assert 1: PostgreSQL đã commit thay đổi.
    assertThat(jdbc.queryForObject(
        "SELECT status FROM courses WHERE id = ?",
        String.class, courseId
    )).isEqualTo("CLOSED");

    // Assert 2: Key cũ đã bị xóa bởi application, KHÔNG clear ở test.
    assertThat(redisTemplate.hasKey(redisKey())).isFalse();

    // Assert 3: Lượt đọc mới trả dữ liệu đúng và làm ấm cache.
    assertThat(availability.isOpen(courseId)).isFalse();
    assertThat(cacheManager.getCache("course-open")
        .get(courseId, Boolean.class)).isFalse();
}
```

**Quan trọng:** `@BeforeEach` không xóa key ở giữa **Act** và **Assert**; nếu test tự `cache.clear()` trước khi đọc lại, nó có thể làm test xanh ngay cả khi production quên invalidation. Đây là khác biệt giữa **isolation của fixture** và **assertion nghiệp vụ**.

Test trên giả định listener chạy đồng bộ khi transaction hoàn tất và Redis connection hoạt động; nếu invalidation qua Kafka/background job, phải chờ dấu hiệu hoàn tất bằng Awaitility, không khẳng định eviction đã xảy ra ngay khi `closeCourse` trả về.

## 10. Transaction và cửa sổ bất nhất giữa PostgreSQL–Redis

Redis và PostgreSQL thường không cùng một ACID transaction. Vì vậy, câu “DB đã commit” và câu “Redis đã evict” là **hai sự kiện riêng**.

### 10.1. Evict trước commit: stale cache có thể quay lại

Một kịch bản race:

```text
T1: BEGIN → UPDATE courses SET status=CLOSED (chưa commit)
T1: DEL cache key
T2: GET cache MISS
T2: SELECT PostgreSQL → thấy OPEN (T1 chưa commit)
T2: SET cache key = OPEN
T1: COMMIT
Hậu quả: DB=CLOSED, Redis=OPEN cho tới TTL/invalidation tiếp theo.
```

Đây là lý do không nên mặc định `@CacheEvict` gắn cùng một method `@Transactional` sẽ **luôn evict sau commit**. Thứ tự transaction/cache advice và cấu hình transaction-aware cache manager quan trọng. Các giải pháp có thể gồm invalidation after-commit, transaction-aware cache, outbox/event versioning hoặc policy đọc có kiểm soát.

### 10.2. Evict sau commit: vẫn có cửa sổ và khả năng lỗi

`AFTER_COMMIT` giảm nguy cơ evict trước commit, nhưng vẫn có thể xảy ra:

- DB commit thành công, Redis tạm mất kết nối nên evict thất bại.
- Request khác đọc Redis stale trong khoảng giữa commit và eviction.
- Listener process chết sau commit trước khi evict nếu sự kiện chỉ nằm trong process.
- Nhiều instance xử lý cập nhật cùng key và ghi lại cache theo thứ tự không mong muốn.

**Một listener in-process không phải cơ chế delivery bền vững.** Với yêu cầu nhất quán cao hoặc nhiều instance, có thể cần outbox/CDC, key version, event retry/reconciliation, TTL ngắn hơn hoặc tránh cache dữ liệu đặc biệt nhạy cảm.

### 10.3. Trường hợp rollback

Test cần xác minh thao tác update bị rollback không khiến cache mang trạng thái sai:

```text
Given: PostgreSQL OPEN, Redis cached OPEN.
When:
  - Transaction đóng khóa học bắt đầu.
  - Sau UPDATE nhưng trước COMMIT có một lỗi kiểm soát.
  - Transaction ROLLBACK.
Then:
  - PostgreSQL vẫn OPEN.
  - Cache không chứa CLOSED.
  - Các lần đọc tiếp theo trả OPEN.
```

Đừng lấy `@Transactional` trên **test method** để mô phỏng rollback của **service**: service `REQUIRED` có thể join test transaction, callback `AFTER_COMMIT` không chạy, khiến bài test khác production. Hãy gây lỗi bên trong application-managed transaction khi **test không có transaction bao ngoài**, rồi kiểm tra DB và cache.

### 10.4. Test riêng cho lỗi eviction

Khi Redis bị lỗi ngay sau DB commit, application phải có policy rõ: trả success vì DB đã thay đổi và lên lịch retry, hay báo lỗi nhưng giữ idempotency để client không tạo side effect kép? Dù chọn policy nào, test phải:

1. Gây lỗi tại **Redis eviction boundary**, giữ DB thật.
2. Xác minh transaction DB đã commit theo thực tế.
3. Kiểm tra response theo API contract, không tự suy `500` nghĩa DB rollback.
4. Kiểm tra retry/reconciliation hoặc TTL bảo đảm không stale vô hạn.

Đây không phải một bài đơn giản “Mockito.when(cache.evict(...)).thenThrow(...)” rồi tuyên bố đã kiểm tra Redis outage. Mock phù hợp để test policy của application; cần thêm failure integration riêng để xác minh Redis client/network behavior.

## 11. TTL: kiểm tra thời gian sống mà không tạo test dễ flake

TTL (*time to live*) quyết định một cache entry được tồn tại bao lâu. Redis có thể tự hết hạn key theo timestamp; một lệnh đọc sau thời điểm expiry có thể thấy key đã biến mất.

### 11.1. Đọc TTL thật từ Redis

```java
@Test
void cachedEntryHasFiniteTtl() {
    assertThat(availability.isOpen(courseId)).isTrue();

    Long seconds = redisTemplate.getExpire(
        redisKey(), java.util.concurrent.TimeUnit.SECONDS
    );
    assertThat(seconds).isNotNull();
    assertThat(seconds).isPositive();
    assertThat(seconds).isLessThanOrEqualTo(300L);
}
```

Với TTL cấu hình 5 phút, `getExpire` trả thời gian còn lại theo giây. Redis có thể trả giá trị đặc biệt `-1` khi key không có expiry hoặc `-2` khi không có key; kiểm tra `>0` giúp phát hiện thiếu TTL trong kịch bản entry mới. **Không assert chính xác 300 giây** vì độ trễ scheduler, round/truncation và tốc độ CI làm kết quả không ổn định.

### 11.2. Kiểm tra hết hạn và reload

Để chạy nhanh, tạo **một lớp test TTL riêng** với cấu hình TTL ngắn như `PT1S`, có context/cache key tách biệt với lớp đang dùng 5 phút. Sau khi làm ấm cache:

```java
// Mẫu dùng Awaitility cho lớp test có TTL = PT1S.
assertThat(availability.isOpen(courseId)).isTrue();
assertThat(redisTemplate.hasKey(redisKey())).isTrue();

await()
    .atMost(Duration.ofSeconds(8))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(redisTemplate.hasKey(redisKey())).isFalse()
    );

// Nếu nguồn dữ liệu đã đổi có kiểm soát, lượt gọi sau
// phải truy vấn lại PostgreSQL và trả giá trị mới.
```

Đây là skeleton cần import Awaitility/Duration và một test class được cấu hình TTL riêng. Tránh `Thread.sleep(1000)` vì timing không ổn định. Nếu muốn chứng minh **reload từ DB**, sau khi cache được warm có thể cập nhật DB trực tiếp trong test TTL (được giải thích là mô phỏng external change), đợi key expire, rồi assert lượt đọc mới nhận giá trị DB.

### 11.3. Các policy cần phân biệt

| Policy | Ảnh hưởng | Test cần xác nhận |
| --- | --- | --- |
| TTL cố định từ lúc write | Key hết hạn sau thời gian cấu hình | Expiry và reload |
| Time-to-idle (TTI) nếu hệ thống hỗ trợ | Lượt đọc có thể gia hạn expiry | TTL trước/sau hit theo provider/client |
| Không cache giá trị null | Không có key cho kết quả rỗng | Unknown course/negative caching |
| Negative cache với TTL ngắn | Giảm tải khi không tìm thấy dữ liệu | Dữ liệu mới tạo không bị giữ “not found” quá lâu |
| TTL jitter | Giảm nhiều key hết hạn đồng thời | Phạm vi TTL cho phép, không assert giây tuyệt đối |

Redis/Spring Data Redis có phiên bản và cách cấu hình khác nhau; đừng mặc định mọi `RedisCacheManager` hỗ trợ time-to-idle hoặc jitter theo cùng cơ chế. Hãy viết test theo **policy thực tế**.

## 12. Serialization: Java cache value có trở lại đúng nghĩa không?

Cache integration test không chỉ cần có key; giá trị phải được mã hóa và giải mã đúng. `RedisCacheManager` có thể dùng serializer mặc định hoặc custom JSON serializer. Khi triển khai nhiều version ứng dụng, một object trong Redis có thể được ghi bởi version cũ và đọc bởi version mới.

### Rủi ro thường gặp

- Value lưu dưới dạng JDK serialization và thay đổi class/package hoặc `serialVersionUID` làm code mới không đọc được.
- JSON serializer mất type metadata hoặc constructor/record mapping.
- Đổi enum name, field name, timezone hoặc `BigDecimal` precision.
- Hai application versions dùng cùng key prefix nhưng khác value schema.
- Cache chứa object mutable được giả định có cùng identity giữa các lời gọi, trong khi Redis luôn serialize/deserialize qua network.

### Chọn test theo dữ liệu thực

Nếu cache chỉ lưu `Boolean`, bài `cache.get(courseId, Boolean.class)` đủ để kiểm tra type đọc lại trong phạm vi ví dụ. Nếu lưu `CourseSummary`, hãy:

```java
record CourseSummary(
    UUID id, String title, String status, Instant updatedAt
) {}

// Ý tưởng integration test:
// 1. Service gọi lần đầu, cache lưu object thật.
// 2. Đọc raw/typed Redis value với cấu hình serializer production.
// 3. Dùng một Spring context/client tương thích để đọc lại.
// 4. Assert từng field, enum/date và contract version.
```

**Round-trip dùng cùng một serializer** có thể xanh dù cả hai cùng sai hợp đồng consumer. Nếu Redis value schema phải tương thích giữa các phiên bản, cần **golden payload phiên bản cũ** và cross-version deserialization tests. Đừng khẳng định “tất cả serializer tương thích” chỉ vì trong một JVM cùng version viết rồi đọc được.

### Key serialization cũng là hợp đồng

Một key tạo từ `UUID` có thể được convert thành string bằng Spring conversion service trong Redis CacheManager, nhưng `StringRedisTemplate` dùng String serializer. Nếu project custom key serializer/SpEL, key thô có thể khác ví dụ `course-open::<uuid>`. Khi test raw Redis key, hãy dùng cùng prefix/conversion policy hoặc kiểm tra `CacheManager` ở mức abstraction nếu raw wire format không thuộc hợp đồng.

## 13. Null, giá trị không tồn tại và kết quả lỗi

Một repository có thể không tìm thấy course. Lúc này ứng dụng cần chính sách rõ:

- **Không cache exception:** gọi miss lần sau vẫn tới DB; hợp lý khi not-found là bất thường.
- **Negative caching:** cache biểu diễn “không tồn tại” với TTL ngắn, tránh DB bị truy vấn lặp lại.
- **Cache null value:** có thể có placeholder đặc biệt tùy provider.
- **Trả 404 ở HTTP boundary:** caller nhận lỗi nhất quán, không bị biến thành `false` “khóa học đóng”.

`spring.cache.redis.cache-null-values=false` không có nghĩa mọi kết quả `Optional.empty()` hoặc mọi lỗi đều có chính sách bạn mong muốn; behavior cụ thể phụ thuộc return type và Spring Cache interception. Viết test:

```text
Given: courseId chưa có trong PostgreSQL, Redis chưa có key.
When: gọi GET availability.
Then: HTTP 404 theo hợp đồng, không trả false sai nghĩa.
And: Redis key/negative-cache behavior đúng policy.
```

Sau đó tạo course mới có cùng ID **trong một test riêng có kiểm soát** để kiểm tra rằng negative cache không ngăn ứng dụng nhìn thấy dữ liệu mới quá lâu. Phải xét invalidation hoặc TTL thích hợp.

## 14. Cache stampede và đọc đồng thời

Khi một key nóng hết hạn, nhiều request cùng miss có thể truy vấn PostgreSQL đồng thời (*cache stampede*).

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Redis as Redis
    participant PG as PostgreSQL
    A->>Redis: GET hot-key → MISS
    B->>Redis: GET hot-key → MISS
    A->>PG: SELECT course
    B->>PG: SELECT course
    PG-->>A: OPEN
    PG-->>B: OPEN
    A->>Redis: SET hot-key
    B->>Redis: SET hot-key
```

`@Cacheable(sync = true)` có thể yêu cầu cache provider đồng bộ các lượt load cùng key trong phạm vi hỗ trợ, nhưng **không tự bảo đảm single-flight giữa nhiều ứng dụng/Redis clients/processes**. Redis distributed lock, stale-while-revalidate, TTL jitter hoặc coalescing request có các trade-off khác nhau.

### Chọn test concurrency phù hợp

1. **Unit/component test:** đo loader được gọi một lần trong điều kiện giả lập có kiểm soát, nếu cấu hình/provider hỗ trợ.
2. **Redis integration test một JVM:** nhiều thread cùng miss, đo SQL query count và trạng thái cuối. Không assert thứ tự thread cố định.
3. **Multi-instance test:** hai process/context riêng cùng Redis, dùng telemetry SQL và thời điểm đồng bộ để kiểm tra coordination xuyên instance.

Không dùng `Thread.sleep` để cố tạo race; dùng `CountDownLatch`/`CyclicBarrier` có timeout, executor được shutdown đúng cách và fixture độc lập.

## 15. Đúng cache hit vẫn có thể sai nghiệp vụ vì key thiếu phạm vi

Đặc biệt với nền tảng học tập đa tenant, cache kết quả về quyền truy cập hoặc trạng thái subscription có rủi ro rò dữ liệu.

Ví dụ anti-pattern:

```java
@Cacheable(cacheNames = "access-permission", key = "#p1")
public boolean canAccess(UUID tenantId, UUID courseId, UUID userId) {
    // Query theo cả tenantId, courseId, userId
}
```

`#p1` chỉ là `courseId`, bỏ qua tenant và user. Nếu course ID được chia sẻ hoặc quyền thay đổi theo người dùng, cache hit có thể trả dữ liệu người khác.

Thiết kế thay thế phải phản ánh **mọi biến có ảnh hưởng output**:

```java
@Cacheable(
    cacheNames = "access-permission",
    key = "{#p0, #p1, #p2}"
)
public boolean canAccess(
        UUID tenantId, UUID courseId, UUID userId) {
    // ...
}
```

Với Spring Cache SpEL, một composite key cần có cách serialize/convert ổn định cho Redis, đặc biệt qua app versions. Trong một số hệ thống nên dùng custom KeyGenerator tạo string có phân vùng/version rõ ràng thay vì phụ thuộc representation của list key. Test phải có **ít nhất hai user/tenant đối chứng** và kiểm tra hit độc lập.

**Không cache quyết định bảo mật quá lâu** nếu policy thay đổi nhanh; cân nhắc version key, event invalidation, TTL ngắn hoặc không cache ở ranh giới rủi ro cao.

## 16. Redis lỗi: fail-open hay fail-closed?

Một ứng dụng dùng Redis cache để tăng tốc query PostgreSQL phải xác định hành vi khi Redis không sẵn sàng. **Spring Cache mặc định không tự “bỏ qua mọi lỗi Redis rồi đi DB”** trong tất cả cấu hình: Redis client exception có thể lan ra request. Muốn fail-open cần một `CacheErrorHandler`/fallback policy rõ ràng và được kiểm chứng.

| Cách xử lý | Khi phù hợp | Rủi ro và bài test |
| --- | --- | --- |
| **Fail-open to DB** | Cache chỉ tối ưu performance; DB là nguồn sự thật | Redis down → vẫn trả đúng từ DB, theo dõi tải DB, không nuốt lỗi persistence |
| **Fail-closed** | Cache là một phần của invariant/security/coordination không có fallback an toàn | Redis down → từ chối/503 rõ ràng, không cho hành vi nguy hiểm |
| **Stale cache có giới hạn** | Availability/read-heavy, chấp nhận độ trễ cập nhật | Thử giới hạn staleness và quyền dữ liệu |
| **Circuit breaker/backoff** | Tránh làm quá tải Redis/DB khi sự cố | Kiểm tra recovery, metrics và retry |

### Thiết kế hai cấp test

**Policy test:** thay cache boundary bằng test double chủ động ném lỗi để xác minh application xử lý đúng. Hợp lệ để unit-test fail-open logic, nhưng chưa chứng minh TCP/disconnect behavior của Lettuce/Redis.

**Failure integration test:** chạy Redis Testcontainers, mô phỏng mất kết nối bằng cách dừng/tạm ngắt Redis hoặc network fault, giữ PostgreSQL vẫn sẵn sàng; xác minh kết quả HTTP/service và log/metrics theo chính sách. Sau đó khôi phục Redis và kiểm tra cache có thể hoạt động lại. Test này cần quản lý container/context lifecycle riêng, tránh làm sập Redis đang được nhiều test song song dùng chung.

**Đặc biệt:** nếu Redis chứa distributed lock, idempotency marker hoặc auth/session state, fail-open có thể gây sai nghiệp vụ hoặc lỗ hổng bảo mật. Không chọn fail-open chỉ vì muốn request luôn trả 200.

## 17. Nhiều instance: một context đơn không thể chứng minh coherence

Khi hệ thống có nhiều bản chạy Spring Boot, mỗi instance có `ApplicationContext` và các bean singleton riêng nhưng có thể dùng cùng Redis và PostgreSQL. Nếu thay đổi DB từ instance A, B phải thấy kết quả mới theo contract.

### Mẫu kiểm thử phù hợp

```text
Given:
  Instance A và B có context/process riêng.
  Cả hai trỏ tới cùng Redis và PostgreSQL test.
  Course X trong DB = OPEN.

When:
  B đọc X và làm nóng Redis.
  A đóng X qua business operation, DB commit.
  Invalidation của hệ thống được phát tới nơi dùng cache.

Then:
  B đọc X và nhận CLOSED trong giới hạn nhất quán đã định.
  Không dùng cache memory local cũ nếu policy yêu cầu đồng bộ.
```

Một unit test dùng hai object Java nhưng cùng cache fake không tương đương **hai Spring application instances**. Nếu production có local Caffeine + Redis hai tầng, cần test invalidate **cả cache local lẫn Redis**; xóa Redis key không tự làm Caffeine ở mỗi instance sạch.

### Ranh giới consistency cần nói rõ

- **Strong-ish/read-after-write:** caller vừa update phải thấy dữ liệu mới; cần cơ chế cụ thể.
- **Bounded staleness:** cho phép cache cũ tối đa một khoảng thời gian/phiên bản.
- **Eventual consistency:** sau event invalidation, các node hội tụ nhưng không bảo đảm tức thì.

Test phải chờ và assert theo policy đó, không đòi “tất cả node thấy ngay lập tức” nếu hệ thống chỉ cam kết eventual consistency.

## 18. Kafka/outbox để phân phối invalidation: ranh giới bổ sung

Nếu thay đổi khóa học đi qua service, một thiết kế phân tán có thể:

1. Trong transaction PostgreSQL, cập nhật course và ghi outbox `CourseStatusChanged`.
2. Sau commit, publisher gửi Kafka event.
3. Consumer trên từng instance xử lý event và evict local/Redis cache theo key.
4. Khi retry/replay, eviction phải idempotent; consumer theo dõi event ID/version.

```mermaid
flowchart TD
    Admin["Admin API"] --> Tx["PostgreSQL transaction"]
    Tx --> PG[("courses")]
    Tx --> Outbox[("outbox_events")]
    Outbox --> Pub["Outbox publisher"]
    Pub --> Kafka[("Kafka Testcontainer")]
    Kafka --> A["Instance A listener"]
    Kafka --> B["Instance B listener"]
    A --> Redis[("Shared Redis")]
    B --> Redis
    A --> LocalA["Local cache A nếu có"]
    B --> LocalB["Local cache B nếu có"]
```

### Hai bài kiểm tra độc lập có giá trị

| Bài | Ranh giới | Oracle |
| --- | --- | --- |
| API → DB/outbox | Controller/service thật, PostgreSQL | Course đã commit, outbox có đúng event/version |
| Outbox → Kafka → invalidator | Publisher/consumer thật, Kafka + Redis | Broker nhận event, listener xử lý, key được evict |

Chỉ query outbox không chứng minh Kafka đã nhận record. Chỉ gọi `listener.handle(event)` không chứng minh topic, deserializer và consumer group được cấu hình đúng. Nếu test một chuỗi async đầy đủ, dùng `eventId`/`correlationId` riêng và chờ điều kiện hữu hạn bằng Awaitility.

Với negative assertion “event không làm thay đổi cache”, phải có tín hiệu event đã được xử lý/ack hoặc đạt terminal state; đừng query Redis ngay sau `kafkaTemplate.send(...)` rồi kết luận.

## 19. HTTP boundary: khi nào cần MockMvc và khi nào cần server thật?

Chọn mức test theo contract muốn chứng minh:

### 19.1. Service–Redis–DB

Khi mục tiêu là cache key, hit/miss và transaction invalidation, test trực tiếp Spring-managed service bean với hai container thật có thể là lựa chọn nhanh và tập trung.

### 19.2. HTTP → Service → Redis → DB

Nếu lỗi có thể nằm ở mapping ID, security hoặc response:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CourseAvailabilityHttpIT {
    @Autowired MockMvc mvc;

    @Test
    void getAvailabilityReflectsClosedCourse() throws Exception {
        // Given: test đã seed course và đóng qua service thật.
        mvc.perform(get("/api/courses/{id}/availability", courseId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.open").value(false));
    }
}
```

Đây là skeleton: cần hai container và các bean/config tương đương, import `get`/`jsonPath` và authentication phù hợp. `MockMvc` chạy trong tiến trình, không chứng minh TCP/TLS/gateway. Nếu security filter chặn request vì thiếu principal, test chưa đi qua cache boundary.

### 19.3. HTTP qua `RANDOM_PORT`

Khi transport, serialization và server filters là một phần hợp đồng, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` với HTTP client thật. Request chạy trên server thread khác, nên **fixture SQL được tạo trong test-managed transaction chưa commit có thể không nhìn thấy**. Seed fixture đã commit, không dựa `@Transactional` rollback của test để dọn dữ liệu server ghi.

### Đừng mock chính ranh giới cần chứng minh

`@WebMvcTest` với `@MockitoBean CourseAvailabilityService` phù hợp để test status/JSON của controller, nhưng **không** chứng minh Redis hit/miss. Ngược lại, không cần startup MVC để chứng minh Redis TTL nếu API contract không nằm trong scope.

## 20. Fixture và cô lập dữ liệu giữa các test dùng chung Redis

Một nguồn flakiness phổ biến: các test dùng Redis container/database chung, rồi mỗi `@BeforeEach` chạy `FLUSHDB` để bắt đầu sạch. Khi suite chạy song song, test A có thể xóa key mà test B vừa warm.

### Chiến lược cô lập theo thứ tự ưu tiên

1. **Key riêng cho mỗi test** bằng UUID và namespace phù hợp.
2. **Cleanup đúng key** thuộc test, không quét toàn Redis.
3. **Database fixture riêng** theo course/learner ID và tenant.
4. **Không dùng test transaction để giả lập commit** nếu đang kiểm tra invalidation `AFTER_COMMIT`.
5. **Container hoặc logical Redis namespace riêng** nếu test làm việc phá hoại/hạ tầng hoặc thay config toàn cục.
6. **Resource lock/serial execution có chủ đích** với test buộc chia sẻ key hoặc reset global state.

### Cẩn trọng với các thao tác Redis

| Thao tác | Có nên dùng trong test? | Lý do |
| --- | --- | --- |
| `GET`/`TTL`/`EXISTS` key của fixture | Có | Oracle trực tiếp, ít side effect |
| `DEL` đúng key của fixture | Có, khi phù hợp cleanup | Không đụng test khác |
| `SCAN` với prefix riêng | Có thể dùng với điều kiện kiểm soát | Tránh `KEYS *` trên Redis dùng chung |
| `FLUSHDB` | Chỉ khi Redis instance dành riêng cho bài test phá hoại | Xóa tất cả key trong logical DB |
| `FLUSHALL` | Tránh trong shared environment | Xóa tất cả logical DB của Redis instance |
| Dùng `SELECT` index DB khác cho mỗi test | Không coi là isolation mạnh | Redis Cluster/managed Redis có giới hạn; cùng server vẫn shared resources |

Một số Redis deployments không hỗ trợ nhiều logical DB như standalone Redis. Namespace bằng prefix hoặc instance/container riêng thường dễ kiểm soát và chuyển sang production topology hơn.

### Context cache và vòng đời Testcontainers

Spring TestContext có thể cache `ApplicationContext` giữa nhiều test class; trong khi Testcontainers `@Container static` thường theo test class. Nếu một context cached giữ Redis connection tới container class A đã dừng, class B có thể gặp `connection refused`.

Hãy tổ chức lifecycle container **tương thích** với Spring context cache, hoặc tách context cho các cấu hình kết nối khác nhau. `@DirtiesContext` có thể buộc tạo context mới khi thật sự cần nhưng không tự xóa dữ liệu Redis/PostgreSQL bên ngoài. Không dùng nó như biện pháp dọn cache mặc định.

## 21. Nhận diện các bài test “xanh giả”

| Code/test có dấu hiệu | Vì sao có thể xanh giả? | Cách nâng bằng chứng |
| --- | --- | --- |
| `assertThat(service.isOpen(id)).isTrue()` | Có thể chỉ query DB, không hề cache | Assert Redis key/value hoặc SQL query count |
| Gọi `isOpen` hai lần đều true | Hai query DB cũng trả true | Quan sát hit bằng instrument hoặc thay DB bypass trong test chẩn đoán |
| `@SpringBootTest` nhưng cache provider là in-memory | Không chạy Redis | Assert `RedisCacheManager` và Redis key thật |
| Gọi `cache.clear()` trước assertion sau update | Test tự chữa lỗi eviction | Chỉ clear ở Given; sau Act phải để production evict |
| `@Transactional` trên test invalidation `AFTER_COMMIT` | Test rollback, listener không chạy | Dùng application transaction thật không bị test tx bao ngoài |
| `verify(mockRedisTemplate).opsForValue()...` | Chỉ kiểm tra tương tác mock, không có Redis protocol | Redis Testcontainers thật |
| `@Cacheable` trên object tạo bằng `new` | Không đi qua Spring proxy | Inject service bean từ context |
| Query PostgreSQL trong cùng transaction test | Có thể đọc dữ liệu chưa commit | Oracle sau service/request commit |
| Test TTL assert đúng 300 giây | Flaky do thời gian trôi và làm tròn | Assert range, dùng Awaitility |
| Redis outage test chỉ mock exception | Không kiểm tra network/client reconnect | Fault integration với container |
| Một tenant, một user duy nhất | Key thiếu tenant/user vẫn pass | Fixture đối chứng cho hai tenant/user |
| Một context, một JVM | Không phát hiện coherence xuyên instance | Test hai context/process dùng chung Redis |
| Query Redis ngay sau publish Kafka | Listener có thể chưa xử lý | Đợi event/job terminal state |
| Dùng `FLUSHDB` ở mọi `@BeforeEach` | Xóa key test khác chạy song song | UUID/prefix riêng, cleanup chọn lọc |

## 22. Quy trình triage khi cache sai kết quả

```mermaid
flowchart TD
    A["API/service trả dữ liệu sai hoặc stale"] --> B{"PostgreSQL có giá trị đúng?"}
    B -->|Không| C["Kiểm tra transaction, SQL, migration, fixture"]
    B -->|Có| D{"Redis có key/value cũ?"}
    D -->|Không| E["Kiểm tra mapping, query, security, cache miss path"]
    D -->|Có| F{"Key và namespace đúng?"}
    F -->|Không| G["Sửa SpEL/key converter/tenant scope"]
    F -->|Có| H{"Eviction đã chạy sau commit?"}
    H -->|Không| I["Kiểm tra proxy/AOP, listener, event, tx boundary"]
    H -->|Có| J["Kiểm tra race, Redis failure, TTL, multi-instance"]
    C --> K["Chạy lại với fixture độc lập"]
    E --> K
    G --> K
    I --> K
    J --> K
```

### Ma trận triệu chứng và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần lấy |
| --- | --- | --- |
| Redis không có key sau method | `@EnableCaching` thiếu, gọi self-invocation, cache name sai | CacheManager type, proxy, key/TTL |
| Cache luôn miss | TTL quá ngắn, key không ổn định, custom serializer mismatch | Key tạo qua từng request, Redis TTL |
| Hai course trả cùng giá trị | SpEL key sai hoặc thiếu ID | Raw key theo từng fixture, data source values |
| Tenant A thấy dữ liệu B | Key thiếu tenant/user hoặc cache local chung | Fixture hai tenant, key policy |
| DB CLOSED, cache OPEN sau close | Evict không chạy, chạy trước commit, hoặc Redis lỗi | SQL commit, after-commit listener, Redis key |
| Update rollback nhưng cache đã đổi | Eviction/put chạy trước rollback | Transaction boundary và cache writes |
| `ClassCastException` khi đọc cache | Serializer/value schema không tương thích | Redis value, application versions |
| Test pass local, fail CI | Container/ports, timing, context cache, Redis state chung | Docker logs, test IDs, cache prefix |
| Test cache pass nhưng HTTP trả `401/403` | Security filter chặn trước service | Principal/token/CSRF |
| Redis outage gây `500` | Không có fail-open policy hoặc client timeout | Error handler, timeout, DB fallback |
| Đọc DB nhiều dù cache hit | Lời gọi bypass proxy, cache không hit, key không ổn định | SQL metrics và Spring bean path |
| Sau Kafka event cache vẫn cũ | Listener không chạy/chậm, topic/key sai | Broker probe, consumer group, ack, correlation ID |

### Checklist chẩn đoán từng lớp

1. Kiểm tra **nguồn sự thật** PostgreSQL bằng câu SQL theo đúng ID/tenant.
2. Kiểm tra **Spring CacheManager** thực tế, cache name, SpEL key và proxy invocation.
3. Kiểm tra **Redis** có đúng key, value, TTL; không dùng key toàn cục làm oracle.
4. Kiểm tra transaction của application và **thời điểm invalidation** so với commit.
5. Kiểm tra service có đang chạy qua Spring proxy hay self-invocation.
6. Kiểm tra Redis client lỗi, timeout, connection pool và fallback policy.
7. Kiểm tra event/Kafka/async completion và consistency window nếu có.
8. So sánh test chạy riêng và trong suite: fixture, parallelism, context cache, container lifecycle.

Khi ghi log chẩn đoán, dùng test UUID/correlation ID, tên cache, key hash/namespace và thời gian; không log credential, bearer token, dữ liệu người dùng thật hoặc Redis secret.

## 23. Bài thực hành: chọn đúng lớp test cho từng lỗi

Đội phát triển ghi nhận năm bug:

**Bug A:** `CourseAvailabilityService` luôn truy vấn DB dù có `@Cacheable`.

**Bug B:** `closeCourse` commit `CLOSED` ở PostgreSQL nhưng người dùng đôi khi vẫn nhận `OPEN`.

**Bug C:** hai tenant dùng cùng course ID, tenant B đọc nhầm quyền của tenant A.

**Bug D:** Redis down làm mọi request `GET availability` trả `500`, trong khi sản phẩm yêu cầu fallback tới PostgreSQL.

**Bug E:** sau Kafka `CourseStatusChanged`, cache local của instance B không được evict dù Redis key đã xóa.

### Yêu cầu

Với mỗi bug, hãy chọn **ranh giới tối thiểu đủ bắt bug** và một bài test tích hợp bổ sung nếu cần.

| Bug | Ranh giới ưu tiên | Hành động test | Oracle |
| --- | --- | --- | --- |
| A | Spring service ↔ Redis, có thể kèm DB thật | Warm cùng key, kiểm tra hit | Redis key/value, số query hoặc đọc stale có chủ đích khi bypass DB update |
| B | Application ↔ Redis ↔ PostgreSQL | Warm OPEN → close qua service tx → đọc lại | DB CLOSED, key evict, service false; test race riêng nếu cần |
| C | Key generator/service + Redis | Hai tenant/user có cùng course ID | Key partition độc lập, không lộ permission |
| D | Redis fault integration + PostgreSQL | Ngắt Redis, gọi service/API | Fallback DB đúng theo policy, metrics lỗi được ghi |
| E | Multi-instance + Kafka/Redis/local cache | A update, B warm và nhận event | Broker nhận event, B evict local, đọc lại đúng |

### Thực hành sâu: chứng minh test invalidation không bị “xóa hộ”

1. Tạo PostgreSQL course X = OPEN và Redis key chưa có.
2. Gọi `availability.isOpen(X)` để làm ấm cache.
3. Gọi `administration.closeCourse(X)` qua bean thật, **không** gọi `cache.clear()`.
4. Assert DB = CLOSED, Redis key không còn, đọc lại = false.
5. Cố ý bỏ code `cache.evict`/listener ở một nhánh thí nghiệm; xác minh test **thất bại**.
6. Khôi phục code; thử fault injection làm transaction rollback trước commit; DB phải vẫn OPEN, cache không chứa trạng thái CLOSED.
7. Lặp lại với Redis tạm mất kết nối ngay lúc evict; mô tả behavior policy và cách reconciliation.

Phương pháp cố tình tạo một bug để chắc chắn test đỏ khi invariant bị phá là **kiểm tra sức phát hiện** (*mutation-style reasoning*), không chỉ tối ưu cho số lượng test pass.

### Câu hỏi tự đánh giá

1. PostgreSQL là source of truth thì Redis cache hit có thể sai trong trường hợp nào?
2. Tại sao hai lượt gọi service trả cùng giá trị chưa chứng minh cache hit?
3. `@Cacheable` có tự hoạt động khi test tạo service bằng `new` không?
4. Khi nào nên dùng test giả lập cache, khi nào phải dùng Redis Testcontainers?
5. Vì sao một test `@Transactional` rollback mặc định có thể không kích hoạt `AFTER_COMMIT` invalidator?
6. Evict trước DB commit gây stale cache theo trình tự nào?
7. `@TransactionalEventListener(AFTER_COMMIT)` có bảo đảm Redis và PostgreSQL commit nguyên tử không?
8. Muốn chứng minh TTL Redis, có nên assert chính xác 300 giây không? Vì sao?
9. Key thiếu `tenantId` có thể gây lỗi bảo mật gì?
10. Vì sao `FLUSHDB` ở `@BeforeEach` gây flakiness khi chạy song song?
11. Một context Spring kết nối Redis container A đã dừng có thể gây lỗi gì ở class sau?
12. Nếu cache chỉ lưu Boolean, điều gì cần thêm khi chuyển sang lưu object phức tạp?
13. Khi Redis không truy cập được, fail-open có luôn an toàn không?
14. Một outbox event có chứng minh Kafka consumer đã evict cache ở instance B không?
15. Làm sao kiểm thử cache coherence giữa hai application instances?

## 24. Checklist review integration test ứng dụng–cache–database

- [ ] Có mô tả **source of truth**, dữ liệu cached và chính sách consistency/TTL.
- [ ] Chọn rõ ranh giới: key logic, Spring Cache, Redis thật, PostgreSQL thật, HTTP hay multi-instance.
- [ ] Những dependency **nằm trong phạm vi** là bean/hạ tầng thật; mock chỉ đặt ở ngoài phạm vi.
- [ ] CacheManager được xác nhận là Redis implementation khi tuyên bố kiểm thử Redis.
- [ ] Test gọi service qua Spring-managed proxy; đã xét self-invocation/AOP.
- [ ] Key chứa đủ tenant/user/ID/filter/version ảnh hưởng kết quả.
- [ ] Fixture dùng ID riêng; không dùng `FLUSHALL`/`FLUSHDB` trên tài nguyên chia sẻ.
- [ ] Redis host/port lấy động từ Testcontainers; PostgreSQL từ Testcontainers và migration thực.
- [ ] Cold miss assert có key/value và dữ liệu đúng từ DB.
- [ ] Hit có bằng chứng bổ sung, không chỉ gọi hai lần nhận cùng giá trị.
- [ ] Invalidation test làm ấm cache **trước Act** và không tự clear cache **sau Act**.
- [ ] Đã xét transaction commit/rollback và thời điểm eviction; không lấy test transaction che behavior.
- [ ] Có test TTL với timeout/range phù hợp, tránh `Thread.sleep` giòn.
- [ ] Có test unknown/null/negative-cache theo policy.
- [ ] Serializer/key format được kiểm tra khi cache lưu DTO phức tạp hoặc cần tương thích nhiều version.
- [ ] Redis outage có behavior rõ và test phù hợp; không mặc định fail-open.
- [ ] Với Kafka/async, test đợi completion và kiểm tra broker/consumer thật khi trong scope.
- [ ] Với nhiều instance, test riêng cache coherence và local cache invalidation nếu sản phẩm cần.
- [ ] Context cache và vòng đời Redis/PostgreSQL containers tương thích giữa các test class.
- [ ] CI thật sự discover và chạy nhóm cache integration; có test count, container logs và metrics khi lỗi.

## 25. Tổng kết

**Chọn ranh giới kiểm tra giữa ứng dụng, cache và nguồn dữ liệu** là quyết định về **bằng chứng cần có**, không phải về số lượng annotation. Test logic key có thể chạy nhanh với object giả; test Spring Cache cần đi qua proxy; test Redis TTL/serializer cần Redis thật; test tính nhất quán sau cập nhật cần cả Redis và PostgreSQL với application transaction thật. HTTP, Kafka và nhiều instance chỉ nên được kéo vào khi chính những ranh giới đó chứa rủi ro cần chứng minh.

Hãy xây dựng các bài test có fixture và key riêng, quan sát **cả trạng thái source of truth và cache**, kiểm tra đúng thời điểm commit/invalidation, phân biệt cache hit với dữ liệu trả về đúng tình cờ, và không để cleanup của test tự xóa mất dấu hiệu bug. Với JUnit, Spring TestContext, Redis/PostgreSQL Testcontainers và oracle độc lập, bộ kiểm thử tích hợp sẽ phản ánh đúng hành vi ứng dụng, phát hiện dữ liệu stale hoặc rò rỉ key, đồng thời chạy ổn định trong CI.
