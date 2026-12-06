# Long-Running Transactions and When to Read Data from Cache

Caching generally makes a read request faster and reduces load on the database. Yet when an application executes a **long-running transaction**, reading a value from the cache is not merely a performance choice: it also affects **when data is observed**, **the consistency of decisions**, and **post-write recoverability**.

For example, an employee opens a transaction to edit an order, reads the product price from Redis, calculates the total, and performs several operations in PostgreSQL. Meanwhile, another employee updates the price. Part of the data may come from an old DB transaction **snapshot**, while Redis already holds the new version. Or conversely: the DB has committed new data yet the cache has not received invalidation, causing the application to make decisions using a stale value.

This lesson belongs to the **Transactions** chapter of the **DATA_CACHING** module. We will distinguish reading *before*, *during*, and *after* a transaction; understand how MVCC/isolation relates to Redis, Caffeine, and Spring Cache; build safe read–write flows that shorten transaction duration; and measure effectiveness. The objective is **reducing latency and origin load** while controlling **correctness, freshness, capacity, TTL, eviction, invalidation, and cache stampedes**.

## 1. Two Distinct Meanings of "Long Transaction"

In practice, the phrase *long transaction* is often applied to two different situations:

| Type | Example | Key Characteristics |
| --- | --- | --- |
| **Long-lived physical DB transaction** | `@Transactional` starts, calls an external API, waits for user input, or processes a file before committing | Can hold connections, locks, MVCC snapshots/versions, and DB resources for a long time |
| **Long multi-step business workflow** | Create order → reserve stock → collect payment → confirm shipping over minutes or hours | Typically consists of **multiple short transactions** with workflow state, events, retries, idempotency, and compensation |

The two types impose different design requirements. Specifically, **never hold a DB transaction open while waiting for user confirmation** or calling an unbounded external service. A multi-minute workflow should be structured as multiple short transactions, carrying versions to re-verify data across steps and explicit error-handling mechanisms.

### Why Can Prolonged DB Transactions Be Harmful?

- Ties up pool connections, forcing other requests to wait.
- Holds locks or related resources and increases deadlock/lock-wait risk.
- Under MVCC, old snapshots can hinder cleanup of obsolete row versions; exact impact varies by DB.
- Initially read data may no longer be valid when the transaction finishes.
- Complicates handling timeouts, retries, and network failures between operations.
- When using a cache inside a transaction, introduces another **data observation source outside DB isolation**.

**Design principle:** shorten the duration a DB transaction actually remains open; for long workflows, persist state and versions, then open a fresh transaction to verify and write at each step.

## 2. Caches Do Not Participate in Database Snapshots or Isolation

Suppose a PostgreSQL transaction runs under `REPEATABLE READ`. Eligible SQL statements inside the transaction observe data through a **consistent snapshot per DB rules**. Yet a Redis `GET` command does not automatically read that same snapshot:

```mermaid
sequenceDiagram
    participant T as Transaction T1
    participant DB as PostgreSQL
    participant W as Transaction T2
    participant C as Redis
    T->>DB: SELECT product (snapshot rev=10)
    DB-->>T: rev=10, price=250000
    W->>DB: UPDATE price; COMMIT rev=11
    W->>C: Invalidate then load rev=11
    T->>C: GET product
    C-->>T: rev=11, price=240000
    Note over T: SQL rev=10 and cache rev=11 coexist inside T1
```

The application can observe **two versions of the same entity inside one execution flow**, even though the DB transaction prevents SQL from seeing the newer version through its current snapshot.

Conversely, the cache may hold rev 9 while the SQL transaction sees rev 10. "Reading Redis inside a `@Transactional` method" **does not make Redis part of that transaction**.

### Common Isolation Levels

