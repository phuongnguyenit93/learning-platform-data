# Synchronizing In-Memory State After Data Publication

An application backed by file storage typically maintains two representations of state: durable data on disk and an active state view in memory. For instance, the file store persists snapshots, indexes, and manifests on disk, while the service holds a preloaded map in memory for fast request handling. Whenever a change is written successfully, the application must update the in-memory view at the right moment and with the right generation so subsequent requests observe the new data.

If memory is updated before data is published on disk, other requests can observe uncommitted state. If data is published on disk without updating the cache, the application continues serving stale data even though the write reported success. If multiple writers run concurrently, a slow writer can overwrite a newer snapshot with an older one. Correct synchronization requires an explicit publication order, immutable snapshots, versions/generations, and a reconciliation procedure when failures happen mid-step.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, focusing on durable file persistence using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, `fsync`, inter-process locking, integrity checks, crash recovery, backups, and testing to protect data during application failures. Examples target Java 11 or later.

## Objectives

After this lesson, you will be able to:

- Explain why in-memory state must be synchronized after data is committed.
- Distinguish durable commit, generation publication, and memory visibility.
- Design immutable snapshots with explicit generations.
- Use `AtomicReference` or locks to publish new state thread-safely.
- Prevent older writers from overwriting newer snapshots via version checks.
- Handle failures occurring after on-disk commit but before cache update.
- Synchronize secondary caches and listeners after commit without reordering.
- Refresh state across separate processes using versions, polling, or notifications.
- Use `WatchService` as a change signal rather than treating events as the source of truth.
- Initialize, reconcile, and recover in-memory state across restarts.
- Test commit ordering, memory publication, concurrency, and invalidation.

## 1. Two State Representations and One Source of Truth

A file store typically has:

- **Durable state**: data files, indexes, manifests, journals, or pointers on storage.
- **In-memory state**: object graphs, maps, caches, or snapshots used by services to answer requests.

In-memory state is a fast read view. When the file store is the authoritative data source, the cache must reflect a generation already committed on disk.

Example:

~~~text
Disk:
  generations/gen-41/data.bin
  generations/gen-41/index.bin
  generations/gen-41/manifest.json
  CURRENT -> gen-41

Memory:
  PublishedState(generation=41, records=...)
~~~

When writing new data, the application builds generation 42, validates it, and publishes the pointer. After that commit point, the service installs the generation 42 snapshot into memory. Read requests arriving after the update completes must observe generation 42.

Do not maintain two independent sources of truth and attempt to update both simultaneously. Establish the file store as authoritative, with the memory view serving as a projection reconstructible from the published generation.

## 2. Distinguishing Three Moments in Time

An update involves at least three distinct points:

1. **Durable commit**: payloads and required metadata are written per the storage durability contract.
2. **Disk publication**: the pointer/manifest is published so readers identify the new generation.
3. **Memory publication**: the JVM reference is swapped to the new snapshot so reading threads observe it.

Flow:

~~~text
Build candidate
      |
      v
Write temporary generation
      |
      v
Validate + force files
      |
      v
Publish CURRENT / commit marker
      |
      v
Install immutable snapshot in memory
      |
      v
Notify readers, caches and listeners
~~~

At the application level, the new state is complete only after both disk publication and memory publication succeed. If the API returns success before installing the snapshot in memory, the very next request can read a stale cache.

With atomic renames, rename atomicity alone does not guarantee directory entries survive power loss. Files and metadata must be forced according to the deployment filesystem/OS protocol; Java NIO offers no portable directory-force API across all providers. Define the durability contract explicitly and test it on target storage.

## 3. Why Must Memory Be Updated After Commit?

Suppose a service updates the cache first:

~~~text
Memory = generation 8
        |
        | install generation 9
        v
Memory = generation 9
        |
        | disk write fails
        v
Disk = generation 8
~~~

Requests could read generation 9 even though it never committed. Upon process restart, generation 9 vanishes because disk holds only generation 8. This is a phantom commit.

Correct order:

~~~text
Disk = generation 8
        |
        | write + validate + publish
        v
Disk = generation 9
        |
        | install snapshot
        v
Memory = generation 9
~~~

If the disk commit fails, memory retains generation 8. If the disk commit succeeds but the process crashes before memory publication, the next startup reads `CURRENT` and loads generation 9. There is no need to roll disk backward to generation 8 simply because the memory update was interrupted.

