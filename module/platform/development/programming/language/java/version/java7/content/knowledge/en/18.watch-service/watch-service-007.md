# `WatchService` in Java: Registering Every Directory When Watching an Entire Tree

## 1. The Problem: Watching One Directory Does Not Automatically Watch All Subdirectories

A Java service monitors a `project/` directory to refresh an index, generate thumbnails, check config files, or process new uploads. The directory tree might look like this:

```text
project/
├── README.md
├── src/
│   ├── Main.java
│   └── app/
│       └── Config.java
├── docs/
│   └── guide.md
└── uploads/
    └── incoming/
```

If you only call:

```java
WatchKey key = root.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_MODIFY,
        StandardWatchEventKinds.ENTRY_DELETE);
```

you have registered **one directory `root`**, without automatically registering `src`, `src/app`, `docs`, or `uploads/incoming`. An event creating `project/src/app/New.java` is an entry change **directly inside `src/app`**; you must not assume a registration on `project` will receive that event.

**To watch an entire tree with Java's standard `WatchService` API, you must manage registering each directory individually.** The algorithm consists of:

1. Walk the initial tree with `Files.walkFileTree(root, visitor)` and call `dir.register(watcher, ...)` for **each existing directory**.
2. Maintain a `WatchKey → Path` mapping to know which directory an event comes from.
3. When `ENTRY_CREATE` reports an entry that is a **new directory**, register **its entire subtree**, not just one level.
4. Reconcile/scan contents that appeared inside the new directory **before the watcher finished registering it**; registering alone does not replay past events.
5. Call `key.pollEvents()`, handle `OVERFLOW`, then `key.reset()`; remove mappings when keys become invalid.
6. Stop and close `WatchService` per its lifecycle; rescan state when races or lost notifications occur.

`WatchService` and `Files.walkFileTree` are both NIO.2 APIs from Java 7 and **remain used in Java 17+**. The standalone example in this lesson uses JDK 17+ and a default filesystem capable of reporting events; provider and concurrency limitations are clearly explained.

### 1.1. Registering for Events vs. Walking the Tree

`Files.walkFileTree` lets the application **traverse directories that already exist** at traversal time. `WatchService` lets the application **receive change signals after registration**. Neither API alone produces a consistent snapshot of the tree while other processes continue writing data.

Therefore, a resilient tree-watching system typically has three components:

```text
Existing file tree
      |
Walk and register each directory  ->  WatchService + Map<WatchKey, Path>
      |                                     |
Initial state scan                    event loop
      |                                     |
      +------------> Reconcile <------------+
                        |
                 Index / business logic
```

**Core message:** the watcher is a **signal source**, while actual filesystem state and scanning/reconciliation mechanisms allow the application to recover when events are missed.

## 2. APIs to Understand

| API | Responsibility | What It Does Not Do Automatically |
| --- | --- | --- |
| `FileSystem.newWatchService()` | Creates a watch service for the provider | Does not register any directory |
| `Path.register(watcher, kinds...)` | Registers **one directory** for event kinds | Does not automatically register all descendants |
| `Files.walkFileTree(root, visitor)` | Traverses a directory tree | Does not continuously watch after finishing |
| `WatchKey` | Represents a registration | Does not hold complete file contents |
| `WatchService.take()/poll()` | Retrieves a signalled key | Does not return an individual `WatchEvent` |
| `WatchKey.pollEvents()` | Retrieves accumulated events on the key | Does not recover events lost to overflow |
| `WatchKey.reset()` | Makes key ready to receive/queue next time | Does not re-register an invalid key |
| `WatchEvent.context()` | Relative path of changed entry against watched dir | Not an absolute/safe path to open |
| `WatchKey.cancel()` | Cancels one registration | Does not close the entire watcher |
| `WatchService.close()` | Closes watcher, invalidates keys, wakes waiting threads | Does not automatically sync data indexes |

### 2.1. Initializing a Watcher from the Right FileSystem

```java
Path root = Path.of("project").toAbsolutePath().normalize();

try (WatchService watcher =
        root.getFileSystem().newWatchService()) {
    // Register and process directories here.
}
```

This is **illustrative code inside a method** handling `IOException`. Before use, `root` must be a valid existing directory. `Path.of` appeared in Java 11; the complete program uses Java 17+.

Do not automatically assume a watcher created via `FileSystems.getDefault()` works for a `Path` belonging to a ZIP filesystem or non-default provider.

### 2.2. Standard Events

```java
import static java.nio.file.StandardWatchEventKinds.*;

WatchKey key = directory.register(
        watcher,
        ENTRY_CREATE,
        ENTRY_MODIFY,
        ENTRY_DELETE);
```

Kinds:

- `ENTRY_CREATE`: an entry was created or moved/renamed **into** the registered directory.
- `ENTRY_MODIFY`: an entry in the directory was modified; does not state the file finished writing.
- `ENTRY_DELETE`: an entry was deleted or moved/renamed **out of** the directory.
- `OVERFLOW`: the implementation discarded or could not retain some events; this event is **implicitly supported** and does not need to be passed to `register`.

Per the Java API, registering the same watchable with the same watch service may return **the already registered key** after updating its event kinds, rather than necessarily creating a new key each time. Thus, when building a registration manager, understand and handle repeated registrations.

### 2.3. `WatchKey.watchable()` and Mappings

`WatchKey.watchable()` returns the registered object, usually the directory `Path`. However, with a watcher managing many directories, maintaining a **`Map<WatchKey, Path>`** is a convenient way to:

- Identify the base directory of `event.context()`.
- Track the count of active registrations.
- Remove invalidated keys from internal state.
- Combine with an inverse map `Map<Path, WatchKey>` to avoid redundant registrations.

