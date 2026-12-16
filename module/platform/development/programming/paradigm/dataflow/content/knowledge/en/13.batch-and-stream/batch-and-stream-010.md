# Global Operation Limits on Unending Inputs

In **dataflow programming**, a streaming pipeline can receive data continuously with no natural termination signal. Event sources, telemetry, logs, or state changes may run for days or longer. In some cases, you only want to process **the first N items**, execute at most **N operations**, or stop a branch once enough results have been collected.

This is the problem of **global limits** on an unending stream. The counter must span the entire subscription or workflow; it must not reset after each batch, partition, or time window unless business rules specifically call for that. Once the limit is reached, the pipeline must stop accepting or emitting more data per contract while handling in-flight tasks and cancellation signals.

This lesson distinguishes global limits from per-batch/per-window limits, clarifies whether a limit counts inputs, admitted operations, or successful results, and examines ordering, concurrency, cancellation, and distributed execution. Java examples use `Flow` to demonstrate taking an exact finite prefix from an unending source.

## 1. The Problem: Unending Sources with Bounded Work

Suppose a system receives continuous sensor events. A diagnostic task needs to process only the first 100 events after activation and then finish. The source stays active and may continue emitting millions of events.

```mermaid
flowchart LR
    S["Infinite source"] --> L["Global take(100)"]
    L --> P["Process first 100"]
    P --> R["Result / complete"]
    L -. "cancel upstream" .-> S
```

The limiting operator must do three things:

1. Track the count of items or operations charged against the limit.
2. Prevent items beyond the limit from entering the bounded work scope.
3. Upon reaching N, stop upstream if possible and terminate the downstream branch per chosen semantics.

With `take(N)`, the result is a prefix of at most N elements from the stream in observed order. If the source contains fewer than N elements and ends, the result contains all of them. If the source never ends and produces at least N elements, the `take` branch can complete right after receiving the N-th item.

**An unending source does not mean every branch in the pipeline must run forever.** A limit operator can carve a bounded branch out of a long-lived source.

## 2. What Does "Global" Mean?

A global limit shares a single counting budget across the entire designated scope. For example, if the limit is 100, total elements admitted to the operation cannot exceed 100, regardless of which batch or partition they come from.

| Limit Type | Counting Scope | Example |
| --- | --- | --- |
| Global limit | Entire subscription/job/scope | Process only the first 100 events of a run |
| Per-batch limit | Resets on every batch | At most 100 records per batch |
| Per-window limit | Resets on every window | At most 100 events per minute |
| Per-key limit | Separate counter per key | At most 10 operations per customer |
| Per-partition limit | Separate counter per partition | Process at most 100 items per partition |
| Rate limit | Bounded over time | At most 100 requests/second |

These concepts are not interchangeable. A global limit of 100 for the whole job differs from 100 items per minute; a per-partition limit of 100 across 8 partitions can allow 800 items total.

### Example: Global vs. Per-Batch

Suppose an unbounded source is divided into 50-item batches:

```text
Batch 1: 50 items
Batch 2: 50 items
Batch 3: 50 items
...
```

- Global limit 100: takes all 50 items from batch 1 and the 50 items from batch 2; stops after 100 total.
- Per-batch limit 100: every 50-item batch runs in full; the total has no finite bound.
- Per-window limit 100/minute: up to 100 items per minute; over an hour, total can reach 6,000.

If the counter is re-created inside each batch's processing callback, it is no longer a global limit.

## 3. Specify Exactly What Is Being Limited

"At most N" can carry several distinct meanings. Before implementing, choose one clear quantity:

| Limit Kind | When Counted? | Meaning |
| --- | --- | --- |
| Input limit | When item is pulled from source | At most N inputs consumed |
| Admission limit | When item is admitted to processing scope | At most N items accepted |
| Operation-attempt limit | Immediately before each operation call | At most N execution attempts |
| Success limit | When operation succeeds | Collect at most N successful results |
| Output limit | When item is emitted downstream | Emit at most N results |
| Unique-item limit | When a new business ID is recorded | At most N distinct entities |

For example, a pipeline with a filter:

```mermaid
flowchart LR
    S["Source"] --> F["filter(valid)"]
    F --> L["take(100)"]
    L --> P["Expensive operation"]
    P --> O["Output"]
```

In this diagram, the limit counts 100 **valid items after filtering**. The source may have to emit more than 100 items to find 100 valid ones.

