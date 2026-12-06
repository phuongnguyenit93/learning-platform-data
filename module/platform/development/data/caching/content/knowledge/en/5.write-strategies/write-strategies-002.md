# Write-Through Strategy and Synchronous Write Responsibility

> **Chapter:** Write Strategies  
> **Module:** DATA_CACHING  
> **Focus:** Designing a synchronous write path across cache and data source to reduce read latency while controlling correctness, freshness, write cost, and recoverability.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **write-through** is and how it differs from *cache-aside*, *write-around*, and *write-behind/write-back*.
2. Clearly describe **who is responsible for writing**, **where to write first**, **when success is acknowledged**, and what result must be returned if a step fails.
3. Distinguish between **waiting synchronously for both write operations** and a true **atomic transaction** across database and cache.
4. Identify overlapping writes, cache stampedes, late updates, and connection errors that can leave stale data in the cache.
5. Design write-through appropriately in applications using Spring Cache, Caffeine, and Redis; configure TTL, eviction, invalidation, and measure operational cost.
6. Establish a correctness contract for an update API and build realistic failure test scenarios.

## 1. What Problem Does Write-Through Solve?

In read-heavy systems, a cache holds copies to avoid continuously querying the data source. However, when data changes, the cached copy must be updated or invalidated on time. **Write-through** is a write strategy in which a write operation is processed through **a cache layer responsible for synchronizing the change with the backing data store**, and the write path is not considered complete under the write-through contract until the required source write step has been acknowledged.

Classic model:

```text
Application
   |
   | write(key, value)
   v
Write-through cache layer
   |\
   | \---- write durable data store (database / backing store)
   |
   \------ update cache value
   |
   v
Acknowledge per write contract
```

Depending on the technology, a **cache writer** may coordinate writing to the source directly. In common Spring applications, a service may coordinate **writing to the DB and then synchronously updating the cache within the same call**. This approach is often described as a write path *in the spirit of write-through*, though it is not inherently a write-through cache provider with built-in atomicity.

The common thread is: **the party responsible for writing must know what state both the data source and the cache should have after the operation**. The difference lies in the guarantees the technology actually provides.

### Why Actively Choose a Write Strategy?

Suppose many users view product information by `tenantId` and `productId`. Reading from cache can reduce latency from tens of milliseconds for a DB query down to a few milliseconds or less, depending on cache placement. When an administrator renames a product, if the write path only updates the DB without handling the cache, subsequent reads may continue seeing the old name.

Write-through attempts to maintain an up-to-date cached copy directly inside the update flow, giving subsequent reads a chance for a **cache hit with the new value**. In return, write operations bear extra work, latency, and cross-system error handling.

## 2. Defining Actors and Responsibilities

Before writing code, distinguish five roles:

| Actor | Primary Responsibility | What Should Not Be Assumed |
| --- | --- | --- |
| **Caller** (API/controller) | Sends write command, receives result, and knows when operation takes effect | HTTP 200 from a service does not automatically prove every cache replica updated |
| **Write coordinator** (cache provider or service) | Coordinates write steps, enforces acknowledgement contract, handles failures | Two separate write calls do not automatically form a distributed transaction |
| **Authoritative source** (DB/backing store) | Holds accepted business state, transactions/constraints/versions | Cache does not replace DB durability |
| **Cache** (Caffeine/Redis/...) | Stores fast-read copies, subject to expiration or eviction | A cache hit does not automatically guarantee the latest value |
| **Recovery mechanism** (outbox, retry, reconciliation) | Resolves divergence when only one step succeeds | Retrying without idempotency can duplicate write side effects |

This lesson assumes the **database is the authoritative source**, and the cache is a regenerable copy. If a system uses a specialized store as its authoritative source or has a cache store offering its own transactional guarantees, read that technology's exact contract.

**Synchronous write responsibility** must answer:

- Which step must complete **before** returning success?
- Which step is best-effort and can be repaired later?
- Does “success” mean the DB committed, the cache was written, or all subsequent reads are guaranteed to see the new value?
- If the DB write succeeds and the cache fails, does the API return an error, return a “saved but syncing” status, or use a protected read path?
- If multiple writers concurrently write the same key, which version is allowed to exist in the cache?

