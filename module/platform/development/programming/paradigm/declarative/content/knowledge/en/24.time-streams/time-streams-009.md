# Cancellation, Execution Lifecycle, and Resource Cleanup

A data stream can outlive the request that created it. A subscriber may no longer need results, a client may disconnect, a deadline may expire, or the application may begin shutting down while the publisher is still reading a file, holding a cursor, calling a network service, or waiting on an unbounded data source.

In such situations, the system requires an explicit *cancellation* protocol and resource lifecycle rules. Cancellation must propagate to upstream work so it stops as early as possible; resources owned by the subscription must be released; cleanup operations must be safe when invoked repeatedly or concurrently with terminal signals; and callers must understand what cancellation can and cannot undo.

In declarative programming, a pipeline is typically described first and only subscribed to or executed later. Therefore, distinguish between when the pipeline is constructed, when the subscription starts, when signals are emitted, and when termination/cleanup happens. A pipeline created but not yet subscribed usually has not started running; an active subscription may still hold resources even when downstream stops receiving data.

## 1. Why Is Cancellation Part of the Stream Contract?

A publisher can represent:

- A large file being read line by line.
- A database cursor holding a connection and snapshot.
- An HTTP response body streamed incrementally.
- A message consumer receiving events from a broker.
- An infinitely running timer or event stream.
- An image/video or sensor-data processing pipeline.
- Distributed work awaiting multiple workers.

If downstream has already found the needed result yet upstream keeps reading or making network calls, the system wastes CPU, memory, bandwidth, and connections. Without releasing resources, accumulated load can exhaust connection pools, file descriptors, or workers.

Cancellation is the signal indicating a subscriber no longer wants more data. It is also a request for the publisher to stop related work and begin cleanup per contract. However, cancellation does not automatically guarantee that all started work stops instantly or that all side effects are undone.

## 2. Distinguishing Completion, Error, and Cancellation

A subscription can end in different ways:

| Outcome | Meaning | Typical signal |
|---|---|---|
| Completion | Publisher finished emitting data normally | `onComplete` |
| Error | Publisher cannot continue due to an error | `onError(error)` |
| Cancellation | Subscriber actively chooses not to continue | `Subscription.cancel()` |

Completion and error are terminal signals from publisher to subscriber. Cancellation is a control signal in the reverse direction, from subscriber to publisher. After calling `cancel()`, the subscriber should not wait for an `onComplete` to confirm cancellation; the protocol does not require the publisher to emit completion after cancellation.

Some libraries provide a unified hook running on any termination, yet that hook must distinguish the reason: complete, error, or cancel. Resource cleanup can be shared, whereas metrics and business logic need to know the specific outcome.

## 3. Subscription Lifecycle

A high-level lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Subscribed: subscribe
    Subscribed --> Active: request / begin work
    Active --> Active: onNext / more demand
    Active --> Completed: onComplete
    Active --> Failed: onError
    Active --> CancelRequested: cancel
    CancelRequested --> Cleaning: stop work and release
    Completed --> Cleaning: terminal cleanup
    Failed --> Cleaning: terminal cleanup
    Cleaning --> Released
    Released --> [*]
