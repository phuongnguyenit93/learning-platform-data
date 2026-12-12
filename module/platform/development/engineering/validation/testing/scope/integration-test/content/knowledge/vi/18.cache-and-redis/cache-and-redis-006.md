# Phân biệt cập nhật database với thời điểm cache được cập nhật

## 1. Vấn đề: database đã đúng nhưng Redis còn dữ liệu cũ

Một dịch vụ Spring Boot dùng PostgreSQL làm nguồn dữ liệu chính và Redis để cache trạng thái đơn hàng. Người dùng chuyển đơn từ `PENDING` sang `PAID`. PostgreSQL đã lưu thành công, nhưng request tiếp theo đôi khi vẫn trả `PENDING`. Nguyên nhân có thể không nằm ở SQL hay JSON mapping: **database và cache không được cập nhật trong cùng một giao dịch, cũng không cùng một thời điểm**.

Có nhiều tình huống:

- Service đã thay đổi Java entity nhưng Hibernate chưa `flush` SQL.
- PostgreSQL nhận `UPDATE` nhưng transaction chưa `COMMIT`.
- Database commit rồi nhưng Redis chưa bị invalidate.
- Redis bị xóa trước commit, khiến reader nạp lại dữ liệu cũ.
- Reader đã đọc dữ liệu cũ trước commit nhưng `SET` vào Redis **sau** khi writer invalidate.
- Redis timeout sau DB commit, làm cache cũ tồn tại hoặc API báo lỗi dù write đã thành công.
- Một pod xóa cache cục bộ, pod khác vẫn giữ giá trị cũ.
- Kafka consumer xử lý event invalidation chậm hoặc chưa nhận event.

Bài thuộc chương **Cache và Redis** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi module là thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để giữ bộ test ổn định trên CI.

**Câu hỏi trung tâm:** “Một lệnh ghi database đã thành công” có nghĩa gì, và từ thời điểm nào cache reader thực sự được phép trả dữ liệu mới?

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt object state, transaction-local DB state, committed DB state và Redis state.
2. Vẽ timeline của cache-aside, write-through, eviction trước/sau commit và cache update.
3. Giải thích vai trò/giới hạn của `@Transactional`, `@Cacheable`, `@CacheEvict`, `@CachePut`.
4. Dùng transaction-aware CacheManager, `TransactionSynchronization.afterCommit` hoặc `@TransactionalEventListener(AFTER_COMMIT)` theo đúng mục tiêu.
5. Viết integration test PostgreSQL + Redis Testcontainers kiểm tra commit, rollback, TTL và key thật.
6. Tái hiện race stale repopulation với reader chậm bằng barrier, không dùng sleep tùy tiện.
7. Kiểm tra lỗi Redis sau DB commit, outbox invalidation, consumer và eventual consistency.
8. Xây test có fixture/key riêng, cleanup an toàn và diagnostics CI rõ ràng.

## 2. Bốn trạng thái không được đánh đồng

Giả sử order `O` đang có status `PENDING` trong PostgreSQL và cache Redis.

| Tầng | Trạng thái quan sát được | Chưa chứng minh |
| --- | --- | --- |
| Java entity/DTO | Field trong bộ nhớ đã đổi thành `PAID` | SQL đã chạy |
| PostgreSQL transaction của writer | Writer đã gửi `UPDATE` và tự đọc được `PAID` | Transaction khác nhìn thấy `PAID` |
| PostgreSQL sau commit | Writer commit thành công; reader mới có thể thấy giá trị đã commit theo isolation | Redis đã thay đổi |
| Redis / HTTP reader | Key có thể là `PENDING`, `PAID` hoặc không tồn tại | Tất cả clients đã hội tụ về giá trị mới |

JPA `save`/`flush` hoặc `JdbcTemplate.update` không tự đồng nghĩa transaction đã commit. Redis `DEL` thành công cũng không chứng minh DB đã commit. Redis transaction `MULTI/EXEC` (nếu dùng) không phải một phần của local PostgreSQL ACID transaction.

### 2.1. Timeline thành công lý tưởng

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant W as Order Writer
    participant DB as PostgreSQL
    participant R as Redis
    participant Q as Order Reader

    C->>W: PATCH O = PAID
    W->>DB: BEGIN; UPDATE O=PAID
    Note over DB: Chưa COMMIT
    W->>DB: COMMIT
    DB-->>W: COMMIT OK
    W->>R: DEL orders:status:O
    R-->>W: OK
    W-->>C: 200
    C->>Q: GET O
    Q->>R: GET orders:status:O
    R-->>Q: miss
    Q->>DB: SELECT status
    DB-->>Q: PAID
    Q->>R: SET O=PAID with TTL
    Q-->>C: PAID
~~~

Đây là đường đi **tuần tự, không lỗi**. Nó không bảo đảm không có request đồng thời ở giữa COMMIT và DEL hoặc reader đã bắt đầu trước khi writer commit.

### 2.2. Bốn mức kỳ vọng consistency

- **Eventual consistency:** cho phép một khoảng stale, cuối cùng cache hội tụ.
- **Read-your-writes:** client vừa cập nhật có thể quan sát thay đổi của chính mình theo policy (ví dụ dùng response, bypass cache hoặc version check).
- **Monotonic reads:** client không nên nhìn thấy `PAID` rồi trở lại `PENDING` do cache khác version.
- **Strong/linearizable consistency:** một read sau write thành công phải nhìn giá trị mới theo thứ tự toàn cục. Cache-aside + TTL + invalidation thông thường **không đủ để cam kết**.

Dữ liệu tài chính, quyền truy cập hoặc hạn mức thường cần kiểm tra authoritative database/transaction hoặc cơ chế nhất quán đặc thù, không dùng giá trị cache có thể stale làm phán quyết duy nhất.

## 3. Các chiến lược cache thường gặp

| Chiến lược | Reader | Writer | Rủi ro |
| --- | --- | --- | --- |
| Cache-aside | Redis miss → DB SELECT → Redis SET | Ghi DB, xóa/update cache riêng | Stale fill và invalidation race |
| Invalidate-on-write | Miss quay lại DB | DB update rồi DEL key | Gap commit→DEL, DEL failure |
| Update-on-write | Hit trả value mới | DB update rồi SET value | Reordering writes, stale after rollback |
| Write-through | Cache layer tổ chức ghi DB | Một operation ở layer đó | Không mặc định atomic giữa DB và Redis |
| Write-behind | Có thể trả data từ cache trước DB | Flush DB bất đồng bộ | Durability, crash và ordering |
| TTL-only | Value sống tới expiry | Không chủ động invalidate | Staleness vượt business SLA |

Bài tập trung vào cache-aside và invalidate-on-write — hai mẫu phổ biến khi dùng Spring Cache/Redis.

### 3.1. Cache-aside read path

~~~mermaid
flowchart TD
    A[GET status O] --> B[Redis GET key]
    B --> C{Hit?}
    C -- yes --> D[Trả cached value]
    C -- no --> E[PostgreSQL SELECT]
    E --> F[Redis SET + TTL]
    F --> G[Trả DB value]
~~~

Khi test cache-aside, cần chứng minh **đúng backend Redis**, đúng key/serializer/TTL, đúng câu SELECT sau miss và giá trị trả qua API. Một mock `CacheManager` có thể chứng minh một số lời gọi, nhưng không kiểm chứng Redis network, expiration hoặc việc hai app instances chia sẻ cache.

### 3.2. Negative caching cũng gây lỗi

Nếu GET order chưa tồn tại rồi cache `NOT_FOUND`, một request CREATE order có thể commit DB nhưng không xóa negative cache. GET sau đó vẫn trả 404. Nếu ứng dụng cache kết quả không tìm thấy, path CREATE/RESTORE phải invalidate đúng key hoặc TTL/marker có contract rõ ràng.

## 4. Timeline sai: xóa cache trước commit

Giả sử Redis chứa `PENDING`:

~~~text
T1: Writer BEGIN; UPDATE order = PAID trong PostgreSQL.
T2: Writer DEL Redis key, cache miss.
T3: Reader độc lập GET Redis miss.
T4: Reader SELECT PostgreSQL → PENDING (writer chưa commit).
T5: Reader SET Redis = PENDING.
T6: Writer COMMIT PostgreSQL = PAID.
T7: Reader kế tiếp GET Redis → PENDING (stale).
~~~

