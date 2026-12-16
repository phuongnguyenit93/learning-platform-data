# Channel Termination, Interruption Handling, and Resource Closure

## 1. Why Does Channel Lifecycle Matter?

In **DATAFLOW_PROGRAMMING**, data frequently flows across multiple asynchronous stages: sources emit records, operators transform them, subscribers consume them, and sinks persist results. A pipeline must not only know how to start and process data; it must also know how to terminate properly, react when a stage fails or is interrupted, and release opened resources.

Halting emission without waiting for consumers to process remaining items can lose buffered records. Shutting down an executor before a publisher emits its terminal signal can drop the final callback. Calling cancel without stopping ongoing I/O leaves requests consuming connections and CPU. Swallowing interrupts can prevent the application from shutting down.

A controlled shutdown process must coordinate:

- stopping acceptance of new work;
- signaling downstream that the stream completed or failed;
- allowing pending data to drain per policy;
- cancelling unnecessary subscriptions or tasks;
- waiting for stages to finish within a finite deadline;
- closing clients, files, sockets, publishers, and executors in the right order;
- preserving failure details and interrupted status for callers.

```mermaid
flowchart TD
    A["Running"] --> B["Stop accepting new input"]
    B --> C["Signal complete / error"]
    C --> D["Drain in-flight work"]
    D --> E["Commit or flush sink"]
    E --> F["Close owned resources"]
    F --> G["Shutdown executors"]
    G --> H["Terminated"]
    C --> X["Timeout / failure"]
    D --> X
    E --> X
    X --> Y["Cancel / interrupt / force shutdown"]
    Y --> F
```

This lesson belongs to the **Dataflow in Java** chapter of the **DATAFLOW_PROGRAMMING** module. This module covers implementing dataflows in Java, particularly with CompletableFuture and Reactive Streams. This lesson focuses on publisher/subscriber lifecycles, cancellation, interruption, graceful shutdown, and resource cleanup.

After this lesson, you will be able to:

- Distinguish complete, error, cancel, and interrupt.
- Use Java Flow API termination signals properly.
- Understand cancellation limits in publishers, Future, and CompletableFuture.
- Handle InterruptedException without losing the interrupt signal.
- Use try-with-resources and AutoCloseable to close resources.
- Shut down ExecutorService in two phases: graceful then forced.
- Design the shutdown sequence: stop source, drain pipeline, commit sink, and close dependencies.
- Test normal shutdown, failure, timeout, and interruption.

## 2. Data Channels in Java

Java has no single universal Channel type across all dataflow models. Depending on the API, a channel may be:

- **Flow.Publisher/Subscriber:** Reactive Streams model with demand and subscriptions.
- **BlockingQueue:** producer-consumer queue, typically paired with poison pills or termination flags.
- **CompletableFuture:** represents a single asynchronous task result, not a multi-element stream.
- **Socket, stream, or I/O channel:** connections and byte streams with dedicated lifecycles.
- **Application-defined abstraction:** custom Channel/Source/Sink interfaces.

In this lesson, the Flow API serves as the primary example for multi-element streams. The principles of stopping, draining, cancelling, and cleanup also apply to queues, executors, and I/O.

### 2.1. Basic Flow Lifecycle

A subscriber receives a subscription via onSubscribe, then requests element counts via request(n). The publisher emits items via onNext and finishes with one of two terminal signals:

- onComplete: publisher finished normally.
- onError(Throwable): publisher terminated due to an error.

A subscriber may call cancel() on the subscription to stop receiving further data. Cancel is a control signal from subscriber to publisher; it is not the same as a terminal callback sent by the publisher.

### 2.2. States to Distinguish

| State | Meaning | Typically initiated by |
|---|---|---|
| Active | Channel is receiving and emitting data | Runtime/source |
| Completed | Stream terminated normally | Publisher/source |
| Failed | Stream terminated due to an error | Publisher/operator |
| Cancelled | Subscriber no longer wants data | Subscriber/caller |
| Interrupted | Thread received an interruption signal | Thread owner/runtime |
| Closed | Resource has been closed | Resource owner |

