# Cache Invalidation When the Source Data Changes

## 1. Why can a cache that was right yesterday be wrong right after an update?

A Spring Boot service reads the `products` table in PostgreSQL, caches the result in Redis, and serves it via `GET /products/{sku}`. Caching cuts query counts and latency. Yet when `PUT /products/{sku}/price` updates a price, the system holds two copies of the data: the **source of truth in PostgreSQL** and an **optimized read copy in Redis**.

Example:

~~~text
10:00:00  PostgreSQL: SKU-1, priceMinor=10000
10:00:01  GET /products/SKU-1 -> cache miss -> DB 10000 -> Redis 10000
10:00:02  PUT /products/SKU-1/price -> DB commit 12000
10:00:03  GET /products/SKU-1 -> Redis still 10000?
~~~

Without an invalidation policy, HTTP still returns 200 with an outdated price. A test asserting only that PUT returns `204 No Content` or checking the DB holds the new price **is not enough**: it must prove subsequent reads observe the price matching the system's consistency guarantee.

The lesson **"Cache Invalidation When the Source Data Changes"** belongs to the **Cache and Redis** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The learning scope covers designing integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies—practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build dependable CI suites. In this lesson, PostgreSQL is the source of truth and Redis runs as a real dependency inside Testcontainers. Where Kafka or HTTP clients appear, we explicitly isolate which boundary is verified separately.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish **cache-aside**, write-through, write-behind, TTL, and event-driven invalidation.
2. Define when cache entries must be deleted or updated relative to **commit**, **rollback**, **delete**, and out-of-band source mutations.
3. Use Spring Cache with `@Cacheable` and **after-commit** cache eviction rather than evicting before a transaction finishes.
4. Design Redis keys scoped by SKU/tenant/filter, and handle cached nulls, list caches, and serialization.
5. Write JUnit + Spring Boot + PostgreSQL/Redis Testcontainers tests covering read misses, cache hits, committed updates, rollbacks, and external writes.
6. Recognize races where stale values re-enter cache, cache stampedes, and cross-service event propagation failures.
7. Separate evidence from DB/Redis integration tests from stronger consistency guarantees requiring versioning, outboxes, or transaction policies.
8. Isolate fixtures/cache keys and clean up cleanly so suites run independently and in parallel in CI.

## 2. Defining data boundaries clearly

In our example, a Product has `sku`, `priceMinor`, `stock`, and `version`. PostgreSQL holds canonical data; Redis holds a read-optimized snapshot.

| Component | Role | Properties to verify |
| --- | --- | --- |
| PostgreSQL `products` | **Source of truth** | Writes take effect only after commit; rollbacks leave source unchanged |
| Spring write service | Executes commands and transactions | Enforces rules, updates the right row, emits change signals at the right time |
| Spring read service | Reads from cache or DB | Cache misses read DB accurately; cache hits return stored snapshots |
| Redis | Secondary volatile/expiring data | Never treated as final arbiter for critical business decisions without a consistency policy |
| API controller | Exposes HTTP contract | Returns right payload post-update within consistency SLA |
| Kafka/outbox (if any) | Propagates changes to other consumers | Never equate DB commit with message delivery |
| External consumers/ETLs | May mutate source data | Must participate in invalidation if sharing the cache |

Choosing the **source of truth** is a domain decision. Redis may serve as primary datastore elsewhere; under PostgreSQL cache-aside here, the cache **must never overwrite** the database back to an old value simply because a cached copy exists.

### "Fresh data" must be defined relative to time

Two distinct commitments:

- **Read-after-write along a post-commit request path:** once PUT succeeds, an immediate GET must observe the new price. This is a strong commitment; asynchronous invalidation does not always satisfy it.
- **Bounded eventual consistency:** the cache may stay stale after commit for a bounded window—until an event is processed or TTL expires. When choosing this tier, publish the allowed threshold, retry policy, and measurement method.

Never call a system broadly "consistent" without specifying **who reads**, **after which event**, **within what time bound**, and **along which write paths**.

## 3. What operation is cache invalidation?

**Invalidation** usually means rendering the current cache entry unusable, such as deleting the Redis key. The next read misses and loads from PostgreSQL. **Refreshing/updating cache** replaces the cached value directly with the new version.

~~~mermaid
flowchart LR
    C["HTTP GET"] --> Q["ProductQueryService"]
    Q --> R[("Redis cache")]
    R -->|"hit"| Q
    R -. "miss" .-> D[("PostgreSQL products")]
    D -->|"new ProductView"| Q
    Q -->|"set with TTL"| R
    Q --> C
    W["HTTP PUT"] --> S["ProductCommandService"]
    S -->|"transaction commit"| D
    S -->|"after commit"| E["Evict/refresh product key"]
    E --> R
~~~

There are two independent requirements:

1. **Do not serve data staler than the contract allows** after the source changes.
2. **Do not delete/write cache values at the wrong moment**, which corrupts tests, causes needless DB load, or reloads uncommitted data.

With delete-based invalidation, losing a cache entry normally only slows down the next query; yet failed Redis deletes remain real operational faults: if Redis fails to delete a key, the stale entry can survive until TTL.

## 4. Comparing strategies

| Strategy | Read path | Write path | Strengths | Risks to test |
| --- | --- | --- | --- | --- |
| **Cache-aside** | Cache miss → DB → populate cache | Write DB then evict cache | Simple for read-heavy workloads | Read-miss/writer races, eviction failures |
| **Write-through** | Reads cache/DB by design | Writes DB and updates cache in workflow | Fresh cache immediately when both succeed | No default atomic distributed DB–Redis transaction |
| **Write-behind** | Usually reads cache first | Writes cache, flushes DB asynchronously | Can lower write latency | Data loss, ordering, retries, durability if cache dies |
| **TTL-only** | Misses after expiration | No active deletion | Simple; bounded lifetime if TTL is enforced | Stale reads up to TTL; never guarantees read-after-write |
| **Event-driven** | Readers use cache | Source emits event → consumers invalidate | Scales across multiple services | Event lag, crashes/ordering, duplicates, DLQs |
| **Versioned keys** | Cache keyed by version | Source version bumps → new key | Reduces risk of reusing old values | Readers must learn the new version reliably |

