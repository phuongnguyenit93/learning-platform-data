# Limiting Concurrent Executing Tasks

A DATA_PROCESSING pipeline typically reads records, normalizes, filters, transforms, groups, joins, and aggregates them, then writes results to a database, object store, or external service. Increasing parallel task execution can utilize CPU cores and hide I/O wait times. However, **more tasks do not automatically mean more completed results**. If 2,000 concurrent requests hit a database that stably handles 50, waiting connections, timeouts, retries, and memory can grow faster than throughput. Conversely, setting the limit too low leaves resources idle and lets backlogs grow.

In the **Load Regulation** chapter, this lesson explains how to determine and enforce **concurrency limits**. The focus is not only picking a number, but defining **when a task starts, when it finishes, who gets permission to take more work, what happens when saturated, and how data correctness is preserved under retries or crashes**. Examples use Java 17, Java Collections, and the Stream API, alongside batch, streaming, and distributed models.

> **Principle:** place limits at the **boundary of the resource actually needing protection**. A task that has dispatched an asynchronous request without receiving a result may still occupy downstream resources even after the calling Java thread returns.

## 1. Defining Tasks, Running Work, and Pending Work

Suppose an order-enrichment stage calls an inventory API. Three very different counts can exist:

| State | Example | Counts as Executing? |
|---|---|---|
| **Queued** | 100 orders entered a queue but haven't called the API yet | No, if concurrency means active API calls |
| **Active / running** | 8 tasks currently executing code on an executor | Yes, for Java task limits |
| **In-flight downstream** | 20 API requests sent without final responses yet | Yes, for concurrent request limits even if caller threads are free |
| **Completed locally** | A map step's `CompletableFuture` completed | Not necessarily committed at the sink |
| **Committed / acknowledged** | Target confirmed result per durability contract | Can close that request's responsibility |

A specific application may define “in-flight” to include queued + running; another counts only dispatched requests. **Explicitly document metric and permit definitions.** In this lesson:

- `queuedTasks` = tasks admitted but not started running yet.
- `activeTasks` = tasks currently running inside the executor.
- `inFlightWrites` = external writes initiated whose completion outcome is still unknown.
- `unfinishedTasks` = queued + active + unfinished async steps if part of the same unit of work.

A limit of `maxActiveTasks=4` **does not** automatically limit `queuedTasks` or API calls launched via `thenCompose`. Likewise, `maxQueuedTasks=100` says nothing about how many sockets and connections workers hold open.

## 2. Three Commonly Confused Controls: Concurrency, Rate, and Queue

| Mechanism | Question Controlled | Example | Does Not Guarantee |
|---|---|---|---|
| **Concurrency limit** | At most how many tasks execute at the same instant? | At most 8 incomplete API requests | Does not cap at 8 requests/second |
| **Rate limit** | How many tasks may start within a time window? | At most 100 requests/second | Does not cap in-flight count when each request is slow |
| **Queue capacity** | How many tasks may wait before blocking/rejecting? | At most 200 waiting records | Does not bound wait time or byte size |

For instance, a system receives exactly 100 requests/second. When each takes 0.05 seconds, average active requests hover around 5. If latency jumps to 2 seconds, the same 100 requests/second can yield roughly **200 concurrent requests**. Limiting rate without limiting concurrency can exhaust connections when downstream slows down.

Conversely, capping concurrency at 8 when requests finish in 10 ms lets the system fire hundreds of requests per second, blowing past partner rate quotas. When upstream/downstream contracts require both, use **two independent regulators**.

### Fourth Control: Bytes / In-Memory State

A 200-element queue might occupy a few KiB for tiny records, or hundreds of MiB if each item carries a huge payload. Task limits must pair with **byte limits**, record age, active group/window counts, and pending join state. Cutting active tasks from 20 to 5 can bloat queues if the source keeps emitting unboundedly.

## 3. Why Running Too Many Tasks Slows the Pipeline Down

Common causes:

1. **CPU contention:** more CPU-bound tasks than cores increase context switching and cache misses.
2. **Connection pool contention:** 100 requests fighting over 10 connections just create waiters without proper admission control.
3. **Heap and GC growth:** each task holds inputs, buffers, stacks, intermediate results, and metadata.
4. **Downstream saturation:** DBs, APIs, brokers, or file stores suffer steep latency spikes past optimal thresholds.
5. **Retry amplification:** tasks time out and retry together; thousands of retries hammer a weakened service.
6. **Head-of-line blocking:** a few slow requests hog slots while fast tasks wait.
7. **Heavy checkpoints/restores:** large state, buffers, and in-flight results hinder consistent snapshots and lengthen restarts.
8. **Hot keys / lock contention:** many tasks racing to update the same `customerId` or creating huge join fan-outs.

Over-concurrency causes **concurrency collapse**: inputs keep rising, active slots stay pegged at max, latency and retries climb, yet commits/second drop. Measure **sink-confirmed throughput**, not “active threads” or “requests dispatched”.

## 4. Estimating Initial Limits From Rate and Latency

In steady state, Little's Law gives the average relationship:

\[
L=\lambda\times W
\]

where `L` is **average work items inside the measured system**, `\lambda` is average completion rate, and `W` is average residence time inside **that exact system**. Measuring `W` from API call start to confirmation makes `L` the in-flight API requests, **excluding** pre-call queues.

Example:

| Quantity | Illustrative Value |
|---|---:|
| Target downstream throughput | 400 commits/second |
| Average write latency | 0.2 seconds |
| Corresponding average in-flight | 400 × 0.2 = **80** |
| Initial test limit | Try near 80, then measure and tune |

**80 is not a fixed answer.** It is merely an average estimate for a specific load, latency distribution, request size, and service setup. If p99 latency is 3 seconds, some requests hold slots much longer; if downstream allows only 50 connections, 80 concurrent waiters may not help. Measure `p50/p95/p99`, throughput, errors, and actual capacity.

### CPU-Bound vs. I/O-Bound Limits Differ

