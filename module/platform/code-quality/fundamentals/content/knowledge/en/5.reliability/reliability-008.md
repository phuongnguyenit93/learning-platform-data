# Operation Cancellation and Graceful Shutdown

> **Chapter:** Reliability  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understand the attributes that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cancellation request**, **task actually stopped**, **timeout**, and **graceful service shutdown**.
2. Design Java tasks capable of observing cancellation signals, stopping at safe points, and releasing resources.
3. Use `Thread.interrupt()`, `InterruptedException`, `Future.cancel(...)`, and `ExecutorService` within their real-world limits.
4. Decide how to handle in-progress work, transactions, queue messages, and external side effects upon cancellation.
5. Establish a time-bounded, observable shutdown procedure with tests covering race conditions.

## 1. Why Are Cancellation and Graceful Shutdown Part of Reliability?

A reliable program must complete valid requests accurately; it must also **stop cleanly when a request is no longer needed or the environment is shutting down**. If a user-canceled operation keeps consuming resources, the system slows down or causes unwanted side effects. If a service terminates mid-write, mid-payment, or mid-queue-processing, it can leave partial state or lose work.

Real-world examples:

- A user cancels a long report export: the system must decide whether file generation stops, where temp files are cleaned up, and what final status gets recorded.
- An HTTP request expires: avoid continuing expensive downstream calls when nobody awaits the result, yet avoid treating a timeout as proof work stopped.
- A container receives a stop signal during deployment: stop accepting new work, finish or hand off in-flight work, and only then close resources.
- A worker is executing a payment command: you cannot assume interrupting the thread undoes a request already sent externally.

**Safe cancellation** is a contract between caller and executor: a cancellation request is propagated, the task observes the signal, chooses a safe stopping point, cleans up, and publishes a final outcome. **Graceful shutdown** is the process of stopping new intake, draining in-flight work within a time limit, and releasing resources before the process exits.

### Distinguishing easily confused states

| State / event | Meaning | What cannot yet be concluded |
| --- | --- | --- |
| **Cancel requested** | Signal sent requesting cancellation | Task has stopped or side effects were undone |
| **Cancelled** | Per system contract, task ended via the cancellation path | All prior actions were rolled back |
| **Timed out** | Waiter exceeded wait limit or deadline | Downstream work has definitely halted |
| **Failed** | Task hit an error during execution | Whether the error came from cancellation or an independent cause |
| **Completed** | Task finished per success criteria | Caller is still waiting or received the result |
| **Shutdown requested** | Service was asked to stop | All tasks, connections, and threads have finished |

Calling `cancel()` and getting `true` typically reflects only **the API's cancellation state**, not a guarantee that every line of task code has stopped executing. Designers must separate **reported state** from **the actual state of external actions**.

## 2. Building an Explicit Cancellation Contract

Before implementing, agree on:

1. **Who may request cancellation?** Task creator, admin, HTTP client, scheduler, or monitoring system?
2. **What gets canceled?** One attempt, one logical task, an entire batch, child tasks, or the whole service?
3. **Where does cancellation take effect?** Before starting, between records, while waiting on I/O, or after recording a transaction?
4. **What outcome counts as success?** Stop execution, roll back uncommitted changes, compensate side effects, or simply halt remaining steps?
5. **What signal does the caller receive?** Cancellation accepted, canceling, canceled, completed, or cancellation no longer possible?
6. **Who manages resources and partial work?** Owners of thread pools, connections, temp files, messages, or payment commands?

A conceptual state model might be:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: start
    QUEUED --> CANCELLED: cancel before running
    RUNNING --> COMPLETED: complete
    RUNNING --> FAILED: error
    RUNNING --> CANCELLING: cancel requested
    CANCELLING --> CANCELLED: stopped at safe point
    CANCELLING --> COMPLETED: completion won the race
    CANCELLING --> FAILED: error before finishing
~~~

This is a **design model**, not an automatic state machine provided by Java. Cancellation can race with completion; the system needs atomic state transitions (such as compare-and-set or conditional database updates) to prevent two conflicting final outcomes. Once irreversible side effects have occurred, clearly document the limits of the `CANCELLED` state.

