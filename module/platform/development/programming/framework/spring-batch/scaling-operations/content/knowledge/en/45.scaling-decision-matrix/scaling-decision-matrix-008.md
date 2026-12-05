# Choosing by CPU or IO: Decision Matrix for Scaling Spring Batch at the True Bottleneck

## 1. The Problem: Adding Workers Yet the Job Gets No Faster

A Spring Batch job reads 20 million records, normalizes the data, and writes to PostgreSQL. The initial single-threaded version takes 90 minutes. The deployment team raises `TaskExecutor` to 16 threads and adds 8 worker pods; the job still takes 85–95 minutes, while `HikariCP pending`, database lock waits, and rollback counts spike. In another job, 8 threads cut runtime from 120 minutes down to 20 minutes because JSON/regex processing is genuinely CPU-intensive and every partition is independent.

These two opposite outcomes stem from the same principle: **scale along the resource actually constraining throughput**, not according to record volume or how many threads you feel like allocating. A **CPU-bound** workload needs more CPU, algorithmic optimization, or distributed compute; an **I/O-bound** workload can benefit from concurrency to hide wait latency, yet stops accelerating once it hits database, network, broker, API, or storage limits.

This lesson belongs to the **Scaling Decision Matrix** chapter in the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is scaling Spring Batch for high-volume workloads via **multi-threaded steps, parallel steps, partitioning, and distributed processing**, while measuring bottlenecks, preserving **thread safety, retry/restart**, and choosing architectures fitted to real resources. Thus, the question "choose by CPU or IO?" is the **starting point for architectural and operational decisions**, not a rigid formula saying "for CPU use X, for I/O use Y."

### After This Lesson, You Will Be Able To

1. Distinguish **CPU-bound, I/O-bound, and mixed workloads** as well as resource-contention bottlenecks.
2. Measure **actual CPU time**, wait time, useful throughput, CPU throttling, JDBC connection acquisition, database locks, broker queues, and network latency.
3. Apply Amdahl's Law, Little's Law, and the **service demand / bottleneck throughput** model to forecast concurrency limits.
4. Make conditional choices among **single-threaded chunk**, **multi-threaded step**, **parallel flows**, **local partitioning**, **remote partitioning**, and **remote chunking**.
5. Estimate thread counts, worker pods, chunk sizes, connection pools, and in-flight requests as **hypotheses to benchmark**, rather than relying on "magic numbers."
6. Design Java Spring Batch 5.2 configurations with proper transactions, reader/writer scopes, partition ownership, and restart behavior.
7. Benchmark, monitor, decide when to scale up or down, and handle overload without losing or duplicating data.

> **Reference scope:** Spring Batch **5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+, Micrometer, JDBC/PostgreSQL, and Spring Integration when using remote workers. All CPU/IO figures, timings, and throughputs in this lesson are **illustrative models and examples**, not measurements from your environment. Verify API, driver, and framework compatibility against your project's actual version.

## 2. What Are CPU-Bound and I/O-Bound in a Batch Step?

### 2.1. CPU-Bound

A workload is **CPU-bound** when processing speed is primarily limited by **CPU compute capacity**, such that increasing parallelism (within resource bounds) raises CPU utilization and increases throughput, at least until cores saturate.

Examples:

- Parsing/normalizing complex XML/JSON at high volume once input is cached or local.
- Running regexes, multi-rule validation, object-graph mapping, encryption, or compression.
- Computing aggregates or pure-CPU numerical algorithms where input is already read fast enough.
- Processing each item independently without long waits on remote DBs or APIs.

Signals:

- `process CPU utilization` approaches CPU quota/capacity **and** CPU time per item is substantial.
- Most sampled stacks consume CPU inside `ItemProcessor` or codecs.
- Adding threads below available core count increases useful throughput; beyond that, gains taper off due to contention/GC.
- JDBC acquisition/SQL/network wait is small compared to compute time; downstream is not saturated.

**High CPU utilization alone does not prove the processor is the bottleneck.** CPU can also be busy with GC, serialization, broker clients, busy-spinning, or metrics overhead. You must isolate **useful CPU** and real service demand.

### 2.2. I/O-Bound

A workload is **I/O-bound** when workers spend most of their time **waiting on reads/writes or external resources**:

- JDBC reads/writes, waiting for connections from HikariCP, lock waits, WAL/fsync.
- External HTTP/gRPC calls with high p95/p99 latency and rate limits.
- Reading S3/object storage, NFS, or filesystems with bounded latency/throughput.
- Publishing/consuming messages on JMS/RabbitMQ/Kafka, waiting for replies/correlation.
- Waiting on network RTT or another I/O-orchestrating thread pool executor.

Signals:

- Process CPU is low/unsaturated while per-item `wall-clock` duration is large.
- Threads are frequently `WAITING`/`TIMED_WAITING`/blocked in JDBC, sockets, locks, or pools.
- In-flight requests grow and pending connections/queue waits rise.
- Initial concurrency can help mask latency, but past a threshold **latency, retries, and backlogs** all climb together.

**I/O-bound does not mean "keep adding threads indefinitely."** When the bottleneck is DB locks, IOPS, or API quotas, adding concurrency typically **lengthens queues** without increasing capacity.

### 2.3. Mixed Workload

A single Batch Step can chain CPU and I/O sequentially:

```text
Read JDBC 20ms
  → Deserialize/validate 8ms CPU
  → Enrich external API 70ms wait
  → Map/filter 12ms CPU
  → JDBC write + commit 25ms
```

In this hypothetical example, each item takes **20ms CPU** and **115ms I/O/wall wait** when executed sequentially. You may need multiple in-flight requests to keep the CPU busy, **provided** the API and DB have sufficient capacity. In another scenario with 100ms processor CPU and 10ms I/O, CPU-focused scaling makes more sense.

Furthermore, bottlenecks **shift** depending on:

- Worker and thread counts.
- Item and chunk size distributions.
- Cache hit/miss rates, query plans, and input skew.
- Times when other services share the same DB/API.
- Broker replication, storage load, and GC pressure.

Therefore, CPU/IO classification must be tied to a **specific measurement window**, repeated, and revisited after tuning.

### 2.4. Latency Differs from Throughput

- **Latency/item**: time from when an item is received until processing finishes (boundaries must be defined).
- **Throughput**: number of items/chunks/logical operations processed per second.
- **Useful throughput**: **correct, uniquely committed logical operations** on the business side, excluding retries, redeliveries, and restart replays.
- **Makespan/job duration**: duration of the entire `JobInstance` from scheduler admission to business completion; this can include a long tail wait caused by one hot partition.

A configuration that boosts throughput at the expense of spiking p99 latency for other workloads or breaking restartability is rarely a good trade.

## 3. Don't Just Look at CPU%: Measuring to Classify Correctly

### 3.1. Splitting Time at Boundaries

```mermaid
flowchart LR
    R["ItemReader / fetch"] --> P["ItemProcessor"]
    P --> W["ItemWriter + transaction commit"]
    R --- M1["DB/file/network wait"]
    P --- M2["CPU + API wait"]
    W --- M3["DB acquire + SQL + lock + WAL"]
    R --> C["Chunk checkpoint / JobRepository"]
    C --> Q["Next chunk / dispatch"]
```

Measure **elapsed time at each boundary**, including internal queue and acquire waits. Timing `ItemWriter.write()` alone does not automatically include subsequent DB commit or metadata transaction time. Timing `ItemProcessor.process()` alone can lump HTTP waits and CPU math together; break it down further before making scaling decisions.

### 3.2. A Quick Classification Table

| Signal | Likely CPU-bound | Likely I/O-bound | Needs further investigation |
| --- | --- | --- | --- |
| Worker CPU vs. quota | High | Low/medium | GC or CPU throttling can mimic saturation |
| CPU time / wall time in handler | High | Low | If processor calls HTTP, large wall time is not CPU |
| `RUNNABLE` threads | Many actively burning CPU | May be few | `RUNNABLE` can include blocking native syscalls depending on JVM/OS |
| Hikari pending/acquire p95 | Low | May be high | Pool too small or slow DB/locks |
| DB lock wait / IO latency | Low | May be high | Hot keys, connection pressure, slow queries |
| Executor queue age | Can rise when cores are full | Can rise when workers block | Distinguish dispatcher vs. workers |
| Broker ready/unacked/reply pending | Low if no broker used | May be high | Request and reply paths can bottleneck differently |
| Scaling threads 1→2→4→8 | Scales up to core count | Scales up to downstream capacity | Measure both throughput and p99/errors |
| GC pauses / allocation | May rise from CPU mapping | May rise from large buffers | Extra threads add heap pressure |
| Useful commits/s | Rises with extra CPU if DB has headroom | Rises up to DB/API capacity | Count deduplicated commits accurately |

**Never conclude "low CPU → I/O bottleneck needing more threads"** if the workload is waiting on a scheduler, throttled by deliberate backpressure, serialized by partition ordering, or starved because `JobRepository` is not dispatching work.

### 3.3. Distinguishing Queue Wait from Service Time

Let:

\[
T_{\mathrm{response}} =
T_{\mathrm{admission}}+
T_{\mathrm{queue}}+
T_{\mathrm{service}}+
T_{\mathrm{accounting}}
\]

- `Admission`: before the producer, executor, or broker accepts the work.
- `Queue`: waiting to be picked up; may sit in executor queues, broker ready queues, or prefetch buffers.
- `Service`: worker executing CPU/I/O and completing the transaction/business effect.
- `Accounting`: manager receiving the response and persisting metadata/acks/replies.

A job that is slow due to `queue wait` **does not mean** `ItemProcessor` itself is slow. Measure submit-to-start separately from start-to-commit; across multi-hop middleware, add correlation and spans per queue.

### 3.4. Container CPU Differs from Host CPU

In Kubernetes:

- `CPU usage cores` might read 1 core when the pod's quota is only 1 core; host-level `cpu%` can still look low.
- `CFS throttling` stalls threads waiting for CPU quota even while the host node has idle capacity.
- `requests/limits`, node contention, and autoscaling each alter throughput.
- A container with a 2-vCPU quota should never spawn 32 CPU-bound workers expecting a 16x speedup.

Measure **process CPU**, **container CPU quota/throttled time**, JVM `availableProcessors` under container limits, host contention, and GC. **Never infer available CPU cores from Java thread counts.**

## 4. Useful Formulas, Though There Are No "Magic Numbers"

### 4.1. CPU Parallelism Bounded by Cores

For an algorithm with sequential fraction `s` and `N` workers, Amdahl's Law gives an ideal ceiling:

\[
S(N)\leq \frac{1}{s+\frac{1-s}{N}}
\]

For example, with `s=0.15`, even at `N=16`:

\[
S(16)\leq \frac{1}{0.15+0.85/16}\approx 4.92
\]

This is an **upper bound** in a simplified model, before subtracting serialization, memory bandwidth, synchronization, coordination, DB, broker, GC, and queueing costs. In Spring Batch, the sequential portion may be a single-threaded reader/manager, a shared writer lock, metadata updates, one hot partition, or a final aggregation.

### 4.2. Little's Law for Work in Progress

In steady state over the same population:

\[
L=\lambda W
\]

`L` is the average number of requests/items inside the system, `λ` is completion throughput, and `W` is average residence time. For example, API p95 alone is not enough for Little's Law; you need **mean** latency and near-steady state.

If each remote request averages 200 ms and you want to sustain 100 requests/s, average in-flight requests are roughly **20**. That does not mean "20 mandatory threads": workers may use async/concurrent I/O or batching, and the API might cap you at 30 requests/s anyway.

### 4.3. The Formula `threads ~ cores × (1 + wait/compute)`

A heuristic for blocking I/O tasks:

\[
N_{\mathrm{threads}}\approx
N_{\mathrm{CPU}}\left(1+\frac{T_{\mathrm{wait}}}{T_{\mathrm{compute}}}\right)
\]

For example, 4 cores with 10 ms CPU and 40 ms wait per task yields an estimate of **20 threads** to hide wait time—**provided** tasks are independent, downstream handles that concurrency, and the bottleneck has not shifted.

However, this formula **cannot be applied blindly** when:

- The JDBC pool allows only 8 connections or the API quota is 10 req/s.
- DB row locks cause wait time to climb with concurrency.
- Chunk transactions hold DB connections across long API calls.
- Work carries exclusive ordering or partition ownership constraints.
- Heap, memory bandwidth, or broker in-flight limits are already maxed.
- Part of the work uses asynchronous/nonblocking I/O rather than pinning one thread per request.

Heuristics are merely a **starting point for a load-test matrix**, constrained by resource budgets.

### 4.4. Useful Rate Is Capped by the Slowest Stage

A sequential pipeline with stage capacities:

```text
Reader source        18,000 items/s
CPU processor        12,000 items/s
JDBC writer           5,000 items/s
Broker/reply          9,000 items/s
```

When every stage processes the same population, maximum steady-state throughput is roughly:

\[
\mu_{\mathrm{pipeline}}\leq
\min(\mu_{\mathrm{reader}},\mu_{\mathrm{CPU}},
\mu_{\mathrm{writer}},\mu_{\mathrm{broker}})
\]

Here the 5,000 items/s writer is the cap. Scaling CPU workers from 12,000 to 24,000 items/s will **not** push the pipeline to 24,000; backlogs and DB contention will simply grow.

This illustrates **bottleneck shift**: after optimizing the writer to 10,000 items/s, the 9,000 items/s broker becomes the next ceiling.

### 4.5. "Utilization Near 100%" Is the Queueing Danger Zone

Near saturation, small fluctuations in arrival or service times trigger **sharp spikes in queueing latency**, especially in tail distributions and shared locks.

