# Timeouts, Interruption, and Closing Executors by Request Lifecycle in Java 27

In request-processing systems, an HTTP request, an order-processing job, or a report-generation run may spawn multiple subtasks: reading user profiles, checking inventory, calling other services, and recording results. Those tasks can run on **virtual threads** to take advantage of a readable synchronous programming model when waiting on I/O.

The critical challenge is that **the lifecycle of those tasks must be tied to the lifecycle of the request**: when a request succeeds, fails, times out, or is cancelled, the application must know which tasks are still running, who requests them to stop, and when resources are closed. In Java 27, stable APIs such as `Executors.newVirtualThreadPerTaskExecutor()`, `Future.get(timeout, unit)`, `Future.cancel(true)`, `Thread.interrupt()`, and `ExecutorService.shutdown()/close()` are the foundational tools for this design.

> **Distinguish three actions:** **timeout** limits how long an operation waits; **cancellation/interruption** asks work to stop; **shutdown/close** ends an executor's lifecycle. They are **not synonymous** and do not automatically replace one another.

The examples below use stable Java SE 27 APIs; `--enable-preview` is not required. `StructuredTaskScope` in the Java SE 27 documentation is still marked **preview**, so it is not used as a prerequisite or default-compilable example.

## 1. Request lifecycle model and ownership

A request may have a work tree:

```text
Request: GET /dashboard      budget 400 ms
│
├── Task A: load profile      Future<Profile>
├── Task B: load stock        Future<Stock>
└── Task C: assemble response (only when required data is present)

START → submit subtasks → await within shared deadline
         ├── all succeed      → build response → COMPLETE
         ├── one task fails   → cancel unneeded work → ERROR
         ├── deadline expires → cancel unfinished work → TIMEOUT
         └── caller interrupted → cancel unfinished work → INTERRUPTED
                               │
                               └── release owned resources
```

**Design principles:**

1. A request has **one overall deadline** rather than re-granting the full timeout to each step.
2. When a result is no longer needed, the request actively **cancels related tasks**; do not leave "orphan tasks" consuming resources unexpectedly.
3. Tasks must **cooperate with cancellation**: check interrupts/cancellation and use timeouts on I/O, rather than relying solely on commands from the caller.
4. A request closes only resources **owned by that request**. A shared application-wide executor must not be shut down by an individual request.
5. Closing an executor requires its **own policy**. In particular, `close()` is not a "close immediately after timeout" operation.
6. Never let late-arriving results overwrite state or responses already confirmed as failed/expired.

### 1.1. Distinguishing request, task, thread, and executor

| Component | Role | Who typically owns it? |
| --- | --- | --- |
| **Request context** | Request ID, minimal required info, deadline, cancellation policy | Request handler |
| **Task/Callable** | A specific business operation | Created and tracked by handler, executed by executor |
| **Future** | Tracks completion, errors, and cancel requests for one task | Held by handler while result is needed |
| **Virtual thread** | Execution flow of a task; typically lightweight while waiting on I/O | Managed by Java runtime/executor |
| **ExecutorService** | Accepts, runs tasks, and manages shutdown | Component that created the executor: app or request |
| **I/O resources** | Sockets, response bodies, DB connections, streams | Scope that created or received resource ownership |

Avoid equating **"Future is done"** with **"the thread has actually stopped and all resources are released."** `Future.isDone()` also returns `true` when a Future is **cancelled**; that does not prove an uncooperative task has stopped executing.

## 2. What does a timeout limit?

The word "timeout" can apply at many layers. Choosing the wrong layer causes a request to return an error on time while background tasks keep consuming resources.

| Timeout kind | Example API | Meaning |
| --- | --- | --- |
| **Waiting for one Future's result** | `future.get(200, MILLISECONDS)` | Caller waits at most this long for the result; on timeout, **the task is not automatically cancelled** |
| **Waiting for multiple tasks together** | `executor.invokeAll(tasks, timeout, unit)` | Waits under a total limit for the call; unfinished tasks are cancelled when the method returns |
| **Waiting for one successful task among many** | `executor.invokeAny(tasks, timeout, unit)` | Returns the first successful result; unneeded tasks are cancelled per contract |
| **Waiting for executor termination** | `executor.awaitTermination(timeout, unit)` | Waits for executor termination **after** shutdown has been requested; returns `false` on timeout |
| **I/O to another service** | Socket/HTTP/DB API with its own timeout | Limits connect/read/query duration per API contract |
| **Entire request** | A deadline tracked via `System.nanoTime()` | Shared budget covering multiple steps and wait times |

