# Steady Load, Burst Load, and Request Rate Limiting

A NoSQL system might handle 10,000 requests per second during off-peak hours yet suffer massive timeouts when 20,000 requests arrive within a few seconds. Conversely, a test running 500 continuous threads might report high throughput and flat latency, even though queues will balloon and p99 will spike when real users send requests independently of response times.

The difference lies in the **load generation model**, **how request rate limits are applied**, and **how system state is measured under load**. To validate NoSQL performance, distinguish:

- **Steady load:** request rate, operation mix, and key distribution stay relatively stable long enough to observe equilibrium.
- **Burst/spike load:** incoming requests surge rapidly over a short interval, possibly concentrating on the same tenant, collection, partition, or key.
- **Offered request rate:** the rate the load source *attempts* to send into the system; not necessarily equal to what the system admits or completes.
- **Rate limiting/pacing:** mechanisms controlling how many requests are issued, admitted, or processed over a time interval.
- **Concurrency limit/backpressure:** bounding simultaneous in-flight work and reacting when the system falls behind.
- **Latency and recovery:** what happens to p95/p99, errors, backlog, retries, and data freshness before, during, and after a burst.

This lesson belongs to **NoSQL Databases → Performance and Benchmarking**, focusing on designing repeatable experiments, avoiding metric misinterpretation, and placing rate limits at the right layer. Numbers, conceptual charts, and configurations below are illustrative only; real capacity figures must be measured on your actual topology, dataset, and NoSQL version.

> Core principle: **A generator running slow because it waits for responses is not proof of a healthy server. A rate limiter protecting a server is not proof of sufficient server capacity.** Measure *offered* load, *admitted* load, *completed* work, *rejected* work, backlogs, and caller-observed latency separately.

---

## 1. Why Do Steady Load and Burst Load Produce Different Results?

Suppose a NoSQL cluster steadily handles near 2,000 operations/s for a given operation class.

Scenario A:

```text
10:00:00 — 2,000 requests/s
10:00:01 — 2,000 requests/s
10:00:02 — 2,000 requests/s
...
```

Scenario B:

```text
10:00:00 — 200 requests/s
10:00:01 — 5,000 requests/s
10:00:02 — 5,000 requests/s
10:00:03 — 200 requests/s
...
```

Both may share a similar average request volume over a sufficiently long window. Yet B can suffer:

- Sudden growth in socket, thread-pool, or connection-pool queues.
- Hot partitions getting throttled even while cluster-wide resources remain spare.
- Instantaneous CPU/IOPS/network saturation.
- Increased lock/CAS conflicts from concurrent writers on the same key.
- Cache miss stampedes.
- Retry storms triggered by initial timeouts.
- Kafka/CDC consumer lag causing search or materialized views to serve stale data.
- GC, compaction, flushes, and background jobs falling behind.
- Post-burst completion rates dropping below normal due to accumulated backlogs.

**A single average RPS number does not describe the shape of incoming traffic.**

## 2. Steady Load Does Not Mean Zero Fluctuation

Even in a stable workload, natural variance exists:

```text
Target arrival rate: 1,000 requests/s.

One second may receive 970 requests.
The next second may receive 1,035 requests.
```

What matters is:

- Average rate and arrival distribution show no sustained upward/downward drift.
- READ/WRITE/SCAN mix, payload sizes, and key distributions are controlled.
- Startup/warm-up artifacts are excluded.
- Backlogs do not grow unboundedly.
- Resources and latencies are observed long enough.
- Natural variance can be separated from periodic work like compaction or snapshots.

In experiments, **steady load is a controlled condition**, not an assumption that every single second receives the exact same integer count.

## 3. Burst Loads Take Many Shapes

| Load Type | Shape | What to Evaluate |
| --- | --- | --- |
| **Spike** | Near-instant surge then drop | Headroom, throttling, recovery |
| **Step** | Jump from 500 to 2,000 RPS and hold | New sustained capacity |
| **Ramp** | Gradual increase across tiers | Throughput/latency knee point |
| **Burst train** | Repeated short pulses | Ability to drain backlog between pulses |
| **Microburst** | Many requests within a few ms | Queue/socket/partition pressure |
| **Flash crowd** | Many users acting together | Skew, hot keys, session cache |
| **Diurnal load** | Hourly/daily cycle | Scaling and peak planning |
| **Failure-induced burst** | Clients retry together post-outage | Retry amplification |
| **Backfill burst** | Migration/rebuild job surges | Foreground/background contention |
| **Catch-up burst** | Recovered worker drains queued work | Impact on read/write capacity |

You cannot assume a “4× burst over 30 seconds” equals a “4× burst over 100 milliseconds”. Over short intervals, connection-creation limits, request queues, token buckets, and batching mechanics can dominate results.

## 4. Three Rates Commonly Confused

Suppose within one second:

```text
Load generator schedules:  10,000 requests
API validates/accepts:      8,000 requests
NoSQL completes:            6,000 requests
API/limiter rejects:        2,000 requests
Still in-flight/backlog:    2,000 requests
```

Definitions:

**Offered rate** — \(\lambda_{\mathrm{offered}}\): the rate of requests the load source intends to send per unit of time.

**Admitted/accepted rate** — \(\lambda_{\mathrm{admitted}}\): the rate of requests accepted by the admission layer into the pipeline.

**Completion rate** — \(\lambda_{\mathrm{completed}}\): the rate of requests completing successfully or terminating per measurement definition; separate successes from failures.

An accounting balance over a measurement window, assuming disjoint sets:

\[
N_{\mathrm{admitted}}
=
N_{\mathrm{completed}}
+
\Delta N_{\mathrm{inflight/backlog}}
\]

provided starting and ending backlogs are properly accounted for.

If only **successful throughput** of 6,000 RPS is displayed, you cannot tell whether callers sent 6,000 or 10,000 requests/s. Under overload, **completed throughput can plateau or drop while offered load keeps climbing**.

## 5. Distinguish Incoming Requests from Operations Reaching NoSQL

One HTTP request may generate:

```text
GET /dashboard
    -> 3 key reads
    -> 1 range query
    -> 2 cache lookups
```

One POST may generate:

```text
POST /order
    -> conditional insert
    -> transaction/ledger
    -> outbox write
```

If HTTP RPS is 1,000 yet each request triggers an average of 6 NoSQL operations:

\[
\lambda_{\mathrm{db}} \approx 6,000\ \text{operations/s}
\]

And that excludes retries, background jobs, and read/write amplification.

Specify the measurement unit explicitly:

- HTTP requests/s.
- Logical commands/s.
- Physical database operations/s.
- Reads/s and writes/s.
- Items/rows/documents per second.
- Bytes/s.
- Consumed RCU/WCU or engine-specific capacity units.
- Query fan-out / partitions touched.
- Events consumed/s.

A benchmark claiming “NoSQL reaches 10,000 RPS” without stating request shape is hard to use reliably.

## 6. Open-Loop vs Closed-Loop Workloads

This is the single most important design choice in load testing.

### Closed-Loop: Fixed Clients/Threads

Each virtual user:

```text
send request
wait for response
think for 100ms
send next request
```

Request generation rate depends on response time. When the server slows down, clients **automatically send fewer requests**.

Pros:

- Models certain interactive user behaviors.
- Easy to cap concurrency.
- Useful for measuring capacity under a fixed count of concurrent users.

Cons:

- Poorly tests an arrival stream independent of latency.
- Can hide overload because the generator slows itself down.
- Prone to **coordinated omission** if stall time is omitted from the latency distribution expected by the workload contract.

### Open-Loop: Issuing on a Predefined Arrival Schedule

```text
T=0ms     request 1
T=10ms    request 2
T=20ms    request 3
T=30ms    request 4
...
```

The generator schedules requests independently of prior request outcomes.

Pros:

- Actively enforces 100, 1,000, or 10,000 arrivals/s.
- Exposes backlogs and overload.
- Well suited for testing bursts and admission limits.

Cons:

- The generator itself has finite capacity and can fall behind schedule.
- Needs an in-flight cap to avoid exhausting RAM/sockets.
- Must explicitly report when it fails to keep up, rather than silently lowering load.
- Requires measuring latency from the **scheduled arrival time** to capture scheduling/queueing delays.

## 7. Coordinated Omission: Bias That Makes p99 Look Artificially Good

Suppose the server takes 5 seconds to answer a request, and the load generator waits until that request finishes before sending the next one.

During those 5 seconds, the generator **does not issue the requests scheduled by the target rate**. The histogram records only one slow request instead of capturing the impact on the arrival stream the workload represents.

Example:

```text
Target: 100 requests/s.
Server stalls: 5 seconds.

Expected arrivals during stall:
    500 requests.

Closed-loop single-client:
    may record only one request spanning stall,
    while the other 499 planned arrivals never occurred.
```

Not every closed-loop test is wrong. The mistake is **interpreting results as if the system sustained a fixed 100 arrivals/s** when that load was never sent.

Mitigations:

1. Choose the workload model matching the user behavior you want to test.
2. When arrival rate matters, use open-loop pacing.
3. Record `scheduled`, `sent`, `rejected_by_generator`, and `completed`.
4. Measure end-to-end latency from scheduled/arrival time into the system, not only server execution time.
5. Monitor generator lag and generator resources.
6. If using corrected histograms, understand the correction assumptions; never invent responses for unsent requests blindly.
7. Explicitly publish the measurement model.

## 8. Little's Law Connects Rate, Latency, and Concurrency

In a steady-state system under valid assumptions:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system.
- \(\lambda\): steady-state completion/arrival rate.
- \(W\): average time each work item spends in the system.

Example:

```text
Steady throughput: 2,000 requests/s.
End-to-end mean latency: 50 ms = 0.05 s.
```

Average in-flight requests:

\[
L = 2,000 \times 0.05 = 100
\]

If latency rises to 500 ms while arrival rate remains 2,000/s, in-flight work in the pipeline approaches:

\[
L = 2,000 \times 0.5 = 1,000
\]

