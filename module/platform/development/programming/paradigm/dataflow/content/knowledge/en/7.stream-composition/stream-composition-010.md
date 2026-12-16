# Bounding Memory When Composing Unbounded Streams

A data stream can keep emitting elements for the entire lifetime of a system. When composing multiple streams, operators such as `merge`, `zip`, `join`, `groupBy`, or `combineLatest` often must retain a subset of pending data. If one branch emits faster than another, or downstream processes slower than sources, waiting data can grow continuously and eventually exhaust memory.

An **unbounded stream** means the source has no known finite end point. It does not mean the system is allowed to hold every element in RAM. For long-running operation, pipelines must place bounds on queues, in-flight tasks, batches, and composition operator state.

A fundamental principle applies: if incoming data chronically outpaces processing capacity, a system cannot simultaneously **keep every element**, **use strictly bounded memory**, and **avoid throttling or spilling elsewhere**. At least one mechanism must be chosen: backpressure to slow down sources, durable storage / spill-to-disk, scaling processing capacity, or a business-approved drop/sampling policy.

This lesson belongs to the **Stream Composition** chapter of the `DATAFLOW_PROGRAMMING` module. Its goal is designing multi-source fan-in and pipelines so memory remains bounded, latency stays predictable, and data semantics stay correct.

## 1. Why Does Stream Composition Grow Memory?

Consider two event streams paired via `zip`: each composition requires one item from A and one item from B.

```mermaid
flowchart LR
    A["Source A<br/>Fast"] --> QA["Buffer A"]
    B["Source B<br/>Slow"] --> QB["Buffer B"]
    QA --> Z["Zip"]
    QB --> Z
    Z --> O["Downstream"]
```

If A emits 1,000 items/sec while B emits only 100 items/sec, `zip` can form at most ~100 pairs/sec (assuming one item from each source per pair). Excess items from A must wait. Without backpressure or buffer caps, queue A grows by ~900 items/sec.

With `merge`, items from any source can pass through immediately, yet if downstream processes slower than the combined emission rate, queues behind `merge` still grow.

With keyed `join`, an operator may hold events from A waiting for matching events from B. If a key never arrives on the opposite side, pending state can linger indefinitely. With `groupBy`, distinct key counts can likewise grow continuously.

The common factor is that **stream composition creates waiting state**. To bound memory, you must know where that state lives and under what conditions it is released.

## 2. Quantifying Arrival Rate and Service Rate

Let:

- `λ` (lambda) be the item arrival rate, in items/sec.
- `μ` (mu) be the processing rate, in items/sec.
- `Q(t)` be the number of waiting items at time `t`.
- `C` be the maximum buffer capacity in items.

In a simple model, when a source consistently outpaces its consumer:

```text
Backlog growth rate ≈ max(0, λ - μ)
```

If `λ > μ` persists, the queue grows until full. Starting from an empty queue with constant rates:

```text
Time until full ≈ C / (λ - μ)
```

For example, a source emits 1,200 events/sec, the consumer processes 900 events/sec, and the queue capacity is 6,000 events:

```text
Backlog growth = 1,200 - 900 = 300 events/sec
Time until full ≈ 6,000 / 300 = 20 seconds
```

This is a planning estimate, not a real-time guarantee. In practice, rates fluctuate, queues may already hold items, event sizes vary, and consumers may process in batches.

### Do Not Count Items Alone

A 1,000-item queue may consume a few hundred KB or hundreds of MB depending on payload size and object graphs. Therefore, bound both **item count** and **byte size** whenever payload sizes vary.

A memory estimate:

```text
M_total ≈ Σ [capacity_i × (payloadSize_i + objectOverhead_i)]
          + stateBytes
          + inFlightBytes
          + batchBytes
          + runtimeHeadroom
```

For instance, 4 queues each capped at 2,000 records averaging 1.5 KiB before overhead:

```text
4 × 2,000 × 1.5 KiB = 12,000 KiB ≈ 11.72 MiB payload
```

Actual usage is higher due to queue nodes, object headers, references, metadata, network buffers, serialization copies, and items actively held by workers. Size estimates using P95/P99 sizes or enforce explicit max-byte limits rather than relying solely on small average event sizes.

## 3. Distinguishing Composition Operators and the State They Retain

Not all composition operators buffer the same kind of state.

| Operator | Semantics | Data that may need retention | Memory risk |
|---|---|---|---|
| **Merge** | Emits items from any source | Input queues or shared queue when downstream is slow | Combined input rate exceeds consumption rate |
| **Zip** | Pairs by position, one item per source | Fast branch items waiting for slow branch | One fast branch builds large backlog |
| **Keyed join** | Pairs events sharing a key | Events still awaiting counterparts | Unmatched keys or heavily delayed arrivals |
| **Window aggregate** | Groups events by time window/key | Window state and intermediate results | High cardinality or windows never closing |
| **GroupBy** | Splits stream by key | State/queues per group | Unbounded growth in group count |
| **CombineLatest** | When one source emits, combines with latest values of others | Usually holds latest value per source | Smaller state if retaining only latest; does not store full history |

