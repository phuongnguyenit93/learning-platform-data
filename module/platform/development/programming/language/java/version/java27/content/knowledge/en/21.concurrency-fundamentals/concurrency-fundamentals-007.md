# CountDownLatch, Semaphore, Barriers, and Thread Coordination in Java 27

When multiple threads work on a task together, they must not only run concurrently, but also **coordinate at the right moments**. Sometimes one thread must wait for all tasks to finish; sometimes an application allows at most a fixed number of tasks to access a resource concurrently; and sometimes all workers must complete the current round before advancing to the next.

In **Java SE 27**, the `java.util.concurrent` package provides essential coordination tools:

- **`CountDownLatch`**: one or more threads wait for a counter to reach 0, suited for a **one-shot synchronization point**.
- **`Semaphore`**: manages a count of **permits**, commonly used to limit concurrent access to a resource.
- **`CyclicBarrier`**: a fixed-size group of threads waits for one another at the end of **each processing round**.
- **`Phaser`**: a more flexible multi-phase barrier allowing participants to register and deregister dynamically.

This lesson belongs to the **Concurrency Fundamentals** chapter and focuses on semantics, Java 27 examples, and safe usage conditions. We also distinguish these synchronizers from `Future`, `CompletableFuture`, executors, and virtual threads. Every API in this lesson remains valid and applicable in modern Java.

## 1. Distinguishing four coordination problems

Suppose an application processes reports:

1. Four workers process four data partitions. The coordinator thread may generate the final report only once all four finish.
2. Even with hundreds of requests, the system allows at most three concurrent calls to an external service.
3. A simulation algorithm has five workers. After each round, all must meet before starting the next round.
4. A multi-stage workflow may add or remove workers at runtime.

The four matching scenarios:

| Problem | Tool | Mechanism |
|---|---|---|
| Wait for N signals or open a start gate | `CountDownLatch` | Counts down to 0, opens only once |
| Limit concurrent tasks using a resource | `Semaphore` | Acquire and release permits |
| Synchronize fixed N workers across multiple rounds | `CyclicBarrier` | Waits for all N parties on each round |
| Multi-phase synchronization with changing party counts | `Phaser` | Register, arrive, and await phase advance |

**A semaphore with three permits does not mean waiting for three tasks to complete; a latch with count 3 does not mean at most three tasks run concurrently.**

### 1.1. Synchronization differs from mutual exclusion and scheduling

- **Synchronization** determines when one thread is allowed to proceed relative to another.
- **Mutual exclusion** protects a region so only one or a bounded set of threads access it simultaneously.
- **Scheduling** decides which thread runs work and when, typically managed by the executor/runtime.

A barrier does not choose which thread executes. A semaphore does not create threads. A latch does not automatically collect worker results or exceptions.

## 2. Running tasks with ExecutorService in Java 27

The examples use `ExecutorService` to manage task lifecycles rather than manually creating many threads.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorExample {
    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(3)) {

            executor.submit(() ->
                    System.out.println("A task is running")
            );
        }
    }
}
~~~

`Executors.newFixedThreadPool(3)` uses a pool of up to three platform worker threads for submitted tasks. In Java 27, `ExecutorService` can be used with try-with-resources to close the executor per `close()`'s contract.

Java also provides **virtual threads**:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    executor.submit(() ->
            System.out.println(Thread.currentThread())
    );
}
~~~

Virtual threads help when many tasks mostly wait on I/O, yet **they do not make CPU computations automatically faster** and do not eliminate logic deadlocks. If a party never reaches a barrier, virtual threads will not fix a broken wait condition.

## 3. CountDownLatch: waiting for count to reach 0

`CountDownLatch` is initialized with a non-negative count:

~~~java
CountDownLatch done = new CountDownLatch(3);
~~~

Main methods:

| Method | Meaning |
|---|---|
| `countDown()` | If count is greater than 0, decrements by 1; upon reaching 0, releases waiting parties |
| `await()` | Waits until count equals 0, unless interrupted |
| `await(timeout, unit)` | Bounded wait; returns `true` if count reaches 0, `false` if timed out |
| `getCount()` | Returns current count, useful for observation and diagnostics |

Illustration:

~~~text
CountDownLatch(3)

Worker A: countDown() -> count = 2
Worker C: countDown() -> count = 1
Worker B: countDown() -> count = 0
                             |
                             v
                     await() proceeds
~~~

The order in which workers call `countDown()` does not matter.

### 3.1. One-shot: cannot be reset

Once count reaches 0:

- Subsequent `await()` calls return immediately.
- Extra `countDown()` calls do not make count negative.
- There is no `reset()`.
- To await a new batch of events, create a new latch or consider `CyclicBarrier`/`Phaser` when parties must resynchronize across rounds.

`CountDownLatch(1)` serves as a simple start gate: multiple workers wait together for a signal from one coordinator.

## 4. Complete example: start gate and waiting for all workers

