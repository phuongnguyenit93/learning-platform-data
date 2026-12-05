# Writers Requiring Ordering

## 1. Problem: Running Faster Without Writing Out of Order

In the **Ordering** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed architectures while preserving thread safety, retry/restart behavior, and data correctness. There is one constraint that is very easy to overlook when adding workers: **the writer may require output in a deterministic order**.

Imagine a job ingesting 100 million transactions ordered by `event_sequence`. The preceding step processes some transactions quickly and others slowly due to API calls. If 16 threads finish at arbitrary times and immediately write results, the target data could end up ordered `1, 2, 5, 3, 6, 4` instead of `1, 2, 3, 4, 5, 6`. This:

- May **not matter** if writing into a relational table and the application always queries with an appropriate key.
- Can **corrupt business logic** if each event must update an account in strictly ascending sequence order.
- Can **break the file export contract** if a CSV file must be sorted ascending by `customerId, event_sequence`.
- Can **corrupt checkpoints/publishing** if a single-threaded file writer has not closed its file while another worker concurrently writes or manages offsets.

Therefore, the first question is not “how many threads should we use?” but **“which order genuinely needs to be guaranteed, and at what boundary?”**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **read, processing, write, commit, message delivery, and output publication** order.
2. Understand why `TaskExecutor`, parallel steps, partitioning, and remote workers **do not automatically preserve global order**.
3. Identify writers requiring **total order**, **per-key order**, or simply **idempotent unordered writes**.
4. Know when to keep a **single writer** versus using **parallel staging + an ordered finalizer**.
5. Design partition keys, sequence numbers, tie-breakers, and snapshots so ordered data remains **stable across restarts**.
6. Build a Spring Batch 5.x example writing in parallel to PostgreSQL staging and exporting the final file via `ORDER BY`.
7. Preserve per-aggregate state transition order using sequence guards / optimistic concurrency.
8. Understand the limits of `SynchronizedItemStreamWriter`, reorder buffers, and message brokers.
9. Test out-of-order completion, rollbacks, crashes, duplicate deliveries, and missing sequences.
10. Measure throughput, partition skew, sort cost, and backlogs to select a practical scaling strategy.

> **Key Takeaway:** Parallelization causes tasks to **finish out of start order**. If a writer requires ordering, turn it into an **explicit architectural constraint**: sort ahead of a sequential writer, write to staging then merge/sort, or lock/route by business key. A mutex only prevents two threads from writing simultaneously; **a mutex does not restore business ordering**.

## 2. Ordering Definitions to Keep Separate

| Order Type | Meaning | Example | Automatically Preserved by Spring Batch When Scaling? |
| --- | --- | --- | --- |
| **Input/read order** | Order in which the reader returns items | File lines 1..N, SQL `ORDER BY` | Only if the reader/query is stable and invocation does not break order |
| **Processing start order** | Order items enter the processor | Item 1 starts before item 2 | Does not determine completion time |
| **Processing completion order** | Order items finish processing | Item 2's API returns before item 1 | Can invert under parallelism |
| **Writer invocation order** | Order `write(chunk)` is called | Chunk #7 hits writer before chunk #6 | Can invert with multi-threaded chunks |
| **Transaction commit order** | Order transactions commit in the database | TX for chunk #8 commits before #7 | Can invert, differing from writer call order |
| **Output presentation order** | Order consumers see when exporting a file or querying | CSV must increase by timestamp and ID | Requires a sort/serialization contract |
| **Business effect order** | Sequence of side effects mutating state | `balance` per account sequence | Must be enforced at the aggregate/sink |
| **Message delivery order** | Order broker sends / consumer receives | Event 5 arrives before event 4 | Depends on broker, key/partition, and retries |

### 2.1. Three Common Commitment Levels

**Level A — Unordered, only the correct result set is needed.** For instance, normalizing invoices into a table with `PRIMARY KEY(invoice_id)`, after which consumers query `ORDER BY invoice_id` if needed. Writes can arrive in any order as long as they are independent, deterministic, and idempotent.

**Level B — Per-business-key order (*per-key order*).** For instance, events for `accountId=42` must be applied as `seq=1,2,3...`, while events for accounts 42 and 99 can run in parallel. Partition by account, maintain a sequential consumer per group, and enforce `expectedSequence`.

**Level C — Global order (*total order*).** For instance, a single report file must have a header, rows ascending by `trade_timestamp, trade_id`, and a trailer checksum/total. If output requires an exact byte stream, you typically need a **single ordered final writer** stage or a provably equivalent merge.

### 2.2. Ordering Does Not Equal Uniqueness

A set of records can be written in order yet contain **duplicates**:

```text
1, 2, 2, 3, 4
```

Or every ID appears once yet in the wrong order:

```text
1, 3, 2, 4
```

Two independent check suites are required:

1. **Uniqueness/coverage:** no missing and no duplicate business effects.
2. **Ordering:** every adjacent pair and every per-key sequence satisfies the comparator/sequence contract.

`JobRepository` and checkpoints assist restarts but do not automatically enforce these two guarantees at the business sink.

## 3. Why Parallelism Inverts Order

Suppose a reader sequentially returns items `1,2,3,4`. Item 2 takes 1 second; item 1 takes 8 seconds. With two threads:

```mermaid
sequenceDiagram
    participant R as Reader
    participant A as Thread A
    participant B as Thread B
    participant W as Writer
    R->>A: item 1
    R->>B: item 2
    B->>W: item 2 finishes first
    Note over A: item 1 waiting on API
    A->>W: item 1 finishes later
    Note over W: Write order is 2,1 without a barrier
```

**Reading in order does not imply writing in order** during concurrent processing. Even if two threads lock around the writer, whichever thread acquires the lock first depends on the scheduler and processing time. An `ORDER BY` on the reader SQL **does not** turn a multi-threaded writer into a sorted writer.

### 3.1. Multi-Threaded Chunk Step

In a multi-threaded step using a `TaskExecutor`, multiple chunks can process concurrently within **the same StepExecution**. Depending on configuration/version, chunk completion/commit order can differ from read order. Spring Batch does not promise global write order when concurrency is enabled.

`FlatFileItemReader`/`FlatFileItemWriter` hold mutable state and should not be assumed thread-safe. `@StepScope` is scoped per **StepExecution**, not per thread: multiple chunk threads of the **same** step can still share the same reader/writer instance.

### 3.2. Parallel Steps (`split`)

Two branches run step A and step B in parallel. There is no guarantee that A's results are always written/published before B merely because A appears first in the DSL. If the next step needs outputs from both branches, place a **join after the split** followed by a deterministically ordered finalizer.

### 3.3. Partitioning

A `PartitionStep` splits input into partitions such as `ids:1-1000` and `ids:1001-2000`. The worker for the second region can finish before the first.

```mermaid
flowchart LR
    M["Manager PartitionStep"] --> P0["partition0: IDs 1..1000"]
    M --> P1["partition1: IDs 1001..2000"]
    M --> P2["partition2: IDs 2001..3000"]
    P1 --> S[("Staging, written across multiple transactions")]
    P0 --> S
    P2 --> S
    S --> F["Finalizer ORDER BY ID"]
    F --> O["Final file / business publish"]
```

Each worker step can read sequentially within its partition, yet **there is no global ordering across partitions**. `gridSize` is a sizing hint for the partitioner; it is neither a global re-sorter nor the sole concurrency limit.

### 3.4. Remote Chunking and Remote Partitioning

- **Remote chunking:** the manager typically runs the reader and sends `ChunkRequest`s to workers. Workers can return `ChunkResponse`s out of request order; lost replies/redeliveries complicate out-of-manager ordering further. Do not assume a separate `StepExecution` exists per chunk.
- **Remote partitioning:** the manager emits `StepExecutionRequest`s, each worker handles one partition; `StepExecution` update order and worker reply order are non-deterministic cluster-wide.

**Never use reply arrival order as output order.** Replies are protocol lifecycle/transport signals, not business data sort keys.

## 4. Writer Types and What They Actually Require

| Writer / Sink | Is Ordering Usually Required? | Reason and Conditions |
| --- | --- | --- |
| `JdbcBatchItemWriter` writing independent rows by unique key | Usually no global order needed | SQL tables are relational sets; subsequent queries must use `ORDER BY` |
| Appending to a single CSV file | Requires contractual line order | Byte offsets, headers/footers, checkpoints |
| Writing one file per partition | Only in-file order if format requires it | Needs merge/sort if a single global file is desired |
| Updating balances via event sequences | Usually requires **per-account order** | Later events depend on prior events |
| Publishing events to Kafka by entity key | Requires key-based order if consumers depend on it | Must route properly and prevent out-of-order retries/replays |
| Writing timestamped snapshots | Write order may not matter, but needs deterministic latest version | Compare-and-set / version guard |
| Producing report files with trailer checksums | Requires output byte order and finalization | Other workers must not append after the trailer |
| Calling state-mutating HTTP APIs | Depends on API contract | Retries can invert execution and side-effect order |

### 4.1. SQL Tables Have No Implicit Order

Even when `INSERT` statements execute in ascending ID order, **a `SELECT` without `ORDER BY` makes no ordering promise**. Never infer from physical page layout, clustered indexes, or insertion order that later queries will always read in that exact sequence.

Example deterministic query:

```sql
SELECT invoice_id, customer_id, amount
FROM invoice_result
WHERE business_date = :businessDate
ORDER BY event_time ASC, invoice_id ASC;
```

`invoice_id` serves as a tie-breaker when multiple events share `event_time`. If a comparator cannot distinguish two rows, their relative order **can still vary across runs**, especially when parallel queries, pagination, or database query plans change.

### 4.2. A Writer Requiring Global Order Can Be an Intentional Throughput Bound

If there is a single output file where every row must appear in a completely deterministic order, **a sequential bottleneck at the publication stage is unavoidable**. You can scale CPU/I/O-heavy upstream steps, but you cannot expect 16 writers appending concurrently to one byte stream to produce valid order automatically.

The optimization goal is **shrinking the sequential section**: let 16 workers parse/validate/enrich in parallel, then let one final writer perform only simple sequential writes over already-sorted data.

## 5. Approaches That Sound Right But Are Insufficient

