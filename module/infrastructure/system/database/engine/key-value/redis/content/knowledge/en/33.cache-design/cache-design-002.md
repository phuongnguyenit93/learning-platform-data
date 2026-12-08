# Cache-Aside and the Read–Write Lifecycle

## Context and Objectives

In the **DATABASE_ENGINE_KEY_VALUE_REDIS** module, Redis is a key–value data store supporting String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, and clustering. A Java application commonly uses Redis as a **cache** to lower read latency and offload the primary database. The **Cache Design** chapter must answer: who populates the cache value, when does a cached entry expire or become invalid, where do writes go first, and how do we prevent reading stale or wrong data under concurrent requests?

**Cache-aside** (*lazy loading*) is a pattern where **the application directly orchestrates the cache**: check Redis first, query the DB on a miss, and then populate the result; when source data changes, the application invalidates the cache. The DB remains the **source of truth**, while the cache can be lost, expire, or be recreated.

After this lesson, you will be able to:

1. Explain the **cache hit → return result** and **cache miss → query DB → fill cache** flows.
2. Execute writes in the order **DB transaction → commit → invalidate** and identify consistency boundaries.
3. Design keys, TTLs, negative caching, serialization, eviction, and Java client configuration.
4. Analyze reader–writer races, stampede/avalanche phenomena, and mitigation techniques.
5. Define observability criteria for hit rate, latency, DB load, Redis failures, and stale data.

## 1. Where Does Redis Sit in a Cache-Aside Architecture?

Suppose a storefront API uses PostgreSQL to store `products(id, name, price, version)`; product read requests occur much more frequently than updates. A JSON cached copy is stored under `catalog:product:v1:123` with a ~5-minute TTL.

```mermaid
flowchart LR
  U["Web / Mobile"] --> A["Java API"]
  A -->|"1. GET key"| R[("Redis cache")]
  R -->|"hit: return JSON"| A
  R -.->|"miss"| A
  A -->|"2. SELECT product"| D[("SQL Database")]
  D -->|"3. product"| A
  A -->|"4. SET key EX ttl"| R
  A --> U
```

The application controls keys, serialization, lifetimes, and invalidation timing. Redis **does not automatically know** when a PostgreSQL row has changed.

| Concept | Meaning |
| --- | --- |
| Cache hit | Redis holds a usable copy, so the app skips reading the DB for that data. |
| Cache miss | Key is absent or unusable; the app must fetch from the origin. |
| Cache fill | The application writes the DB query result into Redis. |
| Invalidation | Deleting or invalidating a cached copy when source data changes. |
| TTL / expiry | Key expires when its time-to-live elapses. |
| Eviction | Redis removes a key due to memory policy, potentially before TTL expires. |
| Stale data | Cached copy differs from the committed state in the DB. |

Cache-aside fits data that is **read-heavy, write-light, recreatable**, and tolerant of bounded staleness. Never rely solely on stale cache entries for account balances, payments, fraud checks, authorization, or any decision requiring strong consistency.

### Comparison with Other Caching Patterns

| Pattern | On Miss | On Write |
| --- | --- | --- |
| **Cache-aside** | Application queries DB and populates cache itself. | Typically writes DB then deletes cache after commit. |
| Read-through | Cache layer/library loads from origin automatically. | Depends on provider and policy. |
| Write-through | Read path depends on design. | Cache layer coordinates writing to the origin. |
| Write-behind | Can read from cache layer. | Writes to origin asynchronously; must handle durability, retries, and data loss. |

This lesson uses cache-aside; business writes **must not be considered successful merely because `SET` in Redis succeeded**.

## 2. Read Lifecycle: Cache Hit and Cache Miss

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Java API
  participant R as Redis
  participant D as Database
  C->>A: GET /products/123
  A->>R: GET catalog:product:v1:123
  alt Hit
    R-->>A: Product JSON v7
    A-->>C: Response
  else Miss
    R-->>A: nil
    A->>D: SELECT ... WHERE id = 123
    D-->>A: Product v7
    A->>R: SET key JSON EX 300
    A-->>C: Response
  end
