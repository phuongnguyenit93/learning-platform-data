# Clarifying Blocking, Asynchronous, and Cancellation Operations

An API can return the right result under normal conditions and still cause severe bugs when users do not understand **whether a call blocks**, **when the task actually finishes**, or **whether cancelling stops ongoing side effects**. For instance, a function immediately returning a **Future** does not mean data has been saved; a **get()** timing out does not mean background work has stopped; a payment cancellation request does not mean funds were definitely not captured.

In the **API Contracts** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, clearly describing these properties makes source code **reliable, understandable, and easy to change**. Callers need to know what they are guaranteed so they do not inadvertently block critical threads, release resources too early, retry in ways that cause duplicate side effects, or report success before actual completion.

## 1. API Contracts Are More Than Parameter and Return Types

When reading a signature like this:

~~~java
Future<StockSnapshot> loadAsync(String sku);
~~~

We can tell the method returns a **Future** containing a **StockSnapshot** result. Yet from this signature alone we cannot establish:

- Does **loadAsync** truly return quickly, or can it block waiting on a queue?
- Does checking **sku** happen immediately on the calling thread or inside the background task?
- Which executor does the work run on, and who is responsible for shutting down the executor?
- When stock cannot be fetched, is the error thrown at call time or surfaced inside the Future?
- When calling **cancel(true)**, does the work stop and are resources released?
- If the caller times out waiting, does the background work continue or stop itself?
- Can side effects or logging happen even if the result is cancelled?

Those are elements of a **behavioral contract**. A complete contract clarifies success behavior, failures, timeouts, cancellation semantics, state impacts, and resource ownership.

| Contract Item | Questions to Answer |
| --- | --- |
| Preconditions | How are null, blank, negative deadlines, or invalid inputs handled? |
| Execution model | Does the call block or return a handle? Which thread does work run on? |
| Completion point | Does returning mean computation completed, data committed, or merely request accepted? |
| Errors | Are errors thrown synchronously, stored in the Future, or passed to callbacks? Can the root cause be seen? |
| Timeout | Does a timeout limit only the caller's wait time or actually bound the underlying work? |
| Cancellation | Is cancellation a stop request, marking the result cancelled, or guaranteeing no side effects? |
| Ordering and concurrency | Are calls/callbacks executed sequentially or in arrival order? |
| Resources | Who owns the executor, connections, streams, and callback subscriptions, and must clean them up? |
| Retry | If the outcome is unknown, can it be retried? Is there a deduplication or idempotency key? |

A good API does not necessarily guarantee everything. What matters is **not leaving callers to guess a guarantee the API does not provide**.

## 2. Distinguishing Synchronous, Blocking, Asynchronous, and Non-Blocking

These terms are related yet not synonymous.

### 2.1. Synchronous

With an ordinary synchronous API, the caller receives the result or error directly within the same call sequence:

~~~java
StockSnapshot stock = inventory.loadBlocking("SKU-42");
display(stock);
~~~

The second call runs only after the first finishes normally. If the task takes time, the calling thread typically has to wait. However, **synchronous** mainly describes how result delivery is coordinated, not a requirement to wait on I/O: a pure calculation that runs immediately and returns is also synchronous.

### 2.2. Blocking

A **blocking** operation prevents the calling thread from continuing subsequent work until the operation returns, is interrupted, or fails. While waiting on I/O, a lock, or a Future result, that thread may sit waiting without doing useful work.

Example:

~~~java
Future<StockSnapshot> future = inventory.loadAsync("SKU-42");
StockSnapshot stock = future.get(); // Calling thread may block.
display(stock);
~~~

**loadAsync** may create asynchronous work, yet calling **future.get()** right after can keep the **caller's path blocking**. Returning a Future does not automatically make the whole program run in a non-blocking manner.

### 2.3. Asynchronous

An **asynchronous** API decouples the time of **initiating** work from the time of **receiving the final result**. The initial call typically returns a handle, Future, callback registration, or an object describing an in-progress task.

~~~java
CompletableFuture<StockSnapshot> future =
        inventory.loadAsync("SKU-42");

future.thenAccept(this::display);
// Calling thread can continue handling other work.
~~~

This snippet is only illustrative of an API returning a **CompletableFuture**. The result is not necessarily ready when the callback is registered, and registering a callback does not prove the task has already started on a separate thread.

