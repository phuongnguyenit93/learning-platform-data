# Distinguishing Database Updates from When the Cache Is Updated

## 1. The problem: the database is right, yet Redis still holds stale data

A Spring Boot service uses PostgreSQL as its primary datastore and Redis to cache order status. A user transitions an order from `PENDING` to `PAID`. PostgreSQL saves it successfully, yet subsequent requests sometimes still return `PENDING`. The root cause may not lie in SQL or JSON mapping: **the database and cache are neither updated in the same transaction nor at the same instant**.

Several scenarios can happen:

- The service updated the Java entity, yet Hibernate has not `flush`ed SQL.
- PostgreSQL received `UPDATE`, yet the transaction has not `COMMIT`ted.
- The database committed, yet Redis has not been invalidated yet.
- Redis was deleted before commit, causing a reader to reload old data.
- A reader read old data before commit and `SET` Redis **after** the writer invalidated.
- Redis timed out after DB commit, leaving stale cache or failing the API even though the write succeeded.
- One pod cleared its local cache while another pod retained the old value.
- A Kafka consumer processed the invalidation event slowly or has not received it yet.

This lesson belongs to the **Cache and Redis** chapter in module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on designing integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

**Central question:** What does "a database write succeeded" mean, and from what exact moment are cache readers genuinely allowed to return the new data?

### Learning objectives

After this lesson, you will be able to:

1. Distinguish in-memory object state, transaction-local DB state, committed DB state, and Redis state.
2. Trace timelines for cache-aside, write-through, pre/post-commit eviction, and cache updates.
3. Explain the roles and limits of `@Transactional`, `@Cacheable`, `@CacheEvict`, and `@CachePut`.
4. Apply transaction-aware `CacheManager`, `TransactionSynchronization.afterCommit`, or `@TransactionalEventListener(AFTER_COMMIT)` appropriately.
5. Write PostgreSQL + Redis Testcontainers integration tests verifying commits, rollbacks, TTLs, and real keys.
6. Reproduce stale-repopulation races with slow readers using barriers instead of arbitrary sleeps.
7. Test post-commit Redis failures, outbox invalidation, consumers, and eventual consistency.
8. Build tests with isolated fixtures/keys, safe cleanup, and clear CI diagnostics.

## 2. Four states that must never be equated

Suppose order `O` currently has status `PENDING` in both PostgreSQL and Redis cache.

| Layer | Observable state | Does NOT prove |
| --- | --- | --- |
| Java entity/DTO | In-memory field changed to `PAID` | SQL executed |
| Writer's PostgreSQL transaction | Writer sent `UPDATE` and sees `PAID` itself | Other transactions see `PAID` |
| PostgreSQL after commit | Writer committed; new readers see committed value per isolation | Redis changed |
| Redis / HTTP reader | Key may be `PENDING`, `PAID`, or absent | All clients converged on new value |

JPA `save`/`flush` or `JdbcTemplate.update` does not mean the transaction committed. Likewise, Redis `DEL` succeeding does not prove DB committed. Redis `MULTI/EXEC` transactions (if used) are not part of local PostgreSQL ACID transactions.

### 2.1. Ideal sequential timeline

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant W as Order Writer
    participant DB as PostgreSQL
    participant R as Redis
    participant Q as Order Reader

    C->>W: PATCH O = PAID
    W->>DB: BEGIN; UPDATE O=PAID
    Note over DB: Not yet COMMITted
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

This is the **sequential, fault-free** path. It does not guarantee no concurrent requests arrive between COMMIT and DEL or that a reader did not start before the writer committed.

### 2.2. Four levels of consistency expectations

- **Eventual consistency:** allows a stale window; cache eventually converges.
- **Read-your-writes:** the client that just updated observes its own change per policy (e.g., via response payload, cache bypass, or version checks).
- **Monotonic reads:** a client should not see `PAID` and then regress to `PENDING` from an older cache.
- **Strong/linearizable consistency:** any read after a successful write must see the new value in global order. Plain cache-aside + TTL + invalidation **cannot guarantee this**.

Financial data, access permissions, or quotas generally require checking the authoritative database/transaction or dedicated consistency protocols rather than relying on potentially stale caches as sole arbiter.

## 3. Common caching strategies

| Strategy | Reader | Writer | Risks |
| --- | --- | --- | --- |
| Cache-aside | Redis miss → DB SELECT → Redis SET | Write DB, delete/update cache separately | Stale fills and invalidation races |
| Invalidate-on-write | Miss falls back to DB | DB update then DEL key | Commit→DEL gap, DEL failures |
| Update-on-write | Hit returns new value | DB update then SET value | Reordered writes, stale after rollback |
| Write-through | Cache layer coordinates DB write | Single operation at that layer | Not atomic between DB and Redis by default |
| Write-behind | May serve data from cache before DB | Flushes DB asynchronously | Durability, crashes, and ordering |
| TTL-only | Value lives until expiry | No active invalidation | Staleness exceeding business SLA |

This lesson focuses on cache-aside and invalidate-on-write—the two most common patterns with Spring Cache/Redis.

### 3.1. Cache-aside read path

~~~mermaid
flowchart TD
    A[GET status O] --> B[Redis GET key]
    B --> C{Hit?}
    C -- yes --> D[Return cached value]
    C -- no --> E[PostgreSQL SELECT]
    E --> F[Redis SET + TTL]
    F --> G[Return DB value]
~~~

When testing cache-aside, verify the **real Redis backend**, exact keys/serializers/TTLs, the post-miss `SELECT`, and API output. A mocked `CacheManager` checks certain calls yet never tests Redis networking, expiration, or multi-instance cache sharing.

### 3.2. Negative caching also introduces bugs

If GET on a nonexistent order caches `NOT_FOUND`, a later CREATE order can commit in DB without deleting the negative cache. Subsequent GETs still return 404. If the app caches not-found results, CREATE/RESTORE paths must invalidate the right key or enforce clear TTL/marker contracts.

