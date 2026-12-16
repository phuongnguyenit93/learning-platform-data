# Subscription Cancellation and Resource Release

In an asynchronous pipeline, a subscriber may no longer need data before the publisher finishes naturally. A user closing a screen, a request timing out, a downstream branch failing, or an application beginning shutdown can all make receiving further data wasteful. In such cases, the subscriber must cancel the subscription (cancellation), and components owning resources must release whatever is no longer in use.

In the Java Flow API, a subscriber receives a Subscription object via onSubscribe. Subscription provides two primary operations: request(n) to signal demand for additional items and cancel() to ask the publisher to stop emitting data to that subscriber. Cancelling a subscription is a lifecycle control signal. It does not automatically close every file, socket, database cursor, or executor in the application; resource release must follow each component's resource ownership.

This lesson belongs to the **Flow and Reactive Streams** chapter of the DATAFLOW_PROGRAMMING module. Its focus is subscription lifecycles, when to cancel, propagating cancellation across operators, closing resources by their proper owners, handling races between cancel and signals, and testing to prevent resource leaks.

## 1. Why Is Subscription Cancellation Needed?

A publisher may emit data continuously or produce data by reading from a resource. If a subscriber is no longer interested yet the publisher keeps working, the system may:
- Continue reading a file or database cursor that nobody uses.
- Hold a socket, connection, or upstream subscription open longer than necessary.
- Continue executing HTTP requests and CPU-intensive computations.
- Keep buffers holding items that downstream has already discarded.
- Retain references to subscribers, callbacks, and object graphs that prevent the garbage collector from reclaiming memory.
- Place unnecessary load on upstream services.
- Prolong shutdown because tasks never receive a stop signal.

Cancellation bounds the lifetime of a data stream to actual need. It is also part of flow control: a subscriber can stop receiving when there is no longer demand, no remaining user, or a result limit has been reached.

For example, a search UI displays only the first 20 results. Once 20 items have been received, the subscriber can cancel so the publisher stops querying or reading further data if the implementation supports source cancellation.

## 2. Basic Flow Lifecycle

The Flow API in the JDK defines four main interfaces:
- Publisher emits items.
- Subscriber receives signals.
- Subscription connects the subscriber to the publisher and controls demand/cancellation.
- Processor acts as both Subscriber and Publisher, capable of transforming streams.

Basic lifecycle:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(n)
    P->>S: onNext(item)
    P->>S: onNext(item)
    S->>P: cancel()
    Note over P,S: Publisher stops emitting for the cancelled subscription
~~~

Key sequence:
1. Publisher calls onSubscribe to provide a Subscription.
2. Subscriber retains the Subscription if it wants to continue receiving data.
3. Subscriber calls request(n) to signal demand.
4. Publisher emits onNext according to protocol and demand.
5. Subscriber may call cancel at any time after receiving the Subscription.
6. Publisher must stop emitting for that subscription and perform cleanup belonging to its ownership.

A subscription represents only the relationship between one publisher and one subscriber. Cancelling one subscriber's subscription does not mean closing the publisher for all other subscribers.

## 3. request(n) and cancel() Have Different Meanings

The two methods on Subscription cannot substitute for each other.

| Operation | Meaning | Stream State |
|---|---|---|
| request(n) with n > 0 | Reports how many additional items the subscriber is ready to receive | Subscription remains active |
| cancel() | Requests stopping data emission to this subscriber | Subscription transitions to cancelled state |
| Not calling request | Creates no additional demand | Publisher must not emit items beyond demand |
| request after cancel | Does not restore a cancelled subscription | Further data should not be expected |

request controls how much data may be emitted. cancel ends the need to receive data. If a subscriber is temporarily unready yet still wants to receive later, it can stop requesting more items and resume requesting once processing catches up. If the subscriber is no longer interested in the stream, it must cancel.

Do not use request(0) or negative numbers to represent cancellation. Under the Reactive Streams protocol, request must take a positive number; an invalid request is a protocol error. Use cancel to terminate a subscription.