**Root cause:** thời điểm cache miss mở ra trong khi database còn giữ bản cũ đã commit.

Không đặt `@CacheEvict(beforeInvocation = true)` trên service write và giả định nó giải quyết consistency. Lệnh eviction này diễn ra trước method invocation của cache advice, nên có thể mở chính race trên.

### 4.1. Nếu writer rollback?

~~~text
BEGIN → UPDATE PAID → DEL Redis → ROLLBACK
~~~

Database vẫn `PENDING`; xóa cache dư có thể chỉ làm tăng DB misses. Điều đó **không chứng minh** thứ tự delete-before-commit an toàn, vì vấn đề nghiêm trọng hơn xảy ra trong đường writer **commit thành công**.

## 5. Timeline tốt hơn nhưng chưa tuyệt đối: xóa sau commit

~~~text
T1: Writer UPDATE PostgreSQL = PAID.
T2: PostgreSQL COMMIT thành công.
T3: Writer DEL Redis key.
T4: Reader miss → SELECT DB PAID → SET Redis PAID.
~~~

Trong đường tuần tự, after-commit invalidation tránh để reader miss trước commit rồi fill lại old value do việc xóa quá sớm. Nhưng còn hai vấn đề:

1. Giữa **T2 và T3**, cache vẫn có thể trả `PENDING`.
2. Một reader đã đọc `PENDING` ở thời điểm trước T2 có thể bị chậm và `SET` lại `PENDING` sau T3.

### 5.1. Điều cần ghi rõ trong test plan

“Xóa cache sau commit” là một **quy tắc ordering của writer**. Nó không đồng nghĩa “mọi read sau commit đều mới” trong một hệ thống có đồng thời.

Nếu sản phẩm yêu cầu read-your-writes, cần định nghĩa response/route/version behavior tương ứng. Nếu chấp nhận eventual consistency, cần đo stale window, TTL và recovery policy.

## 6. Timeline sai khác: SET Redis bản mới trước commit

~~~text
T1: DB BEGIN/UPDATE PAID (chưa commit).
T2: Redis SET status=PAID.
T3: Client GET Redis → PAID.
T4: DB transaction rollback vì constraint/business exception.
T5: DB vẫn PENDING nhưng cache vẫn PAID.
~~~

Redis không rollback theo transaction PostgreSQL. Việc dùng Redis transaction `MULTI/EXEC` không biến Redis và PostgreSQL thành một giao dịch hai pha.

### 6.1. SET sau commit cũng có race thứ tự

~~~text
Writer A COMMIT PROCESSING, chuẩn bị SET PROCESSING.
Writer B COMMIT PAID, SET PAID thành công.
Writer A bị chậm, SET PROCESSING sau cùng.
DB = PAID, Redis = PROCESSING.
~~~

Nếu dùng update-on-write và có concurrent writers, cần version-aware compare-and-set/fence hoặc kiểm soát ordering khác. Invalidate thay SET thường đơn giản hơn nhưng vẫn cần xử lý stale repopulation.

## 7. Spring Cache annotations và giới hạn của thứ tự AOP

Spring Cache phổ biến có:

- `@Cacheable`: tìm cache trước, miss thì gọi method và cache kết quả.
- `@CachePut`: thực hiện method và cố cập nhật cache bằng kết quả.
- `@CacheEvict`: yêu cầu xóa key/entries.
- `@EnableCaching`: bật Spring cache interception khi cấu hình phù hợp.
- `CacheManager`: backend có thể là Redis hoặc chỉ memory.

Ví dụ reader:

~~~java
@Service
public class OrderStatusReader {

    private final JdbcTemplate jdbc;

    public OrderStatusReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "orderStatus",
               key = "#orderId.toString()")
    public String status(UUID orderId) {
        return jdbc.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class, orderId);
    }
}
~~~

Ví dụ writer:

~~~java
@Service
public class OrderStatusWriter {

    private final JdbcTemplate jdbc;

    public OrderStatusWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    @CacheEvict(cacheNames = "orderStatus",
                key = "#orderId.toString()")
    public void change(UUID orderId, String next) {
        int count = jdbc.update(
                "UPDATE orders SET status = ? WHERE id = ?",
                next, orderId);

        if (count != 1) {
            throw new OrderNotFoundException(orderId);
        }
    }
}
~~~

Các class trên minh họa application code cần imports Spring/Java và exception domain tương ứng. **Câu hỏi quan trọng:** cache advice nằm bên ngoài hay bên trong transaction advice?

### 7.1. Hai ordering khác nhau

~~~text
Case A:
  Cache advice outer
    Transaction advice inner:
      BEGIN → UPDATE → COMMIT
    Cache evict

Case B:
  Transaction advice outer:
    BEGIN
      Cache advice inner:
        UPDATE → Cache evict
    COMMIT
~~~

Nếu là Case B và backend xóa ngay, eviction xảy ra khi DB chưa commit. Không suy luận thứ tự chỉ từ việc hai annotation nằm gần nhau trên method. Advisor precedence, cache implementation và transaction-aware setting quyết định kết quả.

### 7.2. `@CachePut` có vấn đề tương tự

`@CachePut` thường lưu kết quả method; nếu cache operation xảy ra trước khi outer transaction commit, Redis có thể phát hành data không tồn tại khi transaction rollback. Một test chỉ assert return object mới không chứng minh cache update đã xảy ra sau commit.

### 7.3. Proxy self-invocation và test bỏ qua caching

~~~java
public String internalCall(UUID orderId) {
    return status(orderId); // cùng instance, có thể bỏ qua AOP proxy.
}

@Cacheable(cacheNames = "orderStatus",
           key = "#orderId.toString()")
public String status(UUID orderId) {
    // ...
}
~~~

Với Spring AOP proxy mode thông dụng, tự gọi method cùng bean qua `this` có thể không được cache advice/transaction advice xử lý. Muốn test annotation behavior, gọi bean **qua Spring-managed proxy** từ bên ngoài.

## 8. Transaction-aware CacheManager

Spring Data Redis cung cấp khả năng transaction-aware cache operations trong các API phiên bản tương thích. Ví dụ Spring Boot với RedisCacheManager:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheConfig {

    @Bean
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                    .entryTtl(Duration.ofMinutes(2))
                    .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .transactionAware()
                .build();
    }
}
~~~

**Ý nghĩa:** với các cache operations được hỗ trợ và transaction synchronization đang hoạt động, việc put/evict/clear có thể được defer tới after-commit thay vì chạm Redis ngay bên trong transaction.

Nhưng cần hiểu ranh giới:

- Nếu cache operation xảy ra khi **không có** Spring transaction synchronization, không thể trông chờ deferred eviction.
- Nếu lời gọi cache đã nằm sau transaction completion do AOP ordering, operation có thể thực hiện ngay tại thời điểm sau đó.
- Các API immediate như `putIfAbsent` hoặc `evictIfPresent` có semantics khác, không mặc định defer.
- Không phải một cơ chế XA/two-phase commit giữa PostgreSQL và Redis.
- Không giải quyết lỗi Redis timeout sau PostgreSQL commit.
- Không tự ngăn reader cũ repopulate cache sau eviction.

Có thể dùng `TransactionAwareCacheManagerProxy` trong những cấu hình phù hợp, nhưng không bọc chồng nhiều cơ chế transaction-aware thiếu kiểm soát. Test phải đo backend thật, không chỉ đọc Java configuration.

## 9. Explicit after-commit callback: thứ tự dễ quan sát

Khi cần biết rõ lúc nào cache bị xóa, sử dụng Spring `TransactionSynchronization` cùng `StringRedisTemplate` trực tiếp. Mẫu này là **một chiến lược riêng**, không đồng thời áp dụng `@CacheEvict`/RedisCacheManager cho cùng key.

Key convention:

~~~java
final class OrderCacheKeys {
    private OrderCacheKeys() {}

    static String status(UUID orderId) {
        return "orders:status:" + orderId;
    }
}
~~~

Writer:

~~~java
@Service
public class OrderCommandService {

    private final JdbcTemplate jdbc;
    private final StringRedisTemplate redis;