```

Basic read flow:

1. Build the key using entity ID, tenant, locale, and schema version if they affect the output.
2. `GET` from Redis. On hit, deserialize and return the result if the copy is valid.
3. On miss, query the DB. If the DB returns a record, serialize and `SET` with TTL, then return the result.
4. If Redis is temporarily unavailable, fall back to the DB with load limits. If the DB fails, do not assume cache can substitute for the authoritative source across all business flows.

Pseudocode:

```text
getProduct(id):
    key = "catalog:product:v1:" + id
    value = redis.GET(key)
    if value != nil:
        return deserialize(value)

    row = database.findById(id)
    if row == null:
        return NOT_FOUND

    redis.SET(key, serialize(row), EX = ttlWithJitter())
    return row
```

A cache miss pays Redis + DB + cache-fill overhead, which can be **slower** than querying the DB directly. Only when hits are frequent enough does the cache yield net latency and load savings.

### 2.1. Setting TTL Atomically on Key Creation

```bash
SET catalog:product:v1:123 "{\"id\":123,\"priceVnd\":15000000,\"version\":7}" EX 300
GET catalog:product:v1:123
TTL catalog:product:v1:123
PTTL catalog:product:v1:123
```

`SET ... EX 300` sets the value and TTL in **one command**. If `SET` and `EXPIRE` are split, the application could crash between them, leaving the key alive indefinitely. Note that a plain `SET` overwriting the same key removes any existing TTL unless an appropriate TTL-preserving option is used.

`TTL` return values:

- Non-negative integer: remaining lifetime in seconds.
- `-1`: key exists with no TTL.
- `-2`: key does not exist (never written, expired, or deleted).

A TTL does not guarantee the key stays alive until expiry: eviction or `DEL` can remove it sooner.

### 2.2. Non-Existent Records and Negative Caching

If a product ID does not exist in the DB, every request misses, causing repeated DB queries. You can store a distinct sentinel like `__NOT_FOUND__` for 10–30 seconds (*negative caching*) to mitigate **cache penetration**.

However, you must delete the negative-cache entry when the record is created; otherwise the API may keep returning 404 even after the product exists in the DB. Never share access-dependent outcomes across users/tenants. A `403 Forbidden` is not a shared `404 Not Found` to cache under a public key. Avoid negative caching when record creation must be visible immediately.

## 3. Write Lifecycle: DB Commit Then Delete Cache

For a product record:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Java API
  participant D as SQL Database
  participant R as Redis
  C->>A: PATCH /products/123
  A->>D: BEGIN; UPDATE products
  D-->>A: Updated
  A->>D: COMMIT
  D-->>A: Commit successful
  A->>R: DEL catalog:product:v1:123
  R-->>A: Number of keys deleted
  A-->>C: Response matching write result
```

Deleting the cache **after the transaction commits** ensures the next miss reads the newly committed DB data when no race occurs. Two critical points:

- If you **delete cache before commit**, a concurrent reader can miss, read the **old** value still visible in the DB, and repopulate the cache. The writer then commits, leaving stale data in the cache.
- If you **SET the new cache value before commit**, the DB transaction may roll back while Redis has already published an uncommitted value. Writing to the DB and then invalidating is generally simpler than keeping two writes in sync.

Do not confuse SQL `UPDATE` completion with transaction **COMMIT**. In Spring, `@Transactional` commits **after the method body returns**. Calling `redis.delete` mid-method runs before commit. Use `afterCommit` hooks or an appropriate event architecture.

| Milestone | DB State | Cache State |
| --- | --- | --- |
| T0: before write | v7 | v7 |
| T1: UPDATE inside transaction | v8 uncommitted | v7 |
| T2: COMMIT | v8 | v7 (briefly stale) |
| T3: DEL succeeds | v8 | Key absent |
| T4: Reader misses, SELECT, SET | v8 | v8 |

Even when all commands succeed, the **T2–T3** interval is a window where stale reads can occur. A user requiring *read-your-writes* may need to query the DB directly immediately after writing or use stronger versioning/consistency mechanisms.

### 3.1. What If Redis DEL Fails After Commit?

