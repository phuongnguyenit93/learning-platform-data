# TTL, Expiration, and Waiting Synchronization in Tests

> **Chapter:** Cache and Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson combines JUnit, Spring TestContext, Redis and PostgreSQL Testcontainers, fixtures, transactions, and data isolation to test cache behavior reliably in CI.

## Learning objectives

After this lesson, you will be able to:

1. Explain **TTL (time to live)**, logical expiration time, and Redis key deletion mechanics without treating an expiry timestamp as a precise callback.
2. Read and interpret `TTL`/`PTTL` results accurately: remaining lifetime, `-1` for no expiration, `-2` for nonexistent.
3. Distinguish **cache data TTL**, **time-to-idle**, **Redis connection/command timeouts**, **HTTP timeouts**, **convergence latency**, and **JUnit test deadlines**.
4. Configure TTL via Redis commands and `RedisCacheManager`; understand how `SET`, `EXPIRE`, `PERSIST`, cache hits, and `@CacheEvict` affect key lifecycles.
5. Write JUnit/Spring Boot integration tests running real Redis with Testcontainers, using `Awaitility` or bounded-deadline polling to verify expiration **without fixed `Thread.sleep` calls**.
6. Design **PostgreSQL → service → Redis cache** tests to observe hits, stale data within TTL, misses after expiration, and reloads from the authoritative source.
7. Control namespaces, cache pollution, context caching, races, timeout budgets, and failure reporting during parallel CI execution.
8. Identify boundaries that a TTL test **does not yet prove**: immediate consistency, validity across all Redis nodes, millisecond-exact expiration events, or downstream task completion.

## 1. Scenario: right data, yet the test still fails because of timing

Suppose `Catalog API` reads product prices from PostgreSQL and caches them in Redis for **5 seconds**:

```text
GET /catalog/BOOK-1/price
    -> CatalogController
    -> CachedPriceService
    -> Redis (cache-aside)
    -> PostgreSQL (on cache miss)
```

A realistic scenario:

1. First, the API reads price `1500` minor units from the database and caches it.
2. An admin updates the price to `2100` in the database.
3. Within the allowed TTL window, the API may continue returning the old price `1500` per cache-aside policy.
4. Once the cache entry expires, the next request reads the new price `2100`.

A hastily written test:

```java
priceService.priceMinor(sku); // Warm cache.
jdbc.update("UPDATE catalog_prices SET price_minor = 2100 WHERE sku = ?", sku);
Thread.sleep(5000);
assertThat(priceService.priceMinor(sku)).isEqualTo(2100L);
```

has at least four flaws:

- It is unclear when **TTL starts**: when the Java method begins, when the database query finishes, or when Redis processes the write command.
- `Thread.sleep(5000)` does not guarantee Redis processed the command, network latency, and scheduler variance align at that exact point; conversely, it slows down tests unnecessarily.
- If a Redis command timed out, the cache was evicted, or another test overwrote the same key, the outcome looks like "TTL expired" for the wrong reason.
- If the final call still returns the old price, we need to know whether the key still has TTL or the service returned wrong data from another cache.

**Principle:** tests should verify an **observable condition** within a **finite deadline**, rather than guessing exact durations with `sleep`.

## 2. TTL is a lifetime contract, not a callback timer

### 2.1. Redis stores an expiration timestamp

Redis can attach an expiration timestamp to a key. Once that timestamp passes, the key is considered expired. Redis uses **lazy expiration** when a key is accessed and **active expiration** to periodically purge expired keys.

Therefore, distinguish:

- **Logical expiration:** the key is no longer returned as valid data after the deadline.
- **Physical memory reclamation:** Redis may delete expired keys lazily or actively, not necessarily at the exact millisecond of the deadline.
- **Expiration notifications:** if keyspace notifications are enabled, an `expired` event reflects when Redis actually deletes the key, not an exact timer schedule for applications to rely on.

**For cache integration tests**, prioritize asking "Does `GET` still return data?" and "Does the service reload the price from the authoritative source?", rather than measuring "Was the key freed from memory at millisecond N?".

### 2.2. Relevant commands

```redis
SET it:sku:1 "1500" EX 5
TTL it:sku:1
PTTL it:sku:1
GET it:sku:1
PERSIST it:sku:1
DEL it:sku:1
```

These are Redis CLI examples; **never run these commands on a shared database** without owning the namespace.

| Command / option | Effect | Meaning in tests |
| --- | --- | --- |
| `SET key value EX seconds` | Writes value and sets TTL in seconds | After the command, key has an expiration |
| `SET key value PX milliseconds` | Writes value and sets TTL in milliseconds | Useful for short TTLs |
| `EXPIRE key seconds` | Sets/updates TTL on an existing key | Can reset the deadline |
| `PEXPIRE key milliseconds` | Sets TTL in milliseconds | Avoids second-level rounding |
| `EXPIREAT` / `PEXPIREAT` | Sets an absolute expiration timestamp | Requires understanding clocks and timestamp units |
| `TTL key` | Remaining lifetime in **seconds** | Unsuitable for millisecond precision checks |
| `PTTL key` | Remaining lifetime in **milliseconds** | Used for checking short TTLs and sentinels |
| `PERSIST key` | Removes expiration, keeps value | TTL becomes persistent (no expiry) |
| `DEL key` | Deletes key immediately | Distinct from natural expiration |
| `GETEX key EX ...` | Reads and updates expiration in one command | Basis for some time-to-idle strategies |
| `SET ... KEEPTTL` | Overwrites value while keeping existing TTL | Depends on Redis command/version support |

