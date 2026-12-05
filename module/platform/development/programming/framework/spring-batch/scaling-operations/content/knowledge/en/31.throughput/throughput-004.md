# Write Rate and Flush Cost in Spring Batch

## 1. Scaling Up Workers Yet Writes Stay Slow: Where Is the Problem?

A payment system processes 20 million events every night. The reader can read over 100,000 events/second and the processor merely normalizes a few fields, yet the job only **successfully writes 8,000 events/second**. When scaling workers from 4 to 16, the dashboard shows `writeCount` rising faster at first, then PostgreSQL begins accumulating transactions waiting on I/O, `WALSync`, locks, or connections. Total runtime barely drops.

That scenario calls for two distinct measurements:

1. **Write rate:** Within a given real-time window, how many items, rows, or bytes are successfully written per the *business definition*?
2. **Flush cost:** How much time, CPU, I/O, transaction duration, or lock contention is spent pushing data from application buffers/drivers/persistence contexts down to lower layers and guaranteeing the desired durability?

The two measurements are related but **not synonymous**. A fast return from `ItemWriter.write(...)` does not prove the transaction committed durably. A JDBC batch processing 500 parameter sets in one call does not guarantee the driver sends a single SQL statement. An `EntityManager.flush()` sending SQL does not mean the transaction has committed. And a PostgreSQL commit involves WAL, yet **does not require flushing all data pages immediately at commit time**.

This **"Write Rate and Flush Cost"** lesson belongs to the **Throughput** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data volumes via multi-threaded steps, parallel steps, partitioning, and distributed architectures—while measuring bottlenecks, controlling thread safety, ensuring retry/restart safety, and choosing operational setups suited to available resources.

After this lesson, you will be able to:

- Clearly distinguish **attempted, writer-accepted, database-affected, and committed business write rates**.
- Identify distinct flush layers: JDBC batch execution, Hibernate/JPA flush, file buffer flush/fsync, and PostgreSQL WAL sync/checkpoint.
- Measure `write()`, chunk commit, transaction, WAL, and database I/O latencies without conflating them.
- Tune chunk size, JDBC batch size, flush cadence, and worker concurrency based on evidence.
- Diagnose bottlenecks in row locks, connection pools, WAL/disk, network, GC, or downstream services.
- Preserve correctness across pre-/post-commit crashes, retries, duplicate deliveries, and restarts.
- Plan controlled benchmarks on the same snapshot, comparing real throughput against resource cost.

**Versions used in examples:** Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, Spring JDBC/Micrometer, and PostgreSQL. Some APIs/imports change in Spring Batch 6.x; verify against your deployed version. PostgreSQL WAL and Hibernate details **do not automatically apply** to every database or JPA provider.

## 2. Which Write Rate Are You Measuring? Define Before Graphing

Avoid labeling every "rows/s" chart as write throughput. In a job with filtering, retries, upserts, and duplicate inputs, different counters carry different semantics.

| Quantity | Interpretation | Common Misconception |
|---|---|---|
| **Input/read rate** | Items fed into the pipeline by the reader per interval | Fast reading does not imply fast writing |
| **Writer call rate** | Calls to `ItemWriter.write` per second | Each call can contain 1, 100, or 1,000 items |
| **Writer item rate** | Items passed to the writer per second | Items may hit `ON CONFLICT DO NOTHING` or roll back |
| **DB affected-row rate** | `INSERT/UPDATE/DELETE` row count reported by the DB | With upserts, triggers, or special batch update counts, does not equal business records |
| **Committed-row rate** | Changes actually committed in the DB per contract | Must be measured post-commit or via DB reconciliation, not just inside `write()` |
| **Unique business key rate** | Valid new/accepted business keys committed per second | Ideal for idempotent ETL; separates duplicate deliveries |
| **Write byte rate** | Payload bytes or actual bytes written through a layer per second | Payload bytes, WAL bytes, and disk bytes have three different denominators |
| **Retry/rollback rate** | Count or ratio of rework/rollbacks | Rising rate can keep workers busy with zero useful progress |

### 2.1. End-to-End Write Rate

For a job processing an immutable snapshot with clear start and end timestamps:

\[
R_{\mathrm{committed}}=
\frac{N_{\mathrm{business\ writes\ committed}}}
{T_{\mathrm{wall}}}
\]

Here `T_wall` is **actual wall-clock elapsed time**, including time spent waiting in queues, waiting on locks, committing, polling metadata, and coordination overhead. Report `items/s`, `rows/s`, `MiB/s`, and total job completion time together when record sizes vary.

For example, suppose a job passes 1,000,000 items to the writer, and 40,000 are valid duplicates skipped via `ON CONFLICT DO NOTHING`. `writeCount` may reflect items handed to the writer, whereas *newly accepted* rows total only 960,000. If a dashboard divides `writeCount / wall time` and claims 1,000,000 rows were added to the DB, that conclusion is wrong.

### 2.2. Instantaneous vs. Average Rate

Throughput charts should use **deltas over a time window**:

\[
R_{\Delta t}=\frac{N(t_2)-N(t_1)}{t_2-t_1}
\]

An overall average of 20,000 rows/s can hide a 30-second stall where writes drop near zero due to WAL sync or lock wait spikes. Examine **time-series graphs** and `p50/p95/p99` latency percentiles alongside throughput.

**Avoid double-counting retries:** if an item is attempted three times and committed once, the attempted write rate counts three attempts while the committed business rate counts only **one valid outcome**.

### 2.3. Write Amplification

A small business event can trigger multiple database writes: row data, indexes, WAL, metadata, outbox tables, triggers, and vacuum overhead. You can estimate:

\[
A_{\mathrm{WAL}}=
\frac{\Delta\mathrm{WAL\ bytes}}
{\mathrm{logical\ payload\ bytes\ committed}}
\]

This is an **observational ratio for comparing identical workloads**, not a constant or a measure of total physical I/O. PostgreSQL WAL is shared instance-wide; measuring one job concurrently with other workloads introduces noise. Full-page images, index maintenance, transaction patterns, and checkpoint cadence can all inflate WAL volume.

## 3. Flushes Cross Distinct Layers

"Flush" means different things at different layers:

~~~mermaid
flowchart TD
    A[ItemWriter receives Chunk] --> B[Application / ORM buffer]
    B --> C[JDBC executeBatch / SQL to DB]
    C --> D[DB executes INSERT/UPDATE + writes WAL buffers]
    D --> E[Transaction COMMIT]
    E --> F[WAL write/sync per durability config]
    F --> G[Commit acknowledged per policy]
    D --> H[Dirty data pages in shared buffers]
    H --> I[Background writer / checkpoint writes data pages]
    G --> J[Job updates checkpoint / next chunk]
~~~

**The paths in this diagram are conceptual**: the DB can interleave operations, WAL can be written before commit, and checkpoints run asynchronously; not every chunk executes every node sequentially. Still, the diagram highlights **four operations that must not be conflated**:

1. **Application/JPA buffer flush:** emitting SQL from memory toward the database.
2. **JDBC batch execution:** driver/server processing multiple parameter sets.
3. **Transaction commit and WAL synchronization:** database deciding when to acknowledge commit per durability policy.
4. **Dirty data page flush/checkpoint:** writing modified pages from DB cache to storage, often **after commit**.