| DB Isolation | General Meaning on the SQL Path | Relationship to Cache |
| --- | --- | --- |
| **READ COMMITTED** | Each statement typically sees eligible commits as of statement start; exact rules depend on DB | A `Redis GET` may be older or newer than the result of any SQL statement |
| **REPEATABLE READ** | Supports a consistent view across eligible SQL reads per DB rules; phantom protection varies by DBMS | Redis/Caffeine **are outside the snapshot** and unprotected by these rules |
| **SERIALIZABLE** | DB ensures transaction outcomes match a serial execution order per DB mechanism, possibly requiring retries | Covers only operations actually managed by the DB; **external cache hits** can still break logic if unverified |
| **READ UNCOMMITTED** or variants | Behavior depends on DB; some engines map it to a higher level | Never rely on cache to supply isolation guarantees |

**Do not treat all DBs as identical:** PostgreSQL, MySQL/InnoDB, and other engines differ in snapshot, locking, and isolation details. For example, in PostgreSQL `REPEATABLE READ`, the snapshot is normally taken at the **first non-transaction-control statement** (not necessarily right at `BEGIN`). When designing, verify actual source isolation rather than inferring from annotation names alone.

Spring's `@Transactional(readOnly=true)` is primarily a **hint/configuration for the transaction manager and resources**; it neither attaches the cache to a snapshot nor replaces authorization or consistency policies.

## 3. Three Read Timings: Before, During, or After Transaction?

Suppose an order-creation flow reads prices, computes totals, and writes the order to PostgreSQL.

| Cache Read Timing | Advantage | Risk | Recommendation |
| --- | --- | --- | --- |
| **Before opening DB transaction** | Cuts connection/lock hold time; good for preparing UI and reference data | Value may change before write time | **Read as a hint**, pass ID/revision, and re-verify inside the write transaction |
| **Inside DB transaction** | Convenient in one method; saves SQL queries | Cache sits outside isolation and may diverge from snapshot; hits can skip DB checks/locks | Use only for independent data not governing invariants; read from DB when consistency is needed |
| **After commit** | Avoids extending transactions for auxiliary work like warming/view reads | Must handle invalidation lag; immediate reads may hit stale cache or lagging replicas | Invalidate/refresh after commit per contract, or read authoritative source when read-your-writes is required |

**There is no universal rule to "always read cache first" for every piece of data.** The choice depends on the value's role: reference display, query optimization, or mandatory predicate of a write decision.

### Pragmatic Example

- **Before transaction:** fetch product name/image/reference price to render the confirmation screen.
- **Inside transaction:** verify authoritative effective price, inventory, and required revision directly via conditional DB operations.
- **After commit:** emit events, invalidate, and build views for subsequent GET requests.

The cache serves **fast user experience**; source transaction mechanisms protect **decision correctness**.

## 4. Reading Cache Before a Transaction: Fast, Must Re-Verify

Common flow:

```text
T0  GET product from Redis -> price=250000, rev=10
T1  User clicks "Place Order"
T2  API starts DB transaction to create order
T3  Another service committed price=240000, rev=11
T4  API writes order with price 250000 solely because the earlier cache said so
```

The bug lies in assuming **data displayed before the transaction remains valid at write time**. Raising cache hit rates or shrinking TTLs does not replace verification.

### Using Revision as a Precondition

You can pass `productId` and `observedRevision=10` from the preview step. Inside the write transaction:

1. Read the current product record from the DB using suitable isolation/locking.
2. Compare revision against business policy:
   - If the exact previewed price is mandatory: reject or ask for re-confirmation when revision changed.
   - If accepting the current price is allowed: recalculate from source and inform the customer per published rules.
3. Write the order and related records in a short transaction.
4. After commit, invalidate or emit events as needed.

**The cached version is merely input metadata; the source decides whether the transaction can commit.** If the system offers a 10-minute price-lock guarantee, persist an **authoritative price quote/offer with business terms at the source**, never using cache TTL as a price-lock contract.

## 5. Reading Cache Inside a Transaction: Easily Breaks Consistency Silently

