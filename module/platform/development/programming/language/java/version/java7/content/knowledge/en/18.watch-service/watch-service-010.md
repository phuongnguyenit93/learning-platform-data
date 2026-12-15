# Java 7 — WatchService: Guarantee Limits by Provider and File System

## 1. The Problem to Understand: File Events Are Not a Complete Log

`java.nio.file.WatchService` is an NIO.2 API helping programs **receive notifications when entries in a registered directory change**. For example, an application wants to know when new files arrive in an input directory, an IDE wants to refresh its project tree when filenames change, or a service wants to rescan when users add or delete documents.

This API dates from **Java 7** and remains **current knowledge in Java 17+**. However, it does not provide an event log with strict guarantees like a transaction log or durable message queue. Per the Java SE 17 specification:

- How a provider detects changes may rely on the OS's **native notification mechanism** or **polling**.
- Event delivery **timing**, **ordering**, and **count** for a single change can vary.
- A file created and deleted very quickly **may not be observed**, especially with periodic polling providers.
- Changes on a **network/remote filesystem** performed by another system **are not guaranteed to be detected**.
- An `ENTRY_MODIFY` event **does not guarantee the writer has finished writing**.
- The system can coalesce duplicate events, lose events when queues fill up, and report `OVERFLOW` when the implementation knows events were discarded.
- `WatchService` does not persist events across process restarts; it does not replace **scanning actual directory state**.

**Lesson objective:** understand the boundary between what the Java API guarantees and what belongs to the `FileSystemProvider`/OS, so you can write directory watchers capable of **state reconciliation, lost-event detection, recovery, and concurrency handling**.

This lesson does not assume every OS is Windows or Linux, does not rely on internal JDK APIs, and does not claim that a single test proves every filesystem behaves identically.

## 2. Basic Model: FileSystem, WatchService, Watchable, WatchKey, and WatchEvent

A typical watch setup follows this diagram:

```text
FileSystem (provider)
  │
  └── newWatchService() ───────────────► WatchService
                                         │
Directory Path ── register(...) ───────► WatchKey
                                         │
System detects change                    │
   → key signalled                       │
   → key enqueued ───────────────────────► watcher.poll()/take()
                                         │
                                         ▼
                                    key.pollEvents()
                                         │
                                         ├─ ENTRY_CREATE
                                         ├─ ENTRY_DELETE
                                         ├─ ENTRY_MODIFY
                                         └─ OVERFLOW
                                         │
                                         ▼
                                 Process + key.reset()
                                         │
                                         ▼
                                Listen for next round
```

**Components:**

- `FileSystem` belongs to a specific provider. Call `fileSystem.newWatchService()` to create that provider's watch service.
- `Path` is a `Watchable` registered via `path.register(watcher, kinds...)`.
- `WatchService` is a resource that must be **closed**; it owns the queue of signalled keys.
- `WatchKey` represents the **registration** of a Watchable with a WatchService, not an individual event.
- `WatchEvent<?>` contains `kind()`, `context()`, and `count()`.
- `StandardWatchEventKinds` defines the standard kinds `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, and `OVERFLOW`.

In the common case, a **directory** is registered; entry events represent **direct children** of that directory, not complete information about file contents. Do not treat registering one directory as registering an entire recursive tree.

### 2.1. Minimal Registration Snippet

```java
Path directory = Path.of("incoming");
try (WatchService watcher =
        directory.getFileSystem().newWatchService()) {

    WatchKey key = directory.register(watcher,
            StandardWatchEventKinds.ENTRY_CREATE,
            StandardWatchEventKinds.ENTRY_DELETE,
            StandardWatchEventKinds.ENTRY_MODIFY);

    // Read WatchKey and process events while watcher stays open.
}
```

This is a **snippet placed inside a method** with `java.nio.file` imports and `IOException` handling. `Path.of` was added in Java 11 so it suits Java 17+; `WatchService`, `register`, and the event kinds have existed since Java 7.

**Do not create a `WatchService` from the default FileSystem and register a `Path` belonging to a ZIP or custom provider.** Always use `directory.getFileSystem().newWatchService()` to get a service matching the `Path`, while preparing to handle providers that do not support watching.

### 2.2. What Must Not Be Inferred from a Successful Registration

`directory.register(...)` returning a valid `WatchKey` does not mean:

- Every possible future event kind will be delivered.
- All file operations inside the directory will be detected.
- Files on a network share will report events written by another machine.
- All subdirectories are automatically watched as well.
- Exactly one `WatchEvent` will occur per user action.
- Events will arrive within a fixed number of milliseconds.
- The registered `Path` keeps its contents or location if the directory is renamed.

Registration only establishes **a monitoring contract within the provider's capabilities**, subject to the limits stated in the Java API.

## 3. Table Distinguishing Guaranteed Behavior vs. Provider-Dependent Behavior

| Aspect | Guaranteed by Java SE 17 at API Level | Not Guaranteed |
| --- | --- | --- |
| Standard kinds | `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, `OVERFLOW` exist; events classified by `kind()` | Every provider detects every specific change |
| Notification | Keys can be signalled/queued; caller uses `poll/take` and `pollEvents` | Fixed latency, real-time delivery |
| Counts | `count()` indicates observed/coalesced occurrences of same kind/context | One file save = exactly one event |
| Ordering | Keys and events have defined queueing mechanics | Absolute order of all OS/filesystem operations preserved across all providers |
| `context` content | For standard ENTRY events, a `Path` **relative** to registered directory | Context is an absolute Path; OVERFLOW context is always a Path |
| `OVERFLOW` | When implementation knows events were discarded, reports overflow so caller considers rescanning | No overflow ⇒ definitely zero missed changes |
| `ENTRY_MODIFY` | A change was observed on an entry | Writer closed file, flushed, fsynced, or committed transaction |
| Directory recursion | Watches entries of registered path per contract | Registering parent automatically registers all subdirectories |
| WatchKey lifecycle | `reset()` returns validity; `cancel/close` invalidates key | WatchKey of a moved directory always invalidates immediately |
| Network filesystem | Can register when provider permits | Changes from remote clients are guaranteed to be detected |
| Short-lived files | May receive notification if detector sees them | Rapidly created/deleted files are guaranteed to be recorded |
| After restart | Create new WatchService/registrations | Event history replayed from when service was down |

**Operational principle:** `WatchService` provides **a hint to re-check state**, not a single source of truth for all historical changes.

## 4. Native Notification vs. Polling: Why Behavior Differs

