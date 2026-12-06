# Holding State in Memory and the Risk of Diverging from Committed State

In the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, a very practical question when designing persistence for Java is: **does the value the application currently holds in RAM truly reflect the result of a transaction that has executed `COMMIT` in the database?** The answer is often **not necessarily**.

An application may modify a Java object without sending SQL yet; it may have sent SQL while the transaction can still roll back; the database may have committed while the cache has not been refreshed; or the cache may hold data loaded from a lagging read replica. If you treat in-memory state as the truth without understanding these boundaries, the system might report “payment succeeded” for a rolled-back transaction, display stale inventory, or make business decisions using an invalid data version.

This lesson focuses on the difference between **in-memory state** and **committed state**, how to manage caches in Java applications, interactions with JDBC/JPA/Spring, along with invalidation strategies, versioning, race-condition handling, and consistency testing. The principles apply broadly to transactional data management systems; specific examples for Spring, Hibernate, or PostgreSQL will be noted explicitly where needed.

## 1. A Business Object Can Exist in Multiple Places

Suppose an order service has an order `O-101` whose committed database status is `PENDING`. During a request, the service wants to transition it to `CONFIRMED`. The same “order” can have multiple representations:

| Storage Location | Example State | Characteristics |
| --- | --- | --- |
| Java variable/object in a request | `order.status = CONFIRMED` | May only be a change in RAM; no SQL executed yet |
| JPA `EntityManager` / persistence context | Managed entity with `status=CONFIRMED` | Change may await dirty checking and `flush` |
| Data page/WAL of an uncommitted DB transaction | SQL ran `UPDATE status='CONFIRMED'` | Other transactions may not see it yet, and the change can still roll back |
| **Committed** data in the database | `PENDING` or `CONFIRMED` depending on completed transaction | Durable/confirmed state per DB guarantees |
| In-JVM cache (local cache) | `PENDING` on instance A, `CONFIRMED` on instance B | Each instance has its own lifecycle and refresh timing |
| Distributed cache like Redis | May hold `PENDING` until expiration or invalidation | Does not participate atomically in standard DB transactions |
| Read replica | May still return `PENDING` after primary committed `CONFIRMED` | Can lag due to replication and read-consistency mechanics |

Having multiple copies is not automatically wrong. The issue is **which copy the application relies on to make decisions**, and what mechanism determines valid freshness for that requirement.

```mermaid
flowchart TD
    A["Java object / Request state"] --> B["Persistence context / JDBC"]
    B --> C["DB Transaction: SQL executed"]
    C --> D["COMMIT succeeded"]
    D --> E["Committed state on primary"]
    E -. "Refresh / invalidate" .-> F["Instance local cache"]
    E -. "Async sync" .-> G["Distributed cache"]
    E -. "Replication" .-> H["Read replica"]
```

Dashed lines represent **separate synchronization processes**; they do not imply that every commit automatically updates all caches or replicas immediately.

### 1.1. What Is the Source of Truth?

In this example, the **primary transactional write database** is the authoritative data source (*source of truth*) for order status. The cache is only a copy serving fast reads. Still, one should not declare “every piece of data in the system has one single source of truth”: a payment provider may be authoritative for charge status; inventory may be coordinated by a warehouse service; a search index is just a projection.

Before placing data in memory, clearly define **which fields are owned by which system** and what must be synchronized after that source changes.

## 2. `flush`, `commit`, and Java Object Mutation Are Three Distinct Events

Especially in JPA/Hibernate, developers easily confuse mutating a managed entity with the database having committed:

```java
@Transactional
public void confirmOrder(long orderId) {
    Order order = entityManager.find(Order.class, orderId);
    order.setStatus(OrderStatus.CONFIRMED); // Change in persistence context.

    // No proof yet that the transaction has committed.
    // The provider may flush as needed or before commit.
}
```

If the method completes normally and the transaction is properly managed, the framework may flush and commit. But between the setter call and commit, `order.getStatus()` within the same persistence context may already return `CONFIRMED` **even though the database has not confirmed that outcome**.

| Milestone | What Does the Java Object See? | What Can Other Transactions See? | Can It Roll Back? |
| --- | --- | --- | --- |
| Right after calling setter | Entity changed in RAM | Usually still see previously committed state | Yes |
| After JPA `flush()` | SQL may have run inside the transaction | Depends on isolation and DB rules; usually do not see uncommitted writes | Yes |
| After `commit()` succeeds | Transaction confirmed by DB per durability configuration | New transactions can read the committed copy per isolation | Cannot roll back completed transaction via old rollback |
| Transaction rolled back | Java object may still retain mutated values | Database does not retain write effects of rolled-back transaction | Already rolled back; object should be discarded or reloaded |

**`flush()` is not `commit()`.** It synchronizes changes from the persistence context to the database **within the current transaction**, usually to satisfy queries, constraints, or commit preparation. The transaction can still fail after `flush`, including constraint violations, deadlocks, serialization failures, or commit-time errors.

### 2.1. Rollback Does Not Rewind Every Java Object Automatically

Example:

```java
Order order = orderRepository.findById(id).orElseThrow();
order.setStatus(OrderStatus.CONFIRMED);
try {
    performDatabaseWorkAndCommit(order);
} catch (RuntimeException ex) {
    // Do not assume order.getStatus() automatically reverted to PENDING.
}
```

If the DB rolls back, restoring state **in RAM** depends on the persistence context scope and how the application manages objects. A Java variable may still hold `CONFIRMED`, even while the DB remains `PENDING`. In Spring/JPA, after an error causes a transaction rollback, do not reuse a failed `EntityManager`/managed entity as a trustworthy source for the next transaction; **open a new unit of work and re-read** when needed.

This is especially dangerous if that object is stored in a **singleton field**, HTTP session, cache, or passed to asynchronous tasks before knowing commit succeeded.

### 2.2. JDBC Also Has In-Memory State Unbound to Rollback

```java
int newBalance = currentBalance - 100;
accountDto.setBalance(newBalance);        // Java object mutated.
// Later UPDATE accounts ... but the transaction fails and rolls back.
```

