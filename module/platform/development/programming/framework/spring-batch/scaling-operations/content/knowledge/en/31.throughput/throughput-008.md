# Peak Load and Burst

## 1. Peak Load and Burst: A Throughput Problem, Not Just Thread Count

A Spring Batch system processes transaction data in batches every few minutes. During normal hours, the source emits **2,000 records/second**. During a promotion window, arrival rate jumps to **12,000 records/second for 10 minutes**, while the pipeline can commit at most **5,000 records/second**. Manager CPU stays modest, yet message queues, connection pools, and wait times climb steadily.

This is a **peak load and burst** scenario:

- **Peak load** is the highest load level you must prepare for over an observation/design interval: measured per second, minute, hour, or load percentile. Peak is not a single number unless the measurement interval is specified.
- **Burst** is a rapid load spike over a relatively short period. A burst may hit a high peak with small total volume, or last long enough to overflow queues and breach SLAs.
- Batch **throughput** is the amount of work **completed accurately and committed** per unit of time—not merely items read or requests published.
- **Capacity** is sustainable service rate within acceptable resource, latency, error-rate, and consistency bounds.
- **Backlog** is incomplete work; it accumulates whenever arrival rate exceeds completion rate.

In the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch through multi-threaded steps, parallel steps, partitioning, and distributed workers while preserving thread safety, retry/restart semantics, deduplication, and operational cost discipline.

> **Principle:** optimizing for maximum thread count is not optimizing for peak load. The system must absorb bounded bursts, throttle intake when downstreams saturate, drain backlogs within SLA, and stay recoverable after failures.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **normal load, peak load, burst, sustainable throughput, backlog**, and **tail latency**.
2. Estimate backlog growth, time to reach buffer limits, and backlog drain time.
3. Build a **capacity budget** across CPU, database, network, broker, API quotas, and `JobRepository`.
4. Understand the roles of `chunk size`, `TaskExecutor`, partition count, worker count, queues, and message prefetch.
5. Implement **bounded admission** so Spring Batch never dumps an entire burst onto an overloaded downstream.
6. Design autoscaling/warm-up, retry/backoff, scheduling, and fault tolerance without amplifying bursts.
7. Benchmark peaks/bursts and prove accurate output across crashes, retries, and restarts.

## 2. Distinguishing Peak Rate, Sustained Rate, and Burst Volume

Suppose the system generates records as follows:

| Time Window | Arrival Rate | Characteristics |
| --- | ---: | --- |
| 00:00–06:00 | 800 records/s | Overnight low traffic |
| 06:00–09:00 | 2,000 records/s | Normal load |
| 09:00–09:10 | 12,000 records/s | Promotional burst |
| 09:10–12:00 | 2,000 records/s | Return to normal load |
| 12:00–13:00 | 4,000 records/s | Sustained busy hour |
| 13:00–24:00 | 1,500 records/s | Lower variance |

The **peak rate** here is 12,000 records/s, yet if the business only requires completion within **30 minutes** after the event, you do not necessarily need instantaneous 12,000 records/s capacity: you can drain part of it from backlog as long as buffers are durable and the **end-to-end SLA** still holds.

Conversely, if transactions must be confirmed or published within **5 seconds**, buffering for 30 minutes is unacceptable even if all data eventually arrives intact.

### 2.1. Always Specify the Measurement Window

```text
1-second peak  : 30,000 records/s
1-minute peak  : 12,000 records/s
15-minute peak :  8,000 records/s
1-hour average :  3,200 records/s
daily average  :  1,700 records/s
```

These numbers are illustrative. Using `daily average` to size queues or connection pools for a 1-second burst severely under-provisions the system. Conversely, sizing purely for a 100 ms spike leads to over-provisioning if upstream can buffer safely.

Record **rates at multiple resolutions**: 1–10 seconds for micro-spikes, 1 minute for drain/scaling decisions, 15–60 minutes for sustained capacity, and per business window for SLA checks.

### 2.2. Bursts Have Multiple Independent Dimensions

| Dimension | Example | Why It Matters |
| --- | --- | --- |
| **Burst intensity** | 12,000 instead of 2,000 records/s | Instantaneous pressure on admission, network, and queues |
| **Burst duration** | 10 minutes instead of 10 seconds | Determines total backlog to retain |
| **Payload size** | 100 B vs. 2 MB per item | Governs memory, network, and broker disk |
| **Processing cost** | CSV parsing vs. 2-second API call | Shapes true throughput and worker demand |
| **Skew** | 1 tenant sends 70% of traffic | Creates stragglers even when total workers sit idle |
| **Correctness contract** | Reporting vs. payments | Determines whether waiting, filtering, dropping, or replaying is allowed |

**Two bursts at 12,000 records/s whose payloads differ 100x cannot share one capacity plan.** Pair `records/s` with **`bytes/s`, `requests/s`, and processing-time distributions**.

## 3. Computing Backlog and Drain Time from Real Rates

Notation:

```text
λ(t) = arrival rate, records/s
μ(t) = completed-and-committed service rate, records/s
B(t) = unfinished backlog, records

While the queue is unbounded and drops nothing:
B(t + Δt) ≈ max(0, B(t) + [λ(t) - μ(t)] × Δt)
```

This is an **approximate model**, omitting batch-size variance, retries, worker warm-up, database contention, and latency distributions.

### 3.1. Example: A 10-Minute Burst

During the burst:

```text
Arrival    λ_peak = 12,000 records/s
Completion μ      =  5,000 records/s
Duration          =    600 seconds

Backlog growth ≈ (12,000 - 5,000) × 600
               = 4,200,000 records
```

After the burst, arrivals return to `λ_normal = 2,000 records/s` while the pipeline sustains `μ = 5,000 records/s`:

```text
Net drain rate = 5,000 - 2,000 = 3,000 records/s

Drain time ≈ 4,200,000 / 3,000
           = 1,400 seconds
           ≈ 23 minutes 20 seconds
```

If the burst begins at 09:00 and ends at 09:10, backlog does not clear until roughly **09:33:20**. This is an ideal calculation: real records vary in wait time, worker throughput is non-constant, and SLAs must be verified at item/publish boundaries.

### 3.2. When Will a Buffer Fill Up?

Suppose the system budgets at most **2 million queued records**, starting empty:

```text
Net backlog build rate = 7,000 records/s
Time to fill ≈ 2,000,000 / 7,000 ≈ 286 seconds ≈ 4 minutes 46 seconds
```

If a burst lasts 10 minutes, **a 2-million-record buffer is insufficient**. You need admission/backpressure before then, a replayable source, higher real capacity, or a controlled failure policy.

**Never treat "queue full" as a rare bug to hide.** It is an expected design state requiring explicit behavior: block/timeout, pause, rate limit, stop the job while preserving checkpoints, or durable quota-managed handoff.

### 3.3. What If Backlog Must Drain Within 15 Minutes Post-Burst?

```text
Backlog to drain = 4,200,000 records
Allowed time     = 900 seconds
Normal arrival   = 2,000 records/s

Required service rate >= ~2,000 + 4,200,000 / 900
                      ≈ 6,667 records/s
```

