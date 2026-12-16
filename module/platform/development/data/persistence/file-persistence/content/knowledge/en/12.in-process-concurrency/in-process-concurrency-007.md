# Coordinating File Replacement with Cache and Readers

A Java application may store data in files while keeping a copy in memory for fast reads. On updates, the application typically must replace the file on disk, refresh the cache, and ensure active reader threads do not receive a mixed state combining old and new versions.

These three operations complete at different times. `Files.move(..., ATOMIC_MOVE)` can change a filename atomically depending on the provider; updating the cache is an in-memory operation; a reader may already hold previously read data or an open handle to the old file. Without a coordination protocol, one thread can read the stale cache while another reads the new file, or the cache can be updated before the file is successfully published.

This lesson focuses on synchronization within a single JVM: using read/write locks, immutable snapshots, file-and-cache publication ordering, handling multiple writers, active readers, and limitations when other processes access the same directory.

## 1. States That Must Stay Consistent

Suppose the application manages `settings.json` and caches the parsed content:

```text
                    ┌────────────────────┐
Reader thread ─────>│ In-memory cache     │
                    │ generation = 12     │
                    └────────────────────┘

                    ┌────────────────────┐
Disk reader ───────>│ settings.json      │
                    │ generation = 12     │
                    └────────────────────┘
```

When updating to generation 13, the application must coordinate at least three states:

- **Current file:** the content that the primary path points to.
- **Current cache:** the in-memory object that readers use to return results.
- **Active readers:** threads that may already hold an old snapshot or be reading from an open handle.

Several inconsistent states can arise:

| File on disk | Cache in JVM | Cause or consequence |
|---|---|---|
| Old | Old | Stable state before update |
| Old | New | Cache updated before move; readers see unpublished data |
| New | Old | Move succeeded but cache not yet updated; two read paths disagree |
| New | New | Stable state after publish |
| Partial | Any | Writing directly to the target file or publishing an incomplete file |

The goal is to define a single clear publication point and require all readers within the process to obey the same protocol.

## 2. Atomic Move Does Not Synchronize the Cache

`ATOMIC_MOVE` describes the atomicity of the rename operation as supported by the filesystem provider. It does not by itself:

- update object caches on the heap;
- notify threads already holding old snapshots;
- close an `InputStream` or `FileChannel` that a reader already opened;
- prevent one thread from reading the cache while another reads the file;
- coordinate with another Java process.

For example, the writer successfully replaces `settings.json`. Reader A already obtained `currentSettings` from the cache beforehand and may continue using generation 12. Reader B opens the path after the move and reads generation 13. This is not necessarily wrong: Reader A may be allowed to finish on the old snapshot. However, if business requirements mandate that every read started after commit sees generation 13, the application must define and enforce that commit point in the read API.

Atomic move solves part of publication at the filesystem level. Locks and cache-publishing mechanisms solve consistency among threads inside the JVM.

## 3. Choosing a Reader and Cache Model

Before choosing locks, determine how readers fetch data.

| Model | How readers work | Issues to solve |
|---|---|---|
| Cache-only | Readers fetch an immutable snapshot from cache | Writer must publish cache in the right order after file move succeeds |
| Read-from-file | Readers open and read the file each time | Readers must coordinate with move; long-lived open handles may retain old version |
| Cache with file fallback | Readers usually use cache, occasionally re-reading the file | Must prevent fallback from observing a different version than cache |
| Versioned immutable files | Readers read generation, then read an immutable versioned file | Must manage version lifecycles and avoid deleting while readers still use them |

An application should pick one source of truth per read path. If some threads return data from cache while others open the file directly without going through the coordinator, they can observe two different generations.

For small or medium data, cache-only with immutable snapshots is usually simple. For large files, readers can read from the file, using read locks or leases/generations to keep the version stable throughout the read.

## 4. Read/Write Locks Within One JVM

`ReentrantReadWriteLock` provides two kinds of locks:

- The read lock allows multiple readers to hold the lock concurrently.
- The write lock is exclusive, granted only when no other reader or writer holds the lock.

