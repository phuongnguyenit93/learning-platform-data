# Avoiding Deadlock When Pool Tasks Wait on Tasks in the Same Pool

## 1. The Problem: Workers Waiting on Child Tasks Executed by Their Own Pool

An executor lets an application bound and reuse threads to run asynchronous work. However, an executor has a finite number of workers. If all workers are running parent tasks, and each parent submits a child task to the very same executor and blocks waiting for the result, the child tasks may never get a chance to run.

This situation is commonly called **thread-starvation deadlock** or **thread-pool starvation**. It can occur even without any two locks forming a cross-lock cycle. Every worker exists and is alive, yet all are occupied by waiting tasks; the work required to unblock them sits inside the same pool's queue.

The simplest example is a single-worker executor:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> "done");
    return child.get();
});

String result = parent.get();
~~~

The lone worker starts executing the parent task. The parent submits the child task to the queue and calls `get()`. The worker blocks inside `get()`, while the child task needs a worker from the same pool to run. No free worker remains to pull the child task from the queue, so the parent can never complete.

The issue is not that `Future` or `ExecutorService` is inherently broken. The issue lies in the dependency relationship between tasks and the executor's capacity.

## 2. How Starvation Deadlock Happens

With a pool of `N` workers, the general case occurs when all `N` workers execute parent tasks and each parent waits on a child task submitted to the same pool.

~~~mermaid
flowchart TD
    A[Pool has N workers] --> B[N parent tasks occupy all workers]
    B --> C[Each parent submits child task to same pool]
    C --> D[Child tasks sit in queue]
    D --> E[N parent tasks block waiting on Future]
    E --> F[No free worker left to run child tasks]
    F --> G[Queue cannot drain]
    G --> H[Parent tasks cannot proceed]
~~~

The core conditions are:

- Worker capacity is fully occupied by parent tasks.
- Parent tasks require results from child or subtasks.
- Child tasks can only execute on the same occupied pool.
- Parent tasks hold their workers while waiting instead of yielding execution.

If only one parent is waiting and free workers remain, child tasks can still run normally. Once the number of concurrently blocking parent tasks equals or exceeds available workers, the pool can starve.

### 2.1. Deadlock Does Not Require Monitor Locks

Classic deadlock is described as a cycle of lock acquisition: thread A holds lock X and waits for lock Y, while thread B holds Y and waits for X.

Thread-starvation deadlock differs because the exhausted resource is **worker slots**. Parent tasks hold slots while waiting on child tasks; child tasks need slots to run. No monitor lock needs to be held at all.

Consequently, deadlock detectors based on monitors or ownable synchronizers may fail to report this condition. A thread dump may show workers in `WAITING` inside `Future.get()`, `CompletableFuture.join()`, or `CountDownLatch.await()`, while the executor's queue still holds unstarted tasks.

