# Batch Inserts and Batch Updates in Spring Batch

## 1. Why One Million `INSERT`s Shouldn't Mean One Million Round Trips

An order aggregation job must move 12 million records from a staging table to a target table. If each item is written with an individual `INSERT` statement, runtime is dominated by **network round trips**, parse/bind/execute overhead, transaction commits, and index maintenance. Adding 32 workers rarely rescues this: those workers simply pile pressure onto the connection pool, WAL, unique indexes, and database row locks.

**Batch insert** and **batch update** group many write operations into organized batches. In Spring Batch, this typically pairs a **chunk-oriented step**, `JdbcBatchItemWriter`, and the JDBC driver—yet three distinct concepts must not be conflated:

- **Spring Batch chunk** defines the processing, commit, and checkpoint boundary for a group of items.
- **JDBC batch** groups multiple parameter bindings of a single SQL template so the driver executes them with lower overhead.
- **Set-based SQL** operates directly across row sets inside the database, such as `INSERT ... SELECT` or `UPDATE ... FROM`, which can outperform item-oriented JDBC batching.

This lesson, **"Batch Inserts and Batch Updates,"** sits in the **Database scaling** chapter of `SPRING_BATCH_SCALING_OPERATIONS`. The module aims to scale Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and suitable distributed models while profiling bottlenecks, guaranteeing thread safety, handling retries/restarts, and operating within real resource limits.

After this lesson, you will be able to:

1. Distinguish `chunk size`, `JDBC batch size`, and actual executed statements/transactions.
2. Configure `JdbcBatchItemWriter` for inserts/updates using prepared statements and safe parameter binding.
3. Understand **update counts**, `assertUpdates`, optimistic locking, and handling un-updated records.
4. Design **idempotency** across duplicate deliveries, post-commit crashes, and restarts.
5. Compare batch `INSERT`, PostgreSQL UPSERT, and set-based staging/merges.
6. Measure DB throughput, WAL/locks/I/O, pool pending counts, and p95 latency to tune batch, chunk, and concurrency settings.
7. Write fault-injection tests and runbooks for deadlocks, duplicate keys, and database timeouts.

**Example versions:** Java 17+, Spring Batch **5.2.x**, Spring Boot **3.x**, and PostgreSQL. Core principles carry over to newer versions, though Spring Batch 6.x APIs/imports should be checked against your target release. PostgreSQL-specific examples do not translate verbatim to MySQL, SQL Server, or Oracle.

## 2. Three Distinct Batching Layers

~~~mermaid
flowchart LR
    R[ItemReader] --> P[ItemProcessor]
    P --> C["Chunk: 500 items"]
    C --> W[JdbcBatchItemWriter]
    W --> B["JDBC PreparedStatement batch"]
    B --> D[(PostgreSQL)]
    C <-->|Commit and checkpoint| J[(JobRepository)]
~~~

### 2.1. Spring Batch Chunk

A chunk-oriented step is configured with, say, `chunk(500, transactionManager)`. The framework accumulates up to 500 items per write cycle before committing the transaction; depending on filtering, EOF, retries/skips, and reader behavior, fewer items may actually reach the writer.

~~~text
Read 500 items
  -> Process 500 items (may filter)
  -> Writer receives a Chunk with actual item count
  -> Transaction commits
  -> ItemStream/StepExecution metadata updated per lifecycle
~~~

This does **not** mean the framework opens 500 connections or commits each statement independently. With properly configured transaction managers and writers, business writes in a chunk commit or roll back together. When metadata and business databases use separate resource managers, **do not assume** commits across both sides are atomic.

### 2.2. JDBC Batch

In standard JDBC, a `PreparedStatement` can batch bindings:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "INSERT INTO processed_orders "
           + "(source_snapshot, source_order_id, customer_id, amount_cents) "
           + "VALUES (?, ?, ?, ?)")) {

    for (OrderRow item : orders) {
        ps.setString(1, item.snapshotKey());
        ps.setLong(2, item.id());
        ps.setLong(3, item.customerId());
        ps.setLong(4, item.amountCents());
        ps.addBatch();
    }
    int[] counts = ps.executeBatch();
}
~~~

This is **an explanatory JDBC snippet**, not a complete Spring Batch writer: it omits `OrderRow`, imports, `DataSource`, and **transaction management**. Opening a raw connection outside Spring's transaction does not automatically enlist it in the chunk transaction. In Spring Batch applications, prefer `JdbcBatchItemWriter` or `JdbcTemplate.batchUpdate` so the framework manages transactions.

`executeBatch()` reduces client/driver overhead, yet it **does not guarantee** the driver sends a single network packet or a single SQL statement to the server. Actual wire behavior depends on driver, SQL shape, driver options, and batch size.

### 2.3. Set-Based SQL

~~~sql
INSERT INTO processed_orders
    (source_snapshot, source_order_id, customer_id, amount_cents)
SELECT snapshot_key, id, customer_id, amount_cents
FROM incoming_orders
WHERE snapshot_key = :snapshotKey
  AND id >= :minId
  AND id < :maxId
ON CONFLICT (source_snapshot, source_order_id) DO NOTHING;
~~~

The database executes **across entire row sets** without streaming every row through Java and re-binding parameters. This excels for straightforward SQL moves/transformations lacking complex Java processor logic. It can generate massive transactions, locks, and WAL if scanning too wide a slice; you still need slicing, checkpointing, and restart logic.

| Criterion | Item + JDBC batch | Set-based SQL |
|---|---|---|
| Complex Java transformations | Flexible via `ItemProcessor` | Often awkward; must be expressed in SQL |
| App data movement | Reads and binds each item | Can avoid pulling rows through the JVM |
| Checkpointing | Built-in per chunk / `ItemStream` | Must be designed per range or SQL unit |
| Single bad-item retry | Fault tolerance exists, though batch failures require unpacking | Usually retries the whole SQL unit, or splits sets to isolate bad rows |
| Locks / WAL / I/O | Governed by chunk/batch size and indexes | Governed by rows touched per statement/transaction |
| Correctness | Needs unique keys and idempotent writers | Still needs unique keys, consistency, and restartability |

No single technique always wins. Measure **elapsed time**, **DB resource consumption**, and **correctness** on real data.

## 3. Running Example: Processing Orders from an Immutable Snapshot

An ETL job receives a fixed snapshot `snap-2026-11-25-v1`. Inputs live in `incoming_orders`; outputs land in `processed_orders`. Each order has a unique source ID, immutable `snapshot_key`, and unchanging column values during job execution.