Three workers wait together to start, then perform independent work. The main thread waits for all to finish and needs to know if any task failed.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class LatchCoordinationDemo {
    public static void main(String[] args)
            throws InterruptedException,
                   ExecutionException,
                   TimeoutException {

        int workers = 3;
        CountDownLatch startGate = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(workers);

        try (ExecutorService executor =
                     Executors.newFixedThreadPool(workers)) {

            List<Future<Void>> futures = new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                int workerId = i + 1;

                Callable<Void> job = () -> {
                    try {
                        startGate.await();

                        System.out.println(
                                "Worker " + workerId + " started"
                        );

                        long result = (long) workerId * workerId;

                        System.out.println(
                                "Worker " + workerId
                                + " produced result " + result
                        );

                        return null;
                    } finally {
                        // Signal task exited, even on error.
                        finished.countDown();
                    }
                };

                futures.add(executor.submit(job));
            }

            System.out.println("Opening start gate");
            startGate.countDown();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                for (Future<Void> future : futures) {
                    future.cancel(true);
                }

                throw new TimeoutException(
                        "A worker did not finish within the deadline"
                );
            }

            // The latch carries neither results nor exceptions.
            for (Future<Void> future : futures) {
                future.get();
            }

            System.out.println("All workers succeeded");
        }
    }
}
~~~

Analysis:

1. `startGate` has count 1; workers wait until the coordinator calls `countDown()`.
2. `finished` has count equal to the number of submitted tasks.
3. `finally` ensures a worker that entered the lambda body signals completion even if an error occurs.
4. `finished.await(5, TimeUnit.SECONDS)` prevents waiting indefinitely if a worker never finishes.
5. `Future.get()` receives exceptions if a task fails; the latch **does not propagate exceptions on its own**.

Log ordering across workers is not guaranteed.

**Limitation to note:** `Future.cancel(true)` requests cancellation and may interrupt the task, yet does not guarantee an uncooperative task stops immediately. `ExecutorService.close()` may also keep waiting for tasks to finish; a timeout on the latch does not automatically bound executor closure time. Production systems require dedicated cancellation policies and overall deadlines.

### 4.1. Counting exited tasks differs from succeeded tasks

Calling `countDown()` in `finally` happens even if the worker throws an exception. Thus reaching count 0 only means tasks exited the relevant code block; it **does not prove business operations succeeded**.

If you require N valid results, inspect `Future` or explicit success/failure state. Do not call `countDown()` only on success while waiting indefinitely, because if a task fails, the latch can never reach 0.

### 4.2. Wrong count or tasks that never run

~~~java
CountDownLatch done = new CountDownLatch(4);

// If only three tasks can ever call countDown(),
// an untimed await() can block forever.
~~~

If `submit` fails, a task is canceled before starting, or the system exits early, the coordinator must ensure the count and active task set stay consistent. A `finally` block inside a task never executes if the task never starts running.

`getCount()` is only for point-in-time observation; do not spin-poll `getCount()` in place of `await()`.

## 5. Memory visibility of CountDownLatch

Synchronization is not only about making threads wait. The Java Memory Model also defines **happens-before** relationships so certain data writes become properly visible to other threads.

With `CountDownLatch`, actions **before** `countDown()` in one thread *happen-before* actions **after a matching `await()` returns normally** in another thread once count reaches 0.

~~~java
import java.util.concurrent.CountDownLatch;

class SharedResult {
    int value;
}

SharedResult result = new SharedResult();
CountDownLatch ready = new CountDownLatch(1);

Thread worker = Thread.ofPlatform().start(() -> {
    result.value = 42;
    ready.countDown();
});

ready.await();
System.out.println(result.value); // 42
~~~

This snippet illustrates the pattern assuming `result` and `ready` are declared inside an appropriate method. You do not need to default to `volatile` on every field merely to pass a simple value through a properly designed latch synchronization.

However, the latch **does not automatically protect concurrent writes** to the same object before count reaches 0. If multiple workers concurrently update a variable with `counter++`, you still need safe mechanisms like `AtomicInteger`, locks, or data partitioning.

## 6. Semaphore: limiting tasks holding permits

`Semaphore` maintains a logical count of permits, not actual permit objects. To use a concurrency-limited resource, a worker acquires a permit via `acquire()`/`tryAcquire(...)` and returns it with `release()` when done.

~~~text
Semaphore(2)

Worker A: acquire -> enter ┐
Worker B: acquire -> enter ├── at most two permits in use
Worker C: acquire -> wait │
                          |
Worker A: release --------+
Worker C: acquires permit -> enter
~~~

`Semaphore(2)` limits concurrency to at most two **simultaneous** tasks if everyone obeys the acquire/release convention. It is **not** a rate limiter capping requests per second.

Methods:

| Method | Purpose |
|---|---|
| `acquire()` | Waits and acquires one permit; supports interruption |
| `acquire(permits)` | Waits for the requested number of permits |
| `tryAcquire()` | Acquires immediately if available; returns boolean |
| `tryAcquire(timeout, unit)` | Waits up to a timeout |
| `release()` | Increases permit count by 1 |
| `release(permits)` | Returns multiple permits |
| `availablePermits()` | Current available permits at the moment queried |

### 6.1. Complete example: many virtual threads, at most two concurrent requests

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;

