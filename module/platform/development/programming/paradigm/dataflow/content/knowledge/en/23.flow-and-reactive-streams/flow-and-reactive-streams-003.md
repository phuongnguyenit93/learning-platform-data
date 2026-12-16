# Demand via request and Throttling Emission Rate

## Learning Objectives

After this lesson, learners will be able to:

- Explain the roles of Publisher, Subscriber, and Subscription in Java Flow.
- Describe the lifecycle of onSubscribe, onNext, onError, and onComplete signals.
- Explain how demand is created by request(n), accumulated, and consumed.
- Distinguish backpressure from buffering, batching, throttling, and concurrency limits.
- Design a subscriber that requests data in batches and a publisher that emits the exact requested count.
- Handle push sources that cannot pause using bounded buffers and overflow policies.
- Understand invalid requests, cancellation, terminal signals, and signal serialization rules.
- Distinguish the Flow protocol from how an implementation chooses threads and schedulers.
- Use SubmissionPublisher to demonstrate demand and buffers in JDK 17.
- Measure queue depth, demand, lag, throughput, and backpressured time.

In **Dataflow Programming**, the rate of data entering a graph can exceed the rate at which downstream nodes process it. If a producer emits without limits, queues and buffers grow continuously, leading to high latency, memory exhaustion, or failure of the entire pipeline. Reactive Streams solve this problem with a demand protocol: a subscriber declares in advance how many items it is ready to receive via request(n).

Java provides a Reactive Streams–compatible protocol in the java.util.concurrent.Flow package since Java 9. This protocol decouples the data emitter from the consumer using three primary roles: Publisher, Subscriber, and Subscription. The Subscriber controls demand; the Publisher must respect demand when emitting onNext. That mechanism is called backpressure.

The key point is that **request(n) expresses demand to receive at most n additional items**, not a command asking the publisher to create n threads or process n items in parallel. Demand controls the number of items permitted to be emitted; buffering, scheduling, and concurrency are related concerns with separate semantics.

## 1. Three Components of Flow

Java Flow defines four interfaces:

| Component | Role |
| --- | --- |
| Publisher<T> | Registers subscribers and emits items |
| Subscriber<T> | Receives signals and items from a publisher |
| Subscription | Control bridge between publisher and subscriber; supports request and cancel |
| Processor<T,R> | Both Subscriber<T> and Publisher<R>, receives and transforms/emits data |

Basic relationship:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(3)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    S->>P: request(3)
    P->>S: onNext(item 4)
    P->>S: onNext(item 5)
    P->>S: onNext(item 6)
    P->>S: onComplete()
