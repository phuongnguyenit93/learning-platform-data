# Do Not Treat `WatchService` as a Guaranteed Complete Event Log

## Objectives

After this lesson, you will be able to:

- Explain why `WatchService` is a best-effort change notification mechanism, not a log recording every file system operation.
- Understand how `WatchKey` is queued, maintains signalled state, and is reset after processing.
- Correctly interpret `WatchEvent.count()` and event coalescing.
- Detect `OVERFLOW` and perform a rescan to resynchronize with actual state.
- Recognize differences in timing, ordering, and detection capabilities across providers and file systems.
- Design periodic rescans, polling, or a dedicated journal when business requirements demand completeness.
- Avoid treating an event as proof that a file is ready or a write operation has finished.

## `WatchService` Is for Change Notifications

`java.nio.file.WatchService` lets you register a `Watchable` object—typically a directory—to receive notifications when the file system detects changes. The standard event kinds are:

- `ENTRY_CREATE`: an entry was created or renamed into the watched directory.
- `ENTRY_DELETE`: an entry was deleted or renamed out of the watched directory.
- `ENTRY_MODIFY`: an entry was modified.
- `OVERFLOW`: events may have been lost or discarded.

`WatchService` is suited for waking an application when directory state may have changed, such as updating a file manager UI, triggering synchronization, or queuing a file for processing.

However, the Java SE 27 Javadoc clearly states that the file system can generate events faster than consumers process them; providers may cap pending events, coalesce repeated events, emit events with latency, or fail to detect certain changes. Detection details, timing, and event ordering are implementation-dependent. Therefore, **never use `WatchService` as an audit log, message queue, or sole source of truth to guarantee no file operation is missed**.

## How `WatchService`, `WatchKey`, and `WatchEvent` Work Together

A directory is registered with a watch service via `Path.register(...)`. The result is a `WatchKey` representing that registration. When the provider detects changes, the key is marked signalled and placed in the `WatchService` queue if it is not already signalled.

The consumer calls `take()` or `poll()` to retrieve a key, then calls `pollEvents()` to retrieve accumulated events. After processing events, the consumer calls `reset()` to return the key to a state ready to receive subsequent notifications.

```mermaid
flowchart TD
    A[Register Path with WatchService] --> B[WatchKey in ready state]
    B --> C[Provider detects change]
    C --> D[Key marked signalled]
    D --> E[Key queued if not already signalled]
    E --> F[Consumer calls take or poll]
    F --> G[WatchKey.pollEvents retrieves pending events]
    G --> H[Process events or schedule reconcile]
    H --> I[WatchKey.reset]
    I -->|Still valid| B
    I -->|No longer valid| J[Re-register or stop watching]
```

An important point: while a key is signalled, new changes can still accumulate, but the key is not re-queued until reset. Therefore, keys in the queue do not correspond one-to-one with file create, modify, or delete operations. `pollEvents()` returns all currently accumulated events for the key and removes them from the key's pending list.

## Event Coalescing and the Meaning of `count()`

`WatchEvent` exposes three pieces of information:

- `kind()`: the event kind.
- `context()`: associated context, usually a `Path` relative to the registered directory.
- `count()`: the number of times an event of the same kind was observed and represented in this event.

The API allows representing repeated events more compactly. When `count()` is greater than 1, the event is a repeated event. For example, a file may be written multiple times before the consumer retrieves events; the provider may represent repeated notifications as one event with a count greater than 1.

| Event Kind | `count()` Rule per JDK 27 |
|---|---|
| `ENTRY_CREATE` | Always `1`. |
| `ENTRY_DELETE` | Always `1`. |
| `ENTRY_MODIFY` | Can be `1` or greater than `1`. |
| `OVERFLOW` | Can be greater than `1`; context is implementation-specific and may be `null`. |

Do not interpret `count()` as the number of physical writes, `Files.write` calls, transactions, or guaranteed changes that occurred. It is the number of times the event was observed by the provider and represented in the notification. Undetected or discarded changes cannot be recovered by summing count values.

