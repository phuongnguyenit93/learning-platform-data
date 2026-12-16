# Subscription, Data, Error, and Completion Signals

## Lesson Objectives

In **Dataflow Programming**, operators exchange data over the edges of a graph. With asynchronous streams, both sides need a protocol to agree on when the consumer is ready to receive data, how many items the producer is allowed to emit, how errors are propagated, and when the stream ends. Java provides `java.util.concurrent.Flow` since Java 9 with Reactive Streams–compatible abstractions. Flow standardizes in the JDK the same Publisher/Subscriber/Subscription model used by Reactive Streams; libraries such as Reactor or RxJava provide higher-level operators and runtimes.

This protocol centers on four signals from Publisher to Subscriber:

- `onSubscribe`: the Publisher provides a Subscription so the Subscriber can control the stream.
- `onNext`: the Publisher emits a data item.
- `onError`: the Publisher notifies that the stream terminated due to an error.
- `onComplete`: the Publisher notifies that the stream terminated normally.

The Subscriber sends requests back via `Subscription.request(n)` to express demand and calls `Subscription.cancel()` to ask to stop receiving data. This is a flow-control mechanism, not data messages.

After this lesson, learners will be able to:

- Identify Publisher, Subscriber, Subscription, and Processor.
- Describe the order and meaning of the four signals in the Flow protocol.
- Use request(n) to express demand and backpressure.
- Distinguish terminal signals onError/onComplete from cancellation.
- Understand limits on the number of onNext calls permitted by demand.
- Handle exceptions, timeouts, and cancellation in streams.
- Use SubmissionPublisher to emit data asynchronously.
- Design Subscribers that process data and update demand safely.
- Test signal ordering, demand, errors, and completion.

## 1. Four Components of the Flow API

The Java Flow API defines four core abstractions:

| Component | Role |
|---|---|
| `Flow.Publisher<T>` | Emits items of type T to Subscribers |
| `Flow.Subscriber<T>` | Receives subscription, data, and terminal signals |
| `Flow.Subscription` | Connects a Publisher with a Subscriber; manages demand and cancellation |
| `Flow.Processor<T,R>` | Acts as both an input Subscriber of type T and an output Publisher of type R |

General model:

~~~mermaid
flowchart LR
    P["Publisher<T>"] -->|"onSubscribe / onNext / onError / onComplete"| S["Subscriber<T>"]
    S -->|"request(n) / cancel()"| P
    P2["Upstream Publisher"] --> PR["Processor<T,R>"]
    PR -->|"publish R"| D["Downstream Subscriber<R>"]
~~~

The Publisher owns the data source or emission logic. The Subscriber consumes the data. The Subscription is the control channel between the two sides. A Processor can receive data, transform it, and emit new data.

### Publisher

Publisher provides the method:

~~~java
void subscribe(Flow.Subscriber<? super T> subscriber);
~~~

When the application calls `subscribe`, the Publisher establishes a subscription relationship. The Publisher must call `onSubscribe` on the Subscriber before sending any other signals on that relationship.

A Publisher can support multiple Subscribers. Each Subscriber has its own Subscription and demand; one Subscriber's consumption speed can differ from another's.

### Subscriber

Subscriber receives four callbacks:

~~~java
public interface Flow.Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
~~~

The Subscriber typically saves the Subscription in `onSubscribe`, then calls `request(n)` to allow the Publisher to emit data.

### Subscription

Subscription has two operations:

~~~java
public interface Flow.Subscription {
    void request(long n);
    void cancel();
}
~~~

`request(n)` requests n additional items. `cancel()` asks the Publisher to stop emitting to that Subscriber. Cancellation is a control signal from the Subscriber to the Publisher.

### Processor

`Flow.Processor<T,R>` extends both `Subscriber<T>` and `Publisher<R>`. A Processor can perform map, filter, buffer, or another stream transformation. When building a Processor, you need to translate downstream demand into upstream demand, manage buffers, and propagate terminal signals per the protocol.

## 2. Signal Sequence of a Subscription

