# Race Conditions, Cancellation, and Deadlines in Java 8+

> **Parent topic:** Testing and Optimization. In multithreaded applications, race conditions make results depend on execution order; cancellation lets callers request work to stop; deadlines cap how much total time an operation may consume. Correct design requires coordinating the Java Memory Model, synchronization, cooperative interruption, and a shared time budget.

## 1. Objectives

After this lesson, you will be able to identify race conditions and data races; distinguish atomicity, visibility, and ordering; choose among `synchronized`, `Lock`, `Atomic` classes, and concurrent collections; design cancellation via interrupts/`Future`; handle `InterruptedException`; distinguish timeouts from deadlines; use `System.nanoTime()` to compute remaining time; propagate deadlines across queues, locks, retries, and downstream calls; handle races between cancel and commit; shut down `ExecutorService` in a controlled manner; and test these behaviors in Java 8.

## 2. What is a race condition?

A **race condition** occurs when a program's outcome or behavior depends on the order or timing of concurrent operations. A common case is a *data race*: multiple threads access the same shared data, at least one access is a write, and accesses are not properly synchronized.

```java
class Counter {
    int value = 0;

    void increment() {
        value++;
    }
}
```

`value++` is not a single atomic operation. Logically, it consists of reading the value, computing the new value, and writing it back. If two threads both read `0` before either writes, both can write `1`. The final result is `1` even though `increment` was called twice. This is a *lost update*.

### 2.1. An interleaving that causes lost updates

Suppose `value=0`:

| Step | Thread A | Thread B | value |
| --- | --- | --- | ---: |
| 1 | Read 0 | | 0 |
| 2 | | Read 0 | 0 |
| 3 | Compute 1 | | 0 |
| 4 | | Compute 1 | 0 |
| 5 | Write 1 | | 1 |
| 6 | | Write 1 | 1 |

Expected is `2`; actual is `1`. Passing a few runs does not prove code is thread-safe; bad interleavings may happen rarely on a developer machine yet surface under high load or different environments.

### 2.2. Race conditions are broader than data races

Not all race conditions are unsynchronized variable accesses. For instance, two requests both checking inventory and then deducting stock can oversell, even if each individual write is protected. This is a race across a sequence of business actions (*check-then-act*).

```text
if (stock >= requested) {
    stock -= requested;
    acceptOrder();
}
```

Checking and updating must execute as **one atomic operation with respect to the invariant**. Locking only the stock deduction after the check is insufficient; two requests can still observe the old quantity concurrently.

### 2.3. Why does sleep not fix a race?

Adding `Thread.sleep(10)` before or after a write only changes interleaving probabilities. It provides no mutual exclusion, atomicity, or happens-before guarantee. When CPU, scheduler, core count, or load changes, the bug can still reappear. Use synchronization primitives to define correct thread relationships, not delays hoping threads run in order.

## 3. Four concepts to distinguish

| Concept | Question | Common mechanisms |
| --- | --- | --- |
| Atomicity | Can the operation be interleaved and lose updates? | `synchronized`, `Lock`, atomic classes |
| Visibility | Will other threads see the written value? | `volatile`, monitors/locks, concurrent utilities |
| Ordering | Do operations have a happens-before relationship? | monitors, `volatile`, executors/futures, synchronizers |
| Invariant | Do multiple fields/business steps stay consistent together? | A shared lock, transactions, immutable state/CAS |

One solution may guarantee one property without guaranteeing the others. For example, `volatile` gives visibility and ordering for that variable, yet does not make `value++` atomic.

## 4. Java Memory Model and happens-before

The Java Memory Model (JMM) specifies when one thread is guaranteed to observe another thread's actions. *Happens-before* is a memory ordering relation: if A happens-before B, writes before A are guaranteed visible to reads after B under JMM rules.

Several key relationships:

- Unlocking a monitor happens-before every subsequent lock on the same monitor.
- Writing to a `volatile` variable happens-before every subsequent read of that same variable per volatile rules.
- Actions prior to submitting a task to an `ExecutorService` happens-before actions performed by that task.
- Actions in a computation happens-before actions after the caller retrieves the result via `Future.get()`.
- Actions prior to `CountDownLatch.countDown()` happens-before actions following a corresponding successful `await()`.

Synchronization both coordinates execution and establishes visibility/ordering guarantees.

### 4.1. volatile does not make increments atomic

```java
class PublishedState {
    volatile boolean ready;
    int data;

    void publish() {
        data = 42;
        ready = true;
    }
}
```