## 4. Faulty timeline: deleting cache before commit

Suppose Redis holds `PENDING`:

~~~text
T1: Writer BEGIN; UPDATE order = PAID in PostgreSQL.
T2: Writer DEL Redis key, cache missing.
T3: Independent Reader GET Redis miss.
T4: Reader SELECT PostgreSQL → PENDING (writer uncommitted).
T5: Reader SET Redis = PENDING.
T6: Writer COMMIT PostgreSQL = PAID.
T7: Subsequent Reader GET Redis → PENDING (stale).
~~~

**Root cause:** a cache-miss window opened while the database still exposed the old committed version.

Never put `@CacheEvict(beforeInvocation = true)` on a write service assuming it solves consistency. That eviction runs before cache advice invocation, opening this exact race.

### 4.1. What if the writer rolls back?

~~~text
BEGIN → UPDATE PAID → DEL Redis → ROLLBACK
~~~

The database stays `PENDING`; redundant cache deletion simply causes extra DB misses. That **does not prove** delete-before-commit is safe, because the severe bug happens along the **successful commit** path.

## 5. Better, not absolute timeline: deleting after commit

~~~text
T1: Writer UPDATE PostgreSQL = PAID.
T2: PostgreSQL COMMIT succeeds.
T3: Writer DEL Redis key.
T4: Reader misses → SELECT DB PAID → SET Redis PAID.
~~~

Sequentially, after-commit invalidation stops readers from missing before commit and refilling old values due to premature deletion. Yet two issues remain:

1. Between **T2 and T3**, cache still serves `PENDING`.
2. A reader that read `PENDING` before T2 may stall and `SET` `PENDING` back after T3.

### 5.1. What to state explicitly in test plans

"Delete cache after commit" is a **writer ordering rule**. It does not mean "every read after commit is fresh" under concurrency.

If the product requires read-your-writes, specify response/routing/version behavior accordingly. If accepting eventual consistency, measure the stale window, TTL, and recovery policies.

## 6. Another faulty timeline: SETting new value in Redis before commit

~~~text
T1: DB BEGIN/UPDATE PAID (uncommitted).
T2: Redis SET status=PAID.
T3: Client GET Redis → PAID.
T4: DB transaction rolls back due to constraint/business exception.
T5: DB stays PENDING while cache says PAID.
~~~

Redis never rolls back alongside PostgreSQL transactions. Using Redis `MULTI/EXEC` does not turn Redis and PostgreSQL into a two-phase commit.

### 6.1. SET after commit also suffers ordering races

~~~text
Writer A COMMITs PROCESSING, prepares to SET PROCESSING.
Writer B COMMITs PAID, SETs PAID successfully.
Writer A stalls, SETs PROCESSING last.
DB = PAID, Redis = PROCESSING.
~~~

With update-on-write and concurrent writers, version-aware compare-and-set/fencing or strict ordering is required. Invalidating instead of SETting is simpler, though still subject to stale repopulation.

## 7. Spring Cache annotations and AOP ordering limits

Common Spring Cache primitives:

- `@Cacheable`: checks cache first; on miss, invokes method and caches result.
- `@CachePut`: invokes method and updates cache with result.
- `@CacheEvict`: deletes key/entries.
- `@EnableCaching`: enables Spring cache interception when configured properly.
- `CacheManager`: backend may be Redis or in-memory only.

Reader example:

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

Writer example:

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

These illustrative classes need Spring/Java imports and domain exceptions. **Key question:** does cache advice wrap outside or inside transaction advice?

### 7.1. Two distinct advice orderings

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

Under Case B with immediate deletion, eviction fires before DB commits. Never deduce ordering from the visual order of annotations on a method. Advisor precedence, cache implementation, and transaction-aware settings decide what executes.

### 7.2. `@CachePut` has the same pitfall

`@CachePut` stores the method's return value; if the cache write happens before an outer transaction commits, Redis can publish data that never existed once the transaction rolls back. Tests checking only the returned object fail to prove cache updates waited for commit.

### 7.3. Proxy self-invocation and tests bypassing caching

~~~java
public String internalCall(UUID orderId) {
    return status(orderId); // same instance, can bypass AOP proxy.
}

@Cacheable(cacheNames = "orderStatus",
           key = "#orderId.toString()")
public String status(UUID orderId) {
    // ...
}
~~~

In standard Spring AOP proxy mode, calling a method on the same bean via `this` bypasses both cache and transaction advice. To test annotations, invoke the bean **through its Spring-managed proxy** from outside.

## 8. Transaction-aware CacheManager

Spring Data Redis supports transaction-aware cache operations in compatible versions. Example with `RedisCacheManager` in Spring Boot:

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

**Meaning:** for supported cache operations while transaction synchronization is active, put/evict/clear operations can be deferred until after commit rather than touching Redis mid-transaction.

However, understand its boundaries:

- If a cache operation runs **without** active Spring transaction synchronization, deferred eviction will not occur.
- If the cache call already runs after transaction completion due to AOP ordering, it executes immediately at that later point.
- Immediate APIs such as `putIfAbsent` or `evictIfPresent` have distinct semantics and are not deferred by default.
- It is not XA/two-phase commit between PostgreSQL and Redis.
- It does not resolve Redis timeouts occurring after PostgreSQL commit.
- It does not prevent stale readers from repopulating the cache after eviction.

You can use `TransactionAwareCacheManagerProxy` where appropriate, yet avoid stacking multiple transaction-aware wrappers unpredictably. Tests must measure the real backend, not just inspect Java configuration.

## 9. Explicit after-commit callback: clearly observable ordering

When exact eviction timing must be explicit, combine Spring `TransactionSynchronization` with direct `StringRedisTemplate`. This pattern is a **distinct strategy**—do not mix `@CacheEvict`/`RedisCacheManager` on the same key concurrently.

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

