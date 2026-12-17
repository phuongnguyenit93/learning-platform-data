# `park`/`unpark`, `interrupt`, and Cooperative Task Cancellation

A Java thread should not be abruptly stopped from the outside while holding locks, updating data, or using resources. Java uses **cooperative cancellation**: the requester sends a cancellation signal, while the running thread observes the signal at safe points, stops work, and releases resources.

Two groups of mechanisms typically work together:

- **`interrupt`** is a signal asking a thread to pay attention to stopping or changing its activity. Many blocking APIs respond to this signal by throwing `InterruptedException`, waking the thread, or altering wait state.
- **`park`/`unpark`** are low-level primitives of `LockSupport`. A thread can pause until it has a permit, is interrupted, or is awakened for another reason; another thread can grant a permit via `unpark`.

These primitives do not by themselves decide whether work is cancelled. The application must define stopping conditions, how to wake the thread, when to check signals, and cleanup procedures. If code ignores interrupts or keeps calling `park` while the interrupt flag is set, the task may fail to stop or enter a busy loop.

## 1. Task Cancellation in Java Is a Cooperative Protocol

Cancelling a task typically involves four steps:

1. **Request cancellation:** the caller or management layer sends a signal to the task.
2. **Wake up if waiting:** if the task is blocked in an interruptible operation or parked, the signal must give it an opportunity to proceed.
3. **Observe and stop at a safe point:** the task checks the signal, stops accepting new work, and finishes in-flight work according to policy.
4. **Cleanup:** close resources, return buffers, finalize state, and terminate the thread/task.

~~~mermaid
flowchart TD
    A["Caller requests cancellation"] --> B["Set cancellation state"]
    B --> C["Send interrupt / unpark as appropriate"]
    C --> D["Task is running or awakened"]
    D --> E{"Did task observe signal?"}
    E -- "No" --> F["Continue to next checkpoint"]
    F --> D
    E -- "Yes" --> G["Stop accepting new work and exit"]
    G --> H["finally: clean up resources"]
    H --> I["Task completes / thread terminates"]
~~~

This is an application-level protocol. The JVM does not automatically terminate every task just because a thread receives an interrupt. A thread can continue running if the code does not check the signal or is inside an operation that does not respond to interruption.

### 1.1. Why Not Use Forcible Stop Mechanisms?

APIs such as `Thread.stop()`, `Thread.suspend()`, and `Thread.resume()` were deprecated long ago because they can corrupt invariants and cause deadlocks. Stopping a thread at an arbitrary instruction can leave shared objects half-updated or release monitors in an inconsistent state.

A safer design is to let the thread stop itself at a point where it can complete or abort its current operation, then execute `finally` to release resources.

## 2. `LockSupport.park` and `unpark`

`java.util.concurrent.locks.LockSupport` provides low-level primitives for pausing and waking threads:

~~~java
LockSupport.park();
LockSupport.unpark(thread);
~~~

Each thread has a **permit** managed by `LockSupport`. You can think of the permit as a flag allowing the thread to pass through its next `park`:

- If the permit is already available, `park()` consumes the permit and returns immediately.
- If no permit is available, `park()` can put the thread into a waiting state.
- `unpark(thread)` makes that thread's permit available.
- Permits do not accumulate into a counter: calling `unpark` multiple times before a thread parks still creates at most one permit.

This mechanism differs from a counting semaphore. Calling `unpark` multiple times does not create multiple wakeups for the thread to consume later.

### 2.1. `unpark` Before `park` Does Not Lose the Signal

Example:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.locks.LockSupport;

CountDownLatch ready = new CountDownLatch(1);
Thread worker = new Thread(() -> {
    System.out.println("before park");
    ready.countDown();
    LockSupport.park();
    System.out.println("after park");
});

worker.start();
ready.await();
LockSupport.unpark(worker);
worker.join();
~~~