## 4. Immutable Snapshots as the Unit of Publication

Do not mutate individual fields of an object actively read by multiple threads. A reader could observe generation 42 while the map still holds generation 41 records, or read a half-mutated structure.

Instead, construct one object representing the entire verified state:

~~~text
PublishedState
  generation
  manifest checksum
  records
  indexes
  metadata
~~~

Build the complete new snapshot and swap a single reference. Readers grab the reference once and use that snapshot throughout the operation. Internal structures must be immutable or never modified after publication.

In Java, `Collections.unmodifiableMap` only blocks mutation through the wrapper; it does not make mutable objects inside it immutable. The examples below use `String` values to illustrate a shallow immutable map. For complex value types, deep-copy or use immutable value objects.

## 5. Publishing Snapshots with AtomicReference

`AtomicReference` provides reference reads and writes with Java Memory Model visibility guarantees. When a writer invokes `set` or `compareAndSet`, threads subsequently reading the reference observe the published object along with all fields initialized before publication.

Java 11 example:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

final class PublishedState {
    private final long generation;
    private final Map<String, String> records;

    PublishedState(long generation, Map<String, String> records) {
        this.generation = generation;
        this.records = Collections.unmodifiableMap(
                new HashMap<>(records));
    }

    long generation() {
        return generation;
    }

    Map<String, String> records() {
        return records;
    }
}

final class InMemoryView {
    private final AtomicReference<PublishedState> current =
            new AtomicReference<>();

    void install(PublishedState next) {
        current.set(next);
    }

    PublishedState readSnapshot() {
        PublishedState snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException("Store has not been initialized");
        }
        return snapshot;
    }
}
~~~

`current.get()` returns a single reference. Readers should retain that reference for the scope of the request:

~~~java
PublishedState snapshot = view.readSnapshot();
String value = snapshot.records().get("customer-17");
long versionUsed = snapshot.generation();
~~~

Do not call `readSnapshot` multiple times within a single computation if you need a consistent view. Calling it again after a writer publishes could return a different generation.

## 6. Never Mutate a Snapshot After Publication

Wrong example:

~~~java
Map<String, String> shared = new HashMap<>();
PublishedState state = new PublishedState(10, shared);
current.set(state);

// Wrong: mutating the original object after publication.
shared.put("status", "changed");
~~~

Even though `PublishedState.records()` is unmodifiable, `shared` remains a mutable object referenced by the writer. Readers can observe contents changing outside any published generation.

The right approach is creating a fresh map per generation, copying entries in the constructor, and retaining no mutable references afterward. For nested structures, every collection and value object must likewise be immutable.

## 7. Version/Generation Checks Prevent Old Snapshots from Overwriting New Ones

Two writers can finish in a different order than they started:

~~~text
Writer A builds generation 12
Writer B builds generation 13

Disk publishes generation 12
Disk publishes generation 13

Memory installs generation 13
Writer A resumes late and installs generation 12  <-- stale overwrite
~~~

This interleaving is unsafe when two writers lack a shared coordinator. With a `FileLock` spanning the full read-modify-write cycle, the proper order is: A acquires the lock, reads generation 20, publishes 21, and releases the lock; only then does B acquire the lock, read generation 21, and publish 22. Checking versions in memory remains valuable to ignore stale late notifications or callbacks.

Do not call `current.set(next)` unconditionally if multiple paths can install snapshots. Compare generations and install only newer versions:

~~~java
void installIfNewer(AtomicReference<PublishedState> current,
                    PublishedState next) {
    while (true) {
        PublishedState seen = current.get();
        if (seen != null && seen.generation() >= next.generation()) {
            return;
        }
        if (current.compareAndSet(seen, next)) {
            return;
        }
    }
}
~~~

This comparison relies on generations increasing monotonically within the same store identity. If restores or migrations can reset generations, include a `storeEpoch`/repository ID in the version. When the epoch changes, perform a full reload under the coordinator; never compare sequences across distinct epochs.

Version checking is an extra safeguard. It does not replace locking during read-modify-write or multi-process commits.

## 8. A Complete Update Sequence

A safe update operation can be broken down into steps:

1. Acquire the JVM lock for the store to serialize in-process threads.
2. Acquire the stable file lock to coordinate with other processes.
3. Read the active generation from disk after locking.
4. Build a new candidate based on that generation.
5. Write the candidate to staging, force, and validate.
6. Publish the manifest/pointer or commit marker.
7. Install the committed snapshot into `AtomicReference`.
8. Release the file lock and JVM lock.
9. Emit events/invalidations to post-commit listeners.
10. Return the result to the caller.

Lock acquisition order must be consistent across all code paths. For instance, always acquire the JVM lock before `FileLock`. If another path acquires `FileLock` first and then waits for the JVM lock, two threads can deadlock.

## 9. Example Coordinator Updating Disk Then Memory

The code below illustrates orchestration. `FileGenerationStore.publishAtomically` must implement staging writes, validation, forcing, and pointer publishing according to the chosen filesystem. `loadCurrent` must read a consistent generation. Published generation files are treated as immutable.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Function;

interface FileGenerationStore {
    PublishedState loadCurrent() throws IOException;
    void publishAtomically(PublishedState candidate) throws IOException;
}

final class PublishedState {
    private final long generation;
    private final Map<String, String> records;

    PublishedState(long generation, Map<String, String> records) {
        this.generation = generation;
        this.records = Collections.unmodifiableMap(
                new HashMap<>(records));
    }

    long generation() {
        return generation;
    }

    Map<String, String> records() {
        return records;
    }
}

final class StoreCoordinator {
    private static final ConcurrentMap<Path, ReentrantLock> JVM_LOCKS =
            new ConcurrentHashMap<>();

    private final FileGenerationStore store;
    private final Path lockPath;
    private final ReentrantLock jvmLock;
    private final AtomicReference<PublishedState> current =
            new AtomicReference<>();
    private final AtomicBoolean ready = new AtomicBoolean(false);

    StoreCoordinator(FileGenerationStore store, Path lockPath) {
        this.store = store;
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.jvmLock = JVM_LOCKS.computeIfAbsent(
                this.lockPath, ignored -> new ReentrantLock(true));
    }

    void initialize() throws IOException {
        jvmLock.lock();
        try {
            PublishedState loaded = store.loadCurrent();
            current.set(loaded);
            ready.set(true);
        } finally {
            jvmLock.unlock();
        }
    }

    PublishedState read() {
        if (!ready.get()) {
            throw new IllegalStateException("Store view is not ready");
        }
        PublishedState snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException("No published snapshot");
        }
        return snapshot;
    }

    PublishedState update(
            Function<PublishedState, Map<String, String>> change)
            throws IOException {
        jvmLock.lock();
        try {
            try (FileChannel lockChannel = FileChannel.open(
                         lockPath, StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock ignored = lockChannel.lock()) {

                // Read authoritative state only after acquiring both locks.
                PublishedState base = store.loadCurrent();
                Map<String, String> changed = change.apply(base);
                long nextGeneration = Math.addExact(
                        base.generation(), 1L);
                PublishedState candidate =
                        new PublishedState(nextGeneration, changed);

                // Returns only after the store's commit/publication protocol.
                store.publishAtomically(candidate);

                // Memory becomes visible only after disk publication.
                installIfNewer(candidate);
                ready.set(true);
                return candidate;
            }
        } catch (IOException | RuntimeException failure) {
            reconcileAfterFailure(failure);
            throw failure;
        } finally {
            jvmLock.unlock();
        }
    }

    private void installIfNewer(PublishedState next) {
        while (true) {
            PublishedState seen = current.get();
            if (seen != null
                    && seen.generation() >= next.generation()) {
                return;
            }
            if (current.compareAndSet(seen, next)) {
                return;
            }
        }
    }

    private void reconcileAfterFailure(Throwable originalFailure) {
        try {
            // Disk is authoritative if commit may have completed.
            PublishedState authoritative = store.loadCurrent();
            installIfNewer(authoritative);
            ready.set(true);
        } catch (IOException reloadFailure) {
            ready.set(false);
            originalFailure.addSuppressed(reloadFailure);
        }
    }
}
~~~

This example assumes a single store identity with monotonically increasing generations, and assumes `FileGenerationStore` ensures `loadCurrent` never returns a mixed-generation set of files. In a real system, add a store epoch if generations can reset.

If `publishAtomically` throws after the pointer was published but before returning, the coordinator invokes `reconcileAfterFailure` to reload authoritative state. If reloading fails as well, `ready=false` prevents requests from continuing to read a potentially stale cache. The application should return an error/503 or transition to recovery mode per policy rather than silently serving old data.

