# Long-Running Soak Testing for Spring Batch Scaling

## Learning Objectives

A Spring Batch job processes its first 20 million records in 45 minutes with strong throughput and low p95 chunk latency. Yet after 18 continuous hours of operation, worker RAM climbs steadily, queues accumulate millions of extra items, the connection pool runs dry, `JobRepository` bloats, and one worker restart causes several partitions to process twice. **A short benchmark proved the system starts fast; it never proved the system stays stable over time.**

**Soak testing** (endurance testing) runs the pipeline **long enough under a realistic workload model** to expose cumulative degradation: memory/thread/connection leaks, queue drift, database bloat, lock contention, GC/latency degradation, disk exhaustion, broker lag, broken checkpoints/restarts, and business data discrepancies.

This lesson belongs to the **Performance testing** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module covers scaling Spring Batch on large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models—while measuring bottlenecks, preserving thread safety, handling retries/restarts, operating jobs, and choosing architectures fitted to real CPU, memory, database, broker, and worker capacity.

After this lesson, you will be able to:

- Distinguish soak tests from load, stress, spike, and capacity tests.
- Build a **workload model**, warm-up/steady-state windows, representative inputs, and key/partition distributions.
- Set PASS/FAIL thresholds for useful throughput, backlog, latency, GC, RAM, connection pools, metadata, and data correctness.
- Track slow memory leaks via **post-GC baselines**, rather than single point-in-time heap values.
- Inspect thread safety, pool exhaustion, `JobRepository` growth, database WAL/bloat, and queue drift over many hours.
- Configure runs with Spring Batch 5.x and Micrometer/Actuator without distorting measurements via excessive instrumentation overhead.
- Incorporate fault injection, restarts/rollbacks, redelivery, and validation while separating baseline from recovery.
- Design 8/24/48/72-hour test scenarios, compare before/after concurrency changes, and build an analytical runbook.
- Reconcile business outcomes before concluding a system is **fast, durable, and accurate**.

## 1. What Questions Does a Soak Test Answer?

A 15-minute test can show a configuration handles 12,000 items/s under relatively ideal conditions. A soak test asks further:

- After 12 hours, does throughput hold steady or decay hour by hour?
- Under a steady arrival rate, does queue backlog grow unboundedly?
- Does heap after **comparable full/major GCs** creep upward?
- Do thread counts, file descriptors, connections, and direct memory accumulate?
- Does database commit latency climb due to WAL, autovacuum, or index/metadata growth?
- Does `JobRepository` hold up across thousands of `StepExecutions`, retries, and restarts?
- Do remote workers sustain request/reply throughput as broker redeliveries and consumer lag build?
- Does a hot partition create tail latency that drags out overall `JobExecution` duration?
- Does the system recover cleanly after a worker kill, DB failover, or broker outage?
- Can you prove zero missing or duplicate data after 24 hours and after restarts?

**The goal is not running long for its own sake**, but proving **operational and business invariants** hold under conditions that emerge over time.

## 2. Distinguishing Soak, Load, Stress, Spike, and Chaos Tests

| Test Type | Primary Varying Factor | Core Question |
| --- | --- | --- |
| **Load test** | Expected load over a relatively short window | Does it meet latency/throughput targets? |
| **Capacity test** | Controlled load escalation | How high can load go before breaching SLAs? |
| **Stress test** | Load past threshold/saturation | How does the system degrade and shed/reject load? |
| **Spike test** | Sudden load surge and drop | Can queues, pools, and recovery absorb bursts? |
| **Soak/endurance** | **Time** under representative workload | Do leaks, backlogs, or tail degradation accumulate? |
| **Chaos/fault injection** | Intentional dependency/worker failures | Does it recover accurately after faults? |
| **Recovery test** | Restart from checkpoint and reconcile | Does it resume cleanly within deadline? |

These test types can be combined, but keep **error-free baseline soak** separate from **scheduled-fault soak** so degradation causes aren't conflated.

For example, a 5-minute broker outage during a soak deliberately builds backlog. A rising queue-length line during those 5 minutes **is not proof of a memory leak**; check whether the queue drains once the broker recovers and arrivals return to target.

## 3. Not Every Batch Job Runs Continuously for 24 Hours

Spring Batch typically processes **bounded inputs**, terminating when data ends. To soak for 24–72 hours, construct a representative workload **without warping semantics**.

Three execution patterns work well:

1. **One very large `JobExecution`:** a workload large enough to run for the target duration; ideal for spotting drift inside readers/writers, memory, brokers, and partition tails. Avoid artificial infinite loops if production runs 20–60 minutes.
2. **A sequence of periodic `JobInstances`:** launch consecutive jobs via scheduler to expose `JobRepository`/history buildup, inter-job resource cleanup, cache leaks, and connection pool reuse.
3. **Concurrent scheduled jobs:** simulate overlapping business periods/workloads sharing databases, executors, brokers, and object storage; ideal for catching cross-job contention.

**Soak topology must mimic the real lifecycle.** A job that runs 30 minutes every hour should be soak-tested via multiple sequential runs—never replace the reader with `while(true)` inside one `StepExecution`, which skips `JobInstance` creation, Step close/reopen, scheduler overlaps, and metadata growth.

### How Long Should a Soak Run?

Duration depends on suspected leak cycles, retention/TTL, autoscaling, DB checkpoint/vacuum cadences, traffic cycles, and budget. For example, 8 hours screens obvious issues, 24 hours spans a full daily cycle, and 48–72 hours catches slow leaks or periodic maintenance interactions. **There is no universal rule that "72 hours is always enough"**; if a bug triggers only after weekly cleanup, cover that cycle or apply controlled acceleration.

## 4. Workload Model: What Input Is Representative?

A workload of 10 million identical rows caches trivially and avoids hot keys, making it **unrepresentative** of production.

Define upfront:

| Data Dimension | Example |
| --- | --- |
| Volume | 12–50 million events/`JobInstance`; multiple scheduled instances |
| Record size | p50 2 KiB, p99 128 KiB; include outliers |
| Key cardinality | Many unique keys, a hot-key cluster, version collisions |
| Partition skew | Select partitions carrying 2–4× average data |
| Business transforms | CPU parsing, enrichment/DB lookups, validation, serialization |
| Read/write ratio | Number of SELECT, UPDATE, INSERT ops per record |
| Rejects/skips | Realistic rates of invalid rows, duplicates, and malformed inputs |
| Retries | Realistic transient deadlock/network rates or dedicated fault injection |
| External I/O | Broker confirm latency, HTTP rate limits, file/object storage |
| Schedule | Arrival rates, peak hours, overlapping jobs, recovery windows |
| Data lifecycle | TTL, cleanup, `JobRepository` history, outbox/inbox retention |

Include valid records, rejected records, duplicate deliveries, and outlier payloads. Using `id = 1..N` with empty payloads measures write speed for a toy workload that misses real serialization, index contention, and GC allocation pressure.

### Lock Source Snapshots and Versions

Whenever a soak tests restarts, inputs must be **immutable** per `sourceVersion`/cutoff. Never run workers for 20 hours against a file path that upstream overwrites and claim checkpoints are safe.

## 5. Open vs. Closed Workloads: Separate Arrival Rate from Concurrency

With queued or brokered systems, two load-generation styles behave differently:

- **Open model:** producer emits items/jobs at a defined **arrival rate** independent of how fast the system processes. If service rate drops, backlog grows.
- **Closed model:** holds active clients/requests/jobs fixed; producer emits the next item only after the previous finishes. When service slows down, input rate drops automatically.

Closed tests mask overload because submission slows alongside latency. With queue-backed remote chunking, document explicitly whether the producer experiences backpressure when queues fill.

### Three Rates to Measure Separately

\[
\lambda = \text{arrival rate (items/s)}
\]
\[
\mu = \text{sustainable committed processing rate (items/s)}
\]
\[
\Delta Q \approx (\lambda-\mu)\Delta t
\]

The queue drift formula is an **approximation when there are no drops, retries/duplicates are accounted for statistically, and backlog saturates service**. If `\lambda > \mu` persists, queues grow even if worker CPU and heap look fine initially.

**Never substitute "messages consumed/s" for useful business throughput:** retries and redeliveries can inflate broker delivery rates while very few unique records commit.

## 6. Phases of a Credible Soak Test

~~~mermaid
flowchart LR
    P["Preflight: env + dataset"] --> W["Warm-up"]
    W --> B["Steady baseline"]
    B --> L["Long steady soak"]
    L --> F["Optional controlled faults"]
    F --> R["Recovery + drain"]
    R --> V["Data validation"]
    V --> A["Analysis & report"]
~~~

Time allocation example:

| Phase | Illustrative Duration | Purpose |
| --- | --- | --- |
| Preflight | Pre-run | Verify versions, resource quotas, dashboards |
| Warm-up | 15–45 minutes | Warm JIT, caches, connection pools, query plans |
| Baseline | 30–60 minutes | Record baseline throughput and resource envelope |
| Steady soak | 8–48 hours | Measure drift under representative workload |
| Fault window | 15–60 minutes | Planned worker kill / broker outage / DB failover |
| Recovery | Until backlog drains | Measure MTTR, checkpoints, duplicate handling |
| Validation | Scaled to data size | Full count, key, and side-effect reconciliation |
| Report | Post-test | PASS/FAIL verdict with evidence and caveats |