The worker has started and signaled that it is about to reach the park point before the caller calls `unpark`. If a permit is granted to a live thread before that thread calls `park()`, the next `park` consumes the permit and returns immediately. Calling `unpark` on an unstarted or already terminated `Thread` does not create a permit for future use.

If the worker observes another condition and never calls `park`, the permit may still remain for a subsequent `park` call to consume. This is another reason to always check the predicate after each `park` returns.

### 2.2. A Permit Is Not Business Condition State

A permit only allows a single `park` call to return. It does not indicate that a queue has an item, data is ready, or a task was cancelled.

Therefore, do not write logic like:

~~~java
LockSupport.park();
processNextItem();
~~~

and assume that whenever `park` returns there is an item. `park` can return due to a permit, an interrupt, or a spurious return. Code must verify the actual condition after returning.

The correct pattern has the form:

~~~java
while (!conditionIsSatisfied()) {
    LockSupport.park(this);
}
processWhenReady();
~~~

In real concurrent code, the condition must be read/written using an appropriate synchronization mechanism such as `volatile`, `AtomicBoolean`, locks, or a high-level synchronization construct. Do not use permits alone to pass data state.

## 3. `park` Can Return for Multiple Reasons

A call to `park` does not promise that the thread only returns after receiving `unpark`. Per the API contract, it can return when:

- The thread has a permit.
- The thread is interrupted.
- A spurious wakeup occurs without an intended application cause.

In particular, if the thread already has its interrupt status set before calling `park`, the call can return immediately. `park` does not throw `InterruptedException` and does not clear the interrupt status.

That is why you must recheck the condition in a loop and check your interrupt policy after every `park`.

### 3.1. `park` Does Not Automatically Clear the Interrupt Flag

Example:

~~~java
Thread.currentThread().interrupt();

LockSupport.park();

System.out.println(Thread.currentThread().isInterrupted()); // true
~~~

After `park` returns due to interruption, the interrupt status remains set. If code does not check the flag and calls `park` again, the next call can also return immediately. A loop that fails to check interruption can consume CPU continuously.

### 3.2. Using a Blocker for Diagnostics

You can pass a blocker object:

~~~java
LockSupport.park(this);
~~~

The blocker does not participate in wakeup conditions. It gives diagnostic tools context about why the thread is parked. You can retrieve the blocker via:

~~~java
Object blocker = LockSupport.getBlocker(thread);
~~~

In a HotSpot thread dump, a parked thread can appear as `WAITING (parking)` or `TIMED_WAITING (parking)` with a stack passing through `LockSupport.park`. Blocker information helps readers tell whether the thread is waiting on a queue, synchronizer, or specific condition.

## 4. Timed Variants of `park`

`LockSupport` has several variants:

| API | Meaning |
|---|---|
| `park()` | Wait without timeout |
| `park(Object blocker)` | Wait and attach a blocker for diagnostics |
| `parkNanos(long nanos)` | Wait at most a duration in nanoseconds |
| `parkNanos(Object blocker, long nanos)` | Wait with timeout and blocker |
| `parkUntil(long deadline)` | Wait until an absolute timestamp in epoch milliseconds |
| `parkUntil(Object blocker, long deadline)` | Wait until an absolute timestamp with blocker |

`parkNanos` uses a relative duration; `parkUntil` uses an absolute wall-clock deadline. If you need to measure a timeout for a wait interval, you should usually use `System.nanoTime()` to compute elapsed time because it does not depend on system clock adjustments.

### 4.1. Computing a Deadline to Avoid Extending Timeouts Unintentionally

If a thread wakes up spuriously multiple times, calling `parkNanos(timeout)` again with the full initial timeout on each wakeup can cause the total wait time to far exceed the intended bound.

Instead, compute the deadline once and on each iteration park only for the remaining duration:

~~~java
static boolean awaitReady(
        java.util.concurrent.atomic.AtomicBoolean ready,
        long timeout,
        java.util.concurrent.TimeUnit unit) throws InterruptedException {

    long timeoutNanos = unit.toNanos(timeout);
    long deadline = System.nanoTime() + timeoutNanos;

    while (!ready.get()) {
        if (Thread.interrupted()) {
            throw new InterruptedException("Interrupted while waiting");
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return ready.get();
        }

        LockSupport.parkNanos(ready, remaining);
    }

    return true;
}
~~~

This example illustrates timeout and interrupt policy. In production systems, validate reasonable input timeouts, define overflow handling for extremely large durations, and clearly decide which condition wins when readiness and interruption occur almost simultaneously.

## 5. Using `park`/`unpark` with Shared Conditions and State

A synchronizer cannot rely on permits as the source of truth. It needs a state variable with visibility and a wakeup protocol.

Example of a one-shot gate with a single waiting thread:

~~~java
import java.util.concurrent.locks.LockSupport;

final class OneShotGate {
    private volatile boolean open;
    private volatile Thread waiter;

    void await() throws InterruptedException {
        waiter = Thread.currentThread();

        while (!open) {
            if (Thread.interrupted()) {
                throw new InterruptedException("Gate wait interrupted");
            }

            LockSupport.park(this);
        }
    }

