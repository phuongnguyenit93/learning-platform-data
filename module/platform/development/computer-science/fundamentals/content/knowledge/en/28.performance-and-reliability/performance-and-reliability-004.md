# CPU, Memory, Storage, Network, and Shared Resource Bottlenecks

## 1. What is a performance bottleneck?

When a system is slow, the root cause does not necessarily lie in the function processing the most data. A single request may use **CPU**, allocate **memory**, read/write **storage**, communicate over the **network**, and wait on multiple **shared resources** such as locks, queues, connection pools, or databases. As soon as one component reaches its limit before the others, it can cap throughput or cause response times to surge.

A **performance bottleneck** is a resource limit, stage, or contention point currently constraining the system's performance goals under a **specific workload and configuration**. A bottleneck is not a fixed property of an application: when user count, data size, hardware configuration, or architecture changes, the bottleneck can shift to another component.

Examples:

- An image processor computing across millions of pixels: may be constrained by CPU capacity.
- A large-file analytics application continuously reading data from disk: may be waiting on storage.
- An API sending very large responses to users: may be constrained by network bandwidth.
- A service with 32 worker threads but only 4 database connections: may wait on the connection pool.
- A program with many threads updating one variable under a global lock: may wait on the lock even when CPU is underutilized.

An important distinction:

> **A heavily utilized resource is not necessarily the bottleneck; a bottleneck must be identified by that resource's impact on throughput, latency, or error rate under the load being evaluated.**

This topic connects computer science fundamentals directly: algorithmic complexity explains the amount of work; computer architecture and operating systems explain CPU, RAM, and I/O; computer networks explain communication latency; data structures, synchronization, and databases explain shared resources.

## 2. Quantities to distinguish

| Quantity | Meaning | Example | Interpretation notes |
| --- | --- | --- | --- |
| **Throughput** | Amount of work completed per unit of time | 150 requests/second | Must specify units and request type |
| **Latency** | Duration from start until the result of interest | Request takes 250 ms | Distinguish service time, wait time, and end-to-end latency |
| **Utilization** | Fraction of time or capacity a resource is used | CPU uses 85% of quota | High does not automatically mean faulty |
| **Saturation** | Sign that demand exceeds or nears serving capacity | Queue grows, many requests wait | Often a direct signal of a bottleneck |
| **Errors** | Failed or rejected work | Timeouts, 503, OOM | A system can keep latency low by dropping requests |
| **Concurrency** | Number of tasks in progress simultaneously | 200 open requests | Does not mean 200 requests running on CPU |

Track at least **throughput, latency, saturation, and errors** together. A system that increases throughput by using more resources can be completely healthy. Conversely, a system that returns errors immediately has very low latency yet poor service quality.

### 2.1. Mean and percentiles

For response times, looking only at the **mean** can mask slow requests. Common percentiles:

- **p50:** half of measurements are no greater than this value.
- **p95:** roughly 95% of measurements are no greater than this value.
- **p99:** roughly 99% of measurements are no greater than this value.

Illustrative example: most requests respond in 60 ms, yet 1% take 2 seconds. Mean latency may look relatively good while a portion of users regularly experience poor responsiveness. Read percentiles alongside sample count, time interval, and aggregation method; per-machine percentiles **cannot simply be averaged** to form a system-wide percentile.

### 2.2. Processing time vs. waiting time

A request taking 400 ms might need only 12 ms of CPU; the rest is waiting for databases, networks, locks, or queues. Optimizing those 12 ms of CPU may barely improve end-to-end latency. Therefore, before editing code, know whether requests are **doing work** or **waiting on something**.

## 3. Identifying CPU bottlenecks

### 3.1. When is CPU the limit?

Typically CPU-intensive tasks include data compression and decompression, encryption, image processing, video encoding, numerical computation, sorting, heavy parsing, and compute-heavy algorithms.

Signs worth investigating:

- Process or container-group CPU stays near its **allocated limit** as load grows.
- Run queues for CPU-bound tasks grow, and requests spend significant time waiting to be scheduled.
- Throughput plateaus even as concurrent requests increase.
- A *CPU profile* shows computation time concentrated in specific functions.
- For containers, **CPU throttling** rises when CPU quota is exceeded, even if physical host CPU still has idle capacity.

