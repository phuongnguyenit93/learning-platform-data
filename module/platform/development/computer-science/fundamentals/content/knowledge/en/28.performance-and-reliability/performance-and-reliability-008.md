# Overload, Queues, Resource Limits, and Load Shedding

In the **Performance and Reliability** chapter, a critical problem is: *what should a system do when incoming work exceeds processing capacity?* Trying to accept every request sounds friendly, yet with finite resources, queues lengthen, wait times grow, requests expire, and retries generate even more load. Eventually, even requests that could have been served begin failing.

A reliable system must know its **serving capacity**, **pending workload**, **resource limits**, and **when to reject or defer new work**. This is where computer science concepts—algorithms, queue data structures, state, scheduling, concurrency, operating systems, networking, and databases—converge in production operations.

## 1. Distinguishing load, capacity, and overload

**Load** describes the amount of work a system must receive and process. It can be measured in requests per second, events, bytes of data, compute units, or transactions. Always describe *work type*, because two requests may consume vastly different resources.

**Serving capacity** is the amount of work a system can complete under given resource constraints and quality targets. Capacity is not determined by CPU alone: database connections, memory, disk, network, shared locks, and external services can all impose limits.

**Overload** occurs when demand exceeds serving capacity for long enough, or when a finite resource becomes saturated to the point where the system no longer meets latency, error-rate, or correctness goals.

| Concept | Question | Example |
| --- | --- | --- |
| Arrival rate | How much work is being sent in? | 120 requests/second |
| Completion throughput | How much work finishes? | 100 requests/second |
| Queue | How much work awaits service? | 200 requests waiting |
| Latency | How long does each job take, including wait? | p95 = 1.5 seconds |
| Resource limit | Which component cannot scale infinitely? | 8 workers, 20 DB connections |
| Load rejection | When does the system stop accepting new work? | Return an overload response early |
| Backpressure | How does the receiver signal the sender to slow down or wait? | Stop pulling messages until space frees up |

A system can be “overloaded” even when CPU is underutilized: for example, all workers waiting on a locked database, or an exhausted connection pool. Therefore you cannot look solely at CPU to decide whether more work can be accepted.

### 1.1. Minimal model: arrival rate vs. service rate

Notation:

- \(\lambda\): work arrival rate (work units/second).
- \(\mu\): maximum service rate of a system or worker pool, under stated assumptions.
- \(Q(t)\): number of queued work items at time \(t\).

In an ideal model, if the queue always has work and there are no rejections, cancellations, capacity shifts, or queue bounds, then when \(\lambda > \mu\), backlog grows roughly as:

\[
\Delta Q \approx (\lambda - \mu)\Delta t
\]

For example, if 120 requests/second arrive and the system serves 100 requests/second, backlog grows by roughly 20 requests every second. After 10 seconds, roughly 200 extra requests are waiting, assuming an initially empty queue and unchanged conditions.

This is an **explanatory model**, not a guaranteed measurement for every system. In practice, arrival rates fluctuate, some requests time out or drop, processing durations vary, and capacity can degrade under resource contention.

If \(\lambda < \mu\) on average, the system *can* operate stably under suitable conditions, though bursts still build temporary queues. Spare average capacity does not guarantee zero slow requests, especially when processing times vary widely.

### 1.2. Queue waiting latency vs. service time

A request typically passes through two phases:

\[
T_{\text{response}} = T_{\text{wait}} + T_{\text{service}}
\]

- **Waiting time**: sitting in queues, waiting for a worker, connection, or lock.
- **Service time**: actual processing performed in the component under inspection.

If a request takes 80 ms to process yet waits 2 seconds for its turn, total user wait is still around 2.08 seconds, excluding network and app steps outside the measurement scope.

In multi-tier architectures, each tier can have its own queue: web server, worker pool, DB connection pool, broker queue, or external services. Optimizing CPU algorithms in one tier solves only part of the problem if the main bottleneck is waiting elsewhere.

## 2. Why are queues finite resources?

A queue is a data structure managing pending work. It helps systems absorb short load bursts and decouple sender pacing from receiver pacing. Yet **a queue does not create additional processing capacity**.

```mermaid
flowchart LR
    A[Workload source] --> B{Admission policy}
    B -- Accept --> C[Bounded queue]
    C --> D[Worker pool]
    D --> E[(Database / external system)]
    B -- Overload --> F[Reject / ask to retry later]
```

