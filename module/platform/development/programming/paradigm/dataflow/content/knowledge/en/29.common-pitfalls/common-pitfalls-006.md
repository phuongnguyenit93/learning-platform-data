# Treating Unbounded Queues as a Solution to Congestion

An unbounded queue often makes a pipeline appear more stable at first: producers keep submitting work, the queue keeps accepting, requests are not rejected, and "queue full" errors vanish. However, a queue does not make the consumer process faster. If the arrival rate of work exceeds the processing rate over a sustained period, the backlog grows continuously, wait times stretch out, and memory remains pinned by unprocessed items.

In the JVM, a queue holding tasks can retain payloads, closures, request contexts, buffers, and objects referenced by those tasks. As backlog grows, heap pressure and GC times climb; eventually the system may suffer cascading timeouts, downstream rejections, or out-of-memory failures. An unbounded queue usually delays and amplifies failure rather than resolving the bottleneck.

In the **DATAFLOW_PROGRAMMING** module, a queue is part of the dataflow graph and must have an explicit contract for capacity, admission, backpressure, ordering, overload, and recovery. This lesson focuses on the misconception "just make the queue bigger to stop congestion", how to detect growing backlogs, and how to design bounded queues with suitable overload policies.

## 1. Queues Only Absorb Short-Term Rate Differences

A queue decouples a producer from a consumer in time. The producer can submit items earlier, and the consumer processes them later. This helps when arrival rates fluctuate, yet a queue creates zero extra processing capacity.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue"]
    Q --> C["Consumer"]
    C --> D["Downstream"]
    P -. "arrival rate λ" .-> Q
    Q -. "backlog Q(t)" .-> C
    C -. "service rate μ" .-> D
```

Three quantities must be distinguished:

- **Arrival rate (λ):** number of items entering the queue per second.
- **Service rate (μ):** number of items the consumer completes per second.
- **Backlog (Q):** number of items accepted but not yet finished.

If λ stays below μ long enough, the consumer catches up and the queue drains. If λ persistently exceeds μ, the backlog grows. Queue size only determines how long the system holds items before it must reject, pause, drop, or offload data elsewhere.

For example, if a producer sends 8,000 events/s while the consumer processes 6,000 events/s, the queue grows by roughly 2,000 events every second. A queue with one million slots does not turn the consumer into an 8,000-event/s system; it merely postpones when the queue fills up.

## 2. Calculating Backlog Growth Rate

Over a short interval where arrival and service rates are relatively steady:

\[
\Delta Q \approx \max(0, \lambda_{in} - \lambda_{out}) \times T
\]

where \(T\) is the duration of the rate mismatch.

For example, with 8,000 items/s input and 5,000 items/s output for 30 seconds:

\[
\Delta Q = (8000 - 5000) \times 30 = 90{,}000\ items
\]

If the queue already held 20,000 items at the start, the ending backlog is roughly 110,000 items.

### Backlog can grow even when average traffic is low

A system averaging 4,000 items/s input can still congest if peak input jumps to 15,000 items/s for several minutes, downstream slows due to compaction/GC, consumers restart, a hot partition/key receives most of the traffic, or retries push attempt counts above logical event counts.

Sizing purely for average rates misses the periods when queues grow fastest.

### When can a queue drain?

After a burst, if input returns to \(\lambda_{normal}\) and consumer capacity is \(\mu\), backlog shrinks only if \(\mu\) exceeds \(\lambda_{normal}\):

\[
T_{drain} \approx \frac{Q}{\mu - \lambda_{normal}}
\]

For example, with a 90,000-item backlog, consumer throughput 8,000 items/s, and normal input 5,000 items/s:

\[
T_{drain} = \frac{90000}{8000 - 5000} = 30\ seconds
\]

If the consumer can only keep pace with normal input, the backlog never drains on its own. If input stays above capacity, the backlog continues growing even with plenty of queue space left.

## 3. Unbounded Queues Turn Overload into Unending Backlog

A bounded queue surfaces overload at a defined point: the producer must wait, items are rejected, or another policy triggers. An unbounded queue keeps accepting items and masks the imbalance.

"Unbounded" here means the queue has no finite configured admission capacity; it does not mean machine memory is infinite. In Java applications, the real limits are heap size, collection size limits, or process resources. Hitting those limits causes late failures that are usually harder to control than an intentional rejection.

```mermaid
flowchart TD
    A["Arrival rate > service rate"] --> B["Unbounded queue accepts more work"]
    B --> C["Queue depth and item age grow"]
    C --> D["More memory retained"]
    D --> E["GC / latency / timeout increase"]
    E --> F["Retries and downstream failures"]
    F --> B