**Never use Little's Law as a guarantee when backlogs are growing unboundedly**. During transient bursts, inspect queue dynamics and actual in-flight counts.

## 9. Queues Grow Whenever Arrival Rate Exceeds Output Capacity

Let:

- \(\lambda\): arrival rate.
- \(\mu\): effective service/completion capacity.
- \(Q(t)\): backlog, in a simple fluid model.

When \(\lambda > \mu\) continuously without admission control:

\[
\Delta Q \approx (\lambda - \mu)\Delta t
\]

Example:

```text
Incoming: 3,000 ops/s.
Server can complete: 2,000 ops/s.
Burst duration: 20 seconds.
```

Backlog grows by roughly:

\[
(3,000 - 2,000)\times20=20,000\ \text{operations}
\]

If arrivals drop to 1,500 ops/s after the burst, leaving 500 ops/s of drain capacity without side effects, draining 20,000 queued items takes roughly 40 seconds. This is an idealized calculation, **excluding timeouts, retries, compaction, queue admission, or throughput degradation**.

A system can **survive a burst without data loss** yet still violate latency SLOs because its backlog drains too slowly.

## 10. A Throughput Plateau Does Not Mean Load Is Served Well

Illustrative table:

```text
Offered RPS        500  1000  1500  2000  3000  5000
Completed RPS      500  1000  1500  1900  1950  1800
p99 latency (ms)    20    30    60   180  1200  5000
Error/reject rate    0     0     0    2%   35%   64%
```

Numbers are hypothetical.

If looking only for **max completed RPS**, you might pick 1,950 RPS even though p99 is 1.2 seconds and 35% of requests fail or are rejected. Usable capacity must be defined as **throughput simultaneously satisfying latency, error, freshness, and correctness SLOs**.

## 11. Distinguish Rate Limiting, Throttling, Pacing, and Admission Control

| Concept | Where Used | Primary Effect |
| --- | --- | --- |
| **Load-generator pacing** | Test driver side | Produces scheduled offered arrival rate |
| **Client-side rate limit** | SDK/service calling NoSQL | Protects dependency; prevents overload |
| **API rate limiting** | Gateway or service | Enforces limits per tenant/user/IP/key |
| **Server-side throttling** | Database/service | Rejects or delays when exceeding capacity/quota |
| **Concurrency limit** | In-flight operations | Caps simultaneous active work |
| **Admission control** | Before queue/worker | Decides to accept, defer, or reject |
| **Backpressure** | Pipeline/queue/consumer | Forces upstream producer to slow down |
| **Load shedding** | Under overload | Drops/rejects lower-priority work to preserve core paths |
| **Retry budget** | Client and worker | Caps extra load generated by retries |

**A load generator's rate limit is a measurement tool. A production system's rate limit is a protection mechanism.** If both are active, know which layer emits `429`, `503`, or delays.

## 12. Fixed-Window Rate Limiters and Boundary Burst Risk

A fixed-window limiter:

```text
Maximum: 100 requests each second.
Window 12:00:00–12:00:01: accept up to 100.
Window 12:00:01–12:00:02: accept up to 100.
```

A client can send:

```text
12:00:00.999 -> 100 requests.
12:00:01.001 -> 100 requests.
```

That is **200 requests within 2ms across the boundary**, even though each per-second window stays valid.

Fixed-window is simple to implement, yet unsuitable if microbursts must be tightly bounded.

## 13. Sliding-Window Limiters

Sliding-window evaluates total arrivals over a continuously moving window, e.g.:

```text
No more than 100 requests within any rolling 1-second window.
```

Approaches:

- Timestamp logs per request.
- Sliding-window counters approximated via small sub-buckets.
- Time-indexed counting techniques in Redis or gateways.

Trade-offs:

- High precision may require more state/CPU.
- Distributed limiters need atomic operations / consistent routing.
- Rolling windows curb boundary bursts better than fixed windows.
- Define policies for clock skew and window state on failover.

Do not assume every sliding-window implementation behaves identically; approximate counters carry error bounds that should be stated.

## 14. Token Bucket: Controlling Average Rate and Bursts

A **token bucket** has:

- \(r\): token refill rate, e.g., 100 tokens/s.
- \(B\): maximum capacity, e.g., 250 tokens.
- Each request consumes \(c\) tokens, typically \(c=1\).

```text
tokens(t) = min(B, tokens(previous) + r * elapsed)

if tokens >= cost:
    tokens -= cost
    ALLOW
else:
    REJECT or WAIT
```

With a full bucket:

```text
r = 100 requests/s
B = 250 requests
```

the system can admit an instantaneous burst of up to roughly 250 requests **within bucket capacity**, then sustain near 100/s given steady arrivals and costs.

**Do not interpret B as extra requests allowed over one exact second** without accounting for tokens refilled during that same second.

## 15. Token Budget Formula Over an Interval

For a token bucket capped at \(B\), total tokens spendable over an interval \(\Delta t\) starting from a full bucket are typically bounded by:

\[
N_{\mathrm{allowed}}(\Delta t) \le B + r\Delta t
\]

assuming unit request cost and consistent window accounting.

Example:

```text
B = 200 tokens.
r = 50 tokens/s.
Observation interval = 10 seconds.
```

Theoretical upper bound:

\[
200 + 50\times10 = 700
\]

allowed requests within one window if starting full with no other limits. Over long enough intervals, the average rate still cannot exceed \(r\).

In practice, arrival distributions, timer resolution, concurrency, clocks, and atomicity also influence behavior.

## 16. Leaky Bucket: Smoothing Outbound Rate

A common interpretation of **leaky bucket** is a queue buffering requests and draining at a nearly constant rate:

```text
Arrival (bursty) -> bounded queue -> worker sends 100/s
```

Pros:

- Smooths microbursts.
- Keeps inbound pressure on dependencies relatively uniform.
- Easy to cap maximum emission rate.

Cons:

- When full, must reject/drop or spill to a durable queue.
- Adds queueing latency.
- If average arrivals exceed service rate, backlog grows.
- Short-deadline requests may expire in the queue.
- Requires ordering, priority, and fairness semantics.

**Token buckets typically allow bursts within capacity; leaky-bucket shapers aim for smoother output.** Never pick an algorithm by name alone, as libraries use “leaky bucket” for differing variants.

## 17. Rate Limits Differ from Concurrency Limits

A rate limiter:

```text
Maximum average arrival rate: 2,000 requests/s.
```

Yet if latency rises from 20ms to 2s, in-flight requests surge dramatically. Capping RPS alone may fail to protect pools and memory.

A concurrency limiter:

```text
Maximum in-flight operations: 100.
```

Yet if each operation completes in 1ms, it can theoretically allow up to ~100,000 operations/s—exceeding backend capacity.

Combine them:

```text
Rate limit -> caps arrivals/cost over time.
Concurrency limit -> protects simultaneous resource usage.
Queue bound -> protects backlog/memory.
Deadline -> caps waiting time.
```

Never place a `Semaphore(100)` and claim you enforced a “100 RPS” limit.

## 18. Bounded Queues Are a Business Decision

When all slots are busy, an API can:

1. **Fail fast** with an appropriate response, e.g., 429/503.
2. **Queue briefly with a bound** if within deadline.
3. **Persist a durable job** if business allows async processing.
4. **Drop/coalesce** non-critical updates.
5. **Degrade** secondary features to reserve capacity for core transactions.

Never use unbounded queues:

```text
Incoming > processing capacity
    -> queue grows forever
    -> memory/GC pressure
    -> more timeouts
    -> retries
    -> bigger queue
```

Queueing **creates zero new capacity**; it merely converts immediate overload into backlog and latency for a while.

## 19. Client-Side Rate Limits Differ from Database Limits

An application with three instances:

```text
Pod A: local limiter = 1,000 RPS
Pod B: local limiter = 1,000 RPS
Pod C: local limiter = 1,000 RPS
```

Combined, they can send nearly **3,000 RPS**, not 1,000 RPS.

Options:

- Deliberately configure **per-instance** quotas.
- Divide quota budgets dynamically across pod counts.
- Use a **distributed limiter** operating atomically on a shared key.
- Use a queue/stream with a bounded number of consumers.
- Separate per-tenant quotas from global dependency quotas.
- Accept approximate quotas, measure overshoot, and document contracts if using local token caches/batching.

With Kubernetes autoscaling, static per-pod limits cause total traffic toward NoSQL to scale up whenever pods scale out.

## 20. One Global Limit for All Users Can Be Unfair

Suppose:

```text
Global cap: 5,000 RPS.

Tenant A sends 4,900 RPS.
Tenant B sends   100 RPS.
```

When A bursts to 7,000, B may get throttled despite using very little.

Use **hierarchical limits**:

```text
Global:
    5,000 RPS

Per tenant:
    A <= 3,000 RPS
    B <= 1,000 RPS

Per operation:
    expensive search <= 300 RPS
```

Thresholds are illustrative, not universal recommendations.

Check:

- VIP vs free tiers per business policy.
- Tenant quotas and fairness.
- Dedicated budgets for critical writes.
- Isolating background jobs from foreground traffic.
- Preventing one hot key from breaking the entire service.
- Burst-credit rules.
- Distributed counter consistency and clock skew.

Rate limiting is a **capacity allocation and fairness mechanism**, not merely arithmetic division.

## 21. Cost-Weighted Rate Limiting by Query Expense

A primary-key `GET` and a full-table `SCAN` do not consume equal resources.

*Hypothetical* cost table:

```text
Point GET:               1 token
Small conditional WRITE: 3 tokens
Indexed range query:     5 tokens
Large aggregation:      20 tokens
```

A token bucket with request cost \(c_i\) admits when at least \(c_i\) tokens are available. This prevents a small number of expensive queries from exhausting the backend.

Drawbacks:

- Cost estimates may be inaccurate as payloads or indexes vary.
- Queries may fan out to multiple shards depending on filters.
- Cache hit/miss shifts true backend cost.
- DynamoDB consumed capacity depends on item size and access mode.
- Cassandra/MongoDB/Redis each have distinct cost models.
- Query plans can change as data or indexes evolve.