If a thread reads `ready == true`, volatile rules ensure it sees `data=42` written earlier. However, `volatile int count; count++` remains a read-modify-write and is not atomic. Two threads can still read the same value and overwrite each other. Use `AtomicInteger` or a lock when exact increments are needed.

### 4.2. Safe publication

An object can be constructed properly yet another thread may observe unexpected state if the reference is shared without proper publication. Common approaches:
- Assigning the reference to a `volatile` field.
- Publishing/reading the reference under the same `synchronized` lock.
- Storing in a concurrent collection or atomic reference.
- Initializing in a static initializer.
- Using `final`-field semantics properly and not letting `this` escape the constructor.

Safe publication does not automatically make a mutable object thread-safe. After publication, state mutations still require synchronization or an immutable design.

## 5. Choosing tools to fix races

### 5.1. synchronized protects multi-step invariants

```java
class BankAccount {
    private long balance;

    public synchronized boolean withdraw(long amount) {
        if (amount < 0 || balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    public synchronized long balance() {
        return balance;
    }
}
```

Both check and update reside inside the same critical section. Every thread accessing `account` must use the same monitor; if another method reads/writes the field without the lock, the invariant can still break. Keep critical sections short; avoid calling remote services, waiting on I/O, or running uncontrolled callbacks while holding a monitor.

### 5.2. Atomic classes for a single independent variable

```java
AtomicInteger counter = new AtomicInteger();

int after = counter.incrementAndGet();
int previous = counter.getAndAdd(5);
```

`AtomicInteger`/`AtomicLong` provide atomic read-modify-write for a single variable. `compareAndSet(expected, updated)` is useful for conditional state transitions:

```java
AtomicInteger state = new AtomicInteger(0);
boolean started = state.compareAndSet(0, 1);
```

Only one thread succeeds in transitioning `state` from `0` to `1`. Atomic classes do not automatically protect multiple variables together; if multiple fields must update consistently, use a lock or immutable state via `AtomicReference`/CAS.

### 5.3. Lock when timeouts or interruptible acquisition are needed

`ReentrantLock` supports `lockInterruptibly()` and `tryLock(timeout, unit)`. This is useful when waiting for a lock must also respect cancellation/deadlines:

```java
if (!lock.tryLock(remainingNanos, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("lock deadline exceeded");
}
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

`remainingNanos` must be computed from the request's single deadline; do not grant a fresh full timeout on each attempt. `unlock()` must always be in `finally` after successful acquisition.

### 5.4. Concurrent collections and LongAdder

Use `ConcurrentHashMap`, `BlockingQueue`, `CopyOnWriteArrayList`, or concurrent utilities when their semantics fit. Methods like `putIfAbsent`/`computeIfAbsent` provide atomic semantics for the described operation; callbacks should be short and avoid non-idempotent side effects.

`LongAdder` fits high-contention statistics counters when throughput is prioritized. `sum()` is not an atomic snapshot while updates are in flight. Do not use it for account balances, unique sequence numbers, or business synchronization conditions.

## 6. Cancellation: requesting work to stop

Cancellation in Java is normally **cooperative cancellation**: one thread requests a task to stop; the task must check for the request, clean up resources, and exit. Java provides no safe way to forcibly terminate an arbitrary thread at an arbitrary instruction.

Common APIs:
- `Thread.interrupt()`: sets the interrupt status or wakes a thread waiting in an interruptible API.
- `Future.cancel(boolean)`: requests cancellation of the computation represented by the `Future`; passing `true` permits the implementation to try interrupting the running thread if known.
- `ExecutorService.shutdown()`: rejects new tasks and lets submitted tasks finish.
- `ExecutorService.shutdownNow()`: best-effort interrupts running tasks and drains queued tasks; does not guarantee running tasks have terminated when the method returns.

### 6.1. Interrupt is a signal, not a thread kill

When a thread is inside `sleep`, `wait`, `join`, or another interruptible blocking operation, an interrupt can cause the method to throw `InterruptedException`. For many blocking operations, the exception is thrown after **the interrupt status is cleared**.

For CPU loops that call no blocking APIs, an interrupt usually only sets the flag. The task must check it:

```java
while (!Thread.currentThread().isInterrupted()) {
    doOneSmallUnitOfWork();
}
cleanup();
```

Never write unbounded loops without cancellation checks, especially for tasks running in thread pools.

### 6.2. Handling InterruptedException properly

If the current method can propagate the exception to its caller, declare `throws InterruptedException`. If it cannot propagate it, usually restore the interrupt status before exiting:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Never swallow the exception and continue as if nothing happened. `Thread.interrupted()` reads **and clears** the interrupt status; `Thread.currentThread().isInterrupted()` reads it without clearing.

### 6.3. Why not use Thread.stop()?

Forcibly stopping a thread can leave locks/monitors and invariants in inconsistent states. `Thread.stop()` and similar coercive thread-control APIs have long been deprecated; never use them to implement cancellation. Use interrupts, cancellation state, timeouts, resource closing, and safe-boundary cleanup.

## 7. Future.cancel and practical limits

```java
Future<Result> future = executor.submit(task);

