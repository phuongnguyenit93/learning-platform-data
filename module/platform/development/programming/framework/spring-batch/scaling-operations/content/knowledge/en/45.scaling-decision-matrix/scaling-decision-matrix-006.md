# When to Use Remote Partitioning in Spring Batch?

## 1. The Decision Problem

**Remote partitioning** is a Spring Batch scaling option when a data-processing step can be split into multiple **independent** slices, each running as a worker step on a separate process or machine. The manager partitions the work, dispatches execution requests to workers, and aggregates status through `JobRepository`. Each worker independently reads, processes, and writes data within its assigned partition range.

In the **Scaling Decision Matrix** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, the goal is choosing an architecture grounded in **actual bottlenecks, data independence, thread-safety requirements, retry/restart semantics, and operational cost**. Remote partitioning fits when a single process or machine's capacity is truly the limit and partitions can execute independently; it does not automatically fix an overloaded database, a shared rate-limited API, or an algorithm requiring global state.

After this lesson, you should be able to answer:

- When are a multi-threaded step or local partitioning sufficient, and when do you need workers on other hosts?
- Which conditions must be proven before distributing a step?
- How should partitions be sliced by ID, time, tenant, shard, or file to avoid duplicate or missing records?
- How do manager, workers, message broker, and `JobRepository` coordinate across failures, retries, and restarts?
- What must you measure to confirm remote partitioning delivers more value than its operational cost?

## 2. How Does Remote Partitioning Work?

```mermaid
flowchart LR
    A[Job launcher] --> M[Manager step]
    M --> P[Partitioner: create ExecutionContext per partition]
    P --> Q[Request channel over broker]
    Q --> W1[Worker A: reader → processor → writer]
    Q --> W2[Worker B: reader → processor → writer]
    Q --> W3[Worker C: reader → processor → writer]
    W1 <--> R[(Shared JobRepository)]
    W2 <--> R
    W3 <--> R
    M <--> R
    W1 --> S[Status / reply]
    W2 --> S
    W3 --> S
    S --> M
```

Core components:

1. **Manager step** runs inside the main job, uses a `Partitioner` to define slices, and creates the corresponding `StepExecution`s.
2. **Partition `ExecutionContext`** holds compact parameters such as `minId`, `maxIdExclusive`, `tenantId`, or file URI; it does not need to carry data payloads.
3. **Remote-capable `PartitionHandler`** dispatches work via Spring Batch Integration and request/reply channels over Spring Integration, RabbitMQ, JMS, or an appropriate adapter.
4. **Workers** receive requests, look up the associated `StepExecution`, and execute the worker step. Each worker has its own reader, processor, writer, and transaction.
5. **Shared persistent `JobRepository`** records progress and outcomes of `StepExecution`s, enabling the manager to track state and handle restarts per Spring Batch semantics.

Key point to remember: the manager normally sends **partition execution directives**, not individual business records, over the broker. Workers have access to the corresponding data source to read and write on their own. That is the fundamental difference from **remote chunking**.

## 3. Mandatory Prerequisites Before Choosing It

Treat these as design gates. If any gate is unmet, fix the design before adding workers.

| Condition | How to verify | If unmet |
|---|---|---|
| **Disjoint data partitioning** | Every record belongs to exactly one partition; range queries or file lists have crisp criteria | Risk of duplicate or skipped records; redesign partitioner |
| **Independent execution** | Workers do not need another worker's mutable state; output does not depend on global order | Use sequential processing, staged steps, or a dedicated reduce/merge stage |
| **Distributable bottleneck** | CPU/heap/I/O on one host is the bottleneck; shared DB/APIs still have capacity | If DB/API is already saturated, adding workers usually makes it worse |
| **Workers can access the data** | Consistent network, credentials, locality, schema/version, and permissions | Adjust data placement or transport architecture |
| **Deduplication and restart support** | Retrying a partition causes no duplicate side effects; checkpoints and business keys are stable | Do not distribute work remotely before outputs are idempotent |
| **Operable distributed stack** | Reliable broker, durable `JobRepository`, per-partition observability, worker deployment | Evaluate local partitioning first |