```

This is a conceptual model. An implementation may combine states, perform synchronous or asynchronous cleanup, or add states such as `PAUSED`, `DISCONNECTED`, and `TIMED_OUT`.

Points to define:

1. Are resources created when building the publisher or when a subscriber subscribes?
2. Who owns the resource: the publisher, each subscription, or a shared scope?
3. When a subscriber cancels, what upstream work must stop?
4. If completion/error happens concurrently with cancel, which outcome is recorded?
5. Does cleanup run once or can it be invoked from multiple paths?
6. When cleanup fails, where is the error reported if the subscriber has already cancelled?

## 4. Java Flow and the Subscription Protocol

Java `Flow` was introduced in JDK 9 and provides `Flow.Publisher`, `Flow.Subscriber`, and `Flow.Subscription` in `java.util.concurrent`. This model aligns conceptually with Reactive Streams.

A `Publisher` calls `onSubscribe(subscription)` to grant a subscription to the subscriber. The subscriber uses:

- `request(n)` to request up to `n` additional elements under backpressure.
- `cancel()` to cancel the subscription and ask the publisher to stop emitting data.

`request(n)` must take a positive number; invalid values are handled per `Flow`'s contract. `cancel()` should be called when data is no longer needed, and implementations must treat repeated cancellations as safe/idempotent.

### 4.1. Example subscriber needing only a bounded number of elements

The following code illustrates a subscriber requesting one element at a time and cancelling once the desired count is reached. It requires Java 9 or higher because `java.util.concurrent.Flow` is part of JDK 9+.

```java
import java.util.concurrent.Flow;

final class TakeSubscriber<T> implements Flow.Subscriber<T> {
    private final long limit;
    private Flow.Subscription upstream;
    private long received;

    TakeSubscriber(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        this.limit = limit;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.upstream = subscription;
        if (limit == 0) {
            subscription.cancel();
        } else {
            subscription.request(1);
        }
    }

