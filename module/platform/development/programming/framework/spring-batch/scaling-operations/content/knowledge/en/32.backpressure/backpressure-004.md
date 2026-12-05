# Slow Consumers and Backlog: Designing Safe Backpressure for Spring Batch

## Lesson Objectives

In the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the key question is not just *how to add more workers*, but also: **What happens when the work-producing source generates work faster than consumers can process and commit?**

In Spring Batch, this question commonly arises when scaling a chunk-oriented pipeline to **remote chunking**, **remote partitioning**, or when a job moves data across message brokers, staging queues, database polling, and asynchronous components. Slow consumers can cause backlog accumulation, rising latency, large in-memory item retention, connection pool exhaustion, and retry storms.

After this lesson, you will be able to:

- Precisely define **producer rate**, **consumer completion rate**, **backlog**, **in-flight**, **unacked**, **consumer lag**, and **backpressure**.
- Distinguish **processable backlog** from stuck backlog caused by poison messages, retries, downstream transactions, and late replies.
- Calculate backlog growth rate, threshold fill time, drain time, and capacity bounds in consistent measurement units.
- Understand why **read rate ≈ process rate** in a sequential chunk step does not prove there is no bottleneck.
- Design bounded queues, in-flight limits, broker prefetch/consumer concurrency, and explicit overload policies.
- Separate the mechanics of **remote chunking** from **remote partitioning** and multi-threaded steps.
- Preserve checkpoints, transactions, idempotency, and restartability when flow control or broker redelivery causes items to be reprocessed.
- Write Java examples illustrating bounded producer–consumer flows, along with overload and crash testing strategies.
- Observe sufficient metrics to decide whether to **scale consumers**, **throttle the producer**, **optimize the writer**, or **pause incoming workloads**.

> **Scope:** Content references Spring Batch **5.2.x**, Java 17+, Spring Framework 6.x, and common middleware models. Backpressure in this lesson is **a control principle for managing pressure between components**, not an automatic API built into every `ItemReader`/`ItemProcessor`. Broker attributes such as prefetch, acknowledgments, and consumer lag have different semantics across RabbitMQ, Kafka, JMS, or Spring Integration adapters.

## 1. Scenario: Producer Sends Faster Than Workers Commit

Suppose a manager reads payments from a snapshot and dispatches work items/chunks to a broker. The system has four consumer workers writing data over JDBC. During peak hours:

- The producer emits the equivalent of **1,200 items/second**.
- Total consumers can process and commit only **800 items/second**.
- The broker continues accepting requests instead of forcing the producer to slow down.
- Backlog grows steadily, even though workers report no critical errors.

```mermaid
flowchart LR
    S[("Input snapshot")] --> P["Producer / Spring Batch manager<br/>1,200 items/s"]
    P --> B[("Broker / bounded queue<br/>ready + in-flight")]
    B --> C1["Consumer worker A"]
    B --> C2["Consumer worker B"]
    B --> C3["Consumer worker C"]
    B --> C4["Consumer worker D"]
    C1 --> D[("Business DB")]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> R["Commit / reply / acknowledgment"]
```

If backlog is left unbounded, within minutes the system can retain hundreds of thousands of extra items or thousands of chunk messages. Yet **bounding the queue** does not erase a capacity deficit: once full, you need **backpressure**, **admission control**, or an explicit pause/routing policy to avoid losing data.

**Core goal:** Under sustained load, the system must sustain a **useful work completion rate** matching intake; under burst load, buffers absorb the gap only over a finite duration.

### What Does a "Slow" Consumer Mean?

A consumer can be slow because:

1. `ItemProcessor` performs heavy CPU computation.
2. Processor calls a synchronous API with high p95/p99 latency.
3. Writer suffers DB locks, deadlocks, constraint contention, or connection pool starvation.
4. Chunks are too large, commits take too long, and listeners/brokers treat consumers as unresponsive.
5. Effective worker count is lower than configured due to thread pool queues, quotas, CPU throttling, or crashed workers.
6. Some items are **poison messages**, retrying endlessly without completing.
7. Partition data skew: most of the workload lands in a single partition.
8. Workers have already committed, but acknowledgments/replies are delayed or lost; "unacked" does not always mean "unprocessed."

Do not immediately scale out consumers just because queue depth looks high. Identify the true bottleneck and measure **committed items**, not just received items.

## 2. Seven Measurement Concepts to Distinguish

| Concept | Definition | What You Should Not Infer |
| --- | --- | --- |
| **Arrival rate (`λ`)** | Work items entering the queue per second | Does not necessarily equal unique business items |
| **Completion rate (`μ`)** | Work items successfully processed/committed per second | Not poll/receive counts or attempts |
| **Ready backlog** | Messages ready for delivery not yet picked up by a consumer | Excludes work already held by consumers |
| **In-flight / unacked** | Messages delivered/awaiting confirmation, per broker semantics | Does not mean the worker hasn't committed to DB |
| **Consumer lag** | Position/offset delay in a log model like Kafka | Not equivalent to RabbitMQ's ready queue |
| **Backpressure** | Signal or behavior making upstream slow/stop emitting when downstream falls behind | Not merely increasing queue size |
| **Load shedding / admission control** | Rejecting/deferring new intake by policy under overload | Must never silently drop required batch data |

### Ready, Unacked, and Retries Can Live in Many Places

In a message-oriented system, total unfinished work can be split across:

```text
Pending / unconfirmed work may sit in:
  1) broker ready queue
  2) broker delivered but unacknowledged
  3) client prefetch buffer
  4) local executor waiting queue
  5) active worker thread processing
  6) delayed-retry queue / scheduled messages
  7) DLQ / quarantine requiring manual handling
```

**Do not blindly sum** all counts as disjoint sets: broker "unacked" may **include** both the client prefetch buffer and messages actively running. Map out where messages reside and define which sets overlap before aggregating.

### "Received" Is Not "Committed"

A worker might receive a message, push it to a local queue, and ack immediately. If the JVM dies before writing to the business DB, the broker cannot redeliver that work under the chosen acknowledgment policy. Conversely, a worker may **commit the DB successfully and crash before broker ack**, leading to redelivery and reprocessing.

Therefore, **receive rate** and **ack rate** are only protocol indicators; the ultimate KPI is usually **business-committed throughput**, reconciled by business key.

## 3. Basic Formulas: How Fast Does Backlog Grow?

Over an interval where units are defined consistently:

```text
lambda = new work items entering the backlog per second
mu     = work items completing and leaving the backlog per second
Q(t)   = backlog at time t

dQ/dt  ≈ lambda - mu

If lambda > mu: backlog grows.
If lambda = mu: backlog stays roughly steady in an ideal model.
If lambda < mu: backlog can drain gradually.
```