**Keep in mind:** if a directory is moved/renamed, the API does not guarantee the key is immediately cancelled; `watchable()` may no longer be a valid path to the old object. A map is not protection against renames/races. Reconcile against the actual filesystem.

## 3. Step One: Register All Existing Directories

### 3.1. Using `Files.walkFileTree` with `preVisitDirectory`

```java
static void registerTree(
        Path start,
        WatchService watcher,
        Map<WatchKey, Path> directories) throws IOException {

    Files.walkFileTree(
            start,
            new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs)
                        throws IOException {

                    WatchKey key = dir.register(
                            watcher,
                            StandardWatchEventKinds.ENTRY_CREATE,
                            StandardWatchEventKinds.ENTRY_MODIFY,
                            StandardWatchEventKinds.ENTRY_DELETE);

                    directories.put(key, dir);
                    return FileVisitResult.CONTINUE;
                }
            });
}
```

This is an **illustrative method** requiring imports for `java.nio.file.*`, `BasicFileAttributes`, `java.util.Map`, and `IOException`.

`preVisitDirectory` is invoked before traversing entries inside the directory. It is the appropriate place to **register the watcher before descending into the subtree**, shrinking the window during which a directory exists unregistered.

With the tree:

```text
root/
├── existing/
│   └── inner/
└── README.md
```

The visitor registers exactly **3 directories**: `root`, `existing`, and `inner`. `README.md` is a regular file, not a directory, so it gets no separate registration.

### 3.2. Why Not Register in `visitFile`?

In the default traversal model, `visitFile` visits non-directory entries, including regular files or symbolic links. Standard `WatchService` monitors **entry changes in directories**, requiring no separate watcher registration per regular file.

Placing `register` in `preVisitDirectory` makes it clear that what is watched is a **directory containing entries**, not individual files.

### 3.3. Why "Finished Walking" Does Not Mean "Zero Missed Events"

There is a timing gap:

```text
T0: /src not yet registered
T1: file created in /src
T2: application registers /src
T3: application finishes traversal
```

The event at T1 may **not be replayed** because the watcher was not watching `/src` at that moment. Even when registering in `preVisitDirectory`, an entry can appear or disappear between directory listing and registration.

Design approach: **after registration, scan actual file state** within the permitted scope, reconcile with the index, and continue consuming events; if strict consistency is required, use storage-level snapshots/versions/coordination.

Do not claim `walkFileTree` or `WatchService` provides tree-wide atomicity.

## 4. Step Two: Maintain a Map to Identify Each Event's Directory

### 4.1. Why `key → directory` Is Essential with Multiple Registrations

When the watcher returns a `WatchKey`, it does not automatically yield an absolute `Path` for each event. With three directories:

```text
keyRoot   -> root/
keySrc    -> root/src/
keyDocs   -> root/docs/
```

Suppose `event.context()` is `report.txt`. That file could be:

- `root/report.txt` if the key is `keyRoot`.
- `root/src/report.txt` if the key is `keySrc`.
- `root/docs/report.txt` if the key is `keyDocs`.

Thus the map pinpoints **exactly where the event occurred**.

```java
Map<WatchKey, Path> dirsByKey = new HashMap<>();

WatchKey key = directory.register(
        watcher, StandardWatchEventKinds.ENTRY_CREATE);

dirsByKey.put(key, directory);
```

This is illustrative code; variables must be in scope within the method.

### 4.2. Resolving Context Against the Directory

```java
WatchKey key = watcher.take();
Path parent = dirsByKey.get(key);

for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        // Mark rescan needed. Do not cast context.
        continue;
    }

    Path relativeName = (Path) event.context();
    Path affected = parent.resolve(relativeName);

    // Inspect change at affected according to kind.
}

boolean valid = key.reset();
if (!valid) {
    dirsByKey.remove(key);
}
```

This is illustrative code inside a multi-key loop; guard against `parent == null`, handle interrupted/closed watchers, and include an appropriate rescan workflow.

**Important:**

- `event.context()` for standard entry events is a **relative Path**, typically the direct entry name.
- `OVERFLOW` has a provider-dependent context that may be `null`; do not cast it to `Path`.
- After resolving, the entry may **have already disappeared or been replaced with a symlink**; I/O handling cannot rely solely on the event.
- `Path.normalize()`/`startsWith(root)` only check lexical structure, not all symlink/path races.

### 4.3. Inverse Map `path → key` to Avoid Duplicate Registrations

If the app sees an `ENTRY_CREATE` event for a directory that was already registered during a reconciliation scan, calling `register` again does not necessarily create a new key; some providers reuse the key and update its event kinds.

A real manager class can keep:

```java
Map<WatchKey, Path> dirsByKey = new HashMap<>();
Map<Path, WatchKey> keysByDir = new HashMap<>();
```

Before registering a directory, check:

```java
WatchKey old = keysByDir.get(directory);

if (old == null || !old.isValid()) {
    WatchKey next = directory.register(
            watcher, ENTRY_CREATE, ENTRY_MODIFY, ENTRY_DELETE);
    keysByDir.put(directory, next);
    dirsByKey.put(next, directory);
}
```

This is illustrative code inside a method with appropriate static imports. For untrusted inputs or multiple threads, add synchronization and check path aliases or renames; a map keyed by `Path.equals` is not an absolute filesystem-object identity tracker.

## 5. Step Three: When a New Directory Appears, Register Its Entire Subtree

### 5.1. Do Not Register Only One Level

If `root` is being watched and another process **moves an existing directory** containing subdirectories into `root`:

```text
Before event:
root/
└── existing/

Moved-in source:
incoming/
├── deep/
│   └── existing.txt
└── other/

After rename/move:
root/
├── existing/
└── incoming/
    ├── deep/
    │   └── existing.txt
    └── other/
```

