# Reproducing and Resolving the Post-Invalidation Stale-Fill Race

## 1. Practice Objective: Why Can an Invalidated Cache Still Hold Stale Data?

In the **Integrated Practice** chapter of the **DATA_CACHING** module, this lesson tackles an easily overlooked cache-aside race condition: **a loader reads stale data from the source, pauses or slows down, meanwhile a writer updates the data and invalidation deletes the cache; the old loader resumes and writes back outdated data after invalidation finishes**.

This is commonly called a **stale-fill race**, **late put after invalidation**, or **read–invalidate–put race**. It can happen with Redis L2, Caffeine L1, or both tiers. A finite TTL only caps how long the stale data survives; it never prevents an old loader from resurrecting a stale entry right after the key was deleted.

The goal goes beyond reading theory. You will:

1. Build a deterministic test reproducing the race using `CountDownLatch`/barriers instead of `Thread.sleep`.
2. Run the test against a naive cache-aside implementation to observe the stale value reappear after invalidation.
3. Add generation/fencing tokens and a source revision floor to block stale loaders from publishing.
4. Protect Redis publishing with a single atomic operation and synchronize invalidation with Caffeine L1.
5. Handle duplicate/out-of-order events, source replica lag, loader timeouts, and Redis failover.
6. Measure rejected stale publishes, invalidation lag, L1/L2 hit/miss, and source load.
7. Complete a multi-pod lab, regression tests, and an incident runbook for when the race occurs.

### 1.1. System Used in This Lesson

A Spring Boot service `catalog-api` has:

- PostgreSQL as the source of truth.
- Redis as shared L2 cache.
- Caffeine as local L1 cache per pod.
- Domain updates written alongside a transactional outbox inside the DB transaction.
- Outbox relay publishing `ProductChanged` post-commit.
- Each product carrying a `sourceRevision` monotonically increasing per commit.
- 8 application pods capable of reading the same product key concurrently.

Data flow diagram:

~~~mermaid
flowchart LR
    API["API request"] --> L1["Caffeine L1"]
    L1 -->|MISS| L2["Redis L2"]
    L2 -->|MISS| SRC["PostgreSQL source"]
    SRC --> L2
    L2 --> L1
    W["Product writer"] --> DB["DB transaction"]
    DB --> OUT["Transactional outbox"]
    OUT --> EVT["Event relay / broker"]
    EVT --> INV["Invalidation consumers"]
    INV --> L2
    INV --> L1
~~~

The diagram shows the participants; **the outbox does not turn DB and Redis into a single atomic transaction**. Propagation lag still exists between DB commit and when invalidation consumers process the event. This lesson separates the late-loader publish race from the pre-event stale-read window.

### 1.2. Sample Data

Suppose product `P123` has:

| State | Source Revision | Displayed Price |
| --- | ---: | ---: |
| Before update | 41 | 1,250,000 VND |
| After update | 42 | 1,190,000 VND |

All numbers are synthetic lab fixtures. `sourceRevision` is a business revision issued by the source; never substitute the Redis `SET` timestamp for a revision.

## 2. Naive Cache-Aside and the Failure Timeline

A typical simple implementation looks like:

~~~java
ProductCard get(ProductKey key) {
    ProductCard cached = redis.get(key);
    if (cached != null) {
        return cached;
    }

    ProductCard loaded = repository.findById(key.productId());
    redis.set(key, loaded, ttl);
    return loaded;
}

void onProductChanged(ProductKey key) {
    redis.delete(key);
}
~~~

This works on the happy path but lacks any way to recognize a loader that started **before** invalidation and finished **after** invalidation.

### 2.1. Stale-Fill Timeline

~~~text
T0  Pod A: Redis GET P123 -> MISS.
T1  Pod A: PostgreSQL SELECT -> revision 41.
T2  Pod A: paused before Redis SET.

T3  Writer: UPDATE P123 -> revision 42, COMMIT.
T4  Outbox relay emits ProductChanged(revision=42).
T5  Invalidation consumer: Redis DEL P123.
T6  Invalidation consumer: Caffeine L1 entries invalidated.
T7  Pod A: resumes, Redis SET revision 41.
T8  Pod B: Redis GET -> HIT revision 41.
~~~

At `T6`, an operator sees the key deleted and assumes the cache is clean. Then `T7` recreates the old entry. **Delete does not cancel in-flight loaders**; it only affects whatever entry existed when the delete executed.

### 2.2. Why Doesn't TTL Fix This Race?

Suppose stale revision 41 is written back at `T7` with a 30-second TTL. It can be served for nearly 30 seconds even though the source has been at revision 42 since `T3`. If stale reads refresh TTLs or L1 copies reset TTLs, the error window stretches further.

TTL only bounds how long an entry lives from a given instant; it never proves **the value's revision is still current**. You need a guard blocking any publish whose revision falls below the post-invalidation known floor.

### 2.3. Why Raising or Lowering TTL Never Solves It

- Longer TTL: stale-fill lingers even longer.
- Shorter TTL: smaller stale window, yet the race still happens; extra misses add source load.
- Deleting the key a second time: yet another slow loader can write late after the second delete.
- Increasing retries: risks overloading the source while stale loaders are still running.
- Using `synchronized` in one pod only: other pods share no lock.

## 3. Reproducing the Race Deterministically

A test using `Thread.sleep(100)` hoping loader A runs slowly is flaky: faster/slower machines or CI scheduling shifts break the intended order. Use latches to control exact timing before the loader publishes.

### 3.1. Simple Test Fixtures

~~~java
record ProductCard(String id, long priceMinor, long sourceRevision) {}

interface ProductRepository {
    ProductCard load(String productId);
}

interface ProductCache {
    ProductCard get(String productId);
    void put(String productId, ProductCard value);
    void invalidate(String productId);
}
~~~

These interfaces are lab fixtures. In real systems, keys must also carry trusted tenant/locale/currency/price-tier dimensions whenever they affect representation.

### 3.2. Naive Cache-Aside Implementation

~~~java
final class NaiveProductReader {
    private final ProductRepository repository;
    private final ProductCache cache;

    NaiveProductReader(ProductRepository repository, ProductCache cache) {
        this.repository = repository;
        this.cache = cache;
    }

    ProductCard get(String id) {
        ProductCard hit = cache.get(id);
        if (hit != null) return hit;

        ProductCard loaded = repository.load(id);
        cache.put(id, loaded);
        return loaded;
    }

    void invalidate(String id) {
        cache.invalidate(id);
    }
}
~~~

Minimal test double to run the example:

~~~java
import java.util.concurrent.ConcurrentHashMap;

final class InMemoryProductCache implements ProductCache {
    private final ConcurrentHashMap<String, ProductCard> values =
        new ConcurrentHashMap<>();

    @Override
    public ProductCard get(String key) {
        return values.get(key);
    }

    @Override
    public void put(String key, ProductCard value) {
        values.put(key, value);
    }

    @Override
    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

### 3.3. Setting Up Latches to Pause Loader A

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class StaleFillRaceTest {
    @Test
    void naiveLoaderCanRepublishOldRevisionAfterDelete() throws Exception {
        CountDownLatch sourceRead = new CountDownLatch(1);
        CountDownLatch allowPublish = new CountDownLatch(1);
        InMemoryProductCache cache = new InMemoryProductCache();

        ProductRepository repository = id -> {
            sourceRead.countDown();
            await(allowPublish);
            return new ProductCard(id, 1_250_000, 41);
        };
        NaiveProductReader reader =
            new NaiveProductReader(repository, cache);

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductCard> oldLoad = pool.submit(
                () -> reader.get("P123")
            );

            assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
            reader.invalidate("P123"); // writer committed revision 42
            assertNull(cache.get("P123"));

            allowPublish.countDown();
            assertEquals(41, oldLoad.get(2, TimeUnit.SECONDS).sourceRevision());
            assertEquals(41, cache.get("P123").sourceRevision());
        } finally {
            allowPublish.countDown();
            pool.shutdownNow();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Timed out waiting for test gate");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AssertionError(e);
        }
    }
}
~~~

`InMemoryProductCache` is a test double implemented over `ConcurrentHashMap`. This test **deliberately proves the broken implementation**: after `invalidate`, the cache is empty; once the latch opens, the old loader writes revision 41 back. This is a pre-fix reproduction, not the desired production assertion.

### 3.4. Test Execution Order to Preserve

