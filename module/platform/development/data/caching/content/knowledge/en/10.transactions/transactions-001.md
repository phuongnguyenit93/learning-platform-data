# Database Transaction Boundaries and Cache Operations

## Learning Objectives

After this lesson, you will be able to:

- Identify the boundary that a **database transaction** actually manages, distinguishing it from Redis, Caffeine, and event publishing systems.
- Explain why `@Transactional` combined with `@CachePut` or `@CacheEvict` **does not automatically create an atomic transaction** between the database and the cache.
- Choose when to update or invalidate the cache in alignment with commit/rollback, and describe the remaining inconsistency windows.
- Apply **after-commit** invalidation in Spring, recognize the durability limits of in-process callbacks, and understand the role of transactional outbox/CDC.
- Analyze race conditions when reads, refills, updates, and invalidations happen concurrently; determine when to check versions or read from the authoritative source.
- Design tests for failures, freshness, recoverability, TTL, cache stampede, and metrics to protect correctness while reducing latency and origin load.

## 1. Distinguishing "One Transaction" from "Multiple Sequential Operations"

In the **DATA_CACHING** module, caching is used to reduce latency and load on the data source, but it is only useful if cached copies are served under the proper contract for freshness and durability. A common misconception is that if a Spring method has `@Transactional`, then SQL statements, Redis commands, and Caffeine operations will all **commit or rollback together**.

Consider a product price update operation:

```text
updatePrice(product42, 120000):
    database.UPDATE(price = 120000)
    redis.DEL("price:product42")
    return SUCCESS
```

The two lines inside the method are **two operations on two different state-management systems**. They can succeed or fail independently:

- The database manages the SQL transaction with commit, rollback, isolation, and durability mechanisms as configured.
- Redis processes cache commands separately, with its own connection model, memory, replication, and persistence.
- Caffeine stores objects in each JVM's RAM; those changes cannot be rolled back by a SQL transaction.

Therefore, **the call order of two commands is not proof of cross-system atomicity**. What is needed is to identify the authoritative source, the business commit point, and how to bring the cache to an appropriate state after commit.

### Boundary Table of Common Mechanisms

| Mechanism | Boundary It Can Manage | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Single database transaction | Operations enlisted in the transaction according to the actual database/driver and transaction manager | Redis, Caffeine, or other HTTP services committing together with the transaction |
| Spring `@Transactional` | Manages transactions via the Spring transaction manager when calls are intercepted and resources are properly bound | Every Java operation inside the method being able to roll back |
| Redis `MULTI/EXEC` | Executes a group of Redis commands according to Redis semantics | Atomic commit/rollback together with a SQL database |
| Redis Lua script | Server-side Redis operations that are atomic within the scope of the script | Rolling back a SQL commit or preventing the SQL source from returning stale data |
| Caffeine `Cache.put/evict` | Updates an in-memory copy according to provider semantics | Automatically restoring a version when a database transaction rolls back |
| Broker/event bus | Transports events according to its own delivery characteristics | That an event has reached every cache and the database committed at the same moment |

**The source of truth** must be stated explicitly. In this lesson, assume the Pricing database is where committed prices are determined, and Redis/Caffeine are merely refillable copies. If an application uses a durable log as its authoritative source, the transaction boundary and ACK point must be described accordingly; the assumption that "the database is the source of truth" cannot be applied mechanically.

## 2. Why Do Commit and Rollback Matter to the Cache?

Suppose the initial price is **100,000 VND** in the database and Redis. An administrator changes the price to **120,000 VND**.

### Case A: Updating the cache before the database commits

```mermaid
sequenceDiagram
    participant U as Administrator
    participant A as Service
    participant D as Database
    participant C as Cache
    U->>A: Change price to 120,000 VND
    A->>D: BEGIN; UPDATE price
    A->>C: PUT price 120,000 VND
    Note over D,C: Database has not committed yet
    D-->>A: Transaction rollback
    A-->>U: Update error
    Note over C: Cache may still contain 120,000 VND
```

