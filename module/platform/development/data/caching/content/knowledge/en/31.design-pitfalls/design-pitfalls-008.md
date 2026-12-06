# Assuming Cache Deletion After Writes Eliminates All Races

> **Module:** DATA_CACHING · **Chapter:** Design Pitfalls
>
> A familiar cache-aside implementation updates the database first and then deletes the cache:
>
> `UPDATE database → COMMIT → DELETE cache key`
>
> This pattern is generally better than deleting the cache before writing to the source, yet **it does not guarantee that all races between readers and writers disappear**. A reader may have read an older snapshot from the database before the writer committed, paused, and then written that snapshot into the cache *after* the writer already deleted the key. Even a well-timed invalidation can still be overwritten by an in-flight loader. Across multiple pods, the Redis key may have been deleted while Caffeine L1 on another pod still holds the old entry; events may arrive out of order, get lost, or be applied before the source transaction commits.
>
> This lesson dissects the hidden assumptions behind "delete cache after write and you're safe," demonstrates the interleavings that cause stale repopulation, separates transaction-ordering bugs from stale-loader bugs, and presents appropriate remedies: after-commit/outbox, versioned keys, revision fences/CAS, tombstones, monotonic invalidation, bounded staleness, and concurrency testing. The goal is choosing **guarantees matched to the freshness contract**, rather than assuming every cache requires strict linearizability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `UPDATE → COMMIT → DELETE` does not automatically stop an older reader from writing back a pre-commit value.
2. Distinguish stale hits, stale repopulation, pre-commit eviction, out-of-order invalidation, and replica lag.
3. Identify transaction boundaries: database commit, event publish, cache delete, L1 invalidation, and response visibility.
4. Understand why single-flight, Redis `DEL`, Spring `@CacheEvict`, TTL, and distributed locks alone fail to prevent every interleaving.
5. Choose among cache-aside eventual consistency, after-commit invalidation, transactional outbox/CDC, versioned namespaces, and revision fences.
6. Design idempotent, monotonic, versioned/generation-aware, and replayable invalidation.
7. Coordinate Caffeine L1, Redis L2, query caches, negative caches, HTTP/CDN, and derived caches sharing underlying data.
8. Define freshness contracts per data class: catalog display, read-your-writes, inventory, pricing, authorization, and transactional workflows.
9. Test deterministic races with latches/barriers, verifying source revisions, cache namespaces, and actual HTTP responses.
10. Build an operational runbook for stale caches, invalidation lag, and lingering stale loaders.

**Central question:** Once a writer commits revision 42 and deletes the cache, what stops a reader that already fetched revision 41 earlier from writing revision 41 back? If the only answer is "we deleted the cache," the design still has a race window.

## 2. Cache-Aside and the Hidden Assumption Behind DELETE

### 2.1. Basic Read/Write Pattern

~~~text
READ(key):
  value = cache.GET(key)
  if value exists:
      return value

  value = database.READ(key)
  cache.SET(key, value)
  return value

WRITE(key, newValue):
  database.UPDATE(key, newValue)
  database.COMMIT()
  cache.DELETE(key)
~~~

This pattern has clear virtues: the database is the authoritative source of truth; caches are regenerable copies; writers avoid synchronously updating DB and cache inside one distributed transaction. Yet it hides a commonly overlooked assumption: **once `DELETE` completes, no stale write can still reach the cache**.

That assumption breaks whenever a reader started loading before the writer committed and still holds permission to write to the cache after `DELETE`.

### 2.2. DELETE Affects Only Currently Existing State

Deleting a cache key means: "remove the entry present when this command runs." By default, it does not:

- Cancel in-flight source reads running in other processes.
- Cancel pending refresh callbacks or futures.
- Block subsequent `SET` commands carrying older snapshots.
- Clear Caffeine L1 on other JVMs.
- Purge HTTP/CDN/browser caches holding responses.
- Guarantee every subscriber received an invalidation event.
- Guarantee future cache fills read from a replica caught up to primary.

Therefore, **deleting a value does not revoke the right to write that old value in the future**.

### 2.3. Three Events That Must Not Be Equated

| Event | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| DB `COMMIT` succeeds | Source transaction committed per DB semantics | Caches are invalidated everywhere |
| Cache `DEL` succeeds | Cache server processed the key deletion | No stale loaders or stale L1 entries remain |
| A new reader sees the new revision | That checked reader path observed the new version | All queries, pods, and clients have converged |

Designs must state **scope**: one key in Redis, one JVM, the whole cluster, one tenant/dataset, or the full read path from browser to DB.

## 3. Classic Race: Stale Repopulation After DELETE

### 3.1. Interleaving

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Cache
    participant D as Database
    participant B as Writer B
    A->>C: GET product:982
    C-->>A: MISS
    A->>D: SELECT product 982
    D-->>A: ACTIVE, revision 41
    Note over A: Pauses before cache SET
    B->>D: UPDATE status=INACTIVE
    B->>D: COMMIT revision 42
    B->>C: DEL product:982
    C-->>B: 1 key deleted
    Note over A: Old reader resumes
    A->>C: SET product:982 = ACTIVE, rev41
    A-->>A: Returns snapshot rev41
    Note over C: Cache holds revision 41 again
~~~

Key ordering:

1. Reader A misses the cache and reads DB revision 41.
2. A pauses after the source read and before the cache fill.
3. Writer B updates the source and commits revision 42.
4. B deletes the key; the cache confirms deletion.
5. A resumes and writes snapshot revision 41 into the freshly cleared key.
6. Reader C arrives later and hits revision 41.

**`DELETE` succeeded. The database `COMMIT` succeeded. Yet the cache is stale again.** Redis did not drop `DEL`; the design flaw is letting a stale candidate write to the current key after invalidation.

### 3.2. Why Simple Tests Miss This Bug

When source reads take milliseconds, the `SELECT`-to-`SET` window is narrow. Sequential tests (`get -> update -> delete -> get`) have no concurrent old reader suspended in flight. Stress tests hit it sporadically yet fail to reproduce deterministically. You must place a test barrier right after the source read returns the old revision and before the cache put executes.

### 3.3. Stale Hit vs. Stale Repopulation

- **Stale hit:** the cache still holds revision 41 after writer commits 42 because invalidation has not run or reached the reader yet.
- **Stale repopulation:** the key was deleted post-commit, then an older loader puts revision 41 back.
- **Stale refresh overwrite:** a slow refresh task reading revision 41 overwrites a faster task that already wrote revision 42.
- **Replica-stale fill:** a cache miss happens after epoch 42, yet the loader reads a lagging replica at revision 41 and writes it into the active key.

Each form needs distinct tests and safeguards.

## 4. Another Race: Deleting Before Transaction Commit

