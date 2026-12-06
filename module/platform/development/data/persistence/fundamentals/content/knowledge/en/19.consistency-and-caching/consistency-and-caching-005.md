# Updating or Invalidating Cache After Successful Persistence

## 1. Why Can a Successful Database Write Still Return Stale Data?

Suppose a Java e-commerce application has a product record in PostgreSQL:

```text
Database: product LAPTOP-01, price = 20.000.000, version = 7
Redis cache: product LAPTOP-01, price = 20.000.000, version = 7
```

An administrator updates the price to 19,000,000 VND. The database write transaction executes `COMMIT`, yet the next read API call still fetches 20,000,000 from the cache. Users see stale information even though the update succeeded.

The reason is that **database and cache have separate data lifecycles**. An `UPDATE` in the database does not automatically update copies sitting in application memory, Redis, CDNs, or other cache tiers. To control freshness, the application must explicitly define **when** cache updates/invalidations happen, **who** executes them, **how** recovery works on failure, and **what** contention concurrent reads can cause.

This lesson sits in the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Within the Java persistence boundary, it ties together transactions, durable reads/writes, connection failures, concurrency, security, performance, and resilience.

> **Opening principle:** only publish new cache results based on a database change that has committed successfully. Yet **acting after commit is still not enough to guarantee every read is latest**; you must also account for sync lag, invalidation failures, and concurrent execution schedules.

## 2. Identifying the Authoritative Data Source and Freshness Contract

In the standard model, the **transactional database is the authoritative source** (*source of truth*), while the cache is a copy optimizing read speed. Caches can be wiped and rebuilt without losing core business data. If a cache instead holds data saved nowhere else—such as a write-behind queue—it is no longer purely a discardable copy; durability and recovery requirements must be designed separately.

Before implementing, answer:

1. **What is read?** A single row by ID, a filtered list, aggregated results, or authorization data?
2. **What is written?** One row's value, multiple tables in a transaction, or an external system outside the database?
3. **How fresh must reads be?** A few seconds stale acceptable, *read-your-writes* for the updater, or every read after write completion must see the new state?
4. **At what point is success declared?** After `UPDATE`, after DB `COMMIT`, after cache invalidation, or after replicas observe the new data?
5. **What happens on cache error?** Still report DB write success, report syncing status, or forbid stale reads?

| Business Requirement | Typically Suitable Read Approach | Pitfalls |
| --- | --- | --- |
| Product catalog, a few seconds lag acceptable | Cache-aside, TTL, and post-commit invalidation | Must document acceptable lag |
| Viewing content just edited by self | Read primary after write or guarantee read-your-writes | Merely deleting Redis keys may fail if reading a lagging replica |
| Checking recently revoked permissions | Trustworthy source or strong version/fence mechanism | Stale cache can become a security vulnerability |
| Checking balance to approve a transfer | Authoritative DB transaction/constraints | Never use cache as final proof allowing a write |
| Non-real-time summary report | Cache results by data cutoff, refresh asynchronously | Must disclose snapshot timestamp |

**Consistency within a DB transaction** differs from **consistency between DB and cache**. `SERIALIZABLE` can protect a write rule inside the database, yet **does not automatically make Redis update atomically with the DB commit**.

## 3. Three Common Strategies: Cache-Aside, Write-Through, Write-Behind

### Cache-Aside / Lazy Loading

Read flow:

```text
GET /products/LAPTOP-01
  -> check Redis
  -> if cache hit: return data
  -> if cache miss: SELECT from DB
  -> store result in cache with appropriate TTL
  -> return result
```

The write flow is usually **update DB in a transaction, commit, then invalidate the key**. The next read on cache miss reloads from DB. This is popular because the database remains primary and not all cache copies need updating during writes.

### Write-Through

A coordinating component writes DB and updates cache under a defined contract. It can **return success after both steps complete**, yet if DB and cache are two independent systems, **there is no cross-system atomicity simply from calling them back-to-back**. The DB may commit and Redis update fail; or Redis may change while DB rolls back if ordered improperly.

### Write-Behind / Write-Back

The application writes first to a cache/queue and flushes to the database later. This can lower latency, but alters the cache's role: data living solely in cache/queue can be lost if that tier is not durable enough. It requires reliable queues, operation ordering, deduplication, retries, and recovery. Never use write-behind for operations demanding DB commit before the API reports success unless the design actually meets that commitment.

