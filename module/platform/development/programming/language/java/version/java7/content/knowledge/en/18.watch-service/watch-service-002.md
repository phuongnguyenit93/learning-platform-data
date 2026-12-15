# Java 7 — WatchService: `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`

## Lesson Objectives

When an application needs to react to **files being created, deleted, or modified in a directory**, Java NIO.2 provides `WatchService` and three standard event kinds:

- `StandardWatchEventKinds.ENTRY_CREATE` — a **directory entry** is created or moved into the watched directory.
- `StandardWatchEventKinds.ENTRY_DELETE` — a directory entry is deleted or moved out of the watched directory.
- `StandardWatchEventKinds.ENTRY_MODIFY` — an entry in the watched directory is observed as modified.

`WatchService`, `WatchKey`, `WatchEvent`, and `StandardWatchEventKinds` have existed since **Java 7** and remain the current API in Java 17+. You use them to refresh file lists, signal new data, or trigger synchronization or inventory checks, **but `WatchService` must not be treated as a complete, exactly-once event log or transaction log**.

After this lesson, you will:

1. Accurately distinguish the three `ENTRY_*` events from `OVERFLOW`.
2. Know how to **register a directory before changes occur**, selecting the three event kinds via `Path.register(...)`.
3. Understand the `WatchService` → `WatchKey` → `WatchEvent` flow, *ready/signalled* key states, `pollEvents()`, and `reset()`.
4. Retrieve `event.kind()`, `event.count()`, and `event.context()`, and compose `watchedDir.resolve(relativePath)` properly.
5. Grasp the principle of events for **entries in a registered directory**, without assuming automatic watching of all subdirectories.
6. Understand that rename/move may manifest as create/delete, and there is no standard `ENTRY_RENAME` event.
7. Avoid assuming every write produces exactly one `ENTRY_MODIFY`, or that a rapid create–modify–delete sequence always generates all three events.
8. Handle `OVERFLOW`, key invalidation, watcher closing, timeouts, and thread interruption.
9. Know why a file with `ENTRY_MODIFY` is not necessarily finished writing and why a file cannot always be read after `ENTRY_DELETE`.
10. Design watchers resilient to coalescing, event loss, differing backends, network filesystems, and file-system races.
11. Run six complete Java 17+ programs demonstrating event kind declarations, key lifecycle, event observation, single-level scope, synthetic events, and closing the watcher.
12. Write tests that check the **API contract** properly, avoiding non-portable assertions on event count, order, or timing.

**Scope:** This lesson focuses on the three events in `StandardWatchEventKinds` and their proper use with `WatchService`. `OVERFLOW`, key lifecycle, and platform pitfalls are essential knowledge for using those three events accurately. All APIs presented are **currently in use**; Java 9+/11+ utilities used in examples are explicitly noted.

## 1. The Right Mindset: Watch a Directory, Not an "Immutable File"

Suppose we have this tree:

```text
workspace/
  inbox/
    first.txt
    reports/
      summary.csv
```

If you register the `inbox` directory with `WatchService`:

```java
WatchKey key = inbox.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_DELETE,
        StandardWatchEventKinds.ENTRY_MODIFY);
```

this is an **illustrative snippet** requiring `inbox` to be a directory `Path` and `watcher` to be a valid `WatchService`. When an entry directly under `inbox` changes, the watcher may be notified.

Example events might look like:

```text
inbox/new.txt     created        -> ENTRY_CREATE, context new.txt
inbox/first.txt   deleted        -> ENTRY_DELETE, context first.txt
inbox/first.txt   modified       -> ENTRY_MODIFY, context first.txt
inbox/reports     created        -> ENTRY_CREATE, context reports
```

**Do not infer** that registering `inbox` automatically watches `inbox/reports/summary.csv`. Under the standard `Path.register` model, `WatchService` monitors **entries in the registered directory**. To monitor changes directly **inside `reports`**, you generally must **register the `reports` directory itself**.

### 1.1. An Event Is a Notification, Not a File Snapshot

`WatchEvent` describes that a kind of change **was observed**, typically with a context that is the relative entry name. The event **does not contain file contents**, does not provide a transaction ID for the modification, and does not guarantee that the entry still exists when your code processes it.

For example:

```text
10:00:00.000  producer creates result.txt
10:00:00.003  producer writes bytes
10:00:00.006  producer deletes result.txt
10:00:00.200  consumer processes event
```

By the time the consumer receives `ENTRY_CREATE`, the file may already have been deleted. This is not a logic bug in `WatchService`; a watcher is a **change-notification** tool, not a lock on filesystem state at the moment of the event.

### 1.2. "New File" and "New Entry" Are Different

`ENTRY_CREATE` can appear when a **new file or directory is created**, or when an entry is **renamed/moved into** the watched directory. It does not guarantee the file did not previously exist elsewhere, does not mean the file is finished, and is not a certificate of permanent identity.

Similarly, `ENTRY_DELETE` indicates an entry was deleted or **moved/renamed out of** the watched directory. It does not guarantee the data is permanently destroyed; the file could have been moved to another directory or still exist in a backup.

`ENTRY_MODIFY` indicates an entry was observed as changed. It does not itself tell you *which metadata fields*, *how many bytes*, or *whether writing is finished*.

## 2. The Three Event Kinds: Exact Definitions

The three constants are defined in `java.nio.file.StandardWatchEventKinds`:

| Event kind | Context type | When a directory is registered for the event | `count()` |
| --- | --- | --- | --- |
| `ENTRY_CREATE` | `Path` | Observed entry **created or renamed/moved into** the directory | **Always 1** for a WatchEvent of this kind |
| `ENTRY_DELETE` | `Path` | Observed entry **deleted or renamed/moved out of** the directory | **Always 1** for a WatchEvent of this kind |
| `ENTRY_MODIFY` | `Path` | Observed directory entry **modified** | May be **1 or greater** |

In practice, the **number of event objects and delivery timing** differ across systems. For `ENTRY_MODIFY`, an implementation may coalesce multiple modification signals with the same kind/context, so `count()` can exceed 1. On some providers, a single save operation may emit multiple modify events; on others, perhaps just one.

**Do not infer** that `ENTRY_CREATE` or `ENTRY_DELETE` "only happens once per file in its lifetime" from the `count()==1` rule. This rule refers to **the count value of an individual WatchEvent object**. A path can be created–deleted–created many times over time, and notifications can be lost if the system is overloaded.

### 2.1. `ENTRY_CREATE` — When a New Entry Appears in the Directory

Common situations:

- `Files.createFile(dir.resolve("new.txt"))`.
- `Files.createDirectory(dir.resolve("new-dir"))`.
- A process moves/renames an entry **into** the directory.
- An editor writes a temporary file and renames it into the directory.

What is **not promised**:

- That the file has finished being written, been closed, or reached its final size.
- That no subsequent `ENTRY_MODIFY` will follow.
- That a very fast write or short-lived entry is always detected.
- That events are received in a uniform order across all OSes/filesystems.

**Application:** Updating a UI file list, flagging an entry for inspection, or starting a processing workflow that includes waiting for file readiness.

### 2.2. `ENTRY_DELETE` — When an Entry Leaves the Directory

Situations:

- `Files.delete(dir.resolve("old.txt"))`.
- An entry is renamed out of the watched directory.
- Another program deletes/moves the file.

**Do not infer**:

- That data has been erased from all backups/snapshots.
- That a file with the same name cannot be recreated immediately afterward.
- That the consumer can read the deleted file's content.
- That there is a separate rename event carrying oldPath/newPath.

**Application:** Removing an entry from a cached list, marking an index for re-verification, revoking path-based state—while keeping a reconciliation step when correctness matters.

### 2.3. `ENTRY_MODIFY` — When an Entry Changes

Operations that may trigger notifications depending on the provider:

- Writing, appending, or truncating file contents.
- Changing certain filesystem attributes if the provider considers them a modification event.
- Save/rename coordination steps by editors or sync tools.

**Broad semantics, not "write completed":**

- A single write may produce **multiple** modify notifications.
- An event can have `count() > 1` due to repetition/coalescing.
- An event may be received by the consumer while the producer **still holds the file open**.
- There is no payload indicating which bytes changed.
- Metadata changes may behave differently across OSes/providers.

**Application:** Marking a file "dirty", debouncing/throttling processing, waiting for the producer to publish according to an agreed protocol, or re-checking current state.

## 3. `OVERFLOW` Is Not a Fourth File-Edit Type

`StandardWatchEventKinds.OVERFLOW` is a **special event**: some notifications may have been discarded or could no longer be retained in the queue.

