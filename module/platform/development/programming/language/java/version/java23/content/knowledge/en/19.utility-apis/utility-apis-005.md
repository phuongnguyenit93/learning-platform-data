# `WatchService`, Event Queues, and `OVERFLOW`

`WatchService` allows applications to receive notifications when entries in a directory are created, deleted, or modified. This API is useful for file indexers, build tools, directory synchronizers, metadata caches, and applications that need to react when files change.

It is important to treat events as **signals to re-check filesystem state**, not as a complete transaction journal. Providers may coalesce events, cap queues, detect changes with latency, or fail to detect certain changes on specific filesystems. `OVERFLOW` indicates that events may have been lost or discarded; upon receiving it, the application must rescan and reconcile directory state.

## 1. Core Components

`WatchService` belongs to the `java.nio.file` package and has been a stable Java SE API since Java 7. No preview or incubator flags need to be enabled on JDK 27.

| Component | Role |
| --- | --- |
| `WatchService` | Queue of signalled `WatchKey` instances; created via `FileSystem.newWatchService()` |
| `Watchable` / `Path` | Object registered for watching; on standard filesystems, `Path` registers a directory |
| `WatchKey` | Represents a registration and holds pending events to be processed |
| `WatchEvent<?>` | A notification containing `kind`, `count`, and `context` |
| `StandardWatchEventKinds` | Standard event kinds: `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, `OVERFLOW` |

A single `WatchService` can watch multiple directories. Each registration returns a `WatchKey`; the application must maintain the mapping between each key and its directory to interpret relative event `context` values.

## 2. Registering a Directory

Create a watch service from the filesystem and register the directory with the event kinds of interest:

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

Path directory = Path.of("data/incoming");

try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
    WatchKey key = directory.register(
            watcher,
            ENTRY_CREATE,
            ENTRY_DELETE,
            ENTRY_MODIFY);

    // Continue retrieving and processing keys from watcher.
}
```

In real applications, the directory must exist and be a directory supported by the provider. `register` can throw `IOException`, `ClosedWatchServiceException`, `UnsupportedOperationException`, or `IllegalArgumentException` depending on the failure and provider capabilities.

You do not need to add `OVERFLOW` to the event list when registering. According to the JDK 27 API, objects are automatically registered for `OVERFLOW`; this is a special event that can appear even when omitted from the `events` array.

When the same object is already registered with the same watch service, re-registering returns the corresponding key and updates its event set/modifiers as requested. Changing the event set does not discard already pending events. The API does not define standard modifiers across all filesystems; any modifiers, if supported, are provider-dependent.

## 3. Event Kinds and `context`

Three standard events describe changes to direct entries inside a registered directory:

| Event | Meaning | `context()` |
| --- | --- | --- |
| `ENTRY_CREATE` | An entry was created or renamed/moved into the directory | Relative `Path` to the entry |
| `ENTRY_DELETE` | An entry was deleted or renamed/moved out of the directory | Relative `Path` to the entry |
| `ENTRY_MODIFY` | An entry was modified | Relative `Path` to the entry |
| `OVERFLOW` | Events may have been lost or discarded | Implementation-specific, may be `null` |

For the three `ENTRY_*` events, `context()` is a path relative to the registered directory. Resolve it against the corresponding directory path to obtain the entry's path:

```java
Path watchedDirectory = Path.of("data/incoming").toAbsolutePath();
Path relative = (Path) event.context();
Path changedEntry = watchedDirectory.resolve(relative);
```

Do not assume `context()` is an absolute path. For `OVERFLOW`, do not cast context to `Path`; check `event.kind()` first.

Providers may also define custom event kinds. If an application must run across multiple filesystem providers, handle unrecognized kinds safely—such as logging and reconciling the relevant directory—rather than assuming only the three standard kinds exist.

## 4. Event Queues and `WatchKey` Lifecycle

A key has three conceptual states:

- **Ready:** the key can be signalled when new events occur.
- **Signalled:** the key has been placed into the `WatchService` queue. While the key is in this state, subsequent events are added to the key's pending list without re-queuing the key.
- **Invalid:** the registration was cancelled, the watched object is no longer available, or the watch service was closed.

The basic processing loop follows this sequence:

1. Retrieve a key with `take()`, `poll()`, or `poll(timeout, unit)`.
2. Call `key.pollEvents()` to retrieve and clear the key's pending events.
3. Process the retrieved events.
4. Call `key.reset()` to return the key to the ready state or immediately re-queue it if new events are already pending.
5. If `reset()` returns `false`, the key is no longer valid; remove that registration from your management table and handle the directory no longer being watched.

```java
for (;;) {
    WatchKey key = watcher.take();

    for (WatchEvent<?> event : key.pollEvents()) {
        // Process event.
    }

    boolean valid = key.reset();
    if (!valid) {
        // Directory is no longer watched by this key.
    }
}
```

`pollEvents()` does not wait for new events; it returns the currently available list, which may be empty. `take()` waits until a key is available; `poll()` returns `null` if the queue is empty; `poll(timeout, unit)` waits up to the specified time and returns `null` if it times out.

Do not call `reset()` before finishing processing the key's events. If multiple threads retrieve keys from the same watch service, only one thread should process a given key's events at a time; resetting early could allow another thread to start processing the same directory before the first thread finishes.

## 5. Event Coalescing and `WatchEvent.count()`

Filesystems can emit multiple notifications for a single logical change. For instance, a single file save might generate multiple `ENTRY_MODIFY` events; some providers coalesce repeated notifications to reduce queue volume. The API represents repeated occurrences via `WatchEvent.count()`:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    System.out.printf("kind=%s, count=%d, context=%s%n",
            event.kind(), event.count(), event.context());
}
```

`count() > 1` means the returned event represents a repeated event. This is useful information about how many times an event was observed/coalesced, but it is **not the exact number of file writes, transactions, or application `write()` calls**. For `ENTRY_CREATE` and `ENTRY_DELETE`, the standard contract states count is always `1`; `ENTRY_MODIFY` can have a count of `1` or greater.

Do not rely on event counts to update an exact business counter. If the same file is modified consecutively, the application should re-read the final file state instead of assuming each event corresponds to a distinct content version. Create/delete events also do not necessarily arrive as complete pairs or in the order the application expects.

## 6. What Does `OVERFLOW` Mean?

`StandardWatchEventKinds.OVERFLOW` is a special event indicating that events may have been lost or discarded. Its `context()` is implementation-specific and may be `null`; its `count()` may be greater than `1`.

An implementation may limit the number of accumulated events. When an implementation knows it has discarded events, the contract requires `pollEvents()` to return an `OVERFLOW` event so the application can re-check the state of the watched object. In JDK 27, the API documentation includes an Implementation Note: JDK `WatchService` implementations buffer up to 512 pending events per registered watchable; when exceeded, pending events are discarded and `OVERFLOW` is queued. This default limit and its configuration are a JDK implementation note, not a queue-capacity guarantee across all providers.

The JDK 27 Implementation Note specifies the following system property to change the default limit using a positive integer:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=2048 \
     -jar application.jar
```

Consider this property only after measuring large backlogs and confirming the target JDK runtime supports it. Increasing the buffer can reduce the likelihood of overflow under certain workloads, but it also increases memory held for pending events; it does not turn `WatchService` into a durable journal and does not guarantee zero event loss.

## 7. Absence of `OVERFLOW` Still Does Not Mean Zero Lost Events

`OVERFLOW` is an explicit signal when an implementation knows it discarded events. The API does not promise that every filesystem change on every platform will be detected. The JDK may map to native OS notification facilities or use a simpler mechanism such as polling when no native facility is available.

Platform differences explicitly noted by the JDK 27 API:

- A single file modification may generate one or multiple `ENTRY_MODIFY` events.
- Event detection timing and event ordering can vary between implementations.
- With polling implementations, a file created and deleted very quickly may go undetected between scans.
- If a file resides on a remote storage device, change detection is not guaranteed; changes made from remote systems are not required to be reported.
- An `ENTRY_MODIFY` event does not guarantee that the writing program has finished writing when the application receives the notification.

Therefore, do not use `WatchService` as the sole source of truth for critical file synchronization, auditing, or transaction processing. Use it to reduce reaction latency, combined with periodic snapshots/reconciliation or another durable mechanism to recover state.

## 8. Handling `OVERFLOW`: Rescan and Reconcile

When receiving `OVERFLOW`, do not try to guess which files changed. Rescan the current state of the directory and reconcile it against the previous snapshot:

1. List the entries currently present on the filesystem.
2. Compare against the application's latest snapshot.
3. Entries present only in the new snapshot were created or reappeared.
4. Entries present only in the old snapshot were deleted or became inaccessible.
5. Entries present in both snapshots with changed metadata are candidates for re-reading/resyncing.
6. Update the snapshot after reconciliation succeeds.

Example:

| Old Snapshot | New Snapshot | Action |
| --- | --- | --- |
| No `a.txt` | Has `a.txt` | Add entry to index |
| Has `b.txt` | No `b.txt` | Remove entry from index |
| `c.txt` with old size/mtime | `c.txt` with new size/mtime | Re-read metadata or content |
| `d.txt` in both, metadata unchanged | `d.txt` in both | No action needed based on metadata snapshot |

Metadata such as size and last-modified time are only heuristics. Timestamps have limited resolution; a file may be rewritten with the same size or timestamp; `fileKey` may not be supported by the provider. If exact content-change detection is required, use checksums, application-managed version IDs, or an atomic file-writing protocol appropriate to the requirements.

A scan is also not an atomic snapshot of the entire filesystem. Files can change while scanning. Therefore, after updating the snapshot, continue processing pending events and periodically reconcile again. For critical systems, design reconciliation operations to be idempotent so they can be safely re-run.

## 9. Example: Recursive Directory Watching and Snapshot Reconciliation

`WatchService` registers a directory to watch direct entries within that directory; it does not automatically watch an entire subtree. The application must register each subdirectory individually and register new directories upon receiving `ENTRY_CREATE`.

The following example illustrates a watcher for a stably existing root directory. It registers the root and subdirectories, treats events as signals, rescans the snapshot after each batch, and rescans periodically even without `OVERFLOW`. Scanning the entire tree after every batch is simple and easy to understand, though potentially expensive; large systems should scope scans to affected subtrees while keeping periodic full reconciliation.

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;