Watch the denominator carefully. A process saturating one core may be reported around **100% of one core**, whereas on a 16-core machine that is only about 6.25% of total capacity. Reporting conventions vary by tool and OS. Low total CPU can also hide **a single thread bottlenecked on one core**.

### 3.2. Finding causes in code

Suppose a program checks whether a value belongs to a list:

```python
def contains_id(ids: list[int], target: int) -> bool:
    return target in ids  # Linear search: O(n) in the worst case
```

If the operation is repeated many times over a large collection, consider a data structure with faster average lookup:

```python
ids_set = set(ids)  # Construction cost and extra memory

def contains_id(target: int) -> bool:
    return target in ids_set  # Average O(1), not guaranteed in all cases
```

Changing data structures can reduce operations, but only pays off if the ID set is queried often enough to amortize construction/update costs. This is where **algorithmic complexity** connects directly to CPU capacity and RAM usage.

Cause-based actions:

1. Use a profiler to find real *hotspots*, avoiding guesswork optimization.
2. Eliminate unnecessary operations: better algorithms, avoiding recomputation, batching, caching results with valid lifetimes.
3. Leverage parallelism when tasks can split independently and the runtime supports it. Check synchronization overhead, serialization, and core limits.
4. If CPU quota is genuinely the limit and code is already sound, consider scaling CPU or distributing load across replicas.

**Do not immediately jump to “high CPU is bad.”** Efficiently using CPU to complete high volume is normal. The issue arises when CPU capacity can no longer meet throughput, latency, or headroom goals.

## 4. Memory bottlenecks: insufficient capacity or inefficient memory access?

### 4.1. Distinct symptoms

**Memory capacity:** the *working set* does not fit in RAM, forcing pages to be fetched from storage, or causing the process/container to exceed limits and be killed. **Memory access efficiency:** the program may have enough RAM yet access data in patterns unfriendly to CPU caches, causing the CPU to stall waiting on memory.

Concepts that must be separated:

- **Heap / live objects:** memory for application objects; can grow due to unbounded caches or retained references (leaks).
- **RSS / resident memory:** physical memory mapped into the process; accounting can include shared pages and does not match heap size.
- **Page cache:** OS RAM used to buffer recently read/written file data, usually reclaimable when applications need RAM.
- **Swap and major page faults:** signs the system must fetch pages from storage, potentially causing severe latency spikes.
- **Garbage collection (GC):** automated allocation/reclamation in some languages; rising frequency or pause duration can slow requests.
- **Container/cgroup limits:** a process can be OOM-killed inside a container even while the host still has free RAM.

Thus, a command showing “95% RAM used” is insufficient to conclude RAM exhaustion. Inspect **available RAM, working set, page faults, swap, GC, and actual limits**.

### 4.2. Example: reading an entire file vs. streaming

```python
# Easily makes working set grow with entire file size
def count_errors(path: str) -> int:
    with open(path, encoding="utf-8") as stream:
        lines = stream.readlines()
    return sum("ERROR" in line for line in lines)
```

If the file is huge, the `lines` list and accompanying strings can consume massive memory:

```python
def count_errors(path: str) -> int:
    with open(path, encoding="utf-8") as stream:
        return sum("ERROR" in line for line in stream)
```

The second version streams line by line without holding the whole file in memory. However, if a single line is extremely long, memory for that line can still be large; and if the algorithm requires multiple passes or random access, the choice changes.

### 4.3. Diagnosis and remediation

| Observation | Possible cause | How to verify |
| --- | --- | --- |
| Process memory climbs steadily across identical load cycles | Leak or unbounded cache | Heap snapshot, allocation profile, post-GC tracking |
| Latency spikes when GC runs | Allocation pressure or GC config | GC logs, pause time, allocation rate |
| Swap/major page faults rise alongside latency | Working set exceeds available RAM | VM metrics, I/O, fault counters |
| Container receives OOM kill | Exceeded memory limit | Cgroup/container events, peak memory |
| CPU stalls waiting on memory | Cache misses, scattered data access | CPU hardware counters, suitable profiler |

Remedies include reducing data copies, streaming/chunking, bounding caches, picking memory-efficient data structures, bounded batching, pagination, fixing leaks, and adding RAM when evidence confirms genuine need. Adding RAM will not fix code that retains objects indefinitely; it only delays the failure.