6,667 records/s is a **theoretical floor** assuming continuous normal arrivals during drain with zero pauses, contention, retries, or overhead. Production requires **headroom** above this figure—for example, benchmarking 7,500–8,000 records/s and checking tail latency if the DB/API truly supports it.

### 3.4. Little's Law Applies Only Under Valid Conditions

In a relatively stable system:

```text
L = λ × W

L = average units of work inside the system
λ = average effective throughput
W = average time one unit spends inside the system
```

For instance, completing 1,000 items/s with an average 0.5-second residence time implies roughly **500 items** in-flight on average.

**Note:** Little's Law does not stabilize a steadily growing queue. Never plug peak producer rate into `L` as completed throughput. When jobs both accumulate backlog and retry, track **unique completed business items** too.

## 4. Throughput Bottlenecks Determine True Capacity

In a pipeline:

```mermaid
flowchart LR
    IN["Source / ingest"] --> RE["Reader"]
    RE --> PR["Processor"]
    PR --> WR["Writer"]
    WR --> DB[("Database / API")]
    RE -.-> MET[("JobRepository / checkpoint")]
    WR -.-> MET
    PR -.-> BK[("Broker if remote")]
```

End-to-end capacity is usually capped by the slowest component and shared resources:

```text
effectiveThroughput <= min(
    sourceReadCapacity,
    processorCapacity,
    sinkCommitCapacity,
    networkTransportCapacity,
    externalApiQuota,
    capacity imposed by shared resources
)
```

This formula only guides bottleneck analysis; stages may pipeline/parallelize or incur fixed per-chunk overhead, so never compute exact throughput via an unmeasured `min`.

| Signal | Likely Bottleneck | How to Verify |
| --- | --- | --- |
| Worker CPU near 100%, DB idle | CPU-bound processor | CPU profiler, processing time/item |
| Low worker CPU, rising DB pool pending | Database connections/locks | Pool metrics, commit latency, DB wait events |
| Rising API 429/503s | Downstream quota/overload | QPS, concurrency, `Retry-After` |
| Rising file `open/stat` P95 | Shared filesystem metadata | NFS/SMB latency, metadata ops/s |
| Broker queue growing while workers wait on DB | Slow consumer/sink | Queue age + DB metrics |
| Most workers idle, one partition very slow | Data skew / straggler | Per-partition records and duration |
| `JobRepository` inundated with `StepExecution`s | Metadata overhead | `BATCH_*` row growth, commit latency |
| GC/heap growing with backlog | JVM queue/payload buffering | Heap histogram, queued tasks |
| Network bytes hitting ceiling | Transport / object storage | Bandwidth and retransmits |

**There is no fixed "one worker = X throughput" rule.** When 8 workers hit 5,000 records/s and 16 workers manage only 5,100 records/s, the source or sink is likely saturated. Adding more replicas only drives contention and retries.

## 5. Capacity Planning Starts from the SLA

### 5.1. Four Questions Before Designing

1. **What is the true peak?** `records/s`, `bytes/s`, and `chunks/s` across 1-second, 1-minute, and 15-minute windows and business events.
2. **Where is the SLA measured?** After `ItemWriter.write`, after DB commit, after manager receives chunk replies, or after snapshot publish?
3. **How much backlog is allowed?** Retention limits, broker disk, worker memory, and max allowed item wait time.
4. **What happens during prolonged overload?** Pause upstream, build durable backlog passively, tap spare capacity, or fail cleanly?

An end-of-day reporting batch can prioritize throughput and buffering. A payment-dispatch or urgent notification batch may prioritize **per-item SLOs**; replayability and idempotency are mandatory.

### 5.2. Budget Every Resource Independently

| Budget | Illustrative Example | Real Limit |
| --- | --- | --- |
| CPU | 8 vCPUs per worker node | CPU time/item and GC |
| Memory | 6 GiB heap/pod | Items/chunk, queue buffers, JSON objects |
| Database pool | 20 connections/worker | Total across all pods + `JobRepository` pool |
| DB writes | 7,000 records/s sustained | WAL/IOPS, indexes, locks, bulk writes |
| API quota | 2,000 requests/s | `Retry-After`, burst token buckets, and 429s |
| Broker disk | 50 GB backlog budget | Message bytes, replicas, TTL, DLQ |
| Network | 500 Mbps usable | Payload/request overhead, TLS, cross-AZ hops |
| `JobRepository` | N `StepExecution`s/s | `StepExecution` commits, metadata contention |

**All numbers in this table are hypothetical.** Never multiply DB pool size by worker count and assume the DB can execute that many concurrent transactions effectively. Limits must be measured by **committed throughput at acceptable error rates and P95/P99 latency**.

### 5.3. Translating Processing Time to Worker Count

In a simple model, each worker handles **one independent work unit at a time**, taking `s` seconds on average per unit. With `n` workers:

```text
theoreticalRate ≈ n / s  (work units/second)
```

For example, if each worker finishes a **200-record chunk in 0.4 seconds**:

```text
1 worker ≈ 2.5 chunks/s ≈ 500 records/s
8 workers ≈ 20 chunks/s ≈ 4,000 records/s
```

This is a **contention-free estimate**. If 8 workers write to a database capped at 3,000 records/s, real throughput will be lower. If `0.4 seconds` counts only CPU while ignoring queue/connection waits, the estimate is also wrong.

Never multiply single-item time by worker count when chunks carry transaction and broker overhead. Measure **time per chunk**, success rate, commit duration, and item-count distributions empirically.

## 6. Designing Burst Absorption: Finite Buffers and Real Backpressure

```mermaid
flowchart TB
    S["Source / producer"] --> AD["Admission + scheduler"]
    AD --> BUF[("Durable bounded backlog")]
    BUF --> M["Spring Batch manager"]
    M --> W["Bounded worker concurrency"]
    W --> OUT[("DB / API / sink")]
    OUT -.->|"Latency, quota, failures"| CTRL["Load controller"]
    BUF -.->|"Oldest age, depth"| CTRL
    W -.->|"Completed throughput"| CTRL
    CTRL -.->|"Pause / slow / admit"| AD
```

A robust design combines **four layers**:

1. **Admission control:** launch a `JobInstance` or accept new work units only when resource budgets permit.
2. **Bounded buffers:** queues/brokers with explicit capacity and retention limits; never rely on infinite heap or disk.
3. **Bounded concurrency:** cap worker threads, DB connections, and API calls.
4. **Feedback control:** monitor queue age, commit throughput, and error rates to throttle producers or adjust schedules.

A bigger queue **absorbs temporary bursts**, yet if `λ > μ` persists long-term, any queue eventually fills. **Buffering alone without slowing producers or adding capacity is not a sustainable solution.**

### 6.1. Full-Buffer Behavior Must Be an Explicit Contract

| Policy | Advantage | Risk |
| --- | --- | --- |
| Block/wait with timeout | Propagates slowdown upstream synchronously | Thread starvation, deadlocks if holding locks/transactions |
| Pause polling/scheduler | Stops minting new work | Source/offset/retention must last long enough |
| Rate-limit producer | Caps bursts to quota | Source must tolerate waiting or replaying |
| Controlled rejection | Refuses excess load | Producer must handle errors and retry cleanly |
| Quota-bounded durable buffer | Absorbs bursts and survives restarts | Disk/retention management, replay, and DLQ |
| Scale up workers | Raises service rate if headroom exists | Fails if the sink has already hit its ceiling |
| Drop messages | Slashes backlog instantly | **Unacceptable** unless business rules allow data loss |

