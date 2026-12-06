# Collecting Results and Handling Errors Across Concurrent Tasks

A **DATA_PROCESSING** pipeline needs to read 12 transaction partitions, normalize data, validate records, join the product catalog, and aggregate daily revenue. Processing each partition sequentially can incur high I/O wait time. Java enables running independent tasks concurrently using `ExecutorService` and `CompletableFuture`; however, once work is fanned out across multiple tasks, the key questions are not just "how much faster is it?" but also:

- How do we know **every required task** has finished and collect the exact results?
- If **one** task fails while others are still running, what results are allowed to be published?
- If a task **times out** after the sink already committed yet the client missed the response, will a retry double-count money?
- May we pick the fastest task's result, drop slower ones, and call that the final statistics?
- How do we preserve result ordering, prevent launching too many tasks, and avoid deadlocking the thread pool?

These concerns belong to **fan-out/fan-in**: splitting work into concurrent branches, then **gathering outcomes, deciding on errors, and committing** at a clearly designed boundary. In Java 17, `CompletableFuture.allOf`, `anyOf`, `thenCombine`, `thenCompose`, `handle`, `exceptionally`, and timeout APIs are essential tools; yet **no API automatically turns an in-RAM collection of results into an exactly-once business transaction**.

This lesson belongs to the **Java Async** chapter of the **DATA_PROCESSING** module. Examples are set within normalization, filtering, transformation, grouping, joining, and aggregation pipelines using Java Collections and the Stream API, while connecting to batch, streaming, distributed processing, state, time windows, backpressure, retries, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Future` and `CompletableFuture`, terminal states (**success/failure/cancelled**), and blocking on `get` or `join`.
2. Design **fan-out/fan-in** using `supplyAsync`, `thenCombine`, `thenCompose`, and `allOf`.
3. Recognize that `allOf` provides only a **completion barrier**—it does not build `List<T>`, recover failed tasks, or commit results.
4. Choose properly among `handle`, `exceptionally`, `whenComplete`, and `exceptionallyCompose` to map errors to outcomes or recover safely.
5. Understand `anyOf` as the **first completed result (whether success or failure)**, not a "fastest successful task" selector.
6. Construct aggregated results with clear identity, ordering, business keys, **dedup**, and explicit error-handling rules.
7. Distinguish **fail whole run**, **partial/provisional**, **skip**, **quarantine**, and fallback; never turn source errors into zero.
8. Design timeouts, cancellation, deadline-bounded retries, idempotency, and `ExecutorService` lifecycle management.
9. Bound concurrency, queue depth, and bytes in flight; recognize starvation/deadlock when tasks wait on other tasks in the same pool.
10. Write a runnable Java 17 program with three successful partitions and one failing-partition scenario, verifying incomplete results are not published.
11. Apply concepts to batch, streaming/windows, distributed execution, source offsets, checkpoints, and sink transactions.
12. Design fault injection and result reconciliation across success, timeout, retry, varying completion order, and branch failures.

## 2. The Fan-out/Fan-in Model in a Pipeline

Instead of one thread waiting on each I/O sequentially:

```text
Read partition 0 -> process 0 -> wait
Read partition 1 -> process 1 -> wait
Read partition 2 -> process 2 -> wait
MERGE -> publish
```

We can let **independent** tasks run concurrently:

```mermaid
flowchart LR
    A[Run with fixed source snapshot] --> B[Partition P0]
    A --> C[Partition P1]
    A --> D[Partition P2]
    B --> E[Future P0]
    C --> F[Future P1]
    D --> G[Future P2]
    E --> H[Barrier / collect outcomes]
    F --> H
    G --> H
    H --> I{All required units present?}
    I -->|YES| J[Dedup / join / aggregate]
    I -->|NO| K[BLOCK / retry / quarantine]
    J --> L[Validate + durable commit]
    L --> M[Publish result]
```

**Fan-out:** each task receives a well-defined scope, such as `(partitionId, offsetStart, offsetEnd, sourceVersion)`. **Fan-in:** wait for and inspect all required tasks, reconcile scopes, and merge **only results from committed/accepted attempts**.

`P0` finishing early does **not** permit marking the `P0+P1+P2` summary report as `FINAL`. Distinguish **internal progress** from **published artifacts**.

### 2.1. Three Levels of Completion

| Level | Example | Meaning |
|---|---|---|
| Task completion | `future.isDone() == true` | Task ended via success, failure, or cancellation |
| Run aggregation | All required outcomes have valid results | Sufficient inputs exist to reconcile the run |
| Publication completion | Output durable, quality gate PASS, pointer committed | Consumers are permitted to read this version |

A `isDone()` task can be an **exceptional completion**. `allOf` completing exceptionally is also "done," not ready data. Moreover, `allOf.join()` not throwing an exception does **not** prove business correctness: you must still check uniqueness, currency, join cardinality, overflow, reference versions, and source state.

### 2.2. When Can You Fan Out?

Fan-out works when tasks can execute independently:

- Reading/parsing partitions with clear boundaries;
- Querying multiple mutually independent services/reference sources;
- Computing per-partition partial `COUNT/SUM` and merging;
- Validating parts of a finite source snapshot.

Never parallelize operations with **ordering dependencies**, shared mutable state, or mandatory transaction boundaries by default. For example, an `OrderCorrected` event is meaningful only after the original revision; running updates concurrently without key-level ordering can corrupt results.

## 3. `CompletableFuture<T>` Represents a Future Result

A `CompletableFuture<T>` can complete in three ways:

1. **Normally:** holds a value of type `T` (possibly `null` if allowed by the API).
2. **Exceptionally:** holds an exception cause.
3. **Cancelled:** cancelled state, which is also an exceptional completion per the `CompletableFuture` contract.

Example:

```java
CompletableFuture<Long> f =
    CompletableFuture.supplyAsync(() -> expensiveRead());
```

`supplyAsync` accepts a value-producing `Supplier<T>`. Without an executor argument, async methods default to **`ForkJoinPool.commonPool()`** under standard runtime conditions (with fallback when parallelism is low). For pipelines requiring connection bounds or load control, **pass an explicit executor** instead of flooding the common pool.

### 3.1. Distinguishing `runAsync` and `supplyAsync`

| API | Lambda | Resulting Future |
|---|---|---|
| `CompletableFuture.runAsync(Runnable,executor)` | Returns no value | `CompletableFuture<Void>` |
| `CompletableFuture.supplyAsync(Supplier<T>,executor)` | Returns data `T` | `CompletableFuture<T>` |

If a task produces a partial aggregate or joined records, `supplyAsync` is much cleaner than appending to a global `List` and returning `Void`.

### 3.2. Never Use `isDone` to Infer Success

```java
if (future.isDone()) {
    // Do NOT conclude the future succeeded!
}
```

`isDone()` returns `true` for normal, exceptional, and cancelled outcomes alike. If you must inspect status, `isCompletedExceptionally()`/`isCancelled()` exist; however, the best way to drive business decisions is to **collect explicitly typed outcomes** rather than polling flags and calling `get` at separate times.

### 3.3. `get` and `join`

```java
T a = future.get();  // Checked: InterruptedException, ExecutionException.
T b = future.join(); // Unchecked: CompletionException or CancellationException.
```

`get()` is interruptible, and task exceptions are typically wrapped in `ExecutionException`. `join()` is convenient in stream compositions, wrapping task exceptions in `CompletionException` (or throwing `CancellationException` if cancelled).

**Critical rule:** both `get` and `join` can **block the current thread** if the future has not yet completed. Never call `join` inside a task occupying a thread in a small pool while waiting on another task queued in that same pool: that risks starvation/deadlock.

## 4. Expressing Dependencies: `thenApply`, `thenCombine`, `thenCompose`

Three API families address three distinct relationship types.

### 4.1. `thenApply`: Transform a Single Task's Result

```java
CompletableFuture<RawPartition> rawFuture =
        CompletableFuture.supplyAsync(
                () -> readPartition(partitionId), ioExecutor);

CompletableFuture<ValidatedPartition> validated =
        rawFuture.thenApply(AsyncLesson::validateAndNormalize);
```

`thenApply` computes a new value from an available result. Non-async variants **may run on the thread that completed the prior stage or the calling thread**, depending on timing; do not depend on a specific thread. If the step is CPU-heavy, consider `thenApplyAsync(function, cpuExecutor)` for explicit resource isolation.

### 4.2. `thenCombine`: Two Independent Tasks, Need Both

```java
CompletableFuture<Orders> ordersFuture =
        CompletableFuture.supplyAsync(
                () -> readOrders(), ioExecutor);
CompletableFuture<Products> productsFuture =
        CompletableFuture.supplyAsync(
                () -> readProductReference(), ioExecutor);

CompletableFuture<EnrichedOrders> enriched =
        ordersFuture.thenCombine(productsFuture,
                (orders, products) -> join(orders, products));
```

Both futures start independently. The combine callback produces a normal result only if **both succeed**. If one branch fails, the resulting stage finishes exceptionally by composition rules; never synthesize an empty product catalog just to "keep the job running."

### 4.3. `thenCompose`: Next Task Depends on Previous Value

```java
CompletableFuture<Order> orderFuture = fetchOrder(orderId);
CompletableFuture<Payment> paymentFuture =
        orderFuture.thenCompose(
                order -> fetchPaymentFor(order.paymentId()));
```

The follow-up function returns a `CompletableFuture<Payment>`; `thenCompose` flattens it like `flatMap` for futures. Writing `thenApply(order -> fetchPaymentFor(...))` produces `CompletableFuture<CompletableFuture<Payment>>`, which is rarely what you want.

### 4.4. Selection Table

| Relationship | API | Result Type |
|---|---|---|
| A → compute B synchronously from A | `thenApply` | `CompletableFuture<B>` |
| A → create future B depending on A | `thenCompose` | `CompletableFuture<B>` |
| A and B independent → join once both finish | `thenCombine` | `CompletableFuture<C>` |
| N independent futures → completion barrier | `allOf` | `CompletableFuture<Void>` |
| N futures → take result of earliest completion | `anyOf` | `CompletableFuture<Object>` |

The short snippets in Section 4 are **API illustrations**; types such as `Orders`, `Payment`, `AsyncLesson`, and fetch/join helpers must be defined by the application. Section 14 provides a standalone runnable Java 17 program.

## 5. `allOf`: A Barrier, **Not** a List of Results

Suppose you have three futures:

```java
List<CompletableFuture<PartitionResult>> futures =
        List.of(future0, future1, future2);

