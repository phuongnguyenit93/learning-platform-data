# Coordinating Cache Operations with @Transactional Boundaries

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how **database transaction boundaries** differ from when a cache write or eviction actually takes effect in Spring.
- Distinguish the semantics of `@Transactional`, `@Cacheable`, `@CachePut`, `@CacheEvict`, `@Caching`, AOP advice ordering, and *self-invocation*.
- Identify bugs involving **caching uncommitted data**, evicting caches before a transaction rolls back, and readers reloading stale data during the commit–invalidation window.
- Apply **`TransactionAwareCacheManagerProxy`** or after-commit synchronization within its proper scope, understanding non-deferrable operations and the limits of in-process callbacks.
- Use **`@TransactionalEventListener(phase = AFTER_COMMIT)`** appropriately, and know when a **transactional outbox/CDC** is required so invalidation intent survives crashes.
- Design cache-aside flows, version/generation guards, TTLs, and invalidation across **Caffeine L1, Redis L2, and multiple Spring instances**.
- Build tests covering commits/rollbacks, concurrency races, replica lag, Redis failures, and invalidation lag telemetry to verify correctness.

## 1. Annotating a Method with @Transactional Does Not Bring Redis into the SQL Transaction

In the **DATA_CACHING** module, caching reduces latency and origin load while preserving correctness, freshness, and capacity. Spring annotations make code concise, yet **annotations do not merge the database, Redis, and Caffeine heap into a single transactional store**.

Consider an API updating a product description:

```java
@Service
public class ProductCommandService {
    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @CacheEvict(cacheNames = "productDetail", key = "#tenantId + ':' + #id")
    public void changeDescription(
            String tenantId, long id, String description) {
        Product product = repository.findByTenantAndId(tenantId, id)
            .orElseThrow();
        product.setDescription(description);
    }
}
```

The intent is "when the database update succeeds, clear the cache." Yet you must ask: **does the cache eviction execute before or after database COMMIT?** You cannot answer solely from both annotations sitting on the same method; it depends on AOP interceptors, advice order, `CacheManager` type, and transaction configuration.

> **Rule:** `@Transactional` primarily manages resources coordinated by the corresponding transaction manager. Ordinary Redis commands or Caffeine updates do not automatically roll back alongside a JDBC/JPA transaction.

If the database rolls back after the cache was evicted, the system suffers unnecessary misses and reloads. Worse, if `@CachePut` writes a modified value **before commit** and the transaction rolls back, the cache can retain a value **never committed** in the authoritative source.

## 2. Map the Boundaries Before Choosing Annotations

```text
HTTP request
    |
    v
Spring proxy / cache advice / transaction advice
    |
    v
Database transaction (BEGIN ... COMMIT or ROLLBACK)
    |                     \
    |                      \  Not automatically included
    v                       v
Product database         Redis / Caffeine / cache provider
    |
    v
Successful commit
    |
    +----> Invalidation intent must reach all replicas
           after commit, with recovery strategies on failure
```

Cases to analyze:

| Event | Database | Cache If Acted Immediately | Conclusion |
| --- | --- | --- | --- |
| Method mutates entity, cache put runs before commit | Uncommitted | May contain unaccepted data | Risk of *dirty cache* |
| Method throws exception and transaction rolls back | Reverts to old state | Executed evict/put does not auto-revert | Two systems diverge |
| Database commits, Redis temporarily fails | Has new version | Old entry may persist | Needs durable retry/invalidation and staleness bounds |
| Database commits, Redis evict succeeds | Has new version | Redis misses | Other instances' Caffeine L1 may still serve stale hits |
| Reader loads old data before commit, puts after evict | Has new version | Old value reappears | *Stale refill* race; requires version/generation guard |

**No single annotation placement solves every row of this table automatically.** This lesson focuses on write ordering and synchronization boundaries across resources rather than treating the cache as a transaction authority.

## 3. Understanding the Three Common Cache Annotations

| Annotation | Primary Role | What You Must NOT Assume |
| --- | --- | --- |
| `@Cacheable` | On valid hit, typically returns cached value and skips method; on miss, invokes method and may cache result | Hits checked latest DB/permissions; puts happen strictly after commit |
| `@CachePut` | Always executes method and writes result into cache | Database committed just because the method returned |
| `@CacheEvict` | Removes entries or regions by key/cache name | Eviction always occurs after database commit |
| `@Caching` | Groups multiple cache annotations | Multiple providers/shards participate in one transaction |

### 3.1. @Cacheable Suits Well-Defined Read Paths

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductView readDescription(String tenantId, long productId) {
    return repository.loadDescription(tenantId, productId);
}
```

`@Cacheable` cannot detect that the database just committed a new version, tenant permissions changed, or a key holds an outdated schema response. Design context-complete keys, after-commit invalidation, entry age limits, and contract-compliant authorization checks.

### 3.2. @CachePut Is Not Automatic Write-Through Transaction Coordination

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#result.cacheKey()")
public ProductView rename(String tenantId, long id, String newName) {
    Product updated = repository.updateName(tenantId, id, newName);
    return toView(updated);
}
```

The method runs, yet **cache put and database commit are not atomic by default**. If the transaction rolls back after the put takes effect, the cache retains uncommitted data. If a concurrent reader subsequently writes an older version, the newer value can also be overwritten.

### 3.3. @CacheEvict(beforeInvocation=true) Is Not AFTER_COMMIT

```java
@CacheEvict(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #id",
    beforeInvocation = true
)
public void update(String tenantId, long id) {
    // ...
}
```

