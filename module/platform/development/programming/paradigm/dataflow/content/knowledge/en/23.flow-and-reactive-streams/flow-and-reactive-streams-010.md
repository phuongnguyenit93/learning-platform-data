# Handling Multiple Receivers and Branch Independence Levels

A dataflow often needs to send the same event to multiple places: an audit branch, a metrics branch, a notification branch, and a read-model update branch. These branches receive the same input data yet have different purposes, processing speeds, and reliability requirements. If fan-out is poorly designed, one slow consumer can stall the whole pipeline; one failing branch can drag other branches down; or a record can be processed twice unexpectedly.

In Java's Flow API, each receiver registers a `Subscriber` and receives a dedicated `Subscription`. The Subscription lets the receiver request how many items to receive and cancel receipt. Still, actual independence depends on how the `Publisher` distributes data, buffers, executors, and policies when a subscriber is slow.

This lesson belongs to the **Flow and Reactive Streams** chapter of the `DATAFLOW_PROGRAMMING` module. We will distinguish broadcast from competing consumers, examine per-subscriber demand, how to isolate queues and failures, slow-consumer policies, and using `SubmissionPublisher` to implement fan-out in Java.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish fan-out/broadcast from competing consumers/work sharing.
2. Explain how a Publisher can serve multiple Subscribers and why Flow does not mandate that every Publisher broadcasts.
3. Describe independent demand and cancellation per Subscription.
4. Evaluate independence across delivery, backpressure, execution, failure, ordering, and lifecycle.
5. Choose appropriate policies when one subscriber is slow or out of capacity.
6. Use `SubmissionPublisher` to emit the same event to multiple subscribers.
7. Understand trade-offs among `submit`, `offer`, bounded buffers, drops, and durable queues.
8. Design immutable payloads, test slow subscribers, and observe individual branches in production.

## 1. Why Does a Dataflow Need Multiple Receivers?

An `OrderPaid` event may need to be handled by multiple consumers:

```mermaid
flowchart LR
    S["OrderPaid source"] --> F["Fan-out publisher"]
    F --> A["Audit subscriber"]
    F --> M["Metrics subscriber"]
    F --> N["Notification subscriber"]
    F --> R["Read-model subscriber"]
```

Each branch has a different contract:

| Branch | Goal | Typical Characteristics |
| --- | --- | --- |
| Audit | Record business trail | Must retain events, may require durable delivery. |
| Metrics | Update statistics | Can accept sampling/coalescing depending on metric type. |
| Notification | Send email/push | May be slow due to external services; often needs separate retries. |
| Read model | Update query-facing data | Needs per-key ordering and replay capability. |

If all branches share a synchronous execution path, the slowest branch's processing time can dictate source throughput. If all branches share one queue, fast and slow consumers also contend for the same resources. Fan-out must clarify how data is replicated and how independently each branch can progress.

### Fan-Out Is Not Load Balancing

Two models are easily confused:

- **Fan-out/broadcast:** one input is sent to all participating subscribers. Each branch receives a logical copy of the same event to perform different work.
- **Competing consumers/work sharing:** each input is delivered to only one consumer in a group to share load. Consumers perform the same type of work.

```mermaid
flowchart TB
    subgraph B["Broadcast / fan-out"]
      S1["Event"] --> P1["Publisher"]
      P1 --> A1["Audit"]
      P1 --> M1["Metrics"]
      P1 --> N1["Notify"]
    end
    subgraph W["Competing consumers / work sharing"]
      S2["Task"] --> Q["Work queue"]
      Q --> C1["Worker A"]
      Q --> C2["Worker B"]
      Q --> C3["Worker C"]
    end
```

With broadcast, one event can produce multiple distinct side effects. With competing consumers, the system distributes multiple tasks across a worker group and each task is normally processed successfully by only one worker. If both are needed, fan out to multiple groups; within each group, use competing consumers to scale.

## 2. The Flow API and Multiple Subscribers

`Flow.Publisher<T>` defines `subscribe(Subscriber<? super T>)`. Each registered subscriber receives a `Subscription` via `onSubscribe`. Subscribers use `request(n)` to declare demand and `cancel()` to stop receiving data.

```java
public interface Flow.Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}
```

The Flow API provides the protocol between publisher and subscriber; the interface itself does not force every publisher to broadcast. Some publishers allow only one subscriber, some create a separate stream per subscriber, and others multicast by custom policy. Read the contract of the implementation in use.

