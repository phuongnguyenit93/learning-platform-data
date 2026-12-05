# Trading Off Latency vs. Throughput

In Spring Batch, adding workers, enlarging chunk sizes, or batching more records before hitting the database generally increases **throughput**. Yet those same changes can force a record to **wait longer** before committing, keep requests queued longer, stretch rollback/retry recovery, and drive steep spikes in p95/p99 latency as resources approach saturation. Conversely, shrinking chunk sizes and running fewer concurrent requests can cut per-item wait time while leaving I/O and CPU underutilized.

This **"Trading Off Latency vs. Throughput"** lesson, in the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, explains how to strike the right balance for large workloads. The module covers scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed execution while diagnosing bottlenecks and preserving thread safety, retry/restart semantics, and operational discipline on real resources. Thus, the goal **is not maximizing a raw `records/second` number at any cost**, but hitting required throughput **within latency, data correctness, recovery, and resource budgets**.

> **Principle:** *intake* rate, *processing* rate, *committed* rate, and *publication* rate are four different milestones. Latency–throughput trade-offs are meaningful only when every measurement shares the exact same boundary, workload, and correctness criteria.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish latency across **records, chunks, partitions, `JobExecution`s, and end-to-end publication** from throughput in items/chunks/jobs per second.
2. Interpret p50, p95, p99, queue wait, service time, and commit time without confusing averages with tail latency.
3. Apply **Little's Law** properly to relate in-flight work, arrival/completion rates, and system residence time.
4. Explain why as resource utilization nears 100%, **queueing latency** can skyrocket before throughput rises noticeably.
5. Analyze trade-offs across **chunk size, JDBC batch size, commit interval, reader buffering, and prefetch**.
6. Size concurrency budgets for `TaskExecutor`, partitioning, and connection pools from real bottlenecks rather than CPU metrics alone.
7. Contrast latency characteristics of **local partitioning**, **remote partitioning**, **remote chunking**, and **parallel steps**.
8. Identify how retries, rollbacks, idempotency, restarts, broker ACKs, and backlogs shape p99 latency.
9. Design repeatable benchmarks with baselines, load profiles, metrics, tracing, correctness checks, and fault injection.
10. Make tuning decisions driven by SLOs and operability rather than chasing the highest single-run `records/second`.

**Running scenario:** every hour, a system receives roughly 3 million transactions requiring reconciliation. The `settlementImport` job uses Spring Batch 5.x / Java 17+, reads PostgreSQL staging, transforms records, and writes to a downstream database. The SLA requires completing the batch within 15 minutes—while also making certain high-risk events visible within 10 seconds. Optimizing solely for whole-job throughput may finish all 3 million records on time while leaving high-risk events stuck waiting until the end of a chunk or the end of the entire batch. We must classify workloads, define SLOs, and design the architecture accordingly.

## 2. What Is Throughput and Where Should You Measure It?

**Throughput** is the number of work units **completed per a chosen definition** per unit of time. For batch imports:

\[
\text{Committed throughput} =
\frac{\text{Valid business records committed}}
     {\text{Measurement interval (seconds)}}
\]

The following metrics are not interchangeable:

| Metric | Meaning | Why It Can Mislead |
| --- | --- | --- |
| `read/s` | How many input records did the reader pull? | May read ahead without committing |
| `processed/s` | How many items ran through the processor? | Retries invoke the processor multiple times |
| `writer calls/s` | How often was the writer called? | A writer call does not guarantee commit |
| `committed records/s` | How many logical results committed? | Must account for filters, skips, and duplicate keys |
| `published results/s` | How many results are visible to consumers? | Publication gates can lag behind DB commits |
| `completed jobs/hour` | How many `JobExecution`s finished? | Each job may carry vastly different sizes |
| `messages/s` | How many messages did the broker deliver/ACK? | One message holds multiple items and may redeliver |

**The denominator must also stay fixed.** `3,000,000 / 900 = 3,333.3 records/s` is the average required over 15 minutes **only if all 3 million records require writing and the pipeline owns all 900 seconds**. If validation, archiving, and publishing consume 2 minutes, import gets only 780 seconds—requiring ~`3,846.2 records/s`. If 10% are validly filtered out, clarify whether the KPI tracks **input covered** or **committed business output**, never blending the two.

## 3. What Is Latency? Pick Boundaries Before Measuring

**Latency** is the elapsed duration a work unit experiences from a defined **start point** to a defined **end point**.

~~~text
Input arrives
    -> waits for admission (ingress wait)
    -> reader fetches record
    -> waits to form chunk/buffer
    -> processor executes
    -> waits for connection/lock
    -> writer SQL
    -> database COMMIT
    -> waits for reply/validation/publication
    -> downstream sees result
~~~

Latencies to separate:

- **Record end-to-end latency:** from when input becomes eligible until the record's outcome is published. In hourly batches, scheduled wait time can dwarf actual processing time.
- **Chunk latency:** from when a chunk is formed/submitted until its transaction reaches commit/rollback; may include queue wait.
- **Worker service time:** time a worker actively spends on a request/chunk/partition, excluding pre-pickup waits.
- **Partition makespan:** from partition start until worker `StepExecution` finishes.
- **Job wall time:** `JobExecution` start → end, including orchestration/validation per flow definition.
- **Time-to-first-result:** how soon the first safe output reaches downstream; can differ completely from time-to-last-result.
- **Recovery latency:** from fault occurrence until the workload reaches its valid final state after retry/restart.

**Never compare per-record p99 latency against job makespan as if they share one distribution.** A 3-million-record job has one makespan and millions of record latency observations.

## 4. Throughput, Latency, and Concurrency Are Not One Knob

~~~mermaid
flowchart LR
    A["Arrival rate λ"] --> Q["Queue / buffered work"]
    Q --> W["N concurrent workers"]
    W --> D["CPU / DB / disk / broker"]
    D --> C["Committed outcome rate X"]
    C --> P["Publication / downstream visibility"]
    Q -. "Queue wait grows" .-> L["End-to-end latency"]
    D -. "Service/lock wait" .-> L
    P -. "Publication wait" .-> L
~~~

**Concurrency** is the number of work units active/in-flight simultaneously. Raising workers from 2 to 8 boosts throughput when spare resources exist; once the DB pool or disk saturates, adding workers mostly creates **more waiting work**.

**Rule:** the rate at which jobs/messages enter the system (`arrival rate`) is not committed throughput (`completion rate`). If arrival rate stays above completion capacity, queues grow and end-to-end latency can climb without bound even while manager CPU looks low.

## 5. Little's Law: Relating WIP to Wait Time

In a stable system with consistent measurement boundaries and representative long-run averages, **Little's Law** states:

\[
L = \lambda W
\]

Where:

- `L`: average number of work units **inside the system boundary** (*work in progress*, including queue and service).
- `λ`: average steady-state flow rate through the system, in matching units (`items/s` or `chunks/s`).
- `W`: average time one unit spends inside the system, in seconds.

For example, steadily completing **400 chunks/s** with an average of **80 chunks** between queue entry and outcome gives:

\[
W = \frac{80}{400} = 0.2\ \text{seconds/chunk}
\]

If in-flight work swells to 400 chunks while completion stays at 400 chunks/s, system residence time approaches **1 second/chunk** with zero throughput benefit.

**Pitfalls when applying the formula:**

1. `L` must cover the exact work inside **the same boundary** used to measure `W`; never take active CPU threads while `W` includes broker queue time.
2. `λ` must represent **steady-state average flow**; never apply steady-state formulas blindly when backlogs grow continuously.
3. Units must match: `chunks/s` with chunk latency; never divide `items/s` by partition count.
4. The law governs **averages**, not p95/p99 tails directly.
5. Never use Little's Law to diagnose bottleneck root causes; use it to see the consequence of **growing WIP without growing capacity**.

