# Canceling Tasks and Reclaiming Resources When One Branch Fails

> **Chapter:** Concurrency and Parallelism  
> **Module:** DATA_PROCESSING  
> **Goal:** Design pipelines with multiple concurrent branches so that when one branch fails, the system determines the exact failure scope, signals related branches to stop cleanly, releases resources, never publishes incomplete results, and recovers cleanly from committed data boundaries.

In DATA_PROCESSING, a transaction batch may be split by date, `productId`, or shard and processed in parallel using Java Collections, the Stream API, and multiple workers. Once branches finish, the pipeline merges results, groups, and aggregates to publish a report. Yet what happens if **branch C encounters an invalid monetary amount** while branches A and B are still computing?

One wrong response is catching C's exception, letting A and B finish, and publishing their two-branch total as if the entire batch succeeded. Another wrong response is letting exceptions propagate without canceling active tasks, leaving threads, connections, cursors, or memory buffers dangling after the coordinator errors out.

The problem has two distinct halves that must work together:

1. **Scoped cancellation:** Which tasks must stop, which may continue, and when is termination actually reached?
2. **Resource cleanup and consistency:** Who is responsible for closing connections, files, streams, transactions, locks, and buffers; and how should already-written outputs be handled on cancellation?

Calling `cancel()` does not substitute for rollbacks, checkpoints, idempotency, or verification that workers actually stopped.

## 1. Concurrency, Parallelism, and Dependent Branches

**Concurrency** lets multiple tasks progress by interleaving. **Parallelism** executes multiple tasks truly simultaneously on multiple cores or workers. In both cases, a failure must propagate cleanly to dependent tasks.

Example:

~~~mermaid
flowchart TD
    S["Input snapshot S42"] --> A["Shard A: normalize/filter"]
    S --> B["Shard B: normalize/filter"]
    S --> C["Shard C: normalize/filter"]
    A --> J["Join outcomes / aggregate"]
    B --> J
    C --> J
    J --> V["Validate counts and sums"]
    V --> P["Publish revision R7"]
    C --> X["Failure on invalid amount"]
    X --> K["Cancel siblings / release resources"]
    K --> Q["Record failure or quarantine"]
~~~

For a report requiring all three shards, A, B, and C form **three parts of a single unit of completion**. If C cannot produce a valid result, the coordinator must never treat A+B as the final report.

However, not every branch shares the same dependency level. An auxiliary metrics branch failing might not require canceling the main payment pipeline, provided the contract allows dropping that branch. Therefore, the first step is not canceling everything; first **define the failure domain**.

### Four states to keep distinct

| Term | Meaning | Does NOT mean |
| --- | --- | --- |
| Task failed | A task failed to complete its intended work | All siblings have stopped |
| Cancellation requested | Coordinator asked tasks to stop | Tasks have finished executing |
| Resource released | Resource is no longer held | External side effects were rolled back |
| Batch/revision failed | Business unit failed publication conditions | All staging outputs were automatically deleted |

A `Future` reporting `isCancelled` does not prove a running task has closed files or stopped calling APIs. You need a lifecycle: **request cancel → cooperative task stop → close resources → confirm termination → decide publish/retry**.

## 2. Choosing Failure Policies per Pipeline Type

| Policy | When suitable | Condition never to skip |
| --- | --- | --- |
| **Fail-fast entire batch** | Report requires every shard | Never publish partials; cancel siblings and preserve source for retry |
| **Shard-isolated failure** | Each partition produces independent output | Failed shard never marked succeeded; upstream/downstream aware of gap |
| **Labeled partial result** | Dashboard tolerates interim numbers | Explicitly tag coverage, missing shards, and revision/provisional |
| **Per-record quarantine** | Contract permits dropping invalid rows with durable audit | Never confuse parse errors with infra errors; reconcile raw totals |
| **Bounded retry** | Network timeouts, transient DB errors | Backoff, deadlines, idempotency, avoid retry storms |
| **Fallback/degraded mode** | Optional enrichment fails | Output marks missing enrichment; never fabricate valid values |
| **Compensation/saga** | Side effects already committed across systems | Use `operationId` and business compensation; cancel is not rollback |

In our main example, we pick **fail-fast and publish-level all-or-nothing**: only when A, B, and C all succeed are totals and counts merged and published. Any branch failure triggers coordinator cancellation of remaining tasks.

**Publish-level all-or-nothing** does not mean one transaction spans every worker. Staging outputs from A and B may already exist; they simply must not promote to serving status if batch validation fails.

### Clearly defining optional branches

Suppose a report-emailing branch fails after revenue computation and persistence succeeded. You might not cancel computation if emailing is a **downstream retryable** task backed by an outbox. Conversely, if a payment-amount validation branch detects a conflict, every aggregate incorporating that amount must be blocked from publication.

No valid cancellation policy follows from a class name or merely using `CompletableFuture`. The **output contract** dictates which errors are fatal, recoverable, or optional.

## 3. Failures Must Drive a Closed Lifecycle with a Terminal State

A minimal failure lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING: Start worker group
    RUNNING --> AGGREGATING: All required branches succeeded
    AGGREGATING --> VALIDATED: Reconcile output
    VALIDATED --> PUBLISHED: Atomic publish
    RUNNING --> CANCELLING: Required branch fails / deadline
    AGGREGATING --> CANCELLING: Validation fails
    CANCELLING --> DRAINING: Signal siblings to stop
    DRAINING --> CLEANED: Tasks terminated / resources closed
    DRAINING --> ESCALATED: Stop deadline exceeded
    CLEANED --> FAILED: Record failure / retry plan
    ESCALATED --> FAILED: Isolate or fence remaining tasks
~~~

**CANCELLING** is a transitional state, not a final outcome. If a branch stalls in I/O ignoring interruption, enforce a shutdown deadline plus system-level isolation/fencing.

### What the coordinator must track

- **Task group:** which input snapshot, `batchId`, `chunkId`, and output revision do tasks belong to?
- **Success criteria:** are all three shards and all required side outputs mandatory?
- **Root cause:** which branch failed, and was it data or infrastructure?
- **Secondary errors:** sibling interrupts, `close()` errors, or sink timeouts; preserve traces without masking the root cause.
- **Resource inventory:** executors, connections, transactions, file readers, streams, queues, memory buffers, and state stores.
- **Progress boundary:** which offsets/chunks committed safely before failure?
- **Output status:** which staging outputs are reusable, must be discarded, or need replay?
- **Cancellation deadline:** could an old worker write after the coordinator declared failure?

