# Redis Integration Testing in an Isolated Environment

## 1. Why does caching need testing with a real Redis instance?

A unit test mocking `RedisTemplate` can prove that a service called `get` or `set`, but **it does not prove that Redis actually stores and returns data correctly**. Between a Java method call and the result a user receives lie multiple layers:

```text
HTTP / business service
    -> Spring Cache or RedisTemplate
    -> Redis serializer / key prefix / TTL rules
    -> Lettuce or Jedis client
    -> Network, connection pool, and Redis server
    -> Data is stored
    -> User / another pod reads it back
```

A single mistake at any point — incompatible serializer, cache key missing tenant, wrong TTL unit configured, `@CacheEvict` not executing, Redis service unreachable, or two requests overwriting each other out of order — can cause the system to behave completely differently from a unit test.

A realistic example:

```text
Day 1: Unit test uses MapCache -> tests pass.
Day 2: Production uses RedisCacheManager.
On deploy: new DTO field fails to deserialize;
           cache key gets double-prefixed;
           invalidation fails to delete keys in the right namespace;
           cache hit returns stale data for another tenant.
```

To reduce this kind of risk, we run **a real Redis instance in an isolated environment** and verify interaction behavior with the Java/Spring application, instead of assuming a mock behaves like Redis.

This lesson belongs to the **Testing** chapter of the **DATA_CACHING** module — learning to design caches to reduce latency and origin load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, Spring Cache, and measuring operational effectiveness. The focus is on **designing, running, verifying, cleaning up, and operating isolated Redis integration tests**, not just "testing whether Redis replies PONG".

After this lesson, you will be able to:

1. Distinguish between unit tests, real Redis integration tests, component tests, and end-to-end tests.
2. Launch Redis using Testcontainers, obtain dynamic host/port bindings, and integrate with Spring Boot/JUnit 5.
3. Isolate data, namespaces, and applications so tests do not depend on shared Redis state.
4. Test keys, serialization, TTL, expiration, cache-aside, `@Cacheable`, `@CachePut`, and `@CacheEvict`.
5. Test concurrency, idempotency, conditional writes/Lua, multi-pod invalidation, and timeout errors.
6. Understand the limitations of standalone Redis when production uses Sentinel, Cluster, replication, or TLS.
7. Integrate tests safely into CI: image pinning, readiness, cleanup, parallelism, and data protection.
8. Evaluate with assertions on **data correctness, source load count, version/freshness, and resources**, not just HTTP 200.

## 2. What does an "isolated environment" mean?

A good Redis integration test environment requires at least four levels of isolation:

| Level | Requirement to guarantee | Why |
| --- | --- | --- |
| **Infrastructure** | Test Redis is not staging/prod/arbitrarily shared Redis | Prevents deleting or writing to real data |
| **Data space** | Dedicated key namespace, database, or Redis instance | Parallel tests do not collide on data |
| **Configuration** | Client/serializer/TTL/scope controlled in test | Tests are reproducible and catch mismatches |
| **Lifecycle** | Create, verify readiness, clean up, and stop Redis after tests | No hidden state leaks between runs |

"Redis running at `localhost:6379`" **is not yet an isolated environment**. It could be a developer's local Redis, a shared service, or an instance serving another local stack. A test issuing `FLUSHALL` against that address can wipe data outside the test's scope.

### 2.1. What not to do

```text
Do not:
  connect to production/staging Redis to run tests;
  hardcode port 6379 across parallel tests;
  assume database index 15 is always private;
  run FLUSHALL without verifying the target is a test instance;
  reuse a container holding stale data without cleanup;
  put production passwords/tokens in test source or logs.
```

### 2.2. Ideal target architecture

```mermaid
flowchart LR
    T["JUnit 5 test class"] --> C["Testcontainers lifecycle"]
    C --> R["Dedicated Redis container for test"]
    T --> S["Test Spring ApplicationContext"]
    S -->|host + mapped port| R
    S --> O["Fake or isolated source"]
    T --> A["Assertions on key/TTL/response"]
    A --> R
```

A container is just one mechanism. In CI, managing containers via Docker Compose or a dedicated Kubernetes namespace can also work, as long as **equivalent isolation and lifecycle guarantees** are maintained. Testcontainers is convenient because it provides a Java/JUnit API and **dynamic host ports**.

## 3. Distinguishing testing levels

| Level | Real Redis? | Best suited to verify | Does not prove |
| --- | --- | --- | --- |
| Policy unit test | No | Cache key canonicalization, freshness decision, TTL calculation | Redis wire/serializer/command semantics |
| Spring service unit test with mocks | No | Routing/fallback/error mapping | Cache interceptor/proxy and actual Redis behavior |
| **Redis integration test** | **Yes** | GET/SET/TTL/serialization/Lua/Spring cache adapter | Production multi-node topology if only standalone |
| Multi-pod component test | Yes, multi-app | L1/L2 invalidation, races, stale fill | Full CDN/DB/real production traffic |
| Sentinel/Cluster topology test | Yes, matching topology | Failover, MOVED/ASK, replica lag, auth/TLS | All production capacity characteristics |
| End-to-end/staging | Yes, multiple dependencies | User flows through gateway/DB/cache | Does not replace deterministic unit tests |
| Load/chaos test | Yes, controlled | Throughput/latency/fault handling | Does not automatically prove business correctness |

### 3.1. Which tests should be written first?

A sensible strategy:

1. Pure unit tests for key logic, TTL/freshness, version guard, and negative cache.
2. Integration tests with standalone Redis for wire/serialization/expiration behavior.
3. Component tests for `@Cacheable`, invalidation, and data source interaction.
4. Topology/failover tests when production actually uses Sentinel/Cluster/replicas.
5. Load/chaos tests to verify behavior under contention and outage.

Do not push every edge case through a heavy Docker integration test. Cheap unit tests cover complex boundaries well; Redis integration tests provide proof of **the contract with real Redis**.

## 4. Environment and dependency setup

The examples use:

- Java 17+;
- Spring Boot 3.x with `spring-boot-starter-data-redis`;
- Spring Cache when testing annotations;
- JUnit Jupiter;
- Testcontainers core/JUnit Jupiter integration;
- Docker or a Testcontainers-supported container runtime available locally/on CI.

These are illustrative choices. Specific versions must come from your project's BOM and be checked for compatibility with your Spring Boot/Testcontainers versions; do not apply arbitrary version numbers across an entire system.

### 4.1. Maven dependencies (relevant excerpt)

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

The snippet shows only the dependencies; **dependency management/BOM is required** for versions. If the project does not use the Spring Boot Maven parent/BOM, declare compatible versions according to your build setup. Testcontainers `junit-jupiter` provides JUnit integration; `GenericContainer` from Testcontainers core is pulled in transitively via the appropriate dependency.

### 4.2. Gradle Kotlin DSL (equivalent)

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-cache")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

If the Gradle project uses Boot/BOM dependency management, versions are managed accordingly; do not mix incompatible release lines. **This is a configuration example only; you do not need to run Gradle to complete this lesson.**

### 4.3. Mandatory runtime prerequisites

Before running real tests in a project:

```text
Docker/container runtime:
  daemon reachable from the test process;
  allowed to pull approved Redis images;
  sufficient CPU/memory resources;
  connectivity works between test JVM and mapped container port;
  no hardcoded host port 6379;
  container cleanup mechanism exists after suite completion.
```

A CI runner without a Docker socket/container runtime **cannot run Testcontainers with that configuration**. That is an infrastructure blocker, not a valid reason to silently swap in a Redis mock and claim integration tests passed.

## 5. Testcontainers: standalone Redis and mapped ports

A test Redis instance can start from a specific image, for example `redis:7.4-alpine`:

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

**Image tags must be pinned and governed by CI**, considering digest pinning when reproducibility is required; the tag in the example is not guaranteed to remain the latest or secure indefinitely. For a project using Redis 8.x/Redis Stack/custom modules, choose an image compatible with the production features under test.

### 5.1. Why not use `localhost:6379`?

`withExposedPorts(6379)` declares the container port, while Testcontainers assigns a **random host port**. The Java client running on the host/test runner uses:

```java
String host = redis.getHost();
Integer port = redis.getMappedPort(6379);
```

Do not assume `redis.getHost() == "localhost"`; it depends on the Docker host or remote CI runtime.

### 5.2. Readiness is not just "container process running"

A running container does not guarantee Redis is ready to accept commands yet. Testcontainers provides readiness/wait strategies; with a standard image, you can declare an appropriate wait strategy and health check/Redis PING. **Do not insert a fixed 3-second sleep** to "wait for Redis", because CI machines vary in speed.

```java
import org.testcontainers.containers.wait.strategy.Wait;
import java.time.Duration;

// Add to the builder if appropriate for the Redis image in use:
.waitingFor(
    Wait.forLogMessage(".*Ready to accept connections.*", 1)
        .withStartupTimeout(Duration.ofSeconds(30))
)
```

This is a **builder fragment**, not a standalone Java statement. Log patterns may vary by image or Redis version; verifying readiness via a Redis `PING` command over the mapped port tests real behavior more directly. Use a mechanism with a bounded timeout and failure diagnostics; never wait indefinitely.

### 5.3. Do not enable container reuse indiscriminately

Testcontainers container reuse has a different configuration and lifecycle than default containers and easily retains state across runs. For **isolated** testing, prefer containers that are torn down after each test run; only enable reuse in local development workflows with **explicit isolation/reset**, and never assume a reused container is clean.

## 6. Wiring Spring Boot via `@DynamicPropertySource`

Spring Boot 3.x configures Redis via `spring.data.redis.host` and `spring.data.redis.port` under standard Redis auto-configuration.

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

With default `@SpringBootTest`, the project must have a discoverable `@SpringBootConfiguration` / application class. If the suite resides in another package or has multiple configurations, explicitly specify `classes = YourApplication.class` or a minimal test configuration. The code assumes the test runs inside a Spring Boot application with the Redis starter and an appropriate context.

### 6.1. Why must `@DynamicPropertySource` be static?

Spring TestContext reads properties when constructing the application context. A static `@Container` field is typically started before dynamic property suppliers are evaluated, ensuring the runtime host/port mapping is available when read.

### 6.2. Do not mix two sources of Redis configuration