No single strategy automatically fits every domain. Catalog display prices may tolerate brief staleness; wallet balances, credit limits, or quotas demand stricter consistency and often **should not rely on an unsynchronized cache for authoritative checks**.

### Decision axes

When designing tests, answer:

- Do price updates originate **solely from this service**, or also from admin SQL, batch imports, and other services?
- Does the API promise an immediate GET after PUT sees the new price, or allow a few seconds of lag?
- If Redis disconnects after DB commit, should PUT fail or succeed and repair later?
- How many caches depend on a product: `productBySku`, `productsByCategory`, search results, aggregate reports?
- Is there an in-process JVM L1 cache (e.g., Caffeine) alongside Redis L2?
- Do cached entries have matching versions, TTLs, schemas, and namespaces?

## 5. Invalidating before commit, after commit, and on rollback differ

Consider a transaction updating `products.price_minor`.

~~~mermaid
sequenceDiagram
    actor Client
    participant API as Spring API
    participant TX as ProductCommandService TX
    participant DB as PostgreSQL
    participant Redis as Redis cache
    Client->>API: PUT price=12000
    API->>TX: changePrice
    TX->>DB: UPDATE products
    Note over TX,DB: Change not yet committed
    TX->>DB: COMMIT
    DB-->>TX: Commit succeeded
    TX->>Redis: Evict productBySku[SKU-1]
    TX-->>API: Succeeded
    API-->>Client: 204
    Client->>API: GET /products/SKU-1
    API->>Redis: GET key
    Redis-->>API: miss
    API->>DB: SELECT SKU-1
    DB-->>API: price=12000
    API-->>Client: 200, price=12000
~~~

**Desired goal:** invalidate only after the source data has committed successfully. If the transaction rolls back, the old cached price still matches the DB.

### 5.1. Why is deleting cache before commit dangerous?

Concrete scenario:

~~~text
T1: UPDATE price=12000 (uncommitted)
T1: DEL cache key
T2: GET -> cache miss -> SELECT DB -> reads old price=10000
T2: SET cache key=10000
T1: COMMIT price=12000
Outcome: Redis holds 10000 again even though DB is 12000.
~~~

Moving eviction after commit **eliminates that specific failure order**, though it does not eliminate all races (see section 15). A test verifying only that the cache was deleted "at some point" is insufficient.

### 5.2. @CacheEvict and @Transactional do not clarify ordering on their own

A tempting pattern:

~~~java
@Transactional
@CacheEvict(cacheNames = "productBySku", key = "#p0")
public void changePrice(String sku, long newPrice) {
    jdbc.update(
        "UPDATE products SET price_minor=? WHERE sku=?",
        newPrice, sku
    );
}
~~~

**Never claim unconditionally that this always evicts after database commit.** Ordering between caching advice and transaction advice depends on proxy/advisor precedence, configuration, and invocation style. Furthermore, bypassing the proxy (self-invocation) can skip the annotations altogether.

In this lesson, we emit a change signal **inside the transaction** and handle it in a listener **after commit** (`@TransactionalEventListener`). That solves in-process ordering, yet **does not guarantee event durability if the process crashes**.

### 5.3. Rollback tests must assert both the source and the cache

When a method writes to DB and throws an exception to roll back:

- DB still retains the old price.
- The `AFTER_COMMIT` listener never runs.
- Redis retains the valid old entry.
- No `ProductChanged` message is emitted if using an outbox inside the same transaction.

A test asserting only the exception while skipping post-rollback DB and cache checks can miss premature cache deletion bugs.

## 6. Product example: schema and contract

Suppose Spring Boot exposes a product API:

~~~text
GET /products/{sku}
→ 200 {"sku":"SKU-1","priceMinor":10000,"stock":5,"version":0}

PUT /products/{sku}/price
Content-Type: application/json
{"priceMinor":12000}
→ 204 No Content

GET /products/{sku}
→ 200 {"sku":"SKU-1","priceMinor":12000,"stock":5,"version":1}
~~~

This is an **assumed API** for practice. Real projects may use different endpoints/DTOs, require authentication/authorization, and enforce optimistic locking/ETags per contract.

A PostgreSQL migration creates the table:

~~~sql
CREATE TABLE products (
    sku VARCHAR(100) PRIMARY KEY,
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_products_version ON products(version);
~~~

Here, `version` increments on every price write. **Do not** assume `version` already enforces optimistic locking: the SQL update below lacks `WHERE version = ?`. If two concurrent writers must prevent lost updates, add the version predicate and check affected row counts or use explicit locking.

### Chosen cache key

Cache name: `productBySku`. Logical key for `@Cacheable` is SKU, e.g. `"SKU-1"`. `RedisCacheManager` may generate a physical key with a namespace/cache-name prefix such as `productBySku::SKU-1` depending on configuration.

Tests should interact via `CacheManager.getCache("productBySku")` rather than hardcoding raw Redis byte keys. Physical keys, serialization, prefixes, and TTLs vary with configuration.

### Cached values must be serializable

Example Java record:

~~~java
import java.io.Serializable;

public record ProductView(
    String sku,
    long priceMinor,
    int stock,
    long version
) implements Serializable {
    private static final long serialVersionUID = 1L;
}
~~~

With default `RedisCacheManager` configurations using Java serialization for values in some Spring Data Redis setups, the record must support serialization as above. Many apps configure JSON serializers with explicit types and versions; never assume cached payloads from older releases deserialize cleanly in newer ones. Java native serialization should not be treated as a public interchange format or exposed to untrusted input.

## 7. Spring Cache: keeping a real query bean and reading from Redis

Enable cache abstraction in a Spring-managed configuration:

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class ProductCacheConfiguration {}
~~~

Read service using `@Cacheable`:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductQueryService {

    private final JdbcTemplate jdbc;

    public ProductQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "productBySku", key = "#p0")
    @Transactional(readOnly = true)
    public ProductView get(String sku) {
        return jdbc.queryForObject(
            """
            SELECT sku, price_minor, stock, version
            FROM products
            WHERE sku = ?
            """,
            (rs, rowNum) -> new ProductView(
                rs.getString("sku"),
                rs.getLong("price_minor"),
                rs.getInt("stock"),
                rs.getLong("version")
            ),
            sku
        );
    }
}
~~~

Notes:

- `#p0` references the first argument regardless of whether Java preserves the `sku` parameter name.
- On a cache hit, Spring Cache returns `ProductView` from Redis without running the JDBC method. That is the behavior to verify.
- Calls must go through the Spring-managed **proxy**. Calling `this.get(sku)` inside the same bean normally bypasses Spring AOP caching.
- `@Transactional(readOnly=true)` does not enroll Redis into the transaction; DB reads and cache population have separate lifecycles.
- Missing rows throw an exception (typically `EmptyResultDataAccessException`); this pattern **does not** negative-cache `null`.
- In this example, the cache does not depend on user/tenant. For tenant-scoped data, the key must include the verified tenant, not SKU alone (see section 14).

## 8. Spring transactions: writing the source and publishing an internal event

The command service writes only to PostgreSQL; on success, it publishes an application event **inside the transaction**. The transactional listener receives it **after commit**.

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductChanged(String sku) {}

@Service
public class ProductCommandService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void changePrice(String sku, long newPriceMinor) {
        if (newPriceMinor < 0) {
            throw new IllegalArgumentException(
                "Price must be non-negative"
            );
        }

        int changed = jdbc.update(
            """
            UPDATE products
            SET price_minor = ?, version = version + 1
            WHERE sku = ?
            """,
            newPriceMinor, sku
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Product not found or update failed"
            );
        }

        events.publishEvent(new ProductChanged(sku));
    }

    // Separate method to test rollback; invoke through real Spring bean.
    @Transactional
    public void changePriceThenFail(
            String sku, long newPriceMinor) {

        jdbc.update(
            """
            UPDATE products
            SET price_minor = ?, version = version + 1
            WHERE sku = ?
            """,
            newPriceMinor, sku
        );

        events.publishEvent(new ProductChanged(sku));

        throw new IllegalStateException("forced rollback");
    }
}
~~~

`ProductChanged` here is an **in-process application event**, not a Kafka event, and **not durable** across process crashes. If the command throws before commit, the transaction rolls back and the `AFTER_COMMIT` listener never runs.

### Watch out for write paths outside the service

If a cron job, CSV import, or another service runs SQL `UPDATE products` directly, it **does not** invoke `ProductCommandService.changePrice` and emits no `ProductChanged` event through this publisher. Redis can then keep the old price until TTL expires. Inventory all paths mutating the source of truth or design system-wide CDC/outbox/invalidation if required.

## 9. Post-commit invalidation listener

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

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productBySku");

        if (cache == null) {
            throw new IllegalStateException(
                "Missing cache productBySku"
            );
        }

        cache.evict(event.sku());
    }
}
~~~

When published inside a proxy-managed Spring transaction, the listener runs at the `AFTER_COMMIT` phase. By default, `@TransactionalEventListener` **does not run** without an active transaction; `fallbackExecution` changes that, though enabling it carelessly undermines strict post-commit semantics.

### Benefits and limitations

| Situation | Expected with listener above | Not guaranteed |
| --- | --- | --- |
| Committed update | Evicts matching key | Crash right after commit can lose eviction |
| Rolled-back update | No eviction (`AFTER_COMMIT`) | Other writers may still have changed data |
| Redis healthy | Next GET misses and reloads DB | Does not prevent an in-flight read-miss race |
| Redis outage when listener runs | Evict operation may fail | DB already committed; no distributed transaction |
| Multi-instance app sharing Redis | Deletes shared Redis key | Local L1 caches are not cleared automatically |
| Change affects product lists/searches | Evicts only `productBySku` key | List/filter/aggregate caches remain stale |

**There is no default atomic transaction across PostgreSQL commit and Redis DEL.** When invalidation durability is required, use outbox, retry/repair, and TTL fallbacks. Internal Spring events provide post-commit ordering inside a live process, not durable delivery.

### Do not confuse "after commit" with "zero stale window"

Right after DB commits and before Redis `DEL` finishes, another `GET` can still read the old price. Even right after eviction, an earlier cache miss can write the old price back into Redis (section 15). Strict read-after-write under arbitrary concurrency requires versioning/fencing or cache-bypassing reads in specific cases—not just annotations.

## 10. Controller: testing both the HTTP contract and side effects

A minimal controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record UpdatePriceRequest(long priceMinor) {}

@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductQueryService queries;
    private final ProductCommandService commands;

    ProductController(
            ProductQueryService queries,
            ProductCommandService commands) {
        this.queries = queries;
        this.commands = commands;
    }

    @GetMapping("/{sku}")
    ProductView get(@PathVariable String sku) {
        return queries.get(sku);
    }

    @PutMapping("/{sku}/price")
    ResponseEntity<Void> putPrice(
            @PathVariable String sku,
            @RequestBody UpdatePriceRequest request) {

        commands.changePrice(sku, request.priceMinor());
        return ResponseEntity.noContent().build();
    }
}
~~~

These types and SQL snippets are **self-contained architectural examples**, not pre-existing Spring Boot classes. Real applications need `404` handling for unknown SKUs, input validation, security/authorization, logging, and error contracts.

With this endpoint, a strong integration test must verify **each boundary**:

1. After the first GET, real Redis holds the SKU's `ProductView`.
2. A second GET is served from cache (provable via intentional direct DB mutation in a test environment or SQL instrumentation).
3. PUT goes through the real controller/service and **commits** the new price in PostgreSQL.
4. The old cache key is evicted after commit.
5. The next GET fetches the new price from the source and caches it again.
6. On transaction rollback, neither DB nor cache moves to the failed price.
7. Cache keys of other SKUs are not evicted unintentionally.
8. If the source is mutated by a path that emits no events, tests explicitly document staleness and TTL/repair policies instead of claiming "automatic sync".

## 11. TTL and Redis configuration: a defense layer, not full invalidation

With Spring Boot and `RedisCacheManager`, test/product configuration may include:

~~~properties
spring.cache.type=redis
spring.cache.cache-names=productBySku
spring.cache.redis.time-to-live=PT5M
spring.cache.redis.cache-null-values=false
~~~

Meaning:

- Selects Redis-backed Spring Cache when cache auto-configuration and Redis connection are present.
- Registers cache name `productBySku` per policy.
- 5-minute TTL bounds entry lifetime **from write time** under this config; it does not keep cache synchronized with source changes during those 5 minutes.
- Avoids caching `null` per config (when read paths return null), preventing some unintended negative-cache issues.