Upon completion, logs must report one clear outcome: `SUCCESS`, `FAILED`, `CANCELLED`, or `PARTIAL` per policy. Never return `FAILED` to the caller while an old worker publishes output seconds later.

## 4. Cancellation Is Cooperative, Not Forcible Everywhere

In Java, **`Thread.interrupt()`** is a cooperative stop request. It does not forcibly kill a thread immediately. Tasks must periodically check the interrupt flag or execute interruptible blocking calls.

Checkpoint example:

~~~java
static void checkCancellation() throws InterruptedException {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Cancellation requested");
    }
}

static void processRows(List<String> rows)
        throws InterruptedException {
    for (String row : rows) {
        checkCancellation();
        // Validate and transform one row.
        // Do not hold a lock during an unbounded external call.
    }
}
~~~

Checking frequently bounds **cancellation latency**. Tune check frequency to row counts, processing cost, and stop SLAs; avoid checking only once at task startup.

### Distinguishing interrupt flag vs. `InterruptedException`

- **`isInterrupted()`:** checks the current thread's interrupt flag without clearing it.
- **`Thread.interrupted()`:** checks **and clears** the current thread's interrupt flag.
- **`InterruptedException`:** blocking operations may throw this and clear the interrupt flag when throwing.
- **`Future.cancel(true)`:** marks the future canceled and **may** interrupt the executing thread if supported by the executor; the task must still cooperate.

If a layer catches `InterruptedException` and cannot exit immediately via the method signature, typically **restore the interrupt flag** and return control to lifecycle management:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "Task interrupted, stopping safely", ex
    );
}
~~~

This fits when the current API does not declare `throws InterruptedException`. When allowed, propagate `InterruptedException` after cleanup. Never catch `Exception` and continue looping as if nothing were canceled.

**Note:** some blocking I/O or third-party libraries do not stop promptly on interruption. Configure connect/read/request timeouts, close underlying I/O handles cleanly, or use APIs with genuine cancellation. Never base stop SLAs on assuming every network call is interruptible.

## 5. Resource Ownership and Cleanup Ordering

Every resource needs a **clear owner**. A task opening a cursor must close it in `finally` or `try-with-resources`. A coordinator creating an executor must shut it down and await termination. A sink transaction may be owned by the coordinator/transaction manager; individual workers should not commit batch-wide results prematurely.

| Resource | Who should own it? | Cleanup on failure |
| --- | --- | --- |
| File reader/InputStream | Opening task/chunk | `try-with-resources`; close even on parse error |
| JDBC Connection/Statement/ResultSet | Task or transaction scope | Close in order; roll back uncommitted transactions |
| HTTP response/body | Calling task | Close response; enforce request timeouts |
| Semaphore permit | Caller that succeeded `acquire` | Release exactly once in `finally` |
| Lock | Locking thread | Unlock in `finally`; never unlock on another thread |
| `ExecutorService` | Task-group coordinator | Cancel outstanding futures, `shutdown`, and `awaitTermination` |
| Queue/buffer | Assigned stage | Emit terminal decisions; controlled drain/clear |
| Checkpoint/state store | Engine/operator owner | Commit state and source position consistently only |
| Staging output | Job/revision manager | Keep isolated; purge/reuse by `runId` and validation |
| Outbox side effects | Transaction/outbox manager | Retry delivery with idempotency keys |

### Try-with-resources for task-scoped resources

~~~java
static void readOneFile(java.nio.file.Path path)
        throws java.io.IOException {
    try (var reader = java.nio.file.Files.newBufferedReader(path)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (Thread.currentThread().isInterrupted()) {
                throw new java.io.InterruptedIOException(
                    "Cancelled while reading file"
                );
            }
            // Parse line and hand the result to a staging buffer.
        }
    } // reader.close() runs even when an exception occurs.
}
~~~

In production code, avoid throwing `InterruptedIOException` in ways that mask real I/O causes; this snippet merely illustrates closing files on cancellation. Preserve exception causes and apply source retry policies.

### Semaphore permits and locks

A thread must release a semaphore only if it **actually acquired** a permit. Never put an unconditional `release()` in `finally` if `acquire()` throws `InterruptedException` before obtaining a permit, or permit counts silently inflate:

~~~java
Semaphore slots = new Semaphore(4);
boolean acquired = false;
try {
    slots.acquire();
    acquired = true;
    // Work with a bounded external resource.
} finally {
    if (acquired) {
        slots.release();
    }
}
~~~

Similarly with `ReentrantLock`:

~~~java
lock.lockInterruptibly();
try {
    // Update in-memory keyed state under a short lock.
} finally {
    lock.unlock();
}
~~~

**Never hold locks across timeout-less external I/O.** When workers get canceled, long-held locks stall siblings trying to exit. Separate external I/O from brief critical sections updating shared state.

## 6. Why Must Remaining Branches Not Publish?

Consider a three-shard batch:

| Shard | Input payments | Valid total if shard succeeds | Outcome in failed run |
| --- | --- | ---: | --- |
| A | 100 + 20 + 30 USD | 150.00 USD | May finish or get canceled |
| B | 50 + 70 USD | 120.00 USD | May finish or get canceled |
| C | 90 USD, plus one invalid-amount record | Ineligible | FAILED |
| **Report** | All required shards | Cannot publish yet | **No final output** |

If the pipeline emits A+B = 270.00 USD as a **final result**, the report is wrong for omitting C. If business allows **partial**, it could publish 270.00 tagged `PARTIAL`, coverage 2/3 shards, and missing-shard metadata—which is a **different contract**.

Once C is corrected to one valid 90 USD transaction with no errors, the three-branch total is:

\[
150.00+120.00+90.00=360.00\ \mathrm{USD}.
\]

An in-RAM aggregate from A or B is insufficient to advance batch-wide progress. Commit and publish boundaries advance only when every quality check across all required units passes.

**Per-branch correctness does not imply whole-batch completeness.** This is a vital invariant for fan-out/fan-in designs.

## 7. Java 17: Fan-Out/Fan-In Canceling Siblings on Failure

