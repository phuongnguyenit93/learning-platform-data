# Selecting Coordination Utilities Based on Task Relationships

## 1. Starting from relationships between tasks

In a multithreaded application, the key question is not merely how many threads exist, but how tasks relate to one another. Some tasks run independently, some must wait for results of other tasks, a group of tasks may complete a phase together, producers generate data for consumers, and multiple tasks contend for a finite resource.

Each relationship needs a different coordination mechanism. Using the wrong utility often leads to unnecessary blocking, difficulty cancelling tasks, deadlocks, inaccurate resource limits, or hard-to-verify code.

Foundational APIs from Java 5 such as ExecutorService, Future, CountDownLatch, CyclicBarrier, Semaphore, BlockingQueue, and locks remain in use in modern Java. Later additions such as Phaser (Java 7) and CompletableFuture (Java 8) extend ways to express multi-phase coordination and asynchronous dependency chains.

After this lesson, you can:

- Identify independent, dependent, convergence, phased synchronization, producer-consumer, and resource-contention relationships.
- Distinguish task execution tools from inter-task coordination tools.
- Choose among Future, CompletableFuture, CompletionService, CountDownLatch, CyclicBarrier, Phaser, Semaphore, and BlockingQueue.
- Design timeouts, interruption, cancellation, and executor lifecycles.
- Avoid using a synchronization primitive to solve a relationship it does not model well.

## 2. Quick selection map

| Task relationship | Question to solve | Usually suitable utility |
| --- | --- | --- |
| Independent | Run multiple jobs and collect results | ExecutorService + Future |
| Multiple branches start together, wait for all | When can results be aggregated? | invokeAll, CountDownLatch, CompletableFuture.allOf |
| One task depends on another task's result | How to chain steps without blocking the calling thread? | CompletableFuture |
| Take whichever task finishes first | Process results in completion order | CompletionService |
| Threads meet at one point and then proceed | Synchronize a fixed-size group | CyclicBarrier |
| Group participates across multiple phases | How to wait per phase with adding/removing participants? | Phaser |
| One-time completion signal | Multiple threads wait for an event to occur | CountDownLatch |
| Producer creates data for consumer | Transfer data and block when empty/full | BlockingQueue |
| Limit tasks using a resource concurrently | Allow at most N tasks to enter | Semaphore |
| Protect shared state | Read/write invariants inside a critical section | synchronized or Lock |

There is no single all-purpose primitive for every relationship. Describe each task's progress condition first, then pick the API that expresses that condition directly.

## 3. Distinguishing execution from coordination

ExecutorService accepts tasks and decides where and when to execute them. It does not by itself fully express business relationships among tasks.

Future represents the result of a submitted task. The caller can check state, wait for the result, set a timeout, or request cancellation.

Primitives such as CountDownLatch, CyclicBarrier, Phaser, Semaphore, and BlockingQueue address specific forms of coordination between threads.

```text
ExecutorService
    |
    +-- submit(task A) --> Future A
    |
    +-- submit(task B) --> Future B
    |
    +-- phối hợp kết quả:
          Future.get()
          CompletionService
          CompletableFuture
          CountDownLatch / Barrier / Phaser
          BlockingQueue / Semaphore
```

A program typically combines multiple layers of tools: an executor manages execution, while the appropriate primitive manages relationships between tasks.

Executors also have task acceptance queues. Limiting workers does not imply limiting queued tasks: `Executors.newFixedThreadPool` uses an unbounded queue. Under high or bursty submission load, consider configuring `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy to apply backpressure at the task submission boundary.

Example configuring a pool with four workers, a queue of at most 100 tasks, and CallerRunsPolicy:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

When both the pool and the queue are full, CallerRunsPolicy runs the task on the calling thread that invoked submit, slowing down submission rate. This is a form of backpressure; weigh it carefully because the request-receiving thread may have to execute the work instead of handling other incoming requests. For applications needing explicit rejection, choose AbortPolicy and handle RejectedExecutionException at the submission layer.

## 4. Independent tasks: ExecutorService and Future

If tasks do not depend on one another, you can submit them to an executor and collect each result via Future.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class IndependentTasks {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            Future<Integer> price = executor.submit(() -> loadPrice());
            Future<Integer> tax = executor.submit(() -> loadTax());
            Future<Integer> shipping = executor.submit(() -> loadShipping());

            int total = price.get() + tax.get() + shipping.get();
            System.out.println(total);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }

    static int loadPrice() { return 100; }
    static int loadTax() { return 10; }
    static int loadShipping() { return 5; }
}
```

