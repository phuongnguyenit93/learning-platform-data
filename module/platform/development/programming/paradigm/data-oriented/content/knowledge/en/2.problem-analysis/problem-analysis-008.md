# Budgeting Latency, Throughput, and Memory

## Learning Objectives

After this lesson, you will be able to:

1. Turn vague performance demands into measurable targets: **latency, throughput, memory**, and result quality.
2. Distinguish service time, queue wait time, and end-to-end latency; understand why observing p50, p95, p99, and distributions matters rather than relying on averages alone.
3. Estimate load, concurrent requests, and queue depth; apply Little's Law using consistent units.
4. Budget resources per request, per batch, and per instance—including live data, temporary copies, buffers, caches, and headroom.
5. Recognize trade-offs among batch size, concurrency, queueing, latency, and memory.
6. Use profiling, benchmarks, and representative load tests to verify hypotheses before adopting SoA, ECS, SIMD, or other optimizations.

## 1. Why Budget Before Optimizing?

Requirements like "the API must be faster", "handle more data", or "don't waste RAM" are insufficient for design. Each lacks at least three facts:

- **How fast?** 50 ms, 200 ms, or 2 seconds? Measured at average or p95?
- **How much?** 100 requests/sec, 10,000 requests/sec, or one million records per hour?
- **How much memory?** 256 MiB per instance, 4 GiB per host, or a per-batch memory cap?

Without numbers, teams easily optimize visible code that is not the bottleneck. For instance, rewriting a loop with SIMD might shave a few milliseconds of computation while most request time is spent waiting on the database. Or adding workers increases concurrency yet inflates live records, buffers, and peak memory simultaneously.

**Performance budgeting** breaks an overall target into smaller, measurable limits assigned to specific parts of the system. In Data-Oriented Programming, it also helps answer:

- Which fields does each operation need to read?
- Can full-structure copies be avoided?
- How long is data retained in memory?
- Can work be batched, or must each item respond individually?
- Does the data layout aid locality or vectorization?

> A solid budget starts from workload and product goals, then derives data organization and algorithms.

## 2. Describing the Workload Before Setting Targets

A **workload** characterizes the work the system must handle. Two systems both serving 1,000 requests/sec can have completely different resource needs: one reads a few cached fields; the other decodes images or aggregates thousands of records per request.

### 2.1. Information to Collect

| Attribute | Question to Answer | Example |
|---|---|---|
| Average load | How many requests or items per second on average? | 600 requests/s |
| Peak load | What is the load during peak hours or bursts? | 900 requests/s for 5 minutes |
| Load pattern | Steady, periodic, scheduled, or spiky? | Burst during flash-sale launch |
| Input size | Minimum, typical, and maximum payload? | 2 KiB median, 40 KiB p99 |
| Work per request | How many records read, operations computed, services called? | Read 1 cart, 3 queries |
| Concurrency | How many requests are active simultaneously? | Around 100–180 |
| Operation mix | What percentage are reads, writes, searches, calculations? | 70% read, 20% write, 10% reports |
| Data conditions | Cache hits, hot keys, skew, or large batches? | 80% of traffic hits 10% of SKUs |
| Correctness needs | Is data loss, rounding, or approximation allowed? | Zero lost transactions; exact currency |

Never benchmark using only a single "clean" request. Choose representative data covering large payloads, skewed keys, cache misses, dependency failures, and concurrent traffic.

### 2.2. Distinguishing Request Load from Item Load

An API receiving 100 requests/s where each request processes 10,000 records equals one million records/s. During analysis, track multiple rates together:

- Requests/s: completed API invocations.
- Items/s: business elements processed.
- Bytes/s: incoming/outgoing data volume.
- Batches/s: completed batches and size per batch.
- Operations/s: critical calculations or storage operations.

Picking the right unit prevents misjudgment. For example, fewer requests/s due to batching can still be a performance win if items/s increases while latency meets targets.

## 3. Latency Budgeting

**Latency** is the elapsed time from a defined start point to a defined end point. For an API, it is commonly measured from when the server receives the request until the response is ready; for end users, it may span from UI interaction to rendered output.

### 3.1. What Makes Up End-to-End Latency?

A request may pass through several stages:

1. Receive request, authenticate, and decode.
2. Wait for an available worker.
3. Read data from cache or database.
4. Transform and compute.
5. Write results or call external services.
6. Encode and send response.

```mermaid
flowchart LR
    A["Receive request"] --> B["Queue / wait for worker"]
    B --> C["Read data"]
    C --> D["Transform and compute"]
    D --> E["Write / call dependencies"]
    E --> F["Build response"]
```

When steps run sequentially on the critical path, end-to-end latency approximates the sum of step times:

\[
T_{\text{total}} \approx \sum_{i=1}^{n} T_i + T_{\text{overhead}}
\]

When some steps run in parallel, the parallel branch duration is governed by the slowest branch plus synchronization/join overhead. Never sum parallel work durations as if they ran sequentially.

**Distinguish the components:**

- **Service time:** time the system spends actively performing work.
- **Queueing time:** time spent waiting for service or resources.
- **Network time:** transmission and network round-trip time.
- **Serialization time:** encoding/decoding data.
- **Dependency time:** time waiting on databases, caches, APIs, or external systems.
- **End-to-end latency:** total time observed by the user or caller.

Optimizing a loop only affects computation time. If queueing or database calls dominate, speeding up the loop may barely move end-to-end latency.

### 3.2. What Do p50, p95, and p99 Tell You?

Latency is a **distribution**, not a single constant.

| Metric | Interpretation | Used to Observe |
|---|---|---|
| p50 | 50% of requests have latency at or below this value | Typical user experience |
| p90 | 90% of requests are at or below this value | Slower-than-usual slice |
| p95 | 95% of requests are at or below this value | Common target for UX and SLOs |
| p99 | 99% of requests are at or below this value | Distribution tail, rare slow requests |
| Maximum | Slowest request in the sample | Spotting outliers; sensitive to sample size |

For instance, p50 = 40 ms with p99 = 900 ms means most requests are fast, yet a small slice is very slow. Averages hide this gap.

Do not rely solely on maximums: a single network timeout can spike the maximum without representing normal behavior. Conversely, do not ignore p99 when products are sensitive to slow requests.

**Compare under identical conditions:** same endpoint, payload class, network region, sampling window, cache state, and load level. A p99 from 100 samples is far less stable than a p99 from a much larger sample.

### 3.3. Splitting the Total Budget into Component Budgets

Suppose a quoting API has these targets:

- End-to-end p95 at most 200 ms.
- End-to-end p99 at most 350 ms.
- Technical error rate within a separate SLO threshold.

An **initial design budget** can be allocated as:

| Component on Critical Path | Target Budget |
|---|---:|
| Receive request, authenticate, parse | 15 ms |
| Worker/queue wait | 20 ms |
| Read cart and pricing rules | 55 ms |
| Compute quote | 25 ms |
| Write or call required dependencies | 55 ms |
| Serialize and send response | 10 ms |
| Unallocated buffer / overhead | 20 ms |
| **Total budget** | **200 ms** |

This split assigns hypotheses and ownership. It **does not prove** overall p95 equals the sum of component p95 values. Percentiles do not add linearly because components have distinct distributions and correlations. Use distributed tracing or per-span timing on the same requests, then verify end-to-end.

When two independent calls run in parallel, each can have its own budget while the join duration on the critical path tracks the slower call. When two calls run sequentially, both consume the total budget.

### 3.4. From Product Requirements to SLOs

An **SLO (Service Level Objective)** sets a service quality target over a time window, e.g., "99% of quote requests complete under 350 ms over a 30-day window". An **SLA** may be a contractual commitment to customers; an **SLI** is the measured indicator evaluated against the target.

Define targets with complete details:

- Scope: which endpoint or operation group?
- Conditions: which load, payload size, and deployment region?
- Metrics: p95/p99 latency, error rate, availability?
- Measurement window: 5 minutes, 1 hour, or 30 days?
- Exclusions: are client-canceled requests counted?

A **latency budget** is the time allocated across processing stages. An **error budget** in SRE practice is the allowable margin of errors or SLO violations during a window. Both "budgets" relate to reliability and performance, though they are distinct concepts.

## 4. Throughput Budgeting

**Throughput** measures completed work per unit of time. Match the unit to the goal: requests/s, transactions/s, records/s, MB/s, or batches/s.

### 4.1. Arrival Load vs. Serving Capacity

Let:

- \(\lambda\): request arrival rate (requests/s).
- \(\mu\): serving capacity of one worker (requests/s).
- \(c\): number of concurrent workers.

Theoretical peak capacity of a worker pool approximates \(c\mu\) under simple assumptions, though real capacity is constrained by CPU, databases, networks, locks, connection pools, and shared dependencies.

If arrival rate persistently exceeds serving capacity, queues grow:

\[
\lambda > \text{capacity} \quad \Rightarrow \quad \text{backlog tends to grow}
\]

When arrival rate drops below capacity, the system drains backlog and recovers. Never design systems to run continuously near 100% capacity; a tiny burst or slow dependency rapidly balloons queues and latency.

### 4.2. Utilization and Headroom

**Utilization** is the ratio of consumed resource capacity to available capacity. In simple queueing models, high utilization drives sharp wait-time spikes, especially under variable workloads.