This is a **fluid approximation model**. In real systems, arrivals and completions occur in batches, workers have service-time distributions, and retries/redeliveries and timeouts occur. Clarify whether an **item** is a payment, chunk, message, or partition before applying it.

### Example 1 — Backlog Growth

```text
Arrival:    1,200 items/s
Completion:   800 items/s
Delta:        400 items/s

After 5 minutes:
  400 × 300 = 120,000 additional backlog items
```

If each item averages 2 KiB of uncompressed payload, added raw payload alone is roughly:

```text
120,000 × 2 KiB = 240,000 KiB ≈ 234.4 MiB
```

**This is not total actual broker RAM/disk.** Message envelopes, metadata, indexes, replication, serialization, headers, client buffers, and retention can make actual usage much higher. With remote chunking, **one message can hold many items**, so capacity calculations must convert across message counts, chunk sizes, and bytes.

### Example 2 — Queue Hits Its Limit

Suppose a buffer is allowed to hold at most **50,000 items** and starts empty. The deficit is 400 items/s:

```text
T_fill ≈ Q_capacity / (lambda - mu)
       = 50,000 / 400
       = 125 seconds
```

This figure holds only when capacity is measured in the **same unit** and rates stay constant. Upon hitting the limit, the system must **block**, defer the producer, reject requests in a controlled way, or fall back to a bounded durable source; it cannot keep enqueueing into RAM indefinitely.

### Example 3 — Backlog Drain Time

After a peak period, 120,000 items remain in backlog. The source drops to 500 items/s while workers still commit 800 items/s:

```text
Net drain rate = 800 - 500 = 300 items/s
T_drain        = 120,000 / 300 = 400 seconds
```

If arrival stays 1,200 items/s while completion stays 800 items/s, **there is no finite drain time**: the system keeps falling further behind.

## 4. Backlog Count and Backlog Age: Measure Both

A queue with 10,000 messages can be critical if work must finish within 30 seconds, yet completely normal if the overall SLA is several hours. Conversely, a queue with only 20 messages where the oldest has waited 45 minutes can signal stuck consumers.

**Minimum two metrics:**

- **Backlog depth:** count of waiting work units, separating ready from in-flight.
- **Age of oldest actionable work:** how long the oldest unresolved work item has been waiting.

A good dashboard should also display:

```text
arrival_items_per_second
committed_items_per_second
queue_ready_messages
queue_unacked_messages
inflight_chunks
retry_scheduled_messages
oldest_work_age_seconds
worker_active
worker_failures_per_minute
business_output_coverage
```

"Oldest work age" must be defined consistently: either message age in the broker or business work-order age since receipt. If messages are redelivered with fresh timestamps, **broker message age** can look low even while the business work has waited a long time.

### Use Little's Law Only When Appropriate

In **steady state** over the same measurement boundary:

```text
L = lambda × W

L      = average number of work items in that boundary
lambda = steady arrival/departure throughput (items/s)
W      = average time a work item spends in that boundary (s)
```

For example: a steady queue averages 4,000 items with an outflow of around 800 items/s, so average queue wait time is near:

```text
4,000 / 800 = 5 seconds
```

Do not use Little's Law to turn every `Q / current_rate` into "p95 latency," especially when backlog is rising rapidly, poison messages exist, items are dropped/retried, or some consumers are stuck. Measure p95/p99 from actual item/system timestamps within the exact scope.

## 5. Where Does Backlog Accumulate in Spring Batch?

### 5.1. Sequential Local Chunk-Oriented Step

In a standard chunk step:

```text
read -> process -> read -> process -> ... -> write chunk -> commit
```

`ItemReader` and `ItemProcessor` are not inherently **two independent stages** separated by a queue. A slow processor slows down the reader along with it. Hence **read rate ≈ process rate** across the step does not prove the pipeline is healthy or bottleneck-free.

To find the root cause, measure:

- Duration of `read()`, `process()`, and `write(Chunk)`.
- Transaction/commit duration and `JobRepository` updates.
- CPU, heap/GC, DB pool, lock waits, external API latency.
- Input rate and **business committed rate** in the same window.

**Do not** insert an unbounded queue between reader and processor just to inflate measured read rate. That can turn a naturally bounded bottleneck into an `OutOfMemoryError` risk or checkpoint loss on crash.

### 5.2. Multi-Threaded Step

Adding a `TaskExecutor` to a chunk-oriented step lets multiple chunks progress in parallel. Yet each chunk still flows through read/process/write under its step model; **Spring Batch does not turn reader and processor into two queue-linked microservices**.

```mermaid
flowchart TD
    S["One StepExecution"] --> E["Bounded TaskExecutor"]
    E --> A["Thread A: read → process → write"]
    E --> B["Thread B: read → process → write"]
    E --> C["Thread C: read → process → write"]
    A --> DB[("Sink DB / JobRepository")]
    B --> DB
    C --> DB
```

Here, overload can come from the **executor waiting queue**, DB connection pool, or active open transactions. When raising thread count, check thread safety and restarts: `@StepScope` binds to `StepExecution`—**it does not create a separate reader per chunk thread**.

A `ThreadPoolTaskExecutor` with a bounded queue capacity does not automatically produce the desired backpressure; when full, the rejection policy or caller-thread execution determines the outcome. Understand how **Step/PartitionHandler** handles rejections and rollbacks.

### 5.3. Local Partitioning

The manager splits input into separate worker `StepExecution` instances, usually running on a bounded executor. Backlog may consist of **partitions waiting for threads**, though unstarted workers have not necessarily emitted broker messages.

The goal is keeping active partitions aligned with CPU/DB pools. Setting a huge `gridSize` can spawn many StepExecutions and metadata overhead without guaranteeing higher throughput.

### 5.4. Remote Partitioning

The manager sends **StepExecution execution requests** to worker processes over a transport. Workers typically **run their own readers** using each partition's `ExecutionContext`. Backlog may sit in pending work requests, in-flight workers, or oversized partitions.

**Do not use manager item read counts as arrival rate** for remote partitioning if the manager does not read items. Use partition request rate, worker-start rate, per-partition read/commit metrics, and incomplete partition counts.

### 5.5. Remote Chunking

In remote chunking:

- **The manager holds the ItemReader**, splits items into `ChunkRequest` messages, and dispatches them via middleware.
- **Workers receive chunks**, run processor/writer, and return results/replies per protocol.
- The manager coordinates step completion and metadata/checkpoints.
- The broker can hold pending messages; the manager can hold **in-flight** chunk requests requiring correlation.

```mermaid
flowchart LR
    R["Manager: ItemReader<br/>snapshot / checkpoint"] --> D["Chunk dispatch<br/>request correlation"]
    D --> B[("Broker: ready / unacked")]
    B --> W["Remote workers<br/>process + write"]
    W --> S[("Business sink")]
    W -. "Chunk reply" .-> C["Manager reply tracking"]
    C --> K["Commit / StepExecution state"]
```

