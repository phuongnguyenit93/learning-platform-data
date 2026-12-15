# Directory Registration and Change Notification Model with `WatchService` in Java

## 1. The Problem: An Application Wants to Know When a Directory Has Changed

A synchronization tool, file manager, upload processing service, or auto-reloading configuration system often needs to know **when an entry in a directory is created, modified, or deleted**. Repeatedly calling `Files.list(...)` to scan the entire directory every few milliseconds can incur significant I/O overhead. Java NIO.2 provides a **directory watch registration and notification** model via `WatchService`.

For example, when an application monitors an `inbox` directory:

~~~text
Application                                    File system
   |                                               |
   |  Create WatchService                          |
   |  Register inbox with CREATE, MODIFY, DELETE   |
   |---------------------------------------------->|
   |                                               |
   |                      Create inbox/new.txt     |
   |                                               |
   |  WatchKey is signalled and queued             |
   |<----------------------------------------------|
   |                                               |
   |  poll()/take() retrieves WatchKey             |
   |  pollEvents() reads WatchEvents               |
   |  Process events, call reset()                 |
   |                                               |
   |  Continue receiving subsequent changes        |
~~~

This is a **lifecycle diagram**, not Java code or a guarantee that every platform delivers events instantaneously. `WatchService` typically maps down to the operating system's native notification mechanism; some providers may use polling, so latency and event ordering can vary.

**Core topic:** *Directory registration and change notification model*. This lesson focuses on:

- `FileSystem.newWatchService()` to create a watch service.
- `Path.register(...)` to register **a directory** and the event kinds to receive.
- `WatchKey` representing a registration; managing *ready/signalled/invalid* states.
- `WatchService.poll()`, `poll(timeout, unit)`, and `take()` to retrieve keys from the queue.
- `WatchKey.pollEvents()` to read events and `WatchKey.reset()` to re-enable signalling.
- `StandardWatchEventKinds.ENTRY_CREATE`, `ENTRY_MODIFY`, `ENTRY_DELETE`, and `OVERFLOW`.
- How to construct a full path from `WatchKey.watchable()` + `WatchEvent.context()`.
- Closing the service, cancelling registrations, error handling, multiple directories, recursive watching, and exact limitations.

**Version:** `WatchService` has existed since Java 7; this API **remains supported on Java 17, Java 21, and modern JDKs**. Runnable code uses Java 21, `Path`/`Files`/`StandardCharsets`, and try-with-resources. The content uses only currently applicable knowledge and **does not recommend obsolete or legacy APIs**.

## 2. Components in the WatchService Model

| Component | Package / Type | Role |
| --- | --- | --- |
| `FileSystem` | `java.nio.file.FileSystem` | Provides `newWatchService()` for the appropriate filesystem |
| `WatchService` | `java.nio.file.WatchService` | Service and queue of signalled `WatchKey` instances |
| `Path` | `java.nio.file.Path` | A `Watchable` object on which `register(...)` can be called |
| `WatchKey` | `java.nio.file.WatchKey` | Registration token for an object, holding pending events |
| `WatchEvent<?>` | `java.nio.file.WatchEvent` | An event with `kind()`, `count()`, and `context()` |
| `StandardWatchEventKinds` | `java.nio.file.StandardWatchEventKinds` | Standard event kinds: CREATE/MODIFY/DELETE/OVERFLOW |
| `TimeUnit` | `java.util.concurrent.TimeUnit` | Time unit for `poll(timeout, unit)` |

Three concepts must be distinguished:

1. **`WatchService`** is not directly an event for a specific file. It holds keys that are ready to be processed.
2. **`WatchKey`** does not correspond to only a single event; one key for **a registration** may contain **multiple pending `WatchEvent`s**.
3. **`WatchEvent`** describes the *kind*, *context*, and *count* of an observed change. It is **not an immutable transaction record** of the file system.

A `Path` object can be registered with multiple watch services. Each registration returns a key associated with that service. When a directory is already registered with the same service and is registered again, the Javadoc describes updating the set of watched event kinds and returning the corresponding registration's key; there is no need to create a new service for each event kind.

## 3. Step 1 — Create a WatchService for the Appropriate File System

Basic usage:

~~~java
Path directory = Path.of("inbox");

try (WatchService watcher =
        directory.getFileSystem().newWatchService()) {
    // Register and receive events inside this block.
}
~~~

This is an **illustrative snippet**; you must import `java.nio.file.Path` and `WatchService`, and handle `IOException`.

Why `directory.getFileSystem().newWatchService()`?

