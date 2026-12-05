# Aggregating Chunk Results in Spring Batch Local Chunking

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed models while preserving transactions, thread safety, retry/restart reliability, and operability. This lesson in the **Local Chunking** chapter explains how to **aggregate chunk results** into reliable step-level or job-wide outcomes.

After this lesson, you will be able to:

- Distinguish **in-chunk** data, `StepExecution` technical counters, and aggregated business metrics.
- Understand how `Chunk`, `StepContribution`, `StepExecution`, and `ExecutionContext` coordinate around transaction boundaries.
- Choose between in-memory aggregation, SQL aggregation, or a dedicated aggregation step after all chunks/partitions complete.
- Identify risks of double-counting during rollback/retry/restart, overwrites under multi-threading, and skew from filtering/skipping.
- Build a local chunking pipeline with unique-key staging followed by aggregation keyed by `runKey`.
- Measure throughput, aggregation cost, and correctness before increasing `chunkSize` or concurrency.

> **Example scope:** Java APIs illustrate Spring Batch **5.2.x**, Spring Framework 6.x, and PostgreSQL. Chunk concepts apply broadly, but interface signatures and builders must be checked against your exact version. Examples separate core concepts from full DataSource, schema, migration, and deployment boilerplate.

## 1. "Chunk Results" Can Mean Three Different Things

Chunk-oriented processing runs in batches: **read → process → write → commit**, repeating until data ends. However, "aggregating chunk results" can mean several things:

| Aggregation type | What you want to know | Where to get reliable numbers |
| --- | --- | --- |
| **Technical (execution)** | How many items/chunks were read, written, filtered, skipped, committed, or rolled back? | `StepExecution`, `JobRepository`, post-commit metrics |
| **Business** | Daily monetary totals, order counts by currency, checksums, or balances? | Committed business/staging tables, `GROUP BY` queries, reducer steps |
| **Orchestration (job/partition)** | Which steps or partitions succeeded, failed, or need retries? | `JobExecution`, child `StepExecution`s, and execution statuses |

These three are not interchangeable. For instance, `writeCount=1000` tells you the framework recorded 1,000 items passed to the writer during step execution—it **does not mean** the target table definitely gained 1,000 new rows: the writer might use UPSERT, `ON CONFLICT DO NOTHING`, or execute side effects that do not map one-to-one to table rows.

Business example: out of 10,000 input transactions, 200 are filtered and 50 failing transactions are skipped per policy; the writer performs an upsert and 40 transactions already existed. In that case:

- The read count recorded by the framework differs from the items received by the writer.
- Items received by the writer differ from newly inserted rows.
- Total amount per currency must follow business rules rather than being inferred from `writeCount`.
- `rollbackCount` or retry counts cannot represent recorded monetary totals.

**The first question** is whether the aggregate is for *job observability*, *business reconciliation*, or *driving downstream decisions*. Required precision dictates where it lives and how it is computed.

## 2. Chunk Lifecycle and Aggregation Timing

```mermaid
sequenceDiagram
    participant S as Chunk-oriented Step
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant DB as DB/Transaction
    participant M as StepExecution / JobRepository
    S->>DB: Begin chunk transaction
    loop Read up to chunkSize items (or until EOF)
        S->>R: read()
        R-->>S: Item or null
        S->>P: process(item)
        P-->>S: Output or null (filter)
    end
    S->>W: write(Chunk<Output>)
    W->>DB: Write business results
    S->>M: Update contribution/checkpoint
    S->>DB: Commit transaction
    DB-->>S: Success or rollback
    Note over S,M: Only committed data forms the basis for durable aggregation
```

The diagram is conceptual; exact callback order, metadata persistence, and transaction mechanics depend on implementations and transaction managers. In Spring Batch 5.x:

- `Chunk<I>` represents the group of items processed/written in a single unit of work.
- `StepContribution` records a chunk's read, write, filter, skip counts, and related exit status.
- `StepExecution` holds **cumulative step counters** and progress state; the framework merges contributions into `StepExecution` at chunk lifecycle boundaries.
- `JobRepository` stores execution metadata for tracking and restarts.
- `ExecutionContext` stores recoverable checkpoint state such as reader position—it is not a distributed atomic accumulator.

