# Waiting for Sufficient Inputs and Handling Rate Mismatches

## Learning Objectives

After this lesson, learners will be able to:

- Explain operator **readiness** conditions and how a composition node waits for sufficient inputs by tag, key, or window.
- Distinguish `join`, `zip`, `combineLatest`, `merge`, and `aggregate`, choosing the right composition operation for data semantics.
- Analyze what happens when a **producer is faster than a consumer**, when one branch is slower than others, or when data arrives unevenly.
- Design bounded buffers, backpressure, rate limiting, concurrency limits, and full-queue policies.
- Understand trade-offs among throughput, latency, memory, data completeness, and event ordering.
- Implement finite future composition using `CompletableFuture` and a backpressured producer-consumer pipeline in Java.
- Define handling for timeouts, late data, single-branch failures, cancellation, and backlog monitoring in streaming systems.

In **Dataflow Programming**, an operator can execute its computation only when the required data is ready. When multiple branches supply data to one node, the system must know **which inputs to wait for and which inputs belong to the same computation**. When branch rates differ, data may need to wait in a buffer. If a producer emits faster than a consumer over a sustained period, queues grow, latency rises, and memory can eventually be exhausted. This lesson connects two problems: **data-composition readiness conditions** and **rate regulation across processing stages**.

## 1. When Does an Operator Have Sufficient Inputs?

Consider computing the final total:

\[
total = subtotal + shipping
\]

`subtotal` and `shipping` are computed on two independent branches. The `Total` operator can run only after receiving **both values belonging to the same order and the same computation version**.

```mermaid
flowchart LR
    ORDER["Order"] --> PRICE["Calculate subtotal"]
    ORDER --> DELIVERY["Calculate shipping"]
    PRICE --> TOTAL["Total: wait for both inputs"]
    DELIVERY --> TOTAL
    TOTAL --> RESULT["Result"]
```

If `Price` emits `subtotal(O-101)` while `Delivery` has not emitted `shipping(O-101)` yet, the `Total` node is not ready for order `O-101`. Meanwhile, it can still become ready for `O-102` if both results for `O-102` have arrived. Thus, readiness can be evaluated **individually per tag/key**, rather than blocking the entire operator until every piece of data for every order arrives.

### 1.1. Port Readiness Conditions

For an operator with input ports `A`, `B`, `C`, firing conditions may be:

| Rule | Condition | Example |
| --- | --- | --- |
| **All required inputs** | Tokens present at every required port | Both `Price` and `Shipping` have results |
| **Any input** | At least one port has a token | `Merge` forwards the first arriving element |
| **Selected branch** | Token present on the chosen branch; other branches not required | `if/else` followed by conditional merge |
| **Count-based** | `N` tokens or contractual item count reached | Wait for 3 shards to return results |
| **Window/condition-based** | Window data complete or close signal received | Aggregate events over one minute |
| **Latest-value** | Current value present for every required source | Combine latest temperature and humidity |

**Having tokens on all ports does not automatically suffice for valid composition.** Tokens must also satisfy compatibility rules: matching `requestId`, `orderId/version`, window, or element identity per business rules.

### 1.2. Readiness Does Not Mean Immediate Execution

Once an operator has sufficient inputs, the runtime can place it on the ready queue. Actual execution still depends on:

- Whether threads or workers are available.
- Concurrency limits.
- Network connections, CPU, memory, and external service quotas.
- Priority or scheduling policies.
- Whether prior tasks hold resources the operator requires.

Hence distinguish:

1. **Data-ready:** qualifying data is present.
2. **Scheduled:** runtime has queued the task for execution.
3. **Running:** task is actively consuming execution resources.
4. **Completed:** task produced a result or terminated with an error.

Measuring only running operators hides how many operators are data-ready and waiting for workers. Measuring only token queue counts fails to reveal which tokens are stalled waiting for a matching input.

## 2. Common Stream Composition Operations

Multi-input operators carry distinct semantics. Choosing the wrong one can drop data, mispair elements, or stall streams forever.

### 2.1. Join by Key/Tag

`Join` pairs related results by key or tag:

```text
Price:  (O-101, 120000), (O-102, 80000)
Risk:   (O-102, LOW),    (O-101, HIGH)

Join:
  O-101 -> (120000, HIGH)
  O-102 -> (80000, LOW)
```

Join must temporarily retain whichever result arrives first while waiting for the rest. It requires policies when one side never arrives: timeouts, partial results, retries, dead-letter routing, or session expiration.

### 2.2. Positional Zip

`Zip` pairs the `i`-th element of stream A with the `i`-th element of stream B:

```text
A: A0, A1, A2, A3
B: B0, B1, B2

Zip:
   (A0, B0)
   (A1, B1)
   (A2, B2)
```

The output stream typically has as many elements as the shorter stream when `zip` terminates upon one source completing. Some libraries offer variants, so read the exact contract. `Zip` fits when two streams are already positionally synchronized, such as parallel indexed arrays. It does not guarantee that elements at the same index represent the same business entity if sources can drop, duplicate, or reorder events.

### 2.3. Combine Latest

`combineLatest` emits whenever any source changes, using **the latest known value of each source**:

```text
Temperature: 20, 21, 22
Humidity:    50,     55

Once both have initial values:
  (20, 50)
  (21, 50)
  (22, 50)
  (22, 55)
```

Actual order depends on emission timing. `combineLatest` fits dashboards or aggregate state where the latest snapshot is desired. It is not a historical keyed join: consecutive outputs can reuse a previously emitted humidity value.

### 2.4. Merge / Union

`Merge` forwards elements from multiple sources into a single output stream as each element arrives:

```text
A: A1 -------- A2 ----
B: ---- B1 -------- B2

Merge (one possible order):
   A1, B1, A2, B2
```

Merge does not wait for each source to emit a corresponding element. Inter-source output order usually depends on arrival timing and scheduling. If business ordering is needed, attach keys, sequences, or a reordering stage.

### 2.5. Aggregate / Window

`Aggregate` folds multiple elements into one result per group or window:

```text
Events: E1, E2, E3, E4, ...
Window 10:00-10:01 -> count=120
Window 10:01-10:02 -> count=98
```

The operator must know **when a window is complete**. In finite batches, source completion can close groups. In continuous streaming, event time, watermarks, triggers, and late-data policies are normally needed.

| Composition operation | Matching rule | Waits for slow source? | Risk if misused |
| --- | --- | --- | --- |
| Keyed join | Same key/tag/version | Yes, per key | Mismatched versions or unbounded state retention |
| Zip | Same position/index | Yes, per positional pair | Elements at the same index do not correspond |
| Combine latest | Latest value per source | Waits for first value from required sources | Combines values from different timestamps |
| Merge | Whichever source emits | Does not wait for other sources | Non-deterministic cross-source ordering |
| Aggregate/window | Group by key/window | Usually waits for trigger/close condition | Windows never close or late data lost |

## 3. Practical Join: Pairing Correct Data and Handling Missing Inputs

Consider two services processing orders:

```mermaid
flowchart LR
    SOURCE["OrderCreated"] --> PRICE["Calculate price"]
    SOURCE --> RISK["Score risk"]
    PRICE --> JOIN["Join by orderId + version"]
    RISK --> JOIN
    JOIN --> DECIDE["Decision"]
```

Suppose results arrive in this order:

| Order | Branch | Key | Result |
| ---: | --- | --- | --- |
| 1 | Price | `(O-201, v1)` | `120000` |
| 2 | Price | `(O-202, v1)` | `80000` |
| 3 | Risk | `(O-202, v1)` | `LOW` |
| 4 | Risk | `(O-201, v1)` | `HIGH` |

The join must emit two pairs by key regardless of arrival order. Using `orderId` alone can be insufficient if orders are updated multiple times; `version` distinguishes which revision a result belongs to.

### 3.1. Join State

A simple join can maintain pending maps:

```text
pendingPrice[(O-201,v1)] = 120000
pendingRisk[(O-202,v1)]  = LOW
```

When one side arrives:

1. Look up the counterpart by key.
2. If present, remove both entries from pending storage and emit the combined result.
3. If absent, store the current token and wait.
4. On timeout or completion signal, handle incomplete keys per policy.

