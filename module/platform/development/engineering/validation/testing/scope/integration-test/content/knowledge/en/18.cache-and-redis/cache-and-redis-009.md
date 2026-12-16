# Key Isolation and Data Cleanup in Parallel Test Runs

An integration test using Redis may pass when run alone yet fail erratically in CI: test A writes `cart:customer-1` right when test B uses the same key; test C runs `FLUSHDB` and wipes another worker's cache; lingering TTL entries cause later requests to read stale values; or an asynchronous consumer writes a key back after `@AfterEach` already ran cleanup. Usually this is not random Redis misbehavior—it is a bug in **state ownership, key design, and resource lifecycles**.

**Key isolation and data cleanup in parallel tests** means designing every test invocation with an unambiguous Redis scope so it never collides with other invocations, never deletes data it does not own, and knows when related producers/consumers have finished. This lesson belongs to the **Cache and Redis** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration testing APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

After this lesson, learners will be able to select Redis isolation models, design key prefixes by test run/worker/invocation, clean up via key registries or owner-scoped `SCAN`, test TTL and Spring Cache, and verify cache invalidation, distributed locks, Redis Streams, rate limiting, and multi-worker races.

## 1. Failure scenario: two tests sharing one Redis key

A service maintains a Redis price key:

```text
prices::sku-001 = 120000
TTL = 10 minutes
```

Test A seeds a promotional price `90000`, while test B seeds a regular price `120000`. When both share Redis:

```mermaid
sequenceDiagram
    participant A as CI Worker A
    participant R as Shared Redis
    participant B as CI Worker B
    A->>R: SET prices::sku-001 = 90000
    B->>R: SET prices::sku-001 = 120000
    A->>R: GET prices::sku-001
    R-->>A: 120000
    A-->>A: FAILS even though A's logic didn't change
    A->>R: FLUSHDB during cleanup
    B->>R: GET prices::sku-001
    R-->>B: nil
    B-->>B: FAILS because A wiped B's data
```

Two distinct bugs appear here: **key collision** from writing the same key, and **cleanup collision** from deleting state the test does not own. Disabling parallel execution or adding `Thread.sleep` hides the design flaw without fixing its root cause.

| State type | Example | Interference mechanism |
|---|---|---|
| String cache | `price:sku-001` | Value overwritten |
| Hash cart | `cart:customer-1` | Shared fields/TTL/`DEL` |
| Set/Sorted Set | `online-users` or `ratelimit:ip` | Polluted counts, scores, and members |
| Lock | `lock:tenant-1:sku-1` | Another worker blocked or lock released prematurely |
| Stream | `orders-stream` | Shared events and consumer groups |
| Pub/Sub | `orders-events` | Subscribers receive events from other tests |
| Idempotency | `idem:request-1` | Independent request mistaken for a retry |
| Spring Cache | `prices::sku-001` | Physical key differs from what test expects |
| Background worker | Writes key after processing event | Data reappears after cleanup |

## 2. Four layers of isolation to distinguish

- **Key isolation:** Redis key names of two independent invocations never collide accidentally.
- **Data cleanup:** each test deletes only the exact keys or state it owns.
- **Lifecycle isolation:** Redis instances, Spring contexts, and producers/consumers have compatible lifetimes.
- **Time isolation:** TTL, retries, expiration, and async operations do not depend on accidental scheduling luck.

| Mechanism | Solves | Does NOT solve |
|---|---|---|
| UUID in key | Cross-invocation key collisions | State cleanup, background jobs |
| Dedicated prefix | Scopes operations by ownership | Code still writing unprefixed static keys |
| Dedicated container | Independent keyspace and instance config | Broken cache invalidation logic |
| `@AfterEach` | Cleanup on normal test lifecycle | Hard JVM kills or late async writers |
| TTL | Reclaims garbage when cleanup skips | Immediate cleanup right as test ends |
| Prefix `SCAN` | Finds keys belonging to a namespace | Atomic snapshots during concurrent writes |
| `@Transactional` on DB test | Rolls back certain PostgreSQL mutations | Independent Redis `SET`/`DEL` commands |
| `@DirtiesContext` | Evicts Spring context from cache | Does not delete committed Redis keys |

Never claim "tests are isolated" just because a random suffix was added; verify **every Redis write path** in the test actually uses that namespace.

## 3. Designing key schemas around ownership

Baseline format:

```text
<application>:<environment>:<feature>:<scope>:<business-key>
```

Production examples:

```text
checkout:prod:prices:tenant-42:sku-001
checkout:prod:cart:tenant-42:customer-101
checkout:prod:idem:tenant-42:request-abc
```

Test examples:

```text
it:checkout:<invocation-id>:prices:tenant-42:sku-001
it:checkout:<invocation-id>:cart:tenant-42:customer-101
it:checkout:<invocation-id>:idem:tenant-42:request-abc
```

In multi-worker CI, add tracing identifiers:

```text
it:checkout:<run-id>:<worker-id>:<invocation-id>:<feature>:<key>
```

| Component | Meaning | Note |
|---|---|---|
| Application | Feature owner | Avoid sharing one prefix across all apps |
| Environment | Indicates test/dev/prod | Never point tests at production prefixes |
| Run ID | CI pipeline run | Aids observability; not sole uniqueness guarantee |
| Worker ID | Runner/shard | One worker still executes many invocations |
| Invocation ID | Single test invocation | Generate a fresh UUID per invocation |
| Feature | Cache, cart, lock, stream | Separates state groups with distinct lifecycles |
| Business key | Scenario tenant/order/SKU | Intentionally shared within a single scenario |