~~~sql
CREATE TABLE incoming_orders (
    id            BIGINT PRIMARY KEY,
    snapshot_key  VARCHAR(96) NOT NULL,
    customer_id   BIGINT NOT NULL,
    amount_cents  BIGINT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_incoming_orders_snapshot_id
    ON incoming_orders (snapshot_key, id);

CREATE TABLE processed_orders (
    source_snapshot VARCHAR(96) NOT NULL,
    source_order_id BIGINT NOT NULL,
    customer_id     BIGINT NOT NULL,
    amount_cents    BIGINT NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_snapshot, source_order_id)
);
~~~

This is an **illustrative schema**. In production, monetary columns, precision, constraints, tenant keys, and retention must match business rules; avoid `BIGINT` for currency if overflow is possible without validation. The unique key `(source_snapshot, source_order_id)` identifies an item written for a **specific snapshot**, though it cannot detect source ID reuse with altered payloads if the writer merely executes `DO NOTHING`.

### Input Contract

~~~text
JobParameters:
  snapshotKey = "snap-2026-11-25-v1"
  fromId      = 1
  toId        = 12000001  (exclusive)

Partitions:
  [1, 500001)
  [500001, 1000001)
  ...
~~~

Each worker handles a disjoint `[fromId, toId)` range via `id >= fromId AND id < toId`. This prevents overlap during ID partitioning; with multiple workers, isolate `ExecutionContext` per `StepExecution` and keep the plan fixed across restarts.

**An immutable snapshot is a design assumption**, not something automatically enforced by passing a `snapshotKey` string. If upstream mutates, deletes, or appends rows inside the snapshot mid-run, restarts can miss or duplicate records.

## 4. JDBC Batch `INSERT` with `JdbcBatchItemWriter`

`JdbcBatchItemWriter` accepts a Spring Batch `Chunk<T>` and uses Spring JDBC to batch-execute parameter sets for a single SQL template. With named parameters, `JdbcBatchItemWriterBuilder` takes an `ItemSqlParameterSourceProvider<T>`.

### 4.1. Record and Writer Bean

~~~java
import java.time.OffsetDateTime;
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record OrderRow(
        long id,
        String snapshotKey,
        long customerId,
        long amountCents,
        OffsetDateTime createdAt) {}

@Configuration
public class OrderInsertWriterConfiguration {

    @Bean
    public JdbcBatchItemWriter<OrderRow> processedOrdersWriter(
            @Qualifier("businessDataSource") DataSource businessDataSource) {

        return new JdbcBatchItemWriterBuilder<OrderRow>()
                .dataSource(businessDataSource)
                .sql("""
                    INSERT INTO processed_orders
                        (source_snapshot, source_order_id,
                         customer_id, amount_cents)
                    VALUES
                        (:snapshotKey, :id, :customerId, :amountCents)
                    ON CONFLICT
                        (source_snapshot, source_order_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("snapshotKey", item.snapshotKey())
                                .addValue("id", item.id())
                                .addValue("customerId", item.customerId())
                                .addValue("amountCents", item.amountCents()))
                .assertUpdates(false)
                .build();
    }
}
~~~

`OrderRow` is a **package-private** record here; when splitting across packages, place it in `OrderRow.java` and declare it `public`. Ensure `businessDataSource` points to the business DB, never accidentally hitting the `JobRepository` metadata DB.

**Why `assertUpdates(false)`?** With PostgreSQL `ON CONFLICT DO NOTHING`, a valid replayed item affects **0 rows**. Default `assertUpdates(true)` in `JdbcBatchItemWriter` expects every item to update at least one row; keeping `true` would treat valid duplicates as failures. Disable this check **only when** zero-row outcomes for duplicates match your idempotency contract.

**Never treat `DO NOTHING` as a cure-all:**

- Duplicate IDs carrying different amounts or customers get silently ignored.
- If newer versions must overwrite old rows, use `ON CONFLICT ... DO UPDATE` guarded by version or checksum rules.
- Unique indexes still incur conflict waits/contention when two transactions insert the same key concurrently.
- The writer does not guarantee once-only execution for external API or broker side effects outside the DB transaction.

### 4.2. ID-Range Reader per Partition

To pair the writer with the frozen input, use a `@StepScope` reader pulling `snapshotKey` from `JobParameters` and `fromId`/`toId` from `StepExecutionContext`; each worker `StepExecution` gets its own cursor. Boundaries come from a `Partitioner` where `toId` is **exclusive**:

~~~java
import java.time.OffsetDateTime;
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRangeReaderConfiguration {

    @Bean
    @StepScope
    public JdbcCursorItemReader<OrderRow> orderReader(
            @Qualifier("businessDataSource") DataSource businessDataSource,
            @Value("#{jobParameters['snapshotKey']}") String snapshotKey,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        if (snapshotKey == null || snapshotKey.isBlank()
                || fromId == null || toId == null || fromId >= toId) {
            throw new IllegalArgumentException("Invalid snapshot or ID range");
        }
        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("ordersByRangeReader")
                .dataSource(businessDataSource)
                .sql("""
                    SELECT id, snapshot_key, customer_id,
                           amount_cents, created_at
                    FROM incoming_orders
                    WHERE snapshot_key = ?
                      AND id >= ?
                      AND id < ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotKey);
                    ps.setLong(2, fromId);
                    ps.setLong(3, toId);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        rs.getLong("id"),
                        rs.getString("snapshot_key"),
                        rs.getLong("customer_id"),
                        rs.getLong("amount_cents"),
                        rs.getObject("created_at",
                                OffsetDateTime.class)))
                .saveState(true)
                .build();
    }
}
~~~

`OrderRow` is the record from Section 4.1. `JdbcCursorItemReader` holds cursor state and must be isolated per partition with `ItemStream` checkpointing. Modern PostgreSQL drivers map `OffsetDateTime` cleanly for `TIMESTAMPTZ`; test binding/mapping on other drivers. **Never share one cursor across multiple chunk threads inside a single `StepExecution`** merely because the bean is `@StepScope`.

### 4.3. Worker Step Using Chunk Transactions

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrderInsertStepConfiguration {

    @Bean
    public Step loadOrdersStep(
            JobRepository repository,
            @Qualifier("businessTransactionManager")
            PlatformTransactionManager businessTransactionManager,
            @Qualifier("orderReader")
            JdbcCursorItemReader<OrderRow> orderReader,
            @Qualifier("processedOrdersWriter")
            JdbcBatchItemWriter<OrderRow> processedOrdersWriter) {

        return new StepBuilder("loadOrdersStep", repository)
                .<OrderRow, OrderRow>chunk(
                        500, businessTransactionManager)
                .reader(orderReader)
                .writer(processedOrdersWriter)
                .build();
    }
}
~~~