These minutes/hours are **planning examples**, not Spring Batch defaults. Exclude warm-up from steady-state means when analyzing hot memory slopes, while keeping warm-up traces to spot startup leaks.

## 7. Test Environments Must Preserve Long-Term Failure Drivers

For meaningful results, match:

- Java runtime/JVM flags, Spring Batch/Spring Boot versions, and real configs.
- CPU cores, memory limits, container cgroups, and GC algorithm.
- DB engine/version, schemas, indexes, transaction isolation, and pool sizes.
- Broker partition/queue counts, durability/ACKs, consumer prefetch, and quotas.
- Worker count, executor types, chunk size, grid size, and retry/skip policies.
- Storage throughput/latency, IOPS, fsync, and object-store semantics.
- Telemetry sampling, tag cardinality, and exporter overhead.
- Production-like business key volumes and distributions.
- `JobRepository` isolation and history growth.
- Upstream/downstream rate limits, schema versions, and backpressure.

### Isolation and Safe Data

- Use dedicated test tenants/namespaces; never let replay tests send real payments or emails.
- If shaping data from production, mask/minimize PII and honor data access controls.
- Route external side effects to reliable sandboxes while preserving production-like latency.
- Never use a production database if load or fault injection could lose data or impact users.

**A 48-hour soak on a laptop or empty schema rarely hits the same bottlenecks** as 24 worker JVMs against a production PostgreSQL with rich indexes and WAL pressure.

## 8. Budget Resources Cluster-Wide

Example configuration:

~~~text
Worker JVMs:                  8
TaskExecutor max threads/JVM: 12
Hikari max pool/JVM:          16
Manager pool:                 12
Publisher pool:               10
Database connection budget:  180 (after reserving for other systems)
~~~

Worker JDBC pools alone cap at `8 × 16 = 128` connections, excluding manager, publisher, admin, monitoring, and internal DB overhead. Expected max sum is `128 + 12 + 10 = 150`, leaving 30 nominal headroom **if all pools hit the same DB and those are hard maxes**. In practice, inspect separate pools for `JobRepository`, transaction managers, and third parties.

### Avoid Evaluating One Worker in Isolation

One worker using 60% heap and 20% CPU does not mean 8→32 workers scales linearly. DB locks, connection caps, broker quotas, and I/O bandwidth are shared constraints.

**Cluster budgets matter more than pretty concurrency numbers.** Measure incremental gain as the 9th, 10th, ... worker joins, and pull back once useful throughput stops rising.

## 9. Lock PASS/FAIL Criteria Before Running

Never declare a soak successful simply because "it didn't crash" or the job ended `COMPLETED`.

Illustrative acceptance contract:

| Criterion | Example Measurable Threshold | Condition |
| --- | --- | --- |
| Useful throughput | ≥ 8,000 unique commits/s steady average | Per contract and measurement method |
| Window drift | ≤ 10% drop from baseline to late stable hours | Excluding dedicated fault windows |
| Queue backlog | Zero upward trend when `\lambda < \mu` | Under steady-state conditions |
| p99 chunk latency | `p99 < 3s` at baseline workload | Identical bucket/histogram config |
| Heap after GC | No positive drift exceeding budget | Per GC/heap class |
| Non-heap/direct | Bounded, no unbounded climb | Per process/container |
| JDBC active connections | Not pinned continuously at pool max | Aside from explained bursts |
| Threads/FDs | Plateau post-warm-up | Zero monotonic leak |
| DB WAL/disk | Growth bounded by retention/drain policy | No disk exhaustion |
| `JobRepository` | Query/commit latency within budget | Under accumulated history |
| Business correctness | Unintended missing/duplicates = 0 | Full-scope reconciliation |
| Recovery | Restart, drain, publish within SLO | Within defined fault windows |

**All thresholds above are examples.** Tailor to real data and SLAs rather than applying one template across every batch service.

### Define Measurement Windows Explicitly

If a brief retry storm hits every 5 minutes, overall mean throughput can still look high. Measure **windowed throughput** (e.g., 1/5/15-minute windows), p95/p99, partition tails, and error rates—never just a 24-hour grand total.

## 10. Pre-Soak Baseline: Measure Accurately with Evidence

Run a short stable test on the **exact same configuration** to lock down:

- Useful throughput and latency distributions.
- Per-JVM and cluster-wide CPU utilization.
- Allocation rate, GC time, and post-GC heap occupancy.
- Direct/native memory, thread counts, and file descriptors.
- Connection pool active/idle/pending counts and wait times.
- DB query plans, latency, locks, WAL, and checkpoints.
- Broker send/confirm latency and queue/consumer lag.
- Read/write IOPS and output file sizes/throughput.
- `JobRepository` `StepExecution` create/update/commit latency.
- Business input/output counts and baseline reject/duplicate rates.

Archive a **run manifest** recording source commit, Java flags, container image digest, config values, test dataset identity, resource quotas, start/end timestamps, telemetry setup, and dashboard links.

### Why Baselines Must Match Environments

A soak running new code on a hot DB with 6 months of metadata cannot be compared directly against an old baseline on an empty DB without controlling differences. Use **A/B or matched before–after profiles**, repeating runs when environmental noise is high.

## 11. Warm-Up: JIT, Caches, and Connection Pools

Warm-up shifts several behaviors:

- JVM JIT compilation and class loading.
- Entity, SQL, prepared-statement, and DB plan caches.
- HikariCP pool initialization and DB connection setup.
- OS page cache, filesystem caches, and broker page caches.
- Spring bean initialization and Job/Step startup.
- Compression and serialization library initialization.

Measuring memory slope from minute 0 can mistake initial class/cache loading for a leak. Conversely, skipping warm-up checks can miss an **unbounded cache** growing with every `JobInstance`.

### Picking the Steady-State Start Mark

Do not pick "minute 30" on faith. Check when heap occupancy **after comparable GCs**, windowed throughput, connection counts, and cache hit rates stabilize, and record that steady-state start mark explicitly.

## 12. Useful Throughput ≠ Processing Attempt Counts

Batch systems often report:

- Rising `readCount`.
- Rising `writeCount`.
- Rising broker `messages_consumed_total`.
- High DB QPS.
- High retry attempts.

Yet **useful throughput** is **unique business operations successfully committed and reconciled** per unit time under contract.

Example:

~~~text
Raw broker deliveries:   15,000 messages/s
Duplicates/redelivery:    3,000 messages/s
Business records commit: 11,500 records/s
Business validation fail:   500 records/s
Useful throughput:       11,000 records/s
~~~

Never assume `useful = writeCount` when one item produces multiple DB operations, deduplication no-ops occur, or writers trigger non-transactional side effects.

### Conditional Formula

\[
R_{\mathrm{useful}} =
\frac{N_{\mathrm{unique,\ validated\ committed}}}
{\Delta t_{\mathrm{steady}}}
\]

Numerator data should come from business ledgers/reconciliation or duplicate-safe counters. If no ledger exists, label figures explicitly as **estimates** with documented limitations.

## 13. Backlog Drift Signals a Failing Soak

Suppose a producer emits `\lambda = 10,000` events/s while consumers sustainably commit `\mu = 9,500` unique events/s:

\[
\Delta Q \approx (10,000 - 9,500)
\times 3,600 = 1,800,000\ \text{events/hour}
\]

Over 24 hours, theoretical backlog climbs by roughly **43.2 million events** if rates hold with zero drops or caps. The job hasn't crashed, yet the pipeline is **unsustainable**.

### Three Queue Shapes

~~~text
A. Plateau:
   backlog rises during warm-up then flattens
   → Likely reached steady state.

B. Linear upward:
   backlog climbs steadily for hours
   → Arrival > sustainable drain or downstream degraded.

C. Sawtooth:
   backlog grows at peak then drains off-peak
   → Evaluate full cycle, peak storage, and SLAs.
~~~

Never inspect queue depth only at soak end: if the run ends off-peak, peak-hour SLA violations in `oldest message age` stay hidden. Track **oldest message age**, queue depth time series, retries/DLQs, and business output delay.

**A "zero-error soak with endlessly growing backlog" normally fails operational SLOs**, unless a batch window explicitly plans for queued peaks that drain on schedule.

## 14. Heap Leaks: Watch the Post-GC Floor, Not Only Peaks

In a healthy JVM, used heap forms a sawtooth as objects allocate and GC reclaims them. Climbing heap right before GC **does not prove a memory leak**.

~~~text
Heap used (illustrative)

Normal:          /|    /|    /|    /|
                / |   / |   / |   / |
               /  |__/  |__/  |__/  |__

Suspect leak:    /|      /|       /|
                / |     / |      / |
               /  |____/  |_____/  |____
                 rising floor after comparable GCs
~~~

### What to Measure

- `jvm.memory.used` and `jvm.memory.committed` per memory pool.
- Heap occupancy **after comparable GCs** across multiple timestamps.
- `jvm.gc.pause` count, total pause time, and latency distribution when properly instrumented.
- Allocation rate and old-gen/live-set estimates.
- Container RSS/working set, memory limit, and `OOMKill` counts.
- Heap histograms/dumps via authorized, data-safe procedures.

Never force `System.gc()` mid-benchmark and treat it as normal runtime behavior. Heap dumps can cause stop-the-world pauses, grow huge, and contain PII—budget disk space and restrict access.

