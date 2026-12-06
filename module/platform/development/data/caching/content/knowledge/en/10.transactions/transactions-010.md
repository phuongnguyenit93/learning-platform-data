# Testing Cache Behavior Under Source Data Isolation Levels

> **Module:** DATA_CACHING · **Chapter:** Transactions

When building cache-aside, requests normally check the **cache first** before reading the database. Meanwhile, the database's *transaction isolation level* governs how one transaction sees concurrent modifications. If cache reads bypass the database, or a long transaction reads an old snapshot and pushes that result into Redis, **the database isolation level no longer protects what users see from the cache**.

Example: PostgreSQL runs with `REPEATABLE READ`; one transaction reads a snapshot price of 1,200,000 VND; another transaction commits 1,100,000 VND and evicts the cache. The older transaction finishes slowly and reloads 1,200,000 into Redis with a fresh TTL. A brand-new request can now hit the old price even though it is **not** inside that old transaction's snapshot. This is a bug at the **DB transaction ↔ shared cache** boundary, not necessarily an isolation-level bug.

In the **DATA_CACHING** module, the goal is reducing latency and origin load using cache keys, TTL, eviction, invalidation, and distributed caching while controlling **correctness, freshness, and capacity**. This lesson guides you through testing those boundaries with Spring Cache, Caffeine, Redis, and a relational source like PostgreSQL, along with a repeatable concurrent test suite.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **dirty read**, **non-repeatable read**, **phantom**, **lost update**, and **write skew**; understand isolation-level guarantees by DB product.
2. Explain why `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` do not equal "cache is always fresh."
3. Identify when cache hits, puts, evicts, and refreshes can occur **before, during, or after a transaction**.
4. Design read/write paths that do not leak uncommitted data, turn stale snapshots into fresh entries, or drop invalidations.
5. Apply versioning/generations, source checks, outboxes, or transaction-aware caches within their exact guarantee scopes.
6. Write two-transaction tests on real DBs with barriers to observe DB behavior and cache behavior separately.
7. Interpret metrics on staleness, version lag, DB QPS, and cache hits to evaluate correctness alongside performance.

## 2. Two Consistency Boundaries to Separate

**Boundary A — Inside the database:** which rows a transaction sees, how rows are locked, and whether it aborts on conflicts.

**Boundary B — Between database and cache:** when a `GET/SET/DEL` on Redis or Caffeine executes relative to `BEGIN`, `COMMIT`, `ROLLBACK`, and DB snapshots.

~~~mermaid
flowchart LR
    A["Client / Request"] --> C["Caffeine L1 or Redis L2"]
    C -->|"Hit"| R["Return result"]
    C -->|"Miss"| S["Spring service / transaction"]
    S --> D["PostgreSQL / authoritative source"]
    D --> S
    S -->|"Cache put"| C
    W["Writer transaction"] --> D
    W -->|"Commit then invalidate"| C
~~~

Transaction isolation **does not pull Redis into the same DB transaction**. A Redis `GET` may read a value written by another request at a time unrelated to the caller transaction's snapshot. Conversely, the database may validly let a transaction read an old snapshot per its isolation level, yet storing that snapshot into a shared cache is an **additional** decision that must be controlled.

### 2.1. Distinguishing Consistency from Freshness

| Property | Question | Example |
| --- | --- | --- |
| **Isolation** | How do concurrent transactions observe or affect each other? | Under RR, repeated queries in one transaction see the same snapshot |
| **Atomicity** | On rollback, are all DB writes of the transaction undone? | Price and inventory DB updates roll back together |
| **Cache visibility** | When is a cache write visible to other requests? | Redis SET is readable immediately even before DB commit |
| **Freshness** | Does the result reflect the latest committed state per requirements? | Price v41 in cache when source committed v42 |
| **Durability** | Do ACKed actions survive failures? | DB COMMIT or durable log/outbox, not Caffeine put alone |
| **Authorization** | Is the current caller still permitted to see the value? | Permissions just revoked despite remaining cache TTL |

A strongly isolated transaction can still read a **stale** value from cache. The freshest cache may also disagree with the snapshot a transaction needs to read repeatedly for consistency.

## 3. Summary of Concurrent Read and Write Phenomena

### 3.1. Dirty Read

Transaction T1 updates a row to B without committing; T2 reads B. If T1 rolls back, T2 saw a value never committed. Most production DBs prevent dirty reads at `READ COMMITTED` and above; PostgreSQL even treats `READ UNCOMMITTED` as `READ COMMITTED`. Never generalize one engine's behavior to all engines.

### 3.2. Non-Repeatable Read