CompletableFuture<Void> barrier = CompletableFuture.allOf(
        futures.toArray(CompletableFuture<?>[]::new));

barrier.join(); // May throw CompletionException.
```

Key facts:

- `allOf` returns `CompletableFuture<Void>`, not `CompletableFuture<List<PartitionResult>>`.
- The `allOf` future completes when **all component futures complete**, whether normally or exceptionally. If one or more fail, the barrier completes exceptionally.
- `allOf` **does not cancel** remaining futures when one fails.
- `allOf` on an empty array returns a normally completed future; however, a run with **0 required partitions** is not automatically valid data—check the source scope contract.
- After the barrier succeeds, each result can be read via `join` **without further waiting**. Never bypass checking barrier state or exceptions.

### 5.1. Gathering a List of Results After the Barrier

```java
CompletableFuture<List<PartitionResult>> gathered =
        CompletableFuture.allOf(
                futures.toArray(CompletableFuture<?>[]::new))
        .thenApply(ignored -> futures.stream()
                .map(CompletableFuture::join)
                .toList());
```

`thenApply` runs normally only if the barrier succeeded. The resulting `List` matches **the input futures list order**, not task completion order.

**Avoid writing:**

```java
// POOR: calling join sequentially right after submission
// blocks the coordinator thread per position and hides multi-error reporting.
for (CompletableFuture<PartitionResult> f : futures) {
    results.add(f.join());
}
```

This does not necessarily stop submitted tasks from running concurrently, yet it blocks the coordinator thread sequentially and makes holistic timeouts and multi-error aggregation harder. `allOf` or completion callbacks express the barrier cleanly.

### 5.2. `allOf` Does Not Preserve Every Failure Cause

If P0 fails due to schema error and P2 fails due to timeout, `barrier.join()` throws a single exception selected by implementation/contract rules rather than giving a per-partition error report. To inspect **all** failures, keep each future and map each into an **outcome** before gathering.

## 6. Collecting Both Successes and Failures: Map Each Future to an Outcome via `handle`

An effective pattern for batches needing full reconciliation:

```text
CompletableFuture<PartitionResult>
  --handle--> CompletableFuture<TaskOutcome>

Every TaskOutcome completes normally:
  SUCCESS(partitionId,result)
  FAILURE(partitionId,error)

allOf(outcomeFutures)
  -> List<TaskOutcome> by partitionId
  -> verify all expected units present
  -> if any required failure: BLOCK/RETRY
  -> if all succeeded: merge, verify, publish
```

Short snippet:

```java
CompletableFuture<TaskOutcome> monitored =
        rawFuture.handle((result, throwable) -> {
            if (throwable != null) {
                return TaskOutcome.failure(
                        partitionId, unwrap(throwable));
            }
            return TaskOutcome.success(partitionId, result);
        });
```

In the full demo, `TaskOutcome` is concretely typed and `unwrap` strips `CompletionException`/`ExecutionException` wrappers. As long as `handle` itself does not throw, `monitored` completes normally even when `rawFuture` fails; a barrier over outcome futures therefore waits for everything **without short-circuiting away error details**.

### 6.1. Requirements for a Trustworthy Outcome

Each outcome should carry:

```text
runId
partitionId / workUnitId
attemptId
sourceSnapshot / offsetRange
status = SUCCESS | FAILED | CANCELLED | TIMED_OUT
result or errorCode/cause (never mix ambiguously)
startedAt / completedAt (if needed)
commitStatus separate from task completion
```

A `SUCCESS` task returning the wrong source scope or mapping version must still be **rejected during validation**. Type-safe results do not replace metadata/provenance checks.

### 6.2. When Fallback Is Permitted

Suppose an optional secondary API supplies metadata, and the business contract permits falling back to a pinned cache:

```java
CompletableFuture<Reference> reference =
        fetchReferenceAsync()
            .exceptionally(error -> cachedReferenceAtApprovedVersion);
```

If the cache holds the **exact approved version** with provenance, fallback can be valid. If the failed branch is a **required sales partition** and you substitute `List.of()`, total revenue will be undercounted. Filling failures with empty values is **not** valid recovery when the contract requires completeness.

### 6.3. Handling Multiple Simultaneous Failures

When collecting outcomes, classify them clearly:

| P0 Error | P1 Error | Action |
|---|---|---|
| None | None | Merge/validate |
| Invalid schema | None | STOP or quarantine per policy; not FINAL |
| Source timeout | None | Bounded retry, keep scope incomplete |
| Source timeout | Quota exhausted | Backoff, apply backpressure, possibly BLOCK |
| Reference data missing | Partition valid | Do not synthesize wrong join fallback |
| None | Cancelled at deadline | Run lacks evidence for FINAL |

Depending on business rules, **optional** branches might permit `PROVISIONAL` output. Even then, output metadata must state `missingPartitions`, provenance/completeness, and consumer acceptance. **Never convert a required failure into success with 0** just to keep the barrier from throwing.

## 7. `anyOf`, "Races," and the First-Completed Trap

`CompletableFuture.anyOf(f0, f1, ...)` completes with the state/value of **whichever future completes first**. The fastest future may complete **with failure**, not success.

```java
CompletableFuture<Object> first =
        CompletableFuture.anyOf(primary, secondary);
```

Keep in mind:

- Return type is `Object` because futures may have different types; callers need safe typing/casting.
- If the first future fails, `first` fails too; it **does not wait** for remaining futures to succeed.
- `anyOf` does not cancel losing futures; other network calls can continue and cause side effects.
- On an **empty array**, `anyOf` returns an incomplete future (not an empty completed result).
- "First" means earliest observed completion time, **not** event time or business key order.

### 7.1. When `anyOf` Fits

One valid use case is **hedged reads**: querying the same immutable snapshot from two equivalent replicas, taking the first valid response per policy, and closing/cancelling redundant requests at the client protocol level. However, if replicas differ in version or consistency guarantees, the "fastest" response may be stale or inconsistent.

### 7.2. When `anyOf` Does Not Fit

If P0, P1, and P2 **each hold a distinct slice of transactions**, picking the first completed result drops the remaining partitions' data. `anyOf` never replaces `allOf` for fan-in of **required** partial aggregates.

### 7.3. "First Successful" Is Not Built Into `anyOf`

If you need the **first successful result**, you must ignore individual exceptional completions while waiting on remaining candidates, aggregate errors if all fail, and manage timeouts/cancellation for losing tasks. A simple option for some workloads is waiting for outcomes and choosing by rule; latency-sensitive cases need a dedicated state machine or library with explicit contracts. Never assume `anyOf` means "first successful."

## 8. Distinguishing `exceptionally`, `handle`, and `whenComplete`

These three methods are easily confused because all relate to completion and errors.

| Method | Runs on Normal? | Runs on Error? | Can Change Result? | Appropriate Role |
|---|---|---|---|---|
| `exceptionally(fn)` | No | Yes | Yes: returns fallback value | Recover from error with a valid substitute |
| `handle((value,error) -> ...)` | Yes | Yes | Yes: returns new result type | Convert into typed outcome / error summary |
| `whenComplete((value,error) -> ...)` | Yes | Yes | Does not transform stage's normal/error outcome | Logging/cleanup/observability |
| `exceptionallyCompose(fn)` | No | Yes | Yes: chains to a fallback future | Asynchronous recovery |

### 8.1. `exceptionally`: Runs Only on Stage Failure

```java
CompletableFuture<Reference> future =
        fetchRemoteReference()
        .exceptionally(error -> approvedSnapshotCache);
```

If remote succeeds, its value passes through. If remote fails, `approvedSnapshotCache` is returned.

**Condition:** the fallback must be semantically valid per contract. Never write:

```java
// WRONG if salesPartition is a required source:
CompletableFuture<List<Sale>> sales =
        loadRequiredSalesAsync()
        .exceptionally(error -> List.of());
```

This turns a source read outage into empty data as if **zero sales occurred**, silently corrupting total revenue downstream.

### 8.2. `handle`: Always Receives Both Value and Error

```java
CompletableFuture<Outcome> outcome =
        requiredPartition.handle((value, error) ->
                error == null
                    ? Outcome.ok(value)
                    : Outcome.failure(unwrap(error)));
```

Ideal for gathering successes and failures across all tasks. However, if `handle` itself throws an exception, the resulting future completes exceptionally. Keep the callback simple and avoid uncontrolled external side effects.

### 8.3. `whenComplete`: For Observation, Not Default Recovery

```java
CompletableFuture<PartitionResult> observed =
        requiredPartition.whenComplete((value, error) -> {
            // Controlled telemetry recording.
            if (error != null) {
                logFailureCode(error);
            }
        });
```

`whenComplete` normally **forwards** the original result or exception. If the observation callback throws, precedence follows `whenComplete` rules; never treat observation callbacks as a recovery protocol. Avoid slow remote logging or synchronous database writes inside callbacks because they prolong the completion path and stall executors.

### 8.4. `exceptionallyCompose`: Recovering with Another Future

```java
CompletableFuture<Reference> reference =
        fetchFromPrimary()
        .exceptionallyCompose(error -> fetchFromReplica());