## 4. Cancellation Is an Asynchronous Request, Not an Instant Stop Command

Calling cancel does not mean all activity has stopped the instant the method returns. The publisher may currently be:
- Reading an item from the source.
- Executing an onNext callback.
- Waiting on an I/O call that does not support cancellation.
- Submitting a task to an executor.
- Having a signal already queued or in transit to the subscriber.

Therefore, cancellation is typically a cooperative request. The publisher must stop emitting signals within an appropriate time and release resources when possible, while in-flight work may require a cancellation checkpoint or a dedicated abort API.

Do not assume cancel will interrupt the thread executing onNext. Flow.Subscription does not promise which thread invokes signals or that cancel will interrupt that thread. If a blocking operation must stop, the implementation must wire cancellation to the resource's mechanism, such as cancelling an HTTP call, closing a channel, or cancelling a database statement.

## 5. Cancelling a Subscription Does Not Necessarily Send onComplete or onError

onComplete and onError are terminal signals sent by the publisher to notify that the stream ended naturally or failed with an error. A subscriber calling cancel proactively ends the receiving relationship. There is no need to wait for onComplete to confirm cancellation.

After cancel, the subscriber should not expect a terminal signal as an acknowledgment. The publisher is responsible for stopping emission for the cancelled subscription; signals already started or racing with cancellation must be handled according to the protocol and implementation. Thus, subscriber callbacks must remain safe when a signal runs concurrently with a cancel operation from another thread.

If confirmation is needed that a resource has fully closed, provide a separate completion mechanism such as CompletableFuture<Void>, a latch, or a lifecycle callback. Do not assume cancel returning means all asynchronous cleanup is done.

## 6. Who Owns the Resources?

Cancellation is only safe when each resource has a clear owner. A pipeline can contain many kinds of resources:
- Source owns files, sockets, database cursors, or broker consumers.
- Publisher owns buffers, emission tasks, and subscriber registrations.
- Operators own their own state, timers, or queues.
- Subscriber owns resources used to process output, such as writers or transactions opened by the subscriber.
- Executors or schedulers usually belong to application/service scope, not to a single subscription.

Practical rule: the component that opens or creates a resource is generally responsible for closing it, unless ownership is explicitly transferred. When a subscriber cancels, the publisher cleans up upstream resources owned by the publisher. The subscriber cleans up its own local resources. An intermediate operator must clean up its state and propagate cancellation upstream according to its semantics.

Do not close a shared resource just because one subscriber leaves if the publisher or other subscribers still need it. For shared resources, use reference counting, leases, or a higher-level owner managing the lifecycle.

## 7. Subscription.cancel Should Be Idempotent

Cancellation can be requested from multiple places: a user closes a screen, a timeout triggers, a branch fails, or a service begins shutdown. These signals can arrive nearly simultaneously.

A solid implementation treats cancel as an idempotent operation: calling it multiple times does not corrupt state and does not release the same resource multiple times. A common implementation uses AtomicBoolean so only one caller performs cleanup:

~~~java
private final AtomicBoolean cancelled = new AtomicBoolean();

@Override
public void cancel() {
    if (!cancelled.compareAndSet(false, true)) {
        return;
    }

    stopSource();
    closeOwnedResources();
}
~~~

In real code, stopSource and closeOwnedResources need to handle exceptions while avoiding holding locks when invoking external callbacks or waiting on I/O. If cleanup is asynchronous, retain a completion stage so the owner can await it during shutdown.

Cancellation should also be a monotonic state transition: from active to cancelled, never back to active. To receive data again, the subscriber must create a new subscription per the publisher's API.

## 8. Subscriber Proactively Cancelling After a Number of Items

A simple case is a subscriber that only needs a bounded number of items. For example, receiving at most three results and then stopping.

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.atomic.AtomicInteger;