Java SE 17 allows a provider to map to the OS's native notification mechanism when available, or use an approach like **periodic filesystem polling**. Applications running identical Java code can experience different behaviors.

### 4.1. Providers Using Native Notification

A provider may register with OS facilities to receive change signals. This typically gives low latency, yet does not mean:

- OS queues never overflow.
- All events arrive in the exact order of operations across multiple threads/processes.
- A single text write creates only one `ENTRY_MODIFY`.
- Renames are represented by a single portable rename event kind.
- A file reported as modified is already stable enough to parse.

A program may write a file in multiple chunks causing several modify events, or a library/IDE may save by writing a temporary file and moving it into place, producing create/delete events different from what a user thinks of as "Save."

### 4.2. Providers Using Polling

A provider checking state periodically may simply compare snapshots of directory state on a schedule.

```text
T=0 ms:   inspect directory
T=80ms:   file X created
T=90ms:   file X deleted
T=200ms:  inspect directory again
```

In this example, if the provider only inspects state at T=0 and T=200, it may **fail to detect** that X ever existed. This is a limitation explicitly stated in the `WatchService` Javadoc for very short-lived files.

Therefore **do not design an exactly-once job processor relying solely on create events** if a producer could create and delete a file between two polls. If zero lost jobs must be guaranteed, use an acknowledged delivery protocol, durable queue, database, or other state-management mechanism.

### 4.3. Java Does Not Standardize Provider Polling Frequency

There is no "every 100 ms" or "every 5 seconds" rate mandated by the `WatchService` API. If a maximum response time is needed, design application-level SLOs, pick an appropriate provider/storage system, test on the real target, and add separate reconciliation/tuning strategies.

**Do not treat internal JDK vendor modifiers as "standard Java."** `WatchEvent.Modifier` allows providers to extend registration, yet specific modifier names/meanings are not part of Java SE's portable contract. Internal sensitivity modifiers outside the standard API can change or be absent on other JVMs/providers.

## 5. No Guarantee That One Change = One Event

Three standard entry-event kinds:

| Kind | Meaning in API | Caution Needed |
| --- | --- | --- |
| `ENTRY_CREATE` | A directory entry is created or renamed **into** watched directory | Does not guarantee file content is complete |
| `ENTRY_DELETE` | A directory entry is deleted or renamed **out of** watched directory | Previous data may not exist to tell whether it was file/dir |
| `ENTRY_MODIFY` | A directory entry is detected as modified | One write can generate multiple notices; count may exceed 1 |

A single logical "save document" operation in an application may involve:

1. Creating a temp file.
2. Writing data across multiple calls.
3. Flushing/closing the file.
4. Renaming or replacing the old file.
5. Updating attributes/metadata.

In `WatchService`, this can appear as **multiple `ENTRY_CREATE/ENTRY_MODIFY/ENTRY_DELETE` events**, with counts and order varying across operating systems and implementations. Java SE defines no "SAVE_COMPLETED" or "TRANSACTION_COMMITTED" event.

### 5.1. What Is `count()`?

`WatchEvent.count()` is the number of times an event of the same kind/context was recorded during representation/coalescing. Per Java SE 17 Javadoc:

- `ENTRY_CREATE` and `ENTRY_DELETE` have `count() == 1`.
- `ENTRY_MODIFY` may have `count() >= 1`.
- `OVERFLOW` has `count() >= 1` and its context may be null.

`count()` **does not** equal bytes written, successful saves, records in the file, or business operations. Nor is it a global sequence number for detecting all event gaps.

### 5.2. Renames Have No Separate Portable Kind

The standard API has no common `ENTRY_RENAME`. Renames into/out of a directory may appear as create/delete, yet the exact sequence depends on the provider. Do not build an algorithm "pairing every DELETE with the next CREATE as a rename of the same file" and treat it as certain: they could be two different files or come from concurrent writers.

If the application needs exact identity or rename relationships, require metadata or a name/ID protocol supplied by the producer rather than guessing from `WatchEvent` ordering.

## 6. OVERFLOW: When the Provider Knows Events Were Lost or Discarded

`StandardWatchEventKinds.OVERFLOW` signals that **events may have been lost or discarded**. `WatchService` may have an unstandardized event queue limit; when the implementation knows it dropped events, it reports OVERFLOW via `key.pollEvents()`. OVERFLOW is implicitly registered by contract; you do not need to list it when calling `register`.

A common mistake is handling only create/modify/delete and ignoring overflow:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        // Do not assume complete history; reconciliation required.
        dirty = true;
        continue;
    }

    // Handle normal notifications here.
}
```

This is a snippet **inside a method** with `WatchKey key` and boolean `dirty` already declared. It illustrates only the OVERFLOW branch.

### 6.1. Why Does OVERFLOW Require Rescanning?

Suppose a folder held `A.csv` and `B.csv`, and then a burst of events occurred while the consumer was busy. If the queue overflows, your received event list is incomplete. Trying to deduce "names created/deleted" from remaining events produces an incorrect state set.

The proper recovery is **reconciliation**: re-read **current state** via `DirectoryStream` or `Files.list`, compare against the application's state catalog, and decide what needs processing. If you need an exact history of files that existed and vanished before the scan, `WatchService` **does not provide** that lost info—use a durable queue/log from the producer.

### 6.2. OVERFLOW Does Not Guarantee Detecting Every Kind of Omission

Never invert the implication:

> OVERFLOW occurred ⇒ risk of missing events, must rescan.

into:

> No OVERFLOW ⇒ 100% of all changes were received.

For instance, a native watcher missing changes from a remote machine, or polling missing ultra-fast create/delete: those are provider detection limits that **do not necessarily produce OVERFLOW**. Therefore, a system requiring consistency must reconcile **periodically**, not only after OVERFLOW.

### 6.3. Do Not Assume `OVERFLOW`'s `context()` Is a `Path`

Per the specification, `WatchEvent.context()` for OVERFLOW may be `null` or contain implementation-dependent data. Do not cast `(Path) event.context()` **before** checking `kind`, because OVERFLOW has no `Path` context contract.

```java
WatchEvent.Kind<?> kind = event.kind();
if (kind == StandardWatchEventKinds.OVERFLOW) {
    scheduleFullRescan(watchedDirectory);
    continue;
}