**This configuration is illustrative; verify exact behavior for your Spring Boot/Spring Data Redis version.** Some caches configure per-cache TTL, per-entry TTL, time-to-idle, or custom serializers/prefixes. If production uses Redis Cluster or multi-tier caching, test that exact setup. Never alter all TTLs just to make one test pass.

### TTL does not guarantee freshness on updates

If price changes at 10:00:02 and the Redis key was set at 10:00:01 with a 5-minute TTL and no eviction, clients can observe the old price for nearly 5 minutes. When the API promises immediate read-after-write, TTL is **insufficient**. When a few minutes of eventual consistency are acceptable, TTL caps staleness risk, though it must still be specified and measured.

### How to test TTL

Prefer tests with dedicated short TTLs and bounded timeouts (e.g., Awaitility polling), avoiding `Thread.sleep(5000)` hoping Redis expires at the exact millisecond. Time-sensitive tests need tolerance and should never mutate global clocks (`System.currentTimeMillis`). Never use TTL tests as substitutes for post-commit eviction tests: they verify distinct contracts.

## 12. Real integration test: PostgreSQL and Redis in Testcontainers

For invalidation tests, mocking `CacheManager` or `RedisTemplate` proves only that code invoked a method. Mocks do not verify Redis serialization, key prefixes, TTLs, Spring caching proxies, or PostgreSQL commits. Therefore, keep **controller, service, transaction manager, PostgreSQL, and Redis all real**, without mocking the boundary under verification.

### 12.1. Example prerequisites

Assume the Spring Boot app includes `ProductView`, `ProductQueryService`, `ProductCommandService`, `ProductController`, and `ProductCacheInvalidator` from previous sections, plus migrations creating `products` from section 6. Dependencies include Spring Boot Test, JUnit Jupiter, AssertJ, Spring JDBC, Spring Cache, Spring Data Redis, PostgreSQL driver, and Testcontainers.

The test starts Spring MVC on a random port. In projects enabling Spring Security, supply valid authentication/CSRF per contract instead of disabling security arbitrarily. The `AFTER_COMMIT` listener is assumed synchronous (the default), since the test asserts immediate read-after-write after HTTP PUT. If production invalidates asynchronously, replace immediate assertions with bounded-deadline assertions documenting the eventual-consistency SLA.

### 12.2. A JUnit class testing two real databases

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.cache.type=redis",
        "spring.cache.cache-names=productBySku",
        "spring.cache.redis.time-to-live=PT5M",
        "spring.cache.redis.cache-null-values=false"
    }
)
class ProductCacheInvalidationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void sources(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);

        registry.add("spring.data.redis.host",
            redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired CacheManager cacheManager;
    @Autowired ProductCommandService commands;

    private String sku;

    private Cache cache() {
        Cache cache = cacheManager.getCache("productBySku");
        assertThat(cache).isNotNull();
        return cache;
    }

    @BeforeEach
    void seedCommittedFixture() {
        sku = "IT-CACHE-" + UUID.randomUUID();

        // No @Transactional on the JUnit method;
        // normal auto-commit lets the server thread see the fixture.
        jdbc.update(
            """
            INSERT INTO products(sku, price_minor, stock, version)
            VALUES (?, ?, ?, ?)
            """,
            sku, 10000L, 5, 0L
        );

        cache().evict(sku);
    }

    @Test
    void committedPriceChangeInvalidatesCache() {
        var first = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );

        assertThat(first.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().priceMinor())
            .isEqualTo(10000L);

        ProductView cached = cache().get(sku, ProductView.class);
        assertThat(cached).isNotNull();
        assertThat(cached.priceMinor()).isEqualTo(10000L);

        // Mutate DB directly WITHOUT publishing an application event.
        // Proves real GETs are currently served from Redis cache.
        jdbc.update(
            """
            UPDATE products
            SET price_minor = 11000, version = version + 1
            WHERE sku = ?
            """,
            sku
        );

        var stillOld = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );
        assertThat(stillOld.getBody()).isNotNull();
        assertThat(stillOld.getBody().priceMinor())
            .isEqualTo(10000L);

        // Update via application path emitting AFTER_COMMIT event.
        var update = http.exchange(
            "/products/{sku}/price",
            HttpMethod.PUT,
            new HttpEntity<>(Map.of("priceMinor", 12000L)),
            Void.class,
            sku
        );

        assertThat(update.getStatusCode())
            .isEqualTo(HttpStatus.NO_CONTENT);

        Long stored = jdbc.queryForObject(
            "SELECT price_minor FROM products WHERE sku = ?",
            Long.class, sku
        );
        assertThat(stored).isEqualTo(12000L);

        // Synchronous listener removed old entry after commit.
        assertThat(cache().get(sku)).isNull();

        var refreshed = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );

        assertThat(refreshed.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(refreshed.getBody()).isNotNull();
        assertThat(refreshed.getBody().priceMinor())
            .isEqualTo(12000L);
        assertThat(refreshed.getBody().version()).isEqualTo(2L);

        ProductView newCache = cache().get(sku, ProductView.class);
        assertThat(newCache).isNotNull();
        assertThat(newCache.priceMinor()).isEqualTo(12000L);
    }

    @Test
    void rollbackKeepsDatabaseAndCacheAtOldPrice() {
        var first = http.getForEntity(
            "/products/{sku}", ProductView.class, sku
        );
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().priceMinor())
            .isEqualTo(10000L);

        assertThatThrownBy(
            () -> commands.changePriceThenFail(sku, 99999L)
        )
        .isInstanceOf(IllegalStateException.class)
        .hasMessage("forced rollback");

        Long stored = jdbc.queryForObject(
            "SELECT price_minor FROM products WHERE sku = ?",
            Long.class, sku
        );
        assertThat(stored).isEqualTo(10000L);

        ProductView unchanged = cache().get(
            sku, ProductView.class
        );
        assertThat(unchanged).isNotNull();
        assertThat(unchanged.priceMinor()).isEqualTo(10000L);
    }

    @AfterEach
    void cleanupOnlyOwnedData() {
        if (sku != null) {
            cache().evict(sku);
            jdbc.update(
                "DELETE FROM products WHERE sku = ?",
                sku
            );
        }
    }
}
~~~

