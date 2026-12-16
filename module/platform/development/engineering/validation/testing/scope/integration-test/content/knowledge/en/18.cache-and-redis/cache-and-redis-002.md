# Cache Miss, Cache Hit, and Realistic Read Paths

> **Chapter:** Cache and Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Hands-on practice with JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI test suite.

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately trace the read path **HTTP/API → service → Redis cache → PostgreSQL** across miss, hit, expired, evicted, and Redis-unavailable scenarios.
2. Distinguish **cache hit**, **cache miss**, **database hit**, **cache warming**, **negative caching**, and **cache stampede**; avoid inferring hits/misses from HTTP status or response times alone.
3. Define integration oracles proving: a miss calls real PostgreSQL and writes to Redis; a hit returns the right result from Redis without re-executing the repository query.
4. Wire Spring Cache `@Cacheable`, `CacheManager`, `@EnableCaching`, and Testcontainers with PostgreSQL + Redis, understanding AOP proxy, key/serialization, and environment config risks.
5. Design tests when DB data changes, cache becomes stale, TTL expires, cache is evicted, or multiple clients miss simultaneously; understand transaction/after-commit invalidation limits.
6. Observe and diagnose realistic read paths when running JUnit, Spring TestContext, and CI, including when Redis, PostgreSQL, or background workers fail.

## 2. Running example: reading a product from the catalog

An API exposes the endpoint:

~~~http
GET /api/products/BOOK-73
Accept: application/json
~~~

Expected response:

~~~json
{
  "sku": "BOOK-73",
  "name": "Data Architecture Book",
  "priceMinorUnits": 1995,
  "currency": "USD"
}
~~~

PostgreSQL is the **authoritative data source** (*source of truth*); Redis is a temporary copy to avoid repeated reads. Under the *application-level cache-aside/read-through* pattern, two identical requests can follow two distinct branches:

~~~mermaid
flowchart TD
    A["GET /api/products/{sku}"] --> B[Controller / CatalogService]
    B --> C{"Redis GET by cache key"}
    C -->|"HIT: valid value present"| D[Deserialize cached ProductView]
    D --> H[HTTP 200 with business payload]
    C -->|"MISS: no entry"| E[Query PostgreSQL via repository]
    E --> F{"Product exists?"}
    F -->|Yes| G[Convert to ProductView and Redis SET with TTL]
    G --> H
    F -->|No| I[HTTP 404 or negative-cache per contract]
~~~

**Crucial question:** If both the first and second requests return HTTP `200` with the same body, we still do not know which branch ran. The service could be querying PostgreSQL twice, the cache could be in-memory rather than Redis, or a response proxy/HTTP cache might have served the data without reaching the service.

To assert **miss then hit**, the integration test must gather evidence from the **right boundaries**:

- On the first request, the cache key does not yet exist in Redis.
- The real repository executes a PostgreSQL read and returns the fixture row.
- Afterwards, Redis actually contains the data under the expected namespace/key.
- On the second request, the right data is returned **without re-executing the PostgreSQL read**, as confirmed by a scoped instrumentation/probe.
- Deleting/expiring the key and reading a third time causes the repository to be called again.

## 3. Vocabulary: where is the hit or miss happening?

| Term | Exact meaning | What must NOT be inferred automatically |
|---|---|---|
| **Cache hit** | A valid entry exists for the key in the cache under inspection | Does not automatically prove data is as fresh as the DB |
| **Cache miss** | The cache finds no usable entry | Does not automatically mean the product does not exist |
| **DB hit** | The DB query returns a matching row | Not synonymous with a cache hit |
| **DB miss** | The DB query finds no row per contract | Does not mean Redis is also empty |
| **Cold cache** | No entries yet for the target key set, e.g., at test start | Does not mean the entire Redis server is empty |
| **Warm cache** | Entry was populated by a prior read or warm-up process | Does not guarantee the entry still has a valid TTL |
| **Stale cache** | Entry exists but no longer reflects the current authoritative data | Does not necessarily mean cache infrastructure is broken |
| **Cache eviction** | Removing an entry by key or policy | Not synonymous with deleting the PostgreSQL row |
| **TTL expiration** | Entry reaches the end of its lifetime | Does not guarantee a synchronous delete callback at the exact millisecond |
| **Negative caching** | Storing a "does not exist"/not-found result with bounds | Should not be confused with default `null` handling by a framework |

With Redis:

~~~redis
GET catalog-products::BOOK-73
~~~

An empty string `""` returned by Redis is a **stored value**, distinct from a nil reply when the key does not exist. In Spring Cache, results and representations also pass through serializers and the cache abstraction, so **reading Redis directly vs. reading through Spring Cache** may follow different mapping/null rules.

### 3.1. Specify which cache tier is being measured

Real systems may have multiple layers:

~~~mermaid
flowchart LR
    CLIENT[Client] --> CDN[CDN / HTTP reverse proxy]
    CDN --> WEB[WebFlux/MVC API]
    WEB --> LOCAL["L1 in-memory cache (if any)"]
    LOCAL --> REDIS[(Redis L2)]
    REDIS --> PG[(PostgreSQL)]
~~~

If L1 exists, a "cache hit" measured by the API may **never have touched Redis**. If an HTTP client/proxy caches responses, requests may **not even reach the API**. This lesson selects the **Spring Cache with Redis** and PostgreSQL read path; when production adds L1 or a CDN, design probes per layer instead of inferring Redis hits from HTTP request counts.

## 4. Test oracles: measuring behavior at the right boundary

A simple scenario has three reads of the same SKU:

~~~text
Given PostgreSQL has BOOK-73, Redis has no key for BOOK-73

When GET BOOK-73 (call 1)
Then return the right ProductView
 And repository is called 1 time to read PostgreSQL
 And Redis has a cache entry for BOOK-73

When GET BOOK-73 (call 2)
Then return the same right ProductView
 And repository is still called 1 time total

When evicting the exact Redis key and GET BOOK-73 (call 3)
Then return the right ProductView
 And repository is called 2 times total
~~~

Why track **total count** or **delta count** per SKU? A global counter can be incremented by background workers or other tests, making cases flaky. With test-specific keys, you can instrument the repository per key or use query traces/metrics with clear correlation.

| Oracle | What it proves | What it cannot prove alone |
|---|---|---|
| HTTP `200` + body | API returns the right payload | Which cache branch the request took |
| `RedisTemplate.hasKey(key)` | Real Redis holds the key at inspection time | Whether the `ProductView` inside is valid or fresh |
| Right Redis `CacheManager` type | Spring is configured with a Redis cache backend | Whether the method passed through the interceptor and actually hit |
| Repository call count per SKU | Whether the PostgreSQL repository read path was invoked | Whether repository SQL succeeded or DB row is right, if repository is mocked |
| Independent PostgreSQL query | Source data value | Whether the HTTP client received the right body |
| Combining the 4 oracles above | Strong evidence of miss → populate → hit | TTL/races/post-update freshness unless tested separately |

