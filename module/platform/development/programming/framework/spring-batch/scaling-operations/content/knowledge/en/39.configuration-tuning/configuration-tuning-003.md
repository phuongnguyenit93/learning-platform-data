# Tuning Chunk Size in Spring Batch: Balancing Throughput, Transactions, and Recoverability

## 1. Why is chunk size a critical performance parameter?

A Spring Batch job needs to ingest 20 million rows from PostgreSQL, normalize them, and write them to a target table. With `chunkSize=10`, the job spends a huge amount of time starting and committing transactions. The operations team changes it to `chunkSize=10_000` and sees throughput rise initially, but whenever bad data appears, the entire chunk rolls back; memory grows, locks are held for a long time, and post-incident restarts become unpredictable. Adding more workers may not cure this.

**Chunk size** (often called the **commit interval**) is the number of items a chunk-oriented `Step` intends to collect across reads to process and write **within one transaction boundary** before starting the next chunk. It governs the trade-off among:

- Transaction and checkpoint overhead relative to the number of items processed.
- Volume of data/objects retained in memory for a single chunk.
- Connection hold time, lock duration, and transaction/WAL/redo size.
- Latency before progress is durably committed, plus rollback/retry risk.
- Recovery time after a crash, and concurrency pressure when multiple workers/partitions run simultaneously.

There is no single "optimal chunk size for every job." The right value depends on the reader, processor, writer, database, data characteristics, SLA, and scaling topology.

This lesson belongs to the **Configuration Tuning** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data workloads via **multi-threaded steps, parallel steps, partitioning, and distributed processing**, along with measuring bottlenecks, ensuring thread safety, retry/restart behavior, and operating within real resource limits. Therefore, tuning chunk size must consider **data correctness and restartability** alongside processing speed.

### Learning objectives

After this lesson, you will be able to:

1. Explain how `chunk(n, transactionManager)` executes read/process/write/commit phases.
2. Distinguish **configured chunk size**, read count, processor output count, write count, and actual transaction count.
3. Analyze per-chunk fixed overhead and the risks of chunks that are too small or too large.
4. Choose an initial test range based on memory, transaction latency, error rate, and concurrency.
5. Configure Spring Batch 5.2, test multiple sizes against a consistent workload, and read metadata/metrics to decide.
6. Understand impacts on fault tolerance, JDBC batching, JMS/remote chunking, partitioning, and checkpoint/restart.
7. Build a safe tuning workflow that can be deployed, monitored, and rolled back.

> **Version scope:** main examples use **Spring Batch 5.2.x**, Spring Boot 3.x, Spring Framework 6.x, and Java 17+, with PostgreSQL as the DB example. The principles apply across RDBMS engines, though commit costs, statement limits, and driver batching depend on the system. Numerical figures in this article are **assumptions for calculation purposes**; always benchmark on real workloads.

## 2. How does chunk-oriented processing work?

In Spring Batch, `ItemReader` reads items one by one, `ItemProcessor` optionally transforms/filters them, and `ItemWriter` receives a `Chunk` to write. The Step manages starting and committing transactions via the configured `PlatformTransactionManager`.

### 2.1. Normal flow

```mermaid
flowchart TD
    A["BEGIN chunk transaction"] --> B["ItemReader.read()"]
    B --> C{"Input exhausted or commit interval reached?"}
    C -->|"No"| D["ItemProcessor.process(item)"]
    D --> E{"Processor returns null?"}
    E -->|"Yes"| F["Filtered: omit item from writer"]
    E -->|"No"| G["Add output to Chunk"]
    F --> B
    G --> B
    C -->|"Threshold reached or EOF"| H["ItemWriter.write(Chunk)"]
    H --> I["Checkpoint/update StepExecution, ExecutionContext per framework"]
    I --> J{"COMMIT succeeded?"}
    J -->|"Yes"| K["Start next chunk if work remains"]
    J -->|"No"| L["ROLLBACK → retry/skip/fail per policy"]
    L --> M["Recover, fail, or restart"]
```

This diagram illustrates the **normal path**, not every callback or internal ordering of a fault-tolerant step. Spring Batch may run certain callbacks/checkpoints inside the transaction and has specific semantics on rollback; do not rely on this diagram to build a custom transaction coordinator.

With the configuration:

```java
new StepBuilder("importOrdersStep", jobRepository)
        .<RawOrder, NormalizedOrder>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
```

`chunk(100, transactionManager)` means the step uses a **commit interval of 100** with the specified transaction manager. In a typical chunk, the framework collects up to roughly 100 input items to process and passes the unfiltered results to the writer. Once the writer completes, the transaction commits according to the step contract.

### 2.2. "Chunk size = 100" does not mean the writer always writes 100 DB rows

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Configured commit interval** | Threshold configured in `chunk(100, ...)` | 100 |
| **Read count** | Successful items from reader recorded by Batch | 100 |
| **Filter count** | Processor returns `null`, excluded from writer | 15 |
| **Writer item count** | Remaining output items passed to writer per chunk | Roughly 85 |
| **SQL affected rows** | DB rows actually inserted/updated/deleted | Could be 0, 85, or more |
| **Business effects** | Committed business effects (e.g., unique payments) | Must reconcile separately |

If the processor filters out 15 items, the writer may receive 85 output items even though chunk size is 100. If the writer uses `UPSERT`, one item may touch multiple tables or be a no-op due to idempotency. If the reader hits end-of-input at the end of the step, the final chunk can be smaller than 100. In fault-tolerant mode, skips/retries/rollbacks can trigger additional writer invocations and transactions.

**Do not infer `WRITE_COUNT = rows affected`, nor treat `COMMIT_COUNT = ceil(READ_COUNT/chunkSize)` as an absolute identity.** Empty transactions, trailing chunks, errors, retries, skips, restarts, and metadata steps can all cause actual counters to diverge from the ideal model.

### 2.3. Example chunk count under ideal conditions

Suppose `N=1_000_000` items, with zero filters/skips/retries/errors and standard reader/writer behavior:

\[
n_{\mathrm{chunks}} \approx \left\lceil \frac{N}{C} \right\rceil
\]

Where `C` is the commit interval. With `C=100`, there are roughly 10,000 chunks; with `C=1,000`, roughly 1,000 chunks.

**This calculates ideal business chunks**, not an exact prediction of `BATCH_STEP_EXECUTION.COMMIT_COUNT`. Never optimize solely to shrink a metadata counter without measuring latency, rollbacks, and memory.

## 3. Transaction overhead: why are tiny chunks usually slow?

Each chunk does more than process items; it also incurs fixed overhead:

- Starting/ending the transaction, committing the log, and potentially fsyncing WAL/redo.
- Preparing/invoking the writer, database/network round-trips, or file writes.
- Updating `StepExecution`, `ExecutionContext`, and related callbacks.
- Locking, tracing/logging, and instrumentation overhead.

A simple model for one worker:

\[
T(C) \approx
T_{\mathrm{fixed}}
+ C\,T_{\mathrm{perItem}}
+ T_{\mathrm{variable}}(C)
\]

`T_fixed` is the fixed per-chunk cost; `T_perItem` is the average per-item cost; `T_variable(C)` captures nonlinear effects from batching, DB locks, GC, buffers, compression, and other factors.

Ideal single-worker throughput ignoring nonlinear terms:

\[
R(C) \approx \frac{C}{T_{\mathrm{fixed}} + C T_{\mathrm{perItem}}}
\]

As `C` grows from 1 to 100, fixed overhead is amortized across more items, so throughput can rise noticeably. However, these gains **diminish**, and beyond a certain threshold the nonlinear term dominates.

### 3.1. Illustrative calculation table

Assume **purely hypothetically**:

- Each commit and metadata/writer call incurs a fixed cost of **8 ms**.
- Average processing cost per item is **0.2 ms**.
- Zero DB lock contention, retries, network variance, or memory pressure.

| Chunk size | Fixed + per-item time/chunk | Ideal single-worker throughput |
| ---: | ---: | ---: |
| 1 | 8.2 ms | ≈ 122 items/s |
| 10 | 10 ms | ≈ 1,000 items/s |
| 50 | 18 ms | ≈ 2,778 items/s |
| 100 | 28 ms | ≈ 3,571 items/s |
| 500 | 108 ms | ≈ 4,630 items/s |
| 1,000 | 208 ms | ≈ 4,808 items/s |

Increasing from 100 to 500 produces a noticeable gain in this model; raising further to 1,000 yields much smaller returns. **Do not treat these numbers as production forecasts:** many JDBC writers and databases have nonlinear batching/transaction costs, and readers/processors may do most of their work outside the DB.

### 3.2. When chunk size 1 can still be right

`chunk(1, ...)` gives each item a relatively small transaction. It can make sense when:

- Each operation is very heavy with individual side effects requiring fast feedback.
- Lock hold duration must be minimized.
- Business boundaries require per-item commits.
- Error rates are high and rolling back a large chunk is too costly.
- The workload is small or latency matters more than throughput.