`WatchService` on `root` may emit `ENTRY_CREATE` for `incoming`, yet **does not promise** to emit `ENTRY_CREATE` for `incoming/deep` or `incoming/deep/existing.txt`.

If the handler only calls `incoming.register(watcher,...)`, `deep` and `other` remain **unregistered**. New files inside `deep` afterward can be missed.

Therefore, upon receiving `ENTRY_CREATE` when the entry is currently a directory:

```java
if (kind == StandardWatchEventKinds.ENTRY_CREATE
        && Files.isDirectory(
                affected, LinkOption.NOFOLLOW_LINKS)) {

    registerTree(affected); // Walk from new directory down through entire subtree.
    needsReconciliation = true;
}
```

This is illustrative; `registerTree` and `needsReconciliation` are application-defined components.

### 5.2. Why Reconcile State After Registering?

Even when registering the entire subtree, files that existed prior to registration **do not replay past creation events**. For instance, `incoming/deep/existing.txt` was already there when the subtree moved in.

Register to **watch changes from now on**, and simultaneously scan the subtree to **discover pre-existing state**:

```java
registerTree(incoming);
List<Path> currentFiles;

try (var paths = Files.walk(incoming)) {
    currentFiles = paths
            .filter(p -> Files.isRegularFile(
                    p, LinkOption.NOFOLLOW_LINKS))
            .toList();
}
```

This is a Java 17+ illustrative snippet inside a method handling `IOException`. `Files.walk` returns a stream that must be closed; for huge trees, instead of collecting all paths into a `List`, process directly via a visitor.

**Difference between outcomes:**

- Registration succeeded: the directory has a registration.
- Scan succeeded: you have a list of files present at scan time.
- Neither guarantees a whole-tree atomic snapshot or that concurrent events were processed without duplicates/omissions.

### 5.3. Race When the New Directory Disappears

`ENTRY_CREATE` only states that an event occurred **in the past relative to handler execution**. The directory may be deleted or moved away right before `Files.isDirectory` or `registerTree` executes.

Scenarios:

- `Files.isDirectory(..., NOFOLLOW_LINKS)` returns false because the entry disappeared.
- `walkFileTree` throws `NoSuchFileException`/`IOException` because the subtree changed mid-walk.
- `register` fails due to permissions or provider limits.
- The directory is actually a symbolic link rather than a real directory.
- The filesystem was unmounted/remounted and keys became invalid.

Do not swallow the error and claim "watching is complete." The application should flag state as **needing reconciliation**, retry with limits, or report partial/failed status per contract.

## 6. Step Four: Event Loop and Timely Reset

### 6.1. Standard Loop

```java
for (;;) {
    WatchKey key = watcher.take();
    Path watchedDirectory = dirsByKey.get(key);

    try {
        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                // State rescan needed.
                continue;
            }

            Path affected = watchedDirectory.resolve(
                    (Path) event.context());

            if (event.kind() == StandardWatchEventKinds.ENTRY_CREATE
                    && Files.isDirectory(
                            affected, LinkOption.NOFOLLOW_LINKS)) {
                registerTree(affected);
            }
        }
    } finally {
        if (!key.reset()) {
            dirsByKey.remove(key);
        }
    }
}
```

This is **illustrative code**, not a complete production service loop. It assumes `dirsByKey`, `watcher`, and `registerTree` exist; code must handle `watchedDirectory == null`, shutdown, overflow, transient I/O, stop flags, and other event kinds.

`WatchService.take()` **waits when the queue is empty**. `poll()` returns `null` immediately if empty; `poll(timeout, TimeUnit)` waits up to a duration. All three return a **WatchKey**, not individual `WatchEvent`s. Choose according to the application's worker model; avoid tight un-slept `poll()` loops that cause busy-waiting.

### 6.2. One Key Can Hold Multiple Events

`key.pollEvents()` retrieves **the list of accumulated events**, without guaranteeing exactly one event per `take()`. If a file is modified repeatedly, `ENTRY_MODIFY` may be coalesced. Event order and latency depend on the provider.

Therefore, the loop must iterate through all of `pollEvents()`, handle `OVERFLOW`, and call `key.reset()` **after processing**. If multiple consumer threads exist, `reset` must be coordinated so two threads do not process the same registration concurrently.

### 6.3. `reset()` Returns False: Remove Invalid Registrations

A `WatchKey` can become invalid because:

- The application called `key.cancel()`.
- The watched directory is no longer accessible.
- `WatchService` was closed.

`key.reset()` returns `false` when the registration is no longer valid. In that case, remove the mapping from `dirsByKey` and `keysByDir`.

**If one key becomes invalid, you do not necessarily close the entire watcher:** other directories may still be watched. However, if the root itself becomes inaccessible, the product may need to stop the whole watch tree per policy.

### 6.4. Cancelled Watch Keys May Still Be in the Queue

Per the `WatchService` API, a key queued before `cancel()` **may remain in the queue** until the consumer retrieves it. Thus do not assume cancel instantly empties the queue or that the map will never encounter an invalid key.

Check `key.isValid()` and the result of `reset()`; do not use an invalid key as an active registration.

## 7. `OVERFLOW` Must Not Be Ignored

`OVERFLOW` occurs when the provider knows events were lost or discarded due to queue/consumption limits. At that point, the indexer can no longer be in sync with the tree's true state.

With a watcher monitoring thousands of directories, doing slow business work on the event thread increases the risk of event loss.

### 7.1. Flag Reconciliation Needed, Do Not Silently Continue

```java
if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
    dirty = true;
    scheduleFullReconciliation();
    continue;
}
```

This is **illustrative Java pseudocode**; `dirty` and `scheduleFullReconciliation()` are not JDK methods and must be implemented per application architecture.

