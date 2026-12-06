# Barrier Actions and Phase Completion

## 1. Why is an action needed when threads arrive at a barrier together?

In a multi-stage workflow, workers can process data independently and then must synchronize before moving to the next stage. For example, each worker computes part of a report; once all finish, the system needs to merge results, check conditions, and publish shared state.

`CyclicBarrier` supports a reusable synchronization point across groups of threads. It also allows registering a **barrier action**: an action executed once when all parties have reached the barrier, before the threads are released to proceed.

`Phaser` (added in Java 7) extends the phase synchronization model, supporting dynamic party counts and an `onAdvance` hook to run logic when a phase is about to complete. This is a standard API still in use; this section is clearly distinguished from Java 5 APIs.

This lesson belongs to the **Task Coordination** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on when a barrier action runs, how phase results are handled, phase lifecycles, errors when a barrier breaks, and how to design short, safe completion actions when multiple threads participate.

## 2. CyclicBarrier's barrier action

`CyclicBarrier` is created with a fixed number of parties and can accept a `Runnable` as the barrier action:

~~~java
import java.util.concurrent.CyclicBarrier;

Runnable action = new Runnable() {
    public void run() {
        combineResults();
    }
};

CyclicBarrier barrier = new CyclicBarrier(4, action);
~~~

Each party calls `await()` when it finishes its work. When the last party arrives:

1. The barrier receives the required number of arrivals for the current generation.
2. The barrier action runs exactly once for that generation.
3. When the action completes normally, the waiting parties are released.
4. The barrier transitions to the next generation and can be reused.

The barrier action runs in the thread that trips the barrier, namely the last thread to arrive. It does not run on a separate executor and does not by default run on a dedicated thread.

Therefore, if the action takes a long time, the last thread to arrive at the barrier bears all that execution time while the remaining parties keep waiting. Keep the action short and time-bounded, and avoid I/O or operations that may wait for a long time.

## 3. Example: merging results after each computation round

Suppose four workers compute four parts of the same report. Once all finish, the barrier action sums the parts:

~~~java
import java.util.concurrent.CyclicBarrier;

public class BarrierActionDemo {

    private static final int WORKERS = 4;
    private static final int[] partials = new int[WORKERS];
    private static int total;

    public static void main(String[] args) {
        Runnable mergeAction = new Runnable() {
            public void run() {
                int sum = 0;
                for (int i = 0; i < partials.length; i++) {
                    sum += partials[i];
                }
                total = sum;
                System.out.println("Tổng chặng: " + total);
            }
        };

        final CyclicBarrier barrier =
            new CyclicBarrier(WORKERS, mergeAction);

        for (int i = 0; i < WORKERS; i++) {
            final int workerId = i;

            Thread worker = new Thread(new Runnable() {
                public void run() {
                    try {
                        partials[workerId] = calculate(workerId);
                        barrier.await();
                        System.out.println(
                            "Worker " + workerId + " tiếp tục"
                        );
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } catch (Exception e) {
                        reportFailure(workerId, e);
                    }
                }
            });

            worker.start();
        }
    }

    private static int calculate(int workerId) {
        return (workerId + 1) * 10;
    }

    private static void reportFailure(int workerId, Exception error) {
        System.err.println("Worker " + workerId + " thất bại: " + error);
    }
}
~~~

The example illustrates that a barrier action can aggregate data produced by workers before they continue. In real applications, handle interruption and task errors according to an explicit policy; do not merely log an error and leave the remaining workers waiting indefinitely at the barrier. Coordinate group cancellation or set a timeout for the stage.

### Why does the barrier action see data written by workers?

The memory consistency contract of `CyclicBarrier` specifies: actions prior to a party calling `await()` happen-before the barrier action; the barrier action in turn happens-before actions following a successful `await()` in other parties.

This happens-before relationship allows the barrier action to read partial results workers wrote before reaching the barrier, and workers after the barrier to observe data published by the action. All parties must follow the same protocol; do not write data after calling `await()` and expect the action to wait for that write.

## 4. Which thread runs the barrier action and when?

The barrier action is run by the last party that brings the arrival count to the threshold. It runs synchronously inside that party's `await()` call.

Consequences:

- The last party does not return from `await()` until the action completes.
- Other parties keep waiting until the action completes.
- The action can access results published by parties prior to `await()`.
- The action must not assume it is running on the main thread or a specific executor.
- If the action throws an exception, the current generation is marked broken.

Do not use a barrier action to launch a task and wait for that task if it needs this same barrier to open in order to proceed. For instance, the action must not submit workers to an exhausted pool and call `Future.get()` if the submitted tasks need the current party to exit the barrier. That creates a circular wait that can hang the entire process.