Logically, when a chunk fails and its transaction rolls back, that chunk's results **must not count as committed business results**. If the job retries, an item may be `process`ed multiple times even though it is persisted only once.

### From the Java API Perspective

In Spring Batch 5.2, `ItemWriter<T>` receives a `Chunk<? extends T>`; it handles the whole group of output items in the chunk:

```java
public final class LoggingItemWriter implements ItemWriter<String> {
    @Override
    public void write(Chunk<? extends String> chunk) {
        for (String item : chunk) {
            // Write/push item to the appropriate sink.
            // This is not yet proof that the item is durably committed.
        }
    }
}
```

`write(...)` can be re-invoked with overlapping items after rollbacks/retries depending on configuration. Therefore **never add straight into an out-of-transaction global variable** based solely on calls to this method.

## 3. Technical Aggregation with `StepExecution`

Counters exposed by Spring Batch at the `StepExecution` level include:

| Counter | Typical operational meaning | What not to infer |
| --- | --- | --- |
| `readCount` | Items recorded by framework as read during processing | Not necessarily distinct rows in source |
| `writeCount` | Items recorded as passed through writer during step progress | Not necessarily newly inserted rows or monetary sum |
| `filterCount` | Items returned as `null` by processor to drop from output | Not equivalent to error skips |
| `readSkipCount` | Read errors skipped per fault-tolerance config | Not necessarily total read errors encountered |
| `processSkipCount` | Items skipped during processing | Cannot be treated as filtered |
| `writeSkipCount` | Items skipped during writing | Cannot be inferred from SQL return codes |
| `commitCount` | Transaction commits recorded by framework | Not total processed items |
| `rollbackCount` | Rollbacks during execution | Retries may follow rollbacks; cannot infer duplicate items |

Do not apply a rigid formula like `readCount = writeCount + filterCount + skipCount` across every job: skips, retries, rollbacks, and reader/writer semantics can alter how counts behave. Reconciliation must rely on invariants matching the exact pipeline and policies.

### Reading Statistics When the Step Ends

You can use a `StepExecutionListener` to log metadata after the step completes:

```java
@Bean
StepExecutionListener stepStatsLogger() {
    return new StepExecutionListener() {
        @Override
        public ExitStatus afterStep(StepExecution stepExecution) {
            System.out.printf(
                    "step=%s status=%s read=%d write=%d filter=%d " +
                    "readSkip=%d processSkip=%d writeSkip=%d " +
                    "commit=%d rollback=%d%n",
                    stepExecution.getStepName(),
                    stepExecution.getStatus(),
                    stepExecution.getReadCount(),
                    stepExecution.getWriteCount(),
                    stepExecution.getFilterCount(),
                    stepExecution.getReadSkipCount(),
                    stepExecution.getProcessSkipCount(),
                    stepExecution.getWriteSkipCount(),
                    stepExecution.getCommitCount(),
                    stepExecution.getRollbackCount());

            return null; // Keep the computed ExitStatus unchanged.
        }
    };
}
```

Attach the listener to the step via `.listener(stepStatsLogger)` on the step builder. Logs are for observability; if another system needs numbers that survive crashes, query `JobRepository` or business tables once state is durably persisted.

**Note:** `afterStep` can run even when the step ends in failure. Always log `BatchStatus`, `ExitStatus`, step/job identifiers, and run key. A `FAILED` step may still have committed several chunks prior to failing.

## 4. Why You Should Not Accumulate Business Totals in a Singleton

Suppose a processor computes total amount:

```java
@Component
class UnsafeTotalProcessor implements ItemProcessor<Payment, Payment> {
    private BigDecimal total = BigDecimal.ZERO;

    @Override
    public Payment process(Payment payment) {
        total = total.add(payment.amount());
        return payment;
    }
}
```

This design breaks when scaling concurrency for several reasons:

1. A singleton bean has a mutable field; a multi-threaded step or parallel steps can invoke it concurrently, causing lost updates.
2. If the chunk finishes processing yet the writer fails, the total already increased **before rollback**.
3. When Spring Batch retries the same item, the processor re-runs and adds the amount again.
4. Two concurrent `JobExecution`s can add into the same shared field.
5. If the JVM terminates, the in-RAM value is lost with no reliable checkpoint.