Calibrate weights using **live telemetry** instead of assuming static fixed operation costs forever.

## 22. HTTP 429, 503, and Retry-After

When exceeding caller quota:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

This tells callers to respect the wait guidance within retry policies. For overloaded dependencies, `503 Service Unavailable` may apply per API contract.

Never assume:

```text
HTTP 429 -> immediately retry 5 times.
```

Instead:

- Preserve idempotency keys for business writes.
- Never blindly retry non-idempotent operations after timeouts.
- Honor `Retry-After` when present and valid.
- Apply exponential backoff + jitter where appropriate.
- Cap deadlines and max attempts.
- Count retries in **offered load**.
- Prevent all clients from waking up at the exact same second.
- Never mask failures with 200/PENDING if the request was not durably accepted.

## 23. Retry Amplification Must Be Measured Separately

An API receives:

```text
Original user requests: 1,000/s.
Each request may attempt twice on timeout.
```

If 40% of original requests retry once:

```text
Original:      1,000/s
Extra retry:     400/s
Total offered: 1,400/s
```

If multiple layers retry independently:

```text
API gateway: 2 attempts
Service:     3 attempts
SDK:         2 attempts
```

Worst-case becomes:

\[
2\times3\times2=12
\]

attempts hitting the dependency for **a single business request**, if every layer exhausts its loop without coordination.

This is how “burst load” can be **self-inflicted by retry policies when a service slows down**.

## 24. Open-Loop Load Generators Must Bound Their Own Resources

If the target requires:

```text
10,000 arrivals/s
```

yet the backend takes 2 seconds to respond, holding all requests in flight requires roughly **20,000 concurrent requests** (in a simple model), excluding queues.

A naive generator can run out of RAM, sockets, file descriptors, or threads before the backend does.

Generator design:

- Scheduler issuing arrival slots on schedule.
- Bounded in-flight `Semaphore`.
- Async I/O or bounded thread pool.
- Record `scheduled` and `failed-to-dispatch` separately.
- Never accumulate unbounded waiting futures.
- Do not blame generator overload on backend response timeouts.
- Monitor CPU, heap, GC, network, and open sockets on the generator host itself.
- Scale across multiple generator instances when needed, coordinating clocks/arrival plans and merging results.

If the generator fails to emit full offered load, the test at target RPS is **INCONCLUSIVE**; never claim the server handled more than was actually dispatched.

## 25. Why `Thread.sleep(1)` Does Not Generate Exactly 1,000 RPS

A naive loop:

```java
while (running) {
    sendRequest();
    Thread.sleep(1);
}
```

Has multiple flaws:

- `sendRequest` may block; rate depends on latency.
- OS scheduler/timer has finite resolution and jitter.
- GC pauses delay the loop.
- `Thread.sleep` does not guarantee waking at exact deadlines.
- TCP connect, DNS, TLS, and serialization take time.
- Loop work time is not subtracted from the interval.
- `sleep(1)` does not yield exactly 1,000 requests/s.

A generator should use **monotonic scheduled deadlines** and record missed slots, or use a tool built for constant-arrival-rate workloads.

## 26. Arrival Models: Evenly Spaced Slots or Random?

### Fixed-Spacing Arrivals

```text
100 RPS -> 1 request / 10 ms.
```

Predictable, useful for testing steady rates with even cadence.

### Poisson-Like Arrivals

Inter-arrival gaps can be drawn from an exponential distribution with mean \(1/\lambda\), producing natural variance in per-interval arrival counts.

### Recorded Trace Replay

Use anonymized, authorized production timestamps.

### Correlated Bursts

Many clients react together to a notification or campaign:

```text
Push notification at T0.
Thousands of users click within 2 seconds.
```

No single arrival model fits every scenario. **Choose based on real traffic sources and risks under test.**

A fixed-spacing test may look stable at 2,000 RPS yet miss microbursts clustering inside a few milliseconds.

## 27. A NoSQL Workload Is More Than RPS

Each request type needs a spec:

```yaml
operation: "GET order by id"
proportion: 0.60
keyDistribution: "zipf-like"
payloadBytes: 200
consistency: "as required"
expectedRows: 1
```

Or:

```yaml
operation: "UPDATE inventory using CAS"
proportion: 0.20
hotKeyFraction: 0.05
documentSizeBytes: 3000
retryPolicy: "bounded"
```

Impacting dimensions:

- Read/write ratio.
- Key access distribution.
- Partition/shard key design.
- Hot tenants/keys.
- Document/item size.
- Query selectivity and index coverage.
- Index update amplification.
- Read consistency, quorum, and replica lag.
- TTL/compaction/tombstone density.
- Cache hit ratio.
- Transaction scope and contention.
- Batching.
- Compression/network payload.
- Background CDC/repair/reindexing.
- Request timeout/retry settings.

**Two benchmarks at identical RPS with different key distributions can perform completely differently.**

## 28. Uniform vs Skewed Key Distributions

A benchmark selecting keys uniformly:

```text
1,000,000 keys.
Each key has roughly equal probability.
```

A real system may see:

```text
10 hot keys receive 40% of requests.
Remaining keys receive 60%.
```

Impacts:

- One partition overloads even while cluster-average CPU stays low.
- CAS/conflict rates spike on hot keys.
- Redis single-thread execution / hot slots saturate.
- DynamoDB partition throughput/throttling caps load.
- Cassandra/Scylla large/hot partitions drive latency.
- MongoDB hot shards or hot documents contend on writes.
- Even very high cache hit rates can trigger hot locks or expiration stampedes.

Test both **uniform distributions** and **production-like skew**, plus explicit hot-key stress scenarios.

## 29. Single-Key Bursts Differ from Distributed Bursts

Compare two 5,000 requests/s workloads:

```text
A: 5,000 point GETs across 500,000 keys.
B: 5,000 conditional UPDATEs on 1 inventory key.
```

A tests read throughput and caching. B tests:

- Serialization/lock/CAS conflicts.
- Single hot-partition capacity.
- Retry amplification.
- Idempotency.
- Fairness among competing requests on the same key.
- User deadlines.
- Correctness under failover.

Claiming “the cluster scales horizontally” does not mean workload B scales horizontally when writes **must serialize through one invariant bottleneck**.

## 30. Read and Write Amplification During Bursts

One logical operation can generate multiple physical operations.

Example:

```text
Write product:
    update source doc
    update 4 indexes
    append outbox
    update materialized read view async
    invalidate cache
```

When 3,000 logical writes/s surge in, the system may execute far more than 3,000 physical mutations/s.

Similarly:

```text
One query:
    scans 20 partitions
    returns only 10 rows
```

A 500 queries/s burst can trigger 10,000 partition touches/s.

Measure:

- Logical RPS and physical operations/s.
- Disk write bytes and compaction.
- Index maintenance cost.
- Query fan-out.
- CDC/event throughput.
- Replica network traffic.
- Cache invalidation rate.
- Read/Write capacity units where provided by the engine.

**Selective load shedding on heavy queries can outperform uniform throttling across all requests.**

## 31. Compaction, Flush, and Background Work Shift Capacity Over Time

NoSQL storage engines run background tasks:

```text
Memtable flush
Compaction
Replica repair
Garbage collection
Snapshot/backup
Index build
CDC log retention
Rebalance
TTL/tombstone cleanup
```

A 30-second test may capture only a warm-cache window before background work kicks in.

Therefore include:

- Warm-up.
- Sufficiently long steady state.
- Soak tests spanning multiple compaction/GC cycles.
- Bursts before, during, and after background tasks.
- Recovery windows long enough for backlogs/latencies to settle.
- Explicit operating conditions in reports.

Never treat a great p99 measured before compaction starts as a full-day guarantee.

## 32. Steady Load Requires a Proper Warm-Up Phase

Sample test schedule:

```text
Warm-up 5 minutes:
    prefill caches, connection pools, JIT, indexes
    do not mix warm-up metrics into main results.

Steady load 10 minutes:
    1,000 RPS, 70% reads, 30% writes
    record metrics at fine intervals.

Cooldown/recovery:
    verify backlog and error state.
```

Durations are illustrative and must match your real system.

Launching `1,000 RPS` immediately while services are cold hits:

- Unwarmed TLS/connection pools.
- Unstabilized Java JIT/GC.
- High cache misses.
- Cold NoSQL page caches.
- Unreacted autoscaling.
- Lagging CDC consumers.

Some systems intentionally test a **cold-start burst**; in that case skipping warm-up is **deliberate and must be labeled**, never confused with steady state.

## 33. Burst Tests Must Measure Recovery Time Too

Illustrative schedule:

```text
Phase A: 500 RPS  —  5 min  — baseline
Phase B: 1000 RPS —  5 min  — steady
Phase C: 5000 RPS — 20 sec  — burst
Phase D: 1000 RPS — 10 min  — recovery
```

Evaluate:

- p95/p99 during the burst.
- Counts of 429/503/timeouts.
- Peak pending connections / queue depth.
- Time for latency to recover to baseline.
- Residual backlog / CDC lag post-burst.
- Retry amplification.
- CPU/IOPS saturation and memory.
- Consistency/correctness faults on write workloads.
- `UNKNOWN` operations requiring reconciliation.

A system may “survive” a 20-second burst yet take 30 minutes to heal its read projections; that is a critical finding, not a minor detail.

## 34. Ramp Tests Find Breaking Points and Headroom

A schedule:

```text
500 -> 750 -> 1000 -> 1250 -> 1500 -> 1750 -> 2000 RPS
```

Hold each step long enough to measure.

At each step, capture:

- Offered/accepted/completed RPS.
- p50/p95/p99 end-to-end latency.
- Error/rejection rates.
- Queue depth and in-flight count.
- CPU, memory, disk, network.
- Per-node/per-partition load.
- Cache hit rate.
- Throttling.
- CDC/replication lag.

Breaking indicators include:

- Non-linear `p99` spike.
- Completion throughput stops climbing.
- Queues/backlogs grow continuously.
- 429/503 rates climb.
- Hot partitions throttle while cluster averages look idle.

Safe capacity requires **headroom**; never run steady production right against the knee point.

## 35. Soak Tests Uncover Degradation Over Time

Sustaining 2,000 RPS for 5 minutes does not guarantee sustaining 2,000 RPS for 4 hours.

Soak tests reveal:

- Memory/connection leaks.
- Compaction backlogs.
- Tombstone buildup.
- Replication/CDC lag.
- Disk space growth.
- Java GC pressure.
- Index bloat.
- Non-draining batch queues.
- TTL expiry waves.
- Cache key churn.
- Background retries.
- File descriptor exhaustion.

Results must show **trends**, not just a final snapshot. If p99 drifts upward under constant offered load, the system has not reached steady state.

## 36. Publish Experiments Only When Generator Limits Are Known

Suppose the generator reports:

```text
Configured: 5,000 RPS.
Actually scheduled: 5,000 RPS.
Actually dispatched: 3,700 RPS.
```

Because the Java load generator ran out of CPU or worker permits.

You cannot claim the backend was tested at **5,000 actual RPS**.

Reports need:

```text
Target offered rate
Scheduled arrivals
Actual dispatch rate
Generator-dropped/missed slots
Server accepted rate
Server completion rate
Client-observed latency
Generator CPU/heap/network utilization
```

When the generator bottlenecks, add generator nodes or change its I/O model; **never tune the server based on flawed generator output**.

## 37. Java 17: Local Token Bucket with a Monotonic Clock

The example below implements a token bucket for **one JVM**. It uses `System.nanoTime()` for elapsed time and `synchronized` to protect in-process state.

```java
public final class LocalTokenBucket {
    private final double capacity;
    private final double refillTokensPerSecond;
    private double tokens;
    private long updatedAtNanos;

    public LocalTokenBucket(
            double capacity,
            double refillTokensPerSecond) {

        if (capacity <= 0 || refillTokensPerSecond <= 0) {
            throw new IllegalArgumentException(
                "Capacity and refill rate must be positive");
        }

        this.capacity = capacity;
        this.refillTokensPerSecond = refillTokensPerSecond;
        this.tokens = capacity;
        this.updatedAtNanos = System.nanoTime();
    }

    public synchronized boolean tryAcquire(double cost) {
        if (!(cost > 0) || cost > capacity) {
            return false;
        }

        long now = System.nanoTime();
        double elapsedSeconds = Math.max(
            0.0, (now - updatedAtNanos) / 1_000_000_000.0);

        tokens = Math.min(
            capacity,
            tokens + elapsedSeconds * refillTokensPerSecond);
        updatedAtNanos = now;

        if (tokens < cost) {
            return false;
        }

        tokens -= cost;
        return true;
    }

    public synchronized double availableTokens() {
        // Reflects only the most recently updated state.
        return tokens;
    }
}
```

Usage example:

```java
LocalTokenBucket bucket =
        new LocalTokenBucket(200, 100);

boolean allowed = bucket.tryAcquire(1);

if (allowed) {
    // Submit request to the next bounded stage.
} else {
    // Reject, queue within deadline, or emit a rate-limit signal.
}
```

Limitations:

- Guaranteed within a single process/JVM only.
- Does not enforce aggregate quota across multiple API pods.
- `availableTokens()` does not actively refill on read; it only inspects stored state.
- Double precision suffices for illustration; strict systems can use fixed-point units.
- `synchronized` adds overhead and can become a hot lock at high throughput.
- Does not guarantee NoSQL capacity; it only throttles command dispatch at the call site.

## 38. Java 17: Open-Loop Pacing and Bounded In-Flight Demo

The standalone program below **simulates a backend with `Thread.sleep`**, without calling a real NoSQL database. Its purpose is separating the **arrival schedule**, **actually dispatched load**, **generator-side rejections**, and **latency from scheduled time**. Save as `PacedLoadDemo.java` and run with Java 17.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.LockSupport;

public final class PacedLoadDemo {
    record Phase(String name, int rps, int seconds) {}

    static final class Counters {
        final LongAdder scheduled = new LongAdder();
        final LongAdder dispatched = new LongAdder();
        final LongAdder generatorRejected = new LongAdder();
        final LongAdder completed = new LongAdder();
        final LongAdder failures = new LongAdder();
        final LongAdder totalLatencyNanos = new LongAdder();
        final AtomicLong maxLatencyNanos = new AtomicLong();

        void record(long latencyNanos) {
            completed.increment();
            totalLatencyNanos.add(latencyNanos);
            maxLatencyNanos.accumulateAndGet(latencyNanos, Math::max);
        }
    }

    static void simulateBackend() throws InterruptedException {
        // Replace with real NoSQL client when running integration/load tests.
        Thread.sleep(20);
    }

    static void runPhase(
            Phase phase,
            ExecutorService pool,
            Semaphore inFlight,
            Counters stats) {

        long intervalNanos = 1_000_000_000L / phase.rps();
        long phaseStart = System.nanoTime();
        int slots = phase.rps() * phase.seconds();

        for (int i = 0; i < slots; i++) {
            long scheduledAt = phaseStart + i * intervalNanos;

            long remaining = scheduledAt - System.nanoTime();
            if (remaining > 0) {
                LockSupport.parkNanos(remaining);
            }

            stats.scheduled.increment();

            // Avoid unbounded queue growth when backend slows down.
            if (!inFlight.tryAcquire()) {
                stats.generatorRejected.increment();
                continue;
            }

            try {
                pool.execute(() -> {
                    try {
                        simulateBackend();
                        stats.record(
                            System.nanoTime() - scheduledAt);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        stats.failures.increment();
                    } finally {
                        inFlight.release();
                    }
                });
                stats.dispatched.increment();
            } catch (RejectedExecutionException ex) {
                inFlight.release();
                stats.generatorRejected.increment();
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        ExecutorService pool =
                Executors.newFixedThreadPool(32);
        Semaphore inFlight = new Semaphore(64);
        Counters stats = new Counters();

        Phase[] plan = {
            new Phase("steady", 100, 3),
            new Phase("burst", 1000, 2),
            new Phase("recovery", 100, 3)
        };

        for (Phase phase : plan) {
            runPhase(phase, pool, inFlight, stats);
            System.out.println(
                "Finished scheduling " + phase.name());
        }

        pool.shutdown();
        if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
            pool.shutdownNow();
        }

        System.out.println("Scheduled=" + stats.scheduled.sum());
        System.out.println("Dispatched=" + stats.dispatched.sum());
        System.out.println(
            "GeneratorRejected=" + stats.generatorRejected.sum());
        System.out.println("Completed=" + stats.completed.sum());
        System.out.println("Failures=" + stats.failures.sum());

        long completed = stats.completed.sum();
        if (completed > 0) {
            double meanMs = stats.totalLatencyNanos.sum()
                    / (double) completed / 1_000_000.0;
            double maxMs = stats.maxLatencyNanos.get()
                    / 1_000_000.0;

            System.out.printf(
                "Mean %.2f ms, max %.2f ms%n", meanMs, maxMs);
        }
    }
}
```

### Limitations of This Demo

- `Thread.sleep(20)` fakes a constant backend and **does not simulate real NoSQL latency**, serialization, consistency, or networking.
- It counts `scheduled` but does not report missed schedule deadlines. The generator can lag; serious tests need a `scheduleLatenessNanos` metric and an anti-uncontrolled-catch-up policy.
- The thread pool has an internal queue; the `Semaphore` caps total submitted in-flight tasks at 64, though tasks may still wait in the pool queue.
- `stats.record` measures latency from **`scheduledAt`**, including any generator queueing, yet lacks a p95/p99 histogram.
- `Scheduled` does not mean every request hit the network.
- With a real backend having timeouts, callbacks must record outcomes, retries, and cancellations clearly.
- The demo shares one `Counters` object across phases; real benchmarks must store histograms/metrics **per phase**.
- Never treat this demo's output as a NoSQL capacity measurement. It only illustrates how to structure a paced generator with bounded in-flight work.

## 39. Why You Should Not Catch Up by Dumping Late Slots Together

Suppose the generator hits a 1-second GC pause while targeting 1,000 RPS.

If the loop sees 1,000 overdue slots and dispatches them all immediately:

```text
T0+1s: 1,000 requests dispatched within a few ms.
```

That creates an **artificial microburst** absent from the arrival plan.

Better policies depending on intent:

- **Record missed slots** and mark the run as failing target offered load.
- Track `schedule lateness` to measure generator capacity.
- Catch up only when modeling real queued arrivals where draining a backlog is intentional.
- Never repeatedly reset `phaseStart` to hide slow dispatch.
- For fixed-rate arrivals, use schedulers/tools with explicit late-slot semantics.

The key rule is **never silently turning steady load into a burst due to generator lag**.

## 40. A Declarative Configuration-Driven Test Plan

Example experiment YAML:

```yaml
testName: "orders-steady-burst-01"
environment: "staging-like-production"
dataset:
  orderCount: 10000000
  customerCount: 100000
  hotCustomerShare: 0.05
workload:
  operations:
    getById: 0.60
    listByCustomer: 0.20
    conditionalUpdate: 0.20
  arrivalModel: "open-loop-fixed-pacing"
  keyDistribution: "skewed"
  payloadProfile: "production-like"
  retries:
    policy: "bounded-and-instrumented"
  stages:
    - name: "warmup"
      rps: 500
      seconds: 300
    - name: "steady"
      rps: 1000
      seconds: 600
    - name: "burst"
      rps: 5000
      seconds: 20
    - name: "recovery"
      rps: 1000
      seconds: 600
limits:
  generatorMaxInFlight: 2000
  generatorQueuePolicy: "reject-and-count"
observability:
  histogram: "end-to-end-and-db"
  metricsIntervalSeconds: 1
  recordGeneratorMissedSlots: true
```

Numbers are illustrative. Real datasets must reflect topology, item sizes, indexes, TTLs, hot keys, consistency, and background workloads. Never run destructive stress tests against live transactional databases without approved operational scope.

## 41. Do Not Size Load Rates from Daily Average QPS

Example:

```text
Total requests per day: 86,400,000
Average: 1,000 requests/s
```

Yet reality may be:

```text
Peak minute: 5,000 requests/s
Peak second: 12,000 requests/s
Peak 100ms: 3,000 requests
```

Peak 100ms corresponds to a vastly higher instantaneous rate than the daily average. When designing load:

- Derive baselines from real distributions.
- Preserve per-second/per-minute peaks.
- Reproduce microbursts when impactful.
- Account for seasonality, flash sales, and notifications.
- Account for post-rollout/app-upgrade shifts.
- Evaluate headroom for zonal/system failures.

**Average throughput is only a starting point**, never a capacity target.

## 42. Latency Histograms: Never Record Only Averages

An experiment shows:

```text
95% requests:  20ms.
4% requests:  100ms.
1% requests:  2,000ms.
```

The average may look acceptable for some workloads, yet 1% at 2 seconds severely impacts UX and retries.

Measure:

- p50, p90, p95, p99, and p99.9 when sample count suffices.
- Mean and standard deviation where helpful.
- Max latency, never in isolation.
- Separate latencies for successes and errors.
- Queue wait vs database service time vs network time.
- Client-observed end-to-end latency.
- Breakdown by operation type and tenant/hot partition.
- Time-to-recovery post-burst.

With only 50 samples, p99 is far less reliable than a histogram of tens of thousands of samples. Publish sample counts and sampling methodology.

## 43. Comparing Percentiles Requires Consistent Boundaries

A dashboard shows:

```text
Server processing p99 = 50 ms.
Client observed p99   = 900 ms.
```

The gap can come from:

- API queue wait.
- Connection pool acquisition.
- Network RTT/retransmissions.
- JSON serialization.
- Load-balancer/proxy queues.
- Client-side scheduling lag.
- Retries or timeout waits.
- CDC/read-model waits.

Instrument the timeline:

```text
scheduled -> dispatched -> accepted
    -> enqueued -> DB executed
    -> response written -> client received
```

**Server handler p99 does not equal user-perceived p99.**

## 44. Measure in Short Windows, Not Just Whole-Run Aggregates

A 20-second burst inside a 30-minute run can be buried by an overall histogram.

Capture:

```text
1-second or 5-second time series:
    offered RPS
    accepted/completed RPS
    p99 latency
    error/429/timeout
    queue size
    CPU/IOPS
```

Also keep **per-phase aggregate histograms** for large sample counts.

Ensure histogram merging uses proper algorithms. Never compute run-wide p99 by **averaging per-second p99s**—that does not yield true p99.

## 45. Error Measurements Need a Taxonomy

A column reading “errors = 5%” reveals no root cause.

Categorize:

| Category | Example | Interpretation |
| --- | --- | --- |
| Admission rejection | HTTP 429 | Rate limit/quota |
| Overload unavailable | 503 | Dependency/queue cannot accept |
| Client timeout | Deadline exceeded | Response too slow; write outcome may be UNKNOWN |
| Transport failure | Connection reset | Network/endpoint |
| NoSQL throttling | Capacity limit | Partition/table/service constraint |
| CAS business conflict | Condition not met | May be valid business behavior, not infra failure |
| Validation failure | Bad payload | Generator/test data may be invalid |
| Auth failure | Invalid token | Test setup or security policy |
| Server 5xx | Internal error | Requires root-cause analysis |
| CDC lag SLO violation | Slow projection | Read-side freshness issue |
| Data invariant violation | Duplicate reservation/charge | Correctness failure |

A `409` when two clients contend for the last unit can be the **correct result**; never lump it into infrastructure 5xx error rates. Still count business rejection rates to understand true load.

## 46. Rate Limits Need Clear Scopes

A limiter key can be scoped by:

```text
global
global + region
tenant
tenant + operation
authenticated user
API key
database shard/partition route
destination service
```

Do not rely on **IP** alone for every workload:

- NAT aggregates many users behind one IP.
- One user can rotate IPs or use proxies.
- Easily causes unfairness.
- Authentication is the trusted identity source for per-account quotas.
- Regions and geo-routing need global budget awareness.

Never trust a client-supplied `X-Tenant-Id` header to grant extra quota without authorization checks. Rate limiting and authorization are not completely separate.

## 47. Redis Lua: Single-Key Distributed Token Bucket

An illustrative Lua script for a **single-key limiter**. Uses Redis server time to avoid clock skew across Java pods.

```lua
-- KEYS[1]: token bucket hash
-- ARGV[1]: refill rate tokens/second
-- ARGV[2]: bucket capacity
-- ARGV[3]: request cost
-- ARGV[4]: key TTL in milliseconds

local rate = tonumber(ARGV[1])
local capacity = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])

