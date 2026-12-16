# Limits of a Single-Result Future for Multi-Record Streams

## 1. A Future Represents a Single Completion

`CompletableFuture` is very useful when an asynchronous task produces a single result: loading a profile, computing a report, confirming a transaction, or calling a service. When the future completes, the caller receives either a value or an error. Stages such as `thenApply`, `thenCompose`, and `thenCombine` express dependencies among those results.

However, many dataflow pipelines do not process a single isolated result. They process thousands or millions of records, ingest continuous events, partition data, maintain state, and emit outputs at the pace downstream can absorb. When applying `CompletableFuture` to multi-record workloads, recognize the boundaries of this abstraction.

**A `CompletableFuture<T>` represents a single completion with one result `T` or an exception.** `T` may be a record, a `List` of records, a data page, or a summary. Even if `T` is `List<Record>`, the future completes only once with the entire list. It does not emit individual records incrementally based on consumer demand.

Example:

```java
CompletableFuture<List<Order>> ordersFuture =
    CompletableFuture.supplyAsync(repository::loadAllOrders);
```

The caller receives the `List` only once `loadAllOrders` returns. If each order needs processing as soon as it is read, holding the entire result in a `List` increases memory usage and latency.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. We analyze the difference between a future and a multi-record stream, fan-out/fan-in with multiple futures, limits of `allOf`, memory and concurrency pressure, result ordering, per-record errors, cancellation, and backpressure. We then pick the right model: futures for single tasks, bounded batches for finite groups, or Reactive Streams/dataflow runtimes for continuous and distributed streams.

After this lesson, you will be able to:

1. Explain why `CompletableFuture` is a single-completion abstraction.
2. Distinguish `CompletableFuture<Record>`, `CompletableFuture<List<Record>>`, and `Publisher<Record>`.
3. Describe fan-out/fan-in and the limits of `CompletableFuture.allOf`.
4. Recognize the risks of spawning one future per record without bounding concurrency.
5. Design finite batches/windows to limit active tasks.
6. Preserve input order when futures finish out of order.
7. Handle partial failures and per-record error outcomes.
8. Understand the limits of cancellation, timeouts, and retries across groups of futures.
9. Choose among `CompletableFuture`, `Flow`/Reactive Streams, and dataflow engines based on workload semantics.

## 2. A Future Holds One Value, Not a Stream of Events

A future can hold complex data structures, yet it has only a single completion point.

| Type | Meaning |
|---|---|
| `CompletableFuture<Order>` | One `Order` result |
| `CompletableFuture<List<Order>>` | One result consisting of the entire `List<Order>` |
| `CompletableFuture<Map<String, Long>>` | One aggregated `Map` result |
| `CompletableFuture<Void>` | One completion carrying no useful value |
| `Flow.Publisher<Order>` | Can emit multiple `Order` items via subscription/demand protocol |

### 2.1. A Large List Is Still One Big Result

```java
CompletableFuture<List<Event>> eventsFuture =
    CompletableFuture.supplyAsync(() -> readAllEvents());

List<Event> events = eventsFuture.join();
```

If there are 10 million events, the caller receives nothing until `readAllEvents` finishes building the `List`. The future does not slice the `List` into progressively emitted items. Memory must retain data as required by `readAllEvents` and the caller.

### 2.2. thenApply Transforms the Whole Result, Not Element by Element

```java
CompletableFuture<List<Event>> eventsFuture = loadEventsAsync();

CompletableFuture<Integer> countFuture =
    eventsFuture.thenApply(List::size);
```

This transforms one `List` into one `Integer`. It does not create a stage invoked repeatedly per `Event`. To process each event, the function must iterate the `List` or use a different API offering multi-element semantics.

### 2.3. A Future Can Represent an Entire Workflow

A multi-step workflow can still be represented by one final `CompletableFuture`—for example, loading an order, loading the customer, calculating the total, and saving the receipt. That fits because the workflow has one final result. If the workflow must continuously emit each processed order, a single-result model does not satisfy incremental delivery requirements.

## 3. Fan-Out and Fan-In: One Future per Task

