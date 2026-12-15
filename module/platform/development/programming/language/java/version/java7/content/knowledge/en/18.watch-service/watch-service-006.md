# `OVERFLOW` and Rescanning Actual State with `WatchService` in Java

## 1. When Change Notifications Are No Longer Complete

An application monitoring a directory with `WatchService` may need to know which files were newly created, which were deleted, and which were modified. The normal flow is to register the directory, receive a `WatchKey`, process `WatchEvent`s, call `reset()`, and continue listening. However, when the operating system or implementation cannot keep up with the rate of changes, **some events may be lost or discarded**.

Java provides a special event:

~~~java
StandardWatchEventKinds.OVERFLOW
~~~

`OVERFLOW` is a signal of **possible event loss**, not the name of a lost file. It requires the program to re-evaluate the trustworthiness of its held catalog and, when correctness matters, **rescan the actual state of the directory/file system**.

Example:

~~~text
Directory inbox/             Index held by the program
    old.txt                      old.txt
    keep.txt                     keep.txt

Many rapid changes occur; some events are discarded.
    old.txt is deleted
    new.txt is created
    keep.txt changes contents

WatchService reports OVERFLOW.
    |
    v
Do not guess lost filenames from events.
    |
    v
Rescan inbox/ and compare new state with old index.
    |
    +-- added: new.txt
    +-- removed: old.txt
    +-- modified: keep.txt
~~~

This is an **illustrative diagram**, not a promise that every scan yields an atomic snapshot. This unit belongs to the **`WatchService`** topic in Java NIO.2.

**Objectives after this lesson:**

