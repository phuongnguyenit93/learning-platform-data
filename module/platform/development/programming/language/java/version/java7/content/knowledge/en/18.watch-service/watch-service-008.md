# Coalescing Duplicate Events and Avoiding Reading Incomplete Files with WatchService

**Topic:** Java 7 — `WatchService`  
**Lesson:** Coalescing duplicate events and avoiding processing while a file is still being written  
**Scope:** Java 17+ using NIO.2 (`java.nio.file.WatchService`, `WatchKey`, `WatchEvent`, `StandardWatchEventKinds`, and `Files`). The `WatchService` API dates from Java 7 yet remains the current standard API. This lesson prioritizes Javadoc-guaranteed behavior, distinguishes filesystem/provider-dependent aspects, and avoids obsolete workarounds.

## 1. Real-World Problem: One File Save Can Emit Multiple Events

Suppose program A exports `orders.csv` and program B uses `WatchService` to monitor an `inbox` directory. If B processes data immediately upon first receiving `ENTRY_CREATE` or `ENTRY_MODIFY`, several issues can occur:

- A has just **created the filename** without writing a single byte yet.
- A has written part of the CSV/JSON/ZIP and continues writing for several seconds.
- The OS emits **multiple `ENTRY_MODIFY` events** while A writes, flushes, updates metadata, or an editor performs multiple operations.
- **Semantically duplicate** events are delivered repeatedly, or are **coalesced** by the provider/JDK into a `WatchEvent` with `count() > 1`.
- B processes the same file multiple times, reads incomplete data, creates duplicate records, or reports false errors.
- Events can be lost due to `OVERFLOW`, application downtime, or a filesystem that does not fully observe remote changes.

**Key point:** `WatchService` provides **signals about directory changes**, not a "writer closed the file" protocol, not an exact one-to-one event log, not a transaction, and not a guarantee that each file is processed only once.

A sound architecture typically has three separate layers:

1. **Capture:** receive events quickly, watch for `OVERFLOW`, and keep the watcher loop running.
2. **Coalesce/debounce:** group duplicate/closely spaced events by pathname, delaying processing until a **quiet window** or defined completion signal.
3. **Validate/process:** verify the file meets read/parse conditions, process with an **idempotent** policy, bounded retries, and reconciliation when events are lost.

If you **control the writer**, a better solution than guessing timing is a **publication protocol**: write to a temp name, close the data, and move/rename to the ready name, or create a `.ready` marker after closing. If you **do not control the writer**, debounce + stability observation + validation is a risk-reduction strategy, **not absolute proof the file is completely written**.

## 2. WatchService Mechanism and Two Levels of "Coalescing"

A directory is registered via `Path.register(watcher, ENTRY_CREATE, ENTRY_MODIFY, ENTRY_DELETE)`. The watcher delivers `WatchKey`s; each key holds one or more `WatchEvent<?>`. Basic flow:

```text
Producer                  WatchService                 Consumer
   |                            |                           |
   | create orders.csv          |                           |
   |--------------------------->| ENTRY_CREATE              |
   | write chunk #1             |                           |
   |--------------------------->| ENTRY_MODIFY              |
   | write chunk #2             |                           |
   |--------------------------->| ENTRY_MODIFY              |
   | close file                 |                           |
   |                            |                           |
   |                      WatchKey queued                   |
   |                            |------- pollEvents() ----->|
   |                            |             enqueue pathname, not parse now
   |                            |<--------- reset() --------|
   |                            |                           |
   |                            |       debounce + validate |
   |                            |                           |--> process
```

The diagram is only an **illustrative scenario**, not a promise of real event ordering/counts on every provider. Some filesystems only report events after a delay; some providers do not report every edit.

### 2.1. Level 1: `WatchEvent.count()` — Coalescing at the JDK/Provider Layer

A `WatchEvent<T>` contains:

- `kind()`: event kind, e.g., `ENTRY_MODIFY`.
- `context()`: for standard entry events, a `Path` **relative to the registered directory**.
- `count()`: number of times the event was observed in one representative event if coalesced.

Per Java SE 21, `ENTRY_MODIFY` has `count()` equal to **1 or greater**. Standard `ENTRY_CREATE` and `ENTRY_DELETE` events have `count()` equal to **1**. `OVERFLOW` may have count greater than 1 and its context is not guaranteed to be a `Path`.

For instance, an `ENTRY_MODIFY` with `count() == 5` does **not** mean the file wrote exactly five chunks, changed five lines, or was closed. It is the count of a **kind of event** recorded by the system's coalescing mechanism, not bytes or business write operations.

### 2.2. Level 2: Application-Level Coalescing by Path

Even when `count() == 1`, an application can still receive many separate `WatchEvent`s for the **same `Path`**:

```text
ENTRY_CREATE  report.json
ENTRY_MODIFY  report.json
ENTRY_MODIFY  report.json
ENTRY_MODIFY  report.json
```

Usually you should keep **one pending job for `report.json`**, updating the timestamp of the latest event. That is **application-level coalescing**. It is not something `WatchService` handles completely on its own.

**Keep two separate metrics:** raw events / `count` to observe system load, and **the number of pathnames needing processing** to schedule business work. Multiplying job count by `event.count()` turns one continuously edited file into unnecessary repeated reads.

### 2.3. WatchKey Is Not a File Path

A `WatchKey` represents **the registered object** (usually a directory), not a specific file. With multiple directories, map `WatchKey -> Path registeredDir`. When an event arrives:

```java
WatchEvent.Kind<?> kind = event.kind();

if (kind == StandardWatchEventKinds.OVERFLOW) {
    // Lost events; directory state reconciliation required.
} else if (event.context() instanceof Path relative) {
    Path file = watchedDir.resolve(relative).normalize();
    // Store pathname in queue per policy.
}
```

This is a **snippet**; `event` and `watchedDir` come from the watcher loop. Always **check OVERFLOW before** casting context to `Path`, as overflow context may be null or implementation-specific.

Here `resolve` recovers the pathname based on the registered directory; `normalize` only handles syntax and is **not a complete security check** in the presence of symlinks/TOCTOU.

## 3. Runnable Example: Coalescing WatchEvents and Counting Events Properly

This example uses in-memory simulated `WatchEvent`s to test deterministic logic, independent of how many real events Windows/Linux/macOS emits.

Create file `WatchEventCoalescingDemo.java`:

```java
import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import static java.nio.file.StandardWatchEventKinds.*;

public class WatchEventCoalescingDemo {
    record Sample<T>(
            WatchEvent.Kind<T> kind,
            int count,
            T context) implements WatchEvent<T> {
    }

    public static void main(String[] args) {
        List<WatchEvent<?>> events = List.of(
                new Sample<>(ENTRY_CREATE, 1,
                        Path.of("a.txt")),
                new Sample<>(ENTRY_MODIFY, 3,
                        Path.of("a.txt")),
                new Sample<>(ENTRY_MODIFY, 2,
                        Path.of("b.txt")),
                new Sample<>(ENTRY_DELETE, 1,
                        Path.of("b.txt")),
                new Sample<>(OVERFLOW, 1, null));

        Set<String> pending = new TreeSet<>();
        int modifyObservations = 0;
        boolean overflow = false;
        boolean contextsRelative = true;

        for (WatchEvent<?> event : events) {
            if (event.kind() == OVERFLOW) {
                overflow = true;
                continue;
            }

            if (!(event.context() instanceof Path relative)) {
                continue;
            }

            contextsRelative &= !relative.isAbsolute();

            if (event.kind() == ENTRY_DELETE) {
                pending.remove(relative.toString());
            } else {
                pending.add(relative.toString());
            }

            if (event.kind() == ENTRY_MODIFY) {
                modifyObservations += event.count();
            }
        }

        System.out.println(
                "modify-observations=" + modifyObservations);
        System.out.println("pending=" + pending);
        System.out.println("overflow=" + overflow);
        System.out.println(
                "contexts-relative=" + contextsRelative);
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all WatchEventCoalescingDemo.java
java WatchEventCoalescingDemo
```