If the application defines a custom `RedisConnectionFactory` bean that reads a hardcoded host, `spring.data.redis.host` may **no longer control the connection**. Tests must inject configuration into the real connection factory or apply controlled test overrides. Verify that the Redis instance used by the test is indeed the **test container** (e.g., via a container marker), rather than assuming it from `template.opsForValue().get` returning the expected value.

### 6.3. `@ServiceConnection` is another option

Some Spring Boot versions support Testcontainers integration via `@ServiceConnection` / connection details, reducing manual property mapping. However, this requires matching dependencies, image/container recognition, and lifecycle alignment with the specific Boot version. Do not blindly mix both approaches, and do not assume a standalone `GenericContainer` automatically configures Redis Sentinel or Cluster.

## 7. Run tests against real Redis, not a mocked `RedisTemplate`

When testing Redis integration:

```text
Test action:
  App -> Lettuce/Jedis -> Redis container -> App

Do not replace with:
  Mockito when(redisTemplate.get(...)).thenReturn(...)
```

Mocks are suitable for unit-testing fallback logic, but fail to catch bugs in:

- JSON/JDK serialization/deserialization and default type hints;
- Key prefix / canonical encoding;
- Actual TTL/expire/eviction commands;
- Races when multiple clients read/write concurrently;
- Lua atomicity and Redis error replies;
- Redis ACLs or client reconnection;
- Transaction / PIPELINE limitations.

### 7.1. Assertions must verify real values and state

```java
String key = "it:product:42";
template.opsForValue().set(key, "rev=7");
assertEquals("rev=7", template.opsForValue().get(key));
assertEquals(Boolean.TRUE, template.hasKey(key));
assertEquals(Boolean.TRUE, template.delete(key));
assertEquals(Boolean.FALSE, template.hasKey(key));
```

This test proves basic string roundtrip; it **does not** prove DTO serialization or Spring Cache annotations work. Every assertion must tie to a specific contract.

### 7.2. Do not treat `PING` as proof that caching works

Redis `PING` can succeed while the serializer fails to deserialize values, client timeouts are misconfigured, key prefixes differ, or cache eviction never runs. A `PING` smoke test only proves the Redis endpoint responds to a basic command.

## 8. Data cleanup: tests must be independent and parallel-safe

**Goal:** test execution order never alters results.

Approaches:

1. **Per-test container** — strong isolation, higher startup overhead.
2. **Per-class container + unique key namespace** — balances speed and isolation.
3. **Per-suite container + per-test prefix/database** — faster, but requires strict cleanup guarantees and zero hidden shared state.

### 8.1. Unique keys per test

```java
String runId = java.util.UUID.randomUUID().toString();
String key = "it:redis-template:" + runId + ":product:42";
```

Do not reuse the literal key `it:product:42` across parallel tests without isolation. When a test intentionally checks key collision across tenants, create a fixed test namespace **inside a container dedicated solely to that test** or scoped by a shared run ID.

### 8.2. Clean up keys owned by the test

```java
String key = "it:redis-template:" + runId + ":product:42";
try {
    template.opsForValue().set(key, "test");
    // assertions...
} finally {
    template.delete(key);
}
```

If the suite is killed before `finally`, a per-class/per-run container is torn down by its lifecycle anyway. Dedicated keys also prevent collisions if cleanup fails.

### 8.3. Be especially cautious with `FLUSHDB`/`FLUSHALL`

`FLUSHDB` wipes **the entire currently selected logical DB**; `FLUSHALL` wipes **every logical DB on the Redis instance**. Use them only when you are **certain the Redis instance belongs exclusively to that test** and tests do not execute concurrently against the same container. Never execute broad flushes against a host that might point to local, staging, or production Redis.

### 8.4. Separate database indices are insufficient in Redis Cluster

Redis Cluster typically supports only database 0; tests cannot rely on `SELECT 1..15` to isolate namespaces. Even in standalone Redis, logical DBs share CPU, memory, and eviction policy within one process. Unique prefixes or per-container isolation are safer for parallel and capacity tests.

## 9. Container lifecycle and Spring TestContext caching

The JUnit Testcontainers extension manages container scope per test class, whereas Spring TestContext may cache and reuse `ApplicationContext` across classes.

A common hazard:

```text
Class A starts Redis container mapped port 32771.
Spring context created with 32771, then cached.
Class A completes; Redis container stops.
Class B starts new Redis container mapped port 32798.
Class B accidentally reuses Spring context referencing 32771.
```

This can happen when mixing static per-class containers with cached Spring contexts sharing equivalent configurations. Define the lifecycle clearly:

- One shared Redis container for the suite/JVM that lives at least as long as all Spring contexts using it;
- Or force contexts not to be improperly reused (`@DirtiesContext` where appropriate, at higher startup cost);
- Or ensure each test class has distinct context/connection configuration and matching lifecycle.

### 9.1. Do not arbitrarily mix singleton containers with `@Container`

A singleton container started manually in a static initializer has its own lifecycle, whereas `@Testcontainers` + `@Container` may **stop the container after a test class finishes**. If you want a suite-wide shared container, do not accidentally let the extension stop it mid-suite. Design and verify actual lifecycle behavior in your build.

### 9.2. Do not share one global Redis across all CI jobs

Parallel CI workers can collide on keys, wipe each other's data, and alter seed state. Each job should get its own container or isolated namespace/network; if sharing an instance is unavoidable, enforce genuine isolation and avoid `FLUSH*`.

### 9.3. Allow builds to run without Docker?

You can separate Redis integration tests via tags or profiles and run them on Docker-capable CI runners. If a developer's local machine lacks a container runtime, tests must report **skipped/blocked per policy**, never automatically report as passed. Pure unit test suites without Docker dependencies can still run independently.

## 10. Test architecture pattern: fake source, real Redis

To verify caching behavior without pulling PostgreSQL into every test, you can use an in-memory repository that **only simulates the origin source**:

```mermaid
flowchart LR
    T["JUnit integration test"] --> S["Real Spring service"]
    S --> P["Real Spring Cache proxy"]
    P --> R["Real Redis container"]
    S --> F["FakeProductRepository with counter"]
    T --> A["Assert response + source load counter + Redis state"]
```

This allows the test to prove:

- Two reads for the same key -> real loader runs once on hit;
- `@CacheEvict` causes the next read to hit the source;
- Serializer, prefix, and TTL actually work;
- Redis failures are not masked by mocks.

Limitation: a fake repository **does not prove production DB transactions or outbox semantics**. Those behaviors require separate component tests with a real DB and messaging setup.

## 11. Example service using Spring Cache with real Redis

First, define a source with a read counter. This is the Spring-managed **simulated origin**, while Redis remains real Redis.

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

Public service:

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

**Key point:** `findById` is a side-effect-free query. `update` has a side effect; it must update the source first and then evict the cached entry. Because the source example is in-memory, it does not test commit/rollback. With a real database, eviction must happen **after commit** — do not assume `@CacheEvict` is automatically synchronized transactionally with the DB.

### 11.1. Test configuration for service and source

In the test, you can define:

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

In a normal Spring Boot application, `@SpringBootApplication` along with `@EnableCaching` and component scanning can provide equivalent wiring. Here, a minimal test configuration is separated to **avoid scanning the entire production application**, preventing unrelated dependencies from initializing when testing Redis behavior.

### 11.2. Complete Spring Cache integration test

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

**This test is only valid when `ProductCatalogService` is created as a Spring bean, not instantiated via `new ProductCatalogService(...)` inside the test.** Spring Cache relies on proxies; calls from another bean go through the interceptor. For other Spring Cache configurations (multiple `CacheManager` beans, custom repositories), adjust the test configuration to match production wiring.

`#p0` references the first parameter via Spring SpEL, avoiding reliance on the Java compiler retaining parameter names with `-parameters`. The `source.reads()` counter in the example is **global to the test bean**: if test methods sharing the same context run in parallel, baseline measurements can be skewed by concurrent requests. Run these methods sequentially or switch to per-key counters and isolated test data scopes.

### 11.3. A test unaware of the real cache provider is dangerous

Without forcing `spring.cache.type=redis`, the test might accidentally pick up `ConcurrentMapCacheManager` from another test configuration. In that case, hit/miss assertions still pass even though **Redis was never called**. Assert the cache manager bean type/provider and inspect Redis directly for the entry (or use network command instrumentation), rather than relying solely on the source counter.

### 11.4. Do not confuse a fake source test with database integration

In the example, source `upsert` is an atomic map operation without transactions, isolation levels, rollbacks, or outbox logic. To test `@CacheEvict` tied to database commits, use a **real DB container or transaction-aware data source** in a dedicated test; do not extrapolate from an in-memory map test.

## 12. Properly testing Redis serialization

A Redis value can be:

- UTF-8 string;
- JSON/CBOR/MessagePack via a serializer;
- JDK serialization;
- Compressed/encrypted binary;
- Hash fields mapped to Redis data types;
- Custom schema-versioned DTOs.

Tests must use **the exact production serializer/converter and `RedisCacheManager`**, because a `StringRedisTemplate` test only verifies string serialization; it does not prove the Jackson converter of `RedisTemplate<String, ProductView>` works.

### 12.1. Immutable DTO roundtrip

A versioned DTO:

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

Test design:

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

**Why use a new client?** An object returned from an in-memory Java cache might be the exact same JVM object reference; reading through the Redis wire/deserialization path forces serializer bugs to surface rather than comparing an object to itself.

### 12.2. Testing old/new schema compatibility

```text
Old application serializes:
  {"schemaVersion":2,"sku":"42","amount":"99.90"}

New application expects:
  {"schemaVersion":3,"sku":"42","price":"99.90","currency":"USD"}
```

If production rolls out with old and new pods running concurrently, verify whether cross-version reads/writes are safe. Approaches include:

- Versioned keys/regions so new code does not read legacy payloads;
- Tested backward-compatible DTO decoders;
- Generation-based cache invalidation during rollout;
- Rejecting default deserializers that silently drop critical fields.

### 12.3. Testing precision, encoding, and boundary data

At a minimum:

```text
BigDecimal 0.01, 999999999999.99
Vietnamese Unicode, emoji, ':' '/' characters
Null/missing optional fields
Maximum expected payload size
Array/list ordering
Versioned DTO with unknown field
Corrupted/truncated payload
```

If deserialization fails, classify it as a **cache invalid/serialization error**, invalidate the key (within proper scope), and either load from source or fail per domain rules. Never return an empty default DTO and report a successful cache hit.

