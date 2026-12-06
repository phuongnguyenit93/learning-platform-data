# Managing Resources and Cleaning Up Temporary Data on Stop or Failure

> **Chapter:** Algorithms and Resources  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; addressing batch, streaming, and distributed processing alongside state, time windows, backpressure, failures, and result verification.

A job ingests millions of transactions, normalizes data, writes sorted chunks to a temporary directory, joins against a reference table, and aggregates revenue. On healthy runs, it outputs an accurate report. Yet when a malformed file arrives, a user cancels the job, or a machine loses connectivity, temporary directories remain uncleaned, database connections stay open, and thread pools continue holding memory. After several retries, disk fills up, open file handles climb, or partial outputs get mistaken for complete reports.

These are **resource lifecycle** bugs, not necessarily record-processing algorithm bugs. A reliable pipeline must design not only the *happy path*, but also **failures, cancellations, timeouts, restarts, and post-incident cleanup**.

This lesson centers on one principle: **every resource must have an explicit owner responsible for closing or handing it off cleanly within its scope**. Unpublished temporary data can be deleted after use; checkpoints, reconciliation logs, and committed outputs have separate lifecycles and must never be wiped merely because a processing run ended.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Classify resources by ownership scope: heap, I/O streams, file handles, temp files/directories, DB connections, executors, caches, streaming state, and published outputs.
2. Use `try-with-resources` and `AutoCloseable` to release resources properly even on exception; understand reverse close order and *suppressed exceptions*.
3. Isolate temporary storage **per run**; ensure cleanup deletes only storage owned by that run without touching other jobs' data.
4. Distinguish **cleanup**, **rollback**, **commit**, **checkpoint**, and **retention**; prevent partial outputs from being exposed as final.
5. Handle cancellation/interruption, timeouts, retries, and cleanup failures observably without masking root-cause exceptions.
6. Budget memory, temp files, backpressure, and live state across batch, streaming, and distributed jobs.
7. Design resource-cleanup tests covering success, thrown exceptions, mid-run cancellation, and restarts.

## 2. Which Resources Must Be Managed?

Not all Java objects are freed the same way or live for the same span.

| Resource | DATA_PROCESSING Examples | Primary Management | Risk If Forgotten |
| --- | --- | --- | --- |
| **Heap memory** | `List<Sale>`, `HashMap<Key, Acc>`, buffers, DTOs | Limit retained references; stream/aggregate incrementally; avoid TTL-less caches | Heavy GC pressure, OOM, latency spikes |
| **Streams / file handles** | `BufferedReader`, `BufferedWriter`, `Files.lines`, `FileChannel` | `try-with-resources`, close upon leaving scope | File descriptor exhaustion, locked files, unflushed buffers |
| **Temp disk data** | Spill files, sort chunks, hash partitions, intermediate snapshots | Dedicated per-run directory; delete on completion or abort per policy | Full disk/inodes, data leaks, stale files misread |
| **DB connections / transactions** | `Connection`, `PreparedStatement`, `ResultSet` | Close resources; explicit commit/rollback | Pool exhaustion, held locks, partial writes |
| **Network** | HTTP response bodies, sockets, client pools | Close responses/bodies per client lifecycle | Connection leaks, lingering timeouts |
| **Executors / tasks** | Worker pools, `Future`, task queues | Explicit shutdown, cancellation, await termination | Threads keep running after job cancellation |
| **Keyed / window state** | Dedup IDs, `(region, windowStart)` totals | Retention, watermarks, TTL, checkpoints, versioned cleanup | Unbounded state growth or premature deletion |
| **Checkpoints / changelogs** | Recovery state from source offsets | Engine-managed under separate retention | Lost recovery ability or double counting |
| **Official outputs** | Committed reports, object-store manifests, DB outputs | Atomic commit/publish or proper protocol | Readers observe incomplete data |

**Distinguish "garbage-collected memory" from "closed resources."** The JVM GC reclaims heap memory of unreachable objects. It does not close file descriptors, roll back transactions, cancel network requests, or delete temp files on schedule. External resources require active lifecycle calls.

### Ownership Does Not Mean "Anyone Can Call Close"

If `readBatch` creates a `BufferedReader`, that method normally owns closing it. If it merely receives an `InputStream` managed by the caller, both sides must agree who owns closing it. Closing a borrowed stream inside a helper can prevent the caller from reading further.

Practical rule:

- **Close in the same scope that creates**, unless transferring ownership explicitly.
- **Borrowed resources** are used strictly within contractual limits; never close them when the caller is owner.
- **Handed-off resources** require proof of handoff/commit so they are no longer cleaned up as temporary scratch.
- **Shared resources** such as pools or reference tables outlive single requests; requests close only child resources they own.

## 3. Design Lifecycle States Before Writing Algorithms

A processing run can be modeled as state transitions:

```mermaid
flowchart TD
    A["NEW: assign runId & input snapshot"] --> B["ACQUIRE: allocate buffers, connections, scratch"]
    B --> C["PROCESS: parse / normalize / sort / join / aggregate"]
    C --> D["VALIDATE: verify outputs and invariants"]
    D --> E["COMMIT / PUBLISH: expose results"]
    E --> F["CLEANUP: close resources, remove scratch"]
    F --> G["COMPLETED"]
    B -->|Error| H["ABORT / ROLLBACK"]
    C -->|Error or cancel| H
    D -->|Verification failed| H
    E -->|Commit failed| H
    H --> I["CLEANUP with error reporting"]
    I --> J["FAILED / CANCELLED"]
```

This diagram is a logical model: **cleanup must run both after successful commit and after failure**. In Java, `try-with-resources` closes declared handles automatically, while rollback/commit generally require explicit business orchestration.

