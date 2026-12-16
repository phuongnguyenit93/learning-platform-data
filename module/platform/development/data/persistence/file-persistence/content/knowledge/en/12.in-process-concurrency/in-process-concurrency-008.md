# Distinguishing Reading a Stable Snapshot vs. Reading Live Changing State

In a Java application where multiple threads access data concurrently, a reader needs to know whether it is reading a **stable snapshot** or observing **live state** that may change during the read. Both reading models are useful, yet they offer different guarantees.

For example, a file-indexing service may update the file list whenever a watcher detects changes. A monitoring screen might want to display the latest file count on each refresh. Meanwhile, a report-export job must use the exact same list and total size from start to finish. If the report reads shared state repeatedly at multiple points, it could fetch the list from the new version and the total size from the old version.

This lesson explains how to choose read semantics, how to safely publish data across threads, and how to preserve a consistent snapshot while in-memory state continues to evolve.

Examples use Java 17 or later for `record`, `Map.copyOf`, and modern APIs. On older JDKs, `record` can be replaced with a final class having a validating constructor and accessors that return only immutable data or defensive copies.

## 1. How Do Snapshots and Live State Differ?

A **snapshot** is a dataset representing state at a single logical point in time. Once a reader captures a snapshot, subsequent writer changes do not alter the contents of the snapshot the reader holds.

**Live state** is shared state observed by a reader at the moment of access. Separate reads may receive different values if a writer updates in between.

| Criterion | Stable snapshot | Live state |
|---|---|---|
| Meaning | One consistent version at a logical point in time | Current value at each individual access |
| While reader processes | Unchanged if snapshot data is immutable | Can change |
| Cross-field consistency | Can guarantee the same version | Depends on synchronization mechanism |
| Cost | May require copying, versioning, or retaining old data | Usually fewer copies |
| Suitable cases | Reports, exports, backups, totals, batch processing | Dashboards, counters, progress, health status |
| Primary risk | Memory usage and version lifecycle management | Mixing multiple states or seeing values change mid-operation |

For instance, a dashboard showing file counts can read `fileCount` on each refresh. However, a report containing filenames, count, and total size must obtain all of them from the same snapshot.

### An Example of Version-Mixed Results

Suppose the initial state has two files:

~~~text
Version 10:
  a.txt = 100 bytes
  b.txt = 200 bytes
  total = 300 bytes
~~~

The writer replaces `b.txt` with a 500-byte version and updates the index:

~~~text
Version 11:
  a.txt = 100 bytes
  b.txt = 500 bytes
  total = 600 bytes
~~~

If a reader fetches the list at version 10, then the writer updates, and then the reader fetches the total size at version 11, the report can contain the old list alongside the new total. Each individual read is valid on its own, yet the combined output does not represent any single state.

## 2. A Snapshot Needs a Consistent Boundary

A snapshot is not simply "reading fast" or "copying data." It requires a defined boundary so the reader knows all values belong to the same version.

Several ways to establish a boundary:

- **Locking:** the reader acquires a read lock, copies related data, and releases the lock; the writer requires a write lock when changing data.
- **Immutable objects:** the writer builds a complete object graph and publishes a new reference; readers retain the received reference.
- **Atomic reference:** swap a root reference atomically so all new readers see the same complete version.
- **Version or generation:** data is tagged with a version; a reader selects one version and uses it throughout the task.

A snapshot can be represented by a single object containing multiple fields. What matters is that the reader obtains that object once and never re-accesses the live-state source to complete the same computation.

~~~mermaid
flowchart TD
    W["Writer creates new state"] --> A["Build complete snapshot"]
    A --> P["Publish new reference"]
    P --> N["New reader takes snapshot N+1"]
    P --> O["Old reader keeps using snapshot N"]
    O --> R["Finish processing on N"]
    N --> S["Process on N+1"]
~~~

An old reader can continue using snapshot N after the writer publishes N+1. That is the right behavior when the reader's task requires snapshot consistency. There is no need to force the reader onto new data mid-flight.

## 3. Why Can Multiple Live-State Reads Be Inconsistent?