Requires Spring transaction, JDBC, Redis, and `UUID` imports. Assumes calls enter through a transaction proxy, a suitable transaction manager is wired, and a transaction is active.

**Benefit:** on commit, Redis `DEL` executes inside `afterCommit`, not when SQL was sent. On rollback, `afterCommit` does not run.

**Limitation:** if Redis delete fails after commit, DB cannot roll back. If the process crashes between commit and callback, invalidation is lost. If the service joins an outer transaction, the callback runs only after the **outermost commit**—not immediately when the inner method returns.

## 10. Transactional event after commit

Another option decouples cache logic from the service:

~~~java
public record OrderStatusChanged(UUID orderId) {}
~~~

Inside the transactional writer:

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

These are illustrative fragments assuming `publisher` is an injected `ApplicationEventPublisher` with proper imports.

Key reminders:

1. `@TransactionalEventListener` ignores events published without an active transaction by default unless `fallbackExecution` is enabled.
2. Synchronous vs. `@Async` listeners have different timelines. With async, tests must poll results.
3. An `AFTER_COMMIT` callback remains a **post-commit side effect**; Redis failure does not roll back DB.
4. Transaction resources may remain bound to the thread inside the callback; if a listener needs a **new DB write**, configure proper propagation (typically `REQUIRES_NEW`) rather than assuming writes commit inside the finished transaction.
5. Internal Spring events lack durability if the JVM crashes before callback completion; for durable delivery, consider a transactional outbox.

Never mix an event listener calling `RedisTemplate` with a separate Spring Cache eviction on the same key and attribute test outcomes to a single mechanism.

## 11. Cache-aside reader aligned with the post-commit writer

PostgreSQL schema:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Reader using Redis strings:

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

This cache-aside implementation is **intentionally minimal** to test timing. It omits Redis outage fallbacks and concurrent stale-repopulation protection. It also does not cache negative results; missing rows throw `EmptyResultDataAccessException` from Spring JDBC, which should map to a domain 404 at the right layer.

**Warning:** this reader/writer uses `StringRedisTemplate` and key `orders:status:{id}`. It **is not equivalent** to `@Cacheable(cacheNames="orderStatus")` using default `RedisCacheManager` prefixes/serializers; never combine both in one app without unifying the key contract.

## 12. Test infrastructure: PostgreSQL and Redis Testcontainers

Integration tests verifying cache timing must use real backends rather than mocking Redis. Compatible Maven dependencies under Spring Boot dependency management:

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

This is not a full POM. Flyway/Liquibase migrations or app schema initialization are required; a fresh PostgreSQL DB does not contain `orders` automatically. Match versions/artifacts to your Spring Boot and Testcontainers setup.

### 12.1. Test class with both containers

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

Add imports for JUnit, Spring Boot Test, Spring JDBC/Redis, Testcontainers, `DockerImageName`, `UUID`, and Java utilities. Assumes service beans are component-scanned, real Redis/PostgreSQL are ready, and migrations have run. `GenericContainer` runs Redis here without needing a specialized Redis module.

### 12.2. Testcontainers lifecycle and Spring context caching

Static JUnit `@Container` fields usually live per test class, whereas Spring TestContext can cache `ApplicationContext` across multiple classes. If containers stop after class A while class B reuses the context, datasource/Redis clients hold closed ports. In larger suites, keep container lifecycles at least as long as context lifetimes, use Spring-managed containers where appropriate, or isolate contexts per class. Never use `@DirtiesContext` as a default data-cleanup workaround.

## 13. Integration tests: cache miss, commit, and invalidation

Add test methods to `OrderDbRedisIT` with the fixture above:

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

This verifies that a cache miss queries PostgreSQL and populates Redis. Re-reading the same key alone does not prove the second GET **skipped DB**: if performance avoidance is a requirement, attach suitable SQL instrumentation/counters.

### 13.1. Testing writer commit and reader getting the new value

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

**Preconditions:** the writer method runs through a Spring proxy; the `afterCommit` callback is synchronous; the test method is **not** annotated with `@Transactional`. With outbox/async invalidation, Redis may still hold the key when the writer returns: replace the immediate assertion with bounded polling per contract.

### 13.2. Why not add `@Transactional` to the test method?

A test-managed transaction can wrap the service call, causing the service's `@Transactional` to join it. While the test method runs, the transaction has not committed yet; `afterCommit` has not executed. JUnit also rolls back by default at test end, so the callback never executes. That scenario **misrepresents** production API/service commit boundaries.

For tests proving DB commits and Redis timing, seed committed fixtures, call the service through its proxy outside any test transaction, and inspect Redis/database from an independent observation point.

## 14. Rollback integration test: if DB does not commit, cache publishes no new state

A meaningful failure scenario:

~~~text
Given:
  DB: order O=PENDING committed.
  Redis: orders:status:O=PENDING.
When:
  BEGIN; UPDATE DB=PAID.
  Register Redis DEL in afterCommit.
  Throw exception forcing transaction rollback.
Then:
  PostgreSQL from another transaction remains PENDING.
  Redis remains PENDING (afterCommit callback skipped).
  GET order returns PENDING.
~~~

If the application uses `@CachePut` to write `PAID` to Redis before commit, this negative test must catch the corrupted cache state after DB rollback.

### 14.1. Testing transaction synchronization directly

To isolate Spring's transaction mechanism from domain logic, use `TransactionTemplate`:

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

This is an additional method inside a test class having `JdbcTemplate`, `StringRedisTemplate`, `TransactionTemplate`, and matching imports. It verifies **Spring transaction synchronization**, not every exception path of production `OrderCommandService`. To verify the real service, trigger a controlled failure at a DB-dependent business step so the service rolls back, then observe from an independent transaction.

### 14.2. When Redis is deleted on rollback

An implementation that deletes cache early and then rolls back may still serve accurate final data as readers fall back to DB `PENDING`, yet triggers needless DB misses. A rollback test alone will not expose the delete-before-commit race on the **successful** transaction path; write a dedicated concurrency test.