If every read and replacement goes through the same coordinator object, the write lock creates an exclusion region so the writer publishes the file and updates the cache without readers interleaving between the two steps.

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class StoreGate {
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    <T> T read(CheckedSupplier<T> action) throws Exception {
        lock.readLock().lock();
        try {
            return action.get();
        } finally {
            lock.readLock().unlock();
        }
    }

    void write(CheckedRunnable action) throws Exception {
        lock.writeLock().lock();
        try {
            action.run();
        } finally {
            lock.writeLock().unlock();
        }
    }

    @FunctionalInterface
    interface CheckedSupplier<T> {
        T get() throws Exception;
    }

    @FunctionalInterface
    interface CheckedRunnable {
        void run() throws Exception;
    }
}
```

The read lock is appropriate when a reader must read the file or fetch from cache within a protected operation. The write lock is appropriate for the short publish phase. Avoid holding the write lock during serialization, network downloads, or long tasks if they can be prepared before entering the critical section.

Locks work only when all threads use the exact same coordinator instance. Creating a separate `ReentrantReadWriteLock` per request provides zero coordination across requests.

## 5. Preparing the New File Outside the Critical Section

One way to minimize blocking readers is to perform steps that do not modify the target file outside the write lock:

1. Serialize the new data.
2. Create a temporary file in the same directory as the target file.
3. Write all bytes, call `force(true)`, and close the channel.
4. Read back, verify checksums, and test-parse.
5. Only after the temporary file is valid, acquire the write lock to check the version and publish.

During preparation, readers continue using the old cache or current file. Because the temporary file is not yet published, it does not affect readers.

```mermaid
sequenceDiagram
    participant W as Writer
    participant T as Temp file
    participant L as Write lock
    participant D as Target file
    participant C as Cache
    participant R as Reader
    W->>T: Write, force, and validate
    R->>C: Read old snapshot
    W->>L: Acquire write lock
    W->>D: Atomic move temp file
    W->>C: Publish new snapshot
    W->>L: Release write lock
    R->>C: Read new snapshot