Placing the limit before the filter:

```text
Source -> take(100) -> filter(valid)
```

inspects only the first 100 raw inputs; fewer than 100 valid items may emerge.

Operator placement in the graph alters semantics and cost. Placing a limit before an expensive step avoids wasted work, provided business rules match.

### Do Retries Count Against the Limit?

If an item is attempted three times, there are at least two ways to count:

- **Attempt limit:** All three calls consume budget.
- **Business-item limit:** All three retries belong to one item; only distinct items consume a slot.

Likewise, limiting to N API calls differs from limiting to N successful orders. Specify whether retries consume budget and attach idempotency keys when operations have side effects.

## 4. Semantics of `take`/`limit` on Unbounded Streams

For an ordered stream:

```text
Input:  1, 2, 3, 4, 5, 6, 7, 8, ...
take(5)
Output: 1, 2, 3, 4, 5
```

After emitting the 5th element, `take(5)` does not wait for the source to finish. It can:

1. Mark the limit as reached.
2. Forward no further elements downstream.
3. Send a cancel signal to the upstream subscription.
4. Emit completion downstream if it acts as an intermediate operator closing that branch.

A terminal subscriber at the end of a pipeline that cancels its own subscription will not necessarily receive `onComplete` from upstream. **Cancel is a request to stop receiving data, not a normal completion signal.** A `take` operator can proactively complete downstream once N elements are emitted, while handling both sides of its subscriptions independently.

### When N Equals 0

`take(0)` emits zero items. A proper implementation completes the branch immediately and cancels upstream if no downstream demand remains. Do not request one item first only to discover the limit is 0.

### When N Exceeds Available Items

If a bounded source holds 20 items and the limit is 100, the operator emits all 20 items and receives natural completion from the source. It does not wait for 100.

If an unending source produces only 50 items matching a filter and the limit wants 100 matching items, the branch keeps waiting; it cannot self-complete merely because arrival rates are low.

## 5. Global Limit Differs from Window Limit and Batch Limit

### Global Limit

The counter spans an entire subscription or scope:

```text
processedTotal = 0
for each incoming item:
    if processedTotal == N:
        stop
    process(item)
    processedTotal += 1
```

### Per-Window Limit

The counter resets on each window:

```text
on window start:
    windowCount = 0

for each item in current window:
    if windowCount < N:
        process(item)
        windowCount += 1
```

### Per-Batch Limit

The counter resets when a new batch starts. This suits independent batch units, though it cannot cap total operations across an entire job.

| Requirement | Suitable Mechanism |
| --- | --- |
| Take only the first 1,000 events since job start | Global `take(1,000)` |
| Take at most 1,000 events per minute | Per-window limit |
| Process at most 100 rows per page | Per-page/per-batch limit |
| At most 5 operations per customer | Per-key budget |
| At most 500 requests in any 1-second interval | Windowed/token-bucket rate limiter |

## 6. Ordering and Concurrency: Which Items Count First?

On a sequential subscription with deterministic order, a global limit of N normally means the first N elements in source order.

With concurrent processing, multiple items arrive or are checked simultaneously. Using a plain counter:

```java
if (count < limit) {
    count++;
    process(item);
}
```

allows multiple workers to read the same `count` before incrementing, exceeding the limit or causing race conditions.

### Atomic Counters Must Also Be Used Properly

Using `getAndIncrement()` and checking afterward assigns slots:

```java
long slot = counter.getAndIncrement();
if (slot < limit) {
    process(item);
}
```

However, the counter keeps incrementing for rejected items, risking overflow on very long unbounded streams and failing to return slots if items are never accepted. When reserving at most N slots, a compare-and-set (CAS) loop enforces a clean bound:

```java
boolean tryReserve(AtomicLong admitted, long limit) {
    while (true) {
        long current = admitted.get();
        if (current >= limit) {
            return false;
        }
        if (admitted.compareAndSet(current, current + 1)) {
            return true;
        }
    }
}
```

CAS guarantees at most N successful reservations within a single JVM, provided the counter is mutated strictly through this protocol. Decide how long slots are held and whether cancelled pre-execution tasks refund their slots.

### Reserve Upfront or Count Afterward?

