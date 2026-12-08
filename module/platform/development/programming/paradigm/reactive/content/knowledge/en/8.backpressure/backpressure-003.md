# How Backpressure Differs from Rate Limiting and Flow Control

When a reactive system receives data faster than it can process it, queues can grow indefinitely, latency can balloon, or memory can run out. There are multiple ways to handle this situation, yet **backpressure**, **rate limiting**, and **flow control** address different facets of the problem. Choosing the wrong mechanism easily leaves a pipeline overloaded even though it appears bounded on the surface.

This lesson belongs to the **Backpressure** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the Reactive Streams backpressure mechanism; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on distinguishing demand-based throttling from rate-limiting policies and broader flow-control mechanisms.

After this lesson, you will be able to:

- Explain backpressure based on Subscriber demand and the `request(n)` contract.
- Distinguish limiting the number of currently requested elements from limiting the number of elements per unit of time.
- Identify flow control at the application, protocol, and system levels.
- Choose how to handle sources that can pause versus hot sources that cannot wait.
- Correctly interpret `limitRate`, `onBackpressureBuffer`, `delayElements`, and concurrency limits in Reactor.

## 1. Three different questions

Let us start with the three questions each mechanism answers:

| Mechanism | Core question | Regulated quantity |
|---|---|---|
| **Backpressure** | How many more elements can the consumer currently accept? | Demand or the number of elements permitted for emission on a subscription. |
| **Rate limiting** | Within a time interval, how many requests is the system allowed to process or accept? | Time-based rate, such as 100 requests/second. |
| **Flow control** | How must the sender adjust transmission to match the receiver's current capacity or buffer space? | Credits, windows, queues, busyness, or available capacity. |

Flow control is a broad concept. Backpressure is a form of demand-feedback control, often viewed as a data-stream-level flow-control mechanism. Rate limiting is a rate-capping policy; it can participate in a larger flow-control system, but it does not automatically replace backpressure.

## 2. Backpressure: emitting according to consumer demand

In Reactive Streams, a `Subscriber` communicates demand via `Subscription.request(n)`. `n` is the number of additional elements the Subscriber is ready to receive on that subscription. The Publisher must honor the accumulated demand and must not emit `onNext` signals exceeding the requested count.

For example, a Subscriber requesting in batches:

```java
final class BatchSubscriber<T> implements Subscriber<T> {
    private Subscription subscription;
    private int remainingInBatch = 20;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(20);
    }

    @Override
    public void onNext(T item) {
        process(item);

        if (--remainingInBatch == 0) {
            remainingInBatch = 20;
            subscription.request(20);
        }
    }

    @Override
    public void onError(Throwable error) {
        log.error("Stream failed", error);
    }

    @Override
    public void onComplete() {
        log.info("Stream completed");
    }

    private void process(T item) {
        // Process a single element.
    }

}
```

The example initializes the remaining element count before calling `request(20)`, then requests the next batch after processing all 20 elements. Doing so also handles the case where the Publisher emits signals synchronously inside the `request` call. In a real application, synchronization must be added if batch state is also accessed from another thread. A Subscriber does not need to request all data up front; it can request only after finishing what it currently holds.

A basic demand flow:

```text
Subscriber                         Publisher
    |                                  |
    | -------- request(20) ----------> |
    |                                  |
    | <--------- onNext(1) ----------- |
    | <--------- onNext(2) ----------- |
    |              ...                 |
    | <-------- onNext(20) ----------- |
    |                                  |
    |        batch processed           |
    | -------- request(20) ----------> |
    |                                  |
```

Backpressure regulates the amount of data currently permitted across a subscription. The number `20` does not mean 20 elements per second. If the consumer processes 20 elements in 10 milliseconds, it can request the next batch very quickly. If each element takes one second, the request cadence slows down accordingly.

That is the key point: **backpressure reflects the consumer's current capacity to accept data, rather than imposing a fixed wall-clock rate**.

### When the source can honor demand

If the Publisher controls its data source, it can slow down or pause fetching when no demand remains. For instance, a publisher reading from a paginated source can query the next page only after downstream requests more elements. This avoids building up large intermediate queues.

For a source that cannot pause—such as a sensor, a callback from an external library, or a hot event stream—the system must decide what happens when data arrives while downstream is not ready: buffer it, drop elements, keep the latest value, or signal an error when a limit is exceeded. These policies handle the mismatch between source and consumer; they do not make a hot source naturally obey demand.

## 3. Rate limiting: limiting speed over time

A rate limiter enforces a budget over time. For example:

- An API key may be called at most 100 times per second.
- A service sends at most 5 emails per second to a provider.
- A worker starts at most 30 tasks per minute.

A rate limiter typically needs a notion of time and a policy when the budget is exhausted. It can reject, delay, or queue requests until new budget becomes available.

A common algorithm is the **token bucket**. The bucket has a maximum capacity `B`; tokens are replenished at a rate of `r` tokens per second. Each request consumes one or more tokens. If the bucket lacks sufficient tokens, the request is rejected or waits according to the application's policy.