Calling `DELETE` right after `repository.save()` is not necessarily after database commit. If cache eviction runs while the transaction remains open, another reader can miss and load the previous committed state.

### 4.1. Early Eviction Schedule

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN
    W->>D: UPDATE product (not yet COMMITted)
    W->>C: DEL product:982
    R->>C: GET => MISS
    R->>D: SELECT in separate transaction
    D-->>R: committed revision 41
    R->>C: SET revision 41
    W->>D: COMMIT revision 42
    Note over C: Cache holds revision 41 post-commit
~~~

Here the reader does not even start before the writer. The writer deletes the key **before** new data becomes visible, letting a concurrent reader populate the stale value during the gap.

### 4.2. `save()` Does Not Equal `COMMIT`

In Spring/JPA:

- `repository.save(entity)` may only stage changes in the persistence context.
- SQL may flush prior to commit while the transaction stays open.
- Other transactions cannot see uncommitted writes under standard isolation levels.
- AOP advisor ordering and transaction boundaries govern when cache annotations execute.

Distinguish method return, flush, and commit. When business rules require post-commit invalidation, bind events to the transaction boundary and verify the runtime configuration.

### 4.3. What Does After-Commit Fix?

Post-commit eviction stops new readers from missing while the source transaction is still open. However, it **does not** stop an older reader that already read pre-commit and writes post-eviction (Section 3). `AFTER_COMMIT` is an essential ordering improvement, not a fence against lingering loaders.

## 5. Two Concurrent Writers: Cache Deletion Does Not Establish Version Order

Suppose two writers update the same entity:

~~~text
W1: reads state 10
W2: reads state 10
W1: commits state 11
W1: DEL cache
W2: commits state 12
W2: DEL cache
R : loads state 12 -> SET cache state 12
W1: delayed async cache action/refresh callback writes state 11
~~~

If cache writes obey "last network call wins," revision 11 overwrites revision 12. Distributed systems cannot treat network arrival timestamps as business order. Derive monotonic version/revision numbers from the source and ensure cache writers reject **versions older than already known**.

### 5.1. Database Lost Updates Are a Separate Layer

If two writers skip optimistic locking, compare-and-set, or proper isolation, the DB loses updates before caching even enters the picture. Cache invalidation cannot fix source lost updates. Source concurrency and cache concurrency require separate invariants:

| Layer | Invariant |
| --- | --- |
| Database write | No lost updates; revisions advance strictly within scope |
| Cache fill | Lower revision never overwrites higher revision |
| Invalidation | Generations never roll backward; committed changes are never dropped |
| Reader | Never serves a version below caller's required minimum revision |

### 5.2. Out-of-Order Invalidation

If event revision 43 arrives before event 42, a handler doing `currentVersion = event.version` rolls `currentVersion` backward from 43 to 42. Invalidation handlers must be **idempotent and monotonic**, e.g., `current = max(current, eventRevision)` within one ordering domain.

## 6. Why Some "Quick Fixes" Are Insufficient

| Approach | Helps With | Still Missing |
| --- | --- | --- |
| `DEL` after commit | Removes current entry | Stale loaders can still `SET` after `DEL` |
| Short TTL | Caps retention in normal flow | Allows stale fills right after commit; fails strict read-your-writes |
| Single-flight | Coalesces same-key loads per instance/provider | Does not synchronize writers with loaders or cross-pod loads |
| Redis distributed lock | Cuts concurrent loaders | Lease expiry, stale owners, and source revisions still need fencing |
| `@CacheEvict` | Integrates invalidation with Spring Cache | Transaction timing and cross-pod semantics need verification |
| `@Cacheable(sync=true)` | Synchronizes same-key loading per provider | Does not share a transaction with DB |
| Retry `DEL` a few times | Recovers some transient failures | Cannot block a stale `SET` arriving after the final `DEL` |
| `FLUSHALL` | Wipes active Redis keyspace | Stops zero loaders, misses Caffeine L1, triggers cold-cache storms |

### 6.1. Why "Delete a Second Time" Still Falls Short

Some designs use delayed double-delete: delete cache, sleep briefly, delete again. While that narrows the window for lingering loaders, **a sleep timer never proves all loaders have finished**. If a source query hangs, a network partition occurs, or a refresh future runs longer than the delay, the stale fill still lands after the second delete. It also adds latency and DB/cache churn without solving replica lag or multi-pod L1s.

Delayed double-delete can serve as a risk-reduction heuristic where bounded staleness is acceptable and load times are tightly bounded, yet must never be presented as a general correctness guarantee.

### 6.2. Why TTL Does Not Replace Invalidation

TTL counts from cache insertion time, not necessarily source commit time. A loader reads snapshot 41, stalls for 2 minutes, and writes it with a 60-second TTL—revision 41 survives another full minute **past the late insertion**, violating a hard commit-relative freshness age. Hard age enforcement needs source commit timestamps, revisions, or epoch gates, not TTL alone.

## 7. Define the Freshness Contract Before Choosing a Solution

Not every cache needs linearizability. Specify which data may be stale, for how long, and whether callers can demand a minimum revision.

| Data Type | Typical Contract | Read Behavior |
| --- | --- | --- |
| Catalog description / public image | Bounded eventual consistency | Brief staleness allowed; TTL + invalidation + repair |
| Search results / list membership | Eventual per dataset generation or snapshot cursor | Avoid mixing pages/revisions outside contract |
| User preferences | Read-your-writes for the updating caller | Minimum revision / session token |
| Price quote | Revision/expiry tied to quote; confirmed at checkout | Cache is hint; authority verifies |
| Inventory availability | Cached hint with hard age; atomic reserve at source | Never treat cache hit as holding stock |
| Authorization / permission revoke | Strict freshness, often fail closed when unverifiable | Never serve stale allow for sensitive actions |
| Feature flags / config | Versioned rollout, bounded propagation delay | Monotonic generations and rollout gates |

### 7.1. Four Questions to Answer

1. **Scope:** does revision apply to an entity, tenant, projection, or whole dataset?
2. **Freshness:** what is max staleness after commit? Is read-your-writes required?
3. **Failure:** if invalidation, cache metadata, or source is unavailable, serve stale, retry, or error?
4. **Visibility:** is reader scope one JVM, all pods, Redis L2, CDN, or browsers too?

Never pick one module-wide TTL and call it a universal contract.

## 8. Foundational Measures: After-Commit Invalidation and Transactional Outbox

### 8.1. Bind Invalidation to Committed Transactions

In Spring, emit an application event tied to the transaction and evict after commit:

~~~java
// ProductChanged.java
public record ProductChanged(long productId, long revision) {}
~~~

~~~java
// ProductService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void deactivate(long id) {
        long revision =
                repository.deactivateAndAdvanceRevision(id);
        events.publishEvent(new ProductChanged(id, revision));
    }
}
~~~