**Important:** when two actors inside the **same test** intentionally contend over a cart or lock, they must share **the same invocation prefix and same business key**. Otherwise the test fails to exercise real contention. Separate scenarios always use separate invocations.

### 3.1. Safe prefix generation

```java
String invocationId = UUID.randomUUID().toString();

String prefix = "it:checkout:" + invocationId + ":";
String key = prefix + "cart:customer-1";
```

Standard UUIDs use characters safe for Redis glob patterns. Never concatenate raw emails, phone numbers, tokens, or arbitrary CI strings into prefixes used for cleanup. `SCAN MATCH` treats `*`, `?`, and brackets as wildcards: inputs containing them can cause pattern cleanup to delete unintended keys.

If adding run/worker IDs, validate or encode them—and **still generate a dedicated invocation UUID**. Never rely solely on millisecond timestamps, test class names, or worker IDs for uniqueness.

### 3.2. Not all state lives in a single String key

| Redis type | Unit holding state | How to isolate |
|---|---|---|
| String | Key | Prefix the key |
| Hash | Key + fields | Prefix the hash key, not merely fields |
| List/Set/Sorted Set | Key + members | Prefix the container key |
| Stream | Stream key + entries/group metadata | Prefix stream; scope group/consumer per scenario |
| Lock | Lock key + owner token | Prefix lock key and verify token on release |
| Rate limiter | Counter/window key | Scope by identity/tenant per contract |
| Pub/Sub | Channel + subscribers | Prefix channel and manage subscription lifecycle |

For instance, `HSET cart:customer-1 testA 2` and `HSET cart:customer-1 testB 5` use distinct hash fields yet share one hash key. `DEL cart:customer-1`, TTLs, and `HLEN` interfere across tests. Use two distinct **hash keys** whenever sharing is not intended.

## 4. Choosing shared Redis, logical DBs, or dedicated containers

**Dedicated containers per test class/suite** provide a real Redis engine, isolated keyspace, and safe destructive testing. Ideal for fault injection, server config changes, or verifying fixed production-style keys. Cost is container startup and CI resources.

**Shared Redis with per-invocation namespaces** works well for parallel suites if all read/write/cleanup paths use independent prefixes and producers stop before cleanup. TTL acts as a backup net when tests crash abruptly.

**Logical DB indices** in standalone Redis separate keys, yet are not universal: Redis Cluster typically supports only DB 0 and rejects `SELECT`; DB indices also do not isolate CPU, memory, or access permissions. Never treat logical DBs as a security boundary.

| Situation | Strategy to consider |
|---|---|
| Business-rule unit tests | Fake/Mockito; no Redis needed |
| Testing real Redis SET/TTL/Hash | Redis Testcontainers |
| Multiple CI workers sharing a test Redis | Per-invocation namespaces and owner-scoped cleanup |
| Fault injection, `FLUSHDB`, global config | Dedicated disposable Redis |
| Redis Cluster multi-key/slot routing | Cluster-compatible test environment |
| Rate limiter on shared IP | Isolate identities or test contention deliberately |

## 5. TTL as a fallback reclamation mechanism

Example:

```redis
SET it:checkout:<invocation>:cart:customer-1 "qty=2" EX 600
TTL it:checkout:<invocation>:cart:customer-1
```

With Spring Data Redis:

```java
template.opsForValue().set(
    key,
    "qty=2",
    Duration.ofMinutes(10)
);
```

TTL helps when the JVM is killed and `@AfterEach` never runs. Yet it does not replace cleanup:

- Keys still exist before expiration, so colliding names still break tests.
- TTL does not guarantee deletion right when a test finishes.
- Redis checks expiry lazily on access and actively on background cycles; physical memory is not necessarily freed instantaneously.
- Certain operations preserve/alter/drop TTL; verify actual workflow commands.
- Locks, idempotency, rate limiters, and caches have distinct **business** TTLs rather than one arbitrary value.

Verifying expiration was set without demanding exact second equality:

```java
Long ttl = template.getExpire(key, TimeUnit.SECONDS);

assertThat(ttl).isNotNull();
assertThat(ttl).isGreaterThan(0L);
```

`TTL` returns `-2` when the key is missing and `-1` when it exists with no expiration. Never assert `ttl == 600` after network latency and elapsed time.

When testing actual key expiration, use bounded polling such as Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(template.hasKey(key)).isFalse()
    );
```

This requires a **short test-specific TTL** on the key and the Awaitility library. Never wait on async events with fixed `Thread.sleep` calls.

## 6. Cleaning up via a tracked list of created keys

When tests know which keys they create, record ownership before writing.

```java
final class RedisKeyFixture {
    private final StringRedisTemplate redis;

    private final String prefix =
        "it:checkout:" + UUID.randomUUID() + ":";

    private final Set<String> ownedKeys = new LinkedHashSet<>();

    RedisKeyFixture(StringRedisTemplate redis) {
        this.redis = redis;
    }

    String put(String logicalName, String value, Duration ttl) {
        String key = prefix + logicalName;
        ownedKeys.add(key);

        redis.opsForValue().set(key, value, ttl);
        return key;
    }

