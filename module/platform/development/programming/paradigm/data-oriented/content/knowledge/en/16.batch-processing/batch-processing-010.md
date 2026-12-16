# Controlling Input Queues and Batch Processing Rates

## Objectives and Scenario

In **Data Oriented Programming**, a data-processing flow is more than "read an array and run a loop." Real-world data arrives continuously from HTTP endpoints, sensors, event queues, or databases. When arrival rates exceed processing capacity, pending records pile up. Batching too many records at once can amortize infrastructure call costs yet inflates per-record wait latency. Running too many concurrent batches can self-inflict saturation on downstream databases or services.

The topic **"Controlling Input Queues and Batch Processing Rates"** sits at the intersection of **data contracts, ownership, bounded state, backpressure, and performance**. We will build a clear model for each stage instead of assuming higher `batchSize` or more workers always speeds things up.

After this lesson, you can:

1. Distinguish **arrival rate**, **successful service throughput**, **queue depth**, **in-flight count**, and **end-to-end latency**.
2. Estimate backlogs when traffic exceeds service capacity, compute queue bounds, and explain why **backpressure** is mandatory.
3. Pick batch-closing triggers using **record count, byte size, and max wait time** aligned with latency requirements.
4. Design a pipeline comprising **bounded queue → batch acquisition → controlled write/process → acknowledge or retry**.
5. Explain why **ACKs, retries, idempotency, dead-letter queues**, and per-key ordering are correctness concerns, not purely operational ones.
6. Use a TypeScript simulation to model bounded queues and batch leases without mixing pure computations with I/O mechanics.
7. Design measurements for throughput, latency, backlog, memory, and errors; relate them to AoS/SoA, ECS, cache locality, batching, and SIMD where relevant.

> Examples use simplified measurement records rather than production message brokers. Rates, batch sizes, bandwidth, and timing numbers in this lesson are **hypothetical for explanation**, not hardware-measured benchmarks.

## 1. Never Equate a Queue with an Unbounded Array

An **ingress queue** holds records accepted by the system that have not yet finished processing. It may live in RAM, on disk, inside a dedicated broker, or in a database. An "unbounded" queue is usually just a queue **whose limits were never declared**: eventually it exhausts memory, disk, or operational headroom.

States to keep separate:

| State | Meaning | Can be lost on process crash? |
| --- | --- | --- |
| **Arriving** | Request/event not yet accepted by the system | Depends on sender and protocol |
| **Queued/waiting** | Queue accepted the record, not yet assigned to a worker | Lost if stored purely in RAM |
| **In-flight** | Checked out by a worker, not yet confirmed complete | Needs lease/timeout/recovery if worker dies |
| **Committed/ACKed** | Output persisted per contract and delivery system confirmed | Durability depends on sink |
| **Retrying** | Transient failure waiting for retry | Needs attempt caps and backoff policy |
| **Quarantined (DLQ)** | Unprocessable after retry policy | Needs tracing, classification, and replay path |

**ACK** confirms completion to the messaging system; `queue.shift()` on an in-RAM array **is not a durable ACK**. In real systems, messages redeliver if a worker dies after committing outputs but before ACKing. Sinks must therefore remain correct under duplicate delivery.

### Responsibility Diagram

~~~mermaid
flowchart LR
    P["Producer / HTTP / devices"] --> V["Contract validation"]
    V --> Q["Bounded queue / broker"]
    Q --> L["Acquire & form batch"]
    L --> W["Workers: concurrency limit"]
    W --> S["Sink: conditional / idempotent write"]
    S --> A["ACK after commit"]
    W --> R["Delayed retry"]
    R --> Q
    W --> D["DLQ / permanent-error quarantine"]
    Q --> B["Backpressure to producer"]
~~~

The diagram shows **logical paths**; partial-failure batches may require per-record acknowledgments instead of whole-batch ACKs. Production brokers also add lease/visibility timeouts, partitions, and explicit offset-commit rules.

## 2. Arrival Rate, Service Rate, and Backlog

Let:

- `λ` (*lambda*): average incoming records per second (**records/s**).
- `μ` (*mu*): sustainable **successful completion rate** under current conditions (**records/s**).
- `Q(t)`: queued records waiting at time `t`.
- `I(t)`: in-flight unACKed records.
- `C`: total concurrent records the system accepts responsibility for, counted over `Q + I` per contract.

Over an interval `Δt` before hitting capacity bounds, a rough model is:

\[
Q(t + \Delta t) \approx
\max(0,\ Q(t) + (\lambda-\mu)\Delta t).
\]

This is an **average-rate model**, capturing neither instantaneous spikes, individual messages, nor service-time variance. It assumes consistent units and relatively steady averages over the interval.

Cases:

- If `λ < μ` long-term under stable service conditions, the system **can** drain backlogs; that does not guarantee low latency, since bursts and variable service times still occur.
- If `λ ≈ μ`, almost no headroom exists; one spike or slow sink hiccup balloons the queue.
- If `λ > μ` persistently, backlog grows. No finite buffer absorbs load exceeding capacity **forever**.
- If `μ` drops as queues grow (GC, connection contention, timeouts), overload can trigger a throughput death spiral.