~~~java
// ProductCacheListener.java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productCards");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
~~~

Caveats on this illustrative snippet:

- `deactivateAndAdvanceRevision` must update status and revision within the same DB transaction.
- The listener fires after the Spring transaction commits; verify fallback behavior if invoked without an active transaction.
- `CacheManager`/region names must match the reader path.
- In-process events are lost if the process crashes post-commit before the listener finishes.
- `AFTER_COMMIT` still does not block older loaders that already read an earlier snapshot.

This fixes **evict-before-commit**, yet is not a full cure for stale repopulation.

### 8.2. Transactional Outbox Bridges the DB–Event Gap

When invalidation must survive crashes, insert an outbox row **in the same transaction** as the domain write:

~~~sql
BEGIN;

UPDATE products
SET status = 'INACTIVE',
    revision = revision + 1
WHERE id = 982
RETURNING revision;

INSERT INTO outbox_events(
    event_id, aggregate_type, aggregate_id,
    aggregate_revision, event_type, payload
)
VALUES (
    'evt-982-42', 'Product', '982',
    42, 'ProductChanged', '{"productId":982,"revision":42}'
);

COMMIT;
~~~

This assumes revision 42 came from the update result and the payload was constructed dynamically. Production code must use proper schemas, parameterized SQL, and unique event IDs—never hardcode revisions.

An outbox relay/CDC reads committed events and dispatches them to cache-invalidation consumers. If the relay crashes post-publish before checkpointing and redelivers, consumers must be **idempotent**. If a consumer goes offline, missed events replay within retention.

### 8.3. Outbox Alone Does Not Block Old Loaders

Outbox ensures source changes and event records commit atomically. Yet if the consumer simply runs:

~~~text
on ProductChanged(rev42):
    DEL product:982
~~~

an older loader can still execute `SET rev41` after `DEL`. Outbox solves **delivery durability**, not **cache write ordering**. Pair outbox with versioned namespaces, revision fences/CAS, or reader gates to stop stale fills.

### 8.4. Event Handlers Must Be Idempotent and Monotonic

~~~text
on ProductChanged(id, eventRevision):
    currentFloor = readFloor(id)
    newFloor = max(currentFloor, eventRevision)
    advanceFloorAndInvalidateAtomically(id, newFloor)
~~~

Duplicate revision 42 events must cause no harm; late revision 41 arriving after 42 must never lower the floor. Revisions must share one ordering domain; after DB restores/forks, use source generation/incarnation IDs so revisions from divergent histories are never compared directly.

## 9. Versioned Keys: Turning Invalidation Into a Namespace Switch

One way to prevent old loaders from overwriting active entries is embedding version/dataset epochs in cache keys:

~~~text
Before update:
  product:982:epoch:41

After commit:
  product:982:epoch:42
~~~

An older reader started during epoch 41 can only populate `epoch:41`. New readers resolve canonical `epoch:42` and ignore `epoch:41`. Legacy entries linger until TTL/eviction without polluting the active namespace.

### 9.1. Generation Switch Flow

~~~mermaid
sequenceDiagram
    participant A as Old Reader
    participant C as Cache
    participant D as Source
    participant B as Writer
    A->>D: Read snapshot rev41
    Note over A: Pause before fill
    B->>D: COMMIT rev42
    B->>C: Advance canonical epoch to 42
    A->>C: SET key epoch41 = rev41
    Note over C: Old namespace only
    C->>C: New reader resolves epoch42
    C-->>C: Lookup key epoch42
~~~

### 9.2. Never Read the Epoch From the Invalidated Cache Itself

If readers fetch the current epoch from an un-invalidated local cache, they stay stuck on `epoch:41` even after Redis moves to `42`. Epochs must come from metadata with clear freshness guarantees: DB/source watermarks, controlled metadata stores, durable events + per-pod reconciliation, or caller-supplied minimum revisions. Local epoch caching is safe only inside permitted stale windows with hard expiry and repair.

### 9.3. Key Epochs and Entity Revisions Can Differ

Entity revisions bump only when that specific entity changes; query results depend on many rows or joined tables. In an `ACTIVE products` list, an entity flipping from `INACTIVE` to `ACTIVE` alters membership even though none of the previously returned rows changed. Query caches typically need **dataset/query generations** or dependency versions covering the whole query space, not just revisions of currently listed IDs.

### 9.4. Costs of Versioned Keys

- Coexisting generations raise Redis memory and key counts.
- Epoch lookups can add a dependency/hop on the read path.
- Epoch updates must be monotonic and survive failovers.
- Legacy keys still need TTLs or scoped garbage collection.
- Frequent epoch bumps slash hit rates and spike source misses.

Versioned keys solve stale-fill races cleanly, yet still require capacity planning, admission rules, and source rate limits.

## 10. Revision Fence / CAS: Accept Candidates Only at or Above the Floor

When architecture requires a single current key, store a **minimum accepted revision** (fence) alongside cache state. Cache fills succeed only if the candidate revision is at least the floor and current stored value.

### 10.1. Model

~~~text
floor = 42
currentValueRevision = absent

Candidate rev41:
  41 < 42 -> REJECT

Candidate rev42:
  42 >= 42 -> ACCEPT

Candidate rev43:
  43 >= 42 -> ACCEPT
~~~

Floor verification and value insertion must be **atomic** within the protected cache store. Doing `GET floor` in Java, comparing locally, and sending a separate `SET value` leaves a race where a writer advances the floor in between.

### 10.2. Redis Lua: Advance Fence and Clear Value

Suppose a single Redis hash per scoped entity/tenant holds `floor`, `valueRevision`, and `payload`. Both operations target that hash key:

~~~lua
-- advance_and_invalidate.lua
-- KEYS[1] = hash for one scoped cached object.
-- ARGV[1] = committed revision from authoritative source.
local incoming = tonumber(ARGV[1])
if incoming == nil or incoming < 0 then
    return redis.error_reply("invalid revision")
end

local current = tonumber(redis.call("HGET", KEYS[1], "floor") or "-1")
if incoming <= current then
    return 0 -- duplicate or older event; never lower floor
end

redis.call("HSET", KEYS[1], "floor", tostring(incoming))
redis.call("HDEL", KEYS[1], "payload", "valueRevision")
return 1
~~~

### 10.3. Redis Lua: Fill Only If Revision Is Current

~~~lua
-- try_fill.lua
-- KEYS[1] = same hash as advance_and_invalidate.
-- ARGV[1] = candidate revision; ARGV[2] = serialized payload.
local candidate = tonumber(ARGV[1])
if candidate == nil or candidate < 0 then
    return redis.error_reply("invalid candidate revision")
end