**Do not confuse `Thread.sleep(Duration)` with a timeout mechanism:** `sleep` only pauses the current thread; it does not cancel another task and sets no time limit on sockets, HTTP clients, or `Future`s.

### 2.1. Future.get(timeout) does not stop the work itself

```java
import java.util.concurrent.*;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> result = executor.submit(() -> {
        Thread.sleep(500);
        return "done";
    });

    try {
        System.out.println(result.get(20, TimeUnit.MILLISECONDS));
    } catch (TimeoutException timeout) {
        result.cancel(true); // Request interrupting the task if still running
        System.out.println("Timed out");
    }
}
```

This snippet is intended for a method that may declare `throws Exception`. `get(20, MILLISECONDS)` only limits how long **the thread calling `get` waits**. Omitting `result.cancel(true)` lets the task keep running after the caller catches `TimeoutException`.

Even after `cancel(true)`, closing the executor may still wait for the task to respond to cancellation. In the example, `Thread.sleep` supports interruption so the task stops quickly; this is **not a guarantee** that every I/O operation or external library stops just as fast.

### 2.2. Future timeout, cancel, and I/O timeout are three separate mechanisms

```text
Caller                  Task                 External service
  │ submit               │                          │
  ├──────────────────────>│── request ──────────────>│
  │ get(100 ms)           │                          │
  │ ...                   │ ... waiting for I/O       │
  │ TimeoutException      │                          │
  ├── cancel(true) ──────>│ request interruption     │
  │                       │                          │
  └─ return TIMEOUT       └── may still be unwinding ┘
```

If an application needs a genuinely reliable bound, configure **connect/read/request/query timeouts at the I/O layer** alongside the `Future` deadline. Check the specific driver/client documentation to learn which operations are interruptible, wait behaviors, connection ownership, and cancellation cleanup.

## 3. Shared deadline: do not re-grant the full timeout per step

Suppose a request has **300 ms** total but must await two Futures. The following is wrong for a shared deadline:

```java
String profile = profileFuture.get(300, TimeUnit.MILLISECONDS);
String stock = stockFuture.get(300, TimeUnit.MILLISECONDS);
```

In the worst case, two sequential `get` calls can make the caller wait nearly **600 ms** (excluding setup time), even though the business requirement allows only 300 ms.

### 3.1. Measuring elapsed time with System.nanoTime()

`System.nanoTime()` is suited for measuring **elapsed time** within the same JVM. Unlike a wall-clock timestamp such as `Instant.now()`, it is not meant to represent calendar time and should not be stored as a business timestamp.

Shared-budget pattern:

```java
import java.time.Duration;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.ExecutionException;

static <T> T awaitWithin(
        Future<T> future,
        long startedNanos,
        long budgetNanos)
        throws InterruptedException, ExecutionException, TimeoutException {

    long elapsed = System.nanoTime() - startedNanos;
    long remaining = budgetNanos - elapsed;

    if (remaining <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }

    return future.get(remaining, TimeUnit.NANOSECONDS);
}
```

The caller should capture **one** `startedNanos` value before submitting tasks and pass it into every `awaitWithin` call. Each wait consumes the **remaining budget**, rather than re-granting the full budget.

Technical notes:

- Assume budgets are bounded to reasonable values; `Duration.toNanos()` can throw `ArithmeticException` if the duration is too large.
- Subtract two `nanoTime` readings to measure elapsed duration; never treat a raw `nanoTime` value as a Unix timestamp.
- Check the deadline **before other expensive steps** when needed (e.g., before writing state changes).
- A deadline is a coordination mechanism; it does **not** guarantee the JVM or OS wakes the thread with nanosecond precision.
- Time spent on cleanup, flushing, and returning error responses must also be accounted for inside the **overall request budget**.

### 3.2. Deadline vs. relative timeout

- **Relative timeout:** "wait at most 100 ms starting right now."
- **Shared deadline:** "the request must finish within 300 ms from when it began."

Across multiple steps, a shared deadline lets lower layers know how much time **actually remains**. If upstream has 50 ms left while downstream hardcodes a 5-second timeout, the overall deadline loses its meaning.

In internal APIs, start time and budget can be packaged into a record or immutable object; this avoids mixing up `MILLISECONDS`/`SECONDS` units. When crossing process boundaries, each process should manage deadlines against its **own** monotonic clock rather than sending raw `System.nanoTime()` numbers across machines.

## 4. Interruption: cooperative stop request, not forcible termination