### Example: Traffic Burst Followed by Normal Load

Suppose a pipeline sustains **600 records/s**.

- For 30 seconds, arrival rate jumps to **900 records/s**.
- Starting from zero backlog, queued items grow by roughly:

\[
(900-600)\times30 = 9{,}000\ \text{records}.
\]

- Traffic then returns to **400 records/s**.
- While workers still complete 600 records/s, backlog drains at net `600 - 400 = 200` records/s.
- Ideal time to drain all 9,000 queued records:

\[
9{,}000 / 200 = 45\ \text{seconds}.
\]

**45 seconds** is **ideal backlog-drain time**, not individual message latency. Any given record's wait depends on queue position, worker count, batch size, retries, and priority rules.

With a 12,000-record queue limit, this burst fits numerically (leaving 3,000 slots spare, omitting in-flight and extra buffers). Yet **if the burst lasts longer or the sink slows**, the queue still fills.

## 3. Little's Law: Relating Queue Depth to Wait Time

In a **stable system observed over sufficient time**, Little's Law states:

\[
L = \lambda W.
\]

Where:

- `L`: average units inside the **system boundary under study**.
- `λ`: average throughput traversing that boundary.
- `W`: average time a unit spends inside that boundary.

When inspecting just the **waiting queue**, use `L_q` and `W_q`. Across the full pipeline from acceptance to completion, include in-flight items and service duration. Never treat `L_q` as end-to-end latency while ignoring execution stages.

For instance, a steady system completing **500 records/s** where records wait **2 seconds** on average before worker pickup has an average queue depth of:

\[
L_q = 500 \times 2 = 1{,}000\ \text{records}.
\]

This connects **averages**: it does not claim every record waits 2 seconds, nor predict `p99` during bursts. In overloaded systems with growing backlogs, steady-state assumptions break down.

**Takeaway:** queue depth must be read alongside **oldest queued item age** and latency percentiles. A depth of 1,000 records is healthy at 100,000 records/s yet alarming at 10 records/s.

## 4. Backpressure: Controlling Accepted Responsibility

**Backpressure** signals or forces senders to **slow down, pause, or accept rejections** when processing lacks capacity. It operates across multiple layers:

- HTTP APIs rejecting/throttling with `429 Too Many Requests` or `503 Service Unavailable` per cause and contract, optionally with `Retry-After`.
- Broker consumers pausing fetches, lowering prefetch counts, or capping in-flight messages.
- Streaming pipelines using pull *demand* or credit windows.
- File/stream readers pausing reads while internal buffers remain busy.
- In-process producers advancing only while buffers have free slots.

Not every producer can slow down. Fixed-rate sensors may not wait; those pipelines need policies for **durable buffering, sampling, downsampling, quarantine, or metered rejection** based on data criticality.

### Policies When Queues Fill

| Policy | Mechanism | Fit / caution |
| --- | --- | --- |
| **Bounded wait** | Producer waits until space frees, with timeout/cancel | Works when protocols support backpressure without holding infinite resources |
| **Explicit rejection** | Return retryable error | Producer retains data; needs bounded retries |
| **Spill to durable storage** | Offload backlog to disk/broker | Must bound disk usage and I/O impact |
| **Drop newest** | Discard incoming records | Only when contracts allow sample loss and losses are metered |
| **Drop oldest** | Evict stale items for fresh data | Fits some live dashboards; **unacceptable** for audits/transactions |
| **Coalesce/aggregate** | Merge same-key updates or compute running totals | Only when merging preserves semantics, timestamps, and order |
| **Isolate noisy sources** | Throttle per tenant/producer | Prevents one source from starving others |

**No single overflow policy fits all data.** Payment or transaction events demand durability, retries, and explicit errors; telemetry temperatures feeding a live chart may allow dropping samples per published rules. Conflating the two creates subtle business bugs.

### Bound by Bytes, Not Just Record Count

A queue of 10,000 tiny records differs vastly from 10,000 multi-megabyte payloads. Track:

- `maxPendingItems`: waiting messages.
- `maxInFlightItems` or active batches.
- `maxBufferedBytes`: bytes held across queues and buffers.
- Max size of **a single** message.
- Overhead from objects, metadata, strings, GC, serialization, and intermediate copies.

For 12,000 payloads averaging **2 KiB**, payload bytes alone already total:

\[
12{,}000 \times 2\ \text{KiB}
=24{,}000\ \text{KiB}
\approx 23.44\ \text{MiB}
\]

**just for payloads**. Actual RAM is higher. Never rely on average sizes to skip hard per-message max byte caps.

## 5. Picking Batch-Closing Triggers: Count, Size, and Time

A **batch** groups records processed as one work unit by a worker or sink. Batching pays off when each call has fixed overhead: opening a transaction, making an RPC, sending a request, setup allocations, or acquiring locks.

Never rely solely on "wait until `B` records arrive": under low traffic, the first record can wait indefinitely.

Three useful triggers:

1. **`maxItems`:** max records permitted in one batch.
2. **`maxBytes`:** sink byte limit preventing huge payloads from breaching caps.
3. **`maxWaitMs`:** flush once the oldest item waits long enough, even if underfull.

Pull a batch when **count or wait-time triggers**, ensuring byte limits are never exceeded. Single messages exceeding the limit must be rejected or quarantined separately—never silently split payloads unless contracts permit splitting.

### Processing Time vs. Batch Size

An approximate model:

\[
t(B) \approx t_{\text{fixed}} + B\cdot t_{\text{item}},
\qquad
\mu_{\text{worker}}(B) \approx \frac{B}{t(B)}.
\]

Hypothetical worker example:

- Fixed write cost: `20 ms`.
- Marginal cost per record: `0.15 ms`.

At `B = 20`, batch time is `20 + 20×0.15 = 23 ms`, giving ideal throughput `20/0.023 ≈ 870 records/s`.

At `B = 200`, batch time is `20 + 200×0.15 = 50 ms`, giving `200/0.05 = 4,000 records/s`.

This assumes **linear costs and a continuously busy worker**. Real sinks hit transaction caps, request size limits, locks, memory pressure, and I/O saturation. Larger batches raise throughput at the cost of first-item latency, retry size, and failure blast radius.

### Why `maxWaitMs` Matters

With `maxItems = 200`, an arrival rate of `20 records/s`, and no time trigger, the first batch waits nearly **10 seconds** to fill even though execution takes tens of milliseconds. Setting `maxWaitMs = 100 ms` releases partial batches promptly.

**`maxWaitMs` does not guarantee max end-to-end latency.** Messages still wait behind ready batches, busy workers, exhausted rate limits, slow sinks, or retries. Timers also need an active scheduler to fire; an idle condition in code without a wakeup timer will never flush under silence.

## 6. TypeScript Model: Bounded Queue with Explicit Batch Leases

The example models an **in-RAM queue** capping capacity across **waiting + in-flight** items, batching by count or time, and tracking lease ownership until `ack` or `requeue`. It omits persistence, distributed leases, and retry delays: it is an invariant-learning model, **not a production broker**.

Input record:

~~~ts
type EventRecord = Readonly<{
  messageId: string;
  tenantId: string;
  value: number;
}>;

type Queued<T> = Readonly<{
  value: T;
  queuedAtMs: number;
}>;

type BatchLease<T> = Readonly<{
  leaseId: number;
  items: readonly T[];
}>;

class MemoryBatchInbox<T> {
  private readonly waiting: Queued<T>[] = [];
  private readonly inFlight = new Map<number, readonly Queued<T>[]>();
  private nextLeaseId = 1;

  constructor(
    private readonly capacityItems: number,
    private readonly batchSize: number,
    private readonly maxWaitMs: number,
    private readonly maxInFlightBatches: number
  ) {
    if (
      !Number.isSafeInteger(capacityItems) || capacityItems <= 0 ||
      !Number.isSafeInteger(batchSize) || batchSize <= 0 ||
      batchSize > capacityItems ||
      !Number.isFinite(maxWaitMs) || maxWaitMs < 0 ||
      !Number.isSafeInteger(maxInFlightBatches) ||
      maxInFlightBatches <= 0
    ) {
      throw new Error("Invalid queue configuration");
    }
  }

  // Capacity includes items leased to workers and not yet ACKed.
  get outstandingItems(): number {
    let count = this.waiting.length;
    for (const batch of this.inFlight.values()) {
      count += batch.length;
    }
    return count;
  }

  offer(item: T, nowMs: number): boolean {
    if (!Number.isFinite(nowMs) || nowMs < 0) {
      throw new Error("Invalid timestamp");
    }
    if (this.outstandingItems >= this.capacityItems) {
      return false; // Backpressure; decline responsibility.
    }

    this.waiting.push({ value: item, queuedAtMs: nowMs });
    return true;
  }

  takeReady(nowMs: number): BatchLease<T> | undefined {
    if (!Number.isFinite(nowMs) || nowMs < 0) {
      throw new Error("Invalid timestamp");
    }
    if (
      this.inFlight.size >= this.maxInFlightBatches ||
      this.waiting.length === 0
    ) {
      return undefined;
    }

    const oldest = this.waiting[0]!;
    const elapsed = Math.max(0, nowMs - oldest.queuedAtMs);
    if (
      this.waiting.length < this.batchSize &&
      elapsed < this.maxWaitMs
    ) {
      return undefined; // Batch neither full nor expired.
    }

    const batch = this.waiting.splice(0, this.batchSize);
    const leaseId = this.nextLeaseId++;
    this.inFlight.set(leaseId, batch);

    return { leaseId, items: batch.map((x) => x.value) };
  }

  ack(leaseId: number): void {
    if (!this.inFlight.delete(leaseId)) {
      throw new Error("Lease is no longer valid");
    }
  }

