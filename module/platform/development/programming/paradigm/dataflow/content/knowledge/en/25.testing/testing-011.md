# Testing Completion, Cancellation, Resource Closing, and Deadlocks

A dataflow pipeline is truly reliable only when it terminates cleanly across success, failure, cancellation, and shutdown. Testing only the happy path is insufficient: a stage may complete while downstream still has work; a future may be cancelled while a background task keeps running; a publisher may close before callbacks have been dispatched; an executor may shut down before continuations are submitted; and a worker may block waiting for another task in the same pool, stalling the entire graph.

In dataflows, nodes are connected by dependencies. Lifecycle tests must therefore verify **node terminal states**, **how cancellation propagates across the graph**, **resource closing order**, and **task progress guarantees**. Tests need finite timeouts, deterministic synchronization, and cleanup even when assertions fail.

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on testing completion, errors, cancellation, resource closing, and deadlocks in pipelines built with Java concurrency, `CompletableFuture`, `ExecutorService`, and Reactive Streams.

## 1. Lifecycle of a dataflow node

A node typically has conceptual states:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start
    Running --> Completed: all work succeeded
    Running --> Failed: unrecoverable error
    Running --> Cancelling: cancel requested
    Cancelling --> Cancelled: work stopped
    Cancelling --> Failed: cancellation cleanup failed
    Completed --> [*]
    Failed --> [*]
    Created --> Cancelled: cancelled before start
    Cancelled --> [*]
```

The three common terminal states are `Completed`, `Failed`, and `Cancelled`. A node should never emit multiple terminal signals or continue emitting outputs after terminating.

### Completion is a contract

When a node reports completion, define exactly what has completed:

- Were all inputs received or only the current input?
- Have all child tasks finished?
- Have all I/O requests received responses?
- Were outputs merely handed downstream or committed by the sink?
- Have state/checkpoints finished writing?
- Have required callbacks and cleanup finished?

A completed `CompletableFuture` proves only that the stage it represents finished per that stage's contract. If a stage only enqueues a request and returns, the future may complete before the request is actually processed.

### Terminal signals must occur exactly once

For a node, verify:

1. Success leads to a single completion.
2. An unrecoverable error leads to a single failure.
3. Accepted cancellation leads to a cancelled state per contract.
4. No further outputs emit after the terminal signal.
5. Cleanup runs exactly once, even if an error happens during cleanup.

If multiple threads can race to terminate a node, protect terminal state with atomic state transitions, locks, or runtime serialization.

## 2. Distinguishing completion, failure, and cancellation

These three outcomes carry distinct meanings:

| Outcome | Meaning | Behavior to verify |
| --- | --- | --- |
| `Completed` | Contracted work succeeded | Full output emitted, resources released |
| `Failed` | Work could not complete successfully | Error routed to the right branch, cleanup still runs |
| `Cancelled` | Stop requested and acknowledged per cancellation contract | No new work accepted, background tasks stopped or tracked |

Cancellation is not synonymous with business failure. A withdrawn user request can cancel normally; invalid data may be a failure or a rejected record depending on the contract.

### Minimal test matrix

| Scenario | Expected state | Key assertions |
| --- | --- | --- |
| Valid input | `Completed` | Right and complete outputs |
| No input | Empty completion or waits per contract | Never hangs past deadline |
| Transformation throws | `Failed` or record rejected | Error classified properly |
| Dependency timeout | Failed/retried/exhausted per policy | Never leaks permits forever |
| Cancel before run | `Cancelled` | Task body never starts if cancelled prior to admission |
| Cancel while running | `Cancelled` or cancel-requested per API | Task stops cooperatively and releases resources |
| Cancel after completion | `Completed` preserved | Never flips terminal state |
| Close with remaining items | Drain then terminate or abort per contract | Accepted outputs are never silently lost |
| Shutdown with pending continuations | Drain or controlled rejection | No continuations dropped unobserved |

Do not impose the exact same outcome across all runtimes. Document the node/publisher contract before writing assertions.

## 3. Testing `CompletableFuture` completion and errors

`CompletableFuture` is convenient for testing inter-stage dependencies. Tests can manually complete each future rather than relying on wall-clock timing.

### Testing dependency order

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> result =
    source.thenApply(value -> value.trim().toUpperCase(Locale.ROOT));

assertFalse(result.isDone());

source.complete("  event-a  ");

assertEquals("EVENT-A", result.get(1, TimeUnit.SECONDS));
```

