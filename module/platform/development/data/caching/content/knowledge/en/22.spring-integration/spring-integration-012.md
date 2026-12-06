# Verifying Integration Behavior Using Multi-Process Applications

> **Chapter:** Spring Integration  
> **Module:** DATA_CACHING

A Spring Boot application uses **in-JVM Caffeine** to lower latency, **Redis** to share data copies across instances, and a database as the authoritative source. On a developer laptop, every unit test passes: calling `@Cacheable` twice runs one query, `@CacheEvict` deletes the right key, and TTLs expire. Yet when deployed across two pods, updating a price through Pod A still leaves Pod B returning the old price. A test running **two threads in the same application context** fails to reproduce the bug because both threads inadvertently share the same Caffeine cache, bean proxies, cache statistics, and connection lifecycle.

To verify distributed caching, you must test **two or more independent Spring Boot processes** with separate addresses/ports, heaps, local caches, Spring contexts, and thread pools—all connected to a shared Redis L2 and origin database. From there, orchestrate writes, reads, disconnects, TTLs, evictions, and crashes/restarts while asserting **externally observable HTTP/client behavior**, not just mock interactions.

This lesson belongs to the **DATA_CACHING** module: designing caches to cut latency and origin load while controlling correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede protection, and distributed caching with **Caffeine, Redis, and Spring Cache**; and measuring operational impact. In **Spring Integration**, the focus is building a **multi-process end-to-end verification suite** capable of proving Spring boundaries, cache tiers, and transactions still hold under scale.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **unit tests, mocked Redis, and multi-threaded single-JVM tests** fail to prove multi-process cache behavior.
2. Stand up at least **two independent Spring Boot JVMs + one shared Redis + an origin database** for testing.
3. Distinguish contracts across layers: Spring proxies, Caffeine L1, Redis L2, DB transactions, invalidation events, and replica reads.
4. Write test scenarios for **cold misses, warm hits, cross-process isolation, writes/invalidation, TTLs, reconnects, and origin failures**.
5. Orchestrate races deterministically via **barriers, latches, and fault injection** instead of relying on `Thread.sleep`.
6. Verify **read-your-writes (RYW)**, stale repopulation, negative caching, and query membership changes.
7. Confirm Pub/Sub listeners can **drop events while offline**, whereas Streams/outboxes require proper replay and fan-out.
8. Evaluate **Redis outages, evictions, reconnects, process restarts, and multi-key miss bursts**.
9. Measure real origin load, L1/L2 hits, cache age/versions, and p95/p99, and integrate tests into CI.

## 2. Why Unit Tests Cannot Replace Multi-Process Tests

| Test Type | What It Can Prove | Limitations |
| --- | --- | --- |
| **Unit test** with mocked cache/repository | Key logic, error mapping, branching | Cannot verify real proxies, Redis, networks, or transactions |
| Single-JVM **Spring context test** | `@EnableCaching`, `@Cacheable`, self-invocation, provider wiring | Shares one local Caffeine; zero cross-process event gaps |
| **One JVM, multiple threads** | Same-key races, local coalescing, thread safety | No separate L1 copies or independent process restarts |
| **Two JVMs + real Redis + DB** | L1 isolation, shared L2, cross-JVM invalidation, serialization | Does not prove multi-region/cluster/failover if topology is standalone |
| **Cluster/staging/chaos test** | Redis Cluster, rolling restarts, shard moves, network partitions | Expensive; blast radius must be controlled |

Seeing `repository.load` called once across two `@Cacheable` calls **does not prove** caches stay synced across pods. Two JVMs can hold distinct Caffeine entries under the same key with different ages, versions, and eviction states.

Ask verifiable questions:

- Does re-reading the same key on **JVM A** avoid hitting the origin?
- Can **JVM B** hit shared Redis L2 after A populated it?
- After writing on A and reading on B under eventual consistency, does staleness converge within SLA?
- Given `minVersion=19`, does B reject L1/L2 holding version 18?
- When B loses its subscription, does it detect unsafe state upon reconnect?
- If A crashes after commit before publishing, can invalidations recover?
- Does a full/down Redis cause DB stampedes or errors breaching SLOs?

## 3. Test Architecture: Two Separate Apps and a Shared Origin

~~~mermaid
flowchart TB
    T[Test harness / HTTP client] -->|:8081| A[App A - JVM A]
    T -->|:8082| B[App B - JVM B]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    A --> R[(Shared Redis L2)]
    B --> R
    A --> DB[(PostgreSQL Origin)]
    B --> DB
    R -. Pub/Sub invalidation .-> A
    R -. Pub/Sub invalidation .-> B
    T -. Fault controls / metrics .-> A
    T -. Fault controls / metrics .-> B
~~~

**Strict independence:** App A and App B must be **two separate Java processes/containers**, not two `ApplicationContext` objects in one JVM; Caffeine L1 must never be a shared static singleton.

The database determines authoritative product version on commit. Redis and Caffeine hold **expirable, evictable copies**. Tests must never check cached values to decide whether a DB transaction committed; query source versions directly via authorized fixtures/SQL/test probes.

Two JVMs against standalone Redis verify process boundaries, yet **do not automatically prove** Redis Cluster failover or read-replica consistency. Topology-dependent guarantees require matching topology tests.

## 4. Establish the Consistency Contract Before Testing

~~~text
GET /products/{id}
  -> Returns data within the published freshness contract.

PUT /products/{id}/price
  -> Returns committedVersion after DB commit succeeds.

GET /products/{id}?minVersion=19
  -> Must return version >= 19 or contract-defined timeout/error.
  -> Must NEVER succeed returning version 18.
~~~

| Scope | Requirement | How to Verify |
| --- | --- | --- |
| **Eventual read** | Tolerates bounded delay window | Measure stale age and bounded convergence |
| **RYW** | User who just wrote v19 never reads v18 | Pass `minVersion=19` between A and B |
| **Strong authorization** | Revoked rights never continue granting access | Check at origin/version or fail closed |
| **Availability** | When Redis drops, fall back or error per contract | Stop Redis; measure errors and origin budget |
| **Performance** | Hits cut DB load; p95/p99 meet SLO | Track origin counters, hits, and elapsed time |

Do not assert "PUT then immediate GET on B must immediately see new data" if the API only guarantees eventual consistency. Conversely, never cite TTL as an excuse for stale reads on an API promising RYW.

## 5. Test Fixtures Must Isolate Concurrent Runs

A PostgreSQL table with a monotonically increasing version per aggregate:

~~~sql
CREATE TABLE products (
    tenant_id VARCHAR(80) NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    price BIGINT NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO products(tenant_id, id, name, price, version)
VALUES ('test-001', 42, 'Keyboard', 159000, 18);
~~~

Write path incrementing version upon success:

~~~sql
UPDATE products
   SET price = 149000, version = version + 1
 WHERE tenant_id = 'test-001' AND id = 42
RETURNING version;
~~~

With concurrent writers, services also need optimistic concurrency/lost-update handling; incrementing a version column alone does not prove all business invariants hold.

### Per-Test-Run Namespacing

~~~text
tenantId: test-001
cache namespace: it:run-001:product:v2:
event topic: it:run-001:cache:invalidate
~~~

When CI jobs run in parallel, assign unique namespaces/`runId`s or dedicated Redis/Postgres instances per job; never let one test run `FLUSHDB` on another. Ideally, data containers serve a single test run with clear cleanup ownership.

Capture per response/probe: `runId`, `nodeId=A|B`, aggregate/tenant, DB `committedVersion`, cache `sourceVersion`, cache tier, age/`hardDeadline`, event ID, and origin query counter. Never put PII, tokens, or raw keys into metric labels.

## 6. Docker Compose: Two JVMs in Two Containers

Illustrative `compose.yaml`:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test
      POSTGRES_PASSWORD: local_test_only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d app_test"]
      interval: 2s
      timeout: 2s
      retries: 30

  redis:
    image: redis:7
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 30

  app-a:
    build: .
    environment:
      APP_NODE_ID: A
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/app_test
      SPRING_DATASOURCE_USERNAME: app_test
      SPRING_DATASOURCE_PASSWORD: local_test_only
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
    ports: ["127.0.0.1:8081:8080"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  app-b:
    build: .
    environment:
      APP_NODE_ID: B
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/app_test
      SPRING_DATASOURCE_USERNAME: app_test
      SPRING_DATASOURCE_PASSWORD: local_test_only
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
    ports: ["127.0.0.1:8082:8080"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
~~~

**Example scope:**

- `app-a`/`app-b` run separate Java processes, Caffeine caches, Spring contexts, and local metrics while sharing Redis and Postgres over the Compose network.
- Image tags are illustrative; production/CI should pin approved versions/digests.
- `build: .` requires a Dockerfile, plus separate DB schema migrations/fixtures. Match application properties to your **active Spring Boot version**.
- Credentials are strictly for local testing—never reuse in real environments, and omit exposed Redis/DB ports if the harness does not need them.
- Compose `depends_on` health checks for Redis/DB **do not guarantee** app HTTP readiness, subscribed cache listeners, or completed schema migrations.

### Environment Lifecycle

~~~bash
docker compose up --build -d
docker compose ps

# Wait for readiness on both A and B, then seed fixtures.
# Run tests against :8081 and :8082.

docker compose down -v
~~~

`down -v` destroys volumes for that Compose project: **use only when strictly isolated to tests**. Never run destructive commands against shared or production stacks.

## 7. Proving Both Nodes Are Real Separate Processes

Do not rely solely on `APP_NODE_ID` echoed from config; expose a **test-only** endpoint returning an identity generated at process startup:

~~~json
{
  "nodeId": "A",
  "processInstanceId": "b0f9-instance-a",
  "cacheInstanceId": "l1-a",
  "subscriberReady": true
}
~~~

Querying `http://localhost:8082/_test/identity` must show `nodeId=B` and distinct process/cache IDs. Generate `processInstanceId` **once at process startup**, not per request; combining UUID + start time avoids confusion after restarts.

The harness should verify:

1. A and B do not share a PID, JVM, or static heap objects.
2. Both target the same test Redis and DB endpoints.
3. L1 instances are separate and cannot be cleared via `invalidateAll()` from the other JVM.
4. Both listeners have subscribed to the **target channel** before running event tests.
5. Readiness separates **HTTP ready** from **subscription ready** whenever consistency relies on listeners.

On Kubernetes or staging, target two specific pods directly so a load balancer never accidentally sends both requests to the same pod.

## 8. Testcontainers vs. ProcessBuilder: Pick the Right Tool

**Testcontainers** provisions isolated Redis and Postgres; yet a single `@SpringBootTest` using Testcontainers still runs only **one application JVM**:

~~~java
try (GenericContainer<?> redis = new GenericContainer<>("redis:7")
        .withExposedPorts(6379)) {
    redis.start();
    // If Spring tests run inside this same JVM, App A and App B do not exist yet.
}
~~~

To create two real processes:

- Start two app containers in Testcontainers sharing a Docker network.
- Launch two independent Java JARs via `ProcessBuilder` with distinct ports/env pointing to the same test Redis/DB.
- Use Compose as illustrated above driven by an external HTTP harness.

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| Compose + HTTP harness | Close to real deployments, easy to inspect | Managing ports, fixtures, readiness, cleanup |
| Testcontainers + 2 app containers | Automated in CI, isolated networking | Image build/startup overhead and Docker requirement |
| Testcontainers Redis/DB + 2 `ProcessBuilder` JARs | Separate JVMs driven directly from Java harness | Managing PIDs, logs, ports, shutdown, host networking |
| Two Spring `ApplicationContext`s in one JVM | Fast setup | **Does not prove process boundaries**; risks shared statics |

Do not pick a setup solely for convenience: pick one producing **two real processes**, real failures, and stable CI runs.

## 9. Baseline Test: @Cacheable with a Shared RedisCacheManager

Before adding Caffeine L1, verify **Spring Cache directly over Redis**:

~~~java
@Configuration
@EnableCaching
class CacheConfig {
    @Bean
    RedisCacheManager redisCacheManager(RedisConnectionFactory factory) {
        var defaults = RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .computePrefixWith(name -> "it:v2:" + name + "::")
            .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        cacheManager = "redisCacheManager",
        key = "#p0 + ':' + #p1"
    )
    public ProductDto get(String tenant, long id) {
        return repository.load(tenant, id);
    }
}
~~~

Assumes proper imports, repository/DTOs, and serializers. Prefixes should include run/version/tenant scope per real architecture; even with tenant in the SpEL key, test tenant isolation explicitly. `disableCachingNullValues` sets **null policy**, without substituting for distinguishing missing records from DB errors.

### Baseline Scenario

~~~text
Given:
  A and B share RedisCacheManager config and Redis endpoint.
  Redis productDetails key does not yet exist.
  DB product:42 = version 18.
When:
  GET A product:42 -> origin load, populates Redis.
  GET B product:42 -> reads Redis.
Then:
  B returns version 18.
  Total origin query count rises by only 1 absent concurrency races.
  Redis contains the entry with expected key, serializer, and TTL.
~~~

If B still queries the DB, check cache name, key format, Redis DB index/prefix, serializer, `@EnableCaching`, and Spring proxy routing. Do not immediately blame event distribution, because **direct Redis caching needs no Pub/Sub for B to read A's entry**.

### Note on Atomicity

If A and B **miss simultaneously** before Redis is populated, **two DB loads** can still occur. `@Cacheable(sync=true)` depends on provider semantics and does not promise a single cluster-wide leader. Sequential A fill → B read tests never exercise distributed stampedes.

## 10. Spring Cache Abstraction Does Not Auto-Build L1 → L2

Declaring both `CaffeineCacheManager` and `RedisCacheManager` **does not automatically** create:

~~~text
L1 Caffeine -> (MISS) Redis L2 -> (MISS) database -> populate L2 and L1.
~~~

For example, `CompositeCacheManager` picks **one cache by name from a single manager**, not a per-request two-tier pipeline. True L1+L2 requires an explicit adapter, custom `Cache`, or service orchestrating lookup, population, TTL, and invalidation.

### Explicit Read Flow

~~~mermaid
sequenceDiagram
    participant R as HTTP request
    participant L1 as Local Caffeine L1
    participant L2 as Shared Redis L2
    participant DB as Database
    R->>L1: get(tenant,id)
    alt L1 HIT meeting version/freshness
        L1-->>R: CacheEnvelope
    else L1 MISS or stale version
        R->>L2: get(key)
        alt L2 HIT meeting version/freshness
            L2-->>R: CacheEnvelope
            R->>L1: promote with remaining TTL
        else L2 MISS or stale
            R->>DB: load authoritative origin
            DB-->>R: ProductDto + sourceVersion
            R->>L2: conditional populate if still valid
            R->>L1: populate with TTL/hard deadline
        end
    end
~~~

**What to test:** each tier tracks its own cache entries, TTLs, and metrics. An L1 hit **issues zero Redis GETs**, so Redis hit rate does not equal overall hit rate. A Redis `DEL` does not clear B's L1 without invalidation events or version validation.

## 11. Designing CacheEnvelope to Make Correctness Testable

To verify whether cached copies are fresh or stale, wrap entries with **envelope metadata**:

~~~java
record ProductKey(String tenantId, long productId) { }

record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant sourceValidatedAt,
    Instant hardDeadline,
    String cacheSchemaVersion
) { }
~~~

On reads:

~~~java
boolean accepts(CacheEnvelope<ProductDto> entry,
                long minimumVersion,
                Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline())
        && "v2".equals(entry.cacheSchemaVersion());
}
~~~

`sourceVersion` must originate from the authoritative source and increase monotonically within a **comparable version domain**. Never reset `sourceValidatedAt` or `hardDeadline` upon cache reads, especially when **promoting Redis L2 to Caffeine L1**.

### TTL Across Tiers

~~~java
Duration effectiveL1Ttl(
        Duration configuredL1Ttl,
        Instant hardDeadline,
        Instant now) {
    Duration remaining = Duration.between(now, hardDeadline);
    if (remaining.isNegative() || remaining.isZero()) {
        return Duration.ZERO;
    }
    return remaining.compareTo(configuredL1Ttl) < 0
        ? remaining
        : configuredL1Ttl;
}
~~~

If `effectiveL1Ttl` is zero, **do not populate** L1 as fresh. Caffeine builders with fixed TTLs do not accept per-entry TTL parameters on `put`; per-entry TTLs require a variable **`Expiry` policy**, or checking `hardDeadline` on reads while capping by configured TTL. Never write code assuming `cache.put(key, value, ttl)` exists on every Caffeine API.

### Easy-to-Miss Details

- Product 42's version does not prove **search query membership** is fresh, since `INSERT`/`DELETE` changes result sets without modifying existing items' versions.
- Timestamps reflect only **snapshot age**; if loaded from a lagging read replica, a "freshly loaded" snapshot can still hold old data.
- Across instances, account for clock skew when evaluating `hardDeadline`—e.g., propagate remaining lifetimes from trustworthy origins with safety margins.
- Never let unauthenticated client `minimumVersion` parameters bypass caches and amplify origin load.

## 12. Sample Data Path for Caffeine L1 + Redis L2

Java pseudocode for an explicit coordinator service:

~~~java
ProductDto read(ProductKey key, long minVersion) {
    Instant now = clock.instant();

    CacheEnvelope<ProductDto> local = caffeine.getIfPresent(key);
    if (accepts(local, minVersion, now)) {
        metrics.l1Hit();
        return local.value();
    }

    CacheEnvelope<ProductDto> remote = redisAdapter.read(key);
    if (accepts(remote, minVersion, now)) {
        metrics.l2Hit();
        putL1WithRemainingFreshness(key, remote, now);
        return remote.value();
    }

    // When minVersion is required, route to an origin meeting the watermark;
    // never blindly trust read replicas to have caught up.
    ProductWithVersion result = repository.loadAtLeast(key, minVersion);
    CacheEnvelope<ProductDto> fresh = envelopeOf(result);
    if (!accepts(fresh, minVersion, clock.instant())) {
        throw new SourceNotFreshException();
    }

    // Pseudocode: requires fencing/version-safe publication.
    redisAdapter.putIfNotOlder(key, fresh);
    putL1WithRemainingFreshness(key, fresh, clock.instant());
    return fresh.value();
}
~~~

Helpers `redisAdapter`, `envelopeOf`, `loadAtLeast`, `putIfNotOlder`, `metrics`, and exceptions are **abstractions to implement and test**, not built-in Redis/Spring APIs. `putIfNotOlder` must execute **atomically/conditionally** under concurrent writers; client-side `GET version → SET value` cannot stop races. Local L1 must likewise refuse to overwrite newer versions with older versions from slow loaders.

### Failure Paths to Define

| Scenario | Appropriate Behavior |
| --- | --- |
| L1 error / invalid entry | Ignore and fall through to L2 / origin |
| Redis L2 timeout | Fall back to origin if contract/capacity permits, or throw classified error |
| Database timeout | Never convert to `ABSENT` or fake success entry |
| L2 write failure after DB success | May return origin result; emit metric and cap miss storms |
| Origin version below `minVersion` | Never return 200 with stale version; bounded wait or contract error |
| Concurrent writer committed newer version | Never overwrite Redis/L1 with stale copy |

## 13. Test-Only Controls: Orchestrating Tests Without Production Exposure

In **integration-test-only** environments, expose protected endpoints or equivalent test hooks:

| Endpoint / Hook | Purpose |
| --- | --- |
| `GET /_test/identity` | Node/process IDs, cache instance ID, subscriber state |
| `GET /_test/stats` | L1 hits/misses/evictions, L2 reads, DB loads, events received/applied |
| `POST /_test/reset-stats` | Resets counters for the active test run |
| `POST /_test/l1/evict/{id}` | Clears **only the target node's L1**, proving isolation |
| `POST /_test/l1/clear` | Explicitly clears local cache during tests |
| `POST /_test/fault/block-loader` | Pauses a source loader at a test-controlled barrier |
| `POST /_test/fault/release-loader` | Releases a paused loader |
| `POST /_test/fault/disconnect-subscriber` | Drops Pub/Sub connection on one node under test |
| `GET /_test/health/subscription` | Separates HTTP readiness from subscribed readiness |

These hooks **must never ship on public production surfaces**. Enable them only in test profiles/builds, bind to private networks, enforce auth/permissions, and scope by `runId`. In CI, ensure teardown runs even when assertions fail.

**Never expose arbitrary Redis command execution, wildcard namespace deletion, or global Redis shutdown hooks**: test harnesses must stay bounded so test bugs never cascade.

## 14. HTTP Harness: Observing Two JVMs Externally

The test runner targets **two fixed URLs**:

~~~java
URI appA = URI.create("http://127.0.0.1:8081");
URI appB = URI.create("http://127.0.0.1:8082");
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

HTTP GET helper:

~~~java
HttpResponse<String> get(URI base, String path) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(base.resolve(path))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
    return client.send(req, HttpResponse.BodyHandlers.ofString());
}
~~~