The three tasks can run concurrently. However, the `get()` calls in this example happen sequentially; if the first task is slow, the caller has not yet processed results from later tasks that already finished.

### 4.1. Future.get and error states

Future.get() waits until the task finishes. It can:

- Return the result if the task succeeded.
- Throw ExecutionException if the task threw an exception.
- Throw CancellationException if the Future was cancelled.
- Throw InterruptedException if the calling thread was interrupted while waiting.

The `get(timeout, unit)` overload bounds how long the caller waits. Timeout does not automatically cancel the task; to stop it, the caller must invoke `cancel(true)` and the task must cooperate with interruption.

### 4.2. When is Future enough?

Use Future when:

- Each task returns an individual result.
- The caller can wait for results at a well-defined point.
- Complex asynchronous callback chaining is not needed.
- Errors and cancellation can be managed at the caller.

If multiple steps depend on one another and you do not want to block the calling thread with `get()` calls, consider CompletableFuture.

## 5. Fan-out / fan-in: splitting into branches then aggregating

One request can split into independent queries—loading profile, permissions, preferences—and then combine results into a response. This is a fan-out/fan-in relationship.

### 5.1. invokeAll when all Futures are needed

`ExecutorService.invokeAll()` takes a collection of Callables and returns a list of Futures once all tasks complete or are cancelled due to timeout:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

List<Callable<String>> tasks = List.of(
        () -> loadProfile(),
        () -> loadPermissions(),
        () -> loadPreferences());

List<Future<String>> results =
        executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

for (Future<String> result : results) {
    if (!result.isCancelled()) {
        try {
            consume(result.get());
        } catch (ExecutionException e) {
            handleFailure(e.getCause());
        }
    }
}
```

The order of Futures in the returned list matches the input task order, not completion order. On timeout, unfinished tasks are cancelled under timed `invokeAll`'s contract. The example requires defining `handleFailure`; if one failure should not block collecting other results, handle ExecutionException individually for each Future.

### 5.2. CountDownLatch when multiple workers signal completion together

If the caller only needs to know all N tasks finished, it does not necessarily need to retrieve results through the latch. Each worker calls `countDown()` in `finally`; the caller calls `await()`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch done = new CountDownLatch(3);

for (int i = 0; i < 3; i++) {
    executor.submit(() -> {
        try {
            performIndependentWork();
        } finally {
            done.countDown();
        }
    });
}

if (done.await(2, TimeUnit.SECONDS)) {
    continueWorkflow();
} else {
    handleTimeout();
}
```

Place `countDown()` in `finally` so worker exceptions do not leave the latch waiting forever. Yet the latch only counts completions; if you need to know which worker failed and why, store results/errors separately or use Future/CompletionService.

### 5.3. CompletableFuture.allOf

CompletableFuture fits when you want to compose asynchronous steps:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Profile> profile =
        CompletableFuture.supplyAsync(this::loadProfile, executor);
CompletableFuture<Permissions> permissions =
        CompletableFuture.supplyAsync(this::loadPermissions, executor);
CompletableFuture<Preferences> preferences =
        CompletableFuture.supplyAsync(this::loadPreferences, executor);

CompletableFuture<Response> response =
        CompletableFuture.allOf(profile, permissions, preferences)
                .thenApply(ignored -> new Response(
                        profile.join(),
                        permissions.join(),
                        preferences.join()));