**Important:** Not every remote chunking configuration allows the producer to emit unboundedly. Dispatch logic, request/reply mechanics, and step execution resources may already **cap pending chunks**. Measure actual in-flight counts, throughput, and broker metrics before concluding broker backlog is huge. If the manager waits for replies before dispatching more, slow consumers show up as **low manager throughput**, possibly without ready queue growth.

Backpressure here is not only "queue full"; it can be **the manager blocking while awaiting completion**. Optimization must preserve correlation, timeouts, retries, and restartability.

## 6. Limits Form a Chain; the Narrowest Link Usually Wins

A system may have:

```text
Scheduler admission
    -> manager read/dispatch rate
    -> broker capacity / publisher quota
    -> consumer prefetch / in-flight budget
    -> worker executor concurrency
    -> external API / CPU / DB pool
    -> business commit
    -> reply / ack / JobRepository update
```

The downstream constraint sets the pipeline's **effective capacity**. For example, a worker pool has 32 threads while the DB pool offers only 8 connections and each transaction holds a connection for a long time: adding threads may only drive up `pending connections`.

### Why Isn't "Increasing Queue Size" the Fix?

A larger queue absorbs bursts **for longer**, without increasing `μ`. If `λ=1,200` and `μ=800` continuously, even a tenfold larger queue still grows by 400 items/s; you only postpone overload.

Large queues also cause:

- Rising oldest wait time.
- Higher memory/disk and retention costs.
- A huge pile of pending work to drain during rolling deploys.
- Harder reconciliation during retries/stale requests.
- Backlog appearing "fine" until broker disk watermarks or JVM heap run out.

You need to **bound intake** or **add real throughput** by fixing the bottleneck.

## 7. Practical Backpressure Layers

| Layer | Mechanism | Pros | Pitfalls |
| --- | --- | --- | --- |
| **Producer admission** | Work-order quota, rate limit, pausing scheduler | Prevents backlog beyond budget | Must store/re-request deferred work intentionally |
| **Manager in-flight budget** | Cap unconfirmed chunk requests | Controls RAM, broker pressure, timeout fan-out | Never free slots while send/commit outcome is unknown |
| **Bounded application queue** | `ArrayBlockingQueue`, executor queue capacity | Finite backpressure inside one process | Does not replace durable brokers; crashes lose RAM items |
| **Broker QoS** | Consumer prefetch/flow control/publisher confirms | Bounds delivery and protects the broker | Config varies by transport; unacked can still climb |
| **Worker concurrency** | Thread pool, consumer concurrency, semaphore | Bounds API/DB pressure | Over-scaling causes contention and timeouts |
| **Retry budget** | Max attempts, exponential backoff, delayed retry, DLQ | Stops poison messages from hogging workers | Delayed queues also consume resources and need retention |
| **Downstream pool** | JDBC pool, API concurrency limiter | Keeps sink stable | Too small starves throughput; too large overwhelms DB |

**Rule of thumb:** Place limits **before resource consumption occurs**. A bounded queue sitting after the producer has already loaded 20 GB of items into RAM does not solve memory pressure.

## 8. Java Example: Bounded Queue Illustrating Backpressure

This is a **pure Java** model for understanding producer–consumer dynamics, **not a drop-in replacement for Spring Batch remote chunking**. It highlights the difference between blocking a producer and dropping messages.

### 8.1. Producer Enqueues Only into a Finite-Capacity Queue

```java
public record WorkItem(String runKey, long paymentId) {}

BlockingQueue<WorkItem> queue =
        new ArrayBlockingQueue<>(500);

// On a producer thread:
void submit(WorkItem item) throws InterruptedException {
    queue.put(item); // BLOCKS when queue holds 500 items.
}
```

`put` represents **direct backpressure**: the producer must wait for a consumer to take an item. If the producer runs inside an HTTP endpoint needing fast responses or a message listener with strict timeouts, **unbounded blocking is a poor policy**; replace `put` with `offer(item, timeout, unit)` and emit an appropriate overload signal.

```java
boolean accepted =
        queue.offer(item, 200, TimeUnit.MILLISECONDS);

if (!accepted) {
    // Do NOT "drop" the item and pretend it completed.
    // Let upstream retain ownership or retry per backoff/admission policy.
    throw new IllegalStateException("Consumer capacity exhausted");
}
```

This snippet is for an application retaining source ownership. Do **not** assume "throwing an exception means the broker won't lose the message": that depends on the adapter's acknowledgment mode and transaction setup.

### 8.2. Worker Takes Items Without ACKing Upstream Too Early

```java
while (!Thread.currentThread().isInterrupted()) {
    WorkItem item = queue.take(); // BLOCKS when queue is empty.

    try {
        processAndCommit(item);
    } catch (TransientDownstreamException ex) {
        // Route to durable delayed retry or let upstream redeliver
        // per policy. Never re-enqueue endlessly onto this queue.
        handleRetryableFailure(item, ex);
    } catch (PermanentBusinessException ex) {
        // Quarantine/DLQ or fail per business contract.
        handlePermanentFailure(item, ex);
    }
}
```

`processAndCommit`, `handleRetryableFailure`, and `handlePermanentFailure` must be implemented by the application; this is **structured Java pseudocode**, not a runnable end-to-end service. When backed by a broker, acknowledgments/offsets must align with **defined commit boundaries**, not when an item is merely dequeued from local RAM.

**Key detail:** `ArrayBlockingQueue` lives only in RAM. If the process dies, queued items vanish if upstream already ACKed and no replay source exists. Therefore, Spring Batch applications need a replayable data source, durable broker, transactional outbox, or work-order table for recovery; **a bounded RAM queue is not a durable checkpoint**.

## 9. Manager Request/Reply In-Flight Budget

In a request/reply manager–worker model, one **illustrative** way to bound requests lacking terminal results is reserving a slot before dispatch.

### 9.1. Semaphore-Based Budget Limiter

```java
public final class InFlightBudget {

    private final Semaphore permits;
    private final ConcurrentMap<String, Boolean> pending =
            new ConcurrentHashMap<>();

    public InFlightBudget(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        permits = new Semaphore(maxInFlight);
    }

    public boolean reserve(
            String correlationId, Duration maxWait)
            throws InterruptedException {

        boolean granted = permits.tryAcquire(
                maxWait.toMillis(), TimeUnit.MILLISECONDS);
        if (!granted) {
            return false;
        }

        if (pending.putIfAbsent(correlationId, Boolean.TRUE) != null) {
            permits.release();
            throw new IllegalArgumentException(
                    "Duplicate correlationId: " + correlationId);
        }

        return true;
    }

    public void onConfirmedTerminal(String correlationId) {
        if (pending.remove(correlationId) != null) {
            permits.release();
        }
    }

    public int availableSlots() {
        return permits.availablePermits();
    }

    public int pendingCount() {
        return pending.size();
    }
}
```

