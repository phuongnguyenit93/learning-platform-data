# CyclicBarrier and Reusable Rendezvous Points

## 1. What is CyclicBarrier used for?

In some parallel algorithms, multiple workers perform independent pieces of work and then need to stop at the same point to wait for the remaining workers. Only when all have finished the current phase may they proceed to the next phase. That synchronization point is commonly called a *barrier* (convergence point).

`CyclicBarrier` in the `java.util.concurrent` package provides this mechanism. A fixed number of parties all call `await()`. Each party is held until enough arrivals reach the convergence point. When the last party arrives, the barrier opens and the parties continue. After a generation completes, the barrier automatically advances to the next generation and can be reused.

`CyclicBarrier` has existed since Java 5 and remains a standard API today. It fits phase-iterative algorithms, simulations, matrix processing, parallel computations, and tasks where every worker must finish one step before starting the next.

After this lesson, you can:

- Create a barrier with a fixed number of parties and reuse it across generations.
- Distinguish `CyclicBarrier` from `CountDownLatch`.
- Use a barrier action to aggregate results at the convergence point.
- Understand arrival index and memory consistency effects.
- Handle timeouts, interrupts, and broken state.
- Design multi-phase loops without letting a worker skip the barrier.

## 2. How a barrier works

Suppose there are three workers A, B, and C. Each worker does a piece of work and calls `await()`:

```text
Pha 1:
Worker A: làm việc ---- await() ------------------- tiếp tục
Worker B: làm việc ----------- await() ------------ tiếp tục
Worker C: làm việc ---------------- await() ------- tiếp tục
                                      |
                         party cuối cùng đến
                                      |
                         barrier mở generation 1

Pha 2:
Worker A: làm việc ---- await() ------------------- tiếp tục
Worker B: làm việc ----------- await() ------------ tiếp tục
Worker C: làm việc ---------------- await() ------- tiếp tục
                                      |
                         barrier mở generation 2
```

Each time all parties reach the barrier is called a *generation*. When the current generation opens successfully, the barrier automatically prepares for the next generation. Therefore, inside a loop, each worker normally calls `await()` once per phase.

The barrier does not perform work for the workers and does not distribute tasks. It only synchronizes parties at the convergence point. Workers still need to be started and managed by `Thread`, `ExecutorService`, or another execution mechanism.

### 2.1. Party count must match participating workers

Initialize the barrier with the party count equal to the number of arrivals needed to open a generation:

```java
import java.util.concurrent.CyclicBarrier;

int workerCount = 3;
CyclicBarrier barrier = new CyclicBarrier(workerCount);
```

In standard designs, each worker is one party and calls `await()` once per generation. `CyclicBarrier` does not register thread identities; it counts arriving parties. The application must ensure the right number of workers participate in the protocol.

If one party never arrives, the remaining parties will wait. Do not configure a barrier with more parties than the number of tasks that can run concurrently in the pool: if all running workers wait at the barrier while the remaining tasks have not yet been scheduled, the system can deadlock. With a one-task-per-party model, the pool size must be large enough for all parties to have a chance to run.

## 3. Creating and using CyclicBarrier

Two main constructors:

```java
new CyclicBarrier(int parties)
new CyclicBarrier(int parties, Runnable barrierAction)
```

- `parties`: number of parties that must call `await()` to open the barrier.
- `barrierAction`: optional action run once when the last party arrives, before the parties are released.

`parties` must be greater than 0; an invalid value throws `IllegalArgumentException`.

Minimal example with three threads:

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;

public class BasicBarrierDemo {
    public static void main(String[] args) {
        final CyclicBarrier barrier = new CyclicBarrier(3);

        for (int i = 0; i < 3; i++) {
            final int workerId = i;
            new Thread(new Runnable() {
                public void run() {
                    doWork(workerId);
                    try {
                        int arrivalIndex = barrier.await();
                        System.out.println("Worker " + workerId
                                + " passed barrier, index=" + arrivalIndex);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    } catch (BrokenBarrierException ex) {
                        System.err.println("Barrier was broken");
                    }
                }
            }).start();
        }
    }