1. Start loader A on a separate thread.
2. Wait on `sourceRead` confirming A read source revision 41 and is paused.
3. Simulate writer committing revision 42.
4. Invoke invalidation and verify the cache is empty.
5. Release `allowPublish`.
6. Verify the naive implementation writes revision 41 back.

Never use sleep to drive the race; timeouts on `await` only **prevent the test suite from hanging**, never dictating concurrency order.

## 4. Fix Principle: Invalidation Must Revoke Old Loaders' Right to Publish

Deleting the cache entry is not enough. When a loader begins, it must capture a **fencing token/generation**. On invalidation, the generation increments. Before publishing, the loader must prove its token is still current and its source revision is at or above the known revision floor.

~~~text
Loader A starts:
    capturedGeneration = 7
    source returns revision41

Writer commits revision42
Invalidation:
    generation becomes 8
    revisionFloor becomes 42
    remove current cache entry

Loader A tries to publish:
    expected generation = 7
    current generation  = 8
    -> REJECT
~~~

Two additional conditions:

- `sourceRevision >= revisionFloor`: prevents lagging replicas or slow loaders from writing an older revision.
- `now < freshUntil`: prevents publishing an already-expired snapshot just because its generation still matches.

**Generation** tracks whether a load began before or after invalidation. **Revision floor** establishes the minimum acceptable source data version. They solve related problems and do not replace each other.

### 4.1. Generation vs. Source Revision

| Value | Issued By | Example | Purpose |
| --- | --- | ---: | --- |
| Source revision | Source of truth | 41 → 42 | Establishes business update order |
| Cache generation | Invalidation coordinator | 7 → 8 | Fences loaders started before invalidation |
| Loader ID | Request/attempt | `load-abc` | Tracing/debugging one attempt; not an ordering key |
| Freshness deadline | Source/policy | `10:00:30Z` | Limits how long an entry may be served as fresh |

Never substitute client timestamps or random UUIDs for source revisions when ordering comparisons are needed. If the source lacks monotonic revisions, design an equivalent version token/sequence at the source.

The source must advance revision for **every commit altering any projection/cache value depending on that aggregate**. If displayed price changes without incrementing revision, the revision floor cannot detect stale values even when fencing code works perfectly.

### 4.2. Invalidation Events Must Carry the Revision

Event example:

~~~json
{
  "eventId": "evt-90042",
  "eventType": "ProductChanged",
  "productId": "P123",
  "sourceRevision": 42,
  "committedAt": "2026-12-05T03:00:00Z"
}
~~~

This payload is illustrative; real events need tenant/aggregate identity, event schema version, and metadata for dependency mapping. Omit unnecessary raw private data from events.

### 4.3. Define Invariants Before Coding

For any cache identity `K`, the system must preserve:

1. **No stale publish:** a loader holding an old generation cannot publish after a newer generation takes effect.
2. **No revision regression:** served/published entries never fall below the known revision floor for the active consistency mode.
3. **No deadline extension:** promoting L2→L1 or migrating values never extends `freshUntil`.
4. **No scope reuse:** values must match tenant/locale/currency/tier/visibility.
5. **Bounded work:** invalidation/reloads/retries enforce deadlines and concurrency budgets.
6. **Observable rejections:** rejected stale publishes must be instrumented; never silently treat them as cache misses that hide root causes.

## 5. Single-JVM Fix: Generation Token + Atomic Per-Key Publish

For Caffeine L1, use a generation map combined with `compute` on the same per-key map to serialize publishes against local invalidations. **Checking an `AtomicLong` followed by a separate `cache.put` is insufficient**: invalidation can interleave between the two calls.

### 5.1. Illustrative Local Coordinator

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

record CacheSnapshot(
    ProductCard value,
    long sourceRevision,
    long generation,
    java.time.Instant freshUntil
) {}

final class LocalFencedCache {
    private final Cache<String, CacheSnapshot> cache;
    private final ConcurrentHashMap<String, AtomicLong> generations =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, AtomicLong> revisionFloors =
        new ConcurrentHashMap<>();
    private final Clock clock;

    LocalFencedCache(Cache<String, CacheSnapshot> cache, Clock clock) {
        this.cache = cache;
        this.clock = clock;
    }

    long captureGeneration(String key) {
        return generations.computeIfAbsent(
            key, ignored -> new AtomicLong()
        ).get();
    }

    long currentRevisionFloor(String key) {
        return revisionFloors.computeIfAbsent(
            key, ignored -> new AtomicLong()
        ).get();
    }

    CacheSnapshot getIfValid(String key, long minimumRevision) {
        CacheSnapshot[] result = {null};
        cache.asMap().computeIfPresent(key, (ignored, current) -> {
            long generation = captureGeneration(key);
            long floor = Math.max(
                currentRevisionFloor(key), minimumRevision
            );
            boolean valid =
                current.generation() == generation
                && current.sourceRevision() >= floor
                && clock.instant().isBefore(current.freshUntil());
            if (!valid) return null;
            result[0] = current;
            return current;
        });
        return result[0];
    }

    boolean publish(
        String key, long capturedGeneration, long minimumRevision,
        CacheSnapshot candidate
    ) {
        boolean[] accepted = {false};

        cache.asMap().compute(key, (ignored, current) -> {
            long generation = captureGeneration(key);
            long floor = Math.max(
                currentRevisionFloor(key), minimumRevision
            );
            boolean valid =
                generation == capturedGeneration
                && candidate.generation() == capturedGeneration
                && candidate.sourceRevision() >= floor
                && clock.instant().isBefore(candidate.freshUntil());

            if (!valid) return current;
            accepted[0] = true;
            return candidate;
        });
        return accepted[0];
    }

    void invalidate(String key, long committedRevision) {
        AtomicLong floor = revisionFloors.computeIfAbsent(
            key, ignored -> new AtomicLong()
        );
        floor.accumulateAndGet(committedRevision, Math::max);

        AtomicLong generation = generations.computeIfAbsent(
            key, ignored -> new AtomicLong()
        );
        generation.incrementAndGet();

        // Same per-key compute serialization as publish().
        cache.asMap().compute(key, (ignored, current) -> null);
    }
}
~~~

This is an **illustrative local L1 pattern** requiring adaptation for production codebases:

- `ProductCard`, `CacheSnapshot`, and Caffeine key types must use exact DTOs/identities.
- In production, prefer explicit holder/return objects over mutable boolean arrays; the snippet is condensed to spotlight the synchronization boundary.
- `captureGeneration` and `currentRevisionFloor` are local metadata here; invalidation handlers must update them before the local cache is trusted.
- `cache.asMap().compute` serializes operations on the same key; **both `publish` and `invalidate` must go through the same synchronization primitive**. An external generation check followed by a direct `put` reintroduces the race.
- Metadata maps also need lifecycle/cleanup bounds so generation maps do not grow unboundedly across large entity keyspaces.

### 5.2. Why Generation Bump Before Invalidation Matters

1. Invalidation increments generation/floor first.
2. It then uses the same per-key `compute` to remove the L1 entry.
3. Publishers use the same `compute` and verify the token inside the critical section.

If a publisher acquires the compute lock first, it writes; the invalidator acquires it next and removes the entry. If the invalidator bumps generation and deletes first, the late publisher sees a token mismatch and rejects. **Never split check and put into two unsynchronized steps.**

### 5.3. Testing the Local Fix with the Same Latch

Replace `NaiveProductReader` with:

~~~java
ProductCard loadAndPublish(String key, long requiredRevision) {
    long token = fencedCache.captureGeneration(key);
    ProductCard source = repository.load(key);

    CacheSnapshot candidate = new CacheSnapshot(
        source, source.sourceRevision(), token,
        sourceFreshUntil(source)
    );

    boolean accepted = fencedCache.publish(
        key, token, requiredRevision, candidate
    );
    if (!accepted) {
        // Do not return a stale candidate merely because the cache rejected it.
        return reloadOrRejectByConsistencyPolicy(key, source);
    }
    return source;
}
~~~

`sourceFreshUntil`, `repository`, and `reloadOrRejectByConsistencyPolicy` are application-defined logic. A request that started before the update may still receive the older source snapshot under its own request semantics, yet **the old snapshot must never re-enter the cache for subsequent requests**. If the contract demands read-after-write for that caller itself, the caller must check the revision floor too and not return the stale candidate.