An SQL transaction and Redis are two independent systems: `MULTI/EXEC` or Lua only ensures atomicity within Redis, **not across the SQL DB COMMIT**. If the process crashes after DB commit but before invalidation, Redis may retain the old version until TTL expires; if Redis has no TTL, the divergence persists even longer.

When reliable invalidation is required, use a **transactional outbox**:

1. Within the same SQL transaction, write the updated data and an outbox event containing entity ID, version, and change type.
2. A worker/CDC reads committed events, deletes the cache keys, retries on Redis errors, and marks the event processed.
3. Monitor outbox lag, idempotency, and out-of-order events; add version guards if necessary.
4. Read from the origin for decisions requiring strong consistency.

**Redis Pub/Sub is not a durable event channel**: disconnected subscribers lose messages. Redis Streams provides persistence and consumer groups, but still requires an architecture that emits events reliably from the origin transaction, plus retries, ACKs, and proper retention.

## 4. Race Conditions: Why DEL After Commit Is Still Not Enough

### 4.1. Reader Repopulating Stale Data Right After Writer Deletes

```text
T0: Redis lacks key product:123
T1: R1 GET → MISS
T2: R1 SELECT DB → version=7; stalled before SET
T3: W  COMMIT DB → version=8
T4: W  DEL cache → no key to delete
T5: R1 SET cache = version=7 EX 300
T6: R2 GET → HIT version=7, even though DB is at version=8
```

This is **stale repopulation**. The "commit then delete" order does not stop a reader that already fetched an old value from writing it to the cache after deletion. TTL caps the lifespan of the written entry, but **provides no instant consistency guarantee**.

Solutions vary in complexity:

- Accept bounded staleness with a short TTL if business rules allow.
- Attach a version/sequence to the data and use a **reliable watermark or tombstone** to prevent an older-version reader from writing back. Comparing only against the **currently cached** version is insufficient because the key may already have been deleted.
- Use reliable invalidation (outbox/CDC) and verify version before returning or filling when SLOs demand it.
- Force DB reads on critical paths; reconsider architecture if strong consistency is required.

The **delayed double-delete** trick (delete after write, wait briefly, delete again) can lower race probability in some setups but gives no guarantee: a reader can pause longer than the wait window.

### 4.2. Two Writers and Event Ordering

W1 commits v8, W2 commits v9. If both **overwrite the cache** with their own values, W1 can set v8 **after** W2, causing a version regression. Invalidation via `DEL` is simpler, though the race with reader fills still exists; a delayed outbox event could also delete newer cache entries (causing extra misses), so consider versioning and idempotency.

### 4.3. Stampede, Penetration, Avalanche

| Scenario | What Happens | Mitigation |
| --- | --- | --- |
| **Cache stampede** | 1,000 requests miss a hot key simultaneously and all query DB | Singleflight/coalescing, per-key lock with TTL, stale-while-revalidate if allowed |
| **Cache penetration** | Many non-existent IDs always miss | Short-lived negative caching, ID validation, rate limiting |
| **Cache avalanche** | Many keys expire simultaneously or Redis becomes unavailable | TTL jitter, hot-key prewarming, fallback concurrency limits and DB protection |

To curb stampedes across instances, use a short-lived lock:

```bash
SET lock:catalog:product:123 unique-token NX PX 3000
```

Only the request acquiring the lock queries the DB; others wait with a bounded budget and re-read the cache or use a fallback. Always **release the lock atomically after verifying the owner token** (e.g., Lua: GET token then DEL in one script). Never run an unconditional `DEL lockKey`, because the old lock may have expired and been acquired by another instance. Locks reduce load; they do not automatically guarantee business-level consistency across failovers.

## 5. Designing Cache Keys, Serialization, and TTL

### 5.1. Cache Keys Must Reflect Data Scope

Examples:

```text
catalog:product:v1:123
catalog:product:v1:tenant42:123
catalog:category:list:v2:tenant42:tablet:page1
catalog:product-missing:v1:123
```

Key names express namespace, content type, schema version, entity ID, and tenant/locale/currency whenever those change the data. Never put passwords, tokens, or sensitive PII directly in keys.