```

Once the writer acquires the write lock, it performs the final version check, atomic move, and cache update before releasing the lock. Readers using the read lock will not observe the gap between the move and the cache update.

## 6. Example Coordinator with an Immutable Snapshot Cache

The following example assumes all readers in the JVM fetch data via `readSnapshot()`. The snapshot only holds `String`, which is immutable in Java. The writer prepares the temporary file first, then publishes the file and cache under the write lock.

```java
// Example uses record, requiring Java 16 or later.
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class CachedTextStore {
    record Snapshot(long generation, String text) {}

    private final Path target;
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();
    private Snapshot current;

    CachedTextStore(Path target, Snapshot initial) {
        if (target == null || initial == null) {
            throw new IllegalArgumentException("Target and initial snapshot are required");
        }
        this.target = target.toAbsolutePath().normalize();
        this.current = initial;
    }

    Snapshot readSnapshot() {
        lock.readLock().lock();
        try {
            return current;
        } finally {
            lock.readLock().unlock();
        }
    }

    void replace(long expectedGeneration, String newText) throws IOException {
        if (newText == null) {
            throw new IllegalArgumentException("newText is required");
        }

        byte[] bytes = newText.getBytes(StandardCharsets.UTF_8);
        Path parent = target.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent directory");
        }
        Files.createDirectories(parent);

        Path temporary = Files.createTempFile(
            parent, "." + target.getFileName() + ".", ".pending");
        boolean moved = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count == 0) {
                        throw new IOException("Staged write made no progress");
                    }
                }
                channel.force(true);
            }

            // Minimal size check; real applications should parse and
            // verify checksums/schemas per their format.
            if (Files.size(temporary) != bytes.length) {
                throw new IOException("Staged file size mismatch");
            }

            lock.writeLock().lock();
            try {
                if (current.generation() != expectedGeneration) {
                    throw new java.util.ConcurrentModificationException(
                        "Store generation changed");
                }
                long nextGeneration = Math.addExact(expectedGeneration, 1);

                try {
                    Files.move(
                        temporary,
                        target,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING
                    );
                } catch (AtomicMoveNotSupportedException unsupported) {
                    throw new IOException(
                        "Atomic replacement is not supported", unsupported);
                }

                moved = true;
                current = new Snapshot(nextGeneration, newText);
            } finally {
                lock.writeLock().unlock();
            }
        } catch (IOException | RuntimeException failure) {
            if (!moved) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        }
    }
}
```

Key points in the example:

- Serialization and temporary file writing happen before the write lock, so readers are not blocked during I/O.
- `force(true)` is called before publishing to request synchronization of the temporary file's content and metadata.
- `expectedGeneration` prevents a stale writer from overwriting a result already published by another writer.
- The atomic move occurs before `current` is swapped to the new snapshot.
- The cache is updated inside the same write lock, so readers obeying the read lock never see a gap between file and cache state.
- If the move fails, `current` stays unchanged; the temporary file is cleaned up in the error path. Cleanup errors are preserved as suppressed exceptions.

In a real application, the validator must re-read the temporary file with a strict charset, check checksums, version, and business invariants. Also verify the provider supports atomic replacement when the target already exists: with `ATOMIC_MOVE`, behavior for an existing target can be implementation-dependent. If the provider does not meet requirements, never silently fall back to copy-then-delete while claiming atomicity.

The example does not yet sync directory metadata after the move. If power-loss durability requirements include the directory entry, add a tested platform-specific adapter. If directory sync fails after the move, the new file may already be visible within the process while name durability remains unconfirmed; cache and return status must reflect that situation accurately.

## 7. Why Must Cache Update Happen After the Move?

Suppose a writer does the reverse order:

1. Sets the cache to generation 13.
2. Executes the atomic move.
3. The move fails because the provider does not support it or permission is denied.

Readers have already fetched cache generation 13 while the target file on disk is still generation 12. The cache now exposes an unpublished version.

The correct order is:

1. Prepare and validate the temporary file.
2. Enter the write lock.
3. Verify the expected generation.
4. Publish the file via atomic move.
5. Update the cache to the same generation.
6. Release the write lock.

If the move fails before completing, do not update the cache. If an error arises after the move, distinguish "the new file is already visible" from "durability across power loss is confirmed." Do not automatically roll the cache back to the old version when the target path already points to the new version; compare the generation on file and reconcile.

## 8. Readers Holding an Old Snapshot

A reader may have already obtained an old snapshot before the writer published. Two policies are valid depending on business needs:

**Snapshot isolation:** the reader is allowed to finish using the snapshot it captured at the start. New readers after commit receive the new generation. This is easy to implement with immutable data.

**Latest-at-each-read:** every read must see the latest version at the moment of reading. The reader must fetch the snapshot from the coordinator on every operation and must not retain cache references beyond the allowed scope.

Example:

```java
CachedTextStore.Snapshot snapshot = store.readSnapshot();
renderPage(snapshot.text());
```

Here, `snapshot` preserves the generation the request received. If a request must read multiple related files, a single snapshot object is insufficient unless all related data shares the same generation or manifest.

Never mutate a snapshot object after publication. If a snapshot contains `byte[]`, `List`, or `Map`, make defensive copies or use unmodifiable collections and never expose mutable arrays. If readers mutate a shared cached object, locking at reference-fetch time does not protect subsequent operations.

## 9. Readers Holding Open File Handles Before Replacement

Atomic rename updates the name in the directory; it does not force already-open handles to switch to the new content.

- On Unix-like systems, a reader with the file already open typically continues reading the old file object after the name is replaced. Readers opening the name after the rename resolve to the new file.
- On Windows, handle-sharing rules can cause move/replace to fail if a reader holds the file open without permitting deletion or renaming.
- Exact behavior depends on the filesystem, provider, and sharing options when opening the handle.

If readers only need small contents, reading everything into a snapshot and closing the stream before returning avoids long-lived handle dependencies. For streaming large files, use immutable generations or reader leases to retain the version until the reader finishes.

Do not return an open `InputStream` or `FileChannel` out of a locked region and assume the writer can replace the file across all platforms. If streams must be returned, the API contract must specify lifecycle, lease release, and replacement behavior.

## 10. Multiple Writers: Locking and Generation Checks

The write lock ensures two publish steps in the same coordinator do not run simultaneously. However, if writers prepare data from an old snapshot, serializing only the move can still cause lost updates.

Example:

1. Writer A reads generation 12.
2. Writer B also reads generation 12.
3. A produces new content based on 12 and publishes generation 13.
4. B publishes content also based on 12 as generation 13 or 14.
5. A's changes can be overwritten by B.

Use optimistic concurrency:

- Readers return the snapshot alongside its generation.
- Writers compute new data based on that generation.
- Upon entering the write lock, the writer compares the current generation against `expectedGeneration`.
- If they differ, reject the commit and require the caller to re-read and recompute.

If business logic accepts last-writer-wins, the generation check can be omitted, but those semantics must be documented explicitly. Never accidentally fall into last-writer-wins simply because atomic move serializes publication.

## 11. `volatile`, `AtomicReference`, and Locks Have Distinct Roles

The Java Memory Model defines happens-before relationships between writes and reads through synchronization mechanisms:

| Mechanism | Role | What it does not solve by itself |
|---|---|---|
| `volatile` | Ensures visibility of variable writes/reads and memory ordering per volatile rules | Does not turn multiple file + cache operations into a transaction |
| `AtomicReference` | Atomic read/write or compare-and-set of a single reference | Does not lock the filesystem or stop other writers from modifying files |
| `synchronized` | Mutual exclusion and visibility via the same monitor | Does not coordinate with other processes |
| `ReentrantReadWriteLock` | Allows multiple readers and one writer through the same lock | Effective only if all threads use the exact same instance |
| `FileLock` | Cross-process coordination per filesystem/provider capabilities | Does not replace thread locks in all cases; semantics may be advisory |

For an immutable snapshot cache, `AtomicReference<Snapshot>` can suffice for publishing the new in-memory reference:

```java
import java.util.concurrent.atomic.AtomicReference;

