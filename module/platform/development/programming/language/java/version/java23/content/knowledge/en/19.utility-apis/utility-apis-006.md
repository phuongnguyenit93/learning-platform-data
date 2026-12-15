# `WatchService.maxEventsPerPoll` and Buffer Limits

`WatchService` detects changes in the file system and notifies applications via `WatchKey` and `WatchEvent`. When the file system generates events faster than the application retrieves or processes them, implementations can limit the number of pending events. If an implementation must discard events, it notifies the application via `StandardWatchEventKinds.OVERFLOW` so the application can reconcile against actual state.

In JDK 27, the `WatchService` documentation explicitly notes that JDK implementations buffer up to **512 pending events per registered watchable object** by default. This limit can be changed using the `jdk.nio.file.WatchService.maxEventsPerPoll` system property, set to a positive integer. This is a **JDK implementation note**, not a universal capacity guarantee across all `WatchService` providers.

## 1. API and Property Status

`WatchService`, `WatchKey`, `WatchEvent`, and `StandardWatchEventKinds` have been stable Java SE APIs since Java 7. They are neither incubator nor preview features. The `jdk.nio.file.WatchService.maxEventsPerPoll` system property was added in JDK 23 via JDK-8330077 and remains documented in JDK 27.

| Component | Status | Scope of Guarantee |
| --- | --- | --- |
| `WatchService`, `WatchKey`, `WatchEvent` | Stable Java SE API | Public contract for registration, retrieving keys, reading events, resetting, and overflow. |
| `StandardWatchEventKinds.OVERFLOW` | Stable Java SE API | Signals that events may have been lost or discarded. |
| Default 512 pending events | JDK implementation note | Describes JDK `WatchService` implementations; not mandatory for other providers. |
| `jdk.nio.file.WatchService.maxEventsPerPoll` | JDK system property | Tunes the buffer limit in JDK implementations supporting this property; not a `WatchService` method parameter. |
| Native notification or polling fallback | Platform/provider-dependent | Detection timing, ordering, and capability differ across environments. |

The name `maxEventsPerPoll` can be misleading. This property does **not** set the number of events returned by a single `WatchService.poll()` call, nor does it limit the number of `WatchKey` instances in the service queue. The JDK 27 Javadoc describes it as the pending events limit per registered watchable object.

## 2. Distinguishing the `WatchKey` Queue and `WatchEvent` Buffer

`WatchService` does not enqueue a new key for every file event. Each registered object has one `WatchKey`; when an event is detected, the key transitions to the signalled state and is added to the service queue if not already there.

While the key remains signalled, subsequent events accumulate on the key. They do not cause the key to be queued again. The consumer retrieves the key via `take()` or `poll()`, then calls `key.pollEvents()` to retrieve and clear all pending events for that key.

```text
File system emits event for directory
              |
              v
       WatchKey is signalled
              |
              v
   WatchService queue holds key
     (only once per key needed)
              |
              v
        watcher.take()
              |
              v
      key.pollEvents()
              |
              v
    Process WatchEvent batch
              |
              v
         key.reset()
          /       \
         /         \
  more pending    no pending
     events         events
       |              |
       v              v
  key re-queued   key returns
  immediately      to READY
```

Therefore, two queues/buffers must be distinguished:

| Component | What It Holds | Role |
| --- | --- | --- |
| `WatchService` queue | Signalled `WatchKey` instances | Wakes the consumer to handle a watched object. |
| Pending event list per key | `WatchEvent` instances detected for that object | Holds event details until `pollEvents()` drains them. |
| Application work queue (if any) | Application-created tasks from events | Decouples fast event draining from slow I/O or business logic. |

The `maxEventsPerPoll` limit in the JDK applies to pending events per watchable object, not the number of keys a consumer can retrieve in a single `take()`.

## 3. The 512 Default and Setting `maxEventsPerPoll`

The JDK 27 Javadoc explicitly states that JDK implementations buffer up to 512 pending events per registered watchable object. When the limit is exceeded, pending events are discarded and an `OVERFLOW` event is queued on the key. The property allows adjusting that limit with a positive integer.

Set the property at JVM startup:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=4096 -jar app.jar
```

In this example, `4096` is the requested pending-events limit per watchable object in JDK implementations that support the property. You can configure it the same way when running a main class:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=2048 \
  -cp app.jar com.example.DirectoryWatcher
```

Configuration notes:

- The value must parse as a positive integer. Do not use `0`, negative numbers, or non-integer strings.
- The property is a JVM-level setting, not a per-`register()` or per-`pollEvents()` parameter.
- Set the property on the command line of the JVM running the application so the implementation picks up the setting at startup. Do not design applications around mutating the property after `WatchService`/providers have initialized; when the implementation reads the property is not an API contract for applications.
- The property only tunes the buffer of the JDK implementation described in the Javadoc. Third-party providers or other environments may have their own limits and are not required to honor this property.

Increasing from 512 to 2048 or 4096 can absorb longer event bursts before the JDK emits `OVERFLOW`. However, a higher limit can also increase memory usage for pending events per registered directory. When watching thousands of directories, the total overhead can become significant.

Increasing the buffer does not make the consumer process faster, does not apply backpressure to file-writing applications, and does not guarantee avoiding all overflows. Native file notification facilities may have their own limits; this property does not promise to change kernel queues or file system limits.

## 4. What Does `OVERFLOW` Mean?

`StandardWatchEventKinds.OVERFLOW` is a special event indicating that **events may have been lost or discarded**. By the `WatchService` contract, when an implementation knows it discarded events, `pollEvents()` must return an element whose kind is `OVERFLOW`.

For the JDK implementation described in the Javadoc, when the pending-events limit is exceeded:

1. Pending events for the watchable object are discarded.
2. An `OVERFLOW` event is placed into the key's queue.
3. The consumer uses this event as a signal to re-check the current state of the object, such as rescanning the entire directory.

`OVERFLOW` is not a specific `ENTRY_CREATE`, `ENTRY_DELETE`, or `ENTRY_MODIFY`. You cannot deduce exactly which files changed or the order of lost changes from this event.

Do not conclude that every `OVERFLOW` is caused by hitting the `maxEventsPerPoll` threshold. Providers or native notification facilities may have their own limits; the event simply tells the consumer it must reconcile because the notification stream may no longer be complete.

Event details:

- `event.kind()` is `StandardWatchEventKinds.OVERFLOW`.
- `event.context()` is implementation-specific and may be `null`; do not cast the context of `OVERFLOW` to `Path`.
- `event.count()` may be greater than `1`; do not treat this value as the exact number of lost files.
- `OVERFLOW` is registered automatically; there is no need to pass it in `Path.register(...)`'s event list.

## 5. `WatchEvent.count()` Is Not a Complete Change Log

`WatchEvent` has `kind`, `context`, and `count`. `count` indicates how many times the event was observed in a repeated event. For instance, `ENTRY_MODIFY` has a count of 1 or greater; `ENTRY_CREATE` and `ENTRY_DELETE` in the standard API always have a count of 1.

Event count is useful for knowing that a change of the same kind was coalesced multiple times, but it is not the exact number of physical writes performed by other applications. Providers may coalesce or emit varying numbers of events for a single logical operation.

For example, a program writing a file in chunks may generate multiple `ENTRY_MODIFY` events; a rename may be represented as create/delete; some providers may coalesce changes. Therefore, treat events as signals meaning "re-check the file" rather than exact message logs.

## 6. Proper Key-Processing Order Pattern

The basic pattern is to take the key, read the entire batch of events, process the batch, and then call `reset()`:

The following example watches a single directory. `reconcileDirectory` is the hook to rescan the snapshot; the next section provides an illustrative body for this method.

```java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

static void watchDirectory(Path directory) throws IOException, InterruptedException {
    try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
        WatchKey registeredKey = directory.register(
            watcher,
            StandardWatchEventKinds.ENTRY_CREATE,
            StandardWatchEventKinds.ENTRY_DELETE,
            StandardWatchEventKinds.ENTRY_MODIFY
        );

        while (registeredKey.isValid()) {
            WatchKey key = watcher.take();
            boolean overflow = false;

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                    overflow = true;
                    continue;
                }

                Path relative = (Path) event.context();
                Path changed = directory.resolve(relative);
                System.out.printf("%s: %s (count=%d)%n",
                    event.kind().name(), changed, event.count());
            }

            if (overflow) {
                reconcileDirectory(directory);
            }

            if (!key.reset()) {
                System.out.println("Watch registration is no longer valid");
                break;
            }
        }
    }
}

static void reconcileDirectory(Path directory) throws IOException {
    // Read current directory state and update the application's snapshot.
}
```

Key points:

- Call `pollEvents()` to retrieve and clear all pending events for the key.
- Handle `OVERFLOW` before assuming all other events in the batch are complete.
- Call `reset()` after processing the batch. If new events arrived during processing, `reset()` immediately re-queues the key.
- Check the boolean return value of `reset()`. `false` means the key is no longer valid, for example because the directory was deleted or `WatchService` was closed.