A basic successful flow:

~~~mermaid
sequenceDiagram
    participant App
    participant P as Publisher
    participant S as Subscriber
    App->>P: subscribe(S)
    P->>S: onSubscribe(subscription)
    S->>P: request(3)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    P->>S: onComplete()
~~~

Conceptual order:

1. Application calls `publisher.subscribe(subscriber)`.
2. Publisher sends `onSubscribe(subscription)`.
3. Subscriber decides initial demand with `request(n)`.
4. Publisher sends at most the requested number of `onNext` signals.
5. When the source finishes normally, Publisher sends `onComplete`.
6. If a terminal error occurs, Publisher sends `onError` instead of `onComplete`.

The Publisher may emit fewer items than current demand. Demand is the maximum the Subscriber permits, not a promise that the Publisher must emit that full number of items.

### onSubscribe Must Come First

A Subscriber must not receive `onNext`, `onError`, or `onComplete` before `onSubscribe`. `onSubscribe` must also only be sent once per Subscription.

Subscribers typically call `request` right inside `onSubscribe`. Without requesting, the Publisher must not emit `onNext` to that Subscriber, even if the source already has data.

### Signals Are Serialized

Signal invocations to the same Subscriber must be serialized per the protocol; the Publisher does not call `onNext` concurrently on the same Subscriber. This lets the Subscriber update internal state without assuming callbacks for the same subscription run in parallel.

However, different Subscribers may receive signals on different threads. Subscriber callbacks may also run on an executor chosen by the Publisher. Do not assume callbacks always run on the thread that called `subscribe` or `request`.

## 3. onSubscribe: Establishing Control

`onSubscribe` carries the Subscription. This is when the Subscriber:

- Stores the Subscription for later use.
- Registers initial demand.
- Checks application state before receiving data.
- May call cancel immediately if data is no longer needed.

Example:

~~~java
public final class PrintSubscriber
        implements Flow.Subscriber<String> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Completed");
    }
}
~~~

The Subscriber requests one item initially and requests one more after finishing each item. This creates small demand and ties receiving further data to consumption progress.

In production code, handle the case where a Subscriber receives multiple onSubscribe calls due to an implementation bug by cancelling the redundant subscription. Under the standard protocol, a Publisher calls it only once per subscription.

## 4. request(n): Demand and Backpressure

`request(n)` expresses how many additional items the Subscriber is ready to receive. The Publisher must not emit more `onNext` signals than total requested demand.

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: Current demand is 0
    S->>P: request(1)
    P->>S: onNext(C)
~~~

### Demand Is Cumulative

If a Subscriber calls `request(2)` and then `request(3)` before receiving enough items, total demand increases by 5. Demand is not a value that replaces the previous request.

Publishers must handle accumulation safely and avoid overflow; under the protocol, demand saturates at `Long.MAX_VALUE`. This value is commonly used as effectively unbounded demand.

### request Must Be Positive

`request(n)` with n less than or equal to 0 is a protocol violation. The Subscription must signal an error via `onError` with `IllegalArgumentException` according to Flow/Reactive Streams rules.

A Subscriber should not call request with 0 to "pause". To pause, simply stop requesting more until ready.

### Demand Is Not Queue Capacity

Demand describes how many items the Subscriber allows the Publisher to send. Queue capacity describes how much data the runtime can buffer. A Publisher may need an internal buffer, yet must still honor demand when emitting `onNext`.

### request(1) or Batch Requests?

| Strategy | Advantage | Trade-off |
|---|---|---|
| request(1) after each onNext | Closely tracks consumer speed | Many request calls |
| request(batchSize) | Reduces control overhead | May buffer more items |
| request(Long.MAX_VALUE) | Simple, high throughput | Effectively bypasses demand-based throttling at the Subscriber |

Choose based on processing cost, latency, and memory limits. If each item takes a long time to process, request(1) may fit; if processing in batches, batch requests can be more efficient.

## 5. onNext: Data Signal

`onNext(item)` delivers a data item to the Subscriber. The number of onNext calls must not exceed granted demand.