- **CPU-bound** (complex parsing, encryption, compression, sorting): start testing near available CPU cores for the stage, leaving room for GC and co-located services. Adding endless threads will not compute faster.
- **Blocking I/O** (JDBC, network file reads, synchronous HTTP): needs enough threads to hide wait time without exceeding connection pools, memory, and downstream limits.
- **Asynchronous I/O** (async HTTP, non-blocking clients): one thread can drive many requests; bound **in-flight operations**, not thread counts.
- **Stateful keyed operators**: one key may need sequential updates to preserve state even as other keys run in parallel.

Never apply `maxThreads = throughput × latency` blindly. First define which phases `latency` covers and whether you are bounding threads, API calls, chunks, or transactions.

## 5. Admission Lifecycle of a Task

A typical lifecycle:

```text
SOURCE (retains replay capability)
    |
    v
[validate / normalize / estimate resource]
    |
    v
[admission check] --- insufficient slots ---> backpressure / retry / reject
    |
    v
[bounded queue] ------ not started yet -----> queued
    |
    v
[running task] ------- active slot ---------> transform / compute
    |
    v
[async sink request] -- in-flight ----------> await durable ack
    |
    v
[commit confirmed] -------------------------> output completed
    |
    v
[checkpoint / ack source when safe]
```

Clarify:

- At which boundary do you **acquire** a permit? Before executor submission, before HTTP dispatch, or at operator entry?
- When do you **release** a permit? When the Java method returns, when the future completes, when the sink commits, or after receiving a retryable failure?
- Who owns **rejected** tasks? Source, durable retry queue, or a persisted error branch?
- Does a **timeout** actually cancel the remote operation? If not, releasing the permit immediately can exceed the intended remote concurrency cap.
- On **crash/restart**, can durably written tasks be reprocessed? How do idempotency keys and checkpoints protect them?

### Active Execution Limit Differs From Admitted Work Limit

An executor with 4 workers and a queue of 8 can hold **4 running tasks and 8 waiting tasks** under saturation. The active limit is 4, yet unfinished admitted work is 12. If the requirement is “never admit more than 4 unresolved tasks”, setting pool size to 4 **is insufficient**: enforce admission quotas across queue + in-flight or reject the 5th task.

Do not name a single variable `maxConcurrent` and assume it covers all three concepts. Names and metrics should separate **active execution**, **admitted work**, and **downstream in-flight**.

## 6. Choosing Throttling Tools in Java 17

| Tool | Mechanism | Best Fit | Warning |
|---|---|---|---|
| `ThreadPoolExecutor` (`core=max=C`) | At most C concurrent tasks in pool | Blocking/CPU work in one JVM | Queue must be bounded; explicit rejection policy |
| `ArrayBlockingQueue` | Bounds waiting task count | Producer/worker buffer | Does not bound bytes or durability |
| `Semaphore` | Bounds active permits | Resource/request caps, including async | Acquire/release lifecycle must cover errors |
| `CompletableFuture` | Models async completion | Async HTTP/DB and callback pipelines | Does not enforce concurrency limits itself |
| `BlockingQueue.put/take` | Blocks producer when queue full | Blocking threads supporting backpressure | Never block event loops; handle interrupts |
| `Flow.Subscription.request(n)` | Consumer requests items by demand | Backpressured Reactive Streams | Demand does not automatically equal unfinished tasks |
| Rate limiter / token bucket | Throttles initiation rate | Partner API RPS quotas | Does not bound concurrently running requests |
| Keyed partition / actor | Per-key state owner | Aggregation, dedup, windows, joins | Doesn't cap global load; needs quotas and checkpoints |

**In Java 17**, examples use platform threads and `java.util.concurrent`. Do not project virtual-thread assumptions from newer Java releases onto Java 17.

### Executor Configuration Pitfalls

```java
import java.util.concurrent.Executors;

var executor = Executors.newFixedThreadPool(4);
```

This creates **4 fixed workers**, yet its default queue has **effectively unbounded item capacity**. If the source submits faster than 4 workers drain, queued `Runnable`s can grow enormously. Use `ThreadPoolExecutor` with a bounded queue or a dedicated admission layer to protect memory.

Another trap: configuring `ThreadPoolExecutor` with an unbounded queue and `maximumPoolSize=100` **will not scale up to 100 workers** as expected, because executors typically enqueue after reaching core size rather than spawning extra threads while queue space remains. Know exact `corePoolSize`, queue, and rejection policy rules.

## 7. Java 17: Bounding Both Running Tasks and Queue

This example builds a batch computation stage: reading `WorkItem`s with row ID, units, and unit price in cents; `transform` produces `WorkResult`. Each result only indicates **in-JVM computation finished**, not durable output. Bounds:

- At most `maxActive=4` Runnables executing on the executor.
- At most `maxQueued=8` Runnables admitted and waiting.
- When full and workers are busy, `AbortPolicy` rejects observably; **never** silently drops work.