`Thread.interrupt()` sets the interrupted flag or causes certain waiting operations to react with `InterruptedException`. For tasks submitted through an executor, `Future.cancel(true)` normally **requests** interrupting the executing thread if the implementation knows that thread. Neither mechanism guarantees immediately terminating an arbitrary task.

### 4.1. Sleeping/waiting tasks and responding to interrupts

```java
import java.time.Duration;

static String fetchRemoteData() throws InterruptedException {
    Thread.sleep(Duration.ofMillis(200)); // Simulate interruptible blocking I/O
    return "remote-data";
}
```

If the caller cancels during `sleep`, the task receives `InterruptedException` and the method exits abnormally. Declaring `throws InterruptedException` here is appropriate: the method forwards the cancellation signal to the managing layer instead of swallowing it.

For a `Runnable` that cannot throw checked exceptions out of `run()`, handle it per an explicit policy:

```java
Runnable work = () -> {
    try {
        Thread.sleep(Duration.ofSeconds(10));
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt(); // Restore flag if not rethrowing
        return; // Exit early, do not continue work
    }
};
```

Restoring `Thread.currentThread().interrupt()` is appropriate when the current layer cannot or should not propagate a checked exception, yet must preserve the signal for subsequent code. For a `Callable` that can declare `throws InterruptedException`, **prefer propagating it** when the calling policy needs to know the request was interrupted.

### 4.2. Checkpoints in CPU-bound tasks

A computational loop with no interruptible blocking calls must **check** the state itself:

```java
import java.util.concurrent.CancellationException;

static long computeChecksums(long limit) {
    long checksum = 0;
    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Computation interrupted");
        }
        checksum ^= i;
    }
    return checksum;
}
```

This example checks every iteration to clarify the principle. In heavy CPU algorithms, you can check in batches to balance overhead against cancellation responsiveness; the check interval should match system requirements.

**Distinguish two methods:**

- `Thread.currentThread().isInterrupted()`: reads the flag, **does not clear it**.
- `Thread.interrupted()`: static method that checks **and clears** the current thread's interrupt flag.

Never use `Thread.interrupted()` inside a condition without understanding the side effect of clearing the flag.

### 4.3. Cleanup in finally and try-with-resources

```java
static void useResource() throws InterruptedException {
    try {
        Thread.sleep(Duration.ofSeconds(1));
        // Read/write business resources
    } finally {
        // Close/return resources owned by this method,
        // even when interrupted or an exception occurs.
    }
}
```

In real applications, use `try-with-resources` for `AutoCloseable` objects and define policies for transaction rollback, stopping retries, cancelling HTTP calls, or closing sockets. `Future.cancel(true)` **does not automatically roll back** DB changes, external API calls, or already-completed writes.

### 4.4. Do not swallow InterruptedException

The following snippet is problematic:

```java
try {
    Thread.sleep(Duration.ofSeconds(2));
} catch (InterruptedException ignored) {
    // WRONG: continues working normally even though caller requested cancellation.
}
```

A waiting operation like `sleep` normally **clears the interrupted status when throwing `InterruptedException`**. Ignoring the exception can lose the cancellation signal completely. Propagate it or restore the flag and stop cleanly according to the method contract.

## 5. Future.cancel(true): Future state does not mean the task is dead

Given `Future<?> future`:

```java
boolean accepted = future.cancel(true);
boolean cancelled = future.isCancelled();
boolean done = future.isDone();
```

`Future` specification:

- `cancel(true)` **attempts** cancellation, and may interrupt the running thread.
- If the task has not started and is validly cancelled, it should not execute.
- `isCancelled() == true` indicates the Future entered the cancelled state.
- `isDone() == true` can result from normal completion, failure, or cancellation.
- `future.get()` on a cancelled Future throws `CancellationException`.
- The boolean returned by `cancel(...)` does not necessarily substitute for checking final status via `isCancelled()`.

**Crucial point:** the task may still be running cleanup or stuck in an uninterruptible section **even after the Future reports cancelled**. If correctness forbids side effects after timeout, relying on `cancel` alone is insufficient; design transaction boundaries, idempotency, rollbacks, version tokens, or write guards at the storage layer.

### 5.1. Late results and side effects

Example where a request expires after sending an external write:

```text
t0   request begins
t1   task sends update statement to DB
t2   caller's deadline expires, calls future.cancel(true)
t3   DB commits the statement from t1
t4   response reports timeout
```