## 5. Storage bottlenecks: IOPS, throughput, and latency

Storage includes HDDs, SSDs, block devices, filesystems, and network storage. Three core quantities:

- **IOPS:** number of I/O read/write operations completed per second.
- **Throughput:** bytes read/written per second, e.g., MB/s.
- **I/O latency:** time to complete an operation, potentially including queueing and device handling.

**Many small random** accesses are heavily affected by IOPS and latency. **Large sequential file** accesses are typically sensitive to read/write bandwidth. Numbers depend on request size, I/O queue depth, device type, caches, and read/write ratio.

### 5.1. Example of a poor access pattern

A program writes one record at a time and forces device synchronization after every single record:

```python
import os

def write_records(path: str, records: list[bytes]) -> None:
    with open(path, "ab") as output:
        for record in records:
            output.write(record)
            output.flush()
            os.fsync(output.fileno())
```

This illustrates the **cost of durability**: every `fsync` can introduce an extra storage wait. In applications with different data-guarantee requirements, batching writes and syncing less frequently can boost throughput while **changing the risk of data loss on crash**. Never remove `fsync` just for higher throughput without understanding the durability contract.

Databases suffer similarly when a single request runs hundreds of tiny queries (e.g., **N+1 queries**), scans tables without indexes, or waits on transaction log flushes to disk.

### 5.2. Signals and options

Observations should combine I/O wait time, read/write latency, pending operations, completion rate, cache hit rate, and slow queries. On Linux, `iostat`, `pidstat`, `vmstat`, and database diagnostics can help; metric names and calculations vary by system version.

Reasonable intervention order:

1. Identify what data is being read/written and whether every operation is truly needed.
2. Eliminate redundant I/O, redundant queries, full scans, and unnecessary synchronous flushes.
3. Consider indexes, batching, buffering/caching, and access layout while evaluating consistency and durability trade-offs.
4. Scale I/O parallelism or device capacity once physical saturation is confirmed.

**High CPU iowait** can signal the need to investigate I/O, yet it does not directly measure all application I/O latency nor pinpoint which device is bottlenecking.

## 6. Network bottlenecks: latency, bandwidth, and round trips

For distributed services, networks can limit performance in three distinct ways:

1. **Bandwidth:** total bytes per second passing over a link or connection.
2. **Latency and RTT:** waiting time for one network round trip, critical for protocols with sequential request-response exchanges.
3. **Packet loss, retransmissions, connection congestion:** lowers effective throughput and elongates tail latency.

Keep units consistent: **Mb/s** is megabits/second, while **MB/s** is megabytes/second. Using decimal units, 80 Mb/s equals roughly 10 MB/s **before protocol overhead**.

### 6.1. Many network round trips can be slow even with tiny payloads

Suppose an application sequentially calls five services, waiting for each to finish before calling the next. If each hop adds 30 ms of average network latency, the network portion alone sums to roughly 150 ms (ignoring processing and other variance).

```text
Client -> API -> Service A -> Service B -> Service C -> Database
                     wait         wait         wait
```

Depending on data dependencies, latency can be reduced by **batching requests**, avoiding N+1 patterns across the network, reusing connections, or **parallelizing** independent calls. However, parallelizing many calls at once increases connection counts, downstream load, and risk of saturating shared resources.

### 6.2. Signals to measure

| Signal | Investigation direction |
| --- | --- |
| Ingress/egress bandwidth near real limit | Response size, compression, caching, link capacity, egress |
| Significant time waiting on RPC | RTT, round-trip count, DNS, TLS, receiver service time |
| Rising retransmissions/packet loss | Network quality, path congestion, TCP config, hardware faults |
| High p99 despite steady p50 | Downstream latency, queue congestion, new connections, packet loss |
| Many pending or timed-out connections | Connection limits, port exhaustion, pools, firewalls, retry storms |

Do not rely solely on “fast ping”: real request latency also includes connection setup, TLS, serialization, round trips, server-side processing, and multi-tier queues.

### 6.3. Bandwidth × delay

For a data stream, the **bandwidth-delay product** (BDP) approximates how much data can be in flight to utilize full bandwidth:

```text
BDP (bytes) = bandwidth (bytes/second) × RTT (seconds)
```