if not rate or not capacity or not cost or not ttl
   or rate <= 0 or capacity <= 0 or cost <= 0 or ttl <= 0 then
    return {0, -1, -1}
end

if cost > capacity then
    return {0, -1, -1}
end

local now = redis.call("TIME")
local nowMs = now[1] * 1000 + math.floor(now[2] / 1000)

local oldTokens = tonumber(redis.call("HGET", KEYS[1], "tokens"))
local lastMs = tonumber(redis.call("HGET", KEYS[1], "last_ms"))

local tokens = oldTokens or capacity
local elapsed = 0

if lastMs then
    elapsed = math.max(0, nowMs - lastMs)
end

tokens = math.min(capacity, tokens + elapsed * rate / 1000)

local allowed = 0
local retryMs = 0

if tokens >= cost then
    allowed = 1
    tokens = tokens - cost
else
    retryMs = math.ceil((cost - tokens) * 1000 / rate)
end

redis.call("HSET", KEYS[1],
    "tokens", tokens,
    "last_ms", nowMs)
redis.call("PEXPIRE", KEYS[1], ttl)

return {allowed, math.floor(tokens), retryMs}
```

### Non-Negotiable Limitations

- Provides an **atomic decision on one key in one Redis instance**, not automatically a globally consistent cross-region quota.
- Redis Cluster enforces hash-slot rules on multi-key scripts.
- Replication/failover/persistence may roll back quota state depending on config.
- Key TTL must exceed full refill time; a too-short TTL resets the bucket to full repeatedly, overshooting expected quotas.
- `TIME` uses wall clock; if server clocks shift, `max(0, ...)` prevents negative refills yet does not solve every clock/failover edge case.
- A hot global rate-limit key can itself become a bottleneck.
- The script does not replace limiters/concurrency caps on the target NoSQL store.
- Strict financial/contractual quotas have accuracy, audit, and authority requirements beyond a Redis cache.

## 48. Sizing TTL for a Token Bucket

If a bucket has:

```text
B = 100 tokens.
r = 10 tokens/s.
```

Time to refill from empty to full:

\[
T_{\mathrm{refill}}=\frac{B}{r}=10\ \text{seconds}
\]

If the key TTL is only 1 second and traffic pauses, the key expires quickly; the next request creates a new bucket **full of 100 tokens**, whereas policy expected only 10 tokens refilled in one second.

One option is setting key TTL **longer than full refill time**, plus a safety margin considering traffic and idle eviction policies. Exact strategy must match quota semantics, failover, and memory cost.

Rate-limiter TTL is unrelated to processed-event idempotency ledger TTL; those two states have different safety windows.

## 49. Token Buckets Absorb Bursts but Can Also Create Synchronized Bursts

Suppose 1,000 clients wait for tokens and simultaneously receive quota:

- If each client holds its own local bucket, combined bursts can be huge.
- A distributed bucket can hand out many tokens immediately on refill.
- Identical `sleep(retryAfter)` logic can trigger a **thundering herd**.
- A limiter placed too deep past queues fails to protect ingress memory.
- Per-tenant limiters may not protect a hot shard shared by multiple tenants.

Mitigations by workload:

- Jitter on retries.
- Client-side pacing/shaping.
- Global + per-key + concurrency gates.
- Bounded queues.
- Admission checks before expensive parsing/DB work.
- Hot-partition monitoring.
- Sizing burst capacity \(B\) within backend headroom.

**Allowing bursts is a policy choice**, not an inherently good default.

## 50. Limiter Overhead Must Not Exceed Its Benefit

A limiter calling Redis on every request:

```text
API request
    -> Redis EVAL
    -> NoSQL operation
```

At very high traffic, the limiter can introduce:

- A Redis hot key.
- Extra RTT on every request.
- A new critical dependency.
- Failure modes when Redis is unavailable.
- Drift between admitted quota and actual NoSQL load due to timeouts.
- Overshoot if the app unconditionally falls back to `allow`.

Optimizations:

- Local token reservations/leases from global quota with guardrails.
- Sharded limiters by tenant/key.
- Gateway-native rate limiting.
- Bulkheads / per-shard concurrency limits.
- Offline quota estimates for low-risk workloads.
- Reserving strict global limiters only for operations that need them.
- Tracking actual overshoot.

**Failing open vs failing closed during a limiter outage is a risk decision**, never something left accidentally to a Redis exception handler.

## 51. NoSQL: MongoDB Under Steady and Burst Loads

In MongoDB, paths to benchmark include:

- Point `find` by `_id`.
- Range/indexed queries with `sort`/`limit`.
- `updateOne` with version/CAS.
- Multi-document transactions.
- Aggregations and change streams.
- Read preference/concern and write concern.
- Shard targeting and `mongos` routing.

A burst can expose:

- A hot shard caused by shard key choice.
- Scatter-gather queries.
- Index update overhead.
- Connection pool wait/checkout latency.
- Document-level write conflicts.
- Transaction aborts/retries.
- Replication lag.
- Cache/page faults.
- Oplog/change stream backlogs.

A low-latency indexed GET at steady rate **does not prove** aggregations and transactions share the same capacity.

When benchmarking, never silently downgrade read concern or write concern just to boost completed RPS if business contracts require stronger guarantees.

## 52. DynamoDB Under Steady and Burst Loads

In DynamoDB, observe:

- Partition key distribution.
- Consumed read/write capacity.
- Per-partition hot-key behavior.
- Throttling and retries.
- Item sizes and response sizes.
- Base table vs GSI access.
- Transactional read/write costs.
- GSI propagation lag.
- DynamoDB Streams consumer lag.
- On-demand vs provisioned capacity behavior under actual config.

A table with plenty of aggregate capacity **can still throttle on a single hot partition key**. Tests should cover:

```text
A. Uniform keys.
B. 1% keys receive 40% operations.
C. Sudden burst to a single tenant/key.
```

Distinguish throttling at account, table, index, or partition level via telemetry. SDK retries inflate request volume and distort offered load; measure both attempts and logical commands.

## 53. Cassandra and ScyllaDB Under Bursts

Critical factors:

- Partition key distribution and hot partitions.
- Wide/large partitions reading many clustering rows.
- LWT/CAS contention.
- Tombstone scans.
- Coordinator load.
- Replica consistency levels.
- Compaction and SSTable read/write amplification.
- Memtable flushes.
- Hinted handoff/repair/streaming.
- Driver pooling, speculative execution, and retry policies.
- Cross-datacenter networking.

Example:

```text
Uniform read workload:
    SELECT one partition/small range.