For transactional batches, if upstream **ACKs/deletes input** before the queue persists it durably and the queue fills, data is lost. Claim "zero data loss" only with an end-to-end verified source → buffer → worker protocol.

### 6.2. Which Signals Should Drive Throttling?

- `queue_depth`: helpful, though it hides unacked/in-flight items.
- `oldest_message_age_seconds`: closely tracks deadlines and user-facing freshness.
- `successfully_committed_records_per_second`: true completion rate.
- `db_pool_pending_connections` and `db_write_p95`: downstream saturation.
- `external_api_429_rate`: quota pressure.
- `worker_idle_ratio`: separates work starvation from stragglers/blocked workers.
- `reconciliation_mismatch`: correctness is compromised; stop scaling blindly.

A load controller should enforce **hysteresis/cooldown** to prevent rapid pause–resume flapping, measuring effect after an appropriate stabilization window.

## 7. Spring Batch: Multi-Threaded Steps Under Peak Load

A multi-threaded step processes chunks concurrently according to its `TaskExecutor`, transaction manager, and configuration. It boosts throughput for parallelizable CPU/I/O workloads, provided you control:

- **`ItemReader`/`ItemWriter` state:** many stateful readers are not thread-safe when shared in a single `StepExecution`.
- **Ordering:** chunks may complete out of input order.
- **Checkpointing:** one `StepExecution` with multiple in-flight chunks is trickier than per-partition checkpoints.
- **Pool capacity:** never let executor queues pile up tens of thousands of pending tasks.
- **Sink contention:** concurrent committing transactions can trigger deadlocks and lock waits.
- **Retries:** failing chunks can replay, so writers must be idempotent.

**Spring Batch 5.x** deprecated `throttleLimit(...)` in 5.0; documentation recommends customizing `RepeatOperations` via `stepOperations(...)` paired with a bounded-queue `TaskExecutor` when throttling is needed. Never blindly crank up `throttleLimit` or assume Spring Batch 6.x retains the same API. When clear ownership and restarts are required, a **partitioned step** is usually easier to reason about for inputs splittable into independent ranges/files.

### 7.1. Chunk Size Is Distinct from Concurrency

```text
chunk(100)  => items per transaction chunk
poolSize(8) => up to 8 worker threads in that pool
gridSize(8) => hint to the partition splitter
```

Testing `chunk(100)`, `chunk(250)`, and `chunk(500)` balances commit overhead against memory and rollback cost. **Raising chunk size does not add workers**—and can lengthen timeouts and make retries costlier.

## 8. Partitioning: Split Evenly to Prevent Local Peaks and Stragglers

If a peak puts 70% of data into one partition while others sit idle, adding workers will not improve end-to-end throughput. You should:

- Split into non-overlapping **ranges, keys, or file groups**.
- Estimate cost by size, record count, and historical processing time.
- Split large files strictly on **valid record/block boundaries**, never arbitrary byte offsets.
- Keep manifests and **`partitionName → input` mappings immutable** across restarts.
- Choose enough partitions for flexible scheduling, without so many that metadata/dispatch overhead dominates.

### 8.1. Balance Work Volume, Not Just Thread Count

Example:

```text
Input groups: 8
group-0000 = 1 million records
group-0001 = 1 million records
...
group-0006 = 1 million records
group-0007 = 10 million records
```

Even with eight workers, `group-0007` runs long after seven workers go idle. That is **job-tail duration**, not necessarily a queue burst. During peak analysis, inspect **per-partition duration and worker idle time**—not just aggregate `readCount`.

### 8.2. Do Not Let `gridSize` Fool You

`Partitioner.partition(int gridSize)` returns a map `partitionName → ExecutionContext`. The `gridSize` parameter is typically a **hint**, not a framework guarantee that implementations produce exactly `gridSize` partitions.

- A custom partitioner may return 64 groups when `gridSize=8`.
- `MultiResourcePartitioner` creates one partition per resource and can ignore `gridSize`.
- An 8-thread `TaskExecutor` limits only **concurrency inside that pool**, not the 64 `StepExecution`s dispatched.
- If the executor queue is smaller than submitted tasks, `TaskRejectedException` can occur.

**Never mutate partition mappings inside the same `JobInstance` to cope with a peak.** Restarts must preserve the exact snapshot, bounds, and state of prior partitions. To rebalance new data, build a fresh **manifest for a new `JobInstance`**.

## 9. Java: Configuring Bounded-Concurrency Local Partitioning

Example using Spring Batch **5.x**, Java 17+, and `ThreadPoolTaskExecutor`. This **local partitioned step** illustrates resource bounds; it omits the full `Job`, `DataSource` config, imports, and immutable manifest loading.

### 9.1. `ThreadPoolTaskExecutor` with Explicit Pool and Queue

```java
@Configuration
class BurstAwareBatchConfiguration {

    @Bean("burstPartitionExecutor")
    ThreadPoolTaskExecutor burstPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("burst-partition-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(16);
        return executor;
    }
}
```

For one pool instance, at most eight worker threads run tasks concurrently, with up to 16 tasks waiting in the queue. **This is not a 24-task cluster-wide cap**; multiple `JobExecution`s, pods, or nested executors multiply load.

A `ThreadPoolTaskExecutor` with positive queue capacity fills the queue once core threads are busy; setting `maxPoolSize` higher than core **does not spawn extra threads while queue slots remain**. Starting with `core=max` makes concurrency predictable; benchmark from there.

**When the queue fills:** the executor can reject tasks. Handle `TaskRejectedException` through your failure/admission protocol—never use a discard policy or catch it to mark partitions falsely `COMPLETED`.

### 9.2. Partitioner Backed by an Immutable Manifest

```java
record BatchSlice(String name, long fromId, long toId) {}

final class FrozenBurstPartitioner implements Partitioner {

    private final String snapshotId;
    private final List<BatchSlice> slices;

    FrozenBurstPartitioner(
            String snapshotId,
            List<BatchSlice> frozenSlices) {
        this.snapshotId = snapshotId;
        this.slices = List.copyOf(frozenSlices);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (BatchSlice slice : slices) {
            if (slice.fromId() >= slice.toId()) {
                throw new IllegalArgumentException("Invalid range");
            }

            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putLong("rangeFromInclusive", slice.fromId());
            context.putLong("rangeToExclusive", slice.toId());

            if (result.putIfAbsent(slice.name(), context) != null) {
                throw new IllegalArgumentException(
                    "Duplicate partition name: " + slice.name());
            }
        }
        return result;
    }
}
```

Each slice covers `[fromId, toId)` within a frozen snapshot. The **manifest producer** must validate beforehand: zero overlapping ranges, zero unintended gaps, every source row owned by exactly one partition, and names stable across restarts.

