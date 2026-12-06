# Multi-Process Testing With Shared Caches

## 1. Why Is Multi-Process Testing Different From Multi-Threaded Testing?

In the **Testing** chapter of **DATA_CACHING**, caching is designed to reduce latency and source load while preserving **correctness, freshness, and capacity**. When a system shares Redis across multiple Spring Boot JVMs, a test running two threads inside one JVM is usually insufficient: two threads still share the heap, singleton beans, Caffeine L1, Java `synchronized` locks, and `static` fields.

Consider a real topology:

~~~mermaid
flowchart TD
    T["Test driver"] --> A["JVM A / Spring Boot"]
    T --> B["JVM B / Spring Boot"]
    T --> C["JVM C / Spring Boot"]
    A --> LA["Caffeine L1 A"]
    B --> LB["Caffeine L1 B"]
    C --> LC["Caffeine L1 C"]
    A --> R[("Shared Redis L2")]
    B --> R
    C --> R
    A --> DB[("Shared DB / mock upstream")]
    B --> DB
    C --> DB
~~~

Three processes have separate memory and thread pools. They coordinate only across the network, Redis, database, broker, or test protocol. Hence multi-process tests uncover issues single-JVM tests miss:

- When JVM A populates Redis, does JVM B HIT without querying the source?
- When JVM A invalidates after commit, does JVM B still hold stale Caffeine L1?
- Do two JVMs missing a hot key simultaneously cause a **cache stampede**?
- Does `synchronized` or `@Cacheable(sync = true)` actually synchronize across JVMs?
- Can a loader in A that fetched an old revision before B committed overwrite the cache?
- When a JVM crashes/restarts or misses Pub/Sub messages, does the system recover cleanly?
- Are serialization/schema versions, key prefixes, and tenant scopes compatible during rolling deploys?

**Core thesis:** running concurrent requests is not the same as running multiple **processes**. Single-JVM tests verify only intra-process concurrency.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Stand up at least two **independent OS processes/JVMs or containers** accessing shared test Redis and a shared test source.
2. Verify cross-process HIT/MISS, TTL, PUT, eviction, invalidation, Redis outages, and schema compatibility.
3. Force races across loaders, DB commits, invalidations, and cache PUTs with controllable barriers—never relying on luck.
4. Distinguish local single-flight from distributed locking, leases, fencing, and version guards.
5. Test lost/duplicated/out-of-order events, network partitions, crashes/restarts, and cache warmups.
6. Assert correctness, freshness, tenant access control, and global source call budgets.
7. Measure p95/p99, source QPS, Redis RTT, duplicate loads, memory/evictions, and stale violations.
8. Design isolated, cleanable, timeout-bounded suites safe for CI.
9. Understand the limits of fake Redis, single Spring contexts, sampled traces, and correctness-blind load tests.
10. Build a runbook to investigate a failing multi-process test.

### 1.2. A Familiar Test That Does Not Prove Distributed Behavior

~~~java
@Test
void concurrentReads() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    Future<ProductCard> a = pool.submit(() -> service.getCard(42L));
    Future<ProductCard> b = pool.submit(() -> service.getCard(42L));
    assertEquals(a.get(), b.get());
}
~~~

Both tasks can share the **same singleton Spring `CacheManager`, same Caffeine entry, and same local lock**. Even if the service uses `synchronized`, this test passes while two separate JVMs A and B would load the source simultaneously. The test also omits assertions on source-call counts, Redis state, freshness, and permission changes.

### 1.3. Signs of a True Process-Boundary Test

~~~text
Process A:
    PID = 1031
    independent JVM heap and Spring context
    shared Redis = redis-test:6379

Process B:
    PID = 1044
    independent JVM heap and Spring context
    shared Redis = redis-test:6379

Shared source:
    Product42 revision = 10

Test driver:
    request A -> warm Redis
    request B -> verify shared HIT
    commit revision 11 -> invalidate/version guard
    request A and B -> verify freshness and tenant scope
~~~

PIDs and names are illustrative. What matters is **memory isolation**, **genuinely shared Redis and source**, and an **independent driver/counter** outside both JVMs.

## 2. Define the Consistency Contract Before Writing Assertions

### 2.1. Shared Redis Does Not Create Strong Consistency Automatically

The cache-aside flow:

~~~text
Redis GET -> MISS
DB SELECT Product42 rev10
Redis SET cached Product42 rev10
~~~

spans multiple steps. Another transaction can commit rev11 between `SELECT` and `SET`. Atomic Redis commands do not make the **combined DB+cache operation** atomic. Moreover, Caffeine L1 and invalidation events are independent components.

Specify how stale each data class may be:

| Data | Permitted staleness | What to assert |
| --- | --- | --- |
| Public product description | Within freshness bound | TTL and invalidation window |
| Reference catalog | Per contract | Source revision/version |
| Display-only price | Within business limit | Currency/tenant/revision |
| Final checkout price | Never use stale cache to finalize | Authoritative quote |
| Authorization/entitlement | Typically very strict | Revocation, fail closed |
| Idempotency/payment record | Never treat as disposable cache | Durable business recovery |

Do not write tests asserting "cache is always fresh" if the design intentionally chooses eventual consistency. Verify the **exact update-lag contract** promised.

### 2.2. Turn the Contract Into Invariants

~~~text
S1. No response returns tenant t18 payload to a tenant t17 caller.

S2. When source is unchanged, after A populates Redis while B's L1 is cold,
    B reads from shared cache without making another source request.

S3. If contract requires read-after-invalidation,
    after committing rev11 and receiving ACK at the defined boundary,
    subsequent reads never return rev10.

S4. Loaders carrying an old generation must not overwrite newer data
    once the writer advances the required generation.

S5. If the system claims distributed coalescing for a hot key,
    global source loads/key/burst never exceed the designed budget.

S6. Redis errors or invalid cache payloads must never trigger
    unlimited DB/vendor fallback calls.
~~~

In S3, specify **which ACK**. A Redis `DEL` ACK does not mean all JVM Caffeine L1s received the event. If the contract permits up to 3 seconds of staleness, measure that bound; if zero staleness is required, enforce a barrier or stronger read path.

### 2.3. Three Dimensions of Success to Verify Independently

| Dimension | Question | Evidence |
| --- | --- | --- |
| **Storage correctness** | Does Redis hold the right key/value/schema/TTL? | Raw Redis inspection in test |
| **Read correctness** | Does the API return the right scope/revision/permission? | HTTP assertions against A and B |
| **Operational efficiency** | Does it cut source calls/latency within budget? | Global source counter, p99, QPS |

Asserting only Redis `GET` returns a value **does not prove** responses are not stale. Asserting only correct API responses can pass while the app hits the DB on every request, never utilizing Redis.

### 2.4. Right Data Does Not Mean Stampede Protection

If A and B miss concurrently and both hit the DB, both may return valid rev10. Correctness passes while source-load efficiency fails. Separate assertions:

~~~text
Correctness:
    authorized, right tenant, revision >= required threshold

Efficiency:
    source request count <= expected budget
    shared cache HIT after warm-up
    p95/p99/queue wait within target
~~~

Never sacrifice validation or access checks to reduce source calls. Source load metrics must be recorded at the **shared source**, never by a counter inside JVM A.

## 3. Designing a Test Harness With Independent Processes

### 3.1. Four Minimum Components

A multi-process suite needs a **test driver**, at least two independent **Spring Boot JVMs/containers**, **one shared test Redis**, and **one shared authoritative source/test stub** providing source revisions and request counters. Add brokers/outboxes, Redis Cluster, network fault proxies, and telemetry collectors as needed.

Inside containers, `localhost` points to the container itself, not host Redis or another container. Verify DNS aliases, mapped ports, and cross-process read/write before running concurrency tests.

### 3.2. Illustrative Docker Compose

~~~yaml
# Requires project-specific Dockerfiles and source-test-stub.
services:
  redis:
    image: redis:7.4-alpine
    networks: [cache-it]

  source-stub:
    image: local/cache-source-stub:test
    networks: [cache-it]

  app-a:
    image: local/product-api:test
    environment:
      SPRING_PROFILES_ACTIVE: integration-test
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
      PRODUCT_SOURCE_URL: http://source-stub:8080
      INSTANCE_ID: app-a
      CACHE_PREFIX: it-72:productCard::
    ports: ["18081:8080"]
    depends_on: [redis, source-stub]
    networks: [cache-it]

  app-b:
    image: local/product-api:test
    environment:
      SPRING_PROFILES_ACTIVE: integration-test
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
      PRODUCT_SOURCE_URL: http://source-stub:8080
      INSTANCE_ID: app-b
      CACHE_PREFIX: it-72:productCard::
    ports: ["18082:8080"]
    depends_on: [redis, source-stub]
    networks: [cache-it]

networks:
  cache-it: {}
~~~

This is a **teaching topology**; `local/...` images must be built and `source-stub` must expose controllable endpoints—it will not run out of the box without preparation. `depends_on` does not always guarantee dependencies are **ready**. The driver must await Redis `PING`, source health, and readiness on both apps, then verify A and B genuinely share the same Redis.

### 3.3. A Dedicated Namespace per Run

~~~text
Redis prefix = it:<runId>:productCard:v4::
Source fixture = test run <runId>
INSTANCE_ID = app-a / app-b (distinct)
App source/Redis endpoints identical across both JVMs
Cache codec/prefix/TTL versions match when testing compatibility
~~~

Prefer an isolated Redis container per suite. Never run `FLUSHALL` or `KEYS *` on production/shared Redis, never alter shared Redis `CONFIG`, and never delete keys outside the test namespace. Tear down containers, child processes, and network fault rules even when assertions fail.

### 3.4. Shared Sources Need a Global Counter

A `static AtomicInteger` inside app A never sees calls made by app B. Count via the shared `source-stub`, DB audit, or a coordinator receiving events from **both processes**.

Custom test-stub API:

~~~text
PUT  /__test/products/42
     {"revision":10,"priceMinorUnits":129000}
POST /__test/counters/reset
GET  /__test/counters
     {"product42Loads":1}
POST /__test/gates/product42/block-after-load
POST /__test/gates/product42/release
~~~

`/__test` endpoints are **not built-in Spring/Redis APIs**; enable them only on isolated test networks with test profiles/ACLs. Source counters must distinguish successful requests, retries, and conditional reads per contract.

### 3.5. Readiness and Process Identity

~~~text
Start Redis -> PING ready.
Start source-stub -> /health ready.
Start app A and B -> health readiness and process IDs.
Verify A can populate a sentinel test value via Redis.
Verify B can read same sentinel.
Only then execute assertions.
~~~