final class FirstThreeSubscriber<T> implements Flow.Subscriber<T> {
    private final int limit;
    private final AtomicInteger received = new AtomicInteger();
    private Flow.Subscription subscription;

    FirstThreeSubscriber(int limit) {
        this.limit = limit;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        System.out.println("received: " + item);

        int count = received.incrementAndGet();
        if (count >= limit) {
            subscription.cancel();
            return;
        }

        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("stream failed: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("stream completed");
    }
}
~~~

The subscriber initially requests one item, then requests the next item only after finishing the current one. Upon reaching the limit, it cancels and generates no further demand.

This illustrative example assumes the publisher follows the protocol and calls onSubscribe exactly once. In a production implementation, handle duplicate subscriptions or cancel calls arriving from other threads; also manage local resources and ensure cleanup on onError, onComplete, or cancel.

## 9. Cleanup When the Stream Ends Naturally or Fails

A subscriber can end along three main paths:
- Publisher calls onComplete after emitting all data.
- Publisher calls onError when the stream terminates due to an error.
- Subscriber calls cancel when it no longer wants data.

If the subscriber opens its own resource to process data, that resource must be closed on all three paths. Do not clean up only in onComplete because errors and cancellation can prevent onComplete from ever being called.

One implementation pattern consolidates cleanup into an idempotent method:

~~~java
private final AtomicBoolean closed = new AtomicBoolean();

private void closeLocalResource() {
    if (!closed.compareAndSet(false, true)) {
        return;
    }

    try {
        localWriter.close();
    } catch (IOException error) {
        reportCloseFailure(error);
    }
}

@Override
public void onError(Throwable error) {
    try {
        reportStreamFailure(error);
    } finally {
        closeLocalResource();
    }
}

@Override
public void onComplete() {
    closeLocalResource();
}

private void cancelSubscription() {
    Flow.Subscription current = subscription;
    if (current != null) {
        current.cancel();
    }
    closeLocalResource();
}
~~~

In real code, subscription should be stored via a thread-safe mechanism if cancel can arrive from a thread other than the callback thread. If closeLocalResource runs concurrently with onNext, determine whether onNext might still be using the writer. You may need to serialize processing and cleanup, or wait for in-flight operations to finish before closing.

## 10. Cancellation Must Propagate Through the Operator Chain

In a Reactive Streams pipeline, the final subscriber may register with operator B; B subscribes to operator A; A connects to the source publisher.

~~~mermaid
flowchart LR
    S["Source"] --> A["Operator A"]
    A --> B["Operator B"]
    B --> D["Downstream subscriber"]
    D -. "cancel" .-> B
    B -. "cancel upstream" .-> A
    A -. "cancel upstream" .-> S
~~~

When downstream cancels, operator B must stop emitting output downstream, release buffers/state owned by B, and propagate cancellation upstream if no processing demand remains. Operator A must do the same for the source.

If an operator merely stops calling onNext downstream yet keeps requesting unboundedly from upstream, the source may continue reading and producing data that is discarded. This wastes CPU, I/O, and memory.

For operators with multiple upstreams (such as merge or combineLatest), cancellation semantics must be clear: when downstream cancels, the operator typically must cancel all upstream subscriptions it owns. If an upstream is shared with another branch, cancellation must follow the implementation's ownership and sharing policy.

## 11. Processor Has Two Sides to Manage

Flow.Processor is both a Subscriber on the upstream side and a Publisher on the downstream side. It can receive data, transform it, and emit results.

Because it has two sides, a processor must handle:
- Downstream cancel: stop or reduce receiving from upstream, clean up buffers and state.
- Upstream onComplete: complete downstream exactly once, then clean up.
- Upstream onError: propagate error downstream per policy, then clean up.
- Downstream request: emit only according to received demand.
- Cancel before upstream onSubscribe: record state so the subscription is cancelled immediately when received.
- Multiple downstream subscribers: explicitly define broadcast, multicast, or single-subscriber semantics.

A processor must not assume cancellation from downstream always arrives after upstream has subscribed. Asynchronous callbacks can create races; state must be stored to handle the two sides establishing connections in different orders.

## 12. Cancelling While onNext Is Running

A subscriber may receive cancel from a UI thread or request timeout while another thread is running onNext. Therefore, a resource could be closed right while the callback is still using it.

There are three common strategies:
1. **Serialized callbacks and cleanup:** use an executor/serial queue so onNext and close run sequentially.
2. **Cooperative cancellation:** onNext checks a cancelled flag at safe points and stops processing.
3. **In-flight tracking:** count running callbacks; cancel prevents new callbacks and waits for current callbacks to finish before closing resources.

No single strategy fits every resource. If closing a socket wakes up a blocking read, you may proactively close it right away. If closing a writer while writing, you may need to drain or wait for the write operation to complete.

Do not hold a synchronized lock while calling user callbacks or performing blocking I/O. Doing so can cause a deadlock if the callback calls back into the subscription or cleanup.

## 13. Resource Lifecycle by Source Type

Cancellation is only a signal. How resources are released depends on what the publisher or operator uses.

| Resource | Typical Cleanup | Things to Watch Out For |
|---|---|---|
| File/channel | Close stream, reader, or channel | Do not close before an active reading callback finishes if unsafe |
| Database cursor | Close ResultSet/cursor and statement | May need to cancel the query before closing the cursor |
| HTTP request | Call cancel on request handle or reactive client | Cancelling CompletableFuture does not guarantee socket/request stops |
| Message broker consumer | Pause/close consumer or unsubscribe | Offset commit/ack must follow its own policy |
| Timer/scheduled task | Cancel ScheduledFuture or timer handle | Callback may have already started running |
| Queue/buffer | Stop producer, drain, or discard per policy | Must bound memory and decide how to handle remaining items |
| Executor | Stop submitting, shutdown, or cancel owner-managed tasks | Do not shut down a shared pool from one subscription |
| Temporary file | Close handle and delete file when no consumers remain | Watch out for files referenced by other consumers |

A subscriber should not attempt to close every resource it sees. Identify the resource owner and ownership transfer contracts. For example, a publisher reading a file owns the file stream; the subscriber only owns the writer it opened itself to write results.

## 14. Closing Resources Synchronously with try-with-resources

In a synchronous pipeline reading a file, try-with-resources is a simple way to close the resource when traversal finishes or throws an exception:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    lines.filter(line -> line.contains("WARN"))
            .forEach(this::process);
}
~~~

