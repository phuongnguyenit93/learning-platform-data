# Tuning Commit Interval in Spring Batch: Optimizing Transactions Without Compromising Correctness

A job ingesting two million invoices uses `chunk(10, transactionManager)`. Each commit is fairly fast, yet the database executes a massive number of tiny transactions, metadata/checkpoint writes, and network round-trips. Switching to `chunk(200)` can improve throughput significantly. However, raising it to `chunk(5000)` lengthens each transaction, holds row locks and memory across many items, and amplifies rollback/retry cost when a deadlock hits near the end of a chunk. With a multi-threaded step or 16 concurrent partitions, the risk multiplies by the number of active chunks.

The lesson **"Tuning Commit Interval"** belongs to the **Configuration Tuning** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its objective is selecting and implementing an appropriate **commit interval** for large-scale Spring Batch workloads, measuring bottlenecks, ensuring thread-safe readers/writers, preserving retry/restart correctness, and aligning settings with real resource limits when using multi-threaded steps, parallel steps, partitioning, or remote processing.

Examples use **Java 17+, Spring Batch 5.2.x, Spring Framework 6.x, JDBC/PostgreSQL, and Micrometer**. Numbers in tables, predictive formulas, and threshold limits are **illustrative**, not real measurements from a specific system. Code snippets must be integrated into an application that already configures `JobRepository`, `PlatformTransactionManager`, `DataSource`, and the Job lifecycle.

## 1. What is the commit interval?

Spring Batch commonly processes data using **chunk-oriented processing**:

```java
return new StepBuilder("importInvoices", jobRepository)
        .<Invoice, NormalizedInvoice>chunk(200, transactionManager)
        .reader(invoiceReader)
        .processor(invoiceProcessor)
        .writer(invoiceWriter)
        .build();
```

With `chunk(200, transactionManager)`, the standard count-based policy reads **up to roughly 200 items into a chunk**, processes/writes them, and commits the transaction. Chunk boundaries also depend on EOF, errors, retries/skips, and completion policies; this is **not a guarantee that the writer always receives exactly 200 output rows**.

Spring Batch 5.2 documentation describes the flow: **items read** accumulate up to the commit interval, `ItemWriter` is invoked with valid items produced by the processor, and then the transaction commits. Returning `null` from `ItemProcessor` filters out the item, so the writer may receive **fewer outputs than inputs**.

```mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant D as Business DB
    S->>D: BEGIN transaction
    loop Until interval or EOF
        S->>R: read()
        R-->>S: Input item
    end
    loop Process valid items
        S->>P: process(item)
        P-->>S: Output item or null
    end
    S->>W: write(Chunk outputs)
    W->>D: JDBC batch / updates
    S->>D: COMMIT transaction
    Note over S: Checkpoint/StepExecution per contract
```

On an error-free path, `N` source items and interval `B` yield a nominal chunk/commit count near `ceil(N/B)`. **Spring Batch metadata also runs internal transactions**, and skips/retries/rollbacks/EOF can cause `StepExecution.commitCount` to differ from this simple count.

## 2. Why does commit interval affect throughput?

Each chunk incurs costs that do not scale purely linearly with item count:

- Beginning and ending the transaction, committing or rolling back.
- WAL flush/fsync per database configuration, plus network RTT.
- `ItemStream.update`/saving `ExecutionContext` and `StepExecution` checkpoints.
- Invoking the writer and setting up JDBC batch statements.
- Acquiring/holding/releasing connections and row locks during the transaction.
- Allocating and reclaiming buffers, DTOs, and cached prepared statements.

If the interval is too small, fixed costs repeat excessively. If it is too large, **transaction duration, memory, lock waits, and recovery rework** climb. The goal is not picking the largest B, but achieving the **highest accurately committed business throughput within SLA and resource bounds**.

## 3. A cost model for forming hypotheses

Let:

- `N`: number of input items to process.
- `B`: commit interval (items/chunk).
- `c_item`: average cost to read, process, and write one item.
- `c_tx`: average fixed overhead per chunk/transaction.
- `T_extra(B)`: B-dependent overhead: GC, DB lock contention, retries, etc.

```text
K(B) ≈ ceil(N / B)

T(B) ≈ T_startup + N × c_item + K(B) × c_tx + T_extra(B)
```

This model **suggests directional trends, not an exact measurement equation**. In real systems, `c_tx` depends on database checkpoints/WAL, `c_item` depends on data skew and concurrency, and `T_extra` can spike sharply once a transaction crosses lock timeouts or heap budgets.

**Nominal example for 2,000,000 input items:**

| Commit interval B | Estimated chunk count `ceil(N/B)` | Notes |
| ---: | ---: | --- |
| 1 | 2,000,000 | Very high transaction count; sometimes needed if every operation needs isolated commit |
| 10 | 200,000 | High commit overhead |
| 50 | 40,000 | Overhead begins to amortize |
| 200 | 10,000 | Often a worthwhile candidate to test |
| 500 | 4,000 | Must measure memory/locks/rollbacks |
| 2,000 | 1,000 | Long transactions; check contention and recovery |
| 5,000 | 400 | Never assume it is the fastest |

These are **modeled chunk counts**, not measured `commitCount` or real benchmarks. A system with an ultra-fast batch writer may select a vastly different B than one making an HTTP call per item.

## 4. What commit interval is NOT

| Parameter | Primary effect | How it differs from commit interval |
| --- | --- | --- |
| `chunk(B, txManager)` | Item grouping/transaction boundary | **Primary variable in this lesson** |
| `JdbcCursorItemReader.fetchSize` | Hint for rows the JDBC driver fetches per trip | Does not govern commits |
| `JdbcPagingItemReader.pageSize` | Rows per page query | Does not govern output transactions |
| `JdbcBatchItemWriter` batching | How JDBC sends multiple updates | One chunk can emit multiple SQL batches |
| `hibernate.jdbc.batch_size` | ORM statement batching | Does not replace Batch commit interval |
| `gridSize` | Partition-splitting hint | Not active worker count or B |
| Executor pool size | Processing thread count | Changes concurrency, not B |
| Broker consumer prefetch | Unacked messages delivered in advance | Does not govern DB commits |
| API batch request size | Items per HTTP bulk call | Separate from DB transaction boundary |
| Retry/skip limit | Conditional error handling retries | Can increase attempts/rollbacks |

For example, `fetchSize=1000`, `pageSize=500`, and `chunk(200)` can coexist. **Never mechanically force them equal**. Each setting addresses a distinct bottleneck layer; benchmark one variable first to isolate root causes.

## 5. Commit interval is a transaction boundary, not the whole job

A job can contain multiple steps, each with its own B:

```mermaid
flowchart LR
    A["Step A: read file / B=500"] --> B["Step B: normalize DB / B=200"]
    B --> C["Step C: call API / B=10"]
    C --> D["Step D: reconcile"]
```

No single B fits every step:

- CSV bulk-insert imports may benefit from a larger B.
- Steps with huge item object graphs need low B to bound heap usage.
- Steps calling external APIs with rate limits and non-transactional side effects require redesigning I/O/idempotency; a large B can hold DB transactions open needlessly.
- Steps updating rows shared with other jobs may need medium/small B to shorten lock hold times.

**Parallel steps** can run concurrently and contend on the same database/pool even when each step has a different B. Tuning must examine aggregate resource consumption, not just an individual step's duration.

## 6. Prerequisites before tuning

Before changing the interval, verify:

1. **The data source has a stable identity/snapshot.** Restarts do not mutate the input set being read.
2. **Reader/processor/writer have clear transaction semantics.** External APIs/files do not automatically roll back with the DB.
3. **The writer supports idempotency or business reconciliation.** If a crash occurs after business commit and before checkpointing, replay must not double effects.
4. **`JobRepository` and transaction manager are configured properly** for the target DB; if on separate datasources, understand the atomicity gap.
5. **Metrics are ready:** `StepExecution` read/write/filter/skip/commit/rollback, chunk duration, DB locks/WAL, JVM heap/GC.
6. **Consistent benchmark fixture:** identical input snapshot, schema, indexes, worker concurrency, pool sizes, and error policies.

Never pick B simply by cranking it up until production databases start timing out; measure in a representative environment with a rollback plan ready.

## 7. Metrics that determine an effective commit interval

| Group | Metrics | What to analyze |
| --- | --- | --- |
| Business | Unique committed items/s; end-to-end job duration | Did results speed up **and remain accurate**? |
| Batch | `readCount`/`writeCount`/`filterCount`; `commitCount`, `rollbackCount` | Are filters, skips, or retries skewing counts? |
| Chunk | p50/p95/p99 chunk wall duration; chunk count | Do larger chunks push tail latency past budget? |
| DB | Transactions/s, WAL/fsync, lock waits, deadlocks | Is commit overhead or contention dominating? |
| JDBC | Pool active/pending/acquire time | Are chunk transactions holding connections too long? |
| JVM | Heap/GC pauses/allocations/CPU throttling | Are buffers and DTOs breaching memory budgets? |
| HTTP | Rate, 429/503s, request p95, retries | Does B cause concurrency/request bursts? |
| Broker | Ready/unacked/payload bytes, reply lag | Do remote chunks cause backlogs/oversized messages? |
| Restart | Replayed items, recovery duration, duplicate effects | Does the chosen B inflate blast radius? |

