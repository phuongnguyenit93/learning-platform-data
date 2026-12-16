# Blocking Dependent Tasks Inside an Exhausted Thread Pool

A dataflow pipeline can stop making progress even while queues still hold work and CPU sits nearly idle. One hard-to-spot cause is **thread-pool starvation**: every worker in an executor is held by parent tasks waiting for child task results, while those child tasks sit queued in the very same executor. No free worker remains to execute the work that would unblock the waiting tasks.

This situation often arises when code submits a `Future`/`CompletableFuture` to the same pool and immediately calls `get()` or `join()` inside a worker. With a finite pool, enough simultaneously waiting parent tasks can self-lock the pool. This is a starvation deadlock caused by dependencies and scheduler capacity; it needs no opposing `synchronized` locks like a classic lock deadlock.

This lesson belongs to the **Common Pitfalls** chapter of the `DATAFLOW_PROGRAMMING` module. We will reproduce the failure, read wait-for graphs, distinguish starvation from overload and lock deadlocks, and fix it using asynchronous composition, executor isolation, bounded admission, and safe operational rules.

## Learning Objectives

After this lesson, you can:

1. Explain why parent tasks waiting on child tasks in the same executor can exhaust workers.
2. Distinguish thread-pool starvation, lock deadlocks, queue saturation, and downstream bottlenecks.
3. Diagnose the failure from thread dumps, executor metrics, and queue state.
4. Reproduce starvation deadlock deterministically in Java with observable results.
5. Replace blocking dependencies with appropriate `thenCompose`, `thenApply`, or `allOf` calls.
6. Separate executors by workload type and bound concurrency to actual capacity.
7. Apply timeouts, cancellation, and backpressure without treating them as root-cause fixes.
8. Test and review code to prevent recurrence.

## 1. Anatomy of the Failure

Consider a graph with parent tasks `P`, child tasks `C`, and an executor with two workers:

```mermaid
flowchart TD
    A["Parent P1 running on worker 1"] -->|"submit C1"| Q["Executor queue"]
    B["Parent P2 running on worker 2"] -->|"submit C2"| Q
    A -->|"waits for C1"| C1["Future C1"]
    B -->|"waits for C2"| C2["Future C2"]
    Q --> D["C1 and C2 queued"]
    D -. "need a free worker" .-> W["No worker available"]
    W -. "cannot complete" .-> A
    W -. "cannot complete" .-> B
```

Both workers are running `P1` and `P2`. Each parent submits a child to the same executor and blocks waiting on the child. The children sit in the queue, yet neither worker is free to run them. Parents finish only when children finish; children run only when a worker becomes free. Dependencies cannot advance.

### Conditions that create starvation deadlock

A hazardous pattern involves:

- An executor with finite worker count `P`.
- At least `P` parent tasks occupying all workers.
- Each parent submitting child tasks into the same executor or a mutually dependent cycle of executors.
- Parents blocking via `Future.get()`, `CompletableFuture.join()`, semaphores/locks, or awaiting callbacks needing those workers.
- Child tasks not yet running and lacking independent workers to execute.

If only one parent waits on a child in a pool with spare workers, the bug stays hidden. It surfaces as concurrency rises, batches launch many concurrent parents, or requests fan out widely.

## 2. Why Are `get()` and `join()` Dangerous Inside Workers?

`Future.get()` and `CompletableFuture.join()` are synchronous waits. The calling thread cannot process other tasks while waiting for the result. If that thread belongs to the only worker pool able to run the dependency, waiting consumes the very capacity needed to finish the dependency.

```java
Future<Result> child = executor.submit(this::loadResult);
Result result = child.get(); // current worker is held until child completes
return transform(result);
```

This snippet is not wrong in every context. It is dangerous when `executor` is a finite pool currently occupied by this worker, and `child` also needs a worker from that pool. The exact same `get()` call can be safe on an external coordinator thread yet cause starvation inside the executor itself.

### `join()` is not non-blocking

`CompletableFuture.join()` throws unchecked `CompletionException` instead of `ExecutionException`, yet still blocks synchronously until the future completes. Swapping `get()` for `join()` does not remove blocking dependencies.

### Just being async does not make it safe

`supplyAsync(..., executor)` merely schedules the supplier on the executor. If that supplier calls `join()` on another future needing the same pool, it still occupies a worker and causes starvation. Trace the full dependency chain, not just `Async` method names.

## 3. Deterministic Java Example Reproducing the Failure