### Is Growing Cache Always a Leak?

A cache populating hot keys until reaching a plateau is not necessarily a leak. Yet a cache keyed by unbounded unique keys will still OOM without a max size, TTL, and eviction policy. Soaks must prove **boundedness** across multiple business periods rather than only hunting unreachable references.

## 15. Quantifying Memory Leak Slopes

One way to estimate slope is taking **comparable post-GC** points or windowed lows in steady state:

\[
s=\frac{H_2-H_1}{t_2-t_1}
\]

`H` is bytes retained post-GC and `t` is elapsed time, typically giving `s` in MiB/hour.

Example:

~~~text
T =  2 hours: post-GC live heap ≈ 1.8 GiB
T =  8 hours: post-GC live heap ≈ 2.1 GiB
T = 14 hours: post-GC live heap ≈ 2.4 GiB

Slope ≈ 0.05 GiB/h = 51.2 MiB/h
~~~

With 1.5 GiB headroom left, rough extrapolation yields:

\[
T_{\mathrm{headroom}}\approx
\frac{1.5\ \mathrm{GiB}}
{0.05\ \mathrm{GiB/hour}}=30\ \mathrm{hours}
\]

This is an **illustrative estimate, not a deterministic forecast**. GC algorithms, traffic mixes, caches, batch cycles, and native memory shift slopes; check multiple windows alongside confidence and noise.

### Fair Comparisons

- Keep workload mix and worker counts identical across compared windows.
- Never compare pre-GC heap to post-GC heap.
- If a periodic cleanup runs every 6 hours, span enough cycles.
- Containers can `OOMKill` before hitting Java heap max if native headroom runs out.

## 16. Non-Heap, Direct Memory, Metaspace, and RSS

Soaks can fail even when Java heap charts look flat. Native/non-heap drivers include:

- Metaspace, dynamic class loading, and proxies.
- Thread stacks as thread count climbs.
- Direct `ByteBuffer`s, Netty/network buffers.
- JNI, native compression/TLS, and native allocators.
- Memory-mapped files, native caches, and JIT code cache.
- OS/container memory accounting outside Java heap.

| Resource | Observation Source |
| --- | --- |
| Heap | `MemoryPoolMXBean`, Micrometer JVM meters |
| Metaspace | JVM non-heap pools / class-loading metrics |
| Direct buffers | `BufferPoolMXBean` / library metrics |
| Native RSS | Process RSS / cgroup metrics |
| Thread stacks | Live / peak thread counts |
| Container memory | Working set, memory limit, OOM events |
| GC | Pauses, CPU overhead, allocation rate |

**`-Xmx=4GiB` inside a 4 GiB container limit can starve** native memory. Budget overhead explicitly rather than calling an `OOMKill` a "JVM leak" while Java heap used looks low.

If suspecting a native leak, use `jcmd VM.native_memory` with Native Memory Tracking enabled, process RSS, and an approved profiler—recording profiler overhead in the soak report.

## 17. GC Pressure and Creeping Tail Latency

GC hurts performance through:

- High allocation rates triggering constant GC cycles.
- Large live sets making each GC scan heavier.
- Old-gen pressure or rising concurrent GC CPU.
- Worker pauses causing DB transaction delays, broker ACK timeouts, or queue backlogs.
- Mean throughput staying steady while p99 chunk latency breaches SLAs.

Hypothetical progression:

~~~text
Hour 1:  p99 chunk 1.5 s, GC overhead  2%
Hour 8:  p99 chunk 2.0 s, GC overhead  4%
Hour 16: p99 chunk 4.5 s, GC overhead 12%
Hour 24: p99 chunk 9.0 s, GC overhead 21%
~~~

Never declare GC the root cause solely because two charts climb together; rising DB/IO latency also keeps objects alive longer and strains heap.

Diagnosis:

1. Align chunk p99, GC pauses, DB query/commit latency, broker ACKs, and CPU throttling on one timeline.
2. Inspect allocation hotspots and caches.
3. Compare post-GC heap against native RSS.
4. Review chunk size, reader/writer buffering, and retries.
5. Run controlled A/B tests changing one configuration axis at a time.

Simply bumping `-Xmx` does not cure an unbounded leak over time.

## 18. Thread Leaks and Executor Queues Across Many JobInstances

Thread sources include `ThreadPoolTaskExecutor`, partition managers/workers, broker listeners, JDBC pools, schedulers, HTTP clients, async callbacks, and exporters.

If each `JobInstance` creates an unclosed executor, a 500-`JobInstance` soak catches a thread leak that a single long-running Step misses completely.

Monitor:

- Live threads, peak threads, and `WAITING`/`BLOCKED`/`RUNNABLE` states.
- Executor `activeCount`, `poolSize`, `queueSize`, and rejected tasks.
- Time-in-queue and controlled thread dumps.
- Open `ThreadLocal` / MDC cleanup across lifecycles.
- Threads surviving after `JobInstances` reach `COMPLETED`.

### Unbounded Queues Mask Overload

An executor with 8 worker threads and an unbounded queue can make CPU look calm while pending work grows endlessly until heap runs out. Enforce bounded queues/admission and watch **queue age**, not active thread count alone.

Raising max threads once the DB connection pool is saturated simply creates more threads **waiting for connections**.

## 19. JDBC Connection Pools: Active, Idle, Pending, and Timeouts

Slow leaks sometimes exhaust pools only after hours.

| Suggested Metric | Meaning |
| --- | --- |
| `hikaricp.connections.active` | Connections currently borrowed |
| `hikaricp.connections.idle` | Idle connections |
| `hikaricp.connections.pending` | Threads waiting to borrow |
| `hikaricp.connections.timeout` | Connection acquisition timeouts |
| `hikaricp.connections.acquire` | Time spent waiting to acquire |
| `hikaricp.connections.usage` | Time connections stay borrowed |
| `hikaricp.connections.creation` | Connection creation latency |

Exact metric names and availability depend on HikariCP, Micrometer, and exporter versions—verify on live endpoints.

~~~text
00:00 active=4,  idle=12, pending=0
04:00 active=7,  idle=9,  pending=0
12:00 active=13, idle=3,  pending=1
18:00 active=16, idle=0,  pending=20
19:00 connection acquisition timeouts climbing
~~~

Rising `active` counts can stem from **slow queries holding connections longer**, not necessarily missing `close()` calls. Compare `usage` duration, DB wait events, transaction age, and query plans to tell leaks apart from saturation.

With 12 worker JVMs each capped at 20 connections, workers alone can request **240 connections**, excluding manager, `JobRepository`, publishers, and monitoring. Soaks must measure **cluster-wide totals**, not just one "healthy" worker.

## 20. PostgreSQL: Long Transactions, Locks, WAL, and Autovacuum

Databases are a very common source of cumulative soak degradation:

- Long-running transactions pin MVCC snapshots, blocking cleanup.
- Dead tuples and index bloat grow after millions of `UPDATE`s.
- WAL generation outpaces archival or replica drain.
- Autovacuum falls behind.
- Checkpoints/IOPS pressure push commit latency higher.
- Hot-row locks intensify when multiple partitions update shared keys.
- Pool saturation triggers retry storms.
- `JobRepository` metadata writes contend on DB I/O.

### Read-Only SQL to Inspect Transaction Ages

~~~sql
SELECT
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions,
    MAX(now() - xact_start) AS oldest_transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

`xact_start` may be `NULL`; this query is a point-in-time snapshot, so collect it as a time series. With proper DB privileges, also check `pg_stat_database`, locks, WAL/archive/replication lag, query latency, and autovacuum.

### SQL to Inspect Dead Tuple Estimates

~~~sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    autovacuum_count
FROM pg_stat_user_tables
WHERE relname IN (
    'orders', 'outbox_event',
    'batch_job_execution', 'batch_step_execution'
)
ORDER BY n_dead_tup DESC;
~~~

Table names are illustrative and may differ from your schema/prefixes. `n_dead_tup` is a **statistical estimate**, not an exact count. Never run `VACUUM FULL` or invasive maintenance in production solely off one chart without DBA review.

## 21. Chunk Size and Transaction Boundaries in Soaks

Chunk size simultaneously affects commit overhead, `ItemStream` checkpoints, DB lock hold times, buffered item counts, rollback/retry cost, latency, and graceful shutdown responsiveness.

~~~mermaid
flowchart LR
    R["Read N items"] --> P["Process N"]
    P --> W["Write N"]
    W --> C["Chunk transaction COMMIT"]
    C --> S["Checkpoint + next chunk"]
~~~

This is a logical model; metadata/business DB commits and writer buffering depend on your `JobRepository`, transaction manager, and configuration.

| Chunk Size | Worker Threads | Hypothesis to Test |
| ---: | ---: | --- |
| 100 | 4 | Is commit overhead high? |
| 500 | 8 | Balanced throughput vs. heap? |
| 1,000 | 8 | Are retries and pool waits acceptable? |
| 2,000 | 16 | Do DB locks and p99 commit latency spike? |
| 5,000 | 16 | Are buffer and rollback costs excessive? |

Values are **illustrative**, not universal defaults. In multi-hour soaks, large chunks combined with continuous `UPDATE`s can collide with DB autovacuum/checkpoint cycles, producing latency drift invisible in 15-minute benchmarks.