```

`allOf` returns a `CompletableFuture<Void>` that completes when all input futures complete. It does not assemble a result list itself; the caller retrieves each future's result once `allOf` completes.

If one branch fails, the combined future also completes exceptionally. Use `handle`, `exceptionally`, or `whenComplete` to define an appropriate error policy. Do not silently convert errors into default values if business logic needs to know data is missing.

### 5.4. invokeAny when only one successful result is needed

If multiple tasks are interchangeable, such as querying multiple replicas and needing only one replica to return a valid result, `ExecutorService.invokeAny()` can fit:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

List<Callable<String>> replicas = List.of(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C"));

String firstSuccessful = executor.invokeAny(
        replicas, 500, TimeUnit.MILLISECONDS);
```

`invokeAny` returns the result of one task that completed successfully; unfinished tasks are cancelled once a successful result is chosen. If all tasks fail, the method throws ExecutionException. The timed overload can throw TimeoutException. Ensure each task has its own I/O timeout and responds to interruption so cancellation takes effect.

## 6. Dependent relationships: CompletableFuture

If task B needs A's result, model the dependency directly:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<User> user =
        CompletableFuture.supplyAsync(() -> loadUser(userId), executor);

CompletableFuture<Account> account =
        user.thenCompose(u ->
                CompletableFuture.supplyAsync(
                        () -> loadAccount(u.accountId()), executor));

CompletableFuture<String> summary =
        account.thenApply(a -> formatSummary(a));
```

Commonly used methods:

| Method | Relationship |
| --- | --- |
| thenApply | Synchronously transform result from previous step |
| thenCompose | Chain next step returning a CompletionStage, avoiding nested futures |
| thenCombine | Combine two independent futures once both have results |
| allOf | Wait for all futures to complete |
| anyOf | Complete when any one of the input futures completes |
| handle | Process both success result and error |
| exceptionally | Turn an error into a fallback result |
| whenComplete | Observe result/error without intentionally transforming it |

Note: `anyOf` reflects the first future to complete, even if that future completes exceptionally. If business requirements demand the first *successful* result, handle branch failures explicitly and select a valid branch; do not treat `anyOf` as equivalent to `invokeAny`.

### 6.1. thenApply or thenCompose?

If the transformation returns a plain value, use `thenApply`:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
        user.thenApply(User::name);
```

If the transformation returns another future, use `thenCompose`:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Account> account =
        user.thenCompose(u -> loadAccountAsync(u.accountId()));
```

`thenApply` in the second case produces a nested type `CompletableFuture<CompletableFuture<Account>>`, whereas `thenCompose` flattens the chain into `CompletableFuture<Account>`.

### 6.2. Where do async callbacks run?

Callbacks without the `Async` suffix may run on the thread completing the preceding stage or on the thread registering the callback if the stage is already complete. Callbacks with the `Async` suffix are normally dispatched to the default executor or a specified executor.

For blocking I/O or CPU-heavy work, specify an executor explicitly:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Result> result =
        source.thenApplyAsync(this::expensiveTransform, cpuExecutor);
```

Do not default to the common pool for every workload. Avoid running long-blocking I/O on the shared pool where it can exhaust workers and delay other tasks.

## 7. Processing tasks completing in any order: CompletionService

If you have multiple independent tasks and want to process whichever result finishes first, `ExecutorCompletionService` fits better than calling `get()` sequentially in submission order.

```java
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

ExecutorCompletionService<String> completion =
        new ExecutorCompletionService<>(executor);

completion.submit(() -> queryReplica("replica-A"));
completion.submit(() -> queryReplica("replica-B"));
completion.submit(() -> queryReplica("replica-C"));

for (int i = 0; i < 3; i++) {
    Future<String> finished = completion.take();
    try {
        consume(finished.get());
    } catch (ExecutionException e) {
        handleFailure(e.getCause());
    }
}
```

`take()` waits for a task to finish; `poll()` retrieves immediately if a result is ready; `poll(timeout, unit)` waits up to a bounded time. Futures are returned in completion order, not submission order. The example requires importing ExecutionException and defining `handleFailure`; handle errors per future so one failing task does not prevent collecting results from the remaining tasks.

If only the first successful result is needed, clearly define how to handle failures and cancel remaining tasks. The first task to finish is not necessarily the first to succeed; one replica may fail before another replica returns data.

## 8. A one-time completion signal: CountDownLatch