Replacing `BigDecimal` with `AtomicReference<BigDecimal>` or `synchronized` locks only patches part of the in-JVM race condition; **it provides no transaction coupling, idempotency, or restartability**.

### Is Local Aggregation Within a Single Call Safe?

You can use a local map to aggregate **within one chunk**:

```java
Map<String, BigDecimal> totals = new HashMap<>();

for (Payment payment : chunk) {
    totals.merge(
            payment.currency(),
            payment.amount(),
            BigDecimal::add);
}
```

Creating a fresh map inside each `write(...)` call avoids shared mutable state. However, it is only a **temporary intermediate calculation**. If you then call an out-of-transaction API to add those totals to an account, a retry can still double-credit. You must persist results within the same transaction or enforce idempotency on publish.

## 5. Three Aggregation Strategies

### 5.1. In-Memory Accumulation (Temporary Values Only, Never Source of Truth)

Suitable when:

- Aggregating temporarily within one chunk solely to reduce calculations or sink calls.
- Collecting telemetry where exact accuracy across crashes is unnecessary and commits/rollbacks are clearly separated.
- All state is strictly isolated to one invocation or a single owner.

Unsuitable when totals must survive restarts, serve accounting/ledger needs, or span multiple JVMs. A `ConcurrentHashMap` does not survive process crashes and is not shared across JVMs.

### 5.2. Aggregating Directly Inside the Chunk Transaction

You can group a chunk's items by business key and write to an aggregate table **using an appropriate transaction**.

Mental flow:

```text
Chunk of 500 payments
    -> chunk map (currency -> totalAmount)
    -> SQL update/insert aggregate table in transaction
    -> commit
```

This reduces update count, yet still requires:

- Concurrency-safe updates, such as atomic SQL increments or optimistic locking.
- Consistently designed transaction boundaries between checkpoint metadata and business data.
- Protection against double-counting on crash replay or when business data and `JobRepository` do not share a transaction.
- Avoiding hot-row contention when many concurrent chunks update the same aggregate key.
- Correction logic if items are skipped/filtered or business rules change.

**Warning:** `UPDATE summary SET total = total + :chunkTotal` may behave cleanly under a single transaction's commit/rollback, but it is **not automatically idempotent** if the same chunk replays after a failure at the commit boundary or an external system retry. Safe replay requires tracking applied contribution identities (by stable work batch) or choosing per-item staging.

### 5.3. Stage Per Item, Then Aggregate in a Subsequent Step

This is usually the easiest option to verify for large workloads requiring **correctness across retries and restarts**:

```mermaid
flowchart TD
    A["Payment source, fixed snapshot"] --> B["Chunk Step: read / normalize"]
    B --> C["Writer: stage by (run_key, payment_id)"]
    C --> D[("Committed payment_stage")]
    D --> J["Barrier: chunk step COMPLETED"]
    J --> E["Aggregation Step: GROUP BY currency"]
    E --> F[("payment_summary")]
    F --> G["Validation & publish"]
```

Each item is written under a **unique business key**. If an item retries, unique constraints or conditional upserts keep the writer safe. Once the chunk step succeeds, the aggregation step sums from **committed data**, not from in-RAM processor calls.

Pros: easy restarts, easy reconciliation, clean separation between raw data and summaries. Trade-offs: extra staging I/O, storage, an SQL aggregation step, and cleanup after safe publishing.

## 6. Java/SQL Example: Chunk Staging Followed by Result Aggregation

Problem: process transactions for day D; each payment has an ID, currency, and amount. The job must output **transaction count** and **total amount** per currency for a run identified by `runKey`. All business operations must prevent duplicates under chunk retries or job restarts.

### 6.1. Staging and Summary Schema

PostgreSQL example:

```sql
CREATE TABLE payment_stage (
    run_key       varchar(100)  NOT NULL,
    payment_id    bigint        NOT NULL,
    currency      varchar(3)    NOT NULL,
    net_amount    numeric(20,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);

CREATE TABLE payment_summary (
    run_key       varchar(100)  NOT NULL,
    currency      varchar(3)    NOT NULL,
    payment_count bigint        NOT NULL,
    net_total     numeric(24,2) NOT NULL,
    PRIMARY KEY (run_key, currency)
);

CREATE INDEX idx_payment_stage_currency
    ON payment_stage (run_key, currency);
```

