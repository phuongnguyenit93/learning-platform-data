# Policies for submit, offer, and Handling Slow Receivers

> **Key idea:** When a Publisher sends data faster than a Subscriber can process it, the system must decide whether to retain it, slow down the producer, or drop data. With Java Flow, demand via Subscription.request(n) gives the subscriber authority to receive a number of items. SubmissionPublisher adds a dedicated buffer per subscriber and two groups of sending policies: submit waits when a buffer has no room; offer attempts to send immediately and allows applying a policy when a subscriber is slow. Choosing the wrong policy can stall producers, increase latency, exhaust memory, or cause subscribers to receive different sets of data.

This lesson belongs to the **Flow and Reactive Streams** chapter of the **DATAFLOW_PROGRAMMING** module. It explains how to design sending policies in asynchronous pipelines, how demand and buffers interact, and how to handle slow subscribers in fan-out. The focus is distinguishing submit, offer, and offer with timeout; understanding the onDrop callback; choosing among waiting, dropping, retrying, coalescing, or durable persistence; and monitoring lag, demand, queues, and latency to protect data semantics.

## 1. Why Are Policies Needed for Slow Subscribers?

A Publisher can emit events faster than a Subscriber processes them. For example, a system receives 20,000 order events per second while an email-sending branch processes only 2,000 events per second.

Without bounds:
- Buffers grow continuously.
- Heap usage and garbage collection time increase.
- Latency from receipt to processing grows steadily.
- Queued tasks hold onto request contexts and payloads.
- When memory runs out, the entire application can fail.

A finite buffer only absorbs bursts for a period of time. When the input rate remains higher than the processing rate, the system must ultimately wait, reject, or drop data.

~~~mermaid
flowchart LR
    P["Publisher<br/>20,000 events/s"] --> B["Subscriber buffer"]
    B --> S["Slow subscriber<br/>2,000 events/s"]
    B -->|buffer full| D{"Send policy"}
    D --> W["Wait / slow producer"]
    D --> X["Drop / report"]
    D --> R["Persist / retry"]
~~~

The sending policy is part of the data-processing contract. It defines what happens when downstream fails to keep up with upstream.

### Learning Objectives

After this lesson, you will be able to:

1. Explain demand and buffers in Java Flow.
2. Distinguish the behavior of SubmissionPublisher.submit and offer.
3. Choose between non-blocking offer and offer with timeout.
4. Design an onDrop callback and understand the meaning of its return value.
5. Identify the impact of slow subscribers in fan-out.
6. Choose policies for waiting, dropping, coalescing, rejecting, or durable persistence.
7. Estimate buffer capacity and monitor lag.
8. Test backpressure, cancellation, errors, and closing the Publisher.

## 2. The Flow Model: Demand Is the Data Receipt Contract

Java Flow has four core interfaces:

| Interface | Role |
| --- | --- |
| Publisher | Emits items to Subscribers |
| Subscriber | Receives subscription, data, and termination signals |
| Subscription | Allows requesting demand and cancelling |
| Processor | Both Subscriber and Publisher |

A Subscriber receives a Subscription in onSubscribe. Afterward, the Subscriber calls request(n) to declare how many items it is ready to receive.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(10)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    P-->>S: ... up to 10 items
    S->>P: request(10)
    P-->>S: next batch
~~~

The Publisher must not emit onNext beyond requested demand. The Subscriber can request more after processing a batch.

### 2.1. What Does request(n) Mean?

- request(1): subscriber requests one more item.
- request(32): subscriber permits up to 32 more items to be emitted before needing additional demand.
- request(Long.MAX_VALUE): subscriber expresses effectively unbounded demand.

n must be greater than 0. Per the Flow contract, requesting an invalid value must lead to an onError signal with IllegalArgumentException.

Demand is permission to emit data, not the count of finished items. If a Subscriber calls request(Long.MAX_VALUE) and then processes slowly, it can still receive data faster than the callback itself processes it.

### 2.2. Demand and Buffers Are Two Different Mechanisms

Demand states how many items the Subscriber allows the Publisher to emit. Buffers hold items already submitted that have not yet been delivered to the Subscriber or consumed by the Subscriber.