```text
             replenish r tokens/second
                      |
                      v
              +---------------+
              |    TOKEN      |
              |    BUCKET     |  max capacity B
              +---------------+
                      |
                request token
                      |
             +--------+--------+
             |                 |
       enough tokens     insufficient tokens
             |                 |
             v                 v
           allow         reject or wait
```

Token bucket allows short bursts if the bucket has accumulated tokens, while still capping the average rate at the replenishment rate. Other algorithms such as fixed window, sliding window, and leaky bucket handle bursts and window boundaries differently.

Rate limiting does not necessarily know how much demand the consumer has. For example, an API gateway may limit a client to 100 requests/second even when the backend is mostly idle. Conversely, a Subscriber can request 100 elements at once and finish them in a few milliseconds; `request(100)` itself imposes no per-second rate limit.

## 4. Flow control: adjusting data transmission to receiver capacity

Flow control describes how a sender and receiver coordinate to avoid overwhelming the receiver. Mechanisms can exist at multiple layers:

| Layer | Example | How coordination works |
|---|---|---|
| Reactive Streams | `Subscription.request(n)` | Subscriber grants additional demand to the Publisher. |
| Message broker | Consumer prefetch or credits | Broker only sends messages within the unacknowledged limit. |
| Network transport | TCP receive window | Receiver advertises receive capacity; sender adjusts in-flight data. |
| HTTP/2 | Stream or connection flow-control window | Sender consumes credits and continues only upon receiving window updates. |
| Application | Semaphore or queue bound | Producer accepts more work only when slots or capacity remain. |

These mechanisms can coexist. An application using Reactive Streams still runs over TCP; TCP flow control protects socket receive buffers, while application backpressure regulates element emission in the pipeline. TCP does not know whether a `Flux<Order>` element has finished business processing. Likewise, Reactive Streams `request(n)` does not directly control the TCP window.

Flow control is often based on credits or windows. For example, a message broker consumer might allow at most 50 unacknowledged messages. When acknowledging a message, the consumer releases one credit so the broker can send the next message. This resembles count-based demand, though the protocol and credit release timing belong to the broker.

## 5. Comparing with an overload scenario

Suppose a source produces 1,000 events per second, while the consumer can process only 200 events per second.

**Using backpressure:** if the source supports pausing or reading on demand, the consumer requests elements only when it has processing capacity. The actual emission rate drops to match the consumption pace. If the source is forced to emit continuously, an additional policy is required for data that cannot wait.

**Using rate limiting:** the system caps acceptance or processing at 200 events per second. The remaining 800 events per second must be rejected, delayed, stored in a bounded queue, or handled under another policy. If queued unboundedly, the rate limiter simply shifts the overload point into memory.

**Using flow control:** producer and consumer exchange capacity—for instance, the consumer grants 200 credits and replenishes credits after processing. The producer transmits data only while credits remain. Concrete implementations may rely on demand, windows, or limits on unacknowledged messages.

The three mechanisms can be combined. A service might use flow control to cap in-flight tasks, backpressure to protect each reactive pipeline, and a rate limiter to respect an external API quota.

## 6. Interpreting Reactor operators accurately

Reactor operators have similar names yet control different quantities.

### `limitRate`: splitting upstream requests

```java
Flux<Order> orders = orderSource
    .limitRate(64);
```

`limitRate(64)` regulates how Reactor requests data from upstream in bounded batches. It is useful for avoiding a huge upstream request and pacing element fetching according to downstream demand.

`limitRate` does **not** mean at most 64 elements per second. If downstream processes quickly and keeps requesting, subsequent batches can be requested continuously. This parameter relates to demand batching/prefetch, not a time-based quota.

### `onBackpressureBuffer`: storing elements when downstream has not yet received them

```java
Flux<Event> buffered = hotEvents
    .onBackpressureBuffer(500);
```

This operator uses a bounded buffer to hold incoming elements until downstream can receive them. When the limit is exceeded, the pipeline signals an overflow error according to the selected overload policy. A buffer is useful for absorbing short bursts, but it does not increase consumer processing capacity.

If the source remains faster than the consumer for an extended period, the buffer will fill up. Therefore, size it based on acceptable bursts, available memory, and how the system handles overflow. Unbounded buffers usually only postpone out-of-memory failures.

### `onBackpressureDrop` and `onBackpressureLatest`: intentional data loss

```java
Flux<Metric> sampledState = hotMetrics
    .onBackpressureLatest();

Flux<AuditEvent> bestEffort = hotAuditEvents
    .onBackpressureDrop(event -> recordDropped(event));
```

`onBackpressureDrop` discards elements arriving while downstream has no demand; a callback can be provided to record dropped elements. `onBackpressureLatest` retains the newest value while downstream is unready, replacing older pending values with newer ones.