### Standalone Java 17 Class

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedTasksExample {
    record WorkItem(String rowId, long units, long unitPriceCents) {}
    record WorkResult(String rowId, long lineTotalCents) {}

    static final class BoundedProcessor implements AutoCloseable {
        private final ThreadPoolExecutor executor;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();

        BoundedProcessor(int maxActive, int maxQueued) {
            if (maxActive <= 0 || maxQueued <= 0) {
                throw new IllegalArgumentException("Limits must be positive");
            }
            executor = new ThreadPoolExecutor(
                maxActive,
                maxActive,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxQueued),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }

        CompletableFuture<WorkResult> submit(WorkItem item) {
            if (item == null || item.rowId() == null
                    || item.rowId().isBlank()
                    || item.units() < 0
                    || item.unitPriceCents() < 0) {
                throw new IllegalArgumentException("Invalid work item");
            }

            CompletableFuture<WorkResult> result =
                new CompletableFuture<>();
            try {
                executor.execute(() -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);
                    try {
                        long cents = Math.multiplyExact(
                            item.units(), item.unitPriceCents()
                        );
                        result.complete(new WorkResult(
                            item.rowId(), cents
                        ));
                    } catch (RuntimeException error) {
                        result.completeExceptionally(error);
                    } finally {
                        active.decrementAndGet();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                // Item must not be considered processed.
                result.completeExceptionally(rejected);
            }
            return result;
        }

        int runningTasks() {
            return active.get();
        }

        int peakActiveTasks() {
            return peak.get();
        }

        int queuedTasks() {
            return executor.getQueue().size();
        }

        @Override
        public void close() {
            // Stop accepting new tasks; does not prove all tasks finished.
            executor.shutdown();
        }
    }

    public static void main(String[] args) {
        try (BoundedProcessor processor = new BoundedProcessor(4, 8)) {
            List<CompletableFuture<WorkResult>> futures =
                new ArrayList<>();
            for (int i = 0; i < 10; i++) {
                futures.add(processor.submit(
                    new WorkItem("row-" + i, 2L, 150L)
                ));
            }

            int completed = 0;
            int rejected = 0;
            for (var future : futures) {
                try {
                    WorkResult row = future.join();
                    if (row.lineTotalCents() != 300L) {
                        throw new AssertionError("Wrong result");
                    }
                    completed++;
                } catch (CompletionException failure) {
                    if (failure.getCause()
                            instanceof RejectedExecutionException) {
                        rejected++;
                    } else {
                        throw failure;
                    }
                }
            }

            if (processor.peakActiveTasks() > 4
                    || completed + rejected != futures.size()) {
                throw new AssertionError("Concurrency contract violated");
            }
            System.out.printf(
                "done=%d, rejected=%d, peak=%d%n",
                completed, rejected, processor.peakActiveTasks()
            );
        }
    }
}
```

In this program, we **do not assert** how many tasks get rejected when submitting 10 items: workers might finish fast enough that the queue never fills. The structural guarantee is at most 4 concurrently executing tasks and at most 8 queued tasks. To deterministically test rejection, deliberately hold workers busy with synchronization primitives, as shown in the testing section later.

### Limitations to Remember

1. `ThreadPoolExecutor` bounds tasks **within one JVM**; it does not bound workers on other hosts.
2. The queue bounds **Runnable count**, not item bytes or records retained by consumers.
3. `CompletableFuture.join()` signals computation completion only; no database write or sink commit happened.
4. Crashes/replays can re-deliver items. Preventing double counting requires `eventId`, output keys/idempotency, and matching checkpoints.
5. `close()` here only calls `shutdown` without awaiting completion; `main` awaited the admitted futures instead. Production code needs shutdown draining, timeouts, and handling unfinished tasks.
6. `AbortPolicy` exposes overload, yet callers must retain un-admitted items for retry/backpressure or fail the batch. Catching and ignoring rejections **loses** data.
7. `peakActiveTasks` verifies the **Runnable execution** boundary, not async HTTP requests dispatched inside those Runnables.

## 8. `Semaphore`: Bounding Resources at the Exact Stage

If one thread pool handles mixed work, you might want to cap **4 active DB writes** without capping all parsing/normalization. A `Semaphore` represents DB write slots.

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class SynchronousDbGate {
    private final Semaphore slots;

    SynchronousDbGate(int maxConcurrentWrites) {
        if (maxConcurrentWrites <= 0) {
            throw new IllegalArgumentException("Invalid limit");
        }
        slots = new Semaphore(maxConcurrentWrites);
    }

    void writeWithLimit(Runnable blockingWrite)
            throws InterruptedException {
        if (!slots.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("DB_WRITE_CAPACITY");
        }
        try {
            blockingWrite.run(); // Synchronous call; returns only when done.
        } finally {
            slots.release(); // Even if write throws an exception.
        }
    }
}
```

**Call `tryAcquire` before I/O**, and release in `finally`. If slots are exhausted, the producer waits at most 200 ms and gets an explicit failure instead of exceeding write quotas. If interrupted while waiting, `InterruptedException` propagates so the coordinator can halt cleanly rather than swallowing interrupts and accepting unbounded work.

### Notes on Fairness and Deadlines

`new Semaphore(limit, true)` enforces fair queuing for **blocking acquire operations**; however, it does not replace per-tenant quotas or guarantee system-wide fairness, and zero-timeout `tryAcquire()` can barge past fairness per Java semantics. If a request has a 300 ms deadline and already waited 200 ms for a permit, never blindly grant it another 300 ms downstream without tracking the **end-to-end timeout budget**.

**Important:** in the synchronous example, `blockingWrite.run()` returning might still mean **buffered locally** depending on the adapter. `Semaphore` bounds concurrent `run()` calls, **not** durable commits. Checkpoint protocols must still rely on real sink ACKs.

## 9. Asynchronous I/O: Hold Permits Until Final Outcome

A common bug is bounding only **request dispatch**:

```java
// WRONG BOUNDARY: permit released right after starting request.
slots.acquire();
try {
    sink.writeAsync(payment); // Returns future immediately while remote runs.
} finally {
    slots.release();          // Lets other requests exceed in-flight cap.
}
```

If 1,000 async calls dispatch in milliseconds, `Semaphore(4)` above fails to stop hundreds of unfinished remote requests. The right boundary **holds the permit from request start until the callback confirms that request's final outcome**.

### Java 17: Limiter for Asynchronous Writes

The sink adapter should return a `CompletionStage<CommitReceipt>` that succeeds only when the sink confirms persistence per its **durability contract**. The limiter does not provide durability; it enforces **admission/in-flight limits**.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Function;

record PaymentToWrite(String eventId, long amountCents) {}
record CommitReceipt(String eventId, String commitReference) {}

final class AsyncCommitLimiter {
    private final int limit;
    private final Semaphore inFlight;

    AsyncCommitLimiter(int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        this.limit = limit;
        this.inFlight = new Semaphore(limit);
    }

    CompletableFuture<CommitReceipt> submit(
            PaymentToWrite payment,
            Function<PaymentToWrite, CompletionStage<CommitReceipt>> sink) {
        Objects.requireNonNull(payment, "payment");
        Objects.requireNonNull(sink, "sink");
        if (payment.eventId() == null
                || payment.eventId().isBlank()
                || payment.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid payment");
        }

        if (!inFlight.tryAcquire()) {
            // Request was never started. Caller retains retry ownership.
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("SINK_IN_FLIGHT_LIMIT")
            );
        }

        CompletionStage<CommitReceipt> stage;
        try {
            // Dispatch request ONLY AFTER acquiring a slot.
            stage = Objects.requireNonNull(
                sink.apply(payment), "sink returned null stage"
            );
        } catch (RuntimeException error) {
            inFlight.release(); // Synchronous error before returning a stage.
            return CompletableFuture.failedFuture(error);
        }

        CompletableFuture<CommitReceipt> result =
            new CompletableFuture<>();
        stage.whenComplete((receipt, error) -> {
            // When callback runs, the stage reported completion.
            inFlight.release();
            if (error != null) {
                result.completeExceptionally(error);
            } else if (receipt == null
                    || !payment.eventId().equals(receipt.eventId())
                    || receipt.commitReference() == null
                    || receipt.commitReference().isBlank()) {
                result.completeExceptionally(
                    new IllegalStateException("INVALID_COMMIT_RECEIPT")
                );
            } else {
                result.complete(receipt);
            }
        });
        return result;
    }

    int inFlightCount() {
        return limit - inFlight.availablePermits();
    }
}
```

**How it works:** `sink.apply` is called only after obtaining a permit. If the adapter throws before returning a stage, the limiter releases the permit. Once a stage is returned, the permit remains held until `whenComplete` runs, whether it succeeds or fails. The returned future **does not succeed** if the receipt is missing or mismatches `eventId`.

### Deterministic Example With Fake Futures

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;

AsyncCommitLimiter limiter = new AsyncCommitLimiter(2);
CompletableFuture<CommitReceipt> remoteA = new CompletableFuture<>();
CompletableFuture<CommitReceipt> remoteB = new CompletableFuture<>();

var a = limiter.submit(
    new PaymentToWrite("e1", 1000),
    p -> remoteA
);
var b = limiter.submit(
    new PaymentToWrite("e2", 2000),
    p -> remoteB
);
// Two requests dispatched, stages incomplete, inFlightCount() == 2.

var rejected = limiter.submit(
    new PaymentToWrite("e3", 3000),
    p -> CompletableFuture.completedFuture(
        new CommitReceipt(p.eventId(), "commit-3")
    )
);
try {
    rejected.join();
    throw new AssertionError("Expected capacity rejection");
} catch (CompletionException expected) {
    if (!(expected.getCause() instanceof RejectedExecutionException)) {
        throw expected;
    }
}

remoteA.complete(new CommitReceipt("e1", "commit-1"));
remoteB.complete(new CommitReceipt("e2", "commit-2"));

if (!a.join().eventId().equals("e1")
        || !b.join().eventId().equals("e2")
        || limiter.inFlightCount() != 0) {
    throw new AssertionError("Incorrect permit lifecycle");
}
```