For I/O, never tune so `Hikari active=max` or broker workers sit at 100% indefinitely with zero headroom. Locate the **knee point**: where adding concurrency starts yielding negligible useful throughput while p95/p99 latency, retries, and resource usage climb rapidly.

## 5. Workload Modeling: One Job Can Shift Bottlenecks Across Phases

A typical job:

```mermaid
flowchart LR
    A["Read 4M rows DB"] --> B["Normalize/validate CPU"]
    B --> C["HTTP enrichment I/O"]
    C --> D["Write DB / commit"]
    D --> E["Reconcile and publish"]
```

If a single Step handles everything, wall-clock runtime is a mix of CPU and I/O. There are three approaches:

1. **Keep one chunk Step and tune bounded concurrency** when correctness and checkpoints permit.
2. **Split into phased Steps** (staging → enrich → commit) to size resources per phase, accounting for intermediate storage latency and restart mechanics.
3. **Partition by data range** so each worker reads and writes its own slice, then scale pods when data sources and ownership allow.

There is no universal "best" option; weigh **the true bottleneck, task independence, intermediate data, DB connection count, latency targets, and restartability**.

## 6. Selection Matrix: CPU, I/O, and Architectural Constraints

This table is an **initial screening matrix**, not an automated rulebook:

| Workload pattern and constraints | Try first | Try at larger scale | Critical conditions |
| --- | --- | --- | --- |
| Small input, light processing, relaxed SLA | **Single-threaded chunk step** | Tune reader/writer/chunk size | Simple, crystal-clear restarts |
| CPU-heavy, independent items, single JVM has spare cores | **Multi-threaded step** or local partitioning | Remote partitioning | Thread-safe reader/writer; sufficient CPU quota and heap |
| CPU-heavy, needs multiple nodes, splittable into ranges/files | **Remote partitioning** | Scale workers with partitions | Stable partition plan, idempotent business writer |
| CPU-heavy processor, centralized reader, workers cannot read input | **Remote chunking** where appropriate | Worker consumers via broker | Manager read rate and request/reply overhead do not bottleneck |
| Multiple functionally independent Steps | **Parallel flows/steps** | Remote-execute individual steps if truly needed | Zero data dependency, sufficient shared DB capacity |
| Slow JDBC I/O due to small pool while DB has headroom | **Measured** pool/concurrency tuning | Local partitioning | Budget **total** connections, not just per pod |
| Slow JDBC I/O due to locks/IO/DB saturation | **Optimize SQL/indexes/transactions**, throttle | Key sharding/partitioning after redesign | Adding workers can hurt |
| High-latency external API I/O with service quota | **Bounded concurrency** + retry/backpressure | Split remote workers/async if permitted | Quota, idempotency, rate limits |
| File/object storage I/O across many independent files | **Partition by file/resource** | Remote partitioning | File stability/snapshots, IO throughput, checkpoints |
| One hot partition, ordering / single owner | Optimize hot query/algorithm | Repartition on **next run** or change algorithm | Never reassign an active running scope |
| High broker request/reply p99 | Decompose middleware/worker/reply | Tune prefetch, request size, reply handler | Do not scale workers blindly if reply/DB is stuck |
| Both CPU and I/O are heavy | **Measure each phase**, bounded pipeline | Split steps/partitions per resource budget | Avoid excess in-flight state and brittle checkpoints |

**CPU-bound** workloads usually benefit from **increasing compute parallelism where data and logic are independent**. **I/O-bound** workloads usually benefit from **bounded latency hiding or scaling the I/O service itself**. Both share one ceiling: **you cannot scale past the tightest resource in the pipeline**.

### 6.1. Matrix by Cost and Complexity

| Architecture | Coordination cost | Distribution level | Restart / correctness watch-outs |
| --- | --- | --- | --- |
| Single-threaded chunk | Low | One JVM / `StepExecution` | Simplest checkpoints and transactions |
| Multi-threaded step | Low–medium | One JVM / multiple threads | Shared reader/writer state; concurrency/chunk order |
| Parallel steps | Medium | One JVM / multiple flows | Step dependencies and DB/resource contention |
| Local partitioning | Medium | One JVM / multiple `StepExecution`s | Disjoint bounds, partition naming, `gridSize` |
| Remote partitioning | High | Multiple JVMs / nodes | Dispatch, shared repository, ownership, fencing |
| Remote chunking | High | Manager + worker pool via broker | Manager bottleneck, request/reply correlation, ACKs, idempotency |

Complexity is more than class count: broker clustering, operational metrics, DLQ monitoring, crashes between DB commit and reply, multi-version rollouts, and RPO/RTO all carry real cost.

### 6.2. Decision Flowchart

```mermaid
flowchart TD
    A["Job misses throughput/SLA"] --> B["Measure CPU time, waits, queues, unique commits/s"]
    B --> C{"Where is the primary bottleneck?"}
    C -->|"CPU processor"| D{"Independent items/partitions?"}
    D -->|"No"| E["Optimize algorithm/ordering, cut sequential work"]
    D -->|"Yes"| F{"Spare CPU cores in one JVM?"}
    F -->|"Yes"| G["Multi-threaded step or local partition, benchmark"]
    F -->|"No"| H["Remote partition or remote chunking by data locality"]
    C -->|"JDBC / locks / DB"| I{"Does DB have real headroom?"}
    I -->|"Yes"| J["Bounded concurrency, pool/SQL tuning"]
    I -->|"No"| K["Throttle; optimize SQL, transactions, key spread/DB capacity"]
    C -->|"HTTP/network/file"| L["Check service quota, bytes/s, RTT"]
    L --> M["Bounded in-flight, retries/backpressure; partition independent scopes"]
    C -->|"Broker/reply"| N["Measure ready/unacked, worker service, reply correlation"]
    C -->|"Mixed/unknown"| O["Profile/trace per phase; spot bottleneck shifts"]
    G --> P["Load test + restart correctness"]
    H --> P
    J --> P
    K --> P
    M --> P
    N --> P
    O --> P
    E --> P
```

**The question "CPU or I/O?" cannot be answered from a single CPU% number.** Many `RUNNABLE` threads getting CPU-throttled is a CPU-quota issue; many threads blocking on the same DB row is a **serialization/locking** issue even though JDBC is I/O.

## 7. CPU-Bound: Effective Ways to Scale

### 7.1. Increasing Worker Threads Within CPU Bounds

Suppose the processor spends 5 ms CPU per item. One core ideally processes ~200 items/s before overhead. Across four cores, the pure CPU upper bound is ~800 items/s assuming independent items, ideal scheduling, and zero competing work.

**Raising threads from 4 to 32 on a 4-vCPU pod does not create 28 extra cores.** It can trigger:

- Context switching and synchronization overhead.
- Contention on shared mutable state and queues.
- CPU throttling and higher allocation/GC rates.
- Memory locality and CPU cache misses.
- Longer `ItemReader`/`ItemWriter` or DB transaction hold times.

Start benchmarking 1/2/4/8 threads with **`CPU available = 4`**, tracking throughput and efficiency. If 4 threads already saturate CPU and 8 threads yield no gain, optimize the processor or **add CPU/nodes via partitioning** instead of blindly adding threads.

### 7.2. Optimize Compute Before or Alongside Scaling

High-leverage steps:

- Profile `ItemProcessor` with JFR, async-profiler, or an approved Java CPU profiler.
- Avoid recompiling regexes per item, redundant parsing, and repeated reflection/object mapping.
- Cut allocations/boxing, unnecessary payload copies, and repeated serialization passes.
- Audit contention from static caches, synchronized shared state, and per-item logging.
- Separate useful CPU from GC, codec, cryptography, and metrics overhead.
- Evaluate vectorization or batching where algorithms allow grouping.

If CPU profiling reveals 50% of time spent in JSON mapping, scaling nodes is only part of the answer: **avoiding deserializing once on the manager and again on workers** saves both compute and broker bytes.

### 7.3. When to Choose Multi-Threaded Step?

Reasonable when:

- Item-level work is independent with no processing-order dependency.
- `ItemReader`/`ItemProcessor`/`ItemWriter` are concurrency-safe or properly scoped/decorated.
- One JVM has spare cores and the DB/source is not the bottleneck.
- You can prove restarts neither double-read nor corrupt checkpoints.

Avoid if the reader uses a shared non-thread-safe cursor with no safe work-distribution strategy. **A single `StepExecution` with multiple threads differs** from giving each thread its own `StepExecution`; verify checkpoint granularity and semantics.

### 7.4. When to Choose Local or Remote Partitioning?

When input splits into **non-overlapping ranges**, partitioning provides clean independent management:

```text
source orders_snapshot_2026_11_26
  partition0000: id [0,  250000)
  partition0001: id [250000, 500000)
  partition0002: id [500000, 750000)
  partition0003: id [750000,1000000)
```

- Each partition receives its own `ExecutionContext` and checkpointed worker step.
- Local partitioning runs in one JVM without a message broker.
- Remote partitioning lets you add CPU across multiple JVMs/nodes, **provided** the source, business writer, `JobRepository`, and network can sustain it.

If all ranges hammer the same primary DB that is already at CPU/IO saturation, remote workers **will not help** just by distributing compute. Pick partition keys for data locality and minimal lock collisions; avoid multiple partitions updating the same hot aggregate.

### 7.5. When to Consider Remote Chunking for a CPU-Bound Processor?

Remote chunking helps when:

- The manager can read and serialize input faster than workers process it.
- Heavy CPU sits primarily in the worker processor.
- Workers do not need direct source/reader access; chunks distribute flexibly to consumers.
- Broker request/reply and durability costs are acceptable.

However:

- The **manager `ItemReader`** remains a single (or narrow) producer path and can become the bottleneck.
- Large `ChunkRequest<T>` payloads increase serialization, broker memory/disk, and network load.
- Reply-correlation/ACK failure windows mandate an idempotent business writer.
- Worker scaling is still bounded by the DB writer, broker, reply channel, and manager checkpoints.

**Never assume CPU-bound automatically implies remote chunking.** If the source can partition by file or range and workers can read directly, **remote partitioning** usually eliminates the manager read bottleneck and keeps item payloads off the broker.

## 8. I/O-Bound JDBC: Why Adding Threads Sometimes Makes Jobs Slower

### 8.1. Three Types of JDBC Waits

| Wait type | Symptom | What to fix |
| --- | --- | --- |
| **Connection acquisition** | Hikari pending and acquire p95 climb | Pool budget, worker count, transaction lifetime |
| **Query/IO** | Slow SQL, high bytes read/written, disk IO, bad query plans | Indexes/paging/batching, storage throughput |
| **Lock/commit** | `pg_blocking_pids`, lock waits, WAL/fsync/commit p95 | Partition key, transaction/lock ordering, contention |

All three leave Java threads `WAITING`, yet their remedies differ sharply:

- Pool pending while DB has headroom: tune pool and concurrency sensibly.
- Slow queries missing indexes: adding threads just spawns more slow queries.
- Hot-row locks: more workers mean **more transactions queued on the exact same lock**.

### 8.2. The JDBC Pool Is a System-Wide Budget

Example:

```text
DB max_connections = 200
Reserve for admin/other services = 100
Budget for batch = 100 connections

10 worker pods * Hikari maxPoolSize=20 = 200 possible
→ configuration can exceed the 100-connection budget
```

**Ten pods will not necessarily open 200 connections immediately**, yet the risk ceiling is 200. If `JobRepository` uses a dedicated pool or separate read/write `DataSource`s exist, add them in. To stay under a 100-connection budget, you might configure 10 pods × 8 connections while reserving manager/admin/other overhead, then benchmark.

Never allocate 100% of `max_connections` to batch jobs; the DB needs headroom for online apps, failover, and maintenance.

### 8.3. Why High Hikari Pending Needs Deeper Analysis

Hikari pending rises when callers wait for a connection. There are at least three hypotheses:

1. The pool is smaller than legitimate demand and the DB still has capacity.
2. Transactions hold connections too long waiting on SQL, locks, or external APIs.
3. Too many worker tasks are admitted relative to business DB capacity.

Simply bumping a pool from 10 to 30 when SQL already holds locks for 10 seconds can triple the number of blocked transactions without raising useful commits/s. Inspect **connection usage time** and `pg_stat_activity` before tuning.

### 8.4. Choosing Chunk Size When the Writer Is the I/O Bottleneck

Small chunks:

- More frequent transaction commits and context updates.
- Lower peak memory and shorter lock hold times.
- Smaller replay window if a chunk fails.

Large chunks:

- Lower commit overhead when the database handles batching well.
- Can improve writer throughput when per-commit cost is high.
- Longer transaction/lock durations, heavier WAL, higher rollback cost, and more heap pressure.

**There is no universal optimal chunk size for PostgreSQL or JMS.** Benchmark 50/200/500/1,000 while tracking item bytes, DB locks, commit p95/p99, useful throughput, and restart cost. If larger chunks stretch connection usage time too far, throughput can actually **drop**.

### 8.5. Partitioning by DB Key and Hotspots

Choosing the partition key matters more than thread count. Suppose a transaction table has 90% of rows belonging to one giant tenant:

- Slicing into 10 partitions by `tenantId` creates **one hot partition** that dictates makespan.
- Slicing by hash of `transactionId` spreads load yet breaks per-tenant ordering/aggregation.
- Slicing by ID range over a fixed snapshot preserves stable scopes, though skew and indexes must still be checked.

Design partitions around **business invariants + data distribution + DB index locality + restart stability**. Never mutate scopes of an in-flight `JobInstance` arbitrarily, as doing so invites overlaps and gaps.

## 9. I/O-Bound HTTP/API: Concurrency, Quotas, and Idempotency

An `ItemProcessor` calling 3 REST services to enrich each record can take hundreds of milliseconds even when local CPU is minimal.