    @Override
    public void onNext(T item) {
        // Ignore in-flight signals if the limit has already been reached.
        if (received >= limit) {
            upstream.cancel();
            return;
        }

        try {
            consume(item);
        } catch (RuntimeException error) {
            upstream.cancel();
            report(error);
            return;
        }

        received++;

        if (received >= limit) {
            upstream.cancel();
        } else {
            upstream.request(1);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        reportCompletion();
    }

    private void consume(T item) {
        System.out.println(item);
    }

    private void report(Throwable error) {
        error.printStackTrace();
    }

    private void reportCompletion() {
        System.out.println("completed");
    }
}
```

This is an illustrative example; `report(error)` merely logs the error at the subscriber rather than forwarding `onError` to another subscriber. The code also does not model arbitration among concurrent error signals or state synchronization for a custom publisher. In real implementations, cancel upstream when downstream processing fails and protect state if callbacks can arrive from multiple threads per the source's contract.

### 4.2. Cancel is a stop request, not a terminal callback

A subscriber calls `cancel()` to stop receiving further elements. The publisher must aim to stop emitting signals and halt related work, yet signals already in transit or callbacks currently executing when cancellation is sent may still exist.

Therefore, downstream and upstream must coordinate to avoid allocating new resources once the subscription is known to be cancelled, while tolerating a bounded amount of in-flight work that may finish or be safely discarded.

## 5. Cancellation Propagation Across Pipelines

A pipeline can consist of multiple operators:

```mermaid
flowchart LR
    A[Source publisher] --> B[Decode]
    B --> C[Filter]
    C --> D[Buffer]
    D --> E[Map]
    E --> F[Subscriber]
    F -. cancel .-> E
    E -. cancel upstream .-> D
    D -. cancel upstream .-> C
    C -. cancel upstream .-> B
    B -. cancel upstream .-> A
```

When downstream cancels, each operator must propagate cancellation upstream and release its own state: buffers, queues, timers, scheduled tasks, cursors, or inner subscriptions.

### 5.1. Each operator has its own responsibilities

- `map` usually holds little state, yet must stop scheduling further work when cancelled.
- `buffer` must discard or release held elements per policy.
- `window` must close open windows and cancel auxiliary sources if any.
- `merge` must cancel all still-active inner subscriptions.
- `flatMap` must cancel inner publishers per the operator's concurrency semantics.
- `timeout` must cancel upstream when the deadline expires.
- `retry` must stop creating new subscriptions if downstream has cancelled.

Not every operator has only a single upstream. Operators combining multiple sources must manage all child subscriptions.

### 5.2. Cancellation must cross asynchronous boundaries

If an operator offloads work to an executor, scheduler, or queue, it must retain a handle to cancel tasks or discard unstarted items. Cancelling only the upstream subscription while letting thousands of already-enqueued tasks continue executing can still consume resources after downstream no longer cares.

## 6. Cancellation Is Typically Cooperative and Best-Effort

Cancellation is not like cutting power to every worker. A publisher might be:

- Waiting on a non-cancellable system call.
- Running a long synchronous callback.
- Waiting on a remote service that does not support cancellation.
- Processing a batch already pulled from a queue.
- Writing data whose transaction has already committed.

Consequently, cancellation usually requires work to poll cancellation state at safe checkpoints and stop as soon as possible. Contracts should specify expected latency, what work can stop, what work cannot stop, and what cleanup must still complete.

### 6.1. In-flight signals and races

An `onNext` may already be scheduled before `cancel()` arrives. Depending on timing, the callback may be executing or sitting in a queue. The publisher must prevent emitting new signals after processing cancellation, though not every currently running piece of work can be revoked instantaneously.

Subscribers should design callbacks to be idempotent or check state when late processing could cause side effects. For sensitive data, prevent cancelled callbacks from triggering operations that are no longer permitted.

### 6.2. Cancellation is not rollback

If an element has already triggered an email, payment request, or database commit, calling `cancel()` does not automatically undo those actions. Cancelling a subscription only stops remaining work within the publisher's control. Reversing already-performed business operations requires rolling back an open transaction or running a separate compensation workflow.

## 7. Races Between Cancel and Terminal Signals

Cancellation can arrive nearly simultaneously with `onComplete` or `onError`. For example, a client disconnects right as the source emits its final element.

An implementation must define:

- Which state wins when two events race?
- Is cleanup invoked twice?
- Through which channel are cleanup errors reported?
- Can `onComplete`/`onError` be emitted after cancellation was accepted?
- Is an already-started callback allowed to complete?

### 7.1. Terminal state must be latched once

Atomic state transitions or locks are typically used so only one outcome is recorded. Completion, error, and cancel paths may all request cleanup, yet cleanup must be guarded by a once-only or idempotent mechanism.

### 7.2. Cleanup must not rely on a single callback

If cleanup is called only in `onComplete`, resources leak when the subscriber cancels or the publisher errors. If cleanup runs only in `cancel`, resources leak when the stream completes normally. A lifecycle hook covering all terminal paths is needed, distinguishing causes if business logic requires it.

## 8. Who Owns Resources and How Long Do They Live?

The most important rule is identifying the owner. A resource can belong to:

- A shared publisher.
- A specific subscription.
- An intermediate operator.
- An external request or task scope.
- A connection pool or application lifecycle.

For example, a file stream opened per subscriber usually belongs to that subscription. When the subscriber cancels or finishes, the file handle must be closed. Conversely, a shared connection pool must not be closed simply because one subscriber leaves.

### 8.1. Resource per subscription

If each subscriber needs its own cursor, create the cursor upon subscription or when the subscription actually starts—do not create a single cursor when building the publisher and share it across all subscribers.

A publisher can be subscribed to multiple times. If a publisher holds an already-open `InputStream` and reuses it, the second subscriber may receive a consumed or closed stream. A per-subscription factory avoids this lifecycle bug.

### 8.2. Shared/hot sources

A hot publisher can emit shared data to multiple subscribers. When one subscriber cancels, it does not necessarily stop the shared source. Only when the last subscriber leaves or an external owner requests shutdown should the source disconnect, depending on policies like reference counting, `refCount`, or explicit disposal.

### 8.3. Ownership transfer

If an operator receives a resource from upstream, make explicit whether the operator merely borrows it or becomes the owner. Two owners closing the same resource can cause errors; zero owners closing it causes leaks. Contracts should define where creation, ownership transfer, and cleanup occur.

## 9. Cleanup Must Be Safe on Repeated Calls

Cleanup can be triggered by cancellation, error, completion, timeout, or shutdown. These paths can race. Therefore, release operations should be:

- Idempotent: calling multiple times does not corrupt state.
- Thread-safe if callable from multiple threads.
- Bounded by timeouts if cleanup can block.
- Thorough: releasing all child resources even if one cleanup step fails.
- Observant: recording cleanup errors without masking the primary error.

Example:

```java
final class ResourceHandle implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaseUnderlyingResource();
        }
    }

    private void releaseUnderlyingResource() {
        // Close cursor/socket/file exactly once.
    }
}
```

This is a simple pattern. If `releaseUnderlyingResource()` can fail, the implementation must decide state after failure: whether retries are allowed, whether errors are saved for observation, and whether setting `closed` before releasing is appropriate. Retryable cleanup may require `CLOSING`, `CLOSED`, and `FAILED` states instead of a single boolean.

## 10. Java Streams: Short-Circuiting and Closing Are Two Separate Mechanisms

Java `Stream` has lazy intermediate operations and certain short-circuiting terminal operations such as `findFirst`, `findAny`, `anyMatch`, or `limit` in a pipeline. They can stop traversing elements once enough results are found.

However, `java.util.stream.Stream` does not provide a `Subscription.cancel()` protocol akin to `Flow`. Short-circuiting stops pipeline traversal per the terminal operation's semantics; it is not a general cancellation protocol for arbitrary asynchronous sources.

In addition, `Stream` implements `AutoCloseable`. Invoking a terminal operation does not automatically call `close()` on the stream. If the source holds a file or other resource, close it with try-with-resources:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

Path path = Path.of("orders.txt");

Optional<String> firstPaidOrder;
try (Stream<String> lines = Files.lines(path)) {
    firstPaidOrder = lines
        .filter(line -> line.contains("PAID"))
        .findFirst();
}
```

