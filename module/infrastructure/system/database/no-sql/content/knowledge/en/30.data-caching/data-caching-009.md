# Writing Database Then Deleting/Updating Cache and Race Windows

An application using NoSQL often adds Redis or an in-application cache to accelerate repeated queries. The common read path is **cache-aside**: try reading the cache, and on a miss, read the database and populate the cache. The write path is often summarized in a short formula:

~~~text
Write database successfully
      ↓
Delete or update cache
      ↓
Return result to client
~~~

It sounds simple, yet two independent storage systems do not share a single transaction. Between **database commit** and **cache invalidation**, a request can see stale data. Worse, a request that read an old value before the write committed can **write that stale data back into the cache right after the cache was deleted**. Concurrent writes can also update the cache in an order different from the database commit order.

In the **Data Caching** chapter of the **Database No SQL** module, this lesson focuses on **writing the database then deleting/updating the cache and the resulting race windows**: analyzing each interleaving, explaining the limits of TTL, delayed double-delete, cache-aside, write-through, versioning/CAS, outbox/CDC, and how to build a system consistent with its business contract. A simulated Java example lets you observe the bug without needing a live Redis instance; Redis Lua examples show how to enforce atomic version checks at the **cache boundary**, along with the limits you must understand in distributed deployments.

> **Guiding conclusion:** writing the database then deleting the cache is a pragmatic strategy for **controlled eventual consistency**, not an atomic transaction across two systems. If a decision such as "confirming the last remaining seat" demands strong correctness, enforce the invariant at the **authoritative database**; the cache only provides hints or reads bounded by a freshness contract.

## 1. Three States Along a Cache Path

Suppose a product has:

~~~text
Product P42:
  title = "Work Desk"
  priceMinor = 1500000
  version = 18
~~~

State can exist in:

| Location | Role | Authoritative over new values? |
| --- | --- | --- |
| Primary database | **Authoritative state** | Yes, via valid writes/transactions |
| Redis cache | **Derived copy** | No, in the cache-aside pattern |
| Local memory of each Java instance | Second caching tier | No |
| CDN / client cache | Outer display/access copy | No |

Notation:

- `D(k)`: authoritative value of key `k` in the database.
- `C(k)`: value currently in the cache, or `MISS`.
- `V_D(k)`: committed source version.
- `V_C(k)`: version of the cached value, if known.

A system may hold `D(k)=v19` while `C(k)=v18` for a period of time. The question is not merely "is the cache accurate?", but **which read paths are allowed to accept that lag, for how long, and what must happen when the threshold is exceeded**.

## 2. The Two Basic Cache-Aside Paths

### Read Path

~~~text
Client
  |
  v
Application
  |---- GET cache(k) ------------> Redis
  |<--- HIT(value) / MISS --------|
  |
  +-- HIT → return value if contract permits
  |
  +-- MISS
       |
       +---- SELECT k ----------> Database
       |<--- value, version -----|
       |
       +---- SET cache(k) ------> Redis
       |
       +---- return value
~~~

### Write Path

~~~text
Client
  |
  v
Application
  |
  +---- UPDATE k ----------> Database
  |<--- COMMIT OK ----------|
  |
  +---- DEL cache(k) ------> Redis
  |
  +---- return result
~~~

Here **the database is written first**, and the cache is deleted after commit. When a subsequent read misses, it fetches the new copy from the source and repopulates the cache.

**Critical condition:** `COMMIT OK` must genuinely mean the source write committed under the consistency contract. A request that was "accepted" yet uncommitted, or a write merely queued asynchronously, is not equivalent to committed state.

## 3. Why Write the Database First and Delete Cache Afterward?

If you delete the cache first, a reader can repopulate the old value **before the database commits the write**:

~~~text
T0: Database = A, Cache = A
T1: Writer DELs cache.
T2: Reader cache MISSes.
T3: Reader reads Database = A.
T4: Reader SETs Cache = A.
T5: Writer COMMITs Database = B.
T6: Cache still = A.
~~~

This is a **stale fill** caused by the wrong operation order.

If you write the database first and then delete the cache:

~~~text
T0: Database = A, Cache = A
T1: Writer COMMITs Database = B.
T2: Writer DELs cache.
T3: Next read MISSes → reads B → SETs B.
~~~

then on an execution **with zero concurrency and zero failures**, the cache self-updates cleanly after the miss. However, **better ordering does not eliminate all races**. The next sections walk through the schedules that this short formula misses.

## 4. First Window: Post-Commit, Pre-Invalidation

~~~text
Time ─────────────────────────────────────────────>

Database:   A --------[COMMIT B]---------------- B
Cache:      A --------------------[DEL]------- MISS
                         ▲
                         |
                   Reader sees A
~~~

A reader can cache-HIT `A` after the database committed `B` but before the writer executed `DEL`.

### Is This a Bug?

Depends on the contract:

- For a product listing with **eventual consistency**, a few tens of milliseconds of staleness may be fine.
- For an app requiring **strong read-after-write** for the user who just updated, returning `A` can violate the contract.
- For inventory/reservations, **using `A` as proof of stock availability** to commit a new order is unsafe.

In an asynchronous system, you cannot assume this gap stays brief. The writer can suffer a GC pause, Redis timeout, network drop, or process crash **right after the DB commit**.

## 5. Second Window: Stale Fill After Invalidation

This is the most important race in this lesson.

### Timeline

~~~text
Reader R                          Writer W
--------                          --------
GET cache(k) → MISS
READ database → A
                                  UPDATE database → B
                                  COMMIT B
                                  DEL cache(k) → OK
SET cache(k, A)
                                  (nothing left to DEL)

Final state:
  Database = B
  Cache    = A  ← stale copy reappears!
~~~

Even when the writer returns success, the cache has already been refilled with `A`. With a long TTL, many subsequent requests keep reading `A`.

### Why Is "DB First, Cache Second" Insufficient?

Because **two concurrent execution streams interleave**:

1. R starts reading the source **before** W commits.
2. W commits and deletes the cache.
3. R finishes its old read and SETs the cache **after** W's DEL.

Ordering within each request is valid; **interleaving across requests** causes the bug.

### Names

This bug is commonly called **stale cache resurrection**, **read-fill/invalidation race**, or **cache stampede with stale write-back** in related contexts.

## 6. Third Window: Two Writers Update the Cache Out of Order

Instead of `DEL`, some applications **UPDATE the cache right after DB commit** to avoid cache misses:

~~~text
T0: DB = v10, Cache = v10.
T1: W1 commits DB = v11.
T2: W2 commits DB = v12.
T3: W2 SETs cache = v12.
T4: W1 SETs cache = v11 (arrives late).
~~~

Outcome:

~~~text
Database = v12
Cache    = v11  ← overwritten by older version
~~~

**Database commit order does not force Redis writes to execute in the same order.** Two connections, two Java instances, retries, network delays, or thread scheduling can invert cache update ordering.

### Takeaway

- Write DB then **delete** cache can still cause misses or stale fills.
- Write DB then **update** cache keeps data warm, yet requires guards so **an older version never overwrites a newer one**.
- You cannot fix this by "making Redis fast": low latency does not guarantee absence of interleaving.

## 7. Fourth Window: Two Deletes and One Cache Fill

Simple cache deletion is usually safer than blind updates regarding writer ordering: a late `DEL` deletes a fresh value, causing a cache miss rather than directly writing an old value.

Still, consider:

~~~text
R1 reads DB version 10, has not filled yet.
W1 COMMITs v11, DELs cache.
R2 reads DB v11, SETs cache v11.
W2 COMMITs v12, DELs cache.
R1 SETs cache v10 very late.
~~~

The cache ends up holding v10. **`DEL` from writes does not stop a long-delayed old reader.** A concurrent cache-miss read-fill is itself a "writer" to the cache, so the protocol must account for it.

### Do Not Misdiagnose

A late `DEL` on its own does not resurrect old data. The bug happens when a **stale fill or stale upstream read** runs after `DEL`. Distinguishing this root cause helps pick the right fix.

## 8. Fifth Window: Invalidation Never Runs