// When the caller no longer needs the result:
boolean accepted = future.cancel(true);
```

- If the task has not started, the executor will not run it if cancellation succeeds.
- If the task is running, `cancel(true)` attempts to interrupt the known worker thread.
- The task can stop promptly if waiting in an interruptible API or checking interrupts regularly.
- A task that ignores interrupts, is stuck in a non-interruptible API, or runs native code may keep executing.
- `isCancelled()` and `isDone()` reflect `Future` state; they **do not prove side effects have stopped**.

`cancel(false)` requests cancellation without interrupting an already-running computation. It can still prevent unstarted tasks; do not use it if you need to wake a waiting worker.

### 7.1. Future.get(timeout) does not cancel the task automatically

```java
try {
    Result result = future.get(200, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Issue a separate cancellation request.
}
```

`get(timeout)` only bounds how long **the caller waits for the result**. Upon timeout, the task may still be running. To request it to stop, call `cancel` or use an appropriate cancellation protocol. Callers must also handle `ExecutionException`, `CancellationException`, and `InterruptedException`.

### 7.2. CompletableFuture in Java 8 has an important difference

`CompletableFuture` is great for composing async stages. However, in Java 8, `cancel(mayInterruptIfRunning)` behaves as a form of exceptional completion with `CancellationException`. The `mayInterruptIfRunning` parameter **has no effect** in this implementation because `CompletableFuture` does not directly control the computation that completes it.

If you need to actually interrupt a worker, keep the `Future` returned by `ExecutorService.submit` or build a cancellation token/bridge with clear lifecycle. Cancelling one stage does not inherently stop network calls, source tasks, or previously created stages.

Methods like `orTimeout` and `completeOnTimeout` arrived in Java 9 and do not exist in Java 8. For Java 8 modules, implement timeouts with `Future.get(timeout)`, `ScheduledExecutorService`, or managed deadlines.

## 8. How do deadlines and timeouts differ?

A **timeout** is typically the maximum duration for a single wait operation, such as waiting 100 ms for a lock or 200 ms on a `Future`.

A **deadline** is the time limit for the entire operation. Multiple steps share one deadline:
- Waiting for the task to be picked from a queue.
- Acquiring locks.
- Calling downstream services.
- Retrying after transient failures.
- Performing I/O reads/writes.
- Completing processing and committing.

If each layer starts a fresh 500 ms timeout, a 4-layer request could stretch nearly 2 seconds, not counting queueing or retries. An end-to-end deadline guarantees all layers consume **a single time budget**.

### 8.1. Use System.nanoTime() for elapsed time

`System.nanoTime()` measures relative monotonic time within the same JVM; it does not represent UTC time or calendar timestamps. It is suited for measuring elapsed time and timeouts. Do not use `System.currentTimeMillis()` to measure intervals because wall clocks can be adjusted by time synchronization or OS operations.

To avoid overflow when adding end timestamps, subtract instead:

```java
long started = System.nanoTime();
long budget = TimeUnit.MILLISECONDS.toNanos(500);

// After a processing step:
long elapsed = System.nanoTime() - started;
long remaining = budget - elapsed;

if (remaining <= 0) {
    throw new TimeoutException("deadline exceeded");
}
```

Do not test `System.nanoTime() >= started + budget`. Addition can overflow. Elapsed/remaining calculations via subtraction work safely for practical intervals below roughly 292 years under signed `long` nanoseconds.

### 8.2. One deadline across multiple layers

Create the deadline **before submitting** so queue delay is counted as well:

```java
long started = System.nanoTime();
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(500);

Future<Result> future = executor.submit(task);

long remaining = budgetNanos - (System.nanoTime() - started);
if (remaining <= 0) {
    future.cancel(true);
    throw new TimeoutException("request deadline exceeded");
}

Result result = future.get(remaining, TimeUnit.NANOSECONDS);
```

Each layer receives the same deadline/budget object or computes remaining time from the same start point. Never allocate a fresh timeout per call. When retrying, backoff delays also draw from the total budget.

`nanoTime` has an arbitrary JVM-local origin; never serialize raw `nanoTime` values across JVMs or hosts. Distributed deadlines require an explicit protocol, such as UTC wall-clock deadlines with clock-skew rules or remaining budgets accounting for transmission and hop overhead.

### 8.3. Deadlines do not guarantee exact scheduler wakeups

A timeout is an upper bound the API tries to honor; the scheduler/OS can wake a thread late. Never interpret a 100 ms timeout as a guarantee that the CPU will resume execution at exactly 100 ms. Timed APIs generally wait at least the requested interval and detect expiration on a best-effort basis.

### 8.4. Per-layer timeouts can exceed the overall deadline

A connection with a 300 ms connect timeout and a 300 ms read timeout does not mean the whole request finishes within 300 ms. Multiple reads, retries, or queue delays can occur. I/O adapters must accept the remaining budget and configure matching timeouts; if an API only supports per-operation timeouts, check the deadline between operations.

## 9. Using remaining budget with timed APIs

Compute `remainingNanos` from the same deadline and pass it to each wait:

```java
long remaining = deadline.remainingNanos();
if (remaining <= 0) {
    throw new TimeoutException("expired");
}

if (!lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("lock timeout");
}
try {
    // Critical section.
} finally {
    lock.unlock();
}
```

Common APIs with timeout overloads:
- `Future.get(timeout, unit)`.
- `Lock.tryLock(timeout, unit)`.
- `CountDownLatch.await(timeout, unit)`.
- `BlockingQueue.poll(timeout, unit)` and `offer(timeout, unit)`.
- `Condition.awaitNanos(nanos)`.
- `ExecutorService.awaitTermination(timeout, unit)`.

Always check return values. For example, `CountDownLatch.await(timeout, unit)` returns `false` on timeout; `tryLock` returns `false` if the lock was not acquired; `poll` returns `null` if no element arrived in time. Timeouts do not always throw exceptions.

### 9.1. Retries and backoff must consume the same deadline

```java
while (true) {
    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("retry budget exhausted");
    }

    try {
        return callDownstream(remaining);
    } catch (TemporaryFailure failure) {
        long delay = computeBackoffNanos();
        remaining = deadline.remainingNanos();
        if (remaining <= delay) {
            throw new TimeoutException("no budget for retry");
        }
        TimeUnit.NANOSECONDS.sleep(delay);
    }
}
```

This is pseudocode intended for a method declaring `throws InterruptedException, TimeoutException`. Backoff must not reset the deadline. If `sleep` is interrupted, propagate the interruption or restore the interrupt status per the method's contract.

## 10. Races between cancellation and completion

A task can complete right as the caller requests cancellation:
- Task completed first: `cancel` may return `false`.
- Task had not completed: `cancel` may succeed and mark the `Future` cancelled.
- Task performed side effects before publishing the result: caller may see cancelled even though side effects already occurred.
- Task ignores interrupts: `Future` is marked cancelled while underlying code keeps running.

Hence, cancellation is not rollback.

### 10.1. Set clear commit boundaries

For business operations, separate:
1. Computing/preparing data.
2. Checking cancellation/deadline.
3. Committing via a transaction or atomic operation.
4. Returning the result.

If cancellation arrives after commit succeeds, the application must treat it as a committed outcome rather than pretending data did not change. For retried requests, use idempotency keys/deduplication to avoid running side effects twice.

Checking `isInterrupted()` immediately before commit only narrows the race window; it does not make check-and-commit atomic. If cancellation must strictly beat commit or commit must beat cancellation, use a state machine, lock, or transaction to arbitrate both events.

### 10.2. Atomic state transitions when one side must win

```java
AtomicInteger state = new AtomicInteger(0);
// 0 = RUNNING, 1 = CANCELLED, 2 = COMMITTED