The Subscriber should:

- Process the item in reasonable time.
- Not hold references to payloads longer than necessary.
- Update demand when ready to receive more.
- Not arbitrarily throw exceptions out of the callback.
- Protect state or offload heavy work to a controlled processing mechanism.

### Synchronous Processing in onNext

If processing occurs directly in the callback, the Publisher may be slowed down while the callback has not returned. This can provide natural backpressure, though a long-blocking callback can tie up the emitting thread.

### Offloading Heavy Work to Workers

If onNext enqueues an item into a worker queue and immediately requests more, the Subscriber may receive data faster than workers process it. In that case, the worker queue must be bounded and the Subscriber should only request more when capacity remains. If the queue is unbounded, requesting immediately defeats backpressure.

### Ordering

For a single subscription, the Publisher emits onNext signals in the established signal order. However, if the Subscriber dispatches each item to multiple parallel workers, work completion order may differ from onNext order. If output order must be preserved, process sequentially or use sequence numbers/a reorder buffer.

## 6. onError: Terminal Error Signal

`onError(Throwable)` notifies that the Publisher cannot continue emitting data per the contract. This is a terminal signal.

~~~mermaid
flowchart TD
    P["Publisher processing"] --> D{"Outcome"}
    D -->|"Success item"| N["onNext(item)"]
    D -->|"Terminal failure"| E["onError(error)"]
    N --> P
    E --> T["Subscription terminated"]
~~~

After onError:

- No more onNext may be sent.
- onComplete must not be sent.
- That subscription has terminated.
- To retry, the application typically creates a new subscription/operation per a retry policy.

### onError Differs from Processing Errors Inside the Subscriber

onError is an error emitted by the Publisher. If code inside Subscriber.onNext throws an exception, that is an error from the consumer callback side and you should not assume the Publisher will automatically convert that exception into onError.

The Subscriber should catch processing errors itself:

1. Record the error with an appropriate event ID/correlation ID.
2. Cancel the subscription if it cannot continue safely.
3. Route the failed item to an error handler or DLQ per contract.
4. Do not request more if the worker or error path is already full.

### Retry Is Not Part of the Four Signals

The Flow API does not define a retry operator. Retry is a policy at the application or stream library layer. When retrying a Publisher, decide how to create a new subscription, where to replay from, how to preserve event identity, and how to avoid duplicating side effects.

Do not infinitely retry permanent errors such as invalid schemas. For transient errors, use max attempts, deadlines, backoff, and jitter.

## 7. onComplete: Normal Completion Signal

`onComplete()` notifies that the Publisher has finished emitting data normally. This is also a terminal signal.

After onComplete:

- No further onNext.
- No subsequent onError on the same subscription.
- The Subscriber can flush batches or finalize reporting.
- Resources tied to the subscription should be released.

### Completion Does Not Depend on Demand

Terminal signals such as onComplete and onError do not consume demand. A Publisher can send a terminal signal when demand is 0, provided the protocol and signal order are preserved.

### Empty Stream

A Publisher with zero items must still call onSubscribe and then onComplete. The Subscriber does not need to request items to receive the completion signal.

### Completion Differs from Idle

Not receiving onNext for some period does not mean the stream has completed. The stream may simply be idle or waiting for data. Only onComplete indicates normal termination of the subscription.

## 8. cancel(): Requesting Subscription Cancellation

The Subscriber calls `subscription.cancel()` when it no longer wants to receive data:

- User stops the job.
- Deadline expires.
- Another branch makes the result unnecessary.
- Subscriber runs out of capacity or resources.
- Application closes the pipeline.

Cancellation is a one-way request from Subscriber to Publisher. It is neither onComplete nor onError.

### Cancellation Is Not a Terminal Callback

After cancel, the Subscriber should not wait for onComplete or onError to confirm cancellation. The Publisher must stop emitting signals within a reasonable time per the protocol, though signals already scheduled or in-flight may race with the cancel call. The Subscriber must tolerate a callback running at the time of cancellation and not start new side effects after cancellation has been observed.