For example, a 100 MB/s link with a 0.1-second RTT has a BDP around 10 MB. If a sending mechanism does not allow enough data in flight, throughput can stay below link capacity despite unused bandwidth. TCP flow/congestion control, window sizes, packet loss, and network conditions govern actual performance; do not treat BDP as a config value to apply mechanically.

## 7. Shared resource bottlenecks: locks, pools, queues, and global limits

**Shared resources** arise when multiple tasks require a resource with finite capacity or sequential access. Examples:

- A `mutex` lock protecting shared memory state.
- A database connection pool with a fixed number of connections.
- A thread pool or worker pool with a maximum concurrent task count.
- A queue or broker with finite consumption throughput.
- Global counters, file locks, service ports, rate limits, or a shared downstream service.
- Queries and transactions waiting on **row locks** in a database.

An application can be slow despite idle CPU because threads are **blocked** waiting on one of these resources.

### 7.1. Example: holding a lock too long creates a queue

```python
from threading import Lock
import time

lock = Lock()
counter = 0

def update_counter_bad():
    global counter
    with lock:
        time.sleep(0.1)  # Simulates waiting on external work
        counter += 1
```

The function holds the lock for roughly 100 ms per call, preventing other threads from updating `counter` concurrently. If all work needs this lock, theoretical throughput past the lock is only around 10 ops/second **when 100 ms is actual lock hold time and overhead is ignored**.

An improvement moves work independent of shared state outside the critical section:

```python
def update_counter_better():
    global counter
    time.sleep(0.1)  # No need to hold the lock while waiting
    with lock:
        counter += 1
```

Both examples only illustrate lock scope; in real code you must ensure external work does not depend on protected state and preserves consistency. Splitting locks carelessly on complex updates can introduce race conditions.

### 7.2. A larger connection pool is not always better

Suppose a pool has **10 connections** and each request holds a connection for **100 ms on average**. If every request needs a connection for that entire duration, the ideal pool throughput cap is roughly:

```text
10 connections / 0.1 seconds per connection ≈ 100 ops/second
```

This is a capacity estimate in a simple model, **not a guarantee of 100 requests/second**. Overhead, hold-time variance, and database server limits also apply. Raising the pool from 10 to 50 when the DB server only handles 15 concurrent queries cleanly can overload the DB, lengthen connection hold times, and fail to boost throughput.

For pools, measure **pool size, active connections, waiting requests, connection acquisition wait time, connection hold time**, and downstream server health.

### 7.3. Queues and consequences of rising concurrency

If tasks arrive faster than processing capacity over an extended period, **queues grow**, leading to:

- Rising latency, especially at high percentiles.
- Growing memory consumption for queued work.
- Timeouts and retries adding even more load.
- Stale work becoming useless by the time it executes.

Solutions include speeding up consumption, shortening resource hold times, safe bounded parallelism, **bounded queues**, timeouts, backpressure, and controlled load shedding. Never use unbounded queues to “keep every request” when the system cannot keep up.

## 8. Modeling bottlenecks mathematically

Simple models help test hypotheses, provided they are paired with explicit assumptions and real measurements.

### 8.1. Stage capacities

A processing pipeline traverses multiple stages; sustainable throughput cannot exceed the capacity of the lowest-capacity mandatory stage. Illustrative example of an API requiring CPU, network, and database per request:

| Resource | Assumption | Approximate ideal capacity |
| --- | --- | ---: |
| CPU | 4 allocated cores; 10 ms CPU/request | 400 requests/s |
| Outbound network | 20 MB/s usable; 200 KB/request sent | 100 requests/s |
| DB connections | 12-connection pool; 100 ms average hold/request | 120 requests/s |

Units assume **decimal MB/KB** (1 MB = 1,000 KB), identical demand per request, sufficient parallelism to utilize capacity, and zero overhead or other limits.

In this model, **the network is the first limit** at roughly 100 requests/s. Adding CPU cores will not raise the pipeline's ideal capacity. If payload shrinks to 50 KB/request, ideal network capacity climbs to about 400 requests/s; then the DB pool becomes the limit around 120 requests/s. **Fixing the first bottleneck often exposes the second bottleneck.**