```

### 1.1. Publisher

Publisher provides the subscribe method:

```java
public interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
```

The Publisher is responsible for creating or managing a Subscription for each subscriber. It must not arbitrarily emit onNext beyond the demand requested by the subscriber.

A Publisher can be a finite source like a list or range, or an infinite source like an event stream, socket, or message broker. With infinite sources, backpressure is especially important because there is no natural point where the producer finishes.

### 1.2. Subscriber

Subscriber receives four types of callbacks:

```java
public interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
```

- onSubscribe is called so the subscriber receives the Subscription and starts requesting.
- onNext delivers an item according to demand.
- onError signals that the stream terminated due to an error.
- onComplete signals that the stream terminated normally.

onError and onComplete are terminal signals: once a terminal signal is emitted, the publisher must not continue emitting onNext or another terminal signal for that subscription.

### 1.3. Subscription

Subscription has two methods:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

request(n) increases demand. cancel() signals that the subscriber no longer wants to receive items. A Subscription is bound to a publisher-subscriber pair; each subscriber typically has its own subscription and demand.

### 1.4. Processor

A Processor combines subscriber and publisher roles. It can receive items from upstream, transform or filter them, and emit items downstream. A Processor must manage demand on both sides:

- It should only request from upstream the amount of data it can process/buffer.
- It must only emit downstream when downstream has demand.

If a processor requests unboundedly from upstream while downstream is slow, it can accumulate a backlog in its buffer and defeat the benefits of backpressure.

## 2. request(n) Expresses Demand

When a subscriber calls request(n), it signals that it can accept up to n additional items. Demand is commonly understood as a cumulative counter:

\[
D_{new}=D_{current}+n
\]

Each time the publisher emits a valid onNext, demand decreases by one:

\[
D_{after}=D_{before}-1
\]

The publisher must not emit more items if demand is 0.

### 2.1. Batch Demand Example

A subscriber requests 3 items:

```java
subscription.request(3);
```

The publisher is permitted to emit at most three corresponding onNext signals. After receiving all three items, the subscriber can request more:

```java
subscription.request(3);
```

Two requests create total demand of 6 if no items were emitted between the two calls. If three items were received before the second request, remaining demand is 3.

### 2.2. Demand Is Not Buffer Size

Demand states how many items the subscriber is ready to receive. A buffer is where the implementation holds items waiting to be delivered to the subscriber. A publisher may have a large buffer while current demand is 0; in that case, items may wait in the buffer, but onNext must not be emitted.

Conversely, demand can be larger than buffer capacity. The publisher must still manage the source and buffer appropriately; large demand does not force the publisher to pre-generate all items.

### 2.3. request(Long.MAX_VALUE)

Long.MAX_VALUE is commonly used to represent effectively unbounded demand:

```java
subscription.request(Long.MAX_VALUE);
```

This is how a subscriber states it does not want to limit item count via demand. It does not make the source emit faster, allocate more memory, or create concurrency. If downstream cannot keep up, the implementation still needs an appropriate buffering/overflow strategy.

### 2.4. Accumulation and Overflow

Multiple requests accumulate. When addition exceeds the long limit, the publisher should saturate demand at Long.MAX_VALUE instead of letting the counter overflow to a negative number.

Example logic:

```java
static long addCap(long current, long increment) {
    long sum = current + increment;
    return sum < 0L ? Long.MAX_VALUE : sum;
}
```

This is simple saturating addition for two positive numbers. In concurrent implementations, updates must be atomic so two concurrent requests do not lose demand.

## 3. Signal Emission Rules

Backpressure is only sound when the publisher follows the protocol.

### 3.1. onSubscribe Before Other Signals

The publisher must call onSubscribe before onNext, onError, or onComplete. The subscriber uses this callback to store the Subscription and start requesting.

### 3.2. Do Not Emit Beyond Demand

If the subscriber only requested 2, the publisher must not emit the third item before an additional request.

### 3.3. Signals Must Be Serialized

Signals for the same subscriber must be emitted sequentially without overlapping callback invocations. A publisher may use multiple threads internally, but must serialize signals observed at the subscriber.

Do not call onNext concurrently from multiple producer threads to the same subscriber without a serialization mechanism.

### 3.4. Terminal Signals

A publisher can terminate with:

- onComplete if the source finishes normally.
- onError if an unrecoverable error occurs.

After a terminal signal, the subscription is finished. Subsequent requests do not restart the stream.

### 3.5. Invalid requests

request(0) or negative requests violate the protocol. The publisher must signal an error to the subscriber via onError with IllegalArgumentException per the Flow contract. Do not interpret negative requests as cancel or ignore them silently.

### 3.6. Subscribers Should Not Throw Exceptions from Callbacks

onNext should process items quickly and not throw exceptions out of the callback. If processing an item fails, the subscriber can cancel the subscription and route the error to an application-specific mechanism. The publisher needs to keep valid signal protocol; do not rely on exceptions escaping callbacks for business error handling.

## 4. How Does Backpressure Regulate Rate?

Suppose a source can emit 50,000 items/second while a consumer processes only 8,000 items/second. Without throttling, the backlog grows by about 42,000 items per second. With large items, memory can run out very quickly.

```mermaid
flowchart LR
    SRC["Fast producer"] --> BUF["Bounded buffer"]
    BUF --> CONS["Slower consumer"]
    CONS -. "request(n)" .-> SRC
    CONS -. "demand" .-> BUF
