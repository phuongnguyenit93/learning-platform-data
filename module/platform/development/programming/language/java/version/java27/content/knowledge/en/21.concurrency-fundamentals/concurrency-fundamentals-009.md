# Interruption, Task Cancellation, Deadlock, Livelock, and Starvation

In Java 27, a concurrent application must not only **run multiple tasks at once**, but also **stop them cleanly** and avoid situations where tasks stop making progress. For example, a user cancels a report export, an HTTP request times out, a worker waits on an empty queue, or two tasks contend for multiple locks.

This lesson belongs to the **Concurrency Fundamentals** chapter and focuses on five concepts:

- **Interruption:** signaling that a thread should stop or adjust its current activity.
- **Task cancellation:** requesting termination of work, typically via `Future` and cooperative mechanisms.
- **Deadlock:** multiple parties waiting on resources held by one another so none can proceed.
- **Livelock:** parties remain active and react to one another, yet make no useful progress.
- **Starvation:** a task is delayed or makes no progress because it is repeatedly denied CPU, locks, or required resources.

The central theme: **cancellation is a cooperative protocol, not a command to safely terminate any thread arbitrarily**. Code must actively handle the signal, release resources, and preserve invariants. Examples use stable Java SE 27 APIs, including virtual threads from Java 21; they do not rely on unsafe forced thread-stopping methods or preview features.

## 1. Two problem groups: intentional stopping and loss of progress

| Scenario | Observable Symptom | Primary Handling |
|---|---|---|
| User clicks "Cancel" | Running work must terminate | `interrupt`/`Future.cancel`, flag checks, and cleanup |
| Request exceeds deadline | Caller cannot wait forever | Deadlines, timeouts, contract-based work cancellation |
| Two threads acquire two locks in opposite order | Both wait indefinitely | Establish fixed lock ordering; avoid wait cycles |
| Two workers continuously "yield to each other" | Activity occurs with no outcome | Randomized backoff, bounded retries, tie-breaking priority |
| One task is continually bypassed | Prolonged waiting while system runs | Reduce contention, fairness policies, and monitoring |
| Single-worker pool awaits another task in the same pool | Subtask has no worker to execute | Avoid blocking on work needing the same occupied resource |

A system with **live threads** is not guaranteed to be **making progress**. `Thread.State.WAITING`, `TIMED_WAITING`, or high CPU usage are only initial diagnostic signals; combine stack traces, lock ownership, wait durations, and business flow to identify root causes.

## 2. `Thread.interrupt()` is a signal, not a forced stop

Every thread has an **interrupted status** — semantically a flag requesting to stop or cancel the current activity. Calling:

```java
workerThread.interrupt();
```

does not guarantee the thread terminates immediately. Depending on what the thread is doing:

1. If running CPU-bound code without checking the flag, it may keep running.
2. If waiting at an **interrupt-responsive blocking point** such as `Thread.sleep`, `BlockingQueue.take`, or `ReentrantLock.lockInterruptibly`, the operation usually aborts early with `InterruptedException`.
3. If waiting to acquire an **intrinsic monitor** with `synchronized`, calling `interrupt()` alone **does not make monitor waiting interruptible**.
4. Certain I/O APIs have specific interrupt behaviors (e.g., closing an `InterruptibleChannel` or waking a `Selector`); do not assume every I/O call reacts like `sleep`.

```mermaid
flowchart TD
    R["Task cancellation requested"] --> I["Thread.interrupt()"]
    I --> B{"What is the task doing?"}
    B -- "sleep / take / lockInterruptibly" --> E["InterruptedException or matching wakeup"]
    B -- "CPU loop" --> C["Must explicitly check interrupt flag"]
    B -- "waiting on synchronized monitor" --> M["Does not stop automatically on interrupt"]
    E --> F["Cleanup, exit, or propagate signal"]
    C --> F
    M --> G["Redesign wait point if responsive cancellation needed"]
```

### Two ways of checking the flag are not identical

```java
boolean stillInterrupted =
        Thread.currentThread().isInterrupted();
```

`isInterrupted()` **reads the flag without clearing it**. This is usually the right choice in loops checking for cancellation.

By contrast:

```java
boolean wasInterrupted = Thread.interrupted();
```

`Thread.interrupted()` is a **static** method that reads **the current thread** and **clears the interrupted status**. Calling it in the wrong place can "swallow" the cancellation signal, leaving outer code unaware of the interrupt request.

Example:

```java
while (!Thread.currentThread().isInterrupted()) {
    processNextChunk();
}
```

In this example, `processNextChunk()` is short, bounded, and non-blocking. If it can block or hang indefinitely, checking the flag at the top of each iteration still does not guarantee prompt cancellation.

## 3. Handling `InterruptedException` per contract

Many interrupt-responsive blocking operations throw `InterruptedException` when signaled. **Typically, throwing this exception clears the thread's interrupted status.** How to handle it therefore depends on whether the current method can propagate interruption upward.

### Approach A — Propagate when the method declares `throws InterruptedException`

```java
static String receive(
        java.util.concurrent.BlockingQueue<String> queue)
        throws InterruptedException {
    return queue.take(); // lets caller handle cancellation
}
```

This is the cleanest choice if your API lets callers decide upon interruption. Never catch `InterruptedException` just to log and continue waiting forever.

### Approach B — When unable to propagate, restore the flag before exiting

```java
static void runWorker() {
    try {
        Thread.sleep(1_000);
        doWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt(); // restore signal
        return;                              // stop work
    }
}
```

`doWork()` represents an ordinary business operation. The key rule is **restore the interrupt flag and exit**, not calling `Thread.currentThread().interrupt()` and then continuing work as if nothing happened.