This **illustrative snippet** belongs inside a JUnit class/harness holding `client` and imports—not a standalone file. Driving tests over external HTTP ensures the runner never shares Caffeine instances or Spring beans with the apps.

### Startup: Wait for True Readiness

Before running tests:

1. Poll `/_test/identity` on A and B for HTTP 200 **with a bounded timeout**.
2. Assert `processInstanceId` and `cacheInstanceId` differ.
3. Confirm DB schema and fixtures are ready.
4. For Pub/Sub tests, wait until `subscriberReady=true` on both nodes.
5. Reset counters, create a fresh namespace/`runId`, and verify origin v18.

**Never use a fixed `Thread.sleep(3000)` to "wait for Redis".** Health checks, migrations, and subscriber registrations finish at varying times; fixed sleeps both slow CI and flake under load.

## 15. Test 1 — Cold Miss and Warm Hit on One JVM

~~~text
Given:
  DB product:42 version 18.
  App A's L1 is empty and Redis L2 lacks the key.
When:
  GET A product:42 call #1.
  GET A product:42 call #2.
Then:
  Both responses return version 18.
  Call #1: L1 MISS, L2 MISS, origin load = 1.
  Call #2: L1 HIT, origin load unchanged.
  Redis holds a valid copy matching TTL/serialization contract.
~~~

This single-JVM baseline verifies source counters and cache stats are wired properly. If call #2 still queries the DB, inspect:

- Did the Spring proxy intercept the call, or did self-invocation bypass it?
- Are `@Cacheable` `cacheNames`/`key` stable across calls?
- Did `condition`/`unless` prevent caching?
- Was L1 TTL too short, capacity too small, or did the loader throw?
- Did cache write/serialization fail and get swallowed?

If the endpoint reads an explicit `ProductCacheFacade` instead of `@Cacheable`, inspect the **explicit cache path** rather than assuming Spring Cache proxies ran.

## 16. Test 2 — Shared Redis L2, Private Caffeine L1

After A populates product v18, query B:

~~~text
GET A product:42  -> A L1 MISS, Redis MISS, DB v18.
GET B product:42  -> B L1 MISS, Redis HIT v18, zero DB queries.
GET B product:42  -> B L1 HIT.
~~~

Verify:

1. A and B report distinct `cacheInstanceId`s.
2. B's first read misses local L1 yet hits Redis L2.
3. Total origin queries (at DB or A+B aggregate metrics) stay unchanged when B reads after A fills.
4. B's second read avoids calling Redis (when L1 is enabled).

### Proving L1 Is Not Shared

~~~text
1. Warm product:42 in both L1 A and L1 B.
2. Invoke test hook clearing L1 on A only.
3. GET B product:42 -> still L1 HIT.
4. GET A product:42 -> L1 MISS; may hit Redis L2.
~~~

This gives stronger evidence than two beans in one JVM: clearing local cache in **one process** never clears another process's local cache.

### Avoiding False Positives

If clearing L1 automatically publishes a Pub/Sub invalidation, use a genuinely **local-only** test hook emitting no business events. Direct requests to A and B's ports explicitly so no load balancer mixes targets.

## 17. Test 3 — Write Through A, Invalidation on B

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant DB as DB
    participant R as Redis L2 + Events
    participant B as App B
    T->>A: GET product 42
    A-->>T: v18
    T->>B: GET product 42
    B-->>T: v18 (L1 warm)
    T->>A: PUT price=149000
    A->>DB: UPDATE version 19
    DB-->>A: COMMIT v19
    A->>R: invalidate L2 / publish event v19
    A-->>T: committedVersion=19
    R-->>B: event v19 (if delivery succeeds)
    B->>B: invalidate local L1
    T->>B: GET minVersion=19
    B-->>T: v19 or contract-compliant error
~~~

Measure each step separately:

- Did Writer A truly commit version 19?
- Was the Redis L2 key invalidated or version-bumped properly?
- Did B **receive** the event and **apply** the invalidation? (Separate counters.)
- GET B with `minVersion=19` **must never return HTTP 200 with v18**.
- For eventual read paths without `minVersion`, did convergence stay inside the declared stale window?

### Pub/Sub Is Fast, Not an ACK