1. Accurately explain `StandardWatchEventKinds.OVERFLOW`, scenarios where it can arise, and its informational limits.
2. Distinguish `OVERFLOW` from `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, and event coalescing.
3. Understand why `OVERFLOW`'s `event.context()` **must not be cast to `Path` by default**.
4. Design a *dirty* flagging mechanism and **reconciliation** (rescanning to reconcile actual state).
5. Preserve the `WatchKey.pollEvents()` → `reset()` → continue receiving events lifecycle, even when rescanning is needed.
6. Know what can and cannot be inferred from filenames, sizes, modified times, hashes, metadata, and filesystem snapshots.
7. Handle lost registrations, multiple directories, subtrees, provider limits, remote filesystems, and scan concurrency races.
8. Compile/run a Java 21 example testing the `OVERFLOW` branch via **deliberate simulation**, rather than pretending to have triggered a real OS overflow.

**Currency:** `WatchService`, `WatchKey`, and `StandardWatchEventKinds` date from Java 7 and **remain applicable on Java 21 and modern JDKs**. This lesson uses standard APIs, without recommending legacy approaches or treating `WatchService` as a guaranteed event journal it does not provide.

## 2. Normal Processing Model of `WatchService`

An event-consuming program typically follows this lifecycle:

~~~text
Create WatchService
     |
Register directory with ENTRY_* kinds
     |
Retrieve WatchKey via poll() / poll(timeout) / take()
     |
key.pollEvents() -> iterate WatchEvents
     |
Process events; on OVERFLOW, flag rescan needed
     |
key.reset() -> check validity boolean
     |
Continue watching / stop when closing watcher
~~~

Components:

| Component | Role |
| --- | --- |
| `Path.register(...)` | Registers a directory with `WatchService` |
| `WatchService.poll()` | Retrieves a ready key or returns `null` immediately |
| `WatchService.poll(timeout, unit)` | Waits up to timeout, may return `null` |
| `WatchService.take()` | Waits until a key is available |
| `WatchKey.pollEvents()` | Retrieves and clears the key's pending event list |
| `WatchKey.watchable()` | Returns the registered object, usually the directory `Path` |
| `WatchKey.reset()` | Returns key to a state where it can be signalled again; returns false if invalid |
| `WatchKey.cancel()` | Cancels a single registration |
| `WatchService.close()` | Closes the entire service and associated registrations |

One key can accumulate **multiple events**. It is placed on the queue when transitioning from *ready* to *signalled*; events arriving while the key remains signalled may accumulate without re-enqueueing the same key again. After processing a batch, you must call `reset()` so the system continues waking up properly.

**Without `reset()`, there is no sound, sustainable watching model**, no matter how well your `OVERFLOW` handling is written. However, `reset()` also **does not recover lost events**.

## 3. What Is `OVERFLOW` Under the API Contract?

The constant:

~~~java
WatchEvent.Kind<Object> overflowKind = StandardWatchEventKinds.OVERFLOW;
~~~

This is an illustrative snippet with imports for `WatchEvent` and `StandardWatchEventKinds`.

The Java SE 21 Javadoc describes `OVERFLOW` as a special event indicating that **events may have been lost or discarded**.

When the filesystem generates changes faster than the application/provider can receive and process them, the implementation may enforce limits on accumulated events. When the implementation **knows it has discarded events**, it arranges for `pollEvents()` to return an `OVERFLOW` event. This does not turn `WatchService` into a complete log: there are still cases where a provider cannot observe or detect changes, especially on some remote/network systems.

### 3.1. No Need to Register `OVERFLOW`

You normally register:

~~~java
WatchKey key = directory.register(watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_MODIFY,
        StandardWatchEventKinds.ENTRY_DELETE);
~~~

This is an illustrative snippet requiring an existing directory and compatible watcher. You **do not** have to register `OVERFLOW` separately to receive it. It can be reported regardless of which `ENTRY_*` kinds were registered.

**Do not add `OVERFLOW` as a required kind in `register` to "enable" lost-event detection.** The Javadoc specifies it as a special event that requires no registration.

### 3.2. `context()` Is Not Necessarily a Filename

Standard `ENTRY_CREATE`/`ENTRY_DELETE`/`ENTRY_MODIFY` events have `WatchEvent.Kind<Path>`; `context()` is typically an entry name relative to the registered directory. `OVERFLOW` has **`WatchEvent.Kind<Object>`**:

- `OVERFLOW`'s `context()` is **implementation-specific** and **may be `null`**.
- `OVERFLOW`'s `count()` may be greater than `1`.
- `count()` **is not** a list of lost filenames or evidence allowing their reconstruction.
- An `OVERFLOW` event does not reveal which files were created/deleted/modified, change order, or old contents.
- Do not cast every `WatchEvent<?>.context()` to `Path` before checking `kind()`.

Correct classification pattern:

~~~java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        directoryIsDirty = true;  // Needs resynchronization.
        continue;                 // Do not assume event.context() is a Path.
    }
    if (event.context() instanceof Path relative) {
        Path changed = ((Path) key.watchable()).resolve(relative);
        // This is only a hint that the name changed needs re-checking.
    }
}
boolean stillValid = key.reset();
~~~

This is an **illustrative pattern** requiring appropriate variables and exception handling. The goal is to prioritize classifying `OVERFLOW` before using `context()`. `stillValid == false` means the registration is invalid; continuing to read notifications from the same key as if it were valid is wrong.

### 3.3. Difference Between Event Coalescing and Event Loss

| Phenomenon | Meaning | Suggested Action |
| --- | --- | --- |
| Multiple `ENTRY_MODIFY` coalesced, `count() >= 1` | Provider condensed modification notifications | Inspect **current state**; do not count saves by event count |
| `ENTRY_CREATE` with `count()==1` | An entry was observed created/moved in | Inspect actual file if reading it |
| `ENTRY_DELETE` with `count()==1` | An entry was observed deleted/moved out | Update index per policy, accounting for possible recreation |
| `OVERFLOW` | Events may have been lost/discarded | Mark **untrusted**, rescan/reconcile |

**Coalescing does not equal OVERFLOW.** A continuously modified file may produce only a single MODIFY event with count greater than one without the provider having discarded information in the same sense as overflow. Even so, even without overflow, `WatchService` still does not promise every logical write produces a separate event.

## 4. Why Processing Only the Remaining Events Is Insufficient

Suppose an index is built from events:

~~~text
Index state at t0: [old.txt, keep.txt]

Reality:
t1: old.txt is deleted, DELETE event discarded
t2: new.txt is created, CREATE event discarded
t3: keep.txt changes content, MODIFY discarded
t4: OVERFLOW is returned

If only remaining events are processed:
- old.txt remains wrongly in the index.
- new.txt is never added.
- keep.txt holds stale data.
~~~

If after `OVERFLOW` you simply skip the event and `reset()`, the program can continue receiving future notifications yet **will not fix past discrepancies**. Hence it needs an **alternate source of truth**: the actual file listing/metadata/content in storage.

**Principle:** `WatchService` is a **change-detection signal**, not a complete state database. When information may be lost, you must **reconcile against actual state**.

The reconciliation process is called **reconciliation**: capturing a current logical view from the filesystem, comparing it with the old index, and generating corresponding updates or replacing the index.

## 5. Minimal Algorithm: Mark Dirty → Rescan → Diff → Update Index

A general workflow:

~~~text
                          +---------------------+
                          | Watch event batch   |
                          +---------------------+
                                     |
                    +----------------+------------------+
                    |                                   |
             ENTRY_* events                         OVERFLOW
                    |                                   |
          Mark affected names                   Mark directory
          needing recheck                       DIRTY/UNTRUSTED
                    |                                   |
          Try reading state of names            Schedule full rescan
                    |                                   |
                    +----------------+------------------+
                                     |
                        Read filesystem state
                                     |
                      Compare with old snapshot/index
                                     |
                      Add / remove / update index entries
                                     |
                      Verify, continue watching
~~~

A simple organization:

1. Maintain a `Map<RelativePath, FileState>` for the watched directory.
2. On normal `ENTRY_*` events, treat them as **hints** and re-check that item; duplicate names can be coalesced to reduce I/O.
3. On `OVERFLOW`, set `dirty=true` for the directory or appropriate subtree without guessing lost items.
4. Schedule a **full scan** of the entire indexed scope and corresponding registrations.
5. Diff `previous snapshot` vs. `new snapshot` to find added, removed, and modified entries.
6. Update the index from a successful scan; do not mark "in sync" if scanning failed or lacks race handling.
7. Continue capturing events generated during scanning and have a strategy to re-scan when needed.
8. Periodically reconcile if correctness is required, even **without `OVERFLOW`**, because not every change source is detected by providers.

### 5.1. What Is "Actual State"?

Depends on the use case:

| Application Goal | `FileState` May Contain | Limitations |
| --- | --- | --- |
| Display list of filenames | Relative `Path` / entry type | Does not detect content changes under same name |
| Record updated files | Size + lastModifiedTime + metadata | May miss same-size edits or coarse timestamps |
| Sync file contents | Content hash from read bytes | Must read data (I/O/CPU cost); races if modified while hashing |
| Manage versioned objects | Version/generation/ETag from supporting backend | Not a universal property of every `Path` |
| Subtree inventory | Directory + file structure + symlink policy | Must manage recursive registrations and directory create/delete |

**Do not choose "filename only"** if content changes must be detected. In the Java example below, we deliberately store **full contents of a few small UTF-8 files** so `modified` is clearly detected. This is a choice **for the lesson**, not how to index huge files in production.

### 5.2. Comparing Two Snapshots

Suppose:

~~~text
Snapshot before: {keep.txt=one, old.txt=gone}
Snapshot after:  {keep.txt=two, new.txt=new}

Added:    new.txt
Removed:  old.txt
Modified: keep.txt
~~~

Algorithm:

- `added` = names in the new snapshot not present in the old snapshot.
- `removed` = names in the old snapshot no longer present in the new snapshot.
- `modified` = names in both snapshots whose `FileState` values differ.
- After successful processing, update the index to the new snapshot.

**Note:** if a file is deleted and recreated with the same name **and identical contents**, two snapshots under a name+content model will see no difference. If business logic cares about **identity** or every historical operation, use appropriate version/fileKey/provider journal mechanisms. `WatchService` also does not guarantee history reconstruction like a transaction log.

## 6. Complete Java 21 Program: Simulating OVERFLOW and Scanning Real Files

To test overflow-handling code **accurately and reproducibly**, we do not try to "fill up" the OS queue with thousands of writes and guess whether `OVERFLOW` appears. Queue limits, event emission, and timing are provider-specific, making such a test flaky.

Instead, the example separates two concerns **cleanly**:

1. Real operations on a temporary directory: create two files, take a snapshot, modify one file, delete one file, create a new file.
2. Feed **a simulated `WatchEvent<Object>` of kind `OVERFLOW`** into the event receiver, mark dirty, and rescan the real filesystem to accurately detect `added`/`removed`/`modified`.

The example **does not claim the OS actually generated OVERFLOW**. It tests the lost-event signal handler and rescan algorithm reproducibly.

Create `src/main/java/demo/OverflowReconciliationExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Stream;