public class SemaphoreDemo {
    public static void main(String[] args) throws Exception {
        Semaphore limit = new Semaphore(2);
        AtomicInteger running = new AtomicInteger();

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<Void>> futures = new ArrayList<>();

            for (int i = 1; i <= 6; i++) {
                int taskId = i;

                Callable<Void> task = () -> {
                    // InterruptedException here does not acquire a permit.
                    limit.acquire();

                    try {
                        int concurrent = running.incrementAndGet();

                        try {
                            System.out.printf(
                                    "Task %d, active resource users=%d%n",
                                    taskId,
                                    concurrent
                            );

                            Thread.sleep(100);
                            return null;
                        } finally {
                            running.decrementAndGet();
                        }
                    } finally {
                        // Release only when acquire succeeded.
                        limit.release();
                    }
                };

                futures.add(executor.submit(task));
            }

            for (Future<Void> future : futures) {
                future.get();
            }
        }
    }
}
~~~

At any point in time, the number of tasks inside the permit-guarded region never exceeds two unless other code misuses the semaphore. Log line order is not fixed.

**Standard usage pattern:**

~~~java
semaphore.acquire();
try {
    useLimitedResource();
} finally {
    semaphore.release();
}
~~~

This snippet assumes variables and methods are declared in an appropriate context. Place `acquire()` **before** `try/finally` so an `InterruptedException` thrown by `acquire` does not accidentally release an unacquired permit.

When a timeout is needed:

~~~java
if (!semaphore.tryAcquire(2, TimeUnit.SECONDS)) {
    throw new IllegalStateException(
            "No permit within deadline"
    );
}

try {
    useLimitedResource();
} finally {
    semaphore.release();
}
~~~

Only call `release()` if `tryAcquire` returned `true`.

### 6.2. Semaphore has no per-thread ownership

Semaphore does not track which thread "owns" a permit. At the API level, a thread can call `release()` even if it never called `acquire()`.

Consequently, **extra releases** can break the concurrency bound:

~~~java
Semaphore permits = new Semaphore(2);

permits.release();
// Permit count may become 3 even though the intended limit was 2.
~~~

Always ensure each successful permit acquisition has one matching release. If acquiring multiple permits at once, release the exact same number.

Semaphore also **does not automatically protect arbitrary shared state**. With two permits, two threads mutating an unthread-safe `ArrayList` concurrently while holding permits still race on `add`. When mutual exclusion is required, consider `synchronized` or `Lock`; `Semaphore(1)` acts as a binary semaphore, yet carries different ownership semantics from a lock.

## 7. Semaphore fairness and starvation

You can construct an unfair or fair semaphore:

~~~java
Semaphore nonFair = new Semaphore(3);
Semaphore fair = new Semaphore(3, true);
~~~

When `fair = true`, permit granting order follows internal queuing rules described in the API contract. This is not an absolute guarantee matching when threads started running or printed logs.

**Important note:** the **untimed** `tryAcquire()` overload does not honor fairness the way waiting calls do. It can barge and take an available permit even when threads are queued on a fair semaphore.

~~~java
Semaphore fair = new Semaphore(1, true);

if (fair.tryAcquire()) {
    try {
        // Short work.
    } finally {
        fair.release();
    }
}
~~~

If you want to attempt acquisition while respecting fairness, consider the timed overload with a zero timeout per the API contract.

Fairness can reduce starvation risk at the cost of coordination overhead; do not assume it always improves throughput.

### 7.1. availablePermits is not a reservation operation

~~~java
// UNSAFE if used to decide who is allowed to acquire a permit:
if (semaphore.availablePermits() > 0) {
    semaphore.acquire();
}
~~~

Another thread can acquire the permit between the check and `acquire()`. Call `tryAcquire()` or `acquire()` directly.

### 7.2. acquireUninterruptibly

`acquireUninterruptibly()` keeps waiting even if the thread is interrupted, then preserves the interrupted status upon returning per contract.

In systems with task cancellation, timeouts, or shutdown responsiveness requirements, usually prefer `acquire()` or `tryAcquire(timeout, unit)` to handle interruption explicitly.

## 8. CyclicBarrier: meeting at the end of each round

`CyclicBarrier` waits for a fixed number of **parties** at a synchronization point and can be reused across subsequent rounds:

~~~java
CyclicBarrier barrier = new CyclicBarrier(3);
~~~

~~~text
                    Round 1
Worker A: process -------- await ┐
Worker B: process -- await ------┤ all 3 arrived
Worker C: process ------------ await
                                 |
                           barrier trips
                                 |
                    Round 2
Worker A: process ---- await ---┐
Worker B: process -------- await├ all 3 arrived
Worker C: process -- await -----┘
                                 |
                           barrier trips
~~~

Unlike `CountDownLatch`, workers calling `await()` both **signal arrival** and **wait for the other parties**, and the barrier is reusable across multiple rounds.

### 8.1. Barrier action

You can supply a `Runnable` that runs once each time the barrier reaches all parties:

~~~java
CyclicBarrier barrier = new CyclicBarrier(
        3,
        () -> System.out.println("Round completed")
);
~~~

The barrier action runs on **the last thread to arrive** before the other parties are released. Avoid placing long-blocking operations or risky logic inside the action.

### 8.2. Arrival index

`await()` returns an arrival index:

- `0` for the last thread to arrive in the round.
- `getParties() - 1` for the first thread to arrive in the round.

~~~java
if (barrier.await() == 0) {
    System.out.println("One worker processes post-barrier stats");
}
~~~

When logic must execute **before releasing any party**, use a barrier action instead of manually electing one thread after `await()`.

## 9. Complete example: three workers across two rounds

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CyclicBarrierDemo {
    public static void main(String[] args) throws Exception {
        int workers = 3;
        int rounds = 2;

        AtomicInteger completed = new AtomicInteger();

        CyclicBarrier barrier = new CyclicBarrier(
                workers,
                () -> System.out.println(
                        "Completed round " + completed.incrementAndGet()
                )
        );

        try (ExecutorService executor =
                     Executors.newFixedThreadPool(workers)) {

            List<Future<Void>> futures = new ArrayList<>();

            for (int i = 1; i <= workers; i++) {
                int id = i;

                Callable<Void> job = () -> {
                    for (int round = 1; round <= rounds; round++) {
                        System.out.printf(
                                "Worker %d completed step %d%n",
                                id,
                                round
                        );

                        barrier.await(5, TimeUnit.SECONDS);
                    }
                    return null;
                };

                futures.add(executor.submit(job));
            }

            for (Future<Void> future : futures) {
                future.get();
            }
        }

        System.out.println("Rounds = " + completed.get());
    }
}
~~~

Normally, the barrier action executes exactly twice. **Do not assume print ordering among workers**.

In this three-party example, the executor has three worker threads. If the pool had only two threads and the first two tasks blocked at the barrier, the third task would sit in the queue with no worker to run it: this is a form of **thread-starvation deadlock**. Ensure all parties can reach the rendezvous point.

## 10. CyclicBarrier breaks when any party fails

`CyclicBarrier` uses an **all-or-none breakage** model. If one party is interrupted while waiting, times out, or the barrier action fails, the barrier enters the **broken** state.

| Exception | Meaning |
|---|---|
| `InterruptedException` | The waiting thread was interrupted |
| `TimeoutException` | `await(timeout, unit)` expired |
| `BrokenBarrierException` | The barrier broke because another party failed, reset, timed out, or the action failed |

Example:

~~~java
try {
    barrier.await(2, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Stop or escalate cancellation to the coordinator.
} catch (java.util.concurrent.TimeoutException e) {
    // Barrier is now broken; do not continue the round normally.
} catch (java.util.concurrent.BrokenBarrierException e) {
    // Another party failed or the barrier was reset.
}
~~~

`barrier.reset()` returns the barrier to its initial state, though any parties currently waiting during the reset receive `BrokenBarrierException`. Do not automatically reset inside every catch block, as workers may be on different barrier generations. To recover, stop the old tasks and coordinate starting a fresh round; in many cases creating a **new barrier** is simpler.

A timeout **does not automatically cancel CPU/I/O tasks** still running. The coordinator must manage `Future` or dedicated cancellation mechanisms.

## 11. Phaser: flexible multi-phase barrier

`Phaser` allows registering or deregistering parties dynamically while running. Each synchronization generation has a **phase number**, starting at 0.

| Method | Role |
|---|---|
| `register()` | Registers one additional party |
| `bulkRegister(n)` | Registers n parties |
| `arrive()` | Signals arrival at the current phase without waiting |
| `arriveAndAwaitAdvance()` | Signals arrival and waits for the phase to advance |
| `arriveAndDeregister()` | Signals arrival and deregisters |
| `awaitAdvance(phase)` | Waits for phase change; does not throw InterruptedException merely on interruption |
| `awaitAdvanceInterruptibly(phase, timeout, unit)` | Waits with interruption and timeout support |
| `getPhase()` | Current phase number |
| `getRegisteredParties()` | Number of registered parties |
| `getUnarrivedParties()` | Number of unarrived parties in the current phase |
| `forceTermination()` | Terminates the phaser, releasing waiting parties |

### 11.1. arrive vs. arriveAndAwaitAdvance

~~~java
int phase = phaser.arrive();
// Arrived without waiting yet.

phaser.awaitAdvance(phase);
// Wait until phase differs from the arrived phase.
~~~

This snippet assumes `phaser` is declared and the calling thread is already registered as a party. **Never call `arrive()` twice for the same party in the same phase** just because the phase has not yet incremented.

Shorthand when both arriving and waiting:

~~~java
int nextPhase = phaser.arriveAndAwaitAdvance();
~~~

When needing a wait with timeout and interruption support:

~~~java
int phase = phaser.arrive();
int next = phaser.awaitAdvanceInterruptibly(
        phase,
        5,
        TimeUnit.SECONDS
);
~~~

When `awaitAdvanceInterruptibly` fails due to interruption or timeout, it **does not automatically break or terminate the phaser** like `CyclicBarrier`. The coordinator must decide whether to deregister the party, force termination, or re-coordinate work, never leaving remaining parties stranded forever.

## 12. Complete example: Phaser with three workers and two phases

The following example registers **three workers and one coordinator party**. After each round, the phase advances only when all four parties arrive. Workers deregister after the final round.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;

public class PhaserDemo {
    public static void main(String[] args) throws Exception {
        int workers = 3;
        int rounds = 2;

        // Main thread is one party.
        Phaser phaser = new Phaser(1);

        // Register workers before submitting tasks.
        phaser.bulkRegister(workers);

        try (ExecutorService executor =
                     Executors.newFixedThreadPool(workers)) {

            List<Future<Void>> futures = new ArrayList<>();

            for (int i = 1; i <= workers; i++) {
                int workerId = i;

                Callable<Void> task = () -> {
                    try {
                        for (int round = 1; round <= rounds; round++) {
                            System.out.printf(
                                    "Worker %d finished step %d%n",
                                    workerId,
                                    round
                            );

                            int next =
                                    phaser.arriveAndAwaitAdvance();

                            if (next < 0) {
                                throw new IllegalStateException(
                                        "Phaser has terminated"
                                );
                            }
                        }

                        return null;
                    } catch (RuntimeException | Error failure) {
                        // A failure invalidates subsequent steps.
                        phaser.forceTermination();
                        throw failure;
                    } finally {
                        // Worker is no longer a party for future rounds.
                        phaser.arriveAndDeregister();
                    }
                };

                futures.add(executor.submit(task));
            }

            for (int round = 1; round <= rounds; round++) {
                int next = phaser.arriveAndAwaitAdvance();

                if (next < 0) {
                    throw new IllegalStateException(
                            "Worker failed or phaser terminated"
                    );
                }

                System.out.println(
                        "Main thread observed step " + round + " completed"
                );
            }

            phaser.arriveAndDeregister();

            // Check exceptions from submitted workers.
            for (Future<Void> future : futures) {
                future.get();
            }
        }
    }
}
~~~

Analysis:

1. `new Phaser(1)` registers the main thread.
2. `bulkRegister(3)` registers three workers, totaling four parties.
3. Each round, all three workers and the main thread call `arriveAndAwaitAdvance()`; the phase advances only once all arrive.
4. Workers call `arriveAndDeregister()` once they no longer participate.
5. If a worker throws a runtime error, the program calls `forceTermination()` so waiting parties can exit and detect the failure.
6. After the final phase completes, log ordering between workers and coordinator remains non-deterministic.

**Example limitation:** `arriveAndAwaitAdvance()` has no timeout overload. If a worker hangs without throwing an exception, other parties can wait indefinitely. Real systems should pair `arrive()` with `awaitAdvanceInterruptibly(..., timeout, unit)` and a coordinator responsible for canceling the whole workflow when needed.

### 12.1. Party count can change over time

~~~java
Phaser phaser = new Phaser(1); // Coordinator.

phaser.register(); // A new worker joins.

// Worker finished its last phase:
phaser.arriveAndDeregister();

// Coordinator no longer participates:
phaser.arriveAndDeregister();
~~~

Important point: **dynamic registration does not mean registering arbitrarily at any instant in the algorithm**. Registering right while other parties are arriving can alter advancement conditions. Design a clear protocol specifying **from which phase** a new worker participates and when deregistration is allowed.

### 12.2. Termination and onAdvance

A Phaser can be terminated by `forceTermination()` or by `onAdvance(int phase, int registeredParties)` returning `true`. By default, a phaser terminates when a deregistration brings `registeredParties` to 0.

You can define termination after two phases:

~~~java
Phaser phaser = new Phaser(3) {
    @Override
    protected boolean onAdvance(int phase, int parties) {
        // Terminate after completing phases 0 and 1.
        return phase >= 1 || parties == 0;
    }
};
~~~

Once a phaser is terminated, phase-related methods return negative values per contract. Participants must check for this state rather than continuing as if synchronization succeeded normally.

### 12.3. Phaser does not track per-party identity

`Phaser` tracks the count of registered parties and unarrived parties in a phase, yet **records no identity per task**. Therefore, at the API level, calling `arrive()` on behalf of a party must be guarded by an application-level protocol.

Extra `arrive` calls or forgetting `arriveAndDeregister` can skew party counts and cause the program to hang or advance prematurely.

## 13. Comparing waiting styles and reusability

| Scenario | CountDownLatch | CyclicBarrier | Phaser |
|---|---|---|---|
| One-time synchronization only | Ideal | Possible, though repetition unnecessary | Possible |
| Repeating across multiple rounds | Must create a new latch | Naturally reusable | Phase-based |
| Participant count | Fixed count | Fixed parties | Can vary dynamically |
| Must signaling party wait? | `countDown` does not wait | `await` both arrives and waits | Has non-blocking `arrive` or `arriveAndAwaitAdvance` |
| Timed wait | `await(timeout)` returns boolean | `await(timeout)` throws `TimeoutException` on expiry | `awaitAdvanceInterruptibly` supports timeout |
| Interruption while waiting | `InterruptedException` | `InterruptedException`; barrier may break | `awaitAdvanceInterruptibly` throws without auto-terminating phaser |
| Breaks automatically? | No broken state | Yes | No direct equivalent; uses termination |
| Resettable? | No | Yes, with proper coordination | Phase-driven, supports termination |
| Carries task results/errors? | No | No | No |

`Semaphore` answers a different question: **how many tasks may enter a region concurrently**. It does not wait for N tasks to signal completion of a phase.

## 14. Interruption, timeouts, and cancellation

Real-world systems routinely face failures:

- A worker throws an exception before reaching the synchronization point.
- A thread is interrupted due to cancellation.
- An external service stops responding.
- A task is canceled before starting execution.
- An executor has fewer worker threads than parties needed to reach a barrier.

### 14.1. Handling InterruptedException properly

If the current method can declare `throws InterruptedException`, propagate it when appropriate. If it must be translated into another exception, typically restore the interrupted status:

~~~java
try {
    latch.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Cancellation requested", e);
}
~~~

Never merely log and continue as if the wait succeeded. How to handle it depends on the application's cancellation protocol.

### 14.2. Comparison of waiting failure responses

| API | When Interrupted | When Timed Out |
|---|---|---|
| `CountDownLatch.await` | `InterruptedException` | `await(timeout)` returns `false` |
| `Semaphore.acquire` | `InterruptedException` | `tryAcquire(timeout)` returns `false` |
| `CyclicBarrier.await` | `InterruptedException`, barrier broken | `TimeoutException`, barrier broken |
| `Phaser.awaitAdvanceInterruptibly` | `InterruptedException`, phaser not auto-terminated | `TimeoutException`, phaser not auto-terminated |
| `Phaser.awaitAdvance` | Does not abort wait solely on interrupt | No direct timeout overload |
| `Future.get(timeout, unit)` | `InterruptedException` | `TimeoutException`; task not auto-canceled |

**Timing out does not mean the task stopped running.** Timeouts must trigger appropriate cancellation, cleanup, and error reporting policies.

### 14.3. Workflow-wide deadlines

If a request has a 10-second budget, waiting 10 seconds on a semaphore and then another 10 seconds on a latch already exceeds the business deadline.

Use a **shared deadline**, computing remaining time for each step rather than summing independent timeouts. You can use `System.nanoTime()` for elapsed intervals, `TimeUnit` for unit conversions, and `Future.cancel(true)` when cancellation must be requested.

Remember that `ExecutorService.close()` may continue waiting for uncooperative tasks. Manage executor lifecycles consistently with deadlines.

## 15. Common deadlocks and design flaws

### 15.1. Thread pool too small for a barrier

~~~text
Executor: fixedThreadPool(2)
Tasks: A, B, C
Barrier: 3 parties

A -> await (occupies worker 1)
B -> await (occupies worker 2)
C -> waiting in queue, no idle worker

=> A and B can never pass the barrier because C has not run yet.
~~~

This is a **thread-starvation deadlock**. Ensure every party can reach the waiting point, or use a different coordination structure.

### 15.2. Semaphore and lock forming a wait cycle

~~~text
Thread A holds lock L, then waits on semaphore.acquire().
Thread B needs lock L to finish and release a permit.

=> A waits for a permit from B; B waits for lock held by A.
~~~

Avoid waiting for permits while holding a lock that prevents another task from releasing a permit.

### 15.3. Forgetting countDown or release

If a worker skips `countDown()`, a latch cannot deduce the worker exited. If a task fails to `release()`, a semaphore leaks permits.

Follow these rules:

- Every expected completion signal must invoke `countDown()` exactly once, including tasks canceled before running (handled by the coordinator).
- Every successful `acquire` must have a matching `release`, typically in `finally`.

### 15.4. Shared data can still race

A barrier creates a synchronization point at the end of a phase, yet does not automatically make `counter++` inside a phase atomic. Similarly, a two-permit semaphore does not ensure a mutable data structure is accessed by only one worker.

Use `AtomicInteger`, `Lock`, `synchronized`, data partitioning, or thread-safe collectors when multiple threads mutate data.

### 15.5. Resetting a barrier prematurely

Calling `CyclicBarrier.reset()` while workers are still waiting causes those workers to receive `BrokenBarrierException`. If the coordinator immediately dispatches next-round tasks, some workers may be on the old generation while others are on the new one.

Do not reset arbitrarily. Coordinate stopping the entire old round or instantiate a new barrier.

## 16. Memory consistency of synchronizers

Tools in `java.util.concurrent` establish **happens-before** relationships under the Java Memory Model:

| Tool | Notable Guarantee |
|---|---|
| `CountDownLatch` | Actions before `countDown` *happen-before* actions after a successful `await` once count reaches 0 |
| `Semaphore` | Actions before `release` *happen-before* actions after the corresponding successful `acquire` |
| `CyclicBarrier` | Actions before `await` *happen-before* the barrier action, and the action *happen-before* actions after successful `await` in another thread |
| `Phaser` | Arrive and phase-wait operations establish visibility relationships per the API and concurrent package contracts |

This ensures results written in an earlier phase are properly visible to other workers when the next phase begins.

**However, this does NOT mean:**

- Every mutable object is thread-safe.
- Every `counter++` is atomic.
- Workers execute in a fixed log order.
- Failed tasks are automatically reported by synchronizers to the coordinator.
- A successful `await` proves business work had no errors.

You must still design **data ownership rules**, **access timing**, and **failure handling**.

## 17. When to use Future or CompletableFuture instead of a latch?

Many problems are really "wait for tasks to **return results**," not merely "wait for N signals." When already using `ExecutorService.submit`, `Future.get()` can:

- Wait for task completion.
- Retrieve the value.
- Surface errors via `ExecutionException`.
- Support timeouts and cancellation requests.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FuturesExample {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(2)) {

            Future<Integer> a = executor.submit(() -> 20);
            Future<Integer> b = executor.submit(() -> 22);

            int total = a.get() + b.get();
            System.out.println(total); // 42
        }
    }
}
~~~