## 15. Verifying database visibility before and after COMMIT

Under PostgreSQL `READ COMMITTED`, a writer that updated a row inside its transaction can `SELECT` it and see `PAID`; an **independent** transaction continues seeing the committed `PENDING` row until the writer commits.

~~~text
Writer transaction W:
  BEGIN
  UPDATE O=PAID
  SELECT O -> PAID (inside W)
  [pause before COMMIT]

Reader connection R:
  SELECT O -> PENDING
  Redis GET -> PENDING

Writer W:
  COMMIT
  afterCommit DEL cache key

New Reader R:
  Redis miss -> DB SELECT PAID
~~~

Test precondition: two distinct connections/transactions. Under `REPEATABLE READ` isolation, snapshots can retain old views longer; never assume `READ COMMITTED` behavior across all isolation levels.

### 15.1. Using barriers instead of `Thread.sleep`

Controlling interleaving in JUnit:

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

**This is a controlled experiment skeleton**, not a standalone runnable Java class: `executor`/`transactionTemplate`, `awaitLatchOrFail`, `registerAfterCommitDelete`, and imports must be supplied. In real implementations, use `try/finally` to always release latches and shut down executors even when assertions fail—otherwise CI hangs. Handle `InterruptedException` by restoring the interrupt flag before throwing.

Reading `PENDING` from Redis while the writer is uncommitted only proves cache still holds the old value; to verify **database isolation**, query the DB directly from an independent transaction/connection.

## 16. Post-commit race: a slow old reader refills stale cache

This is the most critical race missed by sequential test suites:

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
    Note over R1: Stalls before Redis SET
    W->>PG: UPDATE O=PAID + COMMIT
    W->>RED: DEL key
    RED-->>W: OK
    R1->>RED: SET key=PENDING
    R2->>RED: GET key
    RED-->>R2: PENDING (stale)
~~~

Even though **the writer genuinely invalidates after commit**, Reader 1 fetched the old value before commit and wrote it to cache after the delete. You cannot prove the system is race-free using:

~~~java
reader.status(id);         // warm
writer.changeStatus(id, "PAID");
assertThat(reader.status(id)).isEqualTo("PAID");
~~~

because no reader was holding an old result across commit time.

### 16.1. Deterministic test pausing right after DB read

Extract a small coordination hook for tests:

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

Reader calls:

~~~java
String fromDb = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id=?",
        String.class, orderId);

fillProbe.afterDatabaseRead(orderId, fromDb);
redis.opsForValue().set(key, fromDb, TTL);
~~~

Test setup replaces `CacheFillProbe` with a latch implementation keyed by the test's **orderId**, blocking R1 when `fromDb=PENDING`. While R1 is blocked, the writer updates/commits `PAID` and issues `DEL`. Then release R1 to run `SET PENDING`. Finally, query Redis directly to demonstrate stale repopulation.

This serves as a **negative demonstration** while the reader remains plain cache-aside. Once version/generation fencing is added, convert it into a positive regression test proving R1 cannot force later reads back to `PENDING`.

### 16.2. Be careful placing probes in production code

A probe is an instrumentation abstraction and must never couple business logic to test runtimes. When a race can be reproduced via data-access wrappers, SQL interceptors, or fault proxies, avoid adding test hooks to domain code. When hooks are used, keep production defaults as no-ops at the infrastructure layer.

## 17. Version or generation fencing to prevent cache regression

### 17.1. TTL is a practical cap, not atomicity

A 60-second TTL limits how long one stale entry lives, yet does not guarantee 60-second max staleness if old data keeps getting refilled and resetting TTL. Strict consistency requirements need more than TTL.

### 17.2. Generation/epoch-scoped cache keys

Example:

~~~text
orders:epoch:O = 7
orders:status:O:7 = PENDING
~~~

After the writer commits `PAID`, increment the epoch:

~~~text
orders:epoch:O = 8
~~~

New readers fetch epoch 8 first and look up `orders:status:O:8`. Slow R1 may write `orders:status:O:7=PENDING`, yet readers using the new epoch **never look up key 7** again.

Important limitations:

- The COMMIT→epoch bump gap still exists.
- If the Redis epoch bump fails after DB commit, state stays stale.
- If the epoch is lost via Redis restart/eviction, recovery must avoid regressing.
- Every read incurs an extra epoch lookup (or another trusted version signal).
- Multi-tenant/key namespaces must be applied consistently.
- If a reader fetches an epoch and reads an older version while a writer bumps, define consistency semantics; monotonic/strict reads may require re-checking the epoch.

Generation fencing reduces stale-repopulation races, **without guaranteeing linearizability**.

### 17.3. Database version as a fence

If the table has `version BIGINT`, update via:

~~~sql
UPDATE orders
SET status = :nextStatus,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion
RETURNING version;
~~~

Cache entries hold `{status, version}` and use atomic compare-and-set/version checks in Redis to reject writing any version lower than known. Separate `GET` and `SET` commands are **not atomic**; use a Lua script or suitable primitive when writers run concurrently.

**Note:** a cached version 3 does not automatically know DB reached version 4 until notified or checked against the authoritative source. Version fencing stops stale overwrites relative to known versions; it does not eliminate invalidation.

### 17.4. Delayed double delete does not prove race freedom

Some designs delete cache before update, commit, and delete a second time after a delay. That reduces stale refill odds in some workloads, yet retains scheduling/window gaps and delayed tasks can be lost. When used, test with real concurrency, TTL/repair, and clear SLAs—never claim it guarantees strong consistency.

## 18. Redis failure after DB COMMIT: partial success

Timeline:

~~~text
Writer BEGIN → UPDATE PAID → PostgreSQL COMMIT OK
Redis DEL key → timeout / connection refused
API service → may throw exception
PostgreSQL = PAID
Redis may still hold PENDING
~~~