`cancel(true)` does not undo the commit at `t3`. If a client may retry the request, business logic should use **idempotency keys** or duplicate-execution guards. Never promise "once it times out, nothing was written."

## 6. ExecutorService.close: exact semantics in Java SE 27

`ExecutorService` extends `AutoCloseable`, allowing:

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> f = executor.submit(() -> "ready");
    System.out.println(f.get());
} // close()
```

`close()` per Java SE 27:

1. Initiates an **orderly shutdown** similar to `shutdown()`: no new tasks are accepted, while already-submitted tasks are allowed to finish.
2. **Waits until the executor terminates**, meaning no tasks remain running or queued.
3. If the thread calling `close()` **is interrupted while waiting**, the method escalates via `shutdownNow()` and **continues waiting** for running tasks to finish; before returning, the caller's interrupt flag is restored.
4. If the executor has already terminated, calling `close()` has no further effect.

Therefore, **`close()` is not an API meaning "close within at most N milliseconds."** If a task does not respond to interrupts, closing can block for a very long time or indefinitely.

### 6.1. Comparing shutdown APIs

| API | Accepts new tasks? | Running/queued tasks | Waits for termination? |
| --- | --- | --- | --- |
| `shutdown()` | No | Lets submitted tasks finish per implementation order | **No**, returns after requesting shutdown |
| `shutdownNow()` | No | Attempts to interrupt running tasks; stops unstarted waiting tasks | **No**; best effort only |
| `awaitTermination(timeout, unit)` | Does not change shutdown state | Only waits for terminated state after shutdown was requested | **Bounded**, returns `true` or `false` |
| `close()` | No | Orderly shutdown; if caller interrupted while waiting, invokes shutdownNow | **Yes, with no directly configurable timeout** |

**Do not confuse** `shutdownNow()` with a forcible thread-kill mechanism. It typically uses interrupts and does not promise an uncooperative task will stop.

### 6.2. Relationship between request timeouts and try-with-resources

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<?> future = executor.submit(() -> {
        // Some I/O operation or computational task
        return null;
    });

    try {
        future.get(100, TimeUnit.MILLISECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
    }
} // close() still must wait for the executor to terminate
```

Even if `get(...)` stops waiting at 100 ms, exiting the `try` block can **exceed 100 ms** because `close()` still waits for the task to finish. This is the intended API contract, not a bug in `try-with-resources`.

**Design takeaway:** use `try-with-resources` when all tasks **cooperate and can finish within a reasonable time**; strict request deadlines require controlling I/O timeouts, cancellation, handling lingering tasks, and executor ownership.

### 6.3. Do not close a shared executor from a request

If an executor is created once by the application to serve many requests, each request **owns only the Futures** it submitted, **not the executor**.

```text
Application startup:
  shared ExecutorService  ────┐
                              ├── request A → Futures A
                              ├── request B → Futures B
                              └── request C → Futures C

Request A timeout → cancel Futures A
                  → DO NOT shut down shared executor
Application shutdown → shutdown/awaitTermination shared executor
```

If request A calls `sharedExecutor.shutdown()` or `close()`, requests B and C may have new tasks rejected or have their lifecycles disrupted by A. That is an ownership bug, not a virtual-threads bug.

## 7. Complete Java 27 example: multiple tasks under one shared deadline

Problem: within a single request, fetch **customer name** and **stock quantity** concurrently. Each operation is simulated with `Thread.sleep` so it can be cancelled via interrupt. The executor belongs to the **application**; the request-handling method manages only its own Futures.