public final class OverflowReconciliationExample {
    private OverflowReconciliationExample() {}

    record Changes(List<String> added, List<String> removed,
                   List<String> modified) {}

    static TreeMap<String, String> scanSmallTextFiles(Path directory)
            throws IOException {
        TreeMap<String, String> files = new TreeMap<>();
        try (Stream<Path> stream = Files.list(directory)) {
            for (Path entry : stream.toList()) {
                if (Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)) {
                    files.put(entry.getFileName().toString(),
                            Files.readString(entry, StandardCharsets.UTF_8));
                }
            }
        }
        return files;
    }

    static Changes difference(Map<String, String> before,
                              Map<String, String> after) {
        TreeSet<String> added = new TreeSet<>(after.keySet());
        added.removeAll(before.keySet());

        TreeSet<String> removed = new TreeSet<>(before.keySet());
        removed.removeAll(after.keySet());

        List<String> modified = new ArrayList<>();
        for (String name : before.keySet()) {
            if (after.containsKey(name)
                    && !before.get(name).equals(after.get(name))) {
                modified.add(name);
            }
        }
        modified.sort(String::compareTo);
        return new Changes(List.copyOf(added), List.copyOf(removed),
                List.copyOf(modified));
    }

    static final class Index {
        private Map<String, String> files;
        private boolean dirty;

        Index(Map<String, String> initial) {
            this.files = Map.copyOf(initial);
        }

        void accept(WatchEvent<?> event) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                dirty = true;
                return; // No file name can be trusted for OVERFLOW.
            }

            if (event.kind() == StandardWatchEventKinds.ENTRY_CREATE
                    || event.kind() == StandardWatchEventKinds.ENTRY_DELETE
                    || event.kind() == StandardWatchEventKinds.ENTRY_MODIFY) {
                dirty = true;
            }
        }

        Changes reconcile(Path directory) throws IOException {
            TreeMap<String, String> fresh = scanSmallTextFiles(directory);
            Changes changes = difference(files, fresh);
            files = Map.copyOf(fresh);
            dirty = false; // Valid only for this successful scan in this demo.
            return changes;
        }

        boolean isDirty() {
            return dirty;
        }

        TreeSet<String> names() {
            return new TreeSet<>(files.keySet());
        }
    }

    // Synthetic test double, NOT an event sent by the real file system.
    static final class SimulatedOverflow implements WatchEvent<Object> {
        @Override
        public Kind<Object> kind() {
            return StandardWatchEventKinds.OVERFLOW;
        }

        @Override
        public int count() {
            return 2;
        }

        @Override
        public Object context() {
            return null;
        }
    }

    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("overflow-snapshot-");
        Path keep = directory.resolve("keep.txt");
        Path old = directory.resolve("old.txt");
        Path added = directory.resolve("new.txt");

        try {
            Files.writeString(keep, "one", StandardCharsets.UTF_8);
            Files.writeString(old, "gone", StandardCharsets.UTF_8);

            try (WatchService watcher =
                    directory.getFileSystem().newWatchService()) {
                WatchKey key = directory.register(watcher,
                        StandardWatchEventKinds.ENTRY_CREATE,
                        StandardWatchEventKinds.ENTRY_MODIFY,
                        StandardWatchEventKinds.ENTRY_DELETE);

                Index index = new Index(scanSmallTextFiles(directory));
                System.out.println("watch-key-valid=" + key.isValid());
                System.out.println("initial=" + index.names());

                // These mutations are deterministic; real event delivery is not.
                Files.writeString(keep, "two", StandardCharsets.UTF_8);
                Files.delete(old);
                Files.writeString(added, "new", StandardCharsets.UTF_8);

                WatchEvent<Object> simulated = new SimulatedOverflow();
                index.accept(simulated);
                System.out.println("overflow-simulated="
                        + (simulated.kind() == StandardWatchEventKinds.OVERFLOW));
                System.out.println("overflow-context-null="
                        + (simulated.context() == null));
                System.out.println("dirty-after-overflow=" + index.isDirty());

                Changes changes = index.reconcile(directory);
                System.out.println("added=" + changes.added());
                System.out.println("removed=" + changes.removed());
                System.out.println("modified=" + changes.modified());
                System.out.println("dirty-after-reconcile=" + index.isDirty());
                System.out.println("reconciled=" + index.names());

                key.cancel();
                System.out.println("key-valid-after-cancel=" + key.isValid());
            }
        } finally {
            Files.deleteIfExists(keep);
            Files.deleteIfExists(old);
            Files.deleteIfExists(added);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Use **JDK 21** from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/OverflowReconciliationExample.java
java -cp out demo.OverflowReconciliationExample
~~~

**Exact stdout verified on the Windows default filesystem:**

~~~text
watch-key-valid=true
initial=[keep.txt, old.txt]
overflow-simulated=true
overflow-context-null=true
dirty-after-overflow=true
added=[new.txt]
removed=[old.txt]
modified=[keep.txt]
dirty-after-reconcile=false
reconciled=[keep.txt, new.txt]
key-valid-after-cancel=false
~~~

### 6.1. Output Explanation

- `watch-key-valid=true`: the temporary directory was successfully registered with that filesystem's `WatchService`. This **does not** prove the watcher emitted `OVERFLOW`.
- `initial=[keep.txt, old.txt]`: the initial index contains two files.
- `overflow-simulated=true`: the test double returns kind `OVERFLOW`. It **is not** a real notification from the kernel or filesystem provider.
- `overflow-context-null=true`: simulates a null context permitted by the Javadoc; the code requires no filename from the event.
- `dirty-after-overflow=true`: the handler marks the index untrusted.
- `added=[new.txt]`: the actual scan finds one new name.
- `removed=[old.txt]`: the old name is gone.
- `modified=[keep.txt]`: the name remained while contents changed (`"one"` → `"two"`), which filename-only comparison would miss.
- `dirty-after-reconcile=false`: in this test **no concurrent actor modifies files during scanning**, so the index is considered synced after a successful scan. This **is not** a guarantee that rescanning is always atomic in real systems.
- `reconciled=[keep.txt, new.txt]`: the new snapshot reflects the two remaining files.
- `key-valid-after-cancel=false`: cancelled registration via `cancel`; `WatchService` is also closed by try-with-resources.

### 6.2. Why Does the Code Use `Files.list` and `NOFOLLOW_LINKS`?

`Files.list(directory)` returns a `Stream<Path>` holding directory resources, so the example wraps it in try-with-resources. `Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)` selects direct regular files only, **not** following symbolic links into out-of-scope files or directories.

This is **a demo policy choice**, not a claim that `NOFOLLOW_LINKS` eliminates all path races. If another actor can swap the entry after `isRegularFile` and before `readString`, TOCTOU still exists. In the single-threaded demo controlling all operations, the outcome is deterministic.

### 6.3. Why Store Full Content Strings?

The test files are only a few bytes of valid UTF-8, so `Map<String,String>` makes content changes easy to observe. In production applications:

- Do not blindly call `Files.readString` on millions of files or gigabytes of data.
- If content change detection is needed, use checksums/hashes over data and appropriate metadata, noting that reads carry I/O cost and races of their own.
- If only a file list is needed, storing names and entry types may suffice.
- If strict object identity/version tracking is needed, use storage snapshot/journal/versioning capabilities rather than inferring from filenames or timestamps.
- When reading a file fails mid-scan, **do not mark the rescan successful** for the failed portion; keep dirty state and retry in a controlled manner.

### 6.4. What Does the Simulated Event Test?

We tested **the logic when an OVERFLOW event occurs**: marking dirty, reconciling with the filesystem, and updating the map. We **did not** test that the default filesystem automatically emits `OVERFLOW` if the queue overflows within a given time.

For integration testing with a real provider, you can generate heavy change workloads and observe, but do not write unit tests assuming "after N files, OVERFLOW is guaranteed," because event batching, coalescing, queue capacity, and providers vary across OSes/JDKs. Unit tests using test doubles or extracted event-handling functions remain deterministic and focused on required behavior.

## 7. How to Receive `OVERFLOW` in a Real WatchService Loop

**Production code skeleton example**, not a standalone program:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WatchKey key = watcher.take(); // May throw InterruptedException.
    Path directory = (Path) key.watchable();
    boolean fullRescanNeeded = false;
    Set<Path> changedNames = new HashSet<>();

    for (WatchEvent<?> event : key.pollEvents()) {
        if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
            fullRescanNeeded = true;
            continue;
        }

        if (event.context() instanceof Path relative) {
            changedNames.add(relative);
        }
    }

    boolean valid = key.reset();

    if (!valid) {
        // Mark lost registration, notify/rescan, and handle re-registration.
    }

    if (fullRescanNeeded) {
        // Queue a full rescan task for directory, WITHOUT relying on event names.
    } else {
        // Queue names in changedNames to check current state.
    }
}
~~~