Never change chunk size, thread count, pool size, and broker prefetch together and attribute throughput changes to one knob.

## 22. JobRepository Metadata Growth Across Thousands of Executions

Spring Batch stores `JobInstances`, `JobExecutions`, `StepExecutions`, and `ExecutionContexts` for restarts and checkpoints. Across many sequential `JobInstances`:

- Partitioning spawns tens or hundreds of `StepExecutions` per job.
- Oversized `ExecutionContexts` serialize and update repeatedly.
- History listing and execution creation queries slow down gradually.
- Table/index bloat and WAL volume climb.
- Metadata DB pools contend with business DB workloads.
- Unbounded retention can exhaust disk.

Running 200 job instances daily with 40 worker partitions each generates:

\[
200\times40=8,000\ \mathrm{StepExecutions/day}
\]

Excluding manager steps, restarts, and extra `StepExecution` attempts.

### What to Watch

- `BATCH_*` table and index sizes before/after, and growth per `JobInstance`.
- Checkpoint/metadata write p95/p99.
- Query latency once `JobRepository` holds deep history.
- Restarts from snapshot/chunk checkpoints against a history-heavy DB.
- Cleanup jobs never deleting state needed for active restarts or audits.
- Count and byte size of serialized `ExecutionContext` entries.

**Never store millions of business IDs inside `ExecutionContext`.** For large state, point to immutable manifests/partition metadata and business ledgers per contract—never crudely wipe `BATCH_*` tables just to make charts look fast.

## 23. Remote Partitioning: Tail Partitions Dominate Overall Job Time

If 24 partitions dispatch yet one holds hot keys:

~~~text
P00–P20: 24–31 minutes
P21    : 45 minutes
P22    : 70 minutes
P23    : 245 minutes
~~~

Job duration follows the **tail partition**, not the median. Across multi-cycle soaks, stragglers spill into the next cycle, pinning executor slots, DB locks, or correlation state.

Measure:

- Duration p50/p95/p99/max per logical partition.
- Outstanding partitions and oldest in-progress age.
- Queue wait before worker execution begins.
- Per-partition read/write/retry/rollback counts.
- Hot-key ranges, SQL waits, and transaction durations.
- Manager wait time after the final worker finishes.

`PartitionNames` must remain stable across restarts—never use hostnames as logical identities. When a manager times out, an old worker may still be committing; never re-dispatch the same partition until ownership is resolved.

**A proper soak verifies source ranges and business correctness after restarts**, not just `StepExecutions` `COMPLETED` counts.

## 24. Remote Chunking: Queue Age, Reply Retention, and Prefetch

Remote chunking sends chunk requests from manager through a broker to workers and collects replies. Over hours, issues emerge:

- Manager emits faster than workers commit, inflating request backlog.
- Large prefetch pins many chunks in worker heap.
- Reply aggregators retain state indefinitely if replies go missing.
- Broker redeliveries rise due to timeouts or GC pauses.
- DLQ/retry queues lack proper retention or alerting.
- ACKing before DB commit loses effects; ACKing after commit opens duplicate windows.
- Bloated correlation headers add per-message memory overhead.

Suggested metrics:

~~~text
manager.chunk_sent_rate
worker.unique_chunk_committed_rate
broker.request_depth
broker.request_oldest_age
broker.reply_depth
manager.outstanding_chunk_requests
worker.redelivery_count
worker.db_commit_latency
~~~

These names **are not built-ins**. Chunk request count does not equal business record count, as each chunk carries multiple items.

Never raise prefetch indefinitely just to make the broker queue look empty, as that merely shifts backlog into worker JVM heap until OOM. Track **total in-flight chunks and memory per chunk**.

## 25. Accounting for Retries, Skips, and Duplicates Across Restarts

A one-to-one pipeline partitions inputs into four disjoint sets:

\[
N_\mathrm{input}
=N_\mathrm{accepted}
+N_\mathrm{filtered}
+N_\mathrm{rejected}
+N_\mathrm{duplicatesSuppressed}
\]

And when each accepted unique input produces one output:

\[
N_\mathrm{outputExpected}=N_\mathrm{accepted}
\]

These buckets must be mutually exclusive and exhaustive over inputs; one-to-many or aggregating pipelines define matching invariants.

### Why `StepExecution` Counters Are Insufficient

Items can be re-read, re-processed, and re-written across rollbacks, restarts, and redeliveries. Execution `readCount` and `writeCount` do not automatically equal **unique business effects**. Verify via stable business IDs, source versions, full output diffs, and idempotent ledgers.

Soaks must track:

- Attempts/s, retries/s, and unique committed records/s.
- Skips, rejects, and duplicate suppressions per phase.
- DLQ age/counts and poison events.
- Missing, extra, or mismatched business keys = 0 when contractually required.
- Zero duplicate external API/event/file effects after restarts.
- Never silently dropping data to hit target throughput.

## 26. File/Object Storage and Temp Disk Exhaustion

File workers consume file descriptors, buffers, compression state, temp files, multipart uploads, staging attempts, manifests, and IOPS. Soaks can run out of disk from logs, sort/merge spills, failed attempts, or throttled object uploads even while CPU and heap look healthy.

| Resource | Signal to Monitor |
| --- | --- |
| Free disk / inodes | Enough space for temp spills and retries? |
| Open file descriptors | Any file or socket leaks? |
| Temp directory bytes | Growing external sort/merge spills? |
| Orphaned staging attempts | Cleanup missing failed runs? |
| Object store latency / errors | Are upload calls getting throttled? |
| Validated / published output | Any partial dataset exposed prematurely? |
| Merge backlog / age | Is publication lagging behind merges? |

**Never purge staging directories blindly by age:** an active `JobInstance` may need files for restart/reconciliation, and audits may retain failed attempts. Base cleanup on run state plus retention policy.

## 27. Heap Backlog vs. Memory Reference Leaks

When `arrival rate > processing rate`, objects in executor/consumer queues live longer and heap climbs with backlog even without any code reference leak.

Diagnosis:

1. Plot queue depth/age alongside post-GC heap on the same timeline.
2. In the test environment, pause or throttle the producer cleanly.
3. Let queues drain; observe whether live heap returns to its plateau.
4. If queues empty while heap keeps climbing across `JobInstances`, inspect caches, `ThreadLocal`s, and listeners.
5. Use an approved heap histogram/profiler to trace retention roots.
6. Never clear queues by silently dropping messages and claim PASS.

Common accumulation causes: `Future` callbacks retaining payloads, non-expiring reply correlation groups, uncleaned listener maps, uncleared `ThreadLocal`s, unclosed `ResultSet`/HTTP response/file streams, exceptions holding large payloads, and unbounded retry queues.

**A "zero-queue" test passes only when business counts and DLQ contracts still hold**, not because work was discarded.

## 28. Micrometer/Actuator: Scoped Collection Without Overhead

Spring Boot Actuator and Micrometer expose JVM memory/GC, process/system metrics, HikariCP, and application metrics; Spring Batch adds observations/metrics depending on version and integration.

Example Spring Boot properties:

~~~properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.metrics.tags.application=spring-batch-soak
management.tracing.sampling.probability=0.1
~~~

This is **illustrative only and omits security configuration**:

- Prometheus endpoints need the matching registry; never expose Actuator publicly.
- `0.1` sampling is hypothetical, not a safe/optimal default.
- Measure log/tracing/profiling overhead and document telemetry settings in the test manifest.
- Check actual exported metric names and tag formats on endpoints rather than guessing from examples.
- Never put dynamic business IDs, `jobExecutionId`, or every `partitionName` into high-cardinality metric tags.

**JVM metrics never prove business correctness.** Pair `unique_committed` metrics with business ledgers and output reconciliation.

## 29. Java: Measuring Chunk Callback Duration with Micrometer

Java 17 / Spring Batch 5.x example using `ThreadLocal` so concurrent chunk threads don't overwrite each other's start times.

~~~java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class ChunkDurationMetrics
        implements ChunkListener {

    private final ThreadLocal<Long> startNanos =
            new ThreadLocal<>();

    private final Timer successTimer;
    private final Timer errorTimer;

    public ChunkDurationMetrics(MeterRegistry registry) {
        successTimer = Timer.builder("batch.chunk.duration")
                .tag("outcome", "success")
                .register(registry);
        errorTimer = Timer.builder("batch.chunk.duration")
                .tag("outcome", "error")
                .register(registry);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        startNanos.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        recordAndClear(successTimer);
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        recordAndClear(errorTimer);
    }

    private void recordAndClear(Timer timer) {
        Long start = startNanos.get();
        startNanos.remove();

        if (start != null) {
            long elapsed = System.nanoTime() - start;
            if (elapsed >= 0) {
                timer.record(elapsed, TimeUnit.NANOSECONDS);
            }
        }
    }
}
~~~

### Example Limitations

- The listener times callback elapsed duration without splitting reader/processor/writer, queue wait, or broker ACKs.
- Processes killed by `SIGKILL`/`OOMKill` skip error callbacks; a `Timer` cannot act as a business completion ledger.
- `ThreadLocal.remove()` prevents retaining references across reused executor threads.
- When a Step is stopped, verify callback behavior in a version-matched integration test.
- `System.nanoTime()` measures durations only—never substitute it for `Instant` audit timestamps.
- If the framework already exports a similar meter, avoid name collisions or double counting.
- Tags here use only low-cardinality `outcome`; never attach per-run `businessKey` or `JobExecutionId`.

