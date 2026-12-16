# Choosing Batch Size, Buffer Capacity, and Concurrency

Batch size, buffer capacity, and the number of concurrent operations (concurrency) determine how a dataflow pipeline uses CPU, memory, network, and downstream services. These three parameters are closely related but not interchangeable:

- **Batch size** determines how many items are grouped before processing or forwarding.
- **Buffer capacity** bounds how many items wait between stages.
- **Concurrency** limits how many tasks or operations are permitted to execute at the same time.

Large batches can reduce per-record overhead, but increase wait time to fill a batch. Large buffers absorb short bursts, but consume memory and can increase queue wait. High concurrency helps hide I/O latency, but can exhaust connection pools, increase contention, or push downstream into overload.

There is no single optimal set of values for every pipeline. Selection should start from target throughput, latency budget, payload distribution, downstream speed, memory budget, and overload behavior. Then use formulas for initial estimates, benchmark with representative workloads, and tune one parameter at a time in a controlled manner.

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. Scope covers sizing batches, buffers, and in-flight concurrency for synchronous, asynchronous, and distributed pipelines; connecting with backpressure, queueing, Little's Law, executors, and Reactive Streams.

## 1. Distinguishing the Three Parameters

| Parameter | Controls | Common Units | Primary Impact |
| --- | --- | --- | --- |
| Batch size | Items per processing/send call | items/batch or bytes/batch | Amortizes overhead, batching latency, temporary memory |
| Buffer capacity | Max items waiting | items or bytes | Burst absorption, queue wait, memory |
| Concurrency | Operations allowed in-flight | tasks, requests, or workers | Throughput, resource usage, contention |

For example, a pipeline receives events, groups 100 events into a batch to write to a database, allows up to 4 batches writing concurrently, and holds up to 500 events waiting before the write stage:

- Batch size = 100 events;
- Write concurrency = 4 batches;
- Waiting buffer = 500 events.

If each batch takes an average of 20 ms to write, theoretically the stage can handle around 4 × 100 / 0.02 = 20,000 events/second when the database is fast enough and other overhead is negligible. The 500-event buffer only absorbs bursts; it does not raise sustainable throughput above the 20,000 events/second limit.

### Distinguishing Concurrency and Parallelism

- **Concurrency** is the number of tasks that can overlap in progress over the same time span. Many I/O requests can be in-flight even with only a few active threads.
- **Parallelism** is the number of tasks genuinely executing simultaneously on multiple execution resources, usually CPU cores or workers.

A service with concurrency 500 and only 8 CPU workers can still have 500 I/O requests waiting on responses. That does not mean 500 CPU computations are running in parallel.

## 2. Starting from Goals and Constraints

Before setting batch size, buffer, or concurrency, write down:

| Category | Required Data |
| --- | --- |
| Arrival | Average/peak rate, burst duration, payload size, partition/key count |
| Service | Processing time, downstream latency, batch overhead, variance |
| SLA | Throughput, p95/p99 latency, deadline, backlog drain time |
| Resource | CPU, heap/off-heap, network, connection pool, file descriptors |
| Correctness | Ordering, duplicates, retries, timeouts, transaction boundaries |
| Overload | Block, reject, drop, pause source, spill to disk, or durable handoff |
| Recovery | Restart behavior, replay, checkpoint, and backlog after outage |

### Translating SLA into Per-Stage Budgets

If the end-to-end latency budget is 500 ms, you cannot let a single queue wait 500 ms and still expect the whole pipeline to meet its SLA. Divide the budget:

\[
T_{end-to-end} =
T_{queue} + T_{batch} + T_{process} +
T_{network} + T_{sink} + T_{other}
\]

Illustrative budget example:

| Component | Budget |
| --- | ---: |
| Queue wait | 60 ms |
| Batch formation | 50 ms |
| Transform | 80 ms |
| Network/serialization | 70 ms |
| Sink commit | 160 ms |
| Headroom | 80 ms |
| **Total** | **500 ms** |

This is an initial allocation, not a direct addition of independent p99s to derive end-to-end p99. Measure actual end-to-end latency because tail latencies across multiple stages can compound and correlate.

### Apply Hard Constraints Before Optimizing

A configuration is disqualified if it:

- Fails latency or deadline requirements;
- Exceeds memory/CPU/container limits;
- Sends more requests than downstream can accept;
- Breaks ordering or transaction semantics;
- Has undefined overload behavior;
- Cannot drain or recover backlogs within required times.