A successful `PUBLISH` does not prove B's listener already executed `invalidate`. Eventual tests should **poll with a bounded deadline** waiting for B to converge; RYW tests with version barriers must reject stale versions **on the very first request**, never accepting a temporary 200 v18 just because v19 arrives later.

## 18. Test 4 — Proxy and Self-Invocation Differ Across Endpoints

Suppose:

~~~java
@Service
class ProductReader {
    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    public ProductDto get(String tenant, long id) { /* repository */ }

    public ProductDto display(String tenant, long id) {
        return this.get(tenant, id);
    }
}
~~~

When a controller calls `reader.get(...)` via the proxy, caching runs. When it calls `reader.display(...)`, `this.get(...)` **bypasses caching advice** in proxy mode.

### What Multi-Process Testing Also Reveals

~~~text
GET A /products/42              -> populates Redis.
GET B /products/42              -> Redis HIT.
GET B /products/42/display      -> queries DB directly due to self-invocation.
GET B /products/42/display      -> queries DB again.
~~~

Even with two healthy JVMs and shared Redis, a self-invocation path still bypasses Spring Cache interception. Pair **Spring context tests** verifying proxies with **multi-process tests** measuring real origin load and latency.

### `@CacheEvict` Self-Invocation Is Even Worse

If Writer A calls `this.invalidateCache()` on a `@CacheEvict` method, Redis entries remain stale and B keeps stale L1 data. When diagnosing staleness, inspect **every advice entry point**, not just repository call counts.

## 19. Test 5 — Pre-Commit vs. Post-Commit Invalidation

An often-missed race:

~~~text
T1 A BEGINs DB transaction, UPDATEs v18 -> v19 uncommitted.
T2 A DELs Redis L2 / publishes invalidation too early.
T3 B clears L1, reads DB, sees committed v18.
T4 B populates Redis L2/L1 with v18.
T5 A COMMITs v19.
T6 B HITs v18 even after transaction committed.
~~~

That is why you **must never rely on** `@CacheEvict(beforeInvocation=true)` or "after Java method" as proof that events run **after DB COMMIT**.

### One Approach in Spring