## 30. Histograms and p99: Never Average Percentiles

Mean chunk latency can look healthy even while select chunks hit 20-second DB locks. Collect p95/p99 from histograms with proper buckets.

- Histogram buckets determine estimated p99 accuracy.
- Never average per-worker p99 values to produce cluster p99.
- Aggregate histogram bucket counters properly before computing quantiles.
- Windows with few samples produce noisy p99 estimates; always show sample counts.
- Compare A/B runs using identical latency buckets, sampling, and workload profiles.

Illustrative PromQL when an exporter exposes matching histogram metrics:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(batch_chunk_duration_seconds_bucket[5m])
  )
)
~~~

Micrometer `Timer` needs distribution histogram configuration enabled to emit bucket series. **This metric name is illustrative only**—inspect your actual registry output directly.

## 31. Soak Reports Require Synchronized Time Series

Dashboards should align:

- Useful throughput across 1/5/15-minute windows.
- p50/p95/p99 chunk, step, and partition durations.
- Post-GC heap, allocation rate, GC pauses, and CPU overhead.
- Container RSS, memory limit, OOM/restarts, and CPU throttling.
- Thread counts, executor queue depth/age, and rejected tasks.
- HikariCP active/pending/timeout/connection usage.
- DB transaction age, lock waits, query/commit latency, WAL, and autovacuum.
- `JobRepository` metadata size and checkpoint/write latency.
- Broker request/reply queue age/depth, redeliveries, and DLQs.
- File descriptor counts, staging/temp disk usage, and object-store latency.
- Business reconciliation counts and publication state.
- Timeline markers for autoscaling, deploys, backups, and fault injections.

**A shared timeline reveals causal chains.** For example, DB locks rise at 10:00, chunk p99 spikes at 10:05, broker queues back up at 10:10, and heap grows at 10:20. Looking at heap alone at 10:20 could misdiagnose a memory leak.

## 32. Load Generators and Instrumentation Consume Resources Too

Running a generator on worker nodes can steal CPU/network and create artificial bottlenecks. Per-item logging, 100% tracing, and continuous profiling can slow the system far below production speeds.

Safeguards:

1. Separate generators from workers whenever production separates them.
2. Measure target arrival rate vs. actual delivered rate.
3. Track generator CPU, network, disk, and errors separately.
4. Benchmark tracing, logging, and profiling overhead.
5. Use low-overhead sampling and low-cardinality labels.
6. Never log per-record payloads or PII.
7. Enable heavy profiling strictly in planned, authorized windows.
8. Record metric backend gaps and failed scrapes—never treat missing metrics as zero.

**If a generator aimed at 10,000/s only delivers 7,000/s, passing at 7,000/s does not prove 10,000/s capacity.**

## 33. Report Clean Soaks and Recovery Soaks Separately

**Clean soak:** representative workload with no intentional dependency kills; focuses on slow leaks, backlogs, GC/DB drift, and throughput decay.

**Recovery soak:** controlled fault injections (worker kill, broker disconnect, DB outage, pod restart) testing MTTR, queue drainage, checkpoints, duplicate prevention, and state cleanup.

Example schedule:

~~~text
H+00:00   Warm-up begins
H+00:45   Enter steady state
H+08:00   Kill one worker JVM
H+08:10   Restore capacity
H+14:00   Broker unavailable 3 minutes
H+14:03   Broker reconnects
H+18:00   Add DB acquisition delay 60 seconds
H+18:01   Restore DB
H+22:00   Restart manager with ownership check
H+24:00   Stop arrivals, drain queues, reconcile
~~~

This is a **lab schedule**, never to be run directly against production.

When fault windows exist, never enforce steady-state throughput thresholds right while a dependency is down; define **separate recovery acceptance criteria**. After broker recovery, backlog must drain within deadline, resources must settle back to plateaus, and data reconciliation must PASS.

## 34. Multi-Hour Restarts: Checkpoints and Business Idempotency

A worker can die **after the business DB commits yet before `JobRepository` updates its checkpoint** when resources aren't bound in one atomic transaction:

~~~text
Chunk C100 committed business state
Worker JVM died before metadata checkpoint
Restart on the same JobInstance re-reads C100
Writer may be invoked again
~~~

Post-restart reconciliation must prove:

- `JobInstance` and identifying `JobParameters` stayed unchanged.
- Input source snapshots/versions and partition ranges stayed intact.
- `ExecutionContext`/`ItemStream` checkpoints restored properly.
- Stable business event IDs, unique constraints/version guards, or ledgers prevented duplicates.
- Old remote workers stopped touching the partition before new workers started.
- File writers never appended partial failed attempts into final files.
- Outbox/consumer inboxes protected against redelivered messages.
- Business records were never silently skipped when retry budgets ran out.

**A `JobExecution COMPLETED` status after restart does not prove zero missing or duplicate records.** Verify business ledgers, source inventories, output manifests, and external effects.

## 35. Long-Running Fault Injection Matrix

| Fault | Framework / Resource Expectation | Data Correctness Evidence |
| --- | --- | --- |
| Kill worker before chunk commit | Rollback/retry per policy | Zero lost or duplicated business effects |
| Kill worker after business commit | Metadata may be stale | Idempotent replay |
| Manager timeout before worker reply | Worker may still be running | Never dispatch duplicate owners |
| Broker publish ACK unknown | Possible redelivery | Consumer deduplication |
| Brief broker outage | Backlog builds per policy | Drains within SLO |
| DB pool exhausted | Bounded backpressure | Zero retry storms or silent skips |
| WAL/archive lag | Disk/replica lag grows | Alerting and resource guardrails |
| Object upload timeout | Partial staging object | Manifest gate blocks publication |
| `JobRepository` outage | Checkpoint/metadata failure | Reconcile DB vs. metadata |
| Worker `OOMKill` | Pod/JVM restarted | State cleanup and idempotency |
| Pause producer | Queue drains | Post-GC heap returns to plateau |
| Long GC pause | Chunk p99/timeouts spike | Redeliveries handled safely |
| Slow downstream API | Pending work stays budgeted | No unbounded queues |
| Concurrent cleanup | Old attempts purged per policy | Restart evidence preserved |

**Never treat recovery as PASS solely because pods turned `READY` again.** Verification must cover `JobRepository`, business effects, drained backlogs, and accurate output publication/side effects.

### Fault Injections Need Explicit Boundaries

Each fault should log `injectedAt`, `recoveredAt`, `expectedImpact`, `maxDrainTime`, and `reconciliationScope`. If a fault blinds observability, fail the test and keep artifacts for investigation rather than assuming a pass.

## 36. Calculating Post-Outage Backlog Drain Time

Suppose the broker recovers with backlog `B_0 = 3,600,000` events. The producer continues emitting `\lambda = 8,000` events/s while workers process `\mu = 12,000` useful events/s:

\[
R_\mathrm{drain}=\mu-\lambda=4,000\ \mathrm{events/s}
\]

\[
T_\mathrm{drain}\approx\frac{B_0}{\mu-\lambda}
=\frac{3,600,000}{4,000}=900\ \mathrm{s}
=15\ \mathrm{minutes}
\]

This is an **estimate under steady rates** with zero poison messages and no backlog-induced capacity loss. If `\mu \leq \lambda`, backlog never drains at those rates—raise sustainable throughput or throttle arrivals.

### Measure Actual Drain

Monitor oldest message age, queue depth, unique commits/s, and DLQs. Under deep backlogs, DB hot rows or container memory/GC can drag `\mu` down, pushing actual drain time past forecasts.

A recovery soak succeeds only by **meeting drain time targets and business integrity**, not merely racking up millions of deliveries.

## 37. Running Sequential JobInstances to Catch Lifecycle Leaks

A single 24-hour `JobInstance` can miss bugs where each job opens an unclosed executor, client, or cache. For production jobs running 30 minutes every hour, simulate sequence `D1..D500`:

~~~text
Cycle 001: launch D001 -> complete -> validate
Cycle 002: launch D002 -> complete -> validate
...
Cycle 500: launch D500 -> complete -> validate
~~~

After each cycle, sample metrics at **identical lifecycle points** (e.g., after Step close, checkpoint commit, and cleanup):

- Post-GC heap and native RSS.
- Thread and FD counts.
- DB pool active/idle/pending.
- Broker consumers/producers and open channels.
- Temp disk and staging artifacts.
- `JobRepository` table/index sizes and query latency.
- Unique Micrometer time-series count.

Leaking 2 threads per job adds roughly 1,000 threads over 500 cycles; even if every `JobExecution` finishes `COMPLETED`, the system is **unsustainable**.

### Avoid Telemetry Leaks

Minting a `jobExecutionId` meter tag per job grows cardinality across all 500 cycles. That is an **observability design leak**, not necessarily a business code bug—monitor metrics registry and exporter memory too.

## 38. Repeated Stop/Restarts: Testing State Cleanup

Some bugs surface only when lifecycles are interrupted:

- Repeated worker stop/restarts.
- Broker consumer reconnects and rebalances.
- `ItemStream` reader/writer reopen/close cycles.
- Partition manager timeouts and remote worker ownership handoffs.
- Scheduler rollovers when the prior period is still running.
- JDBC connection invalidation and refresh.
- Cleanup tasks racing with checkpoints.

Example sequence:

~~~text
Run D1: COMPLETE
Run D2: FAIL checkpoint K -> RESTART -> COMPLETE
Run D3: STOPPED checkpoint K2 -> RESTART -> COMPLETE
Run D4: broker reconnect + worker replacement -> COMPLETE
Run D5: overlapping period policy tested -> COMPLETE
~~~

Track old/new `JobExecution` IDs alongside constant `JobInstance` identity, source snapshots, and business key/version diffs. **Never append random identifying `run.id` values** to force launches; that creates a new `JobInstance` instead of testing checkpoint recovery.

### Detecting Residual State

If active threads or consumer subscriptions creep upward after each restart and fail to drop when idle, leftover listeners or tasks remain. Soaks need **post-cleanup** baselines, not just `RUNNING` resource peaks.

## 39. Autoscaling and Mid-Soak Worker Count Changes

Production may autoscale worker JVMs/pods when queue depth climbs. Soaks should verify:

- Scale-out never breaches DB `max_connections` or broker quotas.
- Scale-in never kills a worker between business commit and checkpoint without recovery.
- Partition ownership is never handed to two JVMs at once.
- In-flight chunks/requests drain cleanly or redeliver duplicate-safely.
- Job managers and reply aggregators never lose state when worker counts shift.
- CPU throttling doesn't spike and degrade p99 latency.
- Batch metadata from terminated workers reconciles cleanly.

### Scale-Out Does Not Always Increase Throughput

If broker or DB IOPS is already maxed out, adding 20 workers simply piles threads onto connection pool wait queues rather than committing more unique events. Compare throughput before/after scaling across identical **source input records**, never CPU averages alone.

### Test Scale-In with Backpressure

As replicas scale down, `\mu` drops. If open workloads keep emitting `\lambda`, `Q` climbs. Measure backlog growth rate and manager admission policies rather than waiting for OOM.

## 40. Analyzing Drift Using Windows Instead of Whole-Run Averages

Suppose a 24-hour run splits into 24 one-hour windows. Compare:

- Mean/median throughput of hours 2–4 (post-warm-up).
- Mean/median throughput of hours 20–22 (before faults/final drain).
- p99 latency, queue age, post-GC heap, and connection usage across the same windows.
- Upward/downward slopes and stability after accounting for valid noise.

A simple drift calculation:

\[
\mathrm{throughputDriftPct}
=100\times
\frac{R_\mathrm{late}-R_\mathrm{early}}
{R_\mathrm{early}}
\]

With `R_early = 10,000/s` and `R_late = 8,800/s`:

\[
\mathrm{drift}=-12\%
\]

An example `-10%` FAIL threshold is breached, assuming matched workloads, availability, and trustworthy metric sampling.

### Never Cherry-Pick Windows

Lock early/late windows **before the test** or via a fixed selection rule. Picking the two prettiest hours invalidates results. Report fault/recovery windows separately while keeping them visible in the full timeline.

### Confidence and Repetitions

Run-to-run noise comes from schedulers, CPU overcommit, DB maintenance, cloud noisy neighbors, and caches. Confirm borderline regressions with controlled reruns/A-B comparisons rather than trusting one chart.

## 41. Root-Cause Workflow When a Metric Degrades Gradually

Diagnostic table:

| Symptom | First Hypothesis | How to Verify |
| --- | --- | --- |
| Post-GC heap climbs, queue steady | Cache, listener, or reference retention | Heap histogram/dump, map sizes |
| Heap climbs alongside queue | Producer > consumer / backpressure | Pause producer, watch queue drain |
| RSS climbs, heap flat | Direct/native buffers, thread stacks | NMT/`BufferPoolMXBean`, thread counts |
| GC pauses climb, high allocation | Object churn, chunk buffering | Allocation profiler |
| Hikari active rises, usage duration rises | Slow DB queries/transactions | `pg_stat_activity`, SQL latency |
| Hikari pending rises while DB idle | Pool sizing, leak, or dead connections | Borrow timeouts, lease stacks |
| DB locks rise alongside chunk p99 | Hot-key contention | Wait events, key/partition mapping |
| WAL/disk grows unboundedly | Archival/retention/replica lag | WAL metrics, archives, slots |
| `JobRepository` latency climbs over runs | Metadata growth / index bloat | Table sizes, query plans |
| Broker oldest age climbs | Downstream slower than arrivals | Arrival vs. useful service rate |
| Reply groups grow | Missing replies / aggregator retention | Correlation state, timeouts |
| FD count climbs | Unclosed streams/sockets | Process FD table, resource lifecycles |
| Throughput drops after scale-out | Shared DB/broker contention | Load A/B with capped workers |

**Method:** inspect timeline → find the earliest degrading metric → gather independent evidence → change one config/code point → re-run equivalent workload. Never tweak five knobs at once and credit one of them.

## 42. Case Study: 72 Hours, 80 Million Records/Day

An order pipeline uses Spring Batch to normalize events, write PostgreSQL + outbox, and publish downstream via Kafka. Illustrative workload:

~~~text
Worker JVMs           : 8
Threads per JVM       : 12
Chunk size            : 500
DB pool per worker    : 16
Broker partitions     : 24
Source                 : immutable daily snapshots
Daily volume          : 80,000,000 logical records
Test duration         : 72 hours
Expected daily jobs   : 1 per business day
~~~

To finish 80 million records within 6 hours, ideal minimum throughput is:

\[
R_\mathrm{required}
=\frac{80,000,000}{6\times3,600}
\approx 3,704\ \mathrm{records/s}
\]

This is a lower bound **before overhead**. If validation/publication take time inside a 6-hour end-to-end SLA, processing itself must run faster.

### First Soak Run: Seemingly Minor Regression

| Metric | Hour 2 | Hour 30 | Hour 70 |
| --- | ---: | ---: | ---: |
| Useful throughput | 7,900/s | 7,500/s | 6,100/s |
| Post-GC live heap/worker | 1.4 GiB | 1.9 GiB | 2.8 GiB |
| Broker oldest age | 8s | 40s | 370s |
| Hikari pending | 0 | 2 | 19 |
| Chunk p99 | 1.2s | 2.5s | 9.0s |
| Reconciled missing keys | 0 | 0 | 0 |

**Hypothetical numbers.** Zero data was lost, yet throughput fell, queue lag surged, and memory/connection pressure worsened—so **the soak FAILS sustainability**.

### Root-Cause Analysis

A `StepExecutionListener` cached `JobExecution` objects and input payloads inside a singleton map keyed by run ID without clearing entries at job completion. Meanwhile, DB `UPDATE`s on hot rows stretched Hikari usage durations, backing up broker queues as workers blocked.

Charts often reflect multiple root causes, not only a Java leak. Separate:

1. Heap retained objects: listener map growing per run.
2. DB lock hotspots: query plans and row keys.
3. Queue age: arrival vs. committed processing.
4. Correctness: passing correctness alone does not pass performance.

### Second Soak After Fixes

Replace the map with a bounded cache/lifecycle cleanup, tune partition affinity for hot keys, and cap in-flight queues. Re-run **identical source mix, 72 hours, identical worker/DB/broker budgets** and compare early vs. late windows. PASS only when memory/queue slopes, latency/throughput SLAs, resource caps, and business reconciliation all pass.

**Case study takeaway:** a pipeline can process 80 million daily records accurately yet remain **unsustainable** if latency, backlog, or resource footprint grows unboundedly. Soak testing proves when scaling is genuinely sustainable.

## 43. Runbook When a Soak Begins Degrading

A short, ordered runbook prevents corrupting an ongoing experiment mid-flight.

**Step 1 — Mark the incident timestamp.** Log `runId`, source snapshot, version/config, UTC timestamp, and which metric breached. Never silently tweak configs mid-run.

**Step 2 — Classify the drift.** Dropping throughput, growing queue, climbing heap, climbing native RSS, Hikari pending, DB locks, broker lag, `JobRepository`, or FDs/temp disk?

**Step 3 — Align the timeline.** Find the earliest degrading signal; check fault events, background DB maintenance, autoscale events, and source mix shifts.

**Step 4 — Verify the generator.** Is actual arrival rate holding at target? A throttled producer can make consumer metrics look falsely calm.

**Step 5 — Inspect shared resources.** Worker CPU/memory, DB connections/locks/WAL, broker quotas, and storage I/O—never look only at JVM heap.

**Step 6 — Protect data correctness.** Check ledger/accepted/rejected/duplicate counts, output checksums, `JobRepository` consistency, and DLQs; never purge backlog to relieve pressure and call it recovery.

**Step 7 — Capture proportional evidence.** Collect heap histograms, thread dumps, and DB query plans per policy with bounded overhead, preserving timestamps and source identities.

**Step 8 — Decide action.** In emergencies, halt arrivals cleanly and recover per runbook; in scientific baselines, keep config intact until evidence is collected and stop criteria fire.

**Step 9 — Launch a fresh controlled experiment.** Vary a single parameter (chunk size, pool/queue cap, cache TTL, partition affinity) with identical workload and telemetry to compare.