`findFirst()` can stop traversing once a match is found. The try-with-resources block still guarantees `close()` runs upon exiting scope, even if processing throws an exception.

### 10.1. `onClose` handlers

`Stream` lets you register handlers via `onClose`. Handlers run when the stream is closed via `close()`, not merely because a terminal operation finished. If the source requires release, do not count on short-circuiting to call `close()` automatically.

### 10.2. Parallel Streams and running work

A parallel `Stream` may have tasks currently executing when a short-circuit result is found. The implementation manages stopping internal traversal, yet exposes no cancellation handle for individual tasks or remote operations. Do not place irreversible side effects inside intermediate operations when semantics do not guarantee invocation counts or order.

## 11. Reactive Cleanup Hooks and Resource-Scoped Publishers

Reactive libraries often provide operators to attach cleanup to the subscription lifecycle.

In Reactor, common APIs include:

- `doOnCancel` to observe cancellation events.
- `doFinally` to receive `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` outcomes.
- `using` to create a per-subscription resource and clean it up when the sequence ends or is cancelled.
- `usingWhen` to manage asynchronous cleanup, optionally separating complete, error, and cancel paths.

Illustrative Reactor example for per-subscription resources:

```java
Flux<String> lines = Flux.using(
    () -> openCursor(),
    cursor -> readRows(cursor),
    Cursor::close
);
```

`openCursor()` is called when a subscription needs the resource; `readRows` creates the publisher using the cursor; `Cursor::close` is the cleanup callback. Exact APIs and overloads vary across Reactor versions, yet the principle is keeping the resource supplier and cleanup within one lifecycle scope.

### 11.1. Asynchronous cleanup

If closing a connection or sending a release command requires I/O, cleanup can return a publisher rather than blocking the signal-processing thread. Reactor `usingWhen` lets you define cleanup publishers for complete, error, and cancel. Set timeouts and monitor cleanup errors so a remote release cannot hang indefinitely.

### 11.2. Do not use `doOnCancel` in place of resource ownership