```

Available in Java 17, `exceptionallyCompose` enables async fallback without nested futures. Yet the fallback is valid only if the replica holds the **exact snapshot/version/permissions** and introduces no duplicate side effects. For permanent errors like invalid schema, do not blindly retry alternative sources and swallow the failure.

### 8.5. Multi-Layered Exception Wrapping

When a stage fails, `join()` may throw `CompletionException` and `get()` may throw `ExecutionException`. To classify:

```java
static Throwable unwrap(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Not every wrapper is `CompletionException`: application exceptions may carry domain causes; avoid stripping all wrappers indiscriminately if doing so loses important `errorCode`/context. When surfacing errors, attach correlation IDs and avoid leaking sensitive payloads in exception messages.

## 9. Classifying Errors by Recoverability

Not all exceptions warrant retries. Separate **data errors**, **transient infrastructure errors**, **code bugs**, and **unknown-commit outcomes**.

| Category | Example | Typical Policy |
|---|---|---|
| Permanent data error | Record missing event ID, bad schema | STOP/QUARANTINE per contract; no infinite retries |
| Semantic conflict | Two different payloads with same event ID | STOP and investigate; never pick arbitrarily |
| Transient network error | 503, connection reset, rate limit | Bounded retry with backoff + jitter |
| Resource overload | Executor queue full, downstream throttle | Backpressure, reduce concurrency, cap retries |
| Source read timeout | Source fails to respond by deadline | Classify unknown/incomplete, budgeted retry |
| Timeout **after** sink write | Commit may have succeeded yet ACK lost | **Check idempotency key/commit marker**; do not blindly re-write |
| Cancellation | User cancels job or deadline expires | Stop submitting new tasks, clean up/wait per policy |
| Programming bug | Unexpected null, invariant failure | STOP, observe/fix; never turn into empty data |
| Quarantine sink failure | Cannot durably store rejected record | Do not ACK as processed; BLOCK/retry |
| Join reference unavailable | Mandatory reference snapshot missing | BLOCK or version-matched fallback if policy permits |

### 9.1. Fail Whole-Run, Best-Effort, and Partial Output

For a financial reporting job requiring **12/12 partitions**, any missing required partition invalidates `FINAL` status. Partial results may remain in staging for recovery, yet must **never** be read by dashboards as the final report.

For a telemetry dashboard allowing best-effort mode, the system might publish `PROVISIONAL` with 11/12 partitions, explicitly attaching metadata:

```text
datasetId        = telemetry-hourly
runId            = run-20261129-10
expectedUnits    = 12
completedUnits   = 11
missingUnits     = [P7]
visibility       = PROVISIONAL
dataQuality      = PARTIAL
revision         = 2
publishedAt      = ...
```

**Completeness is part of the publication contract.** Never treat `Optional.empty()` for a required partition as "0 contribution" without proof that the partition truly contained zero records.

### 9.2. Fail-Fast and Wait-All Are Distinct Goals

- **Fail-fast notification:** detect critical errors early, stop submitting additional tasks, and alert the coordinator.
- **Wait-all cleanup/barrier:** ensure already-started tasks reach a terminal state to collect failures, release resources, and prevent lingering sink writes after the run is declared stopped.

`CompletableFuture.allOf` serves well as a barrier because it waits for all completions. If fail-fast is required, add signaling to halt scheduling; however, **never** assume `cancel` stops every network request or rolls back side effects. With external sinks, implement an independent cleanup/commit protocol.

## 10. Deadlines, Timeouts, and Task Cancellation

A batch has 20 shards; 19 finish in 2 seconds while one hangs for 5 minutes. With an unbounded `allOf.join()`, the coordinator thread can hang indefinitely.

Java 17 provides:

```java
future.orTimeout(2, TimeUnit.SECONDS);
future.completeOnTimeout(fallbackValue, 2, TimeUnit.SECONDS);
future.get(2, TimeUnit.SECONDS);
```

**These methods differ significantly.**

| API | Effect | Note |
|---|---|---|
| `get(timeout,unit)` | Bounds only **how long the caller waits** | Underlying future/task may keep running |
| `orTimeout(timeout,unit)` | Completes **that future** exceptionally with `TimeoutException` on expiry | Does not guarantee interrupting/closing underlying I/O |
| `completeOnTimeout(value,timeout,unit)` | Completes future with fallback value on expiry | Fallback must fit contract; background task may keep running |
| `cancel(true)` on `CompletableFuture` | Marks future cancelled if not yet complete | `mayInterruptIfRunning` does not interrupt tasks as many assume |
| Client socket/request timeout | Bounds an actual I/O operation | Must be configured on client/transport |
| Run deadline | Bounds total work duration | Must stop scheduling, clean up, verify commits |

### 10.1. Future Timeout **Does Not** Stop Background Work

If you run:

```java
CompletableFuture<Output> f = CompletableFuture.supplyAsync(
        () -> writeToDatabase(), executor);

f.orTimeout(1, TimeUnit.SECONDS);
```

After 1 second, `f` may complete exceptionally with timeout. **Never assume the database write stopped**. The background task may still be sending/awaiting a response and may even commit later. When retrying, use an `idempotencyKey` or query transaction state; never issue a new effect under a different key merely because `f` timed out.

### 10.2. `orTimeout` and `completeOnTimeout` Mutate the Receiver `CompletableFuture`

Both APIs **return and modify the receiver `CompletableFuture` itself** per JDK behavior; they do not always wrap it cleanly in isolation. If multiple consumers share the same future, attaching a timeout affects all consumers. When one branch needs a scoped timeout, derive a separate future intentionally and account for cancellation propagation.

### 10.3. Cancellation Is Not Rollback

A user clicks "Cancel job":

```text
Cancellation requested
  -> Stop submitting new tasks
  -> Signal cooperative cancellation / close transport when supported
  -> Wait/cancel pending work according to policy
  -> Identify committed vs unknown effects
  -> Decide rollback/compensation or keep committed prefix
  -> Never publish incomplete run as FINAL
```

`CompletableFuture.cancel(true)` does not mean "interrupt the executing thread" the way `FutureTask` in `ExecutorService` can. Rely on your executor/client documentation to terminate physical work and distinguish **task cancellation** from **transaction rollback**.

### 10.4. Multi-Tier Time Budgets

Suppose a run deadline is 30 seconds, per-attempt I/O timeout is 5 seconds, and max retries is 2. Block retries when remaining budget is insufficient rather than blindly adding three timeouts past the deadline. Use **monotonic time** (`System.nanoTime()` for intra-JVM durations) for elapsed budgets; never use `Instant.now()` where wall-clock adjustments can skew elapsed time.

### 10.5. Handling Interrupts Properly

With blocking `Future.get` or `awaitTermination`, if `InterruptedException` occurs:

```java
try {
    value = future.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Run interrupted", e);
}
```

This restores the interrupt flag when the current method cannot declare `throws InterruptedException`. Where allowed by contract, propagate `InterruptedException` directly. **Never swallow interrupts** and pretend the run succeeded.

## 11. Bounding Concurrency and Queues: Async Does Not Mean Unlimited

An anti-pattern:

```java
// AVOID for unbounded or very large inputs:
List<CompletableFuture<Output>> all = events.stream()
        .map(e -> CompletableFuture.supplyAsync(
                () -> callExternalService(e)))
        .toList();
```

Creating a `CompletableFuture`, closure, and request for **every event** and waiting at the end can queue millions of futures or overwhelm the sink. `Executors.newFixedThreadPool(n)` bounds **running threads**, yet its queue is **unbounded**, so it is not full backpressure.

### 11.1. `ThreadPoolExecutor` with a Bounded Queue

```java
ThreadPoolExecutor ioPool = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

Meaning:

- At most 8 worker threads in this setup.
- Queue holds at most 64 **waiting tasks**.
- When pool/queue saturate, `AbortPolicy` rejects submissions with `RejectedExecutionException`; this must be handled by the **caller**, as no `CompletableFuture` was created.
- Task count in the queue does **not** automatically bound payload/response bytes in RAM or externally retained futures.

This is an illustrative configuration. In production, select queue/rejection strategy, monitoring, and shutdown based on workload; never assume 8/64 is universally optimal.

### 11.2. Submission Failures Happen **Synchronously**

```java
try {
    CompletableFuture<Result> f = CompletableFuture.supplyAsync(
            () -> process(input), ioPool);
    // f exists only if submission was accepted.
} catch (RejectedExecutionException overloaded) {
    // Pause source / retry scheduling with backoff / fail run;
    // do not treat result as empty success.
}
```

When submission is rejected, there is no future on which to attach `handle`. The coordinator must record the rejected work unit rather than losing it from the expected set.

### 11.3. Byte Budgets Matter More Than Task Counts Alone

Two records can range from 1 KiB to 10 MiB. A 64-task queue does not guarantee staying under 64 MiB. Systems should consider:

```text
maxRunningTasks
maxQueuedTasks
maxOutstandingPayloadBytes
maxInFlightNetworkRequests
maxRetriesPerRecord
maxSourceLag / queueWait
```

Byte budgets should cover dequeued tasks still retaining payloads/responses in RAM until commit/release. In streaming, use weighted semaphores, bounded batches, source pausing, or durable spooling.

### 11.4. Thread Starvation When Waiting on the Same Pool

Single-thread pool example:

```java
ExecutorService one = Executors.newFixedThreadPool(1);

CompletableFuture<Integer> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<Integer> inner =
                    CompletableFuture.supplyAsync(() -> 42, one);
            return inner.join(); // Risks deadlock/starvation.
        }, one);