T1 reads price A; T2 commits price B; T1 reads the same row again and sees B. This is valid under `READ COMMITTED` when each SELECT acquires a statement-level snapshot.

### 3.3. Phantom Read

T1 queries `WHERE category_id=42` getting 20 rows; T2 inserts a matching row and commits; T1 re-queries and gets 21 rows. This is **membership change across matching rows**. SQL-standard `REPEATABLE READ` permits phantoms, yet PostgreSQL's MVCC `REPEATABLE READ` uses a transaction snapshot and prevents phantoms under typical observation rules. MySQL/InnoDB differs between consistent nonlocking reads and locking reads; test your actual configuration.

### 3.4. Lost Update and Write Skew

- **Lost update:** two transactions read an old value and overwrite each other, losing one update. Depending on DB/isolation and SQL, transactions may block, fail, or overwrite; never assume `READ COMMITTED` prevents all read-modify-write races.
- **Write skew:** two transactions read an overlapping condition and update **two different rows** based on it, violating a cross-row invariant. Snapshot-style `REPEATABLE READ` can allow this; true DB `SERIALIZABLE` enforces equivalence to a serial schedule, potentially aborting one transaction.

**Crucial for caches:** hitting a cache before checking invariants or versions in the DB can base business decisions on stale data even when the write runs inside a `SERIALIZABLE` transaction. Enforce decision checks at the proper source/transaction.

## 4. Isolation Levels and What They Do Not Guarantee for Caches

| Isolation Level | General DB Behavior | What to Watch with Caches |
| --- | --- | --- |
| **READ UNCOMMITTED** | May allow dirty reads depending on DB; PostgreSQL acts as READ COMMITTED | Never populate shared caches from uncommitted reads |
| **READ COMMITTED** | Statements typically see committed data; repeated queries see newer commits | Two DB loads in one transaction may differ; cache hits follow separate rules |
| **REPEATABLE READ** | Consistent snapshot reads in many MVCC engines; phantom/locking details vary by DB | Old snapshot is valid for the transaction, not necessarily for shared cache after other commits |
| **SERIALIZABLE** | DB ensures outcomes match a serial order, possibly requiring retries on conflict | Redis/Caffeine do not join DB's serializable schedule; caches can break assumptions |

### 4.1. Always Record Database Engine and Version

Whenever testing, record **DB engine, version, effective isolation, transaction begin/snapshot time, and exact SELECT SQL**. The table above is directional only. PostgreSQL `REPEATABLE READ` differs from certain SQL-standard interpretations on phantoms. MySQL/InnoDB distinguishes consistent nonlocking reads from locking reads like `SELECT ... FOR UPDATE`. Never copy test expectations across engines without verifying concrete behavior.

### 4.2. Isolation Does Not Equal Read-Your-Writes Through Cache

Inside a DB transaction, re-reading a row you just updated normally reflects your own transaction's write. Yet this code:

~~~text
BEGIN
  UPDATE product SET price = 1100000 WHERE id = 735;
  GET cache["product:735"] -> price = 1200000;
  ...
COMMIT
~~~

can still read the old price from Redis because the cache cannot see uncommitted transaction writes. If a workflow needs **read-your-writes** inside a transaction, bypass the cache or use a compatible transaction-local overlay. Never assume `@Transactional` makes `@Cacheable` pick up changes from the same transaction.

## 5. `READ COMMITTED` Test Timeline

Assume PostgreSQL where product 735 initially costs `1,200,000`; both transactions use separate connections.

~~~text
T1 (READ COMMITTED)                   T2 (READ COMMITTED)
----------------------------------     --------------------------------
BEGIN;
SELECT price WHERE id=735 -> 1200000
                                       BEGIN;
                                       UPDATE price=1100000 WHERE id=735;
                                       COMMIT;
SELECT price WHERE id=735 -> 1100000
COMMIT;
~~~

In PostgreSQL `READ COMMITTED`, each SELECT acquires a snapshot as of that statement, so T1 observes B on the second query. Yet if T1 runs:

~~~text
SELECT through @Cacheable -> cache hit price=1200000
... T2 commit price=1100000 ...
SELECT through @Cacheable -> cache hit price=1200000
~~~

both reads return A simply because **the cache kept A**, not because the DB is enforcing `REPEATABLE READ`.

### 5.1. What Tests Must Confirm

1. Query the DB directly across two connections to verify isolation behavior **without caching**.
2. Query through the API/cache path and measure source query counts.
3. After T2 commits and invalidation finishes, new requests must obey the freshness contract.
4. If the app uses datasource routing, verify SELECTs hit primary vs. replica properly; never confuse replica lag with isolation.
5. Never infer transaction isolation from "two API GETs returned the same value."