A DB transaction can read row A from an old snapshot while using value B freshly loaded into cache after another transaction's commit:

```text
T1 (REPEATABLE READ):
  SQL products -> rev=10
T2:
  UPDATE products + prices -> rev=11, COMMIT
  Redis productPrice -> rev=11
T1:
  Redis productPrice -> rev=11
  SQL order_rules -> version from snapshot rev=10
  Decision computed from two mismatched states
```

This is a **mixed-snapshot read**. It is especially hazardous when multiple values must satisfy a cross-table invariant: total = sum of line items, credit limits, balances, pricing policies, permissions, or inventory.

**Solution:** when reading data that governs transaction invariants, use an appropriate source and consistency mechanism, such as:

- One or more SQL statements inside the same transaction to retrieve values to compare.
- Locking rows to be modified via `SELECT ... FOR UPDATE` when concurrent writes must be serialized and contention has been evaluated.
- Optimistic locking with `revision` in the `UPDATE` predicate to detect conflicts.
- Conditional atomic SQL updates, unique constraints, foreign keys, and DB-level constraints.
- Across multiple data stores, workflow/saga designs with explicit verification predicates rather than pretending Redis offers a system-wide transactional snapshot.

**Not every cache call inside a transaction is wrong.** Near-immutable country code dictionaries or purely cosmetic UI metadata may be read from cache if those values do not determine write validity. Explicitly document the purpose of each read.

## 6. "Read-Your-Own-Writes" Can Be Masked by Cache

A transaction is updating `Product`:

```text
T0  Redis product-42 = rev 10, price 250000
T1  Transaction T BEGIN
T2  T UPDATEs DB: price=240000, rev 11 (uncommitted)
T3  T calls getProduct() annotated with @Cacheable
T4  Cache hit rev 10 -> returns price 250000
T5  T continues computing using the old version
```

If the `getProduct()` call actually passes through the cache interceptor, `@Cacheable` can return the existing cached value **without executing the SQL read against the source**, so the transaction **loses read-your-writes because of the cache**.

In many DBMSs, a transaction can observe **its own uncommitted changes** via eligible SQL reads. However, that **does not force a shared cache to observe uncommitted changes**.

### Three Ways to Avoid This Situation

1. **Skip caching for internal reads inside write transactions:** invoke the repository/transactional query directly.
2. **Use the in-transaction managed entity** or just-built DTO instead of re-reading from cache.
3. If caching is strictly needed, use a **transaction-local overlay/context** with explicit semantics that never leaks uncommitted values to the shared cache; this is more complex and requires rollback tests.

**Never "fix" this by writing uncommitted values into Redis.** If the transaction rolls back, Redis can retain data that never became official. Pre-commit cache write paths should be avoided unless backed by provably reliable temporary/rollback mechanics.

## 7. Writing Cache Before Commit: Dirty Data Risk

Another example:

```mermaid
sequenceDiagram
    participant T as Write transaction T1
    participant DB as PostgreSQL
    participant C as Redis
    participant R as Reader T2
    T->>DB: UPDATE product price=240000 (unCOMMITted)
    T->>C: SET product=240000
    R->>C: GET product
    C-->>R: 240000
    T->>DB: ROLLBACK due to business error
    Note over R: Reader observed data that never committed
```

This is a **dirty cache write**: the cache exposes an uncommitted version to other requests. It happens when developers call `redisTemplate.opsForValue().set(...)` directly inside a `@Transactional` method or when cache callbacks execute out of sync with the transaction.

In Spring, **the order of `@Transactional` and `@CachePut`/`@CacheEvict` interceptors can depend on advice configuration**, so never infer that placing both annotations on one method forms an atomic DB–Redis transaction. Verify real runtime boundaries rather than relying on syntax.

**Rule:** data from an uncommitted transaction must never be placed into a **shared cache** as though it were official.

## 8. Post-Commit Invalidation: Right Timing, Yet Does Not Solve Every Race