CountDownLatch represents a one-way event: once the counter decrements to 0, waiting threads proceed. A latch cannot be reset for a subsequent cycle.

Two common patterns:

- One thread waiting for multiple workers to finish: initialize latch with worker count, each worker calls `countDown()`.
- Multiple workers waiting for a start signal: initialize latch with 1, caller invokes `countDown()` to open the gate.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch start = new CountDownLatch(1);
CountDownLatch finished = new CountDownLatch(workerCount);

for (int i = 0; i < workerCount; i++) {
    executor.submit(() -> {
        try {
            start.await();
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            finished.countDown();
        }
    });
}

start.countDown();
if (!finished.await(10, TimeUnit.SECONDS)) {
    reportIncompleteWork();
}
```

Do not use CountDownLatch if participant counts must change dynamically or multiple phases must repeat; consider Phaser.

## 9. Synchronizing a fixed group at a point: CyclicBarrier

CyclicBarrier lets a group with a fixed participant count wait for each other at a barrier. When enough threads arrive, the barrier opens and all proceed. The barrier can be reused for the next round.

Example simulating multiple workers processing batches together:

```java
import java.util.concurrent.CyclicBarrier;

int workers = 4;
CyclicBarrier barrier = new CyclicBarrier(workers, () -> {
    mergePartialResults();
});

for (int i = 0; i < workers; i++) {
    executor.submit(() -> {
        for (int phase = 0; phase < 3; phase++) {
            processPartition(phase);
            barrier.await();
        }
        return null;
    });
}
```

The skeleton example above must handle InterruptedException and BrokenBarrierException in production tasks. The barrier action runs once the group has enough participants, before threads are released; do not put long blocking work inside the barrier action.

The executor must have enough workers so all participants can reach the barrier. If you submit more participants than active workers in a small pool, the first workers can wait at the barrier while remaining tasks sit in the queue; there are then no workers left to run the rest of the participants and the group deadlocks. The same principle applies to Phaser if all parties are tasks waiting in the same under-sized pool.

### 9.1. When is CyclicBarrier appropriate?

- Fixed participant group.
- Every participant must reach the same point before the next phase starts.
- The barrier is reused across multiple rounds.
- You can clearly define how to handle a participant failing or missing the barrier.

If a participant is interrupted or times out and breaks the barrier, waiting threads can receive BrokenBarrierException. The application must decide whether to stop the whole group, create a new barrier, or recover the phase.

## 10. Multiple phases and dynamic participants: Phaser

Phaser fits when coordinating multiple phases where participants can register or deregister at runtime. It is more general than CyclicBarrier for dynamic group scenarios.

Common operations:

- `register()` adds a party.
- `arrive()` reports the party reached the current phase without waiting.
- `arriveAndAwaitAdvance()` reports arrival and waits for the remaining parties.
- `arriveAndDeregister()` reports arrival and leaves subsequent phases.
- `awaitAdvance(phase)` waits for the current phase to advance to a new phase.

```java
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.Phaser;

Phaser phaser = new Phaser(1); // party điều phối ban đầu
AtomicReference<RuntimeException> failure = new AtomicReference<>();

for (int i = 0; i < workerCount; i++) {
    phaser.register();
    executor.submit(() -> {
        try {
            loadPartition();
            phaser.arriveAndAwaitAdvance();

            transformPartition();
            phaser.arriveAndAwaitAdvance();
        } catch (RuntimeException e) {
            failure.compareAndSet(null, e);
        } finally {
            phaser.arriveAndDeregister();
        }
    });
}

