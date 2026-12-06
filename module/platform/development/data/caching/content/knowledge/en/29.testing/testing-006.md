# Testing the Race Between Cache Load and Source Updates

> **Module:** DATA_CACHING · **Chapter:** Testing
>
> Cache-aside, Caffeine, Redis, and Spring Cache all reduce latency when subsequent reads avoid querying the database. However, the cache does not participate in the same transaction as the data source. One request can **read an old snapshot** and pause right before writing to the cache, while another request **commits a new value and invalidates the cache**; then the first request resumes and **puts the stale data back into the cache**. This bug is commonly known as *stale repopulation*, *stale cache fill*, or a *read–write race*. You cannot prove a system is safe by testing "reading twice calls the DB once"; you must actively schedule execution so contention occurs, then assert a revision/freshness invariant.
>
> This lesson practices identifying race schedules, writing Java/JUnit tests with latches/barriers instead of sleep, distinguishing cache provider concurrency from data consistency, applying versioned keys, revision fences, compare-and-set, and transaction-aware invalidation, and testing across multi-pod deployments, read replicas, CDC, and multi-tier caches. Code snippets are educational units; when adopting them in real projects, adapt them to your Java/Spring/Caffeine/Redis/DB versions and write matching integration tests.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Express the race between **cache miss → read source → cache put** and **source update → commit → invalidate** using an interleaved schedule with pause points.
2. Distinguish **business ordering** (*happens-before* of observed steps), **atomicity** of a single cache operation, database **transaction isolation**, and request **freshness contracts**.
3. Build deterministic tests using `CountDownLatch`, `CyclicBarrier`, `CompletableFuture`, or test hooks—never relying on `Thread.sleep()` hoping a race manifests.
4. Define test oracles: a reader requiring revision 42 **must not receive rev41**, or a committed write must become visible within the approved commit-to-visible bound.
5. Test not only single entity IDs, but also **negative caches, query lists, sort/page/count, multi-key/multi-tenant** cases, and data governing permissions or transactions.
6. Understand the limits of Caffeine `Cache.get(key, loader)`, Spring `@Cacheable(sync=true)`, and Redis atomic `SET`/Lua: none automatically guarantee source freshness after a DB commit.
7. Write tests for versioned namespaces/epochs, minimum revisions, revision fences, and CAS; recognize how deleting the fence itself removes protection.
8. Test read replica lag, external SQL/ETL bypassing ORM, late outbox/CDC events, and per-pod Caffeine L1 caches.
9. Use load/stress tests to measure frequency, while relying on **orchestrated schedules and explicit invariants** as reproducible proof for logic bugs.
10. Connect test outcomes to TTL, invalidation, stampede prevention, source QPS, p99, capacity, and stale violations in `DATA_CACHING` operations.

**Central question:** After the source confirms a new revision has committed and invalidation reports completion, can a loader that started before the commit still write stale data into the cache used by new readers?

## 2. Core Model and Consistent Terminology

### 2.1. Cache-Aside Does Not Share a Transaction With the Source

A common implementation:

~~~text
READ:
  value = cache.get(key)
  if value != null: return value
  snapshot = db.read(key)
  cache.put(key, snapshot)
  return snapshot

WRITE:
  db.update(key, newValue)
  db.commit()
  cache.invalidate(key)
~~~

Each operation looks fine in isolation. The bug arises because **reading the source** and **populating the cache** do not share an atomic boundary with commit/evict.

| Term | Meaning in this lesson | Common confusion |
| --- | --- | --- |
| Source of truth | Primary DB/service authoritative for committed state | A read replica may lag even on a fresh cache miss |
| Snapshot revision | Source version attached to a read, ordered within a scope | `cachedAt=now` cannot substitute for revision |
| Cache fill | Writing a snapshot to Caffeine/Redis after reading source | Late completion can write backward |
| Invalidation | Deleting/invalidating cached entries after change | Successful delete does not forbid future PUTs by old loaders |
| Stale repopulation | Old loader writes stale data after invalidation | Distinct from pre-existing stale hits |
| Single-flight | Coalescing concurrent loads for the same key | Does not prove source freshness or block old loaders relative to writers |
| Revision fence | Watermark rejecting snapshots older than known revisions | Deleting the fence with the key reopens the hole |
| Dataset epoch | Namespace version for a query/tenant group | Epoch metadata must stay fresh and never regress |
| Commit-to-visible | Time from commit until readers in scope observe the new copy | Not the same as TTL or cache put age |

### 2.2. Races Differ From Permitted Staleness

A catalog UI may allow 30-second stale data, whereas **price confirmation, inventory reservation, or permission revocation** may demand source-fresh decisions. Tests must identify **which step is under verification** before calling a stale read a bug. For instance, a strong test specifying `minimumRevision=42` must ensure no result below 42 is returned; an eventual test measures convergence time against the SLO rather than forcing linearizability onto every cache.

### 2.3. Local Atomicity Does Not Imply Cross-DB/Redis Correctness

Redis `SET` is atomic for one key in Redis, and Caffeine ensures thread-safe APIs inside one instance. Yet neither knows what the DB just committed without a revision, fence, or event. An atomic cache put can still **atomically write a stale value**.

## 3. Classic Race Schedule: Old Loader Completes After Invalidation

### 3.1. A Bug-Inducing Interleaving

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Cache
    participant D as Database
    participant B as Writer B
    A->>C: GET product:982
    C-->>A: MISS
    A->>D: SELECT product 982
    D-->>A: status=ACTIVE, revision=41
    Note over A: Pause before cache PUT
    B->>D: UPDATE status=INACTIVE; COMMIT revision=42
    B->>C: INVALIDATE product:982
    C-->>B: OK
    Note over A: Resume old loader
    A->>C: PUT product:982 = rev41
    A-->>A: Return old snapshot
    Note over C: Cache holds rev41 after rev42 committed
~~~

**What to prove:** In a cache-aside implementation executing separate read and put steps as above, this schedule leaves rev41 cached after the writer committed rev42 and invalidated. With Caffeine `Cache.get(key, mappingFunction)`, the provider synchronizes per key; **never assume the independent PUT schedule in the diagram applies identically**. Tests use a decoupled cache-aside store first to reproduce the bug, then test real provider APIs separately.

### 3.2. Key Interleaving Points

~~~text
A1  Reader GET -> MISS
A2  DB SELECT returns snapshot rev41
--- PAUSE READER ---
B1  Writer UPDATEs source
B2  COMMIT rev42
B3  Cache invalidation of rev41 completes
--- RESUME READER ---
A3  Reader PUT rev41
C1  Reader C GET -> rev41 (without fence/epoch)
~~~

Key facts:

- `B2` before `B3` only means DB committed before invalidation; it does not mean all old loaders have finished.
- `B3` before `A3` is the exact schedule to force deliberately.
- If `C1` requires minimum revision 42, returning 41 is a **definite violation**.
- If the system allows bounded staleness, measure violations against the contract (time since commit, revision age, data scope), never applying "just committed so must never be stale" blindly to every endpoint.

### 3.3. Why Pure Stress Tests Rarely Catch It

When DB `SELECT` takes 2–5 ms, the window between `SELECT` and `PUT` is tiny. Firing 100,000 parallel requests might miss that exact ordering or produce unexplained flaky failures. A deterministic test places a **pause right after fetching the snapshot and before cache put**, runs the writer commit/invalidate in between, then releases the reader. Proof is the schedule + oracle, not sleeping 100 ms hoping the race hits.

## 4. Oracle: Explicitly Define What Counts as PASS/FAIL

### 4.1. A Revision-Based Contract

Suppose `productId=982` has committed revision 42 in its tenant/dataset. A GET with `minimumRevision=42` must satisfy:

~~~text
PASS:
  - Return product revision>=42 in the right scope; or
  - If unable to satisfy, return a valid error/retry/degraded outcome,
    never silently returning rev41 as if the contract were met.

FAIL:
  - Return revision 41 with HTTP 200 claiming read-your-writes succeeded;
  - Store rev41 under a key/namespace claiming current epoch 42;
  - Regress epoch metadata 42 -> 41.
~~~

**Do not misuse `minRevision`:** Revision numbers are comparable only within the same ordering domain (entity, tenant, dataset) and lineage; versions from pricing and inventory services are not directly comparable integers. After a DB restore/fork, a source generation ID may also be needed.

### 4.2. Three Assertion Tiers

| Tier | Assertion | Why needed |
| --- | --- | --- |
| **Cache storage** | After stale loader completes, cache does not store rev41 under the key used by rev42 readers | Prevents stale repopulation |
| **API behavior** | Clients requesting revision 42 never receive rev41 | Protects user contract even if internal cache retains old keys |
| **Operational SLO** | After COMMIT, all reader scopes converge within approved bounds | Protects source→CDC→L1/L2→HTTP, not just one JVM |

Some designs intentionally retain old versioned entries to serve readers pinned to snapshot epoch 41: having rev41 **present in cache** is not by itself a bug. The bug is serving that entry to a request demanding epoch 42. Storage tests must therefore check **which namespace is used** and the revision/epoch contract.

### 4.3. Tests Must Distinguish a Write Call From Actual Source COMMIT

When a writer calls `repository.save()` inside an open transaction, other reads may not see the change yet. Tests must wait for **transaction commit completion** (not mid-method) before letting the loader populate the cache. With Spring `@Transactional`, pre-commit invalidation in an event listener introduces its own race; record the exact schedule.

## 5. Building a Minimal Race-Prone Baseline in Java 17

The first goal is **proving the bug exists** in a split `getIfPresent/read/put` cache-aside model before fixing it with revisions or epochs. Using a thread-safe store and a versioned fake source, this test verifies interleaving logic without replacing DB/Redis integration tests.

### 5.1. Model, Source, and Test Hook

~~~java
// ProductSnapshot.java (Java 17)
package example.caching;

public record ProductSnapshot(
        long productId,
        String status,
        long revision
) {}
~~~

~~~java
// Source.java
package example.caching;

public interface Source {
    ProductSnapshot read(long productId);
}
~~~

~~~java
// CacheAsideReader.java
package example.caching;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;

public final class CacheAsideReader {
    private final ConcurrentMap<Long, ProductSnapshot> cache =
            new ConcurrentHashMap<>();
    private final Source source;
    private final Consumer<ProductSnapshot> afterSourceRead;

    public CacheAsideReader(
            Source source,
            Consumer<ProductSnapshot> afterSourceRead) {
        this.source = source;
        this.afterSourceRead = afterSourceRead;
    }

    public ProductSnapshot get(long id) {
        ProductSnapshot cached = cache.get(id);
        if (cached != null) {
            return cached;
        }
        ProductSnapshot loaded = source.read(id);
        afterSourceRead.accept(loaded); // Test can pause here.
        cache.put(id, loaded);          // Old loader may put late.
        return loaded;
    }