| Phase | Guarantees Required |
| --- | --- |
| **Pre-processing** | Clear input/rule/reference versions, runId, quotas, and scratch permissions |
| **In-flight** | Single owner per temp file; track space usage, cancellations, and errors |
| **Pre-publish** | Outputs pass checks; no partial output exposed as final |
| **Post-publish** | Delete scratch artifacts only; retain committed files and needed checkpoints |
| **On error / cancel** | Close streams/connections, cancel tasks, roll back uncommitted work, report cleanup errors |
| **Post-process crash** | Orphan scratch/checkpoint reaper governed by age, owner, and job status |

### Two Concepts to Keep Separate

**Cleanup** releases operational resources like file handles, connections, and temp buffers. **Rollback** reverses uncommitted business side effects, such as DB transactions. Calling `close()` does not automatically undo committed DB writes or recall remote messages.

Likewise, **deleting temp files** is not **rolling back output**: if a pipeline pushed messages to a queue or rows to an external system, deleting local scratch does not retract them. Use commit protocols, idempotency keys, upserts/retractions, or compensating actions per sink capability.

## 4. `try-with-resources` and `AutoCloseable` in Java

The standard construct for scoping resources is `try-with-resources`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlankLines(Path input) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
        return reader.lines()
            .filter(line -> !line.isBlank())
            .count();
    }
}
```

`reader` closes when the `try` block finishes normally **or throws an exception**, before control returns to the caller.

In Java, `AutoCloseable.close()` runs in **reverse declaration order**:

```java
try (
    InputStream input = openInput();
    BufferedReader reader = new BufferedReader(
        new InputStreamReader(input, StandardCharsets.UTF_8))
) {
    // Read data.
}
// reader.close() runs before input.close().
```

Here, `reader.close()` typically closes its wrapped stream as well; when wrapping a stream you own, closing the outer reader alone is often sufficient. Declaring both can invoke close on the underlying stream twice. Design ownership and APIs cleanly to fit your case.

### `close()` Exceptions Must Never Mask Processing Errors

Suppose the `try` body throws `ParseException` and closing the writer also throws `IOException`. With `try-with-resources`, the body exception remains the primary exception, while close failures attach via `getSuppressed()`:

```java
try (Resource resource = acquire()) {
    parseAndProcess(); // May throw business exception.
} catch (Exception primary) {
    System.err.println("Primary: " + primary);
    for (Throwable secondary : primary.getSuppressed()) {
        System.err.println("Cleanup failure: " + secondary);
    }
    throw primary;
}
```

`Resource`, `acquire`, and `parseAndProcess` represent application APIs, not built-in JDK types. This snippet illustrates exception mechanics, not a standalone program.

**Avoid this pattern:**

```java
try {
    process();
} finally {
    closeResource(); // If this throws, it can mask process() failure.
}
```

In a manual `finally`, an exception from `closeResource()` replaces any exception flying out of `process()`. When managing manual cleanup steps, preserve the primary exception and attach cleanup errors via `addSuppressed`, or use `try-with-resources`.

### Resources Without `AutoCloseable`

Not every Java 17 resource works directly in `try-with-resources`. For example, `ExecutorService` in **Java 17** requires explicit lifecycle management via `shutdown()/shutdownNow()` and `awaitTermination()`. Never write Java 17 code assuming `try (ExecutorService pool = ...)` compiles; that capability arrived in newer JDK releases.

## 5. Temporary Data Needs Clear Ownership Scope

In large pipelines, temp data arises when sorting exceeds RAM, joins hash-partition, backfills stage intermediate results, or reports write before publishing.

An anti-pattern:

```java
Path file = Path.of("tmp/result.csv"); // Shared hardcoded name across jobs.
Files.writeString(file, "partial result");
// No cleanup; another run can overwrite or misread it.
```

If two batches run concurrently, they collide on the same filename. If run A fails, run B can read stale partial data. If cleanup runs `deleteRecursively("tmp")`, run A can wipe run B's scratch or someone else's data.

A stronger contract:

1. Every run gets a **fresh, dedicated directory**—never reuse fixed names.
2. Write only scratch owned by that run inside its directory.
3. Separate **scratch** (deletable) from **checkpoints/committed outputs** (governed by separate retention).
4. Never accept an arbitrary external path string for recursive deletion.
5. Generate safe system-assigned filenames; never embed raw `customerId` or untrusted payload path characters into filenames.
6. Enforce disk/file-count quotas and track scratch bytes, age, and cleanup failures.
7. Use `try-with-resources` to clean up on normal return and handled exceptions.
8. Run a separate orphan reaper for **abrupt process deaths**, since `finally` does not run on `kill -9`, JVM crashes, or power loss.

## 6. Java 17: Isolated Scratch, Closed Files, and Failure Cleanup

The complete example below simulates a batch staging intermediate normalized data to disk before summing. Key properties:

- Allocates scratch via `Files.createTempDirectory(...)`, unique per run.
- Creates spill files via `Files.createTempFile(root, ...)` strictly inside the run's root.
- Closes writers and readers with `try-with-resources`.
- `Scratch.close()` deletes every file and subdirectory **inside that run's scratch root**.
- Traversal uses `Files.walkFileTree` **without following symbolic links**, avoiding traversing out into external trees; untrusted writers are also excluded from the scratch space.
- Returns only an immutable `Map` snapshot, never exposing scratch paths to callers.
- Exercises three scenarios: success, sequential re-run isolation, and intentional exception thrown while temp data exists.

The example uses sample monetary data and omits deduplication/revisions, multi-currency, and checkpoints. Save as `ScratchCleanupDemo.java` and run with Java 17+:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public class ScratchCleanupDemo {
    record RawSale(String regionRaw, String amountRaw) {}

    static final class Scratch implements AutoCloseable {
        private final Path root;
        private boolean closed;

        Scratch() throws IOException {
            // System assigns an ISOLATED directory; never delete
            // user-supplied paths.
            root = Files.createTempDirectory("dp-run-");
        }

        Path root() {
            return root;
        }

        Path newSpillFile() throws IOException {
            if (closed) {
                throw new IllegalStateException("Scratch is closed");
            }
            return Files.createTempFile(root, "part-", ".tsv");
        }

        @Override
        public void close() throws IOException {
            if (closed) return;

            // FOLLOW_LINKS omitted: never traverse symlinks.
            Files.walkFileTree(
                root, new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs
                    ) throws IOException {
                        Files.deleteIfExists(file);
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult postVisitDirectory(
                        Path dir, IOException error
                    ) throws IOException {
                        if (error != null) throw error;
                        Files.deleteIfExists(dir);
                        return FileVisitResult.CONTINUE;
                    }
                }
            );

            // Mark closed only after cleanup succeeds.
            closed = true;
        }
    }

    static String canonicalRegion(String raw) {
        String region = Objects.requireNonNull(
            raw, "region").strip().toUpperCase(Locale.ROOT);
        if (!region.matches("[A-Z]{2,10}")) {
            throw new IllegalArgumentException("Invalid region");
        }
        return region;
    }

    static BigDecimal parseAmount(String raw) {
        String amount = Objects.requireNonNull(
            raw, "amount").strip();
        if (!amount.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return new BigDecimal(amount);
    }

    static Map<String, BigDecimal> runBatch(
        List<RawSale> source
    ) throws IOException {
        Objects.requireNonNull(source, "source");

        // Concurrent calls still own distinct scratch roots.
        try (Scratch scratch = new Scratch()) {
            Path spill = scratch.newSpillFile();

            // Stage 1: parse and write normalized intermediate rows.
            try (BufferedWriter writer = Files.newBufferedWriter(
                    spill, StandardCharsets.UTF_8)) {
                for (RawSale raw : source) {
                    Objects.requireNonNull(raw, "sale");
                    String region = canonicalRegion(raw.regionRaw());
                    BigDecimal amount = parseAmount(raw.amountRaw());
                    writer.write(region);
                    writer.write('\t');
                    writer.write(amount.toPlainString());
                    writer.newLine();
                }
            }

            // Stage 2: re-read and sum by region.
            Map<String, BigDecimal> totals = new HashMap<>();
            try (BufferedReader reader = Files.newBufferedReader(
                    spill, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    int tab = line.indexOf('\t');
                    if (tab <= 0) {
                        throw new IOException("Corrupt spill record");
                    }
                    String region = line.substring(0, tab);
                    BigDecimal amount =
                        new BigDecimal(line.substring(tab + 1));
                    totals.merge(region, amount, BigDecimal::add);
                }
            }

            // Snapshot holds no references to deleted files.
            return Map.copyOf(totals);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        List<RawSale> batchA = List.of(
            new RawSale(" hcm ", "100.00"),
            new RawSale("HCM", "25.00"),
            new RawSale("HN", "20.00")
        );
        List<RawSale> batchB = List.of(
            new RawSale("HCM", "7.00")
        );

        Map<String, BigDecimal> a = runBatch(batchA);
        Map<String, BigDecimal> b = runBatch(batchB);

        check(a.get("HCM").compareTo(
                new BigDecimal("125.00")) == 0,
            "Wrong batch A total");
        check(b.get("HCM").compareTo(
                new BigDecimal("7.00")) == 0,
            "Run B inherited run A data");

        // Verify scratch vanishes after close.
        Path normalRoot;
        try (Scratch scratch = new Scratch()) {
            normalRoot = scratch.root();
            Path part = scratch.newSpillFile();
            Files.writeString(
                part, "temporary", StandardCharsets.UTF_8);
            check(Files.exists(part), "Temporary file not created");
        }
        check(!Files.exists(normalRoot),
            "Scratch was not removed after success");

        // Verify cleanup when an exception is thrown in try body.
        Path failedRoot = null;
        try {
            try (Scratch scratch = new Scratch()) {
                failedRoot = scratch.root();
                Files.writeString(
                    scratch.newSpillFile(),
                    "partial", StandardCharsets.UTF_8);
                throw new IllegalStateException(
                    "Injected processing failure");
            }
        } catch (IllegalStateException expected) {
            // Primary error still propagates and is caught here.
        }
        check(failedRoot != null && !Files.exists(failedRoot),
            "Scratch was not removed after failure");

        // Parse failures also trigger full runBatch cleanup.
        try {
            runBatch(List.of(new RawSale("HN", "invalid")));
            throw new AssertionError("Expected validation failure");
        } catch (IllegalArgumentException expected) {
            // In production: log error with reason code and increment metric.
        }

        System.out.println("Batch A HCM: " + a.get("HCM"));
        System.out.println("Batch B HCM: " + b.get("HCM"));
        System.out.println("Scratch cleanup: PASS");
    }
}
```