    public OrderCommandService(
            JdbcTemplate jdbc,
            StringRedisTemplate redis) {
        this.jdbc = jdbc;
        this.redis = redis;
    }

    @Transactional
    public void changeStatus(UUID orderId, String next) {
        int count = jdbc.update(
                "UPDATE orders SET status = ? WHERE id = ?",
                next, orderId);

        if (count != 1) {
            throw new OrderNotFoundException(orderId);
        }

        if (!TransactionSynchronizationManager
                .isSynchronizationActive()) {
            throw new IllegalStateException(
                    "Expected transaction synchronization");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        redis.delete(OrderCacheKeys.status(orderId));
                    }
                });
    }
}
~~~

Cần imports Spring transaction support, JDBC, Redis và `UUID`. Giả định method được gọi qua transaction proxy, application có transaction manager tương ứng và một transaction thực sự được dùng.

**Lợi ích:** trên đường commit thành công, Redis DEL được gọi trong `afterCommit`, không phải lúc method vừa gửi SQL. Khi transaction rollback, `afterCommit` không chạy.

**Giới hạn:** nếu Redis delete lỗi sau commit, DB không thể rollback ngược. Nếu process crash giữa commit và callback, invalidation có thể mất. Nếu service tham gia một outer transaction, callback chỉ chạy sau **outermost commit**; không mặc định ngay khi inner method trả về.

## 10. Transactional event sau commit

Một lựa chọn khác tách logic cache khỏi service:

~~~java
public record OrderStatusChanged(UUID orderId) {}
~~~

Trong transactional writer:

~~~java
@Transactional
public void changeStatus(UUID orderId, String nextStatus) {
    int count = jdbc.update(
            "UPDATE orders SET status=? WHERE id=?",
            nextStatus, orderId);

    if (count != 1) {
        throw new OrderNotFoundException(orderId);
    }

    publisher.publishEvent(new OrderStatusChanged(orderId));
}
~~~

Listener:

~~~java
@Component
public class CacheInvalidationListener {

    private final StringRedisTemplate redis;

    public CacheInvalidationListener(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(OrderStatusChanged event) {
        redis.delete(OrderCacheKeys.status(event.orderId()));
    }
}
~~~

Đây là các fragment minh họa, giả định `publisher` là `ApplicationEventPublisher` được inject trong writer và đã bổ sung imports.

Các điểm cần nhớ:

1. `@TransactionalEventListener` mặc định không xử lý event phát ra khi thiếu transaction phù hợp, trừ khi bật fallback execution.
2. Listener đồng bộ và listener `@Async` có timeline khác nhau. Nếu dùng async, test phải poll kết quả.
3. Callback AFTER_COMMIT vẫn là **side effect sau DB commit**; nếu Redis fail không làm DB rollback.
4. Transaction resources có thể vẫn gắn với thread trong callback; nếu listener cần **ghi DB mới**, phải dùng transaction propagation phù hợp (thường `REQUIRES_NEW`), không tự giả định write được commit trong transaction vừa kết thúc.
5. Event nội bộ Spring không có durability nếu JVM crash trước khi callback hoàn tất; nếu yêu cầu giao hàng bền vững, cân nhắc transactional outbox.

Không phối hợp event listener gọi RedisTemplate và một Spring Cache eviction khác trên cùng key rồi quy mọi kết quả test cho một mechanism duy nhất.

## 11. Ví dụ cache-aside reader nhất quán với writer sau commit

Schema PostgreSQL:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Reader dùng Redis string:

~~~java
@Service
public class OrderStatusQueryService {

    private static final Duration TTL = Duration.ofMinutes(2);

    private final JdbcTemplate jdbc;
    private final StringRedisTemplate redis;

    public OrderStatusQueryService(
            JdbcTemplate jdbc,
            StringRedisTemplate redis) {
        this.jdbc = jdbc;
        this.redis = redis;
    }

    public String status(UUID orderId) {
        String key = OrderCacheKeys.status(orderId);
        String cached = redis.opsForValue().get(key);

        if (cached != null) {
            return cached;
        }

        String fromDb = jdbc.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class, orderId);

        redis.opsForValue().set(key, fromDb, TTL);
        return fromDb;
    }
}
~~~

Đây là cache-aside **cố ý đơn giản** để có thể test timing. Code chưa có fallback khi Redis outage và chưa chống concurrent stale repopulation. Cũng chưa cache negative result; nếu query không tìm thấy row, Spring JDBC có thể ném `EmptyResultDataAccessException`, cần map sang domain 404 ở tầng phù hợp.

**Cảnh báo:** reader/writer này dùng `StringRedisTemplate` và key `orders:status:{id}`. Nó **không tương đương** với `@Cacheable(cacheNames="orderStatus")` sử dụng prefix/serializer mặc định của RedisCacheManager; không gộp hai implementation vào một app mà chưa thống nhất key contract.

## 12. Hạ tầng kiểm thử: PostgreSQL và Redis Testcontainers

Một integration test về timing cache phải dùng hai backend thực, không thay Redis bằng mock. Fragment Maven theo Spring Boot dependency management tương thích:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Đây không phải POM hoàn chỉnh. Cần migration Flyway/Liquibase hoặc schema initialization đúng ứng dụng; database PostgreSQL mới không tự có bảng `orders`. Versions/artifacts tùy Spring Boot/Testcontainers đang dùng.

### 12.1. Test class có cả hai containers

~~~java
@SpringBootTest
@Testcontainers
class OrderDbRedisIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(
                DockerImageName.parse("redis:7.4-alpine"))
                .withExposedPorts(6379);

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username",
                POSTGRES::getUsername);
        registry.add("spring.datasource.password",
                POSTGRES::getPassword);

        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
                () -> REDIS.getMappedPort(6379));
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redis;
    @Autowired OrderStatusQueryService reader;
    @Autowired OrderCommandService writer;

    UUID orderId;

    @BeforeEach
    void fixture() {
        orderId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO orders(id, status, version) VALUES (?, ?, ?)",
            orderId, "PENDING", 0L);

        redis.delete(OrderCacheKeys.status(orderId));
    }

    @AfterEach
    void cleanup() {
        redis.delete(OrderCacheKeys.status(orderId));
        jdbc.update("DELETE FROM orders WHERE id = ?", orderId);
    }
}
~~~

Cần imports từ JUnit, Spring Boot Test, Spring JDBC/Redis, Testcontainers, `DockerImageName`, `UUID` và Java. Ví dụ giả định service beans được component-scanned đúng, Redis/PostgreSQL thực ready và migration đã chạy. `GenericContainer` ở đây phục vụ Redis, không cần module Redis chuyên biệt.

### 12.2. Testcontainers lifecycle và Spring cache

Static JUnit `@Container` thường có lifecycle theo test class, còn Spring TestContext có thể cache `ApplicationContext` qua nhiều lớp. Nếu container dừng sau class A nhưng class B reuse context, datasource/Redis client có thể giữ port đã đóng. Trên suite lớn, dùng container lifecycle ít nhất bằng context lifetime, Spring-managed container khi thích hợp hoặc context riêng theo class. Không lấy `@DirtiesContext` làm biện pháp cleanup data mặc định.

## 13. Integration test: cache miss, commit và invalidation

Thêm các test methods vào `OrderDbRedisIT` đã có fixture:

~~~java
@Test
void cacheMissLoadsDbAndPopulatesRedis() {
    String key = OrderCacheKeys.status(orderId);

    assertThat(redis.opsForValue().get(key)).isNull();

    assertThat(reader.status(orderId)).isEqualTo("PENDING");
    assertThat(redis.opsForValue().get(key))
            .isEqualTo("PENDING");

    Long ttlSeconds = redis.getExpire(
            key, TimeUnit.SECONDS);
    assertThat(ttlSeconds).isPositive();
}
~~~

Phép test chứng minh cache miss đã đi qua PostgreSQL rồi điền Redis. Một assertion đọc lại cùng key chưa đủ chứng minh lần GET kế tiếp **không query DB**: nếu đó là requirement về performance, dùng SQL instrumentation/counter phù hợp.

### 13.1. Test writer commit và reader lấy value mới