Cancelled does not necessarily mean the publisher itself closed. One subscriber can cancel its own subscription while the publisher continues emitting to other subscribers. Interrupted is a thread state, not a standard terminal state of a Flow stream.

## 3. Terminal Signal Rules in Flow

For a given subscription, onComplete or onError is the terminal signal. After a terminal signal, the publisher must stop sending onNext to that subscription. A stream never finishes with both onComplete and onError; they are mutually exclusive outcomes.

General sequence:

```text
onSubscribe(subscription)
request(n)
onNext(item-1)
onNext(item-2)
...
onComplete()
```

Or on failure:

```text
onSubscribe(subscription)
request(n)
onNext(item-1)
onError(failure)
```

Subscribers must handle terminal signals logically once. Never place critical cleanup exclusively inside onComplete, because onError or cancellation may happen instead. Consolidate cleanup into an idempotent termination routine invoked from appropriate paths.

### 3.1. onComplete Does Not Mean All Resources Close Automatically

onComplete only indicates the publisher has finished emitting data to that subscriber. It does not automatically close application-owned database connections, HTTP clients, files, or executors. Each resource owner must define where closing occurs.

### 3.2. Terminal Callbacks May Run Asynchronously

With SubmissionPublisher, callback delivery is typically dispatched via an executor. Calling close() tells the publisher to complete normally, yet the onComplete callback may execute afterward. Shutting down the executor immediately can prevent the callback from running. Wait for subscribers to finish or use an await mechanism before stopping the executor the publisher depends on.

## 4. Normal Termination via close and onComplete

Once a source finishes emitting data, it must signal completion so downstream knows no more records are coming. With SubmissionPublisher, call close() to close the publisher normally. Already-submitted elements are still delivered per publisher rules, followed by onComplete if the subscription has not been cancelled.

Example:

```java
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>();

publisher.subscribe(subscriber);
publisher.submit("order-1");
publisher.submit("order-2");

// Source has no new data.
publisher.close();
```

Do not call close immediately after submitting if the source still has data to emit. Once closed, subsequent submit/offer calls are invalid and may throw IllegalStateException.

### 4.1. close vs. cancel

- close() is the publisher proactively ending the stream.
- cancel() is a subscriber requesting no further data on its subscription.
- closeExceptionally(error) is the publisher terminating the stream with an error.

If one subscriber loses interest, it cancels without forcing other subscribers to stop. When the source genuinely finishes, the publisher closes so remaining subscribers receive their terminal signal.

### 4.2. Drain Before Closing the Executor

Typical sequence:

1. Stop accepting new inputs.
2. Call close() on the publisher.
3. Wait for subscribers to process submitted items and receive onComplete.
4. Flush/commit sinks if the final callback performs those steps.
5. Shut down the executor running callbacks.

If waiting has a timeout, define an explicit policy: cancel subscribers, record undrained items, or transition to forced shutdown. Never wait indefinitely in a shutdown hook.

## 5. Error Termination via onError and closeExceptionally

When a publisher cannot proceed due to a failure, it must notify subscribers. With SubmissionPublisher, closeExceptionally(error) closes the publisher exceptionally. Active subscribers receive onError provided the executor can still run callbacks.

Example:

```java
try {
    publisher.submit(event);
} catch (RuntimeException failure) {
    publisher.closeExceptionally(failure);
}
```

In real systems, errors can occur in sources, operators, or sinks. Define which stages have authority to terminate the whole graph and which only cancel local work.

### 5.1. Preserve the Root Cause

Never replace the original error with a generic message like "pipeline stopped". Attach the original error as the cause of the terminating exception, alongside stage, event ID, checkpoint ID, or correlation ID for investigation.

If cleanup also fails, preserve both the primary processing failure and cleanup failure. In Java, try-with-resources supports suppressed exceptions when both body and close throw.

### 5.2. onError Does Not Roll Back Side Effects

If an operator already wrote to a database or called an external API prior to failing, onError does not undo that action. Use transactions, idempotency, outbox/inbox patterns, or reconciliation per sink semantics.

## 6. Cancelling Subscriptions and Stopping Intake