A reasonable starting target keeps expected peak load under 70–80% of measured capacity, then adjusts for system traits. This is **not a universal constant**: an offline batch pipeline may safely run near capacity briefly, whereas interactive APIs need larger headroom to absorb bursts.

Example:

- Forecasted peak load: 900 requests/s.
- Capacity verified while meeting latency targets: 1,200 requests/s.
- Peak utilization: \(900/1200 = 75\%\).

If traffic unexpectedly jumps 20% to 1,080 requests/s, it remains within verified capacity. Still test with bursts and inspect shared dependencies; service-level requests/s means little if the database saturates first.

### 4.3. Little's Law: Relating Throughput, Latency, and Concurrency

Little's Law describes a stable system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of items inside the system (e.g., in-flight requests).
- \(\lambda\): average throughput (requests/s).
- \(W\): average time an item spends in the system (seconds).

Example: a service completes an average of 900 requests/s with an average duration of 120 ms (0.12 seconds). Average in-flight requests are roughly:

\[
L = 900 \times 0.12 = 108 \text{ requests}
\]

**Always use mean residence time in Little's Law**—never plug in p95 and treat the result as average concurrency. Little's Law holds for stable systems with consistent boundary measurements; it does not directly predict transient spikes during short unstable bursts.

Concurrency carries direct operational impact: if each request holds 96 KiB of temporary data, 108 concurrent requests hold ~10.1 MiB just for that data. If concurrency climbs to 500, that memory scales roughly linearly to ~46.9 MiB before counting buffers and object overhead.

## 5. Queues, Concurrency, and Backpressure

Queues absorb short mismatches between arrival rate and processing rate. However, **queues do not create processing capacity**. When arrival rate stays above capacity, queues merely postpone overload and inflate latency.

### 5.1. Why Long Queues Slow Requests Down

A request might need just 20 ms of CPU time yet wait 500 ms for a free worker. Low service time does not imply low end-to-end latency.

```mermaid
flowchart TD
    A["Incoming request"] --> Q["Bounded queue"]
    Q --> W["Idle worker picks up work"]
    W --> P["Process"]
    P --> D["Complete"]
    Q -->|Full / expired| R["Reject, shed load, or return error"]
```

An unbounded queue turns overload into:

- Prolonged latency spikes.
- Rising memory from queued payloads and metadata.
- Deadlines expiring before requests start processing.
- Caller retries amplifying incoming load.
- Sluggish recovery even after bursts subside.

### 5.2. Backpressure Mechanisms

**Backpressure** signals or throttles upstream callers when downstream cannot accept more work.

| Mechanism | How It Works | When Useful |
|---|---|---|
| Bounded queue | Caps items or bytes in queue | Prevents backlog from exhausting memory |
| Admission control | Accepts work only while capacity remains | Protects system from overload |
| Rate limiting | Caps request rate per client/tenant | Fair resource sharing |
| Load shedding | Drops/rejects lower-priority work under overload | Protects critical requests |
| Deadline propagation | Passes remaining time budget to dependencies | Avoids executing already-expired work |
| Cancellation | Aborts work when caller no longer needs it | Reduces wasted resources |
| Retry with backoff and jitter | Retries after growing randomized delays | Prevents synchronized retry storms |

Never blindly retry every error. Validation or authorization failures will not succeed on retry. Retries fit only selected transient errors, and mutating operations require idempotency.

### 5.3. Higher Concurrency Is Not Always Better

Adding workers boosts throughput when CPU or I/O has spare capacity. Yet too many workers trigger:

- Context switching and lock contention.
- More requests holding live memory simultaneously, raising RAM.
- Excessive open database connections.
- CPU cache thrashing across workers.
- Downstream saturation and higher latency.

Measure throughput, latency, CPU, queue depth, connection counts, and memory together. Find the point where adding concurrency stops raising throughput or pushes p95/p99 past targets.

## 6. Memory Budgeting

Memory is more than incoming payload size. One request can spawn multiple intermediate representations: parsed strings, object graphs, normalized copies, computed outputs, compression buffers, and log entries.

### 6.1. Memory Breakdown

A simple per-instance estimation model:

\[
M_{\text{peak}} \approx
M_{\text{base}} +
M_{\text{live}} +
M_{\text{in-flight}} +
M_{\text{buffers}} +
M_{\text{cache}} +
M_{\text{temporary}} +
M_{\text{runtime}}
\]

Where:

- **Base:** runtime, libraries, code, and baseline structures.
- **Live:** long-lived business data retained in memory.
- **In-flight:** state and data for active requests/batches.
- **Buffers:** queues, network buffers, batch buffers, decoding regions.
- **Cache:** data retained to reduce external source reads.
- **Temporary:** intermediate objects or copies created during transformations.
- **Runtime:** allocator, garbage collector, metadata, native memory, and stacks depending on platform.

