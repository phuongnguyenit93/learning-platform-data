# How Slow Branches Affect Fan-Out to Multiple Subscribers

## 1. The multi-subscriber problem in dataflow

In **DATAFLOW_PROGRAMMING**, a single data source can emit the same event to multiple downstream nodes. For example, an order stream is sent simultaneously to an analytics service, a notification service, and an audit store. Each recipient has different processing speeds, latency requirements, and criticality.

Trouble arises when one branch processes slower than the others. If the system forces every recipient to move at the same pace, the slowest branch caps overall emission speed. If each branch has its own buffer, the slow branch can build backlog until capacity runs out. If you drop or coalesce to avoid backlog, some recipients will not observe every event.

```mermaid
flowchart LR
    P["Publisher / source"] --> F["Fan-out / multicast"]
    F --> Q1["Queue A"] --> A["Analytics\nfast"]
    F --> Q2["Queue B"] --> B["Notifications\nmedium"]
    F --> Q3["Queue C"] --> C["Audit\nslow"]
```

This is the problem of **fan-out** (distributing one stream to multiple recipients) and **flow control**. Each subscriber can have its own demand and consumption speed. The design must dictate how one slow branch affects the publisher and the remaining branches.

This lesson belongs to the **Flow Control** chapter in the **DATAFLOW_PROGRAMMING** module. After this lesson, you will be able to:

- Distinguish broadcast/multicast from load-sharing work queues across consumers.
- Explain head-of-line blocking and how one slow subscriber affects others.
- Compare slowest-subscriber backpressure against independent per-subscriber buffers.
- Select policies when a subscriber runs out of capacity: block, reject, drop, coalesce, disconnect, or durable storage.
- Estimate time-to-full for buffers and monitor lag per branch.
- Design fan-out suited for `CompletableFuture`, Reactive Streams, and message brokers.

## 2. Broadcast vs. competing consumers

Two distribution patterns are frequently confused:

| Pattern | Delivery semantics | Purpose |
|---|---|---|
| **Broadcast / multicast** | Every event is delivered to every subscribed consumer per contract | Multiple systems need to observe the same event |
| **Competing consumers / work queue** | Each event is taken and processed by one consumer in a group | Share load across workers doing the same kind of work |

For example, if three consumers—`analytics`, `notification`, and `audit`—all need to receive `OrderCreated` events, you need broadcast. If three workers send emails and only one worker should send each email, you need competing consumers.

```mermaid
flowchart TB
    subgraph Broadcast
        P1["Event"] --> F["Fan-out"]
        F --> A1["Analytics"]
        F --> N1["Notification"]
        F --> U1["Audit"]
    end
    subgraph WorkQueue
        P2["Task"] --> Q["Shared queue"]
        Q --> W1["Worker 1"]
        Q --> W2["Worker 2"]
        Q --> W3["Worker 3"]
    end
```

In broadcast, each subscriber progresses independently. In a work queue, a consumer taking a task removes it from the shared queue so other consumers do not receive that task. Using a single shared queue when broadcast is required causes other subscribers to miss events.

## 3. Slow branches and head-of-line blocking

Suppose a publisher emits 1,000 events/second to three subscribers:

| Subscriber | Processing capacity | Role |
|---|---:|---|
| `analytics` | 1,200 events/second | Fast aggregation |
| `notification` | 800 events/second | Calls notification service |
| `audit` | 250 events/second | Slow logging and storage |

If synchronous fan-out invokes each subscriber's `onNext` sequentially on the same thread, one subscriber taking 40 ms makes the publisher wait 40 ms before moving to the next recipient. This is **head-of-line blocking**: one slow item or branch stalls progress for the rest.

Even if calling each subscriber sequentially is normally fast, if a subscriber's callback performs synchronous I/O or heavy work, emission timing for every branch can become dominated by the slowest branch.

### 3.1. Progress-coupling models

