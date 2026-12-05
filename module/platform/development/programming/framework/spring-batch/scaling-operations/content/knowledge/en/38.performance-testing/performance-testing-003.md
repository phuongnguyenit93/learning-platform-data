# Benchmarking Chunk Size in Spring Batch: Measure Properly Before Scaling Throughput

A Spring Batch job can speed up dramatically when changing `chunk(10)` to `chunk(200)` because commit frequency drops. Yet if you keep pushing up to `chunk(5000)`, throughput may actually fall due to oversized SQL batches, rising heap/GC pressure, long-held transactions, and higher rollback/retry costs. With a multi-threaded step or remote chunking, each chunk can also be **held concurrently across multiple threads or messages**, multiplying peak memory by **chunk size × concurrency**. Therefore, no single chunk size is optimal for every workload.

This lesson, **"Benchmarking Chunk Size,"** belongs to the **Performance testing** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its objective is to design and interpret benchmarks for large-data workloads, select chunk sizes using **reproducible measurements**, distinguish CPU, JDBC, transaction, I/O, and broker bottlenecks, manage thread safety, and verify correctness under retries and restarts. Examples target **Java 17+, Spring Batch 5.2.x, Spring Framework 6.x, PostgreSQL, and Micrometer**; distributed measurement sections also apply to partitioning and remote chunking. All numerical results in tables are explicitly marked as **hypothetical examples**, not actual benchmark runs.

## 1. What Is Chunk Size?

For a chunk-oriented step:

```java
new StepBuilder("loadInvoices", jobRepository)
        .<Invoice, InvoiceResult>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
```

`chunk(200, transactionManager)` configures the chunk completion policy by **number of items read** under standard count-based completion, along with the transaction boundary for that chunk. The high-level flow is:

```mermaid
flowchart LR
    R["ItemReader"] --> P["ItemProcessor"]
    P --> W["ItemWriter.write(Chunk)"]
    W --> T["Commit transaction"]
    T --> N["Next chunk"]
    N --> R
```

In a normal error-free flow:

1. The framework reads items until the chunk size is reached or EOF occurs.
2. The processor transforms or filters items (returning `null` filters an item out).
3. The writer receives **the post-processor results** as a single `Chunk`.
4. The transaction is committed if no errors occur.
5. Metadata/checkpoints are managed by Spring Batch infrastructure.

**Note:** `chunk(200)` **does not promise** `ItemWriter.write` always receives exactly 200 items. EOF can produce a smaller trailing chunk; processor filtering/skipping can leave fewer outputs than inputs; retry/skip can invoke writer callbacks multiple times per fault-tolerance policy. With a custom completion policy, chunk termination conditions may differ from pure item count.

## 2. Parameters Commonly Confused with Chunk Size

| Parameter | Direct Effect | Same as Chunk Size? |
| --- | --- | --- |
| `StepBuilder.chunk(B, txManager)` | Items/chunk under count completion policy; transaction boundary | **This is the primary benchmark variable** |
| JDBC `fetchSize` | Hint for rows the driver fetches per database round-trip | **No** |
| `JdbcPagingItemReader.pageSize` | Rows fetched per page query | **No** |
| `JdbcBatchItemWriter` + driver batching | How multiple SQL operations are sent | Related, but **not always 1:1** |
| Hibernate `hibernate.jdbc.batch_size` | Statement grouping at the ORM layer | **No** |
| Partition `gridSize` | Hint for number of partitions created by the partitioner | **No** |
| Executor pool size/concurrency | Number of chunks or partitions allowed in-flight | **No** |
| Broker consumer prefetch | Unacknowledged messages a consumer can receive | **No** |
| Retry limit / skip limit | Error-handling thresholds | **No** |

When benchmarking **chunk size alone**, hold `fetchSize`, `pageSize`, thread count, pool sizes, queue prefetch, partition plan, and transaction policy constant. Once a reasonable chunk region is identified, you can run a **multi-variable benchmark** to refine combinations.

## 3. Why Does Chunk Size Affect Performance?

Nominal chunk count for `N` input items and `B` items/chunk:

```text
C ≈ ceil(N / B)
```

This is an approximation for **flows without skips, retries, or filters that alter chunk boundaries**. In practice, `StepExecution.commitCount`, rollbacks, and writer invocation counts may differ from this simple division.

General single-worker time model:

```text
T_total(B) ≈ T_fixed_startup
           + N × T_per_item
           + ceil(N / B) × T_per_chunk_fixed
           + T_database_batch(B)
           + T_gc_and_memory(B)
           + T_lock_and_contention(B)
           + T_retry_and_recovery(B)
```

This model helps **form hypotheses**, not replace benchmarking:

- `B` too small: excessive commits/checkpoints, SQL round-trips, and per-transaction fixed overhead.
- `B` moderate: amortizes per-item overhead while keeping memory, lock duration, and rollback cost acceptable.
- `B` too large: bloated heap and writer buffers, long transactions, rising GC/locks, and a single failed chunk forces replaying/rolling back much more work.

If work is purely CPU-bound with almost zero per-chunk fixed overhead, changing `B` may barely move throughput. If the writer calls an external API **per individual item**, throughput may be capped by API quotas rather than database commit count.

## 4. Objective Function: What Are You Optimizing For?

The fastest configuration by total duration is not necessarily the best for production. Define a **multi-criteria objective**:

| Criterion | Meaning | Priority |
| --- | --- | --- |
| Committed items/s | Items accurately processed and committed per second | **Primary** |
| End-to-end job duration | From measurement start until step/job completes successfully | Primary |
| Chunk duration p50/p95/p99 | Per-chunk latency and tail behavior | Critical for timeouts/SLA |
| Commit/rollback counts | Transaction overhead and failure amplification | Important |
| CPU throttling and DB I/O | Resource bottlenecks | Diagnostic |
| Peak heap/cgroup memory | Headroom, OOM risk | Hard constraint |
| GC pauses and allocation rate | Impact on throughput/latency | Hard constraint |
| Lock wait/transaction duration | Impact on DB and co-located workloads | Hard constraint |
| Recovery time and duplicate effects | Restartability/correctness | **Mandatory** |
| Resource cost per 1M items | CPU-hours, DB I/O, network, worker replicas | Operational economics |

**Define throughput unambiguously:** divide **successfully written, reconciled business items** by the measurement interval. `readCount` does not equal `writeCount` when the processor filters or skips; request message count does not equal business commits. If one item produces multiple rows, define the appropriate business unit (invoice, account, row, byte).

## 5. Questions a Benchmark Should Answer

State hypotheses before running:

**H1 — Commit overhead:** increasing `B` from 10 to 200 lowers `commitCount` and raises committed throughput.

**H2 — DB saturation point:** beyond some `B`, database WAL/fsync/lock duration or driver batch behavior causes throughput to plateau.

**H3 — Memory/GC:** large `B` increases peak heap and p99 chunk duration, even if average throughput ticks upward.

**H4 — Recovery:** when a worker crashes after committing some chunks, large `B` may increase replay volume and prolong recovery.

**H5 — Concurrency:** a chunk size suitable for single-thread **may become unsuitable** at 8 threads or 20 partitions because memory and DB pressure multiply.

**H6 — Distributed transport:** remote chunking adds serialization/broker payload overhead; large `B` can hit message size caps and consumer prefetch limits.

A good benchmark must be **able to falsify** these hypotheses with metrics, rather than merely confirming an initial preference.

## 6. Experimental Design: Vary One Factor at a Time

Initial goal: isolate the effect of `chunk size`.

| Factor | How to Hold Constant in Single-Variable Benchmark |
| --- | --- |
| Input | Same immutable snapshot, same item count, same payload distribution |
| Business logic | Same processor, writer, and error handling |
| Source/target DB | Same schema, indexes, transaction isolation, and server configuration |
| JVM | Same Java version, heap/GC flags, and container CPU/memory limits |
| Worker count | Hold at 1 worker for baseline experiments |
| Thread/partition concurrency | Hold at 1 active step/chunk for baseline |
| JDBC/HTTP pools | Same max/min sizes and timeouts |
| Reader | Same fetchSize/pageSize/sort/WHERE |
| Broker | Omit for baseline; when testing remote, keep topology identical |
| Metrics/log level | Identical instrumentation to avoid overhead differences |
| Run timing | Avoid shifting external load; measure/separate warmup and steady-state |
| Retry/skip | Fixed policies and error-data ratio; baseline should avoid unintended failures |