    public void invalidate(long id) {
        cache.remove(id);
    }

    public ProductSnapshot peek(long id) {
        return cache.get(id);
    }
}
~~~

This is an **intentionally flawed example**, not an implementation recommendation. `ConcurrentHashMap` only makes individual operations thread-safe; it does not make `source.read → cache.put` atomic relative to DB updates and `cache.remove`. The `afterSourceRead` hook is for testing only; production code should never add thread sleeps inside loaders.

### 5.2. Fake Source With Revision Commits

~~~java
// FakeProductSource.java
package example.caching;

import java.util.concurrent.atomic.AtomicReference;

public final class FakeProductSource implements Source {
    private final AtomicReference<ProductSnapshot> committed =
            new AtomicReference<>(
                    new ProductSnapshot(982L, "ACTIVE", 41L));

    @Override
    public ProductSnapshot read(long id) {
        ProductSnapshot result = committed.get();
        if (result.productId() != id) {
            throw new IllegalArgumentException("Unknown product");
        }
        return result;
    }

    public void commit(ProductSnapshot next) {
        committed.set(next);
    }
}
~~~

`AtomicReference.set` **simulates post-commit visibility**, not a real JDBC transaction. This fake clarifies the schedule; real DB integration in later sections tests auto-commit, isolation, and event timing.

## 6. JUnit 5: Reproducing Stale Repopulation With Latches

### 6.1. Two Latches Enforce Ordering Without Sleep