Do not use the term “synchronous” without defining the **acknowledgement contract**.

## 3. Comparison with Other Write Strategies

| Strategy | Primary Write Path | Cache After Write | Trade-Offs |
| --- | --- | --- | --- |
| **Write-through** | Write through coordination layer; write backing source in the synchronous handling path | Attempts to update new copy immediately | Subsequent reads likely hit new value, but increases write latency and dual-write concerns |
| **Cache-aside + invalidate** | Write DB; delete related keys after commit | Empty until next read reloads | No need to push new value to cache, but next read may miss; invalidation must be reliable |
| **Write-around** | Write directly to source, avoiding populating cache on write path | Usually loaded on later read; old copy must be handled | Fits write-heavy/read-rarely workloads; avoids cache pollution |
| **Write-behind / write-back** | Write cache/queue first, flush to source later | New value in cache before DB write is certain to finish | Faster write path, but requires handling durability, data loss, ordering, and replay |

**Important distinction:** calling `cache.put(key, value)` right after `repository.save(value)` does not by itself prove a write-through strategy achieves strong consistency. You must define transaction ordering, multi-instance updates, and recovery when a step fails.

## 4. Typical Synchronous Write Sequence

In a service using a DB as primary source and Redis as a shared cache, one basic organization is:

```mermaid
sequenceDiagram
    participant Client as Client
    participant App as Write service
    participant DB as Database
    participant Cache as Cache
    Client->>App: PUT /products/p-17
    App->>DB: BEGIN, versioned update
    DB-->>App: Written in transaction
    App->>DB: COMMIT
    DB-->>App: Commit succeeded
    App->>Cache: Publish new value if newer version
    Cache-->>App: Acknowledge update
    App-->>Client: Return synchronous completion result
```

The timeline above is **an implementation pattern**, not a built-in atomic protocol between DB and Redis. It assumes the cache update step runs synchronously **after the DB commits**, and publishing has a mechanism preventing old copies from overwriting newer ones.

**Why place the cache update after commit?** If you put the new value into the cache before DB commit and the DB transaction then rolls back, readers may observe a value that was never validly persisted. If you push the cache value after commit, the risk of “cache getting ahead of DB” drops, but a **gap** appears between DB commit and cache update: concurrent reads can hit the old copy.

No simple write ordering alone automatically eliminates every inconsistency window when the DB and cache are two independent systems.

### Acknowledgement Points

| Milestone | DB | Cache | What Is Safe to Claim? |
| --- | --- | --- | --- |
| Before write | Old copy | May have old copy | Update has not started |
| After DB commit, before cache put | New copy | May still have old copy | **Source persisted**; cannot claim cache is synchronized yet |
| After cache put succeeds | New copy | Target entry received update command successfully | Write path finished required steps; still need race and multi-tier protections |
| Cache put fails after DB commit | New copy | Unknown: old, empty, or uncertain result | Must report partial state and trigger recovery |
| DB commit fails | Cannot assume success | Must not publish new copy as committed | Return error or uncertain transaction outcome, perform verification |

“Cache put succeeded” usually only means the cache provider acknowledged the operation under its semantics. It **does not** mean every reader, every L1 replica, backup, or region sees the new copy, nor does it imply the cached data is durably persisted across failures.

## 5. What Makes Write-Through Worth Choosing?

Three illustrative data groups:

| Group | Characteristics | Initial Assessment |
| --- | --- | --- |
| Product metadata | Read repeatedly, modified infrequently; viewers should see new version after edits | Write-through can help if cache updates are reliable |
| Shared routing rules | Many requests read one value set; admin edits need fast propagation | Can use write-through combined with versioning/invalidation across all stores |
| One-time event logs | Written continuously, rarely re-read under same key | Write-through causes wasteful cache writes; consider write-around |
| Inventory on order checkout | Read and written frequently, requires concurrency control | Cache may serve display, while checkout decisions must rely on authoritative source/transactions |
| Pricing with immutable rule versions | Many reads of same version | Can cache by version; an invalidation/version strategy may be simpler than overwriting |

**Do not choose a strategy solely from read/write ratios.** You need to know which data may be stale, the number of related cache keys, cache write cost, multi-instance topology, and recovery handling.