This test verifies downstream does not finish before upstream and computes the result once upstream finishes.

### Testing failure propagation

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> result =
    source.thenApply(String::length);

source.completeExceptionally(new IllegalStateException("source failed"));

ExecutionException error = assertThrows(
    ExecutionException.class,
    () -> result.get(1, TimeUnit.SECONDS)
);

assertInstanceOf(IllegalStateException.class, error.getCause());
```

`get()` wraps errors in `ExecutionException`; `join()` typically wraps them in `CompletionException`. Tests should check the underlying cause without coupling unnecessarily to wrapper details if an API offers multiple observation paths.

### `whenComplete` vs. `handle`

- `whenComplete` observes results/errors and generally preserves the original outcome unless the callback throws.
- `handle` transforms either success or failure into a new result.
- `exceptionally` supplies a fallback value when a stage fails.

Tests for cleanup in `whenComplete` must verify cleanup runs on both success and failure. If the cleanup callback throws, dependent stages can fail; clarify whether that is intended or should be caught separately.

## 4. Testing graph completion, not just one future

A graph may have multiple parallel branches. An aggregator node may complete only after all mandatory dependencies reach suitable terminal states.

```mermaid
flowchart LR
    S["Source"] --> A["Branch A"]
    S --> B["Branch B"]
    A --> J["Join"]
    B --> J
    J --> O["Output"]
```

### Testing a join waits for all branches

```java
CompletableFuture<String> left = new CompletableFuture<>();
CompletableFuture<Integer> right = new CompletableFuture<>();

CompletableFuture<String> joined =
    left.thenCombine(right, (name, count) -> name + ":" + count);

left.complete("orders");
assertFalse(joined.isDone());

right.complete(3);
assertEquals("orders:3", joined.get(1, TimeUnit.SECONDS));
```

### Graph cases to test

- One branch completes early while another is slow;
- One branch fails—do remaining branches cancel or drain?
- One branch cancels—does the join fail/cancel or fall back?
- Two branches complete nearly simultaneously;
- An optional branch must not block completion;
- One branch emits multiple items—downstream completes only after that branch's terminal signal.

For fan-out graphs, state the cancellation policy explicitly: does cancelling one subscriber stop the global publisher or only that branch? Never assume every implementation propagates cancellation identically.

## 5. Testing `CompletableFuture` cancellation

`CompletableFuture.cancel(true)` finishes the future in a cancelled state, yet does not guarantee interrupting or stopping background computations backing it. Therefore, separate tests for:

1. Does the future transition to cancelled?
2. Does the background task actually stop?
3. Are resources/permits released?
4. Does downstream stop receiving outputs?

### Cancellation does not equal interruption

```java
CompletableFuture<Void> future = CompletableFuture.runAsync(
    () -> blockingOperation(),
    executor
);

future.cancel(true);
```

This snippet does not prove `blockingOperation()` stopped. When interrupt control is needed, retain the `Future<?>` from `ExecutorService.submit`, use the client's cancellation API, or implement a dedicated cancellation token.

### Testing cooperative interruption

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch started = new CountDownLatch(1);
CountDownLatch stopped = new CountDownLatch(1);

try {
    Future<?> task = executor.submit(() -> {
        started.countDown();
        try {
            new CountDownLatch(1).await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            stopped.countDown();
        }
    });

    assertTrue(started.await(1, TimeUnit.SECONDS));
    assertTrue(task.cancel(true));
    assertTrue(stopped.await(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
}
```

The test uses latches to observe when the task started and ran cleanup. It avoids `sleep` to guess scheduler progress.

### Cancellation before task start

Hold a worker with a latch, enqueue a second task, and cancel the second task before the worker picks it up. Verify the second task's body never executes and cleanup/admission counters update accurately.