## 3. Fixed Thread Pool Example

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class NestedTaskExample {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<String> first = pool.submit(() -> {
                Future<String> child = pool.submit(() -> "child-1");
                return child.get();
            });

            Future<String> second = pool.submit(() -> {
                Future<String> child = pool.submit(() -> "child-2");
                return child.get();
            });

            System.out.println(first.get());
            System.out.println(second.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Two parent tasks occupy both workers. Each parent submits a child task to the queue and blocks in `get()`. Neither child task has a worker available to run.

The example calls `shutdownNow()` in `finally` so the process attempts to exit instead of hanging forever. That call is not a fix for starvation; it simply gives the demo a termination path when tasks are interrupted and handle interruption properly. In real code, blocking tasks must have clear cancellation policies.

### 3.1. What Happens with N Parent Tasks?

Suppose a pool has 8 workers and 8 parent tasks run concurrently. Each parent submits a child task to the same pool and calls `Future.get()`. All 8 workers are held by parents. Eight child tasks sit in the queue unable to start.

Increasing queue capacity does not solve this. A larger queue only allows more child tasks to wait. Increasing `maxPoolSize` is also no guaranteed fix if the executor never gets a chance to scale or if additional workers also get occupied by parent tasks.

## 4. How ThreadPoolExecutor Handles Workers and Queues

To diagnose accurately, understand `ThreadPoolExecutor`'s decision order when accepting tasks:

1. If current workers are fewer than `corePoolSize`, the executor tries to create a new worker to run the task.
2. Once at least `corePoolSize` workers exist, the executor tries placing the task in the queue.
3. Only if the queue refuses the task does the executor try creating workers up to `maximumPoolSize`.
4. If the task cannot be queued or a worker cannot be added, the executor invokes `RejectedExecutionHandler`.

This matters because an unbounded queue typically renders `maximumPoolSize` practically useless under normal operation. While the queue accepts tasks, the executor keeps workers around `corePoolSize` rather than scaling to `maximumPoolSize`.

For instance, `Executors.newFixedThreadPool(n)` uses a fixed worker count and an unbounded queue. Child tasks submitted while all workers are busy are queued rather than causing the pool to add workers to resolve nested tasks.

| Configuration | Behavior When Workers Are Busy | Associated Risks |
|---|---|---|
| Fixed pool + unbounded queue | New tasks enter the queue | Child tasks can wait forever when all parent workers block |
| `ThreadPoolExecutor` + bounded queue | When queue fills, can add workers up to max | Still starves once all max workers block |
| `SynchronousQueue` + large max pool | Tasks are not queued; executor creates workers or rejects | Can spawn too many threads if max is not reasonably capped |
| Bounded queue + `AbortPolicy` | Rejects when queue is full and max workers reached | Callers must handle rejections explicitly |

Do not rely on raising `maximumPoolSize` to fix circular dependencies. As parent counts grow or child tasks spawn grandchild tasks, worker demand can grow unbounded.

## 5. Code Patterns Prone to Starvation

The following calls can hold workers while waiting:

- `Future.get()` or `get(timeout)`.
- `CompletableFuture.join()` or `get()`.
- `CountDownLatch.await()`.
- `CyclicBarrier.await()` when participants need workers from the same pool.
- `BlockingQueue.take()` or untimed `poll()` if items are produced only by tasks on the same pool.
- `Semaphore.acquire()` when permits are released only by tasks needing the same pool.
- Synchronous calls to an internal service that itself submits tasks to the same executor and waits.

These APIs are not wrong in themselves. They become dangerous when the blocking thread holds the very capacity required to satisfy the condition it awaits.

### 5.1. Nested Submit Followed by Get

~~~java
Future<Result> outer = executor.submit(() -> {
    Future<Part> inner = executor.submit(this::calculatePart);
    Part part = inner.get();
    return combine(part);
});
~~~

If `outer` runs on the executor and all workers follow this pattern, the pool can starve.

### 5.2. Waiting on a CountDownLatch Opened by a Same-Pool Task

~~~java
Future<?> parent = executor.submit(() -> {
    CountDownLatch latch = new CountDownLatch(1);

    executor.submit(() -> {
        performWork();
        latch.countDown();
    });

    latch.await();
});
~~~

If all workers run parents like this, the task calling `countDown()` sits in the queue and the latch is never opened.

### 5.3. Waiting on Tasks via CompletableFuture

~~~java
CompletableFuture<Result> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Part> child =
        CompletableFuture.supplyAsync(this::calculatePart, executor);

    return child.join();
}, executor);
~~~

`join()` is still a synchronous blocking wait. Using `CompletableFuture` does not automatically make code non-blocking if a task running on an executor calls `join()` waiting on a stage that needs the same executor.

## 6. Preferred Solution: Asynchronous Composition Instead of Blocking Workers

When one task needs the result of another, express the dependency via composition so the current task finishes and yields its worker instead of holding the worker while waiting.

With `CompletableFuture`, use `thenCompose()` to chain a stage returning another future:

~~~java
CompletableFuture<Response> response =
    CompletableFuture.supplyAsync(
        this::loadInput,
        ioExecutor
    ).thenCompose(input ->
        CompletableFuture.supplyAsync(
            () -> calculate(input),
            cpuExecutor
        )
    ).thenApply(this::toResponse);
~~~

Here:

- The first stage loads input on `ioExecutor`.
- On completion, `thenCompose()` creates the computation stage on `cpuExecutor`.
- No worker calls `get()` or `join()` to wait on the next stage.
- The caller receives the `Future` and decides where to wait at an appropriate boundary, such as a request thread or async API.