| Strategy | Main Write Point | Pros | Limitations |
| --- | --- | --- | --- |
| Cache-aside + evict | Database then invalidate cache | Simple, cache rebuildable | Stale window, reload races, evict failures |
| Cache-aside + refresh | Database then load and write new value to cache | Can reduce post-write cache misses | Slow updates can overwrite newer values |
| Write-through | DB + cache coordinator | Post-write read experience can be smoother | No automatic distributed transaction |
| Write-behind | Cache or intermediate log first | Fast ACK, write batching | Complex durability, ordering, and error handling |

**Updating cache** vs. **invalidating cache** are two choices. Which to pick depends on key simplicity, ability to compute all affected views, and freshness commitments.

## 4. Why Should You Not Evict or Put Before Transaction Commit?

Suppose the DB holds `price=20`; transaction T1 is changing `price=19` without committing yet.

### Bad Schedule A: Evict Before Commit

```mermaid
sequenceDiagram
    participant W as T1 - Writer
    participant D as Database
    participant C as Cache
    participant R as T2 - Reader
    W->>D: BEGIN; UPDATE price=19 (uncommitted)
    W->>C: DELETE product key
    R->>C: GET key -> MISS
    R->>D: SELECT price (READ COMMITTED)
    D-->>R: 20 (old committed value)
    R->>C: SET key = 20
    W->>D: COMMIT
    Note over C,D: DB=19 yet cache is 20
```

T1 deleted the cache too early. T2 hits a miss, reads the still-valid old state at that instant, and reloads the old price **before DB commits**. Without a post-commit eviction step, the cache can stay stale until TTL expires or another update occurs.

### Bad Schedule B: Update Cache Before Commit Then Roll Back

```text
T1: BEGIN; UPDATE products SET price=19  -- uncommitted
T1: SET Redis product=19
T2: GET Redis product -> 19
T1: ROLLBACK
Result: database=20, Redis=19
```

This leaves the cache holding **a value that was never committed**. A DB transaction rollback does not automatically roll back completed Redis commands.

### Practical Rule

**Do not apply cache mutations based on new data before successful DB commit**, unless using a separately designed and verified distributed transaction mechanism. Do not rely on callbacks “right after calling `repository.save`” because an ORM can defer SQL until flush/commit, and even executed SQL can still roll back.

## 5. Basic Flow: Commit DB First, Evict Cache After

With cache-aside, the cleaner sequence is:

```mermaid
sequenceDiagram
    participant A as Java API
    participant D as Database
    participant C as Redis / Cache
    A->>D: BEGIN
    A->>D: UPDATE product + bump version
    A->>D: COMMIT
    D-->>A: Commit succeeded
    A->>C: EVICT product key
    C-->>A: Evicted
    A-->>A: Return result per API contract
```

Properties of this sequence:

- If the DB rolls back, the cache **is never updated with uncommitted state**.
- If the DB commits, deleting the cache allows the next read to fetch the new value **if the read source has also caught up**.
- There is **a window between DB commit and evict** where the cache still holds stale data.
- If the process dies right after commit or Redis errors, the eviction **might never occur** if held only in application memory.
- Even when eviction succeeds, a reader that queried the DB before commit can still put old data into the cache **after eviction**; this race must be handled when high freshness is required.

Thus saying “evict after commit guarantees data is definitely fresh” is **too strong**. It is an important ordering rule, not a strong consistency guarantee between DB and cache.

## 6. Example Data Model: Versioned Product

Using PostgreSQL as an example for a multi-tenant e-commerce application:

```sql
CREATE TABLE catalog_products (
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    price NUMERIC(18, 2) NOT NULL CHECK (price >= 0),
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, sku)
);
```

Rules:

- `tenant_id` comes from a trusted authenticated context; never trust arbitrary client-supplied tenants.
- `sku` identifies the product within the tenant.
- `price` uses `NUMERIC`/Java `BigDecimal` to avoid binary floating-point rounding errors with money.
- `version` increases monotonically across updates to a row, serving change detection, optimistic locking, and distinguishing newer vs. older cache values.
- `updated_at` helps display update times, yet **does not replace `version`** for ordering comparisons: timestamps have finite resolution and independent clocks, can collide, or fail to reflect commit order across sources.