Scenarios:

~~~text
T1: DB COMMIT B.
T2: Java process crashes.

or

T1: DB COMMIT B.
T2: Redis network timeout.

or

T1: DB COMMIT B.
T2: No consumer receives the invalidation event.
~~~

Cache `A` can survive until TTL expires or something else clears it.

### Why Can't You "Roll Back the DB Because Redis Failed"?

Because the DB transaction **already committed**. A separate Redis call failing afterward does not undo the commit. Atomicity across DB and Redis would require a distributed transaction protocol supported by both (rarely available for standard cache-aside) or an architectural change.

### Sensible Policies

- Never misreport a committed business write as "unwritten" just because invalidation failed.
- Record incomplete invalidation state and retry under control.
- Use an outbox/CDC if invalidation events must survive crashes.
- TTL acts as a staleness bounding layer given write/fill assumptions; it does not replace a reliable pipeline.
- For reads requiring strict freshness, hit the authoritative source per contract.

## 9. Sixth Window: Reading from a Lagging Replica

Even when a read starts **after** the DB commit, it can receive stale data:

~~~text
Primary replica:   version 12, committed
Secondary replica: version 11, lagging
~~~

Schedule:

~~~text
W COMMITs v12 at primary.
W DELs Redis cache.
R cache MISSes.
R reads secondary → v11.
R SETs cache v11.
~~~

**Stale fills do not only come from queries started before a write.** They also stem from database read consistency levels and replication lag.

Options:

- Read the source with strong enough consistency when filling the cache.
- Use session tokens / causal consistency or version watermarks where supported by the DB.
- Verify `sourceVersion` before accepting a cache fill.
- Retain a cache tombstone/fence version from commit to reject v11.
- Accept staleness within SLO if the data is purely display-oriented.

A successful Redis `DEL` does not magically make every DB replica caught up.

## 10. Define the Consistency Level Before Choosing a Solution

| Contract | Meaning | How can a cache be used? |
| --- | --- | --- |
| Eventual consistency | After writes stop and pipelines drain, copies converge | Cache-aside + invalidation/retries |
| Target bounded staleness | Stale reads stay within a stated SLO/contract threshold | TTL, latency monitoring, and degradation |
| Read-your-writes | The writer immediately sees its own write | Version-aware reads or cache bypass |
| Monotonic reads | A session never sees versions go backward across replicas/caches | Session watermarks / version guards |
| Linearizable reads | Reads starting after a write completes reflect that write or a newer one | Usually requires authoritative/validated paths |
| Invariant at commit | No double-booking or negative stock | Conditional writes/transactions at authority |

A catalog UI may accept eventual consistency. A booking confirmation API must **never make decisions from an eventual cache**.

**Do not equate "the cache eventually shows the latest value" with "every read is linearizable."**

## 11. Distinguishing Deleting Cache from Updating Cache

| Criterion | DB commit → DEL cache | DB commit → SET cache |
| --- | --- | --- |
| Write path | Removes an entry | Pushes the new copy to cache |
| Cache after write | `MISS` until next read | Can `HIT` right away |
| Out-of-order write errors | Late `DEL` usually causes a miss | Late `SET` can regress cache to old v |
| Stale read-fill bug | Still possible | Still possible if unguarded |
| DB read load spike | Can occur after invalidation | Usually reduced |
| Write-path encoding cost | Lower | Higher |
| Query aggregate caches | Must invalidate many keys | Must update many representations |

### When to Prefer `DEL`?

Simple cache-aside with TTL on moderately updated data that tolerates cache misses is easiest to operate.

### When to Consider `UPDATE`?

Always-hot keys, paired with an **authoritative version** and atomic cache update guards. Without guards, updating the cache lets older updates overwrite newer values.

**Neither deleting nor updating automatically turns dual-writes atomic.**

## 12. Wrong Order: Updating Cache First, Committing DB Second

Code:

~~~java
cache.put(productId, newPrice);
database.updatePrice(productId, newPrice);
~~~

can place a price into the cache that the DB never accepted.

~~~text
T0: Cache = 100, DB = 100.
T1: SET cache = 120.
T2: Reader sees 120.
T3: DB transaction fails validation.
T4: DB remains 100.
~~~

If users are promised prices only from committed writes, this behavior breaks the contract.

**Prefer source commit first, cache mutation second**, unless using a protocol or caching product with purposefully designed and verified write-through/write-behind semantics.

## 13. Transaction Callbacks: Invalidate Only After Commit

In Java/Spring applications, a common trap:

~~~java
@Transactional
public void changePrice(String productId, long amount) {
    repository.updatePrice(productId, amount);
    redis.delete("product:" + productId);
}
~~~

`redis.delete` may run **before the transaction actually commits**, because the transaction interceptor commits after the method returns.

### Consequence

~~~text
T0: DB transaction open, update uncommitted.
T1: Redis DEL.
T2: Reader MISSes, reads DB old value, SETs cache old.
T3: Transaction COMMITs new value.
~~~

The cache remains stale even though the code looks like "DB then DEL."

### Better Approaches

- Register invalidation in the transaction manager's **after-commit hook**.
- Or write an **outbox row inside the same DB transaction**, letting a relay handle cache invalidation post-commit.
- If using an after-commit callback, still account for **crashes between commit and callback**: callbacks are not durable by default.

**Code order inside a method does not always equal transaction commit order.**

## 14. Returning Errors to Clients After `COMMIT` Can Cause Harmful Retries

Suppose:

~~~text
DB COMMIT price=120 → OK.
Redis DEL → timeout.
API returns HTTP 500.
Client retries update with new request ID.
~~~

If the write was "raise price by 10%," the retry can apply **twice**.

### What to Separate

- **Business commit outcome:** what did the database commit?
- **Cache maintenance outcome:** did cache invalidation succeed?
- **Client response:** can we return the committed business result and schedule async repair if policy allows?

If the commit outcome itself is unknown because the DB ACK dropped, look it up by idempotency key/version. **Never infer rollback from a timeout.**

### An API Design Principle

Never let failures in a **derived cache** produce false reports about an **authoritative write**. At the same time, never hide broken cache maintenance if freshness is a strict commitment—expose status/degraded modes and run repair operations.

## 15. What Does TTL Help With and What Doesn't It Fix?

An entry:

~~~text
SET product:P42 value EX 60
~~~

has a nominal lifetime of 60 seconds.

TTL helps cap how long a copy survives **since the last `SET`**, yet:

- Does not prevent stale reads during those 60 seconds.
- Does not stop old R from refilling the cache **after invalidation**, starting a brand-new 60s TTL.
- Does not ensure source replicas have caught up.
- Does not create linearizable reads.
- One user can hit multiple stale reads within the TTL window.
- With sliding TTL refreshed on every HIT, old data can survive indefinitely without invalidation/version controls.

### When Freshness Is a Hard Commitment

Define precisely **which commit timestamp staleness is measured from**, what TTL and refreshes guarantee, and whether the system fails closed when bounds cannot be met. Never promise "never stale past 60 seconds" simply from `EX 60` if stale data can be `SET` again at any moment.

## 16. What Is Delayed Double-Delete?

A technique often cited in cache-aside systems:

~~~text
DEL cache(k)
COMMIT database(k)=newValue
wait Δ
DEL cache(k) again
~~~

Or the variant:

~~~text
COMMIT database(k)=newValue
DEL cache(k)
wait Δ
DEL cache(k) again
~~~

Purpose: if a reader fetched old data and populated the cache during a brief race window, the second delete sweeps it away.

### Example

~~~text
T0: R reads old DB.
T1: W COMMITs new DB.
T2: W DELs (1st time).
T3: R SETs cache with old data.
T4: W DELs (2nd time).
T5: New read MISSes and reads fresh DB.
~~~

### Yet It Is Not a Proof

If R stalls **longer than Δ**, it can SET old data **after the second DEL**. If W crashes before the second delete or the scheduled task is lost, there is no guarantee the second delete ever runs.

**Delayed double-delete is a heuristic that narrows the stale window, not a protocol guaranteeing zero stale resurrection under arbitrary scheduling or network delays.**