    void open() {
        open = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
~~~

How it works:

1. The waiting thread records a reference to itself in `waiter`.
2. It checks `open`; if the gate is not open yet, it checks interruption and parks.
3. The opening thread writes `open = true`.
4. The opening thread reads `waiter` and calls `unpark`.
5. The waiting thread returns from `park` and rechecks `open`.
6. Once `open` is `true`, the loop terminates.

The two `volatile` fields provide visibility for the state and the waiter reference. If `open` happens before `waiter` is assigned, the waiting thread still reads `open = true` and skips parking. If `open` happens after checking `open` but before `park`, the permit is retained and the next `park` returns.

This is only an example for one waiter and one opening. A synchronizer supporting multiple waiters, multiple cycles, or multiple states must manage queues, fairness, cancellation, and race conditions far more carefully. In ordinary applications, prefer `CountDownLatch`, `Semaphore`, `Condition`, `BlockingQueue`, or proven concurrent structures.

### 5.1. Why Must a Loop Be Used?

A loop handles three cases:

- The thread wakes up while the condition is still false.
- The thread wakes up spuriously.
- Multiple threads wake up or compete for a resource, yet only one thread can consume the ready state.

If you use `if` instead of `while`, a thread can proceed when the condition is not true. This is a common bug when building custom synchronizers.

## 6. `park`/`unpark` Do Not Release Monitors or Locks

An important point: `LockSupport.park()` only parks the thread. It **does not automatically release** a monitor held from `synchronized`, nor does it automatically unlock a `ReentrantLock`.

Dangerous example:

~~~java
synchronized (lock) {
    LockSupport.park();
}
~~~

If another thread needs that same monitor lock to alter the condition and then call `unpark`, the parked thread continues holding the monitor. The signaling thread cannot enter the `synchronized` block to do the needed work; both sides can deadlock.

When you need to wait on a condition associated with a lock, use the API designed for that purpose:

~~~java
final java.util.concurrent.locks.ReentrantLock lock =
        new java.util.concurrent.locks.ReentrantLock();

final java.util.concurrent.locks.Condition condition =
        lock.newCondition();

boolean ready;

void awaitReady() throws InterruptedException {
    lock.lock();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}

void signalReady() {
    lock.lock();
    try {
        ready = true;
        condition.signalAll();
    } finally {
        lock.unlock();
    }
}
~~~

`Condition.await()` releases the associated lock while waiting and reacquires it before returning. `Object.wait()` similarly releases the object's monitor while waiting and reacquires it before continuing. `LockSupport.park()` does not do this.

### 6.1. Comparing `wait`/`notify`, `Condition`, and `park`/`unpark`

| Mechanism | How it waits | Relation to locks | How it wakes up |
|---|---|---|---|
| `Object.wait/notify` | Thread calls `wait` on an object | Must own monitor; `wait` temporarily releases monitor then reacquires | `notify`/`notifyAll` on the same monitor |
| `Condition.await/signal` | Waits on a condition bound to a `Lock` | `await` releases associated lock then reacquires | `signal`/`signalAll` while holding the lock |
| `LockSupport.park/unpark` | Parks thread directly | Does not automatically release monitors or locks | `unpark` a specific thread; permit max is one |

Use `park`/`unpark` when building low-level synchronization primitives or when a framework already manages the protocol. For business logic, higher-level abstractions are generally easier to verify and less error-prone.

## 7. What Is Interrupt?

Interrupt is a signal attached to a thread. When another thread calls:

~~~java
worker.interrupt();
~~~

the JVM sets the worker's interrupt status. Subsequent behavior depends on what the worker is doing and which API it uses:

- If the thread is parked with `LockSupport`, `park` can return immediately; the interrupt status remains set.
- If the thread is in `sleep`, `wait`, or `join`, the API can throw `InterruptedException` and clear the interrupt status before throwing.
- Many blocking APIs such as `BlockingQueue.take()` or `Future.get()` also respond with `InterruptedException`.
- Some I/O APIs have their own interruption mechanisms.
- If the thread is running CPU-bound code, interruption does not automatically stop the loop; the code must check the flag.

Interrupt is not a kill command. It is a request for the thread to cooperate.

### 7.1. `isInterrupted` and `Thread.interrupted` Differ

Two common ways to check behave differently:

~~~java
Thread.currentThread().isInterrupted();
Thread.interrupted();
~~~

| API | Which thread does it check? | Clears interrupt status? |
|---|---|---|
| `thread.isInterrupted()` | The thread on which the method is called | No |
| `Thread.currentThread().isInterrupted()` | The current thread | No |
| `Thread.interrupted()` | The current thread | Yes; reads and clears status |

`Thread.interrupted()` is a static method with the side effect of clearing the flag. Use it when you want to consume the signal and convert it into control flow such as throwing `InterruptedException`. Use `isInterrupted()` when you only want to observe while preserving the signal.

### 7.2. `InterruptedException` Usually Clears the Interrupt Status

Example:

~~~java
try {
    Thread.sleep(10_000);
} catch (InterruptedException e) {
    System.out.println(Thread.currentThread().isInterrupted()); // usually false
}
~~~

When `sleep`, `wait`, or `join` throws `InterruptedException`, the thread's interrupt status is cleared per the API contract. If you catch it without handling or restoring the signal, callers above may never know the thread was asked to stop.

If the method cannot propagate `InterruptedException` upward, you usually need to restore the status:

~~~java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If the method can declare `throws InterruptedException`, propagate the exception to the caller and let the layer owning the task decide the stopping policy.

## 8. Different Blocking APIs Respond Differently to Interruption

Not all waiting thread states respond identically to interruption.

| Activity | Common behavior on interrupt |
|---|---|
| `Thread.sleep` | Throws `InterruptedException` and clears status |
| `Object.wait` | Throws `InterruptedException`, reacquires monitor before throwing, and clears status |
| `Thread.join` | Throws `InterruptedException` and clears status |
| `BlockingQueue.take/put` | Throws `InterruptedException` |
| `LockSupport.park` | Returns; does not throw `InterruptedException` and does not clear status |
| `ReentrantLock.lockInterruptibly` | Can throw `InterruptedException` when interrupted while waiting for lock |
| `ReentrantLock.lock` | Does not have a contract to cancel waiting via `InterruptedException` like `lockInterruptibly` |
| `InterruptibleChannel` during blocking I/O | Can close channel and throw `ClosedByInterruptException`; status is set |
| `Selector.select` | Interrupt can wake the selector and set interrupt status |

Exact behavior should be checked against the API in use. A thread in `BLOCKED` waiting to enter a `synchronized` monitor is not released merely by calling `interrupt`; it still must wait until the monitor becomes available. The interrupt status is preserved for code to inspect afterward.

With native calls, drivers, or libraries that do not support interruption, an interrupt request may not terminate the operation immediately. In those cases, you need timeouts, closing the resource from a management layer, or library-specific cancellation mechanisms.

## 9. Cancelling CPU-Bound Loops with Interrupt

A non-blocking loop must check the signal itself:

~~~java
static long calculate(long limit) throws InterruptedException {
    long result = 0;

    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Calculation cancelled");
        }

        result += expensiveStep(i);
    }