With **Redis Cluster**, hash tags like `{group}` route keys to the same slot for multi-key operations; overusing the same tag across all products concentrates load onto one shard. Independent product lookups normally do not need co-location in the same slot.

Values can be Strings storing JSON or Redis Hashes storing fields. If using Hashes, verify key-level vs. field-level TTL support on your target Redis version and client. Paginated lists, Sorted Set rankings, or category product sets must map **every dependency** for proper invalidation; updating one product's price can affect multiple lists and rankings.

### 5.2. Serialization and Migration

JSON is easy to debug but costs more bytes and CPU; Protobuf/MessagePack can be more efficient depending on the app. Embedding a schema version in the key (e.g., `v1`, `v2`) enables parallel deployments while TTL expires old keys. On deserialization errors, delete the corrupt entry and fall back to the DB; track corruption metrics instead of masking errors as hits.

Never turn cached data into an authorization source without revalidation, and avoid deserialization formats capable of unsafe code execution.

### 5.3. TTLs by Data Characteristics

| Data | Trial TTL | Risk |
| --- | --- | --- |
| Slowly changing product details | 5–15 minutes | May go stale if invalidation fails |
| Bestseller lists | 30–120 seconds | Changes fast, many hot keys |
| Negative cache for invalid IDs | 10–30 seconds | Newly created records still appear missing |
| Public configuration | 1–10 minutes | Must invalidate on publish |
| Balances, limits, access permissions | Do not rely on stale cache for decisions | Requires strong consistency or origin check |

These ranges are **starting points for measurement and tuning**, not safe defaults. Apply jitter so keys do not expire together, e.g., random TTL between **240–360 seconds**. Never treat "maximizing hit rate" as the sole goal, as overly long TTLs prolong staleness.

### 5.4. Memory and Eviction

If Redis acts as a dedicated cache, configure `maxmemory` and `maxmemory-policy` to fit the workload; test `allkeys-lru` or `allkeys-lfu` and monitor hit rate and latency. If Redis is shared with Streams, sessions, or durable state, evicting arbitrary keys can cause non-cache data loss.

- **Expiration:** key exceeds its TTL.
- **Eviction:** Redis drops a key early due to memory policy.
- **Invalidation:** application proactively invalidates stale entries.

All three look like cache misses to the application, so track them with separate metrics.

## 6. Java Implementation: Spring Data Redis and SQL DB

This example uses Spring Boot, `StringRedisTemplate`, Jackson, and `TransactionTemplate`. Assume `Product` (a serializable DTO) and `ProductRepository` providing `Optional<Product> findById(long id)` and `void updatePrice(long id, long priceVnd)`, operating on the **same SQL DB** via the transaction manager. This shows the basic lifecycle, omitting stampede protection and version guards. Products here have global IDs and public data; multi-tenant apps must include tenant in keys and enforce authorization.

### 6.1. Read: Cache → DB → Fill

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

@Service
public class ProductCacheService {
    private static final Logger log =
        LoggerFactory.getLogger(ProductCacheService.class);

    private final ProductRepository repository;
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final TransactionTemplate transactions;

    public ProductCacheService(ProductRepository repository,
                               StringRedisTemplate redis,
                               ObjectMapper mapper,
                               TransactionTemplate transactions) {
        this.repository = repository;
        this.redis = redis;
        this.mapper = mapper;
        this.transactions = transactions;
    }

    private static String key(long id) {
        return "catalog:product:v1:" + id;
    }

    private static Duration ttl() {
        return Duration.ofSeconds(
            240 + ThreadLocalRandom.current().nextLong(121)
        );
    }

    public Optional<Product> findById(long id) {
        String k = key(id);
        try {
            String cached = redis.opsForValue().get(k);
            if (cached != null) {
                try {
                    return Optional.of(mapper.readValue(cached, Product.class));
                } catch (JsonProcessingException invalid) {
                    log.warn("Corrupt product cache key={}", k, invalid);
                    redis.delete(k);
                }
            }
        } catch (DataAccessException redisFailure) {
            log.warn("Redis read failed key={}", k, redisFailure);
            return repository.findById(id);
        }

        Optional<Product> result = repository.findById(id);
        result.ifPresent(product -> {
            try {
                redis.opsForValue().set(
                    k, mapper.writeValueAsString(product), ttl()
                );
            } catch (JsonProcessingException | DataAccessException error) {
                // DB read succeeded; record cache fill error via metrics.
                log.warn("Cache fill failed key={}", k, error);
            }
        });
        return result;
    }