## 17. What Does Choosing Δ Mean?

Some systems use:

~~~text
wait 100 ms
wait 500 ms
wait 1 s
~~~

These numbers are only examples. The right duration depends on:

- P99/P99.9 database read latency.
- Redis/network latency.
- GC pauses and thread scheduling.
- Replica lag.
- Read processing and serialization delays.
- Retries and queueing.

Even if Δ exceeds p99.9, 0.1% of requests still exceed p99.9; percentiles are **not hard upper bounds**. Furthermore, delayed `DEL`s trigger extra cache misses/hot-key stampedes and increase DB load.

### Operations

If you use delayed deletes, run them via observable, recoverable scheduling/retry infrastructure—never sleep a request thread pointlessly or assume an in-memory timer survives a process crash.

## 18. A Trustworthy Version Must Come from the Database

To track ordering, the source can maintain:

~~~json
{
  "id": "P42",
  "priceMinor": 1200000,
  "version": 19
}
~~~

Each valid write increments the version:

~~~text
v17 → v18 → v19
~~~

### Requirements

1. Version increments **atomically per aggregate/key** alongside the new value in the authoritative DB.
2. Never derive versions from `System.currentTimeMillis()` across app instances: clock skew, timestamp collisions, and steps make ordering unreliable.
3. Never reuse lower versions after delete/recreate for the same identity if ordering spans across them; use generations or tokens carrying incarnations.
4. With sharding or multi-region setups, establish the authoritative version source and conflict semantics.

**Version is metadata of committed state**, not a local counter incremented independently in a Java process or Redis while the DB remains the authority.

## 19. Conditional Writes / CAS at the Database

A versioned update pattern:

~~~text
Read product P42 version=18.
Attempt update price if version still 18.
On success: store price=newValue and version=19 atomically.
On conflict: retry business command or report conflict.
~~~

MongoDB Java sync driver example:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

Document updateWithExpectedVersion(
        MongoCollection<Document> collection,
        String productId, long expectedVersion,
        long newPriceMinor) {

    return collection.findOneAndUpdate(
            Filters.and(
                    Filters.eq("_id", productId),
                    Filters.eq("version", expectedVersion)),
            Updates.combine(
                    Updates.set("priceMinor", newPriceMinor),
                    Updates.inc("version", 1L)),
            new FindOneAndUpdateOptions()
                    .returnDocument(ReturnDocument.AFTER));
}
~~~

If no matching document is found, the method returns `null` per contract—either due to a missing key or a version conflict. The application must distinguish them per business rules.

### Notes

- Single-document updates are atomic within MongoDB's supported scope; that atomicity does not extend automatically to Redis.
- Write concern determines what acknowledged/durable means per deployment.
- If updating multiple documents and an outbox together, use an appropriate transaction/protocol.
- Never increment `version` and assume the cache updated; invalidation remains a separate step.

## 20. Version-Aware Cache Updates: Blocking Late `SET`s

If writer W2 already wrote v20 to the cache, writer W1 with v19 must not overwrite it:

~~~text
Cache = (version=20, value=B)
SET_IF_NEWER(version=19, value=A) → REJECT
~~~

An atomic cache operation can:

1. Read the current version.
2. If incoming version is older, ignore.
3. If incoming version is newer, write value and version together.

In Redis, **reading the version then running `SET` across two round trips is not enough**:

~~~text
W1 GET version=18
W2 GET version=18
W2 SET version=20
W1 SET version=19
~~~

You need a **Lua script, conditional transaction, or suitable atomic primitive** to check and write in one serialized step.

### Limitations

This guards against **updates older than what is currently in the cache**. It does not solve:

- The cache entry being deleted/evicted along with its version.
- Invalidation v20 not yet having reached the cache.
- A stale reader from a replica sending v19 before the cache hears about v20.
- Multi-region caches receiving updates out of order.

Thus you need a **version fence / high-watermark** to block stale fills after invalidation.

## 21. Version Fences for Cache Fills and Invalidation

Separate two logical keys:

~~~text
cache:data:P42  → {version:19, payload:...}
cache:fence:P42 → highest version known committed/invalidation
~~~

When the DB commits v20, an authoritative invalidation event reaches Redis:

~~~text
fence := max(fence, 20)
if cached data.version < 20:
    delete cached data
~~~

When a Reader tries to fill v19:

~~~text
if readVersion < fence:
    reject stale fill
else if readVersion < cachedVersion:
    reject stale overwrite
else:
    cache value/version together
~~~

### Why Are Fences Useful?

Timeline:

~~~text
R reads DB v19, pauses.
W commits DB v20.
W emits invalidation(version=20).
Redis records fence=20 and deletes old value.
R resumes, attempts to fill v19.
Redis rejects v19 because v19 < fence 20.
~~~

The stale reader cannot "resurrect" v19 **once the fence has been applied**.

### Exact Limits

**Before invalidation v20 reaches Redis**, the fence may still sit at v19, so v19 can still be accepted during that window. A cache version fence **does not make cross-store writes atomic** nor provide instant linearizable reads after DB commit if propagation is delayed.

## 22. Redis Lua: Applying Version-Fenced Invalidation

The example below assumes:

- `KEYS[1]` is the fence string key.
- `KEYS[2]` is the cache data hash containing `version` and `payload` fields.
- `ARGV[1]` is the committed DB version.
- `ARGV[2]` is the fence TTL in milliseconds (if policy permits).

~~~lua
local incoming = tonumber(ARGV[1])
local fence = tonumber(redis.call('GET', KEYS[1]) or '-1')

if incoming > fence then
    redis.call('PSETEX', KEYS[1], ARGV[2], ARGV[1])
end

local stored = tonumber(
    redis.call('HGET', KEYS[2], 'version') or '-1')

if stored < incoming then
    redis.call('DEL', KEYS[2])
    return 1
end

return 0
~~~

Logic:

- Event v20 never deletes cached v21.
- Event v20 raises the fence to 20, blocking stale v19 fills afterward.
- If the cache already holds v20 or newer, no deletion is needed for event v20.

### Production Conditions

1. All keys read/written by the script must reside in **one atomic Redis execution domain**; in Redis Cluster, keys in one script must belong to the same hash slot (using valid hash-tag naming).
2. Redis Lua's `tonumber` uses IEEE doubles; do not use it to compare 64-bit versions exceeding exact double integer precision. For large versions, use safe representations/comparisons or primitives with matching semantics.
3. Fence TTL **must not be picked arbitrarily** if old readers can still fill after the fence expires. Bound stale fetches/retries, retain fences longer, or read a sufficiently fresh source.
4. Redis eviction or restarts can lose fences; define restore policies and limit consistency claims accordingly.
5. Invalidation only takes effect **after the script executes**; before then, a staleness window still exists.
6. The script does not guarantee message delivery; outbox/CDC/retries handle transport.

## 23. Redis Lua: Version-Checked Cache Fill

An illustrative script:

~~~lua
local incoming = tonumber(ARGV[1])
local payload = ARGV[2]
local ttlMs = tonumber(ARGV[3])

local fence = tonumber(redis.call('GET', KEYS[1]) or '-1')
if incoming < fence then
    return 0
end

local cached = tonumber(
    redis.call('HGET', KEYS[2], 'version') or '-1')
if incoming < cached then
    return 0
end

redis.call('HSET', KEYS[2],
    'version', ARGV[1], 'payload', payload)
redis.call('PEXPIRE', KEYS[2], ttlMs)
return 1
~~~

Invoke with:

~~~text
KEYS[1] = cache:fence:{P42}
KEYS[2] = cache:data:{P42}
ARGV[1] = source version
ARGV[2] = serialized payload
ARGV[3] = data TTL ms
~~~

**Hash tag `{P42}`** is how keys map to the same hash slot in Redis Cluster when cluster/routing rules fit.

### Caution on Equal Versions

The illustrative script allows equal versions for idempotent refreshes. That is valid only if **one version uniquely determines a single authoritative payload**. If two different payloads could share a version or the cache stores distinct representations per authorization/locale, include scope/schema in the key or adjust the equality check.