### Cancellation after completion

If a future has already completed, `cancel` must not flip the result to cancelled. Tests must verify state transitions and that side effects commit only once.

## 6. Cancellation must propagate by dependency contract

In a graph, cancellation can come from the caller, a timeout, an upstream failure, or shutdown. Nodes must decide to:

- Stop accepting new inputs;
- Stop submitting child tasks;
- Cancel upstream subscriptions if owned;
- Cancel I/O requests if supported by the client;
- Interrupt blocking tasks if cooperative;
- Wait for running tasks to finish or hit a shutdown deadline;
- Emit no new outputs after terminal cancellation;
- Release state, permits, and resources.

### Not all cancellation propagates automatically

`CompletableFuture` cancellation does not automatically cancel upstream stages. A `CompletionStage` may merely view a computation, and cancelling a dependent stage does not necessarily halt the source stage. Reactive Streams requires subscribers to call `Subscription.cancel()` to stop publisher emissions on that subscription; adapters must still forward this signal upstream if supported.

### Testing cancellation propagation

Build a fake upstream recording `cancel`:

```java
final class RecordingSubscription implements Flow.Subscription {
    final AtomicBoolean cancelled = new AtomicBoolean();

    @Override
    public void request(long n) {
        if (n <= 0) {
            throw new IllegalArgumentException("n must be positive");
        }
    }

    @Override
    public void cancel() {
        cancelled.set(true);
    }
}
```

When downstream cancels, assert the upstream subscription received `cancel` if the operator promises propagation. If the operator cancels only an internal branch, verify upstream keeps serving other branches.

## 7. Testing resource closing and ownership

Resources in dataflows include:

- `ExecutorService` and schedulers;
- `SubmissionPublisher`/subscriptions;
- HTTP clients and database connections/pools;
- Files, sockets, channels, and streams;
- State backends, checkpoint handles, and temporary storage;
- Buffers/direct memory and native resources;
- Transactions, locks, or leases.

Every resource needs a clear owner. Components borrowing a resource must never close resources owned by another component.

### Testing `AutoCloseable`

```java
AtomicInteger closeCount = new AtomicInteger();
AutoCloseable resource = closeCount::incrementAndGet;

try (resource) {
    // Use the resource.
}

assertEquals(1, closeCount.get());
```

For real resources, use fakes/spies to record close counts and close order. Confirm `close` runs even when processing throws exceptions.

### Closing in dependency order

Consider a pipeline with a source, publisher, subscriber callbacks using an HTTP client, and an executor:

1. Stop the source so no new events arrive.
2. Close the publisher to emit terminal signals and drain per contract.
3. Wait for subscribers to finish processing already-received work.
4. Shut down executors dispatching callbacks.
5. Close the HTTP client once callbacks no longer use it.
6. Close state/storage last after checkpoints/commits finish.

Exact order depends on the dependency graph. Closing producers before consumers usually aids draining; prematurely closing resources consumers still use causes race errors.

## 8. Testing resource closing order

Use a thread-safe recorder to verify close order:

```java
List<String> closed = new CopyOnWriteArrayList<>();

AutoCloseable source = () -> closed.add("source");
AutoCloseable publisher = () -> closed.add("publisher");
AutoCloseable client = () -> closed.add("client");

source.close();
publisher.close();
client.close();

assertEquals(
    List.of("source", "publisher", "client"),
    closed
);
```

This is a minimal illustration. Real tests should invoke the production lifecycle manager instead of manually repeating the same close sequence in the test; repeating implementation logic in a test only confirms the implementation's own bugs.

### Close idempotency

Some resources allow calling `close` multiple times; others throw or behave undefinedly on a second close. Wrapper/runtime contracts must clarify whether `close` is idempotent.

Test:

- Calling `close` once and verifying closure;
- Calling `close` a second time if contracted idempotent, confirming zero duplicate side effects;
- Calling `close` concurrently from two threads if permitted by the API;
- Calling `close` while an operation is active;
- Calling `close` after failure and after cancellation.

