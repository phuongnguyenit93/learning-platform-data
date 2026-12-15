# `WatchService` in Java: Event Loop Using `take()` or `poll()`

## 1. Objective: Receiving Filesystem Events Properly Without Busy-Looping

Suppose an application needs to monitor an input directory: when a new file appears, it updates a list; when a file is deleted, it removes it from the index; when a file is modified, it prepares for reprocessing. Java provides the **`java.nio.file.WatchService`** API, introduced in Java 7 and still supported in Java 17+.

The most important questions are not just "how to register for watching?", but:

- When there are no changes, **should the event-receiving thread wait or do other work**?
- What is the difference between `take()`, `poll()`, and `poll(timeout, unit)`?
- Why does `WatchService` return a **`WatchKey`** instead of individual `WatchEvent`s?
- Why must you call `key.pollEvents()` and then **`key.reset()`**?
- When should you stop the loop because a key became invalid?
- How do you exit safely when the user stops watching, the thread is interrupted, or the `WatchService` is closed?
- Should you assume one file edit produces only one event? What if `OVERFLOW` occurs?

**Main point:** `WatchService` is a **change notification source**; `take()`/`poll()` are how you retrieve a **signalled watch key** from the queue. To watch continuously, an application must design its own key-receiving loop, iterate over the events in the key, handle relevant events, **reset the key**, and terminate according to a clear lifecycle condition.

In this lesson, complete examples are written and verified on **Java 17+**. The content focuses on APIs that remain applicable today, without presenting obsolete techniques or relying on a single OS's specific behavior as a universal guarantee.

## 2. Architecture: From Watched Directory to Event

### 2.1. Creating a `WatchService`

```java
import java.nio.file.Path;
import java.nio.file.WatchService;

Path directory = /* directory chosen by the application */;
try (WatchService watcher =
        directory.getFileSystem().newWatchService()) {
    // Register and receive events here.
}
```

This is an **illustrative snippet inside a method**, not a standalone runnable program: `directory` must be declared and initialized. `WatchService` implements `Closeable`, so `try-with-resources` can be used to close the resource.

Another way on the default filesystem:

```java
WatchService watcher =
        java.nio.file.FileSystems.getDefault().newWatchService();
```

If `directory` belongs to a ZIP filesystem or another provider, choosing `directory.getFileSystem()` avoids mistakenly assuming the default provider's watcher works for every `Path`.

### 2.2. Registering a Directory with the Service

```java
import static java.nio.file.StandardWatchEventKinds.*;

WatchKey registration = directory.register(
        watcher,
        ENTRY_CREATE,
        ENTRY_MODIFY,
        ENTRY_DELETE);
```

This is an illustrative snippet; you must import `java.nio.file.WatchKey` and handle `IOException` if the provider encounters an error.

- `ENTRY_CREATE`: detects a new entry created in the registered directory.
- `ENTRY_MODIFY`: detects a modified entry; **does not mean the file has finished being written**.
- `ENTRY_DELETE`: detects a deleted entry.
- `OVERFLOW`: signals that **some events may have been lost/discarded**, implicitly supported; you do not need to pass `OVERFLOW` to `register`.

`directory.register(...)` returns a `WatchKey` representing the **registration**. After changes occur, the service signals the key; the consumer then retrieves the key from the queue via `take()` or `poll()`.

### 2.3. Service Returns Keys; Keys Hold Event Lists

```text
Register:
directory.register(watcher, ENTRY_CREATE, ENTRY_MODIFY, ENTRY_DELETE)
                                 |
                                 v
                          WatchKey in READY state
                                 |
                                 | change detected
                                 v
                          WatchKey in SIGNALED state
                                 |
                                 v
                   WatchService queue of KEYS
                                 |
                       take() / poll()
                                 |
                                 v
                           WatchKey key
                                 |
                         key.pollEvents()
                                 |
                    +------------+------------+
                    |            |            |
              ENTRY_CREATE ENTRY_MODIFY ENTRY_DELETE
                    |
               process each event
                    |
                 key.reset()
                    |
            key still valid? -> continue or stop
```

**Two-level queueing separation:** `watcher.take()` does not return a `WatchEvent` directly; it returns a **`WatchKey`**. `key.pollEvents()` is what returns the list of `WatchEvent<?>` accumulated for the watched object.

If `reset()` is omitted, a signalled key may fail to return to ready state to be properly queued for subsequent batches of events. This is a common mistake when writing watch loops.

## 3. `take()`: Waiting Until a Key Is Signalled

### 3.1. API and Meaning

```java
WatchKey key = watcher.take();
```

`WatchService.take()`:

- Retrieves and removes the **next watch key** from the queue.
- **Blocks (waits)** if no key is currently available.
- If a key is already in the queue, returns without waiting.
- May throw **`InterruptedException`** if the thread is interrupted while waiting.
- May throw **`ClosedWatchServiceException`** if the service is already closed or closed while waiting.
- Does not accept a timeout via the `take()` overload itself.

This is the appropriate choice for a **dedicated event-receiving worker**: no need for a loop calling `poll()` repeatedly while the directory is idle.

### 3.2. Typical Loop Using `take()`

```java
while (running) {
    WatchKey key = watcher.take();

    for (WatchEvent<?> event : key.pollEvents()) {
        // Process event; distinguish OVERFLOW.
    }

    if (!key.reset()) {
        // Registration is no longer valid.
        break;
    }
}
```

This is **illustrative code**; `running`, `watcher`, and the event processing policy must be defined by the application. The body needs to sit inside a method handling `InterruptedException` and watcher closure.

**Do not call `take()` on a UI thread or request thread** expecting it to always complete quickly. When there are no changes, `take()` can wait indefinitely; it belongs on a dedicated worker/thread or in an architecture with an explicit shutdown mechanism.