```

With backpressure:

1. The consumer requests an item count matching its capacity.
2. The publisher emits only within the demand limit.
3. The consumer processes items.
4. The consumer requests more when it has capacity.
5. When the consumer is slow, demand drops or hits 0; the publisher pauses emitting.

### 4.1. Pull Signals in a Push Protocol

Flow still uses the onNext callback for the publisher to push items to the subscriber. However, the subscriber proactively grants demand first. Therefore, this is a push model regulated by pull-based demand.

A subscriber does not necessarily call request right after every onNext. It can request in batches, at a low-watermark, or based on remaining free buffer slots.

### 4.2. Backpressure Does Not Eliminate Overload

Backpressure regulates transmission rates inside the graph. If the long-term input rate exceeds the total capacity of the system, the system still must decide to:

- Slow down or pause the source.
- Store backlog in a durable queue.
- Reject/drop a portion of data per policy.
- Scale consumers if resources exist and the workload is partitionable.
- Apply quotas or admission control.

No mechanism allows finite capacity to process infinite input at a higher rate forever.

### 4.3. Pausable and Non-Pausable Sources

Pull sources or brokers with ack/flow-control can usually reduce emission when demand is low.

A callback API or hardware device may continue pushing events regardless of whether the subscriber has demand. The adapter then needs a bounded buffer and an overflow policy. The request protocol cannot force an external source that lacks pause support to stop on its own.

## 5. Bounded Buffers and Overflow Policies

A finite buffer bounds memory. When the buffer is full and the source keeps emitting, the adapter must make an explicit decision.

| Policy | Behavior | Suitable When |
| --- | --- | --- |
| Pause upstream | Stop requesting more data | Source supports pause/demand |
| Reject/error | Signal error and terminate or reject item | Data loss is not allowed |
| Drop latest | Discard newly arriving item | Newer data is less important than backlog |
| Drop oldest | Discard oldest item to keep newer item | Dashboards/telemetry need near-current state |
| Spill to durable storage | Write backlog to storage | Data must be retained across overload periods |
| Block producer | Wait for consumer to free buffer | Only suitable if producer thread can block safely |

There is no single default policy right for every system. For payment or order events, dropping may be unacceptable. For real-time display telemetry, drop oldest may make more sense than keeping stale data.

### 5.1. Why Are Unbounded Queues Dangerous?

An unbounded queue turns overload into memory growth. Initially the system may still return requests, but latency grows with the backlog. When the heap fills, garbage collection rises and eventually the process can crash.

Bounded queues force the system to expose overload early, so it can pause, reject, spill, or scale.

### 5.2. Buffer Sizing

Choose capacity according to:

- Average and p95 item size.
- Producer/consumer rates.
- Expected burst duration.
- Memory budget allocated to the subscription.
- Number of subscribers.
- Serialization/copying cost.

Capacity counted by item count may be insufficient if item sizes vary widely. When needed, the adapter must also manage a byte budget.

## 6. Batch Requests and Low-Watermark

Subscribers can request in batches to reduce callback overhead and coordination frequency.

For example, a subscriber requests 10 items at a time:

```java
subscription.request(10);
```

After receiving all 10, it requests 10 more. This is batching at the demand level.

### 6.1. Requesting Item by Item

Advantages:

- Tightly tracks capacity.
- Few items waiting in buffers.
- Suitable when processing each item consumes a lot of memory.

Disadvantages:

- Many request calls.
- May increase coordination overhead.
- Easy to starve the pipeline if requesting too late.

### 6.2. Requesting in Batches

Advantages:

- Reduces the number of request calls.
- Keeps a ready supply of work for the consumer.
- Can increase throughput when callback/dispatch has overhead.

Disadvantages:

- Requires buffering for the requested count of items.
- Increases memory and in-flight item count.
- If the consumer slows down suddenly, large batches increase latency and backlog.

### 6.3. Low-Watermark Replenishment

A common strategy is requesting an initial batch B, then when the remaining items in the batch drop to threshold L, requesting B more:

\[
request\ more\ when\ outstanding\ demand \leq L
\]

For example, B = 100 and L = 25. The subscriber requests 100 items initially. After receiving 75 items, it requests 100 more to keep work ready.

This is a buffer/demand management strategy; avoid requesting more too early and pushing total in-flight work beyond the memory budget.

### 6.4. Demand and Items Currently in Processing

Demand is the number of items the publisher is permitted to emit, not necessarily the number of items the consumer has finished processing. If a subscriber requests 100 and puts items into an internal worker queue, it may receive 100 items while having processed only 5. Therefore, the subscriber should account for its internal queue and in-flight work when deciding to request more.

## 7. Cancellation and Subscription Lifecycle

A subscriber calls cancel when it no longer wants to receive data:

```java
subscription.cancel();
```

Once the publisher observes cancellation, it must stop emitting more items for that subscription. Cancellation is best-effort with respect to running work or requests already sent to external systems.

### 7.1. Cancel Is Not Rollback

If onNext has already sent an item to an HTTP request or database write, cancelling the subscription does not automatically undo that effect. Transactions, idempotency, or compensation are needed if business requirements demand it.

### 7.2. Per-Subscriber Cancellation

A publisher with multiple subscribers typically manages a separate subscription per subscriber. One subscriber cancelling does not necessarily stop the other subscribers.

### 7.3. Resources to Release

On cancel, the implementation should release:

- Buffers dedicated to that subscriber.
- Timers and scheduled tasks.
- Network requests or upstream subscriptions if cancellable.
- References to callbacks/state no longer needed.
- Resource leases or connections if owned by the subscription.

### 7.4. Cancellation Races

Cancel can happen concurrently with request or onNext. The publisher must ensure signals are serialized and no more items are emitted after cancellation has been processed. The subscriber should not rely on an already-running callback being stopped instantaneously.

## 8. Threading and the Flow Protocol

Flow defines the signal and demand protocol, but does not impose a specific scheduler.

This means:

- onSubscribe/onNext/onError/onComplete can be called on threads chosen by the implementation.
- Flow does not mandate that each subscriber has its own thread.
- Flow does not automatically create thread pools.
- Flow does not guarantee callbacks run in parallel.
- Flow does not automatically make a subscriber thread-safe.

Implementations must serialize signals for each subscription. If switching execution context is needed, an adapter or processor can use an Executor.

### 8.1. SubmissionPublisher

SubmissionPublisher is a Publisher implementation built into the JDK. It uses an Executor to dispatch signals and buffers items for subscribers.

Key points to understand:

- Executor and maximum buffer capacity can be configured.
- submit(item) sends an item to subscribers; when a buffer is full, submit can block waiting for capacity.
- offer(item, onDrop) allows handling situations where an item cannot be placed into a buffer according to the offer policy.
- close() signals the publisher finished normally after items are processed per implementation semantics.
- closeExceptionally(error) terminates the publisher with an error.

SubmissionPublisher is useful for examples and certain in-process pipelines. It does not replace a durable message broker if data must survive process restarts.

### 8.2. Do Not Block the Event Loop

If a publisher uses an event-loop thread to dispatch, the onNext callback must not perform long blocking I/O. Blocking can slow down every subscriber/task served by that event loop.

Offload heavy work to a separate executor, but use a bounded queue and concurrency limits so no uncontrolled new backlog forms.

## 9. Fan-Out, Multiple Subscribers, and Independent Demand

A publisher can serve multiple subscribers. Each subscriber has a different speed and demand.

```mermaid
flowchart TD
    PUB["Publisher"] --> SUB1["Subscriber A"]
    PUB --> SUB2["Subscriber B"]
    PUB --> SUB3["Subscriber C"]
    SUB1 -. "request(100)" .-> PUB
    SUB2 -. "request(10)" .-> PUB
    SUB3 -. "request(0) / paused" .-> PUB