### 5.1. Simply Locking the Writer With `synchronized`

```java
// Illustrates the logical fallacy: mutex protects the critical section,
// does NOT guarantee item 1 arrives before item 2.
synchronized (writerLock) {
    writer.write(chunk);
}
```

A synchronized writer or `SynchronizedItemStreamWriter` wrapper (used with an appropriate Spring Batch version) prevents **two concurrent `write()` calls**, yet the thread holding chunk #8 can still acquire the lock **before** the thread holding chunk #7. It is not a *sorter*, *sequence barrier*, or global commit-order enforcer. Moreover, lock serialization can turn writer throughput into a bottleneck.

### 5.2. Simply Increasing `gridSize` or Thread Pool Size

Adding workers typically increases **out-of-order** chunk completions rather than restoring order. `gridSize(16)` does not mean “Spring Batch will write partition0, then partition1, ... partition15”. `PartitionHandler` coordinates worker execution, not an ordered merge writer.

### 5.3. Adding `ORDER BY` at the Reader Followed by Parallel Processing

An SQL reader returning `id=1,2,3,...` can still write `1,3,2,...` if processors/chunks execute asynchronously. If the writer requires global order, you need **serialization/reordering at the write boundary** or a post-parallel sort stage.

### 5.4. Relying Solely on `StepExecution` or Message Sequence

`StepExecutionId` and `JobExecutionId` identify an **execution attempt**, not a stable business order across restarts. Transport sequence numbers may be assigned by the broker at a scope unrelated to business order; message IDs or reply arrival times **do not** accurately represent `event_sequence`.

### 5.5. Using Unstable Offsets on Restart

A reader saving line positions when the source file gets overwritten, or an SQL query lacking a unique `ORDER BY`, can resume from the wrong record after a crash. Ordering requires **input snapshots/versions, deterministic comparators, and compatible checkpoints**.

## 6. Architecture Matrix by Ordering Requirement

| Requirement | Preferred Choice | What Can Scale? | Trade-Off |
| --- | --- | --- | --- |
| Single CSV sorted by global key | **Parallel staging → ordered finalizer** | Parsing, enrichment, DB staging | Sort + one sequential writer |
| Per-account updates in exact sequence | **Per-key routing + sequence guard** | Parallelism across accounts | Hot keys can become stragglers |
| Independent table, queries need sorting | **Parallel JDBC upsert**, `ORDER BY` on read | Full processing and writes | Index/sort cost at query time |
| Very small file, strict ordering | Single-threaded chunk step | No complex scaling needed | Bounded throughput |
| Multiple independent output files | One writer/partition, separate files | Each partition | Consumer must understand manifest |
| Stream with bounded out-of-order | Keyed bounded reorder buffer + watermark | Worker parse/compute | Memory/backpressure, gaps, and durability |
| Unbounded late-arriving events | Durable staging/sort or replay workflow | Parallel ingestion | Higher latency; cannot publish “complete” immediately |
| External API requiring sequence | One pipeline per key, idempotency token, and ACK | Parallelism across keys | Requires contract with target API |

> If ordering is only needed for **presentation or export**, never force all upstream steps to run sequentially. Keep business processing parallelizable and sort **right where the ordered output is produced**.

## 7. Key Pattern: Parallel Staging Followed by an Ordered Finalizer

Suppose 10 million invoices must be normalized and exported into **a single file**, sorted ascending by `event_sequence, source_id`. Normalization may be slow due to CPU/HTTP calls, whereas CSV writing only needs formatting and sequential I/O.

Instead of having multiple workers open the final CSV simultaneously, split into two phases:

**Phase A — Parallel stage:** workers process arbitrary partitions and write normalized rows into staging **keyed by a stable key**. No ordered writes into the database are needed.

**Phase B — Ordered export:** after all partitions complete and data is reconciled, a single step reads staging with `ORDER BY event_sequence, source_id` and writes **one final staging file**. A controlled publish step promotes that file to official output.

```mermaid
flowchart TD
    IN[("Immutable input snapshot")] --> SPLIT["Partitioner with fixed plan"]
    SPLIT --> A["Worker partition A"]
    SPLIT --> B["Worker partition B"]
    SPLIT --> C["Worker partition C"]
    A --> ST[("Staging PostgreSQL<br/>unique(run_key, source_id)")]
    B --> ST
    C --> ST
    ST --> GATE{"All partitions COMPLETED?<br/>Coverage/checksum pass?"}
    GATE -->|"No"| HOLD["FAIL / hold; do not publish"]
    GATE -->|"Yes"| SORT["Single ordered reader<br/>ORDER BY sort_seq, source_id"]
    SORT --> WR["Single FlatFileItemWriter<br/>staging/final.csv.tmp"]
    WR --> CHECK["Verify row count, trailer,<br/>checksum / close"]
    CHECK --> PUB["Publish immutable result"]
```

### 7.1. Benefits and Costs

| Benefit | Trade-Off |
| --- | --- |
| Workers run independently without waiting on each other in the hot path | Requires staging database/disk |
| No contention writing to a single file | Must sort or perform an ordered index scan |
| Each partition can retry/restart from its own checkpoint | Must keep input and partition plan stable |
| Clear checkpoints and evidence in staging | Requires staging cleanup per retention policy |
| Deterministic final output with tie-breaker | Final writer remains a sequential point |
| Full dataset can be verified prior to publication | End-to-end latency includes the export phase |

### 7.2. Why Does the Finalizer Run After the Manager?

A `Job` can declare:

```text
partitionManagerStep
        |
        v
orderedExportStep
        |
        v
publishStep
```

Under default flow semantics, the next step starts only after the partition manager step finishes successfully. If one worker fails, the manager fails and **the finalizer never starts**. If you want to allow skips or partial exports, express it via an **explicit business quality gate** rather than configuring the flow to ignore errors arbitrarily.

### 7.3. When Should It Be Split Into Two Jobs?

If export must run separately at closing time, staging requires long retention, or manager/workers have distinct lifecycles, split into:

- `ingestJob`: parallel ingest and staging verification.
- `exportJob`: reads a “sealed” staging snapshot, sorts/merges, and publishes.

However, there must be a **manifest state/version** linking the two jobs, rather than trusting table names or staging paths alone. If `exportJob` runs before `ingestJob` seals the snapshot, outputs can miss rows or have inconsistent ordering.

## 8. PostgreSQL Schema: Deterministically Ordered Staging

A clean design:

```sql
CREATE TABLE ordered_invoice_stage (
    run_key        VARCHAR(120) NOT NULL,
    source_id      BIGINT NOT NULL,
    sort_seq       BIGINT NOT NULL,
    account_id     VARCHAR(80) NOT NULL,
    amount         NUMERIC(18, 2) NOT NULL,
    payload_hash   CHAR(64) NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_key, source_id)
);

CREATE INDEX idx_ordered_invoice_stage_export
    ON ordered_invoice_stage(run_key, sort_seq, source_id);
```

This is an **application table**, not a standard `BATCH_*` table. Meaning:

- `run_key`: stable identity for the snapshot/data run; must align with `JobInstance`/manifest.
- `source_id`: immutable logical ID of the source record in the run.
- `sort_seq`: required business sort key.
- `account_id` and `amount`: normalized data.
- `payload_hash`: detects **same identity with a different payload** after replay/restart.
- Index `(run_key, sort_seq, source_id)` assists ordered exports, though the database may still choose a sort plan depending on filters/statistics.

### 8.1. Never Choose a Timestamp-Only Comparator

```sql
-- Missing tie-breaker: two rows with identical timestamp can swap order.
SELECT * FROM ordered_invoice_stage
WHERE run_key = :runKey
ORDER BY event_time;
```

If an `event_time` column exists but is not unique, rows sharing a timestamp **lack a total order**. In the schema above, the complete comparator is:

```sql
SELECT source_id, sort_seq, account_id, amount
FROM ordered_invoice_stage
WHERE run_key = :runKey
ORDER BY sort_seq ASC, source_id ASC;
```

`source_id` is unique within `run_key`, so `(sort_seq, source_id)` defines a total order over the run's dataset. When a sort key can be `NULL`, also specify `NULLS FIRST/LAST` and stable normalization.

### 8.2. Staging Writer Must Be Idempotent and Detect Conflicts

PostgreSQL upsert example for the same source identity:

```sql
INSERT INTO ordered_invoice_stage (
    run_key, source_id, sort_seq, account_id, amount, payload_hash
) VALUES (
    :runKey, :sourceId, :sortSeq, :accountId, :amount, :payloadHash
)
ON CONFLICT (run_key, source_id)
DO UPDATE SET
    sort_seq = EXCLUDED.sort_seq,
    account_id = EXCLUDED.account_id,
    amount = EXCLUDED.amount
WHERE ordered_invoice_stage.payload_hash = EXCLUDED.payload_hash;
```

When replaying **the same payload**, the update is semantically a no-op. If `run_key/source_id` matches yet the hash differs, the `WHERE` clause does not match and PostgreSQL reports **0 rows affected** for that statement. The writer can enable `assertUpdates(true)` to fail instead of **silently overwriting** previously committed data.

**Condition:** the hash must be computed over **the entire canonical payload governing row semantics**, including `sourceId/sortSeq/accountId/amount` and normalization rule version. If the hash covers only `amount`, a record with the same amount but a different `sortSeq` would slip past the guard. Hashing is a conflict-detection mechanism, **not a substitute** for keeping the input snapshot immutable.

### 8.3. Pre-Export Reconciliation

```sql
-- How many source records have been staged?
SELECT COUNT(*) AS staged_count
FROM ordered_invoice_stage
WHERE run_key = :runKey;

-- Sequence range, useful for diagnostics (not enough to prove coverage).
SELECT
    MIN(sort_seq) AS min_seq,
    MAX(sort_seq) AS max_seq,
    COUNT(*) AS actual_rows
FROM ordered_invoice_stage
WHERE run_key = :runKey;

-- Detect duplicate sequences if the contract requires unique sort_seq.
SELECT sort_seq, COUNT(*) AS duplicates
FROM ordered_invoice_stage
WHERE run_key = :runKey
GROUP BY sort_seq
HAVING COUNT(*) > 1;
```