Basic write path:

```text
1. BEGIN
2. UPDATE data at source, increment revision
3. COMMIT succeeds
4. Invalidate key and derived results
5. Subsequent read misses -> fetches fresh version from sufficiently current source
```

Why not `DEL` before commit?

```text
T0  Writer begins UPDATE but has not committed
T1  Writer DELs Redis
T2  Reader misses; SELECT DB sees old version
T3  Reader SETs cache back to old version
T4  Writer COMMITs new version
=> Redis may hold the old version until TTL
```

Deleting cache **after commit** reduces that risk, yet two issues remain:

- **Commit → invalidation window:** the transaction finished, yet another request can still hit the stale entry before the event arrives.
- **Post-invalidation stale fill:** a reader that read the old version before commit finishes late and writes it back after the delete.

### Stale Fill in Long Transactions

```mermaid
sequenceDiagram
    participant R as Reader holding old snapshot
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    R->>DB: BEGIN/SELECT at snapshot rev 10
    DB-->>R: rev 10
    W->>DB: COMMIT rev 11
    W->>C: DEL key after commit
    R->>C: SET rev 10 (arrives late)
    Note over C: Stale data resurrects after invalidation
```

**Short TTLs bound serving time under some conditions without eliminating this ordering bug.** Stronger protection requires **revision/generation/fencing**: once rev 11 has committed, a fill attempt for rev 10 must be rejected even after the key was deleted. Comparing only against an existing value fails because a deleted key has no revision left; maintain a **version floor** or verify against the source as appropriate.

Additionally, when a request's cache fill is rejected for staleness, **that request's own response** could still be stale. If the contract requires fresh data in the response, **re-read the source or fail accordingly**—do not merely suppress the `SET`.

## 9. Spring: Structuring Transaction and Cache Boundaries

Designs should separate the **command path** from the **cached query path**. The Java snippets below are **architectural skeletons**, not standalone compilable files; they require project imports, constructors, DTOs, repositories, Security configuration, and transaction managers.

### Display Read Path Can Use Cache

```java
@Service
public class ProductDisplayQueryService {
    private final ProductRepository repository;

    // Authorization must run before the cached reader call.
    @Cacheable(
        cacheNames = "productDisplayV3",
        key = "T(com.example.cache.Keys).product(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductDisplay read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductDisplay::from)
            .orElse(null);
    }
}
```

`@Cacheable` can return a cache hit immediately and skip the method body. Therefore, actor/tenant authorization must sit in a layer that **always executes on both hits and misses**, not solely inside the cached method body. The repository must still filter by tenant. Cache keys must include all dimensions affecting output such as tenant, ID, locale, or viewer if personalized.

### Write Path Uses Authoritative Data Inside Transaction

```java
@Service
public class OrderCommandService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID confirmOrder(UUID tenantId, UUID productId,
                             long expectedProductRevision,
                             int quantity) {

        // Authenticated and authorized before entering command.
        Product current = products.findByTenantIdAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);

        if (current.revision() != expectedProductRevision) {
            throw new PriceChangedException();
        }

        // Conceptual example: repository/DB enforces optimistic locking
        // or atomic conditional update; a single in-code comparison
        // is insufficient if another writer can change price before COMMIT.
        UUID orderId = orders.insertWithValidatedPrice(
            tenantId, productId, current.priceMinor(), quantity,
            current.revision());

        events.publishEvent(new OrderCreated(tenantId, orderId));
        return orderId;
    }
}
```

**Core point of the example:** the `expectedProductRevision` predicate must be enforced by the DB in a concurrency-safe operation or via appropriate locking/isolation. Merely writing `if (revision != expected)` and inserting an order **does not eliminate races** if the price changes right after the SELECT. Exact design depends on price-lock rules and revision management.

Never open a transaction and then wait for Redis network calls, HTTP requests, file I/O, or multi-second user waits if that work can be moved outside.