- **Reserve before invoking operation:** Guarantees no more than N operations launch; slots are granted atomically prior to side effects.
- **Count after success:** Guarantees at most N successful results are recorded, though more than N operations may have executed concurrently.
- **Count on output emission:** Guarantees downstream receives at most N outputs, though upstream work may already have consumed resources or performed side effects.

If the requirement is "call the API at most 100 times," reserve before each call. If it is "display at most 100 results," you can cap at output while still limiting upstream work to avoid waste.

## 7. Fan-Out: One Input Spawns Multiple Operations

A single input item can spawn multiple child tasks. Determine whether the limit applies to **parents**, **children**, or **total operations**.

For example, an order with line items:

```text
Global limit = 100 operations

Order A -> 10 line tasks
Order B -> 20 line tasks
Order C -> 80 line tasks
```

If the limit counts parent orders, three orders consume 3 slots. If it counts child operations, A and B consume 30 slots, leaving 70 for C. If a parent must be processed wholly or skipped completely, reserve the entire group's budget before expanding.

Options:

| Policy | Behavior |
| --- | --- |
| Limit parents | Each parent input consumes one slot regardless of child count |
| Limit children | Each child task consumes one slot |
| Atomic group reservation | Expand parent only if all required slots can be reserved |
| Partial fan-out | Spawn as many children as remaining budget allows and mark partial |
| Weighted budget | Costlier tasks consume multiple budget units |

Never silently truncate children if business rules require processing entire orders. When budget is insufficient, return explicit statuses like `REJECTED_LIMIT`, `PARTIAL`, or route the remainder to another workflow.

## 8. Multiple Partitions: Local Limits Are Not Global Limits

Suppose a source has 8 partitions and each worker keeps its own local limit of 100. Total processed items can reach:

\[
8\times100=800,
\]

not 100 across the whole job.

To enforce a global limit N in a distributed system, share a common budget mechanism:

```mermaid
flowchart TD
    C["Global coordinator / budget"] --> W1["Worker 1"]
    C --> W2["Worker 2"]
    C --> W3["Worker 3"]
    C --> WN["Worker N"]
    W1 --> S["Shared limit N"]
    W2 --> S
    W3 --> S
    WN --> S
```

Common patterns:

- **Central atomic reservation:** Workers request slots from a coordinator or atomic storage operation.
- **Static quota:** Partition N upfront across partitions so quotas sum to N.
- **Leased quota:** Coordinator grants batches of slots to workers; workers consume them and return unused leases per protocol.
- **Transactional counter:** Update the counter inside the same transaction recording the operation, if supported by storage.

Static quotas are simple and avoid coordinator contention, though sparse partitions may leave unused slots while busy partitions exhaust theirs. Leases boost efficiency at the cost of handling worker crashes, lease expiration, and used-but-unacknowledged slots.

### Distributed "First N" Can Be Non-Deterministic

When multiple partitions emit concurrently, "first N elements" can mean two things:

1. **First N observed by the coordinator:** Output varies with network latency and worker scheduling.
2. **Earliest N by event time or business sequence:** Requires ordering rules, watermarks, or cross-partition synchronization.

A global counter caps total slots at N, yet does not automatically decide which elements are "first" in business time. Requiring deterministic first-N needs a shared ordering definition before granting slots, increasing latency while waiting on slower partitions.

## 9. Cancellation and In-Flight Work

Once the limit reaches N, the operator can cancel the upstream subscription. However, cancellation is usually cooperative:

- Upstream must check cancellation state and stop generating new items.
- Already-emitted or buffered items may still linger.
- Started tasks may not abort immediately, especially during non-cancellable blocking I/O.
- Callbacks may arrive after the limit was reached; downstream must discard excess outputs.
- Resources like connections, file handles, or permits must be freed.

If upstream prefetches 1,000 items while only 5 slots remain, many items may already have been pulled before cancellation propagates. An operator can shrink prefetch or request only the remaining count to curb wasted work.

**Cancel does not mean rollback.** If one of those N operations already wrote data or sent a payment, cancelling the subscription does not undo that side effect. Use transactions, idempotency, or compensating actions when business rules require them.

## 10. Java Example: Taking Exactly N Items from an Unending Source

Java `Flow` provides `Publisher`, `Subscriber`, and `Subscription`, without a built-in `take(N)` operator in the standard API. The following example creates an infinite counting publisher and a subscriber requesting at most N items before cancelling.

This is a minimal synchronous publisher illustrating semantics. Production publishers must handle concurrency, callback serialization, demand overflow, and cancellation per the full Reactive Streams/`Flow` specification.

