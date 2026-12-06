# Race Between Two Updates on the Same Key

## 1. Context: Two Operations Modifying One Piece of Data—Which Cache Wins?

In the **Data Consistency** chapter of the **DATA_CACHING** module, a tricky scenario occurs when **two updates to the same data key happen nearly simultaneously**. Each operation can succeed at different times in the database, Redis, and Caffeine. The final value users observe does not necessarily match the latest state of the source of truth.

For example, product `P123` in tenant `42` has an initial price of 100,000 VND. Two administrators submit requests at the same time:

- **Writer A** wants to change the price to **110,000 VND**.
- **Writer B** wants to change the price to **120,000 VND**.

If B finishes writing to the database after A, the final price in the database may be 120,000 VND. However, A gets delayed when updating Redis, and then writes 110,000 VND **after** B. The cache then holds an older version than the database even though both cache writes reported success.

In DATA_CACHING, the goal is not merely raising hit ratios and reducing origin load, but also controlling **correctness, freshness, and capacity**. These concerns touch cache keys, TTL, eviction, invalidation, stampede protection, Caffeine, Redis, and Spring Cache, yet no single tool eliminates every race condition automatically.

After this lesson, you can:

1. Distinguish **lost updates in the database**, **stale overwrites in the cache**, and **read–invalidate–put races**.
2. Define update ordering using a trusted **revision/version**, rather than relying on request speed or client timestamps.
3. Practice **optimistic locking**, conditional cache updates, post-commit invalidation, and handling out-of-order events.
4. Understand the limits of atomic operations within **one JVM**, one Redis instance, or one DB transaction compared to **cross-system** consistency.
5. Design deterministic concurrency tests and observe cases where stale values return to the cache.
6. Choose guarantee levels suited for **display prices, checkout prices, inventory, and less sensitive data**.

## 2. Four Concepts That Must Be Separated

A same-key race can emerge across multiple layers. Let `K = product:tenant:42:P123` be the logical cache key.

| Phenomenon | Where it occurs | Example | Primary mitigation |
| --- | --- | --- | --- |
| **Lost update** | Database / source of truth | A and B both read version 10; B's write silently overwrites A's result without conflict detection | Optimistic lock, compare-and-set, transactions, or per-key write serialization |
| **Stale cache overwrite** | Redis / Caffeine / cache values | DB is already at version 12, yet a version 11 cache fill arrives late and overwrites version 12 | Revision-based conditional publish, fencing, or versioned keys |
| **Read–invalidate–put** | Read path and invalidation path | Loader reads version 11, writer commits 12 and evicts, loader 11 refills after eviction | Revision watermark/epoch, conditional publish, versioned keys, or explicit stale bounds |
| **Out-of-order events** | Broker / consumer / cache updates | Event version 12 applies before event version 11 | Idempotency, version checks, per-aggregate keys, and ordering handling |

**Do not equate the last event to finish with the newest data.** When a request returns HTTP 200, when the DB commits, when an event is published, and when Redis `SET` completes are four separate points in time.

A **cache hit** does not guarantee data freshness; an unexpired TTL also does not ensure the value matches the latest revision. Conversely, cache misses/evictions can happen even when the database hasn't changed at all.

### 2.1. What Counts as "Two Updates"?

In real systems, two writers might be:

- Two HTTP requests editing the same product or configuration.
- A price-update API and a scheduled price-import job.
- Two consumers processing events for the same entity on two pods.
- A cache-fill request from the database and a concurrent cache refresh job.
- An inventory adjustment request and a worker retrying an older operation.

Explicitly identify the **unit of contention**: same product ID, same tenant + product ID, same price segment, or a search result depending on many products? The logical key must include every dimension that changes the data; if the key is wrong, any downstream concurrency control may safeguard the wrong slice of data.

## 3. Timeline 1: Database Is Right, Redis Is Wrong Due to Late Cache Update

Suppose the DB uses transactions to determine commit order. A commits version 11 first, B commits version 12 second. Both writers proactively update Redis with an unconditional `SET`.

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant R as Redis
    A->>D: COMMIT price=110000, version=11
    Note over A: Delayed before Redis SET
    B->>D: COMMIT price=120000, version=12
    B->>R: SET K = (v12, 120000)
    R-->>B: OK
    A->>R: SET K = (v11, 110000)
    R-->>A: OK
    Note over R: Cache holds v11, database holds v12
~~~

Both Redis `SET` commands **can be individually atomic**, yet the order Redis receives commands does not reflect database commit order. The last `SET` wins in storage; it can be the **business-older** value.

This is a critical example: **atomic write does not mean latest-value correctness**. To retain the newest version, supply valid ordering metadata and **check conditions at write time**, rather than hoping the newer request arrives last.

### 3.1. Why Can't Client Timestamps Solve This?