This is a **callback simulation** without real network APIs or durable sinks. It directly verifies two properties: (1) a third request is never **dispatched** while two slots are busy, and (2) permits are released when stages complete.

### Timeouts and Cancellation Hold a Crucial Trap

A client-side timeout **does not prove** the server never committed. Calling `future.orTimeout(...)` to fail the future and releasing the permit can leave the actual remote request **still running**. Your cap on real active remote requests **no longer strictly holds**.

When strict remote concurrency caps are required, you need:

- An **acknowledged cancellation** protocol, or a source of truth confirming the request ended;
- A separate quota for **unknown commit outcome** operations awaiting reconciliation;
- Idempotency keys and commit-marker queries before retrying;
- Overall deadlines and provider-enforced bounded cancellation.

Calling `result.cancel(true)` on the wrapper future returned by the limiter **does not automatically cancel** the underlying `CompletionStage` or remote work. In the example, the permit stays held until the original stage finishes; if that stage hangs forever, the slot leaks indefinitely. Production needs real timeouts, actual cancellation, or quarantining unknown states — **never blindly releasing permits and claiming only N remote requests exist**.

## 10. Distinguishing Task Limits From Output and State Limits

A three-stage pipeline:

```text
                    maxActive=8
Input -> [normalize CPU] ------+
                               |
                               v
                         [bounded queue]
                               |
                               v
                         [enrichment API]
                         maxInFlight=16
                               |
                               v
                         [join / aggregation]
                         maxPendingGroups = ...
                               |
                               v
                         [DB sink]
                         maxInFlightWrites=4
```

Setting `maxActive=8` at normalization does not protect the entire pipeline. Each stage uses different resources: CPU, connections, pending join state, window accumulators, and unACKed outputs.

To prevent cross-stage congestion:

- **CPU stage**: pick sensible worker counts and bounded queues; avoid creating millions of `CompletableFuture`s before awaiting.
- **API stage**: use in-flight semaphores and rate quotas if partners cap RPS.
- **Join/window stage**: bound state count, bytes, and pending age by event-time/watermark; never delete needed state just to save RAM.
- **Sink stage**: dispatch only with permits and verify receipts; advance checkpoints only past safely confirmed outputs.
- **Stage boundaries**: when downstream fills, backpressure upstream or preserve durable retry ownership rather than letting queues grow unboundedly.

If an N:M join matches 100 left rows with 50 right rows on the same key, it emits **5,000 results**. Limiting concurrent join tasks does not bound in-flight outputs; buffer and downstream quotas are needed too.

**“Computed” output differs from “durably written” output.** A mapping `CompletableFuture` finishes before the sink write starts, whereas an API future returning “accepted for processing” might mean the target has not committed yet. Tie permit release, state updates, and checkpoints to the right contracted confirmation milestone.

## 11. Finite Batches: Never Spawn Millions of Tasks Before Waiting

A common `CompletableFuture` anti-pattern:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

// Runs fine, but WRONG structure for huge datasets:
List<Integer> source = List.of(1, 2, 3, 4);
var futures = source.stream()
    .map(row -> CompletableFuture.supplyAsync(
        () -> Math.multiplyExact(row, 10)
    ))
    .toList();

