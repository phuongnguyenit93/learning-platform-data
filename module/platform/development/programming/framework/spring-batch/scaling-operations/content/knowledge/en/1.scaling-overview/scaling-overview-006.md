# Read and Write Speed Limits in Spring Batch

## Lesson Objectives

A Spring Batch job can run on 16 threads or multiple worker JVMs and still go no faster because everything waits on a single source query, a target database, or an external service. To scale large-data workloads, you must distinguish **read throughput**, **processing throughput**, and **write throughput**, then identify which stage limits the completion rate of the entire job.

This lesson belongs to the **Scaling Overview** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module. It connects read/write bottleneck measurement to choosing among multi-threaded steps, parallel steps, partitioning, distributed models, thread safety, retry/restart behavior, and real-resource operations.

After this lesson, you will be able to:

- Measure and distinguish items read/sec, items written/sec, bytes/sec, latency, and job elapsed time.
- Explain why adding threads or workers cannot bypass limits of the source or destination system.
- Estimate pipeline throughput limits, including cases where the processor filters or fans out multiple output items.
- Spot bottlenecks in query plans, indexes, cursors, pagination, JDBC, batch writes, locks, transaction logs, and connection pools.
- Choose read/write improvements before raising concurrency or distributing across multiple JVMs.
- Build controlled benchmarks, test failures/restarts, and avoid trading data correctness for speed.

## 1. Read Speed and Write Speed Are Different Quantities

A chunk-oriented step typically follows this processing path:

~~~mermaid
flowchart LR
    A[(Source)] --> R["ItemReader<br/>read data"]
    R --> P["ItemProcessor<br/>filter / transform"]
    P --> W["ItemWriter<br/>write per chunk"]
    W --> B[(Destination)]
~~~

We can define:

- **Read throughput:** number of items recorded as read by the reader per second.
- **Process throughput:** number of items processed per second; during retries, specify whether you count processing attempts or unique items.
- **Write throughput:** number of output items successfully recorded by the writer per second.
- **Byte throughput:** data volume transferred over network/disk per second; useful when item sizes vary widely.
- **Latency:** time to complete a single read, write, chunk, or transaction; governs how much concurrency is needed.
- **Job elapsed time:** total duration from job/step start to finish, including opening connections, initialization, waits, retries, and step coordination.

Spring Batch records **readCount**, **writeCount**, **filterCount**, **skipCount**, **commitCount**, and **rollbackCount** on `StepExecution`. They help observe outcomes, yet do not pinpoint which stage is slow: finding root causes requires metrics from JDBC, the database, CPU, memory, network, and external systems.

### Why Does `readCount` Differ from `writeCount`?

A processor may return **null** to filter an item, items may be skipped under a skip policy, or a writer may emit batched outputs. Therefore, never assume:

\[
\mathrm{readCount} = \mathrm{writeCount}
\]

For example, reading 1 million transactions where only 70% are valid for aggregation yields roughly **700,000** valid written items under a 1-to-at-most-1 model. If write throughput is 7,000 items/s, understand that as 7,000 **output items** per second, not 7,000 input items/sec.

## 2. Pipeline Throughput Limits

Each stage has a **maximum service capacity** when measured under specific conditions. A steady pipeline cannot complete faster than its limiting stage.

For a one-to-one pipeline (each read item produces one written item), the ideal bound is:

\[
R_{\mathrm{job}}
\leq \min(R_{\mathrm{read}},R_{\mathrm{process}},R_{\mathrm{write}})
\]

where all terms share the same unit of **equivalent input items/second**. This is an **upper bound**, not a guaranteed runtime rate: reading, processing, and writing may be partially serialized, share connections, or contend for resources.

### When the Processor Filters or Multiplies Items

Let:

- \(R_r\): source read capacity in input items/sec.
- \(R_p\): processing capacity in input items/sec.
- \(R_w\): write capacity in output items/sec.
- \(a\): average output items per input item, measured on representative business data.

When the conversion ratio stays relatively stable and no other bottleneck interferes:

\[
R_{\mathrm{input,effective}}
\leq \min\left(R_r,R_p,\frac{R_w}{a}\right)
\]

If the processor filters out 25% of input, \(a=0.75\). If each input item generates three output records, \(a=3\). The \(a=0\) case needs separate analysis since the job may write nothing; never divide by 0.

**Hypothetical example:** Reader maxes out at 12,000 input items/s; processor handles 18,000 input items/s; writer maxes out at 7,000 output items/s; 75% of items are retained. Then:

\[
R_{\mathrm{input,effective}}
\leq \min\left(12\,000,\,18\,000,\,\frac{7\,000}{0.75}\right)
\approx 9\,333\ \mathrm{input\ items/s}
\]

