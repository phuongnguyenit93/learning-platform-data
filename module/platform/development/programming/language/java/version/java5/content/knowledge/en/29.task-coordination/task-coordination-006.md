# BrokenBarrierException, Interruption, and Timeouts

`CyclicBarrier` coordinates a group of threads phase by phase: each thread finishes its work and calls `await()`, and the whole group proceeds only when enough parties have reached the barrier. If a party is interrupted, exceeds its wait timeout, or the barrier action fails, the current phase cannot complete normally. The barrier enters the **broken** state; the thread causing the failure receives its corresponding exception, while the other waiting threads receive `BrokenBarrierException`.

Properly understanding the three outcomes `InterruptedException`, `TimeoutException`, and `BrokenBarrierException` prevents a group of workers from continuing as if all data for the phase were ready. This lesson belongs to the **Task Coordination** chapter of the `JAVA_VERSION_JAVA5` module, focusing on `CyclicBarrier` and thread coordination APIs still used in modern Java.

## 1. How does `CyclicBarrier` coordinate a phase?

A barrier is created with a fixed number of parties. Each party must call `await()` once in the current phase. When the last party arrives, the barrier opens and waiting threads proceed.

```java
int parties = 3;
CyclicBarrier barrier = new CyclicBarrier(parties);
```

Model:

```text
Phase N

Worker A ---- hoàn tất phần A ---- await() --+
Worker B ---- hoàn tất phần B ---- await() --+--> đủ 3 party
Worker C ---- hoàn tất phần C ---- await() --+        |
                                                      v
                                                mở barrier
                                                      |
                                                      v
Phase N + 1: cả nhóm tiếp tục
```

`CyclicBarrier` can be reused for the next phase. Once a generation opens successfully, the barrier returns to a ready state for the next group of `await()` calls.

## 2. Three kinds of outcomes when waiting on a barrier

Two commonly used overloads:

```java
int await() throws InterruptedException, BrokenBarrierException;

int await(long timeout, TimeUnit unit)
    throws InterruptedException, BrokenBarrierException, TimeoutException;
```

| Outcome | Meaning |
| --- | --- |
| Normal return | Enough parties arrived and the barrier opened successfully |
| `InterruptedException` | Current thread was interrupted while waiting |
| `TimeoutException` | Current thread exceeded the wait deadline before the barrier opened |
| `BrokenBarrierException` | The barrier was broken by an incident in the current phase or was already in the broken state |

`BrokenBarrierException` does not necessarily mean the current thread was interrupted or timed out itself. Another party may have caused the failure that aborted the entire phase.

## 3. When does a barrier enter the broken state?

With `CyclicBarrier`, the main situations that break a barrier include:

1. A waiting thread is interrupted.
2. A thread waiting with a timeout expires before the barrier opens.
3. The barrier action throws an exception or error when the last party arrives.
4. A thread calls `reset()` while other parties are waiting; waiters of the old generation are released with `BrokenBarrierException`.

Once the barrier is broken, other threads calling `await()` in that generation also receive `BrokenBarrierException`. You cannot treat a couple of threads returning normally as enough to continue a phase if the phase has been broken.

## 4. Thread interrupted while waiting

If a thread is inside `await()` and gets interrupted:

- That thread receives `InterruptedException`.
- The thread's interrupt flag is cleared when the exception is thrown.
- The barrier transitions to the broken state.
- Other parties waiting on the barrier receive `BrokenBarrierException`.

Example:

```java
try {
    barrier.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException e) {
    handleAbortedPhase(e);
    return;
}
```

In this example, the thread cannot continue the phase after being interrupted. It restores the interrupt flag before exiting because it caught the exception and did not propagate it to the caller.

If the current method can declare `throws InterruptedException`, it is usually better to propagate the exception upward so the lifecycle management layer decides whether to stop or cancel related tasks. Do not catch and ignore the interrupt and keep calling `await()` as if nothing happened.

## 5. Distinguishing `InterruptedException` and `BrokenBarrierException`

The two exceptions represent two different perspectives:

| Thread receiving exception | Exception | Interpretation |
| --- | --- | --- |
| Party interrupted while waiting | `InterruptedException` | This thread itself received a cancellation signal while waiting |
| Other waiting party | `BrokenBarrierException` | The barrier broke because another party was interrupted |
| Party that timed out | `TimeoutException` | This thread itself exhausted its wait budget |
| Other waiting party | `BrokenBarrierException` | The barrier broke because another party timed out |
| Party waiting on an already broken barrier | `BrokenBarrierException` | The current generation cannot open normally |