This configures **one worker step** wiring the reader and writer above; you still need `businessTransactionManager`, `JobRepository`, a `Job`/`JobLauncher`, and a partition manager. The `@Qualifier("businessTransactionManager")` name represents a bean your application provides. Stateful readers use `@StepScope` during partitioning and manage `ItemStream` checkpoints; never share a single mutable `JdbcCursorItemReader` singleton across partition executions.

### 4.4. Transactions and Checkpoints

~~~mermaid
sequenceDiagram
    participant R as ItemReader
    participant W as JdbcBatchItemWriter
    participant D as Business DB
    participant J as JobRepository
    R->>R: Read up to 500 items
    W->>D: Batch INSERT 500 parameter sets
    D-->>W: Update counts / batch result
    Note over W,D: Commit/rollback per chunk transaction
    W-->>J: Spring Batch persists metadata per lifecycle
    J-->>R: Checkpoint used for restart
~~~

This diagram shows **logical flow**; it does not guarantee atomic commits across business and metadata DBs when those two `DataSource`s use separate resource managers. On network failures right at commit time, the app may not know immediately whether the transaction committed. Unique keys, idempotency, and reconciliation remain essential safeguards.

## 5. JDBC Batch `UPDATE` and Row Count Verification

In ETL, batch updates commonly adjust statuses, attach reconciliation codes, or correct records by known keys:

~~~sql
UPDATE processed_orders
SET amount_cents = :newAmountCents
WHERE source_snapshot = :snapshotKey
  AND source_order_id = :sourceOrderId;
~~~

However, **0 updated rows** can mean at least three different things:

1. The row does not exist in the DB.
2. Another worker modified the row, causing the optimistic version predicate to fail.
3. The SQL intentionally includes a filter predicate the record did not match.

Consequently, no single `assertUpdates` setting fits every writer.

### 5.1. Optimistic Update by Version

Extend the schema to track row versions:

~~~sql
ALTER TABLE processed_orders
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;

-- Update succeeds only while the row remains at the read version:
UPDATE processed_orders
SET amount_cents = :amountCents,
    version = version + 1
WHERE source_snapshot = :snapshotKey
  AND source_order_id = :sourceOrderId
  AND version = :expectedVersion;
~~~

`ALTER TABLE` is an example migration—evaluate existing data and DDL lock durations before running in production. With optimistic locking, a **0** update count must never be treated silently as success because a **lost-update conflict** may have occurred.

### 5.2. A `JdbcBatchItemWriter` Using `assertUpdates(true)`

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record OrderChange(
        String snapshotKey,
        long sourceOrderId,
        long amountCents,
        long expectedVersion) {}