local floor = tonumber(redis.call("HGET", KEYS[1], "floor") or "-1")
local current = tonumber(
    redis.call("HGET", KEYS[1], "valueRevision") or "-1")

if candidate < floor or candidate < current then
    return 0 -- stale candidate rejected
end

redis.call("HSET", KEYS[1],
    "valueRevision", tostring(candidate),
    "payload", ARGV[2])
return 1
~~~

Because each Lua script executes atomically in Redis for that hash, applying event 42 first causes loader 41 to be rejected. If loader 41 fills first, event 42 raises the floor and deletes the value. Note that these scripts do not share an atomic transaction with the DB; an eventual-consistency window still exists between DB commit and event application. Readers carrying `minimumRevision=42` must still be gated at the API/loader if staleness inside that window is disallowed.

### 10.4. Fences Must Not Be Deleted With the Value

Running `DEL hash` during cleanup erases `floor=42`, allowing old loader `rev41` to succeed as if no update ever occurred. Give fences their own lifecycle:

- Retain floors longer than the maximum lifetime of in-flight loaders and retry windows.
- Or switch to versioned namespaces/generations for safer cleanup.
- Never let a fence TTL expire while old tasks still hold write paths.
- Reconcile fences against source watermarks after Redis failover/restore.
- Respect Redis Cluster hash-slot rules if multi-key Lua scripts are ever used.

### 10.5. Revisions Must Be Trustworthy

Never let clients submit arbitrary revisions to bump floors; only authoritative writers/consumers advance them. Candidate revisions must originate from the true source snapshot—not `cachedAt`, wall clocks, or request timestamps. Entity-level revisions must never be compared across distinct domains/epochs.

## 11. Tombstones and Negative Caches

Physical `DELETE` removes the key entirely, whereas in some designs a **tombstone** (deletion/version marker) is safer than discarding metadata:

~~~text
product:982:
  state = TOMBSTONE
  floor = 42
  expiresAt = ...
~~~

Old loader `rev41` sees `floor=42` and cannot repopulate. Tombstones also explicitly distinguish deleted entities from ordinary cache misses.

### 11.1. When Are Tombstones Useful?

- Entities were deleted while old loaders may still be running.
- Negative caches must distinguish "absent as of revision X" from "never queried."
- Event invalidation needs to preserve a version fence after deleting the payload.
- Replication/CDC needs idempotency when delete events arrive multiple times.

### 11.2. Tombstones Also Require Retention and Scope

Keeping tombstones forever for every ID causes unbounded metadata growth; expiring them too soon lets old loaders resurrect deleted entities. Base retention on max in-flight/retry lifetimes, event replay windows, and source reconciliation. With tenant/dataset generations, advancing epochs retires whole namespaces without per-key tombstones.

### 11.3. Negative Caches Have Races Too

Reader A looks up an absent ID, gets `Missing`, and pauses before filling. Writer B inserts the entity, commits, and deletes the negative cache key; A resumes and writes `Missing` late. Subsequent requests keep seeing `404`. Negative entries must carry dataset/entity generations or fences just like positive values—never cache timeouts, permission errors, or replica lag as `Missing`.

## 12. Spring Cache: Annotations Do Not Create Distributed Transactions

### 12.1. `@CacheEvict` and Transaction Ordering

~~~java
@Transactional
@CacheEvict(cacheNames = "productCards", key = "#id")
public void updateProduct(long id, String name) {
    repository.updateName(id, name);
}
~~~

This snippet expresses intent yet cannot guarantee eviction waits until post-commit under every advisor setup. Verify Spring version, proxy mode, transaction manager, advisor ordering, and cache provider. Evicting before commit lets concurrent readers reload pre-commit state.

### 12.2. `AFTER_COMMIT` Events

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    cacheManager.getCache("productCards")
            .evict(event.productId());
}
~~~

This cleanly avoids pre-commit eviction in a Spring app publishing events inside a transaction. Still, in-process listeners lose events if the JVM crashes post-commit, and stale loaders can refill afterward. Use outbox/CDC for durability and revision fences/versioned keys against stale fills.

### 12.3. `@Cacheable(sync=true)` Covers Loading Only

`@Cacheable(sync=true)` instructs providers to synchronize same-key loading where supported. It curbs stampedes yet does not join database writes and cache evictions into one transaction, nor sync Caffeine L1 across pods. Never equate "single loader" with "loader guaranteed to see the latest version."

### 12.4. Transaction-Aware Cache Managers

A transaction-aware cache decorator can defer certain `put`/`evict`/`clear` calls until after commit for supported operations and providers. It still does not make Redis and DB commits atomic, create durable events, or stop lingering stale loaders. Test every API (`get(key, Callable)`, `putIfAbsent`, `evict`, `clear`) on your exact versions instead of assuming uniform behavior.

### 12.5. Self-Invocation and Cache Proxies

In Spring proxy mode, calling a `@Cacheable` method from inside the same bean bypasses the proxy. Warm-up code calling internal methods directly may appear to run Spring Cache while skipping cache interceptors entirely. Route warmup/read/write calls through bean proxies and test public service APIs.

## 13. Multi-Tier Caches: Deleting Redis Does Not Delete Caffeine

### 13.1. Each Pod Has Its Own L1

~~~mermaid
flowchart TD
    W["Writer commits revision42"] --> O["Outbox / invalidation event"]
    O --> R["Redis L2: advance epoch / invalidate"]
    R --> A["Pod A Caffeine L1"]
    R --> B["Pod B Caffeine L1"]
    R --> C["Pod C Caffeine L1"]
    A --> X["Reader A"]
    B --> Y["Reader B"]
    C --> Z["Reader C"]
~~~

Redis `DEL` touches L2 only. If Pod B holds `rev41` in Caffeine L1, requests hitting B serve `rev41` without contacting Redis. Propagate or reconcile L1 via pub/sub + replay, durable event consumers, epoch checks, hard max-age caps, or read-time validation.

### 13.2. Pub/Sub Does Not Replay for Offline Subscribers

A pod offline when an event fires misses the broadcast. Redis Pub/Sub gives low-latency notifications without durable logs; pair it with Streams/Kafka/outbox checkpoints or periodic canonical-epoch checks. When pod convergence cannot be proven, restrict reads/traffic per freshness policy.

### 13.3. L1 Invalidation Has Races Too

A local loader on Pod B read `rev41` and stalled. Pod B receives `event42` and evicts L1. The stalled loader resumes and writes `rev41` into Caffeine—leaving Pod B stale even when Redis L2 and all other pods moved to `42`. Local cache writers need revision/epoch guards on `put`, or read gates before serving hits.

### 13.4. HTTP Caches / CDNs Are an Independent Layer