~~~java
@Test
void committedUpdateInvalidatesCache() {
    String key = OrderCacheKeys.status(orderId);

    assertThat(reader.status(orderId)).isEqualTo("PENDING");
    assertThat(redis.opsForValue().get(key))
            .isEqualTo("PENDING");

    writer.changeStatus(orderId, "PAID");

    assertThat(jdbc.queryForObject(
            "SELECT status FROM orders WHERE id = ?",
            String.class, orderId))
        .isEqualTo("PAID");

    assertThat(redis.opsForValue().get(key)).isNull();

    assertThat(reader.status(orderId)).isEqualTo("PAID");
    assertThat(redis.opsForValue().get(key)).isEqualTo("PAID");
}
~~~

**Điều kiện:** writer method được gọi qua Spring proxy; callback `afterCommit` đồng bộ; test method **không** mang `@Transactional`. Nếu dùng outbox/async invalidation, Redis có thể vẫn có key ngay sau writer return: thay assertion tức thì bằng bounded polling theo contract.

### 13.2. Vì sao không thêm `@Transactional` trên test method?

Một test-managed transaction có thể bao cả service call, làm `@Transactional` của service tham gia transaction đó. Khi test method đang chạy, transaction chưa commit; `afterCommit` chưa chạy. JUnit còn có thể rollback cuối test, khiến callback không chạy. Kịch bản đó **không phản ánh** ranh giới commit của API/service production.

Với bài cần chứng minh database commit và Redis timing, tạo fixture đã commit, chạy service qua proxy ngoài transaction test và query Redis/database từ điểm quan sát độc lập.

## 14. Integration test rollback: DB không commit thì cache không phát hành state mới

Một failure scenario có ý nghĩa:

~~~text
Given:
  DB: order O=PENDING đã commit.
  Redis: orders:status:O=PENDING.
When:
  BEGIN; UPDATE DB=PAID.
  Đăng ký Redis DEL trong afterCommit.
  Ném exception khiến transaction rollback.
Then:
  PostgreSQL từ transaction khác vẫn PENDING.
  Redis vẫn PENDING (không có callback afterCommit).
  GET order trả PENDING.
~~~

Nếu logic của ứng dụng dùng `@CachePut` để cập nhật Redis `PAID` trước commit, negative test này phải phát hiện cache đang sai sau DB rollback.

### 14.1. Test trực tiếp transaction synchronization

Để tách bạch Spring transaction mechanism với service domain, có thể dùng `TransactionTemplate`:

~~~java
@Autowired TransactionTemplate transactions;

@Test
void rollbackDoesNotFireAfterCommitEviction() {
    String key = OrderCacheKeys.status(orderId);
    assertThat(reader.status(orderId)).isEqualTo("PENDING");

    assertThatThrownBy(() ->
            transactions.executeWithoutResult(status -> {
                jdbc.update(
                    "UPDATE orders SET status=? WHERE id=?",
                    "PAID", orderId);

                TransactionSynchronizationManager
                    .registerSynchronization(
                        new TransactionSynchronization() {
                            @Override
                            public void afterCommit() {
                                redis.delete(key);
                            }
                        });

                throw new IllegalStateException("force rollback");
            }))
        .isInstanceOf(IllegalStateException.class);

    assertThat(jdbc.queryForObject(
            "SELECT status FROM orders WHERE id=?",
            String.class, orderId))
        .isEqualTo("PENDING");

    assertThat(redis.opsForValue().get(key))
            .isEqualTo("PENDING");
}
~~~

Ví dụ là method bổ sung vào test class có `JdbcTemplate`, `StringRedisTemplate`, `TransactionTemplate` và imports phù hợp. Nó xác minh **Spring transaction synchronization**, chứ chưa tự chứng minh mọi exception path của production `OrderCommandService` đúng. Muốn kiểm tra service thật, gây failure có chủ đích ở bước nghiệp vụ phụ thuộc DB, để service rollback xong rồi quan sát từ transaction độc lập.

### 14.2. Trường hợp Redis bị xóa trong rollback

Một implementation xóa cache sớm rồi rollback có thể vẫn trả dữ liệu cuối đúng nếu reader lấy DB `PENDING`, nhưng sẽ sinh DB miss không cần thiết. Test rollback một mình không phát hiện race delete-before-commit trên đường transaction **thành công**; phải có concurrency test riêng.

## 15. Kiểm tra database visibility trước và sau COMMIT

Trong PostgreSQL `READ COMMITTED`, writer đã cập nhật row trong transaction có thể tự SELECT và thấy `PAID`; một transaction **độc lập** thường vẫn thấy bản `PENDING` đã commit cho tới khi writer commit.

~~~text
Writer transaction W:
  BEGIN
  UPDATE O=PAID
  SELECT O -> PAID (trong W)
  [pause trước COMMIT]

Reader connection R:
  SELECT O -> PENDING
  Redis GET -> PENDING

Writer W:
  COMMIT
  afterCommit DEL cache key

Reader R mới:
  Redis miss -> DB SELECT PAID
~~~

Điều kiện kiểm thử: hai connection/transaction khác nhau. Trong isolation `REPEATABLE READ`, snapshot có thể giữ cách nhìn cũ lâu hơn; đừng áp dụng kỳ vọng `READ COMMITTED` cho mọi isolation level.

### 15.1. Dùng barrier thay vì `Thread.sleep`

Cách kiểm soát interleaving trong JUnit:

~~~java
CountDownLatch updatedButUncommitted = new CountDownLatch(1);
CountDownLatch allowCommit = new CountDownLatch(1);

Future<?> writing = executor.submit(() ->
    transactionTemplate.executeWithoutResult(tx -> {
        jdbc.update(
            "UPDATE orders SET status='PAID' WHERE id=?",
            orderId);

        updatedButUncommitted.countDown();

        awaitLatchOrFail(allowCommit, Duration.ofSeconds(5));
        registerAfterCommitDelete(orderId);
    }));

assertThat(updatedButUncommitted.await(
        5, TimeUnit.SECONDS)).isTrue();

String visibleToSeparateConnection = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id=?",
        String.class, orderId);

assertThat(visibleToSeparateConnection).isEqualTo("PENDING");

allowCommit.countDown();
writing.get(5, TimeUnit.SECONDS);
~~~

**Đây là skeleton thử nghiệm có kiểm soát**, không phải lớp Java chạy độc lập: `executor`/`transactionTemplate`, `awaitLatchOrFail`, `registerAfterCommitDelete` và imports cần được bổ sung. Trong implementation thật, dùng `try/finally` để luôn release latch và shutdown executor ngay cả khi assertion fail; nếu không CI có thể treo. Handle `InterruptedException` bằng cách restore interrupt flag trước khi báo lỗi.

Một phép đọc Redis `PENDING` trong thời điểm writer chưa commit chỉ chứng minh cache vẫn old value; để xác minh **database isolation**, phải query trực tiếp DB từ transaction/connection độc lập.

## 16. Race sau commit: reader cũ điền lại cache cũ

Đây là race quan trọng nhất mà một bộ test tuần tự thường bỏ sót:

~~~mermaid
sequenceDiagram
    participant R1 as Reader 1
    participant RED as Redis
    participant PG as PostgreSQL
    participant W as Writer
    participant R2 as Reader 2

    R1->>RED: GET key (miss)
    R1->>PG: SELECT O
    PG-->>R1: PENDING
    Note over R1: Chờ trước khi Redis SET
    W->>PG: UPDATE O=PAID + COMMIT
    W->>RED: DEL key
    RED-->>W: OK
    R1->>RED: SET key=PENDING
    R2->>RED: GET key
    RED-->>R2: PENDING (stale)
~~~

Mặc dù **writer thực sự invalidate sau commit**, reader 1 đã lấy giá trị cũ trước commit và ghi lại cache sau delete. Không thể chứng minh hệ thống race-free bằng test:

~~~java
reader.status(id);         // warm
writer.changeStatus(id, "PAID");
assertThat(reader.status(id)).isEqualTo("PAID");
~~~

vì không có reader đang giữ old result tại thời điểm commit.

### 16.1. Test deterministic với điểm dừng sau DB read

Tách một hook nhỏ để test điều phối:

~~~java
interface CacheFillProbe {
    void afterDatabaseRead(UUID orderId, String value);
}