`beforeInvocation=true` instructs cache advice to evict before invoking the method, even if the method later fails. If using a transaction-aware decorator while a transaction is active, that `evict` might still be deferred; hence **do not** deduce exact Redis deletion timing from this flag alone. It is **not** an "evict right after commit" mechanism, and on standard cache managers it lets concurrent readers miss and reload stale values while the transaction remains uncommitted.

With `beforeInvocation=false` (default), eviction runs after the cache advice observes normal method completion. Yet **"after method return" does not always mean "after transaction commit"**: it depends on which interceptor wraps which and whether the cache manager defers operations.

## 4. AOP Proxies and Advice Ordering Decide Real Timing

Both `@Transactional` and Spring Cache annotations typically execute via **AOP proxies** in standard proxy mode. Simplified, two nestings exist:

```text
Case A:
  Cache advice:
    Transaction advice:
      BEGIN
      method body
      COMMIT
    cache evict/put
=> Cache action may run after commit.

Case B:
  Transaction advice:
    BEGIN
    Cache advice:
      method body
      cache evict/put
    COMMIT
=> Cache action may run before commit.
```

Actual order depends on advice configuration and implementation; **never infer it from annotation source order** or from a single-config unit test. Default advice orders typically share low precedence, and changing `@EnableTransactionManagement(order=...)` or `@EnableCaching(order=...)` alters behavior.

### Self-Invocation Is Another Trap

```java
@Service
class ProductService {
    public void changeThenRead(long id) {
        // Call within same object bypasses Spring proxy
        readCached(id);
    }

    @Cacheable("productDetail")
    public ProductView readCached(long id) {
        return load(id);
    }
}
```

In default proxy mode, internal `this.readCached` bypasses the cache interceptor; similarly, internal calls to `@Transactional` methods may fail to start transactions as expected. Private/final methods, proxy visibility rules, and reactive contexts impose additional constraints.

A more controllable design **separates reads and writes into beans/services with clear responsibilities**, calling across public proxies—or intentionally adopts AspectJ when chosen architecturally. Always test within a real Spring context instead of guessing.

## 5. What Bugs Can Wrong Cache Eviction Timing Cause?

Suppose key `product:t9:42` holds version 7 and the database is also at v7:

```mermaid
sequenceDiagram
    participant W as Writer W
    participant DB as Database
    participant C as Redis cache
    participant R as Reader R
    W->>DB: BEGIN; UPDATE product to v8 (uncommitted)
    W->>C: DEL product key too early
    R->>C: GET key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: v7 because v8 is uncommitted
    R->>C: SET cache = v7
    W->>DB: COMMIT v8
    Note over C: Cache still holds v7 unless evicted again
```

If eviction runs before commit, readers can reload stale data. If the writer rolls back, cache misses create needless origin load. Thus **commit origin first, then invalidate** is generally the sensible baseline order.

Even so, commit → evict **still has a window**:

```text
T1 Database v7, Redis cache v7
T2 Writer COMMITs v8
T3 Before eviction, readers may hit cached v7
T4 Redis evicts v7
T5 Subsequent requests miss and reload from origin
```

Under eventual consistency with bounded staleness, the T2–T4 window can be acceptable when measured and bounded. For checkout totals, inventory reservations, or immediate permission checks, **never rely on the cache as the authoritative source** across that window.

## 6. Rollback and Dirty-Cache Risk

Trace the flow:

```text
T1 BEGIN
T2 UPDATE database: product v7 -> uncommitted v8
T3 @CachePut writes v8 to Redis
T4 A business validation throws an exception
T5 Database ROLLBACKs to v7
T6 Redis still holds v8 (if put was already sent)
```

Conversely, early `@CacheEvict` followed by transaction rollback deletes a still-valid v7 entry, raising cache misses and origin QPS. That is less severe than serving uncommitted data, though it still adds cost and race windows.

### SQL Isolation Does Not Pull Redis Into the Transaction

- `@Transactional(isolation=...)` governs how the **origin transaction** reads and writes according to the database and transaction manager.
- Under PostgreSQL `READ COMMITTED`, a `SELECT` starting before a writer COMMITs sees the older snapshot; if that loader finishes after commit without guards, it can still put stale data. `REPEATABLE READ` holds the read snapshot even longer per DB semantics without making Redis fresher.
- Redis does not participate in the active SQL transaction's isolation level.
- Each JVM's Caffeine L1 likewise has no awareness of SQL `BEGIN`/`COMMIT`.
- `@Transactional(readOnly=true)` is a provider optimization/hint, not proof that cache hits match the latest snapshot.

**Never try to fix these issues by raising SQL isolation to `SERIALIZABLE`**, because caches remain external resources outside the SQL transaction.

## 7. Option One: Transaction-Aware Cache Manager

Spring provides **`TransactionAwareCacheManagerProxy`**, wrapping a `CacheManager` so supported cache operations synchronize with the active Spring transaction.

Conceptual configuration example:

```java
@Bean(name = "cacheManager")
@Primary
CacheManager transactionAwareCacheManager(
        @Qualifier("rawProductCacheManager") CacheManager delegate) {
    return new TransactionAwareCacheManagerProxy(delegate);
}
```

This is a **component illustration**, not a complete bean configuration: the app must declare `rawProductCacheManager` (e.g., Redis or Caffeine) with proper Spring imports. Bean names/`@Primary` must match `CacheResolver` selection; when multiple managers exist, specify carefully which is wrapped. `@Qualifier` prevents the wrapper from accidentally injecting itself.