### Limits of Lua

Lua only keeps **reads/writes atomic inside one Redis execution domain**. It cannot simultaneously lock or commit an external NoSQL database. Version conditions and event provenance must be designed across the whole system.

## 24. When Fences Are Evicted or Expire via TTL

Suppose:

~~~text
T0: Redis fence=20.
T1: Old Reader R still holds DB result v19.
T2: Fence expires via TTL or Redis eviction.
T3: R SETs v19 because no fence remains to check.
~~~

Therefore never claim "we have a Lua script so stale caches can never happen." Safety depends on:

- Maximum lifetime a read snapshot can survive before filling.
- Maximum duration retries/buffers hold a stale payload.
- Fence retention relative to those bounds.
- Restart and eviction policies.
- Strong source reads with version watermarks.

Without hard time bounds, an expiring fence **cannot prove** every old reader is blocked. When strong guarantees are needed, consider **versioned immutable keys + authoritative pointers**, cache bypasses, or checking versions at a trusted store close to the commit path.

## 25. Versioned Keys and Generations

Another approach:

~~~text
cache:product:P42:v19 → payload version 19
cache:product:P42:v20 → payload version 20
~~~

When clients know the **authoritative current version**, they read the matching versioned key directly and avoid v19.

### The Pointer Transition Problem

Where does the new version come from?

- From a **pointer cache** that can itself go stale → clients can still get steered to v19.
- From the DB on every read → erodes caching gains.
- From the session that just committed → guarantees read-your-writes for **that session**, not automatic visibility of others' writes.
- From an asynchronously updated cache pointer → still has a propagation window.

### Key Lifecycle

Versioned keys need TTLs/garbage collection so old generations do not accumulate forever. Avoid reusing versions after delete/recreate when identities can change by adding generation/incarnation IDs.

**Versioned keys solve stale overwrites at the data layer, yet do not automatically keep the "current version pointer" fresh.**

## 26. Transactional Outbox: Avoiding Lost Invalidation After Commit

A more reliable delivery pipeline:

~~~text
Java service
  |
  v
Authoritative DB transaction:
   - UPDATE product version=20
   - INSERT outbox event ProductChanged(P42,20)
  |
 COMMIT
  |
  v
Outbox relay / CDC
  |
  v
Message broker / worker
  |
  v
Redis invalidate cache + update fence
~~~

If the process crashes right after DB commit, the outbox event remains for the relay to publish.

### Yet Outboxes Do Not Erase the Stale Window Instantly

An event can be delayed by:

- Relay backlog.
- Broker unavailability.
- Consumer retries.
- Redis unavailability.
- GC pauses or network partitions.

Meanwhile the cache can remain stale. An outbox provides **durability and eventual delivery under operational assumptions**, not atomic cross-store reads.

### Duplicate Events

Relays can emit the same event twice; version-based invalidation should be **idempotent**. With the Redis script `max(fence, incoming)`, replaying v20 never lowers a v21 fence.

## 27. CDC and Change Streams

Some NoSQL databases offer **change streams / CDC** over committed writes, which can drive invalidation:

~~~text
DB change log/stream
     |
     v
CDC consumer
     |
     v
Redis invalidator
~~~

### Questions to Ask

1. Does the change stream include every mutation the cache depends on?
2. Can it resume cleanly after restarts?
3. Where is the resume token/offset stored, and in what order relative to invalidation?
4. Is change-log retention long enough when consumers go offline?
5. When a stream expires beyond retention, what **rebuild/reconciliation** runs?
6. Can events duplicate or arrive out of order?
7. Does caching invalidate one aggregate key or many derived query keys?

**Reading a change stream does not guarantee "exactly-once" event delivery.** A consumer crashing after Redis `DEL` before committing its offset causes redelivery; invalidation operations must be idempotent.

## 28. Retries and Idempotency of Invalidation

A plain `DEL k` is idempotent with respect to key state at execution time:

~~~text
DEL(k)
DEL(k)
→ cache remains MISS
~~~

However, under concurrent reads:

~~~text
DEL(k) 1st time
Reader fills new value
DEL(k) late retry
→ cache MISS
~~~

Late retries can wipe **a valid newly populated entry**, causing extra misses. It doesn't necessarily corrupt data, yet raises database load.

### Versioned Invalidation

Instead of blind `DEL` on every event:

~~~text
InvalidateIfOlderThan(k, committedVersion)
~~~

Event v19 never deletes cached v20, whereas event v21 removes v20.

**Idempotency for business correctness does not mean zero performance cost.** Invalidation retry storms still cause cache churn and DB stampedes.

## 29. Cache-Aside vs. Write-Through vs. Write-Behind

| Pattern | Write path | Trade-offs |
| --- | --- | --- |
| **Cache-aside** | App writes DB then invalidates/updates cache | Simple; two systems non-atomic; stale windows |
| **Write-through** | App writes through cache layer, which syncs store per contract | Simplifies clients; still requires atomicity/failure rules |
| **Write-behind / write-back** | Cache accepts write and flushes DB asynchronously | Low write latency; cache becomes part of durability/authority |
| **Read-through** | Cache layer fetches source on miss itself | Clean to call; still prone to read-fill races without guards |

### Write-Behind Needs Extra Care

If the cache ACKs writes before DB commit:

~~~text
Client → Cache ACK
          |
          +-- later → Database commit
~~~

A cache crash before flush can lose acknowledged writes unless backed by durable logs, recovery, and explicit contracts.

**Never equate write-through with atomic dual-writes**, and never use write-behind for financial or booking data requiring strong durability without proven failure behavior.

## 30. Cache Stampedes After Invalidation

A hot key gets 50,000 reads/s. Once `DEL`ed, thousands of requests miss together and query the database:

~~~text
Hot key invalidated
      |
      +--> R1 MISS → DB
      +--> R2 MISS → DB
      +--> R3 MISS → DB
      ...
      +--> R1000 MISS → DB
~~~

Even without serving stale data, this can overload the database.

### Techniques

- **Single-flight / request coalescing:** one loader queries the DB while others wait for its result.
- **Per-key bounded semaphores:** cap concurrent loaders.
- **TTL jitter:** prevent synchronized expirations.
- **Stale-while-revalidate:** serve old data within a declared freshness window while refreshing in the background.
- **Admission control / backpressure:** shield the DB when hot keys miss.

### Warning

Single-flight cuts stampedes yet **does not automatically prevent stale fills**: if the coalesced loader started reading old DB state before a commit and W invalidated afterward, the loader can still refill old data. Pair with version guards/fences where required.

## 31. Stale-While-Revalidate Is an Active Contract

Instead of hard-deleting and forcing every request to block on the DB, some apps serve stale cache copies alongside refreshes:

~~~text
Cache entry:
  value: product v18
  softExpiry: t1
  hardExpiry: t2

Read between t1 and t2:
  May serve stale v18
  Trigger refresh
~~~

This fits:

- Low-sensitivity catalogs.
- Homepage content.
- Recommendation feeds.

Not suitable for:

- Confirming final inventory.
- Deciding spendable account balances.
- Replacing permission revocations needing immediate enforcement.

Clearly specify **soft TTL, hard TTL, maximum staleness, and behavior when the source is down**; never hide behind technical jargon to obscure serving stale data to clients.

## 32. Negative Caching and "Does Not Exist" Data

An API looking up `user:U42` may cache:

~~~text
key: user:U42
value: NOT_FOUND
TTL: 30s
~~~

This cuts load when requests repeatedly probe missing keys. However:

~~~text
T0: Reader finds NOT_FOUND; pauses before cache fill.
T1: Writer creates user U42, COMMITs.
T2: Writer invalidates cache.
T3: Reader fills NOT_FOUND.
~~~

The brand-new user can appear missing until expiry.

### Safeguards

- Short negative-cache TTLs evaluated against freshness needs.
- Version/generation/tombstone fences across creates and deletes.
- Never use cached `NOT_FOUND` for permission checks or irreversible decisions unless allowed by contract.
- Separate database failures (timeouts/unavailable) from absent results; **never cache infrastructure errors as `NOT_FOUND`**.

