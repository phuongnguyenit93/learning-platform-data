# Directory Change Watching with OVERFLOW Recovery

## 1. Real-World Problem and Objectives

You need to monitor a directory to update a document index, synchronize files, trigger data import jobs, or reflect the latest file state in a UI. With modern Java 17+, you can use `java.nio.file.WatchService` (introduced in Java 7 and **still supported**) to receive notifications when entries in a directory are created, deleted, or modified.

However, a correct file watcher **cannot assume every change passes through the event queue**. If producers write too quickly or the consumer processes too slowly, the system may fail to retain every event. `StandardWatchEventKinds.OVERFLOW` indicates that **some events may have been lost or discarded**.

The most important requirement of this practice is: **when `OVERFLOW` occurs, do not keep relying on an incomplete event stream; rescan the actual directory state and reconcile it against the stored snapshot**. The program must preserve correctness of the **current state** within what the filesystem can observe, rather than promising to reconstruct the entire lost history of changes.

In this lesson:
- Watch **direct entries inside a single directory**, treating files and subdirectories alike as single entries; **do not recursively watch subdirectory contents**.
- Handle `ENTRY_CREATE`, `ENTRY_MODIFY`, `ENTRY_DELETE`, and `OVERFLOW`.
- Maintain a `snapshot` recording size, modification time, entry type, and `fileKey` (if provided by the filesystem).
- On overflow or attribute-read failure: mark state as **dirty**, rescan all entries; replace the old snapshot only if the rescan succeeds.
- Include `--demo` to simulate dropped events so recovery can be tested deterministically without trying to force a real `WatchService` overflow.

## 2. Understanding WatchService Accurately

Components still supported in modern Java:

| API | Role |
| --- | --- |
| `FileSystems.getDefault().newWatchService()` | Creates a service listening for filesystem changes |
| `Path.register(watcher, ...)` | Registers a **directory** and event kinds to observe |
| `WatchKey` | Represents an active registration; bound to one directory |
| `watcher.take()` / `watcher.poll(...)` | Retrieves a signaled key; `take()` blocks indefinitely while `poll(timeout)` allows periodic checks |
| `key.pollEvents()` | Fetches queued events for that key |
| `key.reset()` | Returns the key to ready state for further notifications; `false` means the key is no longer valid |
| `WatchService.close()` | Releases resources when stopping observation |

Three standard event kinds:

- `ENTRY_CREATE`: an entry appears in the directory, including renames/moves into it.
- `ENTRY_DELETE`: an entry disappears, including renames/moves out of it.
- `ENTRY_MODIFY`: an entry is reported modified. The system may emit **multiple events** for a single write; `count()` may exceed 1.

`OVERFLOW` is a **special** event automatically observed when using `WatchService`; **do not register** it in `Path.register`. `OVERFLOW` has an implementation-dependent `context()`, potentially `null`; **never cast `context()` to `Path` before checking `kind()`**.

For ordinary entry events, `context()` is typically a **relative path** from the registered directory. When you need the full path, use `root.resolve(relative)`; do not mistake it for an absolute path.

### Why must the key be reset?

```text
WatchKey READY
    │ event detected
    ▼
WatchKey SIGNALED ──► watcher.poll()/take() ──► key.pollEvents()
                                                      │
                                             process / record
                                                      │
                                             key.reset()
                                               ├── true ─► READY
                                               └── false ─► INVALID
```

Skipping `reset()` prevents the key from being requeued to deliver subsequent notifications. If `reset()` returns `false`, the directory may have been deleted or become inaccessible: **this is not an ordinary `OVERFLOW`**; handle the lost directory and re-register once a valid directory exists. The example below chooses to **stop with a clear message** when the key becomes invalid so it never pretends to still be watching.

## 3. Recovery Mechanism Design Principles

### 3.1. Snapshot and Reconciliation

Suppose the stored snapshot is:

```text
known = {
  kept.txt    -> size=3,  modified=t0
  removed.txt -> size=3,  modified=t0
}
```