Object context = event.context();
if (context instanceof Path relativeName) {
    Path candidate = watchedDirectory.resolve(relativeName);
    scheduleCheck(candidate);
}
```

This is a Java 17+ snippet **inside a method**. `scheduleFullRescan` and `scheduleCheck` are **hypothetical business functions**, not yet defined; this is not a standalone program.

## 7. Event Delivery Timing Has No Standard Latency Bound

`WatchService.poll()` is a non-blocking query; if no key is ready, it returns `null`. `poll(timeout, TimeUnit)` waits up to the timeout and may return `null` if no key arrives; `take()` waits until a key arrives, or the thread is interrupted, or the service closes.

**Do not interpret `poll(timeout) == null` as "the directory definitely did not change during that time."** It only states **no signalled key was retrieved from the service within the wait window**. Changes may not have been detected yet by the provider or may not have been notified.

### 7.1. Waiting API Selection Example

```java
WatchKey key = watcher.poll(2, TimeUnit.SECONDS);
if (key == null) {
    // Timeout: no key right now; can trigger a periodic scan.
}
```

This is a snippet inside a method with `WatchService watcher`, importing `java.util.concurrent.TimeUnit`, and handling `InterruptedException`. It does not promise an event arrives within two seconds; the timeout only caps how long the consumer blocks in that call.

### 7.2. Event Delivery Time Is Not File-Ready Time

When `ENTRY_CREATE` arrives, a file may have just been created **before the producer writes all its data**. When `ENTRY_MODIFY` arrives, the producer **may still have the file open and be writing**, as the Javadoc explicitly notes.

For example, a producer writes a 20 MB JSON file in multiple chunks. A consumer catching create, opening the file, and parsing immediately may read truncated JSON and hit `EOFException` or a parser error. **That is a legitimate race**, not a parser bug.

Do not "fix" it with a fixed `Thread.sleep(500)` assuming data is complete. Stability mechanisms must be **agreed upon with the producer**, such as:

- Producer writes a temp file on the same filesystem, flushes/closes as required, then **publishes via rename/move** (atomic if supported).
- Producer creates a "ready" marker/manifest **after finishing contents**.
- Consumer uses checksums, expected sizes, schemas, and bounded retries.
- If durability/crash consistency is required, agree separately on syncing files/renames/directory metadata; an event does not guarantee a durable commit.

### 7.3. Do Not Infer File Content or Type from Events

`WatchEvent` carries no file bytes, owner, checksum, size, or entry type. Upon receiving an event, the consumer must inspect actual state via `Files` APIs and handle:

- File already deleted/renamed right after the event.
- File modified between checking size and opening.
- Symlink pointing outside the allowed directory.
- Permissions/ACLs and differing filesystem providers.

Treat events as a **trigger to inspect state**, not as the file's data source.

## 8. WatchKey: Queued/Signalled/Reset and Lifecycle Limits

Each registration has a `WatchKey`. When changes are detected, the key enters the **signalled** state and is placed on the `WatchService` queue. An already signalled key **is not repeatedly re-queued** simply because new events arrive: new events can accumulate on that same key.

After processing events, the caller must invoke:

```java
boolean valid = key.reset();
if (!valid) {
    // Directory is no longer registered; decide on re-establishing watch.
}
```

This is a snippet inside a method with `WatchKey key`. If the key is invalid due to cancellation, directory inaccessibility, or service closure, `reset()` returns false. Do not treat that key as an active registration.

### 8.1. Why Reset After Processing?

A standard idiom:

```java
while (true) {
    WatchKey key = watcher.take();
    for (WatchEvent<?> event : key.pollEvents()) {
        handleEvent(key, event);
    }
    if (!key.reset()) {
        break;
    }
}
```

This is an **illustrative snippet**; `handleEvent` is an application function, `watcher` was created earlier, and `InterruptedException`/`ClosedWatchServiceException` must be handled. Without resetting, the key may stay signalled and stop being re-queued as desired.

In multi-consumer programs, avoid letting two threads process events for the same key or resetting before all events are processed, as that breaks per-registration coordination.

### 8.2. WatchKey May Invalidate When a Directory Is Deleted

A key can be manually cancelled via `key.cancel()` or invalidated when the directory can no longer be watched. Closing the service invalidates all keys.

The specification **does not promise that renaming/moving a directory always invalidates its WatchKey automatically**. The Javadoc for `WatchKey.watchable()` explicitly states that when a directory is moved/renamed, whether the key is cancelled and the validity of the returned `Path` are implementation-dependent.

**Consequence:** `key.isValid() == true` does not mean `(Path)key.watchable()` still names an existing directory at the old location. If the application requires a fixed path, re-verify it and support re-registering.

### 8.3. What Does `pollEvents` Do?

`key.pollEvents()` retrieves and **removes from the key's pending queue** all events accumulated at the moment of the call; it may return an empty list. It is not an API for querying full history. After the key is reset, new events can signal the key again.

A key may have been cancelled yet still remain in the `WatchService` queue for the consumer to retrieve; do not assume `cancel()` instantly purges everything from the queue. After processing, check `reset()`/`isValid()`.

## 9. Watch Scope Is Not Automatically Recursive

Registering:

```java
root.register(watcher, StandardWatchEventKinds.ENTRY_CREATE);
```

is normally used to watch **direct entries** in `root`. If `root/sub/child.txt` is created, registering `root` alone **does not guarantee** receiving events for files deep inside subdirectories. You may receive an event when `sub` is created—because `sub` is a **direct entry**—yet changes inside `sub` are not automatically subscribed.

### 9.1. To Watch an Entire Tree, Manage Multiple Registrations

A common architecture:

1. Walk the entire existing directory tree.
2. Register each directory to watch.
3. When a new directory is created or moved into the tree, register it and **scan files inside** to close the blind window between creation and registration.
4. When a key becomes invalid, update the registration map and decide whether to re-register.
5. Periodically **reconcile the tree** to discover directories missed due to overflow/races.
6. Enforce depth limits, `WatchKey` count limits, and symbolic link policies.

Snippet illustrating registering a directory:

```java
WatchKey key = directory.register(watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_DELETE,
        StandardWatchEventKinds.ENTRY_MODIFY);