Optimizing throughput is meaningless if the system violates correctness or SLAs.

## 3. Measuring Throughput, Latency, and Service Time

Do not size purely from averages. At minimum, measure:

- **Arrival rate (λ):** items arriving per second;
- **Completion throughput:** items completed per second;
- **Service time:** time a stage actually spends processing an item or batch;
- **Queue wait:** time an item waits before processing;
- **End-to-end latency:** from item receipt to result commit;
- **In-flight:** admitted operations not yet terminal;
- **Batch fill time:** time to accumulate a batch;
- **Payload size:** bytes/item and bytes/batch.

### Separating Queue Wait from Processing Time

A stage with an 8 ms processing time and 300 ms queue wait still produces high latency. Measuring only the callback or database call misses time spent waiting in buffers.

Record timestamps at boundaries:

1. Item received/admitted;
2. Item enters buffer;
3. Batch closes;
4. Worker starts processing;
5. Downstream request starts;
6. Response/commit completes.

From there, separate wait time, batching time, execution time, and downstream time.

### Use Percentiles Instead of Only Averages

Track p50, p95, and p99 for queue wait, batch wait, and end-to-end latency. A configuration with high average throughput whose p99 misses the deadline may be unsuitable.

Histograms should use buckets aligned with the SLA. Avoid high-cardinality metric labels such as event ID, user ID, or request ID; those IDs belong in traces/logs.

## 4. Little's Law for Estimating In-Flight and Queues

Little's Law:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of items in a system or defined waiting region;
- \(\lambda\): average throughput passing through that region;
- \(W\): average time an item spends in that region.

For example, a stage completes 2,000 requests/second and each request spends an average of 40 ms in the stage:

\[
L = 2000 \times 0.040 = 80\ requests
\]

On average, roughly 80 in-flight requests are needed in the stage to sustain that throughput, provided the system is stable and metrics share the same boundary.

### Applying Specifically to a Queue

\[
L_q = \lambda \times W_q
\]

If the arrival/completion rate through a queue is 2,000 items/second and average queue wait is 25 ms:

\[
L_q = 2000 \times 0.025 = 50\ items
\]

This is the average waiting item count, not the maximum capacity to configure. Capacity must also factor in bursts, variance, memory budgets, and maximum permitted queue wait.

### Conditions of Use

Little's Law applies to stable systems over a sufficiently long observation window, with throughput and time measured at the same boundary. If backlog grows continuously, the system is not stable; do not substitute arrival rate for completion rate to infer a steady queue size.

When arrival rate exceeds completion rate:

\[
\frac{dQ}{dt} \approx \lambda_{in} - \lambda_{out}
\]

The backlog will grow. Enlarging buffers only delays filling up; you must reduce input, add real processing capacity, optimize bottlenecks, or persist durably.

## 5. Choosing Batch Size by Overhead and Latency

Batching groups multiple items into one call to amortize fixed costs such as network round trips, transaction setup, serialization framing, or function dispatch.

Suppose:

- Each batch has \(B\) items;
- Fixed cost per batch is \(t_0\);
- Variable processing cost per item is \(t_i\).

Approximate batch time:

\[
T_{batch} = t_0 + B \times t_i
\]

Fixed cost amortized per item:

\[
overhead/item = \frac{t_0}{B}
\]

Larger batches reduce overhead/item, but increase accumulation wait time, temporary memory, and retry unit size.

### Example: Amortizing Network Overhead

A sink takes about 4 ms for setup/round-trip per batch plus 0.05 ms/item. With a batch of 1 item, approximate time is 4.05 ms/item. With a batch of 80 items, one batch takes 8 ms, equivalent to about 0.1 ms/item if there is no contention and the pipeline feeds steadily.

This calculation is only a simple model. Databases, brokers, or APIs may have batch limits, nonlinear costs, lock contention, and server-side queueing. Benchmark under representative load.

### Batch Wait When Waiting for Count

If items arrive evenly at rate \(\lambda\) items/second and a batch flushes only upon reaching \(B\) items:

- Time from the first item until the batch is full is roughly \((B-1)/\lambda\);
- With steady arrivals, average wait time inside the batch is roughly \((B-1)/(2\lambda)\).

Example with B = 100 and λ = 1,000 items/second:

\[
T_{fill,max} \approx 99/1000 = 99\ ms
\]

\[
T_{fill,avg} \approx 99/(2 \times 1000) = 49.5\ ms
\]

If the SLA does not permit waiting nearly 100 ms, reduce batch size or use a time-based flush.