### 12.3. What the checks prove vs. do not prove

| Assertion | Proven evidence | Not guaranteed |
| --- | --- | --- |
| First GET returns price 10000 | API, DB, and cache path work | Concurrent read paths |
| Redis holds `ProductView` 10000 | Real Redis stored the entry | Older/other app versions can read stale data |
| Direct SQL mutates DB, GET stays 10000 | GET reads real cache | External writers auto-invalidate |
| PUT returns 204, DB price is 12000 | PostgreSQL committed the new price | No races or outages |
| Cache entry absent after PUT | Sync listener evicted the exact key | Eviction survives process crash |
| Next GET returns 12000 and caches it | Reloaded from DB and re-cached | All other services cleared stale data |
| Triggered rollback leaves DB/cache unchanged | Rollback happened, `AFTER_COMMIT` listener skipped | All infrastructure errors handled |

The example uses two class-scoped containers; `@DirtiesContext(AFTER_CLASS)` prevents cached Spring contexts from being reused against stopped container endpoints. That incurs startup overhead and is unnecessary in suites using longer-lived containers.

The code assumes migrations ran before seeding, Spring Cache is enabled, a Redis-backed `CacheManager` is active, and no HTTP filters block requests. Production classes are the snippets from sections 6–10; assemble them into valid Java packages/files when implementing. These tests do not yet verify Kafka, Redis outages, or concurrency races.

### 12.4. Why not put @Transactional on a JUnit HTTP test?

With `RANDOM_PORT`, the HTTP server handles requests on another thread/transaction. Fixtures inserted in an uncommitted test transaction may be invisible to the server; conversely, rolling back the test method's transaction **does not** undo data committed by the HTTP server.

Here fixtures use `JdbcTemplate` outside any test transaction to create committed rows. Afterward, delete by the method's own SKU rather than `TRUNCATE` on the whole table or `FLUSHALL` on shared Redis. If child tables or outbox events exist, delete in foreign-key order and await background work per lifecycle.

## 13. Negative cache, create, delete, and restore

Not only price updates require invalidation. A cache may store the **absence** of a product to avoid DB lookups, called *negative caching*. If a SKU is created afterward while the tombstone remains, the API keeps returning a bogus 404.

| Source data change | Old entry to handle | Verification |
| --- | --- | --- |
| Product created after 404 cached | Negative cache/tombstone | New GET returns 200 with right product |
| Product hard-deleted | Cached `ProductView` | GET returns 404, stops returning 200 |
| Product soft-deleted | Cached `ProductView` and search lists | Hidden product is never exposed |
| Product restored | Tombstone/negative entry | GET sees restored product |
| Product price changed | Detail, price-sorted catalog | Price and list ordering update |
| Product stock changed | Detail, availability, basket projections | Never show wrong inventory past SLA |
| Product tenant/visibility changed | Key and read permissions | No cross-tenant exposure |
| Temporary database error | Cached response policy | Never turn DB errors into permanent 404s |

`ProductQueryService` in the example throws when DB has no row; it **does not** store a null `ProductView`. If your app returns `Optional`, null, or a TTL-bounded tombstone, test those branches separately. Do not cite `cache-null-values=false` as full proof of negative caching behavior; it only configures how Spring Cache handles null values.

## 14. Cache keys must include tenant, filters, and contract

A dangerous bug occurs when two tenants share SKU `ABC` while the cache key is only `ABC`. Tenant A reads first and populates the value; tenant B reads A's result. That is an isolation flaw and a potential security bug, not mere staleness.

When data is tenant-scoped:

~~~java
@Cacheable(
    cacheNames = "productByTenantAndSku",
    key = "#p0 + ':' + #p1"
)
ProductView get(String tenantId, String sku) {
    // SQL must filter tenant_id = ? AND sku = ?
}
~~~

Tenant identity must come from a trusted security principal, never an unverified client header. Cache hits must never bypass authorization when access permissions can change.

### Dependent caches derived from product data

~~~text
productBySku[SKU-1]           = ProductView(...)
productsByCategory[BOOKS]     = [SKU-1, SKU-2, ...]
catalogSortByPrice[BOOKS]     = [SKU-2, SKU-1, ...]
productCount[TENANT-A]        = 123
featuredProducts[LOCALE-vi]   = [...]
~~~

When price changes, evicting `productBySku[SKU-1]` does not fix price-sorted lists, counts, or searches. Map out your cache dependency graph:

- Evict reachable query/list entries.
- For dynamic lists with hard-to-enumerate keys, consider short TTLs, namespace epochs, or recomputation.
- `@CacheEvict(allEntries=true)` wipes an entire cache name—easy to get scope right, yet risks cache stampedes and DB load spikes.
- List cache keys must include relevant filter/sort/page/locale/tenant parameters and mutation policies.
- Never put access tokens, PII, or sensitive identifiers into uncontrolled keys.

### Cached data is also a serialization contract

When deploying a new version that alters `ProductView` or serializers, Redis may still hold entries written by the old version. If rolling deployments let multiple versions share a namespace, test compatibility or proactively version cache namespaces/invalidate old keys.

Redis caches are secondary data yet **do not guarantee** byte-format compatibility automatically. With default Java serialization, check class/version compatibility; with JSON serializers, verify type metadata and safe configs.

## 15. Stale cache resurrection race

Evicting **after commit** eliminates one common faulty ordering, yet does not solve every concurrency schedule.

~~~mermaid
sequenceDiagram
    participant Reader as Reader T1
    participant DB as PostgreSQL
    participant Writer as Writer T2
    participant Redis as Redis
    Reader->>Redis: GET SKU -> miss
    Reader->>DB: SELECT price
    DB-->>Reader: 10000
    Note over Reader,Redis: Reader T1 stalls before cache SET
    Writer->>DB: UPDATE price=12000
    Writer->>DB: COMMIT
    Writer->>Redis: DEL cache key
    Reader->>Redis: SET cache key=10000
    Note over Reader,Redis: Old snapshot resurrects after eviction
~~~

Sequential tests never expose this issue. Mitigation strategies:

| Approach | Idea | Limitation |
| --- | --- | --- |
| Short TTL | Stale entry eventually expires | Still stale within TTL |
| Single-flight cache fill | Coalesces concurrent readers per key | Does not block writer races alone |
| Versioned cache keys | Keys V1 and V2 differ | Readers must learn the latest version from a trusted source |
| Version comparison with Redis CAS/Lua | Rejects writing an older version over a newer one | Requires fencing state and atomic checks |
| Outbox/CDC invalidation | Does not lose change signals | Eventual latency and ordering still apply |
| Bypass cache for critical reads | Reads source directly | Higher DB cost; requires clear endpoint scoping |

**Do not treat "delete cache twice 500 ms apart" as proof the race is gone.** Delayed double deletion lowers probability in some workloads without proving safety under arbitrary interleavings.

### Versioned keys only work when readers know the current version

~~~text
DB version=2.
Reader already learned version 2 from a trusted source
  -> looks up product:SKU-1:v:2

Late Reader T1 loaded V1
  -> writes product:SKU-1:v:1
  -> cannot directly overwrite the V2 entry.
~~~

If a reader still obtains `version=1` from another cache, it continues reading V1. Versioned keys are not free and do not automatically provide read-after-write consistency. Tests must cover **the version lookup path** or enforce strong fencing/CAS updates.

## 16. Redis failures and API commitments

Consider PostgreSQL committing successfully while Redis `DEL` times out:

~~~text
COMMIT PostgreSQL: price=12000.
DEL Redis: timeout.
API: return 204 or 503?
Next GET: may return cached price 10000.
~~~

No single choice fits all products:

- If prioritizing **DB durability**, the system can return write success and rely on outbox/retries/TTL to repair cache; clients accept bounded staleness.
- If the API promises **strict read-after-write**, it cannot trivially return 500 after DB commit and claim the update rolled back. Design versioning/fencing, stronger read paths, or explicit protocols clients interpret correctly.
- When Redis `GET` fails, choose DB fallback, circuit breaking, or appropriate HTTP errors. Never turn a Redis error into "product not found" and cache a bogus 404.
- When Redis `SET` fails after a DB read, optimization caches can return DB data without caching while emitting metrics.
- With local Caffeine L1, evicting Redis L2 does not evict L1 across JVMs; cross-instance invalidation and short TTLs are needed.

**Redis outage tests** should use fault injection or dedicated Redis containers, verifying real DB commits/rollbacks, accurate HTTP responses per contract, retries/repairs, and no unbounded hangs. Never stop a shared container across parallel tests.

Never mistakenly tie "eviction failure" to transaction rollback: the two datastores do not participate in an automatic distributed transaction.

## 17. When multiple services write data: outbox and event-driven invalidation

`@TransactionalEventListener(AFTER_COMMIT)` orders listeners inside **one live process**, yet if the process dies right after PostgreSQL commit and before Redis eviction, the internal event is lost. When multiple services, batch jobs, or consumers mutate the source, store change signals durably.

### 17.1. Transactional outbox

~~~mermaid
flowchart LR
    API["ProductCommandService"] --> TX["PostgreSQL transaction"]
    TX --> PROD[("products")]
    TX --> OUT[("outbox_events")]
    OUT --> PUB["Outbox publisher / CDC"]
    PUB --> KAFKA[("Kafka ProductChanged")]
    KAFKA --> CON["Invalidation consumer"]
    CON --> REDIS[("Redis cache")]
    KAFKA --> SEARCH["Search/index consumer"]
~~~

Workflow:

1. The command updates `products` and inserts into `outbox_events` **within the same PostgreSQL transaction**.
2. Commit atomically persists both the data change and event intent; rollback aborts both.
3. Publisher/CDC forwards outbox records to Kafka with retries and checkpoints.
4. Consumer reads events, resolves cache name/tenant/SKU, and evicts Redis.
5. On failure, consumer retries/DLQs per policy without acknowledging offsets prematurely.

Outbox prevents losing signals across post-commit crashes, yet Kafka and Redis **do not participate in the PostgreSQL transaction**. Delivery remains at-least-once, subject to duplicates or lag, and Redis can stay stale within the published consistency window.

### 17.2. Evicting vs. refreshing from event payload

Deleting a key is normally idempotent: deleting twice leaves the key absent. Yet when consumers **refresh directly from event payloads**, retried older records can arrive after newer ones:

~~~text
Source DB is already at version 5.
Event version 5 arrives first -> cache price=12000.
Event version 4 is retried, arrives later -> cache price=10000.
~~~

Without version checks, the cache regresses. When refreshing, enforce version guards, proper ordering, and Redis compare-and-set or Lua when check-and-write must be atomic. `eventId` supports deduplication, while `product.version` prevents stale rollbacks—two distinct goals.

### 17.3. Outbox–Kafka–Redis test matrix

| Goal | Real boundary | Assertion |
| --- | --- | --- |
| Commit creates durable event | Spring service + PostgreSQL | New product row and outbox row with right SKU/version |
| Rollback emits no event | Spring service + PostgreSQL | Both source data and outbox unchanged |
| Publish matches contract | Outbox publisher + Kafka Testcontainers | Accurate topic, key, headers, payload, and version |
| Consumer evicts Redis | Kafka consumer + Redis Testcontainers | Changed SKU key deleted, other SKUs untouched |
| Duplicate event | Broker + consumer | No bad side effects when replaying same event ID |
| Delayed older event | Consumer + Redis | Does not regress cache from V5 back to V4 |
| Redis outage mid-processing | Consumer + fault injection | Message retried; offset ack not reported falsely |
| Multi-instance app | Two app instances/L1 caches | No staleness outside SLA |

Never present a JUnit test mocking `ProductChangedPublisher` as proof that the consumer evicted Redis. Each boundary needs at least one verification with real resources whenever it matters to the system.

## 18. Concurrency tests: orchestrating races instead of sleeping and hoping

Sequential tests in section 12 are valuable yet do not prove behavior when a GET miss and PUT commit overlap. To reproduce the section 15 race, pause **right between DB SELECT and Redis SET** via a deliberate barrier/latch or test hook.

Steps:

1. Seed an isolated SKU at price V1=10000; Redis misses.
2. Let reader T1 load V1 from PostgreSQL, then block **before cache SET**.
3. Writer T2 commits price V2=12000 and evicts Redis.
4. Release T1 so it proceeds to cache SET V1.
5. Inspect real Redis and API responses per consistency policy.
6. If the contract forbids staleness, version/fencing/CAS must reject V1.
7. Always release latches in `finally` and bound waits with timeouts.