import java.io.IOException;
import java.nio.file.ClosedWatchServiceException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.NotDirectoryException;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.nio.file.LinkOption;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class DirectoryWatcher implements AutoCloseable {
    private record EntryState(
            boolean directory,
            boolean regularFile,
            boolean symbolicLink,
            long size,
            FileTime modified,
            Object fileKey) {

        static EntryState from(BasicFileAttributes attributes) {
            return new EntryState(
                    attributes.isDirectory(),
                    attributes.isRegularFile(),
                    attributes.isSymbolicLink(),
                    attributes.size(),
                    attributes.lastModifiedTime(),
                    attributes.fileKey());
        }
    }

    private final Path root;
    private final WatchService watcher;
    private final Map<WatchKey, Path> directories = new HashMap<>();
    private Map<Path, EntryState> known = Map.of();
    private volatile boolean closed;

    public DirectoryWatcher(Path root) throws IOException {
        this.root = root.toAbsolutePath().normalize();
        if (!Files.exists(this.root, LinkOption.NOFOLLOW_LINKS)) {
            throw new NoSuchFileException(this.root.toString());
        }
        if (!Files.isDirectory(this.root, LinkOption.NOFOLLOW_LINKS)) {
            throw new NotDirectoryException(this.root.toString());
        }

        this.watcher = this.root.getFileSystem().newWatchService();
        try {
            registerTree(this.root);
            // Register before scanning so events occurring during scan are still queued.
            this.known = scan();
        } catch (IOException | RuntimeException failure) {
            try {
                watcher.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    private void registerTree(Path start) throws IOException {
        Files.walkFileTree(start, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path directory, BasicFileAttributes attributes) throws IOException {
                WatchKey key = directory.register(
                        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
                directories.put(key, directory);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(Path file, IOException failure)
                    throws IOException {
                // Child entry may disappear between event receipt and registration.
                if (!file.equals(start) && failure instanceof NoSuchFileException) {
                    return FileVisitResult.CONTINUE;
                }
                throw failure;
            }
        });
    }

    public void run() throws IOException, InterruptedException {
        while (!closed) {
            WatchKey key;
            try {
                // Timeout allows periodic reconciliation even when no events arrive.
                key = watcher.poll(30, TimeUnit.SECONDS);
            } catch (ClosedWatchServiceException serviceClosed) {
                break;
            }

            if (key == null) {
                reconcileSafely();
                continue;
            }

            Path directory = directories.get(key);
            if (directory == null) {
                key.cancel();
                continue;
            }

            boolean needsRescan = false;
            boolean rebuildRegistrations = false;

            try {
                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == OVERFLOW) {
                        System.err.println("OVERFLOW: scheduling full rescan");
                        needsRescan = true;
                        rebuildRegistrations = true;
                        continue;
                    }

                    Object context = event.context();
                    if (!(context instanceof Path relativePath)) {
                        needsRescan = true;
                        continue;
                    }

                    Path changed = directory.resolve(relativePath).normalize();
                    if (!changed.startsWith(root)) {
                        needsRescan = true;
                        continue;
                    }

                    System.out.printf("%s count=%d path=%s%n",
                            event.kind().name(), event.count(), changed);

                    if (event.kind() == ENTRY_CREATE
                            && Files.isDirectory(changed, LinkOption.NOFOLLOW_LINKS)) {
                        try {
                            registerTree(changed);
                        } catch (NoSuchFileException disappeared) {
                            // Directory may have been deleted before registration completed.
                        }
                    }

                    // Event is a signal; snapshot determines current state.
                    needsRescan = true;
                }
            } catch (ClosedWatchServiceException serviceClosed) {
                break;
            } finally {
                // Always reset after processing batch, even if handler throws.
                if (!key.reset()) {
                    directories.remove(key);
                    needsRescan = true;
                    rebuildRegistrations = true;
                }
            }

            if (needsRescan) {
                if (rebuildRegistrations
                        && Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
                    try {
                        registerTree(root);
                    } catch (NoSuchFileException rootDisappeared) {
                        // Root may disappear after isDirectory check.
                    }
                }
                reconcileSafely();
            }
        }
    }

    private Map<Path, EntryState> scan() throws IOException {
        Map<Path, EntryState> current = new HashMap<>();

        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path directory, BasicFileAttributes attributes) {
                if (!directory.equals(root)) {
                    current.put(root.relativize(directory),
                            EntryState.from(attributes));
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attributes) {
                current.put(root.relativize(file), EntryState.from(attributes));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(Path file, IOException failure)
                    throws IOException {
                // Child entry may be deleted during scan; missing root must be reported.
                if (!file.equals(root) && failure instanceof NoSuchFileException) {
                    return FileVisitResult.CONTINUE;
                }
                throw failure;
            }
        });

        return current;
    }

    private void reconcileSafely() throws IOException {
        try {
            if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
                System.err.println("Watched root is temporarily unavailable: " + root);
                return;
            }
            Map<Path, EntryState> current = scan();
            Set<Path> previousPaths = new HashSet<>(known.keySet());
            Set<Path> currentPaths = new HashSet<>(current.keySet());

            for (Path deleted : previousPaths) {
                if (!currentPaths.contains(deleted)) {
                    System.out.println("DELETE " + deleted);
                }
            }

            for (Map.Entry<Path, EntryState> entry : current.entrySet()) {
                Path path = entry.getKey();
                EntryState oldState = known.get(path);
                if (oldState == null) {
                    System.out.println("CREATE " + path);
                } else if (!oldState.equals(entry.getValue())) {
                    System.out.println("CHANGE " + path);
                }
            }

            known = Map.copyOf(current);
        } catch (NoSuchFileException rootUnavailable) {
            // Keep old snapshot; caller can wait for root restoration or recreate watcher.
            System.err.println("Watched root is temporarily unavailable: " + root);
        }
    }

    @Override
    public void close() throws IOException {
        closed = true;
        watcher.close();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: DirectoryWatcher <directory>");
            return;
        }

        try (DirectoryWatcher directoryWatcher =
                     new DirectoryWatcher(Path.of(args[0]))) {
            directoryWatcher.run();
        }
    }
}
```

This example is a foundation for learning the lifecycle and reconciliation; `System.out` merely illustrates where the application updates an index. In a real application, replace log printing with idempotent operations on a repository/cache, add entry-count limits, and apply an appropriate error-handling policy.

Some intentional limitations of this example:

- It assumes the root directory remains in existence during runtime. If the root directory can be deleted and recreated, register a watch on the parent directory to detect recreation of the root, then re-register the entire tree.
- It scans the entire tree after every batch to keep correctness simple. For large trees, collect dirty paths, debounce bursty events, and scan only the affected subtree; still keep a periodic full reconciliation cycle.
- `EntryState` uses only entry type, size, last-modified time, and file key. This is a metadata snapshot, not a content hash; systems requiring exact content synchronization must read/hash or use version IDs.
- If the scan encounters access-permission errors or I/O errors other than `NoSuchFileException`, the example propagates the error to the caller instead of pretending the entry was deleted.

## 10. Event Ordering, File Stability, and Handling Races

Do not infer final state solely from event ordering. A file can be created, modified, renamed, and deleted before the application finishes processing a batch. By the time events reach the consumer, the entry may already be in a different state from when the event was generated.

In particular, `ENTRY_MODIFY` does not mean the writer has closed the file or finished writing its contents. If read immediately, the application may receive partial contents. Common coordination approaches:

- Writer writes to a temporary file and then renames/atomically moves it to the final name upon completion, if the filesystem supports the needed semantics.
- Consumer debounces briefly and then re-reads metadata or contents.
- Consumer retries reading when encountering incomplete state, using bounded retries and backoff.
- Use file locks or an application-level synchronization protocol when multiple processes access the file concurrently.
- For critical pipelines, write a manifest/version marker after the entire batch of files is ready.

A rename is typically observed as an entry leaving one directory and appearing in another; there is no separate standard rename event in `StandardWatchEventKinds`. Do not assume the provider will emit an exact delete/create pair or always preserve the order of those two notifications.

## 11. Recursive Watching and Subdirectory Lifecycle

Registering a parent directory does not automatically register existing or subsequently created subdirectories. To watch a directory tree:

1. Traverse the existing tree and register each directory.
2. When receiving `ENTRY_CREATE`, check whether the entry is a directory; if so, register that directory and all its current subdirectories.
3. When receiving `OVERFLOW`, rescan the tree and register any directories missing a key.
4. When a key becomes invalid, remove the key mapping; when a directory is deleted, clean up application state and unused child mappings.
5. If a directory is moved or renamed, `WatchKey.watchable()` still returns the original object, but that path may no longer be valid. Re-check the filesystem and register the new path if needed.

Do not unconditionally follow symbolic links when traversing the tree. By default, `Files.walkFileTree` does not follow symbolic links; if `FOLLOW_LINKS` is enabled, cycle detection and scope limits are required to avoid unintentionally watching outside the root.

## 12. `cancel`, `close`, and Safe Shutdown

`WatchKey.cancel()` cancels a registration. Once called, the key is always invalid; if the key is already in the queue, it remains there until retrieved by the consumer. Pending events can still be retrieved via `pollEvents()` after cancellation. Therefore, when receiving a key no longer in the management table, ignore or cancel it instead of continuing to process it as an active directory.

`WatchService.close()` closes the entire service and invalidates all associated keys. If a thread is waiting in `take()` or `poll(timeout, unit)`, it is awakened with `ClosedWatchServiceException`. Subsequent operations on a closed service also throw this exception. Use try-with-resources to ensure the service is closed:

```java
try (WatchService watcher = Path.of("data").getFileSystem().newWatchService()) {
    // Register, take/poll, and process events.
} // close() is called automatically
```

A management thread can call `close()` to stop a waiting consumer thread. The consumer should catch `ClosedWatchServiceException` in its loop to terminate cleanly. If the consumer is interrupted during `take()` or `poll(timeout, unit)`, `InterruptedException` is thrown; propagate the exception or restore the interrupt status if handled locally:

```java
try {
    WatchKey key = watcher.take();
    // Process key.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} catch (ClosedWatchServiceException closed) {
    return;
}
```

`cancel()` and `close()` have different scopes: cancelling a key does not close the service or other registrations; closing the service cancels all registrations. Do not close the service immediately after receiving the first event if other workers still need to use it.

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not calling `reset()` | Key remains signalled and is never re-queued as ready | Reset in `finally` after processing batch |
| Resetting before finishing processing | Another thread may process the same key before the previous batch completes | Reset only after finishing processing the key's events |
| Ignoring `OVERFLOW` | Application snapshot may miss or retain stale entries | Full scan and reconcile on overflow |
| Scanning only on `OVERFLOW` | Changes undetected by provider may be missed | Add periodic reconciliation if high consistency is needed |
| Treating `count()` as file write count | Incorrect business metrics | Treat count as observed/coalesced event count |
| Casting every context to `Path` | Can fail on `OVERFLOW` or other events | Check kind first; overflow context may be null |
| Assuming watching is recursive | Misses changes inside subdirectories | Register each directory and register newly created directories |
| Reading file immediately on `ENTRY_MODIFY` | May read partially written content | Debounce, retry, lock, or atomic publish protocol |
| Assuming events are ordered or non-duplicate | Index state becomes wrong under event bursts or differing providers | Treat events as hints and reconcile real state |
| Watching only network filesystems | Changes from other machines may not be detected | Poll/reconcile or use a system-specific notification protocol |
| Not handling invalid keys | Keeps stale mappings for directories no longer watched | Check `reset()` return value and `isValid()` |
| Not closing the service | Leaks native resources and waiting threads | Use try-with-resources or centralized shutdown management |

## 14. When Is Another Solution Needed?

`WatchService` is suitable for near-real-time change notifications aimed at updating reconcilable state. If the requirement is zero lost transactions, zero duplicate processing, or knowing the exact order of operations, use a more durable source of truth such as a message queue, event log, database change stream, or writer-generated manifest. You can combine `WatchService` to wake the consumer early, then read the manifest/event log to determine the actual work to process.

## References

- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html): key queue, `take`/`poll`, `close`, `OVERFLOW`, platform dependencies, and the JDK Implementation Note on event limits.
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html): key states, `pollEvents`, `reset`, `cancel`, and `watchable`.
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, `context`, and repeated events.
- [StandardWatchEventKinds — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, and `OVERFLOW`.
- [Watchable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html): registration rules and automatic registration for `OVERFLOW`.
- [FileSystem — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html): creating a `WatchService` from a filesystem.