### 2.4. Non-Blocking

**Non-blocking** describes an execution mechanism that does not have to hold a thread waiting for an unready operation, typically relying on notifications when I/O can proceed or data arrives.

Note the differences:

- **Asynchronous yet using blocking I/O:** submitting a blocking JDBC call to a thread pool and returning a **Future**. The calling thread returns early, yet a worker thread still blocks waiting for the database.
- **Asynchronous with non-blocking I/O:** a network client supporting mechanisms to process when data is ready without dedicating a waiting worker per call.
- **Synchronous without I/O:** an addition returning its result directly; the call is synchronous yet involves no waiting on external resources.

Do not advertise an API as **non-blocking** solely because its signature returns **CompletableFuture**. Inspect what happens in the implementation and what waiting mechanisms it uses.

## 3. Completion Points: "Accepted" Differs From "Done"

Suppose an API receives a report-generation request and returns HTTP **202 Accepted**. In many designs, this code means **the request was accepted for processing**, not that the report was already successfully generated.

~~~text
T0: Client calls createReport
T1: Server validates and accepts request
T2: Server returns ACCEPTED status + jobId
T3: Worker starts generating report
T4: Worker writes file and metadata
T5: Job transitions to SUCCEEDED or FAILED
~~~

If the client treats T2 as T5, it might direct users to a file that does not exist yet. The API must distinguish:

| Milestone | Meaning |
| --- | --- |
| Received | Server received the message or request |
| Queued | Work was persisted or enqueued under specified guarantees |
| Running | Worker started processing, no final result yet |
| Succeeded | Contract results and side effects met success conditions |
| Failed | Work did not meet its goal; intermediate outputs may remain |
| Cancellation requested | System received a stop request, not necessarily stopped yet |
| Cancelled per contract | Work no longer proceeds per system state; earlier side effects may still exist |

For clarity, a long-running job API can provide a **jobId** and statuses **PENDING**, **RUNNING**, **SUCCEEDED**, **FAILED**, **CANCEL_REQUESTED**, **CANCELLED**. This is only an example model; other systems may merge statuses or add **UNKNOWN** when external service outcomes have not yet been reconciled.

**SUCCEEDED** must be defined by business rules. For data writes, it may mean durably committed; for sending email, it may only mean the provider accepted the message, **not** that the recipient read the email.

## 4. Java Example: Defining Synchronous and Asynchronous APIs

Suppose there is an inventory-reading gateway. To focus on the contract, actual access to the data store is represented by an interface.

### 4.1. Gateway and Result With a Clear Contract

~~~java
import java.io.IOException;

public interface StockGateway {
    StockSnapshot fetch(String sku)
            throws IOException, InterruptedException;
}
~~~

~~~java
public record StockSnapshot(String sku, int available) {
    public StockSnapshot {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is blank");
        }
        if (available < 0) {
            throw new IllegalArgumentException("Negative stock");
        }
    }
}
~~~

**StockGateway.fetch** is an abstract API: concrete implementations may wait on network or database, may throw **IOException**, and are designed to be able to respond to **InterruptedException** when waiting supports interruption. The signature **does not guarantee** that every underlying I/O library can be interrupted immediately.

### 4.2. Class Exposing Both Usage Modes

~~~java
import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

public final class StockQueries {
    private final StockGateway gateway;
    private final ExecutorService executor;

    public StockQueries(
            StockGateway gateway, ExecutorService executor) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    public StockSnapshot loadBlocking(String sku)
            throws IOException, InterruptedException {
        return gateway.fetch(validateSku(sku));
    }

    public Future<StockSnapshot> loadAsync(String sku) {
        String validSku = validateSku(sku);
        return executor.submit(() -> gateway.fetch(validSku));
    }

    private static String validateSku(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is blank");
        }
        return sku;
    }
}
~~~

Both methods fetch the same data yet have **different execution contracts**:

| Property | loadBlocking | loadAsync |
| --- | --- | --- |
| When `gateway.fetch` runs | On the calling thread | In a task submitted to the executor |
| Direct return value | `StockSnapshot` | `Future` holding a result that may arrive later |
| `sku` validation | Before calling gateway | Right inside `loadAsync` call, before `submit` |
| Gateway errors | `IOException`/`InterruptedException` thrown at call time | Stored in `Future` and surfaced via `ExecutionException` on `get` |
| External executor | Not used | Provided by the creator of `StockQueries` |
| Task cancellation | Caller can interrupt waiting thread per gateway contract | Caller can request `Future.cancel` |