### 3.3. Event-Generation Flow Example

A test program might:

1. Register `ENTRY_CREATE` for an empty directory.
2. Start another thread, wait 150 ms, then create `blocking.txt`.
3. The main thread calls `watcher.take()` and waits.
4. When the key is signalled, read `key.pollEvents()`.
5. See context `blocking.txt`, process it, and call `key.reset()`.

**Do not rely on `Thread.sleep` in real applications to guarantee events will be detected.** Sleeping in the demo only helps observe the blocking mechanism. Event delivery timing is determined by the filesystem provider; events can be delayed or coalesced.

### 3.4. Stopping a Waiting `take()`

If the thread is interrupted, `take()` throws `InterruptedException`. If `watcher.close()` is called from another thread, threads waiting on `take()` are woken up with `ClosedWatchServiceException` per the API.

These are two common shutdown strategies; distinguish **expected shutdown** from **application errors**, and do not catch `RuntimeException` and loop forever.

## 4. `poll()`: Checking the Queue Immediately Without Waiting

### 4.1. API

```java
WatchKey key = watcher.poll();

if (key == null) {
    // No watch key in the queue at check time.
} else {
    // Process key.pollEvents(); then key.reset().
}
```

`WatchService.poll()`:

- **Does not wait** when the queue is empty.
- Returns `null` if no queued key is currently available.
- Returns a `WatchKey` if available, removing it from the queue.
- May throw `ClosedWatchServiceException` when the watcher is closed.
- Does not declare `InterruptedException` like the two waiting APIs.

`poll() == null` **does not mean the directory has no files**, does not mean there will never be events, and does not prove no changes happened earlier. It only states that **no key was waiting in the queue at the moment of the call**.

### 4.2. When to Choose `poll()`?

`poll()` fits when a thread has other work to do and wants to check for events at deliberate intervals:

```java
WatchKey key = watcher.poll();

if (key != null) {
    for (WatchEvent<?> event : key.pollEvents()) {
        // Process event.
    }

    if (!key.reset()) {
        // Handle expired registration.
    }
}

// Continue with other work.
```

This snippet is **illustrative** in a context with `watcher` and processing methods.

### 4.3. The Busy-Wait Pitfall

A loop like the following **should not be used by default**:

```java
while (running) {
    WatchKey key = watcher.poll();
    if (key == null) {
        continue; // Spins endlessly, continuously burning CPU.
    }
    // ...
}
```

When the directory is quiet, the loop can call `poll()` at a very high rate, consuming CPU without making events arrive any sooner.

**How to fix:**

- Use `take()` when a thread is dedicated to waiting for events.
- Use `poll(timeout, unit)` if you need both event waiting **and** periodic work updates.
- Or integrate `poll()` into an existing scheduler/event loop with a clear cadence, rather than an infinite spin loop.

Do not habitually add `Thread.sleep(1)` and assume everything is solved: it remains hard-to-tune manual polling and lacks the clean timeout/shutdown control built into `poll(timeout)`.

## 5. `poll(timeout, TimeUnit)`: Bounded Waiting

### 5.1. API

```java
import java.util.concurrent.TimeUnit;

WatchKey key = watcher.poll(2, TimeUnit.SECONDS);

if (key == null) {
    // No key returned within the maximum wait window.
} else {
    // Process events, then reset key.
}
```

`poll(long timeout, TimeUnit unit)`:

- If a key is already in the queue, it may return immediately.
- If the queue is empty, waits up to the specified duration.
- If the time expires without a key, returns `null`.
- Thread interruption while waiting may throw `InterruptedException`.
- Closing the `WatchService` while waiting may throw `ClosedWatchServiceException`.

**Unlike zero-arg `poll()`:** timed poll can wait, avoiding a busy-loop. **Unlike `take()`:** timed poll has a natural wakeup cadence to check timeouts, cancellation flags, or periodic tasks.

### 5.2. Comparison Table of the Three Key-Retrieval Methods

| Call | When Queue Is Empty | Value When No Key | `InterruptedException` | Use Case |
| --- | --- | --- | --- | --- |
| `take()` | Waits until key/interrupt/close | Never `null` due to timeout | Yes | Dedicated monitoring worker |
| `poll()` | Returns immediately | `null` | Not declared | Event loop with other work |
| `poll(2, SECONDS)` | Waits up to 2 seconds | `null` on expiration | Yes | Worker needing periodic stop/heartbeat checks |

**Note:** The table describes normal handling paths; `ClosedWatchServiceException` can still occur when the watcher is closed. All three calls return a **`WatchKey`**, not individual events.

### 5.3. Example Event Loop with a Wakeup Cadence

```java
while (!Thread.currentThread().isInterrupted()
        && running.get()) {

    WatchKey key = watcher.poll(1, TimeUnit.SECONDS);

    if (key == null) {
        // No key: can check shutdown signal,
        // update metrics, or perform housekeeping.
        continue;
    }

    for (WatchEvent<?> event : key.pollEvents()) {
        // Process event. On OVERFLOW, request rescan.
    }

    if (!key.reset()) {
        // One registration is no longer valid.
        break;
    }
}
```

This is **illustrative code**; `running` can be an `AtomicBoolean`, with exception/shutdown handling outside the loop. When there are **multiple registrations**, you cannot assume one invalid key means the entire watcher has no remaining work; you may need to remove that registration from a map and continue with the other keys.

### 5.4. Timeout Is Not "Lost Events"

`poll(1, SECONDS) == null` only reports that no key was retrieved before the wait deadline. Do not log "the file system missed an event" or treat a timeout like an `IOException`.

