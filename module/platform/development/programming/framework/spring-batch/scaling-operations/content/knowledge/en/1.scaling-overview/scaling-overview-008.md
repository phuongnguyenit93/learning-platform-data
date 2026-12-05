# The Principle of Choosing the Simplest Solution Before Scaling Spring Batch

## Lesson Objectives

A slow Spring Batch job is not enough reason to conclude that the system needs more threads, a message broker, or multiple worker JVMs. The bottleneck might be a SQL query missing an index, a writer inserting record by record, an unsuitable chunk size, or a rate-limited external API. Moving to a distributed architecture before measuring the root cause forces the team to operate extra components while completion time may not improve at all.

This lesson belongs to the **Scaling Overview** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module. Its central principle is **choosing the least complex architecture proven to meet requirements**, and increasing parallelism only when backed by evidence of benefit. This applies across multi-threaded steps, parallel steps, local partitioning, remote chunking, and remote partitioning, alongside thread safety, retry/restart behavior, and operational capability.

After finishing this lesson, you will be able to:

- Explain why you must measure and optimize sequential execution before scaling out with concurrency.
- Distinguish solutions that are **simple in configuration** from solutions that are **simple to recover, restart, and operate**.
- Build an architectural escalation roadmap from a baseline to distributed processing grounded in actual bottlenecks.
- Set stopping criteria: when throughput is good enough, and when adding workers turns counterproductive.
- Outline verification tests for thread safety, data correctness, idempotency, and recovery before scaling.
- Justify architectural choices using SLA metrics, resource budgets, and maintenance costs.

## 1. What Does “Simplicity First” Mean?

“Simplicity first” is a design and verification principle—not a mandate that every job must stay single-threaded forever.

A **context-appropriate** simple solution has these traits:

1. **Meets measurable goals:** completes data on time, accurately, and within resource limits.
2. **Minimal coordination mechanisms:** just enough threads, partitions, JVMs, queues, and distributed state.
3. **Clear data boundaries:** knows exactly which slice of data is read, processed, and written.
4. **Recoverable failures:** checkpointing, retry, and restart states are verifiable.
5. **Operable:** logs, metrics, alerts, config rollbacks, and incident runbooks stay within the team's capacity.

For instance, if a sequential step processes 5 million items in 6 minutes while the SLA is 15 minutes, adding eight workers likely adds no real value. The system would pay extra deployment, monitoring, and data-debugging costs for unneeded time savings.

Conversely, if the SLA is only 2 minutes, one JVM is nearly CPU-saturated, and the data splits cleanly by independent ID ranges, partitioning may be the **simplest solution that meets requirements**, even with more configuration than a sequential step.

### Simplicity Across Multiple Dimensions

| Evaluation Dimension | Sign of Simplicity | Typical Cost Added When Increasing Parallelism |
| --- | --- | --- |
| **Configuration** | Few beans, executors, channels, and handlers | Adding `TaskExecutor`, `Partitioner`, broker, workers |
| **Data** | Single stream with clear checkpoints | Splitting data ranges, reconciling partitions, preventing duplicates |
| **State** | Fewer `StepExecution`s and concurrent states | Multiple checkpoints, running/failed/pending workers |
| **Resources** | Easy to bound CPU, heap, and connections | Multiple transactions, contention, pools across JVMs |
| **Recovery** | One stop point and clear restart flow | Timeouts, reprocessed slices, late messages |
| **Operations** | Relatively centralized logs and metrics | Correlation IDs, queues, multiple containers, alerts |

A change with fewer lines of code is not necessarily simpler for the system. For example, adding **`.taskExecutor(...)`** is very short, yet if the `ItemReader` holds a mutable cursor, the effort to guarantee zero missed items on restart may exceed designing clean local partitioning from the start.

## 2. Do Not Start with Worker Count: Start with Business Requirements

Before picking a model, define what **“fast enough”** means.

For a batch processing \(N\) items within a deadline of \(D\) seconds, the minimum average input rate is:

\[
R_{\mathrm{required}}=\frac{N}{D}
\]

For example, processing **9,000,000 items** within **30 minutes**:

\[
R_{\mathrm{required}}=\frac{9\,000\,000}{30\times60}
=5\,000\ \mathrm{items/s}
\]

5,000 items/s is only the ideal floor if the entire window goes purely to processing. In reality, you also have job startup, connections, dependent steps, reconciliation, output storage, and failure headroom. Therefore, also specify:

- **Completion SLA:** input cutoff time, hard finish deadline, and date/tenant boundaries.
- **Valid data volume:** input counts, filter/skip ratios, and expected output counts.
- **Consistency:** is a snapshot needed, and is strict ordering required?
- **Reliability:** allowed retry counts, maximum restart window, and bad-record handling policy.
- **Budget:** CPU, RAM, DB connections, API quotas, message broker cost, and on-call staffing.
- **Growth:** current volume and verifiable projections for upcoming cycles.