Expected output:

```text
Batch A HCM: 125.00
Batch B HCM: 7.00
Scratch cleanup: PASS
```

### What Is Guaranteed Within This Example

1. `runBatch` allocates a fresh `Scratch` per call; runs never collide on a shared `result.csv`.
2. Writers and readers close before `Scratch.close()` deletes files—critical on OSes that lock open handles.
3. If parsing fails mid-write, `BufferedWriter` still closes and `Scratch` still cleans up via `try-with-resources`.
4. When a step throws, cleanup is **attempted**. If cleanup also fails, the cleanup error attaches as a suppressed exception; never claim cleanup is guaranteed infallible.
5. `Files.walkFileTree` does not follow symlinks. However, this pattern fits **private directories owned exclusively by the application without concurrent untrusted writers**. Never apply this template blindly to user-supplied paths, shared workspaces, or checkpoint/output directories.
6. `Map.copyOf` protects outputs from mutation after the run ends. `BigDecimal` is immutable and results do not depend on scratch remaining alive.
7. Parse validation demonstrates a **fail-fast policy**. Production pipelines may quarantine invalid rows instead, yet file handles and scratch still require explicit lifecycles either way.

### Important Limitations

`try-with-resources` and `finally` **are not guaranteed** to run if the process is killed abruptly, the JVM/OS crashes, or power fails. Temp files can remain on disk, requiring startup orphan cleanup or an external resource manager.

