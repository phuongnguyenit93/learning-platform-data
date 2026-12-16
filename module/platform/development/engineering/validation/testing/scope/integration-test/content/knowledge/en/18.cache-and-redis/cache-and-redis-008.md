# Unavailable Cache Dependencies and Fallback Behavior

> **Chapter:** Cache and Redis  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## Learning objectives

After completing this lesson, you will be able to:

1. Determine whether a cache is a **performance accelerator** or a **mandatory decision source**, and choose the right policy when Redis is unavailable.
2. Distinguish **cache miss**, **cache outage**, **request timeout**, **malformed cache value**, **stale cache**, and **backend database outage**.
3. Explain **fail-open**, **fail-closed**, reading from the database, controlled stale usage, or deliberate errors; understand why no single fallback fits every API.
4. Design tests covering **API → service → real Redis/PostgreSQL** using JUnit 5, Spring Boot, Spring Cache, and Testcontainers.
5. Handle `CacheErrorHandler`, timeouts, retries, circuit breakers, cache keys/TTL, invalidation, data security, and consistency.
6. Test connection drops, slow Redis, simultaneous Redis and database outages, Redis recovery, cache stampedes, and concurrent request behavior.
7. Write oracles separating HTTP responses, committed database data, cache access counts, response times, logs/metrics, and out-of-scope aspects.
8. Isolate fixtures, dynamic ports, connection pools, and cache lifecycles so integration tests do not flake in CI.

## 1. Scenario: can the API still serve requests when Redis goes down?

Suppose an e-commerce system exposes `GET /products/{sku}`. Products live durably in PostgreSQL; Redis holds temporary copies of product names and prices to reduce database load. Normal read flow:

```mermaid
flowchart LR
    Client["HTTP client"] --> API["Spring MVC / ProductController"]
    API --> S["ProductCatalogService"]
    S -->|"GET product:key"| R[("Redis cache")]
    R -->|"hit"| S
    R -.->|"miss / unavailable"| S
    S -->|"query on miss/fallback"| DB[("PostgreSQL")]
    DB --> S
    S -.->|"best-effort populate"| R
    S --> API
```

If Redis refuses connections while PostgreSQL stays healthy, an API reading a **public product catalog** can continue returning data from PostgreSQL. Requests may run slower and database load rises.

For another API using Redis to store **account lock states, anti-fraud quotas, or revoked tokens**, "skipping Redis and allowing access" becomes a security breach. Such cases require a genuinely trustworthy backup authority or rejecting requests per policy.

**Testing questions go beyond "Does the API return 200?":**

- Did the request take the real fallback branch and return **valid data, not hardcoded defaults**?
- Did it query the real database rather than a stub programmed to always succeed?
- When Redis hangs, do requests finish or fail within bounded deadlines?
- If PostgreSQL also fails, does the app return a clear error rather than faking success?
- When the cache recovers, is stale data prevented from being misread?
- When many requests fall back together, can the database handle the load and preserve invariants?

## 2. Identify Redis's role before choosing a fallback

Not everything placed in Redis is a "skippable cache".

| Redis use case | Role | Policy when unavailable (confirm requirements) |
|---|---|---|
| Public product catalog / feature content | Copy reconstructible from PostgreSQL | Can read DB with controlled performance degradation |
| Public profile with TTL and non-sensitive data | Bounded-lifetime copy | Can fall back to DB; stale allowed only if contract permits |
| Display prices or stock counts | Mutable data where errors carry impact | Prefer source of truth; avoid stale if misquoting/misordering risks exist |
| Token revocation / login state | Security decision | **Must not allow by default** when status cannot be verified |
| Anti-abuse rate limiter | Safety and resource control | Needs fail-closed policy or reliable alternative; fail-open invites abuse |
| Financial transaction idempotency keys | Prevents double processing | Needs DB/constraint or durable guarantee; skipping risks duplicate charges |
| Distributed locks | Concurrent access coordination | Never proceed as if holding the lock; lock loss breaks safety |
| Redis-only queue/job state | Potentially primary queue datastore | No automatic DB fallback; rely on durability contract |

**Rule:** fail-open only when the cache is **neither the source of truth nor a safety-invariant guard**. If unsure which component is authoritative, clarify the architecture before asserting "Redis down must still return 200".

### Defining fail-open and fail-closed

- **Fail-open (controlled continuation):** a cache failure does not prevent reads from using another source. E.g., Redis `GET` fails → query PostgreSQL and return a valid record.
- **Fail-closed (deny or guarded degradation):** unable to verify a safety condition, so refuse the risky action. E.g., unable to verify quota when Redis is mandatory → return contract error.
- **Stale fallback:** serve an older copy with an age limit, only if requirements explicitly tolerate that update lag.
- **Graceful degradation:** core functionality remains available while secondary parts drop out (e.g., omit recommendations while product details still come from DB).

"Fail-open" **does not** mean ignoring exceptions across every cache operation. Failures on `GET`, `PUT`, and **invalidation** have distinct consequences.

## 3. Failure types to distinguish in integration tests

A `cache.get(key)` returning no value can stem from very different causes:

| State | Observable signal | Right behavior to consider |
|---|---|---|
| **Cache miss** | Redis healthy, key absent | Load from source of truth; optionally populate cache |
| **Redis refused/disconnected** | Connection fails, resets, or pool fails | Fall back to DB if permitted; emit cache-down metrics |
| **Redis slow/timeout** | Command misses deadline | Bounded fallback; never hang indefinitely |
| **Wrong credentials/ACL** | Redis returns auth/permission error | Report misconfiguration, never treat as normal miss; fallback still needs bounds |
| **Corrupt key/value or bad serializer** | Deserialization/format exception | Never return arbitrary defaults; optionally fetch DB, emit telemetry, handle invalidation safely |
| **Redis Cluster failover/redirect** | Route changes, `MOVED`/`ASK`, or reconnects | Client handles per config; avoid infinite retries |
| **Cache hit yet stale** | Old cached value still served | Fix via TTL/invalidation/versioning, not catching exceptions |
| **DB unavailable on cache miss** | Cache healthy, PostgreSQL query fails | Return error or policy-approved stale; never fabricate data |
| **Both Redis and DB unavailable** | No healthy source | Error/fail-closed or explicitly approved bounded stale |

Never write `when(cache.get()).thenReturn(null)` and claim "Redis disconnect is tested". That simulates a **cache miss**, not a network/driver failure.

Likewise, deserialization errors often appear right after deploying incompatible value schemas. Testing only `RedisConnectionFailureException` misses incompatible-payload errors even if both trigger fallback policies.

## 4. Cache-aside on reads: normal vs. fallback

Suppose PostgreSQL is the source of truth for the product catalog. An ideal cache-aside read:

```text
GET /products/BOOK-001
  ├─ Cache HIT -> return data meeting freshness policy
  ├─ Cache MISS -> query PostgreSQL -> best-effort cache PUT -> return data
  └─ Cache ERROR -> record error -> query PostgreSQL -> return data
                         └─ cache PUT may fail without changing read result
```

**Mandatory conditions:** the `ERROR` branch must never return a bogus default, must never treat Redis connection failures as `product not found`, and must never turn a PostgreSQL exception into a fake HTTP `200`.

### Decision table for read APIs