### 3.1. Merge: Combined Input Rate

```mermaid
flowchart LR
    A["Stream A"] --> M["Merge"]
    B["Stream B"] --> M
    C["Stream C"] --> M
    M --> Q["Bounded queue"]
    Q --> O["Consumer"]
```

If A, B, and C emit 300, 400, and 500 events/sec respectively, average arrival rate into `merge` is 1,200 events/sec. If the consumer processes only 1,000 events/sec, backlog grows by ~200 events/sec without throttling.

A shared queue lets a fast emitter consume most of the space. To enforce fairness, use per-source queues, round-robin schedulers, or per-source quotas. Clarify whether global order is promised; `merge` does not inherently establish a stable global order across independent sources.

### 3.2. Zip: Fast Branch Waits for Slow Branch

```mermaid
flowchart LR
    A["A: 800/s"] --> QA["A buffer"]
    B["B: 200/s"] --> QB["B buffer"]
    QA --> Z["Zip: max 200 pairs/s"]
    QB --> Z
```

When each pair requires one A event and one B event, pairing rate cannot exceed the slow branch (200 pairs/sec here). A produces an excess of 600 events/sec. Those events must be buffered, A must be throttled, or the application must adopt different semantics such as sampling or latest-only.

Never silently swap `zip` for `combineLatest`: `zip` preserves positional correspondence, while `combineLatest` reuses latest values and effectively skips intermediate values in observed pairs.

### 3.3. Keyed Join: Pending Partner State

```mermaid
flowchart LR
    A["Stream A"] --> SA["State by key"]
    B["Stream B"] --> SA
    SA --> J["Join when pair complete"]
    J --> O["Output"]
    SA --> E["Expire / late policy"]
```

If A emits `orderId=42` and B never sends a payment for order 42, A's state will never be freed without timeouts, watermarks, or expiration policies. Define maximum wait times for counterparts, late-event handling, and where unpairable events are routed.

### 3.4. GroupBy and Cardinality

`groupBy(customerId)` creates a group per customer. If a stream carries millions of unique IDs and per-group state is never evicted, memory grows linearly with group count. Bound active groups, set TTLs, configure idle eviction, partition work, and specify threshold-exceeded policies.

## 4. Setting a Memory Budget for the Entire Pipeline

Do not cap only the queue immediately after `merge`. Other places also retain data:

- Per-source buffers prior to merging.
- Queues behind `zip`/`join` operators.
- In-flight async tasks awaiting completion.
- Batches being accumulated and batches being transmitted.
- Per-key/window/session state.
- Serializer, socket, and broker client buffers.
- Retry queues, dead-letter queues, and data awaiting commit.

Budget per component:

| Component | Bounds to configure |
|---|---|
| Per-source queue | Max items and/or max bytes |
| Post-merge queue | Capacity, fairness, overflow behavior |
| Zip buffers | Max outstanding items per input |
| Join state | Max keys, TTL, allowed lateness, max bytes |
| GroupBy | Max active groups and idle eviction |
| Batches | Max records, max bytes, max wait time |
| Async tasks | Max concurrency and max pending tasks |
| Retries | Retry count, deadline, queue capacity |
| Total runtime | Heap/container limit and headroom |

A practical rule is dedicating explicit budgets to state and queues while reserving headroom for heap fragmentation, GC, thread stacks, direct buffers, and library overhead. Never allocate 100% of heap limits to payload queues.

**Aggregate limits matter more than individual queue limits.** If 20 queues each have a capacity of 10,000, total queued items can hit 200,000 even before accounting for join state and in-flight tasks.

## 5. Strategies to Keep Memory Bounded

### 5.1. Backpressure: Slowing Down Upstream

Backpressure propagates signals from downstream back to upstream so sources emit only when the pipeline has capacity. In Reactive Streams, subscribers call `request(n)` to grant demand; publishers must not emit beyond remaining demand.

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> J["Join"]
    J --> W["Write"]
    W -.->|"Demand / capacity"| J
    J -.->|"Backpressure"| P
    P -.->|"Backpressure"| S