```java
import java.util.concurrent.Flow;

public class GlobalTakeDemo {
    static final class InfiniteCounterPublisher
            implements Flow.Publisher<Long> {
        @Override
        public void subscribe(Flow.Subscriber<? super Long> subscriber) {
            subscriber.onSubscribe(new Flow.Subscription() {
                private long next = 1;
                private boolean cancelled;

                @Override
                public synchronized void request(long n) {
                    if (cancelled) {
                        return;
                    }
                    if (n <= 0) {
                        cancelled = true;
                        subscriber.onError(
                                new IllegalArgumentException(
                                        "request must be positive"));
                        return;
                    }

                    for (long emitted = 0;
                         emitted < n && !cancelled;
                         emitted++) {
                        subscriber.onNext(next++);
                    }
                }

                @Override
                public synchronized void cancel() {
                    cancelled = true;
                }
            });
        }
    }

    static final class FirstNSubscriber
            implements Flow.Subscriber<Long> {
        private final long limit;
        private long received;
        private Flow.Subscription subscription;

        FirstNSubscriber(long limit) {
            if (limit < 0) {
                throw new IllegalArgumentException(
                        "limit must not be negative");
            }
            this.limit = limit;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            if (limit == 0) {
                subscription.cancel();
                System.out.println("limit reached: 0");
                return;
            }
            subscription.request(limit);
        }

        @Override
        public void onNext(Long value) {
            received++;
            System.out.println("received=" + value);

            if (received == limit) {
                subscription.cancel();
                System.out.println("limit reached: " + received
                        + "; upstream cancelled");
            }
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("stream failed: " + error);
        }

        @Override
        public void onComplete() {
            System.out.println("upstream completed naturally");
        }
    }

    public static void main(String[] args) {
        long globalLimit = 5;
        new InfiniteCounterPublisher().subscribe(
                new FirstNSubscriber(globalLimit));
    }
}
```

Save as `GlobalTakeDemo.java`, compile, and run on JDK 17+:

```text
javac GlobalTakeDemo.java
java GlobalTakeDemo
```

Output:

```text
received=1
received=2
received=3
received=4
received=5
limit reached: 5; upstream cancelled
```

The publisher does not emit `onComplete` because the source does not naturally end; the subscriber proactively cancels after the fifth item. A full intermediate `take` operator sitting between two stages would also emit completion to its own downstream.

### What Guarantees the Limit Is Not Exceeded Here?

- The subscriber requests exactly N items.
- The publisher emits according to demand and checks `cancelled` before each item.
- Upon reaching N, the subscriber calls `cancel()` directly inside the callback.
- The publisher's loop halts because the cancel flag is set.

This example uses a single subscriber and synchronous callbacks; do not replace battle-tested reactive libraries with it. Across multiple workers, use an atomic counter or shared coordinator instead of a local `received` field.

## 11. CAS Example: Reserving at Most N Operations in One JVM

If multiple threads receive inputs and at most N operations may launch, reserve slots with `AtomicLong`:

```java
import java.util.concurrent.atomic.AtomicLong;

public class GlobalBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    public GlobalBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    public boolean tryReserve() {
        while (true) {
            long current = reserved.get();
            if (current >= limit) {
                return false;
            }
            if (reserved.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public long reservedCount() {
        return reserved.get();
    }
}
```

Before invoking the operation:

```java
if (budget.tryReserve()) {
    performOperation(item);
} else {
    rejectOrStop(item);
}
```

This shares one `GlobalBudget` instance across workers in the same JVM. Do not reset the counter per batch if a global limit is desired. Each slot is reserved once and never refunded when an operation fails; this implements **admitted/attempt limiting**. To count only successes, design separate state tracking reserved, succeeded, and failed attempts.

CAS protects limits within a single process, not cluster-wide. If multiple instances hold independent counters of N, total reservations can still exceed N.

## 12. Success Limit vs. Attempt Limit

Suppose at most 100 successful operations are needed:

- Reserving 100 slots when 10 operations fail yields at most 90 successes unless slots are reissued.
- Reissuing slots on failure allows total attempts to exceed 100 while keeping successes at or below 100.
- Running operations concurrently and checking the counter only after success allows more than 100 operations to run before detecting 100 successes.

Thus, "at most 100 successes" and "at most 100 executions" are two distinct contracts.