## 5. What should a barrier action do?

A barrier action fits short work that occurs once when a generation completes:

- Merging previously prepared partial results.
- Checking invariants across partial results.
- Updating an aggregate state for the next stage.
- Incrementing a completed-stage counter.
- Choosing the next execution branch based on the combined result.
- Recording a lightweight metric for completion time or status.

What to avoid:

- Synchronous network or database calls.
- Waiting on a `Future`, `CountDownLatch`, or another barrier if involved workers are still blocked.
- Unbounded loops or unbounded computation.
- Calling `await()` recursively on the same barrier.
- Throwing exceptions as a normal way to signal business state.

If completion work requires I/O, you can record the status or create a brief snapshot at the barrier, and then let another component perform the I/O under bounded limits. Ensure snapshot data is immutable or properly protected after leaving the barrier.

## 6. Failing barrier action: BrokenBarrierException

A `CyclicBarrier` can enter the broken state if a party leaves its wait in a way that prevents the generation from completing, for example:

- A waiting party is interrupted.
- A party calls `await()` with a timeout and times out.
- The barrier action throws an exception.
- The barrier is `reset()` while parties are waiting.

When the action throws an exception, the thread executing the action receives that exception; the other waiting parties receive `BrokenBarrierException`. The barrier does not release parties as in a successful generation.

Handling example:

~~~java
try {
    barrier.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    handleCancellation();
} catch (BrokenBarrierException e) {
    handleBrokenGeneration();
}
~~~

If using `await(timeout, unit)`, also handle `TimeoutException`.

Do not treat `BrokenBarrierException` as a sign of "arriving at the barrier normally". It indicates the generation did not complete according to protocol. The application must decide whether to cancel the entire stage, start a new generation, or recover data in a controlled manner.

### Exceptions in the barrier action

A barrier action is normally a `Runnable`, which does not declare checked exceptions. If the action encounters a business error, pick a clear policy:

- Convert the error into a failure state stored in a thread-safe shared location.
- Throw an unchecked exception if the generation cannot continue.
- Record appropriate metrics/logs, while avoiding synchronous logging that prolongs waiting at the barrier.

Do not swallow exceptions and let workers proceed with incomplete aggregated data.

## 7. Timeouts and interruption at the barrier

You can wait at a barrier with a timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    int arrivalIndex = barrier.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    cancelCurrentWork();
} catch (TimeoutException e) {
    handleMissingParty();
} catch (BrokenBarrierException e) {
    recoverGeneration();
}
~~~

If a timeout occurs, the barrier becomes broken for the current generation and other waiting parties also receive `BrokenBarrierException`. A party interrupted while waiting can also break the generation.

The timeout should reflect the stage deadline. If each worker sets a different timeout length, a worker with a shorter timeout can break the generation before the remaining workers arrive. Unify the timeout and cancellation policy across the entire group.

If you need an overall deadline across multiple operations, use `System.nanoTime()` to measure elapsed time and pass the remaining time to `await(timeout, unit)`; do not grant the full time budget again on every retry.

## 8. Arrival index: identifying the last party

`await()` returns an integer arrival index. The first party to arrive receives index `getParties() - 1`; the last party to arrive receives index `0`.

Example:

~~~java
int arrivalIndex = barrier.await();

if (arrivalIndex == 0) {
    // Party này là party cuối cùng đến barrier.
}
~~~

You can use the index to run an operation performed only by the last party, though when a barrier action is available it is usually cleaner to put shared post-arrival logic in the action. If checking the index manually, ensure code does not accidentally run different aggregation tasks or run one multiple times.

Do not confuse the arrival index with worker ID, thread creation order, or work completion order. It only describes the party's arrival position in that generation.

## 9. CyclicBarrier can be reused across stages

After the barrier action runs successfully and parties are released, `CyclicBarrier` automatically transitions to a new generation. The same barrier can be used inside a loop:

~~~java
final CyclicBarrier barrier =
    new CyclicBarrier(workerCount, mergeCurrentRound);

for (int round = 0; round < rounds; round++) {
    calculateRound(round);
    barrier.await();
}
~~~

Each round must have the exact number of parties reach the barrier. If a worker skips a round or calls `await()` more times than other workers, parties can get paired into the wrong generation or wait forever in a generation with insufficient arrivals.

The barrier does not label business stages itself. If workers process multiple rounds, the application must manage round numbers and corresponding partial data so results from two generations are not mixed.

### Do not reset automatically to mask coordination bugs