No `CountDownLatch` is needed here. A latch is useful when you need a signal decoupled from results, such as multiple workers awaiting a start gate or a coordinator waiting on non-`Future` events.

### 17.1. CompletableFuture.allOf

~~~java
import java.util.concurrent.CompletableFuture;

public class AllOfExample {
    public static void main(String[] args) {
        CompletableFuture<Integer> a =
                CompletableFuture.completedFuture(20);

        CompletableFuture<Integer> b =
                CompletableFuture.completedFuture(22);

        CompletableFuture.allOf(a, b).join();

        System.out.println(a.join() + b.join()); // 42
    }
}
~~~

`allOf` is useful when waiting on multiple futures. If one future completes exceptionally, the combined future can also complete exceptionally per contract, though `allOf` **does not automatically cancel all the other futures**.

### 17.2. Executors, semaphores, and barriers have distinct responsibilities

- Executors decide task execution and manage execution resources.
- Semaphores bound how many tasks access a region/resource.
- Futures carry results and exceptions.
- CountDownLatch delivers a one-shot coordination signal.
- CyclicBarrier/Phaser establish rendezvous points across multiple rounds.

Multiple tools can be combined when each genuinely solves a distinct responsibility.

## 18. Comprehensive example: limiting requests and collecting results

Suppose we need to process 20 data items while allowing at most four tasks to access a resource simultaneously, after which the coordinator aggregates results.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;