record ConfigSnapshot(long generation, String text) {}

final class SnapshotCache {
    private final AtomicReference<ConfigSnapshot> current;

    SnapshotCache(ConfigSnapshot initial) {
        current = new AtomicReference<>(initial);
    }

    ConfigSnapshot read() {
        return current.get();
    }

    void publish(ConfigSnapshot next) {
        current.set(next);
    }
}
```

However, `AtomicReference.set()` does not perform an atomic move. The writer must still ensure the file is published first before calling `publish(next)`. With multiple writers, a lock or CAS/version check covering the commit workflow is needed. If readers also access the file directly, a shared coordinator is required across both read paths.

## 12. Avoiding Deadlocks and Overly Long Critical Sections

When an application uses multiple locks, lock acquisition order must be specified. For example, one code path acquiring the cache lock then the file lock, while another acquires the file lock then the cache lock, can deadlock.

Guidelines:

- Choose a global lock order and follow it across all code paths.
- Do not invoke arbitrary callbacks or plugin code while holding the write lock.
- Do not perform network I/O, wait on user input, or sleep inside a critical section.
- Prepare bytes, serialize, compute checksums, and write the temporary file before acquiring the write lock if possible.
- Keep the locked section short for generation checking, move, and cache publish.
- Use `try/finally` to always release locks; consider interruptible locks when operations need cancellation.
- Record lock-wait and lock-hold metrics to detect contention.

If validation takes a long time, validate the temporary file before acquiring the lock, while still rechecking the generation and any mutable preconditions inside the lock prior to the move.

## 13. Cache Invalidation and Out-of-Process Changes

Java locks only coordinate threads within the same JVM. Another process can replace the file without acquiring any Java lock. The current cache can then become stale even when no internal writer ran.

Options:

- Designate a single process with write permission and enforce it via OS permissions.
- Use `FileLock` on a stable lock file to coordinate cooperating processes under the same protocol.
- Store the generation/version in a manifest and check it before using cache or committing.
- Use `WatchService` to receive change signals and invalidate/reload cache; watcher events can be coalesced, dropped, or delayed and are not a sole source of truth.
- Periodically compare metadata or checksums if external change detection is required.

`FileLock` does not automatically lock a heap object cache. A multi-process application needs both a filesystem locking protocol and a way for each process to refresh its cache after another process commits.

## 14. Versioned Immutable Files Instead of In-Place Content Replacement

For large data or readers holding file handles for a long time, each generation can be stored under its own name:

```text
store/
  objects/
    config-g12.json
    config-g13.json
  current.manifest