Furthermore, if another process or untrusted actor can modify the scratch tree, safe deletion becomes far subtler: symlinks, path traversal, mount points, and filesystem races must be analyzed for the host OS. **Never recursively delete paths derived from unverified config or event payloads.**

## 7. Closing Resources in Dependency Order

Resources frequently depend on one another:

```text
source stream
   ↓
decompress / decode wrapper
   ↓
BufferedReader / parser
   ↓
temporary spill writer
   ↓
aggregation state / result
   ↓
sink writer or transaction
```

Key rules:

- Close **wrappers** before underlying resources when the wrapper owns the underlying stream.
- Close **writers** to flush/finalize before reading spill files back; never assume `writer.write` flushed bytes to disk.
- Delete scratch only after all readers, writers, and file channels referencing it have stopped and closed.
- Never close a **shared connection pool** just because one request ends; return borrowed connections/sessions per pool contract.
- Never run cleanup while background tasks may still be using the resources.
- If a scratch file is promoted/handed off to official output, exclude it from scratch deletion and record the commit/publish.

### Flush, Close, and Durability Are Not the Same

`BufferedWriter.close()` flushes Java-side buffers per API, yet **does not guarantee durable physical persistence to storage hardware** across power loss. For strict durability, coordinate `FileChannel.force(...)` or storage commit protocols, understanding filesystem/device semantics.

A cleanly closed file may still be **unverified intermediate data**. Never publish solely because `close()` succeeded; explicitly validate and commit.

## 8. Publishing Outputs: Staging, Verification, and Commit

A common mistake is writing directly to `report.csv` while consumers read it. If the job aborts halfway, consumers read an incomplete file.

A safer contract for a **single output file**:

1. Create a staging file in a location **compatible with the publish destination**, readable only by the owner.
2. Write all data, close the writer, and verify row counts, checksums, and schema.
3. Where storage supports it, promote staging to the final name using an appropriate publish operation.
4. Only after commit succeeds is the final name considered the run's official output.
5. If publishing fails, log/preserve error context and either delete or retain staging per retry policy.

Illustrative **atomic move** where supported by the filesystem:

```java
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publish(Path staging, Path target) throws IOException {
    try {
        Files.move(
            staging, target,
            StandardCopyOption.ATOMIC_MOVE
        );
    } catch (AtomicMoveNotSupportedException unsupported) {
        // Never silently assume plain MOVE fallback is atomic;
        // enforce an explicit policy instead.
        throw new IOException(
            "Atomic publish unavailable for this storage",
            unsupported
        );
    }
}
```

This assumes `staging` and `target` sit on a compatible location and policy **forbids silently overwriting an existing output**. Overwrite rules, permissions, disk sync, and concurrent-publisher fencing must be designed explicitly.

**Do not assume every object store, DB, or distributed filesystem supports `Files.move(... ATOMIC_MOVE)`.** On object stores, write immutable versioned objects and then **publish a manifest/pointer** atomically per storage semantics. For multi-file outputs, moving files one by one is not an atomic transaction across **the entire set**; use a manifest or two-phase commit protocol.

### Delete Staging or Keep for Investigation?

When a job fails due to disk exhaustion or bad data, staging can aid debugging. Yet retaining all failed staging files forever fills disks and leaks data. Define a `FAILED_RETAINED_FOR_DEBUG` state with short retention, restricted access, and `runId`/expiry metadata—never confuse it with `COMMITTED`.

## 9. Transactions and Database Connections