**Committed items/s does not necessarily equal `writeCount / duration` if items are filtered, one output writes multiple rows, or external effects are unconfirmed.** Define the business unit (invoice, payment operation, account) before building dashboards.

## 8. When does raising B help, and when must you stop?

Raising B usually helps when:

- Begin/commit/metadata overhead represents a large share of runtime.
- SQL batch updates have high fixed round-trip overhead.
- Single-chunk duration is short, lock waits are low, and heap headroom is ample.
- Data has few transient failures so rollback amplification is low.

Stop or lower B if:

- `chunk p95/p99` approaches or exceeds transaction/worker timeout budgets.
- Heap/cgroup memory or GC pauses climb rapidly with B.
- DB lock waits/deadlocks rise, or pool pending waits grow.
- WAL/checkpoint/replication lag, temp files, or index contention saturates.
- Retries/skips force heavy item replay, degrading recovery SLAs.
- Remote chunk payloads exceed broker/serializer/prefetch budgets.

**Optimal B is a region on a trade-off curve**, rarely a single universal constant, and it shifts whenever worker counts or chunk payloads change.

## 9. Selecting candidate commit intervals to test

An initial matrix for small/medium items:

```text
B = [1, 10, 25, 50, 100, 200, 500, 1000, 2000]
```

If each item expands into a 500 KiB object graph, start with `[1, 5, 10, 25, 50]`. If a bulk-insert writer has plenty of memory headroom, test higher B **after proving headroom**. Candidate 2,000 does not have to run if you already know it breaches limits.

Proceed in two rounds:

1. **Round 1 — Bracketing:** sweep from small to medium/large B while holding other variables constant.
2. **Round 2 — Refinement:** test additional B values around candidates near the plateau, e.g., `[150, 250, 350, 500]`.

Each candidate needs a **warmup** and multiple measurement runs with randomized/alternating candidate order to reduce OS/DB cache or PostgreSQL checkpoint bias. Never pick only the single fastest run; report medians, distributions, and variance.

## 10. Configuring commit interval via application property

A **Spring Batch 5.2, Java 17** configuration:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.StepExecutionListener;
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
public class InvoiceStepConfiguration {

    @Bean
    Step importInvoices(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Invoice> invoiceReader,
            ItemProcessor<Invoice, NormalizedInvoice> invoiceProcessor,
            ItemWriter<NormalizedInvoice> invoiceWriter,
            ChunkListener chunkTimingListener,
            StepExecutionListener stepSummaryListener,
            @Value("${batch.tuning.commit-interval:200}") int commitInterval) {

        if (commitInterval < 1) {
            throw new IllegalArgumentException(
                    "commit interval must be >= 1");
        }

        return new StepBuilder("importInvoices", jobRepository)
                .<Invoice, NormalizedInvoice>chunk(
                        commitInterval, transactionManager)
                .reader(invoiceReader)
                .processor(invoiceProcessor)
                .writer(invoiceWriter)
                .listener(chunkTimingListener)
                .listener(stepSummaryListener)
                .build();
    }
}
```

In `application.yml`:

```yaml
batch:
  tuning:
    commit-interval: 200