    return result;
}
~~~

If checking on every iteration is too expensive compared to the work, check in batches:

~~~java
for (long i = 0; i < limit; i++) {
    if ((i & 0x3ff) == 0 && Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Calculation cancelled");
    }

    result += expensiveStep(i);
}
~~~

Batch checking reduces flag reads while increasing maximum latency before the task responds to cancellation. Choose the check interval according to latency requirements and work per iteration.

A CPU-bound loop that does not check for interruption can continue indefinitely even though the caller called `interrupt()`. This is why task cancellation must be designed into the algorithm itself, rather than merely adding an external `interrupt` call.

## 10. Cancelling a Task Waiting with `park`

If code directly manages a parked thread, combine interruption with the condition-checking loop:

~~~java
static void waitForSignal() throws InterruptedException {
    while (!signalAvailable()) {
        if (Thread.interrupted()) {
            throw new InterruptedException("Wait cancelled");
        }

        LockSupport.park("waiting-for-signal");
    }
}
~~~

When another thread wants to wake it:

~~~java
LockSupport.unpark(waiterThread);
~~~

If the parked thread is interrupted, `park` returns. On the next iteration, `Thread.interrupted()` consumes the flag and the method throws `InterruptedException`. Without checking interruption, the loop could keep parking and returning continuously because the flag remains set.

In real synchronizers, `signalAvailable` requires a visibility mechanism and a race-prevention protocol. Do not use a plain unsynchronized variable to pass signals between two threads.

## 11. Combining a Cancellation Flag with Interrupt

Interrupt works well for waking many blocking operations, while a cancellation flag can express business state more clearly. For example, a task may need to stop because a user cancelled a request, a deadline expired, or a service is shutting down.

You can combine `AtomicBoolean` and interrupt:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellableWorker implements Runnable {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private volatile Thread runner;

    void cancel() {
        cancelled.set(true);

        Thread thread = runner;
        if (thread != null) {
            thread.interrupt();
        }
    }

    @Override
    public void run() {
        runner = Thread.currentThread();

        try {
            while (!cancelled.get()) {
                if (Thread.currentThread().isInterrupted()) {
                    break;
                }

                doOneUnitOfWork();
            }
        } finally {
            try {
                closeResources();
            } finally {
                runner = null;
            }
        }
    }

    private void doOneUnitOfWork() {
        // One bounded unit of work.
    }

    private void closeResources() {
        // Close resources and finalize state.
    }
}
~~~

The `cancelled` state is written before sending `interrupt`. If `cancel` occurs before `runner` is assigned, the flag is still set and `run` will see it when starting. If `runner` was already assigned, `interrupt` helps wake supported blocking operations.

In real code, `closeResources()` must handle exceptions properly and must not mask the original error. If a task uses multiple resources, manage them with try-with-resources whenever possible.

### 11.1. Why Use Both a Flag and Interrupt?

- The cancellation flag expresses the stop request at the business level.
- Interrupt wakes a thread inside supported blocking operations.
- Checkpoints in loops stop CPU-bound work.
- `finally` ensures cleanup runs whether the task exits normally or via an exception.