In the test, after invalidation for revision 42 finishes, release the latch for the revision 41 loader. Assert:

- `publish(...)` returns `false`.
- L1 cache does not contain revision 41.
- `rejected_stale_publish` increments once.
- The reader does not return `ProductCard` revision 41 if the request requires floor 42.

### 5.4. Never Hold Locks During Database Calls

Never wrap `repository.load()` in a synchronized lock across the keyspace. Source calls can be slow or time out; holding locks queues other requests, worsening tail latency and lock contention. Capture the token **before** loading the source, execute the source read outside the critical section, and hold the atomic section only briefly during publish.

## 6. Multi-Pod and Redis L2: Fencing Must Live Where All Pods Check It

A local generation map applies only inside one JVM. If pod A knows generation 8 while pod B still sees generation 7, B can publish/serve stale values. **Redis L2 needs a shared atomic guard** respected by every writer.

### 6.1. Key Layout for a Logical Product

Example using a Redis Cluster hash tag so keys updated atomically map to the same hash slot:

~~~text
catalog:{tenant42|P123}:card:v4:data
catalog:{tenant42|P123}:card:v4:generation
catalog:{tenant42|P123}:card:v4:revision-floor
~~~

`{tenant42|P123}` is an illustrative hash tag; production need not expose raw tenant/product IDs. Use a stable HMAC/fingerprint of the canonical identity. Include every dimension affecting representation; never drop currency/locale/price tier just to group keys.

Hash tags exist purely for slot co-location; **never** pack all products under one shared hash tag, which creates a hot shard.

### 6.2. Capture Token Before Reading the Source

~~~text
1. GET generation and revision-floor from Redis.
2. Capture (generation=7, floor=41).
3. Read source; receive snapshot revision41.
4. Build immutable cache envelope with captured generation.
5. Publish through one atomic compare-and-set script.
~~~

If generation/floor cannot be read because Redis is unavailable, loaders must not assume token 0 and write freely. Depending on the endpoint, bypass the cache and return the source result per consistency contract or return a safe error; never publish without required fencing guarantees.

### 6.3. Illustrative Atomic Publish Lua Script

This script validates generation, revision floor, and remaining TTL in **one Redis operation**:

~~~lua
-- KEYS[1] = data key
-- KEYS[2] = generation key
-- KEYS[3] = revision-floor key
-- ARGV[1] = generation captured before source read
-- ARGV[2] = candidate source revision
-- ARGV[3] = remaining TTL in milliseconds
-- ARGV[4] = serialized envelope

local generation_raw = redis.call('GET', KEYS[2])
local floor_raw = redis.call('GET', KEYS[3])
if not generation_raw or not floor_raw then
    return -3 -- metadata missing/untrusted: fail closed
end

local current_generation = tonumber(generation_raw)
local revision_floor = tonumber(floor_raw)
local captured_generation = tonumber(ARGV[1])
local candidate_revision = tonumber(ARGV[2])
local ttl_ms = tonumber(ARGV[3])

if current_generation ~= captured_generation then
    return 0
end

if candidate_revision < revision_floor then
    return -1
end

if ttl_ms <= 0 then
    return -2
end

redis.call('SET', KEYS[1], ARGV[4], 'PX', ttl_ms)
return 1
~~~

Return codes:

| Return | Meaning | Application Handling |
| ---: | --- | --- |
| `1` | Publish accepted | May return candidate if request consistency also passes |
| `0` | Generation changed | Stale loader fenced; bounded revalidate/retry |
| `-1` | Source revision below floor | Read more consistent source; do not publish |
| `-2` | Freshness TTL expired | Do not publish as fresh |
| `-3` | Fencing metadata missing/untrusted | Fail closed, reconcile, or rotate namespace |

This is an **illustrative script**; verify Redis version, numeric precision of revisions, serialization, script deployment, and cluster key-slots. If revisions exceed the exact integer range of Lua `tonumber`, use safe encodings/comparisons (e.g., fixed-width decimal strings or appropriate tokens) to avoid precision loss. Never treat simplified code as production-ready by copy-pasting alone.

### 6.4. Atomic Invalidation: Advance Floor and Delete Data

Invalidation must also be atomic relative to publish. Logic pattern:

~~~lua
-- KEYS[1] = data key
-- KEYS[2] = generation key
-- KEYS[3] = revision-floor key
-- ARGV[1] = committed source revision

local event_revision = tonumber(ARGV[1])
local floor_raw = redis.call('GET', KEYS[3])
local generation_raw = redis.call('GET', KEYS[2])

if not floor_raw or not generation_raw then
    return -3 -- do not guess a new generation from a possibly old event
end

local current_floor = tonumber(floor_raw)

if event_revision > current_floor then
    redis.call('SET', KEYS[3], ARGV[1])
    redis.call('INCR', KEYS[2])
    redis.call('DEL', KEYS[1])
    return 1
end

return 0
~~~

Old or duplicate events cannot lower the floor. Once event revision 44 is applied, a late event revision 43 will not reduce the floor. If revision 44 arrives again, the script does not bump generation a second time.

This script remains a minimal illustration. Decide whether revisions can exceed Lua's exact integer range, how long floor/generation keys are retained, how deletions use tombstones, event schemas, and what metadata Redis failover/replay could lose.

### 6.5. Both Scripts Must Target the Same Keys and Hash Slot

Redis Cluster requires all keys in a multi-key Lua script to live in the same hash slot. Data, generation, and revision-floor share a hash tag here. If invalidation must delete multiple query-page keys across different slots, no single script is atomic across the keyspace; use bounded dependency fanout/batching and per-region version barriers.

### 6.6. Do Not Guard Only One Writer Path

Every code path capable of writing the cache must pass through the same guard:

- Cache-aside read-through loaders.
- Background refreshes/refresh-ahead.
- Read repair from legacy caches.
- Scheduled prewarms.
- Retries after timeouts.
- Event consumer rebuilds.
- Dual-write or migration workers.

A single unguarded writer path is enough to reintroduce stale-fill.

### 6.7. L2 Reads Should Also Check Data Together with Generation/Floor

If a reader executes `GET data` followed separately by `GET generation` and `GET revision-floor`, invalidation can interleave between commands. An atomic read should fetch **data envelope + current generation + floor in one Redis script/operation**, returning the value only when:

~~~text
storedGeneration == currentGeneration
AND storedSourceRevision >= revisionFloor
AND storedFreshUntil > now
~~~

You can store payload, generation, and revision inside a Redis Hash key or use a Lua script reading the serialized envelope alongside metadata. If parsing JSON/cjson or numbers inside Lua, handle precision/versioning just like the publish script. Redis TTL is only a storage bound; applications still verify absolute `freshUntil`.

When the L2 read script returns a valid hit, an invalidation might run right after the script completes. That request linearized before invalidation; the consistency contract and `minimumRevision` decide whether the response may be returned to the caller.

## 7. Limits of Outbox: DB Committed Yet Invalidation Has Not Arrived

Generation fencing fixes races **after invalidation is applied**. However, transactional outboxes are usually relayed asynchronously, leaving another window:

~~~text
T0 Loader A captures generation7/floor41.
T1 Writer commits DB revision42 + outbox event.
T2 Pod B reads L1/L2 before event consumer applies.
T3 Loader A reads a lagging replica and gets revision41.
T4 Event relay is delayed; Redis floor remains41.
T5 Loader A publishes revision41 with generation7.
T6 Event revision42 finally arrives and invalidates it.
~~~

Before the event arrives, Redis does not know the floor is 42. Atomic scripts cannot enforce a revision they have not been notified of yet. **Never claim outbox + Redis Lua guarantees immediate read-after-write.**

### 7.1. Choose an Explicit Consistency Contract

| Use Case | Suitable Contract | How to Read |
| --- | --- | --- |
| Public catalog with bounded staleness | Eventual consistency within approved freshness budget | Scoped cache hit within deadline; event lag monitored |
| User updates profile and needs immediate visibility | Read-your-writes | Writer returns revision token; subsequent read requires minimum revision |
| Checkout/stock/permissions/authorization | Strong/current source decision per business rules | Read source/transaction authority; cache supports non-decisive parts only |
| Search index with lag | Bounded index consistency | Compare index generation/revision floor; retry/rebuild on lag |

### 7.2. Revision Token for Read-Your-Writes

After commit, the writer can return:

~~~json
{
  "productId": "P123",
  "committedRevision": 42
}
~~~

