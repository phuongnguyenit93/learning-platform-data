# Resolving Event Context into Target Paths in WatchService (Java)

## 1. The Problem to Solve

When registering to watch an `inbox/` directory with Java NIO.2 `WatchService`, an application may receive `ENTRY_CREATE` for an entry named `report.csv`. However, `WatchEvent.context()` **is not an absolute path to the file**; rather, for the standard kinds `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`, it is **a `Path` relative to the registered directory**.

Correct handling:

~~~java
Path watchedDirectory = (Path) key.watchable();
Path relativeName = (Path) event.context();
Path changedEntry = watchedDirectory.resolve(relativeName);
~~~

This is **a snippet inside an event-processing loop**, not a standalone class. Casting is appropriate when the application knows `key` comes from a directory `Path` registration and `event` is one of the three standard kinds with a `Path` context. **Do not apply this blindly to `OVERFLOW`.**

Model:

~~~text
Registered: /project/inbox/
                   |
WatchKey.watchable() = /project/inbox/
                   |
WatchEvent.kind()   = ENTRY_CREATE
WatchEvent.context()= report.csv
                   |
                   v
(Path)key.watchable().resolve((Path)event.context())
                   |
                   v
           /project/inbox/report.csv
                   |
                   v
        Inspect, read, or update index
~~~

This formula is the core of the lesson. Simply calling `Path.of(event.context().toString()).toAbsolutePath()` may resolve the path against the **Java process's working directory**, not the directory being watched. If multiple directories are registered, two events with the same context name can still represent **two different files**.

### After This Lesson, You Should Be Able To

1. Understand `WatchService`, `WatchKey`, and `WatchEvent<?>`.
2. Obtain the base directory from `key.watchable()`, extract the `Path` context from the event, and `resolve`.
3. Properly handle the three kinds `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`.
4. Avoid casting `OVERFLOW` context to `Path`; know how to reconcile directories when events may be lost.
5. Distinguish `event.count()` from distinct file counts.
6. Use `pollEvents()` and `reset()` according to the `WatchKey` lifecycle.
7. Properly handle events from multiple directories and identically named files.
8. Understand why DELETE may leave only **the old name**, and CREATE/MODIFY may arrive before writing finishes.
9. Know that `WatchService` **does not automatically watch subdirectories**.
10. Have sensible policies for anomalous paths, symlinks, access permissions, lost events, and concurrent filesystem changes.
11. Distinguish integration tests using real events from unit tests creating simulated events.
12. Run standalone Java 17+ examples and verify stdout.

**Version:** `WatchService`, `WatchKey`, `WatchEvent`, `Path.register`, and `StandardWatchEventKinds` originated in **Java 7** and remain supported today. The illustrative programs use Java 17+ for `instanceof Path name` and `Files.writeString` (Java 11+). The context resolution mechanism is unchanged.

## 2. WatchService Delivers Events per Registration, Not Complete Files

One `WatchService` can contain multiple registrations:

~~~java
try (WatchService watcher =
             FileSystems.getDefault().newWatchService()) {
    WatchKey inboxKey = inbox.register(
            watcher,
            StandardWatchEventKinds.ENTRY_CREATE,
            StandardWatchEventKinds.ENTRY_DELETE,
            StandardWatchEventKinds.ENTRY_MODIFY);

    WatchKey key = watcher.take();
    for (WatchEvent<?> event : key.pollEvents()) {
        // Process events for the directory belonging to key.
    }
    key.reset();
}
~~~

This is an **illustrative snippet inside a method**, with `inbox` declared as a `Path`, `import java.nio.file.*`, and exception handling/declaration. For long-running programs, do not merely retrieve one `WatchKey` and exit; use a loop and an appropriate shutdown policy.

| Object | Meaning | Methods |
| --- | --- | --- |
| `WatchService` | Where registrations are monitored and signalled | `take()`, `poll()`, `poll(timeout,TimeUnit)`, `close()` |
| `WatchKey` | Token for **one registration**, identifying which directory has events | `watchable()`, `pollEvents()`, `reset()`, `isValid()`, `cancel()` |
| `WatchEvent<?>` | An event kind with context and observation count | `kind()`, `context()`, `count()` |
| `Path` | Object representing a file/directory path | `resolve()`, `normalize()`, `getFileName()` |

Flow:

~~~text
1. FileSystem.newWatchService()
2. watchedDir.register(watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY)
3. OS/provider detects direct entry change
4. watcher.take() or poll(...) retrieves signalled WatchKey
5. key.pollEvents() returns any available WatchEvent<?> items
6. Check kind; if OVERFLOW => flag rescan
7. For standard kinds => get Path context
8. (Path)key.watchable() + context => Full Path
9. Handle business logic by CREATE / MODIFY / DELETE
10. key.reset() => prepare to receive next signal
11. Close WatchService on stop
~~~

### What Is Watchable?

`WatchKey.watchable()` returns a `Watchable`, i.e., the registered object. With `Path.register` monitoring a standard directory, that object is a `Path`. Therefore you can cast:

~~~java
Path watchedDir = (Path) key.watchable();
~~~

If writing a framework working with `Watchable`s that are not guaranteed to be `Path`, check:

~~~java
if (!(key.watchable() instanceof Path watchedDir)) {
    // Do not treat as a Path directory.
}
~~~

When a directory is moved/renamed, the Javadoc does not guarantee the path returned by `watchable()` always still locates the directory as before; you must have a re-watching policy and handle invalid keys.

## 3. Contract on Context and Event Kind

For standard events:

| Kind | Context | Common Handling |
| --- | --- | --- |
| `ENTRY_CREATE` | **Relative `Path`** of newly created/moved-in entry | Resolve path, verify file type, optionally read after file completes |
| `ENTRY_DELETE` | **Relative `Path`** of deleted/moved-out entry | Resolve path to learn old name, update cache/index |
| `ENTRY_MODIFY` | **Relative `Path`** of modified entry | Resolve path, inspect new state, debounce/retry |
| `OVERFLOW` | Provider-defined `Object`, **may be null** | Do not resolve a specific file; **rescan/reconcile directory** |
| Provider-specific kind | Provider-dependent | Do not blindly apply the `Path` semantics of the three standard kinds |

Note the generics:

~~~java
WatchEvent.Kind<Path> createKind =
        StandardWatchEventKinds.ENTRY_CREATE;
WatchEvent.Kind<Object> overflowKind =
        StandardWatchEventKinds.OVERFLOW;
~~~

This is an illustrative snippet, not a standalone file. The three standard entry kinds use `Path`. `OVERFLOW` uses `Object`, so `event.context()` may be null or another type and **must not be cast to `Path` just because all events reside in the same `pollEvents()` list**.

### `event.count()` Is Not a File Count

One `WatchEvent` can represent multiple occurrences of the same kind/context, such as repeated `ENTRY_MODIFY`. If `count()==3`, it does not mean three different paths. One file can produce multiple MODIFY events; one or more events can also be coalesced. `WatchService` is not a complete log of all filesystem operations.

### `Path.resolve` Avoids String Concatenation

Correct:

~~~java
Path full = watchedDir.resolve(relativeName).normalize();
~~~

Not preferred:

~~~java
Path full = Path.of(watchedDir.toString()
        + "/" + relativeName.toString());
~~~

The second snippet concatenates separators manually as strings and is error-prone across environments/providers. `Path.resolve(Path)` honors the provider's path semantics. `normalize()` removes `.`/`..` segments lexically, yet **does not** resolve symbolic links or provide a security sandbox.

Sources: [WatchEvent Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/WatchEvent.html), [Path.register Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html), [StandardWatchEventKinds Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html).

## 4. Example 1 — Receiving a Real File Creation Event and Resolving Context

Create file `ContextPathDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class ContextPathDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-path-");
        Path file = root.resolve("hello.txt");

        try (WatchService watcher =
                     FileSystems.getDefault().newWatchService()) {
            root.register(watcher, ENTRY_CREATE);
            Files.writeString(
                    file, "data", StandardCharsets.UTF_8);

            WatchKey key = watcher.poll(5, TimeUnit.SECONDS);
            if (key == null) {
                throw new AssertionError(
                        "No event: environment does not support test");
            }

            boolean relative = false;
            boolean resolved = false;
            boolean knownDir = false;

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == ENTRY_CREATE
                        && event.context() instanceof Path name) {
                    Path directory = (Path) key.watchable();
                    relative |= !name.isAbsolute();
                    resolved |= directory.resolve(name).equals(file);
                    knownDir |= directory.equals(root);
                }
            }

            System.out.println("relativeContext=" + relative);
            System.out.println("rightDirectory=" + knownDir);
            System.out.println("resolvedMatches=" + resolved);
            System.out.println("resetValid=" + key.reset());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
~~~

Save UTF-8 source and run:

~~~bash
javac -encoding UTF-8 --release 17 ContextPathDemo.java
java ContextPathDemo
~~~

Verified stdout on the test filesystem:

~~~text
relativeContext=true
rightDirectory=true
resolvedMatches=true
resetValid=true
~~~

Walkthrough:

1. Create temporary directory and expected file `Path`, **without creating the file yet**.
2. Create `WatchService`, register `root` with `ENTRY_CREATE`.
3. **After registration**, call `Files.writeString` to generate the event.
4. `poll(5, TimeUnit.SECONDS)` has a timeout; if the OS does not emit an event, the test fails with a message rather than hanging indefinitely.
5. `kind()==ENTRY_CREATE` is checked before reading the `Path` context.
6. `key.watchable()` returns the registered `root`; `directory.resolve(name)` yields the created file's `Path`.
7. Checking booleans instead of printing random temporary paths makes stdout easy to verify.
8. `key.reset()` allows the key to receive new signals while the registration remains valid.
9. `try-with-resources` closes `WatchService`; `finally` cleans up the file/directory.

**Only claim PASS on tested environments.** `WatchService` has event detection/latency differences across providers. The five-second timeout is a test limit, not a Java guarantee that an event always arrives within five seconds.

## 5. Example 2 — Two Directories with the Same Filename: Must Use the Right WatchKey

Structure:

~~~text
temp/
├── a/
│   └── same.txt
└── b/
    └── same.txt
~~~

Both `ENTRY_CREATE` events may carry context `same.txt`. Looking at context alone, the application does not know whether the file belongs to `a` or `b`. `WatchKey` solves this problem.

Create `MultiDirectoryDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class MultiDirectoryDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-multi-");
        Path a = Files.createDirectory(root.resolve("a"));
        Path b = Files.createDirectory(root.resolve("b"));
        Path first = a.resolve("same.txt");
        Path second = b.resolve("same.txt");

        try (WatchService watcher =
                     FileSystems.getDefault().newWatchService()) {
            a.register(watcher, ENTRY_CREATE);
            b.register(watcher, ENTRY_CREATE);
            Files.createFile(first);
            Files.createFile(second);

            Set<Path> found = new HashSet<>();
            for (int i = 0; i < 2; i++) {
                WatchKey key = watcher.poll(5, TimeUnit.SECONDS);
                if (key == null) {
                    throw new AssertionError("Missing watch key");
                }

                Path dir = (Path) key.watchable();
                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == ENTRY_CREATE
                            && event.context() instanceof Path rel) {
                        found.add(dir.resolve(rel));
                    }
                }

                if (!key.reset()) {
                    throw new AssertionError("Invalid key");
                }
            }

            System.out.println("firstResolved=" +
                    found.contains(first));
            System.out.println("secondResolved=" +
                    found.contains(second));
            System.out.println("separateTargets=" +
                    !first.equals(second));
        } finally {
            Files.deleteIfExists(first);
            Files.deleteIfExists(second);
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MultiDirectoryDemo.java
java MultiDirectoryDemo
~~~

Stdout on test environment:

~~~text
firstResolved=true
secondResolved=true
separateTargets=true
~~~

Explanation: Even with identical context names, `key.watchable()` yields `a` or `b`, and `resolve` produces two distinct `Path`s. Using `HashSet<Path>` avoids depending on the order in which the OS returns `WatchKey`s. In real applications, `Map<WatchKey, Path>` can store additional registration info; this map must be updated when `key.reset()` returns false or a directory changes.

**Mistake:** Always using `root.resolve(event.context())` in this example would produce `root/same.txt`, not `root/a/same.txt` or `root/b/same.txt`. `root` is only the common parent directory, **not** the directory of the registration that just signalled.

## 6. Example 3 — `ENTRY_DELETE` Still Resolves a Path After the File Is Gone

When a file is deleted, context still supplies the **old name/location**. `Path` is not a handle keeping file content alive, so:

~~~java
Path removedPath = ((Path) key.watchable())
        .resolve((Path) event.context());
~~~

This is a snippet inside an `ENTRY_DELETE` handler and cannot run standalone. You can record the deleted name to update an index/cache, yet **do not** call `Files.readString(removedPath)` by default because the file may already be gone. If another process recreates the same name right afterward, `Files.exists(removedPath)` could be true while pointing to the new entry.

Create file `DeleteContextDemo.java`:

~~~java
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class DeleteContextDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-delete-");
        Path file = Files.createFile(root.resolve("gone.txt"));

        try (WatchService watcher =
                     FileSystems.getDefault().newWatchService()) {
            root.register(watcher, ENTRY_DELETE);
            Files.delete(file);

            WatchKey key = watcher.poll(5, TimeUnit.SECONDS);
            if (key == null) {
                throw new AssertionError("Missing delete event");
            }

            boolean matches = false;
            boolean pathStillExists = true;

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == ENTRY_DELETE
                        && event.context() instanceof Path rel) {
                    Path changed =
                            ((Path) key.watchable()).resolve(rel);
                    if (changed.equals(file)) {
                        matches = true;
                        pathStillExists = Files.exists(changed);
                    }
                }
            }

            System.out.println("deletePathMatches=" + matches);
            System.out.println("pathExistsAfterDelete=" +
                    pathStillExists);
            System.out.println("resetValid=" + key.reset());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 DeleteContextDemo.java