| Redis GET | PostgreSQL | Cache PUT | Expected public catalog API outcome |
|---|---|---|---|
| Valid hit | No read needed | None needed | Return hit data per contract |
| Miss | Succeeds | Succeeds | Return DB data and populate cache |
| Miss | Succeeds | Fails | Return DB data, record cache-write failure |
| Error/timeout | Succeeds | May also fail | Return DB data if fail-open policy applies; record fallback |
| Miss/error | Product absent | None | Return `404` per contract, never `500` due to cache miss |
| Error/timeout | DB error | Impossible | Return controlled service error; never pretend product exists |
| Old hit within TTL | Not queried | None | May return stale **if data consistency policy permits** |

Receiving `200` during a Redis outage is only step one. **Oracles** must confirm exact `sku`/`price`/`currency` from PostgreSQL—not hardcoded bodies or expired stale data.

## 5. Write-path caching and invalidation cannot be handled like GETs

On product updates, after writing PostgreSQL you may need `EVICT productBySku[sku]` or a cache refresh. This is a far more sensitive consistency boundary than cache population:

```mermaid
sequenceDiagram
    participant API as Product API
    participant DB as PostgreSQL
    participant R as Redis
    API->>DB: BEGIN, UPDATE product
    DB-->>API: COMMIT
    API->>R: EVICT cached product
    R--xAPI: Timeout
    Note over API,R: DB is updated, old cache key may persist
```

If all Redis exceptions are simply ignored, the app may report "update succeeded" while stale keys keep serving across instances. Depending on the consistency contract, you need:

- Short TTLs / bounded data lifetimes per requirements.
- **Versioned keys**: readers learn new versions from a verified consistent source rather than swapping key strings blindly without versioning mechanics.
- Post-commit invalidation with **durable retries** (e.g., outbox events), monitoring, and idempotency.
- Conditional updates or explicit consistency strategies instead of best-effort deletion for critical data.
- Where strong freshness is mandatory, direct DB reads or explicit cache-coherence guarantees; if unachievable, report degraded state per policy.

If eviction fails **after DB commit**, throwing an API exception does not automatically roll back DB. Client retries can trigger duplicate side effects if the API is not idempotent. Tests must inspect both **committed DB state** and **cache staleness risk** rather than asserting exceptions or HTTP status alone.

### Specifics with transactions and Spring Cache

`@CacheEvict`, `@CachePut`, and `@Transactional` interact via specific AOP/transaction ordering depending on configuration and proxy invocation. Never assume annotations guarantee atomic commits across Redis and PostgreSQL. Spring options like transaction-aware cache managers can defer certain cache operations until after transaction commit, yet **Redis and PostgreSQL never become one distributed transaction** via annotations alone.

To prove invariants, integration tests must inject Redis failures **at the exact update/evict stage**, query DB after the request, and read cache after Redis recovers. You cannot infer "never stale" from a healthy-Redis happy-path test.

## 6. Fail-open by feature, not globally across the entire Redis connection

A single Redis instance often serves multiple concerns: catalog cache, session storage, distributed rate limiters, and idempotency keys. Having a global `CacheErrorHandler` swallow exceptions does not make **all Redis operations** safely fail-open: many code paths use `RedisTemplate` directly, Lua scripts, or session stores outside Spring Cache AOP.

Even within the same Redis cache, policies differ:

| Feature | Allowed to serve data when Redis is down? | Additional tests required |
|---|---|---|
| Public product name | Yes, via authoritative PostgreSQL | No wrong data, bounded response times, DB load surge |
| Internal price quote | Depends on freshness rules | Never serve stale prices past contract limits |
| Session auth | Not by default | Token/session checks must not fail-open |
| Request limiter | Not by default | Never exceed abuse limits without backup protection |
| Idempotent payment | Never skip duplicate checks | Unique constraint / durable DB idempotency |

**Design rule:** fail-open vs. fail-closed decisions belong to **business contracts and security policies**, never as a side effect of "adding `catch (RuntimeException)` inside the Redis adapter".

## 7. Timeout budgets, retries, and circuit breakers when Redis stalls

If cache lookups normally finish in milliseconds yet connections hang for seconds, a DB fallback can still deliver right data **too late**. Correctness includes both content and **deadlines**.

Example 800 ms request budget (illustrative numbers, not a universal SLO):

```text
HTTP deadline:                        800 ms
  Redis GET connection/command:       max 100 ms
  PostgreSQL query:                   max 400 ms
  Serialization/response + margin:    remaining budget
```

Never set a 2-second cache timeout while expecting the API to complete within 800 ms. Also avoid stacking retries that blow past the total budget.

### Different kinds of timeouts

| Timeout | Protects against | What tests must measure |
|---|---|---|
| Connection timeout | Unreachable Redis within limit | Redis down / host unreachable |
| Command/read timeout | Command sent with no timely reply | Redis under `CLIENT PAUSE` / fault-injected latency |
| Borrow/pool timeout | Exhausted connection pool | High request concurrency |
| HTTP overall deadline | Total API processing time | Fallback does not exceed limits |
| DB query/transaction timeout | Slow database during fallback | Never hold requests/connections forever |

In Spring Boot, exact property names depend on version and Redis client. For example, Spring Boot 3.x/Lettuce projects commonly set:

```properties
spring.data.redis.connect-timeout=500ms
spring.data.redis.timeout=500ms
```

Verify this sample config on your **actual library versions** rather than assuming every Redis command strictly times out at 500 ms across all topologies and retry settings.

### Retries do not automatically improve resilience

When Redis is down, hundreds of concurrent requests retrying connections repeatedly exhaust threads, queues, and pools. Healthy policies usually apply:

- Very few or **zero retries on the request path** for cache-aside reads with fast DB fallbacks.
- Circuit breakers or temporary Redis bypass during prolonged outages, with half-open probing and metrics.
- Bounded deadlines, backoff, and jitter if retrying; never exceed the request budget.
- Rate limits/bulkheads guarding **DB fallbacks**, since Redis outages can stampede the database.
- Controlled cache warm-up on recovery rather than letting every request repopulate at once.

**Circuit breakers do not substitute for data:** they merely skip calling a broken dependency temporarily; requests must still read the authoritative source or fail per policy. Tests must verify that behavior rather than merely asserting "breaker is OPEN".

## 8. Stale fallback: serving old values must have strict bounds

Some designs maintain a **local/L1 cache** to survive Redis (L2) outages. Yet if local caches hold old versions or overly long TTLs, stale fallbacks become hazardous.

```text
Read:
  1. Redis L2 healthy? → read value + verify validity/version
  2. Redis unavailable:
       a. Query authoritative PostgreSQL (preferred if healthy)
       b. If DB also fails:
            - Use L1 stale ONLY if contract permits
              and entry age <= maxStaleAge
            - Otherwise return defined error
```

### Three freshness policies

| Policy | Behavior when cache/DB are unhealthy | Suitable data types |
|---|---|---|
| **No stale permitted** | Cannot read trusted source → error | Access permissions, checkout prices, payment status |
| **Bounded stale** | Serve copy at most 30s old, with telemetry | Slowly changing public content if approved |
| **Stale-while-revalidate** | Serve valid stale and refresh asynchronously | Content allowing update lag with controlled workers |

Redis TTL **does not enforce `maxStaleAge` after a Redis outage**: once a copy leaves Redis into local memory, it needs its own timestamp/version and independent age checks. In tests, use controllable clocks/fixtures instead of long flaky `Thread.sleep` calls.