This example simulates a batch split into three independent shards. Each shard builds a local result without writing directly to published storage. The coordinator uses **`ExecutorCompletionService`** to collect results in **completion order**, detecting failures promptly without waiting for A before checking C.

Rules:

- Every shard is **required**.
- When any shard fails, the coordinator calls `cancel(true)` on remaining `Future`s, stops the executor, and awaits worker termination within a finite timeout.
- Each task opens a simulated resource with **`try-with-resources`**, ensuring closure across normal completion, errors, and interruption.
- Result maps merge **only after all shards succeed and worker cleanup is confirmed**.
- The first run has an invalid amount in shard C and must fail with no output. Re-running on a corrected snapshot demonstrates the right 360.00 USD result.

Code targets **Java 17** without preview structured concurrency. `Thread.sleep` inside tasks simulates interruptible work only; it is not a real processing strategy.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class CancelSiblingTasksDemo {
    record Raw(
        String eventId,
        String productId,
        String amountText
    ) {}

    record Shard(
        String shardId,
        List<Raw> rows
    ) {}

    record Part(
        String shardId,
        Map<String, BigDecimal> totals,
        long accepted
    ) {}

    record Report(
        Map<String, BigDecimal> totals,
        long accepted
    ) {
        Report {
            totals = Map.copyOf(totals);
        }
    }

    // Used solely to verify resource lifecycle in the demo.
    static final AtomicInteger LIVE_RESOURCES =
        new AtomicInteger();

    static final class ShardResource implements AutoCloseable {
        private boolean closed;

        ShardResource(String shardId) {
            LIVE_RESOURCES.incrementAndGet();
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                LIVE_RESOURCES.decrementAndGet();
            }
        }
    }

    static Part calculateShard(Shard shard)
            throws InterruptedException {

        // Resource created by task; task closes it along all exit paths.
        try (ShardResource resource =
                     new ShardResource(shard.shardId())) {

            Map<String, BigDecimal> partial = new HashMap<>();
            long count = 0L;

            for (Raw raw : shard.rows()) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Cancel requested"
                    );
                }

                if (!Set.of("A", "B", "C").contains(
                        raw.productId())) {
                    throw new IllegalArgumentException(
                        "Unknown product in " + shard.shardId()
                    );
                }

                BigDecimal amount;
                try {
                    amount = new BigDecimal(raw.amountText());
                } catch (NumberFormatException ex) {
                    throw new IllegalArgumentException(
                        "Invalid amount in "
                        + shard.shardId()
                        + ", event=" + raw.eventId(), ex
                    );
                }

                if (amount.signum() <= 0) {
                    throw new IllegalArgumentException(
                        "Amount must be positive"
                    );
                }

                // Illustrates interruptible blocking work.
                Thread.sleep(80);

                partial.merge(
                    raw.productId(), amount, BigDecimal::add
                );
                count++;
            }

            return new Part(
                shard.shardId(),
                Map.copyOf(partial),
                count
            );
        }
    }

    static Report runRequiredShards(List<Shard> shards) {
        if (shards.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one required shard"
            );
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(
                Math.min(3, shards.size())
            );

        ExecutorCompletionService<Part> completion =
            new ExecutorCompletionService<>(pool);

        List<Future<Part>> futures = new ArrayList<>();
        List<Part> parts = new ArrayList<>();

        Throwable failure = null;
        boolean allSucceeded = false;
        boolean interrupted = false;

        try {
            for (Shard shard : shards) {
                futures.add(completion.submit(
                    () -> calculateShard(shard)
                ));
            }

            // Use completion order to catch failures early.
            for (int i = 0; i < shards.size(); i++) {
                Future<Part> ready = completion.take();
                parts.add(ready.get());
            }

            allSucceeded = true;
        } catch (ExecutionException ex) {
            failure = ex.getCause();
        } catch (CancellationException ex) {
            failure = ex;
        } catch (InterruptedException ex) {
            failure = ex;
            interrupted = true;
        } finally {
            if (!allSucceeded) {
                for (Future<Part> future : futures) {
                    if (!future.isDone()) {
                        future.cancel(true);
                    }
                }
            }

            pool.shutdownNow();
            boolean stopped = false;
            try {
                stopped = pool.awaitTermination(
                    5, TimeUnit.SECONDS
                );
            } catch (InterruptedException ex) {
                interrupted = true;
                if (failure == null) {
                    failure = ex;
                } else {
                    failure.addSuppressed(ex);
                }
                pool.shutdownNow();
            }

            if (!stopped) {
                IllegalStateException notVerified =
                    new IllegalStateException(
                        "Workers did not confirm termination"
                    );
                if (failure == null) {
                    failure = notVerified;
                } else {
                    failure.addSuppressed(notVerified);
                }
            }

            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        // Never publish partial Parts when any branch fails.
        if (failure != null) {
            throw new IllegalStateException(
                "Required-shard batch FAILED", failure
            );
        }

        if (LIVE_RESOURCES.get() != 0) {
            throw new IllegalStateException(
                "Resource leak detected"
            );
        }

        Map<String, BigDecimal> totals = new TreeMap<>();
        long accepted = 0L;

        for (Part part : parts) {
            accepted += part.accepted();
            part.totals().forEach(
                (product, amount) ->
                    totals.merge(
                        product, amount, BigDecimal::add
                    )
            );
        }

        // Candidate report; not yet persisted to a real sink.
        return new Report(totals, accepted);
    }

    static Shard shard(String name, Raw... rows) {
        return new Shard(name, List.of(rows));
    }

    static Raw payment(
        String id, String product, String amount
    ) {
        return new Raw(id, product, amount);
    }

    public static void main(String[] args) {
        Shard a = shard(
            "A",
            payment("E01", "A", "100.00"),
            payment("E02", "A", "20.00"),
            payment("E03", "A", "30.00")
        );
        Shard b = shard(
            "B",
            payment("E04", "B", "50.00"),
            payment("E05", "B", "70.00")
        );
        Shard badC = shard(
            "C",
            payment("ERR", "C", "abc"),
            payment("E06", "C", "90.00")
        );

        boolean failedAsExpected = false;
        try {
            runRequiredShards(List.of(a, b, badC));
        } catch (IllegalStateException ex) {
            failedAsExpected = true;
            System.out.println("failedRunPublished=false");
        }

        if (!failedAsExpected ||
                LIVE_RESOURCES.get() != 0) {
            throw new AssertionError(
                "Failure was not cleaned up"
            );
        }

        // Re-run with corrected snapshot and its own revision.
        Shard correctedC = shard(
            "C", payment("E06", "C", "90.00")
        );

        Report report = runRequiredShards(
            List.of(a, b, correctedC)
        );

        BigDecimal total = report.totals()
            .values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (report.accepted() != 6
                || total.compareTo(
                    new BigDecimal("360.00")
                ) != 0
                || LIVE_RESOURCES.get() != 0) {
            throw new AssertionError(
                "Recovery reconciliation failed"
            );
        }

        System.out.println(
            "accepted=" + report.accepted()
        );
        System.out.println(
            "totals=" + new TreeMap<>(report.totals())
        );
        System.out.println("grandTotal=" + total);
        System.out.println(
            "liveResources=" + LIVE_RESOURCES.get()
        );
    }
}
~~~