### Quick Comparison Table

| Action | Approximate Meaning | Proves Business Data Is Committed and Durable? |
|---|---|---|
| `ItemWriter.write(chunk)` returns | Writer completed its call per its contract | **No**, the chunk transaction may not have committed yet |
| `PreparedStatement.executeBatch()` returns | Driver received execution results for the SQL batch | **No** if the transaction has not committed |
| `EntityManager.flush()` returns | Provider synchronized the persistence context via SQL | **No**, flush is not commit |
| `FileWriter.flush()` returns | Application buffer pushed to file/OS layer | **Not by default**; depends on fsync and filesystem |
| PostgreSQL `COMMIT` acknowledged | Transaction committed per server and replication policy | Guarantees depend on `synchronous_commit`, fsync, and topology |
| Database checkpoint finishes | DB flushed dirty pages and established a recovery point | Not a per-chunk synchronous operation |
| Spring Batch checkpoint updates | `ExecutionContext`/`StepExecution` records lifecycle progress | Does not replace DB/file durability or idempotency |

**Key takeaway:** timing a `write()` call measures **writer-call latency**; never label that metric `durable_flush_ms`.

## 4. JDBC Batch Writes: Fewer Round Trips, Still Needs Transactions

In Spring Batch 5.2, `JdbcBatchItemWriter` typically uses Spring JDBC batch updates to take a `Chunk<T>` and submit parameter sets for a single SQL template.

### 4.1. Source and Target Tables

Example processing immutable records within a snapshot:

~~~sql
CREATE TABLE incoming_payments (
    id           BIGINT PRIMARY KEY,
    snapshot_key VARCHAR(80) NOT NULL,
    account_id   BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_incoming_payments_snapshot_id
    ON incoming_payments (snapshot_key, id);

CREATE TABLE applied_payments (
    snapshot_key VARCHAR(80) NOT NULL,
    payment_id   BIGINT NOT NULL,
    account_id   BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    applied_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_key, payment_id)
);
~~~

The unique key `(snapshot_key,payment_id)` guards against duplicates **within a snapshot**. If the same key reappears with a different amount, `DO NOTHING` will silently ignore the mismatch; the application must validate or checksum when the source contract requires immutable inputs.

### 4.2. Java Writer Using JDBC Batching

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record PaymentRow(
        long id, String snapshotKey, long accountId, long amountCents) {}

@Configuration
public class PaymentWriterConfiguration {

    @Bean
    public JdbcBatchItemWriter<PaymentRow> paymentJdbcWriter(
            @Qualifier("businessDataSource") DataSource dataSource) {

        return new JdbcBatchItemWriterBuilder<PaymentRow>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO applied_payments
                        (snapshot_key, payment_id, account_id, amount_cents)
                    VALUES
                        (:snapshotKey, :id, :accountId, :amountCents)
                    ON CONFLICT (snapshot_key, payment_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("snapshotKey", item.snapshotKey())
                                .addValue("id", item.id())
                                .addValue("accountId", item.accountId())
                                .addValue("amountCents", item.amountCents()))
                .assertUpdates(false)
                .build();
    }
}
~~~

`PaymentRow` is a package-private record in the same package as the step/readers; if referenced from another package, declare it `public` in `PaymentRow.java`. `businessDataSource` must be the application bean dedicated to business data writes.

`assertUpdates(false)` is an **intentional choice** for `ON CONFLICT DO NOTHING`, since valid duplicates insert 0 rows. For an `UPDATE ... WHERE version = :expectedVersion` where every item *must* update one row, set `assertUpdates(true)` and classify 0-row conflicts explicitly instead of masking lost updates.

### 4.3. Worker Step, Chunk, and Commit

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

// Method inside the worker's @Configuration class:
@Bean
public Step paymentLoadStep(
        JobRepository jobRepository,
        @Qualifier("businessTransactionManager")
        PlatformTransactionManager businessTransactionManager,
        @Qualifier("paymentReader")
        JdbcCursorItemReader<PaymentRow> paymentReader,
        @Qualifier("meteredPaymentWriter")
        ItemWriter<PaymentRow> meteredPaymentWriter) {

    return new StepBuilder("paymentLoadStep", jobRepository)
            .<PaymentRow, PaymentRow>chunk(500, businessTransactionManager)
            .reader(paymentReader)
            .writer(meteredPaymentWriter)
            .build();
}
~~~

`paymentReader` and `meteredPaymentWriter` require corresponding bean definitions; the next section builds the metered writer. Stateful JDBC readers in partitioning should use `@StepScope` tied to `StepExecution` and stable `ItemStream` checkpoints. Declaring the return/parameter type as `JdbcCursorItemReader` in wiring also ensures the framework detects the `ItemStream` interface through scoped proxies rather than hiding it behind an overly broad `ItemReader` type. This snippet illustrates **wiring**, not a complete copy-and-run application.

### 4.4. `chunk(500)` Does Not Mean "Flush Exactly 500 Rows"

If the processor filters 50 items, the writer receives only 450 items. If 20 of those 450 hit a unique conflict and trigger `DO NOTHING`, only 430 new rows are inserted. A chunk can also be smaller at end-of-input or replayed after rollback.

Spring Batch's `writeCount` reflects items passed through the writer lifecycle; **it is not a counter of newly committed rows in the database**, especially with UPSERTs, triggers, skips, retries, and multi-datasource setups.

### 4.5. pgjdbc `reWriteBatchedInserts`

The PostgreSQL JDBC driver provides the option:

~~~properties
# Example pgjdbc URL, not a Spring Batch property:
jdbc:postgresql://db.internal:5432/app?reWriteBatchedInserts=true
~~~

For **eligible SQL `INSERT` statements**, the driver *may* rewrite JDBC batch parameter sets into multi-row SQL to reduce round trips and overhead. Applicability depends on **pgjdbc version, SQL shape, `RETURNING`/UPSERT clauses, and batch behavior**. Do not assume rewriting automatically triggers for the `ON CONFLICT` statement above: verify via driver/server query logs or benchmark on your exact version and SQL.

A batch with N parameter sets does **not** mean the server always receives a single network packet, a single statement, or a single WAL flush. Those are three separate optimization layers.

## 5. JPA/Hibernate: Flushing Persistence Context Is Not COMMIT

In JPA, `EntityManager.persist(entity)` or `merge(entity)` may **record changes in the persistence context** before any SQL is emitted. `EntityManager.flush()` asks the provider to synchronize pending changes to the database. Yet the transaction can still roll back after flushing.

~~~mermaid
sequenceDiagram
    participant S as ItemWriter/JpaItemWriter
    participant E as EntityManager
    participant D as Database
    S->>E: persist/merge multiple entities
    Note over E: Persistence context / dirty checking
    S->>E: flush()
    E->>D: INSERT/UPDATE per provider/batching
    D-->>E: SQL execution result
    Note over S,D: Transaction may not have committed yet
    S-->>D: commit at transaction boundary
~~~

### 5.1. Flush Cost in ORMs

Overhead can come from:

- Dirty checking across many managed entities.
- Planning and ordering SQL `INSERT`/`UPDATE`/`DELETE` statements.
- Issuing statements over JDBC and checking optimistic versions and constraints.
- Memory/GC pressure as the persistence context accumulates entities.
- JDBC batching variations driven by ID generators, cascades, associations, and provider settings.

`flush()` is typically needed when application logic requires SQL execution prior to another query or check in the same transaction. **Do not manually flush after every item to "guarantee durability"**: it destroys batching efficiency, multiplies round trips, and still does not produce a durable commit.

### 5.2. `JpaItemWriter` and Hibernate Batching Configuration

In Spring Batch 5.x, `JpaItemWriter` writes entities through JPA. With Hibernate, an illustrative application configuration is:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
~~~

`hibernate.jdbc.batch_size=50` is **Hibernate's JDBC-layer batch size**, distinct from `chunk(500)`. For a chunk of 500 entities, the provider may split SQL into smaller JDBC batches; actual statement counts depend on entity types, ID generation, relationships, and flush boundaries.

**Things to verify on your real application:**

1. `GenerationType.IDENTITY` can restrict or disable JDBC insert batching in many Hibernate versions; inspect SQL/driver logs instead of assuming.
2. Calling `saveAll(...)` on a JPA repository **does not by itself prove** effective JDBC batching is active.
3. `order_inserts`/`order_updates` can improve SQL grouping while altering statement execution order; test constraints and business semantics.
4. `JpaItemWriter` has version-specific flush/clear behavior that cannot be overridden simply by calling `EntityManager.flush()` in a processor.
5. Interactions with the JPA first-level cache, cascades, and optimistic locking can cause a chunk to retain far more objects than the raw item count.

### 5.3. Flush Then Rollback

~~~text
Transaction starts
  persist 100 entities
  EntityManager.flush() succeeds
  validation/API/transaction error occurs
ROLLBACK

=> 100 rows may have been tentatively processed by the SQL engine,
   but were never committed as valid business outcomes.
~~~

Never increment a `committed_rows` counter immediately after `flush()`. For sustainable write rates, track results **post-commit** or reconcile accepted records in the database.

## 6. File Output: Buffer Flush Is Not fsync or Job Completion

Write rate also applies to `FlatFileItemWriter`, CSV exports, or workers writing temporary files to local disk before uploading to object storage.

| Operation | What Can Be Guaranteed | What Is Not Guaranteed |
|---|---|---|
| `write(...)` to application buffer | Content placed into the writer's buffer | Not necessarily received by the OS or committed by the chunk |
| `flush()` on writer/file stream | Application-layer buffer pushed to the next layer | Not necessarily durably synced to physical media |
| `FileChannel.force(...)` / equivalent fsync | Requests OS to flush content/metadata to storage per filesystem/OS contract | Does not turn file output and DB metadata into one distributed transaction |
| Closing the file | Completes handle/buffer lifecycle | Does not confirm downstream upload or consumption succeeded |
| Object storage upload completes | API reports status per provider contract | Downstream processing/audit still needs separate verification |

`FlatFileItemWriter` offers a `forceSync` option on supporting Spring Batch versions; enabling it increases file sync guarantees and can **add significant latency** depending on storage. Never equate every `flush()` with fsync, nor rely on fsync alone to solve job-level restart or idempotency.

### Example `FlatFileItemWriter` Configuration (Spring Batch 5.x)

~~~java
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.batch.item.file.transform.DelimitedLineAggregator;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

// Placed inside a @Configuration class; illustrative @Bean method:
@Bean
public FlatFileItemWriter<PaymentRow> csvPaymentWriter() {
    DelimitedLineAggregator<PaymentRow> aggregator =
            new DelimitedLineAggregator<>();
    aggregator.setDelimiter(",");
    aggregator.setFieldExtractor(item -> new Object[] {
            item.id(), item.snapshotKey(),
            item.accountId(), item.amountCents()
    });

    FlatFileItemWriter<PaymentRow> writer =
            new FlatFileItemWriterBuilder<PaymentRow>()
                    .name("csvPaymentWriter")
                    .resource(new FileSystemResource(
                            "/var/batch/out/payments.csv"))
                    .lineAggregator(aggregator)
                    .build();

    writer.setForceSync(true); // Weigh cost against durability requirements.
    return writer;
}
~~~

This example only shows output writer configuration; you must supply directories/permissions, lifecycle management, headers/escaping, formatting, and the input snapshot. `DelimitedLineAggregator` in this snippet **only joins fields with commas** and does not automatically perform full CSV quoting/escaping if text fields contain commas, quotes, or newlines; add a proper CSV encoder if your data can contain those characters. In production, consider **writing a per-run/per-partition temporary file → closing and validating → atomic rename within the same filesystem or publishing an object version** to prevent downstream consumers from reading partial files. Renames, object storage publishing, and `JobRepository` each have separate failure semantics.

If multiple partitions write to **the same filename**, data can interleave or overwrite. Each partition should own a distinct output key; a manager step can merge files after all partitions finish. `@StepScope` helps late-bind per-`StepExecution` output filenames, but **does not make concurrent multi-threaded writes to a single file safe**.

## 7. PostgreSQL: Commit, WAL Sync, and Checkpoint Are Three Different Things

PostgreSQL uses **Write-Ahead Logging (WAL)**. When transactions modify data, the database generates WAL records for crash recovery. Under standard durability settings, commit acknowledgment ties to writing/syncing the relevant WAL records; **dirty data pages do not have to be written to data files at the same moment**.

~~~mermaid
flowchart TD
    U[UPDATE / INSERT] --> B[Buffers + WAL records]
    B --> C[COMMIT request]
    C --> F[WAL write/sync per synchronous_commit and I/O]
    F --> A[Commit acknowledgment]
    B --> D[Dirty data pages]
    D --> K[Checkpoint/background writer]
    K --> S[(Data files on storage)]
    F --> W[(WAL files)]
~~~

### 7.1. Terms to Distinguish

- **WAL records/bytes:** physical/logical log records generated from changes under WAL mechanics; byte counts are not payload size.
- **WAL write:** moving WAL buffers down to the OS/filesystem write layer per database implementation.
- **WAL sync:** syncing WAL as required by durability policy; can dominate commit latency.
- **Group commit:** multiple commits can share WAL sync work; total `wal_sync` count does not necessarily equal transaction commit count.
- **Checkpoint:** flushing dirty pages to storage and establishing a recovery point; can create periodic I/O pressure, **not "flushing data files for each chunk at COMMIT"**.
- **Full-page image:** PostgreSQL may write whole page images into WAL under certain conditions, increasing WAL bytes.

### 7.2. Durability Settings Are Business Decisions

`synchronous_commit` controls when PostgreSQL acknowledges commit relative to WAL sync/replication depending on topology; `fsync` governs crash-safety guarantees. **Never disable `fsync` or weaken durability for financial data just to make a write-rate graph look better**.

Changing `synchronous_commit` can lower latency in some workloads while accepting **the risk of losing acknowledged transactions on crash** depending on the setting. Any change requires business sign-off, alignment with recovery objectives, and crash/recovery drills; never treat it as a harmless "tuning knob".

### 7.3. Why Tiny Chunks Usually Incur High Commit Cost