java DeleteContextDemo
~~~

Stdout in a fixture with no other process modifying the directory:

~~~text
deletePathMatches=true
pathExistsAfterDelete=false
resetValid=true
~~~

**Do not infer a rule that every ENTRY_DELETE must have `Files.exists(path)==false` when the consumer runs.** `WatchService` observes changes while the filesystem can keep changing, and `Files.exists` can also be false when existence cannot be determined due to I/O or permissions. Depending on the goal, update the index using managed data rather than reading the file at the deleted path.

## 7. Handle `OVERFLOW` Before Casting Context

`StandardWatchEventKinds.OVERFLOW` has type `WatchEvent.Kind<Object>`, not `Kind<Path>`. Its context may be null or implementation-defined. `OVERFLOW` signals that events may have been lost/discarded and the application needs to **reconcile directory state**, rather than handling a single filename.

Check pattern:

~~~java
for (WatchEvent<?> event : key.pollEvents()) {
    WatchEvent.Kind<?> kind = event.kind();

    if (kind == StandardWatchEventKinds.OVERFLOW) {
        // Mark directory as needing rescan.
        continue;
    }

    if (kind != StandardWatchEventKinds.ENTRY_CREATE
            && kind != StandardWatchEventKinds.ENTRY_DELETE
            && kind != StandardWatchEventKinds.ENTRY_MODIFY) {
        // Provider-specific kind: handle separately if understood.
        continue;
    }

    if (!(event.context() instanceof Path relative)) {
        // Null / not a Path => do not treat as filename.
        continue;
    }

    Path directory = (Path) key.watchable();
    Path full = directory.resolve(relative).normalize();
    // Apply policy and then process full according to kind.
}
~~~

This is an **illustrative snippet in an event loop**, not a complete class. Production code must not merely `continue` on `OVERFLOW` and forget to rescan: it must send the directory into a rescan mechanism comparing current files against saved state/index.

### 7.1. What OVERFLOW Does Not Tell You

- No exact list of all filenames whose events were lost.
- `event.count()` may exceed 1, yet **is not** a way to reconstruct skipped paths.
- Cannot guarantee the event feed forms a complete history like a database transaction log.
- If a large backlog builds up, shorten processing time in the event loop, offload heavy work to queues, and reconcile periodically as needed.

Sources: [WatchService Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/WatchService.html), [StandardWatchEventKinds Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html).

## 8. Example 4 — Unit Testing Safe Resolver and OVERFLOW