In real systems, resources interact: heavier load slows queries, lengthening connection holds; cache misses increase I/O; retries amplify request volume. Therefore, the calculation above is only an **initial estimate** requiring verification under test runs.

### 8.2. Little's Law

For a system in steady state over an appropriate observation interval, **Little's Law** describes the relation:

```text
L = λ × W

L: average number of jobs in the system
λ: average arrival/completion rate (jobs/second) in steady state
W: average time a job spends in the system (seconds)
```

Example: a system completes an average of 50 requests/s and each request stays in the system 0.2 seconds on average, so roughly `L = 50 × 0.2 = 10` requests are in progress at an average instant.

When observing a specific queue, compute **L and W for that same queue boundary**—never multiply system-wide request rates by wait time from a single pool. The formula does not explain why congestion occurs; it helps verify metric consistency and size concurrency needs.

### 8.3. Why wait times surge near saturation

In an idealized **M/M/1** queueing model: Poisson arrivals, exponentially distributed service times, one server, and stable load with arrival rate `λ < μ`. Average time in the system (service plus wait) is:

```text
W = 1 / (μ - λ)

μ: service rate (requests/second)
λ: arrival rate (requests/second)
```

If `μ = 100` requests/s:

| Arrival rate `λ` | Load level `ρ = λ/μ` | Average time `W` |
| ---: | ---: | ---: |
| 50 requests/s | 50% | 20 ms |
| 80 requests/s | 80% | 50 ms |
| 90 requests/s | 90% | 100 ms |
| 95 requests/s | 95% | 200 ms |

While average service time with zero queueing is 10 ms, total latency climbs sharply as capacity nears saturation. This is an **illustrative model**, not a formula to apply verbatim to every CPU, DB pool, or protocol. Real systems commonly have multiple servers, non-Poisson/non-exponential distributions, bounded queues, and heterogeneous requests.

### 8.4. Speedup limits via Amdahl's Law

If only part of a program can be sped up, total benefit is bounded by the remaining portion. Amdahl's Law:

```text
S = 1 / ((1 - p) + p/s)

p: fraction of pre-optimization time in the sped-up portion
s: speedup factor of that portion
S: overall program speedup factor
```

For example, a job takes 100 ms, of which **20 ms** is optimizable computation. Even making that computation infinitely fast leaves at least 80 ms, capping ideal overall speedup at `100/80 = 1.25x`. If the other 80 ms is lock or I/O waiting, CPU optimization is unlikely to make a major difference. When applying it, measure time shares accurately without double-counting concurrent intervals.

## 9. Evidence-based bottleneck investigation workflow

### Step 1 — Describe the symptom and goal

Example: “At 250 requests/s over 15 minutes, p95 exceeds 500 ms and timeouts rise; target is p95 under 250 ms with errors below 0.1%.” Agree on request types, input load, measurement duration, and environment. Numbers are illustrative; real thresholds must derive from service requirements.

**Do not start by assuming** “CPU must be the issue” just because the machine runs hot.

### Step 2 — Reproduce realistic load

Test load should mimic endpoint ratios, payload sizes, read/write mix, cache warmth, concurrency ratios, and representative data. Run long enough to observe memory or queue growth. Also monitor the **load generator**: if the load-testing client hits CPU or network limits, results may reflect client bottlenecks.

Distinguish:

- **Open-loop load:** issues requests at a predetermined arrival rate, suitable for seeing how the system behaves when demand exceeds capacity.
- **Closed-loop load:** each virtual user sends a new request only after the previous finishes, often throttling arrival rate automatically when the server slows; interpret carefully.

If the load-test model is undocumented, comparing two measurements easily misleads.

### Step 3 — Collect metrics across layers

| Layer | Priority metrics | Common tools/methods |
| --- | --- | --- |
| End-to-end | RPS, p50/p95/p99, error rate, timeouts | API/load-test metrics |
| CPU | Per-core usage, quota, throttling, run queue, hotspots | Profiler, OS/container metrics |
| Memory | Working set, heap/RSS, GC, major faults, OOM | Heap profiler, GC logs, OS metrics |
| Storage | IOPS, MB/s, I/O latency, queue, slow queries | I/O metrics, DB diagnostics |
| Network | RTT, throughput, retransmissions, pending connections | Network telemetry, tracing |
| Shared | Wait time/queue length of locks, pools, workers, DB | Thread dumps, pool metrics, tracing |