Orchestration skeleton to attach to a proper test adapter (not a standalone test):

~~~java
CountDownLatch beforeCacheSet = new CountDownLatch(1);
CountDownLatch resumeCacheSet = new CountDownLatch(1);

// Hook running in reader after DB SELECT, before cache write:
beforeCacheSet.countDown();
if (!resumeCacheSet.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("cache-set gate timeout");
}

// Test thread:
// - Start T1.
// - assertTrue(beforeCacheSet.await(5, TimeUnit.SECONDS));
// - Writer T2 commits V2 and evicts.
// - resumeCacheSet.countDown();
// - Assert real Redis does not keep V1 if strictness is required.
// - Always release latches in finally.
~~~

A Mockito mock merely recording `SET` calls cannot prove real Redis blocked stale writes. Use a test-only decorator around `Cache` for coordination while keeping PostgreSQL and Redis real.

### Verifying invalidation scope across two distinct SKUs

- Create `skuA` and `skuB` with different prices.
- Warm cache for both.
- Update A; evict entry A.
- Verify B **still retains its cache entry** with the right price.
- GET A reloads V2; GET B keeps returning a valid result.

If code accidentally invokes `cache.clear()` or `@CacheEvict(allEntries=true)`, HTTP bodies still look right via reload, yet inspecting entry B immediately catches overly broad invalidation.

**Do not use `Thread.sleep(100)` assuming a race will reliably occur.** Busy CI runners and real schedulers scramble execution order. If the product accepts bounded staleness rather than strict guarantees, tests must enforce deadlines/tolerances matching the real SLA.

## 19. Observability: understanding hits/misses, errors, and commit–evict lag

A solid integration test suite supplies diagnostics whenever a release changes caching behavior.

| Metric/trace | Helps detect | Note |
| --- | --- | --- |
| Cache hits/misses by cache name | Bypassed cache, changed keys, stampedes | Avoid high-cardinality SKU metric labels |
| Redis command latency/timeouts | Slow Redis or connection failures | Do not blame every HTTP error on Redis |
| DB commit → eviction latency | Stale window duration | Measure via trace/correlation, not arbitrary log timestamps |
| Outbox pending/retry/DLQ | Unconsumed change signals | Monitor lag and recovery |
| PostgreSQL query count | Ineffective cache hits | Separate from unrelated background queries |
| Cache version vs. source version | Stale entries | Use non-sensitive probe data only |
| GET after PUT by request ID | Read-after-write contract | Align measurement points and request scope |

**Never print secrets, tokens, personal data, or full serialized Redis values into CI logs.** Cache keys can contain tenants, emails, or sensitive identifiers; apply masking/hashing and limit cardinality.

### Layering verification tests

| Test layer | Goal | Resources |
| --- | --- | --- |
| Unit | Key selection rules and event types | Pure methods |
| Component | Listener selects right cache name/key | Mock `CacheManager` allowed |
| Integration | Real Redis, real PostgreSQL, real transactions | Testcontainers |
| HTTP contract | PUT/GET return data per SLA | Real server/HTTP client |
| Reliability | Redis outages, Kafka lag, stale races | Fault injection, Kafka, barriers |
| Performance | DB load, stampedes, miss rates | Representative datasets and metrics |

Unit/mock tests remain valuable within their scope; they do not replace integration proof against Redis and PostgreSQL.

## 20. Minimal test matrix and easy-to-miss bugs

A product API often has multiple mutation paths. An invalidation test checking only "update price once then GET again" is not enough for the whole system.

| Scenario | PostgreSQL source | Redis cache | HTTP/business assertion |
| --- | --- | --- | --- |
| First GET | Has Product V1 | Misses then sets V1 | HTTP 200, price V1 |
| Second GET | Unchanged | Hits V1 | Proves cache was used |
| Direct SQL outside service | V1 → V2 | Stays V1 until invalidation/TTL | Accurately shows out-of-scope staleness |
| PUT commit via service | V2, version increments | Evicts V1 entry | GET after PUT sees V2 per SLA |
| PUT rollback | Keeps V1 | V1 stays valid | Never leaks uncommitted V2 price |
| Create after negative cache | Inserts row | Negative cache deleted | No bogus persistent 404 |
| Delete or soft-delete | Deletes or hides row | Positive entry deleted | 404/hidden per contract |
| Update A, B untouched | Only A increments version | A evicted, B remains | Never deletes B's cache by mistake |
| Different tenants, same SKU | Two source rows | Separate cache keys | No cross-tenant reads |
| Price-sorted catalog cache | Price changes | List invalidated/refreshed | New pagination/sorting accurate |
| Redis GET timeout | DB healthy | Unavailable | Fallback/error per policy |
| Redis DEL timeout after commit | V2 committed | V1 may linger | Never falsely reports DB rollback; repair runs |
| Slow GET miss + PUT commit | DB reaches V2 | V1 must not survive beyond SLA | Version/fencing if required |
| Outbox + Kafka event | Product/outbox right | Consumer evicts | Topic/key/payload and Redis right |
| Duplicate/out-of-order event | DB at newer version | Never regresses | Idempotency/version guard |
| Rolling deployment | Cache holds old-release data | Old serialized bytes | New reader handles or versioned namespace |

### Anti-patterns to avoid

| Practice | Why risky? | Replacement |
| --- | --- | --- |
| Asserting only PUT returns 204 | Cache may remain stale | Follow with GET and Redis assertions |
| Asserting only JDBC UPDATE succeeded | Cache left unverified | `CacheManager`/Redis assertions |
| Mockito `verify(evict)` called | Does not prove real Redis, prefixes, or serialization | Redis Testcontainers |
| Evicting before transaction commit | Readers can load old data | Post-commit invalidation |
| Assuming in-process Spring events are durable | Process crash loses signal | Outbox/CDC when needed |
| 10-minute TTL while promising instant read-after-write | Stale window far too wide | Stronger protocol or active invalidation |
| `FLUSHALL` in teardown | Wipes other tests' data on shared Redis | Evict test-owned keys/namespaces |
| `@Transactional` on JUnit HTTP test for DB cleanup | Server thread commits independently | Owner-scoped cleanup or disposable DB |
| Cache keys omitting tenant | Cross-tenant data leak | Tenant scope and authorization |
| Evicting only product detail | Catalog/search/count caches remain stale | Cache dependency graph |
| Delayed V1 event overwrites V2 | Cache regresses | Version guard / atomic compare |
| `Thread.sleep` to reproduce races | Flaky, inconclusive evidence | Controlled barriers/fault injection |
| Stopping shared Redis/Kafka container in fault tests | Breaks unrelated parallel tests | Isolated resources for fault tests |