`reset()` returns the barrier to its initial state and causes parties currently waiting in the old generation to receive `BrokenBarrierException`. Use `reset` as an intentional recovery operation, not periodically to avoid timeouts or missing parties. Before reusing after a reset, coordinate so old workers no longer send arrivals for the previous stage.

## 10. Phaser: coordinating phases with changing party counts

`Phaser` was added in Java 7. It extends the barrier model by dividing execution into phases and allowing parties to register or deregister at runtime.

Key methods:

| Method | Meaning |
|---|---|
| `register()` | Registers one additional party |
| `bulkRegister(n)` | Registers multiple parties |
| `arrive()` | Signals arrival at the current phase without waiting for phase advance |
| `arriveAndAwaitAdvance()` | Signals arrival and waits for the next phase |
| `arriveAndDeregister()` | Signals arrival and leaves subsequent phases |
| `awaitAdvance(phase)` | Waits for the specified phase to advance |
| `awaitAdvanceInterruptibly(phase)` | Waits interruptibly or with timeout |
| `onAdvance(phase, registeredParties)` | Customizable hook when a phase is about to advance |

Phaser fits when the worker count changes between stages, or when a process has multiple steps where each step requires all registered parties to finish before continuing.

Unlike `CyclicBarrier`, `Phaser` does not require a fixed number of parties for its entire lifetime. Parties can register dynamically or deregister when no longer participating in later phases.

## 11. onAdvance: action when a phase completes

`Phaser` provides a protected method `onAdvance(int phase, int registeredParties)` so subclasses can customize behavior when the current phase is about to transition to the next phase.

The method is invoked by the party whose arrival completes the phase. Two parameters:

- `phase`: current phase number, starting at 0.
- `registeredParties`: number of parties still registered at the time of advance.

If `onAdvance` returns `true`, the phaser terminates after that advance. If it returns `false`, the phaser proceeds to the next phase. The default implementation terminates when `registeredParties` equals 0.

Example stopping after three phases:

~~~java
import java.util.concurrent.Phaser;

final class WorkPhaser extends Phaser {
    private final int maxPhases;

    WorkPhaser(int parties, int maxPhases) {
        super(parties);
        this.maxPhases = maxPhases;
    }

    protected boolean onAdvance(
            int phase,
            int registeredParties) {

        System.out.println(
            "Hoàn tất phase " + phase
            + ", parties=" + registeredParties
        );

        return registeredParties == 0
            || phase + 1 >= maxPhases;
    }
}
~~~

With `maxPhases = 3`, phases 0, 1, and 2 complete; when phase 2 advances, the hook returns `true` and the phaser enters the terminated state.

`onAdvance` is a synchronous hook running in the thread triggering the advance. Keep it short and do not wait for another party to arrive at the current phase; all parties have already had to arrive for the hook to be called. Do not use the hook to run long-running work or I/O.

## 12. Phaser example with workers running multiple phases

~~~java
import java.util.concurrent.Phaser;

public class PhaserDemo {

    static final class Worker implements Runnable {
        private final int id;
        private final Phaser phaser;

        Worker(int id, Phaser phaser) {
            this.id = id;
            this.phaser = phaser;
        }

        public void run() {
            try {
                for (int phase = 0; phase < 3; phase++) {
                    doPhaseWork(id, phase);
                    int nextPhase = phaser.arriveAndAwaitAdvance();

                    if (nextPhase < 0) {
                        return;
                    }
                }
            } finally {
                phaser.arriveAndDeregister();
            }
        }
    }

    public static void main(String[] args) {
        final int workers = 3;
        Phaser phaser = new Phaser(workers);

        for (int i = 0; i < workers; i++) {
            new Thread(new Worker(i, phaser)).start();
        }
    }

    private static void doPhaseWork(int workerId, int phase) {
        System.out.println(
            "Worker " + workerId + " xử lý phase " + phase
        );
    }
}
~~~

The example illustrates the worker lifecycle. Because `Phaser` is initialized with exactly three parties, each worker is a registered party. In this example, each worker runs three phases and then `finally` calls `arriveAndDeregister()` to leave the phaser.

When using the `WorkPhaser` subclass from the previous section, the hook can terminate the phaser after the configured number of phases. When the phaser is terminated, `arriveAndAwaitAdvance()` can return a negative phase number; workers should check the return value if continuing to subsequent phases depends on phaser state.

Do not call `arriveAndDeregister()` in `finally` after a worker has already deregistered earlier on another branch; each party must deregister strictly matching its registered lifecycle. Design a single exit path or track registration state explicitly.

## 13. Differences between barrier action and onAdvance

Both hooks run when the group reaches the synchronization point, but they belong to two different abstractions:

| Criterion | `CyclicBarrier` barrier action | `Phaser.onAdvance` |
|---|---|---|
| API | Java 5 | Java 7 |
| Model | Barrier with fixed party count | Phaser with registerable/deregisterable parties |
| Timing | When the last party calls `await()` | When the last party causes the phase to advance |
| Declaration | Pass a `Runnable` to the constructor | Override a protected method |
| Return value | None | `true` to terminate, `false` to continue |
| Reusability | Automatically advances generation after action succeeds | Automatically advances phase if hook does not terminate |
| Best suited for | Fixed group with a merge operation per round | Multi-phase workflow with changing party counts or stop condition |

Do not treat `onAdvance` as merely a renamed copy of a barrier action. It also controls phaser lifecycle and receives the phase number and registered party count to make termination decisions.

If the party count is fixed and each round only needs to merge results, `CyclicBarrier` is usually simpler. If the party count varies across multiple phases and a hook must decide termination, `Phaser` fits better.

## 14. Visibility and publishing results across phases

Synchronization mechanisms do not only make threads wait at the right time; they also establish memory consistency relationships under the API contract.

With `CyclicBarrier`, actions before `await()` in a party happen before the barrier action; the barrier action happens before actions following a successful `await()` in other parties.

With `Phaser`, actions prior to arrival happen before phase advance; phase advance happens before actions after another party finishes waiting for the corresponding advance.

For example, a worker writes its partial result before arriving; the aggregation hook can read that result; workers in the next phase can use the published result. However, all data must be accessed under the proper synchronization protocol. A thread must not write relevant data after arrival and expect the current hook to see that write.

If the result is a mutable object shared across multiple phases, clearly define which phase may modify it and which phase only reads it. A barrier does not turn mutable objects into immutable ones.

## 15. Handling a party failure across the entire stage

A barrier only knows whether a party arrived, was interrupted, or timed out; it does not know whether a worker computed a valid result. If a worker fails before reaching the barrier, the remaining parties can wait forever unless there is a timeout or cancellation protocol.

A sound design needs:

- A deadline per stage or an overall deadline.
- A way to report worker failures to the coordinator.
- A way to cancel or mark the stage failed.
- A way to handle workers currently waiting at the barrier.
- Cleanup of resources and partial data.
- A policy for retries or starting a new generation/phase.

Do not let a worker merely log an error and exit while other workers keep waiting for enough parties. Ensure every error path emits a coordination signal, such as interrupting remaining workers, timing out the barrier, or using a safely published failure state.

With `Phaser`, a party finishing early can call `arriveAndDeregister()` to reduce the party count for subsequent phases. If the party still needs to report arrival for the current phase before leaving, use the proper combined operation according to contract; do not deregister arbitrarily while other parties depend on the registered count.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Barrier action performs long I/O | Last party and other parties are all held at the barrier | Keep action short; move I/O to a separate step |
| Assuming action runs on a separate executor | Wrong assumptions about thread and context | Remember action runs on the last party arriving at the barrier |
| Action throws exception but workers proceed as if successful | Stage data may be incomplete | Handle broken generation and clear cancellation/recovery |
| One party skips `await()` | Other parties may wait forever | Timeouts and group-wide cancellation protocol |
| Calling `await()` recursively in barrier action | Self-waiting on a barrier that cannot yet open | Do not await the same barrier inside the action |
| Using arrival index as worker ID | Confusing arrival order with worker identity | Use index only to identify arrival order |
| Resetting barrier to mask missing parties | Old generation breaks and errors become hard to trace | Reset only as a coordinated recovery operation |
| Mixing data from two generations | Incorrect aggregated results | Tag data with round/stage number and manage lifecycle |
| `onAdvance` performs long-running work | Last party holds up phase advance for a long time | Hook must do only short, non-blocking work |
| Forgetting to check negative phase after termination | Workers may continue erroneously after phaser terminates | Check advance result and `isTerminated()` |
| Deregistering a party multiple times | Wrong party count or state error | Explicitly manage registration/deregistration lifecycle |
| Thinking barrier protects mutable objects at all times | Races can occur after passing the barrier | Enforce per-phase ownership or separate synchronization |

## 17. Practice example: multiple stages with an aggregation step

A pipeline has three workers, each computing one part for each stage. The barrier action aggregates results after each stage and prepares state for the next stage:

~~~java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.TimeoutException;

public class MultiStageBarrier {

    private static final int PARTIES = 3;
    private static final int STAGES = 4;
    private static final int[] partial = new int[PARTIES];
    private static volatile int stageTotal;