Suppose A sends a request at 09:00:00, and B sends at 09:00:01. Request A can commit before or after B depending on locks, retries, and processing time. Machine clocks drift, timestamps lack sufficient resolution, and old events can replay.

Therefore:

- **Request start time** is not commit order.
- **Response return time** is not commit order.
- **Client-supplied payload timestamps** are not reliable revisions.
- Server timestamps help measure latency, yet should not be treated as the sole update order unless the system has proper guarantees.

A **monotonically increasing revision managed by the source of truth** is usually much better for identifying which copy is newer for **the same aggregate**.

## 4. Timeline 2: Lost Update Happening Right in the Database

Before discussing caches, prevent lost updates at the source.

Suppose inventory has `available = 10`, version 7. Two concurrent sales requests arrive:

~~~text
Writer A reads: available=10, version=7
Writer B reads: available=10, version=7
A computes 10-2 = 8
B computes 10-3 = 7
A writes available=8
B writes available=7
Final DB result = 7, yet two sales totaling 5 units happened.
Arithmetically right result must be 5 if both transactions are valid.
~~~

If the system uses "read–modify in app–overwrite" without conflict detection, one operation's effect can be lost. **Cache invalidation cannot fix a database that already holds the wrong result.**

### 4.1. Version-Based Compare-and-Update

A SQL **optimistic compare-and-set** pattern:

~~~sql
UPDATE inventory
SET available = :newAvailable,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND version = :expectedVersion;
~~~

If A updates the row at version 7 and succeeds, the database increments to version 8. B also passes expectedVersion 7, so its update **matches zero rows** (assuming A committed and no other isolation mechanism caused a different failure). When affected row count ≠ 1, the app reports a conflict or re-reads and recomputes per business rules.

**Do not retry by blindly re-writing `newAvailable=7`** computed from the old version, as that recreates the bug. For inventory deductions, you may need an atomic database update using delta and non-negative conditions:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

When run within an appropriate RDBMS/transaction, row arithmetic is concurrency-controlled by the database; the application must inspect affected row count, define out-of-stock handling, and enforce idempotency on order retries. Do not treat this SQL snippet as replacing the full payment/order transaction.

### 4.2. Pessimistic Locking vs. Optimistic Locking

| Approach | Idea | When appropriate | Things to watch |
| --- | --- | --- | --- |
| Optimistic version | Write only if version still matches | Read-heavy, relatively low contention | Catch conflicts, conditional retry, never write values computed from old data |
| Row lock / `SELECT ... FOR UPDATE` | Serialize writers contending on the same row | High contention, short operations | Lock waits, deadlocks, timeouts, long transactions |
| Atomic SQL update | Perform conditional arithmetic directly on the row | Counters, inventory, simple state transitions | Verify invariants and other side effects |
| Per-key queue/partition | Route writers for the same entity to one logical processing stream | Events serializable per aggregate | Queue backlogs, replays, consumer failover, ensuring DB still stays correct |

Database isolation levels also affect how conflicts surface. Do not assume `@Transactional` with default isolation blocks every lost update; understand your actual queries and update statements.

## 5. Define Invariants Before Choosing Techniques

When two writers exist, write down what the system must preserve:

1. **DB is the source of truth.** Final state must obey transactions and business invariants.
2. **Versions are meaningful per aggregate.** For example, version 12 of `P123` is newer than version 11 of `P123`; do not compare versions across different products.
3. **Never publish uncommitted data** into a shared cache where it could be read as confirmed.
4. **Never let cache regress violating policy.** If cache already holds version 12, a late version 11 update must not replace version 12.
5. **Handle empty keys.** If a key expired/evicted or was just `DEL`ed, seeing no current version **does not** prove an old snapshot is allowed to fill.
6. **Clear retry semantics.** Retries must distinguish a duplicate submission of one request from two valid business changes.
7. **Measurable staleness bounds.** For display data permitted to be stale, set a budget; for decisions tolerating zero staleness, verify the source of truth at decision time.

A desirable invariant for a **continuously existing cache entry** is: once a newer version is seen, old updates cannot move the entry backward. Yet if the entry vanishes between comparisons, protection **outside the entry itself** is required. Therefore correctness cannot be proved solely by "comparing against the value currently in cache."

## 6. Write Source First, Publish Cache After Commit

A safer pattern than "write cache then write DB" is:

~~~text
1. Validate request and write permissions.
2. Open DB transaction.
3. Check version/conflicts; write business data.
4. Write outbox record in the same transaction if reliable events are needed.
5. COMMIT succeeds.
6. After commit: consumer invalidates or publishes value with revision check.
7. Next request loads committed snapshot per freshness policy.
~~~

Even so, **code ordering alone is not enough**: writer A commits before B, yet A's consumer can process the event after B, as in our initial timeline. Thus step 6 must tolerate **delayed and out-of-order events**.

### 6.1. Why Is Writing Cache Before DB Dangerous?