These two strategies are suitable only when business rules allow data loss. For example, a monitoring dashboard usually needs only the latest state, whereas payment or audit events generally must be preserved. Verify the semantics of the specific source and operators in the pipeline: `onBackpressure...` operators handle lack of demand via buffer/drop/latest per their policy; they do not make a hot source capable of pausing emission.

### `delayElements`: spacing elements out in time

```java
Flux<Event> paced = events
    .delayElements(Duration.ofMillis(100));
```

This example adds a delay between elements within a subscription, pacing emission to roughly one element per 100 milliseconds when no other factors dominate. It can be useful to slow down a single stream, but it is not a shared rate limiter across multiple subscriptions or multiple instances. Neither does it enforce a global API quota by itself.

### Concurrency limits are not requests-per-second limits

```java
Flux<Result> results = requests
    .flatMap(this::callRemoteService, 8);
```

The parameter `8` limits how many inner publishers are subscribed to concurrently as configured on `flatMap`. This controls the number of simultaneously running tasks and helps protect resources. If each task finishes very quickly, the system can still start many more than 8 tasks per second. To limit rate over time, a dedicated rate limiter is required.

## 7. Choosing a mechanism by goal

| Goal | Mechanism to consider | Questions to answer |
|---|---|---|
| Consumer only wants to receive when it has capacity | Backpressure via `request(n)` | Can the source pause or read only on demand? |
| External API has a quota of 100 requests/second | Rate limiter | Does the quota apply per user, API key, instance, or cluster-wide? |
| Must not have more than 20 concurrent tasks | Concurrency limit or semaphore | When are slots released, including on errors or timeouts? |
| Broker should not send too many unacked messages | Flow control via prefetch/credits | Do acks release credits and does the broker persist messages durably? |
| Only need the latest state | Latest/conflation | Can intermediate states be ignored? |
| Need to keep all events during a short burst | Bounded buffer | On overflow, will you retry, persist, reject, or fail? |

Before choosing, clearly define which elements may be lost, maximum wait time, memory limits, quota scope, and how to recover when downstream is slow. These decisions belong to business and operational requirements and cannot be deduced from operator names alone.

## 8. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| `request(100)` means 100 elements/second | `request` carries no time unit. | It grants permission to emit up to 100 more elements for the subscription. |
| `limitRate(100)` limits to 100 elements/second | `limitRate` throttles upstream demand batches. | Use a rate limiter when a time-based quota is required. |
| Buffers solve every overload condition | Sustained arrival rates higher than processing rates will fill the buffer. | Set bounds, measure overflows, and define a full-buffer policy. |
| Concurrency limits equal rate limits | Fast-completing tasks can be replaced continuously. | Concurrency bounds running work; rate limits bound starts per unit time. |
| TCP flow control guarantees business consumers won't overload | TCP only regulates byte transfer between endpoints. | Throttling is still needed at the message or application pipeline layer. |
| Drop or latest still preserves all data | These strategies actively discard elements. | Use only when business semantics permit dropping or conflating data. |

## 9. Scenario exercise

An application receives continuous temperature readings from a sensor. A dashboard only needs to display the latest temperature every 500 milliseconds. At the same time, another stream writes threshold-exceeded alert events to a store; every alert must be retained. The storage service allows at most 40 writes per second.

Determine the policy for each stream:

1. For the dashboard, the latest value can be kept while the UI is busy and intermediate values discarded, because the goal is current state.
2. For alerts, drop/latest must not be used if full retention is required. A bounded buffer or durable queue is needed, along with a full-buffer handler and controlled retries.
3. Before the storage service, a rate limiter is needed to enforce the 40 writes per second limit. Backpressure or concurrency limits are still needed to control pending and in-flight work.
4. If the sensor source supports on-demand sampling, demand can be coordinated to reduce incoming data. If the sensor emits continuously, a hot-source policy must be applied.

The key takeaway is that the two streams have different data requirements despite originating from the same sensor. The display stream prioritizes freshness; the alert stream prioritizes completeness; the storage service adds a rate quota. No single mechanism can express all three requirements.

## 10. Pre-production checklist

- Clarified whether you need to limit demand, time-based rate, concurrency, or queue capacity.
- Identified whether the source is cold/pullable or hot/push-only and whether it can pause.
- Every buffer is bounded and has an overflow handler.
- Drop/latest is used only where business rules allow losing or conflating data.
- Rate limiters have an explicit quota scope: per subscription, user, process, instance, or cluster-wide.
- Distinguished limiting simultaneously running tasks from limiting tasks started within a time window.
- Metrics exist for demand, queue length, dropped elements, overflows, latency, and rate-limit hits.
- Tested both short bursts and sustained high load; verified the system recovers when load drops.

By distinguishing these three mechanisms, you will design `Mono`/`Flux` pipelines that match requirements more closely: backpressure lets consumers regulate demand, rate limiting enforces time-based quotas, and flow control coordinates transmit and receive capacity at every layer of the system. Combining the right layers keeps overload under control while preserving application data semantics.