| Contract | Slot Allocation |
| --- | --- |
| At most N attempts | Reserve before each attempt; no refund on failure |
| At most N admitted inputs | Reserve on admission; retries for same item follow separate policy |
| At most N successes | Record/commit successes atomically and block outputs past N; already-executed side effects do not auto-rollback |
| At most N outputs | Count before emitting; discard outputs beyond limit |
| At most N unique IDs | Reserve by unique key via appropriate storage/transaction |

If operations have side effects, decide whether slots are consumed at **admission**, **attempt start**, or **successful commit**. Ambiguity here causes miscounts on retries, timeouts, or crashes.

## 13. Global Limits in Distributed Systems

In distributed dataflows, workers run across multiple processes or machines. An atomic variable per worker cannot enforce a cluster-wide global budget.

### Central Reservation

A coordinator or storage service exposes an atomic operation:

```text
tryReserve(jobId, limit):
    atomically:
        if reserved[jobId] >= limit:
            return DENIED
        reserved[jobId] += 1
        return GRANTED
```

Workers execute only upon receiving `GRANTED`. This guarantees total reservations never exceed N if reservation updates are truly atomic and all workers share the same coordinator.

The trade-off is that the coordinator can become a bottleneck or single point of failure. Granting batch leases reduces call volume, requiring handling of lease expiration, worker crashes, and used-but-unrecorded slots.

### Static Quota per Partition

N can be split into quotas \(N_i\) per partition:

\[
\sum_{i=1}^{P}N_i=N.
\]

For instance, with N=1,000 and 4 partitions, each gets 250 slots. This guarantees total does not exceed 1,000 with zero cross-worker contention. However, if partition 0 has heavy data while partition 1 is sparse, unused quota from partition 1 does not automatically transfer to partition 0.

### Global Counters Alone Do Not Give Exactly-Once

A worker might reserve a slot, execute a side effect, and crash before saving the result. On retry, the system must know whether that reservation was already spent. Combine reservation IDs, idempotency keys, transactions, or durable state to avoid both burning two slots and repeating side effects.

## 14. Limit, Filter, Map, FlatMap, and Aggregate

Limit placement determines how much data gets processed:

| Pipeline | Meaning |
| --- | --- |
| `source → take(N) → map` | At most N inputs mapped |
| `source → filter(P) → take(N)` | Finds up to N inputs matching P; may read more than N inputs |
| `source → take(N) → filter(P)` | Inspects only the first N inputs; output may have fewer than N |
| `source → flatMap(f) → take(N)` | At most N outputs after expansion; last parent may be truncated mid-children |
| `source → take(N) → flatMap(f)` | At most N parents, though output may exceed N children |
| `source → take(N) → aggregate` | Aggregates only over the N-element prefix |

Some operators require full input before producing results, such as global sort or final sum on an unending stream. Those operators cannot finish if the source never ends. Placing `take(N)` before them produces a bounded input; placing it after does not resolve the upstream operator waiting on the entire stream.

## 15. Observing and Testing Global Limits

Metrics should distinguish counter semantics clearly:

- `limit_input_seen_total`: total inputs observed.
- `limit_reserved_total`: slots granted.
- `limit_operation_started_total`: attempts started.
- `limit_success_total`: successful operations.
- `limit_output_emitted_total`: outputs emitted.
- `limit_rejected_total`: inputs rejected due to exhausted budget.
- `limit_cancelled_total`: cancelled subscriptions/tasks.
- `limit_in_flight`: currently executing operations.

Tests should cover:

| Test Case | Expected Behavior |
| --- | --- |
| Limit = 0 | Requests or processes zero inputs |
| Limit = 1 | Admits/emits only one element |
| N smaller than dataset | Stops after N per semantics |
| N larger than bounded source | Emits entire source then completes naturally |
| N on unbounded source | Cancels upstream once N reached |
| Filter before limit | Can read more than N inputs to find N matches |
| Concurrent workers reserving | Total reservations do not exceed N |
| Retries | Counters reflect attempts or unique items per contract |
| Fan-out | Limit applies cleanly to parents or children |
| Multiple partitions | Global quota sum does not exceed N |
| Cancel with in-flight tasks | No outputs beyond N; side effects handled per policy |

Do not verify only output counts. Confirm upstream actually stops generating work, side effects stay within limits, and in-flight work behaves properly on cancellation.