    private static void doWork(int workerId) {
        System.out.println("Worker " + workerId + " finished its phase");
    }
}
```

Each worker prints a message that it finished its work and waits at the barrier. Only when all three parties arrive can the `await()` calls return normally.

`await()` can throw `InterruptedException` or `BrokenBarrierException`. Code must define a stop policy when a party is interrupted or the generation is broken; do not ignore the exception and keep looping as if the barrier were still healthy.

## 4. A barrier can be reused across generations

An important distinction of `CyclicBarrier` is that after a generation completes, the barrier automatically returns to a ready state for the next convergence. There is no need to call `reset()` after each normal phase.

For example, each worker executes four rounds:

```java
for (int round = 1; round <= 4; round++) {
    calculateRound(round);
    barrier.await();
    continueNextRound(round);
}
```

In each round, all parties must arrive at the same barrier. When the generation opens, each worker proceeds and can start the next round. If one worker exits the loop early or skips `await()` in a conditional branch, the other workers can get stuck at that generation.

### 4.1. Every generation must follow the same participation protocol

A barrier is created with a fixed number of parties. For each generation, ensure:

- All expected parties reach the barrier.
- Each party arrives only once in that generation.
- Parties agree on which work phase the current generation represents.
- No error branch silently skips the barrier while other parties keep waiting.

If the participant count changes from phase to phase, `CyclicBarrier` may not be the right choice; the `Phaser` API introduced in a later Java version provides more flexible party registration and deregistration.

## 5. Barrier action: work executed when the last party arrives

The second constructor lets you supply a `Runnable` as a barrier action. The action is executed by the last party to arrive at the barrier, before the waiting parties are released.

Applications can use the action to:

- Aggregate results produced by workers in the phase just finished.
- Compute shared data for the next phase.
- Record completion status of a simulation round.
- Update a result snapshot before all workers proceed.

Example:

```java
import java.util.concurrent.CyclicBarrier;

public class BarrierActionDemo {
    public static void main(String[] args) {
        final int[] partialResults = new int[3];

        Runnable combine = new Runnable() {
            public void run() {
                int total = 0;
                for (int value : partialResults) {
                    total += value;
                }
                System.out.println("Combined result: " + total);
            }
        };

        final CyclicBarrier barrier = new CyclicBarrier(3, combine);

        // Mỗi worker ghi vào một ô riêng trước khi gọi await().
        // Barrier action đọc các ô sau khi cả ba worker đã đến.
    }
}
```

The barrier action runs once per successfully opened generation. There is no guarantee a specific party will always be last; which thread runs the action depends on arrival order.

Keep the barrier action short and non-blocking. Do not call `await()` on the same barrier from within the barrier action: the action runs as part of opening the generation, so waiting on the same barrier again can prevent parties from ever being released. Also avoid calling external code that might wait back on a worker currently needing the barrier.

If the barrier action throws an unchecked exception, the generation is marked broken. The last party receives the exception from the action; the other waiting parties receive `BrokenBarrierException`.

## 6. Arrival index

`await()` returns an integer representing the party's arrival order in the generation:

- The first party to arrive receives index `parties - 1`.
- The last party to arrive receives index `0`.

This index can be used to pick one party to perform follow-up work after the barrier opens:

```java
int arrivalIndex = barrier.await();
if (arrivalIndex == 0) {
    // Party cuối cùng đến có thể thực hiện một công việc tiếp theo.
}
```

If work must occur before the other parties continue, place it in the barrier action. If performed after `await()` returns, other parties may already have resumed execution; do not treat the arrival index as a mechanism that holds the remaining parties back.

## 7. Full example: multiple workers computing in phases

The following example uses a pool with worker count equal to party count. Each worker computes one part of the result for each round, then converges. The barrier action aggregates the written partial results. The barrier is reused across multiple rounds.

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ParallelPhasesDemo {
    public static void main(String[] args) {
        final int workerCount = 3;
        final int rounds = 4;
        final int[] partialResults = new int[workerCount];

        Runnable combine = new Runnable() {
            public void run() {
                int total = 0;
                for (int value : partialResults) {
                    total += value;
                }
                System.out.println("Phase completed; total=" + total);
            }
        };

        final CyclicBarrier barrier =
                new CyclicBarrier(workerCount, combine);
        ExecutorService pool = Executors.newFixedThreadPool(workerCount);

        for (int i = 0; i < workerCount; i++) {
            final int workerId = i;
            pool.execute(new Runnable() {
                public void run() {
                    for (int round = 1; round <= rounds; round++) {
                        partialResults[workerId] =
                                calculate(workerId, round);

                        try {
                            int arrivalIndex =
                                    barrier.await(30, TimeUnit.SECONDS);
                            System.out.println("Worker " + workerId
                                    + " passed round " + round
                                    + ", arrivalIndex=" + arrivalIndex);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            return;
                        } catch (BrokenBarrierException ex) {
                            System.err.println("Barrier broken for worker "
                                    + workerId);
                            return;
                        } catch (TimeoutException ex) {
                            System.err.println("Worker " + workerId
                                    + " timed out at round " + round);
                            return;
                        }
                    }
                }
            });
        }

        pool.shutdown();
        try {
            if (!pool.awaitTermination(2, TimeUnit.MINUTES)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private static int calculate(int workerId, int round) {
        return (workerId + 1) * round;
    }
}
```