### 12.4. Test byte-level format only when the format is a contract

If the Redis value is JSON shared across multiple services, the raw representation may be part of the contract. If Redis is strictly an internal cache for a single service, testing equality and compatibility is essential, whereas asserting JSON field ordering when the serializer does not guarantee order creates brittle tests.

## 13. Cache keys: test namespace, tenant, variant, and normalization

Example logical keys:

```text
product:v3:tenant-A:sku-42:lang-vi
product:v3:tenant-B:sku-42:lang-vi
product:v3:tenant-A:sku-42:lang-en
```

All three keys must remain distinct if data depends on tenant or locale. Do not test only the single-tenant happy path.

### 13.1. Testing delimiter collisions

A naive builder:

```text
tenantId + ":" + sku

tenantId="A:B", sku="C"  -> "A:B:C"
tenantId="A",   sku="B:C" -> "A:B:C"
```

Test a canonical encoder using length-prefixing, escaping, or a typed serializer. Never assume user input will never contain `:` simply because sample fixtures do not.

### 13.2. Key scoping does not replace authorization

A tenant-prefixed key only separates representations; you still must verify the principal is authorized to read the resource. Test:

```text
Principal tenant-A asks for tenant-B SKU via forged header.
Cache has both A and B entries.

Expected:
  Request rejected based on authenticated identity.
  No B payload is returned to A even on cache HIT.
```

### 13.3. Testing key format across code changes

If `PriceKey` gains a new `currency` field while the key generator still only uses `sku`, USD and EUR entries may collide on the same cache key. Test using **the same SKU with variants having different prices**, interleaved across requests to expose collisions.

### 13.4. Do not scan a shared Redis instance to assert keys

Tests may inspect specific known keys in a dedicated container. Avoid running `KEYS *` on shared or production instances because scanning the entire keyspace harms latency; Testcontainers tests should read exact known keys or use a scoped region adapter.

## 14. TTL and expiration: verify outcomes without relying on exact milliseconds

Redis TTL relies on real server wall-clock time. A brittle test looks like:

```java
template.opsForValue().set(key, "value", Duration.ofMillis(300));
Thread.sleep(300);
assertNull(template.opsForValue().get(key));
```

This test can fail due to scheduling jitter, CI load, and millisecond drift. Better design:

1. Assert the key is stored with TTL > 0 and is not persistent.
2. Wait up to a reasonable bounded window for expiration to occur.
3. Assert the key eventually disappears, without demanding exact millisecond timing.

### 14.1. Testing TTL with Awaitility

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

Awaitility may be included via the test starter or added as a dedicated test dependency depending on the project. The 2s/6s values are **illustrative**; choose tolerances suited to your CI environment. On extremely slow runners, checking `getExpire` immediately after writing may encounter an already-expired key if TTL is tiny; pick a generous enough TTL and separate TTL calculation unit tests from integration expiration tests.

### 14.2. Redis TTL sentinel return values

Redis `TTL/PTTL` has well-defined semantics:

```text
-2: key does not exist
-1: key exists without an expiry
>0: remaining time to live
```

Spring Data Redis `getExpire` returns a `Long` in the requested unit and may return `null` if unavailable. Do not write `TTL > 0` assertions and overlook persistent keys; a missing-TTL key returning `-1` must be caught.

### 14.3. Testing TTL reset on update

Two distinct behaviors must be tested separately:

```text
SET key value EX newTTL:
  resets expiration based on the new command.

Certain mutation commands:
  may preserve or alter TTL depending on the command.
```

If the application expects `@CachePut` to provide sliding TTL, test explicitly: inspect the remaining TTL after refresh to confirm it actually resets. Do not assume every Redis command resets expiry automatically.

### 14.4. TTL expiration timing does not match event callback timing

Redis key expiration can be lazy or active; a key can be logically expired before a keyspace notification event fires. Never rely on expiration notifications as the sole source of truth for refunds or quota state; test business expiration against an authoritative source/ledger.

### 14.5. Separate time-logic unit tests from Redis integration tests

Business boundary checks like `now < expiresAt` should be unit-tested using `Clock.fixed`. Redis integration tests verify **that keys carry TTLs and eventually expire**, rather than trying to substitute for nanosecond-precision unit tests.

## 15. Testing invalidation: update the source and ensure the cache disappears

Using the service from Section 11:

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

### 15.1. Avoid mutating only the fake source

Calling `source.upsert("sku-42", "New")` without invoking `ProductCatalogService.update` bypasses the Spring Cache interceptor. If the cache still serves `"Old"`, that is expected behavior for a cache-aside setup that never received an invalidation. Test **the real writer path** and post-commit semantics.

### 15.2. `@CacheEvict(beforeInvocation = true)` can fail under transactions

Deleting the cache before DB commit lets a concurrent reader reload stale pre-commit data or race with a rollback. Write a dedicated test:

```text
Writer begins transaction.
Writer tries update then rollback.
Cache invalidation must follow documented policy:
  do not publish phantom new revision;
  do not allow stale writer to re-populate after later commit.
```

With the in-memory source from Section 11, transaction rollback cannot be tested. Add a real PostgreSQL/Testcontainers DB and outbox test whenever application correctness depends on commit semantics.

### 15.3. Testing missed invalidation

With Caffeine L1 + Redis L2, evicting Redis once does not automatically clear L1 on other pods. Run two instances, pause pod B's event consumer, commit a new revision, then resume; verify:

- Under eventual policy, staleness stays within budget;
- Under strict `minRevision`, old versions are not served;
- Replayed events do not regress the revision floor.

### 15.4. Distinguish cache eviction from domain invalidation

Redis can remove a key due to TTL, capacity eviction, or memory pressure — not only when a writer updates data. Test source reload behavior after a cache miss; metrics should distinguish causes where known, rather than labeling every miss as a "data change event".

## 16. Testing cache-aside with negative caching

When the source returns "SKU not found", two behaviors are possible:

1. Do not cache null; every miss hits the source.
2. Cache a `NOT_FOUND` marker with a short TTL and invalidate it when the entity is created.

### 16.1. Distinguish confirmed missing from source errors

```text
Source returns 404 confirmed:
  may negative-cache within policy.

Source timeout or Redis unavailable:
  UNKNOWN, not NOT_FOUND.
```

A critical test:

```text
1. Redis misses K.
2. Source is simulated to timeout once.
3. Service returns degraded/error, does not cache NOT_FOUND.
4. Source recovers and returns value.
5. Next read gets value, not a poisoned negative cache entry.
```

### 16.2. Test negative cache key scope

`NOT_FOUND` for tenant A does not mean tenant B lacks a SKU with the same ID. For auth-sensitive resources, negative caching can also leak existence via timing; follow API policy on `403`/`404`.

### 16.3. Test marker TTL

If a marker lives for 10 seconds and a record is created in the DB 1 second later without invalidation, users will continue seeing not-found for 9 seconds. Define a **stale negative budget** and test event invalidation or an appropriately short TTL.

## 17. Testing atomic Redis operations: one command vs multiple commands

Redis executes individual commands atomically per its execution model, yet **a `GET` followed by `SET` across multiple roundtrips does not form an atomic transaction**.

### 17.1. Lost-update race

```text
Request A GET counter = 10.
Request B GET counter = 10.
A SET counter = 11.
B SET counter = 11.
Final counter = 11; expected 12.
```

If all you need is an atomic counter, Redis `INCR`/`INCRBY` handles it in one command:

```java
String counterKey = "it:counter:" + UUID.randomUUID();
template.opsForValue().set(counterKey, "0");

Long next = template.opsForValue().increment(counterKey);
assertEquals(Long.valueOf(1L), next);

template.delete(counterKey);
```

### 17.2. Concurrency test for incrementing a counter

```text
Given:
  Counter K initialized to 0.
When:
  20 threads each execute INCR K 100 times.
Then:
  Final counter == 2,000.
```

The test must hit a real Redis instance, coordinate a near-simultaneous start (barrier), bound thread/future counts, and enforce an overall timeout. Do not claim this proves 100% production durability or failover safety: `INCR` is atomic on one Redis instance, while async replication and failover carry different guarantees.

### 17.3. Command atomicity does not guarantee system-wide correctness

Decrementing inventory via Redis `DECRBY` may be atomic in Redis, yet **it does not commit an order in the database**. If Redis times out after executing the command, a blind retry can decrement twice; an accurate idempotency ledger/transaction is required. Testing Redis command atomicity is one layer; order workflows require additional DB/saga/fault tests.

## 18. Redis transactions, pipelines, and Lua must be tested separately

Three distinct concepts:

- **Pipeline:** batches commands for efficiency; does not provide atomic isolation across the batch.
- **MULTI/EXEC:** groups commands into a Redis transaction with specific semantics; does not provide RDBMS-style rollback after a runtime command error.
- **Lua script:** executes logic atomically on the Redis server (under Redis constraints), requiring careful handling of keys, timeouts, and Redis Cluster hash slots.

### 18.1. Example: compare-and-delete lock in Lua

Do not delete another owner's lock:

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

This script ensures **owner-safe release**, not full distributed lock safety across Redis failover, network partitions, or long GC pauses. If the lock guards DB writes, evaluate fencing tokens and transactional invariants; do not declare a distributed lock safe from this Lua test alone.

### 18.2. Redis Cluster hash slots

A multi-key Lua script in Redis Cluster requires all accessed keys to map to the same hash slot. A standalone container will not catch `CROSSSLOT` errors; test against Cluster topology if production relies on multi-key Lua or transactions.

### 18.3. Testing transaction errors

Redis `MULTI/EXEC` distinguishes queue-time errors from execution-time errors. Do not assume an entire batch rolls back like SQL when a command fails at runtime. Test exact per-command outcomes, post-`EXEC` state, and how the application compensates or recovers.

## 19. Testing optimistic versioning and stale-fill prevention

A very high-value cache version-guard integration test:

```text
t0: Loader A reads source revision=7 and pauses.
t1: Writer commits revision=8.
t2: Invalidation/floor for key K becomes 8.
t3: Loader A resumes and tries to cache revision=7.
Expected: Conditional publish rejected; cache never reverts to 7.
```

### 19.1. Must be an atomic operation

A broken implementation:

```text
GET current cached revision -> 8
check incoming 7 < 8
// meanwhile other clients change state
SET value blindly
```