`doOnCancel` is useful for logging or incrementing metrics, yet if the resource must also be released on completion/error, a cancel-only hook is insufficient. Use an abstraction managing resources across the full lifecycle.

### 11.3. Cleanup hooks should not emit arbitrary new signals

End-of-lifecycle hooks are meant for cleanup/observation. If asynchronous work with its own results or errors is required, use an appropriate resource/termination management operator instead of launching untracked fire-and-forget tasks.

## 12. Cancel Propagation in `flatMap`, `merge`, and Child Sources

Operators combining multiple publishers can hold multiple active subscriptions concurrently.

For example, `flatMap` maps each element to a child publisher. When downstream cancels, the operator typically must cancel the main source subscription and active inner subscriptions, and clear queues holding emitted results.

Questions to verify:

- How many inner subscriptions can be active concurrently?
- Does cancellation propagate to all inner sources?
- Are results already in queues discarded or drained?
- Where are inner publisher resources cleaned up?
- If one inner source completes while another is running, what state does the operator retain?

With `merge`, an error in one source can cancel remaining sources depending on operator variant and error mode. With delayed-error merge, the operator may continue other sources before emitting an aggregated error. Cancellation and error policies must be understood separately.

## 13. Backpressure and Cancellation Complement Each Other

Backpressure throttles how much data downstream is ready to receive; cancellation states that downstream does not want to continue.

- `request(n)` bounds demand.
- `cancel()` ends demand.
- Buffers hold elements emitted by upstream but not yet consumed downstream.
- Overflow policies decide what happens when buffers fill.

Upon cancellation, an operator must stop requesting new demand, cancel upstream, and handle buffered elements per contract. Simply stopping `request` calls without cancelling can leave upstream holding resources or continuing work depending on the source.

### 13.1. Buffer and queue cleanup

Queues can hold large objects, direct buffers, or resource references. When a subscription is cancelled, clear/release state if no other owner remains. If a queue uses pooled buffers, return buffers to the pool exactly once.

### 13.2. Prefetch

An operator may prefetch multiple elements to increase throughput. Upon cancellation, some prefetched items may not yet have been processed downstream. Ensure they do not undergo side effects after cancellation outside the contract.

## 14. Timeouts, Deadlines, and Cancellation

A timeout is a temporal condition; cancellation is the action stopping work. Timeout operators typically emit a timeout error downstream while cancelling upstream. Yet timeouts are not always identical to caller-initiated cancellation.

Distinguish:

- **Per-item timeout:** maximum wait time for the next element.
- **Overall deadline:** maximum total time for the entire subscription/request.
- **Idle timeout:** cancels after a period of inactivity.
- **External cancellation:** client or caller actively cancels.
- **Shutdown cancellation:** application scope requests termination.

### 14.1. Propagating deadlines upstream

If a timeout is set only on the client while a remote service continues processing, resources are still wasted. Where possible, propagate deadlines or cancellation tokens across service boundaries so upstream stops unneeded work.

### 14.2. Using a shared deadline instead of adding independent timeouts

If a request calls multiple services sequentially, each having a 5-second timeout can extend the total request well beyond 5 seconds. An absolute deadline for the whole request tells each step its remaining time budget and avoids continuing work after the caller has timed out.

### 14.3. Timeouts do not replace cleanup

A timeout only triggers a termination path. Resources still must be closed on the cleanup path. Timeout tests must verify not only that the timeout error occurs, but also that cursors, sockets, timers, and tasks are released or marked cleanup-pending properly.

## 15. Java Futures, Interruption, and Cancellation Tokens

In Java concurrency, `Future.cancel(mayInterruptIfRunning)` requests task cancellation; if the task is running and the flag is `true`, the implementation may interrupt the executing thread. Interruption is a cooperative signal: code must check interrupt status or handle `InterruptedException` to stop.

Do not swallow `InterruptedException` and keep running as if nothing happened. If you cannot propagate the exception, usually restore interrupt status via `Thread.currentThread().interrupt()` before returning or handing off control.