### 9.1. Do Not Mistake Latency for Capacity

Example:

```text
Average API response time       200 ms
Service upstream quota          100 requests/s
Average item needs              2 API requests
Business max sustainable rate   <= 50 items/s
```

Even with 100 worker threads, the upstream quota caps sustainable throughput at roughly **50 items/s** before retries. Little's Law suggests ~20 in-flight requests to hit 100 req/s at 200 ms mean latency in steady state; that does **not** mean configuring 20 guarantees 100 req/s from upstream, nor that 200 in-flight yields 1,000 req/s.

If an API returns `429 Too Many Requests`, reduce admission, honor `Retry-After` where applicable, and apply bounded exponential backoff with jitter; never trigger 32 immediate retries and create a thundering herd.

### 9.2. Keep DB Transactions Short

Common anti-pattern:

```text
BEGIN DB transaction
  acquire DB connection
  call remote HTTP API (up to 10s)
  update DB
COMMIT
```

While waiting on HTTP, the transaction holds DB connections and locks, starving other threads of JDBC resources. In a Spring Batch chunk Step, exact **transaction boundaries across `ItemReader`/`ItemProcessor`/`ItemWriter`** depend on framework configuration; determine whether HTTP runs inside the transaction, since default chunk transactions normally span read/process/write.

One architectural option:

1. Separate the enrichment/staging phase from the write transaction, or cache pre-fetched results with replay rules.
2. Attach an **idempotency key** to external calls that have side effects.
3. In the writer, batch DB writes inside a short transaction using already-verified results.

When splitting phases, manage **durable intermediate data** and recovery: never hold transient in-memory staging between `JobInstance`s assuming restarts will preserve it.

### 9.3. Choose Bounded Concurrency Instead of Hundreds of Threads

```text
API quota                100 req/s
API max concurrent       30
Worker JVMs              5
Proposed per-JVM inflight max = 5
Cluster total inflight   25 (<= 30)
```

This is an **illustrative budget**. If pods scale from 5 to 10 while each keeps 5 in-flight, cluster total becomes `50 > 30` API limit. You need a **shared admission/rate limiter** or dynamic reallocation policy, not just static per-pod limits.

When a request times out, never assume the external operation did not execute. If a remote API mutates state, use a **stable business operation ID**, server-side deduplication, or compensating workflows.

### 9.4. Blocking vs. Asynchronous I/O

If a workload spends 95% of its time waiting on remote APIs and the client library supports async I/O, a **bounded async pipeline** can reduce blocked Java threads. However:

- Spring Batch chunk transactions still must **commit and checkpoint at proper boundaries**.
- `AsyncItemProcessor`/`AsyncItemWriter` have their own semantics and limits; they do not magically turn the framework into a non-blocking event loop.
- `Future`/`CompletableFuture` instances can pile up on the heap if the producer is unbounded.
- Ordering, exception propagation, retries, and `ExecutionContext` must all be tested.

Never slap `@Async` onto an `ItemWriter` and return before the DB commits: the Step could mark success and checkpoint before business side effects actually complete.

## 10. I/O-Bound File/Object Storage: Bandwidth, Latency, and Partitioning

### 10.1. Latency-Bound Differs from Bandwidth-Bound

With object storage:

- Reading thousands of small files is often capped by **request overhead and latency**.
- Reading a few huge files is often capped by **network bandwidth, server throughput, or disk throughput**.
- Parallel readers hide latency across small requests, yet can hit API quotas or saturate NICs.

If a host has ~1 Gbit/s network capacity (~125 MB/s ideal before overhead), 100 threads downloading simultaneously from object storage **will not make that host achieve 1 GB/s**. Measure bytes/s, p95 request latency, throttling, and retries.

### 10.2. Partitioning by File

Example immutable manifest:

```text
fileA.csv (1.2 GiB)
fileB.csv (800 MiB)
fileC.csv (100 MiB)
fileD.csv (50 MiB)
```

Each file forms a logical partition if files are independent and versioned/snapshotted. Still, skew is high: `pA` may dominate makespan. To split a single file, slice strictly along **record boundaries** with format-specific offsets and checkpoints; never slice CSV or compressed files by arbitrary byte offsets ignoring quoted newlines or multibyte characters.

### 10.3. File Consistency and Restarts

A reader restarting from offset `N` is only valid if the source file/object version has not changed. If overwritten, offset `N` may point to different records; pin version IDs, ETags, checksums, or immutable URIs in the manifest.

When writing output files:

- Stage outputs under paths keyed by `runId/partitionId/attempt` so two owners never overwrite each other.
- Only **publish/rename/commit the manifest** after full verification.
- If object-storage renames are not atomic for your provider, use an atomic manifest/pointer commit or idempotent reconciliation.
- Reconcile record counts and checksums; never treat `WRITE_COUNT` as durably published bytes.

## 11. Mixed CPU/I/O: When Does Splitting Stages Pay Off?

A single Step doing heavy JSON parsing, API calls, and DB writes can **pin threads** while waiting on remote I/O. To optimize, you can separate phases with distinct resource budgets:

```mermaid
flowchart LR
    A[("Input snapshot")] --> B["Read / stage"]
    B --> C[("Durable staging")]
    C --> D["CPU normalize partitions"]
    D --> E[("Validated records")]
    E --> F["I/O enrich with rate limit"]
    F --> G[("Enriched staging")]
    G --> H["DB batch writer"]
    H --> J[("Business output + ledger")]
```

Benefits:

- CPU normalization scales with cores; API enrichment stays capped by its own quota.
- DB writes batch-commit cleanly without holding transactions open across HTTP waits.
- Each phase restarts independently, with clear visibility into finished and reconciled work.
- Specialized worker pools can serve CPU and I/O phases separately.

Costs:

- Extra staging reads/writes, storage footprint, and operational overhead.
- Must manage intermediate schema/versioning, retention, and data privacy.
- End-to-end latency can rise due to materialization.
- Risk of inconsistency if partitions disagree on the input snapshot.

**Split phases only when bottlenecks and SLAs prove the payoff**; do not stand up extra brokers and storage merely because "microservices are scalable."

### 11.1. Parallel Steps Do Not Automatically Create a Streaming Pipeline

Spring Batch can execute **parallel flows/steps** on an executor when they are **data- and dependency-independent**. However, two steps in an `extract → transform` relationship where `transform` needs `extract`'s complete output cannot simply be parallelized with `split()`; you must design explicit staging and dependency/ordering control.

If a pipeline runs two stages on the same item where the first stage must commit before the second begins, queues/staging require designed delivery, acknowledgment, and recovery—not just flipping a flow to parallel.

### 11.2. Architecture Must Still Answer "Who Owns the Item?"

For every logical operation:

- Who creates/claims it?
- Which `JobInstance`/manifest/partition does it belong to?
- How many workers are permitted to process it concurrently?
- When a worker crashes, which checkpoint/ledger confirms completion?
- If Phase B starts before Phase A completes, how is partial input prevented?
- If a consumer reads the same record twice, are side effects idempotent?

If you cannot answer these, raising technical throughput risks **business data loss or duplication**.

## 12. Java Spring Batch 5.2: Baseline and Bounded Multi-Threaded Step

The example below shows how to convert a chunk Step from single-threaded to a multi-threaded step **with a dedicated `ThreadPoolTaskExecutor`**. DTOs, reader, and writer are application-defined; the key concerns are concurrency bounds and lifecycle.

### 12.1. Configuring a Bounded-Thread Executor

```java
// BatchExecutorConfig.java
package example.batch.scaling;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorConfig {

    @Bean("batchChunkExecutor")
    public ThreadPoolTaskExecutor batchChunkExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("batch-chunk-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        return executor; // Spring manages bean initialize/shutdown.
    }
}
```

This is a **4-vCPU CPU-experiment configuration**, not a universal 4-thread recommendation. `setWaitForTasksToCompleteOnShutdown(true)` helps graceful completion at the executor level; it **does not prove** business transactions, broker ACKs, `JobRepository` state, or remote workers have all finished. Pair it with appropriate Kubernetes termination grace periods and stop/restart policies.

### 12.2. StepBuilder and `taskExecutor`

```java
// CpuBoundStepConfig.java
package example.batch.scaling;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class CpuBoundStepConfig {

    @Bean
    public Step cpuStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<RawRecord> reader,
            ItemProcessor<RawRecord, NormalizedRecord> processor,
            ItemWriter<NormalizedRecord> writer,
            @Qualifier("batchChunkExecutor")
            TaskExecutor chunkExecutor) {
        return new StepBuilder("cpuStep", jobRepository)
                .<RawRecord, NormalizedRecord>chunk(
                        200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(chunkExecutor)
                .build();
    }
}
```

**This is a wiring snippet**; `RawRecord`/`NormalizedRecord` and the `ItemReader`/`ItemProcessor`/`ItemWriter` beans must be defined by the application. For a multi-threaded step to behave safely:

- The reader must handle shared state safely or use a different reader/partition strategy.
- The processor must hold no shared mutable state without proper synchronization/idempotency.
- The writer must not share non-thread-safe buffers or transactional resources improperly.
- Chunk processing/commit order can differ from single-threaded runs; do not rely on global FIFO where the framework makes no guarantee.
- Checkpoints and restarts must be tested across mid-chunk crashes.

Never simply tack on `.taskExecutor(...)` and assume a shared `JdbcCursorItemReader` is thread-safe or `ExecutionContext` is race-free. Synchronized readers fix races yet can turn reading into a sequential bottleneck.

### 12.3. Reader Example: Distinguishing Safe Input Assignment from Shared Cursors

A `ListItemReader` or custom in-memory reader with a mutable index is not automatically thread-safe. For small fixed-input CPU compute benchmarks, you can use an `AtomicInteger` index:

```java
// InMemoryAtomicReader.java (diagnostic, not a restartable reader)
package example.batch.scaling;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.batch.item.ItemReader;

public final class InMemoryAtomicReader<T>
        implements ItemReader<T> {
    private final List<T> items;
    private final AtomicInteger index = new AtomicInteger();

    public InMemoryAtomicReader(List<T> immutableItems) {
        this.items = List.copyOf(immutableItems);
    }

    @Override
    public T read() {
        int n = index.getAndIncrement();
        return n < items.size() ? items.get(n) : null;
    }
}
```

**Use solely to illustrate input assignment in benchmarks/learning.** This reader **does not persist its cursor in `ExecutionContext`**, so it is **not restart-safe**; multiple threads can grab items early while a later chunk commits first, meaning even storing the highest index would not prove zero lost items after a crash. For production workloads requiring restarts, prefer **partitioning by stable ranges/file keys** or a queue/claim protocol with verified checkpointing and idempotency.

### 12.4. Setting Up a CPU-Only Benchmark Step

To decide on CPU scaling, build a pure functional `ItemProcessor` with no I/O and a `no-op` writer **in an isolated benchmark environment**, then measure throughput and CPU. However, **never treat CPU-only results as final production throughput**, because the real writer, JDBC, and broker still consume resources.

Compare four runs:

```text
A: single thread, production reader, no-op processor, no-op writer
B: single thread, production reader, CPU processor, no-op writer
C: 4 threads, production reader, CPU processor, no-op writer
D: 4 threads, production reader, CPU processor, real JDBC writer
```

- A is slow → reader/source bottleneck.
- B is markedly slower than A with high CPU → CPU processor cost is significant.
- C improves with high CPU and steady source reads → strong case for CPU scaling.
- D fails to improve over C while Hikari/DB waits spike → bottleneck shifted to writer/DB.

Each run must use an **equivalent input snapshot**; the no-op writer is strictly for bottleneck isolation and **must never be used to mark real business completion**.

## 13. Parallel Steps: When Both CPU and I/O Have Independent Stages

**Parallel flows/steps** run two or more independent `StepExecution`s concurrently. They differ from a **multi-threaded step** (multiple threads executing chunks within one `StepExecution`) and **partitioning** (one worker step cloned into `StepExecution`s across data scopes).

Example job:

```mermaid
flowchart LR
    S["Job start"] --> A["Read reference tables"]
    S --> B["Prepare remote API cache"]
    A --> J["CPU normalize orders"]
    B --> J
    J --> C["Write results"]
```

If `Read reference tables` and `Prepare remote API cache` are truly independent, both flows can run concurrently; preparation time ideally drops from `T_A + T_B` closer to `max(T_A, T_B)`.

### 13.1. Why Can't Every Step Be Parallelized?

Never run steps in parallel when:

- Step B reads uncommitted output from Step A without coordination or staging.
- Both steps update the same aggregate/row with ordering constraints.
- Both steps compete on a saturated DB pool/storage, slowing each other down.
- Checkpoint/restart behavior is undefined if one flow fails after the other has published.
- Either step relies on non-thread-safe global mutable state.

Parallel flows generally align better with **business independence** than pure "CPU vs. I/O." If two phases share an already saturated DB I/O budget, running them concurrently can lengthen makespan through contention.

### 13.2. Java Spring Batch 5.2 `split(TaskExecutor)` Example

```java
// ParallelPreparationJobConfig.java
package example.batch.scaling;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;

@Configuration
public class ParallelPreparationJobConfig {

    @Bean
    public Job prepareAndNormalizeJob(
            JobRepository jobRepository,
            Step loadReferenceStep,
            Step warmCacheStep,
            Step normalizeStep,
            @Qualifier("preparationExecutor")
            TaskExecutor preparationExecutor) {

        Flow referenceFlow = new FlowBuilder<Flow>("referenceFlow")
                .start(loadReferenceStep)
                .build();

        Flow cacheFlow = new FlowBuilder<Flow>("cacheFlow")
                .start(warmCacheStep)
                .build();

        Flow splitFlow = new FlowBuilder<Flow>("preparationSplit")
                .split(preparationExecutor)
                .add(referenceFlow, cacheFlow)
                .build();

        return new JobBuilder(
                "prepareAndNormalizeJob", jobRepository)
                .start(splitFlow)
                .next(normalizeStep)
                .end()
                .build();
    }
}
```