In Java, multiple threads can interleave execution. When shared data is read and written without proper synchronization, a program can encounter:

- **Visibility:** a reading thread does not necessarily see a value just written by a writer thread immediately.
- **Atomicity:** a multi-step operation can be interleaved.
- **Ordering:** the compiler or CPU can reorder operations within the bounds of the Java Memory Model.
- **Invariant violation:** fields that must hold together are observed at values from two different updates.

For example, a state comprising `recordCount` and `totalBytes`:

~~~java
final class MutableStats {
    long recordCount;
    long totalBytes;
}
~~~

A writer updates both fields:

~~~java
stats.recordCount = 120;
stats.totalBytes = 6400;
~~~

If a reader is unsynchronized, it can observe the new `recordCount` paired with the old `totalBytes`. Having each field be a `long` does not turn the pair of fields into an atomic transaction.

Marking each field `volatile` improves per-variable visibility, but does not turn two assignments into a simultaneous update. When business logic requires both fields to come from the same version, publish them as a single unit or guard the invariant with a lock.

### Do Not Use Sleep for Thread Ordering

Putting `Thread.sleep()` between operations is not synchronization. It merely pauses one thread for a duration; it establishes no happens-before contract and does not guarantee another thread has finished. Use locks, latches, barriers, futures, or purpose-built synchronization primitives.

## 4. Creating Immutable Snapshots and Publishing with `AtomicReference`

An effective way to give readers stable snapshots is constructing a complete new object and publishing its reference via **`AtomicReference`**. Readers read the reference once. Because the snapshot object is never mutated after publication, readers can process it without holding locks for the entire task.

File catalog example:

~~~java
import java.util.Map;
import java.util.Objects;

record FileEntry(String relativePath, long size) {
    FileEntry {
        Objects.requireNonNull(relativePath, "relativePath");
        if (size < 0) {
            throw new IllegalArgumentException("size must not be negative");
        }
    }
}

record CatalogSnapshot(long version, Map<String, FileEntry> entries) {
    CatalogSnapshot {
        if (version < 0) {
            throw new IllegalArgumentException("version must not be negative");
        }
        entries = Map.copyOf(entries);
    }
}
~~~

Both records are designed to be immutable: their components are immutable values, and `CatalogSnapshot`'s constructor creates an unmodifiable copy of the input map. `Map.copyOf` makes only a shallow copy; this example is safe because `FileEntry` is also immutable.

A store publishing new snapshots:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class FileCatalog {
    private final AtomicReference<CatalogSnapshot> current =
        new AtomicReference<>(new CatalogSnapshot(0, Map.of()));

    CatalogSnapshot snapshot() {
        return current.get();
    }

    void upsert(FileEntry entry) {
        Objects.requireNonNull(entry, "entry");

        while (true) {
            CatalogSnapshot before = current.get();

            Map<String, FileEntry> updated =
                new HashMap<>(before.entries());
            updated.put(entry.relativePath(), entry);

            CatalogSnapshot after = new CatalogSnapshot(
                Math.addExact(before.version(), 1),
                updated
            );

            if (current.compareAndSet(before, after)) {
                return;
            }
        }
    }
}
~~~

The writer does not mutate the map currently used by readers. It copies the old map, applies the change to the copy, creates a new snapshot, and publishes via `compareAndSet`. If another writer swapped the snapshot first, CAS fails; the loop reads the latest version and rebuilds the result.

### Readers Must Capture the Snapshot Reference Once

~~~java
static long totalBytes(FileCatalog catalog) {
    CatalogSnapshot snapshot = catalog.snapshot();

    return snapshot.entries()
        .values()
        .stream()
        .mapToLong(FileEntry::size)
        .reduce(0L, Math::addExact);
}
~~~

If a reader needs multiple pieces of information, capture the snapshot once and use that local variable throughout the task:

~~~java
CatalogSnapshot snapshot = catalog.snapshot();

long version = snapshot.version();
int fileCount = snapshot.entries().size();
long totalBytes = snapshot.entries().values().stream()
    .mapToLong(FileEntry::size)
    .reduce(0L, Math::addExact);