**Step 10 — Record verdict.** Assign `PASS`/`FAIL`/`INCONCLUSIVE` against locked thresholds, noting test-environment limits and fault windows.

### Intentional Stop Criteria

Abort early on repeated container `OOMKill`s, near-full disk/WAL, impact on shared environments, data-safety threats, or breached resource guardrails. **Early aborts are `FAIL` or `INCONCLUSIVE` depending on cause—never `PASS` simply because 24 hours weren't reached.**

## 44. Soak Sign-Off Report: An Auditable Declaration

Reports need more than dashboard screenshots—they require **full reproducibility metadata**:

~~~json
{
  "reportSchemaVersion": 1,
  "runId": "orders-soak-2026-11-26-r1",
  "module": "SPRING_BATCH_SCALING_OPERATIONS",
  "testType": "SOAK_WITH_CONTROLLED_FAULTS",
  "targetDurationHours": 72,
  "actualDurationHours": 72,
  "warmupMinutes": 45,
  "workload": {
    "sourceManifestId": "input-v17",
    "dailyLogicalRecords": 80000000,
    "maxArrivalPerSecond": 10000,
    "businessModel": "accepted-dedup-rejected-accounted"
  },
  "topology": {
    "workerJvmCount": 8,
    "threadsPerWorker": 12,
    "chunkSize": 500,
    "jdbcPoolPerWorker": 16
  },
  "observations": {
    "earlyUsefulThroughput": 7900,
    "lateUsefulThroughput": 7800,
    "oldestQueueAgeSecondsMax": 38,
    "unexplainedHeapSlopeMiBPerHour": 0,
    "businessKeyMissing": 0,
    "businessKeyUnexpected": 0,
    "businessValueMismatches": 0
  },
  "recovery": {
    "workerRestartObserved": true,
    "backlogDrainedWithinSlo": true
  },
  "verdict": "PASS",
  "evidence": {
    "dashboardRunRef": "observability-dash-run-r1",
    "jobRepositorySnapshotRef": "jobrepo-evidence-r1",
    "reconciliationReportRef": "reconcile-r1"
  }
}
~~~

This JSON is **illustrative only**, not an actual run report. A `PASS` verdict is valid only after every acceptance check executes; `unexplainedHeapSlope = 0` needs a stated measurement method and confidence interval, not a default placeholder. In clean soaks, mark recovery fields `not-applicable` rather than assuming `PASS`.

### Additional Details to Include

- Git commit/image digest, JDK, Spring Batch/Boot, and GC settings.
- Database version, isolation, indexes, and `JobRepository` schema.
- Kafka/RabbitMQ topology, broker durability/quotas, and consumers.
- Dataset cardinality, skew, record size distribution, and rejection profile.
- Complete observation windows and sample counts.
- Errors, OOMs, failed checkpoints, and cancelled executions.
- Per-step/partition tail durations and publication delay age.
- Exact fault injection timestamps, observed MTTR, and drain trajectories.
- QA/benchmark limitations, approvals, and data retention policies.

**A reproducible, auditable report** beats an impressive throughput number lacking source, config, and business-effect proof.

## 45. Automated Gates for CI, Nightly, and Pre-Release

72-hour soaks are expensive and unsuitable for every commit. Tier your test gates:

| Tier | Cadence | What It Catches |
| --- | --- | --- |
| Unit / perf microbench | Every major change | Parsers, mappers, allocation hotspots |
| Short integration load | CI / periodic | Throughput regressions, retry/rollback correctness |
| 2–4 hour mini-soak | Nightly or pre-large merge | Obvious thread/connection/queue leaks |
| 8–24 hour soak | Periodic / pre-release | Daily cycles, metadata growth |
| 48–72 hour soak | Major scaling or milestone releases | Slow leaks, long recovery windows |
| Fault/recovery rehearsal | Risk-based schedule | Restarts, broker/DB outages, backpressure |

This is an **organizational model**, not a rigid calendar. If workloads depend on weekly cleanup/rotation, span that cycle or build a provably equivalent accelerated test.

### Avoid Overly Naive Gates

A reliable automated gate checks more than:

~~~text
exitCode = 0
AND averageThroughput >= target
~~~

It verifies:

~~~text
runDuration >= requiredDuration
AND generatorTargetReached
AND steadyWindowCoverage >= threshold
AND usefulThroughputWithinSlo
AND p99LatencyWithinSlo
AND noUnboundedQueueOrResourceDrift
AND noUnresolvedOOMOrPoolExhaustion
AND recoveryScenariosPass
AND businessReconciliationPass
~~~

Field names represent application acceptance-policy pseudocode, not Spring Batch APIs.

If telemetry drops for 8 hours or the generator misses its arrival target, the verdict is **`INCONCLUSIVE`**, never `PASS`. If the test aborts early on OOM or full disk, safety guardrails mark it **`FAIL`**.

## 46. Dangerous Misconceptions in Soak Testing

| Misconception | Reality |
| --- | --- |
| "Running 24 hours without crashing equals PASS." | Backlog, RAM, WAL, or p99 latency may have grown unboundedly. |
| "One 24-hour `JobExecution` equals 500 short jobs." | Misses inter-`JobInstance` cleanup and equivalent metadata growth. |
| "Rising heap used proves a memory leak." | Could be backlog, caches, or warm-up; check post-GC trends and roots. |
| "Flat heap means no OOM." | Native RSS, direct buffers, threads, and cgroup limits can still OOMKill. |
| "Zero post-GC slope in one window means safe." | Need multiple windows, load cycles, and retention budgets. |
| "Adding workers always boosts throughput." | DB locks, I/O, or broker quotas may cap capacity. |
| "Low queue length means enough consumer capacity." | Closed models throttle arrivals automatically. |
| "Mean latency suffices." | Tail p99, oldest age, and partition skew can still breach SLAs. |
| "Averaging worker p99s gives cluster p99." | Invalid quantile math. |
| "High Hikari active count always means a leak." | Slow queries and locks also hold connections long. |
| "`JobRepository` metadata never affects throughput." | Thousands of `StepExecutions`/checkpoints add I/O and index cost. |
| "Retries raise successful throughput." | Retry attempts do not equal unique committed work. |
| "Broker consumed count equals business count." | Redeliveries and duplicates inflate counters. |
| "Raising prefetch to empty the broker queue is good." | Backlog may simply move into worker JVM heap. |
| "Partitions equal to threads is optimal." | Tail skew, I/O, and connection budgets govern optimum. |
| "Staging files can be deleted once Step is `COMPLETED`." | Validation, restarts, and forensics may still need them. |
| "Chunk rollback undoes external APIs/files." | Out-of-transaction side effects do not auto-rollback. |
| "Job `COMPLETED` proves zero duplicates." | Needs business ledgers and key multiset diffs. |
| "Testing directly on production DB is most accurate." | Faults and load can harm users; use isolated safe environments/limits. |
| "10k/s generator target means 10k/s delivered." | Measure actual delivered rate and generator errors. |
| "Sampled traces audit every action." | Tracing never replaces durable audits or business proof. |
| "An hour of missing metrics means healthy." | Data gaps must be treated as unknown/inconclusive. |
| "Changing 6 knobs at once and rerunning is tuning." | Impossible to identify root cause. |
| "One clean run proves all conditions." | Noise, DST, retention/cleanup, and burst cycles may go untested. |

## 47. Production-Ready Checklist for Long Soaks

### Planning and Workload

- [ ] Clearly chose single long-running job, sequential jobs, or overlapping jobs.
- [ ] Immutable input sources/versions and business data contract locked.
- [ ] Workload captures key cardinality, payload sizes, skew, rejects, and duplicates.
- [ ] Open vs. closed arrival model explicitly documented.
- [ ] Target arrival rate verified and measured at the generator.
- [ ] Baseline captured on identical version, resources, and topology.
- [ ] Warm-up and steady-state windows defined with explicit criteria.
- [ ] Run duration/cycles long enough to trigger suspected leaks, cleanups, or TTLs.
- [ ] Acceptance thresholds set for useful throughput, p99, and queue age.
- [ ] Safe stop guardrails defined for OOM, disk, DB, and shared environments.

### JVM, Threads, and Pools

- [ ] Post-GC live heap trend and budget tracked.
- [ ] Non-heap, direct buffers, process RSS, and container limits measured.
- [ ] GC overhead and p99 chunk durations monitored together.
- [ ] Live thread counts and FDs plateau after job cleanup.
- [ ] Executor queues bounded with queue age and rejection telemetry.
- [ ] Zero unbounded `ThreadLocal`/listener/aggregator state across runs.
- [ ] HikariCP active/pending/timeouts/usage measured cluster-wide.
- [ ] Connection budgets include manager, workers, publishers, and `JobRepository`.
- [ ] Adding workers does not cut useful throughput via DB contention.

### Database and Middleware

- [ ] Long transactions, locks, commit p99, autovacuum, and WAL/replication lag monitored.
- [ ] `JobRepository` table/index growth has retention and restart plans.
- [ ] `ExecutionContext` stores no massive payloads.
- [ ] Broker request/reply/DLQ queues track depth, oldest age, and drain policies.
- [ ] Prefetch and in-flight caps bounded to worker memory.
- [ ] File/object storage disk, inodes, and staging attempts budgeted.
- [ ] Chunk/partition tail latency and hot-key skew monitored.
- [ ] Downstream consumers have throughput, latency, and idempotency contracts.