Burst hot key:
    2,000 LWT attempts/s on one inventory partition.
```

The two workloads produce vastly different p99 and conflict profiles. A burst queuing up coordinators does not mean adding CPUs will fix it if invariants must serialize on one partition.

With ScyllaDB/Cassandra, check engine/version capabilities before tuning caching, metrics, concurrency, and CDC.

## 54. Redis as Both Cache and Rate Limiter

Redis serves mixed traffic:

```text
Application GET/SET cache
Distributed token bucket Lua
Session lookup
Pub/Sub/Streams
Hot counters
```

A burst hitting the limiter can overload a **Redis hot key**, slowing cache GETs too. When benchmarking:

- Clarify whether Redis is the **subject under test** or a supporting dependency.
- Measure cache hit/miss, command latency, event loop/CPU, and memory.
- Measure script latency, key hotspots, and evictions.
- Test failover and replica-read semantics if used in production.
- Never treat a successful Redis cache GET as authoritative confirmation for inventory/payments.
- Never extrapolate Lua transaction or Streams consumer capacity from simple counter benchmarks.

If limiter and cache share one Redis cluster, they compete for resources, creating nasty feedback loops during bursts.

## 55. Cache Hit Ratio Shifts During Bursts

Steady-state example:

```text
GET 1,000 RPS.
Cache hit: 95%.
NoSQL source: ~50 reads/s.
```

During a flash crowd on fresh keys:

```text
GET 5,000 RPS.
Cache hit: 20%.
NoSQL source: ~4,000 reads/s.
```

Even though frontend traffic grew only 5x, NoSQL source read rate jumped nearly **80x** in this example.

Measure together:

- Cache hit ratio per phase and key distribution.
- Source fallback QPS.
- Single-flight/coalescing.
- Cache fill latency.
- TTL/eviction patterns.
- Replica lag.
- Negative caching.
- Hot-key invalidation bursts.
- Freshness / read-your-writes semantics.

**HTTP rate alone cannot predict database load if cache hit behavior shifts.**

## 56. CDC and Materialized Views Also Suffer During Bursts

A command path:

```text
Write source
    -> outbox/change stream
    -> broker
    -> consumer
    -> read model/search index
```

A burst may leave the write authority healthy while downstream experiences:

- Growing queue lag.
- Saturated consumer throughput.
- Delayed search index refreshes.
- Materialized summaries serving stale data.
- Heavy dedupe-ledger writes.
- Stuck DLQ/poison events.
- Delayed cache invalidations.

Measure:

```text
source_write_commit_rate
events_published_rate
events_consumed_rate
consumer_backlog
oldest_unprocessed_event_age
projection_revision_lag
time_to_catch_up
```

A load test checking only HTTP 200 without measuring **projection freshness** misses severe product violations.

## 57. Write Paths with UNKNOWN Commits During Bursts

When a write times out, the server may have committed while the ACK was lost. If the client retries a non-idempotent command:

```text
INCREMENT +1
timeout after commit
retry +1
```

duplicate effects occur.

Load tests require:

- Stable `operationId`.
- API-appropriate driver retry policies.
- Dedupe markers/ledgers.
- Distinguishing `APPLIED`, `REJECTED`, and `UNKNOWN`.
- Never treating client timeout as “server definitely did not write”.
- Post-test reconciliation to verify business invariants.
- Tracking attempted writes vs distinct logical effects.
- Checking for duplicate charges, reservations, or counters.

**A system can hit great p99 latency while corrupting data on retries**, so performance reports must include correctness gates.

## 58. Do Not Disable Consistency Safeguards to “Polish Numbers”

A test trying to raise RPS may be tempted to:

```text
Disable transactions.
Lower consistency level.
Skip optimistic locking.
Ignore write acknowledgments.
Stop idempotency ledgers.
```

After those changes, p99 looks nicer, yet **it is no longer the same business behavior**.

Valid comparisons must preserve:

- Read/write consistency contracts.
- Durability requirements.
- Business invariant checks.
- Tenant authorization.
- Transaction boundaries.
- Idempotency behavior.
- Read-your-writes scope if promised.

You can run a **separate experiment** with relaxed consistency to quantify its cost, but never use it to claim production SLO compliance if the product rejects those semantics.

## 59. When to Drop vs When to Queue?

| Request | Can Fail Fast? | Can Queue? | Notes |
| --- | --- | --- | --- |
| Public catalog read | Usually yes | Very briefly | Cache/stale per contract |
| User search | Yes | Briefly | Avoid full-scan fallbacks causing storms |
| User profile update | Can 429 | Yes if intent/receipt exists | Never ACK committed before durable write |
| Inventory reservation | Can reject | Needs state/expiry design | Never double-reserve |
| Payment capture | Never blind-retry new ID | Durable workflow | `UNKNOWN` handling and reconciliation |
| Analytics refresh | Usually deferrable | Yes | Prioritize foreground traffic |
| CDC projection update | Never silently drop | Durable queue/replay | Monitor lag/retention |
| Telemetry sampling | Can drop per policy | Not required | Do not equate with business audits |

**Admission semantics are part of business design.** Neither should every request queue forever, nor can every event be dropped.

## 60. Post-Burst Recovery SLOs

A strong verification criterion:

```text
Burst ends at T0.

Within 2 minutes:
    API p99 returns below threshold.
    Queue backlog drops below threshold.
    No permanent growth in unknown outcomes.

Within 5 minutes:
    CDC projection lag returns below freshness threshold.
```

Thresholds are examples and must reflect product risk.

Measure:

- **Time to p99 recovery.**
- **Time to queue drain.**
- **Time to consumer catch-up.**
- **Time to resolve unknown writes.**
- **Time to restore CPU/IOPS headroom.**
- **Time for autoscaling to settle.**

If a system survives a peak yet takes longer to recover than the gap between bursts, the next burst hits an already-uncleared backlog.

## 61. Autoscaling Cannot Replace Admission Control

Autoscaling has lag:

```text
Load spike.
Metrics aggregation.
Scale decision.
Provision pods/nodes.
Warm-up connections/caches.
Shift traffic.
```

In the meantime, you need:

- Built-in headroom.
- Rate limiting.
- Concurrency caps.
- Bounded queues.
- Load shedding.
- Retry budgets.
- Cache/circuit-breaker policies.

In NoSQL, adding API pods can **increase load on the database** without increasing database capacity. Autoscaling must consider throughput/quorums, shard distribution, and real hot-key bottlenecks.

## 62. Set Limits by SLO, Not Just Peak Benchmarks

Suppose a ramp test shows:

```text
At 2,000 RPS:
    p99=70ms, errors<0.1%

At 2,400 RPS:
    p99=140ms, errors=0.5%

At 3,000 RPS:
    p99=800ms, errors=12%