This is an orchestration skeleton, not a substitute for implementing the file commit protocol. In particular, directory entry forcing, checksums, journals, and atomic move semantics must be implemented for the real provider.

`update` returns inside the try-with-resources block, yet Java closes the `FileLock`/channel and executes `finally` to release the JVM lock before the caller receives the result. Dispatch listeners or enqueue notifications after `update` returns; never invoke listeners inside the critical section. This example leaves dispatch to the caller to keep that boundary clean.

## 10. Why Must Updates Re-read Disk After Locking?

Suppose two JVMs update concurrently:

~~~text
Process A                         Process B
---------                         ---------
Without a shared lock:
read generation 20
                                  read generation 20
build generation 21
                                  build generation 21
publish generation 21
                                  publish generation 21
~~~

If each process relies solely on its in-memory cache, both can produce the same generation or overwrite each other's changes. The file lock must span reading current, computing the candidate, and publishing. After acquiring the lock, read the pointer/manifest from disk to observe the latest commit from any other process.

A JVM lock alone protects only threads in that JVM. `FileLock` coordinates processes following the protocol on filesystems that support it. When running across multiple hosts or storage lacking lock guarantees, another distributed coordination mechanism is required.

## 11. Memory Visibility and the Java Memory Model

Assigning a plain field in a writer is typically insufficient to guarantee reader threads safely observe the new object graph. A happens-before edge is needed:

- Reading and writing a `volatile` field.
- `AtomicReference.set`/`get` or `compareAndSet`/`get`.
- Synchronizing on the same monitor.
- Using the same lock with acquire/release semantics.

`AtomicReference` fits well when the entire state can be replaced via a single snapshot reference. When state is scattered across multiple fields, readers can observe a mix of old and new versions.

Never publish an object and continue initializing its fields afterward. Complete construction and validation before placing the reference into `AtomicReference`.

## 12. Reading One Consistent Snapshot Throughout a Request

Readers should capture the reference once:

~~~java
Response handleRequest(String key) {
    PublishedState snapshot = coordinator.read();
    String value = snapshot.records().get(key);
    return new Response(snapshot.generation(), value);
}
~~~

If a request reads the generation from snapshot A and then calls the coordinator again to fetch a record from snapshot B, the response can mix versions. Any request requiring consistency must retain the same snapshot across all related reads.

For long-running operations, an older snapshot may remain alive on the heap after a newer generation publishes. This is normal with immutable objects. Disk cleanup needs reader pins/leases or a retention grace period so files still needed by in-flight requests are not deleted.

## 13. Multi-Key Caches and Global Snapshots

Two common approaches exist:

### Single Snapshot Map

Each commit constructs a new map and swaps one reference. Readers get a consistent view of the entire map. This is easy to reason about, though copying costs grow with large maps.

### Per-Key Cache

Each key carries its own entry and version. This reduces update cost, yet makes multi-key transactional consistency harder. A reader might see key A at generation 8 and key B at generation 9.

When business logic requires a consistent multi-key view, store versions per entry and enforce snapshot/version boundaries, or use an immutable root map pointing to immutable value objects.

Never treat `ConcurrentHashMap` as proof that a multi-key update is atomic. It guarantees per-operation map semantics per its API, not whole-map transactions.

## 14. Synchronizing Listeners and Secondary Caches After Commit

After installing the primary snapshot, the application may need to update:

- Per-key caches.
- In-memory search indexes.
- Metrics or materialized views.
- Session/request caches.
- In-process listeners.
- Dependent components tracking new generations.

Notifications should carry at least `storeId`, `generation`, and change type. Consumers must be idempotent: receiving the same event twice must not apply the change twice; receiving an older generation after a newer one must be ignored or trigger a reload.

Never invoke listeners before both disk commit and memory publication finish. If a listener fails, never roll back an already published commit. Log the failure, retry, or mark the secondary cache for rebuild.

If notifications must be delivered reliably across crashes, write an outbox/event record within the same commit protocol as the data generation. A dispatcher reads the outbox and emits events; consumers record the last processed generation. Plain in-memory listeners lose events if the process crashes.

## 15. Distinguishing Primary Caches from Rebuildable Caches

Not every cache has equal criticality:

| Component | Role | When sync fails |
|---|---|---|
| Primary in-memory view | Serves read APIs from active generation | Mark not-ready or reload from disk. |
| Derived index/cache | Accelerates lookups; rebuildable from primary data | Mark stale and rebuild for target generation. |
| Metrics | Observability | May drop minor updates; must never corrupt commits. |
| Listener side effects | Notify other components | Retry/idempotent handling or outbox. |
| Request-local cache | Scoped to one request | Discarded at request end; hold one snapshot per request. |

If a derived cache fails to update, never pretend it is fresh. Tag it with `builtFromGeneration` and serve from it only when its generation matches the requested generation. On mismatch, rebuild, fall back to the primary view, or return an error per the consistency contract.

## 16. Cross-Process Invalidation: Other JVMs Do Not Update Automatically

When Process A publishes generation 51, the `AtomicReference` in Process B does not automatically know. Each JVM has its own heap:

~~~text
Process A memory: generation 51
          |
          | disk CURRENT = 51
          |
Process B memory: generation 50  <-- stale until reload/invalidation
~~~

`FileLock` only coordinates the critical section while a process holds the lock. It does not broadcast updates or refresh other processes' caches.

Options:

- Periodically poll the pointer/manifest.
- Watch the pointer directory with `WatchService`.
- Send notifications over IPC/message broker.
- Verify generation on every read when strict consistency is required.
- Combine fast notifications with periodic polling/reconciliation.

Choose based on acceptable staleness. Without reliable invalidation, caches require a TTL or read-through version check to bound staleness.

## 17. Using WatchService as a Signal, Not a Source of Truth

`WatchService` may emit `ENTRY_CREATE`, `ENTRY_MODIFY`, or `ENTRY_DELETE` on a registered directory. When a pointer is replaced via atomic move, exact events vary by OS/provider; events may also coalesce or overflow.

Procedure:

1. Register the parent directory containing the pointer, not merely a file subject to replacement.
2. Receive events and filter for potential pointer/manifest changes.
3. Debounce bursts of closely spaced events.
4. Re-read the pointer and manifest from disk.
5. Verify generation/checksum and load the new snapshot.
6. Install the snapshot if its generation is newer.
7. Call `WatchKey.reset()` and check whether the key remains valid.
8. On `OVERFLOW`, invalid key, or watcher errors, run full reconciliation.

Events are merely hints that something might have changed. Never take event file names or event timestamps as committed data.

## 18. Polling and Periodic Reconciliation

Polling periodically reads the authoritative version. A simple strategy:

- On receiving a notification, reload immediately.
- Even without notifications, read the version pointer periodically.
- If the version differs from cache, load and verify the generation.
- If unchanged, keep the active snapshot.
- If loading fails, transition to not-ready or stale per policy.

Polling adds I/O and bounds worst-case staleness to the poll interval. Add jitter so multiple processes do not poll in lockstep.

For cross-process read-after-write guarantees, the writer can return the committed generation. Readers in another process can pass `atLeastGeneration`; if the local cache lags behind, the reader waits for invalidation/reload or reads authoritative state directly. Never serve a cache older than the generation token the caller already observed.

## 19. Notification Ordering and Stale Events

Notifications may arrive late or out of order:

~~~text
Event generation 61 created
Event generation 62 created

Consumer receives 62
Consumer installs 62
Consumer receives 61 later
~~~

Consumers must compare generations and never install 61 after 62 is already active. If an event lacks sufficient delta information to update safely, discard old events and reload the authoritative snapshot.

When multiple events coalesce, replaying every intermediate event is unnecessary if the goal is refreshing the current cache. Read the latest generation and swap the whole snapshot. If events trigger individual business side effects, use a durable event log/outbox with sequences and consumer offsets.

## 20. Application Startup and Loading the Memory View

Never accept read or write requests before in-memory state is loaded and verified:

~~~text
Process start
    |
    v
Open storage + recovery
    |
    v
Read pointer / manifest
    |
    v
Verify files and generation
    |
    v
Build immutable memory snapshot
    |
    v
AtomicReference.set(snapshot)
    |
    v
ready = true
    |
    v
Accept requests
~~~

If the file store needs journal recovery prior to reading the pointer, complete recovery before loading the cache. Never load half a snapshot and set `ready=true`.

If loading fails due to checksum or manifest errors, mark the application unavailable, quarantine the corrupted generation, and run recovery per policy. Never create an empty cache and serve requests as though it were valid data.

## 21. Reconciling When Memory Publication Fails