  requeue(leaseId: number): void {
    const batch = this.inFlight.get(leaseId);
    if (!batch) throw new Error("Lease is no longer valid");

    this.inFlight.delete(leaseId);
    // Preserves order within this batch. Does not promise
    // global order when multiple batches run concurrently.
    this.waiting.unshift(...batch);
  }
}
~~~

Model properties:

- `offer` returns `false` once `capacityItems` is reached, including **in-flight** records. Callers handle rejection per contract instead of dropping data while reporting "accepted."
- `takeReady` issues a batch only if an execution slot is free; `maxInFlightBatches` bounds **concurrent leases**, without spawning real workers.
- `ack` removes the lease and frees capacity **only after work succeeds**.
- `requeue` returns items to the queue while keeping reserved capacity; it has **no backoff** and will spin tightly if callers retry immediately. Production adds delayed retries, attempt limits, and DLQs.
- Using `Array.splice`/`unshift` favors readability while costing `O(n)` element shifts. High-throughput systems use deques, ring buffers, or real brokers and measure costs.
- `nowMs` is passed explicitly for testability. Production queues should measure wait age from a **monotonic clock** inside the process, never untrusted client device timestamps.
- The class encapsulates **mutable state inside one owner**. Worker data-processing functions stay pure and separate; not every mutable field needs removal.

### Walkthrough with Explicit Timestamps

~~~ts
const inbox = new MemoryBatchInbox<EventRecord>(4, 3, 100, 1);

const a: EventRecord = {
  messageId: "E-1", tenantId: "T-A", value: 10,
};
const b: EventRecord = {
  messageId: "E-2", tenantId: "T-A", value: 20,
};
const c: EventRecord = {
  messageId: "E-3", tenantId: "T-B", value: 30,
};
const d: EventRecord = {
  messageId: "E-4", tenantId: "T-B", value: 40,
};
const e: EventRecord = {
  messageId: "E-5", tenantId: "T-A", value: 50,
};

console.log(inbox.offer(a, 0));   // true
console.log(inbox.offer(b, 10));  // true
console.log(inbox.takeReady(15)); // undefined: only 2/3, < 100 ms
console.log(inbox.offer(c, 20));  // true
console.log(inbox.offer(d, 30));  // true
console.log(inbox.offer(e, 40));  // false: 4/4 capacity full

const first = inbox.takeReady(40)!;
console.log(first.items.map((x) => x.messageId));
// ["E-1", "E-2", "E-3"]

console.log(inbox.outstandingItems); // 4: 3 in-flight + 1 waiting
console.log(inbox.takeReady(41));    // undefined: max 1 batch in-flight
inbox.ack(first.leaseId);            // demo ACK after work finishes

console.log(inbox.takeReady(129));   // undefined: E-4 waited 99 ms
const second = inbox.takeReady(130)!;
console.log(second.items.map((x) => x.messageId)); // ["E-4"]
inbox.ack(second.leaseId);
console.log(inbox.outstandingItems); // 0
~~~

This is a **synchronous simulation** driven by `nowMs` rather than real timers. Without new arrivals after `t=30`, a real worker/scheduler must wake up at the flush deadline; polling only on incoming messages strands partial batches forever.

## 7. Batch Workers: Lease, Commit, Then ACK

A worker acquires a `BatchLease<T>` and hands items to separate handlers. Distinguish:

1. **Data processing**: normalize, validate, compute over the batch, ideally purely.
2. **Side effects**: DB writes, API calls, sink delivery.
3. **Acknowledgment**: ACK only after the sink confirms success per contract.

Illustrative interface:

~~~ts
interface BatchSink<T> {
  // Contract: succeeds only once whole batch commits durably,
  // or per-item idempotency guarantees exact handling.
  writeIdempotent(items: readonly T[]): Promise<void>;
}

async function handleLease<T>(
  inbox: MemoryBatchInbox<T>,
  lease: BatchLease<T>,
  sink: BatchSink<T>
): Promise<"committed" | "retry"> {
  try {
    await sink.writeIdempotent(lease.items);
    inbox.ack(lease.leaseId);
    return "committed";
  } catch {
    inbox.requeue(lease.leaseId);
    return "retry";
  }
}
~~~

**Crucial precondition:** `writeIdempotent` must genuinely enforce duplicate protection and partial-error handling. Naming a method `writeIdempotent` does not make a sink idempotent. Whole-batch transactions commit/fail atomically; **partial-result** sinks require per-item handling so ACKs and retries never miscount.

After `handleLease` returns `"retry"`, **never immediately spin in a tight loop**. Apply backoff delays, attempt caps, and poison-item quarantine. `requeue` in this in-RAM model does not schedule delays; the orchestrator handles retry timing.

Remember also: processes can crash **after sink commit but before `ack`**. In-RAM queues lose both messages and leases on crash. Reliable delivery across restarts requires durable brokers/storage with leases, ACKs, and visibility timeouts—**never** use an in-memory queue when durability is required.

### Separating Pure Processing from Infrastructure

~~~ts
type ValidatedEvent = Readonly<{
  messageId: string;
  tenantId: string;
  value: number;
}>;