## 33. Delete/Recreate and the Version-Reset Problem

Suppose a record is deleted and recreated under the same key:

~~~text
Old incarnation:
  user:U42, version=100

DELETE U42

New incarnation:
  user:U42, version=1
~~~

A cache fence at v100 will reject valid v1 unless **versions include generation/incarnation**.

### Solutions

- Monotonically increasing versions spanning the entire lifecycle of that logical identity.
- Composite `(generation, version)` ordered by the source.
- New immutable IDs for recreated entities, mapping old aliases to new IDs at the authority.
- Separate tombstones with retention and reset policies.

This is why "every document has an integer version" **is not enough** when business rules permit delete/recreate and ID reuse.

## 34. Multi-Tier Caches: Local Caffeine and Redis

A service may layer:

~~~text
Java local cache (L1)
      |
      v
Redis shared cache (L2)
      |
      v
NoSQL DB
~~~

After commit, deleting Redis only updates L2. Another Java instance can keep hitting **stale L1**.

### Invalidation Fan-Out

~~~text
DB commit v20
   |
   v
Event ProductChanged(v20)
   |
   +--> Redis fence/DEL
   +--> Instance A local cache invalidation
   +--> Instance B local cache invalidation
   +--> Instance C local cache invalidation
~~~

What if one instance drops an event?

- L1 TTLs and version guards.
- Does Pub/Sub have enough durability? If not, add recovery/reconciliation.
- Should session watermarks be checked before returning L1 values?
- Can short-lived L1 caching apply only to non-critical fields?

**Adding cache layers adds version-skew windows**, not merely another fast lookup.

## 35. Caching Complex Queries and Lists

A write to product P42 does not affect only:

~~~text
product:P42
~~~

it can also affect:

~~~text
products:category:desk:page1
products:price:under-2m
search:desk:sort-popularity
recommendations:tenant:T42
~~~

Deleting only by entity ID leaves **query result caches** stale or incomplete.

### Strategies

1. **Direct key invalidation:** when dependent keys are known precisely.
2. **Tag/generation invalidation:** query keys embed category or namespace generations.
3. **Short TTLs:** bound staleness for query caches with hard-to-track dependencies.
4. **Event-driven projectors:** maintain dedicated read models.
5. **Skip caching overly dynamic queries:** when maintenance cost exceeds payoff.

### Watch Out for Category Moves

When P42 moves from category A to B, invalidate **both list A and list B**; reading only the new state forgets the old category key. Domain events or transactions must include **before/after** state or enough context to resolve dependencies.

## 36. Invalidation Ordering Across Multiple Writers

Suppose source commits:

~~~text
W1: version 20
W2: version 21
~~~

Yet events reach the cache as:

~~~text
E21 arrives
E20 arrives later
~~~

**Blind `DEL`**:

~~~text
E21 deletes v20.
Reader fills v21.
E20 deletes v21 → unnecessary MISS.
~~~

**Versioned invalidation**:

~~~text
E21 sets fence=21, deletes cache if version < 21.
Reader fills v21.
E20 sees fence=21; does not delete v21.
~~~

Benefits: prevents stale fills **behind the fence** and avoids unnecessary cache churn. Requires monotonic per-key versions and atomic comparison at the cache.

## 37. Retry Types After Cache Failures

| Failure | What may have happened | Handling |
| --- | --- | --- |
| Redis `DEL` timeout | `DEL` may or may not have run | Idempotent retry with backoff |
| Redis `SET` timeout | Value may already be written | Retry with version guard |
| DB write timeout | Write may have committed | Use request ID / conditional state lookup |
| Event broker timeout | Event may have published | Stable event ID / dedupe |
| Consumer crash after `DEL` | Offset un-ACKed | Safe redelivery |
| Cache `MISS` while DB down | Cannot populate | Fail / degrade / stale per contract |
| Redis evicts fence | Stale fills no longer blocked | Revalidate / retention / policy |

**Never retry an authoritative write just because Redis failed.** Cache maintenance failures and write commit failures are two separate outcomes.

## 38. Java Demo: Stale Resurrection and Version Fences

The following Java program **deterministically controls event ordering** to demonstrate the race. No live Redis is needed; `NaiveCache` models cache-aside without a version guard, while `FencedCache` models a cache with a high-watermark.

Create `CacheRaceDemo.java`:

~~~java
public final class CacheRaceDemo {

    record Snapshot(long version, String value) {}

    static final class Database {
        private Snapshot state = new Snapshot(1, "OLD");

        synchronized Snapshot read() {
            return state;
        }

        synchronized Snapshot write(String nextValue) {
            state = new Snapshot(
                    state.version() + 1, nextValue);
            return state;
        }
    }

    static final class NaiveCache {
        private Snapshot cached;

        void fill(Snapshot snapshot) {
            cached = snapshot;
        }

        void invalidate() {
            cached = null;
        }

        Snapshot get() {
            return cached;
        }
    }

    static final class FencedCache {
        private long minimumVersion = -1;
        private Snapshot cached;

        synchronized void invalidate(long committedVersion) {
            minimumVersion =
                    Math.max(minimumVersion, committedVersion);

            if (cached != null
                    && cached.version() < minimumVersion) {
                cached = null;
            }
        }

        synchronized boolean fill(Snapshot snapshot) {
            if (snapshot.version() < minimumVersion) {
                return false;
            }
            if (cached != null
                    && snapshot.version() < cached.version()) {
                return false;
            }
            cached = snapshot;
            return true;
        }

        synchronized Snapshot get() {
            return cached;
        }
    }

    public static void main(String[] args) {
        Database db = new Database();
        NaiveCache naive = new NaiveCache();
        FencedCache fenced = new FencedCache();

        // Reader R captures old copy before writer commits.
        Snapshot oldRead = db.read();   // version 1

        // Writer W commits then invalidates.
        Snapshot committed = db.write("NEW"); // version 2
        naive.invalidate();
        fenced.invalidate(committed.version());

        // R is delayed and only now fills the cache.
        naive.fill(oldRead);
        boolean allowed = fenced.fill(oldRead);

        System.out.println("DB: " + db.read());
        System.out.println("Naive: " + naive.get());
        System.out.println("Fenced old fill allowed: " + allowed);
        System.out.println("Fenced before fresh read: "
                + fenced.get());

        // A fresh read returns version 2 from authoritative DB.
        fenced.fill(db.read());
        System.out.println("Fenced after fresh read: "
                + fenced.get());
    }
}
~~~

Run with Java 17+:

~~~bash
javac CacheRaceDemo.java
java CacheRaceDemo
~~~

Expected output:

~~~text
DB: Snapshot[version=2, value=NEW]
Naive: Snapshot[version=1, value=OLD]
Fenced old fill allowed: false
Fenced before fresh read: null
Fenced after fresh read: Snapshot[version=2, value=NEW]
~~~

### Demo Limitations

- This is a scripted event order **without real threads or networks**; the race is illustrated via call order.
- `FencedCache` keeps the fence in RAM and omits restarts, eviction, TTLs, and distributed nodes.
- The writer applies the fence immediately after commit in the demo; production has a **commit→invalidation propagation window**.
- The demo proves **stale fills after the fence are rejected**, not that every read after DB commit is linearizable.

## 39. Java: Service Contract Separating Commits from Cache Maintenance

Architectural interface example:

~~~java
interface ProductRepository {
    // Commit price and increment version atomically.
    ProductSnapshot changePrice(
            String productId, long newPriceMinor,
            String idempotencyKey);

    ProductSnapshot readAuthoritative(String productId);
}

interface VersionedCache {
    ProductSnapshot get(String productId);
    boolean fillIfNotOlder(ProductSnapshot snapshot);
    void invalidateIfOlder(String productId, long version);
}

record ProductSnapshot(
        String productId, long version, long priceMinor) {}
~~~

A service:

~~~java
final class ProductService {
    private final ProductRepository repository;
    private final VersionedCache cache;