### Correctness and Recovery

- [ ] Read/write attempts separated from unique committed business effects.
- [ ] Full accepted/filtered/rejected/dedup accounting verified per contract.
- [ ] Output key/version diffs, checksums, and manifests all PASS.
- [ ] Restarts preserve `JobInstance`, identifying params, and immutable source snapshots.
- [ ] Worker kills tested post-business commit and pre-checkpoint.
- [ ] Remote worker ownership never overlaps on manager timeouts.
- [ ] Unknown broker ACKs and redeliveries never duplicate effects.
- [ ] Outbox/inbox/file staging safe across retries.
- [ ] Post-outage backlog drains within recovery SLO.
- [ ] Old/new `JobExecution` audits and fault timelines preserved.
- [ ] `JobExecution COMPLETED` never substitutes for business validation.

### Measurement and Reporting

- [ ] Metric time series capture 1/5/15-min windows and sample counts.
- [ ] Histogram p99s aggregated properly—never averaged across workers.
- [ ] Metric tags avoid high cardinality and PII leaks.
- [ ] Telemetry and load-generator overhead measured and documented.
- [ ] Dashboards mark deploys, autoscale events, backups, and injected faults.
- [ ] `PASS`/`FAIL`/`INCONCLUSIVE` grounded in the locked acceptance contract.
- [ ] Run manifest archives code/image/JDK/GC/config/dataset/topology/versions.
- [ ] Evidence links point to `JobRepository`, business reconciliation, DB, and broker.
- [ ] Borderline regressions rerun or A/B verified before concluding.
- [ ] Test data cleaned up only after archiving required evidence and retention artifacts.

## 48. Self-Check Questions

**1. What is the most important difference between a soak test and a short load test?**

Soaks target **cumulative effects over time** under representative workloads—memory/resource drift, queue lag, metadata growth, restart/correctness—whereas short load tests measure speed and latency at a load level.

**2. Why doesn't one 24-hour `JobExecution` replace 500 short `JobInstances`?**

It doesn't repeatedly allocate/tear down lifecycle resources or accumulate `JobRepository` metadata across sequential runs like production.

**3. What can low CPU paired with a steadily growing queue indicate?**

The producer may exceed sustainable capacity at another dependency like DB or broker, or workers are blocked on connections/locks. Measure arrival rate, useful processing rate, and queue age.

**4. Why isn't rising heap used enough to prove a memory leak?**

Heap includes warm-up, caches, and pre-GC sawtooth swings. Compare post-GC live sets across matched windows alongside queue depth and retained roots.

**5. Heap looks flat yet the container gets `OOMKill`ed. What should you inspect?**

Native RSS, direct buffers, metaspace, thread stacks, container memory limits, cgroup accounting, and page cache.

**6. Does rising HikariCP active count guarantee code forgot to close connections?**

No. Slow SQL/transactions also hold connections longer; compare connection usage duration, DB wait events, borrow latencies, and code lifecycles.

**7. Why does `JobRepository` growth need multi-cycle soak testing?**

Every instance, partition, and restart writes metadata; query/checkpoint slowdowns and disk/index bloat often emerge only after many executions.

**8. What does a broker backlog growing by 500 events/s for 24 hours mean?**

Theoretical backlog grows by `500 × 86,400 = 43,200,000` events if rates hold without drops or caps—indicating an unsustainable system.

**9. When is a sawtooth queue NOT a FAIL?**

When bursts are expected and **drain within SLA** every cycle, with oldest age and storage within budget and zero lost business data.

**10. Mean chunk latency looks good yet p99 spikes sharply. Can this PASS?**

No if p99 breaches the acceptance SLO. Investigate tail DB locks, GC pauses, broker ACKs, or hot-partition skew.

**11. Can you sum p99 across eight workers and divide by eight for cluster p99?**

No. Compute quantiles from properly aggregated distributions or histogram buckets.

**12. Why can huge prefetch cause OOM even while shrinking the broker queue?**

It moves backlog into worker JVM heap; measure total in-flight bytes and enforce backpressure.

**13. When a processor retries the same item three times, should it count as three completed business records?**

No. Attempts differ from unique validated committed records; rely on idempotent ledgers and correctness metrics.

**14. What risk arises if a worker dies after business commit yet before `JobRepository` checkpoint?**

Restart may replay the already-committed item/chunk. Mitigate with stable business identities, idempotent writes, and reconciliation.

**15. If one partition runs 245 minutes while 23 others run 30 minutes, what is the bottleneck?**

A tail partition/straggler dictates `JobExecution` completion. Investigate skew, hot rows, worker ownership, and partitioning strategy.

**16. Should a 3-minute broker-down test immediately FAIL because the queue grew?**

No if queue growth is the expected fault-window behavior. Grade by recovery SLO, drain time, stability, and data correctness.

**17. With a 3.6M backlog, 8k/s arrival, and 12k/s consumer rate, how long to drain?**

Roughly 15 minutes in a steady model: `3,600,000 / (12,000 − 8,000) = 900 seconds`. Actual drain also depends on tail latency and capacity stability.

**18. Why shouldn't `readCount`/`writeCount` be used for post-restart reconciliation?**

Rollbacks, replays, skips, and one-to-many writes make counters diverge from unique business records; use stable key/version diffs and business-effect validation.

**19. If the metric backend loses 8 hours of data in a 24-hour soak, can it PASS?**

Never auto-PASS under rules requiring full coverage. Mark `INCONCLUSIVE` or rerun per policy unless pre-approved alternate evidence exists.

**20. Why mark deploys, autoscaling, and backups on dashboards?**

Those events shift throughput, latency, and resources; without timeline markers, normal shifts get misdiagnosed as leaks or regressions.

**21. Container RSS grows while post-GC heap stays flat. Should you just bump `-Xmx`?**

No. Hunt native/direct memory, thread stacks, JIT, fragmentation, or page cache; raising `-Xmx` can even shrink native headroom.

**22. A soak never crashes, key diff = 0, yet oldest message age climbs forever. Does it pass?**

No if it violates backlog, latency, or SLA contracts. Correctness is necessary but insufficient for sustainability.

**23. Why shouldn't tests generate identical items?**

Identical items understate cache misses, serialization load, hot-key skew, reject/retry paths, and DB lock contention relative to production.

**24. What is the overall criterion to certify a soak PASS?**

Sufficient duration/samples and actual arrival target met; throughput, p99, backlog, and resource slopes within SLOs; clean restarts/recovery/drain; zero missing/duplicate business records; all evidence traceable with zero hidden critical errors.

## 49. Guided Practical Exercises

**Exercise A — Checking throughput drift.** Run 4 sequential `JobInstances`, each processing equal record counts from distinct immutable snapshots. Sample useful throughput every 5 minutes, compare median early vs. late windows, and write a qualified conclusion without changing workload mix mid-run.

**Exercise B — Distinguishing backlog from heap leaks.** Run a test broker queue with arrival 5% above consumer capacity for one hour; then pause the producer and measure drain time and post-GC heap. Conclude from data whether a reference leak exists or only backlog—never from a heap chart alone.

**Exercise C — Connection pool pressure.** Hold worker threads fixed while testing small, medium, and large pool maxes in a test environment. Measure Hikari pending/usage, DB active sessions, locks, useful throughput, and p99 to pinpoint where enlarging the pool stops boosting throughput.

**Exercise D — Restart faults.** Kill a worker mid-chunk, restart the **exact same `JobInstance`**, log old/new `JobExecution` IDs, and compare input/output business keys, outbox deliveries, and reject inventories. PASS only with zero unintended duplicate effects.

**Exercise E — Long-cycle resource leaks.** Run 100 sequential `JobInstances`; after each run measure threads, RSS, FDs, temp disk, `JobRepository` table size, and metric time-series counts. Compute slopes and propose retention/cleanup if metrics don't plateau.

**Exercise F — Soak report.** Write a 1-page report summarizing acceptance thresholds, actual load, evidence windows, drift, faults, recovery, correctness, and verdict—explicitly stating what remains **unproven** wherever the test environment differs from production.

## 50. Summary: Fast, Durable, and Accurate Are Three Distinct Conditions

In Spring Batch scaling, a configuration succeeds only when **all three** goals are verified:

1. **Fast:** useful throughput and tail latency satisfy business SLAs.
2. **Durable:** across hours and cycles, heap/native memory, queues, connections, DB/WAL/`JobRepository`, and file resources stay bounded with headroom.
3. **Accurate:** retries, restarts, and fault injections never drop or duplicate business effects; output manifests, ledgers, and downstream publications reconcile cleanly.

Start soak testing with an **immutable workload + acceptance contract**, run full warm-up/steady/recovery phases, align time series on one timeline, and exercise controlled failures. Relying solely on `JobExecution COMPLETED` or average items/s misses queue drift, slow memory leaks, tail partitions, and broken restarts.

**Key takeaway:** **Long-running soak testing is not a contest to "run long without crashing."** It tests whether a multi-threaded, partitioned, or distributed Spring Batch architecture sustains **useful throughput, bounded resources, and accurate business data** over extended periods, accumulating `JobInstances`, and dependency faults. Mark `PASS` only when metrics and reconciliation meet locked criteria **with reproducible evidence**.