```

`outer` holds the sole thread while blocking for `inner`; `inner` has no thread to run. Avoid calling blocking `join` inside a worker on the same pool; express dependencies **externally** via `thenCompose/thenCombine` or use an appropriate dedicated executor for blocking I/O.

### 11.5. Distinguishing CPU-bound and I/O-bound

| Category | Examples | Note |
|---|---|---|
| CPU-bound | Normalize, hash/dedup, serialize, aggregate | Size by CPU cores/memory; too many threads increase contention |
| Blocking I/O-bound | JDBC, sync HTTP client, file reads | Bound connections and threads; pool can exceed core count per benchmarks |
| Non-blocking async I/O | Async HTTP client, event loop | Never block event loops; still bound in-flight requests/bytes |

Never mix long-stalling I/O tasks and heavy CPU aggregations into the common pool without analyzing starvation. When calling `thenApplyAsync`, supply an explicit executor to avoid uncontrolled workload spillover.

## 12. Result Collection Must **Preserve Meaningful Identity and Order**

With three futures for P0, P1, and P2, **completion order** might be P2 → P0 → P1. Using `whenComplete` to call `results.add(...)` on a shared `ArrayList`:

```java
// WRONG without synchronization and partition mapping:
future.whenComplete((r,e) -> results.add(r));
```

This creates multiple bugs:

- Data race because `ArrayList` is not thread-safe;
- Completion order is not partition order;
- Risk of adding `null` or error states without checking;
- No reliable link between result and source range;
- No completion boundary before consumers read the list;
- No idempotency when tasks retry or workers rerun.

**Better:** every `CompletableFuture<UnitOutcome>` carries its own `unitId`; after the barrier, map outcomes against the expected set and sort by `unitId` for deterministic output. Validate everything before merging or publishing.

### 12.1. SUM/COUNT Must Merge by Business Key

Given two independent partials:

```text
P0: PHONE/USD count=2 sum=1500
P1: PHONE/USD count=1 sum=-100
=> PHONE/USD count=3 sum=1400
```

Never add `PHONE/USD` to `PHONE/EUR` without versioned currency conversion. Never merge two partials from the **same source unit across different attempts**. For averages, merge `(sum, count)` first and divide once at the end; never average partial averages.

### 12.2. Operations That Do Not Merge Like SUM

- `COUNT(DISTINCT)`: two partitions may contain the same event ID; deduplicate at the proper scope or use an approximate sketch per contract.
- `JOIN`: one event may match multiple records; define cardinality, composite identity, and fan-out safeguards.
- `FIRST/LAST`: requires event time and tie-breakers, never whichever task finished first.
- `TOP-K`: requires a comparator and exact candidate-merge logic.
- `MEDIAN/PERCENTILE`: requires dedicated state/algorithms, never averaging medians.
- `CORRECTION`: requires linking original facts/revisions and delta/retraction semantics.

### 12.3. Avoid Uncontrolled "Merge-as-Arrive" into a Shared Mutable Map

```java
// DANGEROUS if concurrent tasks mutate Stats unsafely:
sharedHashMap.computeIfAbsent(key, k -> new Stats())
             .add(delta);
```

`ConcurrentHashMap` protects map operations, yet does **not** automatically make `Stats.add` on mutable value objects thread-safe or guarantee exactly-once effects. An easily verifiable approach is **partition-local immutable results** followed by a **single-threaded final merge** after the barrier; for large results, use hierarchical merges and reducers with clear ownership and commit protocols.

## 13. Computed Results Are Different from Publishable Results

Suppose P0 and P1 complete while P2 times out. An API must not publish a revenue table as `FULL/FINAL` just because two valid `PartitionResult` objects exist. Minimum requirements:

1. **Expected set:** exact required partitions/offset ranges for the run.
2. **Outcomes:** every unit has a result or failure reason; nothing silently dropped on rejected submission.
3. **Uniqueness:** each unit/attempt has at most one accepted result, and each event has one business effect per contract.
4. **Consistency:** compatible source snapshot, `logicVersion`, `referenceVersion`, currency, and window.
5. **Reconciliation:** `COUNT/SUM` totals reconcile against accepted source coverage; quarantine/skips have reasons.
6. **Durability:** output written durably to staging or within a transaction.
7. **Atomic publication:** consumers never observe half-written results.
8. **Retry/commit ambiguity:** lost ACKs resolved via identity/ledger, never by guessing.

Decision flow:

```mermaid
flowchart TD
    A[Collect all required outcomes] --> B{Missing / failure?}
    B -->|Yes| C[Bounded retry / BLOCK / PROVISIONAL if allowed]
    B -->|No| D[Merge by key + dedup]
    D --> E{Quality/reconcile PASS?}
    E -->|No| F[STOP + investigate / quarantine]
    E -->|Yes| G[Write staging + durable commit]
    G --> H{Commit confirmed?}
    H -->|Unknown| I[Check idempotency/transaction]
    H -->|Yes| J[Publish version atomically]
    J --> K[Consumer reads snapshot]