### Flushing by Count or Time

A practical batcher typically flushes when:

- `maxBatchSize` is reached;
- `maxWait` expires;
- The caller explicitly requests a flush;
- The pipeline begins shutdown/drain.

This bounds hold time during low traffic while still leveraging batching under high traffic.

### Byte-Based Batch Sizing

Item count does not accurately reflect memory/network when payload sizes vary. Bound all three:

- `maxBatchItems`;
- `maxBatchBytes`;
- `maxBatchWait`.

For instance, 100 tiny JSON items may be only a few dozen KB, whereas 100 events containing binary payloads may be tens of MB. A byte limit avoids excessive allocations and oversized requests rejected by the server.

## 6. Choosing Batch Size by Throughput and Service Capacity

Batch size alone does not dictate throughput. Consider batch processing time, concurrent batches allowed, and sink capacity.

Suppose:

- A batch contains B items;
- One batch finishes in Tb seconds;
- Cb batches are processed concurrently.

Approximate theoretical throughput:

\[
\mu \approx \frac{B \times C_b}{T_b}
\]

Example with B = 100, Cb = 4, Tb = 20 ms:

\[
\mu \approx \frac{100 \times 4}{0.020}
= 20,000\ items/s
\]

This is estimated capacity assuming batches actually execute in parallel, the sink tolerates four concurrent batches, and no other bottleneck exists. If a database safely handles only two large concurrent transactions, increasing Cb to 8 may drop throughput due to lock, I/O, or connection contention.

### Batch Size and Retry Blast Radius

Large batches reduce call count but expand the number of items in a single retry unit:

- One transient error can force the entire batch to be resent;
- One poison record can fail an entire batch if the sink processes atomically;
- Large transactions can hold locks longer;
- Duplicate retries can multiply side effects if the sink is not idempotent.

If a batch contains independent items, use partial failures or batch splitting to isolate bad records. If full-batch atomicity is required, verify transaction size, lock duration, and sink limits.

### Initial Selection Guidelines

1. Start with a batch small enough to satisfy latency at low traffic.
2. Step up batch size to measure how far overhead/item drops.
3. Stop increasing when throughput plateaus or p95/p99, memory, or retry cost degrades.
4. Set max item count, max bytes, and max wait to bound risk when payloads or arrivals shift.
5. Test partial failures, retries, and shutdown flushes.

## 7. Choosing Buffer Capacity by Burst and Memory Budget

Buffers absorb short-term rate mismatches. They do not increase a stage's sustainable throughput.

### Estimating Burst Backlog

If input rate during a burst is λin, output rate is λout, and burst duration is T, backlog grows roughly by:

\[
\Delta Q \approx
\max(0, \lambda_{in} - \lambda_{out}) \times T
\]

Example: 8,000 items/s input while the stage processes 5,000 items/s for a 2-second burst:

\[
\Delta Q = (8000 - 5000) \times 2 = 6000\ items
\]

The buffer needs to hold roughly 6,000 items to avoid blocking/dropping during this burst, excluding existing backlog and headroom. If bursts repeat before queues drain, simulate a burst sequence rather than a single isolated burst.

### Drain Time After a Burst

After the burst, suppose input returns to λnormal and output capacity is μ; backlog Q drains when μ exceeds λnormal:

\[
T_{drain} \approx
\frac{Q}{\mu - \lambda_{normal}}
\]

With Q = 6,000, capacity 5,000 items/s, and normal input 2,000 items/s:

\[
T_{drain} = 6000/(5000-2000) = 2\ seconds
\]

If capacity only matches normal input, the backlog never shrinks on its own. Buffers cannot compensate for sustained capacity deficits.

### Estimating Memory

With N waiting items and average payload S bytes:

\[
M_{payload} \approx N \times S
\]

Actual memory also includes object headers, references, queue nodes, wrappers, serialized copies, compression buffers, and allocator overhead:

\[
M_{total} \approx N \times
(S + O_{object} + O_{queue})
+ M_{copies} + M_{batch}
\]

This is a budgeting model; actual heap/off-heap must be measured via profiler or load test. If payload sizes are skewed, use p95/p99 or a reasonable worst case rather than just the average.

### Memory Budget Example

Suppose 4,000 events must be held, each with a 3 KB average payload and 1 KB object/queue overhead:

\[
M \approx 4000 \times (3 + 1)\ KB
= 16\ MB
\]

If each event is copied once during serialization and batch buffers hold another 8 MB, footprint can exceed 24 MB. This excludes GC headroom and data sitting in other queues.