    ProductService(ProductRepository repository,
                   VersionedCache cache) {
        this.repository = repository;
        this.cache = cache;
    }

    ProductSnapshot changePrice(
            String productId, long amountMinor,
            String requestId) {

        ProductSnapshot committed =
                repository.changePrice(
                        productId, amountMinor, requestId);

        // In production, write an outbox record inside the DB commit
        // so invalidation can retry after crashes.
        try {
            cache.invalidateIfOlder(
                    productId, committed.version());
        } catch (RuntimeException cacheFailure) {
            // Report/queue repair; never pretend the DB rolled back.
            reportCacheFailure(
                    productId, committed.version(), cacheFailure);
        }
        return committed;
    }
}
~~~

`reportCacheFailure` and concrete repository/cache implementations are **hypothetical application components**, not standalone compilable classes. The code demonstrates **responsibility boundaries**, not a substitute for transactional outboxes or structured recovery.

### Source Contract

`ProductRepository.changePrice` must provide:

- Stable idempotency keys across retries.
- Atomic version increments per write.
- Returning the **committed state** (or proper handling of unknown outcomes).
- Never exposing the new version before the transaction completes.

### Cache Contract

`invalidateIfOlder` must be atomic on version inside the cache. It must never claim greater authority than the DB over business state.

## 40. Read-Your-Writes with Session Watermarks

A user edits a price and receives committed version 20:

~~~json
{
  "productId": "P42",
  "newPriceMinor": 1200000,
  "committedVersion": 20
}
~~~

Subsequent read requests carry `minimumVersion=20` under a trusted session contract.

~~~text
Cache contains version 19:
  reject as too old for this session.

Cache contains version 20:
  acceptable under version semantics.

Cache MISS:
  read source with consistency sufficient
  to see at least version 20, or wait/retry/fail.
~~~

### Notes

- Session watermarks protect the writer, without forcing every other user to see v20 immediately.
- Tokens/versions must enforce tenant/auth scope and never bypass authorization.
- If a DB replica read still returns only v19, never write v19 into the cache or return it to a session requiring v20.
- Version guards must apply across **all L1/L2 tiers** or bypass appropriately.

**Read-your-writes is a session contract; cache invalidation alone does not guarantee it.**

## 41. Do Locks Completely Eliminate Races?

An intuitive idea is wrapping read/fill and write/invalidation in a distributed lock:

~~~text
Acquire lock(k)
  DB read / cache fill / DB write / invalidate
Release lock(k)
~~~

However:

- Every read and write code path must obey the same lock.
- Lock services add latency, contention, and an availability dependency.
- Lock TTLs can expire during GC pauses.
- A delayed write packet can still arrive after the lock moves to a new holder.
- Locks do not turn two database commits into one transaction.

To protect critical data, **conditional writes / CAS at the authoritative DB** remain core. Caches may use locks or single-flight to **reduce duplicate loads**, never treating them as proof of zero stale reads unless backed by a full protocol with fencing and strict scope.

## 42. Multi-Region or Active-Active Writes

When the data source permits concurrent multi-region writes:

~~~text
Region A commits product update A.
Region B commits product update B concurrently.
~~~

There is no clean **per-key total order** for cache versions if using local timestamps or independent counters.

Define:

- Does the source use last-write-wins, vector clocks, consensus, or another conflict resolution?
- Is there a globally ordered version or causal metadata?
- Are v20/v21 meaningful to compare across all regions?
- How do regional caches read local sources and handle replication lag?
- Do users require session consistency when switching regions?

**Numeric version comparison in Redis Lua is valid only when versions carry authoritative total order.** It cannot resolve business state conflicts left unresolved by the source DB.

## 43. Cache Correctness on Rollback, Delete, or Transaction Abort

A transaction updating a product and an outbox:

~~~text
BEGIN
  UPDATE product
  INSERT outbox
ROLLBACK
~~~

With no committed event, the cache must never receive **uncommitted** values.

For deletes:

~~~text
DB DELETE product P42 committed, new generation/version.
Invalidate cache P42.
~~~

If an old reader fetched P42 before the delete and populated the cache after invalidation, the deleted product can "reappear" in cache. Version tombstones/fences or read-source policies must stop that bug when required by contract.

### Delete Does Not Always Mean "Record Physically Gone"

In NoSQL stores with TTL, tombstones, or soft deletes:

- The source may write a marker instead of deleting physically right away.
- Queries at weaker consistency levels may observe old values briefly per DB semantics.
- Negative cache entries also have versions and lifecycles.

Designs must specify **deleted state** and versions explicitly rather than merely calling `DEL key` in Redis and ignoring the source.

## 44. Cache Stampedes and Stale Fills Must Be Tested Together

When a hot key is `DEL`ed:

~~~text
T0: 100 concurrent requests MISS.
T1: 60 readers start DB reads while source still holds v18.
T2: Writer commits v19, invalidates.
T3: Readers with v18 return and fill cache.
~~~

Single-flight can collapse 100 reads into 1, yet if that one read started before commit, it **can still refill v18 after invalidation**.

A sound plan must:

1. Coalesce readers to shield the DB.
2. Attach versions to source responses.
3. Enforce cache fences or write-version watermarks.
4. Configure appropriate TTLs and bounds.
5. Never commit invariants from cached values.

**Load shedding and consistency preservation are two distinct goals requiring separate checks.**

## 45. Measuring the Staleness Window

Define milestones:

~~~text
t_commit      = when the source write takes effect
t_invalidate  = when the cache receives/applies invalidation
t_visible     = when cache-path reads observe the new version
~~~

Latencies:

\[
L_{\text{invalidation}}=t_{\text{invalidate}}-t_{\text{commit}}
\]

\[
L_{\text{visibility}}=t_{\text{visible}}-t_{\text{commit}}
\]

### Two Distinct Indicators

- **Invalidation lag** shows how long cache maintenance takes to execute.
- **Visible freshness lag** shows how long before clients observe the new state.

After `DEL`, the cache can miss and a DB reader can read a lagging replica, so small invalidation lag **does not guarantee small visibility lag**.

### Recommended Metrics

| Metric | Question |
| --- | --- |
| Cache hit/miss rate | Is the cache effective? |
| Stale read samples | Do cache reads hold a version older than source? |
| Invalidation age/backlog | Are commit events backed up? |
| Rejected stale fills | Are version fences blocking races? |
| Cache version distribution | Which keys remain on older versions? |
| DB replica lag | How stale can source reads be? |
| Redis error rate | Are `DEL`/`SET` failing? |
| Retry/duplicate events | Is cache churn excessive? |
| Hot-key DB load post-invalidation | Are stampedes happening? |
| GC pauses / timeouts | Are Java runtime pauses widening race windows? |

**Never measure freshness solely by TTL**, because a freshly created cache entry can be populated from stale source data.

## 46. Tracing a Write Across DB and Cache

A useful trace:

~~~text
requestId=price-801
productId=P42
sourceCommitVersion=20
dbCommitAt=10:00:00.100Z
outboxEventId=evt-20
invalidationStartedAt=10:00:00.120Z
invalidationAppliedAt=10:00:00.160Z
cacheFence=20
cacheFillRejectedVersion=19
~~~

Never log full sensitive payloads. Investigating races needs **request IDs, source versions, event IDs, and state transition ordering**; comparing raw timestamps across hosts with clock skew misleads.

### Correlation

Propagate trace/span context or correlation IDs across:

~~~text
API → DB transaction → outbox → broker → invalidator → Redis
~~~

If a broker message arrives late, the event still traces cleanly back to the originating commit.

## 47. Failure Matrix and Correct Behavior