A job writing to a database must separate **closing connections** from **commit/rollback**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void writeTotal(
    Connection connection, String region, long count
) throws SQLException {
    boolean committed = false;
    connection.setAutoCommit(false);

    try (PreparedStatement statement =
             connection.prepareStatement(
                 "UPDATE region_total SET event_count = ? " +
                 "WHERE region = ?"
             )) {
        statement.setLong(1, count);
        statement.setString(2, region);
        statement.executeUpdate();

        connection.commit();
        committed = true;
    } catch (SQLException original) {
        if (!committed) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                original.addSuppressed(rollbackFailure);
            }
        }
        throw original;
    }
}
```

Here `Connection` is **borrowed** from the caller, so the method does not close it; the caller returns it to the pool or closes it per lifecycle. This demonstrates simple transactions, not a full reporting protocol: production code must also handle runtime errors, concurrency races, affected row counts, idempotent retries, and ambiguous commit status if the network drops during `commit()`.

When `commit()` fails over the network, clients cannot always tell whether the database committed or rolled back. **Blindly retrying** an incremental addition can double-count. Keyed output versions and upserts by `(runId, region)` or transactional idempotency protocols let you reconcile cleanly instead of adding twice.

### Never Swallow Rollback or Cleanup Errors

Avoid:

```java
try {
    connection.rollback();
} catch (SQLException ignored) {
    // Wrong: completely hiding rollback failures can be catastrophic.
}
```

Log with transaction/`runId` context and preserve secondary rollback/cleanup failures so operators can investigate. Never report `SUCCESS` unless commit verification passed.

## 10. Cancelling Execution: Cancellation Must Be Cooperative

Users may cancel a run spotting bad inputs, or the system may abort due to timeouts, memory/disk exhaustion, or rolling deploys. Cancellation should:

1. Stop admitting new work for the cancelled run.
2. Signal running tasks to stop at **safe checkpoints**.
3. Halt related producers/consumers and resolve open transactions.
4. Close resources owned by the run.
5. Delete scratch or retain per debug policy; preserve committed checkpoints/outputs.
6. Record `CANCELLED` status only after deterministic cleanup completes, emitting metrics on any cleanup failures.

### Interruption in Java

`Thread.interrupt()` is a cooperative signal, **not a safe thread-kill command**. Tasks must honor interrupts and propagate them across blocking operations:

```java
static long countUntilCancelled(
    List<String> records
) throws InterruptedException {
    long count = 0;
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Run cancelled");
        }
        // Process one record via a bounded operation.
        if (!record.isBlank()) {
            count++;
        }
    }
    return count;
}
```

For APIs throwing `InterruptedException`, when a layer cannot complete and must propagate cancellation upward, restore the interrupt flag in `catch`:

```java
try {
    queue.put(item);
} catch (InterruptedException cancelled) {
    Thread.currentThread().interrupt();
    throw new RuntimeException("Cancelled", cancelled);
}
```

Both snippets assume surrounding context (`List`, `queue`, `item`) and illustrate patterns rather than standalone classes. During I/O cleanup, beware that certain APIs behave differently under thread interruption; design cancel/close ordering carefully.

### ExecutorService in Java 17

For pools **owned by a run**, never call `shutdown()` and immediately return while tasks are still writing to scratch. A lifecycle template:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopOwnedPool(ExecutorService pool)
    throws InterruptedException {

    pool.shutdown(); // Stop accepting new tasks.

    try {
        if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
            pool.shutdownNow(); // Interrupt running tasks.
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker pool did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
```

The 10-second timeouts are **illustrative**; tune them to SLAs, I/O types, and cancellation policies. `shutdownNow()` requests interruption yet **does not guarantee** instant termination; uncooperative tasks can keep touching scratch. Do not delete directories still used by live tasks, and never declare resources freed until tasks actually stop.

**Service-wide shared pools** have a different owner than single runs; never call `shutdown` on a shared pool when one request completes. Cancel only your run's `Future` tasks and coordinate lifecycle with the pool owner.

## 11. Resource Cleanup in the Java Stream API

Stream pipelines look concise:

```java
List<Sale> valid = sales.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .toList();
```

When backed by an in-memory `List`, `sales.stream()` typically holds no OS file handles. However, streams **backed by I/O resources**, such as `Files.lines(path)`, implement `close()` and must be closed:

```java
import java.nio.file.Files;
import java.util.stream.Stream;

static long countErrors(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines.filter(
            line -> line.startsWith("ERROR")
        ).count();
    }
}
```

Terminal operations like `count()` do not automatically close file-backed streams. Wrap the stream in `try-with-resources` inside **the owning scope**.

### Lazy Pipelines and Source Lifetimes

A common bug:

```java
Stream<String> getLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank());
    }
}
// Wrong: stream closes before caller runs a terminal operation.
```

Returning a lazy stream to a caller requires **transferring ownership** and obligating the caller to close it; a cleaner alternative is running the terminal operation inside the scope or returning a materialized collection/snapshot when appropriate.

### Collectors Do Not Replace Resource Lifecycles

`Collectors.groupingBy`, `toMap`, and `reducing` manage in-memory accumulators, yet never close `Connection` instances or file handles opened inside lambdas. Never hide DB writes inside `peek` or `map` expecting Stream to "roll back automatically" if downstream throws.

In parallel streams, side effects on shared resources also introduce races and messy mid-run aborts. Separate pure/local computation from sinks governed by explicit commit protocols.

## 12. Large Batches: Spill, Partitioning, and Resource Limits

In bounded batches, a pipeline may run in `O(N)` time yet still use `O(N)` memory if holding rows in a `List`, or `O(K)` accumulators by key. When RAM falls short, **external sort** or hash partitioning writes temp data to disk.

| Operation | Resources to Budget | Cleanup Requirement |
| --- | --- | --- |
| Sorting N large rows | Chunk RAM, spill file count, disk space, merge I/O | Delete chunk/merge files after commit or abort |
| Hash partitioning for join | Partition files, buffers, M-row reference index | Clean intermediate partitions; keep right reference version |
| Grouping by K keys | RAM/state by K, optional spill if K huge | Clean spill files and unused accumulators |
| Top-T sort | T-candidate heap + source | Free heap by scope; close source |
| Reading compressed files | Decompressor, input streams, buffers | Close wrappers and sources in proper order |
| Report publishing | Staging, checksums, sink transactions | Commit or roll back per protocol |
| Backfill / replay | Input snapshot, checkpoint/reference/rule versions | Never delete checkpoints needed for replay |

### Quotas and Disk Exhaustion Controls

Cap metrics such as max scratch/run bytes, max open files, max concurrent runs, max DB connections, and max queued items. When hitting quotas, **fail or backpressure cleanly** instead of filling the entire host disk.

`Files.size` observes file sizes after writes yet does not replace filesystem quotas or concurrent-write bounds. When multiple runs share one mount, enforce both **global** and per-run limits; a run that cleans up properly at the end can still starve peers by filling disk before finishing.