    public static void main(String[] args) {
        final CyclicBarrier barrier = new CyclicBarrier(
            PARTIES,
            new Runnable() {
                public void run() {
                    int sum = 0;
                    for (int i = 0; i < partial.length; i++) {
                        sum += partial[i];
                    }
                    stageTotal = sum;
                    System.out.println(
                        "Stage hoàn tất, total=" + stageTotal
                    );
                }
            }
        );

        for (int i = 0; i < PARTIES; i++) {
            final int id = i;
            new Thread(new Runnable() {
                public void run() {
                    try {
                        for (int stage = 0; stage < STAGES; stage++) {
                            partial[id] = calculate(id, stage);
                            barrier.await(10, TimeUnit.SECONDS);
                            consumeStageTotal(stageTotal);
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } catch (BrokenBarrierException e) {
                        reportBrokenStage(id);
                    } catch (TimeoutException e) {
                        reportTimeout(id);
                    }
                }
            }).start();
        }
    }

    private static int calculate(int worker, int stage) {
        return (worker + 1) * (stage + 1);
    }

    private static void consumeStageTotal(int total) {
        // Dùng kết quả đã được barrier action công bố.
    }

    private static void reportBrokenStage(int worker) {
        // Báo coordinator rằng generation đã bị phá vỡ.
    }

    private static void reportTimeout(int worker) {
        // Báo coordinator và hủy/khôi phục chặng.
    }
}
~~~

The example shows that the barrier can be reused many times and the action runs once after each stage. The `partial` array has one slot per worker; each worker writes only its own slot before awaiting. The barrier action reads the slots only after all parties have arrived.

In real applications, design group-wide cancellation when a worker fails to avoid leaving remaining workers waiting unnecessarily for timeouts. `stageTotal` is declared volatile so the example highlights result publication, even though the barrier's happens-before relationship already covers parties after a successful await. Also ensure each worker runs only once per stage and does not overwrite its slot while the action is aggregating.

## 18. Self-check exercises

### Exercise 1 — Barrier action timing

A `CyclicBarrier` has four parties and a barrier action. How many times does the action run when all four parties call `await()` successfully once?

**Answer:** Once for that generation. The action is run by the last party arriving at the barrier, before the parties are released.

### Exercise 2 — Action execution thread

Does the barrier action run on a separate thread created by `CyclicBarrier`?

**Answer:** No. It runs synchronously on the thread of the last party to reach the barrier.

### Exercise 3 — Exception in the action

If the barrier action throws an unchecked exception, what do the other waiting parties receive?

**Answer:** The generation becomes broken; the party running the action receives the exception, and the other waiting parties receive `BrokenBarrierException`.

### Exercise 4 — Arrival index

What arrival index does the last party to reach the barrier receive?

**Answer:** `0`. The first party to arrive receives `getParties() - 1`.

### Exercise 5 — Reusability

After a successful generation, is it necessary to create a new `CyclicBarrier` for the next round?

**Answer:** No. `CyclicBarrier` automatically advances to a new generation and can be reused as long as parties continue following the same protocol.

### Exercise 6 — Phaser hook

What does `Phaser.onAdvance(phase, registeredParties)` returning `true` mean?

**Answer:** The phaser terminates after that advance. Operations waiting on phases should check the terminated state.

### Exercise 7 — Party leaving early

A worker will not participate in the next phases of a `Phaser`. What should it do so the party count is adjusted?

**Answer:** Call `arriveAndDeregister()` according to the party lifecycle to report arrival for the current phase and leave subsequent phases.

### Exercise 8 — Choosing the abstraction

A group has a fixed number of workers and needs to merge results after each round. Should you start with `CyclicBarrier` or `Phaser`?

**Answer:** `CyclicBarrier` is usually simpler. Use `Phaser` when dynamic party registration/deregistration or a phase hook with a termination condition is needed.

## 19. Takeaways for modern Java

**The barrier action is the completion step of a `CyclicBarrier` generation; `Phaser.onAdvance` is the hook executed when a phase advances.** The barrier action runs exactly once on the last party to arrive, before parties are released. If the action throws an exception, the generation breaks; parties must handle the error and recover according to a shared protocol.

Keep actions and `onAdvance` short, avoid long I/O, and do not wait on another party that needs this barrier/phase to open in order to proceed. Use timeouts, interruption, and error reporting to prevent one worker silently exiting and leaving the whole group waiting forever. Tie data to the generation or phase so results from different stages are not mixed.

`CyclicBarrier` suits fixed party groups and is reusable. `Phaser` (Java 7+) suits changing party counts and multi-phase workflows; return `true` from `onAdvance` to terminate the phaser. Both provide memory consistency relationships across the synchronization point, but neither replaces designing ownership, failure states, and shared data lifecycles.