Not every task needs both. For simple tasks, interrupt alone may suffice. For complex workflows, a dedicated cancellation token or state helps distinguish stop reasons and propagate the request across multiple components.

## 12. Handling `InterruptedException` Properly

A common mistake is catching `InterruptedException` and ignoring it:

~~~java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Do nothing
}
~~~

This code drops the cancellation signal because the API cleared the interrupt status before throwing the exception, and the `catch` block fails to propagate the signal upward.

There are three common ways to handle it.

### 12.1. Propagate the Exception to the Caller

If the method can declare the checked exception:

~~~java
Job nextJob() throws InterruptedException {
    return queue.take();
}
~~~

The caller owning the task lifecycle decides whether to stop, retry, or transition state.

### 12.2. Restore Interrupt Status and Exit

If the method is inside a callback that cannot declare checked exceptions:

~~~java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Restore the status so calling layers or executors can observe the signal. Then exit the task or processing loop according to policy.

### 12.3. Convert to an Intentional Cancellation State

An API layer can convert `InterruptedException` into a cancellation exception or business result, while preserving the cause and not swallowing the signal if callers need to know:

~~~java
try {
    performBlockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new java.util.concurrent.CancellationException(
        "Operation cancelled by interruption"
    );
}
~~~

This is an API design decision. If you use this approach, document clearly in the method's contract that interruption is converted into cancellation and that the interrupt status is restored.

## 13. `Future.cancel` and `ExecutorService`

For tasks managed by an `ExecutorService`, you usually do not need to keep a `Thread` reference and call `interrupt` directly. You can use `Future`:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<?> future = executor.submit(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } finally {
        releaseTaskResources();
    }
});

// When requesting cancellation:
boolean accepted = future.cancel(true);
~~~

`cancel(true)` requests task cancellation and allows interrupting the thread executing the task if any. It does not guarantee the task has already stopped when the method returns. The task must respond to interruption to finish.

With a `FutureTask`, the `Future` state can transition to cancelled before the task code actually exits `run()` and finishes `finally`. Therefore, `isDone()` or `isCancelled()` confirms the `Future`'s state, not proof that the worker thread has finished cleanup. If you need to confirm an executor has stopped, wait for `awaitTermination()` or use a separate task completion signal.

`Future` states:

- `isCancelled()` indicates whether the task is considered cancelled under the `Future` contract.
- `isDone()` indicates whether the task completed, failed, or was cancelled.
- `get()` can throw `CancellationException` if the task was cancelled.
- `get()` can throw `InterruptedException` if the thread calling `get` was interrupted.
- `get()` can throw `ExecutionException` if the task ended due to an exception.

`cancel(false)` requests cancellation without interrupting a running task. If the task has already started, it can continue until it finishes on its own; cancellation is not a forcible mechanism.

### 13.1. `CompletableFuture` Has Different Semantics

Do not assume `CompletableFuture.cancel(true)` always interrupts the thread executing the computation. `CompletableFuture`'s cancellation behavior primarily completes the future in a cancelled state; it does not manage the executing thread in the same way a `FutureTask` in an `ExecutorService` can interrupt its runner.

If you need control over stopping background work, keep a handle to the task/executor or use an explicit cancellation token rather than relying solely on `CompletableFuture.cancel`.

## 14. Two-Phase Executor Shutdown

`ExecutorService.shutdown()` stops accepting new tasks and lets already submitted tasks finish. It does not automatically interrupt running tasks.

`shutdownNow()` attempts to stop running tasks by interrupting worker threads and returns the list of queued tasks that never started. It still does not forcibly terminate code that ignores interruption.

Bounded shutdown pattern:

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.out.println("Tasks not started: " + neverStarted.size());

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate in time");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Procedure:

1. Call `shutdown` to give current tasks a chance to complete.
2. Wait for the configured time budget.
3. If expired, call `shutdownNow` to request interruption.
4. Wait an additional bounded period.
5. If still not terminated, log remaining live tasks/threads and proceed per operational policy.