### 4.3. Commonly Misunderstood Details

**Input validation can fail synchronously.** Even though `loadAsync` returns a `Future`, `validateSku` runs before `executor.submit`, so it can throw `IllegalArgumentException` immediately. If the executor rejects the task, `submit` can throw `RejectedExecutionException` right inside the call.

**Execution errors arrive at a different time.** When `gateway.fetch` throws `IOException` in a worker, `Future.get()` normally throws `ExecutionException` whose `getCause()` holds the original exception. `get()` can also throw `InterruptedException` when the waiting thread itself is interrupted; that is not necessarily a failure of the underlying task.

**The executor has a separate owner.** In this example, `StockQueries` only borrows the injected executor and does not shut it down when a request finishes. The component that creates and manages the executor owns its lifecycle per application architecture.

**Asynchronous does not imply automatic timeout.** If `gateway.fetch` waits indefinitely with no underlying timeout, the worker can stay occupied long after the caller stopped waiting.

**Running on an executor does not mean running immediately.** Tasks may have to wait in a queue; if the queue is full or the executor is closed, rejection behavior must be clearly documented.

## 5. Timeouts: Timing Out Is Not Cancelling the Work

One of the most common contract bugs is interpreting **TimeoutException** as meaning the work definitely stopped.

### 5.1. Timeout of `Future.get`

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Future<StockSnapshot> pending = queries.loadAsync("SKU-42");

try {
    StockSnapshot result = pending.get(300, TimeUnit.MILLISECONDS);
    use(result);
} catch (TimeoutException timeout) {
    reportSlowOperation();
    // The task may still be running in the executor.
}
~~~

**pending.get(300, MILLISECONDS)** bounds **how long the calling thread waits for the result**. If it expires:

- **get** throws `TimeoutException`.
- The **Future** is not automatically cancelled merely because this `get` call expired.
- The worker may keep running and later complete normally or fail.
- The caller can try `get` again or make an explicit decision to cancel.

In this example, `queries`, `use`, and `reportSlowOperation` are illustrative application placeholders, not a complete program.

### 5.2. I/O or Task Timeouts

To limit network, query, or lock wait times, you may need **I/O client timeouts**, **statement timeouts**, pool connection-acquisition timeouts, or a deadline mechanism enforced by the executing component.

| Limit Type | Usually Affects | What It Does Not Guarantee |
| --- | --- | --- |
| `get(timeout)` | Time caller waits on `Future` | Underlying task was stopped |
| Connect or read network timeout | Wait time for one I/O phase | All stages of the business workflow finish before deadline |
| DB query timeout | Time database permits for a query per config | Transactions or other services were handled consistently |
| End-to-end deadline | Time budget for a chain of steps by design | Outgoing side effects were definitely undone |

A 500 ms limit on **each** call across four sequential services can still produce a total wait time exceeding 500 ms for the entire request. When targeting an **overall workflow duration**, track remaining time budgets for subsequent steps and overhead outside individual calls.

### 5.3. `CompletableFuture.orTimeout`

~~~java
CompletableFuture<StockSnapshot> future =
        CompletableFuture.supplyAsync(
                () -> blockingLoad("SKU-42"), executor);

future.orTimeout(300, TimeUnit.MILLISECONDS);
~~~

`blockingLoad` and `executor` are illustrative components. `orTimeout` completes the `CompletableFuture` exceptionally with `TimeoutException` if not yet done by the deadline, yet **does not guarantee the underlying `blockingLoad` task is interrupted or stopped**. Note also that `orTimeout` acts on the `CompletableFuture` itself, rather than creating a network task with automatic execution timeout.

For operations with side effects, the difference between **"caller did not receive a result on time"** and **"task never executed"** is especially critical.

## 6. Cancellation: Cancelled Result Differs From Actually Stopped Work

**Cancellation** is a request or event that must be interpreted per contract. We can distinguish:

1. **A cancellation request was sent.**
2. **The executor received or marked cancellation.**
3. **The work stopped running and released resources.**
4. **Business side effects were checked, compensated, or their final state confirmed.**