In SubmissionPublisher, each Subscriber has its own buffer. Therefore:
- A Subscriber with low demand can accumulate many waiting items.
- A fast-processing Subscriber can consume steadily.
- One slow Subscriber does not necessarily make another Subscriber's buffer grow identically.
- The sending policy determines how the producer reacts when a Subscriber's buffer fills up.

## 3. SubmissionPublisher in the JDK

SubmissionPublisher is an implementation of Flow.Publisher and AutoCloseable. It emits data asynchronously via an Executor and manages a separate buffer for each Subscriber.

A Publisher can be created with an executor and buffer limit:

~~~java
ExecutorService deliveryExecutor =
    Executors.newFixedThreadPool(4);

SubmissionPublisher<OrderEvent> publisher =
    new SubmissionPublisher<>(deliveryExecutor, 256);
~~~

The parameter 256 is the requested maximum buffer capacity per subscriber; the implementation may adjust capacity according to its rules. Finite buffers bound the amount of waiting data per subscriber.

The default constructor uses the common pool and default capacity. In server applications, pick an explicit executor if subscriber callbacks need isolation from other tasks.

### 3.1. Per-Subscriber Buffers

Suppose there are three subscribers:
- Inventory processes quickly.
- Analytics processes at medium speed.
- Notification processes slowly.

Each subscriber has its own buffer. The Publisher must apply the policy to each lagging subscriber. An item can be delivered to Inventory and Analytics yet dropped for Notification if using offer with a drop-permitting callback.

This creates uneven fan-out. Explicitly define whether each subscriber is allowed to miss events.

## 4. submit: Wait Until Capacity Is Available

SubmissionPublisher.submit(item) emits an item to current subscribers. If buffer space is insufficient for any subscriber, the call can block until capacity opens up.

~~~java
int estimatedLag = publisher.submit(event);
~~~

Characteristics:
- Policy prioritizes delivering items to current subscribers.
- The producer can be slowed down by a subscriber that cannot keep up.
- The call returns the estimated maximum lag after submitting.
- If the Publisher is already closed, submit is no longer valid.
- Waiting inside submit is uninterruptible per the API contract; do not treat it as a wait cancellable by ordinary interrupts.

submit is useful when drops are not allowed and the producer can absorb backpressure by waiting. However, do not call it on an event-loop thread, UI thread, or critical request-handling thread if blocking stalls other work.

### 4.1. When Is submit the Right Choice?

- The producer can pause reading the source.
- Event loss is unacceptable within application scope.
- Slow subscribers only lag during short bursts.
- The caller can safely block.
- The system has controlled deadlines and capacity.

submit does not provide durability. If the process crashes, in-memory buffers do not replace a durable log or broker.

## 5. offer: Attempt Immediate Send and Apply Policy When Full

SubmissionPublisher.offer(item, onDrop) tries to send an item without waiting for buffer space. When a subscriber lags and cannot accept the item into its buffer, the onDrop callback is invoked.

~~~java
int lag = publisher.offer(
    event,
    (subscriber, droppedItem) -> {
        droppedCounter.increment();
        return false;
    }
);
~~~

If the callback returns false, the item is dropped for the subscriber lacking capacity. Other subscribers can still receive that item.

Characteristics:
- The producer does not have to wait for a slow subscriber to free buffer space.
- The callback allows recording which subscriber and item were dropped.
- If at least one subscriber experienced a drop, the return value is negative.
- If no drops occurred, the return value is a non-negative estimated maximum lag.
- The onDrop callback should be short, non-blocking, and safe when called concurrently.

A negative return value indicates a drop occurred during that offer call. Do not use the magnitude of the negative value as the lost item count; count drops directly inside the callback and attach metrics per subscriber.

### 5.1. What Does Returning true from the Callback Mean?

The callback can return true to ask for one immediate retry of sending the item to the lagging subscriber. This is only an immediate retry attempt, not a durable retry queue.

If the retry still fails, the item can still be dropped. The callback must not loop infinitely, wait for a long time, or perform synchronous I/O.