This is an analytical breakdown, not an exact sum across all runtimes. Some parts overlap or live outside the managed heap. Track the exact metric enforced by your deployment environment: heap, RSS, working set, container memory, or native memory.

### 6.2. Estimating In-Flight Memory

With \(N\) active requests each holding an average of \(m_r\) bytes of temporary data:

\[
M_{\text{in-flight}} \approx N \times m_r
\]

Example:

- 160 concurrent requests.
- 96 KiB temporary data/request.

\[
160 \times 96 \text{ KiB} = 15{,}360 \text{ KiB} = 15 \text{ MiB}
\]

This covers measured or estimated temporary data before full object, allocator, and stack overhead. If each request holds 1 MiB instead of 96 KiB, the same concurrency consumes roughly 160 MiB.

### 6.3. Queue and Batch Memory

For a queue of \(Q\) items with average payload size \(m_q\):

\[
M_{\text{queue}} \approx Q \times m_q + M_{\text{metadata}}
\]

A queue of 50,000 events at 256 bytes each holds ~12.2 MiB of raw payloads. In runtimes using objects, strings, and references, actual memory can be far larger. Measure **retained size** or RSS rather than merely multiplying JSON sizes.

For a batch of \(B\) items averaging \(m_b\) each, minimum batch memory sits near \(B \times m_b\), though transformations may allocate copies or auxiliary indexes. Larger batch sizes amortize overhead yet retain more data and wait longer to fill.

### 6.4. Peak Memory Matters More Than Averages

A service might hover at 300 MiB most of the time yet spike to 900 MiB when:

- Traffic bursts increase in-flight requests.
- Large batches build simultaneously.
- Caches finish warming up.
- Multiple data copies coexist during serialization.
- Garbage collection has not yet reclaimed short-lived objects.
- Reporting jobs run alongside interactive APIs.

With a 1 GiB container limit, a 900 MiB peak risks OOM under minor fluctuations. Reserve **headroom** for bursts, runtime behavior, and measurement variance. A 20–30% margin works as an initial hypothesis, adjusted for volatility, autoscaling rules, and platform limits.

### 6.5. Managed Heap, RSS, and Retained Memory

Common metrics:

| Metric | Approximate Meaning | Question Answered |
|---|---|---|
| Heap used | Portion of heap currently occupied per runtime | Are many objects currently alive? |
| Heap committed/reserved | Heap region allocated/held by runtime | Does the runtime hold onto memory after objects are collected? |
| RSS / working set | Resident physical memory of the process | How much RAM is the process actually occupying? |
| Retained size | Memory kept alive by an object/reference path | Why isn't this data being freed? |
| Allocation rate | Rate of creating new objects/bytes | Are there excessive short-lived allocations? |
| Peak/high-water mark | Highest level seen in the measurement window | Is there a risk of breaching limits at peak load? |

Do not directly equate heap numbers across two different languages or runtimes. Consult runtime and platform documentation, and monitor both heap and RSS where needed.

## 7. Balancing Batch Size, Latency, Throughput, and Memory

**Batch processing** groups multiple items into one execution pass. It reduces per-item overhead, improves sequential access, and helps enable SIMD, at the cost of waiting for enough items or a flush timeout.

### 7.1. Small vs. Large Batches

| Trait | Small Batch | Large Batch |
|---|---|---|
| Wait time to fill batch | Typically low | Can be high |
| Per-item overhead | Can be high | Usually lower when amortized |
| Temporary memory | Lower | Higher |
| Throughput | May be overhead-bound | Often higher up to a point |
| Tail latency | Often good for interactive requests | Can rise due to batching wait or long execution |
| Error recovery | Narrower blast radius | A failing batch can affect many items |

### 7.2. Size- or Time-Based Batch Flushing

Streaming systems commonly flush a batch when either condition triggers:

- `maxBatchSize` items have accumulated.
- `maxWaitMs` has elapsed since the batch opened.

The second condition prevents sparse traffic from waiting indefinitely. Once a batch closes, decide whether errors are handled per item or per whole batch. If retrying whole batches, guard against reapplying already-succeeded items.

TypeScript example illustrating a pure transformation over a batch:

```typescript
type Event = Readonly<{
  accountId: string;
  amountCents: number;
}>;

type AccountTotal = Readonly<{
  accountId: string;
  totalCents: number;
}>;

function aggregateBatch(events: ReadonlyArray<Event>): AccountTotal[] {
  const totals = new Map<string, number>();

  for (const event of events) {
    if (event.accountId.trim() === "" ||
        !Number.isSafeInteger(event.amountCents)) {
      throw new Error("Invalid event");
    }

    const next = (totals.get(event.accountId) ?? 0) + event.amountCents;
    if (!Number.isSafeInteger(next)) {
      throw new RangeError("Total exceeds safe integer limit");
    }
    totals.set(event.accountId, next);
  }

  return Array.from(totals, ([accountId, totalCents]) => ({
    accountId,
    totalCents
  }));
}
```