If an app puts a new price into Redis before the transaction commits, other readers can receive an **unconfirmed** price. The DB transaction can roll back, leaving the cache holding a version that never existed at the source of truth.

### 6.2. Why Do Post-Commit Callbacks Still Have a Gap?

With an after-commit callback, the DB can commit successfully yet the process crashes before emitting the event. The system misses invalidation. A **transactional outbox** records the DB update and emission intent inside the same transaction; a relay dispatches later with retries. Outbox improves delivery durability, **without automatically imposing proper apply order across all caches**.

### 6.3. Transactional Outbox for the Same Key

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant O as Outbox
    participant E as Broker/consumer
    participant C as Cache
    A->>D: Update P123 to revision 11 in transaction A
    A->>O: Write event v11 in same transaction A
    A->>D: COMMIT transaction A
    B->>D: Update P123 to revision 12 in transaction B
    B->>O: Write event v12 in same transaction B
    B->>D: COMMIT transaction B
    E->>C: Event v12 processed first
    E->>C: Event v11 arrives late
    Note over C: Consumer must not publish v11 over v12
~~~

The outbox should supply trusted `eventId`, `aggregateId`, `tenantId`, and `aggregateRevision`. If per-aggregate ordering is desired, partition/route by the right key; even then, retries and multiple consumer paths still require version checks since some systems redeliver or reorder events after errors.

## 7. Cache-Aside: Two Writers and Two Common Races

In cache-aside, reads typically run `get cache → miss → load DB → put`, while writes run `update DB → evict cache`. Deleting the cache after each commit seems sufficient, yet it isn't.

### 7.1. Two Writers Both Evicting

Suppose:

~~~text
A commits v11 -> DEL(K)
B commits v12 -> DEL(K)
Request after both DELs -> miss -> reads v12 -> put(K,v12)
~~~

Without concurrent load requests interleaving, this can work. Repeated `DEL`s are generally idempotent. Yet any earlier in-flight load request can still write an old value back into the cache **after** the last delete.

### 7.2. Read–Invalidate–Put: A Loader Started Before the Writer

~~~mermaid
sequenceDiagram
    participant R as Read request
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET(K) -> miss
    R->>D: SELECT P123
    D-->>R: snapshot v11
    W->>D: Commit v12
    W->>C: DEL(K)
    R->>C: PUT(K, snapshot v11)
    Note over C: Cache v11 remains after v12 eviction
~~~

**Evicting "at the right time" does not mean all loaders have stopped running.** That is why "delayed double delete" is only a probabilistic mitigation under certain conditions, not a correctness proof when loaders run slower than expected or events arrive late.

### 7.3. Do Not Lump Both Problems Behind an Arbitrary Distributed Lock

A lock around `cache.get` and `cache.put` in JVM A does not protect a writer in JVM B. A distributed lock can coordinate the same key, yet requires timeouts, leases, process-crash handling, and—most importantly—**fencing** so an old writer cannot write after its lease expires.

If conflicts can be resolved with revisions/conditional publishing, that approach is usually easier to verify than locking the entire read path for long durations.

## 8. Two Main Ways to Protect Cache: Invalidate or Conditional Update

| Approach | Logic | Pros | Risks / limitations |
| --- | --- | --- | --- |
| **Post-commit evict** | Every update deletes cache; next request reloads | Simple, no payload copying in events | Old loader can put back; concurrent misses and delayed invalidation |
| **Publish value with version check** | Write snapshot only if revision is not below acceptance rule | Prevents old event overwriting new entry; cuts cold misses | Expired/evicted entries lose version history; version comparison must be atomic |
| **Versioned keys** | Key embeds revision or epoch, e.g. `product:P123:v12` | Request needing v12 won't look up v11 | Must obtain trusted current revision; old keys need TTL/cleanup |
| **Watermark/fencing** | Track minimum publishable version independent of cached value | Blocks stale-version loaders even after eviction | Must guarantee watermark lifecycle and atomicity; events can arrive late |
| **Bypass cache at decision point** | Read/check inside transaction from source of truth | Fits high-correctness requirements | More expensive; requires origin sizing and proper transactions |

These options are not mutually exclusive. For instance, product descriptions use **evict + TTL**; an event-driven cache uses **revision checks**; and order price confirmation still checks the DB transaction.

### 8.1. Do Not Turn Redis Write Order into Business Order

Redis executes individual commands in the order it receives and processes them. Yet if A and B run on different machines, **arrival order at Redis is not DB commit order**. To tell whether v11 or v12 is newer, attach revisions from the data source and enforce comparison rules on write.

### 8.2. When to Use Versioned Keys?

If an entity has revision 12, you can structure:

~~~text
metadata:tenant:42:P123 -> currentRevision=12
product:tenant:42:P123:revision:12 -> snapshot v12
~~~