The snippet assumes `loadReferenceStep`, `warmCacheStep`, `normalizeStep`, and `preparationExecutor` beans exist; it illustrates **topology only**. Ensure real project dependencies, transactional outcomes, and flow retry/restart behavior are tested on your target framework version.

### 13.3. Resource Budgeting for Parallel Flows

If Flow A needs 4 CPU cores and Flow B needs 20 JDBC connections, running them concurrently works well when node and DB have headroom. Yet if Flow A also holds 20 connections to read, total concurrent demand can breach the pool budget. **Instead of "every Step configures 16 connections," budget across the entire Job and cluster.**

## 14. Local Partitioning: Splitting CPU Work by Data Range

Local partitioning uses a manager Step and `PartitionHandler` inside **one JVM**, creating a worker `StepExecution` per logical partition. Advantages over a multi-threaded step:

- Each partition owns a dedicated `ExecutionContext`, such as `minId/maxId`, file path, or tenant.
- Reader/processor/writer can be **step-scoped instances**, avoiding shared cursors across threads.
- Progress, status, and retries per partition are visible in `JobRepository`.
- Fits well when per-scope partition ownership and restarts are needed.

Drawbacks:

- Metadata and partition planning overhead.
- All workers share CPU, heap, and I/O of **one JVM**.
- Huge partition counts or frequent snapshots generate many `StepExecution` rows in `JobRepository`.
- If one partition holds 90% of the data, raising `gridSize` does not safely re-slice that scope mid-run.

### 14.1. Stable Range Partitioner Example

A `Partitioner` should produce **reproducible names and ranges**. Given an input snapshot with IDs in `[0, 1_000_000)`, split into four logical ranges:

```java
// FixedRangePartitioner.java
package example.batch.scaling;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.LinkedHashSet;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.PartitionNameProvider;
import org.springframework.batch.item.ExecutionContext;

public final class FixedRangePartitioner
        implements Partitioner, PartitionNameProvider {

    private final long startInclusive;
    private final long endExclusive;
    private final int partitionCount;

    public FixedRangePartitioner(long startInclusive,
                                 long endExclusive,
                                 int partitionCount) {
        if (startInclusive < 0 ||
                endExclusive <= startInclusive ||
                partitionCount < 1 ||
                partitionCount > endExclusive - startInclusive) {
            throw new IllegalArgumentException("Invalid fixed ranges");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
        this.partitionCount = partitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // gridSize is a scheduling hint, not a change to the
        // sealed logical partition plan for this JobInstance.
        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();
        long length = endExclusive - startInclusive;
        long base = length / partitionCount;
        long remainder = length % partitionCount;
        long cursor = startInclusive;

        for (int i = 0; i < partitionCount; i++) {
            long partSize = base + (i < remainder ? 1 : 0);
            long stop = cursor + partSize;
            ExecutionContext context = new ExecutionContext();
            context.putLong("range.minInclusive", cursor);
            context.putLong("range.maxExclusive", stop);
            result.put(name(i), context);
            cursor = stop;
        }
        return result;
    }

    @Override
    public Set<String> getPartitionNames(int gridSize) {
        Set<String> names = new LinkedHashSet<>();
        for (int i = 0; i < partitionCount; i++) {
            names.add(name(i));
        }
        return names;
    }

    private static String name(int index) {
        return String.format(
                java.util.Locale.ROOT, "partition%04d", index);
    }
}
```

**Important:** `partitionCount`, `startInclusive`, `endExclusive`, and the input snapshot must be **pinned per `JobInstance`**. If constructor arguments change on restart and `PartitionNameProvider` returns different names, the framework may fail to restore scopes properly. In production, load a versioned plan from a controlled manifest or `JobParameters`, never from a dynamic `workerCount` after a rolling deploy.

This code slices **numeric ID space**, which does not guarantee equal row counts per range. If IDs have gaps or skew, inspect histograms or slice via a stable manifest; never alter ranges mid-job.

### 14.2. Step-Scoped Reader Bound to Partition Context

```java
// Fragment in @Configuration
@Bean
@StepScope
public JdbcPagingItemReader<RawRecord> rangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['range.minInclusive']}")
        Long from,
        @Value("#{stepExecutionContext['range.maxExclusive']}")
        Long to) {

    return new JdbcPagingItemReaderBuilder<RawRecord>()
            .name("rangeReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, raw_payload")
            .fromClause("FROM source_record")
            .whereClause("WHERE id >= :fromId AND id < :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", from, "toId", to))
            .rowMapper((rs, row) ->
                    new RawRecord(
                            rs.getLong("id"),
                            rs.getString("raw_payload")))
            .pageSize(200)
            .build();
}
```

Fragment imports include `JdbcPagingItemReader`, `JdbcPagingItemReaderBuilder`, `Order`, `DataSource`, `@Bean`, `@StepScope`, `@Value`, and `Map`. `RawRecord` is an application record (e.g., `record RawRecord(long id, String rawPayload){}`). The query uses named parameters and assumes `id` is a unique, stable key.

**Even though `@StepScope` gives each worker `StepExecution` its own reader instance, restart safety still depends on source stability, ordering, row mapper, and checkpoints.** If source rows change mid-run, keyset/paging restarts can reread or skip records. Pin a snapshot/transaction model rather than relying solely on page numbers.

### 14.3. Wiring a Local Partition Manager with `TaskExecutorPartitionHandler`

```java
// Fragment wired into @Configuration
@Bean
public Step localPartitionManager(
        JobRepository jobRepository,
        Step partitionWorkerStep,
        FixedRangePartitioner partitioner,
        @Qualifier("partitionTaskExecutor")
        TaskExecutor executor) {

    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setTaskExecutor(executor);
    handler.setStep(partitionWorkerStep);
    handler.setGridSize(4);

    return new StepBuilder(
            "localPartitionManager", jobRepository)
            .partitioner(
                    partitionWorkerStep.getName(), partitioner)
            .partitionHandler(handler)
            .build();
}
```

Corresponding imports: `Step`, `JobRepository`, `StepBuilder`, `TaskExecutorPartitionHandler`, `TaskExecutor`, `@Qualifier`, and `@Bean`. `partitionWorkerStep`, `partitioner`, and `partitionTaskExecutor` are configured elsewhere.

`handler.setGridSize(4)` is a **concurrency/planning hint**; the `FixedRangePartitioner` above uses a fixed `partitionCount` to preserve logical scopes. To raise worker threads from 4 to 8, do not arbitrarily change `partitionCount` on a **restarting `JobInstance`**; change only **scheduling resources** per runbook after verifying ownership.

### 14.4. Measuring Local Partitioning Effectiveness

Benchmarks should measure:

- Total `completed logical partitions`/s and `unique committed operations`/s.
- Start-to-finish latency per partition.
- Executor submit-to-start delay, active threads, queue depth, and rejections.
- CPU cores used, GC, heap, JDBC pending/acquire times, and DB locks.
- Skew: p50/p95/max partition duration and estimated remaining work.
- Restart behavior with one `FAILED` partition and several `COMPLETED` partitions.

If all partitions contend on one hot DB row, local partitioning cannot "CPU-scale." If one partition holds 80% of the work, `gridSize=4` vs. `gridSize=8` may show little difference.

## 15. Remote Partitioning: When One JVM Lacks CPU or Data Locality

In remote partitioning, the manager emits **partition execution requests** to workers across multiple JVMs/nodes. Each worker processes its assigned source range and updates `JobRepository` per configuration; some topologies use replies, others poll `JobRepository`.

```mermaid
flowchart LR
    P["Partition plan (sealed)"] --> M["Manager Job/StepExecution"]
    M --> B[("Broker / remote execution requests")]
    B --> W1["Worker node A: CPU partitions"]
    B --> W2["Worker node B: CPU partitions"]
    B --> W3["Worker node C: CPU partitions"]
    W1 --> JR[("Shared JobRepository")]
    W2 --> JR
    W3 --> JR
    W1 --> D[("Business source/DB")]
    W2 --> D
    W3 --> D
```

### 15.1. When Does Remote Partitioning Fit CPU Workloads?

- Input splits into **stable, disjoint** files, ranges, or hash buckets.
- Each worker can **read directly** within its scope without forcing the manager to serialize every item.
- Processor is CPU-heavy, so adding nodes genuinely adds CPU cores.
- Network carries mainly **partition context/metadata**, not every business record.
- Database/file storage has enough throughput and connection budget for total workers.

When the primary I/O database is already saturated, remote partitioning **only relocates compute** without speeding up the DB. When source storage offers data locality (sharded datasets, object partitions), placing remote workers near data cuts network traffic, though placement must be measured.

### 15.2. What Makes Remote Partitioning More Complex

| Boundary | Must design |
| --- | --- |
| Dispatch | Durable requests, lease/ownership, retries on worker failure |
| Metadata | Shared `JobRepository`, transaction isolation, checkpoints |
| Input | Snapshot/version, stable partition names/ranges |
| Writer | Idempotency, unique operation IDs, out-of-scope rejection |
| Failover | Fencing old workers, stale `StepExecution`s, duplicate owners |
| Resources | Total CPU/heap/DB connections, broker requests, network |
| Deployment | Manager/worker compatibility, message schema, graceful drain |
| Observability | Start delay, commit progress, worker heartbeats, replies |

Never rely on Kubernetes replica counts as proof that only one worker owns a partition. Broker redeliveries or manager restarts can reassign work while an old worker keeps writing across a network partition. **Resource-level fencing/idempotency** is still mandatory.

### 15.3. Decoupling Logical Partition Count from Running Worker Count

Suppose a manifest has **64 partitions** with only **8 worker slots**:

- The plan defines 64 fixed scopes and names.
- The broker/handler distributes them across up to 8 slots, depending on dispatch mechanics.
- If a worker dies, only incomplete scopes need recovery.
- You can safely scale slots from 8 to 12 via config if DB/API budgets allow, while **never changing 64 scopes into 128 during a restart**.

Too few partitions leave workers idle; too many inflate `JobRepository`/dispatch/metadata overhead. Benchmark **granularity vs. skew vs. recovery cost**.

## 16. Remote Chunking: Flexible Distribution at Higher Broker Cost

Remote chunking usually keeps `ItemReader` on the manager, sends `ChunkRequest<T>` over middleware to workers, and receives `ChunkResponse` back after workers process/write. It balances chunk work more dynamically than static partition scopes, yet adds transport, serialization, and a coordinator path.

### 16.1. When It Fits

- The manager reader reads a source that **cannot easily partition** or requires global sequencing.
- CPU-heavy processing/transformation can be offloaded to worker consumers.
- Workers do not need direct source access; shipping item payloads is acceptable.
- Broker and reply paths are measured, properly provisioned, and durable.
- Idempotency handles redelivered requests and lost replies.

### 16.2. When It Does Not Fit

- Item payloads are huge, so serializing chunks over the broker costs more CPU/network/disk than compute itself.
- The manager reader has already hit its throughput ceiling; adding workers cannot raise producer rate.
- Workers still fetch heavy extra data from a saturated DB; the broker merely adds another queue.
- Strict global ordering is required while multiple consumers complete out of order.
- You cannot safely handle **commit-then-reply-lost** without duplicating side effects.

### 16.3. Preliminary Capacity Check Formula

Suppose:

```text
Source reader             8,000 items/s
Chunk size                200 items/request
Manager dispatch rate     <= 40 requests/s
Broker request+reply      <= 100 requests/s
Worker aggregate CPU      <= 25,000 items/s
Business DB writer        <= 15,000 items/s
```

The **8,000 items/s manager reader is the first bottleneck**, so adding worker nodes will not push throughput past 8,000 items/s. If you upgrade the source reader to 20,000, the 15,000 items/s DB writer becomes the next bottleneck.

This is a **capacity-budget example**, not a rule that `200 items/chunk ⇒ 40 requests/s always`: partial chunks occur, input counts differ from output counts, and retries/redeliveries decouple broker deliveries from logical chunks.

### 16.4. Watch the Reply Channel Carefully

Even after workers commit to the DB, the manager can stall because:

- The reply channel or broker queue is congested.
- Reply consumer concurrency is too low.
- Correlation state mismatches or expires.
- Manager `JobRepository` updates hit locks or optimistic locking conflicts.
- A newer reply schema cannot be deserialized by an older manager.

**Never measure end-to-end request→reply RTT and label it "broker latency."** RTT includes worker CPU, DB commits, and reply accounting. Separate producer send, broker ready/prefetch, listener entry, service time, reply, and manager accounting using tracing/metrics.

## 17. Instrumentation: Measuring CPU Time and Wall Time in the Processor

To classify CPU vs. I/O, understand that **CPU time consumed by a thread** differs from **elapsed/wall time**. `System.nanoTime()` measures elapsed time within **one JVM**, while `ThreadMXBean.getCurrentThreadCpuTime()` measures thread CPU time when supported and enabled by the JVM. The difference **is not purely I/O**: it can include lock waits, scheduler pauses, GC safepoints, time slicing, and I/O waits.

### 17.1. `ItemProcessor` Decorator Example Using Micrometer