This snippet requires `watcher`, `Set`, `HashSet`, and corresponding imports. `InterruptedException`, `ClosedWatchServiceException`, I/O, and watcher lifecycle management must be handled at an outer layer. It **intentionally leaves worker queues/reconciliation unimplemented** so a short loop does not pretend to be a complete production monitor.

Key points:

1. **Read the entire batch** from `pollEvents()`, not stopping at the first event.
2. **Prioritize `OVERFLOW`**: once overflow is seen, handling only `changedNames` is **insufficient** to recover potentially lost entries.
3. **`reset()` must still be called** after processing the batch; `OVERFLOW` does not replace reset.
4. If `reset()` returns false, the registration is invalid: inspect the directory and re-register if needed. Rescanning does not make an invalid key valid again.
5. Offload scanning to a bounded thread/queue if scans are expensive; avoid stalling the event consumer so the queue doesn't back up further.
6. Scan count should not grow unboundedly across 100 consecutive overflow events: coalesce dirty flags per directory, cap concurrent scan jobs, and allow re-scanning if mutations arrive during a scan.
7. When a directory is deleted/renamed, `key.watchable()` may still return the old path; that **does not guarantee the path is still valid**, so re-registration must verify the target object.

### 7.1. Processing Events Across Multiple Threads

`WatchService` and `WatchKey` are designed to be safe for multi-threaded use, yet if multiple consumers take keys:

- Only one worker should own processing events for **one key** at a time.
- Do not `reset()` a key **before** finishing processing its batch; the Javadoc warns this can cause concurrent processing for the same object.
- Heavy tasks like reading large files or scanning can be handed to a worker queue, provided index writes and dirty state are properly coordinated.
- The watcher event pipeline and reconciliation worker must coordinate using locks, serial executors, versions/generations, or another synchronization mechanism rather than mutating an unsafe `Map` concurrently.

The `Index` example in Section 6 is single-threaded, not a thread-safe design for multi-worker services.

## 8. Rescanning While the File System Continues Changing: The Race Problem

**A single `Files.list` or `Files.walk` call is not a transactional snapshot of the entire directory.** While you enumerate entries, other actors can create/delete/modify files. Thus, **a scan returning successfully does not itself prove the index reflects every change at a single point in time**.

A scenario:

~~~text
t0: receive OVERFLOW, mark directory DIRTY
t1: begin scanning directory
t2: during scan, another process creates z.txt
t3: scan completes without observing z.txt
t4: code unconditionally clears DIRTY flag
t5: no new events arrive for z.txt
=> index still misses z.txt
~~~

**Architectural fix:** do not just scan once and consider it done. Coordinate dirty state, incoming events, re-scanning if mutations occurred during a scan, or storage snapshots/journals when strong correctness is needed.

### 8.1. A Controlled Best-Effort Strategy

For an **eventual consistency** synchronization system:

1. Register watches for target directories.
2. Scan to build a baseline index; while scanning, **keep collecting events** or let the bounded queue retain them.
3. Coalesce received events and flag names/directories needing verification; on `OVERFLOW`, require a full rescan.
4. After scanning, process events that arrived during the scan window, or trigger another reconciliation pass if dirty remains set.
5. Use a **generation counter**/job version so stale scan workers do not overwrite newer snapshots.
6. Enforce resource limits/backoff; if a scan fails, keep dirty set and report out-of-sync status.
7. Perform **periodic reconciliation** per operational needs, even when the watcher emits no events.
8. Record metrics for overflow count, latest scan age, scan failure count, registered directories, and convergence lag.

This is a **best-effort strategy**, not a proof that registration + scan + event drain forms an atomic snapshot. For business logic requiring exact per-operation history or strong consistency, use transactions/snapshots/journals or appropriate storage interfaces.

### 8.2. Suggested State Machine

~~~text
CLEAN
  | ENTRY_*              | OVERFLOW
  v                      v
PENDING_NAMES          DIRTY_FULL
  |                      |
  | process names        | scan full scope
  v                      v