A request must know `currentRevision=12` before looking up the data key. When metadata is managed consistently per policy, a v11 loader can only populate `...revision:11`, never overwriting `...revision:12`. Yet if the revision metadata itself is stale in L1, requests can still read v11. **Versioned keys merely move the correctness point to determining the current revision.**

## 9. Redis: Conditional Updates Must Be Atomic at the Store

The hypothetical layout below illustrates a Redis hash with two fields:

~~~text
product:42:P123
  version: "12"
  payload: "{...snapshot version 12...}"
~~~

If a consumer runs `HGET version` and then, in a second round trip, runs `HSET payload`, another writer can interleave between them and defeat the check.

### 9.1. Illustrative Lua Script for Single-Key Compare-and-Update

Redis supports atomic server-side script execution for operations on a single Redis instance/slot. Below is an **illustrative example** for non-negative integer versions small enough for Lua `tonumber` to compare accurately, with application-validated payloads:

~~~lua
-- KEYS[1] = cache hash key
-- ARGV[1] = incoming revision, non-negative integer < 2^53
-- ARGV[2] = serialized immutable snapshot
-- ARGV[3] = TTL in seconds, positive integer
local key = KEYS[1]
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if incoming == nil or ttl == nil or ttl <= 0 then
  return redis.error_reply("invalid version or TTL")
end

local currentRaw = redis.call("HGET", key, "version")
if currentRaw then
  local current = tonumber(currentRaw)
  if current == nil then
    return redis.error_reply("corrupt cached version")
  end
  if incoming < current then
    return 0  -- reject older snapshot
  elseif incoming == current then
    return 2  -- already at same revision; do not reset TTL
  end
end

redis.call("HSET", key, "version", ARGV[1], "payload", ARGV[2])
redis.call("EXPIRE", key, ttl)
return 1  -- accepted newer snapshot
~~~

Return codes:

- `0`: snapshot is older than existing entry, **rejected**.
- `1`: snapshot has higher revision or entry was absent; wrote payload + version with expiration.
- `2`: same revision already exists; skipped and **did not** extend TTL; if payloads at the same revision ever differ, investigate an upstream bug.

**Important constraint:** the script compares only against the **currently existing entry**. If the entry was `DEL`ed, hit TTL, or got evicted, an old version can be accepted as a "new entry" since `currentRaw` is absent. Thus this script **does not completely solve the read–invalidate–put race**. To guard empty entries, you need a reliable watermark/epoch external to the value coordinated atomically with publishing, or versioned keys with a valid `currentRevision` source.

Additionally:

- In Redis Cluster, keys touched by one script must share the same hash slot where multi-key rules apply. The example above touches only one key.
- Redis Lua `tonumber` typically uses floating-point numbers with finite precision. For 64-bit revisions exceeding the exact integer range, **do not use numeric comparison as shown here**; choose an exact integer encoding/comparison or another verified atomic mechanism.
- Test the script under wrong key types, `DEL`eted keys, TTL expirations, retries/duplicate versions, failovers, and Redis unavailability.
- An atomic Redis script **does not** create an atomic transaction with the database.

### 9.2. When the Watermark Must Outlive the Cache Value

Idea:

~~~text
cache-value:tenant:42:P123       -> has TTL, evictable
minimum-revision:tenant:42:P123  -> latest known revision watermark
~~~

After the DB commits v12, a reliable mechanism updates the watermark to at least 12. Before putting a snapshot, the application **checks the watermark and publishes in an appropriate atomic operation**: if snapshot version 11 < watermark 12, reject.

However, a "watermark" protects only if:

1. It **does not vanish before** old loaders can still write, or a way exists to recover source revision when missing.
2. The watermark cannot be regressed by an old event.
3. Watermark check and value write have strong enough atomicity; splitting across two network requests leaves a race window.
4. The delay from commit event → watermark update fits an acceptable window or is protected by another source mechanism.
5. If watermark and payload live in different stores, sync/transaction limits are stated explicitly.

Do not call a short-TTL Redis key a **durable fencing token** merely because it holds a version number. Upon Redis restarts/data loss or key eviction, stale-writer blocking must be re-evaluated.

## 10. Caffeine: Atomicity in One JVM Is Not Cluster-Wide Consistency

With Caffeine, you can use `asMap().compute(...)` to replace values **per key within one instance** based on version, rather than fetching, comparing, and putting separately.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductSnapshot(String id, long version, long priceMinor) {}

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

void applyIfNewer(String key, ProductSnapshot incoming) {
    cache.asMap().compute(key, (k, current) -> {
        if (current == null) return incoming;
        return incoming.version() > current.version()
            ? incoming
            : current;
    });
}
~~~

This illustrates map-level updating; the `record` holds immutable values. `compute` executes per-key read/replace atomically within the map, avoiding races between `getIfPresent` and `put` **inside the same Caffeine instance**.

**Code limitations:**