Do not treat those four milestones as the same thing.

### 6.1. `Future.cancel(boolean)`

With a **Future** from `ExecutorService.submit`, the caller can request cancellation:

~~~java
Future<StockSnapshot> future = queries.loadAsync("SKU-42");
boolean cancellationAccepted = future.cancel(true);
~~~

Key semantics:

- **cancel(true)** attempts to cancel the task; if the task is running, the execution mechanism may request thread interruption.
- **cancel(false)** does not request interrupting already-running work under `Future`'s contract; work not yet started may be prevented from launching.
- A return value of `true` indicates the `Future` cancellation request succeeded under the implementation's semantics; it does not prove external side effects were undone.
- Once a `Future` is marked cancelled, subsequent `get()` calls throw `CancellationException`.
- If the task already completed before cancellation, the cancellation request may have no effect.

Key takeaway: `cancellationAccepted` is not a **"work undone"** flag.

### 6.2. Thread Interruption Is Cooperative, Not Safe Preemptive Force

Java uses **interruption** to ask a thread to notice an interrupt request. Certain waiting operations such as `Thread.sleep`, `Object.wait`, and `CountDownLatch.await` respond with `InterruptedException`. CPU-bound loops must actively check interrupt status or use an appropriate cancellation mechanism.

~~~java
public long sumUntilCancelled(long[] values)
        throws InterruptedException {
    long sum = 0;
    for (int index = 0; index < values.length; index++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Calculation interrupted");
        }
        sum = Math.addExact(sum, values[index]);
    }
    return sum;
}
~~~

This example periodically checks interrupt status in a loop. It can stop before finishing computation if an interrupt request is detected. **Never arbitrarily stop a task mid-way through irreversible changes** without a design for handling intermediate states.

### 6.3. Do Not Swallow `InterruptedException`

~~~java
try {
    blockingOperation();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Operation interrupted", interrupted);
}
~~~

Here `blockingOperation` is an illustrative method that may throw `InterruptedException`. If `InterruptedException` cannot be propagated upward due to the method contract, **restoring the interrupt flag** gives higher layers a chance to recognize the interrupt request. If the method can declare `throws InterruptedException`, it is usually better to propagate it so the caller decides how to respond.

Catching `InterruptedException` and ignoring it—continuing as if nothing happened—can prevent `cancel(true)` from achieving its goal and keep resources held.

### 6.4. Cancelling `CompletableFuture` Does Not Mean Interrupting the Worker

~~~java
CompletableFuture<StockSnapshot> future =
        CompletableFuture.supplyAsync(
                () -> blockingLoad("SKU-42"), executor);

future.cancel(true);
~~~

For `CompletableFuture`, the `mayInterruptIfRunning` parameter of `cancel` does not control interrupting background tasks the way certain `ExecutorService`-managed `Future`s do. `cancel(true)` completes the `Future` in a cancelled state, yet does not guarantee the running task inside `supplyAsync` is interrupted.

If real background execution cancellation is required, the design may have to manage a `Future` for the underlying task, a cooperatively checked **cancellation token**, or I/O APIs with dedicated cancellation support. Clearly document **cancelling the result** versus **cancelling execution**.

## 7. Defining States and Outcomes on Cancellation

For pure in-memory computations without side effects yet, cancellation is fairly simple: stop computing and discard the result.

For work that has already called external systems, cancellation can arrive too late. Example:

~~~text
T0: Create payment request
T1: Send charge command to payment gateway
T2: Client times out or clicks "Cancel"
T3: Payment gateway returns success
T4: Server records and reconciles the charge
~~~

If the client cancels at T2, one cannot infer the charge did not occur. The API should provide appropriate status or reconciliation mechanisms, rather than returning a false conclusion like **"cancelled, so not charged."**

| Task Type | What Can Cancellation Mean? | What Needs Clarifying |
| --- | --- | --- |
| Pure quote calculation | Stop computing and discard result | No prior side effects |
| Reading network data | Stop waiting for result; may request closing connection | Can the connection stop; is it released back to pool? |
| Generating report | Stop writing and clean up temp file | Should a partial report be kept to resume? |
| Sending email | Stop before sending if still in time | Once provider accepted it, cannot "recall" by assumption |
| Payment | Request void or refund via separate workflow | Unknown outcomes require reconciliation, not guessing |
| Batch job | Stop accepting new items at safe points | Already-committed items remain per contract |

