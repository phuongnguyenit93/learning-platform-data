# Resource and Temporary Data Cleanup After Cancellation or Failure

## 1. Why Cleanup Is Part of Data Correctness

In the **DATA_PROCESSING** module, pipelines read from Java Collections, files, queries, or event streams, then normalize, filter, transform, group, join, and aggregate using Java Collections/Stream API across batch, streaming, and distributed execution. Beyond business records, pipelines hold **live resources**: open streams, file handles, JDBC connections, thread pools, network requests, buffers, caches, keyed/window state, transactions, and temporary files for shuffling or staging outputs.

When a task **finishes**, **fails**, **is cancelled**, **times out**, or **loses ownership during a rebalance**, unneeded resources must close and invalid temporary data must be handled safely. Without proper cleanup, systems can:

- Exhaust file descriptors, connections, or threads so post-failure jobs cannot run.
- Leave queues and direct buffers pinning RAM, causing GC pressure or OOMs.
- Fill disks or object storage with leftover staging/shuffle/spill files.
- Hold database transactions or row locks open, stalling other workers.
- Keep firing external requests after user cancellation or lease expiry.
- Accidentally expose incomplete outputs or delete committed outputs.
- Double-count on retries/backfills by confusing temporary attempts with official outputs.
- Leak sensitive records via unguarded temp files, debug dumps, or logs.

**Proper cleanup is not simply "delete everything in finally".** You must determine *who owns each resource, the current commit state, what recovery still needs, and who is authorized to delete*. In particular, a durably committed output may need to be preserved to avoid data loss even if the worker was cancelled immediately afterward.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **cancel**, **failure**, **timeout**, **shutdown**, **rebalance**, **rollback**, and **recovery**.
2. Design lifecycles and ownership rules for streams, connections, executors, temp files, checkpoints, outputs, and state.
3. Use Java 17 `try-with-resources`, `AutoCloseable`, `finally`, `Files.deleteIfExists`, and interruption correctly.
4. Clean up temporary results without deleting committed data, even across failures/crashes between staging and publishing.
5. Roll back JDBC transactions and handle rollback/close failures without masking primary errors.
6. Design time-bounded cancellation with blocking I/O, async tasks, backpressure, and bounded queues.
7. Handle stale workers, job attempts, file/object-storage orphans, Kafka checkpoints, state TTLs, and shuffle cleanup in distributed systems.
8. Measure, fault-inject, and reconcile cleanup to guarantee zero data loss or duplication across retries.

## 2. Five Terminal States to Distinguish

| Situation | Characteristics | Appropriate Cleanup Action |
| --- | --- | --- |
| **SUCCESS** | Results confirmed per contract | Close resources; delete *unreferenced* staging, keep committed output |
| **FAILED** | Parse, transform, I/O, or sink error | Stop new side effects; roll back uncommitted work; preserve diagnostics and needed replay state |
| **CANCELLED** | User/coordinator requested stop | Signal cancellation, let cooperative tasks stop, close resources, settle partial work per policy |
| **TIMED_OUT** | Wait deadline expired; operation status may be unknown | Best-effort cancel/interrupt; mark `IN_DOUBT` if external commit uncertain; reconcile |
| **REVOKED/LOST_LEASE** | Worker lost partition/key ownership | Stop committing, fence stale writer, hand off state/checkpoints, and clean old-attempt resources |

There are also **process crashes, node losses, `kill -9`, and power outages**: `finally`, shutdown hooks, and `close()` **may never run at all**. Hence cleanup must never rely solely on the dying worker; run an independent recovery scanner / garbage collector governed by leases, metadata, and retention.

### 2.1. Cancellation Differs from Data Errors

- A schema-invalid record can route to quarantine while the pipeline continues.
- An operator-initiated cancel must halt running work cleanly and deterministically.
- A retryable database timeout needs rollback/retry or reconciliation—never delete operation traces simply because it timed out.
- An assertion bug or checksum mismatch may require preserving staging for investigation rather than wiping it automatically.

**Never confuse "received cancel request" with "all tasks actually stopped".** Async requests may still run server-side, JVM threads may ignore interruption, and stale writers can continue without fencing.

## 3. Two-Phase Lifecycle: Quiesce Before Reclaiming Resources

A cleanup plan typically runs in two phases:

1. **Quiesce / stop admission:** stop accepting new inputs; dispatch cancellation tokens; stop scheduling retries; lower/lock outstanding demand; pause source fetches if possible.
2. **Drain or abort:** wait boundedly for in-flight operations to finish per contract, or abort; settle commit statuses; then close handles, release buffers, and handle staging.

~~~mermaid
flowchart TD
    A["Task RUNNING"] --> B{"Finish / fail / cancel / revoke?"}
    B --> C["Stop intake + notify downstream"]
    C --> D{"Drained within deadline?"}
    D -->|Yes| E["Finish/confirm in-flight durable effects"]
    D -->|No| F["Best-effort abort/cancel; mark uncertain"]
    E --> G["Record commit/checkpoint decision"]
    F --> G
    G --> H["Close owned handles + stop executors"]
    H --> I{"Staging referenced by output commit?"}
    I -->|Yes| J["Keep committed artifacts"]
    I -->|No, safe to delete| K["Cleanup attempt-only staging"]
    J --> L["Report + reconcile metrics"]
    K --> L
~~~

If `D` cannot determine outcome due to lost connectivity, never guess "unwritten" and fire a new side effect. Keep state **`UNKNOWN/IN_DOUBT`** and reconcile/retry idempotently per contract.

### 3.1. Drain vs. Abort Trade-Offs

- **Graceful drain:** good for completing already-accepted writes, though slow sinks can prolong shutdown.
- **Abort:** frees resources rapidly, yet safe only when rollbacks or replay/idempotency exist; already-dispatched provider requests may not cancel.
- **Hard kill:** necessary for hung workers, yet demands external orphan scanning and sink fencing.

Timeouts need **finite deadlines**, never unbounded `awaitTermination()`. Apply deadlines per request, stage, or job, leaving room for flushes, rollbacks, and status reporting.

## 4. Resource and Temporary Data Ownership Matrix