During slow processing, another application edits `kept.txt`, deletes `removed.txt`, and creates `added.txt`. If the queue reports `OVERFLOW`, we **cannot know the full event sequence**, yet we can read the current state:

```text
fresh = {
  kept.txt  -> size=6, modified=t1
  added.txt -> size=3, modified=t1
}
```

Take the union of both path sets to compare:

| Snapshot state | Current state | Reconciliation result |
| --- | --- | --- |
| Absent | Present | `CREATE` |
| Present | Absent | `DELETE` |
| Present | Present, different attributes | `MODIFY` |
| Present | Present, identical attributes | No difference detected at snapshot level |

**This is a state-synchronization model**, not ordered history reconstruction. A file created and deleted between two scans may leave no trace; a file whose content changes while keeping identical size, modification time, and `fileKey` may be missed when comparing metadata alone. If business rules require byte-for-byte verification, add hashing or content checks; even then, **transient changes that vanished** before the latest snapshot cannot be reconstructed.

### 3.2. When is a full rescan needed?

Mark `dirty` and rescan when:
1. `OVERFLOW` occurs, because ordinary events in the same batch **cannot be trusted** to describe all changes.
2. Reading attributes for an entry fails, because the snapshot may now be out of sync.
3. A background check interval elapses (e.g., every 30 seconds) to reduce drift from races or filesystems with limited notification support.

**Commit rule:** build a complete `fresh` snapshot and diff it against `known`. **Only when scanning the entire directory succeeds** do we swap `known = fresh`. If scanning fails, keep the old snapshot and retry later rather than reporting a false `RECOVER DONE`. Results between two scans can still be affected by concurrent directory mutations; long-lived monitoring continues receiving events and reconciling periodically.

### 3.3. Control Flow

```text
Create WatchService, register directory
                │
                ▼
         Take initial snapshot
                │
                ▼
      poll(timeout) for WatchKey
                │
       ┌────────┴────────┐
       │ Events present   │ No events
       ▼                  ▼
  pollEvents()        Rescan interval due?
       │                  │
       ├── has OVERFLOW   └── Yes ┐
       │      │                   │
       │      ▼                   │
       │   dirty=true             │
       │                          │
       └── normal events only ─► reconcile each path
                 │
             key.reset()
                 │
              valid?
              ├── false: stop/need re-registration
              └── true
                     │
               dirty / interval due?
                 ├── Yes: full directory scan + diff + commit
                 └── No: loop back to poll
```

## 4. Complete Program: DirectoryRecoveryWatcher.java

The example uses **Java 17+** with no external libraries. A `record Stamp` (stable since Java 16) makes snapshot comparison readable. Files and subdirectories are both treated as **direct entries**; symbolic links are not followed when reading attributes (`NOFOLLOW_LINKS`).

Structure:
- `scan()`: takes a snapshot of all entries directly under root.
- `reconcileOne()`: updates the snapshot for a single path from a normal event, avoiding full scans on every write.
- `reconcile()`: rescans, compares against the old snapshot, prints differences, and commits only on success.
- `watchForever()`: batches events by path, handles `OVERFLOW`, `reset`, retries, and periodic verification scans.
- `--demo`: creates a temporary directory and makes 3 changes bypassing the event loop, then **invokes the exact recovery function used by the real OVERFLOW branch**. This keeps test output deterministic and platform-independent.