A cancellation contract can state explicitly: **"The system stops accepting new work once a cancellation request is seen; already-committed items do not auto-rollback; items not yet started will not run."** That is a more realistic guarantee than a vague claim like **"cancel stops everything immediately."**

## 8. Side Effects, Retries, and Idempotency

**Retries** often follow timeouts or network errors. Yet the same request may have succeeded at the target system, with only the response lost.

~~~text
Client              Server              Payment Gateway
  | -- pay(key=A) --> | -- charge(A) ----> |
  |                   | <--- success ----- |
  |     (connection lost before response)  |
  | -- pay(key=A) --> |                     |
~~~

If the server treats the second call as a new charge command, there is a risk of double charging. The API must define **retry semantics** and, when appropriate, use a stable **idempotency key** for a single business intent.

Contract example:

- The same **idempotency key** and same request content correspond to at most one payment transaction within the system's guarantee scope.
- Duplicate-key requests may receive the persisted result or an in-progress status.
- Reusing the same key for a different request must be rejected or resolved by clear rules.
- Checking and recording the key must protect against concurrent requests, e.g., via unique constraints, transactions, or atomic updates.
- Clearly state the scope and retention lifetime of the key; do not implicitly promise eternal protection.

Cancelling at the `Future` level does not replace business-layer idempotency. A `Future` already marked cancelled can still represent an external operation that executed.

## 9. Resource Cleanup and Task Lifecycle

When a call is interrupted or cancelled, **releasing resources** can be just as important as returning a result.

### 9.1. Resources Owned by the Task

~~~java
public byte[] readFile(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return input.readAllBytes();
    }
}
~~~

This example uses Java's **Path**, **Files**, **InputStream**, and **IOException** types, assuming the file is small enough to read into memory. **Try-with-resources** ensures an attempt to close the stream whether the method exits normally or via exception.

If an async task opens a stream, usually **that task should own and close the stream**. Do not open a stream in the initial call and close it immediately after submitting while the worker still needs to read.

### 9.2. A Cancelled Task Must Not Leak Permits or Locks

~~~java
Semaphore permits = new Semaphore(4);

public void processOne() throws InterruptedException {
    permits.acquire();
    try {
        performInterruptibleWork();
    } finally {
        permits.release();
    }
}
~~~

This example uses **Semaphore**, with `performInterruptibleWork` as an illustrative method. If interrupted **before `acquire` succeeds**, the `try` block has not started and `release` must not be called. Once a permit is acquired, `finally` returns the permit even if the task is interrupted mid-processing.

With **Lock**, the same rule applies: `unlock` only when actually holding the lock. With databases, distinguish **transaction rollback** from **closing/returning a connection**; a cancellation request does not automatically provide rollback for side effects outside the transaction.

### 9.3. Executor Ownership

An API receiving an external **ExecutorService** generally **must not shut down that executor** when a call or a `Future` finishes. The executor may serve multiple components. Conversely, a component that **creates** its own executor must define shutdown, awaiting termination, and handling unfinished work at lifecycle close.

Timeouts, cancellations, and shutdowns can happen concurrently. The contract must state what happens to queued tasks, running tasks, and completed tasks.

## 10. States and Exceptions in a Future

For a typical **Future**, you can picture the scenarios:

~~~text
SUBMITTED ----> RUNNING ----> COMPLETED
    |              |               |
    |              |               +-- get() returns result
    |              |
    |              +-----------> FAILED
    |                                |
    |                                +-- get() throws ExecutionException
    |
    +--------------------------> CANCELLED
                  (cancellation can also be requested while RUNNING)
                                     |
                                     +-- get() throws CancellationException
~~~

The diagram illustrates **observable states of the Future**, not a complete state machine of all underlying work. Once a `Future` is **CANCELLED**, the background task may still be cleaning up or continuing to run if unable to respond to the cancel request.

For **CompletableFuture**:

- **get()** typically wraps completion failures in **ExecutionException**; `get()` can be interrupted.
- **join()** does not require declaring checked exceptions, typically propagating failures as **CompletionException** or **CancellationException**.
- Callbacks may execute on the thread completing the `Future` or the registering thread in some situations; never guess which thread executes non-`Async` callbacks.
- **thenApplyAsync** and **thenAcceptAsync** can accept an explicit executor; choosing the executor and shared-state access scope is part of the design.

When callbacks modify UI, shared data, or call other APIs, define clearly where callbacks run, interaction ordering, and error handling. Do not rely solely on the `Async` suffix to conclude the code cannot suffer race conditions.

## 11. Testing Blocking, Timeout, and Cancellation Contracts

Tests that verify only the happy path do not show how an API handles hard timing scenarios. Cases must actively coordinate timing.

### 11.1. Timeout on `get` Does Not Automatically Cancel the Future

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class FutureTimeoutTest {
    @Test
    void waitingTimeoutDoesNotCancelTheTask() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch allowFinish = new CountDownLatch(1);

        try {
            Future<String> future = executor.submit(() -> {
                allowFinish.await();
                return "done";
            });

            assertThrows(TimeoutException.class,
                    () -> future.get(30, TimeUnit.MILLISECONDS));
            assertFalse(future.isCancelled());

            allowFinish.countDown();
            assertEquals("done", future.get(2, TimeUnit.SECONDS));
        } finally {
            allowFinish.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

This example uses **CountDownLatch** instead of relying on `Thread.sleep` to control when the task is allowed to complete. The test proves only the behavior of `Future.get(timeout)`; it does not verify timeouts of an HTTP library or database.

### 11.2. Cancel Can Interrupt a Cooperative Task

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FutureCancellationTest {
    @Test
    void cancellationInterruptsAnInterruptibleWait() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);

        try {
            Future<String> future = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unexpected";
                } finally {
                    finished.countDown();
                }
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            assertTrue(future.cancel(true));
            assertThrows(CancellationException.class, future::get);
            assertTrue(finished.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

In this example, the task waits at `CountDownLatch.await()`, an operation capable of responding to interruption. Hence `cancel(true)` can interrupt it and drive it into `finally`. This test result **cannot be generalized** into a guarantee that every network client, JDBC driver, or computation not checking interrupts will always stop promptly.

### 11.3. Required Test Matrix

| Scenario | What Should Be Verified |
| --- | --- |
| Invalid input | Synchronous failure or failure inside Future per contract? |
| Executor rejects task | Does API throw immediately, return failed Future, or apply another policy? |
| Task succeeds | Right result and success condition truly reached? |
| Task fails | Caller receives root cause; resources cleaned up properly? |
| `get(timeout)` expires | Caller stops waiting; underlying task status properly understood? |
| Cancelled before starting | Side effects did not occur per specific guarantee? |
| Cancelled while running | Cooperative task stops at safe point; resources released? |
| Cancel and completion race | Observed outcome matches published rules? |
| Cancelled after side effect | Does not falsely report that side effect never happened? |
| Client retries after timeout | Does not duplicate side effects if contract requires idempotency? |
| Executor shutdown | Queued and running tasks handled per policy? |

Tests can verify specific schedules. For concurrency issues, combine coordination tests, contention-point analysis, resource limits, and operational observability rather than believing a single green run eliminates all race conditions.

## 12. API Contract Documentation Template

For a real asynchronous API, you can document the contract using a concise table right beside the signature:

| Item | Illustrative Contract of `loadAsync` |
| --- | --- |
| Input | `sku` must be non-null and non-blank; validated immediately upon call |
| Initiation | Submits task to injected executor; may be rejected immediately |
| Normal completion | Future holds valid `StockSnapshot` once `gateway.fetch` returns |
| Errors | Errors during task execution observed on `get`; root cause accessible via `getCause` |
| Waiting | `get()` may block; `get(timeout)` limits caller wait time only |
| Cancellation | `cancel(true)` sends cancel/interrupt request per executor and gateway capability; does not guarantee immediate I/O stop |
| Side effects | API is designed to read inventory; does not promise external systems perform no logging or observational work |
| Resources | Executor managed by creator/owner; gateway closes its own resources per read |
| Ordering | Two `loadAsync` calls are not guaranteed to complete in submission order |

A brief yet accurate description is usually more useful than vague phrases like **"fully async,"** **"cancels immediately,"** or **"timeout rolls back."**

When writing Javadoc, address what matters directly to callers. Example:

~~~java
/**
 * Submits a stock read to the injected executor.
 *
 * <p>Validates sku before submission and may throw
 * IllegalArgumentException or RejectedExecutionException immediately.
 *
 * <p>The returned Future completes with the stock snapshot or a failure.
 * Calling get(timeout, unit) limits caller waiting only.
 * Cancellation is best-effort and depends on the gateway's
 * interruption support; it does not guarantee network work has stopped.
 *
 * <p>This class does not own or shut down the injected executor.
 */
public Future<StockSnapshot> loadAsync(String sku);
~~~

The snippet above is a **signature and contract doc template**, not a method declaration with a body inside a concrete class. When placed in real Java code, put it in the interface or declaration matching the implementation.

## 13. Common Misconceptions

**"Having a Future means non-blocking."** A Future is merely a representation of a result that may appear in the future. Calling `get()` right away can still block; background tasks may also use blocking I/O.

**"An async method cannot throw immediately."** Input validation and task submission can fail synchronously. Errors arising in the worker typically arrive later through the Future.

**"TimeoutException means the task stopped."** With `Future.get(timeout)`, only waiting expired. The task may still be running and creating side effects.

**"cancel(true) guarantees no side effects."** Cancellation does not rewind already-committed operations or requests already accepted by other systems.

**"Cancelling CompletableFuture interrupts supplyAsync."** Cancelling a `CompletableFuture` does not by default control workers like a directly submitted `FutureTask`. A separate execution-cancellation mechanism is needed if business rules require it.

**"Catching InterruptedException and ignoring it is safe."** Swallowing the interrupt signal causes the task to keep running unintentionally; usually it must propagate or restore interrupt state per contract.

**"Callbacks always run on the calling thread or background thread."** The thread running callbacks depends on how the Future completed and the callback method; specify an executor explicitly when it matters.

**"Payment was cancelled so money definitely wasn't charged."** Client-side Future state does not determine the payment gateway's outcome. Idempotency and reconciliation for unknown outcomes are required.

## 14. Practice Scenario

An invoice-creation API uses the following flow:

~~~text
1. Client calls POST /invoices
2. Server submits invoice creation task and returns jobId
3. Worker writes invoice to DB
4. Worker sends issuance request to external system
5. Worker updates status to SUCCEEDED
~~~

The client sets a 2-second timeout and has a **Cancel** button. At second 2, the client has no result yet, so it sends a cancel command and later retries POST with the same data. However, the worker may already have written the invoice at step 3 and the external system may already have received the command at step 4.

Answer the following:

1. Returning `jobId` from POST means the system has committed to which business outcome, and what remains unguaranteed?
2. If the client times out, is there sufficient basis to conclude the invoice was not created?
3. Should the cancel command be understood as a **stop request** or as an **all-or-nothing rollback guarantee**?
4. How should the **idempotency key** and job statuses be designed so retries do not create a second invoice?
5. Which points can suffer partial updates, and where are transactions, outboxes, or reconciliation needed?
6. When the worker is interrupted, which resources must be released, and which side effects cannot simply be undone?

**Comparison hints:** `jobId` may only confirm request receipt. A client timeout does not prove the DB or issuance system did not process it. Cancel commands need distinct semantics for pre-commit vs. post-commit states; when outcomes are unknown, the API should return a pending or reconciliation-needed status rather than concluding failure. Use a stable idempotency key, storage constraints preventing duplicates, explicit statuses, and reliable messaging per architecture. The worker must clean up connections/resources on error paths, yet closing a thread cannot be treated as undoing an already-issued invoice.

## 15. Key Takeaways

- **Synchronous**, **blocking**, **asynchronous**, and **non-blocking** describe different dimensions; state accurately what the API actually guarantees.
- **Returning a Future** may only indicate work was submitted; `get()` can block, and `get(timeout)` does not auto-cancel the work.
- **Cancellation** may only mark the result or ask a task to stop cooperatively; it does not implicitly undo already-occurred side effects.
- **Interruption, resource management, deadlines, idempotency, and reconciliation** are necessary complementary mechanisms depending on task type.
- A **clear API contract** must state when completion occurs, where errors surface, when cancellation takes effect, and whether callers can safely retry.