    void cleanup() {
        if (!ownedKeys.isEmpty()) {
            redis.delete(ownedKeys);
        }
    }
}
```

Import `StringRedisTemplate`, `UUID`, `LinkedHashSet`, `Set`, and `Duration`. `RedisTemplate.delete(Collection<K>)` deletes only recorded keys without scanning Redis.

**Pros:** explicit, auditable deletion list with zero wildcards. **Limits:** does not track keys created indirectly by services, cache managers, or background consumers; if the process dies hard, Java cleanup skips. For keys created outside the helper, collect ownership explicitly or use controlled prefix scanning.

Before deleting any key returned by an external adapter, verify ownership:

```java
if (!key.startsWith(prefix)) {
    throw new IllegalArgumentException(
        "Refusing to delete a key outside this test"
    );
}
```

Never trust an adapter returning an arbitrary Redis key name and delete it unverified.

## 7. `@AfterEach` is not a shield against every failure

JUnit Jupiter normally runs `@AfterEach` after test methods even when assertions fail. Yet it is not guaranteed if the process is killed, power fails, CI cancels the job forcefully, or background writers keep running.

Combine defenses:

1. Register key ownership prior to every write.
2. Wait for all invocation-owned async operations to complete.
3. Clean up the exact registry/prefix in `@AfterEach`.
4. Pair with TTL or container teardown for skipped cleanups.
5. Log cleanup errors clearly without masking the original test failure.
6. Never use instance-wide Redis key counts as proof a test cleaned up.

## 8. `SCAN` by prefix when the application generates many keys

Spring Cache, rate limiters, or consumers can generate keys internally so fixtures cannot record every key individually. When **all** invocation keys share a dedicated prefix, scan and delete within that prefix.

- `KEYS pattern` can block the Redis server significantly on large keyspaces; never use it as default cleanup on shared instances.
- `SCAN` iterates incrementally via cursor, avoiding long single-command stalls while not providing an atomic snapshot.
- `SCAN MATCH prefix*` uses glob patterns; ensure prefixes are safe and free of arbitrary wildcard input.
- `SCAN` may yield duplicate keys; while the keyspace mutates mid-scan, never assume results form a complete snapshot.
- `UNLINK` unlinks keys from the keyspace immediately and reclaims memory asynchronously in Redis; `DEL` suits small key counts.

```redis
SCAN 0 MATCH it:checkout:<invocation-id>:* COUNT 200
UNLINK it:checkout:<invocation-id>:cart:customer-1
```

`SCAN` returns the next cursor and key batch; loop until the cursor returns `0`. `COUNT` is only a hint, not a guaranteed page size.

### 8.1. Spring Data Redis helper

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.RedisCallback;

final class RedisNamespaceCleanup {

    private final StringRedisTemplate redis;

    RedisNamespaceCleanup(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void unlinkNamespace(String prefix) {
        if (!prefix.matches("it:checkout:[a-f0-9-]{36}:")) {
            throw new IllegalArgumentException(
                "Unsafe namespace for cleanup"
            );
        }

        redis.execute((RedisCallback<Void>) connection -> {
            ScanOptions options = ScanOptions.scanOptions()
                .match(prefix + "*")
                .count(200)
                .build();

            List<byte[]> batch = new ArrayList<>(100);

            try (Cursor<byte[]> cursor = connection.scan(options)) {
                while (cursor.hasNext()) {
                    byte[] raw = cursor.next();
                    String key = new String(
                        raw, StandardCharsets.UTF_8
                    );

                    if (!key.startsWith(prefix)) {
                        continue;
                    }

                    batch.add(raw);
                    if (batch.size() >= 100) {
                        connection.unlink(
                            batch.toArray(new byte[0][])
                        );
                        batch.clear();
                    }
                }
            }

            if (!batch.isEmpty()) {
                connection.unlink(batch.toArray(new byte[0][]));
            }
            return null;
        });
    }
}
```

This helper accepts **only** `it:checkout:<UUID>:`, assumes UTF-8 keys, and relies on Redis/Spring Data Redis supporting `SCAN` and `UNLINK`. In multi-node Redis Cluster, scan scope depends on driver/node behavior; never assume one cursor on one node scans the entire cluster.

### 8.2. `SCAN` does not defeat an active writer

```mermaid
sequenceDiagram
    participant T as JUnit cleanup
    participant R as Redis
    participant W as Async consumer
    T->>R: SCAN + UNLINK existing keys
    W->>R: SET new key in same namespace
    T-->>T: Cleanup finishes
    Note over R: New key remains behind
```

Proper sequence: wait for or stop invocation producers and consumers, verify final side effects, clean up registry/prefix, then re-verify state as needed. TTL/container teardown covers crashed jobs.

## 9. Why avoid `FLUSHDB` or `FLUSHALL`?

`FLUSHDB` wipes all keys in the current logical DB; `FLUSHALL` wipes keys across all logical DBs of the Redis instance. Whenever multiple workers share Redis, these commands destroy data belonging to other workers or non-test environments.

```java
// NEVER run on shared Redis:
// connection.flushDb();
// connection.flushAll();
```

Even when tests use separate prefixes, `FLUSHDB` deletes **every prefix**. Restrict destructive flushes strictly to dedicated instances/containers after verifying endpoint and sole ownership. With dedicated disposable containers, destroying the container at the end is usually simpler anyway.

## 10. JUnit + Spring TestContext + Redis Testcontainers

To test real Redis, use `GenericContainer` with a Redis image. Examples target Spring Boot 3.x, JUnit Jupiter, Spring Data Redis, and compatible Testcontainers APIs.

### 10.1. Illustrative dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:testcontainers")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Coordinates reflect Testcontainers Java 1.x; newer major versions may differ, so match compatible dependencies. CI runners need Docker/container runtime permissions, and Redis images should be pinned to appropriate versions.