A complete recovery workflow can:

1. Mark the affected scope as **potentially missing events**.
2. Schedule a scan of current directory-tree state from the permitted root.
3. Re-register newly discovered directories lacking registrations, while removing invalid mappings.
4. Rebuild or reconcile the index of current files against stored data.
5. During the scan, continue buffering/consuming new events to reduce overlap risks.
6. Only mark the index "in sync" once reconciliation succeeds per contract.

**Merely calling `registerTree(root)` on OVERFLOW is not enough to recover lost file create/delete/modify events.** You must scan actual file state.

### 7.2. `ENTRY_DELETE` Alone Is Insufficient to Know an Entire Subtree Disappeared

If an entire watched directory is deleted or moved, a delete event may fire on the parent, child keys may invalidate in turn, or some events may not arrive as expected depending on the provider.

For a tree index, do not only remove the parent entry from the map; you must:

- Identify subtree paths in the index.
- Clean up related registrations against actual state.
- Resynchronize subtree entries.
- Handle cases where a directory was recreated under the same name.

Especially in systems with symlinks/renames, a lexical path may no longer represent the previous filesystem object.

## 8. Security: Do Not Automatically Follow Symlinks When Walking a Watched Tree

### 8.1. `walkFileTree` Does Not Follow Symlinks by Default

`Files.walkFileTree(start, visitor)` by default **does not use `FileVisitOption.FOLLOW_LINKS`**, so it does not automatically follow symbolic links to external directories.

Example:

```text
root/
├── own/
└── link-to-outside -> /private/other/
```

If code unconditionally follows symlinks, the application could start watching or reading data **outside the authorized root**, or hit symlink cycles.

In untrusted environments, clearly define:

- That `root` has been verified and authorized by the application.
- Whether symbolic links are followed.
- Whether mount points inside `root` are allowed.
- Depth and directory-count limits.
- Race checks between `isDirectory` and `register`.
- Protections against path traversal or swapped path components.

### 8.2. `NOFOLLOW_LINKS` and Lexical Checks Are Not an Absolute Sandbox

`Files.isDirectory(path, NOFOLLOW_LINKS)` avoids following **the final entry** if it is a link. `Path.normalize()` and `startsWith(root)` check **lexical** path containment.

However, intermediate components can still be symlinks or be swapped concurrently, and mount aliases can make logical paths diverge from physical paths. For a real security boundary, rely on OS permissions, trusted roots, creator permissions, and provider-supported race-resistant APIs.

**Never treat an `ENTRY_CREATE` as valid authorization to open any reported file.** Check authorization and filesystem state at the time of use.

### 8.3. Root as a Symbolic Link

If a program wants to guarantee watching only a real directory tree it owns, it can require `root` to be a **real** directory using:

```java
if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
    throw new IOException("Root is not a real directory");
}
```

This is an optional policy, not a mandatory rule for all watchers. Some applications intentionally allow `root` to be a symlink, provided physical paths, ownership, and rename/race handling are explicitly addressed.

## 9. Resource Control: Directory Counts Can Be Huge

Each registration can consume OS or provider resources. A tree with 500,000 directories is not necessarily suited for registering every entry without bounds.

### 9.1. Set Limits and Observe

A service can track:

- Count of valid `WatchKey`s.
- Count of registered directories.
- Events/second rate and job queue depth.
- `OVERFLOW` count.
- Registration failure count.
- Event processing latency.
- Active scan/reconciliation count.
- Paths skipped due to permissions/symlinks/quotas.

These are **application-built metrics**, not metrics automatically exposed by `WatchService` under those exact names.

### 9.2. Do Not Run Heavy File Processing on the Event Thread

When the watcher receives `ENTRY_CREATE` for a multi-GB file, do not open/parse the whole file directly inside the key-receiving loop if doing so stalls the consumer.

Separate:

```text
WatchService receiver (fast)
       |
Classify event, resolve Path, mark dirty if needed
       |
Bounded queue / executor
       |
File processing workers (with quotas, retries, file-ready protocol)
       |
Index/storage update
```

If the job queue fills up, apply a backpressure policy or mark reconciliation needed; never silently drop critical events.

### 9.3. Duplicate Registrations and Memory Leaks

If every MODIFY event calls `directory.register` without checking a map, the application can bloat internal maps unnecessarily or unintentionally alter event sets. Use `keysByDir`, check `isValid`, and remove invalid mappings when `reset()` returns false or after scans.

Also clean up state when directories cease to exist. Java invalidating some keys does not automatically remove entries from your `HashMap`.

## 10. Complete Java 17+ Program: Registering Existing Trees and New Subtrees

This example creates all data inside **an isolated temporary directory owned by the program**, without modifying existing project files. It demonstrates:

1. Initially three directories exist: `root`, `existing`, `existing/inner`. Registering via `walkFileTree` creates **3 registrations**.
2. A new file is created inside **`existing/inner`** after registration; the watcher receives `ENTRY_CREATE` in that deep directory.
3. A new tree `incoming/deep` with file `already.txt` is created **before the consumer processes root's event**. Seeing `ENTRY_CREATE` for `incoming`, the code registers the **entire subtree**, totaling **5 directories**.
4. `already.txt` is not assumed to emit a creation event after registration. The program **scans the subtree's current state**, confirming the file is present.
5. After subtree registration, `incoming/deep/next.txt` is created; the watcher receives the event on the newly registered directory.
6. The `needsReconciliation` flag turns true when the new subtree appears, emphasizing that registration alone is not full index sync.
7. After the watcher closes, all registered keys are invalid.
8. The isolated workspace is cleaned up in `finally`.