The JDK's `SubmissionPublisher<T>` is an implementation supporting publishing items to registered subscribers. Each subscriber has its own buffer and receives callbacks asynchronously via an executor.

### Each Subscriber Has Its Own Subscription

When two subscribers register, the publisher calls `onSubscribe` for each subscriber with its respective subscription. Subscriber A's demand does not automatically become subscriber B's demand:

```text
Subscriber A: request(10)  -> demand A increases by 10
Subscriber B: request(2)   -> demand B increases by 2

Publisher may only emit to A within demand A,
and emit to B within demand B.
```

If A consumes quickly and B consumes slowly, the publisher can continue delivering items to A while B's buffer grows. When B's buffer fills, subsequent behavior depends on the publisher and its overflow/backpressure policy.

### Basic Protocol

For each subscription, the lifecycle order is:

1. Publisher calls `subscriber.onSubscribe(subscription)` exactly once.
2. Subscriber calls `subscription.request(n)` with `n > 0` to request data, or `cancel()` to cancel.
3. Publisher emits `onNext(item)` without exceeding granted demand for that subscription.
4. On completion, publisher calls `onComplete()`; on terminal error, calls `onError(Throwable)`.
5. After a terminal signal, no further `onNext` is emitted for that subscription.

Subscribers should handle `onNext`, `onError`, and `onComplete` quickly and safely with respect to concurrency, without assuming other subscribers' callbacks run on the same thread or at the same time.

## 3. Evaluating Branch Independence Levels

There are multiple dimensions of independence. A branch having its own subscription does not mean it is completely isolated from other branches.

| Independence Dimension | Question to Answer | Sign of Good Independence |
| --- | --- | --- |
| **Delivery** | Does each branch receive all of its items? | Each subscriber has its own cursor/queue or delivery state. |
| **Demand/backpressure** | Does a slow consumer stop other consumers from receiving? | Demand and buffers are managed per subscriber. |
| **Execution** | Does the branch have its own workers/executor? | One blocking branch does not exhaust workers of other branches. |
| **Failure** | Does one failing branch make other branches fail? | Errors are scoped per branch; terminal signals apply only to the right scope. |
| **Cancellation** | Does one subscriber cancelling stop the publisher for everyone? | Cancelling one subscription does not automatically cancel others. |
| **Ordering** | Does each branch have its own ordering requirements? | Ordering is preserved within the required key/partition scope. |
| **Resource** | Can one branch exhaust memory/connections? | Separate quotas, bounded buffers, and concurrency limits exist. |
| **Lifecycle** | Does one branch completing early affect other branches? | Completion/close policies are explicitly defined. |

### Independence Is a Spectrum

Three design levels can be pictured:

1. **Coupled fan-out:** all branches are invoked synchronously or blocked together by a single queue. Simple, yet a slow branch directly affects the source and other branches.
2. **Buffered fan-out:** each subscriber has its own buffer/demand. Fast branches can keep progressing while a slow branch accumulates a backlog; when buffers fill, a policy is still required to protect the source.
3. **Isolated/durable fan-out:** each branch has its own queue/broker, offset, retry, and resource budget. Branches can progress or recover independently, at the cost of managing persistence, duplication, and consistency.

No single level is always best. Choose the level that satisfies data-loss, latency, reliability, and operational cost requirements.

### Shared Objects or Copied Data?

In an in-process publisher, the same object reference can be passed to multiple subscribers. If the object is mutable, one subscriber modifying the payload can cause another subscriber to see altered data. Therefore:

- Prefer immutable events (records/final fields, immutable collections).
- Never let subscribers mutate shared payloads.
- If a branch needs its own transformation, create a new object inside that branch.
- Deep copy only when truly necessary; copying costs CPU/memory and needs rules for nested objects.

Immutable payloads make it safer for multiple branches to read the same event, though they do not automatically guarantee ordering, delivery, or transactions.

## 4. Backpressure When There Are Multiple Receivers

Fan-out introduces multiple consumption rates. Suppose a source emits 1,000 events/second, the audit subscriber processes 1,000 events/second, while notification processes only 100 events/second. Notification's backlog grows by about 900 events/second without bounds or a drop policy.

With a finite buffer of capacity `C`, if arrival rate `λ` exceeds processing rate `μ`, the time to fill is approximately:

\[
t_{full} \approx \frac{C - q_0}{\lambda - \mu}
\]