    // Write method shown in section 6.2.
}
```

When Redis reads fail, the snippet falls back directly to the DB. Production requires short timeouts, circuit breakers, and DB load shedding so Redis outages do not trigger a **thundering herd**. This sample omits negative caching, stampede control, and stale repopulation guards to highlight the core lifecycle.

### 6.2. Write: DB Transaction → Invalidate After Commit

Add this method to `ProductCacheService`:

```java
public void changePrice(long id, long priceVnd) {
    transactions.executeWithoutResult(status -> {
        repository.updatePrice(id, priceVnd);

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    try {
                        redis.delete(key(id));
                    } catch (DataAccessException error) {
                        log.error("Invalidate failed after COMMIT, id={}", id, error);
                        // Production: use transactional outbox for reliable retries.
                    }
                }
            }
        );
    });
}
```

The `afterCommit` callback enforces ordering while the app stays alive and commits cleanly. If the process crashes post-commit, the callback may **never execute**. Logging the error does not enqueue a durable event; if SLAs require reliable invalidation, use a transactional outbox as in Section 3.1.

Do not blindly retry all write operations on Redis socket timeouts: non-idempotent commands like `INCR`, `LPUSH`, or `XADD` may have already executed even though the client timed out waiting for the reply. With cache-aside, recovering Redis and repopulating from the origin is safer than treating cache as the sole source of truth.

### 6.3. Redis Cluster, Sentinel, and Replicas

If using Redis Cluster, the Java client must understand hash slots, `MOVED`/`ASK` redirects, and topology refreshes; never pin a standalone connection to an arbitrary node. With Sentinel, clients resolve the primary address via Sentinel and reconnect on failover. Reading from Redis replicas introduces **replication lag**, which can cause cache fills or read-your-writes checks to misbehave if dependent reads hit replicas; verify the actual consistency model.

## 7. Measuring Impact in Redis and the Application

Commands for testing environments:

```bash
# Initialize test entry
SET catalog:product:v1:123 "{\"id\":123,\"version\":7}" EX 300
GET catalog:product:v1:123
TTL catalog:product:v1:123

# Simulate invalidation after DB commits new version
DEL catalog:product:v1:123
GET catalog:product:v1:123