Even though the reader can read 12,000 items/s, effective input speed is capped near **9,333 items/s** because the writer is the bottleneck. Boosting the reader to 20,000 items/s without changing the writer will **not** speed up the pipeline.

### From Throughput to Completion Time

With \(N\) input items and sustainable throughput \(R\), a simple lower bound is:

\[
T_{\mathrm{processing}}\geq\frac{N}{R}
\]

For instance, 9 million items at a 9,333 items/s limit require at least around **964 seconds (16 minutes)** for processing under this estimate. Real runtime also includes initialization, waits, aggregation, load swings, rollbacks, and restarts.

**Note:** A standard chunk-oriented step is not three completely decoupled stages with infinite buffers. Within a chunk, read/process/write coordinate inside the framework's transaction loop; standalone stage rates reflect stage capacity and cannot be added or subtracted like independent machines without considering actual execution flow.

## 3. Why Adding Workers Cannot Fix a Shared Bottleneck

Suppose a target database sustains at most **10,000 records/s** under current schema, transactions, and load. One worker handles 4,000 records/s; three workers could ideally emit 12,000 records/s, yet the database still cannot sustainably absorb more than its assumed cap.

~~~mermaid
flowchart TB
    W1["Worker 1<br/>4k/s"] --> D["Target DB<br/>cap 10k/s"]
    W2["Worker 2<br/>4k/s"] --> D
    W3["Worker 3<br/>4k/s"] --> D
    W4["Worker 4<br/>4k/s"] --> D
    D --> O["Completion throughput<br/>cannot exceed DB cap"]
~~~

As workers increase, several symptoms can appear:

- Connection pools hit limits and connection wait times climb.
- Queries scanning the same table examine too many rows, competing for DB CPU and I/O.
- Write transactions hold locks longer, causing lock waits and deadlocks.
- Transaction logs or storage devices saturate.
- Timeout-triggered retries rise; total work performed can exceed the original baseline.
- Brokers or external APIs accumulate growing queues, increasing latency despite more workers.

Distinguish **per-worker capacity** from **total shared-resource capacity**. Adding replicas scales only genuinely independent work backed by adequate resources.

### Budget-Based Upper-Bound Formula

With \(p\) workers each handling at most \(r\) items/s standalone, while source and destination cap out at \(R_r\) and \(R_w\) in the same units, you can estimate:

\[
R_{\mathrm{job}}\leq\min(p\,r,R_r,R_w)
\]

This is a rough upper bound assuming one-to-one processing. In practice, \(r\) can **shrink as \(p\) grows** because workers compete for CPU, DB, and network.

## 4. Common Bottlenecks in `ItemReader`

### 4.1. Query Plans and Indexes

A slow reader may execute queries scanning millions of rows even when fetching only a few thousand records per call. Example:

~~~sql
SELECT id, customer_id, amount_cents
FROM orders
WHERE business_date = :businessDate
  AND id > :lastSeenId
ORDER BY id
LIMIT :pageSize;
~~~

This query illustrates keyset pagination; predicates, `LIMIT` syntax, and optimal indexes depend on the database engine. Inspect **EXPLAIN/EXPLAIN ANALYZE**, rows scanned, selectivity, sorts, index access, and I/O waits. In the query above, indexes covering `business_date` and `id` should be evaluated, though no single index fits every data distribution.

**Adding read threads does not cure a bad query plan.** If each worker triggers a full table scan, adding workers multiplies load on the source system.

### 4.2. Cursors and Paging Carry Different Costs

**`JdbcCursorItemReader`** streams over a `ResultSet`/cursor, typically holding read resources open throughout the step. It works well for large datasets when the driver and DB stream efficiently and settings are verified, but monitor connections, timeouts, restartability, and cursor state.

**`JdbcPagingItemReader`** fetches data page by page; each page issues a query and usually requires a clear, unique sort key to prevent duplicates or omissions. Efficiency depends on paging strategy, indexes, and dataset stability. Some `OFFSET`-based paging approaches force the DB to skip many rows at high offsets; keyset/range approaches can perform better depending on the reader and DB.

**`FlatFileItemReader`** is bounded by file I/O speed, decoding, parsing, and file splitting. A single file with a shared pointer is not automatically safe for multi-threaded reads; you may need separate files/byte ranges or a different read design.

**API-backed readers** face latency, quotas, server-side pagination, and retry policies. If the source enforces a 500 req/s rate limit, adding 20 workers may just trigger HTTP 429 errors and backoff.

### 4.3. JDBC Fetch Size and Page Size

**Fetch size** is typically a hint to the JDBC driver on how many rows to retrieve per network round trip. **Page size** on a paging reader sets the size of one query page. Neither equals the step's **commit interval**.