If you must wrap `InterruptedException` into another exception to satisfy an API signature, preserve the cause and restore the interrupted status before throwing the new exception when `InterruptedException` cannot be propagated directly.

### Approach C — Clean up in `finally`

```java
Lock lock = new ReentrantLock();
lock.lock();
try {
    updateProtectedState();
} finally {
    lock.unlock();
}
```

This illustrates the rule of always releasing locks on normal or exception exit paths. In real code, `lock.lock()` is **uninterruptible while waiting**; when cancellation during lock waiting is required, use `lockInterruptibly()` as shown later.

**Never use unsafe forced thread-stopping operations** in place of cleanup, as they can terminate a thread while it holds locks or leaves data partially modified.

## 4. Runnable program: canceling a task with `Future.cancel(true)`

This example uses **virtual threads** — stable since Java 21 — via `Executors.newVirtualThreadPerTaskExecutor()`. It demonstrates a sleeping worker, requesting cancellation, handling `InterruptedException`, and releasing resources.

Save as `CooperativeCancellationDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CooperativeCancellationDemo {
    public static void main(String[] args)
            throws InterruptedException {

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            CountDownLatch started = new CountDownLatch(1);

            Future<?> task = executor.submit(() -> {
                started.countDown();

                try {
                    int completed = 0;
                    while (!Thread.currentThread().isInterrupted()) {
                        // Simulate waiting on an interruptible operation.
                        Thread.sleep(200);
                        System.out.println("Processed step " + ++completed);
                    }
                } catch (InterruptedException interrupted) {
                    // sleep cleared the flag: restore so caller/cleanup can observe it.
                    Thread.currentThread().interrupt();
                    System.out.println("Cancellation request received");
                } finally {
                    // Example place to release resources, write audit, or roll back.
                    System.out.println("Worker cleanup");
                }
            });

            // Wait for worker to start, avoiding scheduler order dependency.
            started.await();
            Thread.sleep(350);

            boolean requested = task.cancel(true);
            System.out.println("Cancellation accepted: " + requested);
            System.out.println("Future cancelled: " + task.isCancelled());
        } // ExecutorService.close() waits for tasks to finish.
    }
}
```

Compile and run with JDK 27:

```bash
javac --release 27 CooperativeCancellationDemo.java
java CooperativeCancellationDemo
```

Sample output may look like:

```text
Processed step 1
Cancellation accepted: true
Future cancelled: true
Cancellation request received
Worker cleanup
```

**Log order between the main thread and worker can vary.** Do not rely on a specific log sequence as a cancellation contract; the scheduler may interleave the two threads differently.

Explanation:

- `submit` returns a `Future<?>` representing the task.
- `started.await()` only guarantees the worker passed `countDown()`, making no promise about processing completion timing.
- `task.cancel(true)` requests cancellation and, for this executor implementation, attempts to interrupt the thread executing the task.
- The worker receives the interrupt at `Thread.sleep(200)`, restores the interrupted status, and runs `finally`.
- `task.isCancelled()` reports **the Future's status**, not proof that all side effects of the worker stopped at the exact instant read.
- `ExecutorService.close()` inside try-with-resources awaits task completion on block exit; the example bounds work and honors interruption so it does not wait forever when the worker follows the contract.

**Cancellation before starting** can prevent the worker body from running at all, so code must not assume the task's `finally` block necessarily ran after a `cancel` call. Resource allocation inside workers must follow lifecycle-aware cleanup policies.

## 5. `Future.cancel`, timeouts, and ExecutorService lifecycle

Canceling a `Future` and actually stopping the underlying task are **related, yet distinct**.

| API | Meaning | Limitation |
|---|---|---|
| `future.cancel(false)` | Attempts to cancel task; does not request interrupting a running thread | An already running task can continue executing |
| `future.cancel(true)` | Attempts to cancel and requests interrupting the executing thread if known | Does not forcibly stop uncooperative code |
| `future.isCancelled()` | Checks the Future's cancellation state | Does not prove all side effects have stopped |
| `future.isDone()` | Task/future entered a terminal state | Includes normal completion, error, or cancellation |
| `future.get()` | Waits and retrieves result | Can block; can throw InterruptedException, ExecutionException, or CancellationException |
| `future.get(timeout, unit)` | Waits for result up to a duration | `TimeoutException` **does not auto-cancel** the task |

In Java SE 27, `Future.cancel` returns whether the **cancellation request** succeeded per the implementation contract; the `Future` documentation also notes **not to rely solely on the returned boolean to infer state**, using `isCancelled()` instead. Even when Future-level cancellation succeeds, the computation may still be finishing or cleaning up in the background.

### Timeout does not automatically stop work