Here, the implementation **ignores `gridSize`** and creates `slices.size()` partitions. During a peak, **never recompute slices from a live `MAX(id)`** to hand more work to workers; doing so binds old `JobInstance` checkpoints to shifted inputs.

### 9.3. `@StepScope` Reader per Partition

```java
record WorkRow(long id, String sourceVersion, BigDecimal amount) {}

@Bean("frozenWorkReader")
@StepScope
JdbcPagingItemReader<WorkRow> frozenWorkReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['snapshotId']}")
            String snapshotId,
        @Value("#{stepExecutionContext['rangeFromInclusive']}")
            Long fromId,
        @Value("#{stepExecutionContext['rangeToExclusive']}")
            Long toId) {

    return new JdbcPagingItemReaderBuilder<WorkRow>()
            .name("frozenWorkReader")
            .dataSource(dataSource)
            .selectClause(
                "SELECT work_id, source_version, amount")
            .fromClause("FROM immutable_work_snapshot")
            .whereClause(
                "WHERE snapshot_id = :snapshotId " +
                "AND work_id >= :fromId AND work_id < :toId")
            .parameterValues(Map.of(
                "snapshotId", snapshotId,
                "fromId", fromId,
                "toId", toId))
            .sortKeys(Map.of("work_id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new WorkRow(
                rs.getLong("work_id"),
                rs.getString("source_version"),
                rs.getBigDecimal("amount")))
            .pageSize(250)
            .saveState(true)
            .build();
}
```

This reader uses standard Spring Batch 5.x APIs; add imports, JDBC dialect config, and the actual source schema. It assumes `(snapshot_id, work_id)` is **unique** and the snapshot stays **immutable** across all restarts. If one work ID has multiple versions within a snapshot, the sort key is no longer unique—extend the key or deduplicate upstream first.

**Thread-safety note:** `@StepScope` creates one reader per `StepExecution`; it does not make things safe if you **also enable multi-threaded chunks inside that same worker step** sharing reader state, nor does it make a mutable singleton writer thread-safe.

### 9.4. Worker and Manager Steps

```java
@Bean("burstWorkerStep")
Step burstWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("frozenWorkReader")
            ItemStreamReader<WorkRow> reader,
        @Qualifier("idempotentWorkWriter")
            ItemWriter<WorkRow> writer) {

    return new StepBuilder("burstWorkerStep", jobRepository)
            .<WorkRow, WorkRow>chunk(250, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}

@Bean("burstManagerStep")
Step burstManagerStep(
        JobRepository jobRepository,
        @Qualifier("burstWorkerStep") Step worker,
        @Qualifier("frozenBurstPartitioner")
            Partitioner partitioner,
        @Qualifier("burstPartitionExecutor")
            TaskExecutor executor) {

    return new StepBuilder("burstManagerStep", jobRepository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
}
```

`idempotentWorkWriter` and `frozenBurstPartitioner` must be supplied by the application; these snippets do not create databases or schemas. `chunk(250)` sets items per transaction chunk. In Spring Batch **6.x**, some builder APIs change (such as chunk and transaction manager syntax); check your dependency version before copying.

**Important:** with 64 manifest slices and an executor queue of 16, the manager can exceed capacity and trigger rejections. For genuinely bounded dispatch over thousands of partitions, choose a tested partition grouping/admission strategy or `PartitionHandler`—**never assume `gridSize(8)` restricts the handler to submitting only eight tasks**.

### 9.5. Adding External Capacity-Based Admission

One straightforward option is **allowing the scheduler to run only a bounded number of active `JobInstance`s** keyed by `businessBatchId` and shared resources. When capacity is unavailable:

```text
on scheduled window W:
    validate source is sealed and durably discoverable
    check total active jobs / DB quota / backlog age
    if capacity available:
        atomically claim W and launch JobInstance(W)
    else:
        persist W as PENDING with immutable manifest
        retry admission later without creating duplicate JobInstance
```

This is **policy pseudocode**; Spring Batch does not include a built-in cluster-wide coordinator for every application. `atomically claim W` requires an appropriate transaction, lease, or unique constraint on a registry. Checking `activeJobCount < N` only in each pod's local memory allows two schedulers to launch concurrently and exceed budgets.

## 10. Remote Chunking: Manager Faster Than Workers During a Burst

In **remote chunking**, the manager reads the source, builds chunk requests, and sends them over middleware; workers process/commit chunks and send chunk replies.

```mermaid
flowchart LR
    S["Source reader"] --> M["Manager builds chunks"]
    M --> Q[("Broker request queue")]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    W1 --> DB[("DB/API sink")]
    W2 --> DB
    W1 --> R[("Reply queue")]
    W2 --> R
    R --> M
    Q -.->|"Queue depth and age"| LIMIT["Admission/flow control"]
    DB -.->|"Latency/quota"| LIMIT
    LIMIT -.->|"Throttle request rate"| M
```

Peak traffic creates several risks:

1. Manager publishes chunks faster than workers process them.
2. Broker accumulates huge backlogs, consuming disk/retention and inflating message age.
3. Workers prefetch many requests, shifting backlog from the broker into JVM memory.
4. Retries on DB/API failures multiply attempts without increasing unique outputs.
5. Manager misses or times out replies while waiting, even when workers already committed.
6. Restarts can replay chunks; writers require idempotency and correlation.

**Never equate publisher confirms with worker completion.** A broker accepting a request does not mean the database committed; proper replies and `JobRepository` state are part of control. If a reply is lost after commit, the business sink may already be updated even before the manager knows.

### 10.1. Limiting In-Flight Chunks Is a Separate Problem

Suppose we allow at most **64 unresolved chunk requests**, each holding up to **250 records**:

```text
Nominal in-flight record budget ≈ 64 × 250 = 16,000 records
```

This bounds in-flight work, yet **does not automatically bound broker queues, worker-side API calls, or serialized bytes** when items are huge.

An in-flight window must release slots strictly on **reliable protocol outcomes**, never auto-releasing as `SUCCESS` on timeout. If the manager crashes, in-JVM `Semaphore` state vanishes; production implementations recover from durable metadata and reconciled side effects.

**This is a design recommendation, not a built-in `maxInFlightChunks(64)` flag across all Spring Batch Integration builders.**

### 10.2. RabbitMQ Prefetch Does Not Stop Manager Publishing

For example, `prefetch=2` across eight consumers caps unacked deliveries on those consumers at roughly 16 (under standard RabbitMQ per-consumer semantics). That trims messages buffered in worker memory, **not limiting the manager to publishing 16 chunks**. The broker queue can still grow unboundedly unless throttled by policy.

Coordinate manager admission, broker quotas/retention, publisher confirms, consumer prefetch, worker concurrency, retry/backoff, reply timeouts, and sink capacity.

### 10.3. Kafka and Consumer Lag

In Kafka-based pipelines, backlog is commonly tracked via **consumer lag, committed offsets, and record age**. `max.poll.records` caps records returned per `poll()`, not total in-flight executor tasks. Consumer `pause()`/`resume()` must respect heartbeat and rebalance semantics rather than blocking indefinitely.

If message log retention is shorter than backlog drain time, consumers can **lose access to older messages** even after scaling up later. Capacity plans must account for **time-to-retention-expiry** and DLQ/replay policies.