- A `Path` may belong to the default filesystem or to another provider.
- A `WatchService` is created by the filesystem and bound to its corresponding provider.
- Using a watch service from an incompatible provider to register a `Path` can fail; do not assume all providers are compatible.
- `FileSystem.newWatchService()` is an **optional operation** for file systems in general and may throw `UnsupportedOperationException` if unsupported. According to the Java 21 Javadoc, the default filesystem provider supports creating a watch service; other providers still need to be checked.

`WatchService` implements `Closeable`, so use `try-with-resources` to **close it when finished**. This is especially important for long-running services and the OS handles/resources held by the watcher.

### 3.1. No Need to Create a New Watcher per File

Typically, an application can create **one WatchService for a group of directories on the same filesystem**, then register multiple `Path`s with that service and manage the `WatchKey`s. The watcher monitors **entries inside directories**, not by opening/reading each file individually.

If the goal is to monitor `report.txt`, the usual approach is to **register the parent directory** and filter for events whose `context()` matches the name `report.txt`. You should not assume you can directly register a regular file with `Path.register` on the default provider: the Java 21 Javadoc describes registering an **existing directory** to watch its entries.

## 4. Step 2 — Register a Directory with `Path.register`

Example registering three event kinds:

~~~java
WatchKey key = directory.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_MODIFY,
        StandardWatchEventKinds.ENTRY_DELETE);
~~~

This is an illustrative snippet assuming `Path directory` and `WatchService watcher` have already been created.

**Basic requirements:**

- `directory` must point to an existing, accessible directory.
- `watcher` must be open and compatible with the directory's filesystem.
- The requested event kinds must be supported by the provider.
- Possible exceptions include `IOException`, `NotDirectoryException` (a subtype when chosen by the provider), `UnsupportedOperationException` for unsupported options/events, and `ClosedWatchServiceException` if the watcher is already closed.
- Events are observed **after registration**; do not treat registration as returning a list of existing files.

There is another overload taking an array of kinds and `WatchEvent.Modifier...`. Java SE 21 **does not define any standard modifiers** for this registration; modifiers may be provider-dependent. Introductory lessons should use `register(watcher, ENTRY_...)` rather than relying on non-universal modifiers.

### 4.1. Standard Event Kinds

| Kind | Meaning | `context()` | `count()` |
| --- | --- | --- | --- |
| `ENTRY_CREATE` | An entry is created **or moved into** the directory | Relative `Path` to the entry name | Per Javadoc: `1` |
| `ENTRY_DELETE` | An entry is deleted **or moved out of** the directory | Relative `Path` to the entry name | Per Javadoc: `1` |
| `ENTRY_MODIFY` | An entry in the directory is observed as modified | Relative `Path` to the entry name | May be `1` or greater |
| `OVERFLOW` | The provider knows events were lost/discarded | Provider-dependent, may be `null` | May be greater than `1` |

**`OVERFLOW` does not need to be registered explicitly** and can still be returned. When it appears, the program **can no longer be sure it has seen every change**; it should rescan/reconcile the directory state according to policy.

### 4.2. Renames and Moves Do Not Have a Separate Standard Event Kind

`StandardWatchEventKinds` has no standard `ENTRY_RENAME` event. A file moved **out of** a directory may generate `ENTRY_DELETE` at the source; an entry moved **into** a directory may generate `ENTRY_CREATE` at the target. Exact rename mapping also depends on the filesystem/provider.

Do not build code on the assumption that you will always receive an exact CREATE/DELETE pair, in order, with a transaction ID. `WatchService` is a mechanism for **notifying about observed changes**, not a detailed transaction log.

## 5. Step 3 — Receive Keys via `poll` or `take`

When an event related to a directory is detected, its `WatchKey` may be **marked signalled** and placed onto the `WatchService` queue.

### 5.1. Three Ways to Retrieve a Key

| Method | When No Key Is Available | Suitable For |
| --- | --- | --- |
| `watcher.poll()` | Returns `null` immediately | Loops integrated with other work requiring an immediate check |
| `watcher.poll(timeout, unit)` | Waits up to the timeout, then returns `null` if still none | Workers with a timeout or needing periodic stop-signal checks |
| `watcher.take()` | Waits until a key is available | Dedicated thread listening continuously |

Note that `poll(timeout, unit)` and `take()` can throw `InterruptedException` if the thread is interrupted; they throw `ClosedWatchServiceException` if the watcher is closed. If using `take()` in a dedicated thread, design a controlled way to stop the thread via close/interruption rather than an unbreakable `while(true)` loop.

Example:

~~~java
WatchKey key = watcher.poll(5, TimeUnit.SECONDS);
if (key == null) {
    // Wait timed out; NO key was returned.
}
~~~