**Test limitation:** `WatchService` events depend on the filesystem provider. The example was compiled and run on a real test filesystem supporting event notifications; on unsupported or slow-detecting providers, `poll(timeout)` may expire and fail the test rather than claiming a false pass. This is an **integration demo**, not a guarantee that every OS/network share delivers events with the same latency.

Create file **`RecursiveWatchRegistrationDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.concurrent.TimeUnit;

import static java.nio.file.StandardWatchEventKinds.*;

public final class RecursiveWatchRegistrationDemo {

    static void check(boolean value, String detail) {
        if (!value) throw new AssertionError(detail);
    }

    static int countRegularFiles(Path root) throws IOException {
        final int[] count = {0};

        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {
                if (attrs.isRegularFile()) count[0]++;
                return FileVisitResult.CONTINUE;
            }
        });

        return count[0];
    }

    static final class TreeWatcher implements AutoCloseable {
        final Path root;
        final WatchService service;
        final Map<WatchKey, Path> dirsByKey = new HashMap<>();
        final Map<Path, WatchKey> keysByDir = new HashMap<>();
        boolean needsReconciliation;

        TreeWatcher(Path root) throws IOException {
            this.root = root.toAbsolutePath().normalize();

            if (!Files.isDirectory(
                    this.root, LinkOption.NOFOLLOW_LINKS)) {
                throw new IOException("Root is not an ordinary directory");
            }

            service = this.root.getFileSystem().newWatchService();

            try {
                registerTree(this.root);
            } catch (IOException | RuntimeException error) {
                try {
                    service.close();
                } catch (IOException closeError) {
                    error.addSuppressed(closeError);
                }
                throw error;
            }
        }

        void registerTree(Path start) throws IOException {
            if (!start.toAbsolutePath().normalize().startsWith(root)) {
                throw new IOException(
                        "Subtree escapes the declared root");
            }

            Files.walkFileTree(
                    start,
                    new SimpleFileVisitor<Path>() {
                        @Override
                        public FileVisitResult preVisitDirectory(
                                Path directory,
                                BasicFileAttributes attrs)
                                throws IOException {

                            WatchKey oldKey = keysByDir.get(directory);

                            if (oldKey == null || !oldKey.isValid()) {
                                WatchKey key = directory.register(
                                        service,
                                        ENTRY_CREATE,
                                        ENTRY_MODIFY,
                                        ENTRY_DELETE);

                                keysByDir.put(directory, key);
                                dirsByKey.put(key, directory);
                            }

                            return FileVisitResult.CONTINUE;
                        }
                    });
        }

        boolean awaitEvent(
                WatchEvent.Kind<?> expectedKind,
                Path expectedRelative,
                long timeoutMillis)
                throws IOException, InterruptedException {

            long deadline = System.nanoTime()
                    + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

            for (;;) {
                long remaining = deadline - System.nanoTime();

                if (remaining <= 0) return false;

                WatchKey key = service.poll(
                        remaining, TimeUnit.NANOSECONDS);

                if (key == null) return false;

                Path watchedDir = dirsByKey.get(key);
                boolean found = false;

                try {
                    for (WatchEvent<?> event : key.pollEvents()) {
                        if (event.kind() == OVERFLOW) {
                            needsReconciliation = true;
                            registerTree(root);
                            continue;
                        }

                        if (watchedDir == null) continue;

                        Object context = event.context();

                        if (!(context instanceof Path)) continue;

                        Path relative = (Path) context;

                        if (relative.isAbsolute()) continue;

                        Path affected = watchedDir
                                .resolve(relative).normalize();

                        if (!affected.startsWith(root)) continue;

                        if (event.kind() == ENTRY_CREATE
                                && Files.isDirectory(
                                        affected,
                                        LinkOption.NOFOLLOW_LINKS)) {

                            registerTree(affected);
                            needsReconciliation = true;
                        }

                        if (event.kind() == expectedKind
                                && root.relativize(affected)
                                        .equals(expectedRelative)) {
                            found = true;
                        }
                    }
                } finally {
                    if (!key.reset() && watchedDir != null) {
                        dirsByKey.remove(key);
                        keysByDir.remove(watchedDir, key);
                        needsReconciliation = true;
                    }
                }

                if (found) return true;
            }
        }

        int registeredDirectories() {
            return keysByDir.size();
        }

        boolean allInvalid() {
            return dirsByKey.keySet().stream()
                    .noneMatch(WatchKey::isValid);
        }

        @Override
        public void close() throws IOException {
            service.close();
        }
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error)
                    throws IOException {
                if (error != null) throw error;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Path workspace =
                Files.createTempDirectory("recursive-watch-");

        try {
            Path root = Files.createDirectory(
                    workspace.resolve("root"));

            Path inner = Files.createDirectories(
                    root.resolve("existing").resolve("inner"));

            Files.writeString(
                    inner.resolve("before.txt"),
                    "old", StandardCharsets.UTF_8);

            TreeWatcher watcher = new TreeWatcher(root);

            try (watcher) {
                System.out.println(
                        "initial.directories="
                                + watcher.registeredDirectories());

                Files.writeString(
                        inner.resolve("later.txt"),
                        "new", StandardCharsets.UTF_8);

                boolean existing = watcher.awaitEvent(
                        ENTRY_CREATE,
                        Path.of("existing", "inner", "later.txt"),
                        5000);

                System.out.println(
                        "existing.createSeen=" + existing);

                Path incoming = Files.createDirectories(
                        root.resolve("incoming").resolve("deep"));

                Files.writeString(
                        incoming.resolve("already.txt"),
                        "arrived", StandardCharsets.UTF_8);

                boolean created = watcher.awaitEvent(
                        ENTRY_CREATE, Path.of("incoming"), 5000);

                System.out.println(
                        "subtree.createSeen=" + created);

                System.out.println(
                        "subtree.directories="
                                + watcher.registeredDirectories());

                System.out.println(
                        "subtree.preexistingFiles="
                                + countRegularFiles(
                                        root.resolve("incoming")));

                Files.writeString(
                        incoming.resolve("next.txt"),
                        "new", StandardCharsets.UTF_8);

                boolean nested = watcher.awaitEvent(
                        ENTRY_CREATE,
                        Path.of("incoming", "deep", "next.txt"),
                        5000);

                System.out.println(
                        "nested.createSeen=" + nested);

                System.out.println(
                        "reconcile.flag="
                                + watcher.needsReconciliation);

                check(watcher.registeredDirectories() == 5
                        && existing && created && nested
                        && countRegularFiles(
                                root.resolve("incoming")) == 2
                        && watcher.needsReconciliation,
                        "watch tree conditions");
            }

            System.out.println(
                    "close.keysInvalid=" + watcher.allInvalid());

            check(watcher.allInvalid(),
                    "watcher close invalidates keys");

            System.out.println("checks=PASS");
        } finally {
            deleteTree(workspace);
        }

        System.out.println(
                "workspace.cleaned=" + !Files.exists(workspace));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 RecursiveWatchRegistrationDemo.java
java RecursiveWatchRegistrationDemo
```