~~~

Never call `catalog.snapshot()` separately for each field when values must belong to the same version. Each call may return a newer snapshot after a writer publishes.

### CAS and Retriable Computations

A CAS loop can recompute multiple times under writer contention. Therefore, snapshot construction must be a pure computation over the read data:

- Do not send emails, write one-time business logs, or perform I/O inside a retriable computation.
- Do not mutate objects belonging to the old snapshot.
- Publish the result only after complete construction.
- If the update depends on current state, recompute from the new snapshot after CAS fails.

Copying the map in the example has O(n) cost per update. This fits read-heavy, write-light workloads with moderate snapshot sizes. For large data or frequent writes, consider persistent data structures, partitioning, or read/write locks.

## 5. Immutability Must Be Deep Immutability

An object with `final` fields is not necessarily immutable. If a field points to a mutable collection or array, its contents can still change after the snapshot is published.

The following snippet creates only an unmodifiable view through the returned reference, while still exposing mutations from the original map:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, String> source = new HashMap<>();
source.put("a.txt", "ready");

Map<String, String> view =
    java.util.Collections.unmodifiableMap(source);

source.put("b.txt", "pending");

// view also sees b.txt because it still points to source.
~~~

**Collections.unmodifiableMap** creates a view that forbids mutation through that view; it does not copy data and does not prevent anyone holding the original reference from mutating the map.

**Map.copyOf** and **List.copyOf** create unmodifiable collections from the caller's perspective, yet remain shallow copies. If contained elements are mutable, the snapshot can still change indirectly.

For byte arrays or mutable objects, copy both on input and on output:

~~~java
import java.util.Arrays;

final class ImmutablePayload {
    private final byte[] bytes;

    ImmutablePayload(byte[] bytes) {
        this.bytes = Arrays.copyOf(bytes, bytes.length);
    }

    byte[] bytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

If the getter returned the internal array directly, the caller could mutate the snapshot. For complex object graphs, use immutable data types at every layer or make deep defensive copies per schema.

Rules to remember:

- Use `final` for references after initialization.
- Never retain aliases to mutable collections that callers can still modify.
- Copy collections at data boundaries.
- Collection elements should be immutable value objects.
- For arrays, buffers, or mutable DTOs, guard both constructors and accessors.
- Never return direct references to internal maps or lists that writers can mutate.

## 6. Safe Publication: Making Complete Snapshots Visible to Readers

Creating a new immutable object is not enough if the reference is passed between threads without proper synchronization relationships. The Java Memory Model defines mechanisms that make a writer's writes visible to readers.

Common mechanisms include:

- Writing and reading the same `volatile` variable.
- Publishing via `AtomicReference` or other atomic classes.
- Writing and reading under the same `synchronized` monitor.
- Unlocking a `Lock` and then locking the same object on another thread.
- Passing objects through concurrent structures like `BlockingQueue`.
- Safe initialization via static initializers.

### Using `volatile` for Snapshot References

If there is only one writer or writers are serialized elsewhere, a `volatile` reference can suffice to publish an immutable snapshot:

~~~java
import java.util.Map;

final class SnapshotHolder {
    private volatile CatalogSnapshot current =
        new CatalogSnapshot(0, Map.of());

    CatalogSnapshot snapshot() {
        return current;
    }