A common pattern for multiple records creates one future per record and aggregates those futures afterward.

- **Fan-out:** splitting a group of inputs into independent tasks.
- **Fan-in:** awaiting or combining the results of those tasks.

For example, each order calls a scoring service:

```java
List<CompletableFuture<Score>> futures = orders.stream()
    .map(order -> CompletableFuture.supplyAsync(
        () -> scoringService.score(order)
    ))
    .toList();

CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    );

CompletableFuture<List<Score>> scoresFuture =
    all.thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
```

Once all futures complete normally, `thenApply` reads each future's result and builds a `List`. This is the fan-out/fan-in pattern for a finite group.

### 3.1. Fan-Out Does Not Automatically Bound Concurrency

The snippet above creates a future for every order immediately. With one million orders, the application spawns one million futures and enqueues massive amounts of work.

This can cause:
- Heap pressure from futures, lambdas, tasks, and captured data.
- Uncontrolled executor queue growth.
- Excessive concurrent requests to databases/APIs.
- Exhausted connection pools.
- Cascading timeouts and retry storms.
- Difficulty stopping or cancelling partial work.

Existing future count does not equal running task count. An executor might run only a handful of tasks while holding the rest in its queue. Therefore, bound both active concurrency and queued work.

### 3.2. Fan-In Awaits a Known Set

Fan-in with `allOf` fits when the number of futures is finite and known at group creation time. It is not a subscriber registration mechanism for continuously arriving events.

If the source is unbounded, you cannot collect a list of all futures and call `allOf`. Attempting to gather an unbounded stream into a `List` never completes.

## 4. What Does CompletableFuture.allOf Do and Not Do?

`CompletableFuture.allOf(...)` accepts multiple `CompletableFuture` instances and returns `CompletableFuture<Void>`. The aggregate future completes once all input futures complete; if any completes exceptionally, the aggregate future also completes exceptionally.