Backend invalidation does not purge browser or CDN responses. When endpoints emit `Cache-Control: max-age`, `s-maxage`, `stale-while-revalidate`, ETag, or surrogate keys, design edge invalidation/purge paths and edge freshness contracts. A versionless URL can keep returning stale bodies long after Redis updated. Avoid shared HTTP caching on private/user-specific data, set proper `Vary`/auth policies, and never use CDN purges as a substitute for source consistency.

## 14. Single-Flight and Distributed Locks Cut Duplicate Work Without Replacing Revision Fences

### 14.1. Single-Flight Solves Same-Key Stampedes

When 500 requests miss `product:982`, single-flight merges them into one loader within that instance/provider, cutting DB QPS. Yet if that single loader read `rev41` pre-commit and writes post-invalidation, stale repopulation still happens.

**Fewer loaders do not guarantee loaders cannot be stale.**

### 14.2. Leased Locks Can Let Stale Owners Resume

A loader holds a 5-second Redis lock, yet the source query stalls for 8 seconds. The lease expires; Loader B acquires a fresh lock, reads `rev42`, and populates the cache. Loader A finishes later and writes `rev41`. Checking lock tokens without verifying at write time fails to stop A.

### 14.3. Fencing Tokens for Distributed Locks

Lock services can issue monotonically increasing tokens per grant: A receives 100, B receives 101. Cache/source writers accept writes only with tokens no older than the highest seen. Verify tokens **at the destination write point**, not merely before calling Redis—making fencing tokens far stronger than a boolean "held lock."

Still, lock grant order does not equal database commit order. Where business correctness depends on DB commit revisions, check source version/generation too without conflating the two sequences.

### 14.4. When Are Locks Still Useful?

- Reducing hot-key source loads across pods.
- Preventing duplicate warm-up coordinators on the same manifest shard.
- Bounding duplicate refreshes within lease windows.
- Serializing expensive batch jobs.

Treat locks as **load control** paired with revision/epoch validation and idempotent writes, never as proof that cached data is current.

## 15. Query Caches and Dependency Invalidation: Deleting Entity Keys Is Not Enough

### 15.1. Entity Caches and Query Caches Are Distinct Datasets

Suppose we cache an entity:

~~~text
product:982 -> {status=INACTIVE, revision=41}
~~~

and a query cache:

~~~text
products:status=ACTIVE:sort=price:page=0 -> [101, 205]
~~~

When product 982 switches from `INACTIVE` to `ACTIVE`, deleting `product:982` does not touch the query entry, which never listed ID 982. Active product listings continue omitting the newly active product.

### 15.2. Changes That Alter Query Membership

- A new entity is `INSERT`ed matching the filter.
- An entity changes status, category, or tenant visibility.
- An entity is `DELETE`d and must leave lists/counts.
- A joined/lookup table changes, altering projections.
- A sort field updates, shifting items across pages.
- Access permissions change, altering visible rows.

When query keys depend solely on filter strings and page numbers, invalidating only IDs found in cached results misses newly qualifying entities.

### 15.3. Dataset Epochs or Dependency Generations

A clean pattern embeds a dataset/query-family generation:

~~~text
products:active:v7:epoch:418:sort-price:page0
products:active:v7:epoch:419:sort-price:page0
~~~

Writers modifying dependencies advance the epoch; new readers query the new epoch. Old-generation entries expire via TTL without polluting active lookups. For large datasets, partition epochs by tenant, category, or query family so small edits do not invalidate the whole system.

### 15.4. Design the Invalidation Graph

One entity edit can affect:

~~~text
Product 982:
  - product detail
  - category listing
  - active products count
  - search index
  - recommendation features
  - tenant-specific pricing projection
  - CDN product page
~~~

Do not delete every dependency synchronously inside the writer request. Use domain events, dataset generations, reverse dependency indexes, or paced recomputation. Map **what depends on each mutation** and each projection's freshness budget.

### 15.5. Pagination and Snapshot Cursors

If page 0 reads epoch 418 while page 1 reads epoch 419, items duplicate or vanish when a new product inserts near the top of the sort order. For consistent pagination, bind cursors to snapshot/generation tokens across pages, or explicitly document/handle live-shift semantics in API/UI contracts. Deleting cached pages by page number alone never guarantees consistency.

## 16. Write-Through, Write-Behind, and Cache-Aside: No Strategy Is Immune to Races

### 16.1. Cache-Aside

Writers update DB then invalidate cache; readers fill on miss. Clear DB authority and easy cache rebuilds; vulnerable to dual-write gaps, stale repopulation, post-invalidation miss bursts, and coordination complexity.

### 16.2. Write-Through

Writers update cache and DB behind one abstraction. Can cut post-write misses if ordering and revisions are enforced, yet without distributed transactions across DB and cache you still risk:

- Cache updates, DB rolls back or fails.
- DB commits, cache write fails.
- Cache `rev42` overwritten by a lagging async fill of `rev41`.

Write-through **does not make DB and Redis atomic**; versioned/CAS writes, outbox/repair, and a clear source of truth remain necessary.

### 16.3. Write-Behind / Write-Back

Applications write cache/queues first and flush asynchronously to DB later. Cache temporarily holds uncommitted state—requiring durability, retries, ordering, idempotency, backpressure, and crash recovery. Never treat un-flushed write-behind cache values as committed business state; races risk both stale reads and lost writes.

### 16.4. Choosing a Strategy by Failure Model

| Strategy | Advantage | What Must Be Protected |
| --- | --- | --- |
| Cache-aside | Simple, DB is clear authority | Stale fills, dual-write gaps, invalidation delivery |
| Write-through | Cache updates inline on writes | Partial DB/cache failures, revision ordering |
| Write-behind | Fast writes, batching | Durability, replay, ordering, data loss |
| Refresh-ahead | Cuts miss latency | Stale refresh overwrites, worker backlogs, source budgets |
| Versioned namespace | Old loaders cannot write active keys | Epoch authority, retention, metadata availability |

Never pick a strategy name as a magic guarantee. Test exact interleavings and failure modes in your implementation.

## 17. Commonly Overlooked Timing Boundaries and Edge Events

### 17.1. Cache Fill Starts Pre-Commit and Finishes Past Hard TTL?

TTL begins at cache insertion, not when the source read started. A slow source read can fetch a stale snapshot and insert it with a fresh TTL. When enforcing hard age from source snapshot time, embed `sourceAsOf` or trusted revisions and check remaining freshness before filling and serving.

### 17.2. Source Replica Lag

After `epoch:42` publishes, a reader misses the new key and hits a lagging replica still at `rev41`. Writing `rev41` into `epoch:42` corrupts the versioned namespace. Enforce minimum revision gates, wait for replica watermarks, route strict reads to primary, or error/retry per contract.

### 17.3. Late Event Arrival