- If the entry was evicted or expired, `current == null` and an old snapshot can be inserted. You still need epochs/watermarks or source checks to stop stale fills when empty.
- A cache on instance A does not coordinate with instance B. Two JVMs can hold two different versions.
- Do not make database, network, or slow/recursive cache calls inside `compute`; keep the function short without hard-to-repeat side effects.
- `expireAfterWrite` bounds entry lifetime per provider; it is unsynchronized with source deadlines if the snapshot was loaded from a stale Redis copy.

### 10.1. Multiple Tiers: A Right Value in Redis Can Still Be Wrong in Caffeine

~~~text
DB v12
Redis L2 v12 (already updated)
Caffeine instance A: v11 (missed invalidation)
Caffeine instance B: v12
~~~

Requests hitting instance A can hit L1 v11 and **never ask Redis**, even though Redis is right. To stop serving v11, you need:

- Invalidation/update fan-out to all Caffeine instances; or
- Checking active revision/epoch per policy; or
- L1 TTL short enough for the freshness budget **if business allows**; or
- No L1 on decision paths requiring strong consistency.

If using a competing consumer group, an event may reach only one pod, **not broadcast to every Caffeine L1**. Event distribution topology must be designed accordingly.

## 11. Spring Cache: Annotations Do Not Guarantee Update Ordering

In Spring Boot, `@Cacheable` abstracts lookups and `@CachePut` writes results to the cache when a method runs through a proxy. No annotation automatically knows "version 12 is newer than version 11" when two calls complete out of order.

### 11.1. Dangerous Scenario with `@CachePut`

~~~java
@CachePut(
    cacheNames = "products",
    key = "'v3:tenant:' + #tenantId + ':product:' + #productId"
)
public ProductSnapshot updateAndReturn(
    String tenantId, String productId, PriceCommand command
) {
    // Body performs DB update and returns snapshot.
    return performUpdateAndReadSnapshot(tenantId, productId, command);
}
~~~

Two calls to the same key can interleave:

1. A updates DB, gets snapshot version 11, hasn't reached Spring's cache write step yet.
2. B updates DB, gets version 12, and Spring writes version 12.
3. A completes interception later and **overwrites the cache with version 11**.

This race pattern occurs when providers write unconditionally; exact ordering also depends on transaction interceptor setup and how the method is invoked. **Adding `@Transactional` to the body does not automatically serialize cache writes across requests by version.**

A more controllable design:

- Command methods **update DB with optimistic/pessimistic concurrency**.
- After commit, emit an event/outbox containing the committed revision.
- Consumers **evict** or **publish with atomic revision comparison** into the cache.
- Query methods use `@Cacheable` to load committed snapshots with properly scoped keys.

If opting for evict-only and lazy reload, you must still tolerate or prevent the **read–invalidate–put race** per freshness constraints.

### 11.2. Spring JPA Optimistic Version: Scoped Example

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
class ProductEntity {
    @Id
    private String id;

    @Version
    private long version;

    private BigDecimal price;

    // Constructors, getters, setters, and domain invariants.
}
~~~

A JPA entity with `@Version` helps the ORM detect conflicting updates on the same entity via optimistic locking during write/flush/commit. In the service:

~~~java
@Transactional
public void changePrice(String id, BigDecimal newPrice) {
    ProductEntity product = repository.findById(id).orElseThrow();
    product.setPrice(newPrice);
    // Dirty checking/flush/commit can detect version conflicts.
    // Invalidation events must follow COMMITTED changes, never emit early.
}
~~~

This is a skeleton for a simple model, omitting `tenantId`, authorization, repository, validation, outbox, and pricing rules. Conflict exceptions can be thrown at flush or commit, so never assume reaching the end of the method body means the transaction succeeded. Transaction rollback must undo both data changes and outbox records inside the transaction.

**Crucial point:** JPA `@Version` protects **DB entity updates**, not automatically Redis or Caffeine. You must propagate the revision into cache snapshots/events and enforce suitable policies at the cache tier.

### 11.3. `@CacheEvict` and Commit Timing

`@CacheEvict` can evict before or after method invocation via options, yet **eviction timing relative to DB commit** depends on interceptors, transactions, and the actual cache manager. If eviction runs before commit, a missing request can load the un-updated DB state and populate the cache.

For critical cross-service update flows, **post-commit transactional outbox/CDC** is usually easier to prove than relying solely on an annotation. Outbox itself does not eliminate read–invalidate–put races, so staleness/conditional-publish policies remain necessary.

## 12. Two Events for the Same Key: Duplicates, Reordering, Retries, and Idempotency

A distributed system can deliver events multiple times or deliver v12 before v11:

~~~text
Event E11: ProductPriceChanged(P123, revision=11, price=110000)
Event E12: ProductPriceChanged(P123, revision=12, price=120000)

DB commit order: E11 -> E12
Consumer processing order: E12 -> E11 -> E11 (duplicate retry)
~~~