Example of inspecting count for diagnostics:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    System.out.printf("kind=%s, count=%d, context=%s%n",
            event.kind(), event.count(), event.context());
}
```

This snippet is useful for observing provider behavior. Do not use count to decide how many times to execute a non-idempotent business action, such as debiting an account, sending an email, or recording a transaction.

## `OVERFLOW` Means Events May Have Been Lost

`StandardWatchEventKinds.OVERFLOW` is a special event indicating that events may have been lost or discarded. Its `context()` is implementation-specific and may be `null`; its `count()` may be greater than 1.

When receiving `OVERFLOW`, the consumer cannot know exactly which files changed or how many operations were missed. The right handling is to treat the notification as a signal that known state may no longer be accurate, then **rescan the watched object to rebuild actual state**.

Example:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        reconcileDirectory(watchedDirectory);
        continue;
    }

    Path relativePath = (Path) event.context();
    Path affectedPath = watchedDirectory.resolve(relativePath);
    scheduleReconciliation(affectedPath);
}
```

`reconcileDirectory` and `scheduleReconciliation` are application business methods. When `OVERFLOW` appears, rescan the entire registered directory (or corresponding directory tree scope), rather than trying to process only events with a non-null context since `OVERFLOW`'s context may be `null`.

The JDK 27 Javadoc includes an implementation note stating that JDK `WatchService` implementations buffer up to 512 pending events per registered watchable; when exceeded, pending events are discarded and `OVERFLOW` is queued. The `jdk.nio.file.WatchService.maxEventsPerPoll` system property can adjust the default limit using a positive integer. This is a JDK implementation detail, not a portable API guarantee and not a substitute for rescanning. Increasing the buffer can only reduce overflow risk under some workloads; it does not turn `WatchService` into a complete log.

## Provider and Platform Differences

The JDK 27 Javadoc notes that implementations may map directly to native operating system notification mechanisms when available, or use a simpler mechanism such as polling when no suitable native facility exists. Consequently, the following details depend on the provider and platform:

- Timing of event emission relative to when the file operation occurred.
- Whether events are coalesced or emitted as multiple events.
- Whether event order is preserved.
- Whether very short-lived files are detected.
- Whether changes on remote file systems are observed.
- Limits on registrations, modifiers, and watch counts.

Examples cited in the Javadoc: a single file modification may produce one `ENTRY_MODIFY` in one implementation yet multiple events in another. A file created and deleted very quickly may go undetected by a polling-based implementation. Changes on remote file systems are also not required to be detected.

`FileSystem.newWatchService()` is an optional operation. It is supported by the default file system provider; other providers may throw `UnsupportedOperationException`. If an application uses a ZIP file system, cloud/object-store provider, or custom provider, check the specific provider's support and contract.

Do not write logic assuming Linux always emits a specific event sequence, Windows always preserves a particular order, or macOS always yields the same number of notifications. Test on the exact OS, filesystem, container mount, and deployment provider.

## Events Do Not Guarantee a File Write Is Complete

The `WatchService` Javadoc warns that receiving a file-modification event provides no guarantee that the program creating or modifying the file has finished its operation. A consumer can receive `ENTRY_MODIFY` while the writer is still writing data.

Therefore, avoid opening and parsing a file immediately just because `ENTRY_CREATE` or `ENTRY_MODIFY` arrived. The consumer could read an incomplete file, hit format errors, or process partial data.

If you control the producer, a common pattern is writing to a temporary file, flushing/closing it, and then moving it to the final name. You can request `StandardCopyOption.ATOMIC_MOVE` if supported by the filesystem:

```java
Path temporary = directory.resolve("report-001.tmp");
Path ready = directory.resolve("report-001.csv");

writeCompleteReport(temporary);

Files.move(temporary, ready, StandardCopyOption.ATOMIC_MOVE);
```

`writeCompleteReport` represents completely writing and closing the file; the example assumes the target name does not yet exist. `ATOMIC_MOVE` is a filesystem-dependent option; if unsupported, the operation may throw `AtomicMoveNotSupportedException`. When `ATOMIC_MOVE` is specified, other move options are ignored and how an existing target is handled is implementation-dependent. When atomic move cannot be used, a separate completion protocol such as a ready marker, checksum manifest, lock, or database state is required. Consumers should still validate content before committing processing results.

If the producer is an external program outside the application's control, you can debounce and re-read after an interval, check size/mtime stability, or use cooperative locking if both sides support it. These techniques only reduce race conditions; they do not prove absolutely that the writer has finished. An explicit producer-consumer protocol is more reliable.

## Proper Key Handling

Basic pattern per the API:

```java
try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
    directory.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_DELETE,
        StandardWatchEventKinds.ENTRY_MODIFY
    );

    while (!Thread.currentThread().isInterrupted()) {
        WatchKey signalledKey = watcher.take();
        boolean overflow = false;

        for (WatchEvent<?> event : signalledKey.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                overflow = true;
                continue;
            }

            Path relative = (Path) event.context();
            Path affected = directory.resolve(relative);
            scheduleReconciliation(affected);
        }

        boolean valid = signalledKey.reset();

        if (!valid) {
            // Directory is no longer watched or key was cancelled.
            break;
        }

        if (overflow) {
            scheduleFullRescan(directory);
        }
    }
}
```