```

A `List<PartitionResult>` after `allOf` is **candidate data**, not a committed transaction. If business rules allow optional partitions, attach explicit `COMPLETENESS=PARTIAL` and proper schema/version metadata. Without approval for partial data, default to **do not publish `FINAL`**.

## 14. Complete Java 17 Program: Collecting Outcomes and Blocking Incomplete Results

The following example simulates three independent work units. Each work unit returns a normalized `Sale` list. Record `E-03` is redelivered across two partitions; the fan-in step **deduplicates by event ID** and then computes `COUNT/SUM` by `(currency, category)`. We run two scenarios:

1. **Three succeeding units:** all P0/P1/P2 present, valid data, yielding six unique business events totaling 4,600 USD cents.
2. **Adding failing P3:** three succeeding units and one failing unit; no `FinalReport` is produced, and no "provisional sum" is labeled `FINAL`.

In this model, `FinalReport` is strictly an **in-RAM candidate that passed task-count gating**. The program does not write to a database, checkpoint, or publish snapshots; the name `finalCandidate` underscores that distinction.

Copy the code below into `AsyncFanInDemo.java` and run on Java 17:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class AsyncFanInDemo {
    record RawSale(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record Sale(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record WorkUnit(
            int unitId,
            List<RawSale> rows,
            boolean simulateFailure
    ) {
        WorkUnit {
            rows = List.copyOf(rows);
        }
    }

    record UnitResult(int unitId, List<Sale> sales) {
        UnitResult {
            sales = List.copyOf(sales);
        }
    }

    // Either result or error: one outcome per work unit.
    record Outcome(
            int unitId, UnitResult result, Throwable error
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long sumCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(sumCents, other.sumCents()));
        }
    }

    record FinalReport(
            int expectedUnits,
            int businessAttempts,
            int uniqueEvents,
            long totalCents,
            Map<GroupKey, Stats> groups
    ) {
        FinalReport {
            groups = Map.copyOf(groups);
        }
    }

    record RunSummary(
            int expectedUnits,
            int succeededUnits,
            List<Integer> failedUnitIds,
            Optional<FinalReport> finalCandidate
    ) {
        RunSummary {
            failedUnitIds = List.copyOf(failedUnitIds);
        }
    }

    static String upperRequired(String raw, String field) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static boolean isBusinessEvent(RawSale raw) {
        Objects.requireNonNull(raw, "raw sale");
        String kind = upperRequired(raw.kind(), "kind");
        if ("HEARTBEAT".equals(kind)) {
            if (raw.amountCents() != 0L) {
                throw new IllegalArgumentException(
                        "Nonzero HEARTBEAT");
            }
            return false;
        }
        return true;
    }

    static Sale normalize(RawSale raw) {
        String id = upperRequired(raw.eventId(), "eventId");
        String kind = upperRequired(raw.kind(), "kind");
        if (!"SALE".equals(kind) && !"CORRECTION".equals(kind)) {
            throw new IllegalArgumentException(
                    "Unsupported kind: " + kind);
        }
        String currency = upperRequired(
                raw.currency(), "currency");
        String category = upperRequired(
                raw.category(), "category");

        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException(
                    "This demo expects USD only");
        }
        if ("SALE".equals(kind) && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "Negative SALE outside demo contract");
        }
        return new Sale(id, kind, currency, category,
                raw.amountCents());
    }

    static UnitResult process(WorkUnit unit) {
        if (unit.simulateFailure()) {
            throw new IllegalStateException(
                    "SOURCE_UNAVAILABLE unit=" + unit.unitId());
        }
        List<Sale> normalized = unit.rows().stream()
                .filter(AsyncFanInDemo::isBusinessEvent)
                .map(AsyncFanInDemo::normalize)
                .toList();
        return new UnitResult(unit.unitId(), normalized);
    }

    static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while ((current instanceof CompletionException
                    || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static RunSummary execute(
            List<WorkUnit> requiredUnits, Executor executor
    ) {
        if (requiredUnits.isEmpty()) {
            throw new IllegalArgumentException(
                    "Required unit set must be explicit");
        }
        Set<Integer> ids = new HashSet<>();
        for (WorkUnit unit : requiredUnits) {
            if (unit == null || unit.unitId() < 0
                    || !ids.add(unit.unitId())) {
                throw new IllegalArgumentException(
                        "Duplicate/invalid work unit ID");
            }
        }

        List<CompletableFuture<Outcome>> settled =
                new ArrayList<>(requiredUnits.size());

        for (WorkUnit unit : requiredUnits) {
            try {
                CompletableFuture<Outcome> outcome =
                        CompletableFuture.supplyAsync(
                            () -> process(unit), executor)
                        .handle((result, error) -> {
                            if (error != null) {
                                return new Outcome(
                                        unit.unitId(),
                                        null,
                                        unwrap(error));
                            }
                            return new Outcome(
                                    unit.unitId(), result, null);
                        });
                settled.add(outcome);
            } catch (RejectedExecutionException rejected) {
                // Submission can be rejected synchronously.
                // Retain the unit's failure outcome in the expected set.
                settled.add(CompletableFuture.completedFuture(
                        new Outcome(
                                unit.unitId(), null, rejected)));
            }
        }

        // Every future is handled: task errors become Outcome,
        // without hiding failures from other partitions.
        CompletableFuture.allOf(
                settled.toArray(new CompletableFuture<?>[0]))
                .join();

        List<Outcome> completed = settled.stream()
                .map(CompletableFuture::join)
                .sorted(Comparator.comparingInt(Outcome::unitId))
                .toList();

        List<Integer> failedIds = completed.stream()
                .filter(outcome -> outcome.error() != null
                        || outcome.result() == null)
                .map(Outcome::unitId)
                .toList();

        int succeededUnits = completed.size() - failedIds.size();
        if (!failedIds.isEmpty()) {
            // Do not produce a FINAL report from partial results.
            return new RunSummary(requiredUnits.size(),
                    succeededUnits, failedIds, Optional.empty());
        }

        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int attempts = 0;

        // Merge in unit ID order for easier audit/reproducibility.
        // Units may contain overlapping event IDs.
        for (Outcome outcome : completed) {
            UnitResult result = outcome.result();
            if (result.unitId() != outcome.unitId()) {
                throw new IllegalStateException(
                        "Wrong result/unit identity");
            }
            for (Sale sale : result.sales()) {
                attempts = Math.addExact(attempts, 1);
                Sale previous = uniqueById.putIfAbsent(
                        sale.eventId(), sale);
                if (previous != null && !previous.equals(sale)) {
                    throw new IllegalStateException(
                            "Conflicting event ID: "
                            + sale.eventId());
                }
            }
        }

        Map<GroupKey, Stats> groups = uniqueById.values()
                .stream()
                .collect(Collectors.toMap(
                        sale -> new GroupKey(
                                sale.currency(), sale.category()),
                        sale -> new Stats(1L, sale.amountCents()),
                        Stats::plus));

        long total = groups.values().stream()
                .mapToLong(Stats::sumCents)
                .reduce(0L, Math::addExact);

        FinalReport candidate = new FinalReport(
                requiredUnits.size(),
                attempts,
                uniqueById.size(),
                total,
                groups);

        return new RunSummary(
                requiredUnits.size(),
                succeededUnits,
                List.of(),
                Optional.of(candidate));
    }

    public static void main(String[] args)
            throws InterruptedException {
        WorkUnit p0 = new WorkUnit(0, List.of(
                new RawSale("E-01", "SALE",
                        "USD", "PHONE", 1200L),
                new RawSale("E-02", "SALE",
                        "USD", "BOOK", 500L)
        ), false);

        WorkUnit p1 = new WorkUnit(1, List.of(
                new RawSale("E-03", "SALE",
                        "USD", "PHONE", 300L),
                new RawSale("E-04", "SALE",
                        "USD", "LAPTOP", 2500L)
        ), false);

        WorkUnit p2 = new WorkUnit(2, List.of(
                new RawSale("H-01", "HEARTBEAT",
                        "-", "-", 0L),
                new RawSale("E-03", "SALE",
                        "USD", "phone", 300L),
                new RawSale("E-05", "CORRECTION",
                        "USD", "PHONE", -100L),
                new RawSale("E-06", "SALE",
                        "USD", "BOOK", 200L)
        ), false);

        WorkUnit p3Fails = new WorkUnit(3, List.of(
                new RawSale("E-07", "SALE",
                        "USD", "PHONE", 999L)
        ), true);

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            RunSummary ok = execute(List.of(p0, p1, p2), pool);
            System.out.println("successRun="
                    + ok.succeededUnits() + "/"
                    + ok.expectedUnits()
                    + " failed=" + ok.failedUnitIds()
                    + " finalCandidate="
                    + ok.finalCandidate().isPresent());

            FinalReport report =
                    ok.finalCandidate().orElseThrow();
            System.out.println("businessAttempts="
                    + report.businessAttempts());
            System.out.println("uniqueEvents="
                    + report.uniqueEvents());
            System.out.println("totalCents="
                    + report.totalCents());

            Map<String, Stats> ordered = new TreeMap<>();
            report.groups().forEach((key, stats) ->
                    ordered.put(key.currency() + "/"
                            + key.category(), stats));
            ordered.forEach((key, stats) ->
                    System.out.println(key
                            + " count=" + stats.count()
                            + " sum=" + stats.sumCents()));

            RunSummary incomplete = execute(
                    List.of(p0, p1, p2, p3Fails), pool);
            System.out.println("failureRun="
                    + incomplete.succeededUnits() + "/"
                    + incomplete.expectedUnits()
                    + " failed=" + incomplete.failedUnitIds()
                    + " finalCandidate="
                    + incomplete.finalCandidate().isPresent());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Output of the `System.out.println` lines:

```text
successRun=3/3 failed=[] finalCandidate=true
businessAttempts=7
uniqueEvents=6
totalCents=4600
USD/BOOK count=2 sum=700
USD/LAPTOP count=1 sum=2500
USD/PHONE count=3 sum=1400
failureRun=3/4 failed=[3] finalCandidate=false
```

### 14.1. What Does This Model Guarantee?

1. **Fan-out:** `WorkUnit` tasks can run across multiple threads of `ExecutorService`, without reading P0, P1, and P2 sequentially.
2. **Error isolation:** `handle` turns each future into `Outcome(unitId, result, error)`, so P3's failure does not hide results from P0–P2.
3. **Barrier:** `allOf` over outcome futures completes only after every unit finishes.
4. **Exact required set:** `execute` validates non-duplicate unit IDs; `FinalReport` is produced only when **all** units succeed.
5. **Deterministic merge order:** results are sorted by `unitId` rather than relying on completion order as business order.
6. **Cross-unit dedup:** duplicate `E-03` with matching canonical data contributes one effect; matching ID with conflicting payload throws an exception.
7. **Checked arithmetic:** `Stats::plus` and final summing use `Math.addExact` for counts and sums in the example.
8. **Separating results from mutable state:** `List.copyOf`, `Map.copyOf`, and immutable records protect candidate results from casual mutation.
9. **Submission overload:** `RejectedExecutionException` is recorded as a failure outcome rather than losing the unit from the expected set.
10. **Executor lifecycle:** `shutdown` and `awaitTermination` stop new submissions and clean up the pool after the demo.

### 14.2. Limits That Must Not Be Overgeneralized

- `CompletableFuture.supplyAsync` does not manage source offsets, checkpoints, watermarks, retry state, or sink transactions.
- `finalCandidate=true` does **not** mean the report was durably committed/published; quality gates, reconciliation, staging, and publication pointers are still needed.
- `List.copyOf` does not deep-copy nested mutable objects: the demo relies on immutable records.
- In-memory `WorkUnit` collections represent a known source scope; production needs file/partition offset ranges and valid source snapshots.
- The demo uses `newFixedThreadPool(3)` on three/four finite units; its internal queue is not a bounded budget for unbounded streaming data.
- `simulatedFailure` is intentionally synthetic; there is no real network I/O, deadline, exponential backoff, or transaction ambiguity.
- `execute` does not retry; P3's failure leaves `finalCandidate` empty. Production retry policies must evaluate permanent vs. transient errors, attempt IDs, deadlines, and idempotency.
- On conflicting payloads for the same ID, `execute` throws an exception. Production should convert that into a **fan-in stage** failure outcome, log an audit entry, and block publication.
- Demo data uses USD only. With multiple currencies, a global `totalCents` sum is meaningless without splitting or converting with versioned exchange rates.
- Negative corrections are assumed to be **verified valid deltas**; real business logic needs links to original facts, IDs/revisions, retraction rules, and reconciliation.
- `Math.addExact` catches intermediate overflow; if results must be invariant to merge order across huge numeric ranges, use a wider numeric type (such as `BigInteger`).
- A caller can read `FinalReport` in RAM from the demo, yet that is not a published snapshot. Publication requires a dedicated durable/atomic protocol.

### 14.3. Handling Failures During Fan-in Itself

Work units are not the only things that fail. The final merge step itself can fail due to duplicate conflicts, overflow, reference mismatches, or validators. Production should treat fan-in as a **stage with its own failure states**:

```text
unitOutcomes: all SUCCESS
    -> merge started
    -> conflict / overflow
    -> run state = BLOCKED
    -> no publish
```

Never set `published=true` immediately after `allOf.join()` and then merge afterward; if merging fails, public state would report falsely.

## 15. Bounded Retries: Never Treat a Failed Future as Reason for Infinite Retries

Suppose P2 fails to read the source with HTTP 503. A sound retry policy might specify:

```text
maxAttempts = 3 (including initial attempt)
perAttemptTimeout = 2 seconds
overallDeadline = 8 seconds
backoff = exponential with jitter
retryable = 429 / 503 / transient network
nonRetryable = schema conflict / invalid business key
idempotencyKey = (runId,partitionId,sourceSnapshot,logicVersion)
```

These parameters are **examples only**; tune them to SLAs, service capacity, error profiles, and data policies.

### 15.1. Retries Must Preserve Logical Identity

A single unit `P2` may execute across three attempts:

```text
P2 attempt 1 -> NETWORK_TIMEOUT
P2 attempt 2 -> NETWORK_TIMEOUT
P2 attempt 3 -> SUCCESS
```

Never create three distinct unit outputs with separate IDs and merge all three. The source scope needs one logical `workUnitId=P2`, while `attemptId` solely tracks execution; **only one attempt is accepted/committed**.

### 15.2. Retrying Sink Writes Differs from Retrying Source Reads

Reading an immutable source snapshot is generally safe to retry on clear transient failures. For database writes:

```text
Client sends update for event E-17
Database commits successfully
Response/ACK is lost
Client observes TimeoutException
```

Blindly retrying `revenue = revenue + amount` double-counts revenue. Use:

- `eventId`/`idempotencyKey` for business effect identity;
- Unique constraints or a ledger `(projectionId, eventId)`;
- Transactions writing the ledger atomically with aggregate/sink effects where possible;
- Commit marker lookup when a timeout leaves the outcome unknown;
- Outbox/inbox or transactional sink connectors across disparate systems.

**A failed Future does not prove external side effects rolled back.**

### 15.3. Retries Must Not Amplify Overload

If a sink handles 100 requests/s and 30% time out, having every task immediately retry three times drives load even higher. Implement:

1. Retryable error classification.
2. Run-wide and per-key/partition retry budgets.
3. Exponential backoff with jitter.
4. Respect for `Retry-After` headers and downstream limits.
5. Concurrency reduction/circuit breaking per policy during sustained overload.
6. Tracking in-flight counts and bytes, not just thread counts.
7. Stopping when the overall deadline expires rather than turning a hiccup into a retry storm.

### 15.4. Limits of `CompletableFuture.delayedExecutor`

Java 17 provides `CompletableFuture.delayedExecutor(delay, unit, executor)` to schedule continuations after a delay. It helps implement backoff **without blocking a thread via `Thread.sleep`**. However, it does not provide max attempts, jitter, circuit breakers, idempotency, source progress, or bounded scheduling. If the executor rejects the delayed task, that failure must keep the unit marked incomplete rather than silently dropping it.

### 15.5. Never Mask Permanent Errors with Wrong Fallbacks

`IllegalArgumentException("invalid currency")` indicates likely bad input data per contract. Replacing it with `new PartitionResult(id, List.of())` silently drops revenue. Persist raw records to quarantine with identity and commit tracking, or `BLOCK` the run when completeness cannot be guaranteed.

## 16. Collecting Multiple Errors Before Deciding: Avoid "Seeing Only the First Error"

A run has 20 partitions with three distinct failures:

```text
P3  -> SCHEMA_VERSION_UNSUPPORTED
P7  -> SOURCE_TIMEOUT
P15 -> RATE_LIMITED
```

Calling `allOf(...).join()` and catching a single `CompletionException` drops P7 and P15 from diagnostic reporting. Using `Outcome` yields:

```text
OUTCOMES:
  P0  SUCCESS
  P1  SUCCESS
  P2  SUCCESS
  P3  FAILURE(SCHEMA_VERSION_UNSUPPORTED)
  ...
  P7  FAILURE(SOURCE_TIMEOUT)
  ...
  P15 FAILURE(RATE_LIMITED)