A subscriber calls subscription.cancel() when it no longer needs data, the caller cancels the request, or downstream cannot continue. The publisher should stop emitting further items on that subscription per protocol.

However, cancel is not a command that closes all application resources. Nor does it guarantee an active callback or external I/O stops immediately. Some items may already be emitted or in flight when cancellation takes effect.

### 6.1. Cancel Is Best-Effort at Asynchronous Boundaries

After cancelling:

- do not request additional demand;
- subscribers should safely skip or finish already-started callbacks;
- publishers may take time to observe cancellation;
- active HTTP/database requests need dedicated cancellation APIs if supported;
- subscriber-owned resources must still be closed per ownership rules.

### 6.2. Cancelling Multi-Stage Pipelines in Order

In a source → transform → sink graph, typically stop the source first so no new work enters. Allow downstream to drain already-admitted items; if deadlines expire or unrecoverable errors hit, cancel remaining subscriptions and tasks.

Do not cancel the sink before the source stops if the sink must finish writing acknowledged data. On critical failures or corrupted state, fail-fast and cancel the entire graph.

## 7. Interruption in Java

Interruption is a cooperative mechanism telling a thread it should stop or change state. It does not forcibly terminate the thread. Code must check and respond to interrupts at appropriate points.

Common blocking APIs that can throw InterruptedException:

- Thread.sleep();
- Object.wait();
- BlockingQueue.take()/put();
- CountDownLatch.await();
- Future.get();
- ExecutorService.awaitTermination().

### 7.1. InterruptedException Clears the Interrupt Flag

When a method throws InterruptedException, the thread's interrupt status is usually cleared. If the current method cannot handle stopping and must relay the signal upward, rethrow InterruptedException. If unable to rethrow, restore the flag via:

```java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Never catch InterruptedException and ignore it. Swallowing interrupts hides stop requests from callers and executors.

### 7.2. isInterrupted vs. Thread.interrupted

- Thread.currentThread().isInterrupted() reads interrupt status without clearing it.
- Thread.interrupted() reads the current thread's status and clears the flag.

Only call Thread.interrupted() when intentionally consuming/handling the interrupt signal. Misusing it inside a loop condition can erase the signal before cleanup or callers observe it.

### 7.3. Interruption Is Not a Business Exception

Interrupts typically represent cancellation or shutdown. Do not log them as ordinary system failures and retry indefinitely. When a worker is interrupted, stop current work, clean up, and return control to the executor.

## 8. Writing Interruptible Blocking Loops

A consumer reading from a BlockingQueue can use take(), handling InterruptedException:

```java
void consume(BlockingQueue<Event> queue) throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        Event event = queue.take();
        process(event);
    }
}
```

Because the method declares throws InterruptedException, the signal propagates to callers. Callers decide whether to terminate, log, or restore state.

Inside a Runnable unable to declare checked exceptions:

```java
Runnable consumer = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Event event = queue.take();
            process(event);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerLocalResources();
    }
};
```

The finally block should only close worker-owned resources. Never close shared clients or shared executors if the worker is not their owner.

### 8.1. Never Use Thread.stop

Thread.stop can terminate a thread at an arbitrary point, even mid-invariant or while holding locks. That corrupts state and causes unrecoverable bugs. Use interrupts, cancellation flags, timeouts, and cooperative shutdown protocols.

## 9. try-with-resources and AutoCloseable

Java provides AutoCloseable to represent closable resources. Common types like InputStream, OutputStream, Reader, Writer, and many JDBC resources support try-with-resources.

```java
try (var input = Files.newBufferedReader(inputPath);
     var output = Files.newBufferedWriter(outputPath)) {
    String line;
    while ((line = input.readLine()) != null) {
        output.write(transform(line));
        output.newLine();
    }
}
```

Upon exiting the block, Java closes resources in reverse declaration order: output closes first, then input. If both the body and close throw exceptions, the body's exception stays the primary exception and close exceptions are attached as suppressed exceptions.

### 9.1. Ownership

Only close resources that the component owns. If a method receives an InputStream from a caller, the contract must specify whether the method closes it. If a method creates the stream internally, it generally owns closing it.

For shared clients, one operator must never unilaterally close a client still used by other operators. Let an application lifecycle owner close shared clients after all stages stop.

### 9.2. close Should Be Idempotent

A good resource wrapper handles multiple close calls safely, or explicitly documents single-call constraints. Use AtomicBoolean to guard close logic if multiple threads may invoke it:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ManagedResource implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaseUnderlyingResource();
        }
    }
}
```