Do not simply catch `BrokenBarrierException` and automatically retry `await()` on the same barrier. If the barrier is still broken, the next wait will fail too. Before retrying, make a phase-level recovery decision or create/reset the barrier at the right time.

## 6. Wait expiration with `await(timeout, unit)`

When using the timed overload, each party can set a wait budget:

```java
try {
    barrier.await(2, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    handlePhaseTimeout();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException e) {
    handleAbortedPhase(e);
}
```

If a thread's deadline expires while waiting, it receives `TimeoutException` and the barrier breaks. Other still-waiting threads receive `BrokenBarrierException`.

The timeout of `await(timeout, unit)` limits only the wait time at the barrier. It does not include the time the thread spent computing before calling `await()`, nor does it limit phase processing time after the barrier opens.

If the requirement is that the whole phase completes before a deadline, compute a shared phase-level deadline and allocate time budgets to each step. Do not add a fresh unbounded timeout on every retry.

## 7. Example with three workers and timeout

The following example uses three tasks computing data partitions concurrently and then waiting at a barrier:

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BarrierPhase {
    public static void main(String[] args) {
        int parties = 3;
        CyclicBarrier barrier = new CyclicBarrier(parties);
        ExecutorService pool = Executors.newFixedThreadPool(parties);

        for (int i = 0; i < parties; i++) {
            final int workerId = i;
            pool.submit(() -> {
                try {
                    preparePartition(workerId);
                    int arrivalIndex =
                        barrier.await(5, TimeUnit.SECONDS);

                    if (arrivalIndex == 0) {
                        System.out.println("Tất cả partition đã sẵn sàng");
                    }

                    processNextPhase(workerId);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    System.out.println("Worker bị interrupt: " + workerId);
                } catch (TimeoutException e) {
                    System.out.println("Worker timeout: " + workerId);
                } catch (BrokenBarrierException e) {
                    System.out.println("Phase bị hủy: " + workerId);
                } finally {
                    // Cleanup tài nguyên riêng của worker nếu cần.
                }
            });
        }

        pool.shutdown();
    }

    private static void preparePartition(int workerId) {
        // Đọc hoặc tính dữ liệu riêng cho partition.
    }

    private static void processNextPhase(int workerId) {
        // Chỉ chạy sau khi barrier mở thành công.
    }
}
```

The pool has at least `parties` workers so all three tasks can run concurrently. If the pool is smaller than the party count, some tasks may sit in the executor queue while running workers block at the barrier; the barrier will never receive enough parties.

The example illustrates per-worker exception handling. Real applications need a place to aggregate phase results and decide whether to cancel, retry, or report failure to the caller; individual logs alone are not enough to determine whether the entire phase succeeded.

## 8. Arrival index returned from `await()`

`await()` returns an arrival index:

- The first party to arrive gets the highest index, `parties - 1`.
- The last party to arrive gets index `0`.

Example:

```java
int index = barrier.await();
if (index == 0) {
    // Party cuối cùng đến barrier.
}
```

This is useful if you want to pick one party to perform post-barrier work. However, if that work is a shared coordination step of the phase, a barrier action usually expresses the intent more clearly.

Do not confuse the arrival index with the order in which workers finish the phase after the barrier. Once the barrier opens, CPU scheduling decides which thread actually continues first.

## 9. Barrier action and exceptions inside the action

A `Runnable` can be passed as a barrier action:

```java
CyclicBarrier barrier = new CyclicBarrier(3, () -> {
    mergePhaseResults();
});
```

The barrier action is executed by the last party to reach the barrier, before waiting parties are released. This is the appropriate place for a short aggregation step that all parties must wait for.

If the barrier action throws an exception or error:

- The party executing the action receives that exception/error.
- The barrier becomes broken.
- The remaining waiting parties receive `BrokenBarrierException`.

Keep the barrier action short, predictable, and free of slow I/O. If the action depends on external resources or can fail, clearly define how to report the error for the whole phase. Never let an action throw an unexpected error and have other workers continue with unaggregated data.

## 10. `isBroken()`, `getNumberWaiting()`, and `reset()`

Useful methods to observe and manage a barrier:

| Method | Meaning |
| --- | --- |
| `isBroken()` | Checks whether the barrier is currently broken |
| `getNumberWaiting()` | Estimates the number of parties currently waiting at the barrier |
| `getParties()` | Number of parties required for each generation |
| `reset()` | Restores the barrier to its initial state for a new generation |

`getNumberWaiting()` is only a snapshot at the moment of the call. The waiter count can change immediately afterward; do not use this value as a synchronization condition or proof that the phase is about to open.

`isBroken()` is useful for diagnostics and recovery coordination flows, but it does not replace exception handling in each party. One thread may observe the state right before another thread breaks the barrier.

## 11. `reset()` does not rescue a waiting generation

`reset()` restores the barrier to its initial state. If threads are waiting in the old generation, those threads are released with `BrokenBarrierException`. Subsequent `await()` calls can participate in the new generation.

Example:

```java
if (barrier.isBroken()) {
    barrier.reset();
}
```

This snippet merely illustrates the operation; in a multi-worker application, individual workers should not arbitrarily call `reset()` when catching an exception. Multiple threads could reset concurrently or reset right as another group enters the barrier.

A controlled recovery procedure should:

1. Mark the current phase as failed.
2. Stop or cancel tasks still associated with the old generation.
3. Collect error results and clean up phase resources.
4. Reset or create a new barrier only after the coordinator confirms the old group has been handled.
5. Launch a new generation with all required parties.

If barrier lifecycles are complex, creating a new `CyclicBarrier` for a new phase/retry is often easier to reason about than resetting a barrier while old workers may still be running.

## 12. A party never arrives at the barrier

If a barrier requires three parties but only two tasks are submitted, the two tasks can wait forever in `await()` if there is no timeout:

```text
Barrier cần 3 party