### 4.1. allOf Does Not Return a Result List

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(first, second, third);
```

The result of `allOf` is `Void`. It represents only group completion status. To retrieve values, keep the original futures and read their results once `all` completes.

### 4.2. allOf Does Not Limit Task Counts

`allOf` does not regulate how many tasks are submitted, cap in-flight requests, or create bounded queues. Creating too many futures before calling `allOf` is not cured by aggregating them afterward.

### 4.3. allOf Does Not Emit Partial Results

If one future finishes early, the caller still waits on the aggregate future until every future in the group finishes. To process each result as soon as it is ready, use a completion-order mechanism such as `CompletionService`, per-task callbacks, or a streaming API.

### 4.4. allOf Does Not Cancel Remaining Futures

If the aggregate future is cancelled, component futures are not automatically cancelled as a fan-out policy. `CompletableFuture` cancellation primarily completes that future exceptionally; it does not guarantee stopping underlying HTTP requests, database queries, or running tasks.

To cancel the group, the application must retain references to each task and invoke appropriate cancellation APIs per dependency. Even then, stopping actual I/O depends on the client and executor.

### 4.5. anyOf Does Not Mean First Successful Result

`CompletableFuture.anyOf(...)` returns a `CompletableFuture<Object>` completing when the first input future completes, whether that outcome is success or exception. It does not await the first successful future and does not automatically cancel remaining futures.

If business rules require the first successful response while ignoring errors from other replicas, write custom logic distinguishing success/failure, counting completed branches, and detecting when success is no longer possible. Never use `anyOf` assuming the first completion is always valid.

## 5. Fan-In by Input Order vs. Completion Order

When running multiple futures concurrently, they can finish in a different order from their inputs.

For example, inputs are A, B, C, while processing times finish as:
- B finishes first.
- C finishes second.
- A finishes last.

There are two distinct semantics:

- **Input order:** results remain A, B, C.
- **Completion order:** results are processed as B, C, A immediately as each finishes.

### 5.1. Preserving Input Order with a Future List

Creating a `List` of futures in input order and calling `join` along that same list after `allOf` preserves input order. Calling `join` after `allOf` does not block long because futures are already complete.

```java
CompletableFuture<List<Result>> orderedResults =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
```

In exchange, early-completing items must wait for the slowest item before the group returns.

### 5.2. Processing in Completion Order

If each result must be written or handled as soon as it completes, do not wait for the entire group. Use `ExecutorCompletionService` for groups of synchronous tasks or `Publisher`/`Subscriber` for continuous asynchronous streams.

Completion order lowers consumer wait time, yet output order may differ from input order. If downstream requires ordering, maintain sequence numbers and a bounded reorder buffer.

### 5.3. Reorder Buffers Also Need Bounds

If the first element runs very slowly while thousands of subsequent items finish, holding them waiting on the first element grows the buffer. Enforcing order always risks head-of-line blocking; consider timeouts, partitioned ordering, or unordered processing when business rules permit.

## 6. Bounding Memory and Pending Futures

Each future typically holds references to:
- Completion state and result/exception.
- Registered continuations.
- Lambdas and any data captured by those lambdas.
- Dependent futures or linked nodes in the completion graph.

A single future is not large, yet millions of concurrent futures exert heavy heap pressure. Beyond futures themselves sit task queues, request contexts, response bodies, and completed-but-unconsumed results.

### 6.1. Memory Is More Than Record Counts

A conceptual estimate:

\[
Memory_{inflight}
\approx
N_{tasks}\times
(Memory_{future}+Memory_{task}+Memory_{capturedData})
\]

Plus response buffers, connection states, queues, results, and object overhead. Captured data can easily outweigh the future itself.

### 6.2. Completed Results Not Yet Consumed

If producers create futures faster than consumers process results, completed futures still pin results in heap. This is backlog on the result side.

Measure:
- Running futures.
- Futures queued in executors.
- Completed-but-unconsumed futures.
- In-flight payload sizes.
- Queue age and latency from completion to consumption.

### 6.3. Bounding Task Execution Does Not Bound All Memory

Limiting worker threads bounds concurrent execution, yet submitting a million tasks into an executor with an unbounded queue still lets backlog grow. Bound queued tasks too, or maintain only a small active window of futures at any moment.

## 7. Backpressure: What CompletableFuture Does Not Provide Built-In

Backpressure lets consumers tell producers their current capacity to accept work. Producers slow down or emit more items only when demand/capacity exists.

`CompletableFuture` has no `request(n)` protocol for a stream of elements. It models completion of individual tasks. Creating one million futures does not automatically tell the producer to slow down because downstream is busy.

### 7.1. Executor Queues Do Not Automatically Become True Backpressure

An executor with a finite queue can reject tasks when full. That is an admission-control mechanism. The application must choose:
- Block the producer waiting for capacity.
- Execute the task on the caller's thread.
- Reject and return an error.
- Retry submission after a delay.
- Persist to a durable queue.
- Throttle the source.

Letting `RejectedExecutionException` propagate unchecked without a policy can drop work intended for submission.

### 7.2. Semaphores and In-Flight Bounds

A `Semaphore` can cap tasks occupying a resource. However, acquiring a semaphore inside a worker thread and blocking can pin executor threads waiting on permits. Enforce limits at appropriate admission boundaries or use executors with explicitly sized queues/capacities.

### 7.3. Bounded Windows

A straightforward technique creates at most `N` futures at once, awaits/consumes that group, and only then pulls the next group. This bounds both futures and queued tasks in the application.

`N` is a concurrency/window bound rather than fine-grained demand-driven pacing. When continuous throttling across multiple stages is needed, Reactive Streams fits better.

## 8. Finite Batches to Limit Fan-Out

When the source is finite or paginated, split inputs into small batches. Each batch spawns at most `N` futures; once the batch finishes, collect results before starting the next batch.

```java
List<Result> results = new ArrayList<>();