```

The writer writes `config-g13.json`, forces and validates it, then replaces `current.manifest` to point to generation 13. Readers read the manifest once and open that generation's file. Because published objects are immutable, old readers can continue reading generation 12 while new readers use generation 13.

Benefits:

- No need to modify contents of files that old readers are actively using.
- Readers can retain a snapshot across multiple reads.
- Can roll back by publishing a manifest pointing to the previous generation if policy allows.
- Cleanup of old generations can coordinate with leases or grace periods.

In return, you must manage manifests, generations, cleanup, and crash recovery. When multiple files form one snapshot, the manifest is the single shared publication point; do not replace files one by one expecting the whole group to switch atomically.

## 15. When Is `FileLock` Needed Beyond In-JVM Locks?

`ReentrantReadWriteLock`, `synchronized`, and `AtomicReference` only coordinate threads inside a single JVM. If two JVMs write to the same file, each JVM has its own coordinator, so both could prepare and publish concurrently.

A lock file with a stable name, such as `settings.lock`, can be used so processes adhere to the same protocol:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withProcessLock(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

This example only illustrates acquiring an exclusive lock on a lock file. Within the same JVM, overlapping `FileLock` regions can throw `OverlappingFileLockException` rather than blocking like a regular thread lock; thus, in-JVM locks are still needed to serialize threads. Furthermore, locks can be advisory and provider-dependent, so all processes must obey the same convention.

Do not lock the data file itself, replace it via rename, and assume the lock automatically transfers to the new file object. Use a separate, stable lock file that is never replaced during the update flow.

## 16. Testing Cache, Reader, and Replacement Coordination

Tests should verify relationships between states rather than merely checking that the new file exists:

| Scenario | Expected result |
|---|---|
| Reader runs while writer writes temp file | Reader still receives valid old snapshot |
| Validator rejects temp file | Target file and cache remain unchanged |
| Atomic move fails | Cache does not publish new generation |
| Move succeeds | New readers after write lock release receive new snapshot |
| Reader fetches snapshot before commit | Reader can complete on old generation under snapshot isolation |
| Two writers with same expected generation | Only one writer commits; the other receives a conflict |
| Reader holds open file handle during replace | Behavior tested on target OS; sharing errors handled properly |
| Thread interrupted or exception thrown | Lock is always released and temp file is handled |
| Another process replaces file | Cache detects/invalidates per inter-process protocol |
| Crash after move before cache publish | On JVM restart, cache reloads from verified file/manifest |

For concurrency tests, use `CountDownLatch`, `CyclicBarrier`, or executors to control reader/writer timing. Avoid `Thread.sleep()` to assume execution order, as tests will be flaky.

A useful test runs multiple continuous readers while a writer swaps generations. Every returned snapshot must have matching generation and checksum/content; no reader may ever observe an object mixing half old content and half new content.

## 17. Checklist Before Replacing Cached Files

- Do all readers in the JVM go through the same coordinator or snapshot source?
- Does the cache hold immutable objects with clear generations?
- Is the temporary file written, forced, and validated before publication?
- Does the writer move the file before updating the cache?
- Are the move and cache publish inside the same critical section?
- Does the writer check `expectedGeneration` to prevent lost updates?
- Are readers permitted to keep an old snapshot until completion?
- Do readers hold open file handles long enough to break replacement on the target platform?
- Do external processes modify the file; if so, what are the locking and invalidation protocols?
- If using `WatchService`, is there reconciliation against the manifest/version?
- If multiple files form a snapshot, is there a manifest/generation as a single publication point?
- After a crash, does the cache reload from a verified version?

## Conclusion

Replacing a file and updating an in-memory cache are two separate operations requiring a clear coordination protocol. Prepare and validate the temporary file first, then acquire the write lock to check the generation, execute the atomic move, and publish the cache snapshot; readers obtain snapshots via the read lock or an equivalent visibility mechanism. Immutable snapshots let old readers finish consistently while new readers receive the new generation. In-JVM locks do not coordinate across processes, and atomic moves do not invalidate caches or close file handles. When multiple processes or long-lived readers are involved, add `FileLock`, generations, leases, or versioned immutable files and test on the actual deployment platform.