A **good-fit** example: aggregating 80 million events already sharded by date or tenant, where each partition reads its own shard and writes results keyed uniquely. One machine lacks CPU, while the data store and target database still support parallel queries and transactions.

A **poor-fit** example: a job spending most of its time waiting on a single API capped at 200 requests/second account-wide. Spinning up 20 workers will not bypass the API cap; it only triggers `429` errors and retry storms.

## 4. Architecture Selection Matrix

| Criterion | Single-thread step | Multi-threaded step | Parallel steps | Local partitioning | **Remote partitioning** | Remote chunking |
|---|---|---|---|---|---|---|
| Execution scope | Single thread | Multiple threads in one step | Parallel steps in one JVM | Multiple partitions in one JVM | Multiple partitions across multiple JVMs/hosts | Manager reads/splits chunks; remote workers process chunks |
| Data splitting | Not required | Requires concurrency-compatible reader and processing | By separate step logic | Requires `Partitioner` | Requires `Partitioner` | Chunks built by manager reader |
| Bound by single-host CPU/heap | Yes | Still yes | Still yes | Still yes | **Can exceed single-host limits** | Can offload processing load from manager |
| Records crossing broker | None | None | None | None | Usually only per-partition requests/replies | Typically full chunk payloads and replies |
| Implementation complexity | Low | Medium | Medium | Medium | High | High |
| Best suited for | Small load, order-sensitive | I/O-bound or spare CPU in one JVM | Independent stages | Splittable data, one machine suffices | **Splittable data needing multiple nodes** | Centralized reader, remote-able processor/writer |
| Risk hotspots | Long duration | Thread safety | Resource contention | Skew, reader state | Broker, worker versions, distributed restarts | Manager bottleneck, high message volume |

**Incremental complexity path:** measure sequential job → tune SQL and chunks → consider multi-threaded or parallel steps → consider local partitioning if data splits cleanly → move to remote partitioning only when one JVM genuinely lacks capacity and your team can operate multiple nodes.

```mermaid
flowchart TD
    A[Need to cut batch runtime?] --> B{Bottleneck identified?}
    B -- No --> C[Measure CPU, DB, I/O, API, and chunks]
    C --> B
    B -- Yes --> D{Data splittable into independent partitions?}
    D -- No --> E[Redesign pipeline / parallel steps / remote chunking if fit]
    D -- Yes --> F{Single JVM has CPU/heap and easily meets SLA?}
    F -- Yes --> G[Prefer local partitioning]
    F -- No --> H{Shared DB/API/storage and network have multi-node capacity?}
    H -- No --> I[Resolve shared resource bottleneck first]
    H -- Yes --> J{Broker, repository, idempotency, observability ready?}
    J -- No --> K[Build ops foundation and bounded pilot]
    J -- Yes --> L[Pilot remote partitioning and measure real speedup]
```

### Distinguishing Remote Partitioning and Remote Chunking with One Question

**Who owns reading the data?** In remote partitioning, each worker can have its own reader and read its assigned slice directly. In remote chunking, the manager typically reads items, builds chunks, and ships chunks over middleware to workers. If data sits across shards that workers can read directly, remote partitioning avoids funneling millions of items through the manager. If the source only supports one centralized reader while downstream processing is heavy, remote chunking may fit better.

## 5. Estimating Gains: Will Remote Partitioning Actually Be Faster?

Suppose the sequential job takes `T1` and partitions execute across `W` workers. Total runtime is roughly:

\[
T_W \approx T_{startup} + \max_{w=1..W}\left(\sum_{p \in P_w} T_p\right) + T_{coordination} + T_{contention}
\]

Here `P_w` is the set of partitions handled by worker `w`. Terms account for worker startup/discovery, partition processing, request/reply transport, repository access, database contention, and job wrap-up. This formula is a mental estimation model, not a runtime guarantee.

Key metrics to watch:

\[
Speedup = \frac{T_1}{T_W}, \qquad Efficiency = \frac{Speedup}{W}
\]

`Efficiency` drops when workers sit idle, partitions are unbalanced, or shared resources saturate. Illustrative numbers on the same workload and infrastructure:

| Concurrent workers | Completion time | Speedup vs. 1 worker | Observation |
|---:|---:|---:|---|
| 1 | 240 min | 1.00x | Initial baseline |
| 4 | 85 min | 2.82x | Clear gain |
| 8 | 70 min | 3.43x | Diminishing returns |
| 16 | 72 min | 3.33x | Signs of resource contention |

In this situation, 16 workers is not the best choice. Inspect connection pools, DB throughput, disk IOPS, and slow-partition skew before adding more workers. Numbers in the table are **illustrative only** and must be replaced with real benchmarks.

### Why Adding Nodes Still Might Not Speed Things Up

- **Shared database is the bottleneck:** many workers scanning tables cause I/O saturation and lock contention.
- **Data source sits far from workers:** network latency and payload transfer dominate runtime.
- **Partitions are too tiny:** startup, metadata writes, and messaging outweigh processing time.
- **Partitions are heavily skewed:** 15 workers finish early while one partition runs for hours.
- **Trailing synchronization stage:** global merge, sort, or single-file export remains sequential.
- **Retries scale with concurrency:** many workers hit timeouts simultaneously and retry together.

Consequently, scaling decisions must rest on **job completion time, business output correctness, and resource cost**, not just messages/sec or active thread counts.

## 6. Choosing a Partition Key and Slicing Strategy

A good partition has **crisp boundaries, a stable name, enough size to amortize overhead, yet small enough granularity for load balancing and useful restarts**.

| Partition key | When to use | Risks to handle |
|---|---|---|
| ID range `[fromId, toId)` | Numeric-keyed tables with indexed range scans | Sparse IDs, newly arriving rows, uneven row counts per range |
| Time interval `[from, to)` | Daily/hourly logs or events, immutable data | Late-arriving data, timezones, boundary overlaps |
| Tenant or account | Independent tenant boundaries | Skew when large tenants dwarf small ones |
| File/object shard | Multi-file sources on storage | Huge files, files mutating mid-job, processing order |
| Physical shard / DB partition | Storage is already sharded | Routing workers to the right shard, cross-region cost |
| Fixed ID manifest | Replays/audits, irregular subsets | Effort to generate and persist stable lists |

### ID Range Partitioning Example in Spring Batch 5.x

The code below shows a pure `Partitioner`; dispatching requests to remote workers is configured separately via Spring Batch Integration. Each range uses an inclusive lower bound and exclusive upper bound to avoid boundary duplicates.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class IdRangePartitioner implements Partitioner {
    private final long fromInclusive;
    private final long toExclusive;

    public IdRangePartitioner(long fromInclusive, long toExclusive) {
        if (toExclusive < fromInclusive) {
            throw new IllegalArgumentException("Invalid range");
        }
        this.fromInclusive = fromInclusive;
        this.toExclusive = toExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long total = Math.subtractExact(toExclusive, fromInclusive);
        if (total == 0) return result;

        long width = total / gridSize + (total % gridSize == 0 ? 0 : 1);
        int index = 0;
        for (long from = fromInclusive; from < toExclusive;) {
            long to = from + Math.min(width, toExclusive - from);
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toIdExclusive", to);
            result.put("partition-" + index++, context);
            from = to;
        }
        return result;
    }
}
```

The worker's reader must use the **exact same pair of bounds** from the step execution context, for example:

```sql
SELECT id, customer_id, amount
FROM orders
WHERE id >= :fromId AND id < :toIdExclusive
ORDER BY id;
```

The reader bean can be `@StepScope`d to inject `#{stepExecutionContext['fromId']}` and `#{stepExecutionContext['toIdExclusive']}` per partition. Use a restartable reader that persists `ExecutionContext` properly. The snippet illustrates Spring Batch **5.x**: in Spring Batch 6, some infrastructure/item packages were reorganized, so check the exact API for your version before copying imports verbatim.

**Important:** `fromInclusive`, `toExclusive`, `gridSize`, and partition naming must stay stable across a job restart. Never recompute a dynamic upper bound from `MAX(id)` on each restart and alter the dataset of an in-flight `JobInstance`. For mutating sources, use a snapshot, watermark, or frozen manifest; for sparse IDs and skewed data, slice by actual row counts or work statistics rather than equal numeric widths.

### Never Use Offset Pagination on a Mutating Set