```

This is an amplifying feedback loop:

1. The consumer lags behind the producer;
2. The queue accepts more items;
3. Items wait longer and retain resources longer;
4. Requests miss their deadlines before being processed;
5. Callers retry or issue new requests;
6. Effective arrival rate rises further.

Without a queue bound, a system can keep admitting work it has almost no chance of finishing within SLA.

### A large queue does not mean high throughput

Sustainable pipeline throughput remains capped by the slowest stage or downstream quota. A large queue only allows more pending work to accumulate.

### A queue is not durable storage

In-heap queues are generally lost when a process restarts. If data must survive outages/restarts, use a durable broker, log, or storage with appropriate retention, replication, and replay semantics. Do not use the heap as a message store.

## 4. Long Queues Inflate Latency Even Without Losing Items

A system may report "zero dropped events" yet still violate SLA because events sit waiting too long.

Little's Law:

\[
L = \lambda \times W
\]

For a stable queue:

\[
L_q = \lambda \times W_q
\]

where \(L_q\) is the average number of waiting items, \(\lambda\) is throughput passing through the queue, and \(W_q\) is average wait time.

For example, if a queue holds 12,000 items on average and throughput is 4,000 items/s:

\[
W_q = 12000 / 4000 = 3\ seconds
\]

Even if the consumer eventually finishes every item, latency is already at least ~3 seconds from average queue wait alone.

### Do not confuse max capacity with average queue depth

Little's Law uses average count and average time in a stable system. Do not plug max queue capacity in for \(L_q\). When backlog grows continuously, the system is not in steady state; measure arrival/service rates and queue growth rate directly.

### Queue age is often more informative than depth alone

Two queues each holding 10,000 items can behave very differently: queue A received items 20 ms ago and the consumer is draining quickly; queue B holds its oldest item from 15 minutes ago and the consumer cannot catch up. Monitor oldest-item age and queue-wait distribution to see whether backlog threatens SLAs.

## 5. Queues Retain Memory in the JVM

A queued item is more than its raw payload. Depending on implementation, a queue can retain:

- Payload objects and referenced object graphs;
- Runnable/Callable closures capturing request contexts or service objects;
- Queue nodes, references, and synchronization metadata;
- Serialized copies, byte buffers, or compression buffers;
- Trace contexts, MDC, and headers;
- Retry metadata, timers, and callbacks.

Rough initial estimate:

\[
M_{retained} \approx Q \times S_{effective}
\]

\(S_{effective}\) must include all memory actually kept reachable by a queued item, not just wire payload bytes.

For example, if a queue holds 200,000 tasks and each task retains an average 6 KB of payload and object graph:

\[
M \approx 200000 \times 6\ KB = 1.2\ GB
\]

Actual figures depend on object sharing, compressed references, queue implementation, and GC. Yet the math shows large queue depths can consume most of the heap even when network payloads are much smaller.

### Why can't GC reclaim waiting items?

Queued items remain reachable from the queue, so the garbage collector cannot collect them. When consumers slow down, queues hold items longer; longer-lived objects get promoted to old generation, raising collection costs.

### Distinguishing backlog from a memory leak

- **Backlog:** memory grows because the queue holds valid unprocessed work; when the consumer drains, memory can drop.
- **Memory leak:** objects are no longer needed yet stay retained by unintended references.

An unbounded queue can create severe memory pressure without being a leak in the strict technical sense. Inspect queue depth, object retention, and heap dumps to tell them apart.

## 6. Unbounded Queues Make Retries and Timeouts Pointless

Suppose a request has a 2-second deadline yet waits 10 seconds in a queue. When the consumer finally begins processing, the caller has already timed out. Running the item wastes CPU/database capacity on a result the caller will no longer accept.

### Expired work

An item should carry a deadline or expiration time when business semantics permit. Before processing, the consumer can discard expired items per policy, route them to compensation/reconciliation, record expired counts and reasons, or skip calling downstream when insufficient time budget remains.

Do not arbitrarily drop events needed for auditing or accounting; expiration policies must match semantics.

### Retry amplification

When callers time out due to queue wait and retry immediately, the old attempt stays in the queue while a new attempt is enqueued; both may later execute, duplicate side effects can occur, and the queue grows even larger.

Retries need exponential backoff, jitter, retry budgets, idempotency keys, and attempt limits. When overload is the root cause, immediate retries usually make things worse.

## 7. Queues in ThreadPoolExecutor May Not Be Bounded as You Think

A common Java trap is using:

```java
ExecutorService executor = Executors.newFixedThreadPool(8);
```

This factory uses a fixed worker count and a `LinkedBlockingQueue` without a configured capacity bound for pending tasks. If tasks are submitted faster than 8 workers can complete them, the queue keeps growing.

### maxPoolSize does not automatically fix an unbounded queue

With `ThreadPoolExecutor`, normal admission order is:

1. Create workers up to `corePoolSize`;
2. Once core workers are full, attempt to enqueue the task;
3. Only if the queue rejects the task does the pool consider creating workers up to `maximumPoolSize`;
4. If enqueueing fails and max workers is reached, invoke the rejection handler.

Because an unbounded queue can always accept tasks (within practical resource limits), `maximumPoolSize` typically never scales the pool beyond core size.

### Consequences

- Fixed worker count stays unchanged;
- Pending queue grows at submission rate;
- Latency climbs even while submissions succeed;
- When heap runs out, failure occurs at the JVM level instead of the admission boundary.

## 8. Use Bounded Queues to Clarify Admission Capacity

A bounded queue caps how many pending tasks are held. When full, the executor must reject, run on the caller thread, or apply the chosen policy.

```java
int workers = 8;
int queueCapacity = 256;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(() -> process(event));
} catch (RejectedExecutionException rejected) {
    recordRejected(event);
    throw rejected;
}
```

With this configuration, at most roughly 8 tasks are running and 256 tasks wait in the executor queue. This is an executor admission limit, not a total application memory limit: callers, upstream buffers, client queues, and other stages may still hold additional items.

### Capacity must be based on bytes and latency

Choosing 256 is just an example. Account for average and tail memory per task, running tasks and queue slots, maximum queue wait, burst duration, downstream service rate, and headroom for GC/other queues.

If each task retains 1 MB, a 256-slot queue can be huge. If each task holds only a small reference to off-heap payload, the footprint differs; measure in practice.

## 9. Choose an Overload Policy Instead of Merely Growing the Queue

A full queue is where the system decides how to protect resources and data.

| Policy | Behavior | Suitable when | Risk |
| --- | --- | --- | --- |
| Block producer | Wait until a slot opens | Producer can block safely | Can stall event loops/request threads |
| Reject | Return an admission error | Callers can handle or retry with control | Callers must understand overload errors |
| Drop newest | Discard incoming item | Sampling/telemetry can lose some data | Loses newest data |
| Drop oldest | Discard oldest item | Only latest state matters | Loses history |
| Coalesce | Merge updates for same key | Newer update supersedes older update | Must define merge semantics |
| Spill to disk | Move backlog to storage | Need buffer larger than heap | Disk quota, I/O, and durability |
| Durable broker | Hand off to log/broker | Need replay across restarts | Retention, lag, and broker capacity remain finite |

No policy fits every kind of data. Audit, payment, and order events typically require durable handoff/reconciliation; telemetry may allow sampling; cache refreshes can coalesce by key.

### Blocking is not always safe

If the producer is an event-loop thread, callback thread, or a thread holding a lock/connection needed by the consumer, blocking the producer can cause deadlock or starvation. Only block at boundaries permitted to wait, and always with a timeout.

## 10. Distinguish put, offer, and submit

For `BlockingQueue`:

- `put(item)` waits until capacity is available;
- `offer(item)` returns true/false immediately;
- `offer(item, timeout, unit)` waits up to the specified timeout.

Example:

```java
boolean enqueue(Event event) throws InterruptedException {
    boolean accepted = queue.offer(event, 50, TimeUnit.MILLISECONDS);
    if (!accepted) {
        rejectAsOverloaded(event);
    }
    return accepted;
}
```

The method declares `throws InterruptedException` so callers can cancel requests or restore interrupt status at an appropriate boundary. Admission timeouts must fit within the request deadline; do not wait 50 ms if the caller only has 10 ms left.

### Admission should happen early

If the application deserializes a large payload, allocates many objects, and opens a transaction before checking queue capacity, it has already spent resources prior to rejecting. Place admission control at ingress or before expensive resource allocation, while also protecting downstream queues.

## 11. Bounded Queues Do Not Replace Backpressure

A bounded queue limits items held at a single edge. Backpressure is a mechanism that propagates demand/capacity signals from consumer back to producer so upstream slows down or stops emitting.

```mermaid
flowchart LR
    S["Source"] --> Q1["Bounded edge"]
    Q1 --> T["Transform"]
    T --> Q2["Bounded edge"]
    Q2 --> W["Slow sink"]
    W -. "demand / capacity" .-> T
    T -. "pause / reduce demand" .-> S