As backlog grows, the system pays in:

1. **Memory or storage space** to hold payloads, metadata, and job state.
2. **Waiting time**, potentially exceeding deadlines permitted by users or callers.
3. **Stale work**, such as expired quotes or actions canceled by users.
4. **Auxiliary resource pressure**, like connections, caches, timers, file descriptors, and tracking records.
5. **Slow recovery**, since once traffic returns to normal the system must still drain accumulated backlog.

Suppose a queue holds at most 200 requests and steady processing rate is 100 requests/second when continuously busy. A new request at the back of ~200 queued items may wait roughly 2 seconds just to reach a worker, assuming steady service times, no priorities, and constant capacity. That is only **approximate wait time**, to which its own service time and other tiers must be added.

**Lesson:** a long queue does not mean a system handles load well. If an SLA/SLO demands responses within 500 ms, a queue allowing multi-second waits may accumulate requests that no longer stand any chance of finishing on time.

### 2.1. Unbounded vs. bounded queues

| Criterion | Unbounded queue by configuration | Bounded queue |
| --- | --- | --- |
| When arrival exceeds service rate | Backlog grows until hitting physical limits | Hits configured threshold |
| Memory | Risk of runaway growth, OOM | Resource budget can be planned |
| Latency | Requests can wait indefinitely | Caps backlog depth, though does not by itself guarantee deadlines |
| When full | Can crash from resource exhaustion | Forces waiting, rejection, or explicit policy |
| Predictability | Harder under overload | Clearer with metrics and admission rules |

Even when libraries allow “unbounded” queues, physical hardware is always finite. Bounded queues turn an implicit crash-prone limit into an explicit, observable, testable policy.

### 2.2. Queueing policies and trade-offs

- **FIFO (First In, First Out):** earliest arrivals generally run first; simple and intuitive, though long jobs stall short ones behind them.
- **Priority:** serves critical jobs earlier; guard against starving low-priority tasks forever.
- **Deadline-driven:** prioritizes work still useful before its deadline; cannot ensure completion if capacity is lacking.
- **Per-tenant / per-client:** sets quotas or partitions capacity so one noisy sender cannot monopolize the whole system.
- **Coalescing / replacement:** suits idempotent state updates (keeping latest state), yet must never drop events whose contract requires per-event processing.

The right policy depends on business semantics. You cannot arbitrarily discard a committed payment request simply because a newer UI event arrived.

## 3. A classic queueing model: near full capacity, wait times surge

To build intuition for load impact, examine the **M/M/1** model: Poisson arrivals, exponentially distributed service times, one server, unlimited queue, and steady state with \(\lambda < \mu\). Average time in the system (wait plus service) is:

\[
W = \frac{1}{\mu - \lambda}
\]

Suppose the server's average service rate is \(\mu = 100\) requests/second (10 ms average service time):

| Arrival rate \(\lambda\) | Utilization \(\rho = \lambda/\mu\) | Mean \(W\) under M/M/1 |
| ---: | ---: | ---: |
| 50 requests/s | 50% | 20 ms |
| 80 requests/s | 80% | 50 ms |
| 90 requests/s | 90% | 100 ms |
| 95 requests/s | 95% | 200 ms |
| 99 requests/s | 99% | 1,000 ms |

At 99% capacity in this model, average response time reaches 100x the 10 ms service time. This does not mean every real system at 99% CPU has 100x latency: M/M/1 relies on specific assumptions and treats the modeled resource as a **single server**, not cluster-wide CPU utilization.

The core insight is **nonlinear latency growth as utilization approaches capacity**, especially when traffic fluctuates and job durations vary. Consequently, system designs typically maintain capacity headroom rather than running permanently on the absolute edge.

### 3.1. Little's Law and interpreting backlog accurately

For a steady-state system within a consistently defined measurement boundary:

\[
L = \lambda_{\text{eff}} \times W
\]

- \(L\): average number of jobs in the system.
- \(\lambda_{\text{eff}}\): effective rate at which jobs *actually traverse and complete* that boundary in steady state.
- \(W\): average time a job spends within that boundary.

For instance, if a system stably completes 80 requests/s and each request spends 0.25 seconds inside the boundary on average, average pending/active requests inside that boundary equal \(L = 80 \times 0.25 = 20\).

Under active overload with continually growing backlog, do not mechanically apply short-term averages as if the system were in steady state. Nor should **offered send rate** replace \(\lambda_{\text{eff}}\) when part of traffic is rejected or dropped before entering the boundary.