**Do not simply raise `chunk` right after a previous job ran and left target rows behind.** First-time inserts, updates to existing rows, and `ON CONFLICT DO NOTHING` are completely different workloads. Clean/reset the target **outside the timed window** or use an isolated schema/partition with an equivalent initial state.

## 7. Choosing a Representative Workload

Do not generate 1 million identical tiny items if production has varied payload sizes:

- **Small item:** 1–4 KiB post-deserialization, lightweight transform, JDBC writer.
- **Medium item:** 10–100 KiB object graph, validation/formatting, several indexes.
- **Large item:** 100 KiB–1 MiB or compression/decompression, significant allocation and GC.
- **Mixed:** skewed distribution, with some large items or items requiring HTTP calls.
- **Failure-prone:** controlled rate of transient DB/HTTP errors to measure retries/rollbacks.

If production alternates between **CPU-heavy + I/O-heavy** steps, benchmark at least both workload classes; the "optimal chunk size" can differ between steps. Post-deserialization sizes must be **measured via profiler/sampling**, not guessed from CSV/JSON file sizes on disk.

### 7.1. Inputs Must Be Stable Across Restarts

For databases, prefer snapshots/identifying parameters and a **unique, stable** sort key. For files, lock the input checksum. If the writer marks `processed=true` while the reader paginates `WHERE processed=false` using offset paging, it can **skip rows** as the result set shrinks. That is a correctness bug, not chunk size tuning.

## 8. Building the Benchmark Matrix

An initial candidate list can scale geometrically:

```text
chunkSizes = [10, 25, 50, 100, 200, 500, 1000, 2000]
```

After the initial sweep, zoom in around the "knee" (where gains taper off), e.g., `[200, 350, 500, 750]`. **Do not benchmark blindly until OOM**. Set hard safety budgets for memory, transaction duration, lock waits, and broker message size. If items are very large, start at `[1, 5, 10, 25]` instead of 1000.

Each candidate should run **multiple times** after warmup in a **randomized/balanced order** to mitigate DB cache/JIT warming and time-of-day bias. For example, Round 1: `[500, 50, 200, 1000]`, Round 2: `[200, 1000, 500, 50]`, recording seeds and execution order.

## 9. Defining Timing Boundaries

Consistent definitions:

```text
T_setup:        prepare schema/input, outside timed window
T_warmup:       warm JVM, JIT/pools/caches; recorded but excluded from steady-state comparison
T_measured:     from just before step starts until step reaches terminal state,
                including flushing/acking required completion conditions
T_verify:       reconcile outputs; track separately if outside processing SLA
T_cleanup:      reset fixture, outside timed window
```

If the user SLA specifies **job duration from launch**, report **both cold end-to-end time** and **steady-state processing time**. Never measure only `ItemWriter.write` and treat it as total latency, because reader, processor, transaction commit, metadata updates, and broker replies all contribute.

Measurements should separate:

- **Step duration:** time from step start to step end.
- **Chunk latency:** one chunk cycle including read/process/write/commit via listener.
- **DB operation latency:** query/batch update duration at the database.
- **Per-item service time:** CPU or I/O time, if instrumented.

Never arbitrarily sum nested durations together.

## 10. Baseline Evaluation Formulas

With `N_valid` verified output items and `T_seconds` elapsed time:

```text
throughput_committed = N_valid / T_seconds
```

Comparing baseline `B0` and candidate `B1`:

```text
speedup(B1) = T(B0) / T(B1)
gain_percent = (throughput(B1) / throughput(B0) - 1) × 100%
```

When running `W` workers or `C` active chunks, parallel efficiency is:

```text
parallel_speedup = throughput(W) / throughput(1)
parallel_efficiency = parallel_speedup / W
```

Parallel efficiency is a diagnostic tool, **not the sole KPI**: 4 workers at 50% efficiency might still meet the SLA at reasonable cost. What matters is **accurately committed work per unit of resource/cost spent**.

### 10.1. Measure Distributions Instead of Averages Alone

With 2,000 chunks, retain the duration distribution to compute **median, p95, p99**, because a few huge trailing chunks can dictate end-to-end time. Percentiles require **adequate sample sizes** and clear statistical methodology. As chunk size grows, **chunk count drops**; a p99 computed over 10 chunks is nowhere near as meaningful as a p99 over 10,000 chunks.

## 11. Creating a Resettable Benchmark Dataset

Illustrative PostgreSQL schema in a **test database**—never run on production:

```sql
CREATE TABLE bench_invoice (
    invoice_id  BIGINT PRIMARY KEY,
    snapshot_id VARCHAR(64) NOT NULL,
    amount      NUMERIC(18, 2) NOT NULL
);

CREATE INDEX bench_invoice_snapshot_id_idx
    ON bench_invoice(snapshot_id, invoice_id);

CREATE TABLE bench_result (
    run_id             VARCHAR(64) NOT NULL,
    invoice_id         BIGINT NOT NULL,
    normalized_amount  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (run_id, invoice_id)
);

-- Example: 1,000,000 invoices pinned to the same snapshot.
INSERT INTO bench_invoice(invoice_id, snapshot_id, amount)
SELECT n, 'S42', (n % 10000)::numeric / 100
FROM generate_series(1, 1000000) AS g(n);

ANALYZE bench_invoice;
```

Before **each run**, generate a new `runId`, restore the target to an equivalent state, and verify data shape. You can `TRUNCATE bench_result` **outside the timed window** in an authorized test environment, or use a dedicated test schema per run to avoid table/index size growth over time.

```sql
-- Only in an isolated benchmark environment; stop all jobs targeting the table before resetting.
TRUNCATE TABLE bench_result;

-- After the job is COMPLETED, verify total unique business items.
SELECT COUNT(*) AS actual_rows,
       COUNT(DISTINCT invoice_id) AS distinct_ids
FROM bench_result
WHERE run_id = :runId;
```

**Note:** `TRUNCATE` is destructive; use it only on prepared test fixtures after verifying the exact database and schema. Row count alone does not prove values are right; also verify checksums, business key sets, and computed values against the snapshot.

### 11.1. Avoiding Benchmarking Cache Instead of Chunk Size

The first round may read pages from disk while later rounds benefit from DB/OS caches. Never drop kernel caches on a shared machine. Two valid options exist:

- Benchmark **warm cache**: run warmup first, then compare only steady state.
- Benchmark **cold/near-cold cache** in an isolated environment, resetting caches per an authorized runbook and explicitly documenting conditions.

Never mix warm-cache numbers for `chunk=500` with cold-cache numbers for `chunk=50` and conclude 500 is faster.

## 12. Configuring Step Chunk Size via Application Property

Spring Batch 5.x example, defaulting to **single-threaded** execution to isolate the variable:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ChunkBenchmarkStepConfig {

    @Bean
    Step benchmarkStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Invoice> reader,
            ItemProcessor<Invoice, InvoiceResult> processor,
            ItemWriter<InvoiceResult> writer,
            ChunkDurationListener chunkDurationListener,
            BenchmarkSummaryListener summaryListener,
            @Value("${bench.chunk-size:200}") int chunkSize) {

        if (chunkSize < 1) {
            throw new IllegalArgumentException("chunkSize must be positive");
        }

        return new StepBuilder("benchmarkStep", jobRepository)
                .<Invoice, InvoiceResult>chunk(chunkSize, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .listener(chunkDurationListener)
                .listener(summaryListener)
                .build();
    }
}
```

`Invoice`, `InvoiceResult`, and the two listeners are defined in the following sections. This is a **snippet for an application that already has Job/JobRepository, DataSource, Spring Boot, and Micrometer**, not a standalone program runnable by pasting alone.

Run a separate process/app invocation for each candidate to ensure `Step` is constructed with the exact `chunkSize`:

```bash
java -jar batch-benchmark.jar --bench.chunk-size=50
java -jar batch-benchmark.jar --bench.chunk-size=200
java -jar batch-benchmark.jar --bench.chunk-size=500
```

These commands **illustrate configuration passing only** and omit `JobParameters`, snapshot/fixture arguments, and real launch wiring; substitute your project's test workflow. Do not mutate a property on a running singleton `Step` expecting chunk size to change mid-flight. **Do not run all three commands concurrently** when your goal is a single-worker benchmark.

### 12.1. Why Not Put a For-Loop Inside ItemProcessor?

Writing `for (int i=0; i<1000; i++)` inside a processor does not replace `chunk(1000)`. The framework manages chunk state, writer invocation, transaction boundaries, and checkpoints. Grouping items manually inside a processor while leaving `chunk(10)` is an entirely different experiment.

## 13. Fixed Reader/Processor/Writer Example Across All Candidates

Simple data types for correctness verification:

```java
import java.math.BigDecimal;