**Problem:** The cache just published a price that never became committed authoritative data. A rolled-back SQL transaction **does not automatically undo** a `cache.put` command already sent externally.

A variant is **deleting the cache before commit**:

1. The writer deletes the old price key.
2. A reader sees a cache miss and reads the source while the writer's transaction has not yet committed, receiving **100,000 VND**.
3. The reader refills the cache with 100,000 VND.
4. The writer commits the new price **120,000 VND** without deleting the cache again.

The result is still stale, even though the writer never wrote an uncommitted price into the cache.

### Case B: Commit the database first, then invalidate the cache

```mermaid
sequenceDiagram
    participant U as Administrator
    participant A as Pricing API
    participant D as Database
    participant C as Cache
    U->>A: Change price to 120,000 VND
    A->>D: BEGIN; UPDATE
    D-->>A: COMMIT succeeded
    A->>C: EVICT price:product42
    C-->>A: Deleted
    A-->>U: Response per write contract
```

On the happy path, this approach helps **avoid publishing uncommitted prices**, and the next cache miss can load the committed price. However, there is still a **window** between commit and evict: requests hitting the cache before deletion may see the old price.

Initial conclusion: **committing the source then evicting the cache** is usually a reasonable starting point for cache-aside, but it **does not create an atomic transaction** and is not enough to prevent every race.

## 3. Distinguishing UPDATE Execution, Commit, Callback, and ACK

A SQL `UPDATE` statement running successfully does not mean the transaction has committed. It can still roll back due to:

- A subsequent business validation throwing an exception.
- A constraint violation or error at commit time.
- The transaction being marked rollback-only by another component.
- Deadlock, timeout, or resource failure.

| Milestone | Has the authoritative data changed durably per the transaction? | Correct Interpretation |
| --- | --- | --- |
| `BEGIN` | No | Opens the transaction |
| `UPDATE` returns modified row count | Not necessarily | Data changed within the scope of the open transaction |
| Java method is about to return | Not necessarily | The transaction interceptor may still need to commit |
| Commit succeeds | Yes, according to the durability guarantees configured on the source | The change is considered effective |
| `AFTER_COMMIT` callback runs | Commit has succeeded | Can invalidate cache and emit post-commit signals |
| Cache evict is acknowledged | The copy at the corresponding provider has been deleted per the protocol | Does not prove every local/replica cache has been cleared |
| Client receives ACK | Depends on the API contract | Must know whether ACK represents source commit or also synchronization steps |

Avoid saying "the transaction succeeded" when the only thing that happened is that a repository method returned. When a client sees a timeout, it may not know whether the server committed or not; non-idempotent operations need an **idempotency key** or a result-lookup mechanism instead of blind retries.

### Database Durability Has a Specific Scope

"Committed" means succeeded according to the **transaction and durability configuration of the database** in use. It does not inherently guarantee survival across all types of failover or multi-region outages. Durability and replication levels must be verified against business requirements. Similarly, receiving `OK` from Redis does not mean Redis is durably synchronized with the SQL transaction.

## 4. Spring `@Transactional` and Cache Annotations: Never Guess the Order

A reasonable-looking example:

```java
@Transactional
@CacheEvict(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId"
)
public void changePrice(
        String tenantId, long productId, BigDecimal newPrice) {
    repository.updatePrice(tenantId, productId, newPrice);
}
```

Yet this code is **not enough to prove that eviction happens after the database commits**. Cache advice and transaction advice have an application order that depends on AOP configuration and the transaction manager. `@CacheEvict` runs by default after a successful method invocation, but **"after the method" is not always equivalent to "after commit"** if the transaction boundary lies outside the cache advice.

### Common Error-Prone Points