Both tables are keyed by `run_key` so **different `JobExecution`s never mix data**. In production, `runKey` should identify one logical run stably across restarts of the same `JobInstance`; if the same run key is deliberately reprocessed, define an explicit staging cleanup/recreation policy.

### 6.2. Immutable Item DTOs and Pure Processor

```java
public record Payment(
        long id,
        String currency,
        BigDecimal amount) {}

public record StagedPayment(
        String runKey,
        long paymentId,
        String currency,
        BigDecimal netAmount) {}

@Bean("stagePaymentProcessor")
@StepScope
ItemProcessor<Payment, StagedPayment> stagePaymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return input -> {
        String currency =
                input.currency().trim().toUpperCase(Locale.ROOT);
        BigDecimal amount =
                input.amount().setScale(2, RoundingMode.HALF_EVEN);

        return new StagedPayment(
                runKey, input.id(), currency, amount);
    };
}
```

The processor does not add into a `total` field. It only produces output for one item; if recomputed after a rollback, the same input and `runKey` yield the same result.

**Business assumption:** The example only normalizes amount/currency for illustration. Rounding, sign rules, duplicates, and fees must be defined by your domain; do not adopt this snippet as real accounting rules.

### 6.3. Writer with Deduplication Key

```java
@Bean("paymentStageWriter")
JdbcBatchItemWriter<StagedPayment> paymentStageWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<StagedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO payment_stage
                    (run_key, payment_id, currency, net_amount)
                VALUES
                    (:runKey, :paymentId, :currency, :netAmount)
                ON CONFLICT (run_key, payment_id)
                DO UPDATE SET
                    currency = EXCLUDED.currency,
                    net_amount = EXCLUDED.net_amount
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("runKey", item.runKey())
                    .addValue("paymentId", item.paymentId())
                    .addValue("currency", item.currency())
                    .addValue("netAmount", item.netAmount()))
            .build();
}
```

UPSERT persists one final row per `(runKey, paymentId)` even if an item is reprocessed. If inputs can mutate between runs, results can be overwritten by newer values; to preserve correctness, freeze a snapshot and define update rules. In banking/finance, idempotency may also require a business version in addition to payment ID.

This writer assumes the same `DataSource`/transaction manager as the step; if `JobRepository` and business tables live under different transaction managers, you cannot assume atomic cross-store commits. Idempotent design enables recovery when metadata and sink diverge.

### 6.4. Chunk Step

```java
@Bean("stagePaymentsStep")
Step stagePaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentReader") ItemReader<Payment> paymentReader,
        @Qualifier("stagePaymentProcessor")
        ItemProcessor<Payment, StagedPayment> processor,
        @Qualifier("paymentStageWriter")
        ItemWriter<StagedPayment> writer) {

    return new StepBuilder("stagePayments", jobRepository)
            .<Payment, StagedPayment>chunk(500, transactionManager)
            .reader(paymentReader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`paymentReader` is an application-supplied reader. It must select the proper dataset by `businessDate`/snapshot, sort by a stable key when paging, and support checkpoints if restarts are needed. `chunk(500)` is the maximum item count per transaction in this example, **not** the number of parallel workers.

### 6.5. Aggregation Step After Chunk Step `COMPLETED`

Create a Tasklet that aggregates from committed staging rows:

```java
@Bean("aggregatePaymentsTasklet")
@StepScope
Tasklet aggregatePaymentsTasklet(
        NamedParameterJdbcTemplate jdbc,
        @Value("#{jobParameters['runKey']}") String runKey) {

    return (contribution, chunkContext) -> {
        Map<String, ?> params = Map.of("runKey", runKey);

        jdbc.update("""
            DELETE FROM payment_summary
            WHERE run_key = :runKey
            """, params);

        jdbc.update("""
            INSERT INTO payment_summary
                (run_key, currency, payment_count, net_total)
            SELECT run_key, currency, COUNT(*), SUM(net_amount)
            FROM payment_stage
            WHERE run_key = :runKey
            GROUP BY run_key, currency
            """, params);

        return RepeatStatus.FINISHED;
    };
}