This is a synchronous pull model: the calling thread traverses data and the try block ends after traversal finishes. When moving to an asynchronous Publisher, the try-with-resources scope often ends before the publisher finishes reading if emission tasks still run on another executor.

Do not write code like this:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    publisher.submit(reader.readLine());
}
~~~

A resource must live long enough for the entire computation using it. With an asynchronous publisher, the owner needs to close the resource when the source completes, errors, or the last subscription cancels; a completion stage can be used to represent when cleanup actually finishes.

## 15. Closing a Publisher Differs from Cancelling a Subscription

These are two actions with different scopes:

- **Subscription.cancel():** stops emission to one specific subscriber.
- **Publisher.close():** for publishers supporting AutoCloseable such as SubmissionPublisher, closes the publisher and signals completion to active subscribers per its contract.
- **Publisher.closeExceptionally(error):** terminates the publisher with an error and propagates terminal errors to active subscribers.

If a SubmissionPublisher has multiple subscribers, one subscriber cancelling should not close the publisher because other subscribers may still need data. Conversely, application shutdown may close the publisher after the source stops receiving new data.

Not every Flow.Publisher has close(). Flow.Publisher only defines subscribe; source lifecycle and close methods depend on the implementation.

## 16. SubmissionPublisher and Cancellation

SubmissionPublisher is the asynchronous publisher implementation in the JDK. It manages subscriber registrations, per-subscriber buffers, and uses an Executor to distribute signals.