Example price-change command checking expected version:

```sql
UPDATE catalog_products
SET price = :new_price,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND version = :expected_version
RETURNING version;
```

If zero rows return, the product might be missing or the version stale; the use case should distinguish these per contract. A successful `UPDATE` **is not yet** commit: the transaction must finish and its outcome be recorded before publishing cache changes.

Cache keys should isolate tenants explicitly, e.g., `catalog:{tenantId}:{sku}`. When using Redis Cluster and multiple keys need atomic operations in a Lua script, ensure those keys land in the same script hash slot rather than assuming cross-slot operations are atomic.

## 7. Spring Transactions: Registering Post-Commit Invalidation

In Spring Framework, code running **inside** a `@Transactional` method executes before the transaction interceptor finishes committing. Thus a `cache.evict(...)` call placed right after `repository.update(...)` inside that method **can run before commit**.

An explicit way to defer eviction is `TransactionSynchronization.afterCommit()`.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

interface ProductCache {
    void evict(UUID tenantId, String sku);
}

@Service
public class ChangePriceService {
    private final JdbcTemplate jdbc;
    private final ProductCache cache;

    public ChangePriceService(JdbcTemplate jdbc, ProductCache cache) {
        this.jdbc = jdbc;
        this.cache = cache;
    }

    @Transactional
    public long changePrice(
            UUID tenantId, String sku, BigDecimal newPrice,
            long expectedVersion) {
        if (tenantId == null || sku == null || sku.isBlank()
                || newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid product update");
        }
        List<Long> versions = jdbc.query(
                """
                UPDATE catalog_products
                SET price = ?, version = version + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE tenant_id = ? AND sku = ? AND version = ?
                RETURNING version
                """,
                (rs, rowNum) -> rs.getLong("version"),
                newPrice, tenantId, sku, expectedVersion);

        if (versions.isEmpty()) {
            throw new IllegalStateException("Product missing or stale version");
        }
        long nextVersion = versions.get(0);

        // Register in the running transaction; do not evict here directly.
        if (!TransactionSynchronizationManager.isSynchronizationActive()
                || !TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException("No active transaction");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        try {
                            cache.evict(tenantId, sku);
                        } catch (RuntimeException cacheFailure) {
                            // Log/metric/alert here in production.
                            // Do not pretend DB rollback will occur.
                            // TTL is fallback, not an instant fix guarantee.
                        }
                    }
                });
        return nextVersion;
    }
}
```

Conditions for this snippet to behave as intended:

1. The method call must **actually pass through** Spring's transaction interceptor; self-invocation under standard proxy configuration can bypass `@Transactional`.
2. `JdbcTemplate` and the transaction manager must use **the same managed `DataSource`**.
3. The mapper/driver/PostgreSQL must support `UPDATE ... RETURNING` as shown. That syntax is PostgreSQL-specific, not portable across every DBMS.
4. `afterCommit` runs only **after** the transaction manager receives a successful commit. Under normal flow, `afterCommit` does not execute on rollback.
5. If the process dies between commit and callback, or the callback fails, **there is no durable job record** ensuring eviction retries. This simple design fits when TTL-bounded staleness is acceptable, not for all strict guarantees.

The illustrative code intentionally catches cache errors to avoid turning a successful DB commit into an ambiguous API exception. Production code must emit metrics/alerts and have a repair strategy proportional to criticality; **never swallow errors without observability**. If you choose to throw from `afterCommit`, callers may see request failures **after the DB already committed**, causing duplicate retries without idempotency.

### `@TransactionalEventListener(phase = AFTER_COMMIT)`

Another organization publishes an internal event inside the transaction and handles it after commit:

```java
public record ProductPriceChanged(java.util.UUID tenantId, String sku) {}

// Inside @Transactional service, after valid UPDATE:
publisher.publishEvent(new ProductPriceChanged(tenantId, sku));

@org.springframework.stereotype.Component
class ProductCacheListener {
    private final ProductCache cache;

    ProductCacheListener(ProductCache cache) {
        this.cache = cache;
    }