Example helper with a deadline to wait for a result:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static String getWithTimeout(ExecutorService executor)
        throws InterruptedException, ExecutionException, TimeoutException {

    Future<String> future = executor.submit(() -> {
        // Simulate an interruptible blocking operation.
        Thread.sleep(5_000);
        return "Done";
    });

    try {
        return future.get(200, TimeUnit.MILLISECONDS);
    } catch (TimeoutException | InterruptedException failure) {
        future.cancel(true); // actively request background cancellation
        throw failure;
    }
}
```

Place this helper inside an appropriate class and pass an active executor. `get(200, ...)` only bounds **the caller's wait time**. If you want to cancel the task on timeout or when the caller thread is interrupted, code must call `cancel(true)` as shown. Even then, do not expect every I/O or native operation to abort instantaneously upon interruption.

### Differences between `shutdown()`, `shutdownNow()`, and `close()`

- `executor.shutdown()`: **rejects new tasks**, allowing already submitted tasks to run per executor policy; does not actively interrupt running tasks.
- `executor.shutdownNow()`: **attempts** to stop active tasks, typically via interrupts, and returns the list of queued tasks that never started; does not guarantee all running tasks have terminated.
- `executor.awaitTermination(timeout, unit)`: waits for the executor to terminate after shutdown has been requested; boolean indicates whether termination completed within the timeout.
- `executor.close()`: modern resource-management form of `ExecutorService`; initiates shutdown and awaits task completion per `AutoCloseable`. **Do not treat `close()` as a timeout.** If tasks ignore interruption or never end, waiting can take arbitrarily long.

Choosing among shutdown methods should follow application policy: **stop accepting new work**, **let accepted work finish**, or **prioritize canceling as soon as possible**. This is a lifecycle decision, not three interchangeable names.

## 6. `CompletableFuture.cancel(true)` does not interrupt workers the same way

`CompletableFuture` also implements `Future`, yet its cancellation mechanism **differs** from a task managed by `FutureTask` in an executor.

Per the Java SE 27 specification:

```java
CompletableFuture<String> response = new CompletableFuture<>();

response.cancel(true);

System.out.println(response.isCancelled()); // true
```

For `CompletableFuture`, cancellation **completes the future exceptionally with `CancellationException`**. The `mayInterruptIfRunning` parameter in `cancel(boolean)` **has no effect** because this class does not use interruption to control the computation producing the result.

Consequences:

- `CompletableFuture.cancel(true)` **does not guarantee interrupting** a thread running `supplyAsync` or other logic.
- Uncompleted dependent stages typically transition along the exceptional completion branch (`CompletionException` caused by `CancellationException`).
- A background computation may keep running and causing side effects even though the caller's future reports canceled.
- Timeout APIs such as `orTimeout` and `completeOnTimeout` affect **the future's result**, without automatically turning an uncooperative task into an interrupted one.

If you must **stop a background task**, build an explicit cancellation mechanism from the start: an interrupt-capable executor `Future`, a cancellation flag polled by the task, or the cancellation protocol of the I/O library in use. Never treat `CompletableFuture`'s completion status as proof that resources were released.

## 7. CPU loops and self-managed cancellation flags

`InterruptedException` mainly surfaces at interruptible operations. A CPU-bound loop that never calls blocking APIs may never raise `InterruptedException` on its own; it must **check the flag** periodically.

```java
static long computeUntilInterrupted() {
    long sum = 0;

    while (!Thread.currentThread().isInterrupted()) {
        // Very short iteration; for large work, check per chunk.
        sum += 1;
    }

    return sum; // illustrative only; long may overflow
}
```

If a task calls fast-returning APIs that can block briefly in segments, place cancellation checkpoints at meaningful boundaries. You do not need to check interrupted status after **every single addition** in high-performance code; aim for cancellation responsiveness matching requirements.

Some application APIs need **a cancellation signal independent of interruption**, such as tasks controlled through a shared object:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public void cancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }
}
```

`AtomicBoolean` provides cross-thread visibility. It **does not automatically wake up** a thread blocked on `BlockingQueue.take()` or `Thread.sleep()`. If prompt cancellation is required even while blocking, combine the token with interruption, timed waits, or an explicit wakeup mechanism.

**Never replace `AtomicBoolean` with an ordinary `boolean` field read and written by multiple threads without synchronization.** That creates a data race and lacks visibility guarantees under the Java Memory Model.

## 8. Blocking operations react differently to interruption

Not every wait operation shares the same contract:

| Waiting Operation | When Thread Is Interrupted | Required Handling |
|---|---|---|
| `Thread.sleep(...)` | Normally throws `InterruptedException` and clears flag | Propagate or restore and exit |
| `Object.wait(...)` | Throws `InterruptedException` after re-acquiring monitor; flag cleared | Check condition loop and clean up |
| `BlockingQueue.take()/put()` | May throw `InterruptedException` | Propagate/restore; never swallow |
| `CountDownLatch.await()` | Throws `InterruptedException` | Never assume countdown reached 0 |
| `Future.get()` | May throw `InterruptedException` | Decide whether to cancel the underlying task |
| `ReentrantLock.lockInterruptibly()` | May throw `InterruptedException` while waiting for lock | Do not `unlock` if unacquired |
| `ReentrantLock.lock()` | Does not return merely because thread was interrupted | Use `lockInterruptibly` if cancellation during wait is needed |
| Waiting on `synchronized` monitor | Interruption does not abort monitor wait | Avoid holding locks long; switch abstractions if needed |
| Pure CPU loop | Flag is set; no automatic exception | Periodically check `isInterrupted()` or token |

Do not confuse `Thread.sleep` with releasing a monitor: **sleep does not release intrinsic locks** held by the thread. `Object.wait` is a different waiting contract that releases the corresponding object's monitor while waiting and re-acquires it before continuing.

Example of interruptible lock waiting:

```java
import java.util.concurrent.locks.ReentrantLock;

static void update(ReentrantLock lock) throws InterruptedException {
    lock.lockInterruptibly(); // can exit if interrupted
    try {
        // Update state under lock.
    } finally {
        lock.unlock();        // runs only once lock is acquired
    }
}
```

Here `lockInterruptibly()` sits **before** `try`, so if it throws `InterruptedException` without acquiring the lock, `finally` will not call `unlock` erroneously. Once the lock is acquired, every exit path from the critical section must release it.

## 9. Deadlock: two or more tasks waiting on each other forever

**Deadlock** occurs when a set of tasks wait for resources or conditions that only other tasks in that same set can release, so none can proceed.