**Exact stdout:**

```text
modify-observations=5
pending=[a.txt]
overflow=true
contexts-relative=true
```

**Explanation:**

1. `a.txt` has a create event and a coalesced modify event `count=3`, yet remains **one candidate** needing processing.
2. `b.txt` has a modify event `count=2` followed by delete, so candidate `b.txt` is cancelled.
3. `modifyObservations` is `3+2=5`, **not five files to process**.
4. `OVERFLOW` is handled separately; after overflow, the `pending` list cannot be trusted as complete; in practice you must **reconcile the directory**, not just keep `a.txt`.
5. `TreeSet` yields deterministic print order without losing extra info. In production, the key should be `Path` with per-candidate state/time/version rather than just a filename.

Simulated events test **policy**. They do not claim the real filesystem will emit the exact ordering or counts shown in the example.

## 4. Why Not Process Directly Inside the `pollEvents` Loop?

An anti-pattern:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == ENTRY_MODIFY) {
        Path file = directory.resolve(
                (Path) event.context());
        parseAndImport(file); // May read an incomplete file.
    }
}
key.reset();
```

This snippet illustrates an approach that **should not be applied mechanically**, where `parseAndImport` is custom business logic. Risks:

- The writer may still hold a handle and append data.
- One file gets parsed repeatedly across multiple events.
- A slow parser stalls the watcher thread too long, causing new events to accumulate and trigger `OVERFLOW`.
- File processing duration has no direct relationship to event signalling.
- If the key is not reset promptly, the watcher loses its ability to deliver new events as expected by the app.

**Two-stream separated design:**

```text
WatchService polling loop (fast)
  └── receive batch from WatchKey
      ├── OVERFLOW -> schedule full-directory reconciliation
      ├── ENTRY_DELETE -> cancel pending / record delete state
      └── ENTRY_CREATE / MODIFY -> update pending[path].lastSeen
      └── reset WatchKey

Scheduler / worker (bounded)
  └── check quiet period / readiness contract
      ├── not ready     -> bounded retry
      ├── file missing  -> cancel / record appropriate state
      ├── read/parse err -> classify error and retry / dead-letter
      └── ready         -> idempotent processing, write checkpoint
```

This keeps the watcher loop short and allows bounding **concurrency**, backlog, and retries as needed. In real systems, use a bounded queue or cap pending pathnames so a burst does not consume unbounded RAM.

## 5. Debounce vs. Throttle

**Debounce by file:** process a candidate only when no new events arrive for that path for at least an interval, e.g., 300 ms. Every new event updates `lastSeen` and **pushes the processing time forward**.

**Throttle:** avoids processing more than once per interval, yet may process **immediately at the start of a burst**. It reduces frequency, yet can still read a file when the writer has only just begun.

Example:

```text
t(ms):   0     50     110           250         500
         |------|------|-------------|-----------|
event:   C      M      M
throttle process? X
debounce (quiet=100 ms)                         ^ earliest after t=210
```

The diagram shows **leading-edge throttle** can read mid-write. Debounce waits for a quiet period, yet still does not guarantee file completion: the writer might pause longer than the quiet window and resume afterward.

**How to set the quiet interval?**

- Based on writer size and behavior (editor, upload, network share, scanner).
- Based on acceptable pipeline latency.
- Based on actual burst event patterns, without equating `count` to file length.
- Based on a fallback strategy when timeout expires and the file is still invalid.
- Do not hardcode 200/500 ms as a "Java standard"; Java defines no fixed safe wait time for all files.

### 5.1. Runnable Example: Debouncing with a Simulated Clock

Create `DebounceByPathDemo.java`:

```java
import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import static java.nio.file.StandardWatchEventKinds.*;

public class DebounceByPathDemo {
    static final class Debouncer {
        private final Map<Path, Long> lastSeen =
                new HashMap<>();

        void observe(
                Path path, WatchEvent.Kind<Path> kind,
                long atMillis) {
            if (kind == ENTRY_DELETE) {
                lastSeen.remove(path);
            } else if (kind == ENTRY_CREATE
                    || kind == ENTRY_MODIFY) {
                lastSeen.put(path, atMillis);
            }
        }

        List<String> due(
                long nowMillis, long quietMillis) {
            List<String> result = new ArrayList<>();
            Iterator<Map.Entry<Path, Long>> iterator =
                    lastSeen.entrySet().iterator();

            while (iterator.hasNext()) {
                Map.Entry<Path, Long> entry =
                        iterator.next();
                if (nowMillis - entry.getValue()
                        >= quietMillis) {
                    result.add(
                        entry.getKey().toString());
                    iterator.remove();
                }
            }
            result.sort(String::compareTo);
            return result;
        }
    }