    void publish(CatalogSnapshot completeSnapshot) {
        current = completeSnapshot;
    }
}
~~~

The writer constructs the object and assigns the `volatile` reference. Readers read the `volatile` reference and use the published object. A `volatile` write happens-before a corresponding `volatile` read observing that value; initialization writes before publication are published alongside the reference.

However, `volatile` does not make read-modify-write atomic. If two writers do:

~~~java
CatalogSnapshot old = holder.snapshot();
CatalogSnapshot next = buildNext(old);
holder.publish(next);
~~~

one writer can overwrite the other's update. When multiple writers update based on old values, use `AtomicReference` with CAS or a lock protecting the whole cycle.

### Why Not Just Mark Each Field `volatile`?

Suppose a snapshot has `version`, `recordCount`, and `totalBytes`. If the three fields are updated individually, a reader can still read the new `version` paired with values from an older update. A single `volatile` reference to a complete object publishes the entire group of values as one logical unit.

Similarly, placing each field in its own `AtomicReference` does not create a shared snapshot. A reader could read the first reference before publication and the second after publication. When multiple fields must agree, group them into an immutable root object and publish that root via a single `AtomicReference`.

## 7. Using `ReadWriteLock` When State Must Be Mutable

Data cannot always be represented as immutable objects. A large structure may require in-place updates, or multiple fields may need to change together. In that case, use a lock to protect all reads and writes on the structure.

**ReentrantReadWriteLock** has two lock types:

- The read lock allows multiple readers to hold the lock concurrently.
- The write lock is exclusive; the writer must wait for other readers and writers to release their locks.
- A thread holding the read lock cannot arbitrarily upgrade to the write lock; upgrade designs must avoid deadlocks.

Example of a mutable catalog that provides snapshots by copying:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

record CatalogView(long version, Map<String, Long> sizes) {
    CatalogView {
        sizes = Map.copyOf(sizes);
    }
}

final class LockedCatalog {
    private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();

    private final Map<String, Long> sizes = new HashMap<>();
    private long version;

    void put(String path, long size) {
        Lock write = rw.writeLock();
        write.lock();
        try {
            sizes.put(path, size);
            version = Math.addExact(version, 1);
        } finally {
            write.unlock();
        }
    }

    CatalogView snapshot() {
        Lock read = rw.readLock();
        read.lock();
        try {
            return new CatalogView(version, sizes);
        } finally {
            read.unlock();
        }
    }
}
~~~

`CatalogView`'s constructor copies the map while the read lock is still held. Once `snapshot()` returns, the reader can process the view outside the lock. Writers may resume updating the map as soon as the copy completes.

If a reader needs to read multiple fields without copying the whole structure, it can hold the read lock across the entire read:

~~~java
long totalSize() {
    Lock read = rw.readLock();
    read.lock();
    try {
        return sizes.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
    } finally {
        read.unlock();
    }
}
~~~

Hold locks only as long as needed to maintain invariants. Avoid network I/O, waiting for user input, sleeping, or invoking uncontrolled callbacks while holding a lock; those operations prolong writer wait times or risk deadlocks.

### When to Copy a Snapshot vs. Hold the Read Lock?

- Copying a snapshot fits when readers process for a long time while writers should continue updating.
- Holding the read lock fits when reads are short and copying is too expensive.
- If many readers read frequently and writers are rare, read/write locks can increase parallelism over `synchronized`.
- If writers update frequently, read/write locks may not outperform a simpler lock; benchmark on real workloads.
- If snapshots are huge, consider immutable persistent data structures or partitioning data into independently versioned regions.

Never expose the internal mutable map outside, even when using `ReadWriteLock`. Callers could retain the reference and access it after the lock is released.

## 8. Concurrent Collections Do Not Automatically Create Global Snapshots

Classes in `java.util.concurrent` let multiple threads safely operate on collections. However, a **thread-safe collection** and a **consistent snapshot of the entire collection** are two different requirements.

### `ConcurrentHashMap`

`ConcurrentHashMap` supports concurrent operations like `get`, `put`, `remove`, and `compute`. However, its iterators and traversals typically have **weakly consistent** semantics: they may reflect some updates occurring after iterator creation, yet do not represent an atomic snapshot of the whole map at a single instant.

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Long> sizes = new ConcurrentHashMap<>();

sizes.put("a.txt", 100L);
sizes.put("b.txt", 200L);

long total = 0;
for (long size : sizes.values()) {
    total = Math.addExact(total, size);
}
~~~

The loop above is safe when multiple threads update the map per `ConcurrentHashMap`'s contract, but it does not guarantee the sum is computed from a single version if writers modify entries during iteration.

If a snapshot is required, copy under a lock obeyed by all writers, or publish an immutable map via `AtomicReference`. Simply calling `new HashMap<>(concurrentMap)` does not establish an atomic snapshot boundary against concurrent updates.

### `CopyOnWriteArrayList`

`CopyOnWriteArrayList` copies its internal array on every mutation. Iterators created from this collection traverse a stable array fixed at iterator creation time:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("listener-A");
listeners.add("listener-B");

var iterator = listeners.iterator();
listeners.add("listener-C");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

The iterator above does not see `listener-C` because it traverses the old array snapshot. This is helpful for read-heavy, write-rare lists such as listener lists. Conversely, every write copies the collection, which is costly in memory and CPU if writes are frequent.

Snapshot iterators only freeze the collection's structure; if elements are mutable objects modified elsewhere, the iterator can still observe changing element contents. For deep snapshots, elements must also be immutable or copied.

### Choosing a Collection by Required Semantics

| Structure | Main guarantee | What you must not assume |
|---|---|---|
| `HashMap` + lock | Safe reads/writes when every access uses the same lock | Unsafe if any access path bypasses the lock |
| `ConcurrentHashMap` | Per-entry operations safe under concurrent access | Traversal is not a global map snapshot |
| `CopyOnWriteArrayList` | Iterators use array snapshot at creation time | Unsuitable for frequent writes; mutable elements can still change |
| Immutable Map/List | Structural contents unchanged after publication | Shallow copies do not make mutable elements immutable |
| `AtomicReference` to immutable state | Replaces whole version in one atomic operation | Separate `get()` calls may observe different versions |

## 9. Optimistic Reads with `StampedLock`

When readers very frequently read a few simple fields and writers rarely update, **`StampedLock`** offers an optimistic read mode. A reader tries obtaining a stamp without holding a read lock; after reading the fields, it calls `validate` to check whether any writer acquired the write lock in the meantime.

~~~java
import java.util.concurrent.locks.StampedLock;

record RangeSnapshot(long minimum, long maximum) {}

final class MutableRange {
    private final StampedLock lock = new StampedLock();