With one million items and chunk size 50, the job executes far more chunk transactions than with chunk size 500. When every commit carries noticeable overhead, very small chunks allow commit/WAL sync/metadata updates to consume most of the runtime.

Conversely, a 20,000-item chunk holds transactions and locks longer while increasing memory and rollback cost. **The goal is not reducing COMMIT count to 1**, but finding the best throughput while keeping latency, memory, locks, and restarts safe.

## 8. Separating Writer-Call Latency, Commit Latency, and End-to-End Rate

Timeline of **one chunk**:

~~~text
|--------- READ + PROCESS ---------|
                                  |----- ItemWriter.write() -----|
                                        JDBC executeBatch / JPA flush
                                                                |--- COMMIT ---|
                                                                              | metadata/context
                                                                              | continue next chunk

ItemWriter.write() duration != COMMIT duration
COMMIT duration != total job completion time
Successful COMMIT on business DB != guarantee metadata/broker committed together
~~~

Three complementary measurements:

- **`writer_call_duration`:** from just before calling `delegate.write(chunk)` until it returns or throws.
- **`chunk_duration`:** duration of the full chunk, covering read/process/write and transaction boundaries per the chosen observation hook.
- **`committed_business_rate`:** rate at which business keys are genuinely accepted post-commit, measured from the target table/ledger or reliable post-commit records.

If `writer_call_duration` is low while `chunk_duration` is high, commits, reading/processing, or metadata updates may be the bottleneck. If `chunk_duration` is low yet job wall-clock time is high, check queues, partition distribution, manager polling, the slowest partition, and startup/shutdown overhead.

### 8.1. Measuring a JDBC Writer with Micrometer

Example decorator measuring writer **call** duration and items **attempted**, without labeling them "committed":

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MeteredWriterConfiguration {

    @Bean("meteredPaymentWriter")
    public ItemWriter<PaymentRow> meteredPaymentWriter(
            @Qualifier("paymentJdbcWriter")
            JdbcBatchItemWriter<PaymentRow> delegate,
            MeterRegistry registry) {

        Timer callTimer = Timer.builder("batch.writer.call.duration")
                .tag("writer", "payments")
                .description("Time spent inside delegate ItemWriter.write")
                .register(registry);

        Counter attemptedItems = Counter.builder("batch.writer.items.attempted")
                .tag("writer", "payments")
                .description("Items passed to writer, including retries")
                .register(registry);

        return chunk -> {
            attemptedItems.increment(chunk.size());
            long started = System.nanoTime();
            try {
                delegate.write(chunk);
            } finally {
                callTimer.record(
                        System.nanoTime() - started, TimeUnit.NANOSECONDS);
            }
        };
    }
}
~~~

`PaymentRow` and `paymentJdbcWriter` are declared in Section 4. `System.nanoTime()` is suitable for measuring elapsed durations in-process, not wall-clock timestamps. The `finally` block records **failed** calls as well, because errors are part of the latency distribution; add a separate error counter if you need to separate successes from failures.

**Decorator limitations:**

- `attemptedItems` **intentionally recounts retried items**.
- `callTimer` measures only `write()` duration, **excluding the subsequent commit**.
- `ItemWriter` here is only the write interface; if wrapping a delegate that also implements `ItemStream.open/update/close`, the decorator must forward lifecycle methods or register the `ItemStream` separately. `JdbcBatchItemWriter` does not require cursor-style reader checkpoints.
- Do not put `jobExecutionId`/`stepExecutionId` as tags on long-lived time series when cardinality is high; use structured logs/traces to isolate specific executions.

### 8.2. Where Do Spring Batch Listeners Measure?

`ItemWriteListener.beforeWrite/afterWrite/onWriteError` observe writer timing. However, `afterWrite` fires **before transaction commit** in the chunk lifecycle, not as a durability confirmation callback.

`ChunkListener.afterChunk` generally runs after the chunk transaction succeeds in the processing lifecycle. Even so, understand **which resources the transaction manager covers**. When the business DB, metadata DB, and message broker are separate resources, a Spring Batch callback does not automatically form an exactly-once boundary across all systems.

To measure committed outcomes, combine:

1. Appropriate listeners/transaction synchronization, **never emitting business progress prematurely before commit**.
2. Counters derived from a committed **ledger/idempotency table** or outbox.
3. Snapshot/partition reconciliation queries by business key, accepting minor metric update lag.

In production, a pod crash right after DB commit can drop an in-memory metric increment—which is why **in-memory counters must never serve as financial sources of truth**.

### 8.3. Relative Latency Breakdown

A chunk can be decomposed as:

\[
T_{\mathrm{chunk}}\approx
T_{\mathrm{read}}+T_{\mathrm{process}}
+T_{\mathrm{writer}}+T_{\mathrm{commit}}
+T_{\mathrm{metadata}}+T_{\mathrm{overhead}}
\]

Components may overlap or be measured at different hooks; addition is a **mental model**, so never sum heterogeneous timers and treat the total as exact. Start with wall-clock chunk duration and writer-call timers, then use DB transaction/WAL metrics to explain remaining wait time.

## 9. PostgreSQL Metrics for WAL/Flush Cost

To tell whether WAL is limiting write throughput, read metrics with explicit **scope and time bounds**.

### 9.1. Instance-Wide WAL Statistics

On PostgreSQL versions providing `pg_stat_wal` and these columns:

~~~sql
SELECT wal_records,
       wal_fpi,
       wal_bytes,
       wal_write,
       wal_sync,
       wal_write_time,
       wal_sync_time,
       stats_reset
FROM pg_stat_wal;
~~~

- `wal_records`: number of WAL records.
- `wal_fpi`: number of full-page images written.
- `wal_bytes`: WAL bytes generated since stats reset.
- `wal_write` and `wal_sync`: WAL write/sync operations recorded by PostgreSQL.
- `wal_write_time` and `wal_sync_time`: associated timings, **meaningful only if timing collection is enabled** (such as `track_wal_io_timing`, depending on version).
- `stats_reset`: start timestamp of the stats window.

These counters are **cumulative**, not rates. Take two snapshots `t0, t1` and compute deltas. `pg_stat_wal` is **PostgreSQL instance-wide**, so concurrent workloads affect the numbers; benchmark in isolation or account for background noise.

### 9.2. Per-Database Transaction/IO Statistics

~~~sql
SELECT datname,
       xact_commit,
       xact_rollback,
       blks_read,
       blks_hit,
       temp_bytes,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
~~~

`xact_commit` is a **database** transaction commit counter, not equal to **Spring Batch committed chunks**: other applications commit transactions too, and one chunk can use multiple resources/transactions depending on configuration.

`blks_read` and `blks_hit` describe buffer-manager block accesses, not total bytes written to storage. For deeper visibility into data-file I/O and checkpoints, depending on version you can inspect `pg_stat_io`, `pg_stat_bgwriter`, `pg_stat_checkpointer`, and storage monitoring; **view schemas and metrics vary across PostgreSQL versions**.

### 9.3. Inspect Wait Events During Slowdowns

~~~sql
SELECT state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

Reading the output:

| Signal | Likely Related To | What Else to Distinguish |
|---|---|---|
| WAL sync/write wait events | WAL I/O or commit path | Storage latency, group commit, config, and other load |
| `wait_event_type='Lock'` | Row/transaction/table lock contention | Hot keys, transaction lifetime, blocker PID |
| `wait_event_type='IO'` | Waiting on storage | Read/write I/O, buffer cache, checkpoint pressure |
| Many `idle in transaction` | Code holding transactions open too long | Network calls / slow processors, connection holds |
| High Hikari pending yet low DB CPU | Pool starvation or app holding connections | Cursor readers, nested transactions, lock waits |
| High DB CPU, low WAL | SQL/index/trigger/CPU processing | Query plans, JIT/CPU profile, connection count |

**Do not attribute every I/O wait event to WAL flushing.** PostgreSQL has many I/O wait types; exact `wait_event` names vary by version and backend.

### 9.4. `EXPLAIN` Has Real Cost and Side Effects

To analyze an `UPDATE`/`INSERT` on staging:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, WAL)
UPDATE applied_payments
SET amount_cents = amount_cents + 1
WHERE snapshot_key = 'test-snapshot'
  AND payment_id BETWEEN 1000 AND 2000;
~~~

**`EXPLAIN ANALYZE` actually executes the statement**, modifying data and generating WAL. Run it only against synthetic data or inside a controlled transaction that rolls back on staging—never casually on production. The `WAL` output of `EXPLAIN` reports metrics for that statement alone, excluding later system-wide effects.

## 10. A Little's Law View of Queues and Backpressure

If upstream pushes 50,000 items/second while the writer stage commits only 20,000 items/second, the input queue grows. Over a short interval before hitting system limits, backlog grows roughly by:

\[
\Delta Q \approx
(R_{\mathrm{arrival}}-R_{\mathrm{committed}})\times \Delta t
\]

In steady state, **long-term arrival rate must stay below sustainable service capacity**, or the pipeline must apply throttling, bounded buffering, and backpressure. Pushing more data into the JVM or broker will not make a saturated database write faster.

### Where to Place Backpressure

~~~mermaid
flowchart LR
    A[Input reader / producer] --> Q[Bounded queue]
    Q --> W[Worker concurrency limiter]
    W --> DB[(Business DB)]
    DB --> M[Commit-confirmed progress]
    M --> C[Checkpoint / next work]
~~~

- **Multi-threaded step:** bound `TaskExecutor` threads/queue and verify reader thread safety.
- **Local partitioning:** bound the partition executor, concurrent cursor readers, and business pool.
- **Remote partitioning:** bound consumer concurrency / in-flight `StepExecution`s and budget `replicas × maximumPoolSize`.
- **Remote chunking:** manager reads/splits chunks and workers write; bound in-flight chunks and message sizes instead of letting queues grow without limit.
- **Remote step 6.x:** offloading one logical step to a remote worker does not inherently split it into parallel parts to raise committed rate.

Increasing concurrency only helps when the bottleneck is at the CPU/application layer **and** the database/downstream still has spare capacity. If WAL/disk or hot rows are saturated, adding workers typically raises p95 write/commit latency and can even reduce throughput.

### Little's Law Is Only an Explanatory Tool

In a relatively stable system:

\[
L\approx\lambda W
\]

`L` is average in-flight requests, `\lambda` is throughput, and `W` is average latency. If commit latency doubles and you try to preserve throughput, required concurrency rises proportionally—but this is **not a formula for sizing pools** in the presence of bursts, locks, long-lived cursors, failures/retries, or an already saturated database.

## 11. Chunk Size, JDBC Batch Size, and Worker Count: Three Separate Knobs

| Knob | Raising It May Improve | Raising It Too Far Can Cause |
|---|---|---|
| **Spring Batch chunk size** | Less commit/checkpoint overhead per item | Long transactions, prolonged locks, costly rollbacks, high memory |
| **JDBC batch size** | Fewer round trips / lower driver overhead | Hard-to-isolate `BatchUpdateException`, large buffers, parameter limits |
| **JPA/Hibernate batch size** | Grouping identical SQL, lower ORM write overhead | Limits from provider/ID generator, persistence context still grows |
| **Worker concurrency** | Parallel CPU/IO usage if app-bound | Pool/lock/WAL/DB contention, skew, and retry storms |
| **Pool `maximumSize`** | Less connection wait when DB has headroom | Excess sessions fighting for CPU/IO/locks, exceeding `max_connections` |
| **Flush cadence** | Less manual flushing helps JDBC/ORM batching | High memory, delayed error detection, long transactions if unchecked |

### Example of a Sensible Change Sequence

Suppose you run `chunk(50)` with one worker and see significant p95 commit time with almost no lock waits. Testing `chunk(200)` then `chunk(500)` can cut per-item commit overhead. Next, **hold chunk size constant** and test scaling workers from 1 to 2 to 4; if WAL sync latency and DB disk pressure spike while throughput stops climbing, stop scaling.

Conversely, if a 5,000-item chunk performs slow HTTP calls inside the transaction, shrinking chunks and moving HTTP calls to an outbox will help far more than enabling JDBC rewrite.

### JDBC and JPA Have Different Batch Sizes

A `chunk(500)` step with `JdbcBatchItemWriter` typically submits up to 500 parameter sets in one batch update per writer call. With the same `chunk(500)` using Hibernate `hibernate.jdbc.batch_size=50`, the provider may break work into smaller SQL batches, while `EntityManager.flush()` synchronizes the persistence context rather than promising "everything goes in one statement".

**Never change chunk size, Hibernate batch size, and pod count simultaneously** and claim you know why write rate changed. Vary one factor at a time while keeping snapshot, SQL, indexes, JDK, driver, and pool fixed across runs.

## 12. Strategies to Reduce Flush Cost Without Sacrificing Correctness

### 12.1. Use JDBC Batching or Set-Based SQL When Appropriate

When business transformations can be expressed purely in SQL, `INSERT ... SELECT` or `UPDATE ... FROM` by **partition range** avoids shuttling every row through the JVM, cutting network overhead and object allocations. Still, a single statement touching millions of rows can create an overly huge transaction; split into checkpointed, idempotent ranges.

When complex Java logic is required, `JdbcBatchItemWriter` reuses prepared SQL and integrates with Spring Batch transactions.

### 12.2. Eliminate Unnecessary Updates

For projection tables, update only when values actually change:

~~~sql
UPDATE applied_payments
SET amount_cents = :newAmount
WHERE snapshot_key = :snapshotKey
  AND payment_id = :paymentId
  AND amount_cents IS DISTINCT FROM :newAmount;
~~~

This condition reduces unnecessary WAL, dirty pages, and lock holds; however, if the writer relies on optimistic versioning, **0 updated rows must be explained**. Do not blindly set `assertUpdates(false)` and treat every unchanged row as success if business logic requires detecting missing rows or conflicts.

### 12.3. Control Index and Write Amplification

Every `INSERT`/`UPDATE` must maintain primary keys, secondary indexes, foreign keys, and triggers. Review which indexes actually serve read paths and constraints to remove redundant ones, **without dropping unique keys that protect idempotency** just to boost write speed.

In PostgreSQL, certain `UPDATE`s that do not touch indexed columns can use **HOT updates** when storage conditions permit, cutting index maintenance; this is a database-driven optimization, not a guarantee that every update will be HOT.