boolean cancellationWon = state.compareAndSet(0, 1);
boolean commitWon = state.compareAndSet(0, 2);
```

Only one transition out of `RUNNING` can win. This example protects only an in-memory state transition; if committing involves a database, use transactions or conditional updates synchronized with business state. A local `AtomicInteger` does not replace a distributed transaction.

## 11. Executor lifecycle and cancellation

`ExecutorService.shutdown()` blocks new tasks and lets submitted tasks complete. It **does not wait** for all tasks to finish. To wait, call `awaitTermination`.

`shutdownNow()` attempts to interrupt running tasks and returns unstarted tasks; it likewise does not wait for running tasks to terminate. Workers that ignore interrupts can keep the pool alive longer than expected.

A two-phase shutdown pattern:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
        executor.shutdownNow();
        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            // Log or record that pool did not terminate.
        }
    }
} catch (InterruptedException ex) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

The shutdown wait timeout should align with the service/lifecycle deadline. Do not ignore the boolean return value of `awaitTermination`; record unresponsive tasks for investigation. Do not create a new thread pool per request without a resource management plan.

## 12. Testing concurrency properly

Concurrency tests should not just run once and hope a race appears. Control interleavings explicitly:
- Use `CountDownLatch` to synchronize start/completion points.
- Use `CyclicBarrier` to force multiple threads to meet at a point right before writing.
- Use `Future.get(timeout)` so tests never hang indefinitely.
- Set an overall timeout on test suites and clean up executors in `finally`.
- Test cancellation while queued, running, already completed, and committing.
- Test interruption while waiting and while running a CPU loop.
- Verify side effects, not just `Future.isCancelled()`.
- Use stress tests or JCStress when searching for Java Memory Model-level races; a single unit test does not exhaustively prove thread safety.

Do not rely on `Thread.sleep` to coordinate interleavings. Sleep is only suitable for coarse timing tests with wide margins; latches and barriers make tests reproducible and far less flaky.

## 13. Complete Java 8 program

The program below verifies:
- Forcing two threads to read the same value before writing to reproduce a lost update.
- Using `AtomicInteger` to preserve both increments.
- Creating a monotonic deadline and waiting for its budget to expire.
- Using `Future.get(timeout)` to cap waiting time, then explicitly calling `cancel(true)`.
- Task catching `InterruptedException`, recording the signal, and restoring the interrupt status.
- Asserting outcomes with `AssertionError`; no `-ea` flag required.

Save as `RaceCancellationDeadlineDemo.java`:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class RaceCancellationDeadlineDemo {
    static final class UnsafeCounter {
        int value;

        void increment(CyclicBarrier gate) throws Exception {
            int observed = value;
            gate.await(1, TimeUnit.SECONDS);
            value = observed + 1;
        }
    }

    static final class Deadline {
        private final long startedAtNanos;
        private final long budgetNanos;

        private Deadline(long budgetNanos) {
            this.startedAtNanos = System.nanoTime();
            this.budgetNanos = budgetNanos;
        }

        static Deadline after(long timeout, TimeUnit unit) {
            if (timeout <= 0) {
                throw new IllegalArgumentException("timeout must be positive");
            }
            long nanos = unit.toNanos(timeout);
            return new Deadline(nanos);
        }

        long remainingNanos() {
            long elapsed = System.nanoTime() - startedAtNanos;
            long remaining = budgetNanos - elapsed;
            return remaining > 0 ? remaining : 0L;
        }

        boolean isExpired() {
            return remainingNanos() == 0L;
        }
    }

    private static void stop(ExecutorService executor) {
        executor.shutdownNow();
        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("executor did not terminate");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService racePool = Executors.newFixedThreadPool(2);
        int unsafeValue;
        int atomicValue;
        try {
            UnsafeCounter unsafe = new UnsafeCounter();
            CyclicBarrier unsafeGate = new CyclicBarrier(2);
            Future<?> unsafeA = racePool.submit(() -> {
                unsafe.increment(unsafeGate);
                return null;
            });
            Future<?> unsafeB = racePool.submit(() -> {
                unsafe.increment(unsafeGate);
                return null;
            });
            unsafeA.get(2, TimeUnit.SECONDS);
            unsafeB.get(2, TimeUnit.SECONDS);
            unsafeValue = unsafe.value;

            AtomicInteger safe = new AtomicInteger(0);
            CyclicBarrier safeGate = new CyclicBarrier(2);
            Future<?> safeA = racePool.submit(() -> {
                safeGate.await(1, TimeUnit.SECONDS);
                safe.incrementAndGet();
                return null;
            });
            Future<?> safeB = racePool.submit(() -> {
                safeGate.await(1, TimeUnit.SECONDS);
                safe.incrementAndGet();
                return null;
            });
            safeA.get(2, TimeUnit.SECONDS);
            safeB.get(2, TimeUnit.SECONDS);
            atomicValue = safe.get();
        } finally {
            stop(racePool);
        }

        Deadline deadline = Deadline.after(25, TimeUnit.MILLISECONDS);
        boolean initiallyPositive = deadline.remainingNanos() > 0;
        TimeUnit.NANOSECONDS.sleep(deadline.remainingNanos());
        boolean expired = deadline.isExpired();

        ExecutorService cancellationPool =
                Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch interruptObserved = new CountDownLatch(1);
        AtomicBoolean workerSawInterrupt = new AtomicBoolean(false);
        Future<String> future;
        boolean timedOut;
        boolean cancellationAccepted;
        boolean workerStoppedCooperatively;
        boolean markedCancelled;
        boolean getReportedCancellation;

        try {
            future = cancellationPool.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unexpected completion";
                } catch (InterruptedException ex) {
                    workerSawInterrupt.set(true);
                    Thread.currentThread().interrupt();
                    interruptObserved.countDown();
                    return "interrupted";
                }
            });

            require(started.await(1, TimeUnit.SECONDS),
                    "worker did not start");

            timedOut = false;
            try {
                future.get(20, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                timedOut = true;
            }

            cancellationAccepted = future.cancel(true);
            workerStoppedCooperatively =
                    interruptObserved.await(1, TimeUnit.SECONDS);
            markedCancelled = future.isCancelled();

            getReportedCancellation = false;
            try {
                future.get();
            } catch (CancellationException expected) {
                getReportedCancellation = true;
            }
        } finally {
            stop(cancellationPool);
        }

        System.out.println("unsafe counter after two increments: "
                + unsafeValue);
        System.out.println("atomic counter after two increments: "
                + atomicValue);
        System.out.println("deadline initially had budget: "
                + initiallyPositive);
        System.out.println("deadline expired: " + expired);
        System.out.println("Future.get timed out: " + timedOut);
        System.out.println("Future.cancel(true) accepted: "
                + cancellationAccepted);
        System.out.println("worker observed interrupt: "
                + workerStoppedCooperatively);
        System.out.println("Future marked cancelled: " + markedCancelled);
        System.out.println("Future.get reports cancellation: "
                + getReportedCancellation);

        require(unsafeValue == 1, "expected deterministic lost update");
        require(atomicValue == 2, "atomic counter lost an update");
        require(initiallyPositive, "deadline had no initial budget");
        require(expired, "deadline did not expire");
        require(timedOut, "Future.get did not time out");
        require(cancellationAccepted, "cancellation was not accepted");
        require(workerStoppedCooperatively && workerSawInterrupt.get(),
                "worker did not observe cancellation interrupt");
        require(markedCancelled && getReportedCancellation,
                "Future cancellation state was not observed");
        System.out.println("Checks passed.");
    }
}
```