~~~java
@Transactional
public long changePrice(ProductKey key, long newPrice) {
    long nextVersion = repository.updateAndReturnVersion(key, newPrice);
    events.publishEvent(new ProductChanged(key, nextVersion));
    return nextVersion;
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onChanged(ProductChanged event) {
    cacheInvalidator.invalidateLocalAndRedis(event);
    eventPublisher.publish(event);
}
~~~

Pseudocode across Spring beans. `@TransactionalEventListener(AFTER_COMMIT)` fixes **emission timing**, though a crash between commit and publish can still lose events. For crash durability, use a transactional outbox/CDC. Both still require guards against stale repopulation from loaders started before commit.

### Practical Test

Hold A's transaction open uncommitted using a **test-only DB barrier**; have B read while no event should fire yet. B must never receive uncommitted v19 via shared cache. After commit, version checks or reconciliation protect subsequent reads. Also test **rollback**: uncommitted v19 DTOs must never enter shared caches.

## 20. Test 6 — Dropped Redis Pub/Sub While B Is Offline

~~~text
Given:
  B warmed L1 with version 18.
  B keeps serving HTTP, yet its subscriber connection drops.
When:
  A commits version 19, invalidates Redis L2, and PUBLISHes event.
  B reconnects to Redis Pub/Sub.
Then:
  Never assume B replays the missed message.
  B enters UNSAFE / clears / reconciles per policy.
  GET B minVersion=19 must NEVER return 200 with version 18.
~~~

Traditional Redis Pub/Sub is **at-most-once**, lacking durable consumer offsets, ACKs, or replay. Simply reconnecting and re-subscribing leaves B serving stale L1 until expiry—especially dangerous under `expireAfterAccess` on hot keys.

### Verifying Recovery

- Record disconnect time, resubscribe time, and reconciliation counters.
- If clearing all of L1, measure **origin QPS** right afterward to ensure no miss storm erupts.
- Loaders started pre-disconnect may finish **after the clear**; enforce generations/fencing.
- If L2 is stale, clearing L1 is insufficient; route to watermark-fresh origins or verify L2.
- When staleness is disallowed, nodes in `UNSAFE` state can fail closed or bypass L1.

**An outbox on the producer publishing into Pub/Sub still does not replay offline drops to B.** End-to-end replay requires durable consumer delivery or gap-detecting reconciliation.

## 21. Test 7 — Slow Loader Finishes After Invalidation

A race that happens **even without dropped Pub/Sub**:

~~~mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Database
    participant W as Writer App B
    participant R as Redis L2
    participant L as Caffeine L1
    A->>DB: SELECT v18, hold completion
    W->>DB: UPDATE / COMMIT v19
    W->>R: DEL key / publish invalidate v19
    R-->>L: invalidate local v18
    DB-->>A: Returns v18 slowly
    A->>R: SET v18 after invalidation
    L->>R: GET key
    R-->>L: v18 if unguarded
~~~

This test must pause execution **between capturing snapshot v18 and populating Redis/L1**:

~~~text
1. Clear L1 on A/B and Redis key for product 42.
2. GET A triggers loader, capturing source snapshot v18.
3. Pause A's loader completion at a test barrier.
4. PUT B commits version 19 and finishes invalidation event.
5. Verify B reads v19 per contract.
6. Release A's loader carrying v18.
7. Verify Redis/L1 never serve v18 as current,
   and GET minVersion=19 never returns v18.
~~~

Never assert only that Redis `DEL` ran in step 4. If A writes v18 back in step 6, a `DEL`-only test passes while the system fails in production.

### Protections Verified by This Test

- **Source-version-aware publication:** blocks v18 from overwriting v19.
- **Generation/fencing:** pre-invalidation loaders carry an obsolete generation and cannot populate afterward.
- **`MinVersion` barriers:** callers demanding v19 reject cached v18.
- **Read-source watermarks:** lagging DB replicas behind v19 cannot populate v18 as fresh.

Separate `GET currentVersion → SET value` commands in Redis **are non-atomic** under concurrent writers. Use locked/fenced compare-and-set or topology-compatible Lua/transactions.

### Include the Caller Response Returned to A

Even when guards block caching v18, A's original request started pre-commit and may return v18 **if eventual contracts allow**. For requests carrying `minVersion=19`, validate the response itself—not just the cache write.

## 22. Test 8 — Read-Your-Writes Across Two Processes

A session writes on A, then reads on B:

~~~text
PUT A product:42 price=149000
  -> DB committedVersion=19.

GET B product:42?minVersion=19
  -> Succeeds only with version >= 19,
     or returns contract-defined transient error if origin lags.
~~~

PUT's HTTP response must report the **actually committed** version, never a speculative pre-commit value:

~~~json
{
  "tenantId": "test-001",
  "id": 42,
  "price": 149000,
  "committedVersion": 19
}
~~~

### Three Cases to Test Separately

| Context | Expectation |
| --- | --- |
| B's L1 holds v18 | B never returns v18 when caller needs v19 |
| B's L1 misses, Redis L2 holds v18 | B never returns v18, even on L2 hit |
| A/B miss cache, source replica still at v18 | Route/wait for watermark ≥ 19 or bounded error; never fake freshness |

Waiting a few hundred milliseconds and issuing GET without `minVersion` **does not prove RYW**: it only proves eventual invalidation happened to finish in time during that run.

### Origin Wait Budgets

Requests cannot wait on lagging replicas forever. Enforce bounded deadlines, retry budgets, and primary routing when consistency demands it. When deadlines expire, fail cleanly—never lower `minVersion` silently just to return HTTP 200.

## 23. Test 9 — Negative Caching and INSERT/DELETE

Caching "does not exist" saves DB lookups, yet mutations easily leave stale absences:

~~~text
T1 GET B product:999 -> origin confirms NOT_FOUND.
T2 B caches Absent(product:999) with 10s TTL.
T3 PUT/INSERT A creates product:999 and COMMITs version 1.
T4 B still holds negative cache and may return false 404 post-commit.
~~~

In tests:

1. Populate negative caches on A/B, verifying it is **`Absent` from a successful query**, not a timeout.
2. `INSERT` product 999 through A, commit, and emit events for the right keys/groups.
3. GET B with expected version/RYW context must find the new product or fail per contract—**never return 404 from the stale negative entry**.
4. `DELETE` product 999 must clear prior `Found` entries and update negative outcomes per policy.
5. Test both Redis L2 and Caffeine L1; never clear just one manager.

### "Not Found" Is Not a Load Error

| State | Should It Be Cached? |
| --- | --- |
| `FOUND(value)` | Yes, per TTL/freshness |
| `ABSENT` from answered origin query | Yes, with dedicated negative TTL and invalidation |
| `EMPTY_LIST` valid query outcome | Yes, while handling list membership on `INSERT` |
| Redis network timeout | **Never** cache as Absent |
| Database timeout / 503 | **Never** cache as Absent |

**Derived lists** are trickier: an old list lacked product 999, so checking versions on items currently in the list never proves membership stayed fresh. Invalidate by query dependency, index/snapshot generation, or tolerable TTL.

## 24. Test 10 — TTL, Expire-After-Write, and Eviction Per Tier

Configure **short test-only lifetimes** to observe transitions:

~~~text
Caffeine L1: expireAfterWrite(2s).
Redis L2:    TTL 5s.
DB origin:   version 18.
~~~

Verify:

| Timing / Event | Expectation |
| --- | --- |
| Right after A populates | A's L1 hits while unexpired |
| B reads after A fills | B's L1 misses, Redis L2 hits |
| L1 TTL elapsed, L2 still live | L1 misses → L2 hits → promotes with remaining `hardDeadline` |
| Redis TTL elapsed, L1 expired | Origin load runs again |
| Redis key evicted **before TTL** | Clean cache miss; reloads from origin safely |
| App B uses `expireAfterAccess` on hot key | Idle TTL extends; never treated as hard freshness |
| Provider failure / command OOM | Error classified separately from absent keys |

### Never Assert Using Rigid Sleep Timers

`Thread.sleep(2001)` does not prove exact TTLs due to OS scheduling, GC pauses, clock jitter, and network latency. For boundary tests, use fake tickers where supported (such as Caffeine `Ticker` in unit tests), and **bounded eventually/polling** with generous timing margins in real integration tests.

### Redis TTL Only Bounds Entry Residence

`maxmemory-policy` evictions can drop keys before TTL. Keyspace expiration notifications do not guarantee firing **at the exact millisecond TTL expires** and are not durable logs. Never write tests requiring `expired` events at exactly 2,000 ms.

## 25. Test 11 — Redis L2 Unavailable

Failure tests must validate **both correctness and load budgets**:

~~~text
Given:
  App A/B stay running; DB is healthy.
  Redis L2 connectivity is blocked or stopped in this isolated test.
When:
  100 requests hit distinct cold keys.
Then:
  APIs fall back or error per contract.
  Redis timeouts never turn into fake FOUND or ABSENT.
  Origin concurrency/QPS stays within safe limits.
  Once Redis recovers, no stale task regresses versions.
~~~

### Application Policy Options

| Policy | Advantage | Risk |
| --- | --- | --- |
| Bypass Redis, query origin | High availability while DB stays healthy | Concurrent misses across JVMs can overwhelm DB |
| Serve stale L1 within grace window | High availability | Valid only where freshness contract permits |
| Return 503 with Retry-After | Shields saturated origin | Reduces availability |
| Circuit breaker on Redis | Stops waiting for timeouts on repeated errors | Needs sound probing/recovery without staying stuck open |

**Tests must measure origin QPS, queue depth, source timeouts, breaker states, and p95/p99**, not just HTTP status codes. A test seeing HTTP 200 during Redis downtime **does not prove 30 pods bypassing together won't crush the DB**.

### Never Mask Failures with CacheErrorHandler

In Spring Cache, `CacheErrorHandler` intercepts get/put/evict/clear errors. Swallowing Redis read errors to hit the target source can fit read paths, whereas swallowing Redis **evictions post-DB-commit** leaves stale data. Differentiate by operation and consistency contract:

- **Cache read failure:** may degrade/fall back within origin budgets.
- **Cache put failure:** origin response may succeed while subsequent reads miss more often.
- **Cache eviction failure:** risks post-write staleness; requires retries, durable invalidation, or version barriers.
- **DB failure:** never convert into cache misses or `ABSENT`.

## 26. Test 12 — Restarting A/B and Startup Window Event Loss

~~~text
1. Warm B's L1 with version 18.
2. Restart either B's listener or the whole B process depending on test variant.
3. A commits version 19 and publishes while B is offline.
4. B reconnects/restarts and begins serving HTTP.
5. GET B minVersion=19 must NEVER return v18.
~~~

**Restarting JVM B** wipes in-RAM Caffeine L1, so that test **is not equivalent** to dropping only B's subscriber while HTTP and L1 stay warm. Test both separately:

- **Subscriber disconnect while process stays up:** old L1 remains live; pub/sub events are lost.
- **Process crash/restart:** L1 starts cold; Redis L2 may still hold stale entries or be cleared.
- **Rolling deployment:** old and new nodes run concurrently with potentially different namespaces/serializers.

### Readiness Upon Reconnect

HTTP server readiness does not mean listeners have subscribed and reconciled. When consistency relies on events, verify transitions across **`UNSAFE → SUBSCRIBED → RECONCILED → SAFE`**. Never mark `SAFE` immediately after `SUBSCRIBE` without closing event gaps or fencing in-flight loaders.

## 27. Test 13 — 30 Processes Missing Together Differ from 30 Threads

Local Caffeine `Cache.get(key, loader)` and Spring `@Cacheable(sync=true)` coalesce same-key loads **within one JVM/provider**. When 30 JVMs miss Redis L2 together:

~~~text
JVM 1:  L1 miss K -> Redis miss K -> DB loader #1.
JVM 2:  L1 miss K -> Redis miss K -> DB loader #2.
...
JVM 30: L1 miss K -> Redis miss K -> DB loader #30.
~~~

Concurrency test:

1. Clear Redis keys and L1 across all test nodes.
2. Use a harness barrier to fire requests into processes simultaneously.
3. Use a source barrier holding loaders before returning.
4. Count **actual origin loads**, never deriving load counts from HTTP requests.
5. Release loaders; measure p95/p99, errors, origin QPS, and cache writes.
6. Compare behavior with cluster coalescing/distributed leases vs. load budgets.

**Never assume single cluster-wide loading** when only per-JVM single-flight exists. Even distributed locks require lease expirations, owner tokens, fencing, and crash recovery. Across 500 **distinct keys**, one leader per key still runs 500 origin loads—requiring global concurrency/rate budgets beyond coalescing.

## 28. Test 14 — Serialization Compatibility Across App Versions on A and B

During rolling deployments, App A may run `v1` while App B runs `v2`. Sharing a Redis keyspace while changing DTO structures:

~~~json
{
  "schemaVersion": "v1",
  "id": 42,
  "price": 149000
}
~~~

while B expects:

~~~json
{
  "schemaVersion": "v2",
  "id": 42,
  "price": {
    "currency": "VND",
    "minorUnits": 149000
  }
}
~~~

When B decodes A's entry with an incompatible serializer, failures occur **before the `@Cacheable` target method runs**. Some setups convert decode errors to misses; others return 500. Multi-process tests reproduce real **old-writer/new-reader** and **new-writer/old-reader** interactions.

### Rolling Version Matrix

| Writer Cache Entry | Reader | Expectation |
| --- | --- | --- |
| App v1 writes keyspace v1 | App v1 | Reads cleanly |
| App v1 writes keyspace v1 | App v2 | Migrates cleanly or skips safely |
| App v2 writes keyspace v2 | App v1 | Never crashes reading wrong namespace |
| App v2 and v1 write same key | Both | Avoids decode failures and semantic regressions |

### Protections

- Versioned namespaces/prefixes: `product:v1:...` and `product:v2:...`.
- Carry `schemaVersion` in cache envelopes; treat mismatches as misses and reload origin rather than serving corrupted reads.
- Use backward-compatible serializers where suitable; never store unrestricted Java class names as uncontrolled formats.
- During rolling deploys, budget **RAM for two coexisting namespaces** and TTL cleanup of old keys.
- Never let an old-version listener wipe the new version's entire cache namespace.

### Conditional Fail-Open Testing

When Redis deserialization fails, apps may discard the entry and query the DB per policy. Yet if errors stem from **permissions/tenant or semantically broken schemas**, never silently skip validation and serve unverified objects. Monitor `cache_deserialization_errors` and rising origin loads.

## 29. Test 15 — Tenant Isolation and Access Permissions

Two tenants share `productId=42`:

~~~text
tenant acme / product 42 -> price 149000.
tenant beta / product 42 -> price 199000.
~~~

If the key is merely `product:42`, App A populates `acme` and App B serves `acme`'s price to `beta`—even when Redis sharing works flawlessly.

### Mandatory Scenario

~~~text
GET A /tenants/acme/products/42 -> price 149000.
GET B /tenants/beta/products/42 -> price 199000.
GET B /tenants/acme/products/42 -> price 149000.
PUT A acme product 42 -> v19.
GET B beta product 42 -> remains beta's accurate data.
~~~

Verify:

1. Cache keys include tenant plus every filter, locale, and permission scope affecting output.
2. Invalidation for `acme` never deletes `beta` unless a true dependency exists.
3. Authorization executes on **every request** at the proper boundary; `@Cacheable` hits skip checks placed **inside the method body**.
4. Never put raw bearer tokens into keys or logs.
5. Include cross-tenant negative cache tests: `beta` 404 must not create `acme` 404.

Never treat a tenant string inside a Redis key as sufficient security proof: test **actual authorization enforcement** and verify zero DTO cross-talk on identical business IDs.

## 30. Test 16 — Derived Caches: Changing Query Membership

Two cache groups:

~~~text
product-details:tenant=acme:id=42
search:tenant=acme:q=keyboard:sort=price:page=1
~~~

When product 42 changes price or a new product is INSERTed, search page 1 must reflect the change:

~~~text
T1 Search page 1 cache holds [42, 51, 63].
T2 Writer inserts product 77 priced to rank first on page 1.
T3 Origin query now returns [77, 42, 51].
T4 App B invalidating only product:77 still HITs
   stale search page [42, 51, 63].
~~~

### Testing Properly

- Warm query caches on **both A and B**, recording ordered IDs, page metadata, and snapshot generations.
- Run DB `INSERT`/`DELETE`/`UPDATE` altering membership/sort through A and commit.
- Verify group/search generation or dependent entries invalidate **on B**.
- Re-query search on B and compare against the **authoritative origin query snapshot**, not just versions of previously cached rows.
- Verify both Redis L2 and Caffeine L1 query caches are handled.

If relying on short TTLs for eventual queries, explicitly validate the **allowed stale window**; if fresh search generations are required, enforce matching watermarks/commit barriers. Events carrying only `productId` cannot identify every affected derived query automatically—maintain dependency indices or group invalidations.

## 31. Test 17 — Redis Cluster, Replication, and Failover When Topology Requires It

Two apps against standalone Redis **cannot prove** safe operation on Redis Cluster with multiple primary shards, replicas, or read-only replicas:

| Topology Scenario | What Must Be Proven |
| --- | --- |
| Two keys in distinct hash slots | Client routing, key generation, and prefixes behave correctly |
| Redis primary shard failover | Reconnects, invalidation consistency, and origin load budgets hold |
| One shard under `maxmemory` pressure while others are idle | Evictions/misses handled safely; never treat cluster RAM as one pool |
| Keyspace notifications across shards | Subscribers listen to every relevant node |
| Redis Pub/Sub reconnect post-failover | Never assume dropped messages auto-replay |
| Sharded Pub/Sub | Shard/channel hash slots and delivery scope verified |
| Lagging Redis or DB read replicas | Requests carrying `minVersion` never serve stale snapshots |
| Redis L2 timeouts during failover | Contract fallbacks and DB load caps hold |

In Redis Cluster, **a single `PSUBSCRIBE __keyevent@0__:*` connected to one node does not receive keyevents from sibling shards**. When production runs Cluster, add dedicated topology tests beyond standalone containers.

### Never Trigger Arbitrary Failovers in Production

Run fault injection on authorized test clusters using supported tooling and management APIs. Bound key counts and QPS while measuring disconnect durations, invalidation lag, event drops, and origin load. Never kill production shards "to see if it survives" without an approved chaos process.

## 32. Write Deterministic Race Tests, Not Lucky Ones

Concurrency bugs typically appear only under exact interleavings:

~~~text
load v18 starts -> commit v19 -> invalidate -> load v18 finishes
~~~

Spawning 100 threads hoping the race occurs randomly **is unreliable**. Use **origin or adapter barriers** (enabled only in tests) to pause execution at the exact point:

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant B as App B
    T->>A: Arm loader barrier for key K
    T->>A: GET K (starts load)
    A-->>T: Barrier entered (snapshot v18 captured)
    T->>B: PUT K commit v19
    B-->>T: committedVersion=19
    T->>A: Release loader barrier
    A-->>T: Completion observed
    T->>B: GET K minVersion=19
    B-->>T: >= v19 or contract error
~~~

### Test Hooks Must Pause at the Exact Boundary

- Pausing **before DB SELECT** lets the loader read v19 post-commit, missing the race.
- Pausing **after cache put** comes too late to block stale publication.
- Capture snapshot v18 first and hold completion **just before cache publish**.
- Put **maximum timeouts** on every barrier and release inside `finally` if assertions fail.
- Scope barriers to the exact key/`runId` so unrelated requests on App A never hang.

### Even `eventually` Assertions Must Be Bounded

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProductResponse value = clientB.getProduct(42);
        assertTrue(value.version() >= 19);
    });