| Fan-out model | When one subscriber is slow | Impact on fast branches |
|---|---|---|
| **Synchronous sequential** | Emit waits for current callback to finish | Directly slowed; suffers head-of-line blocking |
| **Lockstep / slowest subscriber** | Publisher emits only when all subscribers have demand | Shared rate capped by slowest subscriber |
| **Independent bounded buffers** | Each subscriber gets its own queue | Fast branches proceed until slow branch's queue fills |
| **Independent durable offsets** | Each subscriber reads a log at its own offset | Fast branches stay independent; slow branch builds log lag |
| **Drop/coalesce per subscriber** | Slow branch drops or merges data per policy | Fast branches never wait, yet slow branch loses some data |

No single fan-out model fits every problem. If all subscribers must receive every event with zero data loss, the system must either buffer backlog or slow the source. If the source cannot be slowed and memory is finite, you need retention limits, spilling, or an accepted data-loss policy.

## 4. Slowest-subscriber backpressure

One multicast strategy is **coupling subscriber demand**. The publisher emits the next item only when all required subscribers have demand or buffer space per contract. Under simple lockstep, maximum emission rate is bounded by the slowest subscriber:

\[
\lambda_{publish}\le\min(\mu_1,\mu_2,\ldots,\mu_n),
\]

where \(\mu_i\) is the sustainable consumption rate of subscriber `i`.

In the earlier example, `audit` processes only 250 events/second, so the publisher must throttle down to at most ~250 events/second if every recipient must keep up without backlog buffers.

### 4.1. Pros and cons

**Pros:**

- Avoids maintaining large per-subscriber backlogs.
- Preserves order and keeps all subscribers aligned on the same event stream.
- Produces clear overload signals back upstream.

**Cons:**

- One slow subscriber reduces throughput for the entire group.
- Fast branches sit idle despite having spare processing capacity.
- If the slow subscriber awaits an upstream task blocked by this very backpressure, a wait cycle can form.
- Unsuitable when subscribers have vastly different SLAs and capacities.

This strategy fits when all subscribers are mandatory participants in one transaction or must stay synchronized—for example, a pipeline requiring confirmation from all three replicas before publishing completion.

## 5. Per-subscriber buffers

Another approach assigns **each subscriber its own queue**. The publisher pushes copies or immutable references of an event into each queue; each subscriber consumes at its own speed.

```mermaid
flowchart LR
    P["Publisher"] --> F["Fan-out"]
    F --> Q1["Queue A\ncapacity 100"] --> A["Subscriber A"]
    F --> Q2["Queue B\ncapacity 500"] --> B["Subscriber B"]
    F --> Q3["Queue C\ncapacity 1,000"] --> C["Subscriber C"]
```

In this design, fast subscribers keep processing without waiting for slow ones, as long as the slow branch's queue has not filled and the publish policy permits. Yet each queue has a limit; if arrival rate stays higher than consumption rate, that queue eventually fills.

### 5.1. Calculating time until queue fills

For subscriber `i`'s queue:

- \(K_i\): capacity in tokens;
- \(B_i(0)\): initial waiting tokens;
- \(\lambda\): rate at which publisher sends to the subscriber;
- \(\mu_i\): rate at which the subscriber consumes.

If \(\lambda>\mu_i\) and both rates are roughly steady, approximate time until the queue fills is:

\[
t_{full,i}\approx\frac{K_i-B_i(0)}{\lambda-\mu_i}.
\]

For example, publisher emits 1,000 events/second, `audit` consumes 250 events/second, queue capacity is 5,000, and it starts empty:

\[
t_{full}\approx\frac{5,000}{1,000-250}=6.67\text{ seconds}.
\]

Separate queues prevent fast branches from slowing immediately, yet only absorb rate differences for a finite duration. After ~6.67 seconds, the publisher must enforce an overflow policy for `audit` or throttle the source.

### 5.2. Total memory

When each subscriber has its own buffer, total retained tokens can be:

\[
B_{total}=\sum_{i=1}^{n}B_i.
\]

If each token averages \(S\) bytes, payload memory is approximately:

\[
M\approx S\sum_i K_i+M_{metadata}+M_{overhead}.
\]

Copying the full event per subscriber multiplies payload memory by branch count. Using immutable objects or shared payload references reduces copies, yet reference lifetimes must be managed carefully: never reuse or mutate an object while another subscriber is still reading it.

## 6. Policies when a branch runs out of capacity

When a subscriber's queue is full, the system must choose an explicit behavior. Policies may differ across branches.

| Policy | Behavior | Appropriate when | Consequence |
|---|---|---|---|
| **Block publisher** | Waits until subscriber has space | Every event must be delivered | Can slow down all subscribers |
| **Propagate backpressure** | Reduces or stops upstream demand | Source can be throttled | Slow branch propagates impact across whole pipeline |
| **Reject publish** | Signals inability to accept event | Caller can retry or return error | Rejections must be handled, never ignored |
| **Drop newest** | Discards newly arriving event on full branch | Latest data is not strictly required | Branch misses newest updates |
| **Drop oldest** | Evicts oldest waiting event | Freshness matters more than history | May lose event history needed for audit |
| **Latest / coalesce** | Keeps only latest state or merges by key | State telemetry, cache invalidation | Intermediate events are no longer retained |
| **Sample** | Forwards only a fraction of events | Statistical analytics tolerating sampling | Loses granular data; must document sampling rate |
| **Disconnect subscriber** | Detaches slow branch from publisher | Subscriber violates SLA | Subscriber must reconnect/replay if needed |
| **Spill / durable log** | Writes backlog to disk or broker | Must retain all events long-term | Increases I/O, retention, and operational work |

Do not force one uniform policy across all branches. For instance, an audit branch usually needs event preservation; a dashboard branch may need only the latest state; a metrics branch may tolerate sampling. Each subscriber's contract must explicitly state what may be dropped, merged, or replayed.

### 6.1. Drop-newest vs. drop-oldest differences

Suppose a queue already holds `[E1, E2, E3]` and a new event `E4` arrives:

| Policy | Queue afterward | Discarded events |
|---|---|---|
| Drop newest | `[E1, E2, E3]` | `E4` |
| Drop oldest | `[E2, E3, E4]` | `E1` |
| Keep latest | `[E4]` (with single-slot buffer) | `E1`, `E2`, `E3` |

Drop-newest preserves older history; drop-oldest prioritizes fresher data; keep-latest treats events as state updates. They are not interchangeable when consumers must process every state transition in order.

## 7. Branch isolation and bulkheads

**Bulkheads** partition resources into independent compartments so one slow or failing branch does not exhaust resources for others. In fan-out, isolate per subscriber using:

- Dedicated queues and capacities;
- Dedicated executors or worker pools;
- Dedicated concurrency limits;
- Dedicated timeouts and circuit breakers;
- Dedicated memory, connection, and retry quotas.

```mermaid
flowchart TB
    P["Publisher"] --> F["Fan-out"]
    F --> QA["Queue A"] --> EA["Executor A"] --> A["Analytics"]
    F --> QB["Queue B"] --> EB["Executor B"] --> B["Notifications"]
    F --> QC["Queue C"] --> EC["Executor C"] --> C["Audit"]
```

If `Audit` slows down, audit's queue/executor can fill up without starving `Analytics` workers. However, if the publisher blocks waiting to write into audit's queue, all publishing can still stall. For true isolation, define what happens when audit's queue is full: persist durably, reject, or throttle per policy; separate executors alone are insufficient.

### 7.1. Isolation does not eliminate shared limits

Three separate queues still share RAM, CPU, network, and disk. If combined capacities are too huge, multiple simultaneously slow subscribers can exhaust system resources. Enforce both per-subscriber quotas and a global budget, e.g.:

\[
\sum_i memory(queue_i)\le M_{fanout,budget}.
\]

Quotas can be weighted by criticality, while reserving headroom for metadata, in-flight tasks, serialization buffers, and other components.

## 8. Multicast in Reactive Streams