If releaseUnderlyingResource can fail, decide whether retrying close should be permitted. Marking closed before releasing means subsequent calls will not retry; resources needing retries require a dedicated state machine.

## 10. Shutting Down ExecutorService

ExecutorService provides two main shutdown operations:

- shutdown(): stops accepting new tasks while continuing submitted tasks.
- shutdownNow(): attempts to stop running tasks via interrupts and returns unstarted tasks.

shutdownNow() is strictly best-effort. Tasks that ignore interrupts can keep running. Therefore, tasks need interrupt checkpoints and I/O APIs need explicit timeouts/cancellation.

### 10.1. Two-Phase Graceful Shutdown

A common pattern:

1. Call shutdown() to reject new tasks.
2. Call awaitTermination(timeout).
3. If timed out, call shutdownNow().
4. Wait briefly for tasks to respond to interrupts.
5. If still alive, log that the executor did not terminate and handle per operations policy.

```java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

### 10.2. Do Not Shut Down Executors Too Early

If an executor runs callbacks for SubmissionPublisher or async operators, shutting down before the publisher finishes can drop terminal callbacks or drain work. Complete publishers/subscribers first, then shut down executors.

### 10.3. Shared Executors vs. Dedicated Executors

An operator may only shut down dedicated executors it created and owns. Never call shutdown on ForkJoinPool.commonPool() or dependency-injected shared executors unless explicitly designated as the lifecycle owner.

## 11. Cancellation in CompletableFuture

CompletableFuture supports `cancel(boolean mayInterruptIfRunning)`, yet the `mayInterruptIfRunning` flag has no effect interrupting running threads in this implementation. Calling cancel completes the future in a cancelled state; it does not guarantee underlying suppliers or I/O stop immediately.

Example:

```java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::callRemoteService, executor);

result.cancel(true);
```

The `result` future transitions to cancelled, yet `callRemoteService` can keep running unless it receives a dedicated cancellation signal.

### 11.1. Cancelling a Future Does Not Automatically Cancel Upstream

A CompletableFuture may have multiple dependent stages. Cancelling one dependent stage does not cancel upstream operations or sibling stages. Cancellation propagation must be explicitly designed.

### 11.2. Using Cancellation Tokens or Underlying Execution Futures

When background work must stop, you can:

- keep the `Future<?>` returned by `ExecutorService.submit()` and call `cancel(true)` to interrupt the worker;
- pass a cancellation token like `AtomicBoolean` for the task to poll;
- invoke timeout/cancel APIs on HTTP/database clients;
- close sockets or channels per API contract;
- combine these mechanisms with deadlines.

Cooperative task example with a cancellation flag:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Future<?> task = executor.submit(() -> {
    while (!cancelled.get()
            && !Thread.currentThread().isInterrupted()) {
        processNextChunk();
    }
});

// When caller cancels:
cancelled.set(true);
task.cancel(true);
```

Cancellation tokens help when tasks span multiple steps or invoke non-interruptible APIs. Tasks should check the token before starting new side effects and at safe checkpoints.

## 12. Graceful Shutdown Order for a Dataflow Graph

A graph can have interdependent resources. Stopping order must keep downstream alive while upstream stops emitting and admitted data drains.

A general sequence:

1. **Stop admission:** reject new requests/jobs or pause sources.
2. **Stop source:** stop polling/subscribing and record final input position.
3. **Signal terminal:** close publishers or emit completion signals.
4. **Drain operators:** wait for queues, in-flight futures, and callbacks to process admitted data.
5. **Flush/commit sink:** write final batches, commit transactions, and confirm outputs.
6. **Cancel leftovers:** cancel remaining requests or subscriptions past deadline.
7. **Close stage resources:** close private files, sockets, database cursors, and clients.
8. **Shutdown executors:** shutdown, await, then shutdownNow if needed.
9. **Report outcome:** record completion status, timeouts, errors, and unprocessed data.