`CompletableFuture.cancel(true)` transitions the future to cancelled state, yet does not guarantee underlying background work or I/O is stopped or interrupted. Inspect the actual execution API and pass cancellation tokens to dependencies if source work must stop.

### 15.1. Cancellation tokens

A token can be passed across layers:

```java
interface CancellationToken {
    boolean isCancelled();
    void throwIfCancelled();
}
```

Workers check the token at safe points: before new batches, before remote calls, or between processing steps. A token does not forcibly stop code; it is a contract for components to cooperate.

### 15.2. Structured cancellation

Within a task scope, child tasks should have lifecycles bound to the parent task. When the parent is cancelled or fails, related child tasks are requested to stop and the scope awaits cleanup per policy. This prevents child tasks from running orphaned after the originating request ends.

## 16. Cancellation Does Not Undo Side Effects

Suppose a stream reads an order list and sends payment requests for each order. The subscriber cancels after the third order.

Cancellation can prevent subsequent orders from being processed, yet cannot automatically reverse the three already-sent requests. A request may already have been received by the remote service even if the caller did not receive the response; the outcome state may be unknown.

For side effects:

- Use idempotency keys for safe retries.
- Record per-item status to know which steps committed.
- Distinguish `CANCEL_REQUESTED` from completed `CANCELLED`.
- Use compensation if business logic supports reversal.
- Do not report "fully cancelled" if some side effects already committed.
- Design checkpoint/resume if batches may continue later.

### 16.1. Transaction boundaries

If each item is processed in its own transaction, cancelling mid-batch does not roll back committed transactions. If the entire batch sits inside an open transaction, cancellation can trigger transaction rollback when the transaction manager is configured that way. That is transaction-boundary semantics, not a general guarantee of subscription cancellation.

### 16.2. Sagas and compensation

In multi-step workflows, a completed step may require a compensating step such as refund, releasing reservations, or revoking allocations. Compensation is a new business action that can fail and require retries/reconciliation. It is not atomic rollback.

## 17. Nested Resources: Files, Cursors, Connections, and Transactions

A subscription can own multiple resources in dependency order:

```text
request scope
  -> database connection
      -> transaction
          -> cursor
              -> row buffer
```

Cleanup typically needs to release child resources before parent resources: close the cursor, end the transaction per commit/rollback policy, then return the connection to the pool. Closing the connection before the cursor can prevent the driver from releasing the cursor properly or produce hard-to-diagnose cleanup errors.

### 17.1. Close order and exception suppression

Java try-with-resources closes resources in reverse order of declaration. If the try block throws an exception and `close()` also throws, the close exception can be attached as a suppressed exception. This is one reason to use try-with-resources for synchronous `AutoCloseable` resources.

### 17.2. Async cleanup

Resources such as remote leases or broker subscriptions may require an asynchronous release command. Do not block event-loop threads waiting for cleanup when the framework requires non-blocking execution. Use async cleanup APIs and monitor release duration/errors.

### 17.3. Cleanup timeouts and leak policies

If cleanup hangs, the scope may need a dedicated deadline. After timeout, the system should record the unreleased resource and rely on recovery mechanisms such as lease expiration or connection eviction. Do not pretend cleanup succeeded merely because the caller stopped waiting.

## 18. Shared Subscriptions and Reference Counting

When multiple subscribers share one upstream, cancelling one subscriber does not necessarily stop the shared source.

A reference-counting policy can:

1. Increment subscriber count on subscribe.
2. Decrement on complete, error, or cancel.
3. When the count reaches 0, disconnect upstream and release resources if required by policy.

Decisions to make:

- Is there a grace period before disconnecting so new subscribers can join?
- Do new subscribers receive data from the beginning or only subsequent items?
- When the source reconnects, are new resources created?
- Does one slow subscriber slow down all other subscribers?
- Who owns the hot source lifecycle: the application or the subscriber group?