Typically, the wrapper **defers supported `put`, `evict`, and `clear`** calls until the active Spring transaction **commits successfully**. When no transaction is active, operations execute immediately.

### Before and After Wrapping

| Scenario | Unwrapped Cache | Properly Wrapped Cache |
| --- | --- | --- |
| `put` inside transaction that rolls back | Put may already be visible | Registered put may be discarded |
| `evict` inside transaction that rolls back | Evict may already have run | Registered evict may be skipped |
| Transaction commits successfully | Cache action may have run pre-commit | Cache action executes after commit |
| Redis fails executing deferred action after commit | Depends on call path | DB stays committed; origin does not auto-rollback |
| Process dies right after commit | Cache action uncertain | In-RAM callback can still be lost |

### Limitations You Must Not Ignore

1. Immediate-result operations such as `putIfAbsent`, `evictIfPresent`, or `invalidate` **cannot be deferred identically** to `put`/`evict`/`clear` in transaction-aware decorators; verify exact provider/API behavior.
2. Requires a **Spring-managed transaction bound to the matching thread/context**. Do not assume `@Async`, background tasks, or reactive transactions inherit imperative thread-local transactions.
3. Scheduling an after-commit action does not make it atomic with the DB commit. If Redis fails post-commit, the DB does not roll back.
4. In-process callbacks vanish on process crashes. When lost invalidations are unacceptable, use durable persistence such as an outbox.
5. A cache hit may bypass method execution and transaction creation depending on advice order; caches still require TTL, authorization, and version guards.
6. Caffeine L1 on other JVMs is never evicted merely because Instance A's wrapper evicted A/Redis.

**Choose the wrapper** when you need in-process deferral of supported cache writes/evictions until after commit and business rules tolerate callback loss repaired by TTLs. Never market it as a distributed transaction coordinator.

## 8. Option Two: @TransactionalEventListener(AFTER_COMMIT)

To make invalidation timing explicit:

```java
public record ProductChanged(
    String tenantId,
    long productId,
    long sourceVersion
) {}

@Service
public class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductWriteService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changeDescription(
            String tenantId, long id, String description) {
        Product product = repository.getForUpdate(tenantId, id);
        long nextVersion = repository.updateAndReturnVersion(
            product, description);
        events.publishEvent(new ProductChanged(
            tenantId, id, nextVersion));
    }
}
```

Listener:

```java
@Component
public class ProductCacheInvalidator {
    private final ProductCacheOperations cache;

    public ProductCacheInvalidator(ProductCacheOperations cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterProductCommitted(ProductChanged event) {
        cache.invalidate(
            event.tenantId(), event.productId(), event.sourceVersion());
    }
}
```

Here `ProductRepository`, `ProductCacheOperations`, and `sourceVersion` generation are illustrative abstractions. The version-incrementing update must align with **transaction boundaries, DB isolation, and reliable version sources**. Bean config, imports, and DDL are omitted, so this is not standalone runnable code.

### Understanding AFTER_COMMIT Correctly

- Events are published **inside the transaction**; `AFTER_COMMIT` listeners execute once that transaction commits successfully.
- If the transaction rolls back, `AFTER_COMMIT` listeners do not run.
- By default, when **no active transaction** exists, transaction-bound listeners are skipped unless `fallbackExecution` is enabled; test non-transactional paths explicitly.
- Listeners do not pull Redis into the SQL commit. Throwing an exception **after commit** cannot "undo" the database commit.
- In-memory events and callbacks are lost if the process crashes between commit and execution/Redis call.
- With `@Async` listeners, account for executors, context propagation, retries, and shutdown lifecycle; async execution does not confer durability.

### A Note on Database Work After Commit

In some setups, prior transaction resources remain thread-bound inside an `AFTER_COMMIT` callback. If a listener must **write and commit new DB state**, start a proper independent transaction (commonly `REQUIRES_NEW` through a separate proxy) rather than assuming the finished transaction commits new writes.

**`AFTER_COMMIT` coordinates timing well**, yet an in-process callback is insufficient when crash recovery of every invalidation event is mandatory.

## 9. Option Three: Transactional Outbox for Crash-Resilient Invalidation

For multi-instance services using Redis and Caffeine L1, a stronger design records the **change event intent** into an outbox table **inside the origin DB transaction**.

```mermaid
sequenceDiagram
    participant API as Write API
    participant DB as Database: product + outbox
    participant P as Outbox publisher
    participant Q as Broker/stream
    participant R as Redis cache consumer
    participant L as Caffeine L1 instances
    API->>DB: BEGIN
    API->>DB: UPDATE product version 18
    API->>DB: INSERT outbox ProductChanged v18
    DB-->>API: COMMIT product and outbox together
    P->>DB: Poll committed outbox rows
    P->>Q: Publish event (retryable)
    Q->>R: Consumer receives ProductChanged v18
    R->>R: Advance version floor + evict/guard cache
    R->>L: Fan-out invalidation or generation
    Note over L: Offline/lag needs TTL and reconciliation
```

If the application dies **after DB commit and before sending Redis commands**, the outbox retains the row and another publisher picks it up. Distinguish:

1. **Protected atomicity:** updating the product row and inserting the outbox row share **one origin transaction**.
2. **Not simultaneously atomic:** updating Redis, clearing every L1, acknowledging clients, or refreshing all caches.
3. **Real-world delivery:** events can be duplicated, delayed, or reordered; consumers must be idempotent with retries/backoff and reconciliation.
4. **Limits:** if the DB/outbox, broker, or consumer lags, caches remain stale across that window; endpoints requiring strict consistency must read an appropriate authoritative source.