```mermaid
sequenceDiagram
    participant M as Lifecycle owner
    participant S as Source
    participant O as Operators
    participant K as Sink
    participant E as Executor
    M->>S: Stop accepting / polling
    S->>O: Complete signal
    O->>O: Drain in-flight records
    O->>K: Final records
    K->>K: Flush and commit
    K-->>M: Sink completed
    M->>O: Cancel remaining work if deadline exceeded
    M->>E: shutdown()
    E-->>M: Terminated or timeout
    M->>E: shutdownNow() if needed
```

### 12.1. Global Deadline

Stages must not each wait a full independent timeout without tracking an overall deadline. If source stop takes 10s, operator drain takes 10s, and sink flush takes 10s, shutdown can stretch to 30s.

Create a single shared deadline and pass remaining time to each step. If 4 seconds remain, the next stage receives at most that remaining budget.

### 12.2. Drain or Cancel?

- Drain when admitted data must be processed and sinks remain healthy.
- Cancel when callers no longer want results, deadlines expire, or continuing increases risk.
- Fail-fast when data invariants break or safe continuation is impossible.

Policies must match business semantics. A logging pipeline may accept dropping some telemetry; a ledger pipeline must never silently discard confirmed transactions.

## 13. Closing Resources in Reverse Dependency and Ownership Order

Close resources in reverse order of dependency usage. If an operator needs a database client for final flushing, keep the client open until the operator finishes. If a publisher needs an executor to deliver callbacks, close the publisher and wait for callbacks before shutting down the executor.

| Resource | Appropriate closure timing | Notes |
|---|---|---|
| Source poller/consumer | Start of shutdown | Prevent new inputs and record offset |
| Publisher/channel | After source stops | Emit complete/error |
| Subscription | When subscriber no longer continues | Cancel does not replace cleanup |
| In-flight HTTP requests | After drain or on deadline expiry | Use client cancellation/timeouts |
| Database transaction/cursor | After commit/rollback and drain | Never close connection before sink |
| Stage-private file/socket | After stage stops | Use try-with-resources where suitable |
| Shared HTTP/database client | After all consumers stop | Closed by lifecycle owner |
| Dedicated executor | After final callbacks and tasks | Graceful then forced shutdown |

### 13.1. Closing in Reverse Order

If A creates B, B creates C, and C depends on D, typically halt intake at A first, wait for B/C to finish, and close D last. In try-with-resources, Java automatically closes in reverse declaration order; in asynchronous graphs, an explicit lifecycle owner must coordinate this sequence.

### 13.2. Never Close Shared Resources from Arbitrary Callbacks

An onComplete callback may execute on a shared executor. If the callback shuts down the very executor running it, deadlock or dropped callbacks can result. Signal a lifecycle coordinator so it performs shutdown after verifying all stages have terminated.

## 14. Java 17: SubmissionPublisher and Graceful Shutdown