## 6. `REPEATABLE READ` Test Timeline

In PostgreSQL, T1 establishes its snapshot upon executing an eligible query (not automatically right at BEGIN); T2 commits afterward:

~~~text
T1 (REPEATABLE READ)                   T2
-----------------------------------    -------------------------------
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT price WHERE id=735 -> A
                                       BEGIN;
                                       UPDATE product -> B;
                                       COMMIT;
SELECT price WHERE id=735 -> A
COMMIT;

Subsequent fresh transaction reads primary -> B
~~~

This is valid behavior: T1 keeps a consistent snapshot predating T2. Yet a cache loader inside T1 **must not unconditionally publish snapshot A as the system's fresh representation** after T2 committed.

### 6.1. Race: Old Snapshot Written to Cache After Invalidation

~~~mermaid
sequenceDiagram
    participant R as Reader T1 (RR)
    participant DB as Primary DB
    participant W as Writer T2
    participant C as Redis cache
    R->>DB: SELECT A in T1 snapshot
    W->>DB: UPDATE A to B, COMMIT
    W->>C: DEL product:735
    R->>C: SET product:735 = A, TTL 300s
    C-->>R: Write succeeded
    Note over C: New requests may hit A even though source committed B
~~~

**Proper commit/evict order is insufficient** if loaders are unchecked. Choose one or combine:

- Never publish reads from old-snapshot transactions to shared caches when strict freshness is needed.
- Allow loaders to write only to the **generation** key active when they started; fresh readers use the current generation.
- Embed `sourceVersion` in values, use atomic conditional put/fencing, and verify source `minVersion` where needed.
- Read from primary in a fresh transaction or past the target commit watermark before populating the cache.
- For sensitive workflows, bypass shared caches and query the source with appropriate isolation/locking.

**Limitation:** CAS checking `sourceVersion` only blocks A from overwriting **B already in cache**; if the cache is empty, A can still be written unless guarded by `minVersion`/generation. Robust designs protect the **post-evict empty-key** case too.

## 7. `SERIALIZABLE` Does Not Cover Cache Operations Outside the DB

`SERIALIZABLE` is a strong isolation level for **database transactions** per engine guarantees. In PostgreSQL, Serializable Snapshot Isolation detects serialization anomalies and aborts transactions; applications must retry the **entire transaction** upon receiving serialization failures.

Yet if T1 reads a value from Redis, the DB cannot see that Redis read in its transaction dependency graph. Example:

~~~text
Cache: availableSeats = 1 (stale)
T1: reads Redis seeing 1, decides to sell ticket
T2: reads Redis seeing 1, decides to sell ticket
T1/T2: both enter SERIALIZABLE DB transactions
~~~

If the DB writes results without **checking inventory/invariants at the source**, strong isolation cannot repair a wrong decision already made from cache. Enforce the invariant inside the DB:

~~~sql
UPDATE seat_inventory
SET available = available - 1
WHERE event_id = :eventId
  AND available >= 1;
~~~

Check the updated row count inside the transaction and add matching constraints. This atomic update illustrates source-side stock protection; multi-row bookings or complex schedules require matching transactional invariant designs.

### 7.1. Serialization Retries Can Happen

An aborted `SERIALIZABLE` transaction must never leave cache entries reflecting uncommitted changes. Each retry must use fresh state/connection/transaction and avoid emitting non-idempotent external side effects before commit. Specifically:

- Never write to cache as though committed when the DB ultimately rolls back.
- Never send notifications or charge twice across retry attempts.
- When emitting events, use transactional outbox or stable operation IDs to prevent duplicate effects.
- Measure serialization failure rates and p95/p99 latency impact.

Never assume `SERIALIZABLE` transactions **cannot abort**. Conflict detection is part of the guarantee and requires bounded retries.

## 8. Cache Hits Can Break Business-Snapshot Consistency

Suppose T1 needs a cart total across items A and B from the **same snapshot**. If each line comes from cache entries loaded at different times:

~~~text
Cached item A: version 10
Cached item B: version 12
Desired source snapshot: all data at commit position P12
~~~

Instead of reading a coherent DB snapshot, T1 mixes values from mismatched points in time. Even though **each individual value** was valid once, the combined result may be invalid.

### 8.1. Never Use Independent Object Versions to Prove Collection Consistency