CLEAN or DIRTY         VALIDATING
                         |
                +--------+--------+
                |                 |
         new events, error,    scan complete,
         or version changed    no longer dirty
                |                 |
                v                 v
            DIRTY_FULL          CLEAN
~~~

Whichever state machine is used, distinguish:

- **Scan finished** describes the scan job.
- **Caught up with actual state** is a stronger consistency requirement.
- **No new events** does not prove the file system is immutable.
- **Key reset** relates only to the notification lifecycle, not index recovery.

## 9. Rescan One Directory or the Entire Tree?

`WatchService` typically monitors **direct entries of each registered directory**; it **does not automatically register all subdirectories recursively**.

Example:

~~~text
project/               key A registered
   src/                key B registered
      App.java
      util/             not registered
         Codec.java
~~~

If an `OVERFLOW` affects `key A`, at minimum `project/` watched by key A must be examined. Yet if the application manages an entire subtree, lost events may include **creation/deletion of a subdirectory**: you might have missed the chance to register a watcher for a new subtree.

Therefore, in whole-tree watching models, reconciliation usually must:

- Rescan dirty directories to identify newly added or deleted directories/files.
- **Reconcile the directory registration set as well**, not just the file list.
- Register watchers for new directories required by policy.
- Remove/cancel keys for directories that are no longer applicable.
- When needed, scan deeply into newly discovered directories to collect descendants that already existed prior to registration.
- Consider a full subtree rescan when the scope of change cannot be isolated to a single key.

Do not use `Files.walk(root, Integer.MAX_VALUE)` unconditionally on untrusted data. Enforce depth limits, entry count limits, time budgets, and explicit symlink policies.

### 9.1. Symlinks Can Lead Outside the Intended Scope

If a directory in the subtree is a symbolic link to an external directory, inadvertently following the link during scan/registration can take the application outside the expected area. In the test example, `Files.isRegularFile(..., LinkOption.NOFOLLOW_LINKS)` deliberately skips symlinks when taking a snapshot. In real applications, decide:

- Should symlinks be followed when discovering directories to register?
- Is `root` an authorized area?
- Could other users swap symlinks after a check?
- What protects sensitive reads/writes against TOCTOU?

**Rescanning does not itself establish a security boundary.** Authorization and filesystem access control are separate from handling event loss.

## 10. OVERFLOW Is Not the Only Case Requiring a Rescan

Even when **`OVERFLOW` is never observed**, an index can drift from actual state because:

- A file is created and deleted too quickly between provider polling cycles.
- A remote filesystem does not report or under-reports changes.
- The process stopped while changes occurred; on restart, there is no historical event replay.
- A subdirectory had not yet been registered (recursive watcher bootstrap race).
- Events were coalesced or arrived after business logic assumed an ordering.
- A file changed contents while the indexer could not open it due to active writes or locks.
- A `WatchKey` registration became invalid without the application noticing/recovering in time.

Thus **rescanning after overflow is mandatory under a correctness policy, and periodic rescanning is also commonly useful** when convergence with the filesystem is required.

A system with strict data requirements should not rely on `WatchService` as its **sole source of truth**. Use versioning, content-addressed storage, journals, file system snapshots, or transactional metadata if the infrastructure supports them.

## 11. Error Management During Scanning

| Scenario | Example | Handling |
| --- | --- | --- |
| Directory no longer exists | `NoSuchFileException` or invalid key | Unregister, verify path, re-register when appropriate |
| Missing listing permission | `AccessDeniedException` | Report error and keep out-of-sync state; do not return a fake empty snapshot |
| File disappears between list and read | `NoSuchFileException` reading entry | Accept volatility, retry/rescan per policy |
| File actively being written | Read content may be incomplete | Use write-completion protocol or snapshot source |
| Wrong charset reading text | `MalformedInputException` | Do not swallow as "file missing"; use proper format |
| `OVERFLOW` during scan | Additional events may be lost | Mark another reconciliation pass needed or validate generation |
| Invalid WatchKey | `reset() == false` | Review registration and scan scope |
| Closed WatchService | `ClosedWatchServiceException` | Stop monitor and release resources |
| Thread interrupted | `InterruptedException` | Propagate or restore interrupt and exit |
| Too many files | Scan overloads RAM/IO | Shard work, limit/batch, metrics, and backoff |

A **crucial rule**: handling `IOException` by returning an empty map is dangerous. It can cause reconciliation to conclude **every file was deleted**, when in reality the application merely lacked permission to read the directory.

A better result model is a status-bearing type: `SUCCESS(snapshot)` or `FAILURE(cause)`. Only commit a new snapshot to the index when the scan succeeded by business definition.

### 11.1. When Is Content Hashing Needed?

When detecting content changes under the same filename is required, comparing `Files.size` and `Files.getLastModifiedTime` metadata alone is sometimes insufficient:

- Two different contents can have the exact same byte length.
- Timestamp resolution differs across file systems; some operations preserve or alter timestamps.
- Renames/hard links/atomic replacements can leave name and size unchanged.
- Reading metadata at separate moments does not create a transactional snapshot.