## 4. Resource limits that commonly trigger overload

Real systems hit multiple resource ceilings, and bottlenecks shift after optimizations.

| Resource | Signs of hitting the limit | Risk if continuing to accept work |
| --- | --- | --- |
| CPU | Rising run/ready-queue wait, high compute latency | Requests queue, time out, scheduler thrashes |
| RAM | Growing memory, heavy GC, swap, or OOM | OS kills process, in-RAM state lost |
| Workers/threads | All execution slots busy | Long wait times, excessive context switching if over-spawned |
| DB connection pool | Many requests waiting for connections | Connection timeouts, heightened DB pressure |
| Disk/IOPS | Rising read/write latency, long I/O queues | Slow writes, storage becomes unresponsive |
| Network/bandwidth | Retransmissions, socket queues, saturation | Timeouts, falling effective throughput |
| Locks/transactions | Rising lock waits, deadlocks, contention | Cascading latency, aborted transactions |
| External services | Quota exhaustion, 429/503 responses, slowness | Retries amplify load across tiers |
| File descriptors/sockets | Handle or port exhaustion | Unable to accept new connections, resource errors |

For example, raising workers from 8 to 64 can boost capacity if CPU has headroom and tasks wait on independent I/O. Yet if the database handles only a handful of concurrent queries, extra workers become 64 requests fighting for the connection pool, worsening p95 and p99.

### 4.1. Concurrency limits vs. rate limits

A **concurrency limit** caps how many jobs execute or hold a resource simultaneously—e.g., allowing at most 8 concurrent requests into a heavy DB section.

A **rate limit** caps how much work is accepted per unit time or per token accumulation policy—e.g., allowing a user an average of 20 requests/second with a small burst allowance.

These two mechanisms solve different problems:

- If requests normally take 5 seconds, admitting 20 requests/second leads to ~100 concurrent active requests in steady state under matching assumptions. A rate limit alone fails to enforce a concurrency cap of 8.
- If requests take only a few milliseconds, a concurrency limit of 8 can yield high throughput; rate limiting may still be needed to curb bursty senders or enforce quotas.

**Per-customer quotas** can also cap total daily or monthly usage. That serves business policy and fairness rather than instantaneous overload protection.

## 5. Why trying to accept every request can crash a system

An overload cascade often unfolds like this:

```mermaid
flowchart TD
    A[Incoming load rises / capacity drops] --> B[Queues or concurrency grow]
    B --> C[Waiting time increases]
    C --> D[Request timeouts / client retries]
    D --> E[Actual incoming request volume rises]
    E --> B
    B --> F[Resources exhaust / contention increases]
    F --> G[Useful throughput drops]
    G --> B
```

This is an **overload amplification loop**:

1. Rising demand lengthens backlog.
2. Longer waits cause callers to time out.
3. Callers unsure whether work ran decide to retry.
4. Retries add new requests competing with original work.
5. The system completes less useful work even as resource consumption climbs.

For example, if a user's request already timed out yet the server keeps running an expensive query, nobody may care about the result anymore. A caller “leaving the screen” does not automatically cancel processing across every backend tier.

**Cascading failures** can also occur: service A waits on B, B waits on DB, DB queues grow; A accumulates open requests, consuming connections and memory; unrelated APIs on A degrade even though they never touched the DB.

## 6. Three key decisions: queue, throttle, or reject

No single policy suits all workloads. Consider deadlines, urgency, retryability, and data durability.

| Measure | Core idea | When to use | What to watch out for |
| --- | --- | --- | --- |
| **Bounded queue** | Hold at most \(K\) waiting items | Short bursts needing smoothing | Items can still pass deadlines before queue fills |
| **Admission control** | Accept work only when resource checks pass | Protecting capacity and SLOs | Decide early before spending costly resources |
| **Load shedding** | Proactively drop/reject excess load beyond capacity | During or approaching overload | Fairness and business contracts |
| **Rate limiting** | Cap request frequency per source | Stopping bursts, enforcing quotas | Does not replace concurrency limits |
| **Backpressure** | Signal producers to slow down or pause pushing | Streaming pipelines, queues, consumers | Signal must propagate back to the right source |
| **Deadlines/timeouts** | Stop work past its useful expiration | Time-bounded interactive flows | Pair with cancellation and idempotency |
| **Bulkhead** | Isolate resource pools by workload | Prevent one flow from sinking the rest | Overly rigid partitioning wastes idle resources |
| **Circuit breaker** | Temporarily halt calls to failing dependencies | Slow dependencies returning mass errors | Tune open/close thresholds to avoid permanent lockouts |

