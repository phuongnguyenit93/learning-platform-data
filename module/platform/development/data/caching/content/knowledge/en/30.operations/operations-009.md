# Upgrading Cache Infrastructure and Libraries with Verification

## 1. Cache Upgrades Are More Than Swapping Images or Dependency Versions

A system built on **Spring Boot + Spring Cache + Caffeine L1 + Redis L2 + an authoritative database** may run smoothly for months. When security patching arrives, engineering upgrades Redis, Spring Data Redis, Lettuce/Jedis, Caffeine, and serializers. The build passes, the Redis container responds `PONG`, yet once 20% of traffic shifts to the new pods:

```text
Pod v1: Redis value = JDK serialized ProductPrice
Pod v2: Redis value = JSON CacheEnvelopeV2
Both use key: "price:tenant-A:SKU-42"

Pod v2 reads a v1 value -> deserialize failure.
Pod v2 catches error and treats it as cache miss.
All affected requests fall through to database.
Database QPS jumps while Redis still reports healthy.
```

An even more dangerous failure: the new version writes an older revision to the same key after a writer already committed a newer revision, or `@Cacheable`/`@CacheEvict` changes cause access checks and invalidation to be skipped. Redis may still look healthy and hit rates may look great, yet displayed prices or permissions are wrong.

**The operational problem:** Upgrading cache infrastructure and libraries must prove that the system preserves **correctness invariants**, does not overload data origins, does not leave caches in an un-rollbackable state, and provides accurate measurements when live traffic shifts.

This topic belongs to the **Operations** chapter of the **DATA_CACHING** module: designing caches to cut latency and origin load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, Spring Cache, and measuring operational effectiveness.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Compile a **change inventory** and compatibility matrix when upgrading Redis, topology, clients, Spring Cache, Caffeine, and data formats.
2. Identify which changes require **rolling rollouts, dual reads/writes, schema generations, cache warm-ups**, or planned maintenance windows.
3. Design tests covering **cross-version old/new reads, TTLs, invalidation, late loaders, authorization, replica failover**, and capacity.
4. Execute canaries with measurable gates, kill switches, and **genuinely viable rollbacks**.
5. Distinguish cache misses/format mismatches from DB, Redis, network, or app proxy failures.
6. Write runbooks, incident scenarios, and pre-/post-change checklists.

### 1.2. Scope of Correctness

Evaluate a cache upgrade along at least four axes:

| Axis | Question | Example Invariants |
| --- | --- | --- |
| **Correctness** | Does it return the right resource, tenant, version, and permissions? | Never serve known-expired prices/ACLs |
| **Freshness** | Does it stay within soft/hard stale budgets? | Do not reset data age during migration |
| **Availability & latency** | Does it cause request timeouts or Redis outages? | API p99 stays within approved degraded SLO |
| **Capacity & operations** | Will cache misses crash the DB? Can we recover/roll back? | Origin QPS stays within safe load budget |

Never equate "100% deployment green" with "cache upgrade verified." A schema decode failure can let the app return HTTP 200 via DB fallback while driving origin load toward collapse minutes later.

## 2. Classify Changes: Server, Client, Data Format, Semantics, and Topology

Not all cache upgrades are alike.

| Change | Examples | Primary Risks |
| --- | --- | --- |
| Redis server image/runtime | Redis 7.x to another release | Commands, config, persistence, replication, security, memory |
| Redis topology | Standalone → Sentinel/Cluster, slot expansion | Discovery, redirects, multi-key atomicity, failover |
| Redis network/security | TLS, ACL, credentials, proxies | Handshakes, auth, connection churn, outages |
| Java client | Lettuce/Jedis version or driver swap | Timeouts, retries, SSL, pooling, topology |
| Spring Boot/Data Redis | BOM bump, `CacheManager` behavior | Key prefix, TTL/null handling, serializers, annotations/AOP |
| Caffeine | Version or eviction/expiration params | Hit rate, refresh behavior, memory, stats |
| Data serialization | JDK → JSON/CBOR, DTO V1 → V2 | Old/new writer-reader incompatibility |
| Key schema | Prefix, tenant, locale, currency, generation | Collisions, cold-cache storms, orphan keys |
| Invalidation | Pub/Sub → durable events, outbox consumers | Missed events, replay, ordering, multi-pod L1 |
| Freshness policy | TTL, stale-if-error, `minRevision` | Stale data served too long |
| Metrics/tracing | Micrometer/Spring Observability updates | Dropped/split metrics, blind alerts |

Some changes treat the **cache as disposable state** where flushing a region is acceptable. That is only safe if the cache truly holds zero irreplaceable business state. If Redis also holds sessions, idempotency, rate limits, locks, queues, or durable-like ledgers, **do not classify it as unconditionally flushable cache**.

### 2.1. Lesson Boundaries

We focus on cached data, L1/L2, TTL/eviction/invalidation policies, and read/write path compatibility. Redis may also serve as a stream/queue/coordination store; when upgrading shared infrastructure, validate those semantics separately. A simple `GET`/`SET` test never proves all apps sharing Redis are safe.

## 3. Rule One: Lock Down Invariants Before Picking Versions

Any upgrade proposal must answer:

```text
Which user-visible behavior must never regress?
Which cache entries can be dropped and rebuilt?
Which entries require continuity, ordering or durability?
Which source is authoritative?
Which old and new versions will coexist during rollout?
What is maximum tolerable staleness?
What is safe origin QPS when cache becomes cold?
What is the exact rollback path after new writes are published?
```

Example requirements for product pricing:

| API | Stale Allowed? | Conditions |
| --- | --- | --- |
| Public catalog page | Possibly | Correct tenant/price list; within hard stale age |
| Contract display price | Very limited | Correct customer scope, currency, revision |
| Checkout/order placement | Never commit from known-bad cache | Authoritative quote/price, idempotency |
| Inventory reservation | Never rely on cached stock alone | Atomic reservation / source ledger |
| Permission/role check | Per revocation contract | Never use revoked `ALLOW` past lease |

These are **policy examples**, not guaranteed default TTLs for every product. Upgrades must never silently turn an endpoint requiring authoritative data into eventual consistency just to hit p99 targets.

### 3.1. Defining Success Numerically

A change approval should define:

```text
correctness:
  known_bad_served = 0 for strict endpoints
  cross_tenant_data_exposure = 0
  stale_age <= approved hard limit

performance:
  p95/p99 API latency within target or degraded SLO
  origin load <= safe capacity
  cache hit rate/regression explained

operations:
  serializer errors / invalidation backlog bounded
  Redis/client connection errors bounded
  rollback tested, not just documented
```

`known_bad_served=0` **does not mean** every response is authoritative latest if the system only checks an already-known floor; dashboards also need verification coverage.

## 4. Map Dependencies Before Making Changes

```mermaid
flowchart TD
    U["HTTP / background readers"] --> S["Spring Service + Security"]
    S --> SC["Spring Cache / explicit CacheAdapter"]
    SC --> L1["Caffeine L1 per pod"]
    L1 --> L2["Redis L2 via Lettuce/Jedis"]
    L2 --> SRC["Source DB / service"]
    W["Writers"] --> SRC
    W --> OB["Outbox / change events"]
    OB --> F["Invalidation + revision floor"]
    F --> L1
    F --> L2
    SC --> OBS["Metrics + traces"]
    L1 --> OBS
    L2 --> OBS
    SRC --> OBS
```

Not every system uses a multi-tier `CacheManager`; this diagram illustrates the **roles to inspect**. Spring Cache annotations do not automatically wire L1→L2; if a multi-level adapter exists, read and test that adapter's real contract.

### 4.1. Inventory to Collect

| Item | Current State | What to Verify Before Upgrading |
| --- | --- | --- |
| Redis deployment | Standalone / Sentinel / Cluster / managed | Topology, nodes, region/AZ, replication, persistence |
| Redis version/edition | Running version | Vendor-supported compatibility and upgrade path |
| Data usage | Cached snapshots or also sessions/locks/queues | Parts that **must not be flushed** |
| Memory | Used memory, maxmemory, eviction, fragmentation | Headroom for migration, fork/rewrite |
| Connections | Clients, pools, TLS/ACL, certificates | Handshakes, timeouts, rotation |
| Java runtime | JDK + Spring Boot BOM | Library/bytecode compatibility |
| Spring Cache | `RedisCacheManager`, key prefix, per-region TTL | Annotations behavior, cache resolvers, serializers |
| Caffeine | Version, maxSize/weight, TTL/refresh | Hit distribution, stats, eviction |
| Payloads | JSON/JDK/other, schema version | Mixed-version read/write guarantees |
| Keys | Prefix, tenant, locale, revision/epoch | Namespace shifts and invalidation |
| Events | Pub/Sub/stream/outbox | Delivery semantics, replay, lag, ordering |
| SLOs | p99, hit rate, origin QPS, correctness | Baselines and rollback triggers |

A safe practice is recording the inventory in a reviewed **change manifest**, though within this lesson scope we do not create extra files beyond the two Prime-assigned paths.

## 5. Compatibility Matrix: Producers and Consumers Coexist During Rollout

Rolling deployments typically leave `v1` and `v2` pods running concurrently. With a shared cache, critical paths go far beyond **v2 reading v2**:

| Data Path | Must Test? | Example |
| --- | --- | --- |
| v1 write → v1 read | Yes (baseline) | Old serializer works |
| v1 write → v2 read | Yes | V2 decodes old payloads |
| v2 write → v1 read | Yes if rollback/coexistence needed | V1 reads new payloads |
| v2 write → v2 read | Yes | New serializer works |
| v1 invalidate → v2 read | Yes | Compatible event/key schemas |
| v2 invalidate → v1 read | Yes during coexistence | Old pods do not serve stale |
| v2 crash → v1 rollback | Yes | No lock-in from new schema |
| v2 cold cache → DB | Yes | Origin QPS/connection budgets safe |

### 5.1. When Can You Drop Old-Reader Compatibility?

If rollout uses a true **maintenance window** shutting down all old app pods and rollback is ruled out past an approved cutover point, full backward compatibility may not be required. Even then, that is a **risk-accepted operational choice**, not a built-in property of Kubernetes rolling updates.

### 5.2. "Build Passed" Does Not Prove Mixed-Version Wire Compatibility

The JDK compiler validates only a single version's code; standalone Testcontainers runs for `v2` test `v2` only against Redis state created by `v2`. Proving old/new behavior requires **old byte fixtures**, old/new producers and consumers, or integration suites executing both versions across every path above.

## 6. Version Pinning and Checking Supported Upgrade Paths

Redis server, Spring Boot, Spring Data Redis, Lettuce/Jedis, Caffeine, Jackson, Micrometer, Hibernate, and the JDK follow independent release schedules. Never pick "latest" for each dependency and hope they harmonize.

### 6.1. Use a Consistent Platform/BOM

In Maven Spring Boot:

```xml
<!-- Illustrative example: use the project's Spring Boot BOM / parent -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
<dependency>
  <groupId>com.github.ben-manes.caffeine</groupId>
  <artifactId>caffeine</artifactId>
</dependency>
```

Gradle projects can likewise govern the dependency graph via BOMs/platforms. Never copy an old blog's Lettuce version override onto a newer BOM without validating compatibility.

### 6.2. Never Assume Every Direct Upgrade Is Supported

Redis vendors/distributions may mandate intermediate upgrade hops or alter persistence formats, configs, or cluster protocols. Clients/libraries can drop APIs or switch default serializers. Before executing, cross-check **release notes, compatibility matrices, deprecations, and security advisories for the exact target versions** inside your organization's review process. Never treat example version numbers in this lesson as universal upgrade prescriptions.

### 6.3. Dependency Control Checkpoints

```text
Baseline:
  JDK version
  Spring Boot BOM
  spring-data-redis and client versions resolved
  Caffeine and Jackson versions resolved
  Redis server/config/version

Candidate:
  same fields + changelog deltas
  new/removed APIs and defaults
  serializer/key/TTL effects
  migration/rollback compatibility
```

Do not inspect only declared versions in `build.gradle` or `pom.xml`; check the **resolved dependency graph** in actual builds, because transitive conflicts shift final artifacts.

## 7. Upgrading Redis Server: Prepare by Topology and Data

Swapping a Redis image can restart servers, trigger failovers, or alter node membership. Before doing so:

- Confirm actual topology and vendor-supported single-node/rolling upgrade procedures.
- Confirm RDB/AOF persistence, backups, and restore procedures.
- Inspect replica health, replication lag, and write durability assumptions.
- Evaluate memory/CPU/disk headroom for restarts, full resyncs, AOF rewrites, or resharding.
- Audit `maxmemory`, eviction policies, persistence, modules, ACL/TLS, and networking configs.
- Select client versions supporting protocols/topologies across both old and new windows.

### 7.1. Pure Redis Cache vs. Non-Disposable State

If Redis stores only **caches of authoritative origin data**, losing entries primarily causes miss storms and latency spikes—which still require capacity controls. Yet if the same Redis holds sessions, idempotency keys, distributed locks, rate limiter state, streams, or reservation records, losing keys breaks business correctness. Inventory namespaces and define a **per-state-class plan** prior to upgrading.

### 7.2. Standalone Upgrade

A standalone instance may require stopping/restarting and reloading AOF/RDB or warming up. Test:

```text
Stop/start time
P95/P99 API when Redis unavailable
Source fallback QPS and concurrency
Persistence/read compatibility after restart
Warm-up rate and recovery time
```

Never say "Redis is just a cache so restarts are harmless": a cold L2 can push tens of thousands of requests/s onto the DB. Enforce load shedding/bulkheads, per-key single-flight, and bounded warming.

### 7.3. Sentinel Upgrade

With Redis Sentinel, replacing Redis/Sentinel nodes can trigger primary elections or shift discovery endpoints. Test in matching topology:

```text
Client discovers current primary
Primary is stopped/isolated under controlled conditions
Sentinel promotes eligible replica
Client reconnects to new primary within budget
Known revision/critical state is verified against authority
```

Redis replication is typically asynchronous per config; never promise every ACKed write survives primary failover. If version floors can roll back, strict readers must revalidate or fail closed.

### 7.4. Redis Cluster Upgrade

Redis Cluster introduces hash slots, `MOVED`/`ASK` redirects, topology refreshes, and same-slot multi-key constraints. Server/client upgrades can expose latent Lua or hash-tag bugs unseen on standalone.

```text
Key 1: quota:{campaign-42}:remaining
Key 2: quota:{campaign-42}:reservation:order-7
```

These keys share hash tag `{campaign-42}` to stay on one slot for multi-key commands. Yet pinning every cache entry under `{global}` creates hot slots and defeats sharding. Test both **correctness and load distribution**; never fix `CROSSSLOT` by cramming all keys onto one node.

### 7.5. Redis Data Formats and Modules

Applications may use Redis Functions, Lua scripts, RedisJSON, Search, or third-party modules. Validate compatibility across commands/scripts/functions/module versions alongside dump/persistence/restart behavior. Never infer from `PING`/`GET` that the full workload is safe.

## 8. Upgrading Redis Clients (Lettuce/Jedis): Look Beyond API Signatures

Java clients sit directly on the data path. An upgrade can change:

- TCP connect, DNS/SNI, TLS handshakes, and certificate validation;
- Connection pooling or shared connection multiplexing;
- Redis Cluster topology refresh and routing;
- Retries, auto-reconnect, and timeouts;
- Serialization/deserialization inside Spring Data Redis adapters;
- Reactive vs. blocking execution semantics;
- Transaction/pipeline/Lua result mappings.

### 8.1. Timeouts Are Not a Single Number

```text
HTTP request deadline       = 800ms
Redis command timeout       = 100ms
Redis connect timeout       = configured separately
Redis pool acquisition wait = bounded
Source fallback time        = remaining budget
Serialization/response      = reserved time
```

If a newer client changes timeout defaults, attempts can hold threads/connections far longer even while Redis `PING` stays green. Test `command timeout`, connect failures, and pool waits through a network proxy, not merely happy-path calls.

### 8.2. Never Multiply Retries Across Layers

A single request can retry at the gateway, application, Redis client, and DB client. Retrying twice at each layer multiplies attempts rapidly. Driver upgrades altering retry defaults must be measured via **retry amplification**, Redis command counts, and origin QPS.

### 8.3. Shared Connections and Blocking Commands

Lettuce supports connection-sharing models per its API/Redis design, yet never assume blocking commands, Pub/Sub, transactions, or reactive pipelines all share one connection/pool safely without bounds. Test how the application configures its real client, in-flight caps, and cancellation behavior.

### 8.4. Never Treat Redis Error Fallbacks as Cache Misses

A Redis timeout means **unknown**; it does not prove key absence. If a client upgrade alters exception types and an error mapper converts timeouts into `null` and caches negative results, poisoning occurs. Test distinctions among `MISS`, `TIMEOUT`, `SERIALIZATION_ERROR`, `AUTH_ERROR`, and `CONNECT_ERROR`.

## 9. Spring Boot / Spring Data Redis / Spring Cache: Preserve Semantics, Not Just Annotations

Spring Cache is an abstraction; runtime behavior depends on the `CacheManager`/provider and configuration. Upgrading a Spring Boot BOM can affect:

1. Which `CacheManager` gets auto-configured;
2. Key prefixes, serializers, and default TTLs;
3. Redis connection factories and client options;
4. `@Cacheable`/`@CachePut`/`@CacheEvict` interception via Spring AOP;
5. Null-value caching and exception handling paths;
6. Metrics/Actuator naming, exporters, and health indicators;
7. Async/reactive cache support by framework release.

### 9.1. Do Not Assume v1 and v2 Share a Cache Just Because the Name Matches

```text
v1:
  cacheName = "product"
  key = "SKU-42"
  actual Redis key = "product::SKU-42"

v2:
  cacheName = "productV2"
  key = "tenant-A:SKU-42"
  actual Redis key = "productV2::tenant-A:SKU-42"
```

This might be an intentional namespace migration, or an accidental **full keyspace cold start**. Compare real Redis bytes/keys instead of glancing solely at `@Cacheable(cacheNames="product")`.

### 9.2. AOP Cache Hits Can Bypass the Method Body

Dangerous example:

```java
@Cacheable(cacheNames = "invoice", key = "#p0")
public InvoiceView getInvoice(String id) {
    accessPolicy.assertCanRead(id); // Not invoked on cache HIT.
    return repository.loadInvoice(id);
}
```

If an upgrade alters ordering between Security and Cache advisors, behavior shifts. The reliable approach is **separating authorization boundaries outside cached loaders** and testing hits, misses, and revocations rather than trusting incidental annotation order.

### 9.3. Self-Invocation and Proxying

In standard Spring proxy mode, internal `this.cachedMethod()` calls within the same bean bypass interceptors. After refactoring or upgrading, moving a method into the same bean can silently drop caching or invalidation while compilation passes. Test through Spring-managed beans and real API boundaries.

### 9.4. Never Let Null-Value Caching Shift Silently

A release changing default null caching can keep `null` or `Optional.empty()` cached longer, especially during origin timeouts. Negative caching must separate **confirmed absence** from **unknown/error**, carry dedicated TTLs, and invalidate on creation. Test null, exception, and miss behavior per provider.

### 9.5. Example Region Configuration with Dedicated TTLs

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicyConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofSeconds(60));

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "catalogPublicV3", defaults.entryTtl(Duration.ofSeconds(90)),
            "priceDisplayV3", defaults.entryTtl(Duration.ofSeconds(15))
        );

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(regions)
            .build();
    }
}
```

This is an **illustrative configuration** for Spring Data Redis versions offering those APIs. It omits serializers, key prefixes, transaction awareness, and permission checks. During upgrades, integration tests must verify actual Redis keys, TTLs, and serialized bytes (not merely that the Bean instantiates). For critical data, physical TTLs **never replace freshness/version guards**.

## 10. Caffeine L1: Even a Library Upgrade Can Overload the Origin

Local caches configured with `maximumSize`, `expireAfterWrite`, `refreshAfterWrite`, and loaders can shift under runtime/config changes:

```java
import java.time.Duration;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<String, PriceSnapshot> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(key -> source.loadPrice(key));
```

`PriceSnapshot` and `source` are illustrative domain dependencies. Never assume library releases preserve every internal detail or hit distribution identically: **benchmark against real access patterns**, load profiles, and post-upgrade metrics.

### 10.1. Lower Hit Rates Are Not Always Correctness Regressions

Changing eviction policies, weights, TTLs, or key formats can raise L1 misses. That can spike DB QPS without serving wrong versions. Dashboards should separate:

```text
Caffeine hits/misses/evictions
L1 size/weight
Redis L2 hit/miss/timeout
source load QPS/latency
stale candidate rejected/served
```

A cache hit can still be stale; native cache stats never verify origin revisions automatically.

### 10.2. Mutable Cached Objects and Serializer Boundaries

Caffeine holds object references; Redis usually deserializes distinct instances. If a controller mutates or redacts a cached `Map` in place, later requests see the mutated L1 object. When upgrading Caffeine or refactoring DTOs, test immutable snapshots, deep copies, and avoid mutating shared entities.

### 10.3. Refresh Failures Do Not Turn Old Data Fresh

`refreshAfterWrite` carries distinct semantics: under appropriate conditions, the prior value may continue serving while a refresh runs or fails. Never reset `sourceCommittedAt` or `freshUntil` on a failed refresh. Test stale age, hard validity, and warning/error telemetry.

### 10.4. Pod Restarts and Cold L1

A rolling upgrade restarting 30 pods quickly empties all L1 caches. If every pod refills hot sets from the DB—and L2 misses due to a key schema change—origin load explodes. Use concurrency/rate caps, jitter, bounded prewarming, and staggered rollouts.

## 11. Serializers and Schemas: The Top Cause of Broken Rollbacks

Redis stores raw bytes; Java object models do not automatically preserve wire compatibility. Consider upgrading from JDK serialization to JSON:

```text
v1 writes:
  key "price::SKU-42" -> JDK serialized PriceDtoV1

v2 reads:
  key "price::SKU-42" expecting JSON PriceSnapshotV2
  -> decode fails

v2 writes:
  same key -> JSON PriceSnapshotV2

rollback to v1:
  v1 can no longer deserialize the value
```

This causes both a miss storm during rollout and **blocks rollback** via simple image reversion to `v1`.

### 11.1. Three Main Strategies

| Strategy | Advantages | Risks / Conditions |
| --- | --- | --- |
| **Backward-compatible reader/writer** | Preserves keyspace and traffic | Must test old/new round-trips and schema evolution |
| **Versioned namespace** | Isolates old/new formats, cleaner rollback | Cold-cache/capacity cost; invalidation must hit both |
| **Dual-read / optional dual-write** | Gradual migration, avoids cold starts | Complexity, stale promotion, extra I/O, privacy checks |

Never pick a strategy merely because "the cache TTL is 1 hour"—under high QPS, one hour is plenty to overload the system or serve bad data.

### 11.2. Immutable, Versioned Envelopes

```json
{
  "schemaVersion": 3,
  "tenantId": "tenant-A",
  "logicalKey": "price:SKU-42:retail",
  "sourceEpoch": 2,
  "sourceRevision": 105,
  "sourceCommittedAt": "2026-12-05T03:00:00Z",
  "loadedAt": "2026-12-05T03:00:00.250Z",
  "freshUntil": "2026-12-05T03:00:15Z",
  "staleUntil": "2026-12-05T03:01:00Z",
  "payload": {
    "currency": "VND",
    "displayPrice": "90000"
  }
}
```

A cached envelope must bind revision/metadata **to the exact matching payload snapshot**—never pull revision from one query and body from another replica while claiming stale protection. `loadedAt` marks load time, not commit timestamp; never "refresh data age" when copying from `v2` to `v3`.

### 11.3. Test Forward/Backward Schema Compatibility

A new reader may ignore unknown JSON fields; yet if a new field alters semantics (e.g., `currency` no longer defaults to `VND`), successful decoding **does not equal business correctness**. Test:

- Optional/null/missing fields;
- Added/renamed enums and unknown values;
- `BigDecimal` precision;
- Dates/time zones and numeric encodings;
- Class/type metadata and polymorphic deserialization;
- Old readers encountering new fields;
- New readers encountering old entries;
- Hash/signature/encryption key rotation if payloads carry added protection.

### 11.4. Never Rely on Default JDK Serialization Across JDKs/Classes

JDK-serialized payloads depend tightly on Java classes, `serialVersionUID`, and serialization rules; changing classes, classloaders, packages, or JDK versions can stop `v2` from reading `v1`. Across coexisting service versions, explicit schemas/formats are generally far easier to operate—yet no format solves backward compatibility automatically when semantics shift.

## 12. Changing Key Namespaces: Easy Rollback, Potential DB Crash

Example:

```text
Before:
  price:v2:tenant-A:SKU-42