```

Data flows forward from source to sink; throttling signals propagate backward toward sources. Backpressure works only when every operator and source honors demand. If a node receives events and pushes them into an unbounded queue, it merely shifts where overload occurs.

In Java `Flow`, `request(100)` authorizes up to 100 elements of type `T`. If `T` is a batch, demand counts **batches**, not individual records or bytes. Batch sizes and memory footprints must still be bounded.

### 5.2. Bounded Queues and Blocking Producers

With a bounded queue, producers must wait when the queue is full. This applies natural backpressure whenever the producer can safely block.

Java example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueDemo {
    record Event(int id, boolean end) {
        static Event data(int id) {
            return new Event(id, false);
        }
        static Event stop() {
            return new Event(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        // Retain at most 4 waiting items in the queue.
        BlockingQueue<Event> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 12; i++) {
                    queue.put(Event.data(i)); // Blocks when queue is full.
                    System.out.println("Sent " + i);
                }
                queue.put(Event.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    Event event = queue.take(); // Blocks when queue is empty.
                    if (event.end()) {
                        break;
                    }
                    System.out.println("Processed " + event.id());
                    Thread.sleep(150); // Simulate slow consumer.
                }
            } catch (InterruptedException ex) {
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

Save as `BoundedQueueDemo.java`, compile with `javac BoundedQueueDemo.java`, and run `java BoundedQueueDemo` (Java 17+). Producer and consumer execute concurrently; once the queue holds four events, `put()` waits until the consumer takes an item. Queue memory thus never exceeds four items (plus at most one item held by the producer and one being processed by the consumer).

**Limitation:** `put()` suits only threads allowed to block. Never execute blocking operations on event loops or latency-sensitive coordinator threads. In production systems, handle timeouts, interrupts, pipeline cancellation, and one-sided failures; if the consumer dies while the producer stays blocked on `put()`, the application can hang.

To avoid indefinite blocking, use `offer(item, timeout, unit)` for a bounded wait followed by a timeout policy: bounded retries, rejection, spilling, or failing.

### 5.3. Bounding In-Flight Tasks

A common bug is creating a `CompletableFuture` for every incoming event without capping pending futures. Even if each future looks small, millions of futures along with captured closures, results, and executor queues consume huge memory.

Bound:

- Concurrent running tasks (concurrency).
- Queued waiting tasks (pending capacity).
- In-flight requests to external services.
- Wait durations and task cancellation.
- Data size captured inside lambdas/closures.

`Executors.newFixedThreadPool(n)` caps thread count, yet its default executor uses an unbounded work queue. If producers submit faster than workers drain, the task queue still grows without limit. Use `ThreadPoolExecutor` with a bounded work queue and an explicit rejection policy.

### 5.4. Spill-to-Disk or Durable Brokers

When sources cannot be slowed down and data cannot be dropped, excess records can spill to disk, durable logs, or brokers. This shifts pressure from RAM to storage, without removing bounds altogether: disk capacity, read/write throughput, retention, and backlog must still be monitored.

Define when messages can be deleted from storage (after ack/commit), crash recovery behavior, and how to prevent consumer replays from causing duplicate side effects.

### 5.5. Drop, Sample, or Latest-Only

For telemetry or UI state, business rules sometimes allow dropping stale values:

- **Drop newest:** discard arriving item when buffer is full.
- **Drop oldest:** evict oldest item to retain recent data.
- **Latest-only:** retain only the latest value.
- **Sampling:** keep only a fraction or periodic sample.
- **Coalescing:** fold multiple updates into one aggregate state.

These policies alter stream semantics. Never apply them to payment commands, audit logs, or events requiring lossless delivery unless another durable store backs them.

## 6. Bounding Window and Join State

Queues are only part of the picture. A join or window can accumulate large state even when queues remain tiny.

### Event-Time Windows

Suppose events are aggregated into 5-minute windows with 2 minutes of allowed lateness. State for a window can be purged only once the watermark passes the window end plus allowed lateness (per engine semantics). If the watermark stalls due to a silent partition or stuck source, state lingers longer than expected.

Specify:

- Window size and slide.
- Allowed lateness.
- Watermark strategy and idle-partition handling.
- Max state per key/window.
- Late-event policy after state closes.
- Checkpointing and state restoration.

### Keyed Joins

When a join holds one side awaiting a partner, define explicit TTLs or windows. Setting a TTL without understanding event time can evict valid late arrivals. Conversely, retaining state forever so nothing is missed causes unbounded memory growth.

### Cardinality and Hot Keys

A stream at just 100 events/sec can carry millions of unique keys, inflating state. Conversely, one hot key can pile up events on a single partition. Monitor **key counts**, **state bytes**, **per-partition state**, and per-key size distributions—not merely total throughput.

## 7. Fairness and Isolation Across Sources

When merging multiple sources, an ultra-fast source can monopolize shared capacity, starving other sources. Mitigations include:

- Per-source queues with dedicated capacities.
- Round-robin or weighted fair scheduling.
- Per-tenant or per-producer quotas.
- Per-source rate limits.
- Circuit breakers or pausing misbehaving sources.
- Weighted priorities if defined by business rules.

A single shared queue is simpler, yet risks **head-of-line blocking**: a burst of large or slow events stalls other events behind them. Separate queues add management overhead, but enable fairer observation and throttling.

Define what fairness guarantees: event counts, bytes, CPU time, or business priority. One 10 MB event and one 1 KB event do not have equal processing cost even though both count as one item.

## 8. Batches Also Need Count, Byte, and Time Bounds

Batching reduces I/O overhead, yet flushing only at `N` items can stall low-volume sources indefinitely. A practical batcher flushes on whichever condition triggers first:

```text
flush when:
  recordCount >= maxRecords
  OR payloadBytes >= maxBytes
  OR oldestRecordAge >= maxWait
  OR upstream completes