function validateBatch(
  events: readonly EventRecord[]
): readonly ValidatedEvent[] {
  const ids = new Set<string>();

  return events.map((event) => {
    if (
      !event.messageId ||
      !event.tenantId ||
      !Number.isFinite(event.value)
    ) {
      throw new Error("Invalid input data");
    }
    if (ids.has(event.messageId)) {
      throw new Error("Duplicate ID in batch: " + event.messageId);
    }
    ids.add(event.messageId);

    return {
      messageId: event.messageId,
      tenantId: event.tenantId,
      value: event.value,
    };
  });
}
~~~

`validateBatch` knows nothing about DBs, brokers, or timers. It takes data and returns validated data. Checking duplicates **within a batch** does not substitute for idempotency when the same message arrives again in **another batch**. Real JSON inputs also require `unknown`-shape checks at boundaries before typing as `EventRecord`.

## 8. Throttling Execution via Rate Limiters and Worker Counts

Two knobs are often confused:

- **Concurrency limit:** max batches or requests running **simultaneously**.
- **Rate limit:** max items or bytes allowed to start/execute within **a time window**, optionally permitting bounded bursts.

Setting `maxInFlightBatches = 4` does not state items/s: 20-ms writes yield vastly different throughput than 2-second writes. Conversely, a 500 items/s rate limit does not prevent stalled multi-minute batches from tying up connections.

### Total Capacity Model

If a `B`-item batch averages `t(B)` seconds across `c` effective workers, the **ideal** worker-only ceiling is:

\[
\mu_{\text{ideal}} \approx \frac{cB}{t(B)}.
\]

Effective throughput is capped by every stage:

\[
\mu_{\text{effective}} \leq
\min(
\mu_{\text{workers}},
\mu_{\text{sink}},
\mu_{\text{CPU}},
\mu_{\text{network}},
\mu_{\text{rate limit}}
).
\]

In practice bottlenecks interact; `min` is only a conceptual upper bound, **not** an exact prediction across systems.

Adding workers can **reduce** throughput due to:

- Saturated DB connection pools or target APIs.
- Lock/transaction contention across concurrent batch writes.
- CPU burned on context switching, GC, or serialization.
- Inflated in-flight memory pushing data out of cache.
- Sink `429` rejections triggering retry amplification.

For I/O-bound tasks, concurrent async requests overlap wait times. For CPU-bound tasks inside one JavaScript event loop, spawning Promises **creates zero extra CPU cores**; real parallelism needs Worker threads, processes, or parallel runtimes with explicit buffer transfer/sharing.

### Token Bucket for Dispatch Rate Limiting

A **token bucket** refills at `ratePerSec` up to capacity `burst`. Each item spends one token; lacking tokens, workers hold new dispatches. This bounds **dispatch rate**, not successful completions.

~~~ts
class TokenBucket {
  private tokens: number;
  private lastMs: number;

  constructor(
    private readonly ratePerSec: number,
    private readonly burst: number,
    startMs: number
  ) {
    if (
      !Number.isFinite(ratePerSec) || ratePerSec <= 0 ||
      !Number.isFinite(burst) || burst <= 0 ||
      !Number.isFinite(startMs)
    ) {
      throw new Error("Invalid rate limit configuration");
    }
    this.tokens = burst;
    this.lastMs = startMs;
  }

  trySpend(amount: number, nowMs: number): boolean {
    if (!Number.isFinite(amount) || amount <= 0 ||
        !Number.isFinite(nowMs) || nowMs < this.lastMs) {
      throw new Error("Invalid token bucket parameters");
    }

    const elapsedSec = (nowMs - this.lastMs) / 1000;
    this.tokens = Math.min(
      this.burst,
      this.tokens + elapsedSec * this.ratePerSec
    );
    this.lastMs = nowMs;

    if (amount > this.tokens) return false;
    this.tokens -= amount;
    return true;
  }
}

const quota = new TokenBucket(600, 600, 0);
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // false
console.log(quota.trySpend(200, 1000)); // true: refilled after 1 second
~~~

If `amount > burst`, a batch can **never** gather enough tokens to run. Keep `batchSize <= burst`, resize batches, or pick another limiter design. Check the token bucket **before dispatching to the sink**, never afterward. In distributed workers, independent local token buckets can exceed global quotas; enforce shared coordination or quota allocation when global limits apply.

## 9. ACK, Retries, Idempotency, and DLQs: Keeping Data Correct Under Failure

In production, requests time out even when sinks **committed successfully**. Workers cannot always tell "request never arrived" from "committed, response lost." Systems generally embrace **at-least-once delivery** and protect sinks from duplicate side effects.

### Idempotency by Message Identifier

Suppose `messageId = "E-42"` delivers twice. Databases use scoped unique constraints or processed-message tables:

~~~text
BEGIN TRANSACTION

  Check / insert (tenantId, messageId) under unique constraint.
  If key exists with matching valid payload:
      Do not re-apply business effect.
  If key reused with differing payload:
      Reject and report data conflict.
  If new message:
      Validate and persist business effect.

COMMIT

ACK to broker only after commit.
~~~