## 16. Common Design Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing counter inside each batch | Counter resets; total exceeds global limit | Scope counter to job/subscription |
| Using independent per-partition counters | Total can reach N times partition count | Shared coordinator or quotas summing to N |
| Non-atomic check-then-increment | Multiple workers claim the final slot | CAS, semaphores, or transactions |
| Counting outputs to cap side effects | Extra side effects happen before outputs are dropped | Reserve prior to side effects |
| Cancelling when upstream ignores it | Source keeps generating work | Propagate cancellation to source and check state |
| Confusing cancel with complete | Waiting forever for `onComplete` from unbounded source | Separate downstream completion from upstream cancel |
| Retries lacking clear semantics | Unclear whether retries consume slots | Define attempt/item/success budgets |
| Limit after `flatMap` intending to limit parents | One parent can spawn excessive children | Place limit before `flatMap` or cap child budget |
| `take` after `sort` on unbounded stream | Sort waits for source end so `take` never runs | Limit before sort or use windows/top-K with clear semantics |
| Distributed first-N without ordering definition | Results vary with network/scheduler timing | Define arrival or event-time ordering |

## 17. Applied Exercises

### Exercise 1 — Global or Per-Window?

A job reads unending telemetry and must process only the first 10,000 events since launch. Should the counter reset every minute?

**Hint:** No. Resetting every minute creates a per-window limit; a global counter must persist for the life of the job.

### Exercise 2 — Filter Before Take

A source emits 1,000 continuous events, only 10% matching a predicate. Where should the limit go to capture the first 100 valid events?

**Hint:** `filter(P) → take(100)`. The system may read around 1,000 inputs to find 100 matches; that is an average expectation, not a guarantee.

### Exercise 3 — Multiple Partitions

There are 5 partitions, each configured with limit 200. What is the maximum total inputs that could be processed?

**Hint:** Up to 1,000. For a global limit of 200, split quotas summing to 200 or use shared reservations.

### Exercise 4 — Operation Limits and Retries

An operation retries up to 3 times. With a global limit of 100 API calls, how many slots can 40 inputs retrying 3 times each consume?

**Hint:** 120 attempts without other bounds; a global 100-attempt budget stops before all 40 inputs finish. Limiting unique inputs yields a different result.

### Exercise 5 — Cancel and Side Effects

Worker 5 already sent a payment request right before the coordinator announced the global limit was reached. Can you assume cancellation revokes that request?

**Hint:** No. Cancellation does not roll back already-sent side effects. Reserve before calling, enforce idempotency, and reconcile transaction states.

### Exercise 6 — Fan-Out

A parent spawns 50 children while global child budget has 20 slots left. What should the system do?

**Hint:** Follow contract: reject the whole parent if atomic group completion is required, or spawn 20 children and mark partial if allowed. Never silently drop 30 children.

## 18. Global Limit Design Checklist

Before implementing, determine:

1. Does the limit apply to the job, subscription, tenant, partition, or window?
2. Is it counting inputs, admissions, attempts, successes, outputs, or unique IDs?
3. In which scope is the counter created and when does it reset?
4. Is the limit placed before or after `filter`, `map`, `flatMap`, and side effects?
5. Does "first" mean arrival order, source order, or event-time order?
6. Are there multiple workers/partitions; does the counter need a coordinator or shared quotas?
7. Upon reaching N, does upstream support cancel/pause?
8. How are in-flight tasks and late outputs handled?
9. Do retries consume budget; are reservations ever refunded?
10. With fan-out, does budget count parents or children?
11. How are limit = 0 and sources ending before N handled?
12. Which metrics prove the limit is never breached and excess side effects never occur?

## 19. Summary

A global limit on an unending source is a **contract covering work scope and quantity**. Global limits maintain a counting budget across the entire job or subscription; per-batch, per-window, and per-partition limits cover narrower scopes and can yield much larger totals.

Define clearly whether you are limiting inputs, attempts, admitted operations, successful results, or outputs. Place the limit at the right position in the graph; use cancellation to stop upstream upon reaching N; control in-flight tasks and handle already-started side effects. In concurrent or distributed setups, use atomic reservations or controlled quota sums while defining the ordering of "the first N elements."

A sound global limit does more than keep a counter from exceeding N. It ensures **counting scope, stopping behavior, concurrency, retries, and business impact** all obey one verifiable set of semantics.