Compile on JDK 9+ targeting Java 8 APIs/bytecode:

```bash
javac --release 8 RaceCancellationDeadlineDemo.java
java RaceCancellationDeadlineDemo
```

On JDK 8, run `javac RaceCancellationDeadlineDemo.java` and `java RaceCancellationDeadlineDemo`.

**Actual stdout verified on JDK 24:**

```text
unsafe counter after two increments: 1
atomic counter after two increments: 2
deadline initially had budget: true
deadline expired: true
Future.get timed out: true
Future.cancel(true) accepted: true
worker observed interrupt: true
Future marked cancelled: true
Future.get reports cancellation: true
Checks passed.
```

```text
unsafe counter after two increments: 1
atomic counter after two increments: 2
deadline initially had budget: true
deadline expired: true
Future.get timed out: true
Future.cancel(true) accepted: true
worker observed interrupt: true
Future marked cancelled: true
Future.get reports cancellation: true
Checks passed.
```

### 13.1. Explaining the output

- Both tasks in `UnsafeCounter` read the same value before passing the `CyclicBarrier`; each computes `0 + 1` and writes `1`. The final value is `1` even though two increments ran.
- `AtomicInteger.incrementAndGet()` performs an atomic read-modify-write, so two increments produce `2`.
- `Deadline` captures start time and budget, then computes remaining via `nanoTime` subtraction; the example waits out a 25 ms budget and ends in the expired state.
- `Future.get(20 ms)` times out because the worker is blocked on an unreleased `CountDownLatch`. Timeout only stops the waiting caller.
- `cancel(true)` sends an interrupt to the running worker. Blocked in `await()`, the worker catches `InterruptedException`, records the signal, restores the interrupt status, and exits.
- The `Future` is marked cancelled and `get()` throws `CancellationException`; that reflects the `Future` state. The program also awaits the latch to verify the worker actually observed the interrupt.
- `Checks passed.` prints only after all conditions are actively verified via `AssertionError`.