```java
// CpuVsWallProcessorProbe.java
package example.batch.scaling;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.TimeUnit;
import org.springframework.batch.item.ItemProcessor;

public final class CpuVsWallProcessorProbe<I, O>
        implements ItemProcessor<I, O> {

    private final ItemProcessor<I, O> delegate;
    private final ThreadMXBean threads =
            ManagementFactory.getThreadMXBean();
    private final Timer wallTimer;
    private final Timer cpuTimer;

    public CpuVsWallProcessorProbe(
            ItemProcessor<I, O> delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.wallTimer = Timer.builder(
                    "batch.processor.wall.duration")
                .tag("stage", "normalize")
                .publishPercentileHistogram()
                .register(registry);
        this.cpuTimer = Timer.builder(
                    "batch.processor.cpu.duration")
                .tag("stage", "normalize")
                .register(registry);
    }

    @Override
    public O process(I item) throws Exception {
        boolean cpuSupported =
                threads.isCurrentThreadCpuTimeSupported()
                && threads.isThreadCpuTimeEnabled();

        long beforeWall = System.nanoTime();
        long beforeCpu = cpuSupported
                ? threads.getCurrentThreadCpuTime()
                : -1L;
        try {
            return delegate.process(item);
        } finally {
            long elapsedWall =
                    System.nanoTime() - beforeWall;
            wallTimer.record(
                    elapsedWall, TimeUnit.NANOSECONDS);

            if (cpuSupported && beforeCpu >= 0L) {
                long afterCpu = threads.getCurrentThreadCpuTime();
                if (afterCpu >= beforeCpu) {
                    cpuTimer.record(
                            afterCpu - beforeCpu,
                            TimeUnit.NANOSECONDS);
                }
            }
        }
    }
}
```

**Important:** `ThreadMXBean` CPU time depends on JVM support/enablement; if unavailable, `cpuTimer` records no samples. Never attach `itemId`, `requestId`, or `stepExecutionId` labels to every sample. Per-item timers have overhead; benchmark that overhead, use sampling if the processor is tiny, and never emit synchronous remote network telemetry across 10 million items.

### 17.2. Reading the Results Accurately

Hypothetical 100,000 items:

| Stage | Mean wall | Mean CPU | Observation |
| --- | ---: | ---: | --- |
| JSON mapping | 12 ms | 11 ms | Primarily CPU |
| HTTP enrich | 150 ms | 3 ms | Primarily wait/network; check quota |
| JDBC lookup | 80 ms | 2 ms | DB/network/lock/pool wait; break down further |
| Regex/validation | 25 ms | 24 ms | CPU heavy |

**Values are hypothetical**, not benchmark results. Even though `wall - CPU ≈ 147ms` on HTTP enrich, never label all 147ms as "network latency"; scheduling, locks, and GC also contribute. To isolate remote wait, instrument HTTP and JDBC clients directly.

### 17.3. One Thread's CPU Time Differs from Pod CPU Utilization

- The processor decorator's CPU time measures cost inside the instrumented block on **one thread**.
- JVM/container CPU utilization sums CPU across all threads, including GC, networking, logging, and executor overhead.
- `ProcessCpuTime` measures cumulative process CPU on some JVMs, yet must be divided by elapsed time and cores to interpret utilization.
- When a container is CPU-throttled, wall time grows while CPU time can stay flat.

Therefore read **both sampled profiles and cgroup/container CPU metrics** before declaring a workload CPU-bound.

### 17.4. Micrometer Is Only Part of the Picture

Spring Batch 5.2 provides `spring.batch.job`, `spring.batch.step`, `spring.batch.item.read`, `spring.batch.item.process`, and `spring.batch.chunk.write` metric groups when `MeterRegistry`/observations are configured. They help measure **operation durations**, but do not automatically separate CPU time from I/O waits or count unique business commits.

Supplement with:

| Application / resource metric | Type | Purpose |
| --- | --- | --- |
| `batch.processor.cpu.duration` | Timer | Estimate processor CPU demand |
| `batch.processor.wall.duration` | Timer | Processing elapsed time |
| `batch.job.unique.commits` | Counter | Useful throughput (business-ledger-backed) |
| `batch.job.remaining.operations` | Gauge | ETA when manifest is sealed |
| `batch.executor.start.delay` | Timer | Executor queue/admission delay |
| `batch.executor.rejected` | Counter | Never hide rejected work |
| `batch.jdbc.acquire.duration` | Timer | JDBC pool wait |
| `batch.jdbc.lock.wait` | Timer if instrumented | DB lock cost |
| `batch.middleware.request.age` | Timer | Producer-to-listener age with clock caveats |
| `batch.middleware.reply.pending` | Gauge | Manager outstanding work |
| `batch.partition.scope.violation` | Counter | Out-of-scope partition access |
| `batch.job.reconciliation.missing` | Gauge | Correctness incident indicator |

These are **suggested metric names**—not all are emitted by Spring Batch out of the box. For Prometheus, verify exporter naming conventions, histogram buckets, and label cardinality.

## 18. Reading CPU, I/O, Pools, and Backpressure on Dashboards

### 18.1. Layered Dashboard

```text
Run/JobInstance/Snapshot
  Job ETA, SLA margin, unique commits/s, status
  Reader  items/s / bytes/s / source latency
  Processor CPU ms/item + wall ms/item + worker CPU quota/throttle
  Writer  JDBC acquire p95 + SQL/commit p95 + lock waits
  Executor active/max + queue depth/oldest age + rejections
  Broker ready/unacked + request age + reply pending + DLQ
  Partitions PENDING/RUNNING/COMPLETED/FAILED + skew/critical path
  Correctness missing/duplicate business effects
```

If a dashboard only shows `CPU=30%`, you cannot tell whether that is 30% of host CPU or 30% of CPU quota, nor whether workers are blocked on the DB or starved of dispatch. Place **resource metrics and business progress side by side**.

### 18.2. Performance Counters Can Mislead

A `StepExecution` might report `READ_COUNT=100,000`, `WRITE_COUNT=80,000`. Possible causes:

- 20,000 items were legitimately **filtered** by the processor.
- 20,000 were skipped under an approved skip policy.
- 20,000 have not been checkpointed or writer commits haven't updated metadata yet.
- The reader returned duplicates during a post-restart replay.

Never infer **20,000 lost items** solely from a read/write gap. Cross-check `FILTER_COUNT`, skip counts, transaction commits, and the **business operation ledger/manifest**.

### 18.3. Alerting on Actual Conditions Rather Than Single Thresholds

Pseudo-policy example:

```text
CPU saturation:
  processor CPU time/item high
  AND container CPU quota utilization high
  AND useful commits/s plateaus as threads increase

DB saturation:
  JDBC pool pending/acquire p95 high
  AND DB lock/IO/commit latency elevated
  AND adding workers does not increase unique commits/s

External API saturation:
  API 429/503 or rate-limit wait rising
  AND inflight/outstanding requests growing

Queue saturation:
  admitted rate > completed rate sustained
  AND oldest pending age growing

Correctness:
  manifest-to-ledger missing or duplicate effects > allowed limit
```

These are **illustrative rules**, not a valid Alertmanager config. Calibrate against your dataset/service SLOs and suppress false alarms when batches intentionally pause between windows or finish draining input.

### 18.4. Avoid High-Cardinality Tags

Good tag candidates: `jobName`, `stepType`, `environment`, `workerPool`, `outcome`, `payloadSizeBand`.

Avoid placing `itemId`, `partitionId`, `stepExecutionId`, `jobExecutionId`, or high-cardinality tenants/keys on every Micrometer meter or Prometheus series. Use a **per-partition drilldown API/`JobRepository`** or retained logs/traces for granular investigations.

### 18.5. Monitoring Freshness

Telemetry from `JobRepository`, Prometheus, the broker, and the business ledger may **not align to the same timestamp**. Attach `observedAt`, `sourceWatermark`, replica lag, and sample counts; never plot `CPU=0` or `queueAge=0` when an exporter is down and samples are missing.

## 19. PostgreSQL/JDBC: SQL to Find the Real I/O Bottleneck

The following SQL illustrates **PostgreSQL** diagnostics and requires appropriate metadata privileges. Run under a **read-only role** with filters so you do not add load to a production DB.

### 19.1. `pg_stat_activity`: Separating Locks, I/O, and Client Waits

```sql
SELECT application_name,
       state,
       wait_event_type,
       wait_event,
       COUNT(*) AS sessions,
       MIN(xact_start) AS oldest_transaction_started_at
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type, wait_event
ORDER BY sessions DESC, application_name;
```

`wait_event_type='Lock'` indicates lock waits; `'IO'` indicates I/O waits per PostgreSQL version; `'Client'` may mean the DB is waiting on the client, which does not prove DB overload. Long-lived `idle in transaction` sessions warrant attention because they hold snapshots, locks, and resources.

**Never expose raw `pg_stat_activity.query` on broad-access dashboards** because SQL text can contain literals or secrets. Pull redacted queries only when necessary and gated by RBAC.

### 19.2. `pg_blocking_pids`: Finding Transactions Causing Lock Waits

```sql
SELECT waiting.pid AS waiting_pid,
       waiting.application_name AS waiting_app,
       waiting.wait_event,
       blocker.pid AS blocker_pid,
       blocker.application_name AS blocker_app,
       blocker.xact_start AS blocker_transaction_start
FROM pg_stat_activity waiting
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(waiting.pid)
) AS blocked_by(pid)
JOIN pg_stat_activity blocker
  ON blocker.pid = blocked_by.pid
WHERE waiting.datname = current_database()
ORDER BY blocker.xact_start NULLS LAST;
```

**This is a diagnostic query, not a license to run `pg_terminate_backend`.** Killing a session holding a large transaction can trigger massive rollbacks, retries, and collateral outages. Coordinate with the DB owner and recovery policy.

### 19.3. `pg_stat_database`: Checking Transaction and Recovery Pressure

```sql
SELECT datname,
       numbackends,
       xact_commit,
       xact_rollback,
       deadlocks,
       blks_read,
       blks_hit,
       temp_files,
       temp_bytes
FROM pg_stat_database
WHERE datname = current_database();
```

Counters typically **accumulate since the last stats reset**, so take **deltas/rates between two snapshots** rather than seeing `xact_commit=1000000` and assuming current throughput is high. High `blks_hit` may show effective caching, yet does not prove SQL is cheap if CPU or locks remain the bottleneck.

### 19.4. SQL to Inspect `StepExecution` When Comparing CPU vs. I/O

```sql
SELECT se.STEP_NAME,
       se.STEP_EXECUTION_ID,
       se.STATUS,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.FILTER_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.LAST_UPDATED,
       se.START_TIME
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_NAME, se.STEP_EXECUTION_ID;
```

`:jobExecutionId` is a client/DAO named parameter, not raw `psql` syntax. If table prefixes or schemas are customized, use your actual names. From **two snapshots of the same `StepExecutionId`**, compute `ΔREAD_COUNT/Δt`, `ΔWRITE_COUNT/Δt`, and `ΔROLLBACK_COUNT/Δt`.

**Never sum `READ_COUNT` across restarted `JobExecution` attempts** and call that unique items. Metadata can also lag during long chunks or DB failovers; when needed, corroborate with worker heartbeats, the business ledger, and source watermarks.

### 19.5. Testing DB Optimizations Safely

To compare before and after index or query rewrites:

1. Snapshot the dataset and reproduce in staging at comparable scale and execution plans.
2. Analyze `EXPLAIN`, `pg_stat_statements` (if installed), SQL durations, and actual row distributions.
3. Change **one** index or query strategy at a time; evaluate write amplification and lock overhead.
4. Run the worker concurrency matrix, capturing p95/p99 lock and commit latencies.
5. Verify the output ledger and restart/failover behavior.
6. Roll out to production per DB change policy; never run intrusive DDL or debug operations during an incident without authorization.

## 20. Benchmarking to Decide CPU vs. I/O: Never Guess by Gut Feel

Architectural decisions require a **baseline and step-up load tests**. A single `wall-clock Job=45 minutes` reading does not tell you whether to buy more cores or tune the DB.

### 20.1. Lock Down the Measurement Contract

```yaml
experimentId: spring-batch-cpu-io-matrix-v1
job: normalizeOrders
framework: spring-batch-5.2
input:
  manifestId: immutable-orders-v7
  expectedUniqueOperations: 2000000
  distribution: fixed-snapshot
output:
  businessLedger: normalized_orders_v7
  verifyUniqueCommitted: true
comparison:
  baseline: single-thread
  candidates:
    - chunk-multithread
    - local-partition
    - remote-partition
    - remote-chunk
controlled:
  - data-snapshot-and-schema
  - transaction-and-ack-policy
  - business-validation
  - query-indexes
  - cloud-network-placement
report:
  - unique-committed-operations-per-second
  - job-wall-clock-and-deadline-margin
  - cpu-time-vs-wall-time-per-operation
  - container-cpu-and-throttling
  - jdbc-pool-pending-and-db-locks
  - executor-queue-age
  - broker-request-and-reply-age
  - retry-rollback-skip-and-timeout-counts
  - restart-correctness-and-recovery-duration
```

This is an **illustrative experiment spec**, not a native Spring Batch config. `expectedUniqueOperations` must come from an authoritative manifest, not from one attempt's `READ_COUNT`.

### 20.2. Designing Isolated Run Groups