## 6. Queueing: Why Does p99 Explode Near Saturation?

Consider an idealized M/M/1 queue (Poisson arrivals, exponential service times, single server, stable queue). This is **only an intuitive model**, not a literal model of Spring Batch/DBs:

\[
\rho=\frac{\lambda}{\mu},\qquad
W_{\text{system}}=\frac{1}{\mu-\lambda},\qquad
W_{\text{service}}=\frac{1}{\mu}
\]

With service capacity `μ = 100 chunks/s`, mean service time is **10 ms/chunk**:

| Arrival Rate | Utilization `ρ` | Mean Time in System `W` | Practical Meaning |
| ---: | ---: | ---: | --- |
| 50 chunks/s | 50% | 20 ms | Ample headroom |
| 80 chunks/s | 80% | 50 ms | Noticeable queue wait |
| 90 chunks/s | 90% | 100 ms | Latency 10x service time |
| 95 chunks/s | 95% | 200 ms | Highly burst-sensitive |
| 99 chunks/s | 99% | 1,000 ms | Queueing dominates |

All values above are **mathematical illustrations**, not Spring Batch measurements. Real systems feature multiple workers, batched arrivals, retries, variable service times, pools, and network delays; p99 can behave worse or quite differently. Still, the lesson holds: **running at 99% utilization does not yield good latency**.

**If arrival rate ≥ service capacity** long-term, an unbounded queue has no steady state. Raising timeouts only masks symptoms; reduce ingress, add real capacity, or reshape the workload.

## 7. Setting SLOs for Both Throughput and Latency

A strong SLO states **units, boundaries, percentiles, and measurement windows** explicitly.

Illustrative examples (hypothetical for our scenario):

| Workload Class | Throughput / Completion Target | Latency SLO | Notes |
| --- | --- | --- | --- |
| Nightly transaction import | ≥ 3M inputs covered / 15 min | Job p95 ≤ 15 min per window | Individual records need not be visible immediately |
| Risk transaction screening | ≥ 500 events/s sustained | Event p99 ≤ 10 s, READY to visible | May require priority lanes / separate job |
| Report archiving | ≥ 200 files/min | File p95 ≤ 2 min, processed to archived | Filesystem/network distinct from business DB |
| Post-crash recovery | Zero data loss / duplicate effects | Reconciliation complete ≤ 30 min | Do not count retry attempts as new outputs |

**Never take per-record p99 inside one batch and call it job p99 latency.** Job p95 spans multiple `JobExecution`s; record p99 spans records with their own event-time/visibility semantics.

When two SLOs conflict, **separate workloads/priority queues** or reserve dedicated capacity for low-latency records. Funneling nightly backfills and real-time risk alerts through one giant FIFO queue causes **head-of-line blocking**.

## 8. Find the Bottleneck Before Adding Workers