### Post-Commit Invalidation

For transactions modifying products, publish an internal event and handle it after commit:

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long revision) {}

@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDisplayV3");
        if (cache != null) {
            cache.evict(Keys.product(event.tenantId(), event.productId()));
        }

        // Invalidate list/search caches if the change affects them.
    }
}
```

`@TransactionalEventListener(AFTER_COMMIT)` expresses the intent to invoke the listener upon successful transaction commit. Yet **in-process events are not durable**: a process crash after commit and before the listener runs can lose invalidation. It also **does not automatically broadcast to other Caffeine instances**.

An advanced note: in some Spring flows, resources from the just-committed transaction remain bound to the thread during the `AFTER_COMMIT` callback. If the callback also needs to **perform a new DB write**, start a new transaction explicitly (such as `REQUIRES_NEW` on a proxied service) rather than assuming the write will commit with the finished transaction. The listener above performs only **cache eviction**.

For systems requiring reliable event delivery, consider a **transactional outbox**: persist the event to an outbox table in the same source transaction, and let another worker replay it until processed. Consumers must handle duplicates, out-of-order delivery, and lag. TTL can act as a fallback, not an excuse to ignore lost events when strict freshness is required.

## 10. Transaction-Aware Caches Do Not Mean Two Systems Commit Atomically

Some Spring Cache components support **transaction-aware** behavior: deferring compatible cache operations until after commit when participating in a Spring-managed transaction. This helps avoid pre-commit cache writes in certain cases.

However, understand the exact scope:

- Only operations **explicitly supported by the wrapper/provider** are deferred per implemented semantics.
- They **do not create an atomic distributed transaction** between PostgreSQL and Redis.
- If the DB commit succeeds yet the post-commit cache operation fails, the two states still diverge.
- They do not solve stale fills, lost events, replica lag, or multi-instance L1 caches.
- Interceptor/proxy ordering and the concrete `CacheManager` type must be tested; never infer behavior merely from seeing `@Transactional` on a method.

**Safer architectural design clarifies responsibilities:** DB transactions own invariants and commit; events/outbox + invalidation handle caches; cache-aside loads only from sufficiently fresh sources for eligible data.

## 11. Redis and Caffeine Run on Different Clocks

Consider a request with this read path:

```text
Client -> Spring Service -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

**Caffeine** is JVM-local. Entries have local age and invalidation state. One instance may hold rev 10 while Redis already holds rev 11, or another instance already sees rev 11.

**Redis** is a shared cache, yet a `GET` has no knowledge of which snapshot a client's PostgreSQL transaction uses. `SET EX 60` sets a TTL on the Redis value without **guaranteeing the value matches the transaction's revision**. If a cache key is deleted, multiple concurrent requests can query the DB and write in arbitrary order.

### Characteristics to Consider

| Issue | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| **Scope** | Per process | Shared across processes |
| **DB transaction** | Not part of DB snapshot | Not part of DB snapshot |
| **Invalidation** | Must clear on each node or bound age | One delete on the right key affects shared Redis |
| **TTL** | Per policy like `expireAfterWrite` or `expireAfterAccess` | Key TTL like `EX`/`PX`; `GET` does not auto-extend |
| **Fill race** | Can occur within or across instances | Can occur across clients; needs CAS/fencing to prevent |
| **Version-aware put** | Can use local per-key atomic operations | Can use Lua/appropriate transaction on same key/slot |
| **Stale source** | Can reload from stale Redis L2 | Can reload from lagging read replica |

With long transactions, **setting a short L1 TTL is insufficient** to assume DB snapshots and caches agree. L1 can copy a stale entry from L2 and start a fresh TTL. When a hard freshness deadline is required, track age since source validation and do not implicitly extend it across tiers.

## 12. Read Replicas Complicate Long Transactions