`reserve` must be called **before sending** a request. When no slot is free, the manager pauses/defers dispatch until capacity opens. `onConfirmedTerminal` should be called only after **a confirmed terminal outcome**, not immediately when the broker accepts the message.

### 9.2. Never Release Slots on Timeout Without Knowing Whether the Worker Committed

Suppose:

1. The manager reserves a slot for `chunk-123`.
2. The broker accepts the request.
3. The worker commits the DB, but the reply is lost.
4. The manager times out.

If the manager **releases the slot and immediately re-emits a new `chunk-123`** without reconciling, two identical requests may run concurrently or the side effect may already be committed unknowingly. A timeout only means **the manager lacks confirmation**, not that the worker failed to commit.

Safe handling requires:

- A stable correlation ID for the logical request.
- Durable `UNKNOWN/TIMED_OUT` status persistence.
- Querying `JobRepository` or the business sink to verify completion.
- Per-item/per-operation idempotency before retrying.
- Bounding requests in unknown states, with alerts/manual resolution paths when overdue.

**Caveat:** The `InFlightBudget` class above is an in-memory demo; it **does not persist pending requests**, implement leader election, distributed semaphores, a request store, or handle late replies after manager restarts. Do not force it into Spring Batch by arbitrarily hacking the `ChunkRequest`/`ChunkResponse` protocol without testing. Use it as a design principle or supplementary guard when infrastructure genuinely requires it, and check built-in flow control in your manager implementation first.

### 9.3. Admission Is Not Acknowledgment

Publishing a message to a broker confirms only **broker acceptance** per publish-confirm policy. Worker **processing and commit** is a separate step; manager **completion recording** is yet another step.

```text
Producer admitted
   != broker stored
   != consumer received
   != worker committed business data
   != manager recorded terminal completion
```

When designing metrics, separate these boundaries so you know exactly where backlog sits.

## 10. Broker Prefetch, Acknowledgments, and Consumer Concurrency

There is no single universal `backpressure=true` flag across all middleware. You must understand your transport and what its metrics mean.

### 10.1. RabbitMQ: Ready Differs from Unacked

RabbitMQ supports consumer prefetch (QoS) to limit unacknowledged deliveries sent to consumers under its policy.

Example:

```text
Prefetch per consumer = 16
Active consumers      = 4

Theoretical upper bound on unacked from prefetch:
  roughly 16 × 4 = 64 deliveries
```

This illustrates a per-consumer configuration; connection/channel settings and framework dispatch mechanics can alter it. **Not every unacked delivery is actively executing**: some sit in consumer/client buffers.

If you raise prefetch to 1,000 while processing each message takes 5 seconds, workers can hold thousands of unacked deliveries. Broker `ready` drops, yet backlog **has not been processed**; it merely moved from ready to unacked.

**What to measure:** `ready`, `unacked`, ack/s, redelivery/s, oldest age, consumer utilization, actual worker committed/s, and reply round-trip time.

### 10.2. Kafka: Consumer Lag Is Not a Ready Queue

Kafka uses partitioned append-only logs and consumer group offsets. Consumer lag is typically expressed as the distance between the **log-end offset** and the **committed/observed consumer position** within the measurement scope.

```text
Consumer group lag (simplified)
    = log-end offsets - consumer group committed offsets
```

Key differences from RabbitMQ:

- Consumers poll records; records remain in the log for the retention period.
- A processed record may **not yet have its offset committed**, keeping lag high.
- Committing offsets before the business transaction and crashing risks **lost processing**.
- Committing the DB and crashing before offset commit can cause **replay**; writers must be idempotent.
- A consumer group's parallelism is capped by **assignable partitions**; adding workers beyond partition count does not scale proportionally.
- Overly slow batch processing can trigger `max.poll.interval.ms` / rebalances; align polling and processing accordingly.

Do not transplant RabbitMQ prefetch, ack, and DLQ patterns verbatim onto Kafka. In Kafka, use partition pause/resume, fetch/poll tuning, bounded handoffs, and appropriate offset-commit policies.

### 10.3. JMS / Spring Integration Adapters

For JMS or Spring Integration inbound/outbound adapters, verify:

- Transaction scope spanning message consumption and business writes.
- Acknowledge mode, transacted sessions, and broker redelivery.
- Listener/container concurrency.
- Error channels, retry advice, DLQ/redelivery policies.
- Max in-flight messages, executor queues, and shutdown behavior.
- Message correlation and reply timeouts for remote chunking/partitioning.

**Never** assume every message-receiving listener automatically triggers broker redelivery if a handler throws: behavior depends on container, transaction, and broker settings.

## 11. Slow Consumers Due to Slow Downstream: Is Adding Workers the Answer?

Adding workers helps only if work is parallelizable and the bottleneck still has headroom.

| Symptom | Hypothesis to Test | First Action to Take |
| --- | --- | --- |
| Worker CPU ~100%, DB spare, independent items | CPU-bound processor | Optimize algorithm; scale workers within core/quota limits |
| Low CPU, high process p99, many HTTP timeouts | External API-bound | Concurrency limiter, batching/caching, timeouts/backoff |
| High DB pool pending, rising lock waits | Writer/DB-bound | Reduce concurrency, batch writes, tune indexes/queries and transactions |
| Broker ready grows, workers idle | Delivery/config/routing error | Check bindings, consumer subscriptions, permissions |
| Low ready, very high unacked | Prefetch too high or stuck workers | Lower prefetch, inspect in-flight/ack latency |
| Rising retry/redelivery rate | Transient errors or poison items | Reduce retry amplification, DLQ, investigate root cause |
| Kafka lag grows on a single partition | Skew/hot key or stalled consumer | Check partition assignment, hot keys |
| Remote chunk manager stops dispatching, slow replies | In-flight/reply handling or slow worker commit | Measure pending chunks, late replies, worker sink |
| Steady queue depth but rising oldest age | Some items stuck, starvation | Track age per cohort, check retries/poison items |
| Throughput rises then drops when scaling | Saturation/contention | Find the sweet spot via benchmarking |

### Simplified Capacity Formula

If each consumer processes an average item in `L` seconds and `C` consumers actually work in parallel:

```text
mu_ideal ≈ C / L   items/second

Example:
  L = 20 ms = 0.020 s
  C = 8
  mu_ideal ≈ 8 / 0.020 = 400 items/s
```