### 2.3. Special return values of `TTL` and `PTTL`

| Result | Meaning | How to interpret in tests |
| --- | --- | --- |
| **Non-negative** number | Remaining time in seconds or ms | Key has an expiration when Redis processed the command |
| `-1` | Key exists **with no expiration** | Entry may have been written without TTL, or `PERSIST` ran |
| `-2` | Key **does not exist** (including expired keys) | Right condition to assert cache entry vanished |
| `0` | Very little time left at that unit/resolution | Does not guarantee Redis has deleted the key yet |

Redis `TTL` returns seconds with rounding/resolution unsuitable for tight assertions. With a 2-second TTL, seeing `TTL=1` after a fraction of a second is normal. `PTTL` improves resolution, yet you still should **not** assert `PTTL == 2000` right after writing.

### 2.4. `PTTL` is not a "perfect clock"

Suppose a test writes with `PX 3000` and then reads `PTTL`:

```text
SET key value PX 3000
(network + Redis scheduling + client runtime)
PTTL key  -> may return 2992, 2920, 2400, ...
```

A better expectation is a **reasonable range** (for instance, greater than 0 and at most 3000 ms, when read promptly). Never assert exact 3000 ms, and never assume CI runners always respond under 10 ms.

## 3. Behaviors that easily alter TTL unexpectedly

### 3.1. Overwriting a value can drop the old TTL

In Redis, a standard `SET key newValue` **replaces the value and removes any existing expiration**, unless options to preserve TTL or set a new expiration are specified. Thus, a service that expects a 5-second TTL may leave keys living forever if another `SET` without TTL runs later.

```redis
SET it:price:1 "1500" EX 5
PTTL it:price:1
SET it:price:1 "2100"
PTTL it:price:1
```

The final `PTTL` may return `-1`. This scenario is worth testing whenever multiple code paths write the same key.

Conversely, commands that mutate values without replacing the key, such as `INCR` or `HSET`, may **preserve** the existing expiration per Redis semantics. Do not apply `SET` rules blindly to every Redis command; tests must reflect the exact commands used by the application.

### 3.2. Reading with `GET` does not automatically extend TTL

A standard `GET` cache hit **does not refresh TTL**. If a key is written at T0 with a 5s TTL, repeated reads at T1/T2/T3 do not make it "5 seconds from the last read".

That is the difference between:

- **Fixed time-to-live from write/refresh:** expires a fixed time after setting the entry.
- **Time-to-idle (TTI, sliding expiration):** expires after a period **without access**, when an implementation deliberately refreshes the deadline on reads.

Supported versions of Spring Data Redis provide TTI via commands such as `GETEX`, requiring a compatible Redis version and explicit configuration (e.g., `RedisCacheConfiguration.enableTimeToIdle()` where available). **Never assume Spring `@Cacheable` enables sliding expiration by default.**

### 3.3. TTL differs from eviction

A Redis key can vanish **before its TTL** due to:

- Explicit `DEL` or `@CacheEvict` by the application.
- Memory policy/`maxmemory` eviction under memory pressure.
- Another test cleaning the namespace or Redis restarting/resetting.
- Cache key serialization/prefix changes causing the application to look up a different key.

Hence, a cache miss **does not prove** TTL expired. To properly test TTL, use an isolated Redis environment and check TTL on a test-owned key.

### 3.4. Do not use keyspace notifications as a test clock

Redis keyspace notifications are not enabled by default in all setups; subscribers can miss notifications while disconnected, and `expired` events fire when Redis actually deletes the key. They do not offer durable event logs like Kafka.

If the goal is key expiration, poll `GET == null` / `PTTL == -2`. If the business goal is **executing a task at an exact due time**, use a proper durable scheduler/queue rather than treating Redis key expiration events as guaranteed delivery.

## 4. Five kinds of "wait times" that must never be confused

In integration tests spanning HTTP APIs, Redis, PostgreSQL, and sometimes Kafka, at least these clocks exist:

| Time type | Example | Expires a Redis key? |
| --- | --- | --- |
| **Cache TTL** | Cached price lives 5s | Yes, it is the entry's lifetime policy |
| **Client connect timeout** | Lettuce connects to Redis in max 1s | No; only bounds connection establishment |
| **Redis command/read timeout** | One GET/SET waits max 2s | No; only bounds waiting for a reply |
| **HTTP request timeout** | API must respond within 4s | No; may cancel the client-side request |
| **Test deadline** | Awaitility waits max 12s for condition | No; only bounds how long to wait for proof |
| **Downstream eventual consistency** | Outbox relay and consumer convergence | No; a separate workflow characteristic |

Tests easily mistake `spring.data.redis.timeout=2s` for "Redis cache entries have a 2s TTL". **Wrong:** that timeout property bounds Redis communication/operations (depending on client/version), not data lifetime.

### 4.1. Example time budget

Suppose cache TTL is 3s:

```text
Redis connect timeout:      1s
Redis command timeout:      2s
HTTP client timeout:        4s
Cache TTL:                  3s
Awaitility deadline:       10s
CI test task timeout:       > deadline + startup budget
```

These numbers are **design examples**, not a universal formula. Ensure the test deadline covers expiration, polling, network latency, and a few re-reads without waiting forever. Communication timeouts should stay short so infrastructure faults surface quickly instead of leaving tests hanging on an unreachable Redis.

Account for **container/context startup time** separately from expiration verification deadlines; if an `atMost` window covers container boot too tightly, it fails due to startup rather than TTL.

### 4.2. Timeouts and TTL are configured in different places

A Spring Boot test profile may look like:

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

**Note:** `spring.cache.redis.time-to-live` applies to the **conditionally auto-configured Spring Boot Redis CacheManager**. If the project defines its own `RedisCacheManager` bean with custom `cacheDefaults`, never assume this property overrides the custom bean's TTL.

`spring.data.redis.connect-timeout` and `spring.data.redis.timeout` are client settings in supported Spring Boot versions; connection pools, sockets, HTTP client timeouts, or broker timeouts may need separate settings.

## 5. Choose TTL by business needs, not test speed

TTL is a trade-off among **data freshness**, **database/upstream load**, **fault tolerance**, and **risk of showing stale data**.

| Data | Design direction | Why |
| --- | --- | --- |
| Reference display price | Short TTL per SLA plus invalidation on change | Brief update lag may be fine if the contract allows |
| Access permissions or token revocation | Be cautious with TTL; usually needs strong revocation/checks | Stale data can cause security breaches |
| Contested inventory | Never use cache as truth for stock deduction | Final decisions need transactions/locking at authoritative source |
| Rarely changing static catalog | Longer TTL or event-driven invalidation | Reduces source load |
| Negative cache (missing SKU) | Dedicated short TTL and explicit policy | Prevents hiding newly created items too long |
| Idempotency record | TTL aligned with replay window promised by contract | Premature expiry can cause duplicate side effects |
| Session/security state | TTL and idle expiration per session contract | Must test logout, refresh, and concurrent access |

**Do not** keep a multi-hour production TTL and force JUnit to `sleep` for hours. In test profiles, use a shorter TTL over the **exact same code path and config mechanism**; for reliable waiting, use bounded polling with appropriate margins.

### 5.1. TTL does not replace invalidation

If business rules demand updating prices **immediately after an admin edit**, a 5-second TTL alone still serves stale data for 5 seconds. You need `@CacheEvict`/`@CachePut` or invalidation events (and commit-race analysis). TTL is only a **safety net** for unrefreshed entries, never an immediate consistency guarantee.

### 5.2. Invalidation must align with transaction boundaries

Suppose a DB update and Redis delete happen:

```text
BEGIN DB TRANSACTION
UPDATE catalog_prices ...
DEL Redis cache key
ROLLBACK DB TRANSACTION
```

The cache was deleted, yet the database rolled back; the next read repopulates the old price. Conversely, if the key is deleted **before commit** and a concurrent reader repopulates from the old database state, after commit the cache can hold stale values again.

Therefore, design cache consistency intentionally: after-commit eviction, transactional events, outbox/invalidation events, versioned cache keys, or other mechanisms per requirements. Placing `@CacheEvict` and `@Transactional` on the same method **does not automatically guarantee** safe ordering across all AOP/advice setups.

## 6. Testing TTL in Redis Testcontainers: use `PTTL` and polling

### 6.1. Goals of a low-level test

On real Redis, the test must prove:

1. Key `it:ttl:{UUID}` is written with an expiration.
2. Initial `PTTL` is not `-1`.
3. Within the valid window, the key holds its value.
4. Past the deadline, `GET` no longer returns the key and `PTTL` returns `-2`.
5. Cleanup deletes only the test-created key.

This is a **Redis protocol** test; it does not yet prove `@Cacheable` or business services read the cache properly.

### 6.2. Why use Awaitility instead of `Thread.sleep`?

Wrong:

```java
redis.opsForValue().set(key, "marker", Duration.ofSeconds(3));
Thread.sleep(3000);
assertThat(redis.opsForValue().get(key)).isNull();
```

Better:

```java
redis.opsForValue().set(key, "marker", Duration.ofSeconds(3));

await().atMost(Duration.ofSeconds(8))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() ->
           assertThat(redis.opsForValue().get(key)).isNull());
```

Polling passes as soon as the condition holds without wasting extra time, and fails at the deadline if Redis never expires the key. **Never set the deadline shorter than TTL**: if TTL=3s and `atMost=2s`, the test is broken from the start. Avoid polling with read commands that refresh TTL as a side effect (such as `GETEX`) when testing fixed TTL.

## 7. Full integration test: Spring Cache → Redis + PostgreSQL

### 7.1. Assumed contract and schema

Spring Boot MVC/JDBC example with table:

```sql
-- V1__create_catalog_prices.sql
CREATE TABLE catalog_prices (
    sku         VARCHAR(100) PRIMARY KEY,
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

In the sample application:

- `CachedPriceReader.priceMinor(sku)` is annotated with `@Cacheable(cacheNames="catalogPrices")`.
- PostgreSQL is the authoritative source; a cache miss executes `SELECT`.
- Spring Cache uses `RedisCacheManager` with a 5-second TTL.
- The default cache key has the form `catalogPrices::{sku}` when prefix/key serializer are uncustomized.
- When the database is updated directly in the test, the cache **does not automatically know**; within TTL, reads may receive the old price. After expiration, reads reload from DB and repopulate the cache.

**This is a demo contract** to verify TTL/cache-aside behavior, not a recommendation for production to update prices directly without invalidation. In real applications, also test update paths with business-policy cache invalidation.

### 7.2. Example JUnit/Spring Boot test class

The example below uses Spring Boot 3.1+, Java 17+, Spring Data Redis/Lettuce, Spring Cache, Spring JDBC, Redis 7.x, PostgreSQL Testcontainers, and Awaitility. The schema must be created by the application's migrations before tests run.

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
            // First cache miss: reads PostgreSQL and writes Redis.
            assertThat(priceReader.priceMinor(sku))
                    .isEqualTo(1500L);

            Long ttlMs = redis.getExpire(
                    cacheKey, TimeUnit.MILLISECONDS);
            assertThat(ttlMs).isNotNull();
            assertThat(ttlMs).isBetween(1L, 5000L);

            // Mutate authoritative source WITHOUT invalidating:
            // intentionally verify stale data within fixed TTL.
            jdbc.update("""
                    UPDATE catalog_prices
                    SET price_minor = ?
                    WHERE sku = ?
                    """, 2100L, sku);

            assertThat(priceReader.priceMinor(sku))
                    .isEqualTo(1500L);

            // Poll business condition, never fixed sleep.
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
            // Never use FLUSHALL/FLUSHDB; clean up exact key/row only.
            redis.delete(cacheKey);
            jdbc.update("""
                    DELETE FROM catalog_prices WHERE sku = ?
                    """, sku);
        }
    }
}
```

### 7.3. Conditions for the example to work

- A real `@SpringBootApplication` in the project or matching `@SpringBootTest(classes=...)` configuration.
- PostgreSQL schema created by Flyway/Liquibase migrations before tests run. The test uses `JdbcTemplate` and the JDBC driver, not JPA.
- Redis client/spring-data-redis auto-configured by Spring Boot; `StringRedisTemplate` and `RedisConnectionFactory` present.
- `@EnableCaching` activates Spring Cache interception; `CachedPriceReader` must be invoked **through a Spring-managed bean**, not via `new CachedPriceReader(...)` or self-invocation on the same instance.
- The `RedisCacheManager` bean inside `CacheTestBeans` sets a 5s TTL for the demo. It may conflict with an existing `CacheManager` in the app; in a real repository, choose one authoritative config and adjust `@Import`/bean name/`@Primary` if needed—**never leave two ambiguous `CacheManager`s**.
- `@ServiceConnection` applies to the PostgreSQL container on supported Spring Boot versions, while the Redis `GenericContainer` uses `@DynamicPropertySource`. Containers must not expose fixed ports.
- If the project changes key prefixes or key serializers, `catalogPrices::` is no longer the real key. Tests should use the published `RedisCacheConfiguration` and key policy.
- `Long` values in default Spring Redis Cache may serialize using JDK serialization; the test avoids decoding raw bytes directly and instead checks the **Redis key**'s TTL and invokes the bean through the cache abstraction.
- The example disables the HTTP server (`webEnvironment=NONE`) because the target is **service → Redis → PostgreSQL**. To verify HTTP contracts too, add a `RANDOM_PORT` test targeting the real endpoint.

### 7.4. What exactly does the test prove?

| Step | Evidence obtained | Do not infer |
| --- | --- | --- |
| Redis `SET` + `PTTL > 0` | Key was assigned a real expiration | Key will be physically deleted at exactly 3,000 ms |
| `GET` returns `null`, `PTTL=-2` | Key no longer exists when observed | Reliable keyspace notifications exist |
| First `priceMinor` returns 1500 | Service can read and return price | Alone, does not prove cache hit |
| DB changes to 2100, service returns 1500 within TTL | Stale data was served from cache | TTL will always be exactly 5s in every environment |
| After deadline, service returns 2100 | Cache missed/reloaded and new PostgreSQL data took effect | Other DB updates are always reflected immediately |
| Exact key/row cleanup | Test fixture leaves behind neither its price nor its key | All state from other dependencies was cleaned |

**Flakiness note:** the assertion "still returns 1500 right after DB update" assumes the system does not pause **longer than 5s** between the two steps. On very slow CI, split into one cache-hit test with a longer TTL and one expiration test with a short TTL rather than increasing `Thread.sleep`. The example prioritizes illustrating the full journey and should be tuned to real CI timings.

### 7.5. Why use unique keys?

A Redis container can live across multiple test methods in the same class. If both methods used `catalogPrices::BOOK-1`, execution order could cause the second method to start with a cache hit from the first. Per-method UUIDs and `finally` cleanup reduce order dependencies, enable parallel CI runs, and keep request/fixture analysis clean.

## 8. TTL assertions: right conditions at the right time

### 8.1. Do not assert `TTL == N`

Avoid:

```java
redis.opsForValue().set(key, "value", Duration.ofSeconds(3));
assertThat(redis.getExpire(key)).isEqualTo(3L);
```

`TTL` in seconds may already have decremented; network/scheduling delays and Redis rounding easily fail exact assertions even when the system works. Prefer `PTTL`:

```java
Long ms = redis.getExpire(key, TimeUnit.MILLISECONDS);
assertThat(ms).isBetween(1L, 3000L);
```

If a test needs to prove **a TTL was set** while CI might suffer long pauses, use a longer setup TTL or assert the command/config independently instead of an overly tight time window.

### 8.2. Do not use `EXISTS` as proof of workflow completion

A key disappearing can result from expiration, explicit eviction, restart, or memory eviction. If a system stores order state in Redis, a vanished key does not prove a payment charge rolled back, a DB update committed, or a Kafka event was sent.

**Separate tests by concern:**

- Redis TTL behavior: observe `PTTL`/`GET`.
- Application cache behavior: assert values returned by beans/APIs against PostgreSQL.
- Transaction consistency: query the database after commit.
- Messaging: Kafka broker/consumer tests with correlation IDs and deadlines.

### 8.3. Polling verifies a converging condition

`Awaitility.await().untilAsserted(...)` retries the assertion until it passes or hits the deadline. Conditions should be:

- **Backed by real state**: key absent, new price returned, read model updated.
- **Idempotent on read**: never issue read commands with side effects like inadvertently refreshing TTL.
- **Bounded by a deadline** and a sensible poll interval.
- **Not swallowing infrastructure failures blindly**: if Redis is unreachable, report the infra failure rather than retrying forever.
- **Isolated by unique keys** so other tests' entries are never observed.

Specifically, if every poll calls a method that **rewrites the cache with a fresh TTL**, "key must expire" may never hold. Expiration tests should poll `GET`/`PTTL` rather than calling a self-repopulating method—unless the goal is specifically observing the **business value** after reload.

### 8.4. Do not use a fake clock to fast-forward real Redis

`Clock.fixed(...)` or `Clock.offset(...)` in Java can control **business time** read by application code. However, the Redis server has **its own clock and expiration engine**; changing `Clock` in the JVM will not advance Redis `PTTL` toward 0.

To fast-test Java time policies, use a fake `Clock` in unit tests. To prove **real Redis** expiration, let Redis run with a real TTL and bounded-deadline polling. This is an essential boundary between logic tests and integration tests.

## 9. Absolute TTL, sliding TTL, and cache refresh

### 9.1. Fixed TTL

The example `cacheManager` sets a 5s TTL on write. Normal cache hits do not reset that timer. Valid timeline:

```text
T0       cache miss -> SET price=1500, TTL=5s
T0+1s    cache hit -> 1500, ~4s TTL remaining
T0+3s    cache hit -> 1500, ~2s TTL remaining
T0+5s    key expires logically
T0+5.1s  cache miss -> query DB, SET new value TTL=5s
```

These timestamps are **illustrative**, not assertions down to 100 ms.

### 9.2. Sliding expiration (TTI)

If a system requires "sessions live 30 minutes from last activity", a fixed TTL is insufficient. Expiration must be explicitly extended upon valid activity:

```text
T0       SET session, TTL=30m
T0+20m   GETEX session EX 30m -> new deadline T0+50m
T0+40m   GETEX session EX 30m -> new deadline T0+70m
```

A TTI integration test must assert:

1. Reads go through the **TTL-refreshing code path**, not a plain `GET` while implicitly assuming TTI.
2. `PTTL` increases again after access (within an allowed range), never demanding exact 30 minutes.
3. With no access for long enough, the entry expires.
4. If another code path reads without refreshing, tests reflect that intentional policy.

**Caution:** not every cache suits sliding expiration; under steady traffic, hot keys can survive indefinitely. Data requiring strict absolute expiration needs an additional hard deadline.

### 9.3. TTL refresh after cache put

Many cache abstractions reset TTL when `put` is called. If a service frequently reads and rewrites the same key, TTL can **keep extending via writes**, even though plain reads do not refresh it.

Tests should cover **read-only hit**, **cache put/refresh**, and **evict** paths separately whenever the business contract relies on them.

## 10. Handling stale cache when data changes

### 10.1. Cache-aside does not guarantee immediate read-your-writes

`@Cacheable` on a read method creates cache entries. If an admin updates PostgreSQL directly via JDBC or a code path skips key invalidation:

```text
DB price=1500; Redis price=1500
DB price=2100; Redis price=1500 (still within TTL)
GET price      -> may return 1500
Redis expired  -> GET price loads 2100 from DB
```

Depending on product SLA, this stale window may be **acceptable** or a severe bug. TTL tests must reflect the **freshness contract**, never assuming every cache requires instant updates.

### 10.2. Invalidation after updates

If requirements state "after updating a price, subsequent requests must see the new price", design the scenario:

1. Warm the initial price in cache.
2. Call the **real update API** (not only out-of-band DB updates).
3. Wait for transaction commit and the designed evict/invalidation action.
4. Call the GET API over real HTTP.
5. Assert the new price and DB state.
6. If invalidation is asynchronous via Kafka, use bounded polling and correlation IDs—never expect immediate eviction upon HTTP update return unless promised by contract.