### When to Use an Outbox?

| Need | AFTER_COMMIT Callback | Transactional Outbox |
| --- | --- | --- |
| Best-effort eviction where TTL heals within acceptable limits | Usually simple enough | Likely unnecessary |
| Must never lose **invalidation intent** on process crash | Insufficient | Appropriate |
| Multiple consumers, multi-region/instance fan-out, replay needed | Requires building extra infrastructure | Fits naturally with broker/consumers |
| Want DB and Redis to commit atomically at one instant | Cannot achieve | **Also cannot achieve** |
| Track backlog/retries per event ID | Must build separately | Straightforward to implement |

An outbox adds storage, publisher, consumer, metric, and error-handling overhead; adopt it where guarantees justify the cost rather than applying it mechanically to every cache namespace.

## 10. Spring JDBC Example: Writing Data and Outbox in One Transaction

In PostgreSQL, a `product` table increments `source_version` on each update, and `outbox_event` stores event ID, tenant, product ID, version, and creation timestamp. Both write through **the same datasource and transaction manager**.

```sql
-- Illustrative tables: add proper constraints/foreign keys/indexes.
CREATE TABLE product (
    tenant_id        text NOT NULL,
    product_id       bigint NOT NULL,
    description      text NOT NULL,
    source_version   bigint NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE outbox_event (
    event_id         uuid PRIMARY KEY,
    tenant_id        text NOT NULL,
    product_id       bigint NOT NULL,
    source_version   bigint NOT NULL,
    event_type       text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    published_at     timestamptz NULL
);
```

Write path:

```java
@Service
public class ProductCommandService {
    private final NamedParameterJdbcTemplate jdbc;

    public ProductCommandService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void changeDescription(
            String tenantId, long productId, String description) {
        MapSqlParameterSource p = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("productId", productId)
            .addValue("description", description);

        Long version = jdbc.queryForObject(
            """
            UPDATE product
            SET description = :description,
                source_version = source_version + 1
            WHERE tenant_id = :tenantId
              AND product_id = :productId
            RETURNING source_version
            """,
            p,
            Long.class);

        if (version == null) {
            throw new IllegalStateException("Missing committed version");
        }

        jdbc.update(
            """
            INSERT INTO outbox_event (
                event_id, tenant_id, product_id,
                source_version, event_type
            )
            VALUES (
                :eventId, :tenantId, :productId,
                :version, 'PRODUCT_CHANGED'
            )
            """,
            new MapSqlParameterSource()
                .addValue("eventId", UUID.randomUUID())
                .addValue("tenantId", tenantId)
                .addValue("productId", productId)
                .addValue("version", version));
    }
}
```

**Assumptions to note:** relies on PostgreSQL `UPDATE ... RETURNING`, Spring JDBC, and a matching transaction manager. If no matching row exists, `queryForObject` throws an empty-result exception that should be mapped to a domain error. Imports and config classes are omitted to highlight the atomic DB update + outbox insert. Both SQL statements sharing one transaction protect **both product and outbox**: if the outbox insert fails, the product update rolls back.

### Publisher and Consumer

- Publishers **claim bounded batches** of unpublished outbox rows, preventing uncoordinated multi-worker overlap.
- Publish to the broker and mark sent per chosen semantics; crashes between publish and updating `published_at` mean **events can be replayed**.
- Consumers use `eventId` for deduplication if needed, and more importantly use `sourceVersion`/generation to ignore older events arriving after newer ones.
- Redis and Caffeine must invalidate using exact tenant/key/schema context; events must never leak data across tenants.
- On Redis failures, consumers retry with backoff and visibility; never drop events on transient timeouts.
- After disconnections, consumers/instances reconcile versions or rely on bounded TTLs as a safety net.

**Never advertise an outbox as "end-to-end exactly once".** It delivers **at-least-once processing with idempotency** and crash recovery; ultimate correctness relies on consumer/sink design and versioning.

## 11. Cache Update Before vs. After Commit: Choosing One Consistent Path

Strategy comparison:

| Strategy | Best Fit | Remaining Risks |
| --- | --- | --- |
| **Write DB, then evict cache post-commit** (cache-aside) | Frequently read data with clear origin ownership | Commit→evict lag, lost events, stale refills, cross-instance L1 |
| **Write DB, then put new snapshot post-commit** | Reliable source versions with regression guards | Writer/reader races, failed cache puts, replica lag |
| **Transaction-aware put/evict inside one Spring tx** | Deferring cache calls post-commit in-process | Process crash, multi-instance L1, sink failures |
| **Versioned outbox invalidation** | Crash-resilient retries and replay | Eventual consistency, consumer lag, operational overhead |
| **Update cache before DB commit** | Rarely justified for decision-making copies | Dirty cache / rollback races; avoid by default |
| **Commit origin and return response; cache best-effort** | Write paths prioritizing origin correctness | Read-after-write from stale caches; needs version floor for monotonic reads |

In many Spring Boot apps, the most manageable starting point is **commit database first, then evict cache**, backed by TTLs, single-flight, and invalidation. When version monotonicity is required, add explicit guards or authoritative read paths.

## 12. Stale Refill: Commit Then Evict Is Still Not Enough

A classic race:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: sourceVersion 7
    Note over R: Pause before PUT
    W->>DB: COMMIT version 8
    W->>C: DEL key after commit
    R->>C: SET key = version 7
    Note over C: Version 7 resurrects after invalidation