The example below creates a SubmissionPublisher, registers a subscriber requesting one element at a time, submits several records, closes the publisher normally, awaits onComplete, and then shuts down the executor. If the main thread is interrupted, the subscriber is cancelled and the executor is asked to stop immediately.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowLifecycleDemo {
    static final class PrintingSubscriber
            implements Flow.Subscriber<Integer> {
        private volatile Flow.Subscription subscription;
        private final CountDownLatch terminal = new CountDownLatch(1);
        private volatile Throwable failure;
        private volatile boolean cancelled;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            if (cancelled) {
                subscription.cancel();
            } else {
                subscription.request(1);
            }
        }

        @Override
        public void onNext(Integer item) {
            try {
                System.out.println("received: " + item);
            } catch (RuntimeException processingFailure) {
                failure = processingFailure;
                cancel();
                terminal.countDown();
                return;
            }

            Flow.Subscription current = subscription;
            if (!cancelled && current != null) {
                current.request(1);
            }
        }

        @Override
        public void onError(Throwable throwable) {
            failure = throwable;
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        void cancel() {
            cancelled = true;
            Flow.Subscription current = subscription;
            if (current != null) {
                current.cancel();
            }
        }

        boolean awaitTerminal(long timeout, TimeUnit unit)
                throws InterruptedException {
            return terminal.await(timeout, unit);
        }

        Throwable failure() {
            return failure;
        }
    }

    static void shutdownExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        PrintingSubscriber subscriber = new PrintingSubscriber();
        boolean interrupted = false;

        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 32)) {
            publisher.subscribe(subscriber);

            for (int i = 1; i <= 10; i++) {
                publisher.submit(i);
            }

            // Stop emitting and let subscriber finish already-received items.
            publisher.close();

            try {
                if (!subscriber.awaitTerminal(5, TimeUnit.SECONDS)) {
                    subscriber.cancel();
                    System.err.println("Subscriber drain timed out");
                }
            } catch (InterruptedException stopRequested) {
                interrupted = true;
                subscriber.cancel();
            }

            if (subscriber.failure() != null) {
                System.err.println("Subscriber failed: "
                        + subscriber.failure());
            }
        } finally {
            if (interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            } else {
                shutdownExecutor(executor);
            }
        }
    }
}
```

Save as FlowLifecycleDemo.java, compile, and run with JDK 17:

```bash
javac FlowLifecycleDemo.java
java FlowLifecycleDemo
```

The example illustrates ownership and closure ordering. In real applications, the subscriber processes records rather than merely printing; if processing has side effects, transactions or idempotency are required. With multiple subscribers, wait for all required subscribers to finish. Timeouts must be recorded as an incomplete-drain shutdown outcome.

## 15. Handling Error-Triggered Shutdown

Normal graceful shutdown differs from failure-triggered shutdown. When an operator fails:

1. Record the root error and originating stage.
2. Stop the source to halt new data.
3. Propagate error downstream or trigger fail-fast per graph policy.
4. Cancel requests/subscriptions no longer useful.
5. Roll back open transactions or commit confirmed work per sink semantics.
6. Close resources according to ownership.
7. Shut down executors and persist appropriate checkpoints/offsets.

### 15.1. Never Turn Failures into Normal Completion

If a sink drops records and the source then closes normally, downstream may assume the entire pipeline succeeded. Use an error terminal signal or an explicit job outcome type to distinguish full completion from partial completion after skipping bad records.

### 15.2. Cleanup Must Continue When One close Fails

With multiple resources, a failure closing the first resource must not skip closing remaining ones. Collect cleanup errors, keep the primary error intact, and attach secondary errors as suppressed. A lifecycle coordinator should attempt to close all owned resources before reporting results.

### 15.3. Timeouts When Closing I/O

Some close operations can block. Enforce timeouts on network protocols, flushes/commits, and executor awaits. Never run blocking cleanup on an event loop or the sole thread needed to dispatch callbacks for cleanup completion.

## 16. Testing Lifecycle and Observability

Testing only the happy path is insufficient. Simulate complete, error, cancel, interrupt, and resource closure at multiple points.

| Scenario | What to verify |
|---|---|
| Normal publisher close | Subscriber receives onComplete after submitted items |
| Publisher closeExceptionally | Subscriber receives onError and root cause is preserved |
| Subscriber cancels mid-stream | No further demand requested and private resources closed |
| Interrupt while waiting on queue | Worker exits and interrupt status propagates |
| Interrupt during awaitTermination | Executor receives shutdownNow and flag is restored |
| Slow sink | Drain obeys deadline; queue does not grow unbounded |
| Subscriber processing failure | Subscription cancelled and error recorded |
| Early executor shutdown | Test detects dropped terminal callbacks |
| close throws exception | Remaining resources are still cleaned up |
| Shutdown called repeatedly | Lifecycle avoids hazardous repeated close side effects |
| CompletableFuture cancel | Verify whether background tasks/I/O actually stop |
| Shared client | Not closed by one operator while another still uses it |

### 16.1. Recommended Metrics and Logs

- active/completed/failed publisher counts;
- active/cancelled subscription counts;
- duration from admission stop to terminal signal;
- drained record counts and remaining in-flight records;
- cancelled or timed-out request counts;
- sink flush/commit duration;
- executor active count, queue size, and termination time;
- shutdownNow invocation counts;
- cleanup failure and suppressed exception counts;
- interrupt/cancellation reasons;
- checkpoint IDs and last source offsets.

Logs should include correlation IDs, stage names, and shutdown reasons. Avoid logging full payloads if data may be sensitive.

## 17. Self-Practice Exercises

**Exercise 1 — Complete and cancel.** A publisher has submitted 100 records. The source calls close(), while one subscriber calls cancel() after receiving 20 records. Explain the difference between the two actions and whether that subscriber is still guaranteed to receive onComplete.

**Exercise 2 — Executor order.** A SubmissionPublisher uses a dedicated executor. What can happen if executor.shutdownNow() is called before publisher.close()?

**Exercise 3 — Interrupt flag.** A thread is interrupted inside BlockingQueue.take() and catches InterruptedException. Why must the interrupt flag be restored if the exception is not rethrown?

**Exercise 4 — CompletableFuture.** A CompletableFuture created with supplyAsync calls an HTTP client. Does calling cancel(true) guarantee the HTTP request stops? What else is needed?

**Exercise 5 — Resource ownership.** Operators A and B share one HTTP client created by the application. Why shouldn't A close the client inside its onComplete? Who should close it?

**Exercise 6 — Graceful shutdown.** Order the shutdown steps for source, publisher, subscriber, sink, and executor so admitted data has a chance to be processed and committed.

**Exercise 7 — Timeout.** 4 seconds remain in the shutdown deadline. Stopping the source took 1 second and draining operators took 2 seconds. How much time remains for the sink before transitioning to timeout/forced cleanup?

**Exercise 8 — Cleanup failure.** Sink commit fails, and then closing the database connection also fails. Which error must stay primary? How should the second error be recorded?

### Suggested Answers

- **Exercise 1:** close is the publisher terminating normally for active subscribers; cancel is a subscriber terminating its own subscription. A cancelled subscriber must not rely on onComplete for cleanup; it must complete its own cleanup.
- **Exercise 2:** The executor may interrupt callback tasks or reject work needed to deliver onComplete. Publishers must be closed and drained before dependent executors shut down.
- **Exercise 3:** InterruptedException typically clears interrupt status. If caught and not rethrown, restore via `Thread.currentThread().interrupt()` so callers/runtimes can still detect the signal.
- **Exercise 4:** No. `CompletableFuture.cancel(true)` does not guarantee interrupting the supplier or aborting HTTP requests. Use the HTTP client's cancel API, cancellation tokens/deadlines, and the executing `Future` if worker interruption is needed.
- **Exercise 5:** A does not own the client and B still uses it. The application lifecycle owner closes the client after both A and B stop.
- **Exercise 6:** Stop intake/source first; signal close/complete; drain subscribers/operators; flush/commit sinks; cancel leftovers on deadline expiry; close resources; shut down executors last.
- **Exercise 7:** 1 second remains. All steps must share one deadline rather than starting fresh independent timeouts.
- **Exercise 8:** The commit error is primary because it explains why business work failed to finalize. Record the close error as suppressed or a separate cleanup failure without losing the commit error.

## 18. Summary

Dataflow termination requires distinguishing publisher completion, publisher error, subscriber cancellation, thread interruption, and resource closure. With the Flow API, normal close leads to onComplete, closeExceptionally leads to onError, and Subscription.cancel() requests stopping delivery for a single subscriber. None of these signals automatically close all resources or roll back side effects.

In **DATAFLOW_PROGRAMMING**, stop sources first, emit terminal signals, drain in-flight data, commit sinks, and then close resources in ownership and dependency order. Handle InterruptedException by propagating or restoring the interrupt flag; shut down ExecutorService using graceful-then-forced termination; never assume CompletableFuture.cancel(true) halts background work. Use shared deadlines, idempotent cleanup, root-cause logging, and test complete/error/cancel/interrupt paths so pipelines stop cleanly under control.