Even when stages share a single executor, composition still works because the earlier stage completes and releases its worker before the subsequent stage needs to run. Still, avoid blocking operations inside continuations and verify which executor runs each continuation.

### 6.1. Difference Between `thenApply` and `thenCompose`

- `thenApply()` transforms result `A` into result `B`.
- `thenCompose()` transforms result `A` into a `CompletionStage<B>` and flattens the nested stage into a `CompletionStage<B>`.

When the next function returns a `CompletableFuture`, `thenCompose()` is usually appropriate for expressing the dependency without blocking.

### 6.2. Async vs. Non-Async Continuations

`thenApply()`/`thenCompose()` may run the continuation on the thread that completed the previous stage or on the registering caller thread, depending on timing and completion state.

The `thenApplyAsync()`/`thenComposeAsync()` variants let you specify an executor to run the continuation asynchronously. Specify an executor explicitly when the continuation performs substantial work or needs CPU/I/O separation.

Do not blindly rely on the common `ForkJoinPool` for blocking I/O. Executors should match the work type and the application's resource policies.

## 7. Solution: Separating Executors by Role

Another approach is isolating orchestration tasks and child tasks onto separate executors with independent budgets.

Example:

~~~java
ExecutorService orchestrationPool =
    Executors.newFixedThreadPool(8);

ExecutorService childPool =
    Executors.newFixedThreadPool(16);

Future<Result> result = orchestrationPool.submit(() -> {
    Future<Part> child = childPool.submit(this::calculatePart);
    Part part = child.get();
    return combine(part);
});
~~~

Here the parent holds an `orchestrationPool` worker while waiting on `childPool`. The child task has its own workers to run. However, this approach is safe only if dependencies never form a wait cycle back to the caller pool.

If `childPool` also submits tasks back into `orchestrationPool` and waits, the two pools form a system-level dependency cycle. Draw the dependency graph across executors and prevent cycles of waiting edges.

### 7.1. Separating Pools by Resource Type

Pools are commonly separated by workload characteristics:

| Executor | Work Type | Limits to Coordinate |
|---|---|---|
| CPU pool | CPU-bound computation | CPU quota and effective core count |
| I/O pool | Blocking I/O | Sockets, connections, file descriptors, and dependencies |
| Orchestration pool | Task coordination, aggregating results | Active workflow counts and queue limits |
| Scheduler | Short periodic tasks | Concurrent job count and runtime |
| Blocking adapter pool | Calling legacy synchronous libraries | Dependency concurrency and timeouts |

Separating pools does not mean creating dozens of pools. Each pool carries threads, stacks, queues, and lifecycle overhead. Only split where clear resource boundaries or isolation are needed, and maintain an overall budget.

### 7.2. Do Not Create a New Pool per Request

Creating a new executor per request avoids some worker-sharing deadlocks, but increases thread counts, native memory, scheduling overhead, and shutdown complexity. Executors are application- or component-lifecycle resources, not throwaway per-request objects.

## 8. Solution: Designing Tasks Not to Wait on Child Tasks

If a parent task only coordinates work, let it construct and return a future instead of waiting inside the task itself.

~~~java
CompletableFuture<Result> handle(Request request) {
    return CompletableFuture
        .supplyAsync(() -> prepare(request), cpuExecutor)
        .thenCompose(prepared ->
            CompletableFuture.supplyAsync(
                () -> fetchDetails(prepared),
                ioExecutor))
        .thenApply(this::buildResult);
}
~~~

Callers can wire the result into an asynchronous response pipeline. With HTTP frameworks supporting async responses, no request thread needs to block waiting on dependencies.

If the outermost API must be synchronous, wait at a dedicated boundary with a timeout—never let workers of a pool both orchestrate and block waiting on child tasks that require the same pool.

### 8.1. Using `invokeAll` or `CompletionService` in the Right Scope

`invokeAll()` and `ExecutorCompletionService` are useful when a coordinating thread submits multiple tasks and collects results. Yet if that coordinator thread is also the sole worker or part of a saturated pool running those child tasks, waiting for results can still trigger starvation.

Invoke blocking collection from an orchestration thread outside the child worker pool, or use asynchronous composition.