| Scenario | Risk | Appropriate safeguard |
| --- | --- | --- |
| Read before commit, fill after `DEL` | Stale resurrection | Fences/version guards; read contracts |
| W1/W2 commit in order, `SET` inverted | Cache regresses | Atomic `SET`-if-newer |
| DB commit, app crashes before `DEL` | Prolonged stale cache | Outbox/CDC, TTL, repair |
| Redis `DEL` timeout | Uncertain whether invalidation ran | Idempotent retry with backoff |
| Source read replica lag | Stale copy filled after `DEL` | Stronger reads or min version |
| Out-of-order invalidation events | Fresh cache deleted needlessly | Versioned invalidation |
| Fence TTL expires too early | Stale fill accepted | Retention bounds / revalidation |
| Local L1 misses event | Stale reads despite fresh Redis | L1 TTLs / versions / recovery |
| Query cache not invalidated | Stale/incomplete lists | Dependency maps / generations / TTL |
| Redis down during DB commit | Temporary loss of cache maintenance | Durable retries and degraded mode |
| Cache `MISS` while DB down | Cannot load fresh copy | Fail or serve stale per contract |
| Client timeout after DB commit | Duplicate business write retries | Idempotency / state lookup |
| Product deleted then recreated | Version reset bug | Generations / incarnations |
| Cache stampede | DB overload | Single-flight, bounded loaders |
| Admin edits DB outside app | No event emitted | CDC / reconciliation / governance |

## 48. Designing Fault Injection for Races

A test running `GET` sequentially after `POST` rarely catches concurrency schedules.

Add **test hooks/barriers** at:

~~~text
READ_CACHE_MISS
AFTER_DB_READ_BEFORE_CACHE_FILL
AFTER_DB_COMMIT_BEFORE_INVALIDATE
AFTER_INVALIDATE_BEFORE_RESPONSE
AFTER_REDIS_SET_BEFORE_ACK
~~~

### Test A: Stale-Fill Race

1. R misses and reads v10, **pauses before `SET`**.
2. W commits v11 and invalidates.
3. Resume R.
4. Verify the cache rejects v10 when the protocol enforces fence v11.

### Test B: Concurrent Writers

1. W1 commits v11, pauses cache update.
2. W2 commits v12 and fills cache v12.
3. Resume W1's update with v11.
4. Verify the cache does not regress.

### Test C: Lost Invalidation

1. DB commits v11.
2. Crash app before Redis `DEL`.
3. Restart relay.
4. Verify outbox/CDC repairs the cache.

### Test D: Stale Replica

1. W commits v11 at the authority.
2. `DEL` cache.
3. Force cache loader to read a replica lagging at v10.
4. Verify version fence or min-version rejects v10.

### Test E: TTL/Fence Eviction

1. W invalidates v11 and writes fence.
2. Hold old reader v10 paused.
3. Expire or evict the fence.
4. Resume old reader.
5. Verify the **known boundaries of the guarantee**—never claim the test passed if stale v10 was accepted outside contract.

## 49. Choosing Solutions by Product Requirements

| Context | Typical design worth considering |
| --- | --- |
| Slowly changing catalog | DB-first `DEL` + TTL + monitoring |
| Hot-key catalog | DB-first `DEL`/update + single-flight + version guards |
| User profiles needing read-your-writes | Session version watermarks or post-write source reads |
| Complex search/list caches | Event-driven invalidation by dependency/generation |
| Bookings / inventory | Authoritative conditional transactions; cache as hint only |
| High concurrent writes | Per-key committed versions + atomic cache CAS |
| Invalidations must survive crashes | Transactional outbox/CDC + retries + reconciliation |
| Multi-region active-active | Source conflict/ordering semantics first, cache follows |
| Ultra-staleness-sensitive reads | Bypass cache or use validated read protocols |

**No single TTL or Lua script fits every consistency level.** Start from invariants and freshness SLOs, then pick the mechanism.

## 50. Common Anti-Patterns

| Anti-pattern | Why it is wrong/incomplete | Alternative |
| --- | --- | --- |
| "DB then `DEL` is always consistent" | Commit→`DEL` and stale-fill windows exist | Define consistency contract, version guards |
| `DEL` before DB `COMMIT` | Readers refill old source data | After-commit / outbox |
| `SET` cache before DB | Exposes uncommitted writes | Source-first |
| Blind `SET` by response arrival | Older writer overwrites newer | Atomic versioned `SET` |
| Read DB then `SET` without checking version | Stale resurrection | Min version / fence |
| Relying purely on TTL | TTL restarts after a stale fill | Version / freshness policies |
| Delayed double-delete as absolute proof | Readers can stall longer than delay | Treat strictly as a heuristic |
| Local timestamps as versions | Clock skew / collisions | DB committed revisions |
| Redis `GET` version then Redis `SET` | TOCTOU inside cache | Lua / atomic primitives |
| Fence TTL too short | Old readers fill past fence expiry | Bounds / retention / revalidation |
| Ignoring replica lag | Stale copies filled after `DEL` | Source consistency / watermarks |
| Forgetting L1 caches | One app instance remains stale | Multi-tier invalidation |
| Deleting cache only by entity ID | List/search caches stay wrong | Dependency invalidation |
| Retrying DB writes on Redis errors | Duplicate business effects | Separate commit from cache outcomes |
| Relying solely on non-durable Redis Pub/Sub | Instances miss events | Recovery / TTL / versions |
| No outbox or reconciliation | Cache stays wrong after crashes | Durable events / repair |
| Single-flight as a consistency fix | Loaders can still read stale data | Combine with version guards |
| Redis lock TTL as strong guarantee | GC/network pauses expire locks | Authority CAS / fencing if needed |
| Treating cache `HIT` as stock proof | Cached availability is stale | Conditional DB commits |
| Missing cache versions in logs | Hard to trace stale windows | Log source and cache revisions |

## 51. Practice Exercises

### Exercise 1 — Describing the Race Window

Draw the timeline from `COMMIT database` to `DEL cache`. Why can a read return stale data in that gap? For catalogs vs. bookings, what behavior is acceptable?

**Hint:** depends on freshness/consistency contracts.

### Exercise 2 — Stale Resurrection

R cache-misses and reads DB v5. W commits v6 and deletes cache. R then `SET`s cache v5. Determine final DB/cache state and explain why operation order within each thread looked "correct."

**Hint:** cross-thread interleaving.

### Exercise 3 — Two Writers

W1 commits v7, W2 commits v8, W2 `SET`s cache v8 before W1 `SET`s v7. Design an atomic predicate rejecting W1.

**Hint:** `incomingVersion` must be greater than or equal to existing version per policy.

### Exercise 4 — Late Delete

E8 arrives before E7. E8 deletes cached v7, a reader fills v8, then E7 arrives and `DEL`s. Is the cache wrong? What is the performance impact?

**Hint:** cache `MISS` is not stale; versioned invalidation reduces churn.

### Exercise 5 — Transaction Callbacks

A `@Transactional` method calls Redis `DEL` before returning. Why can Redis `DEL` run before DB `COMMIT`? Propose after-commit / outbox fixes.

**Hint:** transaction interceptors commit after the method body returns.

### Exercise 6 — Process Crashes

DB commits v9, then the process crashes before invalidation. How can TTL help? What does an outbox guarantee, and what does it not guarantee about immediate visibility?

**Hint:** durable events do not erase the propagation window.

### Exercise 7 — Stale Replicas

Primary is v10, secondary is v9. W invalidates Redis after committing v10, R misses and reads secondary v9. Design a guard so v9 is not cached.

**Hint:** min source version / fence, sufficiently strong read consistency.

### Exercise 8 — TTL

Cache TTL is 60s. An old R refills v4 30s after W committed v5. Why doesn't "TTL=60s" prove every read is stale by at most 60s since commit?

**Hint:** TTL restarts when the stale `SET` runs.

### Exercise 9 — Delayed Double-Delete

Delayed delete is 500ms. R hits a 3s GC pause after reading old data. Construct a history where the second delete fails to stop the stale fill.

**Hint:** heuristics have no hard upper bound.

### Exercise 10 — DB Versions

Why is `System.currentTimeMillis()` across two app instances unsuitable as a version source? Propose an atomically incremented DB version.

**Hint:** clock offsets, collisions, steps, and per-key ordering.

### Exercise 11 — Lua CAS

Redis caches v20. Update v19 arrives late. Write version-comparison logic and explain why `GET` + `SET` across two network calls is not atomic enough.

**Hint:** TOCTOU.

### Exercise 12 — Fences