Do not try to create thousands of files to "guarantee" triggering a real overflow, because queue thresholds and event speeds depend on the provider. You can test the **logic** with simulated `WatchEvent`s; clearly note that this is a **unit test**, not real filesystem events.

Create `OverflowAndGuardDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import static java.nio.file.StandardWatchEventKinds.*;

public class OverflowAndGuardDemo {
    static final class FakeEvent<T> implements WatchEvent<T> {
        private final Kind<T> kind;
        private final T context;
        private final int count;

        FakeEvent(Kind<T> kind, T context, int count) {
            this.kind = kind;
            this.context = context;
            this.count = count;
        }

        public Kind<T> kind() { return kind; }
        public T context() { return context; }
        public int count() { return count; }
    }

    static Optional<Path> resolveKnownEntry(
            Path watchedDir, WatchEvent<?> event) {
        if (event.kind() == OVERFLOW) {
            return Optional.empty();
        }
        if (event.kind() != ENTRY_CREATE
                && event.kind() != ENTRY_DELETE
                && event.kind() != ENTRY_MODIFY) {
            return Optional.empty();
        }

        if (!(event.context() instanceof Path relative)
                || relative.isAbsolute()) {
            return Optional.empty();
        }

        Path base = watchedDir.toAbsolutePath().normalize();
        Path full = base.resolve(relative).normalize();
        if (!full.startsWith(base)) {
            return Optional.empty();
        }
        return Optional.of(full);
    }

    public static void main(String[] args) {
        Path directory =
                Path.of("inbox").toAbsolutePath().normalize();

        WatchEvent<Path> changed =
                new FakeEvent<>(
                        ENTRY_MODIFY, Path.of("report.txt"), 3);
        WatchEvent<Object> overflow =
                new FakeEvent<>(OVERFLOW, null, 2);
        WatchEvent<Path> escape =
                new FakeEvent<>(
                        ENTRY_CREATE, Path.of("..", "unsafe.txt"), 1);
        WatchEvent<Path> absolute =
                new FakeEvent<>(
                        ENTRY_CREATE, directory.resolve("oops"), 1);

        System.out.println("fileMatches=" +
                resolveKnownEntry(directory, changed)
                        .orElseThrow()
                        .equals(directory.resolve("report.txt")));
        System.out.println("repeatedCount=" + changed.count());
        System.out.println("overflowSkipped=" +
                resolveKnownEntry(directory, overflow).isEmpty());
        System.out.println("escapeSkipped=" +
                resolveKnownEntry(directory, escape).isEmpty());
        System.out.println("absoluteSkipped=" +
                resolveKnownEntry(directory, absolute).isEmpty());
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 OverflowAndGuardDemo.java
java OverflowAndGuardDemo
~~~

Stdout:

~~~text
fileMatches=true
repeatedCount=3
overflowSkipped=true
escapeSkipped=true
absoluteSkipped=true
~~~

Explanation:

1. `ENTRY_MODIFY` with context `report.txt` is resolved against the watched directory.
2. `count=3` represents the recorded/coalesced event count, **not** three files.
3. `OVERFLOW` is detected via kind before using context; result is empty.
4. Context `../unsafe.txt` is rejected after normalization because the `Path` escapes `base` **lexically**.
5. An absolute context is also rejected because the three standard entry kinds have relative contexts.
6. `Optional.empty()` is just the return value of the test helper. In production, distinguish the causes: **OVERFLOW requires rescan**, unknown kinds need provider-specific handling, and anomalous contexts need status reporting.

**Crucially:** Checking `full.startsWith(base)` is only a **path-representation check**, not complete protection against symbolic links/TOCTOU. A path `base/link/secret.txt` can point outside `base` via a symlink. If sensitive data needs protection, apply permission policies, filesystem target checks, appropriate no-follow APIs, and safe file-opening mechanisms in attacker-capable environments.

## 9. Example 5 — Testing Rescan Decision on OVERFLOW

Create `OverflowReconcileDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import static java.nio.file.StandardWatchEventKinds.*;

public class OverflowReconcileDemo {
    static final class OverflowEvent
            implements WatchEvent<Object> {
        public Kind<Object> kind() { return OVERFLOW; }
        public int count() { return 4; }
        public Object context() { return null; }
    }

    static String action(WatchEvent<?> e) {
        if (e.kind() == OVERFLOW) {
            return "RESCAN";
        }
        if (e.context() instanceof Path) {
            return "RESOLVE";
        }
        return "IGNORE";
    }