## 6. Synchronous Does Not Mean Atomic

A DB transaction can guarantee atomicity across multiple rows within **the same DB**. Redis and a SQL database do not normally belong to that same transaction. When updating via two operations:

```text
DB COMMIT OK
REDIS SET network failure
```

The DB changed while the cache may not have changed. You cannot “roll back” a DB commit simply because a Redis command failed when that rollback is no longer inside the transaction. In timeout cases, you may also **not know** whether Redis executed the command or not.

Distinguish three commitment levels:

1. **Synchronous attempt:** the service tries to execute both operations during the request rather than deferring the entire cache update to a background job.
2. **Acknowledged sync:** the API returns success after both DB commit and required cache operations are acknowledged; if an intermediate failure occurs, the API must reflect partial state per contract.
3. **Strong read guarantee:** every request arriving after the acknowledgement point sees the new version within the required scope. This level requires additional consistency design: a unified transaction or version/fencing mechanisms and full synchronization across read tiers.

Ordinary write-through **does not automatically deliver level 3** across two independent systems. Multi-region systems or per-instance L1 caches make defining change visibility timing even more critical.

If the business requires strong correctness like balances or payment decisions, do not place ultimate trust in a cache copy updated only by two non-atomic writes. Use authoritative transactions/checks or a specifically designed and verified consistency protocol.

## 7. Responsibility When Individual Steps Fail

The error-handling table must be finalized **before** implementation:

| Failure Point | What Is Known | Practical Handling | What to Avoid |
| --- | --- | --- | --- |
| Validate/authorize fails | Write not permitted | Return business error; do not touch DB/cache | Touching cache before verifying permissions |
| DB transaction rollback | No valid commit | Do not publish new value; return error | Returning success just because cache updated |
| DB commit succeeds, cache update fails | Source is new; cache may be stale | Record *repair pending* state, controlled retry/invalidate, or route read path to source | Pretending both stores are synchronized |
| Redis timeout with unknown outcome | DB committed; Redis may or may not have written | Idempotent version-based retry; observe/reconcile | Blind retry with non-idempotent side effects |
| Client disconnects after DB commit | Write may have succeeded | Trace request ID, read state from source, idempotency on retry | Automatically creating duplicate write transactions |
| Cache update finishes after newer update | DB may already be on a newer version | Publish only if version is not older; atomic version check | Blind overwrite with earlier-loaded/running value |
| Failure writing one L1 among replicas | Some instances retain old copy | Broadcast invalidation/version, bound copy age, check freshness | Deleting cache only on the instance handling the write |

Two common API contract options after DB commit when cache is not yet synchronized:

- **Allow asynchronous recovery with disclosed state:** return a result showing the source committed while cache sync is pending; must ensure the read path avoids serving stale cache meanwhile, if required by the freshness contract.
- **Require strict ack:** do not confirm write-through completion until cache update is acknowledged; return clear status so the client can query it. Avoid reporting “entire write failed” when the DB actually committed.

Which is right depends on the business. Retries require idempotency keys, optimistic locking or versions, and transaction state so duplicate charges, orders, or events are not generated.

### How Much Does an Outbox Solve?

A **transactional outbox** records a change event inside the same DB transaction. A consumer reads the event and updates or invalidates the cache upon errors or delays. It prevents permanent loss of change notifications if the process crashes right after DB commit.

However, an outbox **does not automatically make both stores instantaneously consistent**: consumers have lag, events can be delivered redundantly, arrive out of order, or need retries. It must be combined with versions, backlog metrics, idempotent handling, and read-path controls during the inconsistency window.

## 8. Write Contention: Old Copy Finishes After New Copy

Suppose two administrators write to the same product in succession:

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant DB as DB
    participant Cache as Redis
    A->>DB: Commit name A, revision 11
    DB-->>A: OK rev 11
    B->>DB: Commit name B, revision 12
    DB-->>B: OK rev 12
    B->>Cache: PUT rev 12
    Cache-->>B: OK
    A->>Cache: PUT rev 11 (delayed)
    Cache-->>A: OK if blind overwrite
    Note over Cache: Cache reverts to rev 11 even though DB is rev 12