Reactive Streams defines `Publisher`, `Subscriber`, `Subscription`, and `Processor`. Each subscriber receives a `Subscription` and sends demand via `request(n)`. The publisher must honor each subscription's demand without emitting `onNext` beyond requested items.

With a multicast publisher, multiple independent subscriptions exist. However, **Reactive Streams does not mandate that all multicast implementations use the same buffering or backpressure policy**. Each specific Publisher/Processor must define how slow subscribers are handled.

### 8.1. Lockstep demand

A multicast processor may emit the next item only when every subscribed consumer has demand. This preserves complete event delivery for everyone, yet the subscriber with the lowest demand caps overall progress.

### 8.2. Per-subscriber buffering

Another implementation maintains a separate queue per subscriber. Fast subscribers keep receiving data; slow subscribers accumulate queues. When a queue fills, the implementation must block upstream, signal an error, drop, disconnect, or spill to another storage mechanism. When per-subscriber queues are bounded, that choice is a critical flow-control decision rather than an internal detail to ignore.

### 8.3. Demand and concurrency are two separate limits

`request(n)` limits how many items a publisher may emit on a subscription. It does not dictate how many callbacks execute concurrently. If a subscriber receives 100 items and turns each into a `CompletableFuture`, 100 in-flight tasks can be spawned despite having only a few workers. Bound concurrency and pending tasks at async processing boundaries.

Example per-subscriber throttling logic:

```text
onSubscribe(subscription):
    keep subscription
    request(initialDemand)

onNext(item):
    enqueue item if local capacity is available
    process item
    when processing completes:
        request(1) more item

if local capacity is full:
    stop requesting, or apply the declared overflow policy
```

This pseudocode illustrates capacity-driven demand. A real implementation must handle concurrency, errors, subscription cancellation, and ensure `request` is never invoked after termination per contract.

## 9. Message brokers and consumer lag

In distributed systems, a broker can maintain a durable log or queues so each consumer advances its own offset. Fast consumers read near the tail of the log; slow consumers incur large **consumer lag** without necessarily slowing down fast consumers.

```mermaid
flowchart LR
    P["Producer"] --> L["Durable event log"]
    L -->|"offset A"| A["Consumer A\nlow lag"]
    L -->|"offset B"| B["Consumer B\nmedium lag"]
    L -->|"offset C"| C["Consumer C\nhigh lag"]
```

Each consumer tracks its own offset or read cursor. This provides stronger progress isolation than in-RAM queues, though storage capacity is still finite. When a consumer lags past retention, older data may be deleted before it is read.

Key decisions required:

- **Time/size retention:** how long or how many bytes the log retains.
- **Offset commits:** commit after successful processing or before processing; this governs data-loss vs. duplicate risk.
- **Replay:** whether consumers may rewind and reread from older offsets.
- **Consumer groups:** consumers within the same group usually share partitions to scale load; distinct groups read the same log independently.
- **Lag alerts:** alert when offset lag or event age exceeds SLAs.

A consumer group with multiple workers typically acts as **competing consumers per partition**, not every worker receiving every event. If analytics, audit, and notification all need every event, they normally need independent subscriptions/groups under the broker model.

## 10. Ordering, errors, and subscriber lifecycle

When distributing to multiple recipients, define ordering scope:

- Publisher-wide global FIFO;
- Per-subscriber FIFO;
- Per-key/partition FIFO;
- Or ordering guaranteed only within batches.

If each subscriber uses its own worker pool, completion order can diverge from initial emission order. When consumers require ordering, process sequentially per key, attach sequence numbers, or reorder before commit. Do not assume a FIFO queue guarantees completion order when multiple workers pull tasks concurrently.

### 10.1. Subscriber errors

A subscriber may fail due to timeouts, dropped connections, decoding errors, or callback exceptions. Fan-out must specify:

- Does one subscriber's error break publishing for other subscribers?
- Are retries done per branch?
- Do retries preserve order and remain bounded?
- From where does a reconnecting subscriber replay?
- When is a subscriber marked unhealthy and disconnected?