```

In broadcast/fan-out, the implementation must decide:

- Does each subscriber have its own buffer or share a common buffer?
- Must the producer wait for the slowest subscriber?
- Can items be dropped for a slow subscriber while continuing for other subscribers?
- Does a new subscriber receive old data or only data from the time of subscription?

The Flow protocol does not itself prescribe multicast/replay policies. That is the responsibility of the Publisher or library built on Flow.

### 9.1. Slow Subscribers

A slow subscriber can cause:

- Its own buffer to fill up.
- submit to block if the implementation waits for all subscribers.
- Data to be dropped if using offer with a drop handler.
- Latency to rise if the publisher forces fan-out to be synchronous.

Do not let a slow telemetry subscriber block a transaction-processing stream if the two streams have different requirements. Separate publishers or use separate buffer policies.

### 9.2. Multicast and Replay

Multicast emits the same data to multiple registered subscribers. Replay re-emits stored data to new subscribers. These are additional implementation semantics; the basic Publisher interface does not provide automatic replay.

## 10. Java 17: SubmissionPublisher and Batch Requests

The following example creates a publisher with a finite buffer and a subscriber requesting 3 items per batch. The subscriber processes items and requests more when the batch is complete.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class FlowDemandDemo {
    static final class BatchSubscriber implements Flow.Subscriber<Integer> {
        private final int batchSize;
        private final CountDownLatch completed;
        private Flow.Subscription subscription;
        private int receivedInBatch;

        BatchSubscriber(int batchSize, CountDownLatch completed) {
            this.batchSize = batchSize;
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println("Subscribed; request " + batchSize);
            subscription.request(batchSize);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("Received " + item);
            receivedInBatch++;

            if (receivedInBatch == batchSize) {
                receivedInBatch = 0;
                System.out.println("Batch consumed; request " + batchSize);
                subscription.request(batchSize);
            }
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("Stream failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("Stream completed");
            completed.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 4)) {
            publisher.subscribe(new BatchSubscriber(3, completed));

            for (int value = 1; value <= 10; value++) {
                int lag = publisher.submit(value);
                System.out.println("Submitted " + value + ", estimated lag=" + lag);
            }

            publisher.close();
            completed.await();
        } finally {
            executor.shutdown();
        }
    }
}
```