    @org.springframework.transaction.event.TransactionalEventListener(
        phase = org.springframework.transaction.event.TransactionPhase.AFTER_COMMIT)
    public void onPriceChanged(ProductPriceChanged event) {
        cache.evict(event.tenantId(), event.sku());
    }
}
```

This snippet illustrates components placed in their respective classes; `publisher` is an injected `ApplicationEventPublisher`. Event publication works according to the active transaction and listener setup; it **does not automatically create a durable queue or survive crashes**. If the handler uses `@Async`, you must additionally evaluate ordering, failures, executors, and retries.

Do not assume `@CacheEvict` on a `@Transactional` method always runs **after commit**: advice ordering depends on configuration. `TransactionAwareCacheManagerProxy` can defer standard cache operations per transaction, yet remains an **in-process** mechanism rather than a durable outbox; verify the actual version and behavior before relying on it.

## 8. Updating Cache with New Values: Watch Ordering Across Writers

Instead of evicting, a service can update the cache to the just-committed version so the next read avoids a miss. Yet when two writers run closely together, **post-commit callback order can differ from version order**.

```text
T1: DB commits version=8; prepares cache.put(v8) but stalls
T2: DB commits version=9; cache.put(v9) succeeds
T1: cache.put(v8) arrives late
Result if SET is unconditional: cache regresses from v9 to v8
```

This is the **stale overwrite** risk. Invalidating the key instead of writing the full new value lowers this risk, because two `DELETE`s on the same key do not directly insert old data. However, **eviction does not eliminate every race schedule**: a reader can still reload v8 after T2's eviction.

If choosing cache refresh, enforce a verifiable rule:

- Every cached value carries a `version` from the source data row.
- Only **put if the incoming version is not less than the current version**; compare-and-set must be atomic at the cache backend.
- If an event arrives late, the cache discards lower-version data.
- Never mix unrelated sources lacking an ordering relationship under the same key; define versions per aggregate or update model.

A separate Redis `GET` followed by `SET` **is not** an atomic compare-and-set: another writer can interleave in between. Implement via Lua scripts, conditional transactions/cache primitives, or systems offering equivalent version fencing.

## 9. Harder Race: Evict After Commit Yet Reader Reloads Stale Data

Even when the writer **waits for commit before evicting**, this schedule still exists:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Cache
    participant D as Database
    participant W as Writer W
    R->>C: GET product -> MISS
    R->>D: SELECT product
    D-->>R: version 7 (committed)
    Note over R: Reader pauses before SET
    W->>D: UPDATE and COMMIT version 8
    W->>C: EVICT product
    R->>C: SET product = version 7
    Note over C: Stale value persists after invalidation
```

Nobody read uncommitted data; every individual operation was valid. The problem is **the gap between DB read and cache write**. A read thread that captured an old snapshot can finish after a newer write thread.

Options to mitigate or eliminate depending on contract:

**1. Finite TTL:** the cache expires entries after some duration. This caps how long an old entry survives **provided continuous refreshes do not extend its lifetime**; it does not guarantee immediate read-your-writes after commit.

**2. Version fence:** after writer commits v8, the cache stores a *minimum accepted version* of 8. A reader trying to write v7 must be rejected, even when the value key was deleted. Updating the fence and checking version on put must be atomic and share a consistent ordering domain. Checking “put-if-newer against current entry” alone when the entry was deleted is **insufficient**, since an empty cache leaves no trace of v8 to compare against.

**3. Versioned cache keys:** e.g. `product:{tenant}:{sku}:v8`. If the reader **determines the current version from the authoritative source or a properly maintained version pointer**, a v7 value cannot be mistaken for v8. Old keys can be cleaned up by TTL. If the version pointer itself can be stale, this approach **does not by itself** guarantee latest data.

**4. Read primary or wait on watermark:** right after a user writes, keep a commit/version token and serve only from sources meeting that token; prevent readers from reloading from a replica still at v7.

**5. Coordinate read/write regions:** use distributed locks or epoch/version barriers when requirements are strict. Account for lock timeouts, crashes, fencing, and commit order; simple locks lacking fencing can break when leases expire.

**Delayed double delete** (deleting before and after a sleep interval) sometimes lowers the probability of stale repopulation, yet **cannot prove** every schedule is safe: readers, GC pauses, networks, and replica lag can outlast the sleep window. Never cite it as proof of strong consistency.