This is a **steady-state estimate**, ignoring connection pools, network, CPU contention, commits, retries, and overhead. If `L` increases as concurrency rises, throughput may not scale linearly with `C`.

With remote chunking, one message can hold `B` items, so message throughput does not translate directly into items/s if chunk sizes vary:

```text
mu_items ≈ mu_chunks × effective_items_per_chunk
```

`effective_items_per_chunk` must account for filters/skips, item sizes, and actual committed items, not just configured `chunkSize`.

## 12. Chunk Size: Higher Throughput or Higher In-Flight Risk?

Suppose a worker processes 100 items/chunk:

- Per-message broker overhead may drop compared to 1 item/message.
- JDBC batching can become more efficient.
- However, a single chunk requires more time, memory, and rollback effort.
- If broker ack deadlines or manager reply timeouts are too tight, large chunks can be retried while workers are still running.
- One chunk containing a poison item can force retries/recovery across many neighboring items.

| Aspect | Small Chunks | Large Chunks |
| --- | --- | --- |
| Request/reply overhead | Higher per item | Usually lower per item |
| In-flight bytes | Smaller per request | Larger |
| Rollback/retry cost | Fewer items replayed | More items affected |
| DB transaction hold time | Usually shorter | Can be longer |
| Broker reply timeout risk | Usually lower | Can be higher |
| Optimal throughput | Depends on CPU/DB/network | Depends on batch effect and limits |

**Do not enlarge chunk size merely because many messages sit in the queue.** If workers are constrained by API quotas or DB lock contention, larger chunks can worsen response times. Measure business throughput, p95 commit latency, retries, reply latency, and peak memory before and after.

## 13. Retry Storms: How Backlog Multiplies Itself

Suppose a source produces 500 new unique items/s, each hitting a transient error and retrying twice on average. If retries enter the same work queue and get counted as messages:

```text
New business items:     500 items/s
Extra retry attempts: 1,000 attempts/s
Total processing demand ≈ 1,500 attempts/s
```

Even if consumers complete 1,000 attempts/s, **the rate of newly committed business work can be very low**. If dashboards only report `processed_attempts/s`, the system creates an **illusion of high throughput**.

### Sound Retry Policy

1. Classify transient vs. permanent errors.
2. Enforce maximum attempts, deadlines, or a retry budget.
3. Use exponential backoff + jitter where infrastructure/adapters support it.
4. Route failed work to a **durable delayed retry channel** instead of spinning in a tight loop.
5. Past the threshold, move to DLQ/quarantine with reason and correlation, and alert.
6. Verify ordering/idempotency before replaying a DLQ.
7. Never use `skip(Exception.class)` to turn infrastructure errors into completed items.

**DLQ does not mean the business item is done.** If a payment must be processed, the job may have to stay FAILED/unpublished until every DLQ item is resolved per policy.

### Avoiding Head-of-Line Blocking

A poison message causing a consumer to retry 100 times immediately can tie up a thread and block healthy items. On partition/order-sensitive streams like Kafka, skipping or offloading a record to a retry queue can alter ordering guarantees. Design around business keys and delivery ordering before introducing asynchronous retries.

## 14. Ack, Transactions, and Idempotency: Recovering From Backlog Without Losing Items

There are three key milestones:

1. Consumer receives work.
2. Business side effect commits.
3. Broker ack/offset is recorded or manager receives reply.

These **do not always sit inside a single distributed transaction**.

### Failure Windows

| Failure Point | Possible Outcome | Safeguard |
| --- | --- | --- |
| Crash **before DB commit**, unacked | Broker can redeliver; no duplicate output yet | Rollback and proper retry/restart |
| DB committed, crash **before ack** | Message may be redelivered | Unique business key/idempotency |
| Ack/offset before DB commit, then crash | Item may not be redelivered even though unwritten | Never ack early; use proper transactions/outbox |
| Worker commits, manager loses reply | Manager thinks incomplete; may timeout/replay | Correlation, idempotent sink, reconciliation |
| Manager restarts, in-memory pending chunk IDs lost | Unclear in-flight ownership | JobRepository/broker state + runbook |
| Consumer times out while DB transaction still runs | Two attempts may write concurrently | Fencing/ownership policy, unique constraints |
| Durable broker expires TTL before processing | Work disappears per retention/expiry | Size retention, audit, alerts, explicit policy |
| Queue full and producer silently drops | Silent item loss hard to detect | Fail-fast/park producer, durable work order |

### SQL Unique Key for Business Output

```sql
CREATE TABLE normalized_payment (
    run_key         varchar(160) NOT NULL,
    payment_id      bigint NOT NULL,
    operation_ver   varchar(40) NOT NULL,
    payload_hash    varchar(64) NOT NULL,
    net_amount      numeric(18,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id, operation_ver)
);
```

A PostgreSQL writer might use:

```sql
INSERT INTO normalized_payment
    (run_key, payment_id, operation_ver, payload_hash, net_amount)
VALUES
    (:runKey, :paymentId, :operationVer, :payloadHash, :netAmount)
ON CONFLICT (run_key, payment_id, operation_ver) DO NOTHING;
```

That key stays stable across **retries/restarts of the same JobInstance**. Do not use `JobExecutionId` or a broker delivery tag as the sole idempotency key because they can change on reruns.

**Caution:** `DO NOTHING` only prevents duplicate rows. If the same business key is replayed with a different `payload_hash`, SQL will **silently keep the old row**. Production systems must detect mismatches (via transaction/query/constraint or reconciliation), raise an error, and investigate snapshots/versions. Never trade data integrity just to drain backlog.

### Outbox and Inbox

For side effects outside the database, one pattern is:

- Writer commits business data and an **outbox event** in the same DB transaction.
- An independent publisher forwards outbox records to the broker with retries and deduplication.
- Consumers maintain an **inbox/processed-message key** to handle duplicate deliveries.
- The job does not treat "publisher enqueued" as business completion until defined by the business contract.

Outbox/inbox shrinks failure windows yet still requires terminal state definitions, deduplication, and reconciliation; it does not magically deliver system-wide exactly-once unless every downstream participant supports it.

## 15. Backpressure and Restart/Checkpoint in Spring Batch

In a chunk-oriented step, `StepExecutionContext` typically stores reader/writer progress persisted by the framework around commit points. With remote chunking, the manager reads input and drives the step while workers write output in separate processes/resources.

**Consequently:**

- If the manager has read/dispatched chunks without worker confirmation, you cannot rely on the in-memory reader position alone to treat items as finished.
- When a job fails (`FAILED`) and restarts, the same chunks/items can reappear due to rollback/replay.
- If a producer blocks while already holding a long transaction, lock waits and timeouts can worsen.
- `JobInstance` must keep identifying params, snapshots, and run keys stable; generating a new `run.id` to bypass restart errors can re-read the entire input.
- Workers should enforce idempotency per business key, independent of attempt IDs.
- A `JobRepository` status of `STARTED` after a process crash does not prove workers have stopped. Inspect in-flight work, DB writes, and message lifecycle.