Standalone program, save as `RequestDeadlineDemo.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class RequestDeadlineDemo {

    record RequestContext(String requestId) {}
    record Response(String customer, int stock) {}

    static String fetchCustomer(RequestContext context)
            throws InterruptedException {
        Thread.sleep(Duration.ofMillis(120));
        return "Mai";
    }

    static int fetchStock(RequestContext context)
            throws InterruptedException {
        Thread.sleep(Duration.ofMillis(90));
        return 12;
    }

    static <T> T awaitWithin(
            Future<T> future,
            long startedNanos,
            long budgetNanos)
            throws InterruptedException, ExecutionException, TimeoutException {

        long elapsed = System.nanoTime() - startedNanos;
        long remaining = budgetNanos - elapsed;

        if (remaining <= 0) {
            throw new TimeoutException("Request deadline exceeded");
        }
        return future.get(remaining, TimeUnit.NANOSECONDS);
    }

    static Response handle(
            ExecutorService executor,
            RequestContext context,
            Duration budget)
            throws InterruptedException, ExecutionException, TimeoutException {

        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        long budgetNanos = budget.toNanos();
        long startedNanos = System.nanoTime();

        Future<String> customer = null;
        Future<Integer> stock = null;

        try {
            customer = executor.submit(() -> fetchCustomer(context));
            stock = executor.submit(() -> fetchStock(context));

            String name = awaitWithin(customer, startedNanos, budgetNanos);
            int quantity = awaitWithin(stock, startedNanos, budgetNanos);

            return new Response(name, quantity);
        } finally {
            // After returning a response or exiting on error,
            // cancel any Future that still needs cleanup.
            if (customer != null) customer.cancel(true);
            if (stock != null) stock.cancel(true);
        }
    }

    public static void main(String[] args) throws Exception {
        // Executor lives for the application/demo lifecycle, not closed in handle().
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Response ok = handle(
                    executor,
                    new RequestContext("req-ok"),
                    Duration.ofSeconds(2));
            System.out.println("Success: " + ok);

            try {
                handle(
                    executor,
                    new RequestContext("req-slow"),
                    Duration.ofMillis(10));
            } catch (TimeoutException expected) {
                System.out.println("Request timed out");
            }
        }
    }
}
```

Typical output:

```text
Success: Response[customer=Mai, stock=12]
Request timed out
```

Actual timing depends on the scheduler and system load. The example illustrates the outcome, not a strict timing SLA.

**Why is this example safer than using two independent timeouts?**

1. `startedNanos` is captured **before submitting** the tasks.
2. Both Futures share **one** `budgetNanos`.
3. `finally` runs across success, `TimeoutException`, `ExecutionException`, and `InterruptedException`, requesting cancellation of unfinished tasks.
4. Each task responds to `InterruptedException` from `Thread.sleep`; this enables the request to promptly stop redundant work.
5. `handle()` **does not close the shared executor**, so it does not break other requests.
6. `main` owns the executor and is responsible for closing it when the demo/application ends.

This example simulates I/O; real systems must configure HTTP/DB client timeouts and control side effects. Calling `cancel(true)` on an already-completed Future does not discard its prior successful result.

### 7.1. Why not return a partial response after one task times out?

If business requirements demand both customer and stock, returning half the data when one task fails or expires can lead to wrong decisions. An API can choose an **all-or-nothing** policy, as in the example, or **partial fallback** with backup data. Decide partial-result policies upfront; do not let Future completion order accidentally dictate business semantics.

### 7.2. Distinguishing failure, timeout, and interruption

| Situation | Symptom at caller | Suggested handling |
| --- | --- | --- |
| Task completes | `Future.get` returns result | Assemble data per contract |
| Task throws exception | `ExecutionException`, root cause in `getCause()` | Log/handle error, cancel other tasks if no longer needed |
| Deadline expires | `TimeoutException` | Cancel remaining tasks, return timeout error/fallback per policy |
| Handler thread interrupted | `InterruptedException` | Cancel remaining tasks; propagate or restore flag at boundary |
| Task already cancelled | `CancellationException` on `get()` | Do not use result, treat as cancelled |
| Executor rejects submission | `RejectedExecutionException` | Do not assume request executed; handle overload/shutdown |

These cases can map to HTTP 504/503/500 depending on layer and system contract; there is **no** fixed HTTP mapping built into `ExecutorService`.

## 8. Executor lifecycle per request or per application?

Both are valid models, with different guarantees:

### 8.1. Separate executor per request

```java
static String handleRequestWithOwnExecutor() throws Exception {
    try (ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor()) {
        Future<String> task = executor.submit(() -> {
            Thread.sleep(Duration.ofMillis(50));
            return "ok";
        });
        return task.get(1, TimeUnit.SECONDS);
    }
}
```

Advantage: ownership is crystal clear; once the method returns, no executor created by that request remains running. However, **if a task refuses to stop**, `close()` can block for a very long time. This model fits when every task is designed to **respond properly to interruption/timeouts and close I/O**.

Even if you catch timeout and call `task.cancel(true)`, the method still cannot strictly promise returning within 1 second because `close()` must wait. Therefore, do not rely on this pattern alone as a **hard deadline** mechanism.

### 8.2. Shared application-wide executor

A service component can receive an `ExecutorService` during application startup:

```java
final class DashboardService {
    private final ExecutorService executor;

    DashboardService(ExecutorService executor) {
        this.executor = executor;
    }

    // Handlers only submit/cancel Futures they own.
    // They do not call executor.shutdown() or executor.close().
}
```