```

**This bug occurs even when the writer's invalidation runs strictly after commit.** When R read version 7 prior to commit, 7 was valid at that moment. Putting it after version 8's invalidation regresses the cache.

### Mitigations

1. **Version floor/tombstone:** when origin commits v8, publish `minAcceptableVersion=8`. Loader R carrying v7 is rejected at put time.
2. **Generation namespaces:** events bump generation g3 → g4; loaders started under g3 cannot write into keys serving g4.
3. **CAS at the Redis/cache sink:** compare version/generation and write atomically rather than separate client `GET` then `SET`.
4. **Read-your-writes / monotonic reads:** pass `minimumVersion` via caller/session and bypass cached copies below that threshold.
5. **Read a sufficiently fresh origin:** when replicas lag and v8 is needed, wait boundedly for replica catch-up or route to primary/consistent sources.
6. **Never rely on caches for strong decisions:** checkout payments, inventory holds, and authorization must validate against the authoritative origin.

Comparing candidates solely against **currently stored cache entries** is insufficient: after `DEL`, the key is empty, leaving no v8 to compare against. Version floors/generations must be maintained as metadata **independent of evicted payloads**, with adequate lifetime and durability.

## 13. Redis Lua Example: Version Guard at the Write Sink

Suppose each resource stores:

```text
product:{t9:42}:min-version -> "8"
product:{t9:42}:payload     -> serialized ProductView
```

Both keys share hash tag `{t9:42}` so multi-key Lua scripts run within **a single Redis Cluster slot**.

```lua
-- KEYS[1] = version floor
-- KEYS[2] = payload
-- ARGV[1] = candidate version
-- ARGV[2] = serialized payload
-- ARGV[3] = payload TTL (milliseconds)

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("INVALID_ARGUMENT")
end

local currentFloor = redis.call("GET", KEYS[1])
if not currentFloor then
    return -2 -- no trustworthy floor: never assume version 0
end
local minimum = tonumber(currentFloor)
if not minimum then
    return redis.error_reply("INVALID_VERSION_FLOOR")
end
if incoming < minimum then
    return 0 -- reject stale candidate
end

redis.call("SET", KEYS[2], ARGV[2], "PX", ttlMs)
redis.call("SET", KEYS[1], ARGV[1])
return 1
```

This script protects check-and-set **within the matching Redis shard/slot**; it **does not** form a transaction with the database or Caffeine on other JVMs. Seeding `min-version` from an authoritative source, handling distinct payloads at identical versions, preserving markers across Redis evictions/failovers, and enforcing authorization require separate design.

An after-commit invalidation consumer can atomically advance the floor to v8 and delete the v7 payload in the same slot. Merely running `DEL payload` discards proof that v8 committed, letting a v7 loader repopulate; never equate eviction with monotonic version enforcement.

### Redis Failover Also Affects Guards

Redis replication is usually asynchronous; if a primary accepts floor v8 and fails over to a replica lacking it, the floor can regress. Where correctness depends on that marker, add recovery/reconciliation against the authoritative origin, explicitly model failures, or fail closed. A Redis Lua script never replaces origin transactions.

## 14. Caffeine L1 + Redis L2: Invalidation Must Reach Every Tier

Multi-instance topology:

```text
Product API A: Caffeine L1 A
Product API B: Caffeine L1 B
Product API C: Caffeine L1 C
             \       |       /
              Redis L2 (shared)
                    |
              Product database