### Never Treat an In-Memory Queue as the Sole Checkpoint

Suppose a worker receives 50 messages, ACKs upstream, and drops them into a 1,000-element local queue. If the process dies, all 50 messages can be lost. `ArrayBlockingQueue` is useful for bounding memory, but **does not make state durable**.

Anchor ownership on a durable source, ACK the broker only after commit, or persist work orders/inboxes transactionally. With remote partitioning, `StepExecutionContext` tracks partition boundaries and reader state for recovery; with remote chunking, request/reply correlation and manager checkpoints determine what must be replayed.

## 16. Measuring Bottlenecks with Micrometer/Prometheus

The metrics below are **application-level suggestions**, not mandatory default series names from Spring Batch or brokers:

| Logical Metric | Type | How to Interpret |
| --- | --- | --- |
| `batch_work_arrived_total` | Counter | New work items or chunks entering the monitored scope |
| `batch_work_committed_total` | Counter | Successfully committed business work, excluding retry attempts |
| `batch_work_attempted_total` | Counter | Total processing attempts (including retries) |
| `batch_work_failed_total` | Counter | Errors grouped by class/cause |
| `batch_work_redelivered_total` | Counter | Redeliveries, not necessarily new business items |
| `batch_queue_ready` | Gauge | Broker/application ready queue in a scope |
| `batch_queue_unacked` | Gauge | Broker delivered-but-unacked in a scope |
| `batch_inflight_chunks` | Gauge | Manager requests awaiting terminal confirmation |
| `batch_oldest_work_age_seconds` | Gauge | Age of oldest unresolved work |
| `batch_worker_active` | Gauge | Worker threads actively processing |
| `batch_worker_commit_seconds` | Timer/Histogram | Write + commit time at the defined boundary |
| `batch_job_recovery_seconds` | Timer | From failure detection to recovery completion |

### Example Rate Queries (When Series Are Exported Under These Names)

```promql
# Arrival rate, in work items/s:
sum(rate(batch_work_arrived_total[5m]))

# Committed business rate:
sum(rate(batch_work_committed_total[5m]))

# Attempt amplification:
sum(rate(batch_work_attempted_total[5m]))
/
clamp_min(sum(rate(batch_work_committed_total[5m])), 0.001)

# Backlog trend, valid only when counters share the same boundary/unit:
sum(rate(batch_work_arrived_total[5m]))
-
sum(rate(batch_work_committed_total[5m]))
```

**Do not copy metric names assuming they are framework defaults.** You must configure instrumentation exporters and verify actual series names on your metrics endpoint. If the arrival counter measures **chunks** while the committed counter measures **items**, subtracting them is meaningless.

### Controlled Labeling

Use bounded-cardinality labels:

```text
job_name
step_name
consumer_role
queue_name
outcome
exception_family
worker_pool
```

Do not put `paymentId`, `JobExecutionId`, `runKey`, or random request correlation IDs into **every time series**. High-cardinality tags can turn monitoring itself into a bottleneck. Keep per-execution/per-item details in structured logs, traces, and audit DBs.

### Why Broker Metrics Alone Are Not Enough

- Low ready count can result from high prefetch, not fast consumer completion.
- Rising unacked can stem from slow worker processing or misconfigured acks.
- High Kafka lag can mean uncommitted offsets even after DB writes, not necessarily unprocessed work.
- Rising retry attempts/s can mask low committed business/s.
- Low remote-chunk manager pending count can happen when dispatch is blocked, while throughput still misses SLA.

**Minimum metric set:** arrivals, business commits, retries/redeliveries, ready/in-flight, oldest age, active workers, and downstream latency.

## 17. Alert on Trends, Not Just a Single Depth Threshold

Suppose a system has a 10-minute SLA per work item. Illustrative operational policy:

| Signal | Severity | Suggested Action |
| --- | --- | --- |
| Arrival > committed for 10 consecutive minutes | Backlog growth warning | Isolate consumer/DB bottleneck |
| Oldest actionable work age > 5 minutes | Pre-SLA warning | Check slow/poison workers, consider admission throttling |
| Oldest age > 10 minutes | SLA breach | Trigger runbook, prioritize recovery |
| Broker bytes/quota > 80% | Capacity warning | Throttle producer, expand retention/disk deliberately |
| High unacked, low ready | Not necessarily healthy | Inspect prefetch, stuck consumers |
| Retry amplification > 3 in window | Errors/poison may dominate | Backoff, DLQ, investigate failure |
| Business committed rate ≈ 0 while ready > 0 | Critical | Check consumer availability/DB outage |
| Kafka lag rises on exactly 1 partition | Skew/stuck consumer | Inspect assignment, hot keys, ordering |

These thresholds **are only examples**, not universal recommendations for every SLA. Derive thresholds from baselines, business requirements, broker capacity, and incident response times.

**Alert on two dimensions:** backlog size and **backlog age**. Even a shallow queue with very old messages can constitute a severe breach.

## 18. Tuning in Order: Consumer, Broker, Producer

### Step 1 — Validate Measurement Data

Confirm units (item, chunk, or message), same run/snapshot, and same time window. Separate unique business work from attempts/retries.

### Step 2 — Check Whether Consumers Are Healthy

Inspect CPU, GC, thread dumps, DB pool pending, API timeouts, lock waits, queue ack rate, oldest age, and dead-letter counts. If workers sit idle while broker ready grows, the issue may be bindings/consumer subscriptions rather than too few workers.

### Step 3 — Find the Sink's Throughput Ceiling

If the DB commits 800 items/s with 8 workers and drops to 700 when raised to 16, optimize DB/transactions/indexes/locks instead of adding more consumers.

### Step 4 — Bound In-Flight / Prefetch

Keep total dispatched-but-unfinished work within budget, including retries and client buffers. Prefetch should be high enough not to starve workers, yet not so high as to hide backlog in `unacked` and hinder graceful shutdown.

### Step 5 — Apply Upstream Backpressure

When buffers near capacity, defer creating new work; return busy/retry-after for optional requests, or let a scheduler keep durable work orders for later. Never silently drop accounting data.

### Step 6 — Budgeted Retries and DLQs

Replace hot retry loops with backoff/jitter/attempt caps. Maintain a DLQ and audit trail so unresolved business items are tracked; never mark a Job `COMPLETED` if the contract forbids skipping.

### Step 7 — Scale Incrementally and Benchmark

Test 2, 4, and 8 consumers step-by-step on the same snapshot and load; measure committed throughput, p95 commit, queue age, recovery behavior, and resource contention. Stop scaling up when throughput stops improving or retries/rollbacks rise.