## 11. Autoscaling: When Bursts Are Shorter Than Startup Time

Having an autoscaler does not mean instant high capacity when a burst hits:

```text
09:00:00  Burst begins
09:00:30  Monitoring window detects rising queue
09:01:00  HPA/KEDA decides to add workers
09:02:00  Node/pod provisioned, image pulled, JVM starts
09:02:30  Worker connects to broker, warms DB pool
09:02:45  New worker begins useful commits
09:10:00  Burst ends
```

**Those first 2 minutes and 45 seconds still require buffering or backpressure**, and these numbers are purely illustrative. For a 20-second burst, reactive autoscaling may **arrive after the event has already ended**.

### 11.1. Three Preparation Strategies

| Approach | Best Fit | Trade-offs to Weigh |
| --- | --- | --- |
| **Pre-warm capacity** on business schedules | Known peaks: flash sales, month-end, settlements | Idle/headroom cost |
| **Reactive autoscaling** on backlog/CPU/lag | Unpredictable bursts | Sampling lag, startup delay, cooldown |
| **Burst buffering + controlled drain** | Workloads tolerating wait times | Queue sizing, retention, age SLA |
| **Predictive scheduling** paired with autoscale | Reliable historical patterns | False alarms, anomalous spikes |
| **Fallback capacity** in another region/cluster | DR/failover requirements | Shared DB/API quotas, snapshot consistency |

Never autoscale on **queue depth alone** when a DB/API is saturated: adding workers only creates more timeouts. Autoscalers should guard against **committed throughput, downstream saturation, and error rates**.

### 11.2. Scale-Out Must Not Break Partition Ownership

In partitioning, adding workers adds **execution capacity** only. It must not alter `partitionName → input/range` mappings of a restarting `JobInstance`. In remote chunking, adding consumers alters completion order, so business keys and writers must tolerate reordering and replays.

During Kubernetes rolling deployments especially, two worker generations can coexist; quiesce or fence whenever the same logical partition or side effect could run twice.

### 11.3. Scale-In Is Also a Failure Scenario

If an autoscaler terminates a replica mid-commit:

- Does the worker get enough termination grace period to finish or abort cleanly?
- Were broker deliveries ACKed and replies sent?
- Can `StepExecution` persist state and checkpoints?
- Can another worker pick up the work item and double-write?
- Are idempotency keys, cleanup, and fencing in place?

**Never design autoscaling only for scale-up.** Test scale-in, broker redelivery, and restarts in a production-like topology.

## 12. Scheduler Bursts: Many `JobInstance`s Launching Together

A peak can originate from the **scheduler**, not incoming data volume. Examples:

- Dozens of cron jobs firing simultaneously at `00:00`.
- Retry policies relaunching jobs together right after a database outage.
- A cluster scheduler losing its leader and multiple instances trying to "catch up" missed runs.
- Event triggers launching a fresh job on every file upload, spawning thousands of tiny jobs.
- A 15-minute job still running when the next 15-minute schedule launches anyway.

### 12.1. Why More `JobInstance`s Do Not Equal More Throughput

If each job opens an 8-worker pool and 10 jobs run concurrently:

```text
Nominal worker tasks = 10 jobs × 8 = 80
```

If the shared database handles only, say, 20 concurrent write transactions efficiently, the extra 60 tasks queue for connections, bloat heap, contend on locks, time out, and retry. The system has shifted from **fast input** to **oversubscribed shared resources**.

### 12.2. Admission by Business Window

Your design should include:

1. **Immutable input snapshots/manifests** per business window.
2. **A single ownership record** per window with explicit overlap policies.
3. **Scheduler jitter** or staggering for independent jobs to avoid thundering herds.
4. **A global active-job budget** coordinated with DB connection and worker quotas.
5. **Durable queuing of unadmitted windows** in storage, not solely in scheduler memory.
6. **Window-age-aware RTO/SLAs** that prioritize critical windows without starving small tenants.
7. **Dedicated backfill/correction workflows** for late-arriving data rather than mutating ranges of a restarting `JobInstance`.

If you generate an auto-incrementing identifying `run.id` on every attempt, a launch glitch can spawn multiple `JobInstance`s reading **the same data**, multiplying the burst. Distinguish **restarting the same `JobInstance`** from **an intentional rerun**.

## 13. Retry Storms: Artificial Peaks Created by Error Handling

When a downstream fails:

```text
Original rate: 1,000 requests/s
  -> Batch fault-tolerance retry
  -> Broker redelivery
  -> HTTP client retry
  -> Scheduler retries whole JobInstance

=> Attempts/s can exceed the original rate many times over.
```

Independent retry layers multiply each other. A valid retry meant for **transient errors** can push an already weakened system over its capacity cliff.

### 13.1. End-to-End Pipeline Retry Budgets

| Layer | Retries to Coordinate | Risk |
| --- | --- | --- |
| Spring Batch chunk/item retry | `retryLimit`, skip/recover policies | Item reprocessing, transaction overhead |
| HTTP client | 429, 503, timeouts | Exceeding external API quotas |
| Broker redelivery | ACK/NACK, requeue, DLQ | Poison-message spin loops |
| Manager timeouts | Lost chunk/partition replies | Reissuing already-committed work |
| Scheduler / `JobOperator` | Restarting `JobInstance` | Multiple jobs competing on the same input |
| Infrastructure | Pod restarts, network failovers | Concurrent duplicate attempts |

**Define a unified end-to-end retry budget**: max attempts, wait ceilings, backoff/jitter, permanent vs. transient error classification, when to fail/stop, and how to reconcile committed side effects.

### 13.2. Under Overload, Backoff Beats Immediate Retry

- On `HTTP 429`, honor `Retry-After` where appropriate and reduce concurrency.
- On DB connection timeouts, throttle new submissions instead of immediately multiplying worker counts.
- On poison messages, route to quarantine/DLQ per policy rather than infinite requeuing.
- On broker outages, pause producers or retain data durably at the source instead of hammering thousands of times per second.
- On lost replies after commit, **business idempotency** remains mandatory even with backoff.

**A DLQ is not a normal backlog buffer for valid records.** Dumping an entire burst into a DLQ leaves managers waiting on replies that never arrive and turns a capacity problem into a correctness failure.

## 14. Restartability: Peak Load Must Never Mutate Input Checkpoints

A job with 20 partitions from manifest `M-20261126` runs under peak load. After 14 partitions complete, the DB overloads, two partitions fail, and four are mid-flight. While paused, millions of new events arrive at the source.

**Proper restart:**

1. Identify the `JobInstance` by job name plus identifying `JobParameters`.
2. Reconcile committed transactions and confirm old workers have stopped or been fenced.
3. Keep **manifest `M-20261126`, snapshot, partition names/ranges, and reader keys intact**.
4. Validly restart to create a new `JobExecution` under **the same `JobInstance`**.
5. Completed partitions normally do not rerun by default; failed partitions recover.
6. New arrivals belong to **the next `JobInstance`/batch**, never injected into the old instance's ranges.
7. Idempotent writers and final reconciliation prove zero missing or duplicate business records.