### 10.2. Test with per-method isolated namespaces

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
    classes = RedisIsolationIT.TestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class RedisIsolationIT {

    private static final int REDIS_PORT = 6379;

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine")
        ).withExposedPorts(REDIS_PORT);

    @DynamicPropertySource
    static void connection(DynamicPropertyRegistry properties) {
        properties.add("spring.data.redis.host", redis::getHost);
        properties.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(REDIS_PORT)
        );
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApplication {}

    @Autowired
    StringRedisTemplate template;

    private String prefix;
    private final Set<String> ownedKeys = new LinkedHashSet<>();

    @BeforeEach
    void setup() {
        prefix = "it:checkout:" + UUID.randomUUID() + ":";
    }

    @AfterEach
    void cleanup() {
        if (!ownedKeys.isEmpty()) {
            template.delete(ownedKeys);
        }
    }

    String owned(String logicalName) {
        String key = prefix + logicalName;
        ownedKeys.add(key);
        return key;
    }

    @Test
    void valueIsStoredWithTtl() {
        String key = owned("cart:customer-1");
        template.opsForValue().set(
            key, "qty=2", Duration.ofMinutes(5)
        );

        assertThat(template.opsForValue().get(key))
            .isEqualTo("qty=2");

        Long ttl = template.getExpire(key, TimeUnit.SECONDS);
        assertThat(ttl).isNotNull().isPositive();
    }

    @Test
    void deletingAnOwnedKeyLeavesAnotherKeyIntact() {
        String a = owned("owner-a:price:sku-001");
        String b = owned("owner-b:price:sku-001");

        template.opsForValue().set(a, "90000");
        template.opsForValue().set(b, "120000");

        template.delete(a);

        assertThat(template.opsForValue().get(a)).isNull();
        assertThat(template.opsForValue().get(b))
            .isEqualTo("120000");
    }
}
```

This skeleton tests real Redis `SET`/`GET`/`TTL`/`DEL` against a real container with dynamic mapped ports and per-method namespaces. It does not yet prove `@Cacheable` uses Redis or that background consumers avoid writing after cleanup. If a class uses `@TestInstance(PER_CLASS)` concurrently, never share `prefix` and `ownedKeys` fields unsynchronized; JUnit defaults to per-method instances.

### 10.3. Container lifecycle vs. Spring context cache

`@Container static` fields managed by the Testcontainers JUnit extension live for one test class, whereas Spring TestContext caches `ApplicationContext` across classes. If a cached context keeps a `RedisConnectionFactory` pointing to a stopped container's mapped port, the next class hits `Connection refused`.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant R as Redis container
    participant C as Spring context cache
    participant B as Test Class B
    A->>R: Start Redis on port P1
    A->>C: Create connection factory using P1
    A->>R: Test class finishes, container stops
    B->>C: Reuse context
    B-->>B: Connection to port P1 refused
```

Keep containers alive at least as long as cached contexts, or avoid reusing contexts pointing to stopped containers. `@DirtiesContext` neither deletes Redis keys nor comes cheap on startup; do not abuse it for all lifecycle issues.

## 11. Spring Cache: logical keys and physical Redis keys differ

With Spring Cache abstraction, annotations define **cache name** and **logical key**; `RedisCacheManager` applies prefixes and serializers to form physical keys.

```java
@Service
class PriceService {

    private final PriceRepository repository;

    PriceService(PriceRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "prices",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public BigDecimal priceFor(String tenantId, String sku) {
        return repository.loadPrice(tenantId, sku);
    }
}
```

`#p0` and `#p1` bind by parameter index without needing compiler parameter-name metadata. Under common `RedisCacheManager` defaults:

```text
Cache name: prices
Logical key: tenant-42:sku-001
Physical Redis key: prices::tenant-42:sku-001
```

If a test runs `DEL tenant-42:sku-001`, it **fails to delete** the real entry because the stored key carries prefix `prices::`.

| Element | Example | Where verified |
|---|---|---|
| Cache name | `prices` | Annotation / configuration |
| Logical cache key | `tenant-42:sku-001` | SpEL or `KeyGenerator` |
| Prefix | `checkout:it:prices::` | `RedisCacheConfiguration` |
| Physical Redis key | `checkout:it:prices::tenant-42:sku-001` | Redis key schema |
| Value bytes | JSON/JDK serialized object | Redis value serializer |

`StringRedisTemplate` is great for inspecting UTF-8 keys, yet remember cache **values** may not be plain strings—Spring Cache may use JDK or JSON serializers.

### 11.1. Omitting tenant from keys is a severe bug

If the service exposes `priceFor(tenantId, sku)` while the key uses only `sku`, tenant B can receive tenant A's prices. Tests should set up two tenants with the same SKU and distinct prices, invoke the bean via Spring proxy, and assert both outcomes.

```java
@Test
void cacheKeysSeparateTenants() {
    String tenantA = prefix + "tenant-A";
    String tenantB = prefix + "tenant-B";
    String sku = "book-01";

    when(repository.loadPrice(tenantA, sku))
        .thenReturn(new BigDecimal("90.00"));
    when(repository.loadPrice(tenantB, sku))
        .thenReturn(new BigDecimal("120.00"));

    assertThat(priceService.priceFor(tenantA, sku))
        .isEqualByComparingTo("90.00");
    assertThat(priceService.priceFor(tenantA, sku))
        .isEqualByComparingTo("90.00");
    assertThat(priceService.priceFor(tenantB, sku))
        .isEqualByComparingTo("120.00");

    verify(repository, times(1))
        .loadPrice(tenantA, sku);
    verify(repository, times(1))
        .loadPrice(tenantB, sku);
}
```

Assumes Mockito repository injection, `PriceService` as a caching-enabled Spring bean, a real-Redis `CacheManager`, and exact physical-key cleanup. With `ConcurrentMapCacheManager`, this tests only in-memory cache. Calling `this.priceFor(...)` internally skips proxy-based caching; invoke via the Spring-managed proxy.

### 11.2. Application/environment prefix on CacheManager

Configure explicitly:

```java
@Bean
RedisCacheManager cacheManager(
        RedisConnectionFactory factory) {

    String applicationPrefix = "checkout:it:";

    RedisCacheConfiguration config =
        RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(
                cacheName -> applicationPrefix + cacheName + "::"
            )
            .entryTtl(Duration.ofMinutes(10))
            .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
        .cacheDefaults(config)
        .build();
}
```

Skeleton for compatible Spring Data Redis APIs. In real apps, load prefixes from environment config and cache schema version—never hardcode `it` in production.

**Never mutate a singleton `CacheManager` prefix between test methods** when contexts are shared in parallel. Per-invocation isolation should come from scoped business keys/tenant fixtures or isolated contexts/containers—not mutating global config across concurrent tests.

### 11.3. Do not erase real collision risks by changing production key semantics

If production intentionally caches `prices::sku-001` globally, injecting an invocation token into the cache key so every test gets its own key prevents testing **global cache collision** behavior. Options:

- Use a dedicated Redis container keeping exact production key schemas.
- Keep per-test namespaces inside **test configuration prefixes** with isolated contexts.
- Separate real global cross-request behavior tests into dedicated containers.
- Keep independent tests running in parallel on isolated namespaces.

Test design must preserve the business risks you aim to detect rather than hiding races just to turn suites green.

## 12. Cache hit/miss, eviction, and TTL require multiple assertions

| Objective | How to observe |
|---|---|
| First-time cache miss | Repository / source of truth was called |
| Subsequent cache hit | Repository was not re-invoked and right value returned |
| Cache scope | Different tenant/ID returns matching value |
| Eviction | Physical key deleted or new value written per policy |
| TTL | Key has bounded expiry and misses afterwards |
| Serialization | DTO decodes cleanly across apps/contexts |
| Redis down | Fallback/error path per contract |
| Cache stampede | Concurrent callers uphold invariants and DB load bounds |

Asserting only `assertThat(cache.get(...)).isNotNull()` does not prove real Redis usage; local in-memory caches or stubs pass too. Verify `RedisConnectionFactory`, keyspaces, and call counts when targeting Redis.

When caching mutable objects, reusing references in Mockito can create "false cache hits". Test serialization/deserialization round-trips whenever relevant, and never depend on Java reference identity across serialized caches.

## 13. Cache invalidation must be tested across transaction boundaries

Redis does not join PostgreSQL transactions managed by `@Transactional`. Deleting cache **before DB commit** opens a race:

```mermaid
sequenceDiagram
    participant A as Writer transaction
    participant DB as PostgreSQL
    participant R as Redis
    participant B as Reader
    A->>DB: UPDATE price=120000, uncommitted
    A->>R: DEL price key before commit
    B->>R: GET = miss
    B->>DB: SELECT old price 90000
    B->>R: SET cache=90000
    A->>DB: COMMIT new price
    Note over R: Cache still holds old price
```

A test checking only that Redis deleted the key right after `@CacheEvict` misses the inconsistency with committed DB state.

Options to evaluate per consistency contract:

- Invalidate after successful transaction commit via transaction synchronization / `@TransactionalEventListener(AFTER_COMMIT)`.
- Use a transactional outbox for invalidation with retries/idempotency.
- Use versioned cache keys or version checks against out-of-order updates.
- Use TTL to cap stale windows if acceptable, **never guaranteeing immediate consistency**.
- Monitor invalidation errors and maintain recovery plans.

### 13.1. Test transaction rollbacks can hide bugs

```java
@Test
@Transactional
void updatesPriceAndInvalidatesCache() {
    // With default Spring test transaction rollback,
    // AFTER_COMMIT listeners do not run.
}
```

To test invalidation **after commit**:

1. Do not wrap the service call in an outer test-managed transaction that prevents commits.
2. Call the service through its Spring bean/proxy with real transaction boundaries.
3. Wait for transaction completion and async event processing if any.
4. Read committed rows from a fresh PostgreSQL transaction.
5. Read real Redis/cache to confirm stale entries are gone per contract.
6. Clean up both owned DB fixtures and owned Redis keys.

`@DirtiesContext` neither deletes Redis entries nor rolls back committed transactions.

## 14. Test races within one invocation—do not hide them with namespaces

To test last-unit inventory under concurrent requests, **both actors** must share the same logical key inside one invocation:

```text
Test invocation: it:checkout:<UUID>:
  Actor A reserve(sku-001, request-A)
  Actor B reserve(sku-001, request-B)

Redis lock: it:checkout:<UUID>:lock:sku-001
PostgreSQL stock row: tenant/test scope + sku-001
```

Giving each actor a separate invocation eliminates contention and turns the test falsely green.

### 14.1. Coordinated concurrency test skeleton

- Seed and commit one stock row.
- Create two independent clients or transactions/threads.
- Use `CountDownLatch`, barriers, or test hooks to bring both actors to the contention point.
- Fire concurrently and await results with bounded timeouts.
- Query committed PostgreSQL state and Redis state afterward.
- Assert zero oversells, zero double bookings, and no dangling locks.
- Stop workers/consumers and run owner-scoped cleanup.

Never use `Thread.sleep(100)` hoping a race happens. Testcontainers provides real Redis/DB yet does not schedule contention for you; test authors must orchestrate it explicitly.

## 15. Distributed locks: keys, owner tokens, and TTLs

A distributed lock normally keys the target resource:

```text
lock:checkout:tenant-42:sku-001
```

Two independent scenarios must never share this key; two actors contending for the same resource inside one scenario must share it.

### 15.1. Acquiring a lock with `SET NX` and TTL

```java
String lockKey = prefix + "lock:sku-001";
String ownerToken = UUID.randomUUID().toString();

Boolean acquired = template.opsForValue().setIfAbsent(
    lockKey,
    ownerToken,
    Duration.ofSeconds(20)
);

assertThat(acquired).isTrue();
```