    private long minimum;
    private long maximum;

    void update(long newMinimum, long newMaximum) {
        long stamp = lock.writeLock();
        try {
            minimum = newMinimum;
            maximum = newMaximum;
        } finally {
            lock.unlockWrite(stamp);
        }
    }

    RangeSnapshot snapshot() {
        long stamp = lock.tryOptimisticRead();

        long min = minimum;
        long max = maximum;

        if (!lock.validate(stamp)) {
            stamp = lock.readLock();
            try {
                min = minimum;
                max = maximum;
            } finally {
                lock.unlockRead(stamp);
            }
        }

        return new RangeSnapshot(min, max);
    }
}
~~~

If `validate` returns false, the reader re-reads under a read lock to get a consistent pair of values. The optimistic section should only read simple fields where transient reads cannot cause errors or side effects; never traverse a mutable collection while a writer can mutate it and hope `validate` afterward makes traversal safe.

`StampedLock` has limitations to keep in mind:

- Not reentrant; never invoke a method that acquires the same lock from inside a held lock region.
- Does not support upgrading a read lock to a write lock in the conventional manner.
- Stamps are tokens that must be passed to the matching unlock method.
- Optimistic reads can fail frequently under continuous writes, forcing readers to fall back to read locks.
- Do not use optimistic reads merely because they look faster; measure performance and keep fallback logic accurate.

For many applications, `AtomicReference` to an immutable snapshot or `ReadWriteLock` is easier to read and maintain. `StampedLock` is a specialized choice once bottlenecks are measured and the data fits optimistic reads.

## 10. Snapshots in File-Backed Storage Applications

In file-backed persistent storage services, an in-memory snapshot often holds metadata such as path lists, sizes, checksums, versions, or generation IDs. Distinguish metadata snapshots from snapshots of the on-disk bytes themselves.

For instance, a `CatalogSnapshot` holds a list of paths while a writer overwrites those files in place. A reader holding an old snapshot can still open a path and read new bytes. Metadata then comes from the old version while file contents come from the new version; the snapshot is no longer consistent.

A suitable model uses immutable generation directories:

~~~text
store/
├── generations/
│   ├── gen-0007/
│   │   ├── records.bin
│   │   └── index.json
│   └── gen-0008/
│       ├── records.bin
│       └── index.json
└── control/
    └── current.manifest
~~~

The writer creates a new generation, writes all files, verifies checksums and metadata, and publishes a new reference. Readers obtain a generation ID once and read all files from that exact generation.

~~~java
import java.nio.file.Path;
import java.util.Map;

record FileGeneration(
    long version,
    Path directory,
    Map<String, FileEntry> entries
) {
    FileGeneration {
        entries = Map.copyOf(entries);
    }
}
~~~

An in-JVM holder can publish verified generations:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class GenerationHolder {
    private final AtomicReference<FileGeneration> current;

    GenerationHolder(FileGeneration initial) {
        current = new AtomicReference<>(java.util.Objects.requireNonNull(initial));
    }

    FileGeneration snapshot() {
        return current.get();
    }

    void publish(FileGeneration completeGeneration) {
        current.set(java.util.Objects.requireNonNull(completeGeneration));
    }
}
~~~

The example uses `set` assuming publishers are serialized or there is only one writer. If multiple writers can publish based on current state, use CAS or a lock so a later writer does not overwrite an earlier writer's decision.

Readers retain one generation reference and use that directory for the entire read:

~~~java
FileGeneration generation = holder.snapshot();

Path records = generation.directory().resolve("records.bin");
Path index = generation.directory().resolve("index.json");

// Open and read both files from the same generation.
~~~

Crucial condition: contents inside a generation directory must remain immutable after publication. If a writer modifies `records.bin` in place, the generation reference alone no longer guarantees a snapshot. Create a new generation for each update instead of editing files actively used by readers.

### Managing Old Generation Lifecycles

After the writer publishes a new generation, old readers may still hold references to the previous generation. Do not delete old directories simply because `current` moved to a new generation.

Common management approaches:

- Keep the most recent N generations or retain them for a retention window longer than the maximum read duration.
- Use leases or reader reference counts to track which generations are still in use.
- Clean up a generation only when it is no longer current and zero readers hold leases on it.
- On process crash, leases must expire or have recovery mechanisms so data is not retained forever.

A live Java reference does not stop a cleanup job from deleting files on disk. Memory and the filesystem have separate lifecycles; a retention/lease protocol bridges them.

### In-JVM Locks Do Not Protect Against Other Processes

`synchronized`, `ReentrantLock`, `ReadWriteLock`, `StampedLock`, and `AtomicReference` only coordinate threads within the same process. If another Java application or external tool also writes to the data directory, locks in the current JVM cannot stop it.

When multiple processes access concurrently:

- Use `FileLock` or an inter-process mechanism designed and tested on the target filesystem.
- Keep lock files stable; never delete or replace them while processes use them.
- Or use immutable generations with an inter-process coordinated publication protocol.
- Never treat `AtomicReference` as a file-locking mechanism; it only manages references in one JVM's heap.

## 11. Reading Live State Properly

Live state fits when the reader asks "what is the current value?" and changes between two reads are acceptable—for example, worker status, queued task count, latest heartbeat timestamp, or memory usage.

For a single independent value, an atomic variable works:

~~~java
import java.util.concurrent.atomic.AtomicLong;

final class ProgressCounter {
    private final AtomicLong completed = new AtomicLong();