Content hashing improves confidence when comparing **read bytes**, though hashing still has races if the file changes while being read and incurs high I/O cost for large files. When strong consistency is needed, use proper identity/version/snapshot mechanisms; do not turn hashing into a false atomic guarantee over the entire filesystem.

## 12. Testing: Testing Overflow Handling vs. Trying to Force Real Overflow

### 12.1. Unit Tests Must Be Deterministic

Separate:

1. **Function receiving a `WatchEvent<?>`**, inspecting `kind` and marking state.
2. **Function scanning a directory** and returning a snapshot.
3. **Function diffing** two snapshots.
4. **Function applying results** to the index and managing generation/dirty flags.

This lets you pass a `WatchEvent<Object>` test double returning `OVERFLOW` to verify handler behavior **without** creating tens of thousands of external files. The program in Section 6 follows this exact pattern.

Additional cases to test:

- `OVERFLOW` with `null` context.
- `OVERFLOW` with a non-`Path` context.
- `count()` greater than `1` where logic still just marks dirty without guessing filenames.
- New files, deleted files, and modified files with the same name; content changed while keeping size identical.
- Scan failing mid-way: **do not commit** a partial snapshot.
- New events arriving during scan: new generation is not forgotten.
- Multiple consecutive `OVERFLOW`s: coalesce work, avoid running multiple concurrent rescans for the same directory.
- Cancelled key or closed watcher: avoid accidentally continuing to use old registrations.

### 12.2. Integration Tests with a Real OS/Provider

You can create/delete batches of files to **observe** how a specific provider coalesces and reports overflow. However:

- Do not assume a fixed threshold N always triggers overflow.
- Do not treat event counts observed on Windows as a rule for Linux/macOS or network FSes.
- Do not rely on `Thread.sleep` timing to assert "after 100 ms events are guaranteed to arrive."
- Do not claim a test verified kernel `OVERFLOW` if you only fed it simulated events.
- Do not run tests creating millions of files in shared directories just to cause overload.

The most important tests check: **even when events are lost**, does the system **converge back** to actual file state?

## 13. Common Mistakes to Avoid

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Ignoring `OVERFLOW` as an unimportant event | Index may miss or retain stale items | Mark dirty, full rescan, and reconcile |
| Casting every `event.context()` to `Path` | `OVERFLOW` can have `null` context | Classify `kind()` first |
| Thinking `count()` lists lost filenames | Count contains no filenames/history | Discover state via scan |
| Thinking `OVERFLOW` must be registered explicitly | API delivers overflow even without registering it | Register the `ENTRY_*` kinds you want to watch |
| Only resetting the key and assuming discrepancies are fixed | Reset only restores key lifecycle | Reconcile index with filesystem |
| Handling only names from remaining events after `OVERFLOW` | Lost events have no remaining names | Scan the full affected scope |
| Thinking a scan is a transactional snapshot | Files can change mid-scan | Track dirty/generation, repeat scan, or use storage snapshots |
| Comparing filenames only to detect MODIFY | Content under the same name can change | Define an appropriate `FileState` |
| Comparing sizes only to assume a file is unchanged | Different contents can share the same size | Add hash/version when needed |
| Treating `Files.list` as empty on I/O errors | Can wrongly delete all index entries | Report failure, do not commit failed snapshot |
| Forgetting try-with-resources for `Files.list` / `Files.walk` | Leaks file/directory resources | Close streams per lifecycle |
| Forgetting `key.reset()` | Key is not ready to be signalled again | Reset after batch processing |
| Ignoring `reset() == false` | Registration is already invalid | Remove key, inspect directory, re-register |
| Scanning the entire tree on the event-taking thread | Backs up queue and triggers more overflow | Use a bounded/backpressured worker |
| Thinking `WatchService` registers descendants automatically | Files in new subtrees can be missed | Reconcile directory watcher list too |
| Assuming no `OVERFLOW` means nothing was missed | Providers may fail to detect changes | Periodic reconciliation and source of truth |
| Overwriting index with a stale scan in a race | Loses newer state | Serialize/generation + controlled commit |
| Using symlinks from events without checks | Can access outside root or swapped files | Clear OS/path/TOCTOU policies |
| Treating `WatchService` as a durable transaction log | No replay/history guarantee | Snapshots/journals/versioning when needed |

## 14. Exercises with Answers

**Exercise 1.** What does `OVERFLOW` report?

**Answer:** It indicates that events **may have been lost or discarded**. It does not provide a list of lost filenames or the sequence of missed changes.

**Exercise 2.** Must you call `directory.register(watcher, OVERFLOW)` to receive overflow?

**Answer:** No. `OVERFLOW` can be returned regardless of which `ENTRY_*` kinds were registered.

**Exercise 3.** For `OVERFLOW`, is `event.context()` guaranteed to be a `Path`?

**Answer:** No. The API contract gives `WatchEvent.Kind<Object>` and an implementation-specific context, which may be `null`.

**Exercise 4.** Why must you rescan actual state after `OVERFLOW`?

**Answer:** Because lost events cannot be reconstructed solely from remaining events. You must query the filesystem to see which files currently exist and retrieve the metadata/contents matching your index.