TTL prevents locks from sticking forever if an owner crashes. Yet if the owner's work outlives TTL, the lock expires and another owner acquires it before the first owner finishes.

### 15.2. Never release a lock with unconditional `DEL`

If owner A holds the lock, TTL expires, and owner B acquires a new lock on the same key, calling `DEL lockKey` from A deletes B's lock. Compare the token atomically before deleting, e.g., with Lua:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Spring Data Redis:

```java
DefaultRedisScript<Long> release = new DefaultRedisScript<>();
release.setScriptText("""
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end
    return 0
    """);
release.setResultType(Long.class);

Long deleted = template.execute(
    release,
    Collections.singletonList(lockKey),
    ownerToken
);
```

Import `DefaultRedisScript`, `Collections`, and configure matching template serializers. Tokens prevent deleting another owner's lock, yet **do not solve everything** when lock TTL expires mid-critical-section. Strict correctness requires evaluating fencing tokens/sequences and guards at the final resource (e.g., PostgreSQL).

Post-test namespace cleanup should delete locks only once all invocation actors have stopped. Never use wildcard cleanup to delete shared lock keys other workers may hold.

## 16. Redis Streams, consumer groups, and Pub/Sub

Stream keys store entries plus consumer-group/pending-message metadata. If tests A and B share a stream/group, one consumer steals the other test's events.

```text
it:checkout:<invocation-A>:stream:orders
it:checkout:<invocation-B>:stream:orders
```

When intentionally testing two competing consumers in one group, use the **same stream/group within one invocation**, with distinct consumer names.

Proper lifecycle order:

1. Create owned stream/group.
2. Start consumers and await readiness.
3. Publish events with unique `eventId`/`correlationId`.
4. Poll boundedly for final DB/Redis side effects.
5. Ensure consumers ack/stop or unsubscribe.
6. Clean up owned stream/group once no active consumers remain.
7. Clean up downstream state by event ID.

Unlike Streams, Redis Pub/Sub does not buffer messages for unready subscribers; publishing before subscribing drops messages. Channel namespacing prevents cross-test pollution without replacing readiness coordination.

### 16.1. What if a consumer writes a key back after cleanup?

The test deleted `reservation:<id>`, then a retrying consumer `SET` the key back. That is not a `DEL` bug—the test ran cleanup **before all writers finished**. Do not add infinite scan loops. Wait for terminal states, stop/release consumers, or isolate in dedicated containers when lifecycles cannot be bounded.

## 17. Rate limiting and idempotency: scope identities per contract

### Rate limiters

If keys use only client IP and four CI workers share a NAT IP, all four increment the same counter and trigger unexpected HTTP 429s. For normal API tests, use contract-supported authenticated identities/tenants/test scopes or separate environments. When intentionally testing limits **per shared IP**, let actors share one bucket within the same scenario.

### Idempotency

```text
Idempotency-Key: idem-<invocation-id>
```

- Retries of one logical request must **reuse the same** idempotency key.
- Independent logical requests must use distinct keys.
- Each test invocation/worker must use its own namespace.
- Idempotency key TTL is part of behavioral testing; do not change it arbitrarily.
- If Redis writes fail after DB commit, test retry/reconciliation policies.

Generating a fresh UUID on **every retry** breaks idempotency testing completely.

## 18. Redis TTL and Reactor/JUnit virtual time

Redis measures TTL using the Redis server's own clock. Reactor `VirtualTimeScheduler` or Java fake `Clock`s **do not speed up** real Redis expiration.

Layering:

| Test type | How time is handled |
|---|---|
| TTL policy unit test | Fake clock / injected time where suitable |
| Redis key expiration | Short controlled TTL + bounded polling |
| Reactor retry/backoff | `StepVerifier` virtual time without real I/O |
| Redis lock contention | TTL, owner tokens, two-actor synchronization |
| Kafka/Redis Stream consumer | Await final state with timeout; no fixed sleeps |
| Performance/latency | Measure in fixed-resource environments; no arbitrary ms gates |

Never let tests wait indefinitely when Redis or consumers fail to reply. Timeouts must accommodate CI jitter while still catching real hangs.

## 19. PostgreSQL rollback does not roll back Redis

`@Transactional` in Spring Data JPA manages database transactions per configuration; standalone Redis commands already executed never roll back just because the PostgreSQL transaction rolled back.

```text
BEGIN PostgreSQL
    INSERT order
    UPDATE inventory
    SET Redis cache key
ROLLBACK PostgreSQL

The Redis key may remain present.
```

Separate assertions per boundary:

| Boundary | What to check |
|---|---|
| PostgreSQL | No committed rows after rollback |
| Redis | No stale state or proper compensation per policy |
| Outbox | No committed event records violating contract |
| Broker/consumer | No unwanted side effects |
| Lock | Owner never retains lock past allowed lifecycle |

Redis pipelines do not create PostgreSQL-style transactional rollbacks; `MULTI/EXEC`, Lua, and atomic commands follow distinct semantics. Never assume all mutations undo automatically when a command/script errors partway after mutating state.

## 20. Designing parallel CI by ownership, not worker count

A clean convention:

```text
Application: checkout
Environment: it
Run ID: CI pipeline run
Worker ID: shard/container worker
Invocation ID: fresh UUID per test invocation

Prefix:
it:checkout:<safe-run>:<safe-worker>:<UUID>:
```

When using external run/worker IDs, validate or encode them into safe characters before building Redis glob patterns. With section 8's cleanup helper, match the exact **UUID prefix format** expected by the helper; never pass a longer prefix to a helper validated for `it:checkout:<UUID>:` without updating its validation.