**Idempotency of cancellation requests:** sending a second cancellation request must not trigger unexpected side effects. Return the current state rather than trying to restart a cancellation flow.

## 3. Cooperative Cancellation in Java: Interrupt Is a Signal, Not Force

Java primarily uses **cooperative cancellation**: one side sends a signal, and the running side checks the signal and chooses when to exit. `Thread.interrupt()` sets the thread's interrupt flag. It does not guarantee immediate termination, automatically close all resources, or roll back transactions.

Some blocking operations such as `Thread.sleep()`, `Object.wait()`, or `BlockingQueue.take()` react to interrupts by throwing `InterruptedException`. Many library calls, CPU loops, and external I/O operations **do not stop automatically** simply because a thread is interrupted; verify API behavior and configure appropriate timeouts.

### 3.1. Checking the interrupt flag at safe points

Example of a task processing records sequentially with an application-defined `processOne`:

~~~java
import java.util.List;

interface RecordHandler {
    void processOne(String id) throws InterruptedException;
}

static int processBatch(
        List<String> recordIds,
        RecordHandler handler
) throws InterruptedException {
    int processed = 0;

    for (String id : recordIds) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Batch cancellation requested");
        }

        handler.processOne(id); // Must have its own timeout/interrupt policy.
        processed++;
    }

    return processed;
}
~~~

The task checks the flag **before starting the next record**. This stopping point makes sense when records are processed independently. If each record runs a multi-step transaction, stop at safe transaction boundaries rather than aborting halfway through partial writes.

`Thread.currentThread().isInterrupted()` **only reads the flag** without clearing it. By contrast, the static method `Thread.interrupted()` reads **and clears** the current thread's interrupt status. Accidentally clearing the flag can hide cancellation from outer layers.

### 3.2. Handling `InterruptedException`

When a blocking call throws `InterruptedException`, the interrupt flag has normally been cleared by that call. Two reasonable paths exist:

**If the current API permits, propagate the exception** so the task owner decides:

~~~java
static String waitForResult(
        java.util.concurrent.BlockingQueue<String> queue
) throws InterruptedException {
    return queue.take();
}
~~~

**If you must catch and exit here, restore the interrupt flag** so upper layers still observe the signal:

~~~java
static void runWorker(
        java.util.concurrent.BlockingQueue<String> queue
) {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            String item = queue.take();
            handle(item); // Business logic implemented by application.
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerResources(); // Clean up worker-owned resources.
    }
}
~~~

`handle` and `releaseWorkerResources` are illustrative extension points. In real systems, determine who owns an item pulled from the queue and what happens if cancellation hits mid-`handle(item)`.

**Common anti-pattern:**

~~~java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Wrong: swallows the signal and keeps working indefinitely.
}
~~~

Never use `Thread.stop()` to force termination, as abrupt stops can corrupt state invariants and resources. Nor should you turn `InterruptedException` into an ordinary business error and retry endlessly.

### 3.3. Canceling CPU work and long blocking calls

For long computation loops, check the signal periodically or per sufficiently small unit of work. For database queries, HTTP calls, and I/O, use library-supported timeouts, API cancellation hooks, or resource closure per library contract.

A call to `Future.cancel(true)` may send an interrupt, yet **does not prove** sockets, queries, or external service requests stopped. When a library ignores interrupts, cancellation may be delayed until the call returns or times out.

Avoid checking interrupt status inside every tiny addition if doing so adds noticeable overhead; pick **checkpoints with acceptable cancellation latency** dictated by system requirements.

## 4. `Future`, `CompletableFuture`, and Limits of Cancellation Calls

`ExecutorService.submit(...)` returns a `Future` so callers can track outcomes:

~~~java
import java.util.concurrent.*;

ExecutorService pool = Executors.newSingleThreadExecutor();
Future<Integer> future = pool.submit(() -> {
    int processed = 0;
    for (int i = 0; i < 1_000; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Cancelled");
        }
        // Assume each computation step can stop before the next side effect.
        processed++;
    }
    return processed;
});

// Later after submission, when the result is no longer needed:
boolean requestAccepted = future.cancel(true);
~~~

Note that this snippet only illustrates submitting a request; in real apps, **the pool owner must shut down the pool** following the steps below.

