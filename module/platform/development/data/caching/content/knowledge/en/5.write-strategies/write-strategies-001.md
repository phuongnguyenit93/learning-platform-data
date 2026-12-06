# Updating the Source Then Invalidating the Cache in Cache-Aside

## Learning Objectives

After this lesson, you will be able to:

- Explain why the **cache-aside** strategy typically writes to the canonical data source first, and then **invalidates** (*invalidates/evicts*) copies in the cache.
- Distinguish between the time **an UPDATE statement executes** and the time **a database transaction successfully commits**; recognize the risks of deleting from the cache too early or too late.
- Describe failure states and race conditions that can still cause the cache to return stale values even after a delete command has run.
- Implement a write flow with Spring Cache at a basic level, while recognizing when a transactional outbox, events/CDC, retries, and version control are needed.
- Determine the scope of affected keys across local Caffeine, shared Redis, or multi-tier caches; test and measure synchronization latency.

## 1. Context: Cache-Aside Has Different Read and Write Paths

In the **DATA_CACHING** module, a cache is designed to reduce latency and load on the data source while still controlling correctness, freshness, and capacity. With **cache-aside** (also called *lazy loading* on the read path), the **application** is responsible for coordinating between the cache and the canonical source; the cache does not automatically detect changes from the database.

Typical read path:

1. Look up the key in the cache; if it is a **hit**, return the copy currently considered valid under the policy.
2. If it is a **miss**, query the canonical data source, such as the database.
3. Put the appropriate result into the cache with a TTL and capacity limit, then return it to the caller.

Write path under this lesson's strategy:

1. Validate and check update conditions according to business rules.
2. **Write to the canonical source and consider the change complete only when the transaction commits successfully.**
3. **Invalidate the affected cache keys** so the next read must reload from the new source.

```mermaid
flowchart LR
    C[User] -->|Price change command| W[Product service]
    W -->|1. UPDATE + COMMIT| DB[(Database: canonical source)]
    W -->|2. Evict after commit| K[(Cache)]
    Q[Subsequent read request] --> R[Read path]
    R -->|Lookup| K
    R -->|Reload on miss| DB
```

Therefore, **cache-aside with invalidation** does not require the write path to compute and immediately write the new copy into the cache. When the source changes, the application deletes the old copy; the next read automatically loads the current value. This is a useful approach when reads outnumber writes and you do not want to maintain the same value-updating logic in two places.

### Vocabulary to Distinguish

| Term | Meaning |
| --- | --- |
| **Source of truth** | The authoritative source that determines valid values, for example a committed record in the database |
| **Cache key** | The identifier of a cached copy, for example `product:v2:tenant-9:42` |
| **Active invalidation / eviction** | Deleting an entry because the source data changed, regardless of whether the entry still has remaining TTL |
| **Expiration / TTL** | Expiring an entry based on time; usually a fallback mechanism, not proof that data remains correct before expiration |
| **Cache miss / refill** | No valid value found in the cache; must read from the source and possibly refill |
| **Stale read** | Reading a copy that no longer reflects the latest valid state under the business contract |
| **Write-through** | A way of organizing the write path to update the source and cache according to the system's workflow; different from only deleting the cache and loading on demand |

## 2. Why Write to the Source First and Delete from the Cache Afterward?

Suppose product `42` has a price of `100,000 VND` in the database and Redis. An administrator requests changing the price to `120,000 VND`.

### 2.1. Desired Sequence When There Are No Errors

| Time | Canonical Source | Cache | Action |
| --- | --- | --- | --- |
| T0 | 100,000 VND | 100,000 VND | Price currently being served |
| T1 | Transaction updating | 100,000 VND | Validate rules, prepare UPDATE |
| T2 | **120,000 VND, committed** | 100,000 VND | Business change has taken effect |
| T3 | 120,000 VND | **Key deleted** | Invalidation complete |
| T4 | 120,000 VND | 120,000 VND | Cache miss; request reads source and refills |