### 20.1. Cleanup permissions matrix

| Owner | May delete | Must NOT delete |
|---|---|---|
| Test invocation | Keys it created or under its invocation prefix | Keys of other invocations |
| Test class | State inside class-dedicated Redis/container | Shared Redis outside class |
| CI worker | Namespaces/instances assigned and verified as owned | Other workers' namespaces |
| CI job teardown | Job-allocated dedicated resources | Shared Redis services serving active jobs |
| Admin operator | Resources per approved runbook | Never wipe entire environments just because one test failed |

Never run a cleanup job wiping `it:*` while overlapping pipeline runs execute. To reclaim orphaned garbage, use TTLs, owner leases, or verified-dead-run scopes with audit logs.

### 20.2. When to serialize instead of running in parallel

Tests performing only namespaced Redis reads/writes parallelize cleanly given sufficient infrastructure capacity. Certain tests belong serialized or in dedicated containers:

- Changing Redis config/ACLs or toggling persistence.
- Fault injection, killing/restarting Redis, network chaos.
- Tests invoking `FLUSHDB`/`FLUSHALL` on disposable instances.
- Tests requiring one true global logical rate-limit/lock state.
- Latency/throughput benchmarks needing stable resources.
- Tasks mutating global Java singletons or shared test infrastructure state.

Turning off parallelism suite-wide just because a few tests touch global state slows CI without solving key ownership.

## 21. Redis integration test matrix

| ID | Scenario | Key assertion |
|---|---|---|
| R01 | Two invocations, same customer ID | Distinct physical keys |
| R02 | Invocation A cleans up | A's keys gone, B's keys readable |
| R03 | Redis String TTL | Positive TTL and expiry per policy |
| R04 | Hash cart across two invocations | Zero field/key interference |
| R05 | Spring Cache miss/hit | Repository invoked exact expected times |
| R06 | Two tenants, same SKU | No cross-tenant price leakage |
| R07 | Price update + eviction | Right key deleted/refreshed post-commit |
| R08 | DB transaction rollback | No contract-violating cache state |
| R09 | Redis down | Fallback or error per policy |
| R10 | Lock owners A/B | A never releases B's lock |
| R11 | Lock TTL expires while owner runs | Proper stale-owner protection applies |
| R12 | Two actors compete for same SKU | Stock invariant holds |
| R13 | Shared-IP rate limit | No cross-test interference on normal tests |
| R14 | Retry same idempotency key | Never creates two logical orders |
| R15 | Redis Streams with consumer groups | Never receives another worker's events |
| R16 | Pub/Sub subscribe before publish | Event arrives with right correlation ID |
| R17 | Async consumer + cleanup | No keys rewritten after cleanup |
| R18 | Mid-test JUnit assertion failure | Owned cleanup still runs per lifecycle |
| R19 | CI hard kill | TTL/container teardown bounds leftover garbage |
| R20 | Spring context reuse | Never points to stopped Redis containers |
| R21 | 4 parallel CI workers | Order-independent execution |
| R22 | Cache serializer/key schema | Raw bytes/physical keys match contract |
| R23 | Redis Cluster multi-key behavior | Same-slot/transaction constraints respected |
| R24 | Pub/Sub/Stream duplicates | Idempotency and final counts accurate |

Do not spin up PostgreSQL and brokers for every pure-Redis case. Add real dependencies only when the test verifies that boundary.

## 22. Diagnosing failures that appear only in full-suite runs

| Symptom | Possible cause | What to check |
|---|---|---|
| Passes alone, wrong values in parallel | Key/tenant/ID collision | Log prefixes and namespace owners |
| Keys vanish mid-test | Another worker ran `DEL`/`FLUSHDB` | Audit cleanup paths |
| Fresh test reads stale cache | Fixed key or reused `CacheManager` | Inspect Redis physical keys and TTL |
| `Connection refused` switching test classes | Container stopped, context stayed cached | `RedisConnectionFactory` lifecycle |
| Unexpected TTL | Write path overwrote expiry | Check `TTL` after every operation |
| Unexpected HTTP 429 | Workers share rate-limit bucket | Check identity/IP/tenant key |
| Keys remain after `@AfterEach` | Consumer still writing or fixture missed registry | Check async lifecycles, `SCAN` exact prefix |
| `SCAN` misses keys | Cursor stopped early or keys arrived mid-scan | Stop producers, re-scan/re-verify |
| Cache unused | Missing `@EnableCaching` or self-invocation | Check Spring proxies and `CacheManager` |
| A's release drops B's lock | `DEL` without token check | Compare-and-delete, verify owner |
| Broker consumer sees another test's event | Shared stream/channel/group | Namespaces and correlation IDs |
| Redis tests very slow | Shared instance starved of CPU/memory | Metrics/connection pool/timeouts |
| DB rolled back yet Redis kept key | Redis outside DB transaction | Check deferred invalidation/compensation |

### 22.1. Collecting evidence without leaking sensitive data

Record run/worker/invocation IDs, key types, TTL policies, **test-infrastructure** endpoints, context/container lifetimes, cleanup errors, and correlation IDs. Never print raw session tokens, PII-bearing cache values, Redis passwords, or sensitive full request bodies.

Useful inspection commands on **test Redis**:

```redis
TYPE it:checkout:<invocation>:cart:customer-1
TTL it:checkout:<invocation>:cart:customer-1
SCAN 0 MATCH it:checkout:<invocation>:* COUNT 100
```

Never use these commands as an excuse to read or delete data in a Redis environment you do not own.

## 23. Exercise: fixing a flaky Redis test suite