## 9. Bounded Queues and Rejection as Guardrails

Unbounded queues can hold arbitrary numbers of tasks, inflating heap, wait times, and starvation risk. Bounded queues cap backlogs and establish clear rejection points.

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

With this configuration:

- Up to 8 workers are maintained at core size.
- Once the queue fills, the executor can expand workers up to 16.
- Once the queue is full and `maximumPoolSize` is reached, new tasks are rejected.
- Callers catch `RejectedExecutionException` and handle it according to policy.

A bounded queue protects memory and limits backlogs, but it does not automatically fix nested blocking. If all 16 workers run parent tasks waiting on children, child tasks can still get stuck in the queue or be rejected.

### 9.1. Rejection Policies

| Policy | Behavior | Notes |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Callers must handle explicitly |
| `CallerRunsPolicy` | Calling thread runs task | Can exert backpressure, but alters latency and execution context |
| `DiscardPolicy` | Drops new task | Only suitable when task loss is allowed and metered |
| `DiscardOldestPolicy` | Drops queue head and retries submit | Can lose old tasks; requires compatible semantics |

`CallerRunsPolicy` sometimes causes a child task to execute directly on the submitting worker, avoiding a wait for another worker. Yet this is not a universal fix: it can deepen execution recursion, make request threads run heavy work, alter thread-local context, and break isolation assumptions. Never use a rejection policy to mask circular dependencies.

## 10. Timeouts and Cancellation: Necessary, Not a Substitute for Proper Design

Using `Future.get(timeout, unit)` bounds wait time and keeps callers from blocking forever:

~~~java
try {
    return childFuture.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    childFuture.cancel(true);
    throw new ServiceUnavailableException("Child task timed out", timeout);
}
~~~

Timeouts limit how long the caller waits, but do not guarantee the child task stops immediately. `cancel(true)` only requests an interrupt. Tasks must check interruption or call interruptible blocking APIs to terminate cooperatively.

If a child task keeps running after timeout, it continues consuming a worker and resources. If the task is still queued, cancellation marks the `Future` cancelled, though the queue may retain the task wrapper until processed or removed depending on configuration and APIs.

### 10.1. End-to-End Workflow Deadlines

A workflow should enforce a single overall deadline rather than summing independent timeouts past the SLA. For example, if a request has a 1-second deadline, a parent should not wait 1 second on a child and then another 1 second on another dependency.

Propagate the deadline or remaining budget to child tasks so each step uses only what remains. Once the deadline expires, cancel unstarted tasks, stop retries, and release acquired resources.

### 10.2. Timeouts Do Not Unblock Permanently Stuck Workers

If a parent uses `get(timeout)`, its worker is freed on timeout provided the code handles the exception and exits. But if the parent ignores timeouts or blocks on an untimed API, the worker can stay held forever.

Even with active timeouts, the system can keep spawning new parent and child tasks, creating queue backlogs. Timeouts are a time guardrail; combine them with admission control, queue bounds, and non-blocking composition.

## 11. ForkJoinPool and Work Stealing

`ForkJoinPool` is designed for small tasks that split into subtasks and join results. Work stealing allows idle workers to steal tasks from other workers' queues.

For `ForkJoinTask`, `fork()`/`join()` and `ForkJoinPool`'s internal management handle recursive task dependencies better than a standard `ThreadPoolExecutor`. Still, do not assume every blocking operation is safe.

- Calling `Future.get()` on I/O or arbitrary tasks can block workers without the pool knowing how to compensate.
- `ForkJoinPool.ManagedBlocker` informs the pool that a worker is about to block so it can consider creating a compensation thread.
- Compensation is not infinite and does not replace resource limits.
- If tasks form a logical dependency cycle or wait on an event that never fires, work stealing cannot fix it automatically.

Use `ForkJoinPool` for decomposable compute tasks matching the fork/join model. For blocking I/O, prefer a dedicated executor or `ManagedBlocker` when truly appropriate.

## 12. Do Virtual Threads Eliminate Starvation Deadlock?

Virtual threads enable creating many logical threads far more cheaply than platform threads across many blocking scenarios. When a virtual thread blocks on a JVM-supported operation, it typically unmounts from its carrier platform thread, letting the carrier run another virtual thread.