### Bound Both Item Count and Bytes

A queue bounded only by item count can still exceed memory budgets when items are large. For variable payloads, consider:

- Queue item capacity;
- Byte budget/semaphore weighted by payload;
- Max payload size;
- Max batch bytes;
- Max in-flight bytes in network/clients.

If a byte permit is acquired on enqueue, it must be released on all success, failure, rejection, and cancellation paths. Leaking permits will stall pipeline ingestion even when the queue is empty.

## 8. Bounded Buffers, Queue Policies, and Overload

A finite queue turns overload into an observable, handleable event. Infinite queues usually just delay failure until memory runs out.

### Common Policies

| Policy | Behavior | Suitable When |
| --- | --- | --- |
| Block/backpressure | Producer waits for capacity | Producer can wait and is not an event loop |
| Reject | Rejects new item/task | Caller can retry/fail explicitly |
| Drop newest | Discards new item | Newer data is less critical or sampling is acceptable |
| Drop oldest | Discards old item | Latest state takes priority, e.g., dashboards |
| Coalesce | Merges multiple updates into one | Updates for the same key supersede earlier ones |
| Spill to disk | Moves backlog to storage | Must absorb outages longer than memory budget |
| Durable handoff | Writes to broker/log | Needs replay and delivery across restarts |

Policies must align with business semantics. Do not drop audit/payment/order events without durable recovery or reconciliation.

### Sizing Queue Capacity by Latency Budget

Large queues raise queue wait when consumers approach saturation. If a stage processes μ items/s on average and the queue holds N items, ideal drain time with no new input is roughly:

\[
W_{drain} \approx N/\mu
\]

A 10,000-item queue at 2,000 items/s capacity represents about 5 seconds of backlog. If the deadline is only 500 ms, that queue is too large for the workload even if memory allows it.

### Queue Wait and Overload Feedback

When queue wait exceeds budget:

- Lower admission rate or pause the source if possible;
- Reduce batch wait or drop optional steps;
- Scale consumers if the bottleneck is parallelizable;
- Reject/drop per policy;
- Divert data to durable buffers;
- Alert before queues hit 100% full.

Do not alert only at 100% queue capacity. Rapidly rising queue wait is usually an earlier signal.

## 9. Choosing Concurrency for CPU-Bound Stages

For CPU-bound work, useful worker count is typically close to the CPU cores allocated to the process, though it also depends on GC time, contention, native calls, and other workloads on the host.

### Starting Point

- Start with workers near the allocated CPU core count;
- Measure CPU utilization, throughput, context switches, GC, and p99;
- Increase workers in small steps;
- Stop when throughput stops scaling proportionally or latency/contention worsens.

If a container is limited to 4 CPUs, configuring 32 CPU workers does not create 32 cores. It can raise context switching and queueing.

### Do Not Share One Pool for All Work Types

CPU transformations and blocking I/O have different characteristics:

| Workload | Resource Held | How to Choose Concurrency |
| --- | --- | --- |
| CPU-bound | CPU cores | Near allocated cores, tuned by benchmark |
| Blocking I/O | Thread waiting on network/disk | Can exceed cores, but must be bounded by downstream |
| Async I/O | In-flight requests, not necessarily holding threads | Based on latency, connections, and service quotas |
| Mixed | CPU + I/O | Split stages/pools or use suitable schedulers |

Do not grow a CPU pool just because HTTP responses are slow. If workers block on I/O, consider async clients or a dedicated I/O executor with bounded admission.

## 10. Choosing Concurrency for I/O-Bound Stages

For I/O-bound stages, Little's Law estimates in-flight requests:

\[
C \approx \lambda \times W
\]

If 600 requests/s are needed and average response time is 120 ms:

\[
C \approx 600 \times 0.120 = 72
\]

Roughly 72 in-flight requests is an estimate to sustain that throughput if downstream can serve them. It does not mean creating 72 threads.

### Apply Downstream Limits

Final concurrency cannot exceed constraints such as:

- HTTP connection pool or max concurrent streams;
- Database connection pool and transaction capacity;
- Broker partition/consumer quotas;
- API rate limits;
- Server-side request concurrency;
- Downstream CPU/memory budgets.

If downstream only allows 40 concurrent requests, configuring client concurrency to 100 can create a queue of 60 waiting requests and raise latency without increasing throughput.

### Bulkheads and Semaphores

A Semaphore can bound in-flight operations:

```java
Semaphore permits = new Semaphore(40);

boolean acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new RejectedExecutionException("downstream capacity exhausted");
}

try {
    callDownstream();
} finally {
    permits.release();
}
```

This example is for blocking calls. For async operations, do not release the permit right after creating the future; release when the future reaches a terminal state:

```java
if (!permits.tryAcquire()) {
    return CompletableFuture.failedFuture(
        new RejectedExecutionException("too many in-flight requests")
    );
}

try {
    return client.callAsync()
        .whenComplete((value, error) -> permits.release());
} catch (RuntimeException error) {
    permits.release();
    throw error;
}
```

Test synchronous throws during request creation, future success, future failure, and cancellation. Every admission must release exactly one permit. If cancelling a future does not stop the underlying network request, permit release must reflect when the request actually stops consuming capacity per client contract.

The async snippet assumes a terminal future means the request stopped occupying capacity. If cancel only cancels the future view while the HTTP request keeps running, retain the client request handle and release the permit when the request genuinely completes or cancels at the transport layer.

## 11. Coordinating Batch Size, Buffers, and Concurrency

The three parameters must be sized together because they govern how many items are waiting, processing, and potentially held in memory.

Suppose:

- B: items in a batch;
- C: in-flight batches;
- Q: max items waiting before the stage;
- S: average payload/overhead per item.

Estimated items held in the stage:

\[
N_{stage} \approx Q + B \times C + B_{forming}
\]

Where Bforming represents items currently accumulating into a batch not yet submitted. If the batcher spans multiple partitions/keys, multiple batches may be open at once; in that case sum forming batches across all keys.

Estimated memory:

\[
M_{stage} \approx N_{stage} \times S_{effective}
+ M_{copies} + M_{client}
\]

This is a capacity model, not a substitute for heap/off-heap measurement.

### Coordination Example

Suppose:

- Batch size 100 items;
- Up to 4 batches writing concurrently;
- Waiting buffer 500 items;
- Forming batch can hold up to 100 more items;
- Payload plus overhead 4 KB/item.

Approximate items held in the stage:

\[
N = 500 + (100 \times 4) + 100 = 1000
\]

Approximate payload/overhead memory is 1000 × 4 KB = 4 MB, excluding client buffers, serialization copies, queue metadata, and downstream.

### Tuning Order

When throughput falls short:

1. Identify the bottleneck: CPU, network, sink, queue, or lock.
2. If per-request overhead is high, try raising batch size within the latency budget.
3. If an I/O stage waits on responses and downstream has spare capacity, try raising concurrency.
4. If input bursts are short and the stage can drain, size buffers to absorb bursts within memory budget.
5. If queues grow continuously, fix capacity/admission or the bottleneck; do not keep enlarging buffers.

Do not raise all three simultaneously. Changing multiple variables obscures which change caused gains or regressions.

## 12. Backpressure Must Span the Entire Pipeline

A graph has many edges, each with its own buffer. If upstream keeps emitting while downstream is slow, the backlog simply shifts from one queue to another.

```mermaid
flowchart LR
    S["Source"] --> Q1["Buffer A"]
    Q1 --> A["Transform"]
    A --> Q2["Buffer B"]
    Q2 --> B["Batch writer"]
    B --> DB["Database"]
    DB -. "capacity feedback" .-> B
    B -. "backpressure" .-> A
    A -. "backpressure" .-> S
```

### Feedback Mechanisms

- Pull-based sources read only as downstream demand allows;
- Reactive Streams request(n) caps emitted items;
- Bounded queues reject or block producers;
- Semaphores bound in-flight operations;
- Rate limiters cap requests per unit time;
- Broker consumers pause/resume per partition;
- Durable queues retain data when consumers temporarily fall behind.

### Per-Edge Buffers

For a multi-stage graph, size each edge independently based on:

- Payload size and memory budget;
- Consumer processing rate;
- Burst duration;
- Remaining latency budget;
- Producer's ability to pause/retry;
- Data criticality.

Do not simply sum all queue capacities and treat them as a single buffer. Items may be copied or exist concurrently across stages; check ownership and data lifetime.

### Backpressure Is Not Rate Limiting

- Backpressure propagates capacity signals from consumer back to producer.
- Rate limiting caps speed over time, potentially independent of queue depth.
- Concurrency limiting bounds in-flight operations.

A pipeline may need all three. For example, a downstream API caps at 100 requests/s and at most 20 concurrent requests; the source must also pause when queues hit thresholds.

## 13. Sizing Multi-Stage and Fan-Out Pipelines