~~~java
int lag = publisher.offer(event, (subscriber, droppedItem) -> {
    retryAttemptCounter.increment();
    return true; // request one retry attempt
});
~~~

Only return true if there is a reasonable chance the buffer just freed capacity. If the subscriber is still not consuming data, immediate retries usually do not help.

## 6. offer with Timeout: Wait Within Bounds Before Deciding

SubmissionPublisher also provides an offer overload with a timeout:

~~~java
int lag = publisher.offer(
    event,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        droppedCounter.increment();
        return false;
    }
);
~~~

This API allows waiting up to the specified duration for a slow subscriber to free buffer space before invoking the onDrop callback.

Use timed offer when:
- A brief wait is acceptable to absorb bursts.
- The producer has a clear deadline.
- You do not want to block indefinitely like submit.
- After timeout, the application has a drop or alternative handling policy.

A timeout does not turn offer into a durable retry protocol. It only bounds how long to wait for capacity during that publish call.

### 6.1. Choosing Timeout Based on Latency Budget

If the total request has a 300 ms deadline, a single offer call should not wait 500 ms. Wait time must come from remaining deadline budget, accounting for processing time in downstream stages as well.

Setting the timeout too short causes frequent drops during small bursts. Setting it too long causes producers to hold requests and resources longer than necessary.

## 7. Comparing submit, offer, and Timed offer

| Policy | When Buffer Is Full | Can Producer Block? | Item Loss Risk |
| --- | --- | --- | --- |
| submit(item) | Waits for capacity | Yes, may wait unboundedly | No buffer-policy drops from the call |
| offer(item, onDrop) | Calls callback immediately | Does not wait for capacity; callback must still be fast | Yes, per subscriber |
| offer(item, timeout, unit, onDrop) | Waits up to timeout then calls callback | Yes, time-bounded | Yes, per subscriber |

Choose according to event semantics:
- Financial events or order state transitions generally require durable persistence and cannot be dropped.
- High-frequency metrics may accept sampling/dropping.
- Latest display state can coalesce multiple updates into one value.
- Notifications can be placed into a durable queue for independent retries.

## 8. How Do Slow Subscribers Affect Fan-Out?

Suppose a Publisher emits the same event to three Subscribers. Each Subscriber has its own buffer:

~~~mermaid
flowchart TD
    P["SubmissionPublisher"] --> A["Buffer A<br/>fast subscriber"]
    P --> B["Buffer B<br/>medium subscriber"]
    P --> C["Buffer C<br/>slow subscriber"]
    A --> SA["Inventory"]
    B --> SB["Analytics"]
    C --> SC["Notification"]
~~~

With submit, the Publisher must wait whenever any subscriber lacks capacity to accept the item. Thus one slow subscriber can slow down the producer even when other subscribers process fine.

With offer, items can be delivered to fast subscribers and dropped for slow subscribers. This is a selective per-subscriber policy, though it causes data across branches to diverge.

### 8.1. A Slow Subscriber Is Not Necessarily a Bug

A subscriber may be slow due to:
- Heavy CPU processing.
- Calling external databases or APIs.
- Waiting on locks.
- Requesting demand in small batches.
- Synchronous onNext callbacks taking too long.
- The subscriber's executor lacking workers.

Before increasing buffers, identify whether the bottleneck lies in processing, demand, the executor, or external dependencies.

## 9. Writing a Subscriber with Batch Demand

The following example requests 32 items initially, processes each item, and requests the next batch once the current batch completes.

~~~java
final class BatchSubscriber implements Flow.Subscriber<OrderEvent> {
    private static final int BATCH_SIZE = 32;

    private Flow.Subscription subscription;
    private int remaining = BATCH_SIZE;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(OrderEvent event) {
        try {
            process(event);
        } catch (RuntimeException error) {
            subscription.cancel();
            reportProcessingFailure(event, error);
            return;
        }

        remaining--;
        if (remaining == 0) {
            remaining = BATCH_SIZE;
            subscription.request(BATCH_SIZE);
        }
    }

    @Override
    public void onError(Throwable error) {
        reportPublisherFailure(error);
    }

    @Override
    public void onComplete() {
        finishSubscriber();
    }
}
~~~