CompletableFuture.allOf(
    futures.toArray(CompletableFuture[]::new)
).join();
```

Although `supplyAsync` runs on an executor, this can allocate vast numbers of pending futures and queued tasks; without an explicit executor, `supplyAsync` uses `ForkJoinPool.commonPool` per Java contract. Never rely on the application-wide common pool as a **stage-specific quota**. Calling `allOf(...).join()` **after submitting everything** creates zero backpressure before queues/futures explode.

### `parallelStream()` Is Not a Sink In-Flight Limiter Either

`source.parallelStream().map(...).toList()` helps on finite sets with **pure, CPU-bound** transforms, yet actual parallelism depends on the source, terminal operation, and runtime executor; it does not enforce a **per-downstream-service** quota. Especially if `map` invokes `writeAsync` and returns futures immediately, limiting `map` threads fails to bound incomplete writes. Place an in-flight gate right before the sink call as in Section 9.

Never use `parallelStream().forEach(...)` to mutate an unsynchronized `HashMap`/accumulator. For splittable aggregations, prefer collectors/reductions with valid combiners, keeping event identity and handling update compensations; parallelism does not eliminate replays or make side effects idempotent.

### Keeping Unfinished Tasks Below a Threshold

For batches, `ExecutorCompletionService` can cap submitted-but-uncollected tasks. The snippet below demonstrates **in-JVM computation** only, not durable sink writes:

```java
import java.util.List;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

List<Integer> rows = List.of(1, 2, 3, 4, 5, 6, 7, 8, 9, 10);
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<Long> completed =
    new ExecutorCompletionService<>(pool);

int maxOutstanding = 6; // active + submitted but not yet collected
int outstanding = 0;
long checksum = 0L;
try {
    for (int value : rows) {
        if (outstanding >= maxOutstanding) {
            long done = completed.take().get();
            checksum = Math.addExact(checksum, done);
            outstanding--;
        }
        completed.submit(() -> Math.multiplyExact((long) value, 10L));
        outstanding++;
    }
    while (outstanding > 0) {
        long done = completed.take().get();
        checksum = Math.addExact(checksum, done);
        outstanding--;
    }
} finally {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        pool.shutdownNow();
    }
}
// checksum == 550; at most 6 tasks submitted and uncollected.
```

In Java 17, `Future.get()` throws `ExecutionException` and `InterruptedException`, so this snippet belongs inside a method declaring `throws Exception` or handling those exceptions. **If any task fails or interrupts**, the loop must mark the batch incomplete, retain replay rights, and clean up remaining tasks; `shutdown()` alone does not guarantee complete outputs.

**Why is `newFixedThreadPool(4)` acceptable in this example?** Its default queue has no capacity limit, yet the **caller enforces `maxOutstanding=6` prior to submission**, bounding queued tasks via an external invariant. If that executor were shared with another producer, or another code path bypassed the rule, global queue boundedness would break.

### Finished Chunk Computation Does Not Advance Checkpoints

When a batch reads chunk `[100,200)`, advancing `nextOffset=200` is allowed only after **all chunk outputs and mandatory rejected branches** are confirmed per contract. `Future.get()` succeeding only proves executor calculation completed; it does not replace durable sink receipts. With parallel chunks, checkpoints advance only to the **contiguous confirmed frontier**, never jumping past a retrying chunk just because a later chunk finished.

### Output Cost Must Also Be Bounded

If a task reads 1,000 rows, `flatMap` or an N:M join could emit 100,000 results; capping six tasks does not bound result size. Add **maximum in-flight output rows/bytes**, write incrementally in chunks, and spill if needed. Under tight memory, never accumulate millions of future results in a `List` waiting to publish at the end.

## 12. Streaming: Backpressure Must Reach the Source

In streaming pipelines, producers emit continuously without a global end. If average admission rate `\lambda_{\mathrm{in}}` exceeds processing/commit rate `\lambda_{\mathrm{out}}`:

\[
\Delta \text{backlog} \approx
(\lambda_{\mathrm{in}}-\lambda_{\mathrm{out}})\times \Delta t
\]

assuming nearly steady rates over `\Delta t` with no throttling. Receiving 1,000 events/second while the sink commits 800/second for 5 minutes adds ~**60,000 events** to backlog. Concurrency limits reduce executing tasks, **not** producer emission by themselves.

### Upstream Signals

```text
Broker / source (replayable)
          |
          v
  [decoder / validator]
          |
          v
  [bounded queue]  <--- full
          |              |
          v              v
  [workers / state]   PAUSE / reduce demand / retry later
          |
          v
  [sink concurrency limiter]
          |
          v
  [durable ack -> checkpoint]
```

Streaming systems support **partition pause/resume**, demand-based subscriptions, bounded mailboxes, operator backpressure, connector quotas, or external retry stores. Choose mechanisms matching the actual runtime; never assume Java `Stream`s provide these automatically.

### `Flow.Subscription.request(n)` and In-Flight Counts

In Java `java.util.concurrent.Flow`, a subscriber requests `n` items via `request(n)`. However, **outstanding demand does not automatically equal active HTTP requests**:

- A subscriber might receive one event and fire multiple async operations.
- One event might fan out multiple outputs via joins/`flatMap`.
- An event delivered to the subscriber may still be unfinished at the sink.
- Calling `request(100)` does not cap DB connections at 10.

With async stages, a practical pattern is **issuing new demand only when downstream work quotas have room**, paired with outcome/ACK tracking. If one event spawns multiple requests, budget/quota at the **request level**, not solely by input items.

### Offsets Must Not Run Ahead of Safely Processed Work

Replayable sources can pause when downstream fills. Never commit offsets merely because events entered RAM queues or tasks initiated requests. Crashing after offset commit but before durable sink write loses data; writing sink before offset causes replays, requiring idempotent sinks.

In streaming with checkpointed state, watermarks, and event-time timers, concurrency limits must coordinate with **checkpoint barriers**, unACKed records, and state snapshots. Killing active tasks without controlled completion/cancellation can leave checkpoints inconsistent with emitted outputs.

## 13. Per-Key, Per-Tenant, and Per-Resource Quotas

A job-wide cap of 20 tasks is unfair if one tenant submits 19 slow tasks and leaves everyone else 1 slot. A hot key can tie up every worker on the same key without improving throughput due to state locking.

Design multi-tier quotas:

| Scope | Example | Purpose |
|---|---|---|
| **Global / job** | 100 in-flight requests | Protect total resource budget |
| **Per-worker** | 10 active requests | Prevent one JVM from exhausting threads/connections |
| **Per-tenant** | 4 requests/tenant | Prevent large tenants from starving small ones |
| **Per-key** | 1 active mutation per `orderId` | Protect state/changelog invariants |
| **Per-resource** | 6 writes to DB-X, 12 lookups to API-Y | Respect each downstream dependency's limits |
| **Per-operation** | 2 large file exports | Protect memory/disk-heavy operations |

When acquiring multiple permits, define **acquisition order and release rules** to avoid deadlocks or leaks:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

Semaphore global = new Semaphore(8);
Semaphore tenant = new Semaphore(2); // Example for a specific tenant.

void runForTenant(Runnable operation) {
    if (!global.tryAcquire()) {
        throw new RejectedExecutionException("GLOBAL_LIMIT");
    }
    boolean tenantAcquired = false;
    try {
        if (!tenant.tryAcquire()) {
            throw new RejectedExecutionException("TENANT_LIMIT");
        }
        tenantAcquired = true;
        operation.run();
    } finally {
        if (tenantAcquired) {
            tenant.release();
        }
        global.release(); // Even if acquiring the tenant slot failed.
    }
}
```