The **T2–T3** interval is an *asynchronous inconsistency window*: a request may still read the price 100,000 VND from the cache. This is a trade-off that must be stated in the freshness contract. If the price must be locked in at checkout, the decision path must use the authoritative source or price confirmation workflow, rather than relying solely on the displayed cached price.

### 2.2. What Risk Does Deleting the Cache Before Committing Cause?

Suppose the write flow reverses the order:

1. The writer deletes `product:42` from the cache.
2. Read request R sees a cache miss.
3. R queries the database while the write transaction **has not yet committed**, receiving the price **100,000 VND**.
4. R loads the old price into the cache.
5. The writer commits the price **120,000 VND** and does not delete from the cache again.

Result: the database is new, yet the cache holds the old price. If the writer rolls back, deleting from the cache early also causes unnecessary misses. This is why invalidation should be tied to a **successful commit**, rather than calling delete right before the UPDATE statement or before the database confirms the transaction.

### 2.3. Is Writing the New Value Directly to the Cache Better Than Deleting?

Not necessarily. If you execute `UPDATE database` and then `SET cache = new value`, you must determine which value is the canonical result, update every related projection form, and handle out-of-order events or writes. A single price update may affect:

- `productDetail:{tenant}:{id}`;
- `displayPrice:{tenant}:{market}:{id}`;
- filtered product listings or search results;
- displayed total price in a shopping cart.

Deleting affected entries is usually simpler than immediately recomputing every copy. However, **you must know the full set of affected keys**. Deleting a single product-detail key cannot automatically invalidate list results containing that product.

## 3. “Finished Writing the Source” Must Mean “Committed”

Within a transaction, an UPDATE statement may execute and later be rolled back due to a data constraint, a business validation error, or another failure. If invalidation already ran while the transaction had not committed, a new read could fetch the old data and refill the cache before the transaction finishes.

Distinguish between:

| Milestone | Can canonical data be considered changed? | Should invalidation be emitted as if it changed? |
| --- | --- | --- |
| Transaction begins | Not yet | No |
| UPDATE returns affected row count | **Not certain**; transaction has not committed | No |
| Transaction rolls back | No | Not needed because the change does not exist |
| Transaction commits successfully | Yes, under database guarantees | Yes |
| Cache delete succeeds | The cache key was deleted at the corresponding provider | Reduces the stale window, but races/concurrency still need consideration |

### Be Careful with `@Transactional` and `@CacheEvict`

A commonly seen example:

```java
@Transactional
@CacheEvict(cacheNames = "productById", key = "#tenantId + ':' + #id")
public void updateProduct(String tenantId, long id, ProductUpdate update) {
    repository.update(tenantId, id, update);
}
```

**Do not infer from just these two annotations that eviction is guaranteed to occur after the database commits.** Spring AOP uses interceptors for transactions and caching; advice ordering, transaction-aware cache configuration, and the actual call path determine when deletion occurs. Moreover, if `beforeInvocation = true` is used, cache eviction can run before the method even if the database update later fails.

For a requirement of “evict only after commit”, **explicitly design the post-commit point** and verify it in the real application. A basic option is publishing an event inside the transaction and handling it at `AFTER_COMMIT`; when notifications must not be lost if the process crashes, a durable mechanism such as a transactional outbox is required.

## 4. Spring Example: Invalidate After Commit

The example below illustrates a product service cached by tenant and productId. The canonical source is the database, and the shared cache key structure is `tenantId:productId`. On each successful price change, the application publishes an internal event and deletes from the cache **after the transaction commits**.

### 4.1. Read Path Using Cache-Aside

```java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    )
    public ProductView findProduct(String tenantId, long id) {
        return repository.findView(tenantId, id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }
}
```

`@Cacheable` returns the entry if present and invokes the repository on a miss. It **does not decide TTL or max entries on its own**; those policies are managed by the `CacheManager` and provider (Caffeine, Redis, etc.). With multi-tenancy, access control checks must happen on the appropriate API path: adding `tenantId` to the key does not replace checking whether the caller is authorized to read that tenant.