A DB rollback does not call `accountDto.setBalance(currentBalance)` for you. **Do not publish uncommitted objects** externally or redesign the workflow: construct success results only after commit confirmation; for uncertain states, return a request ID so the state can be queried again.

## 3. Mistakes When Updating Cache Before Commit

A common anti-pattern is **putting a new value into the cache right after modifying an entity, before commit**:

```java
@Transactional
public void confirmOrder(long orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.setStatus(OrderStatus.CONFIRMED);

    cache.put(orderId, "CONFIRMED"); // Dangerous: DB has not committed yet.
    // The DB write can still roll back at the end of the transaction.
}
```

If the DB rolls back, cache readers may still see `CONFIRMED` while committed data is `PENDING`. Even if the commit eventually succeeds, another request could read `CONFIRMED` **before the DB transaction commits**, meaning the cache exposes unconfirmed state.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant Cache as Cache
    participant B as Request B
    A->>DB: BEGIN, UPDATE status=CONFIRMED
    A->>Cache: PUT CONFIRMED (before commit)
    B->>Cache: GET order
    Cache-->>B: CONFIRMED
    A->>DB: ROLLBACK
    Note over DB,Cache: DB=PENDING, cache=CONFIRMED
```

**Default rule:** when a cache holds copies of committed data, **do not publish uncommitted changes to other readers**. In particular, do not place cache operations inside a `@Transactional` method in a way that misleads readers into thinking Redis/Caffeine automatically joins the DB transaction.

### 3.1. A Cache in One JVM's RAM Can Still Be Wrong

A singleton service holding `Map<Long, OrderDto>` can be accessed and mutated by multiple threads while DB transactions are still in flight. Using `ConcurrentHashMap` makes the map safe for basic concurrent operations, **not consistent with the DB**. Thread-safe data structures are a separate requirement from cache correctness across transaction boundaries.

If the cache stores mutable objects, one thread can mutate the cached object directly **without calling `put`**, “leaking” values to other readers. Consider caching immutable DTOs, defensive copies, or versioned snapshots.

## 4. Is Updating the Cache After Commit Enough?

Waiting for commit before updating/invalidating the cache is an **important improvement**, but it does not solve the whole problem:

```text
Transaction A: UPDATE orders; COMMIT succeeded
--- Application crashes / network drops here ---
Cache invalidate(orderId) never ran
```

Now the database is at `CONFIRMED`, while the cache still has `PENDING`. Spring's `afterCommit` callback reduces the risk of publishing values **before** commit, yet does not guarantee the callback will run if the process stops in the gap right after commit. A cache entry with a TTL may expire later, but during the wait it remains stale.

Additionally, the reverse failure exists: the application invalidates the cache after commit, yet another concurrent read request **writes the old value back**. This pattern is analyzed in the cache-aside section.

### 4.1. Three Requirements to Separate

| Question | Guarantee Needed | Possible Mechanisms |
| --- | --- | --- |
| Prevent others from seeing uncommitted values? | **Do not publish before commit** | Read DB directly inside transaction; delay publication |
| Ensure cache is fixed/deleted after commit? | **Delivery of sync signal** | Best-effort after-commit; outbox + consumer/repair when durability is required |
| Prevent older entries from overwriting newer ones in cache? | **Correct ordering/versioning** | Version check, CAS, conditional update, monotonic sequence |

These three questions are related but **not equivalent**. Calling cache clear after commit alone may still fall short in multi-instance systems with fill/invalidation races.

## 5. Cache-Aside: Race Condition Between Cache Fill and Invalidation

**Cache-aside** (also called lazy loading) is a pattern where the application reads the cache first; on a miss, it reads the database and stores the result in the cache:

```text
GET order:
  cache GET key
  if hit: return value
  if miss:
      SELECT order from database
      cache PUT key, fetched data
      return data

UPDATE order:
  COMMIT update in database
  cache INVALIDATE key
```

For read-heavy, write-light workloads, this pattern is simple and often effective. However, it has a subtle race condition, **even when invalidation runs only after commit**.

### 5.1. Stale Value Written Back After Invalidation

Suppose the DB is at version `v10`, and the cache is initially empty:

| Time | Reader A | Writer B | Database | Cache |
| --- | --- | --- | --- | --- |
| T1 | Cache miss | — | `v10` | Empty |
| T2 | `SELECT` and gets `v10` | — | `v10` | Empty |
| T3 | — | Updates to `v11`, `COMMIT` | `v11` | Empty |
| T4 | — | Invalidate key | `v11` | Empty |
| T5 | Reader A `PUT v10` from already-read data | — | `v11` | **`v10`** |
| T6 | Reader C cache hit | — | `v11` | **`v10`** |

Nobody “put into cache before commit,” yet the older copy wins because the earlier read request **placed its data into the cache later than** the invalidation event.

```mermaid
sequenceDiagram
    participant A as Reader A
    participant Cache as Cache
    participant DB as DB Primary
    participant B as Writer B
    A->>Cache: GET order → miss
    A->>DB: SELECT order → v10
    B->>DB: UPDATE order to v11, COMMIT
    B->>Cache: INVALIDATE order
    A->>Cache: PUT order=v10
    Note over Cache: Cache stale after v11 committed