A long transaction reading from a replica may keep seeing an old version per the replica's isolation/snapshot. After a writer commits on the primary, invalidation clears the cache; a cache miss then reads from the lagging replica:

```text
T0 Primary product rev=11, Replica rev=10
T1 CDC/event deletes Redis key rev=10
T2 Reader hits Replica SELECT -> rev=10
T3 Reader loads Redis rev=10, sets fresh 60s TTL
T4 Replica catches up to rev=11
```

Successful invalidation **does not guarantee** the next fill is fresh enough. Countermeasures:

1. For data governing transactional decisions, **read from the primary or a source matching required consistency**.
2. If a client carries `minRevision=11` from a write, accept only results meeting that revision; if the replica lags behind, wait with a bound, fall back to primary, or error.
3. Use a version floor/fencing to reject putting rev 10 back after rev 11 is known.
4. For advisory data tolerating staleness, tune TTL and monitor replication lag within the freshness budget.

Never stamp `validatedAt = now` and treat rev 10 from a replica as "the latest version" simply because the cache was just populated. **Cache entry age** and **true freshness relative to the source** are two distinct quantities.

## 13. Long Transactions, Deletes, and Negative Caching

Negative caching stores a **`NOT_FOUND`** marker when the source confirms absence. It becomes dangerous alongside long transactions:

```text
T0 T1 (old snapshot) reads DB: order-42 does not exist
T1 T2 creates order-42 and COMMITs
T2 T2 invalidates negative key
T3 T1 stores NOT_FOUND in cache after invalidation
T4 New GET -> cache hit NOT_FOUND, even though order-42 exists
```

This is a **stale negative fill**. The negative marker came from a snapshot predating the entity's creation; without an absence version, detecting staleness is even harder than for positive entries.

Rules:

- **Never cache an absence result from a long-running transaction snapshot** as current source truth.
- Negative-cache only when the read path provides sufficient proof of absence per contract, with short TTL and strict tenant/user scoping.
- Invalidate negative markers after `CREATE`; also handle late-load races or keep TTL within acceptable bounds.
- Never turn `403`, timeouts, DB errors, or lagging replicas into `NOT_FOUND`.
- Under strict guarantees, use generations/tombstones/version registries or direct authoritative reads before asserting non-existence.

Check the reverse direction too: after a `DELETE` commits, a slow reader may rewrite a positive value, making the deleted entity "reappear" in cache. Deletion versions/tombstones prevent old payloads from returning.

## 14. Never Hold a DB Transaction Open Waiting to Load or Warm Caches

An anti-pattern:

```java
@Transactional
public void processOrder(...) {
    updateOrderInDatabase();
    callExternalPaymentGateway();  // multi-second network wait
    warmRedisCacheForManyKeys();    // extra Redis/DB load
    sendEmail();
    // commit occurs only when method returns
}
```

This example holds connections/locks/snapshots far longer than necessary, raising contention and letting payment/email failures disrupt the transaction lifecycle. Moreover, `warmRedisCacheForManyKeys()` before commit can load uncommitted data or mismatched snapshots.

Better structure for most workflows:

```text
Step A - outside transaction:
  authenticate, prepare request, read cache for display/hints if needed
  call services independent of DB transaction or create intent per design

Step B - short DB transaction:
  read/verify authoritative data
  execute UPDATE/INSERT with appropriate lock/version
  write outbox event if durable emission is needed
  COMMIT

Step C - after commit:
  dispatch async work (queue/outbox worker)
  invalidate cache by key/generation
  run side jobs/notifications with retries and idempotency
  let next GET reload from a sufficiently fresh source
```

**Do not split transactions blindly** when business rules require updates inside one atomic transaction. Instead, **strip non-transactional work** out from between `BEGIN` and `COMMIT`, and explicitly design cross-step consistency.

For multi-minute workflows, persist business state, idempotency keys, and revisions, verifying conditions in **each short transaction**. If a step fails, use retries/compensation or business recovery rather than stretching a single DB transaction across multiple services.