| Setting | Primary Meaning | Risk If Misconfigured |
| --- | --- | --- |
| JDBC fetch size | Driver row-retrieval batching | Too small increases round trips; too large inflates buffers/memory |
| Paging page size | Rows requested per page query | Too small increases query count; too large increases latency and memory |
| Commit interval | Target input items per chunk and transaction boundary | Too small increases commits; too large stretches transactions and rollbacks |
| Reader concurrency | Number of concurrently active readers | DB/pool/API-quota contention; broken checkpoints if sharing state |

Never assume every driver honors fetch size or streams identically under the same configuration. Verify real behavior with metrics and profiling.

### 4.4. Processing Work Hidden Inside the Reader

Sometimes a “slow read” bottleneck is actually a CPU-heavy **`RowMapper`**, JSON/XML parsing, timezone conversion, decompression, or entity mapping. If the DB query returns quickly yet the application burns CPU constructing objects, adding indexes will barely help.

Measure **DB query execution time**, **network transfer time**, and **mapping/parsing time** separately. Over tens of millions of items, heavy small-object allocations can trigger significant GC overhead.

## 5. Common Bottlenecks in `ItemWriter`

### 5.1. Row-by-Row Writes vs. Batched Writes

A writer issuing one SQL statement per item generally causes far more round trips than one using JDBC batching. Writing 1 million records via 1 million separate round trips can spend vastly more time on network waits and transactions than sending grouped statement batches.

Spring Batch provides writers like **`JdbcBatchItemWriter`** to batch updates. Still, **invoking the writer once for 500 items** does not guarantee the DB executes it as a single physical operation: driver settings, SQL type, batch configuration, indexes, and DB internals all matter.

Illustrative logic:

~~~java
@Bean
public JdbcBatchItemWriter<OrderSummary> orderSummaryWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<OrderSummary>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO order_summary
                     (order_id, total_cents)
                 VALUES (?, ?)
                 ON CONFLICT (order_id)
                 DO UPDATE SET total_cents = EXCLUDED.total_cents
                 """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.orderId());
                ps.setLong(2, item.totalCents());
            })
            .build();
}
~~~

This is a **PostgreSQL** example using the Spring Batch 5.x API and Java 17; it assumes an `OrderSummary` class/record, required imports, and a **`UNIQUE`/`PRIMARY KEY`** constraint on `order_id`. Upserting is only safe if business rules allow overwriting values for the same key. If the writer accumulates amounts or triggers side effects, design dedicated idempotency.

### 5.2. Commit Intervals Hit Diminishing Returns

Chunks that are too small pay transaction overhead repeatedly. Chunks that are too large can:

- Hold connections, transactions, and locks longer.
- Consume more heap buffering output items.
- Increase rollback/retry cost when an error occurs near the end of a chunk.
- Put heavier pressure on transaction logs/undo segments.
- Hit timeouts when the DB is under load.

For example, benchmark chunk sizes **50, 100, 250, 500, 1,000** and observe throughput **alongside** transaction duration, rollbacks, and peak heap. No single commit interval fits every workload.

### 5.3. Indexes, Constraints, and Write Contention

Writing to tables with many indexes, foreign keys, or triggers carries maintenance overhead. Some jobs slow down because workers update the same business key even when reading completely separate partitions.

For example, if eight workers all update one **`daily_total`** row, transactions queue behind the same row lock. An alternative architecture is having workers write partition-scoped outputs independently, followed by a sequential or controlled merge step.

Dropping indexes or relaxing constraints is not an automatic tuning move: they may enforce correctness and serve other business queries. Evaluate full costs, rollout plans, and data risks before altering schemas.

### 5.4. Writers Calling External Services

If a writer calls an HTTP API, speed is bounded by latency, connection limits, quotas, and partner limits. A DB transaction manager **does not roll back** an already-succeeded API call.

When scaling workers, apply concurrency caps, rate limiters, sensible retries/backoff, idempotency keys if supported by the API, and consider writing requests to a transactional outbox for asynchronous dispatch when business rules permit.

## 6. When Reading Is Faster Than Writing: Backlogs and Backpressure

Suppose the source supplies **15,000 items/s**, while the target system sustainably accepts only **9,000 items/s**, with a 1:1 input-to-output ratio.

With an **unbounded intermediate queue**, the backlog grows ideally at roughly:

\[
15\,000 - 9\,000 = 6\,000\ \mathrm{items/s}
\]

After 10 minutes, queued items can reach **3.6 million** if those rates persist without throttling. At an average of 1 KiB per item before overhead, raw payload alone is about **3.43 GiB**. Actual memory/disk footprint is higher due to metadata, serialization, and replication.

In a **synchronous chunk-oriented step**, the reader does not keep pumping items endlessly while the writer lags; the chunk loop naturally enforces backpressure. In **remote chunking**, however, producer/broker/workers can build massive pending message queues, requiring explicit backpressure.

Control mechanisms:

- Cap in-flight chunks/messages.
- Use bounded queues with blocking/throttling policies.
- Limit worker counts and target DB connections.
- Monitor queue depth, message age, retry rate, and processing time.
- Define handling rules when workers slow down or the target becomes temporarily unavailable.

**A longer queue does not mean higher throughput.** It usually indicates the producer outpaces consumers, pushing completion times even later.

## 7. When Writing Is Faster Than Reading: Writers and Workers Starve for Input

Conversely, if the reader supplies only 3,000 items/s while the writer can handle 20,000 items/s, writers spend much of their time waiting on data. Improvements to examine:

1. **Optimize source queries and indexes**, checking rows scanned and read order.
2. **Improve fetch/paging efficiency** if driver/queries incur excessive round trips.
3. **Reduce heavy parsing/mapping** in the reader if application CPU is the bottleneck.
4. **Split the source into independent partitions** if the DB supports multiple concurrent readers.
5. **Change extraction methods** when the source supports bulk exports, snapshots, or partitioned files better than item-by-item API calls.

In remote chunking, the manager reads all items before dispatching to workers. If the manager's reader is the bottleneck, adding process/write workers brings little benefit. In remote partitioning, workers read their own ranges, though this can shift the bottleneck from the manager to aggregate source DB load.

## 8. Concurrency, Latency, and Little's Law

An I/O-bound system can use concurrency to hide wait times, yet concurrency does not scale throughput infinitely.

**Little's Law** for a stable system:

\[
L=\lambda W
\]

where:

- \(L\) is the average number of work items in the system;
- \(\lambda\) is the average completion rate (work items/sec);
- \(W\) is the average time a work item spends in the system (seconds).

For example, if a write API averages **0.2 seconds/request**, sustaining **100 requests/s** when each request handles one item requires roughly **20** concurrent in-flight requests in a steady system.

This math does not guarantee the API supports 100 requests/s: rate limits, DB quotas, retries, response variance, and server load still apply. Once the server saturates, raising concurrency drives **W** up while \(\lambda\) stagnates or drops.

### Connection Pools Cap Real Concurrency

Suppose four worker JVMs each configure a max connection pool of 12. The combined **maximum pool ceiling** across the four workers is 48 connections, excluding the manager and other apps. This does not mean 48 connections are always open; it is the upper budget they may consume.

When steps run multiple concurrent transactions, compare:

- Active connections and idle connections.
- Connection acquisition wait time.
- Query/commit durations.
- Transaction counts, lock waits, and overall DB throughput.

A pool that is too small creates queues; a pool that is too large wastes DB CPU/memory and worsens contention. Size pools based on the **entire system**, not a single JVM.

## 9. Multi-Threaded Step: Increasing Read/Write Load in One JVM

A **multi-threaded step** uses a `TaskExecutor` to process chunks concurrently. It fits when work is independent, components are verified thread-safe, and source/destination capacity still has headroom.

~~~java
@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager tx,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OrderSummary> processor,
        ItemWriter<OrderSummary> writer,
        @Qualifier("batchExecutor") TaskExecutor executor) {

    return new StepBuilder("importStep", jobRepository)
            .<InputOrder, OrderSummary>chunk(250, tx)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
~~~

This snippet illustrates Spring Batch 5.x style; supply imports, DTOs, beans, and a properly configured executor in a real application.

**Critical risk:** many `ItemReader`s holding mutable state such as cursors or file positions are not thread-safe by default. Setting a `TaskExecutor` does not guarantee read-once semantics, commit ordering, or safe restarts. Audit reader, processor, writer, connection pools, transactions, and checkpoints before increasing threads.

A practical experiment is stepping 1 → 2 → 4 → 8 threads while tracking **read throughput**, **write throughput**, **query latency**, **rollbacks**, and **data reconciliation** together. If read throughput rises while write throughput stays flat, the writer or target is likely the bottleneck.

## 10. Partitioning: Multiple Independent Readers Sharing Source Resources

Partitioning gives each worker its own data slice, avoiding shared mutable read pointers:

~~~mermaid
flowchart TB
    M[Manager + Partitioner] --> P1["Partition A<br/>ID [1, 100001)"]
    M --> P2["Partition B<br/>ID [100001, 200001)"]
    M --> P3["Partition C<br/>ID [200001, 300001)"]
    P1 --> W1[Worker Step 1]
    P2 --> W2[Worker Step 2]
    P3 --> W3[Worker Step 3]
    W1 --> DB[(Shared source / destination)]
    W2 --> DB
    W3 --> DB
~~~

With **local partitioning**, workers run on threads inside one JVM. With **remote partitioning**, they can run across separate JVMs/machines. Both require a `Partitioner`/`ExecutionContext`, stable partition names, and range-scoped queries.

### Example Worker Reader Receiving an ID Range

~~~java
@Bean
@StepScope
public JdbcCursorItemReader<InputOrder> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    if (minId == null || maxId == null || minId >= maxId) {
        throw new IllegalArgumentException("Invalid partition bounds");
    }

    return new JdbcCursorItemReaderBuilder<InputOrder>()
            .name("orderReader")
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
                    new InputOrder(
                            rs.getLong("id"),
                            rs.getLong("amount_cents")))
            .saveState(true)
            .build();
}
~~~

This Spring Batch 5.x example assumes `InputOrder` is a record with **`id`** and **`amountCents`** fields, with imports and infrastructure beans declared. **`@StepScope`** binds a reader to the current `StepExecution` context; the framework does not generate ID ranges without a `Partitioner`.

Ranges follow the **inclusive lower bound, exclusive upper bound** rule. Lock data boundaries and high-watermarks stably across restarts. If the source mutates mid-run, evaluate snapshot/isolation guarantees or change-handling strategies; partitioning by ID alone does not guarantee a consistent data snapshot.

### Partition Balance and Throughput

If partition A has 1 million items, partition B has 5,000 items, and partition C has 3,000 items, total job time is still dragged out by partition A. Equal ID spans do not guarantee equal row counts due to ID gaps or skewed distributions.

Creating more partitions than workers can smooth load balance, though excessive tiny partitions increase metadata, reader initialization, and coordination overhead. Measure **duration per partition** alongside read/write counts to spot skew.

## 11. Remote Chunking and Remote Partitioning Hit Different Limits

| Trait | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Who reads the source? | Manager reads items | Each worker reads its assigned slice |
| Data sent over network | Items/chunks and replies | Work requests/partition descriptors; related metadata |
| Common read bottlenecks | Central reader, serialization, broker | Source DB serving multiple readers, queries/indexes |
| Common write bottlenecks | Target DB/API shared by workers | Target DB/API shared by workers |
| Scaling workers | Helps when process/write is slower than reading | Helps when source tolerates multiple independent readers |
| Operational complexity | Message queues, acks, retries, payloads | Partition ownership, `StepExecution`, repository, coordination |
| Correctness needs | Idempotent writes when messages are redelivered | Non-overlapping partitions, checkpoints, and idempotency |

**Remote chunking:** if the manager reads at most 6,000 items/s, workers totaling 30,000 items/s capacity will not turn input into 30,000 items/s. Adding workers only helps when processing/writing was the original bottleneck.

**Remote partitioning:** eliminates the central reader bottleneck, yet if four workers trigger full scans or saturate I/O on the source DB, aggregate read throughput can drop below that of one tuned reader.

Beyond throughput, both models must handle workers dying after committing before acks reach the manager, broker disconnects, and unsynchronized metadata updates. Never rely on worker count or ack status to assume “exactly once”; enforce idempotency and business reconciliation.

## 12. Commit Interval Affects Both Read and Write Speed

In a chunk-oriented step, the **commit interval** determines the target input item count per chunk. An interval that is too small triggers excessive commits, hurting write throughput with overhead. An interval that is too large increases memory usage, transaction duration, locks, and rework on rollback.

Example with 2 million input items, assuming no filters/skips/retries:

| Commit Interval | Approx. Chunks | What to Observe |
| ---: | ---: | --- |
| 10 | 200,000 | Is commit overhead excessive? |
| 100 | 20,000 | Does the writer batch more effectively? |
| 500 | 4,000 | How do throughput and transaction duration balance? |
| 2,000 | 1,000 | Do heap, locks, or rollback costs spike? |
| 10,000 | 200 | Do transactions run too long or time out? |

Do not infer the **exact DB commit count** purely from this table because metadata updates, errors/retries, and transaction configurations add operations. No single interval is universally optimal; measure on your actual workload.

**Distinction:** a reader with page size 200, a writer with a different JDBC batch size, and a step with commit interval 500 is an entirely valid setup. Page/fetch/batch sizes belong to the reader/driver/writer layer, while commit interval governs the chunk cycle.

## 13. Measuring the Right Bottleneck with Data

### 13.1. Spring Batch Metrics

A basic calculation:

\[
\mathrm{ReadRate}=\frac{\mathrm{readCount}}{T_{\mathrm{step}}},\qquad
\mathrm{WriteRate}=\frac{\mathrm{writeCount}}{T_{\mathrm{step}}}
\]

Units are items/s; \(T_{\mathrm{step}}\) is step elapsed time in seconds, including waits, retries, and completion overhead. When comparing runs, use equivalent datasets and identical filter/skip policies.

Useful `StepExecution` counters:

| Counter | Interpretation |
| --- | --- |
| `readCount` | Number of items recorded as read by the reader |
| `writeCount` | Number of output items recorded as written by the step |
| `filterCount` | Items filtered out by the processor |
| `commitCount` | Commit count tracked at the `StepExecution` level |
| `rollbackCount` | Rollback/retry signal requiring investigation |
| `readSkipCount`/`processSkipCount`/`writeSkipCount` | Items skipped at each stage |
| `startTime`/`endTime` | Boundaries for step duration when populated |

A **metadata read query** can aid investigation, depending on schema and `JobRepository` version:

~~~sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
~~~

**Note:** inspecting `commitCount` does not reveal every DB transaction or exact wait times. Combine it with DB/driver metrics, application logs, and tracing.

### 13.2. Source/Destination Metrics

**Read side:**

- p50/p95 query latency, rows scanned/returned, query counts, and execution plans.
- JDBC connection waits, fetch/page latency, and network receive throughput.
- Parser/mapper CPU, GC, and allocation rate.
- Read duration per partition and worker idle ratio.

**Write side:**

- Batch write duration, commit latency, and transaction duration.
- DB log I/O, active connections, lock waits, and deadlocks.
- Items per batch, constraint errors, and retries.
- API/quota wait time and 429/5xx response counts when calling external services.

**End-to-end:**

- Job/step elapsed time and effective throughput.
- CPU, heap, and GC per JVM; disk/network per host.
- Queue depth, message age, and worker utilization if distributed.
- Unique business keys written and missing/duplicate records after restart.

### 13.3. Do Not Confuse Latency with Throughput

A 100 ms DB request does not restrict a system to 10 items/s if many valid requests run concurrently. Conversely, many in-flight requests do not guarantee high throughput if the DB is already saturated. Measure **active concurrency, response latency, and completed items/sec together**.

For workloads with varying item sizes, add **MB/s** and item size distributions. Two runs both hitting 10,000 items/s—one averaging 1 KiB and another averaging 50 KiB—place vastly different loads on network and heap.

## 14. Controlled Benchmarking Process

A solid experiment answers: **what is the bottleneck, where did a change improve it, and at what cost?**

### Step 1 — Choose Representative Data

Match production-like volume, item size, key distribution, filter/skip ratios, update rates, and indexes. Running a few thousand records on an empty database lets startup dominate runtime and misleads about sustained speed.

### Step 2 — Measure a Low-Concurrency Baseline

Start with one step and low thread count, recording:

- Read/process/write durations on the representative dataset.
- `readCount`, `writeCount`, `filterCount`, commits/rollbacks.
- CPU/GC, query latency, batch write latency, connection waits, and locks.
- Sustained read/write rates across time windows rather than instantaneous peaks.

### Step 3 — Optimize the Slow Layer First

If **reading is slow**, inspect queries/indexes, source-side filtering, projected columns, fetch/page sizes, parsing, or range splitting. If **writing is slow**, inspect JDBC batching, index counts, locks, transaction durations, writer logic, and commit intervals.

Re-measure bottlenecks after each change: speeding up the reader often exposes the writer as the next limit.

### Step 4 — Increase Concurrency Incrementally

Test 1 → 2 → 4 → 8 threads/partitions/workers as infrastructure permits. Hold dataset, code, and other settings constant. Watch speedup, real throughput, DB saturation, and rollbacks.

### Step 5 — Test Failures and Restarts

Kill a worker mid-chunk, slow down the DB, induce connection errors, and inspect retries/backoff. After restarting, reconcile business keys—not just row counts. Accept a faster configuration only if it preserves output accuracy and keeps recovery within SLA.

### Illustrative Results Table

The numbers below are entirely **hypothetical**. The two rate columns reflect **separately measured read and write stage capacities** across comparable test runs, not two counters from a single `StepExecution`:

| Configuration | Read Capacity (input/s) | Write Capacity (output/s) | DB Lock Wait | Interim Conclusion |
| --- | ---: | ---: | --- | --- |
| 1 worker, chunk 100 | 4,000 | 4,000 | Low | Baseline |
| 2 workers, chunk 100 | 7,200 | 7,100 | Low | Parallelism helps |
| 4 workers, chunk 100 | 12,500 | 9,300 | Medium | Writer starting to bottleneck |
| 8 workers, chunk 100 | 14,000 | 9,100 | High | More workers counterproductive |
| 4 workers, chunk 500 + tuned writer | 14,000 | 12,300 | Medium | Write bottleneck improved |

This table shows how read capacity can exceed write capacity while **overall job completion throughput stays capped by writing**. These are isolated stage-capacity figures: when a 1:1 chunk-oriented step runs to `COMPLETED`, **final `readCount` and `writeCount` are typically close**; do not use separate capacity metrics to infer that a job read more items than it wrote without filters, skips, or errors.

Takeaway from the table: when scaling to eight workers fails to lift write rate, investigate the destination bottleneck instead of adding more workers.

## 15. Real-World Scenario: Eight Million Records in Ten Minutes

An enterprise processes **8 million transactions** after end-of-day cutoff. The processor filters out roughly **20%** of records that do not belong in the analytics warehouse. The SLA is completion within **10 minutes**, i.e., 600 seconds.

Expected output items:

\[
8\,000\,000 \times 0.8 = 6\,400\,000
\]

Under ideal division, minimum targets are:

\[
R_{\mathrm{input,required}}\geq\frac{8\,000\,000}{600}
\approx13\,333\ \mathrm{input/s}
\]

\[
R_{\mathrm{output,required}}\geq\frac{6\,400\,000}{600}
\approx10\,667\ \mathrm{output/s}
\]

Suppose the team measured these sustained capacities—all **hypothetical numbers**, excluding overhead:

| Component | Measured Capacity | Impact |
| --- | ---: | --- |
| Current source reader | 14,000 input/s | Read ceiling |
| Multi-worker processor | 18,000 input/s | Not bottlenecked |
| Current write destination | 9,000 output/s | Write ceiling |
| Output ratio | 0.8 output/input | Unit conversion required |

A writer at 9,000 output/s corresponds to:

\[
9\,000 / 0.8 = 11\,250\ \mathrm{input/s}
\]

Thus, maximum model pipeline input throughput is **11,250 input/s**, yielding a minimum duration of **about 711 seconds (11 minutes 51 seconds)**, missing the 10-minute SLA.

**Option A: add readers/workers only.** Even if read rate climbs to 20,000 input/s while the writer stays at 9,000 output/s, the effective ceiling **does not change**. Never add workers just because the source can read faster.

**Option B: optimize writer and commit interval.** The team improves JDBC batch writes, tunes queries/updates, and cuts contention to reach 12,000 output/s. The writer's converted ceiling becomes 15,000 input/s; now the **14,000 input/s** reader becomes the limit. Minimum runtime drops to **about 571 seconds (9 minutes 31 seconds)**, leaving very little headroom for startup and retries.

**Option C: re-measure reader, consider partitioning.** If the source DB supports multiple independent readers and total read rate rises to 18,000 input/s, the **12,000 output/s** writer becomes the cap; equivalent input rate is 15,000 input/s and ideal time is **about 533 seconds (8 minutes 53 seconds)**. That adds headroom for overhead, though end-to-end benchmarks and failure tests are still mandatory.

### Architectural Choice in This Scenario

- If a single JVM still has unused CPU and reader/processor/writer support concurrency, test multi-threaded steps or local partitioning.
- If ID ranges are independent, one JVM hits resource limits, and the source DB has headroom, try remote partitioning.
- If the manager reads fast enough while processing/writing is the bottleneck, consider remote chunking—remembering the target DB still imposes a shared cap.
- If the target API/DB is saturated, prioritize write optimization and load throttling over multiplying workers.

Never pick an architecture solely from error-free run times. SLAs may require sufficient headroom for restarts, transient recovery, and output reconciliation.

## 16. Retries, Restarts, and Data Correctness When Optimizing Reads/Writes

### 16.1. Raising Read Throughput Must Preserve Dataset Consistency

When multiple readers scan separate ranges, ensure:

- Each business key belongs to exactly one partition.
- No gaps or overlaps exist at ID/date/tenant boundaries.
- Read order is deterministic if a reader relies on position for restarts.
- High-watermarks or snapshot logic remain consistent when underlying data changes.
- Partition names and inputs match persisted `StepExecution`s on restart.

If a job reads a live mutating table, a record can change status or filter predicates between scans. Splitting by ID ranges alone does not guarantee snapshot consistency; proper business policies and data isolation are required.

### 16.2. Raising Write Throughput Must Preserve Idempotency

A worker may commit DB writes yet die before the manager receives acknowledgment. Depending on the architecture, the system may retry the chunk or partition. Writers must support safe re-execution, for instance via:

- Unique constraints on business keys.
- Semantically valid upserts.
- Idempotency keys for external APIs.
- Transactional outboxes when coordinating DB writes and messages.
- Reconciliation of business keys and states after retries.

Never use a job's **`COMPLETED`** status as sole proof that no records were duplicated or missed. Always validate business outputs.

### 16.3. Tuning Alongside Retry/Restart

Larger commit intervals reduce commit count yet increase rework on rollback. More workers raise concurrent transactions yet can increase deadlocks and timeouts. When testing a new setup, run this check:

1. Terminate a worker mid-chunk.
2. Bring it back up and restart using the planned operational procedure.
3. Measure reprocessed items, skip/retry errors, and completion time.
4. Compare output business keys against valid inputs.
5. Verify connections, locks, and queues stabilize cleanly after recovery.

**Meeting target throughput on the happy path** is never enough to prove production readiness.

## 17. Common Misconceptions

| Claim | What to Understand |
| --- | --- |
| “With 8 workers, read/write speed must scale 8x.” | Sources/destinations, CPU, DB connections, locks, and networks enforce shared ceilings. |
| “`readCount` > `writeCount` proves data loss.” | Processors can filter or skip items; check `filterCount`, `skipCount`, and business rules. |
| “Measuring items/sec alone is enough.” | You also need bytes/s, latency, p95 query/commit times, heap, contention, and correctness. |
| “Increasing fetch size equals increasing commit interval.” | Fetch size belongs to the JDBC driver; commit interval governs chunk transactions. |
| “Reading via multiple partitions is always faster than one cursor.” | It can overload the DB or cause full scans if queries/indexes are weak. |
| “Remote chunking splits reading across workers.” | In the standard model, the manager reads and sends items/chunks; workers process/write. |
| “Remote partitioning reduces source DB load.” | Workers read concurrently; total load on the source can **increase**. |
| “Calling the writer once for 500 items means one SQL statement.” | Writers/drivers may send batched statements; physical DB execution depends on configuration. |
| “A longer queue means higher throughput.” | Growing queues usually signal producers outpacing consumers, building backlogs and latency. |
| “DB rollback undoes sent HTTP requests.” | Side effects outside transactions require idempotency and separate coordination. |
| “A faster writer always makes the job faster.” | If the reader or processor is already the bottleneck, writer gains may not change job duration. |

## 18. Checklist for Verifying Read/Write Limits

- [ ] Read/write throughput clearly defined in **input** or **output** items and exact measurement window.
- [ ] Collected `readCount`, `writeCount`, filters/skips, and commits/rollbacks on the same representative dataset.
- [ ] Measured query plans, rows scanned, JDBC fetch/page latency, and reader parsing CPU.
- [ ] Measured batch write/commit latency, index overhead, lock waits, DB log I/O, and connection pools.
- [ ] Checked for API quota/rate limits or broker/network bottlenecks.
- [ ] Tuned chunk size and reader fetch/page sizes independently with benchmarks.
- [ ] Verified thread safety before enabling a multi-threaded step.
- [ ] If partitioning, confirmed non-overlapping inputs, stable partition names, and restartability.
- [ ] If remote, monitored message backlogs, worker states, acks/retries, and `JobRepository`.
- [ ] Implemented idempotency, retries/backoff, and post-failure data reconciliation.
- [ ] Measured speedup when increasing concurrency and identified the new bottleneck.
- [ ] Configuration meets SLA with resource headroom and acceptable recovery time.

## 19. Self-Check Questions

**1. A reader reads 20,000 items/s while the writer writes only 8,000 items/s, and each read item produces one written item. Does adding readers increase overall job throughput?**

Not meaningfully if the writer remains capped at 8,000 items/s. Optimize the writer/destination or adjust business requirements first.

**2. Why do you need to convert by filter ratio when comparing read throughput and write throughput?**

Because `readRate` is measured in input items/second while `writeRate` is measured in output items/second. If only 50% of items are written, a writer capacity of 5,000 output/s corresponds to 10,000 input/s under a 1-to-at-most-1 model.

**3. Can you share one singleton `JdbcCursorItemReader` with a 16-thread `TaskExecutor` and assume it is safe by default?**

No. Stateful/cursor-based readers may not be thread-safe; audit the reader and checkpointing, or use partitioning with independent range-scoped readers.

**4. Why does remote partitioning sometimes reduce read speed?**

Multiple workers scanning the source simultaneously increase query, index, connection, I/O, and lock pressure—especially if per-partition queries are inefficient.

**5. Why must connection wait time be measured alongside query duration?**

A step can be slow waiting to acquire a connection before the query even starts, even if the SQL itself runs fast. Adding threads when the pool/DB is already saturated rarely boosts throughput.

**6. If chunk 100 beats chunk 10, should you immediately jump to chunk 100,000?**

There is no basis to assume larger is better. Scale incrementally while measuring heap, transaction duration, locks, rollbacks, retries, and restarts; oversized chunks can degrade performance or trigger failures.

**7. A job hits target throughput during normal runs, yet duplicates 2,000 records after killing a worker. Does this setup pass?**

No. Data correctness is mandatory. You need an idempotent writer, accurate metadata/checkpoints, and verified restart testing.

---

**Key takeaway:** Spring Batch completion speed is bounded by **the stage with the lowest service capacity after converting to equivalent data units**, plus coordination overhead across stages. Adding threads, partitions, or workers only helps when parallelizable work genuinely relieves the bottleneck without overloading sources or destinations. Measure read/write throughput alongside latency, DB contention, and retry/restart behavior, then choose an architecture grounded in verified resource limits.