DB commits `rev42` at T0, and the outbox consumer applies it at T0+10s. During those 10 seconds, caches may still return `rev41`. Acceptable for a 30-second catalog SLA, unacceptable for immediate permission revocations where eventual CDC alone fails. Match guards to domain contracts.

### 17.4. Process Crash Post-Commit

If the app commits DB and crashes before calling Redis `DEL`, in-process callbacks vanish. Outbox/CDC/reconciliation gives invalidation durability, while version fences stop stale fills—two orthogonal protections for two orthogonal failure modes.

### 17.5. Redis Failover and Metadata Rollback

If Redis holds fences/epochs and loses acknowledged writes during async-replication failover, old loaders may become acceptable again. Verify RDB/AOF/replication guarantees, authoritative sources to rebuild fences, and fail-closed/degraded behavior during resync. Never equate a Redis ACK with durable DB commit semantics.

### 17.6. Clock Skew Is Not Version Ordering

Never compare wall-clock timestamps across pods to pick newer revisions when clocks can drift or tie. Source-managed logical sequences/versions work cleanly; `updatedAt` timestamps work only when precision, monotonicity, and tie-breaking semantics are explicitly verified.

## 18. Testing: Proving DELETE Does Not Block Old Loaders

### 18.1. Injecting a Pause Point After Source Read

A compact fixture exposes the bug deterministically without random timing:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;

record Product(long id, String status, long revision) {}

interface ProductSource {
    Product read(long id);
}

final class UnsafeCacheAside {
    private final ProductSource source;
    private final ConcurrentMap<Long, Product> cache =
            new ConcurrentHashMap<>();
    private final Consumer<Product> afterRead;

    UnsafeCacheAside(
            ProductSource source,
            Consumer<Product> afterRead) {
        this.source = source;
        this.afterRead = afterRead;
    }

    Product get(long id) {
        Product hit = cache.get(id);
        if (hit != null) return hit;

        Product loaded = source.read(id);
        afterRead.accept(loaded); // test pause point
        cache.put(id, loaded);    // stale candidate may arrive late
        return loaded;
    }

    void delete(long id) {
        cache.remove(id);
    }

    Product peek(long id) {
        return cache.get(id);
    }
}
~~~

`ConcurrentHashMap` keeps individual map operations thread-safe without making `source read -> callback -> cache put` atomic with writer commits and cache deletes. This fixture intentionally demonstrates an unfenced implementation.