### Negative caching case

Caches may store "product absent". Checking only for `null` fails to distinguish **cache miss**, **negative-cached 404**, and **cache error**. A product created right after caching "not found" can suffer false 404s until TTL expires. Negative caching needs short TTLs, invalidation, and "create after negative hit" tests whenever timely visibility matters.

Never return defaults like `stock=0` or `authorized=true` on Redis errors just to avoid exceptions; that introduces business corruption or security holes.

## 9. Spring Cache: `@Cacheable` and `CacheErrorHandler`

Spring Cache can back `@Cacheable` with `RedisCacheManager`. By default, provider errors **are not necessarily swallowed**: you need an explicit error policy to fall back to DB when Redis `GET`/`PUT` fails.

### Cache-aside example for product name

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {
    private final JdbcTemplate jdbc;

    public ProductCatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "productName", key = "#sku")
    public String findName(String sku) {
        return jdbc.queryForObject(
            "SELECT display_name FROM products WHERE sku = ?",
            String.class, sku);
    }
}
```

Execution must pass through the **Spring-managed proxy**: `new ProductCatalogService(...)` or `this.findName(...)` self-invocation inside the same bean bypasses caching advice. Tests calling Java methods directly cannot claim to test Redis.

### Illustrative policy: ignore GET/PUT errors, never ignore EVICT/CLEAR

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class ProductCacheFailurePolicy implements CachingConfigurer {
    private static final Logger log =
        LoggerFactory.getLogger(ProductCacheFailurePolicy.class);

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException ex, Cache cache, Object key) {
                // Real metrics should classify operation/error.
                log.warn("Cache GET failed for {}", cache.getName(),
                    ex);
                // Swallow: @Cacheable can invoke target method -> DB.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException ex, Cache cache,
                    Object key, Object value) {
                log.warn("Cache PUT failed for {}", cache.getName(),
                    ex);
                // Swallow: successful DB read can still return result.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException ex, Cache cache, Object key) {
                // Invalidation is a correctness issue, never fail-open
                // unconditionally under this example policy.
                throw ex;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException ex, Cache cache) {
                throw ex;
            }
        };
    }
}
```

**Important limits of this example:**

1. Applies only to **Spring Cache AOP**; direct `RedisTemplate`, Redis sessions, rate limiting, or distributed locks do not inherit this handler automatically.
2. Swallowing a **GET error** lets Spring Cache treat it as uncached and invoke the target business method. Swallowing a **PUT error** lets the method's result still return.
3. Throwing on EVICT/CLEAR only **detects the error**—it **does not restore atomicity**. If DB already committed, the API may error while the new row persists; design consistency/invalidation retries per section 5.
4. For data demanding strong freshness, never apply this fail-open handler blindly just because a method uses `@Cacheable`.
5. Never log tokens/PII inside cache keys or values; the snippet logs only cache name and stack trace. Production systems should emit metrics and rate-limit logs during Redis outages.
6. Requires real `RedisCacheManager`, Redis serialization, and `@EnableCaching`; the handler has no effect if tests swap in `ConcurrentMapCacheManager` or bypass proxies.

If the handler is registered yet API tests still return `500` when Redis stops, check exception types, selected cache managers, proxy traversal, and any direct Redis calls outside Spring Cache abstraction.

## 10. Spring MVC endpoint to test real execution paths

Illustrative controller using the service above for public data only:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductCatalogService catalog;

    public ProductController(ProductCatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{sku}")
    public Map<String, String> getProduct(@PathVariable String sku) {
        return Map.of("sku", sku, "name", catalog.findName(sku));
    }
}
```

If no row matches, `JdbcTemplate.queryForObject` throws `EmptyResultDataAccessException`; real apps map that to `404` with a stable error body. The test below uses a seeded SKU, illustrating the success read and Redis failure paths.

**Do not confuse boundaries:** `@WebMvcTest` with a mocked `ProductCatalogService` tests controller/JSON mapping, **not** Redis unavailability → PostgreSQL fallback. To test fallback, keep real service/JDBC/Redis beans in the application context.

## 11. Integration test: Redis down while PostgreSQL stays healthy

Test objectives:

1. Start **real Redis** and **real PostgreSQL** via Testcontainers.
2. Seed a committed product.
3. Call the API over a **real HTTP socket**; first read queries DB and populates cache.
4. Confirm the key was actually written into Redis—avoiding green tests where caching was never active.
5. Make Redis unavailable, then update PostgreSQL data to create a distinguishing oracle between cached vs. DB values.
6. Send a new HTTP request; the API must return the **new PostgreSQL value**, neither serving stale cache nor returning HTTP 500.

### JUnit 5 + Spring Boot + Testcontainers example

Assumes the application provides `ProductController`, `ProductCatalogService`, and `ProductCacheFailurePolicy` from sections 9–10, plus migrations creating `products(sku PRIMARY KEY, display_name)`.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.cache.type=redis",
        "spring.data.redis.connect-timeout=500ms",
        "spring.data.redis.timeout=500ms"
    })
class RedisOutageProductHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("catalog_it")
            .withUsername("it")
            .withPassword("it");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void registerEndpoints(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redisStrings;

    @Test
    void redisFailureFallsBackToCommittedPostgresValue() {
        String sku = "BOOK-" + UUID.randomUUID();
        jdbc.update(
            "INSERT INTO products(sku, display_name) VALUES (?, ?)",
            sku, "Original name");

        ResponseEntity<JsonNode> first = http.getForEntity(
            "/products/{sku}", JsonNode.class, sku);
        assertThat(first.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(first.getBody()).isNotNull();
        assertThat(first.getBody().path("name").asText())
            .isEqualTo("Original name");

        // This cache name + prefix uses RedisCacheManager default;
        // adjust if your project customizes prefixes.
        assertThat(
            redisStrings.hasKey("productName::" + sku))
            .isTrue();

        // Single outage scenario in its own dedicated class:
        // do not reuse a stopped Redis container for subsequent tests.
        redis.stop();

        // Source of truth changes; pre-outage cached value is now stale.
        jdbc.update(
            "UPDATE products SET display_name = ? WHERE sku = ?",
            "Updated name", sku);

        ResponseEntity<JsonNode> afterOutage = http.getForEntity(
            "/products/{sku}", JsonNode.class, sku);
        assertThat(afterOutage.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(afterOutage.getBody()).isNotNull();
        assertThat(afterOutage.getBody().path("sku").asText())
            .isEqualTo(sku);
        assertThat(afterOutage.getBody().path("name").asText())
            .isEqualTo("Updated name");
    }
}
```

**Limits of the sample:** this is illustrative code not compiled/executed against a specific repository. It requires Spring Boot Web, Spring Data Redis/Lettuce, `@EnableCaching`, a real `RedisCacheManager`, Spring JDBC, PostgreSQL migrations, Spring Boot Test, JUnit, AssertJ, and Testcontainers. `StringRedisTemplate` checks the key while Redis is **healthy**; do not call it after `redis.stop()`. Keep **one test method in a dedicated class** because stopping the container impacts subsequent scenarios. `@DirtiesContext` prevents reusing a context bound to a stopped Redis endpoint. Manage container start/stop and ports per your actual Testcontainers/Spring Boot versions.

### Why warm the cache and verify the key first?