Where `q₀` is initial backlog. This formula is an estimate for relatively steady rates; bursts, batching, and scheduling can change actual timing.

### Policies When One Branch Is Slow

| Policy | How It Works | Suitable When | Trade-off |
| --- | --- | --- | --- |
| **Upstream backpressure** | Reduce demand or block submit when buffer is full | No event loss allowed; source can throttle | One slow branch can slow the source or fan-out. |
| **Bounded queue + reject** | Reject new items when capacity runs out | Callers can retry or handle overload | Requires clear responses and idempotency. |
| **Drop newest** | Discard new items when buffer is full | Best-effort data, newer events matter less | Loses latest updates. |
| **Drop oldest** | Discard old items to keep new data | Snapshots/gauges, newer state supersedes older | Unsuitable for event ledgers. |
| **Coalesce/sample** | Merge multiple updates or sample | Metrics, telemetry, UI refresh | Does not retain individual events. |
| **Spill/durable queue** | Store backlog on disk/broker | Must retain events and branch can lag long | Increases I/O, storage, and operations. |
| **Disconnect/quarantine branch** | Pause failing/slow subscriber | One branch must not harm the core system | Needs replay/recovery for missed data. |

Policies must be chosen according to data semantics. Never drop payment/audit events if the contract requires full retention; conversely, keeping every metric sample in an unbounded queue can exhaust memory.

## 5. SubmissionPublisher: Broadcast with Per-Subscriber Buffers
`SubmissionPublisher<T>` is built into the JDK since Java 9. Calling `subscribe` multiple times registers multiple subscribers. Each subscriber has its own buffer, and the publisher delivers each item to current subscribers in submission order.

Only subscribers registered at the time of publishing receive that item. Later subscribers do not automatically receive older items; replay requires a history-retaining source or a broker/persistent log.

Key characteristics to remember:

- Buffers have bounded capacity per subscriber; the constructor takes `maxBufferCapacity` as the desired maximum capacity per buffer.
- Subscriber callbacks execute asynchronously via the publisher's `Executor`.
- Each subscriber has independent demand; one branch's buffer is not a shared queue from which branches compete for items.
- A slow subscriber can fill its own buffer and affect publish operations depending on the API used.
- This is an in-memory publisher; it provides no durable log, persistent offsets, or replay after process crashes.
- `submit(item)` sends an item to current subscribers. If any subscriber's buffer has no space left, the call may block until capacity opens. Thus, one slow branch can apply backpressure back onto the thread calling `submit`, even while other branches are keeping up.

This point is critical: separate buffers decouple demand and backlogs temporarily, yet do not create infinite isolation. When a buffer fills, the publisher needs an explicit decision.

### offer: Setting a Wait Limit and Handling Drops

`offer(item, timeout, unit, onDrop)` allows waiting for capacity for a period of time. If delivery still cannot proceed due to a full buffer, the `onDrop` callback is invoked for the affected subscriber. Returning `false` accepts dropping that delivery; returning `true` requests retrying delivery. Record metrics/logs for drops and use this only when the contract permits losing items.

```java
publisher.offer(event, 100, TimeUnit.MILLISECONDS, (subscriber, dropped) -> {
    metrics.recordDroppedEvent(subscriber, dropped);
    return false; // do not retry this delivery for the full subscriber buffer
});
```

`offer` does not turn the publisher into a durable queue. If audit/read models must receive every event, use a durable queue/broker or a replay-capable branch; dropping suits only best-effort data semantics.

## 6. Java 17 Example: Two Subscribers Processing Independently

The following example emits the same `OrderPaid` event to audit and metrics branches. Each subscriber requests one item at a time and requests the next only after finishing processing. If one branch's handler fails, that subscriber cancels its own subscription and reports the error; the other branch continues.