phaser.arriveAndAwaitAdvance(); // điều phối chờ pha load hoàn tất
phaser.arriveAndAwaitAdvance(); // điều phối chờ pha transform hoàn tất
phaser.arriveAndDeregister();
if (failure.get() != null) {
    handleFailure(failure.get());
}
```

The example illustrates party registration. Workers record runtime errors and deregister in `finally` so they do not keep the phase waiting forever; the coordinator checks for failures after phases finish and avoids using incomplete results. Real applications must clearly define which errors abort the whole workflow and which allow continuation.

### 10.1. Choosing Barrier or Phaser?

| Need | Choice |
| --- | --- |
| Fixed participants, repeating barrier | CyclicBarrier |
| Participants changing over time | Phaser |
| Waiting once for N completion signals | CountDownLatch |
| One task depending on another task's result | CompletableFuture |

Do not choose Phaser simply because it has more methods. If the group is fixed and has only one repeating synchronization point, CyclicBarrier is usually easier to understand.

## 11. Producer-consumer: BlockingQueue

When one group of tasks produces data and another processes it, BlockingQueue both transfers data and coordinates waiting:

- Consumers call `take()` and wait when the queue is empty.
- Producers call `put()` and wait when a bounded queue is full.
- Data is handed off via the queue under a thread-safe protocol.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Job> queue = new ArrayBlockingQueue<>(100);

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        Job job = createJob();
        queue.put(job);
    }
    return null;
});

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        Job job = queue.take();
        process(job);
    }
    return null;
});
```

This example is a skeletal illustration; real producer/consumer lifecycles need an explicit stop convention, such as a poison pill, a shutdown flag combined with interruption, or a pipeline lifecycle API. Do not leave consumers waiting forever when producers have stopped without a termination signal.

### 11.1. Why is a bounded queue useful?

A finite-capacity queue creates backpressure: when consumers process slowly, producers are blocked or must handle being unable to add more items. This prevents unbounded accumulation of jobs in memory.

Choose ArrayBlockingQueue when you need an array-backed bounded queue with fixed capacity; LinkedBlockingQueue when you need a linked queue with configurable capacity; SynchronousQueue when you need direct handoff without storing elements. Choose based on semantics and workload rather than assuming one implementation is always fastest.

## 12. Limiting concurrent resources: Semaphore

Semaphore manages permit counts. A task must take a permit before using the resource and return it after finishing. This expresses a concurrency limit, such as allowing at most 10 requests to call a service or at most 4 tasks to access a device.

```java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(4);

void accessResource() throws InterruptedException {
    permits.acquire();
    try {
        useLimitedResource();
    } finally {
        permits.release();
    }
}
```

If you do not want to wait, use `tryAcquire()`. If waiting only up to a deadline, use `tryAcquire(timeout, unit)`. Always return the permit in `finally` after acquiring succeeds.

Semaphore differs from a lock:

- Semaphore can issue multiple permits simultaneously.
- Permits have no thread ownership; one thread can release a permit acquired by another thread if the application protocol permits.
- Locks protect an exclusive state region; Semaphore primarily limits concurrent activities or granted resources.

Do not use Semaphore to protect multi-field invariants without an additional synchronization protocol.

## 13. Protecting shared state: synchronized and Lock

If tasks must update a shared invariant, you need mutual exclusion or a suitable atomic state. `synchronized` is often enough for short critical sections:

```java
public synchronized void update() {
    // Đọc và cập nhật nhóm trường phải nhất quán.
}
```

Use ReentrantLock when you need try-lock, timeouts, interruption, or multiple Conditions:

```java
import java.util.concurrent.TimeUnit;

if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    return;
}
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

A lock is not a tool for waiting on task results or replacing a queue. It protects state and establishes visibility between critical sections on the same lock.

## 14. Timeout, cancellation, and interruption

A well-coordinated workflow must define not only when it succeeds, but also how it terminates when tasks are slow, fail, or are cancelled.

### 14.1. Timeout does not mean task cancellation

- `Future.get(timeout, unit)` bounds how long the caller waits.
- `CountDownLatch.await(timeout, unit)` bounds how long to wait for the latch.
- `Semaphore.tryAcquire(timeout, unit)` bounds how long to wait for a permit.
- `Condition.await(timeout, unit)` or `awaitNanos` bounds how long to wait for a predicate.
- `CompletableFuture.orTimeout` completes the future with a timeout exception after the deadline; it does not guarantee the background task actually stops.

After a timeout, decide whether to cancel the task, return a fallback result, retry, or report failure. Do not assume timeout automatically stops all computation.

### 14.2. Cancellation is a cooperative request

`Future.cancel(true)` requests interrupting the executing thread if the task is already running. The task must check interrupts or call blocking APIs that respond to interruption. If code ignores interruption, it can keep running after the caller receives the cancel result.

Do not swallow InterruptedException. If the exception cannot be propagated, restore the interrupt flag:

```java
import java.util.concurrent.BlockingQueue;