### Do Not Retain Full Outputs If Only Totals Are Needed

If the goal is total amount by `region`, `groupingBy(key, reducing(...))` avoids retaining per-transaction lists. If full sorting is truly needed, spill files may be unavoidable; algorithmic choice dictates how much temporary state requires cleanup.

Monitor `input_records`, `distinct_keys`, `temporary_bytes_written`, `peak_temp_bytes`, `open_file_handles`, `cleanup_duration`, `cleanup_failures`, and `result_commit_status`.

## 13. Streaming: State Cleanup Differs from Temp File Deletion

Because streaming is unbounded, "clean up all state when the job finishes" is insufficient. Separate two categories:

- **Business state spanning events:** dedup `eventId` sets, `(key, window)` accumulators, reference history, checkpoints.
- **Recomputable intermediate data:** transient buffers, local spill files, flushing batches, uncommitted caches.

Manage retention differently for each category.

### Event-Time Window State

A 5-minute window `[01:00, 01:05)` must keep state past 01:05 if allowed lateness permits late arrivals. Purging state immediately when wall-clock time hits 01:05 drops or miscalculates an event with event time 01:04 arriving at 01:07.

Conceptual workflow:

```text
event -> validate/normalize/dedup
      -> keyBy(region, windowStart)
      -> update keyed state
      -> watermark/trigger -> emit snapshot
      -> allowed lateness -> update/retract if policy allows
      -> cleanup once state is no longer contractually needed
```

TTL must align with event-time watermarks, checkpoints, retries, and retention. `TTL = 5 minutes` is not automatically sufficient for a **5-minute window** if late events arrive hours later.

### Backpressure Extends Effective State Lifetimes

When input rates exceed processing rates, backlogs and active state expand. Even with sound per-window cleanup, watermarks crawl forward and many windows stay open simultaneously.

Monitor open key-window pairs, event-time lag, processing lag, state bytes, checkpoint duration, queue depth, and spilled bytes. Arbitrarily expiring state by processing time trades correctness for RAM—acceptable only when contracts explicitly publish late-data limits.

### Checkpoints Are Not Disposable Scratch

Checkpoints preserve source positions, offsets, and keyed state for recovery. Deleting active checkpoints breaks recoverability or forces full replays from scratch. State snapshots/changelogs can contain obsolete versions; engines manage their cleanup around committed checkpoints, savepoints, and retention.

**Never schedule a cron job deleting everything in a "temp" folder if checkpoints or shared state reside there.** Separate ownership/manifest boundaries and commit statuses from day one.

## 14. Distributed Processing: Cleanup Must Track Owners and RunId

In multi-worker systems, a coordinator splits jobs into tasks and retries failed ones. A timed-out task attempt might still hold temp files when a retry attempt launches. If both write to `task-1`, the new attempt can overwrite old data while the old task's cleanup deletes the new task's files.

A viable structure:

```text
jobId / attemptId / workerId / scratchFiles
               ↓
       task executes stage
               ↓
   temp output tagged with attemptId/version
               ↓
  coordinator selects committed attempt
               ↓
  keep only committed artifacts;
  clean artifacts of discarded attempts
```

Distinguish **logical task ID** from **execution attempt ID**. Two attempts of the same logical task can overlap during speculative execution or after timeouts. Never let both write directly to the same official output name without commit/fencing protocols.

### Ownership and Fencing

- Tag temp files with `runId` and `attemptId` to identify owners—**never rely on payload-suggested filenames**.
- When an older attempt is cancelled or superseded, block it from overwriting committed outputs of newer attempts using versions, fencing tokens, or transactional constraints.
- Cleanup for an old attempt **must delete only artifacts owned by that attempt**. Never wipe job-level directories holding other attempts' outputs.
- On eventually consistent distributed storage or async deletes, account for cleanup lag and monitor remaining orphans.
- With broadcast reference snapshots, workers share immutable artifacts; only the reference lifecycle manager deletes a version once zero consumers remain.

### Exactly-Once Does Not Come from Deleting Scratch

Proper file cleanup prevents resource leaks, yet does not stop duplicates after retries. If a sink receives duplicate `eventId` deliveries, you need deduplication/upserts/transactions and source-state-sink coordination. A task can clean all scratch cleanly and still have emitted the same transaction twice to a queue.

When outputs support corrections (e.g., changing amount, region, or window), you must know the old contribution to retract it before adding the new one. Never purge state needed for corrections prematurely just to save space.

## 15. Post-Crash Cleanup: Orphan Reapers and Safe Policies

`finally` never executes on sudden machine failure. Long-running platforms therefore use an **orphan reaper**: a scheduled process scanning scratch directories whose owners are no longer valid.

Never implement this as "delete any directory older than 1 hour" without further checks. A valid heavy run can legitimately use scratch for hours.

A safe policy requires:

1. Scratch resides under a **dedicated root** exclusively for recomputable temp files, isolated from checkpoints and official outputs.
2. Each directory carries `runId/attemptId`, ownership markers, and creation timestamps; metadata omits unnecessary sensitive payload fields.
3. A coordinator/registry tracks authoritative run state (`ACTIVE`, `COMPLETED`, `FAILED`, `CANCELLED`, `UNKNOWN`) rather than relying solely on mtime.
4. Heartbeats/leases confirm an owner is dead or revoked before cleanup, with a safety grace window.
5. The reaper verifies paths remain within the intended root, never follows external symlinks, and never processes paths supplied by user payloads.
6. Cleanup is rate-limited with logging, metrics, and error tracking—never triggering an I/O storm with mass deletes.
7. For `UNKNOWN` states or needed checkpoints, **quarantine/retain for inspection** rather than deleting blindly.
8. Retry transient cleanup errors (open handles, brief storage unavailability) with capped retries and alerting.