```

In deployments with multiple processes or a distributed cache, a single JVM's `synchronized` lock **cannot protect** interleavings across two instances. Approaches like per-key coordination, compare-and-set, generation/tombstone, or versioned caches must be designed for the actual concurrency scope.

### 5.2. Invalidating **Before** Commit Has Another Race

```text
Writer A: DELETE cache key
Reader B: cache miss, SELECT DB → sees v10 because v11 is not committed
Reader B: PUT v10 into cache
Writer A: COMMIT v11
```

The cache can retain `v10` longer because Writer A **does not invalidate again** after commit. That is why pre-commit invalidation is typically insufficient to ensure the cache reflects confirmed state; conversely, post-commit invalidation still requires addressing the fill race in Section 5.1.

### 5.3. Risk-Reduction Strategies

No single trick fits every system; the following directions suit different conditions:

| Option | Idea | Trade-off / Condition |
| --- | --- | --- |
| **Short TTL + accept staleness** | Stale data expires within a bounded window | Does not guarantee fresh reads right after commit; TTL may count from old fill |
| **Versioned cache key** | `order:101:v11` differs from `order:101:v10` | Readers must obtain a **trustworthy version**; version pointer mechanism also needs syncing |
| **Version-based CAS** | Allow cache write only if incoming version is newer than current | Does not stop stale writes when key was just deleted and has no version; needs generation/tombstone |
| **Barrier/tombstone on invalidate** | Keep a “minimum version” preventing old fills from publishing | Requires atomic comparison in cache and barrier retention |
| **Per-key coordination** | Cache fill and invalidation coordinate within the same lock domain | Hard to scale across instances; lock timeouts/failures must be safe |
| **Do not cache write decisions** | Check and execute conditional writes directly at DB | Increases DB hits but keeps business invariants correct |

**Important note:** version comparison is only safe if the version is **monotonic for the same entity** and updated in the same transaction as the data. Relying on client timestamps to infer “which is newer” can fail due to clock skew or concurrency.

## 6. Using Cache Properly with Committed Data Sources

Common strategies offer different levels of guarantee:

### 6.1. Cache-Aside

The application reads cache, reads DB on miss and populates; on write, commits DB then invalidates. This is a good choice when eventual consistency over a window is acceptable and stale fills are addressed if needed.

A simple read pattern, **not yet protected against all races in Section 5**, is:

```java
public OrderView getOrder(long orderId) {
    String key = "order:" + orderId;
    OrderView cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    OrderView fresh = orderReader.loadCommitted(orderId);
    cache.put(key, fresh);
    return fresh;
}
```

This pattern is only a basis for analysis. `cache` and `orderReader` are hypothetical abstractions. `loadCommitted(...)` must use an appropriate database read context, not accidentally a persistence context holding stale data or a lagging read replica. Even when read from DB at T2, it can still be written into cache after a newer commit at T3.

### 6.2. Write-Through

Every write passes through a cache layer that updates both DB and cache. This can keep both closer together when **all write paths** go through that layer, yet the two systems still have independent commits/ACKs. If DB commits and cache update fails, states diverge; if cache updates before DB commit, there is a risk of exposing uncommitted values.

**Write-through is not a distributed transaction by default.** For strong guarantees, you must define operation ordering, failure detection, retries, and state reconciliation.

### 6.3. Write-Behind / Write-Back

The application updates a cache or queue first, then writes to the DB **later**. This is a significant architectural change: the cache/queue becomes the holder of **write intent not yet committed to the DB**.

```text
Client → WRITE cache/queue → return success
                               |
                               v
                         Worker → WRITE DB
```

If it only writes to **RAM** and returns success, a process crash can lose data before it reaches the DB. For durable commitments, you need a **durable log/queue**, replay mechanisms, ordering, idempotency, backpressure, and error states; never advertise “saved to DB successfully” when changes have only entered a volatile buffer.

### 6.4. Read-Through

The cache or caching library invokes a loader automatically on miss. This reduces caller code but **does not eliminate races with DB updates**. You must know whether the loader accesses primary or replica, whether any transaction is open, how async refresh works, and whether read results can arrive after invalidation.

### 6.5. Preliminary Selection Table

| Need | Preferred Direction | What Must Be Proven |
| --- | --- | --- |
| Slowly changing public catalog | Cache-aside + TTL/invalidation | How long staleness is acceptable |
| Inventory/balance before a write | Conditional SQL/transaction at DB | No decisions made solely from cached stock or balance |
| Read-heavy user profile | Cache-aside + version or invalidation | PII/tenant separation and responsiveness when data changes |
| Order status needing immediate freshness | Primary read or appropriate read-consistency mechanism | Read-your-writes and SLA |
| Millions of changes needing streaming | Outbox/CDC + projection/cache consumer | Lag, ordering, idempotency, and repair |
| Offline-first systems | Event log/two-way sync and conflict resolution | Conflict policy and “not yet server-confirmed” data handling |

**Principle:** choose a caching model from **business consistency requirements**, not simply from a desire to cut query counts.

## 7. Interaction with Spring `@Transactional` and Spring Cache

In a Spring application, `@Transactional` coordinates database transactions via a transaction manager; annotations like `@Cacheable`, `@CachePut`, and `@CacheEvict` control a **different abstraction**. Do not infer that placing two annotations on the same method automatically creates an **atomic commit between DB and cache**.

### 7.1. Why `@CacheEvict` Might Not Run After DB Commit?

```java
@Transactional
@CacheEvict(cacheNames = "orders", key = "#orderId")
public void confirmOrder(long orderId) {
    orderRepository.confirm(orderId);
}
```

By default, `@CacheEvict` typically executes after the method returns normally (unless `beforeInvocation=true` is configured), yet **“after invocation” is not necessarily “after database commit.”** Timing depends on how transaction and cache interceptors nest, advice ordering, and the `CacheManager` type in use.

A consequence can be that the cache key is deleted **while the transaction has not yet committed**. Another request sees a cache miss, reads the old state from DB, and populates the cache with the old copy. Afterward the transaction commits with no further invalidation, leaving a stale cache.

Spring has components supporting **transaction-aware cache operations** that can defer certain put/evict/clear operations to the appropriate transaction phase; verify the exact configuration and behavior of the cache implementation. Do not treat this feature as a distributed commit between DB and Redis, or a guarantee against crash windows and stale fills.

### 7.2. Post-Commit Listener for Best-Effort Invalidation

A way to express intent clearly is publishing an internal event inside the transaction, then handling invalidation once commit succeeds:

```java
public record OrderChanged(long orderId) {}

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirmOrder(long orderId) {
        int changed = orders.confirmIfPending(orderId);
        if (changed != 1) {
            throw new IllegalStateException("Order is not pending");
        }
        events.publishEvent(new OrderChanged(orderId));
    }
}