This function aggregates events inside **an already-formed batch**. It does not manage timers, queues, checkpoints, persistence, or retries—those belong to orchestration and streaming infrastructure.

### 7.3. Choosing Batch Size by Measurement

Test candidate sizes such as 32, 64, 128, 256, and 512 items and record:

- Throughput (items/s).
- p50/p95/p99 wait time from event arrival to completion.
- Processing duration per batch.
- Peak memory and allocation rate.
- Error rate, retry rate, and reprocessed item counts.

Never blindly pick the batch size with highest throughput. If a batch of 512 raises throughput by 8% while tripling p99 latency and blowing past memory budgets, it fails interactive API needs. An offline pipeline might accept that trade-off if deadlines and memory permit.

## 8. Memory Budgets and Data Representation

Data-Oriented Programming encourages clear data and operation definitions. At higher volumes, storage choices directly dictate bytes read, object allocations, and locality.

### 8.1. Avoid Reading and Copying Unneeded Fields

Suppose a report only needs `accountId` and `amountCents` from 40-field records. Always loading entire objects wastes:

- Database and network I/O on unused columns.
- Memory for unneeded objects and strings.
- CPU for parsing/deserializing.
- Allocations and GC for temporary structures.

A **projection** fetching only required fields trims data flowing through the pipeline. This is often the clearest optimization to apply before changing low-level memory layouts.

### 8.2. AoS and SoA

**Array of Structures (AoS)** stores data record by record:

```text
[
  { x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { x: 3, y: 4, vx: 0.2, vy: 0.1 },
  { x: 5, y: 6, vx: 0.0, vy: 0.3 }
]
```

**Structure of Arrays (SoA)** stores each property in its own array:

```text
x:  [1, 3, 5]
y:  [2, 4, 6]
vx: [0.1, 0.2, 0.0]
vy: [0.2, 0.1, 0.3]
```

| Access Pattern | AoS May Fit | SoA May Fit |
|---|---|---|
| Read every field of one entity | Yes | May require indexing multiple arrays |
| Scan one field across millions of entities | May pull unused fields | Often more convenient |
| Insert/delete one entity | Straightforward per record | Must keep all arrays aligned |
| Vectorize math on one field | Depends on layout and compiler | Often friendlier for contiguous arrays |

In JavaScript, an array of objects does not guarantee C-like `struct[]` physical layout. Typed arrays like `Float32Array` provide structured numeric storage, though with precision and type constraints.

### 8.3. Data Locality and Caches

CPUs fetch memory in cache lines. When a loop reads contiguous memory sequentially, upcoming elements are often already cached. Walking scattered heap objects can trigger cache misses.

**Locality has two forms:**

- **Spatial locality:** nearby data is accessed closely together.
- **Temporal locality:** recently accessed data is likely reused soon.

Still, cache misses are not always the bottleneck. If a program waits on network or database calls, swapping AoS for SoA may yield negligible improvement.

### 8.4. How Do ECS and SIMD Relate to Budgets?

- **ECS (Entity–Component–System):** groups entities by components so systems iterate over matching data sets. In games/simulations, it helps govern which data each system touches and supports batching.
- **SIMD (Single Instruction, Multiple Data):** a vector instruction applying one operation across multiple values. It can raise compute throughput when data is contiguous and math permits.
- **Batching:** groups items to cut orchestration overhead at the cost of temporary memory and wait time.
- **SoA:** narrows reads to needed columns and facilitates vectorization.

No technique automatically guarantees speed. Verify whether the compiler/runtime vectorizes, whether data is large enough, whether memory is truly the bottleneck, and whether conversion overhead exceeds savings.

## 9. Comprehensive Example: Budgeting a Quoting API

Suppose a cart-quoting service has these requirements:

- Average load: 600 requests/s.
- Expected peak load: 900 requests/s.
- Target p95 latency: ≤ 200 ms.
- Target p99 latency: ≤ 350 ms.
- Container memory limit: 512 MiB.
- Monetary values must be exact to the Dong; no dropped transactions.
- Verified load-test capacity: 1,200 requests/s while keeping p95 under target.

### 9.1. Latency Budget

| Component | Target |
|---|---:|
| Parse and validate | 15 ms |
| Queue/worker wait | 20 ms |
| Read cart and pricing rules | 55 ms |
| Compute quote | 25 ms |
| Write/call required dependencies | 55 ms |
| Response | 10 ms |
| Buffer | 20 ms |
| **Total** | **200 ms** |