## 10. Transactional Outbox: When Dropping One Invalidation Is Unacceptable

Post-commit callbacks carry a risk window: DB commits, JVM crashes before signaling cache. When stale cache impact is critical, you need a **durable signal** to replay the sync work.

**Transactional outbox** records change events **in the same transaction as the source update**:

```sql
CREATE TABLE cache_invalidation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    product_version BIGINT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type = 'PRODUCT_PRICE_CHANGED'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ,
    UNIQUE (tenant_id, sku, product_version, event_type)
);

-- In the SAME transaction as UPDATE catalog_products:
INSERT INTO cache_invalidation_outbox
    (event_id, tenant_id, sku, product_version, event_type)
VALUES
    (:event_id, :tenant_id, :sku, :new_version, 'PRODUCT_PRICE_CHANGED');

COMMIT;
```

Overall flow:

```mermaid
flowchart LR
    A["Writer transaction"] --> D[("DB product + outbox")]
    D -->|"COMMIT"| B["Outbox poller / CDC"]
    B --> E["Cache invalidation worker"]
    E --> C[("Redis")]
    E --> F["Mark processed / retry"]
```

Because product and event commit together, the system avoids the state **“DB changed yet no invalidation request was ever recorded”** if the app crashes after commit. Workers read unprocessed events, attempt invalidation, and mark processed only after completion per policy.

Yet outbox **does not deliver absolute exactly-once guarantees**:

- Events can be redelivered if a worker invalidated yet crashed before marking processed.
- Key-based eviction is usually idempotent and tolerates redelivery, though **a late older event** can still delete a newer entry, raising cache misses.
- If updating cache with values, prevent late v8 events from overwriting v9 via version fencing.
- If a worker marks processed **before** running invalidation, a crash can drop the effect.
- Multi-instance polling workers need claiming/locking or controlled concurrency, backoff, poison-event handling, and telemetry.

### Why Outbox Is Still Insufficient for “Immediate Latest Read”?

Outbox turns invalidation into **recoverable work**, yet normally runs asynchronously. Between commit and worker execution, the cache can be stale. The reader repopulation race can also still happen. If an API requires strong synchronous commitments, add guaranteed read paths, version fences, or bypass cache on that path.

## 11. Redis: Versioning, TTL, and Conditional Operations

A cache entry should carry at least:

```json
{
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "sku": "LAPTOP-01",
  "price": "19000000.00",
  "version": 8
}
```

Storing `version` in the payload helps check ordering, logging, and certain anti-stale-overwrite protocols. However, **having `version` in JSON does not automatically prevent stale requests from overwriting**.

### Pseudocode for a Version Fence

```text
writer commits DB version 8
  -> publish/apply fence(cacheKey, minVersion=8)
  -> remove cached values with version < 8

reader reads DB and gets product version 7
  -> cache.putIfAtLeastFence(product(v7))
  -> REJECT because 7 < minVersion=8

reader reads DB and gets product version 8
  -> cache.putIfAtLeastFence(product(v8))
  -> ACCEPT if no newer version present
```

The system must ensure **updating the fence and checking `put` are atomic** where version state lives. If the cache backend is sharded, related keys must be placed so atomic operations actually work. Fence and TTL rules must also align: if a fence expires before all older readers finish, an old reader can reinsert stale data.

A version fence **prevents writing stale values back into the cache**, yet does not by itself guarantee nobody reads v7 in the gap right after DB commit and before the v8 fence reaches cache. To guarantee “every read after commit sees v8,” current version must be confirmed on the read path or tightly synchronized with commit/ack.

### TTL and Stale-While-Revalidate

TTL is an **entry lifecycle management bound**, not a commit condition. With stale-while-revalidate, the system deliberately returns an old value while fetching the new one in the background. This makes sense for images, catalogs, or statistics with acceptable lag bounds; it is inappropriate by default for access permissions or decision-making quotas.

Choose TTL based on **staleness budget**, key hotness, DB capacity, and stampede risk. Avoid expiring all keys at the exact same moment; use jitter and single-flight for reloads, remembering those do not replace version checks.

## 12. Cache Keys Do Not Map to Just One Database Row

When a product changes price, multiple cache entries may exist:

| Cache Key / View | Dependency | Reaction on Product Price Change |
| --- | --- | --- |
| `product:{tenant}:{sku}` | Single product | Evict or update exact key |
| `category:{tenant}:{category}:page:1` | Product list showing prices | May need list eviction or collection version |
| `search:{tenant}:keyword:...` | Search index/aggregated list | May need projection refresh or dedicated index mechanism |
| `promotion:{tenant}:eligible-products` | Price conditions and promos | Must check whether price change alters result set |
| `product-not-found:{tenant}:{sku}` | Negative “not found” result | Evict on creating new product or keep short suitable TTL |

Deleting only a single product's detail cache **does not** guarantee lists, search, or summaries are updated. You need a **dependency map** or per-read-model version/refresh strategy.

One way to lower complex invalidation cost is caching by **namespace generation**, e.g. `category:{tenant}:g23:page:1`. When related attributes change, generation increments; old keys remain but go unused if reads fetch the right generation. Incrementing generation and resolving current values still must address ordering, errors, and TTL; never infer that an integer version in cache proves commit.

When cached objects hold permissions, personal information, or multi-tenant data, **access control** constraints must apply to both keys and fetch paths. Never key solely by `sku` if tenants can share product codes.

## 13. Reading from Replica After Evict: Cache Can Be Filled with Stale Data

Suppose primary committed v8 and Redis deleted the key successfully. A reader hits a miss, yet the read path routes to a read replica still at v7:

```text
Primary: product v8 (COMMITTED)
Replica: product v7 (v8 not applied yet)
Cache: MISS after evict
Reader: SELECT from replica -> v7
Reader: SET cache = v7
```

This is **replica lag** interacting with cache, distinct from a transaction reading uncommitted data. Even if the replica read transaction has a stable snapshot, that snapshot can still **lag behind primary**.

Mitigations:

- For reads right after a user write, **read primary** for a window or until the replica reaches a commit token/watermark.
- If supported, use **session consistency** or version tokens so reads never fall below the user-confirmed version.
- Use a **version fence** in cache to block refilling v7, while still handling what the read path does when v7 is rejected: reload from primary, wait for replica, or return unready status.
- For screens tolerating eventual consistency, monitor replica lag and TTL; disclose last-updated timestamps if helpful.

**Isolation levels on replicas do not replace read-your-writes.** Raising `READ COMMITTED` to `REPEATABLE READ` can pin an old snapshot even longer, rather than synchronizing replicas automatically.

## 14. When Redis Loses Connection or Invalidation Fails

An independent DB and cache cannot be turned into an atomic transaction merely by reordering calls. Policies are needed for every state:

| Case | DB Data | Cache | What Should the Application Do? |
| --- | --- | --- | --- |
| DB rollback | Unchanged | Keeps previous value | Do not emit committed-change signals |
| DB commit; evict succeeds | Changed | Entry deleted | Reload from sufficiently fresh source and cache controlledly |
| DB commit; evict fails | Changed | Potentially stale | Record metric, retry via outbox if needed; TTL or bypass |
| DB commit; process crashes before callback | Changed | Potentially stale | Only outbox/CDC can guarantee durable recovery work |
| Cache down on read | DB up | Cache unusable | Rate-limited DB fallback, timeouts/circuit breaker |
| Commit errors on lost response | **Unknown to caller** | Unknown | Look up/retry with stable operation ID, never write blindly |
| Event v8 arrives after v9 | DB at v9 | Easy to overwrite if direct put | Version fencing/compare-and-set on updates |

If an API claims price update **succeeds only when cache is updated**, a cache failure after DB commit creates “DB changed yet API reported error.” Clients may retry and repeat effects without idempotency. Thus **define response semantics clearly**: “source saved,” “cache synced,” or “all projections complete.”

Never resend a business `UPDATE` just because eviction failed. Retry **the invalidation job** by key/version, separate from retrying committed business operations.

## 15. Testing: Verifying Ordering, Failures, and Concurrent Schedules

### Scenario 1 — Successful Commit

Pre-populate cache with product v7. Invoke the price-change use case to v8. Log `UPDATE`, `COMMIT`, and `EVICT` timestamps and assert **evict never runs before commit**; post-commit reads must satisfy the chosen freshness contract.

### Scenario 2 — Transaction Rollback