This creates batch demand instead of requesting unboundedly from the start. The subscriber only requests more after finishing the items it received.

The example assumes onNext processes synchronously and does not throw outward. If process(event) merely launches an asynchronous task and returns immediately, the subscriber will request the next batch before actual work completes. In that case, manage the in-flight task count and increase demand only when capacity opens.

### 9.1. Why Not Call request(Long.MAX_VALUE) Right Away?

Requesting unbounded demand means the Publisher does not need to wait for the Subscriber to issue more demand. If callbacks process slowly, buffers can still fill and submit is still affected.

For workloads needing load control, batch demand ties emission rate to actual processing capacity. However, large or small demand must be chosen according to latency, throughput, and item size.

## 10. Example Publisher with Two Sending Policies

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<OrderEvent> publisher =
    new SubmissionPublisher<>(executor, 128);

publisher.subscribe(inventorySubscriber);
publisher.subscribe(analyticsSubscriber);
publisher.subscribe(notificationSubscriber);

// Policy: wait for capacity
int submitLag = publisher.submit(orderEvent);

// Policy: do not wait and record drops
int offerLag = publisher.offer(
    orderEvent,
    (subscriber, dropped) -> {
        recordDrop(subscriber, dropped);
        return false;
    }
);

if (offerLag < 0) {
    recordAtLeastOneSubscriberDropped(orderEvent);
}
~~~

Do not send the same business event twice using both submit and offer as in the illustrative snippet above. In a real application, pick exactly one policy per publish call. The code shows how the two APIs can be called, not a double-send sequence.

When finished:
~~~java
publisher.close();
executor.shutdown();
~~~

In a real application, wait for the executor to finish per the application lifecycle and handle shutdown timeouts. Do not close the executor too early if subscribers still need it to consume already-sent items.

## 11. Drop Policies Must Be Designed Around Business Rules

Offer allows dropping new items for subscribers lacking capacity. This is close to a drop-newest policy for that subscriber.

Do not assume SubmissionPublisher.offer provides built-in drop-oldest. If you need to drop the oldest item, coalesce by key, or keep latest-value, you need a dedicated buffer/operator structure with clear semantics.

| Policy | Behavior | Use When |
| --- | --- | --- |
| Wait/block | Producer waits for capacity | Drops are forbidden and producer can wait |
| Drop newest | Discard new item when subscriber is full | Telemetry or updates may be lost |
| Drop oldest | Discard old item to prioritize new item | Only when older data has lost value |
| Coalesce/latest | Merge multiple updates into newest state | Dashboards, presence, replacement values |
| Reject | Reject publish and signal overload | Callers can retry or handle errors |
| Durable backlog | Write to durable log/queue | Business events requiring replay |

Drop-oldest and coalescing require custom implementations; do not try to achieve them by blocking for a long time in the onDrop callback.

### 11.1. Choosing Drops by Data Type

- Clickstreams or metrics can be sampled if the goal is trends.
- A new temperature reading can replace an older one if only current state is needed.
- Payment captured, inventory movements, and order transitions typically need every event retained.
- Audit events need durable storage and traceability.
- Notifications can retry from a durable queue rather than staying in memory buffers.

There is no universal drop policy for every stream.

## 12. Why Can offer Cause Subscribers to Receive Different Data?

SubmissionPublisher emits each item to each subscriber. When offer encounters a slow subscriber, the callback may decide to drop for that subscriber while other subscribers still receive the item.

Example:
- Inventory receives event E.
- Analytics receives event E.
- Notification drops event E due to a full buffer.

As a result, branches no longer share the exact same event history. This can be acceptable for best-effort branches, yet dangerous if downstream needs the same event set to preserve invariants.

If every consumer needs independent replay, its own offset, and zero message loss, use a durable event log or an appropriate message broker. SubmissionPublisher is an in-memory publisher, not an event storage system.

## 13. Calculating Buffer Capacity

A buffer should be large enough to absorb expected bursts, without being so large that latency and memory grow uncontrollably.

A simple burst estimate:

\[
B \geq \max(0, \lambda - \mu) \times T
\]