The issue is not that chunk size 1 is always wrong, but rather **understanding and accepting the corresponding transaction cost**.

## 4. Oversized chunks: memory, DB locks, and rollback time

A large chunk reduces commit count but **increases the amount of uncommitted work inside a single transaction**.

### 4.1. Memory per item and concurrency

During a chunk, the framework may hold references to inputs, processor outputs, chunk metadata, and buffers held by individual readers/writers. Estimate:

\[
M_{\mathrm{chunk}} \approx C \times S_{\mathrm{retained}} +
M_{\mathrm{framework}} + M_{\mathrm{writer}}
\]

Where `S_retained` is the **actual live heap object-graph size per item**, not merely the disk byte size of one record. If each item plus its output retains ~8 KiB of live objects, `C=5_000` can allocate ~39 MiB of retained memory **for chunk data alone**, excluding buffers, threads, Hibernate sessions, and JVM overhead.

With multiple worker chunks running concurrently:

\[
M_{\mathrm{inflight}} \approx
P\times C\times S_{\mathrm{retained}}
\]

`P` is the number of **truly concurrent** chunks across the process (not necessarily equal to `gridSize`). If `P=8` and each chunk needs 39 MiB, item collections alone can occupy roughly 312 MiB of heap. Add JMS serialization copies or a JPA persistence context, and memory climbs higher.

### 4.2. Long-held transactions and locks

A large chunk can:

- Hold row locks longer, blocking web/API transactions or other workers.
- Generate large WAL/redo volumes, flush bursts, and replication lag.
- Increase MVCC/vacuum pressure in PostgreSQL or undo pressure in other DBs.
- Raise the risk of hitting `statement_timeout`, `lock_timeout`, transaction size limits, or message payload limits.
- Prolong failover/recovery time because more work lacks committed checkpoints.

**Increasing chunk size does not mean the JDBC driver automatically batches SQL more efficiently.** If a writer runs 1,000 SQL statements sequentially, it may still incur many round-trips; evaluate `JdbcBatchItemWriter`/`JdbcTemplate.batchUpdate`, prepared statement reuse, and driver settings.

### 4.3. How expensive is a rollback?

If an error occurs near the end of a chunk, all DB writes **participating in that chunk transaction** roll back. With `C=1_000`, 999 already-processed items may need to be reprocessed; with `C=50`, the maximum in-flight work lost is usually much smaller.

A rough model when per-item error probability is `p` and errors are independent:

\[
P(\text{chunk has at least one error}) = 1-(1-p)^C
\]

For instance, with `p=0.001` (0.1%), `C=100` gives roughly a 9.5% probability that a chunk contains at least one error; `C=1,000` gives roughly 63.2%. This is only a **highly idealized** statistical model, not the exact probability that a transaction will roll back: retry/skip policies, transient errors, and correlation across records alter actual outcomes.

**Do not use chunk size as the primary mechanism for handling bad data.** You need data validation, proper skip/retry policies, idempotency, and ways to isolate poison records.

### 4.4. Large chunks can create false optimization

A benchmark measuring only **items/s with zero errors** naturally favors large chunks. Production involves retries, lock contention, broker redeliveries, and crashes; **useful throughput** must subtract downtime/recovery and replayed items.

A configuration that runs 20% faster under clean conditions but turns every failure into 10 minutes of extra recovery can perform worse against full-day SLAs. Measure **total job completion time, chunk p95/p99 latency, and recovery speed**.

## 5. Configuring chunk size in Spring Batch 5.2

### 5.1. Basic Java configuration

```java
// ImportStepConfig.java
package example.batch.tuning;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ImportStepConfig {

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            @Qualifier("businessTransactionManager")
            PlatformTransactionManager businessTransactionManager,
            @Qualifier("rawOrderReader")
            ItemReader<RawOrder> reader,
            @Qualifier("normalizeOrderProcessor")
            ItemProcessor<RawOrder, NormalizedOrder> processor,
            @Qualifier("normalizedOrderWriter")
            ItemWriter<NormalizedOrder> writer,
            @Value("${app.batch.import.chunk-size:100}") int chunkSize) {

        if (chunkSize < 1) {
            throw new IllegalArgumentException("chunk-size must be >= 1");
        }

        return new StepBuilder("importOrdersStep", jobRepository)
                .<RawOrder, NormalizedOrder>chunk(
                        chunkSize, businessTransactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .build();
    }
}
```

`RawOrder` and `NormalizedOrder` are application DTOs; the reader/processor/writer beans and `businessTransactionManager` must be provided separately. The example shows the **commit-interval configuration API**; it does not indicate whether components share a `DataSource`, are thread-safe, or support restart. For testing:

```yaml
app:
  batch:
    import:
      chunk-size: 100
```

This can be overridden per environment/container via standard property binding. **Do not hot-swap chunk-size mid-run on an active `JobExecution`** expecting in-flight transactions to adapt: `Step` and its policies are wired at startup/bean creation. If dynamic tuning based on system state is required, design a dedicated completion/admission policy and verify consistency.

### 5.2. Commit interval is not a default global Spring Boot property

`spring.batch.job.enabled`, `spring.batch.jdbc.initialize-schema`, and other Batch auto-configuration properties are **not** the `chunkSize` of every step. In Spring Batch, the commit interval belongs to **each chunk-oriented Step definition**; an app can have multiple steps with different values.

Do not assume editing `app.batch.import.chunk-size` updates every Step; only Steps injecting that property are affected. Emit startup logs/metrics showing `jobName, stepName, effectiveChunkSize` and the config version.

### 5.3. Equivalent XML configuration

If an application still uses XML:

```xml
<step id="importOrdersStep">
  <tasklet transaction-manager="businessTransactionManager">
    <chunk reader="rawOrderReader"
           processor="normalizeOrderProcessor"
           writer="normalizedOrderWriter"
           commit-interval="100"/>
  </tasklet>
</step>
```

The XML example illustrates the `commit-interval` attribute, while actual beans/namespaces/repository wiring must follow project configuration. **Never configure the same step in both XML and Java without knowing which bean the job actually uses.**

### 5.4. Using `CompletionPolicy` instead of a fixed number

Spring Batch supports configuring `chunk(CompletionPolicy, transactionManager)` to define when a chunk finishes via a supported policy.

```java
import org.springframework.batch.repeat.CompletionPolicy;
import org.springframework.batch.repeat.policy.SimpleCompletionPolicy;

@Bean
public CompletionPolicy fixedHundredItemsPolicy() {
    return new SimpleCompletionPolicy(100);
}

// When building the Step:
// .<RawOrder, NormalizedOrder>chunk(
//       fixedHundredItemsPolicy(), businessTransactionManager)
```

Policies can be customized for specific cases, but you must understand **transaction boundaries, repeat callbacks, thread safety, and restart behavior** before applying them. Never read `System.currentTimeMillis()` and trigger a commit mid-write inside an `ItemWriter`; a completion policy must integrate cleanly with the framework's chunk loop.

**Do not assume an "adaptive" completion policy is automatically faster**: when chunk sizes fluctuate continuously, benchmarks, checkpoints, and memory budgets become harder to reason about. Usually start with a fixed, measurable, reproducible value.

## 6. Impact across reader, processor, and writer types

Chunk size does not act in isolation. A pipeline can bottleneck in the **reader, CPU processor, writer SQL, external service, or transaction manager**; raising `C` only helps if it reduces the dominant cost.

### 6.1. File/stream readers

`FlatFileItemReader` typically reads record by record. Larger chunks reduce checkpoint frequency but **do not proportionally speed up file reading itself**. For very large files, also check:

- Buffered I/O and character encoding/CSV parsing.
- Stability of the file/manifest across restarts.
- `saveState(true)` and ability to seek back to the checkpoint position.
- Processor/validator work after reading.

If a file is modified between restarts, raising or lowering chunk size **cannot fix** checkpoints pointing to the wrong record. You need immutable inputs or a custom checkpoint scheme compatible with mutating sources.

### 6.2. `JdbcCursorItemReader`

A cursor reader holds a result set/connection by design. Distinguish:

- **Chunk size:** how many items the step processes before committing.
- **JDBC fetch size:** hint to the driver for how many rows to fetch from the database per round-trip.
- **Driver cursor behavior:** depends on driver/auto-commit/session; for example, PostgreSQL requires specific settings for server-side cursors to take effect.

Do not assume `fetchSize=chunkSize` is optimal. `fetchSize` affects read I/O and buffering; `chunkSize` affects the commit boundary. If the reader and writer share a JDBC resource/transaction while cursor/connection policies differ, verify fetch/commit/holdability during tuning.

### 6.3. `JdbcPagingItemReader`

`pageSize` defines how many rows the reader fetches per **page**, distinct from `chunkSize`:

```text
pageSize  = 500  -> DB reader fetches data page by page
chunkSize = 100  -> step commits roughly every 100 items
```