```java
import java.time.Instant;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

public class FanOutDemo {
    record OrderPaid(String orderId, long amount, Instant paidAt) {}

    static final class RequestOneSubscriber<T> implements Flow.Subscriber<T> {
        private final String branch;
        private final Consumer<? super T> handler;
        private final BiConsumer<String, Throwable> errorHandler;
        private Flow.Subscription subscription;

        RequestOneSubscriber(String branch, Consumer<? super T> handler,
                             BiConsumer<String, Throwable> errorHandler) {
            this.branch = branch;
            this.handler = handler;
            this.errorHandler = errorHandler;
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
        public void onNext(T item) {
            try {
                handler.accept(item);
                subscription.request(1);
            } catch (RuntimeException error) {
                subscription.cancel();
                errorHandler.accept(branch, error);
            }
        }

        @Override
        public void onError(Throwable error) {
            errorHandler.accept(branch, error);
        }

        @Override
        public void onComplete() {
            System.out.println(branch + " completed");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        SubmissionPublisher<OrderPaid> publisher =
                new SubmissionPublisher<>(executor, 32);

        try {
            publisher.subscribe(new RequestOneSubscriber<>(
                    "audit",
                    event -> System.out.println("AUDIT " + event),
                    (branch, error) -> System.err.println(branch + " failed: " + error)));

            publisher.subscribe(new RequestOneSubscriber<>(
                    "metrics",
                    event -> System.out.println("METRIC order_paid amount=" + event.amount()),
                    (branch, error) -> System.err.println(branch + " failed: " + error)));

            publisher.submit(new OrderPaid("O-100", 250_000, Instant.now()));
            publisher.submit(new OrderPaid("O-101", 175_000, Instant.now()));
        } finally {
            publisher.close();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Each subscriber receives both events. `request(1)` creates per-item demand; new demand is granted only after the handler finishes. This illustrates basic flow control rather than execution time limits: if a handler blocks indefinitely, that subscriber stops requesting and its dedicated buffer gradually fills.

### Lifecycle and Limitations of the Example

- `System.out` only illustrates a sink; production should use bounded asynchronous sinks with dedicated error handling.
- `publisher.submit` can block if one subscriber stops consuming and its buffer fills.
- `publisher.close()` sends completion to subscribers; keep the executor alive long enough to drain queued callbacks.
- If replay after crashes is needed, `SubmissionPublisher` cannot replace a broker or persistent log.

## 7. Isolating Errors and Cancellation per Branch

Distinguish two error scopes:

- **Local subscriber failure:** e.g., the audit store fails to write or the metrics handler throws an exception. If policy allows, that subscriber can retry/quarantine/cancel its own subscription; other branches continue.
- **Publisher terminal failure:** e.g., the source cannot continue emitting events due to a global failure. The publisher can terminate exceptionally; registered subscribers receive `onError`.

Do not call `publisher.closeExceptionally(error)` just because one downstream branch failed. That is a publisher-scoped failure and sends terminal errors to all subscribers, impacting the entire fan-out.

### Keeping Errors Contained Within One Branch

In the previous example, `onNext` catches `RuntimeException`, cancels the current subscription, and passes the error to `errorHandler`. This prevents handler exceptions from escaping callbacks and makes clear that the branch has stopped receiving data. In production, the error handler itself must be safe; if the error handler throws, a final fallback reporting path independent of the failing branch is needed.

A branch can use its own policy:

| Branch Failure | Possible Policy |
| --- | --- |
| Transient, retryable error | Bounded retries with backoff inside the branch; do not request new items until finished if ordering is required. |
| Poison/invalid record | Write to quarantine/DLQ for the record, then continue if contract allows. |
| Prolonged dependency outage | Pause demand, open a circuit breaker, or disconnect the branch and replay later. |
| Unrecoverable failure | Cancel the branch and alert; other branches keep running if independent. |

### Cancellation of a Single Subscriber

`subscription.cancel()` cancels data receipt for that subscription. In multicast publishers like `SubmissionPublisher`, cancelling one subscriber does not automatically cancel other subscribers. However, the publisher may still be affected by source lifecycle, executor shutdown, or shared resources.

Do not treat cancel as an acknowledgment that all in-flight side effects have rolled back. If a subscriber is processing an item, specify whether that item finishes, rolls back, or enters retry/replay.

## 8. Ordering and Consistency Across Branches

In fan-out, callback timing across branches is typically asynchronous. For one event, audit may finish before notification; on the next event, the order may flip due to differing latencies.

Distinguish:

- **Per-subscriber ordering:** the order of items received by a single subscriber.
- **Cross-subscriber timing:** when different subscribers process the same item; never assume branch A finishes before branch B.
- **Business consistency:** the condition for considering a business operation complete when multiple branches produce side effects.

`SubmissionPublisher` delivers items in submission order to each subscriber, yet does not guarantee callbacks of different subscribers finish in the same order or at the same time. If a branch needs per-key ordering, partition/serialize by key inside that branch.

### Do Not Infer Global Transactions from Callback Completion

Suppose an `OrderPaid` event must write audit and update a read model. Audit completing does not prove the read model has committed. If business logic requires knowing both branches finished, use correlation/event IDs and a separate acknowledgment aggregator. If atomicity across multiple sinks is required, use transactions/outbox/sagas or an appropriate protocol; Flow broadcast does not provide distributed transactions.

## 9. Executor and Resource Isolation

Even when each subscriber has its own buffer, they may still share an executor, CPU, heap, network, and connection pools. If one branch runs blocking handlers on a shared executor, it can occupy workers and delay other branches.

### Shared or Separate Executors?

| Design | Advantage | Risk |
| --- | --- | --- |
| Single shared executor | Fewer threads, simple configuration, efficient resource sharing | Blocking/CPU-heavy branch can starve workers of other branches. |
| Dedicated executor per branch | Isolates scheduling and thread limits per branch | More threads, higher total resources, lifecycle management needed. |
| Executors by workload group | Balances isolation and cost | Must classify workloads accurately and monitor saturation. |

You do not strictly need an executor per subscriber. Group by work type: blocking I/O, CPU-bound, audit persistence, and best-effort metrics. Use bounded thread pools/queues and explicit rejection policies; unbounded cached thread pools can turn overload into thread explosion.

### System-Wide Buffer Budget

With `N` subscribers each having buffer capacity `C`, theoretical maximum buffer slots are approximately `N × C`. With average payload size `S` bytes, payload memory can reach around `N × C × S`, excluding object overhead, queue nodes, metadata, and in-flight data. Adding subscribers or raising buffer capacity scales the footprint proportionally.

Therefore, compute resource budgets at both publisher/branch and process levels. Large buffers only postpone overload; they do not make slow consumers process faster.

### Separating Branches When Strong Isolation Is Required

If the audit branch must retain every event while metrics may drop, a single in-memory `SubmissionPublisher` may fall short. The architecture can shift to:

```mermaid
flowchart LR
    S["Domain event"] --> O["Outbox / durable log"]
    O --> A["Audit queue + offset"]
    O --> M["Metrics queue / sampler"]
    O --> N["Notification queue + retry"]
    A --> AC["Audit consumer group"]
    M --> MC["Metrics consumer"]
    N --> NC["Notification workers"]