The following example creates a two-worker pool and two parent tasks. Both parents occupy workers before submitting children; they then submit children to the same pool and wait for results. Both children sit queued and never run.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class PoolStarvationDemo {
    static Callable<Integer> parent(
            int value,
            ExecutorService pool,
            CountDownLatch parentsReady,
            CountDownLatch releaseParents) {
        return () -> {
            parentsReady.countDown();
            releaseParents.await();

            Future<Integer> child = pool.submit(() -> value * 2);
            return child.get();
        };
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch parentsReady = new CountDownLatch(2);
        CountDownLatch releaseParents = new CountDownLatch(1);

        try {
            Future<Integer> first = pool.submit(
                    parent(10, pool, parentsReady, releaseParents));
            Future<Integer> second = pool.submit(
                    parent(20, pool, parentsReady, releaseParents));

            if (!parentsReady.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Parents did not start");
            }
            releaseParents.countDown();

            try {
                System.out.println(first.get(1, TimeUnit.SECONDS));
            } catch (TimeoutException expected) {
                System.out.println("Starvation observed: child tasks cannot start");
            }
            System.out.println("Second parent done: " + second.isDone());
        } finally {
            releaseParents.countDown();
            pool.shutdownNow();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

`parentsReady` guarantees both workers entered their parent tasks before `main` releases the latch. Each parent then submits a child and calls `get()`. `first.get(timeout)` prevents the demo from hanging forever; `finally` calls `shutdownNow()` to interrupt blocked parents and terminate the test process.

The example assumes child tasks are not run inline and no fallback executor exists. Never run this demo against a shared application pool because it intentionally exhausts all workers.

## 4. Distinguishing Starvation Deadlock from Similar Failures

| Symptom | Workers | Queue | Progress | Distinguishing clue |
| --- | --- | --- | --- | --- |
| Thread-pool starvation | All workers may be WAITING/BLOCKED | Child tasks waiting | Stops when workers wait on same-pool dependencies | Stack traces at `get/join/park`; queued tasks need that same pool. |
| Lock deadlock | Threads hold locks and wait on other locks | Empty or holding work | Threads in cycle make no progress | Thread dump reveals lock owners/waiters and circular lock dependencies. |
| Queue saturation | Workers usually running or busy | Full | Slow progress may continue | Rejections/queue depth grow; not all workers waiting on children. |
| CPU saturation | Workers RUNNABLE, high CPU | May grow | Progress continues slowly | CPU quotas/throttling or hot loops in profiler. |
| Downstream bottleneck | Workers waiting on network/DB or running slowly | May grow | Depends on downstream | Rising remote latency, pool pending, timeouts, or rate limits. |
| Livelock/retry storm | Workers stay active | Changes continuously | Attempts rise while commits stay low | Rising retries/conflicts, possibly high CPU. |

Starvation deadlock can accompany queue saturation: a full queue causes child submissions to be rejected, or the queue grows with zero idle workers. Inspect what workers are doing and which dependencies must run to unblock them.

## 5. Wait-for Graphs: Look at Dependencies Instead of Threads Alone

To diagnose, map **which task holds which worker/resource, which task it waits on, and which executor/resource the awaited task needs to run**.

Example:

```text
Parent-1 holds worker-1
  └── waits for Future-1
        └── Child-1 sits in queue of executor-X

Parent-2 holds worker-2
  └── waits for Future-2
        └── Child-2 sits in queue of executor-X

Executor-X: workerCount=2, activeCount=2, queueSize=2
```

The wait-for graph forms a resource cycle: parents hold workers → wait on children → children need workers → all workers are held by parents. No Java monitor lock is required; executor slots themselves are the held resources.

### Questions when reading code

- Which executor is this task running on?
- Which executor does it submit continuations/children to?
- Does it call `get()`, `join()`, `await()`, `Semaphore.acquire()`, or blocking I/O?
- Does the awaited task need the same pool, event loop, or lock held by the parent?
- Can the dependency be expressed with callbacks/composition instead of blocking?
- When the queue is full, does submitting block, reject, or run inline?

### Dependencies can be indirect

A parent does not have to submit a child directly. For example, a parent calls service A; service A dispatches its completion callback onto an event loop; the event loop is blocked by the parent. Or operator A waits for output from B while B needs credit/slots that A has not released. Trace the full completion path of futures/messages instead of scanning only for a direct `get()`.

## 6. Use Asynchronous Composition Instead of Synchronous Waiting

The most common fix lets the parent task finish its current stage and expresses the next step as a continuation. Workers are freed rather than waiting; when dependencies complete, the scheduler runs the next stage.

### Wrong: submit and immediately join

```java
CompletableFuture<Result> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Data> child = CompletableFuture.supplyAsync(
            this::loadData, executor);
    Data data = child.join();
    return transform(data);
}, executor);
```

If all workers run this parent pattern concurrently, they can all block in `join()` while children sit in the queue.

### Right: chain with thenCompose

```java
CompletableFuture<Result> parent = CompletableFuture
        .supplyAsync(this::prepareRequest, executor)
        .thenCompose(request ->
                CompletableFuture.supplyAsync(
                        () -> loadData(request), executor))
        .thenApply(this::transform);
```

`thenCompose` flattens `CompletableFuture<CompletableFuture<Data>>` into one sequential future. Once `prepareRequest` finishes, the callback creates the next step's future and returns immediately without blocking a worker waiting for `loadData`. Once the child completes, `thenApply` transforms the result.

`thenApply` suits lightweight synchronous transformations on an already-available result; `thenCompose` suits steps returning another future. Use `*Async` variants with explicit executors when switching workloads to another pool.

### Run multiple dependencies and combine with allOf

For independent branches, never wait on each branch with `join()` inside a worker. Launch all futures and combine at the orchestration layer:

```java
CompletableFuture<A> a = CompletableFuture.supplyAsync(this::loadA, ioExecutor);
CompletableFuture<B> b = CompletableFuture.supplyAsync(this::loadB, ioExecutor);
CompletableFuture<C> c = CompletableFuture.supplyAsync(this::loadC, ioExecutor);

CompletableFuture<Result> combined = CompletableFuture
        .allOf(a, b, c)
        .thenApply(ignored -> combine(a.join(), b.join(), c.join()));
```

The `join()` calls inside `thenApply` execute only after `allOf` has completed every future; they do not wait on active branches. Note that `allOf` completes exceptionally if any future fails; production code must define partial-result and cancellation handling.

### Keep continuations short

A continuation without the `Async` suffix may run on whichever thread completed the preceding stage. If the callback performs heavy CPU work or blocking I/O, it can tie up upstream workers. Use `thenApplyAsync(..., cpuExecutor)` or `thenCompose(..., ioExecutor)` to set clear workload boundaries.

## 7. Never Block Event Loops or Coordinator Schedulers

Some runtimes dedicate a small pool of threads to ingest events, dispatch callbacks, and drive graph progress. If an event-loop callback calls `Future.get()` or waits on a semaphore, the event loop may be unable to dispatch the very completion needed to unblock that callback.

Rules:

- Never run blocking I/O on dedicated event loops/reactive schedulers.
- Never synchronously await futures inside message-handling callbacks.
- Never hold locks across user callbacks or remote service requests.
- Offload blocking APIs onto dedicated bounded blocking executors.
- Keep event-loop callbacks brief: validate metadata, apply small state updates, and schedule continuations.

```mermaid
flowchart LR
    E["Event loop"] --> P["Dispatch parent"]
    P --> W["Blocking wait"]
    W --> C["Completion callback queued on event loop"]
    C -. "cannot run while loop is blocked" .-> E
```

This wait cycle can occur even if the child runs on a separate thread pool; it only takes the completion callback needing the blocked event loop.

## 8. Isolate Executors by Workload Type

A single pool shared by CPU transforms, blocking DB calls, cleanup, and callbacks can be monopolized by one workload. Separating executors isolates capacity, provided total concurrency is bounded and cross-pool cyclic dependencies are avoided.

### CPU and blocking I/O pattern

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuCount = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(cpuCount);
ExecutorService ioExecutor = new ThreadPoolExecutor(
        32, 32, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

CompletableFuture<Result> result = CompletableFuture
        .supplyAsync(() -> compute(input), cpuExecutor)
        .thenCompose(value -> CompletableFuture.supplyAsync(
                () -> blockingLookup(value), ioExecutor));
```

This example shows the boundary: CPU transforms run on `cpuExecutor`; blocking lookups run on `ioExecutor`. The number 32 is not a universal recommendation; size it to connection pools, remote quotas, timeouts, and memory budgets.

### Separate executors do not automatically eliminate deadlocks

If `ioExecutor` also runs parent tasks that block waiting for children submitted to the same `ioExecutor`, starvation still occurs. Isolation partitions capacity; dependencies must still be composed cleanly without wait cycles.

### Choosing pools by workload

| Workload | Executor/mechanism | What to bound |
| --- | --- | --- |
| CPU-bound | Fixed/ForkJoin pool | Near CPU quota; avoid oversubscription. |
| Blocking I/O | Dedicated bounded pool or virtual threads | Concurrent requests, connection pools, rate limits, and downstream capacity. |
| Event loop | Dedicated scheduler | Zero blocking; short callbacks. |
| Cleanup/retention | Separate pool or low quota | Batch size, I/O rate, and impact on primary pipeline. |
| Audit/log export | Dedicated bounded writer | Buffers, retries, durable writes, and sink-error policy. |

## 9. Bounded Queues and Admission Control

Isolating executors without bounding admission merely converts starvation into larger backlogs. If producers submit faster than consumers finish, queues and pending futures grow, increasing memory and latency over time.

### Use bounded executors

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        16,
        16,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

A bounded queue surfaces overload via `RejectedExecutionException` instead of unbounded accumulation. Callers must handle rejections by lowering demand, retrying with backoff, returning controlled errors, or routing to durable buffers per contract.

`CallerRunsPolicy` slows producers by running tasks on the submitting thread, yet is unsafe if submissions come from event loops, latency-critical request threads, or tasks that may block. It also drops new tasks after executor shutdown. Pick rejection policies based on the submitting thread and pipeline semantics.

### Admission control before creating futures

Do not spawn millions of futures only to have them block on a semaphore inside workers; semaphore-waiting tasks still occupy workers and queues. Limit admitted operations before scheduling, or use an async permit/credit protocol so producers emit only when capacity exists.

```mermaid
flowchart TD
    A["Producer receives event"] --> B{"Capacity available?"}
    B -->|"Yes"| C["Admit and schedule task"]
    C --> D["Task completes"]
    D --> E["Release capacity / request more"]
    E --> A
    B -->|"No"| F["Pause demand / bounded wait / reject"]
    F --> B
```

### Do not acquire semaphores on workers needed by dependencies

Another starvation pattern: all workers block on `semaphore.acquire()`, while the tasks that release permits sit queued in that same pool. Semaphores limit resource usage, yet permit acquisition must never occupy all workers required to release those permits.

## 10. Capacity Planning and Downstream Limits

Worker counts should not be chosen solely from core counts or desired concurrent requests. Identify the bottleneck and resource budget of each dependency.

### CPU-bound

For pure CPU computation, start near useful CPU core/quota count. Adding workers once CPU is saturated increases context switching, contention, and cache misses.

### I/O-bound

I/O-bound tasks spend much time waiting, yet downstream capacity remains finite. If a database pool has 20 connections, spawning 500 workers querying the database does not give the database 500-way concurrency. Use bulkheads/concurrency limits aligned with connection pools, quotas, and latencies.

### Fan-out and fan-in

One parent fanning out to many children creates large task bursts. Bound in-flight children per parent and system-wide; on fan-in, collect results asynchronously and define partial failure/timeout rules.

### Backpressure must reach sources

When queues fill up, producers must slow down or pause. Adding intermediate queues merely shifts overload to another buffer. Track queue age, in-flight counts, and source lag to verify backpressure actually propagates upstream.

## 11. ForkJoinPool and Work Stealing

`ForkJoinPool` fits CPU-bound tasks decomposable into subtasks. Work stealing lets idle workers pull tasks from busy workers' deques. Yet work stealing cannot run children if all workers are blocked in dependencies unknown to the pool.

### Avoid blocking joins inside fixed pools

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public final class ForkJoinSum {
    static long sum(long[] values, int threshold) {
        if (threshold <= 0) {
            throw new IllegalArgumentException("threshold must be positive");
        }
        ForkJoinPool pool = new ForkJoinPool();
        try {
            return pool.invoke(new SumTask(values, 0, values.length, threshold));
        } finally {
            pool.shutdown();
        }
    }

    static final class SumTask extends RecursiveTask<Long> {
        private final long[] values;
        private final int start;
        private final int end;
        private final int threshold;

        SumTask(long[] values, int start, int end, int threshold) {
            this.values = values;
            this.start = start;
            this.end = end;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            if (end - start <= threshold) {
                long sum = 0;
                for (int i = start; i < end; i++) sum += values[i];
                return sum;
            }
            int middle = start + (end - start) / 2;
            SumTask left = new SumTask(values, start, middle, threshold);
            SumTask right = new SumTask(values, middle, end, threshold);
            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }
}
```

This fork/join task suits recursive CPU decomposition and joining subtasks. `ForkJoinTask.join()` is designed to coordinate with the pool's work stealing; it differs from calling `Future.get()` on child tasks submitted to an arbitrary fixed thread pool. Do not treat it as license to block arbitrarily on remote I/O or external futures.

### ManagedBlocker

When a ForkJoin worker must execute a blocking operation, `ForkJoinPool.ManagedBlocker` notifies the pool of impending blocking so it can compensate parallelism under certain conditions. This neither guarantees unlimited workers nor cures dependency cycles, lock deadlocks, or downstream saturation. Prefer moving blocking I/O to a separate executor where architecture permits.

## 12. CompletableFuture: Common Pitfalls

### Forgetting to pass an executor

`*Async` methods without an executor use the default async facility, typically `ForkJoinPool.commonPool()`. A blocking workload can monopolize workers shared across the entire JVM.

```java
CompletableFuture.supplyAsync(this::blockingDatabaseCall);
```

Whenever work involves blocking or dedicated capacity limits, pass an explicit executor:

```java
CompletableFuture.supplyAsync(this::blockingDatabaseCall, ioExecutor);
```

### Confusing thenApply with thenApplyAsync

`thenApply` may run continuations on whichever thread completed the previous stage, or on the registering thread if already complete. `thenApplyAsync` schedules continuations asynchronously, using the default pool if no executor is passed. Choose based on cost and work type rather than mechanically adding `Async` to every stage.

### Nested futures and join

When a callback returns a future, `thenCompose` is usually better than `thenApply(...future...).join()`. Never create nested futures and block to flatten them.

### Do not treat the common pool as an unlimited resource

The common pool is JVM-wide. Other libraries or parallel streams compete for the same workers. Never place long blocking tasks in the common pool without controlling impact on other workloads.

## 13. Virtual Threads Do Not Cure Dependency Cycles

Java virtual threads scale many blocking tasks by decoupling tasks from platform threads. They suit I/O-bound code still using blocking APIs, yet do not make every waiting pattern safe.

- If parent virtual threads wait on children prevented from running by scheduler/queue/admission policies, dependencies still stall.
- If thousands of requests wait on an exhausted downstream service, virtual threads allow huge numbers of waiting requests to pile up.
- Database connections, semaphores, rate limits, and memory remain finite.
- Lock cycles remain lock cycles; virtual threads do not break them.
- Concurrent operations and timeouts still require limits aligned with downstream budgets.

Virtual threads reduce thread overhead; they do not expand database/broker/API capacity and do not replace backpressure.

## 14. Timeouts and Cancellation: System Guards, Not Root Fixes

Timeouts help release requests waiting too long and protect SLAs, yet if child tasks never get a chance to run, timeouts merely make parents give up after waiting. Immediate retries then create retry storms and worsen pool saturation.

### `get(timeout)`

`Future.get(timeout)` stops waiting on timeout and throws `TimeoutException`; it does not cancel the task automatically. To cancel, call `cancel(...)`, and tasks must handle interruption/cancellation.

### `orTimeout`

`CompletableFuture.orTimeout(...)` completes the future exceptionally on expiration. It does not guarantee underlying operations are interrupted or stopped; cancellation must connect to the specific client/connector.

### Cancellation propagation

- When a parent cancels, decide which children should cancel and which are shared.
- Never cancel a future shared by multiple parents because one consumer timed out.
- Use per-dependency timeouts alongside an overall request deadline.
- Use retry budgets, exponential backoff, and jitter; avoid immediate synchronous retries on timeout.
- Ensure `finally`/close blocks release permits, connections, and temporary resources.

## 15. Diagnosing from Metrics and Thread Dumps

### Executor metrics

Monitor per pool:

| Metric | Notable symptom |
| --- | --- |
| `pool_size` / `active_count` | Active count pinned at max workers for extended periods. |
| `queue_size` / `queue_remaining` | Queue holds child tasks that are never picked up. |
| `completed_task_count` | Crawls or freezes while queue remains non-empty. |
| `rejected_task_count` | Child submissions rejected due to full bounded queues or shutdown. |
| `task_wait_seconds` | Long wait before task execution starts. |
| `task_run_seconds` | Long task runtime; separate compute from blocking. |
| `in_flight` | Accepted-but-incomplete tasks climbing continuously. |

Do not diagnose starvation solely from `active_count == max`. The pool might legitimately be busy computing CPU work. Combine queue depth, completion rates, thread states, and stack traces.

### Thread dumps

Capture two or three thread dumps a few seconds apart. Look for repeated stacks at:

- `FutureTask.get()` or `CompletableFuture.join()`.
- `CountDownLatch.await()`, `Semaphore.acquire()`, or `LockSupport.park()`.
- Blocking HTTP/JDBC/socket calls inside shared executors.
- Callbacks waiting on event loops or other executors.
- Threads holding locks while waiting on tasks needing those locks.

If all workers in one pool show stacks waiting on futures, identify which futures are incomplete and which tasks are responsible for completing them. Check which pool those tasks sit queued in.

### Helpful logging

Structured logs should include `executorName`, `taskType`, `parentTaskId`, `dependencyId`, `queueWaitMs`, `runTimeMs`, `outcome`, and `requestId`. Never put task/request IDs into high-cardinality metric labels; keep IDs in logs/traces.

### Quick distinguishing signs

- **Starvation:** all workers waiting on dependencies; queue holds children; completed count frozen.
- **Saturation with progress:** workers busy, completed count still climbs; queue may grow.
- **Lock deadlock:** thread dumps expose monitor owner/waiter cycles.
- **Slow downstream:** stacks stuck in I/O; remote latency/pool pending rises and timeouts appear.
- **Livelock:** workers spin/retry continuously with low successful completions.

## 16. Java Example: Async Pipeline Without Blocking Workers to Wait

The following example expresses a validate → blocking lookup → CPU render chain. Each work type runs on an appropriate executor; the parent returns a `CompletableFuture` without calling `get()`/`join()` inside workers.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncDataflow {
    record Request(String id) {}
    record ValidatedRequest(String id) {}
    record Data(String id, String payload) {}
    record View(String id, String summary) {}

    static ValidatedRequest validate(Request request) {
        if (request.id() == null || request.id().isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        return new ValidatedRequest(request.id());
    }

    static Data load(ValidatedRequest request) {
        // Represents a blocking database/API call.
        return new Data(request.id(), "payload-for-" + request.id());
    }

    static View render(Data data) {
        return new View(data.id(), data.payload().toUpperCase());
    }

    static CompletableFuture<View> process(
            Request request, Executor cpuExecutor, Executor ioExecutor) {
        return CompletableFuture
                .supplyAsync(() -> validate(request), cpuExecutor)
                .thenCompose(valid -> CompletableFuture.supplyAsync(
                        () -> load(valid), ioExecutor))
                .thenApplyAsync(AsyncDataflow::render, cpuExecutor);
    }
}
```

The caller receives the future and continues orchestration. If the caller itself is a worker in one of these pools, it should not call `join()` immediately; return the future upward or attach continuations. For production, add timeouts, cancellation, metrics, and boundary error mapping.

Because the I/O queue is bounded, `supplyAsync` may throw `RejectedExecutionException` at schedule time when full, and the future chain must handle it as an admission failure. Shut down both executors with application lifecycle; never allocate new pools per event/request.

## 17. `newFixedThreadPool` and Unbounded Queues

`Executors.newFixedThreadPool(n)` uses fixed workers and an unbounded queue. That does not prevent starvation: when all workers block waiting on children, children still sit trapped in the queue. Unbounded queues also let backlogs grow until heap runs out if producers keep submitting.

Bounded queues expose overload via rejections, yet do not fix dependency cycles on their own. If child submissions are rejected, parents must handle errors and release resources; retrying immediately inside the same worker can repeat pool exhaustion.

### Do not turn rejections into recursive retries

When `RejectedExecutionException` occurs, never catch it and immediately resubmit in a loop onto the same executor. That keeps workers busy and prevents queues from recovering. Instead, propagate failure, reduce demand, retry with backoff from a separate scheduler, or route to a durable queue with capacity.

## 18. Testing and Prevention

### Deterministic timeout reproduction tests

- Use small pools (1–2 workers) to expose blocking dependencies.
- Use `CountDownLatch`/barriers to control execution order instead of relying on `sleep`.
- Set timeouts so tests never hang forever; always call `shutdownNow()` and `awaitTermination()` in `finally`.
- Assert that parents fail to complete under the broken configuration and complete under the fixed configuration.
- Inspect child queues, active workers, and completion counts in integration tests.

### Stress and load tests

- Run concurrency at or above worker count to trigger all-workers-are-parents scenarios.
- Increase fan-out and child latency; measure queue wait, task completion, and tail latency.
- Slow downstream intentionally to verify backpressure and timeouts.
- Test bounded-queue rejections, retry budgets, and cancellation propagation.
- Test submissions while executors are shutting down so new submissions fail cleanly.

### Static review

Scan tasks/callbacks running on executors for:

- `Future.get()` / `CompletableFuture.join()`.
- `CountDownLatch.await()` / `Semaphore.acquire()`.
- `BlockingQueue.take()` / `put()`.
- `Thread.sleep()` in request paths.
- Synchronous HTTP/JDBC/file I/O on CPU pools or event loops.
- Callbacks dispatching back onto the same executor and awaiting that callback.

Not every occurrence is wrong. Reviewers must trace the executor and awaited dependency to confirm independent workers exist to run that work.

### Rules for coding guidelines

1. Never submit children to the same bounded executor and block waiting on them inside workers.
2. Use `thenCompose`/`allOf` to express asynchronous dependencies.
3. Specify executors for CPU and blocking I/O; never assume the common pool fits everything.
4. Bound admission, queues, and downstream concurrency.
5. Never block event loops or graph-coordinator threads.
6. Enforce timeouts, cancellation, and retry budgets per dependency.
7. Name threads by stage/pool and export executor metrics.
8. Include saturation/starvation tests using small pools and deterministic barriers.

## 19. Checklist When a Pipeline Stops Progressing

**Isolate**

- [ ] Identify the first stage/executor that stopped making progress.
- [ ] Check active workers, queue size, queue age, and completed task count.
- [ ] Capture multiple thread dumps spaced a few seconds apart.
- [ ] Find stacks blocked at `get`, `join`, `await`, `park`, or I/O.
- [ ] Identify the awaited task/future and which executor must run it.

**Fix dependencies**

- [ ] Replace submit-then-wait with asynchronous composition where appropriate.
- [ ] Never block event loops or workers needed by children.
- [ ] Separate CPU/I/O executors when isolation is needed.
- [ ] Verify no cyclic dependencies exist across multiple executors.
- [ ] Choose rejection/backpressure policies matching the submitting thread.

**Keep capacity safe**

- [ ] Bounded queues and in-flight/admission limits.
- [ ] Concurrency stays within connection pools/rate limits/downstream capacity.
- [ ] Clear timeout/cancellation propagation.
- [ ] Retries have backoff, jitter, and budgets.
- [ ] Metrics track queue wait, run time, active, rejected, and completed counts.

**Verify**

- [ ] Test with 1–2 worker pools and multiple parent tasks.
- [ ] Test full queues, child rejections, timeouts, and shutdowns.
- [ ] Confirm forward progress continues without unbounded backlog.
- [ ] Measure p95/p99 latency and successful completion rates after fixing.

## 20. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Alternative |
| --- | --- | --- |
| Submitting children to same pool then calling `get()`/`join()` | Parents occupy workers needed by children | `thenCompose`, callbacks, or external orchestration. |
| Using `supplyAsync` then blocking inside the supplier | Async only moves where it runs; dependency stays blocking | Chain futures asynchronously. |
| Running blocking I/O on event loops | Event loops cannot dispatch completions/callbacks | Dedicated blocking executor or non-blocking client. |
| Using the common pool for every workload | Blocking workloads starve unrelated tasks | Separate executors with clear capacity and ownership. |
| Fixed pools with unbounded queues | Growing backlogs/heap, hidden latency | Bounded queues and admission control. |
| Immediate retry when submission is rejected | Workers stay busy and feed overload loops | Propagate rejections, backoff from a separate scheduler. |
| Scaling workers unboundedly | Downstream and memory remain finite | Bulkheads, semaphores/async permits, and quotas. |
| Adding only timeouts | Root bug remains; retries can amplify load | Fix dependency graph and bound retries. |
| Holding locks while awaiting futures | Combines lock cycles with pool starvation | Avoid blocking in critical sections; separate state ownership. |
| Assuming virtual threads eliminate all deadlocks | Dependency cycles and downstream limits persist | Keep bounded admission and explicit async dependencies. |

## 21. Procedure for Reviewing Asynchronous Code

When reviewing operators or services running on executors, follow these steps:

1. **Identify execution context:** does the code run on an event loop, CPU pool, I/O pool, or caller thread?
2. **List blocking points:** `get`, `join`, `await`, blocking queues, locks, semaphores, or I/O.
3. **Trace completion paths:** which task/callback completes the awaited future/message?
4. **Identify the dependency's executor:** does the completing task require the very pool currently held?
5. **Count max holdable workers:** can `P` parents all block simultaneously on a `P`-worker pool?
6. **Check queue policy:** unbounded, bounded, reject, caller-runs, or blocking submit?
7. **Check cancellation/errors:** do timeouts cancel children, and do rejections propagate?
8. **Check downstream capacity:** does concurrency exceed DB pools/rate limits?
9. **Propose composition:** use `thenCompose`, `allOf`, events/callbacks, or separate orchestration.
10. **Add saturation tests:** use small pools and barriers to prove dependencies still advance.

### Quick review question

> If every worker in this executor paused at this exact wait line simultaneously, which task would run to complete the future?

If you cannot point to an independent worker/resource able to run that task, the design risks starvation deadlock.

## 22. Self-Check Exercises

**Question 1.** A pool has 4 workers. Four parent tasks submit children to the same pool and call `join()`. Why can the graph stall?

**Answer:** All four workers are held by parents waiting on children; the four children sit in the queue with zero workers left to run them.

**Question 2.** Does switching `Future.get()` to `CompletableFuture.join()` fix starvation?

**Answer:** No. Both wait synchronously; dependencies must be replaced with asynchronous composition or guaranteed independent workers.

**Question 3.** Why doesn't `supplyAsync` automatically make a task chain safe?

**Answer:** The supplier can still block waiting on another future needing the same executor; `Async` in the name does not remove blocking dependencies.

**Question 4.** How does `thenCompose` differ from `thenApply`?

**Answer:** `thenApply` transforms a result synchronously; `thenCompose` chains a stage returning another future and flattens nested futures.

**Question 5.** Can `allOf(a, b, c).thenApply(...)` call `join()` on a/b/c inside the callback?

**Answer:** Yes, because the callback executes only after all futures have completed; exceptional completions and partial results must still be handled.

**Question 6.** Why isn't separating a CPU pool and an I/O pool sufficient on its own?

**Answer:** If parents in the I/O pool still block waiting on children in the same I/O pool, that pool still exhausts; dependencies must be composed properly and concurrency bounded.

**Question 7.** What characterizes `newFixedThreadPool`'s queue and what risks does it carry?

**Answer:** It uses an unbounded queue; children still get stuck behind parents when all workers block, and backlogs can grow until heap exhaustion.

**Question 8.** Why should `CallerRunsPolicy` not be used on an event loop?

**Answer:** When the queue is full, the event loop may have to run tasks inline on the submitting thread, blocking event dispatch and other callbacks.

**Question 9.** Does `orTimeout` reliably stop underlying HTTP/database calls?

**Answer:** No. It completes the future exceptionally; cancellation must be wired to the specific client/connector.

**Question 10.** Which clues distinguish starvation from CPU saturation?

**Answer:** Starvation typically shows workers waiting at `get/join/park`, queued children, and stalled completion counts; CPU saturation shows workers `RUNNABLE`, high CPU, and ongoing progress.

## Key Takeaways

- Starvation deadlock occurs when parent tasks hold all workers while waiting on child tasks needing that very same executor.
- Both `Future.get()` and `CompletableFuture.join()` are blocking; swapping APIs does not cure dependency cycles.
- `supplyAsync` only schedules the supplier; the supplier can still exhaust a pool if it blocks synchronously.
- Use `thenCompose`, `thenApply`, `allOf`, and callbacks to express dependencies without holding workers idle.
- Never block event loops; separate CPU/I/O workloads when needed and bound admission to downstream capacity.
- Bounded queues make overload visible without curing starvation on their own; handle rejections and backpressure intentionally.
- ForkJoin/work stealing fits decomposable CPU tasks; blocking I/O and virtual threads still require resource budgets.
- Timeouts/cancellation protect SLAs yet must propagate to underlying operations; retries need budgets and backoff.
- Diagnose using thread dumps, executor active/queue/completed/rejected metrics, and wait-for graphs.
- Test with small pools, deterministic barriers, timeouts, and `finally` shutdowns to prevent hanging tests.

An executor progresses only while workers remain free to run awaited work. Before calling `get()` or `join()` inside a task, verify **who will run that dependency if every other worker is waiting too**. If the answer is still the same occupied pool, switch to asynchronous composition or redesign the resource boundaries.