Subsequent requests from that caller/context carry `minimumRevision=42`. Readers accept cache/source snapshots only when `sourceRevision >= 42`; if the replica or cache lags, read from primary/consistent path or wait within a bounded deadline, then return a safe error per API contract.

Bind tokens to the exact aggregate/tenant so clients cannot tamper with them to access other data. This is a consistency token, not an access credential.

### 7.3. Synchronous Post-Commit Invalidation Helps Yet Is Not a Shared Transaction

After DB commit, the writer can attempt to update Redis revision floor/generation before returning, while the outbox still guarantees retries/replay on crashes. This **shrinks** the propagation gap yet leaves a window between DB commit and Redis update where a crash can occur. If the contract forbids any gap, use source revision checks/read barriers or stronger consistency architectures rather than just adding a Redis call.

### 7.4. Source Replica Lag

If the floor is already 42 while a read replica returns revision 41:

1. Do not publish revision 41.
2. Record metric `source_revision_below_floor`.
3. Retry boundedly against primary/consistent read if the endpoint permits.
4. If the required revision cannot be met within deadline, return a safe state per API contract.

Never retry blindly in an infinite loop on replica lag; it neither speeds up the replica nor protects the system from amplified load.

## 8. Caffeine L1 Across Multiple Pods: Invalidation Must Reach Every Local Cache

Redis L2 guards stop stale data from entering shared Redis after a generation bump. Yet each pod still keeps Caffeine L1. A pod missing the event keeps serving stale local entries even when Redis is clean.

### 8.1. Fanout Topology

~~~mermaid
flowchart TD
    OUT["Outbox relay"] --> BUS["Event bus"]
    BUS --> A["Pod A consumer"]
    BUS --> B["Pod B consumer"]
    BUS --> C["Pod C consumer"]
    A --> A1["Bump local floor/gen; evict L1"]
    B --> B1["Bump local floor/gen; evict L1"]
    C --> C1["Bump local floor/gen; evict L1"]
~~~

When every pod must receive every event:

- Redis Pub/Sub broadcasts to currently connected subscribers but retains nothing for offline subscribers.
- A shared Redis Streams consumer group distributes messages across consumers; it **does not broadcast the same event to every pod**.
- Use per-pod consumer groups/offsets, a broadcast topic with durable subscriptions, or an alternative version validation/reconciliation mechanism.

Pick the topology based on pod count, event rate, retention, and recovery needs. Never assume "consumer group = fanout."

### 8.2. Offline Pods or Missed Events

If pod B loses connection to the event stream:

1. Mark local invalidation state as **untrusted/disconnected**.
2. On reconnect, replay events from a durable offset if the topology supports it.
3. If catch-up cannot be proven, clear or mark the L1 region untrusted before serving traffic.
4. Re-enable local hits only after replay/reconciliation or version/generation checks per consistency contract.

A local cache maintaining a 99% hit rate while its listener is dead is not healthy; it is likely serving stale data.

### 8.3. L1 Hit Validation Trade-Offs

| Approach | Pros | Cost/Limitations |
| --- | --- | --- |
| Read shared generation on every L1 hit | Sees new floors faster | Extra network round trip; dilutes L1 benefit |
| Broadcast + local generation, clear on gap | Fast L1 when events are healthy | Needs durable fanout/replay and gap detection |
| Very short L1 TTL | Caps local residence | Does not guarantee read-after-write; increases L2 QPS |

For eventual consistency, broadcast/replay plus short bounded freshness often fits well. For strict paths, use source/version barriers; never assume a few seconds of TTL gives strong consistency.

### 8.4. L1 Publish Must Also Use Generation

Correct flow:

~~~text
L1 miss
  -> capture local generation
  -> Redis L2 read / source load
  -> validate schema/scope/freshUntil/revision
  -> local atomic publish only if generation unchanged
~~~

Do not guard only Redis `SET`; if an L1 copy is built from an older `CacheSnapshot` after an event arrives, Caffeine can still be re-polluted with stale data.

## 9. Generation/Floor Metadata: Retention, ABA, and Failover

Generation keys must not vanish arbitrarily while old loaders remain alive. If a key expires/evicts and resets to 0, an old loader holding token 0 from earlier looks valid again—a classic **ABA problem**.

### 9.1. How Lost Metadata Causes ABA

~~~text
T0 generation key absent -> loader A captures default 0.
T1 writer commits revision42; invalidation sets gen=1, floor=42.
T2 Redis evicts/loses generation and floor metadata.
T3 keys are recreated with default generation=0/floor=0.
T4 loader A resumes with token0, source revision41.
T5 compare sees generation0 and floor0 -> incorrectly accepts.
~~~

That is why you must never fall back unconditionally to default generation `0` after metadata may have been lost.

### 9.2. Retention Must Outlast In-Flight Loaders

A retention strategy must satisfy:

~~~text
metadata retention >=
    maximum in-flight loader duration
  + maximum cache freshness/retention window
  + event replay/reconciliation window
  + safety margin for failover/clock/operations
~~~

This condition holds only if **loaders enforce hard deadlines/cancellation**. If background refreshes or async tasks can run indefinitely, no finite TTL prevents old tokens from outliving tombstones.

### 9.3. Never Solve Retention with an Unbounded Map

Retaining generation/floor forever for every ID creates an unbounded metadata keyspace, repeating the module's capacity bug. Consider:

- Durable source revision/epoch in the source of truth as authority.
- Bounded tombstone retention exceeding max loader duration + replay window.
- A dedicated generation registry with quotas/cleanup and reconciliation.
- Region-wide epoch/namespace rotation when needed, with migration and cold-start budgets.
- Rejecting publishes when metadata is missing/untrusted rather than defaulting to token 0.

Designs must balance **fencing correctness and bounded metadata storage**; neither comes for free.

### 9.4. Redis maxmemory Eviction Must Not Silently Drop Fencing Metadata

If data and generation/floor share a Redis `allkeys-*` pool, metadata can be evicted. Losing metadata weakens stale-fill protection. Options:

1. Isolate fencing metadata in a store/pool with appropriate durable eviction semantics.
2. Store metadata keys under controlled retention/policies and alert on missing keys.
3. When missing metadata is detected after prior state existed, **fail closed**: mark cache identity untrusted, source-revalidate, and establish a safe new generation epoch.
4. Temporarily bypass caching if tokens cannot be verified.

Never treat a nil Redis GET as safe generation 0 unless you know the key was never created rather than evicted.

### 9.5. Failover and Async Replication

A Redis primary may have accepted new generation/floor writes that an asynchronous replica missed before failover. Post-failover, generation/floor can regress. When correctness requires strict monotonic revisions, Redis-only metadata is not the final authority; rely on source revision floors/consistency tokens or outbox/source reconciliation. On detecting failover/offset regression, mark affected cache regions untrusted before resuming L1/L2 serving per policy.

### 9.6. Initializing Metadata and Recovering from Loss

`GET generation = nil` does not distinguish a brand-new key from evicted metadata. Therefore:

1. `capture` must not return default token `0` when metadata is missing; return an `untrusted` state.
2. Publish scripts return `-3` if generation or revision floor is missing.
3. Invalidation scripts also return `-3` if metadata is incomplete; never trust the incoming event as the sole new floor because it could be duplicate/out-of-order.
4. Recovery reads the **current revision from the authoritative source** or durable fencing registry, verifies event/consumer progress, and establishes a fresh epoch/namespace.
5. If you cannot prove the new epoch is disjoint from all in-flight tokens, disable the cache path/rotate namespace and drain/cancel old loaders before re-enabling.

A genuinely new key can bootstrap from the primary source via a guarded initialize-and-publish operation. Without a durable marker separating "new key" from "lost metadata," never assume it is a first load. Rotating namespaces (e.g., v4→v5) isolates old loaders writing to v4; new readers use v5 only once source state is verified.

**Principle:** missing metadata is a correctness/dependency state, not an ordinary cache miss. Failing closed may dip hit rates briefly while preventing stale loaders from slipping in on recycled tokens.

## 10. Re-Testing Stale-Fill After Adding Fencing

A solid regression test must replay the exact timeline of the naive test. The only change is routing loader publishes through the guard.