| Resource | Who Creates / Owns It? | When to Close / Clean Up? | Risk If Mishandled |
| --- | --- | --- | --- |
| `InputStream`, `Reader`, `Files.lines` stream | Reading stage | After stage, cancel, or failure | Leaked file descriptors |
| JDBC `Connection`, `Statement`, `ResultSet` | Creating/borrowing transaction/stage | Close within scope; roll back if uncommitted | Exhausted pool, DB locks held |
| HTTP response body/socket | Client task | Read/close body, cancel per API | Exhausted connections, buffer leaks |
| Executor/thread/queue | Creating component | Stop intake, drain/abort, then shut down | Zombie tasks running post-cancel |
| Temporary file/dir | Specifically ID'd job attempt | Unreferenced and past safety horizon | Deleting another worker's data |
| Shuffle/spill files | Framework task/stage | After consumers finish or safe retry checkpoint | Missing replay inputs or disk full |
| Keyed/window state | Operator/key-group + checkpoint | Per watermark/TTL + recovery protocol | Lost correction/replay state |
| Checkpoint/savepoint | Engine/coordinator | Per retention and restore horizon | Lost recoverability |
| Published report/manifest | Output commit protocol | Retain per version/retention | Lost published results |
| Outbox/inbox/dedup ledger | Transaction/side-effect service | Per replay/idempotency horizon, not task timeout | Double charges / duplicate effects |
| Sensitive temp files/caches | Permissioned stage | Scope end + security retention | PII/secret leaks |

**Ownership rule:** only the component owning an artifact—or a garbage collector authorized via valid manifests/leases—may delete it. Never let one worker wipe shared output directories, shared checkpoints, or shared caches still used by peers.

### 4.1. Resource Ownership Should Be Explicit in Code

Every resource belongs to a clear scope: **request**, **record**, **batch**, **partition task**, **worker**, **job**, or **cluster**. Never close a shared application `DataSource` when finishing a single task `Connection`. Conversely, if a task creates its own `ExecutorService`, that task owns shutting it down.

### 4.2. Separate Ephemeral Data from Durable Recovery Data

`temp` can mean distinct things:

- **Ephemeral scratch:** safe to discard on task death because it recomputes from source.
- **Staging output:** delete only after confirming no manifest/version references it.
- **Checkpoint snapshot:** critical recovery data—never delete during ordinary task cleanup.
- **Outbox intent:** proof of an owed side effect—not trash just because the worker cancelled.
- **Diagnostics/quarantine:** governed by dedicated retention and ACLs—never auto-delete just because "task failed".

Name and tag artifacts distinctly from creation so garbage collectors know what must survive.

## 5. Java 17: try-with-resources and AutoCloseable

`try-with-resources` is the standard mechanism for closing `AutoCloseable`/`Closeable` resources. It closes successfully opened resources upon leaving scope (normally or via exception) in reverse declaration order.

~~~java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlank(Path source) throws Exception {
    try (BufferedReader reader =
            Files.newBufferedReader(
                source, StandardCharsets.UTF_8)) {

        return reader.lines()
            .filter(line -> !line.isBlank())
            .count();
    }
    // reader closes even if stream operations throw.
}
~~~

This is an **illustrative method**, not a standalone program. `BufferedReader.lines()` returns a Stream backed by `reader`; the true handle owner here is `reader`, closed by `try-with-resources`.

### 5.1. I/O-Backed Streams Must Be Closed