If multiple workers run `OFFSET ... LIMIT ...` over a table concurrently receiving inserts, deletes, or filter-column updates, pages shift, causing duplicated or missed rows. Use indexed keyset/range queries with fixed bounds. For irregular partition lists, persist a manifest of business IDs assigning each ID to exactly one partition.

## 7. How Do `gridSize`, Partition Count, and Concurrency Differ?

Three easily confused concepts:

- **Partition count (`P`)** is the number of slices the `Partitioner` actually emits. It governs granularity and balance, and drives `StepExecution` count and management overhead.
- **`gridSize`** is a value passed by the manager to hint the desired partition count or dispatch sizing, depending on the partition handler implementation. It is not a guarantee that exactly that many workers will run.
- **Worker concurrency (`W`)** is how many partitions run concurrently across the worker fleet, determined by worker processes, executor threads, broker prefetch, and resources. Usually `P >= W` is desirable so workers can pick up subsequent slices as they finish.

For example, with 24 partitions and 6 workers each handling 1 partition at a time: ideally work takes roughly 4 waves, though uneven partitions and retries can extend total runtime. If you only create 3 partitions for 12 workers, at least 9 workers will have no partitions to execute concurrently.

Sizing guidelines:

1. Benchmark a representative partition's duration; pick a size large enough that network and `JobRepository` overhead do not dominate.
2. Pick a partition count moderately above expected concurrency to avoid idle workers, without creating millions of micro-partitions.
3. Slice by **processing volume** rather than raw ID span width whenever record density or per-record cost varies sharply.
4. Cap concurrency by DB, API, and storage capacity. For instance, 10 workers with an 8-connection pool each can demand up to 80 connections for batch alone; reserve capacity for other apps.
5. Snapshot partitioning parameters and partition names so restarts produce consistent slices.

## 8. Manager/Worker Implementation: Essential Components

In Spring Batch Integration, a remote partitioning design typically pairs a manager-side `MessageChannelPartitionHandler` or remote-partitioning builder with a worker-side handler receiving `StepExecutionRequest`s. Factory/builder names, channel wiring methods, and package paths vary by Spring Batch version; stick to one coherent API version instead of mixing 5.x and 6.x examples.

```text
Manager JVM
  Job / manager step
    ├── Partitioner: builds partitionName -> ExecutionContext
    ├── PartitionHandler: emits StepExecutionRequest
    ├── outbound channel -> durable transport
    └── inbound reply/JobRepository -> aggregates partition status

Broker / Spring Integration
  request destination (durable, bounded retry/dead-letter)
  reply destination (clear routing and correlation)

Worker JVM (multiple replicas possible)
  inbound request -> StepExecutionRequestHandler
    └── worker step
         ├── @StepScope ItemReader from ExecutionContext
         ├── ItemProcessor (if present)
         └── ItemWriter + transaction
  outbound reply -> manager
```

Mandatory configuration checklist:

| Component | Verification requirement |
|---|---|
| `JobRepository` | Manager and workers point to the same durable metadata store; matching schema, version, and transactions |
| `JobExplorer`/step lookup | Workers fetch the exact `JobExecution`/`StepExecution`; manager queries accurate status |
| Broker and Spring Integration | Request/reply routing, correlation, durable delivery, timeouts, and redelivery behavior are explicitly configured |
| Worker step | Step name matches manager requests; step-scoped beans bind the right partition context |
| Security | Workers access only intended DBs/buckets/shards with proper credentials; channel traffic is secured |
| Observability | Logs/metrics include `jobExecutionId`, `stepExecutionId`, partition name, and trace/campaign ID |
| Deployment lifecycle | Manager/worker/protocol versions are compatible; worker rollouts are coordinated with running jobs |

`ExecutionContext` should hold compact serializable parameters; avoid stuffing full files, sensitive payloads, or version-fragile objects into it. Having a broker does not guarantee exactly-once execution: a request can be redelivered if a crash happens between commit and ack.

## 9. Retry, Restart, and Duplicate-Free Output

Remote partitioning has **two layers of failure**:

1. Worker-step failures: reader/process/write can retry or skip per step configuration with chunk rollback. `StepExecution` reflects progress and status.
2. Distributed infrastructure failures: manager, worker, or broker can drop connections, delay replies, redeliver requests, or restart mid-partition.