Example with two locks `L1` and `L2`:

- Thread A acquires `L1` first, then waits for `L2`.
- Thread B acquires `L2` first, then waits for `L1`.
- Neither releases its held lock while still waiting for the other.

```mermaid
flowchart LR
    A["Thread A"] -->|"holds"| L1["Lock L1"]
    A -. "waits for" .-> L2["Lock L2"]
    B["Thread B"] -->|"holds"| L2
    B -. "waits for" .-> L1
```

Dangerous illustrative snippet (**do not run as an unprotected test**, as it can hang the program):

```java
private static final Object L1 = new Object();
private static final Object L2 = new Object();

// Thread A might call:
static void operationA() {
    synchronized (L1) {
        synchronized (L2) {
            performA();
        }
    }
}

// Thread B might call:
static void operationB() {
    synchronized (L2) {
        synchronized (L1) {
            performB();
        }
    }
}
```

Here `performA()`/`performB()` represent business actions, not fully defined methods. Two threads are not guaranteed to deadlock on every run; deadlock happens if the scheduler produces the conflicting interleaving above.

Four conditions are commonly used to analyze deadlock:

1. **Mutual exclusion:** at least one resource cannot be shared simultaneously by multiple tasks.
2. **Hold and wait:** a task holds one resource while waiting for another.
3. **No preemption:** resources cannot be forcibly reclaimed while held.
4. **Circular wait:** a cycle of tasks waiting on one another exists.

Breaking **one** of these four conditions in design prevents deadlock. In multi-lock code, the most common approach is **consistent lock ordering**, eliminating circular waits.

### Why doesn't `interrupt()` fix deadlock on its own?

If two tasks are waiting on `synchronized` monitors, interruption **does not** make them abandon the awaited monitor or release held monitors. With `ReentrantLock.lock()` (non-interruptible), an interrupt signal does not free the lock either. Therefore, deadlocks must be prevented by design rather than hoping an external thread calling `interrupt()` will rescue every situation.

## 10. Preventing deadlock with a fixed lock order

If every operation needing multiple locks acquires them in **the same global order** (e.g., by unique immutable ID), no reversed lock-acquisition cycle can form in that code.

Example transferring balances between two accounts. Each account has a `ReentrantLock`; tasks can transfer from A to B or B to A, yet **lock ordering depends strictly on ID**, never transfer direction.

Save as `OrderedLockTransferDemo.java`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.locks.ReentrantLock;

public class OrderedLockTransferDemo {
    static final class Account {
        final long id;
        final ReentrantLock lock = new ReentrantLock();
        long balance;

        Account(long id, long balance) {
            if (balance < 0) {
                throw new IllegalArgumentException("Negative initial balance");
            }
            this.id = id;
            this.balance = balance;
        }
    }

    static void transfer(Account from, Account to, long amount)
            throws InterruptedException {
        if (from == to) {
            return;
        }
        if (from.id == to.id) {
            throw new IllegalArgumentException(
                    "Account IDs must be unique");
        }
        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        first.lock.lockInterruptibly();
        try {
            second.lock.lockInterruptibly();
            try {
                if (from.balance < amount) {
                    throw new IllegalStateException("Insufficient balance");
                }

                // Compute new value before mutating both accounts.
                long newTargetBalance = Math.addExact(to.balance, amount);
                from.balance -= amount;
                to.balance = newTargetBalance;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }

    public static void main(String[] args) throws Exception {
        Account a = new Account(1, 1_000);
        Account b = new Account(2, 1_000);

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<Void> first = executor.submit(() -> {
                transfer(a, b, 100);
                return null;
            });

            Future<Void> second = executor.submit(() -> {
                transfer(b, a, 50);
                return null;
            });

            first.get();
            second.get();
        }

        System.out.println("A = " + a.balance); // 950
        System.out.println("B = " + b.balance); // 1050
    }
}
```

Run with JDK 27:

```bash
javac --release 27 OrderedLockTransferDemo.java
java OrderedLockTransferDemo
```

**Why does this avoid a wait cycle across the two account locks?**

- Whether transferring A to B or B to A, both attempt to lock the **smaller-ID account first, larger-ID second**.
- `lockInterruptibly()` allows tasks to **respond to interruption while waiting for a lock**, unlike waiting on a `synchronized` monitor.
- If interrupted while waiting for the second lock, the outer `finally` still releases the first lock. `unlock` is never called on the unacquired second lock.
- Both balance checks and updates lie inside the critical section. `Math.addExact` checks destination overflow before deducting/crediting.
- `Future.get()` after each task lets `main` await completion and observe any errors (via `ExecutionException`).

This is a **concurrency example**, not a production banking system: it lacks durable storage, auditing, multi-currency handling, and cross-service transactions. The design assumes immutable, unique account IDs, all contended balance accesses use the same locking scheme, and no other code introduces an opposing lock order.

### Keep critical sections small and release locks in `finally`

Avoid slow I/O or external service calls while holding multiple locks unless unavoidable. Long blocking operations lengthen contention, invite deadlocks, and slow down task cancellation.

Never write `lock.lock(); update(); lock.unlock();` without `try/finally`: an exception midway would leave the thread exiting the method while still holding the lock.

## 11. `tryLock` with timeout: avoiding infinite waits while handling failures

Instead of always waiting until a lock is acquired, `ReentrantLock` supports:

- `tryLock()`: tries immediately, returning `false` if unavailable.
- `tryLock(timeout, unit)`: waits up to a deadline, supporting interruption.
- `lockInterruptibly()`: interruptible wait, without imposing a deadline itself.

Two-lock example with fixed timeouts. This snippet only illustrates resource control, not a business transaction:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

static boolean withBothLocks(
        ReentrantLock first, ReentrantLock second)
        throws InterruptedException {

    if (first == second) {
        throw new IllegalArgumentException("Must be two distinct locks");
    }

    if (!first.tryLock(100, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        if (!second.tryLock(100, TimeUnit.MILLISECONDS)) {
            return false; // finally still releases first
        }
        try {
            // Perform update only while holding both locks.
            return true;
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
```

This code releases the first lock when unable to obtain the second, reducing permanent deadlock risk if other parties similarly back off. It **does not guarantee** either party completes (both could repeatedly return `false`) and **does not** replace lock-ordering rules when ordering can be enforced.

**Per-lock timeouts are not a single aggregate deadline.** Two 100 ms waits can total nearly 200 ms (excluding overhead). If business logic has an overall deadline, track **remaining time** using a monotonic clock (e.g., `System.nanoTime()`) and pass the remaining budget to each wait.

### When timeouts are not enough

An operation may time out on the caller while the background task keeps running; or a task may acquire a lock right before the deadline and then hang in unbounded I/O. Place timeouts at **every controllable blocking point**, enforce retry limits, and handle partial results per contract.

Never leave unbounded internal waits simply because the caller has `Future.get(timeout)`; that can leave workers, connections, or locks tied up long after the caller left.

## 12. Livelock: continuously reacting without progress

**Livelock** differs from deadlock in that threads **are not sitting idle waiting for resources**; they keep doing work—often "yielding to each other" or handling collisions—without completing useful work.

Conceptual example:

1. Workers A and B both need two resources.
2. Both detect the second resource is busy, so each releases the resource it acquired.
3. Both retry at **the exact same moment**.
4. This cycle repeats endlessly as each side keeps reacting to the other.

```mermaid
flowchart LR
    A["A tries to acquire two locks"] --> C["Both detect collision"]
    B["B tries to acquire two locks"] --> C
    C --> D["Both release locks and retry immediately"]
    D --> A
    D --> B
```

The telltale sign is **ongoing activity** (retries/logs/CPU or rising call counts) paired with **zero completion progress**.

### Reducing livelock with randomized backoff and retry limits

Example illustrating a retry policy (placed in a class with an application-implemented `tryPerformOperation()` method):

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static boolean retryWithBackoff() throws InterruptedException {
    final int maxAttempts = 8;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancellation requested");
        }