Disk commit and memory publication cannot be combined into a single atomic transaction. Failure scenarios include:

| Failure point | Disk | Memory | Handling |
|---|---|---|---|
| Before publishing pointer | Old generation | Old generation | Clean up staging or recovery candidates. |
| After publishing pointer, before memory install | New generation | Old generation | Reload authoritative generation and install. |
| After memory install, before response | New generation | New generation | Caller does not know outcome; retries need idempotency key. |
| Notification listener fails | New generation | New primary view; secondary cache may be stale | Retry/rebuild secondary cache; never roll back disk. |
| Reload/reconciliation also fails | Possibly committed | Unknown/stale | Mark not-ready and require recovery. |

If a request times out after commit, the caller may retry. Persist an operation ID/idempotency key inside the committed data to prevent applying the same business mutation twice. Never assume an exception means no commit occurred.

## 22. Idempotency and Commit Results

An update API should return a versioned result:

~~~text
CommitResult
  operationId
  storeId
  generation
  committedAt
~~~

When a caller retries with the same operation ID:

- If already committed, return the previously recorded result.
- If not committed, execute the operation.
- If state is indeterminate, consult the authoritative journal/manifest before re-executing.

Idempotency keys must be persisted alongside the commit or inside a recoverable journal. Storing operation IDs solely in memory loses tracking across restarts.

## 23. Never Let Listeners Slow Down or Break Commits

Synchronous listeners on the writer thread extend the critical section and hold `FileLock` longer. A slow listener blocks subsequent writers or deadlocks if it calls back into the coordinator.

Pattern:

1. Commit to disk.
2. Install primary memory snapshot.
3. Release file and JVM locks.
4. Enqueue an event carrying the generation.
5. Worker dispatches listeners outside the critical section.
6. Record errors and retry per policy.

In-memory queues do not survive crashes. If notification delivery must be guaranteed, use a durable outbox or consumer polling the event log. Listeners must handle duplicate and stale events.

## 24. Read Consistency Contracts

Define consistency levels explicitly:

| Contract | Meaning | Typical implementation |
|---|---|---|
| Read-after-write in same JVM | After update returns success, subsequent reads observe that generation | Install snapshot before returning. |
| Session read-your-writes | Same caller's next request never reads an older version | Return generation token and enforce `atLeastGeneration`. |
| Cross-process eventual consistency | Other processes may lag briefly | Notifications + polling/TTL. |
| Strong cross-process read | Reads verify authoritative version | Read pointer/version or coordinate lock per protocol. |
| Snapshot consistency | One request uses one generation | Hold immutable snapshot reference per request. |

Never promise strong consistency when relying solely on `WatchService` events. Events can drop or coalesce. Verify the authoritative version whenever the contract requires it.

## 25. Testing In-JVM Memory Publication

Tests should verify:

- Readers never see candidates before disk commit.
- After `update` returns success, new reads see the new generation.
- All fields and collections within a snapshot belong to the same generation.
- Old snapshots are never mutated after publication.
- Slow writers cannot install an older generation.
- Listeners receive events only after commit and primary memory install.

Use `CountDownLatch` or test hooks to pause a writer between disk publish and memory install. Readers executing during that window may see the old snapshot since the update is still in flight; once `update` returns success, subsequent readers must observe the new snapshot.

Separately test `update` throwing before commit versus after commit. In the latter case, the coordinator must reconcile from disk or mark not-ready if reloading fails.

## 26. Testing Multiple Writers and Version Ordering

Run two writers controlled via barriers:

1. A and B read the base generation if the protocol allows.
2. A publishes a new generation.
3. B resumes after A.
4. Verify B re-reads the base after acquiring the lock, or a commit conflict is detected.
5. Deliver an older generation notification after a newer generation.
6. Verify the cache does not regress in version.

With a `FileLock`-based coordinator, both processes must serialize read-modify-write under the same lock path. If the storage provider fails to enforce locks, tests must catch this and redesign coordination.

## 27. Testing WatchService and Polling

Test the watcher on the target filesystem:

- Replace pointer via atomic move.
- Write a new manifest.
- Generate rapid bursts of events.
- Trigger event overflow where simulatable.
- Close the watcher or invalidate `WatchKey`.
- Verify full reconciliation still brings the cache to the new generation.

Do not assert identical event counts or exact event ordering across all OSes. Assert the final state after reconciliation and the staleness bound per contract.