If business rules allow multiple records with the same `sort_seq`, the duplicate query above is purely **diagnostic**, not an error; `source_id` acts as the tie-breaker. To prove coverage, compare the staged `source_id` set against **the frozen source manifest** or source checksums/totals.

## 9. Spring Batch 5.x: Configuring Parallel Staging Workers

Example using **Java 17+, Spring Batch 5.x, PostgreSQL**. Input is a `invoice_source(id, sort_seq, account_id, amount)` table snapshotted for the run. For each partition, a worker reads an `id` range, normalizes data, and writes to staging; workers may commit **out of `sort_seq` order** because the finalizer will sort afterward.

### 9.1. Model Records

```java
import java.math.BigDecimal;

record SourceInvoice(
    long id,
    long sortSeq,
    String accountId,
    BigDecimal amount
) {}

record StagedInvoice(
    String runKey,
    long sourceId,
    long sortSeq,
    String accountId,
    BigDecimal amount,
    String payloadHash
) {}
```

These DTOs can live in an application package. All `@Bean` snippets below belong inside one or more appropriate `@Configuration` classes; provide `JobRepository`, `PlatformTransactionManager`, `DataSource`, and the Spring Batch metadata schema.

### 9.2. Partitioner by Stable ID Ranges

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

record FrozenRange(long fromId, long toId) {}

@Bean
Partitioner invoiceRangePartitioner() {
    // Production: load from an immutable manifest for the same JobInstance.
    List<FrozenRange> ranges = List.of(
        new FrozenRange(1, 250_000),
        new FrozenRange(250_001, 500_000),
        new FrozenRange(500_001, 750_000),
        new FrozenRange(750_001, 1_000_000)
    );

    return gridSize -> {
        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();
        for (FrozenRange range : ranges) {
            String name = "range_" + range.fromId()
                + "_" + range.toId();

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", range.fromId());
            context.putLong("toId", range.toId());
            contexts.put(name, context);
        }
        return contexts;
    };
}
```

`gridSize` here is a **hint**, not a partition identifier. The partitioner returns four partitions even if `gridSize(8)` is configured. The same `JobInstance` must **keep exact partition names and source ranges** across restarts. If counts/ranges change, old partition checkpoints must never be arbitrarily applied to new data.

### 9.3. Per-`StepExecution` Reader

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<SourceInvoice> invoicePartitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<SourceInvoice>()
        .name("invoicePartitionReader")
        .dataSource(dataSource)
        .sql("""
            SELECT id, sort_seq, account_id, amount
            FROM invoice_source
            WHERE id BETWEEN ? AND ?
            ORDER BY id
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, fromId);
            ps.setLong(2, toId);
        })
        .rowMapper((rs, rowNum) -> new SourceInvoice(
            rs.getLong("id"),
            rs.getLong("sort_seq"),
            rs.getString("account_id"),
            rs.getBigDecimal("amount")))
        .saveState(true)
        .build();
}
```

`ORDER BY id` defines read order **within the partition range**, not global export ordering. `saveState(true)` supports reader checkpointing via `ExecutionContext`; stability also depends on input snapshots and unique ordering. `@StepScope` creates a reader instance per worker `StepExecution` rather than sharing a singleton cursor across partitions.

### 9.4. Deterministic Processor and Payload Hash

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
ItemProcessor<SourceInvoice, StagedInvoice> invoiceStageProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return item -> {
        var amount = item.amount().setScale(
            2, java.math.RoundingMode.HALF_UP);

        // Delimiter and version are canonical examples.
        // Production: use length-prefixed/canonical encoding to avoid ambiguity.
        String canonical = "STAGE_V1|" + item.id() + "|"
            + item.sortSeq() + "|" + item.accountId() + "|"
            + amount.toPlainString();
        String hash;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            hash = HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 unavailable", error);
        }

        return new StagedInvoice(
            runKey, item.id(), item.sortSeq(),
            item.accountId(), amount, hash);
    };
}
```

If `accountId` contains `|`, a naive delimiter-based canonical string can become ambiguous. In production, use **length-prefixed or explicitly escaped canonical serialization**, tagged with the canonical/hash version. For ordering, ensure comparison values (timezone, decimal normalization, collation) are also pinned for the run.

### 9.5. Staging Writer Independent of Worker Arrival Order

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<StagedInvoice> invoiceStageWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<StagedInvoice>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO ordered_invoice_stage (
                run_key, source_id, sort_seq,
                account_id, amount, payload_hash
            ) VALUES (
                :runKey, :sourceId, :sortSeq,
                :accountId, :amount, :payloadHash
            )
            ON CONFLICT (run_key, source_id)
            DO UPDATE SET
                sort_seq = EXCLUDED.sort_seq,
                account_id = EXCLUDED.account_id,
                amount = EXCLUDED.amount
            WHERE ordered_invoice_stage.payload_hash
                  = EXCLUDED.payload_hash
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("runKey", item.runKey())
                .addValue("sourceId", item.sourceId())
                .addValue("sortSeq", item.sortSeq())
                .addValue("accountId", item.accountId())
                .addValue("amount", item.amount())
                .addValue("payloadHash", item.payloadHash()))
        .assertUpdates(true)
        .build();
}
```

This is **PostgreSQL-specific SQL**. `assertUpdates(true)` requires every item in the batch write to report a valid affected row count; if a conflict is rejected due to a hash mismatch and its update count is 0, the writer must **fail** instead of silently continuing. Test JDBC driver/SQL batch-update behavior in integration tests. Never casually switch to `ON CONFLICT DO NOTHING` if that hides payload mismatches.

This writer can be invoked concurrently by multiple partition workers provided the database, driver, and bean usage have no out-of-contract shared mutable state. Staging logic itself is **set-based and idempotent on the primary key**, requiring no arrival ordering across partitions. If the same `source_id` enters two partitions due to a faulty split plan, the unique key prevents duplicate rows with the same identity yet **cannot fix coverage errors**; inspect the manifest.

### 9.6. Worker Step, Manager Step, and Job

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step stageInvoiceWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<SourceInvoice> invoicePartitionReader,
        ItemProcessor<SourceInvoice, StagedInvoice> invoiceStageProcessor,
        JdbcBatchItemWriter<StagedInvoice> invoiceStageWriter) {

    return new StepBuilder("stageInvoiceWorker", repository)
        .<SourceInvoice, StagedInvoice>chunk(250, transactionManager)
        .reader(invoicePartitionReader)
        .processor(invoiceStageProcessor)
        .writer(invoiceStageWriter)
        .build();
}

@Bean
TaskExecutor stageExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("stage-invoice-");
    executor.initialize();
    return executor;
}

@Bean
Step stageInvoiceManager(
        JobRepository repository,
        @Qualifier("stageInvoiceWorker") Step worker,
        Partitioner invoiceRangePartitioner,
        @Qualifier("stageExecutor") TaskExecutor executor) {

    return new StepBuilder("stageInvoiceManager", repository)
        .partitioner("stageInvoiceWorker", invoiceRangePartitioner)
        .step(worker)
        .gridSize(8)
        .taskExecutor(executor)
        .build();
}
```

The `TaskExecutor` has four threads, `gridSize` is 8, and the partitioner returns four ranges. Workers can write rows in any order; the unique staging key and globally ordered finalizer guarantee the output. This is **local partitioning**; remote partitioning requires appropriate `PartitionHandler`/message channels, worker deployments, and repository/transport setup.

## 10. Ordered Finalizer: One Sorted Reader, One File Writer

Once the manager finishes, the finalizer opens a staging query with `ORDER BY sort_seq, source_id`. Because the file writer must emit one row after another, this step **does not enable multi-threaded chunks or partitioning**.

### 10.1. Reader Querying Staging in Total Order

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<StagedInvoice> orderedStageReader(
        DataSource dataSource,
        @Value("#{jobParameters['runKey']}") String runKey) {

    return new JdbcCursorItemReaderBuilder<StagedInvoice>()
        .name("orderedStageReader")
        .dataSource(dataSource)
        .sql("""
            SELECT run_key, source_id, sort_seq,
                   account_id, amount, payload_hash
            FROM ordered_invoice_stage
            WHERE run_key = ?
            ORDER BY sort_seq ASC, source_id ASC
            """)
        .preparedStatementSetter(ps -> ps.setString(1, runKey))
        .rowMapper((rs, rowNum) -> new StagedInvoice(
            rs.getString("run_key"),
            rs.getLong("source_id"),
            rs.getLong("sort_seq"),
            rs.getString("account_id"),
            rs.getBigDecimal("amount"),
            rs.getString("payload_hash")))
        .saveState(true)
        .build();
}
```

The query has a supporting sort-key index, yet the database might still select a sort plan; **measure `EXPLAIN (ANALYZE, BUFFERS)` on test data** rather than assuming the index is always used. For tens of millions of rows, configure cursor/fetch size, connection timeouts, isolation/snapshot, and memory properly.

**The finalizer's input must be “sealed”.** If another worker still inserts rows into `ordered_invoice_stage` while the finalizer reads via a cursor, results can miss rows or differ on restart. Step flow waits for the manager to finish, but across multiple processes or duplicate operator runs you still need ownership/manifest gates so another run cannot keep writing under the same `runKey`.

### 10.2. `FlatFileItemWriter` Writing to a Stable Staging Output Path

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
FlatFileItemWriter<StagedInvoice> orderedCsvWriter(
        @Value("#{jobParameters['outputTempPath']}") String tempPath) {

    return new FlatFileItemWriterBuilder<StagedInvoice>()
        .name("orderedCsvWriter")
        .resource(new FileSystemResource(tempPath))
        .encoding("UTF-8")
        .headerCallback(w ->
            w.write("source_id,account_id,amount"))
        .lineAggregator(item ->
            item.sourceId() + ","
            + quoteCsv(item.accountId()) + ","
            + item.amount().toPlainString())
        .saveState(true)
        .shouldDeleteIfEmpty(true)
        .build();
}

