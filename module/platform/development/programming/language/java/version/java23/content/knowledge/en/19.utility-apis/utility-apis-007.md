# Utility APIs

## Reconciling Directory State After `OVERFLOW`

`WatchService` provides notifications when entries in a directory are created, deleted, or modified. However, events are not a durable change log: providers can coalesce events, cap pending events, or drop events when an application processes slowly. When receiving `StandardWatchEventKinds.OVERFLOW`, the program must treat its current cached state as **no longer trustworthy** and resynchronize from the filesystem.

In JDK 27, `WatchService`, `WatchKey`, `WatchEvent`, and `StandardWatchEventKinds` remain stable APIs in `java.base`, available since Java 7. No preview flags or incubator modules are required. This article focuses on designing reconciliation: full rescans, snapshots/diffs, collecting concurrent events during scans, handling create/delete/rename, and ensuring eventual convergence.

### 1. What Does `OVERFLOW` Mean?

`OVERFLOW` is a special event indicating that some events may have been lost or discarded. It does not represent a specific file and cannot be used to deduce which operations occurred.

Points to remember per the JDK 27 API:

- You do not need to register `OVERFLOW` in `Path.register(...)`; the watch service automatically watches this event kind.
- The `WatchEvent.Kind` of `OVERFLOW` is `WatchEvent.Kind<Object>`, not `WatchEvent<Path>`.
- `event.context()` of `OVERFLOW` is implementation-specific and may be `null`; do not cast it to `Path`.
- `event.count()` may be greater than `1`. Do not interpret count as the number of lost files or operations to replay.
- Once `OVERFLOW` is received, the prior list of regular events is no longer sufficient to accurately reconstruct filesystem state. Re-read the actual state.

The JDK 27 Javadoc includes an implementation note: JDK `WatchService` implementations buffer up to 512 pending events per watchable object; when exceeded, pending events may be discarded and an `OVERFLOW` is queued. This is an implementation note, not a portable limit every provider must use. The `jdk.nio.file.WatchService.maxEventsPerPoll` property can adjust the JDK implementation's default limit if set to a positive integer. Raising the limit can reduce overflow frequency, but it does not replace reconciliation.

### 2. Why Is a Full Rescan Required?

Suppose a cache holds three files: `a.txt`, `b.txt`, and `c.txt`. While the watcher lags behind, the filesystem performs these operations:

1. Create `d.txt`.
2. Modify `a.txt`.
3. Delete `b.txt`.
4. Rename `c.txt` to `report.txt`.

If part of the event stream is lost, the cache may not know which file was created, which file was deleted, or that `c.txt` moved to a new name. Trying to guess from surviving events can leave phantom files in the cache or miss new files.

`OVERFLOW` should be treated as **a requirement to resynchronize the entire watched scope**. For a watch key representing one directory, rescan that directory. For a recursive watcher monitoring a directory tree, the safe approach is typically to rescan the root or a subtree that the application can determine with certainty.

A full rescan rebuilds a snapshot from the current filesystem. Comparing the new snapshot with the old snapshot identifies:

- Entries appearing only in the new snapshot: newly created.
- Entries present only in the old snapshot: deleted.
- Entries present in both with changed observed attributes: modified.
- Entries with the same file identifier but a different path: possibly renamed/moved, if the filesystem provides a sufficiently reliable identifier.

A snapshot reflects current state. It cannot reconstruct every intermediate operation that occurred while events were lost; for instance, a file created and deleted before the scan will not appear in the final snapshot. If business logic must record every operation, use a journal/audit log on the data-producing side—`WatchService` cannot serve as a durable event log.

### 3. Snapshot Is the Source of Truth; Events Are Invalidation Signals

The cleanest converging design treats the filesystem as the source of truth and events as signals indicating which parts of the snapshot may be stale.

A snapshot can use a structure like:

```java
record EntryState(
    boolean directory,
    boolean regularFile,
    boolean symbolicLink,
    long size,
    java.nio.file.attribute.FileTime modified,
    Object fileKey
) { }

Map<Path, EntryState> snapshot;
```

Keys should be normalized paths relative to the watched root. Values store attributes relevant to business requirements: entry type, size, modification time, file key, or a content checksum if needed.

