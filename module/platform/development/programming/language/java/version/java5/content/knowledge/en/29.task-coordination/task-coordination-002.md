# CountDownLatch and One-Shot Completion Counters

`CountDownLatch` is a thread coordination utility in the `java.util.concurrent` package, introduced in Java 5. It holds a pre-initialized counter; each time a completed event calls `countDown()`, the counter decreases by one. Threads calling `await()` wait until the counter reaches 0.

This pattern fits when a thread needs to wait for a group of tasks to finish, multiple workers need to signal readiness before starting together, or an application must wait for several independent initialization steps. `CountDownLatch` is **one-shot**: once it reaches 0, all subsequent awaits pass through immediately and the latch cannot be reset for a new round of work.

What requires careful design is ensuring each logical event is counted only once. `CountDownLatch` does not identify which worker signaled; duplicate `countDown()` calls can drop the counter to 0 earlier than expected. Therefore, place the countdown in the `finally` block of each task or guard the completion signal with an atomic token when multiple termination paths may race.

## 1. How does CountDownLatch work?

When creating a latch, pass the number of events to wait for. This value must be non-negative:

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch latch = new CountDownLatch(3);
```

Passing a negative number throws `IllegalArgumentException`. If the count is 0, the latch is already open upon creation: all `await()` calls return immediately and subsequent `countDown()` calls do not change its state.

With an initial count of 3:

1. The waiting thread calls `latch.await()`.
2. Each worker completes one unit of work and calls `latch.countDown()`.
3. The counter decrements sequentially from 3 to 2, 1, and then 0.
4. Upon reaching 0, the waiting threads are awakened.
5. Calls to `await()` made after that point return immediately.

```text
                CountDownLatch(3)
                       |
             +---------+---------+
             |         |         |
           Worker A  Worker B  Worker C
             |         |         |
         countDown countDown countDown
             |         |         |
             v         v         v
                 3 -> 2 -> 1 -> 0
                               |
                               v
                         await() tiếp tục
```

`countDown()` does not wait and does not return a result. `await()` waits and can be interrupted. The latch only manages the signal and when waiting threads are released; it does not run tasks itself, collect results, or determine whether a task succeeded or failed.

## 2. Waiting for multiple workers to finish

A common case is splitting a batch into independent parts, running them on an executor, and having the coordinator thread wait for all workers:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class BatchCoordinator {
    public static void main(String[] args) {
        final int taskCount = 3;
        final CountDownLatch completed =
                new CountDownLatch(taskCount);
        ExecutorService pool = Executors.newFixedThreadPool(taskCount);

        for (int i = 0; i < taskCount; i++) {
            final int taskId = i;
            pool.execute(new Runnable() {
                public void run() {
                    try {
                        processPartition(taskId);
                    } catch (RuntimeException ex) {
                        recordFailure(taskId, ex);
                    } finally {
                        // Mỗi task báo hoàn tất đúng một lần.
                        completed.countDown();
                    }
                }
            });
        }

        pool.shutdown();
        try {
            boolean allDone = completed.await(30, TimeUnit.SECONDS);
            if (!allDone) {
                pool.shutdownNow();
                reportTimeout();
            } else {
                reportBatchFinished();
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private static void processPartition(int id) {
        // Xử lý một phần dữ liệu.
    }

    private static void recordFailure(int id, RuntimeException ex) {
        // Ghi nhận lỗi của partition.
    }

    private static void reportTimeout() {
        // Báo batch chưa hoàn tất trong thời hạn.
    }

    private static void reportBatchFinished() {
        // Tất cả task đã báo hoàn tất.
    }
}
```

`finally` ensures the worker still calls `countDown()` if `processPartition()` throws a `RuntimeException`. Thus the latch indicates **tasks have finished executing**, not that every task succeeded. Failure results must be stored elsewhere, such as in a thread-safe error list, per-partition result status, or `Future`.

The example assumes every task is accepted by the executor. In systems with concurrent shutdown or bounded queues, `execute()` can throw `RejectedExecutionException`. If the latch already counted rejected tasks and the caller does not decrement the counter for those slots, `await()` can wait forever. Section 7 presents how to count properly in that case.

### 2.1. Do not call await from the very workers being counted

If a pool has three workers, and each worker runs a task and calls `completed.await()` while the latch requires all three workers to call `countDown()` at the end of their tasks, the workers can occupy the entire thread pool and never reach the countdown line. An external coordinator thread is the right place to wait for the batch.