### Safe Deletion on Shared Filesystems

Even when checking string prefixes against a root, risks remain from `..`, symlinks, junctions, mount points, or path swaps between check and delete (*TOCTOU races*). Recursive deletion must obey filesystem security models, validate canonical roots and ownership, and in untrusted multi-tenant environments use race-safe OS/API primitives rather than string path checks.

`ScratchCleanupDemo` deletes only a **freshly isolated directory** inaccessible to untrusted writers without following symlinks. That pattern is safe under **those explicit assumptions**, not as a generic folder-deletion utility.

### Sensitive Data Inside Scratch

Spill files can hold amounts, transaction details, or customer IDs. Apply matching data protection: restrictive permissions, encryption at rest where required, no sensitive values in filenames or logs, and bounded retention.

Logical deletion is not necessarily **physical secure erasure** on SSDs, snapshots, or object stores. When compliance mandates guaranteed data destruction, design encryption-key lifecycles, storage retention, and platform wipe procedures beyond `Files.delete`.

## 16. Cleanup Costs and Resource Bounds

Resource management is also a complexity problem:

| Operation | Reference Cost | What to Measure |
| --- | --- | --- |
| Stream-read N records | Roughly O(N) steps, parse/I/O-dependent | Throughput, p95 latency, bytes read |
| Write N spill rows | At least proportional to bytes written | Disk bytes, write latency |
| Clean F scratch files | At least O(F) file stat/delete ops | Duration, error counts, file counts |
| Aggregate by K keys | Typically O(K) state for fixed accumulators | Heap/state bytes, key cardinality |
| Retain Q key-window pairs | Scales with Q and payloads/accumulators | Active windows, bytes, TTL |
| Retry A attempts | Can spawn A overlapping scratch sets | Peak disk, attempted bytes |
| Broadcast M-row ref to P workers | Can require P copies across cluster | Per-worker RSS/memory, network |
| R concurrent jobs/batches | Peak scratch/buffers scale with R | Global quota, per-run quota |

O(K) or O(F) alone omits byte sizes. One tiny file and one multi-gigabyte file both count as F=1 yet consume vastly different disk space. Never quota solely by file count while ignoring actual bytes.

Preliminary budgeting model:

\[
\text{peakScratchBytes} \approx
\sum_{\text{active attempts }a}\text{scratchBytes}(a)
+ \text{safety margin}.
\]

And if each run holds `K_a` accumulators of average size `B_a`:

\[
\text{aggregateStateBytes} \approx
\sum_a K_a B_a + \text{map/JVM overhead}.
\]

This is a measurement planning model, not a hard resource guarantee. With external sorting, a stage can hold multiple merge runs concurrently; with retries and speculative execution, physical attempts can exceed logical jobs.

### Cleanup Can Also Trigger Backpressure

Deleting millions of tiny files consumes heavy I/O and metadata ops, degrading live jobs. Rate-limit the reaper, prioritize finished-run cleanup cleanly, and avoid starving primary workloads. If cleanup lags behind scratch creation, disk backlog climbs even though every run "calls cleanup."

Monitor:
- `scratch_bytes_live`, `scratch_files_live`, `oldest_orphan_age`;
- `cleanup_attempts_total`, `cleanup_failures_total`, `cleanup_duration`;
- `active_runs`, `active_attempts`, `staging_bytes`;
- `open_file_descriptors`, `db_connections_in_use`, `executor_active_tasks`;
- `window_state_bytes`, `checkpoint_bytes`, `event_time_lag`;
- `commit_success_total` and `partial_output_detected_total`.

## 17. Lifecycle Testing: Happy Path Is Not Enough

Good test suites actively inject failures at multiple points rather than running one clean batch and checking revenue.

| Scenario | How to Test | Required Outcome |
| --- | --- | --- |
| Clean run | Write/read spill, return summary | Exact output, closed streams, scratch deleted |
| Mid-run parse error | Record N has invalid amount | Fails without success output; scratch cleaned or kept per policy |
| Write failure | Disk full / quota hit / injected I/O error | Error reported; temp file never treated as output |
| Corrupt spill read | Corrupt intermediate file | Fails without bogus totals; cleanup attempted |
| Cleanup failure | Block file deletion in controlled test | Cleanup error observable; primary error unmasked |
| Cancel while worker runs | `Future.cancel(true)` and verify stop | Never deletes scratch actively used by task; verifiable cancel state |
| Sink timeout | Ambiguous commit state | Ambiguous status tracked; recovery via idempotency keys |
| Run retry | Re-run after failure | No doubled revenue; stale staging never misread |
| Concurrent runs | Run A/B spill simultaneously | Isolated directories; A's cleanup spares B's files |
| Crash / restart | Kill mid-run | Reaper detects orphan via owner/lease; checkpoints intact |
| Checkpoint retention | Purge old runs | Never deletes checkpoints still needed for replay |
| Symlink / path traversal | Inject deletion target outside root | Rejected; external files untouched |
| Reference reload | Update ref mid-batch | Run uses consistent snapshot/version |
| Window late event | Arrival after trigger within lateness | State retained or handled per policy |
| Multi-resource error | Both try body and close throw | Primary retained; close error in suppressed list |
| Backpressure | Ingress > throughput | Quotas/state bounded; throttling activates cleanly |

### Useful Invariants