One page can span multiple chunks. Conversely, if `pageSize=50`, a 200-item chunk reads across multiple pages. Setting them equal can **simplify benchmarking** in some workloads, but it is **neither a correctness requirement nor an automatic optimization**.

With paging, `sortKeys` must be unique/deterministic for correct restarts. Input datasets/ordering must remain stable by contract; if a paging query runs over changing data using only offsets, chunk size cannot prevent duplicate or missing rows.

### 6.4. JPA/Hibernate writer

When a writer persists through a persistence context holding entities and associations, large chunks can increase:

- Managed entities sitting in the first-level cache.
- Dirty checking, flush, and GC overhead.
- SQL batching and constraint-checking work within a single transaction.
- `OutOfMemoryError` risk with large entity graphs.

Evaluate `flush()/clear()` at appropriate transaction boundaries alongside `JpaItemWriter` semantics, `hibernate.jdbc.batch_size`, and ID generation strategies. **Never call `EntityManager.clear()` arbitrarily mid-writer while unflushed entities remain**, and do not equate Hibernate batch size with Spring Batch chunk size.

### 6.5. Writers calling HTTP or external services

If each item calls a REST API or sends an email, a DB transaction cannot roll back HTTP side effects. Growing chunk size widens the **window where external operations have executed before the step commits metadata**.

For example, a worker makes 500 API calls and loses connectivity right before checkpointing: a restart may resend many requests. You must use **stable business idempotency keys**, outcome checks on timeouts, a transactional outbox, or reconciliation. Never tweak chunk size hoping to "achieve exactly-once"; that is not a feature of the commit interval.

### 6.6. JDBC batch writer

An `ItemWriter` can use the JDBC batch API to cut round-trips:

```sql
-- Illustrative target schema: identifying key includes tenant.
CREATE TABLE normalized_order (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    normalized_status VARCHAR(80) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
```

```java
// Application output DTO, defined in NormalizedOrder.java.
public record NormalizedOrder(
        long orderId, long tenantId, String normalizedStatus) {}

// Example @Bean inside @Configuration; JdbcTemplate is already
// configured on the DataSource sharing the Step's transaction manager.
@Bean("normalizedOrderWriter")
public ItemWriter<NormalizedOrder> normalizedOrderWriter(
        @Qualifier("businessJdbcTemplate") JdbcTemplate jdbc) {
    return chunk -> {
        List<Object[]> args = new ArrayList<>(chunk.size());
        for (NormalizedOrder o : chunk.getItems()) {
            args.add(new Object[] {
                    o.tenantId(), o.orderId(), o.normalizedStatus()
            });
        }
        if (!args.isEmpty()) {
            jdbc.batchUpdate("""
                INSERT INTO normalized_order
                    (tenant_id, order_id, normalized_status)
                VALUES (?, ?, ?)
                ON CONFLICT (tenant_id, order_id)
                DO UPDATE SET
                    normalized_status = EXCLUDED.normalized_status
                """, args);
        }
    };
}
```

Imports for this fragment: `java.util.ArrayList`, `java.util.List`, `org.springframework.batch.item.ItemWriter`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.context.annotation.Bean`, and `org.springframework.beans.factory.annotation.Qualifier`. This is an **idempotent overwrite status-writing example** keyed by `(tenant_id,order_id)`; it is only safe when source snapshots and statuses are deterministically defined. If competing status events target the same key, a version/sequence guard is needed to stop stale updates from overwriting newer ones; identical operation IDs with differing payloads must be detected and audited. If business logic is `balance = balance + delta`, this `UPSERT overwrite` pattern **does not achieve idempotency**: use an operation ledger/unique key within the same transaction.

**Two separate batching layers:**

- Spring Batch `chunkSize=100`: item count boundary for one step transaction.
- JDBC `batchUpdate(...)`: how the writer packs multiple SQL parameter sets for the driver/database.

When benchmarking, measure **writer invocation latency**, **JDBC batch round-trips**, and **DB commit latency** separately; do not assume one API controls both layers.

## 7. Chunk size and fault tolerance: retry, skip, rollback

`faultTolerant()` enables retry/skip policies on a Step. These policies **change actual processing counts** and can make large chunks incur steeper rollback penalties than expected.

### 7.1. Bounded configuration example

```java
import org.springframework.dao.TransientDataAccessException;

return new StepBuilder("importOrdersStep", jobRepository)
        .<RawOrder, NormalizedOrder>chunk(100, businessTransactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidOrderException.class)
        .skipLimit(20)
        .build();
```

`InvalidOrderException` is an application business exception; the snippet demonstrates configuration assuming reader/processor/writer are already provided. **Do not assume every transient SQLException is safe to retry across every transaction boundary**, especially when commit outcomes are uncertain.

Key boundaries:

- **Retry:** may re-invoke the processor/writer or re-run partial work per contract; it does not guarantee every callback executes only once.
- **Skip:** drops failing items per policy, which can make `WRITE_COUNT` differ from `READ_COUNT`.
- **Rollback:** writer errors normally roll back the chunk transaction; `noRollback(...)` is a specialized option and must not be enabled broadly to mask errors.
- **Transactional reader:** JMS/queues can return messages on rollback; `readerIsTransactionalQueue()` alters buffering behavior and applies only when the read source actually has transactional semantics.
- **Remote worker:** request/reply ACKs and worker business transactions are distinct milestones, not automatically merged into the manager transaction.

### 7.2. Large chunks amplify retry rework

Suppose a chunk contains 500 items and the processor performs a 3 ms CPU calculation per item. If the writer triggers a deadlock at the end of the chunk and the transaction rolls back, the framework may have to replay the computation per configuration. Processing alone costs roughly 1.5 seconds per attempt, excluding DB work.

This is even more pronounced for processors performing HTTP calls or heavy file processing. Never execute **side effects outside the transaction** in a processor without idempotency; for pure computations, evaluate caching within contract and memory bounds.

### 7.3. Transaction timeouts and deadlocks

Chunk size should stay within budget:

\[
T_{\mathrm{chunk,p99}} < T_{\mathrm{transactionTimeout}}
\]

Yet this is a **tuning target**, not a mathematical guarantee; leave headroom for lock waits, DB failover/network jitter, and resource contention. If 99th-percentile chunk latency sits close to the transaction timeout, traffic bursts or cold caches can easily spike retries and failures.

Overly long transactions affect not only your step—they can hold locks that stall **online applications** or other partitions. Measure `lock wait`, `deadlocks`, `WAL volume`, and `rollback time` across chunk sizes.

### 7.4. Unknown commit outcome errors cannot be fixed by "just retrying SQL"

When a connection drops right at `commit()`, the application may not know whether the DB committed. When the transaction manager and `JobRepository` use **two separate DataSources**, the business commit may succeed while the checkpoint goes unrecorded; restarting will re-read those items.

The larger the chunk, the **more items have outcomes requiring reconciliation**. Writers must be idempotent per logical operation; external APIs need idempotency keys or reconciliation. Never conclude "the chunk rolled back" merely because the manager reported `FAILED`.

### 7.5. Never alter policies just to make benchmarks look good

A benchmark that strips out validation/skip/retry and runs spotless data artificially favors huge chunks. If production sees 0.1% dirty records or occasional DB deadlocks under load, **reproduce representative failure rates** in staging. Results must verify acceptable skip counts without silently dropping valid business operations.

## 8. Chunk size, `JobRepository`, and restartability

Spring Batch updates `StepExecution`, counters, and `ExecutionContext` through `JobRepository` at checkpoint/transaction boundaries per framework mechanics. With stateful readers, checkpoints let a failed `JobInstance` restart without resetting to the very first record by default.

Chunk size controls the **spacing between checkpoints**, though checkpoints alone do not guarantee exactly-once business effects.

### 8.1. Example restart after an incident

```text
Input snapshot: 10,000 records, immutable
Configured chunkSize: 100

T1  Read/process/write records 1..100; COMMIT succeeded.
T2  Read/process/write records 101..200; COMMIT succeeded.
T3  Processing records 201..300; process dies before COMMIT.
T4  JobExecution may fail or remain STARTED due to crash.
T5  After recovery and restarting the same JobInstance, the reader
    restores from the durably saved checkpoint per contract.