**Specifically:** read-after-write, multi-instance cache coherence, and exactly-once event delivery are distinct goals. A test verifying one must never be presented as guaranteeing the other two.

## 21. Practice exercise: pricing, stock, and catalog caches

An e-commerce system includes:

- `GET /products/{sku}` reading PostgreSQL via a Redis cache with 10-minute TTL.
- `PUT /products/{sku}/price` updating prices.
- `POST /orders` deducting stock and writing an outbox.
- `GET /catalog?category=BOOKS&sort=price` caching product lists.
- Nightly batch import updating prices via direct SQL.
- Another service consuming Kafka `ProductChanged` to refresh its local Caffeine cache.

**Tasks:**

1. List all cache entries needing invalidation when price, stock, visibility, or tenant ownership changes.
2. Design the PUT path ensuring PostgreSQL commits before Redis eviction in one app.
3. Since batch import bypasses the service, propose how to emit durable change signals.
4. Write a JUnit PostgreSQL/Redis Testcontainers test following miss → hit → PUT V2 → GET V2.
5. Write a rollback test ensuring cache never holds uncommitted V2 prices.
6. Verify price changes update ordering inside the cached catalog, not only product detail.
7. Design proper cache keys for two tenants sharing a SKU code.
8. Reproduce the race where T1 reads V1, T2 commits/evicts, and T1 SETs V1; propose protections.
9. Design the Kafka/outbox consumer with `eventId`, version, retry/DLQ, and replay handling.
10. On a post-commit Redis outage, specify API responses and repair policies so clients never misread transaction outcomes.

### Suggested answers

| Topic | Approach |
| --- | --- |
| Detail | Evict `productBySku[sku]` |
| Catalog | Invalidate list caches, category epoch, or bounded TTL |
| Stock | Evict availability/basket projections depending on stock |
| Commit | `@TransactionalEventListener(AFTER_COMMIT)` for basic sync paths |
| Batch import | Outbox in the DB transaction, CDC, or writer governance |
| Redis test | Two real containers, real Spring Cache, real HTTP GET/PUT |
| Rollback | DB retains V1, V1 cache remains valid |
| Tenant | Key includes verified tenant, DB queries filter by tenant |
| Race | Version/fencing/CAS, or documented bounded stale window |
| Messaging | Outbox/Kafka Testcontainers, duplicate and replay policies |
| Redis outage | Repair/TTL or strict read path as needed; never falsely report rollback |

### Reasoning questions

**1.** If a JUnit test asserting `verify(cache.evict("SKU-1"))` passes, can we conclude the next GET will never return an old price?

**No.** There is no proof Redis physically deleted the right key/prefix, no guarantee against L1 caches, and no guard against an older reader about to SET V1 back.

**2.** With an `AFTER_COMMIT` listener, why can stale prices still appear?

Because of the window between commit and DEL, potential Redis DEL errors, out-of-band source mutations without events, or earlier cache misses writing old data after invalidation.

**3.** If a Kafka consumer receives a duplicate event, does running `DEL` twice on the same key lose PostgreSQL data?

Normally no, since Redis is a secondary cache; however, consumers that read and refresh from event payloads face distinct hazards. Enforce ID/version checks and behavioral idempotency rather than inferring from method names.

## 22. Pre-CI checklist

- [ ] Source of truth and API post-commit consistency guarantees are defined.
- [ ] All write sources inventoried: services, admins, batch jobs, consumers, external systems.
- [ ] Invalidation applies after commit; rollbacks never publish uncommitted data to cache.
- [ ] Cache miss, hit, and PostgreSQL reload tested independently.
- [ ] Real Redis used in Testcontainers whenever proving cache behavior.
- [ ] PostgreSQL schema, constraints, and transactions run on a real database.
- [ ] HTTP tests seed committed fixtures and clean up by unique owner keys.
- [ ] Cache keys contain every tenant/filter/locale/scope affecting results.
- [ ] Cache hits never bypass authorization.
- [ ] Detail, list, search, count, and aggregate caches handled when source changes.
- [ ] Create/delete/restore/soft-delete/negative cache have explicit policies.
- [ ] TTL, key prefixes, serializers, and cached value versions verified.
- [ ] TTL never confused with immediate invalidation guarantees.
- [ ] Redis read/write/evict timeouts have explicit fallback, repair, or response policies.
- [ ] In-process Spring application events are not mistaken for durable events.
- [ ] When durable delivery is required, outbox/Kafka/consumers verified against real resources.
- [ ] Barrier-coordinated concurrency tests present if SLA forbids stale resurrection.
- [ ] Evicting one SKU does not accidentally delete other SKUs.
- [ ] Multi-instance/local L1 caches have explicit invalidation if used.
- [ ] Suite never runs `FLUSHALL` on shared Redis or wipes other tests' tables.
- [ ] Redis/PostgreSQL hosts and ports come dynamically from Testcontainers.
- [ ] Spring TestContext cache never retains connections to stopped containers.
- [ ] Async tests enforce deadlines without speculative sleeps or swallowed teardown errors.
- [ ] Never log secrets, personal data, or sensitive security metadata inside cache keys/metrics.

**Conclusion:** cache invalidation is part of your **data contract**, not merely a Redis `DEL` call. With PostgreSQL as the source of truth, verify exact commit/rollback boundaries, key scoping, every mutation path, and allowed staleness bounds. `@Cacheable` paired with post-commit listeners solves basic sequential updates, yet concurrency races, Redis outages, out-of-band writes, and cross-service events require TTLs, versioning/fencing, outboxes, or stronger read designs. Reliable integration tests run through **real PostgreSQL and Redis**, assert responses and cache state after mutations, and add Kafka/concurrency tests at business-critical boundaries.