@Component
public class OrderCacheInvalidator {
    private final Cache orderCache;

    public OrderCacheInvalidator(Cache orderCache) {
        this.orderCache = orderCache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterOrderCommit(OrderChanged event) {
        orderCache.evict(event.orderId());
    }
}
```

This is an **illustrative example of best-effort invalidation**. `confirmIfPending` is an application-defined repository method; `Cache` is configured to hold entries with matching keys. When the transaction rolls back, the `AFTER_COMMIT` listener does not fire per phase contract. However, if the process crashes after DB commit, **the internal event and invalidation call can be lost**.

In Spring, transaction-bound event listeners normally do not execute if no transaction is active, unless `fallbackExecution` is enabled; if enabled, understand the behavior when no commit boundary exists to defer to. In reactive transactions, context propagation differs from thread-bound imperative transactions; compatible APIs/configurations must be used.

### 7.3. When Invalidation Must Be Reliably Delivered

If stale cache causes high harm or multiple instances must be notified even across restarts, record the **invalidation intent** in the same DB transaction as the data update:

```text
BEGIN
    UPDATE orders SET status='CONFIRMED', version=version+1
    WHERE id=:order_id AND status='PENDING'
    → verify exactly 1 row

    INSERT INTO outbox_events(event_id, aggregate_id, event_type, version)
    VALUES (:event_id, :order_id, 'OrderChanged', :new_version)
COMMIT

Worker reads outbox → publishes event → cache consumer invalidates entry
```

Here, the outbox and the `orders` table **must be written in the same transaction**; `:name` placeholders in SQL are purely illustrative notation, not raw SQL syntax supported by every driver. The worker needs bounded retries and the consumer must be idempotent because events can be delivered **more than once**.

Outbox improves **durability of synchronization intent**, but does not update the cache and DB simultaneously. Between commit and consumer processing, stale reads can still occur. If immediate consistent reads are required, choose primary reads or a path with stronger guarantees rather than merely adding an outbox.

### 7.4. Do Not Use `afterCommit` to Create an “Invisible” Transaction

In imperative Spring, post-commit callbacks can run while some transaction resources **are still bound to the thread before cleanup**. If a callback calls a repository to **write to the database** expecting another commit, the result may not behave as desired. When DB writes are needed at this stage, explicitly start a new managed transaction (such as `REQUIRES_NEW` via proxy or an appropriate `TransactionTemplate`) while still accepting the crash window between the two transactions. The durable solution for changes that must coexist with business state is usually **writing in the main transaction**.

Additionally, an exception in a post-commit callback **cannot undo an already completed DB commit**. If the API reports an error because post-commit invalidation failed, the client may think the request failed even though the DB wrote it. Responses/idempotency must be designed around **DB outcome**, not solely cache-operation success.

## 8. JPA Persistence Context Is Not an Application-Wide Shared Cache

Hibernate/JPA has different data-retention layers that must be distinguished to avoid reading wrong state:

### 8.1. First-Level Cache / Persistence Context

Each `EntityManager` / Hibernate `Session` has a **persistence context** managing loaded entities. Within the same context, `find(Order.class, id)` may return **the same managed object** instead of re-querying the DB. That preserves identity within a unit of work, but does not guarantee the object always reflects **the latest commit from another transaction**.

```java
@Transactional
public void example(long orderId) {
    Order first = entityManager.find(Order.class, orderId);

    // Another transaction may commit new state here.
    Order second = entityManager.find(Order.class, orderId);

    // Within the same persistence context, first and second can be
    // the same managed entity, not refreshed from the database.
}
```

There is no “auto-refresh whenever anyone commits” mechanism for all JPA entities. `entityManager.refresh(entity)` can force the provider to re-read under current rules, yet it remains subject to transaction isolation; in a transaction with a fixed snapshot, re-reading may still not see newer commits. `clear()` detaches entities from the context; understand its impact on unflushed changes and entity lifecycles. Do not use `refresh`/`clear` indiscriminately as a cure-all for race conditions.

### 8.2. After Rollback, Do Not Reuse Entities as Committed Snapshots

A JPA entity may have been mutated before a transaction rolls back. After rollback, the entity's in-memory state may not match the DB; the persistence context may also be unfit for reuse after certain errors. Creating a new transaction/context and reloading data is the straightforward way to avoid basing subsequent operations on uncommitted state.

### 8.3. Second-Level Cache / Query Cache

Depending on provider and configuration, an ORM can use a second-level cache for entity/collection data, and another cache for query results. Unlike the first-level cache tied to one `EntityManager`, the second-level cache can be shared more broadly.

Key caveats:

- Do not infer from “using JPA” that second-level cache is enabled or guarantees strong consistency.
- Concurrency strategy settings (`READ_ONLY`, `READ_WRITE`, etc., depending on provider) have different requirements and behaviors.
- **Bulk JPQL/SQL updates**, direct JDBC, migration scripts, and other systems writing the same tables may bypass ORM cache mechanisms; verify provider detection/eviction capabilities.
- Query cache depends on parameters and involved tables; avoid assuming that modifying one entity automatically refreshes all cached query results accurately.
- A managed entity can still hold a loaded copy even if the second-level cache was just invalidated; the two cache layers are not one.

### 8.4. `@Version` in JPA Protects Write Conflicts, Not Fresh Reads

```java
@Entity
public class Order {
    @Id
    private Long id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;
}
```

`@Version` detects conflicts when transactions use an older version to update **the same entity**, provided write paths honor versioning. Yet users can still **read a stale cache copy** without writing anything; optimistic locking does not immediately update every cache entry on DB commit. If using version as a cache consistency signal, carry the version through read models, invalidations, and corresponding comparison rules.

## 9. Versioned Cache and the “Never Go Backwards” Rule

One way to increase correctness is tagging each data version with a **version updated by the database in the same transaction as the business record**:

```sql
-- PostgreSQL, illustrating on an existing row.
UPDATE orders
   SET status = 'CONFIRMED',
       version = version + 1
 WHERE id = :order_id
   AND status = 'PENDING'
RETURNING id, status, version;
```

In real JDBC SQL, use `?` parameters or named-parameter tooling rather than string concatenation. The statement must execute inside the transaction enclosing the business rule; the `RETURNING` result **is only the intended new version**, not yet a committed change while the transaction remains open.

After commit, the cache can store an immutable envelope:

```java
public record OrderSnapshot(
    long id,
    String status,
    long version
) {}
```

The goal of the **monotonic version** rule is: for the same order, the cache must not replace an already accepted `v11` value with a `v10` that arrives late from a slow query, stale event, or network reordering.

### 9.1. Compare-and-Set Must Be Atomic at the Cache Store

Pseudo-code:

```text
cachePutIfNewer(orderKey, incoming):
    atomic:
        current = GET orderKey
        if current == null or incoming.version >= current.version:
            SET orderKey incoming
            return true
        return false
```

The word **`atomic`** is a critical requirement; if `GET` and `SET` run separately, two threads can still race:

```text
Thread A GET v9
Thread B GET v9
Thread B SET v11
Thread A SET v10  → cache regresses in version
```

For distributed caches like Redis, use an appropriate atomic compare-and-write mechanism (e.g., properly implemented conditional script/transaction), never assuming two consecutive network commands are atomic. For local caches, use the corresponding implementation's atomic per-key update primitive.

### 9.2. Why CAS on the Entry Alone Is Insufficient with Invalidation?

Returning to the race in Section 5.1: the writer **deleted** the key after committing `v11`, then an older reader wants to fill `v10`. Because no current entry exists, a `putIfNewer` comparing only against **the currently stored value** still lets `v10` back in.

To guard against this, you can store a **minimum version threshold** or *tombstone*:

```text
After committing order v11:
  cache atomic setMinimumAcceptedVersion(orderKey, 11)
  cache rejects publishing any snapshot with version < 11

Reader A holding v10:
  cachePutIfNewer(orderKey, v10) → rejected

Another reader loading v11 from primary:
  cachePutIfNewer(orderKey, v11) → accepted
```

The version threshold must be updated through a defined sync mechanism; if the **version-bump event is lost**, the cache can still stay stale. Tombstones must also live long enough relative to in-flight stale reads; expiring tombstones too early reopens the race. This is an advanced design with memory and operational overhead.

### 9.3. Do Not Use Arbitrary Timestamps as Absolute Versions

`updated_at` across multiple nodes can suffer from clock skew, limited precision, or multiple commits sharing a timestamp. If reliable comparison between changes of **the same aggregate** is needed, an incrementing version/sequence in the DB transaction is easier to reason about.

Even with incrementing versions, define the scope: `order.version=11` cannot be compared directly with `customer.version=8` to infer which object is “newer.” In event-driven systems, distinguish **per-aggregate ordering** from **global ordering**, and consumers must handle late or duplicate events.

## 10. Reading from a Replica Can Differ from Committed Primary

Not every read “from the database” hits the latest authoritative source. Many systems write to **primary** and offload reads to **read replicas**. Replication can be asynchronous:

```text
T1: Client UPDATE order on primary
T2: Primary COMMIT succeeds, returns HTTP 200
T3: Client sends GET order to read replica
T4: Replica has not replayed the new change yet → returns PENDING
T5: Replica catches up → returns CONFIRMED
```

If the `GET` at T3 hits a lagging replica and then populates the cache, **the stale copy can remain cached past T5**. Thus you must control **the cache fill source**, not just invalidation.

### 10.1. Read-Your-Writes

**Read-your-writes** is the expectation that after a client receives confirmation of a successful write, subsequent reads by **that same client** do not see a copy older than the confirmed operation within the defined guarantee scope.

Common implementation approaches:

- Route sensitive reads immediately after a write to **primary** for a time window or until a version level is guaranteed.
- Return a **version/commit token** to the client; if reading via a replica, wait/verify that the replica has caught up to that point using DB capabilities.
- For data driving money/inventory decisions, perform **reads and writes in a transaction on the authoritative source**, never deciding from cache/replica.
- Permit eventual consistency for reporting screens, catalogs, or data not requiring immediate reflection; disclose experience limits.

Do not assume “same HTTP session” automatically gives read-your-writes if a load balancer routes the next request to another instance or a service uses a replica. Guarantees from primary, synchronous replicas, and snapshot isolation must also be interpreted per specific DB.

### 10.2. Distinguish Stale Read from Lost Update

A **stale read** is receiving old data. A **lost update** occurs when a write based on old data overwrites the effect of another write. Stale reads do not always cause lost updates, but can do so if code computes a new value from an old number:

```java
int cachedStock = stockCache.get(productId); // Could be 5, while DB is 3.
stockRepository.writeAbsolute(productId, cachedStock - 2);
```

Writing the absolute number `3` derived from cached `5` can accidentally erase other transactions' effects. To protect inventory:

```sql
UPDATE products
   SET available = available - :quantity
 WHERE id = :product_id
   AND available >= :quantity;
```

Check affected rows and execute inside a transaction with related business steps. **The cache can suggest to the UI “5 items left,” but the database must decide whether the order is accepted.**

### 10.3. Negative Caching Can Also Be Stale

A cache storing “not found” results (negative cache) can reduce queries for non-existent IDs. However, if service A caches “product 101 missing” and then service B creates product 101 and commits, subsequent readers may still see “missing” until the negative entry expires or is invalidated.

Consider this during registration, login, authorization, identifier creation, and “just created but not yet found” screens. If caching non-existence can disclose identities or affect access rights, the policy must be stricter than for ordinary catalog data.

## 11. Never Use Cache to Decide Critical Invariants

Decisions like “can funds be deducted?”, “is stock sufficient?”, or “can a code be created only once?” must be controlled at the **authoritative source** via constraints, conditional updates, locking, or appropriate transactions.

| Situation | What Cache Can Be Used For | What to Rely On When Accepting Changes |
| --- | --- | --- |
| Displaying remaining item count | Indicator allowed to lag per SLA | DB `UPDATE ... WHERE available >= quantity` + row-count check |
| Displaying balance on dashboard | Fast-read metrics with disclosed lag | DB transaction and balance/ledger rules |
| Deciding whether username can be created | Early hint “looks taken” | `UNIQUE` constraint at DB |
| Authorization to read sensitive profiles | Read optimization under tightly controlled version/TTL | Authoritative permission source, fail-closed when uncertain |
| Order status transition `PENDING → PAID` | Display status | Conditional `UPDATE` / version and committed write outcome |
| External provider payment | Displaying synced status | Payment intent status verified with provider and idempotent business logic |

For instance, checking stock via cache and then running an unconditional `UPDATE` can oversell. Even if the cache reflected the DB at some instant, data can still change **between read and write**. This is a *check-then-act* bug; **no short TTL turns those two steps atomic**.

For authorization and revocation, accepting 30 seconds of staleness can be a serious security decision. If revocations must take effect immediately, do not rely solely on TTL; you need a reliable check path, policy versions, or assured invalidation, and fail-closed handling when state is unknown.

## 12. Failures and Cache State: Do Not Infer from One Error Response

In most architectures, the cache is a resource outside the database transaction. Thus **success/failure of a cache operation** does not determine the DB outcome and vice versa:

| Failure Point | DB After Failure | What Could Cache Be? | Appropriate Response |
| --- | --- | --- | --- |
| Write new value to cache before DB commit, then DB rolls back | Still old data | Holds **invalid** new data | Do not publish uncommitted values; rollback does not restore cache |
| DB commits, process dies before invalidate | New data committed | Still holds old copy | TTL/repair; outbox if invalidations cannot be lost |
| Invalidate finishes, old reader puts again | DB has new copy | Old copy restored | Version barrier/CAS or accept staleness per SLA |
| Cache server times out on `PUT` | DB may have committed | Cache may or may not be updated; ACK unknown | Do not conclude DB rolled back; cache ops must be idempotent |
| Invalidation sent via broker but ACK lost | DB committed | Consumer may or may not have processed | Retry with same event ID, idempotent and version-aware handler |
| DB `commit()` gets network error | **Unknown to caller** whether committed | Cache may still hold old copy | Look up via durable request ID before inferring result and invalidating |
| Read replica lagging | Primary has new copy | May cache stale copy from replica | Verify source/version; read primary when read-your-writes is required |
| Total cache loss | DB unchanged | Many misses, cold cache | Bounded fallback and anti-stampede; control DB load |

If `cache.evict()` throws an exception **after DB commit**, the application must not simply return `"DB update failed"` as if the transaction rolled back. The client might retry the write, causing duplicate changes. The API must distinguish committed results, ambiguous commit states, and failures in the **read-optimization layer**.

### 12.1. Ambiguous Commit Outcome

```text
Service sends COMMIT to DB
DB commits successfully and sends ACK
Network drops before service receives ACK
Service receives SQLException / timeout
```

The service cannot conclude the database **did not** persist the change. Updating the cache assuming failure can also be wrong. For commands with significant business effects, require a stable **business request ID** and state record inside the transaction so the outcome can be queried from the right source before retrying. Redis/cache is not authoritative proof that a payment or order committed.

When handling transaction retries due to deadlock/serialization failure, the new attempt must **re-read state**; do not reuse in-memory objects computed from the aborted transaction. Furthermore, external side effects occurring before commit (sending email, emitting events) need dedicated mechanisms like transactional outbox and must not be assumed to roll back with the DB.

## 13. Multiple Cache Layers and Multiple Instances Magnify the Problem

A system may look like:

```text
HTTP Client
    |
Service instances A / B / C
    |  each instance has local cache (L1)
    v
Redis / Memcached (L2)
    |
Database primary and read replicas
```

When A updates an order, deleting the Redis entry does not delete local copies on B or C. Even with broadcast invalidation, an instance temporarily disconnected or restarting mid-way can miss the message. If B keeps entries in L1 with a very long TTL, invalidation guarantees at L2 will not deliver the freshness users expect.

### 13.1. Ways to Control L1/L2

- Bound TTLs at each layer and define the **staleness budget** when an invalidation notification is missed.
- Combine with versioned events; all instances process idempotently and forbid older copies from overwriting newer ones.
- On instance startup/reconnect, provide a way to **refresh snapshots or drop local cache** if event completeness cannot be assured.
- For sensitive data needing immediacy, consider **disabling L1**, or require verifying version/permission at the authoritative source.
- Monitor consumer lag, cache entry age, invalidation errors, and reconciliation mismatch counts.

TTL at one layer does not ensure an end-to-end staleness bound if another layer still serves stale copies, or if loaders repeatedly reload from a lagging replica. Staleness policy must account for the **actual path of a request**.

### 13.2. Cache Stampede and Single-Flight

When a “hot” key expires, hundreds of requests can miss simultaneously and query the DB together. This is *cache stampede*. Ways to mitigate:

1. **Single-flight / per-key load coordination** within an instance so only one load runs while other requests await the result.
2. Add sensible jitter to TTLs to avoid simultaneous expiration of many keys.
3. Bound concurrent DB queries using pools, bulkheads, and deadlines.
4. If business rules allow, use stale-while-revalidate with explicit lag bounds.
5. With distributed caches, use appropriate coordination to avoid many instances loading the same key, without introducing global locks risking deadlock.

**Single-flight primarily addresses load**, not automatically guaranteeing a snapshot newer than a committed write. A single loader can run once yet still read stale data and cache it. Combine with versioning/proper read routing if stronger consistency is needed.

### 13.3. Cache Keys Must Carry Enough Context

Do not use just `customer:42` if the same ID can appear across tenants, environments, or data versions. Cache keys may need `tenantId`, object type, schema/format version, visibility scope, or locale depending on data and product policy.

Do not embed tokens, passwords, or sensitive personal data directly into key names if keys are logged/observed. Define retention-based deletion and permission-revocation capabilities. **Consistency and security are directly linked**: sluggish permission cache updates can leak data across users or tenants, not just display an outdated UI.

## 14. Measuring Consistency, Not Only Cache Hit Rate

A cache with a **99% hit rate** where 1% of critical data is wrong can cause more harm than a cache with an 80% hit rate meeting business consistency SLAs.

| Metric Group | What to Observe | Meaning |
| --- | --- | --- |
| Read performance | Hit/miss, cache latency p95/p99, load time | Is caching reducing query cost? |
| Sync delay | Time from DB commit until cache is fixed/invalidated | How long can users see stale data? |
| Freshness | Snapshot age, cached version vs. DB on sample | Is cache regressing in version or staying stale too long? |
| Sync-path errors | Invalidation failures/retries, consumer lag, outbox pending age | Are sync events stuck after commit? |
| Contention | Stale fills rejected, CAS conflicts, duplicate events | Are race protections working and at what cost? |
| Availability | Cache outage, fallback-to-DB rate, pool wait | When cache fails, does the system overload the DB? |
| Business safety | Conflicts caused by staleness, DB re-validation rate | Are write decisions still grounded in the right source? |

### 14.1. Verifying Freshness via Sampling

You can sample a small fraction of cache hits, read the version from the authoritative source via a controlled path, and compare:

```text
cache version = 38
primary DB version = 40
→ detected stale by 2 versions
```

Do not verify every request against primary if that negates caching benefits or adds unwanted load. Sampling results must distinguish an **SLA-permitted stale read** from a **consistency violation**. Telemetry data should minimize PII; use operation/data-type labels instead of high-cardinality user IDs.

### 14.2. Have a Repair Plan

With event-driven invalidation, the system should have periodic reconciliation or rebuild mechanisms when divergence is detected, for example:

- Scan overdue unprocessed outbox events and retry with backoff.
- Check projection/cache versions older than the database via sampling.
- When changing data formats, include schema version in keys or clear corresponding caches.
- Provide controlled operational actions to invalidate by scope (tenant/aggregate), avoiding unnecessary system-wide flushes.
- After a major cache outage, warm up at a rate-limited pace to avoid overloading the DB.

When a business invariant must always hold, **post-incident repair does not replace source-side checks at write time**. Repair restores auxiliary/read layers; you cannot oversell stock hoping the cache will be fixed later.

## 15. Testing Concurrency and Commit-Boundary Failures

A unit test simply calling `cache.put`, `cache.get`, and `database.update` sequentially usually **fails to reproduce** the bugs analyzed above. Tests must control execution schedules, use real transactions, simulate multiple instances, or simulate cache networking and restarts.

### 15.1. Scenario Matrix

| Test Case | How to Induce Fault Deliberately | Invariant to Assert |
| --- | --- | --- |
| **Rollback after entity mutation** | Mutate managed entity and force transaction rollback after `flush` | DB retains old value; do not cache/return as committed |
| **Cache put before commit** | Have Reader read cache right after Writer puts but before commit; then roll back | Reader must not see uncommitted values if contract requires committed data |
| **Invalidate before commit** | Writer deletes key, Reader cache miss reads old value, then Writer commits | Do not claim cache is consistent merely from early invalidation |
| **Stale fill after invalidate** | Reader reads DB v10 then pauses before `PUT`; Writer commits v11 and invalidates; Reader calls `PUT` v10 | Version/barrier design must reject old value or accept staleness per SLA |
| **App crash after commit** | Kill process after DB commit before invalidate callback | If durability required, outbox still holds event for reprocessing |
| **Redelivered/out-of-order messages** | Deliver event v12 before v11, redeliver v11 again | Cache must not regress from v12 to v11 |
| **Read replica lag** | Primary commits v5 while replica stays at v4; loader reads replica | Read-your-writes path must not fill v4 when at least v5 is required |
| **JPA first-level cache** | `find` entity, another transaction commits, `find` again in same context | Test confirms identity-map behavior; do not assume auto-refresh |
| **Two instances with local cache** | Instance A commits and invalidates Redis, B keeps local L1 | TTL/event/version/repair behaves per consistency contract |
| **Cache outage / timeout** | Redis unavailable right after DB commit | Do not treat DB as rolled back; bound fallback and DB load |
| **Unknown commit** | Drop connection while client awaits `COMMIT` result | Do not re-execute side-effecting logic without checking request ID |

### 15.2. Reproducing the Cache-Aside Race in a Controlled Way

A straightforward test can use two `CountDownLatch` instances or a *fault-injection hook*. Pseudo-code:

```text
Initialize primary DB order v10 and empty cache.

Reader A:
    cache miss
    snapshot = SELECT from primary  → v10
    signal(readerHasLoaded)
    wait(allowReaderToFill)
    cache put(snapshot)

Writer B:
    wait(readerHasLoaded)
    BEGIN; UPDATE order to v11; COMMIT
    invalidate(orderKey)
    signal(allowReaderToFill)

ASSERT:
    With plain cache-aside, cache may hold v10.
    With version-barrier design, put(v10) must be rejected.
```

The crux of the test is **pausing Reader after reading yet before writing to cache**. Simply starting two threads “at the same time” does not guarantee the OS will schedule them to reproduce the race.

When testing Spring/JPA, note that `@Transactional` on a test method can wrap an outer transaction and **automatically roll back** at the end of the test. To test `AFTER_COMMIT` listeners, a transaction must **actually commit**, not merely call `flush`.

### 15.3. Test Against Appropriate Database/Drivers

H2 or mock repositories may not replicate the exact isolation, locking, SQLSTATE, and read-replica lag of deployed PostgreSQL/MySQL. Tests verifying transaction correctness should use production-like integration environments, apply timeouts on latches and connections, and clean up resources in `finally`.

Never deliberately crash a database serving live users. Recovery/invalidation tests require isolated environments with synthetic data and prepared recovery procedures.

### 15.4. Safe Response When Cache Fails

A fallback strategy should define:

- If cache reads fail, **can the service read primary**? Does the DB pool have headroom for the query surge?
- If the DB also fails, is returning bounded stale data acceptable or must it **fail closed**?
- If cache writes fail after DB commit, does the service have an idempotency key and a way to **distinguish cache errors from DB errors** in responses?
- If invalidation backlogs grow, should critical endpoints shift to authoritative reads?
- When cache recovers, is it warmed incrementally at a controlled pace rather than causing a cache stampede?

**Do not choose stale fallback simply because it is fast.** For a catalog screen, brief staleness can be acceptable; for authorization or financial approvals, stale fallback can violate business/security requirements.

## 16. Review Checklist for a Cache Change

Before adding a cache annotation or a `redis.set(...)` line, ask:

1. **What is the source of truth?** Primary DB, payment provider, or another system? Is cache a snapshot or a write-intent buffer?
2. **At what phase is data read?** Newly mutated Java object, unflushed JPA, uncommitted SQL, committed primary, or lagging replica?
3. **Who can publish new data?** Can another request see a cache put before commit/rollback?
4. **When commit succeeds, how does the cache update?** Best-effort `AFTER_COMMIT`, outbox, CDC, or TTL?
5. **What if the process crashes after commit?** Is the event/invalidation durably recorded for retry, or is staleness tolerated until TTL expires?
6. **What if a reader reads earlier and puts after invalidation?** Is there version/CAS/tombstone protection or a verified staleness bound?
7. **What about multiple instances and cache tiers?** Does one invalidation reach every active L1/L2? When an event is missed, how does an instance recover?
8. **What if a read replica lags?** Do flows needing read-your-writes switch to an appropriate source?
9. **What if a critical write decision must be made?** Are constraints, conditional SQL, transactions, or locking enforced at the authoritative source?
10. **What if the commit outcome is unknown?** Is there a request ID and state reconciliation before retry?
11. **Are TTL and versions well-defined?** Have clock skew, negative caching, schema evolution, tenant keys, and cleanup been addressed?
12. **Can it be observed and repaired?** Are lag/age metrics, sampled staleness checks, retries, alerts, and failure-window tests in place?

### 16.1. An End-to-End Example

Consider endpoints `POST /orders/{id}/confirm` and `GET /orders/{id}`:

```text
POST confirm:
    validate request
    BEGIN DB transaction
        conditional UPDATE order PENDING → CONFIRMED; version v10 → v11
        INSERT outbox OrderChanged(orderId, version=v11)
    COMMIT
    return result from confirmed transaction
    (if commit outcome unclear: verify via business request ID)

Outbox consumer:
    read committed event
    invalidate/advance minimum accepted cache version for orderId
    retry safely when cache unavailable

GET order:
    if at least version v11 is required:
        do not return v10 entry
        read primary or wait for read source to reach v11 per DB mechanism
    if eventual consistency suffices:
        use cache-aside with TTL/version and disclosed staleness policy
```

This is a **reference design**, not a one-size-fits-all atomic cache-DB algorithm. `GET` needs to know the minimum version criterion and appropriate refresh path; outbox still has lag; version barriers need atomic operations and recovery. The key point is that **each boundary is specified as an explicit contract**, rather than relying on the assumption “the cache will sync itself.”

## 17. Self-Check Questions

**Question 1.** A service called `entity.setStatus(CONFIRMED)`, and `entity.getStatus()` returns `CONFIRMED`. Can we conclude the database committed?

**Hint:** No. That may only be the entity state in RAM/persistence context; even `flush()` is not commit.

**Question 2.** When a transaction rolls back, do mutated Java objects and a cache that already executed `PUT` automatically revert to their old values?

**Hint:** Do not assume that. A DB rollback does not mutate Java objects back or undo Redis/local caches. Never publish uncommitted values; reload when needed.

**Question 3.** Why can deleting the cache after commit still yield stale values?

**Hint:** Reader A may fetch the old DB copy before Writer commits, then put that old copy into the cache after Writer invalidates. Versioning/coordination or SLA-bounded staleness is required.

**Question 4.** Does setting a 10-second TTL guarantee data stays fresh for 10 seconds after a commit?

**Hint:** No. Cache can be filled with stale data after commit, TTL may be reset/refreshed, and multiple lagging cache/replica tiers may exist. TTL is only one part of a staleness policy.

**Question 5.** Do `@Transactional` and `@CacheEvict` on the same method create an atomic commit for DB and Redis?

**Hint:** No. Cache advice timing depends on interceptors/cache manager; even post-commit eviction still has a crash window and stale-fill race.

**Question 6.** Does `@Version` in JPA ensure every entity read always fetches the latest data?

**Hint:** No. It primarily detects write conflicts; first-level/second-level caches and read replicas can still hold old snapshots.

**Question 7.** A client just received confirmation of `CONFIRMED`, yet a `GET` from a replica returns `PENDING`. Did the database commit necessarily fail?

**Hint:** No. The replica may lag behind; read from primary or use versioning/read-your-writes mechanisms.

**Question 8.** Should Redis inventory counts be used to approve orders without checking the DB?

**Hint:** No, unless Redis itself is designed as the authoritative source with a proven consistency model. When the DB is the source of truth, use conditional SQL and verify affected rows to preserve invariants.

**Question 9.** Why does `ConcurrentHashMap` not solve consistency between cache and database?

**Hint:** It protects concurrent operations on the map structure inside one JVM; it does not bind map mutations to DB commit/rollback or other instances' caches.

**Question 10.** If `COMMIT` throws a network error, can you delete the cache and rerun the entire order with a new ID assuming “DB did not succeed”?

**Hint:** No. The commit outcome may be undetermined. Reconcile durable state using a stable request ID before retrying.

**Key takeaway:** **In-memory state, JPA entities, caches, and read replicas do not inherently equal `COMMIT`ted data at the authoritative source.** To keep a system consistent, identify the transactional phase of each piece of data, never publish uncommitted state, handle invalidation and stale fills intentionally, apply versioning/repair when needed, and always enforce critical write invariants at the trustworthy data source.