@Component
class NoOpCacheFillProbe implements CacheFillProbe {
    @Override
    public void afterDatabaseRead(UUID id, String value) {
        // Default production no-op.
    }
}
~~~

Reader có thể gọi:

~~~java
String fromDb = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id=?",
        String.class, orderId);

fillProbe.afterDatabaseRead(orderId, fromDb);
redis.opsForValue().set(key, fromDb, TTL);
~~~

Test setup thay `CacheFillProbe` bằng một implementation dùng latches theo **orderId của test**, chặn R1 khi `fromDb=PENDING`. Trong lúc R1 bị chặn, writer cập nhật/commit PAID và DEL. Sau đó thả R1 để nó SET PENDING. Cuối cùng query Redis trực tiếp để chứng minh stale repopulation.

Đây là một **negative demonstration** nếu reader vẫn là cache-aside đơn giản. Sau khi áp dụng version/generation fence, có thể chuyển test thành positive regression test: R1 không được làm các reads sau đó lùi về `PENDING`.

### 16.2. Cẩn thận khi đặt probe vào production code

Probe là abstraction dành riêng cho instrumentation, không nên khiến business logic phụ thuộc vào test runtime. Nếu có thể tái hiện race bằng data access wrapper/SQL interceptors hoặc fault proxy, không cần đưa test hooks vào domain. Nếu dùng hook, mặc định production phải no-op và được đặt ở infrastructure layer.

## 17. Version hoặc generation fencing để ngăn cache lùi

### 17.1. TTL là biện pháp giới hạn thực dụng, không tạo atomicity

TTL 60 giây có thể giảm thời gian một entry stale sống, nhưng không bảo đảm staleness tối đa 60 giây nếu hệ thống liên tục nạp lại old data và reset TTL. Với nghiệp vụ yêu cầu strict consistency, cần hơn TTL.

### 17.2. Cache key có generation/epoch

Ví dụ:

~~~text
orders:epoch:O = 7
orders:status:O:7 = PENDING
~~~

Sau khi writer commit PAID, tăng epoch:

~~~text
orders:epoch:O = 8
~~~

Reader mới hỏi epoch 8 trước khi tra `orders:status:O:8`. R1 cũ có thể ghi lại `orders:status:O:7=PENDING`, nhưng một reader sử dụng epoch mới **không chọn key 7** nữa.

Giới hạn quan trọng:

- Gap COMMIT→epoch bump vẫn tồn tại.
- Nếu Redis epoch bump thất bại sau DB commit, state có thể stale.
- Nếu epoch mất do Redis restart/eviction, cần cách khôi phục không lùi.
- Mỗi read thêm một bước lấy epoch (hoặc một cơ chế nhận biết version đáng tin).
- Multi-tenant/key namespace phải áp dụng nhất quán.
- Nếu reader đọc epoch rồi dùng version cũ trong lúc writer bump, cần xác định consistency semantics; read monotonic/strict có thể đòi kiểm tra epoch lại.

Generation giảm race stale repopulation, **không tự bảo đảm linearizability**.

### 17.3. Database version làm fence

Nếu bảng có `version BIGINT`, cập nhật:

~~~sql
UPDATE orders
SET status = :nextStatus,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion
RETURNING version;
~~~

Phía cache chứa `{status, version}` và dùng atomic compare-and-set/version check tại Redis để từ chối ghi version thấp hơn version đã biết. Thao tác `GET` rồi `SET` bằng hai commands **không nguyên tử**; cần Lua script hoặc primitive phù hợp nếu các writers đồng thời.

**Lưu ý:** cache có version 3 không tự biết DB đã lên version 4, nếu chưa nhận thông báo hoặc chưa kiểm tra authoritative source. Version fence giúp ngăn stale overwrite theo những versions đã được ghi nhận, không thay thế hoàn toàn cơ chế invalidation.

### 17.4. Delayed double delete không phải chứng minh race-free

Một số thiết kế xóa cache trước update, commit, rồi xóa lần hai sau khoảng delay. Phương pháp này có thể giảm xác suất stale refill ở một số workload nhưng vẫn có scheduling/window failure và delayed task có thể mất. Khi triển khai, test với concurrency thực, TTL/repair và SLA rõ; không tuyên bố nó tự bảo đảm strong consistency.

## 18. Redis lỗi sau DB COMMIT: partial success

Timeline:

~~~text
Writer BEGIN → UPDATE PAID → PostgreSQL COMMIT OK
Redis DEL key → timeout / connection refused
API service → có thể ném exception
PostgreSQL = PAID
Redis có thể vẫn PENDING
~~~

Nếu `afterCommit` callback ném exception, client có thể thấy một lỗi dù PostgreSQL đã commit. Client retry một `PATCH` hoặc `POST` phải có idempotency/correlation/version policy phù hợp. Không thể rollback local PostgreSQL commit chỉ vì Redis invalidation thất bại.

### 18.1. Các policy khả dĩ

| Policy | Khi DEL Redis thất bại | Cần test |
| --- | --- | --- |
| Fail API | HTTP báo lỗi, DB có thể đã đổi | Idempotency/retry/partial-success |
| Degraded success | API báo thành công, cache hỏng tạm | TTL/repair/monitoring rõ |
| Durable invalidation queue/outbox | DB ghi intent, worker retry delete | Eventual delivery, duplicates, crash |
| Strict read bypass | Một số operations đọc DB trực tiếp | Latency, consistency và fallback |

Policy đúng phụ thuộc nghiệp vụ: trạng thái gợi ý hàng hóa khác giới hạn tín dụng hoặc entitlement bảo mật.

### 18.2. Fault injection trên Redis thật

Kịch bản:

~~~text
Given:
  DB O=PENDING; Redis key=PENDING.
  Fault proxy chặn Redis DEL hoặc làm Redis mất kết nối.
When:
  Writer update O=PAID, DB commit thành công.
Then:
  PostgreSQL query từ connection độc lập = PAID.
  API/service trả kết quả theo partial-success policy.
  Có metric/log correlation cho invalidation failure.
  Khi Redis phục hồi, TTL/outbox/repair giúp reader hội tụ về PAID.
Finally:
  Restore network và cleanup fixture.
~~~

Có thể dùng Toxiproxy + Redis Testcontainers để test network timeout; mock `StringRedisTemplate.delete` chỉ xác minh exception handling, không kiểm tra network/reconnect. Khi thử fault injection, đừng dừng container đang được Spring context chia sẻ với test khác mà không có ownership rõ.

### 18.3. Không retry vô hạn trong afterCommit callback

Một synchronous Redis call treo lâu sau COMMIT có thể giữ thread đang xử lý request, dù transaction database đã kết thúc. Đặt timeout/circuit breaker có chủ đích. Nếu cần retry qua process crash, callback trong memory không đủ: cần durable work queue hoặc outbox.

## 19. Transactional outbox cho invalidation bền vững

Thay vì chỉ đăng ký callback trong JVM, ghi một **ý định invalidation** vào PostgreSQL transaction cùng bản ghi nghiệp vụ:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = :orderId;

INSERT INTO cache_invalidation_outbox(
    event_id, aggregate_id, cache_key, created_at
) VALUES (
    :eventId, :orderId, :cacheKey, NOW()
);

COMMIT;
~~~

Processor riêng đọc committed outbox rows, gửi `DEL key` đến Redis, rồi đánh dấu event processed hoặc ACK theo cơ chế bền vững. Nếu worker crash, event chưa ACK có thể được retry.

~~~mermaid
sequenceDiagram
    participant S as Order Service
    participant DB as PostgreSQL
    participant P as Outbox Processor
    participant R as Redis
    participant Q as Reader

    S->>DB: UPDATE order + INSERT invalidate event
    DB-->>S: COMMIT OK
    P->>DB: Poll outbox
    DB-->>P: event id=E key=K
    P->>R: DEL K
    R-->>P: success
    P->>DB: Mark E processed
    Q->>R: GET K (miss)
    Q->>DB: SELECT PAID
~~~

**Điều outbox cải thiện:** intent invalidation không bị mất chỉ vì JVM chết giữa DB commit và callback, với điều kiện DB commit outbox cùng business change. Nhưng đây vẫn là **eventual consistency**: giữa commit và consumer xử lý, Redis có thể stale.

### 19.1. Idempotency và out-of-order