If the consumer updates the cache payload unconditionally, the final state is v11. If it only evicts, repeated deletes may be content-safe yet trigger extra misses, and old loaders can still refill. Choices needed:

1. Events carry the source of truth's **aggregate revision**, not only timestamps.
2. **Idempotent consumers:** duplicate events cause no wrong side effects or infinite TTL extensions.
3. **Conditional updates:** old events cannot write lower versions into the store.
4. **Per-aggregate partition routing** to increase ordered processing likelihood, without treating broker order as a cross-DB/cache guarantee.
5. **Outbox retries and DLQ** so events are not silently lost; failed events need replay/reconciliation.
6. **Guard mechanisms when entries are empty**, if policy forbids stale events repopulating after eviction.

### 12.1. Distinguishing Event ID from Revision

- `eventId` identifies **a single change occurrence** for tracing/dedup.
- `aggregateRevision` identifies **state ordering** of an aggregate.
- `traceId` links logs across services, not a revision.
- `occurredAt` helps measure elapsed time, not a substitute for revision comparison across multiple clocks.

Two events with different IDs yet identical revision and differing payloads indicate a contract bug or unclear aggregate modeling; do not blindly apply "last event wins" when data conflicts.

### 12.2. Client Write Retries

If a payment request commits in the DB yet the HTTP response is lost, the client may resend. If the system treats the retry as a new operation, `available` or balance can be deducted twice even if the cache holds the right version.

**Command idempotency keys** must bind to the business transaction and be persisted with suitable durability, distinct from event deduplication. Do not use a cache as the sole durable source confirming "command already processed" in critical operations.

## 13. Distributed Locks, Leases, and Fencing: When a Lock Is Still Not Enough

Suppose A acquires a distributed lock for `P123` with a 5-second lease, then pauses for 10 seconds. The lease expires; B acquires a new lock and updates DB and cache. A wakes up, still holding old results, and sends `SET`.

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant L as Lock service
    participant B as Writer B
    participant C as Cache
    A->>L: Acquire lease for K
    L-->>A: lease token=41
    Note over A: Pause longer than lease
    B->>L: Acquire lease after expiration
    L-->>B: lease token=42
    B->>C: Write snapshot v12, token=42
    Note over B,C: Writer B completes
    A->>C: Write snapshot v11, token=41
    Note over C: Without token checks, A overwrites fresh data
~~~

**Locks help only when components actually honor the lock and lease validity.** A **monotonically increasing fencing token** lets the write store reject writers bearing old tokens, provided the write point checks tokens atomically. Lease tokens 41/42 protect nothing if Redis/the database accepts every request unchecked.

Specifically:

- Local `synchronized`/`ReentrantLock` does not protect other pods.
- Redis `SET NX PX` implements lease acquisition, yet does not automatically stop stale writers whose leases expired.
- Holding locks across long I/O raises latency and creates deadlock/timeout risks.
- Evaluate whether **DB optimistic versioning and revision-based cache CAS** suffice before adding complex distributed locks.

For money, inventory, or transaction states, the source of truth must enforce concurrency independently of caches and cache locks.

## 14. TTL, Invalidation, and Cache Stampede in Same-Key Races

Some teams pick a 1-second TTL to "never be wrong for long." Yet TTL only **limits how long a cache entry may be reused under policy**—it neither blocks stale writes after commit nor guarantees seeing new versions immediately.

### 14.1. Two-Tier TTLs Can Extend Snapshot Age

~~~text
10:00:00 Redis L2 loads snapshot v11, TTL 120s.
10:01:59 Caffeine L1 misses, loads v11 from Redis.
10:02:00 Redis L2 expires.
10:02:14 Caffeine L1 finally expires its 15s TTL.
~~~

If L1 grants a full fresh TTL without checking `sourceReadAt`/`freshUntil`, a snapshot can outlive the source freshness budget. Values carrying a **revision and absolute deadline** prevent upper tiers from unintentionally extending stale copy lifetimes:

~~~text
remaining = sourceFreshUntil - now
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0: do not cache or serve as fresh
~~~

Deadlines must come from trusted metadata with clock-skew control; if decisions require stricter freshness than a stale bound, still read/verify the source of truth.

### 14.2. Concurrent Misses After Eviction: Stampede Protection Does Not Replace Stale Protection

When a hot key is evicted, 1,000 requests may miss together and query the DB. **Single-flight** coalesces loads for the same key within a JVM; Caffeine `Cache.get(key, mappingFunction)` coordinates computation per key inside one instance. Yet single-flight **does not guarantee** the loaded snapshot has the newest revision after a transaction, nor does it coalesce loads across a cluster.

Coordinated strategy:

- Single-flight or bounded per-key loading.
- Version validation before publishing when freshness requirements are high.
- Jitter to avoid simultaneous TTL expirations, **never adding jitter past hard freshness budgets**.
- Retries/backoff/circuit breakers when Redis or DB is overloaded.
- Controlled eviction or refresh after commit instead of wiping the entire cache unnecessarily.
- Negative caching only for confirmed "not found" results; timeout errors are not `notFound`.