Expected key output:

~~~text
failedRunPublished=false
accepted=6
totals={A=150.00, B=120.00, C=90.00}
grandTotal=360.00
liveResources=0
~~~

### Why not predict which specific branch gets canceled?

Thread scheduling depends on the OS scheduler and host load. When C fails, A and B may still be running, already finished, or not yet started. Thus the demo **never asserts an exact number of canceled tasks**. What is verified is that **when a required branch fails, no Report is returned**; once workers stop, simulated resources are zeroed out.

In production, if a task ignores interruption, `awaitTermination` can time out. The coordinator must remain in `FAILED/ESCALATED` and apply **isolation/fencing** before letting a new run publish. Never treat calling `pool.shutdownNow()` as proof all resources were freed.

### Understanding the code

1. **`ExecutorCompletionService`:** collects whichever task finishes first, without blocking behind slow tasks in submission order when another task fails.
2. **`ExecutionException.getCause()`:** preserves the underlying business cause to classify errors rather than treating everything as a timeout.
3. **`Future.cancel(true)`:** requests interrupting remaining running tasks. Tasks with `Thread.sleep` and interrupt checks stop cooperatively.
4. **`try-with-resources`:** closes shard resources across success, invalid amounts, and cancellation paths.
5. **`shutdownNow + awaitTermination`:** requests shutdown and awaits confirmation; if the deadline expires, refuses to return a `Report`.
6. **Merge after success:** never lets one shard mutate the published total directly.
7. **`BigDecimal`:** sums money in decimal rather than `double`.
8. **Stream API:** reduces over finite collections only to verify the final report; not a streaming engine.
9. **Corrected snapshot:** re-running over fixed input is a distinct run/revision; production tracks input snapshots, `ruleVersion`, and lineage explaining why results changed.

**Limitations:** no brokers, JDBC transactions, source offsets, checkpoints, or durable sinks. `LIVE_RESOURCES` tracks only simulated objects, not OS file descriptors or thread handles. Recovery is modeled as a fresh invocation rather than distributed checkpoint resumption.

## 8. Two Java Traps: `Future` and `CompletableFuture`

### `Future.cancel(true)` does not guarantee the task has ended

A `Future` can transition to canceled so `get()` throws `CancellationException`. That **does not prove** active I/O stopped or `finally` blocks finished running. After canceling, wait on worker lifecycle and confirm resources closed; if waiting fails, enforce timeouts/fencing.

With `cancel(false)`, running tasks are not interrupted. It may stop a queued task from starting, yet never halts an active CPU loop.

### `CompletableFuture.allOf` does not cancel remaining branches

Example:

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(futureA, futureB, futureC);
~~~

`allOf` builds a composite future completing when **all** input futures complete; if any component fails, the composite future completes exceptionally. **`allOf` must not be mistaken for a task group that automatically fails fast, interrupts siblings, or rolls back side effects**.

Notably, `CompletableFuture.cancel(true)` in Java behaves differently from `ExecutorService`'s `Future`: the `mayInterruptIfRunning` flag **is not used by `CompletableFuture` to interrupt running work**. Underlying tasks can keep running after cancellation depending on how they were created and managed.

For true fail-fast with `CompletableFuture`, build dedicated **failure coordination**:

- Track the actual underlying tasks.
- Propagate cancellation tokens/deadlines to branches.
- Request stops or close I/O handles via their respective APIs.
- Await completion within bounds and isolate unresponsive branches.
- Never publish if any required branch fails or remains unconfirmed.

`CompletableFuture` remains helpful for representing async results, yet **never treat a composite future as a resource-ownership and cleanup mechanism**.

### `parallelStream` is not a group of independently managed tasks

An expression like:

~~~java
List<Result> outputs = inputs.parallelStream()
    .map(this::transform)
    .toList();
~~~

can execute elements concurrently, yet lacks explicit controls to cancel an entire distributed group, cap external resources, track task ownership, or roll back sink effects. It often uses the common `ForkJoinPool`, leaving tasks running under complex failure/cancellation conditions.

When you need **bounded concurrency, timeouts, task-level cancellation, and cleanup**, prefer `ExecutorService` with explicit `Future` management or a library with structured lifecycle verified on your Java version. This lesson sticks to stable **Java 17** APIs rather than preview structured concurrency from newer JDKs.

## 9. Race Between Failure, Cancellation, and Late Completion

A branch may finish right as the coordinator dispatches cancel. From the worker's view:

~~~text
t0: worker A starts
t1: worker C reports failure
t2: coordinator sends cancel(A, B)
t3: worker A returns a successful result
t4: worker B receives interrupt and closes resources
~~~

This is not necessarily a bug. Cancellation does not always win the race against completion. Distinguish **a task returning a result** from **the batch report being eligible to publish**. Since required branch C failed, A succeeding at t3 still forbids publishing final output.

### Guards against late commits

If workers write directly to the sink, a canceled worker might commit after the coordinator already marked `FAILED`. Prevent this by:

- Writing to **staging isolated by `runId/revision`**, never directly to production views.
- Using **epochs/fencing tokens** so stale workers fail to commit after losing ownership.
- Writing by **idempotent output key**, never appending unconditionally.
- Enforcing a coordinator **publish gate**: flip pointers only after all required stages PASS.
- Checking **transaction outcomes** if timeouts occur after the sink might already have committed.