| Read Path | Risk | Approach |
| --- | --- | --- |
| Single object by ID | Per-object version may satisfy object needs | Cache envelope `sourceVersion`, `minVersion` |
| Multi-row query | Membership/counts may span mismatched snapshots | Query snapshot/generation; re-read source when needed |
| Transaction needing cross-row invariant | Mixing cache entries from different times easily breaks invariants | Read/verify inside a suitably isolated source transaction |
| Cached multi-table computation | Dependent sources version independently | Dependency watermarks or group invalidation |
| Access rights + resource data | Permissions may change independently of value | Authorize at trusted point; avoid caching sensitive decisions |

When "a consistent snapshot" carries strong business meaning, no TTL setting can turn multiple independent cache entries into one DB snapshot.

## 9. Writing Cache Inside a Transaction: Uncommitted Data Leak Risk

A classic anti-pattern:

~~~text
T1 BEGIN
T1 UPDATE product price=B
T1 cache.put("product:735", B)
T2 cache.get("product:735") -> B
T1 ROLLBACK
Primary DB still holds A, cache holds B
~~~

This is **leaking uncommitted state via cache**. Even though the DB forbids dirty reads at `READ COMMITTED` and above, T2 read B from Redis/Caffeine. Cache writes do not roll back automatically with the source transaction.

### 9.1. Write Source First, Invalidate After Commit

Standard cache-aside pattern:

~~~text
BEGIN DB transaction
  UPDATE product ...
  [insert outbox event if reliable delivery is required]
COMMIT
  -> invalidate key and dependencies
Next read -> cache miss -> load from appropriate source
~~~

If the transaction rolls back, do not invalidate as a committed mutation. This reduces uncommitted publication while still requiring protection against **stale fills after invalidation** and lost events.

### 9.2. Spring `@Transactional` and `@CachePut` Are Not Automatically Atomic

The following **illustrates an anti-pattern** without transaction/cache coordination:

~~~java
@Transactional
@CachePut(cacheNames = "productPublicV3", key = "#id")
public ProductView changePrice(long id, long newPrice) {
    Product p = repository.findById(id).orElseThrow();
    p.setPriceMinor(newPrice);
    return ProductView.from(p);
}
~~~

Pitfall: Spring uses multiple interceptors/proxies. When `@CachePut` updates the provider relative to commit/rollback **depends on advice ordering, cache manager, and call path**. Never assume two annotations on one method create a distributed Redis–DB transaction.

If cache put happens before DB commit, uncommitted data leaks; if after commit yet put fails, cache and DB diverge; if concurrent requests refill in between, races occur. Better paths are **DB commit → controlled invalidation/refresh**, paired with versioning/generations where needed.

## 10. Spring Cache with Transactions: Verify Execution Points

### 10.1. `@TransactionalEventListener(AFTER_COMMIT)`

One way to express post-commit invalidation intent:

~~~java
public record ProductChanged(long tenantId, long productId) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void updateName(long tenantId, long productId, String newName) {
        Product p = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        p.setName(newName);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductInvalidator {
    private final CacheManager manager;

    public ProductInvalidator(CacheManager manager) {
        this.manager = manager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommit(ProductChanged e) {
        Cache c = manager.getCache("productPublicV3");
        if (c != null) {
            c.evict(e.tenantId() + ":" + e.productId());
        }
    }
}
~~~

This example assumes a JPA entity managed in the transaction and an evict key matching `@Cacheable` exactly. It **does not** automatically clear dependent query/page/collection caches. In-process events can be lost if the process dies after DB commit before the listener completes; Redis evicts can time out; local Caffeine clears only on the current instance. `AFTER_COMMIT` also does not stop stale fills if a reader already held snapshot A before commit.

### 10.2. Transaction-Aware Cache Wrappers

Spring can provide transaction-aware cache managers/decorators, such as `TransactionAwareCacheManagerProxy` or provider/version-specific transaction-aware features. For supported operations, cache puts/evicts defer until the after-commit phase instead of executing immediately.

**Do not misinterpret:** transaction-aware caches **do not turn Redis/Caffeine into atomic members of the DB transaction**. Post-commit cache commands can still fail; operations like `putIfAbsent` have semantics requiring version-specific doc checks; invalidations still race with loaders. Test your application's actual cache manager, which operations defer, and rollback behavior.

### 10.3. Proxies, Self-Invocation, and Propagation

- `@Transactional` and `@Cacheable` normally apply via Spring proxies. Calling an annotated method from another method via `this` can **bypass interceptors**.
- `@Transactional(isolation = Isolation.REPEATABLE_READ)` requests that isolation level only when a **new** transaction starts properly; if joining an existing transaction, never assume the annotation alters active isolation.
- `@Transactional(readOnly = true)` does not route SQL between primary and replica without explicit routing.
- Placing `@Transactional` on test classes often triggers default test rollbacks and shared transaction interactions, masking concurrent two-transaction behavior; open **two genuinely independent transactions** when testing.
- Additional DB writes inside `AFTER_COMMIT` callbacks require reviewing docs on bound transaction resources and propagation; never replace a transactional outbox with callbacks when durability is required.

## 11. Transactional Outbox When Reliable Invalidation Emission Is Needed

When source updates and broker invalidation emissions are separate operations, this can happen:

~~~text
UPDATE product COMMIT -> process crash -> event never emitted
~~~

One solution:

~~~text
BEGIN TRANSACTION
  UPDATE product SET ...;
  INSERT INTO outbox(eventId, productId, sourceVersion, affectedGroups);
COMMIT

Outbox publisher:
  fetch committed events -> publish to broker -> retry on error

Cache invalidator:
  consume event -> evict object / bump group generation
  handle duplicate events safely -> ACK
~~~

When outbox and source data live in the **same database transaction**, source writes and emission intent commit or roll back together. However, brokers can redeliver, consumers can lag, and Redis can suffer outages. Hence idempotency, retries, DLQs/error handling, lag metrics, and fallback TTLs remain essential.

**Outbox does not deliver immediate strong consistency across all readers.** The DB commit → publish → consumer → cache invalidation lag still exists. Requests demanding immediate visibility of new data need consistency-checked read paths or cache bypasses.

## 12. Versions and Generations Supporting Isolation Boundaries

An envelope may store:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "value": {
    "name": "Mechanical Keyboard",
    "amountMinor": 1100000,
    "currency": "VND"
  }
}
~~~

`cacheContractVersion` distinguishes schemas/serializers; `sourceVersion` tracks an object's source state; `loadedAt` supports age calculations. Each serves a distinct role.

### 12.1. When `minVersion` Is Required

If a client just committed v42 and requires read-your-writes:

~~~text
cached = cache.get(key)
if cached.version >= requiredMinVersion AND validScope:
    return cached
else:
    read source guaranteed at least requiredMinVersion
~~~

If the read source is a lagging replica, a query right after commit may return v41. Never store v41 as valid for a v42 requirement. Route to primary, wait until the replica reaches the authoritative commit token, or error/wait within contract bounds. A single row's `sourceVersion` also does not prove a multi-row query came from one consistent snapshot.

### 12.2. Group Generations

For category pages:

~~~text
category-generation:tenant=17:id=42 -> 19
category-page:v4:t17:c42:g19:p0
~~~

A committed mutation alters membership → bump generation to 20; new readers query `g20`. Loaders predating the mutation writing `g19` pages do not affect `g20` readers **if all readers fetch the current generation accurately**. Yet lag between commit and bump, plus replicas lacking the mutation, can populate `g20` pages from stale snapshots. Under strict requirements, verify source progress rather than merely renaming keys.

### 12.3. Atomic Compare-and-Set

When multiple writers/loaders target **the same key**, check version/generation inside an atomic write (e.g., an appropriate Redis Lua script or store-native CAS). Unprotected `GET version` then `SET` races:

~~~text
Loader A GETs currentVersion=41
Loader B SETs version=42
Loader A SETs version=41   -> overwrites backward
~~~

**Limitation:** checking cached versions prevents regressing when a fresh entry exists, yet to stop loading an old snapshot into an **empty key**, loaders must still verify the source's minimum freshness level and active generation.

## 13. Reading from Replicas: Isolation Differs from Replication Lag

A read replica may execute `READ COMMITTED` transactions while not yet having applied the primary's latest commit. Separate two concepts:

1. **Transaction isolation on the replica:** defines which snapshot a transaction observes within data the replica has already replayed.
2. **Replication progress:** which primary commit position the replica has received/applied.

If the primary commits v42 while the replica sits at v41, raising isolation from RC to RR on the replica **does not make v42 appear**. RR can even pin the v41 snapshot longer across a transaction. For read-your-writes:

- Route reads to primary or an equivalently guaranteed source.
- Use `minVersion`/commit tokens and read replicas only once replayed to the target position.
- Wait with bounds, fall back, or fail per contract when replicas lag.
- Never negative-cache "0 rows" from an old replica as proof a just-created entity does not exist.

In PostgreSQL, verify replay/LSN and transaction snapshots on the **exact replica serving the read**; a "0-second lag" metric does not prove a specific write is visible everywhere yet.

## 14. Negative Caching and Transaction Isolation

A transaction reading 0 rows proves only "does not exist **in that transaction's snapshot**," not that the entity is absent from the system's latest state.

~~~text
T1 (RR) BEGIN, snapshot predates course 9999
T2 creates course 9999, COMMITs
T1 SELECTs course 9999 -> 0 rows in old snapshot
T1 writes NOT_FOUND sentinel with 60s TTL into Redis
New request -> 404 even though primary has course 9999
~~~

Reading from a replica that has not replayed a create likewise causes false 404s. Safe negative caching requires:

- Never creating `NOT_FOUND` from timeouts or source errors.
- Distinguishing "absent in old snapshot" from "confirmed absent by a sufficiently fresh source."
- Setting separate, typically shorter negative TTLs; invalidating on create/restore.
- When read-your-writes is required, querying primary or a source meeting the commit watermark before trusting empty results.
- Never caching a disguised `403` as a shared `404` sentinel.
- Guarding races between negative loaders and entity-creating transactions; post-commit eviction fails if the loader writes after evict.

## 15. Multi-Tier Caches and Transaction Boundaries

~~~text
Client -> API instance -> Caffeine L1 -> Redis L2 -> PostgreSQL
~~~

Each tier can hold a different version simultaneously:

| Tier | What It Might Hold | Controls Needed |
| --- | --- | --- |
| Caffeine L1, instance A | v41 from an earlier miss | TTL, invalidation fan-out, generation |
| Redis L2 | v42 refreshed post-commit | CAS, serializer, eviction/TTL |
| PostgreSQL primary | Committed v42 | Isolation/snapshot and commit |
| PostgreSQL replica | v41 lagging in replay | Progress/watermark, read routing |

Even when Redis holds v42, Caffeine L1 can still return v41; evicting Redis does not clear other instances' Caffeine. If L1 pulls v41 from stale Redis and resets TTL on `put`, age relative to the source gets masked. Propagate `loadedAt`, `sourceVersion`, or logical deadlines across tiers when freshness must stay bounded.

### 15.1. Eviction and TTL Do Not Fix Isolation Mismatches

- `expireAfterWrite` TTL limits age since **cache write time**, not source snapshot age.
- Memory eviction only forces misses without guaranteeing fresh source reads.
- Background refreshes inside an old RR transaction can repeatedly reload stale data.
- Stale-while-revalidate is unsuitable for authorization or billing decisions where stale data causes business errors.

When security requires immediate permission revocation, authorization must consult a current trusted mechanism rather than a short-TTL cache hit alone.

## 16. Designing a Two-Transaction Test Suite

To verify behavior, run **two independent DB sessions/connections** against a real cache provider in an integration environment. Never mock repositories and then claim the DB obeys expected isolation.

### 16.1. Setup Prerequisites

1. Run a real DB engine/version or container matching deployment configuration.
2. Seed fixture `product(id=735, version=41, amount_minor=1200000)`.
3. Clear relevant Redis/Caffeine keys so no leftover test entries remain.
4. Open separate connection A (reader) and connection B (writer); set isolation **before** tested statements run.
5. Coordinate via barriers/latches rather than `Thread.sleep` alone; log milestones `BEGIN/SELECT/UPDATE/COMMIT/SET/DEL`.
6. Enable metrics for DB query counts, cache hits/misses, served versions, and transaction aborts.
7. Every test case must define expected outcome **reading DB directly** and expected outcome **reading through cache**.

### 16.2. PostgreSQL: Verifying Isolation Level

On each connection:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SHOW transaction_isolation;
SELECT version, amount_minor
FROM product
WHERE id = 735;
-- Hold transaction open until next barrier.
~~~

In Java/JDBC, call `Connection.setTransactionIsolation(...)` before beginning the transaction; mind connection pooling, Spring propagation, and existing transactions. Never mutate isolation mid-transaction casually. In automated tests, obtain two distinct connections so they never accidentally share a transaction.

### 16.3. Test Case Matrix

| Case | Isolation / Path | Action Order | Expectation |
| --- | --- | --- | --- |
| RC direct read | T1 RC, T2 writer | T1 SELECT A; T2 commits B; T1 SELECTs again | PostgreSQL T1 sees B on second SELECT |
| RR direct read | T1 RR, T2 writer | T1 snapshot reads A; T2 commits B; T1 SELECTs again | T1 continues seeing A per snapshot |
| Serializable conflict | Two transactions read/write shared invariant | Force conflicting schedule | DB aborts one transaction; app retries full transaction |
| RC with cache hit | Cache holds A | T2 commits B, evict not yet arrived | GET can hit A; cache does not enforce freshness |
| RR stale fill | T1 reads A, paused | T2 commits B + evicts; T1 SETs A | Detected and A prevented from serving past SLO |
| Rollback after cache put | T1 puts B before commit | T2 hits B; T1 rolls back | Test catches leak; proper design never publishes B |
| After-commit invalidation | Writer commits normally | Listener evicts key | Evict happens post-commit; rollback emits no mutation |
| Listener crash | DB commits then process dies | Event unprocessed | Outbox/retry or TTL/validation behaves per contract |
| Negative cache from RR | T1 snapshot lacks ID | T2 creates + commits; T1 writes NOT_FOUND | No false 404 past SLO |
| Replica lag | Primary B, replica A | Cache miss loads from replica A | Does not publish A when request requires minVersion B |
| Two-tier cache | Redis v42, Caffeine v41 | GET on instance holding L1 | Stays within freshness SLO |
| Query phantom | RC/RR with `COUNT`/filter | Insert matching row between queries | Verify DB behavior; query caches need separate invalidation |
| Rollback after retry | Serializable attempt fails | Retry involves event/cache side effects | No duplicate writes or published rollback state |
| Batch invalidation | Many keys evicted together | Concurrent requests miss | Avoids stampedes overloading source |
| Failover | Primary/replica roles switch | Transactions and routing change | No miscomputed versions/LSNs; controlled fallback |

### 16.4. Most Critical Timeline: Stale Fill

~~~text
T0: DB primary=version 41, Redis MISS.
T1: Reader R starts RR transaction, SELECTs v41.
T2: Pause R right before cache.put.
T3: Writer W UPDATEs v42 and COMMITs.
T4: Redis invalidation of product:735 finishes.
T5: Release R; R attempts to put v41 into cache.
T6: GET from new request requiring version >= 42.

Assert: never return v41 at T6.
If v41 is returned: classify as a publish/freshness policy bug,
do not blame the DB since R validly read v41 in its snapshot.
~~~

Repeat across Caffeine L1, Redis L2, and versioned keys. With generations, verify R writes only to `g19` while fresh readers query `g20`; with CAS, verify the **empty-key** post-evict case too.

## 17. Observability and Alerting

| Metric | What It Measures | Question |
| --- | --- | --- |
| `cache_hit_total` / `cache_miss_total` | Hits/misses by cache name and tier | Is caching genuinely reducing DB load? |
| `cache_served_source_version` (sampled) | Entry version returned to requests | Are versions below `minVersion` served? |
| `stale_response_age_seconds` | Observed staleness vs. source/token | Are freshness SLOs breached? |
| `stale_fill_rejected_total` | Loaders blocked due to old version/generation | Are post-invalidation races frequent? |
| `invalidation_lag_seconds` | Commit → evict/current generation | Are events arriving late? |
| `transaction_abort_total` | Serialization failures/deadlocks | Are retries under control? |
| `transaction_duration_seconds` | Open transaction lifetime | Are RR snapshots held too long? |
| `negative_cache_false_hit_total` | NOT_FOUND disproved after create | Are false 404s lingering? |
| `replica_progress_lag` | Position/time lag per replica | Are fills coming from insufficiently fresh sources? |
| `source_reads_total` and DB QPS | Origin read load, primary fallbacks | Do cache misses overload the DB? |
| `cache_eviction_total` / RAM | Capacity pressure | Do TTLs/versions/generations inflate working set? |
| API p95/p99 and error rate | User-facing impact | Does tighter consistency push latency past SLO? |

Metric names are illustrative. Never put full cache keys, user IDs, tokens, or event IDs into high-cardinality labels; use access-controlled traces/logs when investigating a specific request and its source version.

### 17.1. SLOs Must Bind to Actual Transactions

Illustrative definitions:

- Public metadata: eventual consistency permitted, alert if stale > 30 seconds, measured on **returned responses**.
- Just-updated user: requests carrying the write's `minVersion` must receive that version or newer, or error per contract; **never return an older version**.
- Just-revoked permissions: decisions must consult a sufficiently current source/check, never serving stale positive authorization caches.
- Operations retried after serialization failure: never emit duplicate side effects from a rolled-back attempt.

Numbers are illustrative; actual stale budgets must be agreed with the business, then measured across DB + cache + network rather than guessed from TTLs.

## 18. Scenario Exercise

An online learning platform uses PostgreSQL primary with default `READ COMMITTED`, long reports with `REPEATABLE READ`, Redis L2, and Caffeine L1 across 8 Spring Boot instances.

- `GET /courses/{id}` uses `@Cacheable` and caches metadata for 5 minutes.
- `GET /courses?category=42` caches a page with a 1-minute TTL.
- `POST /courses/{id}/publish` switches status `DRAFT → PUBLIC` in a DB transaction.
- After commit, the service emits events to evict object and page caches.
- The user who just published expects to see `PUBLIC` immediately on the next GET.

An RR report started before publish and read `DRAFT`. After publish commits and Redis evicts, the RR report finishes late and writes `DRAFT` into Redis as a fresh value. Meanwhile, one Caffeine instance missed the event and still holds `DRAFT`.

**Requirements:**

1. Why was the RR report allowed to see `DRAFT` after the primary already committed `PUBLIC`?
2. Why did writing that `DRAFT` into Redis break new requests' experience?
3. Does adding `@Transactional(isolation=SERIALIZABLE)` to the read method solve it?
4. Design publish and invalidation flows covering DB rollback or process crash after commit.
5. Where do you protect `sourceVersion`/generation to stop old loaders from setting stale values?
6. How can the category 42 page cache go wrong once a course newly becomes `PUBLIC`?
7. How must a Caffeine L1 that missed an invalidation self-repair?
8. Propose one barrier-controlled race test and at least five metrics proving read-your-writes.

### 18.1. Solution Hints

**1.** RR reads from a snapshot created prior to publish; that is valid PostgreSQL behavior for a transaction reading an older snapshot.

**2.** Shared Redis does not belong to the report's snapshot. It serves new requests too, so `DRAFT` written after commit creates stale hits lasting up to TTL expiry.

**3.** No. DB `SERIALIZABLE` does not coordinate Redis/cache operations, and can also trigger serialization failures needing retries. You must change cache-publish/fencing policies or read sufficiently fresh sources.

**4.** Commit source before invalidating; use `AFTER_COMMIT` when in-process limits are acceptable, or transactional outbox for durable emission intent. Consumers are idempotent with retries, lag metrics, and fallback TTLs.

**5.** Loaders must know the corresponding source version/`minVersion` or generation; if holding an old snapshot, never write into the active namespace. Use atomic CAS/fencing for shared keys, and handle empty keys post-evict.

**6.** The page may omit the newly `PUBLIC` course or have wrong sorting/total count, even if that page did not contain the course before. Use group invalidation/generations for dependent queries/pages.

**7.** Event fan-out, generation resync on reconnect, and appropriate L1 TTLs; never assume Redis evict clears instances' local caches.

**8.** Pause RR reader after fetching `DRAFT`, publish/commit and evict, let reader SET, then issue GET requiring `minVersion` `PUBLIC`. Measure stale-fill rejections, `sourceVersion` lag, commit-to-invalidation lag, RYW violations, per-tier cache hit/miss, DB QPS, L1 propagation, and p95/p99.

## 19. Transaction and Cache Review Checklist

~~~text
What are the real DB engine/version and transaction isolation?
At which statement is the DB snapshot established?
Do SQL reads hit primary or which replica?
Does the endpoint require eventual, read-your-writes, or strong consistency?
Are cache hits used inside transactions requiring one coherent snapshot?
Do cache keys include tenant, permissions, locale, filters, and contract version?
Do cache values carry sourceVersion/generation/loadedAt where needed?
Can cache writes happen before DB commit or after rollback?
Have Spring proxy/ordering/propagation and CacheManager been verified?
By what mechanism are cache puts/evicts deferred after commit, if any?
Can invalidation events be lost post-commit? Is outbox/retry present?
Can loaders holding old snapshots SET after evict?
Does CAS/fencing block regressions even when the cache key is empty?
Do readers with minVersion tokens bypass stale caches?
Do queries/pages have appropriate membership/count/sort invalidation?
Can negative caches publish 404 from old snapshots/replicas?
Do L1 Caffeine/L2 Redis have proper propagation/resync and TTLs?
If SERIALIZABLE aborts, does the full transaction retry safely?
Are there side effects from rolled-back attempts that must be deduplicated?
Have two DB connections, barriers, rollbacks, stale fills, and replica lag been tested?
Do metrics track transaction aborts, version lag, staleness, source QPS, and p95/p99?
~~~

**Remember:** Database isolation levels govern **what one transaction sees inside the database**, without automatically coordinating Redis, Caffeine, or requests outside the transaction. Cache paths can expose uncommitted data, retain stale versions after commit, or load old snapshots with fresh TTLs even when the database behaves completely properly. To test and guarantee behavior, **separate DB isolation tests from cache tests**, control put/evict timing, apply versions/generations where needed, handle rollbacks/outboxes, and verify read-your-writes with deliberate concurrent tests.