Conversely, `poll(timeout)` also **does not promise** that every filesystem change was detected within that exact timeout. Detection latency and quality can depend on native APIs or internal provider polling.

## 6. Standard Key Loop: Retrieve, Process, Reset, Check Validity

A short idiomatic example for a dedicated worker:

```java
for (;;) {
    WatchKey key = watcher.take();

    try {
        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                // Mark state untrusted and rescan.
                continue;
            }

            Path relativeName = (Path) event.context();
            Path affected = ((Path) key.watchable())
                    .resolve(relativeName);

            // Check kind and dispatch affected to appropriate handler.
        }
    } finally {
        if (!key.reset()) {
            // This registration is no longer valid.
            break;
        }
    }
}
```

This is **illustrative code** inside a method with `watcher`, `Path`, and proper imports/exception handling. It assumes **only one registered directory** and that handlers do not throw exceptions breaking the flow. When handling multiple keys, code must manage them individually and not break just because one key was cancelled.

Four important points:

1. **One key can contain multiple events.** `take`/`poll` is not an API to "get exactly one file event."
2. **`pollEvents()` drains all events currently accumulated** on the key at call time. It may return an empty list under certain conditions.
3. **`reset()` is called after processing** so the key returns to ready state or is re-queued if pending events exist.
4. **The boolean return value of `reset()` must be checked.** If `false`, the registration is invalid (due to cancel, inaccessible directory, closed watcher...); do not assume you can keep receiving events from that key.

### 6.1. WatchKey in READY and SIGNALED States

According to the `WatchKey` documentation:

- Upon registration, a key is in the **ready** state.
- When an event occurs, the key becomes **signalled** and is placed on the queue if not already signalled.
- New events arriving while a key is signalled can still accumulate, **but the key is not queued again merely for additional events**.
- Calling `reset()` returns the key to ready if no pending events remain; if pending events remain, the key may be placed back in the queue immediately.
- If the key is invalid, `reset()` returns `false`.

This explains why a single `take()` can return **a whole batch of events**, and why calling `reset()` is an indispensable step.

### 6.2. Why Not Reset Immediately After Taking the Key?

Wrong in intent:

```java
WatchKey key = watcher.take();
key.reset();              // Reset before processing events.
for (WatchEvent<?> event : key.pollEvents()) {
    // ...
}
```

Resetting too early makes it hard to coordinate a key across multiple consumers and can cause overlapping processing or inconsistent event-handling state. The API recommends **processing events first and resetting afterward**; when multiple threads pull keys, this is even more critical so two threads do not process events for the same registration simultaneously.

### 6.3. When a Handler Fails, Have a Clear Policy

If a handler throws an exception while iterating over events, the application must decide:

- Stop the watcher and report the error to the caller?
- Retry the event via a separate queue?
- Mark data out of sync and rescan the directory?
- Log/quarantine an unreadable file and continue?

Do not blindly `catch(Exception ignored)` and call `reset` as if every event succeeded. If using `finally` to reset, understand it only **restores the watch registration state**—it does not roll back failed business processing.

## 7. `WatchEvent`: `kind`, `count`, and `context`

### 7.1. `kind()` — Type of Change

```java
WatchEvent.Kind<?> kind = event.kind();

if (kind == StandardWatchEventKinds.ENTRY_CREATE) {
    // An entry was created.
} else if (kind == StandardWatchEventKinds.ENTRY_MODIFY) {
    // An entry was modified.
} else if (kind == StandardWatchEventKinds.ENTRY_DELETE) {
    // An entry was deleted.
} else if (kind == StandardWatchEventKinds.OVERFLOW) {
    // Events may have been lost; rescan.
}
```

This is **illustrative code**; `event` is a `WatchEvent<?>` obtained from `key.pollEvents()`.

`ENTRY_CREATE`/`ENTRY_MODIFY`/`ENTRY_DELETE` describe entry changes in the registered directory and cannot always deduce an exact business transaction. For instance, an application saving via a temp file and rename can produce a different event sequence than one writing directly to the old file.

### 7.2. `context()` — Relative Name Against the Registered Directory

For the three standard entry event kinds, the context is a **relative `Path`** from the registered directory to the modified entry.

```java
Path watchedDirectory = (Path) key.watchable();
Path name = (Path) event.context();
Path affected = watchedDirectory.resolve(name);
```

Explanation:

- `key.watchable()` typically returns the registered `Path` object itself.
- `event.context()` gives the relative entry name, e.g., `invoice.csv`.
- `resolve` combines them into a path within that directory.
- Do not use `Path.of(event.context().toString())` and treat it as an absolute path: the context **does not carry the full root**.
- Do not blindly cast context for `OVERFLOW`; handle `OVERFLOW` **before** extracting `Path`.

**Security warning:** A path reported by an event is neither proof that the entry still exists at processing time nor proof that the file is safe to read. The entry may have been deleted/renamed or replaced with a symlink; appropriate permission/containment and I/O checks are needed.

### 7.3. `count()` — Number of Times the Event Was Recorded

```java
int count = event.count();
```

An event may be **coalesced** multiple times and return `count() > 1`. Do not infer that each event in the list always corresponds to one write or one transaction. `count` provides observational info, but it is **not** the number of modified bytes and does not prove the file contents are complete.

### 7.4. `ENTRY_MODIFY` Does Not Report "File Is Ready"

Suppose a program writes 500 MiB to `upload.bin`. `WatchService` may receive `ENTRY_CREATE` and multiple `ENTRY_MODIFY` events **before that program closes its output stream**.

Therefore, do not catch a MODIFY event and immediately assume the file is complete for processing:

- If you control the producer, prefer **writing to a temp file and renaming/publishing** by contract; the consumer watches for the publish signal.
- If the producer is external, use a file-ready protocol, stable locks/metadata, or policy-based retries.
- If processing a file that may be actively written, accept incomplete results or design a different snapshot mechanism.

## 8. `OVERFLOW` and Lost Notifications

`WatchService` may receive events faster than the consumer processes them. Implementations may cap accumulated events; when the service knows events were discarded, it delivers `OVERFLOW`.

```java
if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
    // Do not trust that all events were received completely.
    // Mark directory/index as needing a rescan.
    scheduleRescan(watchedDirectory);
    continue;
}
```

This is an **illustration** using an application-defined `scheduleRescan`, not a JDK method; it is not standalone runnable code.

**Why rescan?** When events have been dropped, processing only the remaining events cannot accurately reconstruct all changes. You must re-read the actual state of the directory via `Files.list`, `Files.walk`, or `walkFileTree` depending on scope and rebuild/reconcile the index.

A sensible policy:

1. Mark the watcher state as **potentially incomplete**.
2. Queue the rescan task to a dedicated worker, avoiding a massive scan directly on the key-taking thread.
3. From the permitted root directory, re-read file state.
4. Reconcile against managed data/indexes.
5. Continue receiving events and processing new changes during sync.
6. Prevent misses in the gap between scanning and event handling (e.g., versions/snapshots/periodic scans).

No API guarantees that merely calling `reset()` will **recover lost events**.

## 9. Closing the Watcher, Interrupts, and Cancelling Registrations

### 9.1. `WatchService.close()`

`WatchService` is a resource that must be closed:

```java
try (WatchService watcher =
        directory.getFileSystem().newWatchService()) {
    // Register and event-receiving loop.
}
```

Calling `watcher.close()`:

- Closes the watcher.
- Invalidates associated keys.
- Wakes threads waiting in `take()` or `poll(timeout)`; they may receive **`ClosedWatchServiceException`**.
- Subsequent operations on the closed watcher may also throw this exception.
- `close()` on a watcher may throw `IOException`.

In an intentional shutdown mechanism, the watcher-closed exception can be an **expected** stop signal, not necessarily an error to retry. However, do not catch every `ClosedWatchServiceException` and continue an infinite loop.

### 9.2. `InterruptedException`

`take()` and `poll(timeout,unit)` are waiting methods that can be interrupted. In a worker thread, the standard pattern is:

```java
try {
    watchLoop(watcher);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Exit or report task cancellation state.
}
```

This is **illustrative code**; `watchLoop` is an application method declaring `throws InterruptedException`. If you catch `InterruptedException` and decide to stop, you usually need to **restore the interrupt flag** with `Thread.currentThread().interrupt()` before returning to higher layers.

Do not simply `catch (InterruptedException ignore) { }` and call `take()` again, as that can prevent the application from stopping properly when cancellation is requested.

### 9.3. `WatchKey.cancel()`

`registration.cancel()` cancels that specific **registration**; `registration.isValid()` transitions to `false`. It **does not close the entire WatchService** or cancel other registrations.

A queued key **may still remain in the queue even after being cancelled**; the consumer must check `isValid()` or `reset()` and handle it rather than assuming the queue is immediately empty.

### 9.4. Implicit Invalidation

A watch key may become invalidated if the watched directory is deleted or the filesystem becomes inaccessible. However, what happens when a directory is moved/renamed and what `key.watchable()` points to afterward are **implementation-dependent**; do not treat an old path as an immutable truth.

### 9.5. An Intentional Shutdown Pattern

A real service might store:

```java
private final AtomicBoolean running = new AtomicBoolean(true);
private final WatchService watcher;
private final Thread watchThread;
```

When stopping:

```java
running.set(false);
watchThread.interrupt();
watcher.close();
```

This is a **class-level sketch**, not a complete Java class. Lifecycle management is needed to prevent multiple start/stop calls, close the watcher in `finally` or `try-with-resources`, and wait for the worker to finish if required by the product.

If using `poll(timeout)`, you may reduce the need to close the watcher just to wake it by checking the flag periodically; if using `take()`, interrupt/close allows exiting without waiting for a future event.

## 10. Multi-Directory Event Loop: Don't Confuse One Key with the Whole Watcher

A single `WatchService` can manage multiple `WatchKey`s, each corresponding to a registration. When multiple directories are registered, the consumer must know which key belongs to which directory:

```java
Map<WatchKey, Path> directories = new HashMap<>();

WatchKey firstKey = firstDirectory.register(
        watcher, StandardWatchEventKinds.ENTRY_CREATE);

WatchKey secondKey = secondDirectory.register(
        watcher, StandardWatchEventKinds.ENTRY_CREATE);

directories.put(firstKey, firstDirectory);
directories.put(secondKey, secondDirectory);
```

This is **illustrative code** requiring imports for `Map`/`HashMap`/`WatchKey` and valid paths.

When receiving:

```java
WatchKey key = watcher.take();
Path directory = directories.get(key);

for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        // Rescan the appropriate directory.
        continue;
    }
    Path name = (Path) event.context();
    Path affected = directory.resolve(name);
    // Process affected.
}

boolean valid = key.reset();
if (!valid) {
    directories.remove(key);
}
```

This illustrates a larger loop, which should handle `directory == null` if a key is not in the map and define rescan/cancellation policies.

**If one key becomes invalid, do not assume you must stop watching all keys.** While the map still holds other registrations, the event loop can continue. If no registrations remain, stop the watcher or shut down the worker by design.

### 10.1. Watching a Directory Tree Is Not Automatically Recursive

`directory.register(watcher, ...)` registers **that directory**, not all subdirectories by default. A new file at `root/docs/a.txt` will not necessarily produce an event on `root`'s registration if `docs` is a subdirectory.