This is **transactional pseudocode**, not directly executable SQL. Key insertion and business writes must share an atomic boundary; otherwise a message can mark "processed" without persisting its effect. For external API sinks, rely on documented idempotency keys rather than assuming exactly-once behavior.

### Retries Must Classify Errors

| Error group | Usually sensible handling |
| --- | --- |
| Timeouts or transient network drops | Retry with **exponential backoff + jitter**, bounded attempts |
| Sink `429` / quota errors | Respect `Retry-After` and lower dispatch rate |
| DB overload or deadlocks | Bounded retries per policy, monitor frequency |
| Invalid payload schema / missing fields | Never retry endlessly; quarantine for fix |
| Unauthorized or permanently invalid key | Fix permissions/config; avoid retry storms |
| Batch with one bad item and many good ones | Separate per-item outcomes or enforce documented transaction rules |

For retry `n`, an illustrative delay:

\[
d_n = \min(d_{\text{cap}},\ d_0 \times 2^n)
\]

plus **jitter** so workers do not wake simultaneously. The formula governs only backoff timing; also bound message age, attempts, and partial-commit retry consequences.

**DLQ** isolates messages unprocessable under policy; it is not a "black hole to forget." Preserve identifiers, source, error codes, attempt counts, and info needed to replay safely **without double-writing**. Restrict access and retention on sensitive payloads.

### Ordering and Partitioning

A FIFO queue does not guarantee **final committed effects preserve arrival order** across multiple workers, retries, or varying batch finish times. If an order must flow `Created → Paid → Refunded`:

- Partition by `orderId` so same-order events traverse one ordered lane.
- Enforce sink-side versions/sequences to reject or defer out-of-order arrivals.
- Use conditional writes so stale states never overwrite newer ones.

Independent partitions run in parallel; **global ordering** is rarely needed and very costly. Specify exact ordering invariants per business domain.

## 10. Fairness and Multi-Source Workloads: Don't Let One Tenant Monopolize Queues

A shared queue lets one high-volume sender consume all buffer memory or worker slots. Even with high aggregate throughput, other customers can suffer huge `p99` spikes.

Strategies:

- **Per-tenant quotas:** cap ingress rate and/or pending items per source.
- **Separate queues/partitions:** isolate workloads with different characteristics.
- **Weighted round-robin:** serve queues proportionally per published weights.
- **Per-group in-flight caps:** prevent one tenant from draining the DB pool.
- **Controlled prioritization:** fast-track urgent work with anti-starvation safeguards for normal work.

Under **strict priority** when high-priority queues stay full, low-priority queues **starve completely**. Add max-latency/aging policies or minimum reserved quotas when required.

When splitting by tenant, preserve `orderId` ordering across dependent events. **Partition keys and idempotency keys** are part of the contract, never harmless tweaks.

## 11. Connections to Memory Layout, AoS/SoA, and Batch Processing

Queue control operates across **two distinct yet connected performance layers**:

1. **Orchestration:** how much data enters, waits, dispatches to workers, ACKs, and retries.
2. **In-batch compute:** which fields are accessed and how memory is laid out for the CPU.

Batches arriving from HTTP or brokers usually start as objects or serialized buffers. When a worker computes numeric metrics across thousands of records, it can **normalize and deliberately project** into numeric columns:

~~~ts
type NumericColumns = Readonly<{
  values: Float64Array;
}>;

function toNumericColumns(
  events: readonly ValidatedEvent[]
): NumericColumns {
  const values = new Float64Array(events.length);

  for (let i = 0; i < events.length; i++) {
    values[i] = events[i]!.value;
  }

  return { values };
}

function sumValues(columns: NumericColumns): number {
  let sum = 0;

  for (let i = 0; i < columns.values.length; i++) {
    sum += columns.values[i]!;
    if (!Number.isFinite(sum)) {
      throw new Error("Sum ceased to be finite");
    }
  }

  return sum;
}

const input: readonly EventRecord[] = [
  { messageId: "E-1", tenantId: "T-A", value: 10 },
  { messageId: "E-2", tenantId: "T-B", value: 20 },
  { messageId: "E-3", tenantId: "T-A", value: 30 },
];

const values = toNumericColumns(validateBatch(input));
console.log(sumValues(values)); // 60
~~~

Here `EventRecord[]` is **logical AoS** (fields grouped per record), while `Float64Array` is an **SoA** column built for scanning. Projecting is not always worthwhile: summing three numbers **once** costs more to allocate buffers than sequential scanning saves.

Across multiple passes or heavy math on one batch, contiguous columns improve locality and can aid **SIMD**. Still, `TypedArray` **does not guarantee** the JS engine emits SIMD instructions; measure end-to-end including conversion, allocation, and buffer lifetimes.

### ECS and Batch-Level Scheduling

In **ECS**, systems read/write specific component sets—e.g., `MovementSystem` updates `Position` from `Velocity` across chunks—under explicit **read/write sets** and ownership. When ingress queues feed component updates, specify:

- Which queued messages enter the current tick?
- When do updated components become visible to other systems?
- Can concurrent batches target overlapping entities or components?
- Are per-entity ordering or versions required?
- Does concurrency stay within CPU and memory-bandwidth budgets?

Never let two workers freely mutate the same `TypedArray` just because "they hold different batches." **Disjoint batches do not imply disjoint write targets.** Explicit chunk/ownership contracts make parallelism safe.

## 12. Metrics to Monitor Together

Tracking only "messages read from queue" misleads: workers can pull fast and hold thousands in-flight while the sink stalls. Separate accepted responsibility, in-flight work, and **successful completion**.

| Metric | Question answered |
| --- | --- |
| **Ingress rate** (items/s) | How fast are sources sending? Are bursts occurring? |
| **Success throughput** (items/s) | How much does the sink actually commit? |
| **Queue depth & in-flight** | How much data waits vs. executes right now? |
| **Oldest queued age** | How long has the oldest item been waiting? |
| **Queue wait / end-to-end latency** `p50/p95/p99` | What latency do senders experience? |
| **Batch fill ratio** | Do batches fill up or mostly flush on timeout? |
| **Batch duration** & percentiles | How long do batches take across sizes? |
| **Worker utilization / in-flight cap** | Are workers compute-busy, sink-blocked, or idle? |
| **Retry rate & retry backlog** | Are errors triggering duplicate work and extra load? |
| **DLQ count & age** | How many messages need intervention? |
| **Rejection / 429 / pause rate** | Is backpressure engaging? |
| **Memory / GC / CPU / DB pool saturation** | Where is the bottleneck? |
| **Backlog drain time** | How fast does the system recover after bursts? |

A count-based `batch fill ratio` can be defined as:

\[
\text{fill ratio} = \frac{\text{items in batch}}{\text{maxItems}}.
\]

When byte caps trigger before item caps, also track **byte fill ratio**. "Batches only 30% full" does not mean batching failed if request size caps or latency SLAs intentionally flush early.

### Setting Experience-Driven SLOs

An illustrative pipeline might specify:

- `p95` end-to-end latency under 2 seconds at normal load.
- Oldest queued item under 5 seconds absent declared incidents.
- Zero message ACKs before sink-contract completion.
- Invalid records quarantined and traceable, never silently dropped.
- Rejections triggered once defined memory/in-flight budgets are hit.

Never copy those thresholds blindly across domains. Live telemetry dashboards differ completely from payments, audits, or nightly ETL. Tie SLOs to **business impact** and real capacity.

## 13. Process for Selecting `batchSize`, `maxWait`, and Concurrency

Start with a simple baseline and vary **one parameter at a time**:

1. **Verify data and contract:** max payload, types, IDs, ordering keys, dedup rules, loss policies.
2. **Measure ingress:** normal rates, bursts, payload sizes, per-tenant skew.
3. **Measure sink standalone:** latency vs. batch size, request limits, transactions, quota responses.
4. **Pick queue budgets:** RAM/disk budgets and in-flight caps; never hide chronic overload behind unbounded queues.
5. **Pick `maxItems` and `maxBytes`:** stay within sink limits and token-bucket burst caps.
6. **Pick `maxWaitMs`:** match latency budget with real wakeup timers; log count- vs. timeout-triggered flushes.
7. **Pick concurrency:** ramp from 1 worker, watching success throughput, p95/p99, and sink errors; stop before contention rises.
8. **Design backpressure:** 429/503s, consumer pauses, bounded waits, or durable spill.
9. **Design retries:** backoff + jitter, max attempts, max age, DLQ, and safe replay.
10. **Measure full pipeline:** acceptance to commit/ACK, including serialization, validation, projection, and GC.
11. **Test bursts and sink degradation:** test drain time and retry-storm resistance, not just steady load.
12. **Re-evaluate when workloads shift:** settings tuned for 100 items/s may fail at 10,000 items/s or larger payloads.

### Suggested Test Matrix

| Experiment | What to learn |
| --- | --- |
| `B = 20, 100, 200` with `maxWait = 100 ms` | Latency/throughput trade-off |
| `maxWait = 20, 100, 500 ms` at low load | How long do small batches linger? |
| `concurrency = 1, 2, 4, 8` | Does completion rate scale or does sink saturate? |
| Burst `900/s` for 30s at `600/s` capacity | Does queue budget hold and drain cleanly? |
| 10% sink timeouts | Any retry storms or premature ACKs? |
| Duplicate message delivery | Does idempotency block repeat effects? |
| 1 invalid item in 200-item batch | Avoids false ACKs or infinite poison retries? |
| Large + small producers concurrently | Any starvation or quota contention? |
| Kill worker between commit and ACK | Recovers and replays safely? |
| Restart with non-empty queue | Accepted items preserved per durability contract? |

## 14. Concrete Contract Test Cases

Tests must verify **data correctness**, not just item counts passing through a loop.