## 15. Decision Matrix by Data Risk Level

| Data Being Read | Read Cache Inside Transaction? | Rationale / Conditions |
| --- | --- | --- |
| Product name/image for display | **Yes**, if staleness is tolerated | Does not affect transaction invariants and permissions are still checked |
| Reference price shown before purchase | **Yes**, but as a hint only | Checkout must follow valid price/quote verification at source |
| Price used to charge final amount | **Do not rely solely on cache** | Must use authoritative price or bound quote |
| Displayed stock count | **Yes**, labeled advisory | Never use cache for final inventory hold/sale decisions |
| Stock quantity to decrement | **Never use cached value as final predicate** | Needs conditional UPDATE, locking, or reservation at source |
| Immediately revoked access permissions | **Do not rely on stale cache** | Security policy requires fresh verification per request/decision |
| Slowly changing static config | **Yes** | Needs versioning/TTL/invalidation matching config requirements |
| Report aggregates not driving writes | **Yes** | Lag tolerated; indicate "updated as of..." |
| `NOT_FOUND` in a long snapshot | **With extreme caution / no** | Can mask records created after snapshot started |

Some values serve both display and decision roles. **Classify by how the operation uses the data**, not merely by DTO or table name.

## 16. What to Measure to Spot Consistency Bugs

Looking only at cache hit rate and latency misses serious bugs: a cache serving stale data very fast is still serving wrong data.

| Metric | Signal to Look For |
| --- | --- |
| **DB transaction duration** (p50/p95/p99) | Abnormally long transactions holding locks/connections |
| **Active transaction/connection pool utilization** | Many transactions blocked on I/O or holding connections |
| **Lock waits/deadlocks/serialization retries** | Contention and cost from long transactions |
| **Cache hit/miss by region** | Acceleration efficiency on reference data |
| **Cache fill rejections by revision** | Old loaders attempting writes after newer versions exist |
| **Commit-to-invalidate lag** | Window during which stale cache persists after commit |
| **Commit-to-visible lag** | Time until users actually observe the new version |
| **Stale-read/revision mismatch (sampled)** | Cache values diverging from authoritative source |
| **Read replica lag** | Cache refills hitting lagging sources |
| **Redis/Caffeine TTL, eviction, memory** | Stale entries lingering, fresh entries evicted, or reload load |
| **DB QPS on cache miss/refresh** | Origin load after invalidation or TTL expiry |
| **Cache stampede/coalescing effectiveness** | Duplicate loads per key after a mutation |

Never attach raw `tenantId`/`productId` as high-cardinality metric labels. Use access-controlled traces/logs with sensitive data redacted for specific version debugging.

### Test Cases to Build with Intentional Ordering

**Test 1 — rollback after cache write:**

```text
BEGIN T1
UPDATE product rev 11
(simulate cache PUT if present)
ROLLBACK T1
ASSERT: cache does not serve uncommitted rev 11
```

**Test 2 — cache hit inside a transaction that modified data:**

```text
Redis product rev 10
BEGIN T1
UPDATE product rev 11 (uncommitted)
T1 calls cached reader
ASSERT: transaction does not use cached rev 10 for business decisions
```

**Test 3 — stale fill arriving after invalidation:**

```text
Reader A reads rev 10 -> pause before cache put
Writer commits rev 11 -> invalidates/advances version floor
Reader B loads rev 11
Reader A resumes -> attempts put rev 10
ASSERT: cache does not regress to rev 10
```

**Test 4 — old snapshot + lagging replica:**

```text
T1 opens snapshot reading rev 10
T2 commits rev 11, deletes Redis
Reader misses and reads replica rev 10
ASSERT: system rejects rev 10 as valid when minRevision=11
```

**Test 5 — multiple cache tiers:**

```text
Instances A and B have Caffeine L1 rev 10
Redis L2 invalidated rev 10
ASSERT: all instances respect the published stale budget
```