Underlying resources need not all be idempotent; wrappers can guard with atomic state.

## 9. Graceful shutdown and `shutdownNow`

`ExecutorService.shutdown()` stops accepting new tasks while letting submitted tasks finish. `shutdownNow()` requests termination, typically interrupts workers, and returns unstarted queued tasks; it cannot force-stop code that ignores interrupts.

### Shutdown lifecycle

```mermaid
flowchart TD
    A["Stop source / admission"] --> B["Stop scheduling retries"]
    B --> C["Close publisher / signal terminal"]
    C --> D["Drain in-flight stages"]
    D --> E["Shutdown executors"]
    E --> F{"Terminated before deadline?"}
    F -->|Yes| G["Close dependent clients/state"]
    F -->|No| H["shutdownNow / cancel"]
    H --> I["Wait bounded cleanup"]
    I --> G
```

### Testing graceful shutdown

1. Submit a task with a started latch.
2. Call `shutdown`.
3. Verify already-admitted tasks still finish.
4. Verify submitting new tasks is rejected.
5. Wait on `awaitTermination` with a timeout.

### Testing `shutdownNow`

Hold a running task with a latch, call `shutdownNow`, and verify the task receives an interrupt and exits if cooperatively designed. Verify queued unstarted tasks are returned or never run.

### Never wait indefinitely in tests

Every `awaitTermination`, `Future.get`, and `CountDownLatch.await` in tests must have a timeout. On timeout, print useful diagnostics and clean up executors inside `finally`.

## 10. Testing `SubmissionPublisher` close

`SubmissionPublisher.close()` closes normally; subscribers receive `onComplete` per dispatch lifecycle. `closeExceptionally(error)` terminates the stream with an error. Callbacks may run asynchronously, so returning from `close` does not prove callbacks have completed.

### Testing completion with latches

This snippet forms the body of a test fixture; `executor` is created beforehand, `consume(item)` is the test handler, and `AtomicReference`/`CountDownLatch` are declared in the test.

```java
SubmissionPublisher<Integer> publisher =
    new SubmissionPublisher<>(executor, 8);
CountDownLatch completed = new CountDownLatch(1);
CountDownLatch failed = new CountDownLatch(1);
AtomicReference<Throwable> callbackError = new AtomicReference<>();

publisher.subscribe(new Flow.Subscriber<>() {
    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        subscription.request(Long.MAX_VALUE);
    }

    @Override
    public void onNext(Integer item) {
        consume(item);
    }

    @Override
    public void onError(Throwable error) {
        callbackError.set(error);
        failed.countDown();
    }

    @Override
    public void onComplete() {
        completed.countDown();
    }
});

publisher.submit(1);
publisher.submit(2);
publisher.close();

assertTrue(completed.await(1, TimeUnit.SECONDS));
assertTrue(publisher.awaitTermination(1, TimeUnit.SECONDS));
assertNull(callbackError.get());
assertEquals(1L, failed.getCount());
```

This is a test snippet. The executor must be shut down in `finally` after the publisher finishes. Never throw assertions directly from async callbacks, as those may only hit the publisher's exception handler instead of failing the test thread.

### Testing `closeExceptionally`

Build a subscriber capturing `onError` with `AtomicReference<Throwable>` and `CountDownLatch`. Call `closeExceptionally(cause)`, await the latch, verify `cause` per contract, and verify the publisher terminated. Never use `Thread.sleep` to wait for callbacks.

### Subscribers offloading work

If `onNext` only submits items to another executor and returns, `onComplete` may arrive while the private work queue still holds items. Subscribers must track in-flight counts and signal internal business completion only after child tasks drain. Tests must distinguish publisher termination from full business work commit.

## 11. Deadlock and starvation patterns in dataflows

Deadlocks occur when tasks wait on each other in a cycle so none can progress. Starvation occurs when a task repeatedly fails to obtain a needed thread or resource. Both can happen even when a graph has no explicit data cycle.