Distinguish **rejecting at the front door** from **failing after promising acceptance**. Returning a clear, early overload rejection protects data integrity and preserves capacity for accepted requests. Conversely, replying “accepted” and silently losing work violates critical business contracts.

### 6.1. Admission control and load shedding

**Admission control** checks whether the system can accept a new request without breaching resource or quality targets. Examples:

- Cap total in-flight requests.
- Cap slots for a feature using heavy DB queries.
- Reject requests whose deadline has already expired.
- Lower admission rate when p95, queue depth, or wait time exceeds thresholds.

**Load shedding** actively sheds processing volume under overload—by rejecting new requests, dropping replaceable events, or gracefully degrading non-critical features. Dropping work is **valid only when contracts allow it**.

For instance, a monitoring pipeline might downsample telemetry events briefly during overload if data-quality rules permit. A payment processor, however, must never quietly drop a confirmed transaction.

### 6.2. Backpressure in stream processing

Streaming systems usually have **producers** generating data and **consumers** processing it. When consumers fall behind, options include:

1. Producers wait or slow down data generation.
2. Consumers temporarily pause pulling messages from the broker.
3. Limit unacknowledged in-flight messages.
4. Buffer work in durable queues within a bounded storage budget.
5. When contracts permit, drop or coalesce replaceable state updates.

True backpressure propagates resistance upstream so producers stop building unbounded backlogs. If producers cannot or refuse to slow down, combine explicit rejection, bounded intermediate buffers, or policy-defined dropping.

### 6.3. Token buckets and burst control

A **token bucket** is a rate-limiting algorithm: tokens refill at a fixed rate up to a maximum capacity; each valid request spends a token. It permits brief bursts while tokens exist, while keeping the long-term average rate near the refill rate when properly enforced.

Example: a bucket holds 20 tokens and refills at 10 tokens/second. When full, a client can burst 20 requests quickly; over the long run, acceptance averages ~10 requests/second. Requests without tokens can be rejected or delayed depending on design. Enforcement rules must specify whether buckets are scoped per user, API key, tenant, IP, or service-wide.

Fixed-window rate limiting can permit double bursts across window boundaries; token buckets, sliding windows, and leaky buckets each carry distinct characteristics. Choose based on what needs protection, not algorithm buzzwords.

## 7. End-to-end example: an order service at peak load

Suppose a service computes and stores order data. To practice reasoning, **assume**:

- 8 workers, each averaging 80 ms per job with negligible contention or overhead.
- Approximate ideal capacity: \(8 / 0.08 = 100\) jobs/second.
- During peak hours, steady arrival rate is ~120 jobs/second.
- Waiting queue cap is 200 jobs; initially empty, workers stay continuously busy.
- No timeouts, cancellations, retries, or scaling during this illustrative calculation.

Since arrivals exceed capacity by 20 jobs/second, backlog grows by ~20/second and hits the 200-job cap after roughly **10 seconds**. Once full, the system must make senders wait, reject requests, or apply an alternate intake policy.

With 200 jobs waiting and 100 jobs/second throughput, wait time alone for a newly queued job behind the backlog approaches **2 seconds**, excluding its own service time. If interactive callers have a 500 ms deadline, letting new requests join the back of that queue is counterproductive.

| Hypothetical time | Backlog growing from start (no rejections) | Meaning |
| --- | ---: | --- |
| 0 seconds | 0 | Workers just starting to bear load |
| 2 seconds | ~40 | Queue begins accumulating |
| 5 seconds | ~100 | Wait latency risk rises |
| 10 seconds | ~200 | Queue limit reached |
| After 10 seconds | Capped at 200 by policy | Excess load must be handled explicitly |

With a full queue and steady arrival excess, roughly 20 jobs/second above capacity must **not enter the same backlog**, or producers must slow down. In reality, intervention should trigger **before** queue wait breaches deadlines.

### 7.1. Option A: accept everything and let backlog grow

With an unbounded queue, early rejection rates stay low. Yet wait times climb, memory may exhaust, requests time out, and retries amplify total traffic. The system risks severe collapse over time.