Worker A ---- await() ---- chờ
Worker B ---- await() ---- chờ
Worker C ---- không được submit

Không đủ party => barrier không mở
```

Common causes:

- A task failed to be submitted due to a prior error.
- A task exited early without participating in the barrier.
- The executor lacks enough workers to run all tasks concurrently.
- A task blocked on another resource before reaching the barrier.
- One logic branch calls `await()` fewer times than other branches.

Solutions:

- Ensure the party count matches the tasks actually participating in each phase.
- Use timeouts to avoid infinite waits.
- When a task fails before the barrier, notify the coordinator and cancel the phase rather than leaving the remaining tasks waiting.
- Choose an executor with enough capacity to run the required parties concurrently.
- If participant counts change from phase to phase, consider `Phaser`.

## 13. Do not skip the barrier when one branch fails

A common logic bug:

```java
if (prepareSucceeded) {
    barrier.await();
}
```

If just one worker skips `await()` because `prepareSucceeded` is false, the other workers can wait forever. All parties must follow a unified protocol when part of the work fails.

A better structure is for each worker to report preparation outcomes to a coordinator, and the coordinator decides whether the phase qualifies to proceed or must be cancelled. If still using a barrier, every error path must trigger cancellation/interruption or a controlled phase-breaking mechanism to release remaining waiters.

Do not call `await()` in `finally` just to "meet the party count". If preparation failed, pretending to be ready can feed invalid data into the next phase.

## 14. Choosing among `CyclicBarrier`, `CountDownLatch`, and `Phaser`

These utilities all support thread coordination, but with different contracts:

| Utility | Model | Reusable | Participants |
| --- | --- | --- | --- |
| `CyclicBarrier` | Parties wait for each other at one point | Yes, by generation | Fixed party count at creation |
| `CountDownLatch` | One or more threads wait for a counter to reach 0 | No; one-shot | Fixed count at creation |
| `Phaser` | Multiple parties coordinate across phases | Yes | Dynamic registration/deregistration |

`CountDownLatch.await()` can also be interrupted or timed out, but it has no broken state and does not throw `BrokenBarrierException`. `Phaser` has APIs such as `awaitAdvanceInterruptibly()` for interruptible/timed phase waits with a more flexible participant model.

Choose `CyclicBarrier` when a fixed group must arrive together at a synchronization point before proceeding. Choose `CountDownLatch` when a one-time event needs to open a gate for other threads. Choose `Phaser` when party counts change or multiple phases require dynamic participant registration/deregistration.

## 15. Combining timeout, interrupt, and cancellation

Timeout and interrupt are two distinct ways to end a wait:

- **Timeout:** limits wait duration according to a configured budget.
- **Interrupt:** an external signal asking a thread to stop waiting or cancel work.
- **Cancellation:** a decision at the task/future/executor level not to continue work.

A phase coordination system should enforce a consistent policy:

1. When a worker times out, the coordinator marks the phase failed.
2. The coordinator cancels or interrupts remaining workers if work cannot proceed.
3. Each worker cleans up resources and preserves interrupt state properly.
4. Phase results are published only if the barrier opened successfully and all aggregation steps completed.

Do not use huge timeouts as a way to hide missing participants. Set timeouts based on phase SLAs and emit metrics/logs when timeouts occur.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching `InterruptedException` and ignoring it | Worker keeps running despite stop signal | Propagate exception or restore interrupt flag and exit |
| Treating `BrokenBarrierException` as current thread being interrupted | Misdiagnosing root cause | Inspect phase failure and the party that caused the break |
| Retrying `await()` immediately on a broken barrier | Continues throwing `BrokenBarrierException` | Recover generation or create a new barrier |
| Not setting a timeout when participants can vanish | Remaining workers can wait forever | Use timed await and cancellation |
| Executor has fewer workers than parties | Running workers wait at barrier; remaining tasks have no worker to run | Ensure enough workers or use another coordination model |
| Barrier action performs slow I/O | All parties are held at the synchronization point | Keep action short; move I/O to a separate step |
| Barrier action throws exception | Barrier breaks and waiters receive exception | Validate data before action and handle failure for whole phase |
| Calling `reset()` from multiple workers | Old/new generations become hard to coordinate | Have only coordinator manage reset after stopping old generation |
| One branch skips `await()` | Other parties lack condition to open barrier | Design a unified failure/cancellation protocol |
| Using `getNumberWaiting()` to decide if phase has enough parties | Snapshot can go stale immediately | Rely on `await()` results and barrier contract |

## 17. Practice exercises

### Exercise 1: Interrupted party

A barrier has three parties. Two workers have called `await()`. The third worker is interrupted while waiting.

**Question:** Which exception do the other two workers receive?

**Answer:** The interrupted worker receives `InterruptedException`; the barrier breaks and the other two waiting workers receive `BrokenBarrierException`.

### Exercise 2: Timed-out party

Two workers call `await(1, SECONDS)`, and the remaining party has not arrived when the deadline expires.

**Answer:** The expired worker receives `TimeoutException`; the barrier breaks and the other waiter receives `BrokenBarrierException`.

### Exercise 3: Failing barrier action

The last party arrives at the barrier, but the barrier action throws `IllegalStateException`.

**Answer:** The party executing the action receives that exception; the barrier breaks and the other waiting parties receive `BrokenBarrierException`.

### Exercise 4: Pool short on workers

A barrier requires four parties, but the executor has only two workers. Both running tasks wait at the barrier; the remaining two tasks sit in the executor queue.

**Answer:** There are not enough workers to run the remaining two tasks, so the barrier never gets enough parties. Increase concurrent capacity or change the coordination model; also set timeouts to prevent infinite waits.

### Exercise 5: Choosing a coordination utility

A pipeline has a worker count that changes between phases and participants can register/deregister.

**Hint:** `Phaser` fits better than `CyclicBarrier` because it supports dynamic participants and multiple phases.

## 18. Rules for modern Java

1. Use `CyclicBarrier` when a fixed group of parties must reach a synchronization point together in each phase.
2. Distinguish `InterruptedException` on the interrupted party, `TimeoutException` on the expired party, and `BrokenBarrierException` on remaining waiters when the barrier breaks.
3. Treat interrupts, timeouts, and barrier action errors as failures of the current generation; do not continue the phase with unsynchronized data.
4. Use timed `await()` if participants might fail to arrive; the timeout must reflect a realistic wait budget.
5. When catching `InterruptedException` without propagating it, restore the interrupt flag and exit or cancel work appropriately.
6. Keep barrier actions short, free of blocking I/O, and governed by a clear failure policy.
7. Do not call `reset()` arbitrarily from workers; the coordinator must manage old and new generations.
8. Ensure the executor has enough workers for the number of parties that must run concurrently.
9. Do not use `getNumberWaiting()` or `isBroken()` as a substitute for exception handling and coordination protocols.
10. Choose `CountDownLatch` for one-shot signals, `Phaser` for dynamic participants, and `CyclicBarrier` for fixed groups synchronizing by phase.

`BrokenBarrierException` is the signal that a `CyclicBarrier` phase could not complete normally. When properly combined with timeouts, interrupts, cancellation, and generation recovery procedures, the system can release waiting workers, report errors consistently, and avoid using results not prepared by all parties.