Where:
- B is the item backlog to absorb.
- lambda is the average arrival rate during the burst.
- mu is the subscriber's processing rate.
- T is the burst duration.

For example, a producer emits 5,000 items/s while a subscriber processes 3,000 items/s during a 2-second burst:

\[
B \geq (5000 - 3000) \times 2 = 4000
\]

Add headroom for jitter, varying item sizes, and scheduler timing. The formula is only an estimate; actual buffers can be divided across subscribers and affected by demand.

### 13.1. Buffers Do Not Solve Sustained Overload

If the average arrival rate exceeds the average processing rate for an extended period, the backlog keeps growing. No finite buffer solves that sustained mismatch.

You need to:
- Increase subscriber capacity.
- Slow down the producer.
- Reduce data volume or processing cost.
- Add partitions/consumers when semantics allow.
- Drop/sample/coalesce per contract.
- Write backlog to durable storage.

### 13.2. Capacity Is Not a Guaranteed Pending Item Count

SubmissionPublisher may adjust capacity as supported by the implementation. Lag and demand are estimates, not exact measurements for synchronizing admission algorithms at every instant.

Use them for monitoring and tuning. For exact admission decisions, use semaphores, bounded queues, or application-owned admission controllers.

## 14. Handling the onDrop Callback Safely

The onDrop callback runs on the publish path and can be invoked per lagging subscriber. Therefore, the callback should:
- Execute quickly.
- Not block waiting on databases/networks.
- Not call submit/offer back on the same Publisher in a reentrant manner.
- Not hold locks for a long time.
- Record metrics by subscriber or stream type.
- Not log sensitive payloads.
- Not assume the callback is invoked only once per entire publish call.

If a dropped item must go to a DLQ, the callback should not synchronously write the DLQ over the network. You can enqueue into a separate bounded queue; if the DLQ queue is also full, there must be a clear policy such as rejecting upstream or persisting to a durable log.

## 15. Handling Errors in the Subscriber

Two error types must be distinguished:

1. **Publisher terminal error:** the Publisher calls onError to report the stream ended due to an error.
2. **Single-item processing error:** code inside onNext fails to process a specific event.

Do not call closeExceptionally just because one record has an invalid schema if other records can still be processed. You can:
- Route the failed record to an error stream/DLQ.
- Record the error and continue if policy permits.
- Cancel the subscriber if the error leaves the subscriber in an unsafe state.
- Use an error envelope containing event ID, cause, and needed metadata.

onError is a terminal signal for the Subscriber; no further onNext follows on that subscription.

## 16. Cancelling Subscriptions and Closing the Publisher

A Subscriber can call Subscription.cancel() when it no longer wants data. Cancelling one subscription does not mean cancelling all other subscribers.

The Publisher can:
- close(): stop accepting new items and emit onComplete according to the lifecycle of already-published items.
- closeExceptionally(error): terminate the stream with an error.
- Subscribe a new subscriber when the publisher is already closed: the new subscriber receives the terminal signal per contract without replaying previously published items.

Cancellation and close are two distinct operations:
- cancel belongs to one subscriber.
- close belongs to the publisher lifecycle.
- closeExceptionally terminates the publisher due to an error.

Do not use closeExceptionally as a mechanism to drop a single item.

## 17. Observing Lag, Demand, and Slow Subscribers

SubmissionPublisher provides inspection methods such as:
- getNumberOfSubscribers(): current subscriber count.
- hasSubscribers(): whether subscribers exist.
- getMaxBufferCapacity(): configured maximum capacity.
- estimateMaximumLag(): estimated maximum lag.
- estimateMinimumDemand(): estimated minimum demand.

Estimate values are snapshots/approximations that can change right after being read. Do not use them as synchronization locks or guarantees that the next submit will succeed.

Additional application metrics to track:
- Publish rate and consume rate per subscriber.
- Number of times submit had to wait and wait duration.
- Offer drop count per subscriber.
- Number of times onDrop requested a retry.
- Buffer/lag estimates and minimum demand.
- onNext processing duration.
- Queue wait and executor saturation.
- Number of cancelled or error-terminated subscribers.
- Event age when processed by subscribers.
- Items routed to DLQ or durable backlog.

