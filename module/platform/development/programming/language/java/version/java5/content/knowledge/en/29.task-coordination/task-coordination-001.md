# Distinguishing Completion Latches, Permits, and Phased Barriers

## 1. Different thread coordination mechanisms solve different problems

In multithreaded applications, sometimes a thread needs to wait for a group of tasks to finish, sometimes the system must limit how many tasks can access a resource simultaneously, and sometimes multiple workers must finish a stage together before moving on to the next stage. These situations all involve waiting, but their synchronization semantics are different.

Java provides dedicated utilities in `java.util.concurrent`:

- `CountDownLatch`: wait once for an event or a group of tasks to complete.
- `Semaphore`: manage a number of permits to limit how many threads can enter a region or use a resource at the same time.
- `CyclicBarrier`: force a group with a fixed number of parties to converge at a point and then proceed together; reusable across multiple rounds.
- `Phaser`: phase-based synchronization where parties can register or deregister at runtime; added in Java 7.

These APIs remain supported and useful in modern Java. This lesson focuses on how to choose the right mechanism based on coordination contract, lifecycle, timeout, interruption, and memory visibility. The main examples use APIs available since Java 5; the Phaser section is clearly marked as a Java 7+ API.

After this lesson, you can:

- Distinguish completion waiting, concurrency limiting, and phase-based convergence.
- Choose CountDownLatch, Semaphore, CyclicBarrier, or Phaser depending on the scenario.
- Understand that countDown counts, permit counts, and party counts have different meanings.
- Handle interruption, timeout, cancellation, and failure.
- Design synchronization lifecycles so no thread waits forever.
- Explain the memory consistency effects of coordination mechanisms.
- Identify deadlocks caused by missing parties or unreturned semaphore permits.
- Combine these utilities with ExecutorService without creating unnecessary threads.

## 2. Quick comparison table

| Need | Utility | Core question | Reusable? |
| --- | --- | --- | --- |
| Wait for multiple tasks to complete or wait for a one-time signal | `CountDownLatch` | How many more events must occur before proceeding? | No; the count only decreases to 0 |
| Limit concurrent access count | `Semaphore` | How many permits remain to start work? | Yes; permits can be acquired/released multiple times |
| Multiple workers must arrive at a point together in each round | `CyclicBarrier` | Have all parties for this round arrived? | Yes; the barrier advances to the next generation once enough parties arrive |
| Multiple phases with flexible party registration/deregistration | `Phaser` | Have all participating parties completed the current phase? | Yes; supports registration and deregistration |

Examples:

- 5 tasks must finish before aggregating results: use CountDownLatch or wait on the corresponding Futures.
- Allow at most 8 concurrent requests to a partner service: use a Semaphore with 8 permits.
- 4 workers compute parts of a simulation and must wait for each other after each round: use CyclicBarrier.
- A multi-phase pipeline where workers join or finish based on data: consider Phaser.

Do not choose a utility simply because its method name contains `await`. Identify who is waiting for whom, what condition unblocks the wait, and what happens if a member fails or never arrives.

## 3. CountDownLatch: waiting for an event to complete

`CountDownLatch` is initialized with a non-negative count. A thread calling `await()` waits until the count reaches 0. Other threads call `countDown()` to decrement the count; when the count reaches 0, waiting threads are awakened and subsequent `await` calls return immediately.

~~~java
CountDownLatch completed = new CountDownLatch(3);

// Mỗi task gọi completed.countDown() đúng một lần khi hoàn tất.
completed.await();
~~~

Characteristics:

- The count only decreases; it never increases again.
- A latch opens only once; there is no reset.
- Multiple threads can wait on the same latch concurrently.
- `countDown()` does not wait and does not require the calling thread to hold a lock.
- Calling `countDown()` when the count is already 0 does not make the count negative.
- `await()` can be interrupted; the timeout overload returns a boolean indicating whether the latch opened.

CountDownLatch does not store task results. If you need the return value or exception of each task, keep its Future and call `get()`, or use a separate result structure. A latch only answers the question "have all completion signals arrived?"