Redis fence=22, and a reader attempts to fill v21 after `DEL`. What must happen? If invalidation event v22 hasn't arrived yet, what can you conclude?

**Hint:** guarantees hold only after the fence is installed.

### Exercise 13 — Expired Fences

An old reader holds snapshot v21 for 2 minutes while fence v22 has a 30s TTL. What happens if the reader fills after 40s while cached data is also `MISS`?

**Hint:** retention assumptions are broken.

### Exercise 14 — Delete / Recreate

An old user ID reached version=100, was deleted, and a new user with the same ID starts at version=1. Why might fence v100 reject the valid new record?

**Hint:** generation / incarnation.

### Exercise 15 — Negative Caching

R reads `NOT_FOUND`, W creates the user, R fills `NOT_FOUND` after invalidation. Design an appropriate negative caching policy.

**Hint:** short TTLs and version/tombstone guards.

### Exercise 16 — L1/L2 Caches

An app uses Caffeine L1 and Redis L2. W deletes Redis, yet App B still hits L1. Design propagation/TTL and session version handling.

**Hint:** every tier can go stale.

### Exercise 17 — Query Caches

Product P42 moves from category A to B. Which list-cache keys can go wrong? Why is knowing only the new category insufficient for invalidation?

**Hint:** before/after dependencies.

### Exercise 18 — Outbox

Design a source transaction committing v25 with an outbox event. The relay crashes after publishing before checkpointing. The event is delivered twice; how do consumers avoid lowering the fence?

**Hint:** `max(fence, incoming)`.

### Exercise 19 — Read-Your-Writes

A user just updated price to v30 while the cache holds v29. Design subsequent requests carrying `minimumVersion` and handle the case where a DB replica also returns only v29.

**Hint:** bypass/wait/fail; never serve stale as fresh.

### Exercise 20 — Cache Stampedes

1,000 concurrent reads `MISS` a hot key. Single-flight reduces load, yet the loader read v4 before a v5 write. Why is a version guard still necessary?

**Hint:** coalescing does not prove freshness.

### Exercise 21 — Java Demo

Run `CacheRaceDemo.java`, modify `FencedCache.fill` to skip `minimumVersion` intentionally. Explain the changed output and what the demo does not simulate.

**Hint:** scripts/demos are not atomic across DB and Redis.

### Exercise 22 — MongoDB CAS

Two clients read product v18 and concurrently update with `expectedVersion=18`. How many updates can win under single-document conditional writes? What should the loser do?

**Hint:** conflict; controlled command retry.

### Exercise 23 — Source Read Consistency

For a NoSQL store with read replicas and eventual reads, describe how cache fills affect freshness when the source primary committed yet replicas lag.

**Hint:** caches cannot be fresher than what was read without a version gate.

### Exercise 24 — Fault Injection

Design three barrier tests: stale read before `SET`; writer commit before `DEL`; inverted cache `SET`s. Specify invariants, expected traces, and cleanup.

**Hint:** deterministic interleavings.

### Exercise 25 — Monitoring

Pick at least eight metrics/log fields to investigate "Redis returns v17 even though the database committed v19." Distinguish invalidation lag, stale fills, replica lag, and cache versions.

**Hint:** source version, event ID, fence, rejected cache fill counts.

### Exercise 26 — Strong Bookings

Search/Redis shows one apartment left, while the authoritative DB is sold out. Design the booking API to prevent double-booking; where is the cache used?

**Hint:** cache as hint; commit via DB transaction/CAS.

### Exercise 27 — Multi-Region

Two regions update the same product, each generating versions from a local counter. Why can Redis Lua max-version fail? What is needed from the source?

**Hint:** authoritative total order / conflict resolution.

### Exercise 28 — Reconciliation

An invalidation event was lost past retention, leaving the cache at v12 while DB is at v15. Design a rate-limited job to detect and repair drift.

**Hint:** version comparison, targeted repair, TTLs.

### Exercise 29 — Choosing a Strategy

Compare DB-first `DEL`, DB-first versioned `SET`, delayed double-delete, outbox invalidation, and cache bypass across correctness, latency, memory, and operations.

**Hint:** no single solution fits all SLOs.

### Exercise 30 — End-of-Chapter Design

Design caching for `GET /products/{id}` and `PATCH /products/{id}/price` requiring:

1. Database as source of truth.
2. Conditional versioned price updates.
3. Retried requests never apply writes twice.
4. Old readers never overwrite newer cache versions **once the fence is applied**.
5. Caching supports 10,000 reads/s on hot keys.
6. Redis downtime never misreports business writes as rolled back.
7. Outbox/CDC retries survive crashes.
8. Freshness SLOs, metrics, degraded modes, and reconciliation exist.

Draw sequence diagrams for writes, cache misses, and events; build a fault matrix covering read-fill races, DB replica lag, Redis unavailability, and app restarts.

**Hint:** separate **authoritative correctness** from **derived cache freshness** and **recovery latency**.

## 52. Pre-Deployment Review Checklist

1. Where is the source of truth for each field and invariant?
2. Do cache entries carry source versions/generations?
3. Does invalidation happen strictly **after** the DB write truly commits?
4. Can crashes happen between commit and `DEL`? What handles recovery?
5. Can a reader that read pre-commit fill after invalidation?
6. Can DB replica reads be stale after commit?
7. Can two writers send cache `SET`s out of order?
8. Are cache CAS/version checks atomic?
9. Are fence versions issued by the authoritative source?
10. If fences vanish via TTL/eviction/restart, what remains of consistency?
11. Are duplicate or out-of-order invalidation events safe?
12. Are query caches and local L1 caches included in invalidation scope?
13. Are negative caching, delete/recreate, and generations handled?
14. Are idempotency keys used for authoritative retries?
15. Can cache outages be mistaken for DB commit failures?
16. Is TTL treated accurately as time since fill, not an absolute freshness guarantee?
17. Is delayed double-delete documented as a heuristic rather than a proof?
18. Are single-flight/backpressure guarding DB hot keys?
19. Are invalidation lag, stale fills, and source/cache versions monitored?
20. Have deterministic race injections and long GC pauses been tested?
21. Is there a repair/reconciliation runbook for dropped events?
22. Do booking/payment paths decide at the authoritative DB?

**If a design consists only of "UPDATE database; DEL Redis" without explaining stale fills after `DEL`, crashes before `DEL`, and read replica lag, it has not adequately modeled the race windows.**

## 53. Summary

Key principles to remember:

1. **Writing the database then deleting the cache** is generally safer than deleting before commit, yet still leaves a **commit→invalidation window** and **stale fills after invalidation**.
2. **Stale reads refilling the cache after `DEL`** are a race independent of writer-side ordering; cache-aside cannot ignore readers.
3. **DB-first `UPDATE` cache** also races when multiple writers and Redis calls arrive out of order; use atomic version guards against stale overwrites.
4. **Versions must originate from authoritative commits**, never local wall clocks as total order. Delete/recreate flows need lifecycle generations.
5. **Version fences** reject stale fills **after the fence is applied**, yet do not eliminate the window before events reach the cache and carry retention/eviction assumptions.
6. **TTLs and delayed double-deletes are risk-limiting tools**, not atomic transactions or proofs of linearizability.
7. **Outboxes/CDC enable replaying invalidations after crashes**, yet still introduce duplicates, reordering, and propagation lag; consumers must be idempotent and paired with reconciliation.
8. **Multi-tier and query caches widen invalidation scope**; account for dependencies, before/after fields, and tenant authorization.
9. **Single-flight, backpressure, and TTL jitter protect load** after invalidation, yet do not maintain consistency on their own.
10. **Critical business state must be decided at the authoritative source** via conditional writes/transactions; caches are derived representations governed by freshness contracts.

**Practical rule:** when reviewing any "write DB then delete/update Redis" flow, trace at least three schedules: **an old reader filling after `DEL`; two writers updating the cache out of order; and an app crash right after DB `COMMIT`**. Only when your design explains all three schedules, states permitted staleness bounds, and provides a verifiable recovery path can you say caching is properly governed for your NoSQL system.