### 7.2. Option B: cap intake to protect active work

Keep active jobs capped alongside a small deadline-compatible wait buffer. Under overload, return a clear overload response with retry guidance if safe. Callers must obey backoff, jitter, and retry caps.

This causes **controlled rejections** for excess requests while keeping latency stable and reducing timeouts for admitted requests.

### 7.3. Option C: move to durable asynchronous intake

If immediate results are unnecessary and contracts permit, accept orders into a **durable queue** for later processing—returning confirmation that the request was durably queued, after which clients poll status.

Critical requirements:

- Acknowledge durable acceptance **only after** persisting safely to durable storage/queue per contract.
- Include job IDs and deduplication so retries never create duplicate orders.
- Define maximum processing time, ordering, retries, dead-letter queues, and permanent failure handling.
- Bound backlog storage capacity and define behavior when storage also fills up.
- Never equate “queued” with “order completed successfully.”

Buffering jobs in RAM and returning `202 Accepted` does not protect against process restarts. Choose mechanisms matching product durability guarantees.

## 8. Two code examples: concurrency limits and bounded queues

### 8.1. Limiting concurrent running jobs

The Python example below illustrates admission control with a semaphore. `handle` permits at most 8 concurrent executions inside **one process**; excess calls return busy immediately.

```python
from threading import BoundedSemaphore

slots = BoundedSemaphore(value=8)

def process(payload: list[int]) -> int:
    # Simulated work: sum received inputs.
    return sum(payload)

def handle(payload: list[int]) -> dict:
    accepted = slots.acquire(blocking=False)
    if not accepted:
        return {"status": "busy"}

    try:
        result = process(payload)
        return {"status": "ok", "result": result}
    finally:
        slots.release()
```

Key points:

- `acquire(blocking=False)` rejects immediately when slots are full instead of queueing unboundedly here.
- `finally` releases the slot even if `process` raises an exception.
- The cap of 8 is a **concurrency limit**, not a guarantee of exactly 100 requests/second throughput.
- `BoundedSemaphore` protects only **one process**. Across multiple processes or hosts, total admitted work can exceed 8; enforce limits at appropriate boundaries.
- This snippet illustrates the principle only; production APIs require input validation, deadlines, metrics, error policies, and downstream limits.

Specifically for CPU-bound Python code, multiple threads do not automatically yield multi-core CPU parallelism in every runtime. The semaphore limits admitted work, while parallel execution depends on runtime, GIL, and worker architecture.

### 8.2. Bounded queue and rejecting when full

Another example uses `queue.Queue` to hold at most 40 **pending** jobs in memory:

```python
from queue import Queue, Full

pending = Queue(maxsize=40)

def try_enqueue(job: dict) -> bool:
    try:
        pending.put_nowait(job)
        return True
    except Full:
        return False

def worker_loop():
    while True:
        job = pending.get()
        try:
            process_job(job)   # Application-defined business handler.
        finally:
            pending.task_done()
```

This is an **illustrative skeleton**: you still need to implement `process_job`, spawn a finite worker pool, handle exceptions, shut down workers gracefully, and safeguard data. `Queue(maxsize=40)` limits queued items, **excluding** jobs workers have already dequeued and are actively running.

For critical tasks, an in-memory queue does not replace durable storage. If a job is accepted and the process restarts, RAM data is lost. If `process_job` fails, calling `task_done()` does not mean business completion; add explicit retry policies, failure state persistence, or error reporting.

### 8.3. How should rejections respond?

When designing HTTP APIs, distinguish cause and contract:

- **`429 Too Many Requests`:** usually for callers exceeding rate limits or quotas; may include `Retry-After` per policy.
- **`503 Service Unavailable`:** usually when the service is temporarily unable to process due to overload or maintenance; may include `Retry-After`.
- **`202 Accepted`:** indicates the request was accepted for processing but not yet completed. Acceptance durability and status-lookup behavior must be defined in the app contract.

No status code alone makes retries safe. If requests have side effects like payments or order creation, add **idempotency keys**, status checks, or deduplication. Avoid infinite retries and arbitrary `Retry-After` values that cause crowds of clients to return simultaneously.

## 9. Deadlines, cancellation, and controlled retries

A request may already be expired **before** reaching a worker. Continuing to process it wastes capacity on useless output and delays subsequent requests.

A clean policy may include:

1. **Record the deadline** at the entry boundary.
2. **Check remaining time budget** before queueing or calling dependencies.
3. **Skip starting expired work** when contracts allow.
4. **Propagate cancellation** to operations that can abort safely.
5. **Distinguish technical cancellation from business cancellation:** an already-committed transaction cannot be treated as undone simply because the client disconnected.

### 9.1. Timeouts do not mean business failure

A client sends an order-creation call and times out. Possibilities:

- Server never received the request.
- Server received it but has not processed it.
- Server persisted the order successfully, yet the response was lost on the network.

If the client retries as a brand-new request without a stable identifier, duplicate orders can occur. Therefore non-idempotent operations need safe retry designs, such as a unique key tied to the order intent with results saved per key.

### 9.2. Retry storms and exponential backoff

Immediate back-to-back retries can multiply load right when the system is weakest. A sound retry policy typically:

- Retries only likely-transient failures and operations safe to retry.
- Uses capped **exponential backoff** with **jitter** to spread attempts over time.
- Enforces a **retry budget**: maximum attempts and total retry duration.
- Honors `Retry-After` when present and permitted by contract.
- Stops retrying once the deadline expires or shutdown is signaled.
- Tracks total actual requests including retries, since the server bears that real load.

Avoid uncoordinated multi-tier retries. If three layers each retry 3 times, worst-case cascades can send vastly more calls to the bottom tier than intended.

### 9.3. Circuit breakers and bulkheads

A **circuit breaker** monitors dependency errors/timeouts and temporarily blocks new calls for a cooling period, later allowing limited probe calls to check recovery. It prevents futile waiting on broken dependencies, though thresholds need tuning to avoid rejecting traffic needlessly once healthy.

A **bulkhead** isolates resource pools across workloads. For example, dedicate separate pools for heavy reporting queries and checkout transactions so a reporting burst cannot exhaust checkout connections or workers. Overly rigid splits can underutilize idle resources; measure and tune accordingly.

## 10. Fairness, prioritization, and protecting critical functions

When shedding load, systems must decide **who gets served** and **why**. Fairness policies vary by application:

| Goal | Common approach | Risk to manage |
| --- | --- | --- |
| Prevent one tenant from hogging resources | Per-tenant or API-key rate limits/quotas | Misaligned allocation vs. committed tiers |
| Keep vital functions operational | Separate pools/priorities for critical transactions | Low-priority tasks starving indefinitely |
| Protect interactive latency | Short queues and tight deadlines | High rejection rates during bursts |
| Run background batches efficiently | Batched execution and rate throttling | Batches contending with interactive DB traffic |
| Guarantee critical event processing | Durable queues, idempotency, backlog monitoring | Delayed completion, storage exhaustion risk |

For example, a banking app prioritizes authentication and balance lookups over bulk report exports. Prioritization must rest on concrete needs and business constraints; never assume “low-paying customer jobs can be dropped” if that breaks contracts.

A central question is **reject early or enqueue?** The answer depends on whether callers can retry, how long deadlines are, whether durable queueing is viable, and the cost of dropping work.

## 11. Measuring overload with the right metrics

Watching a single “requests/sec” metric easily misleads. Observe **incoming, admitted, completed, queued, and failed requests together**.

| Metric group | Example metrics | Question to answer |
| --- | --- | --- |
| Demand | Offered load, client request count, retries | How much work is actually being pushed in? |
| Admission | Accepted/s, rejected/s, 429/503 rate | How much is accepted vs. shed? |
| Completion | Completed/s, failed/s | How much useful work finishes? |
| Queues | Queue length, queue age, wait time | How much work waits, and are deadlines expiring? |
| Latency | p50, p95, p99, timeouts | How badly are slow requests impacted? |
| Resources | CPU, RAM, GC, busy threads/workers, DB pool wait | Where is the bottleneck? |
| Dependencies | DB lock waits, RPC errors, timeouts, circuit breakers | Is overload cascading across services? |
| Recovery | Backlog drain rate, recovery duration, retry share | Post-surge, how fast does the system normalize? |

**Queue length** alone is insufficient if job sizes vary widely. A queue of 20 jobs taking 30 seconds each can be far heavier than 500 tiny millisecond jobs. Measure **oldest item age**, actual wait times, estimated work volume, and workload mix whenever possible.

### 11.1. Computing genuinely useful throughput