Deliberately trigger a `CHECK` constraint, optimistic-lock conflict, or error after update yet before commit. Assert DB stays at v7 and post-commit callbacks do not run. Test errors occurring at ORM **flush/commit** too, not only exceptions thrown during repository calls.

### Scenario 3 — Callback/Outbox Failure

Let DB commit v8 while Redis refuses the evict command. Assert DB record remains committed, telemetry records the error, and outbox/retry mechanism (if present) re-executes the work. For TTL-only cache-aside, measure actual staleness duration against requirements.

### Scenario 4 — Reader Reloads Old Version After Invalidation

Use two connections and a barrier:

```text
R: cache MISS, SELECT DB -> v7
R: pause before cache.put
W: UPDATE DB -> v8, COMMIT
W: evict cache succeeds
R: resume cache.put(v7)
Assert: version fence blocks v7 or staleness risk is documented
```

If tests only verify “cache was deleted” without exercising this schedule, they miss one of the most important cache-aside races.

### Scenario 5 — Two Writers Finish Out of Callback Order

Have T1 commit v8 with a delayed cache update; T2 commits v9 and updates cache first; then T1's v8 update fires. Assert cache version does not regress. If using eviction, test the impact of late events on cache misses and DB load.

### Scenario 6 — Replica Lag

After primary commits v8 and evicts, point a reader at a replica still at v7. Verify the read path waits on watermark, fails over to primary, or accepts staleness per contract. Never run tests against a single DB node and conclude replicated environments are consistent.

### Scenario 7 — Crash After Commit

Simulate a worker dying after commit yet before evict. With outbox, spin up a new worker and verify unprocessed events redeliver; when consumers can run repeatedly, evict remains safe. With plain callbacks, document recovery limitations.

### Scenario 8 — Negative Cache, Tenants, and Projections

Create a new product after cache previously stored “not found”; verify negative entry invalidation. Test two tenants sharing a SKU without cross-contamination. Change a price and inspect lists and aggregated read models too, not only detail caches.

**Metrics to monitor:** cache hit rate, miss latency, TTL, evict/put error rate, time from DB commit until cache reflects new version, outbox backlog/oldest event age, rejected stale put count, replica lag, DB fallback QPS, and count of reads returning versions older than client tokens.

## 16. Choosing a Strategy by Required Consistency Level

| Goal | Suggested Solution | Guarantees Still Needing Verification |
| --- | --- | --- |
| Fast reads, short staleness permitted | Cache-aside, evict after commit, TTL | Whether races and evict errors fit inside staleness budget |
| Reduce misses right after write | Refresh cache from committed data | Older events/puts cannot overwrite newer versions |
| Never lose invalidation signal on JVM crash | Transactional outbox or CDC | Worker retries, ordering, idempotency, backlog |
| Prevent old readers from refilling stale values | Atomic version fence or version-keyed cache with accurate pointer | Version ordering, fence TTL, cache write permissions |
| Users see their own writes | Read primary, use commit tokens, or wait on replica | Freshness of read source and actual routing path |
| Financial/security decisions allowing zero staleness | Read authoritative source, verify inside write transaction | Isolation, constraints, failover, and data versions |

**No cache annotation or Redis command replaces defining a consistency contract.** Within the same system, the catalog may use eventual consistency; order confirmation needs read-your-writes; fund deductions must rely on database-enforced invariants.

## 17. Common Mistakes

1. **Evicting before `COMMIT`:** readers can reload stale data before the writer commits.
2. **Calling `cache.put` on uncommitted state:** transaction rollbacks leave unconfirmed data in cache.
3. **Believing `repository.save()` has always written and committed:** with ORMs, SQL may flush late.
4. **Believing `@CacheEvict` always runs after commit:** advice ordering and transaction integration must be verified.
5. **Believing post-commit evict eliminates all races:** a reader holding v7 can put v7 after v8 evicted.
6. **Relying solely on TTL for strong guarantees:** TTL is a copy-lifecycle bound, not a commit-sync protocol.
7. **Letting v8 events overwrite cached v9:** missing compare-and-set/version fencing.
8. **Using versions without keeping a fence after key deletion:** empty cache has no info to reject late v7.
9. **Ignoring read-replica lag:** eviction works, yet cache miss reloads from an un-caught-up replica.
10. **Evicting only detail caches:** misses lists, search results, and aggregates depending on the product.
11. **Handling cache exceptions with imaginary rollbacks:** already-committed DB work is not undone by a subsequent Redis error.
12. **Using in-memory events instead of durable outbox:** crashes can drop invalidation signals.
13. **Not scoping caches by tenant and permissions:** cache hits can serve another user's data.
14. **Expiring all keys simultaneously:** cache stampedes can spike DB load.