**Distributed tracing** helps reveal which step consumes time and where requests wait on other services. Yet a long span alone does not prove CPU or network: it could be queueing or receiver service time. Link traces to component-level metrics.

### Step 4 — Form testable hypotheses

Examples:

- “p95 increased because DB connection acquisition waits exceed 200 ms; if connection hold time decreases or DB capacity increases, wait time must drop.”
- “One core's CPU hits its ceiling while other cores sit idle; if we remove the sequential hotspot, throughput will rise.”
- “Response size exceeds egress bandwidth; if we shrink payloads at the same RPS, transfer time and network saturation will drop.”

A useful hypothesis predicts **which metrics will change** after an intervention.

### Step 5 — Change one group of causes and re-measure

Compare before/after at the same load, data, and environment conditions; measure both latency **and** error rate. For instance, adding a cache may lower DB time yet increase RAM usage, stale-data risk, or expiration bursts. Evaluate side effects instead of cherry-picking the prettiest metric.

### Step 6 — Check the new bottleneck

Once one limit is lifted, requests quickly reach the next limit. Repeat measurement toward real targets rather than assuming the first optimization suffices.

## 10. Illustration: investigating a slow API

Suppose an ordering service has these components:

```mermaid
flowchart LR
    C[Client] --> A[API]
    A --> P[Connection pool]
    P --> D[(Database)]
    A --> R[Network response]
```

During a load test, **hypothetical** metrics are recorded:

| Metric | At 80 requests/s | At 150 requests/s |
| --- | ---: | ---: |
| Application CPU | 35% quota | 48% quota |
| Application RAM | 1.1 GB | 1.2 GB |
| DB pool in use | 8/10 | 10/10 |
| Pool wait p95 | 15 ms | 420 ms |
| API p95 | 140 ms | 710 ms |
| Timeouts | 0.0% | 2.5% |

From these figures, **pool/DB is the area to investigate first**, since pool wait jumps sharply as the pool saturates, while app CPU and RAM have not hit limits. Do not jump to “just increase the pool size”: measure **connection hold time** and DB status to distinguish:

1. Connections are held too long because code opens a transaction and then performs unrelated work.
2. DB queries are slow due to missing indexes, row locks, or I/O.
3. The pool is simply sized too small for DB capacity and concurrency needs.

Suppose tracing shows code holds a DB connection while calling an external service. Moving that call outside the connection hold scope (while honoring transactional contracts) can cut connection hold time. Then re-run load and verify whether p95 pool wait, API p95, and timeouts drop without increasing data errors.

If the DB begins hitting CPU limits once pool wait falls, **the bottleneck has shifted**. Then analyze queries and DB configuration rather than continuing to enlarge the pool.

## 11. Performance is tightly coupled to reliability

Bottlenecks do more than slow systems down: as waits grow, requests time out, clients retry, work accumulates, RAM runs out, and cascading failures emerge.

```mermaid
flowchart TD
    A[Incoming load rises] --> B[Resource saturates]
    B --> C[Queues and latency grow]
    C --> D[Timeouts and retries]
    D --> E[Extra load from retries]
    E --> B
```

Common stabilization measures:

- **Budgeted timeouts:** bound waiting per end-to-end deadline rather than letting every tier wait independently for too long.
- **Bounded retries, backoff, and jitter:** retry only when sensible, avoiding synchronized load surges. Especially consider **idempotency** to prevent duplicate transactions.
- **Backpressure and bounded queues:** signal callers to slow down or reject early when unable to serve.
- **Concurrency limits:** protect DBs, pools, and dependencies from excessive parallel work.
- **Load shedding:** proactively drop/reject low-priority load during overload to protect remaining traffic.
- **Circuit breakers:** temporarily pause calls to failing dependencies per policy and probe recovery cautiously.
- **Redundancy and load distribution:** add replicas when work can be distributed; still check shared backend limits.

Avoid overusing caching, retries, or extra workers to mask an under-provisioned component. For example, raising concurrency when the DB is already saturated makes more requests wait concurrently and worsens p99.

### 11.1. Metrics for capacity management