        if (tryPerformOperation()) {
            return true;
        }

        long delayMillis = ThreadLocalRandom.current()
                .nextLong(10, 60);
        TimeUnit.MILLISECONDS.sleep(delayMillis);
    }

    return false; // did not complete within bounded attempts
}
```

`tryPerformOperation()` is an attempt that **must not retain locks after returning `false`** and must have a clear contract. Randomized backoff helps workers avoid retrying in lockstep; bounded retries prevent infinite spinning. However, **randomized backoff does not mathematically guarantee livelock is impossible**. For strict guarantees, resolve contention at the root with priority/ticket rules, an arbiter, or fixed lock ordering.

Pair this with **an overall deadline, retry counts, and progress metrics** so "very busy" is never mistaken for "making progress."

## 13. Starvation: denied enough opportunities to make progress

**Starvation** happens when a task is continually delayed because it cannot obtain necessary resources, even though the system as a whole keeps making progress.

Examples:

- A thread repeatedly loses lock contention while other threads acquire and release rapidly.
- Low-priority tasks have almost all CPU or worker pool capacity consumed by high-priority tasks.
- A batch of large requests occupies all connections/workers, leaving small requests queued indefinitely.
- A small executor has tasks **blocking on subtasks queued into that very same executor**, leaving no free worker to run the awaited subtask (*thread-starvation deadlock*).

Visualizing the last case: a **single-worker** executor runs task A; A submits task B to the **same** executor and calls `futureB.get()`. B sits in the queue while the sole worker is held by A waiting for B. This design easily stalls, especially without timeouts or separate execution pools.

**Do not run this hanging pattern merely to observe it** without wait limits and teardown mechanisms. Fix the architecture by avoiding blocking waits on tasks in the same pool, separating resource pools appropriately, or structuring computation flows cleanly.

### `ReentrantLock(true)` and fairness policies

`ReentrantLock` has an optional constructor:

```java
ReentrantLock fairLock = new ReentrantLock(true);
```

Under a *fairness* policy, when contention occurs, the lock favors the longest-waiting thread; this can **reduce starvation at lock acquisition**, usually at the expense of throughput. Lock fairness is **not** absolute thread-scheduler fairness, so it does not guarantee every thread receives CPU or finishes within a fixed time.

Notably, untimed `tryLock()` **does not apply the fairness policy** the way `lock()` or timed `tryLock` does; it can barge and take a free lock even if other threads are waiting. Do not assume setting `fair=true` automatically makes `tryLock()` call sites fair.

Other strategies:

- Shorten critical sections and avoid blocking I/O while holding locks.
- Bound concurrent requests per resource (bounded concurrency).
- Isolate workloads with different blocking profiles into separate pools.
- Use queues, deadlines, bounded retries, and measure **percentile wait times**, not just aggregate throughput.
- Never rely on `Thread.setPriority` or `Thread.yield` for fairness: they offer no portable scheduling promises.

## 14. Distinguishing deadlock, livelock, starvation, and valid waiting

All three progress failures can make a program feel "stuck," yet their remedies differ:

| Criterion | Deadlock | Livelock | Starvation | Valid Waiting |
|---|---|---|---|---|
| What are threads doing? | Waiting on each other in a cycle or unresolvable dependency | Repeatedly reacting/retrying | Certain tasks lack turns or resources | Waiting for an event or data another party can supply |
| Any CPU/log activity? | Often low; parties sit blocked | Usually significant activity | Overall system may still be very busy | Depends on workload |
| Do other tasks progress? | Tasks outside the deadlock group may progress | Unrelated tasks may progress | Yes; this is a key signature | Possibly yes |
| Primary remedy | Break wait cycles, lock ordering, avoid holding locks while waiting | Staggered backoff, arbiter, bounded retries | Fairness, lower contention, resource partitioning | Ensure wakeup signals, reasonable deadlines |
| Does interrupt resolve it immediately? | No if waiting on `synchronized`/`lock()`; depends on wait type | Only if retry logic checks interrupts | Can terminate a specific task; does not fix allocation policy | Depends on wait contract |

For instance, **a thread waiting on `BlockingQueue.take()` while the queue is empty** is not automatically deadlocked: it may be validly waiting for a producer to supply data. Investigate progress failures only when nothing can satisfy the wait condition or termination contracts are violated.

Similarly, a high-throughput system may still be **starving** a small request class. Looking only at average throughput while ignoring tail wait times or starved tasks will miss the problem.

## 15. Diagnosing deadlocks and stalled progress in Java 27

Do not conclude deadlock just because a thread is `BLOCKED` or `WAITING`. Combine **stack traces**, **lock owners**, **wait durations**, **queue depths**, and task dependencies.

### Using `ThreadMXBean` to detect certain deadlocks

Java provides a thread management API for **platform threads**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public class DeadlockDiagnostic {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        try {
            long[] deadlocked = bean.findDeadlockedThreads();

            if (deadlocked == null) {
                System.out.println("No deadlock detected within MXBean scope");
            } else {
                System.out.println("Thread IDs: "
                        + Arrays.toString(deadlocked));
            }
        } catch (UnsupportedOperationException unsupported) {
            System.out.println(
                    "JVM does not support this type of deadlock detection");
        }
    }
}
```