**Context:** Checkout uses Spring Cache `prices`, Redis Hash carts, POST order idempotency keys, tenant/SKU distributed locks, and a consumer writing reservation status. CI runs four workers sharing a test Redis instance. Several legacy tests call `@AfterEach flushDb()`.

### 23.1. Namespace design

```text
it:checkout:<invocation>:price:<tenant>:<sku>
it:checkout:<invocation>:cart:<customer>
it:checkout:<invocation>:idem:<request-id>
it:checkout:<invocation>:lock:<tenant>:<sku>
it:checkout:<invocation>:reservation:<order-id>
it:checkout:<invocation>:stream:orders
```

When using Spring `CacheManager`, verify physical keys including cache-name prefixes and serializers—never edit just one string in a test fixture.

### 23.2. Splitting tests

**Group A — Redis operations:** `GenericContainer` Redis, `StringRedisTemplate`, TTL, String/Hash, ownership cleanup. No PostgreSQL needed.

**Group B — Cache/business:** Spring context with real `RedisCacheManager`; test hit/miss, tenant isolation, and eviction; add PostgreSQL when verifying post-commit consistency.

**Group C — Parallel/async:** two actors contend for one lock inside one invocation, two independent invocations do not contend; consumers finish before cleanup; destructive tests use dedicated containers.

### 23.3. Given–When–Then

```text
Given:
  Invocation A has prefix it:checkout:<UUID-A>:
  Invocation B has prefix it:checkout:<UUID-B>:
  Both use the same logical SKU as two independent tests.

When:
  A writes A:price:sku-001 = 90000 with TTL.
  B writes B:price:sku-001 = 120000 with TTL.
  A and B read their own values.
  A cleans up only keys inside namespace A.

Then:
  A reads 90000 before cleanup.
  B reads 120000 both before and after A's cleanup.
  No A keys remain once no A writer is running.
  B's keys persist until B cleans up itself.
```

### 23.4. Self-assessment questions

1. Why is a UUID in a Java fixture insufficient if `@Cacheable` generates a fixed key?
2. Why does `FLUSHDB` wipe another worker's data even with distinct key prefixes?
3. How do standalone Redis logical DBs differ from dedicated Redis containers?
4. How does TTL help on CI kills, and why does it not replace cleanup?
5. Why must `SCAN` drain the cursor completely and never be treated as an atomic snapshot?
6. Why must tests wait for consumers to finish before deleting a namespace?
7. If hash fields carry unique prefixes inside a shared hash key, are tests truly isolated?
8. Why can a Spring Cache logical key differ from the physical Redis key?
9. Why does PostgreSQL rollback not roll back Redis `SET`?
10. Through what race sequence does invalidating before DB commit create stale cache?
11. Why does `DEL lockKey` fail to guarantee releasing only the old owner's lock?
12. When must two actors intentionally share the same lock key?
13. Why can IP-based rate limiting interfere across CI workers behind NAT?
14. Should idempotency retries reuse the same key or generate a fresh key?
15. What failure can a cached Spring context trigger once the prior class's Redis container stops?
16. When must you use a Redis Cluster test instead of a standalone Redis container?

## 24. Checklist before enabling parallel CI

- [ ] Every invocation owns a unique owner token and namespace.
- [ ] Run/worker IDs are validated/encoded before entering keys or `SCAN MATCH`.
- [ ] Actors inside one scenario share business keys when real contention is under test.
- [ ] Spring `CacheManager` prefixes, key generators, and serializers are verified.
- [ ] Never call `FLUSHDB` or `FLUSHALL` on shared Redis.
- [ ] Never use `KEYS` for routine cleanup on shared keyspaces.
- [ ] Cleanup prefers key registries; prefix `SCAN` used only when needed and bounded.
- [ ] `SCAN` drains cursors completely, assumes no snapshot, and checks ownership before `UNLINK`.
- [ ] Invocation producers/consumers stop or finish before cleanup.
- [ ] TTLs match policy and provide backup reclamation if the JVM is killed.
- [ ] Redis Hash/List/Set/Stream keys prefix the container key, not merely members/fields.
- [ ] Distributed locks carry owner tokens, atomic release, and lease-expiry handling.
- [ ] Rate limiter/idempotency keys never collide accidentally across workers.
- [ ] DB transaction rollbacks are never mistaken for Redis rollbacks.
- [ ] Post-commit cache invalidation and async messaging have dedicated boundary tests.
- [ ] Redis containers and Spring context caching have compatible lifecycles.
- [ ] Destructive/fault-injection tests use dedicated disposable Redis instances.
- [ ] Redis/DB/broker fixtures clean up strictly by ownership without wiping other resources.
- [ ] Bounded timeouts everywhere; never await Redis TTL/consumers with fixed sleeps.
- [ ] Never log secrets, session tokens, PII, or sensitive full values.
- [ ] Tests pass standalone, in-suite, repeated, and in parallel regardless of order.
- [ ] Test names accurately reflect whether Redis, Spring Cache, DB commit, or consumer boundaries are verified.

## Conclusion

**Redis isolation for integration tests goes far beyond slapping a UUID onto one key.** Manage full key schemas and ownership, know how Spring Cache builds physical keys, apply TTL intentionally, scope cleanup strictly to owned namespaces, and align producer/consumer lifecycles with teardown timing. Running `FLUSHDB` on shared Redis, scanning shared keyspaces with `KEYS`, or releasing locks without owner checks lets a single test break an entire suite.

Use Redis Testcontainers and JUnit/Spring TestContext to verify real operations, adding PostgreSQL/transactions and messaging whenever scope requires. When **each invocation owns its state**, actors inside a single scenario share keys intentionally, and cleanup waits for async work to finish, your Redis integration suite will catch real business races while staying clean across parallel CI workers.