Run with JDK 17 or later:

```bash
javac FlowDemandDemo.java
java FlowDemandDemo
```

Submit and receive log lines may interleave because SubmissionPublisher dispatches asynchronously. Item order within one subscription still follows emission order. The subscriber only requests more after every three items, so demand is granted in batches rather than requested unboundedly from the start.

Buffer capacity in the example is 4. If the producer submits faster than the subscriber and the buffer reaches its limit, submit may have to wait for capacity. This is a manifestation of throttling/backpressure in the implementation. Actual wait time depends on the executor and subscriber speed.

**Note on the example:** the subscriber requests the next batch directly inside onNext after receiving enough items. This is a simple way to demonstrate demand; production code should handle errors in onNext, have deadlines, manage cancellation, and account for callbacks running on the publisher's executor. Do not perform long blocking I/O in onNext.

## 11. Handling Push Sources That Do Not Support Demand

Not every source can stop emitting when the subscriber runs out of demand. Examples:

- Callbacks from hardware devices.
- Event listeners in legacy libraries.
- UDP datagrams.
- Hooks receiving logs from another process.
- APIs pushing notifications without pause/resume.

An adapter converting a push source into a Flow Publisher needs a finite buffer.

### 11.1. Push-to-Pull Bridge

```mermaid
flowchart LR
    PUSH["External push source"] --> ADAPTER["Adapter"]
    ADAPTER --> BUFFER["Bounded queue"]
    BUFFER --> PUB["Flow Publisher"]
    SUB["Subscriber demand"] -. "request(n)" .-> PUB
    PUB --> SUB
    BUFFER -. "capacity / overflow" .-> ADAPTER
```

The adapter continues receiving callbacks from the source, while the publisher only emits items when demand remains. If the buffer is full, the adapter must execute an overflow policy.

### 11.2. Choosing an Overflow Policy

- If events must not be lost, write to a durable queue or signal an error/push pressure upstream if possible.
- If old telemetry events have low value, drop oldest may be suitable.
- If order must be preserved without loss, pause the source or spill durably.
- If the source cannot pause and there is no storage, you must accept a limit: reject/drop or fail the subscription.

### 11.3. Do Not Use Unbounded Queues to Hide the Problem

An unbounded queue is not backpressure. It only delays when the system fails and makes memory unpredictable. Set explicit capacities and measure overflows to detect sources emitting faster than consumers.

## 12. request(n), Throttling, Batching, and Concurrency Limits

These mechanisms are related but do not replace one another:

| Mechanism | Controls | Example |
| --- | --- | --- |
| Backpressure/request | Number of items downstream is ready to receive | request(50) |
| Buffer | Number of items waiting for processing | Queue capacity 100 |
| Batching | Number of items grouped into one processing/write step | Write 500 database rows at a time |
| Throttling/rate limit | Rate over time | Max 200 requests/second |
| Concurrency limit | Number of concurrent operations | Max 16 in-flight HTTP calls |

A subscriber can request 100 items while permitting only 8 concurrent HTTP calls. Remaining items are held in a bounded work queue. When a call completes, a slot is freed and a worker processes the next item.

### 12.1. Batch Requesting Is Not Batch Processing

request(100) allows the publisher to emit up to 100 additional items. It does not mean the subscriber must accumulate all 100 items before processing. The subscriber can process item by item, or group batches according to its own policy.