This example is **synchronous**; for async operations, hold **both permits until the async outcome finishes**, never releasing immediately upon dispatch. If tasks must acquire multiple resources in different orders, enforce a strict lock-ordering hierarchy or non-blocking rollback/retry so tasks holding quota A never deadlock waiting on quota B.

### Fairness Is Not Just `Semaphore(true)`

Fair semaphores help thread-queuing order for blocking acquires, yet fail to ensure tenant fairness when one tenant submits thousands of consecutive requests. Use **per-tenant queues**, round-robin / weighted fair queuing, per-tenant concurrency limits, and approved priority policies. In business processing, high priority still never justifies skipping low-priority events while committing checkpoints past them.

## 14. Retries, Timeouts, and Load Amplification

When transient failures occur, retries are necessary yet can turn **one** event into multiple concurrent requests:

```text
Event E -> request attempt #1 -> timeout (remote may still be running)
        -> request attempt #2 -> timeout
        -> request attempt #3 -> success

Client observes one business operation.
Remote may have executed more than one attempt.
```

Assigning a fresh `eventId` or idempotency key per retry prevents the target service from recognizing it as the same operation. Raising concurrency to “compensate for timing-out requests” makes load worse when downstream is already struggling.

### Required Retry Policies

1. **Stable idempotency keys** for the same logical operation, honored by the sink for the contracted window.
2. **Bounded retry budgets**: max attempts, total duration, and unknown-outcome in-flight cap.
3. **Backoff with jitter** so workers don't retry in lockstep; avoids retry storms.
4. **Error classification**: invalid inputs or permanent conflicts must not retry endlessly like network glitches.
5. **End-to-end timeouts**: queuing + permit wait + connect + execution + ACK must fit within SLA.
6. **Circuit breakers / overload responses** when downstream stops responding, with controlled recovery probing.
7. **Ownership on rejection**: when denied admission, the source or retry store retains the record; never ACK success.

### Two Limits in a Retry Chain

- **Attempt concurrency:** how many physical requests are currently running.
- **Unfinished business-operation concurrency:** how many logical events await final outcomes across potentially multiple attempts.

If each operation runs at most one attempt at a time, the two limits align closely. If a client library hedges or retries in the background, one operation spawns multiple physical requests; verify client contracts and bound total attempts, not just logical operations.

**Never equate timeout with rollback.** When remote might have committed without returning an ACK, treat state as **UNKNOWN_COMMIT**, query a commit marker or retry idempotently, and never add money again assuming the prior attempt failed.

## 15. Concurrency in Grouping, Joins, and Keyed State

Raising concurrent tasks also affects **state ownership**:

| Stage | How to Scale Concurrency? | Invariant to Preserve |
|---|---|---|
| Pure parse/normalize | Split input; each task produces immutable records | Never share concurrently mutated objects |
| Pure filter | Split by chunk/partition | Same rule/version and preserve error branches |
| Group/aggregate | Local partial aggregation + merge, or keyed owners | No lost updates, no double-counted replays |
| Dedup | Partition by event key or atomic idempotency store | Same event never applies effect twice |
| Window | Key/window owner with state and timers | Correct event time, watermarks, late updates |
| Stream join | Partition by join key and buffer pending sides | Don't drop late matches or mis-multiply N:M |
| Incremental UPSERT/DELETE | Single owner per entity or conditional version update | Old revisions never overwrite newer revisions |

A shared `HashMap` accessed by 8 tasks does not become thread-safe just by lowering concurrency to 4. Concurrent writes still cause **races / lost updates**. Use thread confinement, properly scoped `ConcurrentHashMap.compute`, locks, transactions, or single-writer-per-key routing.

### Multiple Tasks on the Same Key Do Not Speed Up Sequential Updates

If all events update a single order, revisions must apply in version/transition order. Spawning 20 tasks mutating one entity only creates contention; extra workers cannot bypass single-owner sequential logic. To scale, partition by **independent keys** or use associative local pre-aggregation followed by proper merges; never split an ordered patch stream across independent owners expecting state to converge.

### Concurrency Limits and Fan-Out Are Separate Risks

A join with 10 active tasks where each emits 100,000 outputs can still overwhelm the sink and heap. Beyond `maxConcurrentJoins`, bound output counts/bytes, pending items per key, and **simultaneously emitted match pairs**. Never silently truncate matches if completeness is required; apply backpressure/spilling/chunked output or switch join strategies based on cardinality.

## 16. Distributed Systems: Per-Worker Limits Differ From System-Wide Limits

Suppose a 5-worker cluster sets `maxInFlightWrites=8` per worker. When all workers are busy:

\[
\text{possibleClusterInFlight} \le 5\times 8=40.
\]

If the target service allows only **20 concurrent requests cluster-wide**, setting 8 per worker **violates** the global quota. Options:

- Pre-allocate budgets per worker, e.g., 4 per worker when strictly 5 workers share a 20 quota;
- Use a **shared/distributed concurrency limiter** with atomic slot grants, leases/TTLs, and crash handling;
- Use a centralized scheduler dispatching work to committed worker slots with failover and fencing.