### Cancellation and Side Effects

Cancel does not roll back committed side effects. If the Publisher is calling a database, sending a request, or writing a file, the underlying client must support cancellation or timeouts. If the commit outcome is unknown, use idempotency keys and recovery to avoid duplicates.

### Cleanup

When cancelling, the Subscriber/Publisher needs to release:

- Subscriptions and registrations.
- Unused buffers.
- Timers and scheduled tasks.
- Network requests that support cancellation.
- Temporary resources or state.

Cleanup must be safe when called multiple times and must not block the signal thread for a long time.

## 9. Protocol Rules and Important Invariants

| Rule | Meaning |
|---|---|
| onSubscribe before other signals | Subscriber receives Subscription before data or terminal signals |
| One onSubscribe per subscription | Do not establish multiple times on the same relationship |
| onNext does not exceed demand | Publisher honors request(n) |
| onError/onComplete are terminal | Only one terminal outcome per subscription |
| No onNext after terminal | Stream has ended |
| Signals are serialized | Do not call signals concurrently on the same Subscriber |
| request(n) must be positive | n <= 0 is a protocol error |
| cancel is best-effort | Do not assume underlying operations stop immediately |

### A Single Terminal Signal

~~~text
Valid:
  onSubscribe
  onNext(A)
  onNext(B)
  onComplete

Valid:
  onSubscribe
  onNext(A)
  onError(exception)

Invalid:
  onSubscribe
  onComplete
  onNext(A)
~~~

After a terminal signal, the Publisher must not emit further signals for that subscription.

### Subscriber Callbacks Should Not Throw Exceptions Outward

Subscribers should handle exceptions arising in onNext/onSubscribe themselves. If a callback throws an exception, that violates expected Subscriber behavior; do not rely on all Publishers handling it identically. You can cancel the subscription and route the error to an application error channel.

## 10. SubmissionPublisher in Java 17

`SubmissionPublisher<T>` is an implementation of `Flow.Publisher<T>` in the JDK. It emits data asynchronously to Subscribers using an Executor and a per-Subscriber buffer.

Initialization example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 32);
~~~

Common operations:

- `subscribe(subscriber)`: registers a Subscriber.
- `submit(item)`: emits item to current Subscribers; may block when a Subscriber's buffer is full.
- `offer(item, timeout, unit, onDrop)`: tries to emit with a wait timeout and drop handler.
- `close()`: terminates normally, sending onComplete after already-submitted items.
- `closeExceptionally(error)`: terminates due to error, sending onError.

SubmissionPublisher is not a durable message broker. Items are only emitted to currently registered Subscribers; it does not store history for late Subscribers to replay old data.

### Buffers and Slow Subscribers

Each Subscriber has its own buffer. If a Subscriber consumes slowly, its buffer can fill and affect submit/offer according to policy. With multiple Subscribers, monitor lag and decide whether drops are permitted.

Do not use `offer` with a drop handler to silently discard critical business data. If event loss is not permitted, you need backpressure or a durable source for replay.

### close and closeExceptionally

- `close` indicates the source finished normally.
- `closeExceptionally` indicates the source finished with an error.
- Once the Publisher is closed, do not continue submitting new data.
- Subscribers receive the terminal signal after previously queued items are processed according to the publisher's semantics.

Example terminating with an error:

~~~java
publisher.submit("record-1");
publisher.closeExceptionally(
    new IllegalStateException("upstream source failed")
);
~~~

Subscribers receive the previously submitted items in order, followed by onError instead of onComplete. If the source simply finishes normally, call close so Subscribers receive onComplete.

## 11. Java 17: Subscriber Requesting One Item at a Time