This state must be bounded and reliably recovered when distributed. If one branch never emits, the join could retain millions of unmatched tokens. Use timeouts/TTLs, pending-key caps, token-age metrics, and error branches.

### 3.2. Timeouts and Partial Results

Not every business flow requires waiting forever:

| Policy | Behavior | Example |
| --- | --- | --- |
| Fail fast | Any branch failure fails the join | Mandatory safety check |
| Timeout | Exceeding deadline emits error or incomplete result | Scoring API unresponsive |
| Partial result | Emit result with `riskPending` flag | Dashboard updates incrementally |
| Default/fallback | Use business-approved fallback value | Backup shipping estimate |
| Retry | Retry failed branch within bounds | Transient network error |
| Dead-letter | Route unpairable keys to a separate stream | Malformed schema data |

Do not invent fallbacks arbitrarily. For example, defaulting a missing risk score to `LOW` can produce dangerous decisions; an explicit business rule is required.

## 4. Rate Mismatch Between Producer and Consumer

A **producer** generates or emits elements; a **consumer** receives and processes them. If the producer is faster than the consumer, unprocessed elements accumulate in a buffer or queue.

```mermaid
flowchart LR
    P["Producer: 1000 events/s"] --> Q["Queue / Buffer"]
    Q --> C["Consumer: 600 events/s"]
    C -.->|"Demand / backpressure"| P
```

Suppose:

- Producer emits \( \lambda = 1000 \) events/sec.
- Consumer processes \( \mu = 600 \) events/sec.
- Queue starts empty, no data is dropped, and rates are steady.

Backlog growth rate:

\[
\lambda-\mu=1000-600=400\ \text{events/sec}
\]

After 30 seconds, the queue grows by approximately:

\[
400 \times 30 = 12000\ \text{events}
\]

If each payload is 2 KiB, payload backlog alone takes roughly **23.4 MiB**, excluding metadata, object wrappers, queue nodes, and other buffers.

### 4.1. When Does the Queue Grow?

| Rate relationship | Long-term outcome (assuming steady state) |
| --- | --- |
| `λ < μ` | Consumer can process faster than arrival; queue tends to shrink or stay mostly empty |
| `λ = μ` | No spare capacity; jitter and bursts build queues and cannot easily absorb spikes |
| `λ > μ` | Backlog grows over time without throttling, durable storage, load shedding, or scaling capacity |

With variable arrival rates, comparing averages alone is insufficient. A source averaging 500 events/sec can burst to 5,000 events/sec for several seconds. Bounded buffers absorb short bursts, but cannot fix sustained overload.

### 4.2. Wait Time and Little's Law

In a steady-state system, Little's Law states:

\[
L = \lambda W
\]

Where:

- `L`: average number of items in the system (waiting and/or being processed within the measurement boundary).
- `λ`: average throughput through the system in steady state.
- `W`: average time an item spends in the system.

For example, if a pipeline stably processes 200 events/sec with an average of 1,000 events waiting or in progress, average sojourn time is roughly `1,000 / 200 = 5 seconds`. This law helps relate queue size, throughput, and latency; **do not apply it directly to forecast unstable backlog growth** when `λ > μ` persists.

## 5. Buffers: Absorbing Bursts Within Limits

A buffer is temporary storage between producer and consumer:

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer"]
    Q --> C["Consumer"]
    Q --> FULL{"Buffer full?"}
    FULL -->|"Yes"| POLICY["Overflow policy"]
    FULL -->|"No"| C