Do not use reference counting for every source. A message consumer may need to live for the application lifecycle even with temporarily zero subscribers; a dedicated file cursor should usually close immediately when its sole subscription ends.

## 19. Cancellation Across Networks and Service Boundaries

When an HTTP client closes a response or sends a cancel, the server may receive a disconnect notification, yet not every framework or remote protocol translates that into cancellation for all downstream work.

A server request may have already:

- Sent a database query.
- Published a message to a broker.
- Called a payment service.
- Enqueued work into a background queue.

Client disconnection does not automatically revoke those side effects. Systems need correlation IDs, cancellation endpoints/tokens, or deadlines propagated to dependencies where appropriate.

### 19.1. Cancelling remote calls

If a client library supports request cancellation, check whether it merely closes the socket, sends a protocol cancel, or asks the server to stop computation. These behaviors differ. The server may keep processing if it already received the request and lacks cooperative cancellation.

### 19.2. Background jobs differ from request subscriptions

If work has been accepted as a durable job, client disconnection usually should not automatically cancel the job. Provide a dedicated job API/state for users to request cancellation; job workers process cancellation per checkpoint and side-effect policies.

## 20. Graceful Shutdown and Application Lifecycle

When an application shuts down, stop accepting new subscriptions, ask running subscriptions to finish within a deadline, then release shared resources.

A typical sequence:

1. Stop accepting new requests or subscriptions.
2. Stop issuing demand or pulling new messages from sources.
3. Grant in-flight work a completion window (*grace period*).
4. Cancel remaining subscriptions/tasks when the deadline expires.
5. Wait for asynchronous cleanup within bounds.
6. Close shared pools, schedulers, connections, and executors.
7. Log any resources that failed to release before process exit.

Do not close connection pools before active subscriptions using those connections have cancelled/cleaned up. Conversely, do not wait forever for a stream that never completes.

### 20.1. Graceful completion vs. force cancellation

Graceful shutdown may stop accepting new work while letting in-flight work finish. Force cancellation applies when the deadline expires or immediate shutdown is required. Both modes should have separate metrics and logs.

## 21. Observability: Knowing How Subscriptions Live and Clean Up

A streaming system must monitor lifecycle, not just throughput.

Useful metrics:

- Active subscriptions by source/operator.
- Completed, errored, and cancelled subscription counts.
- Cancellation latency from request until upstream stops emitting.
- Elements or tasks still in-flight after cancellation.
- Cleanup duration and cleanup failure count.
- Open resource counts: cursors, sockets, file handles, leases.
- Buffer sizes and items dropped on cancellation.
- Timeouts, client disconnects, and shutdown cancellation counts.
- Tasks continuing to run after parent scope termination.

Logs/traces can attach:

- Subscription ID and correlation/trace ID.
- Cancellation reason: user, timeout, downstream short-circuit, shutdown.
- Cancelled operator/source.
- Resource owner and cleanup outcome.
- Processed vs. unprocessed item counts.

Do not put user IDs or sensitive payloads into high-cardinality metric labels. Group by source/operator and attach detailed context to access-controlled traces/logs.

## 22. Testing Cancellation and Cleanup

Tests should not merely verify that `cancel()` was called. Verify that upstream actually stops work and resources are released.

| Scenario | What to verify |
|---|---|
| Cancel before first element | Source does not start or stops per contract; resources are closed |
| Cancel after a few elements | No new elements processed beyond permitted in-flight work |
| Cancel when buffer is full | Queues/buffers are handled and memory is released |
| Cancel with inner publishers | All associated inner subscriptions are cancelled |
| Normal completion | Cleanup runs exactly once |
| Error from upstream | Cleanup runs; original error is preserved |
| Cleanup itself errors | Error is observed without masking primary error |
| Cancel and complete race | Terminal state is latched once; cleanup does not double-release |
| Timeout | Upstream is cancelled and resources are released |
| Client disconnect | Cancellation/deadline propagates to dependencies as designed |
| Shared source | One subscriber cancelling does not break other subscribers |
| Last subscriber leaves | Shared resource disconnects per policy |
| Application shutdown | Subscriptions stop within grace period/deadline |
| Repeated cancel | No double-close or state corruption |
| Slow cleanup | Timeout/metrics and recovery policy operate properly |