**Exercise 5.** Does `key.reset()` recover lost `ENTRY_CREATE` events?

**Answer:** No. It resets the key's ready/signalled state while valid; it does not regenerate event history.

**Exercise 6.** Snapshot A has `a.txt` with content `"hello"`, and Snapshot B also has `a.txt` with content `"world"`. If you compare only filenames, what is detected?

**Answer:** No content change is detected. To detect modifications, `FileState` must reflect appropriate content/metadata/versioning.

**Exercise 7.** Scanning a directory fails with `AccessDeniedException`. Should you update the index to empty?

**Answer:** No. "Unable to read state" is completely different from "empty directory." Keep dirty state, log the error, and retry/escalate per policy.

**Exercise 8.** You registered `root` but have not yet registered a newly created subdirectory under `root`. If that subdirectory's creation event is lost due to overflow, what must be done?

**Answer:** Rescan the tree per policy and reconcile **directories needing WatchKey registrations** as well, not just filenames, then register any missing directories.

**Exercise 9.** Why doesn't the JDK guarantee `OVERFLOW` occurs after exactly 512 events in every test?

**Answer:** Batching, coalescing, implementations, system properties, and providers vary; the Javadoc does not promise a universal queue limit across all file systems and versions. Do not write unit tests depending on a specific count.

**Exercise 10.** After one scan completes, can you always claim the index is 100% in sync while another process writes continuously?

**Answer:** No. `Files.list`/`walk` scans are not atomic global snapshots, so concurrency policies, generations/retries, or backends with snapshots/versions are required when needed.

**Exercise 11.** Why shouldn't a large scan run synchronously on the dedicated event-processing thread?

**Answer:** Delaying key retrieval/reset lets the queue accumulate events and increases the risk of further overflows; offload scanning to a bounded worker with backpressure.

**Exercise 12.** If `key.reset()` returns false after handling overflow, is scanning alone enough to reactivate the registration?

**Answer:** No. The key is already invalid; verify the directory and register a new key if watching should continue.

**Exercise 13.** Why does the demo program use `SimulatedOverflow` instead of trying to force the filesystem to emit overflow?

**Answer:** This is a deterministic unit/integration test of **event-branch handling**. Real provider overflow depends on load, queues, and OS; using a test double verifies the rescan algorithm without claiming to have tested kernel characteristics.

**Exercise 14.** A file is deleted and recreated with the same name and identical content between two scans. Will an index storing only `Map<name, content>` detect that the identity changed?

**Answer:** No. To distinguish objects/history, you need versions/fileKeys or appropriate storage mechanisms; `WatchService` also does not automatically supply complete history on event loss.

## 15. Code Review Checklist

- [ ] Know `OVERFLOW` signals that event loss **may** have occurred, not a file path.
- [ ] Do not require explicit registration of `OVERFLOW`; always check kind before using context.
- [ ] On overflow, mark the directory/subtree `dirty` and schedule full reconciliation.
- [ ] Do not use `event.count()` to predict unseen paths.
- [ ] Continue handling the `pollEvents()` and `reset()` lifecycle; check for invalid keys.
- [ ] Do not treat reset as recovering lost events.
- [ ] Define `FileState` suitable for business needs: name, metadata, content/hash, or version.
- [ ] Do not commit failed or partially completed scan snapshots.
- [ ] Close `Files.list`/`walk` streams with try-with-resources.
- [ ] Offload heavy full rescans to a bounded worker; coalesce multiple dirty notifications.
- [ ] Have policies for events arriving mid-scan and generations to prevent stale writes.
- [ ] For recursive watchers, scan/register missing subdirectories.
- [ ] Do not follow uncontrolled symlinks or treat path checks as a sandbox.
- [ ] Include periodic reconciliation when convergence is required, not relying solely on `OVERFLOW`.
- [ ] Do not claim a test double tested real provider overflow.
- [ ] Read current Javadocs and follow best practices: learn only currently applicable APIs/rules, without reusing legacy habits.

## 16. Official Documentation

- [Java SE 21 — WatchService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchService.html): queue limits, lost/discarded events, `OVERFLOW`, practical handling, and platform dependencies.
- [Java SE 21 — StandardWatchEventKinds](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `OVERFLOW` has `Kind<Object>`, context may be `null`, `count` may exceed 1.
- [Java SE 21 — WatchEvent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchEvent.html): `kind()`, `count()`, `context()`.
- [Java SE 21 — WatchKey](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchKey.html): `pollEvents()`, `reset()`, `cancel()`, `watchable()`, and key state machine.
- [Java SE 21 — Path.register](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): registering a directory with `WatchService` and `ENTRY_*` kinds.
- [Java SE 21 — Files.list](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): reading entry lists, stream lifetime, and I/O handling.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/): guide to `WatchService` and handling `OVERFLOW`.

**Conclusion:** When `OVERFLOW` appears, do not attempt to deduce filenames from events that are no longer there. Treat the watch index as **untrusted**, rescan actual state, diff added/removed/modified entries, manage dirty flags/races, and continue watching with a proper key lifecycle. Even without overflow, `WatchService` remains only a notification mechanism: applications requiring strict accuracy must design **reconciliation and an independent source of truth**.