```

`Invoice`, `NormalizedInvoice`, reader/processor/writer, and listeners appear in subsequent sections. If the application defines **multiple `ChunkListener` or `StepExecutionListener` beans**, use `@Qualifier` rather than injecting the bare interface and hoping Spring picks right.

**Key point:** the `Step` bean is constructed at application startup, so this is a **deployment/process-level property**, not something that mutates B between active chunks. To benchmark another B, initialize a fresh configuration/`Step` or parameterize `Job` construction cleanly; never mutate a field on a singleton step mid-run.

### 10.1. Can commit interval be set via JobParameters?

You can design a step-scoped `CompletionPolicy`, per-run bean creation, or custom `Step` construction reading an identifying `JobParameter`, provided you verify the framework resolves the value **before the step starts**. Never inject `@Value("#{jobParameters['commitInterval']}")` onto a singleton `Step` bean outside job scope and assume it works.

In production, the most controllable pattern is **versioning configuration with deployments**, recording effective B in job audit/launch metadata, and **not arbitrarily altering B when restarting an existing `JobInstance`** before re-testing checkpoint/retry semantics.

## 11. Creating an input snapshot with stable ordering

Test PostgreSQL schema:

```sql
CREATE TABLE tuning_invoice (
    invoice_id    BIGINT PRIMARY KEY,
    snapshot_id   VARCHAR(100) NOT NULL,
    amount        NUMERIC(18,2) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX tuning_invoice_snapshot_pk_idx
    ON tuning_invoice(snapshot_id, invoice_id);

CREATE TABLE tuning_output (
    run_id             VARCHAR(100) NOT NULL,
    invoice_id         BIGINT NOT NULL,
    normalized_amount  NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (run_id, invoice_id)
);

-- Synthetic data for benchmarking in an isolated test DB.
INSERT INTO tuning_invoice(invoice_id, snapshot_id, amount)
SELECT n, 'S42', (n % 10000)::numeric / 100
FROM generate_series(1, 2000000) AS g(n);

ANALYZE tuning_invoice;
```

`snapshot_id=S42` is an **immutable input by benchmark design**; never modify `tuning_invoice` during runs or restarts. Create schema/input once, and reset **output** to an equivalent baseline state outside the timed window for each candidate. **Never run DDL, `generate_series`, or `TRUNCATE` against a production database**.

### 11.1. Reconciling input/output by business keys

After a `JobExecution` finishes cleanly:

```sql
SELECT COUNT(*) AS input_rows
FROM tuning_invoice
WHERE snapshot_id = 'S42';

SELECT COUNT(*) AS output_rows,
       COUNT(DISTINCT invoice_id) AS unique_invoice_ids,
       SUM(normalized_amount) AS amount_sum
FROM tuning_output
WHERE run_id = :runId;

-- Do not rely solely on COUNT/SUM as complete proof.
SELECT src.invoice_id
FROM tuning_invoice src
LEFT JOIN tuning_output dst
       ON dst.invoice_id = src.invoice_id
      AND dst.run_id = :runId
WHERE src.snapshot_id = 'S42'
  AND dst.invoice_id IS NULL
LIMIT 100;
```

Check **missing IDs**, duplicate committed side effects (if the writer calls external APIs), business values, and currency formatting. `PRIMARY KEY(run_id, invoice_id)` prevents duplicate DB rows, but does not ensure triggers or external calls are idempotent.

## 12. Stable reader: keep fetchSize separate from commit interval

A `JdbcCursorItemReader` reading by snapshot and unique sort key:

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
            .name("tuningInvoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT invoice_id, amount
                FROM tuning_invoice
                WHERE snapshot_id = ?
                ORDER BY invoice_id
                """)
            .preparedStatementSetter(ps ->
                    ps.setString(1, snapshotId))
            .rowMapper((rs, row) -> new Invoice(
                    rs.getLong("invoice_id"),
                    rs.getBigDecimal("amount")))
            .fetchSize(1000)
            .saveState(true)
            .build();
}
```

This example keeps `fetchSize=1000` fixed across **every candidate B**. `fetchSize` is a JDBC driver hint: with PostgreSQL JDBC, actual cursor fetching depends on autocommit/cursor/driver settings; do not assume exactly 1,000 rows per round-trip. `@StepScope` binds the bean to one `StepExecution`—it **does not make the reader thread-safe** when sharing a step across multiple chunk threads.

### 12.1. Why do snapshots and ordering govern restarts?

A reader may store its position/checkpoint in `ExecutionContext`. If rows are inserted/deleted or the query lacks deterministic ordering, the row offset on restart no longer points to the same record. A job processing 95% before crashing and then re-reading a mutated source can **skip or duplicate** records even if commit interval B never changed. Use immutable input snapshots, keyset/range partitioning, and explicit reader restart semantics.

## 13. Deterministic processor and writer

Java 17 DTOs:

```java
import java.math.BigDecimal;

public record Invoice(long invoiceId, BigDecimal amount) {}

public record NormalizedInvoice(
        String runId, long invoiceId, BigDecimal normalizedAmount) {}
```

Processor:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
ItemProcessor<Invoice, NormalizedInvoice> invoiceProcessor(
        @Value("#{jobParameters['runId']}") String runId) {

    BigDecimal factor = new BigDecimal("1.10");
    return invoice -> new NormalizedInvoice(
            runId,
            invoice.invoiceId(),
            invoice.amount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

`JdbcBatchItemWriter`:

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<NormalizedInvoice> invoiceWriter(
        DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<NormalizedInvoice>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO tuning_output(
                    run_id, invoice_id, normalized_amount)
                VALUES (:runId, :invoiceId, :normalizedAmount)
                ON CONFLICT (run_id, invoice_id)
                DO UPDATE SET normalized_amount =
                    EXCLUDED.normalized_amount
                """)
            .itemSqlParameterSourceProvider(row ->
                    new MapSqlParameterSource()
                            .addValue("runId", row.runId())
                            .addValue("invoiceId", row.invoiceId())
                            .addValue("normalizedAmount",
                                    row.normalizedAmount()))
            .build();
}
```

For the same input and `runId`, computed outputs are deterministic. However, `ON CONFLICT DO UPDATE` does not make every side effect idempotent: triggers, audit writes, or emails from a writer can still fire repeatedly. If one benchmark **upserts into a populated target** while another **inserts into an empty target**, the comparison is unfair.

**Transaction manager:** the step's `PlatformTransactionManager` must actually manage the connection used by `JdbcBatchItemWriter` so chunk DB writes commit inside the intended transaction. If `JobRepository` and the target database use different transaction managers, **checkpoints may not be atomic with outputs**; analyze crash windows, replays, and idempotency.

## 14. Running multiple candidates without mixing JobInstances

For fresh benchmark runs:

```text
snapshotId = S42 (fixed input)
runId = B50-R1    -> B=50,  fresh JobInstance
runId = B200-R1   -> B=200, fresh JobInstance
runId = B500-R1   -> B=500, fresh JobInstance

Failure/restart test for B200-R1:
  restart the exact failed JobInstance with original identifying parameters;
  do not generate B200-R2 and call it a restart.
```

Record effective B, code git SHA, JDK/driver version, input checksum, and runtime config in your report. When launching a **fresh run** after a `COMPLETED` run, vary identifying `JobParameters` to create a valid `JobInstance`. When **restarting**, preserve identifying parameters, snapshot, partition identity, and the tested B policy.

If each new `runId` appends rows to the target table without resetting the fixture, do not treat runs on an ever-growing shared table as strictly equivalent: indexes, caches, and locks shift over time.

## 15. Measuring chunk duration with ChunkListener

In Spring Batch 5.2:

- `beforeChunk` is called **after the transaction begins**, before reading the chunk.
- `afterChunk` is called **after the chunk succeeds, outside the transaction**.
- `afterChunkError` fires when a chunk fails/rolls back; it does not mean a business transaction was reconciled.

Consequently, `beforeChunk → afterChunk` measures **chunk wall duration**, covering reads/processing/writes and the commit path. It is not pure "SQL `COMMIT` time."

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class ChunkTimingListener implements ChunkListener {

    private final Timer successfulChunkTimer;
    private final Counter chunkErrorCounter;
    private final ThreadLocal<Long> startNanos = new ThreadLocal<>();

    public ChunkTimingListener(MeterRegistry registry) {
        successfulChunkTimer = Timer.builder("batch.tuning.chunk.wall")
                .tag("step", "importInvoices")
                .publishPercentileHistogram()
                .register(registry);

        chunkErrorCounter = Counter.builder("batch.tuning.chunk.error")
                .tag("step", "importInvoices")
                .register(registry);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        startNanos.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        Long start = startNanos.get();
        try {
            if (start != null) {
                successfulChunkTimer.record(
                        System.nanoTime() - start,
                        TimeUnit.NANOSECONDS);
            }
        } finally {
            startNanos.remove();
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        chunkErrorCounter.increment();
        startNanos.remove();
    }
}
```

The example assumes callbacks for a single chunk run on the same worker thread in the tested topology. Calling `ThreadLocal.remove()` on both paths prevents leaking state across pooled threads. Never put `jobExecutionId`, `invoiceId`, or UUIDs into metric labels due to cardinality explosion; those identifiers belong in logs and traces.

**Metric semantics:** `batch.tuning.chunk.wall` records **successful chunk callbacks only**, not standalone SQL commit latency or rollback cost. For failures, collect failed-attempt durations, DB metrics, and `StepExecution.rollbackCount` separately. Throwing from a listener can also fail the step, so keep metrics code lightweight with zero blocking HTTP/DB calls inside callbacks.

### 15.1. Why does chunk p99 rise when B rises?

Because each chunk contains more items, total per-chunk duration naturally rises even as **per-item unit time drops**. Compare `p99 chunk duration` against transaction/timeout/GC budgets, and compare `committed items/s` for throughput. Never compare chunk p95 between B=50 and B=500 in isolation and claim B=500 is slower if total job duration dropped dramatically—evaluate **both dimensions**.

## 16. Summarizing StepExecution upon completion

A `StepExecutionListener` records interval-driven differences:

```java
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class StepSummaryListener implements StepExecutionListener {

    @Override
    public ExitStatus afterStep(StepExecution step) {
        System.out.printf(
                "step=%s status=%s read=%d write=%d filter=%d "
                        + "readSkip=%d processSkip=%d writeSkip=%d "
                        + "commits=%d rollbacks=%d%n",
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

A `COMPLETED` `StepExecution` with `writeCount=N` is **insufficient** if the writer calls external APIs/DBs outside the transaction; reconcile business keys, amounts, and side effects. `commitCount` is a batch counter, not total database commits across the entire application, since `JobRepository` and readers/writers may open separate transactions.

### 16.1. Interpreting readCount, writeCount, and filterCount accurately

In normal processing:

```text
input reads             = 1,000
processor filters null  =   250
writer output items     =   750
commit interval         =   100 reads/chunk
nominal chunks          ≈    10
```

Do not assume "B=100 means 100 output rows/commit" here. Skips, retries, and commit/rollback callbacks can shift real counters away from simple arithmetic; one output DTO might also cause the writer to insert multiple tables/rows.

## 17. Measuring the true database bottleneck

PostgreSQL queries for an isolated test environment:

```sql
SELECT datname, xact_commit, xact_rollback,
       blks_read, blks_hit, deadlocks
FROM pg_stat_database
WHERE datname = current_database();

SELECT pid, state, wait_event_type, wait_event,
       xact_start, query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

With appropriate PostgreSQL versions/privileges, also inspect `pg_stat_wal`, `pg_stat_statements`, and `pg_locks` dashboards to check:

- Transaction counts/WAL bytes and checkpoint/write overhead.
- p95/p99 SQL update latencies, row lock waits, and deadlocks.
- Connection acquisition times and open connection counts.
- Server CPU/I/O and replication lag if applicable.

**Measure deltas over identical windows**; `xact_commit` is a **database-wide** counter, not "exact chunk commits of one step." Counters can be reset or include background load, so benchmark against an isolated test DB.

### 17.1. Do not optimize commit counts while ignoring locks

Suppose B=200 cuts chunk counts by 80% compared to B=40, yet `pg_stat_activity` shows transactions holding locks for 20 seconds and blocking other services. Fewer commits **do not automatically** lower total operational cost. A setting that looks faster for an isolated batch job can be **worse system-wide** if it degrades online transactional apps.

## 18. JVM, heap, and GC must be measured alongside transaction time

For each active chunk, the framework and application may retain:

- Input `Chunk` DTOs.
- Outputs from `ItemProcessor`, copies, and temporary objects.
- JDBC batch parameter arrays.
- Serialization buffers for remote chunking.
- Retry buffers/rollback state and `ExecutionContext`.

Memory projection model:

```text
M_active ≈ active_chunks × B × decoded_item_bytes × copy_factor
M_peak   ≈ JVM_baseline + M_active + reader_writer_buffers
         + other_in_flight + native/GC/headroom
```

For instance, with an average decoded item graph of 96 KiB, `B=500`, 8 active chunks, and a 2.5 factor for intermediate copies:

```text
8 × 500 × 96 KiB × 2.5
= 960,000 KiB
≈ 937.5 MiB payload in-flight
```

This is a **projection**, not a live heap measurement. Native/direct memory, thread stacks, TLS buffers, and page cache consume container memory without appearing entirely in Java heap. If you raise B from 200 to 500 while also scaling workers from 4 to 8, you cannot attribute peak memory growth solely to B.

### 18.1. JVM/cgroup diagnostic commands

```bash
# Run against a benchmark JVM where attach permissions and JDK tools are available.
PID=12345
jcmd "$PID" GC.heap_info
jcmd "$PID" VM.flags
jcmd "$PID" Thread.print

# Cgroup v2 if mounted in the expected namespace:
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
```

`jcmd GC.heap_info` is a point-in-time snapshot, not a peak tracker; use continuous metrics, GC logs/JFR, or cgroup `memory.peak` if supported. Never inspect a freshly restarted Pod and treat its current heap as the pre-`OOMKilled` peak.

## 19. Designing a fair benchmark with commit interval as the sole variable

Hold constant:

| Factor | How to keep constant |
| --- | --- |
| Input snapshot | Same `snapshotId`, checksum, record count, data skew |
| Business transformations | Same processor, validation, output contract |
| Source/target DB | Same schema, indexes, isolation, volume, DB version |
| Reader | Same `fetchSize/pageSize`, SQL ordering, and reader type |
| Writer | Same JDBC batch/upsert SQL and driver flags |
| Runtime | Same Java version, heap/GC, CPU quota, memory limits |
| Concurrency | **Single worker/step thread** during the baseline B sweep |
| Resource pools | Same JDBC/HTTP max pools and timeouts |
| Error handling | Same retry/skip policy; zero random fault injection in baseline |
| Metrics | Same instrumentation/log level/scrape interval |
| Warmup | Consistent exclusion rule or separate cold-start reporting |

**Every run** must reset the target to an equivalent state (resetting lab schema/partitions) **outside the timed section**. If candidate B=10 inserts fresh rows while B=1000 upserts existing rows, it is no longer a single-variable test.

### 19.1. Randomizing candidate order

Example:

```text
Round 0: Warmup, excluded from steady-state analysis
Round 1: B=200 -> B=50 -> B=500 -> B=1000
Round 2: B=500 -> B=1000 -> B=200 -> B=50
Round 3: B=50  -> B=500 -> B=1000 -> B=200
Round 4: B=1000-> B=200 -> B=50  -> B=500
```

Randomized/balanced ordering mitigates DB cache drift, autovacuum timing, JVM JIT warm-up, and background load variance. Save seeds, run order, versions, and raw runs. Never **pick min duration** as the winner if an abnormally fast run missed outputs.

## 20. Pseudo-code harness for repeated runs

```text
for B in candidate_commit_intervals_using_balanced_order():
    reset_target_fixture_outside_timed_window()
    assert_immutable_input_snapshot()
    runId = new_identifying_run_id(B)

    start_timer()
    execution = launch_new_job_instance(
        snapshotId="S42",
        runId=runId,
        commitIntervalConfig=B
    )
    await_final_job_status_with_timeout(execution)
    elapsed = stop_timer()

    results = read_StepExecution_and_Micrometer_metrics(execution)
    business = reconcile_expected_ids_and_output(runId)

    persist_raw_run_record(
        B, elapsed, status, results, business, jvm, db, env
    )

    if status != COMPLETED or not business.correct:
        mark_run_INVALID_and_investigate()

compare_median_and_tail_for_valid_runs_only()
validate_finalists_with_failure_and_restart_tests()
```

This is **pseudo-code**, not a ready-to-run script. With `JobParameters`, each **fresh benchmark run** uses a new `runId` to create a distinct `JobInstance`, whereas restart tests **reuse the original identity**. If the harness fails fixture resets or misses metrics, abort rather than treating candidates as comparable.

## 21. Hypothetical results table: optimizing B beyond duration alone

Assume 2,000,000 invoices, PostgreSQL `JdbcBatchItemWriter`, one JVM/step thread, identical input, and target resets between runs:

| Commit interval | Job time (s) | Committed items/s | Nominal chunks | Chunk p95 (ms) | Heap peak (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 850 | 2,353 | 200,000 | 12 | 360 |
| 50 | 420 | 4,762 | 40,000 | 18 | 410 |
| 100 | 320 | 6,250 | 20,000 | 30 | 470 |
| 200 | 260 | 7,692 | 10,000 | 53 | 560 |
| 500 | 235 | 8,511 | 4,000 | 119 | 730 |
| 1,000 | 241 | 8,299 | 2,000 | 258 | 1,030 |
| 2,000 | 282 | 7,092 | 1,000 | 560 | 1,540 |

**All figures are hypothetical examples for analytical practice, not real benchmarks.** `Committed items/s` is computed from verified output items divided by elapsed time, not sent requests. `Nominal chunks` is pure arithmetic for a clean flow; actual `commitCount` must be read from `StepExecution`.

```text
N = 2,000,000 items
B=50:  N / 420s ≈ 4,762 items/s
B=200: N / 260s ≈ 7,692 items/s
B=500: N / 235s ≈ 8,511 items/s

Speedup B=500 vs B=50 = 420 / 235 ≈ 1.79x
Throughput gain B=200 -> B=500 ≈ 10.6%
Raising B=500 -> B=1000 slows the job 235s -> 241s
```

**Never infer causes from the table alone:** B=1000 could be slower due to GC, lock duration, WAL, JDBC driver batching, or input skew. Window-aligned DB/JVM metrics are required to pinpoint why.

### 21.1. What if operational limits apply?

Suppose requirements dictate:

```text
Business correctness: PASS
Job status: COMPLETED
Chunk p95 <= 150 ms
Peak heap <= 800 MiB
Rollback/restart drill: PASS
```

In the hypothetical table, **B=500** is fastest and stays inside both numeric thresholds. However, heap headroom is only 70 MiB below the 800 MiB ceiling; if production payloads have outliers or concurrency increases, **B=200** may be the safer choice. Decide only after checking p99/variance, cgroup memory, and recovery drills.

## 22. Diminishing returns: the "knee point"

```mermaid
flowchart LR
    A["Small B: heavy commit/RTT"] --> B["Medium B: rapid throughput gain"]
    B --> C["Knee: diminishing gains"]
    C --> D["Large B: rising locks/GC/retries"]
```

There is no universal rule like "B=1000 is optimal." Identify the region near the knee and run targeted follow-ups:

- Measure median throughput and variance across repeated runs.
- Measure p95/p99 chunk duration, rollbacks/retries, and recovery duration.
- Compare **CPU/DB I/O/heap per 1 million committed business items**.
- Test payload outliers and mixed production workloads.
- Re-test at projected production worker/partition concurrency.

If B=300 and B=500 differ by less than run-to-run noise, **do not declare B=500 a clear winner**. Favor the option with stronger memory/lock/restart headroom and keep raw results on file for the decision.

## 23. Rollback cost can scale with commit interval

When an item fails near the end of a chunk:

```text
B=10:
  work inside the chunk is small; rollback scope is relatively small

B=1000:
  nearly 1000 items may have been read/processed before failing
  transaction rollback forces retrying a large volume of work
```

This does **not mean the framework always re-reads exactly B items**. Retry/skip buffers, transactional readers, stateful retries, writer batching, commit metadata, and rollback policies govern exact invocation counts.

A quick hypothesis model for independent per-item failures at probability `p`:

```text
P(at least one error in chunk of B items) = 1 - (1-p)^B

p = 0.001  (0.1% per item)
B=100   -> roughly 9.5% of chunks have >=1 error
B=1000  -> roughly 63.2% of chunks have >=1 error
```

This is purely an **independent item-error probability model**, not an exact Spring Batch rollback predictor. Yet it highlights how large B creates poor **failure locality** on noisy inputs.

### 23.1. With skip/retry, real chunk counts are no longer simple

For example, `faultTolerant().retry(TransientDataAccessException.class).retryLimit(3)` can re-invoke processors/writers across additional transactions; an item skipped after failures alters `writeCount`/`skipCount`. Never use `ceil(readCount/B)` as a rigid acceptance check on a fault-tolerant step without accounting for actual semantics.

Also measure:

- `StepExecution.rollbackCount` and `commitCount`.
- Actual processor/writer invocation counts.
- DB transaction rollback counts and deadlock logs.
- Actual business rows/effects after retries.
- Replayed items and recovery duration after worker crashes.

## 24. Timeout budgets and transaction length

Raising B from 100 to 2000 might stretch a chunk from 0.2s → 8s or longer depending on data. Watch these budgets:

| Limit | Risk if B is too large |
| --- | --- |
| Database `statement_timeout` | SQL batch canceled even though every item is valid |
| `lock_timeout` | More prolonged row-lock encounters, repeated rollbacks |
| Spring transaction timeout | Transaction rolls back upon hitting deadline |
| JDBC socket/read timeout | Driver drops connection while server is still working |
| Kubernetes `terminationGracePeriod` | Pod killed before active chunk commits |
| Broker consumer ACK deadline | Worker misses ACK; broker closes connection/redelivers |
| Manager reply wait timeout | Manager assumes chunk lost while worker is still running |

**Never blindly raise timeouts just to let a huge B pass**. Higher B must prove adequate headroom without hurting upstream latency SLAs or restart recovery times. Timeouts caused by lock contention require fixing contention/SQL/indexes first rather than inflating numbers.

### 24.1. Graceful shutdown with long chunks

Spring Batch `stop` checks typically occur at **processing boundaries** and cannot guarantee instantaneous rollback/exit inside blocking database I/O. Pods receiving `SIGTERM` need time for active transactions to finish or roll back safely. If max chunk duration is 90s while termination grace is 30s, mid-chunk kills become likely. Keep restart/idempotency solid regardless, since no graceful shutdown fully guards against `SIGKILL` or node outages.

## 25. Commit interval with retry/restart and checkpoints

`ItemStream` defines `open(ExecutionContext)`, `update(ExecutionContext)`, and `close()`, letting readers/writers persist restart state. Chunk commits are typically when the framework persists checkpoints per transaction semantics.

```mermaid
sequenceDiagram
    participant R as Reader
    participant W as Writer
    participant J as JobRepository
    participant DB as Business DB
    R->>R: open(restart context)
    loop Every chunk
        R->>R: read N items
        R->>W: write outputs
        R->>J: update ExecutionContext/StepExecution
        W->>DB: commit business work (per TX topology)
    end
    R->>R: close()
```

This diagram is **conceptual** and does not enforce commit ordering across every transaction configuration. When the business DB and `JobRepository` share an appropriate **single transaction manager/transaction context**, atomicity is stronger. When they span two separate systems, a gap window exists:

```text
business output committed
JVM crashes before checkpoint/metadata reflects it
restart re-reads items
=> writer may be invoked again for the same business keys
```

**Choosing a small B only narrows the per-chunk work scope; it does not eliminate the dual-write window.** Use idempotent writes, outboxes, or reconciliation keyed by business identity. For external APIs outside DB transactions, this is critical.

### 25.1. Can you change commit interval on restart?

Changing B on the same `JobInstance` is **not universally blocked by the framework**, yet it can affect:

- Reader checkpoints tied to item position/state.
- Custom `ExecutionContext` or writer state depending on items/chunk.
- Retry/skip semantics and pending side-effect batches.
- Remote chunking message correlation and pending requests/replies.
- Partition identities/named ranges and global concurrency.

Best practice is **holding B constant between a failed run and its restart** unless explicitly tested against your exact reader/writer/transaction topology. To change B between production runs, version the config and launch a new run for fresh workloads after the prior run completes/reconciles.

## 26. Is the reader truly transactional?

An `ItemReader` may be:

- **File/cursor reader:** reads statefully and saves checkpoints; file offsets/DB cursors do not automatically roll back with chunk DB transactions.
- **Transactional message queue reader:** messages can return to the queue on rollback, depending on adapter and broker transaction settings.
- **Paging reader:** queries page by page; if the underlying data mutates mid-read, offset paging can **skip or repeat** rows.

With PostgreSQL/JDBC, running the reader query in the same process does not guarantee it shares the writer's exact `Connection` and transaction. `JdbcCursorItemReader` often opens its own cursor connection with behavior controlled by extended-connection flags; verify actual config and driver semantics. Never claim "a DB transaction rollback rewinds the source cursor" without integration proof.

**Classic tuning trap:** a paging reader queries `WHERE processed=false` with `OFFSET`, while the writer sets `processed=true`. As the matching set shrinks, offsets leap over records; changing B merely alters the failure rate. Fix the reader/snapshot/query first rather than treating whichever B hits fewer errors as optimal.

## 27. Multi-threaded Step: B and concurrency jointly drive memory and locks

In Spring Batch 5.2, a `TaskExecutor` can be attached to a chunk-oriented step:

```java
return new StepBuilder("parallelChunkStep", jobRepository)
        .<Invoice, NormalizedInvoice>chunk(
                commitInterval, transactionManager)
        .reader(threadSafeReader)
        .processor(threadSafeProcessor)
        .writer(threadSafeWriter)
        .taskExecutor(batchTaskExecutor)
        .build();
```

Names like `threadSafeReader/Processor/Writer` represent **verified assumptions**, not auto-generated beans. **Never share Section 12's stateful `JdbcCursorItemReader` across multiple chunk threads** simply because it carries `@StepScope`. That scope is per `StepExecution`, not per thread; shared readers require explicit thread safety, ordering, and restart correctness.

```mermaid
flowchart TD
    S["StepExecution + TaskExecutor"] --> C1["Thread A: chunk B items"]
    S --> C2["Thread B: chunk B items"]
    S --> C3["Thread C: chunk B items"]
    C1 --> DB["JDBC pool + business DB"]
    C2 --> DB
    C3 --> DB
    DB --> M["Committed throughput, lock wait, GC"]
```

With up to `C` active chunks, the working set scales roughly with `B×C×payload`. If the database only provides 12 batch connections while the executor runs 32 concurrent chunks, threads will **stall waiting on the pool**; raising B holds connections longer, pushing pool pending waits up and throughput down.

### 27.1. Executor queues must be bounded

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor batchTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(16);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.setThreadNamePrefix("batch-chunk-");
    return executor;
}
```

**A bounded queue only prevents unbounded task accumulation in the JVM**; it does not prevent Batch from failing if `TaskRejectedException` occurs. Run overload/restart tests matching how your Spring Batch version submits chunks; never swallow rejections and mark work complete. `throttleLimit` on multi-threaded steps has been deprecated since Spring Batch 5.0; active chunk counts also depend on repeat operations and step internals, **not automatically `maxPoolSize`**.

### 27.2. Testing reader thread safety is mandatory

With 8 threads, validate the **complete set of business IDs** post-run, not just `readCount`. Reader races can drop or duplicate records while looking "fast" at any commit interval. If restartability and ordered processing matter, partitioning with isolated per-partition readers is usually far easier to verify than a shared cursor.

## 28. Local partitioning: each partition has its worker step's B

In local partitioning:

- Manager generates partitions/`ExecutionContext`s.
- Each child `StepExecution` runs the worker step with its own reader/writer/commit interval per step config.
- `gridSize` hints partition splitting; active concurrency depends on `PartitionHandler` and `TaskExecutor`.
- Each partition maintains an independent checkpoint and status.

```text
16 logical partitions
4 active partition threads
B = 200 reads/chunk per partition

=> nominally at most 4 active chunk transactions
   (depending on transaction/step internals)
=> NOT 16 × 200 items guaranteed in heap simultaneously
```

Tuning B when partitioned:

1. Hold **partition ranges, names, snapshot, and worker count constant** while sweeping B against baseline.
2. Inspect **per-partition read/write/commitCount/rollbackCount/duration**.
3. Check partition skew: one heavy partition can dominate total job runtime.
4. Observe DB locks/connection usage across **all partitions**, not just one worker.
5. Test restarting incomplete child `StepExecution`s while keeping partition identity and checkpoints intact.

**Never raise B to mask partition skew.** If `partition01` processes 10 million rows while others handle 10,000, fix the partitioner/snapshot work distribution; changing B will not balance work.

## 29. Remote partitioning: transaction boundaries live on the workers

In remote partitioning, the manager sends a `StepExecutionRequest` for a worker to execute the **worker `Step`**. One request generally maps to a **logical partition**, not a single chunk.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Remote worker
    participant J as Shared JobRepository
    participant DB as Business DB
    M->>J: Prepare child StepExecution
    M->>Q: StepExecutionRequest(partition)
    Q->>W: Deliver partition request
    loop Worker runs chunks
        W->>DB: Process B inputs + commit
        W->>J: Update StepExecution/checkpoint
    end
    W-->>M: Completion via reply/polling
```

Adjusting commit interval on the **worker step** affects chunk transaction counts and memory in **each worker JVM**, not `StepExecutionRequest` message size (the request carries IDs/metadata references only). If one worker can run 4 partitions concurrently, size its resource budget for **4×B×payload**.

### 29.1. Mandatory worker crash tests

- Worker killed **before commit**: uncommitted transaction rolls back; restart drops zero inputs.
- Worker killed **after commit before reply/ACK**: broker may redeliver; writer is idempotent.
- Orphaned `STARTED` child `StepExecution`: do not immediately reassign based solely on timeout; verify owner/fencing/metadata recovery.
- Restart `JobInstance` with **unchanged** partition names/ranges/snapshot; completed partitions are not re-run unless explicitly intended by policy.

Increasing B can push a single running chunk past the manager's timeout; **a timeout does not prove the worker is dead**. Record queue wait, worker last-progress age, DB transaction duration, and manager completion-detection lag separately.

## 30. Remote chunking: commit interval also dictates message payload size

In remote chunking, the manager runs the reader, builds chunks, and sends `ChunkRequest`s containing items to workers. As B increases:

- Request/chunk message counts drop.
- Each request carries **more items**, increasing serialized bytes and serialization CPU.
- Broker/consumer prefetch can buffer more unacknowledged payloads.
- Worker processing/transaction time, reply latency, and retry blast radius grow.
- The manager must bound its **pending request window** to prevent unbounded RAM backlogs.

```mermaid
flowchart LR
    R["Manager reader"] --> C["Chunk B items"]
    C --> Q[("Broker request queue")]
    Q --> W["Worker processor/writer"]
    W --> DB[("Business DB commit")]
    W --> REP["ChunkResponse"]
    REP --> M["Manager aggregation"]
```

Example with average serialized input **16 KiB/item**:

```text
B=100  => roughly 1.56 MiB per ChunkRequest payload
B=500  => roughly 7.81 MiB per ChunkRequest payload
B=2000 => roughly 31.25 MiB per ChunkRequest payload
```

These figures exclude headers, encoding, and Java object graph/buffer copies. With 8 consumers and prefetch=4, `B=2000` creates a nominal serialized in-flight window around `8×4×31.25 MiB≈1,000 MiB` before worker heap. The broker may reject oversized messages before the writer ever runs.

### 30.1. Correctness notes across manager and workers

Manager reader checkpoints and worker business commits **do not form a distributed transaction by default**. If a worker commits and crashes before replying, the request can replay; if the manager restarts, inputs may be resent under new message IDs. Large B expands **the items in a single replay** without relaxing idempotency requirements. Monitor **`ChunkRequest`/`ChunkResponse` correlation**, pending requests/replies, and broker redeliveries alongside unique business outcomes.

`RemoteChunkingManagerStepBuilder.throttleLimit(long)` in Spring Batch Integration 5.2 caps pending chunk-processing requests; it **is not the commit interval** and does not guarantee exact broker queue depth across all producers. Never increase B while simultaneously raising `throttleLimit`, broker prefetch, and worker concurrency in a single-variable benchmark.

## 31. Parallel steps sharing a DB: per-step B tuning can mislead

Suppose:

```text
Flow A: import rows, commitInterval=500
Flow B: enrich rows, commitInterval=200
Flow C: aggregate rows, commitInterval=100

All 3 flows run concurrently via TaskExecutor
=> all contend on JDBC pool, WAL, CPU/locks
```

A step tuned in isolation can run slower when three steps execute in parallel. When measuring end-to-end jobs:

- Measure **cluster-wide** DB `xact_commit/xact_rollback` and lock waits.
- Verify business ordering and data dependencies across parallel flows.
- Track per-step throughput, the slowest flow, and total `JobExecution` duration.
- Never tweak B merely to dodge a race where two flows update the same business row; fix transaction/ownership design.

**Step A's B does not control Step B's transaction boundary**, and there is no "global commit interval" for a multi-step Job.

## 32. B, concurrency, and connection pools share one budget

A starting budget equation:

```text
Peak active DB chunk transactions
    <= total active chunk/partition concurrency
    <= available JDBC connections for batch workload

Total JDBC demand across replicas
    ≈ workers × maxActivePartitionsPerWorker ×
      connectionsPerActiveTransaction
```

This is a **directional guide**, not a substitute for runtime metrics: readers may use separate connections, writers may open extra connections, and `JobRepository` also uses a pool. Never set Hikari `maximumPoolSize` on every JVM equal to the DB's entire `max_connections`.

Example with 6 JVMs, 4 partitions each, 1 writer connection per transaction:

```text
Potential writer connections ≈ 6 × 4 × 1 = 24
Plus: reader cursors, JobRepository, metrics/admin connections
```

If the DB server only permits 30 total connections across all workloads, large B combined with 24 active transactions can saturate the DB pool and row locks. Fixes include **lowering concurrency, tuning SQL/indexes, or partitioning work keys**, rather than blindly raising `maxPoolSize`.

### 32.1. Backpressure to avoid unbounded chunk queuing

When the writer DB slows down, managers/readers must not enqueue millions of chunks in JVM memory. Enforce **bounded executor queues, pending request windows, finite broker prefetch**, and durable work intents. When queues fill, block with a timeout or fail controllably so steps/restarts remain clean; **never ACK upstream or mark work done before a durable handoff**.

## 33. HTTP and non-DB side effects: raising B does not cut API calls

An `ItemProcessor` making one HTTP call **per item**:

```text
B=100  => up to 100 per-item HTTP calls in one chunk
B=1000 => up to 1000 per-item HTTP calls in one chunk
```

If the API stays one call per item, raising B **does not cut request volume by 10x**. Instead, it holds DB transactions and Java chunk objects open longer during 429/503 responses or network timeouts. If downstream offers a **bulk API**, batching items into one HTTP request is a **separate batching algorithm change** that must be benchmarked independently of commit interval.

### 33.1. When an HTTP POST times out after committing remotely

```text
worker: POST /charge(opKey=invoice-123)
partner: applies charge successfully
network: response dropped
worker: retries chunk or restarts
```

A DB transaction rollback cannot reverse a charge already executed by a partner. Keep a **fixed idempotency key across attempts/job restarts**, verify outcomes with the partner, or use an approved outbox/compensation design. Never promise exactly-once merely by setting B=1 or B=1000.

## 34. Count-based commit interval vs. custom completion policies

`chunk(200, transactionManager)` is the standard **count-based** policy. Spring Batch also supports `CompletionPolicy` to terminate chunks by time, resource state, or composite rules.

| Model | Advantages | Risks requiring tests |
| --- | --- | --- |
| Fixed B | Predictable `commitCount` and nominal memory; easy to reason about | Skewed item sizes cause wide duration swings |
| Time-driven completion | Bounds chunk runtime under normal conditions | Variable items/chunk; cannot interrupt a blocked SQL call |
| Size-aware/custom policy | Caps item count when payloads are huge | Complexity, restart context, concurrency state |
| Adaptive tuning across `JobInstance`s | Picks B for observed workload | Needs versioning, re-benchmarking, rollback plans |
| Dynamic B mid-run between chunks | Reacts to live runtime state | Hard to preserve metric semantics/retries/identity; avoid ad-hoc use |

**Never mistake a time-based policy for a preemptive transaction timeout**: it typically checks **whether a chunk is complete** at framework polling points and cannot abort a blocked DB query mid-flight. Before adopting custom policies, test EOF, skips/retries, rollbacks, interruptions, and restart state.

For stable batch jobs, **fixed B** with measured per-step tuning is usually far easier to operate than continuous auto-tuning. If adaptive chunking is truly required, adopt it only after deep metrics/guardrails and integration tests are in place.

## 35. Two-variable matrix: B × concurrency

After finding a sensible B range on a **single thread**, benchmark across production-like active chunk/partition worker counts:

| Commit interval / Workers | 1 | 2 | 4 | 8 |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 6.2k | 11.0k | 15.0k | 15.3k |
| 200 | 7.7k | 12.8k | 16.0k | 15.1k |
| 500 | 8.5k | 13.3k | 15.4k | 13.7k |

**Hypothetical figures in committed items/s**, not real benchmarks. In this table:

- At 1 worker, B=500 yields the highest throughput.
- At 4 workers, B=200 beats B=500.
- At 8 workers, contention can reduce throughput; adding workers does not guarantee linear scaling.

Causes may be DB WAL/locks, JDBC pools, CPU throttling, or memory pressure; metrics are needed to prove which one rather than guessing from the table. **Hold B fixed when sweeping workers, and hold workers fixed when sweeping B**, then analyze interactions.

### 35.1. Parallel speedup never replaces correctness

```text
speedup(W) = throughput(W) / throughput(1)
parallel_efficiency = speedup(W) / W
```

A setting of B=200, W=4 may have imperfect scaling efficiency while meeting SLAs with low DB lock waits. If B=500, W=8 produces **duplicate business effects** on restart, it is **disqualified** despite faster happy-path throughput.

## 36. Defining configuration selection criteria

A candidate is considered **eligible** only if:

```text
Eligible(B, W) =
    input_snapshot_stable
    AND output_business_correct
    AND job_status_valid
    AND restart_and_redelivery_tests_pass
    AND peak_memory_with_headroom <= approved_budget
    AND p99_chunk_duration <= transaction_timeout_budget
    AND DB_lock_wait <= shared_service_SLO
    AND max_active_DB_connections <= pool_and_server_budget
    AND broker_payload_and_pending_window_within_limits
```

Within `Eligible`, pick strong **committed throughput/cost** with low variance and sufficient headroom for oversized payloads or worker retries. Never select the fastest B if it breaches correctness, memory, or DB SLOs.

### 36.1. Example decision record

| Question | Evidence to store |
| --- | --- |
| Why change the old B? | Commit overhead from profiling/DB counters |
| Why pick the new B? | Median runs, throughput, and tail latency |
| Was worker concurrency tested? | B×W matrix, DB/Hikari/GC charts |
| Is the input production-representative? | Snapshot, payload size distribution, skew |
| What happens on rollback? | Retry/skip/rollback/failure-injection reports |
| Are restarts safe? | `JobInstance` identity, checkpoints, business reconciliation |
| Do timeouts need adjustment? | p99/p99.9 chunk vs. existing timeout + headroom |
| Is there a rollback plan? | Previous config version, canary criteria, restore steps |

Archive raw runs/logs with `git SHA`, `JDK/driver`, DB version, `snapshotId`, `runId`, B, worker count, and timestamp. Never make production decisions from an unattributed chart screenshot lacking run identity.

## 37. Observing commit interval with Micrometer and Prometheus

Spring Batch 5.2 provides timers under `spring.batch.` for jobs, steps, item reads/processes, and chunk writes. The application timer `batch.tuning.chunk.wall` from Section 15 measures chunk duration through commit completion.

Useful metrics to display side by side on a dashboard:

| Metric / source | Meaning |
| --- | --- |
| `spring.batch.step` / framework | Step duration |
| `spring.batch.chunk.write` / framework | Writer chunk processing time |
| `batch.tuning.chunk.wall` / app | Chunk end-to-end callback duration |
| `StepExecution.commitCount` | Batch commit counters |
| `StepExecution.rollbackCount` | Batch rollback counters |
| Hikari active/pending/acquire | JDBC connection pressure |
| PostgreSQL `xact_commit`/locks/WAL | Database transaction overhead |
| JVM GC/cgroup memory | Heap/native overhead |
| Broker ready/unacked/reply age | Remote backlog and reply lag |
| Business committed items/s | Actual output rate of work |

If the Micrometer Prometheus registry exports timer histograms for `batch.tuning.chunk.wall`, illustrative PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_tuning_chunk_wall_seconds_bucket{
      step="importInvoices"
    }[5m])
  )
)
```

This **queries a hypothetical application metric**; verify exact metric names/time series at `/actuator/prometheus`. Histograms need enough samples; large B reduces chunk counts, making p99 across 50 chunks statistically noisy. **Never average per-JVM p95 values**; with classic histograms, aggregate buckets first before computing quantiles.

### 37.1. Alerts must pair progress with duration

A 30s chunk can be completely healthy with a huge B and fast DB; a 3s chunk can be dangerous if transaction timeout=3.5s. Base alerts on **SLA/timeout budgets**, e.g.:

```text
WARN:
  chunk p95 > 70% of transaction budget across multiple windows
  or sustained Hikari pending > 0
  or rollback rate climbs post-deployment

CRITICAL:
  committed throughput drops while in-flight rises
  or OOM/DB lock timeout/retry storm
  or business output mismatch
```

Thresholds are **illustrative** and must be calibrated to payload and production traffic. Never rely on `JobExecution=COMPLETED` alone to declare out-of-transaction side effects accurate.

## 38. Staged rollout: changing B requires canaries and a fallback path

Safe procedure:

1. **Lock configuration pre-deploy:** old/new B, code version, worker count, transaction manager, reader/writer schemas.
2. **Canary on an isolated workload or dedicated partition group with clear ownership**; never let two versions write the same business snapshot without idempotency.
3. **Compare outputs and performance:** committed throughput, job/step duration, chunk p95/p99, memory, DB locks/WAL, rollbacks/skips, and broker lag.
4. **Measurable rollback triggers:** cgroup memory exceeding budget, DB lock waits degrading other apps, abnormal step failures/rollbacks, output mismatches.
5. **Roll back via config/deployment version**, never by mutating fields on a running `Step` bean.
6. **Handle active executions** via lifecycle controls; never casually redeploy/cancel and spin up a new `JobInstance` for the same input before reconciling.

### 38.1. Safe step-change magnitude

Going from B=50 to B=100 is usually less risky than B=50 to B=5000, yet **there is no universal "at most 2x" rule for all jobs**. With massive payloads or sensitive API side effects, even B=50→100 must be re-measured. If the prior B was tiny on simple data, a larger jump can still be justified once benchmarks and failure-injection tests pass.

## 39. Runbook: after raising commit interval, job slows down or rollbacks spike

**Scenario:** a new deployment changes `B=100` to `B=1000` on an 8-worker partitioned job. It starts fast, but 10 minutes later `chunk p99` spikes, DB lock waits and `rollbackCount` climb, and worker connections near exhaustion.

### Step 1 — Freeze further configuration changes

Record code/deployment version, old/new B, input snapshot, identifying `JobParameters`, `JobExecutionId`, active workers/partitions, effective chunk size, DB schema/driver, and incident start time. Do not simultaneously scale worker replicas or timeouts, as that muddies root cause.

### Step 2 — Check committed business throughput

Compare **verified business items/s** and end-to-end `JobExecution` ETA before vs. after, rather than relying on request rates, `readCount`, or message ACKs/s in isolation. If outputs have missing/duplicate IDs, treat this as a **correctness incident**, not purely a performance tuning issue.

### Step 3 — Break down latency by layer

| Signal | Investigation path |
| --- | --- |
| Chunk wall rises while `spring.batch.chunk.write` stays flat | Reader/processor, commit phase, locks, or GC |
| Writer duration and DB lock waits rise | Indexes, lock ordering, long transactions |
| Hikari pending climbs | Long connection hold times or undersized pool |
| Heap/GC climbs with B×workers | DTO retention, chunk buffers, serialization |
| Broker unacked/reply lag grows | Large remote chunk payloads, slow worker processing/ACKs |
| `rollbackCount` climbs under new B | Deadlocks/timeouts and retry amplification |
| Zero new output with low CPU | Threads blocked on DB/API/broker or deadlocked |
| High read rate yet missing output | Reader/filter/skip correctness bug, not optimization |

### Step 4 — Shed load safely at valid boundaries

Throttle new dispatches/admissions, concurrency, or broker prefetch per runbook if downstream is saturated. **Never ACK upstream before work is durable/committed**, never drop pending requests, and never kill worker transactions blindly. To stop a job, use proper Spring Batch lifecycle/graceful shutdown while staying prepared for crash-recovery restarts.

### Step 5 — Execute config rollback

If the new B breaches SLAs, restore the previous deployment/config version **for new executions**. For an execution still `STARTED`, never hot-patch B on the singleton `Step`. If a job is `FAILED/STOPPED`, evaluate restarting the same `JobInstance` while preserving valid reader/partition checkpoints. For orphaned `STARTED` executions, verify the previous owner is no longer writing before metadata recovery.

### Step 6 — Reconcile outputs before closing

Verify business ID sets, checksums/amounts if applicable, `StepExecution` statuses/rollbacks/skips, stale broker replies, and external API outcomes. **An empty queue or `COMPLETED` status does not prove zero duplicate payments**. Close the incident only once business outputs are verified and jobs/workers stabilize on an accepted B.

## 40. Failure injection: 20 test cases after changing B

Run these tests in an **isolated environment** with a stable input snapshot, safely resettable target DB, and production-like broker/worker topology. Never deliberately trigger OOMs, DB deadlocks, or pod kills in production.

| # | Scenario | What to observe | Pass criteria |
| --- | --- | --- | --- |
| 1 | Baseline B=1/10/100/500 | `commitCount`/throughput/DB WAL | Identical outputs |
| 2 | Large B with p99 item payload | Heap/cgroup, GC, chunk p99 | Stays within memory budget |
| 3 | Reader EOF mid-chunk | Writer payload size, final commit | Final items not dropped |
| 4 | Processor filters 20% of items | Read/Filter/Write counters | Accurate unique output keys |
| 5 | Skippable validation error | Skip counts, rollbacks | Only business-approved skips |
| 6 | DB deadlock near end of chunk | Retry/rollback duration | No missing/duplicate DB rows |
| 7 | DB statement timeout at large B | `BatchStatus` and exception | Bounded failure/retries |
| 8 | DB transaction rolled back before commit | Checkpoint/reader state | Restart loses zero work |
| 9 | Process killed right after business commit | `JobRepository` vs. business store | Idempotent replay |
| 10 | `JobExecution` restart with same params | `StepExecution`/`ExecutionContext` | Snapshot intact, zero loss |
| 11 | Changing B on restart in lab | Reader/writer state differences | Do not alter in prod unless PASS |
| 12 | Multi-threaded step (8 threads) | Thread safety, output ordering | Zero races/missing IDs |
| 13 | DB connection pool hits max | Queue/pool waits, throughput | No storm/deadlock |
| 14 | 16 partitions with data skew | Per-partition duration, tail | Complete output and skew visibility |
| 15 | Remote partition worker crash | Child `StepExecution`, broker | Clean partition restart |
| 16 | Remote chunk worker commit-before-ACK | Broker redelivery, business dedupe | Zero duplicate effects |
| 17 | Manager loses reply | Pending requests, correlation | No blind overlapping reassignment |
| 18 | Oversized remote chunk message | Payload size, broker limits | Controlled failure, no OOM |
| 19 | HTTP 429/503 with backoff | Transaction hold time, retry budget | Rate limits and SLA respected |
| 20 | Long run across many `JobInstance`s | Memory/FDs/DB pool, metric cardinality | Zero leaks or queue growth |

### 40.1. Test report template

| Run | B | Active workers | Elapsed | P95 chunk | Peak cgroup memory | Rollbacks | Restart PASS | Business PASS |
| --- | ---: | ---: | --- | --- | --- | --- | --- | --- |
| R1 | 100 | 1 | Measure | Measure | Measure | Measure | PASS/FAIL | PASS/FAIL |
| R2 | 200 | 1 | Measure | Measure | Measure | Measure | PASS/FAIL | PASS/FAIL |
| R3 | 500 | 1 | Measure | Measure | Measure | Measure | PASS/FAIL | PASS/FAIL |
| R4 | 200 | 4 | Measure | Measure | Measure | Measure | PASS/FAIL | PASS/FAIL |
| R5 | 500 | 4 | Measure | Measure | Measure | Measure | PASS/FAIL | PASS/FAIL |

This is a **template to fill with real measurements**, not pre-executed results. Archive raw logs/metrics, input verification data, and acceptance thresholds before comparing candidates.

## 41. Common mistakes when tuning commit interval

| Mistake | Problem | Solution |
| --- | --- | --- |
| "Bigger B is always faster" | Heap/locks/retries grow | Locate knee point via benchmarks |
| "Commit interval equals output rows/commit" | Processor can filter/skip | Distinguish read/write/filter counters |
| "`fetchSize == chunk size` is required" | JDBC fetch differs from transaction boundary | Tune each parameter independently |
| "Large B makes JDBC call the DB once" | Driver/SQL batching behaves separately | Measure actual JDBC/DB operations |
| "`commitCount == ceil(readCount/B)` always" | Retries/skips/EOF/metadata transactions | Inspect `StepExecution` and DB counters |
| "Run B=50 on empty target, B=500 on populated target" | Workload no longer comparable | Reset fixture outside timed window |
| "One fastest run is enough" | JIT/cache/load noise | Warmup, repeats, randomized order |
| "Measure only `ItemWriter.write`" | Ignores reader/processor/commit overhead | Measure chunk wall + DB metrics |
| "`@StepScope` makes readers thread-safe" | Bean is shared within same `StepExecution` | Per-partition readers or explicit guards |
| "Optimal B for 1 thread also wins at 16 threads" | B×concurrency raises resource pressure | Run B×W matrix |
| "Raise B to fix partition skew" | Work distribution remains imbalanced | Fix partition plan/snapshot |
| "Large B does not affect broker message size" | Remote chunking sends oversized payloads | Measure serialized bytes/prefetch |
| "Queue ready=0 means business committed" | Unacked/replies/rollbacks may still exist | Reconcile metadata + output |
| "Add workers to fix DB lock waits" | Amplifies contention | Reduce concurrency/SQL locking |
| "B=1 gives exactly-once external API calls" | DB transaction excludes external API | Idempotency/reconciliation |
| "Checkpoints are always atomic with another DB" | Dual-write failure window | Transaction topology + idempotency |
| "Change B mid-chunk while job is running" | Corrupts runtime state/metadata easily | Versioned config, test per run |
| "Restarting with new `JobParameters` equals restart" | Creates a distinct `JobInstance` | Restart with the exact identity |
| "Raise timeouts indefinitely for large B" | Masks bottlenecks and slows failover | Respect timeout budgets, cut B/locks |
| "`COMPLETED` proves no double charges" | Out-of-transaction external side effects | Check downstream operation ledger |
| "Adding heap fixes everything" | Only postpones OOM/DB contention | Cap B/concurrency, cut retention |
| "No rollback plan needed after tuning" | Slowdowns/OOM on shifting workloads | Canary, guardrails, versioned rollback |

## 42. Self-check questions

**Question 1.** What does `chunk(200, transactionManager)` control in a count-based step?

**Answer:** The policy collecting **up to roughly 200 read input items per chunk** as the commit interval, after which the writer handles valid outputs and the transaction commits; EOF/fault tolerance can make a chunk differ from 200.

**Question 2.** Given 2 million items and B=200 on a clean error-free flow, what is the nominal chunk count?

**Answer:** `ceil(2,000,000/200)=10,000` chunks. Actual `StepExecution.commitCount` must still be verified rather than treating 10,000 as invariant in all cases.

**Question 3.** If the processor filters 25% of 1,000 inputs and B=100, does every writer call necessarily receive 100 outputs?

**Answer:** No. Under uniform distribution, average output is only ~75/chunk and actual counts can vary; inspect `readCount`, `filterCount`, and `writeCount`.

**Question 4.** With `fetchSize=1000` and `chunkSize=200`, must `fetchSize` be changed to 200?

**Answer:** No. `fetchSize` is a driver read-buffering hint while B is the commit interval. Keep `fetchSize` fixed during a single-variable benchmark of B.

**Question 5.** Increasing B from 50→500 cuts estimated chunks by 10x. Does throughput definitely rise 10x?

**Answer:** No. Per-item CPU/I/O cost stays constant; DB/GC/locks/retries and writer batching can outweigh commit-overhead savings.

**Question 6.** B=500 finishes fastest, yet chunk p99 breaches the transaction timeout. Should B=500 be selected?

**Answer:** No if it breaks timeout/recovery budgets; pick among candidates meeting SLAs and correctness, lowering B or fixing the bottleneck.

**Question 7.** How does large B raise rollback impact when the writer fails near the end of a chunk?

**Answer:** More in-transaction work may have to roll back/replay; exact cost and invocation counts depend on retry/skip/buffering policies, not strictly B items every time.

**Question 8.** Why might OOM occur at B=500 with 8 active chunk threads even though single-threaded runs succeeded?

**Answer:** The working set of item buffers scales roughly as `B×activeChunks×itemSize×copyFactor`, on top of JVM baseline, native buffers, and GC headroom.

**Question 9.** Does `@StepScope` instantiate a separate reader per thread in a multi-threaded step?

**Answer:** No—its scope is per `StepExecution`. Sharing stateful readers across threads risks races; use genuinely thread-safe readers or independent partitioning.

**Question 10.** Does changing the commit interval on a remote partitioning manager make `StepExecutionRequest` carry B items?

**Answer:** Not in standard remote partitioning. Requests represent partitions/child `StepExecution`s; B is configured on the worker step.

**Question 11.** Why can B=2000 fail under remote chunking even when the JDBC writer handles 2000 items easily?

**Answer:** Serialized `ChunkRequest` payloads, broker max message limits, prefetch, manager pending windows, GC, and reply timeouts may not tolerate it.

**Question 12.** Suppose B=500, 8 active chunks, 96KiB per item graph, and copy factor 2.5. What is the nominal payload working set?

**Answer:** `8×500×96KiB×2.5≈937.5MiB`, excluding JVM/native/GC/reader buffers.

**Question 13.** If `JobRepository` and the business DB use separate transaction managers, what failure mode can happen?

**Answer:** Business outputs commit while checkpoints go unpersisted; restarts may reprocess items. Idempotency/reconciliation or a unified transaction architecture is needed.

**Question 14.** A worker sends a payment successfully, times out waiting for response, and the chunk rolls back. Does setting B=1 prevent double payment?

**Answer:** No. Payment APIs do not roll back with DB transactions; use stable idempotency keys and verify outcomes with the partner.

**Question 15.** Why avoid jumping B from 200 to 2000 mid-restart without testing?

**Answer:** Reader/writer state, checkpoints/retries, custom `ExecutionContext`, and remote pending chunks may rely on prior boundaries; preserve B for the same `JobInstance` or test specifically.

**Question 16.** When scaling workers from 4 to 8, `commitCount` rises fast while business items/s drops. What should you measure?

**Answer:** DB lock waits/WAL, Hikari pending waits, chunk p95, CPU throttling, rollbacks/retries, and actual committed outputs; concurrency may have saturated the DB.

**Question 17.** A benchmark candidate B=1000 finishes early because the reader skipped 15% of inputs. Can it enter the comparison table?

**Answer:** No. Any run failing output correctness must be marked **INVALID**; fix reader/snapshot/restart behavior before comparing performance.

**Question 18.** Should you pick the largest B if it is only 2% faster while consuming 400MiB extra heap and raising retry time?

**Answer:** Not by default. If the gain sits within benchmark noise or shrinks operational headroom, prefer the smaller B and justify by overall system health.

## 43. Production commit-interval tuning checklist

- [ ] Target parameter is **step commit interval**, not confused with JDBC fetch size, page size, or worker count.
- [ ] Current B, Step/Job names, transaction manager, and baseline results are documented.
- [ ] Immutable input snapshots and sort/reader restart identities are verified.
- [ ] `readCount`, `writeCount`, `filterCount`, and skip/rollback counts are distinguished.
- [ ] Committed business items/s is tracked, not just requests/s or message ACKs.
- [ ] `fetchSize/pageSize`, writer SQL, DB indexes, and pool sizes remain fixed during B sweeps.
- [ ] JVM/heap/CPU and worker/thread/partition concurrency remain fixed during single-variable benchmarks.
- [ ] Candidates run with warmups, repeated iterations, and randomized/balanced order.
- [ ] Target fixtures reset outside timed windows; outputs reconcile after every run.
- [ ] Measured p50/p95/p99 chunk wall duration, DB WAL/fsync, locks, and JDBC pool waits.
- [ ] Measured JVM heap/GC/cgroup memory, accounting for active chunks × B × payload bytes.
- [ ] Knee/plateau region explained from data rather than picking the largest B on intuition.
- [ ] Tested B×workers across projected multi-threaded step/partitioning/remote workloads.
- [ ] Shared state in readers/processors/writers verified for thread safety, ordering, and restartability.
- [ ] Remote chunking verified for broker serialized payload limits, prefetch, and pending requests/replies.
- [ ] Retry/skip/deadlock tests executed with real transaction managers and databases/brokers where needed.
- [ ] Tested crashes before commit, after commit before ACK/reply, and worker/manager restarts.
- [ ] Zero missing business keys or duplicate external side effects across retries/restarts.
- [ ] Tested graceful shutdown/timeout budgets against p99 chunk duration without unbounded timeouts.
- [ ] New B stored with config versioning; never mutate a singleton `Step` mid-run.
- [ ] Canary, SLO alerts, rollback configs, and runbooks for orphaned `STARTED` executions are ready.
- [ ] Hypothetical figures kept separate from real measurements; raw run evidence archived for review.

## 44. References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): item reading, chunk writing, and commits.
- [Spring Batch 5.2 — The Commit Interval](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html): why commit in groups; `chunk(int, transactionManager)` Java API.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): `JobRepository`, transaction managers, and separate-DB notes.
- [Spring Batch 5.2 — StepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/StepBuilder.html): chunk and transaction manager configuration overloads.
- [Spring Batch 5.2 — SimpleStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/SimpleStepBuilder.html): commit interval, `CompletionPolicy`, and `ItemReader`.
- [Spring Batch 5.2 — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/intercepting-execution.html): `ChunkListener` and `StepExecutionListener` callbacks.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close`, `ExecutionContext`, and checkpoints.
- [Spring Batch 5.2 — Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): chunk retries, transient errors, and transaction impact.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and remote processing.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): framework metric names and timers.
- [Spring Framework 6.2 — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max/`queueCapacity`, thread pools.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency histograms and recording.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): computing p95/p99 and aggregating buckets.
- [PostgreSQL — Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): transaction counters, DB waits, WAL/lock metrics.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks/deadlocks and impact of long transactions.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding unacked deliveries when processing chunks via a broker.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACKs/redeliveries and commit-before-ACK failure windows.

**Key takeaway:** **Tuning commit interval** optimizes **commit frequency and work per transaction**, not merely raising item counts sent to a writer. Measure starting from a single thread on a fixed input snapshot, hold other knobs constant, locate the **knee region**, and re-verify B under multi-threaded, partitioned, or remote worker topologies. Promote a new B to production only when **committed throughput improves, memory/locks/GC/timeouts retain headroom, retries/restarts stay accurate, and business outputs have zero gaps or duplicates**. A faster runtime number without checkpoint, idempotency, and failure tests is not yet a safe configuration.