A subscriber can cancel the subscription received in onSubscribe. This stops delivery for that subscriber. The publisher remains alive and can continue serving other subscribers.

The application can call close when no new data will be emitted. close does not replace cleanup of external resources the application uses to generate items. If the publisher pulls data from a database cursor, the application must still ensure the cursor is closed when the source completes or is cancelled.

SubmissionPublisher has bounded per-subscriber buffers. submit can wait when a buffer is full; offer allows choosing how to handle situations where enqueueing cannot happen immediately. This is an implementation buffer/demand mechanism, not a durable queue. Buffered data is not guaranteed to survive process restarts.

## 17. Coordinating Cancellation with CompletableFuture

A publisher may use CompletableFuture to execute an asynchronous request per item. When the subscription cancels, the publisher should stop creating new requests and attempt to cancel running requests if the client supports it.

However, calling cancel on a CompletableFuture does not guarantee stopping the underlying work. CompletableFuture.cancel(true) carries no general guarantee that actual computation or I/O tasks will be interrupted. Behavior depends on how the future was created and the resource API called.

A management pattern:
- Keep the actual cancellation handle of the HTTP/database client.
- Tie that handle to the subscription lifecycle.
- On cancel, prevent generating new requests.
- Call cancel on in-flight handles.
- Clean up buffers and callback registrations.
- Track completion to confirm resources have closed.

If using a shared future across multiple subscribers, do not cancel that future when one subscriber leaves if other subscribers still need the result. Reference counting or per-subscriber requests may be needed.

## 18. Cancellation in Operators with Multiple Upstreams

A merge operator may subscribe to multiple publishers. When downstream cancels, the operator typically must cancel all upstream subscriptions it owns and clean up queues holding items.

A combineLatest operator may keep the latest value from each upstream. On cancel, it needs to clear those references so the object graph can be reclaimed. If one upstream completes normally, the operator may still need the remaining upstreams depending on semantics; however, when downstream cancels, the entire operator has no consumer left.

A zip operator may hold an item from upstream A while waiting for upstream B. On cancel, buffered items must be released. If items hold resource handles, close them per the ownership contract.

Do not propagate cancel blindly through a shared publisher. If an operator subscribes to a source shared across multiple branches, the source needs to know which subscribers still need data. A cancelled subscription should only release its own private resources; the shared source stops only when the policy owner decides.

## 19. Graceful Shutdown and Forced Shutdown

Application shutdown typically requires two phases.

**Graceful shutdown**
1. Stop accepting new requests or events.
2. Stop creating new subscriptions.
3. Allow in-flight work to finish within a deadline.
4. Close publishers/sources to send terminal signals if appropriate.
5. Cancel remaining active subscriptions when the deadline expires.
6. Close resources and executors owned by the service.

**Forced shutdown**
1. Mark the service as stopping.
2. Cancel remaining subscriptions.
3. Abort requests/timers/tasks that have cancellation handles.
4. Close resources to wake up blocking operations if necessary.
5. Record incomplete work for retry/replay per policy.
6. Wait for cleanup within a final timeout.

Do not call shutdownNow on an application-wide shared executor just because one subscriber was cancelled. The executor is an application- or service-level resource, not a private resource of one subscription unless created specifically for that subscription.

## 20. Cancellation and Message Acknowledgment

In event-driven systems, cancelling a subscription and acknowledging a message are two different concepts.

Cancel means the subscriber no longer wants to receive data on the subscription. Acknowledgment means a message has been processed or confirmed to the broker per protocol. Cancelling a subscription does not automatically commit offsets or ACK in-flight messages.

Determine:
- Will received-but-unfinished messages be redelivered?
- Are offsets committed per message or per batch?
- On cancel, are received-but-unprocessed buffers kept, discarded, or returned?
- Can retries repeat side effects?
- Can consumer group rebalancing occur while callbacks are running?