### 12.4. Partition Writes by Key

A job splitting input by time where every partition updates the same summary row `daily_total` will suffer hot-row contention. An alternative is writing immutable ledger events (each with a unique ID), then aggregating per account/tenant in a subsequent step with a single owner per write key.

### 12.5. Avoid Per-Item Flushing in JPA

If using JPA, check whether code calls `entityManager.flush()` inside a loop or `saveAndFlush(...)` per entity. Group work into bounded batches/chunks, use `JpaItemWriter`/provider lifecycles properly, and evaluate `clear()`/memory behavior by version to prevent unbounded persistence context growth.

### 12.6. Never "Optimize" by Disabling Durability

Never set `fsync=off` or casually relax `synchronous_commit` when data requires recoverable transactions. A missed fsync does not show up in `writeCount`, yet a power loss can wipe out acknowledged data and violate operational guarantees.

## 13. When Flush Cost Rises Because of Locks Rather Than Disk

A worker can spend 95% of its time inside `executeBatch()` simply **waiting on locks**, not writing WAL:

~~~text
Worker 1: UPDATE account_id=42 holds row lock
Worker 2: UPDATE account_id=42 -> waiting
Worker 3: UPDATE account_id=42 -> waiting
...
JDBC executeBatch() has not returned
Hikari active connections rising
DB CPU may still be low
~~~

Inspect `pg_stat_activity.wait_event_type` and `pg_blocking_pids(pid)` to identify blockers:

~~~sql
SELECT a.pid,
       a.application_name,
       a.wait_event_type,
       a.wait_event,
       pg_blocking_pids(a.pid) AS blockers,
       now() - a.xact_start AS transaction_age
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY transaction_age DESC NULLS LAST;
~~~

`transaction_age` is transaction age, **not exact lock wait time**. Correlate logs, query traces, and blockers to find the root cause.

On `40P01` (deadlock) or `40001` (serialization failure), you generally must roll back and retry **the entire transaction** under a bounded retry policy with backoff. Never retry the same SQL inside a PostgreSQL transaction already marked aborted. Writers must be idempotent so chunk replays do not create duplicate side effects.

## 14. Flush, Commit, and Restart: Handling Crashes at Each Boundary

One reason dashboards show high write throughput while business outputs are wrong is **counting results too early** or failing to design idempotency for replays.

### 14.1. Points Where a Crash Can Occur

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant D as Business database
    participant J as JobRepository
    participant Q as Manager/Broker
    W->>D: JDBC executeBatch for Chunk
    D-->>W: Batch SQL execution returned
    Note over W,D: Commit may not have happened yet
    W->>D: COMMIT
    D-->>W: Commit acknowledged
    Note over W,J: Crash before metadata fully reflects commit
    W--xJ: StepExecution/ExecutionContext missed checkpoint
    Q->>W: Restart or duplicate delivery
    W->>D: Re-attempt writing same items
    D-->>W: Unique key / idempotency check
~~~

This diagram **illustrates the case where business DB and metadata do not share one atomic transaction**. If both resources use a single local transaction, atomic outcomes differ. Never assume every Spring Batch deployment shares one DB/transaction manager—especially with remote partitioning, remote chunking, brokers, and external APIs.

| Failure Point | What May Have Happened | Safe Action |
|---|---|---|
| Before `executeBatch` | Chunk write data not sent yet | Framework retries/restarts per actual state |
| During `executeBatch` | Some statements may have run inside transaction without committing | Roll back transaction; do not infer "inserted N rows" from update counts |
| After `executeBatch`, before commit | SQL ran, but transaction may roll back | Do not report committed rate from writer return |
| Connection drops during commit | Client **may not know** whether DB committed | Query unique business keys/ledger and perform idempotent restart |
| After business commit, before metadata/checkpoint | Output exists, but `StepExecution` may lag behind | Do not repeat side effects; rely on idempotency/reconciliation |
| After metadata commit, before broker ACK | Broker may redeliver | Correlate execution IDs; prevent two workers from running duplicate side effects |
| After file flush, before file publish | Partial/temp file exists; downstream must not read it | Use per-run output keys/versions; rename/publish after validation, clean up clearly |

**Never use `Thread.sleep` or sever production connections for fault testing.** Run fault injection in staging with synthetic data and restore procedures.

### 14.2. Idempotent Writer for Duplicate Delivery

With `applied_payments` protected by a unique key:

~~~sql
INSERT INTO applied_payments
    (snapshot_key, payment_id, account_id, amount_cents)
VALUES
    (:snapshotKey, :paymentId, :accountId, :amountCents)
ON CONFLICT (snapshot_key, payment_id) DO NOTHING;
~~~

The same payment ID from **the same immutable snapshot** inserts at most one row. However, if a duplicate event ID arrives with a different `amount_cents`, `DO NOTHING` hides the discrepancy; enforce checksums, versions, auditing, or fail per business rules.

For cumulative updates (`balance += delta`), simply adding `ON CONFLICT` on a summary table **does not guarantee exactly-once**. You need an **event ledger** holding unique `event_id`s guarding delta application in the same transaction, or immutable events aggregated per snapshot.

### 14.3. Restarting the Same `JobInstance`

Spring Batch identifies a `JobInstance` by job name and identifying `JobParameters`. When restarting a failed job:

- Pass the **exact same identifying parameters**; do not generate a fresh `run.id` if the goal is resuming the same input.
- Keep the partition plan, boundaries, and `StepExecution`/`ItemStream` names stable.
- Ensure readers checkpoint reliably and sort keys/snapshots are immutable to prevent duplicate or skipped reads.
- Ensure writers are idempotent for chunks whose business effects may have committed before metadata caught up.
- If an old remote worker is still alive, do not blindly dispatch the same execution to a new worker.
- Reconcile business keys/bytes after restart, not just total `writeCount`.

**`JobRepository` is coordination metadata, not a distributed transaction coordinator across all downstream DBs, files, brokers, and APIs.**

## 15. Controlled Benchmarking of Write Rate and Flush Cost

Benchmarks are valid only when holding **input snapshot, target schema/indexes/unique constraints, driver, SQL, transaction policy, database capacity, and JDK/JVM** constant. If each run grows the target table, changing bloat, cache residency, hot keys, and duplicate ratios, comparisons become unfair.

### 15.1. Test Preparation

Suppose we use an immutable snapshot of 2,000,000 payment records:

1. **Baseline setup:** reset schema, indexes, source, and target state consistently before each run; clearly specify `all-new INSERT` vs. `UPSERT with duplicates`.
2. **Controlled warm-up:** stabilize JVM JIT, driver connection pool, and DB caches; report both cold and warm runs if production sees cold starts.
3. **Run a sequential baseline:** measure writer-call p95, chunk commit latency, job wall time, WAL bytes, and output correctness.
4. **Vary one variable:** increase chunk size or driver batch size while holding concurrency fixed.
5. **Scale workers next:** 1 → 2 → 4 → 8, keeping batch/chunk sizes constant.
6. **Repeat runs:** record median and range across iterations, not just the single fastest run.
7. **Separate fault injection:** test crashes, restarts, and idempotency separately; never mix failure runs into happy-path benchmark tables without clear notes.

