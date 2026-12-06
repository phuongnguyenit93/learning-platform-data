# Preventing Stale Load Tasks from Writing Results After Invalidation

## 1. Problem statement: cache deletion succeeded, yet old data came back

In the **Concurrency** chapter of the **DATA_CACHING** module, performance matters only while the cache still preserves **correctness, freshness, and capacity budgets**. An important concurrency issue is the **stale-fill race**: a request loaded old data from the source, finished slowly, and wrote that stale data into the cache **after another request had already updated the database and successfully invalidated the cache**.

Suppose tenant `t17` has product `42` with `name = "Keyboard A"` and `revision = 10`. Read request `R` sees a cache miss and loads value A from the database. Concurrently, write request `W` updates the name to B, commits revision 11, and evicts the cache. Afterward, R calls `cache.put(key, A)`:

~~~text
Time | Reader R                        | Writer W                  | Cache / Database
---- | ------------------------------- | ------------------------- | -----------------
t1   | cache.get(product42) -> MISS    |                           | Cache empty
t2   | DB.load() -> A, revision 10     |                           | DB rev10
t3   | R pauses                        | UPDATE -> COMMIT B, rev11 | DB rev11
t4   |                                 | cache.evict(product42)    | Cache empty
t5   | cache.put(product42, A rev10)   |                           | Cache holds A again!
t6   | Next request GET                |                           | HIT A (stale)
~~~

The evict ran properly **after commit** without error, yet stale data resurrected. In cache-aside, `load()` and `put()` are **two separate steps**; a writer can commit and invalidate in between. This is a different bug from an invalidation event being lost or delayed.

This lesson focuses on **preventing a loader that started in an older cache generation from publishing results after invalidation**, especially when using **Caffeine L1, Redis L2, and Spring Cache**. This also forms a foundation for stampede prevention, distributed caching, and operational measurement.

### Learning goals

- Analyze interleavings that cause stale fills and state the invariant to protect.
- Distinguish cache epoch/generation from source data revision.
- Understand and implement *guarded put* — writing only if invalidation state has not changed.
- Explain why check-then-write must be **atomic** within the shared scope, and when to use local locks, CAS, or Redis Lua.
- Handle delayed events, Redis timeouts, read replica lag, stale L1, and rollbacks.
- Write tests that intentionally block an old loader with latches, and measure hit rate, p95/p99, DB QPS, and guard rejections.

## 2. Why common measures fail to stop stale fills

### 2.1. Post-commit eviction is necessary but not sufficient

A writer should commit the DB before deleting the cache. If you evict **before commit**, a missing reader can load the old version before the DB publishes the new one and re-cache it. Yet even with **post-commit** eviction, a loader that started before the commit can still write slowly after eviction.

~~~mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as Cache
    R->>C: get(key) MISS
    R->>DB: SELECT
    DB-->>R: A, rev10
    W->>DB: UPDATE + COMMIT rev11
    W->>C: evict(key)
    C-->>W: OK
    R->>C: put(key, A, rev10)
    Note over C: Old value appears after evict
~~~

**Required invariant:** if an invalidation occurred while a loader was running, that loader **must not put** its loaded value into **the current cache state** unless it can prove the value is still valid.

### 2.2. Distinguishing similar races

| Bug | Scenario | Primary safeguard |
| --- | --- | --- |
| **Stale fill after evict** | R reads rev10, W commits rev11 + evicts, R puts rev10 | Epoch/generation, guarded put |
| **Out-of-order write-back** | Callback puts rev12 first, callback puts rev11 later | Atomic revision compare-and-set |
| **Delayed/lost invalidation event** | DB at rev11 yet cache still holds rev10 | Durable events, TTL, revision/reconciliation |
| **Replica lag** | Cache moved to new epoch yet DB replica returns rev10 | Read sufficiently fresh source or check `requiredRevision` |
| **L1 not notified** | Redis L2 deleted yet Caffeine L1 in JVM B still hits rev10 | L1 epoch/invalidation sync, bounded TTL |

Solving one bug does not mean you have solved all the others.

### 2.3. Insufficient "patches"

- **Short TTL:** old copies can still be put after eviction and start a fresh TTL. TTL limits entry age; it does not distinguish old vs. new records.
- **LRU/LFU eviction:** handles capacity pressure; has no awareness of source data revisions.
- **`SET NX` or put-if-absent:** after eviction, the cache is empty; the old loader can be the first writer to win.
- **Single-flight / `@Cacheable(sync = true)`:** limits concurrent same-key loaders (provider-dependent), does not synchronize DB transactions with invalidation cluster-wide.
- **`synchronized` in one JVM:** does not protect against a writer/loader on another JVM sharing Redis.
- **Separate GET epoch then SET value:** an invalidation can slip into the gap between check and write.