public class BoundedJobsDemo {
    public static void main(String[] args) throws Exception {
        Semaphore maxInFlight = new Semaphore(4);

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<Integer>> futures = new ArrayList<>();

            for (int i = 1; i <= 20; i++) {
                int itemId = i;

                Callable<Integer> job = () -> {
                    maxInFlight.acquire();

                    try {
                        // Replace with business I/O operation.
                        return itemId * 10;
                    } finally {
                        maxInFlight.release();
                    }
                };

                futures.add(executor.submit(job));
            }

            long total = 0;

            for (Future<Integer> future : futures) {
                total += future.get();
            }

            System.out.println("Total = " + total); // 2100
        }
    }
}
~~~

Here:

1. Virtual threads serve as the execution model.
2. Semaphore caps concurrent resource access.
3. Future returns results or errors.
4. There are no multiple phases, so no barrier is needed.
5. If all workers must wait for a shared start signal, a `CountDownLatch(1)` can be added.

For real services, add timeouts, bounded retries, and rate limiting where needed. **Semaphore does not automatically enforce requests-per-second limits, request timeouts, or retries.**

## 19. Testing and observing concurrent applications

Never conclude concurrent code is correct simply because it ran once without throwing errors.

| Scenario | What to Verify |
|---|---|
| `CountDownLatch(0)` | `await` returns immediately |
| Fewer countDown calls than expected | `await(timeout)` returns `false`; test does not hang |
| Task fails before countDown | Handled by finally/coordinator; errors not swallowed |
| Semaphore with one permit | Never two tasks inside the guarded region when following protocol |
| Thread interrupted before acquire succeeds | No extra release occurs |
| Fair semaphore | Do not expect strict absolute log ordering |
| CyclicBarrier with all parties | Each round trips properly once all arrive |
| One party missing | Timeout/broken occurs; no infinite hang |
| One party interrupted | Other parties detect barrier failure |
| Phaser deregisters a party | Next round no longer waits for that party |
| Phaser forceTermination | Waiting parties exit and observe negative phase values |
| Task canceled before running | Coordinator does not wait forever for a signal that cannot arrive |
| Executor too small | Does not fall into thread-starvation deadlock |

### 19.1. Do not use sleep as synchronization

~~~java
Thread.sleep(100);
// Does not prove another task has finished.
~~~

Busy machines or slow CI environments can make sleep-based tests fail flakily. Wait for exact events using `CountDownLatch`, `Future.get(timeout)`, or equivalent tools.

### 19.2. Metrics are for observation only