### 15.2. Test Matrix

| Test | Chunk Size | Active Workers | What to Measure |
|---|---:|---:|---|
| A | 50 | 1 | Baseline: commit overhead and write rate |
| B | 200 | 1 | Does fewer commits improve rate? |
| C | 500 | 1 | Writer-call latency and WAL sync/bytes |
| D | 1000 | 1 | Transaction p95, memory, lock waits |
| E | 500 | 2 | Scaling from one to two executions |
| F | 500 | 4 | DB CPU/IO, pool pending, and skew |
| G | 500 | 8 | Saturation knee, retries, WAL pressure |

This is only a **test plan**, with no pre-measured performance numbers. Never turn chunk/worker counts in this table into universal "best practices"; real numbers must come from your own workload.

### 15.3. Benchmark Report Template

| Field to Record | Purpose |
|---|---|
| Job instance, image/driver/database version | Reproducibility |
| Snapshot key and expected unique IDs | Correctness denominator |
| Chunk size / JDBC/JPA batch size / active workers | Tested configuration |
| Wall-clock time and committed unique rows/s | True write rate |
| Writer-call p50/p95/p99 | Writer latency |
| Chunk/transaction duration p50/p95/p99 | Commit/boundary overhead check |
| WAL bytes delta, `wal_sync` delta/time | Write/flush pressure signals |
| DB IO/CPU/lock wait, Hikari pending | Resource bottlenecks |
| JVM memory/GC and retries/rollbacks | Non-DB overhead |
| Target unique IDs, checksum/aggregate | Post-commit business correctness |

### 15.4. Drawing "Knee-Point" Conclusions

A speedup chart may climb cleanly from 1 to 4 workers, then flatten from 4 to 8 while `wal_sync_time` or lock waits spike and Hikari pending counts appear. That signals a **resource knee point**: raising throughput further requires reducing write amplification, lock contention, or transaction cost—or changing architecture—not adding more workers.

If `writer_call_duration` drops while `chunk_duration` rises, batching likely sped up `executeBatch()` while commit, lock, or metadata overhead grew dominant. Never claim "flushing got faster" if only one timer improved.

## 16. Runbook When Write Rate Drops or Flush Cost Spikes

### Step 1 — Lock Down Metric Definitions

Verify whether the dashboard shows **attempted item rate**, `writeCount`, affected-row rate, committed unique row rate, or WAL bytes/s. Check whether elapsed time starts at manager launch or only when workers are active; separate queue lag from DB write bottlenecks.

### Step 2 — Locate the Latency

Compare the `ItemWriter.write` timer, chunk duration, transaction duration, end-to-end job wall time, and PostgreSQL wait events. If the writer is fast while chunks are slow, check commits, metadata, reader, or processor. If the writer is slow, inspect SQL, DB locks, and JDBC driver behavior.

### Step 3 — Inspect DB and Pools During the Slowdown

- Take deltas of `pg_stat_wal` and `pg_stat_database`; never read cumulative counters as rates.
- Inspect `pg_stat_activity`, `wait_event_type`, lock blockers, and long transactions.
- Compare Hikari active/idle/pending/acquire p95 across business and metadata pools.
- Check CPU, I/O, WAL device, checkpoint pressure, storage latency, and JVM GC.
- Distinguish **one misbehaving worker pod** from an **overloaded shared DB instance**.

### Step 4 — Review Recent Changes

Did someone recently raise `chunk size`, enable per-item JPA flushing, increase `replicas`, add unique indexes/triggers, change SQL upserts, upgrade drivers, alter transaction isolation, or switch output filesystems? Record image digests and configurations to roll back or reproduce if needed.

### Step 5 — Remediate Based on the Bottleneck

| Diagnosis | Priority Action |
|---|---|
| Too many writer round trips; DB has spare CPU/IO | JDBC batching, pgjdbc rewrite if applicable, set-based SQL |
| Commit/WAL overhead dominates; low locks | Try reasonably larger chunks to cut commits; verify durability/latency |
| Excessive WAL bytes | Skip no-op updates, prune redundant indexes, review batching and full-page images |
| High JPA dirty checking / heap / GC | Configure Hibernate batching, manage flush/clear, shrink persistence context |
| Hikari pending from long cursors/transactions | Shorten hold times, cap concurrency, review reader strategy |
| Hot-row / unique key locks | Partition by write key, stage immutable events, aggregate separately |
| Queue lag rising while DB is idle | Check worker count, consumer/manager throughput, broker/backpressure |
| Slow file fsync / storage | Measure filesystem, review flush cadence/durability needs, partition outputs |
| High retries / rollbacks | Fix root cause; add bounded retries with backoff and idempotency |

### Step 6 — Never Break Durability to "Fix" Throughput

Never disable `fsync`, weaken `synchronous_commit`, or drop unique constraints/idempotency keys during an incident when business data requires durability. Any change that boosts write rate while breaking recovery correctness is a **technical failure**, not an optimization.

### Step 7 — Restart and Reconcile

If partitions/chunks end `FAILED`, confirm old workers have stopped; use Spring Batch's lifecycle to restart the exact `JobInstance` with the same input snapshot and idempotent writer. Reconcile unique target IDs, totals, and checksums before releasing downstream consumers.

### Step 8 — Update Baselines and Capacity Plans

Record p95 writer/commit thresholds, WAL sync/bytes, active/pending connections, retries, and throughput at safe worker counts. Factor connection budgets into HPA and rolling updates; every added pod creates a new pool, increasing metadata load and lock-contending transactions.

## 17. Correctness and Performance Test Matrix

| Test | Setup | Pass Criteria |
|---|---|---|
| Sequential run | Single worker, immutable snapshot | Unique output IDs/amounts match input |
| Partial final chunk | 1,203 items with `chunk(500)` | 500 + 500 + 203 items processed per lifecycle |
| Filters and duplicates | Filtering plus `ON CONFLICT DO NOTHING` | Writer items distinguished from genuinely new rows |
| JDBC driver rewrite | Toggle rewrite on/off for exact SQL shape | Report measured effect; never assume one statement |
| Per-item JPA flush | Compare against batch/chunk flush | Measure SQL calls, latency, memory, and output accuracy |
| JPA transaction rollback | Flush succeeds, then throw exception | Uncommitted rows not counted as business success |
| Cursor connection hold | Multiple long-running cursor partitions | Pool budget suffices; resources close cleanly |
| WAL sync pressure | Scale workers against same schema | Clear saturation knee and latency curve identified |
| Hot row updates | 80% of events hit a few business keys | Lock waits detected; do not blindly scale workers |
| Failed JDBC batch | One item violates a constraint | Transaction/fault policy works; failing item handled per contract |
| Crash before COMMIT | Kill worker mid-chunk on staging | Clean rollback/restart with zero missing data |
| Crash after business COMMIT | Drop ACK/checkpoint in split-resource topology | Idempotency/reconciliation prevents duplicate side effects |
| Partial file writer | Crash before closing/publishing output | Downstream never reads temp file as final output |
| File `forceSync` | Toggle on/off per durability test | Measure I/O latency and document semantics |
| Separate metadata DB | Business and checkpoints in two DBs | No assumed atomicity; recovery tested |
| HPA / rolling deploy | Scale worker pods concurrently | Connection and I/O budgets respected |
| Full benchmark | 1/2/4/8 workers across chunk sizes | Rate, latency, WAL, locks, and correctness reported together |