// Utility method in the same @Configuration/class (or static import).
private static String quoteCsv(String value) {
    return "\"" + value.replace("\"", "\"\"") + "\"";
}
```

Notes:

- `outputTempPath` must be **a staging path allocated exclusively for the JobInstance/runKey**, kept constant across restarts of the same logical execution. Never pass external input into a path without traversal/symlink validation.
- Multiple workers must never open the same output path with `FlatFileItemWriter`. The finalizer is **a single sequential StepExecution**.
- `saveState(true)` enables restart via `ExecutionContext`; keep writer/resource names consistent and **never externally edit/truncate the temp file**.
- The header is emitted by the writer, while file contents should be published **only after the writer closes cleanly and reconciliation passes**.
- `quoteCsv` escapes quotes and delimiters using CSV quoted fields. If strings contain embedded newlines, output can still have **a single CSV record spanning multiple physical lines**; consumers must use a compliant CSV parser rather than counting newlines for record counts.
- File output is outside the JDBC transaction holding checkpoints. Spring Batch includes resource restart/truncation logic, but **does not promise ACID atomicity between database commits and filesystem bytes**; crash tests and publish gates are mandatory.

### 10.3. Export Step and Job Flow

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step orderedExportStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<StagedInvoice> orderedStageReader,
        FlatFileItemWriter<StagedInvoice> orderedCsvWriter) {

    return new StepBuilder("orderedExportStep", repository)
        .<StagedInvoice, StagedInvoice>chunk(1_000, transactionManager)
        .reader(orderedStageReader)
        .writer(orderedCsvWriter)
        .build();
}

@Bean
Job orderedInvoiceJob(
        JobRepository repository,
        @Qualifier("stageInvoiceManager") Step manager,
        @Qualifier("orderedExportStep") Step export) {

    return new JobBuilder("orderedInvoiceJob", repository)
        .start(manager)
        .next(export)
        .build();
}
```

The sample creates a two-step **stage → export** Job. In production, add **separate quality-gate and publish steps** if the contract forbids exposing unverified output to consumers. For example:

```text
stageInvoiceManager  ->  reconcileStageStep
                     ->  orderedExportStep
                     ->  verifyAndPublishStep
```

Do not call a “CSV published” merely because `orderedExportStep` transitioned to `COMPLETED`. Publishing must verify staging ownership, checksum/record count, write a manifest/ready marker, and block competing publishers from releasing an unverified version.

### 10.4. Staging Data and Exported File Must Share the Same Snapshot

An often-missed requirement: if `orderedExportStep` restarts after a crash, the `ORDER BY` query must observe **the exact same row set**. Workers finishing as `COMPLETED` and a snapshotted input do not stop an external process from mutating the staging table.

Safeguards:

1. Issue an immutable `runKey` tied to identifying `JobParameters` and the manifest.
2. Forbid inserts/updates/deletes on staging rows once the run is sealed.
3. Separate processing permissions from export/publish permissions; verify run state before reading.
4. Never run two `orderedExportStep`s concurrently on the same `runKey/outputTempPath`.
5. If corrections are needed, create a **new staging run version** or a dedicated correction process rather than mutating data silently during export.

## 11. Publishing Ordered Output and Restarting After Crash

### 11.1. Never Let Consumers Read a File While It Is Being Written

`/reports/invoices-2026-11-26.csv` should appear only after the file is finished. The export worker can write to:

```text
/reports/staging/invoices-2026-11-26-run17.csv.tmp
```

After completing and closing the file, the publisher can:

- Verify record count and SHA-256/checksum against staging.
- Verify **first/last sort keys** and whole-file sequence ordering.
- Ensure only **one version wins** per run/manifest state.
- On supporting filesystems, use an atomic move **within the same filesystem**.
- With object storage, use immutable keys + versioned manifests/pointers; **never assume object rename is atomic**.

### 11.2. Java NIO Example Illustrating Atomic Move

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publishIfAtomicMoveSupported(
        Path tempFile, Path finalFile) throws IOException {

    // Before calling: writer closed, file verified,
    // publish ownership belongs to the right run/version.
    Files.move(
        tempFile,
        finalFile,
        StandardCopyOption.ATOMIC_MOVE
    );
}
```

`ATOMIC_MOVE` may be unsupported by the filesystem and throw `AtomicMoveNotSupportedException`. It does not by itself guarantee power-loss durability or stop another publisher from writing `finalFile`. For strict no-overwrite guarantees, you need an **exclusive ownership / conditional publish protocol**, because `Files.exists()` followed by move is not race-free.

### 11.3. Failure Windows Around the Finalizer

| Crash Point | What Can Happen | Recovery Strategy |
| --- | --- | --- |
| Before export | Staging completed, no CSV yet | Run finalizer against the same sealed snapshot |
| Mid-export between chunks | Temp file holds prefix, chunk checkpoints recorded | Restart writer/resource per contract, re-verify |
| After file closed, before publish | Temp file complete, not yet published | Verify then execute idempotent publish retry |
| During publish | Pointer/final file switch state may be uncertain | Inspect version/manifest state before retrying |
| After publish, before final JobRepository status | Consumers may already see the file | Publish operation must be idempotent, never blindly overwrite on retry |
| Another worker unexpectedly adds staging rows | Export misses/gains rows relative to sealed run | Forbid writes after seal; fail reconciliation |

**Data order** and **publication order** are two independent contracts. Producing a properly sorted CSV yet publishing twice with differing checksums is still a system failure.

## 12. Is a Sequential Writer Necessarily Slow?

Not always. Suppose each record takes 15 ms for an API call, but only 0.03 ms to serialize to CSV. Running the whole pipeline serially makes HTTP a massive bottleneck; running enrichment in parallel and having the finalizer only serialize allows a single writer to sustain tens of thousands of records/s depending on disk/network.

### 12.1. Approximate Throughput Formula

If staging and export phases run **sequentially**:

\[
T_{\mathrm{total}}=T_{\mathrm{stage}}+T_{\mathrm{export}}+T_{\mathrm{publish}}.
\]

Suppose the staging phase has `P` partitions and `W` worker slots. When each partition cannot be split finer, an intuitive lower bound on stage time is:

\[
T_{\mathrm{stage}} \ge
\max\left(
\frac{\sum_{p=1}^{P}w_p}{W},
\max_p w_p
\right)
\text{overhead},
\]

where `w_p` is the work duration of partition `p` under assumed resource conditions. This formula ignores shared-resource contention yet highlights two limiting forces: **total workload/W** and **the slowest partition**.

If the finalizer writes 50,000 rows/s, 10 million rows will require **at least roughly 200 seconds** for output alone, excluding sort/query, flush, checksum, disk, and publish. This is an arithmetic illustration, not a Spring Batch benchmark.

### 12.2. Optimizing in the Right Place

- Measure parse/enrichment CPU, network calls, staging DB IOPS, and ordered export bytes/s separately.
- If export is 5% of total runtime, keeping a single writer is usually more reliable than complex optimizations.
- If export is 70%, consider multiple **sorted shard files** merged by key, or an external-sort / streaming-merge pipeline with a clear contract.
- Output compression can make the finalizer CPU-bound; measure compression, buffering, and I/O instead of adding unrelated workers.
- Tuning the finalizer's `chunk(1000)` alters commit/buffer overhead, **never turning write order parallel**.
- Ensure sort indexes/queries are efficient; never hold 10 million rows in JVM heap just to sort them.

## 13. Writers Requiring Per-Business-Key Ordering

A global report file is a **presentation order** problem. By contrast, when a writer updates state from an event stream, ordering can be a **business invariant**.

Example account projection system:

```text
accountId=A:
  event seq=1: OPEN
  event seq=2: CREDIT 100
  event seq=3: DEBIT  20
  event seq=4: CLOSE

accountId=B:
  event seq=1: OPEN
  event seq=2: CREDIT 50
```

Account A must process `1→2→3→4`. Account B can run concurrently with A. If `CLOSE` arrives before `CREDIT` and the API/sink allows unconditional updates, the projection becomes wrong even if all event IDs eventually appear.

### 13.1. Is Ordering Truly Required, or Just a Deterministic Merge?

Verify the business rule:

- **Independent additive totals** may not require arrival ordering, provided **deduplication** and numeric semantics hold.
- **Last-write-wins by version** does not require arrival ordering if the sink accepts only newer versions via conditional writes.
- **A state machine with state-dependent transitions** like `OPEN→ACTIVE→CLOSED` typically requires per-key sequences or version validation.
- **Settlement events with causal dependencies** need explicit sequencing rules; you cannot process arbitrarily by arrival timestamp.

If ordered mutations can be replaced with **commutative/deterministic reductions or version guards**, the system gains far more scalability. Never assume side-effecting operations are commutative merely because final outputs happen to look similar.

## 14. Per-Key Routing Pattern: Preserving Aggregate Ownership

With `accountId` as the aggregate key, use a stable mapping across `N` worker partitions:

\[
p=\operatorname{floorMod}(\operatorname{stableHash}(accountId),N).
\]

Goal: all events for the same account enter **the same logical partition**, where they are read in `accountId, sequence_no` order and processed sequentially.

```mermaid
flowchart TD
    IN["Immutable events"] --> ROUTE["Partition by accountId hash"]
    ROUTE --> P0["partition0: accounts A,D,..."]
    ROUTE --> P1["partition1: accounts B,E,..."]
    ROUTE --> P2["partition2: accounts C,F,..."]
    P0 --> W0["Worker0:<br/>per-account sequence"]
    P1 --> W1["Worker1:<br/>per-account sequence"]
    P2 --> W2["Worker2:<br/>per-account sequence"]
    W0 --> DB[("Projection DB + sequence guard")]
    W1 --> DB
    W2 --> DB
```

### 14.1. What Is Guaranteed?

If:

1. Every `accountId` routes to **one exact logical partition** under a fixed plan.
2. Within the partition, the reader delivers each account's events in ascending `sequence_no` order.
3. Each partition has only **one valid worker owner** at execution time.
4. The worker executes sequentially, never splitting events of the same account across concurrent chunk threads.
5. The writer enforces a sequence/version guard at the database or target system.

...then the system maintains **per-account ordering**, while different accounts still run in parallel.

However, **routing the same key to one partition is insufficient** if processing inside the partition runs asynchronously and writes in completion order, or if a new worker takes over while the old worker can still write, allowing two owners to corrupt order. Control concurrency and ownership at **the exact side-effect boundary**.

### 14.2. Never Change Partition Count Arbitrarily on Restart

Suppose hash modulo uses `N=8`. Switching to `N=16` can assign the same account to a different partition. Within the same `JobInstance`, that creates an ownership/`ExecutionContext` mismatch incompatible with old checkpoints.

Keep `partitionPlanVersion` and `N` immutable in the manifest. To rebalance in a future run, create a new plan/version with an ownership handover protocol so two owners never write during an overlap window.

### 14.3. Illustrative Java Routing Logic

```java
import java.util.Objects;