| Property | Three `ENTRY_*` | `OVERFLOW` |
| --- | --- | --- |
| Meaning | Entry created, deleted, or modified | Events may have been lost/discarded |
| Generic `Kind` | `WatchEvent.Kind<Path>` | `WatchEvent.Kind<Object>` |
| Context | Relative `Path` to the entry | Implementation-specific, **may be null** |
| Count | Create/Delete = 1, Modify ≥1 | May be >1 |
| Explicit register needed? | Yes, register desired kinds | **No need to register OVERFLOW** to receive it |
| Common handling | Verify entry and update state | **Rescan/reconcile** the application-managed directory |

Handling example:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        scheduleFullRescan(watchedDir);
        continue;
    }
    Path child = (Path) event.context();
    Path fullPath = watchedDir.resolve(child);
    // Verify current state before acting.
}
```

This is an **illustrative snippet**; you must define `key`, `watchedDir`, and `scheduleFullRescan` for your system. It demonstrates **checking OVERFLOW before casting context**: do not cast every `WatchEvent<?>.context()` to `Path` because `OVERFLOW` may have a null context.

**Recovery rule:** `OVERFLOW` does not tell you which specific files lost events, so you cannot just handle one specific filename and assume everything is in sync. You must rescan the directory's listing/state and reconcile with internal state.

## 4. Registering a Directory with WatchService

Basic initialization sequence:

```java
Path dir = Path.of("watched");
WatchService watcher = dir.getFileSystem().newWatchService();
WatchKey key = dir.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_DELETE,
        StandardWatchEventKinds.ENTRY_MODIFY);
```

This is an **illustrative snippet**: the `watched` directory must already exist and be registrable; you must import `Path`, `WatchService`, `WatchKey`, `StandardWatchEventKinds`, and handle `IOException`. `Path.of` was introduced in **Java 11**; if compiling strictly for Java 7, use `Paths.get(...)`.

### 4.1. What Do the Steps Mean?

1. `Path dir` identifies a **directory** you have permission to watch.
2. `dir.getFileSystem().newWatchService()` creates a watch service belonging to that filesystem/provider.
3. `dir.register(watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY)` asks the provider to monitor the listed entry events.
4. `register` returns a `WatchKey` representing the registration.
5. The consumer retrieves **signalled WatchKeys**, not individual WatchEvents directly from `WatchService`.
6. `key.pollEvents()` returns the events accumulated for that key.
7. After processing events, **`key.reset()`** allows the key to return to ready state / be queued again.

### 4.2. Why Register **Before** the Producer Creates Files?

`WatchService` is not a past-history replay machine. If you do:

```java
Files.createFile(dir.resolve("already.txt"));
dir.register(watcher, StandardWatchEventKinds.ENTRY_CREATE);
```

there is **no guarantee** the watcher will emit an event for the file that existed prior to registration.

If the application needs to know both existing files and future changes:

- Obtain a baseline by **listing/querying directory state** as needed.
- Register the watcher early enough.
- Define how to **reconcile** the gap between snapshot and registration to avoid misses or duplicate processing.
- Design **idempotent** logic because startup/rescan may see the same entry more than once.

There is no single Java NIO.2 operation that creates an **atomic snapshot while simultaneously registering a watcher** across all filesystems.

### 4.3. Registering a Directory vs. Registering a Regular File

The default provider's `Path.register` is designed to watch **entries of an existing directory**. Do not assume passing a `Path` to a regular file to `register` turns it into "watching only that file's contents." The provider may reject it with `NotDirectoryException` or an appropriate `IOException`.

If you only care about a single file `important.txt`, register **the directory containing it**, then filter the corresponding `event.context()` values.

### 4.4. Event Kinds Have No Dedicated Rename

`StandardWatchEventKinds` has three `ENTRY_*` kinds and `OVERFLOW`. There is no standard `ENTRY_RENAME` in Java NIO.2. When an application needs to know a rename operation involving `oldPath` and `newPath`, sometimes only delete/create appear across two directories; there is no standard correlation ID guaranteeing two events belong to the same operation.

To track moves/renames **accurately for business logic**, you need a protocol or metadata/versioning outside the watcher, rather than guessing from timestamps or spacing between two events.

## 5. Program A — Listing Event Kinds and Generic Contexts

Start with an example **independent of file-system notifications**, so stdout is deterministic on Java 17+.

Save **`WatchKindsDemo.java`**:

```java
import java.nio.file.*;