Beyond peak load, inspect sustained load duration, headroom when one replica fails, scaling speed, and differences between normal traffic and sudden spikes. A system may handle 500 requests/s for 10 seconds yet fail to sustain it for 30 minutes due to rising RAM or undrained queues.

A service target should combine **successful request volume**, percentile latency, errors, and load conditions, because any isolated metric creates perverse optimization incentives.

## 12. Common misconceptions

| Hasty claim | Why it is insufficient | Verification question |
| --- | --- | --- |
| “CPU is at 90%, so we must be CPU-bound.” | High CPU may be useful work; pool/DB might still cap throughput | Does throughput plateau as load grows? What do run queue and profile show? |
| “RAM is nearly full, so we must add RAM.” | Page cache is reclaimable memory; could also be a leak | What are working set, swap, major faults, OOM, and heap trends? |
| “SSD has high advertised speed, so disk cannot bottleneck.” | Random small I/O IOPS/latency differs from sequential bandwidth | What are I/O size, queue depth, and actual latency? |
| “Ping is low, so network has no issues.” | RPCs involve multiple round trips, TLS, retransmits, and server time | What do RTT, retransmits, payload size, and tracing show? |
| “Adding threads definitely speeds things up.” | Threads may block on locks, pools, or increase context switches | Do blocked time and queue wait rise or fall? |
| “Adding DB connections fixes everything.” | DB can overload as concurrency increases | Do DB CPU/I/O, lock waits, and query times improve? |
| “Adding a cache is always optimal.” | Caches use RAM, require invalidation, and can trigger stampedes | What are hit rate, staleness, miss cost, and peak memory? |
| “Lower mean latency means success.” | Errors may increase or p99 may worsen | What are p95/p99 and success rate at the same load? |

## 13. Self-check exercises

**Question 1.** CPU uses only 25% of quota, yet API p99 surges with 100 concurrent requests. A 5-connection DB pool stays full and pool wait p99 exceeds 1 second. What should you investigate first?

**Hint:** Pool wait points and DB state. Measure connection hold times, slow queries/transactions, lock waits, and DB capacity. Low app CPU does not rule out resource-wait bottlenecks.

**Question 2.** A log-processing program uses 3 GB of RAM to hold a 2 GB file just to count lines matching a keyword. Is there a way to reduce RAM?

**Hint:** Stream the file line by line and accumulate a counter instead of building a list of all lines. Check trade-offs if multiple passes or random access are needed.

**Question 3.** From the capacity example in Section 8.1, if response payload drops from 200 KB to 50 KB while the DB pool stays unchanged, what is the new ideal system capacity?

**Solution:** The model bottleneck shifts to the DB pool, around `min(400, 400, 120) = 120` requests/s. This is an estimated ceiling, not guaranteed production throughput.

**Question 4.** Why can raising thread count from 20 to 200 increase p99?

**Hint:** More requests contend on pools/locks, context-switch overhead and memory pressure climb; if downstream has no extra capacity, more work merely queues up.

**Question 5.** In an M/M/1 model with `μ = 100` requests/s, if `λ` increases from 80 to 95 requests/s, how does average time in the system change?

**Solution:** From `1/(100-80) = 0.05` seconds to `1/(100-95) = 0.2` seconds—a **4x** increase. This result relies on the very specific assumptions of M/M/1.

**Question 6.** A change reduces p50 from 100 ms to 60 ms, yet timeouts jump from 0.1% to 3%. Can this be called an overall improvement?

**Hint:** Not yet. You must inspect success rate, p95/p99, load, user impact, and reliability goals. Some requests may be rejected earlier, making surviving successful requests appear faster.

## 14. Key takeaways and application

Bottlenecks can stem from **CPU** (excess computation or core limits), **memory** (working set, allocation, GC, paging), **storage** (IOPS, bandwidth, latency), **network** (RTT, payload, packet loss, round trips), or **shared resources** (locks, pools, queues, DB). Bottleneck sources frequently interact.

When a system is slow, work from **observable symptoms and measurable goals**, inspect whether tasks are executing or waiting, locate saturation points, validate hypotheses with data, apply controlled changes, and re-measure at the same load. Do not search for one “fastest configuration” for all situations: **bottlenecks always tie to specific workloads, environments, and targets**, and a reliable system must control latency, throughput, and overload behavior alike.