```

If a queue fills up yet the producer receives no feedback, it simply gets rejected at that edge. Other producers or upstream queues can keep growing.

### Backpressure across the entire graph

- Can the source pause/resume or reduce demand?
- Do adapters propagate `request(n)` back to the source?
- Which queues are bounded and which remain unbounded?
- Does a slow subscriber affect other subscribers?
- When a source cannot pause, do you use a durable broker or which rejection policy?
- Is total in-flight work bounded across the entire pipeline?

One bounded queue at the end of a graph is insufficient if upstream already contains multiple unbounded queues.

## 12. Queues in Reactive Streams and SubmissionPublisher

Reactive Streams defines demand via `Subscription.request(n)`. A subscriber requests only as many items as it can accept per contract. However, the demand protocol does not automatically give every adapter or source bounded buffers.

### Adapters can break backpressure

For example, a callback-based source emits rapidly, and an adapter pushes items into an internal queue before emitting to a Publisher. If the adapter's queue is unbounded, downstream demand will not stop memory growth inside the adapter.

### SubmissionPublisher

Java's `SubmissionPublisher` takes an executor and a maximum buffer capacity. That capacity is finite; `submit` can block when a subscriber is slow and the buffer hits its limit, whereas `offer` lets callers handle admission outcomes by policy.

Do not treat `SubmissionPublisher` as an unbounded queue. Still, check per-subscriber capacity, behavior with multiple slow subscribers, threads calling `submit`/`offer`, drop handlers and retry behavior, whether executor dispatch is bounded, close/termination, and in-flight callbacks.

### Demand does not equal service capacity

A subscriber can request more items than the sink can actually process. Demand should reflect real capacity and the number of in-flight operations the subscriber can manage.

## 13. Durable Brokers Have Limits Too

Moving a queue from heap to a broker preserves data across restarts and decouples producers from consumers. Yet a broker is not infinite storage.

Limits to know:

- Retention by time or byte size;
- Disk quota and replication factor;
- Partition count and per-partition throughput;
- Consumer lag and drain speed;
- Network bandwidth and request quotas;
- Broker-side backpressure/rejections;
- Behavior when retention deletes old segments.

### Consumer lag is backlog at the broker tier

Producers can keep publishing while consumer lag grows. That does not mean congestion is gone; the backlog has moved from a heap queue to a durable log.

Measure lag per partition, oldest unprocessed timestamp, input/output rates, and estimated drain time. If lag approaches the retention window, old data risks becoming unreadable.

### Durable queues and memory queues serve different purposes

Memory queues optimize short in-process handoffs. Durable brokers serve retention/replay and decouple process lifecycles. Both still require quotas, monitoring, overload policies, and capacity planning.

## 14. Retries Can Generate Extra Backlog

Retries are an additional source of arrivals. When downstream is slow, immediate retries can produce multiple attempts for the same logical item.

Suppose 5,000 logical events/s arrive, and each event averages 2 extra retry attempts due to timeouts. Downstream may face 15,000 attempts/s while having only 6,000 capacity/s. Backlog will climb faster than raw input rate.

### Bounding retries

- Exponential backoff;
- Jitter to spread retries out;
- Retry budgets by ratio or time;
- Max attempts and deadlines;
- Idempotency keys;
- Circuit breakers when dependencies are unhealthy;
- Dead-letter/quarantine for unprocessable items;
- Do not retry validation or permanent errors.

Do not push all retries straight back into the main queue immediately. You can use a delayed retry queue or scheduler with bounded capacity, while counting retry queues in memory/storage budgets and monitoring oldest retry age.

## 15. Queue Priority and Head-of-Line Blocking

A simple FIFO queue can force high-priority items to wait behind a large wave of low-priority items. This is head-of-line blocking.

### When to separate traffic

- Separate queues by workload/tenant/priority;
- Use weighted fair scheduling to prevent starvation;
- Enforce per-tenant quotas;
- Reserve capacity for control/health traffic;
- Isolate bulk processing from latency-sensitive requests.

Do not create an unbounded number of per-key queues, as queue count itself can grow out of control. Cap partition/tenant counts and add idle cleanup policies.

## 16. Observe Queues Before Resources Run Out

Queue depth is necessary but insufficient. A metric set should include:

| Metric | Meaning |
| --- | --- |
| Queue depth | Number of waiting items |
| Queue capacity/utilization | Fraction of capacity used |
| Oldest item age | How long the oldest item has waited |
| Queue wait histogram | Distribution of wait times |
| Enqueue/dequeue rate | Arrival and service rates |
| Rejected/dropped count | How often overload policies triggered |
| Queued bytes/retained bytes | Memory or storage held by backlog |
| In-flight count | Number of currently processing operations |
| Consumer lag | Backlog in the broker |
| Retry rate/attempt count | Extra load from retries |
| GC pauses/heap occupancy | Impact on the JVM |

### Alert on trends and SLAs

Alert when oldest item age exceeds deadlines, queue depth grows continuously, enqueue rate exceeds dequeue rate, queue utilization stays high for a sustained window, rejections/drops rise, broker lag nears retention, or heap occupancy/GC pauses rise alongside queue depth.

Do not alert only when a queue hits 100%. By then the system may already have breached SLA long ago.

### Avoid high cardinality

Do not attach event IDs, request IDs, or user IDs as metric labels. Use traces/logs to investigate individual items; metric labels should have finite sets such as stage, partition group, queue name, or tenant tier.

## 17. Load Tests Must Include Sustained Overload

Benchmarks running only below capacity will miss unbounded queues.

Scenarios to include:

1. **Steady state:** input below capacity to measure baseline.
2. **Burst:** input above capacity briefly, then returning to normal.
3. **Sustained overload:** input above capacity long enough to observe queue growth.
4. **Slow consumer:** intentionally slow the sink or increase latency.
5. **Consumer outage:** stop and restart the consumer.
6. **Retry storm:** inject controlled timeouts and transient errors.
7. **Large payloads:** check byte retention and heap pressure.
8. **Hot partition/tenant:** concentrate traffic into one lane.
9. **Recovery/drain:** measure time to clear backlog after capacity recovers.

### What results must prove

- Memory stays within budget;
- Queues do not grow unboundedly;
- Admission/rejection/backpressure behave properly;
- p95/p99 and oldest age stay bounded;
- No data is lost outside policy;
- Consumers recover and drain within acceptable time;
- Retries do not amplify load uncontrollably.

## 18. How to Handle a Growing Queue in Production

When backlog grows, act in order:

1. Identify which queue is growing and which stage consumes from it.
2. Compare enqueue/dequeue rates and oldest item age.
3. Check CPU, GC, network, connection pools, and downstream latency.
4. Determine whether the bottleneck is true capacity or a transient incident.
5. Reduce admission/pause sources if possible.
6. Throttle retries and enable circuit breakers per policy.
7. Scale consumers only if the workload is parallelizable and downstream has spare capacity.
8. Switch to durable handoff if data must be preserved across a long outage.
9. Monitor drain rate and recovery time.
10. After the incident, tune queue limits and overload policies using measured data.

### Do not scale blindly

Adding consumers may not help if the database is already saturated, a single partition/key is the bottleneck, an external API has a fixed quota, extra consumers raise lock contention, or new workers compete for the same small connection pool.

Scaling helps only when the bottleneck can be partitioned and downstream has matching capacity.

## 19. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using unbounded queues to avoid rejections | Unbounded backlog and memory growth | Bounded admission and overload policies |
| Only increasing heap size | Only delays running out of memory | Bound queues, throttle input, or add capacity |
| Looking only at queue depth | Unknown how long items wait | Measure oldest age and queue wait |
| Using default fixed thread pool for bursty workloads | Unbounded task queue | ThreadPoolExecutor with bounded queue |
| Assuming maxPoolSize auto-scales with an unbounded queue | Pool may stay at core workers | Understand ThreadPoolExecutor admission order |
| Blocking an event loop when the queue is full | Starvation/deadlock | Non-blocking admission or dedicated producer thread |
| Using CallerRunsPolicy on unsuitable threads | Blocks event-loop/request threads | Choose rejection policy per caller context |
| Retrying immediately on rejection/timeout | Retry storm | Backoff, jitter, budgets, and idempotency |
| Offloading backlog to a broker then ignoring lag | Hits retention/disk quotas | Monitor lag, retention, and drain time |
| Scaling consumers past sink capacity | Contention and latency rise | Tune to bottleneck/downstream quotas |
| Having no expired-item policy | Processing past-deadline work | Deadline-aware admission/consumers |

## 20. Safe Queue Design Checklist

### Capacity and memory

- [ ] Every queue has an item count or byte capacity limit.
- [ ] Retained memory per item/task has been estimated.
- [ ] Queues in upstream, executors, clients, and brokers are all accounted for.
- [ ] Headroom exists for large payloads, GC, and bursts.
- [ ] Oldest item age/queue wait limits are defined.

### Admission and overload

- [ ] Producers know whether a full queue blocks, rejects, drops, coalesces, or spills.
- [ ] Blocking happens only on threads permitted to wait.
- [ ] Admission is checked before allocating expensive resources.
- [ ] Callers have clear deadlines and overload responses.
- [ ] Backpressure is propagated upstream if the source supports it.

### Retries and recovery

- [ ] Retries have backoff, jitter, max attempts, and retry budgets.
- [ ] Side effects have appropriate idempotency/deduplication.
- [ ] Durable handoffs have retention, quotas, and replay policies.
- [ ] Expired items and poison records have defined handling.
- [ ] A plan exists to drain backlog after outages.

### Observability and operations

- [ ] Metrics cover queue depth, oldest age, enqueue/dequeue rates, and rejections.
- [ ] Metrics cover queue wait histograms, bytes, and consumer lag.
- [ ] Alerts fire before queues fill or retention expires.
- [ ] Load tests include sustained overload and slow consumers.
- [ ] Runbooks exist to reduce admission, pause sources, and scale safely.

## 21. Self-Check Exercises

**Question 1.** A producer sends 8,000 items/s while a consumer processes 6,000 items/s for 30 seconds. Roughly how much does the backlog grow?

*Answer:* \((8000 - 6000) \times 30 = 60{,}000\) items, assuming steady rates and excluding any initial backlog.

**Question 2.** Why can an unbounded queue raise latency even without dropping items?

*Answer:* Items wait longer before being processed by the consumer. Little's Law links average items in queue with throughput and wait time.

**Question 3.** Does `Executors.newFixedThreadPool(8)` have a bounded queue?

*Answer:* No. This factory uses an unbounded task queue; if submissions outpace consumers, backlog can grow in the heap.

**Question 4.** Why doesn't increasing heap size solve the root cause of overload?

*Answer:* A larger heap only holds more items and delays OOM. If arrival rate keeps exceeding service rate, backlog continues growing.

**Question 5.** When is blocking the producer a dangerous policy?

*Answer:* When the producer runs on an event loop, a thread holding locks/resources needed by the consumer, or a thread responsible for dispatching callbacks.

**Question 6.** Does a bounded queue mean the pipeline has backpressure?

*Answer:* No. A queue only bounds a buffer; a mechanism must still propagate feedback or demand upstream. Otherwise, the producer merely receives rejections at the queue.

**Question 7.** Why doesn't moving a queue to a broker eliminate the backlog problem?

*Answer:* Consumer lag still grows; brokers have disk quotas, retention, partition, and network limits. Backlog shifts tiers rather than disappearing.

**Question 8.** When a queue grows, should you immediately scale up consumers?

*Answer:* Only if the stage can be parallelized and downstream has spare capacity. If the sink is already saturated, adding consumers can make things worse.

## Key Takeaways

A queue is a buffer to absorb short fluctuations, not processing capacity. When arrival rate exceeds service rate over time, backlog, queue age, latency, and memory all climb. In the JVM, queued items retain payloads and object graphs, so unbounded queues can trigger GC pressure and OOM; timeouts followed by retries can further amplify load.

Set bounded capacities on every edge, budget for byte footprint and latency, pick overload policies matching data semantics, and propagate backpressure to sources where possible. Monitor enqueue/dequeue rates, oldest item age, queue wait, rejections, retained bytes, and consumer lag. Test sustained overload and recovery rather than benchmarking only when the system has spare capacity.