To watch an entire tree:

1. Walk existing subdirectories to register **each directory**.
2. Upon receiving `ENTRY_CREATE` for a new directory, verify it and register that directory.
3. Handle the race: files may be created inside the new directory **before child registration completes**; rescan if a complete index is needed.
4. When a directory is deleted, cancel/remove the invalid key.
5. Have a strategy to limit registration counts and OS resources.

Do not mistake `**` from `glob` for a recursive option of `WatchService`; those are two different mechanisms.

## 11. Platforms and Event Reliability

### 11.1. Implementation-Dependent Nature

The `WatchService` API may map to a native notification facility or an internal polling approach when no native facility exists. Consequently:

- **Event latency** may vary.
- **Event ordering** is not guaranteed uniform across all OSes/providers.
- One business action can produce multiple events.
- Very rapid events can be coalesced or missed by a coarse polling implementation.
- File modifications from remote machines on a network filesystem may not be supported for detection.
- Event queue overflow can emit `OVERFLOW`.

Do not build a guarantee like "every created file produces exactly one `ENTRY_CREATE` within 100 ms" based on a single run on a development machine.

### 11.2. Watchers May See Changes Before a File Is Finished

As noted for `ENTRY_MODIFY`, a file may still be being written. To process data reliably, design a **producer–consumer** contract. For example, the producer writes `report.partial`, closes the stream cleanly, and renames it to `report.ready`; the consumer processes `.ready` only after checking contents, permissions, and consistency.

Do not merely wait a fixed 50 ms and declare the file complete on all machines; storage/network can be much slower.

### 11.3. WatchService Is Not Durable Change History

`WatchService` is not a durable message queue, journal, or source of truth for all historical files. It does not automatically provide:

- Changes prior to registration.
- A transaction log to replay after a JVM crash.
- Guaranteed detection of all changes even when the application is down for a long time.
- Checkpoints guaranteeing exactly-once processing.
- Consistent state of an entire tree.
- Authorization to open a reported file.

If an accurate index is required, combine **initial state scanning and periodic reconciliation scans** with a watcher for fast reactions between scans.

### 11.4. Treat Events as "Signals to Re-Verify"

A resilient architecture typically treats `WatchEvent` as "this path **may have changed**" and inspects actual state:

```text
WatchEvent
    |
Extract relative path from context
    |
Resolve against watched directory
    |
Apply permissions and root/escape rules
    |
Inspect current file / metadata / ready state
    |
Update index or enqueue work
```

An `ENTRY_DELETE` event does not prove whether a file exists or is gone at the exact moment of processing: another program could have recreated the same name. Similarly, multiple MODIFY events do not imply multiple distinct content versions that must each be processed separately.

## 12. Standalone Java 17+ Program: `take`, `poll`, Timed Poll, Reset, and Cancel

The following complete program creates **an isolated temporary directory** and two subdirectories:

- `blocking`: demonstrates `take()` waiting for `ENTRY_CREATE` from a thread creating a file after 150 ms.
- `polling`: demonstrates `poll()` checking an empty queue, creating a file, using `poll(5, SECONDS)` to retrieve the key, checking `poll()` again after draining events, testing timeout, and then cancelling the registration.
- Both use **`pollEvents()` before `reset()`**, verify the relative name context, and treat `OVERFLOW` as a fail/rescan condition in the demo.
- Data is created and deleted **solely inside the program's temporary workspace**.
- Stdout prints only booleans, independent of random path names.

**Portability note:** The program requires a filesystem provider that supports `WatchService` and detects file creation events in the test directories. Full JDKs on standard local filesystems support this; on providers or remote storage that do not emit events or detect them too slowly, the example may time out in timed poll or wait on `take()`. This is an environment limitation noted in the API, not a promise that all providers respond within the timeframe.

Save file **`WatchServiceTakePollDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;

public final class WatchServiceTakePollDemo {

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static boolean sawExpectedCreate(WatchKey key, String expected) {
        boolean found = false;

        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == OVERFLOW) {
                throw new IllegalStateException(
                        "Event overflow; rescan required");
            }

            if (event.kind() == ENTRY_CREATE) {
                Path name = (Path) event.context();

                if (!name.isAbsolute()
                        && name.equals(Path.of(expected))) {
                    found = true;
                }
            }
        }

        if (!key.reset()) {
            throw new IllegalStateException(
                    "Watched directory is no longer valid");
        }

        return found;
    }

    static void takeExample(Path directory) throws Exception {
        try (WatchService watcher =
                directory.getFileSystem().newWatchService()) {

            directory.register(watcher, ENTRY_CREATE);

            AtomicReference<Throwable> writerError =
                    new AtomicReference<>();

            Thread writer = new Thread(() -> {
                try {
                    Thread.sleep(150);

                    Files.writeString(
                            directory.resolve("blocking.txt"),
                            "created", StandardCharsets.UTF_8);
                } catch (Throwable error) {
                    writerError.set(error);
                }
            }, "demo-file-creator");

            writer.start();

            boolean found = false;

            while (!found) {
                WatchKey key = watcher.take();
                found = sawExpectedCreate(key, "blocking.txt");
            }

            writer.join();

            check(writerError.get() == null,
                    "producer failed: " + writerError.get());

            System.out.println("take.sawCreate=" + found);
        }
    }

    static void pollExample(Path directory) throws Exception {
        try (WatchService watcher =
                directory.getFileSystem().newWatchService()) {

            WatchKey registration =
                    directory.register(watcher, ENTRY_CREATE);

            boolean initiallyEmpty = watcher.poll() == null;

            Files.writeString(
                    directory.resolve("timed.txt"),
                    "created", StandardCharsets.UTF_8);

            WatchKey received =
                    watcher.poll(5, TimeUnit.SECONDS);

            boolean sawCreate = received != null
                    && sawExpectedCreate(received, "timed.txt");

            boolean nonBlockingEmpty = watcher.poll() == null;

            boolean timedOut =
                    watcher.poll(150, TimeUnit.MILLISECONDS) == null;

            boolean validBeforeCancel = registration.isValid();

            registration.cancel();

            boolean invalidAfterCancel =
                    !registration.isValid();

            System.out.println(
                    "poll.initiallyEmpty=" + initiallyEmpty);
            System.out.println(
                    "poll.sawCreate=" + sawCreate);
            System.out.println(
                    "poll.nowEmpty=" + nonBlockingEmpty);
            System.out.println(
                    "poll.timeoutEmpty=" + timedOut);
            System.out.println(
                    "key.validBeforeCancel=" + validBeforeCancel);
            System.out.println(
                    "key.invalidAfterCancel=" + invalidAfterCancel);

            check(initiallyEmpty && sawCreate && nonBlockingEmpty
                    && timedOut && validBeforeCancel
                    && invalidAfterCancel,
                    "poll assertions");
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
                if (error != null) {
                    throw error;
                }

                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Path workspace =
                Files.createTempDirectory("watchservice-loop-");

        try {
            Path blocking = Files.createDirectory(
                    workspace.resolve("blocking"));

            Path polling = Files.createDirectory(
                    workspace.resolve("polling"));

            takeExample(blocking);
            pollExample(polling);

            System.out.println("checks=PASS");
        } finally {
            deleteTree(workspace);
        }

        System.out.println(
                "workspace.cleaned=" + !Files.exists(workspace));
    }
}
```