```

If business requires:

```text
p99 <= 150ms
error rate <= 0.5%
```

2,400 RPS is already right at the edge and needs headroom; never set a global steady admission limit at 3,000 just because completions once touched that rate.

Account for:

- N-1 replication/failover scenarios.
- Periodic compaction/backups.
- Hot-key skew.
- Shifting read/write mixes.
- Background CDC/index jobs.
- Burst margin.
- Accurate detection/throttling granularity.

**Rate limits must be calibrated to capacity under SLOs and failure modes, not a single peak throughput figure.**

## 63. The N-1 Problem: Is the Limiter Still Safe When a Node Drops?

Suppose a 4-node cluster runs steady load near total capacity. When one node becomes unavailable:

```text
Effective capacity may drop.
Rebalance/replication work increases.
Tail latency rises.
```

A limiter tuned to 4-node peak capacity may overload the cluster during an incident.

Test:

1. Normal steady rate.
2. Remove one node/partition owner via approved staging procedures.
3. Observe effective capacity, latency, and errors.
4. Tune admission/backpressure.
5. Observe recovery and repair.
6. Verify consistency is not improperly downgraded.
7. Observe how hot keys reroute.

Never compute N-1 capacity mechanically as `3/4`; shard placement, quorums, and storage overhead make degradation non-linear.

## 64. Required Metrics in a Load Test Report

Minimum report contents:

```text
Test ID:
Environment and topology:
Database/driver versions:
Dataset, indexes, partitions:
Consistency/durability settings:
Traffic mix, key distribution:
Load model: open/closed/trace:
Warm-up and measurement windows:
Target offered arrival rate:
Actual scheduled/dispatched rate:
Accepted/completed/failed/rejected rates:
p50/p95/p99 end-to-end latency by operation:
Generator missed slots/CPU:
NoSQL CPU/IOPS/network/compaction:
Per-shard hot key/throttling:
Connections and queue:
Retry amplification:
CDC/read model freshness:
Recovery duration:
Business correctness reconciliation:
```

Attach **time ranges and phase markers** to every chart. Never show a single “70% CPU” screenshot and claim 30% headroom remains: one shard or hot key may be saturated even when average CPU is low.

## 65. Example Measurement Table and Interpretation

Purely hypothetical figures:

| Phase | Target RPS | Dispatched RPS | Completed RPS | p99 End-to-End | Reject/Timeout | Projection Lag p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Steady | 1,000 | 1,000 | 995 | 48 ms | 0.3% | 0.4 s |
| Ramp 2× | 2,000 | 2,000 | 1,970 | 110 ms | 1.0% | 1.8 s |
| Burst 5× | 5,000 | 4,700 | 2,100 | 2,800 ms | 40% | 24 s |
| Recovery | 1,000 | 1,000 | 1,250 | 320 ms | 3.0% | 9 s |
| Recovered | 1,000 | 1,000 | 995 | 50 ms | 0.3% | 0.5 s |

Interpretation:

- Burst configured at 5,000 RPS yet dispatched only 4,700: **the generator missed/dropped load** or hit an upstream rate gate; do not call this a full 5,000 RPS backend test.
- Completed RPS during recovery can exceed offered load while **draining backlog from the prior phase** if counted by completion timestamp.
- Projection lag can recover more slowly than HTTP latency.
- Burst rejections/timeouts must be classified rather than lumped as “system errors”.
- Verify queues/backlogs and correctness alongside latency.

## 66. Controlled Comparison for a Rate Limiter

To evaluate a limiter, run at least two groups under the same workload:

**A — No limiter or non-binding limiter** (in a safe test environment):

```text
Burst 5,000 RPS.
Observe queue, errors, p99, backend saturation.
```

**B — Admission + token bucket + concurrency cap enabled:**

```text
Same offered 5,000 RPS.
Some requests intentionally receive 429.
Accepted requests may have lower p99.
Backend queue protected.
```

Never conclude B “handled 5,000 RPS” if it **rejected 3,000 RPS**. A valid conclusion reads:

> Under 5,000 RPS offered load, the limiter kept 2,000 RPS of admitted requests within latency SLO, shed the excess cleanly, and prevented sustained timeouts and queue buildup.

That is a success in **overload behavior**, not an increase in raw database capacity.

## 67. Separate Limits for Reads and Writes

An architecture typically separates:

```text
Write commands:
    require consistency/invariants, often costlier.

Read queries:
    can scale via caches/projections, though some queries are very heavy.

Background:
    reindexing, CDC, analytics, compaction.
```

Use separate budgets:

```text
critical writes        -> reserved concurrency
point reads            -> larger pool
expensive search       -> smaller pool
bulk exports           -> low priority, rate-limited
reconciliation workers -> durable backlog with upper bound
```

Note: **Never defer reconciliation indefinitely just to make API p99 look good**. If unknown payments or CDC retention windows are nearing expiry, background work carries severe business risk and must be prioritized by deadline.

## 68. Per-Shard or Per-Key Limits Are Harder Than Global Quotas

A cluster may handle 10,000 aggregate RPS yet tolerate only 300 RPS on one hot partition for a given operation.

An 8,000 RPS global quota still allows:

```text
8,000 requests/s all hitting hot partition P1.
```

Therefore consider:

- Key-aware admission.
- Per-tenant/entity limits or hash-sharding where suitable.
- Adaptive concurrency per destination.
- Caches/materialized views to offload reads.
- Queues/single-writers for hot-key mutations where business permits.
- Data model/sharding redesign if key distribution is the root bottleneck.
- Preventing lost updates when serializing writes through workers.
- Per-partition saturation monitoring.

**Rate limiters do not replace proper partition-key design**; they merely stop the system from collapsing under adverse skew.

## 69. Adaptive Concurrency: Reacting to Latency

A strategy can adjust in-flight limits based on:

- Rising latency.
- Queue wait.
- Throttling.
- Error rates.
- Service time and throughput.
- Backend saturation.

Conceptual loop:

```text
If latency rises and queue grows:
    reduce allowed concurrency gradually.

If latency stable and errors low:
    probe slightly higher concurrency.
```

Risks:

- Noisy metrics cause limiter oscillation.
- Ramping up too fast triggers bursts.
- Cutting too aggressively causes underutilization.
- Independent instances adjusting simultaneously can synchronize into herds.
- A single adaptive limiter cannot guarantee cross-tenant fairness.

Test under **steady, burst, periodic load, and dependency failures**, with min/max bounds and rollback controls.

## 70. Failure Scenarios Under Rising Load

| Scenario | Potential Effect | What to Verify |
| --- | --- | --- |
| 10× traffic burst | Queues grow, p99 spikes | Rate limits + bounded queues |
| Generator GC pause | Missed slots or catch-up burst | Isolate generator artifacts |
| One hot shard | Local throttling | Per-shard metrics, routing |
| DB node failover | Timeouts/unknown writes | Idempotency, consistency |
| Cache invalidation burst | Stampede to source | Single-flight/backpressure |
| CDC consumer outage | Stale projections | Lag, replay, retention |
| Broker redelivery | Duplicate processing | Consumer idempotency |
| Client retry storm | Offered RPS multiplies | Retry budgets + jitter |
| Redis limiter outage | Quota state lost | Fail-open/closed policy |
| TTL expiry wave | Simultaneous cache misses | TTL jitter/cache warming |
| Expensive query mix shift | CPU/IO spike at constant RPS | Weighted limits/query plans |
| Transaction conflicts | Write p99 rises | CAS revalidation, hot-key fixes |
| Batch backfill overlaps peak | Foreground latency degrades | Background scheduling/quotas |
| Network partition | Quorum/read issues | Do not downgrade consistency |
| Post-recovery burst | Queue not yet drained | Time-to-recovery SLO |

## 71. Common Benchmark Design Mistakes

**“500 threads means 500 RPS.”** No; thread count is concurrency, whereas throughput depends on latency and think time.

**“Benchmark RPS is fixed because each thread sleeps 10 ms.”** No if prior requests block or OS scheduling lags.

**“Server throughput looks steady, so bursts are handled.”** Not necessarily: offered load may exceed completions while backlogs grow.

**“Average latency is 50 ms, so p99 is fine.”** Tail latency can be very high.

**“Completed RPS equals offered RPS.”** False whenever 429s, queues, retries, or generator drops occur.

**“Setting token bucket r=100, B=100 means no second can admit more than 100.”** The bucket holds burst credits; evaluate \(B+r\Delta t\).

**“A per-pod limiter is enough.”** N pods multiply total quota.

**“429 is a server failure.”** 429 can be intentional policy enforcement; separate it from 503s and timeouts.

**“Adding retries increases availability.”** It can trigger retry storms.

**“An unbounded queue absorbs any burst.”** Queues merely shift the problem onto memory and latency.

**“95% steady cache hit rate will hold during a flash crowd.”** Key distributions and TTLs can shift sharply.

**“One shard at 100% CPU while cluster CPU is 40% means plenty of capacity left.”** You may have hit a per-key bottleneck.

**“Adding API pods makes NoSQL faster.”** It may only increase DB load.

**“30 seconds represents an entire day.”** Compaction, GC, TTLs, and repairs appear later.

**“Run from cold start and call it steady state.”** Without warm-up, metrics mix phases.

**“Benchmark weak consistency and extrapolate to strong transactions.”** Different semantics.

**“Compute run-wide p99 by averaging per-second p99s.”** Statistically invalid.

**“A write timeout means the write definitely did not commit.”** It may have committed with a lost ACK.

**“The limiter worked, so the backend gained capacity.”** Limiters shape offered/admitted work; they do not increase physical processing capacity.

## 72. Practice Exercise 1: Distinguishing Open vs Closed Workloads

Given two tests:

```text
Test A:
    100 virtual users.
    Each waits for response then sends next.

Test B:
    1,000 arrivals/s independent of response.
    Max in-flight = 500.
```

Tasks:

1. Which model is closed-loop and which is open-loop?
2. When server p99 rises from 50ms to 2s, how does the offered rate of each model behave?
3. Which test risks coordinated omission if misinterpreted?
4. When B runs out of permits, how must dropped requests be recorded?
5. Why measure generator schedule lateness?
6. Can you use A's results to conclude the server handles 1,000 RPS?

Hint: identify the arrival process before looking at throughput.

## 73. Practice Exercise 2: Calculating Burst Backlog

A service has:

```text
Normal incoming:     1,000 ops/s.
Capacity:            2,000 ops/s.
Burst incoming:      5,000 ops/s for 15s.
Post-burst incoming: 1,000 ops/s.
```

Assume unbounded queue, no retries, constant capacity.

Questions:

1. How much does backlog grow after 15 seconds?
2. Once incoming returns to 1,000 ops/s, how much capacity remains to drain the queue?
3. How long does draining take in the simple model?
4. What happens if the queue holds at most 10,000 tasks?
5. How do timeouts and retries alter the calculation?

Hint: backlog growth \((5,000-2,000)\times15\). Spare post-burst capacity \(2,000-1,000\).

## 74. Practice Exercise 3: Token Bucket

Limits:

```text
Refill rate r = 200 tokens/s.
Capacity B = 500 tokens.
Cost = 1 token/request.
Bucket initially full.
```

Tasks:

1. Compute maximum requests admissible immediately at T0.
2. Estimate the upper-bound total quota over a 5-second window under the simple model.
3. Explain why fixed-window differs from token bucket.
4. With three pods each holding its own local bucket, what is the maximum combined burst?
5. Propose a distributed limiter when a global quota is required.
6. If the limiter Redis fails, should a payment API fail-open or fail-closed?

Hint: question 6 depends on correctness/capacity/availability policy; there is no single universal answer.

## 75. Practice Exercise 4: Detecting a Hot Partition

Two load tests:

```text
A:
    2,000 RPS GET spread across 1 million product IDs.