No metadata fingerprint guarantees detecting all content changes across all filesystems:

- `size` and `lastModifiedTime` may remain unchanged in some cases or have differing timestamp resolutions across providers.
- `BasicFileAttributes.fileKey()` may return `null`; file key uniqueness is only guaranteed while the filesystem and file remain unchanged.
- If exact content verification is required, the content must be read/hashed; I/O cost can be high.

Choose fingerprints based on your goal: a file index may only need path, size, and mtime; a content sync system may need a hash; a system tracking renames may use file key as a hint without relying on it absolutely.

### 4. Avoiding Races Between Full Scans and New Events

A common bug is pausing the event loop to run a scan. While scanning, the filesystem continues changing; the watch service queue keeps accumulating events and may overflow again. Another bug is replacing the snapshot with the scan result while discarding events that arrived during the scan. In that case, changes occurring after the scanner visited a directory can be lost from the cache.

The solution is to separate the **event pump** from the **scanner** and use a coordinator to serialize all state updates:

1. The event pump continuously calls `take()`, drains `pollEvents()`, and calls `reset()` on the key. It quickly forwards events as messages and never runs a full scan on this thread.
2. When `OVERFLOW` is received, the coordinator marks the scope needing rescan and starts a full scan on a separate worker.
3. During the scan, the event pump keeps running. The coordinator collects affected paths into an invalidation set; if another `OVERFLOW` occurs, it marks another scan as required.
4. The scanner builds a separate candidate snapshot. It never mutates the snapshot currently read by consumers during the scan.
5. When the scan completes, the coordinator publishes the candidate via an atomic/serialized snapshot swap. It then re-reads the filesystem for paths invalidated during the scan window.
6. If another `OVERFLOW` occurred during the scan, start another full rescan round. Do not clear the dirty flag merely because one scan finished.
7. Events arriving after snapshot publication are processed as invalidations against the new snapshot.

The key insight: events received during the scan window must be **replayed as requests to re-read the path's current state**, not blind replays of stale operations. For example, an `ENTRY_DELETE` event may already be stale because the file was recreated before the coordinator processed it; reading the filesystem reveals the file now exists and keeps the entry in the snapshot.

A single-threaded coordinator or actor establishes a clear boundary between "events during scan" and "events after snapshot publication." The scanner only emits `ScanCompleted`; the event pump only emits `Changed` or `Overflow`. The coordinator is the sole component that swaps snapshots and emits diffs.

### 5. Startup Sequence to Avoid Monitoring Gaps

When starting the watcher initially, register the root before scanning:

1. Create `WatchService`.
2. Register the root for `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`.
3. Start the event pump immediately to begin draining events.
4. Run the initial full scan and build the candidate snapshot.
5. Publish the snapshot, then replay invalidations received during the scan.

If you scan first and register the root afterward, files may be created or deleted between the two steps and neither appear in the snapshot nor produce an event to repair the cache. Registering first ensures changes after registration are recorded or trigger `OVERFLOW`; the subsequent scan provides the baseline.

For recursive watchers, `WatchService` registers only individual directories; it does not automatically watch subdirectories. When walking the tree, register each directory in `preVisitDirectory` before descending into its children. Upon receiving `ENTRY_CREATE` for a new directory, register that directory before scanning its children.

### 6. Registering Directories Before Traversing Contents

The helper example below demonstrates scanning a tree and registering each directory. The example assumes another event pump is actively draining `WatchService` and the coordinator will process events generated during the scan.

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record EntryState(
    boolean directory,
    boolean regularFile,
    boolean symbolicLink,
    long size,
    java.nio.file.attribute.FileTime modified,
    Object fileKey
) {
    static EntryState from(BasicFileAttributes attrs) {
        return new EntryState(
            attrs.isDirectory(),
            attrs.isRegularFile(),
            attrs.isSymbolicLink(),
            attrs.size(),
            attrs.lastModifiedTime(),
            attrs.fileKey()
        );
    }
}

record ScanResult(
    Map<Path, EntryState> entries,
    Set<Path> directories
) { }