## 28. Testing Restarts and Recovery

Scenarios:

1. Crash before disk commit: restart loads old generation.
2. Crash after disk commit, before memory install: restart loads new generation.
3. Crash after memory install, before response: retrying the operation ID does not duplicate the update.
4. Listener unexecuted on crash: outbox dispatcher redelivers after restart.
5. Secondary cache lost or stale: rebuilt from primary snapshot.
6. Pointer references generation with bad checksum: recovery does not mark ready.
7. Process B misses a `WatchService` event: polling detects the new generation.

Use child JVMs and fault injection at commit checkpoints to distinguish real process crashes from ordinary exceptions.

## 29. Metrics and Operations

Monitor:

- Active generation on disk versus in memory.
- Latency from disk commit to memory publication.
- Count of memory reloads/reconciliations.
- Count of cache stale/not-ready transitions.
- `WatchService` overflows or invalid keys.
- Poll intervals and detected version mismatches.
- Events dropped due to stale generations.
- Listener failures, retries, and outbox backlog.
- Snapshot load and checksum verification times.
- Requests blocked because the store is not ready.

A useful metric is `disk_generation - memory_generation` when generations share a store identity and monotonic order. A sustained non-zero difference signals the memory view is lagging behind. Never compare sequences across different store epochs.

## 30. Common Mistakes

### Updating Cache Before Disk Commit

Requests observe uncommitted data. Publish to memory only after the disk protocol succeeds.

### Writing Disk Then Responding Before Updating Memory

Subsequent requests in the same JVM may read a stale cache. Install the snapshot before reporting update success.

### Using Mutable Objects as Snapshots

Readers may observe mutations untied to any generation. Copy data and never mutate after publication.

### Calling AtomicReference.set Unconditionally from Multiple Writers

A slow writer can overwrite a newer snapshot with an older one. Compare generations and serialize commits.

### Assuming FileLock Updates Other Processes' Caches

`FileLock` only coordinates locks; notifications, polling, or version checks are still needed.

### Trusting WatchService Events as Source of Truth

Events can drop or coalesce. Re-read pointers/manifests and reconcile.

### Invoking Listeners Before Commit or While Holding Locks

Listeners can observe uncommitted state, stall writers, or deadlock. Dispatch post-commit and outside critical sections.

### Marking Ready Even When Reload Fails

The application can serve an indeterminate stale cache. Transition to not-ready and recover.

### Retrying Updates Without an Idempotency Key

Callers unaware a commit occurred can trigger duplicate updates. Persist operation IDs durably.

## 31. Implementation Workflow

1. Establish the file store as the source of truth and define the consistency contract.
2. Assign generations/epochs to every published state.
3. Build immutable snapshots and a single root reference for the memory view.
4. Load, verify, and install the snapshot at startup before accepting requests.
5. Serialize writers with a JVM lock and appropriate inter-process coordination.
6. Read the authoritative generation after acquiring locks.
7. Write, force, verify, and publish the disk generation.
8. Install the new snapshot via `AtomicReference`/version check.
9. Return update success only after memory publication completes.
10. Emit notifications/listeners post-commit and outside critical sections.
11. Synchronize other processes via `WatchService` hints, polling, or IPC.
12. Reconcile upon failures, restarts, or version mismatches.
13. Test fault points, stale events, writer ordering, and restores.
14. Monitor generation lag, reconciliations, and listener backlogs.

## Practice Exercise

Design a repository storing a current pointer, generation manifests, and a record map. Write an immutable `PublishedState` containing a generation and record map. Use `AtomicReference` so readers capture one snapshot for the entire request. Write a coordinator that updates memory only after `publishAtomically` confirms the new generation has been published on disk.

Write a test that pauses a writer after disk publication but before memory installation. Verify that readers running while the update is still in progress may observe the old snapshot, whereas after `update` returns success every new read must see the new generation. Create two writers with inverted completion order and prove an older generation cannot overwrite a newer generation.

Finally, launch two JVMs opening the same repository. Process A commits a new generation; Process B receives a notification or detects it via polling, reloads the manifest, and installs the new snapshot. Deliberately drop a `WatchService` event to prove periodic reconciliation still restores the right state. Inject a crash after disk commit and before memory install, restart the process, and verify the cache loads from the committed generation. Record the disk generation, memory generation, synchronization delay, and any listener/reload errors.