| Group | Varied factor | Held constant | Purpose |
| --- | --- | --- | --- |
| **B0** | Single-thread baseline | Input snapshot/SQL/transactions | Measure initial total baseline |
| **B1** | CPU-only processor workload | Reader, no-op benchmark writer | Isolate compute demand |
| **B2** | Reader-only / cheap processor | Source snapshot | Isolate source/data-fetch bottleneck |
| **B3** | Writer-only / staged input | DB data shape/indexes | Isolate JDBC/commit throughput |
| **B4** | 1/2/4/8 threads | Dataset, CPU limits, DB pool | Find CPU scaling and knee point |
| **B5** | 4/8/16 local partitions | Same sealed plan distribution | Compare granularity, skew, overhead |
| **B6** | Remote partition 2/4/8 workers | Same logical partitions | Verify compute scale-out and DB pressure |
| **B7** | Remote chunking same business logic | Durable broker and replies | Measure manager/broker overhead |
| **B8** | 20/100/500/1000 items/chunk | Correctness/transaction semantics | Trade commit overhead vs. locks/replay |
| **B9** | JDBC pool 4/8/16 per worker | Cluster DB budget | Distinguish acquire wait from DB overload |
| **B10** | CPU quota 1/2/4 cores | Same code/input | Confirm true CPU-boundedness |
| **B11** | Synthetic API latency/quota | Rate & concurrency | Separate latency hiding from service caps |
| **B12** | Worker/broker/DB fault | Same plan & ledger | Verify restartability and correctness |

**You do not need every Cartesian combination** (thousands of tests). Screen one variable at a time under control, then focus on key interactions: `threads × DB pool`, `chunk size × lock wait`, `workers × broker reply`, and `CPU quota × GC`.

### 20.3. Warmup, Steady State, Saturation, and Drain

Minimum phases:

1. **Cold start**: record JIT, class loading, container startup, Hikari initialization, and broker/TLS handshakes separately.
2. **Warmup**: run until JVM, caches, and connections stabilize.
3. **Steady state**: long enough to measure p95/p99 throughput and latency.
4. **Ramp-up**: step up offered load/concurrency incrementally.
5. **Bounded saturation**: deliberately locate ceilings and overload behavior with explicit stop conditions.
6. **Drain**: stop admission and measure time to clear remaining backlog.
7. **Recovery**: test crash/restart and business ledger correctness.

In every phase, report **offered, accepted, completed, timed out, rejected, and in-flight** counts. If the load generator is closed-loop, it slows its offered rate when responses slow down; flag that explicitly rather than claiming the system met an open-loop target rate.

### 20.4. Example Results: CPU-Bound

Assume a node with a 4-CPU-core quota and headroom on the business DB:

| Threads | CPU cores used | Useful items/s | Efficiency vs. 1 thread | Observed bottleneck |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0.9 | 200 | 1.0x | Single-worker CPU |
| 2 | 1.8 | 390 | 1.95x | CPU |
| 4 | 3.7 | 760 | 3.8x | CPU near saturation |
| 8 | 4.0 | 780 | 3.9x | CPU quota + context switches |
| 16 | 4.0 | 755 | 3.78x | Contention / GC |

These are **mock numbers**. If a real trend looks like this, try adding **CPU cores/nodes or optimizing the processor**; cranking threads past 4 on the same pod is not the answer.

### 20.5. Example Results: JDBC I/O-Bound

Assume a low-budget DB with SQL lock contention:

| Worker threads | CPU utilized | Useful rows/s | Hikari pending | DB lock wait p95 |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 25% | 1,000 | 0 | 20 ms |
| 4 | 35% | 1,900 | 0 | 30 ms |
| 8 | 45% | 2,200 | 5 | 180 ms |
| 16 | 40% | 2,050 | 30 | 1,200 ms |
| 32 | 35% | 1,700 | 90 | 3,500 ms |

Reasonable takeaway: the sweet spot lies near 4–8 threads **in this hypothetical setup**; jumping from 8 to 32 threads drops throughput due to contention. Before adding worker pods, tune SQL/transactions, connection budgets, and partition ownership.

### 20.6. Quantifying Scaling Efficiency

Given throughput `X(N)` at `N` workers:

\[
\mathrm{Speedup}(N)=\frac{X(N)}{X(1)}
\]

\[
\mathrm{Efficiency}(N)=\frac{X(N)}{N\,X(1)}
\]

On the CPU-only workload with 4 workers, throughput rose from 200 to 760 items/s → `speedup = 3.8`, `efficiency ≈ 95%`. Yet when adding remote nodes, `N` is "worker count" and different workers can have different core counts; normalize by **allocated cores or actual resource cost** when comparing cost efficiency.

### 20.7. Never Trade Correctness for Pretty Throughput

Suppose a run shows:

```text
Broker deliveries/s     5,000
READ_COUNT attempt/s    4,500
Unique correct commits  1,000/s
DLQ/retries increasing
```

Never report "5,000 items/s throughput." Broker deliveries and read attempts can include **redeliveries and replays**, while real logical effects are only 1,000/s. If duplicate or missing effects occurred, the benchmark **failed** regardless of p99 latency or apparent speedup.

### 20.8. Statistical Rigor

- p99 requires plenty of observations and repeated runs; never draw conclusions from 20 chunks.
- Distinguish p99 of **completed requests** from deadlines on timed-out/unprocessed work.
- Never sum `p99 read + p99 process + p99 write` and call it chunk p99.
- When dataset heterogeneity is high, stratify by tenant, file size, or payload band.
- Control for caches/warmup, JVM GC, and DB buffer caches across runs; randomize run order when appropriate.
- Report confidence/variance, exact dataset, and timestamp of every run.

## 21. Practical Decision Cases: Which Solution Wins?

The scenarios below are **hypothetical case studies**, illustrating evidence-based reasoning rather than rigid one-size answers.

### 21.1. Case A: Processor CPU 95%, DB Only 20%

```text
Single node: CPU quota=4 cores
CPU processor: 95% of CPU samples
DB pool pending: 0
JDBC p95: 15 ms
Unique commits: 1,800/s
8 threads vs 4: almost no improvement
```

**Conclusion:** CPU appears to be the bottleneck. If the processor is pure deterministic/independent and the source supports ranges:

1. Profile CPU hotspots first; cut allocations and algorithmic cost.
2. Use local partitioning to verify optimal throughput across 4 cores.
3. If the SLO demands more than 4 cores, test remote partitioning on 2 nodes × 4 cores.
4. Check DB/`JobRepository`/broker headroom as nodes scale to avoid bottleneck shifts.

**Do not** run 32 threads inside a 4-core pod. If the source cannot partition while the manager reads fast, remote chunking is a candidate, though its overhead must be benchmarked.

### 21.2. Case B: CPU 20%, Hikari Pending 50, High DB Locks

```text
CPU worker low
Hikari active=max all pods
DB lock wait p99=6s
Hot table receives updates for same accountId
Retry/rollback increasing
```

**Conclusion:** I/O and locking contention, likely from a poor partition key. Throttle upstream and cut in-flight work; inspect SQL, lock ordering, and data distribution. If every partition updates the same account balance, adding remote workers makes things worse.

**Architecture rethink:** partition by aggregate ownership/tenant if business ordering permits, or use a staging + reduce phase with single-owner aggregate updates.

### 21.3. Case C: HTTP Enrich p95 500ms, Quota 80 req/s

```text
CPU per item=5ms
API wait per item≈500ms
Each item uses 2 API requests
Remote API quota=80 req/s
Workers 20→40 gives more 429, useful throughput unchanged
```

**Conclusion:** I/O-rate-limited by an external API. Enforce a bounded global rate limit, valid caching/batch lookups, backoff with jitter, and idempotency. Adding CPU nodes cannot bypass the quota. If the workload allows, split the enrichment phase with staging so DB transactions are not held open while waiting on the API.

### 21.4. Case D: Thousands of Independent Small Files

```text
10,000 small files; read latency 80ms/file
CPU compute 1ms/file
Object storage can serve multiple parallel GETs
No strict ordering among files
```

**Conclusion:** I/O latency-bound with independent work units. Partition by **manifest file identities**, bounded parallel readers, and checkpoint by file/version. Try local partitioning first, then remote partitioning when network/I/O/storage capacity permits. Never shard files by raw byte ranges if the format does not support safe restarts.

### 21.5. Case E: 40 Partitions, 39 Done, 1 Hot Partition

```text
Completed partitions=39/40 (97.5%)
Remaining hot partition=3,000,000 rows
Hot partition rate=500 rows/s
Estimated remaining=100 minutes
7 workers idle
```

**Conclusion:** the bottleneck is **skew/serial ownership**, not necessarily raw CPU or I/O. When ranges are pinned per `JobInstance`, do not dynamically spawn new workers on that same scope. Optimize queries/indexes and design a better split plan for the **next run**, or design a sub-partitioning algorithm with an explicit new checkpoint protocol.

### 21.6. Case F: Fast Broker Requests, Manager Replies Pending

```text
Worker service p95=80ms
Broker request ready≈0
Manager pending replies rises
Reply listener queue age p95=5s
Business DB already committed many chunks
```

**Conclusion:** the reply channel or manager accounting is the bottleneck. Adding worker CPUs may simply dump more replies onto the queue. Instrument the reply handler, correlation map, Spring Integration channel type, and `JobRepository` metadata latency; protect the idempotent writer because timeouts do not prove rollbacks.

### 21.7. Case G: Scaling Workers from 8 to 16 Drops Throughput

```text
CPU cores allocated total: doubled
Useful throughput: 10,000→8,500 items/s
DB lock wait: 50ms→400ms
JDBC pool pending: 0→80
Broker redelivery: low
```

**Conclusion:** the bottleneck **shifted** to the DB, or extra concurrency amplified lock conflicts. Lower admission/concurrency and profile the DB; evaluate cost per useful operation so you never pick a configuration that is both pricier and slower.

### 21.8. Case H: High CPU Yet Low Useful Commits Due to GC

```text
CPU quota=8 cores, process CPU high
GC consumes 35% CPU time
Chunk size increased 200→5,000
Heap after GC near limit
DB acquire normal
```

**Conclusion:** CPU metrics look high while cycles produce little business output. Optimize allocations, chunk/payload sizes, caching, and heap/GC tuning. Adding threads increases heap pressure. Restore stable checkpoints whenever changing chunk strategies.

### 21.9. Case I: Parallel Flows Reading the Same DB Slow Both Down

```text
Flow A: 40 min sequential
Flow B: 30 min sequential
Expected parallel: <= 40 min
Observed parallel: 65 min
DB IO saturated, queries compete on same disks
```

**Conclusion:** Parallelism increased DB contention; "data independence" does not imply "resource independence." Cap concurrency, stagger schedules, perform data-local staging, or tune the I/O budget.

### 21.10. Case J: No Scaling Needed Because Source Ingestion Is the Ceiling

```text
Reader single endpoint=2,000 records/s max
Processor capacity=12,000 records/s
Writer capacity=10,000 records/s
Worker CPU under 20%
```

**Conclusion:** Adding CPU or remote chunks will not help. If the source allows snapshot partitioning, let remote workers read source ranges directly or use multi-reader staging. If the API enforces sequential cursors or global ordering, accept the source ceiling or change the source contract rather than introducing ordering-breaking concurrency.

## 22. Architecture Selection Must Pass Restart, Ordering, and Correctness Gates

Spring Batch's core purpose is not just fast processing, but **controlled recovery after failures**. Scaling multiplies execution contexts, transactions, in-flight requests, and crash points; therefore, an option that raises throughput while breaking checkpoints fails acceptance.

### 22.1. Three Identities to Keep Distinct

| Identity | Role | What must stay fixed |
| --- | --- | --- |
| **`JobInstance`** | Logical run keyed by job name + identifying `JobParameters` | Input snapshot/manifest and business output contract |
| **`StepExecution`/partition name** | Attempt/scope of a step in a job execution | Partition name, checkpoint/reader restart semantics |
| **Business operation ID** | One unique business effect | Stable across retries, rechunking, worker reassignment, restarts |

If a worker moves from local to remote or chunks are resized, the **business operation ID must not change** just because `JobExecutionId` or request message IDs changed. Conversely, a brand-new `JobInstance` may deliberately reprocess data per business policy; the target ledger must handle versioning or deduplication cleanly.

### 22.2. The Critical Crash Window

```text
Worker reads item → process → business database COMMIT
                                   |
                                   |  process crashes here
                                   V
No JobRepository checkpoint / no ChunkResponse / no broker ACK

Manager sees timeout or stale progress.
Business side effect may ALREADY exist.
```

This is why **"timeout ⇒ uncommitted" is a false inference**. When scaling remote chunking or partitioning, a request can be redelivered after a broker or JVM crash. If the writer blindly executes `balance += delta` again, data corrupts regardless of high CPU throughput.

### 22.3. Idempotency Ledger Inside the Same DB Transaction

Illustrative PostgreSQL tables **belonging to the application**, not Spring Batch:

```sql
CREATE TABLE batch_operation_ledger (
    run_manifest_id VARCHAR(120) NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    canonical_payload_hash VARCHAR(128) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_manifest_id, operation_id)
);

CREATE TABLE business_balance (
    account_id BIGINT PRIMARY KEY,
    balance_minor BIGINT NOT NULL
);
```

One transaction handling an operation:

```text
BEGIN
  INSERT ledger(runManifestId, businessOperationId, canonicalHash)
      ON CONFLICT DO NOTHING

  If inserted:
      UPDATE business_balance SET balance_minor = balance_minor + delta
      (same transaction)
  Else:
      Verify stored canonicalHash matches this operation;
      if it differs, FAIL/AUDIT
      else NO-OP duplicate
COMMIT
```

**The ledger marker and business side effect must share the same transaction**, or use an equivalent idempotency/outbox/compensation protocol when calling external APIs or separate databases. Having a unique index on the ledger yet updating the balance **before checking for conflict** is insufficient.

If `run_manifest_id` sits in the ledger PK, decide whether a brand-new run is permitted to apply the same event again. For payment events that must charge **at most once system-wide**, omit the run ID or use a globally unique business key. That contract cannot be inferred from Spring Batch.

### 22.4. Per-Partition Checkpointing

A partition's `ExecutionContext` might hold:

```text
input.snapshot = immutable-orders-v7
range.minInclusive = 250000
range.maxExclusive = 500000
reader.lastCommittedKey = 302199
```