    public static void main(String[] args) {
        WatchEvent<?> e = new OverflowEvent();
        System.out.println("kind=" + e.kind().name());
        System.out.println("contextNull=" +
                (e.context() == null));
        System.out.println("action=" + action(e));
        System.out.println("lostEventsMayExist=" +
                (e.count() > 0));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 OverflowReconcileDemo.java
java OverflowReconcileDemo
~~~

Stdout:

~~~text
kind=OVERFLOW
contextNull=true
action=RESCAN
lostEventsMayExist=true
~~~

This is a **unit test with FakeEvent**, not an integration test triggering real event loss. `RESCAN` means re-scanning the directory using an API like `Files.newDirectoryStream` or `Files.list`, closing the resource, and reconciling state with the index/cache—not merely logging and continuing as if all changes were received.

## 10. `WatchKey.pollEvents()` and `reset()` Form a Lifecycle

The Javadoc describes keys being signalled/queued on changes; `pollEvents()` retrieves and removes pending events; `reset()` transitions the key back to ready state for future signalling. If a key is already signalled, additional events can accumulate without the key necessarily being queued again.

~~~java
while (running) {
    WatchKey key = watcher.take();

    for (WatchEvent<?> event : key.pollEvents()) {
        // Process event or send to business queue.
    }

    boolean valid = key.reset();
    if (!valid) {
        // Directory/registration is no longer valid.
    }
}
~~~

This is **a snippet inside a method** with `running`/`watcher` declared. Production code needs to handle `InterruptedException`, `ClosedWatchServiceException`, handler errors, and shutdown.

- **Do not forget reset.** Otherwise, the key may not be signalled/re-queued for subsequent changes as expected.
- **Do not reset too early** in multi-consumer systems if you want to ensure only one consumer handles the same registration at a time.
- If `reset()==false`, the registration is no longer valid; remove it from the map or decide to re-register.
- `WatchKey.watchable()` may still return the old object after registration invalidation, so it does not imply the directory is still accessible.
- `WatchService.close()` releases resources; waiting threads may receive `ClosedWatchServiceException` when the service closes.

### 10.1. Example 6 — Reset Across Two Rounds of File Creation

Create `ResetWatchKeyDemo.java`:

~~~java
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class ResetWatchKeyDemo {
    static boolean contains(WatchKey key, Path filename) {
        for (WatchEvent<?> e : key.pollEvents()) {
            if (e.kind() == ENTRY_CREATE
                    && filename.equals(e.context())) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-reset-");
        Path a = root.resolve("a.txt");
        Path b = root.resolve("b.txt");

        try (WatchService watcher =
                     FileSystems.getDefault().newWatchService()) {
            WatchKey registered =
                    root.register(watcher, ENTRY_CREATE);

            Files.createFile(a);
            WatchKey first =
                    watcher.poll(5, TimeUnit.SECONDS);
            if (first == null) {
                throw new AssertionError("first key absent");
            }

            boolean sawA = contains(first, Path.of("a.txt"));
            boolean valid = first.reset();

            Files.createFile(b);
            WatchKey second =
                    watcher.poll(5, TimeUnit.SECONDS);
            if (second == null) {
                throw new AssertionError("second key absent");
            }

            boolean sawB = contains(second, Path.of("b.txt"));
            boolean sameKey = second == registered;
            boolean validAgain = second.reset();

            System.out.println("firstEvent=" + sawA);
            System.out.println("firstReset=" + valid);
            System.out.println("secondEvent=" + sawB);
            System.out.println("sameKey=" + sameKey);
            System.out.println("secondReset=" + validAgain);
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ResetWatchKeyDemo.java
java ResetWatchKeyDemo
~~~

Verified stdout:

~~~text
firstEvent=true
firstReset=true
secondEvent=true
sameKey=true
secondReset=true
~~~

Takeaway: Reset **does not create a new key**; it restores the ability of a still-valid registration to receive signals. When handling multiple directories, keep a `WatchKey→Path`/metadata map or use `watchable` itself to identify the source directory.

## 11. WatchService Does Not Automatically Watch All Subdirectories

If only `root` is registered, `WatchService` reports changes to entries **directly under root** per contract. It does not automatically report every file in `root/sub/`. `sub` appearing can trigger `ENTRY_CREATE` on `root`, yet files like `sub/nested.txt` require a separate registration for `sub` to continue watching them.

To watch recursively, an application usually must:

1. Walk the initial tree and register each existing directory.
2. When an event signals creation of a new directory, verify it is actually a directory and register it.
3. Scan the new directory after registration to mitigate races when files are created before the watcher finishes registering.
4. Cancel/remove map entries when directories disappear or keys become invalid.
5. Handle symbolic links with a clear policy to avoid cycles or escaping root.
6. Rescan on `OVERFLOW`/event loss.

### 11.1. Example 7 — Registering `root` and `sub` Differently

Create `NestedWatchDemo.java`:

~~~java
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class NestedWatchDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-nested-");
        Path sub = root.resolve("sub");
        Path file = sub.resolve("nested.txt");

        try (WatchService watcher =
                     FileSystems.getDefault().newWatchService()) {
            root.register(watcher, ENTRY_CREATE);
            Files.createDirectory(sub);

            WatchKey key = watcher.poll(5, TimeUnit.SECONDS);
            if (key == null) {
                throw new AssertionError("missing root key");
            }

            boolean sawSubdir = false;
            boolean sawNestedFile = false;
            for (WatchEvent<?> e : key.pollEvents()) {
                sawSubdir |= e.kind() == ENTRY_CREATE
                        && Path.of("sub").equals(e.context());
                sawNestedFile |= e.kind() == ENTRY_CREATE
                        && Path.of("nested.txt").equals(e.context());
            }
            key.reset();

            Files.createFile(file);
            WatchKey extra =
                    watcher.poll(300, TimeUnit.MILLISECONDS);
            if (extra != null) {
                for (WatchEvent<?> e : extra.pollEvents()) {
                    sawNestedFile |=
                            Path.of("nested.txt").equals(e.context());
                }
                extra.reset();
            }

            System.out.println("sawSubdirectory=" + sawSubdir);
            System.out.println("sawNestedFile=" + sawNestedFile);

            WatchKey nested =
                    sub.register(watcher, ENTRY_CREATE);
            Path second = sub.resolve("direct.txt");
            Files.createFile(second);

            WatchKey nestedKey =
                    watcher.poll(5, TimeUnit.SECONDS);
            if (nestedKey == null) {
                throw new AssertionError("missing nested key");
            }

            boolean nestedRecognized = false;
            for (WatchEvent<?> e : nestedKey.pollEvents()) {
                nestedRecognized |= e.kind() == ENTRY_CREATE
                        && Path.of("direct.txt").equals(e.context())
                        && sub.equals(nestedKey.watchable());
            }
            nestedKey.reset();

            System.out.println("nestedRegisteredWorks=" +
                    nestedRecognized);
            Files.delete(second);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 NestedWatchDemo.java
java NestedWatchDemo
~~~

Stdout:

~~~text
sawSubdirectory=true
sawNestedFile=false
nestedRegisteredWorks=true
~~~

The program confirms the root watcher receives the creation of `sub`; it **does not automatically catch** the creation of `sub/nested.txt`. When `sub` is registered separately, creating `sub/direct.txt` is detected with `key.watchable()==sub`.

**Real-world limit:** Event timing depends on the OS; in real applications, between detecting a new directory and registering the subdir, files may already have appeared. Scan the subdir after registration and build reconciliation if high reliability is needed.

## 12. Example 8 — Why `context.toAbsolutePath()` Uses the Wrong Base

Suppose:

~~~text
watchedDir = /workspace/logs
context    = app.log
~~~

You need:

~~~java
Path full = watchedDir.resolve(context).normalize();
~~~

If you call `context.toAbsolutePath()` alone, the result is based on the program's current working directory, such as `/workspace/app.log`, rather than `/workspace/logs/app.log`.

Create `PathReconstructionDemo.java`:

~~~java
import java.nio.file.*;

public class PathReconstructionDemo {
    public static void main(String[] args) {
        Path dir = Path.of("workspace", "logs")
                .toAbsolutePath().normalize();
        Path context = Path.of("app.log");

        Path correct = dir.resolve(context).normalize();
        Path wrong = context.toAbsolutePath();

        System.out.println("contextRelative=" +
                !context.isAbsolute());
        System.out.println("baseIsDirectory=" +
                correct.getParent().equals(dir));
        System.out.println("fileName=" + correct.getFileName());
        System.out.println("relativeToDir=" +
                dir.relativize(correct));
        System.out.println("workingDirIsWrongBase=" +
                !wrong.equals(correct));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PathReconstructionDemo.java
java PathReconstructionDemo
~~~

Stdout:

~~~text
contextRelative=true
baseIsDirectory=true
fileName=app.log
relativeToDir=app.log
workingDirIsWrongBase=true
~~~

This is a **pure Path** example without a real `WatchService`. It clearly demonstrates how `resolve` and `toAbsolutePath` differ in their **base**. The conclusion applies directly when converting event contexts into target `Path`s.

## 13. Sample Event Handler for a Real Application

The loop below emphasizes **the right processing order**: take key, get directory, classify kind, check context, resolve path, then reset. The methods `handleCreate`, `handleModify`, `handleDelete`, and `reconcile` are **application-defined business methods**, so this is **not a standalone runnable program**.

~~~java
for (;;) {
    WatchKey key;
    try {
        key = watcher.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        break;
    } catch (ClosedWatchServiceException e) {
        break;
    }

    if (!(key.watchable() instanceof Path watchedDir)) {
        key.cancel();
        continue;
    }

    boolean rescan = false;

    for (WatchEvent<?> event : key.pollEvents()) {
        WatchEvent.Kind<?> kind = event.kind();

        if (kind == StandardWatchEventKinds.OVERFLOW) {
            rescan = true;
            continue;
        }

        if (kind != StandardWatchEventKinds.ENTRY_CREATE
                && kind != StandardWatchEventKinds.ENTRY_MODIFY
                && kind != StandardWatchEventKinds.ENTRY_DELETE) {
            continue;
        }

        if (!(event.context() instanceof Path relative)
                || relative.isAbsolute()) {
            rescan = true;
            continue;
        }

        Path full = watchedDir.resolve(relative).normalize();

        // Before accessing full, apply the application's root/permission/symlink
        // policies. normalize() is not a sandbox.
        if (kind == StandardWatchEventKinds.ENTRY_CREATE) {
            handleCreate(full);
        } else if (kind == StandardWatchEventKinds.ENTRY_MODIFY) {
            handleModify(full);
        } else {
            handleDelete(full);
        }
    }

    if (rescan) {
        reconcile(watchedDir);
    }

    if (!key.reset()) {
        // Registration invalidated; remove from map / re-register.
        break;
    }
}
~~~

### 13.1. What a Production Handler Still Needs to Add

- **Handling exceptions from handlers:** If `handleCreate` throws an error before reset, the key may remain in the signalled state. Use `try/finally`, coordinate retries, or record errors so the lifecycle stays intact.
- **No heavy work directly on the watcher thread:** Use a business-processing queue; prevent backlogs/OVERFLOW and decide the right time to reset.
- **Closing WatchService on shutdown:** Use `close()`, handle `ClosedWatchServiceException`/interrupt, and do not keep threads waiting forever.
- **Watching multiple roots:** Map keys to permissions/tenants/root configs so data is not mixed.
- **On OVERFLOW:** Rescan the directory against application state. Do not merely ignore it.
- **On MOVE/RENAME:** May appear as create/delete; do not assume a standard separate rename event.
- **When a new directory appears:** If recursive monitoring is needed, register and scan it.
- **When a file is incomplete:** Coordinate with the producer for completion signals, idempotent processing, and retries on transient I/O.
- **If the goal is backup/indexing:** `WatchService` should be a state-update trigger, not the sole source of truth.

## 14. When Does a File Exist, Finish Writing, or Count as a Regular File?

A resolved context **does not self-validate** the object to be opened. With `ENTRY_CREATE` or `ENTRY_MODIFY`, you can often check entry type:

~~~java
if (Files.isRegularFile(changedEntry)) {
    // Read according to format / producer coordination mechanism.
}
~~~

This is an illustrative snippet. `Files.isRegularFile` may follow symbolic links by default; if you do not want to follow links:

~~~java
if (Files.isRegularFile(
        changedEntry, LinkOption.NOFOLLOW_LINKS)) {
    // Check entry type without following symbolic links.
}
~~~

**Important limitations:**

- `Files.isRegularFile` may return false when attributes cannot be determined, not only when it is a directory.
- A file can disappear between check and open, or be replaced by a symbolic link (**TOCTOU**).
- `ENTRY_CREATE` does not guarantee writing finished; `ENTRY_MODIFY` does not guarantee the producer closed the stream.
- A file may change multiple times within processing intervals; events are only signals, so **work with current filesystem state**.
- On `ENTRY_DELETE`, do not attempt to call `readString` by default; update previously saved state.

### 14.1. Lexical Paths Are Not a Security Barrier

Some code checks:

~~~java
Path base = watchedDir.toAbsolutePath().normalize();
Path full = base.resolve(relative).normalize();
if (!full.startsWith(base)) {
    // Reject '..' escape syntactically.
}
~~~

This is only a **lexical escape** check. A symlink inside `base` can point outside `base`. When processing files created by untrusted users or processes, enforce root permissions, symlink policies, and provider-safe file-opening methods; not just `normalize()`, `startsWith()`, or `exists()`.

## 15. WatchService Limitations by Operating System and Filesystem

Current Javadoc highlights the following:

| Limitation | Impact | Mitigation |
| --- | --- | --- |
| Event reporting timing depends on OS/provider | Variable delays | Timeouts in tests, monitoring in production |
| One change can emit multiple MODIFY events | Duplicate processing | Debounce, idempotency |
| Events can be coalesced or dropped | No exactly-once log | Rescan/reconciliation |
| OVERFLOW on queue overload | Incomplete index/cache | Reconcile filesystem state |
| File may be incomplete when event arrives | Corrupted/partial reads | Producer completion protocol, retries |
| Very short-lived files may be missed | Insufficient for strict auditing | Periodic scanning / separate protocol |
| Watching network filesystems is not always reliable | Remote changes undetected | Test provider; polling/reconcile |
| Renaming/moving watched directory | WatchKey/watchable may have stale path | Check validity, re-register |
| Directory loses permissions or is deleted | `reset()` may return false | Remove registration or recover |
| Non-recursive | Misses files in subdirs | Register each subdir + scan |
| Event order varies across providers | Cannot infer transaction history | Rely on real state, not log assumptions |
| Symlinks/permissions | May escape business root | No-follow policy / secure access |

Do not write tests depending on exact error messages, CREATE/MODIFY event ordering outside the contract, or randomly generated temp paths. The examples print stable booleans/numbers; integration tests may still fail on providers that do not emit events within the timeout.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`event.context()` is already an absolute path." | For standard entry kinds, it is a relative `Path`. |
| "`context.toAbsolutePath()` gives the exact watched file." | May resolve against the wrong working directory; use `watchedDir.resolve(context)`. |
| "All WatchKeys point to the same directory." | WatchService holds multiple registrations; use each key's `watchable`. |
| "Two events with context `same.txt` refer to one file." | They may belong to two different directories. |
| "You can cast context to Path for every kind." | OVERFLOW has Object context, which may be null. |
| "OVERFLOW is a filename named OVERFLOW." | No; indicates possible event loss and requires rescanning. |
| "`count=3` means three files changed." | Count may coalesce multiple observations of the same event/context. |
| "ENTRY_DELETE has a file to read during processing." | The file may already be deleted/moved or the name reused. |
| "ENTRY_CREATE proves the producer finished writing." | No, the file may still be being written. |
| "ENTRY_MODIFY always emits one event per save." | Multiple or coalesced events may occur. |
| "One `pollEvents()` call contains only one event." | It can be a list of many events. |
| "No need for `reset()` after processing." | Reset is required for the signal/ready lifecycle. |
| "`reset()==false` still keeps watching normally." | The registration is no longer valid. |
| "Registering root creates a recursive watcher." | Subdirectories must be registered individually. |
| "Code running on Windows/Linux/macOS has identical event timing." | Provider-dependent. |
| "`Files.exists()` is a sufficient security check." | Races/permissions/symlinks still exist. |
| "`Path.normalize()` blocks all symlink escapes." | It is only lexical normalization. |
| "WatchService guarantees zero event loss." | OVERFLOW/omissions/timing depend on the provider. |
| "An event is a filesystem transaction commit." | It is only a notification, containing no consistent snapshot. |
| "WatchService prevents app backlog from slow processing." | The app must design its own queue/reconciliation. |

## 17. Implementation Checklist

1. Registered the correct `Path directory` with `WatchService`?
2. Kept the proper `WatchKey` or `Map<WatchKey, Path>`?
3. Checked `kind` before reading/casting context?
4. Handled `OVERFLOW` via rescan/reconciliation instead of resolving null?
5. Verified standard context is a `Path` and relative?
6. Used `key.watchable()` / the right registration directory when resolving?
7. Avoided using `context.toAbsolutePath()` as the target path?
8. Handled two directories containing the same filename?
9. Distinguished CREATE/MODIFY/DELETE regarding file existence/completeness?
10. Added idempotency/debounce/retry mechanisms if needed?
11. Handled `event.count()>1` without mistaking it for multiple paths?
12. Used `pollEvents()` to retrieve the full batch?
13. Reset the key and checked for invalidation?
14. Closed `WatchService` / defined shutdown?
15. Used timeouts in tests to avoid hanging forever?
16. Tested creating files **after** registration?
17. Tested real events across two directories with the same filename?
18. Tested DELETE when the file no longer exists?
19. Unit-tested OVERFLOW/null context clearly marked as simulated?
20. Tested that subdirs require separate registration for deep watching?
21. Protected symlinks/root/permissions according to your threat model?
22. Avoided calling `Files.isRegularFile` and trusting the file won't change immediately afterward?
23. Added reconciliation if files reside on a remote/network filesystem?
24. Noted core APIs are Java 7 and example syntax/features are Java 17+?
25. Tested on actual target OSes/FileStores before claiming cross-platform support?

## 18. Self-Check Questions

**1.** For an `ENTRY_CREATE` event, is `event.context()` an absolute path or a relative path?  
**Answer:** A `Path` relative to the registered directory.

**2.** Where do you obtain the event's directory?  
**Answer:** `key.watchable()` (registered as a `Path`) or a `WatchKey→Path` map.

**3.** Formula to construct the target file path?  
**Answer:** `watchedDir.resolve(relativeContext)` after checking kind/context.

**4.** Why can `context.toAbsolutePath()` be wrong?  
**Answer:** It can resolve against the working directory rather than the watched directory.

**5.** Two directories both have `same.txt`: how do you distinguish them?  
**Answer:** Get the base from each `WatchKey`; the two resolved paths differ.

**6.** Does `OVERFLOW` have a `Path` context?  
**Answer:** Never assume so; its type is `Object` and it may be null.

**7.** What should you do on `OVERFLOW`?  
**Answer:** Rescan/reconcile the directory because events may have been lost.

**8.** Does `event.count()==3` prove three different files changed?  
**Answer:** No; it may be an event of the same kind/context recorded multiple times.

**9.** Can `ENTRY_DELETE` resolve a `Path` even though the file was deleted?  
**Answer:** Yes; `Path` only represents the entry location and does not keep the file alive.

**10.** Does `ENTRY_CREATE` report that the file has finished writing?  
**Answer:** No; the producer may still be writing.

**11.** Does `pollEvents()` return one or multiple events?  
**Answer:** A list of pending events for the `WatchKey`.

**12.** What must be called after processing?  
**Answer:** `key.reset()` and checking valid status.

**13.** What does `reset()==false` mean?  
**Answer:** The registration is no longer valid; handle its lifecycle.

**14.** Does `WatchService` automatically watch `root/sub/` when only `root` is registered?  
**Answer:** No; subdirectories must be registered separately.

**15.** Should tests use `take()` to wait indefinitely?  
**Answer:** For integration tests, use `poll(timeout, TimeUnit)` to enforce a deadline.

**16.** Does `normalize()` prevent symlinks from pointing outside root?  
**Answer:** No; that is a lexical operation.

**17.** Why must unfamiliar event kinds be handled?  
**Answer:** Providers may define custom events whose contexts have different types.

**18.** Does `WatchService` retain a complete, lossless event history?  
**Answer:** No; `OVERFLOW` and platform dependencies can cause lost/coalesced events.

**19.** Is `Files.isRegularFile` needed before processing a file?  
**Answer:** Depends on business logic, though the check can still race and a false result does not prove it is a directory.

**20.** What is the key takeaway of the entire lesson?  
**Answer:** Obtain the **right watched directory** from `WatchKey`, resolve the **relative event context**, classify `OVERFLOW` before casting, and manage the `WatchKey` lifecycle properly.

## 19. Official Sources

- [Oracle Java SE 26 — WatchEvent](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/WatchEvent.html): contract for `context()`, `kind()`, `count()`.
- [Oracle Java SE 26 — WatchKey](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/WatchKey.html): `watchable`, `pollEvents`, `reset`, state machine.
- [Oracle Java SE 26 — WatchService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/WatchService.html): event loop, overflow, and platform dependencies.
- [Oracle Java SE 26 — StandardWatchEventKinds](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): standard entry kinds and OVERFLOW.
- [Oracle Java SE 26 — Path.register](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): directory registration and relative context.
- [Oracle Java SE 26 — Path.resolve/normalize](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): resolving context and lexical normalization.
- [Oracle Java SE 26 — FileSystem.newWatchService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystem.html): creating a watcher per provider.
- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `Files.isRegularFile`, `exists`, `newDirectoryStream`, `list`, `readAttributes`.
- [Oracle Java SE 26 — ClosedWatchServiceException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/ClosedWatchServiceException.html): closed service.
- [Oracle Java SE 26 — LinkOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html): NOFOLLOW_LINKS policy.
- [Oracle Java SE 17 — WatchEvent](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchEvent.html): reference for the examples' JDK target.
- [Oracle Java SE 7 — WatchService](https://docs.oracle.com/javase/7/docs/api/java/nio/file/WatchService.html): Java 7 origin; use the current API for new applications.

**Remember:** `event.context()` for ENTRY_CREATE/ENTRY_DELETE/ENTRY_MODIFY is a **relative Path**, not a full path. Get the **right directory from `key.watchable()`**, combine with `resolve()`, handle OVERFLOW before casting, and call `key.reset()`. Receiving an event does not prove the file still exists, finished writing, or that every event arrived; inspect the filesystem and manage reconciliation according to business requirements.