```

Buffers help when producer and consumer rates diverge **temporarily**, such as short source bursts followed by consumer catch-up. However, buffers do not add processing capacity; they only defer when rate mismatches must be resolved.

### 5.1. Full-Buffer Policies

| Policy | Behavior | Appropriate when |
| --- | --- | --- |
| **Block producer** | Producer waits until space frees up | Zero data loss required and producer can wait |
| **Reject/fail** | Reject new item and signal error | Caller can retry or handle overload |
| **Drop latest** | Discard newest item | New values optional, with loss/error metrics |
| **Drop oldest** | Evict oldest item to retain fresh data | Dashboards or latest state matter more than history |
| **Latest-value/coalesce** | Keep one latest value per key | Telemetry state, UI updates |
| **Spill to durable storage** | Write backlog to disk/log/broker | Data must be preserved and delayed processing is acceptable |

Choose policies based on **business semantics**. Dropping a stale temperature sample may be acceptable for monitoring screens; dropping a payment transaction is not.

### 5.2. Buffer Sizing

Suppose:

- Producer rate `λ = 900 event/s`.
- Consumer rate `μ = 700 event/s`.
- Need to absorb bursts or imbalance for up to 10 seconds.

Minimum capacity based on average rate difference:

\[
B \approx (\lambda-\mu)\times 10 = 2000\ \text{events}
\]

This is only an estimate under steady-rate assumptions. Real designs must add headroom for bursts, variable payload sizes, queue overhead, branch count, and recovery time—and verify actual memory footprint.

### 5.3. Head-of-Line Blocking

In a FIFO queue, the head item can block subsequent items if it needs resources or inputs that are not ready yet. This is **head-of-line blocking**. Its impact can be reduced by splitting queues by key/partition, bounding wait times, or isolating work with different dependencies into separate queues. Note that splitting queues can alter ordering and require extra correlation logic.

## 6. Backpressure: Throttling from Consumer to Producer

**Backpressure** lets consumers signal receiving capacity so producers do not emit faster than downstream can handle. In Reactive Streams, subscribers call `Subscription.request(n)` to demand at most `n` subsequent elements under the demand contract.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: request(2)
    P-->>S: onNext(E1)
    P-->>S: onNext(E2)
    Note over P,S: Current demand exhausted
    S->>P: request(1)
    P-->>S: onNext(E3)
    S->>P: cancel()
```

`request(n)` signals **how many items can be accepted**, not a guarantee that the producer holds only `n` items system-wide. Intermediate operators must propagate/adjust demand properly; internal queues, fan-outs, and prefetching may buffer additional items.

### 6.1. Forms of Backpressure

- **Pull-based:** consumer explicitly requests items when ready. `request(n)` is an example.
- **Controlled push:** producer emits only upon receiving demand or credit signals from downstream.
- **Credit-based flow control:** receiver grants credits; sender consumes credits when sending data and pauses until new credits arrive.
- **Blocking handoff:** producer blocks when a queue is full; `BlockingQueue.put` is an in-process example.
- **Rate limiting/throttling:** caps rate over time, e.g., at most 500 requests/sec. This is time-based pacing, related to but distinct from item-based demand.

Backpressure protects downstream and bounds work in flight, though it can increase latency or lower overall throughput. If one broadcast branch is slow and all branches must receive every item, the slowest branch can throttle the source. If branches may advance independently, separate queues or durable logs decouple their pacing.

### 6.2. Backpressure Is Not a Buffer

| Mechanism | Role |
| --- | --- |
| Buffer | Temporarily stores items emitted but not yet processed |
| Backpressure | Regulates emission/receipt volume according to downstream capacity |
| Rate limit | Caps rate per unit of time |
| Concurrency limit | Caps number of tasks executing or awaiting I/O |
| Retry | Retries failed work; can amplify load if poorly designed |

A system with large buffers and no backpressure can still run out of memory. A system with backpressure where each operator spawns thousands of unbounded child tasks can still exhaust resources.

## 7. Java: Combining Two Finite Results with `CompletableFuture`