`Thread.sleep(2000)` is not a readiness check: heavy CI load makes it flaky. Set explicit deadlines and save child-process logs on timeout. Numeric PIDs inside separate container namespaces can collide; use container identities/instance labels and independent runtime checks.

### 3.6. Orchestration Options

| Approach | Best suited for | Limitations |
| --- | --- | --- |
| `ProcessBuilder` running two JARs | Local JVM and port debugging | Needs cleanup and log draining |
| Docker Compose | Clear topology, easy manual runs | Image builds/readiness/config |
| Testcontainers `GenericContainer` | JUnit-managed lifecycle, isolated deps | Requires Docker and app images |
| Kind/Kubernetes test cluster | Production-like routing/pod lifecycle | Resource-heavy in CI |
| Two `ApplicationContext`s in one JVM | Fast Spring wiring checks | Does not prove process isolation |
| In-memory fake Redis | Unit-testing policies | Does not prove Redis TTL/Lua/IO/failover |

Run unit tests first, multi-process integration second, and controlled fault/load tests separately. Never use production data to verify test behavior.

## 4. Baseline Test: A Writes, B Reads Shared Redis

### 4.1. `ProductCard` Fixture

~~~json
{
  "tenantId": "test-t17",
  "productId": 42,
  "name": "Keyboard",
  "currency": "VND",
  "priceMinorUnits": 129000,
  "sourceRevision": 10
}
~~~

Both JVMs must share Redis endpoint, cache name, prefix, key/value serializers, and TTL contract. Callers use a **trusted tenant context** from test auth; never accept raw tenant query params as authorization.

### 4.2. Cross-Process HIT Flow

~~~text
GIVEN:
    Clean Redis test namespace.
    Caffeine A/B empty.
    Source Product42 rev10; source counter 0.

WHEN A GET /products/42/card:
    HTTP 200 rev10.
    Source counter == 1.
    Shared Redis key populated.

WHEN B GET /products/42/card:
    HTTP 200 rev10.
    Source counter STILL == 1.

WHEN B GETs again:
    B may HIT locally; source counter STILL == 1.
~~~

B skipping the DB proves **reuse of the shared entry**, provided `source-stub` does not cache internally and the request genuinely hit B with cold L1.

### 4.3. Local L1 and Shared L2 Are Independent Layers

~~~text
A L1 HIT -> skips Redis.
B L1 MISS -> Redis L2 HIT.
A local invalidate -> does not automatically clear B L1.
Redis DEL -> B L1 may stay stale without coherence.
~~~

Verify through the API read path on both JVMs, not just Redis CLI `GET`. If Caffeine local TTL differs from Redis TTL, test each tier individually.

### 4.4. Do Not Confuse Negative Caching With Errors

| Outcome | Meaning |
| --- | --- |
| `HIT_VALID` | DTO decoded/validated with matching scope and revision |
| `NEGATIVE_HIT` | Source-confirmed `NOT_FOUND` permitted by policy |
| `MISS` | Key absent or TTL expired |
| `CACHE_IO_ERROR` | Redis timeout/connection error |
| `DECODE_ERROR` | Bytes exist yet codec/schema is invalid |
| `HIT_STALE` | Valid bytes past freshness bound |

A `404` returned due to missing permissions can be a private denial and must never serve as a global negative cache across tenants.

### 4.5. Verify Serializer Version and Prefix

~~~text
cache.name = productCard
prefix = it-72:productCard:v4::
key = trustedTenant:productId:locale:currency
value = typed ProductCard DTO schema v4
TTL = 120 seconds (example)
~~~

Comparing config strings is insufficient: prove **what A writes is actually readable by B**; serializer mismatches across processes can let Redis GET succeed while B fails to parse.

### 4.6. Spring Self-Invocation Can Bypass `@Cacheable`

~~~java
@Service
class ProductService {
    public ProductCard getCard(long id) {
        return this.cachedLoad(id); // May bypass Spring proxy.
    }

    @Cacheable("productCard")
    public ProductCard cachedLoad(long id) {
        return repository.load(id);
    }
}
~~~

In Spring proxy mode, `this.cachedLoad` bypasses the caching advisor. Tests must invoke via the Spring-managed service proxy and not mistake self-invocation hitting the DB repeatedly for broken Redis sharing.

### 4.7. `@Cacheable(sync = true)` Is Not a Distributed Lock by Default

`@Cacheable(sync = true)` depends on cache provider capabilities. Caffeine local single-flight coordinates threads within one JVM; it **never locks loaders on other JVMs**. Do not assume Spring `RedisCacheManager` gives distributed single-flight from the annotation alone. Verify with concurrent bursts across A and B against the global source counter.

### 4.8. Negative Controls Validate Detection Power

Run two comparison configs:

- **Cache disabled / local-only:** B calling after A warms must hit the source → total source count 2.
- **Proper shared Redis:** B after A uses Redis → total source count 1.

If both configs yield count = 1, the test itself is broken (same process, bad counter, B skipped, or stub caching internally). Good tests **must fail when the feature under test is intentionally disabled**.

## 5. Verifying Real Spring Cache Behavior Across Two JVMs

### 5.1. Explicit `RedisCacheManager` Configuration

~~~java
@Configuration
@EnableCaching
public class ProductCacheConfig {
    @Bean("productCacheManager")
    RedisCacheManager manager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration cfg =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(120))
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "product:cache:v4:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", cfg))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

This targets Spring Data Redis versions supporting these DSL/constructors; wire imports, DTOs, Redis settings, and a **test-run namespace** injected from test config. Never copy static prefixes across parallel CI jobs. Typed serializers do not automatically read older schemas; A-write/B-read tests must assert serializer behavior.

### 5.2. Keep Authorization Outside the `@Cacheable` Method

~~~java
@Service
public class ProductReader {
    private final ProductCardCacheService cacheService;
    private final AuthorizationService auth;

    public ProductReader(ProductCardCacheService cacheService,
                         AuthorizationService auth) {
        this.cacheService = cacheService;
        this.auth = auth;
    }

    public ProductCard read(AuthenticatedUser user, long productId) {
        String tenant = auth.requireCanViewProduct(user, productId);
        return cacheService.cachedCard(tenant, productId);
    }
}

@Service
public class ProductCardCacheService {
    private final ProductRepository repository;