```

Each branch has its own cursor/offset, retries, and retention. A slow consumer only grows that branch's backlog up to storage bounds; other branches continue. In exchange, events may be redelivered after crashes so consumers need idempotency; data across read models can be temporarily inconsistent.

### Durable Fan-Out and Event Identity

During replay, the same event can appear again. Payloads should carry `eventId`, `aggregateId`/key, sequence/version, and needed timestamps. Consumers use idempotency keys or upserts so duplicates create no duplicate side effects. If per-aggregate ordering is needed, partition keys should be stable and consumers should check sequences/gaps.

## 10. Choosing a Fan-Out Model by Requirement

| Requirement | Suitable Model | What to Clarify |
| --- | --- | --- |
| Every branch must see every event in-process | Multicast publisher like `SubmissionPublisher` | Buffers, slow-subscriber policies, and process crashes. |
| Each task needs only one worker | Competing consumers/work queue | Acknowledgments, retries, and fairness. |
| Branches have differing SLAs/retention | Separate durable topics/queues or consumer groups | Offsets, replay, idempotency, and storage budgets. |
| Metrics can drop samples | Bounded buffer + sampling/drop/coalesce | Drop metrics and sampling ratios. |
| Audit must never lose events | Durable log/outbox with replay | Commit source event and outbox atomically. |
| One branch may fail independently | Separate error boundaries, retries/DLQs | When to disconnect and how to catch up. |

## 11. Testing Fan-Out and Independence Levels

Fan-out tests must verify each subscription individually, not merely total published event counts.

### Required Scenarios

| Scenario | What to Verify |
| --- | --- |
| Two subscribers register together | Both receive the same event set per broadcast contract. |
| Subscriber A requests slower than B | A's demand/backlog does not reorder or lose B's items while buffers have capacity. |
| One subscriber cancels | That subscriber stops receiving; remaining subscribers continue. |
| A's handler throws RuntimeException | A's policy triggers; B is not unintentionally cancelled. |
| Publisher closes normally | Active subscribers receive `onComplete`. |
| Publisher closes exceptionally | Active subscribers receive terminal `onError`. |
| A's buffer fills up | `submit`/`offer` reacts per policy; no unbounded queue growth. |
| Process restart with durable branch | Consumer replays from offset and duplicates cause no duplicate effects. |

### Controlling Demand in Tests

Write a test subscriber that retains its `Subscription` and calls `request(n)` only when the test instructs it to. This creates deliberate slow-subscriber scenarios without using `Thread.sleep` for synchronization.

Tests should use latches/barriers or futures to await specific conditions, with generous max timeouts for the test harness. Avoid asserting callbacks run within exact milliseconds or relying on execution ordering between two different subscribers.

### Testing Branch Isolation

An important test:

1. Subscribe branch A and branch B.
2. A receives the first event and then cancels or raises a local error.
3. Publish subsequent events.
4. Verify B keeps receiving subsequent events; A receives no more.
5. Verify A's error is recorded on the right branch and `closeExceptionally` is not called on the publisher.

For durable fan-out, add crash/restart tests after one branch commits before another branch commits; verify each branch replays independently with idempotent sinks.

## 12. Observability per Branch

Measuring only total publisher throughput makes it hard to spot a single subscriber accumulating backlog. Attach metrics by finite-cardinality branch names:

| Metric | Meaning |
| --- | --- |
| `fanout_published_total{publisher}` | Events emitted into fan-out. |
| `subscriber_received_total{branch}` | Events received by each branch. |
| `subscriber_processed_total{branch}` | Events successfully processed by each branch. |
| `subscriber_failed_total{branch,error_type}` | Processing errors by branch/error type. |
| `subscriber_cancelled_total{branch}` | Cancelled subscriptions. |
| `subscriber_lag{branch}` | Estimated backlog/lag of the branch. |
| `subscriber_processing_seconds{branch}` | Event processing duration by branch. |
| `subscriber_dropped_total{branch,reason}` | Dropped events by policy. |
| `fanout_submit_block_seconds{publisher}` | Duration publisher was blocked while publishing. |
| `branch_replay_total{branch}` | Events replayed after recovery. |

`SubmissionPublisher` has estimation methods like `estimateMaximumLag()` and `estimateMinimumDemand()` for observing aggregate lag/demand across current subscribers. These are monitoring approximations, not exact metrics for driving business logic. If per-branch figures are needed, instrument each branch's subscriber/queue.

Do not use event IDs, order IDs, customer IDs, or subscriber instance IDs as metric labels because cardinality can grow unboundedly. Put correlation IDs into logs/traces; metric labels should be finite branch names, publishers, error classes, or outcomes.

### Suggested Alerts

- Subscriber lag rising continuously across multiple measurement windows.
- `submit` block time exceeding budget.
- Drop rate on a best-effort branch exceeding threshold.
- Audit/read-model branch making no progress or offset age climbing.
- A branch cancelling/failing repeatedly after deployment.

## 13. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Confusing broadcast with competing consumers | Some branches miss events or events are processed twice unexpectedly | Explicitly choose multicast vs. work sharing; verify Publisher/broker semantics. |
| Thinking every Flow Publisher multicasts | Second consumer may be rejected or get a separate stream | Read implementation contracts; use a fan-out-capable publisher when needed. |
| Assuming separate subscriptions mean full isolation | A slow branch can still block `submit` or starve a shared executor | Bounded buffers, overflow policies, and resource isolation. |
| Using unbounded queues | Backlogs grow heap to OOM | Bounded queues, backpressure, drop/coalesce, or durable spill. |
| Dropping critical events | Audit/ledger/read models lose irrecoverable data | Durable logs/outboxes and replay; drop only best-effort data. |
| Calling `closeExceptionally` on a local subscriber failure | Every subscriber gets a terminal error | Keep errors inside the branch; fail the publisher only on true source/global failures. |
| One subscriber mutating a shared mutable object | Other branches read altered payloads | Immutable events or intentional copies. |
| Sharing an executor with blocking handlers | Fast branches starve due to slow branches | Separate executors by workload and set bounds. |
| Thinking cancel rolled back side effects | In-flight items may already be committed | Use transactions/idempotency and define in-flight handling. |
| Assuming cross-branch callbacks are ordered | Races in aggregates or business state | Correlation IDs, acknowledgment coordinators, or transaction protocols. |

## 14. Multi-Branch Design Checklist

Before implementing fan-out, answer:

1. **Delivery model:** must each event reach all branches or just one worker in a group?
2. **Subscriber contract:** does the publisher implementation support multiple subscribers and broadcast?
3. **Demand:** does each subscriber request in batches, item by item, or dynamically?
4. **Buffers:** what capacity does each branch have; what is the total memory budget?
5. **Slow consumers:** block upstream, reject, drop, coalesce, spill, or disconnect?
6. **Failure:** do branch errors have their own retries/DLQs; when does the entire publisher fail?
7. **Cancellation:** does cancelling one subscriber affect others; how are in-flight items handled?
8. **Ordering:** is global, per-key, per-partition, or unordered required?
9. **Execution:** do executors and connection pools have adequate isolation?
10. **Durability:** if the process crashes, do individual branches need event replay?
11. **Idempotency:** can duplicates/replays cause duplicate side effects?
12. **Observability:** are lag, processing rate, drops, failures, and submit-block metrics tracked per branch?

## 15. Self-Check Exercises

**Question 1.** An `OrderPaid` event must be sent to audit, metrics, and notification. Is this broadcast or competing consumers?

**Answer:** Broadcast/fan-out because all three branches need to receive the same event for their own purposes.

**Question 2.** A pool of 10 workers processes independent thumbnails; each task needs only one worker. Which model fits?

**Answer:** Competing consumers/work sharing via a queue or consumer group; there is no need to broadcast each task to all 10 workers.

**Question 3.** In Flow, subscriber A requests 10 items while B requests 2 items. Is their demand shared?

**Answer:** No. Each subscriber has its own Subscription and demand; the publisher must honor each subscription's demand.

**Question 4.** Why can `SubmissionPublisher` still block `submit` despite having per-subscriber buffers?

**Answer:** If any subscriber's buffer fills up, `submit` can wait for capacity. Dedicated buffers decouple backlogs within limits, not coupling when full.

**Question 5.** A metrics subscriber may drop events, while audit must never lose events. Should both use the same drop policy?

**Answer:** No. Policy depends on branch semantics. Metrics can sample/drop if acceptable; audit requires durable delivery/replay.

**Question 6.** If the notification subscriber throws an exception, should `publisher.closeExceptionally(error)` be called?

**Answer:** No, if this is only a local error in the notification branch. Keep the error inside the branch via retry/cancel/DLQ per policy; fail the publisher only when the source or global graph cannot continue.

**Question 7.** Why are immutable events helpful when broadcasting the same object to multiple subscribers?

**Answer:** They prevent one subscriber from mutating the payload and altering data other branches read; this reduces races and simplifies replay/testing.

**Question 8.** Does `SubmissionPublisher` guarantee events are durably stored across process crashes?

**Answer:** No. It is an in-memory publisher; a broker/persistent log/outbox is needed if durability and replay are required.

**Question 9.** When two subscribers receive the same event, is there any guarantee which callback finishes first?

**Answer:** No. Cross-branch order depends on scheduling and processing speed. If confirming both side effects is required, use correlation IDs and an acknowledgment coordinator or an appropriate transaction protocol.

**Question 10.** Why is a total resource budget still required even when each subscriber has its own executor?

**Answer:** Executors still share heap, CPU, network, and downstream capacity. Separating executors does not make system resources infinite.

## Key Takeaways

- **Fan-out/broadcast** sends one event to every subscriber; **competing consumers** distribute each task to one worker in a group.
- The Flow API provides `Publisher`, `Subscriber`, `Subscription`, and demand; not every Publisher implementation multicasts.
- Each subscriber has its own subscription/demand; `SubmissionPublisher` provides dedicated buffers per subscriber.
- Separate buffers provide bounded independence; full buffers can still backpressure `submit`.
- `submit` prioritizes keeping items and can block; `offer` enables timeouts and per-subscriber drop policies.
- One branch failing/cancelling should not automatically terminate other branches; distinguish local errors from publisher-wide failures.
- Subscribers sharing payloads should prefer immutable events; execution, executors, heap, and connection pools can still be shared resources.
- When durability, replay, and strong isolation are needed, use an outbox/log/broker with per-branch offsets, retries, and idempotency.
- Measure lag, processing rate, failures, drops, cancellations, and submit-block time per branch.

Good multi-receiver design starts by determining **who needs to receive each event, which branches may lag or lose data, and whose failure can affect whom**. Only then should you choose a multicast publisher, buffers, executors, or durable brokers to achieve the exact degree of independence the system requires.