- `@CacheEvict(beforeInvocation = true)`: deletes before the method runs, even if the update later rolls back.
- `@CachePut`: updates the value from the method result; if executed before commit or before all conditions are confirmed, the cache may see invalid data.
- **Self-invocation:** a method inside a bean calling another method on the same bean annotated with `@Transactional` or `@CacheEvict` without going through the Spring proxy may bypass the advice.
- **Rollback rules:** by default Spring usually rolls back on `RuntimeException` and `Error`; checked exceptions may require explicit rollback configuration. Actual behavior depends on the transaction setup.
- **Multiple transaction managers:** `@Transactional` must use the right manager and participating data source; a transaction on datasource A does not automatically cover datasource B.
- **Async/thread boundaries:** transaction context is usually bound to the execution thread; handing off to an asynchronous worker does not mean the worker remains inside the source transaction.

Tests should be used to verify the order rather than reading annotations and inferring behavior.

### Does a Transaction-Aware Cache Manager Solve Everything?

Spring provides a **transaction-aware cache** mechanism to defer certain cache operations such as `put`, `evict`, or `clear` until after a successful commit when transaction synchronization is active. This helps with commit–cache ordering. However:

1. You must verify that the CacheManager/provider is actually configured in a transaction-aware manner.
2. Not all cache operations can be deferred identically; operations requiring immediate effect such as `putIfAbsent` and `evictIfPresent` have different semantics.
3. Deferral still relies on an **in-process callback**: the process can die after commit before the cache command is executed.
4. If the post-commit cache command fails, **the database does not automatically roll back** with it.

Thus, a transaction-aware cache helps with operation timing, **it does not replace durable events or solutions for handling lost invalidations**.

## 5. Spring Implementation Pattern: Requesting Cache Deletion After Commit

Authoritative write path:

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
            String tenantId, long productId, BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        int updated = repository.updatePrice(
            tenantId, productId, newPrice);
        if (updated != 1) {
            throw new IllegalStateException("Product not found");
        }

        // Published inside the transaction; AFTER_COMMIT will handle it later.
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
```

Cache invalidation listener:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("productById"),
            "Cache productById is not configured"
        );
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
```

In this example, repository/domain classes and Spring imports are assumed to exist. Key conditions:

- The `changePrice` method must run **through the Spring transaction proxy** and inside an actually active transaction. By default, a `@TransactionalEventListener` does not run when there is no corresponding transaction (unless `fallbackExecution` is configured).
- `AFTER_COMMIT` is invoked only after the transaction has committed successfully; on rollback, this event does not cause the listener to clear the cache.
- The evicted key must **match the read-path key exactly**: tenant, productId, schema version, and market/currency context if applicable.
- `cache.evict` is scoped to the provider: Caffeine only deletes the copy **inside the current JVM**; shared Redis may delete the shared copy but does not automatically clear Caffeine on other instances.
- An after-commit listener runs in-process and **does not automatically provide durable retries** if the process dies or the cache is unavailable.

**API response:** If the DB commits successfully and then the post-commit listener throws an error, returning an error to the client may mislead the client into thinking the change rolled back. Production designs must clearly separate source-write status from invalidation status, observe cache errors, and decide retries based on idempotency/contract. Do not attempt to "roll back the DB" from an after-commit callback.

## 6. When Do You Need Transactional Outbox or CDC?

Suppose the database commits the new price, but the API process terminates **right before the callback sends the evict command**. An internal in-memory event can be lost. Relying solely on TTL means the stale price may be served until expiration or even longer if a refill source lags.

A common solution is the **transactional outbox**:

```mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant DB as Database + Outbox
    participant P as Publisher
    participant Q as Broker
    participant C as Cache invalidator
    participant K as Redis / local invalidation bus
    U->>W: Change price
    W->>DB: BEGIN; UPDATE; INSERT outbox
    DB-->>W: COMMIT
    W-->>U: Success per authoritative source
    P->>DB: Read committed outbox
    P->>Q: Publish ProductChanged
    Q->>C: Deliver event
    C->>K: Evict affected keys
    C-->>Q: ACK after successful processing
```

Within the **same database transaction**, the writer persists both the business update and **the intent to publish the event**. If the transaction rolls back, both roll back together; if it commits, the event remains in the outbox for the publisher to continue after a restart.