**Demo limitations:** `UnsafeCounter` intentionally contains a data race purely to reproduce the bug. `Deadline` is a JVM-local monotonic budget, not a timestamp for cross-host transmission. The cancellation test uses an interruptible `CountDownLatch`; non-interruptible tasks require stopping mechanisms tailored to their APIs or resources.

## 14. Reusable deadline pattern

A small `Deadline` class lets multiple layers share a single start time and budget:

```java
final class Deadline {
    private final long startedAtNanos = System.nanoTime();
    private final long budgetNanos;

    Deadline(long timeout, TimeUnit unit) {
        if (timeout <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        this.budgetNanos = unit.toNanos(timeout);
    }

    long remainingNanos() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long remaining = budgetNanos - elapsed;
        return remaining > 0 ? remaining : 0L;
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }

    void throwIfExpired() throws TimeoutException {
        if (isExpired()) {
            throw new TimeoutException("deadline exceeded");
        }
    }
}
```

Multi-layer invocation example:

```java
Result handle(Request request, Deadline deadline)
        throws InterruptedException, ExecutionException, TimeoutException {
    deadline.throwIfExpired();

    long remaining = deadline.remainingNanos();
    Future<Result> future = executor.submit(
            () -> service.call(request));

    remaining = deadline.remainingNanos();
    if (remaining == 0) {
        future.cancel(true);
        throw new TimeoutException("request expired");
    }

    try {
        return future.get(remaining, TimeUnit.NANOSECONDS);
    } catch (TimeoutException ex) {
        future.cancel(true);
        throw ex;
    }
}
```