| Scenario | Expected outcome |
| --- | --- |
| Queue capacity 4, offer 5 messages sequentially | 5th message explicitly rejected |
| 3 waiting messages with `batchSize` 3 | Batch leased immediately |
| 1 message waiting 99 ms, `maxWait` 100 ms | Not yet expired |
| 1 message waiting 100 ms | Partial batch leased when worker free |
| `maxInFlightBatches` reached | No new batch leased despite queued items |
| Successful batch ACK | Decrements outstanding count and frees capacity |
| Requeued failed batch | Items return to queue without losing responsibility |
| Sink commits, worker dies before ACK | Redelivery produces zero duplicate business effects |
| Sink returns partial success | ACK only committed items, or roll back entire batch |
| Single payload exceeds byte cap | Rejected/quarantined per contract |
| Unrecoverable schema error | No endless retries; routed to DLQ |
| Two ordered events sharing `orderId` | Final state not inverted by parallel workers |
| Rate limiter out of tokens | Halts dispatches without dropping messages |
| Service cancel or shutdown | Pending and in-flight items follow drain/requeue/durability policy |

### Shutdown and Draining

A controlled shutdown typically:

1. Stops accepting new messages or signals backpressure.
2. Stops leasing new batches after an appropriate cutoff.
3. Lets active batches finish within a **grace period**.
4. ACKs successfully committed messages.
5. Releases/redelivers unfinished messages via broker (with in-RAM queues, document that process kills lose unpersisted items).
6. Flushes metrics, backlog gauges, and closes infrastructure connections.

Never call "drain complete" just because the waiting queue looks empty: account for **in-flight batches**, retry timers, and sink commit status.

## 15. Applied Exercises

**Exercise 1 – Computing Backlog.** A pipeline processes `μ = 800 items/s`, and for 40 seconds `λ = 1,050 items/s`. Compute added backlog in the simple model. Afterward `λ = 550 items/s`; estimate drain time if `μ` stays constant. *Check answer:* `(1,050 - 800) × 40 = 10,000` records; net drain rate is 250/s, taking ~40 ideal seconds.

**Exercise 2 – Buffer Sizing.** A queue caps at 15,000 messages averaging 4 KiB payloads. Estimate payload bytes and list at least four overheads omitted from that number. What happens if a 20-MiB message arrives without `maxBytes`?

**Exercise 3 – Time-Based Flushing.** Given `batchSize = 100`, `maxWaitMs = 200`. One message arrives at `t=0`, and only 20 more arrive before `t=200`. Which batch processes? What breaks if workers only call `takeReady` when new messages arrive?

**Exercise 4 – Checking the TypeScript Model.** With `MemoryBatchInbox(4, 3, 100, 1)`, trace queue depth and `outstandingItems` across four `offer` calls, one `takeReady`, and `ack`. Try `requeue` on an unACKed lease and compare with `ack`. Why do waiting depth and outstanding count differ?

**Exercise 5 – Batches and Concurrency.** With `t(B) = 20 ms + 0.15 ms × B`, compute ideal throughput for `B=20` and `B=200`. If scaling from 1 to 4 workers when the sink sustains only 2,000 items/s, explain why effective throughput cannot quadruple.

**Exercise 6 – Safe Retries.** A 100-message batch persists 60 messages before timing out. Design two solutions: whole-batch transaction, or per-item commit with idempotency keys. Describe ACKs, retry delays, and DLQs; explain why "retrying the whole batch without dedup" fails.

**Exercise 7 – Fairness.** Tenants `A` and `B` share a queue; A sends 2,000/s, B sends 20/s, and the sink handles 1,000/s. Propose quotas, partitioning, and round-robin scheduling so B does not starve; what rules must hold if each tenant has multiple ordered `orderId` streams?

**Exercise 8 – Per-Batch SoA.** Over 100,000 validated records, sum `value` two ways: scanning objects directly vs. projecting into `Float64Array` first. Time column creation, 1 scan pass, and 100 scan passes. When is column projection not worth it?

**Exercise 9 – SLOs and Overload Signals.** Design a dashboard tracking ingress rate, success throughput, queue depth, oldest age, in-flight, retries, DLQ, and p95/p99 latency. If queue depth stays flat while oldest age climbs, what hypotheses should you investigate?

**Exercise 10 – Shutdown Mid-Write.** Producers pause while a worker holds a 200-message batch; the sink commits successfully, then the process stops before response arrival. Describe expected broker, idempotent sink, and ACK behavior upon restart.

## Key Takeaways

**Controlling input queues and batch processing rates means controlling accepted work, wait durations, and completion confirmations.** Separate `arrival rate`, `success throughput`, backlog, in-flight items, queue wait, and end-to-end latency. Enforce **finite bounds** on both item counts and bytes, apply backpressure when full, flush batches by count/size/time, and match workers and dispatch rates to real sink capacity.

Never trade correctness for speed: **ACK after commit, delayed retries, idempotency, DLQs, and per-key ordering** must fit the data contract. Inside each batch, Data Oriented Programming favors pure handlers separated from I/O, layouts matching access patterns, and adopting SoA, ECS, batching, or SIMD only after measuring real benefits. **Real optimization tunes the entire pipeline**—wait time, memory cost, side effects, and crash recovery—not just one loop's execution speed.