    public ProductCardCacheService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1")
    public ProductCard cachedCard(String trustedTenant, long productId) {
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

Imports/classes omitted for brevity. Callers must pass authorization **before** a cache HIT; Spring may skip the method body on HIT. Real keys must include all dimensions affecting representation (locale/currency/role or projection) and validate freshness per contract.

### 5.3. Never Instantiate the Service With `new` to Test Annotations

Wrong:

~~~java
ProductCardCacheService svc =
    new ProductCardCacheService(fakeRepository);
svc.cachedCard("t17", 42L);
svc.cachedCard("t17", 42L);
// Bypasses Spring caching proxy.
~~~

Right: invoke A/B HTTP endpoints or a Spring-managed proxy inside an integration test, asserting against the shared source counter. `@Cacheable` is inert metadata without an active proxy and `CacheManager`.

### 5.4. `@CacheEvict` Does Not Create an Atomic DB+Redis Transaction

A service may update DB then evict cache:

~~~java
@Transactional
public void changePrice(long productId, long price) {
    repository.updatePrice(productId, price);
    cache.evict(productKey(productId));
}
~~~

An `evict` inside the method body can execute **before DB commit**; even `@CacheEvict` on a `@Transactional` method depends on advisor ordering and timing that must be verified. Never treat DB+Redis as one atomic transaction. Depending on correctness contracts, use after-commit synchronization, transactional outboxes, revision/generation guards, and rollback tests.

### 5.5. Two Cache Tiers Do Not Synchronize Automatically

When A and B have Caffeine L1 and shared Redis L2:

~~~text
A L1 HIT -> skips Redis.
B L1 HIT -> skips Redis.
Redis DEL after DB commit -> does not auto-clear A/B L1.
Lost invalidation -> B can stay stale until TTL/coherence gate.
~~~

Always test through each JVM's API read path after invalidation rather than checking only that the Redis key vanished.

### 5.6. `CacheErrorHandler` Can Turn Redis Outages Into DB Floods

When a handler swallows `GET` errors so the method falls back to source, every JVM can fall back at once. Tests must assert:

- `CACHE_IO_ERROR` is distinct from `MISS` and decode failures.
- Source fallbacks have concurrency/rate/deadline limits.
- HTTP 500/Redis exceptions are never stored as valid `ProductCard`s.
- Redis `PUT` errors are handled/reported per policy.
- Post-commit `EVICT`/`CLEAR` errors are never silently swallowed if stale serving is forbidden.

### 5.7. `@Cacheable(sync=true)` Does Not Guarantee Distributed Single-Flight

`sync=true` depends on the cache provider. It can coordinate same-key loads within one JVM, yet **never assume a cross-JVM mutex**. `RedisCacheWriter` locking/non-locking options likewise do not automatically constitute a cluster-wide loader lock for every race; inspect your version and measure **actual global source calls** when A and B miss simultaneously.

### 5.8. Schema Migration Requires Interoperability Tests

If A runs reader/writer v3 and B runs v4:

~~~text
A writes namespace productCard:v3.
B reads namespace productCard:v4.
B starts cold and loads authoritative source.

Alternatively:
B explicitly supports v3 readers and validated migration.
~~~

Never fix tests to "pass" by deleting all v4 keys when v3 fails to decode them. Test keyspaces, serializers, rollback plans, bounded prewarming, and invalidation across all versions still serving traffic.

## 6. Orchestrating With Testcontainers or `ProcessBuilder`

### 6.1. Testcontainers With Two App Images

Java skeleton:

~~~java
class MultiProcessCacheIT {
    static final Network NETWORK = Network.newNetwork();

    static GenericContainer<?> redis() {
        return new GenericContainer<>(
                DockerImageName.parse("redis:7.4-alpine"))
            .withNetwork(NETWORK)
            .withNetworkAliases("cache-redis")
            .withExposedPorts(6379)
            .waitingFor(Wait.forListeningPort());
    }

    static GenericContainer<?> app(String instanceId) {
        return new GenericContainer<>(
                DockerImageName.parse("local/product-api:test"))
            .withNetwork(NETWORK)
            .withEnv("SPRING_PROFILES_ACTIVE", "integration-test")
            .withEnv("INSTANCE_ID", instanceId)
            .withEnv("SPRING_DATA_REDIS_HOST", "cache-redis")
            .withEnv("PRODUCT_SOURCE_URL",
                     "http://source-stub:8080")
            .withEnv("CACHE_TEST_NAMESPACE", "run-72")
            .withExposedPorts(8080)
            .waitingFor(Wait.forHttp("/actuator/health/readiness")
                            .forPort(8080).forStatusCode(200));
    }

    // On setup: start Redis and source-stub first.
    // Then start app("app-a") and app("app-b").
    // Test driver connects to app.getHost() and getMappedPort(8080).
    // On teardown: stop containers, then close NETWORK.
}
~~~

This is a **guidance skeleton** requiring JUnit lifecycle hooks, imports, a network-aliased `source-stub` container, real app images, and proper teardown. Only real containers/processes prove independent JVMs; two `ApplicationContext`s in one `@SpringBootTest` still share one OS process.

### 6.2. `ProcessBuilder` Running Two Separate JARs

~~~java
ProcessBuilder a = new ProcessBuilder(
    "java", "-jar", "product-api-test.jar",
    "--spring.profiles.active=integration-test",
    "--server.port=18081",
    "--instance.id=app-a");

ProcessBuilder b = new ProcessBuilder(
    "java", "-jar", "product-api-test.jar",
    "--spring.profiles.active=integration-test",
    "--server.port=18082",
    "--instance.id=app-b");

Process processA = a.start();
Process processB = b.start();

// Required:
// stdout/stderr redirection or draining,
// injected Redis/source configuration,
// health checks and timeouts,
// destroy()/destroyForcibly() in teardown.
~~~

Omitted full config and imports. In CI, allocate dynamic ports rather than hardcoding `18081`/`18082` to avoid port collisions. `ProcessBuilder` deadlocks if child output pipes fill without draining—always manage stdout/stderr.

### 6.3. Internal Network vs Host Mapped Ports

~~~text
Inside Docker network:
    app-a -> cache-redis:6379
    app-b -> source-stub:8080

On test host:
    appA.getHost():appA.getMappedPort(8080)
    appB.getHost():appB.getMappedPort(8080)
~~~

Never pass host mapped ports to clients inside containers that should use network aliases. Never expect `localhost:6379` inside `app-a` to reach the Redis container.

### 6.4. Await Readiness Instead of Guessing Sleeps

Sequence:

1. Start Redis; await `PING`.
2. Start source; await health and reset counters.
3. Start A and B; await readiness.
4. Assert distinct process/container identities.
5. Confirm both connect to the same Redis and source.
6. Warm a test sentinel via A and read it from B.
7. Run deadline-bounded tests and clean up in `finally`/teardown.

If any readiness check times out, fail with diagnostics rather than running tests against an unready JVM.

### 6.5. Shared Coordinator for Synchronization

Inside one JVM you can use `CountDownLatch`. Separate JVMs A and B cannot share Java objects. Use a network test coordinator:

~~~text
A reaches test hook "afterLoad" -> signals coordinator.
Driver awaits /gate/reached with timeout.
B commits new source revision and signals success.
Driver releases gate.
A proceeds to cache.put.
~~~

Expose test hooks exclusively under isolated test profiles/networks, never as debug endpoints where production traffic could stall transactions. Drive release ordering via explicit events rather than `Thread.sleep(50)`.

### 6.6. Observability Independent of the JVMs

Count source calls in `source-stub` or DB audit logs, never in A's `static AtomicInteger`. Tag supplementary metrics with a bounded `instanceId` to tell A/B/C apart; sampled traces help debugging yet are **never reliable request counters**.

### 6.7. Scoped Fault Injection

To simulate Redis timeouts, use a network fault proxy like Toxiproxy in a sandbox or disconnect the container's test network interface. To test JVM crashes, kill **only the `app-a` test process**. To test Redis failover, stand up a replica/Sentinel/Cluster topology; killing a standalone Redis node tests **outage** only, not HA failover.

### 6.8. Keep Diagnostics Bounded

Save redacted logs from both JVMs, build/version IDs, test random seeds, barrier checkpoints, source revisions, test Redis TTL/key counts, proxy fault settings, and assertion failure timestamps. Never store secrets/PII, never emit random test-run IDs as production metric labels, and clean up containers/child processes after both passes and failures.

## 7. TTL, Eviction, and HIT/MISS Paths Across Multiple JVMs

### 7.1. Redis TTL and Caffeine TTL Can Differ

Example:

~~~text
Redis L2 TTL: 120 seconds
Caffeine L1 expireAfterWrite: 15 seconds

T0 A populates Redis and local A.
T1 B reads Redis, populates local B.
T2 A L1 expires; B L1 may still be present.
T3 Redis entry expires; A/B may still hold L1 values depending on timing.
~~~

With separate local and Redis TTLs, "Redis key expired" does not mean every JVM immediately MISSes. Test **each tier** via the API read path plus Caffeine/Redis metrics or test hooks. For strict business freshness, validate value metadata like `sourceRevision` or `freshUntil` on serve.

### 7.2. TTL Tests Must Not Depend on Exact Milliseconds

Flaky:

~~~java
Thread.sleep(2000);
assertNull(redis.get(key)); // Very flaky under CI load.
~~~

Better:

~~~text
GIVEN Redis test key TTL ~2s.
ASSERT key exists and TTL > 0 right after put.
POLL up to max 5s deadline:
    key absent -> expiration PASS.
    deadline -> FAIL with observed TTL/metrics.
ASSERT next request hits source if L1 also expired
       or was bypassed in the test.
~~~

Include slack for Redis TTL resolution, scheduling, and network jitter. Distinguish `TTL -1` (no expiry) from `-2` (absent) when inspecting Redis TTLs. Never expect a virtual JVM clock to speed up Redis server TTL; they belong to separate systems.

### 7.3. Cache TTL Does Not Prove Source Freshness

~~~text
T0 ProductCard source rev10 cached with TTL=120s.
T1 DB commits rev11.
T2 Redis key still has 100s TTL left.
T3 B GET -> rev10 without invalidation/coherence policy.
~~~

Redis TTL bounds **age since cache write**; it knows nothing about DB updates. Tests must verify invalidation/versions or measure maximum stale lag against contract. Never assert "unexpired TTL permits rev10" for data requiring read-after-write.

### 7.4. Testing `expireAfterAccess` and `expireAfterWrite`

Caffeine supports:

- `expireAfterWrite`: measured from creation/replacement.
- `expireAfterAccess`: extends retention while reads keep hitting.
- `refreshAfterWrite`: **triggers refresh eligibility per provider semantics**, not immediate eviction or TTL.

Using `expireAfterAccess` for data with absolute freshness caps lets hot keys stay alive indefinitely with stale revisions unless refreshed/invalidated. Test two JVMs under continuous reads to verify max stale age, not just idle key expiry.

### 7.5. TTL Jitter and Synchronized Expiration

Batch-populated keys can expire simultaneously:

~~~text
10,000 keys inserted at T0
fixed TTL = 300s
T0+300s: miss burst -> Redis/DB/vendor spike
~~~

To test stampede/expiry-cliff mitigation:

1. Seed 1,000 keys with identical TTL under controlled read load.
2. Measure `MISS/s`, source QPS, and API p99 around expiry.
3. Enable TTL jitter or admission/refresh policy **without exceeding freshness bounds**.
4. Replay identical offered load and random seed; compare peak QPS/p99.
5. Track global duplicate loads and rejected fallbacks, not just aggregate hit rate.

TTL jitter never overrides correctness: if data may be stale at most 60 seconds, never stretch TTL past 60 seconds solely to trim source load.

### 7.6. Capacity Eviction Differs From TTL Expiration

Redis `maxmemory` evicts keys by policy, whereas TTL enforces lifetime. Redis counters `evicted_keys` and `expired_keys` measure different events. Memory-pressure tests must run on a **dedicated Redis test container** with allowed config—never alter `maxmemory` on shared/production Redis.

Never assert "key 42 must evict first" under approximate or sampled policies; instead verify memory caps, eviction counters, access behavior, source load budgets, and reload correctness.

### 7.7. Local Eviction Creates Divergence Across JVMs

JVM A with a larger working set may evict `Product42` while JVM B keeps it:

~~~text
A GET Product42:
    L1 MISS -> Redis L2 HIT.

B GET Product42:
    L1 HIT, zero Redis GET.

Redis key expires:
    A may load source;
    B may still serve L1 under its own TTL.
~~~

Checking Redis `PTTL` alone does not confirm App B stopped serving the value. Measure via API calls and per-tier cache outcomes.

### 7.8. Testing Cache Clear/Purge Alone Does Not Prove Consistency

`Redis DEL` clears Redis, not every Caffeine L1. If a test lets App A evict its own local cache and immediately re-reads A, it passes even while B stays stale. Always perform **cross-process post-invalidation reads** via at least one node that did not execute the write.

### 7.9. Permitted Stale Serving Needs Explicit Policy

Stale copies may be served via `stale-if-error` during source outages only when **authenticated, tenant-scoped, and within absolute stale bounds**. Never apply this to authorization, checkout prices, or revoked permissions unless contracted. Test healthy sources, source outages, and elapsed stale bounds—never use remaining Redis TTL as permission to serve stale.

## 8. Post-Commit Invalidation and Cross-Process Propagation

### 8.1. Test Both Write Path and Read Path Together

~~~mermaid
sequenceDiagram
    participant B as JVM B writer
    participant DB as Database
    participant R as Shared Redis
    participant A as JVM A reader
    B->>DB: BEGIN, UPDATE product rev11
    DB-->>B: COMMIT success
    B->>R: Invalidate or version advance
    R-->>B: ACK
    A->>R: Redis GET or version check
    R-->>A: MISS / rev11 required
    A->>DB: Load rev11 if required
~~~

This depicts the **ideal** path. In reality, A may HIT Caffeine L1 without calling Redis; B may crash between DB commit and Redis invalidation; or invalidation events may arrive late. Tests must specify commit/ACK boundaries and freshness conditions.

### 8.2. Testing After Successful Commit

~~~text
Given:
    A and B have cached Product42 rev10.
    DB source has rev10.

When:
    B PATCH Product42 -> DB commit rev11.
    Wait until chosen invalidation ACK/requiredRevision visible.

Then:
    Redis or version gate no longer accepts rev10.
    A GET and B GET respect configured freshness contract.
    Source call counts and resulting cache revisions are recorded.
~~~

If the contract allows 2 seconds of staleness, measure the **lag bound** rather than asserting on nanosecond zero. If strong read-after-commit is required, use a sufficiently strong read path/ACK rather than best-effort async events alone.

### 8.3. Testing DB Rollback

~~~text
A caches rev10.
B starts transaction intended to produce rev11.
B UPDATEs but transaction ROLLBACKs.
A/B read again.
Expected: no phantom rev11 served or persisted.
~~~

If `@CachePut` wrote rev11 before commit and DB rolled back, the cache holds nonexistent data. Intentionally inject exceptions/rollbacks and inspect Redis + HTTP responses. This bug can happen even when every Redis GET/SET succeeds.

### 8.4. Pre-Commit Eviction Can Reload Stale Data

~~~text
T0 B updates DB without committing rev11 yet.
T1 B invalidates Redis rev10.
T2 A GET Redis MISS.
T3 A reads committed source rev10.
T4 A SET Redis rev10.
T5 B commits rev11.
T6 Redis remains rev10 unless a later invalidate/guard runs.
~~~

Tests control barriers at T1/T4 and commit at T5 to reproduce this race. Mitigations typically include post-commit invalidation, outboxes, and **revision/generation guards**, chosen per business contract.

### 8.5. Post-Commit Events Can Be Delayed or Lost

A transactional outbox can do:

~~~text
DB transaction:
    UPDATE Product42 rev11
    INSERT outbox ProductChanged(rev11)
    COMMIT

Worker:
    read durable outbox event
    invalidate Redis/version watermark
    propagate L1 invalidation
    mark event processed when required steps durable
~~~

Outboxes prevent event loss between DB and queue, yet **do not eliminate delivery lag** or guarantee instant L1 clearing everywhere. Test delayed consumers, workers killed after Redis `DEL` before ACK, event replays, and offline Caffeine subscribers.

### 8.6. Pub/Sub Does Not Replay to Offline Nodes

Redis Pub/Sub delivers fire-and-forget messages without history replay for disconnected subscribers. Test scenario:

~~~text
A caches rev10 in Caffeine L1.
A disconnects from invalidation Pub/Sub.
B commits rev11 and publishes invalidation.
A reconnects.
A attempts GET Product42.
~~~

If A relies solely on Pub/Sub, it keeps hitting rev10. Tests must verify the chosen mitigation: clear/revalidate on reconnect, short safe L1 TTL, `requiredRevision` check, durable log/checkpointed broker, or fail closed on uncertainty.

### 8.7. Redis Streams Consumer Groups Do Not Broadcast to Every JVM by Default

Inside a consumer group, each message is assigned to one consumer member; **never assume every JVM in the group receives the invalidation**. If every JVM must clear L1, use a broadcast/fanout topology or coherence/version gates. Test with A/B/C to catch setups where only one node receives the event.

### 8.8. Replay, Out-of-Order, and Duplicate Events

~~~text
Source commits: rev10 -> rev11 -> rev12.
Consumer receives: event rev12, then rev11, then rev12 again.

Expected:
    cache must not regress from rev12 to rev11;
    processing duplicate rev12 idempotent;
    requiredRevision watermark monotonic.
~~~

Do not assert merely that the worker "processed three messages". Verify **API response revisions** across A/B after each step and Redis version state. If events only trigger `DEL`, out-of-order events do not automatically cause value regression; the main danger arises when consumers write snapshots or interleave with loaders. Distinguish implementations carefully.

### 8.9. Crash After Commit Before Invalidation

Fault injection:

~~~text
B COMMIT DB rev11.
B crashes before publishing invalidation.
A GET Product42.
Outbox/repair worker later resumes.
~~~

Without an outbox or periodic reconciliation, Redis/Caffeine can stay stale until TTL. Tests must measure the bound and recovery path—never treat "A returned rev10 once" as a pass if the contract forbids staleness.

### 8.10. Never Conflate Redis Invalidation With HTTP/CDN Invalidation

If HTTP `Cache-Control`/CDNs sit in front, Redis eviction **never clears** cached HTTP responses. Test tiers separately: backend DTO caches and shared HTTP caches have distinct keys, purges, and policies. For private/tenant data, never use shared CDN caches of personalized responses as an authorization substitute.

## 9. Cache Stampedes and Multi-JVM Loader Coordination

### 9.1. Two Burst Patterns to Test

**Single hot key:** 100 concurrent requests for `Product42`—50 to A, 50 to B—with both L1 and L2 cold. **Many keys:** 100 requests across 100 distinct `Product` IDs while the source allows only 20 concurrent calls.

Per-key single-flight handles the first case while still overloading the source in the second. Measure **global source calls, peak in-flight, rejected fallbacks, and p95/p99**, not just Redis hit rate.

### 9.2. Synchronizing Two JVMs Without Self-Deadlocking

~~~text
Driver starts 50 calls to A and 50 to B.
Every call signals "entered read path" at a test gateway.
Source stub blocks actual loaders, not all incoming requests.
Driver waits for at least one loader and concurrent arrivals.
Driver releases source gate and collects responses/counters.
~~~

Waiting for **100 source calls** before opening the gate deadlocks a working single-flight implementation that only sends 1 call. Separate the gateway arrival barrier from the source loader gate, and always add deadlines.

### 9.3. Distinguish Local From Distributed Single-Flight

~~~text
JVM A: 50 same-key calls -> local single-flight -> 1 loader.
JVM B: 50 same-key calls -> local single-flight -> 1 loader.

Total source calls = 2.
~~~

This is valid if the system only promises per-JVM single-flight. If **distributed coalescing** is required, assert total source requests across JVMs. `synchronized` and `@Cacheable(sync=true)` are not distributed locks by default.

### 9.4. Redis Leases Are One Option, Not Magic

~~~text
SET lock:Product42 ownerToken NX PX 3000
  acquired: source load, validate, guarded cache PUT
  not acquired: bounded wait, re-read cache, limited fallback
~~~

Use unique owner tokens and token-checked release:

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

A Redis TTL lease **cannot stop** a slow worker from writing after its lease expires. For sensitive writes, add generation/source-revision guards or source-enforced fencing tokens. Never use cache locks as idempotency for payments or side effects.

### 9.5. Mandatory Lease-Expiry Scenario

~~~text
A gets lock tokenA, loads rev10, then pauses.
A lease expires.
B gets lock tokenB, loads rev11.
A resumes and releases/puts.
~~~

Expectations: A must not delete B's lock; A must not put rev10 when `requiredRevision` is 11; cache and final responses preserve freshness. Because the lease expired, seeing **two source calls** is acceptable if the contract specifies bounded retries rather than at-most-once forever.

### 9.6. Crashes and Follower Timeouts

Cases to test:

- Leader succeeds → waiters re-read the valid result.
- Leader fails → controlled error or bounded retry.
- Leader crashes → lock expires, B takes over within timeout.
- Redis unavailable → no unbounded DB/vendor calls.
- Follower waits past deadline → never hangs forever.
- A/B read many keys together → global bulkhead prevents source overload.

Low source QPS paired with terrible HTTP p99 still fails goals. Measure `singleflight_wait_seconds` and retries alongside source QPS.

### 9.7. TTL Avalanches and Rolling Deploys

~~~text
V3 namespace warm.
V4 rollout changes namespace.
V4 starts with cold hot-set.
A/B/C generate high concurrent MISS rate.
~~~

Test cold start, warm steady state, and TTL expiry bursts separately. If prewarming, bound rate/concurrency; never populate 10,000 keys at once or raise TTL past freshness contracts. Watch Redis peak memory while both namespaces coexist.

### 9.8. Minimum Metrics

| Metric | Explanation |
| --- | --- |
| `source_calls_total` | Source calls from all JVMs |
| `source_max_inflight` | Peak concurrent calls |
| `cache_miss_total` per tier | Did L1/L2 actually MISS? |
| `loader_role=leader/waiter` | Is coordination working? |
| `lock_acquired/expired/rejected` | Lease behavior |
| `fallback_rejected_total` | Source overload protection |
| API p95/p99, 5xx | User impact and budgets |

Names are illustrative, not default auto-exported metrics. Never put raw cache keys or user IDs into production metric labels.

## 10. Stale-Fill Races: Old Loader Writes After Newer Writer

### 10.1. Races Cannot Be Proved by Random Sleeps

~~~mermaid
sequenceDiagram
    participant A as JVM A loader
    participant DB as Database
    participant B as JVM B writer
    participant C as Redis
    A->>C: GET Product42 -> MISS
    A->>DB: SELECT Product42 rev10
    DB-->>A: rev10
    Note over A: Pause before cache PUT
    B->>DB: UPDATE + COMMIT rev11
    B->>C: Invalidate and advance generation
    A->>C: PUT Product42 rev10
    Note over C: Stale fill without version guard
~~~

A randomized test repeated 1,000 times can still miss this ordering. Put a test gate **after A received rev10 and before PUT**, then have B commit rev11 before releasing A.

### 10.2. Multi-Process Barrier Protocol

~~~text
A:
  load Product42 rev10
  notify coordinator "A_LOADED_REV10"
  wait before Redis PUT

Driver:
  wait A_LOADED_REV10 with deadline

B:
  commit rev11
  apply requiredRevision/generation advance
  acknowledge chosen consistency point

Driver:
  release A

A:
  attempt guarded PUT
  return according to read freshness contract
~~~

Do not pause before A's `SELECT`, because if A queries **after** B commits, it reads rev11 and stops testing stale fill. Give the coordinator timeouts and ensure test endpoints never exist in production.

### 10.3. Generation and Revision Are Distinct Concepts

Example:

~~~text
product:{t17:42}:generation = 8
product:{t17:42}:minimumRevision = 11
product:{t17:42}:value = ProductCard rev11

A observed generation=7 before fetching rev10.
B committed rev11 and advanced generation to 8.
A PUT with observed 7 -> REJECT.
~~~

Checking generation and putting must be **atomic** in Redis when multiple JVMs write. In Redis Cluster, keys checked together inside Lua/multi-key ops must share a hash slot (e.g., `{t17:42}`); never group every product under one hash tag and create a single hot shard.

With DB read replicas, replicas can still return rev10 **right after rev11 commits**; minimum-revision checks remain mandatory rather than comparing wall-clocks.

### 10.4. Testing PUT Rejection Alone Does Not Prove Safe Responses

Loader A receiving rev10 may have its PUT rejected for stale generation yet still return rev10 in HTTP 200. When the contract forbids post-commit staleness, assert **the final response**, not just Redis content:

- Redis does not regress to rev10.
- HTTP A does not return rev10 beyond allowed stale bounds.
- Subsequent GETs on B/C observe sufficiently fresh revisions.
- A retries, revalidates, or fails within request deadline.
- Source call counts and retry budgets stay bounded.

### 10.5. Test Rollbacks and Commit Boundaries

Force:

~~~text
A loads rev10 and pauses.
B starts transaction, writes rev11, then ROLLBACKs.
A resumes.
Expected: no rev11 cache entry from the aborted transaction.
~~~

Premature cache PUT/EVICT can leak uncommitted DB data. Test DB rollbacks, post-commit writer crashes, delayed consumers, and stale-replica reload races.

### 10.6. Compare-and-Delete When a Corrupt Entry Is Concurrently Repaired

~~~text
A Redis GET -> corrupt bytes X.
B SET same key -> valid bytes Y.
A DEL key unconditionally -> destroys Y (wrong).
~~~

Redis Lua comparing raw bytes:

~~~lua
local current = redis.call('GET', KEYS[1])
if current and current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

`ARGV[1]` must be the exact raw binary bytes, not reserialized JSON. Test A reading X, B replacing with Y, A running compare-and-delete for X returning 0, and Y remaining intact. Note that a v3 reader unable to parse schema v4 **does not mean** v4 is corrupt and should be deleted.

### 10.7. CAS-Delete Does Not Replace Guarded PUT

If A safely deletes corrupt bytes X, reloads rev10 from a lagging replica, and runs unconditional `SET`, it can still overwrite B's rev11. Test the combined workflow:

~~~text
decode fail -> targeted CAS-delete
bounded source load
source revision validation
atomic generation guarded PUT
validate response freshness
~~~

Both mechanisms are required because they protect **two different operations**.

### 10.8. Mechanism Limitations Table

| Technique | Protects | Does not protect automatically |
| --- | --- | --- |
| Local mutex/single-flight | Duplicate loads inside JVM | Cross-JVM |
| Redis lease | Coordination during lease window | Stale workers post-expiry |
| Fencing/epoch check | Stale writers when source/cache checks | Atomic DB+Redis transaction |
| Source revision check | Stops caching revisions below floor | Caller authorization |
| After-commit invalidation | Prevents pre-commit eviction | Lost events and L1 coherence |
| Transactional outbox | Durable event publication intent | Instant cross-JVM propagation |
| CAS-delete exact bytes | Prevents deleting repaired copies | Subsequent stale refills |

Passing a Redis lock test alone does not guarantee overall cache consistency; combine correctness, liveness, and source-load checks.

## 11. Fault Injection: Redis Errors, Network Faults, and Process Crashes

### 11.1. Distinguish Cache Errors From Source Errors

| Failure | Key signal | Must not conclude |
| --- | --- | --- |
| Redis GET timeout | Cache IO error | Key MISS or corrupt |
| Redis SET timeout | Uncertain write result if timed out | PUT definitely failed |
| Redis OOM/`noeviction` | SET may be rejected | DB/source rolled back |
| Redis connection refused | Cache unavailable | Cached data was deleted |
| DB timeout | Source unavailable | Negative-cache `NOT_FOUND` |
| JSON decode failure | Bytes exist yet unreadable | Redis server broken |
| L1 stale | Local copy fails freshness/coherence | Shared Redis also stale |
| Broker/PubSub disconnect | Invalidation events may be lost | Redis key definitely expired |

A timed-out Redis `SET` may have executed on Redis while the response got lost. If downstream logic retries, use idempotency/version guards instead of assuming "timeout means the command never ran". Test both final state and retry behavior.

### 11.2. Cutting Redis Connectivity for A Only

~~~text
Given:
    A and B share healthy Redis, Product42 rev10 cached.

Fault:
    Cut A -> Redis network only.
    Keep B -> Redis healthy.

Actions:
    A GET Product42.
    B GET Product42.

Expected:
    A follows bounded bypass/fail policy.
    B still can HIT Redis.
    A source fallback does not flood DB.
    No unauthorized/stale value from A.
~~~

Use a network fault proxy or firewall rule on the **test network**—never touch production Redis. This tests an app–Redis partition, **distinct from a Redis server outage**. Upon reconnect, A must reconcile L1/invalidation/revision state properly.

### 11.3. Redis Server Down and Recovery

~~~text
T0: Redis responds, keys warm.
T1: Stop isolated Redis test node.
T2: Both A/B GET and handle cache errors per policy.
T3: Restart Redis test node (state may or may not persist).
T4: Retry with bounded reconnect/backoff.
T5: Cache HIT/MISS/source QPS stabilize.
~~~

If the Redis container runs without persistence, restarting loses data; with AOF/RDB, retention depends on durability settings. Do not predict exact surviving keys across restarts. Assert **read correctness and liveness**, then measure warming/source load.

### 11.4. Failover Differs From Restarting Single-Node Redis

Testing **Redis failover** requires a matching topology (replica + Sentinel or Redis Cluster) and matching client config. Stopping single-node Redis tests **outage only**, not HA.

Verify:

- Clients detect master changes/redirects and reconnect.
- GET/SET retry within deadlines without retry storms.
- Source revisions never regress below minimum after failover.
- Replicas may lag behind recent writes under async replication.
- Track `MOVED`/`ASK`, socket reconnects, and connection-pool metrics.
- Never claim zero data loss across Redis failover if replication contracts do not promise it.

### 11.5. Testing OOM and Eviction Policies in Isolated Redis

~~~text
Redis test maxmemory set low.
Policy A: noeviction -> some SETs fail with OOM.
Policy B: allkeys-lru or appropriate policy -> eviction occurs.
A and B generate cache writes under controlled load.
~~~

Expectations:

- Never report cache PUT success when Redis rejected the write.
- Still validate source data when endpoints allow uncached returns.
- Distinguish `evicted_keys` from `expired_keys`.
- Avoid infinite warmup/retry loops when Redis is nearly full.
- Keep backend source QPS and p99 within budgets.
- Memory caps must not cause uncontrolled process `OOMKilled`.

**Change `maxmemory` only on test-owned Redis containers**, never via `CONFIG SET` on shared Redis.

### 11.6. Killing JVM A While Holding a Lock or Loading Source

~~~text
A acquired distributed loader lease for Product42.
Source stub pauses A after load starts.
Driver forcibly kills process A.
B begins same-key read.
~~~

B must recover after the lease timeout/retry policy without using A's dead L1. The global source counter may record A's request even though A never responded. Tests should not demand exactly-once network calls when the protocol promises only bounded duplicate loads.

### 11.7. Killing a Consumer After Redis `DEL` Before Event ACK

~~~text
B commit rev11 + durable outbox event.
Consumer C executes Redis DEL.
C crashes before ACK.
Worker restarts, replays event.
~~~

Reprocessing an event twice must never regress the cache; `DEL` is typically idempotent on the same key, whereas refresh/`SET`/version logic is not automatically idempotent. Test Caffeine L1 subscriber behavior, event dedup, and monotonic `requiredRevision`.

### 11.8. Simultaneous Cache and Source Failures

Test matrix:

| Redis | Source | Hypothetical policy | Expectation |
| --- | --- | --- | --- |
| Healthy/HIT | Down | Cached data valid and fresh | May return HIT |
| Healthy/MISS | Down | No fallback | Controlled 503/5xx |
| Timeout | Healthy | Bounded bypass allowed | Return source data or fail on budget exhaustion |
| Timeout | Down | No validated stale | Fail closed; never fabricate DTO |
| Healthy/stale | Down | Stale-if-error allowed | Return only within absolute stale bound |
| Healthy/corrupt bytes | Down | Decode fails | Never serve corrupted value |
| Healthy/HIT | Auth revoked | Permissions need fresh check | Never honor cached `ALLOW` |
| Redis fails on PUT | Source healthy | Cache is performance copy | May return source DTO if policy permits |

Never use a blanket `catch(Exception) { return null; }` turning every error into a MISS, and never serve stale payment/permission state when forbidden.

### 11.9. Network Fault Tests Must Clean Up

Test scripts must restore blocked connections, restarted containers, and proxy rules inside `finally`. Otherwise subsequent tests fail from leftover faults, creating hard-to-debug flakiness. Timeouts must distinguish **unready test fixtures** from genuine application deadlocks.

### 11.10. Post-Recovery Correctness Matters More Than Errors Dropping to Zero

After an outage, assert:

- A/B GETs return right source revisions and tenants.
- Cache recovery does not spike source load past budget.
- Redis reconnection never resurrects revoked security decisions.
- Traces/metrics record `error → fallback → healthy` transitions.
- No orphaned non-expiring locks or unbounded pending repair queues.
- TTL, eviction, and invalidation return to contract.

## 12. Rolling Deploys, Multi-Tenancy, and Data Safety in Shared Caches

### 12.1. Two Releases Sharing Redis Is Normal Operations

~~~text
A: product-api v3, JSON ProductCard schema v3
B: product-api v4, JSON ProductCard schema v4
Both use one Redis server.
~~~

If both share **the same physical namespace** with incompatible serializers, B may fetch A's bytes and fail to decode, while A may treat schema v4 as corrupt and delete the new key. This is a **reader/writer compatibility** bug, not necessarily corrupted bytes.

### 12.2. Reader–Writer Matrix

| Reader | Writer v3 bytes | Writer v4 bytes | Expected per design |
| --- | --- | --- | --- |
| v3 | Valid | Possibly unsupported | Separate namespace; never delete v4 |
| v4 reading v4 only | Unsupported | Valid | Cold v4 namespace or migrate |
| v4 dual reader | Decode/migrate if valid | Valid | Validate schema and revision |
| v4 reader vs unknown v5 | N/A | Unknown future | Never auto-delete future keys |

Only an integration suite running **two different image versions** catches deployment skew; two v4 instances will miss it.

### 12.3. Versioned Namespaces and Cold-Start Cost

~~~text
shop:cache:v3:productCard::t17:42
shop:cache:v4:productCard::t17:42
~~~

Separating namespaces avoids codec collisions and eases rollbacks, yet multiplies memory during rolling deploys and causes a v4 MISS storm. Test:

- V3 continues reading v3 without deleting v4.
- V4 warms v4 within source budgets.
- DB commits/invalidations cover all active serving namespaces.
- Old prefixes have TTL/retention/cleanup plans.
- After rollback, responses stay accurate without silently decoding via incompatible codecs.

### 12.4. Shared Keys Missing Tenant Dimensions Leak Data

Two tenants share a Product ID:

~~~text
Tenant t17, Product42 -> price=129000 VND
Tenant t18, Product42 -> price=99000 VND

Incorrect key:
    product:42

Correctly scoped key:
    product:<trustedTenant>:42:<locale>:<currency>
~~~

Test:

~~~text
A GET Product42 as test tenant t17.
B GET Product42 as test tenant t18.
Assert B never receives price/name/security scope of t17.
Reverse order B then A.
Try same user switching tenants after membership check.
~~~

Never treat client-supplied `X-Tenant-Id` as trusted. Verify tenant membership and resource authorization before cache HIT. Tenant IDs in keys also never replace authorization checks upon revocation.

### 12.5. Cache Access Must Never Skip Authorization on HIT

~~~java
@Cacheable(cacheNames = "orderSummary", key = "#orderId")
public OrderDto getOrder(long orderId, Authentication caller) {
    authorization.requireCanRead(caller, orderId);
    return repository.load(orderId);
}
~~~

This pattern is risky: on a HIT, the `@Cacheable` method body may not execute, leaking another user's/tenant's order. Test APIs A/B on a warm cache with matching IDs and right after permission revocation. Fix by placing authentication/authorization **before the caching proxy** alongside scoped keys and invalidation per policy.

### 12.6. Invalidation on Tenant Transfer or Entitlement Revocation

~~~text
T0 A has permission to document42.
T1 A caches document summary in JVM A/Redis.
T2 Admin revokes permission.
T3 A reads through JVM B, then JVM A.
~~~

Under a no-stale-authorization contract, both responses must fail closed/deny after the revocation commit point. Test lost events, offline L1s, and stale fills. Never treat Redis `DEL` on one key as proof that permissions updated in every JVM.

### 12.7. Keep PII and Tokens Out of Test Logs and Keys

For test identities:

- Use synthetic user/tenant IDs, never production PII.
- Never log bearer tokens, session cookies, or raw Redis values/keys holding secrets.
- Never emit user IDs or millions of random keys as metric labels.
- Use short-lived opaque test correlation IDs.
- Verify test Redis ACLs/credentials are not exposed publicly.
- Never use shared HTTP CDN caches for personalized responses when testing tenant-scoped Redis caches.

### 12.8. Separate Negative Caches From Authorization Failures

An unauthorized user may receive `404` to avoid leaking resource existence. Never cache a global `NOT_FOUND` under `product:42` for all callers. Test sequences:

~~~text
B unauthorized -> receives 404 (private decision).
A authorized -> must still receive 200 own data.
A authorized warm -> B unauthorized must not receive A's data.
~~~

When per-tenant/permission negative caching is permitted, give it dedicated keys, freshness, and permission revisions; never treat timeouts/403/5xx as authoritative absence.

### 12.9. Redis Cluster and Multi-Key Atomicity Across JVMs

With Redis Cluster, Lua/multi-key operations face hash-slot constraints. Test:

- Generation and value keys share hash tags where atomic scripts require it.
- Slot migrations/redirects never make clients retry stale PUTs.
- Batch `MGET`/`MSET` obey client/topology rules.
- Post-timeout retries never invert revision ordering.
- Never assume `MULTI/EXEC` forms an end-to-end transaction across DB and Redis.

Cluster tests require heavier infrastructure than standalone containers, so run them in a dedicated suite whenever production uses Redis Cluster.

### 12.10. Redis Pub/Sub vs Durable Event Logs Have Different Contracts

With Pub/Sub, offline nodes have no replay history. With Redis Streams, **consumer groups load-balance messages across members** rather than broadcasting each event to every JVM's local cache. Tests must mirror the real fanout architecture instead of testing "A received the event" and assuming B did too.

### 12.11. Rolling Deploy Tests Must Include Rollback

~~~text
Start all v3.
Roll B to v4, A remains v3.
Update Product42 to rev11.
Verify both readers obey contract.
Roll A to v4.
Roll B back to v3.
Verify no decode-purge loop, stale leak, or uncontrolled source load.
~~~

Rollback steps test compatibility rather than endorsing unplanned production downgrades. Measure memory/evictions while both namespaces coexist and decode error rates per app version.

### 12.12. Do Not Test Only on a Single Network Bridge

Multi-AZ deployments have different Redis/DB RTT than a local Docker bridge. Same-host CI validates protocol, concurrency, and locks, **not production cross-AZ latency**. After correctness passes, run latency/fault/load tests on production-like network topologies and measure p95/p99—never assume 1 ms local Redis GET reflects production.

## 13. Measuring Performance and Correctness Cluster-Wide

### 13.1. A Cache Test Needs at Least Three Metric Groups

| Group | Metric or invariant | Question |
| --- | --- | --- |
| API | p50/p95/p99, throughput, 5xx, timeouts | Are real requests fast and stable? |
| Cache | Usable HIT/MISS/ERROR, stale/invalid outcomes | Are cached entries actually usable? |
| Cache tiers | Caffeine L1, Redis L2 HITs/latency/evictions | Which tier helps or breaks? |
| Source | Global calls, duplicate loads/key | Did DB/vendor calls drop? |
| Source capacity | Peak in-flight, pool wait, 429, retries | Did load exceed source budget? |
| JVM | Heap, allocations, GC pauses | Does L1 strain RAM/CPU? |
| Redis | Used memory, RSS, expired/evicted keys | Does shared cache fit capacity? |
| Consistency | Revision mismatches, stale violations | Does freshness hold? |
| Security | Cross-tenant/scope violations | Any data leakage? |
| Invalidation | Commit-to-invalidation lag, missed events | Is coherence within bounds? |
| Recovery | Reconnect/reload time, queue backlog | Does it recover cleanly after faults? |

Exact metric names depend on libraries and registries. **Sampled traces must never serve as official source-call counters.** Use independent counters/histograms alongside traces to inspect anomalies.

### 13.2. Raw Redis HITs Differ From Usable HITs

~~~text
usable_hit_rate
  = validated_authorized_fresh_cache_hits_served
    / logical_cache_lookup_attempts

raw_redis_hit_rate
  = Redis GETs returning bytes
    / Redis GET attempts

source_requests_avoided
  = baseline_actual_source_calls - cached_actual_source_calls
~~~

A Redis `GET` returning bytes with a bad schema, wrong tenant, or stale revision **is not a usable HIT**. Never blindly sum L1+L2 denominators into one "system hit rate" when a single request touches two tiers.

### 13.3. Example Source-Call Reduction Calculation

Assume 10,000 read requests in a fixed test:

~~~text
Without cache:
    actual source calls = 10,000

Shared Redis, three JVMs:
    usable cache hits = 9,200
    actual source calls = 950
    (includes retries, refreshes, duplicate loads, prewarm)

Source calls avoided = 10,000 - 950 = 9,050
Observed call reduction = 90.5%
~~~

This is an **illustrative calculation**, not a benchmark. Cache HIT/MISS counters cannot replace actual outbound call counts when retries/refreshes run. For metered external vendors, count billable calls per contract—including conditional `304`s if billed.

### 13.4. Cluster Percentiles Are Not the Average of Per-Node Percentiles

~~~text
A p99 = 200ms (100 requests)
B p99 = 50ms (100,000 requests)

(200+50)/2 = 125ms != cluster p99
~~~

Compute cluster-wide p99 from combined histograms/observations across identical routes/statuses/windows—never average per-JVM p99s or add Redis p99 + DB p99. A handful of slow MISSes can dominate p99 even at high hit ratios.

### 13.5. Separate Workload Windows

Measure separately:

1. Cold start after deploy or key-version switch.
2. Warm steady state.
3. TTL expiry bursts.
4. Invalidation/write bursts.
5. Redis timeouts/failovers.
6. Source 429/retries and DB pool saturation.
7. Rolling schema migrations.
8. Restarts/recovery/re-warming.

Never average latency across all phases to claim universal improvement.

### 13.6. Offered Load Differs From Completed Throughput

Under overload, closed-loop load generators throttle their request rate waiting for responses, hiding queuing delays. Record **offered requests/s**, completed/s, queued/rejected, timeouts, and latency distributions. A source capped at 20 in-flight with a 10,000-item backlog still breaches API SLOs.

### 13.7. Traffic Distribution Drives Cache Outcomes

Test single hot keys, 100 hot keys, 10,000 skewed keys, cold keys, write-heavy mixes, and large-p99 payloads. Fix random seeds and hold source RTT, JVM count, TTL, DB capacity, and auth context constant across comparisons. A suite hitting only `Product42` achieves 99% HITs yet fails to predict long-tail behavior.

### 13.8. L1 Memory Scales by JVM Count

If each JVM retains 100 MiB of live payload, 20 JVMs hold ~2 GiB of payload before object/metadata overhead. Redis carries extra key metadata, fragmentation, replica buffers, and snapshots. Measure per-node Caffeine `estimatedSize`/GC, Redis memory/evictions, and payload size distributions rather than `entryCount × avgBytes`.

### 13.9. High HIT With Wrong Data Still Fails

~~~text
Redis GET p99: 4ms
Usable HIT: 97%
Source QPS: low
Stale-read violations: >0
Cross-tenant violations: >0
~~~

This is a **correctness/security FAIL** despite attractive performance metrics. Enforce product invariants first; never let cache hit ratios mask staleness or data leaks.

### 13.10. Table for Recording Real Measurements

| Metric | No cache | Local Caffeine | Shared Redis | L1+L2 with coherence |
| --- | --- | --- | --- | --- |
| API p95/p99 | Measure | Measure | Measure | Measure |
| Source calls/s | Measure | Measure | Measure | Measure |
| Duplicate source loads/key | Measure | Measure | Measure | Measure |
| Usable cache HIT | N/A | Measure | Measure | Measure |
| Redis RTT | N/A | N/A | Measure | Measure |
| JVM heap/GC | Measure | Measure | Measure | Measure |
| Redis memory/evictions | N/A | N/A | Measure | Measure |
| Invalidation lag | N/A | If applicable | Measure | Measure |
| Fallback errors | Measure | Measure | Measure | Measure |
| Stale/scope violations | Measure | Measure | Measure | Measure |

Never fabricate unmeasured benchmark numbers. Correctness suites should use fixed traffic fixtures and stable data; performance load tests need baselines, uncertainty bounds, and failure metrics.

## 14. CI and Deterministic Testing: Avoiding Flaky Suites

### 14.1. Deterministic Means Race Ordering Is Verified

~~~text
A reached after-load-before-put.
B committed revision 11.
B completed chosen invalidation/version step.
Driver released A.
A PUT was rejected.
Final API response satisfied freshness contract.
~~~

Calling `Thread.sleep(100)` and updating the DB does not guarantee ordering; varying CI CPU loads make it pass/fail randomly. Build test gates/barriers with **timeouts and acknowledgments**, confirming order via event logs/coordinators.

### 14.2. Barriers Require Deadlines and Diagnostics

Logical flow:

~~~text
waitUntil("A_LOADED_REV10", deadline=5s)
waitUntil("B_COMMITTED_REV11", deadline=5s)
release("A_BEFORE_PUT")
awaitResponses(deadline=10s)
~~~

Thresholds are illustrative. On timeout, dump the awaited barrier, A/B health, source counter, Redis state, and redacted logs; always release/clean up so JVMs never hang after failure.

### 14.3. Fake JVM Clocks Do Not Drive Redis TTL

Clock injection excels in Java unit tests of TTL/freshness policies. Redis uses its own server clock and ignores JVM `Clock.fixed`. Redis TTL integration tests must use short real TTLs with slack-bounded polling rather than asserting 1 ms precision.

### 14.4. Isolate State Between Tests

Every test needs:

- Reset source fixtures, revisions, and global counters.
- A fresh Redis test namespace or verified targeted cleanup.
- Caffeine L1 reset **on all JVMs** whenever tests require a cold start.
- Pending invalidation events/repair jobs drained per policy.
- Test gates/coordinators reset to initial state.
- Network proxy/fault injection restored.
- Container startup/health verified.

If Test A warmed `Product42`, Test B can falsely pass on the leftover cache. Per-run prefixes and DB isolation prevent false positives and collisions in parallel CI.

### 14.5. Container Reuse Has Tradeoffs

Reusing Testcontainers cuts startup overhead, yet leftover Redis/stub state couples tests. If reusing, require unique namespaces/run IDs, strict cleanup/resets, and never kill Redis mid-run while another suite uses it. For chaos/failover tests, isolated containers are far easier to reason about.

### 14.6. Layer CI Suites to Preserve Critical Correctness Checks

| Suite | Contents | Suggested cadence |
| --- | --- | --- |
| Unit | Key canonicalization, TTL/freshness, codecs, generation logic | Every commit |
| Single-process Spring | Cache proxy, Redis serializer, `CacheErrorHandler` | Every commit |
| Two-process smoke | A populates / B HITs, tenant isolation | Every PR |
| Deterministic concurrency | Stale fill, CAS-delete, lock owner races | PR or nightly per budget |
| Redis Cluster/broker | Failover, slot constraints, lost/reordered events | Nightly or dedicated |
| Load/chaos | p99, memory, source overload, cross-AZ RTT | Staging on major changes |

Cadence is advisory, not rigid. High-impact security or stale-fill regressions should run often enough in CI to catch bugs early.

### 14.7. Never Hide Flaky Tests Behind Whole-Suite Retries

"Passing on rerun" often hides dirty caches, arbitrary sleeps, bad readiness checks, port clashes, unreset source counters, local locks, or container restarts. Reruns help gather evidence, yet **never treat a green rerun as proof the root cause is gone**.

Checklist:

1. Are there genuinely two independent JVM/process identities?
2. Do both share the exact intended Redis and source endpoints?
3. Did barriers hit checkpoints in the right order?
4. Do TTL tests use bounded polling?
5. Was Caffeine reset on both A and B?
6. Are the test fixture's source counter and revision isolated to this run?
7. Were fault proxy rules cleaned up?
8. Are production-like advisor and serializer configs active?
9. Do assertions check API response freshness and tenant?
10. Did CI overload/scheduling exceed reasonable test deadlines?

### 14.8. Test Logs Aid Debugging Without Leaking Data

On failures, keep redacted A/B app logs, image tags, versions, barrier timelines, test source request IDs, sandbox Redis key/TTL diagnostics, fault settings, and authorized trace IDs. Never archive passwords, bearer tokens, PII, or raw customer DTOs in test artifacts. Never send random run IDs as production metric labels.

### 14.9. Invalidation Tests Must Check B's API, Not Just Redis Keys

Wrong scope:

~~~text
A evicts Redis key.
Test asserts Redis GET -> nil.
PASS (yet B's Caffeine L1 can still hold rev10).
~~~

Proper tests call **JVM B** and assert revision, authorization, and stale bounds per contract. Even a right source-call count does not prove HTTP freshness if a loader still serves an in-memory rev10 object.

### 14.10. What Single-Host CI Cannot Prove

Two containers on one Docker host are **two real processes**, sufficient for Redis wire behavior, process-local vs distributed locks, and races. They still cannot replicate multi-AZ RTT, region failovers, real vendor quotas, Kubernetes `preStop`/rescheduling, or production data skew. Run latency/fault/load tests in staging topologies for those goals rather than treating local p99 as production p99.

## 15. Runbook: Why Did the Shared-Cache Test Pass on A Yet Fail on B?

### 15.1. Step Zero: Verify Processes Are Truly Separate

~~~mermaid
flowchart TD
    FAIL["A/B shared-cache test FAIL"] --> P{"Are A/B independent processes?"}
    P -- No --> FIXP["Fix harness/process isolation"]
    P -- Yes --> R{"Do A/B share Redis endpoint/namespace?"}
    R -- No --> FIXR["Fix DNS, prefix, profile, serializer"]
    R -- Yes --> H{"What was B's cache lookup?"}
    H -- ERROR --> E["Redis IO, decode, ACL, client version"]
    H -- MISS --> M["TTL, eviction, key mismatch, L1 isolation"]
    H -- HIT --> V{"Accepted with right revision/scope?"}
    V -- No --> C["Freshness, tenant, invalidation, stale-fill"]
    V -- Yes --> S["Check source calls, p99, duplicate loads"]
~~~

First confirm **two independent JVMs/containers** pointing to the exact same Redis and source endpoints. Do not waste time tweaking TTL if App B is actually hitting a different Redis.

### 15.2. Symptoms and Diagnostic Hypotheses

| Symptom | Hypothesis | Evidence to inspect |
| --- | --- | --- |
| A warms, B still hits DB | Prefix/key/serializer mismatch, TTL too short | Redis physical key, A/B configs |
| B Redis GETs bytes yet API 500s | Deserialization schema mismatch | Codec versions and error types |
| A/B same key yet different data | Stale L1 or tenant key collision | API revision/scope and L1 state |
| Source calls=1 even with cache off | Counter only on A or stub caches internally | Global source audit / negative control |
| Spring `@Cacheable` not running | Self-invocation / proxy inactive | Spring-managed call path |
| Both JVMs hit DB on one key | Local lock, no distributed coalescing | Source request timeline / lease metrics |
| Lock deleted after new owner acquired | Unlock skips token comparison | Lua compare-owner test |
| rev10 appears after rev11 | Stale fill or replica lag | Barrier timeline, generation, revisions |
| Redis key `DEL`ed yet B returns rev10 | Caffeine L1 missed invalidation | L1 local cache, event lag/reconnect |
| B fails only after v4 deploy | Schema/key prefix incompatibility | Reader/writer matrix |
| Redis outage exhausts DB pool | Unbounded fallback/retries | Source QPS, bulkhead, pool pending |
| Test fails only in CI | Sleep/readiness/state leak/port clash | Coordinator/container logs |
| High HIT yet wrong tenant | Key lacks scope or auth after HIT | Two-tenant test responses |
| Redis failover test fails recovery | Topology not HA or bad client config | Replica/Sentinel/Cluster setup |
| Heap/GC climbs when L1 warms | Local cache capacity/payload size | JVM heap, Caffeine size/evictions |

### 15.3. Step 1 — Compare Deployments and Configs

Record: A/B image/JAR builds, JVM IDs, Spring profiles, Redis host/port/DB, Redis Cluster/Sentinel configs, key prefixes, cache names, serializer/codec schema versions, Caffeine TTL/size, and source endpoints.

Never log raw Redis credentials. In Redis Cluster, DB selection and slot rules differ from single-node Redis; do not carry an incompatible test config into Cluster tests expecting identical behavior.

### 15.4. Step 2 — Inspect Global Source Counter and Real Cache Path

One A `GET` after clearing:

~~~text
Source counter 0 -> 1
Redis key absent -> created
B L1 cold -> Redis GET HIT
Source counter remains 1
~~~

If B pushes the counter to 2, inspect B's Redis lookup outcome, TTL, key canonicalization, and serializer. If B returns right data while the counter rises, cache sharing is failing its efficiency goal. If counter stays 1 yet B returns the wrong tenant/revision, that is a **correctness failure**.

### 15.5. Step 3 — Reproduce Races With Barriers

When suspecting stale fill, pause A after source load / before cache put, let B commit rev11 / advance generation, then release A. Log Redis value revision, put accept/reject, and final response. Never substitute random bursts when exact causality is required.

When suspecting lock-owner races, expire A's lease and let B acquire. A's cleanup must not erase B's token; source updates/revision guards must stop stale puts after lease loss.

### 15.6. Step 4 — Separate Event Delivery Failures From Listener Bugs

Redis `DEL` finished yet B's L1 stays stale can result from:

- Invalidation event never published.
- Pub/Sub subscriber B offline with no replay.
- Listener received event and threw an error.
- Listener evicted the wrong key/canonicalization.
- Consumer group failed to broadcast to B.
- A and B use different cache region namespaces.
- B reloaded rev10 from a lagging DB replica after invalidation.

Check event transport metrics, consumer checkpoints, reconnects, source revisions, and B's API. **Seeing "published" in producer logs never proves B applied the event.**

### 15.7. Step 5 — Separate Infrastructure Outages From Correctness Bugs

Redis `GET` timeout is cache availability; returning another tenant's bytes is security; DB rev10 after rev11 commit is source consistency; repeated Redis `GET`s past TTL can be key churn/eviction. Each requires a different fix.

Never raise TTL blindly to reduce MISSes when business stale bounds are violated; never wipe all of Redis to fix a v3/v4 incompatibility while old writers still run. Never run `FLUSHALL` on shared/production Redis to "clean tests".

### 15.8. Step 6 — Verify Rollback and Recovery

After fixing:

1. Re-run the failing deterministic scenario on the exact same fixture.
2. Run the cache-disabled/local-only negative control to ensure the test still catches failures.
3. Run reversed A/B request orders.
4. Run same-key and many-key stampedes.
5. Run Redis outage + bounded source fallbacks.
6. Run revocation/tenant isolation and stale-fill guards.
7. Check API p95/p99, source QPS, and Redis memory post-warmup.
8. Verify fault-proxy cleanup and test stability across multiple CI runs.

### 15.9. Postmortems Must Separate Architecture From Test Harness

Structured report:

~~~text
Scenario:
  Two Spring Boot JVMs sharing Redis, source Product42.

Expected:
  A warm; B HIT; no additional source request;
  rev11 after invalidation; no stale-fill.

Observed:
  B loaded source again; or B returned rev10 after commit.

Root cause:
  e.g. B had distinct cache prefix;
  or Pub/Sub event missed while B offline.

Reproduction:
  Process identities, barrier order, Redis/source fixtures.

Impact:
  Correctness, freshness, source QPS, p99, tenant exposure.

Mitigation:
  Correct prefix/codec, reconnect revalidation, guarded put.

Verification:
  Re-run A/B multi-process test, source counter,
  response revisions and fault regression.
~~~

A harness bug like a wrong Docker alias does not mean Redis cannot share caches; conversely, two contexts inside one JVM do not prove distributed safety. State the exact evidence class in reports.

### 15.10. Criteria to Close Investigation

Never close an issue merely because requests return 200 or p99 looks good. Confirm:

- Both JVMs share Redis/source as designed.
- Tenant/revision/authorization correctness meets contract.
- Source calls and duplicate loads stay within budget.
- TTL/eviction/invalidation/reconnects keep staleness within bounds.
- Worker crashes and lease expiries never resurrect stale cache entries.
- Zero flaky dependencies or state leaks across CI runs.
- Neither test nor production resources are impacted by fault injection.

**Fix the test harness before blaming the architecture; fix the architecture before declaring performance good.**

## 16. Comprehensive Lab: Testing Two JVMs Sharing Redis

### 16.1. Context

A Spring Boot product catalog service exposes:

~~~text
ProductCard:
  tenantId, productId, locale, currency,
  displayPriceMinorUnits, sourceRevision

GET   /products/{id}/card?locale=vi-VN&currency=VND
PATCH /products/{id}/price
GET   /products/{id}/availability
~~~

Two JVMs A and B run optional Caffeine L1 and shared Redis L2. PostgreSQL (or a shared source stub) is the source of truth. A writer commits mutations via a transactional outbox; JVMs consume invalidation events or enforce source revision gates.

~~~mermaid
flowchart TD
    DRIVER["Integration test driver"] --> A["JVM A / app-a"]
    DRIVER --> B["JVM B / app-b"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    A --> R[("Shared Redis L2")]
    B --> R
    A --> S[("Source DB / test stub")]
    B --> S
    DRIVER --> G["Barrier/fault coordinator"]
    A --> G
    B --> G
    S --> OUTBOX["Durable outbox event"]
    OUTBOX --> W["Invalidation worker"]
    W --> R
~~~

Source revision starts at 10, then writer B updates to 11 and 12. Tenants `t17` and `t18` share Product ID 42 with different prices. **Checkout prices must be validated against the source**, never finalized from stale display caches.

### 16.2. Task 1 — Prepare Process Isolation

1. Launch an isolated Redis test container, shared source, and test driver.
2. Start A and B as **two separate JVMs/processes**, verifying instance IDs.
3. Configure matching Redis network alias and cache namespace/run ID.
4. Enable `RedisCacheManager` and optional Caffeine on each JVM.
5. Specify TTL, value serializer/schema, and key canonicalization.
6. Ensure test profiles expose coordinators/gates exclusively inside the isolated network.
7. Implement readiness checks and container/process cleanup on test failure.
8. Prove A writes a sentinel through Redis and B reads it back.

### 16.3. Task 2 — Basic Cross-Process Cache HIT

~~~text
Test 1:
  source Product42 rev10.
  A GET -> source count=1.
  B GET -> source count remains 1.
  both return right tenant/locale/currency/revision.

Test 2:
  disable Redis cache, keep separate local caches.
  A GET -> count=1.
  B GET -> count=2.
  This negative control proves the test catches missing sharing.

Test 3:
  B L1 warm.
  A updates shared Redis.
  B must obey L1 freshness/invalidation contract.
~~~

Assert more than HTTP 200: compare **payload, version, and source calls**.

### 16.4. Task 3 — TTL, Eviction, and Freshness

1. Configure short test Redis TTL and use bounded polling to expiry.
2. Assert valid positive Redis `PTTL` followed by expiration, without testing exact milliseconds.
3. Distinguish whether B's Caffeine L1 still holds the entry or expired.
4. Configure low Redis test memory pressure; measure `evicted_keys` and source QPS.
5. Compare fixed TTL vs TTL jitter if used.
6. Update source to rev11 while Redis key still has TTL; verify invalidation/freshness policy.
7. For public data permitting staleness, measure maximum stale age.
8. For authorization/checkout, fail closed or verify authoritatively per contract.

### 16.5. Task 4 — Stampedes and Distributed Coalescing

~~~text
Case A: 100 requests for same Product42, split across A/B.
Expected:
    source loads bounded per contract;
    no duplicate load storm;
    latency/waiters within budget.

Case B: 100 requests for 100 distinct Product IDs.
Expected:
    source concurrency <= configured global source budget;
    retries/backoff bounded; no unbounded queue.

Case C: A acquires lock, then crashes.
Expected:
    B eventually recovers after lease timeout;
    stale worker cannot erase B's new lock.
~~~

If the system lacks distributed single-flight, explicitly document local coalescing limits rather than claiming one source call across all failure modes.

### 16.6. Task 5 — Invalidation, Lost Events, and Stale Fill

1. Warm rev10 of Product42 on both A and B.
2. B commits DB rev11; record commit time and invalidation ACK.
3. Read back on A and B against the consistency/freshness contract.
4. Disconnect A's invalidation subscriber, commit rev12, then reconnect A.
5. Verify A stops serving rev10/rev11 within bounds; check reconciliation/clear-on-reconnect.
6. Deliver events rev12, then rev11, then rev12; assert zero data regression.
7. Pause Loader A after loading rev10, commit rev11 from B, release A; guarded PUT must reject.
8. When guarded PUT rejects, HTTP A must not return rev10 if staleness is forbidden.
9. Pause A before corrupt-cache `DEL`, let B repair the value, and assert compare-and-delete does not remove B's copy.
10. Test DB rollback leaves no uncommitted cache state.

### 16.7. Task 6 — Redis/Network/Source Faults

- Block Redis connectivity for A only; B must keep reading Redis normally.
- Stop the Redis test node; verify fallback and reconnection.
- Simulate Redis `SET` OOM/timeouts and inspect outcomes.
- Kill A while holding a lease/loader; verify B recovers.
- Fail source DB after a Redis MISS; never return a fabricated DTO.
- Simulate vendor `429 Retry-After` if using external APIs; verify rate/retry budgets.
- If production uses Redis Sentinel/Cluster, test failover/slot migration separately.
- Clean up all fault rules and never touch production/shared Redis.

### 16.8. Task 7 — Tenant Isolation and Rolling Deploys

~~~text
A as tenant t17 -> Product42 price=129000.
B as tenant t18 -> Product42 price=99000.
Reverse order after caches warm.
No cross-tenant value on any cache HIT path.

Run v3 and v4 apps concurrently.
Test serializer compatibility or versioned namespaces.
Check invalidation while both versions serve traffic.
Roll back one app; no codec purge loop.
~~~

Verify authorization **before cache HIT**; adding tenant ID to the key alone does not enforce security. Keep raw PII/tokens out of keys, metrics, and CI logs.

### 16.9. Task 8 — Measurements and Acceptance Criteria

| Check | Required evidence |
| --- | --- |
| Two independent JVMs | Process/container identities and logs |
| Shared Redis | A warms, B HITs, accurate global source count |
| Namespace/key | Canonical tenant/locale/currency and prefix |
| Cache HIT/MISS | Usable outcomes, distinct from raw Redis HIT |
| TTL & eviction | Redis expiration vs memory eviction |
| Coalescing | Duplicate source loads/key, leader/waiter metrics |
| Source protection | Max in-flight, rejected fallbacks, p95/p99 |
| Invalidation | Response revisions and post-commit lag |
| Event loss | Reconnect/reconciliation within stale bounds |
| Stale fill | Guard rejects old loader AND final HTTP response valid |
| Redis faults | Graceful failure/reconnect within deadline |
| Crash/restart | No stuck leases; proper cache recovery |
| Tenant isolation | A/B never receive another tenant's data |
| Rolling deploy | V3/v4 reader–writer compatibility |
| Performance | Baseline vs cached source calls, API p99 |
| Memory | Redis/Caffeine footprints and GC |

Never fabricate metrics. Use fixtures sharing one source, identical traffic mixes across variants, and record failed requests, timeouts, and correctness violations.

### 16.10. Self-Assessment Questions

- Why do two threads sharing a `CacheManager` fail to prove shared Redis across two JVMs?
- How do you verify A and B are **independent OS processes**?
- Why can `localhost` inside a container point to the wrong Redis?
- Can a source-call counter in A's `static AtomicInteger` measure requests from B?
- Why include a "shared cache disabled" negative control?
- Which states separate a raw Redis HIT from a usable HIT?
- Does `@Cacheable(sync=true)` create a distributed lock by default?
- How does Spring self-invocation affect `@Cacheable` tests?
- Do Redis TTL and Caffeine `expireAfterWrite` share the same clock?
- When Redis `DEL` succeeds, does B's Caffeine clear automatically?
- When does TTL expire without source changes vs source changing before TTL?
- Why cannot `Cache-Control`/CDN freshness be inferred from Redis invalidation?
- How does `maxmemory` eviction differ from TTL expiration?
- Does per-key single-flight bound 100 distinct keys?
- What is the risk if A's Redis lease expires and A keeps running?
- Why must unlocks compare owner tokens?
- How do fencing tokens/source revisions differ from local mutexes?
- When can a post-lease duplicate source call still satisfy the contract?
- Why can waiting for 100 source loaders deadlock against working single-flight?
- Why must race tests pause after source `SELECT` and before cache `PUT`?
- Does a rejected guarded PUT prove the final HTTP response is not stale?
- What must happen when a DB read replica returns an old revision after commit?
- Why avoid evicting Redis before DB commit without a guard?
- What does a transactional outbox solve and what does it leave unsolved?
- Does Redis Pub/Sub replay events to offline subscribers?
- Do Redis Streams consumer groups broadcast events to every JVM automatically?
- When event rev12 arrives before rev11, what outcome must stay monotonic?
- Does a Redis `SET` timeout prove the command definitely failed to execute?
- Is restarting single-node Redis a valid failover test?
- How do you test memory eviction without harming production Redis?
- Why must a v3 reader encountering unknown schema v4 avoid deleting v4 keys?
- Does a tenant ID in a cache key replace resource authorization?
- Why are cluster percentiles not the average of per-JVM p99s?
- Why must sampled traces never act as source-call counters?
- Does a virtual JVM clock advance Redis server TTL?
- When a test flakes, what should you inspect before adding retries or sleeps?
- Which acceptance criteria show a system cuts source load while protecting correctness?

**Conclusion:** In the **Testing** chapter, verifying a **shared cache across multiple processes** requires at least two independent Spring Boot JVMs, a shared Redis/source, and a test driver measuring **system-wide** outcomes. A-warms/B-HITs is just step one; critical cases also span multi-tier TTL/eviction, post-commit invalidation, delayed/lost/reordered events, stampedes, lock lease expiry, stale fills, Redis outages, rolling schemas, and tenant isolation. Use barriers and source revisions to make races reproducible, asserting **accurate responses, source calls, and p95/p99** rather than Redis GET/SET alone. Combining Spring Cache, Caffeine, Redis, Testcontainers, and bounded observability enables `DATA_CACHING` to **cut latency and source load** while controlling **correctness, freshness, and capacity**.