This is an illustrative snippet requiring `TimeUnit` and handling `InterruptedException`. **`null` does not mean the file system will never change**; it only reflects the state of the queue during the wait period.

### 5.2. WatchService Returns a **Key**, Not Directly a `WatchEvent`

~~~text
WatchService queue:
    keyA -> event list [CREATE, MODIFY]
    keyB -> event list [DELETE]
    ...
~~~

Conceptual diagram. A registered directory can receive multiple events while its key is already signalled. Therefore:

- Retrieve a key via `poll` / `take`.
- Call `key.pollEvents()` to retrieve and consume all currently pending events.
- Process each event based on its `kind` and `context`.
- **Call `key.reset()` after processing**, if the key is still valid.

Do not mistake a single `poll()` call returning a key for "definitely only one file changed."

## 6. Step 4 — Read `WatchEvent` and Construct the Full Path

For the three `ENTRY_*` kinds, `event.context()` is a `Path` name **relative to the registered directory**. It is **not a full absolute path**, and for an `OVERFLOW` event the context may be `null`.

A type-safe event-reading snippet:

~~~java
for (WatchEvent<?> event : key.pollEvents()) {
    WatchEvent.Kind<?> kind = event.kind();

    if (kind == StandardWatchEventKinds.OVERFLOW) {
        // Some events were lost: directory needs evaluation/rescan.
        continue;
    }

    if (event.context() instanceof Path relative) {
        Path watchedDirectory = (Path) key.watchable();
        Path affected = watchedDirectory.resolve(relative);

        System.out.println(kind.name() + ": " + affected);
    }
}
~~~

This is an **illustrative snippet** where `key` comes from a watcher of `Path` directories; it requires importing `WatchEvent`, `WatchKey`, `Path`, and `StandardWatchEventKinds`. Checking `instanceof Path` prevents blindly casting the context of `OVERFLOW` or other events to `Path`.

**Why use `key.watchable()`?** Because with a watcher monitoring multiple directories, an event comes from **a specific registration**. `key.watchable()` returns the registered object, typically the directory `Path`. Only by combining it with `relative` do you get the affected file name.

For example, if `directory = /srv/inbox` and `context = note.txt`, the full name constructed with `directory.resolve(context)` is `/srv/inbox/note.txt` (this is an example of path construction, not an assertion that the file still exists).

### 6.1. Do Not Treat an Event as an Immutable Snapshot

An `ENTRY_MODIFY` event does not guarantee that the file write operation has finished. The Javadoc warns that when receiving a MODIFY event, another program **may still be writing**. Therefore:

- Before reading the file, consider a wait/upload-completion policy or a write-temp-then-rename protocol.
- When opening the file, still handle `IOException` / `NoSuchFileException`.
- If a file was just deleted, `ENTRY_DELETE` provides the **old name**; you cannot expect `Files.readString(deletedPath)` to still succeed.
- Do not treat `CREATE` as a guarantee that the file has been fully written; a file may have just been created empty while the writer appends content later.
- Do not use `WatchEvent.count()` to infer the exact number of logical application writes.

## 7. Step 5 — Call `WatchKey.reset()` at the Right Time

**This is the decisive step for receiving subsequent events.**

According to the `WatchKey` state model:

~~~text
register()
    |
    v
  READY
    |
    | change detected
    v
  SIGNALLED ----> WatchService queue
    |                     |
    | <--- poll()/take() --|
    |
    | pollEvents() and process
    | reset()
    v
  READY (if key is still valid)
    |
    | new event arrives
    v
  SIGNALLED ...

CANCELLED / CLOSED / no longer accessible
    |
    v
  INVALID
~~~

**When a key is signalled and has not yet been reset**, new events may continue to accumulate on the key, but the key is **not re-queued** again. Thus, forgetting `reset()` can make your application appear to "only receive notifications the first time."

Core loop pattern:

~~~java
WatchKey key = watcher.take();

for (WatchEvent<?> event : key.pollEvents()) {
    // Classify and process each event.
}

boolean valid = key.reset();
if (!valid) {
    // Registration is no longer valid: remove key, or decide whether to re-register.
}
~~~

This is an **illustrative pattern**; `InterruptedException`/other errors must be handled and `watcher` must already be created. The pattern above is brief to emphasize the lifecycle; the runnable example in Section 9 handles timeouts and `OVERFLOW`.

### 7.1. When Does `reset()` Return False?

If the registration has been cancelled, the watcher was closed, or the watched object is no longer available according to the provider, `key.reset()` may return `false`. In that situation:

- Do not continue assuming the watcher is still monitoring the directory.
- Remove the key from your management table if tracking multiple directories.
- If the directory is recreated after deletion, a **new registration** may be required; do not expect an invalid key to recover automatically.
- Do not call `reset()` and ignore its boolean return value indefinitely in a long-running service.

### 7.2. `cancel` vs. `close`

| Operation | Effect |
| --- | --- |
| `key.cancel()` | Cancels **one registration**; the corresponding key becomes invalid |
| `watcher.close()` | Closes the **entire WatchService**, invalidating all associated keys and releasing the service |
| `key.isValid()` | Checks whether the key is currently still valid |
| `key.watchable()` | Returns the registered object even after the key is cancelled |

Per the Javadoc, a key already queued at the time of `cancel()` may **remain in the queue** until polled/taken; pending events may also still be readable. Therefore, receiving a key from the queue **does not imply that the key is still valid**.

When the service closes, threads waiting in `take()` or `poll(timeout)` may receive `ClosedWatchServiceException`. This is a useful shutdown mechanism, though care must be taken not to confuse it with normal file-change errors.

## 8. Event Ordering and Reliability: Understanding the Exact Limits

A program might observe:

~~~text
ENTRY_CREATE note.txt
ENTRY_MODIFY note.txt
ENTRY_MODIFY note.txt
ENTRY_DELETE note.txt
~~~

This is **one possible illustration**, not a promise of notification order and count across all platforms.

### 8.1. A Single Write Can Produce Multiple MODIFY Events

Depending on the filesystem and how an application writes, a single write operation may result in one or more `ENTRY_MODIFY` events, and events may be **coalesced** using `event.count()`. Per the Javadoc, `ENTRY_MODIFY` has `count >= 1`. Do not use the number of received MODIFY events to count exact file saves.

### 8.2. Events May Arrive Late, Be Coalesced, or Be Missing

The `WatchService` Javadoc emphasizes platform dependence:

- Some providers use native notifications; others detect changes by polling.
- Detection timing, latency, and event ordering can vary.
- A file created and deleted very quickly may not be detected by a polling provider.
- For some filesystems not on a local device, changes from remote systems may **not be guaranteed** to be detected.
- Providers have queue capacity limits; when events are lost and the provider knows it, it generates `OVERFLOW`.

Do not turn `WatchService` into the sole source of truth for a business requirement demanding **zero lost records**. When correctness matters, combine notifications with **reconciliation/snapshots** of actual state and data-system identity/versioning mechanisms.

### 8.3. `OVERFLOW` Requires Reconciliation, Not Ignoring

~~~java
if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
    // Mark directory state as needing resynchronization.
    // Rescan contents and reconcile with stored index/state.
}
~~~

This is an illustrative pattern. `OVERFLOW` might not contain a `Path`. A program should not cast `event.context()` to a filename when encountering `OVERFLOW`.

If an application maintains a file index, a sensible way to handle overflow is to **mark the index untrusted, rescan according to policy, update the index, and continue watching**. You must guard against races between scanning and incoming events, without implicitly assuming a single scan is transactional.

## 9. Runnable Java 21 Program: Register, Receive CREATE/MODIFY/DELETE, and Cancel

The following program creates **an isolated temporary directory** and a file `note.txt`. On the same thread, it:

1. Creates a `WatchService` using the directory's filesystem.
2. Registers the directory with the three standard events and obtains a `WatchKey`.
3. Creates the file and waits for the corresponding `ENTRY_CREATE`.
4. Writes content and waits for `ENTRY_MODIFY`.
5. Deletes the file and waits for `ENTRY_DELETE`.
6. Cancels the registration and verifies the key is invalid.
7. Closes the `WatchService` and cleans up the resources created by the program.

Because this tests filesystem behavior, it uses `poll(timeout)` for up to 5 seconds for **each event**, rather than `Thread.sleep(...)` to assume an event has appeared. The `awaitEvent(...)` helper:

- Retrieves a key from the queue.
- Reads **all events** via `pollEvents()`.
- Checks kind, relative context, and registered directory.
- Calls `reset()` after each event batch.
- Throws an error on invalid key/overflow, since the demo has no rescan mechanism.
- Returns `false` if the timeout expires without seeing the expected kind and name.

This snippet intentionally **does not build a full production monitor**. Other providers may not detect MODIFY the same way as the Windows default filesystem, so the stdout below is explicitly noted as **actual output on the tested environment**, not mandatory output on every OS.