~~~

Pseudocode using an **Awaitility**-style library with appropriate dependencies and helpers. Bounded polling reduces flakiness on eventual paths, yet **must never mask RYW violations**: if the first `minVersion=19` call returns HTTP 200 v18, fail immediately rather than waiting 100 ms for v19.

## 33. Test Suites Must Separate Three Result Layers

Multi-process suites should evaluate three dimensions:

1. **Business correctness:** versions, values, tenant isolation, negative/derived query membership, permission scope.
2. **Distributed correctness:** listener receipt/application, L1/L2 invalidation, miss/load paths, cross-process consistency.
3. **Operational correctness:** p95/p99, origin QPS, queues/backpressure, connection errors, resource usage, post-fault recovery.

A call returning v19 after hammering the DB 100 times during a Redis outage **passes correctness** yet **fails performance/resilience**. A fast L1 v18 response **passes latency** yet **violates RYW**. Report all three dimensions instead of one binary pass/fail.

### Test Data Hygiene

Snapshots may lag on replicas; assert versions against primary/DB fixtures or watermark-verified sources. Avoid brittle wall-clock commit assertions when **monotonic versions** suffice. When timing checks are required, document clock skew, network/GC jitter, and measurement margins.

## 34. Minimum Metrics and Traces for Two Processes

A harness must look beyond HTTP bodies. Capture correlation and telemetry from both A and B:

| Signal | Where Collected? | Question |
| --- | --- | --- |
| `http_requests_total`, p95/p99 | A/B | Are requests meeting SLOs? |
| `cache_l1_hits/misses` | Caffeine A/B | Are processes hitting locally as expected? |
| `cache_l2_hits/misses` | Redis adapter A/B | Is Redis actually serving L1 misses? |
| `cache_l2_errors_total` | Redis client/adapter | How many errors did a Redis outage cause? |
| `source_loads_total` | Repository/source adapter A/B | Are duplicate DB loads occurring from stampedes? |
| `source_load_duration_seconds` | Source adapter | Does p99 spike when Redis misses surge? |
| `cache_evictions_total` | Caffeine/Redis | Were entries dropped due to capacity or TTL? |
| `cache_invalidation_received_total` | Listeners A/B | Which nodes received events? |
| `cache_invalidation_applied_total` | Listeners/adapters | Which nodes actually evicted local entries? |
| `subscriber_connected` | A/B | Are nodes actively subscribed? |
| `cache_version_rejects_total` | L1/L2 read paths | Were hits below `minVersion` rejected? |
| `cache_reconcile_total` | Reconnect protocol | Were event gaps reconciled? |
| `cache_publish_failure_total` | Writer/outbox relay | Did DB commits fail to publish events? |
| `source_connection_pool_active/pending` | JDBC pool | Are loaders pushing the DB to capacity? |
| `jvm_memory_used/GC_pause/CPU` | A/B | Are L1/futures/callbacks straining the JVM? |

Metric names are **illustrative**; exact Actuator/Micrometer/Caffeine/Redis names vary by version and config. Never assume one Spring annotation emits all of these automatically—signals like **origin loads, applied invalidations, and `minVersion` rejections** usually require custom instrumentation.

### Denominators and Aggregation

- L1 hit rate = L1 hits / total L1 lookups.
- Conditional L2 hit rate = L2 hits / **L1 misses that reached L2**.
- Redis `keyspace_hits/misses` reflect lookups reaching Redis, **excluding Caffeine hits**.
- Total origin loads must sum **A + B** (or filter DB server queries by `runId`), never reading A alone and claiming one cluster-wide load.
- Use **deltas across the test window** for cumulative counters rather than pre-existing totals.