**Common mistake:** raising `gridSize`, rescanning the source listing, re-slicing ranges, and changing `run.id` to "use newly added capacity." Changing partition mappings attaches old checkpoints to different data. Scaling capacity is valid **only when adding workers to process the exact same logical partitions** without altering their semantics.

### 14.1. Illustrative Idempotent SQL Writer

PostgreSQL example:

```sql
CREATE TABLE processed_work (
    business_batch_id TEXT NOT NULL,
    work_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (business_batch_id, work_id)
);

INSERT INTO processed_work (
    business_batch_id, work_id, source_version, amount
)
VALUES (
    :businessBatchId, :workId, :sourceVersion, :amount
)
ON CONFLICT (business_batch_id, work_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE processed_work.source_version < EXCLUDED.source_version;
```

This guards against replays carrying an **equal or older** version, assuming `source_version` strictly increases per record. If two payloads share a version yet differ in `amount`, flag an invariant violation instead of silently treating it as valid.

For payments, emails, file exports, or broker publishes, this DB UPSERT **does not protect external side effects**. Pair it with business-operation idempotency keys, outboxes, versioned artifacts, or reconciliation.

### 14.2. Peaks Make Post-Commit Failure Windows More Likely

When queues and networks saturate, reply timeouts can happen right after a worker commits to the DB. The manager assumes failure and replays. Without unique keys, `INSERT`s create duplicates; without an operation ledger, `balance = balance + amount` double-counts money.

**Backpressure shrinks in-flight work; idempotency makes replays safe.** They solve **two different problems** and cannot substitute for one another.

### 14.3. Stale `STARTED` Status When a Manager Crashes

If a manager process dies abruptly, `JobExecution` may stay `STARTED` in the repository because it never persisted completion. Never manually `UPDATE BATCH_*` tables or launch a fresh `JobInstance` just to bypass `AlreadyRunning`. Confirm old manager/worker generations have stopped acting, reconcile the sink, and follow **the recovery procedure supported by your Spring Batch version**.

## 15. Testing Peaks and Bursts: Reproduce the Load Waveform

A constant-load test at 5,000 records/s does not represent a 10-minute flash sale at 12,000 records/s. Test with a **workload profile**:

```mermaid
flowchart TB
    A["1. Seed immutable input manifest"] --> B["2. Steady baseline"]
    B --> C["3. Ramp 2k → 12k"]
    C --> D["4. Sustain 10-min burst"]
    D --> E["5. Drop to 2k and measure drain"]
    E --> F["6. Inject worker/DB/broker outage"]
    F --> G["7. Restart same JobInstance"]
    G --> H["8. Reconcile unique outputs + SLA"]
```

Where no streaming broker exists, simulate bursts via **multiple windows/jobs admitted at target rates** rather than event-by-event, while preserving business snapshots, timestamps, and expected IDs for reconciliation.

### 15.1. Essential Test Matrix

| Test | Setup | What to Prove |
| --- | --- | --- |
| Baseline | Normal 2,000/s load | Stable throughput, tail latency, error budget |
| Step burst | Jump straight to 12,000/s | Bounded queues/admission; zero dropped records |
| Ramp burst | Climb over several minutes | Controller/autoscaler responds in time |
| Sustained peak | Prolonged high load | Sustainable rate; DB/API stay within quota |
| Repeated bursts | Second spike before prior backlog drains | Capacity and retention do not grow unboundedly |
| Small vs. large payloads | Same records/s, different byte sizes | No OOM or miscalibrated throttling |
| Skewed partitions | One oversized tenant/file | Straggler detected; SLA not masked |
| DB connection saturation | Lower max connections or inject lock waits | Admission throttles; no retry storm |
| API 429 | Throttle quota mid-burst | Bounded retry/backoff and recovery |
| Worker scale-out | Add pods with realistic startup delay | Accurate warm-up and drain timing |
| Worker scale-in | Terminate mid-flight | Clean ACK/reply/checkpoint/idempotency |
| Broker outage | Pause/bounce broker | Durable input/recovery; zero duplicate side effects |
| Manager crash | Kill while partitions run | Clean quiesce/fencing and valid restart |
| Post-commit reply loss | Drop reply right after DB COMMIT | Replay creates zero duplicates |
| Retention expiry | Age backlog past budget in staging | Explicit alert/fail; zero silent data loss |
| Snapshot mutation | Add records after seal | Never leaks into a restarting `JobInstance` |

### 15.2. Inject Faults at the Right Boundary

Throwing an exception **inside `ItemWriter.write`** before DB commit rolls back the transaction—it **does not** test **commit succeeded but reply/ack lost**. To test that case, hook a network proxy or fault injector after observing DB commit to drop replies, kill the worker, or sever broker return paths.

Similarly, when simulating load-balancer lags or DB failovers, verify **events come from the right source, produce zero duplicates, and restore checkpoints**—not merely retry counts.

### 15.3. Assertions for Every Scenario

- Zero **silent data loss**: all input IDs in the snapshot are covered per policy.
- Zero **unexpected business duplication**: unique IDs/versions and side effects match.
- Backlog **does not grow unboundedly** once load returns below service capacity.
- Queue capacity and timeout/rejection paths exhibit measurable behavior without swallowing errors.
- `JobRepository` preserves one `JobInstance` for restarts without auto-incrementing identifying `run.id`.
- Completed partitions do not rerun unexpectedly.
- Worker concurrency, DB/API quotas, and memory remain within resource budgets.
- Autoscalers do not add workers when sinks are saturated without policy safeguards.
- Freshness and recovery-time SLAs pass defined thresholds.
- Reconcile source/business totals and publish states before reporting PASS.

## 16. Fair Benchmarking: Change One Variable per Run

Suppose 60 million records run on fixed infrastructure. This table is **purely hypothetical**:

| Strategy | Workers | Total Runtime | Effective Throughput | Notes |
| --- | ---: | ---: | ---: | --- |
| Sequential step | 1 | 300 min | ~3,333 records/s | Baseline |
| Partitioning | 4 | 118 min | ~8,475 records/s | Headroom remains |
| Partitioning | 8 | 75 min | ~13,333 records/s | Efficient |
| Partitioning | 16 | 68 min | ~14,706 records/s | Near DB ceiling |
| Partitioning | 32 | 74 min | ~13,514 records/s | Lock/I/O contention |

This table **illustrates performance relationships**, not official Spring Batch benchmarks. Throughputs are rounded from `60,000,000 / (runtime_minutes × 60)`. In production, adding workers may scale differently depending on database, network, and input skew.

For accurate comparisons:

1. Hold **the same manifest/snapshot**, parser, schema, and business rules constant.
2. Perform controlled warm-ups and label cold/warm cache states.
3. Sweep 1–2–4–8–16 workers, scaling higher only when measurements show headroom.
4. Keep chunk size fixed while sweeping worker counts; tune chunk size separately afterward.
5. Capture total runtime, business throughput, DB commit P95, CPU/GC, queue age, and retry rates.
6. Test **normal steady load, ramp, step burst, and sustained peak** separately.
7. Repeat runs multiple times; never treat the fastest run as a guarantee.
8. Measure time-to-scale and drain time, not steady-state throughput alone.
9. Test failures/restarts against the same repository/snapshot without wiping metadata between attempts.
10. Choose a configuration meeting SLAs with **headroom**—not the thread count with the highest benchmark number if errors or consistency degrade.