If an `afterCommit` callback throws, the client may see an error even though PostgreSQL committed. Client retries of `PATCH` or `POST` require proper idempotency/correlation/version policies. You cannot roll back a local PostgreSQL commit just because Redis invalidation failed.

### 18.1. Possible policies

| Policy | When Redis DEL fails | Must test |
| --- | --- | --- |
| Fail API | HTTP reports error while DB may have changed | Idempotency/retries/partial success |
| Degraded success | API returns success, cache briefly broken | Explicit TTL/repair/monitoring |
| Durable invalidation queue/outbox | DB writes intent, worker retries delete | Eventual delivery, duplicates, crashes |
| Strict read bypass | Certain operations read DB directly | Latency, consistency, and fallback |

The right policy depends on business criticality: product recommendations differ from credit limits or security entitlements.

### 18.2. Fault injection against real Redis

Scenario:

~~~text
Given:
  DB O=PENDING; Redis key=PENDING.
  Fault proxy blocks Redis DEL or disconnects Redis.
When:
  Writer updates O=PAID, DB commit succeeds.
Then:
  PostgreSQL queried from independent connection = PAID.
  API/service responds per partial-success policy.
  Metrics/logs correlate the invalidation failure.
  Once Redis recovers, TTL/outbox/repair converges readers to PAID.
Finally:
  Restore network and clean up fixtures.
~~~

Toxiproxy + Redis Testcontainers can inject real network timeouts; mocking `StringRedisTemplate.delete` only verifies exception handling, not network/reconnect behavior. During fault injection, never stop a container shared via Spring context with other tests without clear ownership.

### 18.3. Never retry infinitely inside an afterCommit callback

A long-hanging synchronous Redis call after COMMIT pins the request thread even though the DB transaction ended. Set deliberate timeouts/circuit breakers. If retries must survive process crashes, in-memory callbacks are insufficient: use a durable work queue or outbox.

## 19. Transactional outbox for durable invalidation

Instead of only registering an in-JVM callback, persist an **invalidation intent** inside the PostgreSQL transaction alongside the business record:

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

A separate processor reads committed outbox rows, sends `DEL key` to Redis, and durably marks the event processed or ACKs it. If the worker crashes, unacknowledged events are retried.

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

**What outbox improves:** invalidation intent is not lost simply because the JVM dies between DB commit and callback, provided the outbox row commits alongside the business change. Still, this remains **eventual consistency**: between commit and consumer processing, Redis can be stale.

### 19.1. Idempotency and out-of-order delivery

Running Redis `DEL` twice on a missing key is normally safe. However:

- An old invalidation event can delete a newer version's cache → unnecessary misses.
- If events carry `SET status=old`, out-of-order arrival can regress state.
- Confirm the Redis operation actually completed per policy before marking processed.
- If the worker crashes after `DEL` and before `ACK`, the event may repeat; tolerate duplicates safely.
- Outbox backlog/latency requires metrics and alerts.

### 19.2. Kafka invalidation does not automatically inherit DB atomicity

~~~java
repository.save(order);
kafkaTemplate.send("cache-invalidate", event);
~~~

These two calls do not share one PostgreSQL transaction merely because `@Transactional` sits on the service. If DB commits and the process crashes before Kafka send, the event is lost. If Kafka publishes before commit, consumers can invalidate prematurely. Transactional outbox/CDC bridges both systems with durable retries.

When using a Kafka listener to invalidate Redis, tests must wait for **consumer processing and Redis state**, not just producer acknowledgment.

## 20. Testing HTTP APIs: status 200 does not prove cache freshness

Assume:

- `GET /api/orders/{id}/status` calls `OrderStatusQueryService.status`.
- `PATCH /api/orders/{id}/status` calls `OrderCommandService.changeStatus`.
- Both PostgreSQL and Redis run as real Testcontainers.
- The API enforces its own status/validation/security contracts.

Scenario:

~~~text
Given:
  Committed O=PENDING; Redis lacks key.
When:
  GET O -> 200 PENDING; warms Redis.
  PATCH O=PAID -> HTTP outcome per policy.
Then:
  Independent PostgreSQL query -> PAID.
  With sync afterCommit: Redis key deleted when PATCH completes.
  Next GET O -> PAID, cache repopulated.
  With async invalidation: converges to PAID within deadline.
~~~

### 20.1. MockMvc or a real server?

`@SpringBootTest` + `@AutoConfigureMockMvc` tests Spring MVC/controllers/services against real DB/Redis **without opening an HTTP socket**. When socket/container/TLS/forwarded headers or separate server threads are part of the boundary, use:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderStatusHttpSocketIT {
    // @LocalServerPort + real HTTP client.
}
~~~

`@WebMvcTest` with mocked services/caches tests only the Web/MVC slice; never cite it as proof of real PostgreSQL–Redis consistency. For WebFlux, use `WebTestClient` and matching reactive clients rather than carrying MockMvc/JDBC assumptions into reactive transactions.

### 20.2. API returns new response while GET stays stale

`PATCH` may construct its `PAID` DTO directly from the in-memory updated entity, while `GET` reads `PENDING` from Redis. Test both endpoints in sequence rather than asserting only the write operation's response.

## 21. Two application instances and a shared cache

Production deployments run multiple pods. If each pod uses a local in-memory `ConcurrentMapCacheManager`:

~~~text
Pod A: caches O=PENDING.
Pod B: UPDATE DB=PAID; clears B's local cache.
Pod A: cache still holds PENDING.
~~~

A single-JVM Spring Boot test with one cache manager will never catch this bug.

Deployment tests can:

1. Start PostgreSQL and Redis Testcontainers.
2. Boot two app instances connected to both services.
3. Warm cache via instance A.
4. Update the order via instance B.
5. GET from A to verify consistency policy.
6. Probe the Redis backend and query the DB by ID.
7. Tear down instances cleanly.