final class DirectoryScanner {
    static ScanResult scanAndRegister(
            Path root,
            WatchService watcher,
            Map<Path, WatchKey> registrations) throws IOException {

        Path absoluteRoot = root.toAbsolutePath().normalize();
        Map<Path, EntryState> entries = new HashMap<>();
        Set<Path> directories = new HashSet<>();

        Files.walkFileTree(absoluteRoot, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attrs) throws IOException {

                Path normalized = dir.toAbsolutePath().normalize();
                directories.add(normalized);

                WatchKey oldKey = registrations.get(normalized);
                if (oldKey == null || !oldKey.isValid()) {
                    WatchKey newKey = normalized.register(
                        watcher,
                        ENTRY_CREATE,
                        ENTRY_DELETE,
                        ENTRY_MODIFY
                    );
                    registrations.put(normalized, newKey);
                }

                Path relative = absoluteRoot.relativize(normalized);
                entries.put(relative, EntryState.from(attrs));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {

                Path relative = absoluteRoot.relativize(
                    file.toAbsolutePath().normalize()
                );
                entries.put(relative, EntryState.from(attrs));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException error) throws IOException {
                // Do not publish a snapshot missing entries as if they were deleted.
                throw error;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                return FileVisitResult.CONTINUE;
            }
        });

        return new ScanResult(Map.copyOf(entries), Set.copyOf(directories));
    }
}
```

`Files.walkFileTree` invokes `preVisitDirectory` before visiting entries inside the directory, making it the right place to register watch keys. By default, the method does not follow symbolic links; if `FOLLOW_LINKS` is enabled, explicit loop protection and link-scope controls are required.

This covers only candidate scanning, not the entire coordinator. In a real application, only one thread should own `registrations` or the map must be properly synchronized. If a scan fails due to `NoSuchFileException`, `AccessDeniedException`, or another I/O error, retain the old snapshot, mark the scope uncertain, and retry. Never use an incomplete snapshot to emit a wave of false deletions.

### 7. Event Pump: Never Cast `OVERFLOW` to `Path`

`WatchEvent.context()` for create/delete/modify events is a path relative to the registered directory. Use `key.watchable()` to obtain the key's base directory, then resolve the context:

```java
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

interface Coordinator {
    void overflow(Path watchedDirectory);
    void changed(WatchEvent.Kind<?> kind, Path affected, int count);
    void registrationLost(Path watchedDirectory);
}

final class WatchLoop {
    static void run(WatchService watcher, Path root, Coordinator coordinator)
            throws InterruptedException {

        Path normalizedRoot = root.toAbsolutePath().normalize();

        while (!Thread.currentThread().isInterrupted()) {
            WatchKey key = watcher.take();
            Path watchedDirectory = ((Path) key.watchable())
                .toAbsolutePath()
                .normalize();

            for (WatchEvent<?> event : key.pollEvents()) {
                WatchEvent.Kind<?> kind = event.kind();

                if (kind == OVERFLOW) {
                    // Context may be null and does not represent a file.
                    coordinator.overflow(watchedDirectory);
                    continue;
                }

                if (kind == ENTRY_CREATE
                        || kind == ENTRY_DELETE
                        || kind == ENTRY_MODIFY) {
                    @SuppressWarnings("unchecked")
                    WatchEvent<Path> pathEvent = (WatchEvent<Path>) event;

                    Path relative = pathEvent.context();
                    Path affected = watchedDirectory.resolve(relative)
                        .toAbsolutePath()
                        .normalize();

                    if (affected.startsWith(normalizedRoot)) {
                        coordinator.changed(kind, affected, pathEvent.count());
                    } else {
                        coordinator.overflow(normalizedRoot);
                    }
                } else {
                    // Provider-specific event kind: conservatively trigger a rescan.
                    coordinator.overflow(watchedDirectory);
                }
            }

            // Must reset so the key can be signalled again.
            if (!key.reset()) {
                coordinator.registrationLost(watchedDirectory);
            }
        }
    }
}
```

`WatchKey` has ready and signalled states. When the first event arrives, the key is placed on the queue; the key stays signalled until `reset()` is called. Events arriving while the key is signalled accumulate without adding another key entry to the queue. `pollEvents()` retrieves and clears all pending events. When `reset()` is called, if new events are still pending, the key is immediately re-queued; otherwise, it returns to ready. Thus, always drain events first and reset afterward, and have only one consumer process/reset a given key at a time.

`Coordinator` here is an application abstraction that receives events and places them on a sequential processing queue. `changed(...)` should enqueue quickly, without reading large files or scanning directories directly on the event pump. Heavy work before resetting the key slows the event pump and increases the risk of overflow.

Before using `affected`, verify that it lies within the allowed watched root (`affected.startsWith(root)`) and normalize it according to filesystem path rules. `context()` is a relative path, not an absolute path. Never concatenate strings manually to construct paths.

### 8. Snapshot/Diff After a Full Rescan

Assuming both old and new snapshots are maps keyed by relative path:

| Comparison | Interpretation |
|---|---|
| Absent in old, present in new | `CREATE` |
| Present in old, absent in new | `DELETE` |
| Present in both, different fingerprint | `MODIFY` or metadata change |
| Present in both, identical fingerprint | No observed change |

A diff is valid only when the scan completes and the scanned scope is considered complete. If a scan fails midway, unvisited entries must not be treated as deleted. Keep the previous snapshot and retry the uncertain part or run another full scan.

Publish an immutable snapshot with `Map.copyOf(candidate)` and swap the snapshot reference inside a synchronized operation or via `AtomicReference`. Consumers reading the snapshot see either the complete old state or the complete new state, never a map half-mutated by the scanner.

If consumers execute side effects from diffs, operations should be idempotent. For instance, upserting by relative path and deleting by key ensures a repeated invalidation does not corrupt data. Do not rely on `ENTRY_MODIFY` occurring only once.

### 9. Events During Scanning: Replay via Invalidation

A coordinator can model its states as follows:

```text
HEALTHY
  OVERFLOW -> SCANNING