try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

### 14.3. Shutting down the executor with proper lifecycle

Once no more tasks will be submitted, call `shutdown()` to reject new tasks while letting accepted tasks finish. Use `awaitTermination` to wait within a deadline; if stronger stopping is needed, call `shutdownNow()` and handle the returned unstarted tasks.

Do not create a new executor for each short-lived task. An executor should have a clear lifecycle, bounded resources, and be closed at its owning layer.

## 15. Memory consistency between tasks

Concurrency primitives do more than coordinate execution timing; they also define data publication relationships:

- Actions prior to submitting a task to an ExecutorService happen before actions of that task.
- Actions inside a task happen before the caller successfully retrieves the result via `Future.get()`.
- Actions prior to `CountDownLatch.countDown()` happen before actions following another thread's successful `await()` on that latch.
- Actions prior to a task placing an object into a concurrent collection happen before actions after another thread accesses or removes that object under the collection's memory consistency contract.
- Locks have unlock/lock relationships on the same lock; semaphores, barriers, and phasers also have memory consistency effects specified by their APIs.

These guarantees apply only when following the API contract properly. You cannot replace synchronization with a plain flag variable and assume all threads will see updates in time.

## 16. Anti-patterns in task coordination

| Anti-pattern | Why it is problematic | Better approach |
| --- | --- | --- |
| Calling Future.get() sequentially in submission order when earliest results matter | A slow first task blocks processing already-completed results | Use CompletionService |
| Using CountDownLatch for multiple loop rounds | Latch opens only once and cannot reset | Use CyclicBarrier or Phaser |
| Using CyclicBarrier when participant count changes | Barrier requires fixed party count | Use Phaser |
| Using Semaphore as a lock protecting multiple fields | Permits alone do not enforce invariants/visibility across all paths under wrong protocols | Use a shared lock or immutable atomic state |
| Using an unbounded queue for high-rate producer pipelines | Memory can grow without bound | Use a bounded queue and backpressure policy |
| Waiting on a Future inside the same exhausted pool | Can deadlock when all workers wait for unscheduled tasks | Avoid blocking dependencies in the same pool or separate executors |
| Ignoring Future exceptions | Workflow may treat failed tasks as successful | Read results and handle ExecutionException |
| Assuming cancel(true) stops tasks immediately | Interrupt is a cooperative request | Design tasks to respond to interruption |
| Letting a worker skip the barrier while others wait | Whole group can stall or break the barrier | Define timeout, failure policy, and cleanup |
| Calling slow I/O inside a critical section | Increases contention and risks deadlock | Keep locked regions short; run I/O outside locks |
| Using the common pool for all blocking tasks | Can exhaust the shared pool | Choose an executor suited to the workload |

## 17. Practical selection workflow

When designing a workflow, follow these steps:

1. **List tasks:** inputs, outputs, runtime, required resources.
2. **Map dependencies:** which tasks are independent, which need another task's output.
3. **Identify convergence points:** do you need all results, the first result, or results in completion order.
4. **Identify waiting groups:** fixed or dynamic group, one-time or multi-phase.
5. **Identify bounded resources:** database connections, API quotas, file handles, devices, or workers.
6. **Define failure and stopping:** timeouts, interruption, cancellation, retries, and cleanup.
7. **Choose the smallest primitive expressing the relationship:** do not use a barrier if you only need a Future; do not use a lock to pass data if BlockingQueue expresses it more clearly.
8. **Verify memory visibility and invariants:** all shared data must be published via appropriate synchronization APIs.

### 17.1. Example: choosing utilities for an aggregation API

An endpoint needs to call three independent services and combine the response:

- Use ExecutorService or `CompletableFuture.supplyAsync` to run the three calls.
- Use `CompletableFuture.allOf` and `thenApply` to assemble the result once all three complete.
- Set timeouts on individual calls or the workflow; decide which branches are mandatory and which can fall back.
- Use an executor suited for blocking I/O; do not run long-blocking callbacks on the common pool.
- When the workflow expires, request cancellation of still-running tasks and ensure HTTP/database clients have their own timeouts.

If the endpoint only needs the first successful replica result, use CompletionService or a future-race model with a clear failure policy, cancelling remaining work once a valid result is obtained.

## 18. Self-check exercises

### Exercise 1: Independent tasks

Three tasks do not depend on one another and the caller needs each task's result. Which tool should you start with?

**Answer:** ExecutorService combined with Callable and Future. If results should be processed in completion order, use CompletionService.

### Exercise 2: One-time wait

A coordinator thread must wait once for 5 workers to finish. What should be used?

**Answer:** `CountDownLatch(5)`, each worker calling `countDown()` in `finally`, and the coordinator calling `await()` or `await(timeout, unit)`.

### Exercise 3: Multi-round synchronization

Four workers must finish phase 1 before starting phase 2, repeating for three rounds. Fixed group. What to choose?

**Answer:** `CyclicBarrier(4)`. If participant count changes dynamically, consider Phaser.

### Exercise 4: Dependency chain

Task B needs data returned by A, and task C needs B's result. You do not want to block the calling thread with `get()`. What to choose?

**Answer:** `CompletableFuture` with `thenCompose` to chain asynchronous steps.

### Exercise 5: First completed result

Query three replicas and process whichever replica responds first. What to choose?

**Answer:** `ExecutorCompletionService` to retrieve Futures in completion order. If only the first *success* is acceptable, ignore failures and cancel remaining queries once a valid result arrives.

### Exercise 6: Limiting access

A service allows at most 8 concurrent calling tasks. What to choose?

**Answer:** `Semaphore(8)`, acquiring before the call and releasing in `finally`. You can use `tryAcquire` or a timeout to reject early.

### Exercise 7: Data pipeline

A producer generates jobs faster than consumers process them. You want to bound queued jobs in RAM. What to choose?

**Answer:** A `BlockingQueue` with finite capacity. Producers use `put` or timed `offer` to create backpressure.

### Exercise 8: Hung task

A caller calls `Future.get(1, SECONDS)` and receives `TimeoutException`. Has the background task definitely stopped?

**Answer:** Not yet. Timeout only ends the caller's wait. Decide whether to call `cancel(true)` and design tasks to respond to interruption; I/O calls need their own timeouts.

### Exercise 9: Choosing CountDownLatch or CyclicBarrier

An event happens only once and opens a gate for multiple workers. What to use?

**Answer:** `CountDownLatch(1)`. A latch opens one way and is not reusable; a barrier fits when a group must converge across repeated rounds.

### Exercise 10: Coordination or data protection?

A group of workers updates two fields that must remain consistent. Does `CountDownLatch` protect that invariant?

**Answer:** No. A latch only coordinates waiting/signal counting. Use `synchronized`, `Lock`, or immutable state inside `AtomicReference` to protect invariants; you can combine a latch if the workflow also needs to wait for completion.

## 19. Reference documentation

- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): task execution, submit, invokeAll, and lifecycle.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker configuration, bounded queues, and rejection policies.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): retrieving results, timeouts, and cancellation.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): dependency chains and asynchronous stage coordination.
- [Java SE 25 API — CompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionService.html): retrieving tasks in completion order.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): one-time completion event coordination.
- [Java SE 25 API — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): fixed-group synchronization across rounds.
- [Java SE 25 API — Phaser](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Phaser.html): multi-phase synchronization with dynamic participants.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting concurrent permits/tasks.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): producer-consumer coordination.

**Takeaway:** Choose tools based on task relationships: Future for individual task results, CompletableFuture for asynchronous dependencies, CompletionService for completion order, CountDownLatch for a one-time event, CyclicBarrier/Phaser for phase-based synchronization, BlockingQueue for data streams, and Semaphore for resource limits. Executors manage execution; coordination primitives manage progress conditions.