Create `src/main/java/demo/WatchRegistrationExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.concurrent.TimeUnit;

public final class WatchRegistrationExample {
    private WatchRegistrationExample() {}

    private static boolean awaitEvent(WatchService watcher,
            Path expectedDirectory, Path expectedName,
            WatchEvent.Kind<Path> kind, long timeoutMillis)
            throws IOException, InterruptedException {
        long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

        for (;;) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                return false;
            }

            WatchKey key = watcher.poll(remaining, TimeUnit.NANOSECONDS);
            if (key == null) {
                return false;
            }

            boolean found = false;
            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                    throw new IOException("Overflow: rescan directory required");
                }
                if (event.kind() == kind
                        && event.context() instanceof Path relative
                        && relative.equals(expectedName)
                        && key.watchable().equals(expectedDirectory)) {
                    found = true;
                }
            }

            if (!key.reset()) {
                throw new IOException("WatchKey was invalidated");
            }
            if (found) {
                return true;
            }
        }
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {
        Path directory = Files.createTempDirectory("watch-lesson-");
        Path target = directory.resolve("note.txt");
        try {
            try (WatchService watcher =
                    directory.getFileSystem().newWatchService()) {
                WatchKey registration = directory.register(watcher,
                        StandardWatchEventKinds.ENTRY_CREATE,
                        StandardWatchEventKinds.ENTRY_MODIFY,
                        StandardWatchEventKinds.ENTRY_DELETE);

                System.out.println("watchable-is-directory="
                        + directory.equals(registration.watchable()));
                System.out.println("key-valid-after-register="
                        + registration.isValid());

                Files.createFile(target);
                System.out.println("create-event="
                        + awaitEvent(watcher, directory, target.getFileName(),
                                StandardWatchEventKinds.ENTRY_CREATE, 5000));

                Files.writeString(target, "hello",
                        StandardCharsets.UTF_8,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING);
                System.out.println("modify-event="
                        + awaitEvent(watcher, directory, target.getFileName(),
                                StandardWatchEventKinds.ENTRY_MODIFY, 5000));

                Files.delete(target);
                System.out.println("delete-event="
                        + awaitEvent(watcher, directory, target.getFileName(),
                                StandardWatchEventKinds.ENTRY_DELETE, 5000));

                registration.cancel();
                System.out.println("key-valid-after-cancel="
                        + registration.isValid());
            }
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Compile/run from the directory containing `src/` on JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/WatchRegistrationExample.java
java -cp out demo.WatchRegistrationExample
~~~

**Exact stdout on the tested default Windows filesystem:**

~~~text
watchable-is-directory=true
key-valid-after-register=true
create-event=true
modify-event=true
delete-event=true
key-valid-after-cancel=false
~~~

### 9.1. Explaining the Stdout

**`watchable-is-directory=true`:** `WatchKey.watchable()` is the registered directory `Path`. This is the basis for combining `event.context()` into a path within the directory.

**`key-valid-after-register=true`:** a newly registered `WatchKey` is currently valid.

**`create-event=true`:** after `Files.createFile(target)`, the watcher returns an `ENTRY_CREATE` event with context `note.txt` relative to the registered directory. The program **waits for the actual event**, rather than merely checking file existence.

**`modify-event=true`:** after `Files.writeString(...)`, the test file system sent `ENTRY_MODIFY`. Other providers may coalesce or not detect similarly; timeouts and platform dependence must be handled.

**`delete-event=true`:** after `Files.delete(target)`, the program received `ENTRY_DELETE` with the matching name.

**`key-valid-after-cancel=false`:** cancelling the key via `cancel()` makes the registration invalid. This is an explicit action, without needing to delete the directory itself to demonstrate it.

### 9.2. Limitations of the Demo Helper

The helper uses `throw new IOException(...)` on `OVERFLOW` or invalid key so it **does not falsely report that the data index is still complete**. In a production application, a rescan and re-registration mechanism is needed instead of simply exiting.

The 5-second timeout is a **test waiting limit**, not a Javadoc guarantee that every event will arrive within 5 seconds. On slow providers, remote storage, or event-restricted systems, one of the observed lines may print `false`. In that case, review provider support and testing policy; do not treat one machine's stdout as a universal contract.

The code verifies event content without printing the temporary directory's absolute path, because the random name from `createTempDirectory` differs on every run. All files are created inside an isolated temporary directory; the program does not modify existing files outside that scope.

## 10. Continuous Watch Loop of a Real Service

For a long-running application, instead of creating/modifying/deleting in `main`, a dedicated event-receiving thread can use the following pattern:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WatchKey key = watcher.take();
    Path dir = (Path) key.watchable();

    for (WatchEvent<?> event : key.pollEvents()) {
        if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
            // Mark dirty/rescan dir: some events may have been lost.
            continue;
        }

        if (event.context() instanceof Path relative) {
            Path changed = dir.resolve(relative);
            // Enqueue a job to inspect the current state of changed.
        }
    }

    if (!key.reset()) {
        // Remove invalid key and decide whether to re-register.
    }
}
~~~

This is an **illustrative loop pattern**, not a standalone program: `watcher` must be declared and opened, and code must handle `InterruptedException`, `ClosedWatchServiceException`, and stop cleanly. Event processing should be **fast**, offloading heavy work to a bounded worker queue to avoid event backlogs and `OVERFLOW`.

### 10.1. Rules for Long-Running Processing

- **Always reset after processing a key.** If a handler throws an exception, have a `try/finally` or explicit handling policy so you do not accidentally skip resetting forever.
- **Do not reset before finishing processing received events** in multi-threaded designs consuming the same key; doing so can cause the same registration to be processed concurrently. The Javadoc advises resetting only **after** finishing processing the key's events.
- **Check `key.isValid()` / the result of `reset()`** before assuming the directory is still being watched.
- **Do not block indefinitely without a shutdown plan.** Closing the service wakes waiting threads with `ClosedWatchServiceException`; interruption must also follow the cancellation policy.
- **Do not treat an event as the sole unit of work.** For files with multiple MODIFY events, you can debounce/coalesce at the application layer and read current state once, while preserving error/overflow detection policies.
- **Do not broadcast unchecked filenames** as trusted data to high-privilege consumers. A file may be swapped via symlink/rename between event receipt and opening.

### 10.2. `InterruptedException`

In a method declaring `throws InterruptedException` (such as the runnable example), Java can propagate the error to the caller. In a worker loop that catches it itself:

~~~java
try {
    WatchKey key = watcher.take();
    // Process key.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Exit loop and release resources according to policy.
}
~~~

This is an illustrative snippet. Do not swallow the interruption and continue an infinite loop. Once `Thread.currentThread().interrupt()` is called, callers need to observe the interrupt status to terminate/propagate properly.

## 11. Watching Multiple Directories, Not Just One

A single `WatchService` can receive keys from multiple registered directories. Pattern for storing the association:

~~~java
Map<WatchKey, Path> watched = new HashMap<>();

WatchKey alphaKey = alpha.register(watcher,
        StandardWatchEventKinds.ENTRY_CREATE);
watched.put(alphaKey, alpha);

WatchKey betaKey = beta.register(watcher,
        StandardWatchEventKinds.ENTRY_CREATE);
watched.put(betaKey, beta);

// When polling/taking a WatchKey:
// Path sourceDirectory = watched.get(key);
// If reset() returns false: watched.remove(key);
~~~

This is an illustrative snippet assuming `Path alpha`, `beta`, and `WatchService watcher`; `Map` and `HashMap` must be imported. For `Path` directories, you can also obtain `(Path) key.watchable()` directly. A `Map` table is useful if the application needs additional metadata, job IDs, or per-registration policies.

**When a registered directory is deleted or becomes unavailable**, its key may automatically become invalid. Even if a directory is renamed/moved, behavior can be provider-dependent; `key.watchable()` is not guaranteed to remain an existing path forever. You must handle lost keys and re-registration with valid paths if required by the business logic.

## 12. WatchService Does Not Automatically Watch Recursively

This is an important limitation of the **single-directory registration** model:

~~~text
project/                  Registered with WatchService
  README.md               Events seen directly in project/
  src/                    Events seen for creating/deleting entry src/
    App.java              Does NOT automatically watch App.java if src/ is unregistered
~~~

If all subdirectories must be watched, the application must manage **registering each required directory**:

1. Register the root directory.
2. Traverse initial subdirectories and register each one.
3. When receiving `ENTRY_CREATE` for an entry that appears to be a new directory, check its actual state and register that directory.
4. If the new directory already contains children when the event is received, you may need to scan/register descendants immediately.
5. When a directory disappears or its key becomes invalid, remove it from the management table.
6. On `OVERFLOW`, rescan/reconcile the tree and register any missing directories.

**There is a race during bootstrap:** files can change between "initial tree traversal" and "registration." Neither registering first nor scanning first turns the two operations into an atomic snapshot. For accurate inventory, design event/scan merging and repeatable reconciliation, or rely on storage snapshot/journal mechanisms when stronger guarantees are required.

### 12.1. Recursive Watching and Symbolic Links

If you plan to register all subdirectories, determine a policy for **whether to follow symlinks**. Following links can:

- Lead the watcher **outside the initial root**.
- Create cycles or multiple aliases to the same directory.
- Greatly increase the number of registrations.
- Create risks of accessing/deleting data outside the permitted scope.

`Files.walkFileTree` (when used to find directories to register) has `maxDepth` and `FileVisitOption.FOLLOW_LINKS`, but **depth limits alone are not a sandbox**. Do not copy a recursive registration example with `FOLLOW_LINKS` into a user-specified file-management application without a safety policy.

## 13. When an Accurate File Catalog Is Needed, WatchService Is Only a Signal

An application can maintain an index:

~~~text
Register watch + initial inventory
            |
   receive CREATE / MODIFY / DELETE
            |
   mark path as needing update
            |
   read/verify actual state
            |
   update versioned index
            |
   OVERFLOW -> rescan/reconcile
~~~

This is an illustrative architecture, not a protocol guaranteeing transactions.

Reasons why events cannot be treated as the sole complete data source:

- Events can be coalesced or detected late.
- `OVERFLOW` can occur.
- Remote changes may go undetected.
- A directory/file may change **after** the event occurs but **before** the application reads it.
- A file may be created and deleted between polls with no snapshot at the intermediate time.

Therefore, when processing new files:

- Consider an uploader strategy of **writing a temporary file then renaming** to signal "ready" based on an explicit protocol, not just `ENTRY_CREATE`.
- Handle disappearing files, permission errors, partially written bytes, and replaced files.
- If zero data loss must be guaranteed, use a durable queue, journal, transactional storage, or reconciliation suited to your system. `WatchService` **does not promise** all changes like a durable event log.

## 14. Common Mistakes

| Misconception / Error | Consequence | Correct Approach |
| --- | --- | --- |
| "WatchService watches individual files by registering regular files" | Does not match the standard `Path.register` contract for directories | Register the parent directory, filter `context` |
| Registering after a file was created and expecting an old CREATE | No replay mechanism for pre-existing entries | Scan initial catalog separately |
| Calling `watcher.take()` once and exiting | Only processes one batch | Loop until controlled stop |
| Treating each `WatchKey` as a single event | Misses other events in `pollEvents()` | Iterate through the entire event list |
| Forgetting `key.reset()` | Signalled key is not re-queued | Reset after processing and check boolean |
| Resetting before threads finish processing the key | Same registration may be processed concurrently | Coordinate consumers, reset after processing |
| Blindly casting every `context()` to `Path` | `OVERFLOW` has null or provider-specific context | Check kind and context type |
| Assuming every `ENTRY_MODIFY` means the file is completely written | Reading partial files or hitting races | Write-completion protocol/re-verify |
| Thinking MODIFY count equals number of writes | Coalescing and platform differences | Reconcile current state |
| Ignoring `OVERFLOW` | Lost events without knowing the index is stale | Mark dirty and rescan |
| Thinking `WatchService` is automatically recursive | Misses changes in subdirectories | Register each required directory |
| Using `Files.walk` during bootstrap without closing the stream | Leaks directory resources | Try-with-resources |
| Trusting remote/network FS to always emit events | Sync breaks when remote changes go undetected | Verify provider and have a fallback |
| Ignoring `reset() == false` | Continuing to assume the key is valid | Remove key and re-register when appropriate |
| Not closing watcher on shutdown | Leaks OS resources / hangs threads | Try-with-resources / close |
| Treating `WatchService` as a security system | Symlinks/files can swap between event and open | OS permissions, path validation, TOCTOU protection |
| Using a continuous `poll()` busy loop | Wastes CPU | `take()` or `poll(timeout)` |
| Swallowing `InterruptedException` | Difficult to shut down the application | Propagate or restore interrupt and exit |
| Assuming rename is a standard kind | Misses actual events | Design around CREATE/DELETE and state reconciliation |

## 15. Exercises with Answers

**Question 1.** When you only want to know if `config.json` in `/app/config` has changed, should you register `config.json` or the parent directory?

**Answer:** Register `/app/config` with the required `StandardWatchEventKinds`, then compare `event.context()` with `Path.of("config.json")`. Event context for `ENTRY_*` is a relative path against the registered directory.

**Question 2.** Does `watcher.take()` return a `WatchEvent` directly?

**Answer:** No. It returns a signalled `WatchKey`; call `key.pollEvents()` to retrieve the list of accumulated events.

**Question 3.** What can happen if you forget `key.reset()`?

**Answer:** The key remains in the signalled state; new events may pile up, but the key is not re-queued, so the program appears to stop waking up.

**Question 4.** How do `poll()` and `poll(5, SECONDS)` differ?

**Answer:** `poll()` returns immediately and may be null; the timeout overload waits up to the specified duration before returning null.

**Question 5.** Does `ENTRY_CREATE` guarantee that the uploader has finished writing the file content?

**Answer:** No. The event only indicates that the entry was observed as created; the writer may continue writing afterward.

**Question 6.** Do two file edits always produce exactly two `ENTRY_MODIFY` events with `count=1`?

**Answer:** No. Providers can emit multiple events or coalesce them; `count` on MODIFY can be greater than one. Do not count logical saves by event count.

**Question 7.** What should you do upon encountering `OVERFLOW` with `context == null`?

**Answer:** Do not cast context to `Path`. Mark the tracked data as untrusted and rescan/reconcile the directory according to policy.

**Question 8.** After `key.cancel()`, what is `key.isValid()`?

**Answer:** `false`. Cancellation is permanent for that key; to continue watching, you must create a new registration.

**Question 9.** A watcher registers directory `root`; file `root/sub/a.txt` is modified. Are you guaranteed to receive an event for `a.txt`?

**Answer:** No. Registering `root` only watches direct entries; you must register `sub` separately to watch child files inside it.

**Question 10.** Does `WatchService` guarantee receiving all modifications on a remote filesystem and extremely short-lived files?

**Answer:** No. The Javadoc notes provider dependence, possible polling, and no guarantee of detecting changes made by remote systems.

**Question 11.** Why is `key.watchable()` needed when multiple directories are registered?

**Answer:** To identify the root directory for the events in that key; combine the directory with the relative context to obtain the relevant path.

**Question 12.** What role does `watcher.close()` play for a thread blocked in `take()`?

**Answer:** The service closes and keys become invalid; the waiting thread can be woken up with `ClosedWatchServiceException`, enabling proper shutdown implementation.

**Question 13.** Can `WatchService` alone guarantee an index stays 100% in sync under concurrent writes and overflow?

**Answer:** No. Snapshots/reconciliation, race handling, file-writing protocols, and other durable mechanisms are needed if zero data loss is required.

**Question 14.** When an application wants to minimize missed events at startup, are watch registration and initial scan automatically an atomic operation?

**Answer:** No. They are separate operations and files can change between them. The design must merge events with scans and reconcile according to policy.

## 16. Checklist and Official Sources

- [ ] Create `WatchService` from the directory's filesystem, and close the service when done.
- [ ] Register an **existing directory**, do not assume regular-file registration.
- [ ] Choose required kinds: `ENTRY_CREATE`, `ENTRY_MODIFY`, `ENTRY_DELETE`.
- [ ] Retrieve `WatchKey` via `poll`/`poll(timeout)`/`take` according to the threading model.
- [ ] Call `pollEvents()` and process all events in the key.
- [ ] For `ENTRY_*`, `context` is a relative `Path`; build the name using `key.watchable()` and `resolve(...)`.
- [ ] Handle `OVERFLOW` with rescan/reconciliation; do not cast null context to `Path`.
- [ ] Always call `key.reset()` after processing and check the result.
- [ ] Distinguish `key.cancel()` from `watcher.close()`.
- [ ] On shutdown, manage interruption and `ClosedWatchServiceException`.
- [ ] Do not assume a MODIFY event means the writer has finished.
- [ ] Do not assume identical event counts, ordering, or timing across OSes.
- [ ] Watch subtrees by managing registrations **per directory**; watch out for symlinks/cycles.
- [ ] Do not treat events as snapshots or a durable transaction log.
- [ ] If exact data synchronization is required, have scanning, reconciliation, overflow, and race handling.
- [ ] Use currently supported modern Java APIs; avoid provider-specific modifiers when unnecessary.

**Official sources (Java SE 21 and current Java guides):**

- [Java SE 21 — WatchService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchService.html): service lifecycle, queue, `poll`/`take`, platform limitations, and `OVERFLOW`.
- [Java SE 21 — WatchKey](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchKey.html): ready/signalled, `pollEvents`, `reset`, `cancel`, `isValid`, `watchable`.
- [Java SE 21 — WatchEvent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, `context`.
- [Java SE 21 — StandardWatchEventKinds](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): CREATE/MODIFY/DELETE/OVERFLOW.
- [Java SE 21 — Path.register](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)): registering a directory and event kinds.
- [Java SE 21 — FileSystem.newWatchService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystem.html#newWatchService()): creating a service from a filesystem provider.
- [Java SE 21 — ClosedWatchServiceException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/ClosedWatchServiceException.html): operations on a closed service.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/): guide to registration and notification handling.

**Conclusion:** `WatchService` operates on the model **register directory → key signalled → poll events → process → reset key**. To use it correctly, understand that events are only **notifications from the filesystem**, not data snapshots or guarantees against lost events. Manage `WatchKey` and `WatchService` completely, handle `OVERFLOW`, deliberately support multiple directories/subtrees, and rely on actual file state when making business decisions.