If `@EnableCaching` were missing or `ProductCatalogService.findName` hit self-invocation bypassing AOP, both HTTP requests would query PostgreSQL and still return "Updated name". Checking only the post-outage response **does not prove a cache failure occurred**. Verifying the Redis key before stopping Redis proves the normal cache path was active.

### Why update DB after stopping Redis?

It creates a **distinguishing oracle**: the previously cached value was `"Original name"`, while current authoritative truth is `"Updated name"`. Seeing `"Updated name"` after the outage—combined with prior proof that cache was populated—proves the fallback path queried DB.

However, this test does not yet measure **DB query counts**, response latency, or recovery effects. When those are acceptance criteria, add metrics/tracing, DB query counters, or dedicated fault-injection tests rather than extrapolating from body assertions alone.

### Why stopping Redis does not cover every failure mode

`redis.stop()` mainly triggers **connection refusal/disconnection**, leaving out:

- Redis stays connected yet responds slowly.
- One-way packet drops between client and server.
- Packet loss, jitter, or mid-request connection resets.
- Bad ACLs/credentials, command-specific errors, or cluster failovers.
- Recovery inside the same application context without changing endpoints.

Use this class as **one outage proof**, not full resilience coverage.

## 12. Fault injection to test timeouts and recovery

To keep the Redis container alive while disrupting **the network link**, use a test network proxy like **Toxiproxy** inside Testcontainers:

```mermaid
flowchart LR
    APP["Spring Boot / Lettuce"] -->|"Redis host:port = proxy"| TOXI["Toxiproxy"]
    TOXI --> REDIS[("Redis container")]
    APP --> PG[("PostgreSQL container")]
    TEST["JUnit fault controller"] -.->|"add latency / cut link / restore"| TOXI
```

**Tests must point the Spring Redis client at the proxy** from startup. If the app still targets Redis's mapped port directly, cutting the proxy causes no real outage and tests go falsely green.

Test plan:

```text
GIVEN PostgreSQL and Redis are healthy
  warm key and verify cache hit
WHEN proxy blocks traffic to Redis
  GET product
THEN API falls back to PostgreSQL within deadline
WHEN proxy link is restored
  wait boundedly for client reconnect
  GET product
THEN cache repopulates and never serves stale values
```

### Cutting the link differs from adding latency

| Fault | How observed | Oracle |
|---|---|---|
| Cut link | Client loses Redis communication | DB fallback or fail-closed per policy |
| Latency > Redis command timeout | Cache operations time out | API still replies within bounded deadline |
| Packet loss/reset | Intermittent command failures | Business invariants intact, metrics record errors |
| Redis restored | Commands succeed again | No policy-violating stale data; breaker/reconnect recovers |
| DB slow while cache down | Simultaneous dependency degradation | HTTP deadlines and error policies respected |

Fault-control APIs differ across Toxiproxy/Testcontainers versions; check your exact version when implementing. Never use `Thread.sleep(5000)` to simulate a broken Redis: sleeping the test thread does not slow Spring's network commands.

### Separate recovery tests from container-stop tests

If you call `redis.stop()` and `redis.start()` again, the mapped host port **may change** while Spring's cached context/connection pool keeps the old URL. A failure then does not prove the Redis client failed to reconnect. To test recovery on the same endpoint, use a proxy exposing a **stable port across the test run** or matching network/lifecycle configs, then observe reconnection and repopulation.

## 13. Separating HTTP contracts, cache integration, and database invariants

A well-structured suite typically splits into:

| Test | Real components | Substitutable | Evidence |
|---|---|---|---|
| `@WebMvcTest` product response | MVC/controller/Jackson | Mocked service | Mapping, validation, and JSON output |
| Normal Redis cache path IT | Real `CacheManager`/Redis and service | Controller optional | Miss → DB → populate; subsequent hit skips DB |
| Redis outage HTTP IT | Real HTTP server, service, Redis/PG | Never replace cache/repository | Redis fails yet API falls back to DB accurately |
| Cache timeout IT | Real Redis client through fault proxy | Real Redis behind network fault | Deadlines/retries/breakers/fallbacks |
| Cache recovery IT | Real Redis/DB + proxy | Keep cache policy real | Restores without staleness, repopulates/hits |
| Cache invalidation IT | Real write service, DB, Redis | Unrelated external providers | DB commit/invalidation and reader freshness |
| Authorization fail-closed IT | Real policy/authorization decision path | Third parties stubbed per contract | Redis failure never defaults to allow |

Not every test needs `@SpringBootTest(RANDOM_PORT)`: focused `@Cacheable` + DB tests can use a non-web Spring context, while HTTP public-path tests need real HTTP endpoints when in scope. **Annotation names never replace proof that the target boundary was exercised.**

## 14. Invalidation, consistency, and database transactions

Redis does not join the same atomic transaction as PostgreSQL in standard Spring Boot apps. A DB `@Transactional` does not roll back Redis `DEL`/`SET` alongside the DB.

### Two error-prone execution schedules

**A. Evict before DB commit:**

```text
T1: BEGIN
T1: UPDATE products SET display_name='New'
T1: DEL Redis productName::sku
T2: GET Redis key -> miss
T2: SELECT PostgreSQL -> sees 'Old' because T1 is uncommitted
T2: SET Redis = 'Old'
T1: COMMIT
After T1 commits, Redis still holds 'Old'
```

This is a **repopulation race**: even though `DEL` succeeded, another reader repopulated cache from pre-commit DB state. Deferring invalidation until after commit prevents part of these schedules, yet does not eliminate all cache-aside races.

**B. DB commits then evict fails:**

```text
T1: BEGIN; UPDATE products -> 'New'; COMMIT
T1: DEL cache key -> Redis timeout
T2: GET cache key -> 'Old' if Redis recovers with old key intact
```

A `500` response after an eviction failure does not mean T1 rolled back. Client retries can duplicate mutations unless the write is idempotent.

### Evidence needed in tests

| Scenario | What to orchestrate | Oracle |
|---|---|---|
| DB update, evict succeeds | Warm cache → update → commit → read | New value returned; no staleness past freshness rules |
| Invalidation fails right after commit | Warm cache → DB commit → Redis evict fault | New DB committed; failure recorded; staleness bounded or repaired |
| Redis outage spans DB update | Redis down during DB update | DB fallback serves new value while Redis is down |
| Redis recovers post-outage | Redis holds stale key or was flushed per scenario | Never serves stale violating TTL/version policy |
| Reader repopulation race | Orchestrate miss/DB snapshot/commit/SET | Stale result never survives beyond consistency contract |

For strict freshness data, read PostgreSQL directly for critical decisions (e.g., checkout prices), verify versions against a trusted source, or adopt a durable invalidation protocol. Never treat long TTLs as a fix for consistency bugs.

### Outbox for invalidation

One approach inserts `ProductUpdated` into an outbox **within the same DB transaction**, and a post-commit worker issues idempotent invalidation with retries. Benefit: if Redis is down, invalidation intent endures durably and retries later.

**Limit:** asynchronous outboxes still introduce lag between DB commit and cache eviction. If the API promises every read right after an update sees the new value, add explicit consistency mechanisms or temporary cache bypass; outbox alone does not prove immediate *read-your-writes*.

## 15. Operations that must never fail-open arbitrarily

### Authorization and session revocation

Suppose an API revokes access using a revocation set in Redis. If Redis disconnects and code does:

```java
try {
    return !revokedTokens.contains(tokenId);
} catch (RuntimeException redisFailure) {
    return true; // DANGEROUS: allows access when verification failed!
}
```

the system can admit revoked tokens. If Redis is the sole authoritative source for revocation checks, the safe policy may be **deny/503** when unverifiable, or consulting a genuinely trusted secondary source per design.

Mandatory tests:

1. Use test tokens/identities under the verified policy.
2. Redis healthy: valid tokens allowed and revoked tokens denied accurately.
3. Inject outage **before** running the revocation check.
4. Send a request with an at-risk token; assert the **protected action is not performed** when revocation cannot be verified.
5. Verify no DB side effects occurred—do not assert HTTP status alone.

**Never apply the product-catalog fail-open pattern** to security data without explicit threat modeling and requirements. Systems using offline-verifiable credentials or other revocation mechanisms may use distinct policies, yet must test against their exact commitments.

### Rate limiting

If multiple service instances share Redis as a token bucket, falling back to **local-only counters** during Redis outages breaks global limits. For endpoints facing abuse risks, degraded options include tightened local quotas, fail-closed on sensitive actions, or an alternate reliable limiter. Policies must specify handling of legitimate traffic and client retries.

### Distributed locks / idempotency

If Redis manages locks for critical mutations, lock timeouts or disconnects **never prove** the caller still holds exclusive access. Never let code proceed with financial mutations assuming an expired lock still protects it. Enforce fencing tokens, DB constraints, and transactional invariants per design; tests must fire **two concurrent requests** and assert zero double updates.

Never rely solely on a Redis cache key for idempotency when mutations have irreversible side effects. A durable uniqueness constraint or transactional idempotency record may be required.

## 16. Cache stampede during Redis outage: correctness under concurrent load

One isolated request falls back fine, yet 100 requests hitting cache misses/outages together can flood PostgreSQL—a **thundering herd / cache stampede**.

```text
Normal:
  100 HTTP requests -> Redis HIT -> few DB queries

Redis down:
  100 HTTP requests -> Redis ERROR
                    -> 100 simultaneous DB queries
                    -> DB pool queue / timeout / database overload
```

### Mitigation mechanisms

| Mechanism | How it helps | Risks / limits |
|---|---|---|
| Bounded Redis timeout | Avoids pinning each request long at cache | Many requests still spill to DB |
| DB connection pool / bulkhead | Caps concurrent DB work | Rejects overflow requests; needs explicit error contract |
| In-process per-key single-flight | Coalesces concurrent loads for same key | Does not coordinate across service instances |
| Short-lived local cache | Cuts DB QPS when Redis is lost | Needs stale/memory/invalidation policy |
| Circuit breaker | Stops hammering broken Redis | Does not stop DB stampedes on its own |
| TTL jitter and cache warming | Prevents simultaneous key expirations | Does not stop stampedes during full cluster outages |
| Graceful load shedding | Protects source of truth under overload | Needs clear request prioritization and status codes |

### Targeted concurrency test

A test can run an `ExecutorService` with 20 workers and a `CountDownLatch` releasing all simultaneously once the Redis fault is active:

```java
int users = 20;
ExecutorService pool = Executors.newFixedThreadPool(users);
CountDownLatch start = new CountDownLatch(1);

try {
    List<Future<ResponseEntity<String>>> futures =
        new ArrayList<>();
    for (int i = 0; i < users; i++) {
        futures.add(pool.submit(() -> {
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return http.getForEntity(
                "/products/{sku}", String.class, sku);
        }));
    }
    start.countDown();

    for (Future<ResponseEntity<String>> result : futures) {
        ResponseEntity<String> response =
            result.get(10, TimeUnit.SECONDS);
        // Assert status + data per DB-protection policy.
    }
} finally {
    start.countDown();
    pool.shutdownNow();
}
```

This is a test harness snippet; add `java.util.List`, `ArrayList`, `java.util.concurrent.*` imports, `sku` fixture, and configured HTTP client. It **does not imply** every request must return `200` under load: policies may return controlled `503`s to shield the DB. Real assertions must check QPS/latency/connection pools and business correctness per SLO.

**Do not start with sleep:** the latch aligns a near-simultaneous start; enforce completion and deadlines via `Future.get(timeout)`. With multiple instances, single-flight in one JVM is insufficient; test matching topologies or document limits.

## 17. Redis recovery: recovery does not mean every value is valid

After an outage, at least three states can occur:

1. Redis restarted and **lost cached keys**; first reads miss, load DB, and repopulate.
2. Redis/network reconnected with **old keys still present**; stale values remain if invalidations were missed during the outage.
3. Client pools or circuit breakers remain open/degraded even though the server is healthy; recovery requires time or health probes.

### Recovery oracles

| Check | Why needed |
|---|---|
| Redis commands succeed again | Proves real connection/proxy recovered |
| Requests return current DB version | Catches post-outage stale keys |
| Cache repopulates and hits per policy | Proves caching did not stay permanently disabled |
| Error rate drops to baseline | Observes sustained recovery, not a single lucky request |
| Database traffic drops once hits resume | Avoids recovered Redis while all reads keep hitting DB |
| Pending invalidations processed or TTL expired | Bounds staleness window |

Recovery tests should preserve a stable Redis endpoint via fault injection rather than `stop()`/`start()` on a container whose mapped port may shift. Design clean class lifecycles, control breaker state, and never reuse Spring contexts pointing to stopped dependencies.

### Warm-up and avoiding races with in-flight requests

If every request rushes to repopulate keys right as Redis returns, write amplification or out-of-order stale writes can occur. Apply data versions, suitable invalidation/TTL, concurrency bounds, and policy retries. Tests should orchestrate "DB update during cache outage → recovery → GET" rather than pinging Redis and declaring recovery complete.

## 18. Observing and measuring fallbacks: look past HTTP 200

A fail-open service can keep returning `200` while Redis has been down for hours and PostgreSQL is melting. Monitor **both infrastructure and business signals**.

| Metric / log | Purpose |
|---|---|
| `cache_get_errors_total` by cache name and failure class | Detects Redis GET failures |
| `cache_fallback_db_total` | Counts DB reads triggered by Redis unavailability |
| `cache_fallback_latency` | Measures fallback impact on API latency |
| `cache_put_failures_total` | Detects inability to repopulate cache |
| `cache_invalidation_failures_total` | High-priority alert for staleness risk |
| `cache_stale_served_total` and stale age | Tracks contract-permitted stale serves |
| `cache_breaker_state` | Shows breaker `OPEN`/`HALF_OPEN`/`CLOSED` |
| `db_pool_pending_connections` and query latency | Detects thundering herd spilling from Redis |
| `redis_reconnect_attempts` | Tracks connection health/recovery |
| HTTP 5xx/4xx and latency percentiles | Captures client-perceived impact |

These metric names are **suggested conventions**, not guarantees that frameworks emit those exact names automatically. Configure Micrometer/observability per your stack versions. Never attach `sku`, request IDs, tokens, or full cache keys as metric labels due to cardinality and privacy.

### Which metrics can tests assert?

Redis GET errors can be proved via `CacheErrorHandler` test probes/logs or Redis fault proxies, while API responses + DB oracles prove the business fallback. Never assert only that `cache_fallback_db_total` incremented and assume the response was accurate: that counter can also increment on a request that failed at the DB.