## 15. Deterministic Ordering Tests: Reproduce Races Instead of Hoping

Tests that merely launch two threads "at the same time" and sleep do not reliably catch bugs because scheduling is random and timing depends on the machine. Use **latches/barriers** to force exact interleavings.

### 15.1. Stale Overwrite Test Between Two Writers

~~~text
Precondition: DB and cache both at version 10.
1. A commits version 11, prepares to publish cache v11, pauses before write step.
2. B commits version 12, finishes publishing cache v12.
3. Release A so it tries to publish cache v11.
4. Assert: cache does not end up at v11 if contract forbids regression.
5. Assert: DB remains at v12, no uncommitted payloads.
~~~

This test **will fail** with unconditional `SET` under that timeline, and **can pass** with revision-based compare-and-update while the v12 entry still exists.

### 15.2. Read–Invalidate–Put Test (Mandatory Separate Case)

~~~text
Precondition: DB version 11, cache miss.
1. Reader R reads snapshot v11 from DB.
2. R is held before cache.put.
3. Writer W commits version 12, consumer evicts K.
4. R resumes and attempts to put v11.
5. Read K via a new request.
6. Assert: outcome complies with stale policy; if non-regression is required,
   v11 must be rejected via watermark/versioned key/source check.
~~~

**Key checkpoint:** if you only compare against the `existing cache entry`, this test can fail because after eviction there is no version left to compare against.

### 15.3. Database Lost-Update Test

~~~text
1. A and B both read available=10, version=7.
2. A intends to deduct 2, B intends to deduct 3.
3. Let A commit first.
4. Let B attempt to write with expectedVersion=7.
5. Assert: B gets a conflict or retries after re-reading DB;
   B never silently writes available=7 from stale snapshot.
6. If retry is valid, final available reflects both orders.
~~~

### 15.4. Event, Multi-JVM, and TTL Tests

| Test | What to verify |
| --- | --- |
| Event v12 arrives before v11 | Snapshot v11 does not overwrite v12 |
| Event v11 delivered twice | Idempotency; does not endlessly refresh TTL or cause bad side effects |
| Caffeine across two separate pods | Both stop serving v11 within freshness policy |
| Redis entry expires before v11 event arrives | Does not accidentally re-accept v11 after v12 committed if contract forbids |
| Writer holds expired lease | Fencing/token/version at write point blocks stale writer |
| DB rollback after update attempt | Uncommitted snapshot is never published |
| Outbox relay crashes after publish before ack | Consumer handles duplicates safely |
| Redis/DB transient errors | Fallback and retries neither crash origin nor return forbidden data |
| L1 loads from L2 near TTL expiry | Does not exceed absolute freshness deadline if configured |
| Two tenants share same product ID | Keys partition properly, zero cross-tenant leakage |

For critical scenarios, run integration tests against **real providers**, not just mocked caches. Mocks can miss Redis timing, Spring proxies, event consumers, transaction commits, or evictions.

## 16. Observability, Alerting, and Risk-Based Selection

### 16.1. Essential Metrics

| Metric | Question to answer |
| --- | --- |
| `db_update_conflict_total` | How many optimistic conflicts occur? Spiking due to real contention or retry bugs? |
| `cache_write_rejected_older_version_total` | How many stale writes were blocked at Redis/Caffeine? |
| `cache_version_regression_total` | Did any request observe a version drop violating contract? |
| `event_out_of_order_total` | Do consumers receive out-of-order events, and for which aggregates? |
| Outbox backlog / oldest age | Commit succeeded, yet how delayed are events? |
| Commit → invalidation p95/p99 | How quickly do all relevant tiers stop serving old versions? |
| Redis/Caffeine hit/miss, eviction, expiration | Are races causing excessive deletes/rewrites and extra misses? |
| DB QPS, source load p95/p99 | Does stale prevention spike origin load? |
| Cache value revision vs. source revision | Do served copies have wrong versions in verification samples? |
| Heap/Redis memory and value size | Are metadata/versioned keys growing memory uncontrollably? |

Slice by **cache name, event type, version schema, tenant tier, shard**, rather than putting product IDs or user IDs into every metric label. For sensitive data, never log full payloads or keys containing secrets.

### 16.2. SLOs Must Be User-Facing, Not Just `SET OK` Logs

Example display SLO: "99.9% of product reads stop receiving older revisions within 15 seconds of commit." Measuring this requires tracking all tiers, clock skew, and sampling methods—not inferring from a consumer processing one message successfully.

For operations that cannot tolerate wrong reads—such as **permission revocation, price finalization, inventory confirmation, money posting**—percentage SLOs may be insufficient: design decision points with transactions/versions/source checks matching business strictness.

### 16.3. Strategy Selection Rules