// @Bean method placed inside the corresponding @Configuration class.
@Bean
public JdbcBatchItemWriter<OrderChange> optimisticOrderUpdateWriter(
        DataSource businessDataSource) {

    return new JdbcBatchItemWriterBuilder<OrderChange>()
            .dataSource(businessDataSource)
            .sql("""
                UPDATE processed_orders
                SET amount_cents = :amountCents,
                    version = version + 1
                WHERE source_snapshot = :snapshotKey
                  AND source_order_id = :sourceOrderId
                  AND version = :expectedVersion
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("snapshotKey", item.snapshotKey())
                            .addValue("sourceOrderId", item.sourceOrderId())
                            .addValue("amountCents", item.amountCents())
                            .addValue("expectedVersion", item.expectedVersion()))
            .assertUpdates(true)
            .build();
}
~~~

`assertUpdates(true)` forces the writer to flag items returning **0 rows updated** when the driver reports exact counts. Under JDBC batching, some drivers return special values such as `Statement.SUCCESS_NO_INFO (-2)`; never assume every driver reports exact row counts. When business logic must distinguish "row not found," "version conflict," and "already at target state," implement explicit verification in a custom writer/DAO instead of relying solely on the assert flag.

If one item in an optimistic batch update fails, the writer throws an exception that can **roll back the entire chunk transaction**, depending on datasource and transaction manager wiring. Decide explicitly whether conflicts trigger retries, skips, or failures; never ignore them unless business rules permit.

### 5.3. Idempotency and Optimistic Updates Are Different

`UPDATE ... WHERE version = expectedVersion` prevents **overwriting concurrent changes**, yet it **does not automatically make retries idempotent**:

~~~text
First attempt: version 4 -> 5, commits successfully.
Worker loses ACK; same event is redelivered.
Second attempt: WHERE version = 4 -> updates 0 rows.
~~~

A 0-row update could be a **harmless replay of an already-applied event** or a **genuine conflict with a newer event**. Only an explicit business event key or version history separates the two safely. For events that must take effect at most once, record an event ledger/unique constraint in the same transaction as the data update.

## 6. UPSERT: Updating When the Key Already Exists

PostgreSQL supports:

~~~sql
INSERT INTO processed_orders
    (source_snapshot, source_order_id, customer_id, amount_cents)
VALUES
    (:snapshotKey, :id, :customerId, :amountCents)
ON CONFLICT (source_snapshot, source_order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    amount_cents = EXCLUDED.amount_cents;
~~~

Unlike `DO NOTHING`, the `DO UPDATE` branch **mutates the existing row**, potentially causing lock contention, WAL writes, triggers, or updated timestamps. If a **single multi-row `INSERT ... ON CONFLICT DO UPDATE` statement** contains two input rows hitting the same conflict key, PostgreSQL rejects it because one target row cannot be modified twice by the same command; deduplicate or stabilize inputs before building multi-row SQL.

### Conditional UPSERT by Data Version

Suppose the source provides a monotonically increasing `source_version` per order:

~~~sql
-- Requires adding processed_orders.source_version via migration first:
INSERT INTO processed_orders
    (source_snapshot, source_order_id,
     customer_id, amount_cents, source_version)
VALUES
    (:snapshotKey, :id,
     :customerId, :amountCents, :sourceVersion)
ON CONFLICT (source_snapshot, source_order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    amount_cents = EXCLUDED.amount_cents,
    source_version = EXCLUDED.source_version
WHERE processed_orders.source_version < EXCLUDED.source_version;
~~~

If the incoming version is equal to or older than the stored version, `DO UPDATE` does not fire. This implements conditional **last-version-wins**, which is **valid only when** the source guarantees monotonic versioning and conflicting events never share the same version. For additive events (such as balance credits), overwriting with absolute values has **completely different semantics** from applying incremental deltas.

**Never assume `ON CONFLICT DO UPDATE` is automatically "idempotent."** If every retry executes `counter = counter + EXCLUDED.delta`, duplicates still double-count. Use a unique event ID/ledger or transactional guard.

## 7. Optimizing Transmission: JDBC Batching and the PostgreSQL Driver

With PostgreSQL JDBC (`pgjdbc`), the connection option `reWriteBatchedInserts=true` lets the driver **potentially** rewrite eligible `INSERT` batches into multi-row `INSERT` forms to reduce statement overhead.

~~~properties
# Illustrative value in datasource/driver configuration:
jdbc:postgresql://db.internal:5432/app?reWriteBatchedInserts=true
~~~

This is a **`pgjdbc` driver option**, not a Spring Batch property. Whether rewriting actually triggers depends on **driver version, SQL shape, batch parameterization, `RETURNING`/upsert clauses, and driver limitations**. Never claim "N INSERTs became 1 statement" without inspecting queries, logs, and benchmarks on your active driver.

| Technique | Potential benefit | Limits / risks |
|---|---|---|
| `PreparedStatement.addBatch/executeBatch` | Cuts Java/driver call overhead | Still subject to network round trips and server execution |
| `JdbcBatchItemWriter` | Integrates chunk transactions, error handling, and Spring Batch lifecycle | Large chunks hold transactions/locks longer |
| `pgjdbc` `reWriteBatchedInserts` | Can reduce wire commands for eligible `INSERT`s | Does not apply to all SQL shapes or driver versions |
| Multi-row SQL `INSERT ... VALUES (...), (...)` | One statement handles multiple rows | Bind parameter limits, SQL length, memory, duplicate keys in one statement |
| PostgreSQL `COPY` | High-throughput bulk loading | PostgreSQL-specific API/semantics; needs custom validation/restart |
| `INSERT ... SELECT` | Keeps rows inside DB without JVM round trips | Must design range slicing, lock/WAL limits, and checkpoints manually |

### Parameter Counts and Memory

If a multi-row SQL statement binds 4 parameters per row and you pack 20,000 rows, the statement needs roughly **80,000 bound parameters**. Protocol/driver parameter limits and parse/memory costs can break that strategy; never build unboundedly huge SQL statements.

JDBC batching sends one prepared SQL template with per-item parameter sets differently from hand-built multi-row SQL. Measure **batch size**, payload size, JDBC/DB latency, WAL, and heap usage instead of assuming bigger batches are always faster.

### Generated Keys and `RETURNING`

If the application needs database-generated IDs back for every row, certain generated-key or `RETURNING` flows negate batch rewriting or require different handling. In ETL, it is generally better when **a stable business key already exists in the input** paired with a unique constraint; never generate a fresh random ID on every retry and expect the writer to remain idempotent.

## 8. Set-Based SQL Instead of Per-Item Updates

When data already resides in the database, rather than pulling 1 million rows into Java and sending 1 million `UPDATE`s, run a **set-based** query:

~~~sql
UPDATE processed_orders AS dst
SET amount_cents = src.amount_cents
FROM incoming_orders AS src
WHERE src.snapshot_key = :snapshotKey
  AND src.id >= :minId
  AND src.id < :maxId
  AND dst.source_snapshot = src.snapshot_key
  AND dst.source_order_id = src.id
  AND dst.amount_cents IS DISTINCT FROM src.amount_cents;
~~~

`IS DISTINCT FROM` is PostgreSQL's `NULL`-safe inequality operator; even with `NOT NULL` columns, it clearly expresses "update only when the value actually changed." Skipping unchanged rows saves WAL, index updates, and row locks. If the source contains multiple rows per target key, deduplicate before `UPDATE ... FROM`; PostgreSQL does not guarantee deterministic winner selection if a `JOIN` matches multiple source rows to one target row.

### Per-Job / Per-Partition Staging Pattern

When complex transformations require Java processors, combine both approaches:

~~~text
Step 1: read and validate source
  -> JDBC batch INSERT into staging (job_execution_id + partition_id + item_key)

Step 2: one or more set-based SQL statements by range/partition
  -> UPDATE target FROM staging
  -> verify affected rows and business invariants

Step 3: mark applied and clean up staging under control
~~~

Staging requires a **unique key** tied to the data and attempt/job so restarts recognize already-staged rows. Never run `TRUNCATE staging` on a shared table while other jobs may be active; clean up by `job_execution_id` or retention window after reconciliation.

### Bulk Writes Do Not Bypass Write Locks

`INSERT ... SELECT`, `COPY`, and `UPDATE ... FROM` push writes into the DB far faster; if multiple workers still upsert the same hot key, they still block on row or unique locks. One gigantic set-based transaction also holds locks long, bloats WAL, and makes rollbacks costly. Slice work by **write ownership**, ranges, and concurrency budgets—not merely by switching APIs.

## 9. Tuning Chunk Size, Batch Size, and Concurrency

No single `chunk(1000)` or `pool.max=20` fits every workload. Tuning has three distinct dials:

1. **Chunk size**: how many items enter one transaction, commit, and checkpoint unit.
2. **JDBC batch size**: how many parameter sets enter one `executeBatch` or `batchUpdate` call.
3. **Worker concurrency**: how many chunks, partitions, or workers read and write simultaneously.

In standard `JdbcBatchItemWriter`, each `write(Chunk<T>)` call executes one JDBC batch for the items in that chunk. Thus **actual batch size closely tracks the item count passed to the writer**, though not rigidly: filters, skips, end-of-input, custom writers, or the driver itself can change the exact count.

### 9.1. Distinguishing Row Counts from Parameter Sets

~~~text
chunk(500)
    reader reads 500 items
    processor filters 40 items
    writer receives 460 items
    jdbc batchUpdate runs 460 parameter sets
    ON CONFLICT DO NOTHING skips 20 duplicates

Spring Batch writeCount may increment by all 460 items passed to writer.
Actual newly INSERTed rows may be only 440.
~~~

This is an **illustrative scenario**. `writeCount` tracks items handed to the Spring Batch writer, not an exact count of **newly inserted database rows**. With `DO NOTHING`, triggers, batching, or stored procedures, the gap widens further. For data accounting, reconcile unique business keys, audit tables, or direct target queries.

### 9.2. Larger Batches Reduce Overhead Only Up to a Point

A simple latency model:

\[
T_{\mathrm{total}}\approx
\left\lceil\frac{N}{B}\right\rceil L
+N\,t_{\mathrm{db}}
+T_{\mathrm{commit/locks/WAL}}
\]

Here `N` is item count, `B` is batch size, `L` is per-call JDBC/round-trip overhead, and `t_{\mathrm{db}}` is average DB time per row. This is **an intuition aid for trade-offs**, not a predictive benchmark formula: driver rewrites, networking, query plans, locks, I/O, WAL, and transactions behave nonlinearly.

Increasing `B` reduces call count, yet it can also:

- Hold transactions and row locks longer.
- Increase memory for chunks, parameter arrays, and driver buffers.
- Generate larger WAL/redo spikes and disk flush pressure.
- Force larger rollbacks and retries when a batch fails.
- Pin JDBC connections longer, starving other workers for pool slots.
- Cause long single-statement stalls when complex constraints or triggers run.

### 9.3. Starting with Controlled Experiments

| Test config | Chunk size | Active workers | Measurement goal |
|---|---:|---:|---|
| A | 50 | 1 | Baseline, commit overhead |
| B | 200 | 1 | Gain from fewer batch calls |
| C | 500 | 1 | Transaction p95 and write rate |
| D | 1000 | 1 | Memory/WAL/locks and rollback cost |
| E | 500 | 4 | Horizontal scaling while DB has headroom |
| F | 500 | 8 | Pool/lock/I/O saturation as workers grow |

**This is an experimental matrix, not measured results.** Hold snapshot, SQL, schema/indexes, isolation level, driver version, and DB config constant between runs. Never change chunk size, pool size, and pod count simultaneously and guess which change helped.

### 9.4. Sizing Multiple Workers with Connection Pools

Suppose `N = 8` worker pods, each with business Hikari pool max `P = 12`:

\[
C_{\mathrm{workerPools}}\le N\times P=8\times12=96
\]

This is the ceiling of **openable connections from worker pools**, not active connections. Add manager pools, `JobRepository` metadata pools, web/API traffic, and surge pods during HPA or rolling updates. Budget separately if metadata and business DBs run on separate instances; sum them against `max_connections` if they share one instance.

**One worker does not necessarily use only one connection.** `JdbcCursorItemReader` may pin a connection long while writer transactions borrow another; nested `REQUIRES_NEW` needs yet another slot. When pool `pending` rises while DB CPU stays low, audit transaction/connection hold times before enlarging pools.

## 10. Long Transactions, Write Locks, and Hot Keys

Batched SQL writes faster, yet multiple writers can still collide on identical target rows:

~~~mermaid
flowchart TB
    P[Partitioner splits input by time] --> W1[Worker A]
    P --> W2[Worker B]
    P --> W3[Worker C]
    W1 --> U1["UPSERT aggregate for account 42"]
    W2 --> U2["UPSERT aggregate for account 42"]
    W3 --> U3["UPSERT aggregate for account 42"]
    U1 --> H[(Single hot row in DB)]
    U2 --> H
    U3 --> H
~~~

**Partitioning inputs does not automatically partition write keys.** Each partition may read disjoint ID ranges while updating the same customer summary row. PostgreSQL must serialize lock access, stalling transactions; enlarging batches or concurrency can lengthen lock waits and cut throughput.

### Reducing Write Contention

- **Partition by write key** (`tenant`, `customer`, `account`, or bucket) when one key is owned by one worker per job.
- **Append-only staging/ledger** with unique business keys first, then aggregate later via a single owner or deterministic buckets.
- **Atomic SQL updates** instead of Java read–modify–write overwrites (avoiding lost updates).
- **Consistent lock ordering** whenever a transaction updates multiple keys to prevent deadlocks.
- **Short transactions**: never make HTTP calls, download files, or await async work while holding row locks.
- **Cap concurrency** instead of scaling workers unboundedly, reducing connections stalled on locks.

In PostgreSQL, deadlocks raise SQLSTATE `40P01` and serialization failures raise `40001`. Both generally require **rolling back and retrying the whole transaction unit** within limits; you cannot recover by re-issuing JDBC statements inside an already aborted PostgreSQL transaction.

### Even a "No-Op" UPSERT Update Has Cost

~~~sql
-- Skip updating row when new data is identical:
ON CONFLICT (source_snapshot, source_order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    amount_cents = EXCLUDED.amount_cents
WHERE (processed_orders.customer_id, processed_orders.amount_cents)
      IS DISTINCT FROM
      (EXCLUDED.customer_id, EXCLUDED.amount_cents);
~~~

This is the **trailing clause of `INSERT ... ON CONFLICT`**, not standalone SQL. The `IS DISTINCT FROM` guard avoids unnecessary row rewrites. Even so, hitting the conflict path still exercises uniqueness checks and locking; it **does not guarantee** contention vanishes.

## 11. JDBC Batch Failures and the "Which Item Failed?" Problem

In a batch of 500 parameter sets, a single constraint violation can fail the entire batch call. JDBC provides `BatchUpdateException` and `getUpdateCounts()`, yet **never assume** the counts array cleanly identifies every committed item:

- Depending on driver mode, execution may halt at the first error or continue.
- Entries may be row counts, `Statement.SUCCESS_NO_INFO (-2)`, or `Statement.EXECUTE_FAILED (-3)`.
- Statements typically run inside one transaction that **rolls back completely** when the writer throws.
- Some DBs/drivers leave commit ambiguity if the connection drops right at commit time.
- Item-level skip/retry forces the framework to split and replay batches to pinpoint the bad item—**very expensive** for batches of thousands of items.

### 11.1. Classifying Errors Before Retrying

| Error or signal | Common cause | Suggested response |
|---|---|---|
| `23505` PostgreSQL unique violation | Duplicate business key or invalid input | If valid duplicate: use idempotent SQL; if bad payload: fail/quarantine |
| `23502` NOT NULL violation | Missing required field | Validate before writer; never retry indefinitely |
| `23503` foreign-key violation | Missing parent row or bad load order | Fix dependency/validation; retry only if parent arrives asynchronously per contract |
| `40P01` deadlock detected | Two transactions locked out of order | Roll back and run bounded retry with backoff; fix lock ordering |
| `40001` serialization failure | Isolation requires transaction re-execution | Retry transaction from start while preserving idempotency |
| `55P03` lock not available | `NOWAIT` or `lock_timeout` | Investigate blockers; retry per SLA |
| `57014` query canceled | Statement timeout or cancel | Separate intentional timeouts/cancels; avoid blind retries |
| `08xxx` connection exception | DB connection failure | Reconcile commit status before replaying |
| Hikari acquisition timeout | Failed to borrow connection | Inspect pool `pending` and SQL/transaction hold times; reduce concurrency |

SQLSTATE codes above are **PostgreSQL** codes; Spring exception translation wraps them in various `DataAccessException` subclasses. Before configuring `.retry(...)` or `.skip(...)` in Spring Batch, check the **actual exceptions emitted by your driver + Spring JDBC + transaction manager**. Never treat every `DataAccessException` as transient.

### 11.2. Validate Before the Writer Instead of "Try and Skip"

If `amount_cents` must be non-negative and `customer_id` must be valid, validate early in the processor, reader, or staging constraints. For permanent data errors, enforce an audited quarantine policy with explicit counts rather than letting batches endlessly retry malformed payloads.

If a batch fails at item 417 and the driver only surfaces a generic batch exception, debugging is harder than single-row writes. Consider a diagnostic fallback **exclusively on the error path** to isolate bad items in an isolated test/quarantine transaction; never write single-row in production by default, as doing so throws away batching gains. Protect sensitive fields in error dumps.

### 11.3. Skips and Retries Must Preserve Correctness

- **Skipping** an item is a business decision: skipping mandatory reconciliation data leaves even a `COMPLETED` job wrong.
- **Retrying** deadlocks must roll back the failed transaction cleanly rather than reusing an aborted PostgreSQL transaction.
- When a chunk triggers external non-DB side effects, enforce outboxes/idempotency before retrying.
- Never convert a unique-key error caused by **two workers processing overlapping inputs** into a `skip` while ignoring the broken partition plan.
- In financial domains, bad items should usually **fail and trigger investigation** rather than silently skipping up to a generous threshold.

## 12. Retries, Restarts, and Idempotency Across Multiple Resources

Critical failure timeline:

~~~mermaid
sequenceDiagram
    participant W as Worker Step
    participant B as Business DB
    participant J as JobRepository
    participant Q as Broker or manager
    W->>B: Batch INSERT a chunk
    B-->>W: Commit succeeds
    Note over W,J: Power/connection lost before all metadata is persisted
    W--xJ: Checkpoint does not reflect full commit
    Q->>W: Restart / redelivery
    W->>B: Items retried
    B-->>W: Unique key / idempotent conflict
~~~

In simple setups where business writes and metadata share one database transaction, atomicity is tighter—yet **never assume** every Spring Batch configuration wraps business DB, metadata DB, and message broker in one atomic transaction. Real systems frequently span separate datasources and transports.

### Four Restart Invariants

1. **Immutable inputs:** snapshot/cutoff, identifying `JobParameters`, and partition data never shift across runs.
2. **Stable partition plan:** identical partition names and bounds; never regenerate with a different `gridSize` or bucket count after any partition has committed.
3. **Stable checkpoints:** `ItemStream` names/keys and reader sort order remain unchanged; never switch cursor to paging mid-instance without handling checkpoint compatibility.
4. **Idempotent side effects:** unique keys, upserts, ledgers, or outboxes guarantee re-running an item produces no unintended duplicate effects.

When restarting via `JobRepository`, supply the **exact identifying `JobParameters`** of the failed `JobInstance`. Adding a fresh `run.id` creates a brand-new job instance instead of resuming the failed one.

### Idempotent Does Not Mean "Ignore Every Duplicate"

In the order pipeline, receiving the same `snapshotKey` + `id` with an **identical** payload is a valid retry. Receiving the same key with a different `amountCents`, however, indicates **upstream contract mutation**. Choose an explicit rule:

- Immutable snapshot + checksum: duplicates must match payload/checksum.
- Versioned upsert: accept only newer `source_version`s, with explicit equal-version conflict rules.
- Reject/quarantine: raise an error when business keys match but payloads differ.
- Event ledger: each event ID takes effect once; corrections emit compensating events instead of mutating history.

An `ON CONFLICT DO NOTHING` statement **only prevents inserting duplicate rows**—it does not verify source integrity. Test intentionally with duplicates carrying **the same key but differing amounts** to confirm your system detects or handles them per policy.

## 13. Multi-Threaded Steps, Partitioning, and Remote Workers

Spring Batch provides several scaling models, each interacting differently with batch inserts/updates:

| Model | How the writer is invoked | What to protect |
|---|---|---|
| Sequential step | Chunks execute one by one | Chunk size, SQL indexes, and transaction duration |
| Multi-threaded step | Multiple chunks inside one `StepExecution` | Reader/processor/writer thread safety, checkpoints, and pool size |
| Parallel steps | Multiple `StepExecution`s running concurrently | Cross-step write keys, lock contention, and pool budget |
| Local partitioning | Multiple worker `StepExecution`s in one JVM | Per-partition stateful reader; idempotent writer |
| Remote partitioning | Separate pods run partition executions | Cluster-wide `replicas × pool max`, redelivery, version skew |
| Remote chunking | Manager reads; workers process/write chunks | Manager reader bottleneck, payload size, worker idempotency |
| Remote step (Spring Batch 6.x) | Step executes on a remote process | Placement alone does not split a step into partitions |

**Never rely on `@StepScope` to fix all concurrency bugs.** It scopes beans per **`StepExecution`**, not per thread; inside a multi-threaded step, multiple threads share the same reader target. Under partitioning, each execution gets its own `ExecutionContext` and reader instance, yet writer SQL can still collide on hot database rows.

### Partitioning by Write Keys

Suppose 16 partitions all `INSERT` into `processed_orders` keyed by `(snapshotKey, id)`. With strictly disjoint IDs and immutable inputs, conflicts stay low. Yet if every partition also updates `daily_customer_totals`, any customer spanning multiple ID ranges creates a hot row.

A two-stage pattern solves this:

~~~text
Stage A:
  N workers -> batch INSERT immutable results with unique event/order key

Stage B:
  split by customer_id/bucket -> GROUP BY/aggregate
  one owner per customer key at merge time
~~~

The trade-off is an extra stage and potential aggregation lag; the payoff is **decoupling concurrent ingestion from contended aggregate-row updates**. Benchmark both stages together, not just ingestion speed.

## 14. Observability: Look Beyond `writeCount`

Instrument the full path: **worker → Spring Batch → JDBC driver → database → business output**.

| Layer | Metrics / signals | Question answered |
|---|---|---|
| Spring Batch | `readCount`, `filterCount`, `writeCount`, skips/retries, commits/rollbacks | Were items filtered, skipped, or rolled back? |
| Writer / JDBC | Parameter sets/call, batch duration, update count errors | How many items per batch; any row-count mismatches? |
| HikariCP | `active`, `idle`, `pending`, acquire/usage p95 | Are workers waiting on connections or holding them long? |
| PostgreSQL | SQL latency, wait events, locks/I/O, WAL, buffer hits, active sessions | Where does the DB bottleneck as batch/concurrency scales? |
| JVM / pod | CPU, GC, heap, allocations, throttling | Are oversized batches straining memory or CPU? |
| Business | Unique target keys, checksums, amount totals, duplicate conflicts | Is the actual output accurate? |

### PostgreSQL Diagnostic Queries

Read-only session and wait-event summary:

~~~sql
SELECT state, wait_event_type, wait_event, count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

If `wait_event_type = 'Lock'` climbs with worker count, inspect hot keys and transaction durations rather than blindly enlarging pools. If `IO`/WAL dominates, adjusting batch size or SQL plans helps more than adding replicas.

Target verification after loading a snapshot:

~~~sql
SELECT
    count(*) AS actual_rows,
    count(DISTINCT source_order_id) AS distinct_order_ids,
    sum(amount_cents) AS total_amount_cents
FROM processed_orders
WHERE source_snapshot = :snapshotKey;
~~~

This is **only one reconciliation check**. Compare counts and totals against the **immutable input snapshot**, and wherever feasible verify **full ID key sets**, checksums, or per-partition audits. Raw row counts and sums can still match by coincidence when one item is duplicated and another is missing.

### Metric Cardinality and Execution Tracing

`jobExecutionId`, `stepExecutionId`, and `partitionName` are essential in logs and traces, but never attach unbounded execution IDs as long-lived labels on time-series metrics. Aggregate metrics by `jobName`, `stepName`, and `poolName`, and use structured logs/traces to drill down into specific failed executions.

## 15. Runbook: Slow or Failing Batch Inserts/Updates

### Step 1 — Isolate the Failure Scope

Record job name, `jobExecutionId`, `stepExecutionId`, SQL template, datasource, worker/partition counts, chunk size, and driver version. Pinpoint whether the issue occurs in the **reader**, **processor**, **writer batch**, **transaction commit**, or **metadata repository**.

### Step 2 — Verify Data Integrity Before Retrying

Using unique business keys, determine which items or partitions committed successfully and check for duplicates or omissions. If a connection drops during commit, **never treat the exception as proof that the transaction rolled back**.

### Step 3 — Classify the Technical Cause

- Unique violation `23505`: valid duplicate retry or corrupt input?
- `NOT NULL` / FK violation: broken validation or wrong load order?
- `40P01` / `40001`: lock-order inversion, isolation conflicts, or hot rows?
- Pool acquisition timeout: high `pending` from held cursors/transactions or slow DB?
- Statement timeout: query/I/O/lock stall or oversized batch?
- Metadata errors: did business writes commit while checkpoints fell behind?

### Step 4 — Shed Load

When the DB saturates, **lower concurrency**, pause producers, or enforce backpressure. Never add workers and trigger immediate retries simultaneously; queued transactions simply pile up behind the same hot keys and exhaust pools.

### Step 5 — Remediate Based on the Bottleneck

- Batch too small: test 50 → 200 → 500 and measure round-trip reduction.
- Batch too large: shrink chunks/batches to shorten transactions and cut rollback scope.
- Missing prepared statements: switch to proper JDBC batching / `JdbcBatchItemWriter`.
- Hot-row upserts: partition write ownership or use append-only staging + aggregation.
- DB I/O / WAL saturation: optimize SQL/indexes, batching, scheduling, and DB capacity.
- Pool `pending`: measure cursor/transaction hold times before enlarging the pool.
- Poison records: validate, quarantine, or fail per contract—never retry forever.

### Step 6 — Restart via Official Metadata

Use Spring Batch's lifecycle / `JobOperator` per your version; never edit `BATCH_STEP_EXECUTION.STATUS` via SQL to "force" completion. Keep identifying parameters, snapshots, and partition plans fixed; confirm old workers have exited before re-dispatching the same execution.

### Step 7 — Reconcile Outputs

Compare **ID key sets**, monetary totals or checksums per business contract, unique conflict counts, and downstream state. A job marked `COMPLETED` that skipped rows via `DO NOTHING` due to matching IDs with differing payloads warrants explicit audit.

### Step 8 — Document Benchmarks and Production Guardrails

Record chunk size, driver version, pool max, worker count, DB metrics, and actual throughput before and after changes. Add alerts on retries, locks, and pool `pending`, and cap autoscaling within the cluster's connection budget.

## 16. Pre-Production Test Matrix

| Test | Input / fault | Pass criteria |
|---|---|---|
| Happy-path `INSERT` | 500 valid items, unique keys | Exact 500 rows written; checksums/keys match |
| Short trailing chunk | 1,203 items, `chunk(500)` | Processes 500 + 500 + 203 with zero omissions |
| Valid duplicate replay | Repeated `snapshotKey` + ID, identical payload | Zero duplicate rows; clean status/restart |
| Duplicate with altered payload | Same key, differing amount | Flagged/quarantined or handled per version contract, never silently dropped |
| Optimistic update success | Matching version | Updates one row and increments version |
| Optimistic update conflict | Version already incremented by another worker | 0-row update detected properly, not treated as success |
| Multi-row UPSERT duplicate | Two source rows share conflict key in one statement | Inputs deduplicated beforehand or error handled explicitly |
| Single constraint violation | Batch contains one bad `NOT NULL`/FK row | Transaction/skip/fail policy behaves properly; valid items preserved |
| JDBC batch failure | Driver throws `BatchUpdateException` | Never assumes counts equal committed rows; rolls back and reconciles |
| Crash mid-chunk | Kill worker before commit | Clean rollback/recovery with idempotent writes |
| Crash post-commit | Drop connection before checkpoint/ACK | Restart causes zero duplicate side effects |
| Lock contention | Multiple workers update one hot key | Lock waits measured; bounded retries and concurrency hold |
| Pool exhaustion | Active executions exceed pool budget | Policy-driven backpressure/timeouts, zero data corruption |
| `pgjdbc` rewrite toggle | Identical input with rewrite on vs. off | SQL behavior and throughput measured without assuming rewrite always fires |
| Set-based SQL | `INSERT ... SELECT` across ranges | Non-overlapping ranges, exact counts, safe restarts |
| Benchmark | Chunks 50/200/500/1000, workers 1/4/8 | Compares throughput, p95, WAL/locks, and output accuracy |

### Key-Set Reconciliation Test

For input IDs 1 through 1,000, compare two sets:

~~~text
expected = valid (snapshotKey, id) pairs in immutable snapshot
actual   = (source_snapshot, source_order_id) pairs in output

assert expected == actual
assert each key in output appears exactly once
assert amount/related fields satisfy business rules
~~~

This is **pseudocode**. If the pipeline intentionally filters items, compute `expected` after applying approved filter rules; if late events or multiple snapshot versions exist, track them as separate auditable inputs.

## 17. Design and Operations Checklist

- [ ] Distinguished `chunk size`, JDBC batch parameter-set count, and actual DB statements executed.
- [ ] Unique business keys / idempotency keys align with retry and restart semantics.
- [ ] Never treat `writeCount` as newly inserted row count when using `ON CONFLICT DO NOTHING`.
- [ ] Explicitly chose `INSERT`, `UPDATE`, `UPSERT`, or set-based SQL according to business semantics.
- [ ] `JdbcBatchItemWriter` uses prepared/named parameters without string concatenation.
- [ ] `assertUpdates` matches semantics: `false` for valid 0-row duplicates, `true` when updates must touch rows.
- [ ] Optimistic locking separates replays from real conflicts without masking 0-row updates.
- [ ] Duplicate keys with altered payloads are detected rather than silently ignored.
- [ ] Input snapshots/cutoffs, partition plans, and `ItemStream` checkpoints remain stable across restarts.
- [ ] Stateful readers have proper scope/lifecycle; multi-threaded steps never share unsafe cursors.
- [ ] Chunk and batch sizes are benchmarked on realistic data rather than chosen from folklore.
- [ ] Measured Hikari active/pending/acquire, SQL latency, WAL/I/O, and lock waits.
- [ ] Worker concurrency stays within connection budgets of both business and metadata DBs.
- [ ] `pgjdbc` rewrite, `COPY`, and multi-row SQL enabled only after testing driver and SQL shape.
- [ ] Transient retries are bounded with backoff; permanent data errors never loop indefinitely.
- [ ] External non-DB side effects are protected by outboxes, deduplication, or idempotency keys.
- [ ] Tested pre/post-commit crashes, duplicate redeliveries, version conflicts, and output reconciliation.

## 18. Hands-On Exercises

### Exercise 1 — Chunk vs. JDBC Batch

Given 1,203 items and `chunk(500)` where the processor filters 13 items in the first chunk and 6 in the final chunk, calculate how many items the writer receives per call and explain why `writeCount` need not equal newly inserted rows when using `DO NOTHING`.

### Exercise 2 — Building an INSERT `JdbcBatchItemWriter`

Write a writer consuming `OrderRow` and inserting into `processed_orders`. Test `assertUpdates(true)` and replay a valid duplicate with `ON CONFLICT DO NOTHING`; observe the failure, explain when `assertUpdates(false)` is appropriate, and design a check for duplicates carrying altered payloads.

### Exercise 3 — Versioned `UPDATE`

Add a `version` column and implement an update writer with `WHERE version = :expectedVersion`. Have two workers read version 4 simultaneously. Verify only one succeeds; ensure the other classifies the 0-row update and retries or reconciles per business rules without overwriting data.

### Exercise 4 — `pgjdbc` Benchmarking

On the same snapshot and driver, compare JDBC batch `INSERT` with `reWriteBatchedInserts` disabled vs. enabled across different SQL shapes (plain insert, insert with conflict handling). Inspect driver/server logs and query metrics to verify whether rewriting triggered and how throughput changed.

### Exercise 5 — JDBC Batch vs. `INSERT ... SELECT`

For a transformation involving simple column renaming and arithmetic, compare Spring Batch `JdbcBatchItemWriter` against range-based `INSERT ... SELECT`. Measure wall-clock time, DB CPU/I/O/WAL, transaction duration, output keys, and per-range restartability.

### Exercise 6 — Finding the Right Batch Size

Run `chunk(50)`, `chunk(200)`, `chunk(500)`, and `chunk(1000)` across 1, 4, and 8 workers on the same snapshot. Capture throughput, p95 query/commit latency, lock waits, Hikari `pending`, rollbacks, and heap usage. Explain where raising chunk size or worker count starts degrading performance.

### Exercise 7 — Post-Commit Fault Injection

Allow a worker to commit a batch successfully, then sever connectivity before the manager records the checkpoint. Restart the same `JobInstance` and verify unique business keys and outputs remain exact. Repeat with a non-idempotent writer to demonstrate duplication, then add proper guards.

### Exercise 8 — Bad-Data Runbook

A job finishes `COMPLETED` with `writeCount=1,000,000`, yet the output holds only 998,700 rows due to `ON CONFLICT DO NOTHING`. Design a diagnostic procedure distinguishing valid duplicates, source ID reuse, overlapping partitions, and dropped rows; list the metrics/audits required before releasing output to downstream jobs.

**Self-check:** Why doesn't `chunk(500)` imply 500 connections? Does `JdbcBatchItemWriter` force the driver to send one single SQL statement? When is `assertUpdates(false)` valid, and when is it dangerous? Why is an additive UPSERT not automatically idempotent? Why can `writeCount` differ from inserted rows? When does `INSERT ... SELECT` beat a Java `ItemWriter`? Why can oversized batches worsen rollback, lock, and pool pressure? How do you prove data correctness after a crash between commit and checkpoint?

## 19. Summary

**Batch inserts and batch updates** cut overhead when Spring Batch writes large datasets, yet they must be understood across **three distinct layers**: Spring Batch chunks governing transactions and checkpoints, JDBC batching grouping parameter sets, and set-based SQL leveraging database set operations. `JdbcBatchItemWriter` integrates cleanly with chunk-oriented steps; PostgreSQL UPSERTs, `pgjdbc` batch rewriting, and `INSERT ... SELECT` are tools to evaluate against your SQL shape, driver, and real workload.

Performance must never come at the expense of corrupt data. Pair throughput tuning with **unique business keys, deliberate `assertUpdates` settings, conflict-aware optimistic updates, stable readers/checkpoints, transaction-boundary retries/rollbacks, idempotent external side effects, and business-key reconciliation**. Increase batch size or worker count only after measuring throughput, lock/I/O behavior, pool pressure, and restart correctness on representative data.