### 18.2. JUnit 5: Forcing the Exact Interleaving

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class DeleteAfterWriteRaceTest {
    @Test
    void oldLoaderCanWriteAfterSuccessfulDelete() throws Exception {
        AtomicReference<Product> committed = new AtomicReference<>(
                new Product(982L, "ACTIVE", 41L));
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch allowOldPut = new CountDownLatch(1);

        ProductSource source = id -> committed.get();
        UnsafeCacheAside cache = new UnsafeCacheAside(source, loaded -> {
            oldReadDone.countDown();
            try {
                if (!allowOldPut.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("test release timeout");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError(e);
            }
        });

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Product> oldReader =
                    executor.submit(() -> cache.get(982L));

            assertTrue(oldReadDone.await(3, TimeUnit.SECONDS));
            committed.set(new Product(982L, "INACTIVE", 42L)); // commit
            cache.delete(982L);                               // DEL OK
            allowOldPut.countDown();                          // resume A

            assertEquals(41L, oldReader.get(3, TimeUnit.SECONDS).revision());
            assertEquals(41L, cache.peek(982L).revision());
            assertEquals(42L, committed.get().revision());
        } finally {
            allowOldPut.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

This test **passes when the fixture reproduces the bug**. Never claim "race fixed" because a bug-repro test is green. Once fixed, flip the oracle: stale fills are rejected or isolated to old namespaces, and readers demanding revision 42 never see rev41.

### 18.3. Testing the Fix With a Local Revision Fence

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FencedLocalCache {
    private final Map<Long, Product> values = new HashMap<>();
    private final Map<Long, Long> floors = new HashMap<>();

    synchronized void afterCommit(long id, long revision) {
        floors.merge(id, revision, Math::max);
        values.remove(id);
    }

    synchronized boolean putIfCurrent(Product candidate) {
        long floor = floors.getOrDefault(candidate.id(), 0L);
        Product current = values.get(candidate.id());
        if (candidate.revision() < floor
                || (current != null
                    && candidate.revision() < current.revision())) {
            return false;
        }
        values.put(candidate.id(), candidate);
        return true;
    }

    synchronized Optional<Product> getAtLeast(
            long id, long minimumRevision) {
        Product value = values.get(id);
        long floor = Math.max(
                minimumRevision, floors.getOrDefault(id, 0L));
        if (value == null || value.revision() < floor) {
            return Optional.empty();
        }
        return Optional.of(value);
    }
}
~~~

`synchronized` protects only one instance in a single JVM. Multi-pod deployments require shared Redis fences/CAS or versioned namespaces plus L1 updates/reconciliation. Never copy this class verbatim as a distributed solution.

### 18.4. Interleavings Required in Your Regression Suite

| Schedule | Pause Point | Assertion |
| --- | --- | --- |
| Reader loads rev41, writer commits 42+DEL, reader puts 41 | Post-source-read, pre-put | Active key never stores/serves rev41 |
| Writer evicts pre-commit, reader loads 41 | Post-eviction, pre-commit | Confirms wrong order and validates after-commit fix |
| Refresh A rev41 slow, refresh B rev42 fast | Before A completes | A never overwrites rev42 |
| Two writers commit rev42/rev43, events reversed | Before event apply | Floor never drops from 43 to 42 |
| Replica read rev41, canonical epoch 42 | Before cache fill | Rev41 never written into epoch 42 namespace |
| L1 pod offline during event | On first post-reconnect request | Reconcile/minRevision/hard age blocks stale reads |
| CREATE after negative lookup | Before negative cache put | Old Missing never served in new generation |
| Query membership changes | Before query cache put | New dataset epoch never serves stale list |
| Crash post-commit pre-DEL | After DB commit | Outbox/CDC replays event |
| Crash post-apply pre-ACK | After cache fence, pre-checkpoint | Duplicate event stays idempotent |

### 18.5. Transaction Tests Must Actually Commit

Spring tests annotated `@Transactional` usually roll back at the end, hiding uncommitted changes from other reader threads. Use explicit transaction boundaries (e.g., `TransactionTemplate`), wait for commit completion, and verify DB state from a fresh connection/transaction. Also test rollbacks to confirm invalidation events never emit for aborted writes.

### 18.6. Test Real Providers

Map fixtures prove interleaving logic, yet production runs Caffeine `Cache.get(key, mappingFunction)`, Spring Cache, Redis Lua, or custom wrappers. Run dedicated integration tests against real providers:

- Caffeine loader + concurrent invalidation on the same key: watch synchronization semantics and avoid test deadlocks where a loader waits on a latch held by the invalidating thread.
- Redis Lua: run fill and advance scripts on the same hash in both orders.
- Spring proxies: invoke public bean APIs to verify `CacheManager`, region, and advisor wiring.
- DB/CDC: use real DB/connectors to test commits, outbox, replay, and external writes.
- Multi-pod: run two separate processes sharing Redis L2 and the event pipeline, including offline subscriber recovery.

## 19. Diagnosis and Runbook When Cache Stays Stale After Deletion

### 19.1. First Identify Which Tier Returned the Stale Data

Never start with `FLUSHALL`. Determine whether the response came from browser/CDN, Caffeine L1, Redis L2, a read replica, or the primary database. Gather redacted cache region/key fingerprints, source revision, epoch, `sourceAsOf`, pod/region, and trace ID. Keep raw keys containing tenants or sensitive IDs out of general logs.

### 19.2. Reconstruct the Revision Timeline

~~~text
T1  Reader A cache MISS
T2  Reader A source read -> rev41
T3  Writer B database COMMIT -> rev42
T4  Writer B outbox/CDC event created
T5  Invalidation consumer applies floor42 / DEL
T6  Reader A cache fill candidate rev41 -> accepted/rejected?
T7  Reader C response -> rev?
~~~

If T6 runs after T5 and rev41 is accepted, you have stale repopulation. If T5 has not happened yet, investigate commit-to-invalidation lag. If Redis holds rev42 yet Caffeine returns rev41, check L1 event delivery/reconciliation. If the current key is `epoch42` yet the source read returned `rev41`, check replica lag or missing `minRevision` gates.

### 19.3. Ordered Investigation

1. Confirm the actual primary DB revision and transaction commit.
2. Check whether the loader queried primary or replica, and which revision snapshot it received.
3. Confirm when cache delete/fence/epoch applied on L2 and on which node/shard.
4. Search for loaders or refresh futures started pre-commit that finished post-invalidation.
5. Inspect each pod's Caffeine L1 and invalidation consumer checkpoints.
6. Inspect query caches, negative caches, and CDN/browser headers.
7. Compare response revisions against the freshness contract rather than just checking key existence.
8. Reproduce with latches and add a regression test for that exact interleaving.

### 19.4. Contain Impact Before Root-Cause Fixes Land

- Maintain source admission/rate limits to avoid cold-cache storms.
- Where data class permits, serve last-known-good strictly within hard stale budgets with degraded markers.
- For authorization, checkout, stock, or sensitive actions, refuse stale success when versions cannot be verified.
- Pause background refreshes or pre-warmers causing stale fills or retry amplification.
- Advance epochs/fences from authoritative state using tested procedures.
- Use paced, targeted namespace cleanup instead of arbitrary Redis/L1 wipes.

### 19.5. Recovery and Verification

After remediation:

- Reconcile source revisions against applied revisions/epochs.
- Read back through live API/cache paths across multiple pods.
- Confirm old loaders can no longer write into the active namespace.
- Verify outbox/CDC backlogs drained and consumer checkpoints are healthy.
- Watch source QPS, Hikari pending, Redis evictions/RSS, Caffeine heap/GC, and API p95/p99.
- Document the race timeline, root cause, regression test, and runbook updates.

Never close an incident merely because a Redis key vanished at one instant. Close it once **readers within contract observe the right version** and stale writes have no remaining path back in.

## 20. Real-World Scenarios: Looking Past "We Deleted the Cache"

### A. `DEL` Returns 1 Yet API Still Serves Old Data

Reader A misses, reads `rev41`, and pauses. Writer commits `rev42` and Redis returns `DEL = 1`. Reader A resumes and runs `SET rev41`. New requests hit `rev41`.

**Diagnosis:** Stale repopulation after invalidation. Add a latch between source read and cache put; adopt versioned namespaces or revision fences on cache writers. Calling `DEL` one more time fixes nothing.

### B. `@CacheEvict` Runs While Transaction Is Still Open

Writer calls `repository.save`, cache eviction runs immediately, and the transaction has not committed yet. A concurrent reader misses, loads committed `rev41`, and caches it before the writer commits `rev42`.

**Diagnosis:** Evict-before-commit. Audit AOP/transaction advisor order; move to `AFTER_COMMIT` or outbox. Then still test stale loaders post-commit.

### C. `AFTER_COMMIT` Listener Fires Properly Yet Stale Loader Refills

The listener evicts post-commit; Reader A already fetched `rev41` earlier and writes it after the listener runs.

**Diagnosis:** Stale fill, not eviction timing. Add version/epoch/CAS; never assume `AFTER_COMMIT` cures all concurrency races.

### D. Redis Is Updated Yet a Caffeine Pod Stays Stale

Redis L2 deleted the key and Pod A processed the event. Pod B was offline during Pub/Sub broadcast, so its local L1 retains `rev41`.

**Diagnosis:** Non-durable L1 invalidation. Add replay/reconciliation, epoch gates, or hard max-age caps; test multi-process reconnects.

### E. Outbox Emits the Event Twice

The relay crashes post-publish before checkpointing, restarts, and replays `rev42`. The consumer clears the value and processes `rev42` again.

**Diagnosis:** Normal duplicate under at-least-once delivery. Handlers must remain idempotent—duplicates must never lower floors or trigger unsafe side effects.

### F. Event `rev43` Arrives Before `rev42`

Consumer sees `rev43` and sets floor `43`; then `rev42` arrives and a naive handler assigns `current = 42`.

**Diagnosis:** Non-monotonic handler. Use compare-and-set / `max` within one ordering domain and test out-of-order and duplicate events.

### G. Versioned Key `epoch42` Holds Payload `rev41`

The metadata epoch advances early; a loader reads a lagging replica and writes snapshot `rev41` under key `epoch42`.

**Diagnosis:** Key version does not prove payload version. Verify source revision before filling/serving, route strict reads to primary, or defer within deadlines—never trust cache put timestamps.

### H. Negative Cache Returns 404 After Entity Creation

An old reader reads `Missing`; a writer `INSERT`s and deletes the negative key; the old reader writes `Missing` late.

**Diagnosis:** Negative results need generations/fences and dedicated TTLs. Cache only authoritative `NotFound`, never DB timeouts or replica lag.

### I. Deleting the Product Key Leaves Listings Missing the Product

Query `ACTIVE products` was cached before Product C turned active. C was absent from the cached list, so invalidating only listed IDs misses that query key.

**Diagnosis:** Query membership dependency. Use dataset/query generations or dependency invalidation spanning filters, counts, sorts, and pagination.

### J. Double-Delete Misses a Hung Query

Writer deletes cache, waits 200 ms, and deletes again. A source read blocked on a 3-second DB lock finishes after the second delete and writes `rev41`.

**Diagnosis:** Sleep heuristics are not fences. Enforce version checks at write time; timeouts/cancellations and max in-flight caps narrow the window without replacing the invariant.

### K. Distributed Lock Lease Expires

Loader A holds a 5-second lock while its query takes 8 seconds. Loader B acquires a new lock, loads `rev42`, and puts it. A finishes late and puts `rev41`.

**Diagnosis:** Lock leases do not stop stale owners. Check fencing tokens at cache write time, alongside source revisions where needed.

### L. Cache Deleted Yet CDN Serves Stale Responses

Redis is fresh and origin API returns `rev42`, yet browsers/CDNs serve stale responses under `max-age=120`.

**Diagnosis:** HTTP caching is an independent tier. Check `Age`, `Cache-Control`, `ETag`, surrogate purges, and public/private scopes; backend `DEL` never purges edge caches.

### M. DB Commit Succeeds, Process Crashes Before `DEL`

Writer commits `rev42` and gets killed before calling Redis `DEL`.

**Diagnosis:** In-process callbacks are not durable. Write outbox rows inside the transaction and replay events, while keeping version fences so old loaders cannot regress state post-event.

### N. Redis Failover Loses the Fence

Redis acknowledged `floor42`, yet failover/restore falls back to `floor41`. Old loader `rev41` gets accepted.

**Diagnosis:** Audit persistence/replication durability, source watermarks, and rebuild/reconciliation. Never treat Redis ACKs as equivalent to durable DB commit guarantees.

### O. High Cache Hit Ratio Yet Permission Revocation Lags

Permission revocation commits `rev42`, yet cached allow `rev41` sits in L1. UI/catalog stays fast and hit dashboards stay green.

**Diagnosis:** Authorization freshness is stricter than catalog freshness. Never use stale allow for sensitive actions; enforce authority/generation checks at action boundaries and fail closed if unverifiable.

## 21. Design Checklist So DELETE Never Creates False Safety

### 21.1. Source Transactions and Invalidation

- [ ] Exact DB commit boundaries defined; method return, flush, and commit separated.
- [ ] Invalidation never runs pre-commit where concurrent readers could load pre-commit state.
- [ ] Transaction-bound events carry clear semantics; rollbacks never emit committed invalidations.
- [ ] Durable delivery uses transactional outbox or equivalent CDC inside the DB transaction.
- [ ] Consumers are idempotent, handle duplicates/retries/out-of-order events, and never lower revisions/epochs.
- [ ] Checkpoints, replay, and reconciliation exist; in-process callbacks and Pub/Sub are never treated as durable logs.
- [ ] Event payloads carry trustworthy source revisions/generations and full scope.

### 21.2. Cache Fills and Revision Ordering

- [ ] Tested reader miss → read old snapshot → pause → writer commit+delete → late reader put.
- [ ] Cache writers reject candidates older than the floor or current version.
- [ ] Floor check + put are atomic at Redis/L1 storage, or keys use versioned namespaces.
- [ ] Fences and tombstones outlive old loaders and retry windows.
- [ ] Refresh futures and async callbacks pass through the exact same version guard—no bypass paths.
- [ ] Source replicas reach minimum revision before filling/serving active namespaces.
- [ ] Wall-clock/`cachedAt` never substitutes for source revisions where ordering/correctness matter.
- [ ] Single-flight/locks treated solely as load control, never consistency proof.

### 21.3. Multi-Layer and Dependency Scope

- [ ] Redis `DEL` never assumed to clear Caffeine L1 across pods.
- [ ] Offline subscribers have replay/reconciliation or hard stale bounds.
- [ ] Query/list/count/page caches carry dependency generations covering `INSERT`/`UPDATE`/`DELETE` and joined tables.
- [ ] Negative caches use typed authoritative `Missing`, generations, and `CREATE` invalidations.
- [ ] HTTP/CDN/browser caches maintain explicit `Cache-Control`/ETag/purge contracts.
- [ ] Tenant, locale, permissions, schema, and projection dimensions appear properly in keys/scopes.
- [ ] Old generations have bounded retention/cleanup to avoid unbounded memory growth.

### 21.4. Freshness Contracts and Failure Policies

- [ ] Each data class specifies stale budgets, read-your-writes/minimum revisions, or authoritative-read rules.
- [ ] Catalog eventual consistency never leaks into authorization, inventory reservation, or checkout.
- [ ] Clear stale/degraded/error policies when cache metadata, Redis, CDC, or sources are unavailable.
- [ ] Reader gates run on cache hits too, not just when loaders execute.
- [ ] Source admission/rate limits protect DB when invalidation sparks miss waves.
- [ ] TTL derives from source snapshot age when hard max age is required, not only cache insertion time.

### 21.5. Testing and Operations

- [ ] Unit tests use latches/barriers rather than `sleep` to control ordering.
- [ ] Real providers (Caffeine/Spring/Redis) and real DB transactions tested—not map fixtures alone.
- [ ] Tested crash post-commit pre-event, crash post-apply pre-ACK, and offline subscribers.
- [ ] Tested concurrent writers, stale refresh completions, replica lag, query membership, and negative caches.
- [ ] Metrics separate commit-to-invalidation lag, rejected stale fills, stale responses, and L1 epoch gaps.
- [ ] Arbitrary raw keys, tenant IDs, and PII kept out of Prometheus labels.
- [ ] Runbook pinpoints response tier, source revision, cache epoch, old loaders, and event checkpoints.
- [ ] Incidents close only when contract-scoped readers observe right versions, not merely when a key vanishes.

### 21.6. Four Questions Before Approving Any Design

1. **Who can still write after `DELETE`?** Are loaders, refresh futures, offline pods, or retries still running?
2. **What prevents rolling versions backward?** Are source revisions/epochs, atomic fences/CAS, or versioned namespaces enforced at cache write time?
3. **Did `DELETE` reach the entire scope?** Are L1, L2, query caches, negative caches, CDNs, and every pod handled per contract?
4. **If invalidation lags or drops, what do users receive?** Is staleness bounded by hard age, safely degraded/retried, or errored, and is the source shielded from miss storms?

**Key takeaway:** `DELETE` removes only existing cache state. It neither cancels active source reads, nor blocks late `SET`s, nor syncs L1 across pods, nor makes event delivery durable. **After-commit** fixes transaction ordering; **outbox/CDC** closes the delivery gap; **versioned keys or revision fences/CAS** block stale fills into active namespaces; **reader freshness gates** protect responses; and **TTLs/admission/observability** bound blast radius and simplify operations. Layer protections to match each data class's freshness contract rather than treating cache deletion as proof that every race is gone.