If tracing reveals data reads take 100 ms instead of 55 ms, that component budget is blown. Investigate root causes: slow queries, missing indexes, exhausted connection pools, cache misses, or network hops. Shaving compute from 25 ms to 5 ms will not offset a 45 ms read overrun when steps are sequential.

### 9.2. Throughput and Concurrency Budget

Verified capacity is 1,200 requests/s. Peak load of 900 requests/s equals 75% of measured capacity. With 120 ms mean duration:

\[
L = 900 \times 0.12 = 108 \text{ average in-flight requests}
\]

For burst resilience, test up to 1,080 requests/s (+20%) while watching p95/p99, queue depth, CPU, and database pools. Never claim 1,200 requests/s holds universally; the number is valid only for the tested environment and workload.

### 9.3. Memory Budget

Assume measured or initial estimates:

| Component | Budget |
|---|---:|
| Runtime and application base | 250 MiB |
| Data cache | 100 MiB |
| Fixed buffers | 40 MiB |
| In-flight requests (160 × 96 KiB) | 15 MiB |
| Peak temporary allocations | 25 MiB |
| **Projected total** | **430 MiB** |
| **Headroom vs. 512 MiB** | **82 MiB (~16%)** |

This budget is tight under fluctuating traffic. You can trim cache size, cut temporary copies, cap concurrency, or raise container limits. Always measure actual peaks and include native memory, metadata, stacks, and GC; never treat 430 MiB as a hard guarantee simply because the column sums cleanly.

### 9.4. Prioritizing Optimization Order

From the budget, a logical investigation order is:

1. Check queries and pools since data reads budget 55 ms and likely dominate latency.
2. Inspect queue depth and concurrency under rising load to prevent unbounded backlogs.
3. Measure allocations and peak memory to see whether the 25 MiB temporary footprint stems from object cloning or serialization.
4. If profiling proves calculation time is genuinely significant, inspect line iteration and fields read.
5. Try batching/SoA/SIMD only when item counts are large enough and measurements confirm gains.

**Do not switch currency to `Float32Array`** to optimize money math. Business correctness outweighs speculative speed; optimizations must preserve precision and rounding rules.

## 10. Measurement: Benchmarks, Load Tests, and Profiling

Different tools answer different questions:

| Method | Question | Example |
|---|---|---|
| Microbenchmark | How long does a specific function/algorithm take? | Measure `calculateQuote` on 10, 100, 10,000 lines |
| Load test | How does the whole system behave under load and concurrency? | 900 requests/s, bursting to 1,080 requests/s |
| Profiling | Where are CPU, memory, and time being spent? | CPU flame graph, heap profile, allocation rate |
| Distributed tracing | Which span consumes time per request? | API → cache → database → payment |

### 10.1. Benchmarks Must Be Stable

A useful benchmark should:

- Use representative inputs covering small, typical, and large sizes.
- Warm up the runtime/JIT where dynamic compilation applies.
- Repeat enough times and report distributions, not a single run.
- Isolate function timing from logging, networking, or unrelated background work.
- Compare on identical hardware, runtime, flags, and datasets.
- Verify output correctness before comparing speed.

Microbenchmarks help pick algorithms, yet cannot replace load tests. Making a function 30% faster barely moves endpoint latency if that function accounts for 2% of request time.

### 10.2. Load Tests Must Mirror Arrival Patterns

Load profiles to consider:

- **Constant rate:** steady traffic to find sustainable capacity.
- **Ramp-up:** gradually increasing load to locate where latency inflects upward.
- **Burst:** sudden load spikes to test queues and headroom.
- **Soak test:** long runs to expose memory leaks, cache bloat, or gradual degradation.
- **Mixed workload:** realistic mix of reads, writes, and batches.

Never treat one short load test as proof for all conditions. Record machine specs, app version, dataset, cache state, worker count, and database limits.

### 10.3. Measuring Memory Across the Lifecycle

Capture snapshots at key stages:

1. Right after process startup.
2. After warm-up and cache population.
3. Under steady load.
4. During peak/burst load.
5. After load drops and GC has had time to collect objects.

Heap failing to drop immediately after a burst does not prove a memory leak: the runtime may retain allocated heap arenas for reuse. Inspect retained objects, reference paths, and RSS over time. A memory leak is unneeded data still kept alive; high allocation churn is a separate issue.

### 10.4. Monitoring Correlated Metrics Together

A practical service dashboard tracks:

- Request rate and completion rate.
- p50/p95/p99 latency.
- Error rate and timeouts.
- Queue depth and queue wait time.
- Active workers / concurrency.
- CPU utilization and throttling.
- Heap, RSS, peak memory, allocation rate.
- Database latency, pool saturation, cache hit ratio.
- Batch size and processing time per item.