After:
  price:v3:tenant-A:SKU-42:retail-vn
```

Separating namespaces keeps `v1` from misreading `v3` bytes, **yet all `v3` keys initially miss**. At 12,000 requests/s with 40% L1 hit and 90% normal L2 hit on L1 misses:

```text
Normal source load:
  12,000 × (1 - 0.40) × (1 - 0.90)
  = 720 loads/s

If L2 namespace becomes empty:
  12,000 × (1 - 0.40)
  = 7,200 loads/s

Amplification:
  7,200 / 720 = 10x (simplified model)
```

If shared keys see only per-pod single-flight across many pods/requests, origin loads still climb sharply. These numbers illustrate mechanics rather than predicting production reality; model hot-key skew and tenant/variant spread.

### 12.1. "Clear All Keys" Is Not a Default Migration Strategy

`FLUSHALL` or clearing entire regions can:

- Overload origins;
- Destroy idempotency/session/queue state on shared Redis instances;
- Wipe revision floors, allowing stale writers back in;
- Collide with old pods still writing old namespaces;
- Trigger stampedes when keys expire together.

Prefer namespace generations, selective eviction, rolling warm-ups, and origin load caps. Never issue broad deletes without proving key ownership.

### 12.2. Key Canonicalization and Tenant Scoping

A key `tenant + ":" + sku` can collide if tenant/sku contains `:`. Key-generator changes require multi-tenant/locale/currency tests and trusted principal enforcement at authorization boundaries; key prefixes **never substitute for access control checks**.

### 12.3. Dual-Read Can Resurrect Stale Data

Suppose `v3` misses, falling back to `v2` which holds `revision=90`, while `v3`/origin already reached `revision=91`. Unconditionally copying `v2→v3` **downgrades fresh state**. Dual-read requires:

```text
read new namespace
if miss:
    read old
    validate tenant, variant, schema, epoch, source revision floor
    if old is still usable:
        optionally migrate with conditional publish
    else:
        load authoritative source or degrade per policy
```

Never extend `freshUntil` during migration; a fresh TTL cannot extend an old payload's hard validity.

## 13. Java Example: Rollback-Capable Migration Reader Without Downgrades

A `v2→v3` adapter independent of any specific Redis client:

```java
import java.time.Instant;