Do not call `awaitTermination` indefinitely in shutdown hooks or request threads when the system needs a strict stop budget. Decide on drain time, interrupt time, and how to handle remaining hung resources.

## 15. Interruption in I/O and Non-Interruptible Operations

Interruption has different effects depending on the API. Some blocking operations are designed to respond; some native operations or external libraries cannot stop immediately.

For example, with NIO `InterruptibleChannel`, if a thread is interrupted while blocked on I/O, the channel can be closed and the operation throws `ClosedByInterruptException`. This can affect other threads sharing the same channel.

With `Selector.select()`, interruption can wake up the selector and set the interrupt status. For specific sockets or native libraries, read the API contract to know cancellation behavior.

If an operation does not support interruption:

- Use the API's own timeout if available.
- Close the resource from a management thread if the API specifies that closing wakes the operation.
- Use a cancellation token to prevent starting the next step.
- Break long work into steps with checkpoints.
- Avoid holding locks while waiting on untimed I/O or native calls.

Immediate cancellation of a task stuck in a native call without a cancellation mechanism cannot be guaranteed. Factor this limitation into shutdown budgets.

## 16. `LockSupport`, AQS, and Higher-Level Synchronizers

`LockSupport` is the low-level foundation used in many JDK synchronization constructs. `AbstractQueuedSynchronizer` (AQS) uses queues and park/unpark to manage waiting threads in synchronizers such as `ReentrantLock`, `Semaphore`, and `CountDownLatch`.

Applications should normally use these abstractions:

| Need | Suitable API |
|---|---|
| Wait for a one-time event | `CountDownLatch` |
| Limit concurrent access count | `Semaphore` |
| Exclusive lock with interruptible acquire | `ReentrantLock.lockInterruptibly` |
| Wait on a condition bound to a lock | `Condition` |
| Producer/consumer data exchange | `BlockingQueue` |
| Cancel a submitted background task | `Future.cancel(true)` and cooperative task |
| Stop an executor | `shutdown`, `shutdownNow`, `awaitTermination` |

These classes already handle many race conditions and complex protocols. Only build synchronizers directly with `park`/`unpark` when there is a specialized requirement and you thoroughly understand memory visibility, fairness, cancellation, timeouts, and stress testing.

## 17. Reading Thread Dumps to Tell Whether a Thread Is Parked or Blocked

Thread dumps help distinguish whether a thread is running, waiting on a monitor, or parked on `LockSupport`.

Illustrative dump excerpt:

~~~text
"worker-7" #31 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
        at java.util.concurrent.locks.ReentrantLock.lock(...)
        at com.example.Worker.run(Worker.java:42)
~~~

We can read:

- `WAITING (parking)` indicates the thread is waiting through the park mechanism.
- The stack containing `LockSupport.park` shows the thread is inside the parking primitive.
- Frames below indicate which synchronizer or application code requested the wait.
- If a blocker object is present, tools can provide extra context on the purpose of parking.

Capture a dump on HotSpot:

~~~shell
jcmd <pid> Thread.print -l
~~~

If a thread stays in `WAITING (parking)`, that is not automatically a bug. Idle worker pools commonly park while waiting for work. Correlate pending task counts, queue depth, cancellation state, and processing progress.

### 17.1. Distinguishing `WAITING`, `BLOCKED`, and `TIMED_WAITING`

| State | Meaning |
|---|---|
| `WAITING (parking)` | Typically waiting in `LockSupport.park` or a synchronizer |
| `TIMED_WAITING (parking)` | Typically waiting in timed `park` |
| `WAITING (on object monitor)` | Waiting in `Object.wait` |
| `BLOCKED` | Waiting to acquire a monitor to enter a `synchronized` block/method |
| `RUNNABLE` | May be running or ready to run; inspect stack and CPU to conclude |