Distinguish *retrying an item/chunk* from *restarting a partition* and *restarting the entire job*. On job restart, Spring Batch can re-execute incomplete partitions according to metadata, requiring **stable partition names and data ranges**. A worker committing output before recording completion status is a classic source of duplicates.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as DB / output
    M->>Q: Request to run partition-7
    Q->>W: Deliver request
    W->>D: Write chunk successfully
    D-->>W: Commit
    Note over W,Q: Worker crashes before reply/ack
    Q->>W: Redeliver or manager restarts
    W->>D: May reprocess previous work
    Note over D: Must prevent duplicates / use checkpoints
```

Safeguards to combine:

- **Checkpoint via `ExecutionContext`** on reader/step, updating state only alongside the corresponding durable transaction.
- **Idempotent writer** backed by business keys, unique constraints, or conditional `UPSERT`; avoid non-rollbackable side effects in processors.
- **Outbox/transactional boundary** when emitting events or calling external systems requiring reliable delivery. DB transactions do not span RabbitMQ/Kafka or REST automatically.
- **Fixed partition bounds** and checking `StepExecution` before reprocessing stale requests; never delete metadata manually to force a rerun.
- **Bounded retries** with exponential backoff and jitter when multiple workers hit a failing shared dependency.
- **Final reconciliation**: total valid input records equal successfully written records plus legitimately rejected records; request dispatch count is not successful item count.

If the business strictly requires global processing order, independent partitions cannot guarantee that order. Add a dedicated merge/sort/aggregate phase or choose a different architecture.

## 10. Observing and Handling Slow or Disconnected Workers

Every partition needs logs correlated with `jobExecutionId`, `stepExecutionId`, `partitionName`, `workerId`, and `traceId`. Watching only the top-level `JobExecution` status is insufficient to pinpoint a partition causing tail latency.

| Metric | Operational question |
|---|---|
| Partitions in `STARTING`/`STARTED`/`COMPLETED`/`FAILED` | Which slices are running, done, or awaiting recovery? |
| Partition duration p50/p95/max | Is skew causing one partition to drag out the whole job? |
| `readCount`, `writeCount`, `skipCount`, rollback count | Which worker hits bad data, rollbacks, or unusually low writes? |
| Broker request/reply lag, redeliveries, DLQ | Are requests backlogged, replies lost, or messages redelivering? |
| DB pool usage, lock waits, IOPS, query latency | Have we scaled workers past DB capacity? |
| Worker CPU/heap/GC, network throughput | CPU-bound or network-bound; is any worker overloaded? |
| Output throughput and total job duration | Does scaling actually meet SLA at acceptable cost? |

**When a worker disappears:** inspect `StepExecution` metadata and active processing before manually replaying. A lost reply **does not prove** the worker write failed. Combine repository state, transport heartbeats/timeouts, idempotency, and Spring Batch Integration restart mechanics. Never treat every timeout as safe for unbounded replay.

**When one partition is very slow:** check cardinality stats, data cost, and worker resources. If a partition consistently skews, adjust partition generation **on the next new job run** or follow a controlled checkpoint migration procedure; never mutate partition ranges of a restarting `JobInstance` arbitrarily.

## 11. Practical Scenario: Multi-Tenant Transaction Reconciliation

A company reconciles 40 million transactions nightly, partitioned by `tenantId` and `transactionId`. Today's single-JVM job maxes out CPU while the read/write database still has headroom. SLA requires completion before 06:00.

Pilot design:

1. Capture a snapshot or watermark freezing the reconciliation period's transactions; build an immutable partition manifest.
2. Split large tenants into multiple transaction-ID ranges and group small tenants into balanced partitions; every transaction belongs to exactly one partition.
3. Manager dispatches partition names and data bounds to the broker; workers query the source directly with `@StepScope` readers.
4. Each worker writes reconciliation results under unique key `(period, tenantId, transactionId)` or equivalent idempotent logic; restarts will not duplicate rows.
5. Benchmark 1, 4, 8, and 16 workers on the same snapshot, tracking both job runtime and database utilization.
6. Pick the lowest concurrency meeting SLA with operational headroom, then test worker crashes, lost replies, and job restarts.

If worker CPU drops when scaling from 8 to 16 while DB lock waits and p99 query latency surge, the real bottleneck has shifted to the DB. At that point, index tuning, write patterns, and physical partitioning matter far more than adding workers.

### Two Counterexamples Worth Another Solution

**Counterexample 1 — One unsplittable sequential file:** a single compressed file must be decompressed and parsed sequentially, with the parser holding state dependent on prior lines. Remote partitioning cannot manufacture independent slices out of it. You can split/normalize the file in an upstream stage before partitioning, or keep a centralized reader and consider remote chunking if downstream computation is heavy enough.

**Counterexample 2 — Writing one global aggregate:** every item updates a single counter row or shared output file. Distributing across workers increases lock and I/O contention. Use per-partition partial aggregation followed by a controlled final reduction step.

## 12. Pre-Deployment Decision Checklist

Fill this table from real measurements rather than intuition:

| Question | Evidence to collect | Decision if the answer is "no" |
|---|---|---|
| Is load large enough that processing time significantly outweighs coordination overhead? | Job profiling, chunk duration, partition duration | Keep simple or use local partitioning |
| Are partition boundaries crisp and non-overlapping? | SQL ranges, manifest, partition coverage tests | Redesign partition key |
| Can CPU/heap/I/O capacity scale independently? | Resource profiles and scale-up/scale-out benchmarks | Optimize single node first |
| Do shared DB/API/storage have sufficient headroom? | Pool saturation, rate limits, p95 latency, IOPS | Address shared resource first |
| Can workers reach both sources and targets? | Connectivity/security/schema tests | Adjust data locality or architecture |
| Do retries/restarts avoid duplicating business side effects? | Fault injection, unique keys, outbox/dedup | Add idempotency and checkpoints |
| Can you reliably operate the broker, repository, and worker fleet? | Dashboards, alerts, rollouts, runbooks | Choose a simpler architecture |
| Does the pilot prove gains outweigh cost? | Speedup, cost/node, error rate, SLA, runtime | Hold off production rollout |

**Decision rule:** remote partitioning is typically worth choosing when three conditions hold **together**: (1) data splits cleanly and processes independently; (2) the primary bottleneck sits in horizontally scalable resources while shared dependencies still have capacity; (3) the team already has or is ready to invest in a broker, shared `JobRepository`, idempotency, observability, and worker operations. Missing any one of the three, resolve that gap first.

## 13. Review Questions and Design Exercise

1. Why shouldn't an I/O-bound job hitting 100% IOPS on a single database move straight to remote partitioning?
2. Between remote partitioning and remote chunking, what data crosses the broker, and where does the reader actually execute?
3. Does `gridSize = 20` mean 20 workers are running concurrently? What actually determines concurrency?
4. How would you slice 2 million transactions with sparse IDs and a few tenants 100x larger than the rest to avoid skew?
5. After a worker writes successfully but the reply is lost, what state might the manager see? What design prevents duplicate writes on redelivery?
6. Which metrics indicate adding more workers no longer improves speedup?
7. If a partitioner changes ranges during a restart, what risks arise in `ExecutionContext` and output data?

**Exercise:** a job processes 120 independent Parquet files on object storage, where 6 large files account for 70% of total bytes. Propose a partition manifest, stable naming scheme, initial `gridSize`/worker concurrency, restartable reader, idempotent writer, strategy for oversized files, and a dashboard separating throughput from tail latency. Explain why both file count and file size must be considered together when partitioning.

## 14. Key Takeaways

- Remote partitioning **distributes independent steps**, with workers reading data wherever they have access; the broker typically carries coordination directives rather than chunk payloads as in remote chunking.
- The decision hinges on measured bottlenecks, data splittability, shared dependency headroom, and the operational cost of multiple JVMs.
- Partition names, `ExecutionContext`, input snapshots, and idempotency keys must remain stable so restarts and redeliveries never drop or duplicate results.
- Optimize for **real speedup, tail latency, saturation, and correctness**. More workers or a larger grid size does not automatically make a job faster.
- When remote partitioning does not pay off yet, local partitioning, parallel steps, multi-threaded steps, or query/database tuning can often meet SLAs with a far simpler architecture.