### 2.2. CountDownLatch does not collect results

A latch only reports that enough signals have arrived. It carries no worker return values and stores no exceptions. If you need results, use `Future`, `ExecutorCompletionService`, or a thread-safe result structure; you can combine them with a latch if an aggregate signal is needed.

## 3. Ensuring each task calls countDown only once

`CountDownLatch` does not know the identity of the thread or task calling `countDown()`. If a latch starts at 3 and one worker accidentally calls it twice, those two calls count as two signals:

```text
Bộ đếm ban đầu: 3
Worker A gọi countDown hai lần: 3 -> 2 -> 1
Worker B gọi countDown một lần: 1 -> 0

await() được mở dù Worker C chưa hoàn tất.
```

Once the counter reaches 0, subsequent `countDown()` calls do not make it negative and do not throw an exception. However, that does not prevent duplicate decrements **before** the counter reaches 0.

### 3.1. Place countdown in a single finally block

If each task has a single execution path and one place responsible for completion, the simplest approach is calling it once in `finally`:

```java
Runnable task = new Runnable() {
    public void run() {
        try {
            doWork();
        } finally {
            completed.countDown();
        }
    }
};
```

Avoid calling `countDown()` across multiple `return`, `catch`, and `finally` branches of the same task. A single `finally` wrapping the work makes counting easy to verify.

### 3.2. Use a completion token when multiple termination paths can race

A task can finish via multiple paths: normal completion, cancellation before running, or rejection upon submission. If those paths might both try to signal completion, use a dedicated token for each unit of work:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

final class CompletionSignal {
    private final CountDownLatch latch;
    private final AtomicBoolean signalled = new AtomicBoolean(false);

    CompletionSignal(CountDownLatch latch) {
        this.latch = latch;
    }

    void completeOnce() {
        if (signalled.compareAndSet(false, true)) {
            latch.countDown();
        }
    }
}
```

Create one `CompletionSignal` per task. The path inside `finally` and the rejection/cancellation handling path both call `completeOnce()`. Only the first call decrements the latch. Here `AtomicBoolean` protects single-time signaling within the same JVM.

Do not share one token across multiple tasks: each unit counted in the latch needs its own token. Also do not use `getCount()` to decide which token was counted; the total count state does not identify individual events.

## 4. Using a latch as a shared start gate

`CountDownLatch` can also hold workers at the starting line until the coordinator thread signals start. Initialize a latch to 1; each worker calls `await()` before doing work; the coordinator calls `countDown()` when everything is prepared:

```java
final int workerCount = 4;
final CountDownLatch ready = new CountDownLatch(workerCount);
final CountDownLatch start = new CountDownLatch(1);
final CountDownLatch finished = new CountDownLatch(workerCount);