### When Workers Autoscale, Quotas Must Rebalance

A static per-worker budget breaks when scaling from 5 to 10 workers: 4 per worker jumps from 20 to 40 total. Recompute budgets or enforce a sufficiently strong global limit.

However, a **central limiter** is not a simple `AtomicInteger` in one JVM. It needs:

- **Atomic** cross-node slot allocation so races never grant the same slot twice.
- Handling dead workers holding permits.
- Lease timeouts to reclaim slots while accounting for **still-running remote requests**.
- **Fencing tokens/epochs** in case an old owner wakes up after losing a slot and tries to write.
- Consistency under network partitions; when uncertain, fail closed or pause rather than exceeding hard quotas.
- Per-node and cluster-wide metrics plus config versions.

### Hard Global Caps vs. Soft Operational Targets

Distinguish:

- **Hard cap:** must never be exceeded, e.g., max downstream connections/licenses; fail closed or wait when slots cannot be proven free.
- **Soft target:** concurrency sweet spot optimizing throughput/latency; tunable as measurements shift.

An eventually consistent coordinator may fit soft targets yet **falls short** for strict hard caps across arbitrary partitions/crashes. Furthermore, an expired coordinator lease does not prove a remote request terminated; know the exact protected resource and its cancellation/status capabilities.

## 17. Dynamic Concurrency Adjustment

Fixed limits are an easy starting point. When downstream shifts by time of day or load, consider **adaptive concurrency limits** driven by observations:

| Signal | If Spiking Unusually, May Indicate |
|---|---|
| `p95/p99 request latency` | Downstream nearing saturation, queuing, or network lag |
| `timeout/error rate` | Overload, network faults, or broken dependency |
| `confirmed throughput` | Concurrency rises while commits plateau |
| `queue oldest age` | Backlog aging steadily |
| `connection pool wait time` | Client thread contention for connections |
| `CPU/GC/memory` | Workers constrained by local resources |
| `retry attempts per operation` | System amplifying load onto dependency |

A control loop can:

1. Set `minLimit`, `maxLimit`, and hard cap per service contract.
2. Start safely and increase gradually while throughput improves within error/latency budgets.
3. Lower limits sharply when p95 latency, timeouts, or queue age climb.
4. Use observation windows, hysteresis, and stabilization periods to prevent flapping.
5. Monitor data quality and retry counts, not speed alone.

For example, **AIMD (additive increase, multiplicative decrease)** grows steadily during stability and cuts proportionally on overload. It is not optimal for every workload; validate with load tests and monitoring rules. **Never exceed hard caps** just to chase target throughput.

### Do Not Tune Rates to Mask Structural Bugs

If a hot key bottlenecks an operator, raising job-wide concurrency will not help. If a join lacks a condition and multiplies rows, higher quotas just produce wrong numbers faster. If a sink lacks idempotency, changing concurrency will not fix replay corruption. Verify **bottleneck causes and business correctness** before enabling auto-tuning.

## 18. Metrics, Alerts, and Reconciliation

Measure by stage, resource, worker, and config version; avoid putting event IDs or customer IDs into high-cardinality metric labels.

| Metric | Meaning | Purpose |
|---|---|---|
| `active_tasks` | Tasks currently executing in pool | Verify `maxActive` is not exceeded |
| `queued_tasks` / `queued_bytes` | Pending tasks/bytes | Detect backlog and heap risk |
| `oldest_queue_age` | Age of longest-waiting item | Alert on SLA before timeouts |
| `inflight_sink_requests` | Dispatched sink calls awaiting completion | Enforce hard/soft downstream caps |
| `available_permits` | Remaining free slots | Detect permit starvation/leaks |
| `admission_rejections{reason}` | Requests rejected before running | Measure overload and retry needs |
| `task_completion_rate` | Calculations finishing/second | Compare against confirmed throughput |
| `sink_commit_rate` | Durable commits/second | Measure real capacity |
| `sink_ack_latency_p95` | Time from request to ACK | Tune in-flight limits |
| `timeout_rate` / `unknown_commit_count` | Calls with uncertain outcomes | Prioritize idempotent reconciliation |
| `retry_attempts` / `retry_backlog_age` | Load from retries | Prevent retry storms |
| `checkpoint_lag` / `restore_failures` | Durability progress and recovery | Detect failure windows |
| `state_keys` / `window_state_bytes` | Keyed/window state footprint | Track backpressure memory effects |
| `hot_key_lag` / `tenant_slot_wait` | Uneven load distribution | Tune per-key/tenant limits |
| `global_quota_usage` | Cluster-wide slot consumption | Verify distributed quotas |

**Metrics must share the same scope and time cutoff** when used for reconciliation. `task_completion_rate` might look high because thousands of map steps finished, while `sink_commit_rate` lags due to a slow DB. Reporting “1 million records processed” based on completed tasks when only 800,000 committed misstates completeness.

### Verifiable Invariants

For a stage with mutually exclusive outcomes per **admission attempt**:

\[
\text{admissionAttempts}
= \text{acceptedAttempts}+\text{rejectedAttempts}.
\]

In a snapshot of admitted yet unfinished work:

\[
\text{acceptedUnfinished}
=\text{queued}+\text{running}+\text{asyncPending}
\]

**only if** each work item occupies one exclusive state and counters share a cutoff. If a task runs while awaiting async I/O, two metrics might count it across **two orthogonal dimensions**, so do not blindly add them in disjoint sums.

Likewise, in batches, compare unique input events against unique committed outputs at the grain **after validation/dedup/filter/group/join**. Output row counts need not equal input row counts: grouping shrinks them, N:M joins expand them. Build invariants around **business units**, not raw line counts.

## 19. Testing Concurrency Limits and Overload Behavior

### Test Matrix