Use an atomic compare-and-publish (Lua/CAS/atomic map operation) binding version/generation and floor within the correctness scope. Force the race deterministically with controlled pauses/latches rather than hoping concurrency hits the window by chance.

### 19.2. Metrics must separate detected vs served

In the test above, `version_regression_rejected` may increment once, while `stale_response_served` must remain 0 if users never receive revision 7. Simply asserting "mismatch counter increased" does not prove the read path itself is safe.

### 19.3. Source versions are scoped

Only compare revisions belonging to the same tenant, resource, variant, and epoch. A retail price of 100 and a wholesale price of 110 are not stale just because their revision numbers differ; cache keys and version metadata must carry full context.

## 20. Testing event-driven invalidation across multiple processes

With per-pod Caffeine L1 and shared Redis L2, test at least two service instances:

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

Steps:

```text
1. Both A and B load revision 7 into L1.
2. Writer commits revision 8; outbox event is delivered.
3. A receives event first, B receives it later.
4. GET on A must return revision 8 per strict policy.
5. GET on B before event arrives:
   - eventual display may serve stale within budget;
   - strict minRevision 8 must never serve 7.
6. B receives event/replay; GET must never regress.
```

**This test cannot be proven inside a single JVM** if all cache entries share one Caffeine instance; the test must establish true pod-level L1 isolation (at least two application contexts with independent L1 caches) or an equivalent faithful test harness.

### 20.1. Redis Pub/Sub drops events when consumers are offline

Standard Pub/Sub does not retain messages for disconnected subscribers. If production requires durable invalidation, test with the actual stream/outbox/queue/reconciliation design rather than assuming Redis Pub/Sub supports replay.

### 20.2. Do not clear the whole cache just to "make tests pass"

If the test invokes `cacheManager.getCache("products").clear()` on both pods after a writer update, it **replaces the invalidation mechanism under test**, producing a false positive. Let the writer/event pipeline execute; the test only observes and asserts.

### 20.3. Out-of-order and duplicate events

```text
Receive PriceChanged revision=9
Receive PriceChanged revision=8 later
Receive revision=9 again
```

The floor must remain at 9 and never drop back to 8. Duplicate events must not cause state divergence. Test consumer retries and crash windows (ack before vs after Redis write) as dictated by the architecture.

## 21. Redis timeouts and disconnects: test application behavior, not just exceptions

Tests with real Redis usually pass under ideal conditions. Production experiences network latency, connection pool exhaustion, failover/reconnects, and command timeouts. Good tests verify the **response policy when Redis misses its deadline**.

### 21.1. Faults to simulate

| Fault | Safe simulation in test | What to assert |
| --- | --- | --- |
| Redis not started yet | Client calls before container is ready | Startup policy has bounded timeout and diagnostics |
| Redis process stopped | Stop container/test proxy | Does not hang indefinitely; fail-open/closed per domain |
| TCP connection cut | Toxiproxy or network test harness | Client timeout/reconnect leaks no resources |
| Added latency | Network proxy injection | Request budget is respected |
| Slow Redis commands | Test proxy/controlled Redis workload | Circuit breaker detects slow calls |
| Pool exhausted | Cap client connections and drive concurrency | Bounded wait/rejection |
| Bad DNS/host | Controlled test connection config | Clear startup failure or defined degradation |

**Never inject faults by pointing `spring.data.redis.host` to production or shared Redis.** All fault injection must target an exclusively owned test container or proxy.

### 21.2. Testing domain-specific degraded mode

```text
Given:
  Public catalog cached snapshot is within stale budget.
  Redis L2 times out; source is also slow.

Expected:
  May serve stale if tenant/schema/revision/hard-deadline rules hold.

Given:
  Checkout requires final price and real inventory.
  Neither Redis nor source returns authoritative data.

Expected:
  Must not confirm order from stale cache.
  Returns contract-compliant degraded/error response preserving idempotency.
```

**A test saying "when Redis is down, service still returns 200" proves insufficient fault tolerance.** The service could accidentally return invalid critical state or bypass authorization.

### 21.3. A cache error is not a cache miss

When a Redis `GET` times out, the application **does not know whether the key exists**. Assert that it records `CACHE_TIMEOUT` and does not write a `NOT_FOUND` marker that poisons subsequent reads.

### 21.4. Verify real resource release

A request that times out after 200ms while the underlying Redis/DB work runs for 10 seconds causes connection and worker backlogs. Check active commands, pending tasks, executor queues, and permits after timeouts. `Future.cancel(true)` does not automatically cancel server-side I/O.

## 22. Using a network proxy to inject latency and packet drops

Testcontainers can be paired with a dedicated network proxy (e.g., Toxiproxy) placed between the client and Redis.

```mermaid
flowchart LR
    J["JUnit + Spring client"] --> TP["Fault-injection proxy"]
    TP --> R["Redis isolated container"]
    T["Test controls latency/bandwidth/cut"] --> TP
```

Instead of stopping Redis for every test, configure the proxy:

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

### 22.1. What to verify

1. Redis client command timeout is smaller than the overall request deadline.
2. No unbounded retries when the proxy drops packets.
3. Circuit breaker detects slow/failing calls and transitions `OPEN` as configured.
4. Once Redis recovers, half-open probes do not cause a Redis/DB thundering herd.
5. Application never caches errors as business `NOT_FOUND`.
6. Metrics capture `redis_timeout`, `redis_pool_wait`, fallback decisions, and source QPS.

### 22.2. Ensure the proxy is on the client's actual path

If the Spring app still points directly at the Redis container, tests stay green even with toxic faults enabled — a **test wiring bug**. Assert the client endpoint host/port and verify that cutting the proxy actually **blocks real Redis commands**.

### 22.3. Testing timeouts with tolerances

```text
Request deadline configured = 800ms
Redis command timeout       = 100ms
Injected network latency    = 500ms

Expected:
  Redis attempt does not consume entire 800ms budget.
  Request finishes before acceptable hard bound (+ test tolerance).
```

Do not write `assertElapsedTime == 100ms`; OS scheduling, CI load, and JVM warm-up add jitter. Assert a meaningful upper bound and log observed p95/p99 and attempt counts to confirm the command actually timed out.

## 23. Standalone Redis does not represent Cluster/Sentinel/replicas

A standalone Redis container is suitable for:

- Basic string/hash/set/sorted-set operations;
- TTL/expiration and serialization;
- Single-node atomic operations and Lua scripts;
- Basic Spring Cache lookups and invalidation;
- Simple connection timeout/circuit behavior.

It **does not adequately test**:

- Redis Cluster hash slots, `MOVED`/`ASK` redirects, and topology refresh;
- Cross-slot multi-key operations;
- Sentinel discovery, primary promotion, and client reconnect;
- Async replication lag and replica reads;
- Failover rollback / loss of acknowledged-but-unreplicated writes per configuration;
- Production ACL/TLS/certificate rotation unless the container mirrors them;
- Redis memory eviction policies under production-sized loads;
- Persistence/AOF/RDB recovery semantics if run purely in transient memory.

### 23.1. When is a topology integration test needed?

If production uses **Redis Cluster**, include at least one suite running an actual Redis Cluster topology to test hash tags, multi-key Lua, and client redirects.

If production uses **Sentinel**, test discovery, failover, and reconnection when the primary goes down — do not just stop standalone Redis and restart it at the same address.

If production reads from **replicas**, test artificial replication lag, replica selection, and `minRevision` enforcement. A single Redis primary cannot expose those bugs.

### 23.2. Matching topology in an isolated environment

You can start multiple Redis containers on a Testcontainers network configured as Sentinel/Cluster/replicas for your test goals, or use a dedicated test harness. Manage announced addresses/ports carefully so the host/test JVM can reach them; misconfigured Cluster nodes may advertise internal Docker IPs unreachable from the test runner.

### 23.3. Never turn production incidents into your test environment

Even if a cluster test suite is expensive, never run destructive tests on shared staging Redis serving live tenants. Provision a **dedicated cluster per CI/test job** with clear quotas, cleanup, and pinned image/config versions.

## 24. Testing Redis Cluster: key hash tags and multi-key logic

Redis Cluster partitions keys across hash slots. Keys in different slots cannot arbitrarily participate together in a multi-key script or transaction the way they do in standalone mode.

Example pair of logically related keys:

```text
quota:{campaign-42}:remaining
quota:{campaign-42}:reservation:order-001
```

The `{campaign-42}` hash tag forces keys sharing that tag onto the same hash slot under Redis Cluster key-slot rules. **This is a partitioning technique, not an authorization or cluster-wide locking mechanism.**

Test:

```text
Given:
  Dedicated test Redis Cluster with multiple masters/slots.
When:
  Multi-key Lua reads quota and writes reservation keys.
Then:
  Script succeeds only with valid same-slot keys.
  Intentionally different-slot case gets expected error.
  Caller maps CROSSSLOT/redirect errors correctly.
```

### 24.1. Do hash tags increase hot-spots?

Forcing all keys under one global hash tag concentrates load onto a single slot/node, negating Cluster distribution. Test both functional correctness and load distribution; do not slap `{global}` onto every campaign just to make a multi-key script run.

### 24.2. Single-slot atomicity does not solve cross-DB business transactions

A Lua script decrementing quota and writing a reservation in the same slot is atomic in Redis, while an order database commit sits outside that transaction. Test idempotency, compensation, ambiguous-timeout retries, and reconciliation independently.

### 24.3. Testing topology refresh

When cluster topology changes or slots migrate, the Redis client can receive `MOVED`/`ASK` responses. Integration tests must prove the driver refreshes topology and retries within the configured budget, without turning Redis redirects into unbounded HTTP retries.

## 25. Redis Sentinel: simulating primary failover and reconnect

With a Sentinel topology, a test can:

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

**Never promise that every acknowledged write survives failover** when async replication has not yet forwarded it. Tests must validate actual Redis persistence/replication settings alongside authoritative-source recovery paths.

### 25.1. Testing eventual vs strict reads

If clients read replicas or fail over to a lagging state, a successful `Redis GET` can return an older revision. Under read-your-writes `minRevision` requirements, the service must reject it, fetch a sufficiently fresh version from the origin, or fail closed per policy.

### 25.2. Cleanup must stop the entire topology

Do not stop only the primary while leaving Sentinel/replica containers orphaned between runs. Networks, volumes, and contexts must be torn down within their scope, with clear ownership of images, certs, and ports.