Save as **`DirectoryRecoveryWatcher.java`** (UTF-8):

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.util.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class DirectoryRecoveryWatcher implements AutoCloseable {
    record Stamp(boolean directory, long size, FileTime modified, String fileKey) {}

    private final Path root;
    private final WatchService watcher;
    private Map<Path, Stamp> known;

    DirectoryRecoveryWatcher(Path dir) throws IOException {
        root = dir.toAbsolutePath().normalize();
        watcher = FileSystems.getDefault().newWatchService();
        try {
            if (!Files.isDirectory(root)) {
                throw new IOException("Not a directory: " + root);
            }
            root.register(watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
            known = scan();
        } catch (IOException | RuntimeException e) {
            watcher.close();
            throw e;
        }
    }

    private static Stamp readStamp(Path path) throws IOException {
        try {
            BasicFileAttributes a = Files.readAttributes(
                    path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            return new Stamp(a.isDirectory(), a.size(), a.lastModifiedTime(),
                    String.valueOf(a.fileKey()));
        } catch (NoSuchFileException e) {
            return null; // Entry vanished between listing and stat.
        }
    }

    private Map<Path, Stamp> scan() throws IOException {
        Map<Path, Stamp> result = new HashMap<>();
        try (DirectoryStream<Path> entries = Files.newDirectoryStream(root)) {
            for (Path path : entries) {
                Stamp stamp = readStamp(path);
                if (stamp != null) {
                    result.put(path.toAbsolutePath().normalize(), stamp);
                }
            }
        } catch (DirectoryIteratorException e) {
            throw e.getCause(); // Treat an interrupted directory scan as failed.
        }
        return result;
    }

    private void report(String label, Path path, Stamp before, Stamp after) {
        String kind = before == null ? "CREATE"
                : after == null ? "DELETE"
                : !before.equals(after) ? "MODIFY" : null;
        if (kind != null) {
            System.out.println(label + " " + kind + " " + root.relativize(path));
        }
    }

    private boolean reconcile(String label) {
        try {
            Map<Path, Stamp> fresh = scan();
            SortedSet<Path> all = new TreeSet<>(Comparator.comparing(Path::toString));
            all.addAll(known.keySet());
            all.addAll(fresh.keySet());
            for (Path path : all) {
                report(label, path, known.get(path), fresh.get(path));
            }
            known = fresh; // Commit only after a successful complete scan.
            System.out.println(label + " DONE entries=" + known.size());
            return true;
        } catch (IOException e) {
            System.err.println(label + " RETRY: " + e.getMessage());
            return false; // Keep old snapshot; retry instead of claiming recovery.
        }
    }

    private void reconcileOne(Path path) throws IOException {
        Stamp after = readStamp(path);
        Stamp before = known.get(path);
        report("LIVE", path, before, after);
        if (after == null) {
            known.remove(path);
        } else {
            known.put(path, after);
        }
    }

    void watchForever() throws InterruptedException {
        System.out.println("WATCHING " + root);
        boolean dirty = false;
        long lastScan = System.nanoTime();
        while (true) {
            WatchKey key = watcher.poll(2, TimeUnit.SECONDS);
            if (key != null) {
                boolean overflow = false;
                SortedSet<Path> changed = new TreeSet<>(Comparator.comparing(Path::toString));
                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == OVERFLOW) {
                        overflow = true;
                        continue; // OVERFLOW context need not be a Path.
                    }
                    if (!(event.context() instanceof Path relative)) {
                        overflow = true;
                        continue;
                    }
                    Path path = root.resolve(relative).normalize();
                    if (!path.startsWith(root)) {
                        overflow = true;
                    } else {
                        changed.add(path);
                    }
                }

                if (overflow) {
                    dirty = true; // Drop unreliable deltas; rescan the directory.
                    System.out.println("OVERFLOW: snapshot reconciliation requested");
                } else if (!dirty) {
                    for (Path path : changed) {
                        try {
                            reconcileOne(path);
                        } catch (IOException e) {
                            System.err.println("Read failed; full rescan required: "
                                    + e.getMessage());
                            dirty = true;
                            break;
                        }
                    }
                }

                if (!key.reset()) {
                    System.err.println("WatchKey invalid: directory removed or inaccessible.");
                    return; // Recreate/re-register after the directory is restored.
                }
            }

            if (dirty || System.nanoTime() - lastScan
                    >= TimeUnit.SECONDS.toNanos(30)) {
                if (reconcile(dirty ? "RECOVER" : "CHECK")) {
                    dirty = false;
                }
                lastScan = System.nanoTime();
            }
        }
    }

    @Override
    public void close() throws IOException {
        watcher.close();
    }

    private static void demo() throws IOException {
        Path dir = Files.createTempDirectory("watch-demo-");
        Path kept = dir.resolve("kept.txt");
        Path removed = dir.resolve("removed.txt");
        Path added = dir.resolve("added.txt");
        try {
            Files.writeString(kept, "old", StandardCharsets.UTF_8);
            Files.writeString(removed, "bye", StandardCharsets.UTF_8);
            try (DirectoryRecoveryWatcher monitor = new DirectoryRecoveryWatcher(dir)) {
                Files.writeString(kept, "longer", StandardCharsets.UTF_8);
                Files.delete(removed);
                Files.writeString(added, "new", StandardCharsets.UTF_8);
                System.out.println("SIMULATED OVERFLOW");
                monitor.reconcile("RECOVER"); // Same recovery method as real OVERFLOW.
            }
        } finally {
            Files.deleteIfExists(added);
            Files.deleteIfExists(kept);
            Files.deleteIfExists(removed);
            Files.deleteIfExists(dir);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--demo".equals(args[0])) {
            demo();
        } else if (args.length == 1) {
            try (DirectoryRecoveryWatcher monitor =
                    new DirectoryRecoveryWatcher(Path.of(args[0]))) {
                monitor.watchForever();
            }
        } else {
            System.out.println("Usage: java DirectoryRecoveryWatcher <directory>");
            System.out.println("   or: java DirectoryRecoveryWatcher --demo");
        }
    }
}
```

### 4.1. Compiling and Testing the Recovery Path

```bash
javac --release 17 -encoding UTF-8 DirectoryRecoveryWatcher.java
java DirectoryRecoveryWatcher --demo
```

Exact stdout of `--demo` (compiled and verified):

```text
SIMULATED OVERFLOW
RECOVER CREATE added.txt
RECOVER MODIFY kept.txt
RECOVER DELETE removed.txt
RECOVER DONE entries=2
```

In demo mode, the watcher is created and takes a snapshot before the files change. Any real filesystem events emitted (if any) **are not drained from the queue**; instead the code directly calls `reconcile("RECOVER")` to demonstrate **state recovery after dropped events**. The line `SIMULATED OVERFLOW` **does not claim the JVM actually emitted `OVERFLOW`**.

The reconciliation result is deterministic based on the created file states:
- `added.txt`: absent from the old snapshot, present in the new snapshot.
- `kept.txt`: present in both, with size changed from 3 to 6 bytes.
- `removed.txt`: present in the old snapshot, missing from the new snapshot.

### 4.2. Watching a Real Directory

Create a directory first and run (paths can vary by OS):

```bash
java DirectoryRecoveryWatcher "/path/to/watched-dir"
```

On Windows you can pass an actual path such as `"C:\\data\\inbox"`. The program waits and prints notifications as **direct** entries appear, vanish, or change attributes. Illustrative example (order and print count are not fixed):

```text
WATCHING <machine-specific-path>
LIVE CREATE new.txt
LIVE MODIFY new.txt
LIVE DELETE new.txt
CHECK DONE entries=0
```

If `WatchService` reports `OVERFLOW`, the program may print `OVERFLOW: snapshot reconciliation requested` followed by `RECOVER ...` once scanning succeeds. Event counts and overflow timing cannot be pinned down across all filesystems; **do not use this illustrative stdout as a fixed test assertion**.

Stop with **Ctrl+C**. `try-with-resources` closes `WatchService` when the `main` thread exits `watchForever()` normally or via an exception; when terminating the process directly, the OS releases process resources.

## 5. Analyzing Desynchronization Safeguards

### Checking OVERFLOW before casting context

Critical pattern inside the event loop:

```java
if (event.kind() == OVERFLOW) {
    overflow = true;
    continue;
}
if (!(event.context() instanceof Path relative)) {
    overflow = true;
    continue;
}
```

`OVERFLOW` often has no valid `Path context`; an eager or implicit cast can throw `ClassCastException`. Unrecognized events also trigger a full rescan as a conservative safeguard.

### Coalescing events, using current state as source of truth

A single write by another application can generate multiple `ENTRY_MODIFY` events or `CREATE` followed by `MODIFY`. The program **collects unique paths** into a `SortedSet` per batch and runs `reconcileOne()` per path, rather than assuming each event is a discrete transaction.

Benefit: reduces redundant work and avoids blindly trusting event ordering. Trade-off: only differences visible in the **observed snapshot** print as `CREATE/MODIFY/DELETE`; event notifications may arrive after a file has already changed again or disappeared.

### Resetting WatchKey even when a batch contains overflow

Each time a key is polled, `key.reset()` must be called after processing the batch. The `OVERFLOW` branch in the example **marks dirty**, avoids reading `context`, then **resets the key** and initiates a rescan. If `reset()` returns `false`, the code exits because the registration is no longer valid.

**Do not confuse:** losing events while the key remains valid (`OVERFLOW`) is completely different from the root being deleted / key becoming invalid (`reset=false`). The latter requires restoring registration or asking an operator to recreate the root; rescanning alone is insufficient.

### Scan failure does not discard the last good snapshot

`reconcile()` wraps `scan()` in `try/catch`: if permission is denied or an I/O error occurs, it returns `false`, keeps the old `known` map, and the loop retries on the next cycle. `DirectoryIteratorException` from an interrupted directory listing is also unwrapped to `IOException` so it follows the same retry path.

This prevents overwriting the last known-good snapshot with a partial listing. In high-reliability systems, emit alerts/metrics on retry counts, apply sensible backoff, and pause dispatching file-processing jobs until resynchronized.

### Why keep a 30-second periodic scan?

Registering events before taking the initial snapshot narrows the gap between setting up the watcher and capturing the baseline. However, **there is no atomic transaction** spanning filesystem APIs, snapshots, and the `WatchService` queue. The directory can change during the scan itself; events may be coalesced or dropped by the filesystem/provider.

The ~30-second `CHECK` cycle is an extra safety net, not a guarantee that updates are never missed. For large directories, rescanning costs **O(number of entries)** in time and snapshot memory, so tune the interval according to consistency needs, load, and filesystem capabilities.

## 6. Important Production Limitations

### 6.1. WatchService is not an event-history database

The API does not guarantee a 1-to-1 correspondence between writes and events. The OS and provider dictate ordering, counts, and latency; you may see multiple `MODIFY` events for one file or missed events. Changes on network filesystems are also not guaranteed to be detected. `OVERFLOW` only signals **events may have been lost**, without listing which files were missed.

**After OVERFLOW you can recover the current snapshot, not reliably reconstruct full history.** If every modification must be audited, a reliable event stream from the source, transaction log, outbox, or versioned manifest is a more appropriate foundation.

### 6.2. Snapshot metadata is not a content checksum

`Stamp` in the example stores `directory`, `size`, `lastModifiedTime`, and `fileKey`. Attributes can vary in resolution across filesystems; `fileKey` can be `null` and is not an ID for tracking cross-directory renames. Content edits preserving size and timestamp can go undetected.

If content verification is required, combine hashing (such as SHA-256) once the file is **stable/closed for writing**, compare against processed records, and keep processing **idempotent**. Hashing large files on every scan carries high I/O overhead and still cannot recover transient states that appeared and vanished between scans.

### 6.3. Reading immediately on ENTRY_MODIFY does not mean the file is finished

A writer may still hold an open stream when `ENTRY_CREATE` or `ENTRY_MODIFY` arrives. Never treat a file as "complete" merely upon seeing an event; establish an explicit producer-consumer protocol, such as **writing to a temporary file and atomically renaming where the filesystem supports it**, or checking size/hash stability before processing. When executing jobs, design retries and idempotency because a file can be observed multiple times.

### 6.4. The example watches only direct entries, not recursively

`Path.register` registers **a single directory** and does not automatically register subdirectories. To watch an entire tree, you must:
1. Use `Files.walkFileTree` to register every existing directory; maintain `Map<WatchKey, Path>`.
2. On `ENTRY_CREATE` for a new directory, register the new directory and any subdirectories already inside it.
3. After any `OVERFLOW` or detected desync, **rescan and reconcile the entire watched tree**, registering newly discovered directories and canceling keys no longer valid.
4. Never follow symlinks indiscriminately, as doing so can introduce loops or scan out-of-scope paths. Watch permissions, key limits, and I/O overhead when directory counts are large.

This is an **extension path**, not a feature of the complete code above. If real business requirements demand recursive watching, explicitly implement these steps before deploying.

### 6.5. When the root disappears or the service closes

`key.reset()==false` means the registration is no longer valid. The sample exits and logs so it does not sit silently with a broken watcher. A system expected to recover after the root directory is deleted and recreated needs a **re-registration state machine**, checking root existence, creating a new `WatchService`/key as needed, and taking a fresh snapshot before accepting work.

If `WatchService.close()` is called while a thread is inside `take()` or `poll()`, that thread may receive `ClosedWatchServiceException`; multithreaded applications must manage lifecycles and stop watchers deliberately. Continuously retrying on a deleted or permission-denied directory without alerting is unsafe operationally.

## 7. Testing Plan and Operations Checklist

| Test scenario | Expected behavior |
| --- | --- |
| Create a new file while watcher runs | After event or rescan, snapshot contains entry; may print `LIVE CREATE` |
| Edit an existing file | Snapshot updates; may print `LIVE MODIFY` if metadata changes |
| Delete a file | Snapshot removes entry; may print `LIVE DELETE` |
| Simulate lost events via `--demo` | Exact output with one `CREATE`, one `MODIFY`, one `DELETE` |
| Real event batch with `OVERFLOW` | Does not cast context, marks dirty, resets key, rescans directory, and reconciles |
| Temporary scan failure | Keeps old snapshot, retries and warns; never claims sync success |
| `reset()` returns `false` | Stops and reports re-registration is needed |
| Create then delete file before next scan | **Not promised** to detect if no trace remains in snapshot |
| Change inside a subdirectory | **Not watched** in this single-directory version |
| Partially written file | Do not process contents until application completion criteria are met |

In production, expose metrics such as `overflow_count`, `reconcile_failures`, `last_successful_scan_time`, `snapshot_entry_count`, invalid-key counts, and processing latency. If scanning takes considerable time, apply backpressure and avoid running heavy business logic directly on the `WatchKey` polling thread.

## 8. Common Mistakes

- **Ignoring `OVERFLOW`**: state falls out of sync and may never self-correct. **Fix:** full rescan, diff against snapshot.
- **Trying to read `(Path) event.context()` on `OVERFLOW`**: context may be `null` or another type. **Fix:** check `kind()` first.
- **Not calling `key.reset()`**: the key may stop delivering further events. **Fix:** reset after every batch and check the boolean return.
- **Confusing `reset=false` with overflow**: an invalid key does not revive via rescan. **Fix:** stop/re-register once the root is valid.
- **Overwriting the old snapshot after a partial scan**: can trigger false mass `DELETE` events. **Fix:** commit only after a full scan succeeds.
- **Assuming `ENTRY_MODIFY` means the producer finished writing**: can read incomplete data. **Fix:** coordinate rename/commit/retry protocols.
- **Assuming `register(root)` watches all subdirectories**: the API is non-recursive by default. **Fix:** register each directory or clearly bound scope.
- **Treating snapshot metadata as proof content did not change**: same-size/same-mtime edits can be missed. **Fix:** use checksums/manifests when needed.
- **Running heavy work inside the watcher loop**: consumer falls behind reading the queue, increasing overflow risk. **Fix:** decouple event ingestion from workers via bounded queues and reconciliation.

## 9. Key Takeaways

A reliable `WatchService` directory monitor **does not treat the event stream as an absolute source of truth**. Register the right event kinds, check `OVERFLOW` before `context`, reset `WatchKey`, keep a processed snapshot, and when events drop, **rescan real state and reconcile/commit atomically**. If scanning fails, retain the old snapshot and retry; if a key becomes invalid, re-register rather than pretending to still watch. Set clear boundaries: a snapshot reflects **observable state**, not every fleeting edit or rename.

### Official Documentation Still Applicable

- [Java SE 25 — `WatchService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/WatchService.html)
- [Java SE 25 — `WatchKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/WatchKey.html)
- [Java SE 25 — `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html)
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/)