A thread dump is a snapshot. If you need to tell whether a thread is stuck or simply waiting normally, take multiple snapshots spaced apart briefly and check task progress.

## 18. Safe Cancellation Design Workflow

When building a long-running task, clearly define:

1. **Who owns the task?** Caller, executor, service lifecycle, or a coordinator?
2. **Which signals are used?** Interrupt, cancellation token, deadline, or a combination?
3. **Where does the task check?** Before taking new work, between batches, after I/O, and before critical side effects.
4. **What wakes the task?** Interruptible APIs, `unpark`, closing resources, or timeouts.
5. **What is the completion condition?** Stop immediately, finish the current unit, or drain the queue?
6. **How are resources released?** `finally`, try-with-resources, idempotent `close`, and bounded cleanup.
7. **How long does the caller wait?** Are there deadlines for cancellation and shutdown?
8. **How is it observed?** Log cancellation reasons, response times, live tasks, and thread dumps on timeout.

A task may need to complete a transaction or write a checkpoint before stopping. Therefore, the cancellation policy should define safe boundaries instead of checking interrupts at arbitrary points in the middle of an irreversible sequence of updates.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Catching `InterruptedException` and ignoring it | Cancellation signal lost | Propagate or restore interrupt status |
| Calling `park` in a loop without checking interrupt | Can spin in a busy loop after being interrupted | Check flag and exit/transition state |
| Treating `park` return as meaning data is available | Processing when condition is false | Always check predicate in `while` |
| Treating `unpark` as a counting semaphore | Expecting multiple accumulated permits | Remember max one permit per thread |
| Calling `park` while holding a lock needed by the signaling thread | Potential deadlock | Use `Condition` or release lock before parking |
| Treating `interrupt` as a kill command | Task fails to stop or stops at unsafe time | Design checkpoints and cleanup |
| Calling `cancel(true)` and assuming task has ended | Resources may still be held | Wait for completion with deadline and observe state |
| Calling `shutdownNow` while tasks ignore interrupt | Executor fails to terminate | Fix tasks, add timeouts and resource-closing mechanisms |
| Calling `Thread.interrupted()` just to inspect | Accidentally clears the signal | Use `isInterrupted` when only observing |
| Re-parking for full duration after every wakeup | Total wait exceeds deadline | Compute deadline with `nanoTime` and use remaining time |
| Building a custom synchronizer with `park`/`unpark` without volatile/atomic state | Races and visibility bugs | Use synchronized predicates and prefer JDK abstractions |

## 20. Takeaways

- `park`/`unpark` are low-level primitives of `LockSupport`; each thread has at most one permit, not a counting semaphore.
- `unpark` before `park` still leaves a permit for the next `park`.
- `park` can return due to a permit, interruption, or spurious return; always check the condition in a loop.
- `park` does not throw `InterruptedException` and does not automatically clear interrupt status.
- `park` does not automatically release held monitors or locks.
- Interrupt is a cooperative signal, not a forcible stop command.
- `isInterrupted()` does not clear the flag; `Thread.interrupted()` reads and clears the current flag.
- Many blocking APIs throw `InterruptedException` and clear status; if not propagating the exception, restore the status when appropriate.
- CPU-bound tasks must explicitly check interrupt or a cancellation token at safe points.
- `Future.cancel(true)` and `shutdownNow()` only request cancellation/interruption; tasks must cooperate to finish.
- Use timeouts, cleanup in `finally`, and thread dumps/JFR to confirm tasks actually stop.
- Prefer `Lock`, `Condition`, `BlockingQueue`, `Semaphore`, `CountDownLatch`, and `ExecutorService` before building custom synchronizers with `LockSupport`.

When you need to cancel a Java task, define the business state required to stop, how to wake waiting threads, and safe points to terminate. Combining interrupts with state checks, proper `park`/`unpark` protocols, and time-bounded cleanup yields a cancellation workflow that is predictable and easy to diagnose.