Redis `DEL` trên key đã mất thường có thể chạy lại an toàn. Tuy nhiên:

- Event invalidation cũ có thể DEL cache của version mới → miss thừa.
- Nếu event carry `SET status=old`, arrival out-of-order có thể ghi lùi state.
- Trước khi đánh dấu processed, phải xác minh Redis operation thực sự hoàn tất theo policy.
- Nếu worker crash sau DEL nhưng trước ACK, event có thể lặp; phải chấp nhận điều đó.
- Outbox backlog/latency cần có metrics và alert.

### 19.2. Kafka invalidation không tự bảo đảm DB atomicity

~~~java
repository.save(order);
kafkaTemplate.send("cache-invalidate", event);
~~~

Hai lệnh trên không cùng một PostgreSQL transaction chỉ vì `@Transactional` ở service. Nếu DB commit rồi process crash trước Kafka send, event có thể mất. Nếu Kafka publish trước commit, consumer có thể invalidate quá sớm. Transactional outbox/CDC là một cách nối hai hệ thống có khả năng retry bền vững.

Nếu dùng Kafka listener để invalidate Redis, test phải chờ **consumer xử lý và Redis state**, không chỉ producer acknowledgment.

## 20. Kiểm thử HTTP API: status 200 chưa nói cache đã mới

Giả sử:

- `GET /api/orders/{id}/status` gọi `OrderStatusQueryService.status`.
- `PATCH /api/orders/{id}/status` gọi `OrderCommandService.changeStatus`.
- Database PostgreSQL và Redis đều là Testcontainers thật.
- API có status/validation/security contract riêng của ứng dụng.

Một kịch bản:

~~~text
Given:
  Tạo O=PENDING đã commit; Redis chưa có key.
When:
  GET O -> 200 PENDING; warm Redis.
  PATCH O=PAID -> HTTP outcome theo policy.
Then:
  Query PostgreSQL độc lập -> PAID.
  Với sync afterCommit: Redis key đã bị xóa khi PATCH hoàn tất.
  GET O lần sau -> PAID, cache được điền lại.
  Với async invalidation: hội tụ về PAID trong deadline.
~~~

### 20.1. MockMvc hoặc server thật?

`@SpringBootTest` + `@AutoConfigureMockMvc` kiểm tra Spring MVC/controller/service với DB/Redis thật **không cần mở HTTP socket**. Nếu cần socket/container/TLS/forwarded headers hoặc threads riêng theo network boundary, dùng:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderStatusHttpSocketIT {
    // @LocalServerPort + HTTP client thực.
}
~~~

`@WebMvcTest` với mocked service/cache chỉ kiểm tra Web/MVC slice; không được coi đó là chứng minh PostgreSQL–Redis consistency thật. Với WebFlux dùng `WebTestClient` và reactive clients phù hợp, không bê nguyên MockMvc/JDBC assumptions sang reactive transaction.

### 20.2. API trả response mới nhưng GET vẫn có thể stale

`PATCH` có thể trả DTO `PAID` được xây từ updated entity trong memory, trong khi `GET` đọc Redis `PENDING`. Test cả hai endpoints theo thứ tự, không chỉ assert response của write operation.

## 21. Hai application instances và cache dùng chung

Một production deployment có nhiều pods. Nếu mỗi pod dùng local in-memory `ConcurrentMapCacheManager`:

~~~text
Pod A: cache O=PENDING.
Pod B: UPDATE DB=PAID; clear local cache của B.
Pod A: cache vẫn PENDING.
~~~

Một Spring Boot test trong một JVM dùng một cache manager sẽ không phát hiện lỗi này.

Test deployment có thể:

1. Khởi động PostgreSQL và Redis Testcontainers.
2. Khởi động hai app instances kết nối cùng hai services.
3. Warm cache từ instance A.
4. Update order qua instance B.
5. GET từ A để xác minh policy consistency.
6. Probe Redis key/backend và query database theo ID.
7. Teardown instances có kiểm soát.

Nếu hệ thống có **near-cache local** trên mỗi node và Redis Pub/Sub để invalidate near-cache, Redis DEL một mình không đảm bảo node A đã xóa local entry. Test readiness/subscription/reconnect; Redis Pub/Sub thường không lưu message bền vững cho subscriber offline, nên cần TTL/version/outbox/repair theo SLA.

## 22. TTL, cache serialization và key namespace

### 22.1. TTL phải được quan sát từ Redis backend

~~~java
String key = OrderCacheKeys.status(orderId);
redis.opsForValue().set(
        key, "PENDING", Duration.ofSeconds(60));

Long ttl = redis.getExpire(key, TimeUnit.SECONDS);

assertThat(ttl).isGreaterThan(0);
assertThat(ttl).isLessThanOrEqualTo(60);
~~~

Không đòi TTL bằng đúng `60` sau khi thời gian đã trôi. Không cần đợi 60 giây chỉ để test expiry: dùng TTL nhỏ trong test riêng nếu expiry contract thực sự cần được bảo vệ.

TTL không chứng minh dữ liệu được invalidate khi DB thay đổi. Với cache fill lặp lại, TTL có thể liên tục bắt đầu lại từ các stale reads.

### 22.2. Spring Cache key khác RedisTemplate key

Ví dụ:

~~~java
@Cacheable(cacheNames = "orderStatus",
           key = "#id.toString()")
public String status(UUID id) { ... }
~~~

RedisCacheManager có thể tạo key với cache prefix như `orderStatus::<id>` theo configuration. Trong khi đó `StringRedisTemplate.delete("orders:status:"+id)` sẽ xóa một key **khác**.

Một test chỉ verify method `delete` được gọi sẽ pass, dù key thật do `@Cacheable` lưu không hề bị xóa. Cần test trực tiếp key/GET/TTL trong Redis, thống nhất key generation và serializer hoặc gọi `CacheManager.getCache(...).evict(...)` đúng abstraction.

### 22.3. Serializer trong rolling deployment

`StringRedisTemplate` dùng string serialization; Spring RedisCacheManager có thể sử dụng JDK serialization hoặc custom JSON. Nếu release B đổi DTO shape, release A có thể không deserialize được value B tạo, ngay cả khi database schema không đổi.

Cần kiểm tra:

- A đọc được cached value B ghi không?
- B đọc value A ghi được không?
- Có cần cache namespace version như `orders:status:v2:{id}`?
- Có tenant/env prefix tránh cross-tenant leak?
- TTL/expiry hoặc invalidate trước rollout hỗ trợ rollback không?
- Null caching/negative caching có thay đổi không?

**Cache serialization compatibility** là một ranh giới triển khai riêng, có thể cần ma trận phiên bản giống schema migration.

## 23. Cache stampede và concurrency

Sau `DEL` của key phổ biến:

~~~text
100 concurrent GET → Redis miss
100 PostgreSQL SELECT cùng order
100 Redis SET cùng key
DB pool/latency tăng mạnh
~~~

Các biện pháp có thể cân nhắc:

- Single-flight theo key trong một JVM.
- Coalescing giữa các instances hoặc distributed lock có TTL/fencing.
- Stale-while-revalidate nếu contract cho phép stale.
- TTL jitter, proactive refresh và rate limiting.
- DB capacity/headroom và metrics.

`@Cacheable(sync=true)` có thể coalesce loading theo cache implementation hỗ trợ, nhưng không tự bảo đảm single-flight **giữa nhiều JVM**. Phải test trên chính backend/deployment topology nếu đây là requirement.

Một Redis lock chỉ có lease timeout, không có fencing, cũng chưa đủ cho mọi case: worker giữ lock bị pause lâu, lease hết hạn, worker mới lấy lock, worker cũ hồi phục và ghi stale value. Khi quyết định phải dùng lock, test lease expiration và monotonic version rõ ràng.

## 24. Fixture, transaction và cleanup trong test suite

### 24.1. Key riêng cho từng scenario

~~~java
UUID orderId = UUID.randomUUID();
String key = OrderCacheKeys.status(orderId);
~~~

Trong multi-tenant system, thêm tenant ID lấy từ nguồn tin cậy vào key. Query PostgreSQL theo `orderId`, không assert toàn bảng có đúng một order nếu suite chia sẻ DB.

### 24.2. Chỉ xóa dữ liệu mình sở hữu