If multiple threads retrieve keys, ensure only one thread processes events for a given key at a time. Do not call `reset()` from another thread before the current batch finishes processing.

## 7. Recovering After `OVERFLOW` by Reconciling State

After `OVERFLOW`, the event list is no longer a complete source of truth. The reliable recovery approach is to re-read the current state of the watchable object and synchronize the application snapshot.

For a directory, you can perform these steps:

1. Mark the directory as `dirty` or `needsRescan`.
2. Rescan current entries using `Files.newDirectoryStream(...)`, `Files.list(...)`, or an appropriate API.
3. Compare the new snapshot against the stored snapshot to detect existing entries, deleted entries, and changed metadata.
4. Update the snapshot to reflect current state.
5. If new events arrive during the scan, the key will be re-queued after `reset()`; process the next batch and rescan again if `OVERFLOW` recurs.

Example rescan function:

```java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void reconcileDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
        for (Path entry : entries) {
            // Read metadata or update snapshot for the current entry.
            System.out.println("Current entry: " + entry.getFileName());
        }
    }
}
```

The illustrative function only lists current state. Real applications should store the snapshot or required metadata for comparison, handle files disappearing during the scan, and avoid assuming the directory remains static while scanning.

Do not attempt to reconstruct lost events by reading `OVERFLOW.count()` or context. `OVERFLOW` only signals that reconciliation is needed; it does not contain a list of dropped events.

## 8. Backpressure: Keep the Watcher Thread Lightweight

`WatchService` has no API to tell file-writing processes to slow down when the consumer is busy. When the consumer does not retrieve and process keys fast enough, the pending event list can grow until the implementation emits `OVERFLOW`.

Therefore, the watcher thread should do minimal work:

- Retrieve the key and call `pollEvents()` promptly.
- Classify events, normalize paths, and coalesce repeated changes if business logic allows.
- Hand off the batch to a bounded worker queue.
- Call `reset()` after the batch has been drained and safely handed off.
- If the application's worker queue is full, mark the directory as needing a rescan rather than silently dropping the batch.

An unbounded queue merely shifts the problem from `WatchService`'s buffer to the application heap. When the producer outpaces the consumer over a sustained period, an unbounded queue can cause unbounded memory growth.

Coordination pattern:

```text
WatchService
     |
     v
Watcher thread: take() + pollEvents()
     |
     +---- event batch ----> bounded application queue ----> workers
     |                              |
     |                              +-- queue full
     |                                      |
     |                                      v
     +------------------------------> mark directory dirty
                                            |
                                            v
                                      full rescan
```

If the application drops events because its own queue is full, it must set a rescan flag itself. `WatchService` does not know the application dropped a batch at the business layer and will not emit `OVERFLOW` for that drop.

## 9. Coalescing Events and Debouncing

A single file can receive multiple `ENTRY_MODIFY` events within a short period. If the target task is to re-read the file or update an index, processing every single event separately is usually unnecessary.

Ways to reduce load:

- Coalesce by relative path, maintaining a "file needs inspection" state.
- Debounce in a worker/scheduler to wait briefly before reading the file, avoiding multiple reads during a burst of consecutive writes.
- For `ENTRY_CREATE`/`ENTRY_DELETE`, use current filesystem state to decide whether the entry still exists; do not assume an old event remains accurate when the worker runs.
- For files written in multiple steps, coordinate with the producer via atomic rename, a completion marker, or an appropriate locking protocol.

Do not debounce by calling `Thread.sleep(...)` directly on the watcher thread. While sleeping, the thread does not drain events, so the pending buffer can fill even faster. Move debouncing to a separate worker or scheduler.

## 10. `take()`, `poll()`, and Provider Polling Cadence

The three key-retrieval methods behave differently:

| Method | Behavior | When to Use |
| --- | --- | --- |
| `take()` | Waits until a key is available, or the service is closed/thread is interrupted. | Continuous watch loops that do not need periodic checks. |
| `poll()` | Returns the next key if available, otherwise returns `null` immediately. | When the application already has its own event loop and wants a non-blocking check. |
| `poll(timeout, unit)` | Waits up to the specified time for a key; returns `null` if the timeout expires. | When combining waiting for events with shutdown checks or periodic tasks. |

These methods govern how long the **consumer waits for a key**, not how often the provider scans the filesystem.

A provider may use the operating system's native event facility or fall back to periodic polling when no native facility exists. When a provider uses polling, detection timing depends on the implementation; the Javadoc does not guarantee a fixed interval. Files created and deleted very quickly between two scans may not be detected. Changes on remote filesystems are also not guaranteed to be detected.