record KeyRoutingPlan(int partitionCount, String planVersion) {
    KeyRoutingPlan {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException(
                "partitionCount must be positive");
        }
        Objects.requireNonNull(planVersion);
    }

    int partitionOf(String accountId) {
        // String.hashCode() is deterministic for the same Java string,
        // but N and canonical form must stay fixed in the plan.
        return Math.floorMod(
            Objects.requireNonNull(accountId).hashCode(),
            partitionCount);
    }
}
```

This hash illustrates **consistent routing under a plan**. In production, define `accountId` normalization, hash version, skew/hot-key strategy, and cross-system/language compatibility. Never rely on unstable `Map` iteration order, random seeds, or changing partition counts across attempts.

### 14.4. Hot Keys: A Bottleneck That Adding Threads Cannot Fix

If account A has 10 million events while 999,999 other accounts have 10 events each, A's partition still stretches runtime because A's sequence must be preserved. Scaling workers from 8 to 64 speeds up all other accounts, yet **cannot make A process 64 causally dependent events concurrently**.

You can optimize by:

- Running **order-independent work** (parsing, enrichment, validation) upstream in parallel.
- Folding A's events into a deterministic state transition / batch fold if business logic allows.
- Snapshotting/versioning/checkpointing aggregates to avoid replaying from zero.
- Maintaining one efficient sequential writer **per hot key** rather than breaking causal order just to raise CPU utilization.
- Splitting truly independent sub-aggregates if the business domain genuinely decomposes.

## 15. Database Sequence Guards: Protecting Against Out-of-Order Messages

Routing reduces out-of-order likelihood, yet retries/redeliveries, manager failovers, or consumer bugs can still deliver `seq=4` before `seq=3`. **The sink must reject out-of-order updates** rather than trusting worker sequentiality alone.

### 15.1. Projection and Ledger Schema

```sql
CREATE TABLE account_projection (
    account_id VARCHAR(80) PRIMARY KEY,
    last_seq   BIGINT NOT NULL DEFAULT 0,
    balance    NUMERIC(18, 2) NOT NULL DEFAULT 0
);

CREATE TABLE account_applied_event (
    account_id    VARCHAR(80) NOT NULL,
    sequence_no   BIGINT NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    payload_hash  CHAR(64) NOT NULL,
    applied_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (account_id, sequence_no),
    UNIQUE (event_id)
);
```

This example assumes sequences start at `1`, each account already has a row with `last_seq=0`, and each event adjusts `balance` by a delta. Production systems must also handle account creation, state transitions, corrections, tenant namespaces, and event ID uniqueness per the business domain.

### 15.2. Conditional Update Requiring Exact Expected Sequence

```sql
-- Runs inside ONE transaction, same DB as the ledger.
UPDATE account_projection
SET balance = balance + :delta,
    last_seq = :sequenceNo
WHERE account_id = :accountId
  AND last_seq = :previousSequence;
```

With `previousSequence = sequenceNo - 1`, only when **1 row** updates does the sink accept the event. Next, insert into the ledger:

```sql
INSERT INTO account_applied_event (
    account_id, sequence_no, event_id, payload_hash
) VALUES (
    :accountId, :sequenceNo, :eventId, :payloadHash
);
```

Both SQL statements **must share the same transaction**. If the ledger insert fails due to a duplicate event ID or constraint, the transaction rolls back the `balance/last_seq` update too. If the update affects 0 rows, **do not insert into the ledger**; query current state and classify duplicate vs. gap vs. conflict.

### 15.3. Classifying Zero-Row Updates

```text
received event seq=S; projection has last_seq=L

if L == S-1:
    possible contention; retry transaction with bounds
elif L >= S:
    stale or redelivered event:
       look up account_applied_event(account_id, S)
       same eventId and payloadHash -> ALREADY_APPLIED
       otherwise -> CONFLICT, FAIL/hold
else (L < S-1):
    missing one or more earlier events:
       DEFER/PENDING_GAP, wait for missing sequence
       do not update balance across the gap
```

In practice, after an `UPDATE` returns 0 rows due to predicate mismatch, **re-read state under an appropriate transaction/isolation level** and handle races. With concurrent writers, PostgreSQL row locks/unique constraints serialize writes, but you must test lock waits/deadlocks and apply bounded whole-transaction retries where appropriate.

### 15.4. Illustrative Java Service for Sequence-Guarded Transactions

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

record AccountEvent(
    String accountId, long seq,
    String eventId, BigDecimal delta,
    String payloadHash
) {}

enum SequenceResult { APPLIED, ALREADY_APPLIED, GAP }

final class AccountSequenceWriter {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;

    AccountSequenceWriter(
            JdbcTemplate jdbc,
            TransactionTemplate transactions) {
        this.jdbc = jdbc;
        this.transactions = transactions;
    }

    SequenceResult apply(AccountEvent e) {
        return transactions.execute(status -> {
            int updated = jdbc.update("""
                UPDATE account_projection
                SET balance = balance + ?, last_seq = ?
                WHERE account_id = ? AND last_seq = ?
                """,
                e.delta(), e.seq(),
                e.accountId(), e.seq() - 1);

            if (updated == 1) {
                // Within the same transaction: if INSERT fails,
                // the projection UPDATE must roll back with it.
                jdbc.update("""
                    INSERT INTO account_applied_event
                    (account_id, sequence_no, event_id, payload_hash)
                    VALUES (?, ?, ?, ?)
                    """,
                    e.accountId(), e.seq(),
                    e.eventId(), e.payloadHash());
                return SequenceResult.APPLIED;
            }

            java.util.List<Long> positions = jdbc.query("""
                SELECT last_seq FROM account_projection
                WHERE account_id = ?
                """,
                (rs, row) -> rs.getLong("last_seq"),
                e.accountId());
            if (positions.isEmpty()) {
                throw new IllegalStateException("Unknown account");
            }
            long last = positions.get(0);

            if (last >= e.seq()) {
                java.util.List<Boolean> duplicates = jdbc.query("""
                    SELECT event_id, payload_hash
                    FROM account_applied_event
                    WHERE account_id = ? AND sequence_no = ?
                    """,
                    (rs, row) ->
                        rs.getString("event_id").equals(e.eventId())
                        && rs.getString("payload_hash")
                             .equals(e.payloadHash()),
                    e.accountId(), e.seq());

                if (duplicates.size() == 1 && duplicates.get(0)) {
                    return SequenceResult.ALREADY_APPLIED;
                }
                throw new IllegalStateException(
                    "Sequence conflict / missing ledger");
            }
            if (last == e.seq() - 1) {
                // Race condition or unexpected update logic.
                // Retry the entire transaction under a bounded policy;
                // do not ACK and skip this event.
                throw new org.springframework.dao.ConcurrencyFailureException(
                    "Sequence update race; retry transaction");
            }
            return SequenceResult.GAP;
        });
    }
}
```

This is an **illustrative Java 17 / Spring JDBC pattern**, not a drop-in `ItemWriter` replacement: when embedded in a chunk step, align transaction scope so it **shares resources with checkpoints and does not commit per item unexpectedly**. `SequenceResult.GAP` does not persist the event into a pending table; callers need a **durable deferral protocol** rather than treating a skipped GAP as success and permanently ACKing the message.

If multiple events for the same account are processed inside one chunk and the chunk rolls back, all projection/ledger updates in the chunk must roll back per contract. If the business transaction and `JobRepository` use separate DataSources, idempotency is still required to recover when metadata and business commits diverge.

### 15.5. Why Checking Sequence Alone Is Not Enough

If the writer receives `seq=4` after `seq=3`, and the broker redelivers `seq=4`, the second conditional update won't match, and the ledger confirms it is **the exact same prior event**. Without a payload hash in the ledger, a producer could reuse the same sequence number with a different value and be misclassified as a harmless duplicate.

**You need both sequence guards and event idempotency keys.** Sequence guards protect order; idempotency guards protect side effects on retry.

## 16. Bounded Reorder Buffers: When Should They Be Used?

Another option is letting workers compute in parallel and placing a **reorder buffer** before the writer. The buffer holds out-of-order results until the next expected sequence arrives.

Example:

```text
expectedSeq = 101

receive 103 -> buffer {103}
receive 104 -> buffer {103,104}
receive 101 -> write 101; expectedSeq=102
receive 102 -> write 102,103,104; expectedSeq=105
```

### 16.1. Algorithm Pseudocode

```text
expected = checkpoint.nextSequence
pending = ordered map<sequence, result>()

onResult(result):
    verify runKey, partitionKey, eventId, payloadHash
    if result.seq < expected:
        verify duplicate/idempotency; do not write twice
    else:
        pending.putIfAbsent(result.seq, result)

    while pending.contains(expected):
        r = pending.remove(expected)
        persist result r / writer output in valid transaction
        advance durable checkpoint to expected + 1
        expected += 1

    if pending.size() >= maxBufferedItems:
        apply backpressure, do not keep accepting unbounded items

    if gapTimeoutExpired(expected):
        fail/defer + investigate missing sequence
```

**This is an algorithmic model, not a built-in automatic Spring Batch API.** A production implementation must handle atomicity across buffer, writer, checkpoint, and broker ACKs. If `pending` lives only in RAM, a JVM crash drops received-but-unwritten results; the manager must be able to **redeliver/recompute** them or persist the buffer durably.

### 16.2. Why Can a Buffer Cause Head-of-Line Blocking?

If `seq=101` stalls on an HTTP error for 20 minutes while `102..1,000,000` finish, the buffer or queue balloons; you cannot wait indefinitely in heap memory.

Mitigations:

- Bound `maxBufferedItems` and `maxBufferedBytes`.
- Upstream backpressure: dispatch new work only within the active window.
- Set a bounded gap deadline and a fail/quarantine policy if business rules permit.
- Support retrying/replaying **only the missing sequence** rather than the entire stream.
- For long waits, spill pending items to **durable staging** instead of holding them in memory.