public final class WatchKindsDemo {
    public static void main(String[] args) {
        WatchEvent.Kind<?>[] kinds = {
            StandardWatchEventKinds.ENTRY_CREATE,
            StandardWatchEventKinds.ENTRY_DELETE,
            StandardWatchEventKinds.ENTRY_MODIFY,
            StandardWatchEventKinds.OVERFLOW
        };

        for (WatchEvent.Kind<?> kind : kinds) {
            System.out.println(
                    kind.name() + " type=" + kind.type().getSimpleName());
        }

        System.out.println("allEntryKindsArePath=" + (
            StandardWatchEventKinds.ENTRY_CREATE.type() == Path.class &&
            StandardWatchEventKinds.ENTRY_DELETE.type() == Path.class &&
            StandardWatchEventKinds.ENTRY_MODIFY.type() == Path.class));
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 WatchKindsDemo.java
java WatchKindsDemo
```

**Verified stdout:**

```text
ENTRY_CREATE type=Path
ENTRY_DELETE type=Path
ENTRY_MODIFY type=Path
OVERFLOW type=Object
allEntryKindsArePath=true
```

### 5.1. Key Takeaway from Generics

The three `ENTRY_*` constants have type `WatchEvent.Kind<Path>`. `OVERFLOW` has type `WatchEvent.Kind<Object>`. Therefore, in a real event loop, use `WatchEvent<?>` to iterate over all events and **check the kind before handling context**.

For example:

```java
WatchEvent.Kind<?> kind = event.kind();

if (kind == StandardWatchEventKinds.OVERFLOW) {
    // Rescan; context may be null.
} else if (kind == StandardWatchEventKinds.ENTRY_CREATE) {
    Path relative = (Path) event.context();
    // New entry in the registered directory.
}
```

This is an illustrative snippet; `event` must be `WatchEvent<?>` with appropriate imports. Casting `(Path)` is valid for `ENTRY_*` event kinds by contract, though the application must still handle providers with extended kinds, exceptions, or changed file state.

## 6. WatchKey: Ready, Signalled, Queued, and Reset

`WatchKey` is not a "single event"; it is a **token representing a registration** with a WatchService.

Typical progression:

```text
watch key created → READY
        |
        | provider observes a registered change
        v
SIGNALLED + queued into WatchService
        |
        | consumer calls take()/poll()
        v
consumer gets WatchKey, reads key.pollEvents()
        |
        | consumer finishes processing
        v
key.reset()
        |
        +--> valid key and no remaining events: READY
        +--> valid key and remaining events: may be re-queued
        +--> invalid key: reset() returns false
```

A **signalled** key can accumulate additional events, **not queue an extra key copy per event**. Thus, if you call `watcher.take()` and `key.pollEvents()` while **forgetting `key.reset()`**, the application may process one batch and then fail to receive the key again as expected.

### 6.1. Basic WatchService API

| API | Behavior |
| --- | --- |
| `watcher.poll()` | Retrieves key immediately if present; does not wait, may return `null` |
| `watcher.poll(timeout, TimeUnit.MILLISECONDS)` | Waits up to the requested timeout, may return `null` |
| `watcher.take()` | Waits until a key is available, thread is interrupted, or watcher is closed |
| `watcher.close()` | Closes the service, invalidates keys; wakes waiting consumers with `ClosedWatchServiceException` |

Do not use `Thread.sleep(1000)` followed by `poll` as a reliable synchronization mechanism; if bounded waiting is needed, `poll(timeout, unit)` expresses the intent clearly. For continuous tasks, `take()` makes sense, provided there is a way to stop the watcher, handle interruption, and close resources.

### 6.2. Basic WatchKey API

| API | Role |
| --- | --- |
| `key.pollEvents()` | Retrieves and removes accumulated events from the key |
| `key.reset()` | Transitions key back to ready or re-queues it; returns validity boolean |
| `key.isValid()` | Checks whether the registration is valid at the time of the call |
| `key.cancel()` | Cancels the registration |
| `key.watchable()` | Retrieves the registered `Watchable`, usually a directory `Path` |

`key.watchable()` may still return the original `Path` object **even after the key becomes invalid**. If a directory was moved/renamed, a `Path` obtained from `watchable()` does not prove its current location remains the same.

### 6.3. Reset After Finishing Processing, Not Prematurely

When multiple threads share a watcher, `WatchService` is designed to support multi-consumer use, yet the application should ensure **only one consumer processes a key at a time**, and only reset after that key's events have been processed. Resetting prematurely can cause the same registration to be processed concurrently, introducing races in application caches/indexes.

For heavy pipelines, work can be queued to an executor, provided reset ordering, backpressure, and exception handling are clearly designed.

## 7. Program B — WatchKey Lifecycle and Closing the Service

Save **`RegistrationLifecycleDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.*;

public final class RegistrationLifecycleDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("watch-registration-");

        try (WatchService watcher =
                     root.getFileSystem().newWatchService()) {
            WatchKey key = root.register(
                    watcher,
                    StandardWatchEventKinds.ENTRY_CREATE,
                    StandardWatchEventKinds.ENTRY_DELETE,
                    StandardWatchEventKinds.ENTRY_MODIFY);

            System.out.println("keyValidInitially=" + key.isValid());
            System.out.println("watchableIsRoot=" +
                    key.watchable().equals(root));
            System.out.println("pollInitiallyNull=" +
                    (watcher.poll() == null));
            System.out.println("keyResetValid=" + key.reset());

            key.cancel();
            System.out.println("keyInvalidAfterCancel=" +
                    !key.isValid());
            System.out.println("resetInvalidKey=" + key.reset());

            watcher.close();
            try {
                watcher.poll();
                System.out.println("closedPollThrows=false");
            } catch (ClosedWatchServiceException expected) {
                System.out.println("closedPollThrows=true");
            }
        } finally {
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RegistrationLifecycleDemo.java
java RegistrationLifecycleDemo
```

**Verified stdout:**

```text
keyValidInitially=true
watchableIsRoot=true
pollInitiallyNull=true
keyResetValid=true
keyInvalidAfterCancel=true
resetInvalidKey=false
closedPollThrows=true
```

### 7.1. Step-by-Step Explanation

- `newWatchService` creates a watcher for `root`'s filesystem.
- `root.register` returns a key, initially `isValid()==true`.
- `key.watchable()` returns the registered directory itself in this test.
- No entry operations were performed before calling `poll()`, so in the test environment the queue is empty and returns `null`.
- `reset()` on a valid key in ready state keeps it valid and returns true.
- `key.cancel()` cancels the registration; `isValid()` becomes false.
- `reset()` on an invalid key does not make it valid again and returns false.
- `watcher.close()` closes the watcher. Calling `watcher.poll()` afterward throws `ClosedWatchServiceException`.
- Because try-with-resources is used, the watcher is closed again on block exit; calling `close` again is safe per the API. **In production, try-with-resources or an explicit shutdown path is usually sufficient; the explicit `close` in this example serves to demonstrate the exception.**

This tests key lifecycle on a temporary directory without relying on event notification timing.

## 8. `WatchEvent`: `kind`, `context`, and `count`

For a typical event:

```java
WatchEvent.Kind<?> kind = event.kind();
Object context = event.context();
int count = event.count();
```

Note:

- `kind()` indicates `ENTRY_CREATE`/`ENTRY_DELETE`/`ENTRY_MODIFY`/`OVERFLOW` or a provider-defined extended kind.
- `context()` for the three standard kinds is a **relative `Path`** from the registered directory to the affected entry, not a complete absolute path.
- `count()` indicates how many times an event of the same kind/context was counted under coalescing. `ENTRY_CREATE` and `ENTRY_DELETE` have `count=1`; `ENTRY_MODIFY` may be greater than 1.
- `OVERFLOW` has an implementation-specific context that may be null. Check separately before casting.

### 8.1. Composing the Path Properly

Suppose `watchedDir` is:

```text
/tmp/inbox/
```

and the event context is:

```text
new.txt
```

the path to the entry at handling time can be built with:

```java
Path relative = (Path) event.context();
Path absolute = watchedDir.resolve(relative);
```

This is an **illustrative snippet**; `event` must be one of the three `ENTRY_*` kinds with a `Path` context, and `watchedDir` must be the directory corresponding to the **returned WatchKey**, not a directory taken from elsewhere.

**Do not use `Paths.get(event.context().toString())` assuming it is an absolute path**: the relative context is meaningful only relative to the watched directory.

### 8.2. One WatchService Can Manage Multiple Directories

When registering multiple directories with the same watcher, you need to know **which key belongs to which directory**:

```java
Map<WatchKey, Path> directories = new HashMap<>();
WatchKey a = firstDir.register(watcher, ENTRY_CREATE);
WatchKey b = secondDir.register(watcher, ENTRY_CREATE);
directories.put(a, firstDir);
directories.put(b, secondDir);
```

This is an **illustrative snippet** requiring imports for `Map`, `HashMap`, and a static import for `ENTRY_CREATE` (or fully qualified name). When processing a `WatchKey`, look up `directories.get(key)` and resolve the context, rather than always resolving every event against a fixed root.

`key.watchable()` is usually the registered directory `Path`, but an explicit map helps manage resources, registration lists, and policies when a key becomes invalid.

### 8.3. Do Not Access Disappeared Files Without Error Handling

`ENTRY_DELETE` can arrive after the entry has already been deleted. Calling:

```java
Files.readString(absolute);
```

may throw `NoSuchFileException`. This is an **illustrative snippet**; `Files.readString` appeared in Java 11. On `ENTRY_DELETE`, many applications only need to update caches/indexes and reconcile state rather than trying to read lost content.

For `ENTRY_CREATE` and `ENTRY_MODIFY`, a file can also disappear or still be written; always have handling paths for `IOException` and races.

## 9. Program C — Watching Create, Modify, and Delete on a Temporary File

This is a demo that **touches the real filesystem**. It registers the watcher **before** the operations, creates a file, appends to it, deletes it, and uses polling with a **3-second deadline** to collect events. Event counts and order are not assumed identical across all providers.

Save file **`EntryEventsDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;

import static java.nio.file.StandardWatchEventKinds.*;

public final class EntryEventsDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        Path root = Files.createTempDirectory("watch-events-");
        Path file = root.resolve("data.txt");

        int creates = 0;
        int deletes = 0;
        int modifies = 0;
        int overflows = 0;
        int modifyEventCount = 0;

        try (WatchService watcher =
                     root.getFileSystem().newWatchService()) {
            WatchKey registration = root.register(
                    watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);

            Files.writeString(file, "a", StandardCharsets.UTF_8);
            Files.writeString(file, "b", StandardCharsets.UTF_8,
                    StandardOpenOption.APPEND);
            Files.delete(file);

            long deadline =
                    System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

            while (System.nanoTime() < deadline) {
                WatchKey key =
                        watcher.poll(150, TimeUnit.MILLISECONDS);
                if (key == null) continue;

                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == OVERFLOW) {
                        overflows++;
                        continue;
                    }

                    Object context = event.context();
                    if (!(context instanceof Path)) continue;
                    Path relative = (Path) context;
                    Path absolute =
                            ((Path) key.watchable()).resolve(relative);

                    if (!absolute.equals(file)) continue;

                    if (event.kind() == ENTRY_CREATE) {
                        creates++;
                    } else if (event.kind() == ENTRY_DELETE) {
                        deletes++;
                    } else if (event.kind() == ENTRY_MODIFY) {
                        modifies++;
                        modifyEventCount += event.count();
                    }
                }

                if (!key.reset()) break;
                if (creates > 0 && deletes > 0 && modifies > 0) break;
            }

            System.out.println("actionsPerformed=true");
            System.out.println("createObserved=" + (creates > 0));
            System.out.println("deleteObserved=" + (deletes > 0));
            System.out.println("modifyObserved=" + (modifies > 0));
            System.out.println("modifyEventCountAtLeastOne=" +
                    (modifyEventCount >= 1));
            System.out.println("overflowObserved=" + (overflows > 0));
            System.out.println("registrationStillValid=" +
                    registration.isValid());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 EntryEventsDemo.java
java EntryEventsDemo
```

**Observed stdout on Windows/JDK across two test runs:**

```text
actionsPerformed=true
createObserved=true
deleteObserved=true
modifyObserved=true
modifyEventCountAtLeastOne=true
overflowObserved=false
registrationStillValid=true
```

**Important:** The lines `createObserved`, `deleteObserved`, `modifyObserved`, and `overflowObserved` are **observed results in the test environment**, not a stdout guarantee for every OS, filesystem, timing, volume, or network mount. Very rapid events can be coalesced or missed. If `modifyObserved=false` on another environment, first check the provider, scheduling, and polling timeout; do not conclude that `WatchService` lacks an `ENTRY_MODIFY` API.

### 9.1. Why Is `Files.writeString` Valid in This Example?

`Files.writeString` is a utility introduced in **Java 11**, allowed because the code compiles with `--release 17`. The core `ENTRY_*`, `WatchService`, `WatchKey`, and `WatchEvent` are **Java 7** APIs and remain current.

If compiling strictly for Java 7 is required, you can use `Files.write` with a byte array/`StandardOpenOption.APPEND` or corresponding stream APIs. The lesson objective does not change.

### 9.2. Why Doesn't the Program Print Every Event Line by Line?

The same save or append operation can emit multiple `ENTRY_MODIFY` events, the number of coalesced events can vary, and ordering/latency depend on the provider. The program aggregates booleans to show **which kinds were observed** within the test window, rather than presenting an absolute "create → modify → delete" order that the Java API does not promise on every platform.

### 9.3. `WatchKey.reset()` Is Mandatory in a Real Loop

Inside the while loop:

1. `poll` retrieves a signalled key.
2. `pollEvents` retrieves the key's available events.
3. The code checks for `OVERFLOW` first, then processes `ENTRY_*` by context.
4. The code calls `key.reset()`.
5. If reset returns false, the key is invalid and the loop stops.

If step 4 is omitted, the key may not be re-queued for subsequent changes. When handling multiple keys, you do not necessarily stop the entire watcher when **one** key becomes invalid; remove that key from the map and continue with valid keys.

### 9.4. What Needs Improvement for Production Use?

The example intentionally has only one directory and one file for readability. In production:

- There is a long-lived loop until shutdown.
- There is a `WatchKey → Path` map for multiple directories.
- There is an `OVERFLOW` handling policy via rescan.
- There is shutdown handling via interruption/close.
- There are error logs/metrics and backpressure.
- There is state reconciliation and handling for unstable files.
- There are path/authorization checks before opening content.
- There is handling for unsupported providers or lost access permissions.
- There is logic to continue when one key becomes invalid while other keys remain.

**Do not use demo code to prove that events can never be lost.**

## 10. Single-Level Registration: WatchService Is Not Automatically Recursive

Given the tree:

```text
root/
  sub/
    inside.txt
```

registering `root` does not automatically register `root/sub`. Changes to a **file nested inside `sub`** require registering `sub` if you want to receive `ENTRY_*` events for that file itself.

### 10.1. Program D — `OneLevelScopeDemo.java`

This example creates `sub` before registering `root`. Initially it watches only `root`, then creates `inside.txt` inside `sub`. Next it registers `sub` itself, creates `watched.txt`, and observes its event.

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;

import static java.nio.file.StandardWatchEventKinds.*;

public final class OneLevelScopeDemo {
    private static boolean watchCreate(
            WatchService watcher, Path expected, long milliseconds)
            throws InterruptedException {
        long deadline = System.nanoTime() +
                TimeUnit.MILLISECONDS.toNanos(milliseconds);
        boolean found = false;

        while (System.nanoTime() < deadline) {
            WatchKey key =
                    watcher.poll(100, TimeUnit.MILLISECONDS);
            if (key == null) continue;

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() != ENTRY_CREATE ||
                        !(event.context() instanceof Path)) continue;

                Path absolute = ((Path) key.watchable())
                        .resolve((Path) event.context());
                if (absolute.equals(expected)) {
                    found = true;
                }
            }

            if (!key.reset()) break;
        }
        return found;
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {
        Path root = Files.createTempDirectory("watch-scope-");
        Path sub = root.resolve("sub");
        Path nested = sub.resolve("inside.txt");
        Path registered = sub.resolve("watched.txt");

        try {
            Files.createDirectory(sub);
            try (WatchService watcher =
                         root.getFileSystem().newWatchService()) {
                root.register(watcher, ENTRY_CREATE);

                Files.createFile(nested);
                System.out.println("nestedDetectedFromRoot=" +
                        watchCreate(watcher, nested, 400));

                sub.register(watcher, ENTRY_CREATE);
                Files.createFile(registered);
                System.out.println("nestedDetectedFromSub=" +
                        watchCreate(watcher, registered, 1000));
            }
        } finally {
            Files.deleteIfExists(registered);
            Files.deleteIfExists(nested);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OneLevelScopeDemo.java
java OneLevelScopeDemo
```

**Stdout on tested Windows/JDK:**

```text
nestedDetectedFromRoot=false
nestedDetectedFromSub=true
```

These are the observed results within the test's polling windows. `nestedDetectedFromRoot=false` also illustrates the **non-recursive registration rule** of the standard API. `nestedDetectedFromSub=true` shows that the tested Windows provider reported the event when `sub` was registered directly.

### 10.2. What Must Be Done to Watch an Entire Tree?

A common strategy:

1. Enumerate directories under `root` belonging to the application's scope, e.g., via `Files.walkFileTree`.
2. Register **each directory** to be watched with the watcher.
3. Upon receiving `ENTRY_CREATE` for a new entry that is currently a directory, register that directory; if a subtree was created rapidly by the producer, consider scanning additional directories inside it.
4. If a directory is deleted/moved, manage associated keys and update the map.
5. After `OVERFLOW`, rescan/reconcile the entire potentially affected area.
6. Evaluate races between *scan* and *register*, between *create* and *register*, and between rename/move and processing.
7. Do not automatically follow symlinks outside `root` without an explicit policy.
8. Bound the total number of directories/keys/CPU, as very large trees can consume significant resources.

**There is no standard `recursive=true` flag for `Path.register(watcher, ENTRY_*)` in Java 7/17**. Some providers have implementation-specific modifiers, but you should not rely on internal APIs or platform-specific code when portable, current knowledge is needed.

## 11. `WatchEvent.count()` and Coalescing

Suppose a program repeatedly updates the same file:

```text
append #1
append #2
append #3
append #4
```

`WatchService` may report one or more `ENTRY_MODIFY` events. A `WatchEvent<Path>` could have `count() == 4` if the implementation coalesced the appropriate repetitions, though this is **only an illustration**, not a required outcome for four appends.

### 11.1. How to Read `count`

- For `ENTRY_CREATE` and `ENTRY_DELETE`, the Java API specifies that `count` for **each event** is **1**.
- For `ENTRY_MODIFY`, `count` can be **1 or greater**.
- For `OVERFLOW`, `count` can also be greater than 1.
- `count > 1` does not necessarily tell you the number of *logical saves* by the application, bytes changed, or OS system calls.

Do not write logic like:

```java
for (int i = 0; i < event.count(); i++) {
    processWholeFileAgain(path);
}
```

as an infallible rule. With `ENTRY_MODIFY`, typically **process the current state** of the file using idempotency, debouncing, or versioning rather than re-running the entire business operation `count` times.

### 11.2. A Modify Event Does Not Confirm the Producer Closed the File

The Java API explicitly states that when `ENTRY_MODIFY` is reported, **there is no guarantee the writing program has finished**. If the consumer opens and reads immediately, it may read partial data, hit a file lock, or see the file change further.

Possible production approaches:

- The producer writes to a temporary name and moves/renames to the final name under an explicit publish protocol.
- The consumer receives the event, checks current state, debounces, and verifies file readiness.
- The consumer reads the stream with bounded retry handling on transient errors.
- Use checksums, markers, manifests, or producer-generated version IDs when integrity is needed.
- Use a database/queue/message protocol instead of `WatchService` alone when event delivery must be as reliable as a business transaction.

**Do not use a "sleep 500 ms" delay as proof that a file is finished** on every system. A delay is a heuristic, not a protocol.

## 12. Program E — Demonstrating Synthetic Events to Learn Types and Count

To test handling of `event.kind()`, `event.context()`, and `event.count()` **independently of OS notifications**, the following example constructs synthetic `WatchEvent<Path>` instances. It **does not prove a real filesystem** emits a modify event with count=3; it only teaches how to read valid event structures.

Save **`EventInterpretationDemo.java`**:

```java
import java.nio.file.*;
import java.util.List;

public final class EventInterpretationDemo {
    private static final class Sample implements WatchEvent<Path> {
        private final Kind<Path> kind;
        private final Path name;
        private final int count;

        Sample(Kind<Path> kind, Path name, int count) {
            this.kind = kind;
            this.name = name;
            this.count = count;
        }

        public Kind<Path> kind() {
            return kind;
        }

        public int count() {
            return count;
        }

        public Path context() {
            return name;
        }
    }

    public static void main(String[] args) {
        Path name = Path.of("sample.txt");
        List<WatchEvent<Path>> events = List.of(
            new Sample(StandardWatchEventKinds.ENTRY_CREATE, name, 1),
            new Sample(StandardWatchEventKinds.ENTRY_MODIFY, name, 3),
            new Sample(StandardWatchEventKinds.ENTRY_DELETE, name, 1));

        for (WatchEvent<Path> event : events) {
            System.out.println(
                    event.kind().name() +
                    " name=" + event.context() +
                    " count=" + event.count());
        }

        System.out.println("sampleEventsAreSynthetic=true");
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 EventInterpretationDemo.java
java EventInterpretationDemo
```

**Exact stdout:**

```text
ENTRY_CREATE name=sample.txt count=1
ENTRY_MODIFY name=sample.txt count=3
ENTRY_DELETE name=sample.txt count=1
sampleEventsAreSynthetic=true
```

### 12.1. Meaning and Limitations

- `Sample` implements `WatchEvent<Path>`, representing kind, context, and count from test data.
- `Path.of` is from Java 11 and `List.of` is from Java 9; the example compiles on Java 17+. **`WatchEvent` is a Java 7 API**.
- Create/Delete count=1 and modify count=3 illustrate the counting contract; these are **test-constructed values**, not OS-emitted events.
- You can use synthetic events to unit-test mapping, filtering, debouncing, and context-handling logic.
- You still need integration tests with a real `WatchService` on target OSes/providers to verify real-world behavior.

Do not mix stdout from a synthetic test into claims like "Windows emitted modify count=3." **These are two different kinds of tests.**

## 13. `ENTRY_CREATE` and `ENTRY_DELETE` in Renames/Moves

Two directories:

```text
root/
  incoming/
    task.dat
  processed/
```

If `task.dat` is moved/renamed **from incoming to processed**, the provider may report:

```text
incoming/: ENTRY_DELETE task.dat
processed/: ENTRY_CREATE task.dat
```

This behavior is especially useful for systems using the **atomic-publish pattern**: the producer creates a temporary file, finishes writing, and moves it to a directory or name watched by the consumer.

However, **do not infer**:

- That the two notifications are guaranteed to arrive together.
- That they always arrive in actual chronological order.
- That every filesystem supports an atomic move across two directories/file stores.
- That the old name's `ENTRY_DELETE` and the new name's `ENTRY_CREATE` share a standard transaction ID.
- That merely receiving `ENTRY_CREATE` means the file is "publish complete" by protocol, unless producer and consumer **agreed** to move to the final name only after writing and verification finish.

### 13.1. An Editor Save May Be a "Replace," Not Just Modify

An editor might:

1. Write new content to a temp file.
2. Flush/close.
3. Rename/move the temp file to replace the old version.
4. Delete the temporary or backup entry.

In the watcher, the result can be a sequence of `ENTRY_CREATE`/`ENTRY_DELETE`/`ENTRY_MODIFY` **different from the naive assumption "pressing Save = exactly one modify event."** A file watcher that only monitors modify while ignoring create/delete will easily miss replace-style saves.

### 13.2. Renames Within the Same Directory

If an entry is renamed from `old.txt` to `new.txt` within the same directory, it may be represented as a delete event for the old name and a create event for the new name, but you must not assume every provider emits an exact matching pair, especially under coalescing/overflow or concurrent activity.

You should update state based on the **list of entries that actually exist** and business rules, rather than trying to guess unique object identity from two events lacking a correlation ID.

## 14. `OVERFLOW` and State Resynchronization

Suppose a watcher has processed 5,000 events, and the provider generates more events than the queue can hold. If events are discarded, the consumer may receive `OVERFLOW`.

A resilient strategy:

1. Mark the registry/cache of the affected directory as **potentially out of sync**.
2. Schedule a rescan of the directory or subtree within the permitted scope.
3. Read actual state via `Files.list`/`walkFileTree` with error handling.
4. Reconcile against stored file lists/metadata/versions.
5. Perform idempotent operations to fix discrepancies.
6. Concurrently continue processing new notifications with proper ordering and locking.
7. Record overflow metrics, rescan duration, and entry counts if needed.
8. Do not delete user data or critical metadata merely because an event might have been lost.

**There is no way to determine the complete list of lost events from `OVERFLOW`.** It is a signal to restore correctness using another source of truth: current file state, a database/manifest, or a reliable business event log.

### 14.1. Watcher Is a "Signal to Investigate," Not Event Sourcing

An event-sourcing application requires a durable, deterministic sequence of events with IDs and replay capability. `WatchService` does not provide all of those guarantees. If losing an event loses money, loses orders, or violates business rules, use durable mechanisms (database transaction + outbox, proper queue, persisted workflow) and treat `WatchService` as a latency-reducing wakeup signal, **not the sole source of truth**.

### 14.2. Do Not Block the Watcher Loop with Heavy I/O

If every `ENTRY_MODIFY` triggers parsing gigabytes directly on the thread calling `pollEvents()`, new events can accumulate rapidly, increasing latency and overflow risk. A common architecture is:

- The watcher thread receives, classifies, records path/kind, and enqueues **lightweight tasks**.
- A worker pool with bounded concurrency and queue/backpressure performs heavy processing.
- Job processing logic per path can **deduplicate** repeated modify notifications.
- On overload or overflow, prioritize **reconciliation**.

Set queue limits, metrics, and lifecycle controls; do not use an unbounded executor whose task count grows with every modify count.

## 15. Closing WatchService and Handling Indefinite Waiting

`WatchService` is `Closeable`/`AutoCloseable` and should be closed when watching is no longer needed.

```java
try (WatchService watcher =
        FileSystems.getDefault().newWatchService()) {
    // Register directories, run loop.
}
```

This is an **illustrative snippet** requiring imports for `FileSystems` and `WatchService`. When `watcher.close()` is called, threads waiting on `take()` or `poll(timeout)` receive `ClosedWatchServiceException`. Do not catch that exception and log it as a production error if it was an **intentionally requested shutdown**.

### 15.1. Program F — `CloseWatchServiceDemo.java`

This program has a worker thread waiting on `watcher.take()`, while the main thread closes the watcher and verifies the wait is released.

```java
import java.io.IOException;
import java.nio.file.*;
import java.util.concurrent.*;

public final class CloseWatchServiceDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException,
                   ExecutionException, TimeoutException {
        Path root = Files.createTempDirectory("watch-close-");
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try (WatchService watcher =
                     root.getFileSystem().newWatchService()) {
            root.register(watcher,
                    StandardWatchEventKinds.ENTRY_CREATE);
            CountDownLatch running = new CountDownLatch(1);

            Future<Boolean> finished = pool.submit(() -> {
                running.countDown();
                try {
                    watcher.take();
                    return false;
                } catch (ClosedWatchServiceException expected) {
                    return true;
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return false;
                }
            });

            running.await();
            watcher.close();

            System.out.println("closedUnblocksTake=" +
                    finished.get(2, TimeUnit.SECONDS));
        } finally {
            pool.shutdownNow();
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CloseWatchServiceDemo.java
java CloseWatchServiceDemo
```

**Verified stdout:**

```text
closedUnblocksTake=true
```

### 15.2. Explanation

- `newSingleThreadExecutor` runs the consumer waiting on `take()`.
- `CountDownLatch` only confirms the thread started entering the wait section; main may close the watcher **before or after** `take()` actually blocks. In either case, attempting to take a key after the watcher closes results in `ClosedWatchServiceException`.
- `watcher.close()` releases the watch system.
- `Future.get(2, TimeUnit.SECONDS)` prevents the test from hanging forever on error.
- `pool.shutdownNow()` cleans up the executor.
- `Files.deleteIfExists(root)` deletes the temporary directory created by the test.

This is a shutdown test example and does not use polling to measure event timing. In production, coordinate the lifecycle of the thread pool and watcher to avoid log spam or losing in-flight tasks.

### 15.3. Interruption vs. Close

`watcher.take()` and `watcher.poll(timeout, ...)` can throw `InterruptedException` if the thread is interrupted. Depending on the loop's contract, you should usually stop in a controlled way or restore the interrupt flag via `Thread.currentThread().interrupt()` before exiting.

`ClosedWatchServiceException` is an **unchecked exception** thrown when the watcher is closed; do not catch `IOException` thinking you have handled close. For an intentionally stopped service, both scenarios need clear policies.

## 16. Event Loop Skeleton Handling Three Kinds and Overflow

This is an **illustrative snippet**, not a standalone class, but it reflects a flow worth reviewing carefully:

```java
while (running) {
    WatchKey key;
    try {
        key = watcher.take();
    } catch (ClosedWatchServiceException closed) {
        break;  // Watcher was closed (shutdown).
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        break;
    }

    Path directory = watchedDirectories.get(key);
    boolean needRescan = false;

    for (WatchEvent<?> event : key.pollEvents()) {
        WatchEvent.Kind<?> kind = event.kind();

        if (kind == StandardWatchEventKinds.OVERFLOW) {
            needRescan = true;
            continue;
        }
        if (!(event.context() instanceof Path relative)) {
            needRescan = true;
            continue;
        }
        if (directory == null) {
            needRescan = true;
            continue;
        }

        Path affected = directory.resolve(relative);
        if (kind == StandardWatchEventKinds.ENTRY_CREATE) {
            onPotentialCreate(affected);
        } else if (kind == StandardWatchEventKinds.ENTRY_DELETE) {
            onPotentialDelete(affected);
        } else if (kind == StandardWatchEventKinds.ENTRY_MODIFY) {
            onPotentialModify(affected, event.count());
        }
    }

    boolean valid = key.reset();
    if (!valid) {
        watchedDirectories.remove(key);
        // If needed, re-register after verifying the directory.
    }
    if (needRescan && directory != null) {
        scheduleRescan(directory);
    }
}
```

The variables `running`, `watcher`, `watchedDirectories` and the methods `onPotentialCreate`/`onPotentialDelete`/`onPotentialModify`/`scheduleRescan` are **integration parts that must be defined by the application**. The syntax `instanceof Path relative` is pattern matching available in Java 17+, **not Java 7 syntax**; for Java 7, write `instanceof Path` and cast separately.

### 16.1. Why Are Callbacks Named "Potential"?

By processing time, the file may already have been moved/deleted/recreated. The `onPotentialCreate` naming emphasizes that this is **a notification to re-verify state**, not proof that an object still exists or retains the same content/identity.

### 16.2. Handling Errors in Callbacks

If `onPotentialModify` can throw exceptions, production code needs to catch at an appropriate boundary so that:

- The consumer loop does not die silently.
- The key is guaranteed to be reset per contract even if one event handler fails.
- Failed items are recorded for retry/reconciliation.
- Data is not deleted/copied if permissions or state are uncertain.
- A handler is not considered successful merely because the event object was read.

A common pattern is putting event handling in `try` and `key.reset()` in `finally`, while coordinating properly with key invalidation or watcher closing. Avoid mid-loop `return` statements that leave the key unreset.

## 17. What Platform Limitations Does WatchService Have?

The Java documentation states that the notification mechanism may rely on native OS facilities, or some approaches based on **polling**. Consequently, many characteristics are implementation-specific:

| Factor | No Portable Guarantee |
| --- | --- |
| Event reception latency | No fixed latency across all systems |
| Ordering across events | No mandatory global ordering across providers/dirs |
| Number of `ENTRY_MODIFY` events per edit | May be one or many |
| Coalescing | Repeated modifications may be coalesced |
| Very short-lived files | May go undetected by polling implementations |
| Remote/network filesystems | Not required to see changes made by remote systems |
| Watcher when directory is moved/renamed | Path/registration may become stale or invalid depending on provider |
| File finished writing by producer | `ENTRY_MODIFY` does not guarantee completed write |
| Event storage capacity | Implementation-dependent limit; `OVERFLOW` possible |
| Symlink registration behavior | Must check per filesystem/provider |
| Which metadata changes produce modify events | Provider-dependent |

### 17.1. Do Not Treat a Windows Test as Proof of Portability

On Windows/JDK QA, creating–writing–deleting a file in a temp directory reported all three event kinds. On other providers—especially polling, network, or virtual filesystems—notifications may differ or some events may not arrive within the demo's timeout.

Therefore, when learning:

- Use **measured stdout** to see that the API works in the test environment.
- Use the **API contract** to know what is guaranteed.
- Do not write CI tests requiring a fixed number of modify events on every machine.
- Do not equate "registered all three kinds" with "changes will never be missed."

### 17.2. Do Not Fall Into Busy Polling

A loop like:

```java
while (running) {
    WatchKey key = watcher.poll();
    if (key == null) continue;
    // ...
}
```

can spin rapidly when no events exist, causing high CPU usage. For a dedicated watcher thread, `take()` or `poll(timeout, unit)` is usually preferable. Provide a way to exit the loop via close/interrupt rather than checking only a flag while blocked indefinitely.

## 18. Path Handling and Security Risks

Event context for the three `ENTRY_*` kinds is a `Path` relative to the registered directory. When combining:

```java
Path child = (Path) event.context();
Path affected = watchedDir.resolve(child).normalize();
```

you have constructed a path **to verify**, not proved that the file is permitted to be opened, deleted, or processed.

### 18.1. Context Does Not Grant Permissions

A notification does not tell you which caller or actor created/modified/deleted the entry. If the watcher serves a sensitive feature:

- Use a service-managed root directory.
- Maintain filesystem permissions according to least privilege.
- Verify the **business identity** of the resource.
- Do not blindly open/execute a newly appeared file without validation.
- Guard against symlinks, path traversal, file types, and TOCTOU.
- Never pass unverified file contents or names into shell commands.

### 18.2. Symlinks Can Make a Path Point Elsewhere Than Expected

`affected` may be a symlink or sit beneath a symlinked directory. If processed using `Files.readAllBytes`/`Files.readString` by default, it could follow into a target outside the intended directory.

`Path.normalize()` and `Path.startsWith(base)` are useful lexical checks, **not a standalone security boundary** against intermediate symlinks or race-replaced entries. When your threat model allows an attacker to modify directory entries, use appropriate permissions and dir-handle strategies.

### 18.3. Event Path Is Not File Identity

The same name `result.csv` can be deleted and recreated. A subsequent `ENTRY_MODIFY` does not confirm the current file is the object the producer previously edited. When identity or business ordering matters, use version IDs, hashes, or transaction protocols and state reconciliation rather than path alone.

### 18.4. Reading Large Files on Events

Do not load entire files into memory simply upon receiving an `ENTRY_MODIFY`. Consider streaming, size limits, charsets, timeouts, schema validation, duplicate control, and untrusted data sources. `WatchService` only reports that a kind of change was observed; it does not validate content integrity.

## 19. Startup Flow and State Existing Before the Watcher Runs

A service restart must handle files that already exist at startup. `WatchService` does not replay events that occurred before registration.

A design should specify:

1. **State of record**: metadata store/cache/database or direct file state?
2. **Registration**: when to start watching to minimize the blind window?
3. **Initial scan**: is scanning pre-existing files required?
4. **Reconciliation**: if an event occurs between scan and registration, how is it detected?
5. **Recovery**: if the consumer crashes or the watcher is overloaded, how to rescan?
6. **Duplicates**: if a file appears in both scan and event, can it safely be handled more than once?
7. **Idempotency**: if a modify event is observed multiple times, will processing corrupt data or create duplicate records?
8. **Shutdown**: will in-progress tasks be completed or have progress saved?

### 19.1. Reasonable Case: Updating a UI File List

A UI can use a watcher as a trigger, then re-read the current file list in the directory after each batch of events. If a notification is delayed or missed, a subsequent full refresh can restore state. Minor missed events may be acceptable for UX if periodic rechecks exist.

### 19.2. Case Requiring Stronger Mechanisms: Transaction Processing

If each file represents a **unique order** and must never be missed, a watcher alone is insufficient. You need a durable publish/acknowledge protocol, persisted inbox/outbox, consumer checkpoints, and retries. `WatchService` can wake the consumer faster, but the **source of truth** must be something providing the required transactional guarantees.

### 19.3. Complete File Publication

A reasonable workflow:

- Producer writes the file to a temporary name/working location.
- Producer flushes/closes and verifies contents per contract.
- Producer moves to the final name (atomic move only when supported by the provider and within appropriate scope).
- Consumer watching the final directory receives `ENTRY_CREATE`/appropriate events.
- Consumer verifies the current file and processes idempotently.

This is a design model; a system must still consider backups, permissions, rename-over-existing, cross-file-store moves, liveness, and notification loss. **Do not infer atomic publish solely from receiving `ENTRY_CREATE`.**

## 20. Exception and Lifecycle Handling with WatchService

| Case | What May Happen | Handling Approach |
| --- | --- | --- |
| Registered path is not a directory | `NotDirectoryException` or other `IOException` | Verify directory and ownership |
| Provider does not support watcher/event kind | `UnsupportedOperationException` | Fall back to controlled scan/poll |
| Watcher closed | `ClosedWatchServiceException` | Exit loop/shutdown or report lifecycle error |
| Thread interrupted while waiting | `InterruptedException` | Follow cancellation policy, usually restore interrupt flag |
| WatchKey invalid due to deleted/inaccessible directory | `key.reset() == false` | Drop registration, reconcile, or re-register when appropriate |
| Event context incompatible with extended kind | Cast/validation may fail | Check kind/context before processing |
| `OVERFLOW` | Events may be lost | Rescan state and record metrics |
| File deleted before consumer reads it | `NoSuchFileException` / `IOException` | Recheck/skip/retry per business policy |
| File being written by another process | Partial data, lock/sharing errors | Wait for publish protocol, bounded retry, validation |
| Directory moved after registration | Path/key semantics provider-dependent | Revalidate `watchable` and registration |
| Watcher closed while blocked | `ClosedWatchServiceException` | Terminate worker cleanly |
| `Files.createTempDirectory`/cleanup fails | `IOException` | Propagate/report; avoid deleting out of scope |

### 20.1. `key.reset() == false` Must Be Treated as Real State

A registration can become invalid not only because code called `cancel()`, but also because the directory is no longer accessible or the watcher was closed. Do not continue trusting an invalid key to produce future events.

When managing multiple directories, remove the invalid key from your map, log the reason if available, and decide whether to re-register after revalidating the path. `key.watchable()` may still return the old path, but that path is not guaranteed to remain valid after a move.

### 20.2. Handling File Read Errors After an Event Is the Application's Responsibility

If `ENTRY_CREATE` arrives and opening the file throws `AccessDeniedException`, that is not a "wrong event." A file change and whether the consumer can read it are two independent concerns. Design permissions, file-sharing, retries, and error reporting appropriately.

### 20.3. Closing the Service Does Not Mean Deleting Files

`WatchService.close()` only closes the watch mechanism. It **does not delete the directory** and does not "roll back" files created by producers. In the demos, `Files.deleteIfExists` in `finally` is separate cleanup for temporary files created by the test itself.

## 21. Common Errors: Diagnosis and Fixes

### 21.1. Registering a File Expecting All Changes to That File

The default WatchService watches **directory entries**. Register the parent directory and filter event contexts matching the filename of interest.

### 21.2. Forgetting `key.reset()`

The key may remain in the signalled state and not be re-queued as expected. Reset after processing events and check validity boolean.

### 21.3. Thinking `watcher.take()` Returns a WatchEvent

`take()` returns a **WatchKey**. You must call `key.pollEvents()` to obtain `List<WatchEvent<?>>`.

### 21.4. Casting Every `event.context` to Path

`OVERFLOW` has `Kind<Object>` and its context may be null. Check `OVERFLOW` first, then handle `ENTRY_*` or provider-specific event kinds.

### 21.5. Resolving Context Against the Current Working Directory

Context is a `Path` **relative to the registered directory**, not an absolute path. Obtain the directory from the corresponding registration/key and resolve.

### 21.6. Treating Every Save as One `ENTRY_MODIFY`

A single save can produce multiple modify events or use temp-file rename causing create/delete. Do not build business logic requiring exactly one modify per save.

### 21.7. Treating `ENTRY_MODIFY` as "File Write Complete"

No guarantee exists. Use an appropriate publish protocol, validation, versioning, or bounded retry.

### 21.8. Ignoring `ENTRY_CREATE` Because You Only Care About Modified Files

An editor using replace-via-rename may create a new final entry. If a watcher only registers MODIFY, logic may miss the signal.

### 21.9. Treating `ENTRY_DELETE` as Proof of Permanent Content Deletion

The event reports a directory entry disappeared or moved out; it does not report that data in backups or a new location was deleted.

### 21.10. Assuming `ENTRY_CREATE` Has `count > 1` After Multiple Creates

Per `StandardWatchEventKinds`, the count of each create event is 1. Only `ENTRY_MODIFY` has count 1 or greater by contract; do not conflate their properties.

### 21.11. Registering Root and Assuming Recursive Watching

Not by default. Register each subdirectory you need to watch; beware the race window when subdirectories are created very fast.

### 21.12. Treating `OVERFLOW` as a File with a Path Context

`OVERFLOW` may have null or implementation-specific context and does not identify a specific file. Rescan and reconcile instead of casting or ignoring.

### 21.13. Having No Way to Exit `take()`

`take()` can block indefinitely if there are no events. Design shutdown via `watcher.close()`/interrupt or use `poll(timeout)`.

### 21.14. Busy Spinning with `poll()`

Without events, `poll()` returns null immediately; a loop without backoff can burn CPU. Use `take()` or timed poll.

### 21.15. Letting a Handler Exception Kill the Watcher Thread

Catch/handle errors at a boundary, ensure reset/key validity management, and record failed work for retry.

### 21.16. Counting Events as Exact Transaction Counts

WatchService does not provide exactly-once delivery, replayable logs, or total ordering. If you need to count business events, use persistent storage and idempotency keys.

### 21.17. Failing to Check Support on Network/Virtual Filesystems

Remote changes may go undetected. Test the actual provider and have a scan fallback if needed.

### 21.18. Ignoring Symlinks and Path Traversal

Context may point to a swapped file or symlinked path. Validate and restrict permissions before opening contents or performing side effects.

### 21.19. Hardcoding Exact OS-Timed Stdout

Modify event counts, timing, and ordering are not portable invariants. Tests should verify processing logic with synthetic events and run integration tests per environment.

### 21.20. Using Non-Standard APIs to Tune Watcher Sensitivity

Non-standard modifiers can be implementation-specific. For current Java knowledge, stick to standard `ENTRY_*` APIs and verify provider capabilities; avoid relying on internal `com.sun.*` APIs as a portable solution.

## 22. Testing Matrix

| Test | What to Verify | What Not to Assume |
| --- | --- | --- |
| Kind definitions | Kind names and `Kind.type()` | That every provider always emits every kind in all environments |
| Registration | Valid WatchKey, watchable is registered directory | Regular files can be registered like directories on every provider |
| Poll with no events | Can be `null` | Events always exist immediately after registration |
| Direct entry create | `ENTRY_CREATE` means new or moved-in entry | File has definitely finished writing |
| Direct entry delete | `ENTRY_DELETE` means entry disappeared/moved-out | File was permanently destroyed |
| Direct entry modify | `ENTRY_MODIFY` can notify of changes | Exactly one event, exact order, exact timing |
| Event context | Relative `Path` for the three standard kinds | Context is an absolute path |
| Create/Delete event count | `count()==1` per event | File is only created/deleted once in its lifetime |
| Modify event count | ≥1; may be coalesced | Count equals number of logical saves |
| OVERFLOW | Signal that reconciliation is needed | Contains list of lost events |
| Nonrecursive | Root registration does not auto-subscribe grandchildren | Watching root covers the whole tree |
| Subdirectory register | Watch subdir to get its direct-child events | Registration guarantees 0ms delivery |
| Key reset | Valid key can return to ready | Reset recovers invalid registrations |
| Key cancel | Cancels subscription | Cancel deletes the directory or files |
| Close watcher | Wakes `take/poll` with closed exception | Close rolls back file changes |
| Interrupted wait | Exits per cancellation policy | Interrupt is safely ignored |
| Remote filesystem | Notifications may be missing | Native local filesystem behavior applies identically |
| Rename/move | May appear as create/delete | Standard `ENTRY_RENAME` or transaction ID exists |
| File being written | Consumer may see partial content | `ENTRY_MODIFY` guarantees completion |
| Symlink/path race | Must revalidate/trust boundary | Event guarantees identity and authorization |

### 22.1. Two Test Layers: Synthetic Unit vs. OS Integration

**Synthetic unit tests** like `EventInterpretationDemo` are suitable for testing:

- `kind → action` mapper.
- Event count logic.
- `OVERFLOW` branch handling.
- Converting relative context to expected path.
- Application-layer deduplication and idempotency.

**Integration tests** with a real watcher like `EntryEventsDemo` are suitable for testing:

- Provider supports registration.
- Temp directory can receive create/delete/modify events within a timeframe.
- `reset()` is called.
- `close()` releases resources.
- Real systems can exhibit timing/coalescing.

Do not let one test layer completely replace the other. If CI runs on multiple OSes, integration tests must handle timeouts and implementation-specific properties by design.

### 22.2. Why Not Print the Full Event Stream as Expected Output?

If you print every `ENTRY_MODIFY` and its timestamp, output from one run can differ from the next even on the same machine. Raw event stream data is great for **observation/debugging**, while portable assertions should verify what the Java API promises, such as context type, event kind semantics, and WatchKey lifecycle.

## 23. Practice Exercises

**Exercise 1 — Choosing events.** For an `inbox` directory, which event(s) can appear when a new file is created? When a file is moved out? When a producer appends content?

**Exercise 2 — Registration.** Write a `Path.register(watcher, ...)` snippet accepting all three kinds and explain why you must register **before** the producer modifies files.

**Exercise 3 — `WatchKey`.** Why can't `watcher.take()` be cast directly to `WatchEvent<Path>`? What method must be called to get events?

**Exercise 4 — Context.** A watcher registers `/data/jobs`, and an event context returns `report.csv`. Construct the path to the entry; why shouldn't `Paths.get("report.csv")` be used as an absolute path?

**Exercise 5 — Event count.** Read `StandardWatchEventKinds` to explain why create/delete count for a single event is 1, while modify count can be greater than 1.

**Exercise 6 — OVERFLOW.** Why can `OVERFLOW` be received even without registering it explicitly? Why shouldn't its context be unconditionally cast to `Path`?

**Exercise 7 — Reset.** What can happen if a consumer calls `key.pollEvents()` but forgets `key.reset()`?

**Exercise 8 — Invalid key.** If `key.reset()` returns false, how should a program watching 10 directories handle it?

**Exercise 9 — Editor save.** Why doesn't pressing Save in an editor always correspond to exactly one modify event? Describe a temp file + rename workflow.

**Exercise 10 — One-level.** Why doesn't registering `root` automatically watch `root/sub/deep.txt`? How do you register subdirectories when needed?

**Exercise 11 — Directory creation.** A new directory `sub` is created under a watched root. After receiving create for `sub`, are all files rapidly created inside `sub` guaranteed to be reported? Explain the race window before registering `sub`.

**Exercise 12 — Delete event.** After `ENTRY_DELETE`, does calling `Files.readString` on the path always succeed? Why should it be handled as a state change and rechecked?

**Exercise 13 — Rename.** A file moves from `incoming` to `processed`. Is there a standard `ENTRY_RENAME` with old/new names? If only delete/create appear, how do you avoid assuming paired events?

**Exercise 14 — Integrity.** You need to process every order file **without missing any**. Why isn't relying on `WatchService` alone enough? Propose a persisted inbox/outbox or reconciliation protocol.

**Exercise 15 — Debounce.** A file emits many modify events while being written. Why shouldn't you parse the whole file on the watcher thread for every event received?

**Exercise 16 — Waiting.** Compare `poll()`, `poll(timeout,unit)`, and `take()`. Which suits a long-running thread? How should shutdown be handled?

**Exercise 17 — Close.** If a watcher is blocked in `take()` and another thread calls `close()`, what happens? Which exception should be caught?

**Exercise 18 — Interrupt.** When `take()` throws `InterruptedException`, why is it usually necessary to restore the interrupt flag before exiting?

**Exercise 19 — Permission/race.** An entry is reported as new, yet by the time the consumer reads it, it has been deleted. Is `ENTRY_CREATE` wrong? How should code handle it?

**Exercise 20 — Experiment.** Run `EntryEventsDemo` on Windows or Linux. Compare results across 3 runs without expecting a fixed number of modify events. Note which properties follow the contract and which depend on the provider.

**Exercise 21 — Synthetic test.** Create synthetic `WatchEvent<Path>` instances for create/delete count=1 and modify count=3. Test the handler without real file operations. Why doesn't this test prove the OS will emit modify count=3?

**Exercise 22 — Network filesystem.** An application watches a network mount. Why shouldn't you promise to detect every change made from another machine? Design a reasonable fallback.

**Exercise 23 — Startup gap.** A file appears before watcher registration. How do you scan existing files, capture new events, and reconcile to avoid misses?

**Exercise 24 — Untrusted file.** Why isn't a new-file event authorization to open/execute the file? Analyze symlinks, file types, content validation, and least privilege.

### Suggested Answers

- **1:** Create → CREATE; moved-out/delete → DELETE; edit → possibly MODIFY.
- **2:** `dir.register(watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY)`; the watcher does not replay past history.
- **3:** `take()` returns a `WatchKey`; use `key.pollEvents()`.
- **4:** `watchedDir.resolve((Path)event.context())`; context is relative.
- **5:** Create/Delete count per event is always 1; modify can be 1 or greater.
- **6:** OVERFLOW can indicate discarded events; context may be null; rescan.
- **7:** A signalled key may not be re-queued if not reset.
- **8:** Remove the invalid key, keep the other keys, revalidate/re-register when appropriate.
- **9:** Editors may temp-write, rename/move, generating create/deletion notifications.
- **10:** WatchService registers directories, not recursive by default; register each directory.
- **11:** No; rapid creation inside `sub` before registration can miss deeper notifications.
- **12:** No; the file is gone/moved; handle `IOException` and reconcile.
- **13:** No standard rename kind; need metadata/protocol if identity tracking is required.
- **14:** Watchers have event loss/overflow and no replay; use a persisted source of truth.
- **15:** Risks backlog/overflow; deduplicate and process on a bounded worker.
- **16:** `poll` is nonblocking, timed poll waits with a bound, `take` waits; close/interrupt for shutdown.
- **17:** `ClosedWatchServiceException`.
- **18:** Avoid swallowing the cancellation signal; restore flag then exit per contract.
- **19:** No; the event reflected an earlier observation, and state can change.
- **20:** Results depend on OS/provider/timing; do not assert portable event counts.
- **21:** Synthetic unit tests only verify handler logic, not actual notifications.
- **22:** Remote changes may go undetected; need rescan/persisted state.
- **23:** Combine scan, registration, and reconciliation; handle duplicates idempotently.
- **24:** Events do not prove trust/permission; revalidate symlink, path, type, and content.

## 24. Checklist Before Using WatchService in Production

- [ ] Use `WatchService` only for appropriate notifications, not as a durable transaction log.
- [ ] Directory is created/verified before registration.
- [ ] Event kinds registered as needed: CREATE, DELETE, MODIFY.
- [ ] `OVERFLOW` handling path exists even without explicit registration.
- [ ] Events read via `WatchKey.pollEvents()`.
- [ ] `WatchKey.reset()` always follows processing.
- [ ] `reset() == false` handled and invalid keys removed.
- [ ] Understand event context is a `Path` relative to the registered directory.
- [ ] Distinguish `WatchEvent.Kind<Path>` from `OVERFLOW Kind<Object>`.
- [ ] Never cast `OVERFLOW.context()` to `Path`.
- [ ] Do not rely on fixed modify event ordering, latency, or counts.
- [ ] Do not treat `ENTRY_MODIFY` as completion of writing.
- [ ] Handle rename/save-via-rename through CREATE/DELETE where needed.
- [ ] Do not assume one WatchKey watches recursively.
- [ ] Have a plan for registering new directories and handling pre-registration races.
- [ ] Have rescan/reconciliation mechanisms for startup/overflow/restart.
- [ ] Handlers are idempotent upon receiving duplicate notifications.
- [ ] Have a way to shut down `take()` via close/interrupt.
- [ ] Use try-with-resources or explicit lifecycle to close the watcher.
- [ ] Do not block the watcher loop with heavy I/O tasks.
- [ ] Have queue limits, workers, metrics, error logs, and backpressure.
- [ ] Revalidate paths/filenames before opening or processing.
- [ ] Have policies for symlinks and untrusted data.
- [ ] Account for provider, local/remote filesystems, and access permissions.
- [ ] Unit-testable with synthetic events; integration tests do not require fixed timing stdout.
- [ ] Use only current standard APIs; avoid non-portable modifiers unless required and verified platform-specifically.

## 25. Current Official Sources

- [Java SE 17 — `WatchService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchService.html): registration, key queue, reset, overflow, file-may-still-be-changing, platform-dependent delivery, close, and poll/take methods.
- [Java SE 17 — `WatchKey`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchKey.html): ready/signalled, pollEvents, reset/cancel/isValid/watchable.
- [Java SE 17 — `WatchEvent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchEvent.html): kind, relative context, and count.
- [Java SE 17 — `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): contract for ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY, OVERFLOW, and per-kind counts.
- [Java SE 17 — `Path.register`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)): registering a directory and event kinds.
- [Java SE 17 — `FileSystem.newWatchService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html#newWatchService()): creating a WatchService per provider.
- [Java SE 17 — `ClosedWatchServiceException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ClosedWatchServiceException.html): watcher closed.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/): Java guide to registration, keys, and events.

**Conclusion:** `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY` are the three standard notification kinds for **entries inside a registered directory**. Retrieve keys via `take`/`poll`, obtain events with `pollEvents`, read `kind/context/count` with proper types, and **`reset` the key** after processing. Always include handling for `OVERFLOW`, invalid keys, shutdown, and concurrent filesystem modifications. Because Java **does not guarantee every event arrives exactly once, in order, or only after a file finishes writing**, use `WatchService` as a *signal to inspect state*, combined with reconciliation and business protocols where high reliability is required.