## 3. Generation/epoch: tracking that the cache was invalidated

Assign each logical key a `generation` or `epoch` number:

~~~text
logicalKey = product:tenant=t17:id=42
epoch(logicalKey) = 18
valueKey = product:tenant=t17:id=42:gen=18
~~~

When data changes, the writer **advances the epoch after commit**: 18 → 19. The loader remembers the epoch from when it started. It is allowed to put only if the current epoch still equals the old one.

~~~text
READER:
    e0 = getCurrentEpoch(logicalKey)
    value = cache.get(valueKey(logicalKey, e0))
    if value exists:
        return value

    loaded = trustedSource.load(logicalKey)

    if atomicCheckEpochAndPut(logicalKey, e0, loaded):
        return loaded
    else:
        # Invalidation occurred while the loader ran.
        discard loaded and retry with current epoch (bounded retries)
~~~

~~~text
WRITER:
    BEGIN
    modify DB and increment dataRevision
    COMMIT SUCCESS
    advanceEpoch(logicalKey)
~~~

There are two layers of protection:

1. **Generation-scoped key names.** Readers seeing epoch 19 no longer read entries at `gen=18`. An old loader writing to the old generation, if it ever happens, will not pollute the new generation key.
2. **Atomic guarded put.** The loader checks the epoch **inside the write operation**; if the epoch changed, the put is rejected, avoiding useless copies.

This is **logical invalidation**: old-generation keys can remain in Redis or RAM until TTL, eviction, or cleanup removes them. Advancing the generation does not immediately free memory.

### Scope of guarantee

An epoch guard specifically blocks a loader started **before invalidation** from writing into the current generation, provided readers observe the new epoch and all puts go through the guard. It **does not** eliminate the gap between DB commit and the moment the epoch actually advances, guarantee the source returns the latest version, or automatically switch a request that started before commit mid-flight.

If the business requires strong read-your-writes consistency immediately after a write, design dedicated read/transaction paths instead of relying solely on cache-aside + asynchronous invalidation.

## 4. Protecting within one JVM: locking around epoch and put

For local caches, a lock/monitor can synchronize epoch increments and value publishing. Illustrative Java demonstrating the principle, **not a production cache**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;

public final class LocalGuardedCache<K, V> {
    private final Map<K, V> values = new HashMap<>();
    private final Map<K, Long> epochs = new HashMap<>();

    public V load(K key, Function<K, V> loader) {
        long observedEpoch;

        synchronized (this) {
            V hit = values.get(key);
            if (hit != null) return hit;
            observedEpoch = epochs.getOrDefault(key, 0L);
        }

        // Query DB outside the lock to avoid blocking other requests.
        V loaded = loader.apply(key);

        synchronized (this) {
            long current = epochs.getOrDefault(key, 0L);
            if (observedEpoch != current) {
                return null; // Stale loader: caller must retry.
            }
            if (loaded != null) values.put(key, loaded);
            return loaded;
        }
    }

    public synchronized void invalidate(K key) {
        epochs.merge(key, 1L, Long::sum);
        values.remove(key);
    }
}
~~~

Assuming every access to `values` and `epochs` goes through synchronized methods. `null` represents "put rejected," so this exercise does not support valid null values and requires bounded caller retries. In practice, use a dedicated result type or `Rejected` state so it never conflates with misses.

**Pros:** clean atomic boundaries, does not hold the lock during DB queries. **Cons:** global monitor causes contention, metadata map can grow unboundedly, lacks TTL, stats, RAM caps, and cross-JVM protection. You can improve it with per-key locks, provided lock lifecycles are managed to prevent memory leaks.

### Epochs and the ABA problem

Never arbitrarily delete epoch metadata and reset it to `0` while an old loader still holds `observedEpoch=0`. It might see `0` again and mistakenly think no invalidation ever happened. That is the **ABA problem**: current value matches initial value even though state changed in between.

A strategy must ensure **epochs are never reused while old tasks can still write**. Within one process, keep monotonically increasing counters for active keys; in distributed Redis, account for persistence, restarts, epoch eviction, and recovery procedures.

## 5. Redis: atomically check epoch before writing data

In multi-instance clusters, local locks are not enough. Redis allows combining the epoch check and write into **one Lua script**, e.g., using keys with Redis Cluster hash tags:

~~~text
epochKey = product:{t17:42}:epoch
dataKey  = product:{t17:42}:data:g18
~~~

Here `{t17:42}` is the hash tag placing both keys in the same Redis Cluster hash slot. In implementation, normalize/encode tenant and ID so scopes never collide and arbitrary user input cannot craft dangerous keys.

### 5.1. Generation-based Lua guarded put

~~~lua
-- KEYS[1] = epochKey
-- KEYS[2] = dataKey for the expected generation
-- ARGV[1] = expectedEpoch as string, e.g. "18"
-- ARGV[2] = serializedValue
-- ARGV[3] = ttlMilliseconds > 0

local current = redis.call("GET", KEYS[1])
if not current then
    current = "0"
end

if current ~= ARGV[1] then
    return 0  -- REJECTED: invalidated during load.
end

redis.call("PSETEX", KEYS[2], tonumber(ARGV[3]), ARGV[2])
return 1      -- ACCEPTED
~~~

Redis executes the script atomically for the touched keys, so `INCR epochKey` cannot run between `GET epoch` and `PSETEX dataKey`. The script works as intended only when:

- All loaders obey the same key/generation conventions and guarded put.
- All keys touched by the script are passed via `KEYS` and share a hash slot on Redis Cluster.
- TTL is positive, serializers match, and execution errors are handled explicitly.
- Epochs are maintained reliably; **never assume a Redis timeout means epoch 0**.

This script alone **does not check value revision**. If two loaders within the same generation read sources of different freshness, a rev10 loader can still overwrite rev11 unless you add a revision guard or read only from a sufficiently fresh source.

### 5.2. Read path with bounded retries

Pseudocode:

~~~text
load(logicalKey):
    for attempt in 1..3:
        epoch = readEpochOrFail(logicalKey)  # uninitialized key -> 0 per policy
        dataKey = composeKey(logicalKey, epoch)

        value = cache.get(dataKey)
        if value is valid:
            return value

        loaded = DB_PRIMARY.read(logicalKey)
        accepted = guardedPut(epochKey, dataKey, epoch, loaded, ttl)

        if accepted:
            return loaded

        # Rejected: do not treat loaded as fresh data.
        # Re-read epoch and retry.

    return DB_PRIMARY.read(logicalKey)   # fallback without caching
~~~

Never retry infinitely while a writer updates continuously; retries also add DB load. Fallbacks must follow the **consistency contract**: reading primary is only an option if the DB setup delivers the required freshness. For price, inventory, or permissions, you may need transactional handling rather than a generic fallback.

### 5.3. Example calling the script from Spring Boot

In Java, a service using `StringRedisTemplate` can run:

~~~java
public boolean putIfEpochUnchanged(
        String epochKey,
        String valueKey,
        String expectedEpoch,
        String jsonValue,
        long ttlMillis) {

    if (ttlMillis <= 0) {
        throw new IllegalArgumentException("TTL must be positive");
    }

    Long result = redisTemplate.execute(
        guardedPutScript,                    // RedisScript<Long>
        List.of(epochKey, valueKey),
        expectedEpoch, jsonValue, Long.toString(ttlMillis));

    return Long.valueOf(1L).equals(result);
}
~~~

This is an **illustrative snippet inside a service**: `redisTemplate` and `guardedPutScript` must be injected, the script bean holds the Lua above, and imports are omitted. When Redis fails to respond, distinguish exceptions/timeouts from `REJECTED`; **never** silently treat an error code as proof that a new value was saved.

## 6. How does data revision differ from cache generation?

| Term | Question answered | Scope |
| --- | --- | --- |
| **Data revision**: `rev10`, `rev11` | Which DB-confirmed snapshot is newer? | Per database resource/aggregate |
| **Cache epoch**: `g18`, `g19` | Did the cache experience invalidation while the loader ran? | Per key or cache group |
| **Schema version**: `v2` | Did key/value format change after deployment? | Per cache/schema contract |

When reading from a **lagging replica**, the epoch may already be 19 while the replica still returns product rev10. A guarded put checking only epoch would accept rev10 into the new generation.

Therefore, when revision-level freshness is required, combine:

- **Read primary** or a source with matching read consistency.
- **Required revision watermark**, e.g., watermark rev11 stored reliably upon invalidation.
- **Atomic check** that `loadedRevision >= requiredRevision` at cache write time, rather than checking beforehand and putting separately.
- Retry/bypass when the replica has not caught up to the watermark.