Compile and run with **JDK 17+** on a filesystem supporting `WatchService`:

```bash
javac -encoding UTF-8 WatchServiceTakePollDemo.java
java WatchServiceTakePollDemo
```

**Stdout verified with `javac`/`java` on the test environment:**

```text
take.sawCreate=true
poll.initiallyEmpty=true
poll.sawCreate=true
poll.nowEmpty=true
poll.timeoutEmpty=true
key.validBeforeCancel=true
key.invalidAfterCancel=true
checks=PASS
workspace.cleaned=true
```

### 12.1. Explaining the `take` Group

`take.sawCreate=true` demonstrates that the consumer thread actually received a key containing an `ENTRY_CREATE` event with context `blocking.txt`.

Because the program generates the event on another thread after the watcher was registered, the example demonstrates the waiting mechanism of `take()`. However, actual event delivery speed still depends on the provider.

### 12.2. Explaining the `poll` Group

- `poll.initiallyEmpty=true`: the newly registered test directory had no watch key in the queue when checked immediately.
- `poll.sawCreate=true`: after creating `timed.txt`, `poll(5, TimeUnit.SECONDS)` received the key containing the file creation event.
- `poll.nowEmpty=true`: after draining events and resetting, the next `poll()` returned no key.
- `poll.timeoutEmpty=true`: with no new changes, `poll(150, MILLISECONDS)` returned `null` upon timeout.
- `key.validBeforeCancel=true`: the registration remained valid after processing/resetting.
- `key.invalidAfterCancel=true`: cancelling via `cancel()` made the key invalid.
- `checks=PASS`: the key booleans satisfied the assertions in the run.
- `workspace.cleaned=true`: the entire temporary workspace created by the demo was cleaned up.

### 12.3. Why Doesn't the Program Print Exact Event Counts?

Operating systems and providers can emit events differently, even coalescing them; requiring that "a new file must have exactly one event in exact order within 100 ms" **is not a general `WatchService` contract**. The program checks the **necessary condition**—receiving a create event with the right context—rather than enforcing unspecified event counts or ordering.

### 12.4. Why Does the Demo Throw on `OVERFLOW`?

This small demo uses only a few files, so if `OVERFLOW` occurs, the check "observed all expected events" is no longer trustworthy. It throws `IllegalStateException` so the test does not **report a false pass**.

In a real application, switch to a **directory rescan and state reconciliation** strategy as in Section 8, rather than throwing and halting everything unrecoverably.

### 12.5. Why Does the Demo Use Two Separate Subdirectories?

Separating `blocking` and `polling` prevents events from one example from affecting the other. Files are created with fixed names inside a **fresh temporary workspace created on each run**, avoiding interference with user files or prior runs.

## 13. Designing Event Loops in a Real Service

### 13.1. A Dedicated Worker: `take()`

If the goal is an indexer reacting rapidly to events without periodic housekeeping:

```text
start()
   |
create WatchService, register directories
   |
worker loop:
    key = take()
    |
    process events, enqueue heavy work
    |
    reset key
    |
    registrations remaining? -> repeat
   |
close() / interrupt / clean shutdown
```

Advantage of `take()`: no periodic wakeups needed to poll an empty queue. Limitation: if periodic state checks are also needed alongside events, another scheduler or worker-stopping mechanism is required.

### 13.2. A Worker with Heartbeat: Timed `poll`

If periodic stop-flag checks, state sync, timeout metrics, or periodic rescans are needed:

```java
while (running.get()) {
    WatchKey key = watcher.poll(1, TimeUnit.SECONDS);

    if (key == null) {
        heartbeat();
        continue;
    }

    processEvents(key);
    if (!key.reset()) {
        unregister(key);
    }
}
```

This is **illustrative Java pseudocode**, not a standalone runnable class: `running`, `heartbeat()`, `processEvents()`, and `unregister()` belong to the application.