Đúng:

~~~java
redis.delete(OrderCacheKeys.status(orderId));
jdbc.update("DELETE FROM orders WHERE id=?", orderId);
~~~

Tránh:

~~~text
FLUSHALL
FLUSHDB
TRUNCATE orders
KEYS orders:* rồi xóa tất cả
~~~

Các thao tác đó phá test khác khi chạy song song; `KEYS` trên Redis lớn còn là thao tác nặng. Nếu scenario cần Redis/database trống hoàn toàn, cấp container/schema riêng và kiểm soát ownership.

### 24.3. Đừng cleanup khi async worker còn dùng fixture

Với outbox/Kafka invalidation, đợi consumer hoàn tất hoặc cô lập ID/resource trước cleanup. Nếu xóa order quá sớm, consumer có thể fail vì không thấy row, tạo log nhiễu hoặc retry vô hạn. Trong Testcontainers disposable DB, có thể dùng fixture theo transaction nhưng phải hiểu thread/process nào thực hiện writes.

### 24.4. Redis không rollback theo test-managed @Transactional

Một JUnit test `@Transactional` có thể rollback các SQL writes mà test tham gia, trong khi Redis SET/DEL thực hiện trước đó vẫn tồn tại. Vì vậy, cả với tests dùng rollback fixture, Redis cleanup vẫn phải có scope riêng.

## 25. Bảng tình huống và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| DB PAID, Redis PENDING | DEL miss/failed, stale refill | Key thực, commit time, Redis logs |
| DB PENDING, Redis PAID | SET trước commit rồi rollback | Transaction timing và cache PUT |
| Writer thành công nhưng GET stale trong vài ms | Khoảng commit→DEL | Consistency SLA, callback timing |
| Cache evict xảy ra trong transaction | Advisor ordering | Transaction-aware config, AOP/proxy test |
| `@CacheEvict` không chạy | Self-invocation | Gọi bean qua Spring proxy |
| Key bị DEL nhưng reader vẫn lấy cũ | Sai key/serializer hoặc stale repopulation | Probe direct Redis và latches |
| Redis outage khiến HTTP 500 dù DB commit | Callback lỗi sau commit | Partial success/idempotency policy |
| Test pass mà không cần Redis Docker | In-memory cache manager | Inspect CacheManager và backend key |
| GET nhanh quá do cache local | Redis không nằm trong đường thực | Multi-instance test |
| Nhiều DB queries sau một delete | Stampede | Query count/concurrency metrics |
| Redis key stale sau consumer restart | Lost invalidation/pub-sub message | Durable outbox, TTL/version |
| Test chỉ fail khi chạy toàn suite | Shared keys, context cache, container stop | IDs riêng, lifecycle, isolate contexts |
| Redis TTL sai | Key overwrite/manager config | TTL từ Redis, serializer config |
| Test treo ở cache update | Retry vô hạn hoặc blocked connection | Timeouts, thread dumps, Redis health |
| 404 sau khi tạo order | Negative cache chưa invalidate | Test CREATE→GET |
| Release cũ không đọc cache mới | Cached DTO schema khác | Cache version compatibility matrix |

Khi log ghi “cache invalidated”, cần phân biệt **đã cố gọi DEL**, **Redis nhận lệnh**, **đúng key đã mất** và **không bị reader chậm ghi lại sau đó**. Một log chỉ chứng minh bước đầu.

## 26. CI readiness và đo lường

### 26.1. Readiness thật

Với PostgreSQL: container process start chưa đủ; database phải nhận connection và migrations hoàn tất. Với Redis: container đã start chưa đủ nếu port/connection/credentials chưa ready. Với Kafka/outbox: consumer phải subscribe/assigned hoặc worker processing sẵn sàng trước khi kịch bản phụ thuộc nó.

Dùng Testcontainers wait strategies và readiness probes phù hợp. Không dùng `Thread.sleep(5000)` như một lời giải tổng quát.

### 26.2. Metrics cần thiết

- Cache hit/miss và load latency.
- Cache GET/SET/DEL latency/error rate.
- Tỷ lệ Redis DEL trả 0 khi key dự kiến tồn tại.
- Thời gian từ PostgreSQL COMMIT tới invalidation thành công.
- Tỷ lệ drift giữa cached state và authoritative DB trong sampling.
- Outbox backlog age, duplicate/retry counts.
- PostgreSQL transaction duration, lock wait, query rate.
- Trace/correlation ID theo request/order/event.
- Redis memory eviction, connection pool và timeout rate.

Không log credentials, token hoặc thông tin nhạy cảm chỉ để debug CI. Có thể log orderId synthetic của test và cache namespace an toàn.

### 26.3. Test discovery và reports

Nếu Maven dùng Surefire/Failsafe, tên `*IT` phải khớp plugin execution. CI phải phát hiện trường hợp 0 integration tests được chạy mà build vẫn báo thành công. Lưu JUnit report, Testcontainers logs, Redis/PG logs và bounded trace ở failure. Đừng tối ưu tốc độ bằng cách mock mất PostgreSQL/Redis trong chính bài test timing giữa chúng.

### 26.4. Timeout ở nhiều tầng

| Tầng | Deadline cần cân nhắc |
| --- | --- |
| Testcontainers startup | Wait/startup timeout |
| PostgreSQL transaction | DB statement/lock timeout |
| Redis client | Connect/command timeout |
| afterCommit callback | Bounded Redis operation |
| Kafka/outbox consumer | Poll/processing deadline |
| JUnit concurrency test | Latch/future timeout + finally cleanup |
| Eventual assertion | Bounded polling theo business state |
| CI job | Job timeout + failure artifacts |

Một test không bao giờ kết thúc không thể được xem là ổn định; đặt deadline đủ ngắn để báo lỗi hữu ích, đủ phù hợp với tải CI và cleanup.

## 27. Bộ integration tests nên có

| Test | Database ban đầu | Cache ban đầu | Hành động | Kết quả cần chứng minh |
| --- | --- | --- | --- | --- |
| Cache miss | PENDING | Không có | GET | SELECT DB và SET PENDING có TTL |
| Cache hit | PENDING | PENDING | GET | Trả PENDING từ cache theo policy |
| Commit+evict | PENDING | PENDING | UPDATE→PAID | DB PAID, cache miss, GET PAID |
| Rollback | PENDING | PENDING | UPDATE rồi rollback | DB PENDING, cache không phát hành PAID |
| Delete-before-commit | PENDING | PENDING | DEL sớm, reader miss | Tái hiện rủi ro stale refill |
| Fill-after-delete | PENDING | Miss | R1 SELECT old, W commit+DEL, R1 SET | Bắt lỗi stale repopulation |
| Redis timeout | PENDING | PENDING | DB COMMIT, DEL fail | Policy lỗi/repair đúng |
| Concurrent writes | PENDING v1 | v1 | Writer v2/v3 out-of-order | Không downgrade cache nếu contract đòi |
| Negative cache | Không có row | NOT_FOUND | CREATE | GET không 404 giả |
| Multi-instance | PENDING | PENDING | B writes, A reads | A thấy trạng thái theo SLA |
| Async invalidation | PENDING | PENDING | Outbox/Kafka event | Eventual PAID trong deadline |
| Lifecycle | Containers running | Warm cache | Class/context reuse | Không stale connection sau class stop |

Không cần mọi test dùng API + Kafka + PostgreSQL + Redis. Chọn seam cần bảo vệ: DB/cache test, HTTP/cache test, concurrency race test và outbox/consumer test riêng, với một số full-flow smoke tests theo rủi ro.

## 28. Bài tập thực hành

### Bài 1 — Vẽ race khi DEL quá sớm

Một service:

~~~java
@Transactional
public void pay(UUID id) {
    redis.delete(OrderCacheKeys.status(id));
    jdbc.update(
        "UPDATE orders SET status='PAID' WHERE id=?",
        id);
}
~~~

**Yêu cầu:** mô tả interleaving có reader đồng thời làm Redis cuối cùng vẫn chứa `PENDING` sau commit.

**Gợi ý:** reader miss sau DEL và trước commit, đọc DB cũ rồi SET Redis cũ, writer commit PAID.

### Bài 2 — Cache PUT trước khi rollback