### 10.1. JUnit Test: Old Loader Rejected

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FencedStaleFillTest {
    @Test
    void oldLoaderCannotRepublishAfterInvalidation() throws Exception {
        Cache<String, CacheSnapshot> raw = Caffeine.newBuilder()
            .maximumSize(100)
            .build();
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-05T03:00:00Z"), ZoneOffset.UTC
        );
        LocalFencedCache fenced = new LocalFencedCache(raw, clock);
        CountDownLatch sourceRead = new CountDownLatch(1);
        CountDownLatch allowPublish = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> oldLoad = pool.submit(() -> {
                long token = fenced.captureGeneration("P123");
                sourceRead.countDown();
                await(allowPublish);

                ProductCard stale = new ProductCard("P123", 1_250_000, 41);
                CacheSnapshot candidate = new CacheSnapshot(
                    stale, 41, token,
                    Instant.parse("2026-12-05T03:00:20Z")
                );
                return fenced.publish("P123", token, 0, candidate);
            });

            assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
            fenced.invalidate("P123", 42); // writer committed revision 42
            assertNull(raw.getIfPresent("P123"));

            allowPublish.countDown();
            assertFalse(oldLoad.get(2, TimeUnit.SECONDS));
            assertNull(raw.getIfPresent("P123"));
        } finally {
            allowPublish.countDown();
            pool.shutdownNow();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Timed out waiting for test gate");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AssertionError(e);
        }
    }
}
~~~

This test proves that **a loader capturing a generation before invalidation** cannot reinsert revision 41 into the local cache once the revision floor reaches 42. It does not prove Redis L2, event fanout, or failover correctness; those need separate integration tests.

### 10.2. Test Revision Floor Even When Generation Token Has Not Changed

An extra test supplies candidate revision 41 while the current floor is already 42. Publish must reject even if the generation token matches. This guards against loaders reading lagging replicas or writer paths that missed token capture timing.

### 10.3. Test Expired Deadlines

Use `Clock.fixed` or a fake clock to create a candidate with `freshUntil <= now`; publish must be rejected. Never use wall-clock sleeps for flaky TTL tests.

### 10.4. Test Concurrent Invalidation and Publish

Run many iterations with a barrier pitting both operations against the same key; after both futures finish, assert:

- Cache holds no previous-generation value.
- Cached source revision is not below the floor.
- If publish linearized before invalidation, invalidation removed it.
- If invalidation linearized before publish, publish was rejected.

Tests must not depend on scheduler luck; assert invariants once both futures complete.

## 11. Outbox Events: Duplicates, Out-of-Order, and Idempotent Invalidation

Event brokers can redeliver, retry, or deliver events late. Invalidation handlers must be **idempotent** and never allow the revision floor to move backward.

### 11.1. Out-of-Order Events

Suppose event revision 44 arrives before revision 43:

~~~text
Event rev44:
    floor = max(currentFloor, 44) = 44
    bump generation
    invalidate data

Event rev43 arrives later:
    max(44, 43) = 44
    do not lower floor
    do not restore older state
~~~

Never treat arrival order as source order. Compare `sourceRevision`/aggregate sequence; if events arrive with non-contiguous revisions, you may need gap detection/replay instead of assuming `max` alone suffices.

### 11.2. Duplicate Events

If event revision 44 is processed twice, the floor must not regress and generation must not spin up infinitely on retries. Use event ID deduplication or revision comparison logic; the sample script bumps only when the incoming revision exceeds the current floor.

### 11.3. Events Missing Revision or With Wrong Aggregate Identity

You cannot fence stale-fill reliably if an event lacks aggregate/revision identity. Reject/quarantine invalid events, increment metrics, and alert consumers; never reset the floor to 0 or delete keys in another tenant's namespace.

### 11.4. Entity Deletion Needs a Tombstone Revision

When a product is deleted, the tombstone event must carry the new revision/epoch. If you merely delete the row without a revision tombstone, an old loader can resurrect the entity before negative caching takes hold. Retain deletion markers long enough so old loaders/events cannot resurrect values; negative caches must carry scope and source revision.

### 11.5. Idempotency Does Not Guarantee Event Completeness

Outbox ensures events commit with DB transactions and relays can retry, yet does not by itself guarantee every consumer receives every event or every derived query key is found. Track consumer lag, replay, reconciliation, and dependency mapping separately.

## 12. Dependency-Based Invalidation: Entity Keys Are Not the Entire Cache

One `ProductChanged` event can impact multiple representations. Deleting only `product:P123` can leave query pages, negative lookups, category counts, or recommendation snapshots serving wrong data.

### 12.1. Illustrative Dependency Map

| Source Change | Affected Cache Regions | Why |
| --- | --- | --- |
| Product name changes | ProductCard, name-sorted QueryPage, category projection | Display fields and page ordering change |
| Price changes | Tier/currency ProductCard, price-filtered/sorted pages | Product may enter/exit top-N |
| Product hidden | ProductCard visibility, search/category pages, negative/visibility results | Item must no longer be served |
| New product created | Negative NotFound, empty search/category pages, counts | Previously empty results may change |
| Tenant permissions change | Scoped private projections/entitlements | Must not retain cached allows or private data |
| Category membership changes | Category pages, counts, navigation tree | Entity moves across query sets |

### 12.2. Why Deleting the Entity Key Does Not Fix Query Pages

Suppose a cached top-20 page holds `P101..P120`. Product `P999` previously sat outside the top 20. When P999's price drops to become the cheapest, the true query result must include P999 and push an old product out. Deleting `ProductCard:P999` leaves the cached ID list `P101..P120` untouched and wrong.

Options:

- Use query generations/versions per filter/sort domain and bump generation when events affect predicates.
- Maintain a dependency index to invalidate affected query families, bounding cardinality and maintenance overhead.
- Use short TTLs as part of a bounded-staleness contract paired with synthetic probes.
- Bypass caching for queries that cannot be invalidated reliably.

Never use a single global generation for all queries if one product update would turn the entire search cache cold and overload the source.

### 12.3. Aggregate Revision vs. Projection Generation

A product's `sourceRevision` fences entity snapshots, whereas query pages depend on multiple products/index generations. You may need separate entity revisions, category/price-index generations, search index watermarks, and projection schema versions. Never compare revisions of two different aggregates as one sequence unless the source defines a shared total order.

### 12.4. Retryable Ordered Invalidation Handler

~~~text
consume ProductChanged(event):
    validate event schema and aggregate identity
    update Redis entity revision floor + generation atomically
    delete/revalidate entity L2 key
    publish/broadcast local invalidation event to all pods
    update bounded query dependency generations
    record event applied offset/revision and lag
    acknowledge event only after durable steps complete
~~~

Redis, broker broadcast, and local L1 steps do not form one distributed transaction. Handlers need idempotency/retries, untrusted marking on partial failures, and reconciliation for offline pods/consumers. Never ack an event before required durable state updates complete per contract.

### 12.5. Visibility and Permission Changes Must Fail Closed

If the event is `ProductHidden` or `RoleRevoked`, stale grace must not apply automatically. A previously cached response may no longer be authorized for display. For authorization, check permissions at the boundary or query the source authority; cache scope fingerprints are a guard against accidental reuse, **not a substitute for authorization**.

## 13. Spring Service Orchestration: Read, Load, Publish, and Invalidate

A bare `@Cacheable` is insufficient for fencing. When races need guarding, services must implement explicit read/write paths or a custom cache adapter routing every publish through compare-and-set.

### 13.1. Read-Path Pseudocode

~~~java
ProductCard read(ProductKey key, long minimumRevision) {
    ProductCard l1 = localCache.getIfValid(key, minimumRevision);
    if (l1 != null) return l1;

    CacheToken token = redisFence.capture(key);
    if (!token.isTrusted()) {
        return sourcePolicy.readWithoutCache(key, minimumRevision);
    }

    CacheRead<ProductCard> l2 = redisCache.get(key);
    if (l2.isValidHit(token.revisionFloor(), minimumRevision)) {
        localCache.publishIfCurrent(key, token, l2.value());
        return l2.value();
    }
    if (l2.isUnavailable()) {
        return sourcePolicy.onRedisUnavailable(key, minimumRevision);
    }

    ProductSnapshot source = repository.readConsistent(key, minimumRevision);
    if (source.revision() < Math.max(token.revisionFloor(), minimumRevision)) {
        return sourcePolicy.onReplicaBehind(key);
    }

    CacheEnvelope<ProductCard> candidate =
        projector.toEnvelope(source, token.generation());
    PublishResult result = redisFence.publishIfCurrent(key, token, candidate);
    if (result.accepted()) {
        localCache.publishIfCurrent(key, token, candidate);
        return candidate.payload();
    }

    return sourcePolicy.onPublishRejected(key, minimumRevision);
}
~~~