Advantage: wakes up at most every second to perform other work. Limitation: if `heartbeat()` or `processEvents()` runs too long on the worker itself, events will back up; offload heavy work to an appropriate executor/queue.

### 13.3. Event Loop with Multiple Work Sources: `poll()`

A scheduler handling both network/job queues and filesystem events can call `poll()` **on its existing cadence**, provided it does not busy-wait. If filesystem watching is the sole main responsibility, `take()` or timed poll is usually simpler and more CPU-efficient.

### 13.4. Do Not Block Key Retrieval with Heavy Processing

An application processing large files directly inside `for (WatchEvent<?> event : key.pollEvents())` can delay key retrieval, increasing the risk of `OVERFLOW`.

A better model:

1. The `WatchService` worker **retrieves and classifies events quickly**.
2. Push paths needing inspection into an application job queue.
3. Use an executor with bounded concurrency and queue limits.
4. Coalesce duplicate-path events into a single combined job if business rules permit.
5. Handle backpressure and rescanning when the queue is full or on `OVERFLOW`.
6. Close the watcher and worker according to service lifecycle.

Do not assume simply adding unbounded consumer threads increases reliability: multiple threads may contend over the same registration and must synchronize `reset()` ordering.

## 14. Common Mistakes and Fixes

| Mistake | Why Is It Wrong? | Correct Approach |
| --- | --- | --- |
| Calling `poll()` in a non-waiting `while(true)` loop | Causes **busy-wait**, wastes CPU | `take()` or `poll(timeout)` |
| Assuming `take()` returns individual file events | It returns a **WatchKey** | Iterate `key.pollEvents()` |
| Polling events without calling `key.reset()` | Key may not return to ready state | Reset **after processing** |
| Resetting immediately before processing | Breaks coordination across multiple consumers | Finish processing events, then reset |
| Ignoring the boolean return of `reset()` | Invalid registration treated as valid by loop | On false, drop key / stop as appropriate |
| Thinking `poll()==null` means directory has no files | Only means queue currently has no key | Scan state if needed |
| Treating timed poll timeout as an I/O error | Timeout is normal `null` result | Housekeeping or continue |
| Catching and swallowing `InterruptedException` | Worker resists cancellation | Restore interrupt flag, exit |
| Catching `ClosedWatchServiceException` and retrying forever | Watcher is closed and inactive | Stop/shut down properly |
| Thinking `cancel()` closes the whole service | Cancel only cancels one registration | Close `WatchService` separately |
| Seeing `ENTRY_CREATE` and assuming file is ready | Producer may still be writing | File-ready protocol/rename/check |
| Trusting one MODIFY per edit | Events can be coalesced or multiplied | Idempotent handling/debouncing |
| Ignoring `OVERFLOW` | Events may have been lost | Rescan and reconcile |
| Casting context to `Path` before checking kind | `OVERFLOW` does not share the same semantics | Check kind first |
| Treating context as an absolute path | Context is a **relative** path | Resolve against the corresponding directory |
| Registering root thinking all subtrees are watched | `WatchService` is not automatically recursive | Register each directory |
| Treating `WatchService` as a durable event journal | No replay promise after crash | Initial/periodic scans and reconciliation |
| Using event path as proof of access permission | Events do not perform authorization | Check root/permissions/I/O |
| Not closing the watcher | Leaks file watcher resources | `try-with-resources` or explicit close |
| Hardcoding event timings in tests | Provider/OS dependent | Test conditions with reasonable timeouts |

## 15. Testing the Event Loop

### 15.1. Minimum Test Scenarios

| Test | Objective |
| --- | --- |
| `poll()` on fresh watcher | Returns `null` when queue is empty |
| `take()` with producer on another thread | No busy-wait; receives key when event occurs |
| `poll(timeout)` with producer | Receives key when provider detects event |
| `poll(timeout)` with no producer | Returns `null` after wait period |
| `pollEvents()` after getting key | Reads registration events |
| `reset()` | Key remains valid while directory exists |
| `cancel()` | Key becomes invalid |
| Event context | Relative name against watched directory |
| `OVERFLOW` | Rescan logic and partial state handling |
| Interrupt waiting worker | Loop exits and preserves interrupt flag |
| Close watcher from another thread | Waiting consumer receives `ClosedWatchServiceException` |
| Delete watched directory | Key may become invalid; handling policy |
| Multiple directories | Key → directory map is accurate |
| Newly created subdirectory | Additional registration if recursive watching is desired |
| Repeated `ENTRY_MODIFY` | Idempotent handler; does not trust file completeness |
| Crash/restart | Scans current state to resynchronize |

### 15.2. Tests Should Not Assert a Fixed Event Count

`watcher.pollEvents()` may vary in event count and order across OSes or providers. Tests should look for **the right event kind and context**, not assert `events.size()==1` for every create/write/delete operation.

For `poll(timeout)`, tests need a **generous timeout** and a real supporting filesystem; in CI or remote mounts, avoid hanging indefinitely and allow skipping integration tests when a provider does not support the desired semantics.

### 15.3. Testing Shutdown and Overflow

There is no need to create millions of real files on disk just to force `OVERFLOW`. Separate event-handling logic into a testable method/component and use fake events or suitable abstractions to exercise the rescan branch.

Also test:

- Worker interrupted while waiting for a key.
- Watcher closed while worker is in `take()`.
- Key cancelled while still in the queue.
- Exception thrown from handler without losing reset/cleanup duties.
- Rapid multiple changes on the same file.
- Directory renamed or losing accessibility.

## 16. Review Questions

**Question 1.** Is `WatchService.take()` the same as `WatchService.poll()`?  
**Answer:** No. `take()` waits when the queue is empty, whereas `poll()` does not wait and can return `null` immediately.