**Do not rely on timing alone:** PostgreSQL response time can be faster than Redis in a single measurement; Redis can be slow due to container startup or CI load. Latency is a performance metric, not sole proof of hit/miss logic.

## 5. Realistic read steps with cache-aside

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

The miss branch must also handle:

- Database returns a valid row → map DTO, cache if policy permits.
- Database returns no row → HTTP `404` or empty result, optionally negative-cached per explicit policy.
- Database error → report dependency error per contract; **do not cache an exception as a valid product** unless explicitly intended.
- Redis error before DB → fail-fast vs. bypass fallback depends on availability policy, never inferred from annotations alone.
- Redis error during populate → DB still yielded valid data, yet the Spring Cache operation might fail the request without a custom `CacheErrorHandler`/fallback.

### 5.2. Cache hit

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Spring CatalogService
    participant R as Redis
    participant P as ProductReadRepository
    participant DB as PostgreSQL
    C->>S: GET BOOK-73 call 2
    S->>R: GET catalog-products::BOOK-73
    R-->>S: serialized ProductView (HIT)
    Note over S,P: ProductReadRepository is NOT called
    Note over P,DB: No product SELECT for this request
    S-->>C: HTTP 200 ProductView
~~~

This is expected when cache key, serialization, and TTL are valid. If a test creates the bean via `new CatalogService(...)` instead of Spring injection, `@Cacheable` on the method may **not be intercepted**; two reads will still query the DB even with identical method bodies.

### 5.3. Expired or evicted

When TTL expires or the test explicitly deletes the exact key, the next read returns to the miss branch. Deleting a Redis key **does not** modify PostgreSQL. To verify refresh, update the DB row (committed), evict the key, and read the API to observe the new value.

## 6. Designing cache keys, values, and TTL as part of the contract

A cache is only correct when the key uniquely identifies every factor that alters the response.

### 6.1. Keys must cover all meaningful inputs

| Data type | Insufficient key | Key should include |
|---|---|---|
| Shared catalog by SKU | `catalog` | `catalog-products::sku` |
| Country-dependent pricing | `sku` only | `sku + market/country` |
| Currency-dependent pricing | `sku` only | `sku + currency` or cached value always includes the right currency |
| Tenant-scoped view permissions | `userId` only | `tenantId + userId + scope` |
| Promotional pricing | `sku` only | Relevant promotion/version context |
| Localized description | `productId` only | `productId + locale` |

Do not cache responses containing sensitive information keyed only by SKU if two users have different visibility permissions. A wrong key can cause **cross-tenant data leakage**, not merely stale cache.

### 6.2. Do not treat Redis serialization as a JSON API

Spring Redis Cache may use non-JSON serializers, including default JDK serialization if uncustomized. Questions to answer:

- Do values in Redis need to be read by other services?
- Does the Java class support the chosen serialization?
- Can class names/packages/versions change across deployments?
- Does the object contain fields like money, timestamps, enums, or nulls whose semantics a serializer could distort?
- If using JSON, are type metadata/allowlists safely controlled?

In a Spring Cache backed by auto-configured Redis, a cache hit can fail because a class is not `Serializable` or a value from a previous version cannot be deserialized. Tests must use **the application's exact `RedisCacheManager` and serializer** for real verification.

### 6.3. TTL is a freshness decision, not an arbitrary number

~~~yaml
# Example configuration when Spring Boot Redis cache auto-config is used.
spring:
  cache:
    type: redis
    redis:
      time-to-live: 5m
~~~

TTL determines how long an entry may be used before expiring; it **does not replace** invalidation when the business requires reading fresh data immediately after a committed update.

For functional miss/hit tests, use a TTL long enough not to expire between two calls under heavy CI load. For expiration tests, use dedicated configuration/test clocks/expiry probes and bounded timeouts; avoid setting ultra-short TTLs across all tests and hitting flakiness from schedulers, Docker, or JVM pauses.

## 7. Spring Cache: who actually calls Redis?

In a typical Spring Cache setup:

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

**Real execution path:** external caller → Spring AOP cache proxy → `CacheManager` → Redis → (on miss) target `getBySku` → repository → PostgreSQL → (if cache policy allows) Redis → caller.

`@Cacheable` does not guarantee a proxy is created on its own:

- `@EnableCaching` or equivalent caching setup must be active.
- `CatalogService` must be a Spring-managed bean and calls must pass through the proxy.
- The active `CacheManager` must actually be Redis, not the default `ConcurrentMapCacheManager`/simple cache.
- `key = "#p0"` references the first parameter, avoiding reliance on compiler parameter-name metadata.
- `unless = "#result == null"` skips caching null results in this example; null/negative caching policies require separate tests.

### 7.1. The self-invocation trap

~~~java
@Service
class CatalogService {
    @Cacheable("catalog-products")
    public ProductView getBySku(String sku) { ... }

    public ProductView getForCheckout(String sku) {
        return getBySku(sku); // self-invocation in proxy mode.
    }
}
~~~

If `getForCheckout` calls a method on the same object directly, the internal call bypasses the cache proxy applied to `getBySku`. The DB query may run every time even though the Spring context is up. Fix this by moving the read port/cache boundary to another bean or calling through a properly injected bean; do not write tests with `new` and conclude Redis is broken.

### 7.2. Cache abstraction does not define the full error policy

If Redis is unavailable, `@Cacheable` can throw an exception from the cache manager before the target method runs. To prioritize availability by falling back to the DB, the application needs an explicit policy such as `CacheErrorHandler` and error observability; **do not assume the framework silently bypasses Redis on failure**. The miss/hit path and the Redis failure path must be tested separately.

## 8. Schema and fixtures for the product read path

Assume the application has a catalog table in PostgreSQL:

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

The SQL and classes below are **illustrative examples**, not pre-existing files in a specific application. To run tests, a real project needs migrations creating the table, matching Spring component scanning, and corresponding endpoints.

A test fixture might insert:

~~~sql
insert into cache_products (
    sku, display_name, price_minor_units, currency)
values (
    :sku, 'Data Architecture Book', 1995, 'USD');
~~~

Set SKU to `"it-cache-" + UUID.randomUUID()` per test rather than a fixed `BOOK-73` if the suite shares a database. Using unique keys brings three benefits:

1. No leftover cache entry from a previous test turns the "first read" into a false hit.
2. Querying/counting reads per SKU is not polluted by other tests.
3. Cleanup deletes a single PostgreSQL row and a single Redis cache entry, without `FLUSHDB` or `TRUNCATE` on shared resources.

### 8.1. Data oracles to verify

| Attribute | Given PostgreSQL | Redis cache entry | Response |
|---|---|---|---|
| SKU | Test-owned unique ID | Present in key and value per policy | Retains same identifier |
| Display name | UTF-8 string with accents/special chars | Preserved across serialization | No garbled encoding or unexpected trimming |
| Price | `1995` minor units | Integer in same units | `1995`, not confused with `19.95` |
| Currency | `USD` | Preserved | `USD` |
| Cache TTL | Not part of data row | Entry has configured lifetime | Not necessarily returned in body |