Suppose a service receives 150 requests/s incoming, rejects 30 requests/s per policy, and finishes 10 requests/s with errors. If the remaining 110 requests/s succeed, **useful successful throughput** is 110 requests/s under that definition. With duplicate retries of the same intent, technical HTTP successes can still exceed unique business transactions.

Reporting only “150 RPS” hides how much useful work the system delivered. For systems with retries, attach transaction or intent IDs to separate fresh work from retry attempts.

### 11.2. Using SLOs to tune admission

Suppose a team sets an illustrative target: for valid lookup requests, p95 under 300 ms at expected load and success rate meeting agreed thresholds. If queue wait consistently exceeds 200 ms, continuing to admit requests with only 100 ms of processing budget left will likely breach the SLO.

An admission controller can use queue wait, active workers, and dependency signals to throttle intake. However, control loops must avoid oscillation: opening wide as soon as metrics dip, then slamming shut as backlog rebounds. Thresholds, smoothing windows, and adjustment rate limits require testing.

## 12. Testing overload and recovery behavior

Functional tests at tiny scale miss overload failure modes. Generate intentional workloads and inspect both timing and correctness.

| Test type | Objective | What to monitor |
| --- | --- | --- |
| **Load test** | Validate behavior at expected traffic | p95/p99, throughput, error rate, resources |
| **Stress test** | Push past thresholds to inspect limits and degradation | When rejections start, whether processes crash |
| **Spike test** | Sudden load surges and drops | Queue overflow, how the system recovers |
| **Soak test** | Sustained long-duration load | Memory leaks, accumulating backlog, gradual decay |
| **Failure injection** | Slow down or drop a dependency | Timeouts, circuit breakers, fault isolation, retries |
| **Recovery test** | Drop load after overload | Backlog drains, system returns to steady state |

### 12.1. Illustrative test scenario

For a service with ~100 jobs/second modeled capacity, a test plan could run:

1. Hold steady at 50 jobs/second to capture baseline.
2. Step up to 80 then 95 jobs/second, watching queue wait and p95/p99.
3. Inject a 120 jobs/second burst for a fixed window.
4. Confirm queue bounds and admission control work: queued items stay within config, rejections return clear responses, resources do not exhaust.
5. Drop back to 50 jobs/second, measuring backlog drain time and latency recovery.
6. Reconcile admitted, completed, pending, rejected, and failed counts to verify zero silent data loss.
7. Repeat with a slow DB dependency and bounded client retries to check load-amplification risk.

This is a **test design**, not actual run results. Choose load levels per test-environment capacity and safety limits; use safe test data and avoid accidentally loading production services.

### 12.2. Acceptance criteria should include proper rejection

A system handles overload well if:

- It **rejects excess work early and explicitly** instead of silently losing data.
- Contractually accepted jobs still complete or expose transparent failure/recovery states.
- Queues, RAM, connections, and other resources stay within budget.
- Critical services keep operating within capacity without secondary tasks starving them.
- Once load subsides, latency and errors recover without constant manual restarts.
- Retries and cancellations do not create duplicate transactions or uncontrolled side effects.

**No reasonable target demands 0% rejected requests under infinite load.** With finite capacity, specify acceptable degradation modes and clear priority orders.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Unbounded queues to “never drop requests” | Backlog and RAM grow until physical crash | Bound capacity, define durable intake if needed |
| Treating long queues as high capacity | Slow user experience and expired deadlines | Measure job age, queue wait, completion throughput |
| Adding workers when DB is overloaded | Worse connection and lock contention | Locate bottleneck first, cap concurrency per dependency |
| Unlimited retries after timeouts | Retry storms, cascading load spikes | Backoff, jitter, retry budgets, and idempotency |
| Checking only CPU to deem system idle | Misses DB, I/O, network, and lock stalls | Multi-layer metrics and tracing |
| Returning success before persisting work | Jobs lost on restart despite client ack | Clarify contract and persist before acknowledging |
| Sharing one queue for all job types | Heavy jobs block critical interactive work | Partition workloads, prioritize, or use bulkheads |
| Waiting out full timeouts at every tier | Wastes capacity on expired requests | Propagate deadlines and safe cancellation |
| Measuring only successful requests | Hides rejected and timed-out traffic | Track offered/accepted/completed/rejected separately |
| Skipping correctness tests under load ops | Duplicate orders, lost events, inconsistent state | Test idempotency, transactions, final state |

## 14. Practice exercises

### Exercise A — Calculating backlog