### 6.1. Out-of-order updates: why a separate revision guard is needed

~~~text
W1 commits rev11, callback delayed.
W2 commits rev12, callback writes C rev12 into cache.
W1's callback arrives later, writes B rev11.
=> Cache downgrades from rev12 to rev11 if put is unguarded.
~~~

If handlers only **evict**, a late old callback typically causes an extra miss without directly writing stale data. If handlers **refresh/put**, they must reject snapshot rev11 when state is already at rev12. Separate `GET` then `SET` on Redis still races; use CAS/Lua or an appropriate versioning mechanism at the data store.

**Note on cache groups:** product A's revision is not the revision of a whole category containing A and B. Events moving a product from category 7→9 and then 9→12 can arrive out of order; do not drop an older event solely based on product revision if it must still invalidate **category 7**.

## 7. Role of Spring Cache and Caffeine

### 7.1. What does `@Cacheable(sync = true)` do?

Example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductSummary getSummary(String tenantId, long id) {
        return repository.findSummary(tenantId, id);
    }
}
~~~

`sync = true` asks a supporting cache provider to synchronize loading for the same key, helping reduce duplicate source loads on miss. It **is not synonymous** with a transaction spanning DB updates, eviction, and loaders across all instances.

- Within a JVM, the provider's atomic loading mechanism can reduce races among loaders.
- A writer on another JVM can still commit and evict Redis while the current JVM processes an older loader.
- `sync = true` restricts `@Cacheable` attribute combinations; do not combine with `unless` on the same annotation.
- If freshness requires blocking stale fills, verify evict/loader interactions for your **specific provider** or enforce version/epoch guards in the orchestration layer.

### 7.2. Caffeine does not coordinate with Redis automatically

Caffeine is an in-memory cache per JVM; Redis can act as shared L2. Putting `CaffeineCacheManager` and `RedisCacheManager` into `CompositeCacheManager` does not automatically create L1 → L2 → DB read-through. A true multi-tier setup needs an orchestrating service/adapter or library:

~~~text
L1.get -> miss -> L2.get -> miss -> DB.load
populate L2 (guard) -> populate L1 (guard)
~~~

On invalidation, every tier must be handled:

~~~text
DB commit rev11 -> advance epoch or evict L2
                -> broadcast invalidate event to L1 JVMs
                -> L1 switches epoch / deletes old key
~~~

If only Redis updates its generation while JVM B reads Caffeine L1 under an old key **without checking epoch**, it keeps hitting the stale copy. Use short L1 TTLs, invalidation broadcasts, revision checks, or omit L1 for data requiring tight freshness.

Redis Pub/Sub delivers quickly yet does not replay notifications to offline subscribers; use durable events, fallback TTLs, or reconciliation if losing notifications is unacceptable.

## 8. Advancing the epoch must happen after commit, yet gaps remain

A properly ordered writer should:

~~~text
BEGIN TRANSACTION
  UPDATE product SET name=B, revision=11
COMMIT SUCCESS
INCR(epochKey) or emit durable invalidation event
~~~

If you advance the epoch before commit, readers can pick the new generation and load the old DB version before the transaction commits. If the transaction rolls back, the epoch advanced needlessly or disrupted unpublished state.

In Spring, you can use the hook:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onCommitted(ProductChanged event) {
    // advanceEpoch or evict after DB commit
}
~~~

However, `AFTER_COMMIT` only governs **execution order while the JVM stays alive**. If the process crashes right after DB commit and before advancing the epoch, the cache can still keep using the old generation. Redis errors inside the callback cannot roll back an already-committed DB transaction either.

### 8.1. Transactional outbox and delayed/lost events

When reliability across crashes is required, write **the product and an outbox event in the same DB transaction**. A relay/CDC reads committed events, publishes to a durable broker, and consumers apply invalidations. This ensures events are not lost if the writer crashes right after commit.

Follow-up concerns to address:

1. The outbox relay may publish successfully yet crash before checkpointing, replaying events. **Consumers must be idempotent.**
2. If consumers simply run `INCR epoch` on every event received, duplicates advance multiple generations and trigger needless cache misses. Pair event IDs with sufficiently atomic side effects, or use durable source-assigned revisions/generations updated via `max`.
3. Consumers failing to process must not ACK as success; apply retry/backoff, monitored DLQs, and reconciliation.
4. Delayed events create a **stale window** from commit until all L1/L2 caches receive invalidation. TTL bounds some cases, yet does not replace consistency when strong freshness is demanded.