Adding `@CacheEvict(cacheNames="catalogPrices", key="#p0")` can help, provided the method runs through the Spring proxy and evict/commit ordering is right. Do not assume `@CacheEvict` called inside the same class (self-invocation) is intercepted by AOP.

### 10.3. Cache stampede after expiration

When a very popular key expires, many concurrent requests can miss together and hit PostgreSQL, causing a **cache stampede**. A concurrency test can:

- Put a unique SKU cache key and let its TTL expire.
- Send N concurrent requests via HTTP/bean.
- Assert every response has the **right price**, with no mixed prices/IDs.
- Measure DB accesses via metrics/test probes if request coalescing is required.
- Verify no overselling or transaction violations occur if operations go beyond reads.

`@Cacheable(sync=true)` can reduce duplicate loads depending on provider and support conditions, yet does not prove distributed locking across **multiple instances/pods**. If the business demands cluster-wide single-flight, design and test at that exact boundary.

## 11. HTTP ↔ cache ↔ database: layered integration testing

| Scope | Tools | What it proves | What it does not prove |
| --- | --- | --- | --- |
| Redis primitives | `StringRedisTemplate` + Redis Testcontainers | `SET`/`PTTL`/`GET`/expire commands work | Spring Cache keys/serialization are right |
| Spring Cache → Redis | `@Cacheable` + `RedisCacheManager` + real Redis | Hit/miss/TTL on Spring beans | HTTP request mapping or business transactions |
| Service → DB → Redis | JDBC/JPA + PostgreSQL and Redis Testcontainers | Authoritative source and cache consistency per policy | Real embedded HTTP server |
| API → service → DB/cache | `@SpringBootTest(RANDOM_PORT)` + HTTP client + containers | HTTP, persistence, and cache through real server | Production ingress/TLS/browser |
| Event-driven invalidation | Outbox + Kafka Testcontainers + consumer | Event reaches consumer and cache is deleted/refreshed | All other downstream services if unobserved |
| Multi-instance cache coherence | Multiple app instances + shared Redis | Cross-instance races/freshness | Other regions/clusters if topologies differ |

A `@SpringBootTest(webEnvironment=NONE)` test is still a **real** integration test if the service calls real Redis and PostgreSQL. Yet when verifying HTTP contracts, send requests via `MockMvc`/`WebTestClient` or a `RANDOM_PORT` server matching the boundary.

### 11.1. HTTP response choices when Redis fails

If Redis is purely a cache, some apps fall back to DB on Redis timeouts. Tests should then verify:

- Redis is disconnected/timed out in a controlled manner.
- The API returns **right data from DB** or clear policy errors—never wrong/expired prices.
- Redis timeouts do not exceed the overall HTTP deadline.
- Retries do not trigger duplicate business side effects.
- Once Redis recovers, the cache repopulates cleanly.

There is no universal rule like "Redis down always returns 503" or "always fall back to DB". The choice depends on availability, consistency, load shedding, and security requirements.

## 12. Negative tests: timeouts and errors must not be masked by TTL

### 12.1. Redis command timeout differs from key expiration

Both can trigger cache misses in the app, yet their causes differ fundamentally:

```text
A. Key expired:
   Redis returns NIL/nonexistent; DB can be queried.

B. Redis timeout:
   Client received no answer from Redis;
   must not assume the key expired.
```

A cache implementation may fall back to DB in B or raise an error, depending on policy. Tests must **classify exceptions** and verify response/error contracts.

### 12.2. Controlled fault injection

In a dedicated Testcontainers setup, teams can insert a network proxy like Toxiproxy or a fault-injection layer to simulate high latency or dropped links between app and Redis. Benefits:

- Avoids killing containers shared by other running tests.
- Creates reproducible, deadline-bounded faults.
- Tests Redis connection timeouts, command timeouts, and recovery.

This is a **different test from TTL expiration**. Never restart a container solely to force a cache miss and then claim TTL works.

### 12.3. HTTP timeout does not undo committed side effects

If an HTTP client times out while the app is updating DB and cache, the DB transaction may commit before or during the timeout. You need idempotency keys, state queries after responses/timeouts, and explicit retry policies. Cache TTL is never a rollback mechanism for business transactions.

## 13. Time-related Redis situations easily overlooked

### 13.1. Accidental `TTL=-1`

A key still existing with `PTTL=-1` can be a bug when every cache entry must live at most 5s. Causes include code paths writing `SET` without `EX`/`PX`, `PERSIST`, or a different `CacheManager`.

**Test:** with a unique key, go through the exact cache-write path and assert a positive TTL—do not merely check that a read returns the right price.

### 13.2. `TTL=-2` immediately after write

Possible causes: TTL set to 0/negative, key evicted/deleted, serializer producing a different key, or write path never invoked. Before raising timeouts, check:

- Cache name/key prefix and key serializer.
- Executed Redis command and effective TTL property.
- Redis host/port/database index and namespace.
- Whether transaction/cache AOP actually executed.
- Whether another test or background worker deleted the same key.

### 13.3. TTL changes after reads

If TTL increases on every `GET`, the code path may be calling `GETEX`/refresh, or `@CachePut`/reload logic is writing. That is not pure fixed TTL; tests must distinguish TTI from refresh-by-write.