If nodes keep a **local near-cache** invalidated via Redis Pub/Sub, Redis `DEL` alone does not guarantee node A evicted its local entry. Test readiness/subscriptions/reconnects; Redis Pub/Sub does not persist messages for offline subscribers, so pair with TTL/versioning/outbox/repair per SLA.

## 22. TTL, cache serialization, and key namespaces

### 22.1. TTL must be observed from the Redis backend

~~~java
String key = OrderCacheKeys.status(orderId);
redis.opsForValue().set(
        key, "PENDING", Duration.ofSeconds(60));

Long ttl = redis.getExpire(key, TimeUnit.SECONDS);

assertThat(ttl).isGreaterThan(0);
assertThat(ttl).isLessThanOrEqualTo(60);
~~~

Never demand exact equality to `60` after time elapses. Do not wait 60 seconds just to test expiry: use a small TTL in a dedicated test if expiry contracts need direct testing.

TTL does not prove invalidation on DB changes. With repeated cache fills, TTL can continually reset from stale reads.

### 22.2. Spring Cache keys differ from RedisTemplate keys

Example:

~~~java
@Cacheable(cacheNames = "orderStatus",
           key = "#id.toString()")
public String status(UUID id) { ... }
~~~

`RedisCacheManager` may prefix keys like `orderStatus::<id>` depending on config. Meanwhile `StringRedisTemplate.delete("orders:status:"+id)` deletes a **completely different key**.

A test merely verifying `delete` was called passes even though `@Cacheable`'s real key was untouched. Query keys/GET/TTL directly in Redis, unify key generation and serializers, or call `CacheManager.getCache(...).evict(...)` at the right abstraction.

### 22.3. Serializers during rolling deployments

`StringRedisTemplate` uses string serialization; Spring `RedisCacheManager` may use JDK serialization or custom JSON. If release B alters DTO shapes, release A may fail to deserialize values written by B even if the DB schema did not change.

Check:

- Can A read cached values written by B?
- Can B read values written by A?
- Is a versioned cache namespace like `orders:status:v2:{id}` needed?
- Are tenant/env prefixes preventing cross-tenant leaks?
- Do TTLs/expiry or pre-rollout invalidation support rollbacks?
- Did null/negative caching rules change?

**Cache serialization compatibility** is its own deployment boundary, often requiring a version matrix much like schema migrations.

## 23. Cache stampede and concurrency

Right after `DEL` on a hot key:

~~~text
100 concurrent GETs → Redis miss
100 PostgreSQL SELECTs for the same order
100 Redis SETs for the same key
DB pool/latency spikes
~~~

Mitigations to consider:

- Per-key single-flight within a JVM.
- Cross-instance coalescing or distributed locks with TTL/fencing.
- Stale-while-revalidate when contract permits staleness.
- TTL jitter, proactive refresh, and rate limiting.
- DB capacity headroom and metrics.

`@Cacheable(sync=true)` can coalesce loading on supporting cache providers, yet does not guarantee single-flight **across multiple JVMs**. Test against your real backend/topology if required.

A Redis lock with only a lease timeout and no fencing is also insufficient everywhere: a lock-holding worker pauses long, its lease expires, a new worker acquires the lock, and the old worker resumes and writes stale data. When locks are necessary, explicitly test lease expiration and monotonic versions.

## 24. Fixtures, transactions, and cleanup in test suites

### 24.1. Unique keys per scenario

~~~java
UUID orderId = UUID.randomUUID();
String key = OrderCacheKeys.status(orderId);
~~~

In multi-tenant systems, include a trusted tenant ID in the key. Query PostgreSQL by `orderId` rather than asserting the entire table holds one row when suites share a DB.

### 24.2. Delete only owned data

Right:

~~~java
redis.delete(OrderCacheKeys.status(orderId));
jdbc.update("DELETE FROM orders WHERE id=?", orderId);
~~~

Avoid:

~~~text
FLUSHALL
FLUSHDB
TRUNCATE orders
KEYS orders:* then delete everything
~~~

Those break parallel tests; `KEYS` on large Redis instances is also expensive. If a scenario needs completely empty Redis/DB, allocate a dedicated container/schema with clear ownership.

### 24.3. Never clean up while async workers still use the fixture

For outbox/Kafka invalidation, wait for consumers to finish or isolate IDs/resources before cleanup. Deleting an order too early causes consumers to fail missing rows, spamming logs or retrying endlessly. On disposable Testcontainers DBs, transactional fixtures can work if you know exactly which threads/processes commit writes.

### 24.4. Redis does not roll back with test-managed @Transactional

A `@Transactional` JUnit test rolls back participating SQL writes, while earlier Redis `SET`/`DEL` commands persist. Therefore, even with rollback-based DB fixtures, Redis cleanup still needs explicit scoping.

## 25. Diagnostic table

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| DB `PAID`, Redis `PENDING` | Missed/failed `DEL`, stale refill | Real key, commit time, Redis logs |
| DB `PENDING`, Redis `PAID` | `SET` before commit followed by rollback | Transaction timing and cache PUT |
| Writer succeeds, GET stale for a few ms | Commit→DEL gap | Consistency SLA, callback timing |
| Cache evict runs inside transaction | Advisor ordering | Transaction-aware config, AOP/proxy tests |
| `@CacheEvict` does not run | Self-invocation | Call bean through Spring proxy |
| Key `DEL`ed yet reader gets old value | Key/serializer mismatch or stale repopulation | Direct Redis probe and latches |
| Redis outage returns HTTP 500 after DB commit | Post-commit callback failed | Partial-success/idempotency policy |
| Tests pass without Redis Docker | In-memory cache manager | Inspect `CacheManager` and backend keys |
| GET suspiciously fast from local cache | Redis bypassed | Multi-instance test |
| Many DB queries after one delete | Stampede | Query count/concurrency metrics |
| Redis key stale after consumer restart | Lost invalidation/pub-sub message | Durable outbox, TTL/versioning |
| Tests fail only when running full suite | Shared keys, context cache, stopped containers | Unique IDs, lifecycle, isolated contexts |
| Wrong Redis TTL | Key overwrite / manager config | Live Redis TTL, serializer config |
| Test hangs on cache update | Infinite retry or blocked connection | Timeouts, thread dumps, Redis health |
| 404 after creating order | Negative cache un-invalidated | `CREATE→GET` test |
| Old release fails on new cache | Changed cached DTO schema | Cache version compatibility matrix |