public record Invoice(long invoiceId, BigDecimal amount) {}

public record InvoiceResult(
        String runId, long invoiceId, BigDecimal normalizedAmount) {}
```

JDBC cursor reader reading the source by snapshot; `fetchSize` is fixed at **1000** across all benchmark runs:

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<Invoice> invoiceReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcCursorItemReaderBuilder<Invoice>()
            .name("benchmarkInvoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT invoice_id, amount
                  FROM bench_invoice
                 WHERE snapshot_id = ?
                 ORDER BY invoice_id
                """)
            .preparedStatementSetter(ps -> ps.setString(1, snapshotId))
            .rowMapper((rs, rowNum) -> new Invoice(
                    rs.getLong("invoice_id"),
                    rs.getBigDecimal("amount")))
            .fetchSize(1000)
            .saveState(true)
            .build();
}
```

`JdbcCursorItemReader` is **stateful** by default and must not be shared across threads in a multi-threaded step. `@StepScope` binds the bean to one `StepExecution`; **it does not automatically make the reader thread-safe** if multiple threads read inside that same step. To benchmark multi-threaded execution, use a thread-safe reader strategy or partitioning with a dedicated reader per partition.

**Restart note:** cursor-based readers re-execute the query and restore position from state; the input must preserve ordering and a stable snapshot. `fetchSize` is a driver **hint**; PostgreSQL JDBC has specific requirements around autocommit and cursor fetching. Your benchmark must inspect actual JDBC behavior rather than assuming the driver fetches exactly 1,000 rows per network round-trip.

The processor produces deterministic output for a given item and `runId`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
ItemProcessor<Invoice, InvoiceResult> invoiceProcessor(
        @Value("#{jobParameters['runId']}") String runId) {

    BigDecimal factor = new BigDecimal("1.10");
    return invoice -> new InvoiceResult(
            runId,
            invoice.invoiceId(),
            invoice.amount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

The writer uses `JdbcBatchItemWriter`, keeping **the exact same SQL** across all runs:

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<InvoiceResult> benchmarkWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<InvoiceResult>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO bench_result(
                    run_id, invoice_id, normalized_amount)
                VALUES (:runId, :invoiceId, :normalizedAmount)
                ON CONFLICT (run_id, invoice_id)
                DO UPDATE
                    SET normalized_amount = EXCLUDED.normalized_amount
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runId", item.runId())
                            .addValue("invoiceId", item.invoiceId())
                            .addValue("normalizedAmount",
                                    item.normalizedAmount()))
            .build();
}
```

With this JDBC writer, ensure the `PlatformTransactionManager` on the step **manages the target database's connections/transactions**. If reader and writer hit separate systems, define rollback semantics explicitly; a successful `JobRepository` checkpoint is not automatically atomic with an external API or separate DB.

**What to hold constant across chunk sizes:** source SQL, sort key, processor arithmetic, target indexes, driver version, isolation level, writer SQL, and driver statement-batching/rewrite settings. Never enable a new index solely for `B=500`.

### 13.1. Why Is a Single Transaction Spanning Source and Target Not Mandatory?

Reading from an immutable source may require no source-side transaction updates, while the target writer commits per chunk. However, if the source database mutates mid-run and the reader restarts by item count, data can become inconsistent even though the target transaction rolls back cleanly. Production designs need an **input snapshot** or appropriate claim/streaming semantics; benchmarks should begin with a fixed input to isolate performance.

## 14. Instrumenting with ChunkListener and Micrometer

`ChunkListener` provides these callbacks:

- `beforeChunk(ChunkContext)`: called before chunk processing begins, within the transaction lifecycle.
- `afterChunk(ChunkContext)`: called when the chunk completes after a successful commit in the normal lifecycle.
- `afterChunkError(ChunkContext)`: callback when a chunk errors; not necessarily equivalent to a reconcilable business rollback.

Measuring `beforeChunk → afterChunk` captures the duration of **a successful chunk**, including read/process/write and the associated commit path. Do not label this metric **DB commit latency**: a chunk might spend 90% of its time inside `ItemProcessor`.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class ChunkDurationListener implements ChunkListener {

    private final Timer successfulChunkTimer;
    private final Counter chunkErrorCounter;
    private final ThreadLocal<Long> startedNs = new ThreadLocal<>();

    public ChunkDurationListener(MeterRegistry registry) {
        this.successfulChunkTimer = Timer.builder("bench.chunk.wall")
                .description("Elapsed time for successful chunks")
                .publishPercentileHistogram()
                .register(registry);

        this.chunkErrorCounter = Counter
                .builder("bench.chunk.error.callback")
                .register(registry);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        startedNs.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        Long start = startedNs.get();
        try {
            if (start != null) {
                successfulChunkTimer.record(
                        System.nanoTime() - start, TimeUnit.NANOSECONDS);
            }
        } finally {
            startedNs.remove();
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        chunkErrorCounter.increment();
        startedNs.remove();
    }
}
```

Here `ThreadLocal` stores only a timestamp **on the thread executing the chunk**, without counting items or retaining payloads. Clean it up in both callbacks to avoid stale state when worker pools reuse threads. This example assumes chunk before/after callbacks execute on the same thread; with custom task execution models, verify callback threading in an integration test.

**Metric semantics:**

- `bench.chunk.wall`: covers only chunks that complete successfully with paired start/end timestamps.
- `bench.chunk.error.callback`: error callback count, **not identical** to `StepExecution.rollbackCount` or business failure count.
- Histograms incur CPU/memory overhead; keep histogram configuration identical across candidates.
- If exporting to Prometheus, percentile/histogram queries require a compatible backend and sufficient samples; never use `runId`/`itemId` as metric tags.

## 15. Summarizing StepExecution at Step Completion