A subtle detail: if Redis loses epoch data due to restart, persistence settings, or eviction, **never accidentally reuse old generations**. Epoch metadata needs reliable recovery policies, fresh namespaces, or binding to source revisions—another form of the ABA problem in distributed systems.

## 9. Fencing, distributed locks, and put conditions

A distributed lock can cut concurrent loaders on a key and curb **cache stampedes**, yet by itself is not enough against stale fills.

For example, process A holds a lock and pauses very long; the lease expires, process B acquires a new lock and updates the value. When A wakes up, A can still try writing the old value **after losing lock ownership**.

A monotonically increasing **fencing token** can be used by the write destination to reject stale operations. Checking the epoch at put time fits this idea: a loader holding an old epoch cannot write into the new generation.

**Distinction:**

- **Locks/single-flight:** primarily limit concurrency and source-read counts.
- **Epoch/fencing/atomic guards:** validate **cache value write operations**.
- **Data revision:** validates freshness of the snapshot itself from the source.
- **TTL/eviction:** govern entry lifetime and capacity.

Avoid holding distributed locks long across slow DB queries without timeouts, lease renewals, and expired-lease safeguards. Choose complexity proportional to your freshness contract.

## 10. Pitfalls to avoid during implementation

| Practice | Consequence | Fix |
| --- | --- | --- |
| Only post-commit evict | Old loader can still put after evict | Generation + guarded put |
| Check epoch then put in two commands | Race between check and put | Atomic Lua/CAS or suitable lock |
| `SET NX` to prevent stale writes | Old loader can win when key is empty | Revision/epoch guard |
| Relying solely on `@Cacheable(sync=true)` | Misses other writers and L1/L2 tiers | Guards matched to real scope |
| Reading lagging replica after new epoch | Stale snapshot enters new generation | Fresh-enough source / `requiredRevision` |
| L1 ignores new epoch | Local hits stay stale despite Redis update | Broadcast/TTL/version check |
| Deleting epoch metadata and resetting to 0 | ABA allows old loader past guard | Never reuse epochs |
| Infinite retries | Raises p99 and DB QPS | Bounded retries, policy-driven fallback |
| Duplicate events blindly call `INCR` | Excess generations, high RAM use | Idempotency and source revisions |
| Using generations without TTL | Old keys linger and waste memory | Expiration and cleanup |

On Redis Cluster, all keys in a Lua script must map to the same hash slot. In multi-tenant setups, never let untrusted input form hash tags; avoid exposing tokens, emails, or sensitive information in cache keys, logs, and metrics.

## 11. Testing stale fills via controlled ordering

Do not just spawn two threads with random sleeps: the scheduler does not guarantee the race triggers. A good test **forces the exact sequence: stale read → commit/invalidate → stale put**.

### 11.1. Test timeline

~~~text
Given:
  DB rev10, empty cache, epoch18.
  Reader R1 reads DB rev10 and pauses before put.

When:
  Writer W1 commits DB rev11.
  Invalidation advances epoch18 -> epoch19.
  R1 resumes and calls guardedPut(expectedEpoch18).

Then:
  guardedPut returns REJECTED.
  Readers on epoch19 do not see rev10.
  Subsequent requests read sufficiently fresh DB and cache only rev11.
~~~

You can use `CountDownLatch` in Java tests:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowFinish = new CountDownLatch(1);