directoriesByKey.put(key, directory);
```

This snippet assumes `WatchService watcher`, `Path directory`, and `Map<WatchKey, Path> directoriesByKey` are declared. It **cannot** register the whole tree by itself; traversal and lifecycle handling are needed. Never keep only a single parent `Path` to resolve contexts from keys belonging to subdirs: each key must map to its corresponding directory.

### 9.2. The Issue When Registering a New Directory

When an event reports a new `sub/`:

- The producer may already have created `sub/a.csv` before the consumer managed to register `sub`.
- The creation event for `a.csv` **may be missed** because `sub` had no key yet.
- Therefore, after registering `sub`, **scan actual contents** inside `sub` to handle pre-existing files.

A single simple scan cannot eliminate all races if the producer keeps making changes; critical workflows need idempotency, producer coordination, or durable queues.

## 10. Network Filesystems, ZIP, and Other FileSystemProviders

### 10.1. Local File Stores Do Not Represent Every Provider

On a single system, a `Path` can come from:

- A native/default filesystem on a local disk.
- A network share or remote mount.
- A ZIP file system provided by `jdk.zipfs`.
- An in-memory/virtual file system or third-party provider.

Providers are not required to have identical watching mechanisms, latency, coverage, or modifiers. `Path.register` may succeed while specific semantics still differ. On providers that do not support creating a `WatchService` or requested event kinds, `UnsupportedOperationException` or an appropriate error may be thrown.

**Do not guess based on OS name.** What matters are the `Path`'s specific provider, underlying `FileStore`, deployment environment, and actual permissions.

### 10.2. Remote Systems Are an Explicitly Documented Limit

The `WatchService` Javadoc notes that if a file is not located on a local storage device, whether changes are detected **is implementation-dependent**. Specifically, the API **does not require** detecting changes made from remote systems.

Suppose machines A and B share a network directory:

```text
Machine A: Java WatchService registered on \\server\shared\incoming
Machine B: another app creates new.csv on the network share
Machine A: may or may not receive ENTRY_CREATE
```

This is a conceptual scenario, not syntax runnable on every OS. Observing an event in one test on a network share does not turn that behavior into a universal guarantee across all shares/providers/versions.

If business rules require **zero lost data for remote changes**, use publish/queue protocols, storage-system event APIs with explicit contracts, or periodic scanning and reconciliation rather than relying solely on `WatchService`.

### 10.3. ZIP FileSystem Does Not Automatically Have a WatchService

A ZIP filesystem provides `Path`/`Files` operations, yet not every NIO.2 API is supported like a native directory. For a `Path` inside a ZIP, query `path.getFileSystem()` itself and handle unsupported `newWatchService/register`. Do not take a `WatchService` from the default filesystem and try to register a ZIP `Path` with it.

### 10.4. Mounts, Renames, Permissions, and Disappearing Directories

A directory can be:

- Renamed or moved.
- Deleted or replaced.
- Unmounted.
- Stripped of read permissions.
- Disconnected over the network.
- Replaced by a different object at the same path.

In these cases, keys may become invalid, stay valid while `watchable()` holds a stale path, or stop reporting all mutations. Applications need **availability checks**, watch-health logging, and re-registration when needed; never treat an issued key as eternally immutable.

## 11. Java 17+ — Complete Program Demonstrating Provider Limits

The following example is safe for learning: it creates a temporary directory, registers a `WatchService` from the **same FileSystem**, creates a file and a subdirectory, receives notifications **with a timeout**, and then **rescans actual state**. It **does not** attempt to prove every operation must emit an event; observed numbers are printed so learners see variability.

Create file **`WatchLimitsDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;