| Pattern | Cause | Symptom |
| --- | --- | --- |
| Cyclic dependency | Node A waits on B, B waits on A | Non-terminal futures, zero ready nodes |
| Thread-starvation deadlock | Pool worker blocks waiting on a task needing the same pool | Pool fully active, queued tasks, zero idle workers |
| Lock-order deadlock | Two threads acquire locks in opposite orders | Thread dumps show monitor/synchronizer cycle |
| Resource-pool exhaustion | Tasks hold connections/permits while waiting on tasks needing the same pool | Rising pending connections, workers waiting on resources |
| Event-loop blocking | Callbacks block dispatch/IO threads | Entire event loop or subscriber stalls |
| Callback-under-lock | Completing a future while holding a lock; inline callbacks take another lock | Lock contention or hidden lock cycles |

### Thread-starvation deadlock with `ExecutorService`

A single-worker pool executes a parent task that submits a child task to the same pool and blocks on `get()` indefinitely. The child waits in the queue while the sole worker blocks on the child:

```mermaid
flowchart TD
    W["Only worker"] -->|runs| P["Parent task"]
    P -->|submits| Q["Child task in queue"]
    P -->|blocks on get| P
    Q -.->|needs worker| W
```

No worker is free to run the child. In an N-worker pool, the same deadlock happens when N parent tasks occupy all workers and wait on N child tasks in that pool.

### Dependency cycles in graphs

If A needs B's output, B needs C's, and C needs A's, the graph has no topological order to run. If a domain genuinely requires feedback/iteration, define iteration boundaries, convergence conditions, and iteration caps; futures cannot wait on one another indefinitely.

### Resource deadlocks

Another example: every worker holds a pool connection while waiting on a child task that also needs a connection. With zero free slots, child tasks cannot run and parents never release connections. Avoid holding resources while awaiting dependencies needing the same resource, or enforce consistent bounds/concurrency and acquisition orders.

## 12. Testing thread-starvation with timeouts