~~~java
// CacheAsideRaceTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class CacheAsideRaceTest {
    @Test
    void oldReaderCanRepopulateAfterCommitAndInvalidation()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        CountDownLatch oldSnapshotRead = new CountDownLatch(1);
        CountDownLatch permitCachePut = new CountDownLatch(1);

        CacheAsideReader reader = new CacheAsideReader(db, loaded -> {
            oldSnapshotRead.countDown();
            try {
                if (!permitCachePut.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Test did not release loader");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError(e);
            }
        });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> oldReader =
                    pool.submit(() -> reader.get(982L));

            assertTrue(
                    oldSnapshotRead.await(3, TimeUnit.SECONDS),
                    "Reader must have loaded revision 41 before commit");

            // Step B1/B2: commit new state.
            db.commit(new ProductSnapshot(982L, "INACTIVE", 42L));
            // Step B3: invalidation completes.
            reader.invalidate(982L);

            // Step A3: allow old loader to put pre-commit snapshot.
            permitCachePut.countDown();
            assertEquals(41L,
                    oldReader.get(3, TimeUnit.SECONDS).revision());

            // Confirm the BUG in the intentionally unprotected implementation.
            ProductSnapshot poisoned = reader.peek(982L);
            assertNotNull(poisoned);
            assertEquals(41L, poisoned.revision());
            assertEquals(42L, db.read(982L).revision());
            assertEquals(41L, reader.get(982L).revision());
        } finally {
            permitCachePut.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Crucially, this test **confirms the broken behavior of the flawed fixture**. Passing here means we reproduced the race on that implementation, **not** that the system is fixed. When switching to the safe implementation, flip the oracle: a reader requiring `minimumRevision=42` must not receive 41, and the current cache namespace must not accept the stale copy.

### 6.2. Why Latches Make Tests Stable

- `oldSnapshotRead.countDown()` fires only **after `source.read` returned rev41**.
- The main thread commits rev42 only after `await` signals, so the reader cannot accidentally read rev42 at step A2.
- The main thread invalidates **before** releasing `permitCachePut`.
- `permitCachePut.countDown()` unblocks the loader to perform PUT rev41.
- `Future.get(timeout)` confirms the thread finished; `finally` always releases the latch and shuts down the executor so tests never hang.

There is no guessing how the OS scheduler will interleave threads. Latches do not make the real DB or cache atomic; they simply give the test a **specific, reproducible schedule**.

### 6.3. Misleading Assertions

~~~java
// Weak: can pass even if stale fill happens right after the assertion.
assertEquals(42L, db.read(982L).revision());

// Weak: right DB state does not prove right cache state.
assertEquals("INACTIVE", db.read(982L).status());

// Must also read back cache/API after all actors finish,
// using the exact namespace/revision policy production readers use.
~~~

In multi-threaded tests, never inspect the cache while the reader is still paused and declare there is no stale fill. **Wait for the old loader to finish before reading back the cache**, or use an oracle checking invariants at every valid point.

### 6.4. Tests Need Deadlines, Not Timing-Based Scheduling

`await(3, SECONDS)` and `Future.get(3, SECONDS)` catch deadlocks or unfired hooks; do not use 3 seconds to ensure "the writer had time to commit". Ordering comes from latches, while timeouts act purely as CI fail-fast guards. On very slow runners you can raise the test deadline, but **never replace latches with sleep**.

## 7. Caffeine: Distinguish Atomic Loaders From Source Consistency

### 7.1. `Cache.get(key, loader)` Has Different Semantics From `getIfPresent + put`

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<Long, ProductSnapshot> caffeine =
        Caffeine.newBuilder().maximumSize(1000).build();

ProductSnapshot loaded =
        caffeine.get(982L, id -> source.read(id));
~~~

`Cache.get(key, mappingFunction)` coordinates computation for a key within **one Caffeine cache instance**; concurrent loads for the same key are typically synchronized per API semantics. This prevents **cache stampedes**, unlike the `getIfPresent + source.read + put` flow in Section 5. **Never assume `invalidate` while `mappingFunction` is running always interleaves between loader and put like a decoupled `ConcurrentHashMap`**: test against the real provider and version, as same-key operations may serialize.

### 7.2. An Atomic Loader Can Still Read Stale Data

If a DB replica lags or a source update happens after the loader read yet before the request must return current state, cache atomicity does not make data fresh. Caffeine knows nothing by default about DB commit revisions or Hibernate transaction boundaries. If the contract demands `minRevision`, you need:

- **Values carrying a trusted source revision/snapshot generation**.
- A **reader gate** checking revision/epoch within scope before serving.
- **Versioned keys** or a fence so stale results never enter the new namespace.
- A **source loader** verifying that primary/replica reads meet `minRevision`, rather than bumping the key version while caching rev41.

### 7.3. Test Against the Real API/Provider

Write two test styles: (1) unit tests in Section 6 testing the late-put schedule of manual cache-aside; (2) integration/concurrency tests on `Caffeine Cache.get(key, fn)` and `invalidate` to observe real ordering and synchronization. If `invalidate` blocks waiting on the mapping function, **the test must observe/await properly** rather than deadlocking by having the main thread call `invalidate` while the loader waits on a latch held by the main thread.

A safer schedule for testing the provider:

~~~text
Thread A: enter mappingFunction, read rev41, signal latch, wait for release.
Thread B: call invalidate (on a separate thread), signal completion.
Test harness: release A on the chosen schedule, then await A and B.
Inspect outcomes and cache readback against the real provider contract.
~~~

If behavior differs from the simple cache-aside fixture, that reveals **provider semantics**, not a reason to warp tests to reproduce another implementation's bug.

## 8. Mitigation 1: Versioned Keys / Dataset Epochs

Instead of all readers contending on `product:982`, include the **authoritative published version** in the cache key:

~~~text
Before commit: product:982:epoch:41
After commit:  product:982:epoch:42

Reader A starts at epoch41:
  reads DB snapshot41; when finishing late, puts only under epoch41.

Writer:
  COMMIT revision42; publishes canonical epoch42.

Reader C starts at epoch42:
  looks up product:982:epoch:42; ignores epoch41 key.
~~~

### 8.1. Why Does This Prevent Late-PUT Pollution?

~~~mermaid
sequenceDiagram
    participant A as Reader A epoch41
    participant C as Cache
    participant D as Source + epoch
    participant B as Writer
    A->>C: GET product:982:41 => MISS
    A->>D: SELECT => snapshot rev41
    Note over A: Pause before PUT
    B->>D: COMMIT rev42 + publish epoch42
    Note over A: Resume
    A->>C: PUT product:982:41 = rev41
    Note over C: Old namespace may still hold rev41
    C->>D: Reader C fetches current epoch42
    D-->>C: epoch42
    C->>C: Lookup product:982:42
    Note over C: Rev41 in old namespace is not used
~~~

Tests **do not** need to assert every old key disappears immediately. Old namespaces may linger until TTL/eviction or cleanup; what must be asserted is that **a reader requiring epoch42 cannot use data from epoch41**.

### 8.2. Minimal Java Model

~~~java
// VersionedProductCache.java
package example.caching;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;
import java.util.function.LongSupplier;

public final class VersionedProductCache {
    public record Key(long productId, long epoch) {}

    private final ConcurrentMap<Key, ProductSnapshot> entries =
            new ConcurrentHashMap<>();
    private final Source source;
    private final LongSupplier currentEpoch;
    private final Consumer<ProductSnapshot> afterSourceRead;

    public VersionedProductCache(
            Source source,
            LongSupplier currentEpoch,
            Consumer<ProductSnapshot> afterSourceRead) {
        this.source = source;
        this.currentEpoch = currentEpoch;
        this.afterSourceRead = afterSourceRead;
    }

    public ProductSnapshot get(long id) {
        long epoch = currentEpoch.getAsLong();
        Key key = new Key(id, epoch);
        ProductSnapshot cached = entries.get(key);
        if (cached != null && cached.revision() >= epoch) {
            return cached;
        }

        ProductSnapshot loaded = source.read(id);
        afterSourceRead.accept(loaded);

        // Do not store a snapshot under an epoch it has not reached.
        if (loaded.revision() >= epoch) {
            entries.put(key, loaded);
        }
        return loaded;
    }

    public ProductSnapshot peek(long id, long epoch) {
        return entries.get(new Key(id, epoch));
    }
}
~~~

**Limitations of the example:** `get` still returns `loaded` even if `loaded.revision() < epoch`, only skipping the cache fill; thus this class **does not yet enforce `minRevision` on responses** under replica lag. The example isolates **cache namespace protection**; production readers must add a gate to reject, retry primary, or fail when the loaded revision falls short. A dataset-wide epoch does not automatically equal an entity revision either: compare version orders strictly within the same scope rather than across unrelated domains.

### 8.3. Testing That Old Loaders Do Not Pollute New Namespaces

~~~java
// VersionedProductCacheTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class VersionedProductCacheTest {
    @Test
    void lateLoaderMustNotPopulateCurrentNamespace()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        AtomicLong canonicalEpoch = new AtomicLong(41L);
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        VersionedProductCache cache = new VersionedProductCache(
                db,
                canonicalEpoch::get,
                ignored -> {
                    oldReadDone.countDown();
                    try {
                        if (!release.await(3, TimeUnit.SECONDS)) {
                            throw new AssertionError("Release missing");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new AssertionError(e);
                    }
                });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> delayed =
                    pool.submit(() -> cache.get(982L));
            assertTrue(oldReadDone.await(3, TimeUnit.SECONDS));

            db.commit(new ProductSnapshot(
                    982L, "INACTIVE", 42L));
            canonicalEpoch.set(42L);  // Simulate post-commit publish.

            release.countDown();
            assertEquals(41L,
                    delayed.get(3, TimeUnit.SECONDS).revision());

            assertEquals(41L,
                    cache.peek(982L, 41L).revision());
            assertNull(cache.peek(982L, 42L));
            // Queries at epoch42 will load the new snapshot.
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

The test returns the old snapshot to the request **that began at epoch41**, which may be acceptable under a bounded/eventual contract. However, that old snapshot must never enter current namespace 42. In production, epoch metadata must stay fresh within the freshness SLO; if a pod stays stuck on `canonicalEpoch=41` indefinitely, versioned keys will not cure staleness for that pod.

### 8.4. Two New Races to Test When Using Epochs

1. **Epoch advances before epoch42's loader gets fresh source data:** Primary DB has rev42 while read replica still has rev41; the loader must not store rev41 under key epoch42. When a response requires `minRevision42`, it must not return rev41 either.
2. **Epoch metadata rolls back or gets lost:** Redis failover, out-of-order CDC events, or DB restore can regress epoch 42 back to 41. Enforce monotonic updates plus a source incarnation/generation ID across restores; test that old namespaces are never reused in a new data timeline.

### 8.5. Costs to Monitor

Versioned keys reduce bulk scan/delete pressure on query keys, yet **do not remove old entries immediately**. Concurrent generations consume RAM/Redis keyspace until TTL/eviction; changing epochs too frequently causes miss storms and high source QPS. Also test memory bounds, capacity, refresh jitter, and per-tenant quotas.

## 9. Mitigation 2: Revision Fence / Conditional Cache Fill

When **one current key** is still required, store the minimum revision already known to writers/invalidation. A loader can populate a snapshot only if its revision is **at least** the fence, and **checking the fence + putting** must be atomic within the protection scope.

### 9.1. Single-JVM Local Example With Explicit Synchronization

~~~java
// FencedProductStore.java
package example.caching;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class FencedProductStore {
    private final Map<Long, ProductSnapshot> values = new HashMap<>();
    private final Map<Long, Long> minimumRevision = new HashMap<>();

    // Called by writer after COMMIT with the new revision.
    public synchronized void afterCommit(long id, long revision) {
        minimumRevision.merge(id, revision, Math::max);
        values.remove(id);
    }

    // Called after source.read; rejects stale loaders.
    public synchronized boolean tryFill(ProductSnapshot loaded) {
        long id = loaded.productId();
        long floor = minimumRevision.getOrDefault(id, 0L);
        if (loaded.revision() < floor) {
            return false;
        }
        ProductSnapshot current = values.get(id);
        if (current != null
                && loaded.revision() < current.revision()) {
            return false;
        }
        values.put(id, loaded);
        return true;
    }

    public synchronized Optional<ProductSnapshot> getAtLeast(
            long id, long requiredRevision) {
        ProductSnapshot entry = values.get(id);
        long floor = Math.max(
                requiredRevision,
                minimumRevision.getOrDefault(id, 0L));
        if (entry == null || entry.revision() < floor) {
            return Optional.empty();
        }
        return Optional.of(entry);
    }
}
~~~

`synchronized` keeps `afterCommit` and `tryFill` atomic **within a single object/JVM**. With 12 pods each keeping its own local store, a pod missing an event will not know the new floor; never treat this example as a distributed correctness guarantee. Real systems need Redis Lua/transactions/compare-and-set or canonical revision checks.

### 9.2. Testing That the Fence Blocks Late PUTs

~~~java
// FencedProductStoreTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FencedProductStoreTest {
    @Test
    void committedRevisionFenceRejectsOldLoader()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        FencedProductStore cache = new FencedProductStore();
        CountDownLatch loadedOld = new CountDownLatch(1);
        CountDownLatch resume = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> oldFill = pool.submit(() -> {
                ProductSnapshot old = db.read(982L); // rev41
                loadedOld.countDown();
                if (!resume.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Release missing");
                }
                return cache.tryFill(old);
            });
            assertTrue(loadedOld.await(3, TimeUnit.SECONDS));

            db.commit(new ProductSnapshot(
                    982L, "INACTIVE", 42L));
            cache.afterCommit(982L, 42L);

            resume.countDown();
            assertFalse(oldFill.get(3, TimeUnit.SECONDS));
            assertTrue(cache.getAtLeast(982L, 42L).isEmpty());

            assertTrue(cache.tryFill(db.read(982L)));
            assertEquals(42L,
                    cache.getAtLeast(982L, 42L)
                            .orElseThrow().revision());
        } finally {
            resume.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

This test proves a known floor inside the same object stops old loads. It does not prove writer and cache fence update **atomically at DB commit time** across systems, because DB and Redis lack a shared transaction. If the fence update fails, recovery/invalidation events and freshness fallbacks are separate concerns.

### 9.3. Never Delete the Fence Along With the Cache Entry

~~~text
Wrong:
  Writer COMMIT rev42
  DELETE currentValueKey
  DELETE minRevisionKey       <-- protection lost
  Old loader PUT rev41        <-- accepted again

Right per fence design:
  Writer COMMIT rev42
  Advance minRevision >=42
  Invalidate value in an operation preserving the floor
  Old loader rev41 is rejected
~~~

Fence lifecycles are trickier than cached values. If a fence's TTL expires before **every old loader capable of writing** finishes, the race returns; if fences live forever for unbounded IDs, metadata memory grows endlessly. Define scope/retention contracts, upper bounds on in-flight loads, reconciliation/canonical sources, or use versioned namespaces.

## 10. Redis: Compare-and-Set With Lua for Atomic Revision Checks

In shared Redis, a split client sequence:

~~~text
GET fence -> 42
if candidateRevision >= 42:
    SET value
~~~

**is insufficient** if a writer updates the fence or value between the two commands. Execute **check + write** atomically relative to advancing the fence—for instance via a Lua script on the same Redis key/hash slot.

### 10.1. One Hash Storing Both Floor and Candidate Value

Define a Redis hash `product-state:{tenant42:982}`:

~~~text
field floor         = minimum notified revision
field valueVersion  = revision of the cached payload
field payload       = serialized DTO or bytes
~~~

In Redis Cluster, all keys touched by a Lua script must belong to the same hash slot; this example uses **one key** and assumes no multi-shard transactions. Validate/canonicalize `tenant`/`productId` inputs; never trust raw client input to advance revisions.

### 10.2. Script Accepting a Cache Fill

~~~lua
-- try_cache_fill.lua
-- KEYS[1]: Redis hash for a product/tenant.
-- ARGV[1]: incomingRevision (integer > 0).
-- ARGV[2]: serialized payload (already validated).
local k = KEYS[1]
local incoming = tonumber(ARGV[1])
if incoming == nil or incoming < 0 then
    return redis.error_reply("invalid revision")
end

local floor = tonumber(
        redis.call("HGET", k, "floor") or "-1")
local current = tonumber(
        redis.call("HGET", k, "valueVersion") or "-1")

if incoming < floor or incoming < current then
    return 0  -- STALE_REJECTED
end

redis.call("HSET", k,
        "valueVersion", tostring(incoming),
        "payload", ARGV[2])
return 1      -- ACCEPTED
~~~

### 10.3. Script Applying a Committed Writer Event

~~~lua
-- advance_and_invalidate.lua
-- KEYS[1]: same Redis hash as cache fill.
-- ARGV[1]: revision from the COMMITTED DB transaction.
local k = KEYS[1]
local committed = tonumber(ARGV[1])
if committed == nil or committed < 0 then
    return redis.error_reply("invalid revision")
end

local floor = tonumber(
        redis.call("HGET", k, "floor") or "-1")
if committed <= floor then
    return 0  -- stale / duplicate event: never regress version
end

redis.call("HSET", k, "floor", tostring(committed))
redis.call("HDEL", k, "payload", "valueVersion")
return 1
~~~

Both scripts execute atomically in Redis against the same hash. If `advance_and_invalidate` applies rev42 **before** `try_cache_fill` for rev41, the loader is rejected. If rev41 writes before the event, rev42's event deletes the stale value. With a healthy Redis server and the same key, there is no split `GET fence` then `SET` window.

### 10.4. Integration Test Forcing Exact Ordering

~~~text
Setup:
  Redis hash product-state:{tenant42:982} has no floor/value yet.
  DB product rev41.

Reader A:
  Reads rev41, pauses at barrier before EVAL try_cache_fill.

Writer B:
  DB COMMIT rev42.
  EVAL advance_and_invalidate(key, 42) -> applied.

Reader A:
  Resumes, EVAL try_cache_fill(key, 41, payloadOld) -> 0.

Reader C:
  Cache GET payload => absent.
  Source loads rev42; EVAL try_cache_fill(key, 42, ...) -> 1.
  Cache GET valueVersion => 42.
~~~

Also test the **reverse order**:

~~~text
Reader A EVAL try_cache_fill(rev41) -> accepted.
Writer B COMMIT rev42, advance_and_invalidate(42).
Expected: rev41 valueVersion/payload removed after event.
~~~

### 10.5. Key Limitations of Redis Fences

- **Redis does not share a transaction with the DB.** If a writer commits successfully yet the event/invalidation has not applied, readers can still read rev41 during the eventual consistency window. Strong tests must specify whether assertions run after `eventApplied(42)` or behind a `minRevision` gate.
- **Do not run `DEL hash` after commit**, because `DEL` also wipes `floor`, letting old loaders write back. Cleanup must follow source generation/epoch or wait until no old loader can still write.
- **Script returning 1 does not prove the source snapshot is current**; `incomingRevision` must come from a trusted source and values must never carry forged revisions.
- **Never take client numbers to advance `floor`**: only authoritative change consumers/write services may update revisions. Require auth, Redis ACLs, payload limits, rate limits, and safe serialization.
- **Atomic Redis scripts do not synchronize every Caffeine L1**. An offline pod still holds cached rev41; pair with per-pod gates, epoch reconciliation/hard age, or durable events.
- **Redis failover/persistence** can affect metadata durability; do not treat an acknowledged volatile write as a durable cross-region fence if business rules are stricter.

### 10.6. Two Protection Approaches Have Different Tradeoffs

| Approach | Pros | Costs/risks |
| --- | --- | --- |
| Versioned key/epoch | Old fills land in old namespace; works nicely for query regions | Epoch propagation, old generations, read replica lag |
| Revision fence + CAS | Single current key; rejects old fills directly | Metadata lifetime, atomicity of cache ops, cross-DB gap |
| Source read with `minRevision` | Blocks stale responses per version contract | Source load/primary routing, replica lag, deadlines |
| TTL only | Simple; eventual bound assuming fresh source | Does not block old puts after invalidate; no read-your-writes |
| Invalidate/delete only | Easy in Spring/cache-aside | Old in-flight loaders can repopulate |

Tests should separate **storage safety**, **API freshness**, and **operational budgets** instead of asserting only Redis Lua return codes.

## 11. Spring Cache and Transactions: When to Invalidate?

### 11.1. Common Bug Combining `@Transactional` and `@CacheEvict`

~~~java
// Pattern requiring transaction-ordering verification before use.
@Transactional
@CacheEvict(cacheNames = "productCards", key = "#id")
public void update(long id, String name) {
    repository.updateName(id, name);
}
~~~

The annotation states intent, yet **never assume** eviction occurs **after DB commit** under every advisor ordering or transaction propagation setup. If the cache is evicted while the source transaction is uncommitted, another reader can miss, load old DB state, and refill the cache—even after the writer later commits.

### 11.2. Race Schedule From Premature Eviction

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN; UPDATE rev42 (uncommitted)
    W->>C: EVICT product:982 too early
    R->>C: GET => MISS
    R->>D: SELECT in separate transaction
    D-->>R: Committed rev41
    R->>C: PUT rev41
    W->>D: COMMIT rev42
    Note over C: Stale rev41 entry remains
~~~

Tests must verify **commit position** prior to eviction, not merely `cache.evict` call counts. Even with post-commit eviction properly ordered, you still must handle old loaders that began before commit (Section 3).

### 11.3. `AFTER_COMMIT` Helps Yet Does Not Solve Everything

~~~java
// ProductChanged.java
package example.caching;

public record ProductChanged(
        long productId, long revision) {}
~~~

~~~java
// ProductUpdateService.java
package example.caching;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductUpdateService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductUpdateService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(long id, String newName) {
        long revision = repository.renameAndAdvanceRevision(
                id, newName);
        events.publishEvent(new ProductChanged(id, revision));
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
package example.caching;

import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public final class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        var cache = cacheManager.getCache("productCards");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
~~~

In this example, `ProductRepository` is an application-defined interface; `renameAndAdvanceRevision` must genuinely bump revision inside the source transaction. `@TransactionalEventListener(AFTER_COMMIT)` executes only for events tied to an active Spring transaction; if published without a transaction or on rollback, check actual semantics. In-process events are **not durable** if the app crashes between DB commit and cache evict. Use outbox/CDC/reconciliation for critical mutations or external writers.

### 11.4. In-Flight Old Loaders Still Exist After Commit

~~~text
A: cache MISS, source read rev41, pause before PUT.
B: Spring transaction COMMIT rev42.
B: AFTER_COMMIT event evicts product:982.
A: resume, PUT rev41.
~~~

`AFTER_COMMIT` fixes **evict-before-commit**, not **stale-PUT-after-evict**. Tests need both independent schedules; never assume "we added `AFTER_COMMIT`, problem solved". For query/transaction-sensitive caches, combine with epochs, revision fences, or reader `minRevision` gates.

### 11.5. `TransactionAwareCacheManagerProxy` and Specific APIs

Spring offers transaction-aware cache managers/decorators that can **defer certain put/evict/clear operations until after commit** when configured with active transaction synchronization. Still, this is not a distributed transaction across DB and Redis, does not replace an outbox/durable events, and does not eliminate old loaders. In particular, `putIfAbsent`, `Cache.get(key, Callable)`, and `@Cacheable(sync=true)` follow distinct paths requiring verification on your Spring/provider versions; never assume every cache call is deferred identically.

### 11.6. Why Default `@Transactional` Tests Mislead

JUnit/Spring `@Transactional` on a **test method** usually rolls back when the test ends; code inside the test may never create a committed change visible to reader threads. A test claiming "save evicts cache" inside the same transaction may only be inspecting persistence-context state. To prove real races:

1. Writer uses `TransactionTemplate` or explicit transaction boundaries and **waits for commit completion**.
2. Reader uses an independent transaction/connection; never share an `EntityManager` holding a prior snapshot.
3. When testing external writers, run JDBC/SQL directly, **not** via `repository.save` and entity listeners.
4. Reconcile DB state in a fresh transaction and cache state after all actors finish.

## 12. Testing With PostgreSQL/JDBC and Real Transaction COMMITs

Fake sources coordinate logic, yet cannot simulate transaction isolation, network latency, connection pooling, rollbacks, or read replicas. To verify a Spring system, run integration tests against a production-like DB, e.g., PostgreSQL via Testcontainers.

### 12.1. Minimal Test Schema

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    revision BIGINT NOT NULL
);

INSERT INTO products (id, status, revision)
VALUES (982, 'ACTIVE', 41);
~~~

In production, revision must increment inside the same transaction as the product update, protected against lost updates and ordering ambiguity. Tests should not assume every DB isolation level has identical snapshot behavior; reading via a fresh connection/transaction post-commit serves as the oracle.

### 12.2. JDBC Source Reading Committed Data

~~~java
// JdbcProductSource.java
package example.caching;

import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcProductSource implements Source {
    private final JdbcTemplate jdbc;

    public JdbcProductSource(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public ProductSnapshot read(long id) {
        return jdbc.queryForObject(
                "SELECT id, status, revision FROM products WHERE id=?",
                (rs, row) -> new ProductSnapshot(
                        rs.getLong("id"),
                        rs.getString("status"),
                        rs.getLong("revision")),
                id);
    }
}
~~~

`JdbcTemplate.queryForObject` throws when no row matches; if negative caching is needed, map explicitly to typed `Found`/`Missing` rather than catching all `DataAccessException`s as Missing. Never share a `Connection` or `EntityManager` across test threads; each call borrows from the `DataSource`/transaction context.

### 12.3. Testcontainers Skeleton Combining Latches With COMMIT

~~~java
// JdbcExternalWriterRaceIT.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class JdbcExternalWriterRaceIT {
    @Container
    static PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    @BeforeEach
    void setUp() {
        jdbc.execute("CREATE TABLE IF NOT EXISTS products (" +
                "id BIGINT PRIMARY KEY, status VARCHAR(32) NOT NULL, " +
                "revision BIGINT NOT NULL)");
        jdbc.update("DELETE FROM products");
        jdbc.update(
                "INSERT INTO products(id,status,revision) VALUES(?,?,?)",
                982L, "ACTIVE", 41L);
    }

    @Test
    void externalSqlCommitCanRaceWithCacheAsideFill()
            throws Exception {
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch allowPut = new CountDownLatch(1);

        CacheAsideReader reader = new CacheAsideReader(
                new JdbcProductSource(jdbc),
                snapshot -> {
                    oldReadDone.countDown();
                    try {
                        if (!allowPut.await(5, TimeUnit.SECONDS)) {
                            throw new AssertionError("Release missing");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new AssertionError(e);
                    }
                });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> slowReader =
                    pool.submit(() -> reader.get(982L));
            assertTrue(oldReadDone.await(5, TimeUnit.SECONDS));

            // Independent writer: does NOT trigger ORM entity listeners.
            new TransactionTemplate(transactionManager)
                    .executeWithoutResult(tx -> jdbc.update(
                            "UPDATE products SET status=?, revision=? " +
                            "WHERE id=?",
                            "INACTIVE", 42L, 982L));
            // TransactionTemplate returned -> commit complete.
            reader.invalidate(982L);

            allowPut.countDown();
            assertEquals(41L,
                    slowReader.get(5, TimeUnit.SECONDS).revision());
            assertEquals(42L,
                    new JdbcProductSource(jdbc)
                            .read(982L).revision());
            assertEquals(41L, reader.peek(982L).revision());
        } finally {
            allowPut.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Implementation notes:** Requires Spring Boot Test, Spring JDBC, PostgreSQL driver, JUnit 5, Testcontainers JUnit integration, and a CI Docker runtime. PostgreSQL 16 is illustrative, not a recommendation for a specific production version. With multiple `PlatformTransactionManager`s, inject the one managing this `DataSource`. Never annotate this test method with `@Transactional` (if the framework wraps/rolls back the test, writer and reader will not observe real commits). `CREATE TABLE IF NOT EXISTS` is for illustration only; real suites should use controlled migrations/fixtures so parallel tests never wipe shared tables.

### 12.4. Database Variations to Add

| Variation | Schedule to construct | Assertion |
| --- | --- | --- |
| Transaction rollback | Writer UPDATEs then rolls back | Never emits applied revision 42; cache rev41 may stay valid |
| Read committed | Reader SELECTs rev41 before commit | Late loader never populates current key after invalidate |
| Repeatable read | Reader holds rev41 snapshot transaction long | Never "stamp rev42" onto rev41 snapshot |
| Writer COMMITs, Redis evict fails | Source is new while cache holds old | Repair/reconcile or explicit stale contract |
| Writer crashes after DB commit | Outbox/CDC replay must catch up | Never treat in-process listeners as durable |
| Concurrent writers | Two transactions update same entity | Revision monotonic, no lost updates |
| Replica read | Replica holds rev41 after primary rev42 | `minRevision` gate never returns rev41 |
| External script | SQL writer bypasses ORM/source service | Invalidation coverage must be complete |

Do not treat H2/in-memory DB tests as proof of real WAL/binlog, CDC, locking, network failover, or replica lag behavior. Pick a DB/driver matching production whenever semantics affect correctness.

## 13. Other Race Scenarios: Async Refresh, Negative Caches, and Query Results

### 13.1. Refresh Completes After Writer Updates

~~~text
Initial cache: product rev41.
Refresh R: starts reload, reads rev41.
Writer W: COMMITs rev42, invalidates/advances epoch.
Refresh R: completes async with rev41.
Reader C: accepts only rev42.
~~~

With Caffeine `refreshAfterWrite` or custom `CompletableFuture`/schedulers, **never assume** a future completing after invalidation always corrupts the cache. APIs/providers have distinct synchronization rules; test directly against the real API and inspect cache state. If a custom pipeline calls `cache.put` manually upon `Future` completion, this schedule causes stale fill just like cache-aside. For refresh loaders, check the revision fence/epoch **when the result arrives**, not just at submission time.

### 13.2. An Older Refresh Task Can Overwrite a Newer Refresh

~~~mermaid
sequenceDiagram
    participant A as Refresh A
    participant B as Refresh B
    participant S as Source
    participant C as Cache
    A->>S: Load rev41 (slow)
    B->>S: Load rev42 (fast)
    S-->>B: rev42
    B->>C: PUT rev42
    S-->>A: rev41
    A->>C: PUT rev41
    Note over C: Last completion wins without CAS
~~~

Test by launching two loads, pausing A before put, letting B put rev42, then releasing A. The cache must keep `revision >= 42` (or reject A). **Last write wins** by wall-clock completion order does not mean **newest source revision wins**.

### 13.3. Negative Cache: Missing Filled After CREATE

~~~text
A: GET product 999 -> DB authoritative Missing
A: pause before cache PUT Missing
B: INSERT product 999; COMMIT rev42
B: invalidate negative cache key for 999
A: PUT Missing after invalidation
C: GET product 999 -> cached Missing, wrongly returns 404
~~~

With synchronous Caffeine `Cache.get(key, loader)`, behavior depends on the provider; this fixture reflects manual cache-aside or decoupled async negative fills. In Caffeine, **do not rely on returning null from loaders to negative-cache**; store typed `LookupResult.Found`/`LookupResult.Missing` with appropriate revision/epoch and separate TTL.

~~~java
// LookupResult.java
package example.caching;

public sealed interface LookupResult
        permits LookupResult.Found, LookupResult.Missing {

    record Found(ProductSnapshot value) implements LookupResult {}
    record Missing(
            long productId,
            long observedDatasetRevision
    ) implements LookupResult {}
}
~~~

`Missing` has no entity revision because the entity does not exist yet; use a **dataset/tenant generation** whose semantics cover `CREATE`. If an ID is negative-cached first and then created in DB, tests must prove readers on the new generation do not use old `Missing`. Never disguise DB timeouts, Redis errors, or permission denials as seemingly valid `Missing`.

### 13.4. Query Cache: Newly Qualified Entity Enters Filter

~~~text
Dataset revision41:
  products where ACTIVE, sort=price, page=0 -> [A,B].

Reader R:
  SELECT query result [A,B], pause before cache put.

Writer W:
  product C: INACTIVE -> ACTIVE; COMMIT revision42.
  invalidate query region / advance dataset epoch42.

Reader R:
  puts query [A,B] after invalidation.

New reader:
  requests ACTIVE current epoch42 -> must include C if within page/sort.
~~~

Invalidating only by IDs A/B/C misses old cached queries that did not include C. Test membership, ordering, page boundaries, counts, and join-dependent projections; versioned query keys should embed the **exact dataset/query dependency revision**, not just revisions of rows previously returned.

### 13.5. Sort and Pagination Can Break Even When All Entity Values Are Right

Inserting a new product at the top of `createdAt DESC` shifts positions on page 0 and page 1. Invalidating only page 0 leaves stale page 1 causing duplicates or missing items as users paginate. Test multi-page queries under a shared snapshot generation or version token rather than mixing rev41 and rev42 pages when consistency is required. If UI accepts eventual staleness, document the bounds and cursor/snapshot semantics clearly.

### 13.6. Cache Stampede and Stale Fill Are Distinct Problems

A distributed lock/single-flight ensures one loader per key, reducing DB QPS, yet that single loader can still fetch rev41 before commit and write after invalidation. Conversely, a revision fence blocks stale fills, yet thousands of distinct cold keys still overload the DB. **Correctness tests** and **source-load protection tests** need separate oracles:

~~~text
Correctness:
  no stale result for minRevision42;
  no rev41 overwrite after rev42 fence.

Load protection:
  source concurrent calls <= configured budget;
  hot-key source loads coalesced;
  wide-key misses shed/degraded as specified;
  no unbounded refresh queue.
~~~

### 13.7. Stale-If-Error Must Not Erase the Oracle

If a public catalog permits stale copies within a hard age, tests may allow rev41 accompanied by `asOf` metadata during Redis/DB errors. Yet for `minRevision42` or permission/checkout workflows, stale fallback may be forbidden. Never assert merely "result is non-null"; verify **revision, age, business policy, and degraded flags** in the response.

## 14. Multi-Pod: Redis L2 Is Fresh Yet Caffeine L1 Remains Stale

### 14.1. One JVM's Invalidation Does Not Synchronize the Cluster

~~~mermaid
sequenceDiagram
    participant A as Pod A Caffeine
    participant B as Pod B Caffeine
    participant R as Redis L2
    participant D as DB Primary
    D-->>A: Source rev41
    A->>A: Cache rev41
    D-->>B: Source rev41
    B->>B: Cache rev41
    D->>D: Writer COMMIT rev42
    D-->>R: Event invalidate / epoch42
    R->>R: Delete old / publish revision
    R-->>A: Invalidation received
    A->>A: Evict rev41
    Note over B: Pod B offline, missed Pub/Sub message
    B-->>B: GET returns cached rev41
~~~

Redis L2 can be updated while Pod B's Caffeine L1 stays stale. A test with only one Spring `ApplicationContext` and one local cache manager **is insufficient** for distributed L1/L2 architectures.

### 14.2. Unit-Style Test Simulating Two Cache Instances

~~~java
// TwoPodCacheTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class TwoPodCacheTest {
    @Test
    void evictingPodAAndRedisDoesNotEvictPodB() {
        Cache<Long, ProductSnapshot> podA =
                Caffeine.newBuilder().maximumSize(100).build();
        Cache<Long, ProductSnapshot> podB =
                Caffeine.newBuilder().maximumSize(100).build();

        ProductSnapshot old =
                new ProductSnapshot(982L, "ACTIVE", 41L);
        podA.put(982L, old);
        podB.put(982L, old);

        // After DB COMMIT42: event reaches Pod A only.
        podA.invalidate(982L);
        // Redis L2 also evicted, yet Pod B's L1 is independent.

        assertNull(podA.getIfPresent(982L));
        assertEquals(41L, podB.getIfPresent(982L).revision());

        // Fix test: once Pod B reconciles/replays,
        // it stops returning rev41 for minRevision42.
        podB.invalidate(982L);
        assertNull(podB.getIfPresent(982L));
    }
}
~~~

This illustrates **storage isolation**; it does not test real Pub/Sub semantics or replay mechanisms. Integration tests should run **two real application instances**, a Redis L2, and an event pipeline, disconnecting Pod B right at `COMMIT` to verify durable replay/reconciliation or budgeted hard TTL.

### 14.3. Define Two Convergence Conditions

1. **Once a reader on Pod B carries `minimumRevision=42`:** it must skip/refuse L1 rev41 immediately, even before receiving the event.
2. **Without `minRevision`:** all pods must converge within the published stale budget (via event replay, periodic canonical revision checks, or hard expiration).

You cannot inspect Redis keys alone and conclude every API response is fresh. Browsers/CDNs also have their own freshness lifecycles; a `Cache-Control: max-age=120` response may keep serving client-side even if backend caches updated in 1 second.

### 14.4. Redis Pub/Sub vs Durable Events

Standard Redis Pub/Sub does not replay messages to offline subscribers. Redis Streams, Kafka/outbox, or durable changelogs support replay/checkpoints, yet still require consumer acks, idempotency, ordering, and resilience. Duplicate or out-of-order events must never drop epoch 42 back to 41. Tests must cover **consumer disconnects, reconnects, expired log retention, resnapshots**, and business-contract fallbacks.

## 15. Race Schedules From Read Replicas, CDC, and External Writers

### 15.1. Epoch 42 Published Yet Loader Reads rev41 From Replica

~~~text
T0  DB primary COMMITs product rev42.
T1  CDC/Redis epoch advances to 42.
T2  DB replica is still at rev41.
T3  Reader MISSes cache key product:982:epoch42.
T4  Loader reads replica rev41.
T5  Bug if it PUTs rev41 under epoch42 or returns rev41 for minRev42.
~~~

This is **not** a simple `cache.put` vs `cache.evict` race; it is **lagging source sync vs metadata epoch**. Fix: the loader verifies the source snapshot revision reaches minimum, waits on replica within deadline, routes to primary, or returns a retryable error. Never stamp `cachedAt=now` and pretend the snapshot is fresh.

### 15.2. Intentional Replica-Lag Fake Test

~~~java
// ReplicaLagContractTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReplicaLagContractTest {
    @Test
    void replicaValueBelowRequiredRevisionMustNotBeAccepted() {
        ProductSnapshot primary =
                new ProductSnapshot(982L, "INACTIVE", 42L);
        ProductSnapshot replica =
                new ProductSnapshot(982L, "ACTIVE", 41L);

        long requiredRevision = 42L;
        assertTrue(replica.revision() < requiredRevision);

        // A loader with a min-revision gate must reject the replica copy.
        ProductSnapshot chosen = replica.revision() >= requiredRevision
                ? replica
                : primary; // illustrative primary fallback

        assertEquals(42L, chosen.revision());
        assertEquals("INACTIVE", chosen.status());
    }
}
~~~

This test verifies only the **selection rule**; testing real read replicas requires simulating replication/snapshot lag on the real DB topology. Never assert `primary.revision() == 42` to infer `replica` caught up, and never use H2 tests to claim WAL/binlog lag is tested.

### 15.3. CDC Event Applies Later Than Cache Fill

~~~text
DB COMMIT rev42.
CDC connector lags 10 seconds.
Reader reads cached rev41 during this window.
Consumer finally advances epoch42.
Subsequent reader gets rev42.
~~~

Under a 30-second eventual consistency budget, this schedule can be valid. For immediate permission revocation, relying on an unguarded eventual change feed is unsafe. Tests measure **commit-to-visible** against each flow's contract; demanding "every pod has rev42 immediately after COMMIT" on an eventual architecture creates false failures.

### 15.4. Out-of-Order Events

~~~text
Committed events: rev42, rev43.
Delivered order:  rev43 then rev42.

Wrong: cache_epoch = last_event_revision
       => epoch drops from 43 back to 42.

Right: epoch = monotonic_max(epoch, eventRevision)
       + cross-check against canonical source when needed.
~~~

Test duplicates, retries, partitions, and out-of-order deliveries. Multi-writer `updatedAt` timestamps do not always provide reliable ordering; use source-managed scoped revisions/sequences. When a DB restore resets revisions, add a source incarnation/generation ID to avoid reusing namespaces across divergent histories.

### 15.5. Outbox Does Not Cover Out-of-Band Writers Automatically

A service with a transactional outbox and `@TransactionalEventListener` can still be bypassed by a DBA/ETL running `UPDATE products ...` directly. Without writing to the outbox, no invalidation fires. Integration tests should execute a **committed JDBC update outside the ORM**, verifying that CDC/triggers/revision polling or controlled update procedures emit signals. Unit tests calling only `ProductService.update` miss this coverage gap.

### 15.6. Source, Event, and Cache Ordering Does Not Guarantee Exactly-Once

~~~mermaid
flowchart TD
    A["DB COMMIT rev42"] --> B["Outbox/CDC event"]
    B --> C["Event consumer"]
    C --> D{"Apply epoch/fence succeeds?"}
    D -->|Yes| E["ACK/checkpoint"]
    D -->|Error| F["Controlled retry/replay"]
    F --> C
    E --> G["L1 pods/HTTP caches converge"]
~~~

If the consumer crashes **after applying yet before ACK**, rev42 may be redelivered; handlers must be idempotent. If it ACKs before applying succeeds, the event is lost and cache stays stale. Redis eviction succeeding does not mean all L1 pods or HTTP clients have converged. Testing each crash point is far more valuable than watching queue depth alone.

### 15.7. Testing Beyond Cache Values: Permissions and Transactional Prices

Cached `canApprove=true` at rev41 after DB revokes at rev42 causes security breaches; cached rev41 price/inventory hints used for checkout produce wrong transactions. Action API tests must enforce invariants at policy authorities, quotes/reservations, or conditional source writes—asserting cache eviction alone is insufficient. A system may accept stale catalog displays yet must fail closed on sensitive actions if freshness cannot be verified at source.

## 16. Designing Reproducible Test Harnesses Without Flaky Races

### 16.1. Pause at State Transitions, Never Arbitrary Milliseconds

Good tests choose business-meaningful windows:

| Pause point | Actor | Meaning |
| --- | --- | --- |
| After cache miss, before DB SELECT | Reader | Writer can COMMIT before reader fetches snapshot |
| After DB SELECT rev41, before cache PUT | Reader | **Primary race**: old snapshot fills after eviction |
| After DB UPDATE, before COMMIT | Writer | Tests evict-before-commit / isolation |
| After COMMIT, before invalidate | Writer | Measures consistency window and fault handling |
| After invalidation, before CDC ACK | Consumer | Tests retry/idempotency on crash |
| After replica rev41 read, before epoch42 PUT | Loader | Prevents storing old snapshot in new generation |
| After Redis PUT, before Caffeine L1 event | Pod | Tests multi-tier stale window |
| After async refresh DB read, before future completion | Refresh | Tests stale async overwrite of current value |

Avoid adding hooks like `waitForTestSignal` into production logic unless isolated/stripped cleanly. In unit/integration tests, use fake repositories, latch-equipped mock adapters, test-only executors, or injected callbacks like `afterSourceRead` in Section 5.

### 16.2. Trace Interleaving Events Instead of Sleeping

~~~java
// RaceTrace.java
package example.caching;

import java.util.ArrayList;
import java.util.List;

public final class RaceTrace {
    public record Step(String actor, String event) {}

    private final List<Step> steps = new ArrayList<>();

    public synchronized void record(
            String actor, String event) {
        steps.add(new Step(actor, event));
    }

    public synchronized List<Step> snapshot() {
        return List.copyOf(steps);
    }
}
~~~

During tests, record milestones such as `A:SOURCE_REV41`, `B:COMMIT_REV42`, `B:INVALIDATION_APPLIED`, `A:PUT_REV41`. Assertions verify step ordering and final result. In production tracing, omit raw PII or cache keys; use scoped fingerprints/trace IDs.

### 16.3. Bidirectional Barrier Coordination Can Deadlock

Suppose Caffeine `Cache.get(key, loader)` synchronizes per key. If the main test thread calls `invalidate(key)` and blocks waiting for it to return **while the loader holds the key lock awaiting a latch held by the main thread**, the test deadlocks due to a harness schedule incompatible with provider locking, not a production bug.

Solutions:

1. Run `invalidate` on a separate thread if testing whether it blocks; the main test thread can still release the loader.
2. Put timeouts on `Future.get(timeout)`/`await(timeout)` so stuck actors fail conclusively.
3. Do not treat "invalidation does not interleave mid-`mappingFunction`" as a Caffeine bug when the API serializes same-key work; instead test races from DB commit/replica/source lag.
4. Test `getIfPresent + put` separately from `get(key, mappingFunction)`; never force one schedule across every API.

### 16.4. Mandatory Termination and Cleanup

Every latch-based test must release waiters in `finally` even when an assertion fails. Thread pools must shut down; network/DB tests must close connections/containers per test lifecycle. Never let a hung future stall CI indefinitely. JUnit 5 `@Timeout` can guard the suite, though `@Timeout` **never replaces** ordering latches.

### 16.5. Measuring Expiry Without `Thread.sleep`

~~~java
// CaffeineFakeTickerTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineFakeTickerTest {
    @Test
    void expiredEntryRequiresLoadAgain() {
        AtomicLong nanos = new AtomicLong();
        var cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .<Long, String>build();

        cache.put(982L, "rev41");
        assertEquals("rev41", cache.getIfPresent(982L));

        nanos.addAndGet(TimeUnit.SECONDS.toNanos(11));
        assertNull(cache.getIfPresent(982L));
    }
}
~~~

A fake `Ticker` tests local cache TTL/expiration accurately without sleeping. It does not prove **maximum staleness since DB commit**, because a loader may have read a stale replica before put. For Redis TTL, use an integration environment with a dedicated test strategy for network/server time (never use sleep as proof of a transaction race).

### 16.6. Eventual Tests Need Deadlines and Strong Oracles

When evaluating CDC/eventual consistency, use bounded polling (such as Awaitility or equivalent) to wait until the **real reader API returns rev42**, with a timeout matching the test budget. Polling does not enforce commit-before-event ordering; tests must confirm the writer committed first, then observe convergence. On timeout, dump source revision traces, consumer lag, Redis state, and L1 metadata to diagnose root cause.

### 16.7. Unit, Integration, Stress, and Fault-Injection Play Distinct Roles

| Test type | What it proves | What it cannot prove alone |
| --- | --- | --- |
| Deterministic unit with latches | Specific race/ordering logic in cache adapter | DB isolation, Redis network semantics |
| Spring integration | AOP proxy, annotations, transaction listeners, cache managers | Full multi-process failover/CDC brokers |
| Testcontainers DB + Redis | Real commits and cache ops, Lua, timeouts | Every production timing/failure topology |
| Multi-instance end-to-end | L1/L2 invalidation, offline consumers, HTTP caches | Every rare/improbable interleaving |
| Stress/load test | Throughput, p99, source QPS, contention, stampedes | Guaranteed occurrence of a specific interleaving |
| Fault injection/chaos in safe env | Recovery, retries, availability/freshness SLOs | Formal proofs or every data bug |

## 17. Observing Races in Operations and Linking Back to Tests

### 17.1. Signals Your Cache Adapter Should Emit

| Metric/signal | Purpose | Caution |
| --- | --- | --- |
| `cache.fill.attempts` | How many loads attempt puts | Rising from cold cache or stampede? |
| `cache.fill.stale_rejected` | Loaded snapshots rejected for low revision | Indicates slow loader or early event; not automatically a user error |
| `cache.fill.source_revision_gap` | Gap between source and current epoch in scope | Requires trustworthy revision ordering |
| `cache.invalidate.applied` | Events/revisions applied to cache | Does not mean all L1/HTTP tiers are fresh |
| `cache.invalidate.errors` | Cache eviction/epoch advance failures | May require replay/reconciliation |
| `cache.loader.duration` | DB/source load latency p95/p99 | Slow loaders widen race windows |
| `cache.loader.inflight` | Currently executing loads | Load buildup/cache stampede |
| `cache.get.min_revision_rejected` | Cache hits failing caller minimum revision | Possible replica lag/read-your-writes issue |
| `cdc.commit_to_applied_lag` | Source commit to consumer apply time | Does not replace API commit-to-visible |
| `api.stale_violation` | Responses violating freshness contract | Must tie to data scope and policy |

Metric names are suggestions for application instrumentation, **not built-in metrics in Caffeine, Redis, or Spring**. Caffeine `recordStats()` mostly reports hit/miss/load/eviction counts; it does not track committed DB revisions or fence rejections. Add custom counters/timers at the gateway/adapter with bounded tags.

### 17.2. Tracing a Race

~~~text
trace=sampled-124 (no raw key or PII)
ReaderA cache_miss:        epoch=41, t=0
ReaderA source_loaded:     revision=41, t=10ms
WriterB source_committed:  revision=42, t=12ms
WriterB cache_advanced:    floor=42, t=16ms
ReaderA cache_fill:        candidate=41, t=20ms
ReaderA cache_fill_result: STALE_REJECTED
ReaderC response:          revision=42, t=28ms
~~~

Such a trace confirms both event ordering and that the revision fence worked. In production, do not rely blindly on wall-clocks across hosts (clock skew); use logical revisions, span relationships, and in-process monotonic elapsed times. `t=...` values are illustrative, not real measurements.

### 17.3. Distinguishing Hit Ratio From Correctness

~~~text
Case 1:
  Cache hit ratio = 99%
  Source QPS drops sharply
  Product list still serves rev41 past stale budget after COMMIT rev42
  => Effective caching for throughput, wrong freshness.

Case 2:
  Cache hit ratio = 92%
  Old cache fills rejected
  Read-your-writes with minRev42 always met or explicitly errored
  Source QPS within budget, API p99 within SLO
  => Better system overall.
~~~

Never aim for strict `stale_rejected=0`: under normal concurrent readers and writers, **rejecting stale fills** proves the system is defending correctness. Alert instead on **contract-violating stale responses**, **abnormal rejection spikes from slow loaders**, or **source overload from retries/cold caches**.

### 17.4. Separating Tiers and Value Provenance

For any request, know whether the response came from **Caffeine L1**, **Redis L2**, a **read replica**, **primary DB**, or **HTTP/CDN**, along with its revision/epoch metadata, whether cache fill succeeded or was rejected, and whether `minRevision` ran. If a controller returns 200 after an L1 hit, zero Redis `GET` metrics **neither prove nor disprove Redis freshness**. Track tier distribution and external event watermarks.

### 17.5. Protecting Metrics From Key Cardinality Explosion

Never put raw cache keys, `productId`, emails, arbitrary `tenantId`s, SQL strings, event IDs, or session tokens into Prometheus labels. Use bounded labels like `cache_name`, `layer`, `workflow`, `outcome`, `revision_gap_bucket`, `event_type`; use redacted, permissioned sampled traces for per-request investigation. One million unique keys can spawn one million series if mis-instrumented, turning telemetry into an outage.

### 17.6. Impact-Based Alerts

- Workflow commit-to-visible exceeds budget; sampled reads/revision checks confirm staleness.
- Source revisions advance while some L1 pods keep an older epoch past hard age.
- Redis cache-fill stale rejection rate rises alongside loader p99/replica lag.
- Consumer retries/backlogs climb and canonical-to-applied revision gap widens.
- Cold cache/epoch bumps push DB QPS over limits, spiking Hikari pending and API p99.
- Permission revocation or checkout receives cached stale allow/stock: treat as high-severity correctness/security incidents, not merely latency charts.

## 18. Test Matrix by Schedule, Data, and Technology

When QA-ing a caching subsystem, go beyond one "invalidate after save" test. Build a matrix across **data shapes**, **interleaving schedules**, **sources**, **cache tiers**, and **freshness contracts**.

### 18.1. Mandatory Concurrency Schedules

| ID | Orchestrated schedule | Primary assertion |
| --- | --- | --- |
| R01 | A reads rev41, B COMMITs 42+evicts, A puts rev41 late | Old fill never enters current namespace/fence |
| R02 | B invalidates before DB COMMIT, A misses and reads rev41 | Does not retain rev41 after COMMIT per contract |
| R03 | A puts rev41, B COMMITs 42+invalidates | Invalidation drops rev41 or new epoch selected |
| R04 | Slow refresh A rev41, fast refresh B rev42 puts first | A never overwrites rev42 |
| R05 | Caffeine `get(key, loader)` with concurrent invalidate | Follows provider semantics, no deadlock; reader gate holds |
| R06 | 100 callers miss same hot key concurrently | Source loads coalesced/bounded |
| R07 | 100 distinct keys miss concurrently | Source concurrency/rate stays within budget |
| R08 | Replica rev41, primary rev42, epoch42 | Never fills rev41 under epoch42 |
| R09 | Source rev42, Redis events rev43 then rev42 | Epoch never regresses |
| R10 | Redis floor 42, old loader rev41 puts after event | CAS returns rejected |
| R11 | Fence TTL/cleanup expires while old loader still pending | Protection not lost or canonical gate remains |
| R12 | Writer COMMITs yet cache evict fails | Repair/reconcile or budgeted stale policy |
| R13 | CDC consumer crashes after apply before ACK | Idempotent retry, no version inversion |
| R14 | CDC consumer ACKs before apply fails | Test catches gap and requires replay |
| R15 | Pod B offline during Pub/Sub invalidation | Hard age/reconciliation/`minRevision` protects B |
| R16 | Negative `Missing` rev41; CREATE rev42 before put | Never caches `Missing` for current dataset |
| R17 | Row C outside query updated into filter | Cached list/count/order accurate per generation |
| R18 | INSERT shifts page boundaries | Pages from different snapshots never mixed per contract |
| R19 | Writer rollback | Never advances cache epoch for uncommitted writes |
| R20 | External SQL bypasses ORM | CDC/revision/invalidation coverage still holds |

### 18.2. Infrastructure Dimensions

| Axis | Values to consider |
| --- | --- |
| Cache provider | Manual map, Caffeine `Cache`/`LoadingCache`, Redis, Spring Cache |
| Tiers | L1 only, L2 only, L1+L2, HTTP/CDN |
| Freshness | Strict min revision, read-your-writes, bounded eventual, stale-if-error |
| Source | JDBC primary, read replica, ORM persistence context, ETL/external SQL |
| Events | In-process listener, outbox, CDC, Pub/Sub, durable stream |
| Failures | Cache GET/PUT/EVICT timeouts, offline consumer, source timeout/rollback |
| Keys | Entity ID, negative result, query membership, page/count, tenant/permission scope |
| Concurrency | Single JVM, multi-thread, multi-pod, Redis failover, duplicate retries |
| Storage | Versioned namespaces, revision CAS/fences, TTL/eviction, serializer migrations |

You do not need the full Cartesian product of every axis (thousands of combinations). Pick **high-risk interaction pairs**, keep a minimal regression suite, add a test after every real incident, and always test **R01** against the target implementation.

### 18.3. Explicit Acceptance Criteria

~~~text
Given:
  DB product rev41 initially; cache miss.
  Business contract requires minRev42 after caller's write.

When:
  ReaderA loads rev41, waits before cache fill.
  WriterB COMMITs rev42 and invalidation/fence applied.
  ReaderA resumes and attempts fill.

Then:
  Reader with minRev42 MUST NOT receive rev41.
  Old loader MUST NOT populate current rev42 namespace.
  If source unavailable, API fails/degrades per contract,
  never silently falling back to stale success.
  Cache/source load remains within configured bounds.
~~~

For eventual UIs without `minRevision`, serving cached rev41 after COMMIT can be valid **up to the stale deadline**. Add a test with the same schedule plus clock/synthetic probes proving rev41 stops being served once the hard deadline passes. Do not force one strong-consistency oracle across all data classes.

### 18.4. Use Seeds and Schedule Traces in Stress Tests

When fuzzing concurrent requests, log random seeds, actor names, test-only logical event orders, source versions, and revision gates for reproducibility. Stress tests uncover bugs beyond R01; whenever one fails, extract a **minimal deterministic schedule** into the regression suite. Never treat a clean 10-minute stress run as proof that no races exist.

## 19. Practical Scenarios and Root-Cause Analysis

### A. DB Is Right Yet Cache Stays Wrong

A GET cache-miss request fetched rev41; a writer ran UPDATE+COMMIT rev42 and Redis `DEL`; the old GET put rev41 back after `DEL`. Inspecting DB shows rev42, yet the API keeps returning rev41.

**Analysis:** Stale repopulation, not necessarily a broken DB transaction. Add a latch right after source read, schedule B commit/invalidate before A put, and inspect the current key; add a revision fence/epoch or API `minRevision` gate. TTL only bounds lifetime after a fresh fill and cannot eliminate this window fundamentally.

### B. Unit Test Calls `get` Twice and Everything Passes

A developer calls `reader.get(id)` twice and asserts DB repository calls = 1. After deployment, users occasionally see cancelled products as `ACTIVE`.

**Analysis:** The test exercises the hit path without a concurrent writer. Add deterministic reader/writer schedules, explicit COMMITs, and stale readbacks; separate cache-efficiency tests from consistency tests.

### C. Caffeine `Cache.get` Does Not Reproduce the Manual-Map Bug

A test blocks `cache.get(id, loader)`'s mapping function and immediately tries to invalidate; `invalidate` blocks or serializes per provider. The test times out and the team concludes Caffeine "hung".

**Analysis:** The harness likely deadlocked itself because the main thread held a latch while waiting on an operation blocked by the loader. Run `invalidate` on a separate thread, release the loader controllably, and observe actual API semantics; do not impose `getIfPresent + put` schedules onto `get(key, loader)`. Still test source commits and read replica freshness independently.

### D. `AFTER_COMMIT` Listener Added Yet Stale Fills Continue

The team moved `@CacheEvict` into `@TransactionalEventListener(AFTER_COMMIT)`. A loader had read rev41 before commit and put after the listener ran.

**Analysis:** `AFTER_COMMIT` fixes eviction ordering relative to transaction commit, not pre-commit in-flight readers. Test both R01 and R02; add epochs/CAS or `minRevision`, plus an outbox if crash durability after commit is required.

### E. Transaction Test Rolls Back by Default

A Spring test carries `@Transactional` on the class and invokes update; the same-thread `EntityManager` sees rev42, yet the test transaction rolls back at the end. Independent reader threads still see rev41.

**Analysis:** The test never produced a committed writer; it cannot diagnose invalidation. Use `TransactionTemplate`/explicit transaction boundaries, wait for COMMIT, and separate DB connections when testing races.

### F. Redis Lua CAS Is Right Yet Source Reads a Lagging Replica

Redis floor is rev41, writer COMMITs 42 on primary, and CDC lags. A loader reads rev41 from replica and Lua CAS accepts rev41 before event 42 applies.

**Analysis:** CAS only enforces revisions **already known to Redis**. It does not make the source instantaneously consistent. When callers demand `minRevision=42`, API/loader gates must reject rev41 or route to primary; for eventual UIs, measure commit-to-visible after the event.

### G. Redis Fence Deleted During Cleanup

After writer COMMIT 42, the cache state hash has `floor=42`; background cleanup runs `DEL hash`, and an old loader still running puts rev41.

**Analysis:** Deleting the fence while old loaders can still write strips protection. Test fence lifecycle against max in-flight lifetimes and key epochs/source generations instead of testing Lua scripts in isolation. Bound metadata memory while preserving monotonic safety.

### H. `ACTIVE` Query Misses Product C After SQL Update

Cached result is `[A,B]`, and an external SQL writer flips C from `INACTIVE` to `ACTIVE`. The consumer invalidates only keys mapped from IDs in the old cached list.

**Analysis:** C was absent from the old list, so reverse-lookup by returned IDs misses the query. Test membership, counts, and page/sort; use dataset/tenant epochs or dependency graphs covering both query inputs and results.

### I. Two Refreshes Finish Out of Order

Refresh A reads rev41 in 300 ms; refresh B reads rev42 in 20 ms and puts it. A completes after B and overwrites with rev41 if the adapter uses last-completion-wins.

**Analysis:** Force the schedule with two latches and verify the adapter rejects A or retains the highest revision. Never equate completion wall-clock order with "newest".

### J. Negative Cache Returns 404 After CREATE

A cache-miss reader reads `Missing` right before an admin creates the entity; the admin runs CREATE+COMMIT and evicts; the old reader puts `Missing` late, causing subsequent requests to get 404.

**Analysis:** Negative results also need epochs/versions and bounded TTL/scope; dataset mutations via `INSERT` invalidate prior `Missing`. Never cache DB errors or replica lag as `Missing`.

### K. Redis Is Fresh Yet One Pod's Caffeine Is Stale

Writer COMMITs rev42, Redis L2 is invalidated, and Pod A's L1 receives the event. Pod B was offline during Pub/Sub broadcast; requests to B keep hitting L1 rev41 without touching Redis.

**Analysis:** Test at least two cache instances/pods with event disconnect/reconnect. Add `minRevision` gates, durable replay/reconciliation, or appropriate hard stale age. Asserting Redis `DEL` succeeded does not prove cluster-wide API correctness.

### L. CDC Event rev43 Arrives Before rev42

Consumer applies epoch 43, then a retry of event 42 writes `currentEpoch=42`, accidentally reverting to a namespace holding stale cached data.

**Analysis:** Test duplicate/out-of-order events; epoch updates must be **strictly monotonic** within the canonical scope. Use Redis CAS/max guards or event sequencing, plus source incarnation IDs across restores.

### M. CDC Queue Is Empty Yet Cache Is Stale

Consumer ACKs an event before Redis update succeeds; the message is lost, queue depth drops to 0, and cache stays at rev41.

**Analysis:** Queue depth does not prove applied revision. Test crash/ACK ordering, source vs applied watermarks, durable replay, and reconciliation. Receiving an event metric does not mean it applied across every tier.

### N. Invalidation Fires for App Writes Only, Missing Outbox/External Writers

A service emits events after ORM saves, while an ETL updates products directly via SQL without events; cache retains pre-ETL data until TTL.

**Analysis:** Add an external SQL writer to integration tests instead of calling only the service; when full write-path coverage is needed, use DB change feeds/triggers/canonical dataset revisions plus CDC-lag runbooks.

### O. Reader Specifies `minRevision=42` Yet API Returns Stale 200

A client just updated a product and received revision 42; the next GET lands on an older pod and hits rev41 in L1; the controller skips freshness checks on cache hits.

**Analysis:** Test read-your-writes across two pods. Check minimum revision **before returning a hit**, never solely inside `@Cacheable`'s body (which skips on hit). If the source cannot satisfy it, return a valid error/retry rather than falsely claiming `minRevision` was satisfied.

### P. Replica Lag Masked by Fresh `cachedAt`

Replica at rev41 lags 30 seconds while Redis epoch 42 is already published. The loader stamps `cachedAt=now` onto rev41 and treats it as fresh.

**Analysis:** Measure trustworthy source snapshot revision/`asOf`, never cache-fill timestamps as DB freshness. Test replica lag with `minRevision=42` and ensure loaders never place rev41 under epoch 42.

### Q. Enabling `@Cacheable(sync=true)` Breaks Test Assumptions

A team flips `@Cacheable(sync=true)` to curb stampedes while keeping tests and error handlers written for the non-sync path. When the loader throws, caching behavior and exception wrapping behave unexpectedly.

**Analysis:** Test `Cache.get(key, Callable)` against the real provider/version; never assume `unless` or `CacheErrorHandler` behaves identically to non-sync paths. DB revision correctness still needs a dedicated layer.

### R. Redis Times Out After PUT and Client Retries

An old loader attempts to put rev41; Redis executes it yet the client times out before receiving the reply. The client retries after event 42 applies.

**Analysis:** With an atomic CAS fence on put, the rev41 retry is rejected after floor 42. With plain `SET`, the retry writes stale data back. Test ambiguous outcomes, idempotency, and TTL/fence lifetimes; a timeout never proves the command failed to run.

### S. User Views Two Catalog Pages Across Two Revisions

UI loads page 0 at rev41, writer INSERTs a product at the top causing epoch 42, and UI loads page 1 at rev42. Two pages duplicate or skip items.

**Analysis:** This is **multi-request query snapshot consistency**. Test with cursors/dataset generations if the UI needs stable pagination, rather than validating individual page hits alone. Maintain consistent tenant/version tokens across pages, or design the UI to handle shifting results.

### T. Cache Stampede Reduced Yet Source QPS Still Too High

Single-flight coalesces 1,000 requests for one key into one loader/JVM. However, 10,000 distinct keys miss together after an epoch advance, saturating the DB pool.

**Analysis:** Test hot-key and wide-key workloads separately. You need source rate/concurrency budgets, bounded queues, jitter/prewarming—not single-flight or fences alone. Rejecting stale fills can also trigger extra misses, so monitor p99 and DB QPS.

### U. Security Revocation Treated Like an Eventual Catalog Update

Cached `canApprove=true` rev41 remains within its 30-second TTL after an admin COMMITs revocation rev42. The approve action accepts the cached allow because "TTL hasn't expired".

**Analysis:** Authorization has a stricter freshness contract than catalog display. Test action paths: revoked allows must never be honored when policy requires immediate revocation on commit; when the authority is unavailable, fail closed or follow the approved protocol.

### V. Backup Restore Resets Revisions Back to Older Numbers

Data restores from snapshot rev35 while Redis holds epoch 42 from the prior timeline. One code path resets epoch to 35 to function while another keeps 42; cached values from both timelines mix.

**Analysis:** Revisions are monotonic only within a single **source incarnation/lineage**. Test restore/failover with a new generation ID, controlled cache purge/reconciliation, and never reusing old namespaces improperly—never compare rev35 and rev42 as if they belong to the same history.

## 20. Checklist for Building the Load-vs-Update Race Test Suite

### 20.1. Before Writing Tests: Declare Contracts and Actors

- [ ] Identified the authoritative source, entity/query scope, tenant/permissions, and how revisions/epochs are assigned.
- [ ] Explicitly defined Reader A, Writer B, optional Reader C, L1/L2 caches, and DB/replicas.
- [ ] Pinpointed where real COMMIT happens; never treat uncommitted `repository.save()` as a committed event.
- [ ] Stated the freshness contract: `minimumRevision`/read-your-writes, bounded eventual stale window, or authoritative decision.
- [ ] Distinguished **permitted staleness** from **violating staleness**, avoiding applying the strictest rule everywhere blindly.
- [ ] Defined storage, API, and SLO oracles rather than checking only DB state or cache PUT return codes.
- [ ] Verified the cache provider's per-key atomic loader/locking/refresh semantics; never impose manual-map schedules onto every API.

### 20.2. Reproducible Schedules and Test Harness

- [ ] Includes the test: miss → source read rev41 → **pause before PUT** → COMMIT 42 → evict → resume old PUT.
- [ ] Uses latches/barriers/test-only callbacks rather than sleep for ordering.
- [ ] All latches/Futures have safe timeouts, and `finally` always releases waiters and shuts down executors.
- [ ] Waits for loaders to finish before inspecting the current cache namespace; never asserts prematurely while old tasks run.
- [ ] Tests both evict-before-commit and old-put-after-evict as two distinct windows.
- [ ] Tests out-of-order async refresh completions and concurrent loaders on the same and different keys.
- [ ] Tests against real providers (`Caffeine Cache.get`, Spring proxy, Redis Lua), not only fake `ConcurrentHashMap`.
- [ ] Tests TTL with fake clocks/Tickers; never confuses cache age with source revision freshness.
- [ ] Traces milestones: source-loaded, committed, invalidation-applied, cache-put-attempt, response revision.

### 20.3. Testing Anti-Stale-Fill Solutions

- [ ] Versioned keys carry canonical epochs; old loaders fill only old namespaces; current-epoch reads never pick old keys.
- [ ] Loaders for epoch 42 only store snapshots ≥ rev42 per source ordering; replica lag never stores rev41 in the new key.
- [ ] Revision fences/CAS execute **atomically** with cache puts, never as split GET floor then SET.
- [ ] Writers/invalidations advance floors monotonically and retain floors across cleanup/minimum required TTLs.
- [ ] Duplicates, retries, and out-of-order events never lower epochs; backup restores use source generations/lineages.
- [ ] API minimum-revision gates run on both cache hits and source-loaded responses; never return stale 200 when unsatisfied.
- [ ] Redis outages/recoveries and cache PUT timeouts have fallback/reconciliation paths; never retry plain SETs that overwrite newer state.
- [ ] Cross-pod Caffeine L1 and shared Redis L2 share convergence mechanisms; Redis `DEL` alone never clears offline pods' L1.

### 20.4. Database, Spring, and Change Streams

- [ ] JDBC tests use independent transactions/connections, wait for real COMMIT, and verify DB readback in a new transaction.
- [ ] `@Transactional`/`@CacheEvict`/`@TransactionalEventListener(AFTER_COMMIT)` tested per real runtime advisor order.
- [ ] Never rely on `@Transactional` test-method auto-rollback to prove production commits/invalidations.
- [ ] Writer rollbacks emit no events and never advance epochs improperly.
- [ ] Crash after COMMIT before eviction and consumer crashes between apply/ACK tested; outbox/CDC/replay verified when needed.
- [ ] External SQL/ETL bypassing ORM listeners tested; change-detection coverage verified.
- [ ] Read replica lag, JDBC query timeouts, transaction isolation, and snapshot provenance tested.
- [ ] Query membership, sort, count, pagination, and negative `Missing` tested, not just single-ID lookups.

### 20.5. Operations, Source Load, and Security

- [ ] Measures cache misses, load successes/failures, stale fills rejected, `minRevision` rejects, epoch lag, and commit-to-visible.
- [ ] Monitors source QPS/concurrency, Hikari pending, p95/p99, retry amplification, and queue backlogs.
- [ ] Hot-key single-flight and wide-key source admission tested separately; anti-stale logic must not trigger DB miss storms.
- [ ] TTL, eviction, old-epoch retention, and fence metadata have memory/capacity budgets.
- [ ] Metric labels contain only bounded cache region/layer/workflow/outcome; raw IDs/keys/PII stay out of Prometheus.
- [ ] Security actions post-revocation and checkout/stock reservations verify against authority, never trusting stale allows/stock merely for remaining TTL.
- [ ] Fault tests cover lost events, Redis failovers, replays, source timeouts, and cold recovery.
- [ ] Runbooks exist to fix races without `FLUSHALL` overloading sources or violating freshness/business policies.

### 20.6. Investigation Runbook When Production Serves Stale Data After COMMIT

1. **Confirm the source:** which DB primary revision committed, when, for which tenant/query scope; is any read replica lagging?
2. **Identify the serving tier:** browser/CDN, Caffeine L1, Redis L2, or source; what source revision/epoch did the response carry?
3. **Reconstruct the schedule:** did the loader start before or after commit, which revision did source read return, when did invalidation/epoch apply, and when did cache put finish?
4. **Reproduce with latches:** pause between source-read and cache-put, interleave committed update/invalidation, and inspect the old loader.
5. **Verify the fix:** `minRevision` gate, versioned key, or atomic fence operates in the same scope—not merely "adding one more `DEL`".
6. **Verify cluster-wide:** L1 pods, Redis Cluster shards, CDC events, replica lag, and HTTP caches all satisfy the contract.
7. **Assess blast radius:** stale violations, security/checkout decisions, source QPS, API p99, old-generation memory, and retries.
8. **Add to regression suite:** save the R01/R02/R04 schedule and real scenario alongside DB/Redis integration and source load tests.

### 20.7. Four Questions Before Approving a Design

1. **Can an old loader finish after DB COMMIT and invalidation?** If yes, which key does it write to, and is there a revision gate?
2. **What guarantees a fresh source revision?** Primary DB, watermarked read replica, canonical epoch, or merely an eventually delivered event?
3. **If a pod, cache, or event disconnects, what does a request needing current data receive?** Right-revision result, retryable error, or business-approved stale?
4. **Does the test suite enforce the right schedule and check the right invariants?** Does it wait for actors to finish and measure p99/source QPS impact?

**Remember:** In `DATA_CACHING`, **invalidating after a write is not proof of a safe cache**. A loader that read rev41 before `COMMIT rev42` can finish late and write rev41 after `DEL`/eviction reported success. Use **latches to force race schedules**, separate Caffeine/Spring synchronization from cross-DB/Redis consistency, apply **revisions/epochs or atomic fences** per scope, and test **response freshness, cache storage, read replicas, CDC, multi-pod L1, and source costs**. A solid cache must simultaneously cut latency and source load while defending correctness, freshness, capacity, and business invariants when reads and writes collide.