Collection-backed Java `Stream`s normally own no I/O handles, yet `Files.lines` and `Files.walk` hold open file/directory descriptors:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path source) throws Exception {
    try (Stream<String> lines =
            Files.lines(source, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
~~~

Do not call `Files.lines(path).toList()` and forget to close the stream; for large inputs, `toList()` also **materializes the entire file**, spiking memory. Stream pipelines are **lazy**, so I/O errors surface during terminal operations and handles must remain open throughout consumption.

### 5.2. Closing a Stream Does Not Roll Back Side Effects

A stream doing:

~~~java
events.stream().forEach(event -> remoteApi.send(event));
~~~

never rolls back completed calls if `send` fails midway. `forEach` creates no checkpoints or idempotency; `parallelStream()` also completes side effects out of order. Keep `map/filter/reduce` pure wherever possible, isolating external effects inside stages with explicit commit, retry, and cleanup contracts.

## 6. Never Mask the Primary Error with Cleanup Errors

Suppose file processing throws an exception, and then `close()` also fails. Writing a careless `finally { resource.close(); }` lets the cleanup exception overwrite the original failure. `try-with-resources` preserves the **primary exception** and attaches close exceptions as **suppressed exceptions**.

~~~java
try (AutoCloseable resource = openResource()) {
    process(resource);             // May throw primary failure.
} catch (Exception failure) {
    logFailure(failure);           // Includes suppressed failures.
    for (Throwable suppressed : failure.getSuppressed()) {
        logFailure(suppressed);
    }
    throw failure;
}
~~~

This is Java pseudocode with hypothetical `openResource`, `process`, and `logFailure`. In production, never ignore suppressed exceptions: cleanup failures reveal leaked handles or failed rollbacks even while keeping the original cause primary.

### 6.1. Cleanup Should Be Idempotent, Best-Effort, and Reported

- Whether calling `close()` twice is safe depends on the API; custom resources should document clear semantics.
- `Files.deleteIfExists` avoids errors when a file is gone, yet does not prove it was **the right file to delete**.
- If closing a resource fails, never silently report full cleanup success; emit metrics and attach suppressed errors where possible.
- If a rollback failure leaves a transaction uncertain, mark the effect/connection **`IN_DOUBT`** rather than pretending abort succeeded.
- During exception handling, avoid firing extra non-idempotent side effects like un-deduplicated alert emails.

### 6.2. Never Catch Throwable and Blindly Continue

`OutOfMemoryError`, `ThreadDeath`, and serious JVM errors must never be handled like ordinary validation errors. A `catch(Throwable t)` swallowing everything and continuing corrupts state and sinks. Catch scoped API exceptions, run simple cleanup, and let supervisors decide restarts.

## 7. Cancellation Tokens and Thread.interrupt in Java

`Thread.interrupt()` is a **cooperative stop request**, not a forced thread kill. Blocking APIs may respond with `InterruptedException`; some I/O channels have separate cancellation hooks; CPU loops must poll the cancellation flag themselves.

### 7.1. Finite Processing Loops and Checkpoints

~~~java
import java.util.List;

static void processAll(List<String> records)
        throws InterruptedException {
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Cancelled before next record");
        }
        // Process one record per transaction contract.
        processOne(record);
    }
}
~~~

`processOne` is a placeholder method. If a record just dispatched an async request right before interruption, never assume the external call cancelled. Persist intent and resolve effect status.

### 7.2. Handling InterruptedException Properly

~~~java
try {
    queue.take();          // BlockingQueue can be interrupted.
} catch (InterruptedException cancelled) {
    Thread.currentThread().interrupt(); // Restore interrupt flag.
    // Stop taking work; let caller clean up / roll back.
    return;
}
~~~

Assumes `queue` is in scope. Throwing `InterruptedException` clears the thread's interrupt flag; **restore** it whenever the method does not propagate the exception up. Never catch and `continue` an infinite loop or workers become unkillable.

If a method declares `throws InterruptedException`, **propagate it directly** instead of manually restoring and swallowing at that layer.

### 7.3. CompletableFuture.cancel Is Not a Rollback

`CompletableFuture.cancel(true)` marks the future cancelled, yet does not guarantee underlying HTTP calls or tasks physically interrupt or cancel; behavior depends on the executor/client. For side effects, cancellation **stops orchestration**, while dispatched request status must still be verified via APIs/idempotency.

### 7.4. Cancellation Can Originate from Many Sources

- User cancels job.
- Coordinator aborts on deadline.
- Container shutdown or deployment rollout.
- Kafka partition revocation/rebalance.
- Parent task fails, invalidating child tasks.
- Circuit breaker/throttling demands pause or abort.

All should flow through a unified lifecycle while preserving distinct **reason codes** so metrics and retry policies do not blur: `USER_CANCELLED`, `DEADLINE_EXCEEDED`, `OWNER_REVOKED`, `PROCESS_FAILED`, `RESOURCE_EXHAUSTED`.

## 8. Shutting Down Executors, Queues, and In-Flight Tasks

An `ExecutorService` created by a component must shut down with its lifecycle. `shutdown()` stops new submissions while letting queued tasks run; `shutdownNow()` attempts to interrupt active tasks and returns unstarted ones, **never guaranteeing** active tasks halted or external side effects rolled back.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopOwnedExecutor(ExecutorService executor) {
    executor.shutdown();
    boolean interrupted = false;
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                // Alert supervisor: tasks may still be running.
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        interrupted = true;
        executor.shutdownNow();
    } finally {
        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Never treat `shutdownNow()` as proof that "every operation cancelled". Enforce **request timeouts**, **connection timeouts**, retry budgets, cancellation tokens, **fencing**, and pending-operation tracking for reconciliation.

### 8.1. Do Not Lose Work Inside Bounded Queues

If a producer commits a source offset right after pushing events into an in-memory queue and then cancels, draining/dropping the queue loses uncommitted records. For at-least-once, tie source checkpoints to **durable downstream effects/side outputs**, or back queues durably with progress protocols.

In a backpressured pipeline, cancellation requires:

1. Stop requesting/reading new source items.
2. Choose drain vs. abort for buffered records.
3. Settle in-flight write statuses.
4. Release permits/buffers exactly once.
5. Commit source progress **only up to the contiguous safe frontier** per partition.
6. Keep uncommitted records replayable.

### 8.2. Zombie Workers After Cancellation

An interrupted worker may still have an old DB request running, committing after a new worker already restored a checkpoint. Stateful distributed systems require **owner generations/fencing tokens** or conditional version updates to stop stale writes; dropping old objects in JVM memory cannot stop requests already executing on remote servers.

## 9. Distributed Batch: Attempts, Retries, and Final Manifests

A distributed batch splits inputs into three logical partitions. If an attempt fails, the coordinator can rerun just that partition:

~~~text
run-42:
  p0 attempt-1 -> COMMITTED
  p1 attempt-1 -> FAILED after partial output
  p1 attempt-2 -> COMMITTED
  p2 attempt-1 -> COMMITTED
~~~

Final output **must never** include half of p1 attempt-1 or merge two attempts as two separate logical partitions. Example manifest:

~~~json
{
  "runId": "run-42",
  "inputSnapshotId": "payments-s42",
  "partitionPlanVersion": "hash-v3",
  "outputVersion": 1,
  "files": [
    {"partitionId": 0, "attemptId": 1, "path": "p0/a1/file"},
    {"partitionId": 1, "attemptId": 2, "path": "p1/a2/file"},
    {"partitionId": 2, "attemptId": 1, "path": "p2/a1/file"}
  ]
}
~~~

### 9.1. Commit/Cleanup by Logical Identity

1. Each attempt writes to its own attempt-scoped staging namespace.
2. Seal output with checksum, row count, input snapshot ID, and plan version.
3. Coordinator selects **one winner** per logical partition.
4. Publish manifest only once all required partitions finish and reconcile.
5. Non-winning attempts become `ORPHAN_CANDIDATE`, not deleted immediately.
6. GC deletes once unreferenced by any manifest/checkpoint and past recovery horizon.

A task timing out **after output commit** may not realize its output published. Check commit markers/versions before deleting—never rely solely on the exception.

### 9.2. Keep Source Snapshots for Replay

If input files or DB snapshots mutate between attempt-1 and attempt-2, the same checkpoint can yield different outputs. Pin source versions/checksums/ranges. When splitting CSVs, never slice across quoted newlines or multibyte UTF-8 characters; arbitrary byte offsets do not automatically align with record boundaries.

### 9.3. Intermediates Reused by Downstream Retries

External sort spills, shuffle files, or cached joins may still be needed by downstream retries after the producer exits. Deleting intermediates the instant the producer finishes breaks downstream replayability. Tie cleanup to **DAG dependencies, stage completion, and recompute guarantees**, not just `.tmp` suffixes.

### 9.4. Published Versions Stay Retained per Report Policy

Even after worker p1 attempt-2 exits, file `p1/a2` must stay intact while the final manifest references it. Purging old report versions is a separate retention/version lifecycle, never an immediate task cleanup step.

## 10. Streaming: Source Offsets, State, and Cooperative Cancellation

A streaming pipeline reads Kafka, deduplicates by `eventId`, updates keyed/window state, writes to a sink, and checkpoints the source:

~~~text
Kafka input
  -> validate / normalize
  -> dedup / keyed window aggregate
  -> sink durable commit
  -> source offset + state checkpoint
~~~

### 10.1. RAM Queues Are Not Durable Progress

If a consumer reads offsets 100, 101, 102 into RAM, commits offset 102, and then gets cancelled, losing the queue drops uncommitted records on restart. Systems must:

- Stop intake before draining/aborting.
- Track committed effects vs. pending records.
- Commit source progress only to **the contiguous safe position** per source partition.
- Replay unconfirmed records.
- Use idempotency to prevent duplicates when the sink committed prior to checkpointing.

### 10.2. Out-of-Order Offset Completions

~~~text
offset 100 -> sink COMMITTED
offset 101 -> sink PENDING
offset 102 -> sink COMMITTED
~~~

Never checkpoint as though 101 finished merely because 102 did. Parallel execution requires a per-partition contiguous committed frontier, never a task-wide `maxCompletedOffset`.

### 10.3. Keyed State Belongs to the Logical Task, Not One JVM's Lifetime

Keyed/window state, dedup state, and timers must survive rebalances and restores per checkpoint policy. A cancelled worker has no authority to delete shared checkpoints/changelogs or state needed by the next owner. TTLs must follow event-time watermarks, grace periods, and business replay/correction horizons.

### 10.4. Late Events and Side Outputs

When windows close on watermark, aggregate state can be reclaimed per policy, while audits, too-late side outputs, or correction ledgers may need longer retention. Purging dedup ledgers before the replay horizon allows late replays to duplicate side effects.

### 10.5. Kafka Pauses and Backlogs

Pausing/revoking consumers does not stop producers from writing to brokers. Monitor consumer lag and retention headroom; on rebalance, old owners stop committing revoked partitions, close scoped handles, and let new owners restore state. Async callbacks from old owners require fencing/conditional version guards.

## 11. Shuffle, Sort Spills, and Caches in Distributed Execution

Grouping, joining, sorting, and repartitioning can spill intermediate data to disk or object storage:

| Artifact | When Created | Cleanup Condition |
| --- | --- | --- |
| Shuffle output | After map/repartition | Consumers finished or guaranteed recompute exists |
| External sort spill | When RAM is insufficient | Merge/commit complete, no remaining retry references |
| Broadcast dimension | Worker-cached reference snapshot | No tasks reference it and snapshot retention expired |
| Keyed-state checkpoint | Engine snapshot | Per restore/savepoint retention policy |
| Network buffers | In-flight exchange | Transport cleanly stopped/closed |
| Partition mapping manifest | Key/range splits | No active attempts/checkpoints need that plan |
| Quarantine/late data | Data errors or past cutoff | Per audit and repair SLAs |

### 11.1. Producer Completion Does Not Authorize Deleting Shuffle Files

A downstream task can crash halfway through reading shuffle outputs and retry. If the producer deletes intermediates immediately upon its own success, downstream loses its input. Retain shuffle data until stage completion or upstream recompute guarantees apply under an explicit contract.

### 11.2. State Skew and Disk Pressure

A hot key or high-fanout join can explode spill files. Never delete active files arbitrarily mid-stage just to free disk; apply quotas, backpressure, proper partitioning/salting, fanout limits, and metrics.

### 11.3. When a Worker Dies on a Node

Old worker local scratch may disappear or linger orphaned on that node, while shared storage remains usable by a new owner. The coordinator decides **reuse, recompute, or GC** based on references/leases. Never delete shared artifacts merely because the old owner hostname went down.

## 12. JDBC: Rollbacks and Returning Connections to the Pool

A batch can open a transaction, insert several rows, and fail mid-way. Cleanup must handle **transactions** and **handles** distinctly. Calling `Connection.close()` is required, yet never substitutes for explicit commit/rollback decisions.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

// Illustrative: source already validated before this stage.
record Payment(String id, String account, long cents) {}

static void persist(
        DataSource source, List<Payment> rows) throws Exception {

    try (Connection connection = source.getConnection()) {
        connection.setAutoCommit(false);
        try {
            try (PreparedStatement insert =
                    connection.prepareStatement(
                        "INSERT INTO payment_ledger " +
                        "(event_id, account, cents) VALUES (?, ?, ?)")) {
                for (Payment p : rows) {
                    insert.setString(1, p.id());
                    insert.setString(2, p.account());
                    insert.setLong(3, p.cents());
                    insert.executeUpdate();
                }
            }
            connection.commit();
        } catch (Exception failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

This illustrates transaction boundaries rather than a standalone program. The ledger table needs proper schema and unique constraints, and inputs require validation and duplicate handling. Never assume this code alone achieves exactly-once across replays.

### 12.1. Ambiguous Commits

If `connection.commit()` times out due to lost response, the DB **may already have committed** server-side. Calling `rollback()` does not prove the prior commit reverted. Query by event/effect ID or transaction marker; keep status `IN_DOUBT` until verified. Never mint a fresh ID to "retry safely".

### 12.2. DB Rollback Does Not Undo External Side Effects

~~~text
BEGIN DB TRANSACTION
  -> UPDATE account balance
  -> HTTP sendEmail() SUCCESS
  -> DB ROLLBACK
~~~

The email already went out despite DB rollback. For external effects, use transactional outboxes, idempotent endpoints, or contracted reconciliation. Never call non-transactional external APIs inside a DB transaction expecting rollback to revert them.

### 12.3. Connections, Statements, ResultSets, and Timeouts

- Close every handle in its proper scope; return connections to the pool rather than closing the shared `DataSource` on single-task cancellation.
- Never hold transactions open across long backoffs/sleeps; locks stall other workers.
- Some drivers support `Statement.cancel()` or query timeouts, yet real I/O cancellation depends on driver/server behavior; verify transaction outcomes.
- Damaged connections must not re-enter pools as healthy; pools should validate/evict per contract.
- Even when source checkpoints have not committed, external DB transactions may have; rely on idempotency for safe retries.

## 13. Temporary Files: Stage First, Publish Later

Batch outputs should distinguish:

1. **Staging file** scoped to one attempt, invisible to readers.
2. **Immutable attempt output** once written and verified.
3. **Final manifest** identifying which attempt won for each logical partition.
4. **Current pointer/version** read by consumers.

~~~mermaid
flowchart TD
    A["Input snapshot + task attempt"] --> B["Write attempt-scoped staging"]
    B --> C{"All rows written and validated?"}
    C -->|No| D["Close + mark aborted"]
    C -->|Yes| E["Seal immutable attempt output"]
    E --> F{"Commit manifest selected this attempt?"}
    F -->|Yes| G["Publish versioned manifest"]
    F -->|No| H["Orphan candidate"]
    D --> I["Safe cleanup only owned artifacts"]
    H --> I
    G --> J["Keep published outputs"]
~~~

Closing a writer completes only the API write—it **does not prove outputs are published**. Atomic renames alone also do not guarantee power-loss durability; fsyncing files/directories or object-store commit protocols may be required.

### 13.1. Java 17: Staging and Cleanup on Failure

Standalone example writing CSV-like lines to an attempt-specific path inside a program-managed directory. If the filesystem lacks atomic moves, it fails rather than pretending a non-atomic fallback is safe.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.Objects;

public class TempReportExample {

    static Path stageAttempt(
            Path attemptTarget, List<String> lines)
            throws Exception {

        Objects.requireNonNull(attemptTarget);
        Objects.requireNonNull(lines);
        Path parent = Objects.requireNonNull(
            attemptTarget.getParent(), "target parent");

        if (!Files.isDirectory(parent)) {
            throw new IOException("Missing staging directory");
        }
        if (Files.exists(attemptTarget)) {
            throw new IOException("Attempt path already exists");
        }

        Path temp =
            Files.createTempFile(parent, ".stage-", ".tmp");

        try {
            try (BufferedWriter writer =
                    Files.newBufferedWriter(
                        temp, StandardCharsets.UTF_8)) {
                for (String line : lines) {
                    if (Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException(
                            "Cancelled during staging");
                    }
                    writer.write(
                        Objects.requireNonNull(line));
                    writer.newLine();
                }
            }

            Files.move(
                temp, attemptTarget,
                StandardCopyOption.ATOMIC_MOVE);

            // Manifest/current pointer not yet published.
            return attemptTarget;

        } catch (Exception failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    public static void main(String[] args)
            throws Exception {

        Path directory =
            Files.createTempDirectory("dp-demo-");
        Path target = directory.resolve(
            "run42-p0-attempt1.csv");

        try {
            Path staged = stageAttempt(
                target,
                List.of("eventId,amount",
                        "e1,10.00", "e2,5.00"));
            System.out.println(Files.readString(staged));
        } finally {
            // Clean only unpublished demo-owned artifacts.
            Files.deleteIfExists(target);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

### 13.2. Limitations of the Example

- `attemptTarget` must be exclusive to the attempt; never let multiple workers write to the same target.
- `Files.exists` before `Files.move` **is not an atomic uniqueness guard**. With `ATOMIC_MOVE`, overwrite behavior if the target exists varies by OS/implementation; production needs exclusive namespaces/ownership or real conditional commits.
- When atomic move is unsupported, the code throws and deletes `temp` rather than promising atomic publication across arbitrary filesystems/object stores.
- No `fsync`, so power-loss durability is unproven; outputs publish only in a separate manifest step.
- In `main`, the output gets deleted because the demo owns the whole temp directory and never published. Production workers **must never** delete artifacts referenced by an active manifest.
- On JVM hard kills, `catch`/`finally` may not execute and staging becomes orphaned, requiring external cleanup.
- Lines are plain sample rows, not a general CSV encoder handling quotes/embedded newlines.

### 13.3. Committed Side Effects Are Not "Temporary Data"

If the source checkpoint did not commit yet the output report published, guard replays with idempotent outputs/versioning. Never delete committed outputs as "cleanup" assuming retries will always rebuild identical data.

## 14. Safety Checks Before Deleting Temporary Data

A cleanup job may delete an artifact only with sufficient evidence:

- The artifact belongs to the exact **run/attempt/owner generation** or authorized GC scope.
- No active manifest, checkpoint, or state snapshot references it.
- No active lease is reading/writing it; stale writers were fenced if necessary.
- Grace/retention periods for recovery, audits, and debugging have elapsed.
- Paths validate strictly inside approved roots, avoiding symlinks or unexpected path traversals.
- Deletions log reasons, versions, outcomes, and retry metrics.
- Deletion failures back off and enter `CLEANUP_PENDING` rather than falsely succeeding.
- Orphan detection does not rely on a single directory listing while concurrent writers operate.

### 14.1. Never Delete Shared Roots in Finally

Broken ownership example:

~~~java
finally {
    deleteRecursively(sharedOutputRoot);
}
~~~

This is hypothetical broken code—never write it. A failing worker would wipe published outputs or peers' temporary files. Use **attempt-scoped staging paths**, delete only confirmed unreferenced artifacts, and clean shared roots via metadata-backed garbage collectors.

### 14.2. Event-Derived Paths Are Untrustworthy

Never let `tenantId` or event-supplied strings directly choose paths to delete. `Path.normalize()` only tidies syntax without stopping symlink races. On local filesystems, resolve against trusted configured roots, validate real paths, avoid following unintended symlinks, enforce least privilege, and verify before deleting.

### 14.3. Deleting a File Does Not Purge Every Copy

Sensitive temp files can linger in OS caches, snapshots, backups, or object-store versions. Follow infrastructure retention, encryption, ACL, and deletion policies. Never embed tokens/secrets or raw PII in filenames, metric labels, or error logs.

### 14.4. Idempotent Deletion Resumable Across Crashes

`Files.deleteIfExists` makes retrying already-deleted files safe without verifying ownership. Across many objects, maintain a cleanup journal with `artifactId`, `ownerGeneration`, `retentionDeadline`, `deletionAttempts`, and `result` to resume after failures while tracking orphan age/bytes metrics.

## 15. Rebalances, Stale Workers, and Fencing

A distributed race:

~~~text
t0  Worker-A owns partition P, state revision=7
t1  A's lease expires; coordinator reassigns P to B
t2  B restores checkpoint and writes revision=8
t3  A wakes from long pause, tries writing revision=7
~~~

A's request may still execute on an external server despite A being cancelled. If the sink accepts unconditional writes, stale revision 7 overwrites revision 8.

### 15.1. Safeguards Do Not Replace Each Other

| Safeguard | Protects Against | Does Not Automatically Protect |
| --- | --- | --- |
| Cancellation token | Cooperative worker shutdown | Requests already on server |
| Executor shutdown | New submissions and interrupts active tasks | Unresponsive remote commits/I/O |
| Lease/generation | Identifies current owner | Sinks that don't check owner generation |
| Fencing token | Sink rejects stale owners | Logic bugs inside new owner |
| Revision guard | Stale revision overwriting newer state | Duplicate effects on same revision |
| Idempotency ledger | Repeating same logical side effect | Business policy correctness |
| Checkpoint | Restores state and source progress | External effects outside protocol |

Fencing/version guards must be **checked atomically at the sink**, not merely in worker RAM.

### 15.2. Reference Handoff

1. Mark old owner `REVOKED`; stop intake.
2. Determine safe source frontier and in-flight effect statuses.
3. Coordinator bumps generation; sink rejects stale writes.
4. Snapshot/restore state, timers, and dedup metadata per framework.
5. New owner resumes from source checkpoint; idempotency prevents replay double-applies.
6. Old owner closes handles and cleans local scratch **only when disposable**.
7. Reconcile output versions, counts, offsets, and artifact cleanup.

Hard-killing the old owner does not replace fencing. Requests sent prior to the kill can still land externally after the new owner takes over.

## 16. Timeouts, Retries, and Uncertain External Effects

Timeouts can hit **after** a database or payment API committed. Assuming "timeout means unwritten" is wrong; wiping operation intent and retrying with a new ID causes double effects.

~~~text
Worker                             Provider
  | ---- charge(effectId=K) ------> |
  |                                 | COMMIT charge
  | <------ ACK lost / timeout -----X
  |
  | STATUS = IN_DOUBT
~~~

### 16.1. Post-Timeout Procedure

1. Keep effect ID, source reference, and request fingerprint stable.
2. On timeout, query status by effect ID or transaction reference if supported.
3. If committed with matching payload, mark `CONFIRMED`.
4. If uncommitted and the API guarantees idempotent retries, retry with **the exact same ID** and backoff/jitter.
5. If unverifiable, hold `IN_DOUBT` with owner/SLA for reconciliation.
6. Never checkpoint the source as if mandatory business effects finished.
7. Clean intents/outboxes/ledgers only after replay/retention/audit policies expire.

### 16.2. Emails/SMS Do Not Auto-Roll Back

After sending an email whose ACK got lost, cancelling never unsends it. Without provider idempotency/status APIs, disclose the trade-off (possible duplicate vs. possible drop) or adopt a suitable protocol/provider. Never promise exactly-once notifications just because tasks checkpoint or run `finally`.

### 16.3. Avoid Retry Storms

Thousands of tasks timing out and retrying instantly push sinks deeper into overload. Use bounded retry queues, retry budgets, exponential backoff with jitter, and separate transient errors from poison records. Cleanup should survive failures without triggering another overload wave.

## 17. Garbage Collectors for Orphan Artifacts After Crashes

When processes are killed or power fails, Java `finally` never runs. An independent orphan garbage collector must distinguish published artifacts from leftover staging.

### 17.1. Artifact Lifecycle

~~~text
WRITING -> SEALED -> COMMITTED -> RETAINED
   |         |
   v         v
ABORTED   ORPHAN_CANDIDATE
    \       /
   CLEANUP_PENDING -> DELETED
~~~

`ORPHAN_CANDIDATE` is only a candidate, not proof of deletability. The artifact might belong to a validly paused job, an older rollback checkpoint, or an output awaiting manifest publication.

### 17.2. Illustrative Metadata

~~~json
{
  "artifactId": "run42-p1-a1-stage03",
  "runId": "run-42",
  "partitionId": 1,
  "attemptId": 1,
  "ownerGeneration": 7,
  "state": "ORPHAN_CANDIDATE",
  "createdAt": "2026-11-29T09:00:00Z",
  "retentionDeadline": "2026-11-30T09:00:00Z",
  "referencedByActiveManifest": false
}
~~~

A bare `referencedByActiveManifest=false` field without synchronization can be stale. The GC must check authoritative metadata/manifests and use conditional/version-guarded deletes where storage supports them.

### 17.3. Evidence-Based GC Algorithm

~~~text
for each cleanup_candidate:
    verify approved staging root / run / owner
    verify old writer lease expired and generation fenced
    verify no active manifest or checkpoint reference
    verify recovery/audit/rollback retention passed
    acquire cleanup lease if supported
    delete with version guard when supported
    record success or retryable failure
~~~

Never rely solely on a single object-store listing amid concurrent writers. On deletion failures, persist `CLEANUP_PENDING`, backlog age, and attempt count to retry safely.

### 17.4. Never Let GC Delete Rollback Data

Active report v2 may need v1 for rollbacks; older checkpoints may be picked by supervisors after bad deployments. Retention rules must specify kept version counts, horizons, and deletion rules. Never apply one uniform file-age rule across staging, checkpoints, ledgers, and published reports.

### 17.5. GC Must Never "Fix" Business Effects

GC never deletes payment ledgers, drops quarantine backlogs, acks source offsets, or refunds transactions just to tidy up. Those belong to audited, authorized business/reconciliation workflows.

## 18. Cleanup and Sensitive Data Protection

Staging files may hold raw payment events, user IDs, tokens, or PII. Cleanup must obey security policies:

- Restrict filesystem/object-store ACLs by attempt and GC identity.
- Encrypt spill/shuffle/temp objects where required.
- Omit secrets and PII from filenames, metric labels, and error logs.
- Keep retention short enough without breaking recovery/audit horizons.
- Define ACLs and lifecycles for quarantine/diagnostic snapshots.
- Account for backups, caches, object versions, and snapshots; local unlink does not erase all copies.
- Follow verifiable deletion lifecycles for compliance rather than assuming `deleteIfExists` suffices.

### 18.1. Retain Minimal Diagnostics

If cleanup wipes every stack trace, effect ID, checksum, checkpoint reference, and metadata, incidents become untraceable. Retain **minimal, permissioned, retention-bound diagnostic metadata** without keeping raw sensitive payloads unnecessarily.

### 18.2. Balance Privacy and Correctness

If source retention nears expiry, durable outputs do not exist yet, and temporary replay data gets purged, data is lost. Balance source retention, encryption, access control, and recovery horizons instead of blindly optimizing storage or deleting early.

## 19. Observing Cleanup and Reconciling Correctness

Calling `close()` or `deleteIfExists()` does not prove cleanup succeeded. Measure **ending state** and remaining obligations.

| Metric | Meaning | Risk Signal |
| --- | --- | --- |
| `active_file_handles` | Open descriptors | Climbs across retries/cancels |
| `jdbc_connections_in_use` | Borrowed connections | Pool fails to recover post-error |
| `active_worker_threads` | Running threads/async tasks | Zombie tasks after shutdown |
| `pending_inflight_writes` | Active side effects | Uncertain commits post-cancel |
| `executor_queue_depth` | Queued items in RAM | Queue fails to drain on cancel |
| `temp_files_count` and `temp_bytes` | Scratch count/size | Storage leaks across runs |
| `orphan_candidates_count` | GC-eligible artifacts | Backlog growing daily |
| `cleanup_pending_count` | Failed deletes awaiting retry | Permission, I/O, or reference issues |
| `cleanup_duration_p95/p99` | Cleanup latency | Graceful shutdown breaches deadlines |
| `cleanup_failures_total` | Close/delete/rollback failures | Swallowed or unrecovered errors |
| `owner_generation_conflicts` | Stale writers blocked | Frequent rebalances/races |
| `checkpoint_age_seconds` | Age of durable checkpoint | Stale recovery cut |
| `source_uncommitted_records` | Events lacking sink/side-output commit | Loss risk if source retention expires |
| `duplicate_effects_suppressed` | Replays blocked by idempotency | Post-crash retries occurring |
| `output_manifest_conflicts` | Same logical part/version, differing content | Concurrent attempt publication race |
| `quarantine_backlog` | Unresolved error data | Cleanup must preserve evidence |
| `reconciliation_mismatch` | Discrepancy vs. authoritative inputs | Dropped or duplicated business effects |

Count **logical events** separately from **delivery attempts**. An event replayed thrice increments attempts by 3 while business effects must stay 1. Keep raw user IDs and event IDs out of high-cardinality metric labels; query details via permissioned audits.

### 19.1. Invariants for Received, Committed, and Pending Data

Example snapshot with 7 source occurrences:

| Occurrence | Event ID | Amount USD | Outcome at Measurement |
| --- | --- | ---: | --- |
| 1 | e1 | 10.00 | COMMITTED |
| 2 | e2 | 5.00 | COMMITTED |
| 3 | e3 | 7.50 | COMMITTED |
| 4 | e3 replay | 7.50 | DUPLICATE_SUPPRESSED |
| 5 | e4 | 2.50 | COMMITTED |
| 6 | e5 | invalid | QUARANTINED |
| 7 | e6 | 4.00 | PENDING |

By **source occurrences**:

\[
7 = 4_{\mathrm{committed}} +
    1_{\mathrm{duplicate}} +
    1_{\mathrm{quarantined}} +
    1_{\mathrm{pending}}.
\]

By **unique valid business events**, e1, e2, e3, e4, e6 total 29.00 USD authoritatively; 4 committed events contribute 25.00 USD while e6 stays pending 4.00:

\[
29.00 = 25.00_{\mathrm{committed}}
       + 4.00_{\mathrm{pending}}.
\]

Invalid e5 must not receive `amount=0` to force reconciliation if business requires investigation. Only sum within matching currencies; reconcile EUR separately.

### 19.2. File/Manifest Invariants

For a run requiring three logical partitions:

\[
N_{\mathrm{requiredPartIds}}
=
N_{\mathrm{committedUniquePartIds}}
+
N_{\mathrm{uncommittedPartIds}}.
\]

Publish the final manifest only when `uncommittedPartIds=0`, checksums/row counts match, and outputs validate. If p1 ran two attempts, they still count as **one logical partition** in the manifest. Deleting non-winning attempts must **never remove any object referenced by the manifest**.

### 19.3. Resource Invariants

After a task finishes and its grace period passes:

- **Task-owned** resources are inactive, excluding explicitly transferred ownership.
- In-flight effects are all `CONFIRMED`, `ABORTED`, or `IN_DOUBT` with clear owners and recovery paths.
- Disposable temp scratch is `DELETED` or `CLEANUP_PENDING`, never silently forgotten.
- Durable outputs, audits, and checkpoints stay retained per policy.

Do not expect JVM heap usage to snap back identically after every run because GC/JIT/pools retain memory; verify leaks across repeated cycles and track owned live objects/resources.

## 20. Failure, Cancellation, and Cleanup Test Matrix

Suggested technical matrix for fault-injection environments. Every test must assert **both final data and resource state** post-retry/restart, not merely thrown exceptions.

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Reader succeeds | Stream/handle closed |
| T02 | Reader throws IOException mid-way | Try-with-resources closes reader |
| T03 | `Files.lines` terminal op throws | Stream closes cleanly in scope |
| T04 | Primary op fails and close fails | Primary preserved, close error suppressed |
| T05 | Reader cancelled before next record | No new records read or processed |
| T06 | `BlockingQueue.take` interrupted | Interrupt restored or propagated; no infinite continue |
| T07 | Long CPU loop ignoring cancellation | Test catches hung shutdown |
| T08 | Executor drains cleanly on shutdown | Rejects new tasks, finishes queued per contract |
| T09 | `shutdownNow` fails to stop task | Timeout/alert fires; never assumes effect rolled back |
| T10 | `CompletableFuture.cancel` during live HTTP | Never assumes target cancelled/uncommitted |
| T11 | Worker killed via `kill -9` | Orphan GC cleans up since `finally` skipped |
| T12 | JDBC insert fails mid-transaction | Whole transaction rolls back, handles close |
| T13 | JDBC rollback also fails | Primary preserved, suppressed/in-doubt reported |
| T14 | DB commits then loses ACK | Reconciles by effect ID, no double effect |
| T15 | JDBC transaction sends email then rolls back | Test exposes email was not rolled back |
| T16 | Source ACKed right after RAM enqueue, before sink commit | Test catches record loss on cancel |
| T17 | Source offset 102 done, 101 pending | Checkpoint stops before hole |
| T18 | Two Kafka source partitions | Independent per-partition progress accurate |
| T19 | Kafka rebalance after cancel | Old owner stops commits and releases resources |
| T20 | Stale worker writes after new owner epoch | Fencing/version guard rejects |
| T21 | Keyed state restores on new worker | Checkpoints not tied to old worker lifetime |
| T22 | Window state past grace | Cleaned per policy without dropping audits/corrections |
| T23 | Dedup ledger TTL shorter than replay horizon | Test flags double-effect risk |
| T24 | Sink committed yet checkpoint incomplete | Idempotent replay, no double-count |
| T25 | File write fails halfway | Writer closed, temp deleted or cleanup pending |
| T26 | `ATOMIC_MOVE` unsupported | Fails safely, no fake publish |
| T27 | Writer closed yet manifest unpublished | Staging artifact never treated as final |
| T28 | Source file mutated between attempts | Snapshot checksum/ID catches mismatch |
| T29 | CSV split mid-quoted newline | Parser/record boundaries lose zero rows |
| T30 | Batch p1 attempt1 fails, attempt2 succeeds | Manifest selects one attempt |
| T31 | Report p1 attempt2 published | Task cleanup spares referenced file |
| T32 | Two attempts write same target | Ownership/conditional commit prevents conflict |
| T33 | Crash after manifest publish, before source checkpoint | Replay emits no wrong duplicate report |
| T34 | Shuffle producer finished, consumer retries | Intermediates intact or recomputable |
| T35 | Hot key generates massive spill files | Backpressure/quotas apply, active files preserved |
| T36 | Old node dies, shared shuffle still active | GC spares active references |
| T37 | Lease expired yet writer unfenced | Do not delete solely by file age |
| T38 | Unreferenced orphan past retention | GC deletes with version guard |
| T39 | GC crashes after delete, before marking deleted | Idempotent retry spares newer objects |
| T40 | Storage delete permission denied | `CLEANUP_PENDING`, metric/alert |
| T41 | Temp path holds symlink/path traversal | Cleanup blocked outside approved root |
| T42 | Input `tenantId` injected into delete path | Never grants control over shared root |
| T43 | Object store versioning/backups enabled | Deletion policy accounts for versions/retention |
| T44 | External payment times out after commit | `IN_DOUBT`/reconcile, never recharges with new key |
| T45 | Email sent, cancelled before ACK | Duplicate/loss trade-off documented |
| T46 | Retry storm during sink outage | Bounded retries/backoff, no extra overload |
| T47 | e3 replayed twice in 7-occurrence example | Exactly 4 committed unique effects |
| T48 | e6 pending uncommitted | 25.00 committed + 4.00 pending = 29.00 |
| T49 | Multi-currency records | Reconciled per currency, never mixed |
| T50 | Matching grand total masking missing + duplicate | Event-ID reconciliation catches mismatch |
| T51 | Cancelled during batch join | Stops intake, closes I/O, state/replay intact |
| T52 | Cancelled during report export | Deletes only unreferenced staging |
| T53 | Rebalance fires delayed old timers/callbacks | Fencing and ownership preserve correctness |
| T54 | Cleanup hits primary + suppressed errors | Logs capture full causal chain |
| T55 | Repeated fail/restart cycles | Handles/threads/connections/temp bytes stay bounded |
| T56 | Final report v2 replaces v1 | Retention/rollback policy keeps needed versions |
| T57 | Privacy deletion request spanning temp backups | Follows full lifecycle, not just local unlink |
| T58 | GC and publisher run concurrently | Manifest/lease protocol spares fresh outputs |
| T59 | Output committed yet worker reported failure | Checks commit markers before cleanup |
| T60 | Quarantine/backfill needs source snapshot | Recovery data preserved until retention |

### 20.1. Testing Every Boundary

For one record:

~~~text
read input
  -> validate
  -> stage
  -> flush/close
  -> sink commit
  -> checkpoint
  -> publish manifest
  -> cleanup scratch
~~~

Inject crashes/cancellations **before and after each step**. After restart, assert zero lost business effects, zero duplicates, consistent output manifests, and orphan temp GC post-deadline. A test finishing error-free can still drop records if cleanup deleted active staging.

### 20.2. Testing Cleanup Independently of Business Data

Alongside counts/sums and event identities, measure:

- Open file descriptors or active handles.
- JDBC connections in-use after every run/failure.
- Active threads/executors and confirming in-flight requests stopped.
- Temp bytes/orphan age and GC progress.
- Zero accidental deletions of referenced artifacts.
- Owners and recovery SLAs for every Pending/`IN_DOUBT` item.
- Graceful shutdown duration staying within configured deadlines.

## 21. Practice Exercise: Mid-Run Cancelled Revenue Job

A DATA_PROCESSING pipeline:

~~~text
Kafka + CSV snapshot
    -> normalize/filter/dedup
    -> join order reference
    -> group by (customerId,currency,businessDate)
    -> stage CSV/Parquet
    -> publish manifest + database report
~~~

Assumptions:

- Job runs 4 workers, up to 2 in-flight batches per worker.
- One worker writes a large staging file, one runs a JDBC transaction, others hold keyed state/event-time windows.
- An operator hits Cancel while the sink DB is slow.
- One payment effect committed yet the source checkpoint hasn't saved.
- A partition rebalances while the old owner holds an unacknowledged HTTP request.
- Report v1 is already published; v2 is a data-correction run currently staging.
- Sources hold PII with a 24-hour temp retention policy, yet recovery requires 48 hours.

**Tasks:**

1. Diagram task lifecycle `RUNNING → QUIESCING → DRAINING/ABORTING → CLEANUP_PENDING → TERMINATED`.
2. Build an ownership matrix for input readers, JDBC connections, executors, temp files, checkpoints, and manifests.
3. Separate resource cleanup from business rollback/compensation.
4. Define conditions permitting closing readers, rolling back DB, shutting down executors, and deleting temp files.
5. Choose drain timeouts and handling for tasks ignoring interruption.
6. Design idempotency for the committed payment lacking an offset checkpoint.
7. Prove v1 survives intact when v2 cancels prior to publication.
8. Define GC eligibility for losing attempts checking references/leases.
9. With Kafka offsets 100 done, 101 pending, 102 done, choose the safe checkpoint frontier.
10. Design fencing for the old owner post-rebalance.
11. Propose a retention strategy resolving the 24h temp vs. 48h recovery conflict: retain authoritative inputs, classify artifacts, or move storage under approved policies.
12. Design a dashboard tracking cleanup failures, temp bytes, pending writes, and checkpoint age.
13. Run fault injection at flush, publish, source commit, and cleanup boundaries.
14. Reconcile eventIds/amounts/currencies post-restart and report evidenced results.

### 21.1. Extended Java Exercises

Starting from `TempReportExample`:

1. Add a `CancellationToken` and test cancelling halfway through writing a file.
2. Simulate an `IOException` mid-write and assert the file handle closes.
3. Inject a deletion failure and verify the cleanup error attaches as suppressed.
4. Test unsupported `ATOMIC_MOVE`, confirming no manifest publishes.
5. Add checksums, row counts, and `inputSnapshotId` before sealing attempts.
6. Build a mock manifest publisher enforcing compare-and-set versions.
7. Simulate two attempts for the same partition; verify the final manifest picks only one.
8. Add crash tests before/after manifest publication with idempotent retries.
9. Verify cleanup deletes only attempt-scoped files, never the shared root.
10. Add a worker pool and test shutdown/cancel with live in-flight writes.
11. Move DB writes into transaction markers + business effects, simulating commit timeouts.
12. Reconcile source record IDs against the output manifest after retries.

## 22. Production Cleanup Checklist

- [ ] Every resource has an explicit scope, owner, and lifecycle.
- [ ] Distinguish SUCCESS, FAILED, CANCELLED, TIMED_OUT, and REVOKED.
- [ ] Enforce stop-intake and deadline-bounded drain/abort.
- [ ] Close Java I/O streams, readers, and JDBC handles with `try-with-resources` where applicable.
- [ ] Cleanup failures never mask primary failures; suppressed errors are recorded.
- [ ] `InterruptedException` propagates or restores the interrupt flag properly.
- [ ] Never treat future cancel or `shutdownNow` as rolling back external effects.
- [ ] Executors, retry queues, connection pools, and buffers enforce resource limits.
- [ ] JDBC transactions commit/roll back explicitly; commit timeouts reconcile properly.
- [ ] Source checkpoints never advance past uncommitted writes.
- [ ] Idempotency guards replays when sinks commit prior to checkpoints.
- [ ] Batch outputs use attempt-scoped staging and final manifests pick one attempt/partition.
- [ ] Never delete referenced outputs, reports, or checkpoints.
- [ ] Atomic renames are used only where supported by the filesystem, backed by publication protocols.
- [ ] Garbage collectors handle process crashes, orphans, cleanup failures, and retention.
- [ ] GC checks approved roots, leases, owner generations, manifests, and checkpoint references.
- [ ] Never delete shared roots using paths built from raw input data.
- [ ] Revoked stateful workers enforce fencing, version guards, and handoffs.
- [ ] Shuffle/spill/cache policies account for downstream retries and recomputations.
- [ ] Window/dedup/late-output state retention covers real replay/correction horizons.
- [ ] External `IN_DOUBT` operations have owners, SLAs, and audits.
- [ ] Sensitive temp data obeys encryption, ACLs, and data lifecycle rules.
- [ ] Monitor handles, threads, connections, temp bytes, cleanup pending, and checkpoint metrics.
- [ ] Tested crashes/cancellations before and after commit/publish boundaries.
- [ ] Reconciled counts, event identities, amounts/currencies, and output versions post-recovery.
- [ ] Never claim "exactly-once certified" just from cleanup without sink protocols.

**Conclusion:** Resource and temporary data cleanup after cancellation or failure is **part of the recovery and correctness protocol** in DATA_PROCESSING. Java `try-with-resources`, `finally`, `Thread.interrupt`, executor shutdown, and `Files.deleteIfExists` manage resources inside one process, yet cannot alone handle hard kills, ambiguous commits, or stale workers. Safe batch, streaming, and distributed pipelines need **explicit ownership, deadline-bounded stop/drain/abort, transactions and idempotency, attempt-scoped staging, manifest versioning, checkpoints/leases/fencing, orphan garbage collection, retention, and reconciliation**. The golden rule: **delete only what is truly temporary and unreferenced; keep everything needed for recovery or already published.**