The snippet belongs inside a class with an `executor` field and appropriate `Request`/`Result` types. The deadline must be created at the entry point before the request is queued; creating it after the task starts misses queue delay. Downstream layers receive the same `Deadline` object or start/budget rather than allocating a new budget.

### 14.1. Propagating deadlines across process boundaries

`nanoTime` values have no meaning outside the JVM that generated them. Never send raw `nanoTime` numbers over RPC, store them in a database, or compare them across two hosts. In distributed systems, choose a clear protocol:
- Pass a UTC wall-clock deadline with explicit clock-skew and clock-sync policies.
- Pass remaining budget while deducting serialization, transmission, and queue delays per protocol rules.
- Use the RPC framework's standard deadline metadata when the framework provides end-to-end semantics.

Do not add fresh default timeouts at each service hop, as that causes total duration to exceed the original request's SLA.

## 15. Cancellation tokens for tasks without thread ownership

Sometimes a component holds no `Future` or does not control threads directly. You can pass a cancellation token:

```java
final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException();
        }
    }
}
```

Workers poll the token at safe points, such as between batches or before committing. A token does not automatically wake blocked threads; if the task waits on I/O or a queue, interrupt or close the underlying resource. Tokens can be paired with deadlines so tasks stop when **cancelled or out of time**.

Do not share one `AtomicBoolean` across independent requests if cancelling request A could stop request B. Tokens should be scoped cleanly to one operation or request.

## 16. Scheduled cancellation and timeout orchestration

`ScheduledExecutorService` can schedule cancellation when a deadline expires:

```java
ScheduledFuture<?> alarm = scheduler.schedule(
        () -> taskFuture.cancel(true),
        remainingNanos,
        TimeUnit.NANOSECONDS);

try {
    return taskFuture.get(remainingNanos, TimeUnit.NANOSECONDS);
} finally {
    alarm.cancel(false);
}
```

This is an illustrative pattern requiring care around races between task completion and timer firing. Cancel the alarm in `finally` to avoid retaining unneeded tasks/resources; the timer callback must be idempotent and perform no business side effects. When using `get(timeout)` with the same remaining budget as shown, a separate timer is usually only needed when another system must receive a cancellation signal, not merely for caller timeout.

Never create a new `ScheduledExecutorService` per request. Use a lifecycle-managed scheduler with appropriate queue limits, metrics, and shutdown handling. If the timeout callback and task completion fire almost simultaneously, a state machine or atomic transition decides the final state.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `count++` is atomic | Lost updates | `AtomicInteger` or lock |
| Adding only `volatile` to `count++` | Visibility without atomicity; still loses updates | Atomic read-modify-write |
| Using `sleep` to avoid races | Bugs merely happen less often | Synchronization primitives |
| Locking only the write after a check | Check-then-act still races | Lock the entire invariant |
| Using `AtomicInteger` for multiple related fields | State can become inconsistent | Single lock or immutable aggregate |
| Treating `cancel(true)` as a thread kill | Tasks may ignore interrupts | Cooperative cancellation and cleanup |
| Assuming `Future.get(timeout)` cancels the task | Task keeps running after `TimeoutException` | Explicitly call `cancel` / close resources |
| Swallowing `InterruptedException` | Caller loses cancellation signal | Propagate or restore interrupt |
| Using `Thread.interrupted()` merely to check | Accidentally clears flag | Use `isInterrupted()` |
| Treating `Future.isCancelled()` as proof task stopped | Side effects may still be running | Observe task termination/cleanup |
| Cancelling `CompletableFuture` expecting worker interrupt | Java 8 `CompletableFuture` does not control workers | Keep real task `Future` or token |
| Creating fresh timeouts at every service | Total time exceeds request SLA | Propagate shared deadline |
| Using `currentTimeMillis` for elapsed time | Wall clock can jump | `nanoTime` |
| Comparing `now >= start + timeout` | Can overflow | `now - start >= timeout` |
| Sending `nanoTime` across hosts | Different origins | Protocol deadline/remaining budget |
| Assuming timeouts guarantee exact wakeup time | Threads may wake late | Design time margins and monitor latency |
| Calling `shutdownNow` and assuming pool stopped | Non-interruptible tasks may still run | `awaitTermination` and check return value |
| Committing before checking cancellation | Side effects already occurred | Define commit boundaries/state machine |
| Resetting timeouts on retries | Request stretches per retry | Share remaining budget |