The application closes the executor at shutdown. A timed-out request can return an error and cancel its own Futures without **blocking on a per-request `executor.close()`**. In return, you must carefully manage:

- Capping total active requests/tasks.
- Tracking cancelled tasks that fail to respond to interrupts.
- Ensuring resources outside the JVM have timeouts/rollbacks.
- Avoiding retaining request context references indefinitely in hung tasks.
- Establishing a global shutdown policy when the application stops accepting requests.

**A virtual-thread-per-task executor does not automatically limit queued/waiting tasks.** If only 20 DB connections or 50 API calls are allowed, use resource-limiting mechanisms (such as `Semaphore`) or ingress backpressure; **do not create a pool of virtual threads** merely to restrict concurrency.

## 9. Bounded executor shutdown on application stop

When an application stops, a **grace period** may be desired: let running tasks finish within a window, then attempt a stronger stop. `awaitTermination(timeout, unit)` provides a bounded wait for each phase.

```java
// File: ExecutorShutdown.java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {}

    static boolean stop(
            ExecutorService executor,
            Duration graceful,
            Duration forcedWait) {

        if (graceful.isNegative() || forcedWait.isNegative()) {
            throw new IllegalArgumentException("Durations must not be negative");
        }

        executor.shutdown(); // Stop accepting new tasks

        try {
            if (executor.awaitTermination(
                    graceful.toNanos(), TimeUnit.NANOSECONDS)) {
                return true;
            }

            executor.shutdownNow(); // Best effort: interrupt running tasks
            return executor.awaitTermination(
                    forcedWait.toNanos(), TimeUnit.NANOSECONDS);

        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
```

Example usage in an **application shutdown hook or service close logic**:

```java
ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
try {
    // App uses executor for requests...
} finally {
    boolean terminated = ExecutorShutdown.stop(
            executor, Duration.ofSeconds(2), Duration.ofSeconds(1));
    if (!terminated) {
        System.err.println("Executor still has unstopped tasks");
    }
}
```

Points to remember:

- This snippet intentionally **does not** wrap the executor in `try-with-resources`. Adding automatic `close()` after the helper could cause the application to wait **unboundedly** again, defeating the bounded `awaitTermination` calls.
- `shutdownNow()` does not guarantee uncooperative tasks have stopped. `false` means that after the allotted time, the executor **has not been confirmed terminated**; the application must monitor or handle this per operational policy.
- If the thread calling shutdown is interrupted, the helper requests termination, **restores the interrupted status**, and returns `false`.
- `Duration.toNanos()` requires reasonably bounded values rather than uncontrolled huge durations.
- A safe application shutdown must also stop accepting new requests, handle pending tasks, and clean up resources outside the executor.

**Do not use `Thread.stop()` to try to meet a shutdown SLA.** That coercive API is unsafe. Terminating within a finite window depends on task design and external systems.

## 10. invokeAll(timeout) and invokeAny(timeout) for task groups

When you have a known batch of tasks, `ExecutorService` provides group operations with built-in timeout support.

### 10.1. invokeAll with an overall timeout

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

List<Callable<String>> tasks = List.of(
    () -> { Thread.sleep(40); return "profile"; },
    () -> { Thread.sleep(80); return "stock"; }
);

List<Future<String>> futures =
        executor.invokeAll(tasks, 100, TimeUnit.MILLISECONDS);

for (Future<String> future : futures) {
    if (future.isCancelled()) {
        System.out.println("A task was cancelled");
    } else {
        System.out.println(future.get());
    }
}
```

This snippet belongs inside a method with an `ExecutorService executor` and declared/handled checked exceptions. `invokeAll(tasks, timeout, unit)` waits until all tasks finish or the timeout expires, then **cancels unfinished tasks** per contract. The returned Future list preserves input task order, **not** completion order.

Do not infer that `Future.isDone()` means cancelled tasks have finished cleanup. As with other cancel calls, execution may still be unwinding from interruption.

### 10.2. invokeAny with a timeout

When only **one successful result** is needed from multiple independent sources:

```java
String firstSuccessful = executor.invokeAny(
    List.of(
        () -> readReplicaA(),
        () -> readReplicaB()
    ),
    200,
    TimeUnit.MILLISECONDS
);
```

Assume `readReplicaA/B()` are application-defined methods returning `String` and able to throw exceptions. Once one task succeeds, `invokeAny` returns that result and cancels unneeded tasks; if none succeed before the deadline, it throws `TimeoutException` or the appropriate exception. Do not use `invokeAny` if business logic **needs all results**.

### 10.3. CompletableFuture.orTimeout does not cancel I/O either

`CompletableFuture.orTimeout(...)` configures a CompletableFuture to **complete exceptionally with `TimeoutException`** if unfinished by the deadline. This is helpful for compositional APIs, yet **does not mean** the underlying thread or I/O call was cancelled. For tasks executed on an executor, you still need source cancellation/timeout mechanisms matching the library in use.

## 11. Managing request context when tasks run on virtual threads

A request typically carries data such as request ID, tenant ID, time budget, and permissions. Never use a mutable `static` field to store "the current request": concurrent tasks will overwrite each other.

### 11.1. Simple and explicit approach: pass immutable context

```java
record RequestContext(String requestId, String tenantId) {}