SCANNING
  CREATE/DELETE/MODIFY -> add path to pendingPaths
  OVERFLOW             -> rescanAgain = true
  ScanCompleted        -> publish snapshot, transition to REPLAY
  ScanFailed           -> keep old snapshot, keep dirty, retry

REPLAY
  pendingPaths         -> re-read current state of each path/subtree
  OVERFLOW             -> rescanAgain = true
  pending drained      -> HEALTHY, or SCANNING if rescanAgain
```

The coordinator must serialize `ScanCompleted` and new events. During `SCANNING`, all events are recorded in `pendingPaths` rather than applied to the old snapshot. When the coordinator processes `ScanCompleted`, it publishes the candidate snapshot and then replays the accumulated paths. Events received after snapshot publication are processed against the new snapshot.

If an event arrives after the scanner visited a path but before the snapshot is published, that path sits in `pendingPaths` and gets re-read. If an event occurred during the scan but the watcher only reads it after snapshot publication, it follows the normal event branch and is also re-read. For this reason, the event pump must keep running throughout the scan.

If the coordinator uses a bounded queue and its internal queue fills up, never drop events silently. Coalesce paths into a dirty root or set a `rescanRequired` flag, then perform a full rescan. Unbounded queues can cause unbounded memory growth when the producer outpaces the consumer; invalidation path sets can be coalesced to reduce memory usage.

### 10. Handling Create, Delete, and Modify

Once a baseline snapshot exists, regular events can be handled by re-reading the path rather than blindly applying the event kind:

| Event | Reconciliation Strategy |
|---|---|
| `ENTRY_CREATE` | Read current path attributes. If it is a directory, register the directory before scanning its subtree. If the path was already deleted before handling the event, do not add the entry. |
| `ENTRY_DELETE` | Check the current filesystem. If the path no longer exists, remove the path and descendants from the snapshot; if it was recreated, retain the new entry. Cancel watch keys of lost directories. |
| `ENTRY_MODIFY` | Re-read metadata/content as needed. Do not treat `count()` as a file version count; multiple events may be coalesced. |
| `OVERFLOW` | Mark the scope dirty and run a full rescan; do not try to infer paths from context. |

A file can be created and deleted before the event is processed. If code sequentially applies `CREATE` then `DELETE` based on stale events, final state can be wrong if the file was recreated again. Reading the current filesystem makes repeated processing safe.

### 11. Rename and Move Have No Dedicated Event Kind

`StandardWatchEventKinds` defines only `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, and `OVERFLOW`; there is no `ENTRY_RENAME`.