### 16.3. Reorder Buffers Are Rarely Best for Large Batch Jobs

For the finite dataset of a `JobInstance`, **staging + `ORDER BY` + one finalizer** is usually far easier to audit and restart than a long-lived stream buffer. A reorder buffer fits **continuous streaming emission** with tightly bounded out-of-order skew, backpressure, and durable checkpointing/replay.

### 16.4. Watermarks Are Not Guarantees If Late Data Is Unbounded

Some streaming pipelines use a *watermark* to declare that no events older than a threshold are expected. Watermarks must rest on **source lateness contracts**, never merely `System.currentTimeMillis()` or message counts. When late data arrives outside the window, you need a correction/quarantine/rebuild policy. Otherwise, “published in order” is only an unproven assumption.

## 17. Ordering When Sending Messages and Receiving Replies From Remote Workers

In brokered architectures, at least three additional flows exist:

1. Manager **dispatches** work.
2. Broker **delivers/redelivers** requests.
3. Worker executes and sends **reply/completion**.

Never deduce:

```text
request #1 published before request #2
        => worker #1 commits before worker #2
        => reply #1 arrives before reply #2
```

None of those implications are **guaranteed** in general parallel execution. Retries, broker prefetch, consumer concurrency, network latency, and process restarts can invert every one of them.

### 17.1. Remote Chunking

The manager reads and sends `ChunkRequest`s, each carrying items for worker processors/writers. If chunk #12 replies faster than #11, the manager can receive `ChunkResponse#12` before `ChunkResponse#11`. **Response arrival order is not business write order.**

If a worker uses an ordered writer, options include:

- **Do not perform external ordered writes on remote workers:** workers normalize and write to staging, while the manager/finalizer writes by sort key.
- Keep **the sequential order-controlling writer on the manager** when contract/volume allows, distributing independent compute.
- When per-key order is needed, route/key-serialize with sequence guards; never scatter random chunks containing multiple events of the same key across uncoordinated workers.

**A `ChunkRequest` does not inherently get its own `StepExecution`.** You cannot “sort by StepExecutionId” to reconstruct chunk order. Use business sequences/correlations according to the protocol supported by your Spring Batch Integration version.

### 17.2. Remote Partitioning

The manager sends `StepExecutionRequest`s per partition; remote workers can:

- Receive requests out of publish order.
- Start partitions at different concurrency levels.
- Finish/commit and reply out of order.
- Crash after commit before replying.
- Keep working while the manager restarts without verifying the old owner.

Thus, if **one output file** is required after all partitions complete, never let workers write directly to that file concurrently; use stage/merge as shown. If **per-key state transitions** are needed, maintain keyed routing and ownership.

### 17.3. Kafka “Is Ordered” — Within What Scope?

Kafka preserves record order within **each topic-partition log** by offset. That does not create total order **across multiple topic-partitions**, and application-level parallel processing can still finish out of order even when polling in ascending offset order.

To preserve per-key order:

1. Publish with the aggregate key so records for that key route consistently to the same topic partition under a contractual partitioner.
2. Configure producer/SDK settings to preserve order across retries, batching, and multiple producers.
3. Never let consumers run concurrent independent in-flight side effects for **the same aggregate** when operations have dependencies.
4. Tie offset commits/ACKs to validly processed results, never committing past a missing event.
5. During rebalancing/partition-count changes, handle ownership handover and event ordering via an explicit protocol.
6. Keep a business sequence guard as the final line of defense against replays or out-of-order producers.

**Kafka partition order does not equal business event sequence order:** two producers can emit `seq=9` before `seq=8` even while the broker records them faithfully in append order.

### 17.4. JMS/AMQP and Multiple Consumers

A queue may dispatch messages to consumers in arrival order, yet consumer A runs slowly while consumer B runs fast and ACKs B before A. Prefetch, redelivery, consumer cancellation, and DLQs further alter execution order.

For strict per-key ordering contracts, inspect your broker's **message grouping / single-active-consumer / ordered routing** features, and **test during redelivery/rebalance**, rather than trusting FIFO queues or `concurrency=1` in one of several JVMs.

## 18. How Can Retry/Restart Break Ordering?

### 18.1. Retrying One Item Can Let Later Items Overtake It

```text
event 10 -> HTTP 503, retry after 5 seconds
event 11 -> HTTP 200 after 100 ms
event 12 -> HTTP 200 after 100 ms

If writer commits in completion order:
  11, 12, 10

If state machine requires 10 before 11:
  this is a business error
```

Ordered writers must choose:

- **Block/defer per key** until event 10 completes.
- **Stage** 11/12 and apply only once 10 commits.
- If event 10 is a poison record, apply fail/quarantine/correction policies; never let 11 jump ahead if causal dependency is mandatory.

Retry limits, exponential backoff, and jitter reduce retry storms, **not preserve business ordering automatically**.

### 18.2. Checkpoints, Commits, and Replays

Suppose an export wrote 20,000 lines and `ItemStream` metadata checkpointed at line 20,000. The worker crashes mid-line 20,001:

| Case | Risk | What to Verify |
| --- | --- | --- |
| Metadata and file state restore consistently | Can resume cleanly from line after checkpoint | Stable resource/name, file untouched |
| File contains bytes past last checkpoint | Tail line may be truncated/duplicated | Writer restart/truncate contract and checksum |
| Staging modified after checkpoint | Reader ordinal no longer points to same record | Sealed run snapshot, stable `ORDER BY` |
| Finalizer re-run as a new JobInstance | May produce a second file under a different identity | RunKey, output key, publish dedup |
| After publish, JobRepository misses final status | May republish or overwrite | Idempotent publication manifest / conditional CAS |

### 18.3. Source Identity, Sort Keys, and Execution IDs

Never use `JobExecutionId` or `StepExecutionId` as an **ordering key**: restarting the same `JobInstance` assigns new execution IDs. Business comparators must rest on **source event version/sequence + tie-breaker**.

An export contract:

```text
runKey         = invoice-close-2026-11-26-v1
inputSnapshot  = hash/sourceVersion validated
sortComparator = (sortSeq ASC, sourceId ASC)
encoding       = UTF-8
CSV dialect    = quoted fields, newline convention
outputIdentity = report/runKey/manifestVersion
```

If timezone, collation, normalization, or CSV quoting changes across attempts, **byte-for-byte reproducibility** breaks even for identical business records. Ordering guarantees must state exact comparator/dialect/version, not merely “sorted”.

### 18.4. Idempotency and Ordering Protect Two Different Dimensions

An event `seq=8` may commit once and be redelivered. Idempotency prevents applying it twice; the sequence guard prevents `seq=9` from running ahead of `8`. Using only one of the two:

- Sequence guard only, no event hash/ledger: stale duplicates might be ignored without checking whether payloads match.
- Item ledger only, no sequence guard: every event runs once, yet state transitions still apply out of order.

**For sequence-dependent side effects, you need both.**

### 18.5. Crashes of Manager and Remote Workers

If the manager JVM crashes while remote workers keep running, a new manager must not blindly re-dispatch all partitions just because replies are missing. Old workers may still be committing data or publishing files. Verify:

- `StepExecution`s in the shared `JobRepository` and related `JobExecution`s.
- Old worker processes/heartbeats/leases.
- Generation/fencing at the sink before automatically switching owners.
- Staging rows / output files already committed/published.
- Unread or delayed broker replies.

**A timeout does not prove a worker is dead.** An ordering problem can escalate into a double-writer collision on blind failover.

## 19. Observing Ordering and Diagnostic Queries

### 19.1. SQL to Check Staging Read Order

```sql
SELECT source_id, sort_seq, account_id
FROM ordered_invoice_stage
WHERE run_key = :runKey
ORDER BY sort_seq, source_id
LIMIT 100;
```

To check for missing rows, compare source IDs against staged IDs:

```sql
-- Example where input snapshot was frozen in invoice_source_snapshot.
-- Do not run if the snapshot table does not exist.
SELECT s.id
FROM invoice_source_snapshot s
LEFT JOIN ordered_invoice_stage t
  ON t.run_key = :runKey
 AND t.source_id = s.id
WHERE s.run_key = :runKey
  AND t.source_id IS NULL;
```

`invoice_source_snapshot` is an illustrative application table, not included in the required schema example in Section 8. Without that table, use the actual manifest/source checksum; never judge completeness solely from `MIN(sort_seq)` and `MAX(sort_seq)`.

### 19.2. SQL to Detect Sequence Gaps/Duplicates Per Aggregate

Assume source has `account_id, sequence_no`:

```sql
WITH x AS (
    SELECT
        account_id,
        sequence_no,
        LAG(sequence_no) OVER (
            PARTITION BY account_id
            ORDER BY sequence_no
        ) AS previous_seq
    FROM account_event_source
    WHERE run_key = :runKey
)
SELECT account_id, previous_seq, sequence_no
FROM x
WHERE previous_seq IS NOT NULL
  AND sequence_no <> previous_seq + 1
ORDER BY account_id, sequence_no;
```

This query finds **gaps between adjacent present sequences**. It does not prove sequences start at 1 or end at the expected watermark; verify against the manifest/expected last sequence.

If the source permits revisions or duplicate event IDs, run an input-validation phase to determine the **canonical event** before invoking an ordered writer.

### 19.3. Monitoring `JobRepository`

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

`JobRepository` tells you which manager/worker/finalizer ran, commit/rollback counts, and checkpoint status. However, it **does not store global business sequences for output rows**. A manager `StepExecution` may roll up worker counters; never add manager counts to worker counts to derive unique business record counts.

`LAST_UPDATED` is not a guaranteed periodic heartbeat. A worker processing a large chunk may not update metadata for a while even though it is alive; use separate liveness/progress metrics to diagnose stalls or crashes.

### 19.4. Recommended Metrics