## 18. Executors and Slow Callbacks

SubmissionPublisher uses an Executor to run dispatch tasks and callbacks. If the executor has too few workers or subscriber callbacks hold workers too long, delivery can lag even when downstream has capacity to process.

Recommendations:
- Separate executors for callbacks with different workloads if isolation is needed.
- Avoid long blocking I/O inside onNext if the callback executor is shared.
- If offloading processing to another executor, bound the number of in-flight tasks.
- Request additional demand only when capacity exists for received work.
- Measure callback duration and executor queue wait.

Do not spawn an unbounded new thread per onNext. That merely shifts the backlog from the Publisher's buffer to the executor's task queue.

## 19. Testing Policies with Slow Subscribers

You can build a Subscriber that intentionally delays processing to verify:
- Does submit wait when the buffer is full?
- Does offer invoke onDrop?
- Does timed offer bound wait duration?
- Does returning true from the callback retry once?
- Do fast subscribers keep receiving items when another subscriber experiences drops?
- Does cancellation prevent receiving subsequent items?
- Does close emit onComplete after sent items per contract?

Use CountDownLatch, Phaser, or barriers to control when the subscriber receives and processes items. Avoid long sleeps to assume a buffer is full, as tests become flaky.

### 19.1. Suggested Test Scenarios

| Scenario | What to Verify |
| --- | --- |
| Subscriber requests(1) then pauses | Demand does not grow; buffer gradually fills |
| Fast-processing subscriber | Lag stays low |
| submit when buffer is full | Producer waits for capacity |
| offer when buffer is full | onDrop is called for the slow subscriber |
| Timed offer | Wait time does not significantly exceed budget |
| onDrop returns true | At most one retry per contract |
| One subscriber drops | Other fast subscribers still receive items |
| Subscriber cancels | That subscriber stops receiving; other subscribers continue |
| Publisher closes | Subscribers receive terminal signals |
| Executor overloaded | Queue wait/lag rises and metrics reflect it |

## 20. Process for Choosing a Publish Policy

1. **Determine semantics:** are items allowed to be lost?
2. **Identify subscribers:** are all subscribers equally critical?
3. **Measure rates:** producer rate, consumer rate, and burst duration.
4. **Choose capacity:** estimate backlog and memory bounds.
5. **Choose API:** submit, offer, or timed offer.
6. **Design onDrop:** drop, single retry, metrics, or bounded DLQ enqueue.
7. **Define fan-out:** is dropping for a single subscriber acceptable?
8. **Set admission control:** bound producers and in-flight tasks.
9. **Define shutdown:** close, cancel, and wait for executors per lifecycle.
10. **Observe:** lag, demand, drops, latency, queues, and event age.
11. **Test overload:** slow subscribers, bursts, errors, and restarts.
12. **Re-evaluate:** increase capacity only when the bottleneck is short bursts and memory suffices.

A solid policy explicitly states what happens when capacity fills: the producer waits, events are dropped, requests are rejected, or data goes to a durable backlog.

## 21. Practical Example: Three Order-Processing Branches

An Order Publisher sends events to:
- Inventory: must receive every transition.
- Analytics: can accept sampling during peak hours.
- Dashboard: only needs the latest state.

Choices:
- Inventory uses a durable log or non-dropping stream; do not rely on best-effort offer.
- Analytics can use offer with a drop callback and metrics, if business rules allow sample loss.
- Dashboard can use a state store/latest-value channel to coalesce updates by order ID.

Do not send all three branches through the same policy if data requirements differ. When independence in durability, replay, and offsets is needed, split sources or use a broker supporting separate consumer groups/subscriptions.

## 22. Lab Exercise: Handling Slow Subscribers

A Publisher emits OrderEvent to three Subscribers:
- Inventory processes 5,000 events/s.
- Analytics processes 3,000 events/s.
- Notification processes 500 events/s.
- An incoming burst reaches 6,000 events/s for 3 seconds.
- Each buffer is configured with capacity 1,024 items.

Answer:

1. With submit, which subscriber can make the producer wait?
2. With offer and onDrop returning false, which subscriber is likely to experience drops first?
3. Will Inventory and Analytics keep receiving events while Notification experiences drops?
4. Is a buffer of 1,024 enough to absorb the burst? Estimate the backlog for each subscriber.
5. Should the buffer be increased to 100,000? Analyze memory and latency.
6. How can Notification be moved to a durable queue?
7. If Dashboard only needs the latest state, how should coalescing work?
8. What metrics prove the subscriber has recovered after the burst?

<details>
<summary>Solution Hints</summary>

Notification is the slowest subscriber, so its buffer is at risk of filling first. With submit, the producer can be blocked by this subscriber even though Inventory and Analytics process faster. With offer, events can be delivered to Inventory and Analytics while dropped for Notification, creating uneven fan-out.

Theoretical backlog over 3 seconds:
- Inventory: max(0, 6,000 - 5,000) × 3 = 3,000 items.
- Analytics: max(0, 6,000 - 3,000) × 3 = 9,000 items.
- Notification: max(0, 6,000 - 500) × 3 = 16,500 items.

These numbers assume steady rates and no other demand/buffers; they show 1,024 items is insufficient to absorb the entire burst without another mechanism. Increasing to a huge buffer can hold large payloads and raise event age; check memory budgets and latency. Critical notifications should be written to a durable queue/outbox with retries and idempotency. Dashboard can coalesce by order ID to retain the latest state. Monitor lag, drops, consume rate, event age, queue wait, and time to return to normal lag levels.

</details>

### Self-Check Questions

1. **Which API sends demand?** Subscription.request(n).
2. **How does submit handle a full buffer?** Waits for capacity and may block the producer.
3. **How does offer handle a slow subscriber?** Calls onDrop and can drop the item for that subscriber.
4. **What does returning true from onDrop mean?** Requests retrying sending the item once.
5. **How does offer with timeout differ from regular offer?** Can wait for capacity within a time bound before applying onDrop.
6. **If one subscriber experiences a drop, do other subscribers lose the item too?** No; each subscriber has its own buffer and outcome.
7. **Does SubmissionPublisher persist events durably?** No; buffers live in memory.
8. **Why should you avoid blocking in onDrop?** The callback runs on the publish path and can stall the producer.
9. **Do large buffers solve sustained overload?** No; they only delay filling and increase memory/latency.
10. **When is a durable broker needed?** When individual consumers need durable delivery, replay, and independent processing.

## 23. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Demand** | Number of items a Subscriber asks a Publisher to emit |
| **Subscription** | Request and cancel contract between Publisher/Subscriber |
| **Subscriber lag** | Estimated number of items sent but not yet consumed |
| **SubmissionPublisher** | Asynchronous publisher with a dedicated buffer per subscriber |
| **submit** | Publish and wait when buffer capacity is lacking |
| **offer** | Attempt non-blocking publish and apply onDrop when subscriber lags |
| **Timed offer** | Offer with a bounded wait duration |
| **onDrop** | Callback deciding whether to retry once when subscriber lacks capacity |
| **Backpressure** | Throttling upstream according to downstream capacity |
| **Drop newest** | Discarding newly arriving items when unable to accept |
| **Coalescing** | Merging multiple updates into the latest state |
| **Admission control** | Limiting acceptance of additional work |
| **Durable backlog** | Durably stored queue/log for retries and replay |
| **Fan-out** | Emitting one item to multiple subscribers |
| **Event age** | Time elapsed from event creation until processing |

## 24. Conclusion

Flow defines demand via Subscription.request(n), while SubmissionPublisher provides dedicated per-subscriber buffers and publish policies suited to downstream conditions. submit prioritizes waiting for capacity to continue delivering items; offer allows the producer to continue and applies a callback when a subscriber is slow; timed offer bounds how long to wait before handling lack of capacity.

No single policy fits every event type. Choose based on semantics: whether data can be dropped, coalesced, rejected, or must be durably persisted. Monitor lag, demand, drops, callback duration, event age, and executor saturation; test with slow subscribers and realistic bursts. When buffers fill, the system must make an explicit decision to preserve essential data and keep load within operational bounds.