DECISION:
  requiredComplete = false
  retryableUnits = [P7,P15]
  blockedUnits   = [P3]
  finalPublish   = false
```

### 16.1. Never Use `Throwable.getMessage()` as the Sole Error Code

Error text varies across library versions and can leak sensitive data. Use **typed exceptions**, stable error codes, or explicit classification enums:

```java
enum ErrorKind {
    INVALID_DATA,
    REFERENCE_MISSING,
    SOURCE_TIMEOUT,
    RATE_LIMITED,
    SINK_COMMIT_UNKNOWN,
    CANCELLED,
    INTERNAL_BUG
}
```

Keep `Throwable` and stack traces in access-controlled logs/traces for debugging. Consumers and metric labels should use `ErrorKind`, `stage`, and `runId` (keeping cardinality bounded) instead of raw messages.

### 16.2. Per-Attempt Audits and Final Unit Status Are Different Data

A unit with three attempts produces three attempt audit records, yet `P2`'s **logical status** is singular:

```text
P2 attempts = 3
P2 committed accepted result = 1
P2 final status = SUCCESS
```

A metric showing `attempts_total=3` does not mean revenue was booked three times. Separate `attemptId`, `logicalUnitId`, and `resultCommitId`.

### 16.3. Grouping Errors by Severity

In some systems, detecting a schema error in P3 means **stopping further task launches** because the entire source version may be unsupported. In others, only P3 goes to quarantine. Base decisions on the contract:

| Policy | Condition | Consequence |
|---|---|---|
| STOP WHOLE RUN | Mandatory data cannot be processed reliably | No FINAL |
| RETRY UNIT | Transient error within budget | Keep unit pending |
| SKIP RECORD | Record excluded per defined business rule | Audit reason, do not aggregate |
| QUARANTINE | Record preserved for repair/replay | Durable record + source identity |
| PROVISIONAL | Consumer permits missing data with explicit labels | Declare scope/completeness |
| FINAL | All required gates PASS and output committed | Atomic snapshot publication permitted |

Never funnel both code bugs and data errors into a single `exceptionally(error -> emptyList)`.

## 17. Aggregated Results and Correctness of Java Collections / Stream API

In `DATA_PROCESSING`, a task may read/normalize and return:

```java
record PartitionPartial(
        int partitionId,
        Map<GroupKey, Stats> totals,
        Set<String> distinctEventIds
) {}
```

However, partial structures must match the mathematical properties of the aggregation.

### 17.1. Keyed Merging for SUM/COUNT

For **non-overlapping inputs**:

```text
Partial A: PHONE/USD count=2 sum=1500
Partial B: PHONE/USD count=1 sum=-100
=> Combined: PHONE/USD count=3 sum=1400
```

`Stats::plus` with `Math.addExact` prevents silent overflow. However, if partials **both contain `E-03`** across two partitions, simply summing partial stats **cannot** subtract the duplicate. Section 14's demo intentionally collects normalized events and deduplicates across partitions before aggregating. At large scale, repartition by event ID prior to aggregation or maintain durable dedup state/ledgers.

### 17.2. Merge Averages via `(sum, count)` Pairs

```text
Partition A: sumA=100, countA=2  -> avgA=50
Partition B: sumB=900, countB=9  -> avgB=100

Global avg = (100+900)/(2+9)
           = 1000/11 ≈ 90.91
```

Averaging 50 and 100 to get 75 is **wrong** for the average across 11 events. Keep `(sum, count)` intact until final reduction; divide and round once per monetary/precision policy.

### 17.3. `COUNT(DISTINCT)` Cannot Sum Local Distinct Counts

```text
P0 distinct IDs = {E1,E2}
P1 distinct IDs = {E2,E3}

2 + 2 = 4          (globally wrong)
|union IDs| = 3    (globally right)
```

For exact distinct counts, merge ID sets or partition by identity. Approximate sketches reduce RAM, yet must never discard required transactions. Running asynchronously in parallel **never alters** the mathematical rules of aggregation.

### 17.4. Never Share a Mutable `HashMap` Across All Tasks

```java
// ANTI-PATTERN: HashMap is not thread-safe and mutable Stats
// lacks atomic updates.
tasks.forEach(task -> CompletableFuture.runAsync(
        () -> sharedMap.get(key).add(amount), executor));
```

Instead:

- Have each task return immutable/unshared results;
- Run fan-in after the barrier with a single owner merging by key;
- Or use keyed/partitioned reducers, state backends, and transactions;
- If using a concurrent map, understand synchronization for **both map and value**, dedup, retries, and rollbacks.

### 17.5. Sort Output by Business Key When Required

Future completion order is a scheduling detail. For deterministic output, sort by `(currency, category, businessDay, windowStart)` with an explicit comparator and tie-breakers; never rely on completion order or `HashMap` iteration order.

### 17.6. Collectors Do Not Replace Commit Protocols

An associative collector proves only that state merges mathematically; it does not prove **each partial arrived exactly once** after retries or that the sink published atomically. If a mapper reruns and resubmits an old partial, totals can still double.

## 18. Finite Batches: Splitting Work, Recovering, and Publishing per Run

A job processing 20 files:

```text
Run R:
 expectedUnitIds = {F00,...,F19}
 sourceSnapshot = S42
 logicVersion = sales-v5
 referenceVersion = products-v8

For each F:
 read -> normalize -> filter -> join -> partial summary

allOf/outcomes -> compare expected/actual -> merge
               -> stage -> reconcile -> atomic publish
```

### 18.1. One Failing File Does Not Make "19/20 Done" Ready for FINAL

If F19 times out, outputs for F00..F18 can remain in staging. Once F19 retries successfully and passes validation, the merge produces a complete candidate. Never use `completeOnTimeout(emptyList)` to make `allOf` succeed falsely.

### 18.2. Suggested Per-Work-Unit State

```text
unitId
required = true/false
sourceRange/fileChecksum
attemptId
status = PENDING/RUNNING/SUCCEEDED/FAILED/COMMITTED
errorKind
outputChecksum/rowCount
logicVersion/referenceVersion
commitMarker
```

A runtime `SUCCEEDED` task does not guarantee the output is durably `COMMITTED`. A retry after a lost ACK can produce two intermediate results; only one attempt is selected to commit per protocol.

### 18.3. When Results Exceed RAM

You do not need to collect every record from 20 files into a giant `List<CompletableFuture<List<Event>>>`. Instead:

1. Each task writes its partial result to staging under a dedicated key with manifest/checksum.
2. The Future returns **small metadata**: `(unitId, partPath, count, checksum)`.
3. Fan-in verifies manifests/commit markers.
4. Reducers stream partials in chunks and merge within a memory budget.
5. Publish a snapshot/table version once validation passes.

For many files or millions of events, this keeps heap usage controlled compared to holding all payloads in RAM, provided storage and manifest protocols preserve correctness.

## 19. Streaming: Java Futures Differ from a Stream Processing Runtime

`CompletableFuture` abstracts a computation that will finish. `java.util.stream.Stream` abstracts traversing a sequence. Neither automatically provides:

- Coordinated checkpoints across source, state, and sink;
- Event-time watermarks and allowed lateness;
- Keyed state / remote state stores;
- Partition rebalancing and fencing;
- End-to-end backpressure on continuous sources;
- Exactly-once semantics across sinks without a shared transaction;
- Distributed shuffles and durable retries.

### 19.1. A Window Needing Multiple Async Enrichments

Suppose a window collects 3 events and needs two reference lookups:

```text
Events W = [10:00,10:05)
  -> enrich product reference async
  -> enrich currency rates async
  -> join/groupBy
  -> ON_TIME / LATE revision
  -> FINAL when watermark reaches condition