On restart, **never change ranges, ordering, or snapshots** when worker images or concurrency change. If the source mutates mid-run, offset/page checkpoints may no longer point to the same records. Use immutable inputs or a meaningful source snapshot/watermark.

### 22.5. `PartitionNameProvider` and Fixed Partition Counts

Stable partition names let Spring Batch re-associate existing `StepExecution`s on restart. Yet if `gridSize` is treated as "re-slice into buckets matching current worker count on every rerun," the same `JobInstance` can get a different plan and different reader scopes.

In `FixedRangePartitioner`, `partitionCount` is the sealed logical plan while `gridSize` is only a scheduling hint. Production systems should persist a manifest with a plan version and fingerprint to **detect scope drift**, rather than trusting constructor arguments inside a new binary.

### 22.6. Ordering Is a Constraint Independent of CPU/IO

Suppose transactions sharing `accountId` must apply in event sequence. Two workers on the same account might burn 2x CPU yet corrupt order and balances if updates are non-commutative or validations depend on prior state.

Options:

- Key-based partition ownership per account; distinct accounts run in parallel.
- Global ordering via a single thread or serialized stage when business rules require it.
- Event logs/sequence numbers validating order, rejecting or requeueing out-of-order events per policy.
- Associative/commutative reductions only when the math truly permits.

**Never break ordering simply because an algorithm is classified as CPU-bound.** Being CPU-bound describes resource usage; it does not grant permission to violate business invariants.

## 23. Testing Selection and Recovery by Failure Mode

### 23.1. JUnit Test for Partition Coverage and Stable Naming

This test verifies **the logic of `FixedRangePartitioner`** from Section 14. It does not replace an integration test with `JobRepository`:

```java
// FixedRangePartitionerTest.java
package example.batch.scaling;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;
import static org.junit.jupiter.api.Assertions.*;

class FixedRangePartitionerTest {

    @Test
    void coversRangeWithoutOverlapAndKeepsNamesAcrossGridHints() {
        FixedRangePartitioner partitioner =
                new FixedRangePartitioner(0, 10, 4);

        Map<String, ExecutionContext> plan =
                partitioner.partition(8);

        assertEquals(4, plan.size());
        assertEquals(
                Set.of("partition0000", "partition0001",
                       "partition0002", "partition0003"),
                plan.keySet());
        assertEquals(partitioner.getPartitionNames(1),
                     partitioner.getPartitionNames(128));

        long expectedStart = 0L;
        for (ExecutionContext context : plan.values()) {
            assertEquals(expectedStart,
                    context.getLong("range.minInclusive"));
            long next =
                    context.getLong("range.maxExclusive");
            assertTrue(next > expectedStart);
            expectedStart = next;
        }
        assertEquals(10L, expectedStart);
    }
}
```

With real inputs, add tests for **non-contiguous source IDs**, duplicate/out-of-scope records, skew, restarts against a real `JobRepository`, and stale workers still alive after a network partition. Testing names and ranges alone does not prove the JDBC reader honors boundaries or the business ledger prevents duplicates.

### 23.2. CPU/I/O and Correctness Test Matrix

| Test | How to induce | Observe | Pass criteria |
| --- | --- | --- | --- |
| 1. Baseline | Single thread, stable input | CPU/wall, useful rate | All expected effects accounted |
| 2. CPU-heavy processor | Increase pure compute | CPU time, worker cores | CPU-boundedness clearly identified |
| 3. Low CPU quota | Lower container cores | Throttled time, throughput | Do not confuse throttling with DB wait |
| 4. Excess threads | 4→8→32 threads on 4 cores | Context switches, GC, useful rate | Knee point identified |
| 5. GC pressure | Large DTOs/allocations | GC CPU, heap, p99 | Do not misread GC as processor CPU need |
| 6. Small JDBC pool | Lower max connections | Hikari pending/acquire | Proper throttling/pool budget |
| 7. DB lock contention | Two partitions hit hot account | `pg` locks, commit latency | Never scale writers unboundedly |
| 8. Missing index | Reader query scans broadly | Query plan, read time | Source I/O bottleneck isolated |
| 9. Slow API | Inject 500ms latency | Wall vs. CPU, in-flight | Bounded concurrency maintained |
| 10. API 429 | Throttle downstream | Retries/backoff, useful rate | Respects quota, no retry storm |
| 11. Object storage burst | Many small files | Request age, bytes/s | Bounded readers/I/O budget |
| 12. Saturated network bandwidth | Large payload chunks | Network bytes, broker pending | Avoid remote chunking overhead |
| 13. Huge executor queue | Small core, large queue | Start delay, active/core | Do not confuse `maxPoolSize` with concurrency |
| 14. Executor rejected | Pool + queue full | Rejections vs. delivered | Tasks never silently dropped |
| 15. Partition skew | One range holds 90% of rows | Max partition time, ETA | Hot partition detected |
| 16. Partition overlap | Two scopes share IDs | Ledger duplicates/out-of-scope | Test fails/alerts, never accepted |
| 17. Contending parallel flows | Two steps hit same DB resource | DB waits, makespan | Resource sharing exposed |
| 18. Remote worker crash before commit | Kill worker mid-chunk | Rollback, retries, ledger | Zero partial bad effects |
| 19. Crash after business commit | Kill before reply/ACK | Redelivery/correlation | Zero double business effects |
| 20. Lost broker reply | Block reply channel | Pending, timeouts, ledger | Unknown outcomes reconciled |
| 21. Broker restart | Persistent request in-flight | RTO, redeliveries | Zero lost logical work |
| 22. `JobRepository` unavailable | Stop metadata DB | Checkpoints/restarts | Never reports false success |
| 23. DB async replica failover | Switch business DB primary | RPO gap, ledger | Repaired/reconciled cleanly |
| 24. Old worker still alive | Network partition + reassignment | Fencing epoch, scope ownership | Single owner or idempotent effect |
| 25. Checkpoint restart | Fail + restart same `JobInstance` | Context IDs, missing/duplicates | Resumes exact manifest |
| 26. Message schema change | Mixed manager/worker versions | Deserialization/reply errors | Wire/restart compatibility |
| 27. Long chunk | 15-min CPU loop before commit | Metadata stale, fresh heartbeat | Healthy worker not auto-killed |
| 28. Low-cardinality metrics | 10k partitions | Prometheus series budget | Monitoring never saturates |
| 29. Collector down | Stop telemetry exporter | Data freshness/missing data | Business job survives metrics outage |
| 30. Full end-to-end run | Production-like data and durability | Wall-clock + ledger + resources | Correct effects, meets SLO |

**Never inject faults into production queues or databases** just to probe limits. Use staging with synthetic data, isolated brokers/DBs, bounded blast radii, and post-test cleanup.

### 23.3. When a Performance Test Fails

If an experiment raising threads yields lower throughput:

1. Record offered, accepted, processed, and unique committed counts.
2. Gather CPU profiles, DB lock/acquire waits, queue ages, GC/heap, and broker replies.
3. Determine whether the bottleneck shifted or the producer isn't feeding enough work.
4. Repeat with the same input snapshot and controlled variables.
5. Revert configuration to baseline if neither SLA nor correctness improves.

If a failure test produces **duplicate or missing effects**, the configuration fails regardless of high speedup. Fix writer/ownership/recovery semantics before further tuning.

### 23.4. Exit Criteria for a Benchmark Run

```text
Inputs = immutable and fully enumerated
Execution plan = stable/manifest sealed
All accepted logical operations = outcome accounted
Missing operations = 0, except approved skips
Unexpected/duplicate business effects = 0
No orphan request/reply or unsafe old owner
JobRepository restart states are consistent
Performance report includes CPU/IO resource and p95/p99/errors
Final configuration has rollback and monitoring plan
```

**Never treat `BatchStatus.COMPLETED` alone as proof of exactly-once business effects** when databases, brokers, and external APIs have independent transaction boundaries.

## 24. Decision Runbook for Slow Jobs: Measure → Classify → Adjust

A runbook prevents "panic scaling." Every action must link to a **hypothesis, evidence, and rollback trigger**.

### 24.1. First 5 Minutes: Identify and Lock the Population

1. Identify `jobName`, `JobInstanceId`, `JobExecutionId`, `workerStepName`, and input manifest/snapshot.
2. Check the business deadline, **useful commits/s**, remaining operations, and critical-partition ETA—not just `READ_COUNT`.
3. Verify freshness of `JobRepository`, broker metrics, worker heartbeats, and ledger. If replica lag exists, never declare a worker stalled from a single timestamp.
4. Capture snapshots of CPU quota/throttling, process CPU, GC, Hikari active/pending, DB locks, executor queues, and broker ready/unacked/reply counts.
5. Note recent deploys/config changes: worker pods, `core/max/queueCapacity`, chunk size, DB pools, message schemas, and API quotas.

**Never** spin up 20 worker pods solely because CPU is 30% or queue depth > 0.

### 24.2. Minutes 5–15: Classify the Bottleneck

| Co-occurring signals | Primary classification | Next step |
| --- | --- | --- |
| High CPU time/item, cores saturated, DB/queues healthy | CPU compute-bound | Profile processor, benchmark cores/partitions |
| High CPU usage, yet GC burns large CPU share | JVM allocation/GC | Profile allocations, adjust chunk/payload sizes |
| High CPU throttling, host CPU looks low | CPU quota-limited | Inspect pod limits and node sizing |
| Low CPU, high Hikari pending, high DB locks | JDBC locking/acquire-bound | Throttle, inspect blockers and transactions |
| Low CPU, high HTTP p95 / 429s | External API I/O-bound | Global limiter, backoff, batching/caching |
| Low CPU, reader bytes/s flat at ceiling | Source/network bandwidth-bound | Check data locality / source capacity |
| Few active executor threads, high queue age | Executor queue config | Review core/max/queue policy |
| High broker ready/unacked, idle workers | Transport/delivery/consumer setup | Check prefetch and listener concurrency |
| Fast worker commits, high reply pending | Reply/manager-bound | Inspect reply flow, correlation, `JobRepository` |
| One partition holds most remaining work | Skew / serial ownership | Tune hot partition, redesign plan for next run |
| High retries, low unique commits | Retry storm / unknown commits | Classify errors, verify idempotency |
| Stale metadata yet fresh worker heartbeats | Long chunks / telemetry lag | Inspect thread states and commit budget |

If signals do not match one row cleanly, inspect **traces, thread dumps, and DB snapshots** and avoid premature conclusions. CPU-bound and I/O-bound behavior can occur **simultaneously** in different steps.

### 24.3. Minutes 15–30: Small, Reversible Interventions

**CPU-bound:**

- Increase cores or worker count **by one small step** if source, writer, and DB have headroom.
- On a single pod, raise local threads only up to effective core limits.
- Verify gains on **unique committed items** without raising GC or races.

**I/O-bound JDBC:**

- Cut outstanding tasks first if the DB is overloaded.
- Audit cluster-wide connection pools; raise pool size only when the DB genuinely has capacity.
- Partner with the DB owner to optimize SQL, indexes, locking, and transactions; avoid unapproved DDL during an incident.

**I/O-bound HTTP/object store:**

- Apply rate limiting, backoff, and jitter within downstream budgets.
- Leverage caching, deduplication, or bulk APIs where semantics allow.
- Enforce concurrency limits cluster-wide, not just per pod.

**Broker/reply-bound:**

- Inspect request/reply flows, prefetch, consumer concurrency, and pending correlations.
- Throttle the producer rate when the reply channel clogs.
- Never purge request/reply queues or auto-ACK early just to make graphs look clean.

### 24.4. When Tuning Fails to Help

After every canary or tuning step, compare:

```text
Before vs after:
  unique correct business commits/s
  job ETA and SLA margin
  CPU useful work / CPU throttled / GC
  DB active/pending/acquire/locks
  executor pending/rejected
  broker ready/unacked/reply pending
  retry/rollback/skip rates
  missing/duplicate effects
```

If useful commit rate fails to improve while DB/broker p99 or errors rise, **roll back concurrency** and re-evaluate your hypothesis. Never change chunk size, connection pool, partition count, and retry policy **all at once** if you want to know which change mattered.

### 24.5. Stop/Restart Is Not a Speedup Lever

If you must stop because the deadline cannot be met:

1. Never equate `JobOperator.stop(...)` returning with every worker having halted.
2. Wait for and verify `STOPPING→STOPPED` transitions, worker threads/processes, and remote in-flight state.
3. Confirm old owners are **fenced** and no longer writing to the same DB scope.
4. Verify `JobInstance` identifying parameters, input snapshot, partition names, and restart-compatible `ExecutionContext`.
5. Reconcile business commits that landed before the timeout/crash, especially under remote chunking.
6. Restart through the proper framework lifecycle; never mint a new `JobInstance` via `runTimestamp` merely to bypass state.

Never run manual SQL modifying `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` to force a restart. Metadata records transaction/checkpoint state and audit history, not a simple queue status flag.

### 24.6. Closing an Incident

Close only when:

- Business data outcomes are fully accounted for against the immutable input/manifest.
- An evidence-backed explanation covers the bottleneck and measured mitigation.
- Throughput/ETA has recovered or an approved business plan covers remaining work.
- Zero unsafe worker owners, unaccounted replies, unhandled DLQs, or missing/duplicate effects remain.
- Config versions, timeline, owners, follow-up tests, and rollback plans are documented.

## 25. Anti-Patterns When Choosing by CPU or I/O