Service SET Redis `PAID` trong transaction, nhưng PostgreSQL gặp constraint violation và rollback.

**Câu hỏi:** DB và Redis có thể ở trạng thái nào? Test âm cần quan sát gì?

**Gợi ý:** DB PENDING, Redis PAID. Assert từ hai backend độc lập và thay đổi timing.

### Bài 3 — Hai annotations cùng method

~~~java
@Transactional
@CacheEvict(cacheNames="orderStatus",
            key="#id.toString()")
public void change(UUID id, String state) { ... }
~~~

**Câu hỏi:** vì sao không thể nói “annotation dưới chạy sau COMMIT”? Nên test thế nào?

**Gợi ý:** AOP advice order, transaction-aware CacheManager, self-invocation và Redis backend thật.

### Bài 4 — @Transactional trên JUnit test

Một test `@Transactional` gọi writer, sau đó assert Redis key bị xóa trước khi test kết thúc.

**Câu hỏi:** vì sao `afterCommit` có thể chưa chạy?

**Gợi ý:** writer tham gia test-managed transaction; commit chưa diễn ra và cuối test có thể rollback.

### Bài 5 — Reader cũ ghi lại giá trị stale

R1 miss, đọc PENDING; writer COMMIT PAID rồi DEL; R1 mới SET PENDING.

**Yêu cầu:** viết thiết kế test deterministic với hai latches.

**Gợi ý:** chặn tại hook sau SELECT trước SET; cho writer commit+invalidate; thả R1 và probe Redis trực tiếp.

### Bài 6 — Redis delete lỗi sau DB commit

User thấy HTTP 500 sau PATCH, nhưng PostgreSQL đã PAID.

**Câu hỏi:** retry có nguy cơ gì? Hai chính sách khắc phục?

**Gợi ý:** idempotency/version controls; degrade/fallback + TTL hoặc durable invalidation outbox.

### Bài 7 — Cache keys không trùng

Spring Cache lưu `orderStatus::<id>`, writer xóa `orders:status:<id>`.

**Câu hỏi:** mock verify delete có phát hiện lỗi không?

**Gợi ý:** không; cần query Redis đúng key, thống nhất CacheManager/RedisTemplate convention.

### Bài 8 — Read-your-writes

Client cập nhật status và ngay lập tức GET, yêu cầu luôn thấy status mới, trong khi clients khác có thể chấp nhận eventual consistency.

**Yêu cầu:** đề xuất API/cache policy.

**Gợi ý:** PATCH response trả state committed, client bypass cache theo token/version hoặc route authoritative read; đừng hứa toàn hệ thống strong consistency chỉ nhờ một DEL.

### Bài 9 — Invalidation qua Kafka

DB commit rồi service crash trước khi gửi Kafka invalidation event.

**Câu hỏi:** điều gì xảy ra và giải pháp nào tăng durability?

**Gợi ý:** lost invalidation; transactional outbox ghi intent trong DB transaction, worker retry và idempotent DEL.

### Bài 10 — Song song và cleanup

Hai tests dùng cùng key cố định và một test gọi `FLUSHDB` trong `@AfterEach`.

**Câu hỏi:** test có thể pass giả/fail ngẫu nhiên thế nào?

**Gợi ý:** fixture UUID riêng, tenant namespace, cleanup theo key, không dùng Redis global flush khi share.

### Bài 11 — Cache stampede

Sau DEL một key phổ biến, 200 GET đồng thời gây 200 DB SELECT.

**Yêu cầu:** đề xuất một chiến lược giảm tải và giới hạn của nó.

**Gợi ý:** single-flight/lock, bounded concurrency hoặc stale-while-revalidate; test nhiều instances và query count. In-process lock không phải distributed lock.

### Bài 12 — CI xanh nhưng không dùng Redis thật

Một test `@SpringBootTest` có `@Cacheable`, tất cả assertions pass, nhưng trong test profile là `ConcurrentMapCacheManager`.

**Câu hỏi:** kết luận nào hợp lệ và thiếu gì?

**Gợi ý:** cache abstraction behavior ở JVM đã test; chưa chứng minh Redis connection, serializer, key, TTL hoặc multi-instance invalidation. Thêm Redis Testcontainers và backend assertions.

## 29. Checklist review database ↔ Redis integration test

- [ ] PostgreSQL là authoritative source; đã xác định rõ cache consistency SLA.
- [ ] Phân biệt object update, DB flush, transaction commit và Redis mutation.
- [ ] Không coi Redis SET/DEL là một phần của PostgreSQL transaction.
- [ ] Không evict trước commit rồi mặc định reader không bao giờ nạp dữ liệu cũ.
- [ ] Nếu dùng Spring Cache, đã kiểm tra advisor ordering, self-invocation và transaction-aware configuration.
- [ ] `@CacheEvict(beforeInvocation=true)` không bị sử dụng thiếu cân nhắc trong transactional writes.
- [ ] Nếu dùng afterCommit/event, rollback không làm public state chưa commit.
- [ ] Chỉ có một key strategy rõ ràng; CacheManager và RedisTemplate không xóa sai namespace.
- [ ] Test sử dụng PostgreSQL và Redis Testcontainers thật khi cần bảo vệ ranh giới đó.
- [ ] Đã tạo fixture committed và không dùng test-managed transaction che writer commit.
- [ ] Assert cache miss/hit, key/TTL/serializer bằng backend thật.
- [ ] Có test DB commit→invalidate→GET theo consistency contract.
- [ ] Có rollback test và fault injection Redis outage.
- [ ] Nếu cache-aside có concurrent reads, đã kiểm tra stale repopulation race.
- [ ] Nếu dùng version/generation fence, đã test out-of-order writes và Redis epoch recovery.
- [ ] Nếu yêu cầu durable invalidation, có outbox/retry/ack và metrics.
- [ ] Nếu dùng Kafka, đã kiểm tra consumer processing chứ không chỉ producer ACK.
- [ ] Negative caching phải được invalidate khi CREATE thành công.
- [ ] Multi-instance test phản ánh shared Redis/near-cache topology.
- [ ] TTL không bị mô tả là strong consistency guarantee.
- [ ] Fixture có UUID/tenant riêng và không chia sẻ Redis key cố định.
- [ ] Cleanup chỉ xóa rows/keys thuộc test; không FLUSHDB/FLUSHALL khi container dùng chung.
- [ ] Container lifecycle phù hợp Spring TestContext cache.
- [ ] Async tests dùng polling có deadline; concurrency tests dùng barriers có timeout.
- [ ] CI report nhận diện đủ integration tests và lưu logs/metrics hữu ích.
- [ ] Khi test thất bại, phân biệt DB state, Redis state, HTTP response và timeline commit.
- [ ] Không suy luận dữ liệu mới chỉ từ việc “đã gọi Redis delete”.

## 30. Kết luận

**PostgreSQL COMMIT và Redis cache update là hai sự kiện độc lập về giao dịch và thời gian.** Một Java entity đã thay đổi, SQL đã chạy hoặc method `@Transactional` đã đi hết body không chứng minh database đã commit; ngay cả sau DB commit, Redis vẫn có thể lưu bản cũ, bị xóa muộn hoặc bị reader chậm ghi lại dữ liệu stale.

Invalidate **sau commit** thường tốt hơn invalidate sớm, nhưng vẫn có cửa sổ staleness và lỗi hậu commit. Spring Cache transaction awareness, explicit `afterCommit` và `@TransactionalEventListener` giúp diễn đạt thứ tự tương đối; transactional outbox cho phép retry bền vững khi process crash. Khi yêu cầu tránh cache lùi version, cần thêm generation/version fence hoặc chọn đường đọc có consistency mạnh hơn thay vì chỉ tăng TTL.

Để xác minh, hãy dùng **JUnit, Spring TestContext, PostgreSQL và Redis Testcontainers**, quan sát hai hệ thống từ transaction/connection phù hợp, tái hiện race bằng barriers, thử failure path thật, dùng fixture độc lập và bounded polling cho async processing. Một bài integration test có giá trị không chỉ chứng minh “đã gọi DEL”, mà chứng minh **reader thực sự nhìn thấy dữ liệu nào, sau transaction nào và vào thời điểm nào** — nền tảng của một bộ kiểm thử đáng tin cậy trong CI.