### 13.4. Redis key expired, yet API keeps returning old price

Possible causes:

- An in-memory L1 cache inside the app.
- Another `CacheManager` or local Caffeine cache sitting in front of Redis.
- DB has not committed the new price or the service reads a lagging replica.
- API/cache key resolves a different SKU version.
- An HTTP response cache or gateway holds the old response.

So when Redis `PTTL=-2` passes yet the business response stays stale, inspect the **entire read path** rather than blaming Redis TTL alone.

### 13.5. Redis client retries after timeout

If a Redis command times out and the client retries automatically, latency and side effects can diverge from assumptions. For writes/idempotency commands, retries may alter TTLs or rewrite values. Tests should verify retry policies, command idempotency, and total deadlines rather than looking at individual timeout properties alone.

## 14. Synchronizing waits in parallel tests and CI

### 14.1. A generous yet finite deadline

For a 3s TTL key, for example:

```text
0 ms      SET key
0–500 ms  assert key exists and PTTL is positive
0–9000ms  poll GET/PTTL, wait for key absence
9000 ms   fail with diagnostics if condition not met
```

This is **illustrative only**, not a promise that runtime always stays within 500 ms. If CI can pause for long stretches, use longer TTLs when verifying initial post-write state and keep a dedicated test for expiration. When choosing poll intervals, do not poll Redis every 1 ms and create unnecessary load; 50–200 ms usually works well for multi-second TTLs.

### 14.2. Never share cache keys across tests

Use `it:ttl:{UUID}` or `catalogPrices::{UUID}`, deleting only test-created keys. If the entire suite shares one Redis container, avoid:

- `FLUSHDB`/`FLUSHALL` in `@AfterEach`.
- Reusing key `BOOK-1` across unrelated tests.
- One test verifying fixed TTL while another refreshes the same key's TTL.
- Wiping the Redis database while parallel tests are running.

To genuinely prove multi-tenant behavior, namespaces must live in the **application's own key policy**, not merely in test-substituted keys.

### 14.3. Spring context lifecycle and Testcontainers

`static @Container` fields in JUnit are usually managed per test class. Spring TestContext may cache contexts longer, leaving cached `RedisConnectionFactory` or datasource beans pointing to a stopped container from another class.

Ways to handle this:

- `@DirtiesContext(AFTER_CLASS)` when containers are class-scoped, accepting context recreation cost.
- Suite-wide shared containers with explicit lifecycles plus namespace/DB isolation.
- Avoid reusing a context with dynamic properties targeting a new Redis instance if old connection factory beans were not rebuilt.

### 14.4. Redis Testcontainers must be ready before properties bind

With `@DynamicPropertySource`, suppliers read `redisContainer.getMappedPort(6379)` when Spring creates the connection factory. Containers must start in the right lifecycle via proper Testcontainers JUnit extension/Boot orchestration. Never read mapped ports before startup or hardcode `localhost:6379` in CI.

### 14.5. Do not misuse virtual time

Reactor's `StepVerifier.withVirtualTime` and fake `Clock` instances are helpful for testing operators or deadlines in **Java logic**. They **do not advance the clock of the Redis server** running in a container. Combining virtual time with real Redis expiration while expecting keys to vanish immediately is an anti-pattern.

### 14.6. Diagnostic-friendly failure reports

When a TTL test fails, reports should include:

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

Never print passwords, authorization tokens, PII, or full user payloads. `PTTL` is a **snapshot at log time**, not at test start.

## 15. Exercise: TTL of the Enrollment read model

**Context:** `Enrollment API` writes PostgreSQL and an outbox, and a Kafka consumer updates a read model; `GET /enrollments/{id}/summary` caches the summary in Redis for 4 seconds. When an instructor changes course status, the consumer can invalidate the key via events, while TTL also serves as a safety net.

### 15.1. Mandatory scenarios

| Case | Action | Evidence |
| --- | --- | --- |
| R01 — initial cache miss | First GET summary | DB/read model queried, Redis key has positive PTTL |
| R02 — cache hit | Second GET before TTL | Accurate value and skips source read if policy requires |
| R03 — fixed TTL expiration | No access/refresh long enough | GET key returns null, PTTL=-2; API reloads |
| R04 — DB changes without cache invalidation | Update authoritative state | Within TTL may stay stale per policy; after expiry receives new price/state |
| R05 — invalidation event | Publish/consume event with correlation ID | Key evicted/refreshed per contract, API returns new state |
| R06 — event replay | Re-deliver event | No wrong side effects or infinite TTL extension |
| R07 — Redis unreachable | Fault injection on isolated Redis | API falls back / returns 503 per contract within HTTP deadline |
| R08 — two parallel tests | Two distinct enrollment IDs and cache keys | No state mixing, independent cleanup |
| R09 — TTI if enabled | Intentional reads between intervals | PTTL refreshes; key expires once truly idle |
| R10 — key written missing TTL | Code path uses SET without expiry | PTTL=-1 detected; must not pass |

### 15.2. Hands-on tasks