### 16.1. Which Throughput Metric Is Actually Meaningful?

| Metric | Can Be Inflated By |
| --- | --- |
| `readCount/s` | Reading fast while writer fails or skips |
| `processor calls/s` | Retries reprocessing items multiple times |
| `broker publish/s` | Requests accepted before workers commit |
| `ACK/s` | Transport ACKs before publishing or committing to business sink |
| `writeCount/s` | Differs from unique rows in external sinks |
| **unique committed business records/s** | Closest to business truth; still define filtering/updates clearly |
| **published business snapshots/s** | Best when outputs require whole-batch reconciliation |

When valid filters or skips exist, **output count** need not equal input count; maintain explicit rule tables explaining differences. True throughput reflects **the business contract**, not raw technical counters.

## 17. Monitoring Peaks and Bursts in Production

### 17.1. Metrics to Collect

| Suggested Metric | Meaning |
| --- | --- |
| `arrival_records_per_second` | Data ingestion rate across multiple windows |
| `committed_records_per_second` | Successfully committed result rate |
| `unique_business_records_per_second` | Deduplicated business throughput |
| `ingest_bytes_per_second` | Network/storage payload load |
| `queue_depth` | Waiting work units |
| `oldest_message_age_seconds` | Tail freshness and backlog age |
| `inflight_chunks` | Unresolved work units per protocol |
| `consumer_unacked_count` | Delivered but unACKed messages |
| `executor_active_threads` | Active work per thread pool |
| `executor_queue_size` | Tasks queued in JVM |
| `executor_rejected_total` | Rejected tasks needing investigation |
| `db_pool_pending_connections` | Connection acquisition bottleneck |
| `db_commit_p95_seconds` | Writer DB slowdown |
| `api_429_503_total` | Downstream quota/availability issues |
| `retry_attempts_total` | Amplification from retries |
| `partition_duration_p95` | Stragglers / partition skew |
| `job_execution_duration_seconds` | Job runtime SLA |
| `backlog_drain_eta_seconds` | Estimated queue drain time |
| `reconciliation_mismatch_total` | Data mismatch — correctness alert |
| `autoscaling_time_to_ready_seconds` | Real scale-out latency |
| `batch_restart_recovery_seconds` | Post-failure RTO |

These metric names are **suggestions**, not defaults emitted identically by Spring Batch, Micrometer, RabbitMQ, or Kafka. Never attach `businessRecordId` or `JobExecutionId` as high-cardinality labels; keep IDs in controlled logs/traces and business audits.

### 17.2. Signals to Alert on Together

- Sustained `arrivalRate > committedRate` **and** rising oldest queue age.
- Queue near capacity while `executorActive` stays low: possible broken listener or routing.
- High active workers, rising DB pending connections, falling throughput: downstream saturation.
- Rising retries/redeliveries without rising unique business outputs.
- Autoscaler adding workers with flat committed throughput.
- New snapshots waiting past freshness SLA because old scheduled backlogs have not drained.
- `JobExecution` stuck `STARTED` past budget while worker pods already died.
- Rising DLQ depth/oldest age, missing replies, and timeouts.
- Post-restart reconciliation mismatches or duplicate business effects.

**Low queue depth does not prove an idle pipeline** if consumers prefetched unACKed messages or one huge partition holds the critical path.

### 17.3. Estimating Drain ETA Empirically

```text
if committedRate <= newArrivalRate:
    drainETA = ∞  (will not drain at current speed)
else:
    drainETA ≈ backlog / (committedRate - newArrivalRate)
```

ETA holds only while rates stay fairly steady over the window and are not disrupted by retention expiry, retries, or new scheduler launches. While error rates spike or autoscale is warming up, report **uncertain ETA** instead of promising a fixed completion time.

## 18. Case Study: Flash Sale and 24 Backlogged Batch Windows

An e-commerce platform updates its warehouse in **5-minute windows**. Normally each window holds 600,000 events (2,000 events/s). During a 10-minute flash sale, ingestion jumps to 12,000 events/s; two windows total 7.2 million events. Sustainable warehouse write capacity is 5,000 events/s with a fixed DB connection cap.

### 18.1. Initial Design

1. The scheduler launches a `JobInstance` every 5 minutes even while prior jobs are still running.
2. Each job opens an 8-worker pool and long queue; overlapping jobs exhaust DB connections.
3. Events are transformed repeatedly due to database timeout retries.
4. New source files arrive mid-run, and the `Partitioner` rescans the directory on restart.
5. Operations scales workers to 64 expecting proportional throughput gains.
6. Broker backlogs climb, `JobRepository` and DB sink crawl, reports miss deadlines, and reconciliation stalls.

### 18.2. Improved Design

1. **Seal each input window** into a manifest with `businessWindowId`, bounds, and immutable inputs.
2. Store pending windows in a durable registry; apply **admission control** so overlapping jobs never exceed DB quotas.
3. Expect ~4.2 million events of added backlog across 10 minutes at 5,000 events/s capacity; size retention and SLAs upfront.
4. Choose partition/group counts from file sizes, record costs, and `JobRepository` overhead; never reslice a restarting `JobInstance`.
5. Use bounded workers and read/write pools; prioritize **committed warehouse throughput** instead of adding threads during DB saturation.
6. For auxiliary APIs, apply per-service rate limiting, bounded retries, and jitter.
7. When flash sale schedules are known, **pre-warm capacity** ahead of the event; if API/DB cannot scale, adjust drain expectations or business freshness SLAs.
8. When a worker commits and loses its reply, writer UPSERT/idempotency blocks duplicates; the manager never fakes success.
9. Monitor oldest queue age, time-to-drain, active jobs, per-partition stragglers, and reconciliation.
10. Publish warehouse snapshots only after **all required windows/partitions finish** and outputs pass reconciliation.
11. Route late arrivals after window seal to the next window or a correction workflow without mutating checkpointed `JobInstance` scopes.

### 18.3. Evaluating Outcomes

The design succeeds when:

- Bursts never breach resource budgets or lose unpersisted data.
- Post-burst backlogs drain within expected SLAs.
- Steady-state committed throughput and tail latency stay stable.
- Post-failure RTO stays within operational limits.
- Every `businessWindowId` traces cleanly from input snapshot to published output.
- Zero unexpected duplicate business rows or external side effects occur.
- No infinite worker scaling is needed to mask a fixed database bottleneck.

**There is no universal "8 workers, queue 16" configuration.** Numbers are illustrative only; final choices must rest on your workload and real benchmarks.

## 19. Common Pitfalls