- `future.cancel(true)` attempts to transition the `Future` to canceled and, if running on a managed thread, **requests an interrupt** on that thread. Whether the task cooperates depends on its implementation.
- `future.cancel(false)` does not interrupt a running thread; it can still mark the `Future` canceled depending on whether execution started/finished and implementation details.
- `future.get()` on a canceled `Future` throws `CancellationException`; `isCancelled()` is no proof that side effects halted.
- If the task finished before cancellation, `cancel(...)` may return `false`: completion and cancellation have a **timing race**.
- A running task may already have sent commands over the network before seeing the interrupt. Never use `cancel(true)`'s return value to decide to automatically re-charge a payment.

For `CompletableFuture`, `cancel(boolean mayInterruptIfRunning)` primarily completes the future exceptionally as canceled. **The `mayInterruptIfRunning` flag does not interrupt the underlying task** under `CompletableFuture`'s contract. To actually cancel work, retain task ownership, propagate cancellation tokens/signals, or use the underlying executor/operation APIs.

### Timing out does not mean canceling work

~~~java
try {
    Integer result = future.get(2, TimeUnit.SECONDS);
    use(result);
} catch (TimeoutException timeout) {
    future.cancel(true); // Explicit cancellation request, still no guarantee of stopping.
}
~~~

`get(timeout, unit)` only bounds **how long the caller waits**. Once expired, the task may still be running. Similarly, `CompletableFuture.orTimeout(...)` and `completeOnTimeout(...)` govern how the future completes on timeout; they do not automatically halt underlying computation or I/O.

Distinguish **per-dependency timeout** from **overall request deadline**. If total budget has 800 ms left, the next call must not use a 5-second timeout just because it is the default. When passing deadlines to other services, align on representation and account for clock skew; when measuring remaining time within a single process, monotonic elapsed timers are appropriate.

## 5. Cleaning Up Resources and Preserving Data Invariants

During cancellation or shutdown, exiting loops is not enough. The task must also release **resources it owns**:

- Close files, streams, sockets, database sessions, and temporary resources.
- Roll back uncommitted transactions if the system or transaction layer supports rollback.
- Stop timers or child tasks belonging to the same lifecycle.
- Record final state and diagnostics per contract without exposing sensitive data.
- Requeue or record unfinished work so it can resume later.

For `AutoCloseable` resources, use `try-with-resources`:

~~~java
static void importFile(java.nio.file.Path path)
        throws java.io.IOException, InterruptedException {
    try (java.io.BufferedReader reader =
                 java.nio.file.Files.newBufferedReader(path)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Import cancelled");
            }
            validateAndWrite(line); // Illustrative only: commit boundaries must be defined.
        }
    } // Reader closes on completion, error, or interruption.
}
~~~

`validateAndWrite` represents application-defined logic. `try-with-resources` alone provides no rollback guarantee: if some rows already committed to the database before interruption, those rows remain.

**Distinguish local resources from external side effects:** closing a temp file differs from undoing a sent email, debited funds, or an event confirmed by an external system. When rollback is impossible, you may need a **compensation step**, such as creating a refund per business workflow. Compensation steps can also fail and require tracing, valid retries, or manual intervention.

### Commit boundaries determine cancellability

Suppose an order goes through three steps:

~~~text
1. Check eligibility -> 2. Save status -> 3. Call payment gateway
                                           ^
                             Side effects may already have occurred
~~~

If cancellation arrives between steps 2 and 3, do not blindly set `CANCELLED` while skipping state synchronization. If it arrives after the payment gateway received the command, **you cannot deduce the transaction never occurred** just because the app's HTTP call timed out. Reconcile status via transaction ID / idempotency key, and transition states according to real outcomes.

For long workflows, break work into steps **with explicit checkpoints**, persist progress durably at appropriate points, and decide consistently: finish, resume, compensate, or await reconciliation. Never treat thread interrupts as a form of transaction rollback.

## 6. Graceful Service Shutdown

When an application must stop, the goal is shutting down in **ownership and dependency order** across components. Typical sequence:

~~~mermaid
flowchart TD
    A["Receive shutdown signal"] --> B["Report unready for new work"]
    B --> C["Stop accepting new requests/jobs"]
    C --> D["Wait for in-flight requests/jobs within budget"]
    D --> E{"All finished?"}
    E -->|Yes| F["Close resources in dependency order"]
    E -->|No| G["Request cancel, hand off/retry unfinished work"]
    G --> F
    F --> H["Record status and exit process"]
~~~

Exact order depends on the application. For example: **never close the database before running workers finish steps that need the database**. Likewise, if request handlers still call internal services, do not shut down those services immediately on receiving the signal.

A standard procedure includes:

1. **Stop intake:** block new incoming work; update readiness so orchestrators stop routing traffic while accounting for propagation delays and already-accepted requests.
2. **Drain:** give running tasks time to finish naturally; for long jobs, stop or hand off at checkpoints.
3. **Escalate:** once budget expires, send cooperative cancellation signals and persist unfinished work. Some tasks cannot stop safely mid-flight and need dedicated policies.
4. **Close resources:** shut down executors, connections, consumers, schedulers, files, and telemetry in dependency order.
5. **Observe outcomes:** log/emit metrics on completed, partial, and canceled tasks, drain duration, stop cause, and handoff status.

**Readiness** and **liveness** are not the same. Readiness indicates whether a process should receive new traffic; during draining the process remains alive and legitimately finishing accepted work. Never configure probes that kill the process before it gets time to drain.

### 6.1. Time-bounded `ExecutorService` shutdown

Example pool-shutdown helper in Java:

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown(); // Reject new tasks; let accepted tasks continue.
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            // Unstarted tasks are returned; running tasks are only
            // requested to interrupt, with no guarantee they stopped.
            List<Runnable> neverStarted = executor.shutdownNow();
            reportUnstartedTasks(neverStarted); // Application-defined.

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                reportStillRunning(); // Record and trigger operational handling.
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

`reportUnstartedTasks` and `reportStillRunning` are hooks the application must implement. This snippet illustrates shutdown ordering, **not a complete work-handoff mechanism**.

- `shutdown()` rejects new tasks while letting submitted tasks continue.
- `awaitTermination(...)` waits up to a limit; returning `false` means the executor has not fully terminated.
- `shutdownNow()` attempts to interrupt running tasks and returns queued unstarted tasks; it cannot force uncooperative tasks to stop.
- If the thread performing shutdown is interrupted, respond to the signal and **restore the interrupt flag** after invoking necessary stop calls.
- Submitted tasks not yet started **are not automatically requeued** just because `shutdownNow()` returns a `List<Runnable>`. Owners need durable mechanisms to avoid losing work.

In real applications, **total wait time** must also fit inside the shutdown grace period granted by the deployment environment. Application drain time must be short enough to leave room for closing resources, flushing logs, and running fallback steps. Never assume every shutdown hook always runs—for instance, during forced kills, power loss, or expired grace periods.

### 6.2. Shutdown signals, hooks, and lifecycle ownership

On the JVM, register shutdown hooks or use lifecycle callbacks from your framework. Hooks should coordinate ordered, time-bounded shutdown without waiting forever or depending on components that are themselves closing. OS/container runtimes enforce strict termination budgets; once expired, processes can be forcibly killed.

Owners of thread pools, HTTP clients, database pools, or schedulers must **be explicitly defined**. If individual tasks shut down a shared executor, other tasks will fail unexpectedly. Conversely, if nobody owns closing it, the process may hang with live threads or leaked connections.

## 7. Cancellation in Distributed Systems and Queues

In multi-service systems, canceling a client HTTP request **does not automatically** cancel database queries or jobs already pushed to a message queue. Cancellation signals must be propagated across components whose contracts support them.

| Scenario | Common misconception | What must be designed |
| --- | --- | --- |
| Client disconnects | Backend definitely stopped | Server detects disconnect and propagates signals while still preserving data invariants |
| API returns timeout | Background task definitely failed | Real state must be queried; limit retries that duplicate side effects |
| Message consumer stops | Received messages won't be lost | Acknowledge only at durable processing boundaries; understand redelivery semantics |
| Task is retried | Work runs only once | Design idempotency/deduplication matched to side effects |
| Worker stops mid-batch | Whole batch automatically rolls back | Use checkpoints recording completed work and remaining items |
| Cancel signal sent to downstream service | Every service stops instantly | Propagate deadlines/cancellation, timeout policies, and outcome verification |