1. Use Redis Testcontainers, PostgreSQL Testcontainers, and Kafka Testcontainers if scope includes real consumers.
2. Declare TTL in Spring `CacheManager`; ensure calls traverse real Spring proxies.
3. Generate isolated `enrollmentId`, cache keys, and correlation IDs per test.
4. For expiration scenarios, use `PTTL` with `Awaitility`; never assert TTL equals an exact millisecond count.
5. For invalidation events, verify **two conditions**: the event was consumed and the summary reflects the new state. A vanished key alone does not prove the consumer business handler completed.
6. For Redis connection failures, set explicit command/HTTP timeouts and deadlines, separating Redis failures from PostgreSQL/Kafka failures.
7. Clean up exact keys/rows/topics owned by the test without flushing all of Redis.
8. Explicitly distinguish outcomes caused by **TTL expiration** vs. **explicit eviction**.

### 15.3. Core assertion starter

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

This snippet is an **illustrative method body** for a standalone Redis key; it does not yet prove Spring Cache or the Enrollment API. Add integration tests calling the real endpoint, checking PostgreSQL/read models, and enforcing the application's actual key policy.

### 15.4. Self-assessment questions

1. **How does `PTTL=-1` differ from `PTTL=-2`?** `-1`: key exists with no expiration; `-2`: key does not exist.
2. **Does `GET` automatically renew TTL?** No, unless code explicitly uses a TTI command/mechanism or rewrites the key.
3. **Why is a key still occupying memory past its deadline not necessarily a bug?** Redis uses lazy/active expiration; what matters is validity when accessed.
4. **Does `spring.data.redis.timeout=2s` set a 2s TTL?** No; it sets the Redis communication timeout.
5. **Does `Thread.sleep(ttl)` guarantee stable expiration tests?** No; use conditional polling with a bounded deadline.
6. **Does `@Cacheable` auto-update when DB changes?** No; TTL or invalidation/refresh per policy is required.
7. **Does a vanished key prove expiration?** Not necessarily; it could be explicit eviction, Redis restart, or memory eviction.
8. **Does shifting Java's `Clock` immediately expire Redis keys?** No; the Redis server uses its own clock.
9. **Why can TTI keep hot keys alive indefinitely?** Because every read can extend expiration.
10. **Why does an outbox row not prove a cache consumer has invalidated the key?** Because the relay, broker, and consumer are separate asynchronous boundaries.

## 16. Checklist before finalizing Redis TTL integration tests

- [ ] I know the application's key format, cache prefix, serializer, and Redis database index.
- [ ] TTL is configured in the right place: Redis commands or `RedisCacheManager`, not confused with client command timeouts.
- [ ] I understand `TTL` in seconds, `PTTL` in milliseconds, and `-1`/`-2` sentinels.
- [ ] I never assert `PTTL` equals its exact initial value when network/scheduling delays exist.
- [ ] I verify keys exist during the valid window and stop being returned past expiration within a deadline.
- [ ] I distinguish fixed TTL, TTI, refresh-by-write, explicit eviction, and memory eviction.
- [ ] Polling reads state idempotently without accidentally extending TTL via `GETEX`/puts.
- [ ] Tests use real Redis via Testcontainers, never mocking `RedisTemplate` when testing Redis expiration.
- [ ] For Spring Cache tests, `@Cacheable` is called via Spring-managed proxies and the right `CacheManager`.
- [ ] For freshness tests, I compare outputs against authoritative PostgreSQL state or an independent oracle.
- [ ] I do not treat a missing Redis key as proof that a DB commit or Kafka consumer finished.
- [ ] I use unique business keys/UUIDs per invocation, avoiding test-order dependencies.
- [ ] Cleanup removes only test-owned keys/rows, avoiding `FLUSHDB`/`FLUSHALL` on shared instances.
- [ ] Test timeout budgets cover TTL, command latency, polling, and CI overhead without hanging forever.
- [ ] Connection/command timeouts enforce fail-fast policies and remain distinct from TTL.
- [ ] Under Redis fault injection, I test fallback/error contracts instead of claiming "cache expired".
- [ ] For async invalidation via messaging, I await consumers/read models using deadlines and correlation IDs.
- [ ] I do not use Java fake `Clock` or Reactor virtual time expecting real Redis clocks to advance.
- [ ] Spring TestContext caching and container lifecycles align; mapped ports are never hardcoded.
- [ ] CI failures report safe cache keys, configured TTL, observed PTTL, expected/actual values, and DB state.
- [ ] Never log secrets, tokens, session data, or personal information.
- [ ] Reports state the exact verified boundary: Redis TTL, Spring Cache, service→DB, or API/messaging.

## Key takeaways

**TTL** defines the validity window of a cache entry, whereas **expiration** in Redis ensures expired entries are no longer served past their deadline; physical memory deletion and keyspace notifications are not exact callback schedules. `TTL`/`PTTL` give useful signals yet rely on `-1`/`-2` sentinels and observation timing. Tests must avoid brittle `Thread.sleep` waits and never confuse cache TTL with Redis command timeouts or HTTP timeouts. Combine **Redis Testcontainers, real PostgreSQL, Spring Cache, JUnit, and bounded-deadline polling** to prove keys expire, stale data is bounded to the allowed window, caches reload on expiry, and final business state stays right. With isolated namespaces, owned cleanup, and explicit timeout budgets, TTL integration tests remain reliable across retries and parallel CI runs.