## 26. Security integration tests for Redis

Redis enforces protection at the **service connection** layer, whereas user authorization lives in the application. Both layers require separate testing:

| Layer | What to test | What not to assume |
| --- | --- | --- |
| Redis ACL | Valid/invalid credentials, command/key scopes | Redis ACLs replace object-level user authorization |
| TLS | Client certificate verification, trust chain, timeouts | TCP connect success implies TLS security |
| Network | Only the test service can reach the container | Dynamically mapped ports are automatically secure in all CI |
| Cached data | User A cannot view user/tenant B's cache | Correct Redis key structure alone equals authorization |
| Serialization | No unnecessary plaintext tokens/passwords/PII stored | Cached values are harmless just because they are ephemeral |
| Admin/debug | Test endpoints do not leak raw Redis values | Redis is internal so auditing is unnecessary |

### 26.1. Do not use auth-less standalone Redis to prove TLS/ACL

Default Redis images may require no password and disable TLS. If production enforces Redis ACLs and TLS, an unauthenticated test only verifies **data behavior**; run a dedicated suite configured with matching certificates and ACL rules using isolated test secrets (never production credentials).

### 26.2. Testing cached data after permission revocation

```text
1. User A has access, GET -> Redis caches protected data.
2. Admin revokes A's permission.
3. A calls GET again while Redis still registers HIT.
4. Authorization boundary must deny; no protected body returned.
```

This test must cross the Spring-managed boundary, not call `RedisTemplate` directly. `@Cacheable` can return the cached value before entering the method body, so an authorization check placed **inside a cached method** will be bypassed on a cache hit.

### 26.3. Keys containing PII

When inspecting Redis keys, test logs and metrics must not emit raw email addresses, access tokens, cookies, or user secrets. Even though test data is synthetic, instrumentation habits must mirror production policy: bounded labels and redaction.

## 27. Testing a single application with Caffeine L1 and Redis L2

When a service uses a multi-level cache:

```text
Request -> Caffeine (local per JVM) -> Redis (shared) -> DB
```

A test calling `StringRedisTemplate` alone does not verify that Spring's L1/L2 pipeline is wired properly. Test:

1. First miss -> DB load -> populates L2 and L1 per design;
2. Second request on same pod -> L1 hit;
3. Another pod -> L1 miss, L2 hit;
4. Writer update/evict -> neither tier serves known stale data;
5. Redis down -> fresh L1 hit may still serve; L1 miss triggers correct fallback;
6. Pod restart -> L1 cold, L2 warm, no source stampede;
7. Different L1/L2 TTLs -> freshness policy still holds.

### 27.1. Spring Cache does not compose a multi-level manager automatically

Declaring two cache managers does not automatically make Spring Cache query L1 then L2 in sequence. You need an explicit composite/multi-level cache adapter/manager with defined semantics or explicit service orchestration. Tests must exercise the project's **real implementation**, never assuming multi-tier `@Cacheable` magic.

### 27.2. Do not let L1 silently extend staleness

A 30s Redis L2 TTL combined with a 5-minute Caffeine L1 retention does not grant permission to serve 5-minute-old data. Test snapshot `freshUntil`/`staleUntil` bounds and source revisions, not merely technical TTLs.

### 27.3. Do not mutate cached Java objects

Caffeine typically stores object references directly. If a DTO is mutable, one request mutating a field alters what subsequent requests read. Test immutable snapshots/defensive copies and forbid in-place redaction. Because Redis serialize-deserialize creates copies, such mutation bugs often surface only in L1.

## 28. Testing request deadlines and load bounds when Redis is slow

A flawed cache-aside fallback implementation can cascade:

```text
Redis timeout 500ms
Redis retry 500ms
DB timeout 1,000ms
DB retry 1,000ms
Response overhead 50ms
Total > 3s despite 800ms API deadline.
```

Tests need a **shared deadline budget** and bounded concurrency:

```text
Given:
  Injected Redis latency = 400ms.
  Source response latency = 900ms.
  API deadline = 800ms.
  Source concurrency limit = 8 loads/pod.

When:
  500 concurrent requests arrive.

Then:
  No unbounded queues/futures.
  Source in-flight <= 8 per pod.
  Caller receives allowed stale or degraded response.
  No business-critical operation is committed from stale cache.
  Underlying source work stops or remains bounded after timeout.
```

### 28.1. Do not confuse 8/pod with 8/cluster

With 20 pods, 8 origin calls per pod can still drive 160 concurrent requests to the DB. Integration and load tests must account for the cluster-wide budget and other services sharing the same origin.

### 28.2. Circuit breakers must distinguish misses from slow calls

A fast Redis cache miss **is not a Redis failure**. A Redis hit taking 500ms against a 100ms budget is a slow call; test breaker thresholds and half-open probes against true slow/error semantics rather than exception counts alone.

### 28.3. Retry budgets and idempotency

An idempotent Redis `GET` may retry within remaining deadline budget; a Redis `DECRBY` or order mutation must never blindly retry after timeout (the command may already have executed). Test outcomes, idempotency keys, and source ledgers according to domain requirements.

## 29. Testing resource cleanup and preventing leaks after failures

A suite with many Redis test classes can appear green while leaving behind:

- Unstopped containers/processes;
- Unclosed connection pools / Redis clients;
- Still-running scheduled refresh executors;
- Shared in-flight registries holding dangling futures;
- Temporary files, volumes, or test certs left uncleaned;
- High-cardinality metrics labeled with per-test IDs;
- Reused Spring contexts holding connection factories bound to old ports.

### 29.1. Testing post-fault recovery

```text
1. Start test service connected to Redis.
2. Inject cutoff/latency.
3. Trigger requests and timeouts.
4. Remove toxic / restart isolated Redis.
5. Run fresh GET/SET and verify success.
6. Verify client in-flight/queues return to baseline.
7. Stop test and ensure zero Redis/container leaks.
```

A single succeeding request after reconnect is not enough; pools or threads may still leak and exhaust after a few hundred calls.

### 29.2. Container logs and diagnostics

When tests fail, capture bounded container logs, safe Redis `INFO` counters, client exceptions, and mapped endpoints for debugging. Never dump raw Redis values or credentials into CI logs. Where CI retains logs long-term, test data must also be synthetic/anonymized.

### 29.3. Intentionally fail assertions to verify cleanup

In a dedicated harness test, throw an exception between `set` and `delete` and verify that `finally` blocks or container lifecycles still clean up properly. Never rely solely on happy-path cleanup to assume test independence.

## 30. Test repeatability: verify reruns and shuffled order stay green

A solid integration test suite must satisfy:

```text
Run A: tests in declared order -> pass
Run B: randomized order -> pass
Run C: repeat same suite -> pass
Run D: 2 parallel CI jobs -> pass
Run E: after forced test failure -> next run pass
```

If a test only passes when `testCreate` runs before `testRead`, it has state coupling. If two parallel jobs both wipe DB index 0, it is an isolation bug.

### 30.1. Independence principles

- Each test seeds its own data and key namespaces.
- Never depend on leftover data from a prior test.
- Never share unreset mutable static state.
- If sharing a Redis container per class, isolate keys with UUIDs.
- If a test requires predictable collisions, use a dedicated namespace and clean its exact keys.
- When reusing cached Spring contexts, manage bean state and Redis lifecycle accordingly.

### 30.2. `@DirtiesContext` does not clear Redis data

`@DirtiesContext` forces Spring TestContext to discard/close the application context per scope; **it does not delete Redis keys** inside the container. Conversely, flushing the Redis DB does not clear Spring bean caches, connections, or background threads. Handle both when isolation demands it.

### 30.3. Do not depend on cross-thread Redis command ordering

Redis executes each command serially, yet tests must not assume two worker threads reach the server in the order threads were created in Java. Assert invariants (final count, no stale publish, winner outcome) unless latches/barriers enforce sequence explicitly.

## 31. CI pipeline: running Redis integration tests on container-capable runners

A pipeline can be organized into stages:

```text
Stage 1: Unit tests (no Docker)
  - Cache key canonicalization, TTL/freshness policy
  - Version guard and authorization decisions

Stage 2: Standalone Redis integration
  - Testcontainers Redis
  - RedisTemplate/Spring Cache/TTL/Lua/serialization

Stage 3: Topology-specific integration (when applicable)
  - Cluster/Sentinel/failover/replica lag
  - Multi-pod Caffeine invalidation

Stage 4: Performance / fault game day
  - Latency injection, connection stress
  - Recovery, bounded load, stale policy
```

### 31.1. What do CI runners require?

1. Appropriate Java/JDK and build dependencies;
2. Docker/container runtime reachable by Testcontainers;
3. Permission to pull approved Redis images;
4. Working networking and mapped ports;
5. Enough CPU/memory/disk for parallel containers;
6. Cleanup policies on job failure or timeout;
7. Protected CI logs and artifacts.

If runners use Docker-in-Docker, rootless Docker, or a remote daemon, verify how Testcontainers resolves host and mapped ports. Never assume `localhost` is always the Docker host inside a CI runner.

### 31.2. Never give test runners access to real Redis

A serious hazard:

```yaml
# WRONG if this host is actually staging or production Redis.
spring:
  data:
    redis:
      host: redis-staging.internal
      port: 6379
```

Integration tests must obtain connection info **from the newly launched container** or a job-exclusive test Redis instance. You can add fail-fast guards in the test profile:

```text
Fail fast if:
  Redis host matches a forbidden/prod DNS suffix;
  container has not started or lacks a mapped endpoint;
  destructive cleanup targets a non-test connection;
  active runtime profile is production.
```

Guards only reduce risk; ideally CI has **zero production secrets or network routes to production Redis**.

### 31.3. Image pinning, resource cleanup, and reproducibility

`redis:7.4-alpine` is only an example. For reproducible CI:

- Pin versions/digests per policy; never use `latest` unconditionally.
- Track CVEs and test Redis/client upgrades intentionally.
- Choose images supporting Redis modules/Redis Stack if the app requires them.
- Never bind fixed host port 6379 across parallel jobs.
- Keep Testcontainers cleanup/resource-reaper enabled; never disable it just to force a green pipeline while leaving orphan containers.
- Separate heavy topology/chaos tests from fast smoke suites, while mandating them whenever failover/cluster code changes.