    void increment() {
        completed.incrementAndGet();
    }

    long currentValue() {
        return completed.get();
    }
}
~~~

`AtomicLong` fits when an exact counter value is needed at `get` time. `LongAdder` can improve throughput when many threads update a counter concurrently, yet `sum()` during concurrent updates is not an atomic snapshot; do not use it for invariants requiring an exact point-in-time value.

Each call to `currentValue` returns the value published at read time. Two consecutive calls may return different values; that is live semantics.

If multiple fields must be consistent together, do not split them across separate `AtomicLong` fields and read them one by one when writers can update between reads. Use a snapshot holding the related fields, or read under a shared lock.

### Read Once or Re-Read?

- For dashboards, re-reading on each refresh is usually right.
- For progress bars, a fresher value can be more useful than an old snapshot.
- For reports, checksums, exports, or business decisions requiring invariants, capture a snapshot once.
- For multi-step workflows, log the snapshot version so outputs can be traced back to the exact source state.

Do not call a value a "snapshot" merely because it sits in a local variable. If that variable points to a mutable object that writers keep modifying, the reader is still looking at changing data.

## 12. Testing Snapshot Semantics with Deterministic Synchronization

Concurrency tests should control step ordering via `CountDownLatch`, `CyclicBarrier`, or `Future`. Never rely on `sleep` hoping the writer runs at the right moment.

The following test has a reader capture a snapshot first, pauses the reader with a latch, publishes a new snapshot, and lets the reader continue. The reader must finish with the old data; new readers must see the new data.

The test uses the `FileEntry` and `CatalogSnapshot` records defined in the `AtomicReference` section above.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class SnapshotConcurrencyTest {
    @Test
    void readerKeepsCapturedSnapshotAfterWriterPublishesNewOne()
            throws Exception {

        CatalogSnapshot oldSnapshot = new CatalogSnapshot(
            10,
            Map.of("a.txt", new FileEntry("a.txt", 100))
        );
        CatalogSnapshot newSnapshot = new CatalogSnapshot(
            11,
            Map.of("a.txt", new FileEntry("a.txt", 500))
        );

        AtomicReference<CatalogSnapshot> current =
            new AtomicReference<>(oldSnapshot);

        CountDownLatch readerCaptured = new CountDownLatch(1);
        CountDownLatch continueReader = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Long> reportTotal = executor.submit(() -> {
                CatalogSnapshot captured = current.get();
                readerCaptured.countDown();

                if (!continueReader.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Reader was not resumed");
                }

                return captured.entries().values().stream()
                    .mapToLong(FileEntry::size)
                    .reduce(0L, Math::addExact);
            });

            assertTrue(readerCaptured.await(5, TimeUnit.SECONDS));

            current.set(newSnapshot);
            continueReader.countDown();

            assertEquals(100L, reportTotal.get(5, TimeUnit.SECONDS));
            assertEquals(500L, current.get().entries()
                .get("a.txt").size());
        } finally {
            continueReader.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

This test verifies that the reader held an immutable snapshot object. It does not test atomic moves, cross-process `FileLock`, or file durability. Each guarantee needs tests tailored to its mechanism layer.

### Additional Scenarios to Test

| Scenario | Expected result |
|---|---|
| Reader holds snapshot N, writer publishes N+1 | Old reader continues seeing N |
| New reader fetches snapshot after publish | New reader sees N+1 |
| Two writers update concurrently via CAS | Zero lost updates; losing writer recomputes |
| Input collection mutated by caller after creating snapshot | Snapshot remains unchanged |
| Elements inside collection are mutable | Test exposes leak or design deep-copies |
| Reader reads multiple fields from live state | Lock or snapshot preserves invariant |
| `ConcurrentHashMap` updated during traversal | Never assume traversal is a global snapshot |
| Cleanup runs while reader uses old generation | Generation is not deleted yet |
| Another process writes data | In-JVM locks alone are insufficient to coordinate |

## 13. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Calling `get()` multiple times in one computation | Can mix versions | Hold a single snapshot reference |
| Publishing an object then continuing to mutate it | Readers see changing content post-publish | Use immutable object graphs |
| Treating `unmodifiableMap` as a copy | Mutations through source map appear | Use `Map.copyOf` or defensive copies |
| Copying collection with mutable elements | Snapshot changes indirectly | Use immutable elements or deep copies |
| Using `volatile` on multiple individual fields | Does not guarantee cross-field invariants | Publish one snapshot object or use a lock |
| Using `volatile` for multi-writer read-modify-write | Lost updates | Use CAS or locking |
| Assuming `ConcurrentHashMap` iterator is a snapshot | Iteration may reflect multiple points in time | Use immutable snapshots or locking |
| Holding read lock during long I/O | Writers blocked too long | Copy data under lock, process outside lock |
| Deleting old generation immediately after publish | Old readers may lose files | Use retention or leases |
| Using in-JVM locks to protect across processes | External processes bypass those locks | Use inter-process mechanisms |
| Using optimistic reads on mutable object graphs | Can observe unsafe transient state | Use read locks or immutable snapshots |

## 14. Choosing a Mechanism by Need

Use these questions to pick an implementation:

1. Does the reader need the latest value on every access or one stable version for the whole task?
2. Which fields must always be consistent with one another?
3. Can the data be represented by immutable objects?
4. What is the read/write ratio, and is copy cost acceptable?
5. Are there multiple competing writers or just a single writer?
6. Might readers process for a long time after capturing a snapshot?
7. Does data reside only on one JVM's heap, or is it also shared via files with other processes?
8. If a snapshot references files, do those files stay immutable for as long as readers use them?
9. How does cleanup know when an old snapshot or generation is no longer used?

| Need | Usually suitable option |
|---|---|
| One independent counter needing latest value | `AtomicLong` or `LongAdder` depending on exactness needs |
| Multiple fields published together, read-heavy write-light | Immutable snapshot + `AtomicReference` |
| Small mutable state, short reads/writes | `synchronized` or `ReentrantLock` |
| Many readers, rare writers, protecting mutable structure | `ReentrantReadWriteLock` |
| Very frequent reads of a few primitive fields, rare writes | Consider `StampedLock` optimistic read after benchmarking |
| Read-heavy, write-rare listener list | `CopyOnWriteArrayList` |
| Concurrent per-entry map updates without global snapshot | `ConcurrentHashMap` |
| Data files held open long-term by readers | Immutable generations and current pointer |

No single mechanism wins in every case. Start from the semantics the reader requires, then choose a mechanism that can prove those semantics.

## 15. Key Principles to Remember

- A snapshot is a consistent version; live state can change between reads.
- Readers needing a snapshot must capture the reference once and reuse it throughout the task.
- Snapshots must be deeply immutable; shallow collection copies do not protect mutable elements.
- Publish across threads via `AtomicReference`, `volatile`, `synchronized`, locks, or concurrent structures.
- `volatile` gives reference visibility but does not make read-modify-write atomic.
- Use CAS when multiple writers update an immutable root; computation may execute multiple times.
- Use `ReadWriteLock` when mutable state must be guarded and cross-field invariants preserved.
- `ConcurrentHashMap` is safe for concurrent operations, yet traversal is not a global snapshot.
- `CopyOnWriteArrayList` suits read-heavy, write-light workloads; iterators hold the array at creation time.
- `StampedLock` optimistic reads require validation and fallback; never use for unsafe mutable traversals.
- Metadata snapshots do not keep file contents stable if writers still edit files in place.
- Use immutable generations and retention/leases for file-backed data.
- In-JVM locks do not coordinate external processes.
- Test using latches, barriers, and futures for deterministic ordering, never `sleep`.

## Self-Check Exercises

1. Which guarantee distinguishes a snapshot from live state?
2. Why might a report mix an old-version file list with a new-version total size?
3. Which consistency boundary does a snapshot need so multiple fields belong to the same version?
4. How does `AtomicReference` help publish snapshots?
5. Why should a reader capture a snapshot once instead of calling it per field?
6. What does CAS failure mean, and why might the update computation have to rerun?
7. Does `Map.copyOf` perform a deep copy of mutable elements?
8. How does `Collections.unmodifiableMap` differ from `Map.copyOf`?
9. What does `volatile` guarantee and fail to guarantee when multiple writers update concurrently?
10. When should `ReentrantReadWriteLock` be chosen over immutable snapshots?
11. Why is `ConcurrentHashMap` traversal not a global snapshot?
12. What workload fits `CopyOnWriteArrayList`?
13. What must `StampedLock` optimistic read do when `validate` fails?
14. Why is an in-heap metadata snapshot insufficient if files are modified in place?
15. Why do in-JVM locks fail to protect data from another Java process?

When designing data reads, decide upfront whether the reader needs the "latest value" or "one consistent version." That decision drives how state is published, how threads coordinate, and how on-disk data lifecycles are managed.