When an entry is renamed or moved across watched directory boundaries, a provider may report `ENTRY_DELETE` in the old directory and `ENTRY_CREATE` in the new directory. The JDK 27 Javadoc states that a create event may also be emitted when an entry is renamed into a directory, and a delete event may be emitted when an entry is renamed out of a directory.

Therefore, portable handling should treat renames as delete + create:

- Snapshot diff observes the old path disappearing and the new path appearing.
- If both entries have non-null, equal `fileKey()` values, you may classify it as a rename/move.
- If file key is unavailable or unreliable, emit independent delete/create notifications.
- Do not pair renames solely based on matching file name, size, or mtime.

`fileKey()` is not a global or durable identifier: it may be unsupported, may be reused after file deletion, and is only guaranteed unique while the filesystem and file remain unchanged. If business logic strictly requires accurate rename detection, an application-managed metadata ID or separate journal is needed.

### 12. Watching Directory Trees and Managing Watch Keys

`WatchService` registers individual directories; it does not automatically watch recursive trees. When a new directory is created:

1. The already-registered parent directory detects `ENTRY_CREATE` for the child directory (if observed by the provider).
2. Register the child directory with `WatchService` immediately upon detection.
3. Scan the child directory after registering to capture its current contents.
4. Events for the child directory arriving during the scan go into pending invalidations.

When a directory is deleted or moved outside the root, remove the entire subtree from the snapshot and cancel the corresponding keys. If `key.reset()` returns `false`, the key is no longer valid: remove the mapping, mark parent/root dirty, and re-register if the directory still exists. `WatchKey.watchable()` still returns the registered object even after the key is cancelled; if the directory moved/was renamed, that path may no longer point to the current directory.

Do not assume a key is always cancelled when a directory is moved or renamed. Exact behavior depends on the filesystem provider. When detecting that registrations no longer match the current directory tree, rebuild mappings from the snapshot and re-register existing directories.

### 13. Inconsistent Scans and Files Being Written

A full scan is not a filesystem transaction. While `walkFileTree` is running, another program may create, delete, rename, or write files. Consequently, a candidate snapshot may reflect slightly different points in time across different directories.

To minimize skew:

- Keep the event pump running and replay every path reported during the scan.
- If `NoSuchFileException` occurs because an entry disappeared between enumeration and attribute reading, mark the parent dirty and retry; do not emit a delete solely from a transient read error.
- If `AccessDeniedException` or a directory-traversal error occurs, treat the scan as incomplete. Do not publish the candidate as a complete snapshot.
- If a file is being written, `ENTRY_MODIFY` does not guarantee the writer has finished. Wait for an application-level completion signal, use locks if appropriate, or require producers to write to a temporary file and atomically move/rename it to the final name.
- If a snapshot consistent with content versions is needed, read files using an application protocol with versions/hashes/manifests; filesystem metadata alone cannot prove content stayed unchanged during reading.

For example, a producer can write `orders.csv.tmp`, flush/close the file, and then move it to `orders.csv`. Consumers process only the official name. `StandardCopyOption.ATOMIC_MOVE` can be requested if supported by the filesystem; the application must handle `AtomicMoveNotSupportedException` with an appropriate fallback. Even then, event notifications remain merely signals for the consumer to inspect the file.

### 14. Symbolic Links and Scan Scope

`Files.walkFileTree(root, visitor)` does not follow symbolic links by default. Without `FOLLOW_LINKS`, a symbolic link is treated as a standalone entry and does not expand the scan outside the root. This is usually the safe default for a directory watcher.

If `FOLLOW_LINKS` is enabled, you must also design:

- Symbolic link cycle detection.
- Tree scope constraints to avoid accidentally scanning outside the root.
- Rules for handling links pointing to non-existent files or directories.
- Policies for registering watches on target directories and handling multiple links pointing to the same target.

Keep a single consistent symbolic-link policy across the snapshot, event handlers, and downstream consumers. Use `NOFOLLOW_LINKS` when reading attributes if you want to fingerprint the link entry itself rather than its target.

### 15. When Is State Considered Converged?

After an overflow, you cannot declare the cache synchronized just because the first full scan finished. Events generated during the scan and new overflows must be accounted for.

State can be considered converged when:

1. A full scan has completed across the entire managed scope.
2. The candidate snapshot has been published atomically.
3. All invalidations received during the scan window have been replayed or triggered a fresh scan.
4. No new `OVERFLOW` is pending and no dirty paths remain unreconciled.
5. The event pump continues running to handle subsequent changes.

If the filesystem keeps changing continuously, no finite point guarantees the snapshot reflects a stable "final" state. Convergence is an eventual guarantee: once changes pause long enough for events to arrive and scan/replay to finish, the snapshot matches the filesystem within what the provider can observe.

For remote filesystems or providers that do not guarantee detecting every change, the event stream is insufficient to prove convergence. Use periodic full scans as an extra verification layer, or choose a synchronization mechanism with server-side journals/versions. The JDK Javadoc explicitly notes that change detection on remote storage is implementation-specific and is not required to detect changes made by remote systems.

### 16. Reference Architecture

```mermaid
flowchart TD
    A[WatchService.take] --> B[pollEvents]
    B --> C{Event kind}
    C -->|CREATE DELETE MODIFY| D[Queue path invalidation]
    C -->|OVERFLOW| E[Mark root or subtree dirty]
    D --> F[Single coordinator]
    E --> F
    F --> G{Scan in progress?}
    G -->|No and dirty| H[Start background full scan]
    G -->|Yes| I[Accumulate pending paths and overflow flag]
    H --> J[Build candidate snapshot]
    J --> K[Publish snapshot and diff]
    K --> L[Replay pending paths from filesystem]
    I --> L
    L --> M{Overflow again or dirty?}
    M -->|Yes| H
    M -->|No| N[Healthy and keep watching]
```

The event pump does not perform synchronous scans. The coordinator manages the `scanInProgress` and `rescanAgain` flags, the `pendingPaths` set, and the current snapshot. The scanner only builds a candidate and sends the result back to the coordinator. Separating roles prevents one thread from both waiting on events and blocking in long scan I/O.

### 17. Limitations That Must Not Be Ignored

| Limitation | Design Consequence |
|---|---|
| Event order and emission timing depend on provider | Do not rely on absolute ordering across paths; re-read current state. |
| Multiple modify events may be coalesced | `count()` is only the observed/coalesced event count, not a file version. |
| Short-lived files may be missed by polling providers | Snapshot scans or periodic reconciliation are needed if final state must be seen. |
| Changes from remote systems are not required to be detected | Need periodic scans or a server-side sync protocol. |
| `OVERFLOW` context may be null | Use only the watch key to determine the scope needing rescan. |
| `reset()` returns false when key is invalid | Remove the registration mapping and reconcile the directory/parent. |
| File may still be written by writer when event arrives | Wait for completion at the application layer; do not read content as if committed. |
| Application internal queue may fill up | Coalesce invalidations or escalate to full rescan; never drop silently. |

### 18. Recommended Implementation Workflow

1. Create `WatchService`, register the root before the initial scan, and start the event pump.
2. Use `Files.walkFileTree` to build the candidate snapshot; register each directory in `preVisitDirectory`.
3. Store the snapshot by relative path with an appropriate fingerprint; standardize the symbolic link policy.
4. For regular events, enqueue invalidations; do not treat events as guaranteed update commands.
5. For `OVERFLOW`, mark the root/subtree dirty and run a background full scan.
6. During the scan, continue receiving events and collecting affected paths; if overflow recurs, set `rescanAgain`.
7. Publish the snapshot only if the scan completes; diff old/new and replay pending paths by reading the current filesystem.
8. Handle directory creation by registering before scanning the subtree; handle deletion by removing descendant snapshots and cancelling keys.
9. Handle renames as delete/create; infer renames only when a sufficiently reliable identifier exists.
10. Retry incomplete scans; do not turn permission errors or transient races into deletes.
11. Use periodic full scans when providers/remote filesystems do not guarantee complete events.
12. Test repeated overflows, create/delete/rename during scans, full internal queues, moved directories, and partially written files.

### Official References

- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html)
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html)
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html)
- [StandardWatchEventKinds — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html)
- [Watchable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html)
- [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [BasicFileAttributes — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html)
- [FileVisitor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitor.html)
- [Watching a Directory for Changes — Java Tutorials](https://docs.oracle.com/javase/tutorial/essential/io/notification.html)