When logs say "cache invalidated", distinguish **attempted DEL**, **Redis received command**, **exact key deleted**, and **not overwritten later by a slow reader**. One log line proves only the first step.

## 26. CI readiness and observability

### 26.1. Real readiness

For PostgreSQL: container start is not enough; DB must accept connections and migrations must finish. For Redis: container start is not enough until ports/connections/credentials respond. For Kafka/outbox: consumers must be subscribed/assigned or workers ready before scenarios rely on them.

Use proper Testcontainers wait strategies and readiness probes—never `Thread.sleep(5000)` as a blanket fix.

### 26.2. Essential metrics

- Cache hit/miss counts and load latency.
- Cache `GET`/`SET`/`DEL` latency/error rates.
- Rate of Redis `DEL` returning 0 when a key was expected.
- Time from PostgreSQL `COMMIT` to successful invalidation.
- Drift rate between cached state and authoritative DB in sampling.
- Outbox backlog age, duplicate/retry counts.
- PostgreSQL transaction duration, lock waits, query rate.
- Trace/correlation ID per request/order/event.
- Redis memory evictions, connection pool stats, and timeout rates.

Never log credentials, tokens, or sensitive PII just to debug CI. Log synthetic test `orderId`s and safe cache namespaces.

### 26.3. Test discovery and reports

With Maven Surefire/Failsafe, `*IT` names must match plugin executions. CI must fail if 0 integration tests run rather than reporting green. Retain JUnit reports, Testcontainers logs, Redis/PG logs, and bounded traces on failure. Never mock away PostgreSQL/Redis in tests claiming to verify timing between them just to speed up runs.

### 26.4. Multi-layer timeouts

| Layer | Deadline to consider |
| --- | --- |
| Testcontainers startup | Wait/startup timeout |
| PostgreSQL transaction | DB statement/lock timeout |
| Redis client | Connect/command timeout |
| `afterCommit` callback | Bounded Redis operation |
| Kafka/outbox consumer | Poll/processing deadline |
| JUnit concurrency test | Latch/future timeout + `finally` cleanup |
| Eventual assertions | Bounded polling by business state |
| CI job | Job timeout + failure artifacts |

A test that can hang indefinitely is unstable; pick deadlines tight enough to surface bugs clearly while accommodating CI load and cleanup.

## 27. Recommended integration test suite

| Test | Initial DB | Initial cache | Action | Proof required |
| --- | --- | --- | --- | --- |
| Cache miss | PENDING | Absent | GET | DB SELECT and Redis SET with TTL |
| Cache hit | PENDING | PENDING | GET | Returns PENDING from cache per policy |
| Commit+evict | PENDING | PENDING | UPDATE→PAID | DB PAID, cache missing, GET PAID |
| Rollback | PENDING | PENDING | UPDATE then rollback | DB PENDING, cache never publishes PAID |
| Delete-before-commit | PENDING | PENDING | Early DEL, reader misses | Reproduces stale refill risk |
| Fill-after-delete | PENDING | Miss | R1 SELECT old, W commit+DEL, R1 SET | Catches stale repopulation |
| Redis timeout | PENDING | PENDING | DB COMMIT, DEL fails | Error/repair policy holds |
| Concurrent writes | PENDING v1 | v1 | Writers v2/v3 out-of-order | Cache does not downgrade if required |
| Negative cache | No row | NOT_FOUND | CREATE | GET does not return bogus 404 |
| Multi-instance | PENDING | PENDING | B writes, A reads | A sees state per SLA |
| Async invalidation | PENDING | PENDING | Outbox/Kafka event | Eventual PAID within deadline |
| Lifecycle | Containers running | Warm cache | Class/context reuse | No stale connection after class stops |

Not every test needs API + Kafka + PostgreSQL + Redis together. Target the seam under protection: DB/cache tests, HTTP/cache tests, concurrency race tests, and outbox/consumer tests separately, plus risk-based full-flow smoke tests.

## 28. Hands-on exercises

### Exercise 1 — Tracing a premature DEL race

A service:

~~~java
@Transactional
public void pay(UUID id) {
    redis.delete(OrderCacheKeys.status(id));
    jdbc.update(
        "UPDATE orders SET status='PAID' WHERE id=?",
        id);
}
~~~

**Task:** describe an interleaving with a concurrent reader that leaves Redis holding `PENDING` after commit.

**Hint:** reader misses after DEL and before commit, reads old DB, SETs old Redis value, then writer commits PAID.

### Exercise 2 — Cache PUT before rollback

The service SETs Redis `PAID` inside a transaction, then PostgreSQL hits a constraint violation and rolls back.

**Question:** what states can DB and Redis end in? What should negative tests observe?

**Hint:** DB `PENDING`, Redis `PAID`. Assert from two independent backends and vary timing.

### Exercise 3 — Two annotations on one method

~~~java
@Transactional
@CacheEvict(cacheNames="orderStatus",
            key="#id.toString()")
public void change(UUID id, String state) { ... }
~~~

**Question:** why can you not claim "the lower annotation runs after COMMIT"? How should you test it?

**Hint:** AOP advice precedence, transaction-aware `CacheManager`, self-invocation, and real Redis backends.

### Exercise 4 — `@Transactional` on JUnit test

A `@Transactional` test calls the writer and then asserts the Redis key was deleted before the test ends.

**Question:** why might `afterCommit` not have run?

**Hint:** the writer joined the test-managed transaction; commit has not happened yet and the test may roll back at the end.

### Exercise 5 — Old reader writing back stale values