| Metric | Purpose |
| --- | --- |
| `parallel_stage_rows_per_sec` | Measure throughput of the scalable stage |
| `ordered_export_rows_per_sec` | Identify if the sequential writer is a bottleneck |
| `stage_pending_partitions` / `partition_age` | Detect stragglers / partition skew |
| `sort_query_seconds` / `db_temp_bytes` | Measure sort spill / index scan cost |
| `ordering_violation_total` | Count sequence guard rejections / ordering violations |
| `missing_sequence_age_seconds` | Detect keys stuck waiting on a gap |
| `reorder_buffer_items/bytes` | Prevent unbounded buffer growth |
| `stale_owner_reject_total` | Observe unfenced/stale worker rejections |
| `duplicate_effect_key_total` | Confirm idempotency enforcement |
| `file_publish_conflicts_total` | Detect two attempts trying to publish concurrently |
| `final_output_checksum_mismatch_total` | Catch corrupted or non-reproducible output bytes |
| `worker_retry/rollback_total` | Track retries causing reordering or backlog |

Never use high-cardinality `accountId`, `sourceId`, or full `partitionKey` values as metric labels. Aggregate by stage, operation, partition pool, or buckets; keep investigative IDs in authorized structured logs/traces.

## 20. Costs and Optimization Under Ordering Constraints

### 20.1. Sort in Database or Sort in JVM?

**Database sorting** is usually convenient for large datasets given proper indexes, adequate storage/temp disk, verified query plans, and avoiding loading everything into heap. Still, sorting hundreds of millions of rows consumes CPU, I/O, and temp files.

**JVM sorting** via `list.sort` is easy for thousands of rows, yet unsuited to hundreds of millions of rows without a large memory budget. An external merge sort can exceed RAM using sorted disk runs, but requires dedicated code, recovery, and checksum/manifest handling.

### 20.2. When to Use Sorted Shards + K-Way Merge

If a single finalizer is too slow:

1. Each worker receives a **sort-key range** or writes a shard file sorted under the identical comparator.
2. Each shard has an immutable file, checksum, min/max key, record count, and version.
3. The manager merges only after every shard is `COMPLETED` and metadata is verified.
4. If ranges are **non-overlapping**, shards can be concatenated **by min key** once boundaries are proven; if ranges overlap, use a **k-way merge** under the comparator.
5. Publish the final output via storage-appropriate manifest/atomic protocol.

**Never concatenate by `partitionName` by default.** `partition1` does not necessarily hold smaller sort keys than `partition2` when partitioning by hash, file size, or heterogeneous inputs.

### 20.3. Cost of Sequence Guards

Guards on account projections introduce row locking per aggregate. If one account receives thousands of events/s, updates for that account serialize on its row — **the inherent price of causal ordering**. Increasing workers or chunk size cannot resolve hot-key contention when every event depends on the same `last_seq`.

Conversely, with many independent accounts, keyed partitioning achieves strong concurrency while preserving per-account order. Measure **events-per-key distribution**, not only total event volume.

### 20.4. Suggested Benchmark Matrix

| Scenario | Partitions | Worker Slots | Finalizer | What to Verify |
| --- | ---: | ---: | --- | --- |
| A | 1 | 1 | Single writer | Baseline and output checksum |
| B | 8 | 4 | Single ordered export | Parallel staging speedup |
| C | 32 | 8 | Single ordered export | Metadata / DB pool overhead |
| D | 32 | 16 | Single ordered export | Whether staging hits API/DB limits |
| E | 32 | 8 | k-way merge sorted shards | Whether export bottleneck improves |
| F | Hash across 64 keys | 8 | Per-key sequence guard | Ordering and hot-key skew |
| G | Hash across 64 keys | 16 | Per-key sequence guard | Lock waits / throughput |

Every benchmark run must share identical source data, comparator, encoding, retry policy, and output contract. Beyond runtime, compare **final file hash**, coverage, duplicate effects, and sequence violations. Running faster while violating order is a **FAIL**.

## 21. Testing Ordering With Intentional Delays, Retries, and Crashes

**Ordering must be tested under inverted completion order.** Running 10 records sequentially can pass even when code breaks completely under concurrency.

### 21.1. Fault-Injection Matrix

| Test | How to Inject Fault / Reorder | Required Assertion |
| --- | --- | --- |
| O01 | Slow down partition with smallest keys 5–10x | Final CSV still strictly increases per comparator |
| O02 | Force partitions to finish as `P3,P1,P2,P0` | Finalizer does not depend on completion order |
| O03 | Duplicate `sort_seq` values | Tie-breaker produces deterministic output |
| O04 | Permute row read order without `ORDER BY` | Test exposes unstable queries |
| O05 | Crash staging worker mid-chunk | Restart neither drops nor duplicates staged source IDs |
| O06 | Redeliver same `source_id` with same payload | Stage writer is idempotent; no duplicates created |
| O07 | Redeliver same `source_id` with different payload | Writer reports conflict; run is not published |
| O08 | Crash finalizer mid-staging-file | Clean restart/rebuild per contract; partial file never published |
| O09 | Crash after final file closes, before publish | Publish retry never creates two “published” versions |
| O10 | Broker delivers `ChunkResponse`s out of order / duplicated | Manager never treats reply order as business order |
| O11 | Events for same account arrive `1,3,2,4` | Sequence guard never applies 3 before 2 |
| O12 | Event `seq=2` redelivered with different hash | Conflict/FAIL, never silently skipped |
| O13 | Missing `seq=2` while `3..1000` exist | Bounded backlog; never skips across gap against policy |
| O14 | Worker A loses lease yet still writes DB | Sink rejects stale generation or prevents auto-failover split |
| O15 | Restart with changed partition count / manifest | Refuses to reuse incompatible checkpoints |
| O16 | Source updated after staging seal | Blocks mutations or creates a new snapshot version |
| O17 | CSV contains commas, quotes, newlines, Unicode | Deterministic encoding/escaping; parser reads back cleanly |
| O18 | One huge partition and many tiny partitions | Measure skew, straggler, and end-to-end SLA |

### 21.2. Asserting Order With an Exact Comparator

JUnit 5 + JDBC example verifying staged output for a run (illustrative test utility code):

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.*;

record SortKey(long seq, long sourceId)
        implements Comparable<SortKey> {
    @Override
    public int compareTo(SortKey other) {
        int bySeq = Long.compare(seq, other.seq);
        return bySeq != 0
            ? bySeq
            : Long.compare(sourceId, other.sourceId);
    }
}

@SpringBootTest(properties = "spring.batch.job.enabled=false")
class OrderedStageTest {
    @Autowired JdbcTemplate jdbc;

    @Test
    void sortedStageHasMonotonicTotalOrder() {
        List<SortKey> keys = jdbc.query("""
            SELECT sort_seq, source_id
            FROM ordered_invoice_stage
            WHERE run_key = ?
            ORDER BY sort_seq, source_id
            """,
            (rs, row) -> new SortKey(
                rs.getLong("sort_seq"),
                rs.getLong("source_id")),
            "fixture-run");

        for (int i = 1; i < keys.size(); i++) {
            assertTrue(
                keys.get(i - 1).compareTo(keys.get(i)) < 0,
                "Output not strictly increasing at " + i);
        }
    }
}
```

**Test limitation:** A query with `ORDER BY` inherently returns ordered rows, so this test primarily validates the comparator and staged data under the query contract; **it does not yet prove the real CSV writer outputs rows in order**. Add an integration test running `orderedExportStep`, then **reading back the final file with a CSV parser** and asserting every record; avoid checking order by splitting physical lines if quoted fields contain newlines.

The test class assumes a **Spring Boot test context**, `JdbcTemplate`, and PostgreSQL schema/fixtures for `fixture-run`. For non-Boot projects, construct the corresponding test `ApplicationContext`/`JdbcTemplate`; also **assert expected record count**, since an empty list passes the loop check while missing all data.

### 21.3. Mandatory Test: Comparing Final Files Across Execution Schedules

Given the exact same input snapshot:

1. Run A executes with 1 worker, zero delay, producing output A.
2. Run B executes with 8 workers, intentionally delaying the first partition, producing output B.
3. Run C executes with 8 workers, triggering rollback/crash then restart, producing output C.
4. Parse and compare business records + comparators across A/B/C.
5. If byte-for-byte reproducibility is contracted, **compare file SHA-256** after fixing encoding, newline convention, header/trailer, and formatter version.

When reusing the same `runKey` and shared staging across test runs, **reset/recreate fixture namespaces cleanly** to avoid confusing stale output with fresh output. Use distinct test run identities while keeping **the same business snapshot/comparator**.

### 21.4. Asserting Per-Key Sequence Without Skipping Gaps

Example:

```text
Account A: input arrival order 1,3,2,2,4

Expected:
  apply seq 1  -> last_seq 1
  see seq 3    -> GAP / defer
  apply seq 2  -> last_seq 2
  replay seq 3 -> last_seq 3
  duplicate 2  -> ALREADY_APPLIED, hash matches
  apply seq 4  -> last_seq 4

Forbidden:
  last_seq 3 while event 2 was never applied
  balance/event ledger has two effects for sequence 2