```

After A commits v8:

- A can evict Redis L2.
- A can evict **A's own Caffeine L1**.
- **B and C still hold L1 version 7** without invalidation fan-out or version checks.
- If B loses its pub/sub connection, B can miss events.
- If B started loading v7 pre-commit, B can still refill L1 after the event unless generation guards exist.

### Multi-Tier Risk Matrix

| Failure Point | Why It Happens | Mitigation |
| --- | --- | --- |
| Redis evicted, Caffeine B holds v7 | Local caches do not auto-sync | Pub/sub/streams, short L1 TTL, version/generation reconciliation |
| Redis holds v8, Caffeine C serves v7 | L1 hit skips querying L2 | Enforce staleness contracts; bypass L1 when newer versions are required |
| B offline during event | Best-effort notifications dropped | Replay/durable events or verify generation upon reconnect |
| Slow replica loader refills L2 with v7 | Replica lagged behind commit v8 | Version floor, primary reads, bounded retries |
| Overly broad global invalidation | Clearing an entire region triggers miss storms | Key/partition eviction, batching, TTL jitter, rate limits |
| L1/L2 TTLs reset differently | Promoting L2 to L1 resets source age to 0 | Carry `sourceLoadedAt`/`hardExpiresAt` across all tiers |

`TransactionAwareCacheManagerProxy` on service A **does not synchronize transactions with B/C's Caffeine caches**, even when Redis is evicted strictly after commit.

## 15. Transaction Propagation Alters Commit Timing

A common pitfall arises when outer and inner methods use different transaction propagation levels.

```java
@Transactional
public void outerWorkflow() {
    updateSomething();
    innerService.commitIndependentChange();
    // Outer may roll back afterward
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void commitIndependentChange() {
    // Commits independently if called through a proper Spring proxy.
}
```

With genuine `REQUIRES_NEW`, the inner transaction can **commit even if the outer workflow rolls back**. An `AFTER_COMMIT` event published inside the inner method fires earlier than the outer workflow's final outcome. That obeys Spring semantics yet breaks assumptions if business logic assumes all steps commit together.

Other cases:

- `REQUIRED` joins an active transaction when sharing a compatible transaction manager.
- `NESTED` uses savepoints where supported by the transaction manager/resource; never assume cache actions support equivalent savepoint rollbacks.
- `@Async` switches execution threads; imperative transaction context generally does not propagate across threads.
- Calling a method directly within the same bean **bypasses the proxy**, skipping propagation and cache advice alike.
- Two different databases/transaction managers do not form a distributed transaction just because both methods carry `@Transactional`.

**Always confirm "whose transaction commit" before claiming "evict after commit".**

## 16. @Cacheable(sync=true) Does Not Solve Write Transactions

Spring Cache provides:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView read(String tenantId, long productId) {
    return catalogRepository.load(tenantId, productId);
}
```

`sync=true` asks the provider to synchronize concurrent computations for the same key within its capabilities. It helps mitigate **concurrent cache misses** inside that provider, yet:

- Does not create a Redis–database transaction.
- Does not guarantee cluster-wide single-flight across JVMs or Redis shards.
- Does not prevent a writer from committing while a slow loader is about to put.
- Does not handle Redis failovers or stale replica reads.
- Does not replace authorization, `sourceVersion`, or stale/hard TTL policies.

When multiple methods or caches access the same resource, verify real provider behavior and routing. Under heavy load, combine single-flight, backpressure, bounded executors, and write-side version guards rather than trusting one annotation attribute.

## 17. Multiple Caches in @Caching Still Lack Multi-Cache Atomicity

```java
@Caching(evict = {
    @CacheEvict(cacheNames = "productDetail", key = "#tenantId + ':' + #id"),
    @CacheEvict(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
})
public void updateProduct(String tenantId, long id) {
    // ...
}
```

`@Caching` declares multiple evictions, yet **does not make** two cache managers, Redis shards, or cache names delete atomically. One eviction can succeed while the next fails. Using `allEntries=true` clears whole caches and induces miss storms; when a single product changes, prefer fully scoped per-key eviction of genuinely affected projections.

When multiple Redis keys must update in a single Redis Cluster Lua script, all keys must map to the **same hash slot**. Even a single-slot script does not atomically update Caffeine on other JVMs or the SQL database.

For multi-aggregate projections, define **dependency graphs and version schemas** so outbox consumers know every affected key rather than maintaining brittle hardcoded cache lists.

## 18. Writing Data and Returning Results After Commit

Write APIs often need **read-your-writes**: after receiving a successful update response, subsequent reads must see at least the newly committed version. With eventually consistent caches:

```text
T1 API updates DB, COMMITs sourceVersion=18
T2 API returns 200 OK with version=18
T3 User GETs via instance B; Caffeine L1 B still has v17
T4 User sees old data, violating "I just edited this"
```

One design returns `minVersion=18` in the response/session and checks on the read path:

```text
read(key, minimumVersion=18):
    validate permission for current caller
    l1 = caffeine.get(key)
    if usable(l1) && l1.sourceVersion >= minimumVersion:
        return l1.value

    l2 = redis.get(key)
    if usable(l2) && l2.sourceVersion >= minimumVersion:
        maybeFillL1(l2)
        return l2.value

    return readAuthoritativeSourceAtLeast(key, minimumVersion)
```

This is **pseudocode**: define `usable` using hard deadlines, business validity, and permissions. If read replicas lag, route to primary, wait within a bounded deadline, or fail per contract—never silently downgrade `minVersion`.

For financial transactions or inventory reservations, the origin database/service must enforce invariants inside the transaction; cached responses never prove transaction commits.

## 19. When the Cache Provider Fails After Commit

A database transaction commits, then the post-commit Redis eviction times out. Possible states:

| Redis Response | Actual State Could Be | How to Handle |
| --- | --- | --- |
| Success | Evict/put applied on Redis primary | Still monitor L1 and replicas |
| Timeout | Command may not have run, or ran and lost ACK | Budgeted idempotent retry; retain event/outbox for reconciliation |
| Redis unavailable | Cache holds stale data or misses depending on state | Never roll back a committed DB write; protect read path |
| Redis failover | Recently ACKed state may be lost depending on config | Version reconciliation, TTLs, explicit failure model |
| Duplicate consumer event | Event replayed after crash/retry | Idempotent invalidation, version guards, deduplication where needed |

**Never assume throwing an exception from an `AFTER_COMMIT` callback rolls back the database.** Post-commit failures leave the commit intact; design response and retry semantics so callers do not blindly resend non-idempotent updates.

When invalidation intent must never be lost, outbox rows serve as durable evidence for retries. For narrow staleness budgets, monitor TTL and invalidation lag; when current versions cannot be proved, critical read paths **fail closed or read the authoritative source**.

## 20. Testing Against Real Transactions, Not Mocked Annotations

Tests that mock repositories and assert `@CacheEvict` was invoked never prove commit ordering. Run integration tests with **real Spring proxies, transaction managers, test cache providers, and controllable clocks**.

| Test | Scenario | Expected Verification |
| --- | --- | --- |
| **Successful commit** | DB updates v8, transaction commits | Cache action takes effect only at the designed post-commit point |
| **Rollback after mutation** | UPDATE then throw before commit | DB stays v7; uncommitted v8 is never put |
| **Evict beforeInvocation** | Evict before update, update rolls back | Confirms miss/stale-reload risk; not used as post-commit guarantee |
| **AOP advice order** | Vary `@EnableCaching`/`@EnableTransactionManagement` order | Pinpoints exact cache execution relative to COMMIT |
| **Self-invocation** | Bean calls its own annotated method directly | Exposes proxy bypass rather than passing falsely |
| **Transaction-aware wrapper** | Put/evict across commit and rollback | Deferrable operations defer; immediate operations behave as documented |
| **Transactional listener** | Publish event in committing vs. rolling-back tx | `AFTER_COMMIT` listener runs only on commit |
| **No transaction** | Publish event outside tx | Verifies `fallbackExecution` and chosen behavior |
| **Crash after commit** | Write DB/outbox, halt process before Redis | Outbox preserves event; publisher recovers it |
| **Duplicate/out-of-order** | v9 arrives before v8 | Consumer never regresses versions |
| **Read-fill race** | Reader loads v7, writer COMMITs v8 + evicts, reader puts v7 | Guards prevent version regression |
| **Redis timeout unknown outcome** | Evict runs yet reply is lost | Retries cause no unsafe side effects |
| **Multi-instance Caffeine** | A invalidates, B retains L1 v7 | B does not breach stale/`requiredVersion` contracts |
| **Replica lag** | DB primary v8, replica v7 | Endpoints needing v8 never serve v7 |
| **`@Async` listener** | Executor delay, shutdown/failover | No false assumptions of tx context or durable delivery |
| **Permission revocation** | Cache retains data after rights change | Cached hits never bypass permission checks |
| **Cache stampede** | 2,000 requests miss simultaneously after event | Single-flight/source bulkhead, bounded queue, stable p99 |

### The `@Transactional` Trap in Integration Tests

In Spring Test, a test method annotated `@Transactional` normally **rolls back when the test finishes**. When testing `AFTER_COMMIT` listeners, a test that always rolls back never triggers the callback you want to observe.

Use instead:

- Tests without method-level `@Transactional` so the service commits normally.
- `TestTransaction` with `flagForCommit()` / `end()` when controlling test transactions explicitly.
- Inspect cache state after **real COMMIT**, not mid-transaction before commit completes.

Use latches and fake clocks for concurrency tests instead of random `Thread.sleep` calls so you deterministically pause the reader before put while the writer commits and invalidates.

## 21. Metrics Needed to Prove Cache–Transaction Consistency

| Metric / Trace | Question |
| --- | --- |
| `db_transaction_commit_total` / `rollback_total` | Is the origin actually committing or rolling back? |
| `cache_update_after_commit_total` | How many post-commit callbacks succeed? |
| `cache_after_commit_failure_total` | How often does Redis/cache fail after DB commit? |
| `outbox_pending_events` / `outbox_oldest_age_seconds` | Are events unprocessed or backing up? |
| `invalidation_commit_to_apply_lag_ms` | How long from commit until Redis/L1 stop serving old data? |
| `cache_source_version_mismatch_total` | Are caches returning candidates older than `requiredVersion`? |
| `cache_stale_write_rejected_total` | How many stale loaders did CAS/generations block? |
| `cache_serve_age_ms` / `hard_expired_rejected_total` | Are TTLs and hard deadlines enforced? |
| `l1_valid_hit_ratio` / `l2_valid_hit_ratio` | Which tier serves valid data? |
| `origin_qps` / `origin_latency_p99` | Are invalidations overloading the database? |
| `cache_refresh_failure_total` / `cache_load_coalesced_total` | Are errors and single-flight measured? |
| `redis_timeout_total` / `redis_eviction_total` | Is Redis hurting availability or evicting guard markers? |
| `consumer_duplicate_event_total` / `consumer_replay_total` | Are outbox/consumers truly idempotent? |
| `api_latency_p95/p99` / `api_error_rate` | What do users experience after writes/commits? |

**Define lag precisely:** emitting an event at T2 does not prove all Caffeine L1 instances invalidated at T2. Measure across read tiers and commit, publish, consume, and apply timestamps; account for clock skew when comparing timestamps across hosts.

Never put individual `productId`, `userId`, or raw cache keys into unbounded metric labels. Use cache name, event type, stage, instance/shard, outcome, and failure class; reserve key details for sampled traces/logs without leaking sensitive data.

## 22. Spring Integration Decision Matrix

| Requirement | Tool / Approach | Preconditions |
| --- | --- | --- |
| Cache a read with simple TTL | `@Cacheable` + provider | Proper keys, authorization, invalidation, freshness policy |
| Best-effort post-commit eviction in-process; lost callbacks heal within bounds | `TransactionAwareCacheManagerProxy` or `@TransactionalEventListener(AFTER_COMMIT)` | Test advice order, post-commit errors, TTL/repair |
| Must preserve invalidation intent across process crashes | Transactional outbox / CDC | Publisher, retries, idempotent consumer, backlog metrics |
| Multiple Caffeine L1 caches across instances | Event fan-out + generation/TTL/reconciliation | Never evict Redis alone |
| Read-your-writes or monotonic reads | `sourceVersion`/`minVersion` on read path | Bypass stale, read sufficiently fresh origin when needed |
| Prevent stale refills post-commit | Version floor/tombstone, generation, sink CAS | Metadata with sufficient lifetime and durability |
| Authoritative inventory/price/balance commits | Origin transactions / conditional updates | Never trust cache or distributed locks as source of truth |
| Update/evict across multiple cache names/shards | Orchestration + retry/reconciliation | `@Caching` does not create atomic multi-cache ops |
| Latency and origin load during invalidation spikes | Single-flight, bounded executors, allowed staleness, TTL jitter | Never serve entries violating hard deadlines/permissions |

## 23. Hands-On Exercise: Product API with L1/L2 Caching

An e-commerce system runs **4 Spring Boot instances**, each with Caffeine L1, shared Redis L2, and PostgreSQL as the Catalog source of truth. Product descriptions have a 5-minute hard TTL; every commit increments `source_version`. Read APIs allow bounded description staleness per contract, yet **checkout pricing must be confirmed by authoritative Pricing**.

Currently, the team wrote:

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#result.key()")
public ProductView changeProduct(...) {
    // Updates database, builds ProductView, and returns it.
}
```

During one deployment:

1. 10:00:00 — Caffeine B and Redis hold product version 17.
2. 10:00:01 — Writer A BEGINs and updates to v18, uncommitted.
3. 10:00:02 — Cache advice puts v18 depending on configured ordering.
4. 10:00:03 — Database business check fails; transaction rolls back.
5. In another update, DB commits v19, then A crashes before Redis eviction.
6. Reader C loads v18 before v19 commits, pauses, and puts v18 after consumers evicted v19.
7. Caffeine B misses a Redis pub/sub notification due to a dropped connection.

**Tasks:**

1. Explain why `@Transactional` fails to roll back Redis/Caffeine in step 4.
2. Analyze both nestings of cache advice and transaction advice; why does `@CacheEvict(beforeInvocation=false)` not mean "guaranteed after commit"?
3. Compare `@CachePut` with cache-aside (`update DB → commit → evict`). When can post-commit put be reasonable?
4. Propose `TransactionAwareCacheManagerProxy` or `@TransactionalEventListener(AFTER_COMMIT)` for best-effort scenarios; list each approach's limits.
5. Design an outbox table with event ID, tenant, product ID, `sourceVersion`, and status; prove product update + outbox insert run in one transaction.
6. When A crashes in step 5, how does the outbox recover? Why can duplicate events still be published?
7. In step 6, why is **commit then evict** insufficient? Design a `sourceVersion` floor/generation or CAS and test it with latches.
8. In step 7, does evicting Redis guarantee Caffeine B stopped serving v17? How do TTLs, fan-out, and reconciliation help?
9. After a user updates to v19, how should the next read avoid seeing v18? Describe `minVersion` and the read path.
10. Design real Spring integration tests for commit/rollback, advice order, self-invocation, and `AFTER_COMMIT`; explain the auto-rollback `@Transactional` test trap.
11. List metrics for outbox lag, post-commit Redis failures, stale write rejections, L1/L2 version mismatches, origin QPS, and API p99.
12. If Redis is temporarily down when the DB already committed, may the write API claim "transaction rolled back"? How should errors/success be defined?

**Hint:** The database is the source of truth. For product descriptions, transaction-aware caching or post-commit listeners plus TTLs are a starting point; if crash recovery is mandatory, use an outbox. Across multiple L1s, combine fan-out with reconciliation. For checkout pricing or inventory, never base decisions on stale caches.

## 24. Pre-Deployment Checklist

- [ ] Identified the active transaction manager, authoritative source, and true `@Transactional` scope.
- [ ] Never conflated "method return" with "database committed"; verified AOP advice ordering in tests.
- [ ] Never assumed Redis/Caffeine commit or roll back with JDBC/JPA.
- [ ] Verified `@CachePut` does not write uncommitted values and `@CacheEvict` does not run too early.
- [ ] Confirmed `beforeInvocation=true` is not mistaken for an `AFTER_COMMIT` mechanism.
- [ ] Eliminated self-invocation bypassing `@Transactional`/`@Cacheable` proxies.
- [ ] Used transaction-aware decorators or post-commit mechanisms where needed, knowing which operations cannot defer.
- [ ] Defined policies for `AFTER_COMMIT` listeners when no transaction exists and when callbacks fail.
- [ ] Implemented an outbox/CDC if invalidation intent must survive crashes.
- [ ] Built idempotent outbox consumers with retries, version ordering, and backlog monitoring.
- [ ] Avoided claiming outboxes make database and Redis commits atomic.
- [ ] Included full tenant/key/schema context in invalidations to prevent cross-tenant mistakes.
- [ ] Provided cross-instance Caffeine L1 invalidation or TTL/generation reconciliation.
- [ ] Enforced hard deadlines, business validity, and independent authorization checks outside cache hits.
- [ ] Added version floors/tombstones/generations/CAS to block post-commit stale refills.
- [ ] Avoided treating Redis failover, replica lag, or callback success as proof of absolute freshness.
- [ ] Enforced `minVersion` and fresh origin reads on endpoints requiring read-your-writes/monotonic reads.
- [ ] Protected mass cache misses with single-flight, bounded executors, and origin backpressure.
- [ ] Tested COMMIT, ROLLBACK, AOP order, `AFTER_COMMIT`, crashes, races, multi-instance setups, and Redis outages.
- [ ] Instrumented commit-to-invalidation lag, event backlog, version mismatches, cache errors, origin QPS, and API p95/p99.

## Conclusion

**Coordinating caches with `@Transactional` is fundamentally a boundary problem between committed origin state and non-transactional replicas.** Spring Cache annotations concisely declare lookups, puts, and evictions, yet do not automatically restrict Redis/Caffeine mutations to post-commit. Transaction-aware cache managers or `@TransactionalEventListener(AFTER_COMMIT)` handle in-process post-commit timing, while transactional outboxes preserve invalidation intent across crashes. Still, stale-refill races, replica lag, multi-instance L1 caches, and post-commit failures require `sourceVersion`/generation/CAS guards, TTLs, and reconciliation. Apply caching only on read paths whose correctness, freshness, and authorization contracts hold; always enforce critical transactional invariants at the authoritative origin.