Never create an infinite deadlock in unit tests. Use a short timeout to show the child cannot run while the parent occupies the sole worker, then verify the child runs once the parent exits.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Future<Integer>> parent = executor.submit(() -> {
        Future<Integer> child = executor.submit(() -> 42);
        try {
            child.get(100, TimeUnit.MILLISECONDS);
            throw new AssertionError("child should still be queued");
        } catch (TimeoutException expected) {
            return child;
        }
    });

    Future<Integer> child = parent.get(1, TimeUnit.SECONDS);
    assertEquals(42, child.get(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
}
```

This test never hangs threads forever. It verifies the parent holds the worker so the child cannot run within the wait window; once the parent yields the worker, the child progresses.

### Production fixes

- Use async composition instead of blocking with `get()`/`join()` inside workers;
- Use dedicated executors for child tasks where justified and capacity-managed;
- Never hold locks/connections/permits while awaiting dependencies needing the same resource;
- Bound fan-out and in-flight tasks;
- Keep graphs acyclic outside explicit iteration protocols.

Splitting pools reduces some starvation cases, yet does not fix dependency cycles or resource deadlocks. Bounded queues and pending-request limits remain necessary.

## 13. Testing lock ordering and callback reentrancy

Lock-order deadlocks occur when two code paths acquire the same locks in reverse order:

```text
Thread A: lock(account) -> lock(inventory)
Thread B: lock(inventory) -> lock(account)
```

Mitigate this by standardizing global lock ordering, keeping critical sections short, and never invoking callbacks/user code while holding locks.

### Completing futures while holding locks

Non-`Async` continuations can run inline on the thread completing the future. Calling `complete()` inside a `synchronized` block can run callbacks inline while the lock remains held.

```java
synchronized (lock) {
    state = State.COMPLETED;
    result.complete(value); // May run dependent callbacks inline.
}
```

If callbacks try to acquire another lock or re-enter the component, lock-order inversions/reentrancy can occur. Update state inside the lock and complete the future after exiting the critical section.

### Testing with timeouts instead of infinite lock cycles

- Use `tryLock(timeout, unit)` in code acquiring multiple locks;
- Enforce lock order via a helper with fixed conventions;
- Use `CountDownLatch` to control contention order in tests;
- On timeout, capture thread dumps before cleanup;
- Never leave non-daemon threads stuck and hanging the test suite.

## 14. Synchronizing concurrent tests without `sleep`

`Thread.sleep()` merely pauses a thread; it proves neither that a task started, a callback ran, nor a race occurred. Use synchronization primitives matching the condition under test:

| Primitive | Use when |
| --- | --- |
| `CountDownLatch` | Waiting for one or more events to occur |
| `CyclicBarrier` | Multiple workers must arrive together before proceeding |
| `Phaser` | Participant counts change across multiple phases |
| `CompletableFuture` | Test explicitly opens gates and composes async results |
| `Semaphore` | Controlling concurrent workers or creating wait points |
| `BlockingQueue` | Exchanging data/signals between producers and consumers in tests |

### Reproducible race tests

1. Use latches to hold two workers right before a critical section.
2. Once both are ready, open a shared latch.
3. Wait for both to finish via futures/latches with timeouts.
4. Assert invariants afterward.
5. Repeat for multiple rounds if stress-testing, with deadlines and cleanup on every round.

Do not assert a specific thread order if the contract requires only partial ordering or right final outputs.

### Test-wide and per-wait timeouts

JUnit 5 provides `@Timeout` to bound a whole test. Additionally, every `Future.get`, `CountDownLatch.await`, and `awaitTermination` should have its own timeout to pinpoint exactly where progress stalled.

`assertTimeout` runs code on the current thread and checks elapsed time after return. `assertTimeoutPreemptively` runs in another thread and may interrupt on expiry; it can alter `ThreadLocal`/context and cannot force-stop uncooperative code. Choose based on test semantics rather than using preemptive timeouts as resource cancellation.

## 15. JUnit 5 example: safe lifecycle and deadlock tests

The test class below illustrates core assertions. JUnit and Java concurrency imports reside in the same test file; swap in real pipeline APIs when integrating.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class DataflowLifecycleTest {
    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void dependentStageCompletesOnlyAfterBothInputs() throws Exception {
        CompletableFuture<String> left = new CompletableFuture<>();
        CompletableFuture<Integer> right = new CompletableFuture<>();
        CompletableFuture<String> joined =
            left.thenCombine(right, (name, count) -> name + ":" + count);

        left.complete("orders");
        assertFalse(joined.isDone());

        right.complete(3);
        assertEquals("orders:3", joined.get(1, TimeUnit.SECONDS));
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void cancellationInterruptsCooperativeExecutorTask() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch stopped = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    stopped.countDown();
                }
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(stopped.await(1, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
        }
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void closeResourceExactlyOnce() throws Exception {
        AtomicInteger closeCount = new AtomicInteger();
        AutoCloseable resource = closeCount::incrementAndGet;

        try (resource) {
            // Exercise the resource.
        }

        assertEquals(1, closeCount.get());
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void singleWorkerParentDoesNotWaitForeverForChild() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Future<Integer>> parent = executor.submit(() -> {
                Future<Integer> child = executor.submit(() -> 42);
                assertThrows(
                    TimeoutException.class,
                    () -> child.get(100, TimeUnit.MILLISECONDS)
                );
                return child;
            });

            Future<Integer> child = parent.get(1, TimeUnit.SECONDS);
            assertEquals(42, child.get(1, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
        }
    }
}
```

These are standalone primitive-level tests. Production tests must invoke the real lifecycle manager/operators and verify graph outputs, terminal signals, side effects, permits, and resource counters.

## 16. Detecting deadlocks in the JVM

Unit tests can catch starvation via timeouts, while production incidents need diagnostic tools.

### `ThreadMXBean`

The JVM provides `ThreadMXBean` to detect thread deadlocks involving monitors and ownable synchronizers:

```java
ThreadMXBean threadMXBean =
    ManagementFactory.getThreadMXBean();

long[] deadlockedThreadIds =
    threadMXBean.findDeadlockedThreads();

if (deadlockedThreadIds != null) {
    ThreadInfo[] infos =
        threadMXBean.getThreadInfo(deadlockedThreadIds, true, true);
    for (ThreadInfo info : infos) {
        if (info != null) {
            logger.error("Deadlocked thread: {}", info);
        }
    }
}
```

This is a diagnostic snippet; import `java.lang.management.*`. `findDeadlockedThreads()` does not detect every application-level starvation or dependency cycle. A future waiting forever without a lock cycle may not be reported as a JVM deadlock.

### Thread dumps

When a pipeline stops progressing:

- Capture thread dumps with `jcmd PID Thread.print` or `jstack PID`;
- Look for workers in `WAITING`/`BLOCKED` with stack frames in `Future.get`, `CompletableFuture.join`, `LockSupport.park`, or JDBC/HTTP clients;
- Inspect pool size, active count, queue size, and running tasks;
- Match waiting threads against the executors/resources their awaited tasks need;
- Check whether the same locks appear in reverse order across multiple stacks.

One thread dump is a single snapshot. When suspecting starvation, capture multiple snapshots spaced briefly apart and compare stacks/queue metrics to see if threads are making progress.

### Diagnostic metrics

- Executor active count, pool size, queue size, and rejections;
- Task queue wait and execution duration;
- Pending futures per operator;
- In-flight requests and semaphore permits;
- Connection pool active/pending counts;
- Subscriber demand, lag, and callback duration;
- Cancelled tasks, timeouts, and cleanup durations.

Never log just "pipeline stuck." Log node, task ID/correlation ID, executor, dependency, and wait start time.

## 17. Testing terminal signals and cleanup races

Races often arise when completion, cancellation, and failure happen close together.

### Races to simulate

| Race | Invariant to verify |
| --- | --- |
| Cancel concurrent with complete | Only one terminal state wins |
| Failure concurrent with cancel | Error/cancel follows precedence contract |
| Close concurrent with submit | Items are clearly accepted or rejected |
| Close concurrent with callback | Cleanup never runs before callbacks finish using resources |
| Timeout concurrent with response | Side effects never commit twice |
| Two branches both error | Graph emits one terminal failure and preserves needed suppressed errors |
| Two threads both call close | Resource is not closed repeatedly outside contract |

### Testing terminal states via atomic transitions

If an implementation uses `AtomicReference<State>`, tests should run multiple contenders attempting state transitions and verify only one terminal transition succeeds. Do not check only the final state; count terminal callback/cleanup invocations.

### Cleanup must run when assertions/tests fail

Wrap executors, publishers, and fake servers in `try/finally`, `try-with-resources`, or JUnit `@AfterEach`. If a test fails before opening a latch, cleanup must open gates or interrupt workers so the test suite never hangs.

## 18. Checklist for testing lifecycle and deadlocks

### Completion and errors

- [ ] Nodes emit at most one terminal signal.
- [ ] Joins wait for all mandatory dependencies.
- [ ] Failures propagate to the right downstream/error handler.
- [ ] Output emission and sink commit are clearly distinguished.
- [ ] Cleanup callbacks execute on both success and failure.

### Cancellation

- [ ] Tested cancelling before start, while running, and after completion.
- [ ] Future cancellation is distinguished from task interruption.
- [ ] Cancellation propagates per graph contract.
- [ ] Blocking tasks support cooperative interruption/client cancellation.
- [ ] Permits, queue slots, state, and connections are released.

### Resource closing

- [ ] Ownership of each resource is clearly defined.
- [ ] Sources stop admitting data before draining.
- [ ] Publisher terminal callbacks are awaited within deadlines.
- [ ] Executors shut down only after callbacks/continuations using them finish.
- [ ] Clients/state stores close after consumers no longer use them.
- [ ] Close idempotency and close failures are tested.

### Deadlocks and test reliability

- [ ] Workers never block waiting on tasks needing the same pool.
- [ ] No dependency cycles exist outside explicit iteration protocols.
- [ ] Lock order is standardized; callbacks never run under long-held locks.
- [ ] Connections/permits are never held while awaiting tasks needing the same resource.
- [ ] Every wait in tests has a timeout.
- [ ] Tests use latches/futures/barriers instead of `sleep`.
- [ ] Executors are always cleaned up even when tests fail.
- [ ] Thread dumps/metrics are available on timeouts or stalled pipelines.

## 19. Common testing pitfalls

| Pitfall | Why unreliable | Fix |
| --- | --- | --- |
| Using `sleep` to wait for callbacks | Does not prove callbacks ran | Use latches/futures |
| Calling `cancel` and immediately asserting task stopped | `cancel` may only signal a request | Wait for a stopped signal or client confirmation |
| Asserting only future cancelled | Misses leaked resources/background tasks | Assert cleanup, permits, and in-flight counts |
| Closing publisher then immediately shutting down executor | Terminal callbacks may not have run yet | Await publisher termination first |
| Testing only a single branch | Misses join/fan-out races | Test graphs with multiple branches and speeds |
| Using `Future.get` without timeout | Test suite can hang forever | Always set a deadline |
| Creating real infinite deadlocks in tests | Non-daemon threads can keep JVM alive | Simulate with bounded waits/`tryLock` |
| Duplicating production close order in tests | Can mirror the exact same bug | Invoke the real lifecycle manager |
| Asserting uncontracted thread ordering | Tests flake with scheduler changes | Assert partial orders/invariants |
| Skipping cleanup on assertion failure | Leaks threads/resources across tests | `finally`/`try-with-resources`/`@AfterEach` |
| Relying solely on `ThreadMXBean` | Misses future starvation lacking lock cycles | Combine thread dumps, executor, and graph metrics |

## 20. Self-check exercises

**Question 1.** A future completed while the sink is still writing data. What is wrong with the completion contract?

*Answer:* The future represents submitting/forwarding data rather than sink commit. Introduce another completion stage that completes only after the sink confirms persistence.

**Question 2.** Why doesn't `CompletableFuture.cancel(true)` prove a blocking background task stopped?

*Answer:* `CompletableFuture` cancellation does not guarantee interrupting background computations. Use an `ExecutorService` `Future`, a client cancellation API, or a cooperative token, and assert a stopped signal.

**Question 3.** A two-worker pool runs two parent tasks that both submit child tasks to the same pool and call `join`. What can happen?

*Answer:* Both workers are occupied by parents while children sit in the queue with no workers left to run them. This is a thread-starvation deadlock.

**Question 4.** When may an executor used by `SubmissionPublisher` be shut down?

*Answer:* After producers stop, the publisher closes, subscriber callbacks and child work drain/terminate—only then shut down the executor.

**Question 5.** Why should concurrent tests use `CountDownLatch` instead of `Thread.sleep`?

*Answer:* Latches synchronize on real events. Sleep merely delays execution and depends on machine/scheduler speed, creating flaky tests.

**Question 6.** `ThreadMXBean` reports no deadlock, yet the graph hangs. What should you inspect?

*Answer:* Thread starvation, future dependency cycles, executor queue/active counts, connection/permit exhaustion, and thread dumps. `ThreadMXBean` detects only JVM monitor/synchronizer deadlocks.

**Question 7.** Two threads concurrently call `close`. What must be tested?

*Answer:* Terminal transitions and cleanup run the exact number of times required by the contract; resources are not closed redundantly outside contract, and both callers receive consistent outcomes.

**Question 8.** A subscriber offloads `onNext` to another executor and returns. Does `onComplete` prove all events finished processing?

*Answer:* No. The subscriber must track its own in-flight work and signal business completion only after child tasks drain/commit.

## Takeaways

Testing dataflow lifecycles must cover completion, failures, cancellation, resource closing, and progress guarantees. Define terminal contracts for each node; test graph joins/fan-outs; distinguish future cancellation from actually stopping background work; and close resources in dependency order after halting admission and draining work.

Deadlocks do not come only from locks. Workers can block waiting on tasks in the same pool, futures can form dependency cycles, callbacks can run inline under held locks, and connection pools can exhaust. Use latches, futures, barriers, and finite timeouts to reproduce conditions, and collect thread dumps alongside executor/resource metrics to diagnose hangs. Every test must clean up on all branches so the test suite itself never hangs.