```

In concurrency tests, have two threads/JVMs submit `seq=2` and `seq=3` simultaneously. Never rely on `sleep` to force ordering; use barriers/transaction hooks and assert **final state + audit ledger**. If the same `seq` arrives with a different payload, it must fail/flag conflict.

### 21.5. Do Not Confuse Test Bugs With Underspecified Requirements

If a stakeholder asks to “sort by timestamp” without defining timezone, tie-breaker, or snapshot cutoff, **no unique byte output order exists to assert**. Before writing tests, turn the requirement into a concrete contract:

```text
Business date: 2026-11-26
Input version: immutable snapshot S7
Sort key: (eventTimeUTC ASC, eventId ASC)
Null ordering: disallow null eventTime
Duplicate eventId: reject
Normalization: UTC milliseconds precision
Output: UTF-8 CSV, RFC-style quoting, LF line endings
Finalizer: one writer, only after all stage partitions complete
```

This is an example contract; projects may use different comparators. Never invent a global total order if the business only requires per-key order.

## 22. Incident Runbook for Ordering Violations

### Stage 1 — Classify the Symptom

1. Determine whether the error is in **presentation order**, **commit order**, or **business effect order**.
2. Collect `runKey, JobInstanceId, JobExecutionId, StepExecutionId`, partition names, input manifest, and output file version.
3. Check whether the same source record was processed twice or two valid records were swapped.
4. Inspect the active comparator, tie-breaker, timezone/collation/normalization.

### Stage 2 — Isolate Output and Owners

5. If wrong output was already published, **do not overwrite silently**; place it in hold/revoke status per business policy.
6. Halt new publishes if two publishers risk writing to the same path.
7. Check whether old workers are still running; never treat stale heartbeats or reply timeouts as proof a process is dead.
8. For per-key ordering, use fencing/sequence guards to block stale writers and gap-skipping events.

### Stage 3 — Inspect Source and Staging

9. Reconcile input snapshot/manifest, staged `source_id`s, and the business effect ledger.
10. Query staging with full `ORDER BY`; check source data for illegal null or duplicate sort keys.
11. Inspect `JobRepository` statuses/checkpoints, rollbacks, completed workers, and whether any restarted `JobExecution` changed the plan.
12. Inspect staging files, trailers, checksums, and publisher manifests; never patch checkpoints/statuses with ad-hoc SQL.

### Stage 4 — Recover and Prevent Recurrence

13. If only presentation file ordering failed while staging is valid and sealed, **re-export from the staging snapshot** under an audited new output version.
14. If business effects were applied **out of sequence**, apply business corrections/compensations; simply re-sorting a file afterward **cannot fix corrupted state**.
15. If an event sequence is missing, trace/replay from source rather than letting later events skip ahead when causality is mandatory.
16. After recovery, rerun monotonic ordering, coverage, idempotency, and output checksum checks.
17. Document root cause: wrong comparator, multi-threaded writer, duplicate delivery, ownership split, unstable snapshot, or unsynchronized publish.

**Never treat `JobOperator.stop` as a guaranteed kill switch for a blocked remote worker.** Stop is cooperative; verify process/ownership state and prevent stale writers from causing out-of-protocol side effects.

## 23. Common Misconceptions

| Misconception | Why It Is Wrong | What to Use Instead |
| --- | --- | --- |
| “If the reader has `ORDER BY`, a multi-threaded writer writes in order.” | Processing/commits happen out of order | Finalizer sort or keyed barriers |
| “`synchronized(write)` preserves source order.” | Only provides mutual exclusion | Comparator / sequence gate |
| “`gridSize(8)` makes partition0 finish before partition1.” | Partitions execute independently | Post-partition merge/order |
| “`@StepScope` gives every chunk thread its own writer.” | Scoped per `StepExecution` | Thread-safe design or partitioning |
| “SQL rows always return in INSERT order.” | Relations have no implicit order | Complete `ORDER BY` |
| “`ORDER BY timestamp` is always deterministic.” | Timestamps can duplicate or be null | Tie-breaker + null policy |
| “Multiple workers can append to one output file if each write is locked.” | Locks do not order chunks; shared metadata/checkpoints conflict | Separate staging + one final writer |
| “Having one final writer makes the whole job single-threaded.” | Upstream phases can still run in parallel | Parallel compute + ordered export |
| “Earlier reply means smaller record.” | Network/retries reorder replies | Business sort key / correlation |
| “Kafka preserves total order across the whole topic.” | Order is only per partition log | Per-key routing and sequence guards |
| “Routing the same key is enough even with an async handler.” | Completion order can still invert | Per-key serial apply / guard |
| “An idempotency key alone guarantees causal order.” | Prevents double effects yet still allows out-of-sequence transitions | Add expected-sequence check |
| “A sequence guard alone replaces idempotency.” | Duplicates with different payloads could slip through | Event ledger / hash |
| “When hitting a gap, just buffer in RAM until it arrives.” | Unbounded memory / head-of-line blocking | Bounded pending + durable replay |
| “Changing partition count on restart only affects speed.” | Ownership and checkpoints can break | Frozen plan / version |
| “`saveState(true)` suffices even if staging mutates.” | Reader checkpoint points into a shifted snapshot | Sealed staging / input snapshot |
| “`FlatFileItemWriter` participates in JDBC ACID transactions.” | Filesystem is outside the database transaction | Restart contract + verify/publish |
| “`COMPLETED` means the right file is published.” | Publish/reconciliation steps may remain | Quality gate + manifest |
| “Adding threads speeds up a hot account key.” | Per-key causal chain stays sequential | Optimize independent phases or valid folds |

## 24. Capstone Lab

**Scenario:** A system ingests 5 million events from multiple partners. `source_id` is unique within a cycle, `sort_seq` defines report export order, and `account_id` + `account_seq` define balance update order. There are 16 workers across 4 JVMs, a PostgreSQL database, possible worker crashes, and broker redeliveries. End of day requires one CSV sorted ascending by `sort_seq, source_id` and valid sequenced account projections.

### Part A — Design Ordering Contracts

1. Write the **global order** contract for the CSV: comparator, tie-breaker, null policy, timezone, encoding, header/trailer.
2. Write the **per-account order** contract: where `account_seq` starts, whether gaps are allowed, and how duplicate sequences are handled.
3. Define two business idempotency keys: one for staging records and one for account events.
4. Freeze input snapshot/manifest, partition plan, identifying `JobParameters`, and output version.

### Part B — Stage and Export

5. Create `ordered_invoice_stage` and index `(run_key,sort_seq,source_id)`.
6. Build a partitioner splitting by source ID ranges **without assuming source ID order matches sort order**.
7. Use `@StepScope JdbcCursorItemReader` per partition and write to staging with `JdbcBatchItemWriter`.
8. Scale up `gridSize` and the executor pool; intentionally slow down the first partition and observe staging write order diverging from global sort order.
9. Build the finalizer reading `ORDER BY sort_seq,source_id` and writing a single staging CSV path.
10. Compare against a single-threaded baseline: parse CSV, check records, comparator, checksums/totals, and **byte hash** if formatting is deterministic.
11. Crash the finalizer after several chunks and restart with the same runKey/path; prevent partial files from being published.
12. Execute versioned output publication only after all partitions and reconciliation pass.

### Part C — Account Ordering

13. Route events by account key with `N=8`, keeping the routing plan immutable.
14. Create `account_projection` and `account_applied_event`, enforcing conditional updates on `last_seq`.
15. Submit events for one account in arrival order `1,3,2,2,4` and verify gap/deferral, deduplication, and final sequence.
16. Submit the same `seq` with a differing payload hash; ensure conflict is never swallowed.
17. Simulate two workers claiming the same account/partition and verify fencing/sequence guards.
18. Create a hot account holding 80% of events; measure throughput and explain why adding workers cannot parallelize a causal chain.

### Part D — Retry, Restart, and Benchmark

19. Under remote chunking, return out-of-order `ChunkRequest` replies; verify manager correlation and ensure reply order never dictates CSV order.
20. Under remote partitioning, crash a worker mid-chunk and restart the same `JobInstance`; verify staging completeness without duplicates.
21. Attempt to change `N` in keyed routing or change the tie-breaker on restart; verify the system rejects it without a migration/version.
22. Benchmark 1/4/8/16 worker slots, finalizer `chunk(100/1000/5000)`, and stage/export/publish durations.
23. Measure sort I/O/temp disk, DB connection pool, `ROLLBACK_COUNT`, sequence violations, and missing-sequence age.
24. Write a runbook for wrong CSV order with valid staging versus a projection that applied events out of sequence.

### Self-Check Questions

1. How do input order, processing completion order, write order, and commit order differ?
2. Why does `ORDER BY` on the reader not guarantee a multi-threaded writer writes in order?
3. What does `SynchronizedItemStreamWriter` protect, and what does it not protect?
4. What are total order and per-key order? Give an example of each.
5. Why is an SQL query without `ORDER BY` never considered sorted?
6. Why is a tie-breaker like `source_id` needed beyond timestamp?
7. Why is parallel staging + an ordered finalizer usually better than multiple workers writing one CSV?
8. When can sorted shard files be concatenated, and when is a k-way merge required?
9. Why does `gridSize` not dictate partition completion order?
10. Why does `@StepScope` not isolate state per chunk thread?
11. When restarting a finalizer, why must staging be sealed and the temp output path remain fixed?
12. Do `FlatFileItemWriter` and `JobRepository` form a single ACID transaction spanning filesystem and DB?
13. When a file is closed but the publish reply is lost, how do you avoid publishing two conflicting versions?
14. How does hash modulo `N` help per-account order? Why must `N` never change arbitrarily across restarts?
15. Why is routing the same key to one worker insufficient if that worker handles events for that key asynchronously?
16. What does the sequence guard `WHERE last_seq=seq-1` prevent?
17. When receiving `seq=9` while the projection sits at `last_seq=7`, what should happen?
18. Why does a sequence guard still need a ledger/hash for duplicate deliveries?
19. When can a bounded reorder buffer suffer head-of-line blocking?
20. Why is a watermark unreliable if late events have no bounded lateness?
21. Within what scope does Kafka preserve order, and what can application-level concurrency break?
22. Can remote chunking return replies out of request order? Why?
23. When a worker times out, can you safely reassign the partition to a new owner by default?
24. Which metrics distinguish a staging bottleneck, sort bottleneck, and hot-key contention?
25. Why is “job COMPLETED” insufficient proof that output is properly ordered and published?

## 25. References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Configuring a Step / Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — ItemStream and Checkpointing](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Late Binding and Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 — FlatFileItemWriter](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-writer.html).
- [Spring Batch 5.2 — JDBC Cursor ItemReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/database.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Metadata Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html).
- [PostgreSQL — SELECT / ORDER BY](https://www.postgresql.org/docs/current/sql-select.html).
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html).
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
- [Apache Kafka — Documentation](https://kafka.apache.org/documentation/).

**Remember:** When a writer requires ordering, determine whether it is **global output ordering** or **per-business-key ordering**. Multi-threaded steps, parallel steps, and partitioned/remote workers can finish in any order; locking the writer with a mutex or sorting only the reader is insufficient to preserve ordering. To produce a sorted file, the most verifiable approach is **parallel processing → idempotent staging → single-threaded finalizer reading by a deterministic comparator → controlled publish**. For sequence-dependent state updates, use **keyed routing + sequence guards + event idempotency/fencing**. Always keep snapshots and partition plans stable across restarts, test crashes and duplicate deliveries, and reconcile **order, completeness, and actual side effects** before declaring success.