Watching CPU alone hides queues backing up behind the database. Watching heap alone misses RSS growth from native buffers. Evaluate performance through a **connected resource picture**.

## 11. Budgeting Workflow and Handling Budget Overruns

Apply this workflow to a new feature or a slow service:

1. **Define workload:** requests/s, items/s, payloads, operation mix, bursts, and large inputs.
2. **Set SLOs:** p95/p99 latency, sustained throughput, error rate, and memory caps.
3. **Map the critical path:** mark sequential steps, parallel steps, I/O, and queues.
4. **Allocate latency budgets:** assign time per span with contingency headroom.
5. **Compute concurrency:** apply Little's Law with throughput and mean duration; validate with telemetry.
6. **Build the memory budget:** base + live + in-flight + buffers + cache + temporary + runtime; leave headroom.
7. **Load test and profile:** locate bottlenecks under representative workloads.
8. **Pick the smallest effective change:** query projection, indexes, fewer copies, bounded queues, batching, or data layout.
9. **Re-measure under identical conditions:** confirm latency, throughput, memory, and correctness all pass.
10. **Monitor post-deployment:** watch workload drift, data growth, and dependency shifts; revise budgets when conditions change.

### When Exceeding the Latency Budget

- If queue wait grows: check concurrency, admission control, arrival rate, and downstream capacity.
- If database spans grow: check query plans, indexes, connection pools, bytes read, and round-trips.
- If CPU spans grow: profile hot functions, algorithms, allocations, and access patterns.
- If network grows: check payload sizes, call counts, deployment regions, and retries.
- If p99 spikes while p50 is flat: hunt outliers, locks, GC pauses, cold paths, skew, and high-tail dependencies.

### When Exceeding the Throughput Budget

- Locate the true limiter: CPU, DB, network, locks, queues, or external service quotas.
- Cut unnecessary work: projections, sensible caching, eliminating redundant steps, avoiding full-dataset loads.
- Evaluate batching when items can share work within latency constraints.
- Scale workers only when downstream has headroom; scaling app servers will not fix a saturated database.
- Apply backpressure to keep the system from accepting more work than it can sustainably finish.

### When Exceeding the Memory Budget

- Hunt long-lived retained objects, unbounded caches, queue backlogs, and temporary copies.
- Cap concurrency and queues by item count or byte size.
- Use streaming/projections rather than loading whole datasets.
- Shrink batch sizes or process in chunks.
- Consider buffer reuse/pooling when profiling proves allocations hurt and lifecycle management stays safe.
- Check native memory, stacks, runtime overhead, and container limits.

## 12. Trade-Offs to Weigh in Decisions

| Change | Potential Benefit | Cost / Risk |
|---|---|---|
| Increase concurrency | Raises throughput when capacity remains | Increases in-flight memory, contention, downstream load |
| Increase batch size | Cuts per-item overhead, raises throughput | Raises queue wait, peak memory, retry blast radius |
| Cache more data | Cuts I/O and read latency | Increases memory, invalidation complexity, stale data risk |
| Copy immutable data | Easier state tracking, less shared mutability | Increases allocations and memory bandwidth |
| Owned mutation | Cuts copies in tight loops | Requires strict aliasing and write-authority control |
| SoA | Efficient column scans and vectorization | Multiple arrays, index alignment, higher code complexity |
| SIMD | Boosts math throughput where applicable | Hardware/runtime dependent, tail/alignment handling |
| Reduce precision | Saves memory/bandwidth | Can introduce numeric error; unfit for many domains |
| Scale-out | Increases total capacity | Raises cost and pressure on shared dependencies |

No choice is optimal independent of requirements. In financial systems, correctness and rounding rules outweigh shaving a few bytes. In physics simulations, acceptable precision and throughput may dominate. In interactive APIs, tail latency and queue wait often matter more than maximum batch throughput.

## 13. Budget Table Template for Projects

Start with a simple table and replace assumptions with measured values:

| Group | Metric | Target | Where Measured | Status |
|---|---|---:|---|---|
| Latency | p95 end-to-end | ≤ 200 ms | API histogram | Not measured |
| Latency | p99 end-to-end | ≤ 350 ms | API histogram | Not measured |
| Throughput | Sustained request rate | ≥ 900 requests/s | Load test | Not measured |
| Throughput | Peak tested capacity | ≥ 1,200 requests/s | Load test | Not measured |
| Queue | Max queue wait | ≤ 20 ms target | Queue metrics | Not measured |
| Memory | Container peak | ≤ 512 MiB | Runtime/container metrics | Not measured |
| Memory | In-flight memory | ≤ 20 MiB target | Heap/profile + concurrency | Not measured |
| Correctness | Lost/double-counted transactions | 0 per contract | Integration/replay tests | Not measured |