### Step 8 — Test Restarts and Late Replies

Before deploying to production, test consumer/manager crashes at ack/commit boundaries; verify business output coverage and idempotency.

## 19. Illustrative Benchmark: Big Queues Do Not Mean High Throughput

Table numbers are **hypothetical** for reading practice:

| Configuration | Consumers | Prefetch/msg | Peak Broker Ready | Committed items/s | p95 DB commit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 2 | 8 | 30,000 | 450 | 80 ms |
| More workers | 4 | 8 | 16,000 | 820 | 110 ms |
| More workers | 8 | 8 | 12,000 | 950 | 270 ms |
| Heavy scale-out | 16 | 32 | 5,000 | 890 | 900 ms |
| 8 workers + moderate prefetch | 8 | 12 | 10,000 | 970 | 190 ms |

At 16 workers, broker ready looks low, yet DB commit p95 spikes sharply and committed throughput drops. Some work simply shifted to unacked. **Never conclude the 16-worker setup is best just because the ready queue is low.**

When comparing benchmarks, keep constant:

- Input snapshot, item size distribution, filter/skip ratios.
- Broker durability/replication, ack/commit semantics.
- Database schema/indexes, connection pool, and quotas.
- Partition counts, concurrency, chunk size.
- Failure/retry injection and cleanup procedure between runs.
- Business output invariants and JobInstance state.

## 20. Testing Backlog and Recovery

### 20.1. Unit Test: Bounded Queue Rejects Beyond Capacity

```java
@Test
void boundedQueueReportsCapacityExhaustion() throws Exception {
    BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);

    assertTrue(queue.offer(10));
    assertTrue(queue.offer(20));

    boolean accepted =
            queue.offer(30, 50, TimeUnit.MILLISECONDS);

    assertFalse(accepted);
    assertEquals(2, queue.size());

    assertEquals(10, queue.take());
    assertTrue(queue.offer(30));
}
```

This test verifies **in-memory queue behavior**; it does not prove Spring Batch restarts or broker durability.

### 20.2. Unit Test: In-Flight Budget

```java
@Test
void inflightBudgetReleasesOnlyOnConfirmedCompletion()
        throws Exception {

    InFlightBudget budget = new InFlightBudget(2);

    assertTrue(budget.reserve("chunk-1", Duration.ZERO));
    assertTrue(budget.reserve("chunk-2", Duration.ZERO));
    assertFalse(budget.reserve("chunk-3", Duration.ZERO));

    // Transport timeout is not terminal completion.
    assertEquals(0, budget.availableSlots());

    budget.onConfirmedTerminal("chunk-1");

    assertEquals(1, budget.availableSlots());
    assertTrue(budget.reserve("chunk-3", Duration.ZERO));
    assertEquals(0, budget.availableSlots());

    // Duplicate reply must not release a permit twice.
    budget.onConfirmedTerminal("chunk-1");
    assertEquals(0, budget.availableSlots());
}
```

Demonstrates the rule against releasing slots on retries/duplicate replies, though it **does not yet persist across crashes** or resolve ambiguous publish/timeout states. Real usage needs a request store, terminal state definitions, and a recovery coordinator.

### 20.3. Test: Slow Consumer Building Backlog

In an async producer/consumer test with a bounded queue:

1. Producer emits roughly **100 work items/s**.
2. Consumer processes only roughly **60 work items/s**.
3. Queue capacity is 50 items, no silent drops.
4. Verify the producer blocks or receives an overload outcome per policy when the queue fills.
5. After stopping the producer, consumers drain the queue to 0 and all committed business keys are present.
6. Compare measured arrival/completion rates and backlog trend; allow tolerance since scheduler/thread timing is not exact to the millisecond.

**Do not simulate by sleeping inside a production processor.** Use a fake worker and controlled clocks/test synchronization.

### 20.4. Test: Failure After Commit Before Ack

With a real broker (e.g., Testcontainers and the corresponding adapter):

1. Send a chunk/item with a stable business key.
2. Worker commits output to the DB.
3. Inject a failure/crash before final acknowledgment or reply.
4. Broker redelivers/retries per policy; worker may run again.
5. Verify business output has only one valid row/operation, not overwritten with stale/wrong payload.
6. Verify manager/JobExecution state and recovery follow the protocol.

Testing only with a fake in-memory queue cannot prove broker redelivery, transactions, and publisher confirms work properly.

### 20.5. Test: Manager Timeout While Worker Still Runs

- Use a barrier so the worker pauses after starting its transaction.
- Manager times out while the worker has not been confirmed dead.
- Verify no unprotected duplicate job/partition is dispatched automatically.
- Exercise late worker completion and late replies.
- Reconcile `JobRepository`, business sink, and correlation.
- Allow restarts only per defined runbook and idempotency guarantees.

### 20.6. Test: Retry Storm and DLQ

Create one poison item that always fails alongside 99 valid items. If policy allows at most 3 attempts:

- The poison item does not loop endlessly back into the ready queue.
- The system records one DLQ/quarantine entry with reason and business key.
- Valid items still commit without starvation.
- Final job status/reporting matches policy: either `FAILED`, or `COMPLETED` with skip/quarantine only when business rules allow.
- Never claim all inputs succeeded just because queue depth returned to 0.

## 21. Runbook When Backlog Spikes Suddenly

1. **Scope the incident:** job/step, work-order key, broker queue/group, start time, SLA, affected snapshot, and data source.
2. **Measure over the same window:** arrival rate, committed rate, ready/unacked/in-flight, oldest age, redeliveries, DLQ, and active workers.
3. **Classify:** genuinely slow consumers, missing consumers, poison messages, DB/API overload, overly high prefetch, manager awaiting replies, or mismatched metric units.
4. **Inspect in-flight:** identify which workers are committing and which acks/replies are ambiguous; never assume timeout means uncommitted.
5. **Protect downstream:** reduce concurrency if DB locks/pools are congested; prevent retry storms from worsening the incident.
6. **Apply backpressure early:** pause schedulers/publishers or cap admissions; mandatory work must reside in a durable source.
7. **Isolate poison items:** quarantine/DLQ per policy; never silently skip mandatory items.
8. **Add capacity safely:** scale consumers when CPU/API/DB have headroom, without exceeding Kafka partitions or infrastructure quotas.
9. **Reconcile after stabilizing:** expected vs. committed business keys, payloads/versions, duplicates, missing items, unresolved DLQ items.
10. **Recover the job:** if `JobExecution` is `FAILED`/`STOPPED`, restart the **same JobInstance** after resolving in-flight workers; do not add a new identifying `run.id` to bypass metadata.
11. **Record the postmortem:** peak backlog timestamp, root cause, triggered guardrails, time-to-drain, any lost/duplicate business actions, and systemic fixes.
12. **Regression test:** overload, backpressure, broker redelivery, process crash, and late replies on the real architecture.