If the requirement is only “make the job faster,” raising concurrency lacks both a success criterion and a stopping criterion.

### Evaluating by Output Results

A job whose processor filters 30% of inputs has different **read throughput** and **write throughput**. Define metrics clearly:

\[
R_{\mathrm{read}}=\frac{\mathrm{readCount}}{T_{\mathrm{step}}},
\qquad
R_{\mathrm{write}}=\frac{\mathrm{writeCount}}{T_{\mathrm{step}}}
\]

When comparing options, use the same dataset and identical filter/skip rules. Higher throughput with missing, duplicate, or unexpectedly skipped records does not count as success.

## 3. Step One: Capture a Measurable Baseline

A useful baseline can be a **sequential chunk-oriented step** using your existing data source and writer, run on a sufficiently representative dataset.

~~~mermaid
flowchart LR
    A["Data source"] --> B["Reader"]
    B --> C["Processor"]
    C --> D["Writer"]
    D --> E["Commit chunk"]
    E -. "Continue" .-> B
~~~

Record at minimum:

| Category | Data to Collect | Question Answered |
| --- | --- | --- |
| **Batch results** | `readCount`, `writeCount`, `filterCount`, `skipCount` | How many items were truly processed accurately? |
| **Timing** | Job/Step elapsed time, chunk duration | Where is time being spent? |
| **Reader** | Query latency, rows scanned, fetch/page time | Is reading the bottleneck? |
| **Processor** | CPU, allocations, processing time/item | Are we compute-constrained? |
| **Writer** | Batch write latency, commit duration | Are writes slow due to SQL or transactions? |
| **Database** | Active connections, lock waits, I/O, log pressure | Can the DB absorb additional load? |
| **Application** | CPU, heap, GC pauses, active threads | Has a single JVM reached its limit? |
| **Reliability** | `rollbackCount`, retries, errors, restart duration | Is the current configuration reliable? |

You do not need a full distributed tracing platform to establish your first baseline. `StepExecution` records, timestamped logs, JDBC metrics, and DB monitoring telemetry already provide plenty of actionable data.

### Reading Metrics Correctly

- **Low CPU and high DB lock waits:** adding threads may increase locking; inspect SQL and transactions.
- **Single-JVM CPU near limit while DB is idle:** good reason to test parallelization or additional JVMs.
- **Reader dominates runtime:** tune queries/indexes/paging before adding processing workers.
- **Writer sends one record at a time:** check batch writers and commit intervals.
- **GC rises as chunk grows:** chunks may be too large or object allocations need tuning.
- **Job is fast on small data but collapses on large data:** check query plans, data distribution, I/O resources, caches, and transaction scaling.

**A baseline must be data-accurate.** A run reporting `COMPLETED` while duplicating or dropping items cannot serve as a trustworthy speed benchmark.

## 4. Example Sequential Step as a Benchmark Anchor

The Java configuration below illustrates a Spring Batch 5.x step with a fixed commit interval. It is an easily observable starting point before moving to a multi-threaded step or partitioning.

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ImportJobSteps {

    public record SourceOrder(long id, long amountCents) {}
    public record TargetOrder(long orderId, long amountCents) {}

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<SourceOrder> orderReader,
            ItemProcessor<SourceOrder, TargetOrder> processor,
            ItemWriter<TargetOrder> orderWriter) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<SourceOrder, TargetOrder>chunk(250, transactionManager)
                .reader(orderReader)
                .processor(processor)
                .writer(orderWriter)
                .build();
    }
}
~~~

This example assumes the application provides the corresponding reader/processor/writer beans and manages `JobRepository`/`transactionManager`. The code illustrates step structure, **not a complete application**. The chunk size **250** is a starting test anchor, not a universally optimal default.

Before adding concurrency, verify that the reader queries the source efficiently, the writer batches properly, and checkpoints behave accurately after a mid-run stop. These optimizations generally carry far less architectural impact than adding workers.

## 5. Optimize Internally Before Scaling Out in Parallel

When the baseline bottlenecks on one specific operation, fix that operation directly.

### 5.1. Optimize the Reader

A query lacking a suitable index can force the DB to scan far more data than the records needed. Example:

~~~sql
SELECT id, customer_id, amount_cents
FROM orders
WHERE business_date = :businessDate
  AND id > :lastSeenId
ORDER BY id
LIMIT :pageSize;
~~~

This query illustrates keyset pagination; exact syntax and execution vary across DB engines. Inspect **EXPLAIN/EXPLAIN ANALYZE**, indexes, rows scanned, and actual timings. With a filter on `business_date` and sorting on `id`, a composite index may be worth evaluating, though no single index fits all workloads.

Improvements to try:

- Select only needed columns and avoid overly heavy object mapping.
- Define a deterministic read order, especially for restarts.
- Compare cursor vs. paging readers for your specific driver/DB.
- Tune fetch size/page size independently of chunk size.
- Avoid per-item API calls or auxiliary lookups when batching is possible.
- Lock a snapshot/high-watermark when source data mutates during job execution.