ProductView pausedLoad(long id) throws InterruptedException {
    ProductView value = repository.loadFromPrimary(id);
    loadedOld.countDown();

    if (!allowFinish.await(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Loader did not resume");
    }
    return value; // Caller executes guardedPut.
}
~~~

In the coordinator thread: wait for `loadedOld.await(...)` to succeed, commit rev11 and verify the epoch advanced, and only then call `allowFinish.countDown()`. Run both the **unguarded** version to reproduce the bug and the **guarded** version to prove it is blocked.

In Spring integration tests, use **real commits**. Test methods annotated `@Transactional` usually roll back at the end, so `@TransactionalEventListener(AFTER_COMMIT)` listeners may not fire. Use `TransactionTemplate` or appropriate test setup.

### 11.2. Test matrix

| Scenario | Expected behavior |
| --- | --- |
| Loader finishes before invalidation | Old entry may be put first, yet new epoch stops reading it |
| Loader finishes after invalidation | Guard rejects putting into current generation |
| Two loaders in same epoch | No wrong revision written; DB load controlled |
| Writer updates continuously | Bounded retries, no infinite loop |
| Redis times out during guard | Timeout never treated as successful write |
| Epoch metadata vanishes | Does not silently reuse old namespace causing ABA |
| Replica lags after commit | Rejects revisions below `requiredRevision` |
| Out-of-order update callbacks | Rev11 does not overwrite rev12 |
| Caffeine L1 on JVM B misses event | Does not serve stale beyond published freshness SLO |
| Writer crashes after DB commit | Outbox/replay or consistent recovery mechanism |
| Duplicate events | Idempotent, does not advance generations needlessly |
| Two tenants share product ID | Never share values/keys across tenants |
| Evicting hot key amid 200 requests | Single-flight/rate limit curbs cache stampede |

Do not assert only that `evict` was called. Assert **actual API return values**, revisions, and generation states after threads finish, including multi-JVM scenarios.

## 12. Measuring operational impact

A guard mechanism cuts staleness yet adds Redis RTTs and potential DB reloads. Evaluate against workload and memory targets:

| Metric | What to check |
| --- | --- |
| `guarded_put_rejected_total` | How many loaders were rejected due to epoch/revision changes? |
| `cache_epoch_advanced_total` | Invalidation and duplicate-event frequency |
| `stale_read_over_slo_total` | Are stale responses exceeding contractual bounds? |
| Caffeine L1 and Redis L2 hit/miss | Is cache effectiveness dropping from excessive generation churn? |
| `db_reads_per_second` | How much extra source load do post-rejection retries add? |
| API p50/p95/p99 | Do latency savings outweigh metadata network overhead? |
| `cache_load_duration_ms` | Do slow loaders raise stale-fill probability? |
| Redis script duration/errors | Are guards bottlenecking or timing out Redis? |
| Redis used memory, key count, heap/GC | Are old generations consuming excessive space? |
| Commit → epoch visible lag | How long after commit until readers stop using old generations? |

Measure across two setups: cache-aside + evict **unguarded** vs. cache-aside + generation + guard, under identical QPS, write ratios, hot keys, and TTLs. Also test multiple JVMs, Redis timeouts, replica lag, and key-scan bursts to observe eviction/capacity shifts.

For metrics, never use individual `productId` or `eventId` values as permanent labels due to high cardinality. Use bounded logs/traces to inspect specific events, avoiding tokens or sensitive data.

## 13. Final hands-on exercise

Build a Spring Boot service with:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}
PATCH /products/{id}/name
~~~

Steps:

1. **Write basic cache-aside** with Caffeine and Redis; build keys with tenant + product ID, suitable TTLs, and capacity limits.
2. **Reproduce stale fill:** pause the loader right after reading rev10, let a writer commit rev11 and evict, then release the loader; confirm cache corruption without a guard.
3. **Add generations:** attach epochs to logical keys, build generation-scoped data keys, and advance epochs only after commit.
4. **Add atomic guarded put:** use Redis Lua or equivalent; stale loaders must be rejected and retry within bounds.
5. **Ensure fresh snapshots:** simulate replica lag, compare `loadedRevision` against required revision, or read from a sufficiently fresh source.
6. **Test multiple instances:** ensure Caffeine L1 cannot keep serving old generations past contract, even when invalidation notifications are lost.
7. **Monitor and report:** blocked stale-fill rate, hit rate, API p95/p99, DB QPS, script latency, stale-key counts, and memory.

### Self-assessment questions

- Why does post-commit `evict` fail to stop a loader that already read the DB earlier?
- Does `SET NX` help if an old loader writes first while the cache is empty?
- Why is atomic check-and-put necessary instead of checking epoch and `SET`ting separately?
- How does a cache epoch differ from a DB revision?
- If a Redis epoch resets to 0 while a loader still holds epoch 0, what risk arises?
- If the epoch advanced yet a DB replica still holds an old revision, why is checking epoch alone insufficient?
- Why do `@Cacheable(sync=true)` and in-JVM locks not synchronize automatically with other JVMs?
- Does deleting Redis L2 automatically purge Caffeine L1 holding an old revision?
- How do you keep invalidation events from getting lost if the process crashes right after DB commit?
- How do latch-based tests verify behavior better than random sleeps?

**Conclusion:** For stale-fill races, proper eviction ordering alone **is not enough**. Loaders must record **the cache generation at start**, and loaded results may enter the current cache only after passing an **atomic check** at the shared store. Combined with source revisions, post-commit invalidation, multi-instance fault tolerance, and operational metrics, a DATA_CACHING system reduces latency and source load while keeping correctness, freshness, and capacity under control.