Do not let an exception from one subscriber's callback accidentally escape the fan-out loop and prevent subsequent subscribers from receiving the event, unless the contract requires atomic multi-branch delivery. If atomic delivery is needed, use appropriate storage/transactions; a callback loop does not provide atomicity.

### 10.2. Cancellation and re-subscription

When a subscriber cancels, release its queue, permits, timers, and per-subscriber state. When it re-subscribes, define whether it starts from the latest event, committed offset, or replays from an earlier point. Never retain queues for cancelled subscribers indefinitely.

## 11. Java 17 example: independent per-recipient buffers

The following example illustrates fan-out with one bounded queue per subscriber. Each branch has its own overflow policy: `analytics` uses `DROP_OLDEST` to prioritize fresher data; `audit` uses `REJECT` to surface inability to accept more. The publisher still attempts delivery to remaining branches and returns per-branch results.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.LongAdder;

public class FanOutBufferDemo {
    record Event(long id, String type) {}

    enum OverflowPolicy { REJECT, DROP_NEWEST, DROP_OLDEST }

    enum OfferResult {
        ENQUEUED,
        DROPPED_NEWEST,
        ENQUEUED_AFTER_DROPPING_OLDEST,
        REJECTED
    }

    static final class SubscriberBuffer<T> {
        private final String name;
        private final ArrayBlockingQueue<T> queue;
        private final OverflowPolicy policy;
        private final LongAdder dropped = new LongAdder();

        SubscriberBuffer(String name, int capacity, OverflowPolicy policy) {
            this.name = name;
            this.queue = new ArrayBlockingQueue<>(capacity);
            this.policy = policy;
        }

        synchronized OfferResult offer(T item) {
            if (queue.offer(item)) {
                return OfferResult.ENQUEUED;
            }

            return switch (policy) {
                case REJECT -> OfferResult.REJECTED;
                case DROP_NEWEST -> {
                    dropped.increment();
                    yield OfferResult.DROPPED_NEWEST;
                }
                case DROP_OLDEST -> {
                    T removed = queue.poll();
                    if (removed == null) {
                        // Consumer just drained an item; retry enqueue.
                        yield queue.offer(item)
                                ? OfferResult.ENQUEUED : OfferResult.REJECTED;
                    }
                    dropped.increment();
                    yield queue.offer(item)
                            ? OfferResult.ENQUEUED_AFTER_DROPPING_OLDEST
                            : OfferResult.REJECTED;
                }
            };
        }

        T poll() { return queue.poll(); }
        int depth() { return queue.size(); }
        long droppedCount() { return dropped.sum(); }
        String name() { return name; }
    }

    static final class FanOutHub<T> {
        private final CopyOnWriteArrayList<SubscriberBuffer<T>> subscribers =
                new CopyOnWriteArrayList<>();

        void add(SubscriberBuffer<T> subscriber) {
            subscribers.add(subscriber);
        }

        Map<String, OfferResult> publish(T item) {
            Map<String, OfferResult> results = new LinkedHashMap<>();
            for (SubscriberBuffer<T> subscriber : subscribers) {
                results.put(subscriber.name(), subscriber.offer(item));
            }
            return results;
        }
    }