No stage exists in isolation. Graph throughput is bounded by the stage with the lowest sustainable capacity, absent adequate buffering/durable handoffs and scaling.

\[
\mu_{pipeline} \leq \min(\mu_1, \mu_2, \ldots, \mu_n)
\]

With fan-out, one event can produce multiple outputs. If one input generates an average of F downstream items, that branch's output rate is roughly:

\[
\lambda_{branch} = \lambda_{input} \times F
\]

For example, a 2,000 events/s source produces 3 analytics records and 1 audit record per event. The analytics branch receives about 6,000 records/s, while the audit branch receives 2,000 records/s. Size buffers and concurrency to each branch's rate.

### Joins and Skew

Joins waiting on multiple inputs can hold state and buffers until matching data arrives. If one branch lags or keys are skewed:

- Buffers on the fast branch can grow;
- Join in-flight state increases;
- End-to-end latency is governed by the slow branch;
- One hot key can create its own backlog.

Do not rely only on aggregate throughput. Measure lag, queues, and service time per partition/key group or operator.

### Fan-Out Can Multiply Memory

If the same payload sits in 4 subscriber buffers, footprint can approach 4x payload references/metadata; if the implementation copies payloads, it can grow even more. Verify whether immutable objects are shared or buffers are copied.

## 14. Sizing Example: Batch Database Writes

Assumed requirements:

- Average input 5,000 events/s, peak 8,000 events/s for 2 seconds;
- Sink writes batches of 100 events;
- One batch takes an average of 25 ms;
- Database accepts at most 6 concurrent transactions;
- Queue wait budget 100 ms;
- Payload plus overhead 2 KB/event.

### Step 1: Estimate Capacity at Concurrency 6

\[
\mu \approx \frac{100 \times 6}{0.025}
= 24,000\ events/s
\]

This is a theoretical estimate. Measure empirically because databases can slow down when six transactions write concurrently.

### Step 2: Calculate Burst Backlog

If the stage sustains only 6,000 events/s under peak conditions:

\[
\Delta Q = (8000 - 6000) \times 2
= 4000\ events
\]

The 6,000 events/s figure here is an assumed measured sustained capacity during peak; it can be lower than Step 1's theoretical estimate due to contention, higher batch latency, or other bottlenecks. In production sizing, use measured capacity rather than treating theoretical formulas as guarantees.

A 4,000-item queue capacity suffices for this idealized burst only if the queue starts empty. In practice, add headroom and pre-burst backlog.

### Step 3: Check Queue Wait

With consumer throughput of 6,000 events/s, a 4,000-item backlog corresponds to:

\[
W_{drain} \approx 4000/6000 = 0.667\ s
\]

This queue exceeds the 100 ms queue wait budget. Therefore, do not hold 4,000 items in memory if the 100 ms latency SLA is strict. Pause/reject the source, use a durable handoff, or add sink capacity if the database permits.

### Step 4: Check Memory

4,000 events × 2 KB ≈ 8 MB payload/overhead, excluding batch buffers, serialized copies, queue metadata, and headroom. Memory may be acceptable while latency still fails; memory budget is not the only criterion.

### Step 5: Decision

A viable configuration could be:

- Batch 100, max wait 20 ms;
- Max concurrency 6 per database limits;
- Short queue aligned with latency budget;
- Source pause or durable handoff when peaks exceed capacity;
- Alerts on queue wait and database latency.

Do not raise concurrency past connection/transaction limits merely to absorb bursts.

## 15. Sizing Example: Asynchronous HTTP API Calls

Assumed requirements: 500 responses/s needed; average response time 100 ms; downstream permits at most 80 concurrent requests and a rate limit of 600 requests/s.

By Little's Law:

\[
C \approx 500 \times 0.1 = 50
\]

Roughly 50 in-flight requests is a starting point. Downstream limits at 80, so test concurrency 50–60, then measure p95/p99 and error rates. 500 threads are not needed if the HTTP client is asynchronous.

If response time rises to 300 ms under high load:

\[
C \approx 500 \times 0.3 = 150
\]

However, downstream allows only 80 concurrent requests. This indicates insufficient capacity to sustain 500 responses/s at that latency. Raising concurrency to 150 would violate quotas and could worsen latency. Reduce arrivals, optimize the API, cache, or revise the SLA.

### Combining Rate and Concurrency Limits