for (int start = 0; start < inputs.size(); start += batchSize) {
    int end = Math.min(start + batchSize, inputs.size());
    List<CompletableFuture<Result>> batch = inputs.subList(start, end)
        .stream()
        .map(input -> CompletableFuture.supplyAsync(
            () -> process(input),
            executor
        ))
        .toList();

    CompletableFuture.allOf(
        batch.toArray(CompletableFuture[]::new)
    ).join();

    batch.stream()
        .map(CompletableFuture::join)
        .forEach(results::add);
}
```

### 8.1. Benefits

- Caps futures created per turn.
- Caps tasks submitted simultaneously.
- Easy to measure latency and errors per batch.
- Clear points to record progress or commit outputs per batch.
- Preserves input order when collecting by the initial batch future list.

### 8.2. Trade-offs

- The next batch waits for the current batch to finish; one slow task stalls the whole batch.
- If `batchSize` is too small, scheduling overhead rises.
- If `batchSize` is too large, memory and in-flight requests rise.
- Accumulating all results into `results` still consumes O(N) total memory.
- If a batch fails, you must decide whether to retry the whole batch or handle individual failed records.

### 8.3. Avoid Retaining the Entire Output

When results write to a sink per batch, flush each batch, drop list references, and move on. This keeps memory proportional to batch size rather than total record count. Sinks need idempotency or transactions if batches can be retried.

## 9. Group-Level Errors vs. Per-Record Errors

When using `allOf`, distinguish:
- One task failing makes the aggregate future complete exceptionally.
- Other tasks may still be running or already completed.
- Callers must decide whether to keep successful results or discard the batch.

### 9.1. Fail the Whole Batch

If all records must succeed together, let the error propagate out of `allOf` and skip committing the batch. This is simple when sinks support transactions or batches can retry safely.

Remember that sibling tasks may already have performed side effects before one task failed. `CompletableFuture` does not roll back those side effects.

### 9.2. Partial Success

When records are independent, map each future into an `Outcome` so one record's failure does not discard another record's result.

```java
record Outcome<T>(T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<Outcome<Result>> safeFuture =
    CompletableFuture.supplyAsync(() -> process(input), executor)
        .handle((value, error) ->
            new Outcome<>(value, unwrap(error))
        );
```

Once each future wraps into `Outcome`, `allOf` awaits the outcome group normally. Callers classify successes and failures and decide whether to commit, retry, or dead-letter.

### 9.3. Classifying Exceptions

Never turn every error into a default value. Distinguish:
- Invalid data errors: typically reject/dead-letter.
- Transient errors like timeouts or throttling: eligible for bounded retries.
- Auth/permission errors: fix configuration or credentials.
- Programming/invariant errors: typically fail and investigate.
- Cancellation: reflects requested or timed-out termination.

Preserve root causes and record identities for diagnostics.

## 10. allOf Is Neither Fail-Fast Nor a Transaction

`allOf` is a completion convergence across a group of futures. It waits for every input future to finish before completing the aggregate; if one or more futures fail, the aggregate completes exceptionally. It is neither a transaction coordinator nor a fail-fast mechanism.

- It does not roll back already executed side effects.
- It does not automatically cancel remaining tasks when one fails.
- It does not guarantee tasks complete in input order.
- It does not commit multiple sinks atomically.
- It does not automatically retry failed records.
- It does not create durable checkpoints for the group.

If business logic demands all-or-nothing, use transactions where supported, idempotency keys, staging outputs before committing, or appropriate orchestration protocols.

If business logic permits partial success, track per-record state and implement retry/reconciliation mechanisms.

## 11. Cancellation and Timeouts in Future Groups

Timeouts can apply per future or to the aggregate future. Both choices carry different semantics.

### 11.1. Per-Record Timeouts

```java
CompletableFuture<Response> response =
    callServiceAsync(record)
        .orTimeout(2, TimeUnit.SECONDS);
```

One record timing out completes exceptionally. Other records can still succeed.

### 11.2. Group-Level Timeouts

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).orTimeout(10, TimeUnit.SECONDS);
```

Timing out `all` does not guarantee stopping component futures. They may keep running and creating side effects after callers deem the batch failed.

### 11.3. Designing Cancellation Properly

Manage task handles and dependency cancellation APIs. HTTP clients may support request cancellation; database drivers may offer query cancellation; executor tasks may react to interrupts. Not every API stops immediately when a future is cancelled.

When retrying after timeouts, enforce idempotency so old attempts and retries do not apply duplicate side effects.

## 12. Ordering, Partitioning, and Head-of-Line Blocking

A group of futures can process in input order or completion order. If per-key order is needed, partition by key and preserve ordering within each partition.

### 12.1. Global Ordering Is Expensive

If every record must emit strictly in input order, one slow record stalls all subsequent results in the reorder buffer. That is head-of-line blocking.

### 12.2. Partitioned Ordering

If business logic requires ordering only per account ID, partition inputs by account, running accounts concurrently while processing sequentially inside each account. This boosts concurrency while requiring key affinity and state management.

### 12.3. Do Not Infer Ordering from a Future List

A list of futures preserves reference order in the `List`; it does not mean tasks finish or execute side effects in that order. When sinks require commit ordering, coordinate commits explicitly.

## 13. Processing Multiple Records via Pagination

When sources are paginated APIs/databases, do not load everything and spawn one future per record. Fetch one page, process the page with bounded futures, write results, and only then fetch the next page.

```java
CompletableFuture<Void> processPages(
        String cursor,
        Executor continuationExecutor) {
    return fetchPageAsync(cursor)
        .thenComposeAsync(page ->
            processPageAsync(page.items())
                .thenComposeAsync(ignored -> {
                    if (page.nextCursor() == null) {
                        return CompletableFuture.completedFuture(null);
                    }
                    return processPages(
                        page.nextCursor(),
                        continuationExecutor
                    );
                }, continuationExecutor),
            continuationExecutor
        );
}
```

This illustrates sequential page coordination: the next page loads only after the current page finishes processing. `thenComposeAsync` dispatches continuations to the designated executor, avoiding deep synchronous recursive chains when futures are already complete. The executor must remain active throughout the run. Inside `processPageAsync`, use bounded batching/fan-out.

Keep in mind:
- Cursors must be stable with clear semantics when source data mutates.
- Maintain checkpoints or progress markers if jobs can restart.
- Never advance cursors before page outputs are durable per contract.
- If a page fails, retry the page using idempotency keys or versions.
- For continuous sources, pagination may not replace streaming subscriptions.

## 14. Java 17 Example: Bounded Fan-Out Preserving Per-Record Errors

The example below processes inputs in batches. Each batch creates at most `batchSize` futures. Each future maps into an `Outcome` via `handle`, so one failing record does not discard successful records in the same batch.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class BoundedFutureBatchDemo {
    record Outcome<T>(T value, Throwable error) {
        boolean succeeded() {
            return error == null;
        }
    }

    static Throwable unwrap(Throwable error) {
        if (error instanceof java.util.concurrent.CompletionException
                && error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }

    static <I, O> List<Outcome<O>> processInBatches(
            List<I> inputs,
            int batchSize,
            Function<I, O> operation,
            Executor executor) {

        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<Outcome<O>> allOutcomes = new ArrayList<>();

        for (int start = 0; start < inputs.size(); start += batchSize) {
            int end = Math.min(start + batchSize, inputs.size());
            List<CompletableFuture<Outcome<O>>> batch = new ArrayList<>();

            for (I input : inputs.subList(start, end)) {
                CompletableFuture<Outcome<O>> future =
                    CompletableFuture.supplyAsync(
                        () -> operation.apply(input),
                        executor
                    ).handle((value, error) ->
                        new Outcome<>(value, unwrap(error))
                    );

                batch.add(future);
            }

            CompletableFuture.allOf(
                batch.toArray(CompletableFuture[]::new)
            ).join();

            for (CompletableFuture<Outcome<O>> future : batch) {
                allOutcomes.add(future.join());
            }
        }

        return allOutcomes;
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            List<Integer> inputs = List.of(
                10, 20, 0, 40, 50, 0, 70, 80, 90
            );

            List<Outcome<Integer>> outcomes = processInBatches(
                inputs,
                3,
                value -> 100 / value,
                executor
            );

            for (int index = 0; index < outcomes.size(); index++) {
                Outcome<Integer> outcome = outcomes.get(index);

                if (outcome.succeeded()) {
                    System.out.printf(
                        "input[%d]=%d result=%d%n",
                        index, inputs.get(index), outcome.value()
                    );
                } else {
                    System.out.printf(
                        "input[%d]=%d failed=%s%n",
                        index, inputs.get(index),
                        outcome.error().getClass().getSimpleName()
                    );
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as **BoundedFutureBatchDemo.java**, compile with **javac BoundedFutureBatchDemo.java**, and run **java BoundedFutureBatchDemo** on JDK 17 or later.

### 14.1. Why Is This Example Bounded?

- `batchSize` caps the futures created per pass.
- `newFixedThreadPool(4)` caps concurrent worker threads at four.
- The next batch submits only after the current batch's results are collected.
- The batch future list preserves input order; outcomes are collected in that same order.
- `handle` turns errors into `Outcome` so other records still yield results.

### 14.2. Remaining Limitations

- The example retains `allOutcomes` for all inputs, so result memory grows with total record count. Production code can flush each batch to a sink and release results.
- `newFixedThreadPool` uses an unbounded internal queue; this demo submits at most one batch at a time so queued work is bounded by batch size. If multiple producers share this executor, bound total admission.
- `join` waits for the entire batch, so one slow record delays other results before the next batch starts.
- The example stores no checkpoints or durable progress.
- `shutdown` does not cancel already-running external requests; cancellation requires integration with corresponding clients.

## 15. Bounded Executors and Admission Control

On servers, multiple requests may submit tasks to a shared executor. A fixed thread pool alone is insufficient if its queue is unbounded.

Use `ThreadPoolExecutor` with a bounded queue:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

In this configuration:
- Up to four workers execute tasks concurrently.
- The queue holds at most 100 waiting tasks.
- When full, `CallerRunsPolicy` executes tasks on the submitting thread, slowing the producer and creating feedback pressure.

`CallerRunsPolicy` does not suit every context. If the submitter is an event-loop thread, running blocking tasks there causes stalls. Alternatives include controlled rejection, returning HTTP 429/503, retrying later, or enqueueing into a durable queue.

### 15.1. Bounded Queues Need Overflow Policies

| Policy | Behavior | Suitable when |
|---|---|---|
| Caller runs | Submitting thread runs the task | Submitter can absorb load and is not an event loop |
| Abort/reject | Throws `RejectedExecutionException` | Callers can fail or retry |
| Discard | Drops task | Task loss is explicitly acceptable |
| Discard oldest | Drops oldest queued task | Workloads with replacement/superseding data policies |
| Durable queue | Persists work for later execution | Zero data loss required and latency is acceptable |

Never use discard policies for transactions or mandatory events. Overflow policies are part of the data contract.

## 16. Retries and Idempotency Across Many Records

Retrying one future spawns additional tasks; retrying an entire batch can re-run already succeeded records. Clarify whether retry units are requests, records, partitions, or batches.

### 16.1. Per-Record Retries

Each record has a stable ID. When a single record hits a transient error, retry that record alone with exponential backoff, jitter, and capped attempts.

### 16.2. Idempotency

If the first attempt wrote a side effect while the response timed out, a retry can duplicate the write. Use idempotency keys, upserts, unique constraints, or appropriate transactions.

### 16.3. Retry Budgets and Overload

Retries increase load precisely when dependencies are struggling. Bound:
- Retry attempts.
- Total retry duration.
- Concurrent retry requests.
- Retry ratio relative to fresh requests.
- Circuit breakers or load shedding.

Never spawn unbounded retry futures for every error. Doing so turns short blips into retry storms.

## 17. When Should You Use Flow or Reactive Streams?

Since Java 9, Java includes `java.util.concurrent.Flow`, based on Publisher–Subscriber with `Subscription` and demand. Subscribers call `request(n)` to demand at most `n` upcoming items. Publishers must honor demand per contract.

Key differences:

| Capability | `CompletableFuture` | `Flow` / Reactive Streams |
|---|---|---|
| Single completion result | Yes | Not the primary model |
| Multiple items over time | Must build manually | Yes |
| `request(n)` demand | Not built in | Yes |
| Per-element backpressure | Not built in | Yes |
| Stream termination/error signals | Single future completion | `onComplete`/`onError` |
| Per-element transforms | Loop manually or spawn futures | Stream library operators |
| Windowing/buffering | Build manually | Typically provided by libraries |
| Distributed checkpointing | Not built in | Not provided by Reactive Streams alone |

`Flow` defines interfaces and protocols; the JDK does not ship a full operator suite like a reactive library. Use libraries implementing Reactive Streams/`Flow` for `map`, `filter`, `flatMap`, `buffer`, `retry`, and other operators.

### 17.1. Demand Regulates Producer and Consumer Pace

If a subscriber requests only 20 items, the publisher must not emit unbounded items exceeding demand. Once the consumer finishes, it requests more.

This limits in-flight items across pipelines, provided every operator and adapter respects the protocol.

### 17.2. Backpressure Does Not Solve Everything

Backpressure cannot slow down a source that cannot pause, nor does it persist data durably. If a source is an unthrottlable callback, use bounded buffers, drop policies, durable queues, or load shedding.

## 18. When Do You Need a Distributed Dataflow Engine?

When workloads require continuous multi-worker/host execution, stateful windows, event-time, watermarks, checkpoints, replay, and recovery, `CompletableFuture` is not a complete orchestration runtime.

Dataflow engines typically provide:
- Operator graphs and execution plans.
- Partitioning, shuffling, and scheduling.
- State backends, keyed state, and timers.
- Inter-stage backpressure.
- Checkpoint barriers and recovery.
- Source offsets, replay, and sink coordination.
- Metrics and worker operations.

`CompletableFuture` can be used inside a service or operator to compose a few async steps. Never spawn one future per event and attempt to build an entire distributed runtime manually once workloads demand those semantics.

## 19. Choosing Abstractions by Workload

| Scenario | Appropriate Choice | Reason |
|---|---|---|
| One request loading one profile | `CompletableFuture<T>` | Single result |
| A workflow with several async steps | `thenCompose`/`thenCombine` | Finite dependency graph |
| A batch of 20 files loaded in parallel | Fan-out + `allOf` | Finite, small set |
| Several thousand records in batches | Bounded batches | Limits in-flight work |
| API ingesting continuous events | `Flow`/Reactive Streams | Demand and backpressure |
| Pipelines with windows/event-time | Stream processing engine | State and time semantics |
| Jobs distributed across hosts | Dataflow engine | Partitioning, shuffling, and recovery |
| Batches needing partial success | `Outcome` per record + retry policy | Preserves good results and classifies errors |
| All records must commit together | Transactions/staging protocols | `allOf` is not a transaction |

### 19.1. Decision Questions

- Is the source finite?
- Does the caller need one aggregated result or each record as ready?
- Is the maximum task count known upfront?
- Are concurrency and queues bounded?
- Can the producer pause or honor demand?
- Is global ordering or per-key ordering required?
- Does one record failing fail the entire group?
- Are durable replay, checkpointing, or exactly-once semantics needed?

## 20. Process for Designing Multi-Record Pipelines with CompletableFuture

### Step 1 — Define Output Semantics

Pick a single aggregated result, per-record results, or a continuous output stream. If incremental emission is needed, do not design an API returning one giant `List`.

### Step 2 — Size Inputs and Payloads

Estimate record counts, bytes per record, response sizes, and objects captured by lambdas.

### Step 3 — Choose Concurrency Units

Set limits based on workers, requests, connection pools, rate limits, and downstream resources. Do not set thread counts while ignoring queues.

### Step 4 — Choose Fan-In

Use `allOf` for finite groups when waiting for all is acceptable. Use completion order when consuming results early. Use `Outcome` when partial success is the contract.

### Step 5 — Bound In-Flight Work

Batch or use bounded windows. Never spawn futures for an entire large source without capacity.

### Step 6 — Define Ordering

Preserve input order if required by business logic; otherwise use completion order or partitioned ordering.

### Step 7 — Design Failure Policies

Specify timeouts, retries, dead-lettering, cancellation, and idempotency per record or batch.

### Step 8 — Choose Commit Boundaries

Persist results per batch or per record. Advance source cursors/checkpoints only after corresponding outputs are durable per contract.

### Step 9 — Observe Backlogs

Track active tasks, executor queues, completed-but-unconsumed results, queue age, rejections, retries, and downstream latency.

### Step 10 — Switch Abstractions When Semantics Outgrow Limits

When demand pacing, continuous event streams, windowing, checkpoints, or distributed recovery are required, switch to `Flow`/Reactive Streams or an appropriate dataflow runtime.

## 21. Common Design Mistakes

**Creating one future for every record simultaneously.** Heap, executor queues, and downstream services can overload.

**Assuming allOf returns a list of results.** `allOf` returns `CompletableFuture<Void>`; retain and read component futures manually.

**Assuming allOf processes each result as soon as it finishes.** Callers normally wait for the whole group; completion-order processing requires a different mechanism.

**Using fixed thread pools while forgetting queues.** `Executors.newFixedThreadPool` uses an unbounded queue; bounded workers do not mean bounded backlogs.

**Treating aggregate future timeouts as group-wide cancellation.** Child tasks may continue running.

**Treating allOf as a transaction.** Already written side effects are not rolled back automatically.

**Retrying an entire batch after one record fails.** May re-run side effects for already succeeded records.

**Holding all results in a List.** Even with bounded concurrency, overall outputs can still exhaust heap.

**Enforcing unnecessary global ordering.** One slow record blocks all trailing results.

**Placing semaphores in the wrong spot.** Workers may get tied up merely waiting for permits.

**Lacking overflow policies.** Full queues cause task rejections or losses without handling flows.

**Using CompletableFuture as an event bus.** Futures lack subscriptions, demand, and repeated `onNext` signals.

**Building checkpoints out of in-memory future Lists.** In-memory future lists are not durable recovery points.

**Failing to verify side effects after cancellation/timeout.** Old tasks can finish after callers already retried.

## 22. Checklist Before Choosing CompletableFuture for Many Records

1. **Completion model:** do you need one result or multiple progressively emitted records?
2. **Input size:** are record counts and total payloads bounded?
3. **Materialization:** are you loading an entire `List` into memory?
4. **Fan-out:** what is the maximum number of futures created simultaneously?
5. **Executors:** are both worker counts and queue capacities bounded?
6. **Admission:** when queues fill, do you block, reject, caller-run, or durably enqueue?
7. **Fan-in:** does `allOf` fit waiting for the entire group?
8. **Consumption:** must results be handled in completion order?
9. **Ordering:** is global order, per-key order, or no order required?
10. **Partial failure:** does one failing record fail the whole batch?
11. **Retries:** retry per record or per batch; are budgets and backoff set?
12. **Idempotency:** are side effects safe to re-run?
13. **Cancellation:** do tasks, HTTP requests, or DB queries genuinely stop?
14. **Timeouts:** are timeouts applied per record or across the whole workflow?
15. **Memory:** how much memory do futures, task queues, payloads, and pending results consume?
16. **Backpressure:** can the producer receive demand or pause?
17. **Recovery:** where are source cursors, output commits, and checkpoints stored?
18. **Scale:** are partitioning, windowing, watermarks, or multi-host execution required?
19. **Observability:** are active/queued/completed/rejected/retried counts and queue age tracked?
20. **Abstraction:** does `CompletableFuture`, `Flow`/Reactive Streams, or a dataflow engine fit the semantics?

`CompletableFuture` models a single completion, whether the final value is one record or a structure containing many records. It fits chaining asynchronous tasks with finite results. When fanning out across many records, `allOf` merely converges completion state; it does not limit concurrency, emit partial results, supply backpressure, or provide transactions/recovery. For finite sets, batching or bounded windows keep futures and resources under control. For continuous streams requiring demand pacing, ordering, state, and recovery, pick Reactive Streams or a dataflow runtime providing those semantics.