**Question 2.** How does `poll(2, TimeUnit.SECONDS)` differ from `take()`?  
**Answer:** Timed poll waits at most two seconds and may return `null`; `take()` accepts no timeout.

**Question 3.** Do these three methods return a `WatchEvent` or a `WatchKey`?  
**Answer:** A **`WatchKey`**; to get the key's events, use `key.pollEvents()`.

**Question 4.** Why must `key.reset()` be called after processing?  
**Answer:** So the key can return to ready state / be re-queued for subsequent changes.

**Question 5.** What does `reset()` returning `false` mean?  
**Answer:** The registration is no longer valid. Drop the key or stop accordingly instead of continuing normal processing.

**Question 6.** Does `poll() == null` prove the directory is empty?  
**Answer:** No. It only indicates no key was waiting in the service queue at the moment of the check.

**Question 7.** Does `ENTRY_MODIFY` prove the file has finished writing?  
**Answer:** No. The writer may still be updating it; a file-ready policy/reconciliation is needed.

**Question 8.** When `OVERFLOW` occurs, is calling `reset()` alone enough to recover all events?  
**Answer:** No. You must flag possible event loss and typically rescan the actual filesystem state.

**Question 9.** What is `event.context()` for `ENTRY_CREATE`?  
**Answer:** A relative `Path` from the watched directory to the new entry. Resolve it with `(Path)key.watchable()` to form the full path in that directory.

**Question 10.** Does registering directory `root` automatically watch all subdirectories?  
**Answer:** No. Recursive watching requires managing registrations per directory and handling races.

**Question 11.** When a thread is inside `take()`, what happens if another thread calls `watcher.close()`?  
**Answer:** Per the API, threads waiting for a key will receive `ClosedWatchServiceException`.

**Question 12.** Are `cancel()` and `close()` the same?  
**Answer:** No. `cancel()` cancels one registration; `close()` closes the entire `WatchService` and invalidates its keys.

**Question 13.** Why shouldn't `WatchService` alone be relied upon to keep a file index 100% accurate?  
**Answer:** Events can be coalesced, lost on overflow, delayed, or unsupported on remote storage; initial/periodic scans and reconciliation are required.

**Question 14.** When should you choose timed poll over `take()`?  
**Answer:** When the same thread also needs to check a shutdown flag, heartbeat, or periodic tasks without waiting indefinitely.

## 17. Implementation Checklist

- [ ] Use `newWatchService()` from the appropriate filesystem provider.
- [ ] Register a real directory with `ENTRY_CREATE`, `ENTRY_MODIFY`, `ENTRY_DELETE` as needed.
- [ ] Distinguish the **WatchKey queue** from the key's `WatchEvent` list.
- [ ] Choose `take()` for a dedicated waiting worker, or `poll(timeout)` if periodic wakeups are needed.
- [ ] Do not create an unthrottled spinning `poll()` loop without a scheduler.
- [ ] When `poll()==null`, do not infer the directory has no files.
- [ ] Read `key.pollEvents()`, interpreting kind/context/count properly.
- [ ] Handle `OVERFLOW` via rescan/reconciliation.
- [ ] Call `key.reset()` **after processing**, checking for `false`.
- [ ] With multiple keys, store a key → directory map and drop individual invalid keys.
- [ ] Handle `InterruptedException` and `ClosedWatchServiceException` on shutdown.
- [ ] Close `WatchService` according to lifecycle via `try-with-resources`/`close()`.
- [ ] Do not treat `ENTRY_MODIFY` as file-ready or exactly-once.
- [ ] Decide whether to watch **one directory** or manage an **entire recursive tree**.
- [ ] Enforce policies for filesystem permissions, symlinks, root containment, and path traversal.
- [ ] Include initial scans and periodic reconciliation when completeness is required.
- [ ] Test create/modify/delete, timeouts, interrupts, cancels, invalid keys, and overflow.
- [ ] Do not hardcode event ordering, counts, or latency as universal guarantees.

## 18. Conclusion and Official Java Documentation

**A proper `WatchService` loop is not just a `take()` or `poll()` call.** You must understand the full `WatchKey` lifecycle:

```text
take() / poll() / poll(timeout)
              |
           WatchKey
              |
          pollEvents()
              |
    handle kind, count, context,
    OVERFLOW, access rights, file-ready
              |
           reset()
              |
      key still valid?
              |
        continue or stop
```

Choose:

- **`take()`** if the thread is dedicated to waiting for events and needs no timeout cadence.
- **`poll()`** if an event loop already has other work/schedulers and checks the queue without waiting.
- **`poll(timeout, TimeUnit)`** if you want bounded waiting to handle heartbeats, cancellation, or housekeeping.

All three return a **`WatchKey`**; you must iterate `pollEvents()` and call `reset()` after processing. For critical changes, use `WatchService` for **early detection** and use real-state scanning/reconciliation to **restore completeness** when needed.

### Current Official Documentation

- [Oracle Java SE 17 — `WatchService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchService.html): `take`, `poll`, timed poll, `close`, platform limitations.
- [Oracle Java SE 17 — `WatchKey`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchKey.html): `pollEvents`, `reset`, `cancel`, `isValid`, ready/signalled states.
- [Oracle Java SE 17 — `WatchEvent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, `context`, and relative paths.
- [Oracle Java SE 17 — `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `ENTRY_CREATE`, `ENTRY_MODIFY`, `ENTRY_DELETE`, `OVERFLOW`.
- [Oracle Java SE 17 — `Path.register`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)): how to register a directory.
- [Oracle Java SE 17 — `FileSystem.newWatchService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html#newWatchService()): creating a watcher on a provider.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching/): guide to using `WatchService` in modern Java.