Also verify `NOT_FOUND` after `CREATE`, stale values after `DELETE`, lost invalidation events, database timeouts, Redis unavailability, transaction retries, and transactions exceeding expected timeouts.

## 17. Exercise: Finalizing an Order During a Long Transaction

A system has:

```text
API -> Caffeine L1 (TTL 15s)
    -> Redis L2 (TTL 60s)
    -> PostgreSQL (primary + read replica)

Product p-9: price=100000, revision=30
Order confirmation runs inside @Transactional
```

Timeline:

```text
T0  User opens checkout page; cache returns price=100000, rev=30
T1  Confirm API opens DB transaction
T2  Confirm API calls an external service taking 4 seconds
T3  Admin commits price=120000, rev=31 on primary
T4  Invalidation event deletes Redis, yet one node's Caffeine retains rev=30
T5  Confirm API calls @Cacheable product on that node: gets rev=30
T6  Confirm API computes total, INSERTs order, COMMITs
T7  GET order is served from a lagging replica
```

Solve the following:

1. **Risk at T2:** why should the DB transaction not stay open while waiting on a network call?
2. **Risk at T5:** why does `@Transactional` not make `@Cacheable` return data from the DB snapshot?
3. **Price requirement:** if checkout must use the latest price, at which step should authoritative revision/price be checked, and what DB mechanism prevents races before commit?
4. **If the price was locked by a valid quote:** what conditions must be stored and verified instead of demanding fresh cache prices?
5. **Caffeine L1:** why did the Redis delete event fail to remove rev 30 on every instance?
6. **After commit:** how do you ensure the user reads the newly created order when the replica lags, and why can negative caching cause errors?
7. **Stale fill:** if a rev 30 reader writes to Redis after the rev 31 event, how must the cache be protected?
8. **Testing/metrics:** choose at least three race tests and five metrics proving the design is both correct and meets latency targets.

### Reference Solution Approach

Move the external call outside the transaction if invariants permit; open a **short transaction** to verify the current price or valid quote and write the order. When pricing at current rate, enforce the revision/price predicate in the DB via locking, conditional operations, or concurrency-safe mechanisms. `@Cacheable` serves **display/hints only**, never turning cached prices into transactional truth. After commit, use an authoritative read path or `minRevision` when read-your-writes is needed; cache invalidation must cover both L1 and L2 and guard against stale fills via a version floor when required by consistency.

### Pre-Deployment Checklist

- [ ] Distinguish physical DB transactions from long multi-step workflows.
- [ ] Identify which data is display-only and which participates in transaction invariants.
- [ ] Never rely on Redis/Caffeine to provide DB snapshot isolation.
- [ ] Pre-transaction cache reads are hints only; revalidate inside the write transaction when needed.
- [ ] Never fill shared caches with uncommitted data; test rollbacks.
- [ ] Have a post-commit invalidation strategy plus handling for lost/late events.
- [ ] Handle stale fills, read-replica lag, and L1 not automatically syncing with L2.
- [ ] Define authorization timing, versioning/optimistic locking, and idempotency.
- [ ] Shorten transactions, configure timeouts, and avoid external network calls inside open transactions where possible.
- [ ] Measure transaction duration, hits/misses, commit-to-visible lag, stale reads, and origin load.

## Conclusion

**Reading from a cache during a long transaction does not bring cached values under that transaction's snapshot or isolation guarantees.** Pre-transaction reads are fast yet require revalidation before writing; in-transaction reads are safe only for data not governing invariants, while critical values must be verified at the source with appropriate locks/versions/predicates; post-commit reads must account for invalidation lag, replica lag, and multi-tier caches. Never write uncommitted data into shared caches or hold DB transactions open for cache warming and network calls. Combining **short transactions, authoritative decision data, post-commit invalidation, version guards where needed, and real freshness metrics** allows caching to lower latency and origin load without breaking transactional correctness.