With durable brokers, cancellation usually must coordinate with closing the consumer, committing/seeking offsets, and handling in-flight messages. Reactive Streams demand does not replace broker durability or acknowledgment protocols.

## 21. Java 17 Example: Subscriber Cancelling After Three Items

The following program uses SubmissionPublisher to emit integers. The subscriber requests only one item at a time and cancels itself after receiving three items. ResourceHandle represents a local resource owned by the subscriber; it is closed on cancel, onError, or onComplete and is closed only once.

~~~mermaid
flowchart LR
    P["SubmissionPublisher"] --> S["LimitSubscriber"]
    S -->|request 1| P
    S -->|cancel after 3| P
    S --> R["Close local resource"]
~~~

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class CancellationDemo {
    static final class ResourceHandle implements AutoCloseable {
        private final AtomicBoolean closed = new AtomicBoolean();

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                System.out.println("subscriber resource closed");
            }
        }
    }

    static final class LimitSubscriber
            implements Flow.Subscriber<Integer> {
        private final int limit;
        private final AtomicInteger received = new AtomicInteger();
        private final AtomicBoolean stopped = new AtomicBoolean();
        private final AtomicReference<Flow.Subscription> subscription =
                new AtomicReference<>();
        private final ResourceHandle resource = new ResourceHandle();

        LimitSubscriber(int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException("limit must be positive");
            }
            this.limit = limit;
        }

        @Override
        public void onSubscribe(Flow.Subscription incoming) {
            if (!subscription.compareAndSet(null, incoming)) {
                incoming.cancel();
                return;
            }

            if (stopped.get()) {
                incoming.cancel();
                closeResource();
                return;
            }

            incoming.request(1);
        }

        @Override
        public void onNext(Integer item) {
            if (stopped.get()) {
                return;
            }

            System.out.println("received " + item);
            int count = received.incrementAndGet();

            if (count >= limit) {
                cancel();
                return;
            }

            Flow.Subscription current = subscription.get();
            if (current != null && !stopped.get()) {
                current.request(1);
            }
        }

        @Override
        public void onError(Throwable error) {
            if (stopped.compareAndSet(false, true)) {
                System.err.println("publisher failed: " + error);
                subscription.set(null);
                closeResource();
            }
        }

        @Override
        public void onComplete() {
            if (stopped.compareAndSet(false, true)) {
                System.out.println("publisher completed");
                subscription.set(null);
                closeResource();
            }
        }

        void cancel() {
            if (!stopped.compareAndSet(false, true)) {
                return;
            }

            Flow.Subscription current = subscription.getAndSet(null);
            if (current != null) {
                current.cancel();
            }
            closeResource();
        }

        private void closeResource() {
            resource.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>()) {
            LimitSubscriber subscriber = new LimitSubscriber(3);
            publisher.subscribe(subscriber);

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();
            publisher.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
~~~

Save as **CancellationDemo.java**, compile with **javac CancellationDemo.java**, and run with **java CancellationDemo** on Java 17 or later.

Typical output:

~~~text
received 1
received 2
received 3
subscriber resource closed
~~~

Signal order is serialized by the publisher for a single subscriber; the program does not need to request the fourth item after reaching the limit. The publisher is closed in try-with-resources in main, while the subscriber's local resource is closed in cancel. These two lifecycles are independent.

## 22. Why Must Cleanup Be Idempotent?

In the example, cancel uses AtomicBoolean so only one caller performs cleanup. onError and onComplete also transition the subscriber to the stopped state and call the same closeResource.

Races can occur:
- User cancels at the same time the publisher calls onError.
- Shutdown cancels the subscription while onComplete is running.
- Two components call cancel nearly simultaneously.
- onSubscribe arrives after the application has already requested stopping.

Idempotent cleanup allows all termination paths to converge on one resource-closing function without double-closing. However, idempotency does not solve concurrent usage of the resource. Serialization, short locks, or in-flight counters may still be needed depending on the resource.

## 23. Example Publisher Owning a Source Resource

A publisher reading a file or cursor must tie closing the source to the subscription lifecycle. Conceptual pattern:

~~~text
onSubscribe:
    create subscription and transfer source ownership to it

request(n):
    if cancelled or terminated:
        return
    read and emit no more than current demand
    if source reaches end:
        signal onComplete
        close source

cancel:
    atomically mark cancelled
    stop scheduling new reads
    cancel in-flight read if supported
    close source when no callback is using it

onError(error):
    atomically mark terminated
    signal onError once
    close source
~~~

This is pseudocode describing responsibilities, not a complete Reactive Streams implementation. A real Publisher must also comply with demand rules, signal serialization, invalid request handling, avoiding recursive synchronous emission causing stack growth, and ensuring safe cancel/onNext races.

Do not close the source directly from the subscriber if the publisher is the owner of the source. The subscriber only calls cancel; the publisher or subscription implementation is responsible for stopping reads and closing the file/cursor it opened.

## 24. Testing Cancellation

Cancellation often involves races and is hard to verify with tests relying solely on Thread.sleep. Use fake Publishers/Subscriptions that can control signals and verify critical actions.

Cases to test:
1. Subscriber cancels immediately after onSubscribe.
2. Subscriber cancels after receiving one item.
3. Cancel is called multiple times, yet cleanup runs only once.
4. onError and cancel occur nearly simultaneously.
5. onComplete and cancel occur nearly simultaneously.
6. Cancel arrives before onSubscribe.
7. Publisher emits no further items after cancellation is processed.
8. In-flight callbacks finish before resources close if policy requires.
9. Operators propagate cancel upstream.
10. Cancelling one subscriber does not stop other subscribers on a shared publisher.
11. Resources close when the source completes naturally.
12. Resources close when the source errors.

Example testing that a Subscription receives cancel:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
AtomicInteger closeCount = new AtomicInteger();

Flow.Subscription fakeSubscription = new Flow.Subscription() {
    @Override
    public void request(long n) {
        // Test does not need to emit data.
    }

    @Override
    public void cancel() {
        cancelled.set(true);
    }
};

fakeSubscription.cancel();
fakeSubscription.cancel();

assert cancelled.get();
~~~

Production tests should use fake Subscriptions counting cancel invocations, fake resources counting close invocations, and latches to synchronize threads. Assert invariants rather than relying on sleep durations.

## 25. Metrics to Detect Resource Leaks

A system with good cancellation can still leak resources if one branch forgets to propagate cancel or cleanup gets stuck.

Monitor:
- Active subscriptions per publisher/operator.
- Cancelled subscription count.
- Time from cancel request to cleanup completion.
- Open file descriptors, sockets, and database connections.
- In-flight requests after subscriber cancellation.
- Buffer occupancy and discarded item count.
- Live tasks/timers remaining after shutdown.
- Cleanup failure count.
- Subscribers that emit no signals for a long time while still holding resources.

A useful metric is cancellation cleanup latency: the duration from when cancel is requested until the resource is actually closed. If latency climbs, the source may be blocking, callbacks may be uncooperative, or cancellation may not be propagating upstream.

## 26. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Cleaning up only in onComplete | Resources leak on cancel or onError | Clean up on every terminal path |
| Thinking cancel closes all resources | Files/sockets/databases stay open | Resource owners must execute cleanup |
| Closing publisher when one subscriber cancels | Other subscribers lose data | Cancel only the specific subscription |
| Thinking cancel interrupts the onNext thread | Blocking callbacks keep running | Provide cancellation hooks for actual I/O |
| Calling close multiple times uncontrolled | Double-close or state corruption | Idempotent cleanup |
| Closing resources while callbacks use them | Races, read/write errors | Serialize or wait for in-flight callbacks |
| Operator does not propagate cancel | Upstream keeps generating discarded data | Propagate cancellation upstream |
| Cancelling a shared future when one consumer leaves | Other consumers are affected | Manage ownership/reference counting |
| Shutting down a shared executor | Breaks other services | Only application/service owners shut it down |
| Treating cancel as message ACK | Message loss or duplicate processing | Manage offsets/ACKs per broker protocol |
| Using Thread.sleep to test races | Flaky tests | Use latches, barriers, and fake subscriptions |
| Not measuring cleanup completion | Prolonged leaks go unnoticed | Track active resources and cleanup latency |

## 27. Cancellation Design Process

When building a publisher, operator, or subscriber, determine:

1. Who opens the source and who owns the resources?
2. Which subscription has authority to close those resources?
3. From which threads can the subscriber cancel?
4. Can onNext run concurrently with cancel?
5. Does cancellation need to interrupt or abort I/O requests?
6. Are there tasks/timers/queues to stop or drain?
7. How many upstream subscriptions does the operator need to cancel?
8. Is the source shared with other subscribers?
9. On complete/error, where are resources closed?
10. Is cleanup idempotent and does it have a completion signal?
11. What is the shutdown deadline?
12. Do in-flight messages need ACK, retry, or replay?

A clear lifecycle typically has states: ACTIVE, CANCELLING, TERMINATED. ACTIVE allows receiving demand and emitting data. CANCELLING prevents new work, cancels upstream, and waits for necessary cleanup. TERMINATED confirms resources belonging to the subscription are released or cleanup failures are recorded.

You do not strictly have to use those exact three enum values in code. What matters is that state transitions are monotonic, thread-safe, and have a single owner responsible for completing cleanup.


## 28. Practice Exercise

A service reads events from a broker and emits via a Publisher to two subscribers:
- Subscriber A updates a dashboard.
- Subscriber B writes data to an analytics warehouse.
- The dashboard can be closed at any time.
- The broker consumer and connection are managed by the publisher.
- Each subscriber has its own buffer.
- On application shutdown, the system must stop accepting new events and release resources.

**Questions:**

1. When the dashboard closes, which method should subscriber A call?
2. Should A cancelling close the broker consumer? Why?
3. While subscriber B remains active, should the publisher continue reading events?
4. When both subscribers cancel, what can the owner do with the broker consumer?
5. If B's onNext is writing a batch when shutdown occurs, how should coordination work?
6. If the broker delivered a message but B has not committed the offset yet, does cancellation automatically commit it?
7. What cleanup should onComplete, onError, and cancel all invoke?
8. How do you guarantee the connection is not closed twice?
9. What metrics help detect a consumer still active after shutdown?
10. If B uses the application's shared executor, who has authority to shut down that executor?

**Suggested Answers:**

1. A calls cancel on the Subscription it received in onSubscribe.
2. No. The publisher still has subscriber B; the broker consumer is a shared resource owned by the publisher.
3. Yes, if B still needs data and the publisher's policy continues the source while at least one subscriber remains.
4. The publisher owner can stop the source, cancel the broker subscription, and close the consumer and connection after handling in-flight messages per policy.
5. Stop accepting new batches, wait for or cancel the current batch within a deadline, then close resources after the callback finishes.
6. No. Commit/ACK is a separate broker protocol.
7. Clean up resources belonging to the subscriber/operator/publisher according to ownership, with each owner closing only its own resources.
8. Use atomic/idempotent close state and a single owner.
9. Monitor active subscriptions, in-flight callbacks, open connections, and cleanup latency after shutdown.
10. The application/service owner manages the shared executor, not subscriber B.

### Key Takeaways

**Subscription.cancel() ends a single subscriber's need to receive data; it does not automatically close the entire publisher or every resource in the application.** Publishers/operators must propagate cancellation upstream and close sources, buffers, timers, or requests that they own. Subscribers must clean up local resources on cancel, onError, or onComplete. Cancellation designs must be idempotent, race-safe, and clearly distinguish cancellation from demand, terminal signals, ACKs, and application shutdown. Test cleanup across all termination paths and measure the time from cancel until resources are actually released.