These types/methods are **pseudocode**, not a copy-and-run class. The essential ordering to keep:

1. L1 hits must pass freshness/scope/revision policy.
2. Capture the fencing token before reading the source.
3. Distinguish L2 MISS from UNAVAILABLE/INCOMPATIBLE.
4. Source results must meet revision floor/required revision.
5. L2 publish is atomic compare-and-set.
6. L1 publish also checks tokens; events can arrive between L2 and L1 writes.
7. If publish is rejected, never return the stale value as if it were valid.

### 13.2. Why Not Put `@Cacheable` on the Whole Method?

`@Cacheable` checks the cache and returns hits before running the method body. If fencing tokens, source revisions, or authorization live solely inside the method body, hits bypass them. Spring Cache works well for simple regions, yet fenced paths need validation inside a cache adapter/service boundary invoked **before serving**.

### 13.3. Writer Invalidation Path

~~~text
DB transaction:
    update product to revision42
    insert outbox ProductChanged(revision42)
COMMIT

Outbox consumer:
    apply Redis floor/generation script
    invalidate local L1 on every pod
    invalidate dependent query generations
    persist/reconcile consumer progress
~~~

When product updates require immediate read-your-writes, writer responses must return the committed revision and readers must enforce `minimumRevision` instead of waiting on asynchronous events alone.

### 13.4. Cache Write Failures Must Not Roll Back Source Transactions

If DB commit of revision 42 succeeds while Redis invalidation temporarily fails, the outbox retries. Write API responses depend on the consistency contract:

- For eventual public catalogs, return success while bounding and monitoring event lag/temporary stale windows.
- For read-your-writes, return a revision token and enforce it on the next read.
- For security/authorization, you may need a synchronous revoke barrier/fail-closed behavior before reporting completion.

Never roll back the DB pretending Redis `DEL`/Lua and PostgreSQL commit share an atomic transaction; nor report a failed write prompting clients to retry mutations without idempotency keys.

## 14. Source Loader Concurrency, Single-Flight, and Retries When Publish Is Fenced

When stale loaders get rejected, concurrent requests may retry simultaneously. If every invalidation sparks a reload wave, stale-fill is blocked yet the source suffers a **retry storm**.

### 14.1. Retry Rules

- Bound retries with an end-to-end deadline.
- Source reads must reach the revision floor; route to primary/consistent reads if policy permits.
- Coalesce same-key reloads within each pod.
- Apply global source concurrency budgets when many pods miss together.
- Stop retrying continuously if event generations flip rapidly; return a safe error/busy response.
- Never write stale candidates to cache just to "cut retries."

### 14.2. Local Single-Flight Is Not a Global Lock

Caffeine `LoadingCache.get(key)` or local coalescing merges same-key calls within one JVM. 8 pods can still issue one source load each. If global coordination is needed, design leases/fencing/timeouts and crash recovery; **never use a Redis lock without a fencing token** assuming an expired holder cannot still publish late.

### 14.3. Leases Need Fencing Tokens, Not Just Lock Keys

A distributed lock TTL expires while holder A is still querying the DB; holder B acquires a new lock, reads revision 42, and publishes; then A wakes up and publishes revision 41. Lock TTL alone does not stop A from writing late. Only monotonic fencing tokens verified at publish time prevent that.

### 14.4. Bulkheads and Backpressure

Enforce limits:

~~~text
max in-flight source loads per pod
max global source loads for cache region
max waiters per single-flight key
max loader duration/deadline
max retry attempts and retry budget
max prewarm/invalidation rebuild rate
~~~

Base limits on region/source capacity; never use unbounded queues that turn overload into multi-minute latency. Beyond budget, shed load or return safe errors per API contract.

### 14.5. Jitter Does Not Replace Fencing

TTL jitter spreads synchronized expirations across keys, yet a loader started before invalidation can still write stale data after an event arrives. Jitter addresses synchronized expiry; generation/revision guards address stale publishes. Use both when workloads require them.

## 15. Observability: Proving Stale-Fill Is Blocked

A dashboard showing only Redis hit ratio cannot tell whether stale loaders are publishing after invalidation. Instrument **publish decisions, revision guards, event propagation, local L1 health, and source retries**.

### 15.1. Suggested Metric Contract

These are **custom application metrics** requiring explicit instrumentation; they do not appear merely by enabling Actuator/Micrometer:

~~~text
cache_publish_total{region,tier,outcome}
cache_stale_publish_rejected_total{region,tier,cause}
cache_revision_below_floor_total{region,tier}
cache_generation_mismatch_total{region,tier}
cache_invalidation_event_total{region,result}
cache_invalidation_lag_seconds_bucket{region,le}
cache_local_consumer_state{region,state}
cache_local_cache_untrusted_total{region,cause}
cache_source_load_total{region,result}
cache_source_load_inflight{region}
cache_source_revision_lag_total{region,source}
cache_fence_metadata_missing_total{region}
cache_fence_metadata_recovered_total{region}
~~~

Conventions:

- `outcome`: `accepted`, `rejected_generation`, `rejected_revision`, `rejected_expired`, `error`.
- `cause`: bounded enum such as `generation_changed`, `revision_below_floor`, `deadline_elapsed`, `metadata_missing`.
- `result`: `applied`, `duplicate`, `out_of_order`, `invalid`, `retry`.
- `state`: `healthy`, `disconnected`, `replaying`, `untrusted`.

Never put product IDs, tenant IDs, full cache keys, event IDs, or loader IDs into Prometheus labels. Those IDs belong in redacted sampled secure traces/logs; metric labels need low cardinality.

### 15.2. Invalidation Lag Must Measure Commit-to-Apply

`cache_invalidation_lag_seconds` should measure elapsed time from **source commit/outbox timestamp** until guards/floors update everywhere required. Measuring only broker publish-to-consume misses relay delays and local L1 fanout. Across 8 pods, track local apply lag or consumer state in telemetry with cardinality controls.

### 15.3. Loader Duration and Rejected Publishes

A `rejected_generation` spike after an event burst can simply show fencing blocking stale loaders; do not treat it blindly as a failure. Yet if rejection rates stay elevated while source loads/retries climb and API p99 degrades, invalidation may be overly broad or loaders too slow.

View alongside:

- `cache_source_load_inflight`.
- Source loader p95/p99.
- Rejected publish rate.
- `source_revision_below_floor`.
- Redis Lua errors/latency.
- Untrusted/disconnected Caffeine pods.
- API SLO/error-budget burn.

### 15.4. Sample PromQL Queries

Rejected stale publishes by region:

~~~promql
sum by (region, cause) (
  rate(cache_stale_publish_rejected_total[5m])
)
~~~

Ratio of publishes rejected due to generation mismatch:

~~~promql
sum by (region) (
  rate(cache_publish_total{outcome="rejected_generation"}[5m])
)
/
sum by (region) (
  rate(cache_publish_total[5m])
)
~~~

p99 invalidation lag from histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, region) (
    rate(cache_invalidation_lag_seconds_bucket[5m])
  )
)
~~~

Source load attempts/s:

~~~promql
sum by (region) (
  rate(cache_source_load_total[5m])
)
~~~

These queries match the metric contract above. Verify real histogram buckets/labels before alerting; never average per-pod p99s.

### 15.5. Alerts Distinguishing Correctness from Capacity

| Signal | Action |
| --- | --- |
| Confirmed stale serve under hard freshness/security contract | Page/contain immediately |
| Scope mismatch or revision regression served | Page/contain immediately |
| Invalidation lag exceeds approved consistency budget | Hold rollout or page by endpoint impact |
| Pod local consumer disconnected/untrusted | Stop local cache hits or pull pod from traffic |
| Rejected stale publishes rise while API/source stay healthy | Informational/diagnostic; inspect event bursts and loader duration |
| Rejected publishes + source QPS/p99 climb | Hold ramp, protect source, investigate retry amplification |
| Fence metadata missing/evicted | Fail closed for affected cache path, reconcile |
| Redis Lua/script errors rise | Dependency alert; never bypass guard with plain SET |

### 15.6. Tracing a Loader

A helpful trace records:

~~~text
cache.load:
    region=product_card
    tier=l2
    captured_generation=7
    candidate_source_revision=41
    result=rejected_generation
    loader_duration_ms=180
~~~

Omit raw keys, private payloads, and tenant identifiers. Traces explain **why** a loader was rejected; metrics track system-wide frequency.

## 16. Integrated Lab: Reproduce, Fix, and Verify Across L1/L2

Run the lab in a Spring Boot test project or sandbox module with a test Redis instance and test PostgreSQL data. Without a real broker, use an in-memory event dispatcher for ordering tests, then add integration tests for durable fanout.

### 16.1. Prepare Fixtures

Create product `P123` with:

~~~text
revision 41
priceMinor 1250000
freshUntil = T0 + 30 seconds
~~~

Source writer executes:

~~~sql
BEGIN;
UPDATE product
SET price_minor = 1190000,
    revision = 42
WHERE product_id = 'P123';

INSERT INTO outbox(event_type, aggregate_id, aggregate_revision, payload)
VALUES ('ProductChanged', 'P123', 42, :event_payload);
COMMIT;
~~~

This SQL illustrates transactional outbox; real schemas/indexes/locking depend on your database. Ensure the update and outbox row share the same transaction and never emit events pre-commit.

### 16.2. Test 1 — Reproduce the Bug Without Fencing

1. Seed revision 41 in source.
2. Start loader A; return revision 41 from source read and pause on a latch.
3. Commit revision 42 and emit event.
4. Invalidation deletes Redis L2 and Caffeine L1.
5. Release latch so loader A resumes and SETs revision 41.
6. Read from pod B; confirm cache returns revision 41.

**Expected:** the reproduction test fails if asserting a clean cache without stale values. Log the timeline so learners see invalidation succeeded before the stale write occurred.

### 16.3. Test 2 — Local L1 Fencing

1. Create a bounded Caffeine cache and local generation coordinator.
2. Repeat the timeline from Test 1.
3. Invoke local invalidation with committed revision 42 before releasing the latch.
4. Assert loader A `publish=false` and L1 does not contain revision 41.
5. Re-read source revision 42 and publish validly under the new generation.

**Expected:** old loader A cannot resurrect the stale entry.

### 16.4. Test 3 — Redis L2 Fencing with Lua

1. Using a test Redis instance, create data/generation/floor keys in the same hash slot.
2. Loader A captures generation 7 / floor 41.
3. Invalidation script applies revision 42, increments generation, and deletes data.
4. Loader A invokes the publish script with token 7 / revision 41.
5. Assert return `0` (generation mismatch) or equivalent rejection.
6. A new loader captures generation 8, reads revision 42, and publishes with positive remaining TTL.
7. Assert the Redis data envelope holds revision 42 with TTL not exceeding `freshUntil`.

Also test the case where the publish script linearizes **before** invalidation: once invalidation completes, the data key must be gone.

### 16.5. Test 4 — Source Replica Lag

1. Redis floor is already 42.
2. Source replica fixture returns revision 41.
3. Reader must reject the source snapshot without publishing.
4. Primary returns revision 42; reader may publish if token remains current.
5. If deadline expires before primary responds, return a safe error per policy.

### 16.6. Test 5 — Duplicate and Out-of-Order Events

Deliver in sequence:

~~~text
ProductChanged rev44
ProductChanged rev44 (duplicate)
ProductChanged rev43 (late)
ProductChanged rev45
~~~

Assert:

- Final floor is 45, never regresses.
- Duplicates cause no infinite generation churn.
- Late rev43 does not make rev44/45 cache valid if policy requires floor 45.
- Event rev45 invalidates/revalidates the entity and dependent projections cleanly.

### 16.7. Test 6 — Multiple Pods and Offline Pod

Start 3 local consumers A/B/C:

1. All cache revision 41.
2. Disconnect consumer B.
3. Commit revision 42; A/C receive invalidation and bump local generation.
4. While B stays offline, verify B's local state turns `untrusted` or local hits are blocked.
5. Reconnect B and replay/reconcile.
6. Allow L1 hits on B only after catch-up.

Test topologies must match the real broker. If a single shared consumer group distributes events, tests will show a pod can miss events; never call that broadcast.

### 16.8. Test 7 — Metadata Eviction / ABA

1. Loader A captures token 0.
2. Invalidation raises floor 42 / generation 1.
3. Delete/evict test metadata keys.
4. Release loader A.
5. Assert the system detects missing/untrusted metadata and **does not** default to token 0 and publish revision 41.

This test is crucial whenever Redis runs `allkeys-*` or failover can lose metadata.

### 16.9. Test 8 — Post-Invalidation Cache Stampede

Have 8 pods miss a hot key concurrently right after an event:

- Measure source load attempts, single-flight waiters, and global in-flight.
- Assert concurrency stays within budget.
- Assert every candidate publish passes the generation/revision guard.
- Assert API deadlines and safe error policies.

### 16.10. Test 9 — Derived Query Page

A cached top-20 page excludes P999. After P999's price drops:

- Invalidate or bump the appropriate query generation.
- Rebuild the page from source/index.
- Assert P999 appears in its proper slot and one old item drops out.
- Never check only the `ProductCard` entity.

### 16.11. Test 10 — Read-Your-Writes

Writer commits revision 42 and returns `minimumRevision=42`. Immediately after, a reader encounters cached revision 41 while the outbox still lags. Assert the reader never returns revision 41 for that request; it must read a more consistent source or return a safe error on deadline expiration.

## 17. Lab PASS Criteria

| Area | PASS Condition |
| --- | --- |
| Reproduction | Naive test reproduces stale-fill deterministically using latches, without sleep-based ordering |
| Local fencing | L1 rejects old loaders after generation bump |
| Distributed fencing | Redis publish/invalidate are atomic over the same identity/hash slot |
| Revision | Never serves/publishes below known revision floor |
| Freshness | TTL/L1 copies never exceed source `freshUntil` |
| Event delivery | Duplicate/out-of-order idempotent; pod gaps detected/reconciled |
| Metadata | Missing/evicted/failover state never silently defaults to a safe generation |
| Source safety | Retries/single-flight/bulkheads bounded after rejections/misses |
| Derived cache | Query membership/order/negative cache updated properly |
| Observability | Rejected publishes, invalidation lag, consumer state, and source load measured |
| API semantics | Read-your-writes/strict paths meet required revision; eventual paths stay within budget |

**Fail** if you only verify a Redis key was deleted at one point without testing an in-flight loader, or if stale values do not appear in a test without proving every writer path enforces fencing.

## 18. Runbook: Detecting and Handling Stale-Fill in Production

### 18.1. When to Open an Incident

Signals that warrant investigation:

- Synthetic probes or source-revision checks detect cached responses below floor.
- `cache_stale_publish_rejected_total` spikes sharply after event bursts.
- An invalidated key reappears with an older source revision.
- Local L1 consumer enters disconnected/untrusted state or event offsets show gaps.
- Redis failover/eviction causes missing fencing metadata.
- Invalidation lag breaches freshness/consistency budgets.
- API p99/source QPS climb alongside stale publish rejections/retries.

A single rejected publish **may simply show the guard doing its job**. Whether it is an incident depends on whether stale data was served, consistency contracts were breached, metadata remains trustworthy, or the source is overloading.

### 18.2. Ordered Diagnosis

1. **Confirm user impact/correctness:** endpoint, tenant/scope, current source revision, and served revision.
2. **Identify cache tier:** Caffeine L1, Redis L2, or derived query/negative cache.
3. **Reconstruct timeline:** source commit, outbox insert/publish, consumer apply, loader start/source read, publish attempt, subsequent cache read.
4. **Inspect tokens:** captured generation, current generation, revision floor, `freshUntil`, and metadata trust state.
5. **Inspect source:** primary vs. replica, replica lag, revision monotonicity, and transaction commit.
6. **Inspect events:** duplicates/out-of-order, consumer lag/gaps, offline pods, replay/ack status.
7. **Inspect source pressure:** retries, single-flight waiters, DB pool pending, source QPS/p99.

Never conclude "Redis DEL failed" just because a key reappeared; find **which writer published after DEL**.

### 18.3. If Stale Values Were Served