### Cross-Node Request Trace

A clear test report:

~~~text
runId=it-001, key=(test-001,42), minVersion=19

PUT App A: committedVersion=19, eventId=evt-42-19
App A: l1Evict=1, l2Evict=1, eventPublishAttempt=1
App B: listenerReceived=1, listenerApplied=1
GET App B: l1Miss=1, l2Miss=1, sourceVersion=19
Outcome: RYW PASS, request p99 within test budget
~~~

**Never assume `eventPublishAttempt=1` guarantees `listenerApplied=1`.** Those are separate pieces of evidence; if Pub/Sub disconnects, requests can still pass via version barriers even with zero listener receipts.

## 35. Organizing Test Suites in CI

Efficient pipelines do not run heavy chaos tests on every commit. Layer them:

| Tier | Scope | When Run |
| --- | --- | --- |
| **Fast unit** | Key generation, null/error handling, envelopes/versions, TTL helpers | Every commit |
| **Single-JVM Spring integration** | Proxies, `@Cacheable`/`@CacheEvict`, `CacheManager` | Every commit |
| **Two-process smoke** | A/B identity, shared Redis, L1 isolation, writes/RYW | Every commit/PR as capacity permits |
| **Two-process fault** | Pub/Sub gaps, Redis down, loader races, rollbacks | Sensitive PRs or nightly |
| **Cluster/staging chaos** | Redis failovers, sharded events, replica lag, scale load | Scheduled / controlled procedures |

### Reproducible CI Sequence

~~~text
Build application at the exact commit SHA.
  -> Provision isolated network, test Redis, and PostgreSQL.
  -> Apply schema migrations; seed runId-scoped fixtures.
  -> Start App A and App B independently.
  -> Wait for HTTP readiness and subscriber readiness.
  -> Verify distinct process IDs.
  -> Run cross-JVM cache baseline tests.
  -> Run write/invalidation/RYW tests.
  -> Run fault/race tests with strict timeouts and cleanup.
  -> Export logs, metrics, traces, and artifacts on failure.
  -> Stop apps, Redis, DB, and tear down run-owned resources.
~~~

### Resource Ownership Discipline

Processes/JVMs spawned by tests must terminate in `finally`/cleanup hooks even on timeouts. With `ProcessBuilder`, drain stdout/stderr so full pipes never block child processes; terminate gracefully with bounded waits before force-killing test children.

Scope Redis/Testcontainers/Compose resources by unique test-run IDs. Never run broad wildcard container/volume cleanup on shared CI hosts.

### Never Use `Thread.sleep` Instead of Assertions

Instead of:

~~~java
Thread.sleep(2000);
assertEquals(19, getFromB().version());
~~~

for eventual convergence use bounded polling like Awaitility **asserting the exact target state**. For RYW, assert **every response**, never letting an initial transient 200 v18 pass just because a follow-up poll saw v19.

## 36. Integration Behavior Acceptance Matrix

| Test | Meaningful Pass Criteria | What It Catches |
| --- | --- | --- |
| A/B identity | Distinct process IDs and local cache IDs | Multi-node tests accidentally running in one JVM |
| A L1 warm hit | Second call adds zero origin loads | Bypassed caches, broken proxies, unstable keys |
| B reads L2 after A fills | Zero extra DB queries sequentially | Mismatched Redis endpoints, prefixes, or serializers |
| Local clear on A | B's L1 stays populated absent events | Mistaking local caches for shared caches |
| A commits → B RYW | B never returns HTTP 200 with stale version | Stale L1/L2, missing version barriers |
| Pub/Sub gap | Reconnect never assumes replay; node reconciles | Treating Pub/Sub as a durable queue |
| Outbox event recovery | Undelivered events replay per retention/ACK | Dual-write crash gaps |
| Loader v18 finishes post-commit v19 | Never publishes/serves stale v18 against contract | Stale repopulation |
| Negative cache → `INSERT` | B stops returning stale 404 per freshness contract | Missing negative-entry invalidation |
| Query membership changes | Search page reflects inserts/sorts per policy | Invalidating detail rows alone |
| L1/L2 TTL | Never exceeds origin `hardDeadline` | Resetting snapshot age upon promotion |
| Redis eviction | Clean cache misses reload safely from origin | Relying on keys living full TTL |
| Redis outage | Contract fallback/errors; bounded origin load | Cache outages cascading into DB collapse |
| Multi-JVM concurrent miss | Origin QPS and duplicate loads within budget | Mistaking local single-flight for distributed |
| Tenants A/B share product ID | Zero leaked cache entries or permissions | Keys missing tenant/scope |
| Rolling App v1/v2 | Reads schema accurately or misses/fails safely | Serializer incompatibility |
| Reconnect/failover | Subscriptions reattach to right topology; gaps reconciled | Silent event loss post-failover |
| Spring self-invocation | Counterexample test proves fix traverses proxy | Bypassed `@Cacheable`/`@CacheEvict` |

**Note:** there is no absolute pass without first defining the consistency contract. Eventual reads may allow brief staleness, whereas RYW requests anchored to a commit version must never regress. Document exact assertions and time bounds.

## 37. Practice Exercises

### Exercise A — Two Threads or Two JVMs?

A team runs two threads inside `@SpringBootTest` reading the same Caffeine cache and all tests pass. Have they proved local cache invalidation works across two pods?

**Hint:** No. Both threads share one heap and cache object. Run App A and B as separate processes with distinct `cacheInstanceId`s.

### Exercise B — A Fills, B Reads

App A loaded product 42 into Redis, yet B queries the DB on its first sequential read. What must you check?

**Hint:** Same Redis instance/DB index? Matching prefixes, keys, schemas, and serializers? Did B invoke through a Spring proxy/`CacheManager`? Was the Redis key actually written with remaining TTL? Are both running matching code versions?

### Exercise C — Why Is CompositeCacheManager Insufficient?

An app configures `CompositeCacheManager(caffeine, redis)` expecting L1 misses to fall through to L2 automatically. Why is that wrong?

**Hint:** Composite selects one cache by name across managers rather than acting as a multi-tier read-through pipeline. Build an explicit L1→L2→origin adapter.

### Exercise D — Lost Event Yet Accurate Request

App B missed a Redis Pub/Sub v19 event, yet `GET minVersion=19` bypassed L1, read primary, and returned v19. Which test passes and which fails?

**Hint:** RYW request correctness passes; event-delivery observability must flag B's missed event/reconciliation gap. Never conclude events arrived solely from valid responses.

### Exercise E — B Reconnects

B loses its subscription for 10s while HTTP keeps serving warm L1 v18, and A commits v19. Why does restarting JVM B **not substitute** for testing a subscriber-only disconnect?

**Hint:** Restarting wipes L1, whereas subscriber-only disconnects leave stale L1 entries intact—two distinct failure modes.

### Exercise F — Slow Origin Query

Loader A reads v18 and pauses before completion. B commits v19 and runs Redis `DEL`. Then A puts v18 into Redis. What must assertions verify?

**Hint:** Not merely that Redis `DEL` ran; verify v18 is neither published nor served past v19's contract using versions, generations, or fencing.

### Exercise G — Negative Caching

B cached `Absent(product:999)`. A `INSERT`s product 999 and commits, yet B keeps returning 404. Where is the bug?

**Hint:** Missing negative-cache invalidation on insert, L1/L2 event propagation, or source version barriers; also ensure origin errors never become `Absent`.

### Exercise H — Redis Outage and the DB

20 JVMs bypass a downed Redis; HTTP stays 200 while DB pools saturate and p99 jumps 20×. Is the system resilient?

**Hint:** No. Enforce origin load/concurrency budgets, retry caps, circuit breakers/fallbacks, separating correctness from capacity survival.

### Exercise I — Rolling Serializers

App A writes JSON v1 while B (v2) reads the same key with a new schema and throws decode errors. Give two control options.

**Hint:** Versioned namespaces or migration/compatibility-aware serializers; treat mismatches as measured misses/failures rather than corrupting DTOs.

### Exercise J — Query Membership

Search page cache holds `[42, 51, 63]`; A inserts product 77 which should rank first. Why does checking versions of `[42, 51, 63]` fail to prove the list is fresh?

**Hint:** `INSERT` alters **membership and ordering**, requiring query snapshots, generations, or dependency invalidation.

### Exercise K — Flaky Tests

A test sleeps `Thread.sleep(100)` waiting for Pub/Sub; it passes locally and flakes in CI. How do you fix it?