### 31.4. Test class suffixes do not define build lifecycles on their own

A Maven build might bind Surefire to `*Test` and Failsafe to `*IT`. Gradle might use `test` or a custom `integrationTest` task. Configure the build tool properly; skipping `*IT` classes due to naming mismatches makes a green pipeline **mean nothing about integration coverage**.

Illustrative commands developers can run in appropriately configured projects:

```bash
./mvnw verify
./mvnw -Dtest=RedisTemplateIT test
./gradlew test
./gradlew integrationTest
```

These commands are **illustrative guidance and were not executed in authoring this lesson**. If CI lacks Docker, report the suite as blocked/skipped per policy — never fall back automatically to a Redis mock and claim a pass.

### 31.5. Classifying pipeline failures

```text
Docker daemon unreachable  -> TEST INFRA FAILURE
Redis image pull failed    -> TEST INFRA FAILURE
Cache value wrong on GET   -> PRODUCT BUG
TTL exact-ms flaky         -> TEST DESIGN BUG
Spring context old port    -> TEST LIFECYCLE BUG
```

Do not catch all exceptions and skip/`assertTrue(true)` just to keep the build green. Log the failure class and root cause clearly so the right layer gets fixed.

## 32. Essential assertions beyond `assertEquals`

| Subject | Practical assertion | Proves |
| --- | --- | --- |
| Value | Redis roundtrip preserves exact type/fields | Serializer/wire contract |
| Key | Proper namespace/tenant/variant | Zero collision |
| TTL | Expiry set and eventually absent | Redis TTL enforced |
| Miss | First read loads source; second hits | Cache-aside behavior |
| Evict | Writer update -> next read gets fresh value | Invalidation path |
| Negative | Timeout does not store `NOT_FOUND` | Source failure does not poison cache |
| Atomic ops | `INCR` final count exact | Single-command atomicity |
| Lua | Wrong owner cannot release lock | Compare-and-delete semantics |
| Version | Lower revision cannot overwrite higher | Stale-fill prevention |
| Multi-pod | Pod B never returns known-bad version | L1/L2 consistency contract |
| Fault | Redis timeout never hangs API | Deadline/circuit/fallback |
| Resources | In-flight/queues return to baseline | Zero leaks |
| Metrics | Hit/miss/rejected/stale recorded accurately | Observability correctness |

### 32.1. Asserting response values alone is insufficient

Getting `"Old"` back on two `GET` calls could come from a real Redis hit, the DB returning the same value, a Caffeine L1 hit, a static field, or an HTTP client cache. To prove the Redis path ran, check **source load counters, cache provider identity, Redis state, or trace outcomes** within the appropriate scope.

### 32.2. Do not use a single latency check as a benchmark

Asserting `elapsed < 5ms` is brittle and hostage to CI scheduling. Verify functional hits via source call counts, and measure throughput/p95/p99 in proper load tests with sufficient samples, warm-up, and controlled environments.

### 32.3. Testing after a loader exception

When the source throws an exception, verify that the next request after recovery retrieves fresh data rather than hitting a poisoned error marker or cached `null` in Redis.

## 33. Observing integration tests through metrics and logs

Tests do not need a running Prometheus server; you can assert against Micrometer `MeterRegistry` or a test recorder wired into the Spring context:

```text
cache.lookup_total{tier=l2,outcome=hit}
cache.lookup_total{tier=l2,outcome=miss}
cache.timeout_total{tier=l2}
cache.publish_rejected_total{reason=below_floor}
cache.stale_served_total{region=public-catalog}
source.load_total{outcome=success}
source.load_rejected_total{reason=bulkhead}
```

These are **suggested application metric names**; Spring Cache/Redis do not emit all of them out of the box.

### 33.1. Counting at the exact decision point

A request missing L1 and hitting L2:

```text
L1 miss += 1
L2 hit += 1
Final response fresh += 1
Source load += 0
```

Do not increment `source.load_total` merely on a cache miss; do not increment `stale_served` when a stale candidate is rejected and the DB supplies fresh data instead.

### 33.2. Cardinality, auditing, and logging

Never attach `cache.key=SKU-42` or `tenantId=<UUID>` to metric labels; high cardinality and privacy risks are severe. Stick to bounded labels like `tier`, `region`, `outcome`, and `dependency_class`.

On test failures, preserve bounded Redis container logs, test ID, mapped host/port, serializer config, source call count, and exception class. **Never print Redis passwords, raw PII, or full cache values** into CI logs.

## 34. Flaky Redis tests: root causes and fixes

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Random connection refused | Redis not ready or context holds old port | Proper readiness + lifecycle |
| TTL test fails near boundary | `Thread.sleep`/scheduler jitter | Eventual assertions, adequate TTL |
| Wrong source read count in parallel | Shared fake source/static counter | Unique keys + baseline + isolation |
| Evict passes alone, fails in suite | Leftover keys from prior test | Per-test namespace/container scope |
| Redis key missing yet cached response served | Caffeine L1 served the value | Isolate L1/L2 or measure per tier |
| Container fails image pull | Registry/network/quota | Image mirror/cache and CI preflight |
| Connection wrongly targets localhost | Remote Docker host | Use `getHost()` + mapped port |
| Context holds stopped Redis port | Spring context caching | Shared container lifecycle or dirty context |
| Concurrency test always passes | Race never forced to overlap | Barriers/latches and controlled pauses |
| Cluster `CROSSSLOT` | Multi-key ops span hash slots | Hash tags/schema + topology tests |
| Failover loses ACKed writes | Async replication or persistence setup | Measure and clarify durability contract |
| Hit-rate metrics skewed | L1 + L2/duplicate hooks | Separate tiers/denominators and single instrumentation owner |

### 34.1. Retrying tests does not fix flakiness

If an integration test fails 20% of the time and CI retries three times until green, preserve the failure logs and fix the real root cause. Retries hide design races, and blindly raising timeouts only slows suites down without fixing correctness.

### 34.2. Never depend on test method order

A test passing only because another test populated the cache is structurally broken. Each test must seed its own inputs and expected state. To test a multi-phase workflow, structure it cleanly inside **a single test**, rather than passing shared state via method-ordering annotations.

### 34.3. Fake clocks differ from Redis server time

A JVM `Clock.fixed(...)` only governs Java business logic. Redis server expiration runs on the real Redis clock, so advancing `Clock.fixed` will not expire Redis keys. Use unit tests for time policy and separate integration tests for eventual expiration.

### 34.4. Connection-timeout tests need dedicated deadlines

If the Redis driver lacks a configured command timeout, intentionally dropping TCP traffic can block for a very long time. Set test-level timeouts, client I/O timeouts, and harness cleanup; note that a test-level timeout only aborts the caller and does not prove underlying client sockets were freed.

## 35. Capstone lab: flash-sale pricing with three cache layers

An API setup:

```text
Pricing DB: authoritative source
Caffeine L1: per application pod
Redis L2: shared
Outbox/broker: invalidation events
Spring application: cache reader + pricing policy
HTTP display endpoint + checkout command
```

Contract:

- Product display pages may serve short bounded stale data per policy, accompanied by `dataAsOf`.
- Checkout must never finalize a known-incorrect price version; enforce authoritative quote/source checks.
- Every tenant/price list/currency forms a distinct cache variant.
- Redis errors must never push unbounded misses onto the DB.

### 35.1. Multi-phase scenario