## 22. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Consumers are slow, so make the queue infinite" | Latency/OOM/disk exhaustion without higher throughput | Bounded buffers + capacity/admission control |
| "Ready queue dropped, so processing is done" | Prefetch shifted work into unacked | Monitor ready, unacked, and commits/s together |
| Ack immediately on placing into RAM queue | Crash loses items | Ack at durable commit boundaries |
| DB commit then crash before ack without dedup | Redelivery creates duplicates | Business-key idempotency/inbox |
| Timeout proves the worker didn't commit | Two attempts write the same data | Correlation + reconciliation |
| Scale consumers infinitely | DB pool/locks/API quota saturate | Tune to the bottleneck; cap concurrency |
| Huge prefetch to "drain" broker ready | Hidden backlog, uneven distribution | Size prefetch to service time |
| Immediate infinite retries | Retry storm, starvation | Backoff + attempt caps + DLQ |
| Using attempts/s as committed throughput | Illusion of progress | Business-committed metric |
| Using `StepExecution.writeCount` as newly INSERTed rows | Inaccurate under UPSERT/rollback | Reconcile SQL business sink |
| Adding queue between reader/processor and dropping ItemStream | Loses checkpoint/restart semantics | Preserve stream lifecycle, durable ownership |
| Using `JobExecutionId` to dedupe worker output | ID changes on restart | Stable runKey + business item ID |
| Reading queue depth in different units than process rate | Broken backlog math | Normalize item/chunk/message units |
| Scaling Kafka consumers past partition count | Zero extra useful parallelism | Check partition assignment and lag skew |
| Moving poison items to DLQ and marking job complete | Masks missing data | Accurate business status and auditing |
| Ignoring late replies in remote chunking | Wasteful replay, inconsistent state | Correlation, timeout policy, reconciliation |
| Changing snapshot/partition map between restarts | Missing/duplicate items | Freeze input/plan per JobInstance |

## 23. Production Implementation Checklist

- [ ] Defined consistent **units** for arrivals, completions, and backlog: item, chunk, message, or partition.
- [ ] Know bounds for broker ready, unacked, client buffers, executor queues, and manager in-flight.
- [ ] Measure **oldest actionable work age** and backlog trend, not just queue depth.
- [ ] Process-local queues are bounded; producers explicitly block/reject/defer instead of silently dropping.
- [ ] Mandatory work is durably persisted before ACKing upstream or relinquishing ownership.
- [ ] Understand broker semantics: RabbitMQ prefetch, Kafka offsets/lag, or JMS transaction/ack modes.
- [ ] Concurrency is sized for CPU, DB pool, API quotas, and measured throughput.
- [ ] Retries classify errors, use backoff, max attempts, DLQ/quarantine, and auditing.
- [ ] Per-business-key idempotency exists and detects payload mismatches on redelivery.
- [ ] For remote chunking, manager reader, in-flight dispatch, worker commit, and replies are separated.
- [ ] For remote partitioning, worker readers/`StepExecution` are measured separately; manager does not report item read rates.
- [ ] `StepExecutionContext` and `ItemStream` maintain exact checkpoint boundaries.
- [ ] Same `JobInstance` keeps identifying params, snapshot, run key, and partition plan immutable across restarts.
- [ ] Manager timeouts do not assume workers stopped; drain/fencing/reconciliation mechanisms exist.
- [ ] Tested bounded queues, slow consumers, post-commit/pre-ack failures, late replies, and poison items.
- [ ] Dashboards show arrivals/s, committed/s, retries, queue ready/unacked, lag age, active workers, and DB p95.
- [ ] Scaling decisions follow benchmarks on identical snapshots, not raw worker counts.
- [ ] Before publishing results, reconcile committed business keys, remaining DLQ items, and in-flight worker state.

## 24. Self-Check Questions

**1. A producer emits 1,000 items/s and consumers complete 700 items/s. How much does backlog grow after 10 minutes without backpressure?** Roughly `(1,000−700)×600 = 180,000 items`, assuming constant rates, no drops, and matching units.

**2. The ready queue drops from 20,000 to 2,000—does that guarantee 18,000 work items were processed?** No. Work may have moved to unacked/client prefetch or DLQ, or metrics may use different boundaries; check committed rate and age.

**3. Why doesn't increasing queue size make consumers faster?** A queue only adds buffering; it does not increase service capacity `μ`. If arrivals persistently exceed completions, backlog still grows.

**4. If a worker commits the DB and crashes before broker ack, what can happen?** The message may be redelivered; reprocessing must be idempotent by business key.

**5. In a sequential chunk step, does `read rate ≈ process rate` prove the processor isn't slow?** No. The reader has to wait for the processor; measure per-stage latency, writer/commit times, and resource usage.

**6. Do remote partitioning and remote chunking accumulate backlog in the same place?** No. Remote partitioning dispatches `StepExecution`s and workers read independently; remote chunking has the manager read and dispatch chunk requests while workers process/write.

**7. Does setting a very high RabbitMQ prefetch make backlog disappear?** No. Broker ready may drop while unacked/client buffers rise, simply holding pending work elsewhere.

**8. Is Kafka group lag equal to RabbitMQ ready messages?** No. Kafka lag is based on offsets and partitioned logs; understand offset commits and processing policies.

**9. Do an empty DLQ and empty queue prove every business item completed?** Not enough. Early acks, lost side effects, stale in-flight work, or items in a retry store could still exist; reconcile the business sink.

**10. When should you add workers?** When profiling shows consumers are CPU-bound or downstream capacity has spare headroom, and benchmarks confirm committed throughput rises without runaway retries/rollbacks/latency.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, remote chunking, partitioning, and worker coordination.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): read/process/write, commit intervals, and transactions.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close` and checkpointing.
- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): job/step metrics and observability.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, adapters, error handling, and message flows.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): QoS, prefetch count, and unacked deliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing delivery acks from publish confirmations.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): poll/offset/concurrency behavior.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counters and interpreting rates.
- [Prometheus — Query Functions: rate](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate): counter rates over time windows.

**Key takeaway:** **Slow consumers build backlog whenever work intake exceeds business completion rate; enlarging queues only delays overload without adding capacity.** The right design **measures in consistent units and windows**, bounds in-flight work, applies upstream backpressure, controls retries, and scales consumers only when downstream has headroom. For parallel/distributed Spring Batch, take special care to protect **checkpoints, acknowledgments/replies, idempotency, restarts, and reconciliation**: an empty queue or a `COMPLETED` `StepExecution` alone does not prove every business item was processed exactly once.