for (int i = 0; i < workerCount; i++) {
    pool.execute(new Runnable() {
        public void run() {
            ready.countDown();
            try {
                start.await();
                performWork();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        }
    });
}

// Thread điều phối đợi các worker đến vạch xuất phát.
ready.await();
// Mở cổng để các worker bắt đầu.
start.countDown();
// Chờ toàn bộ worker kết thúc.
finished.await();
```

The three latches have three distinct roles:

- `ready`: counts the workers that have reached the readiness point.
- `start`: a one-shot gate that opens only when its count reaches 0.
- `finished`: counts the workers that finished or were interrupted in the example.

In production code, put timeouts on the waits and handle interruption in the coordinator thread. If the coordinator is interrupted before opening the gate, decide whether to open the gate so workers can exit or cancel the executor; do not leave workers stuck forever at `start.await()`.

The start gate pattern assumes all `workerCount` tasks are accepted by the executor and the pool has enough workers for all of them to run concurrently up to `ready.countDown()`. If the pool has fewer workers than tasks, the first workers can occupy all threads waiting on `start.await()`; remaining tasks stay in the queue unable to signal ready, and the coordinator thread waits forever. If a task is rejected, the `ready` latch cannot reach 0 unless the caller handles the rejected slot and cancels or adjusts the startup batch.

Note: `ready.countDown()` reports that the worker reached the wait point; it does not prove all external resources are ready. If a worker still needs to initialize connections or load data, place the `ready` signal after the necessary preparation steps.

## 5. await, timed await, and interruption

`CountDownLatch` has two primary wait forms:

```java
// Chờ vô hạn cho đến khi count về 0.
latch.await();

// Chờ tối đa 5 giây.
boolean completed = latch.await(5, TimeUnit.SECONDS);
```

- `await()` returns only when the count reaches 0 or the waiting thread is interrupted.
- `await(timeout, unit)` returns `true` if the count reached 0 within the deadline, `false` if time expired before the latch opened.
- Both throw `InterruptedException`.
- Timeout does not automatically cancel workers, does not reset the latch, and does not decrement the count.

Timeout handling example:

```java
boolean completed = false;
try {
    completed = latch.await(10, TimeUnit.SECONDS);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    cancelOutstandingWork();
}

if (!completed) {
    cancelOutstandingWork();
    reportIncomplete();
}
```

If `await()` is interrupted, the coordinator thread must apply an appropriate shutdown policy. When not propagating `InterruptedException` to the caller, restore the interrupt flag with `Thread.currentThread().interrupt()`.

Do not use unbounded `await()` in SLA-bound flows if workers can hang or fail to be submitted. Timeouts let the caller detect that a batch did not complete on time; the caller still needs its own cancellation or recovery mechanism.

## 6. Memory consistency: data before countDown is published to await

`CountDownLatch` provides a memory consistency guarantee: actions in a thread prior to calling `countDown()` happen-before actions following a successful `await()` by another thread once the count reaches 0.

This allows workers to write results before signaling completion, and the coordinator thread to read results after `await()` returns:

```java
final String[] results = new String[3];
final CountDownLatch done = new CountDownLatch(3);

// Worker A
results[0] = "part-A";
done.countDown();

// Worker B
results[1] = "part-B";
done.countDown();

// Worker C
results[2] = "part-C";
done.countDown();

// Thread điều phối
done.await();
consume(results);
```

The example illustrates the publication contract when each slot is written by only one worker and the coordinator thread reads only after the latch opens. If multiple workers write to the same slot or continue modifying data after `countDown()`, separate synchronization is required. The latch does not protect updates occurring after the completion signal.

There is no need to add `volatile` for each element merely to publish writes prior to `countDown()` to threads that successfully awaited on the same latch. Still, the shared data structure must follow ownership rules and have no other data races.

## 7. Rejected submissions, cancellation, and tasks that never run

A common mistake is creating a latch with the expected task count, after which some tasks are not accepted by the executor. Because those tasks never run, their `finally` block cannot call `countDown()`. The coordinator thread will wait forever unless these cases are accounted for.

For example, if the latch is initialized to 5 but only 4 tasks are successfully submitted, one signal will never arrive unless the caller handles the rejected task.

### 7.1. Accounting for rejected tasks

With a rejection policy that throws `RejectedExecutionException`, the caller can signal completion for the unexecuted slot:

```java
final CountDownLatch done = new CountDownLatch(taskCount);
final ExecutorService executor = Executors.newFixedThreadPool(4);

for (int i = 0; i < taskCount; i++) {
    final int id = i;
    final CompletionSignal signal = new CompletionSignal(done);

    Runnable task = new Runnable() {
        public void run() {
            try {
                process(id);
            } finally {
                signal.completeOnce();
            }
        }
    };

    try {
        executor.execute(task);
    } catch (RejectedExecutionException ex) {
        try {
            recordRejected(id, ex);
        } finally {
            // Task không chạy nên caller kết thúc slot này.
            signal.completeOnce();
        }
    }
}
```

`CompletionSignal` guarantees that if the task and another handling path both attempt to report completion, the latch decrements only once. This example assumes the rejection handler signals rejection by throwing an exception. Avoid handlers that silently discard tasks if the caller needs to know whether tasks executed.

### 7.2. shutdownNow can drain queued tasks before they run

`shutdownNow()` attempts to interrupt running tasks and returns a list of waiting tasks that never started. Tasks removed from the queue will not enter `run()`, so their `finally` blocks will not execute.

If a latch counts those tasks, unstarted tasks must be handled with a dedicated completion/cancellation protocol. For instance, retain a wrapper per task with a `CompletionSignal`, and when `shutdownNow()` returns the list of unstarted tasks, locate the corresponding wrappers and call `completeOnce()`. If you cannot identify and reconcile drained tasks, do not use the latch as the sole source of truth confirming the entire batch finished.

A running task should only signal completion when it actually exits processing or when the cancellation policy establishes it has ended. `cancel(true)` only requests an interrupt; the task must cooperate with interruption. Do not decrement the latch immediately upon issuing a cancel request if the work might still be running and writing data.

### 7.3. Do not confuse task completion with task success

If a task throws an exception while `finally` calls `countDown()`, the latch still decrements. Therefore, a latch is suitable for waiting until **every slot has reached a terminal state**, whereas success/failure outcomes must be tracked separately.

You can combine:

- `CountDownLatch` to wait for all slots to finish.
- `Future` to retrieve a task's result or exception.
- A thread-safe collection to record errors by task ID.
- A separate cancellation/rejection status for tasks that never ran.

## 8. getCount and observation limits

`getCount()` returns the number of signals still needed at the time of reading:

```java
long remaining = latch.getCount();
```

This value is useful for logs, metrics, and diagnostics. It is not a reservation and does not indicate which specific workers have not finished. Another thread may call `countDown()` immediately after `getCount()` returns.

Do not write synchronization logic based on check-then-act:

```java
if (latch.getCount() > 0) {
    latch.countDown();
}
```

The code above does not guarantee an event is counted only once. If multiple threads pass the check simultaneously, all of them may decrement the count. Manage a dedicated token per unit of work or ensure only a single place is responsible for calling `countDown()`.

## 9. Comparison with other coordination utilities

`CountDownLatch` suits a one-time coordination round. Other utilities have distinct semantics:

| Utility | Model | When appropriate |
| --- | --- | --- |
| `CountDownLatch` | Multiple signals decrement to 0, opening the gate once | Waiting for a group of tasks to finish or waiting for a group of workers to become ready |
| `CyclicBarrier` | A group of parties waits together at a rendezvous point; the barrier is reusable | Multiple threads needing synchronization across computation rounds |
| `Phaser` | Dynamic party registration/deregistration and multi-phase synchronization | Participant count changes or there are multiple stages |
| `Semaphore` | Manages permits that can be acquired/released | Limiting concurrent operations or finite resources |
| `CompletableFuture` | Represents asynchronous results, chaining, or combining stages | Needing results/exceptions and asynchronous composition |

`CyclicBarrier` also dates back to Java 5; `Phaser` and `CompletableFuture` were added in later versions (Java 7 and Java 8). All are standard APIs still usable today. Do not replace `CountDownLatch` with another utility if the problem only needs a one-time completion signal.

### 9.1. CountDownLatch is not a semaphore

A latch only decrements to 0 and never re-issues permits. A Semaphore can acquire/release permits repeatedly to limit concurrent operations. If the goal is "at most 10 tasks running concurrently", use `Semaphore(10)` or limit the worker pool; do not use `CountDownLatch(10)`.

### 9.2. CountDownLatch is not a reusable barrier

Once a latch reaches 0, it cannot be reset. If each round must wait for all threads to reach the same point before starting the next round, use `CyclicBarrier` or `Phaser` according to their semantics.

## 10. Common usage patterns

### 10.1. Waiting for multiple services to finish initializing

A startup component can wait for independent steps like loading configuration, connecting caches, and preparing metadata:

```java
CountDownLatch initialized = new CountDownLatch(3);

startConfigLoader(initialized);
startCacheConnector(initialized);
startMetadataLoader(initialized);

if (!initialized.await(20, TimeUnit.SECONDS)) {
    throw new IllegalStateException("startup timed out");
}

startAcceptingTraffic();
```

Each initialization step must call `countDown()` exactly once in `finally` or report slot completion even on failure. If an initialization step fails, record the error to decide whether startup may proceed or must fail fast. The latch reaching 0 only indicates the steps finished, not that they succeeded.

### 10.2. Concurrent benchmark with a start gate

A start gate helps multiple workers start at roughly the same moment once all are ready. This is useful for benchmarks or controlled load tests:

```java
final CountDownLatch ready = new CountDownLatch(workerCount);
final CountDownLatch start = new CountDownLatch(1);

// Mỗi worker:
ready.countDown();
start.await();
runMeasuredOperation();

// Thread điều phối:
ready.await();
long startedAt = System.nanoTime();
start.countDown();
```

This is a start-point synchronization mechanism, not a real-time clock. The OS and JVM scheduler still determine when each worker actually runs after the gate opens.

## 11. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Thinking `countDown()` identifies individual workers | One worker can decrement the count multiple times | Use one token per unit of completion |
| Calling countdown in multiple branches plus `finally` | A task may be counted twice | Use a single countdown point or an atomic guard |
| Not calling countdown when a task throws an exception | `await()` may wait forever | Place countdown in `finally` |
| Counting unsubmitted tasks without handling rejection | Latch never reaches 0 | Report completion for rejected slots or adjust the counting model |
| Thinking `shutdownNow()` runs `finally` on all tasks | Queued tasks may be drained before running | Reconcile unstarted tasks and cancellation |
| Treating latch reaching 0 as all tasks succeeding | Latch only counts finish signals | Track results/exceptions separately |
| Using a latch across multiple consecutive batches | An opened latch cannot reset | Create a new latch per batch or use barrier/phaser |
| Using `getCount()` as a reservation | Value can change right after reading | Use dedicated tokens and atomic operations |
| Calling `await()` on the worker pool needed to count down | Can exhaust workers and deadlock | Let an external coordinator thread wait |
| Waiting indefinitely when tasks can hang | Caller has no recovery path | Timed await and cancellation policy |
| Using a latch to limit concurrent tasks | Latch opens only once and does not re-issue permits | Use Semaphore or bound the executor |

## 12. Practice exercises

### Exercise 1 — Counting signals

A latch is created with `new CountDownLatch(4)`. Three workers have called `countDown()`. The coordinator thread calls `await()`. Does it proceed immediately?

**Answer:** no. The count is still 1, so the thread continues waiting until one more countdown occurs or it is interrupted.

### Exercise 2 — Countdown in finally

A task throws a `RuntimeException` during processing. If `countDown()` is in `finally`, does the latch decrement?

**Answer:** yes. `finally` runs when an exception exits `try`; the latch indicates the task has ended, while success or failure must be recorded separately.

### Exercise 3 — Calling countDown twice

A latch starts at 2. Worker A calls `countDown()` twice; worker B has not run yet. Can the waiting thread be unblocked?

**Answer:** yes. The count drops from 2 to 0 and the waiter is released even though worker B has not finished. The latch does not identify callers; each unit of work must emit exactly one signal.

### Exercise 4 — Timed await returns false

`await(2, TimeUnit.SECONDS)` returns `false`. Does that mean the workers have been cancelled?

**Answer:** no. It only means the latch did not reach 0 within the deadline. Workers may still be running or waiting; the caller must apply cancellation/shutdown itself if needed.

### Exercise 5 — Rejected tasks

A latch is initialized with an expected count of 5, but the executor only accepts 4 tasks. Why might the waiter wait forever?

**Answer:** the rejected task never runs, so it has no `finally` to count down. The caller must catch the rejection and complete the corresponding slot using an exactly-once token, or redesign the count around accepted tasks.

### Exercise 6 — Latch or Semaphore?

A service needs to limit at most 8 concurrent requests accessing a resource over the application's lifetime. Which utility should be used?

**Answer:** use `Semaphore(8)` because permits are acquired at the start and released at the end of each request. `CountDownLatch` only counts down once and does not re-issue permits.

### Exercise 7 — Latch or CyclicBarrier?

Four workers must wait for each other after each computation round and then advance together to the next round. Which utility should be used?

**Answer:** use `CyclicBarrier` or `Phaser`; once `CountDownLatch` reaches 0, it cannot be reset to synchronize the next round.

## Takeaways

- `CountDownLatch` counts down from its initial value to 0 and releases all `await()`ing threads; it is one-shot and cannot be reset.
- Each unit of work must call `countDown()` only once. A latch does not identify participants and does not prevent duplicate countdowns before reaching 0.
- Place countdown in `finally`; use an `AtomicBoolean` token if completion, rejection, and cancellation can race for the same task.
- `await()` can be interrupted; timed `await()` returns `false` on expiration and does not automatically cancel workers.
- A latch signals that tasks finished, not that they succeeded. Collect results and exceptions via separate mechanisms.
- Account for tasks rejected or drained from the queue by `shutdownNow()` before running; those tasks do not pass through `finally`.
- Actions prior to `countDown()` happen-before actions following another thread's successful `await()` on the latch.
- Use latches for one-time coordination; use `CyclicBarrier`/`Phaser` for multiple phases and `Semaphore` to limit concurrent operations.