Conceptual SQL example:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId AND id = :productId;

-- Only INSERT the event if UPDATE actually updated exactly one record.
INSERT INTO outbox (
    event_id, aggregate_type, aggregate_id,
    event_type, payload, created_at
) VALUES (
    :eventId, 'Product', :productId,
    'ProductChanged', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

This SQL snippet illustrates the idea, **not a complete script**: real code must check the updated row count, version locking under contention, tenant, event schema, and outbox metadata. The publisher/consumer must be designed for **at-least-once** delivery, idempotency, retry/backoff, dead-letter or manual-intervention state, and backlog metrics.

### Limitations to State Clearly

- Outbox ensures **invalidation intent is not lost** within the database's durability scope, but **does not make the cache change simultaneously with commit**.
- Successfully sending an event **does not mean all copies are cleared**; the consumer must determine affected keys/namespaces.
- Events can **be redelivered or arrive out of order**; repeated evicts are usually idempotent, whereas **refreshing a value from an old payload** risks rolling back the version.
- **CDC** (Change Data Capture) from the transaction log is another option when source changes must be captured, including write paths that do not emit events directly. It also requires managing offsets, ordering, lag, retries, and mapping from source changes to cache keys.
- Outbox does not completely eliminate the **post-evict read-fill race**; version controls or an explicit stale-acceptance contract are still required.

## 7. Race Conditions: Correct Ordering Is Still Not Enough

### 7.1. Reader Refills an Old Version After the Writer Deleted the Key

| Time | Reader R | Writer W |
| --- | --- | --- |
| T1 | Cache miss; reads database and gets `version=7` | — |
| T2 | Processing, has not put into cache yet | UPDATE + **COMMIT** `version=8` |
| T3 | — | Evicts key successfully |
| T4 | **Puts version=7 into cache** | — |
| T5 | Next reader hits v7 | — |

At T3 the deletion executed properly, yet R can still reintroduce stale data. Several measures based on requirement level:

1. **Source with monotonically increasing version** per committed transaction; cache entries carry the version to identify the value.
2. **Conditional cache write and trusted version watermark:** disallow an old task from filling v7 when the source already knows the minimum version is v8. Comparing versions only against the value **currently in the cache** is insufficient if the key was just deleted and v8 is not present to compare against.
3. **Generation token/epoch:** switch key namespaces or generations when broad invalidation is needed so readers holding an old generation do not write into the new generation's keys.
4. **Refill/invalidation coordination:** single-flight or locks designed at instance/cluster scope, paired with timeouts/fencing tokens. Local locks do not protect multiple instances sharing Redis.
5. **TTL as a safety net** alongside invalidation, with a bounded stale contract; never treat TTL as proof of immediate consistency.

For critical decision data such as account balances, order checkout prices, inventory reservations, or access permissions, **reading/writing at the authoritative source** remains necessary; never trade correctness for hit ratio.

### 7.2. Two Writers Updating the Same Entity

Writer W1 commits v8, W2 commits v9. If the v9 event is processed before the v8 event:

```text
consumer receives:
  ProductChanged(version=9)
  ProductChanged(version=8)  // arrives later due to retry or network
```

If the consumer only calls `DEL`, a late old event may delete a newly loaded entry, increasing misses without **writing v8 back**. If the consumer uses `SET valueFromEvent`, it may overwrite v9 with v8. Therefore:

- Events should carry an `eventId` and an appropriate `sourceVersion`.
- Value-based refreshes must perform an **atomic version check**.
- If the source uses optimistic locking, writers must check the version on commit to prevent lost updates.
- If reading the source via a lagging replica, the consumer/refill must account for **replica lag** and not assume a miss always loads the latest state.

### 7.3. Cache and Transaction Isolation

Database transaction isolation governs what data is observable between transactions **within the database scope**. It does not eliminate these two problems:

- **A cache hit outside a transaction** can return v7 while the database has already committed v8.
- **A read transaction with an old snapshot** refills v7 into the shared cache after another writer has committed v8, even though the database is obeying its isolation level properly.

Especially under `REPEATABLE READ`/snapshot isolation, data read inside a transaction may be valid for **that transaction's snapshot** but should not be pushed into a shared cache as the "latest" copy after another transaction has committed. You must define where and when refills are permitted.

## 8. Redis Transactions Differ from SQL Transactions

Redis provides features like `MULTI/EXEC`, Lua scripts, and individual commands that are atomic under Redis semantics. They are useful for coordinating **multiple keys or conditions inside Redis** within the provider's boundaries, but **they do not enlist a SQL database into the same transaction**.

```redis
MULTI
DEL price:t9:42
DEL productDetail:t9:42
EXEC
```

The example above organizes deletions inside Redis; it **does not prove** that the SQL statement updating the price committed earlier is in the same transaction. In Redis Cluster, multi-key commands/transactions have restrictions related to **hash slots** and require appropriate partitioning design.

Another note: Redis transactions do not share the same rollback model for command execution errors as SQL transactions; never assume every Redis command group has "all-or-nothing" semantics that roll back modified data on every error type. Check the semantics of the exact command/transaction in use and avoid using it as a replacement for business source transactions.

### Should You Use Distributed Transactions / 2PC?

Some systems have distributed commit coordination mechanisms, yet applying **two-phase commit** across databases and caches usually increases complexity, lock duration, and availability coupling among participants. Standard Redis/Caffeine **do not participate in XA/2PC in typical caching usage**, so never assume merely adding an annotation achieves atomic commit.

For caches that are merely refillable copies, the pragmatic approach is usually:

1. Choose **one authoritative source** responsible for transactions and durability.
2. Persist data and notification intent using an **outbox in the same transaction** when post-commit reliability is required.
3. Accept and measure the cache's **convergence window**, or **bypass the cache** for operations where stale data is unacceptable.

## 9. Multi-Instance and Multi-Tier Caches: Instance A's Transaction Does Not Protect B

Consider this architecture:

```text
                +--> Caffeine L1 (API A) --+
Clients ------->|                         +--> Redis L2 --> Database
                +--> Caffeine L1 (API B) --+
```

The writer runs on A, commits to the database, then clears A's L1 and Redis L2. **B's L1 can still hold stale data** if there is no notification mechanism. Thus:

- With **local Caffeine**, each instance needs an invalidation receiving policy, TTL, and recovery mechanism after going offline or missing events.
- With **shared Redis**, deleting a Redis key does not automatically clear Caffeine on other instances; stronger guarantees require a bus/pub-sub/outbox and scope verification.
- With **Redis Cluster**, identify involved keys and nodes; monitor lag, memory, and errors per shard.
- With **multi-tier caches**, define lookup order, each tier's TTL, and how to prevent a stale L1 from returning a hit after L2 has refreshed.

Non-durable pub/sub notifications can be lost while an instance is offline. If the business requires no lost events, use a durable stream/message mechanism or reconcile generations/versions with an authoritative source. If bounded staleness is acceptable, L1's TTL must reflect that bound.

## 10. The "Read-Your-Writes" Problem Immediately After a Transaction

After an administrator successfully updates a price, they normally expect a page reload to **show the new price**. Yet if the application uses cache-aside and asynchronous invalidation, a post-commit request may still hit the stale cache before the consumer runs.

**Read-your-writes** is a distinct contract: the actor who just performed a confirmed write must see the version they wrote or a newer one.

Design approaches:

- Return the committed entity in the write response with `sourceVersion` for client verification.
- For a specific window or session, bypass the cache if the cached version is lower than the acknowledged write version.
- Carry a **minimum version watermark** per session, returning a cache entry only when `cachedVersion >= requiredVersion`.
- Read from the authoritative source when a business decision requires fresh data immediately.

Do not confuse read-your-writes with **monotonic reads**: monotonic reads require never going backward to a version older than one **already read**, whereas read-your-writes protects the version **successfully written**. Both guarantees can be combined, but neither comes automatically from `@Transactional` or `@CacheEvict`.

## 11. Response Timing: Cache Errors Must Not Obscure Source Outcomes

Suppose a write flow proceeds as follows:

```text
T1: Pricing database COMMIT v8 succeeds.
T2: Redis DEL times out.
T3: Client receives HTTP 500 and retries the change.
```

At T2, Redis may **have already executed DEL with the response lost**, or the command may not have run. More importantly: **the database already committed v8**; an error received by the client cannot be treated as evidence that v8 does not exist.

For write commands with non-idempotent side effects such as debiting balances, incrementing counters, or creating new orders, retrying blindly can cause **double execution**. Designs must:

1. Choose the **ACK boundary**: for example, succeed once the database has committed; cache invalidation is recoverable post-commit work.
2. Use an **idempotency key**, unique business key, or optimistic version when needed so retries after timeouts do not create duplicate business effects.
3. Record the state "commit succeeded but invalidation delayed/failed" in metrics/logs or a durable work mechanism.
4. Never return a "rolled back" claim to the client solely because cache eviction failed.
5. Distinguish **accepted for processing** from **committed** if the architecture uses an asynchronous queue for writes.

With write-behind (buffering writes and syncing to the database later), the source may **not yet have committed at ACK time**. Never use a Caffeine RAM buffer or an evictable cache as the sole holder of changes whose contract requires durability; durable logs, replay, backpressure, and proper status reporting are required.

## 12. TTL, Eviction, and Stampede Do Not Replace Transactions

| Mechanism | Helps With | Does Not Automatically Solve |
| --- | --- | --- |
| **TTL / expiration** | Bounds entry age; reduces reliance on lost invalidation events | Making the cache fresh immediately when the source commits |
| **Eviction** | Keeps capacity within budget; removes entries when full | Deciding which version is correct |
| **Single-flight** | Limits concurrent requests loading a single missed key | Making a lagging read replica fresh |
| **Refresh-ahead** | Preloads hot keys to reduce misses | Can write back a stale value if refresh runs before commit and puts late |
| **Namespace generation** | Logically replaces a large set of keys with a new-generation key | Creating a transaction between the generation pointer and the source |
| **Conditional cache write** | Can prevent writing a version lower than an authoritative watermark | Detecting every discrepancy if the trusted watermark was lost |

During mass invalidation, many readers hitting cache misses simultaneously can subject the database to a **cache stampede**. Concurrent loads must be bounded, with TTL jitter where appropriate, batch reads, admission control, and backoff. However, never "solve" this by allowing stale entries for a business decision where stale data is forbidden.

If the cache is temporarily unavailable, the application can **degrade** to reading the source when the system permits, while protecting the source against retry storms. Timeouts/circuit breakers and load tests are needed to establish limits.

## 13. Choosing a Design by Consistency Requirement

| Scenario | Business Requirement | Design Direction |
| --- | --- | --- |
| Product description | Tolerates being tens of seconds stale per contract | DB commit + post-commit invalidate, fallback TTL |
| Display price | Needs to be relatively fresh, with measured stale window | Outbox/CDC, cache-aside, commit-to-invalidation lag metric |
| Checkout price | Must not finalize orders on expired prices | Verify/commit at authoritative Pricing service |
| Inventory reservation | Prevent overselling under concurrent requests | Conditional update/transaction at Inventory; cache is advisory only |
| Recently edited profile | Writer must see their own changes | Read-your-writes via version/session or source read |
| Revoked access permissions | May require immediate revocation | Check permissions at a source with policy-compliant guarantees, invalidate/bypass appropriately |
| Analytics counters | Tolerates aggregation lag | Batch/write-behind if ACK point and durability are clearly defined |

There is no blanket conclusion that "cache-aside is wrong, write-through is right." Whether a strategy meets needs depends on **required guarantees**, transaction boundaries, ACK points, reload sources, concurrency, and failure recovery.

## 14. Testing Transaction–Cache Behavior with Intentional Interception Points

Instead of testing only "UPDATE then GET," use a test fixture that can intercept at `beforeCommit`, `afterCommit`, `beforeEvict`, `beforeCachePut`, and simulate network loss.

| Scenario | How to Construct | What to Verify |
| --- | --- | --- |
| Successful commit | UPDATE price and commit | Evict executes **after commit** as designed |
| Rollback | Intentionally throw exception to roll back | Cache is not updated with uncommitted value; AFTER_COMMIT listener does not run |
| Commit failure | Trigger constraint/commit error | New price is not published as committed |
| Post-commit Redis error | Cause `DEL` timeout | Database still holds new price; outbox/retry/TTL handles per contract |
| Post-commit process crash | Stop app before post-commit callback | Outbox retains event for publisher replay |
| Miss read during write transaction | Early evict, reader loads old price | No "stale cache reappears after commit" bug per chosen mechanism |
| Read-fill race | Reader loads v7, writer commits v8/evicts, reader then puts v7 | Versioning/coordination prevents it or stale window is bounded and documented |
| Two writers + out-of-order events | v8, v9 committed, consumer receives v9 then v8 | Old value does not overwrite new value |
| Multi-instance Caffeine | Writer on A, reader on B | Invalidation/TTL on B satisfies the contract |
| Redis/DB replica lag | Cache miss after commit, loader reads lagging replica | Stale data is not treated as latest when business rules forbid it |
| Client retry after timeout | DB commits but response lost | No duplicate order/transaction created when idempotency exists |
| Cache loss and warm-up | Clear Redis, multiple requests read same key | Database QPS, p99, and single-flight stay within bounds |
| Out-of-band write path | Batch import or admin SQL updates source | Outbox/CDC/reconciliation covers that write path |

**Concurrency testing** must deliberately control operation ordering via latches/fake clients or fault injection. A sequential test passing does not prove races are avoided.

### Rollback Test Example with Spring

At the integration-test layer, ensure a transaction is actually committed/rolled back by the test setup; avoid putting `@Transactional` on the test method where it inadvertently wraps all operations and prevents `AFTER_COMMIT` callbacks from running in the test:

```text
Given:
  database.price = 100000
  cache.price = 100000
When:
  call service.changePrice(120000)
  force transaction rollback before commit
Then:
  database.price = 100000
  after-commit invalidation was not executed
  cache never exposed an uncommitted value 120000
```

Do not only assert "the cache key still exists": depending on policy, an entry could expire by TTL or be evicted independently; what must be proved is that the system **never exposed an uncommitted value and never triggered invalidation as though the source had changed**.

## 15. Essential Metrics and Alerts

| Metric | What to Observe |
| --- | --- |
| `db_commit_success_total` / `db_rollback_total` | Which changes were confirmed by the source? |
| `cache_invalidation_attempt_total` / `failure_total` | Frequency of post-commit failures, broken down by cache namespace |
| `commit_to_invalidation_lag_ms` | Delay from commit until cache is cleared within measured scope |
| `outbox_pending_count` / `oldest_pending_age` | Which invalidation intents have not yet been processed? |
| `consumer_retry_total` / `dead_letter_count` | Which events have failed to converge? |
| `cache_source_version_mismatch` | Does the cache return a lower version than the authoritative source during sampled reconciliation? |
| `stale_response_rate` | Share of requests actually receiving stale data relative to the contract |
| `cache_hit_ratio`, `cache_miss_ratio` | Does invalidation cause excessive misses? |
| `api_latency_p95/p99`, `source_qps` | Reload cost and user impact |
| `cache_memory_used`, `evictions` | Are TTL/eviction/capacity stable during refills? |

When using **Caffeine L1 + Redis L2**, measure invalidation lag **for each tier**, not just the Redis `DEL` command. Watch for clock skew when comparing timestamps across multiple services. Avoid putting full cache keys, `productId`, or `sessionId` into metric labels, as monitoring cardinality can explode; group by namespace/tenant bucket and use sampled traces.

Even a successful `DEL` command **does not guarantee** that no reader subsequently put a stale entry back; stale/version-mismatch metrics must verify end-to-end outcomes.

## 16. Hands-On Exercise: Updating Price Across Two Cache Tiers

A Product API has three instances, each using Caffeine L1 with a 30-second TTL, and a shared Redis L2 with a 5-minute TTL. The Pricing database is the authoritative source. An administrator updates product 42's price from **100,000 VND** to **120,000 VND**. Another job may update the same product's price; read requests across multiple instances can run concurrently with the update.

**Requirements:**

1. Diagram the write path from the HTTP request to the database transaction, the **commit** point, the outbox event, and L1/L2 invalidation. Explain why clearing Redis alone is insufficient.
2. Write a timeline proving that deleting the cache **before commit** can cause a reader to refill 100,000 VND even though the writer subsequently commits 120,000 VND.
3. Write another timeline for **commit → evict** where a reader read v7 before commit and puts it into the cache after evict. Name two ways to mitigate the race and the limitations of each.
4. If `@Transactional` is paired with `@CacheEvict`, how must advice configuration and callback behavior be verified to assert "after commit"?
5. If the app crashes after database commit and before the Redis `DEL` command, can an in-RAM callback solve it? What does a transactional outbox solve and what does it not solve?
6. If Redis times out after commit and the client retries the update again, why might the outcome cause a business error? Propose an ACK and idempotency design.
7. When Pricing has monotonically increasing versions v7 → v8, propose a rule preventing v7 from entering the cache once the authoritative source requires v8.
8. For Checkout, why is it unsafe to rely solely on the display price hitting Redis/Caffeine?
9. Propose metrics for invalidation lag, stale versions, retries/outbox, hit ratio, source QPS, and API p99.

**Hint:** SQL transactions cover only source updates and outbox records inside the same database transaction. Redis/Caffeine commands can fail separately; a consistency contract and post-commit recovery mechanism are needed. When business logic forbids stale data, Checkout must verify prices against the authoritative source rather than trusting a copy retained by TTL.

## 17. Pre-Production Checklist

- [ ] Identify the authoritative database/source and the exact transaction manager governing writes.
- [ ] Distinguish a successful UPDATE inside a transaction from a **completed COMMIT**.
- [ ] Do not treat Redis/Caffeine as part of a database rollback merely because they share a Spring method.
- [ ] Do not put uncommitted values or evict before commit without an explicit rationale and dedicated controls.
- [ ] Verify `@Transactional`/`@CacheEvict`/`@CachePut` ordering, self-invocation, and rollback rules.
- [ ] Where post-commit deletion is required, use a properly timed callback; understand that in-process callbacks do not survive process crashes.
- [ ] Where invalidation intent must not be lost, use outbox/CDC, retries, and reconciliation.
- [ ] Accurately identify affected keys/namespaces/projections, including tenant and business context.
- [ ] Handle stale-refill races, duplicate/out-of-order events, and lagging replica reads where required by contract.
- [ ] Provide update or invalidation mechanisms for **every tier** of multi-instance caches.
- [ ] Define the ACK boundary, idempotency, and behavior when a client times out after commit.
- [ ] Configure TTL, eviction, admission, and single-flight/refill limits to protect the source after cache misses.
- [ ] Decisions that cannot tolerate stale data still verify at the authoritative source.
- [ ] Test commit, rollback, connection loss, crash, races, and failover; monitor staleness and invalidation lag.

## Conclusion

**A database transaction boundary does not automatically extend to Redis, Caffeine, or an event bus.** A method annotated with `@Transactional` can still update the source and the cache at different times, succeed partially, or fail after commit. For cache-aside, the common pattern is **commit the authoritative source then invalidate copies**, combining post-commit callbacks, outbox/CDC when durability is required, and race/version controls matching business consistency needs. Only by distinguishing transaction boundaries, ACK points, recoverability, and refill costs can caching reduce latency and origin load while keeping correctness, freshness, and capacity within limits.