@Bean("aggregatePaymentsStep")
Step aggregatePaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("aggregatePaymentsTasklet") Tasklet tasklet) {

    return new StepBuilder("aggregatePayments", jobRepository)
            .tasklet(tasklet, transactionManager)
            .build();
}
```

`DELETE` and `INSERT` must execute **within the same transaction on the same DataSource** so a partial summary is never left behind if aggregation fails. If summaries live in another datastore, use a publish/version/manifest pattern. When only one job writes a given `runKey` at a time, these two statements are safely re-runnable; **never let two `JobExecution`s with the same run key aggregate concurrently** without coordination locks.

`SUM(net_amount)` sums only staged items. If zero rows is a valid dataset, define expected behavior when `GROUP BY` returns empty. If reports must list currencies with zero totals even with no transactions, join from a currency dimension table using `LEFT JOIN`.

### 6.6. Wiring the Orchestration Flow

```java
@Bean
Job paymentsAggregationJob(
        JobRepository jobRepository,
        @Qualifier("stagePaymentsStep") Step stageStep,
        @Qualifier("aggregatePaymentsStep") Step aggregateStep) {

    return new JobBuilder("paymentsAggregationJob", jobRepository)
            .start(stageStep)
            .next(aggregateStep)
            .build();
}
```

In the default linear flow, the aggregation step runs only after the staging step succeeds. If you add custom `on("*")` transitions or special exit branches, verify that aggregation never runs over incomplete data.

> **Completeness level:** Code demonstrates chunk/aggregation semantics; running it requires Java imports, `paymentReader`, `DataSource`, `NamedParameterJdbcTemplate`, `JobRepository`, `PlatformTransactionManager`, schemas, and app config. Infrastructure details do not change the principle: durable staging writer first, then a separate step aggregating committed data.

## 7. Aggregating Results Across Chunks, Steps, and Partitions

### Sequential Chunks in One Step

In a sequential step, Spring Batch accumulates processed chunk metadata into `StepExecution`. Business summaries can be computed from target results once the step finishes.

### Multi-Threaded Step

When attaching a `TaskExecutor` to a chunk-oriented step, multiple chunks can run concurrently inside **the same `StepExecution`**. At this point:

- Stateless processors and local variables are the safer choice.
- Never use a singleton `HashMap` accumulator or increment `BigDecimal total` inside the processor.
- `@StepScope` binds to a `StepExecution` and **does not** guarantee a separate reader/writer instance per thread.
- Chunks can finish out of read order; checkpoints and ordering must be explicitly tested.
- Chunks updating the same summary row can hit lock contention; item-keyed staging followed by post-barrier aggregation is easier to operate.

### Partitioning

In partitioning, each partition owns a **separate `StepExecution`**. The manager can use `TaskExecutorPartitionHandler` or a remote handler to await workers, though completion names and timestamps have no guaranteed order. Once the **manager partition step succeeds**, an aggregation step can read shared staging by `runKey` and compute totals.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P0["Worker partition-0 -> staging"]
    M --> P1["Worker partition-1 -> staging"]
    M --> P2["Worker partition-2 -> staging"]
    P0 --> B["Barrier: manager COMPLETED"]
    P1 --> B
    P2 --> B
    B --> A["Aggregation Step: GROUP BY runKey / currency"]
    A --> S["Summary / Publish"]
```

To aggregate **technical metrics** across partitions, fetch child `StepExecution`s for the `JobInstance`/`JobExecution` via `JobRepository`/`JobExplorer`, check for retried partitions or multiple executions, and select the appropriate completed executions. Never sum all historical rows blindly, or a re-run partition will be double-counted.

### Parallel Steps

Two independent flows can write to two separate staging tables. Place the aggregate/join step after the split once both branches reach their expected status; avoid having both flows mutate a shared accumulator in `JobExecutionContext`.

### Remote Chunking Is a Different Model