static String fetch(RequestContext context) {
    return "request=" + context.requestId()
            + ", tenant=" + context.tenantId();
}

// When submitting:
Future<String> future = executor.submit(() -> fetch(context));
```

This snippet assumes `executor` and `context` are variables in handler scope. The lambda **captures** the context reference. With immutable components, passing via parameters makes it easy to audit which data a task is allowed to use without relying on implicit thread-local mechanisms.

**Check context lifetime:** if a task outlives an expired request, it must not reference already-closed resources (such as a handler-owned response writer, session, or DB connection). Avoid capturing the entire request object if it holds sensitive payloads or mutable resources; pass only required fields.

### 11.2. ScopedValue and ThreadLocal

In Java 27, `ScopedValue` is a finalized API for values bound to an execution scope, useful when context must pass through many methods without adding a parameter at every layer.

```java
import java.lang.ScopedValue;

public class RequestScopeDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-007").run(() -> {
            System.out.println(REQUEST_ID.get()); // req-007
        });
    }
}
```

The binding has a clear lifetime within the body of `run(...)`. **Do not assume** that a lambda submitted to an arbitrary `ExecutorService` automatically inherits the calling thread's `ScopedValue` binding; propagation depends on the API model and work structure. When using executor tasks without an explicit inheritance contract, **pass context explicitly** into the task as in the previous section.

`ThreadLocal` remains a supported API, though with many virtual threads, carrying numerous thread-local values per thread can consume memory and cause logical leaks if lifecycles are mismanaged. For new code, prefer parameters or scoped values where appropriate; do not turn thread-locals into global mutable state stores.

## 12. Timeouts and interruption alone are not enough for correctness

Even when an application handles `InterruptedException` properly, many workloads need additional policies:

### 12.1. External I/O must have its own timeouts

- **HTTP:** configure connect and request timeouts on the client; when needed, cancel/close response bodies properly.
- **Database:** configure query timeouts, connection-acquisition timeouts, and driver cancellation behavior; define transaction/rollback boundaries.
- **Message broker:** configure publish/ack timeouts, retries, and API-specific cancellation.
- **File/Socket:** identify which operations are interruptible and who owns closing streams/sockets.

A `Future.get(100 ms)` call does not impose a 100 ms timeout on a DB query unless the application **explicitly passes** the corresponding deadline/timeout to the client.

### 12.2. Cancellation tokens only work if tasks check them

If an application adds an `AtomicBoolean cancelled` flag to reflect request status, check it at sensible points during work. A cancel flag does not interrupt a blocked socket; combine it with interrupts and I/O timeouts.

For write tasks, checking request status **before committing** can help, though it cannot eliminate every race between checking and writing. Idempotency, transactions, or versioning are required at the authoritative storage layer.

### 12.3. StructuredTaskScope is preview in Java SE 27

`StructuredTaskScope` targets structured concurrency: a scope owns subtasks and manages completion/cancellation by scope lifetime. However, **Java SE 27 Javadoc marks it as a preview API**, requiring preview flags at compile/run time and subject to change across releases.

Because this lesson prioritizes **stable APIs**, examples use `ExecutorService`, `Future`, and `try-with-resources`. Do not copy `StructuredTaskScope` examples from another preview JDK and treat them as stable Java 27 code.

## 13. Common failure scenarios

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Future.get(timeout)` expires but task keeps running | Timeout only bounds caller waiting | Call `cancel(true)` when result is unneeded; ensure task cooperates |
| Request has 300 ms budget, yet two `get(300 ms)` calls wait nearly 600 ms | Separate timeout per step | Use a shared deadline, pass remaining time |
| After timeout, method still does not return promptly | `ExecutorService.close()` is waiting for tasks to end | Separate ownership; ensure tasks have I/O timeouts and cooperative cancellation |
| Called `cancel(true)` yet late side effect occurred | Cancel does not roll back external operations | Idempotency, transactions, version checks, I/O timeouts |
| `Future.isDone() == true` yet resources remain in use | Future was cancelled, worker still cleaning up | Do not treat Future state as proof the thread stopped |
| Caller interrupted yet handler keeps running | Swallowed `InterruptedException` or forgot to cancel child tasks | Propagate/restore flag, cancel Futures in `finally` |
| CPU loop ignores cancel | Never checks interrupted/cancelled state | Check periodically and exit per policy |
| `shutdownNow()` returned yet tasks remain | `shutdownNow` is best effort, does not wait | `awaitTermination` and handle uncooperative tasks |
| Request A timing out causes Request B to be rejected | A closed the shared executor | Only app shuts down executor; requests only cancel their own Futures |
| Closing executor from a task running inside that same executor | Waiting on the lifecycle of the executor hosting itself | Let an owner outside the task manage shutdown |
| Huge virtual thread count overloads DB | Virtual threads do not limit external resources | DB pool, `Semaphore`, or backpressure |
| Task cannot see request context | Assumed context propagates automatically to new threads | Capture immutable context, or use explicit propagation contracts |
| `CompletableFuture.orTimeout` throws timeout yet I/O continues | Future timeout does not cancel underlying source | Design source cancellation and client timeouts |
| `invokeAll(timeout)` returns cancelled Futures yet tasks still linger | Cancellation is cooperative | Design cleanup and resource management |
| `close()` interrupted yet still blocks | Per Javadoc: invokes shutdownNow then still waits to finish | Do not use close as bounded shutdown; keep tasks exitable |
| Using StructuredTaskScope requires `--enable-preview` | API remains preview in Java 27 | For stable lessons use `ExecutorService`/`Future` |