    public static void main(String[] args) {
        Debouncer buffer = new Debouncer();
        Path a = Path.of("a.txt");
        Path b = Path.of("b.txt");
        Path c = Path.of("c.txt");

        buffer.observe(a, ENTRY_CREATE, 0);
        buffer.observe(b, ENTRY_CREATE, 20);
        buffer.observe(a, ENTRY_MODIFY, 80);

        System.out.println(
                "at-150=" + buffer.due(150, 100));

        buffer.observe(a, ENTRY_MODIFY, 160);
        System.out.println(
                "at-200=" + buffer.due(200, 100));
        System.out.println(
                "at-300=" + buffer.due(300, 100));

        buffer.observe(c, ENTRY_CREATE, 310);
        buffer.observe(c, ENTRY_DELETE, 320);
        System.out.println(
                "after-delete=" + buffer.due(500, 100));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DebounceByPathDemo.java
java DebounceByPathDemo
```

```text
at-150=[b.txt]
at-200=[]
at-300=[a.txt]
after-delete=[]
```

**Reading the output:** `b.txt` has been quiet for 130 ms at `t=150`, so it is due. `a.txt` was modified at `t=80`, only 70 ms prior. After its event at `t=160`, it is quiet enough by `t=300`. A delete event for `c.txt` cancels that file's candidate.

This is a **deterministic simulation**, using neither `Thread.sleep` nor wall-clock time. For a production scheduler, measure durations using a **monotonic clock** (such as `System.nanoTime()`), not wall-clock `Instant.now()` when comparing quiet windows in case the system clock adjusts.

**Intentional limitation:** the demo class only schedules by path and removes the candidate when `due`; it does not yet check file stability or guard against old jobs running alongside new events. Those two layers are added in the following sections.

## 6. Preventing Old Jobs from Running After New Events: Generation/Version Tickets

If you use `ScheduledExecutorService.schedule` to schedule a task after 500 ms, each new event can schedule a new task. You can call `future.cancel(false)` on the old task, yet **cancel does not guarantee an already-started task stops**.

Attach a **generation/version** to each pathname:

1. New event → increment generation.
2. Scheduled job captures the generation at creation time.
3. Before starting processing/commit, the job compares the current generation against its own.
4. If a newer event has arrived, the old job aborts.
5. On a delete event, invalidate the pending ticket and cancel scheduling accordingly.

### 6.1. Runnable Example: Stale Job Ticket Is Rejected

Create `WatchGenerationTicketDemo.java`:

```java
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

public class WatchGenerationTicketDemo {
    static final class Tickets {
        private final Map<Path, Long> current =
                new HashMap<>();

        long newEvent(Path path) {
            long next = current.getOrDefault(
                    path, 0L) + 1L;
            current.put(path, next);
            return next;
        }

        boolean stillCurrent(
                Path path, long expected) {
            return current.getOrDefault(path, 0L)
                    == expected;
        }

        void delete(Path path) {
            current.remove(path);
        }
    }

    public static void main(String[] args) {
        Tickets tickets = new Tickets();
        Path file = Path.of("orders.csv");

        long old = tickets.newEvent(file);
        long newer = tickets.newEvent(file);

        System.out.println(
                "old-valid="
                + tickets.stillCurrent(file, old));
        System.out.println(
                "new-valid="
                + tickets.stillCurrent(file, newer));
        tickets.delete(file);
        System.out.println(
                "after-delete="
                + tickets.stillCurrent(file, newer));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all WatchGenerationTicketDemo.java
java WatchGenerationTicketDemo
```

```text
old-valid=false
new-valid=true
after-delete=false
```

**Important limitation:** this is a single-threaded conceptual example. When integrating with multiple worker threads, synchronize/atomize state reads and writes (e.g., `ConcurrentHashMap` with `compute` and a thread-safe state object), ensuring no race between **checking generation** and **committing business results**.

A worker could check a valid ticket, then a new event arrives, and the worker still commits. For stronger guarantees, use **versioned transactions/CAS or an idempotent sink** at the business layer; an in-memory generation variable alone does not provide an exactly-once guarantee.

### 6.2. What Should the Coalescing Key Be?

In a watcher monitoring multiple directories, `context()` is usually only a relative name. Two different directories both containing `report.csv` must **not** be coalesced into one job keyed solely by `context.toString()`.

Use `registeredDirectory.resolve(context).normalize()` as the key for known pathnames, or an application-defined **logical resource ID**. On case-insensitive filesystems or symlink aliases, two different `Path`s can refer to the same file; coalescing by lexical `Path` does not automatically deduplicate all aliases. Conversely, relying on `toRealPath` on a newly non-existent file can throw `IOException`. Define an identity strategy matching your data model.

## 7. "The File Has Gone Quiet" Does Not Mean "Writing Is Finished"

A common check:

1. Wait for no `ENTRY_MODIFY` for an interval.
2. Read `Files.size(path)` and `Files.getLastModifiedTime(path)`.
3. Wait another interval.
4. Re-read; if size and mtime haven't changed, treat as "ready."

This is a **heuristic**, not a Java completion contract. It can be wrong because:

- The writer pauses for 2 seconds and then resumes.
- The file is replaced by a new file **with the exact same size and timestamp**.
- Filesystem timestamp resolution is coarse.
- Bytes may be overwritten in place without changing size.
- Metadata may be cached or reported late by a remote provider.
- A producer may keep the handle open after data appears stable.
- A large file can change content while the consumer is parsing, even after two matching samples.

**Safe conclusion:** size/mtime stability only **reduces the chance of reading mid-write**; it does not prove completion. For critical data ingestion, use a producer **protocol** (Sections 9/10), checksums/format validation, and revision-change detection.

### 7.1. `BasicFileAttributes` and `NOFOLLOW_LINKS`

Instead of calling `size` and `getLastModifiedTime` in two separate calls, request `BasicFileAttributes`:

```java
BasicFileAttributes attrs = Files.readAttributes(
        candidate,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

if (!attrs.isRegularFile()) {
    // Do not process directory or symlink entries
}
long bytes = attrs.size();
FileTime updated = attrs.lastModifiedTime();
Object identity = attrs.fileKey(); // May be null.
```

This is a snippet requiring imports for `Files`, `BasicFileAttributes`, `LinkOption`, `FileTime`, `Path`, and `IOException` handling.

**Why `NOFOLLOW_LINKS`?** If an application accepts uncontrolled symlinks, an event pathname could point outside root. Reading attributes without following links is one verification layer; it **does not** protect every parent path component or prevent TOCTOU. For untrusted roots, full filesystem security policies are needed.

`fileKey()` can help distinguish some file replacements on supporting filesystems, yet **may be null**, and is not a portable UUID or permanent field. Do not treat `(size, mtime, fileKey)` as a guaranteed unique fingerprint for every file revision.

### 7.2. Runnable Example: Metadata Stability Across Two Observations

Create `MetadataStabilityDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.util.HashMap;
import java.util.Map;

public class MetadataStabilityDemo {
    record Fingerprint(
            long size, FileTime modified, Object key) {
    }

    static final class State {
        Fingerprint seen;
        long unchangedSince;

        State(Fingerprint seen, long since) {
            this.seen = seen;
            this.unchangedSince = since;
        }
    }

    static final class Probe {
        private final Map<Path, State> states =
                new HashMap<>();

        boolean seemsStable(
                Path file, long nowMillis,
                long requiredQuietMillis) throws IOException {
            BasicFileAttributes attrs =
                    Files.readAttributes(
                        file, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);

            if (!attrs.isRegularFile()) {
                states.remove(file);
                return false;
            }

            Fingerprint actual = new Fingerprint(
                    attrs.size(),
                    attrs.lastModifiedTime(),
                    attrs.fileKey());
            State previous = states.get(file);

            if (previous == null
                    || !previous.seen.equals(actual)) {
                states.put(
                    file, new State(actual, nowMillis));
                return false;
            }

            return nowMillis - previous.unchangedSince
                    >= requiredQuietMillis;
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("stable-");
        Path file = dir.resolve("data.txt");

        try {
            Probe probe = new Probe();

            Files.writeString(
                    file, "A", StandardCharsets.UTF_8);
            System.out.println(
                    "first=" + probe.seemsStable(file, 0, 200));

            Files.writeString(
                    file, "ABCDEF", StandardCharsets.UTF_8);
            System.out.println(
                    "changed="
                    + probe.seemsStable(file, 100, 200));

            System.out.println(
                    "after-quiet="
                    + probe.seemsStable(file, 350, 200));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all MetadataStabilityDemo.java
java MetadataStabilityDemo
```

```text
first=false
changed=false
after-quiet=true
```

The second write changed **size from 1 byte to 6 bytes**, so the probe detects a change even when timestamps have coarse resolution. `nowMillis` is a simulated clock passed by the test without `sleep`. In production, quiet-window timestamps should come from a monotonic clock and be managed thread-safely.

**Very important:** `after-quiet=true` only means **the three observed components stayed identical long enough in the test**. It **is not confirmation that the writer closed the file**, nor does it guarantee the parser gets a consistent snapshot. Do not build critical transaction systems solely on this result.

## 8. Format and Completion Validation Under a Producer Contract

When ingesting `CSV`, `JSON`, `ZIP`, protobuf, or custom enterprise files, include a **validate** step independent of whether the file appears quiet:

- Parse the full content and reject truncated/corrupt files.
- Check schema/version/required fields.
- If the producer defines an **EOF marker**, checksum, or expected length, verify those values.
- If the producer supplies a manifest containing size/hash and publishes it after closing the data, use the manifest as a stronger readiness signal than mtime.
- If files can be large, read via streams, bound byte counts, and use streaming parsers; never call unbounded `Files.readAllBytes` on untrusted data.
- For sensitive data, check authentication/authorization, contents, and paths before admitting into the system.

**Note:** a passing parse does not prove the file won't be appended to later. For data following a strict protocol, the writer must commit to not modifying the file after signalling completion.

### 8.1. Runnable Example: Agreed EOF Marker Between Producer and Consumer

This example uses a pedagogical format: a valid file must end with a line `END` terminated by a newline. This **is not a universal CSV/Java rule**, but a **custom protocol** between producer and consumer.

Create `FramedPayloadDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FramedPayloadDemo {
    static boolean validPayload(Path file)
            throws IOException {
        String text = Files.readString(
                file, StandardCharsets.UTF_8);

        String[] lines = text.split("\n", -1);
        return lines.length == 4
                && lines[0].equals("id,qty")
                && lines[1].matches("[0-9]+,[0-9]+")
                && lines[2].equals("END")
                && lines[3].isEmpty();
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("frame-");
        Path file = dir.resolve("orders.csv");

        try {
            Files.writeString(
                    file,
                    "id,qty\n7,2\n",
                    StandardCharsets.UTF_8);
            System.out.println(
                    "partial-valid=" + validPayload(file));

            Files.writeString(
                    file,
                    "id,qty\n7,2\nEND\n",
                    StandardCharsets.UTF_8);
            System.out.println(
                    "complete-valid=" + validPayload(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FramedPayloadDemo.java
java FramedPayloadDemo
```

```text
partial-valid=false
complete-valid=true
```

If the consumer does not know whether the producer commits to appending `END` **only after all data is finished**, this marker could also be copied into an incomplete file and written to further. **The value of a marker lies in the producer contract, not magic in the characters.**

In systems with real schemas, use proper parsers rather than single-line regexes. Guard against zip bombs, quota-exceeding payloads, path traversal from archive entry names, and untrusted contents.

## 9. Preferred Solution When Controlling the Producer: Write Temp Then Publish

If you control both the writer and processor, cleanly separate two phases:

1. The producer **writes data** to a temporary pathname the consumer does not watch for ingestion, e.g., `.orders-uuid.part`.
2. The producer closes the writer/stream and finishes any required checksum/validation or metadata.
3. The producer **publishes** the result under the official pathname `orders-uuid.csv`.
4. The consumer watches/ingests **only official names**, ignoring `.part`.

One way to publish is moving/renaming on the same filesystem:

```java
Files.move(
        staging,
        published,
        StandardCopyOption.ATOMIC_MOVE);
```

This is a **snippet**, not a guarantee across every filesystem. `ATOMIC_MOVE` requests moving via the provider's atomic mechanism; if unsupported, `AtomicMoveNotSupportedException` is thrown.

**Do not confuse atomic move with:**

- **Atomic copy:** `Files.copy` is not atomic.
- **Atomicity of an entire multi-file transaction:** one atomic rename does not mean interdependent producers have all finished.
- **Power-loss durability:** requires flushing/fsync/metadata durability per OS and app requirements; `close()` alone does not guarantee data is synced to disk.
- **Portable atomic overwrite:** when the target already exists and `ATOMIC_MOVE` is used, replacement semantics are **implementation-specific**. Do not casually add `REPLACE_EXISTING` and claim every provider performs atomic replacement.
- **Exactly-once:** the watcher may still emit multiple events after publish; the consumer still needs idempotency.

### 9.1. Runnable Example: Using a Fresh Publish Name to Avoid Overwrite

Create `AtomicPublicationDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class AtomicPublicationDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("publish-");
        Path stage = Files.createTempFile(
                dir, ".orders-", ".part");
        Path published = dir.resolve("orders-001.csv");

        try {
            Files.writeString(
                    stage,
                    "id,qty\n7,2\n",
                    StandardCharsets.UTF_8);

            try {
                Files.move(
                        stage, published,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException ex) {
                System.out.println("atomic=UNAVAILABLE");
                return;
            }

            System.out.println("atomic=SUPPORTED");
            System.out.println(
                    "published-content="
                    + Files.readString(
                        published, StandardCharsets.UTF_8)
                        .contains("7,2"));
        } finally {
            Files.deleteIfExists(stage);
            Files.deleteIfExists(published);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AtomicPublicationDemo.java
java AtomicPublicationDemo
```

**Stdout when the provider supports atomic move in the same directory:**

```text
atomic=SUPPORTED
published-content=true
```

**Stdout when atomic move is unsupported:**

```text
atomic=UNAVAILABLE
```

In this example, `published` is **a fresh pathname in an isolated temporary directory**, not overwriting an existing user file. If the target may already exist in production, decide an explicit conflict/versioning policy; do not assume providers always reject or always allow overwriting in atomic move mode.

When atomic move is unsupported, the example **does not silently downgrade** to a non-atomic move. In systems where atomic publication is mandatory, that is a FAIL/capability error. If a product allows fallback, it must define marker/manifest, verification, and handling for consumers seeing files mid-publish.

**WatchService still needs to filter `.part`:** the watcher will normally receive events for staging files too because they reside in the registered directory. The consumer only enqueues official name patterns (`orders-*.csv`) and ignores temporary suffixes; filename filtering must follow application policy, without assuming every rename produces exactly one `ENTRY_CREATE` across all providers.

## 10. Alternative Protocol: `.ready` Marker

On filesystems or pipelines that cannot guarantee a suitable atomic rename, producer and consumer can agree:

1. The producer writes the data file to a pathname it owns.
2. The producer closes the file, verifies data, and **never modifies the file again**.
3. **Lastly**, the producer creates a marker file `orders.csv.ready` or a manifest with checksum/length.
4. The consumer treats the marker as the trigger to open the **associated data file**.
5. After ingestion, the consumer can rename/archive the marker or record processed state.

**Important:** a marker is only trustworthy when the **producer obeys the contract**. Another actor could forge a marker, the producer could crash before/after creating the marker, the consumer could miss the marker event, and creating a marker does not itself make the data file durable across power loss.

### 10.1. Runnable Example: Marker Appears Only After Writing Completes

Create `ReadyMarkerProtocolDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadyMarkerProtocolDemo {
    static boolean ready(
            Path data, Path marker) {
        return Files.isRegularFile(data)
                && Files.isRegularFile(marker);
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("ready-");
        Path data = dir.resolve("orders.csv");
        Path marker = dir.resolve("orders.csv.ready");

        try {
            System.out.println(
                    "before=" + ready(data, marker));

            Files.writeString(
                    data,
                    "id,qty\n7,2\n",
                    StandardCharsets.UTF_8);

            Files.createFile(marker);
            System.out.println(
                    "after=" + ready(data, marker));
            System.out.println(
                    "payload-correct="
                    + Files.readString(
                        data, StandardCharsets.UTF_8)
                        .contains("7,2"));
        } finally {
            Files.deleteIfExists(marker);
            Files.deleteIfExists(data);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ReadyMarkerProtocolDemo.java
java ReadyMarkerProtocolDemo
```

```text
before=false
after=true
payload-correct=true
```

`Files.writeString` returns after writing and internal stream closing complete; here the producer creates the marker **after** the write step. `ready` in the demo only checks existence of the two files: production should include ID/schema/checksum/expected length in a manifest, marker protection policies, and version checks.

**Do not use a fixed-name marker without a version/job ID** in multi-writer systems: an old marker can be confused with a new file version. Use names carrying an opaque job ID and atomic state transitions per application design.

## 11. When Controlling Only the Consumer: Layered Readiness Checks

When an editor or third-party application writes files uncontrollably, a best-effort flow can be used:

```text
Watch event
  -> coalesce(Path)
  -> debounce(quiet window)
  -> check entry/file type and permissions per policy
  -> capture fingerprint (size, mtime, fileKey if available)
  -> after a short interval, capture fingerprint a 2nd time
  -> if different: reschedule
  -> if identical: open/read/parse, validate schema/checksum
  -> re-confirm fingerprint/version if needed
  -> write idempotent result or bounded retry
```

**Limits of each layer:**

| Layer | What It Helps With | What It Cannot Prove |
| --- | --- | --- |
| Watch event | A change was observed | Does not prove file is closed |
| Debounce | Waits for a burst to quiet down | Does not detect long pauses between writes |
| 2× size/mtime | Detects some ongoing direct edits | Does not detect same-size/same-mtime rewrites |
| `fileKey` | Detects some file replacements | May be null / provider-dependent |
| Parser/schema | Detects incomplete/malformed formats | Does not stop producer from modifying further |
| Checksum published by producer on completion | Verifies bytes against manifest | Does not protect against forged/stale manifests |
| Producer publish protocol | Business-meaningful completion signal | Does not eliminate all OS crashes, races, or consumer bugs |

If a candidate is not yet valid, do not report "ingested" or assume `WatchService` will automatically send another event; writing may have stalled with no further events coming. You need **bounded retries with backoff** or periodic reconciliation.

### 11.1. Classifying File Read Errors

- `NoSuchFileException`: file was deleted/moved or path is not yet present at I/O time; usually cancel/reconcile rather than retrying blindly forever.
- `AccessDeniedException`: may be OS permissions/policy; do not assume the file is still being written.
- `FileSystemException`: OS/provider-specific; could be locks, sharing violations, mount errors.
- Parser reports incomplete file: may retry within bounds if the contract permits late-arriving content.
- Parser reports permanently invalid data: dead-letter/quarantine or surface a clear error instead of retrying endlessly.
- Other `IOException`: classify, record cause/metrics, and retry in a controlled way if transient.

**Do not use `Files.isReadable`/`Files.isWritable` alone as a "writer closed" check.** These checks do not tell you whether another process still holds the file open; they only check permissions at call time.

**Do not use `FileLock` as a universal "is file finished writing?" check.** Locks can be advisory, writers might not use locks, and locking behavior varies across OSes/providers. Only use locking when **both sides obey a shared protocol** and it is tested on the target filesystem.

## 12. Deduplicating Even After a File Is "Ready": Idempotent Processing

An already-complete file can still trigger additional events:

- Provider emits extra events for metadata.
- One write/rename can be reflected as create + modify.
- Application restarts, runs startup scan, and also receives events for the same path.
- Worker retries after network or database timeouts.
- Writer publishes a new file with the same name after the old one was processed.

Simply keeping a `Set<Path> processed` is insufficient: a pathname like `orders.csv` can be **reused for a different revision**. Define a business **idempotency key**, such as:

- Unique upload ID assigned by the producer.
- Tenant ID + document ID + revision/version.
- Content digest (e.g., SHA-256) when the data model allows "identical content = already processed."
- Path + source identifier + verified revision metadata.
- Message ID embedded inside the file/manifest.

If using checksums, remember a digest verifies only the bytes read **at that moment**; it does not lock the file, authenticate the sender, or guarantee against write races. For very large files, stream bytes to compute the digest and enforce resource limits.

### 12.1. Runnable Example: Tracking Revisions with SHA-256

Create `ContentIdempotenceDemo.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;

public class ContentIdempotenceDemo {
    static String sha256(Path file)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest hash =
                MessageDigest.getInstance("SHA-256");

        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[4096];
            int n;
            while ((n = in.read(buffer)) != -1) {
                hash.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(hash.digest());
    }

    static boolean changed(
            Map<Path, String> processed,
            Path file)
            throws IOException, NoSuchAlgorithmException {
        String digest = sha256(file);
        String previous = processed.put(file, digest);
        return !digest.equals(previous);
    }

    public static void main(String[] args)
            throws IOException, NoSuchAlgorithmException {
        Path dir = Files.createTempDirectory("digest-");
        Path file = dir.resolve("record.txt");

        try {
            Map<Path, String> processed = new HashMap<>();

            Files.writeString(
                    file, "V1", StandardCharsets.UTF_8);

            System.out.println(
                    "first=" + changed(processed, file));
            System.out.println(
                    "duplicate=" + changed(processed, file));

            Files.writeString(
                    file, "V2", StandardCharsets.UTF_8);
            System.out.println(
                    "new-revision="
                    + changed(processed, file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ContentIdempotenceDemo.java
java ContentIdempotenceDemo
```

```text
first=true
duplicate=false
new-revision=true
```

**Production design warning:** `changed` in this example records the digest **before** any "business commit." If downstream fails afterward, a retry would mistakenly treat it as a duplicate and drop data. In production, record the checkpoint/version **after the transaction succeeds**, or use a unique constraint and transaction/idempotency table in the sink.

A producer can modify a file while you hash it. For critical pipelines, use a publication protocol, snapshot/immutable input, or proper version-identity mechanisms; do not treat a checksum as a guarantee that the file won't change afterward.

## 13. OVERFLOW: You Cannot Simply Debounce Received Events

`StandardWatchEventKinds.OVERFLOW` signals that the watcher **may have lost events** due to queue/provider limits. The consumer cannot reconstruct the exact list of lost events from `count()`.

What must be done:

1. Mark the corresponding directory/key as **needing reconciliation**.
2. Quickly `pollEvents()` available events and `reset()` the key (if valid).
3. Schedule a scan of the **actual current state of the directory**, without trying to guess lost filenames.
4. Compare the processed snapshot/index with current state and enqueue new or changed candidates.
5. Handle file rename/delete/recreation relations per policy.
6. Plan a **startup scan** when the watcher first registers, because events while the app was off are not retained by `WatchService`.
7. Run periodic reconciliation if the environment risks missing remote events.

### 13.1. Runnable Example: Reconciling File Lists on Event Loss

Create `OverflowReconcileDemo.java`:

```java
import java.nio.file.Path;
import java.util.Set;
import java.util.TreeSet;

public class OverflowReconcileDemo {
    static Set<String> names(Set<Path> entries) {
        Set<String> result = new TreeSet<>();
        for (Path p : entries) {
            result.add(p.getFileName().toString());
        }
        return result;
    }

    public static void main(String[] args) {
        Set<Path> previous = Set.of(
                Path.of("a.txt"), Path.of("old.txt"));
        Set<Path> actual = Set.of(
                Path.of("a.txt"), Path.of("b.txt"));

        Set<String> added = names(actual);
        added.removeAll(names(previous));

        Set<String> deleted = names(previous);
        deleted.removeAll(names(actual));

        Set<String> unchanged = names(previous);
        unchanged.retainAll(names(actual));

        System.out.println("new=" + added);
        System.out.println("missing=" + deleted);
        System.out.println("same-name=" + unchanged);
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all OverflowReconcileDemo.java
java OverflowReconcileDemo
```

```text
new=[b.txt]
missing=[old.txt]
same-name=[a.txt]
```

This is an **example of comparing two sets**, not a real directory-scanning program. If `a.txt` changed contents while keeping the same name, name comparison **will not detect the version change**. Production reconciliation must track suitable identity/version/digest info (Section 12), read attributes with error handling, and not claim a directory scan is a consistent snapshot while writers are active.

### 13.2. OVERFLOW Is Not an Error You Can "Ignore"

If you drop `OVERFLOW` and just wait for new events, a missed file may **never be processed**. A high-reliability system must reconcile rather than treating `WatchService` as the sole data source.

**`OVERFLOW` does not need explicit registration** alongside the other kinds; it is a special event delivered by `WatchService` when needed. Its context may be null, so do not cast to `Path` before checking `kind`.

## 14. Practical WatchService Pattern: Bounded Polling and Resetting WatchKey

Standard operations:

```java
try (WatchService watcher =
        root.getFileSystem().newWatchService()) {

    WatchKey registration = root.register(
            watcher,
            ENTRY_CREATE,
            ENTRY_MODIFY,
            ENTRY_DELETE);

    while (!Thread.currentThread().isInterrupted()) {
        WatchKey key = watcher.poll(
                200, TimeUnit.MILLISECONDS);

        if (key == null) {
            // Can check jobs past their quiet window.
            continue;
        }

        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == OVERFLOW) {
                // Trigger reconciliation.
                continue;
            }
            if (event.context() instanceof Path relative) {
                Path changed = root.resolve(relative);
                // Enqueue coalesced candidate.
            }
        }

        if (!key.reset()) {
            // Directory watch is no longer valid.
            break;
        }
    }
}
```

This is a **snippet** requiring static imports for event kinds, `WatchService`, `WatchKey`, `WatchEvent`, `Path`, `TimeUnit`, and handling for `IOException`/`InterruptedException`. It does not provide a real scheduler, only illustrating the clean boundary between the event loop and work processing.

**`WatchKey.reset()` is critical:** after calling `pollEvents()` and processing the batch quickly, reset the key so `WatchService` can report subsequent changes per the API state machine. If `reset()` returns `false`, the key is no longer valid: the directory may have been deleted or registration cancelled. Do not keep waiting on that key as if still active; re-register/alert per service goal.

When multiple directories are registered, `key.watchable()` retrieves the watchable, or maintain a `Map<WatchKey,Path>`. Do not use a single `root` variable for all events when keys belong to different directories.

### 14.1. Runnable Example: Real WatchService Without Hardcoding Event Counts

Create `WatchServicePollingDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.concurrent.TimeUnit;
import static java.nio.file.StandardWatchEventKinds.*;

public class WatchServicePollingDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        Path dir = Files.createTempDirectory("watch-poll-");
        Path file = dir.resolve("data.txt");

        try {
            try (WatchService watcher =
                    FileSystems.getDefault()
                        .newWatchService()) {
                WatchKey registered = dir.register(
                        watcher,
                        ENTRY_CREATE,
                        ENTRY_MODIFY,
                        ENTRY_DELETE);

                Files.writeString(
                        file, "ready", StandardCharsets.UTF_8);

                WatchKey key = watcher.poll(
                        500, TimeUnit.MILLISECONDS);

                if (key != null) {
                    for (WatchEvent<?> event : key.pollEvents()) {
                        if (event.kind() == OVERFLOW) {
                            // Reconcile would be scheduled here.
                            continue;
                        }
                        if (event.context() instanceof Path relative) {
                            Path changed =
                                    dir.resolve(relative).normalize();
                            if (!changed.startsWith(dir)) {
                                throw new IOException("Invalid context");
                            }
                            // Enqueue changed path (not parse here).
                        }
                    }

                    if (!key.reset()) {
                        throw new IOException("Watch key invalid");
                    }
                }

                System.out.println(
                        "registered=" + registered.isValid());
                System.out.println("poll-completed=true");
            }
        } catch (UnsupportedOperationException ex) {
            System.out.println("watch=UNAVAILABLE");
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all WatchServicePollingDemo.java
java WatchServicePollingDemo
```

**Stdout when WatchService/default provider can register:**

```text
registered=true
poll-completed=true
```

**Stdout when the provider does not support WatchService:**

```text
watch=UNAVAILABLE
```

**Note:** the example **does not** print event counts because event counts and emission timing **are not guaranteed identical** across Windows/Linux/macOS or remote storage. A poll expiring with `key == null` **does not mean the file wasn't created**; it only means no key was ready during the poll. The example intentionally keeps output constant whether events arrive within the 500 ms window or not.

For a long-running watcher, apply cancellation/interrupt/close policies, design safe shutdown, and define deadlines. `WatchService.close()` frees resources; `take()` can block, whereas `poll(timeout)` gives the loop opportunities to run periodic tasks.

## 15. Ordering Steps Properly When Coordinating WatchService with a Scheduler

For a service using both a watcher thread and a worker executor:

1. **As soon as a key arrives**, read all of `key.pollEvents()`. Each event only updates state and enqueues lightweight work.
2. On `OVERFLOW`, set the reconcile flag for **the corresponding registered directory**. Do not skip it to read the next event.
3. On `ENTRY_DELETE`, remove pending candidates or emit a tombstone event. If an old task already started, use generation/transactions to avoid stale commits.
4. On `ENTRY_CREATE`/`MODIFY`, update `lastEventNanos` and `generation` for the corresponding candidate.
5. **Reset the key** quickly. If false, handle registration invalidation.
6. The scheduler checks the quiet window using monotonic time and runs readiness checks per policy.
7. Workers process the file only when a **publication protocol** or best-effort conditions are satisfied. If the file changes mid-processing, discard/retry by version.
8. The sink writes results within an appropriate transaction/idempotency mechanism.
9. Clean up processed state while retaining enough info to detect new revisions.
10. Periodically reconcile and monitor backlogs/metrics.

**Avoid overly broad locks:** holding a synchronized lock on the pending map while parsing large files or calling databases can stall the watcher thread for a long time. Separate brief state updates from long I/O and use appropriate concurrent structures.

**Ordering limits:** the event queue is not a total order across multiple files/directories. A rename may emit create/delete depending on the provider; applications must not deduce strict transaction ordering across two watch keys.

## 16. Retry Policy, Backoff, and Dead-Lettering

A well-designed scheduler should have explicit states:

| State | Meaning | Action |
| --- | --- | --- |
| `PENDING` | Event just received or too close to latest event | Wait quiet window |
| `PROBING` | Checking attributes/readiness | Compare next sample / validate |
| `RETRYABLE` | Not ready yet or bounded transient error | Retry with backoff and deadline |
| `PROCESSING` | Worker ingesting a specific version | Guard generation/version |
| `COMPLETED` | Downstream commit succeeded | Record idempotent checkpoint |
| `DELETED` | Entry disappeared per policy | Cancel / record tombstone |
| `FAILED`/`QUARANTINED` | Persistent error / invalid data | Record reason, dead-letter |
| `RECONCILE_REQUIRED` | WatchService overflow/restart/lost events | Scan filesystem and diff state |

**A bounded retry strategy**:

- An initial quiet window such as 200–1000 ms is **only a config value**, not a standard.
- Retry when probes differ or the parser reports incomplete data; increase backoff within bounds.
- Set max attempts or deadlines realistic for file sizes under your SLA.
- On any new event, **refresh generation and quiet timer**; never let an old retry commit the wrong version.
- Record metrics: queue size, pending age, duplicated events, parse retries, overflows, rescan duration, failed attempts, latency to ingest.
- When retries are exhausted, **transition to an explicit error state** for operators/producers to fix; never retry infinitely burning CPU/threads.

**Do not abuse `Thread.sleep` inside the watcher loop** waiting for a file to "finish": it blocks receiving keys and grows backlogs. Schedulers/workers can use delayed executors, while the watcher loop should return to polling quickly.

### 16.1. Errors That Must Be Distinguished

| Error | Likely Cause | Policy |
| --- | --- | --- |
| `NoSuchFileException` | Deleted/moved between event and read | Cancel candidate/reconcile, do not assume forever absent |
| `AccessDeniedException` | OS ACL/permissions | Report error / treat as transient only if environment permits |
| `FileSystemException` | Lock, mount, provider condition | Inspect cause/reason, bounded retry if appropriate |
| `ClosedWatchServiceException` | Watcher closed | Stop event loop / transition to shutdown |
| `InterruptedException` | Thread interrupted during poll/take | Complete shutdown and restore interrupt status at proper boundary |
| `OVERFLOW` | Events may have been lost | Trigger reconciliation |
| `WatchKey.reset() == false` | Registration no longer valid | Re-register if possible or report status |
| Parser/validation failure | File incomplete or genuinely corrupt | Use version/deadline then retry/quarantine |
| Duplicate downstream record | Same file/version processed >1× | Idempotent transaction / unique key |

## 17. Security: Newly Appeared Files Are Not Trusted by Default

An `ENTRY_CREATE` event reports an entry observed at a relative pathname inside a registered directory. It **does not authenticate the creator** and **does not prove contents are safe**.

Risks:

- **Symlinks:** the entry can point outside the ingest directory; `Files.isRegularFile(path)` follows symlinks by default.
- **TOCTOU:** the file can be swapped after `isRegularFile`/`size` and before opening.
- **Path traversal:** mis-resolving context or checking root with `String.startsWith` can escape the trusted zone.
- **Directory replaced with symlink:** checking `NOFOLLOW_LINKS` on the final entry does not prove ancestor directories are safe.
- **File size/quotas:** huge files or ZIP bombs can exhaust RAM/disk/CPU.
- **Malformed input:** CSV formula injection, JSON/ZIP parser bugs, untrusted binary payloads, invalid schemas.
- **Wrong tenant:** the source may belong to a different tenant despite a valid path; enforce domain authorization.
- **Same-name race:** a file is deleted and recreated with the same name while old pending state keeps a version; use identity/version protocols.

**Defense in depth:** restrict process permissions, accept files only under server-managed roots, reject symlinks if the domain does not need them, validate names/sizes/types/schemas, bound resources, use an idempotent sink, and audit selectively. For strict TOCTOU requirements, consider `SecureDirectoryStream` where supported by the provider and operate via directory handles rather than lexical paths alone.

## 18. Anti-Patterns That Easily Corrupt Production Data

| Anti-Pattern | Why It Is Wrong | Better Design |
| --- | --- | --- |
| `ENTRY_CREATE` → parse immediately | File may be newly created with no data yet | Publish protocol or debounce + validate |
| `ENTRY_MODIFY` → parse immediately | Writer may still be writing | Quiet window and readiness policy |
| `count()` equals number of ingestions | Count is observed/coalesced events, not jobs | One pending job per path/version |
| Leading-edge throttle to avoid partial reads | May execute at the start of a burst | Trailing-edge debounce or producer signal |
| Wait 500 ms and declare file closed | Writer may pause longer | Publication protocol, parser/checksum |
| Two equal sizes mean file is complete | Same-size rewrite or pause possible | Use extra metadata/validation knowing limits |
| `Files.isReadable` proves writer released lock | Access check reveals nothing about writer state | Producer contract or retry on I/O failure |
| `FileLock` as universal "is closed" check | Advisory / provider-dependent | Use only when both sides follow lock protocol |
| Parse files on the watcher thread | Event queue can overflow | Separate queue + workers |
| Forget `key.reset()` | Registration stops per contract | Poll events then reset |
| Ignore `OVERFLOW` | Files can be lost forever | Rescan/reconcile |
| Cast `event.context()` before checking kind | OVERFLOW context may be null | Check `OVERFLOW` first |
| Coalesce solely by filename `report.csv` | Multiple directories can share names | Use registered root + relative context |
| Ignore DELETE without invalidating pending job | Old worker may read replacement file | Generation/tombstone/version |
| `cancel(false)` guarantees old task won't commit | Task may already be running | Generation and transaction/version check |
| Check metadata once and commit minutes later | File can change meanwhile | Validate version/snapshot before commit |
| Record digest in processed map before downstream succeeds | Downstream failure drops retries | Commit checkpoint with transaction or after success |
| Use `Set<Path>` for permanent idempotency | New file with same name gets skipped | Domain-appropriate version/job ID/hash |
| Rely on events while service is down | WatchService does not retain offline history | Startup scan/reconcile |
| Rely unconditionally on remote FS watcher | Provider may miss remote changes | Periodic scans / producer messaging |
| Add `ATOMIC_MOVE` thinking overwrite is portable | Target-exists semantics are provider-dependent | Unique names or provider-verified policy |
| Swallow `AtomicMoveNotSupportedException` and silently do non-atomic publish | Consumer can see partial file | Fail closed or contractual marker/fallback |
| Unbounded pending map | Memory grows unboundedly under bursts | Bounded queue, backpressure, metrics |
| Retry malformed files forever | Wastes CPU/I/O; bad data won't self-heal | Deadline/quarantine |
| Use lexical `normalize` as an absolute sandbox | Symlinks/TOCTOU still apply | Root/permission/handle-relative policy |

## 19. Testing Reliably Across Operating Systems

Do not write a unit test requiring **exactly two `ENTRY_MODIFY` events** for one `Files.writeString`. Counts and timing are implementation-dependent.

**Test stratification:**

1. **Pure unit tests** for coalescing logic, debounce, ticket versioning, and reconciliation, using fake events/fake clocks: `WatchEventCoalescingDemo`, `DebounceByPathDemo`, `WatchGenerationTicketDemo`, and `OverflowReconcileDemo`.
2. **Filesystem tests** with temp directories, real files, reading metadata/formats, markers, and digests: `MetadataStabilityDemo`, `FramedPayloadDemo`, `ReadyMarkerProtocolDemo`, `ContentIdempotenceDemo`.
3. **Provider integration tests** for `WatchService` and `ATOMIC_MOVE` on real file stores: `WatchServicePollingDemo`, `AtomicPublicationDemo`. Accept API-permitted outcomes rather than hardcoding event counts or assuming every file store is atomic.
4. **End-to-end tests** with a multi-chunk producer and event-receiving consumer verifying **commits happen only after publish markers** and duplicate revisions are not ingested. Control/simulate producer and sink rather than relying on lucky event timing.
5. **Failure injection**: overflow, invalid watch key, mid-processing shutdown, file delete/recreate, parser error, disk full/quota, network storage disconnection, concurrent writers, backlogs, and retry deadlines.

### 19.1. Stability Testing Notes

Instead of `Thread.sleep(50)` hoping events arrive, use a **fake monotonic clock** for debounce logic and capture real events in integration tests with reasonable deadlines/timeouts. Even so, event arrival time still depends on the provider; tests should assert essential behavior, not enforce a fixed event-count pattern.

If the service must run on NFS/SMB/cloud mounts, run integration tests on those exact mounts. Passing a `WatchService` test on local NTFS/ext4 does not prove remote changes are always detected.

### 19.2. Most Important State Transitions to Test

- Multiple modifies for the same path → **1 pending candidate**.
- Modifies for two different paths → **2 candidates**.
- Delete after create/modify → old candidate cancelled or tombstoned.
- New event arriving during quiet window → deadline pushed back.
- Old job running after new generation → does not commit stale state.
- Metadata changed between two probes → not yet ready.
- Size/mtime unchanged yet parser incomplete → not yet ingested.
- Marker created after data closes → ingested once per version.
- Duplicate watcher event after commit → no duplicate downstream record.
- Pathname reused for a new revision → new revision not skipped.
- `OVERFLOW` → triggers rescan; scan catches missed files.
- Watcher restart after downtime → rescans directory.
- Invalid WatchKey or ClosedWatchService → shutdown/re-register per policy.
- Invalid symlink/path/permission → not opened outside root.
- Atomic move unsupported → does not fake atomic publish.
- Remote file store / incomplete event delivery → periodic reconciliation.

## 20. WatchService Pipeline Review Checklist

1. Are `ENTRY_CREATE`/`ENTRY_MODIFY` treated as **change signals**, not file-closed guarantees?
2. Are `WatchEvent.count()` and JDK/provider-level coalescing understood?
3. Is **application-level** coalescing performed by pathname + registered directory or logical ID?
4. Does `ENTRY_DELETE` cancel pending jobs and advance generation?
5. Does `OVERFLOW` reconcile the directory rather than just logging and ignoring?
6. Is `key.reset()` called promptly after processing a batch?
7. When `reset() == false`, is key invalidation / re-registration handled?
8. Is the watcher thread kept lightweight, avoiding slow parsing/file I/O inside the loop?
9. Is debounce trailing-edge with a configurable quiet window and monotonic clock?
10. Is it clear that debounce/mtime/size **do not prove the writer closed the file**?
11. Can the producer be designed to use temp file + atomic rename or markers/manifests?
12. If `ATOMIC_MOVE` is used, are support and existing-target policies verified?
13. Is atomic visibility distinguished from durability/transactions/exactly-once?
14. Are file type, schema/size/hash, and security boundaries checked before ingestion?
15. Are there bounded retries/backoff and dead-letter/quarantine for invalid files?
16. Is the idempotency key based on revision/tenant/job ID rather than path alone?
17. Is the checkpoint committed after sink success or within the same transaction?
18. Are stale tasks prevented from committing after newer events via sink generation/version checks?
19. Are startup scans and periodic reconciliation in place for remote FSes / missed events?
20. Do platform tests avoid hardcoding event counts and timings?
21. Are pending maps/queues, worker counts, file sizes, and processing times bounded?
22. Do watchers and executors tear down cleanly on shutdown, cancel, or interrupt?
23. Is `rawEventCount` separated from `uniqueFilesPending` and `completedJobs` metrics?
24. Are `IOException`, `ClosedWatchServiceException`, and parser errors clearly handled?
25. Are stalled jobs and file-ready timestamps logged sufficiently for incident investigation?

## 21. Exercises

**Exercise 1 — Count vs. duplicates.** Run `WatchEventCoalescingDemo`. Add three `ENTRY_MODIFY` events for `a.txt` with `count=1`. Why does `pending` still contain only one file? Why does `modifyObservations` differ from job count?

**Exercise 2 — Debounce.** Run `DebounceByPathDemo`. Change the quiet window from 100 to 200 ms. Predict the due lists at `t=150`, `t=200`, `t=300`. Explain why leading-edge throttling can read incomplete files.

**Exercise 3 — Generation.** Run `WatchGenerationTicketDemo`. Add a case where a file is deleted and recreated with the same name. Why do in-memory generation and `Set<Path>` still have a race if downstream commits are unsynchronized?

**Exercise 4 — Metadata stability.** Run `MetadataStabilityDemo`, edit two versions of a file with identical size, and spoof identical mtimes. Analyze why the fingerprint can produce a false ready. Improve it using format checks or producer-supplied versions.

**Exercise 5 — Validation.** Run `FramedPayloadDemo`. Design a manifest containing expected length and SHA-256 hash; accept the file only after the producer publishes the manifest after closing the file.

**Exercise 6 — Atomic publish.** Run `AtomicPublicationDemo` on another file store. If `ATOMIC_MOVE` is unsupported, design a marker fallback ensuring consumers never parse a staging file.

**Exercise 7 — Marker.** Run `ReadyMarkerProtocolDemo`; change the marker to `job-id.ready` carrying target filename/hash. Why can stale or forged markers cause duplicate ingestion?

**Exercise 8 — Content idempotency.** Run `ContentIdempotenceDemo`. Create a simulated downstream sink failing on the first attempt. Fix the code to record checkpoints only after processing succeeds.

**Exercise 9 — OVERFLOW.** Run `OverflowReconcileDemo`. Modify `a.txt`'s content while keeping its name; update the algorithm to use revisions/hashes rather than just name sets.

**Exercise 10 — WatchService integration.** Run `WatchServicePollingDemo`, then replace it with a timeout loop and event queue. Do not assert modify event counts; assert only that final data is processed once per idempotency key after producer publish.

**Exercise 11 — Large files.** Design a consumer receiving multi-GiB files. Do not read everything into RAM; use streaming parsers/digests, a bounded worker pool, and shutdown control.

**Exercise 12 — Concurrency.** Simulate a new event arriving after a worker checks generation and before DB commit. Propose optimistic concurrency/version checks or unique constraints at the transaction boundary.

**Exercise 13 — Recovery.** Stop the watcher while the producer creates a file, restart it, and run startup reconciliation. Explain why relying solely on `ENTRY_CREATE` misses the file.

**Exercise 14 — Security.** Create a symlink inside the watched directory pointing outside root, and test the difference between `Files.isRegularFile(path)` and `Files.isRegularFile(path,NOFOLLOW_LINKS)`. Propose ways to mitigate TOCTOU.

**Exercise 15 — Metrics and SLA.** Choose a quiet interval/retry deadline suited to a specific file type and producer, measure `OVERFLOW` counts, queue age, and duplicate rate; tune config only from measurements rather than applying a fixed ms threshold everywhere.

## 22. Summary

- **`WatchService` reports changes, not "file write complete"**. `ENTRY_MODIFY` can repeat with `count() > 1`; that number is not a file/job count.
- **Coalescing** merges multiple events into **one pending candidate per pathname/version**, while **debounce** waits for a quiet period after the latest event. They handle duplicates yet **do not prove readiness**.
- **`ENTRY_DELETE`** must cancel/invalidate pending items; **`OVERFLOW`** must trigger reconciliation; `WatchKey.reset()` must run after the batch.
- **Stable size/mtime/fileKey** is a heuristic; a file may pause writing or be replaced. Parsers, checksums, deadlines, and idempotency raise reliability but do not replace a producer protocol.
- **When controlling the producer, prefer writing temp files and publishing after closing** via `ATOMIC_MOVE` when supported, or a clearly contracted marker/manifest. Atomic rename does not guarantee disk durability or exactly-once processing.
- **When not controlling the producer**, combine debounce + multiple samples + validation + retry/backoff and accurate error states; never promise eliminating all races.
- **Idempotency belongs at the business layer**, based on appropriate job/version/hash keys and post-success checkpoints/transactions, not `Set<Path>` alone.
- **`WatchService` can lose events** on overflow, shutdown, or provider limitations; startup scans and periodic reconciliation are essential recovery mechanisms.
- **Java 17+ still uses standard NIO.2**; OS and filesystem differences must be handled transparently via integration tests, not fixed assumptions about event counts.

## Official Documentation

- [WatchService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchService.html): observation limits, event overflow, lifecycle, take/poll, and provider differences.
- [WatchKey — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchKey.html): pollEvents, reset, watchable, and invalid keys.
- [WatchEvent — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/WatchEvent.html): kind, count, and context.
- [StandardWatchEventKinds — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): CREATE, MODIFY, DELETE, OVERFLOW, and event count contract.
- [Path.register — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): registering a directory with WatchService.
- [Files.move — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): ATOMIC_MOVE and limits when target exists.
- [Files.readAttributes — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#readAttributes(java.nio.file.Path,java.lang.Class,java.nio.file.LinkOption...)): metadata and NOFOLLOW_LINKS.
- [Dev.java — Watching a Directory for Changes](https://dev.java/learn/api/io/java-io/file-system/watching-dir-changes/): official guide on WatchService lifecycle.