| Data type | Requirement level | Preferred design direction |
| --- | --- | --- |
| Displayed product description | Bounded staleness permitted | Cache-aside + post-commit invalidation + fallback TTL; add versions where needed |
| Promotional display price | Needs timely updates near effective time | Version/validity windows, reliable events, race control, suitably short TTL |
| Checkout price | Must match active pricing/transaction rules | Confirm source of truth in transaction; cache only aids display |
| Orderable inventory | Must never oversell per invariant | Atomic DB updates/locking/idempotency; cache holds no decision authority |
| Revoked access permission | Depends on contract; may tolerate zero staleness | Authorize at guaranteed decision point; event caches only assist |
| Rarely changing lookup tables | Read-mostly, rare writes | Immutable snapshots, versioned keys/invalidation, long fallback TTL |

**Overall priority:** first keep the DB / source of truth correct when two writers contend; second protect cache publication by revision and scope; last optimize TTL, hit ratio, memory, and latency.

## 17. Lab Exercise: Two Admins Changing Price Together in a Spring Boot Cluster

Assumed system:

- PostgreSQL is the source of truth; `products` has `tenant_id`, `product_id`, `price_minor`, `version`.
- Six Spring Boot pods use **Caffeine L1**; Redis serves as shared **L2**.
- The price-update API takes `expectedVersion` in the request, using optimistic locking.
- After commit, an outbox emits `ProductPriceChanged` containing `eventId`, `tenantId`, `productId`, `aggregateRevision`.
- Detail cache has 120s Redis TTL, 15s Caffeine TTL; **display** prices may be stale up to 20s, while **checkout** prices must be confirmed at the source.
- Two writers A and B both start at version 10; A wants 110,000 VND, B wants 120,000 VND.

### Task 1: Determine Valid Database Outcomes

Choose a policy:

1. **Optimistic conflict:** only one command using `expectedVersion=10` succeeds; the other gets a conflict and must re-read the new version before deciding whether to update again.
2. **Serialize in business order:** if both changes must apply, define execution/priority order, advancing DB versions to 11 then 12 while recording change history.

Never let both writes "succeed" while the final version reflects only an overwritten value without explicit conflict rules.

### Task 2: Build the Race Diagram

Under the case where both events v11 and v12 are valid in DB order, build the timeline:

~~~text
DB commit A(v11) -> DB commit B(v12)
Consumer B receives v12 -> Redis SET v12
Consumer A receives v11 -> Redis SET v11 (late)
~~~

Explain why unconditional `SET` is wrong; add atomic revision compare and identify its weakness once the key has been evicted.

### Task 3: Handle Empty Keys After Invalidation

Add a reader R:

~~~text
R misses and reads DB v11.
B commits DB v12, event evicts Redis and all L1s.
R finishes late, about to put v11 into Redis.
~~~

Propose one of **lifecycle- and atomicity-guaranteed watermarks**, **versioned keys with a trusted currentRevision source**, or **re-reading source before publishing when policy requires**, and explain each solution's limits when events lag.

### Task 4: Test on Caffeine and Redis

- In JVM, test `cache.asMap().compute` accepting only snapshots with higher revisions while entries exist.
- In Redis, test a single-key compare-and-update script and inspect accept/reject outcomes.
- Deliberately `DEL` or wait for TTL expiry, then replay an old event to prove comparing only against the current entry **is insufficient**.
- Simulate event v12 arriving before v11, relay crashing and resending duplicates, and one offline pod missing fan-out.

### Task 5: Measure and Conclude

Collect optimistic conflict counts, rejected stale publishes, commit-to-invalidation lag, read revision mismatches, DB QPS, Redis/Caffeine hits/misses, p95/p99, and origin load when a hot key evicts. Propose a freshness SLO **suited for display**, while explaining why checkout cannot rely solely on cache.

### Self-Check Questions

1. If Redis processes each `SET` atomically, why can version 11 still overwrite version 12?
2. Why does JPA `@Version` not automatically prevent an old-event cache consumer from writing into Redis?
3. Why does checking the version currently in Redis not fully protect after `DEL` or eviction?
4. When should DB revisions be used instead of client timestamps to determine which copy is newer?
5. Why does a lock with an expired lease need a fencing mechanism at the write point?
6. Do `@CachePut` and `@CacheEvict` automatically guarantee ordering with transaction commits and across six pods?
7. Why does single-flight reduce stampedes yet not prove the loaded snapshot is the latest version?
8. For inventory and checkout prices, what must be checked at the source of truth regardless of cache hits?

**Completion criteria:** you accurately describe **source commit ordering**, identify race windows when two operations hit the same key, apply optimistic locking in the DB and properly scoped conditional publishing/versions in the cache, test empty-key post-invalidation cases, and verify via revision, latency, and origin-load data. That is the foundation for using **Caffeine, Redis, and Spring Cache** in **DATA_CACHING** without trading away correctness for a fast cache hit.