```text
Phase A:
  DB revision=17, price=100000 VND.
  Populate Redis L2 and Caffeine L1 on Pod A/B.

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

### 35.2. Acceptance criteria matrix

| Invariant | Test evidence |
| --- | --- |
| Isolation | Tenants, price lists, and currencies never cross-read |
| TTL | Redis key carries expiry and eventually expires |
| Serialization | DTO revision/amount/currency roundtrips cleanly |
| Freshness | `minRevision=18` rejects rev17 |
| Outbox | Events publish post-commit; replay is idempotent |
| Event order | Event 17 never lowers floor 18 |
| Per-pod L1 | Pod B never serves known-bad data when events lag |
| Cache outage | Redis failure never bypasses quote validation |
| Capacity | Origin loads stay bounded when Redis is slow |
| Observability | Detected, rejected, and stale-served counters distinguished |

### 35.3. Do not manually clear caches to pass tests

If a test invokes `cache.clear()` across pods after writer commit, it **replaces application invalidation with test code**. Let the writer, outbox, and consumers run while tests observe and assert. Clean up test keys only after the test concludes.

### 35.4. Record environment scope in the test report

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

A standalone Redis test does not prove Sentinel failover, Cluster slot redirects, CDN caching, or DB transactional outbox behavior. Tie every claim strictly to the environment actually tested.

## 36. Minimum test matrix for a standalone Redis suite

| Category | Happy path | Failure / edge case |
| --- | --- | --- |
| Connectivity | PING, GET/SET | Startup delay / refused connection |
| Serializer | DTO roundtrip | Unknown schema / corruption |
| Key builder | Tenant/variant distinct | Delimiter collision / forged tenant |
| TTL | Key expires | Persistent key / expiration boundary |
| Invalidation | Update -> fresh reload | Wrong key / rollback |
| Negative cache | Confirmed `NOT_FOUND` | Timeout never becomes `NOT_FOUND` |
| Atomic ops | `INCR` accurate total | `GET+SET` lost-update demonstration |
| Lua | Owner-safe release | Wrong owner / missing key |
| Spring proxy | `@Cacheable` HIT | Self-invocation / wrong `CacheManager` |
| Version guard | Newer publish wins | Late loader old revision |
| Fault handling | Redis healthy | Timeout/reconnect/retry budget |
| Cleanup | Unique keys removed | Mid-test exception, repeat run |

Standalone tests do not substitute for Cluster hash-slot, Sentinel failover, replica lag, or application security suites when production depends on them. A good test plan states **exactly which capabilities were proven** rather than slapping on a generic "Redis tested" label.

## 37. Runbook when a Redis integration test fails

### 37.1. Confirm connection to the right environment

1. Verify the Redis container belongs to this test job and is ready.
2. Verify Spring `RedisConnectionFactory` uses the container's host and mapped port.
3. Confirm no custom connection factory hardcodes another host.
4. Check test namespaces and whether a container was accidentally reused/shared.
5. Never jump straight to `FLUSHALL` as a first debugging step.

### 37.2. Isolate source bugs from cache bugs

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

### 37.3. Verify determinism

Re-run tests within the same class, across shuffled class order, and concurrently under quota. If failures occur only in CI, inspect Docker host mapping, resource limits, and CPU starvation. Do not blame Redis because a 300ms `sleep` drifted past a boundary.

### 37.4. If the issue appears only in production topology

Confirm whether production Redis is standalone, Cluster, or Sentinel, along with replica-read, TLS/ACL, and failover policies. Stand up an isolated matching topology before declaring a fix verified. **Never create a test by hitting production Redis directly.**

### 37.5. Conclusions require evidence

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

Never attach bearer tokens, Redis passwords, or real personal data to bug reports; use synthetic data and redacted logs.

## 38. Common misconceptions when testing Redis

| Misconception | Consequence | Correct understanding |
| --- | --- | --- |
| "Mocking `RedisTemplate` is enough to replace Redis." | Misses serializer/TTL/Lua/network bugs | Integration tests must call real Redis |
| "Redis at `localhost:6379` is already isolated." | Collides with developer or shared Redis | Per-test container / mapped port |
| "Using DB index 15 guarantees no accidental deletes." | Indexes share process; Cluster lacks multi-DB | Dedicated namespace / container |
| "`FLUSHALL` before every test keeps everything safe." | Wipes others' data on wrong instance | Unique namespace + scoped cleanup |
| "Testcontainers always maps Redis to port 6379." | Port conflicts and wrong CI connections | Use `getMappedPort(6379)` |
| "Running container means Redis is ready." | Startup races | Bounded readiness strategy / command check |
| "I enabled container reuse so every test starts clean." | Stale state persists across runs | Explicit reset/isolation or disable reuse |
| "Spring contexts never get reused." | Stale port after per-class container stops | Manage TestContext + container lifecycle |
| "`@SpringBootTest` always uses `RedisCacheManager`." | Could use Map or another `CacheManager` | Verify provider bean and Redis state |
| "Identical responses twice prove a cache hit." | Source might simply return the same value | Assert source call count / tier |
| "`@Cacheable` works even when called via `this`." | Proxy advice gets bypassed | Test real bean boundary calls |
| "String GET/SET covers JSON DTO serialization." | Type/precision/schema bugs slip through | Test production serializer |
| "Tenant-prefixed keys eliminate auth checks." | Forged headers and cross-tenant leaks | Auth at boundary + key scoping |
| "Redis `TTL=0` means key lives forever." | Nearly expired or missing; `0` != `-1` | Know `TTL/PTTL` sentinels and units |
| "`Thread.sleep(300)` reliably tests 300ms TTL." | Flaky on CI | Awaitility / eventual assertions |
| "`Clock.fixed` expires Redis keys on fake time." | Redis server clock advances independently | Fake clock for unit tests; real expiry in IT |
| "Redis expiry events always fire to the millisecond." | Lazy/active expiry behavior | Never treat expiry notifications as a ledger |
| "`@CacheEvict` is automatically atomic with DB COMMIT." | Rollback/late-fill races | Transaction/outbox tests |
| "A Redis timeout is a cache miss." | Negative cache poisoning | `UNKNOWN`/timeout differs from `MISS` |
| "One `INCR` test proves all locks and quotas." | Cross-system actions stay exposed | Idempotency/ledger tests |
| "`GET+SET` equals one `INCR`." | Lost updates under concurrency | Concurrency tests + atomic commands |
| "A multi-command pipeline is an atomic transaction." | Interleaving / races | Distinguish pipeline, MULTI, and Lua |
| "`MULTI/EXEC` rolls back everything like SQL." | Misunderstood error semantics | Test real Redis transaction semantics |
| "Owner-safe Lua lock release survives failover." | Lost lock / fencing issues | Test owner + TTL + fencing per workload |
| "Standalone Redis tests cover Cluster/Sentinel." | Misses redirects/`CROSSSLOT`/failover | Topology-specific suites |
| "Putting one hash tag on all keys is best." | Hot slots and bottlenecks | Measure slot spread and key design |
| "Stopping Redis covers network latency testing." | Fails to test slow-but-alive hangs | Proxy latency / packet-drop tests |
| "Future timeout surely cancels Redis/DB work." | Resource leaks past caller timeout | Test actual I/O timeout/cancellation |
| "Redis failover never loses ACKed writes." | Async replication risk | Verify durability/consistency contracts |
| "Clearing cache in tests proves event invalidation." | Test code replaces app logic | Let writer/events run; tests observe |
| "Caffeine and Redis stay consistent across pods automatically." | Pods missing events keep stale data | Multi-pod tests + revision guards |
| "AuthZ inside `@Cacheable` always runs on HIT." | Data leaks post-revocation | Enforce auth boundary outside cached method |
| "Retrying a flaky test 3 times fixes it." | Masks races and lifecycle bugs | Capture failures, fix root cause |
| "Green build skipping Docker means Redis IT passed." | No real Redis ran | Report skipped/blocked transparently |
| "Assert a single call `< 5ms` for latency." | CI scheduling noise | Functional assertions + dedicated benchmarks |
| "Everything in Redis logs can be public." | Exposes secrets/PII/keys | Redact and lock down CI artifacts |

## 39. Self-check questions

**Q1.** Why don't unit tests mocking `RedisTemplate` prove that Redis TTL and serializers behave properly?

**Q2.** Beyond simply running Redis, what dimensions must "isolated Redis" separate?

**Q3.** Why should standard integration tests avoid `localhost:6379` and `FLUSHALL`?

**Q4.** Does `withExposedPorts(6379)` bind Redis to host port 6379?

**Q5.** How does a test runner obtain the client host and port from Testcontainers?

**Q6.** Is a running container process enough to treat Redis as ready?

**Q7.** What problem does `@DynamicPropertySource` solve in Spring Boot tests?

**Q8.** Why can a custom `RedisConnectionFactory` with a hardcoded host send tests to the wrong environment?

**Q9.** What hazard arises when pairing per-class Testcontainers with Spring TestContext caching?

**Q10.** When can a fake repository be paired with real Redis, and what remains unproven?

**Q11.** Under Spring Cache, how do you prove a cache hit genuinely bypassed the source loader?

**Q12.** Why is `new ProductCatalogService(...)` not equivalent to a Spring-managed bean for `@Cacheable`?

**Q13.** Which schema edge cases should a cached DTO test cover?

**Q14.** How do you test that identical SKUs across two tenants or currencies do not collide on cache keys?

**Q15.** How can `key = tenant + ":" + sku` suffer collisions?

**Q16.** What do Redis `TTL/PTTL` sentinel values `-1` and `-2` mean?

**Q17.** Why is `Thread.sleep(TTL)` flaky for TTL tests?

**Q18.** Can advancing `Clock.fixed` in Java force a Redis server to expire a key immediately?

**Q19.** After updating the source via `@CacheEvict`, what checks prove invalidation actually worked?

**Q20.** Can source transaction rollback be verified using an in-memory fake map?

**Q21.** Why must a Redis timeout never be negative-cached as `NOT_FOUND`?

**Q22.** How does `INCR` differ from `GET + SET` when multiple threads increment the same counter?

**Q23.** Does a Redis pipeline automatically make the whole batch atomic?

**Q24.** What must a Lua compare-and-delete lock script check before executing `DEL`?

**Q25.** Does a multi-key script passing on standalone Redis guarantee it runs on Redis Cluster?

**Q26.** What effect does the `{campaign-42}` hash tag have on two keys in Redis Cluster?

**Q27.** Why is owner-safe lock release in Lua insufficient by itself for inventory or order invariants?

**Q28.** Loader rev=7 attempts to `put` after writer raises floor=8. What should the test assert?

**Q29.** Can a single Redis instance and single JVM fully prove invalidation across 20 independent Caffeine pods?

**Q30.** Does standard Redis Pub/Sub replay missed events to an offline pod?

**Q31.** Why can't standalone Redis verify Redis Sentinel primary promotion?

**Q32.** Can replication lag or failover cause a successful Redis `GET` to return an older revision?

**Q33.** If Redis disconnects during checkout needing prices/inventory, should we serve stale cache to finalize the order quickly?

**Q34.** Which test proves authorization is re-checked after cache population and user revocation?

**Q35.** What happens if two parallel CI jobs share Redis DB index 0 and run `FLUSHDB`?

**Q36.** Does `@DirtiesContext` automatically delete Redis keys?

**Q37.** What does a passing concurrency test prove if it never actually forces contention?

**Q38.** What should Redis fault-timeout tests assert besides HTTP response time?

**Q39.** Does a 95% cache hit rate prove the cached data matches the latest DB state?

**Q40.** Why shouldn't test metrics use raw SKU or `userId` values as labels?

**Q41.** If the test environment lacks Docker, should you fall back to Mockito and mark integration tests passed?

**Q42.** What is the difference between testing "Redis connects" and testing "business correctness with Redis"?

### Suggested answers

1. Mocks only stub Java return values; they bypass wire protocol, the real Redis server, serializers, and TTL semantics.
2. Infrastructure, data/namespace, configuration/versions, and setup/cleanup lifecycle.
3. They risk hitting and wiping external data; use an isolated container, dynamically mapped port, and scoped cleanup.
4. No. It declares the container port while the runtime maps a dynamic host port.
5. `redis.getHost()` and `redis.getMappedPort(6379)`.
6. No. Use a bounded readiness strategy / `WaitStrategy` or Redis health command.
7. It injects dynamically mapped host/port values into the Spring application context before connections open.
8. Test properties will not override the hardcoded custom bean, so the client may still connect outside the container.
9. A cached Spring context can retain a connection factory pointing to the mapped port of an already-stopped container.
10. Useful for verifying cache mechanics without spinning up a DB container; does not prove real transactions, rollbacks, outbox, or SQL behavior.
11. Compare source load counters before and after repeated requests for the same key and verify the active Redis cache provider.
12. Spring Cache annotations normally rely on proxies; directly instantiated objects bypass the interceptor.
13. Current-version roundtrip, nullable fields, numeric precision, unknown/missing fields, old/new schemas, and corrupted payloads.
14. Seed the same SKU with distinct values per tenant/currency, interleave reads, and assert zero cross-variant hits.
15. Tenant `A:B` + SKU `C` and tenant `A` + SKU `B:C` both produce `A:B:C`.
16. `-1`: key exists with no expiry. `-2`: key does not exist.
17. Scheduling, network, GC, and CI load make exact millisecond boundaries unstable.
18. No. The Redis server clock and expiration engine run independently of the JVM's fake clock.
19. Populate cache with Old, update via the real service writer, read again expecting New, and check source call counts and Redis state.
20. No. A fake in-memory map lacks commit/rollback semantics; use a real database integration test.
21. A timeout means status unknown, not confirmed absence.
22. `INCR` is one atomic Redis command; multi-roundtrip `GET + SET` suffers lost-update races.
23. No. Pipelines batch commands to reduce RTT without providing transaction isolation.
24. The stored token/owner in Redis must match the caller's token so another owner's lock is never deleted.
25. No; Redis Cluster enforces hash slots, `CROSSSLOT` errors, and redirects, requiring real topology tests.
26. Keys with the same hash tag land in the same hash slot, enabling multi-key operations at the risk of creating a hot slot.
27. Locks face lease expiry and failover risks; business state still requires fencing tokens, idempotency ledgers, or transactions.
28. Conditional publish rejects rev 7, cached version never regresses, `publish_rejected` increments, and strict readers never receive stale data.
29. Not completely; multi-context/multi-pod tests with independent Caffeine L1 caches and event delivery/catch-up are required.
30. No; standard Redis Pub/Sub lacks durable replay for offline subscribers.
31. Standalone mode lacks Sentinel discovery, leader election, and promotion semantics.
32. Yes. Async replica lag or failover rollback can expose stale state depending on configuration.
33. No. Critical write commands require authoritative source checks, quotes, atomic reservations, or fail-closed rejection.
34. Populate the cache as authorized user A, revoke A, call GET again on cache HIT, and assert no protected body is returned.
35. They wipe each other's data, causing flaky runs and cross-job contamination; isolate containers or namespaces.
36. No. It destroys/closes the Spring context without wiping keys on the Redis server.
37. It proves nothing about race safety; use barriers/latches to align concurrent execution.
38. Client/server I/O cancellation, queue and connection permits, retry counts, origin QPS, and fallback correctness.
39. No. Hits do not guarantee latest DB revision, authorization validity, or policy compliance.
40. High cardinality balloons storage/query cost and risks leaking identifiers.
41. No. Report the suite transparently as blocked/skipped and run it on container-capable runners.
42. `PING`/`GET` proves basic connectivity; business correctness tests validate keys, TTLs, invalidation, versioning, authorization, and failure modes.

## 40. Pre-CI and pre-release checklist for Redis integration tests

### 40.1. Environment and isolation

- [ ] Test Redis is exclusively managed by Testcontainers/the runner, never production or shared staging.
- [ ] Redis image/version/digest along with Redis client/Spring Boot/Testcontainers versions are pinned explicitly.
- [ ] Docker/container runtime is accessible from CI runners with adequate pull rights, networking, CPU, memory, and disk.
- [ ] Clients connect via `getHost()`/`getMappedPort` or valid connection details, never hardcoded `localhost:6379`.
- [ ] Bounded readiness checks exist without fixed sleep delays.
- [ ] Test data is synthetic; no real PII or production secrets enter Redis containers or CI logs.
- [ ] Per-test unique namespaces or per-test containers prevent parallel key collisions.
- [ ] Keys and containers are cleaned up by ownership; `FLUSHALL` never runs against unverified shared instances.
- [ ] Bare Redis DB indices are not treated as sufficient isolation under Cluster or shared processes.
- [ ] Cached Spring contexts never retain connection factories pointing to stopped containers.
- [ ] Uncontrolled container reuse is disabled so every run starts from deterministic state.

### 40.2. Cache correctness

- [ ] Real Redis `GET`/`SET`/`hasKey`/`delete` and `RedisTemplate` tested.
- [ ] Production serializer tested on versioned DTOs, `BigDecimal`, Unicode, and boundary payloads.
- [ ] Invalid, corrupted, or legacy-schema payloads are never consumed silently.
- [ ] Key canonicalization, namespace, tenant, currency, locale, price list, and delimiter collision cases tested.
- [ ] Cache misses hit source; hits skip source and verify the active `CacheManager` provider.
- [ ] `@Cacheable`/`@CacheEvict` exercised through real Spring proxies, not manual `new` instantiation.
- [ ] Expiration tested with eventual consistency, not brittle exact-millisecond sleeps.
- [ ] Redis `TTL/PTTL` sentinel values checked so unintended persistent keys fail assertions.
- [ ] Negative caching differentiates confirmed absence from source timeouts/errors.
- [ ] Source-update invalidation, version/generation guards, and late-loader rejection tested.
- [ ] Zero cross-tenant leakage or sensitive field exposure on cache hits.
- [ ] Authorization enforced even after revocation during Redis/Caffeine cache hits.

### 40.3. Concurrency, atomic operations, and distributed behavior

- [ ] Redis `INCR`/`INCRBY` verified under true concurrency, not only sequentially.
- [ ] `GET+SET` lost-update risks eliminated or replaced with appropriate atomic commands.
- [ ] Lua compare-and-delete tested for owner match, missing key, and error handling.
- [ ] Transactions/`MULTI`/pipelines tested per real Redis semantics without assuming SQL rollback.
- [ ] Distributed lock/fencing/idempotency verified at the business layer when protecting DB writes.
- [ ] Per-key single-flight and global load caps tested across many keys.
- [ ] Redis L2 invalidation/catch-up verified across at least two independent Caffeine L1 pods if production runs multi-pod.
- [ ] Outbox duplicate/out-of-order/lost-event scenarios tested per chosen delivery guarantees.
- [ ] Strict `minRevision` blocks stale candidates rather than only incrementing mismatch counters.
- [ ] Hash slots, `MOVED`/`ASK`, and multi-key Lua/`CROSSSLOT` tested if production uses Redis Cluster.
- [ ] Primary promotion and client reconnection tested against real topology if production uses Sentinel.
- [ ] Replica lag and stale/read-your-writes policies tested if production reads from replicas.

### 40.4. Fault tolerance and capacity

- [ ] Redis connection refusal, command timeouts, injected latency/packet drops, and recovery tested.
- [ ] Redis timeouts never degrade into `NOT_FOUND` negative cache entries.
- [ ] Client I/O timeouts align with request deadlines without leaking background work.
- [ ] Circuit breakers distinguish fast misses from slow/failing Redis calls.
- [ ] Retries enforce deadlines, backoff, jitter, and never amplify origin load.
- [ ] Redis outages never bypass authorization, checkout, stock, or quota validation.
- [ ] Graceful degraded modes serve stale data strictly within hard age, tenant, and revision bounds.
- [ ] Source concurrency, QPS, and queues remain bounded when Redis is bypassed.
- [ ] Cold cache post-restart and warm-up paths do not trigger DB load spikes.
- [ ] Full Redis recovery verified with zero thread, connection, or future leaks.

### 40.5. CI, observability, and operations

- [ ] Unit tests run independently of Redis; integration suites pass only against working real Redis.
- [ ] Maven/Gradle build discovery genuinely runs `*IT` test classes in CI.
- [ ] Docker or image-pull failures never get masked as integration passes.
- [ ] Test reports distinguish infrastructure failures, product bugs, and flaky test design.
- [ ] Failure logs include container ID/port/test scope and exceptions without exposing secrets or PII.
- [ ] Metrics keep labels bounded and track hit/miss/timeout/source-load/stale-rejection at the right layer.
- [ ] Suites enforce overall timeouts, readiness timeouts, and failure cleanup.
- [ ] Repeated runs, randomized ordering, and parallel CI jobs stay independent.
- [ ] Dedicated fault/game-day suites cover production topology and release changes.
- [ ] Clear ownership exists for Redis test image upgrades, serializer migrations, key-schema changes, and flakiness triage.
- [ ] Cache bug fixes require regression tests **genuinely exercising Redis**.
- [ ] Authoring STEP 4 is not treated as running formal academic QA or executing the whole project; follow-on steps must proceed under Prime coordination.

## 41. Conclusion: isolated environments prove cache correctness before production load

A valuable testing workflow:

```mermaid
flowchart TD
    P["Define DATA_CACHING contract"] --> I["Start dedicated Redis test container"]
    I --> S["Spring context + real Redis client"]
    S --> D["Seed test data and unique keys"]
    D --> H["Happy path: serializer/key/TTL/HIT/MISS"]
    H --> E["Edges: invalidate/negative/error/schema"]
    E --> R["Race: INCR/Lua/stale fill/multi-pod"]
    R --> F["Faults: latency, timeout, topology failover"]
    F --> V["Assert data, source load, metrics, cleanup"]
    V --> C["CI report + regression evidence"]