If a reader runs a 30-second full table scan per page, spawning eight readers may simply multiply DB pressure severalfold.

### 5.2. Optimize the Writer

When writing to a DB, a writer issuing batched SQL reduces round-trip overhead compared to single-row statements per item. Spring Batch offers **`JdbcBatchItemWriter`**; actual gains still depend on driver, DB, SQL, and indexes.

~~~java
@Bean
public JdbcBatchItemWriter<TargetOrder> orderWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<TargetOrder>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO order_summary (order_id, amount_cents)
                 VALUES (?, ?)
                 ON CONFLICT (order_id)
                 DO UPDATE SET amount_cents = EXCLUDED.amount_cents
                 """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.orderId());
                ps.setLong(2, item.amountCents());
            })
            .build();
}
~~~

This example uses **PostgreSQL** syntax and assumes the `TargetOrder` record from the earlier snippet, with imports and infrastructure beans declared. The target table requires a `UNIQUE`/`PRIMARY KEY` constraint on `order_id` for `ON CONFLICT`. Such an upsert is only valid when business logic permits overwriting values for the same key; cumulative updates or external side effects require dedicated idempotency.

### 5.3. Test Commit Intervals in a Controlled Way

**Commit interval** sets the target input items per chunk. Too small creates excessive transactions and checkpoints; too large holds memory, locks, and transactions longer, inflating rework on failure.

| Test | What to Measure | Warning Signs |
| --- | --- | --- |
| Chunk 50 | Throughput, `commitCount`, latency | Is commit overhead dominating? |
| Chunk 100 | Write latency, DB I/O | Does batching become more effective? |
| Chunk 250 | Throughput, heap, rollbacks | How does the balance look? |
| Chunk 500 | Transaction duration, lock waits | Are transactions stretching too long? |
| Chunk 1,000 | Peak heap, retry cost | Does raising chunk size still help speed? |

These figures are **illustrative checkpoints**, not standard defaults for every system. Page size, fetch size, and JDBC batch size are distinct settings; never treat them as synonymous with commit interval.

### 5.4. Set a Stopping Point

If optimizing SQL, batch writers, and chunk size already gets the job done on time with load headroom and reliable restarts, that may be a **sensible stopping point**. There is no need to introduce messaging infrastructure merely because parallel execution is possible.

## 6. Evidence-Based Parallelism Escalation Roadmap

A typical roadmap offers these options; these are **branches to choose from**, not a mandatory ladder where every tier must be built.

~~~mermaid
flowchart TD
    A["Measure sequential baseline"] --> B{"Meets SLA and recovery requirements?"}
    B -->|Yes| C["Keep current architecture<br/>monitor growth"]
    B -->|No| D["Optimize reader, writer,<br/>chunk, SQL, and DB"]
    D --> E{"Meets requirements now?"}
    E -->|Yes| C
    E -->|No| F{"How is the work independent?"}
    F -->|"Multiple independent flows"| G["Parallel steps"]
    F -->|"Independent chunks, thread-safe components"| H["Multi-threaded step"]
    F -->|"Data splittable by key/range"| I["Local partitioning"]
    G --> J["Benchmark + failure/restart"]
    H --> J
    I --> J
    J --> K{"Is one JVM a real limit?"}
    K -->|No| L["Keep local model meeting SLA"]
    K -->|Yes| M{"Can workers read data directly?"}
    M -->|Yes| N["Remote partitioning"]
    M -->|"Manager reads fast enough, payload fits"| O["Remote chunking"]
    N --> P["Benchmark + fault injection + operations"]
    O --> P
~~~

Every escalation in parallelism should answer three questions: **what was the prior bottleneck, by what mechanism does this change relieve it, and what evidence proves the outcome is better?**

## 7. Parallel Steps When Work Is Already Independent

If a job has independent business branches—such as revenue aggregation, inventory metrics, and customer segmentation—**parallel steps** are often simpler to reason about than partitioning a single step.

~~~mermaid
flowchart TB
    J["Job start"] --> S["Split"]
    S --> A["Flow A: sales aggregation"]
    S --> B["Flow B: inventory aggregation"]
    A --> C["Continue when flows<br/>meet completion conditions"]
    B --> C
    C --> D["Report export step"]
~~~

If Flow A takes 9 minutes and Flow B takes 3 minutes, ideal time to the join point is close to **9 minutes** instead of 12 minutes sequentially, plus overhead and infrastructure contention. Running in parallel does not make Flow A faster on its own.

**Use when** flows have independent inputs/outputs and clear join/restart rules. **Avoid when** Flow B consumes unfinished data from Flow A, or flows update shared state without synchronization.

Adding parallel steps does not require distributing across multiple JVMs. If one process has enough CPU/RAM, keeping a single JVM reduces the number of processes to deploy and monitor.

## 8. Multi-Threaded Step When Chunks Can Run Concurrently

A **multi-threaded step** attaches a `TaskExecutor` to a step so multiple chunks run concurrently within **one JVM**. It stays relatively close to sequential step structure, yet is only simple in practice when shared components are thread-safe.

~~~java
@Bean
public TaskExecutor importExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("import-");
    executor.initialize();
    return executor;
}

@Bean
public Step concurrentImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<SourceOrder> reader,
        ItemProcessor<SourceOrder, TargetOrder> processor,
        ItemWriter<TargetOrder> writer,
        @Qualifier("importExecutor") TaskExecutor executor) {

    return new StepBuilder("concurrentImportStep", jobRepository)
            .<SourceOrder, TargetOrder>chunk(250, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
~~~

These snippets assume referenced imports, DTOs, and beans are declared; API style reflects Spring Batch 5.x. Use this configuration only after verifying reader, processor, writer, and restart mechanics. Bean names or the presence of a `TaskExecutor` do **not** guarantee thread safety.

### Verify Before Adding Threads

- **Does the reader hold shared state?** Mutable cursors, file offsets, or counters can duplicate or drop items.
- **Does the processor hold state?** Mutable caches and buffers need thread safety or proper scoping.
- **Does the writer hold state?** Buffers, sessions, connections, and batch writers must be checked under concurrent use.
- **Does order matter?** Chunks may complete out of read order.
- **Are checkpoints safe?** Synchronizing reads does not automatically guarantee accurate restarts under out-of-order commits.
- **Can the DB absorb it?** Concurrent chunks create more concurrent transactions, connections, and locks.

If 2 threads already meet the SLA, scaling to 16 only raises contention—choose the smaller level. Measure throughput, rollbacks, and data reconciliation after every change.

## 9. Local Partitioning When Data Has Clear Boundaries

When an `ItemReader` is hard to share safely yet data splits cleanly by ID, date, tenant, or file, **local partitioning** can be easier to control than a multi-threaded step.

A **`Partitioner`** produces a mapping of partition name → `ExecutionContext`; each worker `StepExecution` reads its own slice through a step-scoped reader.

~~~mermaid
flowchart TB
    M["Manager Step"] --> P["Partitioner"]
    P --> A["partition-0: ID [1, 100001)"]
    P --> B["partition-1: ID [100001, 200001)"]
    P --> C["partition-2: ID [200001, 300001)"]
    A --> W1["Worker Step 0"]
    B --> W2["Worker Step 1"]
    C --> W3["Worker Step 2"]
    W1 --> DB[("Shared source/destination")]
    W2 --> DB
    W3 --> DB
~~~

Illustrative logical input:

~~~yaml
partitionName: partition-1
minIdInclusive: 100001
maxIdExclusive: 200001
~~~

This illustrates **logical payload**, not a Spring Boot configuration file. An actual `Partitioner` populates `ExecutionContext` entries, e.g.:

~~~java
ExecutionContext input = new ExecutionContext();
input.putLong("minIdInclusive", 100_001L);
input.putLong("maxIdExclusive", 200_001L);
~~~

Workers receive them via expressions such as:

~~~java
@StepScope
@Bean
public ItemReader<SourceOrder> partitionReader(
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId,
        DataSource dataSource) {

    if (minId == null || maxId == null || minId >= maxId) {
        throw new IllegalArgumentException("Invalid partition range");
    }

    return new JdbcCursorItemReaderBuilder<SourceOrder>()
            .name("partitionReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, amount_cents
                 FROM orders
                 WHERE id >= ? AND id < ?
                 ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxId);
            })
            .rowMapper((rs, rowNum) ->
                    new SourceOrder(
                            rs.getLong("id"),
                            rs.getLong("amount_cents")))
            .saveState(true)
            .build();
}
~~~

This sample follows Spring Batch 5.x configuration style, assuming imports, DTOs, and infrastructure beans are supplied when integrating. **`@StepScope`** binds reader instances to each partition's `StepExecution`, though it does not replace verifying input consistency.

Local partitioning requires adding a `Partitioner`, worker step, and metadata, yet brings clear benefits:

- Explicit data ownership boundaries, easy to reconcile.
- Each worker step keeps its own `ExecutionContext` and checkpoint.
- Eliminates sharing one mutable reader across threads.
- Can create **more partitions than threads** to smooth out load imbalance.

**In return**, keep partition names/ranges stable across restarts and verify concurrent readers do not slow down the source DB. If the DB is already saturated, local partitioning will not resolve the bottleneck.

## 10. When Should You Escalate to Multiple Processes?

One JVM usually suffices for medium and large jobs if CPU, RAM, I/O, and DB have capacity. Consider multi-process only with evidence that **single-process/single-host limits** block the goal, or when infrastructure requires isolated worker deployments.

Two common Spring Batch patterns:

| Criterion | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| **Who reads data?** | Manager reads, builds chunks | Each worker reads its own slice |
| **Unit transmitted** | Items/chunks via messages | Partition requests/descriptors and related state |
| **Best fit** | Heavy process/write, fast central reader | Data splittable by range/key, multiple readers allowed |
| **New bottlenecks** | Manager, serialization, broker, message size | Source DB, `JobRepository`, partition splitting, worker lifecycle |
| **Operational needs** | Queues, acks, retries, payload compatibility | Manager/workers, metadata, coordination, partition restarts |
| **Data risks** | Chunk redelivered after write commit | Overlapping/missing partitions, worker re-execution |

### Remote Chunking

~~~mermaid
flowchart LR
    S[("Source")] --> M["Manager JVM: read + chunk"]
    M --> Q[["Broker"]]
    Q --> W1["Worker JVM A: process/write"]
    Q --> W2["Worker JVM B: process/write"]
    W1 --> D[("Destination")]
    W2 --> D
    W1 -. "Reply" .-> M
    W2 -. "Reply" .-> M
~~~

Sensible when the manager reads fast, items are not too large to serialize, and processing/writing is the bottleneck. If the manager's reader tops out at 5,000 items/s, adding 10 workers with 50,000 items/s combined capacity will not make the source read any faster.

### Remote Partitioning

~~~mermaid
flowchart TB
    M["Manager JVM: partition"] --> Q[["Coordination channel"]]
    Q --> W1["Worker JVM A: range A"]
    Q --> W2["Worker JVM B: range B"]
    W1 --> D[("Data source and destination")]
    W2 --> D
    R[("Persistent JobRepository")] --- M
    R --- W1
    R --- W2
~~~

Sensible when one JVM lacks resources and the source supports multiple workers reading independent slices. The manager avoids shipping all items through a broker, though many workers can drive total source/target DB load high.

**Costs to budget:** deploying multiple JVMs/pods, networking, brokers/channels, serializers, `JobRepository` updates, timeouts, distributed logging, retries/acks, and cross-version configuration alignment.

Choose multi-process when its benefits and isolation/scaling needs clearly outweigh these costs—not simply because it feels “more powerful” than single-process.

## 11. A Pragmatic Decision Matrix

| Observed Evidence | First Action | When to Consider a Higher-Complexity Model? |
| --- | --- | --- |
| Slow source query, high rows scanned | Tune SQL, indexes, read plan | Once queries are efficient and DB tolerates multiple readers |
| Writer sends single items, commits too often | JDBC batch writer, chunk tuning | When target still has headroom and writer lacks throughput |
| Single-JVM CPU high, data independent | Try threads or local partitioning | When host/JVM hits a genuine limit |
| Independent business flows | Parallel steps | When deployments or resources must isolate per flow |
| Reader holds hard-to-share mutable cursor | Local partitioning with separate readers | When one JVM lacks CPU/RAM |
| Manager reads fast, process/write heavy | Optimize workers; remote chunking if scale-out needed | When broker and payload limits are viable |
| Stable keys/ranges, source allows multiple readers | Local partitioning first | Remote partitioning once local resources cap out |
| Target DB/API at quota/saturation | Optimize target, backpressure, concurrency cap | Once destination capacity has been expanded |
| Sequential run meets SLA with headroom | Keep current design and monitor | When measured volume growth or conditions change |

**Never choose based on row count alone.** A 100-million-small-item job can still fit one JVM if the window is ample and I/O is efficient; conversely, a few hundred thousand items may need distribution if per-item CPU is heavy or deadlines are tight.

## 12. Calculating Speedup and Spotting Saturation

With identical datasets and business logic, use:

\[
\mathrm{Speedup}(p)=\frac{T_1}{T_p}
\]

where \(T_1\) is baseline duration and \(T_p\) is duration after scaling to \(p\) processing units. When runs process identical valid work with identical output definitions, throughput ratios can also be used.

**Parallel efficiency**:

\[
E(p)=\frac{\mathrm{Speedup}(p)}{p}
\]

Efficiency is an indicator, not the sole criterion. For instance, scaling from 4 to 8 workers for a 4% gain may not justify its cost if 4 workers already meet the SLA with headroom.

### Amdahl's Law

If fraction \(s\) of work must stay sequential, ideal speedup is bounded by:

\[
S(p)\leq\frac{1}{s+(1-s)/p}
\]

For example, with 15% sequential time, even using 8 workers:

\[
S(8)\leq\frac{1}{0.15+0.85/8}
\approx3.90
\]

The formula omits networking, `JobRepository`, DB contention, retries, and skewed data; real systems may see lower speedup. If the sequential portion is a single reader, remote chunking can still remain capped at the manager.

### Hypothetical Benchmark Example

| Model | Job Duration | Speedup vs. Baseline | Added Complexity |
| --- | ---: | ---: | --- |
| One sequential step | 60 min | 1.00× | Baseline |
| Query tuning + JDBC batch (still sequential) | 34 min | 1.76× | Low |
| Local partitioning, 2 workers | 23 min | 2.61× | Medium |
| Local partitioning, 4 workers | 19 min | 3.16× | Medium |
| Local partitioning, 8 workers | 18.5 min | 3.24× | Rising contention |
| Remote partitioning, 8 workers | 18 min | 3.33× | High |

These are purely illustrative numbers. If the SLA is **25 minutes**, two local workers might already pass, though you should check failure and growth headroom. If the SLA is **20 minutes**, four local workers may suffice; remote partitioning saves only one extra minute over four workers in this example while carrying much higher operational cost.

**Do not look only at speedup; measure remaining margin against actual requirements.**

## 13. Experiment One Variable at a Time

To know whether a change delivers real value, follow a repeatable test process:

1. **Lock the dataset and output validation.** Same business keys, size distribution, and filter/skip ratios.
2. **Capture the baseline.** Record duration, throughput, CPU, DB, locks, heap/GC, and errors.
3. **Optimize the actual bottleneck.** Make one query/index or writer change at a time, then re-measure.
4. **Pick a modest concurrency step.** Try 2 then 4 threads/workers when evidence justifies scaling.
5. **Hold other variables steady.** Never change chunk size, DB pool, partition strategy, and worker count simultaneously and claim causality.
6. **Repeat enough runs.** Observe cache, JIT, GC, and DB variance under identical conditions.
7. **Run deliberate failure tests.** Kill workers mid-chunk, drop connections, trigger rollbacks, and restart.
8. **Reconcile output.** Check missing/duplicate business keys and external side effects.
9. **Adopt only configurations meeting all criteria:** SLA, reliability, resource budget, and operability.

### Minimum Columns to Record per Experiment

| Attribute | Purpose |
| --- | --- |
| Code/config version | Know which change produced the result |
| Dataset and business date | Avoid comparing mismatched inputs |
| Chunk size, thread count, partition count | Record variables under test |
| Active connections, pool waits | Detect connection bottlenecks |
| CPU, heap, GC | Detect JVM limits |
| Read/write counts, elapsed time | Compute end-to-end throughput |
| Rollbacks/retries/skips | Track stability and error overhead |
| `JobRepository`/broker latency | Diagnose coordination overhead |
| Business key reconciliation result | Prove data correctness |

## 14. Real Resources Determine Sensible Complexity

Adding workers usually shares underlying physical constraints:

- **Database:** connections, CPU, I/O, transaction logs, indexes, locks.
- **External services:** API quotas, rate limits, max concurrency, and response latency.
- **Single JVM:** CPU cores, heap, GC, thread pools, file descriptors.
- **Multiple JVMs:** cluster-wide RAM/CPU, network bandwidth, brokers, and metadata stores.
- **People:** on-call capacity, logging/tracing, version alignment, and disaster recovery runbooks.

Example: six worker JVMs each with a max pool of 10 connections and a manager with 8: **total configured budget could reach 68 connections**, excluding other services. That is not necessarily active open connections; measure active/waiting counts against actual DB capacity.

If the DB handles only 25 concurrent transactions efficiently for this workload, provisioning 68 connections will not create equivalent capacity—it may only raise lock waits, context switching, and timeouts.

### Do Not Mistake Growing Queues for Higher Capacity

When producers outpace consumers, queues grow without increasing sustainable writes. In remote chunking, enforce backpressure: cap in-flight chunks, message age, worker concurrency, and retries. In synchronous chunk-oriented steps without external queues, the read/process/write loop naturally throttles reads to writer pace.

## 15. Data Correctness Is a Condition of a “Good Enough Solution”

A fast system that drops or duplicates data fails the goal. Every concurrency increase requires checking at least four areas.

### 15.1. Thread Safety

Multi-threaded steps may share readers/processors/writers. Many stateful readers are not thread-safe by default. A synchronized read wrapper can avoid certain race conditions yet does not solve commit ordering or restart issues.

Partitioning with per-`StepExecution` readers reduces shared state, though it does **not automatically** make remaining singletons or external resources thread-safe.

### 15.2. Data Boundaries

Every partition must own an explicit, non-overlapping, gap-free data slice. For example, intervals **`[1, 100001)`** and **`[100001, 200001)`** use inclusive lower bounds and exclusive upper bounds.

Partition names and snapshots/high-watermarks must stay stable across restarts. If a worker fetches a fresh `MAX(id)` on rerun, input boundaries may drift from saved checkpoints.

### 15.3. Transactions, Retries, and Idempotency

A worker may commit to the DB and crash before replying to the manager. Depending on the model, work may be re-executed. Therefore you need:

- Unique business keys or semantically valid upserts.
- Idempotency keys for external APIs when supported.
- Outbox patterns when coordinating DB writes and messages.
- Bounded retries/backoff, separating transient failures from bad data.
- Post-restart reconciliation of record counts and business keys.

`JobRepository` manages execution state, yet does not automatically make side effects across DBs, brokers, and HTTP happen **exactly once**.

### 15.4. Restarts

Do not treat configuring **`saveState(true)`** on a reader as full proof that a job restarts cleanly. Verify deterministic query ordering, input stability, accurate checkpoint persistence, and safe writer re-execution.

**A simple solution that cannot restart cleanly after failure is rarely a good solution** for large workloads with strict SLAs.

## 16. Illustrative Scenario: Twelve Million End-of-Day Invoices

An enterprise must calculate and store results for **12,000,000 invoices** within **30 minutes** after data cutoff.

Ideal target:

\[
12\,000\,000 / (30\times60)\approx6\,667\ \mathrm{items/s}
\]

Assume all runs below use the identical dataset and the writer emits one result per item; all figures are **hypothetical**, not a Spring Batch benchmark.

| Test Step | Configuration | Completion Throughput | Approx. Time |
| --- | --- | ---: | ---: |
| A | One sequential step, initial SQL/writer | 3,200 items/s | 62.5 min |
| B | Still sequential, tuned indexes and JDBC batching | 6,300 items/s | 31.7 min |
| C | Local partitioning, 2 workers | 7,400 items/s | 27.0 min |
| D | Local partitioning, 4 workers | 8,400 items/s | 23.8 min |
| E | Remote partitioning, 4 worker JVMs | 8,700 items/s | 23.0 min |

### Decision Interpretation

**Step A → B:** fixing queries/indexes and the writer nearly doubled throughput without adding worker coordination. Although still short of the SLA, the team drastically reduced how much work needed distribution.

**Step B → C:** splitting by ID and running two local workers meets the 30-minute SLA **in these hypothetical numbers**, yet 27 minutes leaves little margin for retries or data growth. Do not stop prematurely if headroom requirements are unmet.

**Step C → D:** four local workers finish in 23.8 minutes, leaving roughly **6.2 minutes of headroom** in this hypothetical dataset. If CPU/RAM/DB stay within budget and restart tests pass, this may be a sound stopping point.

**Step D → E:** remote partitioning trims 23.8 down to 23.0 minutes—saving under a minute—while requiring cross-JVM coordination, networking, worker deployment, and monitoring. Given the hypothetical data and SLA, that gain hardly justifies the cost. If resource constraints differed or host-level worker isolation were required, the conclusion could change.

### Verification Tests Required to Pass

- The job processes all 12 million required business keys with zero policy-violating duplicates or omissions.
- Killing a worker mid-chunk and restarting still produces accurate output.
- DB connection waits, locks, rollbacks, and heap remain within limits.
- Tested higher-than-baseline load to verify growth headroom.
- Full end-to-end job runtime, including initialization and reconciliation, fits inside the 30-minute window.

This scenario illustrates choosing **the minimum complexity that satisfies the SLA with headroom**, rather than automatically picking the benchmark with the lowest runtime.

## 17. When Should You Not Step Up from Sequential One Tier at a Time?

Simplicity first **does not force** implementing every rung of a “scaling ladder.” Certain conditions make partitioning or distributed models the obvious starting point:

- Data already resides in independent shards/regions; funneling everything through one central reader adds heavy network cost.
- A job's SLA is clearly shorter than the physical capacity of a single JVM, proven by baseline metrics or capacity tests.
- Reliability policies mandate isolated worker lifecycles and resources.
- Security or residency rules forbid moving data out of a specific processing boundary.
- The workload naturally consists of independent flows where parallel steps are simpler than merging and re-splitting.

Even in these cases, choose **the simplest architecture among viable options** and benchmark on representative data. Never distribute solely to “future-proof” without concrete projections or needs.

## 18. Roll Out Changes in a Reversible Way

Once a new concurrency or partitioning setup proves beneficial, do not switch the entire workload without guardrails.

A sound rollout process:

1. **Lock the baseline config** and reconciliation output as a reference anchor.
2. **Add metrics/logs** tagged by `JobExecution`, `StepExecution`, partition, and worker.
3. **Run on representative test data** with a small worker count, scaling up within budget.
4. **Test failures/restarts** before applying to production data.
5. **Document decision criteria:** SLA, throughput, p95 chunk duration, rollbacks, DB saturation.
6. **Keep a rollback path to a verified configuration** if DB load, errors, or runtimes degrade.

Keep in mind that lowering worker counts or altering partitioning schemes while **restarting the same `JobInstance`** can affect checkpoints and partition identifiers. “Config rollback” is only simple when version boundaries, job state, and replayable data scopes are clearly defined; never arbitrarily change partition boundaries that already hold saved state.

### Criteria to Stop Scaling

Stop adding complexity when:

- The job meets its SLA with agreed headroom.
- Restart and data reconciliation tests pass.
- DB/JVM/broker resources stay within safe bounds.
- The cost of more workers outweighs marginal time savings.
- The system stays simple enough for the team to debug and operate.

Revisit stopping criteria whenever data volume, schemas, infrastructure, external services, or SLAs change.

## 19. Common Misconceptions

| Claim | What to Understand |
| --- | --- |
| “More workers always means faster.” | Shared bottlenecks, coordination, contention, and retries can reduce throughput. |
| “A sequential step is outdated.” | If data is accurate and the SLA is met, sequential may be the best design. |
| “Simply adding a `TaskExecutor` is safe.” | Shared readers/processors/writers require thread safety and restart verification. |
| “Missing the SLA means jumping straight to remote partitioning.” | First measure SQL, writers, commit intervals, CPU, and DB capacity. |
| “Local partitioning is always more complex than a multi-threaded step.” | Depends on stateful readers; isolated partition boundaries can be easier to control than a shared mutable reader. |
| “Parallel steps and partitioning are the same.” | Parallel steps leverage independent flows; partitioning splits one worker step into isolated data slices. |
| “Remote chunking distributes DB reading automatically.” | Typically the manager reads and sends items/chunks; the central reader can become the bottleneck. |
| “Remote partitioning reduces source DB load.” | Multiple workers reading independently can **increase** aggregate source DB load. |
| “Grid size must equal thread count.” | Partition count and actual concurrency are separate concepts. |
| “Meeting speed targets is enough.” | You also need correctness, idempotency, retry/restart, cost control, and operability. |
| “Upserts solve every duplicate side effect.” | Upserts fit only certain DB operations; emails, APIs, and accumulations need dedicated strategies. |
| “Simplicity first means always running one thread.” | Simplest means **the least complex solution proven to meet every requirement**. |

## 20. Pre-Architecture-Selection Checklist

- [ ] SLA, data volume, and growth headroom clearly defined.
- [ ] Baseline measured with read/write counts and business-key reconciliation.
- [ ] Reader, processor, writer, and infrastructure bottlenecks accurately measured.
- [ ] Tuned SQL/indexes, batch writers, and commit intervals before raising concurrency.
- [ ] If using parallel steps, flows are genuinely independent and join conditions valid.
- [ ] If using a multi-threaded step, shared components audited for thread safety.
- [ ] If using partitioning, data slices are non-overlapping with stable identifiers and snapshots.
- [ ] If using multi-process, justified by verified resource limits or isolation requirements.
- [ ] Accounted for total connection pools, DB quotas, broker/queue capacity, and host limits.
- [ ] Backpressure, bounded retries, idempotency, and restart procedures in place.
- [ ] Tested killing a worker mid-chunk and verified zero lost or duplicate records.
- [ ] Benchmarked on identical datasets while recording the single changed variable per test.
- [ ] Defined stopping point for concurrency scaling based on SLA, cost, and reliability.
- [ ] Documented operations runbook and rollback path to a verified configuration.

## 21. Self-Check Questions

**1. A job takes 8 minutes against a 20-minute SLA. Should you immediately implement remote partitioning?**

Not based on speed alone. Check growth projections, restart behavior, and operational requirements; if all are satisfied, keeping the current architecture may be best.

**2. Why is a reader slowed by missing indexes unlikely to be rescued by adding threads?**

More threads issue more expensive table-scan queries, saturating the DB further. Tuning query plans and eliminating unnecessary I/O before multiplying queries usually helps far more.

**3. When can a multi-threaded step be less simple than local partitioning?**

When the reader holds a mutable cursor/state and checkpoints depend on read order. Partitioning with dedicated readers per stable range often makes reasoning and restarts clearer.

**4. A job has three independent flows without a shared dataset to split; which model fits naturally?**

Parallel steps are the direct candidate. Confirm there are no hidden data dependencies and that infrastructure handles concurrent runs.

**5. When does remote chunking have an advantage over remote partitioning?**

When the manager reads fast enough, network-serialized items are moderately sized, and processing/writing is the bottleneck; remote partitioning fits better when workers can read independent slices themselves.

**6. Why must you test killing a worker and restarting before shipping a faster configuration to production?**

Because concurrency and distribution increase replay scenarios; if writers lack idempotency or checkpoints are wrong, the job can duplicate or lose data. Speed never compensates for wrong output.

**7. After scaling from four to eight workers, the job is only 2% faster while connection waits and rollbacks rise. What is the sensible decision?**

Typically keep or revert to fewer workers, investigate the DB bottleneck, and scale further only after measurable improvements. Always weigh SLA compliance and resource budgets.

**8. Does the “simplicity first” principle forbid starting with a distributed model?**

No. If data is already sharded, worker isolation is mandated, or single-JVM physical limits are proven, a distributed model may be the simplest way to meet the goal. Decisions still require measurements and correctness tests.

---

**Key takeaway:** In Spring Batch, scaling is a series of **evidence-based decisions**: measure a baseline, fix simple bottlenecks, check work independence, increase concurrency incrementally, and expand across multiple JVMs only when genuinely needed. The best architecture is **the least complex one that meets the SLA, protects data, and recovers cleanly on failure** at sustainable resource and operational cost.