In CI, log correlation IDs, fault start/end timestamps, DB state, and exception types. During mass outages, rate-limit repetitive logs so thousands of stack traces do not bury key events.

## 19. Redis failure test matrix and unverified gaps

Before writing tests, list **what must keep working**, **what must fail cleanly**, and **which evidence is required**. Avoid cramming Redis restart, PostgreSQL shutdown, and Kafka sends into a single test where failures become impossible to isolate.

| ID | Given | Fault / When | Then (primary oracle) | Unproven boundary |
|---|---|---|---|---|
| `CACHE-01` | PG and Redis healthy, key absent | First GET product | HTTP right, DB queried, Redis key appears | Outage/recovery |
| `CACHE-02` | Redis key warmed | Second GET product | Right cached value returned, DB not re-queried if hit targeted | Redis disconnection |
| `CACHE-03` | PG healthy, Redis down | GET product | Accurate DB fallback, bounded deadline | Slow Redis (non-down) |
| `CACHE-04` | PG healthy, Redis latency > timeout | GET product | Bounded fallback, timeout metric | Redis Cluster failover |
| `CACHE-05` | Redis miss, PG failing | GET product | Error per contract, no fabricated body | Simultaneous dual outage |
| `CACHE-06` | Redis down and PG down | GET product | Clear failure or valid policy stale | Recovery |
| `CACHE-07` | Redis outage during DB update | Update then read | Never returns stale beyond bounds | Prolonged network partition |
| `CACHE-08` | DB committed, Redis evict fails | Read from another instance | Staleness prevented/bounded or detected/repaired | Outbox publisher liveness |
| `CACHE-09` | Redis restored | Multiple GETs | Reconnects, repopulates/hits, no staleness | Production-scale load |
| `CACHE-10` | N requests on same key | Redis cut | DB protected, responses/errors per policy | Multi-instance if single-JVM test |
| `CACHE-11` | Revoked token present | Redis unavailable | Protected action blocked when revocation unverifiable | External auth provider if mocked |
| `CACHE-12` | Redis guards limits/idempotency | Redis down, concurrent requests | Deduplication/abuse invariants preserved | Live payment systems |

### Every test needs multi-layer oracles

| Layer | Example assertion | Why insufficient alone |
|---|---|---|
| HTTP | `200` + right `sku`/`name` or `503` per policy | Does not prove DB was queried |
| Redis | Key present pre-outage; fault proxy confirms command failed | Does not prove response accuracy |
| PostgreSQL | Source row intact; query/connection metrics | Does not prove UI/API output |
| Timeout | Request finishes before test deadline | Does not prove fallback fetched right data |
| Consistency | Post-update/recovery never reads stale outside policy | Does not prove unexercised races |
| Security | Zero protected side effects when verification fails | Does not prove normal traffic works |
| Monitoring | Error/fallback counters increment properly | Never replaces business assertions |

**Avoid ambiguous assertions:** seeing `200` when Redis is down can happen because the service used an in-memory fake, `@Cacheable` was inactive, the API returned hardcoded JSON, or the fault never applied. Prove Redis was actively used before the fault and genuinely failed after the fault.

## 20. Designing tests when both Redis and PostgreSQL are unavailable

Simultaneous Redis and DB failures differ sharply from single-dependency fallback tests.

```text
Redis GET -> connection refused
PostgreSQL SELECT -> connection timeout
HTTP request deadline -> ??
```

### Valid outcomes that may be required

- **Catalog disallowing stale:** return `503 Service Unavailable` or equivalent error contract within deadline; never fabricate empty catalog items from defaults.
- **Catalog allowing bounded stale:** serve valid L1 snapshot still inside `maxStaleAge`, with contract metadata/warnings if specified.
- **Auth/rate limiting:** protective policy holds; never fall back to `allow=true` when both verification sources fail.

To test, inject faults **independently** per dependency. Calling `postgres.stop()` in a shared datasource/context breaks subsequent test methods unexpectedly. Use isolated classes/containers or toggleable per-connection fault proxies with clean teardowns and context lifecycles.

### Why never catch all exceptions and return HTTP 200?

```java
// Anti-pattern: erases error visibility and breaks consistency.
try {
    return catalogService.getProduct(sku);
} catch (Exception e) {
    return ProductDto.empty(sku); // BUG: turns DB outage into "success"
}
```

A valid fallback returns **sourced, sufficiently fresh, contract-compliant data**, or **rejects** when required conditions fail. Classify exceptions cleanly: cache connection failure, database unavailable, product not found, serialization corruption, validation error—never collapse all into fake success.

### Subtle trap: Redis hits while DB is down

If Redis stays up holding an old value, the API may still return `200` even while DB is down. That may be fine for a public catalog under approved TTL and consistency rules, yet never safe for financial balances, inventory commits, or authorization.

Tests must verify **freshness/value provenance**, not merely whether Redis hit. When requirements mandate seeing the latest DB state, cache hits cannot substitute for consistent reads.

## 21. Fixtures, isolation, and CI lifecycles

### Per-scenario isolated data

Each test should generate `sku = "it-" + UUID`, seed its own product in PostgreSQL, and key caches by that SKU. When tests share one Redis instance, use distinct prefixes/namespaces or per-class containers. When intentionally testing two requests colliding on one key, both must share **one SKU within the same scenario**.

Never run `FLUSHALL` while other tests share Redis: it wipes other scenarios' data/cache and causes false failures. Even `DEL` on a single key is unsafe if tests share keys; keep ownership strict.

### Commit order between DB and cache

If fixtures are inserted inside an **uncommitted test-managed transaction**, API calls under `@SpringBootTest(RANDOM_PORT)` on separate server threads typically cannot see the rows, causing `404`s misdiagnosed as bad fallbacks.

Options:

- Avoid `@Transactional` on HTTP integration tests when unnecessary; seed via auto-committed `JdbcTemplate`.
- Use `@BeforeTransaction` or `TransactionTemplate` to commit fixtures before HTTP calls.
- Query DB from an independent connection/transaction afterward to verify state.
- Do not rely on test-thread rollback to clean up rows committed by the HTTP server.

### Mapped ports and container networks

With Spring Boot running in the test JVM:

```text
spring.data.redis.host = redis.getHost()
spring.data.redis.port = redis.getMappedPort(6379)
spring.datasource.url = postgres.getJdbcUrl()
```

If Spring Boot itself runs inside a Docker network, hosts and ports differ: container-to-container communication uses network aliases and internal ports rather than `localhost`. Testcontainers maps dynamic host ports per CI run; never hardcode `6379` on the host to reach Redis.

### Spring TestContext cache and container lifecycles

Static `@Container` fields may be stopped by the Testcontainers JUnit extension after a class completes, while Spring TestContext caches the `ApplicationContext` holding `RedisConnectionFactory` and JDBC URLs to the dead containers. Later classes hit `Connection refused`.

Match container lifecycles to context lifecycles, share suite-level containers where appropriate, or use `@DirtiesContext` deliberately. **Never use `@DirtiesContext` as a replacement for cleaning up committed DB rows or Redis keys**—it affects only the Spring application context.

### Injecting faults without breaking the suite