1. **Run isolation:** concurrent runs with identical business keys never share mutable scratch outside contract.
2. **No partial publish:** consumers never observe `COMPLETED` output before validation and commit finish.
3. **Cleanup ownership:** only resources owned by the run or delegated for release are closed/deleted.
4. **Output immutability:** once committed, outputs never mutate silently via lingering buffers/accumulators.
5. **Retry idempotency:** identical event IDs/versions never double-count when policy mandates uniqueness.
6. **Checkpoint safety:** scratch cleanup never deletes active checkpoints/savepoints.
7. **Error preservation:** primary and cleanup errors remain separately traceable.
8. **Resource bounds:** task counts, open files, disk bytes, and state stay capped or strictly alerted.
9. **No stale artifact reuse:** new attempts never consume uncommitted spill/output from prior attempts.

### Testing Cleanup Errors in Java

Simulate a failing `AutoCloseable` to verify suppressed exceptions:

```java
class FailingClose implements AutoCloseable {
    @Override
    public void close() throws Exception {
        throw new Exception("close failed");
    }
}

try {
    try (FailingClose resource = new FailingClose()) {
        throw new IllegalStateException("process failed");
    }
} catch (IllegalStateException primary) {
    if (primary.getSuppressed().length != 1) {
        throw new AssertionError("Expected cleanup error");
    }
    System.out.println(primary.getMessage()); // process failed
    System.out.println(
        primary.getSuppressed()[0].getMessage()); // close failed
}
```

This illustrates `try-with-resources` mechanics. Never substitute fake exceptions for real controlled tests of open file limits, disk quotas, network drops, and database transactions.

## 18. Design Checklist for Any New Pipeline

Before implementing or optimizing, answer:

1. **What resources are allocated?** Heap buffers, file handles, scratch, DB connections, threads, keyed state, checkpoints, outputs.
2. **Who owns each?** Run, task attempt, stream operator, coordinator, service, or framework; who may close/delete?
3. **How long does each live?** Single record, end of run, end of window lateness, post-commit, or retention policy?
4. **What happens on failure?** Body exceptions, I/O errors, invalid records, timeouts, cancellations, process crashes, node shutdowns.
5. **Can partial outputs leak?** Which staging/manifest/transaction mechanism ensures readers see only committed results?
6. **Could needed artifacts be wiped?** Checkpoints, audit logs, active references, outputs of other attempts.
7. **Are source–state–sink coordinated?** Do retries double-count? How are ambiguous commits resolved?
8. **Are resources capped?** Disk quotas, open-file limits, buffer sizes, max workers, TTL, and retry budgets.
9. **Do cleanup and orphan metrics exist?** Never treat `SUCCESS` alone as proof all handles and scratch cleared.
10. **Are failure/cancel/restart tested?** Happy-path tests alone are insufficient.

Without defined ownership and lifecycles, tacking on `finally { delete(...) }` merely papers over design flaws rather than ensuring reliable cleanup.

## 19. Applied Exercise

An invoicing platform processes 50 million `InvoiceEvent` records nightly across 20 partitions: normalizing, deduplicating, joining against a reference table, sorting by timestamp, summing by `(region, day)`, and writing reports to object storage. When RAM runs short, workers spill to files. The system supports worker retries, on-demand job cancellation, and historical backfills when reference versions change.

Incidents to resolve:

- Run A failed after creating 500 spill files; the next morning Run B misread one of Run A's files.
- An old worker timed out and a retry launched for the same logical task; both wrote to `report-part-03`.
- A cleanup script accidentally wiped checkpoints needed for recovery.
- A cancelled task kept pushing records to a remote sink after interruption.
- Each job crash shrank free disk space despite the report never succeeding.

Tasks:

1. Draw the lifecycle diagram `NEW → ACQUIRE → PROCESS → VALIDATE → COMMIT → CLEANUP`, adding `FAILED/CANCELLED` branches and specifying when rollback applies.
2. Build an ownership table for input files, spill files, buffers, connections, thread pools, checkpoints, reference snapshots, and outputs, stating who may close/delete each.
3. Design a `runId/attemptId/workerId` scratch path layout and collision-free file naming; explain why wiping the job root is unsafe.
4. Write a Java `AutoCloseable` class managing its own temp files, scoped with `try-with-resources`, preserving cleanup exceptions per contract.
5. Design multi-part publishing using manifests/versions so consumers never see incomplete reports; contrast with single-file atomic move.
6. Specify interrupt/timeout handling: where workers stop, how the coordinator selects the winning attempt to commit, and how stale retries are fenced out.
7. Design an orphan reaper with leases/heartbeats, owner statuses, grace periods, quotas, and safeguards for checkpoints and official outputs.
8. Estimate peak scratch across `R` concurrent runs and `A` overlapping attempts of one logical task; list metrics verifying bounds.
9. Write at least ten test cases covering success, parse error, disk full, close error, interrupted worker, concurrent retry, crash/restart, replay, symlink/path injection, and checkpoint retention.
10. Explain why `try-with-resources`, `Files.delete`, `GC`, `rollback`, and `exactly-once` are not interchangeable.

**Completion criteria:** for every resource and artifact, a reader can tell **who creates it, who uses it, who closes/deletes it, when outputs become visible, and what happens on failures before or after commit**.

## Key Takeaways

**Resource management is part of the data processing contract, not an afterthought `finally` block.** In Java, use `try-with-resources` for closeable handles, isolate scratch per run, emit immutable snapshots, and publish results only after validation and commit. On error or cancellation, preserve root errors, clean only owned resources, and never delete checkpoints or committed outputs.

In batch, watch spill files, connections, and staging; in streaming, watch keyed/window state, watermarks, TTLs, backpressure, and checkpoints; in distributed systems, enforce `runId/attemptId`, fencing, manifests, safe retries, and orphan reapers. **Reliable cleanup must hold across happy paths, failures, cancellations, and restarts—without destroying data required for recovery or verification.**