    public static void main(String[] args) {
        FanOutHub<Event> hub = new FanOutHub<>();
        var analytics = new SubscriberBuffer<Event>(
                "analytics", 4, OverflowPolicy.DROP_OLDEST);
        var audit = new SubscriberBuffer<Event>(
                "audit", 2, OverflowPolicy.REJECT);

        hub.add(analytics);
        hub.add(audit);

        for (long id = 1; id <= 3; id++) {
            System.out.println(hub.publish(new Event(id, "OrderUpdated")));
        }

        System.out.println("analytics depth=" + analytics.depth());
        System.out.println("audit depth=" + audit.depth());
        System.out.println("audit next=" + audit.poll());
    }
}
```

Save as `FanOutBufferDemo.java`, compile, and run with JDK 17 or later:

```bash
javac FanOutBufferDemo.java
java FanOutBufferDemo
```

With three events:

- `analytics` has capacity 4, so it accepts all three events.
- `audit` has capacity 2, so the first two events are queued; the third is rejected solely for the audit branch.
- Audit's rejection does not stop `analytics` from receiving the third event.
- If `audit` is a mandatory branch, the caller must inspect the `REJECTED` result and persist the event to a durable log or fail the publish. Return values must never be ignored.

This example demonstrates queues and policies, not a complete `Flow.Publisher`: it lacks subscription demand management, workers, shutdown, replay, or atomic transactions. `ArrayBlockingQueue` guards queue structure; `offer` is synchronized so multiple producers cannot race through the drop-oldest sequence on the same subscriber. Consumers can call `poll()` from separate workers.

## 12. Testing fan-out with slow subscribers

Verify the following scenarios:

1. **All subscribers fast:** every branch receives all events in contract order.
2. **One slow subscriber:** that branch's queue grows; fast branches continue progressing if using independent buffers.
3. **Slow branch queue full:** configured overflow policy executes and corresponding metrics increment.
4. **Subscriber hangs inside callback:** publisher does not block unexpectedly; if callbacks are synchronous, tests must expose head-of-line blocking.
5. **Subscriber fails:** errors are isolated or propagated according to contract.
6. **Subscriber cancels:** queues, permits, and state are released.
7. **Subscriber reconnects:** data replays or resumes from offset per rules.
8. **Bursts:** buffers never exceed capacity and total memory stays within budget.
9. **Multiple slow subscribers:** global quota is respected even before individual queues hit their separate limits.
10. **Ordering:** with multiple workers, verify emission FIFO and completion order within guaranteed scopes.

Key metrics should be tagged per subscriber:

| Metric | Question to answer |
|---|---|
| `subscriber_queue_depth` | Which branch is accumulating backlog? |
| `subscriber_oldest_event_age` | How long has the oldest data been waiting? |
| `subscriber_delivery_rate` | What is the branch's actual consumption rate? |
| `subscriber_demand` | How much unused demand remains? |
| `subscriber_drop_count` | How many events were dropped/coalesced? |
| `subscriber_reject_count` | How many times did the branch fail to accept an event? |
| `subscriber_lag` | How far behind the publisher/log is the consumer? |
| `fanout_publish_latency` | How long does publishing an event across branches take? |

Do not watch only total queue depth. An audit branch can accumulate massive lag while total queue depth looks small because other branches are empty. Alert per subscriber against individual SLAs.

## 13. Workflow for choosing a fan-out strategy

Before picking a mechanism, answer:

1. **Must every recipient receive every event?** If yes, drop/coalesce are unsuitable.
2. **Can the source be slowed down?** If yes, backpressure can propagate backward; if no, use durable buffers or overflow policies.
3. **Do branches have different SLAs?** If so, separate queues/executors usually provide isolation.
4. **Can maximum backlog be estimated?** Base it on arrival rate, service rate, bursts, payload sizes, and disconnect duration.
5. **Do subscribers require replay?** If yes, use durable logs/offsets rather than RAM-only queues.
6. **At what scope must ordering hold?** Global, per subscriber, or per key.
7. **What happens if a subscriber lags for too long?** Wait, reject, disconnect, spill, or mark unhealthy.

Some starting guidelines:

| Problem | Usually appropriate strategy |
|---|---|
| Multiple mandatory branches must finish before commit | Lockstep backpressure or durable fan-out with per-branch ACK |
| Dashboard needs latest state | Per-subscriber latest/coalesce |
| Audit needs all events and replay | Durable log, independent offsets, sufficient retention |
| Analytics can tolerate delayed processing | Dedicated queue/broker, lag monitoring, and replay |
| Notifications calling slow external APIs | Bulkheads, concurrency limits, bounded queues, and bounded retries |
| High-rate telemetry unable to pause source | Sampling/coalescing or budgeted durable storage |

It is impossible to simultaneously guarantee every subscriber receives every event, keep memory finite, never slow the source, and never reject or drop data when a subscriber can stall indefinitely. At least one constraint must be relaxed or replaced with durable storage under finite retention.

## 14. Practice exercises

**Exercise 1 — Calculate time to fill queues.** A publisher emits 2,000 events/second. Subscriber A processes 2,500/s, B processes 1,500/s, and C processes 500/s. Each has a separate queue of capacity 6,000, initially empty. Without backpressure, which branch fills first and after how long?

**Exercise 2 — Lockstep vs. independent buffers.** Three subscribers are mandatory audit, latest-state dashboard, and replayable analytics. Choose a strategy per branch and explain why a single shared policy is unsuitable.

**Exercise 3 — Broadcast vs. competing consumers?** Three workers send emails, while three systems—analytics, audit, and notification—all need `OrderCreated` events. Classify both groups and explain why putting all six consumers on one shared queue misses the goal.

**Exercise 4 — Head-of-line blocking.** A publisher calls `onNext` sequentially. Subscriber A takes 2 ms, B takes 100 ms, and C takes 3 ms. If each publish waits for callbacks to return, what is the minimum time for one publish cycle? What isolation avoids B's direct impact?

**Exercise 5 — Demand and buffers.** A multicast publisher emits only when all three subscribers have demand. Current demand is 10, 3, and 0 respectively. How many items can the publisher emit in lockstep before needing more demand? What happens to the other two subscribers?

**Exercise 6 — Overflow policies.** A queue holds `[E1,E2,E3]`, and event `E4` arrives. Describe the outcome of drop-newest, drop-oldest, and keep-latest. For audit requiring every event, which policy is suitable?

### Suggested answers

- **Exercise 1:** A does not accumulate because it consumes faster than arrival. B grows at `2,000-1,500=500` events/s, filling in `6,000/500=12 seconds`. C grows at `2,000-500=1,500` events/s, filling in `6,000/1,500=4 seconds`; C fills first.
- **Exercise 2:** Audit should use a durable log or confirmed backpressure/reject without dropping. Dashboard can use latest/coalesce since only current state is needed. Analytics can use its own queue/log with offsets and replay; one slow consumer should not halt the dashboard.
- **Exercise 3:** The three email workers are competing consumers, where each task needs only one worker. Analytics, audit, and notification are broadcast subscribers, each needing the same event. One shared queue splits events across six consumers instead of delivering copies to each system.
- **Exercise 4:** One sequential publish pass takes at least `2+100+3=105 ms` if callbacks run synchronously excluding overhead. Separate queues/executors per subscriber let the publisher enqueue quickly, though B still needs its own overflow policy.
- **Exercise 5:** Under lockstep, minimum demand is 0, so the publisher cannot emit any items if all three subscribers are mandatory. A and B cannot advance despite having demand; C must request more or be detached per policy.
- **Exercise 6:** Drop-newest keeps `[E1,E2,E3]` and drops `E4`; drop-oldest yields `[E2,E3,E4]`; keep-latest retains only `E4`. For audit needing every event, none of these three policies fits without a durable fallback.

## 15. Summary

When a stream fans out to multiple recipients, a slow branch can cause head-of-line blocking, constrain shared demand, or fill its dedicated queue up to capacity. **Lockstep backpressure** preserves synchronized progress at the cost of capping throughput at the slowest subscriber; **independent buffers** isolate speeds but require per-branch overflow policies, memory bounds, and lag monitoring.

In **DATAFLOW_PROGRAMMING**, distinguish broadcast from competing consumers, define per-subscriber delivery contracts, and choose among block, reject, drop, coalesce, disconnect, or durable replay according to data criticality. Isolation via separate queues/executors must pair with global quotas and observability. No strategy can simultaneously preserve all events, bound memory, never throttle the source, and accept arbitrarily stalled subscribers; designs must make those trade-offs explicit.