A service processes at most 150 jobs/second. For 12 seconds, a source continuously sends 180 jobs/second; there are no rejections or cancellations, the queue starts empty, and capacity remains constant.

1. By how many jobs/second does backlog grow?
2. After 12 seconds, roughly how many jobs are waiting?
3. If traffic then drops to 100 jobs/second, roughly how long does it take to drain the backlog under the simple model?
4. Which assumptions could make real-world results differ?

*Reference answer:* backlog grows 30 jobs/second; after 12 seconds ~360 jobs wait; once traffic drops to 100 jobs/second, spare capacity is 50 jobs/second so draining takes ~7.2 seconds, assuming assumptions hold and no jobs drop.

### Exercise B — Choosing queue limits

A service has ~100 requests/second capacity, processing inside a worker takes ~80 ms, and end-to-end deadline from entry is 500 ms.

1. Why does a 200-item waiting queue risk missing deadlines?
2. In the simple model, how much time remains for waiting after subtracting 80 ms processing?
3. Explain why queue limits should be chosen **lower** than theoretical math once p99, network, and contention exist.
4. Write a hypothesis and measurement plan to tune the admission threshold.

*Hint:* Theoretical wait budget is ~420 ms before other overheads. At 100 jobs/second, a 200-job queue yields ~2 seconds wait; real thresholds must reflect variance and measurements.

### Exercise C — Rate limit or concurrency limit?

An API receives at most 20 requests/second, yet each request can hold a DB connection for 5 seconds. Explain why a 20 requests/second rate limit fails to protect an 8-connection DB pool. Propose adding concurrency limits, timeouts, and a small contract-aligned queue.

### Exercise D — Distinguishing errors from valid rejections

An endpoint returns `503` for 2 seconds during a peak, then self-recovers. Evaluate: could that response represent a **valid protective mechanism** or an **SLO failure**? Why must you know the API contract, rejection rate, committed work, and client retry capability?

### Exercise E — Durable job handling

An API returns `202` after pushing a job into an in-RAM-only queue. Moments later the process restarts and the job vanishes. Identify the contract flaw, how to fix it via durable queues/storage, job states, and idempotency keys. Describe a restart test to catch this bug.

### Exercise F — Preventing cascading overload

Service A calls B, and B calls a database. Starting from a DB lock stall, trace the causal chain exhausting A's workers. Propose coordinating timeouts, concurrency limits, circuit breakers, backpressure, and jittered retries. Name metrics confirming the fix lowers wait times and error rates.

**Self-assessment criteria:** Can approximate backlog from arrival/service rates, distinguish rate limits from concurrency limits, recognize when queues help vs. harm, and describe how to reject requests without breaking data commitments.

## 15. Overload protection design checklist

1. **Workload:** are steady load, bursts, task types, and traffic sources known?
2. **Capacity:** is capacity measured against SLOs rather than just CPU or worker counts?
3. **Resources:** are clear bounds set on threads, connection pools, RAM, queues, storage, and concurrent requests?
4. **Deadlines:** is there a policy to cancel or skip expired work when valid?
5. **Admission:** are saturation signals clear and early-rejection policies defined?
6. **Backpressure:** can senders slow down or wait appropriately if receivers lag?
7. **Retries:** are retries safe, capped, using backoff, jitter, and duplicate awareness?
8. **Durability:** does the system acknowledge durable acceptance only when truly guaranteed?
9. **Fairness:** are critical jobs and multiple traffic sources protected per contract?
10. **Metrics:** are offered, accepted, completed, rejected, queue age, and tail latency tracked?
11. **Testing:** have load ramps, bursts, dependency failures, recovery, and zero-loss/zero-duplicate data checks been run?
12. **Operations:** are recovery targets and load-shedding or scaling mechanisms ready for incidents?

## 16. Key takeaways

**Overload** is an imbalance between demand and serving capacity under concrete resource limits. **Queues** smooth short bursts without adding capacity; overly long queues inflate latency and accumulate expired work. **Admission control, rate limiting, concurrency limits, backpressure, and load shedding** keep systems within resource budgets and enable controlled rejection.

Rejecting excess work at the right moment is part of reliable design, provided responses are clear and existing commitments stay intact. Measure arrival load, useful throughput, queue wait, queue age, rejection rates, and dependency health; then test both load surges and recovery. That connects data structures, scheduling, and queueing theory to real-world software behavior.