### 7.1. Queue consumer example

Suppose a worker consumes messages from a broker:

~~~text
Receive message
    |
    v
Check duplicates / idempotency
    |
    v
Execute business logic and persist progress durably
    |
    v
Acknowledge message
~~~

If the worker is canceled **before finishing**, withholding acknowledgement lets the broker redeliver depending on broker semantics and consumer config. If business logic committed yet acknowledgement failed, the broker **may redeliver** the message: thus deduplication (e.g., idempotency keys or durable processed state) is essential.

Never treat `cancel()` as proof a message returned to the queue; use broker APIs and verify ack/nack, lease, or visibility-timeout mechanics. Guarantees like at-most-once, at-least-once, and exactly-once are also scope-dependent; never equate "broker-level exactly-once" with "every external side effect runs only once."

### 7.2. Cancellation in multi-step transactions

Some actions can be canceled **before the commit point**, whereas afterward a different business action is needed—such as refunding, canceling shipment, or creating adjustment entries. For payments, design durable state and reconciliation rather than returning `CANCELLED` misleadingly implying no funds were taken.

When completion and cancellation arrive simultaneously, place final-state resolution at **a concurrency-controlled source of truth**, not merely log timestamps or response ordering across threads.

## 8. Observability Needed During Cancellation and Shutdown

Shutdown bugs are often hard to reproduce because they appear only during deployments or disconnects. Structured logs and metrics distinguish causes:

| Signal | What to investigate |
| --- | --- |
| `active_tasks` does not drop during drain | Blocking tasks ignoring cancellation, oversized timeouts, or deadlocks |
| `cancel_requested` rises while `cancel_completed` stays flat | Signal not reaching execution, uncooperative tasks, or final state never finalized |
| `shutdown_duration` hits the limit | Budget too short, long-running jobs, or wrong resource close order |
| Message redeliveries spike after deploy | Tasks interrupted before ack, missing checkpoints, or duplicate retries |
| "Executor rejected" errors during stop | Components still submitting work after pool shutdown began |
| Missing shutdown logs or locked files | Shutdown incomplete, resources not cleaned up, or process force-killed |

Attach **task type, stop reason, request/job ID, and lifecycle stage** to these signals where appropriate. Never log sensitive data, tokens, or full payloads just for investigation.

Maintainers must clearly distinguish **canceling** from **canceled**, as that determines whether it is safe to retry, display completion, or release resources.

## 9. Testing Cancellation Without Relying on Timing Luck

Cancellation is concurrent behavior, so tests relying on `Thread.sleep(...)` and guessing when a task started easily flake. Instead, synchronize using `CountDownLatch`, `Future`, and explicit wait bounds.

### 9.1. Verifying a waiting task responds to interruption

This JUnit 5 example proves **the task actually exits**, rather than only checking `Future.isCancelled()`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.concurrent.*;

class CancellationTest {
    @Test
    void cancelInterruptsBlockingWorker() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        CountDownLatch neverReleased = new CountDownLatch(1);

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    neverReleased.await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    finished.countDown();
                }
            });

            assertTrue(started.await(5, TimeUnit.SECONDS));
            assertTrue(future.cancel(true));
            assertTrue(finished.await(5, TimeUnit.SECONDS));
            assertTrue(future.isCancelled());
            assertThrows(CancellationException.class, future::get);
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

This snippet only verifies an interruptible wait; it **does not prove** cancellation of database queries or external calls. Real test suites must cover actual workloads and the cancellation mechanisms of the libraries used.

### 9.2. Cases to include in the test suite