### Minimal Invariant Suite

~~~text
expectedKeys = all valid business keys in the immutable snapshot
actualKeys   = all unique keys committed in the output snapshot

assert actualKeys == expectedKeys
assert payload/amount checksum matches contract
assert no unintended side effects after replay/restart
~~~

This is **pseudocode**, not a built-in Spring Batch API. If part of the input is validly filtered, `expectedKeys` must reflect the approved filter policy. Never compare total `writeCount` alone: one duplicated item plus one dropped item yields the exact same total count.

## 18. Pre-Production Checklist for Write Throughput Tuning

- [ ] Clearly defined write rate as attempted, writer-accepted, affected rows, or committed unique business rows.
- [ ] Dashboards never treat `ItemWriter.write()` returns as proof of transaction durability.
- [ ] Distinguished JDBC `executeBatch`, JPA `flush`, file `flush/fsync`, and PostgreSQL WAL sync/checkpoint.
- [ ] Measured writer-call latency, chunk/commit latency, DB wait events, and job wall-clock time together.
- [ ] Established immutable input snapshots, identifying `JobParameters`, and stable partition plans for restart.
- [ ] Defined unique business key/idempotency rules and policies for duplicates with conflicting payloads.
- [ ] Configured `JdbcBatchItemWriter.assertUpdates` appropriately for `INSERT`/`UPDATE`/`UPSERT` and 0-row semantics.
- [ ] Never conflated chunk item count, JDBC batch size, and SQL statement/transaction counts.
- [ ] Verified Hibernate JDBC batching in practice if using JPA; avoided indiscriminate per-entity flushing.
- [ ] Enforced per-partition file ownership, temp/publish workflows, and explicit durability policy for file outputs.
- [ ] Accounted for WAL/commit latency, locks, indexes, I/O, CPU, memory, checkpoints, and storage capacity.
- [ ] Refused to disable `fsync`/durability or unique constraints merely for speed.
- [ ] Verified reader/processor/writer thread safety for multi-threaded or partitioned execution.
- [ ] Sized connection pool budgets across max pods, metadata/business DBs, and rolling deployment surges.
- [ ] Tested chunk, batch, and concurrency changes one variable at a time on identical snapshots and target DB states.
- [ ] Bounded retries with backoff; prevented stale workers from double-processing redelivered remote requests.
- [ ] Tested pre-/post-commit crashes and reconciled business keys after restart.
- [ ] Prepared runbooks for WAL pressure, lock contention, pool pending waits, queue lag, and slowest partitions.

## 19. Hands-on Exercises

### Exercise 1 — Calculate Write Rates Properly

A job passes 50,000 items to the writer, where 1,500 items hit `ON CONFLICT DO NOTHING` because they already exist. The job runs for 10 seconds. Calculate the **writer item rate** and the **unique new row rate**; explain why the two numbers differ and how to verify in `applied_payments`.

### Exercise 2 — Classify Flush Layers

Map `EntityManager.flush()`, `PreparedStatement.executeBatch()`, `FileChannel.force(true)`, PostgreSQL `COMMIT`, PostgreSQL checkpoint, and `ItemStream.update()` to their respective layers. For each, answer: "Is this sufficient to claim business results are durable and the job can restart accurately?"

### Exercise 3 — Build a Metered JDBC Writer

Using `PaymentRow` and `JdbcBatchItemWriter` from Section 4, wrap them in an `ItemWriter` decorator recording a timer as in Section 8. Intentionally throw a constraint violation from the JDBC writer for one row. Verify that the attempted counter includes the failing item and explain why the timer must not be called committed write latency.

### Exercise 4 — Measure WAL Delta on Staging

Snapshot `pg_stat_wal` before and after a 2-million-row job on PostgreSQL staging; compute deltas for `wal_bytes`, `wal_sync`, and `wal_sync_time`. Note whether other workloads shared the instance, whether timing collection was enabled, and why these numbers do not equal disk bytes written solely by this job.

### Exercise 5 — JDBC vs. JPA Flush

Build two workers writing the same record set: one using `JdbcBatchItemWriter`, one using JPA/Hibernate. Test Hibernate batch sizes 1, 20, and 50 with a fixed chunk size; measure SQL calls, writer-call p95, commit p95, heap/GC, and output correctness. Verify whether `IDENTITY` generation or cascades alter batching behavior.

### Exercise 6 — Choose Chunk Size and Concurrency

Run `chunk(50)`, `chunk(200)`, `chunk(500)`, and `chunk(1000)` with 1, 2, 4, and 8 workers against an immutable snapshot. Report wall-clock time, committed unique rows/s, WAL bytes, lock waits, Hikari pending counts, and rollbacks. Select a configuration **based on the throughput/latency knee and correctness**, not simply the highest raw rate.

### Exercise 7 — Crash Across Durability Boundaries

Let the business DB commit a chunk, then simulate a worker crash before metadata/ACK updates in a split-resource topology. Restart the same `JobInstance`. Use unique keys/idempotency to prevent duplicates, and prove why `writeCount` or in-JVM counters are not the source of truth for final output.

### Exercise 8 — File Flush and Publish

Write CSV reports across separate partitions, testing `forceSync` per filesystem capabilities; stop a worker mid-file. Design temporary file output, row-count/checksum verification, and final/versioned publishing so downstream consumers never read partial files.

### Exercise 9 — Diagnose WAL vs. Locks

Scaling a job from 4 to 16 workers triples `writer_call_p95`. In environment A, `pg_stat_activity` shows mostly WAL-related I/O waits; in environment B, sessions mostly wait on row locks for the same account ID. Propose two **distinct** tuning plans and explain why enlarging the pool or disabling `fsync` is not a universal fix.

**Self-Check Questions:** Is `writeCount` equal to newly committed rows? How does `EntityManager.flush()` differ from `COMMIT`? Why can dirty data pages be flushed after commit? Why is `pg_stat_wal.wal_bytes` not the bytes generated by a single worker alone? When does raising chunk size cut commit overhead yet raise lock cost? Why is a fast `write()` call insufficient proof of high job throughput? What should you do when commit fails with a connection error and you do not know whether the transaction committed?

## 20. Summary

**Write rate** should be understood as the rate of producing **valid, committed business outcomes** over a defined interval—not merely items handed to `ItemWriter` or JDBC call counts. **Flush cost** must be separated by layer: JDBC batch execution, JPA persistence-context flush, file buffer/fsync, PostgreSQL WAL sync, and data-page checkpoints. These layers overlap in time yet **differ in durability guarantees and transaction semantics**.

To safely raise throughput, **measure writer-call and commit/DB latencies separately**, tune chunk/JDBC/JPA batching, cap workers according to CPU/IO/WAL/lock/pool limits, apply backpressure when writers trail upstream, and maintain immutable input snapshots with idempotent writers for accurate restarts. A change is truly beneficial only when **committed business rate rises, resources stay within budget, and data remains accurate after retries and crashes**.