However, virtual threads do not eliminate all deadlocks:

- If task A waits on task B while B depends back on A, a logical cycle still exists.
- If all tasks wait on a semaphore, connection, or queue that is never released, virtual threads cannot conjure downstream capacity.
- If code blocks inside a native/foreign call or a synchronized region that pins the carrier in the corresponding JDK/runtime version, multiplexing can be restricted.
- Database connection pools, file descriptors, and rate limits still have finite capacity.

Never treat virtual threads as an excuse to remove concurrency caps or queue bounds. Bound downstream resources with semaphores, connection pools, or admission control, and avoid circular task dependencies.

## 13. Detecting Starvation in Production

Thread-pool starvation typically shows up through a combination of signals:

- Active workers equal pool size for prolonged periods.
- Queue depth climbs or fails to drain.
- Completed task count stalls or rises very slowly.
- Task age and queue wait time grow.
- Request latency, timeouts, and rejections rise.
- Thread dumps show many workers waiting on `Future`, latches, `join`, or semaphores.
- The tasks workers are waiting on are sitting in the same pool's queue.

### 13.1. Metrics to Monitor

| Metric | Meaning | Abnormal Signs |
|---|---|---|
| `pool_size` | Current worker count | Always at max while throughput stays low |
| `active_count` | Executing workers | Equals pool size for prolonged periods |
| `queue_depth` | Waiting tasks | Steadily rising, not draining |
| `oldest_task_age` | Age of oldest queued task | Exceeding deadlines |
| `queue_wait_time` | Time before task starts | p95/p99 climbing |
| `task_duration` | Execution time | Rising due to blocking or slow dependencies |
| `completed_task_count` | Completed tasks | Flat despite queued work |
| `rejected_task_count` | Rejected tasks | Rising as pool/queue saturates |
| `timeout_count` | Expired tasks/requests | Climbing alongside queue depth |

Tag metrics by service, component, and pool. Avoid high-cardinality labels like request ID or user ID.

### 13.2. Reading Thread Dumps

When suspecting starvation:

1. Capture multiple thread dumps spaced shortly apart.
2. Filter workers by the executor's thread name prefix.
3. Look for stack frames in `FutureTask.get()`, `CompletableFuture.join()`, `CountDownLatch.await()`, or other blocking waits.
4. Check whether many workers are blocked waiting on the same task type.
5. Correlate with executor queue depth and task age.
6. Verify whether the awaited tasks are sitting in that same pool's queue.

A single thread dump captures only a momentary snapshot. Multiple dumps confirm whether workers are permanently stuck or merely waiting briefly.

### 13.3. Limitations of ThreadMXBean Deadlock Detection

`ThreadMXBean.findDeadlockedThreads()` detects cycles involving monitors and ownable synchronizers. It is not guaranteed to detect starvation caused by executor queues.

Therefore, "no deadlocks detected" does not prove a pool is healthy. You must inspect queue state, active workers, completed counts, and stack traces.

## 14. Testing Starvation Deterministically

Do not rely on long sleeps hoping to reproduce a race condition. Use `CountDownLatch` or barriers to force all parent tasks onto workers before submitting child tasks.

A test scenario:

1. Create a fixed pool of `N` workers.
2. Submit `N` parent tasks.
3. Have each parent signal via a latch that it has started.
4. Once all `N` parents are inside workers, have each submit a child task to the same pool.
5. Have each parent await its child with a short timeout so the suite does not hang.
6. Assert that child tasks cannot start before parents time out or yield workers.
7. Replace the implementation with async composition or separate executors.
8. Assert that all child tasks complete and the queue drains.

Tests should verify both pool state and task outcomes. Ensure `finally` always shuts down the executor so no stray workers outlive the test.

### 14.1. Saturation Tests Should Not Rely on Fragile Timing

Use latches to guarantee enough parents occupy workers before allowing them to submit and wait. Apply timeouts to every await in tests. Never rely on `Thread.sleep()` to assume a worker has begun running.

With bounded queues, also test child rejection cases. Rejection is an observable outcome distinct from deadlock; callers must handle it explicitly.

## 15. Choosing a Solution by Scenario