- `CountDownLatch.getCount()` is a snapshot count.
- `Semaphore.availablePermits()` does not reserve a permit.
- `CyclicBarrier.getNumberWaiting()` is primarily for debugging and monitoring.
- `Phaser.getRegisteredParties()`, `getArrivedParties()`, and `getUnarrivedParties()` can change while other threads run.

Never replace synchronization APIs with busy loops polling these values.

## 20. Quick selection guide

| You need to… | Start with… | Why |
|---|---|---|
| Open a start gate for multiple workers | `CountDownLatch(1)` | One signal releases many parties |
| Wait for N tasks to signal completion | `CountDownLatch(N)` | Single completion countdown |
| Wait and retrieve task results/errors | `Future.get` or `CompletableFuture.allOf` | Carries success/failure data |
| Limit at most N concurrent calls to an external API | `Semaphore(N)` | Manages permits |
| Fixed worker group meeting across rounds | `CyclicBarrier` | Reusable for the same party count |
| Dynamic workers joining/leaving per phase | `Phaser` | Supports registration and deregistration |
| Only one thread mutating shared data at a time | `synchronized` or `Lock` | Mutual exclusion with proper ownership |
| Many independent blocking I/O tasks | Suitable executor, optionally virtual threads | Schedules execution; still bound external resources |
| Complex multi-task deadlines and cancellation | Explicit coordinator with timeout/cancellation | Single synchronizer alone is insufficient |

## 21. Practice exercises

### Exercise 1: Start gate

Create five workers sharing a `CountDownLatch(1)`. The coordinator submits all five tasks and then signals to open the gate. Build a timed wait mechanism for task completion.

**Question:** Why cannot a latch be reset to open a second-round gate?

### Exercise 2: Connection limit

Create 30 tasks with `Semaphore(4)`. Use `AtomicInteger` to measure how many tasks are concurrently inside the guarded region.

Requirements: never exceed four, release exactly once, and never release if `acquire` was interrupted before obtaining a permit.

**Question:** Why does a semaphore not automatically limit to four requests **per second**?

### Exercise 3: Three-round barrier

Create four workers and a `CyclicBarrier(4)` with a barrier action counting rounds. Then intentionally cause one worker to fail before reaching the barrier.

Requirements: the remaining parties exit via timeout or error, and the coordinator learns that the pipeline failed.

**Question:** Why should you not call `reset` immediately without a recovery protocol?

### Exercise 4: Phaser with changing parties

Create a phaser with a coordinator and two workers. One worker participates only in the first round and then calls `arriveAndDeregister`. The other worker continues for two rounds.

Requirements: never arrive twice in the same phase, check for negative phase after termination, and provide cancellation if waiting exceeds a timeout.

**Question:** Why does a timeout from `awaitAdvanceInterruptibly` not automatically break the phaser?

## 22. Safe design checklist

- [ ] Clearly identified whether the problem is completion signaling, concurrency limiting, or multi-phase barrier synchronization?
- [ ] Do counts/parties match the tasks capable of actually running?
- [ ] If using a fixed thread pool, can all parties actually reach the barrier?
- [ ] Can tasks fail, be canceled before starting, or be interrupted?
- [ ] Does every wait point have a reasonable timeout/deadline?
- [ ] When one party fails, are other parties released and notified of the failure?
- [ ] Does every successful acquire have exactly one matching release?
- [ ] Avoided misusing `availablePermits` to decide access?
- [ ] Handled broken `CyclicBarrier` properly without arbitrary resets?
- [ ] Are phaser register/deregister operations tied cleanly to phases?
- [ ] Distinguished memory visibility from atomicity of shared data?
- [ ] Collected results/exceptions via `Future` when needed?
- [ ] Do tests cover timeouts, interruption, missing parties, and cancellation?
- [ ] Avoided holding locks that prevent other tasks from releasing permits or reaching barriers?
- [ ] Remembered that virtual threads do not solve logic deadlocks or resource limits?

## 23. Summary

- **`CountDownLatch`** is a **one-shot** synchronization gate; count decrements to 0 and never resets.
- **`Semaphore`** manages permits, suitable for bounding concurrency; always release the exact count acquired.
- **`CyclicBarrier`** coordinates a fixed number of parties across multiple rounds; timeouts or interruption can break the barrier.
- **`Phaser`** allows changing party counts and decouples **arriving** from **waiting**; wait timeouts do not auto-terminate.
- Synchronizers establish **happens-before** relationships, yet do not automatically make mutable objects thread-safe.
- **`Future`** and **`CompletableFuture`** are usually a better fit than latches when the primary need is collecting results and observing errors.
- Virtual threads help in many blocking I/O scenarios, but do not eliminate deadlocks, count mismatches, or resource limits.
- Always design **deadlines, interruption, cancellation, cleanup, and progress guarantees** for both coordinator and workers.

## Official references

- [CountDownLatch — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Semaphore — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [CyclicBarrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CyclicBarrier.html)
- [Phaser — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Phaser.html)
- [ExecutorService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Executors — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html)
- [Future — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html)
- [CompletableFuture — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [TimeUnit — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [java.util.concurrent — Memory Consistency Properties](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html)