```

If a valid checkpoint reached record 200, in-progress work for chunk 201..300 may have to be re-executed. **Do not assume none of those hundred records produced business effects**: if the writer called an external API outside the transaction or the business DB used a different transaction than the checkpoint, some side effects may already have completed.

### 8.2. Smaller chunks shrink the replay window but raise checkpoint overhead

With `C=10`, fewer items sit in an in-flight transaction upon a crash than with `C=1000`. In exchange, the framework must commit and update metadata far more frequently.

This creates a clear tuning boundary:

| Small chunk | Large chunk |
| --- | --- |
| More frequent checkpoints | Less frequent checkpoints |
| Fewer in-flight items per rollback | More in-flight items per rollback |
| High per-transaction overhead | Per-transaction overhead well amortized |
| Single-chunk commit latency typically low | Single-chunk commit latency can be high |
| Smaller memory per chunk | Larger memory per chunk |
| Can pressure the metadata DB | Can pressure the business DB/locks/WAL |

**Important limit:** not every return from a writer produces an isolated durable checkpoint. When metadata and the business DB live on separate resources/transaction managers, their ordering and durability must be verified architecturally, especially across failover.

### 8.3. Do not change the input snapshot when changing chunk size

A reader checkpointed by item/row position is only valid for the **same input set and item ordering**. If you simultaneously change:

- Chunk size from 100 to 500.
- SQL filter `WHERE processed=false` to a different predicate.
- Sort keys, CSV files, manifests, or partition bounds.

then a broken restart may be misattributed to chunk size when the true cause was **breaking the input/reader contract**.

Your test protocol must hold the dataset constant and **record the versions of the reader query, sort keys, serializer, and partitioner** alongside the commit interval.

### 8.4. Can you change chunk size when restarting the same JobInstance?

There is **no absolute ban** on changing the commit interval across attempts; for many readers/writers with stable checkpoints, altering items per chunk can work. Yet it **does not automatically prove restart safety**.

Before accepting the change:

1. Confirm `ExecutionContext` persisted and deserializes cleanly.
2. Ensure input snapshot and ordering remain unchanged.
3. Verify the writer is idempotent if checkpoint and business commit can diverge.
4. Check whether retry/skip logic, file/JPA/JMS buffers, or per-chunk aggregation logic depend on chunk magnitude.
5. Test restarting from an actual checkpoint in staging against existing metadata.

If business logic computes checksums/totals **per chunk** or tags each chunk with an operation ID treated by consumers as a business identifier, changing chunk size alters **item groupings** and changes semantics. Anchor idempotency to **logical business operations**, not chunk boundaries.

### 8.5. JobInstance, JobExecution, and "just starting a new job for speed"

A `JobInstance` is identified by job name and identifying `JobParameters`. A valid restart typically creates a **new JobExecution** for the failed JobInstance rather than starting a different logical run.

Never append `runTimestamp=now()` as an identifying parameter whenever changing chunk size just to bypass `JobExecutionAlreadyRunningException`. Doing so turns a restart into a fresh full run and duplicates side effects.

If an old `JobExecution` remains `STARTED` after a machine crash, verify the old process has stopped/been fenced and follow recovery runbooks; **never arbitrarily edit statuses in `BATCH_JOB_EXECUTION` with ad-hoc SQL**.

## 9. Tuning chunk size when scaling concurrency

### 9.1. Multi-threaded step

Adding `.taskExecutor(executor)` to a step lets chunks be processed across multiple threads. Two distinct parameters apply:

- `chunkSize C`: target items processed in one transaction/chunk.
- `concurrency P`: number of chunks running **concurrently** (bounded by repeat/executor/resource pools).

A step with `C=1000` and `P=8` can hold several thousand items in-flight. Memory, DB connections, and active transactions scale along both axes. **Changing C and P simultaneously** obscures which change drove improvement or degradation.

```java
return new StepBuilder("multiThreadStep", jobRepository)
        .<RawOrder, NormalizedOrder>chunk(100, businessTransactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(batchTaskExecutor)
        .build();
```

**Thread-safety warning:** many stateful `ItemReader`/`ItemWriter` implementations are unsafe when the same `StepExecution` is used concurrently. `@StepScope` provides one instance per step execution, **not one instance per thread**. Audit readers, writers, `ExecutionContext`, and ordering; if strict per-key ordering is required, do not enable parallel chunk execution in the same bucket without resequencing or a commit protocol.

In Spring Batch 5.2, `throttleLimit` on multi-threaded steps has been **deprecated since 5.0**; if dedicated repeat-concurrency limits are needed, the docs point to custom `RepeatOperations` with a bounded executor. Never infer in-flight chunk count solely from `ThreadPoolTaskExecutor`'s `maxPoolSize`.

### 9.2. Local partitioning

With partitioning, each partition typically runs its own worker `StepExecution`. Each worker step has its **own chunk size**, while `gridSize` describes partition splitting:

```text
Logical partitions  : 16
Concurrent workers  : 4
Chunk size/worker   : 250

Manager dispatches 16 partitions; 4 worker tasks can run concurrently.
Each worker commits batches of roughly 250 items within its own scope.
```

There is no mandatory `chunkSize = totalItems / gridSize` formula. If 16 partitions hold uneven data volumes, each worker still executes multiple chunks; one oversized partition can dictate total job duration.

**Do not change chunk size to fix partition overlap.** Worker readers must filter strictly by their `ExecutionContext` range/file/tenant with stable input ordering. A partition restarted after a crash can replay its final chunk; the writer must tolerate it.

### 9.3. Parallel steps/flows

Two parallel steps can use different `chunkSize` values:

```text
Flow A - JDBC import    : chunkSize=500, mostly DB I/O
Flow B - API enrichment : chunkSize=20, calling slow downstream
```

Tune each based on its own bottleneck. However, the combined concurrency of both flows sharing DB/CPU/network must fit within the **resource budget**. Two steps each committing 500 items/chunk does not mean the two transactions can roll back the whole job atomically as one transaction.

### 9.4. Remote partitioning

The manager dispatches partition contexts to worker processes. Each worker `Step` reads and commits using the worker's `chunkSize`. Changing the manager's chunk size does not automatically change the worker processes' commit interval; keep worker deployment versions/configs synchronized.

Workers may run on heterogeneous hardware, but running mismatched chunk sizes within one `JobInstance` must be designed and monitored by contract: checkpoints, idempotency, retry policies, and per-worker metrics must not implicitly rely on an unverified shared number.

### 9.5. Remote chunking

In **remote chunking**, the manager reads items, packs them into `ChunkRequest<T>`, and sends them over middleware; workers process assigned chunks and return `ChunkResponse`. Thus the **manager chunk step's** commit interval directly affects **how many items are serialized per request**.

```mermaid
flowchart LR
    R["Manager ItemReader"] --> C["Commit interval C"]
    C --> Q["ChunkRequest: ~C items + metadata"]
    Q --> B[("Broker request queue")]
    B --> W1["Worker A: process/write + local DB TX"]
    B --> W2["Worker B: process/write + local DB TX"]
    W1 --> P[("Reply channel: ChunkResponse")]
    W2 --> P
    P --> M["Manager: aggregate results/checkpoint"]
```

Effects of changing `C`:

| Change | Potential benefit | Risk |
| --- | --- | --- |
| Small `C` | Compact messages, fewer items per worker, small replay | High request/reply count, broker overhead, manager throughput bottleneck |
| Large `C` | Fewer messages, amortizes serialization/broker overhead | Large payloads, message size limits, worker memory, reply timeouts, retrying entire request |
| Large `C` + many consumers | Higher throughput if worker CPU is the bottleneck | Shared DB overload, out-of-order replies/duplicate requests on redelivery |

Estimating message payload size:

\[
M_{\mathrm{request}} \approx
C \times S_{\mathrm{serializedItem}}
+ M_{\mathrm{headers/contribution}}
\]

`S_serializedItem` must be **measured after serialization** (JSON/Java serialization/Avro...), not taken as Java reference size. A 500-byte item at `C=5000` is already ~2.5 MB before overhead/compression; it may exceed broker max message limits or slow consumers substantially.

**A broker ACK does not guarantee a worker DB commit.** A worker can commit to the business DB and crash before sending the ACK/reply; the request gets redelivered, requiring an idempotent writer. Larger chunks enlarge the item count in a retried request, so track **duplicate attempts and logical committed operations** rather than broker delivery rate alone.

Furthermore, `JMS request queue`, `JMS reply queue`, worker listener concurrency, and `ThreadPoolTaskExecutor.queueCapacity` are **distinct buffers**. Increasing chunk size will not raise broker throughput if manager reading, message serialization, or the database is the bottleneck.

## 10. Jointly tuning chunk size and resource pools

A job can be constrained by its **lowest-capacity resource**:

```mermaid
flowchart TB
    A["Producer/Reader"] --> B["Chunks in-flight: C items × P concurrent"]
    B --> C["Worker CPU / Processor"]
    B --> D["JDBC connection pool"]
    B --> E["Business DB locks/WAL/IO"]
    B --> F["Remote broker payload/latency"]
    B --> G["JobRepository metadata"]
    C --> H["Useful business throughput"]
    D --> H
    E --> H
    F --> H
    G --> H
```

Let `P` be the truly concurrent chunk count and `C` the chunk size. `P×C` only approximates **potentially in-flight items**, not DB connections. A chunk holds one connection for the transaction in some implementations, though readers/writers might open additional connections, release early, or call remote APIs.

### 10.1. Connection budget

Suppose 6 worker processes each execute up to 8 concurrent chunks:

\[
P_{\mathrm{total}} \leq 6\times 8 = 48
\]

If each writing chunk requires one business JDBC connection, the DB must handle **roughly 48 concurrent transactions** from Batch alone, excluding online APIs, the repository, dashboards, and replication. HikariCP `maximumPoolSize` on each worker must be chosen deliberately; summing all pools must not exceed DB capacity unchecked.

Raising `C` while holding `P=48` increases connection hold time per transaction. If the database already suffers lock waits, throughput can **drop** despite fewer commits/s.

### 10.2. Executor queue is not chunk size

`ThreadPoolTaskExecutor` has `corePoolSize`, `maxPoolSize`, and `queueCapacity`; its queue holds **waiting tasks**, not items in a chunk. In standard executors, once core threads are busy, new tasks enqueue before the pool grows toward max, so an oversized queue can keep `maxPoolSize` largely unused.

Never try to force throughput by changing everything at once:

```text
chunkSize         100   -> 10,000
maxPoolSize       8     -> 64
executorQueue     100   -> 100,000
HikariMaxPool     16    -> 128
```

Doing that inflates **memory, contention, and recovery time** without identifying which bottleneck was actually addressed. Hold other factors nearly constant during each test.

### 10.3. DB batch size and chunk size can differ

| Parameter | What it defines | Example |
| --- | --- | --- |
| Spring Batch `chunkSize` | Items within one step transaction | 200 |
| JDBC `fetchSize` | Hint for rows fetched by reader per trip | 500 |
| JDBC `batchUpdate` batch size | Group of SQL parameter sets sent by writer | 100–200 |
| Hibernate `hibernate.jdbc.batch_size` | Statements grouped for ORM batching | 50 |
| Kafka/JMS listener prefetch | Records/messages delivered before ACK | Client/broker specific |
| Hikari `maximumPoolSize` | Connection ceiling in one pool | 16 |
| `gridSize` | Partition split hint/count | 32 |

These values exist solely to contrast concepts, **not as a blanket recommended configuration**. A writer can receive a 200-item Chunk and execute two JDBC batches of 100 statements **within the same DB transaction**; that does not mean the step commits twice.

### 10.4. I/O-bound and CPU-bound systems require different measurements

For CPU-bound processors, fixed transaction cost may be a tiny fraction; bumping chunk size from 200 to 2000 yields little gain if each item burns 20 ms of CPU. Profile CPU/GC and scale concurrency to core count.

For I/O-bound writers, amortizing network/commit overhead can matter, yet if the DB or broker is saturated, larger chunks prolong transactions and worsen p99 latency.

For steps calling external APIs outside the DB, large chunks do not cut HTTP calls if the writer/processor still calls **once per item**. The remedy may be a downstream bulk API with its own transaction/idempotency model rather than a larger commit interval.

## 11. Measuring performance: pick metrics before picking chunk size

An experiment may report "faster" by `WRITE_COUNT / elapsed` while actually causing heavy duplicate attempts or slowing online transactions. Measure **useful business rate, transaction latency, memory, and errors** together.

### 11.1. Four metric groups

| Group | Metrics | Question answered |
| --- | --- | --- |
| **Batch progress** | `READ_COUNT`, `WRITE_COUNT`, `FILTER_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, skip counts | How many items/chunks did the framework process, and were there rollbacks/skips? |
| **Business correctness** | Unique operation IDs committed, missing IDs, duplicate-suppressed count | Did logical operations take effect accurately and completely? |
| **Latency/resources** | p50/p95/p99 chunk duration, reader/writer latency, heap/GC, CPU, connection wait | Where is C overloading transactions or heap? |
| **Downstream** | DB lock waits, deadlocks, WAL/redo, disk I/O, broker payload/reply latency, API rate limits | Is the real bottleneck outside the Step? |

**Specifically:** `ItemWriteListener.afterWrite` is not proof that a transaction committed; the callback can run before transaction completion, and subsequent errors can still roll back. To count **committed business operations**, query a DB ledger/audit consistent with business writes. `ChunkListener.afterChunk` is useful for measuring successful chunk duration because it fires after the chunk transaction, though it still does not prove an external side effect occurred exactly once.

### 11.2. Reading StepExecution metadata (PostgreSQL)

```sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       READ_SKIP_COUNT,
       PROCESS_SKIP_COUNT,
       WRITE_SKIP_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME,
       ROUND(
         WRITE_COUNT::numeric /
         NULLIF(EXTRACT(
             EPOCH FROM (END_TIME - START_TIME)), 0), 2
       ) AS written_items_per_second
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME, STEP_EXECUTION_ID;
```

This query uses the default metadata columns of Spring Batch 5.2's JDBC `JobRepository`. For a **running** step, `END_TIME` is typically `NULL`, so the SQL throughput column evaluates to `NULL`; for live monitoring, calculate over a time window from metrics or use `COALESCE(END_TIME, CURRENT_TIMESTAMP)` with explicit notation.

**Do not assume `COMMIT_COUNT` equals exact `ItemWriter.write` calls** or `ceil(READ_COUNT/C)`. In a fault-tolerant step, rollbacks/retries and checkpoints alter counters. With parallel steps, summing `StepExecution` durations **does not equal** job wall-clock time due to overlapping execution.

### 11.3. Measuring chunk duration with a listener

A small listener captures wall-clock time from `beforeChunk` to `afterChunk`/`afterChunkError`. This measures **aggregate chunk duration**, not isolated JDBC commit time.

```java
// ChunkLatencyListener.java
package example.batch.tuning;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class ChunkLatencyListener implements ChunkListener {
    private final ThreadLocal<Long> startedAt = new ThreadLocal<>();
    private final Timer completed;
    private final Timer failed;

    public ChunkLatencyListener(MeterRegistry registry, String stepName) {
        this.completed = Timer.builder("batch.chunk.duration")
                .tag("step", stepName)
                .tag("outcome", "success")
                .register(registry);
        this.failed = Timer.builder("batch.chunk.duration")
                .tag("step", stepName)
                .tag("outcome", "error")
                .register(registry);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        startedAt.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        record(completed);
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        record(failed);
    }

    private void record(Timer timer) {
        Long start = startedAt.get();
        try {
            if (start != null) {
                timer.record(System.nanoTime() - start,
                        TimeUnit.NANOSECONDS);
            }
        } finally {
            startedAt.remove();
        }
    }
}
```

Attach the listener via `.listener(new ChunkLatencyListener(registry, "importOrdersStep"))` when building the step, or declare it as a bean. `ThreadLocal` stores only the current chunk's timestamp and is cleared on success/error; it holds no input items. When the same listener runs across multiple concurrent threads, timings stay thread-isolated; check listener/callback semantics for your deployed Step version.

In Micrometer, viewing p95/p99 requires configuring **histograms/SLO buckets or appropriate percentile publication** on the `MeterRegistry`/backend. A timer exporting only `count` and `totalTime` will not compute percentiles on its own. Keep tags scoped to `step/job/outcome`; avoid tagging metrics with `itemId` due to excessive cardinality.

### 11.4. Measuring distinct time intervals

| Interval | How to measure | Tuning interpretation |
| --- | --- | --- |
| `T_read` | Reader instrumentation / JDBC trace | Is the read source slow or paging/fetching inefficiently? |
| `T_process` | Processor timer | Is CPU, validation, or an external API the bottleneck? |
| `T_write` | Writer/JdbcTemplate instrumentation | SQL batching, locks, network round-trips |
| `T_commit` | Transaction/JDBC driver/DB metrics and tracing | WAL/fsync/replication/locks during commit |
| `T_checkpoint` | JobRepository DAO/transaction metrics | Is the metadata DB congested? |
| `T_queue` | Executor/broker pending + start timestamp | Are tasks waiting too long before chunk start? |
| `T_recovery` | Failure injection + restart logs | How much work must be replayed/reconciled on failure? |

Do not sum overlapping timings mechanically: the writer timer may already include JDBC waits; the chunk timer includes writer + checkpoint. When analyzing, separate parent/child spans or align boundaries so you do not double-count.

## 12. A reproducible benchmarking workflow

Treat chunk-size tuning as a **controlled-variable experiment**, not guesswork on a single property.

### 12.1. Establish the baseline

Capture before changing anything:

- Current `C_baseline` and code/config version.
- Item count, item size distribution, filter/skip ratios, and common errors.
- Worker threads/partitions, JDBC pool, DB connection limits, and broker settings.
- Query plans, indexes, commit/lock latency, WAL/GC/heap.
- Total job runtime and side effects on online workloads.
- Tested checkpoint/restart and business idempotency behavior.

Without knowing whether the bottleneck is **CPU, DB commit, disk, API, or broker**, raising chunk size may improve one metric while degrading critical others.

### 12.2. Pick candidate sizes to test

An **illustrative** candidate sequence:

```text
10 -> 50 -> 100 -> 250 -> 500 -> 1000
```

You do not have to run all the way to 1000: if p95 latency, heap, transaction timeouts, or broker payloads breach guardrails at 250, stop increasing. For huge items or latency-sensitive APIs, test smaller candidates; for specialized DB bulk imports, larger chunks may be worth testing **only after measuring memory/DB constraints**.

### 12.3. Hold benchmark conditions constant

In an **isolated staging environment**:

1. Prepare the exact same **immutable input snapshot** for every run.
2. Use distinct target data/operation IDs per experimental attempt so deduplication from earlier runs does not skew metrics.
3. Keep worker count, `gridSize`, executor pool, JDBC pool, writer SQL, fetch/page size, schema/indexes, and retry policy constant when isolating `C`.
4. For large datasets, control for warm vs. cold caches; never compare a cold-cache run against a warm-cache run and credit `C`.
5. Run multiple iterations per candidate in an unbiased order (e.g., alternating order), reporting median and variance.
6. Verify the **set of committed logical operation IDs**, skip reasons, and rows affected before accepting results.
7. Include explicit error/crash tests to measure retry/recovery, not just the happy path.

Varying `chunkSize` via an identifying `JobParameter` between benchmark runs is a deliberate way to isolate `JobInstance`s **during tests**, not a recommendation for production recovery. In production, choose identifying parameters by business semantics and preserve identity across restarts.

### 12.4. Hypothetical results table

These are **simulated figures**, not real benchmarks run on a learner's system:

| Chunk size | Unique items/s | Chunk p95 | Peak heap | Rollback/retry impact | Assessment |
| ---: | ---: | ---: | ---: | --- | --- |
| 20 | 1,600 | 35 ms | 350 MiB | Small replay, many commits | High fixed overhead |
| 100 | 3,800 | 95 ms | 410 MiB | Acceptable | Well-balanced |
| 300 | 4,600 | 280 ms | 580 MiB | Replay/locks need monitoring | Strong candidate |
| 800 | 4,700 | 2.1 s | 1,100 MiB | Retries/GC climb visibly | Minimal throughput gain |

If the goal is throughput within a <750 MiB heap budget and <500 ms chunk p95, **300** is a candidate worth deeper testing in this example. Still measure p99, DB lock wait, recovery time, and impact on online traffic; **100** may win if tail latency and minimal rollback are top priorities.

### 12.5. Pick the "knee point" instead of absolute peak throughput

When throughput climbs rapidly at small sizes and then **flattens out**, prefer the smaller value near the **knee point** when:

- Incremental gains are only a few percent.
- Heap/GC/lock wait rises rapidly.
- P99 chunk latency approaches the transaction timeout.
- Retries or crashes force replaying too many items.
- The broker begins emitting large-message warnings or reply timeouts.

This rule is a **measured trade-off**, not a universal threshold like "chunk 100 is always optimal."

### 12.6. What should a benchmark results record capture?

```text
experimentId      : chunk-tune-2026-11-26
springBatchVersion: 5.2.x
job/step           : importOrders/importOrdersStep
gitRevision        : <application revision>
inputSnapshotId    : fixed-manifest-v7
targetDatasetId    : run-C300-03
chunkSize          : 300
reader/page/fetch  : JdbcPaging / 500 / 500
writer             : JdbcTemplate.batchUpdate
workerConcurrency  : 8
businessPoolSize   : 12
dbVersion          : PostgreSQL <version>
read/write/skip    : ...
uniqueCommitted    : ...
throughputUseful   : ...
chunkP50/P95/P99   : ...
rollbackCount      : ...
dbLockWait/GC      : ...
recoverySeconds    : ...
```

The fields above form an **experiment manifest template**; `<revision>`/`<version>` are text placeholders to fill in, not Spring Batch runtime properties. Recording full context lets the team reproduce results whenever hardware, schemas, data distributions, or code change.

## 13. Verifying correctness and failure injection after changing chunk size

A value of `C` is acceptable only if **speed improves while data stays accurate**, even across rollbacks and job restarts. Separate testing into:

- **Unit tests:** reader/processor/writer honor contracts for small, large, empty chunks, and malformed data.
- **Integration tests:** real transactions on PostgreSQL, JDBC `JobRepository`, and restarts from checkpoints.
- **Failure-injection tests:** worker/process/network/DB crashes right at commit and reply boundaries.
- **Load tests:** large item payloads, skewed distributions, concurrency, and constrained downstream systems.

### 13.1. Required test matrix

| Scenario | Test with small/medium/large C | Pass criteria |
| --- | --- | --- |
| Empty input | `C=10/100/1000` | Job completes cleanly without fabricating business rows |
| Input smaller than one chunk | `N=7, C=100` | Writer receives valid items without waiting for 100 |
| Non-divisible input | `N=251, C=100` | Final chunk processes 51 items; all 251 IDs present |
| Heavy processor filtering | 40% items return `null` | Writer receives fewer outputs than inputs; accurate counters |
| Writer failure at end of chunk | Failure on last item | Entire transaction rolls back if DB writes share TX |
| Transient failure | Controlled deadlock/serialization exception | Bounded retries, zero double business effects |
| Permanent failure | Missing fields or invalid domain payload | Skipped/failed per policy; audited |
| Slow DB | Throttled throughput or injected lock wait | C does not push p99 past timeout/SLA |
| Memory-heavy items | Items with large object graphs/LOBs | No OOM; heap/GC stays within budget |
| Restart after crash | Kill process before commit | Accurate checkpoint/replay, no lost items |
| Crash after business commit | Disrupt metadata/reply path | Idempotent writer; manager/repository reconcile cleanly |
| Partition skew | One dominant heavy partition | C does not mask work-distribution issues |
| Large remote chunk payload | Serialize chunk with large items | Stays under broker limit and reply timeout |
| Two workers process same op via redelivery | Worker A/B race on same logical key | Unique constraint/ledger blocks double effect |
| Downstream API timeout | HTTP succeeds but worker misses response | Stable idempotency key and outcome check |

### 13.2. Testing real transaction rollback on PostgreSQL

Assume `normalizedOrderWriter` from section 6 runs `JdbcTemplate.batchUpdate` inside a chunk transaction and `normalized_order.normalized_status` enforces a constraint rejecting invalid values. The test must prove:

```text
1. Seed a clean test DB.
2. Reader produces 100 NormalizedOrders.
3. Item #100 intentionally violates the constraint.
4. Worker Step (chunkSize=100) runs and fails/rolls back
   according to configured retry/skip policy.
5. Query the DB on a separate connection after transaction close.
6. Zero rows from items 1..99 are committed from the failed attempt,
   unless you intentionally used partial commits on another resource.
```

Example JUnit assertion **fragment** after the test fixture runs the worker step:

```java
// After running the failing worker step in an integration test:
Integer committed = jdbc.queryForObject("""
        SELECT COUNT(*)
        FROM normalized_order
        WHERE tenant_id = ? AND order_id BETWEEN ? AND ?
        """, Integer.class, 7L, 1L, 100L);

assertEquals(0, committed);
assertEquals(BatchStatus.FAILED, stepExecution.getStatus());
```

`jdbc` and `stepExecution` are supplied by the test fixture; the account/ID range 1..100 must be **isolated and cleaned before the test**, containing no leftover rows from prior runs. Never write a test that calls `ItemWriter.write(...)` **outside a Step transaction** and conclude Spring Batch rolls back the whole chunk: involve `JobRepository`, `PlatformTransactionManager`, and the real Step flow.

If the Step defines `.faultTolerant().skip(...)` for that error type, the framework may roll back to isolate the bad item, continue, and finish `COMPLETED` with a skip count; **do not blindly assert `FAILED`**. Use a **non-skippable** exception or disable skip for this rollback verification test.

### 13.3. Testing restarts with differing commit intervals

Scenario:

```text
Immutable input: 1..1,000, logical operation ID = record ID
Attempt 1: chunkSize=100
  Commits records 1..400, crashes during chunk 401..500.

Restart same JobInstance: chunkSize=250
  Reader restores the persisted checkpoint;
  writer uses unique operation IDs for idempotency;
  final reconciliation: exactly 1,000 unique business operations.
```

This is a **test scenario for verifying config changes across restarts**, not a recommendation to routinely tweak chunk size mid-incident. With `JdbcPagingItemReader`, changing `pageSize`/sort/filter simultaneously invalidates the test; keep the reader contract intact.

Also verify the new `JobExecution` attaches to the **exact same JobInstance**, rather than seeing "job completed" on a separate instance created because a scheduler injected a new identifying parameter.

### 13.4. Testing crashes after commit but before checkpoint/reply

A tricky edge case:

```text
Worker commits 500 business rows.
Manager/JobRepository has not persisted/received full results yet.
Process or network fails.
Job restarts and may re-deliver the same 500 logical operations.
```

If markers already exist, the writer must avoid triggering side effects a second time. Conversely, if a metadata checkpoint advances while the business DB **loses WAL during async failover**, replaying only "unacknowledged" chunks can **drop** operations; manifest-to-ledger reconciliation is mandatory.

**Chunk size is a transactional boundary, not an atomic confirmation boundary across databases/brokers/HTTP.** Raising or lowering C does not eliminate this uncertainty window.

## 14. Practical scenarios and choosing candidates

| Workload | Largest cost | Sensible first test range | Notes |
| --- | --- | --- | --- |
| Read CSV, write a few JDBC columns | DB commit/network | Try 50, 100, 250, 500 | DB `batchUpdate`, immutable files, commit latency |
| Heavy per-item CPU ETL | CPU processor | Keep C moderate, tune worker concurrency | Raising C helps little when CPU dominates |
| Persist JPA entities with large graphs | Persistence context/flush/memory | Try small to medium C, measure heap/GC | Huge C risks OOM |
| Per-item REST API calls | API rate/timeouts | Keep C small, guarantee idempotency | DB chunk rollback does not undo REST |
| PostgreSQL row updates on hot keys | Lock contention | Shrink C/transaction duration if needed | Proper indexes/partition keys essential |
| Append-only bulk import | SQL batching/WAL | Try bounded medium/large C | Monitor WAL, disk, and restarts |
| Remote chunking over JMS | Message overhead + worker work | Fit C to payload/latency budget | Stay under broker max size; big retries cost more |
| Multi-threaded step | Memory/DB pool + thread safety | Hold C steady, test P separately | `@StepScope` does not guarantee thread safety |
| Local partitioning | Partition skew + metadata | Tune worker C, independent grid | Each partition runs multiple chunks |
| Frequent DB failover/restart | Replay and unknown commit outcomes | Favor small/medium C per benchmarks | Idempotency and reconciliation still required |

### 14.1. Case study A — Heavy DB read/write, excessive commits

A system processes 2 million items at `C=10`; each worker records huge `COMMIT_COUNT`, DB commit latency is high, and the writer sends at most 10 rows per call. Plan:

1. Verify DB commit/`JobRepository` overhead is the bottleneck rather than the `SELECT` scan.
2. Test `C=50,100,250` while holding `P` and the datasource pool constant.
3. Measure time/item, p99 chunk latency, lock wait, and `rollbackCount`.
4. If the writer still issues individual SQL statements, introduce JDBC batching and **measure the code change's effect independently**.
5. Pick C at the knee point before lock wait climbs.

Do not conclude "100 is always best" from this case; workloads hitting hot-key table contention may reach the knee much lower.

### 14.2. Case study B — Chunk size 1000 is fast, yet the job keeps hitting OOM

An item DTO holds a 300 KiB object graph across 8 concurrent chunks. Retained payload alone:

\[
8 \times 1\,000 \times 300\,\mathrm{KiB}
\approx 2.29\,\mathrm{GiB}
\]

Meanwhile JVM heap is only 3 GiB, before accounting for persistence contexts, reader caches, writer buffers, and framework structures. Actions:

- Reduce C or concurrent chunks P rather than just throwing more heap at it immediately.
- Shrink object retention; stream/transform data instead of holding massive graphs.
- Check JPA flush/clear and parser buffering.
- Test `C=100/200` on the same input; measure p99 GC and throughput.

Even if expanding the heap stops OOMs, full GC pauses and crash recovery times can remain terrible.

### 14.3. Case study C — Large chunk size causes remote worker timeouts

The manager packs 2000 items into a 5 MB serialized request, and workers take 8 seconds to reply. Middleware enforces lower message size/reply timeout limits. Before adding workers:

1. Measure actual serialized payload size and broker limits.
2. Measure queue wait, processing time, and reply round-trip time.
3. Test `C=100/250/500`, and increase consumer concurrency **separately** if worker CPU is the bottleneck.
4. Ensure durable request/reply channels and bounded redeliveries.
5. Use stable business IDs to guard against duplicates on redelivery.

Lowering C makes message sizes and replay windows manageable even though message counts rise.

### 14.4. Case study D — Adding partitions does not improve throughput

A job uses `gridSize=32` with each partition worker at `C=500`, yet the business DB only allocates 16 connections for Batch. With 32 partitions running, workers stall waiting for connections while holding threads; raising C to 1000 lengthens transactions and worsens contention.

The right fix may be **lowering concurrency to match DB capacity, partitioning to avoid hot rows, and tuning indexes/SQL**. Only benchmark chunk size once the DB bottleneck eases. Not every scaling issue stems from C being too small.

## 15. Decision making and safe rollout

### 15.1. A decision policy with guardrails for choosing C

```text
Inputs:
  immutableInput / snapshotVersion
  dataset size, item size distribution, error rate
  concurrency P, DB/broker limits
  job deadline, transaction timeout, recovery SLA

For each candidate C:
  run steady load test + failure-injection test
  collect useful throughput, chunk p95/p99, heap/GC,
      DB locks, rollbacks/retries, missing/duplicate operations
  reject if correctness or guardrails fail

Among remaining candidates:
  pick the knee point with high useful throughput and
      headroom for tail latency and recovery
  record config version + evidence
```

Guardrails must be defined by the organization with **concrete SLOs**. Illustrative examples:

- Zero missing/duplicate committed logical operations outside valid skips.
- `T_chunk,p99` comfortably below transaction/reply timeouts.
- JVM heap/GC and broker message payloads stay under reserve budgets.
- DB lock waits, deadlock rates, and online API latencies remain within thresholds.
- Restart/failover recovery completes within acceptable RTO.

If no candidate satisfies both correctness and throughput SLOs, **never pick the largest C just to "hit target speed."** You must redesign the writer/reader, partitioning, downstream capacity, or renegotiate the SLA.

### 15.2. Phased rollout

1. Use dedicated configuration properties for the **exact Step**, e.g., `app.batch.import.chunk-size`.
2. Log app version, schema, reader query, dataset/manifest, C, and P at job start.
3. Roll out first to **staging and a canary workflow** using an isolated test/target tenant.
4. Monitor unique items/s, chunk p99, rollbacks, DB locks, connection waits, heap/GC, and message sizes.
5. Expand rollout only after guardrails hold.
6. If metrics degrade, revert to the **previous C on the next orchestrated `JobExecution`/deployment**—do not mutate configuration mid-transaction.
7. Verify restarting against real metadata before applying new settings to incomplete `JobInstance`s.

A safe production practice is tracking **per-run config versions** so you know precisely which C created each step. If auditing records `effectiveChunkSize` into `ExecutionContext` or an operations table, ensure it never interferes with checkpoint keys used by readers/partitioners on restart.

### 15.3. When to abort an experiment?

Stop immediately if:

- Any sign of **data loss, duplicate business effects, or out-of-scope processing** appears.
- `OptimisticLockingFailureException`/deadlocks/retries spike without a verified root cause.
- Heap grows unboundedly, GC pauses spike, or OOM risk emerges.
- Transaction timeouts climb steadily, or DB lag/locks degrade online applications.
- The broker rejects oversized messages or reply timeouts recur.
- A job crash fails to restart cleanly from its snapshot/checkpoint.

Performance experiments must never trade away provable output correctness.

## 16. Diagnosing why changing chunk size did not speed up the job

| Symptom | Possible cause | Check / action |
| --- | --- | --- |
| Raising C barely changes throughput | CPU processor or per-item API dominates | Profile `T_process`/API; larger C does not reduce call counts |
| Raising C makes pool threads wait more | DB connections/locks held longer | Check Hikari pending, DB lock waits, p95 transaction duration |
| `COMMIT_COUNT` drops yet elapsed time grows | Oversized transactions, higher flush/WAL/GC | Measure DB commit latency, heap, WAL, rollbacks |
| `WRITE_COUNT` lower than `READ_COUNT` | Processor filtering, skips, writer semantics | Inspect `FILTER_COUNT`, skip counts, and business audit |
| Chunk 500 yet writer receives 350 items | Filtered items or final trailing chunk | Measure per-phase item counts; never assume writer size = C |
| DB `ROLLBACK_COUNT` climbs at high C | Hot rows, deadlocks, transient faults, poison items | Shorten transactions; review SQL/indexes/retry policy |
| OOM or long GC pauses occur | Chunk retains too many objects/JPA persistence context | Profile heap, reduce C/P, inspect flush/clear |
| Remote worker timeouts occur only at high C | Large payloads, long worker processing | Measure serialized bytes, broker limits, reply p95/p99 |
| `fetchSize` raised without changing C | Reader buffering changed rather than commit interval | Measure fetch/page size independently from C |
| Adding workers slows the job down | DB/broker/metadata bottleneck, contention | Fix C, reduce P, and re-measure |
| Raising C forces much heavier retry rework | Each rollback touches far more items | Test fault injection and rollback duration; consider smaller C |
| Tuning across restarts drops/skips items | Reader snapshot/ordering/partition context changed | Inspect `ExecutionContext`, identifying params, source manifest |
| Raw `items/s` improves yet unique ops stay flat | Workers re-processing duplicates or heavy skipping | Reconcile ledger/manifest; compute useful throughput |
| Low CPU while executor queue grows | Low core pool, tasks queue before scaling toward max | Check core/max/`queueCapacity` and repeat throttling |
| Job `COMPLETED` yet data is missing | Writer bug/skip/RPO mismatch or scope gap | Compare source IDs to ledger; don't trust status alone |

### 16.1. Bottleneck triage steps before tuning C

1. **Confirm the target step:** verify which `Step` bean the Job actually runs, its effective C, and its transaction manager.
2. **Inspect Batch counters:** read/write/filter/commit/rollback/skip and per-step elapsed time.
3. **Measure components:** reader, processor, writer, transaction commit, `JobRepository`, broker.
4. **Inspect downstream:** DB CPU/disk/WAL, locks, JDBC pool, API latency and quotas.
5. **Estimate in-flight load:** `P×C×S_retained`, memory/GC, and connection budget.
6. **Check retries/restarts:** are multiple attempts executing for the same logical operation?
7. **Change only one variable:** adjust C or P first, never both together.
8. **Re-verify correctness + useful throughput:** confirm recovery and online workloads remain safe.

## 17. Chunk-size tuning anti-patterns

### 17.1. "Bigger chunks are always faster"

**False:** past a point, fixed overhead is tiny compared to per-item work; memory, lock waits, WAL, and rollbacks outweigh the savings. Pick the knee point from fault-inclusive benchmarks rather than the largest number.

### 17.2. "Chunk size equals JDBC fetch size"

**False:** `chunkSize` sets the transaction commit interval; `fetchSize` hints driver row fetch batches; paging reader `pageSize` is yet another concept. They **can match** in a given setup, but need not.

### 17.3. "Use chunk 10,000 to cut SQL calls"

**Not necessarily:** if the writer issues 10,000 individual SQL statements, Spring Batch merely wraps them in one huge transaction; JDBC batching/driver tuning is required to reduce network calls. Measure `batchUpdate` and DB round-trips.

### 17.4. "Shrinking C fixes duplicates automatically"

**False:** smaller C shrinks the replay window, yet if the business DB commits and metadata/replies are lost, items can still replay. Stable operation IDs and idempotent writers are mandatory.

### 17.5. "Keep raising C and adding workers whenever slow"

**False:** scaling C×P simultaneously can multiply memory, DB connections, and lock contention. Measure bottlenecks and pool limits first, changing one variable at a time.

### 17.6. "On writer errors, catch the exception and return success"

**False:** the framework may commit metadata/chunks despite incomplete writes. Never swallow transaction/DB errors without an explicit skip/retry/audit contract. If skipping, enforce a clear business error policy.

### 17.7. "If the processor calls HTTP, transaction rollback undoes the API call"

**False:** a local JDBC transaction cannot recall previously sent HTTP requests. Large chunks raise the risk of unacknowledged external side effects. Use idempotency/outbox/reconciliation.

### 17.8. "Pick C solely by checking `COMMIT_COUNT`"

**False:** fewer commits can accompany lower throughput, higher p99 transaction latency, longer DB locks, or more failures. Measure useful operations/s and correctness.

### 17.9. "Change C and benchmark on a different dataset"

**False:** shifting data distributions, payload sizes, DB caches, and filter/skip ratios can dominate results. Hold input snapshots/indexes/parallelism constant or use a properly analyzed multi-factor design.

### 17.10. "Raise C to fix partition skew"

**False:** a partition with a hot account still takes far longer even if its worker commits fewer times. Fix partition keys, workload costing, assignment, and hot rows.

### 17.11. "Disable retry/skip and validation to boost benchmarks"

**False:** the benchmark no longer reflects production. It may run faster while crashing on the first poison record/deadlock or silently accepting bad data. Keep error policies active and test fault windows.

### 17.12. "Changing chunk size across restarts is guaranteed safe"

**False without verification:** checkpoints, reader sort/partition contexts, per-chunk aggregates, and external effects may rely on the prior plan. Keep `JobInstance`/inputs stable and test restarts against real metadata.

### 17.13. "One C value fits all steps"

**False:** a JDBC bulk-insert step and an API-calling step have different transaction and error economics. Tune per step with dedicated metrics instead of applying an uncontextualized global constant.

### 17.14. "With a big executor queue, chunk size needs no cap"

**False:** the executor queue holds waiting tasks, whereas chunks retain inputs/outputs and open transactions while executing. Oversized queues worsen memory, latency, or failover without providing durability.

## 18. Pre-production chunk-size tuning checklist

- [ ] Clearly identified the actual `Step`, `ItemReader`, `ItemProcessor`, `ItemWriter`, `PlatformTransactionManager`, and `JobRepository`.
- [ ] Understood `chunkSize` as the **commit interval**, distinct from writer item count, SQL affected rows, and JDBC fetch/page size.
- [ ] Established an immutable input manifest/snapshot and stable identifying `JobParameters` for restarts.
- [ ] Recorded a baseline with read/write/filter/skip/commit/rollback counts, job duration, and unique business operations.
- [ ] Measured p95/p99 chunk duration, DB commit/lock waits, CPU, heap/GC, JDBC pool, and metadata DB.
- [ ] Understood fixed per-chunk cost vs. per-item cost; did not select C from a single clean-data benchmark.
- [ ] Sized chunks small enough so per-worker memory × concurrent chunks stays within budget with headroom.
- [ ] Verified transaction durations do not push `lock_timeout`/`statement_timeout` or online API latency past SLAs.
- [ ] Configured effective JDBC writer batching if SQL round-trips are the bottleneck; did not assume commit interval cuts SQL calls alone.
- [ ] For JPA, verified persistence context sizing, flush/clear calls, and Hibernate batch settings.
- [ ] For HTTP/external side effects, implemented idempotency keys/outbox/reconciliation rather than relying on JDBC rollbacks.
- [ ] Verified retry, skip, and rollback policies remain valid after changing C, with poison-data auditing and bounded retries.
- [ ] For multi-threaded steps, verified reader/writer thread safety, repeat throttling, and total `P×C`.
- [ ] For partitioning, decoupled worker chunk size from `gridSize` and partition scopes.
- [ ] For remote chunking, kept serialized `ChunkRequest` payloads within message size budgets with durable reply/redelivery policies.
- [ ] Tested empty input, partial final chunks, filtered items, retries/skips, and writer failures near the end of a chunk.
- [ ] Tested crashes **before commit** and **after business commit**, plus restarts from real checkpoints.
- [ ] Aligned `JobRepository` metadata and business DB transaction managers; added idempotency/reconciliation when using separate DataSources.
- [ ] Implemented manifest-to-ledger comparison to detect both **duplicate** and **missing** operations after DB failover/RPO mismatch.
- [ ] Kept input/source, concurrency, writer SQL, schema/indexes, and environment consistent across candidate C load tests.
- [ ] Executed multiple runs, reported median/variance, and picked the knee point against SLOs/guardrails rather than raw peak items/s.
- [ ] Established config versioning/canarying/monitoring, rollback runbooks, and proper `JobInstance` restart procedures on failure.

## 19. Summary

**Tuning chunk size** means optimizing transaction boundaries, not applying an architecture-independent speedup knob. Small chunks minimize uncommitted work and ease rollbacks/retries at higher transaction/checkpoint cost; large chunks amortize fixed overhead while increasing memory, lock duration, payload size, and post-failure reconciliation scope.

In Spring Batch 5.2, the starting point is **`new StepBuilder(...).chunk(C, transactionManager)`**. From there, measure how the Step actually reads, filters, processes, writes, and commits; keep commit interval distinct from `fetchSize/pageSize` and JDBC batching. With multi-threaded steps, parallel flows, partitioning, or remote chunking, coordinate `C` with **worker counts, DB connections, broker capacity, metadata throughput, and restart contracts**.

The best value is not the largest C yielding the highest clean-run throughput, but the C delivering **high useful business throughput, bounded tail latency and resources, predictable recovery, and accurate data** across retries, crashes, or failovers.

### Official references

- [Spring Batch 5.2 — The Commit Interval](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html) — `commit-interval` and `chunk(n, transactionManager)` API.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html) — read/process/write lifecycle and transaction boundaries.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html) — step components, commit interval, and transaction manager.
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html) — skip policies and limits.
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html) — retry and transient errors.
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html) — writer rollback, transactional readers.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, partitioning, remote chunking.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `BATCH_STEP_EXECUTION` counters and contexts.
- [Spring Batch 5.2 — Job Restart](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html) — restartability and `JobInstance`.
- [Spring Batch 5.2 — ChunkListener API](https://docs.spring.io/spring-batch/docs/5.2.3/api/org/springframework/batch/core/ChunkListener.html) — chunk callbacks.
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — `PlatformTransactionManager` and transaction scope.
- [Spring Framework — JDBC Batch Operations](https://docs.spring.io/spring-framework/reference/data-access/jdbc/advanced.html) — `JdbcTemplate.batchUpdate` and batching.