## 4. Example: waiting for a group of tasks to finish before aggregating

A service needs to load data from three independent sources. The coordinator thread only aggregates after all three tasks report completion. Use CountDownLatch for waiting, while results and errors are stored separately.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class LoadCoordinator {
    public static void main(String[] args) throws Exception {
        final CountDownLatch done = new CountDownLatch(3);
        final AtomicReference<Throwable> failure =
                new AtomicReference<Throwable>();

        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            for (int i = 0; i < 3; i++) {
                final int source = i;

                executor.execute(new Runnable() {
                    public void run() {
                        try {
                            loadSource(source);
                        } catch (RuntimeException error) {
                            failure.compareAndSet(null, error);
                        } finally {
                            done.countDown();
                        }
                    }
                });
            }

            boolean completed = done.await(10, TimeUnit.SECONDS);
            if (!completed) {
                throw new IllegalStateException("Loading timed out");
            }

            Throwable error = failure.get();
            if (error != null) {
                throw new IllegalStateException("A source failed", error);
            }

            mergeResults();
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    private static void loadSource(int source) {
        System.out.println("load source " + source);
    }

    private static void mergeResults() {
        System.out.println("merge results");
    }
}
~~~

Key points:

- The latch is created with count 3 because exactly three tasks must report completion.
- Each task calls `countDown` in `finally` so both success and failure count as finished.
- If `countDown` is only called on success, a failing task can cause the coordinator thread to wait forever.
- Timeout gives the coordinator thread an exit path when a task hangs.
- The latch does not cancel tasks on timeout; `finally` actively shuts down the executor.
- In a real application, you need to determine whether `shutdownNow` is appropriate and whether the tasks cooperate with interrupts.

The example stores RuntimeException to illustrate that the latch only counts completion. Serious errors must be reported according to their own policy; do not catch and ignore every Throwable and continue processing as if nothing went wrong.

## 5. CountDownLatch is also used as a start gate

Another use case is creating a latch with count 1 to hold multiple workers at the starting line. The coordinator opens the gate only after finishing preparation of shared state.

~~~java
final CountDownLatch startGate = new CountDownLatch(1);

Runnable worker = new Runnable() {
    public void run() {
        try {
            startGate.await();
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
};

// Submit các worker trước.
// Khi dữ liệu, cấu hình và tài nguyên đã sẵn sàng:
startGate.countDown();
~~~

A start gate prevents workers from starting too early while the coordinator is still initializing resources. This is still a one-shot latch; once the count reaches 0, all waiting workers are allowed to proceed.

If you need to open and close across multiple rounds, CountDownLatch is unsuitable because it cannot be reset. Choose CyclicBarrier, Phaser, or another coordination protocol depending on requirements.

## 6. Semaphore: limiting concurrent access count

`Semaphore` manages a number of permits. A thread calls `acquire()` to obtain a permit; if no permit is available, the thread must wait until another thread calls `release()`. The constructor takes the initial permit count and an optional fairness setting.

~~~java
Semaphore permits = new Semaphore(4);

permits.acquire();
try {
    accessLimitedResource();
} finally {
    permits.release();
}
~~~

If there are 4 permits, at most 4 threads can hold permits simultaneously. Semaphore does not count tasks that need to finish; it manages currently granted access rights.

Commonly used APIs:

- `acquire()` obtains one permit, waiting if none is available, and can be interrupted.
- `acquire(int n)` obtains multiple permits.
- `tryAcquire()` attempts to acquire immediately without waiting.
- `tryAcquire(timeout, unit)` waits up to a bounded time.
- `release()` returns a permit.
- `availablePermits()` views the current number of permits; this is an instantaneous observation and should not be used for check-then-act decisions instead of `acquire`.
- `drainPermits()` acquires all currently available permits for the caller; use carefully because it can alter access rights for other threads.

Semaphore can be used as a concurrency limit for a connection pool, partner API, heavy decoder, or resource-consuming section. It does not create a pool itself, does not manage resource lifecycles, and does not guarantee requests complete within a deadline.

## 7. Example: limiting maximum in-flight requests to an external service

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PartnerClient {
    private final Semaphore permits = new Semaphore(8, true);

    public String call(String request) throws InterruptedException {
        boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new IllegalStateException("Partner capacity is busy");
        }

        try {
            return invokePartner(request);
        } finally {
            permits.release();
        }
    }

    private String invokePartner(String request) {
        return "response for " + request;
    }
}
~~~

With 8 permits, at most 8 calls can hold permits concurrently. The 9th call waits at most 200 ms; if it cannot acquire a permit, the application returns an overload error or applies a fallback.

Using the `acquired` boolean ensures `release` is only called when `acquire` succeeded. Calling `release` in `finally` even when not acquired can increase permits beyond the initial configuration, breaking the concurrency limit.

In production code, network calls need their own timeouts. Semaphore limits concurrent calls, but does not limit how long a single call holds a permit. If a request hangs indefinitely, the permit can be held forever and new requests will be blocked.

## 8. Semaphore is not a rate limiter

Semaphore limits the number of concurrent operations, not the number of operations per second.

For example, 5 permits allow at most 5 requests running at the same time. If each request completes in 1 ms, the system can still execute thousands of requests per second. This differs from a requirement of "at most 100 requests per second".

| Requirement | Mechanism |
| --- | --- |
| At most 5 concurrent requests | Semaphore(5) |
| At most 100 requests in one second | Rate limiter/token bucket or time-based regulator |
| At most 20 database connections borrowed at once | Semaphore or dedicated connection pool |
| Wait until 4 tasks complete | CountDownLatch(4) |
| 4 workers must arrive together at the end of each round | CyclicBarrier(4) |

Do not try to use Semaphore by acquiring and sleeping for a fixed interval to simulate a rate limit. That approach makes bursts, fairness, and permit issuance timing hard to control. Choose a dedicated rate limiting algorithm if the requirement is time-based rate limiting.

## 9. Permits must be returned exactly once

Semaphore does not bind a permit to the thread that acquired it. One thread can acquire and another thread can release; this differs from `Lock`/`ReentrantLock`, which requires the owning thread to unlock.

That flexibility is useful when access rights are handed off, but it is also error-prone:

- Forgetting to release leaks permits and permanently reduces capacity.
- Releasing twice increases permits beyond the initial count.
- Releasing even when acquire failed breaks the limit.
- An exception before entering `try/finally` can prevent a permit from being returned.
- Unclear permit ownership makes lifecycle code hard to review.

Safe pattern:

~~~java
permits.acquire();
try {
    useResource();
} finally {
    permits.release();
}
~~~

With `tryAcquire`:

~~~java
boolean acquired = permits.tryAcquire();
if (!acquired) {
    return;
}

try {
    useResource();
} finally {
    permits.release();
}
~~~

If a permit represents a concrete resource such as a connection, prefer using a connection pool with dedicated acquire/release and lifecycle management. Semaphore only provides a permit counter and does not verify which resource is being held.

## 10. CyclicBarrier: multiple parties converging at each stage

`CyclicBarrier` synchronizes a group with a fixed number of parties. Each party calls `await()` when it finishes its part of the work. Once enough parties reach the barrier, the barrier opens, all parties proceed, and the barrier moves to the next generation.

~~~java
CyclicBarrier barrier = new CyclicBarrier(4);

// Mỗi worker gọi:
barrier.await();
~~~

Unlike CountDownLatch:

- CyclicBarrier is designed to be reused across multiple rounds.
- Each round requires all configured parties.
- Parties are typically workers running in parallel through the same phases.
- A barrier action can be provided to run once when the last party arrives.
- If a party is interrupted, times out, or fails while waiting, the barrier can enter a broken state and other waiters receive BrokenBarrierException.

CyclicBarrier fits stepped simulations, round-based matrix processing, parallel computations with convergence points, or pipelines where every worker must finish phase N before starting phase N+1.

It is not a tool for waiting once for a group of tasks to finish permanently. If you only need to wait once and aggregate, CountDownLatch is simpler.

## 11. Example: simulating multiple workers across rounds

~~~java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class Simulation {
    private static final int WORKERS = 3;
    private static final int PHASES = 4;

    public static void main(String[] args) throws Exception {
        final CyclicBarrier barrier = new CyclicBarrier(WORKERS,
                new Runnable() {
                    public void run() {
                        System.out.println("all workers reached barrier");
                    }
                });

        ExecutorService executor = Executors.newFixedThreadPool(WORKERS);
        Future<?>[] futures = new Future<?>[WORKERS];

        try {
            for (int i = 0; i < WORKERS; i++) {
                final int workerId = i;

                futures[i] = executor.submit(new Runnable() {
                    public void run() {
                        try {
                            for (int phase = 0; phase < PHASES; phase++) {
                                calculate(workerId, phase);
                                barrier.await(2, TimeUnit.SECONDS);
                            }
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new RuntimeException(e);
                        } catch (Exception e) {
                            throw new RuntimeException(e);
                        }
                    }
                });
            }

            for (int i = 0; i < WORKERS; i++) {
                futures[i].get();
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }

    private static void calculate(int workerId, int phase) {
        System.out.println("worker " + workerId + ", phase " + phase);
    }
}
~~~

Each worker performs its phase calculation and waits. The barrier action runs once when all three workers arrive. Afterward, all three can proceed to the next phase.

In this illustrative example, exceptions are wrapped in RuntimeException to keep control flow clear; in real applications, observe errors from Futures or use an error-recording mechanism and cancel the remaining workers. If a worker dies before reaching the barrier without breaking the barrier according to a proper protocol, the remaining workers can wait forever. Use a timeout on `await` and have a policy for handling broken barriers.

## 12. Barrier actions and aggregated data

CyclicBarrier can accept a `Runnable` as a barrier action. This action runs when the last party arrives at the barrier, before waiters are released.

A barrier action is suitable for aggregation at phase boundaries, for example:

- Merging partial results from workers.
- Checking the termination condition of a simulation.
- Preparing input data for the next round.
- Updating shared phase state.

The barrier action runs on one of the threads arriving at the barrier and sits on the critical path of releasing the barrier. Therefore, do not put long-running or unnecessary blocking work inside the action; other parties will have to wait.

If the barrier action throws an exception, the barrier enters the broken state and waiting parties receive BrokenBarrierException. Clearly define how the action can fail, whether partial data should be kept, and whether the system can start a new generation via `reset` or must terminate the entire workflow.

## 13. CyclicBarrier broken, reset, and timeout

CyclicBarrier enters a broken state when a party leaves the wait in a way that prevents the barrier from completing normally, such as interruption or timeout. Remaining waiting threads are notified with BrokenBarrierException.

Key methods:

- `await()` waits indefinitely until enough parties arrive or the barrier is broken.
- `await(timeout, unit)` waits for a bounded duration; expiration throws TimeoutException and breaks the generation.
- `isBroken()` checks whether the barrier is currently broken.
- `reset()` restores the barrier to its initial state for a new generation.
- `getNumberWaiting()` observes how many parties are currently waiting; this is instantaneous monitoring information.

Do not call `reset` arbitrarily while old workers may still arrive at the barrier. Resetting creates a new generation and can cause waiters in the old generation to receive BrokenBarrierException. There must be a clear coordination procedure so all workers know which generation is active.

A common design bug is configuring 4 parties but submitting only 3 workers. Without a timeout, the three workers can wait forever. The party count must match the number of workers actually participating in each generation; if a worker can skip a phase, treat it as a breaking event or use Phaser with flexible registration.

## 14. Phaser: phase convergence with flexible parties

`Phaser` was added in Java 7. It extends the barrier concept by allowing parties to register and deregister during the coordination lifecycle.

Key capabilities:

- `register()` adds one party.
- `bulkRegister(n)` registers multiple parties.
- `arrive()` reports that the current party reached the phase, without necessarily waiting for the phase to advance.
- `arriveAndAwaitAdvance()` reports arrival and waits for the next phase.
- `arriveAndDeregister()` reports arrival and leaves subsequent phases.
- `awaitAdvance(phase)` waits for the given phase to advance.
- `onAdvance(phase, registeredParties)` can be overridden to run an action when a phase ends and decide whether the phaser continues or terminates.

Phaser is useful when the number of workers changes based on data or phase. For example, a workflow can spawn extra workers in an initial phase, let some workers finish after processing partitions, and have the remaining workers continue to later phases.

If the party count is fixed and you only need a repeating barrier, CyclicBarrier is simpler. If you only wait once for completion, CountDownLatch is easier to understand. Use Phaser only when you genuinely need flexible phase and membership management.

## 15. Phaser example with registering and deregistering parties

The example below uses Java 7+ APIs. Two workers register with the phaser; each worker completes two phases and then deregisters.

~~~java
import java.util.concurrent.Phaser;

public final class PhaserExample {
    public static void main(String[] args) throws Exception {
        final Phaser phaser = new Phaser(1); // coordinator là một party

        for (int i = 0; i < 2; i++) {
            final int workerId = i;
            phaser.register();

            Thread worker = new Thread(new Runnable() {
                public void run() {
                    try {
                        for (int phase = 0; phase < 2; phase++) {
                            doPhase(workerId, phase);
                            phaser.arriveAndAwaitAdvance();
                        }
                    } finally {
                        phaser.arriveAndDeregister();
                    }
                }
            });

            worker.start();
        }

        // Coordinator hoàn tất phase đăng ký ban đầu.
        phaser.arriveAndDeregister();
    }

    private static void doPhase(int workerId, int phase) {
        System.out.println("worker " + workerId + ", phase " + phase);
    }
}
~~~

In this example, the coordinator initially registers to prevent the phaser from advancing phases before all workers are registered. After creating the workers, the coordinator deregisters. Each worker continues coordinating by phase and deregisters when finished.

Phaser has many variants and is easy to misuse if parties do not arrive or deregister the exact number of times. Clearly specify how many phases each party participates in, what happens when a worker fails, and who is responsible for terminating the phaser. Do not let a party be lost while the remaining parties wait on a phase that can never complete.

## 16. Choosing between CountDownLatch, Semaphore, CyclicBarrier, and Phaser

| Criterion | CountDownLatch | Semaphore | CyclicBarrier | Phaser |
| --- | --- | --- | --- | --- |
| Purpose | Wait for count to reach 0 | Limit access rights | Converge a group at a barrier | Converge a group across phases |
| Counted subject | Events still to be signaled | Available permits | Parties not yet arrived in the generation | Registered parties and phase state |
| Waiting call | await | acquire | await | arriveAndAwaitAdvance or awaitAdvance |
| Unblocking call | countDown | release | Enough parties arrive | All phase parties arrive/deregister |
| Reusable | No | Yes | Yes | Yes |
| Membership changes | Not applicable after creating count | Permits can be granted/returned | Fixed number of parties | Supports register/deregister |
| Timeout | await(timeout) returns boolean | tryAcquire(timeout) returns boolean | await(timeout) throws TimeoutException | awaitAdvanceInterruptibly supports timeout |
| Failure to watch out for | Count never reaches 0 | Leaked permits or over-release | BrokenBarrierException | Party fails to arrive or phaser fails to terminate |

Choose based on the business question:

- "Are all tasks done?" → CountDownLatch or Future.
- "Are there still slots to run another task?" → Semaphore.
- "Have all workers reached the end of this round?" → CyclicBarrier.
- "Can workers join/leave across phases?" → Phaser.

Do not use Semaphore to wait for a group to finish if you end up writing your own counter and signaling. Do not use CountDownLatch to limit concurrent requests. Do not use CyclicBarrier for a task group whose membership changes arbitrarily across rounds when Phaser fits better.

## 17. Interruption, timeout, and cancellation

All coordination mechanisms need a policy when a thread can no longer continue waiting.

| Utility | Wait operation | On interrupt/timeout |
| --- | --- | --- |
| CountDownLatch | `await()` or `await(timeout, unit)` | await throws InterruptedException; timeout returns false |
| Semaphore | `acquire()` or `tryAcquire(timeout, unit)` | Can throw InterruptedException; tryAcquire timeout returns false |
| CyclicBarrier | `await()` or `await(timeout, unit)` | Interrupt/timeout can break the generation; timeout throws TimeoutException |
| Phaser | `arriveAndAwaitAdvance()` or `awaitAdvanceInterruptibly(...)` | Interruptible variants throw InterruptedException; timeout throws TimeoutException |

Do not swallow InterruptedException. If a method cannot propagate the exception, restore the interrupt status with `Thread.currentThread().interrupt()` and exit or transition to the appropriate cleanup path.

Timeout does not automatically cancel running tasks. For example, `CountDownLatch.await(10, SECONDS)` returning `false` only means the latch did not open after 10 seconds. The coordinator must decide whether to cancel Futures, shut down the executor, record an error, or keep waiting according to policy.

With Semaphore, if the caller times out before acquiring, it must not release a permit. With CyclicBarrier, a timeout can break the generation and other parties must handle BrokenBarrierException. With Phaser, consider deregistering the party if the worker will no longer participate in subsequent phases.

## 18. Memory visibility and data coordination

These mechanisms do not just wake up threads; they also provide memory consistency effects under their API contracts.

- **CountDownLatch:** actions prior to `countDown()` in one thread happen-before actions following a successful `await()` in another thread.
- **Semaphore:** actions prior to `release()` happen-before actions following a corresponding successful `acquire()`.
- **CyclicBarrier:** actions of a thread prior to `await()` happen-before the barrier action; the barrier action happens-before actions following a successful `await()` in other threads of that generation.
- **Phaser:** actions prior to a party's arrival happen-before the phase-advance action, and the phase-advance action happens-before actions following observation of the corresponding phase advance.

These guarantees help publish results between threads under a proper protocol. However, they do not turn arbitrary operations into transactions and do not make mutable objects thread-safe if reads/writes occur outside the coordination protocol.

For example, a worker writing results to its own data region before `countDown`, with the coordinator successfully awaiting before reading the results, is a clear publication pattern. If the worker continues modifying the results after `countDown`, the latch does not protect updates after that point.

## 19. Combining with ExecutorService and Future

Coordination primitives often accompany an executor:

- ExecutorService manages task execution and lifecycle.
- Future represents the status, result, and cancellation of a task.
- CountDownLatch waits for multiple tasks or an aggregate event.
- Semaphore limits how many tasks may enter a resource-consuming region.
- CyclicBarrier/Phaser coordinates workers running across multiple phases.

There is no need to create a new Thread for each acquire/await operation. Use an executor with an appropriate worker count and ensure enough workers can actually reach the barrier.

A common deadlock hazard: submitting tasks that must wait together at a CyclicBarrier into a pool smaller than the party count. For example, a barrier requires 4 parties while the executor only has 3 workers; three tasks occupy all workers waiting for the fourth party, while the fourth task has no worker to start. Ensure the executor has enough workers for concurrent parties or choose a different coordinator design.

With CountDownLatch, tasks need to call `countDown` in `finally` so the coordinator does not wait indefinitely due to an exception. With Semaphore, permits must be returned in `finally`. With barrier/phaser, a failing worker must notify or break the workflow so other parties do not wait forever.

## 20. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using CountDownLatch for a multi-phase loop | The latch cannot be reset | Use CyclicBarrier or Phaser |
| Forgetting countDown when a task fails | Coordinator may wait forever | Place countDown in finally |
| Initializing latch with wrong count | Waiting too long or opening too early | Count the exact number of events to signal |
| Releasing Semaphore even when acquire failed | Permits grow above configured limit | Release only when acquired succeeded |
| Forgetting to release a permit | Capacity gradually drops to 0 | Use try/finally |
| Using Semaphore as a rate limiter | Does not limit requests over time | Use a rate limiter/token bucket |
| Configuring barrier with more parties than workers | All workers can deadlock waiting | Ensure enough workers or change the design |
| One party never reaches the barrier | Other parties wait or barrier breaks | Timeouts and failure protocol |
| Assuming barrier action automatically saves results | Reading data at the wrong time | Use memory consistency according to contract |
| Resetting barrier while an old generation is still running | Old waiters receive BrokenBarrierException | Coordinate resets between generations |
| Using Phaser without deregistering | Phase cannot finish | Manage party lifecycle explicitly |
| Swallowing InterruptedException | Shutdown/cancellation becomes hard to work | Restore interrupt or propagate |
| Assuming timeout automatically cancels tasks | Tasks may keep running | Cancel Futures/shutdown per policy |

## 21. Case study exercise

An image processing system splits an image into 4 regions. Four workers process each region concurrently. After each filter pass, all workers must wait for each other's results before starting the next pass. For some large images, the system may spawn additional workers in the next phase.

**Questions:**

1. If there are always exactly 4 workers across all passes, which mechanism fits?
2. If the worker count changes across phases, which mechanism fits better?
3. If the coordinator only needs to wait once for the 4 workers to finish before stitching the image, what should be used?
4. If at most 2 workers are allowed to use the GPU at the same time, what should be used?
5. Why can CountDownLatch not replace CyclicBarrier in a multi-phase loop?
6. If the executor has 3 threads but the barrier requires 4 parties, what can happen?
7. If a worker fails before reaching the barrier, what do the remaining workers need to handle?
8. If the coordinator's latch `await` times out, do the workers automatically stop?
9. If `Semaphore.tryAcquire` returns false, may `release` be called?
10. If worker results need to be read after the latch opens, should workers write results before or after `countDown`?

### Guided answers

1. CyclicBarrier with 4 parties.
2. Phaser, because it supports `register` and `arriveAndDeregister`.
3. CountDownLatch initialized to 4.
4. Semaphore with 2 permits.
5. CountDownLatch opens only once when the count reaches 0 and cannot be reset.
6. Three tasks can occupy all workers and wait together for the fourth party that never gets to run.
7. Report the error, break, or terminate the workflow; use timeouts and handle BrokenBarrierException.
8. No. The coordinator must cancel tasks or shut down the executor according to policy.
9. No. Only release a permit if acquire/tryAcquire succeeded.
10. Write results before `countDown` so the happens-before relationship through the latch publishes that data to the coordinator.

## 22. Coordination primitive selection checklist

Before choosing an API, answer:

1. **Goal:** waiting for completion, limiting concurrency, or converging multiple workers?
2. **Frequency:** does the event happen once or repeat across multiple phases?
3. **Parties:** is the worker count fixed or can workers join/leave?
4. **Permits:** who acquires, who releases, and where is release guaranteed exactly once?
5. **Completion count:** does every task report completion exactly once on all success/failure paths?
6. **Failure:** if a worker dies or throws an exception, how do other threads exit their wait?
7. **Timeout:** does the deadline apply to await, acquire, or the entire work?
8. **Interrupt:** is InterruptedException propagated or is the interrupt status restored?
9. **Executor sizing:** does the pool have enough workers for all parties to run concurrently?
10. **Memory visibility:** is data published before countDown/release/arrival?
11. **Lifecycle:** who closes the executor, terminates the phaser, or resets the barrier?
12. **Observability:** are there metrics for wait time, available permits, phases, and barrier errors?
13. **API baseline:** Phaser requires Java 7+; does the target runtime support it?
14. **Testing:** test task failures, timeouts, interrupts, missing parties, leaked permits, and shutdown.

CountDownLatch waits once for a number of events to complete; Semaphore limits the number of permits in use; CyclicBarrier forces a fixed group to converge at each generation; Phaser extends the phase model for dynamic party groups. Choose according to the coordination contract, explicitly manage timeouts/interruption/failures, and rely properly on memory consistency effects. When combining with ExecutorService, ensure the pool has enough workers for convergence points and every termination path properly releases latches, permits, or parties. These principles remain practical when building concurrent applications in modern Java.