Do not write a CPU-spinning `while (watcher.poll() == null) {}` loop. Use `take()` or `poll(timeout, unit)`. If business requirements call for periodic full-directory checks to guard against missed events, run a separate rescan schedule; do not treat `poll(timeout)` as controlling the underlying scan cadence.

## 11. Platform and Provider Differences

The JDK 27 Javadoc clearly states that event detection details, latency, and event ordering are implementation-dependent. Scenarios to anticipate:

| Scenario | What Can Happen | Safe Design |
| --- | --- | --- |
| File modified multiple times | One or more `ENTRY_MODIFY` events; count may exceed 1. | Treat events as signals to re-read the file; coalesce changes where appropriate. |
| Rename | May be observed as create/delete or represented differently depending on provider. | Reconcile directory state when accuracy is required. |
| Very short-lived file | Polling providers may miss the file between two scans. | Use a producer protocol or durable event source if zero missed changes is required. |
| Directory renamed/moved | Key cancellation is not guaranteed; `watchable()` may no longer point to a valid path. | Check `reset()`, verify paths, and re-register as needed. |
| Remote filesystem | Changes from other machines are not required to be detected. | Use synchronization/rescan mechanisms suited to the filesystem or service. |
| Native queue full | Provider may have its own limits; if the implementation knows it discarded events, the contract requires reporting `OVERFLOW`. | Always handle `OVERFLOW`; increasing the JDK property does not change native limits. |

Do not extrapolate identical behavior across Windows, Linux, macOS, virtual filesystems, ZIP filesystems, or custom application providers. Test on the exact JDK vendor, operating system, filesystem type, and realistic workload.

## 12. When to Increase the Buffer vs. When to Change Architecture

Increasing `maxEventsPerPoll` can be appropriate when:

- You have confirmed the application uses a JDK `WatchService` implementation supporting the property.
- Events arrive in short bursts, yet the consumer catches up afterward.
- `OVERFLOW` occurs because the JDK buffer is smaller than temporary peak load.
- The additional memory per watchable object is acceptable.

Increasing the buffer does not solve the problem when:

- The consumer is persistently slower than the producer.
- The native provider/kernel already lost events before the JDK received them.
- A remote filesystem does not provide reliable notifications.
- The application requires a durable event journal with zero lost changes.
- Per-event processing blocks the watcher thread for too long.

In those cases, optimize backpressure, coalescing, worker queues, and reconciliation; or use a durable message queue/journal/database/change feed instead of relying solely on `WatchService`.

## 13. Implementation Checklist

- [ ] Treat `maxEventsPerPoll` as a JDK-specific property, not a standard limit across all providers.
- [ ] Remember the default of 512 pending events per registered watchable object per the JDK 27 implementation note.
- [ ] Set the property with `-D` at JVM startup and use only positive integers.
- [ ] Do not confuse the pending-event limit with the number of `WatchKey` instances in the service queue.
- [ ] Call `pollEvents()` to drain the batch and call `reset()` only after the batch has been safely processed/handed off.
- [ ] Handle `OVERFLOW` via full rescan/reconciliation; do not rely on context or count to reconstruct lost events.
- [ ] Do not assume event count equals the exact number of physical writes.
- [ ] Keep the watcher thread lightweight; use a bounded application queue and a rescan flag when the queue is full.
- [ ] Use `take()` or timed `poll()` instead of a busy loop.
- [ ] Do not assume provider polling cadence, event ordering, or remote filesystem behavior.
- [ ] Check `reset()` and re-register when a key becomes invalid.
- [ ] Benchmark/load-test on the exact target platform and filesystem.

## References

- [Java SE 27 API – `WatchService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html): overflow contract, platform dependencies, 512 implementation note, and `jdk.nio.file.WatchService.maxEventsPerPoll`.
- [Java SE 27 API – `Watchable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html): watch registration and automatic registration of `OVERFLOW`.
- [Java SE 27 API – `WatchKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html): signalled state, `pollEvents()`, `reset()`, and key handling.
- [Java SE 27 API – `WatchEvent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, and `context`.
- [Java SE 27 API – `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `OVERFLOW`, `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`.
- [Java SE 27 – System Properties](https://docs.oracle.com/en/java/javase/27/docs/api/system-properties.html): the `jdk.nio.file.WatchService.maxEventsPerPoll` property referenced by `WatchService`.
- [Oracle JDK 23 Release Notes – JDK-8330077](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): introduces the system property to configure the pending-event limit before emitting `OVERFLOW`.