## 18. Practice Scenarios

**Question 1.** T1 runs `UPDATE price=19` then `cache.evict` before `COMMIT`. T2 hits a cache miss, reads DB seeing 20, and reloads cache. T1 commits. Why can the cache be stale, and how should the order change?

**Question 2.** A service updates Redis to `price=19`, then PostgreSQL rolls back. What did Redis violate relative to its role as a copy?

**Question 3.** A Spring service uses `@Transactional` and calls `cache.evict(...)` right after `repository.save(...)`. Is there enough proof evict runs after commit? Which mechanisms explicitly express post-commit timing?

**Question 4.** DB commits v8, cache evict succeeds, yet a reader that fetched v7 before commit puts v7 into Redis afterward. Does TTL immediately stop this event? What is needed for stronger requirements?

**Question 5.** T1 commits v8 with a slow callback; T2 commits v9 and `cache.put(v9)` first; finally T1 puts v8. Which condition must be checked at cache write time?

**Question 6.** An API just created a new product, yet the cache previously stored “not found.” Is deleting only the detail cache `product:{id}` always enough?

**Question 7.** An API commits to DB and the JVM crashes before calling Redis. Can an in-memory `afterCommit` mechanism self-recover? Which design durably persists invalidation work?

**Question 8.** After primary commit and Redis evict, a reader reads from a lagging replica and refills stale data. Does switching the read transaction from `READ COMMITTED` to `REPEATABLE READ` automatically fix this?

**Question 9.** An invalidation event in the outbox is delivered twice. Must redelivery necessarily be treated as a business bug? When does replaying an older event still cause trouble?

**Question 10.** A system checks access permissions using a Redis entry with a 5-minute TTL. An admin revokes a permission and DB commits. Is accepting 5 minutes of staleness safe by default?

**Suggested Answers:**

1. Early eviction lets readers reload old committed state. At minimum, evict **after DB commit**, while also handling reader-repopulation races if requirements are strong.
2. Cache holds uncommitted state; DB rollback does not roll back Redis. Update caches only from committed state.
3. Insufficient. Use `TransactionSynchronization.afterCommit()` or `@TransactionalEventListener(AFTER_COMMIT)` and verify transaction manager/advice configuration.
4. TTL only expires old entries after an interval; it does not block `put(v7)` right away. Use version fences, version-verifying read paths, or bypass cache on strict flows.
5. Accept the write only if the incoming version is not lower than the active version/fence, with **atomic** comparison and write.
6. No. Also check negative caches, listings, search results, and other views depending on the newly created record.
7. No. Use durable transactional outbox or CDC, retry/idempotent workers, and telemetry.
8. No. Snapshots on the replica can still be stale. You need read-your-writes via primary, tokens/watermarks, or corresponding sync mechanisms.
9. Key-based eviction is usually idempotent, so redelivery can be acceptable. However, late old events can increase misses or overwrite newer data when using unversioned refreshes.
10. Do not assume so. Freshness of authorization decisions is a security commitment; you may need authoritative read paths or invalidation/version fences stronger than TTL.

## Conclusion

Updating or invalidating the cache **after successful database commit** is the foundational rule to avoid publishing unconfirmed data. In Java and Spring, `afterCommit` callbacks or `AFTER_COMMIT` listeners help maintain proper ordering; when sync signals must never be lost across crashes, a transactional outbox or equivalent durable change-capture mechanism is required.

However, **commit-then-evict ordering does not automatically ensure every read is latest**. Readers can reload stale copies, callbacks can be lost, events can arrive out of order, and read replicas can lag. The consistency contract must dictate when to use TTL, version fencing, authoritative read sources, or cache bypass. Only by combining transactions, error handling, concurrency control, and race testing can caching improve performance without sacrificing business data correctness.