An in-RAM `cancelled` boolean cannot fence multiple processes or machines. A worker disconnected from the coordinator can keep writing; receivers must guard writes via keys, versions, or leases.

### Secondary errors during cleanup

Sometimes a task fails parsing and then `close()` throws too. Java **`try-with-resources`** preserves the primary failure while attaching close failures as **suppressed exceptions**. That is vital for debugging: never log "failed to close" while discarding "invalid amount."

If writing `finally` manually, retain the primary exception and attach cleanup errors; otherwise replacing the exception hides the true incident root cause.

## 10. Deadlines, Timeouts, and Cancellation Grace Periods

Three distinct time intervals:

| Interval | Meaning | Used for |
| --- | --- | --- |
| Request/task deadline | Max total time allowed for completion | Stop pipeline before breaching SLA |
| I/O timeout | Max wait per connect/read/write operation | Keep tasks from hanging in external APIs |
| Cancellation grace period | Max time allowed for cleanup after cancel | Wait for `finally`, rollbacks, releases |
| Source lease/fencing timeout | How long worker keeps write authority | Stop old workers committing post-rebalance |
| Checkpoint timeout | Max time to save state/progress | Detect unrecoverable pipeline stalls |

**Never use one flat timeout everywhere.** If the job deadline is 30 seconds while each sub-request waits up to 60 seconds, cancellation misses the SLA. Across nested layers, propagate **remaining time budget** to cap child calls.

A timeout pattern with `Future`:

~~~java
Future<Result> future = pool.submit(task);
try {
    Result result = future.get(
        2, TimeUnit.SECONDS
    );
    // Use only if result is valid and all siblings succeed.
} catch (TimeoutException ex) {
    future.cancel(true);
    // Emit FAILED/RETRYABLE status; clean up and await stop.
}
~~~

**Caller timeout does not prove the task stopped.** It only proves the caller timed out waiting. Still close resources, await termination, or isolate uncooperative tasks. Across multiple `Future`s, calling sequential `get(timeout)` per future can multiply wait times up to `N × timeout`; track an **overall deadline** or use `CompletionService` with remaining budget per wait.

### Never swallow interrupts to keep retrying

Once a task group is canceled, catching `InterruptedException` and immediately retrying breaks the cancellation contract and creates extra side effects. If retry is warranted, schedule a **new run** with fresh task keys and deadlines after the old run is isolated and reclaimed.

## 11. Reclaiming Connections, Files, Streams, Transactions, and Buffers

Cleanup depends on the specific resource; a generic `closeAll()` proves nothing about source and sink safety.

### Files and streams

- Wrap `InputStream`, `Reader`, and `OutputStream` in `try-with-resources` owned by the task/chunk.
- When writing temp files, never rename to final artifacts before closing and validating.
- Key staging files by `runId/taskKey` so retries overwrite cleanly instead of appending blindly.
- On cancel, delete temporary files belonging only to the failed run and only after confirming no old writer remains active.
- Never run broad wildcard deletes that could wipe outputs from another run.

A half-written output file **does not vanish** when its `Future` is canceled. Cleanup and publication are separate decisions.

### JDBC transactions