In a real application, handle `InterruptedException` from `take()`, close `WatchService` on shutdown, and define a policy when a key becomes invalid. `scheduleReconciliation` and `scheduleFullRescan` should offload heavy work to an executor; avoid long file processing inside the event-receiving loop. If the consumer processes too slowly, events can pile up and trigger `OVERFLOW`.

`reset()` must be called after the key's events have been processed or safely handed off to the application's processing queue. If multiple consumers pull keys from the same `WatchService`, ensure only one consumer handles events for a given watchable at a time and resets only after finishing. If `reset()` returns `false`, the key is no longer valid; the application must stop watching or re-register the appropriate object.

## Rescanning and Polling to Recover State

When file state must be synchronized, treat events as hints for when to reconcile. A common design combines event-driven notifications with periodic full scans.

### 1. Keep a Snapshot of Current State

The application maintains a snapshot tracking relevant files, such as relative path, file key, size, last-modified time, and checksum if content changes must be detected. The snapshot is observed application state, not an operation log.

### 2. Use Events to Trigger Early Reconciliation

Upon receiving create/delete/modify, mark the path or directory for re-inspection. Multiple notifications for the same path can be coalesced into one reconciliation task because the goal is synchronizing final state, not processing every notification as a separate transaction.

### 3. On `OVERFLOW`, Rescan the Entire Relevant Scope

Re-read the directory or directory tree, compare with the snapshot, and update state. Where needed, enqueue work for new or changed files; remove state for files that no longer exist.

### 4. Rescan Periodically Even Without `OVERFLOW`

Because detection depends on the provider and file system, some changes may go unobserved without a corresponding overflow signal. For long-running synchronization requirements, run periodic full scans or incremental scans with an independent checkpoint.

### 5. Handle Races During Scans

Register directories before starting a scan to minimize unobserved gaps; after scanning, process accumulated keys/events and run another reconciliation pass if needed. For recursive directory trees, register each existing directory; when a new directory is detected, register it and scan its contents. A file created inside a new directory before that directory is registered may not produce a dedicated event for the consumer, making scanning the new directory essential.

Flow diagram:

```mermaid
flowchart TD
    A[Start watcher] --> B[Register directories]
    B --> C[Full scan builds snapshot]
    C --> D[Receive WatchKey and pollEvents]
    D --> E{OVERFLOW?}
    E -->|Yes| F[Full rescan of watched scope]
    E -->|No| G[Mark path for reconciliation]
    F --> H[Update snapshot and process idempotently]
    G --> H
    H --> I[Reset WatchKey]
    I --> J[Periodic rescan due?]
    J -->|Yes| F
    J -->|No| D
```

Rescanning can consume I/O and CPU on very large directories. You can paginate, compare metadata, cap concurrency, and compute checksums only for needed files. However, do not skip rescanning merely to save resources if business requirements demand detecting every changed state.

## When Every Event Must Be Complete: Use a Dedicated Journal

Some problems require knowing every exact operation that occurred, such as:

- Each uploaded file corresponds to a record that must be processed exactly once per business rules.
- Auditing systems must log who created, modified, or deleted data and when.
- Pipelines must guarantee zero missed import commands, even across watcher or service restarts.
- Sync systems must replay changes after a consumer outage.

`WatchService` does not provide durable sequence numbers, cursors to re-read lost events, or consumer transaction acknowledgements. When those properties are required, design an independent durable event source:

- **Application journal or database outbox:** the producer writes a record containing an ID/sequence, operation type, target object, and processing status within the appropriate business transaction.
- **Durable message broker:** use offsets/acknowledgements, retention, and retries per the broker's contract.
- **Manifest or ready marker:** the producer creates completion metadata after writing files; the consumer reads the manifest and verifies checksums.
- **Native filesystem journal:** if every change across multiple programs must be observed, OS/filesystem-specific journal APIs can be used, though they depend on platform, permissions, and retention; there is no portable Java `WatchService` API replacing them.

A practical architecture can combine a journal as the source of truth with `WatchService` as the consumer wakeup mechanism:

```mermaid
flowchart LR
    A[Producer] --> B[Durable journal / outbox]
    A --> C[File system]
    C --> D[WatchService notification]
    D --> E[Wake consumer]
    B --> F[Consumer reads from checkpoint]
    E --> F
    F --> G[Idempotent processing]
    G --> H[Commit checkpoint / acknowledgement]
```

If the producer cannot write the journal in the same transaction as the file change, clearly define the failure window between the two operations and the reconciliation mechanism. Atomicity between a database and a filesystem cannot be achieved automatically simply by adding a `WatchService`.

## Limitations and Scenarios to Remember

| Scenario | Behavior or Limit | Appropriate Design |
|---|---|---|
| One file modified rapidly multiple times | May receive one or multiple events; `count()` may exceed 1. | Reconcile final state; do not treat count as transaction count. |
| Consumer processes slowly | Key stays signalled; events keep accumulating; buffer may overflow. | Keep the event loop lightweight, dispatch work, and rescan on overflow. |
| Event buffer exceeds limit | Provider may drop events and emit `OVERFLOW`. | Full rescan of the registered scope. |
| File created and deleted very quickly | Polling providers may miss it. | Journal or durable producer protocol if operations must be recorded. |
| File on remote filesystem | Provider is not required to detect remote changes. | Polling/rescanning or storage-system APIs. |
| Rename | May be represented as an entry leaving a directory and entering a directory; order is not portably guaranteed. | Reconcile path or snapshot; do not infer a rename transaction from an event pair. |
| Directory deleted or renamed | Key may be cancelled or old path invalid; automatic cancellation is implementation-dependent. | Check `reset()`/`isValid()` and re-register per current directory tree. |
| Provider does not support watching | `newWatchService()` can be an optional operation throwing `UnsupportedOperationException`. | Fall back to polling or another provider whose contract has been verified. |

## Common Pitfalls

- **Treating every event as a business operation:** events can be coalesced, repeated, or lost. Use a journal if individual operations are needed.
- **Treating `count()` as exact file write count:** count only describes repeated events observed and represented by the provider.
- **Ignoring `OVERFLOW`:** internal state may have drifted; rescan to synchronize.
- **Waiting for `OVERFLOW` before rescanning:** providers or filesystems may miss changes silently. Use periodic rescans for long-term consistency.
- **Assuming events arrive in exact operation order:** ordering is implementation-specific. Reconcile actual state rather than building a state machine on unguaranteed event order.
- **Reading files immediately on `ENTRY_CREATE` or `ENTRY_MODIFY`:** the writer may still be writing. Use a completion protocol and validate contents.
- **Forgetting `WatchKey.reset()`:** the key stays signalled and will not be re-queued for subsequent events.
- **Processing files for too long before resetting:** events accumulate longer and increase overflow risk. Offload heavy work to an executor.
- **Watching recursively by registering only the root:** `WatchService` does not automatically register new subdirectories. Register each directory and scan newly created ones.
- **Relying on one operating system's behavior:** different providers vary in timing, ordering, coalescing, and detection capabilities.
- **Increasing the buffer and treating it as a completeness guarantee:** `jdk.nio.file.WatchService.maxEventsPerPoll` is a JDK implementation detail, not a replacement for a journal or reconciliation.

## Conclusion

`WatchService` is a best-effort notification mechanism that helps applications react quickly when the file system changes. A `WatchKey` may be queued only once while signalled, repeated events may be coalesced, and `count()` is not an exact count of business operations. `OVERFLOW` signals that events may have been lost; providers also differ in timing, ordering, polling fallbacks, and remote filesystem support. Therefore, use events to trigger reconciliation, rescan on overflow, and rescan periodically when state synchronization is required. If requirements demand recording every operation or replaying after restarts, use a durable journal, outbox, broker, or platform-specific filesystem API; do not use `WatchService` as the sole source of truth.

## References

- [Java SE 27 API — `WatchService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html) — event limits, `OVERFLOW`, platform dependencies, timing, ordering, remote filesystems, and the JDK buffer implementation note.
- [Java SE 27 API — `WatchKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html) — signalled state, queue, `pollEvents()`, `reset()`, and registration cancellation.
- [Java SE 27 API — `WatchEvent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html) — `kind()`, `count()`, `context()`, and repeated events.
- [Java SE 27 API — `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html) — `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, and `OVERFLOW`.
- [Java SE 27 API — `FileSystem.newWatchService()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html#newWatchService()) — creating a `WatchService` and the possibility of unsupported operations on providers.
- [Java SE 27 API — `Path.register()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)) — registering a path with `WatchService`.