public class WatchLimitsDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("watch-limits-demo-");
        try {
            try (WatchService watcher = root.getFileSystem().newWatchService()) {
                WatchKey registration = root.register(watcher,
                        StandardWatchEventKinds.ENTRY_CREATE,
                        StandardWatchEventKinds.ENTRY_DELETE,
                        StandardWatchEventKinds.ENTRY_MODIFY);
                System.out.println("registered = " + registration.isValid());

                Files.writeString(root.resolve("report.txt"), "ready",
                        StandardCharsets.UTF_8);
                Files.createDirectory(root.resolve("child"));
                Files.writeString(root.resolve("child").resolve("deep.txt"),
                        "nested", StandardCharsets.UTF_8);

                int received = 0;
                int overflow = 0;
                int relativePaths = 0;

                WatchKey signalled = watcher.poll(2, TimeUnit.SECONDS);
                while (signalled != null) {
                    for (WatchEvent<?> event : signalled.pollEvents()) {
                        if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                            overflow++;
                            continue;
                        }
                        if (event.context() instanceof Path relative) {
                            relativePaths++;
                            Path changed = ((Path) signalled.watchable())
                                    .resolve(relative);
                            // "changed" is a candidate Path, not guaranteed to still exist.
                        }
                        received += event.count();
                    }
                    boolean valid = signalled.reset();
                    if (!valid) break;
                    signalled = watcher.poll();
                }

                List<String> direct = new ArrayList<>();
                try (DirectoryStream<Path> children =
                        Files.newDirectoryStream(root)) {
                    for (Path entry : children) {
                        direct.add(entry.getFileName().toString());
                    }
                }
                Collections.sort(direct);

                System.out.println("rescan direct = " + direct);
                System.out.println("nested listed directly = " +
                        direct.contains("deep.txt"));
                System.out.println("registration still valid = " +
                        registration.isValid());
                System.out.println("observed notifications = " + received);
                System.out.println("relative-path contexts = " + relativePaths);
                System.out.println("overflow indications = " + overflow);
            }
        } finally {
            Files.deleteIfExists(root.resolve("child").resolve("deep.txt"));
            Files.deleteIfExists(root.resolve("child"));
            Files.deleteIfExists(root.resolve("report.txt"));
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 WatchLimitsDemo.java
java WatchLimitsDemo
```

**Experimental result on Windows with JDK 24 and local filesystem (a single observation only):**

```text
registered = true
rescan direct = [child, report.txt]
nested listed directly = false
registration still valid = true
observed notifications = 4
relative-path contexts = 3
overflow indications = 0
```

**How to read this properly:**

1. `registered = true`: the provider allowed watch registration on the temporary directory in this run.
2. `rescan direct = [child, report.txt]`: **scanning the real filesystem** shows two direct entries exist after creation finished.
3. `nested listed directly = false`: `deep.txt` sits in `child/`, not as a direct entry of root; registering root does not automatically watch this deep file.
4. `registration still valid = true`: in this test the key was not cancelled; this does not mean keys stay valid forever.
5. `observed notifications = 4`: sum of `count()` of entry events delivered by the provider in the short poll loop. This **is not the number of files, writes, or successful jobs**.
6. `relative-path contexts = 3`: three normal WatchEvents carried a Path context. An event can have `count() > 1`, so 3 and 4 **can differ**.
7. `overflow indications = 0`: no OVERFLOW was received in this run; this **does not prove all other filesystem changes were detected**.

**Environment-dependent lines:** `observed notifications`, `relative-path contexts`, `overflow indications`. If the provider does not detect events before timeout, both observed counts could be 0 even though the files exist. If multiple modifies coalesce, notification count can exceed context count. Never enforce a single stdout output as mandatory across all OSes.

**Example limitations:** It registers only one local directory; does not try to overflow the queue, does not simulate all network providers, and does not implement full crash/retry handling. If the provider does not support `newWatchService` or the event kinds, `UnsupportedOperationException` may be thrown. File creation/scan/deletion errors may throw `IOException`. `try-with-resources` closes the watcher and directory stream, while `finally` deletes only the temporary files/directories created by the program.

### 11.1. Why Does the Example Rescan Even After Events Arrive?

Because the business question is usually **"which files currently exist and need processing?"**, not **"how many events did the provider just report?"**. Scanning actual state supplies better current data than counting events to infer state.

Still, a `DirectoryStream`/`Files.list` pass is **not an atomic snapshot** if the directory changes concurrently. For high accuracy requirements, use coordinator/producer contracts, idempotency, or another storage layer.

## 12. `WatchEvent.context()` Must Be Resolved Against `key.watchable()`

For `ENTRY_CREATE`, `ENTRY_DELETE`, and `ENTRY_MODIFY`, `event.context()` has type `Path` and is **relative to the registered directory**. It is not an absolute `Path`, contains no file contents, and does not guarantee the entry still exists when the caller processes it.

Correct pattern:

```java
Object context = event.context();
if (context instanceof Path relativeName) {
    Path watchedDir = (Path) key.watchable();
    Path candidate = watchedDir.resolve(relativeName);

    // Check state at the time candidate is used.
}
```

This is a Java 17+ snippet inside a method with `WatchEvent<?> event` and `WatchKey key`. Since `watchable()` is a `Watchable`, casting to `Path` is appropriate when we registered **directory `Path`s**. If a provider registers another `Watchable` type, do not cast like this.

**Common error:** calling `Path.of(event.context().toString())`, which drops the base directory and can create a `Path` on a different default provider. When watching multiple subdirectories, use `key.watchable()` or the exact `WatchKey → Path` map for each registration.

### 12.1. Do Not Assume `candidate` Still Exists

At the moment of receiving `ENTRY_CREATE`:

```java
if (Files.isRegularFile(candidate)) {
    // May be a regular file at check time; may change afterward.
}
```

The file may have been deleted or replaced by a symbolic link. If the system reads `Path`s from an untrusted directory, there is also a *time-of-check/time-of-use* (TOCTOU) risk. Do not use `event.kind() == ENTRY_CREATE` as evidence that a file is safe to open or resides inside the permitted root.

### 12.2. OVERFLOW Has No Mandatory Relative Path

Because `OVERFLOW`'s context may be null/implementation-specific, **check kind first**, then resolve only standard events with a `Path` context. This is a portable Java 17+ pattern.

## 13. Reconciliation Design: WatchService Is Only a Trigger

A practical design typically has two logical streams:

1. **Early notification:** `WatchService` marks directories/entries as "needs checking" to reduce latency when changes occur.
2. **State reconciliation:** periodically scan managed locations, find existing files, compare against business lists/IDs, and process idempotently.

```text
                    WatchService
                       │
          CREATE / DELETE / MODIFY / OVERFLOW
                       │
                       ▼
                Mark directory dirty
                       │
                       ▼
           Queue bounded, coalesced rescan
                       │
                       ▼
                 Scan current state ◄── periodic reconciliation
                       │
                       ▼
                 Validate candidates
                       │
                       ▼
               Claim / process / ack
                       │
                       ▼
          Persist durable result or checkpoint
```

**Strength:** the system is not forced to trust that every event is detected. If a change occurred and its event was missed, periodic reconciliation has the chance to spot **the still-existing file**.

**Limitation:** A file created and deleted before both event and scan cannot be recovered by reading current state. If proving it once existed is required, you need a **durable history source from the producer**—a queue/database/append-only log or equivalent protocol.

### 13.1. Single-Level Scan with DirectoryStream

```java
static List<Path> snapshotDirectEntries(Path directory) throws IOException {
    List<Path> result = new ArrayList<>();
    try (DirectoryStream<Path> stream =
            Files.newDirectoryStream(directory)) {
        for (Path entry : stream) {
            result.add(entry);
        }
    } catch (DirectoryIteratorException ex) {
        throw ex.getCause();
    }
    return result;
}
```

This is an **illustrative method** requiring imports for `List`, `ArrayList`, `DirectoryStream`, `Files`, `Path`, `DirectoryIteratorException`, and `IOException`. The result is entries *seen during traversal*, not an atomic snapshot. The stream is closed via try-with-resources.

In a high-availability watcher, do not run a large scan **inside the key-processing loop** if it can delay event consumption and raise overflow risk. Mark dirty and hand the scan job to a bounded, deduplicated worker pool.

### 13.2. Is a Set of Names Enough?

If you only care whether files exist, a set of names may suffice to detect many changes. Yet for `ENTRY_MODIFY` or in-place updates, consider adding size, lastModifiedTime, checksum, version, or producer-supplied IDs. **Do not rely solely on size + mtime as an absolute content identity**: two versions can have the same size, and timestamp resolution is filesystem-dependent.

If business logic needs exactly-once, design transactions/acknowledgements at the application layer; do not rely on `WatchEvent` count, mtime, or filename uniqueness.

## 14. Blind Window Between Registration and Initial Scan

Two seemingly reasonable initialization sequences both have races without coordination:

### 14.1. Scan First, Then Register

```text
T1: application scans incoming/
T2: producer creates A.csv
T3: application registers WatchService
```

If `A.csv` is created at T2, the application may **miss A in scan T1** and also **receive no event for changes before T3**.

### 14.2. Register First, Then Scan

```text
T1: application registers WatchService
T2: application scans incoming/
T3: producer creates A.csv
T4: WatchService reports ENTRY_CREATE
```

This is usually better for narrowing the initial blind window, though it can cause **duplicate handling**: an entry appears in scan results and also gets an event. Moreover, the scan itself is not atomic if the directory is changing continuously.

### 14.3. Designing to Requirements

A reference flow:

1. Register watcher.
2. Scan current state.
3. Process accumulated events, **idempotently** by ID and version.
4. Reconcile again when needed and continue periodic scanning.
5. If strict accuracy for every historical operation is required, use a durable producer protocol.

There is no magic "watch then scan" incantation guaranteeing exactly-once without coordinating writers. Decide whether your problem only needs "eventually process every file still remaining in the directory" or strictly "record every single appearance."

## 15. Crashes, Restarts, Disconnections, and Non-Durable Event Sources

A `WatchService` lives in process memory. When the application stops or loses connection, **there is no standard WatchService replay mechanism** for changes occurring during downtime.

After restart:

- Create a new `WatchService`.
- Re-register watched directories.
- Perform a full scan of current state to recover the catalog.
- Process files currently present that haven't been processed/acknowledged.
- Use durable checkpoints and idempotency to prevent duplicate processing.
- If a file was deleted prior to restart, rely on another historical source to know it once existed.

### 15.1. Invalid Keys and Closed Service

`WatchKey.reset() == false` signals the registration is no longer valid. Depending on cause, check whether the directory still exists and re-register after recovery. Do not retry infinitely on a `Path` that lost access permissions.

When `WatchService.close()` is called, `take/poll` calls throw `ClosedWatchServiceException`. This is a normal lifecycle condition during intentional shutdown. Design an explicit stop flag and intentional service closure rather than catching all runtime exceptions and continuing an infinite loop.

### 15.2. `InterruptedException` from `take`/`poll`

`take()` and `poll(timeout, unit)` can throw `InterruptedException`. In multi-threaded applications, if a thread is interrupted, usually **restore the interrupt flag** and exit the loop or let upper layers handle it:

```java
try {
    WatchKey key = watcher.take();
    processKey(key);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

This is a **snippet inside a method** allowing `return`, with an application `processKey` method. Handle `ClosedWatchServiceException` in the shutdown path or per lifecycle management goals.

### 15.3. Do Not Swallow All Exceptions

If code has `catch (Exception ignored)` around the `WatchService` loop, the service can stop watching silently: closed, invalid key, provider failure, or thread interrupted. Maintain clear logging/metrics and error policies. Catching I/O/unsupported errors during creation/registration differs from receiving events and from errors inside file-processing jobs.

## 16. OVERFLOW Risk from a Slow Consumer

Even when the provider detects events, **an overly slow application** can also cause the queue to build up past its limit.

Useful measures:

- Read and retrieve keys promptly, **never spending minutes processing files directly on the listener thread**.
- Use a bounded queue to pass `Path`/dirty-directory work to workers; under overload, coalesce scan requests for the same directory.
- Track metrics for `OVERFLOW`, timeouts, invalid keys, registered directories, event processing time, and reconciliation time.
- Under overload, prioritize **state rescanning** rather than trying to interpret a known-incomplete event list.
- If an internal queue overflows, also **mark dirty** rather than silently dropping work.
- Apply rate limiting/backpressure to producers if you control coordination.

**Do not use `count()` to gauge total loss.** It counts observed/coalesced repeated events, not events undetected by the provider or dropped before reaching `WatchService`.

## 17. Security: Symlinks, Relative Paths, and TOCTOU

`event.context()` for ENTRY events is a **relative Path**. However:

1. A relative Path does not prove the entry is safe or remains under root after following symlinks.
2. An entry can be deleted/swapped between when the event was recorded and when the application opens it.
3. A symlink inside the watched directory can point outside the permitted zone.
4. If the parent directory is moved/renamed, `key.watchable()` may point to a path that no longer exists.
5. Another program may try creating many entries to cause event storms/overflow, or create oddly named files to trigger parser/logging bugs.

Security patterns:

- Keep a **fixed, application-controlled root**.
- Do not open paths from events without checking entry type and permissions at I/O time.
- If symlinks are disallowed, use `LinkOption.NOFOLLOW_LINKS` on supporting operations and design race protections.
- Enforce policies limiting size, filenames, formats, charsets, depth, and total processing time.
- Handle `NoSuchFileException` cleanly when files disappear.
- Never execute or blindly parse file contents merely upon `CREATE`/`MODIFY`.
- For strict security requirements, inspect `SecureDirectoryStream` when supported by the provider and control directory handles/ownership.

**Important:** `Path.normalize()` or `startsWith(root)` only resolve/compare paths lexically; they **do not** replace symlink and race verification. `WatchService` does not sandbox I/O performed from an event.

## 18. Operations That Produce Unexpected Events

### 18.1. Writing a File in Multiple Steps

Producer opens file, writes header, writes body, writes footer. `WatchService` may report one or more `ENTRY_MODIFY` events; the consumer cannot tell writing finished from the event alone.

### 18.2. Editors Using Temp Files and Renames

One Save command can create a temp file, write, delete or rename the old copy, and move the new file in. The watcher can see a sequence of create/delete/modify rather than a single modify. Do not infer editor transactions from event sequences.

### 18.3. Rapidly Created and Deleted Files

Polling providers may miss them. If the application must audit every appearance, use another durable event source.

### 18.4. Files Modified by a Remote Client

The API does not require all remote changes to be detected. Add periodic rescans and verify remote storage durability/consistency if critical to business logic.

### 18.5. Moved Directories

`WatchKey` may or may not invalidate depending on the provider; `watchable()`'s path may be stale. Do not check `key.isValid()` alone—verify the real directory and re-register when needed.

### 18.6. Registering Multiple Event Kinds on the Same Directory

When calling `register` again on the same `WatchService` for the same watchable, the API can **return the same key** and update its kinds/modifiers to the new registration. Do not treat each `register` call as an independent key for the same directory. The Javadoc notes pending events are not discarded merely by changing the registration set; nor does that make history durable.

## 19. What Happens When an Event Kind or Modifier Is Unsupported?

Calling `Path.register(...)` can throw:

- `UnsupportedOperationException` when kinds or modifiers are unsupported by the provider.
- `IllegalArgumentException` when the combination of kinds/modifiers is invalid.
- `ClosedWatchServiceException` if the service is closed.
- `IOException` on file system or registration errors.
- `SecurityException` in environments with corresponding permission controls.

`FileSystem.newWatchService()` itself may be unsupported by a provider. Even on supporting FileSystems, check **allowed event kinds**, whether the path is a directory, permissions, and provider type.

**Avoid risky workarounds:** do not automatically replace unsupported `ENTRY_MODIFY` with tight 1 ms polling everywhere, which creates massive I/O. If a fallback is needed, provide configurable scan cadence, load caps, metrics, and clearly documented guarantees.

### 19.1. `WatchEvent.Modifier` Is Strictly a Provider Extension Point

The API permits passing `WatchEvent.Modifier` to register, yet Java SE provides no standard set of sensitivity modifiers guaranteeing specific latency. **Do not depend on classes in internal namespaces** as a portable part of your application interface, especially since JDK modules and providers can change.

## 20. Reference Architecture: Ingesting Files Without Losing Still-Present Jobs

Suppose producers drop CSV files into `incoming/`. The goal is **not missing files that ultimately remain in the directory**, while accepting that `WatchService` only speeds up detection.

A sensible policy:

1. **Producer follows a publish contract:** write `*.partial`, finish and close the file; only then rename to `*.csv` or create a `*.ready` marker. If crash durability is required, verify sync/atomic move on the actual file store.
2. **Consumer registers watcher before initial scan**, yet still scans all existing `*.csv` files to recover pre-existing files.
3. On `ENTRY_CREATE/MODIFY/DELETE`, mark directory needing reconciliation; do not parse files inline in the listener.
4. On `OVERFLOW` or invalid key, trigger a **full rescan** and update registrations appropriately.
5. **Periodic scan** on a timer independent of events: compensates for missed remote/polling changes and downtime.
6. Select candidate files from current state; validate file type, root, permissions, schema, and size.
7. **Idempotent claim/ack** using a durable ID, avoiding duplicate processing when both scan and event spot the same file.
8. After processing, write a checkpoint/commit to durable storage; do not rely on having called `pollEvents`.
9. Monitor latency from publish to processing, overflow rate, recovery count, and pending file count.
10. If exact auditing of every file creation/deletion is needed, use a durable event source: `WatchService` alone is insufficient.

### 20.1. What This Contract Still Does Not Guarantee

Even a hybrid `WatchService` + periodic scan architecture does not capture **every transient mutation that vanished between two scans**. It fits the problem of reconciling **existing state**. To guarantee "every job is delivered exactly once," producer and consumer must share an idempotent protocol / durable queue or transactional store.

### 20.2. Updating Individual Files After Notification

If a file just got a modify event, a worker queue with bounded retries can process it. The worker must **open the real file** and handle `NoSuchFileException`, permissions, incomplete writes, charsets, and schemas. Do not hold onto an event object for hours like a "file handle"; context is only a relative name that can go stale.

## 21. Testing: What to Test Properly and What Not to Hardcode

Unit/integration tests for `WatchService` should separate:

**A. Stable Java API contracts:**

- Creating service via `fileSystem.newWatchService()` when supported.
- Registering a valid `Path` and obtaining a `WatchKey`.
- Handling event kinds by comparing with `StandardWatchEventKinds`.
- For ENTRY events, context is a relative `Path`; for OVERFLOW, context must not be assumed to be a `Path`.
- Calling `pollEvents()` and `reset()` per lifecycle.
- Cancelled/closed keys become invalid.
- `close()` causes blocked listeners to receive `ClosedWatchServiceException`.

**B. Provider-dependent behavior requiring integration tests in the target environment:**

- Whether events arrive when files are created via API and via external tools.
- Actual latency percentiles, not single-run observations.
- How many modify events a single write emits.
- Whether directory renames invalidate keys or keep them valid.
- Whether changes on a network share from **another machine** are received.
- Behavior when queues overflow / consumers are busy.
- Whether rapidly created/deleted files are missed.
- Impact of mounts/permissions/provider restarts.

**C. Failures to simulate:**

- Invalid key, closed watcher, interrupted thread.
- `poll(timeout)` returning null.
- `OVERFLOW` with null or non-Path context.
- Event arriving after file was deleted.
- Producer replacing file with symlink.
- Incomplete written content.
- Remote disconnection and re-initialization.
- Scanner failing mid-way.
- Application queue overload.
- Duplicate events triggering workers repeatedly.

### 21.1. Do Not Assert Fixed Expected Counts in Portable Tests

A test like "create a file and assert **exact 1 ENTRY_CREATE + 1 ENTRY_MODIFY** within 100 ms on every OS" is non-portable, because the specification provides no such guarantee. Assert **processing logic matching received events** and **filesystem reconciliation results**, paired with integration tests having wider timeouts in controlled environments.

### 21.2. Do Not Build Tests Requiring Real OVERFLOW

Queue limits are implementation-specific. Creating millions of files just to overflow a queue wastes resources and is not guaranteed reproducible. Better: extract `OVERFLOW` handling logic into a testable function, create a synthetic `WatchEvent`, or invoke "mark dirty + rescan" logic directly in unit tests; keep bounded stress integration tests separate.

## 22. Common Mistakes and Fixes

**1. "WatchService is a complete event log."** False; it only reports provider-observed changes, which can be coalesced/lost.

**2. "Every Save produces exactly one MODIFY."** False; one Save can generate many or unexpected events.

**3. "Receiving MODIFY means the writer finished."** False; the producer may still be writing.

**4. "No OVERFLOW means definitely nothing was missed."** False; remote changes/short-lived files can go undetected without OVERFLOW.

**5. "OVERFLOW has a Path context."** False; context may be null/provider-specific.

**6. "`event.context()` is an absolute path."** False; ENTRY context is a `Path` relative to the registered directory.

**7. "`poll(timeout)` returning null means nobody touched the directory."** False; just no key was retrieved during the wait.

**8. "WatchKey resets automatically after pollEvents."** False; the caller must call `reset()`.

**9. "A signalled key is re-queued for every event."** False; new events can accumulate on the same key until reset.

**10. "A valid WatchKey proves the directory is still at its old path."** False when a directory is moved/renamed; providers can keep the key valid.

**11. "Registering root watches every subdirectory."** False; register each directory individually as needed.

**12. "Registering a subdir upon seeing CREATE sees every file already created inside it."** False; a pre-registration race exists, so scan after registration.

**13. "Any Java path works with any WatchService."** No; they must share a compatible FileSystem/provider.

**14. "Remote shares always detect changes from other machines."** No such guarantee exists in Java SE.

**15. "No event reported ⇒ app can conclude file does not exist."** False; scan actual state.

**16. "Reading an event means the job is acknowledged."** False; `pollEvents` only removes notices from the key, not committing business jobs.

**17. "`System.currentTimeMillis()` when receiving an event is the exact file edit timestamp."** False; that is consumer observation time. `WatchEvent` does not standardize change timestamps.

**18. "Pairing adjacent create/delete as rename is reliable."** Uncertain; there is no portable rename pairing.

**19. "No need to close watcher because the program is long-running."** False; manage lifecycle/shutdown, release resources, and handle invalid keys.

**20. "Catching `RuntimeException` and retrying infinitely keeps the watcher alive."** False; `ClosedWatchServiceException`/unsupported/programming errors require explicit handling.

**21. "Scanning all files inline in the listener on every event is safer."** Not necessarily; slow listeners back up queues and cause overflows.

**22. "`normalize()` suffices to protect root when symlinks exist."** False; filesystem security/TOCTOU policies are required.

**23. "Start the scanner first and register later to avoid duplicate events."** Creates a blind window; watch first then scan with idempotency is better.

**24. "Old events after a restart can be recovered via WatchService."** No standard replay exists; use checkpoints/durable sources.

**25. "Use `event.count` to determine exact job counts."** False; `count` is observed/coalesced kind/context occurrences, not business jobs.

**26. "Internal sensitivity modifiers are standard Java."** No; provider-specific and must not be relied upon as portable guarantees.

## 23. WatchService Code Review Checklist

- [ ] Clarified whether the goal is **UI notification**, **reconciliation trigger**, or **durable audit**?
- [ ] If exact history is needed, is there a durable queue/producer protocol beyond `WatchService` alone?
- [ ] Is `WatchService` created from the directory's **own FileSystem**?
- [ ] Are unsupported watch/kinds/modifiers handled?
- [ ] Is `try-with-resources` or shutdown closing the watcher used?
- [ ] Are `ClosedWatchServiceException` and `InterruptedException` handled per lifecycle?
- [ ] Are `pollEvents()` and **reset() after processing** called?
- [ ] Is `reset()`'s result checked to detect invalid keys?
- [ ] Is a `WatchKey → directory` map kept when watching multiple directories?
- [ ] Is `OVERFLOW` checked **before casting context to Path**?
- [ ] Is there a **full rescan** plan on OVERFLOW/invalid key?
- [ ] Is there a **periodic rescan independent** of events to cover polling/remote gaps?
- [ ] Does code avoid assuming one event = one file save?
- [ ] Is it clear `count()` is not job count?
- [ ] Is provider-dependent event ordering/timeliness accepted?
- [ ] Are file changes **before writer completion** handled?
- [ ] Is a publish protocol like temp+rename/ready marker and content validation used?
- [ ] Is it clear `WatchService` is **non-recursive**?
- [ ] Are new subdirs registered/scanned in a controlled manner?
- [ ] Are races between registration, scan, events, and file processing accounted for?
- [ ] Are post-event missing files and symlinks pointing outside root handled?
- [ ] Is there a bounded queue/worker so the listener isn't stalled into overflow?
- [ ] Are metrics tracked: overflows, invalid keys, latency, rescan age, scanner errors, pending jobs?
- [ ] Tested on **actual target filesystems/providers**, including network mounts if used?
- [ ] Tested stop/restart/cancel/move directory and fallback when provider misses events?
- [ ] Clearly documented to clients and operators which guarantees are **not** provided by the API?

## 24. Self-Check Questions

**1.** What is `WatchService` used for? — Watching **provider-observed changes** on registered objects, usually directory entries.

**2.** Does Java SE guarantee events arrive within 100 ms? — **No**; timeliness is provider-dependent.

**3.** Are providers permitted to use polling instead of native notifications? — **Yes**.

**4.** Can a file created and deleted very quickly be missed? — **Yes**, especially with polling providers.

**5.** Are remote changes from another machine guaranteed to be detected? — **No**.

**6.** Does `ENTRY_MODIFY` prove the file finished writing? — **No**.

**7.** Does `ENTRY_CREATE` always happen once per logical Save? — **No**; Save may involve multiple operations.

**8.** Is there a portable `ENTRY_RENAME` kind? — **No**; create/delete can reflect renames without guaranteed pairing.

**9.** What does `OVERFLOW` report? — The implementation knows events may have been lost/discarded; rescan is needed.

**10.** Does seeing no `OVERFLOW` guarantee all events were received? — **No**.

**11.** What is the context of ENTRY events? — A `Path` **relative** to the registered directory.

**12.** Is `OVERFLOW`'s context always a `Path`? — **No**, it may be null.

**13.** Is `WatchEvent.count()` the number of byte writes or file records? — **No**.

**14.** Does `poll(timeout) == null` mean no actual changes occurred? — **No**, only that no key was retrieved during the wait.

**15.** Why must `key.reset()` be called? — Returns the key to ready state so it can be signalled/queued again.

**16.** What does `reset() == false` mean? — The key is no longer valid/registered.

**17.** Does renaming a directory always invalidate its key immediately? — **No**, implementation-dependent.

**18.** Does registering root automatically watch files in every subdir? — **No**.

**19.** When a new subdir appears, what must be done? — Register the subdir if needed and **scan inside** to close the blind window.

**20.** Why is periodic scanning still necessary alongside `WatchService`? — To compensate for missed/remote/polling events and recover state.

**21.** Does `WatchService` replay events while the application was down? — **No**.

**22.** How do you handle duplicate events? — Idempotency, persistent job IDs/claim/ack, without relying on event counts.

**23.** What should you do if the listener is too slow? — Offload heavy I/O to a bounded worker queue, mark dirty, and rescan if needed.

**24.** Is a file missing when `ENTRY_CREATE` arrives a `WatchService` bug? — No; the filesystem can change between detection and consumption.

**25.** If you must guarantee capturing every file that was created and deleted, is `WatchService` + periodic scan enough? — **No**; you need producer history / a durable source.

**26.** Is using `key.watchable()` as a `Path` after directory move guaranteed accurate? — **No**, key/path semantics can become stale depending on the provider.

## Current Official Documentation

- [Java SE 17 — WatchService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchService.html): contract on queues, close, overflow, MODIFY not meaning writer finished, and all **platform dependencies** (native/polling/timeliness/order/short-lived/remote).
- [Java SE 17 — WatchKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchKey.html): signalled/ready state, `pollEvents`, `reset`, `cancel`, invalid key, and directory move/rename caveat.
- [Java SE 17 — WatchEvent](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, and `context`.
- [Java SE 17 — StandardWatchEventKinds](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, `OVERFLOW`.
- [Java SE 17 — Watchable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Watchable.html): `register`, event kinds, and modifiers.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `newWatchService()`, provider/Path relationship.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `newDirectoryStream`, `walkFileTree`, `isRegularFile`, `readAttributes`, `move`, and reconciliation operations.

**Remember:** `WatchService` **does not** guarantee latency, ordering, counts, or completeness of all filesystem changes across all providers. It may use native notifications or polling; very short-lived files and changes from remote systems may go undetected; `ENTRY_MODIFY` does not prove the writer finished; and `OVERFLOW` requires rescanning. Use `WatchService` to **trigger fast processing**, combined with **periodic reconciliation**, real file inspection, idempotent processing, key lifecycle management, and a durable event source when high reliability is required.