~~~mermaid
flowchart TD
    A["Measure throughput, queue age, and p95/p99"] --> B{"Where is the bottleneck?"}
    B -->|Reader| C["Indexes / paging / source I/O / parallel reads"]
    B -->|CPU processor| D["Profile, algorithms, CPU concurrency"]
    B -->|DB writer| E["Batch SQL, indexes, locks, pool"]
    B -->|Broker| F["Consumers, prefetch, serialization, routing"]
    B -->|Publication| G["Validation / outbox / manifest / receiver"]
    C --> H["Re-benchmark + reconciliation"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

**Typical signals:**

- Slow reader with idle workers: adding writer workers fails because data is not supplied fast enough.
- CPU-bound processor: scale workers up to effective core limits; going past cores adds context switching and GC.
- DB-bound writer: adding workers can saturate pools and row locks; optimize SQL/indexes/transactions and throttle rates.
- High broker backlog with short worker service times: check consumer concurrency/prefetch, broker routing, and network.
- Fast business DB commits with delayed downstream visibility: bottleneck sits at the publication barrier, outbox, or validation.

Latency–throughput trade-offs can only be tuned at **the constrained layer**. A global `chunk(1000)` will not cure a slow reader index scan or a clogged broker reply queue.

## 9. Chunk Size Creates a Fixed-vs.-Variable Cost Trade-Off

In chunk-oriented processing, assume ideal chunk duration consists of:

\[
T_{\text{chunk}}(B) \approx T_{\text{fixed}} + B \cdot T_{\text{per-item}}
\]

Here `B` is items/chunk, `T_fixed` covers commit/round-trip/setup, and `T_per-item` covers variable CPU/SQL per item. Single-worker throughput **without starvation, errors, or contention** is:

\[
X(B) \approx \frac{B}{T_{\text{fixed}} + B T_{\text{per-item}}}
\]

When `T_fixed` is significant, raising chunk size cuts per-item overhead. Yet longer `T_chunk` also stretches **transaction hold times**, locks, memory footprint, and wait time until the first item in the chunk commits durably.

**This formula is only a rough model**, omitting JDBC driver batching, query plans, transaction logs, bulk APIs, worker overlap, networks, skips/retries, and DB constraints. Always benchmark on production-equivalent environments.

## 10. Quantitative Example: Chunk 100, 500, or 1,000?

Suppose one sequential worker has **8 ms** fixed cost per chunk, **0.12 ms** variable cost per item, and all items are valid:

| Chunk `B` | Modeled `T_chunk` | Ideal Single-Worker Throughput | Fixed Cost per Item |
| ---: | ---: | ---: | ---: |
| 1 | 8.12 ms | ~123 items/s | 8 ms |
| 50 | 14 ms | ~3,571 items/s | 0.16 ms |
| 100 | 20 ms | 5,000 items/s | 0.08 ms |
| 500 | 68 ms | ~7,353 items/s | 0.016 ms |
| 1,000 | 128 ms | ~7,813 items/s | 0.008 ms |
| 2,000 | 248 ms | ~8,065 items/s | 0.004 ms |

Gains from enlarging chunks exhibit **diminishing returns**. From 100 → 500, ideal throughput jumps ~47%; from 1,000 → 2,000, it gains only ~3%. Meanwhile, a 2,000-item transaction carries **twice the rollback/replay scope**, memory, and lock duration of 1,000.

**Never conclude 2,000 is best** from this table. If DB lock waits scale with transaction size or one failing item forces chunk retries, real useful throughput can fall even as the simple model predicts gains.

## 11. Chunk Batching Adds Wait Time Even When Workers Are Fast

An often-overlooked effect is **batch fill wait**: earlier items wait until the batch/chunk fills or a flush timeout triggers. If records arrive continuously at steady rate `λ` items/s and the system **dispatches only when B items accumulate**, the first item waits nearly `(B-1)/λ`, and average item fill wait is roughly:

\[
W_{\text{fill, avg}} \approx \frac{B-1}{2\lambda}
\]

**This example applies only to continuous streaming arrivals waiting to fill B items:**

~~~text
Arrival rate = 100 items/s
Chunk fill target B = 500

The first item may wait ~4.99 seconds just to fill the chunk.
Average fill wait per item is ~2.495 seconds.
Worker processing + chunk commit may take only 68 ms.
~~~

Looking only at `worker.chunk.duration=68ms` completely hides that **2.5-second fill wait**. When Spring Batch reads rapidly from an already-materialized file or staging table, the reader fills chunks nearly instantaneously, so this formula **does not apply**; for sparse or streaming-like sources, however, it is critical.

**Solutions depend on goals:** lower `B`, use **time-bounded / partial-batch flushing** where supported by the abstraction, or separate low-latency streams from bulk batches. Never assume pairing `chunk(500)` with an imaginary "100ms timeout" automatically flushes while a reader blocks; understand Spring Batch chunk boundary and reader semantics accurately.

## 12. Latency Distributions Are More Than Just the Mean

When users report "the job is slow," break it down:

| Percentile / Metric | Meaning | Easily Masked By |
| --- | --- | --- |
| Mean chunk latency | Overall average | A few ultra-slow chunks drowned out by totals |
| p50 | Half of requests finish faster | Hides tail behavior |
| p95 / p99 | Slowest 5% / 1% exceed this | Timeouts, DB waits, long queues |
| Max | Slowest single request/chunk observed | Outliers from test setup artifacts |
| Job makespan | Total time to finish the whole workload | One skewed partition |
| Oldest queue age | Longest-waiting item | Backlogs invisible to processing timers |
| Time-to-first / last output | Speed of first/final visibility | Publication gates, slowest worker |

**p99 is not max**, and you cannot sum p99 values from manager, broker, and worker to get end-to-end p99. The slowest requests at each tier **may not be the same requests**; use end-to-end traces/request IDs and well-sampled histograms.

Aggregation note: never average per-worker p95s and call it job p95; **merge underlying histograms/distributions** using tools with proper statistical semantics.

## 13. Longer Transactions: Locks, Redo Logs, and Rollbacks

Larger chunks typically hold database transactions open longer, affecting:

- **Lock lifetime:** rows and index pages stay locked longer, forcing other workers to wait.
- **Rollback cost:** late errors can force rolling back and retrying/isolating a large chunk.
- **Transaction logs / WAL:** larger change sets flush together; write spikes can slow commits.
- **Connection occupancy:** connections stay pinned across more items, reducing capacity for peers.
- **Memory buffers:** frameworks/drivers retain items, JDBC batch arrays, and result objects longer.
- **Failure blast radius:** a mid-chunk worker crash forces replaying more items even though earlier chunks committed.

**Yet there is no "small chunks are always best" rule**: tiny chunks multiply commits and round trips, inflating overhead and crushing throughput despite short lock holds. Measure **chunk commit duration, row lock waits, rollback counts, WAL pressure, pending connections, and bytes/items per chunk**.

### When Data Errors Occur

~~~text
1,000-item chunk; the last item violates a business rule.
If the step rolls back and retries to isolate the fault,
the framework may redo part of the chunk's work.

A 100-item chunk narrows the blast radius,
but raises transaction/round-trip count when all items are valid.
~~~

This describes general trade-offs—**not a claim that Spring Batch always replays all 1,000 items on every skip/write failure**. Actual behavior depends on reader, processor, writer, skip/retry policies, buffering, and rollback classifiers. Verify with fault-injection tests on your active configuration.

## 14. Chunk Size Differs from JDBC Driver Batch Size

In Spring Batch, `.chunk(B, transactionManager)` sets the logical commit interval of a worker step. Depending on writer and driver configuration, the JDBC driver may group multiple statements or parameter sets into **one network round trip**.

| Layer | Example | Purpose |
| --- | --- | --- |
| Spring Batch chunk | `chunk(200)` | Transaction boundary, checkpoints, listener/retry semantics |
| JDBC batch | `JdbcBatchItemWriter` batch update | Cut SQL round trips and overhead |
| Database multi-row insert / bulk API | SQL / `COPY` / provider-specific | Accelerate ingestion where contracts permit |
| Broker message batch/chunk | 200 items / `ChunkRequest` | Cut serialization and messaging overhead |
| Partition | 10,000 rows/range | Divide work across worker `StepExecution`s |

**Never conflate these layers:** chunk 200 does not guarantee the driver sends one network packet; bulk load APIs carry different transaction/restart semantics than `JdbcBatchItemWriter`. Choose based on **verified bottlenecks** and verify data correctness.

### Spring Batch 5.x Worker Step Skeleton

~~~java
@Bean
Step importWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRecord> reader,
        ItemProcessor<InputRecord, OutputRecord> processor,
        ItemWriter<OutputRecord> writer) {
    return new StepBuilder("importWorkerStep", jobRepository)
            .<InputRecord, OutputRecord>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

This is a **Spring Batch 5.x / Java 17+ skeleton**, omitting model types, reader/writer beans, imports, `JobRepository`, datasource, and fault tolerance. Test `chunk(50)`, `chunk(200)`, and `chunk(1000)` on **identical workloads/snapshots**; never copy a benchmark number straight to production without checking p99, rollbacks, and contention.

## 15. JDBC Writers: Batch for Speed, Enforce Idempotency

A SQL writer supporting business-key retries and restarts:

~~~java
@Bean
JdbcBatchItemWriter<OutputRecord> outputWriter(DataSource ds) {
    return new JdbcBatchItemWriterBuilder<OutputRecord>()
            .dataSource(ds)
            .sql("""
                INSERT INTO normalized_record
                    (batch_key, record_id, net_amount)
                VALUES (:batchKey, :recordId, :netAmount)
                ON CONFLICT (batch_key, record_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", item.batchKey())
                            .addValue("recordId", item.recordId())
                            .addValue("netAmount", item.netAmount()))
            .assertUpdates(false)
            .build();
}
~~~

**Limitation:** `ON CONFLICT DO NOTHING` prevents duplicate rows only on the unique key. If a record arrives with the same key yet a different `netAmount` due to source or rule-version changes, this SQL **silently hides data mismatches**. Production systems must verify existing payloads/values or use ledgers/hashes with explicit conflict policies. For balance increments, attach idempotency keys to **logical operations** rather than assuming raw SQL increments are replay-safe.

### Writer Verification Steps

1. Run a normal batch, recording per-commit latency and total committed logical records.
2. Run a valid restart over the same snapshot; confirm zero duplicate business effects.
3. Inject failures after business commit yet before `StepExecution` metadata checkpointing.
4. Measure `duplicate_conflict` and detect **content-mismatched conflicts**, not just `COUNT(*)`.
5. Compare against non-batched JDBC writers and DB bulk loaders **only after accounting for transaction/recovery semantics**.

**High throughput with corrupted transactions fails the optimization goal.** Whenever you increase commit intervals, prove rollbacks and replays preserve exact outcomes after crashes.

## 16. Readers, Prefetching, and Paging Also Shape Latency

File, database, and API sources behave differently:

- **`FlatFileItemReader`:** reads files sequentially; larger chunks can make DB commits more efficient, yet a single sequential file cannot automatically parallelize across threads.
- **`JdbcCursorItemReader`:** holds a cursor/connection across its lifecycle; many workers holding long-lived connections can strain pools.
- **`JdbcPagingItemReader`:** executes paged queries requiring unique sort keys and stable snapshots to prevent skips/duplicates on mutating data.
- **`MultiResourceItemReader`:** iterates multiple files; requires consistent resource ordering and restart checkpoints.
- **API-backed readers:** prefetching hides network latency yet risks hitting rate limits or building large buffers; enforce bounded buffers and timeouts.

**Optimizing reader throughput** does not always reduce end-to-end record latency. Deep prefetching inflates WIP and heap; readers buffer records in memory waiting for workers/DB, lengthening time-to-commit and complicating recovery.

### Stable Source Snapshots

If a `JobExecution` restarts with an old `ExecutionContext` checkpoint after rows were appended/mutated or file bytes changed, the same offset/page points to different records. Never "improve latency" with caches or prefetching that sacrifice **source identity/versioning**. Immutable snapshots and idempotent sinks are prerequisites before benchmarking restarts.

## 17. Scaling Workers: From Useful Gains to Saturation

Suppose average worker service time per request is 100 ms (excluding queues), each worker runs **sequentially**, and plenty of requests exist. Ideal capacity:

| Workers | Ideal Independent Capacity | Conditions |
| ---: | ---: | --- |
| 1 | 10 requests/s | No shared bottleneck |
| 2 | 20 requests/s | Ample source/DB capacity |
| 4 | 40 requests/s | Uncongested CPU/network/pool |
| 8 | 80 requests/s | 8 genuinely effective workers |
| 16 | 160 requests/s | Still below source/resource limits |

In real systems, moving from 8 to 16 workers might yield only 82 requests/s if the DB already caps around ~80 requests/s. In-flight requests and queueing can double—raising latency while throughput barely budges.

**That is why you locate the "knee point"**: where extra concurrency adds minimal throughput while tail latency and resource costs jump steeply. Measure that knee on **identical datasets, DB states, and input rates** rather than guessing from CPU core counts.

## 18. Executor `gridSize`, Queue Capacity, and Database Pools

Spring Batch local partitioning runs multiple worker `StepExecution`s via `TaskExecutorPartitionHandler`. Partition count, active executor threads, and available DB connections do not have to match.

~~~java
@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-partition-");
    executor.initialize();
    return executor;
}

@Bean
TaskExecutorPartitionHandler partitionHandler(
        @Qualifier("workerStep") Step worker,
        @Qualifier("partitionExecutor") TaskExecutor executor) {
    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(worker);
    handler.setTaskExecutor(executor);
    handler.setGridSize(8);
    return handler;
}
~~~

`gridSize=8` controls splitting/dispatching, **not 8 concurrent workers**: this pool caps active threads at 4. If the partitioner returns 8 partitions, excess tasks wait in the executor queue. Submitting more tasks than pool + queue capacity triggers **rejection** per policy.

### Never Size Hikari Pools Mechanically Equal to `gridSize`

One worker may consume connections for a JDBC cursor, writer transactions, and metadata. `JobRepository`/manager, validators, and other thread pools also touch the DB. Setting `maxPoolSize=4` while 4 JDBC cursor readers pin connections all step and writers need separate connections easily triggers waits and timeouts depending on datasource and transaction setup.

Measure `active/pending/idle` connections, connection hold durations, SQL locks, and DB `max_connections`. Cut concurrency or switch reader/paging strategies to reduce occupancy when needed. **Raising connection timeouts never fixes pool exhaustion.**

## 19. CPU-Bound, I/O-Bound, and Mixed Workloads

**CPU-bound:** heavy parsing, cryptography, or complex validation. Effective concurrency tracks available CPU cores, GC, memory bandwidth, and thread overhead; exceeding core count mostly adds scheduling overhead.

**I/O-bound:** mostly waiting on DB, network, or remote APIs. Adding some workers overlaps I/O waits and raises throughput, until hitting DB pools, rate limits, brokers, or remote service ceilings.

**Mixed pipelines:** I/O-bound reader, CPU-bound processor, DB-bound writer. A worker waits across all three; adding workers overlaps stages yet can cause **bottleneck migration** from processor to writer.

### Initial Estimates Are Starting Points, Not Final Answers

Suppose each worker uses CPU 25% of the time and spends 75% waiting on I/O: four workers utilize a core better than one. Yet `workers = cores / (1 - blockingRatio)` is only a **rough starting estimate**; DB contention, lock synchronization, network jitter, and JVM GC shift the true optimum. **Load tests and latency SLOs** decide final concurrency.

## 20. Amdahl's Law and Job Completion Speed Limits

Jobs contain serial portions such as startup, snapshot scanning, validation, or publication barriers. **Amdahl's Law** gives ideal speedup when fraction `s` cannot parallelize:

\[
S(N)=\frac{1}{s+\frac{1-s}{N}}
\]

If the serial portion takes `s=0.2` of baseline time and we use 8 workers:

\[
S(8)=\frac{1}{0.2+\frac{0.8}{8}}
=\frac{1}{0.3}\approx3.33
\]

Even 8 workers yield at most ~3.33× ideal speedup before counting broker/DB contention. As `N→∞`, the ideal ceiling is `1/s = 5×`.

**Key takeaway:** cutting per-chunk worker time barely speeds up job wall time if 20% stays serial; **measure manager readers, setup, join/aggregation, validation, and publishing**, not just processor time.

## 21. Local Partitioning: Speedup and the Slowest-Partition Tail

In local partitioning, the manager splits work by range/file and dispatches worker `StepExecution`s via an executor. Suppose four partitions finish in:

~~~text
partition0: 10 s
partition1: 11 s
partition2: 12 s
partition3: 80 s
~~~

The job cannot finish before the slowest partition (plus manager/validation overhead), even though three partitions sit idle early. The **average partition latency** of 28.25 s hides an **~80s+ job makespan**.

**Remedies:**

1. Partition by **record count or estimated cost**, not raw numeric ID range width.
2. For wildly skewed file sizes, split into logical shards along safe record boundaries.
3. Avoid creating thousands of tiny partitions if `JobRepository` metadata/executor overhead balloons.
4. Isolate ultra-heavy partitions into dedicated pools/queues when SLAs/priorities differ.
5. Monitor `max partition duration`, idle worker time, and work skew—not just aggregate `records/s`.

**Local partitioning does not scale out across machines.** Once a single JVM/host saturates CPU, memory, or local I/O, remote partitioning spreads work across nodes at the added cost of networking, consistency, and failover.

## 22. Remote Partitioning: Adding Nodes Does Not Eliminate Shared Bottlenecks

In remote partitioning, the manager sends `StepExecutionRequest`s over middleware; workers across separate JVMs/nodes read their assigned slices and update `StepExecution`/`JobRepository` per topology.

**Benefits:** scales CPU, memory, and local connections horizontally across nodes with independent partition execution.

**Added costs:**

- Serialization/dispatch, queue waits, and reply/status propagation.
- Shared `JobRepository`/DB contention when too many workers update metadata concurrently.
- Worker warm-up, network latency, broker availability, and request timeouts.
- Crash/restart semantics, duplicate deliveries, late replies, and stale workers.
- Source locality: remote workers accessing distant filesystems suffer higher I/O latency.

For partitions running several minutes, a few milliseconds of dispatch overhead is negligible. For tiny partitions holding dozens of items, network/metadata overhead **swamps compute**, leaving multi-node clusters with **worse throughput** and higher tail latency.

**Tuning:** choose **partition granularity** large enough to amortize dispatch overhead without creating massive stragglers or huge retry blast radii; benchmark using `JobExecution` makespan, per-partition p95/p99, and pending request counts.

## 23. Remote Chunking: Fast Manager Reads Do Not Equal Fast Worker Commits

In remote chunking, the manager typically owns the `ItemReader`, packs items into `ChunkRequest`s over middleware, and workers process/write before returning `ChunkResponse`s.

~~~mermaid
flowchart LR
    R["Manager ItemReader"] --> C["ChunkRequest B items"]
    C --> MQ[("Request broker queue")]
    MQ --> W["Worker processor/writer"]
    W --> DB[("Business DB commit")]
    W --> RQ[("Reply queue")]
    RQ --> M["Manager correlation"]
~~~

**Measure at least four rates:**

1. `manager.items.read/s`: rate at which the reader yields items.
2. `manager.chunks.dispatched/s`: rate at which the broker accepts requests per publisher-confirm semantics.
3. `worker.items.committed/s`: valid logical effects committed, separating filters, skips, and duplicates.
4. `manager.chunks.correlated/s`: responses matched back to valid pending requests.

If the manager sends 10,000 items/s while workers commit only 5,000 items/s, **backlog grows by ~5,000 items/s** assuming no cancellations/drops and matching units. Manager throughput looks great while **end-to-end latency** balloons in queues.

**Watch message sizes:** a 1,000-record `ChunkRequest` can weigh kilobytes or tens of megabytes depending on payloads; serialization, broker frame limits, network, RAM, and worker deserialization all shape throughput and latency. Never pick `B` based solely on SQL commit optimization.

## 24. Broker Prefetch, Queue Depth, and Head-of-Line Blocking

Consumer prefetch caps unacknowledged messages delivered by the broker to a consumer, per transport/container semantics. Large prefetch cuts round trips and boosts throughput, yet also:

- Traps lots of work on one slow worker while peers sit idle.
- Increases memory usage and dwell time for delivered-but-unprocessed messages.
- Increases redeliveries when a worker JVM dies.
- Hurts fairness across workers with uneven processing times.
- Triggers bursts of database transactions when consumer concurrency jumps suddenly.

**Example:** a worker prefetches 10 messages, each taking 2 seconds. The last message waits many seconds **inside the worker buffer** before even starting; broker queue depth looks lower while record latency stays unchanged.

**There is no universal "`prefetch=10` is always right."** Measure transport-specific unacked/in-flight counts, consumer utilization, redeliveries, queue age, and committed business latency. In Kafka, consumer fetch/poll and partition assignment differ from AMQP prefetch—never treat their config knobs as 1-to-1 equivalents.

## 25. Backpressure: Control WIP Instead of Allowing Unbounded Backlogs

**Backpressure** throttles or pauses upstream dispatch when downstream lacks capacity. In Spring Batch and distributed messaging, controls include:

- Capping in-flight `ChunkRequest`s awaiting valid responses.
- Using bounded executor queues with explicit rejection/timeout handling.
- Sizing broker capacity/prefetch and consumer concurrency to match DB throughput.
- Pausing dispatch when queue age or oldest pending request crosses a threshold.
- Applying per-tenant/priority rate limits so one noisy source cannot starve everyone else.
- Shrinking batches or flushing early for low-p99 lanes.

~~~mermaid
flowchart TD
    A["Manager wants to dispatch"] --> B{"Pending requests < budget?"}
    B -- "Yes" --> C["Dispatch and increment in-flight"]
    C --> D["Worker outcome / correlated reply"]
    D --> E["Decrement in-flight per protocol"]
    E --> A
    B -- "No" --> F["Wait / throttle / reschedule"]
    F --> A
~~~

**Note:** pending counters must be durable or backed by recovery/correlation policies on manager restart; an in-JVM `AtomicInteger` cannot track in-flight messages if the manager dies. Decrementing in-flight right when `send()` returns is wrong; wait for **valid outcomes** or dedicated timeout/recovery transitions.

**Backpressure controls latency—it does not create service capacity.** When long-term arrival exceeds capacity, fix the bottleneck, cut ingress, or renegotiate SLAs. Finite queues **prevent runaway overload**, provided rejections trigger durable retries/feedback so zero data is lost.

## 26. Batch Size in Remote Chunking Also Impacts Reply Latency

Sending large chunks:

**Benefits:**

- Fewer broker messages, serializer calls, and response correlations per item.
- Amortizes network overhead and transaction setup.
- Can raise throughput when workers/DB are bound by fixed per-chunk overhead.

**Costs:**

- Manager buffers more items before dispatching requests.
- Workers retain more items in RAM and hold transactions longer.
- Larger chunks mean larger retry/redelivery units on crashes or lost replies.
- One slow item delays results for **the entire chunk** (*head-of-line blocking*).
- P99 response latency climbs even as `records/s` rises.

**Illustrative model:** 100,000 items with 3 ms network/serialization overhead per request. `B=100` → 1,000 requests (~3 s total overhead); `B=1,000` → 100 requests (~0.3 s). Yet if 1,000-item requests bloat transactions/serialization and hit broker message limits, total latency degrades.

In real pipelines, sends/receives overlap across workers and queues—**never sum 3 seconds of overhead as if every request ran serially** when the pipeline runs concurrently.

## 27. Retries and Restarts Create Raw Throughput Different from Useful Throughput

Suppose workers process 12,000 item invocations/s, of which 2,000 are retries of the same logical items due to DB deadlocks or duplicate requests. If only 10,000 unique logical effects commit, business throughput is **10,000 effects/s**—not 12,000.

Separate these counters:

| Metric | Use For | Do Not Infer |
| --- | --- | --- |
| `processor.calls_total` | Actual CPU work | Committed logical records |
| `writer.batch.attempts_total` | Write attempt count | Successes |
| `db.transactions.committed_total` | Commit events | Every transaction inserted new records |
| `logical.effects.applied_total` | New business outputs | All expected inputs covered |
| `dedup.noop_total` | Replays caught by idempotency | Always a business error |
| `retry.total` | Failure/overhead pressure | Whether retries kept data right or wrong |
| `job.restart.total` | Recoverability | Zero data loss |

**Track latency by logical operation**, not just attempt: a record taking 80 ms on its final attempt after waiting 30 seconds through retries/backoff has an **end-to-end latency > 30 seconds**. Measuring only `worker.process.duration` on successful attempts hides true p99 latency.

### Rollback Blast Radius

A chunk processes 900 items, hits a DB deadlock, and rolls back; on retry, never count those 900 prior processor calls toward **committed throughput**. Larger chunks cut fixed overhead yet amplify **retry amplification** when errors occur—making finite-fault benchmarks just as vital as happy-path benchmarks.

## 28. Choose Retry/Backoff by SLO—Never Retry Infinitely

A retry policy should define:

1. **Which errors are transient** (deadlocks, specific timeouts) and eligible for retry.
2. **Caps on attempts and elapsed budgets** per operation.
3. **Backoff and jitter** so workers do not hammer an overloaded DB in lockstep.
4. **Side-effect idempotency** when commit outcomes are uncertain.
5. **Failure/quarantine rules** and recovery once budgets exhaust.

~~~java
// Illustrative Spring Batch 5.x skeleton.
return new StepBuilder("workerStep", jobRepository)
        .<InputRecord, OutputRecord>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
~~~

**Do not mistake `retryLimit(3)` for your total latency SLO.** Per-attempt duration, backoff, broker redelivery, and queue waits add up to many seconds or minutes. In distributed messaging, worker retries and broker redeliveries are **two distinct layers** that multiply work unless coordinated.

**Warning:** never use `skip(Exception.class)` just to make throughput numbers look higher. Skipping records without quarantine and quality gates lets a job finish `COMPLETED` while silently dropping transactions.

## 29. Priority, Fairness, and Two Conflicting SLAs

Suppose 99% of records are nightly reconciliations without urgency, while 1% are high-risk transactions needing 10-second visibility. Funneling both into a single high-throughput FIFO queue with a 30-minute backlog makes the risk lane miss its SLA even if worker code takes 5 ms/item.

Options:

- **Separate lanes, queues, and pools** for critical events vs. batch backfills.
- **Reserve dedicated capacity** so backfills cannot starve critical DB connections.
- Use weighted fair scheduling or per-tenant concurrency caps.
- Use smaller chunks for latency-sensitive lanes and larger chunks for bulk ingestion.
- Publish only verified results; never relax correctness for lower latency.

**Explicit trade-off:** reserving capacity for critical events may trim bulk-job throughput slightly while delivering far better **overall system outcomes**. A benchmark tracking only total `records/s` misses that value completely.

## 30. Memory, GC, and Data Size Distributions

Many in-flight chunks, partitions, and large prefetches accumulate item objects on the heap. Near memory limits, the JVM suffers long GC pauses, allocation stalls, or OOMs—sending p99 latency soaring.

**Measure:**

- Heap used/max, allocation rate, p95/p99 GC pauses, and full GCs.
- Buffered items/chunks and bytes/request—not record count alone.
- Object size distributions and oversized outlier payloads.
- `ExecutionContext` / reader state and cached metadata footprints.
- Broker in-memory bytes / unacked payloads.
- Disk spill / temp-file rates and OS page-cache pressure if applicable.

Example: 1,000 records/chunk × 8 in-flight chunks × 20 KiB average object = **~156.25 MiB** raw payload in the JVM, **excluding** Java object overhead, serialization copies, driver buffers, and output objects. If 1% of items weigh 2 MiB each, tail memory far exceeds average-size estimates.

Never use one `chunkSize` for both 200-byte CSV rows and multi-megabyte JSON documents. **Size memory budgets in bytes and concurrency**, not items alone.

## 31. Adding Metrics with Clear Commit Boundaries

Micrometer can time and count distinct execution segments. The example below measures **worker step execution duration**, **not per-chunk DB commit duration**:

~~~java
@Bean
StepExecutionListener workerStepTimingListener(MeterRegistry registry) {
    // Test/telemetry state lives in this JVM only; not a checkpoint.
    ConcurrentMap<Long, Long> startedAt = new ConcurrentHashMap<>();
    return new StepExecutionListener() {
        @Override
        public void beforeStep(StepExecution stepExecution) {
            Long id = stepExecution.getId();
            if (id != null) {
                startedAt.put(id, System.nanoTime());
            }
        }

        @Override
        public ExitStatus afterStep(StepExecution stepExecution) {
            Long id = stepExecution.getId();
            Long start = id == null ? null : startedAt.remove(id);
            if (start != null) {
                long elapsed = Math.max(0L, System.nanoTime() - start);
                Timer.builder("batch.worker.step.duration")
                        .tag("status", stepExecution.getStatus().name())
                        .tag("step", "workerStep")
                        .register(registry)
                        .record(elapsed, TimeUnit.NANOSECONDS);
            }
            return stepExecution.getExitStatus();
        }
    };
}
~~~

**Limitations of this illustrative example:**

- `System.nanoTime()` measures elapsed time **within this JVM only**; never pass it across processes or use it as a crash-recoverable checkpoint.
- `startedAt` is a transient in-JVM map keyed by `StepExecution` ID; it **never persists monotonic timestamps to `ExecutionContext`/`JobRepository`**. Production can use Observation lifecycle hooks instead of a manual map.
- `afterStep` reflects execution lifecycle, not necessarily completion of all metadata persistence or business publication.
- If the worker JVM is killed before `afterStep`, this timer **never records**; rely on heartbeats, `JobRepository`, and timeout monitors.
- Never put `jobExecutionId`, `recordId`, or `chunkSequence` into high-cardinality metric tags; keep them in access-controlled logs and traces.
- To time **chunk commit outcomes**, instrument the transaction manager / `TransactionSynchronization.afterCommit` rather than treating `ItemWriteListener.afterWrite` as commit proof.

**If your application already exposes Spring Batch Micrometer/Observation metrics**, leverage existing instrumentation rather than double-counting identical metrics with custom listeners.

## 32. End-to-End Tracing: Finding Where Time Actually Goes

In remote chunking:

~~~text
manager: source read → chunk formed
manager: broker publish
broker: queue wait
worker: consume/deserialize
worker: processor
worker: DB write + transaction commit outcome
worker: reply publish
manager: reply receive/correlation
downstream: visibility/publication
~~~

**Protocol correlation IDs** differ from `traceId`: one trace can span many chunk messages, while one logical chunk can redeliver across multiple attempt spans. Use both during investigations.

Analysis:

- 15 s broker queue wait, 30 ms worker process: raising timeouts solves nothing; fix capacity, backpressure, and consumer count.
- 5 s worker process, high CPU: profile processor, evaluate parallelism and data skew.
- 3 s DB commit, high pending connections: optimize DB/pool, lower concurrency or chunk size.
- Worker published reply yet manager waited 60 s: check reply routing, correlation bugs, and stale/duplicate replies.
- All chunks committed yet batch report appears 20 minutes later: publication/validation barrier is the end-to-end SLA bottleneck.

**Never add per-tier p99s into a total p99.** Identify the critical path using spans from **the same logical request**, supporting metrics, and awareness of clock skew between manager and worker hosts.

## 33. Benchmarks Must Mirror Real Workloads, Not Just the Happy Path

A valid benchmark must specify **at least six variables**:

1. **Input snapshot:** record count, size distribution, tenant mix, sparse IDs/files, and valid/invalid ratios.
2. **Arrival profile:** pre-loaded all at once, bursty, or steady? Is time-to-first-result required?
3. **Environment:** Java/Spring Batch/DB versions, CPU/memory, worker nodes, network, storage, broker, pool sizes.
4. **Configuration:** chunk size, partition count, executor threads/queues, prefetch, consumer concurrency, DB connection pools.
5. **Failure profile:** probability of transient DB errors, broker retries, worker crashes, slow partitions, and recovery paths.
6. **Outcome definition:** inputs covered, logical records committed, skipped/quarantined, job completion, publication, and p95/p99.

**Repeat every configuration multiple times** with identical data generation; report medians alongside variability/confidence intervals when sample sizes allow. Warm up or isolate classloader/connection/cache effects intentionally, **never erasing warm-up cost** when startup latency directly affects short-job SLAs.

### Never Compare Databases in Different States

If test A inserts 3 million rows into an empty table while test B executes `ON CONFLICT DO NOTHING` against 3 million **pre-existing** keys, throughputs are incomparable. Reset snapshots/targets identically before every run or use fresh keys/versions with equivalent table/index statistics. Also track index bloat, WAL/checkpoints, and cache warmth.

## 34. Controlled Benchmark Matrix

A multi-phase experiment varying only one parameter group per phase:

| Phase | Parameter Swept | Held Constant | What to Read |
| --- | --- | --- | --- |
| A. Chunk | `B=50, 200, 500, 1000` | Workers=1, identical input/DB | Commit overhead, rollbacks, p99 |
| B. Concurrency | `workers=1, 2, 4, 8` | Pick 1–2 good chunk sizes from A | Speedup, pool waits, queue age |
| C. Transport | Prefetch / in-flight budget & worker count | Source snapshot, business logic | Broker waits, throughput, redeliveries |
| D. Failure | Inject retries / crashes / slow partitions | Candidate configs | Recovery latency, duplicate effects |
| E. Burst | Arrivals at 0.5× / 0.8× / 1.0× / 1.2× capacity | Candidate configs | Backlog growth, p99 SLO |

**Never change `chunkSize`, `gridSize`, pool sizes, and DB indexes together**, or you will not know which change helped or hurt latency. Once individual effects are clear, test interactions via controlled experimental designs.

### Illustrative Results Table (Not Production Benchmarks)

| Config | Committed Throughput | Record p99 Latency | DB Pool Pending | Rollbacks/Retries | Meets SLO? |
| --- | ---: | ---: | ---: | ---: | --- |
| B=100, W=2 | 3,200 items/s | 0.35 s | Low | Low | Not enough throughput |
| B=500, W=4 | 4,600 items/s | 0.80 s | Low | Low | Likely meets SLO |
| B=1000, W=8 | 4,800 items/s | 4.5 s | High | Rising | Fails if p99 ≤ 2 s |
| B=2000, W=16 | 4,650 items/s | 12 s | Very high | Spiking | Fails |

These values **simulate a typical curve**. Real numbers vary sharply by DB, I/O, workload, and measurement boundary. This pattern shows **B=500, W=4** beating maxing out workers/chunks once a p99 constraint applies.

## 35. Picking a Point on the Pareto Frontier

Consider two configurations:

- A: throughput 5,000 items/s, p99 5 seconds.
- B: throughput 4,800 items/s, p99 0.8 seconds.

A is not "strictly better": A delivers ~4.2% higher throughput at more than 6× worse p99. If the SLO requires throughput ≥ 4,000 items/s and p99 ≤ 2 seconds, B passes while A fails.

The **Pareto frontier** is the set of configurations where no alternative achieves higher-or-equal throughput *and* lower-or-equal latency (strictly better on at least one axis) while preserving correctness and cost constraints. Adding **memory, DB cost, rollback risk, and compute budgets** makes the frontier multi-dimensional.

### A Pragmatic Decision Rule

1. Eliminate every candidate failing **correctness, data coverage, or crash recovery**.
2. Eliminate candidates violating hard SLOs on **p99 latency, batch deadlines, memory, pools, or backlogs**.
3. Among survivors, pick balanced throughput/cost with **headroom** for bursts and worker loss.
4. Re-benchmark whenever schemas, data distributions, DB versions, broker topologies, or business rules change.

**Never pick a point right on the saturation cliff just because one calm benchmark barely passed the SLA.** A tiny burst, GC pause, or slow query will push p99 past the limit.

## 36. Failure Injection: Does Useful Throughput Survive Errors?

| Case | Fault Injected | What Must Be Measured and Proven |
| --- | --- | --- |
| F01. DB deadlock | Two workers lock rows in opposite order | Bounded retry/fail; committed throughput, p99, zero lost updates |
| F02. Exhausted connection pool | Shrink pool / hold connections deliberately | Visible pending climb; no infinite hangs, zero data loss |
| F03. Unusually slow processor | Sleep / CPU load on one partition | Straggler/makespan, fairness, no false timeouts |
| F04. Mid-chunk worker crash | Kill JVM before commit | Clean rollback/replay, recovery latency |
| F05. Crash post-commit pre-reply | Kill worker between DB commit and broker ACK/reply | Idempotency; multiple attempts vs. unique effects |
| F06. Broker backlog | Cut consumers or inject network latency | Queue age, backpressure, bounded manager in-flight |
| F07. Misrouted replies | Route replies to wrong consumer/queue | Clear manager timeout, protocol correlation, no fake success |
| F08. Source snapshot mutated | Modify file/staging mid-checkpoint | Fail/reconcile rather than running fast on corrupted inputs |
| F09. Large payload outliers | Mix in 1% oversized records | Memory p99/GC, broker limits |
| F10. High skip rate | Malformed records per policy | Durable quarantine; quality gate blocks publish if breached |
| F11. Partition skew | Put 80–90% of work in one partition | Tail makespan and idle workers |
| F12. Slow downstream | Increase DB commit latency 10× | Backpressure engages without retry storms |
| F13. Queue full / rejection | Shrink executor capacity | Surfacing failure cleanly; zero dropped `StepExecution`s |
| F14. Whole-job restart | `FAILED` `JobInstance` with partial commits | Same snapshot, exact output, measured recovery SLA |

**Never treat throwing an exception inside a worker as equivalent to killing the JVM**: in local partitioning, killing the JVM kills manager and workers together; in distributed messaging, ACK/reply/redelivery behavior enters. Test against real brokers and DBs whenever transport and transactions are central.

## 37. Correctness Always Travels with Performance Metrics

Every Spring Batch benchmark run must verify afterward:

1. `JobExecution`/`StepExecution` statuses align with policy; zero pending/`UNKNOWN` work marked successful.
2. Expected source keys land strictly in **output, filtered, or quarantined** per contract.
3. No source key is both processed successfully and falsely counted as skipped.
4. Business amounts, tenant scopes, rule versions, and reconciliation totals match expectations.
5. Zero duplicate logical effects across retries, broker redeliveries, or restarts.
6. Committed chunks have matching metadata/outcomes; track `unknown` separately whenever uncertain.
7. Where whole-batch publication requires an atomic logical view, transition to `PUBLISHED` only after verifying all worker outcomes.

PostgreSQL SQL example where **each valid input produces exactly one output**:

~~~sql
-- Missing business output:
SELECT i.record_id
FROM staged_record i
LEFT JOIN normalized_record o
  ON o.batch_key = i.batch_key
 AND o.record_id = i.record_id
WHERE i.batch_key = :batchKey
  AND o.record_id IS NULL;

-- Unexpected business output:
SELECT o.record_id
FROM normalized_record o
LEFT JOIN staged_record i
  ON i.batch_key = o.batch_key
 AND i.record_id = o.record_id
WHERE o.batch_key = :batchKey
  AND i.record_id IS NULL;
~~~

These queries assume `staged_record`, `normalized_record`, and matching business keys; with valid filters/skips or 1-to-many outputs, adapt reconciliation cardinality accordingly. **Matching `COUNT(*)` totals can still hide one missing record plus one extra record.**

**Count only committed logical outputs in throughput KPIs** after passing correctness checks; `retry attempts/s`, `read/s`, and `message ACK/s` belong in separate diagnostics.

## 38. Runbook: Low Throughput, High p99 Latency

1. **Confirm SLOs and boundaries:** `records/s`, `chunks/s`, job makespan, or record-to-visible latency? Are arrivals bursty?
2. **Verify correctness:** `JobRepository`, durable outputs, missing/duplicate keys, failed/unknown chunks, and publication lag.
3. **Measure arrivals vs. completions:** are queue depth, oldest age, and pending requests climbing steadily?
4. **Locate the bottleneck:** manager reader/serialization, CPU processor, JDBC writer/commit, broker send/receive, reply routing, or validation?
5. **Check resources:** CPU, heap/GC, DB active/pending connections, row locks/deadlocks, broker unacked/prefetch, disk/network IOPS.
6. **Check effective concurrency:** active workers vs. `gridSize`/pod counts; are executor tasks queued or rejected?
7. **Evaluate chunk size:** commit overhead/item, transaction duration, rollback cost, and p99 across `B`.
8. **Check skew:** is one oversized partition/file dragging out the job tail while peers sit idle?
9. **Inspect retries/backoff:** how does logical success rate compare to invocation/message rate?
10. **Inspect backpressure:** does the manager keep dispatching into a saturated worker/DB? Is head-of-line blocking present?
11. **Vary one parameter:** chunk size, concurrency, prefetch, pool, or partition strategy; record baseline vs. result.
12. **Re-verify post-tuning:** exact outputs, p95/p99 passing, intact recovery, headroom, and rollback runbook.

### Pattern A — Adding Workers Leaves Throughput Flat

~~~text
W=4:   4,500 logical records/s, p99=0.8s
W=8:   4,600 logical records/s, p99=3.5s
DB CPU=95%, high pending connections, rising locks

=> DB is saturated; reduce W or optimize SQL/indexes,
   chunk transactions/locking, pools, and workload mix.
   Do not jump to W=16 hoping for luck.
~~~

### Pattern B — Manager Dispatches Fast Yet Outputs Trickle In

~~~text
Manager dispatch = 10,000 items/s
Worker commit = 4,000 items/s
Broker backlog rising, oldest age persistently high

=> Measure true worker/DB capacity and enforce backpressure
   on pending outcomes; never call dispatch rate throughput.
~~~

### Pattern C — Good Mean Yet Terrible p99

~~~text
Mean chunk service=40ms, p99 end-to-end request=20s.
Broker oldest age=18s.

=> Focus on queueing, fairness, and prefetch—
   not micro-optimizing processor CPU to save a few ms.
~~~

**Never "fix" latency by setting infinite timeouts, disabling DLQs, stripping checksums/validation, or forcing `JobRepository` metadata to `COMPLETED`.** Those hacks make dashboards look clean while endangering data integrity.

## 39. Common Pitfalls When Optimizing Throughput

| Pitfall | Why It Fails | Do This Instead |
| --- | --- | --- |
| Calling `readCount/duration` committed throughput | Ignores retries, filters, and rollbacks | Track logical commit / output coverage metrics |
| Maximizing raw `records/s` alone | Breaks p99 latency and data quality | Optimize under explicit SLO constraints |
| Raising chunk size indefinitely | Inflates transaction/lock/memory/retry costs | Sweep chunk sizes and inspect tails |
| Raising `gridSize` while pool has 4 threads | Adds zero real concurrency | Monitor active workers and executor queues |
| Raising pool threads when DB is at 100% | Adds contention and WIP | Fix the bottleneck and relieve overload |
| Assuming large `prefetch` is always better | Causes uneven work and redelivery bursts | Bound prefetch to workload behavior |
| Equating dispatch rate with processing rate | Queues can grow unboundedly | Track queue age + correlated completions |
| Sizing DB connections = worker count | Cursors, writers, and metadata have distinct needs | Measure pool active/pending and lifecycles |
| Summing per-tier p99s into total p99 | Percentiles are not linearly additive | Trace end-to-end per logical request |
| Watching only averages | Hides tail spikes | Track p95/p99 and oldest age |
| Using unbounded buffers | Drives up RAM, GC, and latency | Enforce backpressure and bounded queues |
| Skipping restart tests after changing chunk size | Alters checkpoint and transaction behavior | Run fault injection with idempotent writers |
| Counting redeliveries as new work | Artificially inflates throughput | Key by logical business operation IDs |
| Using `skip(Exception.class)` to finish faster | Drops business records silently | Classify retry/skip/fail + quarantine |
| Benchmarking DBs in unequal states | Produces unfair comparisons | Use immutable snapshots / clean resets |
| Splitting partitions solely by ID width | Can create severe record-volume skew | Use skew-aware partitioning |
| Ignoring validation/publication barriers | Sees only worker speedups | Measure record-to-visible and job makespan |
| Targeting 99% utilization for p99 SLOs | Queueing explodes on tiny bursts | Maintain capacity headroom |

## 40. Hands-on Lab: Finding the Optimal Balance

Build a Java 17+ / Spring Batch 5.x job importing 1 million records from a PostgreSQL snapshot or immutable CSV files, split across non-overlapping source key ranges. The output database enforces a unique business key and an idempotent writer; every benchmark run carries an explicit `batchKey`/source version.

**Part A — Establish Baseline**

1. Run 1 worker with chunk 100; measure **committed logical records/s**, job wall time, record p50/p95/p99 latency, and DB connection waits.
2. Measure time-to-first-result and time-to-publication if downstream does not query the DB directly.
3. Reconcile exact keys and values—never `COUNT(*)` alone.

**Part B — Chunk Size and Concurrency**

4. Sweep chunks 50 / 200 / 500 / 1,000 with `workers=1`; record commit latency, WAL/lock waits, and memory.
5. Keep 1–2 chunk candidates and sweep `workers=1/2/4/8` via local partitioning; track active threads, pool pending waits, and skew.
6. If input/DB scale warrants, test remote partitioning and compare network/manager overhead—always on comparable snapshots.
7. For remote chunking, test pending-request budgets and broker prefetch; track oldest queue age, redeliveries, and correlated completions.

**Part C — Failures and SLOs**

8. Kill a worker before DB commit; verify rollback and restart.
9. Kill after DB commit before reply; verify idempotency and recovered outcomes.
10. Inject 1% transient errors with bounded retries plus one intentionally slow partition.
11. Inject a short burst above capacity; confirm backpressure caps WIP without losing work.
12. Pick a configuration meeting `throughput >= target`, `p99 latency <= SLO`, bounded memory, and exact business outcomes.

**Part D — Report**

13. Plot `committed throughput vs. p99 latency` across tested configurations.
14. Mark the knee point / Pareto candidates and explain how resource bottlenecks shifted.
15. Document recommended settings, capacity headroom, alert thresholds, and rollback triggers for production drift.

**Completion criteria:** optimal settings are **proven by data** rather than hardcoded formulas; zero missing or duplicate logical effects occur, and restart/cancellation follow protocol cleanly.

## 41. Pre-Production Checklist

- [ ] Defined throughput as **completed/committed logical outcomes**, never dispatch, read, or attempt rates.
- [ ] Defined latency boundaries: queue wait, worker time, chunk commit, record-to-visible, and job wall time.
- [ ] Set p95/p99/oldest-age SLOs and whole-batch deadlines rather than relying on averages alone.
- [ ] Separated bulk vs. latency-sensitive workloads, protecting fairness and capacity as needed.
- [ ] Locked immutable input sources, snapshots/versions, and stable partition mappings across restarts.
- [ ] Established baselines and chunk-size benchmarks with lock, commit, memory, and retry metrics.
- [ ] Verified JDBC batch/SQL optimizations alongside business idempotency.
- [ ] Prevented unsafe shared mutable cursors across threads; used `@StepScope` for partitioning where needed.
- [ ] Sized active executor workers, `gridSize`, queue capacity, and DB connection pools from empirical measurements.
- [ ] Tested DB pool exhaustion, executor rejection, and hot-row contention.
- [ ] Measured skew and slowest partitions rather than average partition latency alone.
- [ ] For remote chunking, tracked manager dispatch, broker queue age, worker commits, and reply correlation separately.
- [ ] Enforced explicit bounds on pending requests, prefetch, and backpressure—no infinite queues.
- [ ] Never conflated broker ACKs, writer calls, DB commits, and `JobRepository` `COMPLETED`.
- [ ] Classified retry/skip/fail cleanly with bounded backoff and quality gates.
- [ ] Built idempotent writers that detect content-mismatched conflicts and survive post-commit pre-reply crashes.
- [ ] Repeated benchmarks on identical snapshots in production-like environments with full run logs.
- [ ] Ran key/value/filter/quarantine correctness reconciliation after every benchmark.
- [ ] Tested slow partitions, queue bursts, long GCs, source mutations, and whole-JVM crashes.
- [ ] Kept metrics low-cardinality while capturing traces/logs for slow requests and uncertain outcomes.
- [ ] Reserved capacity headroom for traffic bursts, worker loss, and maintenance.
- [ ] Documented runbooks to isolate bottlenecks before raising threads, chunk sizes, or timeouts.
- [ ] Published batches only after verifying all worker outcomes and business reconciliation.

**Takeaway:** in Spring Batch scaling, **low latency** and **high throughput** are not absolute opposites, yet concrete trade-offs emerge at **chunk boundaries, queueing, concurrency, transaction locks, prefetching, retries, and publication**. Larger batches trim fixed overhead and extra workers tap idle capacity—yet both backfire past saturation or drive up tail latency. Measure **committed throughput, end-to-end p95/p99, backlogs, resource saturation, and recovery correctness** on the exact same snapshot, then pick the configuration meeting **SLOs with headroom**—never racing blindly for a maximum `records/s` number.