## 18. Testing and operating in production

### 18.1. Deliberate race tests

Use latches/barriers to force threads to meet at chosen points. Verify invariants after all `Future`s complete; apply timeouts so tests cannot hang. For Java Memory Model-level races, use stress testing or JCStress for higher confidence; a single unit test cannot prove all interleavings are safe.

### 18.2. Testing cancellation across states

Test tasks still queued when cancelled; tasks blocked in interruptible methods; tasks running CPU loops with interrupt checks; tasks ignoring interrupts or blocked on non-interruptible APIs; tasks that committed before the caller observed the `Future`; callers interrupted during `Future.get` or `await`; and timer timeouts colliding with task completion.

Verify `Future` status, thread/task termination, resource cleanup, and side effects—not just `isCancelled()`.

### 18.3. Useful metrics and logs

Track request/task timeouts per layer and end-to-end deadline; queue wait, lock wait, downstream latency, and retry/backoff delays; requested cancellations, workers observing interrupts, and tasks still running post-cancel; executor active count, queue depth, rejected tasks, and shutdown duration; and race/invariant violations plus CAS retry counts if applicable.

Do not log sensitive data or full payloads just to debug concurrency. Correlation IDs and operation IDs are usually sufficient to correlate logs across layers.

### 18.4. Deadlines need cleanup budget

Even when a business deadline expires, a task may need a brief window to roll back, close files, or return connections. Distinguish core execution time from cleanup time; do not skip cleanup just because the caller timed out. Cleanup should be bounded, idempotent, and avoid holding locks too long.

## 19. Distinguishing Java 8 APIs from newer additions

Core APIs used in this article have existed since Java 5–8: `ExecutorService`/`Future`, `interrupt`, `synchronized`, `Lock`, `AtomicInteger`, `CountDownLatch`, `CyclicBarrier`, `ScheduledExecutorService`, `CompletableFuture`, and `TimeUnit`. These remain current and appropriate for a Java 8 module.

Some utilities added after Java 8:
- `CompletableFuture.orTimeout`/`completeOnTimeout`: since Java 9.
- `ExecutorService.close()`: since Java 19.
- Virtual threads: since Java 21.

Newer APIs are useful on modern JDKs, but must not be used in code that must compile with Java 8. Never rely on `Thread.stop`/`suspend`/`resume` or legacy coercive thread mechanisms for cancellation.

## 20. Current official documentation

- [Oracle Java SE 8 — Thread](https://docs.oracle.com/javase/8/docs/api/java/lang/Thread.html): `interrupt`, `isInterrupted`, `interrupted`, and how `InterruptedException` affects interrupt status.
- [Oracle Java SE 8 — Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html): `cancel`, `get(timeout)`, `isCancelled`, and `isDone`.
- [Oracle Java SE 8 — CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html): cancellation without using interrupts to control computation.
- [Oracle Java SE 26 — System.nanoTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html): monotonic elapsed time and overflow-safe timeout comparison.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): `cancel`/`get` semantics and best-effort interruption.
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`, and memory consistency.
- [Oracle Java SE 26 — AtomicInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic increment/CAS and side-effect-free update functions.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): `lockInterruptibly` and `tryLock(timeout)`.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): `await(timeout)`, interruption, and happens-before.
- [Java Language Specification — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): monitors, synchronization, and the Java Memory Model.

**Takeaway:** Race conditions must be solved with appropriate atomicity, visibility, and invariants. Cancellation is a cooperative signal; an interrupt is not a kill command. Timeouts bound a single wait, while deadlines cap the shared budget of the entire request. Use `nanoTime` to compute remaining time, propagate deadlines through every layer, handle cancellation/commit races, and confirm tasks actually stop before considering work complete.