**Exact stdout verified on the test filesystem:**

```text
initial.directories=3
existing.createSeen=true
subtree.createSeen=true
subtree.directories=5
subtree.preexistingFiles=1
nested.createSeen=true
reconcile.flag=true
close.keysInvalid=true
checks=PASS
workspace.cleaned=true
```

### 10.1. Line-by-Line Explanation

- `initial.directories=3`: registered `root`, `existing`, and `existing/inner` via `walkFileTree`.
- `existing.createSeen=true`: the file created in `existing/inner` was watched, even though `root` does not directly monitor deep entries.
- `subtree.createSeen=true`: received `ENTRY_CREATE` for directory `incoming` under `root`.
- `subtree.directories=5`: the handler walked and registered both `incoming` and `incoming/deep`.
- `subtree.preexistingFiles=1`: `already.txt` was present in the subtree during scan, without assuming a file creation event after registration.
- `nested.createSeen=true`: `incoming/deep/next.txt` was created **after** the deep directory was registered, and its event was observed.
- `reconcile.flag=true`: business reconciliation is needed because the new tree may contain contents created prior to event processing.
- `close.keysInvalid=true`: closing the watcher rendered keys invalid.
- `checks=PASS` and `workspace.cleaned=true`: test assertions and workspace cleanup succeeded.

### 10.2. Intentional Limitations of the Demo Code

`TreeWatcher` here only manages registrations and **flags** reconciliation needed. It is **not yet a production index synchronizer**: it has no database index, no queue/background reconciler, does not merge events occurring during rescan, and does not defend against all untrusted-path races.

`countRegularFiles(...)` is a **current-state scan**, not event-history recovery. On `OVERFLOW`, the program sets `needsReconciliation` and calls `registerTree(root)` to find missing registrations; to sync a real index, the application must perform a **full rescan/compare** at a higher layer. Leaving the flag set in the demo is intentional: the flag remains until a full reconciliation process runs and confirms completion.

`Files.createTempDirectory` creates only a fresh temporary workspace. `deleteTree` **deletes recursively** and is called solely on the workspace owned by the program; never apply it directly to user directories or real projects.

### 10.3. Why Not Assert Exact Event Counts?

`WatchService` is OS/provider-dependent. One write can produce extra `ENTRY_MODIFY` events, events can be coalesced, and ordering is not promised identical across environments. The test checks **expected kind + relative Path**, not `pollEvents().size()==1`. That avoids turning one machine's incidental behavior into a general API requirement.

## 11. Watcher Lifecycle and Shutdown

### 11.1. `try-with-resources` Closes `WatchService`

`WatchService` is `Closeable`. Example:

```java
try (WatchService watcher =
        root.getFileSystem().newWatchService()) {
    registerTree(root, watcher, directories);
    // Receive and process events...
}
```

This is illustrative code; variables and methods must be declared.

Calling `close()`:

- Closes the `WatchService`.
- Invalidates associated keys.
- Threads waiting in `take()`/`poll(timeout)` may receive `ClosedWatchServiceException`.
- Any operations on a closed watcher should not retry indefinitely.

### 11.2. Interrupts and Task Cancellation

`take()` and timed `poll(...)` can throw `InterruptedException`. When a worker is asked to stop, catch at the proper layer, restore the interrupt flag if stopping, and close the watcher.

```java
try {
    watchLoop();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
} finally {
    // Close watcher and resources with appropriate ownership.
}
```

This is a **sketch**; `watchLoop()` belongs to the application. Do not `catch(InterruptedException ignored)` and keep waiting forever if cancellation must be respected.

### 11.3. Deleted/Renamed Directories

If a watched directory is deleted, a key may invalidate automatically. If a directory is moved/renamed, behavior and the path from `watchable()` are **implementation-specific**; there is no guarantee the key always invalidates promptly.

Applications should periodically verify/reconcile registered directories, prune obsolete mappings, and handle trees moved into/out of root.

## 12. Why Doesn't `ENTRY_MODIFY` Mean "File Is Ready"?

A file may still be being written, and the target file may receive additional content after the first event. Do not catch a MODIFY event and treat the file as complete before the producer closes its stream.

A more stable protocol:

```text
Producer:
    write output.partial
    flush/close cleanly
    rename/publish to output.ready

Consumer:
    watch directory
    see output.ready
    verify permissions, current file, and content
    enqueue for processing
```

Even with rename/publish, verify provider behavior and storage contracts; `WatchService` remains only a change notification mechanism, not file integrity validation.