In the example:

1. Each worker writes its result to its own element in `partialResults`.
2. Each worker calls timed `await()` and waits for the other workers.
3. When the last party arrives, `combine` reads the elements and computes the sum.
4. The barrier opens, and workers proceed to the next round.
5. The process repeats for four generations.

The `partialResults` array is shared, but each worker writes only to its own slot in a phase. Writes prior to `await()` happen before the barrier action under `CyclicBarrier`'s memory consistency effect. The barrier action runs before workers continue after `await()`. Therefore, the action can read all workers' results for that phase without adding an extra lock solely to publish array elements in this example.

The order of log lines after `await()` is not fixed. The barrier only guarantees that parties have converged and the barrier action has finished before they continue; it does not order execution after the barrier.

The 30-second timeout in the example is an illustrative limit. Real applications should choose timeouts based on expected processing time and recovery policy. If a worker fails before reaching the barrier, the timeout keeps the remaining workers from waiting indefinitely.

## 8. Timeout and broken state

`await()` without a timeout can wait forever if a party is missing. Timed overload:

```java
int arrivalIndex = barrier.await(5, TimeUnit.SECONDS);
```

If the deadline expires before enough parties arrive:

- The expired party receives `TimeoutException`.
- The current generation is marked broken.
- Other parties waiting in that generation receive `BrokenBarrierException`.
- Subsequent `await()` calls also receive `BrokenBarrierException` until the barrier is reset.

Timeout does not recreate a dead worker and does not clean up unfinished work. It only helps detect that a generation cannot converge within the deadline.

### 8.1. A party failing before calling await

If a worker throws an exception or returns before calling `await()`, worker termination by itself does not automatically break the barrier. Other parties may keep waiting until:

- Another party is interrupted while waiting.
- Another party times out.
- The application calls `reset()`.

Therefore, if workers can fail before the barrier, there must be a timeout or a monitoring mechanism to cancel the related parties. Do not swallow exceptions and leave others waiting indefinitely.

## 9. Interruption and BrokenBarrierException

`await()` is an interruptible operation. If a party is interrupted while waiting:

- That party receives `InterruptedException`.
- The current generation is broken.
- Other waiting parties receive `BrokenBarrierException`.

This prevents other workers from continuing as if all parties had completed the phase. When catching `InterruptedException` in a worker, you typically restore the interrupt flag and exit:

```java
try {
    barrier.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} catch (BrokenBarrierException ex) {
    return;
}
```

Do not simply catch `BrokenBarrierException` and call `await()` again on the same broken barrier. Before reusing it, the application must coordinate generation recovery or create a new barrier according to the state of the workers.

## 10. reset(), isBroken(), and diagnostic information

State management methods:

| Method | Meaning |
| --- | --- |
| `reset()` | Breaks the current generation if needed and restores the barrier to a ready state for a new generation |
| `isBroken()` | Indicates whether the current generation is in the broken state |
| `getParties()` | Returns the originally configured number of parties |
| `getNumberWaiting()` | Returns the number of parties currently waiting at the barrier |

`reset()` is not a safe recovery mechanism for every algorithm. If parties are still waiting, they are released with `BrokenBarrierException`; workers must know the old generation was cancelled and start the new protocol together. If only one thread arbitrarily resets while other threads are still working, the application can produce phases that are out of sync in business logic.

`isBroken()` and `getNumberWaiting()` are useful for logs, metrics, or diagnostics. Do not use the result of `getNumberWaiting()` for correctness decisions because the waiter count can change immediately after reading.

## 11. Memory consistency of CyclicBarrier

`CyclicBarrier` specifies memory relationships between parties within the same generation:

1. Actions of a thread prior to calling `await()` happen before the barrier action.
2. Actions in the barrier action happen before actions following a successful `await()` in other threads.

This relationship allows the barrier to serve as both a control synchronization point and a data publication point between phases. Workers can write their partial results before `await()`, the barrier action aggregates them, and all workers read the aggregated result after the barrier opens.

This guarantee applies only to operations strictly before/after the synchronization point. If one thread continues modifying data after passing the barrier while another reads it, additional synchronization is needed. Nor does a barrier turn mutable objects into immutable ones.

## 12. Comparing CyclicBarrier with CountDownLatch

Both APIs support thread coordination, but their usage models differ:

| Criterion | `CyclicBarrier` | `CountDownLatch` |
| --- | --- | --- |
| Purpose | Multiple parties converge before proceeding together | One or more threads wait for a counter to reach 0 |
| Reusable | Yes, across multiple generations | No; once at 0 it cannot increase again |
| Who decrements the counter? | Arriving parties calling `await()` | Any thread calling `countDown()` |
| Must the signaling thread wait? | Yes; parties calling `await()` wait for the barrier to open | No; `countDown()` returns immediately |
| Participant count | Fixed when creating the barrier | Initial count is fixed, but threads calling countDown can vary |
| Action when condition is met | Can run a barrier action | No built-in barrier action |
| Typical scenario | Multiple workers iterating in phases | Main thread waiting once for tasks to finish |

For example, use `CountDownLatch` when the main thread waits once for five independent tasks to finish. Use `CyclicBarrier` when five workers must finish phase 1, converge together, then continue to phase 2 and repeat.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Configuring more parties than tasks that can run concurrently | Workers occupy the pool and wait, remaining parties never get to run | Ensure the pool has enough workers for parties or organize scheduling differently |
| A worker skips `await()` in a phase | Other workers wait forever or time out | Ensure every party passes the same barrier in every generation |
| Using `await()` without timeout when workers can fail | Other workers may wait indefinitely | Choose a timeout and cancellation/recovery policy |
| Assuming a worker throwing an exception before `await()` breaks the barrier | Other parties may still keep waiting | Report error, interrupt related parties, or use timeout |
| Calling `reset()` routinely after every phase | Can break an active generation | Let the barrier advance generations automatically upon successful convergence |
| Calling `await()` from the barrier action | Can wait on the very generation not yet opened | Do not wait on the same barrier inside the action |
| Barrier action runs too long | All parties are held back longer | Keep the action short or move heavy processing to another phase |
| Assuming arrival index 0 runs before all other workers | Other parties are also released after the action | Use a barrier action if work must finish before opening the barrier |
| Catching exceptions and continuing as if the barrier were healthy | Workers may become misaligned in generations | Stop or coordinate reset/new barrier creation |
| Using `getNumberWaiting()` as a synchronization condition | Result can become stale immediately after reading | Use `await()` itself for synchronization |

## 14. When should CyclicBarrier be used?

`CyclicBarrier` fits when the worker count is stable and the work has repeating phases:

- Simulating multiple agents across time steps.
- Parallel computation where each worker processes a data region and converges to aggregate.
- Round-based pipelines where each stage needs the results of all workers from the previous stage.
- Concurrency testing where multiple threads must start a step after all are ready.

Do not use a barrier just to wait once for a task to finish; `Future.get()` or `CountDownLatch` usually expresses intent more clearly. If parties need to register or leave dynamically across phases, consider `Phaser` (an API added after Java 5) instead of trying to adjust `CyclicBarrier`'s party count.

## 15. Self-check exercises

1. Create a `CyclicBarrier(4)` and four workers. Describe what happens when three workers have called `await()` but the last worker has not arrived.
2. Have each worker run three rounds and call `await()` at the end of each round. Is `reset()` needed between rounds? Explain generations.
3. Write a barrier action summing the results of four workers. By what relationship is data written before `await()` visible to the action?
4. `await()` returns an arrival index. What value does the last party receive, and why should it not replace a barrier action for work that must finish before other parties continue?
5. One party times out. Which exceptions do that party and the remaining parties receive?
6. A worker is interrupted while waiting. Describe the barrier state and how other waiters react.
7. A worker throws an exception before calling `await()`. Why might the remaining workers still wait?
8. Explain why a two-thread pool is unsuitable for three tasks that all must wait at `CyclicBarrier(3)` if the first two tasks occupy all workers.
9. Compare `CyclicBarrier` with `CountDownLatch` in a scenario waiting once for service initialization tasks to finish.
10. When participants change across generations, why might `Phaser` be more suitable?

## 16. Principles for modern Java

- Use `CyclicBarrier` when a fixed group of parties must converge at the end of each phase and proceed across multiple phases.
- Ensure all parties pass through the barrier once per generation.
- Configure the executor with enough capacity to run converging parties concurrently.
- Use a barrier action for short work that must finish before parties continue.
- Choose a timeout if workers can fail or fail to reach the barrier.
- Treat `InterruptedException`, `TimeoutException`, and `BrokenBarrierException` as real control-flow branches.
- Call `reset()` only when parties have coordinated moving to a new generation.
- Use memory consistency effects to publish results between phases, while still synchronizing modifications occurring outside the barrier point.
- Choose `CountDownLatch` for one-time wait events; consider `Phaser` when party count changes dynamically.

## References

- [Java SE 25 API – CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html) — constructors, await, barrier action, generation, reset, and memory consistency effects.
- [Java SE 25 API – CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — one-time wait coordination between threads.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — execution management and worker pool lifecycle.
- [Java SE 25 API – Phaser](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Phaser.html) — multi-phase synchronization with dynamic party registration/deregistration.