In **remote chunking**, the manager reads/splits chunks and sends payloads to workers over messaging; it may require reply handlers and correlation to track processed chunks. **Local chunking** in this lesson runs inside the worker step's process and transactions; `StepContribution` or SQL aggregation is **not** a Spring Integration reply aggregator. Do not confuse business aggregation with messaging-layer reply aggregation.

## 8. How Do Retries, Rollbacks, and Restarts Corrupt Totals?

Consider a chunk of 100 payments:

1. Processor calculates an interim total of 1,000,000 VND.
2. Writer writes 80 payments and hits a deadlock; transaction rolls back.
3. Spring Batch may retry/re-read depending on fault-tolerance policy and reader state.
4. Processor recalculates the same 100 payments; the retry writes cleanly and commits.

If 1,000,000 was added to a singleton accumulator **on the first processor pass** and added again on retry, the in-RAM total is wrong even though the DB holds only 100 payments. Using staging keyed by `(runKey, paymentId)` and running `SUM` after the stage step succeeds ensures totals match committed data.

| Scenario | Common aggregation bug | Preventive design |
| --- | --- | --- |
| Chunk rolls back then retries | Processor counter already incremented before rollback | Aggregate from committed DB data or transactional contributions |
| Job stops mid-run | In-RAM accumulators vanish | Durable staging and checkpoints |
| Restarting the same `JobInstance` | Already-completed chunks/partitions may not re-run | Keep staging data and `runKey` stable |
| Writer upserts existing records | `writeCount` can exceed newly inserted rows | Reconcile by business keys |
| Source data mutates | Same ID carries a new amount after restart | Snapshot/watermark and versioning policy |
| Two jobs share an accumulator | Run metrics bleed together | Separate run keys; zero per-run state in singletons |
| Remote redelivery | Same chunk/message runs again | Item-level idempotency, message correlation, durable state |
| Publishing while a worker is still running | Reports miss data | Manager/flow barriers and pre-publish validation |

### Is Aggregating by Chunk ID Enough?

If using a table `chunk_summary(run_key, chunk_id, total)`, you must ensure `chunk_id` is **stable across retries and restarts**, identifies the exact item set, and writes contributions with clear transaction/idempotency rules. Chunks may be re-formed with different boundaries when data or paging shifts; generating a fresh UUID on every writer call **does not** prevent double-counting.

For systems demanding high accuracy, staging by **business item key** and aggregating afterward is usually simpler than inventing durable chunk identifiers.

## 9. Avoid Sharing Mutable Accumulators Across Threads

### Wrong: Using a Singleton Map

```java
@Component
class UnsafeAccumulator {
    private final Map<String, BigDecimal> totals = new HashMap<>();

    void add(String currency, BigDecimal amount) {
        totals.merge(currency, amount, BigDecimal::add);
    }
}
```

`HashMap` is not thread-safe, and this merge can lose updates under concurrent calls. Using `ConcurrentHashMap.merge` or locks prevents some races, yet results still do not roll back with transactions and vanish on process crashes.

### Better: Immutable Items and Post-Commit Aggregation

```java
public record NormalizedPayment(
        String runKey,
        long id,
        String currency,
        BigDecimal netAmount) {}

ItemProcessor<Payment, NormalizedPayment> processor = payment -> {
    BigDecimal normalized =
            payment.amount().setScale(2, RoundingMode.HALF_EVEN);
    return new NormalizedPayment(
            "example-run", payment.id(), payment.currency(), normalized);
};
```

This processor shows a pure transformation; in a real application, bind `runKey` from `JobParameters` instead of hard-coding it. Workers process items concurrently without touching shared mutable totals.

**Note:** Java records are shallowly immutable: if a record holds a reference to a mutable list/map, its contents can still be mutated. Audit field ownership carefully.

## 10. When Should You Aggregate Directly Per Chunk?

Staging-then-aggregating is easy to verify, though it adds I/O. At extreme scale, a workload may only need totals across a few dimensions. In that case, **per-chunk pre-aggregation** is viable provided these conditions hold:

1. The combination operator is associative (such as sum and count); to ease parallelism, avoid order dependence.
2. Business semantics are clear: precision, rounding, duplicates, filters/skips, and invalid cases.
3. A chunk's contribution is applied **atomically** with business state or carries an idempotency key preventing double application on replay.
4. Hundreds of workers updating one hot summary row do not create a new lock bottleneck.
5. Final results are validated against source/target invariants and can be recomputed on error.
6. Applied partitions/chunks are tracked explicitly instead of inferred from chunk completion order.

For example, a 500-item chunk might collapse into at most 10 rows per currency before writing. Still, measure whether replacing 500 inserts with 10 updates is truly faster when concurrent updates contend on the same summary rows.

### Which Operations Support Parallel Aggregation?

| Operation | Can combine per-chunk results? | Conditions |
| --- | --- | --- |
| `COUNT` | Yes | Consistent valid-item definition, no duplicate processing |
| `SUM` | Yes | Proper numeric precision and rounding; decimal recommended for money |
| `MIN/MAX` | Yes | Consistent ordering comparison and explicit null handling |
| `AVG` | Yes via `(sum, count)` | Never take a simple average of differently sized chunk averages |
| `DISTINCT COUNT` | Requires special structures or merging | Same key across chunks gets double-counted if counts are simply summed |
| Percentile `p95` | Cannot average chunk p95s | Requires full distribution or sketch algorithms with error bounds |
| Order-dependent event effects | Usually cannot reorder arbitrarily | Requires sequence/ordering per business key |

**Average example:** Chunk A has 10 transactions averaging 100; chunk B has 90 transactions averaging 200. The overall average is `(10×100 + 90×200) / 100 = 190`, not `(100 + 200) / 2 = 150`. When pre-aggregating, store `sum` and `count` and compute `avg = sum / count` at the final step.

## 11. Measuring Performance and Operating Aggregation

A pipeline can speed up chunk processing yet stall during aggregation. Measure end-to-end rather than timing workers alone.

| Signal | Interpretation | Action |
| --- | --- | --- |
| Chunk step fast, aggregate step slow | `GROUP BY` query is the bottleneck | Index `(run_key, group_key)`, inspect SQL plan, use incremental aggregation where safe |
| Low worker CPU, saturated DB pool | I/O or DB locks cap throughput | Lower concurrency, optimize batch SQL and pool sizing |
| Frequent rollbacks and retries | Lock/TX errors; overcounting if using RAM | Shrink TX scope, cap retries, verify idempotency |
| One currency/key is extremely hot | Concurrent aggregate updates contend on one row | Stage or keep partition-local totals, then merge |
| Summary count mismatches stage count | Filter, duplicate, snapshot, or aggregation bug | Query by run key and reconcile by business key |
| Total latency rises after raising chunk size | Long transactions, locks, and high memory usage | Test smaller chunk sizes and measure commit latency |
| Metadata DB load increases | Too many commits/steps/partitions or polling | Tune chunk size, concurrency, and grid size with benchmarks |

### Minimum Metrics

- `JobExecution`/`StepExecution` status, end-to-end duration, and aggregation step duration.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, and `rollbackCount` per step.
- Total staging rows, distinct business keys, and summary totals per run key and currency.
- DB query latency, row lock waits, active/pending pool connections, index scans, and temp disk spills.
- CPU, GC, worker concurrency, and skew between slowest and fastest partitions.

To avoid high-cardinality metrics, do not put every `paymentId` or `StepExecutionId` into time-series tags. Keep granular IDs in logs/traces searchable by run key when needed.

## 12. Testing Aggregation Under Retries, Restarts, and Concurrency

A minimum test suite should cover:

1. **Happy path:** on a small dataset with known answers, verify `COUNT`, `SUM`, and staging/summary row counts per currency.
2. **Filter:** processor returns `null` for invalid items per rule; verify `filterCount` and that summaries include only accepted items.
3. **Skip:** trigger a skippable error per policy; confirm skipped items are excluded from business totals.
4. **Rollback/retry:** inject a transient error mid-chunk write; after retry, confirm summaries do not double-count.
5. **Restart:** stop the job after several committed chunks and restart with the same identifying `JobParameters`; final results must match a single clean run.
6. **Concurrency:** run a multi-threaded step or partitioning with rising thread counts; summaries must remain invariant regardless of chunk completion order.
7. **Two concurrent runs:** use distinct run keys; staging and summary rows remain completely isolated.
8. **Rerun aggregation step:** re-execute the aggregate tasklet for the same run key; outputs remain identical without compounding.
9. **Mutating inputs:** insert/update source rows while the job runs; verify snapshot/watermark preserves the contracted item set.
10. **Heavy load:** measure p95/p99 chunk duration, staging insert rate, and `GROUP BY` time; inspect DB pool, deadlocks, and temp disk usage.