### 12.2. Rate Limit

If an external service allows 100 requests/second, request demand does not automatically enforce that rate limit. The subscriber needs a token bucket, leaky bucket, or appropriate limiter.

### 12.3. Byte-Based Flow Control

Flow request counts items, not bytes. If item sizes vary greatly, 100 items could take a few KB or several GB. Adapters may need an additional byte budget, payload limits, and queue limits by total size.

## 13. Observing Backpressure and Demand

Metrics to track:

| Metric | Meaning |
| --- | --- |
| demand_requested_total | Total items requested by subscriber |
| demand_outstanding | Remaining unconsumed demand |
| on_next_total | Number of emitted items |
| buffer_items | Number of items waiting in buffer |
| buffer_bytes | Buffer occupancy in bytes |
| buffer_capacity | Buffer limit |
| buffer_overflow_total | Number of buffer full/overflow occurrences |
| submit_blocked_seconds | Time producer was blocked on submit |
| subscriber_processing_seconds | Item processing duration |
| subscriber_lag | Subscriber lag behind publisher |
| cancellation_total | Number of cancelled subscriptions |
| invalid_request_total | Number of invalid requests |
| backpressured_time_seconds | Time publisher/upstream was throttled |

Specific metric names depend on the implementation. With SubmissionPublisher, estimated lag is an estimate of items submitted but not yet processed by subscribers; do not treat it as an exact accounting number for all purposes.

### 13.1. Signs Requiring Investigation

- Buffer constantly near full: consumer is slow or capacity is too small for bursts.
- Prolonged submit blocking: producer is being throttled by downstream.
- High demand but low throughput: subscriber may be processing slowly or blocking.
- Buffer grows despite low demand: implementation/adapter may be receiving push events and accumulating internally.
- Increasing overflows: source cannot pause or policy is unsuitable.
- Abnormal spike in cancellations: subscriber timeouts, errors, or unstable lifecycles.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not calling request in onSubscribe | No demand, subscriber receives no items | Store Subscription and request by capacity |
| Calling request(Long.MAX_VALUE) by default | Loses useful demand bounds | Choose batches based on buffer and processing |
| Thinking request(100) creates 100 threads | Wrong expectation about concurrency | Manage schedulers/concurrency separately |
| Publisher emits beyond demand | Violates the protocol | Track demand and serialize drain |
| request(0) or negative number | Invalid demand | Send onError IllegalArgumentException |
| Using unbounded queues | Memory grows unboundedly | Bounded buffers and overflow policies |
| Using drop for transactional data | Loss of business events | Durable queues or reject/error |
| Blocking event-loop in onNext | Slows down other subscriptions | Offload heavy work to a separate executor |
| Calling onNext concurrently from multiple threads | Overlapping signals, races in subscriber | Serialize signals |
| Thinking cancel rolls back HTTP writes | Side effects may still occur | Idempotency and reconciliation |
| Confusing backpressure with rate limits | Exceeds service quotas | Add a time-based limiter |
| Confusing demand with byte budgets | Large items exhaust memory | Limit bytes and payload sizes |
| Assuming Flow dictates the scheduler | Unpredictable threading | Read implementation docs and configure executor |

## 15. Design Process for Requests and Backpressure

1. **Identify source:** pull, push, finite, or infinite.
2. **Measure rates:** producer rate, consumer throughput, and burst size.
3. **Measure item sizes:** average, p95, and payload limits.
4. **Choose buffer budget:** by item count and bytes.
5. **Choose demand batch:** per-item, batch, or low-watermark requests.
6. **Size concurrency separately:** number of running operations and workers.
7. **Choose overflow policy:** pause, reject, drop, spill, or block.
8. **Define cancellation:** which resources are freed and which effects need reconciliation.
9. **Enforce protocol:** onSubscribe first, never exceed demand, serialized signals, and single terminal signal.
10. **Design threading:** avoid blocking callbacks and use bounded executors.
11. **Test overload:** fast producer, slow consumer, full buffer, cancel, and invalid requests.
12. **Observe production:** demand, lag, buffers, submit blocking, overflow, and processing latency.

## 16. Practice Exercises

### Exercise 1: Computing Demand

A subscriber calls request(5), then receives 3 items, then calls request(4).

1. What is the remaining demand before the second request?
2. What is the new demand after the second request?
3. What is the maximum number of subsequent items the publisher is allowed to emit?