When receiving events from deep directories, do not assume `affected` still exists. The entry name may have been deleted, overwritten, or replaced with a symbolic link before the handler opens the file.

## 13. Testing: Must Test Initial Trees, New Trees, and Errors

### 13.1. Behavioral Testing Matrix

| Test Case | What to Prove |
| --- | --- |
| Empty root | One registration for root, no assumptions about past events |
| Root with nested directories | `walkFileTree` registers every existing directory |
| File created in root | Root's key reports relative context |
| File created deep in old tree | Direct parent directory's key reports event |
| Single-level new directory created | Handler registers that directory |
| Subtree with multiple directories moved in | Handler registers **all** directories in subtree |
| Pre-existing file inside new subtree | Scan recognizes current state despite no event replay |
| File created in subtree after registration | Receives event from new directory's key |
| Watched directory deleted | Invalid key removed from mapping |
| Key `cancel()`led | No longer treated as an active registration |
| `OVERFLOW` | Marks dirty and runs actual reconciliation |
| Source tree contains symlinks | Policy does not follow outside root |
| Missing permission to register | Reports error/partial, does not claim completeness |
| Watcher closed | Consumer stops, keys become invalid |
| Interrupted while waiting | Worker exits per policy |
| Slow-emitting provider | Timed poll does not hang forever in tests |
| Multi-consumer | Does not reset key before finishing processing |

### 13.2. Avoid Tests Depending on Fixed Event Counts

Do not assert "creating one file always generates one event" or "file events always arrive within 10 ms." Under the Java API, providers may use native facilities or internal polling; ordering, latency, and coalescing vary.

Good tests usually:

1. Register **before** creating test files.
2. Use explicit workers/timeouts.
3. Look for the expected event `kind` and `context`.
4. Ignore extra events irrelevant to the goal.
5. Handle `OVERFLOW` as potential omissions.
6. Clean up the test workspace properly in `finally`.

For `WatchService` integration tests on network shares or lightly supported providers, set clear environment conditions and timeout/failure policies.

## 14. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Registering only root assuming recursive watching | Misses events in subdirectories | Register each directory |
| Using `Files.walkFileTree` once only | Unaware of subtrees added after startup | When `ENTRY_CREATE` is a dir, register subtree |
| Registering new directory one level only | Misses descendants of moved-in subtrees | `walkFileTree(newDir)` |
| Registering without scanning state | Misses files present before registration | Reconcile directory/files |
| Assuming `ENTRY_CREATE` is always a file | Could be directory, link, or disappeared entry | `Files.isDirectory(path, NOFOLLOW_LINKS)` and handle races |
| Treating `event.context()` as absolute path | Resolves wrong file across multiple directories | Map key→directory and resolve |
| Not separating `OVERFLOW` before `Path` cast | Context may be `null` or other type | Handle OVERFLOW first |
| Not calling `key.reset()` | Key stops being periodically re-queued | Reset after processing |
| Ignoring `reset()==false` | Map retains invalid keys | Clean both key/path maps |
| Checking `key.isValid()` at startup only | Key may invalidate later | Track lifecycle/reconcile |
| Catching all `IOException` and continuing | Index claimed complete despite missing registrations | Report partial and retry/rescan per policy |
| Calling `poll()` in tight loop | Burns CPU | `take()` or `poll(timeout)` |
| Enabling `FOLLOW_LINKS` arbitrarily | Risk of escaping root / loops | Define symlink policy |
| Processing large files directly on event thread | Backlog and `OVERFLOW` | Bounded queue, workers |
| Treating events as a durable journal | Lost changes across offline/crash/overflow | Initial and periodic scans |
| Relying on lexical `startsWith` as security boundary | Symlinks/races can bypass | OS permissions and trusted root |
| Forgetting to close watcher | Leaks resources | `try-with-resources` or close |
| Not pruning keys of deleted directories | Map leaks memory and misreports registration count | Remove invalid, reconcile |
| Assuming rename/move always emits identical event sequence | Providers differ | Rely on state reconciliation |

## 15. Designing for Large Trees and Varying Providers

### 15.1. Directory Counts and OS Limits

Per-directory registrations have a cost. On very large trees, you may hit descriptor/handle limits, OS watcher quotas, initial traversal I/O overhead, or provider errors.

A production application should:

- Scope roots and boundaries by permissions.
- Cap directory registration count via configuration.
- Report an error if full watching is impossible.
- Monitor valid key count and `OVERFLOW` count.
- Have a fallback strategy: periodic scanning if watchers cannot be placed on all directories.
- Clean up mappings and watcher when the job finishes.

Do not assume `register` always succeeds for every provider or every directory count.

### 15.2. Multiple Threads and Maps

`WatchService` can be used safely by multiple consumers; **that does not make the `HashMap` in the demo automatically thread-safe**. The demo program uses **one consumer** to keep registration, mapping, and resetting simple.

If multiple consumers are needed, use proper synchronization/concurrent collections and ensure **no key is reset before all events of that registration are processed**. Otherwise, concurrent processing can duplicate or drop business logic.

### 15.3. Watching Multiple Roots

One watcher can manage multiple directories from the same provider, yet each root requires its own initial registration and state reconciliation. Separate:

- Registered roots and ownership.
- Key → directory.
- Directory → key.
- Dirty/overflow status per root.
- Business work queues.
- Lifecycle and shutdown.

If two roots overlap, the same directory could be registered twice; define a policy so processing is not duplicated.

### 15.4. When WatchService Is Not Suitable

If the requirement is **100% exact change monitoring across all filesystem types, crashes, and networks**, `WatchService` alone is insufficient as the sole data source.

Consider combining:

- Storage snapshots when consistency is required.
- Periodic inventory/rescan.
- Durable message queues from the producer itself.
- File-ready/publish protocols.
- Metadata/versioning/checksums.
- Storage provider APIs/notifications designed for that environment.

`WatchService` is useful for **reducing detection latency**, not replacing systems providing exactly-once guarantees or transaction logs.

## 16. Pre-Deployment Checklist

- [ ] Chosen the right **root directory** and verified it exists.
- [ ] Created `WatchService` from root's filesystem.
- [ ] Used `walkFileTree` to register **all existing directories**.
- [ ] Do not treat `root.register` as a recursive watch.
- [ ] Maintained `WatchKey → Path` map; optionally inverse map to avoid duplicates.
- [ ] Defined symlink and mount policies.
- [ ] On `ENTRY_CREATE` for a directory, register **the entire new subtree**.
- [ ] Scan/reconcile files that appeared before the new directory was registered.
- [ ] Handled race where directory is deleted/changed between event and register.
- [ ] Distinguished `OVERFLOW` from events with `Path` context.
- [ ] Do not treat one `registerTree` call as recovering lost events.
- [ ] Called `key.pollEvents()` and `key.reset()` in proper order.
- [ ] Cleaned up mappings when keys invalidate or cancel.
- [ ] Do not shut down the entire watcher just because one child key became invalid while work remains.
- [ ] Handled `take/poll/timeout`, `InterruptedException`, and `ClosedWatchServiceException`.
- [ ] Closed watcher properly per lifecycle.
- [ ] Bounded registration count, depth, queues, and heavy processing.
- [ ] Included initial/periodic scans when completeness is mandatory.
- [ ] Tested existing trees, moved-in trees, deep files, and subtrees with pre-existing files.
- [ ] Do not treat events as authorization or file-ready guarantees.

## 17. Review Questions

**Question 1.** Does registering `root.register(watcher, ENTRY_CREATE)` automatically watch `root/a/b/file.txt`?  
**Answer:** No. It watches direct entries of `root`. To get events directly inside `b`, `b` must be registered.

**Question 2.** How do you register all existing directories at program startup?  
**Answer:** `Files.walkFileTree(root)` and call `register` in `preVisitDirectory` for each directory.

**Question 3.** When receiving `ENTRY_CREATE` for `incoming` which already contains `incoming/deep`, what should you do?  
**Answer:** Walk `walkFileTree(incoming)` to register **all subdirectories**, and scan pre-existing file state.

**Question 4.** Why is simply registering the new directory not enough?  
**Answer:** Files created prior to registration do not automatically replay as events, so you must scan and reconcile actual state.

**Question 5.** Why is a `WatchKey → Path` map needed?  
**Answer:** To know which directory `event.context()` is relative to, enabling accurate path resolution when multiple directories are watched.

**Question 6.** Does `pollEvents()` retrieve one or multiple events?  
**Answer:** A list of accumulated events on the key, which may be empty or contain many; there is no guarantee of exactly one.

**Question 7.** What does `reset()` returning false mean?  
**Answer:** The key/registration is invalid; remove it from the map and handle its lifecycle.

**Question 8.** What does `OVERFLOW` mean in a recursive watcher?  
**Answer:** Events may have been lost; rescan/reconcile state rather than just resetting the key.

**Question 9.** Why shouldn't symlinks be followed by default?  
**Answer:** They can escape `root`, create loops, and watch data outside the permitted scope.

**Question 10.** Directory `incoming` is deleted before processing its create event; is that a Java bug?  
**Answer:** Not necessarily. The event signals a past change while current state may differ; handle the race.

**Question 11.** Does `WatchService` retain event history after the JVM stops?  
**Answer:** No. It is not a durable journal; rescanning or another logging system is needed.

**Question 12.** Why shouldn't heavy file reading run directly on the event thread?  
**Answer:** It can slow the consumer, fill the queue, and cause `OVERFLOW`; offload to a bounded worker queue.

**Question 13.** Are two threads mutating the watcher's `HashMap` concurrently safe?  
**Answer:** Not without synchronization. A thread-safe `WatchService` does not make application state automatically thread-safe.

**Question 14.** Can events be guaranteed to arrive in exact order, exactly once, across all filesystems?  
**Answer:** No. Providers/OSes differ, and events can be coalesced, lost, or delayed; use reconciliation when completeness is required.

## 18. Conclusion and Official Java Documentation

**When watching a file tree with `WatchService`, registering `root` is only the starting point.** You must register **every existing directory**, while also managing **directories that appear while the program runs**. When `ENTRY_CREATE` is a directory, walk that entire subtree and scan actual state because files pre-existing registration do not re-emit events.

A standard event loop needs: take `WatchKey` via `take/poll`, look up directory from the map, iterate `key.pollEvents()`, handle `OVERFLOW`, call `key.reset()`, and prune invalid keys. For an accurate index, combine the watcher with initial scans, post-new-subtree reconciliation, and overflow/race reconciliation; always manage lifecycle, symlinks, permissions, and resource limits.

### Current Official Documentation

- [Oracle Java SE 17 — `WatchService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchService.html): queue, `take`/`poll`/`close`, `OVERFLOW`, platform limits.
- [Oracle Java SE 17 — `WatchKey`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchKey.html): `pollEvents`, `reset`, `cancel`, `isValid`, ready/signalled states.
- [Oracle Java SE 17 — `Path.register`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)): registering a directory with the service.
- [Oracle Java SE 17 — `Watchable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Watchable.html): re-registering the same watchable may reuse the key.
- [Oracle Java SE 17 — `WatchEvent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, `context`.
- [Oracle Java SE 17 — `Files.walkFileTree`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): traversal and visitor.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/): guide to `WatchService` and event processing loops.