```

Both requests writing **synchronously** does not guarantee Redis command order matches DB commit order. Network delays, retries, or thread schedulers can still invert ordering.

### Version-Conditional Updates

Each record should have a **monotonically increasing `revision` issued by the authoritative source**. When writing a value to cache:

- If the key has no data, write only a version compliant with current rules.
- If the stored copy has a higher revision than the one to be written, discard the older copy.
- If revisions are equal, allow only idempotent operations with equivalent content.
- If the cache is in an unknown state or has a tombstone/newer version marker, obey the ordering defined for that operation type.

**Revision comparison and writing must be a single atomic operation at the cache**, for example an appropriate Redis script/transaction or compare-and-set guarded within a synchronized scope. Client-side `GET revision → IF → SET` is not atomic, because another writer can interleave in between.

The cached version must also reflect the **source version**; do not use each server's wall clock to order events without reliable synchronization and rules.

### Not Just Writers: Loaders Can Also Reintroduce Old Data

A cache-miss request starts reading the DB at revision 11; a writer commits revision 12, then the rev 11 loader finishes and populates the cache. Protecting only the `write-through put` path is **insufficient**; every cache population or refresh path must use the same versioning/fencing policy or another safe synchronization method.

## 9. Key Design and Invalidation Scope

Example product data key:

```text
product:v3:{tenantId}:{productId}:{locale}
```

If a `product.name` change affects multiple locales or multiple aggregations (product lists, detail pages, recommendations...), a write-through updating only **one key** is insufficient. Inventory:

- **Direct keys:** entity ID, tenant, locale, projection.
- **Derived keys:** category listings, search results, statistics, or reports referencing the entity.
- **Authorization keys:** results that vary by role/permission scope.
- **Multi-tier keys:** Caffeine L1 and Redis L2 copies, even CDN if present.

You do not necessarily need to push new content into every variant. You can write-through the primary entry and **invalidate** dependent aggregations, reloading them on read. What matters is updating all keys the business requires to reflect the new version, while accepting possible cold misses.

In multi-tenant environments, writing cache entries under the right tenant is a baseline safety requirement. Authorization must still be checked, not delegated to key naming.

## 10. Java/Spring Illustration: DB Commit First, Synchronous Cache Publish

The code below illustrates **service-level orchestration structure**, not a standalone compilable project example. `ProductRepository`, `ChangeOutbox`, and `VersionedProductCache` are application interfaces to implement. The goal is to clarify **commit boundaries** and **partial results**.

```java
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public final class ProductWriteService {
    private final TransactionTemplate tx;
    private final ProductRepository products;
    private final ChangeOutbox outbox;
    private final VersionedProductCache cache;

    public ProductWriteService(
            TransactionTemplate tx,
            ProductRepository products,
            ChangeOutbox outbox,
            VersionedProductCache cache) {
        this.tx = tx;
        this.products = products;
        this.outbox = outbox;
        this.cache = cache;
    }

    public WriteResult update(UpdateProduct command) {
        // execute() returns normally only after the transaction completes.
        ProductSnapshot committed = Objects.requireNonNull(
            tx.execute(status -> {
                ProductSnapshot updated =
                    products.updateWithExpectedRevision(command);

                // Same DB transaction; event used to repair cache when needed.
                outbox.recordProductChanged(
                    updated.tenantId(),
                    updated.productId(),
                    updated.revision()
                );
                return updated;
            })
        );

        try {
            // Application-defined API:
            // atomically publish if revision is not older than cached copy.
            cache.publishIfNewer(committed);
            return WriteResult.synced(committed);
        } catch (RuntimeException cacheError) {
            // DB already committed: do not falsely report that DB rolled back.
            // Outbox will retry; read path needs rules while sync is pending.
            return WriteResult.cacheRepairPending(committed);
        }
    }
}
```

**Mandatory requirements when turning illustrative code into production code:**

1. `updateWithExpectedRevision` must enforce optimistic locking/versioning in the DB so two writers do not silently overwrite business data.
2. The outbox must be written in the same DB transaction; otherwise a gap remains between commit and event emission.
3. `publishIfNewer` must execute version comparison and update **atomically**. Standard Spring Cache `Cache.put()` does not promise this revision check.
4. `WriteResult.cacheRepairPending` must be an explicit API state; do not conflate it with `synced`. Must have monitoring, recovery deadlines, and an appropriate read path.
5. The code above does not implement the strong guarantee “all readers after DB commit immediately see the new version”. If required, add version checking/cache bypass/full synchronization.
6. When DB commit hits a timeout or uncertain outcome, query transaction status and prevent duplicate retries; the `catch cacheError` branch above applies only after `tx.execute` returns normally.

**Why not just annotate the same method with `@Transactional` and `@CachePut`?** Because the transaction advisor and cache advisor have execution timing dependent on configuration; cache updates may occur before DB commit. `@CachePut` also does not handle atomic dual-write, revision fencing, or recovery. Annotations can be used once exact ordering, transactions, and provider behavior are verified, but strong sync guarantees should not be inferred from annotations alone.

## 11. Caffeine, Redis, and Spring Cache Enforce Different Responsibilities

### 11.1. Caffeine (Local Cache)

Caffeine runs inside the JVM. A service can synchronously call cache `put` after DB commit, but that operation changes only **the current instance's cache**. With four replicas, the remaining three replicas can still hold the old copy.

When using Caffeine L1, consider:

- Invalidation/broadcast events to replicas or appropriate key versioning.
- TTL/expiry as an additional bound, not a substitute for a short freshness contract.
- How a replica that missed events due to restart/partition recovers.
- Contention between loaders, refreshes, and writers per JVM.

Caffeine suits frequently read data needing low lookup cost; it does not by itself create a distributed write-through system.

### 11.2. Redis (Shared Cache)

Redis lets multiple instances share entries. A write command can be acknowledged quickly by Redis, yet:

- Redis and the DB are two independent write targets; a successful `SET` does not guarantee DB commit.
- Redis replication/persistence have their own semantics; do not assume all replicas received the data just because the client got `OK`.
- Redis can evict entries before TTL or entries can expire; the DB must still handle misses.
- If keys carry revisions, conditional updates may require Redis-specific atomic operations.

Illustrative cache payload:

```json
{
  "revision": 42,
  "tenantId": "tenant-42",
  "productId": "p-17",
  "name": "Work desk",
  "updatedAt": "2026-11-20T09:00:00Z"
}
```

Do not use update timestamps as a replacement for revisions unless timestamps are guaranteed monotonically increasing across all write paths. Value metadata helps compare/observe versions, while checking `revision` and writing the value still needs to be atomic.

### 11.3. Spring Cache (Abstraction Layer)

Spring Cache provides convenience for reading/writing/deleting via `@Cacheable`, `@CachePut`, `@CacheEvict`, or `CacheManager`. By default, it does not:

- Merge SQL transactions and Redis writes into one atomic transaction.
- Update all derived keys upon change events.
- Broadcast invalidation to L1 caches across all replicas.
- Perform revision comparisons before `put`.
- Prevent stale loaders from finishing late and populating old values.

When correctness is central, explicitly define a *write coordinator* and conditional publish/invalidate interfaces, and test against the real cache provider rather than checking annotations alone.

## 12. Do TTL, Eviction, and Write-Through Conflict?

No. Write-through governs the **write path**; TTL/eviction governs **entry lifecycle**. An entry just written via write-through can still:

- Expire due to policy TTL.
- Be evicted when the cache fills or memory policy triggers.
- Be deleted by invalidation because another dependent source changed.
- Not be cached if payload size is too large or admission rules exclude it.

When an entry disappears, the next read must load from the source or serve per system policy. Hence write-through does not promise “every subsequent read always hits”.

**Write amplification:** if a product is written 10,000 times yet read only 10 times, write-through adds many rarely used cache updates. In such cases consider write-around or invalidation only. Conversely, a rarely written value read millions of times may justify proactive cache updates.

### Negative Caching and DELETE Operations

If the cache holds “not found” entries (negative cache), creating a new record must invalidate/update the negative entry to avoid returning stale 404s. When deleting a product, you cannot retain the old payload just because write-through previously always used `put`:

- Delete the cache key, or write a versioned tombstone with an appropriate TTL.
- Tombstones help prevent late writes/loads from recreating deleted records in some architectures, but require monotonic versioning and capacity limits.
- If deleting an entity affects lists/aggregations, handle derived keys as well.

Avoid caching access-control results such as “forbidden” shared across users when the key does not distinguish permission scopes.

## 13. Calculating Synchronous Cost When Deciding Deployment

Suppose an update operation in a **hypothetical** example:

- DB commit takes 15 ms.
- Post-commit Redis update takes 3 ms.
- Coordination and serialization add 1 ms.

Sequential write-path time may be close to:

\[
T_{\text{write}} \approx T_{\text{DB}} + T_{\text{cache}} + T_{\text{overhead}}
= 15 + 3 + 1 = 19\ \text{ms}
\]

Without write-through, DB write may finish near 15 ms plus other overhead, though cache handling is still required. Numbers are illustrative; p95/p99 network latency, lock contention, retries, transactions, and replica lag can make real results diverge sharply from averages.

**Another metric worth measuring:** the write path may be a few milliseconds slower, yet reads immediately following writes can avoid cache misses. Net benefit depends on read load, hit rate, percentage of writes followed by reads, payload size, DB cost, and freshness.

| Goal | Metric | Signal to Investigate |
| --- | --- | --- |
| Synchronous write | `write_latency_p50/p95/p99`, DB commit time, cache publish time | P99 rises when Redis is slow or disconnected |
| Partial outcomes | `cache_repair_pending_total`, `repair_age_seconds`, outbox backlog | DB committed but cache remains stale past deadline |
| Correctness | `cache_revision_lag`, stale read count, version mismatch errors | Readers see lower revision than source |
| Source load | DB reads/writes, query latency, connection saturation | Retries or misses surge load onto DB |
| Cache efficiency | Hit/miss, eviction, memory, payload size | Writing many entries rarely ever read |
| Concurrency | Overlapping updates count, publishes rejected for stale version | Write ordering and retries need inspection |
| Multiple replicas | Invalidation propagation time, replicas missing events | L1 serves stale data |

Compare against a baseline under the same workload, testing cold cache, slow Redis, DB failover, and traffic spikes. Do not evaluate solely by successful `cache.put` counts.

## 14. Mandatory Test Scenarios

A write-through implementation can pass happy-path unit tests while still containing consistency bugs. The scenarios below verify the **chosen write contract**:

| Scenario | Simulated Action | Expectation |
| --- | --- | --- |
| Successful write | Both DB commit and cache publish succeed | API returns completion status, cache holds matching revision |
| DB rollback | Constraint or transaction failure | Cache does not publish uncommitted copy |
| Cache publish fails after commit | Redis timeout or unreachable | API reflects partial result; repair/read protection triggers |
| Retry same command | Client retries with idempotency key | Does not create duplicate business side effects |
| Two overlapping writers | Rev 11 publishes after rev 12 | Cache does not regress to rev 11 |
| Stale loader finishes late | Loads rev 11, writer commits rev 12 | Loader does not place rev 11 into shared cache |
| Multi-instance L1 | Write via replica A, read via B | Meets freshness contract or B reads source/new version |
| Record deletion | DELETE then stale loader completes | Deleted record does not reappear |
| Cache eviction/TTL | Entry vanishes right after put | Reader reloads accurately from source |
| Crash between commit and publish | Kill service after DB commit | Outbox/reconciliation resolves missing cache state |
| Out-of-order event replay | Receive rev 12 then rev 11 | Idempotent/versioned handling, no regression |
| Permission change | User loses view access after update | Cache does not bypass authorization |

Use fault injection or controlled-completion tests to reproduce race orderings; you cannot verify them by running sequential requests in an always-healthy environment.

## 15. Real-World Scenario: Changing Delivery Fee Rules

Suppose a shipping-fee calculation service has rules keyed by `tenantId + regionId`. Every day there are hundreds of thousands of rule reads, while admins edit them only a few times. Business rule:

> After a rule change is confirmed successful, all new fee calculations must use the valid rule version within at most 5 seconds. Orders must not be finalized using stale values.

One approach:

1. **DB as authoritative source:** every rule change increments `rulesVersion` within the transaction.
2. **Write flow:** commit data and outbox, then synchronously publish the new version to Redis; record status if publish fails.
3. **Read flow:** use cache keyed by `tenantId + regionId + rulesVersion` or a controlled version verification mechanism; do not rely solely on a long TTL.
4. **Multiple instances:** if using Caffeine L1, propagate events or check versions so stale rules are never served past 5 seconds.
5. **Consistency boundary:** checkout finalization may need to read/verify the active version at the source or use a business-certified rule snapshot.
6. **Recovery:** outbox consumer retries idempotently by version, measures `repair_age`, and alerts when lag exceeds the constraint.

**Why are end-to-end tests still needed?** Because DB commit time, Redis update, event distribution to L1, and client loading of the new copy all affect when the change actually becomes visible. “Called write-through” is not enough proof that the 5-second bound is met.

## 16. Practice Exercise: Choosing a Write Contract and Failure Handling

Given a UI configuration management service:

- 100,000 reads/day across 200 keys corresponding to `tenant + locale`.
- 30 writes/day, content edits performed by administrators.
- DB is the authoritative source; the app has three replicas using shared Redis and Caffeine L1.
- When an administrator receives “applied”, users must see the new configuration across all replicas within at most 10 seconds.
- Redis occasionally times out for 2 seconds; replicas can suffer brief event disconnections.

**Questions:**

1. What benefits can write-through along the DB commit → Redis update path bring to this workload?
2. If the DB committed but Redis timed out, what may the API say and what must it not say?
3. Why is updating Redis alone insufficient to guarantee Caffeine L1 instances see the new value?
4. If writer A commits rev 20 and writer B commits rev 21, yet A publishes later, how must the cache handle it?
5. Choose a recovery approach when the service crashes after DB commit and before Redis update.
6. Which metrics and test scenarios prove the “all replicas within 10 seconds” goal is achieved?

### Suggested Answers

- **Benefits:** proactive updating on the write path reduces misses on subsequent reads, fitting read-heavy/write-light data; still monitor write latency and memory.
- **Redis failure:** DB already committed, so do not return a false message claiming the entire DB transaction rolled back. You may report “source saved, syncing”, or an unconfirmed-apply status per contract. Ensure the read path does not serve stale config past 10 seconds.
- **Caffeine L1:** each replica has separate memory; updating Redis does not automatically delete entries already inside Caffeine. Need multi-instance invalidation, version checks, and bounded data age.
- **Revision ordering:** publish revisions using atomic compare-and-set; require rev 20 not to overwrite rev 21. Stale data from loaders must pass through the same protection.
- **Recovery:** write an outbox inside the DB transaction and run a retry/invalidation consumer; idempotent replay, backlog metrics, and regression prevention.
- **Verification:** measure time from commit until each replica reads the new revision; test cache mismatches, stale age, failovers, Redis timeouts, lost events, and writer contention.

### Implementation Decision Table

Fill this out for your system before writing code:

| Question | Decision to Document |
| --- | --- |
| Which source is authoritative? | Specific DB/record/transaction |
| After which milestone is a write considered complete? | DB commit? Cache publish? All readers see new version? |
| Is a partial success state needed? | API response, idempotency key, how clients query status |
| Which caches receive the new copy? | Redis, every Caffeine instance, derived keys |
| What prevents old writes from overwriting? | Revision, CAS/fencing, monotonic checks |
| What if publish fails or crashes? | Outbox, retry, reconciliation, read fallback |
| How much staleness is allowed? | Business target and real measurement path |
| When does expiration/eviction happen? | TTL, capacity, alerts, and cold misses |
| How is success measured? | Latency, load, revision lag, staleness, errors, and memory |

## Conclusion

**Write-through** assigns responsibility for writing the source and updating the cache to a single handling path with an explicit acknowledgement contract. It is especially suitable when data is read repeatedly and proactively placing the new copy into the cache is more advantageous than waiting for the next read to load it. However, **two synchronous write operations do not equal an atomic transaction between DB and Redis**, nor do they automatically synchronize Caffeine across replicas.

A sound design must specify DB commit, cache acknowledgement points, partial-success responses, update ordering, copy invalidation, recovery mechanisms, and freshness measurement. Those decisions balance read latency and source load reduction against correctness requirements and cache operational costs.