### Exercise 2: request(Long.MAX_VALUE)

1. What does this value represent?
2. Does it create additional threads?
3. Does it protect memory when the subscriber processes slowly?

### Exercise 3: Invalid Request

A subscriber calls request(0).

1. Is this valid demand?
2. What signal must the publisher emit?
3. After a terminal error, can the subscriber call request to restart the subscription?

### Exercise 4: Producer Faster Than Consumer

A producer emits 20,000 items/second, while a consumer processes 5,000 items/second for 10 seconds.

1. Without throttling, approximately how many items does the backlog grow by?
2. Why is an unbounded queue dangerous?
3. Name two policies that can be used when the buffer is full.

### Exercise 5: Batch Requests

A subscriber requests 100 items initially and requests 100 more when remaining demand reaches 25.

1. When does the subscriber request the next batch?
2. What is the advantage of a low-watermark?
3. What is the risk of overly large batches?

### Exercise 6: Push Source

An event listener does not support pause and continues invoking callbacks when the subscriber has not requested more.

1. What component does the adapter need?
2. If the buffer is full, what policies can be chosen?
3. Why should you not create an unbounded queue?

### Exercise 7: Cancellation

A subscriber cancels after receiving an item while that item is being processed by an HTTP client.

1. Does cancelling the subscription stop the HTTP request?
2. What support does the adapter need to abort the request?
3. If the server may have already executed the write, how should the outcome be handled?

### Exercise 8: Distinguishing Mechanisms

A subscriber requests 200 items, allows only 10 concurrent HTTP requests, and enforces a limit of 50 requests/second.

1. What does request(200) control?
2. What does concurrency limit 10 control?
3. What does rate limit 50/second control?

### Reference Answers

- **Exercise 1:** After request(5) and receiving 3 items, remaining demand is 2. Requesting 4 more yields demand 6. The publisher is permitted to emit at most 6 subsequent items if no other request/cancel occurs.
- **Exercise 2:** Long.MAX_VALUE expresses effectively unbounded demand. It does not create threads and does not increase memory. Buffers/overflow still require policies.
- **Exercise 3:** request(0) is invalid. The publisher signals onError with IllegalArgumentException. The subscription is terminal and cannot be restarted with request; it must resubscribe under a new lifecycle if the publisher permits.
- **Exercise 4:** Backlog grows by about (20,000 - 5,000) × 10 = 150,000 items. Unbounded queues can grow the heap until OOM. Policies: pause source if supported, durable spill, reject/error, business-appropriate drop, or block producer if safe.
- **Exercise 5:** When remaining demand is 25, the subscriber requests 100 more. Low-watermark keeps items ready and reduces gaps between batches. Overly large batches increase in-flight items, buffering, and memory.
- **Exercise 6:** Needs an adapter with a bounded queue. When full, it can drop, reject/error, spill, or block if the callback thread is permitted to block. Unbounded queues only hide overload and cause unbounded memory growth.
- **Exercise 7:** No. Cancel only signals stopping item receipt; it does not automatically abort an already-sent request. The adapter needs a request handle/cancellation token and an abort API. If the server may have written, use idempotency keys and query/reconciliation.
- **Exercise 8:** request(200) controls how many additional items the publisher is permitted to emit. Concurrency 10 limits how many HTTP operations run simultaneously. Rate limit 50/second limits the rate at which requests are launched over time.

## Summary

Flow/Reactive Streams regulate data streams using demand. Subscribers receive a Subscription in onSubscribe and call request(n); publishers may only emit onNext within demand limits and must serialize signals, terminating with onComplete or onError. Demand accumulates, decreases per item, and invalid requests must lead to an error. request(Long.MAX_VALUE) effectively removes demand limits without creating workers or increasing capacity. Backpressure differs from buffers, batching, throttling, and concurrency limits. For push sources that cannot pause, adapters need bounded buffers and explicit overflow policies. Cancellation does not roll back running effects. The Flow protocol does not dictate the scheduler; implementations decide threading and buffering. When designing a pipeline, measure producer/consumer rates, item sizes, demand, lag, and buffers; choose batch/low-watermark settings according to capacity; and test overload and cancellation. Following these steps helps pipelines keep memory bounded and throttle emission rates to downstream processing capability.