If pricing depends on tenant, locale, or requested currency, include those values in the key/contract; use SKU alone only when every caller genuinely sees the exact same display data.

## 9. Spinning up real PostgreSQL and Redis with Testcontainers

### 9.1. Environment

The example uses:

- Java 17+, Spring Boot 3.1+ with `@ServiceConnection` integration.
- Spring MVC, Spring JDBC, Spring Cache, and Spring Data Redis.
- JUnit Jupiter, AssertJ, Spring Boot Test, Testcontainers PostgreSQL, and a Redis container.
- Docker Engine or a compatible Docker API environment; pull access for required images.
- PostgreSQL JDBC driver and an appropriate Spring transaction manager if write tests are included.

Illustrative Gradle Groovy DSL in a project with Spring Boot BOM version management:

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

This is a **sample** dependency set. In a real project, the JDBC driver may already be on the runtime classpath; if using JPA or R2DBC, select the matching starter/transaction manager. Pin/manage Redis/PostgreSQL/Testcontainers versions per policy without mixing incompatible BOMs.

### 9.2. Wiring two containers into Spring TestContext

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

When the Spring Boot version provides matching `ContainerConnectionDetailsFactory` beans, the PostgreSQL container supplies datasource details and the Redis container supplies Redis connection details. `name = "redis"` is especially helpful for `GenericContainer<?>` because the framework cannot always infer service type from the bean's Java type alone.

**Version limitation:** Spring Boot 3.1 introduced `@ServiceConnection`, though supported factories, connection details properties, and Testcontainers compatibility can vary across versions. For older Boot versions or unrecognized containers, use `@DynamicPropertySource` pointing to the right endpoints:

~~~java
// Fallback pseudocode; use only when a static container
// is started and managed with proper test lifecycle.
@DynamicPropertySource
static void redisProps(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", redis::getHost);
    registry.add("spring.data.redis.port",
                 () -> redis.getMappedPort(6379));
}
~~~

This fallback snippet assumes `redis` is a static Testcontainers object with an active lifecycle; you cannot copy these three lines into a project without instantiating and starting the container. If Redis uses auth/TLS, add those properties too rather than assuming a passwordless client.

### 9.3. Test profile and Redis CacheManager

~~~yaml
# Example configuration in application-it.yml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 5m
      cache-null-values: false
~~~

When a test sets `spring.cache.type=redis` yet the application lacks a Redis `CacheManager` or caching is disabled, behavior will not match expectations. **Do not look solely at configuration files**: assert that the `CacheManager` bean instance is actually Redis-backed and test reading/writing a key through Spring Cache.

If Spring Boot auto-configures `RedisCacheManager`, values may be serialized with Spring Data Redis defaults. In the example below, `ProductView` implements `Serializable` to work with JDK serialization defaults; with a production JSON serializer, configure explicit schema/type policies and test with that exact serializer.

## 10. Domain and repository: instrumentation without replacing the real database

### 10.1. Simple DTO serializable into Redis

~~~java
import java.io.Serializable;

public record ProductView(
        String sku,
        String name,
        long priceMinorUnits,
        String currency
) implements Serializable {}
~~~

`ProductView` intentionally stores `priceMinorUnits` as an integer alongside a separate currency, avoiding confusion between `1995` cents and `19.95` major currency units. For complex domain DTOs, define versioning and serializers clearly before caching.

### 10.2. Repository running real SQL, counting per SKU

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
        // Key-scoped instrumentation so tests are not polluted
        // by SKUs belonging to other scenarios.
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

The key point of this design: **the repository is not a Mockito mock**; every real invocation executes `jdbc.query` against PostgreSQL. The per-SKU counter merely observes **how many times the repository path is entered**. It is not a production metrics system and does not by itself prove all other queries in the application are skipped.

In an existing project with other repositories, you can substitute an instrumented read-port decorator, datasource/SQL query counter, or correlated `cache → DB` trace. Avoid testing cache hits via `verify(mockRepository, times(1))` and claiming real Redis/PostgreSQL were exercised: mocks prove simulated interactions only.

### 10.3. Service containing only the business read path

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

A public method on a Spring bean can be intercepted by `CacheInterceptor` before the target runs. A **cache hit** normally skips the entire body of `getBySku`, making the repository counter a clean observation point.

Note: this code assumes the catalog view has the same meaning for all callers with the same SKU. In multi-tenant systems, the method must accept tenant/locale and the cache key must include them per contract. Do not use `#p0` if SKU alone does not uniquely identify viewable data.

### 10.4. HTTP controller (when testing the API boundary)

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

The example returns `ResponseEntity.notFound()` on a DB miss. A real system may use exception handling, HTTP cache headers, or custom authorization; tests must follow the published contract rather than assuming `404` applies universally.

## 11. JUnit integration test: proving miss → populate → hit

The scenario calls **through Spring MVC** to ensure the path controller → service proxy → Redis → repository → PostgreSQL. The test uses real SQL queries and a real `RedisCacheManager`. The classes/services above must be Spring-scanned/imported as a fully configured application.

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

        // Given: fixture committed via JDBC prior to HTTP request.
        jdbc.update(
            "insert into cache_products(" +
            "sku, display_name, price_minor_units, currency) " +
            "values (?, ?, ?, ?)",
            sku, name, 1995L, "USD");

        Cache cache = cacheManager.getCache("catalog-products");
        assertThat(cacheManager).isInstanceOf(RedisCacheManager.class);
        assertThat(cache).isNotNull();

        // Default cache name prefix per RedisCacheManager convention.
        String redisKey = "catalog-products::" + sku;

        try {
            cache.evict(sku);
            int baseline = repository.callsFor(sku);
            assertThat(redis.hasKey(redisKey)).isFalse();

            // When 1: MISS -> real JDBC -> Redis populate.
            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.name").value(name))
                .andExpect(jsonPath("$.priceMinorUnits").value(1995))
                .andExpect(jsonPath("$.currency").value("USD"));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 1);
            assertThat(redis.hasKey(redisKey)).isTrue();

            // When 2: HIT -> served from Redis, no second JDBC query.
            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.priceMinorUnits").value(1995));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 1);

            // When 3: explicit eviction -> subsequent MISS.
            cache.evict(sku);
            assertThat(redis.hasKey(redisKey)).isFalse();

            mvc.perform(get("/api/products/{sku}", sku))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value(name));

            assertThat(repository.callsFor(sku))
                .isEqualTo(baseline + 2);
            assertThat(redis.hasKey(redisKey)).isTrue();
        } finally {
            // Owner-scoped cleanup, never deletes other tests' cache/DB.
            cache.evict(sku);
            jdbc.update(
                "delete from cache_products where sku = ?", sku);
        }
    }
}
~~~

### 11.1. Evidence gathered