This is an **illustrative template**, not measurements from a real product. In a real project, every row needs an owner, measurement window, workload, telemetry source, and breach response.

### Distinguishing Targets, Assumptions, and Measurements

- **Target:** level the system must achieve.
- **Assumption:** premise used during design that requires verification.
- **Measurement:** actual figures observed in a specific environment and workload.
- **Limit:** hard boundary of the platform or contract.
- **Headroom:** spare capacity reserved to absorb fluctuations.

Never relabel an assumption as a "benchmark result" in reports. For example, computing Little's Law from 900 requests/s and 120 ms gives an **estimated average concurrency under assumptions**—not proof that the live system actually runs 108 in-flight requests.

## 14. Practice Exercises

### Exercise 1 — Computing Concurrency

An API completes 500 requests/s. Mean duration from arrival to completion is 80 ms.

- Compute average in-flight requests using Little's Law.
- If mean latency rises to 200 ms while throughput stays constant, how does average concurrency change?
- Why can you not conclude p95 equals 80 ms?

**Hint:** convert milliseconds to seconds; use \(L=\lambda W\). Little's Law uses mean duration, not percentiles.

### Exercise 2 — Splitting a Latency Budget

A request has a p95 target of 250 ms. Tracing shows parse 10 ms, queue 70 ms, database 90 ms, compute 15 ms, and response 10 ms.

- What is the sum of sequential spans?
- Which component consumes the largest share of the budget?
- Should optimizing the 15 ms computation with SIMD be top priority? Why or why not?
- What else should be measured to see whether queue wait grows with load?

**Hint:** summing sequential spans gives 195 ms, leaving 55 ms for overhead/buffer under simple addition. Queue and database are primary investigation targets before optimizing minor compute; verify the critical path and real distributions.

### Exercise 3 — Computing a Memory Budget

A service has a 768 MiB limit. Base/runtime is 300 MiB, cache 180 MiB, buffers 60 MiB. There are 240 in-flight requests holding 512 KiB of temporary data each, plus 40 MiB other temporary peak.

- Estimate total memory under this simple model.
- How much headroom remains?
- What happens if concurrency doubles?
- Name two ways to reduce memory without breaking business outputs.

**Hint:** 240 × 512 KiB = 120 MiB; total is 700 MiB, headroom ~68 MiB. Doubling concurrency adds 120 MiB and breaches the limit in this model. Options include capping concurrency, cutting copies, streaming, or bounded cache reduction.

### Exercise 4 — Batching and Latency

A pipeline ingests events averaging 2,000 events/s. Processing a batch of 100 events takes 10 ms; a batch of 1,000 events takes 65 ms.

- Compute theoretical processing throughput considering batch execution time alone.
- Why is that not enough to conclude batch 1,000 is superior?
- Which additional metrics must be measured?

**Hint:** 100/0.010 = 10,000 events/s; 1,000/0.065 ≈ 15,385 events/s. Yet you still need batch-accumulation wait time, queueing, memory, end-to-end p95/p99, retries, and payload sizes.

### Exercise 5 — Choosing Optimization Techniques

An endpoint takes 400 ms at p95: 320 ms in database queries, 50 ms in networking, and 30 ms in computation. You consider rewriting the computation in SIMD.

- Does this hypothesis align with the measurements?
- Suggest three investigation paths likely to yield bigger impact.
- When does SIMD become worth testing?

**Hint:** computation accounts for just 7.5% of total latency by simple addition; SIMD will not fix 320 ms of database work. Inspect query plans/indexes, projections, and round-trips/caching; try SIMD only when profiling proves computation over large datasets is the bottleneck.

## 15. Key Takeaways

- **Define workload first:** average/peak traffic, payloads, access patterns, operation mix, and correctness rules.
- **Latency is a distribution:** monitor p50/p95/p99, critical path, queue wait, and dependencies—not averages alone.
- **Throughput needs units:** requests/s can mask the number of items or bytes processed per request.
- **Concurrency connects latency and throughput:** apply \(L=\lambda W\) in steady state with consistent units.
- **Memory is the sum of many regions:** base, live, in-flight, queues, buffers, cache, temporary, and runtime; watch peak and headroom.
- **Batching and concurrency carry trade-offs:** they can lift throughput while raising queueing, latency, and memory.
- **Measure before optimizing:** profiling and load tests decide whether projections, SoA, ECS, batching, or SIMD belong.

Budgeting is not predicting every cost upfront with perfect accuracy. It turns goals into quantitative hypotheses, measures reality, pinpoints bottlenecks, and updates designs accordingly. In data-oriented programming, knowing **which data is read, how long it is held, where it is copied, and how it is processed** balances clarity against latency, throughput, and memory.