### 4.2. Write Path Inside a Database Transaction

```java
public record ProductChanged(String tenantId, long productId) {}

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
    public void changePrice(
            String tenantId, long id, BigDecimal newPrice) {
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        int changed = repository.updatePrice(tenantId, id, newPrice);
        if (changed != 1) {
            throw new ProductNotFoundException(id);
        }

        // The event is published while the transaction is still active;
        // the AFTER_COMMIT listener will process it only after commit.
        events.publishEvent(new ProductChanged(tenantId, id));
    }
}
```

Note: `AFTER_COMMIT` handling assumes `changePrice` runs through the Spring transaction proxy with an active transaction. **Self-invocation** (a method within the same bean calling its own `@Transactional` method) can bypass the proxy. All write paths outside this API, such as batch imports or direct SQL, must also follow the change-publishing contract.

### 4.3. Listening After Commit and Deleting the Key

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productById");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
```

With a standard Spring transaction, an `AFTER_COMMIT` listener is invoked only after a successful commit. If the transaction rolls back, the listener does not perform invalidation. Ensure the key created by the read path and the key deleted by the listener **match strictly** in namespace, component order, tenant, and serialization. When the cache provider is local Caffeine, a listener running on one instance **does not delete copies on other instances**; shared Redis reduces this scoping issue, but does not put the database and Redis in the same transaction.

**Core limitation of this example:** if the database has committed but Redis does not receive the evict command, the process terminates, or the listener throws an error, this internal event **has no durability or automatic retry guarantee**. The database commit also cannot be rolled back merely because post-commit invalidation failed. An exception thrown post-commit can cause clients to misinterpret the request as failed even though the data was actually updated; error responses and idempotency mechanisms for write commands must be clearly defined.

## 5. Delete Fails After the Source Has Committed

Consider the scenario:

1. The database commits the new price successfully.
2. The application calls Redis `DEL` or `cache.evict(key)`.
3. The network fails or Redis is overloaded; the application gets a timeout.
4. The old copy may still exist in Redis.

At step 3 there are two possibilities: the delete command **did not run** or **ran, but the response was lost**. Key deletion is usually *idempotent* (repeating it still results in the key not existing), so retrying is reasonable; however, **infinite synchronous retries** add load and are not guaranteed to resolve prolonged outages.

Options to design for:

| Option | Benefit | Limitation |
| --- | --- | --- |
| Fallback TTL | Old entries have a chance to expire even if invalidation is missed | Staleness can persist for the TTL duration; refreshes from lagging replicas or races can reload old data |
| Retry with backoff | Recovers from transient network errors or overload | Requires retry limits, failure state persistence, and observability |
| Durable event / transactional outbox | Does not lose the notification intent if the app crashes right after commit | Consumers still have lag; must handle duplicates and retries |
| Commit-based CDC | Tracks changes written to the database, including some non-API paths | Requires managing logs, ordering, latency, and key mapping |
| Version-based reconciliation | Detects cache-source divergence and forces refresh | Adds queries or metadata; requires choosing appropriate sampling and frequency |
| Source read on decisive operations | Enforces business rules when the cache may be stale | Higher latency and source load cost |

### Transactional Outbox: Avoiding Losing the Invalidation Intent

A design worth considering when correctness and freshness matter is writing the business change **and an outbox record in the same database transaction**:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :productId;

INSERT INTO outbox (
    event_id, event_type, aggregate_id, payload, created_at
) VALUES (
    :eventId,
    'ProductChanged',
    :productId,
    :eventPayload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

This is **SQL illustrating the workflow**; a production version must check the exact UPDATE row count, avoid inserting an event when the entity does not exist, include tenant/version, and define the payload according to the real schema. The publisher reads committed outbox rows and sends events to the broker/consumer; it marks them sent only after sufficient confirmation per the contract. The consumer determines the exact key and evicts it; on failure, it retries, routes unprocessable events to a remediation process, and raises alerts.

```mermaid
sequenceDiagram
    participant U as Client
    participant P as Product write API
    participant DB as DB + outbox
    participant B as Event bus
    participant X as Cache consumer
    participant K as Redis
    U->>P: Change price
    P->>DB: UPDATE + INSERT outbox in same transaction
    DB-->>P: COMMIT
    P-->>U: Success per write contract
    DB-->>B: Publisher sends committed event
    B-->>X: ProductChanged
    X->>K: DEL related keys
    K-->>X: Evict result
    X-->>B: ACK after successful processing