```

| Bound | Effect |
|---|---|
| `maxRecords` | Prevents batches from holding too many records |
| `maxBytes` | Prevents huge payloads even with few records |
| `maxWait` | Caps waiting latency during accumulation |
| `maxInFlightBatches` | Caps concurrently writing batches |
| Flush on completion | Ensures trailing partial batches are not lost |

If downstream acknowledges batches only after successful writes, batches currently in flight also occupy memory. Account for accumulating batches, queued batches, and in-flight batches.

## 9. When to Pick Which Policy?

| Business condition | Suitable strategy | Must accept / verify |
|---|---|---|
| Zero event loss allowed; source can slow down | Backpressure + bounded queue | Source must honor signals and have timeouts |
| Zero loss; source cannot stop | Durable broker/log or spill-to-disk | Storage has finite capacity and retention |
| Data reflects latest state only | Latest-only / coalescing | Intermediate states are lost |
| Telemetry tolerates sample loss | Controlled sampling / dropping | Measure drop rates and analytic impact |
| Multiple sources at different speeds | Per-source buffers + fair scheduling | Total combined memory budget |
| Joins need late arrivals | Windows + watermarks + allowed lateness | Larger state and potential late result updates |
| Async I/O processing | Bounded concurrency + bounded pending | Rejection/waiting when thresholds hit |
| One partition has a hot key | Repartitioning, quotas, or sharded processing | May add network cost and impact ordering |

No single buffer setting solves every problem. Base policies on **data value, replayability, latency requirements, and source controllability**.

## 10. Monitoring and Alerting Before Memory Runs Out

Collect at least:

- Queue depth by item count and bytes.
- Age of the oldest queued item.
- Per-source and per-operator input/output rates.
- Accumulating, waiting, and in-flight batch/task counts.
- State bytes, active keys, open windows, and expired key counts.
- Producer block counts, requested demand, rejections, and dropped events.
- Retry counts, dead-letter counts, wait durations, and downstream errors.
- Heap usage, allocation rate, GC pauses, and direct buffer usage.

Effective alerts rely on **trends**: queues rising continuously for minutes, oldest event age breaching SLAs, or state bytes nearing budget. Alerting only when heap hits 95% may leave too little time for safe throttling.

When queues fill up, emit logs/metrics identifying which source was throttled or which items were rejected. Avoid logging every single item synchronously during overload, since logging overhead itself slows the system further.

## 11. Practice Exercise

A pipeline receives three streams:

- A emits 700 events/sec.
- B emits 400 events/sec.
- C emits 300 events/sec.
- Downstream after `merge` processes 1,000 events/sec.
- The shared queue has a capacity of 6,000 events and starts empty.

Assume steady rates, no backpressure, and zero data loss.

**Questions:**

1. What is the total arrival rate entering `merge`?
2. By how many events/sec does the backlog grow?
3. Roughly how long until the queue fills up?
4. If each event has a 2 KiB payload, roughly how much payload data sits in a full queue?
5. If zero loss is required and sources can be throttled, which strategy fits?
6. If C is telemetry needing only the latest state, what policy can be applied and how does it change semantics?

**Suggested Answers:**

1. `700 + 400 + 300 = 1,400 events/sec`.
2. `1,400 - 1,000 = 400 events/sec`.
3. `6,000 / 400 = 15 seconds`.
4. `6,000 × 2 KiB = 12,000 KiB ≈ 11.72 MiB` of payload, before overhead.
5. Bounded queues combined with backpressure to throttle upstream, paired with timeouts and in-flight limits.
6. Latest-only/coalescing or sampling; accepts discarding intermediate states instead of retaining every event.

### Key Takeaways

**Unbounded streams require bounded state and bounded queues.** Budget every data-holding point, including `merge`/`zip`/`join`, window state, batches, async tasks, and network buffers. Whenever arrival rate exceeds processing capacity, explicitly choose backpressure, durable spilling, scaling capacity, or an approved loss policy. Monitor queues by item count, bytes, and data age to catch overload before memory runs out.