For a finite request, `CompletableFuture` declares two branches and waits for both results:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class JoinFutureDemo {
    record Price(String orderId, long subtotalCents) {}
    record Risk(String orderId, String level) {}
    record Decision(String orderId, long subtotalCents, String riskLevel) {}

    static Decision combine(Price price, Risk risk) {
        if (!price.orderId().equals(risk.orderId())) {
            throw new IllegalArgumentException("Mismatched orderId");
        }
        return new Decision(price.orderId(),
            price.subtotalCents(), risk.level());
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            String orderId = "O-201";
            CompletableFuture<Price> price = CompletableFuture.supplyAsync(
                () -> new Price(orderId, 120_000), executor);
            CompletableFuture<Risk> risk = CompletableFuture.supplyAsync(
                () -> new Risk(orderId, "LOW"), executor);

            CompletableFuture<Decision> decision =
                price.thenCombine(risk, JoinFutureDemo::combine);

            System.out.println(decision.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Run with JDK 17+:

```bash
javac JoinFutureDemo.java
java JoinFutureDemo
```

Output:

```text
Decision[orderId=O-201, subtotalCents=120000, riskLevel=LOW]
```

Both futures may finish in any order. `thenCombine` waits for both and invokes the combiner once upon normal completion. `combine` validates the key to prevent mismatched pairing. Here both futures belong to the same request, so **the future structure itself** preserves correlation. Across independent streams, keyed/tagged join state is required as discussed earlier.

### 7.1. `allOf` Is Not a Keyed Join

`CompletableFuture.allOf(a, b, c)` returns a future completing when all input futures finish. It does not build a combined record, verify matching `orderId`s, or return a typed list of values. After `allOf`, code still must call `join()` on each future and apply the pairing logic.

`CompletableFuture` suits **finite task sets**. Spawning a future per element of an unbounded source without capping in-flight futures causes pending tasks to grow without bound. Use semaphores, bounded executors, bounded queues, or a backpressured streaming API.

## 8. Java: Producer-Consumer with a Bounded Queue

The following example shows a fast producer and a slow consumer. `ArrayBlockingQueue` has bounded capacity; `put()` **blocks when the queue is full**, creating blocking backpressure within the same JVM.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(3);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 8; i++) {
                    queue.put(i); // Blocks if buffer is full
                    System.out.println("Produced " + i
                        + ", queue size=" + queue.size());
                }
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take(); // Blocks if queue is empty
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("Consumed " + value);
                    Thread.sleep(200); // Simulate slow consumer
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
```

Run:

```bash
javac BoundedQueueDemo.java
java BoundedQueueDemo
```

Exact log ordering may vary with scheduling, yet the producer cannot accumulate items beyond capacity `3`. Once full, `put()` waits for the consumer to drain an item.

**Example limitations:** sentinel `STOP` is a simple pattern for a single producer/consumer. Multiple producers require a proper termination protocol; production systems must also handle producer errors, consumer errors, cancellation, and shutdown so no thread hangs forever. `ArrayBlockingQueue` provides in-JVM blocking, not a Reactive Streams `request(n)` implementation.

## 9. Handling Rate Mismatches in Multi-Branch Pipelines

A pipeline can have branches with different capacities:

```mermaid
flowchart LR
    SOURCE["Source"] --> F["Fan-out"]
    F --> A["A: 1200/s"]
    F --> B["B: 500/s"]
    F --> C["C: 900/s"]
    B --> QB["Queue B"]
```

If A, B, and C must all receive every event and queues follow a shared **slowest-branch** strategy, throughput can be capped by B. If each branch has its own queue, A and C can proceed faster temporarily while B's queue grows until full—requiring backpressure, durable storage, or an overflow policy.

### 9.1. Decoupling Pacing with Separate Queues

```mermaid
flowchart LR
    SRC["Source"] --> LOG["Durable log"]
    LOG --> QA["Queue/offset A"]
    LOG --> QB["Queue/offset B"]
    LOG --> QC["Queue/offset C"]
    QA --> A["Consumer A"]
    QB --> B["Consumer B"]
    QC --> C["Consumer C"]
```

Separate queues or a durable log let each consumer advance at its own speed. This shifts the question from "must the producer immediately wait for the slow branch?" to "where is the slow branch's backlog stored and for how long?" Capacity, retention, consumer lag, and quota-exceeded policies must all be managed.

### 9.2. Concurrency Limits

When every element calls a slow API, launching unbounded async tasks can exhaust sockets, threads, memory, or service quotas. A concurrency limit caps how many tasks may remain in-flight simultaneously.

For instance, with limit `C = 50` and average processing time 200 ms, theoretical steady capacity based on average latency is roughly:

\[
\mu \approx \frac{C}{W} = \frac{50}{0.2}=250\ \text{tasks/sec}
\]

This is only a simple estimate assuming uniform task durations and saturated workers; real capacity depends on latency distributions, downstream limits, and overhead. Raising concurrency increases throughput only up to a point, beyond which it merely adds contention or worsens downstream overload.

### 9.3. When the Slow Branch Is Mandatory

If a branch must process every single event yet is persistently slow, options include:

- Optimizing operators, I/O, queries, and batch sizes.
- Scaling out workers/partitions when work is safely parallelizable.
- Increasing buffers to absorb short bursts, paired with quotas and alerts.
- Persisting events durably so consumers resume after recovery.
- Throttling the producer so it stays within sustainable processing capacity.

No design allows **retaining infinite data, using finite memory, and receiving faster than processing forever**. You must choose among blocking/throttling, durable spilling, scaling capacity, or dropping/reducing data under contract.

## 10. Event Time, Watermarks, and Late-Arriving Data

In streaming, two sources may emit data with different event times. For example, one sensor sends temperature and another sends humidity; humidity packets may be delayed by the network. Merely waiting for "the next item from each source" can introduce unbounded latency.

Distinguish:

- **Event time:** when the event actually occurred, recorded in the payload.
- **Processing time:** when the system receives/processes the event.
- **Watermark:** runtime estimate of event-time progress used to decide when a window has received enough data within accepted lateness bounds.

```mermaid
flowchart LR
    E["Events with eventTime"] --> WINDOW["Window aggregate"]
    WM["Watermark"] --> TRIGGER["Trigger / close window"]
    WINDOW --> TRIGGER
    TRIGGER --> OUT["Window output"]
    LATE["Late events"] --> POLICY["Late-data policy"]
    POLICY --> OUT
```

A watermark **never strictly proves no older events remain**; it is an estimated progress marker based on source behavior and system policy. Events arriving after the watermark may be dropped, routed to a late-data branch, update emitted results, or trigger compensating processing depending on the engine and requirements.

For `window`s expecting all events, define **window-closing conditions** and state retention limits. Without watermarks, end-of-stream, or another trigger, a streaming window may never complete.

## 11. Errors, Timeouts, and Cancellation in Stream Composition

A join node often waits on multiple branches. If one branch fails, options include:

1. **Fail fast:** cancel or fail the entire composition.
2. **Wait for all:** keep waiting for remaining branches to collect all results/errors.
3. **Partial result:** emit results indicating missing branch data.
4. **Fallback:** use a business-approved substitute value.
5. **Retry:** retry the failed branch within limits.
6. **Dead-letter:** store unpairable keys for separate handling.

Never retry blindly if a branch performs side effects. A call may have succeeded on the server while its response was lost. Retries require idempotency keys or proper transactional safeguards.

### 11.1. Cancellation and State Cleanup

When a join times out or a workflow is cancelled, the runtime should:

- Cancel child tasks where possible and propagate cancellation signals.
- Release unused tokens/buffers.
- Delete or archive incomplete join state per policy.
- Prevent late-arriving results from overwriting an already-finalized result.
- Record timeout/cancellation reasons for observability.

`CompletableFuture.cancel()` does not guarantee underlying work stops immediately; running tasks may ignore interrupts or have already executed side effects. In Reactive Streams, `Subscription.cancel()` tells the publisher the subscriber wants no more items, but does not replace cancellation and rollback logic in external services.

## 12. Observability and Testing

To spot rate imbalances, instrument multiple points across the pipeline:

| Metric | Meaning |
| --- | --- |
| `records_in_total` | Elements emitted by sources |
| `records_out_total` | Elements forwarded by operators |
| `queue_depth` | Elements currently waiting in queues |
| `in_flight` | Tasks accepted but not yet completed |
| `processing_rate` | Elements processed per second |
| `processing_latency` | Processing time per element |
| `oldest_pending_age` | Age of the oldest waiting element |
| `join_pending_keys` | Keys waiting for all branches |
| `join_timeout_total` | Keys whose composition timed out |
| `late_events_total` | Events arriving past watermark progress |
| `dropped_records_total` | Elements dropped under overflow policy |
| `consumer_lag` | How far behind a consumer is relative to the log/source |

Measure **throughput, latency, and backlog together**. Throughput can look steady while queues steadily climb; low p50 latency can hide a small subset of elements stuck waiting a very long time. Avoid using per-event `orderId` or `requestId` as high-cardinality metric labels; place specific IDs in logs/traces instead.

### 12.1. Scenarios to Test

1. Two branches complete in reverse order, yet the join still pairs matching keys correctly.
2. One branch never emits: do timeouts and state cleanup fire properly?
3. One branch emits duplicate tokens: how do deduplication or idempotency behave?
4. Producer faster than consumer: do queue bounds and overflow/backpressure follow the contract?
5. Sudden consumer slowdown: does the source throttle or does backlog exceed quota?
6. Source completion: do `zip`, `join`, and `window` terminate properly?
7. Late data: do watermarks and late-data policies yield expected outputs?
8. Cancellation with futures in flight: are state and buffers safely released?
9. One branch commits a side effect but its response is lost: do retries avoid duplicate effects?

## 13. Practice Exercises

### Exercise 1: Choosing the Operator

Pick `join`, `zip`, `combineLatest`, `merge`, or `window/aggregate` for each case:

1. Pair `Price(orderId)` with `Risk(orderId)` for the same order version.
2. Combine two equal-index arrays where every element corresponds by position.
3. Dashboard showing the latest temperature and humidity.
4. Feed events from three sources into an independent processing pipeline without pairing.
5. Count orders per event-time minute.

### Exercise 2: Computing Backlog

Producer emits 1,200 events/sec; consumer processes 850 events/sec. Queue starts empty, no data is dropped, and rates hold steady for 40 seconds.

1. By how many events/sec does the backlog grow on average?
2. Roughly how many events are backlogged after 40 seconds?
3. If each payload is 3 KiB, roughly how many MiB do backlogged payloads occupy?
4. Name two operational options and their trade-offs.

### Exercise 3: Keyed Join

Two branches emit:

```text
A: (K1, 10), (K2, 20), (K3, 30)
B: (K3, 3),  (K1, 1)
```

Join by key and multiply the two values.

1. Which results can emit immediately once both branches have emitted these elements?
2. Which key remains pending?
3. What condition determines that `K2` will never have a partner?

### Exercise 4: Choosing Backpressure

A source emits payment events to two consumer branches:

- Branch A writes the ledger and must receive every event.
- Branch B updates a dashboard and needs only the latest state per account.

Propose a buffer/backpressure policy for each branch. Why shouldn't both share a `drop oldest` policy?

### Exercise 5: Window Termination Conditions

A 1-minute event-time window accepts events up to 20 seconds late per operational policy. Explain the role of watermarks and propose how to handle events arriving after the window has emitted its result.

### Reference Answers

- **Exercise 1:** (1) Keyed/versioned `join`; (2) `zip`; (3) `combineLatest`; (4) `merge`; (5) Event-time `window/aggregate`.
- **Exercise 2:** Rate gap `1,200 - 850 = 350 event/s`; backlog `350 × 40 = 14,000 events`; payload `14,000 × 3 KiB = 42,000 KiB ≈ 41.0 MiB`. Options include backpressure to throttle the source (no loss, higher wait times) or durable backlog storage (decouples pacing, requires retention and consumer-lag monitoring); scaling consumer capacity is another option.
- **Exercise 3:** Emit `K1 -> 10` and `K3 -> 90` when both sides arrive; `K2` remains pending. Determining `K2` has no partner requires source/partition completion signals, watermarks, timeouts, or a contract knowing the expected key set.
- **Exercise 4:** Ledger uses durable queues/logs and backpressure with zero drops; dashboard can use per-account latest-value/coalescing and bounded buffers. `drop oldest` on the ledger can lose transactions; on the dashboard, dropping stale snapshots is acceptable if the latest snapshot is complete.
- **Exercise 5:** Watermarks estimate event-time progress to close windows after allowing contractual lateness. Subsequent arrivals can be routed to a late-data stream, update outputs via corrections/retractions, or be dropped per published policy; ensure updated outputs are idempotent.

## Summary

Correct stream composition starts by defining **which sufficient inputs an operator needs, whether pairing is by key/tag or position, and when results may emit**. `Join`, `zip`, `combineLatest`, `merge`, and `window` serve distinct semantics. When producer and consumer rates diverge, buffers absorb short bursts, while backpressure, concurrency limits, durable storage, and overflow policies determine how the system handles sustained load. Readiness, timeouts, late data, cancellation, and pending state all need clear lifecycles so dataflow pipelines stay both accurate and operationally stable.