| Anti-pattern | Problem | Right approach |
| --- | --- | --- |
| **CPU 20% ⇒ add 20 threads** | Workers may be blocked on DB/API, scheduler, or ordering | Measure CPU time, wall time, queues, and locks first |
| **CPU 100% ⇒ scale CPUs immediately** | GC, throttling, or busy-loops may be burning CPU | Run CPU profiler and check resource quotas |
| **`N_threads = cores × (1+wait/CPU)` everywhere** | Ignores DB pools, quotas, hot locks, ordering | Use as heuristic only, benchmark and cap by budgets |
| **Using Amdahl for exact forecasts** | Ignores broker, DB, GC, and coordination overhead | Treat strictly as an upper bound |
| **Summing span p99s into total p99** | Percentiles do not add or subtract linearly | Measure end-to-end per request |
| **Raising `maxPoolSize` with a huge queue** | Executors usually queue before spawning past core size | Understand `core → queue → max` |
| **Using `DiscardPolicy` to avoid queue stalls** | Silently drops work | Bounded admission + explicit reject/retry |
| **Seeing pool pending and raising Hikari max blindly** | Increases DB connection and lock pressure | Cluster-wide budget + SQL/lock analysis |
| **Adding workers when DB is already locked** | Raises waits, deadlocks, and rollbacks | Lower concurrency; fix data/keys/SQL |
| **Remote chunking is always best for CPU** | Manager reader and broker can bottleneck | Compare against remote partitioning per source topology |
| **Remote partitioning is always best for I/O** | DB/API quotas do not scale with pod count | Check resource budgets, source throughput, and headroom |
| **Partitioning by current pod count** | Restart plan breaks under autoscaling | Keep stable logical scopes per `JobInstance` |
| **Using `gridSize` as completion denominator** | Partitioner may emit a different entry count | Use sealed manifest / actual plan |
| **Splitting ranges without measuring skew** | One hot partition dictates makespan | Histogram / data-aware partitioning |
| **Changing partition bounds when a worker fails** | Overlaps/gaps, broken checkpoints | Versioned plan + fencing + controlled repair |
| **Sharing mutable reader across threads** | Races, lost/duplicate items | `@StepScope` partition readers or safe protocol |
| **Using synchronized reader expecting 16x** | Synchronized reads serialize input | Measure reader bottleneck and partition the source |
| **Changing `chunkSize` 200→10000 mid-incident** | Larger GC, locks, and replay windows | Test via controlled benchmarks and restart plans |
| **Calling HTTP inside long DB transactions** | Holds connections and locks during network waits | Durable staging, shorten TX where feasible |
| **`@Async` writer returning before commit** | Step checkpoints early, losing data on crash | Sync writer completion with transaction |
| **Broker queue depth = 0 ⇒ fast workers** | Messages may sit prefetched, unacked, or reply-pending | Track ready + unacked + age + replies |
| **Subtracting echo RTT p99 from real RTT for DB p99** | Different populations and distributions | Instrument spans within the same request |
| **Counting retries/deliveries as unique throughput** | Double-counts business operations | Stable operation IDs and ledger |
| **Assuming timeout ⇒ DB rollback** | Commit-before-reply-loss still occurs | Reconciliation / idempotent replay |
| **Job `COMPLETED` ⇒ all data intact** | External side effects or async failovers can drift | Manifest-to-ledger reconciliation |
| **Scaling concurrency in blue/green without checking old owner** | Duplicate partition ownership | Enforce fencing/leases at the resource |
| **Benchmarking only 100 rows** | Misses memory, DB, and broker saturation | Production-like distribution and steady runs |
| **Reading JVM CPU% without checking cgroup quota** | Misreads available headroom | Inspect CPU quota/throttling and process CPU |
| **Dropping timeouts/rejections from p99** | Survivorship bias | Report both completed and censored outcomes |
| **Putting `itemId`/`jobExecutionId` in metric tags** | Cardinality explosion | Bounded tags; drill down via logs/traces |
| **Changing five variables at once** | Impossible to attribute causal effect | One-variable A/B tests, manifest/runbook |
| **Adding resources without measuring cost per useful item** | Pricier scaling with flat throughput | Normalize by CPU-hours, DB cost, and valid commits |

### 25.1. Seven Challenge Questions Before Scaling

1. **Which boundary is slow**: reader, CPU processor, DB writer, executor queue, or broker/reply?
2. **Do you have both CPU time and wall time for that boundary**, or only container CPU%?
3. **What is the total resource budget** across all pods, DB connections, broker in-flight, and external API quotas?
4. **Are tasks truly independent** across data, ordering, transactions, and partition ownership?
5. **Does latency drop when concurrency rises**, or do queues and retries simply grow?
6. **Do restarts and failovers guarantee zero lost or duplicate effects**, including crashes after commit before reply?
7. **Does the new configuration improve cost/SLO meaningfully**, or merely make CPU utilization look prettier?

If key questions remain unanswered, treat scaling as a **bounded experiment**, not a production-wide rollout.

## 26. Checklist for Choosing Architecture by CPU or I/O

### 26.1. Define Workload and Targets

- [ ] Immutable input manifest/snapshot or clear source watermark/consistency contract exists.
- [ ] `jobName`, `JobInstance`/`JobExecution`, `StepExecution`, and business operation identities are defined.
- [ ] Throughput is defined as **unique correctly committed operations/s**, separate from attempts/deliveries.
- [ ] Business deadline, baseline wall-clock, cost budget, and acceptable p95/p99 latency are documented.
- [ ] Distinguished **compute-bound, JDBC-bound, network/API-bound, file/storage-bound, and broker/reply-bound**.
- [ ] Measured across at least two snapshots/windows rather than relying on one sample.
- [ ] Representative data covers bytes/item, items/chunk, file sizes, data skew, hot keys, and error rates.
- [ ] Where input requires strict ordering, immutable ordering boundaries are documented.

### 26.2. CPU Evidence

- [ ] CPU time/item or sampled CPU stacks identify processor, codec, and GC costs.
- [ ] Handler wall time is measured via monotonic clock within the same JVM.
- [ ] Container CPU quota, throttling, host contention, and allocated cores are captured.
- [ ] Confirmed whether `process CPU%` includes GC, networking, and logging/telemetry.
- [ ] Measured 1→2→4→8 threads (or across real cores), locating the knee/saturation point.
- [ ] Checked throughput with identical input and verified DB/source headroom.
- [ ] Optimized algorithms/allocations if CPU is 100% while useful compute share is low.
- [ ] No non-thread-safe mutable cursors, caches, or `ItemProcessor` state shared across worker threads.

### 26.3. I/O Evidence

- [ ] Hikari active/idle/pending/acquire latency tracked per `DataSource`.
- [ ] Total DB connections across all worker pods and manager fit inside budget with headroom.
- [ ] DB lock waits/blocking sessions, query plans, IOPS, and WAL/commit p95 measured when bottlenecks appear.
- [ ] Reader/source bytes/s, network RTT/bandwidth, and storage API throttling measured.
- [ ] External API rate limits, in-flight requests, 429/503s, p95/p99, and retries measured.
- [ ] Broker ready/unacked/prefetch and request/reply queues/correlation measured if using messaging.
- [ ] Executor `core`/`max`/`queueCapacity`, `activeCount`, oldest pending age, and rejected tasks measured.
- [ ] Queue time separated from service time; producer sends separated from broker persistence and worker DB commits.
- [ ] Bounded admission/backpressure enforced; threads never exceed downstream quotas.

### 26.4. Choose Spring Batch Topology

- [ ] Single-thread baseline captured for architectural comparison and restart semantics.
- [ ] Multi-threaded step used only when reader/writer/processor and checkpoints are sufficiently thread-safe.
- [ ] Parallel flows are genuinely **data-independent** and do not contend on a saturated shared resource.
- [ ] Local partitioning uses disjoint/stable ranges, `@StepScope` readers, and immutable partition names/contexts.
- [ ] Remote partitioning used when workers read the source directly and compute scale-out or data locality pays off.
- [ ] Remote chunking used when manager reader/transport/replies do not bottleneck and worker processing fits.
- [ ] Logical partition count is fixed by plan/manifest, never varied arbitrarily by replica count across restarts.
- [ ] Skew/hot partitions have optimization plans or redesigned partitioning for subsequent runs.
- [ ] Chunk size tuned against commit overhead, lock lifetime, GC/memory, and replay window.
- [ ] Worker threads, JDBC pools, broker consumers/prefetch, and global API limits are budgeted **cluster-wide**.
- [ ] When splitting CPU and I/O phases, durable intermediate state, schema/versioning, and recovery contracts exist.

### 26.5. Correctness, Retry/Restart, and Deployment

- [ ] Item and partition scope ownership verified before and after scaling.
- [ ] Writer carries a business operation ID stable across retries, rechunking, and restarts.
- [ ] Local DB ledger and business effect are atomic where possible; external side effects use idempotency/outbox/compensation.
- [ ] Tested crashes **before** and **after** business commits, especially lost replies/ACKs.
- [ ] `ExecutionContext` checkpoints, readers, and source ordering support restarting on the exact input snapshot.
- [ ] Never mint a new `JobInstance` with an identifying timestamp solely to force a restart.
- [ ] Remote old workers confirmed stopped/fenced before reassigning scopes.
- [ ] Outstanding broker requests/replies/DLQs are drained/reconciled, never purged.
- [ ] Mixed manager/worker versions have compatibility contracts for message schemas and checkpoints.
- [ ] Scale-down graceful shutdown and termination budgets cover active chunks/transactions.
- [ ] Post-run or post-recovery manifest-to-ledger reconciliation shows zero unexpected missing or duplicate effects.

### 26.6. Benchmarking and Operations

- [ ] Experiment manifest records code, framework/DB/broker versions, resources, parameters, and input snapshot.
- [ ] Tested warmup, steady-state, ramp-up, saturation, and drain with explicit stop conditions.
- [ ] Isolated CPU-only, reader-only, writer-only, and full business-path runs to pinpoint bottlenecks.
- [ ] Each run varies one primary factor or follows a predefined factorial design.
- [ ] Reports include p50/p95/p99, sample counts, timeouts, retries, rejections, and accepted/in-flight counts.
- [ ] Never add or subtract quantiles from different pipeline stages.
- [ ] Never hide unstarted or rejected work from reports.
- [ ] Tracked scaling efficiency, useful commits/core-hour, DB usage, broker cost, and SLA margin.
- [ ] Synthetic failure tests cover worker/DB/broker faults, stale owners, and reader checkpoints.
- [ ] Monitoring uses bounded cardinality and freshness without becoming a new bottleneck.
- [ ] Final configuration ships with canary steps, rollback thresholds, owners, and a slow-job runbook.

## 27. Summary: CPU or I/O Is a Measurement, Not a Permanent Label

**Choosing by CPU or I/O** is a decision grounded in **service demand, wait times, downstream capacity, correctness, and restart mechanics**. In Spring Batch:

1. **CPU-bound:** prioritize optimizing the processor, utilizing spare cores via a multi-threaded step or local partitioning, and scaling out via remote partitioning with stable scopes; consider remote chunking when the manager reader and messaging path have sufficient capacity.
2. **I/O-bound:** distinguish JDBC connection waits, DB locks/I/O, HTTP/API quotas, file/object storage, and broker queues/replies; use bounded concurrency to mask latency where headroom exists, without exceeding downstream capacity.
3. **Mixed:** measure each phase and evaluate separating resource pools, steps, or staging when payoff is proven; avoid holding DB transactions across network waits, and guard checkpoints across new boundaries.
4. **Skew/ordering:** a single hot partition or ordered business key can dictate makespan regardless of CPU cores or worker pods.
5. **Reliability:** adopt a configuration only when throughput measures **unique correct business output**, restarts/failovers recover with zero lost or duplicate data, and operational cost makes sense.

A rule to remember:

> **Never ask "how many threads should I use for CPU or I/O?" before knowing where the bottleneck lives. Ask "does adding one unit of resource or concurrency increase uniquely committed work—and at what cost and risk?"**

Armed with a baseline, decision matrix, load tests, and manifest-to-ledger reconciliation, operations teams can choose among single-process, multi-threaded step, parallel flows, local/remote partitioning, and remote chunking **based on evidence**, rather than picking whichever design runs the most workers.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, parallel flows, remote chunking, partitioning.
- [Spring Batch 5.2 — Multi-threaded Step](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#multithreadedStep) — `TaskExecutor` and reader/writer thread-safety notes.
- [Spring Batch 5.2 — Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#partitioning) — `Partitioner`, `PartitionHandler`, and restarts.
- [Spring Batch 5.2 — Late Binding / `@StepScope`](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html) — binding `stepExecutionContext` to readers/writers.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `JobInstance`/`JobExecution`/`StepExecution`, checkpoint metadata.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html) — `spring.batch.*` and Micrometer.
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html) — read/process/write transaction boundaries.
- [Spring Batch 5.2 — Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html) — transient errors and retry policies.
- [Spring Batch 5.2 — `TaskExecutorPartitionHandler` API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html) — local partition handling.
- [Spring Framework 6.2 — `ThreadPoolTaskExecutor` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html) — core/max/`queueCapacity`, lifecycle.
- [Java SE 17 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html) — CPU time per thread.
- [Java SE 17 — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — worker pool behavior and rejection.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — duration/latency histograms, percentiles.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — queue/concurrency gauges.
- [Spring Boot 3.4 — Metrics](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator, JVM, HikariCP, and Prometheus metrics.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#gear-configuration-knobs-baby) — pool budget, `maximumPoolSize`, `connectionTimeout`.
- [PostgreSQL — Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html) — `pg_stat_activity`, `pg_stat_database`, DB waits.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — lock contention/deadlocks.
- [PostgreSQL — `pg_blocking_pids`](https://www.postgresql.org/docs/current/functions-info.html) — blocking transactions.
- [Spring Integration — Messaging Channels](https://docs.spring.io/spring-integration/reference/channel.html) — direct/queue/executor channels and asynchronous handoffs.