R1 misses and reads `PENDING`; writer COMMITs `PAID` and `DEL`s; R1 then `SET`s `PENDING`.

**Task:** write a deterministic test design using two latches.

**Hint:** block at a hook after SELECT and before SET; let writer commit+invalidate; release R1 and probe Redis directly.

### Exercise 6 — Redis delete fails after DB commit

User receives HTTP 500 after PATCH, yet PostgreSQL is already `PAID`.

**Question:** what risk do retries pose? What are two mitigation policies?

**Hint:** idempotency/version controls; degrade/fallback + TTL or durable invalidation outbox.

### Exercise 7 — Mismatched cache keys

Spring Cache stores `orderStatus::<id>`, while writer deletes `orders:status:<id>`.

**Question:** does a Mockito `verify` on delete catch this bug?

**Hint:** no; query real Redis keys and unify `CacheManager`/`RedisTemplate` conventions.

### Exercise 8 — Read-your-writes

A client updates status and immediately calls GET expecting the new status, while other clients tolerate eventual consistency.

**Task:** propose an API/cache policy.

**Hint:** PATCH returns committed state, client bypasses cache by token/version or routes to authoritative reads; never promise system-wide strong consistency from a single DEL.

### Exercise 9 — Invalidation via Kafka

DB commits and the service crashes before sending the Kafka invalidation event.

**Question:** what happens and which solution improves durability?

**Hint:** lost invalidation; transactional outbox inserts intent inside DB transaction, worker retries with idempotent DEL.

### Exercise 10 — Parallelism and cleanup

Two tests share a fixed key and one calls `FLUSHDB` in `@AfterEach`.

**Question:** how can tests falsely pass or fail randomly?

**Hint:** unique UUID fixtures, tenant namespaces, exact-key cleanup, never flush shared Redis globally.

### Exercise 11 — Cache stampede

After deleting a hot key, 200 concurrent GETs trigger 200 DB SELECTs.

**Task:** propose a load-shedding strategy and its limits.

**Hint:** single-flight/locks, bounded concurrency, or stale-while-revalidate; test multiple instances and query counts. In-process locks are not distributed locks.

### Exercise 12 — Green CI without real Redis

A `@SpringBootTest` with `@Cacheable` passes all assertions, yet the test profile uses `ConcurrentMapCacheManager`.

**Question:** what conclusions are valid and what is missing?

**Hint:** JVM cache abstraction behavior was tested; Redis connectivity, serializers, keys, TTL, and multi-instance invalidation were not. Add Redis Testcontainers and backend assertions.

## 29. Checklist for reviewing database ↔ Redis integration tests

- [ ] PostgreSQL is authoritative; cache consistency SLA is explicitly defined.
- [ ] In-memory updates, DB flush, transaction commit, and Redis mutations are clearly distinguished.
- [ ] Redis `SET`/`DEL` is never treated as part of a PostgreSQL transaction.
- [ ] Never evict before commit while assuming readers never reload old data.
- [ ] With Spring Cache, advisor ordering, self-invocation, and transaction-aware config are verified.
- [ ] `@CacheEvict(beforeInvocation=true)` is not used carelessly on transactional writes.
- [ ] With `afterCommit`/events, rollbacks never publish uncommitted state.
- [ ] One clear key strategy exists; `CacheManager` and `RedisTemplate` never target mismatched namespaces.
- [ ] Tests use real PostgreSQL and Redis Testcontainers when protecting that boundary.
- [ ] Fixtures are committed and no test-managed transaction masks writer commits.
- [ ] Cache hits/misses, keys/TTL/serializers asserted against real backends.
- [ ] DB commit → invalidate → GET tested per consistency contract.
- [ ] Rollback tests and Redis outage fault-injection tests included.
- [ ] With concurrent reads on cache-aside, stale-repopulation races are tested.
- [ ] With version/generation fencing, out-of-order writes and Redis epoch recovery are tested.
- [ ] When durable invalidation is required, outbox/retry/ack and metrics are verified.
- [ ] With Kafka, consumer processing is verified—not just producer ACK.
- [ ] Negative caches are invalidated on successful CREATE.
- [ ] Multi-instance tests reflect shared Redis / near-cache topology.
- [ ] TTL is never presented as a strong consistency guarantee.
- [ ] Fixtures use isolated UUIDs/tenants without sharing static Redis keys.
- [ ] Cleanup removes only test-owned rows/keys; never `FLUSHDB`/`FLUSHALL` on shared containers.
- [ ] Container lifecycles match Spring TestContext caching.
- [ ] Async tests use bounded-deadline polling; concurrency tests use bounded barriers.
- [ ] CI reports discover all integration tests and capture useful logs/metrics.
- [ ] Failure analysis separates DB state, Redis state, HTTP responses, and commit timelines.
- [ ] Freshness is never inferred solely from "Redis delete was called".

## 30. Conclusion

**PostgreSQL COMMIT and Redis cache updates are transactionally and temporally independent events.** An altered Java entity, executed SQL, or completed `@Transactional` method body does not prove the database committed; even after DB commit, Redis may still hold old entries, evict late, or get overwritten with stale data by a slow reader.

Invalidating **after commit** usually beats premature invalidation, yet leaves staleness windows and post-commit failure modes. Spring Cache transaction awareness, explicit `afterCommit` hooks, and `@TransactionalEventListener` express relative ordering; transactional outboxes add durable retries across crashes. To prevent version regressions, add generation/version fencing or pick stronger read paths instead of merely increasing TTL.

To verify all of this, use **JUnit, Spring TestContext, and PostgreSQL/Redis Testcontainers**, inspect both datastores from appropriate connections/transactions, reproduce races deterministically with barriers, exercise real failure paths, isolate fixtures, and apply bounded polling for async processing. A valuable integration test proves not merely that "`DEL` was invoked", but **exactly which data readers observe, after which transaction, and at what point in time**—the foundation of a trustworthy CI test suite.