### 22.1. Use latches instead of arbitrary sleeps

To test races, use `CountDownLatch`, barriers, or test schedulers to control when the publisher emits signals, the subscriber cancels, and cleanup begins. `Thread.sleep` typically makes tests slow and flaky.

### 22.2. Test once-only cleanup

Use counters or fake resources to verify close count equals one across complete, error, cancel, and race paths. Also test repeated cancel calls and repeated cleanup callbacks.

### 22.3. Virtual time for timeouts

With reactive libraries providing virtual schedulers, advance simulated time to trigger timeouts without waiting in real time. After timeout, verify upstream subscriptions are cancelled and resources released.

### 22.4. Leak tests

After many subscribe/cancel cycles, verify active cursor/socket/task counts return to baseline. A single test run may miss cumulative leaks; looping many subscriptions detects uncollected resources.

## 23. Common Anti-Patterns

- Cleaning up only in `onComplete`, forgetting error and cancel.
- Creating files/sockets/cursors at publisher build time without a clear owner.
- Sharing a single-use resource across multiple subscribers.
- Treating `cancel()` as a database or remote-service rollback.
- Using `doOnCancel` as the sole cleanup hook when streams can also complete/error.
- Blocking cleanup on event-loop threads.
- Swallowing interrupts and continuing processing.
- Having one subscriber's cancel mistakenly stop a shared hot source.
- Letting retries create new subscriptions after downstream has cancelled.
- Failing to clear buffers/queues or cancel enqueued tasks.
- Logging "cancelled" immediately upon request even though cleanup has not finished.
- Having no timeout for asynchronous cleanup.

## 24. Checklist for Cancellation and Resource Lifecycle Design

1. Who owns each resource: publisher, subscription, operator, or application scope?
2. Are resources created at build time, subscribe time, or upon demand?
3. Can the publisher be subscribed to multiple times; does each subscription get its own resources?
4. Does cancel propagate through all operators, inner publishers, schedulers, and remote boundaries?
5. How long can in-flight work continue after cancellation?
6. Is `cancel()` idempotent and thread-safe?
7. Do completion, error, cancel, and shutdown all pass through cleanup paths?
8. Can cleanup be called concurrently or multiple times?
9. Is cleanup blocking or asynchronous; does it have timeouts and error reporting?
10. How are buffers, queues, timers, tasks, and pooled objects released?
11. When does a shared source disconnect: single subscriber or last subscriber?
12. Are Java Streams closed via try-with-resources when sources hold resources?
13. Are timeouts and deadlines propagated upstream?
14. Do cooperating workers check interruption/cancellation tokens?
15. How are committed side effects recorded, made idempotent, or compensated?
16. Does graceful shutdown have a grace period and a force-cancel deadline?
17. Do metrics distinguish complete, error, cancel, and cleanup failures?
18. Do tests cover early cancel, races, nested publishers, shared sources, and resource leaks?

Cancellation is part of stream semantics and operations. Subscriptions define data demand; cancellation requests upstream to stop; every operator must propagate signals and release state; resources require clear owners and cleanup paths covering completion, error, cancellation, and shutdown. Because cancellation is usually cooperative and can race with running work, systems must distinguish cancel requests from completed cancellation, while handling committed side effects via transactions or separate compensation. When lifecycles are clearly specified, declarative pipelines can stop on time, avoid resource leaks, and preserve correctness even when requests terminate unexpectedly.