B:
    2,000 RPS UPDATE on the same inventory key.
```

Measure:

- Per-shard/partition throughput.
- CAS/conflict rate.
- p95/p99.
- Retry amplification.
- Backend CPU/IOPS.
- Query fan-out.
- Queue wait.
- Correctness constraints under retries.

Then propose a data-model or concurrency-control change for workload B.

## 76. Practice Exercise 5: Overloaded Load Generator

A tool configuration:

```text
Target offered:       8,000 RPS.
Scheduled:            8,000 RPS.
Dispatched:           5,200 RPS.
Generator CPU:        100%.
Completed success:    5,000 RPS.
```

Questions:

1. Can you conclude the server sustains 8,000 RPS?
2. What can you conclude more reliably?
3. How should the generator be modified?
4. Why does adding threads not always solve it?
5. Which metrics must be retained when the generator self-drops requests?
6. When adding generator nodes, how must arrival plans and results be synchronized?

## 77. Practice Exercise 6: Post-Burst Analysis

A system shows:

```text
Before burst:
    API p99 50ms, CDC lag 1s.

During 5x burst:
    API p99 1s, CDC lag 50s.

Five minutes after burst:
    API p99 60ms, CDC lag 40s.
```

Tasks:

1. Has the API recovered per its latency SLO?
2. Has the read model recovered?
3. If the orders page reads from the CDC projection, what might users see?
4. Which metrics and alerts should be added?
5. Should you raise the API RPS limit before consumers catch up?
6. How do you prove no events were lost to retention expiry?

## 78. A Testing Matrix

| Code | Scenario | Criteria |
| --- | --- | --- |
| T01 | Steady fixed arrivals | Actual dispatched matches target, generator healthy |
| T02 | Closed-loop users | Report workload accurately, do not infer fixed offered rate |
| T03 | Generator pause | Detect missed slots / schedule lag |
| T04 | 4× burst for 30s | Measure p99/errors/backlog/recovery |
| T05 | 100ms microburst | Queues/sockets/hot partitions stay safe |
| T06 | Repeated burst train | Backlog drains between pulses |
| T07 | Ramp to saturation | Identify breaking point within SLO |
| T08 | Long soak | No leak trends or unbounded lag growth |
| T09 | Uniform vs skewed keys | Identify hot partitions |
| T10 | Cache hit ratio drop | Source fallback stays within budget |
| T11 | Retry storm | Retry budget and jitter take effect |
| T12 | API pod autoscale | Global quota is not accidentally multiplied |
| T13 | Limiter Redis failover | Fail-open/closed matches policy |
| T14 | Token bucket reset/TTL | No erroneous burst-credit grants |
| T15 | Rate + concurrency gate | No unbounded in-flight work |
| T16 | Queue full | Reject/async behavior matches contract |
| T17 | Write timeout after commit | No duplicate business effects |
| T18 | NoSQL node failover | Consistency/correctness preserved |
| T19 | CDC consumer stopped | Lag/retention alerts and catch-up |
| T20 | Expensive-query burst | Weighted quotas or workload isolation |
| T21 | Noisy Tenant A | Tenant B keeps contractual fairness |
| T22 | Hot last-item reservation | CAS/atomic invariant holds |
| T23 | Post-burst stale projection | Freshness SLO measured |
| T24 | Recovery phase | Time-to-recover meets target |
| T25 | Read consistency mix | No semantic bait-and-switch |
| T26 | Client/server latency split | Per-phase histograms captured |
| T27 | Generator overload | Run marked INCONCLUSIVE |
| T28 | N-1 node | Headroom and limiters hold |
| T29 | TTL/compaction cycle | Tail latency observed |
| T30 | Batch/backfill at peak | Background jobs controlled |

## 79. Acceptance Criteria

| Code | Requirement | Evidence |
| --- | --- | --- |
| AC-01 | Workload model (open/closed) explicitly stated | Test configuration |
| AC-02 | Offered, scheduled, dispatched, admitted, completed tracked | Counter/trace review |
| AC-03 | Generator does not silently reduce load | Schedule lateness / missed slots |
| AC-04 | End-to-end latency histograms accurate | Per-phase p50/p95/p99 and sample counts |
| AC-05 | RPS not confused with concurrency | Test documentation |
| AC-06 | Includes steady, ramp, burst, recovery, soak | Test plan |
| AC-07 | Burst duration and peak clear | Arrival time series |
| AC-08 | Key distribution reflects workload | Uniform/skew/hot-key tests |
| AC-09 | Read/write/query mix and payloads preserved | Workload profile |
| AC-10 | Consistency/durability unchanged across comparisons | Driver/database config |
| AC-11 | Rate limits have clear scope and units | Limiter contract |
| AC-12 | Token bucket handles capacity/refill properly | Boundary tests |
| AC-13 | Multi-pod stays within global quota policy | Distributed quota test |
| AC-14 | Concurrency and queues bounded | Overload test |
| AC-15 | Retries have jitter/budget and are measured | Fault load test |
| AC-16 | Quota rejections separated from infra errors | Error taxonomy |
| AC-17 | Hot partitions monitored | Per-shard metrics |
| AC-18 | Cache stampedes controlled | Cache miss burst |
| AC-19 | CDC/read projections meet freshness targets | Source-to-view lag |
| AC-20 | Post-burst backlog drains within RTO/SLO | Recovery timeline |
| AC-21 | Node failover preserves business logic | N-1 fault test |
| AC-22 | Client write timeouts cause no duplicates | Idempotency test |
| AC-23 | Background work does not mask capacity limits | Soak/compaction observation |
| AC-24 | Limiter failover has clear policy | Redis/gateway failure test |
| AC-25 | Fairness and isolation for tenants/workloads | Noisy-neighbor test |
| AC-26 | Never claim capacity above dispatched load | Report audit |
| AC-27 | Rate limiter overhead included | Dependency latency/cost report |
| AC-28 | Headroom chosen by SLO, not max RPS | Capacity decision record |

Exact thresholds for each item must come from product requirements, NoSQL configuration, topology, and fault tolerance targets.

## 80. Load-Testing Runbook

### Phase 1 — Lock Down the Question and Scope

1. Decide whether you are measuring **capacity**, **overload behavior**, **burst tolerance**, **fairness**, or **recovery**.
2. Lock throughput, latency, error, freshness, and correctness SLOs.
3. Specify operation types/keys, read-write mix, payloads, and consistency.
4. Ensure test data can be reset without touching real users.
5. Record hardware/topology, versions, and autoscaling policies.
6. Map every layer containing limiters and retries.

### Phase 2 — Prepare the Experiment

7. Prepare datasets, indexes, tombstones, and skewed data.
8. Warm up if measuring warm steady state.
9. Verify the load generator has ample CPU/network/FDs.
10. Define open/closed arrival model and think time.
11. Configure max in-flight, queues, and timeouts/deadlines.
12. Verify tracking of `scheduled`, `dispatched`, and `generator rejected`.
13. Configure per-phase logs/metrics, p99 histograms, and stream lag.
14. Prepare rollback/stop triggers if errors or correctness cross thresholds.

### Phase 3 — Execute

15. Run baseline and verify generator rate.
16. Run steady load at expected level.
17. Run ramp to find the breaking point.
18. Run bursts by magnitude, duration, and key skew.
19. Run recovery long enough for backlogs to drain.
20. Run repeated bursts if real traffic has consecutive campaigns.
21. Run soak across background-work cycles.
22. Test limiter on/off or control policies in safe staging.
23. Test N-1/failover if resilience is required.

### Phase 4 — Reconcile Results

24. Compare offered/accepted/completed/failed RPS.
25. Verify the generator held its dispatch schedule.
26. Inspect p95/p99 by operation and phase.
27. Separate 429 business quotas, 503 overload, timeouts, and CAS conflicts.
28. Identify partition/hot-key bottlenecks instead of cluster averages alone.
29. Inspect cache hit/fallback, connection pools, and retry attempts.
30. Inspect CDC lag, consumer backlogs, and projection freshness.
31. Reconcile write effects, idempotency, and `UNKNOWN` states.
32. Compute time-to-recovery and SLO deviations.

### Phase 5 — Decide and Archive Report

33. Pick steady operating limits with headroom.
34. Pick burst capacity \(B\) and refill rate \(r\) backed by evidence.
35. Set concurrency/queue bounds and overload responses.
36. Set per-tenant/per-operation quotas where fairness is needed.
37. Adjust data models or query plans if hot partitions/indexes are the root cause.
38. Configure alerts for p99, backlogs, throttling, and freshness.
39. Document **which guarantees were verified and which limits remain untested**.
40. Re-run after major schema, index, driver, topology, or traffic-profile changes.

## Conclusion

**Steady load, burst load, and request rate limiting** are three sides of the same NoSQL benchmarking problem: **how do requests arrive, how many can the system admit and complete, and what happens when arrivals exceed serving capacity?** A single average throughput figure, a 500-thread loop, or a mean latency histogram cannot describe the system.

Start with a **meaningful workload**: operation types, data sizes, key/tenant distributions, read/write mix, consistency, and cache behavior. Separate **open-loop arrivals** from **closed-loop clients**; avoid coordinated omission and monitor the load generator itself. In every phase, measure **offered, dispatched, admitted, completed, rejected, p95/p99, queues/in-flight, per-partition saturation, retries, and CDC lag**. Pay special attention to **post-burst recovery time**, as backlogs can linger long after incoming traffic subsides.

Mechanisms like **token buckets, sliding windows, leaky-bucket shaping, concurrency limits, bounded queues, backpressure, and retry budgets** keep systems predictable under overload. Yet **rate limiting does not add capacity**, nor does it replace sound partition-key design, query paths, or idempotency. A trustworthy design rejects or defers per contract, preserves correctness across timeouts/failovers, proves admitted requests meet SLOs, and accounts openly for rejected requests.

The ultimate goal is not producing a towering RPS chart, but **knowing safe operating limits, shaping bursts to prevent collapse, and measuring the full path back to a healthy state**.