`findDeadlockedThreads()` can detect deadlock cycles involving intrinsic monitors and **ownable synchronizers** such as `ReentrantLock` within the tool's supported scope. It is not an exhaustive checker for every cause of stalled application progress.

**Crucial for modern Java:** `java.lang.management.ThreadMXBean` **does not manage or monitor virtual threads** under the Java SE 27 contract. Never treat an MXBean result of "no deadlock detected" as proof that virtual threads or distributed tasks are problem-free. Pair with diagnostic tools supporting virtual threads, appropriate thread dumps/JFR, and business-level telemetry.

### Gather evidence before fixing

Metrics worth observing:

- Lock wait times, failed lock attempts, lock hold durations, and contention frequency.
- Active/waiting task counts, queue length, oldest queued task age, and timeout rate.
- Cancellation counts and **actual elapsed time from cancel request to cleanup completion**.
- Retries making no progress (livelock indicator).
- Wait-time skew across priority classes or customer tiers (starvation indicator).
- Stack traces, lock graphs, and parent/child task relationships when progress stalls.

A thread dump is a **point-in-time snapshot**, not history. For intermittent bugs, capture data over time alongside traces, metrics, and logs with correlation IDs. Avoid excessive logging inside critical sections since logging itself uses locks/I/O and alters scheduling.

## 16. Designing clear cancellation protocols from application boundaries

A solid cancellation protocol answers these questions:

1. **Who can request cancellation?** HTTP client, scheduler, timeout, user action, or shutdown signal?
2. **How is the signal delivered?** Interrupt, token, `Future.cancel`, closing an I/O resource, or library API?
3. **Where does the task check the signal?** Before heavy steps, at blocking points, between chunks, or inside retry loops?
4. **What must the task do on cancellation?** Stop new work, release locks, close connections, undo reversible work, record final state?
5. **How is true termination confirmed?** Wait for a cleanup signal, terminal result, dedicated `CountDownLatch`, or executor lifecycle — not just reading `isCancelled()`.
6. **What if it does not stop?** Escalating deadlines, task isolation, monitoring and alerts; never default to unsafe forced kills.

### Distinguishing "cancellation requested" from "fully stopped"

```mermaid
flowchart LR
    A["Running"] --> B["Cancel/interrupt requested"]
    B --> C["Task receives signal"]
    C --> D["Resource cleanup"]
    D --> E["Task terminated"]
    B -. "Future may report cancelled earlier" .-> E
```

The dashed arrow indicates **there is no guarantee `Future.isCancelled()` coincides with cleanup finishing**. Use an explicit completion signal or wait workflow when resource release matters.

### Cleanup should be idempotent and not mask primary errors

When a task is canceled across multiple boundaries or multiple times, cleanup may be attempted more than once depending on application architecture. Closing resources or updating business state should be **idempotent** where possible, and cleanup exceptions should be recorded without losing the original cancellation cause.

Never hold locks during long-blocking I/O, and never retry indefinitely after `InterruptedException`. If "rollback" can block, apply a deadline policy and handle incomplete states; `finally` alone does not automatically make all cleanup safe.

## 17. Virtual threads do not change progress-preservation principles

**Virtual threads** are a lightweight thread mechanism stable since Java 21, particularly suited for workloads spending most time waiting on I/O. Yet they still carry concurrency concerns requiring care:

- `Thread.interrupt()` and handling interruptions remain essential.
- Virtual-thread tasks can still deadlock or livelock if lock/condition design is flawed.
- Virtual threads do not make external non-JVM resources (database connections, API rate limits, file descriptors) infinite.
- Large numbers of virtual threads concurrently calling the same service can overload and starve **downstream resources**.
- Long CPU loops do not become interruptible merely by running on a virtual thread.
- **Platform-thread** monitoring tools do not necessarily describe virtual-thread lifecycles completely.