```

If a required enrichment times out, never substitute an empty object and publish `FINAL`. If cached reference fallback is permitted by contract, preserve version and quality metadata. While valid late events may still arrive, `ON_TIME` output is not yet `FINAL`.

### 19.2. Bounded Async I/O and Event Ordering

On a continuous stream, a slow event can allow later events to finish first. When each event gets its own future:

- Completion order does not match event-time or offset order.
- To commit contiguous source offsets, track progress of earlier offsets; never ACK offset 105 while 104 remains uncommitted per contract.
- If keyed state requires ordering per business key, serialize processing per key or reorder/merge by version/event time per policy.
- Bound in-flight async requests and bytes so window state and queues cannot grow without limit.

### 19.3. Window Revisions Are Not New Business Facts

```text
W0: EARLY    revision 1 -> sum=300
W0: ON_TIME  revision 2 -> sum=450
W0: FINAL    revision 3 -> sum=500
```

A consumer of **full-value UPSERT** must keep the latest revision value `500`, **not** sum `300+450+500 = 1250`. Async tasks may compute revisions multiple times; business output depends on result semantics, not how many times a future finished.

### 19.4. Timeouts vs. Watermarks and State TTL

If a key has an outstanding async enrichment while the watermark advances past the window, the record is still in flight. The engine must define how watermarks, pending async operations, and allowed lateness interact. Never drop state prematurely just to save memory, and never advance watermarks past policy to hide a slow future. Late or missing outcomes must follow contract-defined paths.

## 20. Distributed Processing: Local Futures Cannot Replace Coordinators and Commits

In a multi-node cluster, a worker on node A can crash, the network can partition, or a coordinator can fail over. A `CompletableFuture` in the coordinator's JVM cannot prove durable state on another node.

### 20.1. Distributed Failure Scenarios

| Scenario | Required Action |
|---|---|
| Worker crashes before writing output | Retry unit from source snapshot |
| Worker writes output then disconnects | Check commit marker before retrying |
| Two attempts both complete | Commit only one valid result per logical unit |
| Stale worker returns after rescale | Fencing generation/lease token prevents overwriting newer output |
| Network partition causes coordinator timeout | Distinguish unknown outcome from rolled-back |
| Reducer missing a partial | Do not generate `FINAL` missing a unit |
| Partial used wrong logic/reference version | Reject and rebuild |
| Hot key slows down a reducer | Skew handling and bounded state; never drop events |
| Checkpoint and sink commit out of sync | Recovery protocol, transactions/outbox |

### 20.2. Commit Flow

```mermaid
flowchart LR
    A[Logical unit + source snapshot] --> B[Attempt A]
    A --> C[Attempt B retry]
    B --> D[Staging result A]
    C --> E[Staging result B]
    D --> F{Commit protocol + fencing}
    E --> F
    F --> G[One accepted attempt / unit]
    G --> H[Fan-in all required units]
    H --> I[Validate + publish snapshot]
```

Fencing ensures an older attempt cannot commit after a newer attempt has won—**not** that prior attempts vanish. Audits/metrics can record both attempts; business results take only the accepted outcome.

### 20.3. "Quorum" Does Not Automatically Mean Complete Data

When reading the same replicated object across 3 replicas, quorum or first-success under a valid consistency contract can yield valid data. Yet if three partitions each contain **a different slice** of revenue, "2/3 completed" is **not** a quorum on the same data—it is missing 1/3 of the scope. Never apply replication quorum rules to partitioned aggregations without checking data semantics.

## 21. End-to-End Verification and Fault Injection

### 21.1. Invariants on the Required Set

```text
ExpectedUnitIDs = committed/acceptedUnitIDs

For each logical unit:
  acceptedAttemptCount == 1

No missing, duplicate, or wrong-version units
in the FINAL snapshot.
```

In the demo, `succeededUnits == expectedUnits` is the minimum condition to construct a candidate; production additionally requires accepted commit markers and source scope proof of completeness.

### 21.2. Invariants on COUNT/SUM

```text
Unique accepted event IDs
  -> SUM/COUNT by (currency,category,window,...)
  -> reconcile against sequential baseline on same source snapshot

Retrying same eventId/payload does not change output.
Conflicting eventId/payload must STOP or follow
correction/revision policy.
```

For the 6 unique events in the demo:

| Group | COUNT | SUM (cents) |
|---|---:|---:|
| USD/BOOK | 2 | 700 |
| USD/LAPTOP | 1 | 2,500 |
| USD/PHONE | 3 | 1,400 |
| **Total** | **6** | **4,600** |

If inputs complete in a different order, output must remain equivalent. If a partial is missing, never "patch" totals by labeling remaining groups `FINAL`.

### 21.3. Test Matrix

| Test Case | Expectation |
|---|---|
| 3/3 units succeed | Collect 3 outcomes, dedup, exact totals |
| 1 required unit fails | No `FINAL` candidate produced |
| 2 units fail differently | Keep **both** errors in outcome report |
| Duplicate unit ID | Reject run before fan-out |
| Rejected submission | Unit still gets failure outcome, never lost |
| Same event ID/payload redelivered | Single business effect |
| Same event ID/different payload | BLOCK merge, do not publish |
| Branch A finishes after B/C | Output independent of completion order |
| Future completes exceptionally | Plain `allOf` fails; `handle`-wrapped outcomes still collect all |
| Cancelled future | Status CANCELLED/FAIL, never treated as success |
| `anyOf` hits error before success | Returns first error, not "first success" |
| `orTimeout` yet background task writes sink | Never blindly re-execute side effect |
| `completeOnTimeout(emptyList)` on required unit | Test rejects invalid fallback |
| Executor queue full | Backpressure/rejection handled intentionally |
| 1-thread pool, task awaits inner task on same pool | Test catches starvation, refactors to composition |
| Retry after lost ACK | Never double-applies effect |
| Merge `long` overflow | STOP or switch to wider numeric type |
| Multiple currencies | Never sum into unitless total |
| Weighted partial averages | Merge `(sum, count)`, never average averages |
| Mapper retries partial | Only one accepted attempt |
| One partition schema drift | Block publish or quarantine per policy |
| Late window event | Revision/correction per allowed lateness |
| Sink notification timeout after commit | Inspect transaction/outbox, never guess rollback |
| Reader viewing older snapshot | Never observes mixed old/new revisions |

### 21.4. Fault Injection at Exact Boundaries

A thorough test suite injects faults:

1. **Before submitting** a unit;
2. **After submission, before result**;
3. **After computation, before staging**;
4. **During staging**;
5. **After staging, before quality gate**;
6. **After validation, before commit**;
7. **After commit, before ACK**;
8. **After publication pointer commit, before notification**.

At each boundary, verify unit state, run state, source progress, committed effects, and the version visible to consumers. On failure, retries must preserve identity; never generate "new revenue" from a duplicate attempt.

## 22. Observability: Measuring Tasks, Runs, and Commits Separately

For async tasks, counting "tasks completed" is rarely enough. Distinguish:

| Metric | What It Measures | What Must Not Be Inferred |
|---|---|---|
| `tasks_submitted_total` | Submission attempts or accepted submissions per definition | Unique work units |
| `executor_rejections_total` | Rejections on full queue/shutdown | Processed units |
| `tasks_in_flight` | Currently active/unfinished tasks | Exact RAM bytes |
| `executor_queue_depth` | Tasks waiting in executor queue | Total requests waiting in external systems |
| `outstanding_bytes` | In-flight payloads/responses | Total retained heap/RSS |
| `task_success_total` | Attempts completing normally | Committed output |
| `task_failure_total{kind=...}` | Failed attempts by category | Lost business records |
| `retry_attempts_total` | Number of retries | New transactions |
| `time_to_complete_seconds` | Task latency distribution | Final publication time |
| `queue_wait_seconds` | Delay waiting for a worker | Business validity |
| `run_required_units_missing` | Logical units lacking results | Cause of data loss |
| `fan_in_merge_seconds` | Merge/dedup/validation cost | Durable sink write |
| `publication_commit_seconds` | Time to commit publication | All caches refreshed |
| `source_lag` / `watermark_lag` | Progress relative to source/event time | All physical events received |

Correlate logs/traces using `runId`, `unitId`, `attemptId`, and correlation IDs, yet **never** put `eventId` or raw payloads into unbounded-cardinality metric labels. Logs can duplicate or drop; exact transaction counts must rely on committed ledgers/results.

### 22.1. Distinguishing Task Latency from Fan-in Latency

```text
Task P0: 1s
Task P1: 2s
Task P2: 9s

If started together:
  Fan-in >= ~9s (+ overhead)
  Not 1 + 2 + 9 = 12s