# Redis metrics
INFO stats
INFO keyspace
INFO memory
CONFIG GET maxmemory maxmemory-policy
```

`INFO stats` reports `keyspace_hits`, `keyspace_misses`, `expired_keys`, and `evicted_keys`; `INFO memory` reports `used_memory` and related stats. Never run `KEYS *` to scan keys in production, as it can block Redis on large keyspaces; `SCAN` reduces blocking per call but does not yield a consistent snapshot under concurrent writes.

Hit rate formula:

\[
\text{Hit rate} = \frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}\times100\%
\]

For instance, 9,000 hits / (9,000 hits + 1,000 misses) = **90%** over a measurement window. Measure **in the application** by key namespace/endpoint; global Redis hit/miss counters mix multiple datasets and clients, obscuring individual API behavior.

| Metric | Why It Matters |
| --- | --- |
| Application hits, misses, fills, negative-cache hits | Confirms whether caching actually reduces DB reads. |
| p50/p95/p99 cache and endpoint latency | Shows whether caching improves user-facing latency. |
| DB QPS, CPU, connection pool | Detects stampedes and fallback load during Redis failures. |
| `expired_keys`, `evicted_keys`, `used_memory` | Distinguishes normal TTL expiry from memory pressure. |
| Redis errors, timeouts, reconnects, failovers | Separates normal misses from infrastructure incidents. |
| Failed invalidations, outbox lag, stale-read incidents | Tracks data freshness and update quality. |
| Lock contention, singleflight waiting | Reveals whether hot keys queue up DB load. |

A system with a 95% hit rate that displays wrong prices for minutes still fails business requirements. Define SLOs around **latency + correctness + fault tolerance**, not hit rate alone.

## 8. Testing Edge Cases Before Production

| Scenario | Test Setup | Expected Outcome |
| --- | --- | --- |
| Cold cache | Delete key, send first request | DB queried, new key written with expected TTL and payload. |
| Cache hit | Send second request | DB skipped, latency drops. |
| Update after hit | Change DB price, commit, invalidate | Next sequential reader gets the updated value. |
| Stale repopulation | Pause reader after SELECT v7, writer commits v8 and DELs, then reader SETs v7 | Staleness detected; apply appropriate versioning/consistency policy. |
| Stampede | 100–1,000 requests miss a hot key concurrently | DB protected via singleflight or bounded locking. |
| Negative cache | Request missing ID, then create that ID | Does not keep returning stale 404 beyond defined bound. |
| Redis unavailable | Stop Redis in staging | Fallback operates within limits; DB stays healthy. |
| Failed invalidation | Commit DB, block Redis DEL | Alert raised, recovery path or bounded staleness works. |
| Serialization migration | Cache JSON using older schema | No app crash; clean miss/repopulation path. |
| Eviction | Constrain `maxmemory` in staging | Controlled miss increase without losing durable non-cache data. |
| Multi-tenant | Query same ID across two tenants | Zero data or permission leakage between tenants. |

Non-sensitive product data can tolerate bounded eventual consistency. Financial or authorization data must go through stricter origin validation. Never apply one uniform cache-aside policy to all datasets without classifying criticality.

## 9. Hands-On Lab: Product Catalog API

**Scenario:** A Java API exposes `GET /products/{id}` and `PATCH /products/{id}` backed by an SQL DB as source of truth. Use Redis to cache product details; deploy the service from Section 6 in staging.

Steps:

1. Capture a no-cache baseline over 100 read requests for a product; record p95, DB query count, and errors.
2. Add `GET` / `SET EX` cache-aside; inspect hits/misses, keys, and TTLs.
3. Perform a price update; verify DB commits before `DEL`, and that the next request misses and fills the new value.
4. Reproduce the T0–T6 schedule from Section 4.1 to demonstrate stale repopulation.
5. Send 500 concurrent requests to a newly expired key; measure DB QPS, add singleflight/locking, and compare.
6. Simulate a Redis outage, a failed invalidation, and stale negative caching; document the handling policy for each.
7. Tune TTL, jitter, and eviction policy from the baseline; build a before/after metrics table.

**Pass criteria:** correct read/write ordering, hits bypass DB, misses set TTL, DB updates do not depend on Redis availability, failed invalidation has a recovery path, hit rate/latency/DB load are measured, and acceptable staleness bounds are explicitly documented.

### Self-Check Questions

1. Why does Redis not automatically know when an SQL row changes in cache-aside?
2. Why must invalidation happen **after commit** rather than right after the UPDATE statement?
3. If R1 misses, reads an old value before W commits, and SETs after W DELs, what happens?
4. How do `TTL = -1` and `TTL = -2` differ, and how does eviction differ from expiry?
5. Why can negative-caching 404s be dangerous right after creating a product?
6. What mechanism limits DB reads when thousands of requests miss the same key together?
7. Why cannot a Redis transaction form an atomic transaction with an SQL DB?
8. When Redis fails and traffic falls back to the DB, what safeguards prevent cascading failure?
9. When are Redis Cluster hash tags needed, and why does overusing them skew load?
10. If hit rate is very high but stale data is served, is the cache design successful?

## References

- [Redis — SET](https://redis.io/docs/latest/commands/set/): writes with TTL via `EX`/`PX`.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): key lifetimes.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): memory limits and eviction policies.
- [Redis — Distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): tokens, TTLs, and safe unlocking.
- [Redis — Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots and hash tags.
- [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/): templates, serializers, and Redis clients.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `AFTER_COMMIT` callbacks and events.