```

Within **DATA_CACHING**, decisions around cache keys, TTL, eviction, invalidation, single-flight, Caffeine L1, Redis L2, and Spring Cache can harbor defects that emerge only in distributed execution or when clients talk to a real Redis server. An isolated environment lets you reproduce those conditions **without touching production Redis**, tune injected latency, control data, and verify invariants with crisp assertions.

In particular, keep in mind:

- **Only real Redis** proves serializers, wire commands, TTLs, and protocol behavior; mocks remain helpful for pure-logic unit tests.
- **Testcontainers mapped ports + unique namespaces** provide isolation, but still require careful Spring TestContext lifecycle, secret hygiene, and cleanup.
- **A standalone Redis test does not represent every topology.** Cluster, Sentinel, replication lag, and TLS/ACLs require matching test suites if used in production.
- **Assertions must prove the real execution path**: hits skip origin reloads, writer invalidation succeeds without test-forced clears, stale loaders never regress revisions, and Redis outages never turn bad state into valid answers.
- **Correctness outweighs HTTP 200 or raw cache hit rate**: checkout pricing, permissions, quotas, and inventory require authoritative sources; staleness applies strictly within explicit business contracts.
- **Green CI only means something when tests actually ran** against a valid environment without skipping or falling back to mocks; infrastructure failures and flakiness must be surfaced transparently.

**Core takeaway:** Redis integration testing in an isolated environment goes beyond asking "Does Redis connect?" — it answers "Does the application store, read, expire, invalidate, recover, and protect data accurately with real Redis under concurrency, network faults, and version updates?" Combining deterministic unit tests, Testcontainers/real Redis, topology-matched suites, fault injection, observability, and disciplined CI cleanup lets caching accelerate your system while preserving **freshness, correctness, and operability**.