```

For dependent tasks, critical path differs from a simple max. For example, reading metadata → fetching details creates a serial chain. Measure **critical path**, queue wait, network time, CPU time, and commit latency separately to optimize the true bottleneck.

### 22.2. Cluster-Wide p99 Is Not the Average of Worker p99s

When one partition is skewed, its p99 can spike while the cluster mean stays low. Never average worker p99 values to estimate global p99; use properly bucketed histograms or sufficient raw samples to compute true percentiles.

### 22.3. Backpressure Alerts

Alert when:

- Queue depth/bytes grow steadily;
- Many submissions are rejected;
- Timeouts/retries exceed budget;
- Executor active threads remain pegged at capacity;
- Sink p99 and commit latency rise;
- Source lag/watermark lag climbs despite low CPU;
- Missing required units fail to decrease toward deadline.

**Never increase concurrency blindly**: if the bottleneck is a sink rate limit, adding threads worsens timeouts and memory pressure.

## 23. Common Pitfalls When Aggregating Concurrent Tasks

1. **Treating `allOf` as returning `List<T>`.** Its return type is `CompletableFuture<Void>`.
2. **Calling `allOf.join()`, ignoring exceptions, and publishing anyway.** An exceptional barrier is a failure.
3. **Reporting only one exception from `allOf`, discarding other partitions' errors.** Makes recovery difficult.
4. **Replacing a required failure with `List.of()` in `exceptionally`.** Turns missing data into zero.
5. **Confusing `whenComplete` with `handle`.** Observation callbacks do not recover errors.
6. **Using `anyOf` to merge partitions holding different data.** Picks one slice and drops the rest.
7. **Assuming `anyOf` always returns the first success.** It can return the first exception.
8. **Checking `isDone` and assuming success.** Done includes exceptional and cancelled completions.
9. **Calling `get(timeout)` and assuming the physical task stopped.** It only limits caller wait time.
10. **Attaching `orTimeout` and assuming the database rolled back.** Background tasks can still commit.
11. **Calling `cancel(true)` on `CompletableFuture` expecting guaranteed thread interruption.** No such guarantee exists.
12. **Adding a local timeout directly onto a shared future without considering other consumers.** Mutates shared state.
13. **Forgetting to handle `RejectedExecutionException` on submit.** A required unit vanishes from tracking.
14. **Using `newFixedThreadPool` and assuming its queue is bounded.** Tasks can pile up unboundedly.
15. **Creating one future per record in an unbounded stream.** Uncontrolled RAM/queue growth.
16. **Calling `Thread.sleep` on worker threads for retry backoff.** Ties up execution threads.
17. **Calling `join` inside a task waiting on another task in the same single-thread pool.** Starvation/deadlock.
18. **Relying on completion order as event-time or partition order.** Scheduling does not carry business semantics.
19. **Mutating a global `ArrayList` concurrently inside `whenComplete`.** Data races and non-deterministic contents.
20. **Using `ConcurrentHashMap` and assuming mutable values update atomically.** Value-level races still happen.
21. **Summing partial totals from multiple retry attempts.** Double-counts data.
22. **Failing to deduplicate identical event IDs across source partitions.** Totals break on redelivery/repartition.
23. **Deduplicating by `orderId` instead of event ID/revision.** Drops valid corrections.
24. **Summing across different currencies or reference versions.** Invalid units/scopes.
25. **Treating `SUCCEEDED` task counts as `COMMITTED` units.** Missing durable markers.
26. **Publishing partial results as `FINAL` while a required partition failed.** Dashboards show incomplete reports.
27. **Treating normal future completion as passing quality gates.** Join fan-out, schema, and overflow bugs can still exist.
28. **Swallowing `InterruptedException` and proceeding as if the run succeeded.** Violates cancellation policy.
29. **Using `Throwable.getMessage()` as metric labels.** Leaks data and explodes cardinality.
30. **Testing only happy paths, ignoring timeouts after commit.** Misses a dangerous source of duplicates.
31. **Attaching one default fallback for both permanent and transient failures.** Hides bugs and data corruption.
32. **Confusing `CompletableFuture` with a distributed streaming runtime.** Futures lack watermarks, checkpoints, and source replay.
33. **Forgetting to shut down executors.** Threads and resources outlive the run.
34. **Claiming "exactly once" just because `allOf` ran once.** Replays and external transactions outside the JVM can still duplicate effects.

## 24. Practice Exercises

**Exercise 1 — Identify relationships.** Given three operations: reading orders, reading product references, and fetching payment by `order.paymentId`. For each pair, pick `thenCombine` or `thenCompose` and explain why.

**Exercise 2 — `runAsync` vs. `supplyAsync`.** One task only clears a cache; another returns `PartitionResult`. Which API fits each? Why avoid writing results into a shared global `ArrayList`?

**Exercise 3 — `get` vs. `join`.** Describe the exception types involved; why can calling `join` on an incomplete future block and cause starvation?

**Exercise 4 — `allOf`.** Three futures finish at t=1s, 2s, and 5s. When can the barrier complete? What is the barrier's result type?

**Exercise 5 — One failure in `allOf`.** P0/P1 succeed while P2 completes exceptionally. What does `allOf.join()` do? Are P0/P1 cancelled automatically?

**Exercise 6 — Collect all errors.** P3 has a schema error, P7 times out, and P15 is rate-limited. Design `Outcome(unitId, result, errorKind)` and explain how `handle` + `allOf` preserves all three errors.

**Exercise 7 — `whenComplete`.** Why is logging inside `whenComplete` not equivalent to recovery? Contrast with `exceptionally` and `handle`.

**Exercise 8 — Fallback.** A required sales partition times out. May you use `exceptionally(e -> List.of())`? Give an example where an equivalent fallback is valid.

**Exercise 9 — `anyOf`.** Future A fails at 100 ms; Future B succeeds at 200 ms. What does `anyOf(A, B)` return? How do you implement true first-success semantics?

**Exercise 10 — First-success read.** When reading the same reference snapshot from two replicas, what consistency/version conditions must be verified before accepting the fastest response?

**Exercise 11 — Timeouts.** Compare `get(2, SECONDS)`, `orTimeout(2, SECONDS)`, and `completeOnTimeout(default, 2, SECONDS)`. Is the background task guaranteed to be interrupted?

**Exercise 12 — Cancellation.** A user cancels a run while two tasks are writing to the sink. Why doesn't `CompletableFuture.cancel(true)` roll back writes? Describe cleanup and checking commit markers.

**Exercise 13 — Uncertain commit.** An HTTP write times out yet the database may have committed. Design an idempotency key and verification step to prevent double writes.

**Exercise 14 — Overload.** An 8-thread executor with queue size 64 fills when submitting unit 73. Why must the caller catch `RejectedExecutionException` and retain the unit in the expected set?

**Exercise 15 — Byte budget.** A queue holds 64 tasks, each with a 10 MiB payload. How many payload bytes can sit in the queue alone in that scenario? Why bound total in-flight payloads too?

**Exercise 16 — Deadlock/starvation.** A pool has one thread; an outer future runs on that pool and calls `join` on an inner future submitted to the same pool. Explain why it stalls and rewrite using `thenCompose`.

**Exercise 17 — Java demo.** Run `AsyncFanInDemo` and explain `businessAttempts=7`, `uniqueEvents=6`, and `totalCents=4600`.

**Exercise 18 — Partial failure.** In the demo, P3 fails while P0–P2 succeed. Why is `finalCandidate=false`? Where can partial data be held for retry without publishing an incomplete report?

**Exercise 19 — Duplicate conflict.** Change P2's `E-03` amount from 300 to 301. What happens during fan-in? Why must you not pick whichever arrived first?

**Exercise 20 — Completion order.** Add varying simulated delays to P0/P1/P2 so P2 finishes before P0. Should the demo's totals or print order change?

**Exercise 21 — Retrying a unit.** P2 retries for three attempts. Design `workUnitId`/`attemptId` and commit markers so only one partial is accepted.

**Exercise 22 — Error policies.** Classify schema error, 503, rate limit, duplicate ID conflict, unknown sink commit, and cancellation into RETRY/STOP/QUARANTINE/UNKNOWN.

**Exercise 23 — Multi-currency.** Add EUR records. Design `GroupKey(currency, category)` and explain why a single global `totalCents` no longer carries a valid currency.

**Exercise 24 — Partial averages.** P0 has `sum=100, count=2`; P1 has `sum=900, count=9`. Merge the average properly via `(sum, count)` and explain why averaging averages fails.

**Exercise 25 — COUNT DISTINCT.** P0 has `{E1, E2}`; P1 has `{E2, E3}`. Compute the global unique count and design cross-partition dedup.

**Exercise 26 — Streaming windows.** A window emits `EARLY=300`, `ON_TIME=450`, `FINAL=500` under full-value upsert. What does the consumer keep? Why not sum the three revisions?

**Exercise 27 — Watermarks.** An async enrichment future keeps a window's event pending while the watermark reaches `FINAL`. What policies must the engine check before evicting window state?

**Exercise 28 — Multi-sink.** Database commit succeeds while webhook notification fails. Are the two sinks atomic? Propose an outbox and idempotent relay.

**Exercise 29 — Monitoring.** Propose metrics separating submissions, queue wait, task latency, retries, committed units, source lag, publication commit, and outstanding bytes.

**Exercise 30 — Fault injection.** Tabulate expected outcomes for crashes before submit, after submit, after staging, before transaction commit, after commit before ACK, and after publication before notification.

**Exercise 31 — Correctness test.** Build a sequential baseline over 100,000 events, then fan out across multiple concurrency levels. Reconcile `SUM/COUNT` per group and verify output invariance to completion order.

**Exercise 32 — Architecture review.** Critique this pseudo-code:

```java
for (Event event : events) {
    CompletableFuture.supplyAsync(() -> write(event))
        .exceptionally(e -> null);
}
publishFinal();
```

List at least six flaws involving completion, error swallowing, bounded concurrency, idempotency, durable commit, source progress, and publication.

### Hint for Exercise 9

```text
A: exceptional completion at 100ms
B: successful completion at 200ms

anyOf(A,B) => exceptional completion from A.
Not B, even though B succeeds later.
```

To select the first success, use an algorithm or utility with a clear contract: ignore individual failures, continue waiting on remaining candidates, fail when **all** fail, and handle timeouts/cancellation for unneeded calls.

### Hint for Exercise 15

```text
64 tasks × 10 MiB = 640 MiB payload
```

This counts only queued payload assumptions. Running tasks, request buffers, retained results, object headers, GC, and native memory also consume RAM. Bounding queue length by item count alone cannot guarantee total memory stays under 640 MiB.

### Hint for Exercise 32

```text
Does not wait for futures to finish;
Does not collect failures by ID;
exceptionally(e -> null) hides required failures;
No task/in-flight byte limits;
No idempotency against external sink;
No transaction/commit markers;
No deadline/cancellation/cleanup;
publishFinal() runs while sink writes are pending or failed;
No source scope verification or reconciliation.
```

A proper rewrite identifies the **required unit set**, creates futures under bounded concurrency, collects typed outcomes, retries per policy, validates, commits durably, and only then publishes. Simply adding `allOf` while keeping the other bugs is insufficient.

## 25. Key Takeaways

**Collecting results from asynchronous tasks is a correctness problem, not just a speed optimization.** `supplyAsync` starts work, `thenApply/thenCompose/thenCombine` express dependencies, `allOf` forms a completion barrier, and `anyOf` picks the earliest completion—even if it is an error. `exceptionally` recovers with a fallback, `handle` converts success/failure into an outcome, and `whenComplete` is primarily for observation. **Never** replace a required source failure with an empty result and treat it as success.

In **DATA_PROCESSING**, every result must carry **`workUnitId`, source scope, `attemptId`, logic/reference version**, grouping key, and currency. At fan-in, reconcile against expected units, preserve all errors, deduplicate by identity, merge `SUM/COUNT` properly, check for overflow, and respect join/window semantics. `CompletableFuture` timeouts and cancellation **do not roll back** I/O; retries need deadlines, backoff, idempotency, and verification of uncertain commits. Executors need concurrency, queue, and byte budgets plus real backpressure.

In batch, accept only one committed attempt per unit; in streaming, never substitute completion order for event time or sum UPSERT revisions as new events; in distributed systems, use checkpoints, fencing, and transactional publication. **Future completed ≠ work committed ≠ output publishable.** A trustworthy pipeline passes all three boundaries: **collect all required outcomes, verify correctness, and publish atomically after durable output.**