| Scenario | How to Trigger | Expected Result |
|---|---|---|
| Under quota | 2 jobs, limit 4 | All admitted and completed |
| At active quota | 4 tasks hold workers busy | `activeTasks <= 4` at all times |
| Queue full | 4 workers + 8 queued tasks, submit more | Explicit rejection, no loss of unACKed input |
| Task completes | Worker returns result | Slot reused cleanly |
| Task throws exception | Transform hits overflow/bad schema | Slot/permit released; error never reported as success |
| Sync semaphore | Write throws exception | `finally` releases permit exactly once |
| Async pending | 2 incomplete futures, limit 2 | 3rd request rejected **before dispatch** |
| Async completes | Underlying future completes | Permit released, new request enters |
| Caller cancels async | Cancel wrapper future | Remote call not assumed canceled; quota not prematurely freed |
| Remote timeout uncertain commit | Future fails on timeout while remote may run | Idempotency/reconciliation handles; never assumed rolled back |
| Fast producer, slow sink | Sustained `inRate > outRate` | Backpressure engages, no unbounded queue |
| Retry storm | Simultaneous timeouts | Retry budget/backoff caps attempts and rate |
| Hot key | 90% records share one entity | No races; lag/quotas tracked and alerted |
| Two tenants | Tenant A hogs slots | Tenant B retains explicit admission policy |
| Global cap | 5 workers, hard cap 20 | Total slots never exceed 20 even on autoscale |
| Worker crash | Holding lease/permit | Recovery/fencing prevents dual valid owners |
| Sink commits, checkpoint fails | Replay input | Effects never applied twice |
| Join fan-out | 1 key produces many pairs | Output/in-flight bounded, no silent drops |
| Restart/rescale | Change worker count | State/offsets and quota owners restored per contract |

### Deterministic Queue-Rejection Test

In `BoundedTasksExample`, tasks finish too fast to reliably trigger queue saturation. The Java 17 snippet below uses `CountDownLatch` to **hold two workers busy**, fill exactly two queue slots, and verify the fifth task is rejected:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class QueueCapacityTest {
    public static void main(String[] args)
            throws InterruptedException {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(2),
            new ThreadPoolExecutor.AbortPolicy()
        );
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        Runnable blockingTask = () -> {
            started.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            pool.execute(blockingTask);
            pool.execute(blockingTask);
            if (!started.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Workers did not start");
            }

            pool.execute(() -> {}); // queued 1
            pool.execute(() -> {}); // queued 2
            if (pool.getQueue().size() != 2) {
                throw new AssertionError("Queue should be full");
            }

            boolean rejected = false;
            try {
                pool.execute(() -> {}); // exceeds capacity
            } catch (RejectedExecutionException expected) {
                rejected = true;
            }
            if (!rejected) {
                throw new AssertionError("Fifth task was not rejected");
            }
        } finally {
            release.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

This test verifies **pool-local** bounds: 2 active, 2 queued; 5th task rejected. It does **not** test durably acknowledged sinks or cluster-wide enforcement. Production also needs tests that:

- Track active/queue/in-flight metrics concurrently against hard caps.
- Inject network timeouts, delayed remote ACKs, retries, cancellations, and process crashes.
- Verify post-commit missing-ACK replays **do not double effects** thanks to idempotency.
- Test tiny tasks, huge payloads, millions of group keys, and join fan-outs to measure bytes/state.
- Reconcile batch and streaming outputs over the same snapshot by event identity, watermark policy, and sink commit cutoff.
- Stress concurrent `submit` callers, autoscaling workers, and hot keys to uncover races or starvation.

### Benchmarking Without Losing Sight of the Goal

A benchmark should step concurrency up incrementally while recording **durable commit throughput, p95/p99 latency, error rate, bytes/state, CPU, and queue age**. If throughput plateaus while p99 shoots up, adding concurrency only makes the system slower and less stable. Verify business results at every load level, because high RPS achieved by dropping records when queues fill is never a valid pipeline.

## 20. Pre-Deployment Checklist

1. **Is “concurrent task” unambiguously defined?** Running thread, admitted job, or incomplete remote request?
2. **Does each stage have its own quota?** CPU, blocking I/O, async HTTP, DB sink, pending joins, and window state need separate budgets.
3. **Are rate limits, concurrency limits, and queue capacities distinct**, avoiding using one number for all three?
4. **Are limits enforced at admission**, before starting hard-to-reverse requests/side effects, rather than after queues bloat?
5. **Do permit acquire/release lifecycles handle all exits?** Are policies defined for exceptions, timeouts, cancellations, and unknown remote commits?
6. **Are queues and memory bounded?** Are task counts, bytes, wait times, and in-flight outputs all capped?
7. **Does the source receive backpressure?** When stages fill, do unadmitted events stay replayable without premature ACKs?
8. **Are thread pools configured safely?** `newFixedThreadPool` or the common pool may leave queues effectively unbounded.
9. **Are async requests tracked to final outcome?** Never release permits merely because `writeAsync` returned a future.
10. **Are retries bounded and idempotent?** Timeouts with unknown commits are never assumed rolled back by default.
11. **Is shared state concurrency-safe?** Plain `get-put` on shared maps fails; confirm keyed ownership, atomic updates, or transactions.
12. **Do cluster-wide hard caps hold** during worker scaling, network partitions, or unfenced stale workers?
13. **Is per-tenant/per-key fairness enforced** so one hot source cannot exhaust all quotas?
14. **Do checkpoints/offsets advance only past safely processed, sink-confirmed data?**
15. **Does monitoring separate active, queued, in-flight, attempted, committed, rejected, retried, and unknown outcomes?**
16. **Do edge tests cover deterministic full queues, exceptions, canceled futures, remote timeouts, crashes, rescales, hot keys, and fan-outs?**
17. **Is tuning driven by confirmed throughput, latency, and error rates**, rather than thread counts or sent messages alone?

**Conclusion:** limiting concurrent executing tasks is **a contract for managing resources and execution authority**, not simply setting `threadCount`. Define clear measurement units, keep active and in-flight counts within bounds, use bounded queues and backpressure when full, and ensure unadmitted tasks keep safe retry paths. In Java 17, `ThreadPoolExecutor` bounds running tasks while `Semaphore` holds slots until synchronous or asynchronous stages truly complete. When scaling to batch, streaming, and distributed pipelines, coordinate concurrency limits with state ownership, idempotency, checkpoints, and durable output confirmations. Getting these boundaries right keeps DATA_PROCESSING pipelines stable under heavy load **without sacrificing data completeness or accuracy**.