| Hazard | Avoidance |
|---|---|
| One test stops shared Redis | Dedicated container or fault proxy per test class/scenario |
| Test forgets to clear network fault | Restore proxy in `try/finally`; clean up even on test timeout |
| Single-connection pool under multi-threading | Size pools appropriately or test degradation intentionally |
| Fault causes hung test | Set driver/HTTP/Future/Awaitility timeouts plus diagnostics |
| Recovery test hits stale endpoint | Stable-port proxy, explicit context lifecycle |
| Concurrent `FLUSHDB` or `FLUSHALL` | Never flush shared caches; isolate namespaces or containers |
| Kafka/outbox worker shares Redis/PG namespace | Scope topics/keys or coordinate lifecycles strictly |
| Tests depend on method run order | Per-method fixtures; never depend on earlier methods warming cache |

### What should CI report?

On outage test failures, log **test method, injected fault, sanitized Redis endpoint metadata, SQL/HTTP stage, expected/actual responses, elapsed time, and metrics**. Avoid logging credentials or personal payloads. Confirm JUnit reports show executed methods—a green build with 0/skipped tests proves nothing.

## 22. Incident diagnosis: system bug or test-setup mistake?

| Symptom | Possible cause | What to inspect |
|---|---|---|
| Redis down yet API responds fast like cache hit | Cache AOP inactive, in-memory manager, fault missed target | `CacheManager` bean, pre-fault Redis key, proxy port |
| Redis down returns 500 despite fail-open GET spec | Default `CacheErrorHandler` throws, or direct Redis calls outside Spring Cache | Registered handler, exception origin, proxy |
| Redis down, HTTP 200 with old product name | Stale local L1, wrong fallback source, non-real Redis fault | DB update/commit, actual data source, TTL |
| Stopping Redis breaks whole suite | Shared Redis container/context | Lifecycle, `@DirtiesContext`, test ownership |
| Local PASS, CI timeout | Overlong driver/network timeouts or starved DB pool | Timeouts, pool size, fault stage, CI resources |
| Redis back up yet app stays in fallback | Breaker still OPEN, broken client reconnect, changed endpoint | Breaker state, mapped port, connection factory |
| DB overloaded when Redis drops | Thundering herd / stampede | Pending DB connections, load/rate, single-flight |
| DB updated yet post-recovery GET returns stale | Failed invalidation or repopulation race | Commit ordering, outbox events, Redis key TTL |
| Cache corruption causes HTTP 500 | Incompatible serializer/record version | Key format/version, error policy, targeted eviction |
| Security outage test still permits mutations | Global fail-open applied to auth/rate limiter | Security policy, side effects, deny paths |
| Cleanup fails with connection refused | Cleanup touches Redis after stopping it | Do not call Redis post-stop; isolated containers/teardown |
| Suite fails only in parallel | Key collisions, `FLUSHALL`, shared fault proxy | Namespace/ownership and sequencing |

### Diagnosing along a single request path

```text
HTTP request
  → Was Spring Controller invoked?
  → Is CacheManager actually RedisCacheManager?
  → Was Redis GET actually sent/blocked/failed?
  → Did error handler swallow the right exception types?
  → Did the target service method query PostgreSQL?
  → Was the product row committed and what did the query return?
  → Did Redis PUT retry or block inside the request path?
  → Did the response match contract and deadline?
```

Never claim a downstream stage is verified without direct evidence. For example, a Lettuce exception does not prove DB fallback worked; you need a DB oracle or distinguishing response paired with tracing/metrics.

## 23. Guided lab: building a Redis outage test suite

**Context:** the Orders platform exposes `GET /products/{sku}` reading product names and public descriptions via Redis cache-aside with PostgreSQL as the source of truth. Another endpoint `POST /payments` uses Redis for a rate-limit step and a DB unique idempotency key. Redis may go down, slow down, or recover.

### Exercise 1 — Choose the right policy per domain

Classify each case:

1. Public product name, DB healthy, Redis unreachable.
2. Checkout payment price confirmation, cache holds stale price, DB healthy.
3. Token revocation check fails due to Redis timeout.
4. Payment idempotency key stored only in Redis and Redis loses data.
5. Both DB and Redis down; product catalog has a 20-second-old local snapshot and contract allows up to 30 seconds.

**Guided answers:**

- (1) Can fail-open from DB.
- (2) Read price from a suitably consistent source; never use stale cache to authorize payment amounts.
- (3) Never default to allow; deny/fail-closed or verify via another trusted source.
- (4) Redis keys alone lack durability guarantees; enforce idempotency/unique constraints in a durable datastore.
- (5) Can serve bounded stale **only if contract truly permits** and entry age is verified; reject stale past 30 seconds.

### Exercise 2 — Write an integration test proving fallback

Requirements:

1. Start Redis and PostgreSQL Testcontainers; HTTP on `RANDOM_PORT`.
2. Seed a unique SKU, query once, and verify Redis holds the key.
3. Break Redis, update `display_name` in PostgreSQL, and commit.
4. Send HTTP GET again; assert the new DB value and status per policy.
5. Verify cache-fault metrics/signals to rule out a cache hit.
6. Never reuse a stopped Redis container in other tests.

**Guided answer:** use `RedisOutageProductHttpIT` in section 11 as a skeleton; add elapsed-time/metric assertions where SLOs require. Never mock `ProductCatalogService` since that bypasses real Redis/DB.

### Exercise 3 — Timeout rather than connection refused

Using Toxiproxy or an equivalent fault injector, add latency exceeding Redis command timeout while PostgreSQL stays healthy.

Describe: configuring the Redis client to use the proxy, enabling the fault before the request, measuring elapsed time, verifying DB fallback, restoring the proxy in `finally`, and preserving namespaces. If the Redis client keeps retrying past the HTTP deadline, the test must **FAIL** even if the right body eventually returns.

### Exercise 4 — Lost invalidation after DB commit

Cache holds `name=Old`, DB commits `name=New`, yet Redis eviction fails:

- If Redis still holds `Old` after recovery, should the test PASS?
- Does an outbox event guarantee every GET right after update sees `New`?
- What else is needed if the contract mandates immediate freshness?

**Guided answer:** do not PASS if staleness breaches the contract; outbox retries repair durably yet incur lag windows; immediate freshness may require cache bypass, version verification, or stronger consistency designs.

### Exercise 5 — Concurrent load

Send 20 GETs for the **same SKU** while Redis is down, using latches and bounded timeouts. Compare:

- DB query counts.
- In-test P95 response time and success/error rates per policy.
- Pending DB connections and load-shedding behavior.
- Whether returned values accurately reflect the source of truth.

Explain why a **single-request** test never proves the service survives a cluster-wide Redis outage. Never assume 20 requests run strictly simultaneously just because the pool has 20 threads; control start gates and inspect real resource usage.

### Exercise 6 — Redis recovery and stale data

Warm cache with value A, update DB to B while Redis link is cut, then restore the proxy. Inspect right away per contract, after repair/TTL intervals, and across multiple GETs. If using circuit breakers, verify the breaker closes back to serving Redis rather than staying stuck on DB fallback forever.

### Exercise 7 — Code review of a dangerous error handler

```java
public void handleCacheGetError(RuntimeException e,
                                Cache c, Object key) {
    // Ignore silently.
}
public void handleCacheEvictError(RuntimeException e,
                                  Cache c, Object key) {
    // Ignore silently too.
}
```

Identify:

- Zero metrics/logs when Redis is down.
- Eviction failures leave stale cache after DB commits.
- A shared handler fails to protect auth/rate limiters.
- Deserialization/schema errors should not blindly look like harmless cache misses.
- Missing retry/invalidation repair or consistency-aligned TTLs.