- Rate limiter: do not exceed 600 requests/s;
- Semaphore/bulkhead: at most 80 in-flight requests;
- Bounded pending queue: bound requests awaiting admission;
- Deadline: do not send requests when remaining budget is insufficient;
- Retry: retry only eligible failures, with backoff and a retry budget.

## 16. Java: Bounded Executor and In-Flight Limits

The following example demonstrates an executor with a bounded queue and a semaphore bounding admitted operations. The submit method resides inside a class with application-defined process and Request types. AbortPolicy makes admission failures explicit when the queue is full:

```java
int workers = 8;
int queueCapacity = 32;
int maxInFlight = 40;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);

Semaphore inFlight = new Semaphore(maxInFlight);

void submit(Request request) {
    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException("in-flight limit reached");
    }

    try {
        executor.execute(() -> {
            try {
                process(request);
            } finally {
                inFlight.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        inFlight.release();
        throw rejected;
    }
}
```

Here, the permit is acquired before submission and released if the executor rejects or the task completes. If tasks can be cancelled before starting, a wrapper must ensure the permit is also released exactly once for tasks purged from the queue. A simple approach is a task wrapper with atomic state guarding release across run/cancel/reject.

### Why Not Default to CallerRunsPolicy?

CallerRunsPolicy forces the submitting thread to execute the task when the pool is full, providing feedback but potentially running blocking work on an event loop or request thread. Use it only when caller threads are permitted to run tasks and latency behavior has been measured.

### Graceful Shutdown

```java
executor.shutdown();
if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    List<Runnable> neverStarted = executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        logger.warn("Executor did not terminate");
    }
}
```

In real applications, stop admission first, wait for in-flight tasks to drain, then shut down the executor. If tasks are removed from the queue by shutdownNow, handle their permits/resources explicitly; do not assume unstarted tasks clean up automatically.

## 17. Benchmarking and Tuning Process

Each tuning round should adjust only one group of parameters so you know what caused the outcome.

### Preparing the Benchmark

1. Use datasets and payload distributions close to production.
2. Apply controlled source rates, covering both steady loads and bursts.
3. Fix CPU/memory/network quotas.
4. Measure a baseline with small batches, bounded buffers, and conservative concurrency.
5. Record throughput, p50/p95/p99, queue wait, in-flight, memory, CPU, GC, and downstream errors.
6. Run long enough to clear warm-up and observe steady state.
7. Repeat to determine variance.

### Tuning Matrix

| Experiment | Change | Observe |
| --- | --- | --- |
| Batch | Step up B | Throughput, batch wait, p99, retry cost |
| Buffer | Increase/decrease Q | Queue wait, memory, burst drain, drops/rejects |
| Concurrency | Step up C | Throughput, downstream latency, pool wait, errors |
| Flush timer | Decrease/increase maxWait | Low-volume latency and batch fill ratio |
| Payload | Use p95/p99 sizes | Byte budget, GC, serialization, network |
| Overload | Push input past capacity | Admission, backpressure, bounded memory |

### Stop Criteria

Stop increasing parameters when:

- Throughput stops increasing significantly;
- p95/p99 exceeds SLA;
- Queue wait or backlog grows continuously;
- CPU/GC/context switching increases without throughput gains;
- Downstream errors, timeouts, or connection waits rise;
- Memory/GC pressure exceeds budget;
- Retries amplify load.

### Optimizing by Bottleneck

| Symptom | Action Direction |
| --- | --- |
| CPU near saturation, CPU queue growing | Optimize transforms, cut allocations, tune CPU parallelism |
| Low CPU, high I/O pending | Async I/O or increase concurrency within quotas |
| Sink latency climbs with concurrency | Reduce concurrency, size batches sensibly, optimize sink |
| Queue wait rises while service time is stable | Admission/backpressure or increase consumer capacity |
| GC pauses and allocations climb | Shrink batches/buffers/copies, optimize object lifetimes |
| One partition lags high | Handle skew/hot keys, repartition, or isolate keys |
| Retry rate rises with load | Lower admission, exponential backoff, retry budget |