- Temporarily bypass/disable the affected cache region per policy; fail closed for security/authorization.
- Read the authoritative source and verify the exact revision/representation.
- Apply the new revision floor/generation and targetedly invalidate all related tiers/derived keys.
- Mark lagging local caches untrusted; clear/replay before allowing L1 hits again.
- Protect the source with bounded concurrency; never purge system-wide if the DB is near capacity.
- Record payload schemas, source revisions, and event IDs in redacted secure diagnostics.
- Create a deterministic regression test from the real timeline.

### 18.4. If Stale Publishes Are Rejected Continuously

Inspect loader duration, query latency, event frequency, and invalidation scope. A source load lasting longer than multiple events keeps losing its generation. Mitigations:

- Cut source loader latency or split queries into bounded work.
- Coalesce/reuse a new loader once events settle.
- Temporarily throttle traffic or shed load for hot keys.
- Switch to a more consistent source read if replicas lag.
- Eliminate unbounded retry loops.

Never disable fencing to "restore hit rate"; that reopens the race.

### 18.5. If a Local Consumer Disconnects

1. Mark the pod `untrusted` and stop serving local cache hits for the affected region.
2. Check broker connectivity, offset/consumer group topology, and event backlog.
3. Replay events or reconcile against current source revision/generation.
4. If catch-up cannot be proved, clear L1 and re-warm with rate bounds.
5. Return the pod to traffic only once the consumer is healthy and synthetic probes pass.

### 18.6. If Fencing Metadata Is Evicted or Redis Fails Over

- Never default nil metadata to generation 0.
- Disable the affected cache path/namespace.
- Read the authoritative source or durable registry to rebuild the floor.
- If you cannot prove the new epoch cannot collide with in-flight tokens, rotate the namespace and drain/cancel old loaders.
- Restart consumers/replay outbox from a safe offset.
- Warm hot keys at a bounded rate while watching source load and API p99.

### 18.7. Recovery Criteria

Close the incident only when:

- Probes/monitored traffic show zero stale serves past contract.
- Revision floor/generation metadata are trusted or the cache region moved to a clean namespace.
- All pods report healthy/reconciled local invalidation state.
- Outbox/consumer lag is back inside budget with zero unresolved gaps.
- Source QPS, in-flight loads, retries, and DB pool are back in safe ranges.
- L1/L2 caches warm smoothly without a fresh miss storm.
- Regression tests and root-cause owners are assigned.

An empty cache after a full purge while the DB remains overloaded is **not recovery**.

## 19. Deployment Checklist and Common Pitfalls

### 19.1. Pre-Production Fencing Checklist

| Item | PASS Condition |
| --- | --- |
| Source version | Every cache-relevant change increments a monotonic source revision/epoch |
| Cache identity | Keys include all tenant/locale/currency/tier/visibility dimensions |
| Loader lifecycle | Every loader enforces hard deadlines/cancellation |
| Capture | Tokens captured before source reads; missing metadata never defaults to safe |
| Publish | All writers use atomic compare-and-set checking generation/revision/freshness |
| Invalidation | Floor/generation updates and data deletes are atomic in the same Redis slot |
| L1 | Publish/invalidate share per-key synchronization; all pods receive/replay events |
| Outbox | DB mutation + outbox share one transaction; consumers are idempotent/retryable |
| Event ordering | Duplicate/out-of-order events never lower the floor |
| Derived caches | Query membership/order/counts and negative results use dependency invalidation |
| Metadata retention | Floor/generation outlive loader/replay windows or rely on durable authority |
| Failover | Missing/regressed metadata marks cache untrusted; reconciliation exists |
| Freshness | L1/L2 TTLs never exceed absolute source deadlines |
| Source safety | Single-flight, bulkheads, deadlines, and retry budgets verified |
| Observability | Rejected publishes, revision lag, event lag, local consumer state, source load |
| Tests | Naive reproduction fails; fenced local/distributed tests pass |
| Runbook | Containment, recovery, owners, and rollback clear |

### 19.2. Design Pitfalls to Avoid

1. **Calling DEL and assuming in-flight loaders are cancelled.** Running loaders can still write afterward.
2. **Checking generation and calling `put` separately.** Invalidation can slip between check and write.
3. **Using local `synchronized` alone.** Offers zero protection across other pods.
4. **Using Redis lock TTLs without fencing tokens.** Slow holders wake up after lease expiry and overwrite.
5. **Treating outbox as a distributed DB–Redis transaction.** Events still experience propagation lag.
6. **Defaulting missing generation to 0.** Reuses old tokens after eviction/ABA.
7. **Letting Redis `allkeys-*` evict revision floor/generation.** Cache data gets protected while the guard metadata vanishes.
8. **Comparing source timestamps instead of revisions without semantics.** Clock skew and resolution distort order.
9. **Letting lagging replicas publish below the floor.** Stale data returns even after invalidation arrived.
10. **Resetting TTL when copying L2→L1.** Extends stale snapshot lifetimes.
11. **Invalidating only entity keys.** Leaves query pages and negative caches wrong.
12. **Using one shared consumer group as broadcast.** Not every pod receives every event.
13. **Acking events before local/shared invalidation is durable.** Crashes drop events permanently.
14. **Retrying loaders endlessly as generations churn.** Triggers source storms.
15. **Returning stale source snapshots to callers despite rejected publish.** Check request consistency separately.
16. **Testing only the happy path.** Races require latches/barriers to force exact interleavings.
17. **Using `Thread.sleep` to stage concurrency.** Produces flaky, irreproducible tests.
18. **Skipping failover/metadata-loss tests.** Guards break silently when Redis state regresses or disappears.
19. **Putting product/tenant IDs in metric labels.** Causes cardinality explosion and privacy risks.
20. **Disabling guards when rejected publishes rise.** Masks symptoms by reopening correctness bugs.

### 19.3. Self-Check Questions

1. Describe the stale-fill timeline involving loader A, writer, and invalidation consumer.
2. Why are latch-based tests more reliable than `Thread.sleep` tests?
3. How does a fencing generation differ from a source revision floor?
4. Why is checking a token and then calling `cache.put` non-atomic?
5. How must `compute` be used on both publish and invalidate to keep local L1 free of stale-fill?
6. Why are local locks insufficient across 8 pods?
7. Which conditions must a Redis Lua publish script verify?
8. Why must data, generation, and revision-floor keys share the same Redis Cluster hash slot?
9. Why can Lua `tonumber` be unsafe for large 64-bit revisions?
10. What does an outbox solve, and what does it not solve?
11. How do you satisfy read-your-writes when invalidation events lag?
12. If a read replica returns a revision below the floor, what should the reader do?
13. Why doesn't Redis Pub/Sub guarantee offline pods receive missed invalidations?
14. How does a shared consumer group differ from per-pod broadcast?
15. How does ABA occur when generation/floor metadata is evicted and recreated?
16. Why can't generation metadata be kept forever without capacity controls?
17. When should you rotate namespaces instead of re-initializing lost metadata?
18. Why must `ProductChanged` invalidate query pages even after the entity key is deleted?
19. Does local single-flight protect the database when 8 pods miss simultaneously?
20. Is an uptick in rejected publishes always an incident? Which signals distinguish it?
21. Which metrics prove invalidation lag exceeded the consistency budget?
22. Why must source timeouts never populate negative caches?
23. When stale values have been served, what containment protects both source and correctness?
24. List the conditions required before closing a stale-fill incident.

### 19.4. Conclusion

**Reproducing and resolving the post-invalidation stale-fill race** takes more than issuing `DEL`. Loaders can read an older source revision before a writer commits, finish after the cache is cleared, and re-seed incorrect data. The fix issues fencing tokens before source reads, advances generation/revision floors on invalidation, and publishes only when the token remains current, revision meets the floor, scope matches, and source deadlines hold.

In a Caffeine L1 + Redis L2 system, guards must cover **every write path and every pod**. Redis publish/invalidation needs atomic compare-and-set; local L1 needs per-key synchronization and event fanout/replay. Transactional outbox ensures events commit alongside DB mutations yet still introduces propagation lag; read-your-writes or strong consistency require separate revision tokens/source barriers. Fencing metadata needs retention/failover planning, failing closed or rotating namespaces on loss rather than defaulting generations back to 0.

Within **DATA_CACHING**, the lab passes when latch tests reproduce the flaw in the naive implementation, fencing tests block stale-fill on L1/L2, duplicate/out-of-order events and offline pods are handled, source concurrency stays within budget, and dashboards/runbooks prove recovery. **A cache is correct only when every served value honors current source revision, freshness deadline, and scope—even while an old loader is still running.**