| Scenario | Preferred Solution | Notes |
|---|---|---|
| Parent task only combines results from child tasks | `CompletableFuture` composition or equivalent async API | Never call `get()`/`join()` inside workers |
| Orchestrator must wait on blocking work | Use a dedicated orchestration thread/pool | Avoid wait cycles between pools |
| CPU task decomposed into subtasks | `ForkJoinPool` and `ForkJoinTask` | Do not put arbitrary blocking I/O in the pool |
| Legacy blocking library cannot go async | Dedicated bounded blocking pool | Enforce timeouts, queue bounds, and downstream limits |
| Queue grows because arrival exceeds capacity | Admission control / backpressure / rejection | Do not just grow queues unboundedly |
| Child task can safely execute inline | Consider an appropriate execution policy | Verify reentrancy, latency, and context |
| Workflow requires deadlines | Propagate deadlines and cancellation | Interrupts are best-effort; tasks must cooperate |

## 16. Anti-Patterns to Avoid

- **Submitting to the same pool and calling `get`/`join`:** parent workers hold capacity needed by child tasks.
- **Treating fixed pools as if queues auto-scale workers:** fixed pools do not expand while queues accept tasks.
- **Enlarging the queue to fix deadlock:** larger queues merely hold more waiting tasks.
- **Setting `maxPoolSize` unboundedly:** trades starvation for thread explosion and native memory pressure.
- **Creating an executor per request:** inflates thread, queue, and lifecycle overhead.
- **Setting timeouts without canceling/observing tasks:** abandoned tasks keep consuming resources.
- **Using `CallerRunsPolicy` as a universal patch:** forces callers to run heavy work and introduces reentrancy hazards.
- **Waiting on a latch opened by a same-pool task:** all workers can be occupied before the latch can be opened.
- **Using the common pool for blocking I/O:** degrades unrelated tasks across the JVM.
- **Assuming virtual threads remove all limits:** downstream capacity limits and dependency cycles still apply.
- **Relying solely on `ThreadMXBean` deadlock detection:** queue-based starvation can go unreported.
- **Ignoring rejections and queue age:** the system can quietly build up backlogs before timing out.

## 17. Deadlock-Free Executor Design Checklist

- [ ] Tasks running in a pool do not block waiting on child tasks needing the same pool.
- [ ] Dependencies between stages are expressed via async composition where possible.
- [ ] When blocking waits are required, child tasks run on an executor with independent capacity.
- [ ] The dependency graph across pools contains no wait cycles.
- [ ] Both worker count and queue capacity are bounded.
- [ ] Rejection policy is handled according to business semantics.
- [ ] No assumptions are made that `maximumPoolSize` scales while an unbounded queue still accepts tasks.
- [ ] Timeouts/deadlines are propagated throughout workflows.
- [ ] Cancellation and interruption are handled cooperatively.
- [ ] Pool metrics cover active count, queue depth, oldest task age, completed count, and rejections.
- [ ] Thread dumps are inspected alongside queue state when starvation is suspected.
- [ ] Load tests include scenarios where all workers run parent tasks concurrently.
- [ ] Executors are shut down by their proper component owners.

## 18. Practical Principles

- Thread-starvation deadlock happens when tasks occupy all workers while waiting on work that requires the same pool.
- Unbounded queues can mask capacity shortages by accumulating tasks.
- Separate orchestration from blocking work or use async composition so workers never wait on child tasks.
- Bounded queues, rejection, and admission control protect resources, though they do not fix circular dependencies.
- Timeouts and cancellation bound wait durations; they do not replace proper design and cooperative tasks.
- `ForkJoinPool` has work-stealing and compensation mechanisms, yet does not make arbitrary blocking safe.
- Virtual threads reduce thread overhead in many scenarios, but do not eliminate downstream limits.
- Monitor active workers, queue depth, task age, completed counts, and thread dumps together.
- Run controlled saturation tests to confirm pools still make progress at capacity limits.

An executor can make progress only if workers remain free to execute pending work. When parent tasks do not tie up workers waiting on same-pool child tasks, dependencies form no cycles, and queues are bounded, applications avoid starvation deadlock, keep backlogs controlled, and stay responsive under rising load.