## 18. Anti-Patterns When Sizing Batches, Buffers, and Concurrency

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Unbounded queue | Memory grows until OOM | Bounded queues and overload policies |
| Huge buffer to mask missing throughput | Queue wait and stale data climb | Increase real capacity or curb admission |
| Overly large batches | Batch wait latency, memory, and retry blast radius surge | Max items + max bytes + max wait |
| Overly tiny batches | Excess round-trips and overhead | Raise batch size until throughput plateaus |
| Arbitrary thread count for concurrency | Pool contention or downstream overload | Size by service time, quotas, and benchmarks |
| Using CPU pool for blocking I/O | Workers tied up waiting | Separate pools or async I/O |
| Missing Semaphore release on failure | Permit leak, pipeline halts admission | Release once on every terminal path |
| Bounding only by item count | Large payloads blow memory | Byte budgets and max payloads |
| Immediate retry on rejection | Retry storms and fuller queues | Backoff, jitter, and retry budgets |
| Measuring only averages | Tail latency hidden | p95/p99 histograms and queue wait |
| Raising batch, buffer, concurrency together | Cannot tell which variable caused change | Tune one group at a time and keep baselines |
| Not flushing on shutdown | In-progress batches lost | Stop admission, drain, and flush by deadline |

## 19. Parameter Selection Checklist

### Batch

- [ ] Measured fixed overhead and per-item cost.
- [ ] Batch size meets latency budget.
- [ ] Max item count, max bytes, and max wait enforced.
- [ ] Verified transaction size, retries, and poison records.
- [ ] Flush/drain behavior implemented on shutdown.

### Buffer

- [ ] Queues have finite capacity.
- [ ] Capacity calculated from bursts and drain time.
- [ ] Memory budget accounts for payloads, object overhead, and copies.
- [ ] Queue wait stays within deadline/SLA.
- [ ] Appropriate block/reject/drop/spill/durable policy configured.

### Concurrency

- [ ] Separated CPU-bound, blocking I/O, and async I/O.
- [ ] In-flight estimated from target latency and throughput.
- [ ] Does not exceed connection pools, API quotas, or sink capacity.
- [ ] Permits released across success, failure, reject, and cancel.
- [ ] Timeouts, deadlines, and retry budgets configured.

### Benchmarking and Operations

- [ ] Tested steady load, bursts, slow consumers, and overload.
- [ ] Measured throughput, p95/p99, queue wait, memory, CPU, and downstream latency.
- [ ] Instrumented queue depth, in-flight, rejects/drops, and backlog drain.
- [ ] Tuning anchored to baselines with controlled single-group changes.
- [ ] Headroom and scale/pause plans ready when capacity is exceeded.

## 20. Self-Study Exercises

**Exercise 1.** How do batch size, buffer capacity, and concurrency differ?

*Answer:* Batch size is how many items are grouped for one processing call; buffer capacity is how many items can wait; concurrency is how many operations execute simultaneously.

**Exercise 2.** A stage completes 2,000 requests/s with an average residence time of 40 ms. How many in-flight requests are needed under Little's Law?

*Answer:* \(L = 2000 \times 0.040 = 80\) requests.

**Exercise 3.** A producer emits 8,000 items/s while the consumer handles 5,000 items/s for 2 seconds. How much does the backlog grow?

*Answer:* \((8000 - 5000) \times 2 = 6,000\) items, assuming an empty initial queue and constant rates.

**Exercise 4.** Why can a buffer with plenty of memory still fail its SLA?

*Answer:* Queue wait or drain time can exceed the deadline. Memory capacity does not equal latency capacity.

**Exercise 5.** An HTTP API needs 500 responses/s at 100 ms latency. Estimate concurrency and identify limits to check.

*Answer:* Around \(500 \times 0.1 = 50\) in-flight requests; check connection pools, API quotas, server concurrency, error rates, and p95/p99.

**Exercise 6.** Why can increasing concurrency reduce throughput?

*Answer:* Contention, connection exhaustion, locks, server-side queueing, context switching, and GC can increase service time.

**Exercise 7.** When should batches be bounded by bytes instead of only by items?

*Answer:* When payload sizes vary widely or there are byte-level request/network/memory limits.

**Exercise 8.** Queue backlog climbs continuously even though the buffer is not yet full. What should you do?

*Answer:* Find the bottleneck and fix sustainable capacity/admission. Expanding buffers only delays hitting full capacity.

## Key Takeaways

Batch size optimizes overhead while staying inside latency, memory, and retry budgets. Buffers absorb short bursts but cannot cure sustained throughput deficits; always factor in byte footprint and drain time. Concurrency should be estimated from throughput × latency and capped by CPU, connection pools, API quotas, and true downstream capacity.

Use Little's Law as a starting estimate, bounded queues and backpressure to keep the system stable, and batches with max items/max bytes/max wait to balance throughput against latency. Benchmark with representative workloads, measure p95/p99 and queue wait, tune one parameter at a time, and stop when throughput saturates or downstream degrades.