## 14. Request lifecycle design checklist

1. **Who owns the executor?** App or request? Each request may close only an executor it truly owns.
2. **Is there a shared deadline?** Compute remaining budget instead of re-granting the full timeout per `get`.
3. **Distinguished timeout from cancellation?** `get(timeout)` does not automatically cancel the task.
4. **Do tasks respond to interrupts?** Check flags in CPU loops, handle `InterruptedException` in blocking operations.
5. **Are there dedicated I/O timeouts?** Do not rely solely on `Future` to stop network/DB calls.
6. **Are failed/expired tasks reclaimed?** Use `finally` and `cancel(true)` for unneeded Futures.
7. **Are late side effects prevented?** Define transactions, idempotency, and guards against committing stale state.
8. **Understand `close()`?** It waits for executor termination with no directly configurable timeout.
9. **Bounded shutdown for the app?** `shutdown → awaitTermination → shutdownNow → awaitTermination` is a controlled option when appropriate.
10. **Handled interruption in the caller?** Propagate or restore the flag before leaving the boundary; never swallow errors.
11. **Controlled concurrency to DB/APIs?** Virtual threads do not replace quotas or connection limits.
12. **Is task context immutable and minimal?** Pass needed request ID/deadline; avoid carelessly sharing mutable request objects.
13. **Tested thoroughly?** Test early completion, late completion, thrown exceptions, cancel before start, unresponsive tasks, caller interruption, and executor shutdown.
14. **Observability in place?** Record metrics for wait durations, timeouts, tasks lingering after cancel, queue size, connection counts, and cleanup errors.
15. **Using stable APIs?** In Java 27, `StructuredTaskScope` remains preview; avoid using it by default if policy avoids preview features.

## Official references (Java SE 27)

- [`ExecutorService` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `shutdown()`, `shutdownNow()`, `awaitTermination()`, `close()`, `invokeAll/invokeAny`.
- [`Executors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()` and other executor factories.
- [`Future<V>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html) — `get(timeout,unit)`, `cancel`, `isCancelled`, `isDone`, and exceptions.
- [`Thread` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html) — interruption, virtual threads, and `Thread.sleep(Duration)`.
- [`TimeUnit` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html) — duration measurement and unit conversion.
- [`CompletableFuture` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — `orTimeout` and asynchronous completion model.
- [`ScopedValue` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — execution-scoped context bindings.
- [`StructuredTaskScope` — Java SE 27 API (preview)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — preview status documented, not used as a stable API in examples.
- [Oracle Java SE 27: Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — workload guidance, thread management, and resource limits.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads finalized since Java 21.