The following example emits 10 integers using SubmissionPublisher. The Subscriber requests one item initially, then requests one more after each onNext. CompletableFuture notifies the main thread when the Subscriber receives onComplete or onError.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowSignalsDemo {
    static final class OneByOneSubscriber
            implements Flow.Subscriber<Integer> {

        private final CompletableFuture<Void> completion;
        private Flow.Subscription subscription;

        OneByOneSubscriber(CompletableFuture<Void> completion) {
            this.completion = completion;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (this.subscription != null) {
                subscription.cancel();
                return;
            }
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            try {
                System.out.println("onNext: " + item);
                // Request the next item only after finishing this one.
                subscription.request(1);
            } catch (RuntimeException error) {
                subscription.cancel();
                completion.completeExceptionally(error);
            }
        }

        @Override
        public void onError(Throwable error) {
            completion.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            System.out.println("onComplete");
            completion.complete(null);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CompletableFuture<Void> completion = new CompletableFuture<>();

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 8)) {

            publisher.subscribe(new OneByOneSubscriber(completion));

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();
            completion.get(5, TimeUnit.SECONDS);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### Observed Sequence

1. Application subscribes the Subscriber.
2. SubmissionPublisher calls onSubscribe asynchronously via the executor.
3. Subscriber calls request(1).
4. Publisher sends onNext(1).
5. Subscriber finishes processing and calls request(1) again.
6. Subsequent items are emitted according to demand.
7. Application closes the Publisher after submitting all 10 items.
8. After submitted items are processed, Subscriber receives onComplete.

The log order of onNext for a single Subscriber follows the emission order of the subscription. When callbacks run is asynchronous, so do not assume they run on the main thread.

### Why Use CompletableFuture completion?

SubmissionPublisher emits signals on the executor. If main exits right after close, the application might terminate before callbacks are observed. The completion future in the example lets main wait for the terminal signal with a finite timeout.

### Limitations of the Example

- Data resides in memory; a process crash can lose unprocessed items.
- The example has no source offset or checkpoint.
- The Subscriber performs trivial processing and requests one item at a time; real workloads need an appropriate batch size.
- If onNext requires I/O, callbacks can occupy the worker executor; offload work to a bounded worker queue or use an appropriate publisher/processor.
- cancel does not automatically guarantee stopping every underlying operation.

## 12. Building a Processor and Propagating Demand

A Processor sits between upstream and downstream:

~~~mermaid
flowchart LR
    U["Upstream Publisher<T>"] --> P["Processor<T,R>"]
    P --> D["Downstream Subscriber<R>"]
    D -->|"request(n)"| P
    P -->|"request upstream"| U
~~~

For example, a Processor can receive Order, filter valid orders, and emit ValidOrder. When downstream requests 10 items, the Processor needs to ensure sufficient capacity and only request an appropriate amount of data from upstream.

### A Processor Must Coordinate Both Sides

- Store the upstream Subscription in onSubscribe.
- Provide a downstream Subscription when downstream subscribes.
- Receive downstream demand.
- Do not emit beyond downstream demand.
- Request just enough from upstream to fill buffers and satisfy demand.
- Forward onError/onComplete from upstream to downstream exactly once.
- Handle downstream cancel by stopping upstream requests and cleaning up.

### Why Is a Processor Harder Than a Map Function?

A Processor may need to buffer when upstream is faster than downstream, manage multiple Subscribers, and handle races between request, cancel, error, and completion. A custom implementation must comply with the full protocol; in production applications it is usually better to use a battle-tested implementation from a stream library.

## 13. Testing the Signal Protocol

Do not check only onNext values. Check both signal order and demand.

### Test Cases

1. Publisher calls onSubscribe exactly once before any other signal.
2. A Subscriber that has not requested receives no onNext.
3. request(3) permits at most three onNext calls before new demand.
4. request(0) or a negative request leads to onError IllegalArgumentException.
5. onComplete occurs only once and no onNext follows it.
6. onError occurs only once and no onComplete follows it.
7. An empty publisher still sends onSubscribe then onComplete.
8. cancel prevents further emission within the protocol's capabilities.
9. One slow Subscriber must not cause another Subscriber's demand to be exceeded.
10. SubmissionPublisher.close sends onComplete after submitted items.
11. closeExceptionally terminates with onError.
12. Callback failures are handled by Subscriber policy without silently losing records.

### Invariants

- onSubscribe always precedes onNext/onError/onComplete.
- Number of onNext signals does not exceed cumulative demand.
- onError and onComplete are mutually exclusive.
- No onNext after a terminal signal.
- Subscriber only requests more when it has processing capacity.
- Cancellation is not confused with completion.
- Buffers are bounded or have an explicit overflow policy.
- Error paths are observable and recoverable per contract.

## 14. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Not calling request | Subscriber receives no onNext | Request in onSubscribe |
| Requesting Long.MAX_VALUE by default | Loses demand control | Request by batch/capacity |
| Thinking request(n) is queue capacity | Wrong buffer sizing | Distinguish demand and buffer |
| Requesting 0 to pause | Violates the protocol | Stop requesting more |
| Calling onNext beyond demand | Publisher violates protocol | Track demand accurately |
| Sending onComplete then onNext | Terminal protocol broken | Do not emit after terminal |
| Treating cancel as onComplete | Cleanup and completion confused | Manage cancellation separately |
| Thinking cancel stops I/O immediately | Requests keep running or commit | Client cancellation and timeouts |
| Throwing exceptions from onNext | Uncontrolled Subscriber handling | Catch, cancel, and route error |
| Using offer and discarding items unrecorded | Data loss | Drop handler with metrics or durable replay |
| Using SubmissionPublisher as a broker | Backlog lost on process crash | Durable log/broker |
| Processor not propagating demand | Buffer grows or stream stalls | Demand propagation and bounded buffers |

## 15. Practice Exercises

### Exercise 1 — Reading the Protocol

Write the valid signal sequence for a Publisher that emits two items and then completes. Explain why onSubscribe must appear first.

### Exercise 2 — Cumulative Demand

A Subscriber calls request(3), receives two onNext signals, then calls request(4). How many more onNext calls is the Publisher still allowed to emit before needing new demand?

### Exercise 3 — Terminal Signal

A Publisher sends onError and then onComplete. Is this valid protocol? Describe the correct terminal state.

### Exercise 4 — Backpressure

A consumer processes 100 items/second, while a Publisher can emit 1,000 items/second. Design a request batch and buffer capacity to avoid unbounded backlogs.

### Exercise 5 — Slow Subscriber

A SubmissionPublisher has three Subscribers, one processing slower than the other two. Analyze the impact of per-subscriber buffers, submit, and offer/drop handlers.

### Exercise 6 — Cancellation

A Subscriber cancels while the Publisher is performing I/O. Why does cancel not guarantee the I/O has stopped? Design timeouts and cancellation tokens.

### Exercise 7 — Processor

Design a Processor that receives OrderEvent and emits ValidOrder. Describe how downstream demand propagates upstream and how validation failures are routed.

### Exercise 8 — Testing

Design tests for onSubscribe, request(0), demand overflow, onError, onComplete, cancel, and callback exception handling.

### Pre-Deployment Checklist for a Flow Subscriber

- Has the Subscriber received onSubscribe before all other signals?
- Is the Subscription stored and cancelled according to lifecycle?
- Does initial demand match processing capacity?
- Does each onNext update demand according to actual progress?
- Does the Publisher honor demand and avoid emitting after terminal?
- Are onError and onComplete treated as mutually exclusive terminals?
- Does cancellation have its own policy and not get treated as completion?
- Do callbacks avoid long blocking or throwing uncontrolled exceptions?
- Are buffers, executors, and concurrency bounded?
- Do errors, retries, and replays have event identity and a durable source?
- Does any Processor propagate demand and terminal signals properly on both sides?
- Do metrics track demand, lag, buffers, errors, and cancellations?

The Flow API turns communication between Publisher and Subscriber into an explicit protocol. onSubscribe establishes the relationship, request expresses demand, onNext transfers data, onError/onComplete end the stream, and cancel requests stopping. When Subscribers only request according to actual capacity, Publishers honor demand, and terminal signals are handled properly, an asynchronous graph can regulate load without losing error boundaries and stream lifecycles.