```

The outbox guarantees that **once the database has committed, a record of what must be sent remains** (within the database's durability guarantees). It **does not make cache deletion occur at the exact instant of commit**; the system shifts to eventual convergence after some lag. Consumers should support duplicate messages, reprocessing, and monitoring of *outbox age* or *consumer lag*.

## 6. Race Conditions: Correct Ordering Can Still Yield Stale Data

The “commit then evict” order is an important rule, yet **insufficient** to prevent all stale reads.

### 6.1. Read–Write Race on Cache Miss

Suppose the cache is currently empty:

| Time | Read Request R | Write Request W |
| --- | --- | --- |
| T1 | Cache miss, reads database and gets old price `version=1` | — |
| T2 | Processing, has not put to cache yet | UPDATE and **commit** new price `version=2` |
| T3 | — | Evicts key successfully |
| T4 | R **puts old price** `version=1` into cache | — |
| T5 | Another request hits old price | — |

At T3, the cache was indeed cleared; yet request R refills the old data **after the delete**, creating a new stale copy. This failure does not depend on whether Redis failed. With hand-rolled cache-aside, `get → load source → put` is not inherently atomic with respect to another writer.

### 6.2. Options to Reduce Risk

- **Use source versions:** carry a monotonically increasing `version` or effective timestamp per commit. Reject writing a copy **older than a trusted minimum version** using an atomic conditional operation. Simply adding a `version` field to the value does not solve the race, especially when the cache is empty.
- **Per-key coordination:** use locking/coordination of loads and invalidations or a *generation token* mechanism; must define handling for timeouts, lock expiration, crashes, and multiple instances. A local lock is insufficient if multiple instances write to Redis.
- **Bounded TTL without infinite renewal:** reduces how long a stale entry survives, though it does not guarantee immediate consistency.
- **Read source on critical decisions:** display prices may tolerate brief lag, whereas checkout pricing or inventory reservation must use rules at the authoritative source.
- **Delayed double deletion:** some systems evict after commit and then evict again after a controlled delay to reduce the probability of retaining a stale refill. This is a risk-reduction measure, **does not prove absolute correctness**, and requires assessing latency, load, and lost events.

### 6.3. Competing Writes and Out-of-Order Events

Suppose W1 commits `version=2` and then W2 commits `version=3`. Due to network delays or worker retries, the `version=3` event might be processed before `version=2`. If the consumer **only evicts**, a late old evict may delete the fresh entry and cause an extra cache miss, though deletion itself normally does not put stale data into the cache. If the consumer **refreshes using a value carried in the event**, the late version 2 event can overwrite version 3.

Therefore:

1. Events should carry `eventId`, entity identifier, and `sourceVersion` when needed.
2. Consumers must handle duplicates and retries; **value-writing** operations must guard against version regression.
3. The read path that refills from a chosen source must account for **read replica lag**; querying a lagging replica after invalidation can return old values.
4. For deleted entities, consider negative caching, related list keys, and existing stale copies.

## 7. Invalidate the Right Set of Keys, Not Just the Obvious One

A change at the source can affect multiple cache shapes:

| Change | Copies That May Be Affected | How to Determine Scope |
| --- | --- | --- |
| Rename product | Product detail, search results, recommendation lists | Dependency mapping from product to projections |
| Change product price | Price per tenant/market/currency, product detail, displayed cart | Pricing rules and key combinations |
| Change inventory | Displayed quantity, “in stock” status | Inventory owner identifies displayed views needing refresh |
| Delete product | Product detail, negative cache, related indexes/lists | Delete all dependent copies/entries per contract |
| Change discount rule | May affect bulk products | Choose namespace/version invalidation or TTL; avoid unbounded per-key deletes |

**Key design** must include all parameters that alter the result. For example, `price:{tenantId}:{market}:{currency}:{productId}`; an event `ProductChanged(productId)` lacks enough information to identify all price keys if there are multiple tenants/markets/currencies. For search listings with combinations of filters, sorting, and pagination, you cannot deduce every key solely from productId without a dependency index or namespace versioning mechanism.

Operational options:

- Maintain a mapping of dependent keys when the count is moderate.
- Separate rapidly changing values from large projections to reduce the number of keys to evict.
- Use namespace versions (for example `search:v5`) for broad changes, along with a plan to reclaim old versions and a memory budget.
- Use appropriate TTLs for query results that are nearly impossible to invalidate accurately; clearly state the stale window.
- Publish events carrying the **semantic change** from the source owner; each projection's consumer decides which keys to delete. Avoid forcing the source service to know every consumer's private cache keys.

For personal or authorization data, deletion/revocation must follow business policies. A long TTL may not be permissible as the sole mechanism when access permissions have just been revoked.

## 8. Redis, Caffeine, and Multiple Instances: Where Does Evict Take Effect?

### Local Caffeine

Suppose there are three API instances (A, B, C), each with its own Caffeine cache. If a write request runs on A and `@CacheEvict` deletes the entry on A, B and C **can still return stale copies**. You need to:

- Broadcast invalidation signals to every instance using pub/sub, a message bus, or an appropriate coordination mechanism.
- Define behavior when an instance is offline or misses an event, along with a fallback TTL.
- Evaluate whether a local cache fits freshness requirements when scaling across multiple processes.

### Shared Redis

If all instances use the same Redis namespace, a successful `DEL key` on the Redis primary takes effect for the key stored there. However, the database and Redis still have two separate commit points; there is no default shared transaction. Additionally, if reads go through Redis replicas, understand replication lag and consistency guarantees of the active configuration.

### Two-Tier Caffeine → Redis

With a local L1 + L2 Redis cache:

```text
request → Caffeine (L1) → Redis (L2) → Database
```

Deleting only L2 does not stop requests from hitting a stale L1. Deleting only the writer's L1 does not stop other instances from hitting their L1. The contract must define:

1. Which tiers must be invalidated when the source commits.
2. How notifications reach all instances, including recently restarted instances.
3. TTL and versioning per tier; refill order and how to handle a tier losing connectivity.
4. Metrics on deletion latency per tier, not just successful `DEL` counts on Redis.

Choosing Redis reduces out-of-sync local cache issues across processes, but does not replace source-driven invalidation design and resilience.

## 9. Choosing Consistency Levels by Business Need

Cache-aside + invalidation is a read optimization typically built on **eventual consistency** between the canonical source and copies. Suitability depends on the data:

| Data | Stale Tolerated? | Suggested Design |
| --- | --- | --- |
| Product description | Tolerated for a bounded time | Evict after commit + fallback TTL |
| Displayed price | Tolerated within small limits per policy | Event invalidation, lag monitoring; verify at source on checkout |
| Rating score | Usually tolerates brief lag | TTL + invalidation/batch recomputation |
| Inventory during reservation | Must not rely on stale copy for decisions | Check and reserve via an atomic operation at the source |
| Revoked access permission | May need immediate effect per security policy | Revocation/authorization decision at a place with required guarantees |

Distinguish **read-your-writes** (the writer immediately sees their own change) from **all requests immediately reading fresh data**. After a successful update, the API can return the committed entity directly to the writer, or force critical session reads to bypass the cache until a version threshold is met. However, this requirement must be written into the contract and cannot simply be inferred from `@CacheEvict`.

TTL also does not equate to a guarantee of “stale at most equal to TTL” in every architecture: refills from lagging read replicas, stale-while-revalidate, or races can make old copies reappear. To state a freshness SLO, you must measure and explicitly state assumptions.

## 10. Accounting for Cache Stampede and Capacity When Deleting Cache

Invalidation has a cost. If you delete a hot key, thousands of concurrent requests may all observe a miss and query the source, creating a **cache stampede**. If an import invalidates hundreds of thousands of keys, refill load can exceed database capacity.

Measures to consider:

- **Per-key single-flight/load coalescing** so multiple requests share one load task; across multiple instances, consider coordination scope.
- **Bounded concurrent loads** and sensible timeouts to avoid retry storms when the source is overloaded.
- **Selective prefetch/warm-up** for hot keys after large invalidations.
- **TTL jitter** so keys do not expire simultaneously; this addresses expiration stampedes, not invalidation when data changes.
- **Admission/eviction policies** to avoid populating too many rarely re-read entries that consume useful cache capacity.
- **Classify by stale tolerance**: stale-while-revalidate is appropriate only if the business allows serving an old copy during reload.

For write-heavy workloads, deleting and immediately reloading on every read can yield a low hit ratio and increase source load. You must then evaluate whether cache-aside fits, whether to adjust TTLs, cache read-heavy projections, or switch to another write strategy per data type.

## 11. Testing to Verify Commit–Invalidate Ordering

Testing only the sequential “UPDATE → evict → GET” path is insufficient. Failure and concurrency paths should also be verified:

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| Successful commit | Write new price, listener runs | Event/evict occurs only after commit; subsequent miss loads new data |
| Transaction rollback | UPDATE then throw exception to roll back | Cache is not evicted as if the source changed; no committed event is emitted |
| Redis timeout after commit | Force cache evict error or network drop | Database still holds new data; retry/outbox/TTL recovers per design |
| Process crash right after commit | Kill application before evict callback finishes | If using outbox, committed event persists for publisher to resume |
| Read hitting the T2–T3 window | Delay evict after commit | Stale behavior stays within business limits, with latency metric measured |
| Slow reader refill | R reads old version, pauses before put; W commits and evicts; R then puts | Detect stale-refill race; verify version/TTL strategy |
| Two consecutive writers | Commit v2 then v3, reorder events | Old event does not write old value into cache |
| Multi-instance Caffeine | Writer runs on A, client reads on B | B receives invalidation or expires TTL per contract |
| Out-of-API data changes | Controlled batch job or SQL modifies source | Event/CDC flow or reconciliation plan still covers it |
| Invalidate related keys | Change price of product appearing in lists | No stale projections remain outside contract allowances |
| Bulk key deletions | Update many products concurrently | Database QPS and p95/p99 stay within limits |

### Distinguishing Pre-Commit and Post-Commit Errors

If UPDATE fails **before commit**, the client can retry according to business rules because the change has not taken effect. If the client sees a timeout **after the server committed**, it is genuinely uncertain whether the write succeeded; use an **idempotency key** or business/version lock on sensitive writes to prevent accidentally applying them twice. Do not assume every exception thrown from a `@Transactional` method means the database rolled back, especially if the error originated from a post-commit task.

## 12. Observing Synchronization Quality and Cache Effectiveness

A cache with a high hit ratio can still return stale data. Both speed and convergence time toward the source must be measured:

| Metric | Operational Question |
| --- | --- |
| `cache_hit_ratio`, `cache_miss_ratio` | Does invalidation increase the miss rate excessively? |
| `api_latency_p95/p99` | Do read/write paths meet SLOs? |
| `database_queries_per_second` | Do refills unexpectedly raise source load? |
| `cache_eviction_failures`, `retry_count` | Are any events failing to clear the cache? |
| `commit_to_invalidation_lag_ms` | How long from commit until the cache key is deleted? |
| `outbox_oldest_pending_age` / `consumer_lag` | Are updates stuck in the event publishing pipeline? |
| `cache_version_mismatch_rate` | Do sampled copies have a lower version than the canonical source? |
| `cache_memory_used`, `eviction_rate` | Does the cache retain useful data within capacity limits? |
| `source_load_concurrency` | How many refills are running concurrently? |

**Observing per key/namespace/tenant where appropriate** helps identify which group causes lag. Avoid creating separate metric labels for every productId or full key value: metric cardinality can explode. To investigate individual keys, use sampled logs/traces while controlling sensitive data.

When measuring `commit_to_invalidation_lag_ms` across multiple services, clock skew is a factor to account for; prefer reliable timestamps and separate publisher/broker/consumer wait times when needed. Sampling version reconciliation against the source also has query cost, so a measurement budget must be defined.

## 13. Hands-On Exercise: Changing Product Price

A Product API runs **three instances** with local Caffeine in front of Redis. Every entry has a 5-minute TTL. An administrator changes the price of product `42` from 100,000 VND to 120,000 VND; displayed prices allow brief staleness, but checkout prices must match Pricing. Change events are delivered asynchronously from Pricing to the Product API.

**Requirements:**

1. Draw a diagram of the source update and invalidation, clearly marking the **commit** point, where the outbox is stored, and which components are responsible for clearing L1/L2.
2. If only Redis is evicted after commit, instance B still returns the old price from Caffeine—why? Propose an appropriate refresh mechanism.
3. If the database commits successfully but the publisher stops for 2 minutes, what problem does the outbox solve and what does it **not** solve?
4. Construct an R/W event schedule proving that `commit → evict` can still cause a reader to write old cache data back.
5. Propose two tests: one for rollback and one for a stale-refill race.
6. Define metrics or alerts for invalidation lag, retries, stale data rate, and source QPS when many keys miss together.
7. Explain why Checkout must verify the price with Pricing or an authoritative mechanism, even if the product display page has already updated.

**Answer hints:** Pricing needs a committed write path; events are durably stored/sent via a bus; Product consumers delete cache across all tiers holding copies; Redis does not automatically delete Caffeine inside each process. Outbox preserves the post-commit emission intent but does not make copies instantaneously synchronous. Stale-refill race occurs when a reader reads the old price before commit and then puts to cache after invalidation. Checkout price is a business decision and cannot rely on a copy with a stale window.

## 14. Implementation Checklist

- [ ] Identified the canonical source and all write paths (API, batch, admin, import/CDC).
- [ ] Write to the source inside a transaction and treat the change as effective only after commit.
- [ ] Invalidation runs only for committed changes; verified Spring cache/transaction advice ordering.
- [ ] Cache keys match between reader and invalidator, including tenant, schema version, and context.
- [ ] Identified all dependent projections/lists that can become stale.
- [ ] Have retry/outbox/CDC or recovery plan when post-commit eviction fails.
- [ ] Have a fallback TTL and clear contract for acceptable staleness.
- [ ] Handled read-refill races, duplicate/out-of-order events, and lagging replica reads as required.
- [ ] Defined invalidation scope when using local Caffeine, Redis, or multi-tier caches.
- [ ] Have bounded concurrent refills and cache stampede protection after bulk invalidation.
- [ ] Business decisions that cannot tolerate stale data still validate against an authoritative source.
- [ ] Measure commit-to-invalidation lag, errors/retries, staleness, hit/miss, latency, source load, and capacity.
- [ ] Have tests for commit, rollback, timeout, multiple instances, and concurrent updates.

## Conclusion

In cache-aside, **updating the canonical source and committing successfully, then invalidating affected copies** is a simple and pragmatic write strategy. It reduces the need to maintain multiple directly updated copies, though it does not create a shared transaction between the database and cache. Reliable operation requires designing the post-commit point, recovery when invalidation fails, key scope across all cache tiers, read–write races, and business-acceptable staleness. Measuring both performance and freshness confirms that the cache genuinely lowers latency and source load while preserving correctness.