| Claim | What to Remember |
| --- | --- |
| "Daily average is enough for sizing." | Peaks/bursts must be measured over short windows and durations. |
| "A 12,000/s burst means we must sustain 12,000/s immediately." | Depends on SLA, buffering capability, and drain time. |
| "Bigger queues make consumers faster." | Queues only store waiting work; they do not add sink capacity. |
| "Zero errors means the system handled the peak well." | Data may sit backlogged for hours and miss publish SLAs. |
| "Adding workers always raises throughput." | DB/API quotas, network, and locks can saturate. |
| "`gridSize(8)` always creates eight partitions." | It is merely a hint to `Partitioner`. |
| "Raising chunk size to 1,000 means 1,000 threads." | Chunk size governs items/transaction, not concurrency. |
| "`throttleLimit` works uniformly across Spring Batch versions." | Deprecated since Spring Batch 5.0; check version-specific APIs/`stepOperations`. |
| "Pool max=32 always runs 32 threads." | Queue/core pool policies may hold concurrency lower. |
| "`CallerRunsPolicy` safely caps worker load." | Submitting threads execute tasks themselves and can cause deadlocks if misused. |
| "Prefetch 2 restricts the manager to publishing two chunks." | Prefetch caps consumer unACKed deliveries, not producer publishing. |
| "Publisher confirm means the worker committed to DB." | Broker receipt differs from business completion. |
| "Autoscaling removes the need for burst buffers." | Detection, startup, and warm-up always incur delay. |
| "Scale-in never affects correctness." | In-flight chunks can redeliver or lose replies. |
| "More aggressive retries recover jobs faster." | Retry storms can crush struggling sinks. |
| "Empty queue means zero remaining work." | In-flight, unACKed, or straggler partitions may remain. |
| "Job `COMPLETED` guarantees zero duplicates." | Reconcile unique business IDs and side effects. |
| "Repartition on restart during a peak." | Changing mappings corrupts checkpoints. |
| "Increment `run.id` for a quick restart." | Creates a brand-new `JobInstance` and reprocesses everything. |
| "Backpressure replaces idempotency." | Backpressure limits load; idempotency protects replays. |
| "Dropping messages on overload works for any batch." | Valid only if the business contract explicitly permits data loss. |

## 20. Self-Check Questions

**Q1.** Peak reaches 12,000 records/s for 10 minutes while workers finish only 5,000 records/s. How much backlog accumulates?

*Hint:* `(12,000 − 5,000) × 600 = 4,200,000 records`.

**Q2.** Afterward, arrivals drop to 2,000 records/s while completion remains 5,000 records/s. Ideally, how long does draining 4.2M backlog take?

*Hint:* `4,200,000 / (5,000 − 2,000) = 1,400 seconds ≈ 23 minutes 20 seconds`.

**Q3.** A queue holds at most 2 million records. Building backlog at 7,000 records/s from empty, when does it fill?

*Hint:* About `286 seconds`, or 4 minutes 46 seconds.

**Q4.** Why can raising workers from 8 to 32 lengthen runtime?

*Hint:* The sink is saturated; extra connections, locks, retries, and context switching reduce effective throughput.

**Q5.** Does `gridSize(8)` guarantee Spring Batch runs only eight partitions?

*Hint:* No. Custom partitioners can return more; executors and handlers control dispatch and concurrency.

**Q6.** A worker commits to the DB, yet the manager never receives the chunk reply. Why can backlog reappear?

*Hint:* Manager/broker redelivery requires correlation, idempotent sinks, and `JobInstance`-level recovery.

**Q7.** A burst lasts 20 seconds while autoscaling takes two minutes to ready new workers. Will autoscaling absorb the burst?

*Hint:* No. You need pre-warming or durable buffers/admission covering that startup lag before draining.

**Q8.** Once queue depth hits 0, can you declare the job completely finished?

*Hint:* No. Messages may remain unACKed/in-flight, straggler partitions may still run, or downstream outputs may not be published yet; check `JobRepository` and business reconciliation.

## 21. Production Deployment Checklist

- [ ] Measured arrival rates and committed throughput across multiple resolutions and seasonal events.
- [ ] Profiled peak/burst intensity, duration, payload sizes, and processing cost.
- [ ] Anchored business SLAs to **commit/publish completion**, not request acceptance.
- [ ] Calculated backlog growth, time-to-fill, drain time, and retention budgets.
- [ ] Budgeted headroom for latency variance, retries, and worker warm-up.
- [ ] Enforced queue/broker capacity quotas and explicit timeout/rejection policies.
- [ ] Verified producers/admission respond to pause/block/slowdown signals when downstreams slow.
- [ ] Maintained durable sources/manifests so full queues or JVM crashes never lose data.
- [ ] Bounded `TaskExecutor` pools/queues; never silently discarded rejected tasks.
- [ ] Avoided treating `gridSize` as a hard cap on partitioners or clusters.
- [ ] Configured `@StepScope` readers with frozen snapshots and deterministic sort keys for restarts.
- [ ] Balanced partition costs so single large files/ranges do not become stragglers.
- [ ] Benchmarked chunk size and worker count independently while tracking DB commit latency.
- [ ] Enforced DB connection and API quotas per pod and **cluster-wide**.
- [ ] Implemented request/reply correlation, broker quotas, and in-flight budgets for remote chunking.
- [ ] Verified RabbitMQ prefetch or Kafka lag/offset semantics if used.
- [ ] Enforced global scheduler admission to prevent unbounded overlapping business windows.
- [ ] Factored detection/startup/warm-up delays and scale-in safety into autoscaling.
- [ ] Configured bounded retries with backoff/jitter without cross-layer retry amplification.
- [ ] Built idempotent worker writers plus outboxes/deduplication for external side effects.
- [ ] Kept `JobInstance`/manifests and partition names immutable across post-peak restarts.
- [ ] Tested sustained peaks, short bursts, repeated bursts, backlog drains, and resource saturation.
- [ ] Injected DB/API 429/503s, broker outages, worker crashes, and post-commit reply loss.
- [ ] Monitored queue age, in-flight counts, committed rates, retries, rejected tasks, and saturation.
- [ ] Added **reconciliation mismatch** alerts rather than alerting solely on low throughput.
- [ ] Documented runbooks covering stop/pause, quiesce/fencing, drain, restart, reconciliation, and publishing.
- [ ] Verified business totals, unique record counts, and output versions prior to release.
- [ ] Benchmarked under identical snapshots with explicit cold/warm cache labels and repeatable runs.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, partitioning, and remote chunking.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `TaskExecutor`, `gridSize`, and `throttleLimit` deprecation.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): manager/worker chunk requests, replies, and partition handlers.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ExecutionContext`, `ItemStream`, and restarts.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): `JdbcPagingItemReader`, paging, and sort keys.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor`, pool sizing, and task rejection.
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html): channel adapters, bounded queues, and handoff behavior.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): QoS/prefetch limiting unacked deliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): transport ACKs and publisher confirms.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): `max.poll.records`, group liveness, and offset semantics.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): controller cadence, metrics, and scaling decisions.
- [KEDA — Scalers](https://keda.sh/docs/latest/scalers/): event-driven scaling on queue/lag metrics.
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): conditional UPSERT guarding against replays.

**Takeaway:** **peak load** defines the high load you must prepare for, while **bursts** govern how fast backlogs grow and pressure admission, queues, and workers. A Spring Batch pipeline scales well when it **drains bursts within SLA, stays within resource budgets, avoids retry storms, neither drops nor duplicates data on restart, and proves exact business output**. Size systems around **committed throughput and real bottlenecks**, never thread counts or publisher rates.