record VersionedSnapshot<T>(
    String tenantId,
    String key,
    long epoch,
    long revision,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {}

interface CacheStorage<T> {
    VersionedSnapshot<T> get(String namespace, String key);
    boolean publishIfNotOlder(
        String namespace, String key,
        VersionedSnapshot<T> snapshot
    );
}

interface RevisionAuthority {
    long requiredRevision(String tenantId, String key);
}
```

Illustrative reader falling back to `v2` only on `v3` miss:

```java
import java.time.Clock;
import java.util.Objects;

final class MigratingCacheReader<T> {
    private final CacheStorage<T> storage;
    private final RevisionAuthority authority;
    private final Clock clock;

    MigratingCacheReader(
            CacheStorage<T> storage,
            RevisionAuthority authority,
            Clock clock) {
        this.storage = storage;
        this.authority = authority;
        this.clock = clock;
    }

    VersionedSnapshot<T> find(
            String tenantId, String key, long epoch) {
        VersionedSnapshot<T> newer = storage.get("v3", key);
        if (acceptable(newer, tenantId, key, epoch)) {
            return newer;
        }

        VersionedSnapshot<T> older = storage.get("v2", key);
        if (!acceptable(older, tenantId, key, epoch)) {
            return null; // caller loads source within its budget
        }
        boolean published = storage.publishIfNotOlder(
            "v3", key, older);
        if (!published) {
            // Another writer may have published a newer revision.
            VersionedSnapshot<T> current = storage.get("v3", key);
            return acceptable(current, tenantId, key, epoch)
                ? current
                : null;
        }
        return older;
    }

    private boolean acceptable(
            VersionedSnapshot<T> value,
            String tenantId, String key, long epoch) {
        if (value == null
                || !Objects.equals(value.tenantId(), tenantId)
                || !Objects.equals(value.key(), key)
                || value.epoch() != epoch
                || !clock.instant().isBefore(value.freshUntil())) {
            return false;
        }
        return value.revision()
            >= authority.requiredRevision(tenantId, key);
    }
}
```

**Mandatory limitations to understand:**

1. The example assumes `RevisionAuthority` supplies a **trusted floor**; if a Redis floor is lost/rolled back, it cannot prove latest state.
2. `publishIfNotOlder` must perform **atomic compare/publish** validating epoch/generation/floor in real storage. Blind `GET revision` then `SET` races.
3. If `publishIfNotOlder` is rejected, the skeleton re-reads `v3` and returns only a qualifying candidate; otherwise the caller loads the origin within budget. Even a successful publish does not guarantee no newer write occurred between checking and responding: strict endpoints require contract-appropriate consistency/leases/authoritative checks.
4. `freshUntil`/`staleUntil` travel with the original payload rather than resetting to `now + TTL` on copy.
5. `key` here must encode or enforce tenant/variant scope; adapters must verify value scope internally.

This skeleton illustrates migration decisions, **not a complete production library**. Strict reads requiring current-revision guarantees after races must re-check authority/epochs and use matching leases/transactions.

## 14. Dual-Write: Use Under Control, Never Pretend Two Writes Are Atomic

If both `v2` and `v3` must read data temporarily, dual-write can be evaluated:

```text
Writer/source update:
  DB COMMIT revision N
  -> durable outbox event
  -> invalidate/advance floor in BOTH namespaces
  -> optionally warm v2 and v3 with revision N
```

Never write two Redis keys and pretend they are atomic. If `v3` succeeds and `v2` fails, rolling back can read stale `v2`. Require:

- Idempotent outbox/retries;
- Generation/revision-aware reads;
- Conditional publishing;
- A bounded coexistence window;
- Zero reliance on both keys updating simultaneously.

### 14.1. Rollback Should Be an Explicit State Machine

```text
Phase 0: v1 read/write namespace v2.
Phase 1: v2 app understands both old/new formats.
Phase 2: v2 reads new, falls back old with guards.
Phase 3: v2 exclusively writes new namespace; v1 still safe?
Phase 4: old read compatibility retired after rollback window.
```

Do not advance to Phase 4 until business/ops formally close the rollback window. Use feature flags and explicit migration states instead of editing ad-hoc environment variables that are awkward to revert.

### 14.2. When Is Dual-Write Unnecessary?

If the new namespace can safely cold-load from origin, old pods do not need to read new entries, and rollback still reads the old namespace under tested contracts, **versioned namespace + bounded warm-up** is simpler. Dual-write widens the failure surface; adopt it only when measured benefits justify it.

## 15. TTLs, Freshness, and Physical Retention Across Upgrades

An entry may carry:

```text
sourceCommittedAt
loadedAt
freshUntil
staleUntil
Redis physical TTL
```

Changing Redis TTL from 30s to 10m does not mean business rules allow 10-minute stale prices. Reading an old entry and republishing it under a 10m TTL after `freshUntil` passed extends incorrect data silently.

### 15.1. Enforce Hard Deadlines Inside Payloads

Valid cache responses must verify:

```text
currentTime < staleUntil
tenant/resource/schema/epoch valid
revision >= required minimum (if known)
endpoint policy permits stale if freshUntil passed
```

Redis TTL should cover stale-fallback retention windows without replacing `freshUntil`/`staleUntil`. Never rely on Redis key presence alone as proof of current pricing/ACL validity.

### 15.2. Sudden TTL Reductions Shift Load

Dropping TTL from 30m to 30s spikes misses and origin QPS even with a healthy Redis server. Estimate pre-upgrade:

```text
Origin QPS ~= total RPS × L1 miss ratio × L2 miss ratio
```

This is an approximation ignoring negative caching, hot-key reuse, stampedes, retries, and per-tenant skew. Validate via load tests, active origin requests, latency/queues, and safety headroom rather than relying solely on a formula.

### 15.3. Avoid Synchronized Expiration

Migrating 1 million keys in one batch can align TTLs and trigger mass expiration 10 minutes later. Add domain/workload-appropriate TTL jitter, bounded refresh, and spread warm-up; never use jitter to stretch hard business deadlines.

## 16. Negative Caching and Null Semantics During Rollout

An upgrade altering `Optional.empty()`/`null` caching introduces subtle bugs:

```text
v1:
  NOT_FOUND marker TTL = 3 seconds

v2:
  cache null values = true, TTL = 5 minutes

Source:
  record is created at t+5 seconds.

v2:
  continues returning empty from cache for minutes.
```

Test:

1. Whether confirmed origin `NOT_FOUND` is cached and for how long.
2. Redis/DB timeouts classify as `UNKNOWN`, **never cached as `NOT_FOUND`**.
3. Entity creation emits invalidation for negative markers.
4. Markers carry proper tenant/variant scopes.
5. `v1`/`v2` read legacy markers cleanly without treating them as real objects.

Never treat negative caching as a pure speed optimization. A stale empty result breaks critical workflows even without leaking data.

## 17. Revision Floors, Generations, and Stale Loaders During Upgrades

While old and new pods coexist, an old loader can fetch revision `N` before a writer commits `N+1`, then write to cache after invalidation:

```mermaid
sequenceDiagram
    participant Old as Old pod loader
    participant DB as DB source
    participant W as Writer
    participant New as New pod
    participant R as Redis
    Old->>DB: Load K -> revision 17
    DB-->>Old: Payload rev=17
    W->>DB: COMMIT revision 18
    W->>R: Publish floor=18
    New->>R: Read floor 18
    Old->>R: Try SET cache rev=17
    Note over R: Unconditional SET will resurrect stale state
```

Apply **fencing** by revision/epoch/generation at publish time. If `v1` clients lack conditional publish yet write to the new key, the rollout is not safe simply because `v2` has guards. Options:

- Restrict old apps to writing only the old namespace;
- Isolate a new namespace prior to upgrading;
- Ship compare-and-publish in a preparatory `v1` release;
- Block old client writes at Redis boundaries if architecture allows;
- Or execute a planned maintenance cutover.

### 17.1. Floor Storage Must Be Authoritative

If `knownFloor=18` lives only in a volatile Redis key lost/rolled back on failover, checking cached revision 17 can still let stale data pass. Strict endpoints need durable floors/outbox replay or authoritative checks. **A metric `detected=0` does not prove detection coverage exists.**

### 17.2. Epochs Across Origin/Database Migrations

When migrating to a fresh DB whose revision sequence resets, introduce `epoch`. Never compare epoch 2 `revision 1` numerically against epoch 1 `revision 999`; invalidate or migrate by contract rather than picking the larger integer.

### 17.3. Why a Redis Lua Test Matters

When floors and snapshots share a Redis slot, atomic compare-and-put can run via server-side Lua or appropriate CAS primitives. Test against real Redis with controlled concurrency pauses. On Redis Cluster, keys touched in one script must obey hash-slot co-location rules.

## 18. Multi-Pod Invalidation and Event Schema Compatibility

When upgrading Spring Cache adapters and event handlers together, verify:

- Do old producer/new consumer and new producer/old consumer parse `PriceChanged` identically?
- Do events include tenant/resource/variant and revision/epoch, or IDs only?
- Do old consumers also invalidate new namespaces?
- Can new consumers replay old events?
- Can duplicate or out-of-order events ever lower floors?
- Do offline pods have durable catch-up, or only Redis Pub/Sub?

### 18.1. Pub/Sub Is Not Durable Replay

Standard Redis Pub/Sub drops messages for disconnected subscribers. A pod restarting during upgrade misses invalidations and leaves stale Caffeine L1 entries. Strict freshness needs bounded TTLs/hard validity + revision guards, or durable event streams supporting replay/reconciliation.

### 18.2. Event Compatibility Is Another Schema Migration

```json
{
  "eventType": "PriceChanged",
  "eventSchemaVersion": 2,
  "tenantId": "tenant-A",
  "sku": "SKU-42",
  "priceList": "retail-vn",
  "sourceEpoch": 2,
  "revision": 18
}
```

New consumers must handle `v1` events lacking `priceList` via explicit policy or quarantine/reconciliation, never silently assuming retail. Old consumers ignoring unknown fields can misbehave if new fields alter event semantics.

### 18.3. Must Raw Data Be Purged When Only ACLs Change?

Data caches and permission-decision caches have distinct lifecycles. Role revocation must invalidate/revalidate cached `ALLOW` entries and personalized responses per revocation contracts; it does not necessarily require flushing raw invoice snapshots if authorization runs outside the data boundary. During upgrades, **never collapse domain invalidation semantics into one blanket TTL policy**.

## 19. Two-Tier Caffeine L1 and Redis L2 During Mixed-Version Rollout

In a 50% `v1` / 50% `v2` rollout:

```mermaid
flowchart LR
    LB["Load balancer"] --> P1["Pod v1: Caffeine L1 old DTO"]
    LB --> P2["Pod v2: Caffeine L1 new DTO"]
    P1 --> R1["Redis L2 shared"]
    P2 --> R1
    R1 --> DB["Database source"]
    W["Writer + events"] --> DB
    W --> F["Revision floor/invalidation"]
    F --> P1
    F --> P2
    F --> R1
```

Clarify:

1. Do old and new pods share the **same key namespace**?
2. Can old and new DTO serializers cross-read safely?
3. Are L1 hits checked for freshness/revision/tenant before returning?
4. When Redis L2 times out, may pods fall back to stale L1 per business policy?
5. Do pods `v1` and `v2` interpret events consistently?
6. Does client upgrade change load or connection behavior?
7. Does pod readiness reflect real health or merely process uptime?

### 19.1. Caffeine L1 Is JVM-Local State

Evicting Redis L2 never clears L1 across pods. During rollouts, new pods start with cold L1 while old pods hold cached entries. Aggregate hit ratios may appear normal while certain pods serve stale entries; inspect **per-pod L1 hit/miss, stale rejections, and event lag**.

### 19.2. Do Not Let L1 Undermine v2 Semantics

Suppose `v2` enforces `minRevision=18` while `v1` serves requests without checking revisions. Random load balancing causes inconsistent results for the same client. Feature rollouts require **routing/compatibility gates** or preparatory `v1` support before flipping `v2` strict rules on.

### 19.3. Caffeine Refresh Does Not Make Events Transactional

An L1 refresh can fire after a floor-update event yet load from a lagging read replica; writing into L1 without checking the floor caches stale state. Test deadlines, loader version guards, and per-key single-flight during upgrades.

## 20. Origin Capacity When Caches Are Cold: Size Before Rollout

Before changing key schemas or scaling Redis, calculate origin capacity:

```text
Baseline:
  API RPS                      = 15,000
  L1 hit                       = 50%
  Redis hit on L1 misses       = 90%
  Source QPS                   = 15,000 × 0.5 × 0.1
                               = 750 loads/s

After new namespace:
  Redis hit on L1 misses       = 0%
  Source QPS                   = 15,000 × 0.5
                               = 7,500 loads/s

Amplification                  = 10x
```

This simple example excludes retries, hot-key single-flight, background jobs, read replicas, and skewed key distributions. **Never treat this calculation as a substitute for load testing.**

### 20.1. Concurrency and Little's Law

\[
L \approx \lambda W
\]

If the origin receives 2,000 loads/s averaging 150 ms each:

```text
Expected average in-flight loads:
  2,000 × 0.15 = 300
```

With a connection pool of 80 and safe DB active query ceiling of 100, requests queue and time out. Base in-flight and QPS limits on origin capacity, not app CPU alone.

### 20.2. Warm-Up Safeguards

- Ramp canary traffic gradually by load;
- Never restart all pods simultaneously;
- Warm hot sets under quota, prioritizing keys with real traffic;
- Pair per-key single-flight with global limits on distinct-key loaders;
- Add TTL jitter to avoid aligned expiry;
- Enforce retry budgets, circuit breakers, and load shedding;
- Retain the old namespace during rollback windows when safe;
- Monitor per-pod DB p99/pool wait, Redis memory/latency, and origin QPS.

### 20.3. Safety Margin

The origin DB handles normal production traffic alongside warm-up; warm-up quotas must draw only from **verified headroom** and pause automatically as origin latency/pool waits climb. Never pre-load entire tables in the background merely because a cache region renamed.

## 21. Pre-Upgrade Test Suite: Not a Single `PING` Smoke Test

Layer tests by purpose:

| Level | Environment | Must Prove |
| --- | --- | --- |
| Unit | Fake clocks/cache abstractions | Keys, freshness, version/tenant policies |
| Redis integration | Real Redis via Testcontainers | Serialization, TTLs, connections, Lua, commands |
| Mixed-version contract | V1 writer/V2 reader and vice versa | Wire/read compatibility and rollback |
| Spring component | Spring-managed proxies/`CacheManager` | `@Cacheable`/`@CacheEvict`/auth boundaries work |
| Multi-pod + events | ≥2 independent L1s, Redis L2, outbox | Missed/out-of-order events and version guards |
| Topology | Matching Sentinel/Cluster/replica setup | Failover, redirects, replication lag, TLS/ACL |
| Load/fault | Dedicated fault injection, realistic traffic | Latency, capacity, recovery, bounded fallbacks |
| Production canary | Live traffic, guardrails | User and origin impact under rollout |

A standalone Redis Testcontainers run **does not** prove Sentinel failover or Cluster hash slots. A mocked `RedisTemplate` test **does not** prove serialization/TTLs on real Redis.

### 21.1. Record Pre-Change Baselines

Minimum metrics:

```text
API p50/p95/p99 and error/timeout
Caffeine L1 hit/miss, size, evictions per pod
Redis L2 hit/miss, command latency, pool wait
Source DB QPS, p99 query time, pool wait, active loads
Serializer/decode error rate
Cache version mismatch detected/rejected/served
Stale age, invalidation lag, revision floor propagation
Outbox oldest pending age, consumer health
Memory used/maxmemory, fragmentation, eviction, replica lag
Retry amplification, circuit states, source rejected loads
```

Never rename metrics/labels simultaneously without bridges/dashboards, or before/after comparisons break.

### 21.2. Old/New Byte Fixtures

While `v1` runs in production, generate **synthetic fixtures from the real `v1` serializer**:

```text
V1 writes synthetic old value
V2 decodes old value correctly, or intentionally misses safely
V2 writes new value
V1 decodes new value if rollback/coexistence requires
Unknown schema does not silently become valid empty/default object
```

Never build test fixtures from raw production payloads containing PII without approved data-sanitization controls.

## 22. Testcontainers: Proving Redis Behavior with Dynamic Hosts/Ports

Example integration test skeleton using JUnit 5, Spring Boot 3.x, and standalone Redis:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;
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

@Testcontainers
@SpringBootTest
class RedisUpgradeIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProps(DynamicPropertyRegistry props) {
        props.add("spring.data.redis.host", REDIS::getHost);
        props.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate redis;

    @Test
    void readsDataAndPreservesExpiration() {
        String key = "it:upgrade:" + UUID.randomUUID();
        try {
            redis.opsForValue().set(key, "revision=18",
                Duration.ofSeconds(30));
            assertEquals("revision=18", redis.opsForValue().get(key));
            Long remaining = redis.getExpire(key);
            assertNotNull(remaining);
            assertTrue(remaining > 0 && remaining <= 30);
        } finally {
            redis.delete(key);
        }
    }
}
```

This is a **smoke/integration skeleton**, not upgrade compatibility verification. Pin/approve container image tags; real upgrade verification requires matrices across old/new Redis servers/clients, serializers, cache managers, and matching topologies. `@SpringBootTest` needs a Spring Boot configuration to discover. This test requires Docker/container runtime support; if unavailable in CI, report the suite blocked rather than swapping in mocks and claiming passes.

### 22.1. Do Not Test Millisecond-Exact Redis TTLs

Redis TTLs follow the Redis server clock and real scheduling. Unit-test business deadlines with `Clock.fixed`; integration tests confirm keys expire and become absent within generous tolerance bounds. Never use `Thread.sleep(TTL)` to assert exact boundary timing.

### 22.2. Never Share Test Containers with Production

Bind host/port via `getHost()`/`getMappedPort()`, isolate key namespaces, and clean up only test-owned keys. Never call `FLUSHALL` unless guaranteed the instance is ephemeral test-only; a miswired property could target staging/prod.

### 22.3. Test Context/Cache Lifecycle

Spring `TestContext` can cache and reuse `ApplicationContext` across test classes. Stopping a per-class container after class A while class B reuses the context leaves connection factories pointing at closed ports. Use suite-scoped singleton containers or `@DirtiesContext`/context isolation appropriately; **`@DirtiesContext` does not clear Redis keys**.

## 23. Mandatory Test Matrix for Schema/Key Migrations

| Test Case | Input | Expected |
| --- | --- | --- |
| V1 read V1 | Old bytes | Baseline pass |
| V2 read V1 | Old bytes | Decodes compatibly or safe miss |
| V1 read V2 | New bytes | Passes if coexistence/rollback required |
| V2 read V2 | New bytes | Passes |
| Key migration | Same tenant/resource/variant | V2 reads exact object, zero cross-tenant |
| Mismatched tenant | Cached tenant B value, caller A | Reject without deserializing payload |
| Old stale entry | Old rev 17, floor 18 | Reject/refresh, never promote |
| Old hard age expired | TTL active yet `staleUntil` passed | Never serve |
| Decode corruption | Malformed JSON/JDK payload | Safe invalidation/fallback, metric |
| Null marker | Old `NOT_FOUND`, newly created record | Correct revalidation/invalidation |
| Dual-write partial fail | Old write OK, new write fails | Never assume two namespaces atomic |
| Rollback after new put | V1 reader after `v2` traffic | Operates via documented path |
| Event v1/v2 | Old/new event consumers | Correct tenant/variant/revision handling |
| Late loader | Writes `rev17` after `floor18` | Conditional write rejects |

### 23.1. Contract Tests Should Run Against Both Code Versions

Do not mock the old serializer using arbitrary handwritten JSON; when possible, capture fixtures produced by **actual `v1` code**. Subtle byte-level differences may never appear in DTO equality tests unless traffic passes over the real Redis protocol.

### 23.2. Choose Explicit Fallback Semantics Over Catch-Alls

```text
Old payload decode failure:
  -> classify serialization error
  -> do not cache error as NOT_FOUND
  -> load source with admission control
  -> optionally write new namespace atomically

Old payload valid but older than required revision:
  -> reject candidate
  -> not an authorized stale response in strict mode
```

Catching every exception and returning `null` makes a broken upgrade look like a simple miss spike, masking serializer defects. Separate counters for decode errors and origin fallbacks.

## 24. Concurrency and Distributed Fault Testing During Upgrades

Typical race scenario:

```text
Given:
  Old pod has L1 rev=17.
  New pod prepares L2 v3 with rev=17.
  Writer commits rev=18 and publishes floor=18.
  Old loader still finishing a request for rev=17.

When:
  Event rev=18 is delayed to one pod.
  Old loader attempts to fill L2.
  New pod reads with minRevision=18.

Then:
  No accepted publish of rev=17 in protected namespace.
  New pod does not serve rev=17.
  Old pod must obey compatible or isolated policy.
  Metrics record detected/rejected, not fake stale served.
```

### 24.1. Force Races Deterministic Using Barriers/Latches

Never run 50 random iterations hoping a race shows up and declare safety if none occurred. Pause the origin loader deterministically, confirm writer commit/floor update, then resume the old loader and assert final state and responses.

### 24.2. Test Truly Independent Multi-Pod Behavior

If tests A and B share one Caffeine instance in a single JVM, they do not verify pod-level invalidation. Use two separate Spring contexts with distinct L1 caches or two separate processes/Testcontainers instances matching production topology fidelity.

### 24.3. Redis Client Timeouts Are Ambiguous Writes

A `SET`/`INCR` timing out never proves Redis skipped execution. When upgrading clients and retry rules, test idempotency and recovery on side-effecting operations. Retrying `GET` within deadlines may be acceptable; quota/lock/order mutations demand stricter designs.

### 24.4. Test Fallbacks by Domain

Public catalogs may serve stale within hard deadlines on Redis failure; checkout must never commit stale prices; authorization must never bypass checks on policy timeouts. Post-upgrade tests validate **response semantics**, not merely HTTP 200 uptime.

## 25. Shadow Reads and Dual-Read Verification Before Cutover

Risk-reduction pattern: keep production `v1` as the authoritative response path while running `v2` decoder/read checks in **shadow** mode without altering user responses.

```mermaid
flowchart LR
    R["Request"] --> A["Active v1 response path"]
    R --> B["Shadow v2 verifier (bounded)"]
    A --> RESP["Client response"]
    B --> CMP["Compare schema, tenant, revision, fields"]
    CMP --> M["Shadow mismatch metrics"]
```

Guidelines:

- Shadow paths must be read-only or write only to controlled test/new namespaces; never trigger double charges/side effects.
- Enforce dedicated QPS/concurrency/time budgets so origin loads never multiply dangerously.
- Never log raw PII or tokens during payload comparisons.
- Exclude volatile real-time timestamps (like `lastViewedAt`) unless contracts mandate exact equality.
- When origins mutate between two reads, differences may reflect timing rather than decoder bugs; compare at matching revision/epoch/snapshot.

### 25.1. Shadow Sampling Is Not a Strict Correctness Guarantee

Shadowing 1% of traffic with zero mismatches does not prove 100% key compatibility. Combine contract fixtures, deterministic integration suites, and serve-time validation. Shadowing adds live-traffic evidence rather than replacing strict read checks.

### 25.2. Avoid Double-Counting Retries

One user request may perform multiple L1/L2 lookups or retries; separate `candidate_checks_total`, `shadow_compares_total`, and `final_responses_total`. A stale candidate rejected before responding does not mean "a user received stale data."

## 26. Canaries and Progressive Rollouts: Go/No-Go Gates

Rollouts should progress through concrete checkpoints:

```text
1. Preflight + tested backups/restore
2. Development Testcontainers old/new matrix
3. Staging topology/fault/load tests
4. Production shadow / read compatibility observations
5. Canary app 1% traffic
6. Canary app 5–10% traffic
7. Expand gradually while checking SLO/DB load
8. Finish cutover only after rollback window decision
```

Percentages are **examples only**, not universal thresholds; step speed and criteria depend on SLOs, capacity, traffic windows, and TTL/event propagation periods. A canary seeing different hot keys than the wider fleet is not fully representative.

### 26.1. Gates Must Look Beyond HTTP Error Rates

| Gate | Example Signals |
| --- | --- |
| Correctness | Known-bad served, cross-tenant mismatch, wrong schema/value |
| Compatibility | Decode failures, old/new read mismatches, new namespace writes |
| Freshness | Rejected mismatches, stale age, event lag, floor validity |
| Performance | API p95/p99, Redis command latency, origin QPS |
| Capacity | DB pool wait, Redis memory/eviction, connection pool saturation |
| Stability | Retry amplification, circuit breakers, reconnect loops |
| Observability | Metric/scrape coverage and baseline comparability |

If a strict endpoint serves a known-bad version or leaks cross-tenant data, **halt the rollout and declare an incident immediately** rather than waiting for statistical percentages.

### 26.2. Hold Windows Must Span Real Lifecycles

With a 30-minute TTL, holding a canary for 2 minutes misses expiration storms. If outbox propagation lags at peak hours, off-peak testing misses bottlenecks. Size hold windows to cover meaningful operational cycles.

### 26.3. Canaries Must Not Exhaust DB Headroom

If a new namespace is cold, even 1% canary traffic on hot keys/tenants can fire heavy origin queries. Enable admission caps/quotas and circuit breakers **before** starting the canary rather than scrambling after the DB saturates.

## 27. Separating Infrastructure Rollouts from Application Rollouts

Redis server upgrades and app/library upgrades can be staged independently:

```text
Phase A: Application clients support both old/new Redis versions.
Phase B: Redis server/topology upgrade with old app compatibility.
Phase C: Enable new cache schema/behavior behind flags.
Phase D: Roll application v2 gradually.
Phase E: Retire compatibility after rollback window.
```

This is a **reference strategy**, not always applicable depending on vendor rules and Spring Data/client compatibility. Its value lies in isolating change variables for faster root cause analysis.

### 27.1. Never Change Everything Simultaneously Without Cause

A single change bumping Redis server, client driver, serializer, TTL, key prefix, topology, and metrics introduces too many variables; when a canary fails, pinpointing cause is slow. Split revertible steps whenever compatibility permits without dragging risk windows out excessively.

### 27.2. Mixed Server Version Windows

During Sentinel/Cluster rolling upgrades, old and new Redis nodes coexist temporarily if supported by the vendor. Verify protocol/replication/persistence compatibility against exact release notes; **never assume an older Redis server can load RDB/AOF files written by a newer Redis server on downgrade**.

### 27.3. Blue/Green Redis Namespaces ≠ Blue/Green Redis Clusters

Adding `cache:v3` inside an existing Redis cluster isolates keys only, not server availability or eviction pressure; spinning up a separate Redis cluster isolates infrastructure yet requires migration/routing, networking, ACLs, consistency, and origin reconciliation. Never conflate the two in runbooks.

## 28. Rollback: Define Points of No Return Before Deploying

A strong rollback plan specifies **what can revert**, **what new data has already been written**, and **where forward fixes are required**.

### 28.1. Four Rollback Layers

| Layer | Possible Rollback | Pitfalls |
| --- | --- | --- |
| App image | Route traffic back to `v1` pods | `v1` cannot parse new JSON/schema |
| Cache schema/key | Switch read preference back to old namespace | Old namespace went stale, missed invalidations |
| Redis server image | Downgrade server version | RDB/AOF/replication formats incompatible backward |
| Topology/security | Revert endpoints/ACLs/traffic | Old clients fail primary discovery or new certs |

### 28.2. Never Cut Over When Rollback Exists Only on Paper

Run a staging **rollback rehearsal** featuring real old/new data and event lag:

```text
V1 writes old namespace.
V2 starts and reads old.
V2 publishes new-format/new-namespace data.
V2 rollout reaches mixed traffic.
Rollback traffic to V1.
V1 continues reading/writing correctly.
No known-bad data served and origin remains within capacity.
```

If `v1` cannot read the new format on a shared key, reverting images keeps failing. True rollback then requires **restoring/re-isolating key namespaces or formats**, not just `kubectl rollout undo`.

### 28.3. Three Conditions for Safe Rollback

1. **Reader compatibility:** old app understands or stays isolated from new cache formats without silent corruption.
2. **Freshness compatibility:** old namespaces are not stale from missed invalidations while new apps ran.
3. **Capacity:** old apps restart with cold L1 and old Redis namespaces may be cold; DB handles the fallback surge.

If any condition fails, design a **forward fix** or safe maintenance mode rather than forcing an unsafe rollback.

### 28.4. Never Roll Back Redis Servers by Blindly Restoring Old Snapshots

Restoring a pre-change RDB/AOF snapshot **loses newer writes**. For purely disposable cache entries, rebuilding from authoritative DBs may work; for sessions, locks, idempotency, streams/queues, or revision floors, snapshot rollbacks break correctness. Classify every namespace and plan reconciliation beforehand.

### 28.5. Feature Flags Need Explicit Semantics

```text
cache.read.newNamespace = true/false
cache.fallback.oldNamespace = true/false
cache.write.newNamespace = true/false
cache.write.oldNamespace = true/false
cache.enforce.minRevision = always true for strict endpoints
```

Never offer a kill switch disabling `minRevision` or tenant auth just to rescue throughput. **Flags govern access patterns, never business invariants.**

## 29. Upgrade Observability: Measure "Correct" Before "Fast"

Compare old and new traffic across explicit categories:

| Group | Metrics | What Degradation Signals |
| --- | --- | --- |
| API | p50/p95/p99, timeouts/errors, response outcomes | User impact |
| Cache | L1/L2 hits, misses, evictions, loads/refreshes | Performance/cache dynamics |
| Compatibility | Decode failures, schema/key fallbacks, old-reader errors | Wire/schema mismatch |
| Correctness | Version mismatches detected/rejected/served, tenant mismatches | Stale/broken boundaries |
| Freshness | Served snapshot age, invalidation lag, `minRevision` breaches | Unpropagated updates |
| Origin | DB QPS, p99, pool wait, active loads | Cold-cache amplification |
| Redis | Command p95/p99, timeouts, memory, evictions, blocked clients | Server/client saturation |
| Topology | Replica lag, failovers, cluster slot health, reconnects | Distributed instability |
| Events | Outbox backlog/oldest age, replay duplicates | Delayed invalidations |
| Operations | Canary %, version split, rollback flag state | Actual deployment state |

### 29.1. Separate Failures from Intended Fallbacks

Example:

```text
V3 cache decode failure:                 120 events
V2 fallback read successfully:          120 events
Cache candidates rejected as too old:    17 events
Requests served with known-bad version:   0 events
Origin extra loads:                     100 requests
```

Controlled fallback on a decoder error **may prevent serving stale data**, yet still inflates origin load and marks rollout incomplete. Track `decode_failure`, `fallback`, `candidate_rejected`, and `response_served` separately.

### 29.2. Do Not Wait for Histograms on Critical Defects

If one checkout order commits on a known-bad cached price or one response exposes another tenant's record, that is an immediate correctness/security incident. A single occurrence halts the canary per policy—never average it away across fleet error rates.

### 29.3. Metric Coverage Can Vanish During Library Upgrades

Upgrading Micrometer/Actuator exporters can alter metric names or labels. If canary charts read zero errors because **the metric stopped emitting**, never conclude the upgrade is healthy. Verify:

```text
up/scrape health
metrics names/labels actually exported
requests counted on old and new pods
trace sampling coverage
alert queries still select both versions
```

### 29.4. Use Bounded Dimensions

```text
service = "catalog-api"
app_version = "v1" | "v2"
cache_region = "price-display" | "catalog"
tier = "l1" | "l2"
outcome = "hit" | "miss" | "error" | "rejected"
verification = "known_floor" | "source_probe"
```

Avoid per-SKU, per-tenantId, full Redis key, or bearer-token metric labels. Investigate single-key issues via access-controlled traces/logs with sampling and retention instead of spawning millions of time series.

## 30. Illustrative Prometheus/PromQL Canary Gates

Assumed exporter metrics:

```text
cache_decode_failures_total{app_version,region}
cache_response_total{app_version,domain,result}
cache_version_mismatch_served_total{app_version,domain}
cache_migration_fallback_total{app_version,from_schema}
source_load_total{app_version,dependency}
http_server_requests_seconds_bucket{app_version,le}
```

These are **custom/illustrative names**, not guaranteed Spring Boot defaults. Verify exact exporter metrics prior to alerting.

### 30.1. Serializer Errors Relative to v2 Traffic

```promql
sum(rate(cache_decode_failures_total{
  app_version="v2"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    app_version="v2"
  }[5m])),
  1e-9
)
```

The denominator counts **response attempts** and the numerator counts **decode failure events**; one response might fail decoding multiple times. This measures "decode failures per response attempt," not strictly request-failure probability. Measure request-level error ratios explicitly if needed.

### 30.2. Known-Bad Served on Strict Endpoints

```promql
sum(increase(cache_version_mismatch_served_total{
  app_version="v2",
  domain="checkout"
}[5m])) > 0
```

At low volume, scrape intervals can miss sparse events; rely on durable protected audit/event logs for critical correctness incidents. Zero counter increment alone never guarantees defect absence.

### 30.3. API p99 Latency by Version

Assuming the exporter emits `http_server_requests_seconds_bucket` with `app_version`:

```promql
histogram_quantile(
  0.99,
  sum by (app_version, le) (
    rate(http_server_requests_seconds_bucket[10m])
  )
)
```

P99 demands sufficient samples; a 1% canary with sparse samples or skewed traffic mix distorts comparisons. Compare within matching endpoint/tenant/region classes.

### 30.4. Origin Load Growth During Cold-Cache

```promql
sum(rate(source_load_total{
  dependency="pricing-db"
}[5m]))
```

Track both **total QPS** and per-version loads. For shared DBs serving external callers, capping `v2` alone never proves aggregate DB headroom remains safe.

## 31. Security and Compliance During Cache Upgrades

Upgrades can introduce data leaks with zero change to latency charts.

### 31.1. Redis ACL/TLS/Certificate Rotation

When migrating from plaintext to TLS or rotating credentials:

- Test client truststores, hostname verification, and SNI where applicable;
- Ensure valid certs across all coexisting old and new pods;
- Never log Redis passwords or URLs embedding secrets;
- Stage credential rotations to prevent mass reconnect storms;
- Test Redis ACL command/key scopes, especially Lua/`SCAN`/`FLUSH`/management commands.

Never assume traffic is encrypted merely because Redis lives in a private subnet.

### 31.2. Tenant Isolation When Changing Key Formats

```text
Old: product:SKU-42
New: product:tenant-A:SKU-42:currency-VND
```

Adding tenant scopes to the new schema does not make falling back to an unscoped old key safe if it leaks tenant B's data. Dual-read legacy keys only when tenant/origin scope is provably verified, or **disable fallback** for sensitive data. Never trade tenant isolation for cache hit rates.

### 31.3. Authorization Must Run on Cache Hits

Spring `@Cacheable` short-circuits method execution on hits. If permission checks sit inside cached methods, AOP/proxy/annotation shifts can silently bypass security. Place authorization outside cached loaders and test cache `HIT`s after revocations and across tenants—not misses alone.

### 31.4. Data Minimization

Switching serializers can accidentally serialize private JPA entity fields. Enforce explicit DTO allowlists, schema reviews, zero raw payload logging, and audits of backups/Redis snapshots/heap dumps for sensitive retention. Ephemeral caches do not waive privacy/deletion obligations.

### 31.5. Permissions Do Not Automatically Follow Data TTLs

A fresh cached invoice revision does not guarantee cached `ALLOW` grants remain valid. Role/membership revocations carry dedicated revisions/epochs/SLOs. During IAM outages, strict endpoints must not trust expired `ALLOW` entries indefinitely just because Redis still holds them.

## 32. Resilience: When Both Redis and the Origin Slow Down

Suppose a client upgrade raises Redis command latency from 5 ms to 300 ms while DB p99 sits at 700 ms. Naive "fall back to DB on Redis timeout" amplifies traffic:

```text
RPS                              8,000
L1 hit fraction                  25%
Normal Redis hit on L1 miss      90%
Normal source QPS                8,000 × 0.75 × 0.10 = 600/s
Redis bypass source QPS          8,000 × 0.75 = 6,000/s
Source amplification             10x
```

If safe DB capacity is 1,200 loads/s, unbounded fallback collapses the DB. Enforce **origin admission caps**, bounded stale fallback, and overall request deadlines.

### 32.1. Test Timeout Budgets

```text
requestDeadline = 700ms
redisBudget = 100ms
sourceBudget = remaining after Redis + response reserve
sourceBulkhead = bounded
queueWait = bounded and counted against deadline
```

Never configure a 500 ms Redis timeout plus an 800 ms DB timeout expecting a 700 ms API SLA to hold. Child timeouts must fit inside the parent deadline, with matching server/driver timeouts rather than merely canceling caller `Future`s.

### 32.2. Protect the Origin During Rollback

App rollbacks restart L1 caches fleet-wide while `v2`/`v3` Redis namespaces may go cold; DBs and outboxes absorb heavy surges. Traffic shaping, origin caps, and load shedding often matter more during emergencies than racing pods back to older images.

### 32.3. Readiness/Liveness During Cache Outages

Never fail Kubernetes liveness probes simply because Redis slows down, triggering fleet-wide pod restarts that destroy all Caffeine L1 caches. Readiness governs degraded serving readiness; liveness monitors process liveness. Test probes under Redis failure.

## 33. Execute Infrastructure Upgrades via Verified Rollback Procedures, Not Luck

Change plans should document:

```text
Change ID / owner / approvers
Current Redis server and topology
Target Redis server and topology
Current and target client/framework versions
Current and target key/serializer/TTL semantics
Compatibility matrix and test evidence
Expected cache miss/source QPS impact
SLO / gates / alert owners
Rollout stages and exact switch conditions
Rollback states, compatibility window, capacity plan
Backups and restore test evidence
Security/credential rotation plan
Communication and incident escalation path
```

### 33.1. Before the Change Window

1. Snapshot baseline metrics and current runbooks.
2. Validate backups/restore in an isolated environment; test post-restore read compatibility.
3. Verify clients interoperate with both old and new server versions per support matrices.
4. Validate TTLs, codecs, key schemas, and mixed-version behavior.
5. Verify DB safe QPS/headroom and cap cold-load rates.
6. Confirm feature flags/traffic controls actually respond dynamically when needed.
7. Mark points beyond which servers/formats cannot roll back without restore/reconciliation.

### 33.2. During the Change Window

1. Open a small canary, comparing old/new metrics on matching endpoints/workloads.
2. Watch Redis/DB p99 and saturation before raising traffic weights.
3. Check serializer errors, version mismatches, stale served rates, and security invariants.
4. Verify event propagation under live writes, not reads alone.
5. During failovers/reshards, monitor cluster health/replica lag/circuit breakers/reconnects.
6. Pause or roll back at the first tripped gate rather than waiting for broad failures.

### 33.3. After the Upgrade

1. Observe through multiple full TTL/refresh/write workload cycles.
2. Preserve old/new compatibility throughout the scheduled rollback window.
3. Once stable, retire old keys with selective cleanup and origin budgets.
4. Update runbooks, dashboards, incident notes, and dependency manifests.
5. Record rollback window closure before purging any old namespaces.

## 34. Concise Decision-Driven Runbook

```mermaid
flowchart TD
    A["Canary / production upgrade"] --> B{"Known-bad data served / tenant leak?"}
    B -->|Yes| I["STOP rollout + security/correctness incident"]
    B -->|No| C{"API/DB/Redis SLO regressed?"}
    C -->|No| D{"Metrics coverage and compatibility verified?"}
    C -->|Yes| E["Pause traffic increase, activate source protection"]
    E --> F{"Rollback compatibility proven?"}
    F -->|Yes| G["Rollback app flags/images and validate"]
    F -->|No| H["Controlled forward fix / degraded safe mode"]
    D -->|Yes| J["Continue staged rollout"]
    D -->|No| K["Pause: verification blind spot"]
    G --> L["Re-check correctness + source load"]
    H --> L
```

### 34.1. When Decode Errors Spike

```text
Check:
  exact region/key schema
  raw stored format (synthetic/sample protected)
  serializer class and Java DTO version
  old/new writer/reader traffic
  whether errors are mapped to cache misses
  source QPS increase

Action:
  pause canary
  switch to validated dual-reader/new namespace
  keep source load bounded
  do not flush all Redis keys blindly
```

### 34.2. When Redis Latency/Connection Errors Spike

```text
Check:
  TLS/ACL/cert/connection factory
  driver retry/pool/acquisition timeouts
  Redis server latency/CPU/memory/eviction
  Cluster MOVED/ASK and topology refresh
  failover/replica lag
  network proxy/AZ congestion

Action:
  stop rollout
  respect request/source budgets
  lower new traffic, allow recovery
  rollback if compatibility-safe
```

### 34.3. When Stale Data Rises

```text
Check:
  outbox oldest pending age, missed events
  L1 per-pod stale candidates
  Redis L2 revision/epoch/floor
  read replica lag
  late loader conditional writes
  TTL/freshUntil/staleUntil migration

Action:
  enforce minRevision and hard validity
  reconcile durable events/floor
  avoid rollback to stale namespace blindly
```

### 34.4. Incident Closure Criteria

Never wait solely for green Redis `PING`. Confirm mixed old/new read paths behave properly, zero known-bad user responses occur, origin QPS/p99 return safely, regions hold steady across TTL cycles, and telemetry stays operational post-change.

## 35. Game Day: Simultaneous Serializer Change and Redis Failover

Controlled drill in a staging/test cluster:

### 35.1. Illustrative Scenario

```text
Traffic                      = 8,000 req/s
Spring pods                  = 16
Caffeine L1 hit              = 45%
Redis L2 hit on L1 misses    = 88%
DB safe source loads         = 900 loads/s
Redis deployment             = Sentinel primary + replica

v1:
  cache region = priceV2
  serializer = legacy

v2:
  cache region = priceV3
  serializer = versioned JSON
  dual-reader enabled for approved old payloads
```

Numbers model the exercise, not default sizing. Normal origin load is approximately:

```text
8,000 × (1 - 0.45) × (1 - 0.88)
= 528 loads/s
```

### 35.2. Baseline Stage

1. Seed simulated pricing for two tenants sharing SKUs under separate price lists.
2. Populate `v1` entries and verify the `v2` dual-reader decodes scopes accurately.
3. Capture baseline API p99, Redis command latency, DB QPS, hit rates, origin loads, and event lag.
4. Rehearse `v2→v1` rollback after `v2` writes new payloads.
5. Verify strict checkout rejects stale prices even on L1/L2 hits.

### 35.3. Enable 5% Canary

```text
Start v2 app with readNew=true,
fallbackOld=true,
writeNew=true,
writeOld=false.

Observe:
  new namespace miss rate and DB load
  old schema fallbacks and decode errors
  source QPS / p99 / pool wait
  correctness counters and verification coverage
```

Do not ramp to 25% simply because `http_5xx=0`; silent decode errors converted into misses may already be saturating the origin slowly.

### 35.4. Fault Injection: Redis Primary Changes While Replica Lags

```text
t0: DB primary commits price revision 52.
t1: Redis floor/entry revision 52 exists on old primary.
t2: Replica lag is injected or observed.
t3: Sentinel promotes replica (in test topology).
t4: Redis GET returns old revision 51 or floor unknown.
t5: Old loader tries to publish 51 into v3.
```

Checks:

- Strict readers never accept `revision 51` when origin/callers require 52.
- Authoritative origin checks/floors stay trustworthy; if floor vanishes, report unknown and fail closed on strict paths.
- Conditional writes reject stale-loader publishes when floor/generation authority holds.
- Drivers reconnect within deadlines without triggering retry storms.
- Redis/DB loads stay within safe capacity despite higher misses.

If `v1` lacks conditional publishing, verify **write-namespace isolation** stops `v1` from writing into `v3` keys.

### 35.5. Fault Injection: New Decoder Encounters Invalid Old Payload

```text
V1 stores:
  InvoicePrice with a missing currency field.

V2 expects:
  currency mandatory.

Expected:
  Decode classified as schema incompatibility;
  no implicit currency default that changes business meaning;
  safe fallback/source verification;
  no cross-tenant response or known-bad served.
```

Spiking `decode_failures` is a compatibility failure requiring investigation even when origin fallback yields HTTP 200.

### 35.6. Rollback Drill

1. Halt `v2` traffic expansion.
2. Flip read flags to verified old-compatible mode.
3. Route back to `v1` images **only when** confirmed `v1` cannot misread `v3` keys.
4. Retain `v3` data if useful for forward fixes; never run `FLUSHALL`.
5. Reconcile outbox/revision floors before re-admitting `v1` strict readers.
6. Bounce L1 gradually while keeping origin bulkheads and warm-up quotas intact.
7. Verify post-rollback p99, DB QPS, known-bad served, and policy compliance.

### 35.7. Game-Day FAIL Conditions

```text
FAIL if:
  Cross-tenant data exposed;
  Known-bad checkout price committed;
  v1 cannot rollback after v2 writes despite documented plan;
  L1/Redis revived older revision after invalidation;
  Redis failover causes uncontrolled source load;
  Client retry loop exceeds request deadline;
  Auth/security boundary is bypassed on cache HIT;
  Event backlog/floor loss is hidden by green hit ratio;
  Degraded hard stale bound is exceeded;
  No safe way to stop rollout or isolate affected region.
```

**A deployment showing zero 5xxs while overloading the origin DB or returning wrong prices is still a FAIL.**

## 36. Practice Planning an Upgrade for a Live System

### 36.1. Problem Statement

You own the catalog API for a B2B platform:

```text
Current:
  24 Spring Boot pods, Caffeine L1, Redis Cluster L2
  Redis L2 stores JSON PriceSnapshot schemaVersion=2
  Key = price:v2:tenant:sku (missing currency)
  TTL = 15 minutes
  Invalidation via Redis Pub/Sub
  DB origin p99 ~ 120ms; safe source QPS = 1,200

Target:
  Spring Boot / Redis client security updates
  Redis server maintenance/rolling upgrade
  PriceSnapshot schemaVersion=3 adds currency and sourceRevision
  Key = price:v3:tenant:sku:currency
  Invalidation via durable outbox/consumer
```

Your task is designing a plan that **prevents cross-currency cache mix-ups**, bounds cold origin loads, ensures event delivery across pod restarts, and permits clean rollback on faults.

### 36.2. Decomposition by Change Layer

1. **Client/library:** bump BOM/clients in a preparatory release while retaining serializer/key schemas where feasible; verify timeouts/reconnects/metrics.
2. **Redis server/topology:** follow vendor-supported rolling paths and validate Cluster slots/replicas/failover.
3. **Schema/keys:** introduce `price:v3` carrying currency and revision/epoch guards.
4. **Events:** publish dual-schema outbox events or ensure new consumers process both old and new events during coexistence.
5. **Warm-up:** prewarm hot SKU/tenant/currency combinations based on real traffic within admission QPS caps.
6. **Traffic:** gradually canary `v2`, monitoring both correctness and latency.
7. **Rollback:** preserve `v2` namespaces and compatible readers inside the window; never roll back onto unscoped prices where currency cannot be verified.

### 36.3. Why Can't Old Currency-Less Keys Serve Arbitrary Fallbacks?

If `v2` key `price:v2:tenant-A:SKU-42` stores a `VND` price while a `v3` caller asks for `USD`, key syntax alone cannot identify currency. Falling back blindly creates **cross-currency data corruption**. Migrate legacy entries only when currency is independently confirmed for that tenant; otherwise load from origin.

### 36.4. Cold-Cache Math

Given:

```text
Traffic                 = 10,000 req/s
L1 hit                  = 40%
L2 hit normal           = 90% on L1 misses
Safe source QPS         = 1,200

Normal source QPS:
  10,000 × 0.60 × 0.10 = 600/s

Cold v3 L2:
  10,000 × 0.60 = 6,000/s

Required source protection:
  must bound accepted source work under safe capacity,
  while accounting for other workloads/retries.
```

If 1,200 represents **total DB capacity**, warm-up cannot claim all 1,200 while other apps share the DB. Enforce real headroom, rate limits, bulkheads, and degraded policies.

### 36.5. Change-Review Deliverables

```text
1. Baseline and target dependency/Redis manifest
2. Old/new reader-writer compatibility table
3. Migration flags and namespace lifecycle
4. Data-freshness/tenant/currency invariants
5. Test matrix (standalone + Cluster + multi-pod)
6. Canary metrics, thresholds and hold durations
7. Source QPS capacity / warm-up budget
8. Tested rollback with v3 writes and old app
9. Security/TLS/ACL plans and credentials handling
10. Incident/runbook owners and operational sign-off
```

### 36.6. Success Criteria

| Area | Criteria |
| --- | --- |
| Data correctness | Accurate tenant/SKU/currency/revision; zero strict known-bad served |
| Schema | New readers parse valid legacy entries per contract; old apps do not crash on rollback |
| Cache lifecycle | TTL/`freshUntil`/`staleUntil` never extended erroneously |
| Invalidation | Durable events/catch-up; duplicate/out-of-order events never lower versions |
| Infrastructure | Safe Cluster redirects and node restarts |
| Origin | DB QPS/concurrency stay within budget even cold |
| Security | Valid ACL/TLS, zero secret/PII leaks, authz enforced on every protected HIT |
| Observability | Mismatches, coverage, latency, and DB load tracked throughout canary |
| Rollback | Rehearsed pass; non-rollbackable thresholds documented |

## 37. Common Misconceptions During Cache Upgrades

| Misconception | Why It Fails | What to Do Instead |
| --- | --- | --- |
| "Redis `PONG` means upgrade succeeded." | Ignores formats, TTLs, correctness | Test real reads/writes/canaries |
| "Caches can be flushed, so skip planning." | Miss storms overload origins | Calculate origin headroom, cap warm-up/rates |
| "Every Redis key is disposable cache." | Holds sessions/idempotency/locks/queues | Inventory namespace semantics |
| "Image rollback rolls back cache formats." | New bytes/keys may be unreadable | Test old-after-new writes |
| "New reader reading new values is enough." | Mixed versions read cross-wise | Test all 4 writer-reader directions |
| "Spring Boot BOM bumps only library strings." | Shifts `CacheManager` defaults/AOP | Run provider integration tests |
| "`@Cacheable` method body always runs." | Hits short-circuit method bodies | Separate auth/freshness boundaries |
| "One Redis `CacheManager` handles L1+L2 automatically." | Multi-tier requires explicit adapters | Test the real read/write path |
| "100% Caffeine hit means data is fresh." | Stats ignore origin revisions | Track revision/age/read outcome metrics |
| "JSON decoding succeeded means field meanings match." | Currency/enum/default semantics shift | Test schema evolution |
| "Renaming a namespace has zero impact." | New keys start cold, spiking DB QPS | Progressive warm-up / origin quotas |
| "Dual-write is atomic across keys/DB." | Partial failures and races occur | Use revision guards, outboxes, retries |
| "Any legacy key works in dual-read." | Old keys may lack tenant/currency scope | Validate scope/schema/floor |
| "Copying old value with `loadedAt=now` makes it fresh." | Stretches hard stale boundaries | Preserve original timestamps |
| "Redis physical TTL equals business expiration." | Promos/permissions enforce hard deadlines | Validate policy metadata |
| "Known `floor=18` proves origin latest is 18." | Revision 19 events may still be in flight | Track evidence levels and coverage |
| "Cached `ALLOW` with active TTL means valid access." | Policy revisions evolve independently | Enforce auth boundaries/revocation contracts |
| "Redis `DEL` clears every pod's cache." | Caffeine L1 lives per JVM | Per-pod invalidation / version guards |
| "Pub/Sub buffers events for offline pods." | Lacks durable replay | Use outboxes/streams/reconciliation |
| "Old loaders cannot overwrite new values." | Unconditional `SET` races | Use atomic compare-and-publish |
| "Redis Cluster behaves like standalone with extra nodes." | Hash slots/redirects/`CROSSSLOT` differ | Run topology-specific tests |
| "A `{global}` hash tag optimizes every script." | Creates hot-slot bottlenecks | Test key spread and load distribution |
| "Redis ACK guarantees survival across failover." | Replication is async by config | Verify durability and reconcile |
| "TLS/ACL updates don't need canaries." | Handshakes/credentials/ACLs can fail | Test dual credentials/staged rotation |
| "Client default timeouts stay fixed." | Driver upgrades alter defaults | Pin configs and fault-test |
| "Retrying Redis `GET` is always free." | Amplifies load and ties up sockets | Enforce retry budgets and deadlines |
| "Read timeout proves server stopped working." | Server I/O may still run | Configure driver/server timeouts carefully |
| "2-minute canary covers a 1-hour TTL." | Misses expiry waves | Hold across full lifecycle windows |
| "HTTP 200 equals zero regression." | Masks origin overload, stale data, auth bugs | Track user/DB/correctness metrics |
| "No error metrics means zero errors." | Exporters/labels changed, dropping telemetry | Verify telemetry baseline coverage |
| "Low origin QPS on `v2` pods means DB is safe." | DB serves other clients too | Track aggregate origin capacity |
| "Redis server versions downgrade freely." | RDB/AOF/protocol breaks backward | Use supported paths and test restores |
| "`FLUSHALL` fixes every cache bug." | Wipes floors/sessions and causes stampedes | Perform selective, origin-safe cleanup |
| "Single-pod staging test proves multi-pod safety." | L1 state/invalidation is distributed | Test multiple contexts/instances |
| "Having backups guarantees restore works." | Format/credentials/data mismatches happen | Rehearse restores and verify integrity |
| "Shadow traffic adds zero cost." | Triggers origin reads/side effects/leaks | Enforce read-only, bounded shadow sampling |
| "1% canary represents all tenants/hot keys." | Traffic mix/skew differs | Gather stratified evidence and gates |

## 38. Self-Check Questions

**Q1.** Why don't a green Redis image rollout and `PING` success prove the upgrade is safe?

**Q2.** A system uses Redis for caching, distributed locks, and idempotency keys. Can you run `FLUSHALL` to migrate serializers?

**Q3.** Contrast upgrading Redis server, upgrading Redis client, changing serializers, and changing key schemas.

**Q4.** Why must rolling deployments validate both v1-write→v2-read and v2-write→v1-read?

**Q5.** When might v2→v1 reader compatibility be optional?

**Q6.** What beyond dependency version strings can a Spring Boot BOM upgrade alter?

**Q7.** How can `@Cacheable` skip permission checks inside a method body on cache `HIT`?

**Q8.** Why is Caffeine `recordStats` insufficient to prove cached versions are correct?

**Q9.** A JDK-serialized v1 DTO is replaced by JSON v2 under the same Redis key. What happens during app rollback?

**Q10.** What does a versioned namespace prevent, and what load risk does it introduce?

**Q11.** Legacy price keys lack currency; how must `v3` behave when a caller requests `USD`?

**Q12.** Why must dual-read never copy a legacy value into a new key with `loadedAt=now`?

**Q13.** Does 300 seconds remaining on a Redis TTL prove a promotional price is still valid to display?

**Q14.** Why isn't dual-write across `v2`/`v3` an atomic transaction?

**Q15.** An old loader writes `revision 17` after an event raised `floor 18`. What prevents this?

**Q16.** Revision floor 18 in Redis vanishes during failover. Does checking cached revision 18 against a default floor of 0 prove freshness?

**Q17.** Does Redis Pub/Sub replay missed invalidation events to offline pods?

**Q18.** Why doesn't deleting Redis L2 clear all Caffeine L1 caches?

**Q19.** A new pod starts with cold L1 and an empty new L2 namespace. What minimum origin protections are needed?

**Q20.** At 8,000 RPS, 50% L1 hit, and 90% Redis hit, roughly what is origin QPS? What if Redis hit drops to 0?

**Q21.** How does Redis Cluster differ from standalone for multi-key Lua scripts?

**Q22.** Why is applying a `{global}` hash tag across all keys harmful?

**Q23.** When upgrading Redis Sentinel, what test proves client reconnection works reliably?

**Q24.** If Redis primary ACKs a write yet failover loses it, does that contradict async replication?

**Q25.** Should a Redis `GET` timeout be treated as a cache miss and negatively cached?

**Q26.** Why doesn't `Future.cancel(true)` prove Redis/DB server work has stopped?

**Q27.** Does "shadow reads do not alter user responses" mean zero extra origin load or security risk?

**Q28.** During canary, decode failures rise while HTTP 200 stays flat. Should you ramp traffic immediately?

**Q29.** Why watch canaries across full TTL/refresh cycles rather than only the first two minutes?

**Q30.** A canary shows zero mismatch metrics; what must you verify before concluding there are zero bugs?

**Q31.** Why might reverting an app image to `v1` fail to restore health?

**Q32.** Can an RDB created by a newer Redis server always restore on an older server?

**Q33.** Why analyze rollback separately across app, key schema, Redis server, and topology?

**Q34.** If `v2` uses a new key namespace while `v1` reads old keys, what must be checked when rolling back after origin edits?

**Q35.** How can TLS/ACL upgrades trigger outages without changing payloads or schemas?

**Q36.** Does `known_bad_served = 0` prove every response equals the latest DB record?

**Q37.** Why should a single cross-tenant leak halt rollout regardless of tiny error percentage?

**Q38.** Why can shortening TTLs during rollout spike DB QPS even with a healthy Redis server?

**Q39.** A query cache hits stale result IDs while L2 holds updated entities. Can the query response be considered fresh?

**Q40.** What evidence is required to declare an upgrade complete and close the rollback window?

### Suggested Answers

1. `PING` only verifies basic command responsiveness; it leaves serialization, TTLs, invalidation, freshness, DB load, and rollback untested.
2. No. Non-cache keys require namespace inventories and state-appropriate migration plans.
3. Server upgrades change runtime/topology/protocols; clients change connections/retries/APIs; serializers alter wire bytes; key schemas shift lookup scopes and miss profiles.
4. Old and new pods coexist, and rollback lets older readers encounter writes produced by newer versions.
5. Only during an approved cutover/maintenance window removing all old readers alongside an accepted alternate recovery plan.
6. Spring Data Redis/Lettuce resolution, `CacheManager` defaults, TTL/key/serializer rules, AOP proxy semantics, and Actuator metrics.
7. Cache interceptors return cached values without invoking the target method; authorization must sit at an outer boundary.
8. Caffeine stats count hits/misses/evictions/loads without knowing origin revisions, tenant policies, or hard validity.
9. Old pods may fail decoding JSON `v2`, breaking rollback or triggering origin miss storms.
10. Prevents cross-version byte corruption, yet creates a cold keyspace amplifying DB/origin load.
11. Fall back only when exact currency/tenant/variant scope is confirmed; otherwise load authoritatively from origin.
12. Copying does not refresh commit timestamps or true data freshness; resetting `loadedAt`/`freshUntil` extends stale lifetimes improperly.
13. No. Redis TTL tracks physical retention; business `validUntil` and revisions require separate checks.
14. Two writes can partially succeed outside DB transactions; pair with outboxes, retries, and revision guards.
15. Atomic conditional publish/fencing by epoch/floor; if old clients cannot support it, isolate namespaces so `v1` never writes new keys.
16. No. A lost/untrusted floor cannot certify latest data; strict paths must revalidate or fail closed.
17. No. Standard Redis Pub/Sub drops messages for offline subscribers.
18. L1 lives per-JVM; each pod requires events, revalidation, or version guards.
19. Bounded origin QPS/concurrency, bounded queues, per-key single-flight, jitter/quota-capped prewarming, and load shedding.
20. Normal ≈ `8,000 × 0.5 × 0.1 = 400 loads/s`; at 0% Redis hit ≈ `4,000 loads/s` (simplified model).
21. Cluster partitions by hash slots requiring multi-key scripts to co-locate in one slot, plus redirects/topology refreshes.
22. Concentrates keys and hot traffic into a single slot/node, defeating sharding.
23. Isolate the primary in a Sentinel test topology and verify promotion, client discovery/reconnection, deadlines, and data/version correctness.
24. No. Async replicas may lag behind primary writes during crashes; reconcile against authority/durability rules.
25. No. Timeouts mean `UNKNOWN`, not confirmed absence; negative caching demands verified missing state.
26. Caller cancellation does not stop Redis/DB server execution automatically; enforce driver/server timeouts and track active permits.
27. No. Shadow paths still consume origin QPS, risk side effects on bugs, and risk data exposure; enforce read-only bounds and privacy.
28. No. Fallbacks may be masking compatibility errors with rising origin load; pause and investigate compatibility and capacity first.
29. Expiration waves, refresh races, event lag, or memory pressure may emerge only after full cycles.
30. Verify exporter/scrape health, label queries, verification coverage, and confirmed metric emission from traffic.
31. Old apps may fail decoding new bytes, legacy namespaces may be stale, L1 restarts cold, or Redis persistence changed.
32. Not by default. Verify vendor downgrade paths, persistence compatibility, and tested restores.
33. Each layer carries distinct state, compatibility constraints, rollback paths, and points of no return.
34. Verify whether the old namespace received invalidations/meets `minRevision`, check cold origin load capacity, and enforce authz/variants/hard age.
35. TLS handshakes, cert/SNI validation, credentials, or ACL blocks fail client calls; use staged rotation and testing.
36. No. Comparisons may rely on a lagging known floor; require authoritative checks/coverage matching SLOs.
37. Cross-tenant exposure is a security incident regardless of low aggregate error percentages.
38. Entries expire faster, driving misses, origin loads, and stampede risk upward.
39. No. Query result membership/order requires query-dependency invalidation; fresh entity records alone do not fix stale lists.
40. Verified baselines/canaries across real workloads, passing compatibility/serializer/key suites, healthy correctness/lag/DB metrics, rehearsed rollbacks, verified restores, and owner sign-off.

## 39. Production Checklist for a Cache Upgrade

### 39.1. Scope and Ownership

- [ ] Exact scope defined: Redis server, topology, client, Spring Cache, Caffeine, serializer, key schema, or full stack.
- [ ] Owners, approvers, change window, communications, and incident contacts assigned.
- [ ] Redis namespaces classified: disposable cache vs. state requiring retention/durability.
- [ ] Authoritative origin and stale/TTL policies mapped per cache region.
- [ ] Strict correctness invariants documented for checkout, quota/inventory, and authorization.
- [ ] Hit ratios and HTTP 200 not treated as proof of correctness.

### 39.2. Compatibility and Data

- [ ] Dependency manifest locked: Redis server, Spring Boot BOM, Redis client, Jackson, Caffeine, JDK, modules.
- [ ] Official upgrade paths, release notes, and support matrices reviewed for target versions.
- [ ] V1→V1, V1→V2, V2→V1, and V2→V2 producer-reader tests passed per coexistence/rollback contract.
- [ ] Versioned DTOs/schemas handle old/new/unknown fields semantically without silent corruption.
- [ ] Keys include tenant/resource/locale/currency/variant/generation scopes with canonical encoding.
- [ ] Legacy namespace fallbacks permitted only when scope/epoch/revision/hard validity verify clean.
- [ ] `sourceCommittedAt`/`loadedAt`/`freshUntil`/`staleUntil` preserved unmodified during migrations.
- [ ] Negative caching never stores timeouts/exceptions as confirmed `NOT_FOUND`.
- [ ] Clear dual-read/dual-write or versioned-namespace strategy without false cross-key atomicity.
- [ ] New writes do not crash old apps on rollback—or safe cutover/forward-fix plan documented.

### 39.3. Correctness and Invalidation

- [ ] Cache publishes guard against stale-loader regressions; old pods cannot overwrite protected new namespaces.
- [ ] Revision floors/epochs rely on trustworthy authority that never regresses silently across Redis failovers.
- [ ] Outbox/event schemas compatible old/new, with migration/replay handling.
- [ ] Duplicate/out-of-order events handled idempotently without lowering floors.
- [ ] Offline/restarting pods cannot keep serving stale L1 entries past hard deadlines.
- [ ] Spring `@Cacheable` never skips authorization on protected `HIT`s.
- [ ] Stale fallback limited strictly to approved domains; strict endpoints never commit known-bad data.
- [ ] Query caches and entity caches tested separately per dependency/update semantics.
- [ ] Cross-tenant/cross-currency mismatches treated as correctness/security incidents.

### 39.4. Redis Server/Client and Security

- [ ] Redis backups **restore-tested** into target format/config; downgrade assumptions validated.
- [ ] Persistence/AOF/RDB/module/script compatibility tested if used.
- [ ] Standalone/Sentinel/Cluster suites matching production topology passed.
- [ ] Cluster hash-slots/multi-key Lua/redirects and Sentinel failover/client reconnection tested where applicable.
- [ ] Replica lag/failover regression covered by floor/state reconciliation.
- [ ] Client connect/command/pool timeouts and retry budgets pinned explicitly; defaults not trusted blindly.
- [ ] TLS/ACL/auth/cert rotations staged for coexistence without secret logging.
- [ ] Memory/`maxmemory`/evictions/fragmentation/disk/AOF rewrite headroom sufficient.
- [ ] Redis/regions never `FLUSHALL`ed without origin load checks and non-disposable state protection.

### 39.5. Performance and Capacity

- [ ] Baselines captured for API p95/p99, Redis commands, DB queries, memory, and per-pod/tier hits/misses.
- [ ] Cold-cache amplification modeled and load-tested with realistic hot-key/variant skew.
- [ ] Origin QPS/concurrency/queues protected by global admission caps within safe capacity.
- [ ] Caffeine L1 cold start/refresh, Redis L2 namespace switches, and synchronized TTL expiry tested.
- [ ] Warm-up bounded by dedicated quota and paused when DB pool wait climbs.
- [ ] Per-key single-flight paired with global distinct-key loader caps.
- [ ] Retry amplification, circuit breakers, and degraded modes tested when both Redis and origin lag.
- [ ] Readiness/liveness probes avoid triggering restart storms wiping L1 during Redis outages.

### 39.6. Testing, Observability, and Canary

- [ ] Unit key/expiry/revision tests pass using deterministic `Clock`.
- [ ] Real Redis integration suites run via Testcontainers or dedicated test instances, never mocks alone.
- [ ] Mixed old/new serializer/key suites pass, including corrupted/unknown payloads.
- [ ] Spring Cache proxy/`CacheManager`/invalidation tests pass on real app contexts.
- [ ] Multi-pod L1/outbox replay and late-loader fault tests pass.
- [ ] Cluster/Sentinel/TLS/ACL suites pass when required in production.
- [ ] Shadow reads (if used) stay read-only, QPS-bounded, and privacy-compliant.
- [ ] Canary gates inspect correctness, freshness, decode failures, origin QPS, and API latency.
- [ ] Prometheus/Actuator/Micrometer/OTel coverage verified across both app versions.
- [ ] Strict alerts on known-bad/cross-tenant fire immediately without waiting for high failure rates.
- [ ] Canary hold duration covers TTL, refresh, write/invalidation, and peak traffic windows.

### 39.7. Rollback, Recovery, and Handover

- [ ] App/config/key-schema rollback **rehearsed** after `v2` writes new data.
- [ ] Redis server downgrade/restore planned only where vendor-supported.
- [ ] Post-rollback stale reconciliation verified.
- [ ] Old namespaces kept intact until the rollback window officially closes.
- [ ] Explicit pause/stop/rollback/forward-fix decision owners named.
- [ ] Runbooks ready for decode failures, Redis timeouts, event lag, DB overload, and security breaches.
- [ ] Completion signed off against SLOs, origin capacity, and freshness—not deploy status alone.
- [ ] Post-change review, dependency manifests, dashboard/runbook updates, and owners documented.
- [ ] This Step 4 lesson is **not** academic QA/refactoring or quiz/case-study export; Prime coordinates those later.

## 40. Conclusion: Verified Upgrades Preserve System Behavior Over Time

A verified cache upgrade follows a disciplined decision flow:

```mermaid
flowchart TD
    A["Lock invariants and baselines"] --> B["Inventory server/client/schema/key/topology"]
    B --> C["Old/new and rollback compatibility matrix"]
    C --> D["Test real Redis, Spring Cache, multi-pod/faults"]
    D --> E{"Supportability and capacity sufficient?"}
    E -->|No| F["Redesign migration/rollback/quotas"]
    F --> C
    E -->|Yes| G["Shadow/canary with metric coverage"]
    G --> H{"Correctness + SLO + source budget met?"}
    H -->|No| I["Pause / stop / safe rollback or forward-fix"]
    H -->|Yes| J["Staged rollout + observe full TTL cycles"]
    J --> K["Close rollback window + scoped cleanup"]
```

In **DATA_CACHING**, Caffeine, Redis, and Spring Cache lower latency, protect origins, and scale throughput. Yet every change to Redis images, Lettuce/Jedis drivers, Spring Boot/Caffeine versions, serializers, or cache keys risks **cold miss storms, stale refills, namespace mix-ups, format mismatches, security leaks, or broken rollbacks**.

Core principles to keep:

1. **Design from invariants:** never sacrifice authz/tenant/version/hard stale guards for hit rates.
2. **Prove old/new coexistence:** test `v2` reading old and `v1` rolling back after new writes—never trust builds alone.
3. **Fit migration to data:** use versioned namespaces, compatible decoders, or fenced dual-reads/writes.
4. **Protect origin capacity:** size cold-cache QPS, cap loader concurrency, and step rollouts within headroom.
5. **Observe real outcomes:** distinguish detected, rejected, served/unknown, latency, lag, and origin load.
6. **Rehearse rollback beforehand:** validate backups/restores, downgrades, key/schema compatibility, and event reconciliation.
7. **Test at matching fidelity:** standalone Redis for codecs/TTLs, Cluster/Sentinel for topology/failover, Spring contexts for proxies, multi-pod setups for L1 and outboxes.

**Core takeaway:** Verified cache infrastructure and library upgrades do not finish when Redis replies `PONG` or all pods show `Ready`. They finish when **data, tests, and canary telemetry prove** that old and new versions coexist or transition safely, users receive data accurate to identity, version, and deadline, origins survive cold caches, and operators hold genuinely executable rollback or forward-fix paths if anything goes wrong.