### Simple Reconciliation SQL

```sql
-- Totals from stage (source of truth for the logical run).
SELECT currency,
       COUNT(*) AS expected_count,
       SUM(net_amount) AS expected_total
FROM payment_stage
WHERE run_key = :runKey
GROUP BY currency
ORDER BY currency;

-- Aggregated results.
SELECT currency, payment_count, net_total
FROM payment_summary
WHERE run_key = :runKey
ORDER BY currency;
```

Both result sets must match by currency, scale, and rounding rules. In production, also verify expected source record totals, approved filters/skips, job status, and late-arriving data checks before publishing.

## 13. Decision Matrix for Choosing an Aggregation Approach

| Need | Preferred design | Trade-off |
| --- | --- | --- |
| Track only step read/write/commit/rollback progress | `StepExecution`, `JobRepository`, and metrics | Does not directly represent monetary totals or new inserts |
| Temporarily group items in one chunk to optimize writer | Local map inside `write(Chunk)` | Still requires transactional/idempotent persistence |
| Monetary totals/metrics must survive restarts accurately | Unique per-item staging → aggregation step | Higher I/O and storage |
| Multiple distributed partitions, one final output | Staging by `runKey` + aggregation step after manager success | Requires barrier and publish orchestration |
| Few groups and DB supports atomic updates | Pre-aggregate with idempotent applied keys/records | Hot keys and retry/replay complexity |
| Aggregate report across two independent flows | Join/synchronization followed by aggregation | Must verify both flows succeeded validly |
| Approximate telemetry statistics | Meter/`LongAdder` at appropriate scope | Never use for accounting totals |
| Rolling aggregation by event time | Stream/event pipeline with watermarks and state store | Different model from batch chunk completion; design separately |

### Production Checklist

- [ ] Clearly separated technical vs. business aggregation; for business metrics, defined included items and grouping keys.
- [ ] Ensured reader/processor/writer do not misuse singleton mutable accumulators.
- [ ] Per-item computation is deterministic for a given snapshot/run key and business rules.
- [ ] Writer has proper transactions and idempotency when chunks roll back or re-run.
- [ ] Never equate `writeCount` with newly inserted rows when writers upsert, skip, or perform side effects.
- [ ] Enforced a **committed** barrier before aggregating and publishing; never publish on failed jobs/partitions.
- [ ] If pre-aggregating per chunk, contributions carry durable identity or commit atomically by design.
- [ ] Re-running the aggregation step with the same run key yields identical output without compounding.
- [ ] Protected against two `JobExecution`s mutating the same run key concurrently if disallowed.
- [ ] Tested duplicates, filters, skips, rollbacks, restarts, out-of-order chunk completions, and high load.
- [ ] Measured aggregation step cost, SQL execution plans, and DB pool usage to size architecture to real resources.

## References

- [Spring Batch Reference — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): reader/processor/writer, chunks, and commits.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): transitioning to an aggregation step after prior steps complete.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and resources.
- [Spring Batch 5.2.x API — StepContribution](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepContribution.html): contribution counts within a chunk execution.
- [Spring Batch 5.2.x API — StepExecution](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html): cumulative statistics, status, and metadata.
- [Spring Batch 5.2.x API — Chunk](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/Chunk.html): group of items passed between components.

**Takeaway:** **Aggregating chunk results** operates on two layers: Spring Batch provides metadata to track execution progress, while business figures must be aggregated from reliable results anchored at transaction boundaries. For large jobs with retries, restarts, or concurrency, the easiest approach to verify is **idempotent writer → staging by business key → aggregation step after all required work succeeds**. Whenever optimizing with per-chunk pre-aggregation, solve transactions, double-counting prevention, and resource contention first.