`StepExecution` exposes `readCount`, `writeCount`, `filterCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `commitCount`, and `rollbackCount`. Combine them with business reconciliation to understand why throughput shifted.

```java
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class BenchmarkSummaryListener implements StepExecutionListener {
    @Override
    public ExitStatus afterStep(StepExecution step) {
        System.out.printf(
                "step=%s status=%s read=%d write=%d filter=%d "
                        + "readSkip=%d processSkip=%d writeSkip=%d "
                        + "commit=%d rollback=%d%n",
                step.getStepName(),
                step.getStatus(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getFilterCount(),
                step.getReadSkipCount(),
                step.getProcessSkipCount(),
                step.getWriteSkipCount(),
                step.getCommitCount(),
                step.getRollbackCount());

        return step.getExitStatus();
    }
}
```

**Do not use `commitCount` alone to deduce actual DB transactions flushed:** metadata/framework operations run internal transactions (start/end/repository), retries, and implementation-specific steps. In error-free flows, `ceil(N/B)` is an approximation, not a strict invariant.

Never log one line **per item** during a benchmark, because logging I/O skews results and adds garbage. End-of-step summary logs or sampled metrics are sufficient.

## 16. What to Measure Across JVM, Process, and Database

| Layer | Metrics | If Abnormal Spike Occurs |
| --- | --- | --- |
| Spring Batch | read/write/filter/skip/commit/rollback, step duration | Detects retries, filtering, commit overhead |
| Micrometer timer | chunk p50/p95/p99, count and total time | Tail latency, chunk outliers |
| JVM heap | used/committed/max, allocation, GC pauses | Memory pressure / object retention |
| JVM threads | live/runnable/blocked, executor active/queue | Lock contention or oversubscription |
| Container CPU | CPU usage, quota, throttling | CPU-bound workload or throttled container |
| Container memory | `memory.current`, OOM events | Native/direct buffers + heap + cache |
| JDBC pool | active, idle, pending, acquisition latency | Exhausted pool or slow DB responses |
| PostgreSQL | transactions, WAL bytes/fsync, buffer hits, lock waits | DB bottleneck and transaction overhead |
| Network | bytes/packets, request rates, retransmits | Round-trip, writer, or broker bottleneck |
| Broker (if remote) | ready/unacked, redelivery, publish confirms, reply delay | Growing pending requests, slow consumers |

### 16.1. Non-Destructive Diagnostic Commands

```bash
# Running Java 17 JVM; requires attach permissions and matching JDK.
PID=12345
jcmd "$PID" VM.flags
jcmd "$PID" GC.heap_info
jcmd "$PID" Thread.print

# Container using cgroup v2 with matching mount/path:
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

These cgroup paths apply only if the process is mounted as shown; inspect `/proc/self/cgroup`, mount namespaces, and parent cgroups where applicable. Never rely on a `kubectl top` snapshot to estimate the peak memory of a worker that already got `OOMKilled` and restarted.

### 16.2. PostgreSQL: Observe Without Disrupting Inter-Run Benchmarks

```sql
SELECT datname, xact_commit, xact_rollback,
       blks_read, blks_hit, deadlocks
FROM pg_stat_database
WHERE datname = current_database();

SELECT pid, state, wait_event_type, wait_event, query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

Counters like `xact_commit` are **database-wide**, include other workloads, and can be reset; measure **deltas within the exact run window** on an isolated test DB. PostgreSQL also offers `pg_stat_wal` and `pg_stat_statements` when extensions, privileges, and versions support them; use them to separate transaction, I/O, and SQL costs. Never treat a single `EXPLAIN ANALYZE` of one query as fully representative of an end-to-end batch job. `EXPLAIN ANALYZE` on DML statements **actually executes writes**: run it only in test environments when you understand the side effects.

## 17. Warmup, Repetitions, and Randomized Order

First-run and subsequent-run times can differ due to:

- JIT compilation and class loading.
- JVM heap expansion, GC ergonomics, and thread pool warmup.
- DB shared buffers and OS page cache.
- Connection pool warmup, DNS/TLS handshakes.
- PostgreSQL checkpoints, autovacuum, and WAL pressure.
- External load from other processes on the host.

Recommended procedure:

1. **Record versions/commits and environment:** Java/driver/PostgreSQL versions, CPU/memory limits, hardware, and input snapshot.
2. **Prepare the fixture:** reset the target to the exact same state before each candidate; verify input count and checksum.
3. **Warmup on representative workload:** exclude warmup measurements from steady-state comparisons, while keeping them for diagnostics.
4. **Run at least 3–5 measurement runs/candidate** (or more if noisy) under identical source conditions.
5. **Rotate candidate order:** seeded randomization or crossover ordering to reduce time-drift bias.
6. **Persist raw metrics**, not only a single best number.
7. **Compare medians and variance**, rather than choosing a chunk size from one unusually fast run.

If a job is too long to run 5 times on 100% of the data, select a **representative fixed-size subset** with matching data skew and size distribution, then validate finalists on the full dataset. Comparing candidates across **different** subsets invalidates fairness.

### 17.1. Round-Based Benchmark Schedule

```text
Round 0: warmup (excluded from comparison)
Round 1: B=500 -> B=50 -> B=200 -> B=1000
Round 2: B=200 -> B=1000 -> B=500 -> B=50
Round 3: B=50  -> B=200 -> B=1000 -> B=500
Round 4: B=1000-> B=500 -> B=50 -> B=200

Each run:
  reset fixture -> verify input -> launch new JobInstance
  -> collect metrics -> verify COMPLETED + business output
  -> store raw report -> cleanup
```

This is an illustrative schedule, not executed benchmark results. Never run candidates concurrently on the same benchmark DB when the goal is isolating a **single variable's** effect.

## 18. Designing the Log/Result Schema

Record enough metadata per run to reproduce it:

```text
run_id,git_sha,jdk,db_version,input_snapshot,
chunk_size,fetch_size,worker_count,active_partitions,threads,
container_cpu_limit,container_memory_limit,
elapsed_seconds,read_count,write_count,filter_count,
read_skip_count,process_skip_count,write_skip_count,
commit_count,rollback_count,verified_business_count,
throughput_committed_per_second,
chunk_p50_ms,chunk_p95_ms,chunk_p99_ms,
heap_peak_mib,cgroup_memory_peak_mib,gc_pause_seconds,
cpu_throttled_period_ratio,db_lock_wait_p95_ms,
status,correctness_pass,notes
```

If a metric cannot be collected, log **N/A** with an explanation—never fabricate values. `status=COMPLETED` is insufficient if `verified_business_count` is wrong. Failed runs or runs missing output must be marked **INVALID/FAILED**, never treating a short runtime caused by under-reading data as a win.

### 18.1. Do Not Confuse Chunk p99 with Job p99

One run with thousands of chunks yields a full **chunk duration** distribution; five runs yield only five **job duration** samples. Never take the p99 of 5 job durations and treat it as statistically reliable like a p99 over hundreds of runs. When selecting a configuration against an SLA, inspect the tail of **both chunks and entire jobs**, and state sample counts explicitly.

## 19. Illustrative Results Table for 1 Million Items

**The data below is purely hypothetical for analysis practice**, not actual project measurements. Assume 1 worker, 1 thread, PostgreSQL writer, no filters/skips/retries, and identically reset test data before each run:

| Chunk size | Elapsed (s) | Throughput (items/s) | Nominal Chunks | Chunk p95 (ms) | Peak Heap (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 420 | 2,381 | 40,000 | 20 | 380 |
| 50 | 300 | 3,333 | 20,000 | 26 | 420 |
| 100 | 220 | 4,545 | 10,000 | 39 | 460 |
| 200 | 180 | 5,556 | 5,000 | 68 | 560 |
| 500 | 160 | 6,250 | 2,000 | 164 | 740 |
| 1,000 | 169 | 5,917 | 1,000 | 355 | 1,050 |
| 2,000 | 205 | 4,878 | 500 | 770 | 1,600 |

Example calculations:

```text
N = 1,000,000 items
B=50:  N / 300 s ≈ 3,333 items/s
B=200: N / 180 s ≈ 5,556 items/s
B=500: N / 160 s = 6,250 items/s

Speedup B=500 vs B=50 = 300 / 160 = 1.875x
Throughput gain B=200 -> B=500 ≈ 12.5%
Increasing chunk 500 -> 1000: duration 160 -> 169 s (slower)
```

**Hypothetical interpretation:** from 25 to 200, gains likely come from fewer commits and round-trips. From 200 to 500, throughput rises further while memory and chunk p95 climb; from 1,000 upward, signs point to oversized batches, lock contention, driver behavior, or GC—**requiring metrics to confirm**, rather than guessing causes from the table alone.

### 19.1. Choose 200 or 500?

If minimizing elapsed time alone in this example, `B=500` is fastest. But under these constraints:

```text
chunk_p95 <= 100ms
peak_heap <= 700MiB
step_status == COMPLETED
business_correctness == PASS
```

Then `B=500` violates the first two constraints; **`B=200`** is the sounder choice in this table. Conversely, with ample headroom, no p95 cap, and passing restart tests, `B=500` may fit. **Never optimize on a single KPI alone.**

## 20. Finding the "Knee Point" Instead of Maximizing Chunk Size

A `throughput vs chunk size` curve typically rises sharply, plateaus, and eventually turns downward. Within a single benchmark:

```mermaid
flowchart LR
    S["Small B: high commit overhead"] --> K["Knee: diminishing returns"]
    K --> L["Large B: higher heap/locks/rollback risk"]
```

The knee point is where increasing `B` further **no longer yields meaningful throughput gains** relative to added cost and risk. There is no universal rule like "every batch has knee=500"; its location depends on:

- Fixed cost per transaction/commit.
- SQL batching, indexes, and WAL behavior.
- Payload size and Java object retention.
- Reader fetch/page size and network latency.
- CPU quota, GC, JDBC pool, and downstream limits.
- Number of concurrent chunks/partitions/remote workers.
- Retry rate, error distribution, and rollback/recovery SLAs.

In noisy benchmarks, probe around the knee with a finer grid and repeated runs. If the difference between `B=350` and `B=500` is smaller than inter-run variance, treat them as **statistically equivalent under current evidence** and favor the configuration with better headroom and recovery behavior.

## 21. Estimating Peak Memory by Chunk Size × Concurrency

A working memory estimation model:

```text
M_chunk ≈ B × M_item_decoded × copy_factor

M_peak ≈ M_base_JVM
       + active_chunks × M_chunk
       + reader_writer_buffers
       + in_flight_messages
       + GC/native/headroom
```

`copy_factor` is a placeholder multiplier accounting for inputs, processed outputs, serialization/copy buffers, and intermediate arrays; it is **not a Spring Batch constant**. Measure actual allocation and heap under workload.

For example, with an average item object graph of `96 KiB`, `B=500`, `8 active chunks`, and a copy factor of `2.5`:

```text
500 × 8 × 96 KiB × 2.5
= 960,000 KiB
≈ 937.5 MiB for in-flight payloads alone
```

With `B=200` under the same assumptions: roughly **375 MiB**. If the container has only 2 GiB of memory, changing `B` and concurrency can determine OOM risk even when the single-thread baseline runs fast.

**Do not equate `M_peak` with Java heap limits alone:** direct buffers, metaspace, thread stacks, network/TLS, and cgroup file caches also consume memory. With remote chunking, broker prefetch and request serialization can multiply retained copies further.

### 21.1. Why "Spare CPU" Does Not Mean You Can Keep Growing Chunk Size

A job may be waiting on DB I/O or GC; low CPU utilization does not imply spare heap. If raising `B` causes `memory.current` or p99 GC pauses to climb sharply, reduce `B`, lower concurrency, or optimize streaming/serialization before adding CPU.

## 22. Transactions, Rollbacks, and Retry Amplification

Chunk size governs **how much logical work sits inside one transaction** in standard chunk processing. When a writer throws an exception or the DB hits a deadlock:

- DB changes within that transaction may roll back.
- The framework may re-read/re-process/re-write items according to retry/skip policies.
- A large chunk can take substantial time and resources to replay.
- Lock duration, WAL/temp usage, and transaction footprint increase.
- **External API/file side effects do not automatically roll back** just because the DB transaction rolls back.

For example, with `B=2000` and a failure on the last item of a chunk: depending on configuration and exception type, a large batch of work may need reprocessing. With `B=100`, the rollback unit is smaller, though commit overhead is higher. You cannot assert every failure re-reads **exactly B items**; Spring Batch fault-tolerant steps involve retry/skip buffering and more nuanced stateful restarts.

### 22.1. Even Small Error Rates Have Major Impact

Suppose each item has an independent transient failure probability `p` (a simplified model); the probability that **at least one item fails in a chunk of B items** is:

```text
P(chunk has >=1 transient error) = 1 - (1 - p)^B

p=0.001 (0.1% per item)
B=100  -> roughly 9.5% of chunks hit at least 1 error
B=1000 -> roughly 63.2% of chunks hit at least 1 error
```

This is a **probabilistic model**, not an exact prediction of Spring Batch rollback counts: failures may be correlated or independent, succeed on retry, be skipped, or occur at the chunk-level writer. The formula illustrates why large chunks degrade failure locality when inputs or dependencies are error-prone.

### 22.2. Designing a Dedicated Recovery Benchmark

Measure additionally:

```text
T_to_failure      = time from run start to controlled failure
T_recovery_start  = time from detecting worker/step failure to valid restart
T_resume          = time to process remaining work
Replay_items      = logical items reprocessed
Duplicate_effects = duplicate business side effects committed
```

**Do not rely on `commitCount` alone** to infer what was committed externally. Reconcile business IDs and idempotency keys, especially for HTTP POST, remote chunking, or file writers.

## 23. Failure Injection: Benchmarks Need a Fault Phase

Throughput benchmarks when everything is healthy tell only **half** the story. For large-scale restartable batch jobs, you must also test mid-chunk failures and manager/worker disconnects.

| Scenario in Isolated Lab | What to Observe | Pass Criteria |
| --- | --- | --- |
| Throw transient exception in writer before commit | Rollback count, retry cost | Bounded retries, zero lost items |
| Failure on the last item of a large chunk | Logical items reprocessed | Recovery within budget, no duplicate writes |
| Worker crash after commit but before reply | Broker redelivery, business output | Idempotent replay |
| Manager restart with chunks still pending | Reader checkpoint, reply correlation | No omitted or duplicated output |
| DB deadlock under high concurrency | DB lock waits, retries/skips | No retry storm |
| CPU throttling | p99 chunk duration, timeouts | No false failovers |
| Memory pressure, GC, or OOM test | Peak heap/cgroup memory, restarts | Candidate stays within budget |
| HTTP 429/503 burst | Backoff, rate limit, pool pending | Transactions not held open excessively |
| Valid `JobExecution` stop/restart | `ExecutionContext`, business counts | Only remaining work executes |
| Input containing huge/outlier items | p99 chunk duration and peak memory | Headroom still holds |

Fault-inducing tests must run in an **isolated lab**; never kill production databases or workers. Record results **per B**, since the fastest happy-path candidate can have the worst recovery time.

### 23.1. Transaction and Side-Effect Correctness

When the DB writer and Spring Batch checkpoints share an appropriate transaction manager, restart recovers state more consistently. If a processor sends payments/emails or writes external files outside the DB, transaction rollback **does not undo those side effects**. Use business idempotency keys, outboxes, or reconciliation rather than assuming a smaller `B` prevents all duplicates.

## 24. Benchmarking Multi-Threaded Steps After the Single-Thread Baseline

In Spring Batch 5.x, you can attach a `TaskExecutor` to a step so multiple chunks run on separate threads within the same `StepExecution`. This **changes another major variable**: from sequential to concurrent.

```mermaid
flowchart TD
    S["StepExecution + TaskExecutor"] --> C1["Chunk 1 / thread A"]
    S --> C2["Chunk 2 / thread B"]
    S --> C3["Chunk 3 / thread C"]
    C1 --> D["DB / HTTP pools"]
    C2 --> D
    C3 --> D
    D --> M["Commit throughput + memory + lock waits"]
```

Example wiring once **reader/writer are proven thread-safe**:

```java
return new StepBuilder("threadedBenchmarkStep", jobRepository)
        .<Invoice, InvoiceResult>chunk(chunkSize, transactionManager)
        .reader(threadSafeReader)
        .processor(threadSafeProcessor)
        .writer(threadSafeWriter)
        .taskExecutor(batchTaskExecutor)
        .build();
```

This snippet illustrates only the executor difference. **Do not use the stateful `JdbcCursorItemReader` from Section 13 as `threadSafeReader` without an explicit thread-safe reading design**. `@StepScope` scopes a bean per `StepExecution`; it does not create separate instances per chunk thread. For stateful readers, partitioning with one reader per partition or a dedicated thread-safe reader design is usually cleaner.

### 24.1. Chunk Size × Active Chunks = In-Flight Working Set

If `chunkSize=500` and the executor truly allows up to 8 active chunks, item-graph memory can rise roughly eightfold compared to one chunk, before counting outputs and buffers. Actual active chunks also depend on queue depth, repeat operations, and step infrastructure—not necessarily `maxPoolSize` alone.

In Spring Batch 5.x, `throttleLimit` on multi-threaded steps is deprecated; if you need concurrency throttling beyond defaults, check the `RepeatOperations` and executor/step contracts for your version. Never configure an unbounded-queue `TaskExecutor` without monitoring `active/queued/rejected` metrics.

### 24.2. Thread Safety and Output Ordering

Multi-threaded steps can process chunks out of input order; processors, writers, listeners, and mutable caches must be thread-safe. If the writer updates **order totals** or multiple items update the same DB row, higher concurrency can trigger race conditions or lock waits even when chunk size stays fixed.

Multi-threaded benchmarks must verify **business output** and atomicity, never relying on summed `writeCount` alone.

## 25. Benchmarking Local and Remote Partitioning

In a partitioned step, each `StepExecution` owns its own context, reader, and writer. Raising `gridSize` does not automatically raise active worker count: true concurrency depends on `PartitionHandler`, executor threads, or consumer count.

| Variable | Example Test Levels | Keep Fixed During Chunk Benchmark |
| --- | --- | --- |
| Partition count | 4 / 8 / 16 / 32 | Keep one partition plan per B comparison |
| Active partitions/worker | 1 / 2 / 4 | Keep constant in single-variable chunk round |
| Worker JVMs | 1 / 2 / 4 / 8 | Keep constant before tuning W |
| Chunk size per worker | 50 / 200 / 500 | **Primary variable** |
| Worker JDBC/HTTP pools | Bounded | Do not scale resources unconditionally |

**Example:** 16 partitions, 4 JVMs, each JVM handling at most 2 partitions ⇒ **nominal peak of 8 active partitions**. If partitions are balanced, work may complete in two waves; skew, worker startup, and retries change reality. Use **actual observed peak concurrency** from metrics rather than `gridSize`.

### 25.1. Partition Skew and Tail Latency

PK-range partitions can differ drastically in row count and transform cost. One heavy partition running 20 minutes while 15 others finish in 2 minutes drags out end-to-end job time despite high early throughput. **Chunk size alone cannot fix skew**. Measure per-partition duration and read/write counts, then adjust the partition plan for new runs or design controlled adaptive work units.

### 25.2. Restarting with Partition Checkpoints

Partitioned job benchmarks must test restarting **the exact same `JobInstance` with stable identifying parameters**, keeping partition names, bounds, and snapshots unchanged. Never alter `gridSize` or partition ranges between failure and restart just to watch throughput shift; that mixes restart behavior with data changes.

## 26. Remote Chunking: Chunk Size Is Also Payload Size

Remote chunking introduces transport costs:

```mermaid
sequenceDiagram
    participant M as Manager reader
    participant Q as Broker
    participant W as Worker processor/writer
    participant DB as Database
    M->>Q: ChunkRequest B items
    Q->>W: Serialize/deserialize + deliver
    W->>DB: Batch write/transaction
    DB-->>W: Commit result
    W->>Q: ChunkResponse
    Q->>M: Correlated response
```

With an average serialized payload of 16 KiB/item:

```text
B=200  -> roughly 3.125 MiB request payload (excluding headers/encoding)
B=2000 -> roughly 31.25 MiB request payload
```

Broker message size limits, JVM heap, consumer memory, network transfer, serializer/copy buffers, response timeouts, and retries all come into play. Chunk 2000 may cut broker request count, yet make **each message huge**, risking OOM or hitting broker size caps.

### 26.1. Payload Copies and Prefetch

If consumer prefetch=8 and each message is 31.25 MiB, **nominal unacknowledged payloads** can reach 250 MiB along the worker/broker path—before decoded object graphs, outputs, and intermediate copies. Never assume the broker always fills prefetch or the app holds strictly 8 payloads in heap; measure empirically.

### 26.2. Do Not Equate ChunkResponse with Business Commit

A broker can redeliver a request if a worker commits to the DB and loses connectivity before ACKing/replying. A manager can restart and re-send items from its checkpoint. Therefore, benchmarking `B` in remote chunking requires:

- Verifying ACK/reply correlation and timeouts against p99 duration.
- Making worker writers **idempotent** on business operation keys.
- Collecting request counts, duplicates/redeliveries, pending replies, bytes, and response latency.
- Reconciling output after restart rather than treating reply count as the result unit.

**Shrinking chunk size alone** cannot guarantee exactly-once side effects if the protocol or business operation is non-idempotent.

## 27. Two-Dimensional Matrix: Chunk Size and Concurrency

After single-variable baseline benchmarking, test `B × W` on a fixed workload, for example:

| B / Active Workers | 1 | 2 | 4 | 8 |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 4.5k | 8.2k | 10.7k | 10.9k |
| 200 | 5.5k | 9.5k | 12.0k | 11.8k |
| 500 | 6.2k | 10.0k | 11.5k | 10.2k |

**All values are hypothetical examples in cluster-wide committed items/s**, not real measurements. Suppose at 8 workers the database hits saturation/lock contention: adding workers fails to raise throughput; `B=500` even drops to 10.2k items/s due to long transactions and memory/lock pressure.

This pattern suggests:

- Optimal `B` at 1 worker may not stay optimal at 4–8 workers.
- Scaling efficiency drops when DB or HTTP quotas become the bottleneck.
- Measure per-worker CPU/memory as well as aggregate downstream load.
- Never copy the same `maxPoolSize` across workers and scale replicas without checking the DB server's `max_connections`.

### 27.1. Choosing on the Pareto Frontier

Compare three dimensions: **throughput**, **memory/lock cost**, and **recovery correctness**. `B=200, W=4` can beat `B=500, W=8` if throughput is 12k vs. 10.2k while using fewer workers and meeting the SLA. Never optimize `B` in isolation once concurrency changes.

## 28. Database Batching: Fewer Commits ≠ Fewer SQL Operations

A common misconception: "chunk 500 means the writer hits the database once." Not necessarily:

- `ItemWriter.write(Chunk)` may call JDBC batch APIs, yet the driver may still emit multiple frames/statements.
- `JdbcBatchItemWriter` typically uses JDBC batch updates; actual efficiency depends on the driver, SQL syntax, indexes, and server.
- PostgreSQL JDBC offers optimizations like `reWriteBatchedInserts` for certain insert paths, but behavior depends on version and SQL shape; do not assume it applies to `INSERT ... ON CONFLICT` or every statement.
- A chunk of 500 may still hold a DB transaction open across **500 reads/processes** before write/commit.
- `fetchSize=1000` differs from `chunkSize=500`: the driver may fetch rows in batches while the framework forms two chunks.
- Setting `pageSize` equal to chunk size is just one separate experiment to try, not a correctness rule.

**Measure the DB side:** SQL duration, WAL bytes, transaction commit/fsync behavior, locks, buffer hits, and pool wait. If throughput flattens beyond `B=200` with spare CPU/GC while DB WAL is near saturation, raising `B` further will not fix the root cause.

### 28.1. Transaction Duration and Lock Scope

Oversized chunks hold row locks longer. On steps updating balances or accounts, prolonged locks stall other jobs, causing timeouts or deadlocks. Benchmark both **standalone load and mixed load** alongside realistic DB activity, while keeping the two result sets separate to understand the impact.

## 29. API-Bound Processors: Larger Chunks Do Not Reduce HTTP Calls

Suppose each `ItemProcessor` issues an individual HTTP REST call per item. Raising `B` from 100 to 1000 still makes **1000 HTTP calls inside one chunk**. If the app keeps a DB transaction open across those network calls, a larger `B` lengthens the transaction, increasing lock/connection retention and retry exposure.

If an upstream service provides a batch endpoint accepting 100 items/request, adopting it is an **I/O batching algorithm change**, not just tuning Spring Batch chunk size. Benchmark it separately:

```text
Experiment A: Spring chunk B, per-item HTTP calls
Experiment B: Spring chunk B, API batching S requests
Experiment C: Matrix varying both B and S
```

Do not present Experiment B results as proof that "raising chunk size alone is enough." For HTTP 429/503 responses, measure retry/backoff, rate quotas, circuit breakers, pooled connections, and how side effects interact with idempotency.

## 30. What an Automated Benchmark Harness Needs

A good test harness does more than invoke `JobLauncher` in a loop; it enforces **identical starting conditions**, collects metrics, and reconciles outputs. Recommended flow:

```mermaid
flowchart TD
    A["Lock git SHA, JDK, DB, environment"] --> B["Create immutable input snapshot"]
    B --> C["Warmup & verify metrics pipeline"]
    C --> D["Pick B in randomized order"]
    D --> E["Reset isolated target outside timed window"]
    E --> F["Launch new JobInstance with unique runId"]
    F --> G["Measure chunk, step, JVM, DB, broker"]
    G --> H{"Status + correctness PASS?"}
    H -- "No" --> X["Mark INVALID / save evidence"]
    H -- "Yes" --> I["Store raw metrics and environment"]
    I --> J{"More runs?"}
    J -- "Yes" --> D
    J -- "No" --> K["Compute medians/variance, pick Pareto candidates"]
    X --> J
    K --> L["Failure-injection + full-size validation"]
```

### 30.1. Job Parameters Must Distinguish Runs

Keep `snapshotId=S42` fixed (identifying snapshot) and assign a unique `runId` per measurement. When `runId` is an identifying parameter, every benchmark run creates a **new JobInstance**. That suits **measuring fresh runs**, but not testing **restart of a failed JobInstance**: in restart tests, reuse the exact identifying parameters instead of minting a new `runId`.

For example:

```text
Baseline run:   snapshotId=S42, runId=B50-R1,  chunkSize=50
Candidate run:  snapshotId=S42, runId=B200-R1, chunkSize=200
Recovery test:  restart the exact failed JobExecution of B200-R1
```

If code reads chunk size from a property outside job parameters, log **which `B` was used** in run metadata; when restarting the same `JobInstance`, never silently alter `B` without testing checkpoint and output semantics. Non-identifying `JobParameters` can carry config metadata, provided logical values remain consistent between launch and restart.

### 30.2. Test Harness Pseudo-Code

```text
environment = freeze_runtime_and_input_snapshot()
warmup(environment)

for round in measurement_rounds:
    order = balanced_random_order(chunk_size_candidates, seed=round.seed)
    for B in order:
        reset_target_fixture_outside_timed_window()
        assert_source_snapshot_and_expected_count()

        runId = make_unique_benchmark_run_id(B, round)
        start_timing()
        job = launch_new_job_instance(snapshotId, runId, chunkSize=B)
        wait_until_final_job_state(job)
        stop_timing()

        correctness = reconcile_business_results(snapshotId, runId)
        collect_jvm_db_broker_metrics_and_step_execution(job)
        persist_report_even_if_failed()

summary = compare_medians_tail_latency_headroom_and_recovery()
select_candidates_meeting_all_acceptance_criteria(summary)
```

This is **pseudo-code**, not a Python/Gradle script or built-in Spring Batch feature. Real harnesses need harness timeouts, interrupt cleanup, snapshot logs, persisted random seeds, and hard stops if fixture reset fails.

## 31. Diagnosing Why Larger B Slows the Job Down

| Observation | Priority Hypothesis | Verification / Falsification Metric |
| --- | --- | --- |
| Commit count drops, elapsed barely changes | CPU/item dominates; commit overhead is minor | CPU profiling, writer time, DB txn latency |
| Chunk p99 spikes, heap/GC climbs | B too large or item graph too heavy | Heap peak, allocation/GC logs, object sizes |
| DB lock waits/deadlocks increase | Long transactions and worker contention | `pg_stat_activity`/locks, DB transaction duration |
| JDBC pool pending count climbs | Concurrency × connection hold time too high | Hikari active/pending, chunk duration |
| HTTP 429/503 responses rise | Upstream rate quota, burst amplification | API latency, retry/backoff, request rate |
| Reader slow, writer underutilized | Fetch/page/source I/O bottleneck | Read latency, fetchSize, source DB query |
| Broker unacked and payload bytes climb | Large remote chunk requests / high prefetch | Message bytes, prefetch, consumer memory |
| Container CPU near limit/throttling | More work threads than CPU budget | `cpu.stat`, CPU usage, GC CPU |
| Job duration drops yet rows are missing | Correctness/skip bug, not a speedup | Input/output set diff, filter/skip counters |
| Worker `OOMKilled` at high B | Heap/native + active chunks exceed budget | `memory.current/events`, GC, direct buffers |
| Duplicates appear after restart | Weak idempotency/ACK/transaction boundary | Operation keys, broker redelivery, checkpoints |

**Never look only at `T_total` and guess the cause.** The same throughput plateau can stem from DB WAL, HTTP quotas, or reader speed. Inspect metrics from the exact stage causing the wait.

### 31.1. Distinguishing "Read Bottleneck" from "Write Bottleneck"

If the reader consumes 80% of step time, increasing chunk size to cut commits may barely help. If `JdbcBatchItemWriter` consumes 80% and the DB has high fixed per-transaction cost, larger chunks can yield big gains until hitting WAL/index/lock limits.

For remote chunking, factor **serialize + broker + reply** into both sides during analysis; larger chunks send fewer network messages but may lengthen response p99.

## 32. Rule-Based Chunk Size Selection

Select candidates **constraints first, optimization second**:

```text
Eligible(B) =
    business_output_correct(B)
    AND restart_failure_injection_pass(B)
    AND peak_memory(B) < approved_limit_with_headroom
    AND chunk_p99(B) <= latency_budget
    AND DB_lock_wait(B) <= service_budget
    AND broker_payload(B) <= transport_budget_if_remote
    AND downstream_rate_limits_respected(B)
```

Among `Eligible` candidates, pick the `B` with strong **committed throughput/cost**, low variance, and clear headroom against constraints. If two candidates differ by less than benchmark noise, prefer the **smaller/lower-risk chunk** rather than claiming the larger `B` is optimal.

### 32.1. Sample Acceptance Checklist (Not Fixed Standards)

| Condition | Example Internal Criterion | How to Verify |
| --- | --- | --- |
| Throughput | ≥ SLA target, with margin | Reconciled committed items/s |
| Memory | Peak ≤ approved budget | Cgroup + JVM peak |
| Chunk p99 | Within timeout/lock budget | Timer histogram |
| DB pool | No sustained pending queue | Pool metrics |
| Retries | Bounded, no storm | Rollback/retry/skip counters |
| Restart | Restart same JobInstance, zero loss/duplication | Failure injection |
| Repeatability | Low variance across rounds | Median/IQR, raw run logs |
| Cost | No wasteful CPU/DB/network/worker inflation | Cost/resource per million items |

Never copy thresholds blindly from one system to another with different payloads, SLAs, and infrastructure.

## 33. Rolling Out the Chosen Chunk Size to Production

Lab benchmarks do not replace monitored rollouts. Recommended sequence:

1. **Pin config version** with git SHA, Step name, `B`, worker count, transaction policy, and driver.
2. **Canary on a safe workload**—never run two versions concurrently over the same business snapshot without idempotency/ownership isolation.
3. **Compare against production baseline:** committed throughput, step duration, GC, DB locks, CPU/memory, timeouts, recovery events.
4. **Define rollback triggers:** lost memory headroom, DB lock waits breaching SLA, retry saturation, output mismatch.
5. **Check running jobs:** never change `B` mid-flight unless dynamic config is explicitly designed; avoid accidentally altering identifying parameters.
6. **Update the runbook:** alert thresholds, restart behavior, fallback candidate, and correctness checks.

If raising `B` extends a chunk from 5 seconds to 90 seconds, review **connection/read timeouts, broker delivery ACK timeouts, load balancers, and graceful shutdown budgets** accordingly—yet never raise all timeouts blindly just to mask a bottleneck.

## 34. Complete Runbook for a Benchmark Cycle

### Step 1 — Confirm the Question

For example: "For 1 million `S42` invoices, one worker JVM, and one `JdbcBatchItemWriter`, which `B` finishes fastest while keeping `peak heap < 750MiB` and `chunk p95 < 200ms`?" Without clear thresholds and questions, benchmarks easily devolve into arbitrary parameter tweaking.

### Step 2 — Lock Workload and Environment

Record input checksum, item count, data skew, DB schema/indexes, isolation, JVM/driver versions, CPU/memory quotas, pool settings, and code SHA. Block competing lab workloads if allowed, without interfering with shared servers.

### Step 3 — Design Measurements

Choose candidates and repeat counts; define elapsed time, committed item count, percentile sample sizes, correctness queries, instrumentation, and failure injection. Ensure metrics flush continuously even if a worker crashes.

### Step 4 — Safely Reset the Fixture

Verify the **exact test DB/schema** and confirm no active jobs touch the target. Reset via standard procedures outside the timed window. Mint a new `runId` while keeping `snapshotId`; dedicated restart tests reuse the same identity.

### Step 5 — Execute, Collect Metrics, Verify Output

After each run, capture raw `StepExecution` counters and JVM/DB metrics—never just total duration. On `FAILED`, `STOPPED`, missing items, or duplicate side effects: mark **INVALID** and capture root cause. Never treat a fast failed run as optimal.

### Step 6 — Analyze Statistics and Pick Finalists

Compare median throughput/elapsed time, tail latency, memory/CPU, DB locks, and variance. Once a knee appears, narrow the `B` grid and re-test on the same workload.

### Step 7 — Recovery Drills and Multi-Worker Validation

On the top 2–3 finalists, test killing a worker, DB timeouts, manager restarts, redelivery, and outlier inputs; then re-benchmark with production concurrency and partitioning plans.

### Step 8 — Report the Decision

State the chosen `B` **and why**, rejected candidates, trade-offs, worker/DB cost, alert thresholds, and rollback criteria. Attach raw runs and reproduction steps rather than a single polished chart.

## 35. Common Pitfalls When Benchmarking Chunk Size

| Pitfall | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "Bigger chunk size is always faster" | Memory/GC, locks, and rollback costs grow | Find the knee point from measurements |
| "`chunk(1000)` means writer always gets 1000 rows" | EOF, filters, skips/retries, completion policies | Check `readCount/writeCount` and callbacks |
| "`chunkSize = fetchSize = pageSize` is required" | Different layers | Hold other knobs constant, test separately |
| "One run per B is enough" | JIT/cache/load noise | Warmup, repeats, randomized order |
| "Later run inserted faster so B is better" | Target table/index/cache state changed | Reset fixture or use equivalent test schema |
| "Using `readCount` as business throughput" | Items may be filtered, skipped, rolled back, or lost | Reconcile committed business keys |
| "Fastest failed run still counts" | Under-reading data can finish faster | Disqualify invalid runs, validate output |
| "Measuring only `ItemWriter.write` is enough" | Misses read/process/commit/repository overhead | Measure step + chunk + DB |
| "`commitCount = ceil(N/B)` always holds" | Retries/skips, EOF, framework transactions | Inspect actual `StepExecution` + DB transactions |
| "Single-thread optimal B fits 16 workers" | Memory/DB contention scales with concurrency | Benchmark `B × workers` matrix |
| "`@StepScope` makes a reader thread-safe" | Scoped per `StepExecution`, not per chunk thread | Separate partition readers or thread-safe reader |
| "Raising B automatically cuts HTTP requests" | Processor may issue HTTP calls per item | Benchmark API batching independently |
| "Huge remote chunk requests are always better" | Broker message size, serialization, and prefetch | Measure bytes/in-flight/GC/reply p99 |
| "Healthy GC means container memory is safe" | Direct/native/cache live outside heap | Check both JVM and cgroup metrics |
| "Same `JobParameters` for every fresh benchmark run" | A `COMPLETED` `JobInstance` won't re-run | New identifying `runId` for fresh runs |
| "Minting a new `runId` to test restart" | Starts a new `JobInstance` instead of restarting | Restart the exact failed execution |
| "Claiming reliable p99 from 5 runs" | Sample size is far too small | Report samples, distributions, uncertainty |
| "DB transaction rollback rolls back HTTP side effects" | External systems sit outside the DB transaction | Idempotency/outbox/reconciliation |
| "2 AM benchmark represents peak hours" | Real traffic has DB/HTTP contention | Separate lab baseline and mixed-load tests |
| "Adding workers scales throughput linearly" | Pools, quotas, and locks saturate | Compute parallel efficiency/cost |
| "Raising B post-deploy needs no timeout updates" | Chunk duration and pending messages change | Review SLAs, broker ACK, restart grace |
| "A nice-looking table means benchmark is done" | Illustrative numbers are not real measurements | Save raw run IDs and evidence |

## 36. Self-Check Exercises

**Q1.** With `N=1,000,000` and `B=100`, how many nominal chunks exist in a skip-free, retry-free flow?

**Answer:** `ceil(1,000,000/100) = 10,000` chunks. Actual commits must still be verified in metadata and DB.

**Q2.** Are `chunk(200)` and `JdbcCursorItemReader.fetchSize(200)` the same thing?

**Answer:** No. Chunk size defines the processing/transaction boundary; `fetchSize` is the JDBC driver's row-fetching hint.

**Q3.** Raising `B` from 50 to 500 cuts duration from 300s to 160s on the same 1 million items. What is the speedup?

**Answer:** `300/160 = 1.875x`, throughput rising from ~3,333 to 6,250 items/s—valid only if both runs wrote the exact correct output.

**Q4.** Why must the target be reset between benchmark candidates?

**Answer:** Inserting fresh rows versus updating/upserting existing rows has different DB costs; shifting index/cache/table sizes breaks the single-variable comparison.

**Q5.** `readCount` is 1 million while the target has only 900,000 business keys. Can the run count as successful because it was fast?

**Answer:** No. You must account for filters/skips/duplicates or reader/writer bugs. Runs failing correctness must be excluded from valid performance tables.

**Q6.** Does a huge chunk p99 guarantee the transaction commit is to blame?

**Answer:** No. `ChunkListener` wraps read/process/write plus commit lifecycle; separate instrumentation is needed for DB, processor, GC, and queues.

**Q7.** Suppose a decoded item is 96 KiB, `B=500`, 8 active chunks, and copy_factor is 2.5. Roughly how much memory do in-flight payloads take?

**Answer:** Roughly `937.5 MiB`, before JVM baseline, native buffers, GC, and broker overhead.

**Q8.** Why can a larger `B` make restarts take longer?

**Answer:** Transactions hold more items, a failed chunk may replay more work, lock/GC costs rise, and external side-effect idempotency checks cover more items. Exact impact depends on retry/skip/checkpoint policy.

**Q9.** In a multi-threaded benchmark, can you share one stateful `JdbcCursorItemReader` just because the bean has `@StepScope`?

**Answer:** No. `@StepScope` is per `StepExecution`, not per thread; choose a thread-safe reader strategy or partitioning.

**Q10.** Remote chunking with a larger `B` reduces broker requests/s. Can you conclude throughput improved?

**Answer:** No. Measure committed items/s, serialized message bytes, pending/unacked counts, memory, latency, and recovery; fewer broker messages do not prove faster business throughput.

**Q11.** In the illustrative table, `B=500` is ~12.5% faster than `B=200`, yet chunk p95 (164 ms) exceeds the 100 ms limit. Which do you choose?

**Answer:** Choose among configurations that **meet every constraint**, such as `B=200` if correctness/restart/memory pass. Never trade SLA compliance for throughput.

**Q12.** A job reports `COMPLETED`, yet after a remote worker retry an invoice was charged twice. Did the benchmark pass?

**Answer:** No. `COMPLETED` does not prove exactly-once external side effects. Idempotency, reconciliation, and failure injection must pass.

**Q13.** Why shouldn't you reuse the same identifying `runId` across every fresh-run candidate?

**Answer:** A `COMPLETED` `JobInstance` cannot normally be re-run with identical parameters; each fresh measurement needs a distinct identity. **Restart** tests are the exception: keep the failed `JobInstance`'s identity.

**Q14.** Scaling from 4 to 8 workers leaves throughput flat while DB pool pending rises. What should you do?

**Answer:** Inspect DB bottlenecks, connection hold times, chunk/transaction duration, locks, and downstream quotas; do not blindly raise workers or `B`.

**Q15.** Three runs of a candidate take 170s, 168s, and 250s. Why not report just 168s?

**Answer:** Investigate the 250s outlier (GC, DB load, locks) and report median and spread. Cherry-picking the fastest run introduces bias and hides real instability.

## 37. Short Pre-Conclusion Checklist

- [ ] Input snapshot, unique business item count, and checksum verified.
- [ ] Source/target schema, indexes, isolation, SQL, and JDBC driver held constant.
- [ ] Java/JVM flags, CPU/memory limits, and executor/worker/partition counts held constant.
- [ ] `fetchSize`, `pageSize`, HTTP/JDBC pools, and broker prefetch fixed during single-variable sweeps.
- [ ] Warmup executed, multiple repeats completed, candidate order balanced.
- [ ] Each run has a unique identifying `runId` and raw metrics persisted.
- [ ] Measurement boundaries, metric units, and percentile meanings clearly defined.
- [ ] `StepExecution` counters paired with business output reconciliation, not `readCount` alone.
- [ ] Cgroup memory, JVM heap/GC, DB locks/WAL, and broker metrics collected.
- [ ] Throughput–memory–p95 matrix/chart plotted and knee point identified.
- [ ] Final candidate tested for restart, redelivery, and failure injection.
- [ ] Final candidate re-benchmarked under realistic concurrency/worker counts.
- [ ] Canary/rollback plan ready; chunk size changes do not break active `JobInstance` identity.

## 38. References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): chunk mechanics, commit intervals, and transactions.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html): configuring commit intervals.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, local/remote partitioning, and remote chunking.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close`, checkpoints, and restarts.
- [Spring Batch 5.2 — Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html): skip and fault-tolerant processing.
- [Spring Batch 5.2 — Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): retry configuration and chunk impact.
- [Spring Batch 5.2 — ChunkListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/ChunkListener.html): `beforeChunk`, `afterChunk`, and `afterChunkError` callbacks.
- [Spring Batch 5.2 — StepExecution API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html): read/write/filter/skip/commit/rollback counters.
- [Spring Batch 5.2 — JdbcCursorItemReaderBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcCursorItemReaderBuilder.html): JDBC reader, fetch size, row mapper, and state.
- [Spring Batch 5.2 — JdbcBatchItemWriterBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcBatchItemWriterBuilder.html): JDBC batch writer.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency distributions, percentile histograms, and measurement.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_database`, `pg_stat_activity`, and transaction statistics.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): query planning and caution because `EXPLAIN ANALYZE` executes the statement.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): in-flight deliveries per consumer.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU throttling, memory limits, and worker resource budgets.

**Key takeaway:** **Benchmarking chunk size** is the discipline of **measuring accurately committed throughput under transaction, memory, GC, DB, concurrency, and restart constraints**. Start single-threaded on a fixed input snapshot, change **one variable per round**, collect `StepExecution` + chunk timers + JVM/DB metrics, repeat runs, locate the knee point, and only then test multi-threaded, partitioned, or remote workloads. An "optimal" chunk size must **meet SLAs, neither lose nor duplicate business data on failure, and keep operational headroom**—never simply the largest number or the single fastest run.