Propose a policy that **distinguishes operation and business context**, paired with unit tests for the classifier and integration tests on real Redis/PostgreSQL.

### Practice acceptance criteria

| Aspect | Required evidence |
|---|---|
| Domain policy | Fail-open/fail-closed/stale justified against invariants |
| Real cache path | Redis key exists when healthy and fault genuinely applies |
| Real database path | PostgreSQL Testcontainers, querying committed source |
| Outage fallback | Accurate body from DB or policy error when source missing |
| Bounded latency | Driver and HTTP deadlines asserted/measured |
| Invalidation | DB update and cache freshness obey contract across fault/restore |
| Recovery | Cache reconnects/repopulates without violating stale rules |
| Security | Zero protected side effects when preconditions cannot verify |
| CI isolation | Dynamic ports, isolated fixtures, clean fault teardowns |
| Scope | Document verified boundaries and remaining out-of-scope gaps |

## 24. Redis outages across HTTP → database → messaging flows

In integrated systems, caches often sit **outside** HTTP requests: Kafka consumers or outbox workers use Redis for config lookups, deduplication, rate limits, or projections. On Redis failure, they run in their own transactions/acknowledgments rather than inheriting the HTTP request's transaction.

```mermaid
sequenceDiagram
    participant H as Orders API
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer
    participant R as Redis cache
    H->>DB: BEGIN; order + outbox; COMMIT
    DB-->>H: commit success
    H-->>H: Return HTTP 201
    P->>DB: Load outbox
    P->>K: Publish OrderCreated
    K->>C: Deliver event
    C->>R: GET cached lookup
    R--xC: Redis unavailable
    Note over C,DB: Consumer must pick DB fallback, retry, DLQ, or fail-closed per domain
```

### Two separate transactions

`T-Order` already committed order/outbox in PostgreSQL before the Kafka consumer starts. If Redis fails inside the consumer, **throwing in the listener cannot roll back `T-Order`**. The consumer manages its own `T-Consumer`, rolls back its own processing side effects, and retries per policy.

### Design based on cache role

- If the consumer only caches public product names to enrich notifications, it can query PostgreSQL and proceed during Redis outages.
- If the consumer uses Redis to verify a mandatory safety precondition, never skip that check and commit sensitive side effects.
- If the consumer uses Redis as its sole idempotency store, a Redis restart wipes history; use unique constraints / durable inboxes when contracts demand exactly-once logical side effects.
- When listeners retry due to Redis downtime, verify Kafka offset ack timing, dead-letter routing, and redelivery duplicate safety.

### What must tests observe?

1. Events must be published **for real** to Kafka Testcontainers—never just call `listener.handle(...)` or verify a mock producer.
2. Inject the Redis fault before the consumer needs data, verifying the event reaches the real listener.
3. Inspect DB side effects by `eventId` and retry/dead-letter states per policy.
4. Restore Redis and await reprocessing if retry applies; verify zero duplicate side effects.
5. Confirm **consumer completion** rather than stopping at outbox rows or HTTP `201`.

A `@SpringBootTest(RANDOM_PORT)` test writing outbox rows with Kafka workers disabled is valid when targeting only HTTP/DB transactions. Explicitly note **Kafka/consumer unverified** and cover event propagation during cache failures in a separate test.

## 25. Checklist for designing and reviewing Redis fallback tests

- [ ] Identified whether Redis is a **performance accelerator** or holds business/security invariants.
- [ ] Explicit fail-open, fail-closed, or stale policy defined per operation type.
- [ ] Cache **MISS** distinguished from Redis **ERROR/TIMEOUT**; never treat exceptions as "product not found".
- [ ] On cache miss/error, verified fallback hits real authoritative PostgreSQL/service.
- [ ] Never return bogus defaults or fake HTTP success when both Redis and fallback source fail.
- [ ] Sensitive operations never skip auth, token revocation, rate limits, or idempotency on Redis errors.
- [ ] Redis GET/PUT and EVICT/CLEAR use distinct error policies without swallowing all `RuntimeException`s.
- [ ] Spring Cache proxies, `@EnableCaching`, and `RedisCacheManager` verified active in tests.
- [ ] Proven Redis key populated prior to fault; never test outage against a non-functioning cache.
- [ ] Real Redis and PostgreSQL used when claiming integration; no Mockito mocks on target boundaries.
- [ ] Redis faults injected at proper network/command layers without mistaking cache misses for connection refused.
- [ ] Redis timeouts, retries, breakers, and HTTP deadlines bounded and verified under slow dependencies.
- [ ] No `Thread.sleep` used to guess latency faults or worker completion.
- [ ] Fixtures committed prior to HTTP/server thread reads.
- [ ] Isolated IDs/keys/namespaces used; no `FLUSHALL` when tests share instances.
- [ ] Post-outage responses cross-checked against **current DB values** to catch stale fallbacks.
- [ ] Failure path verified when PostgreSQL is also down, with accurate error contracts.
- [ ] TTL, `maxStaleAge`, invalidation, or versioning strategies match freshness rules.
- [ ] DB updates and cache eviction tested in right commit order, including failed invalidations.
- [ ] Redis reconnect/repopulate tested after restore without relying on changing mapped ports.
- [ ] Load/concurrency tests or quantitative bounds address thundering-herd risks.
- [ ] DB connection pools and fallback admission controls protect the source of truth.
- [ ] Metrics track Redis errors, DB fallbacks, latency, staleness, invalidation failures, and breakers.
- [ ] Logs/metric labels never expose tokens, PII, or high-cardinality keys/request IDs.
- [ ] Spring context cache and Testcontainers Redis/PG lifecycles never reuse stopped container endpoints.
- [ ] Fault injectors reset inside `finally`; never break later tests or share proxies out of scope.
- [ ] Never treat `@DirtiesContext` or JUnit rollback as cleanup for committed DB/cache data.
- [ ] When Kafka/outbox is in scope, real brokers/consumers run and outcomes are verified per event ID.
- [ ] Test reports confirm executed methods (not 0/skipped tests) with Redis-fault diagnostics.
- [ ] Reports clearly state **verified** vs. **unverified** boundaries—never using one HTTP `200` to claim full Redis-outage resilience.

## 26. Summary

**An unavailable cache dependency is a business design scenario, not merely a Redis driver exception.** For catalogs backed by PostgreSQL as the source of truth, a failed cache `GET` can query DB and return valid responses, yet still requires deadlines, monitoring, and DB protection under concurrent fallbacks. For authorization, rate limiting, idempotency, or distributed locks, bypassing Redis can break critical invariants; choose fail-closed or an equally trustworthy backup.

In Spring Boot, `@Cacheable` and `CacheErrorHandler` decouple cache handling from service logic, yet **GET/PUT failures differ from invalidation failures** and caches never commit atomically with PostgreSQL. Good integration tests run real Redis, prove caching worked prior to failure, inject controlled outages/timeouts, observe committed source data and contract responses, and verify recovery/staleness where needed. With workers or Kafka, test consumer transactions, retries, idempotency, and side effects separately.

**Self-check question:** When Redis is down, does the system still have **authority** to serve the request? If yes, where does data come from, how stale may it be, and how are total latency and DB load capped? Once Redis recovers, what stops old keys from masquerading as fresh truth? A trustworthy test suite delivers concrete evidence for every one of those questions.