Task-owned transaction pattern:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Upsert records with idempotent keys.
        // Persist processing decisions and safe progress position.
        connection.commit();
    } catch (Exception failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
~~~

This is a **conceptual** example assuming `dataSource` and statements exist. Verify driver behavior, isolation levels, transaction ownership, and pool connection-closing semantics.

**Rollback applies only to uncommitted transactions.** If commit succeeded before the client lost its ACK, rollback cannot undo persisted rows. Verify transaction IDs or execute idempotent retries / business compensation.

Never share a single stateful `Connection` carelessly across workers. A canceled task must never return a connection to the pool with an open, dangling transaction.

### Locks, semaphores, buffers

- **Locks:** unlock in `finally` on the owning thread; never hold locks across unbounded network calls.
- **Semaphores:** release permits only when `acquire` succeeded to avoid inflating permit counts.
- **Buffers/queues:** on cancellation, never clear messages already acked from the source without writing output. Retry or persist pending state durably.
- **State stores:** checkpoint state and source positions only at matching boundaries.
- **External APIs:** specify request timeouts, idempotency keys, cancellation handles, and retry policies.

Cleanup failures such as `close()` exceptions must be recorded alongside the primary failure rather than overwriting the business failure that triggered cancellation.

## 12. Cancellation Must Coordinate with Checkpoints and Source Progress

~~~mermaid
flowchart LR
    A["Source positions"] --> B["Normalize / filter"]
    B --> C["Parallel shards"]
    C --> D["Join / aggregate"]
    D --> E["Staging sink"]
    E --> F["Checkpoint / publish"]
    C --> X["Required branch failure"]
    X --> Y["Cancel + cleanup"]
    Y --> Z["Replay from safe boundary"]
~~~

Distinguish:

| Position/state | Question |
| --- | --- |
| Fetched cursor | How far have records been pulled from the source? |
| Processed cursor | How far has logic run, including in-RAM results? |
| Durable state position | How far is operator state durably saved? |
| Sink commit position | How far have required outputs succeeded? |
| Published revision | Which revision passed validation and is serving? |

**Never advance source offsets merely because a `Future` finished or cancel was requested.** A succeeded `Future` may hold only an in-RAM `Part`, not yet persisted to state or sink.

### Canceling one of four parallel chunks

| Chunk | Source range | State |
| --- | --- | --- |
| C0 | [0,100) | COMMITTED |
| C1 | [100,200) | FAILED |
| C2 | [200,300) | COMMITTED |
| C3 | [300,400) | CANCELLATION_REQUESTED |

If C1 failed while C2 committed, the **contiguous frontier** stays at **100**, not 300. Picking max committed end as the cursor skips `[100,200)`. Persist a table of committed ranges so C2 can be reused without falsely declaring `[0,300)` complete.

For reports needing the entire batch, even with C0/C2 staged, **do not publish a revision** until C1 and all required branches succeed and invalid/replay decisions are durably recorded and verified.

### Windowed streaming and late data

When a window-aggregation task fails, recover sums/counts, dedup IDs, pending joins, watermarks/timers, and source positions at the exact same boundary. If offsets commit past a payment before its sum persists, restarts lose money.

Cancellation is not an event-time trigger. Never artificially advance watermarks to close windows early after an error; handle late events and corrections under their own policy. If window state already finalized and needs backfilling, emit a revision or retraction with idempotent keys.

## 13. Not Every Branch Failure Forces Canceling the Whole Pipeline

| Situation | Sensible failure scope | Handling |
| --- | --- | --- |
| Report requires all shards | Whole run/revision | Fail-fast and retain prior published revision |
| Completely isolated tenants | Single tenant | Isolate failed tenant, record coverage |
| Schema-invalid row when quarantine allowed | Single event | Persist invalid decision, continue per policy |
| Join waiting on counterpart | Single pending key | Meaningful wait/timeout; not a job-wide failure |
| Unrecoverable state store | Operator/key partition | Stop and recover from matching checkpoint |
| Non-critical auxiliary notification fails | Delivery task | Retry/outbox; keep committed business data |
| Shared external API outage | Dependent task group | Circuit breaker, bulkhead, backoff |
| Dashboard permits provisional results | Window/partition | `PARTIAL/PROVISIONAL` labeled with revision |

**Quarantine differs from cancellation.** If an `amount=abc` event routes to an `INVALID` branch with full reconciliation, the pipeline may keep running. If policy forbids omitting any transaction from financial reports, the same row fails the entire run.

**Fail-fast differs from wait-all.** Fail-fast stops early to save work; wait-all gathers every error across independent shards, ideal for full data-quality audits. Both need deadlines and must never publish missing results. Never rewrite all exceptions as `INVALID_INPUT`: DB timeouts or state-store failures are infrastructure problems needing separate handling.

## 14. Bounded Concurrency and Backpressure During Cancellation

A system may span thousands of partitions; never spawn one thread per event or hold unbounded `Future`s and in-flight buffers.

Safeguards:

- Fixed-size worker pools and bounded task queues.
- Semaphores limiting concurrent network/DB calls.
- Bounded connection pools with timeouts.
- Limits on chunks, buffer bytes, and state retention age.
- Separate job deadlines, per-I/O timeouts, and cancellation grace periods.
- Retries with exponential backoff, jitter, quotas, and idempotency.
- Metrics for active workers, queued tasks, shutdown lag, and leaked resources.

### Backlog illustration

Source ingests **10,000 events/s** while sink commits **8,000 events/s**. Without throttling, backlog grows at 2,000 events/s—reaching **120,000 events after 60 seconds**. No `cancel()` call turns unpersisted queued events into processed data.

When canceling a stage, queued messages must remain replayable or be durably saved. Never clear queues while advancing cursors past unapplied records.

### Cancellation storm

When a shared dependency fails, hundreds of tasks may cancel and immediately retry together, hammering the recovering service.

- **Circuit breaker:** temporarily halt requests to failing dependencies.
- **Bulkhead:** isolate resources per group so one branch cannot starve others.
- **Retry budgets and jitter:** stagger retry attempts instead of firing simultaneously.
- **Failure scope:** cancel only dependent tasks, leaving independent subsystems running.
- **Fencing:** old workers may still run when new attempts launch; only the valid owner commits.

## 15. Distributed: Interrupting One Thread Does Not Stop Remote Workers

Across multiple JVMs/containers, a coordinator cannot use local `Thread.interrupt()` to stop a remote task. You need a distributed cancellation protocol:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A
    participant B as Worker B
    participant S as Staging/Sink
    B-->>C: Required branch FAILED
    C->>A: Cancel(runId, epoch=12)
    C->>B: Cancel(runId, epoch=12)
    A->>A: Stop intake, rollback, close
    A-->>C: STOPPED + safe progress
    C->>S: Fence older epoch
    C->>C: Mark run FAILED
    C->>C: Plan retry with new attempt
~~~

Typically required:

- **`RunId`:** identifies the entire execution run.
- **`TaskKey`:** logical identifier of a chunk or partition.
- **`AttemptId`:** distinguishes retry attempts.
- **Epoch/fencing token:** blocks old workers from writing after losing ownership.
- **Heartbeat/lease:** detects whether a worker remains alive and valid.
- **Cancellation ACK:** confirms stop and reports safe progress.
- **Terminal decision:** `FAILED/CANCELLED/COMPLETED` with reason.

Cancel commands can drop on the network. Never wait forever; coordinators enforce deadlines, lease expirations, fencing, and rescheduling. Old workers may still compute in RAM, yet **sinks must reject late commits** from stale epochs.

### Rebalance and recovery

When partition/key ownership shifts, state and source positions must restore from one consistent checkpoint. Two workers writing the same aggregate due to ownership races cause double counts or stale overwrites.

Never assume respawning a task on another host gives exactly-once effects by itself. Source dedup, state consistency, fencing, and sink idempotency must hold per contract.

## 16. Cancel Cannot Undo Committed Side Effects

Distinguish three kinds of effects:

1. **In-RAM results only:** safe to discard candidates on branch failure.
2. **Unpublished staging:** retain/retry or clean up by `runId` after verifying no old writers remain.
3. **Committed side effects:** DB commits, emitted events, API calls, emails, or business transactions; cancellation cannot recall them.

| Side effect | Control strategy |
| --- | --- |
| Keyed data upserts | Version checks + idempotent retries |
| Append logs | `OperationId` and deduped materialization |
| Multi-table same-DB updates | Single ACID transaction where supported |
| DB mutation needing event emission | Transactional outbox + consumer idempotency |
| Multi-service distributed workflows | Stateful sagas / compensation |
| Batch reports | Staging + validation + atomic publish |
| Notifications | Delivery records, provider idempotency keys |

### Transactional outbox and cancellation

If a worker commits a business mutation alongside an outbox record and then gets canceled before publishing the message, **never delete committed outbox rows** during cleanup: an independent publisher must still forward them so downstream stays consistent with committed state.

If the publisher sends successfully yet loses the ACK, a retry sends a second message; consumers still need idempotency. That is a delivery-protocol property, not a cancellation bug.

### Rollback vs. compensation

**Rollback** aborts an **uncommitted** transaction within a DB's atomicity boundary. **Compensation** is a new forward business action offsetting an already-committed effect, which may need retries and auditing. Never assume subtracting an amount or firing a cancel event automatically reverses all side effects.

In pipelines handling real payments, compensation must follow approved business rules and authorization; this lesson only distinguishes the operational semantics.

## 17. Measuring and Alerting on the Cancellation Lifecycle

Do not count only exceptions. When a branch fails, operators need to know **how long stopping took**, **which resources stayed held**, **whether side effects leaked post-cancel**, and **whether chunks were skipped**.

| Metric/field | What it measures | Notes |
| --- | --- | --- |
| `task_started_total` | Attempts started | Not unique logical tasks |
| `task_succeeded_total` | Attempts completed | Does not mean report published |
| `task_failed_total{reason}` | Attempts failed | Keep `reason` bounded in cardinality |
| `task_cancel_requested_total` | Cancel requests sent | Not equivalent to stopped tasks |
| `task_cancel_confirmed_total` | Workers confirming stop | Distinguish termination from cleanup |
| `task_cancel_latency_seconds` | Request → task stopped | Track p50, p95, p99 |
| `task_unresponsive_after_cancel` | Tasks breaching cancel deadline | Trigger alert and fencing |
| `open_resources{type}` | Held connections/files/permits | Track resource ownership |
| `executor_active_workers` | Workers still running | Compare against finished task counts |
| `executor_queued_tasks` | Tasks waiting in queue | Drives backpressure |
| `output_rejected_stale_epoch_total` | Sink rejections of old writers | Detects ownership races |
| `batch_incomplete_shards` | Required shards not yet PASS | Gate before publishing |
| `checkpoint_failures_total` | Failed checkpoints | Never assume state committed |
| `sink_retry_total` | Write retries | May exceed logical effects |
| `state_restore_duration_seconds` | Recovery duration | Track recovery SLOs |
| `staging_orphaned_bytes` | Unowned temp output volume | Clean up in a controlled manner |

**Separate attempts from logical effects:** two attempts may process the same chunk under retry, yet only one logical result publishes. `task_cancel_requested` can transiently exceed `task_cancel_confirmed`; do not alert on leaks from an instantaneous gap without a grace period, yet alert if the gap persists.

### What an error record should contain

~~~text
runId
taskKey
attemptId
workerId
epoch
inputSnapshotId
sourceRange
ruleVersion
failureClass: DATA | TRANSIENT | SYSTEM | CANCELLED
failureReasonCode
firstFailureAt
cancelRequestedAt
stopConfirmedAt
resourceCleanupStatus
checkpointId / safeProgress
stagingRevision
publishState: NOT_PUBLISHED
retryPolicyDecision
~~~

Never put raw payment payloads, credentials, or customer IDs in metric labels. Detailed investigative fields belong in access-controlled audit logs with retention. Preserve primary causes plus suppressed cleanup exceptions.

## 18. Invariants and Failure Test Matrix

### Invariant 1 — Batch report publishes only when all required shards pass

Let R be the required shard set and S the confirmed successful shards for the exact same input snapshot and `ruleVersion`. Under all-or-nothing batch policy:

\[
\mathrm{publishAllowed}
\iff R\subseteq S\ \land\ \mathrm{validation}=PASS.
\]

In the fixture, R={A,B,C}. On the bad-C run, publication stays blocked even if A and B succeeded. On the fixed-C run, all three pass and total is 360.00 USD.

A canceled `Future` is not in S. An in-RAM `Part` may still need staging/commit and validation before counting as succeeded at the durable boundary.

### Invariant 2 — Zero leaked managed resources

Once a task group has **fully confirmed termination**:

\[
N_{\mathrm{resourcesOpened}}
-
N_{\mathrm{resourcesClosed}}
=
N_{\mathrm{resourcesStillOwned}}.
\]

In the demo, after every run ends and all workers terminate, live simulated resources must equal **0**. If `awaitTermination` times out, the system **cannot** claim the right-hand side is 0; mark `ESCALATED` or isolate rather than faking a clean PASS.

### Invariant 3 — Cancellation never advances progress past durable output

A source range `[start,end)` commits as complete only after all mandatory effects reach durability or receive valid terminal decisions per policy. Never use a failed worker's highest processed index as the committed cursor.

Across parallel chunks, the frontier advances strictly across the **contiguous committed prefix**, never jumping over a failed middle chunk.

### Invariant 4 — Retries never multiply logical effects

If task key K runs a second time after a crash:

\[
\mathrm{effects}(\mathrm{retry}(K))
=
\mathrm{effects}(K)
\]

in the final business view, even though processing attempts exceed 1. This relies on stable output keys, idempotent/transactional sinks, or dedup—not `Thread.interrupt()`.

### Mandatory test matrix

| Scenario | Expectation |
|---|---|
| All three shards succeed | Merges cleanly to 150+120+90=360 USD |
| C has `amount=abc` | C fails; zero final Report returned |
| A/B still running when C fails | Cancellation sent; tasks stop cooperatively and close resources |
| A finishes right as C fails | Never publishes partial A |
| C fails before A/B start | Queued futures never create effects |
| `Future.cancel(true)` returned | Still verifies worker termination/cleanup |
| Task ignores interruption | Cancel deadline expires; marks ESCALATED and fences |
| `Thread.sleep` interrupted | Cleanup runs and loop stops before next row |
| Uninterruptible blocking I/O | Request timeout/close/circuit breaker or isolation triggers |
| `close()` also throws | Preserves original failure with suppressed cleanup error |
| `Semaphore.acquire` interrupted | Never releases permit when acquire failed |
| Lock held when task fails | Unlocked in `finally` by owner |
| Cancel before DB COMMIT | Rollback or zero durable output |
| Cancel after DB COMMIT, before ACK | Idempotent retry; no imaginary rollback |
| Consumer acks source before sink | Test flags risk of lost logical effects |
| Old worker writes after lease loss | Sink rejects stale epoch |
| Two attempts for same `taskKey` | Single logical output; controlled conflict/fencing |
| Middle chunk fails, later chunk commits | Contiguous frontier stops before gap |
| Quarantine sink fails | Never acks invalid input as cleanly decided |
| Optional metrics branch fails | Main business flow proceeds per policy |
| Required validation branch fails | Blocks final publish |
| Shutdown incomplete before deadline | Refuses to report all resources released |
| Backpressure fills queue | No silent drop of acked data; bounded buffering/retry |
| Slow watermark and canceled task | Never falsely finalizes incomplete windows |
| Rebalance during cancellation | Keyed state/offsets and fencing respect epochs |
| Full replay from checkpoint | Logical result matches uninterrupted run on same snapshot |
| `ruleVersion` shifts after failure | New run tracks provenance without mixing incompatible state |

### Ordered fault injection

To test realistic lifecycles:

1. Fail a shard **before opening resources**.
2. Fail immediately **after opening resources**, before reading rows.
3. Fail mid-parse/normalize after several rows.
4. Fail after computing results, before returning the `Future` value.
5. Interrupt the coordinator while awaiting completion.
6. Run an uncooperative task that ignores interrupts past the cancel deadline.
7. Time out the sink when the transaction may already have committed.
8. Fail inside `close()`/`rollback()`, verifying the primary exception survives.
9. Have an old worker submit output after the epoch advances.
10. Replay the same source range, verifying exact logical output with zero duplication.

Tests must verify **business outputs, resource lifecycles, source progress, and sink state**; asserting only that an exception was thrown is insufficient.

## 19. Progressive Practice Exercises

### Exercise 1 — Separating failure domains

Given a pipeline with three branches: normalize payments, join product category, and emit auxiliary metrics. Classify each as required, optional, retryable, or quarantinable under a defined output contract.

**Pass criteria:** avoids blanket cancel-all across every branch, while never publishing results missing required branches as complete.

### Exercise 2 — Handling `InterruptedException` properly

Write a 10,000-row processing loop. Add chunk-level interrupt checks, simulated sleep, and `finally` resource cleanup. Then try catching `InterruptedException` without restoring or propagating it.

**Pass criteria:** explains why swallowing interrupts prevents timely stops and shows how cancellation signals propagate back to the coordinator.

### Exercise 3 — Running the Java 17 demo

Compile `CancelSiblingTasksDemo` and run both passes: C failing on `amount=abc` and fixed C at `90.00`. Vary A/B sleep durations to trigger different completion orders.

**Pass criteria:** failed run yields no `Report` regardless of thread order; successful run counts 6 events totaling `360.00` with `liveResources=0` after all workers terminate.

### Exercise 4 — Testing branch timeouts

Build a `Callable` sleeping past the group deadline. Test `Future.get(timeout)` and `cancel(true)`. Observe the `Future`'s canceled state versus when the worker's `finally` block actually executes.

**Pass criteria:** never equates cancel-requested with cleanup-confirmed; enforces deadlines, `awaitTermination`, and `ESCALATED` when workers fail to stop.

### Exercise 5 — Transactions and cursors

A file chunk holds 500 rows; a DB transaction writes normalized records and `processed_chunk`. Inject a crash after DB write before advancing cursor, and after cursor before DB write in a broken design.

**Pass criteria:** identifies double-count and data-loss risks; proposes transactional or idempotent retry boundaries.

### Exercise 6 — Resource pools and permits

Use a `Semaphore` capping catalog API calls at 4. Deliberately cancel tasks while waiting on `acquire`, after acquiring, and during API timeouts.

**Pass criteria:** never leaks or inflates permits; includes backoff, timeouts, closes, and open-handle metrics.

### Exercise 7 — Partitioned distributed worker

Worker A still writes staging after the coordinator received C's failure and bumped the epoch. Design `(runId, taskKey, attemptId, epoch)` keys and sink validation.

**Pass criteria:** stale writer is rejected; fresh run never mixes stale worker outputs even when cancel ACKs drop.

### Exercise 8 — Combining streaming and checkpoints

A payment event updated a window aggregate before the sink wrote the revision. Worker crashes and the event replays. Design keyed state, `eventId` dedup, checkpoints, source acks, and idempotent outputs so money never doubles.

**Pass criteria:** restored window total matches uninterrupted runs, and side outputs stay durably confirmed or retryable.

## 20. Checklist for Canceling Tasks and Reclaiming Resources on Branch Failure

- [ ] Defined required vs. optional branches and explicit failure domains.
- [ ] Specified fail-fast, wait-all, quarantine, or labeled-partial policies.
- [ ] Never publish a report missing a required shard as complete.
- [ ] Recorded `runId`, `taskKey`, `attemptId`, input snapshot, `ruleVersion`, and output revision.
- [ ] Coordinator owns executor and `Future` lifecycles.
- [ ] Tasks cooperatively check interrupt/cancellation tokens at safe points.
- [ ] Never swallow `InterruptedException` and keep processing as if nothing happened.
- [ ] Never treat `Future.cancel(true)` as proof the thread has exited.
- [ ] Never expect `CompletableFuture.allOf` to cancel sibling branches.
- [ ] Separate overall deadlines, I/O timeouts, and cancellation grace periods.
- [ ] Resource owners wrap files, streams, DB handles, permits, and locks in `try-with-resources`/`finally`.
- [ ] Never release permits on failed `acquire`; never unlock another thread's lock.
- [ ] Never hold locks across unbounded I/O.
- [ ] Preserve root exceptions alongside suppressed cleanup errors.
- [ ] Close/drain queues with policies that never drop acked data.
- [ ] Commit source progress no further than durable output/state.
- [ ] Checkpoints capture consistent state, progress, and window/join metadata.
- [ ] Isolate staging from published revisions; enforce quality gates before publishing.
- [ ] Sinks use idempotent output keys or transactions for safe retries.
- [ ] Use outbox/compensation for side effects outside transaction boundaries.
- [ ] Distributed runs enforce leases/epochs/fencing against late stale commits.
- [ ] Bounded concurrency, backpressure, and retry budgets protect resources.
- [ ] Monitoring separates cancel requested from stopped/cleaned confirmed.
- [ ] Tested crashes and races before/after COMMIT, ACK, publish, and `close()`.
- [ ] Mark `ESCALATED` when workers fail to stop; never fake a cleanup PASS.
- [ ] Reconcile results over the same snapshot once all required branches pass.

**Key point:** **Task cancellation** requests stopping a unit of work within a defined failure domain; **resource reclamation** is the responsibility of tasks and coordinators and may need time, deadlines, or fencing to complete. In DATA_PROCESSING, a failing branch requires more than catching exceptions: you must safeguard source progress, state, transactions, sinks, and publication. Java 17 `ExecutorService`, `Future`, `try-with-resources`, and Collections/Stream API express these mechanics within one JVM; across batch, streaming, and distributed processing, add checkpoints, idempotency, backpressure, ownership, and fault testing to **neither publish incomplete data** nor **lose or duplicate data during recovery**.