| Checkpoint | Supported conclusion |
|---|---|
| `cacheManager instanceof RedisCacheManager` | Spring Cache uses a Redis manager, not simple in-memory cache |
| `hasKey(key) == false` before first read | Specific cache key is absent in Redis at setup |
| Repository count increments `+1` | Miss branch executed the real repository once |
| `hasKey(key) == true` after call 1 | Redis holds the populated entry |
| Second HTTP body accurate, count unchanged | Cache hit branch executed (under the active test config) |
| Evict exact key then count increments `+1` | After eviction, the DB path is used again |

**Test preconditions:** `redisKey = "catalog-products::" + sku` assumes the **default key prefix** of `RedisCacheManager` and `#p0` key generation. If the application configures a custom prefix/Redis key serializer, derive the key from actual configuration rather than hardcoding the sample key. The test also assumes `CatalogService`/`CatalogController` are Spring-scanned and database migrations have already run.

### 11.2. Why not just look at response times?

If the second call runs faster than the first, that could be JVM JIT, connection warm-up, network caching, or OS page cache. If the second call is slower, Redis may still have hit while the container/runner was under load. **Repository count + Redis key + HTTP response** provide far clearer proof than latency.

### 11.3. Why is `finally` required?

If an intermediate assertion fails, the test still needs to clean up its own SKU row while the JVM is alive. Do not call `redis.getConnectionFactory().getConnection().serverCommands().flushAll()` or `delete from cache_products` without an owner predicate: those can disrupt parallel scenarios.

`finally` and `@AfterEach` are not guaranteed to execute if CI abruptly kills the JVM. When containers/databases persist across jobs, use TTLs, run-ID-scoped key namespaces, or isolated databases to reclaim orphaned data.

### 11.4. When tests depend on serialization

`ProductView implements Serializable` lets the default JDK serializer store the record in Redis. However:

- If production uses a Jackson/JSON serializer, test with that serializer—do not switch tests to JDK serialization just to make them pass.
- Across versions from different deployments, objects/packages/schemas may become incompatible.
- A Redis key existing does not mean deserialization succeeds; **an actual cache hit read** is what verifies deserialization + DTO rendering.
- If Redis writes succeed yet a cache hit throws a serialization exception, the test must fail and surface the real bug.

## 12. Database miss vs. cache miss: nonexistent product

Suppose `GET /api/products/NONEXISTENT`. With `unless = "#result == null"`:

~~~mermaid
flowchart TD
    API["GET /api/products/NONEXISTENT"] --> REDIS[GET Redis key]
    REDIS -->|No entry: cache MISS| PG[Query PostgreSQL]
    PG -->|No row: DB MISS| SERVICE["getBySku returns null"]
    SERVICE --> POLICY{"Negative caching enabled?"}
    POLICY -->|No| HTTP[HTTP 404, do not populate Redis]
    POLICY -->|Yes| NEG["Cache NOT_FOUND state with short TTL"]
    NEG --> HTTP
~~~

A **cache miss** only states that no value existed in cache at lookup time. A **DB miss** states that the data source had no row for the key. Both concepts must be measured separately.

### 12.1. Testing no null caching (per example policy)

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
        // Null not cached -> queries repository again.
        assertThat(repository.callsFor(missingSku))
            .isEqualTo(before + 2);
    } finally {
        cache.evict(missingSku);
    }
}
~~~

This is an **additional method inside `CatalogCacheFlowIT`** from section 11, using the fields/injections already declared in that class. It holds only if no negative cache exists at another layer, no new row was inserted for that SKU, and `unless = "#result == null"` is actually active.

### 12.2. When is negative caching useful?

If high request volumes look up nonexistent IDs, repeated DB queries can cause load. Applications can then store a `NOT_FOUND` marker with a **short, separate TTL**:

~~~text
Cache key: catalog-products::it-missing-XYZ
Value: NOT_FOUND marker
TTL: 30 seconds (example policy, not a universal recommendation)
~~~

However, the marker must have an explicit type/serialization so a `"NOT_FOUND"` string is not mixed with `ProductView` and causing deserialization errors. Negative caching also introduces a risk: a product created right after a DB miss may still receive `404` until the marker's TTL expires or it is invalidated.

### 12.3. Scenarios that must be tested separately

| Scenario | What must be distinguished |
|---|---|
| Product does not exist yet | Intentional DB miss |
| Product exists right after creation | Old negative-cache entry must be invalidated per policy |
| Database timeout | Must **never** cache a timeout as product-not-found |
| Permission denied | Do not cache `403` responses as a shared `404` for all users |
| Redis error | Do not treat a Redis error as a valid cache miss without an explicit fallback policy |
| Null returned by repository | Could be DB miss or mapper bug; must be verified |

Do not cache every exception under the "miss" label just to inflate hit ratios; doing so can mask database outages or leak authorization decisions.

## 13. Stale cache: data exists but is no longer accurate

Suppose the catalog initially returns price `1995` minor units and Redis caches it:

~~~text
PostgreSQL: BOOK-73.price_minor_units = 1995
Redis:      catalog-products::BOOK-73 -> 1995
~~~

Then a legitimate price update commits:

~~~text
PostgreSQL: BOOK-73.price_minor_units = 2095 (COMMITTED)
Redis:      catalog-products::BOOK-73 -> 1995 (not yet evicted)
~~~

The next cache hit will still return **1995**. The cache infrastructure is obeying hit semantics properly, yet the result is **stale** relative to the data source.

### 13.1. Test intentionally creating a stale value then evicting

An extension method for `CatalogCacheFlowIT`:

~~~java
@Test
void returnsStaleValueUntilEvictedThenReloadsNewDatabaseValue()
        throws Exception {
    String sku = "it-price-" + UUID.randomUUID();
    jdbc.update(
        "insert into cache_products(" +
        "sku, display_name, price_minor_units, currency) " +
        "values (?, ?, ?, ?)",
        sku, "Product Name", 1995L, "USD");

    Cache cache = cacheManager.getCache("catalog-products");
    assertThat(cache).isNotNull();

    try {
        cache.evict(sku);
        int before = repository.callsFor(sku);

        // Warm cache with old DB value.
        mvc.perform(get("/api/products/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.priceMinorUnits").value(1995));
        assertThat(repository.callsFor(sku))
            .isEqualTo(before + 1);

        // Simulate committed DB update WITHOUT invalidating Redis yet.
        jdbc.update(
            "update cache_products set price_minor_units = ? " +
            "where sku = ?",
            2095L, sku);

        // Old cache hit: intentionally observe stale state.
        mvc.perform(get("/api/products/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.priceMinorUnits").value(1995));
        assertThat(repository.callsFor(sku))
            .isEqualTo(before + 1);

        // Exact-key invalidation, reads new DB value.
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

This test proves **staleness exposure and post-eviction refresh**, not that stale data is acceptable by default in production. In real catalog update tests, invoke the **production update API/service** and assert invalidation occurs per the defined consistency contract rather than using direct SQL to substitute for application behavior.

### 13.2. When is serving stale acceptable?

| Data type | Common policy to evaluate | What tests must state explicitly |
|---|---|---|
| Catalog name/image | Delay may be acceptable in some products | Max stale window or refresh mechanism |
| Checkout selling price | Usually must be re-verified at order placement | Authoritative price source at checkout |
| Access permissions | Staleness can be a security risk | Invalidation/TTL and fail behavior |
| Stock/inventory | Stale read OK for display, never for over-committing | Atomic update/lock in checkout transaction |
| Feature flag | Publication delay may be allowed | Version/TTL policy and rollout semantics |

A faster cache does not equal a cache consistent enough for business decisions. For **stock**, cached values may display "in stock", yet placing an order must still enforce invariants in PostgreSQL via transactions, conditional updates, or equivalent locking.

## 14. Safer invalidation after transaction commit

### 14.1. Why can evicting too early go wrong?

Suppose the price-update service runs:

~~~text
T1 BEGIN
  UPDATE cache_products SET price=2095 (uncommitted)
  EVICT Redis key
  [client B cache MISS and reads committed DB price=1995]
  [client B populates Redis with price=1995]
T1 COMMIT

DB = 2095
Redis = 1995 (stale again after commit)
~~~

This race can occur if the cache is evicted **before the new data commits**. Even though both DB update and cache eviction succeed, wrong ordering yields a stale outcome.

### 14.2. One design approach: after-commit event

In a Spring application using JDBC transactions:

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

        // Transaction-bound event listener executes after COMMIT.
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

Calls from callers must traverse the **Spring-managed proxy** for `ProductPriceService.changePrice` so `@Transactional` takes effect. Once the transaction commits, the `AFTER_COMMIT` listener fires via Spring transaction events. If the listener is synchronous as configured, eviction finishes before the proxy call returns; if using async event processing, tests must await an appropriate completion signal.

**Important limitation:** PostgreSQL COMMIT and Redis EVICT **are not atomic with each other**. If the JVM dies between commit and eviction, the cache stays stale until TTL/repair; an exception in the listener can cause callers to see an error even though DB **actually committed**. That is why HTTP `500` must never be assumed to mean DB did not change. For strong consistency needs, use versioned cache keys, distributed invalidation, or monitored outbox/CDC/reconciliation.

### 14.3. Tests oriented toward post-update contracts

~~~gherkin
Scenario: Price update takes effect in cache after commit
  Given PostgreSQL has SKU S with price 1995 cents
    And Redis has cached price 1995 for S
  When calling Spring bean ProductPriceService.changePrice(S, 2095)
    And the price-update transaction has committed
  Then PostgreSQL holds price 2095
    And API GET S returns 2095 per consistency contract
    And repository is called again once the cache entry is invalidated
    And no stale key/cache value remains in use for S
~~~

In this test, **do not** put `@Transactional` on the entire test method when targeting `AFTER_COMMIT`; test-managed rollback can prevent the listener from running. If the implementation uses async invalidation, await conditions with a timeout instead of fixed `Thread.sleep`. If the consistency contract permits staleness for a window, assertions must reflect the real **stale window SLA** rather than demanding unpromised immediacy.

### 14.4. Why `@CacheEvict` on an update method may not be enough

~~~java
@CacheEvict(cacheNames = "catalog-products", key = "#p0")
@Transactional
public void updatePrice(String sku, long newPrice) { ... }
~~~

Both annotations are AOP advice, and **advice ordering and when eviction runs relative to commit** depend on configuration. Do not assert that eviction always runs after DB COMMIT simply because both annotations appear on the same method. Tests must verify timing/races after commit per contract; if post-commit execution is required, implement the mechanism explicitly.

## 15. TTL: expiration is not always immediate deletion

### 15.1. TTL on key creation

For a Redis entry with TTL:

~~~text
SET key value EX 300
  -> Entry has a lifetime of roughly 300 seconds.

TTL key
  -> Remaining seconds per Redis, or status code if
     key does not exist / has no expiration.
~~~

In Spring Cache, TTL is normally configured on `RedisCacheManager`. Some newer Spring Data Redis versions support dynamic TTL/Time-to-Idle depending on configuration; **do not assume every cache hit resets TTL**. Tests must know whether the app uses fixed TTL, sliding expiration, or another policy.

### 15.2. What should TTL tests verify?

1. After a cache miss, the key is populated with expiration per policy.
2. While the key is valid, calls hit and repository count does not increase.
3. After TTL genuinely expires (or via a valid test substitute), the next call misses and repository count increments.
4. The new cache value matches the committed DB state.

Do not assert `TTL == 300` at an arbitrary moment: time decreases once Redis creates the key. Use a reasonable tolerance when checking TTL, such as `0 < TTL <= configuredSeconds`, and distinguish missing keys from keys without expiration.

### 15.3. Avoiding flakiness from `sleep`

A 100 ms TTL test can fail randomly when Docker/CI schedulers lag; testing a 5-minute TTL with `Thread.sleep` is too slow. Better options:

- A dedicated test with a few-second TTL verified via bounded-timeout polling.
- Unit tests verifying TTL calculation logic via a fake clock if the abstraction allows injection.
- For integration tests checking "expired → DB reload" without needing elapsed wall time, explicitly call `cache.evict(key)` and keep a separate TTL test.
- Read TTL from Redis when testing expiration policy without relying on exact second equality.

An explicit `DEL` only proves the eviction path, **not that Redis TTL auto-expiration works**. Keep those two goals distinct.

### 15.4. TTL does not replace version checks

For fast-changing prices/permissions/stock, a short TTL only narrows the *stale window*. If the contract demands "immediately after commit, reads must see the new price", invalidation/versioning and timing tests are required—do not claim a short TTL proves strong consistency.

## 16. Cache stampede: many concurrent requests missing together

A cache key expires right when many clients read concurrently:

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

This is a *stampede* or *thundering herd*: a single cache miss triggers many PostgreSQL queries. Sequential tests will never expose this problem.

### 16.1. Invariants of concurrent miss tests

With 10 concurrent requests for the same key, distinguish:

- **Data invariant:** every request receives the right `ProductView`, with no mixed tenant/price/currency data.
- **Performance/load:** the DB is not overloaded; load count may exceed one if single-flight is absent.
- **Single-flight policy if present:** one request loads while others wait/share its result.
- **Final cache state:** Redis holds a valid entry with a valid TTL.

Do not assert "exactly one DB query" if the implementation only uses plain `@Cacheable` with **no cross-instance stampede protection**. All concurrent requests can observe a Redis miss before any request populates the key.

### 16.2. `sync = true` is not automatically a multi-instance distributed lock

Spring Cache offers `@Cacheable(sync = true)` to ask the provider to synchronize loading for the same key when supported. Yet exact guarantees depend on cache provider, version, configuration, and process scope. Do not assume an annotation gives **distributed single-flight** across multiple JVMs/pods, or a crash-safe Redis lock.

If the product requires strictly one backend load cluster-wide, use a dedicated design such as a distributed lock with timeouts/fencing, per-key coalescing, preloading, or controlled stale-while-revalidate, and test across multiple real application instances. Do not treat a local concurrency test as full distributed proof.

### 16.3. Test synchronization technique

A concurrency test should use `CountDownLatch` or barriers so threads start GETs together, with bounded timeouts and fresh keys:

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

This snippet **extends an existing integration test class that already has `catalogService` and a `sku` fixture**; add collections/concurrency/JUnit imports and lifecycle setup/cleanup. It starts concurrent calls through the Spring-managed service bean, though **it does not guarantee every thread hits Redis GET at the exact same millisecond**. To prove an exact race, insert a test-controlled hook/barrier at the **backend loader boundary** rather than relying on random `Thread.sleep`.

### 16.4. TTL jitter and hot keys

Many keys created together with a fixed TTL can expire simultaneously. TTL jitter or proactive refresh can reduce spikes, but must be designed for the actual cache manager and freshness contract. For sensitive decisions like permissions or checkout prices, do not apply stale-while-revalidate automatically if the business disallows it.

## 17. A subtler race: an old miss overwriting after invalidation

Even when invalidation runs **after commit**, another window remains:

~~~text
T0: Redis lacks key SKU-S
T1: Reader A cache MISS
T2: Reader A SELECT PostgreSQL -> price = 1995 (old result)
T3: Writer B UPDATE PostgreSQL -> price = 2095; COMMIT
T4: Writer B EVICT Redis key SKU-S
T5: Reader A SET Redis key -> 1995 (stale price read at T2)
T6: Reader C cache HIT -> 1995 (stale after T3)
~~~

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant R as Redis
    participant DB as PostgreSQL
    participant B as Writer B
    A->>R: GET SKU-S -> MISS
    A->>DB: SELECT -> 1995
    Note over A: Delayed before populating Redis
    B->>DB: UPDATE price=2095; COMMIT
    B->>R: EVICT SKU-S
    A->>R: SET SKU-S=1995
    Note over R: Stale entry reappears
~~~

A transactional after-commit listener **does not completely eliminate** this race. If the consistency contract forbids reading stale values after a given point, add further protections:

- **Versioned cache keys** tied to data version or epoch: old readers write only to the old-version key, new readers read the new-version key.
- **Versioned cache entries + conditional write/check** so older versions cannot overwrite newer entries.
- **Transactional events/outbox** for durable invalidation and reconciliation while handling event ordering.
- **Short TTL + re-verification at business commit points** when eventual consistency suffices.
- Double-delete/delayed invalidation strategies can reduce probability, yet **are not absolute proof** without formal concurrency bounds.

### 17.1. Designing a controlled race-reproduction test

Instead of calling `sleep` in two threads, place a barrier at the point **after the repository read 1995 and before cache put**, using a test-only `CacheWriter` adapter or hooked loader:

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
  - If contract is eventual consistency only: note staleness and TTL/repair.
  - If contract requires strong freshness: version protection
    must reject the stale put or cause new readers to ignore it.
~~~

You cannot easily place a barrier **between target method return and `CacheInterceptor` put** merely by inserting `Thread.sleep` inside the repository. When exact control is needed, introduce a proper abstraction/hook at the cache-writer layer or a dedicated test component. That is why an integration test should not claim to have "reproduced the race" just because two threads were submitted concurrently.

## 18. Redis unavailable: optimization or hard dependency?

Read models commonly choose between two policies:

### 18.1. Fail-closed

~~~text
Redis GET -> connection timeout/error
       -> controlled request failure
       -> repository may not be called
~~~

This policy makes sense when Redis holds mandatory state (sessions, token revocation, or rate limits) and bypassing Redis introduces security/consistency risks. However, if Redis merely caches a public catalog, fail-closed sacrifices availability unnecessarily while PostgreSQL is healthy.

### 18.2. Fail-open / cache bypass

~~~text
Redis GET -> timeout/error
       -> record cache failure metric/log
       -> read PostgreSQL directly
       -> return right response if DB is healthy
       -> per policy: skip cache PUT to avoid repeated timeouts
~~~

With `@Cacheable`, fallback is not guaranteed by default when Redis throws exceptions. Applications can configure a `CacheErrorHandler` or a resilience adapter on the read path, distinguishing **read error, write error, and serialization error** clearly. Never silently swallow all exceptions without observability, as it hides severe cache outages and risks DB overload.

### 18.3. Redis failure tests must not break the suite's infrastructure

Do not `stop()` a Redis container **shared across multiple Spring TestContexts/test classes** and leave it down for subsequent tests. A Redis outage test can use:

- A dedicated Spring context + private container isolated from the rest of the suite.
- A network fault proxy like Toxiproxy in an isolated test setup, with cleanup/restore.
- An error-injection adapter at the cache boundary to unit-test fallback logic (this does not prove real Redis connectivity, so keep separate real-Redis tests).
- Dedicated failure-testing Testcontainers with bounded timeouts and diagnostics.

### 18.4. Assertions to include

| Policy | When Redis is unavailable | What must be proven |
|---|---|---|
| Fail-open | API can return right DB data | DB read occurred, body accurate, cache error logged/metered |
| Fail-closed | API returns controlled error | No fake 404, no leaked stack traces/secrets |
| Circuit breaker | Bypasses/reconnects per policy | Does not wait for Redis timeout on every request while breaker is open |
| Cache write error | DB returned `ProductView`, Redis PUT fails | Proper HTTP/fallback result; does not turn DB read into "not found" |
| Deserialization error | Entry exists but value cannot decode | Evict/quarantine or fail per policy; never return a bogus default object |

If Redis is down yet the test only queries PostgreSQL directly, the test **has not** verified the application read path or how Spring Cache handles exceptions.

## 19. Observing cache hits/misses in live environments

### 19.1. Useful signals

| Metric/signal | Question answered | Scope to specify |
|---|---|---|
| Application cache hit/miss count | How often did cache abstraction find/miss entries? | Cache name, service/pod, time window |
| DB query count/load count | Did the cache reduce database queries? | Repository method, SQL, SKU/tenant |
| Redis GET/SET/DEL latency | Is Redis becoming a bottleneck? | Command, node, network |
| Cache hit ratio | Ratio of hits to total lookups | Denominator, warm-up period, traffic mix |
| Eviction/expiration rate | Why did keys disappear? | TTL, memory pressure, manual invalidation |
| Redis memory usage | Is cache exceeding memory budget? | Keyspace and eviction policy |
| Cache stale-age | Is returned data fresh enough per contract? | Product version, `updatedAt`, event offset |
| Fallback/error rate | Are reads bypassing Redis and hitting DB? | Cache read/write/deserialize failures |

On the Redis server, `INFO stats` exposes counters like `keyspace_hits`/`keyspace_misses`, yet these are **server-level counters** across all clients and keys—not the per-method hit ratio of one `@Cacheable` method. In integration tests sharing Redis, do not rely on global `keyspace_hits` increments as the sole oracle for your SKU.

Spring Actuator/Micrometer can export cache metrics when supported and configured by the cache manager/provider; do not assume cache hit/miss metrics are **always enabled out of the box** across all `RedisCacheManager` versions/configs. Verify actual metrics are enabled (especially `RedisCache` statistics) if measuring at the Spring Cache layer.

### 19.2. Tracing a specific request

A useful trace includes:

~~~text
traceId=...  GET /api/products/it-cache-a1
    CatalogService.getBySku
    CacheLookup name=catalog-products key=it-cache-a1 outcome=MISS
    ProductReadRepository.loadBySku
      SELECT cache_products WHERE sku=?
    CacheWrite name=catalog-products result=OK
    HTTP 200
~~~

On the next call:

~~~text
traceId=...  GET /api/products/it-cache-a1
    CacheLookup name=catalog-products key=it-cache-a1 outcome=HIT
    HTTP 200
~~~

This is an **aspirational log/trace format**, not default output emitted automatically by Spring Cache. Achieving this requires explicit instrumentation and redaction controls (never log PII or secrets in cache keys).

### 19.3. Performance measurement differs from behavioral testing

After proving correctness with functional integration tests, run separate load tests to measure hit ratio, p95/p99 latency, DB QPS, connection pools, and Redis memory under realistic workloads. **Do not assert "HTTP must take under 5 ms" inside a normal JUnit integration test** on noisy CI runners; that turns functional read-path verification into flaky performance testing.

## 20. Test matrix for the Redis → PostgreSQL read path

| ID | Given | When | Then to observe | Boundary |
|---|---|---|---|---|
| CACHE-01 | Redis key absent; product in DB | First GET | One DB query, Redis populated, accurate HTTP | API + Redis + DB |
| CACHE-02 | Valid entry in Redis | Second GET same key | Repository not called again, accurate body | Cache proxy + Redis |
| CACHE-03 | Redis entry evicted | GET again | Repository called one more time, cache repopulated | Redis + DB |
| CACHE-04 | Key absent in DB and cache | Two GETs | HTTP `404`; with no-negative-cache policy, DB read twice | Cache miss vs. DB miss |
| CACHE-05 | Redis has old price, DB committed new price | GET before invalidation | Staleness observed via version/expected value | Consistency contract |
| CACHE-06 | Update via service emits after-commit invalidation | GET after commit | New price per SLA and key/version policy | Transaction + cache |
| CACHE-07 | TTL configured | Wait for expiry or controlled policy test | Key expires, DB reloads, new TTL valid | Redis expiration |
| CACHE-08 | Multiple requests on cold key | Concurrent run with barrier | Accurate bodies, DB load within contract bounds | Concurrent miss |
| CACHE-09 | Redis unreachable | GET existing product | Fail-open/closed per policy, never turns error into fake 404 | Cache resilience |
| CACHE-10 | Redis holds undeserializable payload | GET | Reject/evict/fallback per contract, never return bad object | Serialization |
| CACHE-11 | DB unavailable, valid Redis entry | GET | Hit may still serve data if policy allows; note freshness | Availability |
| CACHE-12 | Same SKU in two tenants | GET for both tenants | No mixed values/authorization | Cache key design |
| CACHE-13 | Delayed or duplicate price-update event | Multiple invalidations | Does not resurrect old price; eventual repair accurate | Messaging/invalidation |
| CACHE-14 | Repeated/parallel test runs | Isolated SKU fixtures | Order-independent, never wipes other tests' keys/rows | CI isolation |

Distinguish **CACHE-05** from **CACHE-06**: one deliberately induces a stale value to demonstrate risk, while the other uses the real update service to verify the handling policy. Do not treat CACHE-05 returning stale data as "desired production behavior" unless the contract defines an allowed stale window.

### 20.1. Testing DB down during a cache hit

If product requirements permit serving cache hits while DB is unavailable, a dedicated test can:

1. Warm the target key from PostgreSQL while DB is healthy.
2. Intentionally make the repository unable to reach DB **in an isolated test setup**.
3. Call the API and verify the valid Redis entry still returns the right result.
4. Evict the key and call again to verify DB failure handling per policy.

Do not stop a PostgreSQL Testcontainers instance shared by the entire suite without a recovery plan. Also evaluate staleness: returning a cached price when DB is down **is not always allowed** for checkout, authorization, or safety-critical invariants.

### 20.2. Testing multiple tenants/locales with real keys

~~~gherkin
Scenario: Two tenants share a SKU with different prices
  Given tenant A has SKU S at price 1995
    And tenant B has SKU S at price 2995
  When tenant A GETs S first and then tenant B GETs S
  Then tenant A receives price 1995
    And tenant B receives price 2995
    And Redis cache does not share A's entry with B
~~~

If API auth/tenant context alters results, cache keys must include the tenant or the cache structure must prevent cross-tenant sharing. Verifying bodies and repository counts alone is insufficient against security leakage; verify both authorization and physical cache key structure.

## 21. Common mistakes when writing cache tests

| Anti-pattern | Why wrong or weak | Better alternative |
|---|---|---|
| Calling endpoint twice, asserting identical bodies | Does not prove a cache hit | Repository count + Redis key + HTTP body |
| Asserting "call 2 is faster than call 1" | JIT, DB warm-up, and CI jitter add noise | Behavioral assertions; separate benchmarks |
| Mocking `RedisTemplate`/repository and calling it Redis integration | No real Redis or PostgreSQL | Testcontainers and SQL/Redis probes |
| Instantiating `new CatalogService` in test | Bypasses Spring Cache AOP proxy | Inject Spring-managed bean |
| Self-invocation into `@Cacheable` | Bypasses advice in proxy mode | Extract cache boundary to another bean |
| Keying only by SKU in multi-tenant system | Cross-tenant data leak | Include every input affecting the response in key |
| `redis.flushAll()` in `@BeforeEach` | Wipes keys of other tests/processes | Evict exact owner-scoped keys |
| `delete from cache_products` without WHERE | Deletes out-of-scope data | Clean up by fixture SKU |
| Wrapping whole test in `@Transactional` to verify after-commit | Test rollback hides commit/evict timing | Seed committed data, real service tx, independent probe |
| Asserting only Redis key existence | Value may fail deserialization or be stale | Real cache-hit read + version/value assertions |
| Setting 20 ms TTL across all tests | Flaky under heavy CI load | Long TTL for hit/miss, dedicated TTL tests |
| `Thread.sleep` to await invalidation/events | Does not confirm completion | Bounded conditional polling |
| Stopping shared container to simulate Redis outage | Breaks subsequent tests | Dedicated container/context for failure tests |
| Returning `404` on Redis error and passing | Confuses cache infra error with DB not found | Enforce fail-open/fail-closed contract |
| Catching and swallowing all Redis errors silently | Masks outages, spikes DB load | Metrics/alerts/cache error policy |
| Assuming `sync=true` means cluster-wide lock | Provider may support local semantics only | Distributed concurrency tests when required |
| Checking server `INFO keyspace_hits` only | Not scoped to exact key/cache method | Instrument by key/cache, cross-check DB reads |

## 22. Hands-on exercises

### Exercise A — Tracing read paths across calls

Initial state:

~~~text
PostgreSQL: product S -> {name:"A", price:1995}
Redis: no catalog-products::S
Policy: @Cacheable + 5-minute TTL, no negative caching
~~~

Sequence:

1. `GET S` (call 1).
2. `GET S` (call 2).
3. Direct SQL outside the service updates `price = 2095` and commits, **without eviction**.
4. `GET S` (call 3).
5. Evict Redis key `S`.
6. `GET S` (call 4).

Fill in the table:

| GET call | Cache hit/miss | Expected returned price | Cumulative repository call count |
|---|---|---:|---:|
| 1 | Miss | 1995 | 1 |
| 2 | Hit | 1995 | 1 |
| 3 | Hit (stale) | 1995 | 1 |
| 4 | Miss after evict | 2095 | 2 |

**Assumptions:** No other cache layers, no TTL expiration within this window, all requests hit the same key, no other writers/readers, and Redis succeeds. This scenario **intentionally illustrates stale cache**, not an ideal production design.

### Exercise B — Proving real Redis, not in-memory cache

Current test:

~~~java
var p1 = service.getBySku(sku);
var p2 = service.getBySku(sku);
assertThat(p2).isEqualTo(p1);
~~~

**Task:** improve it to:

1. Use the Spring-managed service bean through its proxy.
2. Assert `CacheManager` is `RedisCacheManager` per test config.
3. Seed an isolated SKU in PostgreSQL Testcontainers; evict its exact cache key before When.
4. On call 1, assert repository count `+1`, Redis key present, and accurate body.
5. On call 2, assert repository count **does not increment**; deserialize Redis value as a valid `ProductView`.
6. Evict key, read call 3, and assert repository count `+1`.
7. Clean up the exact Redis key/DB row even when assertions fail.

**Hint:** use `CatalogCacheFlowIT` in section 11 as a template. Do not replace real Redis with Mockito mocks, and do not share `BOOK-73` across the whole suite.

### Exercise C — Choosing policies for critical data

For each item, decide whether stale values are acceptable and at which boundary PostgreSQL must be checked:

| Data | Guiding question |
|---|---|
| Product name | Would 30 seconds of staleness cause significant business harm? |
| Displayed stock | Can UI be stale while checkout protects against oversell via atomic SQL? |
| Checkout order price | Are prices/promotions re-verified before commit? |
| Tenant data permissions | Do keys and invalidation prevent leakage after revocation? |
| Payment status | When is "paid" allowed to appear based on committed events? |

There is no universal answer across all products. Decisions depend on consistency SLAs and risk. Tests must reflect those decisions rather than assuming a cache hit is always right for every data type.

### Exercise D — Cache stampede and post-commit race

Design two separate tests:

**Test 1: Concurrent miss.** Eight clients simultaneously read cold key S absent from Redis. Use a start barrier, assert accurate bodies, and count DB loads. If the contract lacks distributed single-flight, do not assert exactly one load.

**Test 2: Stale repopulation race.** Reader A read the old price but has not put it in cache; writer B commits the new price and evicts; reader A puts the old price. Place a hook/barrier at the **exact boundary**, without `sleep`. Propose a version-aware cache value/key or another consistency strategy so the test has a strong oracle.

### Exercise E — Redis outage

A team wants Redis to be a **bypassable optimization** for the public catalog. Define:

- If Redis GET times out while PostgreSQL is healthy, what status/body should the API return?
- If Redis PUT times out after SQL read succeeds, should the request turn into `500`?
- If both Redis and PostgreSQL fail, what should the client receive per contract?
- Is the increased DB load during Redis bypass protected by circuit breakers/rate limiting?
- Which tests need real Redis/containers, and which can use fault-injection adapters?

**Hint:** fail-open must be implemented with an explicit error policy, metrics/logs, and testing; it does not happen automatically just because a cache sits in front of a repository. Exact outcomes and statuses depend on the product's SLA.

## 23. Checklist for reviewing cache integration tests before CI

- [ ] **Clear read path documented:** client/API → Spring Cache → Redis → repository → PostgreSQL.
- [ ] Cache miss distinguished from database miss, cache hit from HTTP cache/CDN hit.
- [ ] Fixtures seeded with isolated SKUs/keys prior to tests, committed in PostgreSQL before requests.
- [ ] Spring-managed service invoked through proxy; caching enabled and `CacheManager` is real Redis.
- [ ] Redis and PostgreSQL run via Testcontainers with drivers/connection details pointing to dynamic endpoints.
- [ ] First read starts with Redis key absent, never assuming a "reused container" starts empty.
- [ ] After miss, assert accurate `ProductView`, repository queried PostgreSQL, and Redis holds the entry.
- [ ] After hit, assert repository was not re-invoked and returned body/value retains its meaning.
- [ ] Eviction and expiration tests are **two separate scenarios**.
- [ ] Nonexistent product test verifies explicit negative caching/null policy.
- [ ] Post-commit DB update and invalidation tested, noting consistency/staleness limits.
- [ ] Key rules include tenant/currency/locale/permissions to prevent cross-caller data leakage.
- [ ] Redis failure tests follow fail-open/fail-closed policy without mistaking connection errors for `404`.
- [ ] Real serialization through Redis and value readback verified on cache hit.
- [ ] Concurrency tests included if product requires stampede or stale-repopulation protection.
- [ ] Counters/metrics scoped by key/cache name; never rely solely on latency or global Redis `INFO`.
- [ ] No `FLUSHALL`, `FLUSHDB`, or `TRUNCATE` on shared resources to clean up one scenario.
- [ ] No `@Transactional` on tests verifying service commits and after-commit eviction.
- [ ] Redis/DB container lifecycles align with Spring TestContext caching; Docker runners have sufficient resources.
- [ ] Bounded timeouts, correlation IDs, appropriate SQL/Redis logs, and CI failure diagnostics are in place.
- [ ] Build/CI actually executes `*IT` classes; green status is not due to skipped integration suites.

## 24. Summary

**Cache miss and cache hit are two distinct read paths, not two kinds of HTTP responses.** With cache-aside in Spring, a miss travels from the `@Cacheable` proxy to Redis, then down to the real repository and PostgreSQL before populating the cache; a hit fetches the serialized value from Redis and skips the database query. Reliable integration tests must prove **both business content and actual read source** using Redis keys, owner-scoped repository/query counters, and independent SQL probes—never latency alone or comparing two identical JSON responses.

Cached values must also respect freshness, tenant, currency, and transaction-boundary contracts. Post-commit updates, eviction, TTL, negative caching, concurrent misses, stale repopulation, Redis outages, and serialization issues can all produce wrong data even when the cache "hits". Combining JUnit, Spring TestContext, PostgreSQL + Redis Testcontainers, isolated fixtures, and boundary-specific assertions catches these bugs early and keeps integration suites reliable in CI.