**Hint:** Wait on listener readiness and applied-event metrics, use bounded deadline polling, deterministic barriers/clocks, and dump diagnostic logs on timeout.

### Exercise L — Tenant Leak

Tenants `acme` and `beta` both own product 42 while Redis uses key `product:42`. Which two-node test catches this?

**Hint:** Read the same ID under both tenants across A and B, verifying DTOs, authorization, and invalidation scope; include tenant/scope in keys.

### Exercise M — Lagging Read Replica

B invalidates L1/L2 cleanly after v19, yet a loader reads lagging DB replica v18 and re-caches it. Is Redis Pub/Sub broken?

**Hint:** No. That is origin freshness / read-replica lag; enforce minimum version watermarks, primary fallbacks, or bounded errors.

### Exercise N — Counting Origin Loads

100 HTTP requests hit 10 keys while local single-flight coalesces per key. Can you deduce origin load counts from HTTP request counts?

**Hint:** No. Measure actual loads at the repository/DB; counts depend on concurrency overlap, cache warmth, process count, retries, and errors.

### Exercise O — Premature Health Check

Both A and B report `/actuator/health=UP` before B's subscriber registers. An invalidation test fires immediately and fails. What is missing?

**Hint:** Separate `subscriberReady` readiness and handle startup event gaps; HTTP health alone does not prove cache-consistency readiness.

## 38. Case Study: Single-JVM Tests Pass, Multi-Pod Production Serves Old Prices

**Hypothetical setup:**

~~~text
Spring Boot product-service, 12 pods:
  Caffeine L1 expireAfterAccess(10 minutes)
  Redis L2 TTL 5 minutes
  PostgreSQL incrementing product source version
  @CacheEvict on ProductService.invalidateProduct(...)
  ProductService.updatePrice(...) calls this.invalidateProduct(...)
  Redis Pub/Sub to clear other pods' L1 caches
~~~

Unit tests verified `repository.updatePrice` ran and `ProductService` returned HTTP 200 without verifying actual cache eviction. Single-JVM Spring context tests warmed L1 only on the updating node, lacking Node B.

### How the Incident Unfolds

~~~text
10:00 App B caches product 42 version 18.
10:01 App A updates DB product 42 -> version 19.
10:01 A calls this.invalidateProduct() -> proxy advice skipped.
10:01 Redis L2 still holds version 18.
10:02 App B receives GET -> L1 HIT version 18.
10:09 App B still hits version 18 because expireAfterAccess keeps resetting idle TTL.
~~~

Scaling to 12 replicas did not cause self-invocation, yet it **made observations erratic**: cold pods returned v19 while warm-L1 pods kept serving v18—impossible to reproduce when all test traffic hit one JVM.

### Redesigning the Test Suite

1. Launch two independent App A/B processes sharing Redis and Postgres.
2. Warm product 42 version 18 on **both A and B**.
3. PUT via A and verify DB commits version 19.
4. Immediately GET via B with `minVersion=19`; HTTP 200 v18 fails immediately.
5. Inspect Redis key/value, A's `evict_applied` metrics, and B's `event_applied` metrics.
6. Add a Spring context test proving self-invocation bypassed advice.
7. Refactor into separated command + cached query beans with post-commit invalidation.
8. Re-test across both JVMs, including dropped B subscriptions and late-completing v18 loaders.

### What Actually Proves the Fix?

- `@CacheEvict`/cache adapter executes on the exact keys/tiers after commit.
- B never serves versions below the committed watermark on RYW requests.
- Event gaps recover via reconciliation/version checks rather than assuming Pub/Sub "usually delivers fast".
- A and B stay within origin load budgets during cold starts and restarts.
- Eventual read paths keep stale windows bounded and measured per contract.

**Lesson takeaway:** fixing `this` self-invocation enables Spring advice, yet falls short if Redis L2 goes stale, multi-JVM L1 drops events, or slow loaders overwrite version 18 back. Multi-process tests force the architecture to solve **reads, writes, and failure paths** simultaneously.

## 39. Multi-Process Integration Verification Checklist

- [ ] Defined eventual, RYW, authorization, and freshness contracts before writing assertions.
- [ ] Launched **at least two independent Spring Boot JVMs/processes** with distinct process and local cache IDs.
- [ ] Pointed both apps to the **exact same test Redis L2 and DB**, avoiding accidental env divergence.
- [ ] Isolated test environments via containers, networks, namespaces, and `runId`s—never production Redis.
- [ ] Verified Spring caching infrastructure, proxy modes, `CacheManager`s, keys, and serializers.
- [ ] Avoided mistaking `CompositeCacheManager` for automatic Caffeine L1→Redis L2 orchestration.
- [ ] Configured independent Caffeine L1 and Redis L2 TTLs/capacities, storing version/`hardDeadline` inside envelopes.
- [ ] Never reset origin snapshot age when promoting L2 to L1 or serving hits.
- [ ] Routed `@Cacheable`/`@CacheEvict`/`@CachePut` calls through proxies without `this` bypasses.
- [ ] Included tenant, permission, filter, and schema dimensions in keys; tested cross-tenant identical IDs.
- [ ] Paired origin-counting unit tests with Spring-context proxy vs. self-invocation regression tests.
- [ ] Tested cold/warm hits on A, shared Redis hits on B, and local-only L1 eviction on A.
- [ ] Tested PUT A → DB commit → GET B eventual convergence and RYW with `minVersion`.
- [ ] Tested post-commit invalidation and DB rollbacks, verifying uncommitted data stays uncached.
- [ ] Added version/generation/fencing guards blocking stale repopulation after `DEL`/invalidation.
- [ ] Tested negative-cache `INSERT`/`DELETE` flows and derived query membership updates.
- [ ] Separated Redis L2 errors, serialization failures, and `noeviction` OOMs from cache misses.
- [ ] Tested Redis outages and recovery alongside bounded origin load without stampedes.
- [ ] Separated subscriber readiness from HTTP readiness; tested dropped Pub/Sub and reconnects.
- [ ] When using Streams/outboxes, verified replay, idempotency, and fan-out across all L1 holders.
- [ ] Tested JVM restarts and subscriber-only disconnects **separately** due to differing L1 states.
- [ ] Tested key/value schema compatibility across rolling App v1/v2 deployments.
- [ ] Added Redis Cluster/replica topology and failover tests if production runs them.
- [ ] Controlled concurrency races deterministically via barriers instead of sleeps or luck.
- [ ] Bounded every barrier and pending task with deadlines and `finally` cleanup.
- [ ] Directed HTTP harness calls explicitly to **A and B**, never through random load balancers.
- [ ] Collected correlated logs, metrics, and traces from A, B, Redis, and origin per `runId` on failures.
- [ ] Tracked L1 hits/misses, L2 conditional hits/misses, origin loads, applied events, and version rejections.
- [ ] Measured p95/p99, origin QPS, Redis timeouts, CPU/GC, and DB pool waits during faults.
- [ ] Restricted test-only fault hooks by network/auth and excluded them from production.
- [ ] Automated CI startup readiness, isolated fixtures, test deadlines, and resource-owned teardown.
- [ ] Never ran `FLUSHALL`, bulk evictions, or fault injections on shared infrastructure.
- [ ] Evaluated both correctness passes and performance passes—never letting high hit rates mask stale reads.

## Summary

**Verifying integration behavior with multi-process applications** is essential before trusting a multi-JVM Spring cache architecture. Unit tests and single-JVM Spring-context tests validate key logic, SpEL, proxy vs. self-invocation, and provider wiring, yet **cannot prove** Pod A's invalidations reach Pod B's Caffeine L1, Redis Pub/Sub drops recover cleanly, or concurrent transactions and slow loaders preserve monotonic versions.

Build a test harness running **two independent Spring Boot processes, shared Redis L2, and a versioned origin database**, driven externally over HTTP. Verify **cold/warm caches and shared Redis hits**, followed by **post-commit PUTs, cross-process invalidation, RYW, negative caching, TTL/eviction, Redis outages, disconnects/restarts, and stale repopulation**. Control ordering with **barriers and bounded waits** instead of random `Thread.sleep` calls, and add dedicated Redis Cluster/failover and rolling-serializer tests whenever production topologies use them.

A well-integrated cache system succeeds not merely by returning HTTP 200 or high hit ratios, but by **returning contract-compliant data, bounding origin load, recovering from faults, and providing cross-process telemetry**. Measure **source versions, L1/L2 hits, origin QPS, invalidation lag, p95/p99, CPU/GC, and stale rejections** before shipping changes to production.