| Scenario | What to verify |
| --- | --- |
| Cancel before task starts | Task performs no side effects; final state stays consistent |
| Cancel while waiting on interruptible operation | Task responds, cleans up resources, never swallows `InterruptedException` |
| Cancel while executing a step with side effects | No corrupt partial state; checkpoints/compensation applied as needed |
| Cancel and completion happen nearly simultaneously | Single valid final state; no lost results or overwrites |
| Two consecutive cancel requests | No dangerous repeated actions |
| Result wait times out | Distinguishes caller timeout from actual worker state |
| Cancel when dependency is unresponsive | Timeout enforced; resources released or isolated per contract |
| Shutdown while receiving new requests | Stops intake, rejects/redirects new work promptly |
| Shutdown with accepted/running tasks | Drains within budget and handles unfinished work explicitly |
| Shutdown interrupted or grace period exceeded | Fallback stop path and restart recovery exist |
| Message worker interrupted before/after commit | No lost messages, avoids duplicate side effects |
| Restart after mid-batch stop | Resumes from valid checkpoint without uncontrolled reprocessing |

Include key scenarios in **integration tests with real databases/brokers or realistic environments**. Unit tests cannot verify transaction or acknowledgement semantics when mocked away.

## 10. Relationship to Source Code Quality

In Code Quality Fundamentals, understandability and modifiability tie directly to safe cancellation:

- **Clear responsibilities:** readers know which component creates tasks, sends cancellation signals, decides final state, and closes resources.
- **Lifecycle-expressive APIs:** distinguish `requestCancellation()` from `awaitStopped()`; never name a method `stopImmediately()` if it only requests stopping.
- **Explicit side-effect boundaries:** committed steps, uncommitted steps, rollback targets, and compensation targets are clearly documented.
- **Distinct errors and states:** never collapse `TIMEOUT`, `CANCELLED`, and `FAILED` into one vague boolean flag.
- **Observability:** logs and metrics explain why shutdown timed out, where tasks stalled, or why work replayed.
- **Testable design:** workers can pause at checkpoints via latches or test doubles to verify cancellation deterministically without sleep timing.

Adding more threads, timeouts, or hooks does not automatically boost reliability. A simpler solution emerges when tasks have clear boundaries, consistent resource ownership, and verifiable shutdown states.

## 11. Common Misconceptions

- **"Calling `interrupt()` means the thread stopped."** Interrupt is a signal; running code and underlying libraries must cooperate.
- **"`cancel(true)` returned `true`, so all side effects were canceled."** `Future` state cannot substitute for checking real side effects.
- **"A timeout means the server never executed the command."** Caller timeouts can happen after the remote side already finished.
- **"Catching and ignoring `InterruptedException` keeps the program stable."** Swallowing interrupts can prevent tasks from ever stopping during service shutdown.
- **"Closing the executor finishes everything."** You must account for accepted, unstarted, running, and non-persisted tasks.
- **"`finally` always runs when the process is killed."** Under forced termination or power loss, in-process cleanup cannot be relied upon; design recovery.
- **"Retries alone guarantee zero data loss."** Retries can duplicate side effects without idempotency and checkpoints.
- **"If shutdown is slow, just set a huge grace period."** Identify uncooperative tasks, acceptable latency, and deployment-environment limits.

## 12. Self-Check

1. A user cancels a report export after the task already wrote part of the file. What should happen to the temp file, job status, and saved progress?
2. Distinguish `Thread.currentThread().isInterrupted()` from `Thread.interrupted()`. When should each be used?
3. Why is `Future.isCancelled()` insufficient to assert a payment command was never sent?
4. What happens when calling `Future.get(2, SECONDS)` and receiving `TimeoutException`? Does the task stop automatically?
5. Explain the sequence `shutdown()` → `awaitTermination()` → `shutdownNow()` and the limits of each step.
6. A consumer processes and commits a message yet stops before acknowledging it. On restart, what bug can occur, and what design reduces the risk?
7. When completion and cancellation events occur simultaneously, how should state be persisted to avoid conflicting final outcomes?
8. Describe a way to test an interrupt-responsive task without relying on `Thread.sleep` luck.
9. Why should readiness drop before stopping all workers while keeping liveness alive long enough for draining?
10. For a task combining a database write and an external API call, identify safe checkpoints and potential compensation actions.

## Key Takeaways

**Operation cancellation is a stateful cooperative protocol, not a command erasing history.** **Graceful shutdown** is the ability to stop accepting new work, resolve or hand off in-flight work, close resources, and report final state within time limits. Reliable code requires designing work ownership, cancellation signals, commit boundaries, retry/idempotency rules, and race-condition tests right from the start.