Example creating a modern executor:

```java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    // Each task runs on a virtual thread.
    // Enforce limits on external resources if they have low capacity.
}
```

Never treat large virtual-thread counts as a fix for deadlocks; if a logical wait cycle exists, adding threads only masks bugs temporarily or increases contention.

In request-heavy apps, you may need `Semaphore`/bounded queues to limit concurrent access to databases or external services. Admission control and backpressure are explicit design concerns, not automatic side effects of virtual threads.

## 18. Common mistakes

### 18.1. Catching `InterruptedException` and ignoring it

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException ignored) {
    // Wrong if continuing as if no cancellation was requested.
}
```

The right approach is usually to **propagate the exception** or **restore interrupted status and exit**. Do not log and keep looping infinitely.

### 18.2. Believing `interrupt()` stops arbitrary code

Interrupt is a cooperative request. A non-checking CPU loop, native code, or waiting on a `synchronized` monitor may not respond as expected. Design appropriate checkpoints.

### 18.3. Assuming `Future.cancel(true)` means the task finished cleanup

`isCancelled()` reflects the Future's state; the worker may still be unwinding. If confirming resource release is required, observe a true completion signal.

### 18.4. Using `CompletableFuture.cancel(true)` to "interrupt the thread"

The `true` argument **does not interrupt the worker** in standard `CompletableFuture` implementations. When computation cancellation is required, design another mechanism.

### 18.5. Calling `Future.get(timeout)` and forgetting the background task

`get`'s timeout only frees the caller from waiting. The task does not stop on its own; callers must decide whether to call `cancel(true)`.

### 18.6. Nesting `synchronized` in opposite order

If threads acquire A then B and B then A, a wait cycle can form. Establish global ordering and minimize nested locks.

### 18.7. Using `tryLock()` without releasing on intermediate failure

Every path after acquiring a lock must be guarded by matching `try/finally`. Only call `unlock()` if the thread actually owns that lock.

### 18.8. Immediate infinite retries

Two workers rolling back and retrying in lockstep can livelock. Use bounded retries/backoff/jitter, yet do not treat that alone as absolute proof of progress.

### 18.9. Assuming a fair lock makes the whole system fair

`ReentrantLock(true)` provides a fairness policy at lock contention, not CPU scheduling or fairness of other resources. Untimed `tryLock()` can also bypass the wait queue.

### 18.10. Using a small thread pool for tasks awaiting subtasks in the same pool

If all workers wait on unstarted tasks that only those workers can execute, *thread-starvation deadlock* occurs. Fix dependencies and pool allocation rather than arbitrarily bumping thread counts.

### 18.11. Relying on thread priority to fix starvation

Thread priorities and `yield` are not portable scheduling contracts, especially on virtual threads. Control queues, locks, resources, and deadlines instead.

### 18.12. Looking only at CPU to diagnose deadlock

Deadlocks often leave threads waiting, livelocks can burn lots of CPU, and starvation can occur while the system stays busy. Use multiple diagnostic signals rather than a single metric.

## 19. Testing cancellation and progress bugs without hanging tests

Concurrency tests should avoid depending on scheduler "luck." **Never** use infinite loops, intentional unguarded deadlocks, or arbitrary `sleep` durations hoping the test runner hangs to demonstrate a bug.

### Using synchronization to control start points

`CountDownLatch` confirms a worker has started before sending cancellation. In `CooperativeCancellationDemo`:

1. Worker calls `started.countDown()`.
2. Main awaits `started.await()`.
3. Main requests `task.cancel(true)`.
4. Worker handles the interrupt and runs cleanup.

To test that **cleanup completed**, add a `CountDownLatch stopped` and call `stopped.countDown()` inside the worker's `finally`. The test asserts:

```java
if (!stopped.await(2, java.util.concurrent.TimeUnit.SECONDS)) {
    throw new AssertionError(
            "Worker did not clean up within the allowed time");
}
```

This is a test assertion fragment assuming `stopped` was previously declared and shared; it is not a standalone program. The key is **checking a signal from the worker**, rather than treating `Future.isCancelled()` as confirmation of cleanup.

### Essential test matrix

| Scenario | Assertion to Verify |
|---|---|
| Interrupt while worker is in `sleep` | Worker receives `InterruptedException` and exits/cleans up |
| Interrupt during CPU loop | Worker checks flag and stops within designed bounds |
| Canceled before task starts | Never assume task ran `finally`; external resources still cleaned properly |
| `future.cancel(false)` on running task | Never assume task stops immediately |
| `future.cancel(true)` on cooperative task | Interrupt request handled; cleanup confirmed via dedicated signal |
| `future.get(timeout)` expires | Caller receives `TimeoutException`; canceling task is an explicit step |
| `CompletableFuture.cancel(true)` | Future transitions to canceled; do not infer worker was interrupted |
| Two concurrent transfers A→B and B→A | No wait cycle due to lock order; total balance invariant holds |
| Task interrupted while waiting for second lock | First lock released in `finally`; no lock leak |
| Repeatedly failing retries | Stops at max attempts/deadline; never retries infinitely |
| Single-worker pool with subtask on same pool | Analyze design; do not run a potentially infinitely hanging test |
| Fair lock under load | Measure wait-time distribution rather than throughput alone |

### Passing tests do not prove absence of deadlocks across all schedules

Concurrency bugs depend on interleavings, I/O wait timings, and schedulers. Stress tests across many iterations and varied inputs help, yet **cannot prove** every execution order is safe. Combine:

- Design review (lock acquisition order, no locks held across I/O, clear ownership).
- Unit tests at controllable blocking points.
- Integration tests with reliable timeouts, cleanup, and teardown.
- Real-world observability via metrics, thread dumps, JFR, and correlation-ID logs.

Minimize `Thread.sleep` as test synchronization; `CountDownLatch`, `CyclicBarrier`, or equivalent signaling primitives provide tighter control. When tests create executors, enforce clean executor teardown so workers do not remain stuck after test failures.

## 20. Implementation and code review checklist

- [ ] Does each task have a clear **owner** and cancellation policy?
- [ ] Which blocking points respond to interrupts, and which do not?
- [ ] Is `InterruptedException` propagated or restored before exiting?
- [ ] Do long loops poll `isInterrupted()`/tokens at reasonable intervals?
- [ ] Does the caller distinguish `get` timeouts from actual task cancellation?
- [ ] When calling `Future.cancel(true)`, is it understood to be best effort?
- [ ] Avoided using `CompletableFuture.cancel(true)` as an interrupt guarantee?
- [ ] Are resources and locks released in `finally` matching ownership?
- [ ] Is there a consistent multi-lock ordering to prevent circular waits?
- [ ] When using `tryLock`, are failure/timeout branches handled and held locks released?
- [ ] Do retries have bounded counts, backoff, jitter, and deadlines?
- [ ] Is starvation considered across pools, locks, queues, and non-JVM resources?
- [ ] Are wait times and cancel-to-cleanup durations measured?
- [ ] Avoided treating thread priority/fair locks as absolute "guarantees"?
- [ ] Kept in mind that `ThreadMXBean` does not track virtual threads?
- [ ] Tested cancellation, timeouts, contention, and shutdown under realistic workloads?

## 21. Practice exercises

**Exercise 1 — Interruption flag.** Write a worker running a chunked computation loop checking `isInterrupted()` after each chunk. Have another thread call `interrupt()`. Explain why `Thread.interrupted()` should not be used for checking if the flag must stay preserved for the caller.

**Exercise 2 — Exception handling.** Create a method awaiting `BlockingQueue.take()` with `throws InterruptedException`. Write a `Runnable` version that cannot throw checked exceptions and must restore the flag after catching `InterruptedException`. Test both.

**Exercise 3 — Future cancellation.** Run `CooperativeCancellationDemo`, adding `CountDownLatch stopped` in `finally` to verify cleanup finished. Test requesting cancellation right after the worker starts and after the worker has already completed.

**Exercise 4 — Timeout is not cancellation.** Submit a task sleeping 3 seconds to an executor and call `future.get(100, MILLISECONDS)`. Explain why the task can keep running and add `cancel(true)` in the timeout branch. Ensure the executor closes cleanly.

**Exercise 5 — CompletableFuture.** Create a `CompletableFuture` completed by a manually managed worker, call `cancel(true)` on the future, and observe whether the worker keeps running. Add a token or explicit interrupt mechanism to genuinely ask the worker to stop rather than relying on future status.

**Exercise 6 — Deadlock prevention.** Use the two accounts and two opposing transfers from section 10. Try changing lock order to match transfer direction and analyze which schedule creates a wait cycle. Never run the deadlocking version without timeouts/teardown.

**Exercise 7 — `tryLock` and livelock.** Write a function attempting to acquire two locks within a finite time, releasing the first if the second fails, and adding up to 5 retries with jitter. Record retry counts and explain why bounded retries help **stop** rather than guarantee **success**.

**Exercise 8 — Starvation.** Simulate a queue mixing fast and slow tasks and measure wait times per group. Compare FIFO, separate pools, and concurrency limits on slow tasks. Evaluate fairness using percentiles rather than throughput alone.

**Exercise 9 — Thread diagnostics.** Write a program using `ThreadMXBean.findDeadlockedThreads()` to print results on platform threads where supported. State the API's limitations with virtual threads and propose complementary tools/metrics.

## 22. Official reference sources

- [Java SE 27 — `Thread`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): interrupted status, `interrupt`, `isInterrupted`, `interrupted`, platform threads, and virtual threads.
- [Java SE 27 — `InterruptedException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html): meaning and handling of interruption.
- [Java SE 27 — `Future`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): `cancel`, `isCancelled`, `get`, and timeouts.
- [Java SE 27 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): cancellation as exceptional completion, `mayInterruptIfRunning` parameter does not control computation.
- [Java SE 27 — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`, and `close`.
- [Java SE 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): executor creation, including `newVirtualThreadPerTaskExecutor`.
- [Java SE 27 — `ReentrantLock`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): interruptible locks, timed `tryLock`, and fairness.
- [Java SE 27 — `BlockingQueue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/BlockingQueue.html): interrupt-responsive waiting operations.
- [Java SE 27 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html): detecting certain platform-thread deadlocks, virtual-thread visibility limits.
- [Java Language Specification, Java SE 27 — Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html): monitors, synchronization, and the Java Memory Model.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): design and stable status of virtual threads since Java 21.

**Conclusion:** A reliable concurrent system must both **cancel work cooperatively** and **preserve forward progress**. Interruption is not a forced kill switch; `Future.cancel(true)` only requests interruption when feasible; `CompletableFuture.cancel(true)` does not automatically interrupt computations. Deadlocks require lock-ordering design and eliminating wait cycles, livelocks require preventing infinite lockstep retries, and starvation requires resource allocation policies and wait-time monitoring. In Java 27, durable solutions remain **clear contracts, appropriate timeouts/deadlines, proper cleanup, modern concurrency primitives, and controlled testing**.
