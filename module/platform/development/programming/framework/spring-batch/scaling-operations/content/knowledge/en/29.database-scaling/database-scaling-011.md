# Measuring Database Throughput in Spring Batch: From Items/s to Commits/s and Scaling Limits

A Spring Batch job processing 5 million orders runs at 8,000 items/s. You double workers from 8 to 16; application CPU still has headroom, yet total runtime barely budges. Do you need more threads, larger chunks, a bigger connection pool, or SQL tuning?

You cannot answer using `StepExecution.getWriteCount()` or database request/s alone. On large data workloads, **database throughput** must be measured in **actual completed business work**, paired with latency, contention, transactions, rollbacks, and data correctness. The counts returned by a reader, received by a writer, executed as SQL statements, and newly committed as valid business records can differ sharply.

This lesson, **"Measuring Database Throughput,"** sits in the **Database scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module teaches how to scale Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing models while profiling bottlenecks, ensuring thread safety, managing retries/restarts, and matching architecture to physical resources.

**Lesson objectives:**

- Define **items/s, rows/s, statements/s, transactions/s, commits/s, and bytes/s** precisely.
- Separate `StepExecution` counters from database counters and **committed business outcomes**.
- Design reproducible benchmarks with baselines, warm-ups, observation windows, and frozen inputs.
- Use PostgreSQL `pg_stat_database`, `pg_stat_statements`, `pg_stat_activity`, `pg_locks`, and pool metrics like HikariCP to pinpoint bottlenecks.
- Instrument JDBC writers and chunk listeners with Micrometer without confusing **writer invocations** with **successful DB commits**.
- Evaluate chunk sizes, JDBC batching, concurrency, partitioning, connection pools, and `JobRepository` overhead.
- Verify retries/restarts, heterogeneous transactions, and idempotent writers using SQL reconciliation.
- Build dashboards, alerts, fault-injection matrices, and safe optimization workflows.

## 1. Never Say "Database Throughput" Without Stating the Unit

Depending on architecture, one chunk may:

1. Read 200 rows from a source database.
2. Filter 20 rows in `ItemProcessor`.
3. Hand 180 items to `ItemWriter`.
4. Execute one or more JDBC batch statements.
5. Hit unique constraints or `ON CONFLICT`.
6. Commit a transaction—or roll back and retry.
7. Update `JobRepository` in a potentially separate database.

This involves **multiple distinct throughputs**, not one single number.

| Metric | Unit | What it answers | Common misconception |
| --- | --- | --- | --- |
| **Input read throughput** | logical items/s | How many items does the reader emit? | Not raw DB rows/s if the query filters, joins, or aggregates |
| **Writer invocation throughput** | items passed to writer/s | How many items enter writer callbacks? | Includes attempts that later roll back |
| **DB statement throughput** | SQL statements/s | How many SQL commands does the DB execute? | One statement can touch 0, 1, or many rows |
| **DB transaction throughput (TPS)** | commits/s, rollbacks/s | How many transactions complete in the DB? | Includes other apps, metadata, and unrelated transactions |
| **Rows affected throughput** | rows inserted/updated/deleted/s | How many row operations did the DB run? | Updating the same row repeatedly ≠ distinct business IDs |
| **Business committed throughput** | successful business operations/s | How many valid orders produced accurate output? | Requires an explicit contract and independent reconciliation |
| **Storage / network throughput** | bytes/s, IOPS | How much infra bandwidth is consumed? | Does not directly measure valid business output |

**Make your primary KPI a committed business outcome**—such as *unique valid orders completed per second*—and use the other metrics to explain why that KPI rises or falls.

### An Upfront Example

```text
Input reader:                  20,000 items/s
Processor filter:              2,000 items/s
Writer receives:               18,000 items/s
DB SQL INSERT attempts:        18,000 rows/s
ON CONFLICT DO NOTHING:        6,000 duplicate rows/s already present
New committed business rows:   12,000 rows/s
```

These numbers are **hypothetical**. If a dashboard displays 18,000 write items/s while only 12,000 new rows/s commit, the system isn't necessarily broken: inspect **UPSERT/deduplication semantics** and what you intend to measure.

## 2. Three Measurement Layers Must Coexist

```mermaid
flowchart LR
    SRC[("Source DB\nDB read stats")] --> R["Spring Batch\nItemReader"]
    R --> P["ItemProcessor\nfilter/transform"]
    P --> W["ItemWriter\nattempts"]
    W --> T["Chunk transaction\ncommit/rollback"]
    T --> DEST[("Target DB\nrow/tx stats")]
    W --> MET["Writer latency\nmetrics"]
    T --> JR[("JobRepository\nStepExecution")]
    DEST --> CHECK["Business reconciliation\nunique keys / totals"]
    JR --> REPORT["Batch counts / health"]
    MET --> REPORT
    CHECK --> REPORT
```

Three layers:

- **Application layer:** `readCount`, `writeCount`, `commitCount`, chunk latency, worker concurrency.
- **Database layer:** query execution times, transactions, row operations, pool waits, locks, WAL/I/O.
- **Business outcome layer:** accurate/missing/duplicate records, monetary sums/checksums, external side effects.

A dashboard fit for **scaling decisions** requires all three. Application metrics alone hide DB saturation; database TPS alone hides which job drove the load; post-run business row counts alone hide when and where bottlenecks appeared.

## 3. Basic Formulas for Throughput

Over an observation window from \(t_0\) to \(t_1\):

\[
T=\frac{N(t_1)-N(t_0)}{t_1-t_0}
\]

Where \(N\) is the **cumulative counter** for the work unit measured, and time is in seconds.

For example, if 180,000 new business rows commit over 60 seconds:

\[
T_{\text{business}} = \frac{180\,000}{60}
                    = 3\,000\text{ rows/s}
\]

If during those same 60 seconds the database records 3,600 committed transactions:

\[
T_{\text{DB transactions}} = \frac{3\,600}{60}
                            = 60\text{ commits/s}
\]

**Never deduce "each transaction committed 50 rows"** when other applications, repository metadata, DDL, housekeeping, read-only transactions, or UPSERTs share the database. Only once you isolate the workload and examine statement/row metrics can you relate them.

### Which Clock Should You Use?

- Measure durations in Java with a **monotonic clock** such as `System.nanoTime()`.
- Use wall-clock timestamps to correlate logs and metrics over time, never as an exact elapsed-interval clock susceptible to NTP jumps.
- Sample database cumulative counters at **two snapshots** with matching timestamps.
- Never compute rates across a stats reset or DB restart without detecting the **reset epoch**.

### Aggregate vs. Per-Partition Throughput

Across \(P\) worker partitions processing **non-overlapping datasets**, total throughput approximates:

\[
T_{\text{total}} \approx \sum_{p=1}^{P} T_p
\]

Key condition: every \(T_p\) measures the **same unit over the same window**, without double-counting manager aggregates alongside workers or summing overlapping business keys.

## 4. Throughput Is Not Latency, Concurrency, or Backlog

- **Throughput:** work completed per second.
- **Latency:** time taken by one chunk, SQL statement, or transaction.
- **Concurrency:** simultaneously active workers, connections, or transactions.
- **Backlog:** queued chunks or records waiting to run.

Compare two configurations:

| Configuration | Worker concurrency | Committed rows/s | p95 DB commit latency | Queue wait |
| --- | ---: | ---: | ---: | ---: |
| A | 4 | 4,000 | 90 ms | 15 ms |
| B | 16 | 4,100 | 700 ms | 350 ms |

These figures are **illustrative**, not real benchmark data. Config B adds 12 workers for a 2.5% throughput bump while latency skyrockets—a classic sign of **database saturation or lock contention**.

### Little's Law

In steady state:

\[
L=\lambda W
\]

- \(L\): average logical operations inside the measured boundary.
- \(\lambda\): completion rate (operations/s).
- \(W\): average residence time inside the boundary.

If your target is 20 chunks/s with an average **admission → commit** time of 0.4 s, average in-flight work is roughly 8 chunks. Still, **Little's Law does not guarantee** that launching 8 workers achieves that throughput; DB pools, CPU, locks, and chunk skew impose other ceilings.

**Never plug p95 latency into Little's Law in place of the mean** and treat the result as exact. Track p95/p99 separately to assess tail latency and timeout risk.

## 5. Which Spring Batch Counters Do You Actually Have?

`StepExecution` exposes:

| API | What it measures | What it does NOT guarantee |
| --- | --- | --- |
| `getReadCount()` | Items recorded as read by Step lifecycle | Not physical SQL rows fetched |
| `getWriteCount()` | Items recorded as written per framework/contribution | Not newly committed DB rows |
| `getFilterCount()` | Items where `ItemProcessor` returned `null` | Not errors |
| `getReadSkipCount()` | Read-error skips | Not SQL retries |
| `getProcessSkipCount()` | Process-error skips | Not transient-error items |
| `getWriteSkipCount()` | Write-error skips | Not all DB statement failures |
| `getSkipCount()` | Total skips across phases | Not distinct business IDs across restarts |
| `getCommitCount()` | Chunk commits recorded by the Step | Not database-wide `xact_commit` |
| `getRollbackCount()` | Rollbacks recorded by the Step | Not `retryCount` or DB deadlocks |
| `getStatus()` | `StepExecution` status | `COMPLETED` does not prove data accuracy |

**Specifically:** `readCount` and `writeCount` diverge due to filters, skips, or custom processor/writer semantics. During retries or rollbacks, callbacks can execute multiple times; never treat an in-memory callback counter as committed DB rows.

### Is `StepExecution` a Real-Time Telemetry Source?

`StepExecution` holds useful metadata, yet updates persist on checkpoint boundaries. In-memory counts and `JobRepository` rows can lag slightly mid-chunk. For near-real-time throughput, use **Micrometer timers and counters** with well-defined semantics, then **reconcile against the repository and business outputs** post-run.

## 6. Defining Throughput Around a Business Contract

Suppose every valid input row `staging_orders(batch_id, id, amount)` must produce one `processed_orders(batch_id, order_id, normalized_amount)` row under an immutable `batch_id` snapshot.

**Contract:**

- Each valid `(batch_id, id)` yields exactly one `processed_orders` row.
- `(batch_id, order_id)` has a unique constraint.
- Processors may filter/skip per audited policy.
- No external writer mutates the same `batch_id`.
- Output values match the pinned rule version.

End-of-job KPI:

\[
T_{\text{unique committed}} =
\frac{\text{valid committed output keys}}
{\text{elapsed processing seconds}}
\]

If you must measure **newly committed values over an interval**, use counts or timestamps reflecting **actual commits**. A row's `created_at` default is often evaluated at transaction start rather than commit time, so use it only for coarse bucketing if transaction duration is negligible—never assume it represents exact commit order across all engines.

### When Using UPSERT

With `ON CONFLICT DO NOTHING`, a writer may receive 200 items yet insert zero new rows if they already exist. With `ON CONFLICT DO UPDATE`, repeated runs update existing rows; DB row-operation counters climb while unique record count stays flat. Measure separately:

- Item attempts passed to the writer.
- Rows inserted vs. updated vs. unchanged (if API/SQL exposes them).
- Unique business keys reaching valid final state.
- Transaction commits and retries.

## 7. Example Source and Target Schema for Benchmarking

PostgreSQL example:

```sql
CREATE TABLE staging_orders (
    batch_id varchar(80) NOT NULL,
    id bigint NOT NULL,
    amount numeric(18,2) NOT NULL,
    PRIMARY KEY (batch_id, id)
);

CREATE TABLE processed_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    normalized_amount numeric(18,2) NOT NULL,
    processor_version varchar(24) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- Primary key on staging_orders supports queries by batch_id, id.
-- Avoid creating extra indexes before checking execution plans.
```

When partitioning by ID, use non-overlapping **half-open** intervals such as `[1, 250001)`, `[250001, 500001)`:

```sql
SELECT id, amount
FROM staging_orders
WHERE batch_id = :batchId
  AND id >= :startId
  AND id < :endId
ORDER BY id;
```

**Never benchmark by dropping `ORDER BY` while claiming the reader remains restartable.** For JDBC paging, sort keys must be deterministic and unique over stable inputs; mutating inputs mid-scan breaks offset/key checkpoints.

### Why Test Data Must Resemble Production

- Skewed ID distributions → straggler partitions.
- Large row widths → higher I/O, serialization, and heap pressure.
- Low-selectivity indexes → heavy scans.
- Writer UPSERTs hitting existing keys → very different cost from fresh inserts.
- Constraints, triggers, foreign keys, and secondary indexes → real write overhead.
- Autovacuum, checkpoints, and WAL flushes → tail latency spikes.

A benchmark on 100,000 rows in a clean DB looks completely different from 100 million rows with multiple indexes and concurrent traffic.

## 8. Measuring Throughput from the Output DB: Baseline and Limits

For an isolated test run, the simplest check is:

```sql
-- Fetch output row count for the exact batch after the run finishes.
SELECT COUNT(*) AS committed_output_rows
FROM processed_orders
WHERE batch_id = :batchId;

-- Verify business total value.
SELECT SUM(normalized_amount) AS total_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

Capture counts before/after an interval or run, then divide the delta by elapsed seconds.

**Crucial caveats:**

1. `COUNT(*)` on huge tables is expensive; **never poll it every second** in production for live metrics.
2. When writers update existing rows, row counts stay flat despite heavy DB work.
3. If multiple jobs share `batchId`, the delta mixes their work.
4. Open uncommitted transactions are invisible to other sessions.
5. Reading from a replica introduces replication lag into the measurement.
6. When processors filter or skip rows, expected counts must exclude those keys.

**Best practice:** run count checks before/after benchmarks and at low-cost audit checkpoints; for live monitoring, use transaction-aligned counters, ledgers, or telemetry pipelines.

## 9. Measuring Committed Outcomes with an In-Transaction Ledger

When strict operation-level measurement is required, write a **business ledger** record inside the exact same transaction as the output write:

```sql
CREATE TABLE batch_commit_ledger (
    batch_id varchar(80) NOT NULL,
    operation_id varchar(160) NOT NULL,
    result_code varchar(20) NOT NULL,
    committed_at timestamp with time zone
        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_id, operation_id)
);
```

Logical flow inside **one DB transaction**:

```text
BEGIN
  write/validate processed_orders
  INSERT batch_commit_ledger(batchId, operationId, SUCCESS)
    ON CONFLICT DO NOTHING
COMMIT
```

When output and ledger share **the exact same DB transaction**, a `SUCCESS` ledger row audits committed work; pre-commit crashes roll back both. Across separate DBs or external APIs, use outboxes, deduplication, or compensating actions.

**Notes:**

- `operation_id` must be a **stable business operation key across retries/restarts**, not merely `JobExecutionId`.
- Ledger `CURRENT_TIMESTAMP` in PostgreSQL defaults to transaction start time, not exact commit time. To plot throughput **by commit second**, pick appropriate granularity or emit telemetry **post-commit**.
- Operations may be updated or compensated later; define precisely what `SUCCESS` represents.
- Ledgers add writes, index updates, and WAL; **measure overhead** before mandating them everywhere.
- Never store huge raw payloads, credentials, or serialized domain objects inside the ledger.

This is an audit/correctness tool, **not mandatory for every Spring Batch job**.

## 10. Benchmarks Must Isolate Source, Target, and `JobRepository` DBs

A single job can touch three datasources:

```mermaid
flowchart TB
    SB["Spring Batch job"] --> RD[("Source DB\nreader queries")]
    SB --> WD[("Target DB\nwriter DML")]
    SB --> JR[("JobRepository DB\nmetadata updates")]
    RD --> OBS["Reads/sec, query latency, I/O"]
    WD --> OBS2["Rows/tx/sec, WAL, lock waits"]
    JR --> OBS3["Metadata commits/locks/latency"]
```

Sometimes all three share **one database cluster**; other times they span distinct clusters or technologies. Measurements must match your **actual resource topology**:

- When source, target, and `JobRepository` share a cluster, PostgreSQL `pg_stat_database.xact_commit` blends **business DML and metadata transactions**.
- When the source is an API or object store, `readCount` does not represent DB read throughput.
- When the target is Kafka or HTTP, "target DB write throughput" doesn't exist—measure sink-specific metrics.
- When reading from a lagging replica, reader throughput may look high while reading stale data.
- When multiple batch jobs share pools, DB-wide numbers reflect **all combined workloads**.

Document a resource inventory before benchmarking: DB endpoints, schemas, datasource pools, cluster sizing, worker/thread counts, chunk sizes, partition plans, and transaction boundaries.

## 11. PostgreSQL: Measuring Database-Wide TPS and Row Operations

In PostgreSQL, `pg_stat_database` tracks cumulative per-database counters:

```sql
SELECT
    clock_timestamp() AS observed_at,
    datname,
    xact_commit,
    xact_rollback,
    tup_returned,
    tup_fetched,
    tup_inserted,
    tup_updated,
    tup_deleted,
    blks_read,
    blks_hit,
    temp_bytes,
    deadlocks
FROM pg_stat_database
WHERE datname = current_database();
```

Sample at \(t_0\), wait a clean interval, and sample at \(t_1\) in a **fresh transaction/snapshot**, then compute:

```text
commit_tps        = delta(xact_commit)    / elapsed_seconds
rollback_tps      = delta(xact_rollback)  / elapsed_seconds
insert_rows_per_s = delta(tup_inserted)   / elapsed_seconds
update_rows_per_s = delta(tup_updated)    / elapsed_seconds
delete_rows_per_s = delta(tup_deleted)    / elapsed_seconds
deadlocks_per_s   = delta(deadlocks)      / elapsed_seconds
```

### Interpreting Correctly

- `xact_commit` includes transactions from **all applications** sharing that database.
- `tup_inserted`, `tup_updated`, and `tup_deleted` are **tuple-operation counters**, not unique batch-committed business rows; other activity and rolled-back work affect them.
- `tup_returned` and `tup_fetched` do not equal "rows returned by Spring Batch `ItemReader`."
- `blks_hit` and `blks_read` reflect buffer cache hits vs. OS/disk reads; never convert `blks_read` linearly into physical disk bytes across OS page caches.
- Counters reset on admin resets, crashes, or restarts; detect negative deltas as reset epochs rather than emitting negative rates.
- Stats views can cache snapshots inside a repeating transaction; sample from **fresh sessions/transactions** or clear stat snapshots as required.

**Never reset production statistics** just to benchmark one job. `pg_stat_reset()` disrupts shared observability; compute deltas from existing metrics instead.

## 12. PostgreSQL: Finding Which SQL Consumes Time

Where `pg_stat_statements` is enabled with read privileges:

```sql
SELECT
    queryid,
    calls,
    rows,
    total_exec_time,
    mean_exec_time,
    shared_blks_hit,
    shared_blks_read,
    query
FROM pg_stat_statements
WHERE query ILIKE '%processed_orders%'
ORDER BY total_exec_time DESC
LIMIT 20;
```

This is an **investigative example**; availability and privileges vary. Query texts are normalized, so literal search patterns may miss depending on normalization.

`pg_stat_statements` highlights:

- Most frequently called SQL (`calls`).
- Cumulative execution time (`total_exec_time`).
- Mean latency (`mean_exec_time`).
- Statement-level rows processed (`rows`).
- Per-statement buffer hits/reads.

### Limitations to Keep in Mind

- `calls` does not necessarily equal business items; JDBC batching interacts with drivers/servers differently from 1 item = 1 statement.
- `rows` counts SQL-level rows, not unique batch business outputs.
- Multiple jobs may share identical normalized SQL; `queryid` does not tag `JobExecutionId`.
- A query can top `total_exec_time` simply via huge `calls` with low mean latency; inspect **both `calls` and mean/p95**.
- `pg_stat_statements` columns and behavior vary by PostgreSQL/extension version and tracking settings; verify environment specifics.

To inspect index usage, run `EXPLAIN (ANALYZE, BUFFERS)` on **representative queries in a safe environment**. `ANALYZE` actually executes the statement; **never run DML with side effects blindly in production**.

## 13. PostgreSQL: Investigating Lock Waits and Blocked Sessions

`pg_stat_activity` shows live session states and wait events:

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state,
         wait_event_type, wait_event
ORDER BY sessions DESC;
```

**Why this helps:**

- Many sessions with `wait_event_type = 'Lock'` → contention or long-held transactions.
- Many active sessions waiting on I/O → likely I/O-bound; correlate `wait_event` with disk stats.
- Many `idle in transaction` sessions → code holding transactions/connections open unnecessarily.
- 40 active sessions on 8 DB CPU cores is not automatically broken; inspect throughput and latency before cutting connections.

### Setting `application_name`

PostgreSQL JDBC supports `ApplicationName` / `application_name` to distinguish pools and services in `pg_stat_activity`. Use a **stable service/job-type name**; never embed `JobExecutionId` or credentials in connection URLs.

**Caveat:** `application_name` is client-supplied metadata—not a security boundary—and does not create per-job counters in `pg_stat_database`. It locates sessions and waits, **not per-`JobExecution` row throughput**.

### Lock Views

`pg_locks` and `pg_stat_activity` pinpoint blockers/waiters, though joining them accurately depends on PostgreSQL version and permissions; avoid jumping to conclusions from a single snapshot. Track **lock-wait trends**, transaction durations, and deadlock rates as concurrency climbs.

## 14. PostgreSQL: Monitoring WAL, Disk, and DB Resources

High throughput can hit ceilings in:

- CPU from SQL, JSON, type conversions, or index maintenance.
- Disk read/write IOPS or bandwidth.
- WAL generation, flushing, and replication.
- Shared buffer cache and checkpoint pressure.
- Lock waits and row conflicts.
- Temp files from sort/hash spills.
- Autovacuum and dead tuple cleanup after updates/upserts.

Key telemetry sources:

| Source | Data provided | Caveat |
| --- | --- | --- |
| `pg_stat_database` | Commits, rollbacks, row ops, cache hits/reads, temp bytes | Database-wide, not per-job |
| `pg_stat_statements` | Query calls, times, rows, buffers | Requires extension and query grouping |
| `pg_stat_activity` | Active sessions and wait events | Point-in-time snapshot; sample periodically |
| `pg_locks` | Current lock state | Does not directly quantify business impact |
| `pg_stat_wal` (supported versions) | Cluster-wide WAL counters | Not isolated to one job |
| `pg_stat_io` (supported PostgreSQL versions) | I/O by backend, object, context | Verify version and column definitions |
| OS / cloud monitoring | CPU, disk latency, network, IOPS | Shared across co-located workloads |

Never assume a single `pg_stat_io` query runs identically across every PostgreSQL release. Check **DB version and permissions** before building collectors.

## 15. Connection Pools: Throughput Often Plateaus Before CPU Saturates

HikariCP (default in Spring Boot) exposes metrics such as:

- `hikaricp.connections.active`: borrowed connections.
- `hikaricp.connections.idle`: available idle connections.
- `hikaricp.connections.pending`: threads awaiting a connection.
- `hikaricp.connections.max`: pool ceiling.
- Connection acquisition timers when instrumentation is active.

**Exact metric/tag names** depend on Micrometer binders, Spring Boot versions, and registries. Inspect `/actuator/prometheus` before authoring alerts.

### Diagnostic Example

```text
Worker threads:         32
Target DataSource pool:  8 connections
Pool active:             8
Pool pending:           24
DB CPU utilization:     45%
Committed rows/s:       did not rise when going 16 -> 32 workers
```

This illustrative profile suggests **the pool is capping concurrency**, yet **blindly raising the pool to 32 is not automatically right**: DB locks, I/O, backend memory, and other apps share the DB. Adjust methodically while watching throughput and DB telemetry.

### Never Size Pools Mechanically by Worker Count

Four Spring Batch pods each configured with 32 connections create 128 potential connections, plus application traffic and `JobRepository` pools. A modest DB can saturate or waste RAM on backend processes. **Connection budgeting is cluster-wide**, not per-JVM.

## 16. Evaluating JDBC Batching and Chunk Size

Chunk size and JDBC batch size are related yet **not strictly identical**:

- `chunk(200)`: Spring Batch accumulates up to ~200 items per chunk transaction lifecycle.
- `JdbcBatchItemWriter`: executes JDBC batches when invoked, governed by driver and DB behavior.
- PostgreSQL JDBC offers batch optimizations (like `reWriteBatchedInserts` in certain configurations), yet actual gains depend on SQL, prepared statements, and driver versions—**verify via real traffic and SQL stats**.
- Databases process JDBC batches differently depending on constraints, `RETURNING`, `UPSERT`, and triggers.

### Why Batching Usually Helps

Batching multiple rows cuts network round trips and per-statement protocol overhead. Yet oversized chunks hold locks longer, spike WAL, consume heap, and inflate replay cost on failures.

| Chunk size | Potential benefit | Risk |
| --- | --- | --- |
| 1–20 | Tiny transactions, narrow failure isolation | High round-trip and commit overhead |
| 100–500 | Common balanced starting range for testing | Requires adequate memory and DB pool |
| 1,000–5,000 | Lowers overhead for smooth inserts | Long transactions, lock/GC/rollback cost |
| Very large | Minimal commits, heavy batching | One failure rolls back huge work; slow restarts |

These ranges are **candidates for test matrices**, not universal Spring Batch defaults.

## 17. Example `JdbcBatchItemWriter` with a Unique Business Key

Suppose a writer performs idempotent upserts keyed by `(batch_id, order_id)`. Java 17+, Spring Batch 5.x:

```java
import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

public record NormalizedOrder(
        String batchId,
        long orderId,
        BigDecimal normalizedAmount,
        String processorVersion) {}

@Bean
public JdbcBatchItemWriter<NormalizedOrder> normalizedOrderWriter(
        DataSource targetDataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
        .dataSource(targetDataSource)
        .sql("""
            INSERT INTO processed_orders (
                batch_id, order_id, normalized_amount, processor_version
            )
            VALUES (
                :batchId, :orderId, :normalizedAmount, :processorVersion
            )
            ON CONFLICT (batch_id, order_id)
            DO UPDATE SET
                normalized_amount = EXCLUDED.normalized_amount,
                processor_version = EXCLUDED.processor_version
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("batchId", item.batchId())
                .addValue("orderId", item.orderId())
                .addValue("normalizedAmount", item.normalizedAmount())
                .addValue("processorVersion", item.processorVersion()))
        .assertUpdates(false)
        .build();
}
```

**These snippets belong inside a Spring `@Configuration` class; `NormalizedOrder` must live in its own valid source file/class.** Using an explicit `ItemSqlParameterSourceProvider` with records avoids relying on JavaBean getter conventions.

### How to Read Throughput from This Example

- `writeCount` reflects items passed through the writer/contribution.
- The database executes either an **`INSERT`** or an **`UPDATE`** depending on key conflicts.
- Re-running identical data still updates rows; unique target row count stays flat while WAL, locks, and CPU climb.
- A failure mid-transaction rolls back and triggers retries.
- Never use `COUNT(processed_orders)` deltas to measure total **DB work** under UPSERTs.

**Idempotency:** this upsert pattern works for *current-state* projections where identical operations/versions yield identical values without external side effects. For append-only ledgers or events, use operation-ID deduplication with proper transactions/outboxes.

## 18. Measuring Writer Latency with Micrometer—and Naming It Honestly

An `ItemWriter` wrapper measures **writer invocation duration**, not chunk DB commit time:

```java
import java.util.Objects;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class MeasuredItemWriter<T> implements ItemWriter<T> {
    private final ItemWriter<T> delegate;
    private final MeterRegistry registry;
    private final Timer callLatency;
    private final Counter itemsAttempted;

    public MeasuredItemWriter(
            ItemWriter<T> delegate,
            MeterRegistry registry,
            String logicalStepName) {

        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);

        this.callLatency = Timer.builder("batch.db.writer.call")
                .description("ItemWriter invocation time, not commit time")
                .tag("step", logicalStepName)
                .register(registry);

        this.itemsAttempted =
                Counter.builder("batch.db.writer.item.attempt")
                    .tag("step", logicalStepName)
                    .register(registry);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        itemsAttempted.increment(chunk.size());
        Timer.Sample sample = Timer.start(registry);
        try {
            delegate.write(chunk);
        } finally {
            sample.stop(callLatency);
        }
    }
}
```

**Mandatory semantics to document:**

- `itemsAttempted` counts **items passed to each invocation**; retries/recoveries count the same business item multiple times.
- `callLatency` times the writer callback entry-to-exit, **excluding transaction commit time afterward**.
- An invocation may throw and roll back; the counter incremented even though zero output committed.
- If the delegate implements `ItemStream` or `StepListener`, register the delegate explicitly via `.stream(delegate)` / listener registration—wrapping it as `ItemWriter` hides extra interfaces from Spring Batch auto-detection.
- In multi-threaded steps, **the delegate must remain thread-safe**; Micrometer does not make stateful writers thread-safe.
- Keep tags low-cardinality; never tag item IDs, raw SQL, or tokens.

### Wiring the Wrapper into a Step

```java
@Bean
public Step writeOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager targetTxManager,
        ItemReader<NormalizedOrder> reader,
        JdbcBatchItemWriter<NormalizedOrder> jdbcWriter,
        MeterRegistry meterRegistry) {

    var measured = new MeasuredItemWriter<>(
            jdbcWriter, meterRegistry, "writeOrdersStep");

    return new StepBuilder("writeOrdersStep", jobRepository)
            .<NormalizedOrder, NormalizedOrder>chunk(
                    200, targetTxManager)
            .reader(reader)
            .writer(measured)
            .build();
}
```

Register `ItemReader` as an `ItemStream` if needed, and match Step builder APIs to your Spring Batch version. This minimal snippet highlights writer metrics rather than a full ingestion pipeline.

## 19. Measuring Successful Chunk Completions with `ChunkListener`

To measure **chunks completing at the Spring Batch Step layer** rather than writer calls, use `ChunkListener.afterChunk`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.batch.core.ChunkListener;

public final class ChunkCompletionReporter
        implements ChunkListener {

    private final Counter successfulChunks;

    public ChunkCompletionReporter(
            MeterRegistry registry, String logicalStepName) {
        this.successfulChunks =
                Counter.builder("batch.chunk.completed")
                    .description("Observed afterChunk callbacks")
                    .tag("step", logicalStepName)
                    .tag("result", "success")
                    .register(registry);
    }

    @Override
    public void afterChunk(ChunkContext context) {
        successfulChunks.increment();
    }
}
```

Attach via `.listener(chunkCompletionReporter)` on the Step builder.

### What This Metric Is—and Is Not

- `afterChunk` fires after a successful chunk transaction in the standard chunk lifecycle, serving as **observed successful chunk events**.
- It is not an authoritative database counter and does not guarantee exact job-specific **committed rows**.
- If the JVM crashes post-DB commit before callback/metric export, the counter under-reports DB commits.
- When `JobRepository` and the writer use separate DBs, the callback does not imply a **cross-resource atomic transaction**.
- Across retries/restarts of multiple executions, avoid double-counting when aggregating per `JobInstance`.
- `afterChunkError` helps observe failed chunks, though do not assume every callback equals one DB rollback without checking the transaction path.

**Never multiply `afterChunk × chunkSize` and call it exact committed rows.** Trailing chunks can be short, processors filter/skip, and writers UPSERT.

## 20. Measuring Transaction Commit Latency More Accurately

Writer callbacks are only one slice of a chunk transaction. To measure **chunk start through post-commit**, instrument lifecycle boundaries such as `ChunkListener.beforeChunk` and `afterChunk` correlated per thread/chunk.

In multi-threaded steps, watch out:

- Listeners execute concurrently; **never store a singleton `long startNanos` field**.
- `ThreadLocal` works only when `beforeChunk`/`afterChunk` execute on the same thread per your contract—clean up on both success and error paths and verify against your framework version.
- Never stash per-chunk timers in `ExecutionContext`—that is persisted metadata, not a thread timer cache.
- Executor queue wait **is excluded** if the timer starts in `beforeChunk`; for end-to-end latency, start timing at admission.
- Commit errors can occur after writer callbacks; tag `result=success` vs. `result=error`.

### Conceptual Pattern

```text
on beforeChunk:
    start monotonic timer for chunk execution context

on afterChunk:
    record elapsed duration with result=success
    cleanup local timer state

on afterChunkError:
    record elapsed duration with result=error
    cleanup local timer state

Definition: chunk execution latency per listener lifecycle;
do not treat as independent of every database commit/ack.
```

**Do not duplicate instrumentation everywhere** if JDBC tracing/metrics already capture transactions accurately; redundant wrappers add overhead and unit confusion.

## 21. Inspecting `StepExecution` via `JobExplorer` Post-Run

`JobExplorer` reads persisted counts from the repository for post-run reporting:

```java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class StepThroughputInspector {
    private final JobExplorer explorer;

    public StepThroughputInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void inspect(long jobExecutionId) {
        JobExecution job = explorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException(
                    "JobExecution not found");
        }

        for (StepExecution step : job.getStepExecutions()) {
            System.out.printf(
                "step=%s id=%d status=%s read=%d write=%d "
                + "commit=%d rollback=%d skip=%d%n",
                step.getStepName(),
                step.getId(),
                step.getStatus(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getCommitCount(),
                step.getRollbackCount(),
                step.getSkipCount());
        }
    }
}
```

This is a **metadata report**—it does not compute elapsed runtime or exact DB throughput. When calculating elapsed times from `startTime`/`endTime`, separate active step execution, queue waits, pauses/restarts, and overall job runtime.

### Why Distinguish `JobInstance` from `JobExecution`?

Restarting a `JobInstance` creates a **new `JobExecution`**. If each execution reports `writeCount = 1000`, summing them to 2000 does not prove 2000 **unique committed business records**—items may have replayed across rollbacks/restarts.

Reports belong at three tiers:

1. **`StepExecution`-level:** framework counters and outcome per execution attempt.
2. **`JobInstance`-level:** full restart history without blindly summing raw counters.
3. **Business batch-level:** unique committed keys vs. expected outputs for `batchId`/snapshot.

## 22. Distinguishing Database TPS from Spring Batch Commit Count

Example:

```text
Chunk size = 200 items
Step reports commitCount = 100
PostgreSQL pg_stat_database xact_commit delta = 650
```

You cannot conclude "Spring Batch committed 650 chunks." One chunk touches:

- One writer transaction.
- `JobRepository` metadata transactions (same or separate resource).
- Other read/coordination transactions.
- Health checks and co-located services sharing the DB.

Conversely, if PostgreSQL `xact_commit` grows slower than chunk events, you may be querying **the wrong DB**, facing misaligned windows, metric scrape lag, or split resources.

**Keep measurement goals crisp:**

- `StepExecution.commitCount`: tracks chunk execution lifecycle.
- `pg_stat_database.xact_commit/s`: tracks **database-wide transaction load**.
- Ledger / business outcomes: tracks **actual committed business value**.
- Query / connection metrics: diagnoses bottlenecks.

## 23. Benchmark-Driven Tuning: Change One Variable at a Time

Benchmarks involve many variables:

- `chunkSize`.
- Worker threads / partition count.
- Executor queue capacity and in-flight window.
- JDBC batch/driver options.
- Pool `maximumPoolSize`.
- Reader `pageSize` / `fetchSize`.
- Query indexes, sort order, predicates.
- Target unique constraints / UPSERT strategy.
- DB hardware/IOPS and co-located workloads.
- `JobRepository` DB placement and transaction settings.

**If you increase threads, double chunk size, and add an index simultaneously, you cannot tell which change drove the result.**

Suggested test matrix:

| Run | `chunkSize` | Worker concurrency | Pool cap | Focus |
| --- | ---: | ---: | ---: | --- |
| A | 100 | 1 | 4 | Sequential baseline |
| B | 100 | 4 | 8 | Concurrency effect |
| C | 100 | 8 | 12 | Locate knee of saturation |
| D | 200 | 8 | 12 | Chunk-size impact |
| E | 500 | 8 | 12 | Throughput vs. transaction latency |
| F | 200 | 16 | 20 | Verify whether further scaling helps |

**These numbers are an illustrative test plan**, not production recommendations. On shared DBs, budget total pool capacity across all apps; setting pool cap 20 per pod is not automatically safe.

### Separating Warm-Up and Steady State

- Exclude Spring container startup, `JobRepository` initialization, and partition planning.
- JIT compilation, pools, DB buffer caches, and prepared statements behave differently post-warm-up.
- If a job is too short to reach steady state, report **end-to-end throughput** instead of inventing a steady state.
- Repeat runs on equivalent snapshots, cleaning outputs beforehand so subsequent runs don't turn into 100% UPSERT updates.
- Track p50/p95/p99 and error/retry rates to spot "high throughput" caused by skipped or dropped data.

## 24. Finding the Saturation Knee as Workers Scale

```mermaid
flowchart TD
    W["Increase worker concurrency"] --> T{"Does committed rows/s rise?"}
    T -- "Yes" --> L{"Are p95/p99 latency, lock waits,\nand pool pending healthy?"}
    L -- "Yes" --> TRY["Can benchmark next tier"]
    L -- "No" --> KNEE["Near limit; throttle or fix bottleneck"]
    T -- "No" --> M["Measure CPU/I/O/locks/pool/SQL/JobRepository"]
    M --> F["Fix bottleneck before adding workers"]
```

### Throughput Scaling Efficiency

Let \(T_1\) be 1-worker throughput and \(T_n\) be n-worker throughput:

\[
E(n)=\frac{T_n}{nT_1}
\]

Example:

```text
T1 = 1,000 committed rows/s
T4 = 3,200 rows/s -> E(4) = 0.80
T8 = 4,000 rows/s -> E(8) = 0.50
T16= 4,200 rows/s -> E(16)= 0.2625
```

These are hypothetical numbers. When doubling from 8 to 16 adds only 200 rows/s, investigate **DB contention** or other bottlenecks instead of spinning up more workers.

**Nuance:** low scaling efficiency does not automatically indict the database. Readers, brokers, serialization, processor CPU, or skewed partitions can bottleneck first. Compare telemetry across every stage.

## 25. Measuring Per-Partition Data Skew

In partitioning, overall throughput can plummet due to **one slow partition**:

```text
Partition A: 200,000 rows, 45 s
Partition B: 200,000 rows, 48 s
Partition C: 200,000 rows, 47 s
Partition D: 200,000 rows, 180 s  <-- straggler
```

Other workers finish early while the manager waits on D. Adding workers **cannot speed up D** if D carries heavier rows, worse SQL plans, or unique locks.

### Per-Partition Measurements

- Logical input rows per partition.
- Processing duration and committed rows/s.
- Reader SQL latency, fetch size, and cache hits.
- Writer batches/s and transaction latency.
- Lock waits and DB pool waits.
- Retry, rollback, and skip counts.
- Data range, `snapshotId`, and partition plan version.

To pinpoint slow partitions, use **structured logs and `StepExecution` metadata** keyed by `stepExecutionId`/`partitionName`. In Micrometer, avoid unbounded time-series cardinality across thousands of partition IDs.

### Keep Mappings Stable Across Restarts

Never change `bucketCount`, ranges, or hash functions mid-instance to fix skew once any `StepExecution` has `COMPLETED`. Restarts must resume **the exact same logical slice**; apply improved plans only on a new `JobInstance` or via audited migrations/reconciliation.

## 26. Parallel Steps and Database Contention

Two steps running in parallel can collide on shared resources:

- `loadCustomersStep` and `loadOrdersStep` write to the same table or indexes.
- One step reads a replica while another writes heavily to primary, spiking replication lag.
- Concurrent steps hammer `JobRepository`, creating metadata contention.
- One step reads a table continuously mutated by another step, breaking snapshot assumptions.
- Parallel steps multiply total JDBC connections; per-step pool caps don't protect the JVM/cluster cap.

**Measure both total throughput and per-step throughput** to avoid local optimization traps. Boosting one step from 4,000 to 7,000 rows/s while starving another from 5,000 down to 1,000 rows/s lowers net progress.

## 27. Multi-Threaded Steps: Thread Safety and Checkpoints Outrank Raw Rows/s

Adding a `TaskExecutor` to a chunk step increases concurrent writes, yet Spring Batch **does not make stateful `ItemReader`s thread-safe automatically**. `@StepScope` scopes per `StepExecution`, not per thread.

```text
Chunk A reads IDs 1..100 and is still processing.
Chunk B reads IDs 101..200 and commits first.
Reader persists checkpoint past ID 200.
Chunk A rolls back, then JVM crashes.
Restart from 201 may permanently miss IDs 1..100.
```

Boosting DB throughput at the cost of **losing records on restart** is a failed optimization.

Safe design practices:

- Verify readers satisfy thread-safety contracts.
- Never rely on a single sequential pointer checkpoint when commit order can invert.
- Where strong restartability is needed, partition by snapshot/range so each worker `StepExecution` owns its reader and context.
- Make writers idempotent by unique business key.
- Test killing the JVM after **out-of-order commits** and reconcile full outputs.

**Always pair throughput benchmarks with fault-injection tests** whenever changing concurrency models.

## 28. Remote Partitioning and Database Throughput

In remote partitioning, separate worker JVMs execute worker `StepExecution`s, hitting source/target DBs concurrently.

Measure at least:

- Per-worker-JVM throughput and total committed business throughput.
- Partition skew across logical slices.
- **Combined DB connections across all workers**, not just one process.
- `JobRepository` metadata writes and `StepExecutionContext` overhead.
- Broker dispatch queues/lag if applicable.
- Retries and restarts of failed workers.

**Cluster-wide ceilings** matter far more than per-pod configs: 6 pods × 12 JDBC connections = 72 potential slots, alongside other apps sharing the DB. Measure actual peak connections.

Where remote workers run under distinct DB roles, separate resource metrics cleanly without embedding credentials in contexts or logs.

## 29. Remote Chunking: Manager Throughput Differs from Worker DB Throughput

In remote chunking, the **manager reads and dispatches `ChunkRequest`s**, while workers process/write and return `ChunkResponse`s.

```mermaid
flowchart LR
    M["Manager ItemReader\nrequest send rate"] --> Q[("Request broker")]
    Q --> W["Worker processor/writer\nSQL write rate"]
    W --> DB[("Target DB\ncommit rate")]
    W --> R[("Reply broker")]
    R --> M
    M --> JR[("JobRepository\nmanager checkpoint")]
```

Several distinct rates can diverge:

- **Request publish rate** at manager.
- **Request receive/execute rate** at workers.
- **DB transaction / rows affected rate** at target.
- **Reply accepted / completion rate** at manager.
- **Unique committed business rows/s** at target.

If a worker commits to DB before a reply is lost, the manager times out and retries. High publish throughput may merely reflect **retried request attempts** rather than new committed business rows. Enforce message correlation IDs, bounded in-flight windows, idempotent writers, and reconciliation.

**Never multiply messages consumed/s × `chunkSize` and claim it equals rows/s.** Trailing chunks, filters/skips, retries, and duplicate deliveries all skew that estimate.

## 30. Retries, Rollbacks, and Uncertain Commits

### Retries Increase DB Work Without Increasing Committed Output

Suppose a logical chunk holds 200 items:

```text
Attempt 1: SQL runs, transaction rolls back from deadlock.
Attempt 2: SQL reruns, transaction commits.
New business rows committed: 200
DB attempts processed: possibly ~400 row operations on writer path
Spring Batch write callbacks: may rerun due to retry/recovery
```

In this simplified illustration, exact DB row stats, JDBC batching, and Step counts depend on implementation—yet **attempt-layer throughput always differs from committed-outcome throughput**.

### Failure Windows Across Separate Resources

When `JobRepository` sits in DB-A and the writer targets DB-B:

```text
T1: DB-B commits output successfully.
T2: DB-A has not yet persisted checkpoint.
T3: Worker/JVM crashes.
T4: Restarts from old checkpoint.
T5: Writer reprocesses part of already-written output.
```

Local JDBC transactions do not atomically commit across two separate DBs. Accurate output measurement requires **unique business keys and side-effect auditing**, not Step commit counts. Upserts/dedup keep final data accurate while replays still consume DB throughput.

### When Skips or Filters Exist

A `COMPLETED` Step with `skipCount > 0` may be valid under business policy, yet **committed rows/s** will trail **input items/s**. If skip rates spike after a release, never dismiss it as "a slow DB"—investigate data quality and policy rules.

## 31. Pinpointing Bottlenecks via Time Breakdown

A chunk spends time across seven stages:

1. **Reader SQL:** connection acquisition, query execution, fetch.
2. **Processor:** CPU, memory, external calls.
3. **Writer SQL:** statement execution and JDBC batching.
4. **Commit:** WAL flush, locks, transaction completion.
5. **`JobRepository`:** `StepExecution`/context updates.
6. **Queue / admission:** waiting for executor slots, brokers, or consumers.
7. **Retry / recovery:** re-executing failed work.

```mermaid
flowchart TB
    ALL["Chunk end-to-end latency"] --> RD["Reader acquire + query + fetch"]
    ALL --> PR["Processor CPU / external I/O"]
    ALL --> WR["Writer JDBC calls"]
    ALL --> CM["Commit / DB WAL / locks"]
    ALL --> JR["JobRepository metadata"]
    ALL --> QUE["Queue / admission wait"]
    ALL --> RET["Retry / rollback overhead"]
```

Never sum individual p95 histograms and call it total p95; stages can overlap and percentiles **do not add linearly**. Use correlated traces/monotonic timers per scope and measure end-to-end latency directly.

### Common Diagnostic Patterns

| Symptom | Likely cause | Check next |
| --- | --- | --- |
| High writer latency, high DB lock waits | Contention / long transactions | Lock blockers, SQL/indexes, chunk size |
| High pool `pending`, low DB CPU | Pool cap, leak, or external waits | Hikari active/pending, transaction durations |
| High DB CPU, high `total_exec_time` | SQL / index / CPU-bound queries | `pg_stat_statements`, `EXPLAIN` |
| High WAL/disk latency as chunk grows | Write amplification / checkpoint pressure | WAL/I/O metrics, secondary index count |
| High commit count, tiny rows/tx | Chunks too small / commit overhead | Benchmark larger chunk sizes |
| Low read rate, idle writer | Reader / query / source bottleneck | Source SQL plan, I/O, snapshot |
| High worker CPU, idle DB | CPU-bound processor | CPU profiling, allocations/GC |
| High manager queue lag | Backpressure / consumer cap | In-flight window, broker telemetry |
| Slow `JobRepository` DB | Metadata contention | Repository update latency, row locks |
| Rising retries/rollbacks | Over-concurrency / DB deadlocks | DB locks, pools, retry policy |

## 32. Observability: Designing Metrics with Unambiguous Units

Custom metric names (not guaranteed built-ins in Spring Batch):

| Metric | Type | Unit / semantics |
| --- | --- | --- |
| `batch_db_writer_call_seconds` | Timer / histogram | Duration per writer callback |
| `batch_db_writer_item_attempt_total` | Counter | Items passed into writer invocations |
| `batch_chunk_completed_total` | Counter | Observed successful `afterChunk` callbacks |
| `batch_chunk_failed_event_total` | Counter | Observed failed chunk callbacks |
| `batch_business_committed_total` | Counter or durable ledger | Successful business ops requiring clear dedup semantics |
| `batch_db_query_seconds` | Timer | Query latency where instrumented |
| `batch_db_commit_seconds` | Timer | Commit latency at measured boundary |
| `batch_db_pool_pending` | Gauge | Connection acquisition waiters |
| `batch_chunk_inflight` | Gauge | Admitted in-flight chunks |
| `batch_db_retry_attempt_total` | Counter | Actual extra retry attempts, not raw exceptions |
| `batch_db_rollback_total` | Counter | Rollbacks by verified event/source |
| `batch_reconciliation_missing_total` | Gauge / counter per batch | Missing business keys |

**Never increment `batch_business_committed_total` inside `afterWrite` and claim exactly-once.** Callbacks can run pre-commit, and metric counters don't share transactions with databases. For mandatory audit counts, query a ledger or idempotent target DB.

### Avoid High-Cardinality Tags

Tag `job_name`, `logical_step`, `db_role=source/target/repository`, `result`, and bounded `worker_pool`. Never attach `JobExecutionId`, `StepExecutionId`, `orderId`, `chunkSequence`, raw SQL literals, or credentials as time-series labels.

Keep granular IDs in structured logs/traces with retention and ACLs. Never log full payloads, `ExecutionContext` dumps, or JDBC URLs containing passwords.

## 33. Sample PromQL for Throughput and Saturation

Assuming custom metrics and exporters are configured:

```promql
# Item writer attempts/s, not committed rows/s.
sum by (step) (
  rate(batch_db_writer_item_attempt_total[5m])
)
```

```promql
# Successful chunk callback events/s.
sum by (step) (
  rate(batch_chunk_completed_total[5m])
)
```

```promql
# p95 writer invocation latency when histograms are enabled.
histogram_quantile(
  0.95,
  sum by (le, step) (
    rate(batch_db_writer_call_seconds_bucket[5m])
  )
)
```

```promql
# Hikari pool pending threads; exact metric name depends on exporter mapping.
max by (pool) (
  hikaricp_connections_pending
)
```

**Read queries carefully:** Micrometer dot-separated names and timers convert units/suffixes when exported to Prometheus. `_bucket` series exist only when histograms are enabled, and tag names (`step`, `pool`) depend on registry configuration. Inspect `/actuator/prometheus` before assuming data is missing.

### Database-Wide Committed Transactions/s

With a PostgreSQL exporter, `rate()` on `xact_commit` gives cluster-level commit rate per database—**never label it as one Spring Batch job's exclusive throughput** on a shared database.

## 34. End-to-End Benchmarks Must Guarantee Reproducibility

Minimum metadata to capture per benchmark run:

```text
Job name:             importOrders
Business batchId:     B2026-11
Input snapshot:       orders-2026-11-v3 (immutable)
Spring Batch version: pinned 5.x in test environment
JDK/driver:           pinned version for this test
Source DB:            PostgreSQL cluster A
Target DB:            PostgreSQL cluster B
JobRepository:        PostgreSQL cluster C
Chunk size:           200
Worker concurrency:   8
Partition plan:       range-v1 / 8 partitions
Connection pool:      source=8, target=12, repository=4
Observed duration:    steady 300 seconds
Commit throughput:    measured via target DB + ledger
Input/read throughput: measured via Step + source DB stats
Error rate:           documented skip/retry/rollback
Output reconciliation: PASS/FAIL
```

**Never run write-amplifying benchmarks on production** without formal impact and data plans. Especially avoid `TRUNCATE` on shared tables or resetting stats in production.

### Before/After Optimization Report

| Metric | Baseline | Candidate | Notes |
| --- | ---: | ---: | --- |
| Committed business rows/s | 3,200 | 4,400 | +37.5% |
| Input items/s | 3,400 | 4,700 | Keeps pace with source |
| Writer call p95 | 75 ms | 85 ms | Slight rise |
| Chunk commit p95 | 120 ms | 145 ms | Watch locks/WAL |
| DB lock wait p95 | 20 ms | 35 ms | Trending upward |
| Pool `pending` | 0–2 | 2–4 | Not saturated yet? |
| Rollback/retry rate | 0.1% | 0.2% | Evaluate |
| Missing/duplicate business keys | 0 | 0 | Correctness gate |

Numbers here are **fabricated to illustrate report structure**, not real measurements. A candidate only "wins" when it meets throughput, latency/SLO, and correctness gates—not merely raw rows/s.

## 35. Testing Rollbacks: Writer Attempts Are Not Commits

A simple yet essential test:

```text
Input 1,000 orders.
Chunk size 100.
Writer tracks item attempts via Micrometer.
Inject error at end of chunk 3 after DML ran.
Target DB transaction rolls back chunk 3.

Expected in sequential design, single transaction:
  New output committed: 200 orders.
  Writer attempts observed: possibly 300 or more,
     depending on failure timing and retry/recovery.
  Database commit count: includes other DB transactions too.
  StepExecution writeCount: follows lifecycle; never treat as
     300 committed rows.
```

Confirm the **transaction manager actually governs the target DB**. If a writer invokes external APIs or opens `REQUIRES_NEW`, Step rollbacks will not undo those side effects.

### Why Fault Tests Belong Inside Benchmarks

Chunk size 5,000 may fly on pristine data, yet if one writer error occurs every 20,000 items, replaying 5,000 items erases gains. **Effective goodput** under realistic faults can favor smaller chunks.

## 36. Testing Restarts: Throughput Must Reflect Unique Outcomes

Test scenario:

1. Prepare a fixed 10,000-order snapshot.
2. Run with chunk size 200 and 4 non-overlapping worker partitions.
3. Inject a failure in one partition after partial commits.
4. Capture `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, and the failed worker's `StepExecutionContext`.
5. Restart **the exact same `JobInstance`** with identical identifying `JobParameters`.
6. Verify completed partitions skip per policy while the failed partition resumes its exact range and checkpoint.
7. Record attempt/row/s metrics separately for initial run and restart.
8. Reconcile output for exact 10,000 **unique keys** (net of valid filters/skips), accurate values, and zero duplicate side effects.
9. Report both **retry/replay overhead** and lifecycle **goodput**.

**Never sum `writeCount` across old and new `StepExecution`s and call it unique committed rows.** Restarts and retries reprocess items while unique constraints absorb duplicates.

### Testing Out-of-Order Chunk Commits

In a multi-threaded step with a shared stateful reader, force Chunk B to commit ahead of Chunk A and kill the JVM. Initial run throughput may look dazzling, yet if restart drops Chunk A, **it fails the correctness gate**. Only benchmark architectures proven safe under crashes.

## 37. Load and Failure Test Matrix

| Scenario | Injection | Metrics / evidence required |
| --- | --- | --- |
| Sequential baseline | 1 worker, chunk 100 | Goodput, reader/writer latency, DB TPS |
| Concurrency ramp | 2→4→8→16 workers | Throughput knee, pool `pending`, locks |
| Chunk-size sweep | 50→200→1000 | Commits/s, WAL/latency/rollback cost |
| Slow source | Throttle reader query/fetch | Source DB waits and manager idle time |
| Slow target | Throttle writer SQL | Pool `pending`, target lock waits |
| Missing index | Table scan on large fixture | `pg_stat_statements`/`EXPLAIN`, I/O |
| Heavy unique conflicts | UPSERT already-present data | Attempts ≠ new committed rows |
| DB deadlock | Two contending transactions | Rising rollbacks/retries, falling goodput |
| Tight DB pool cap | 16 workers, pool max 4 | Pending waits, throughput plateau |
| Slow `JobRepository` | Throttle metadata writes | Chunk throughput and metadata latency |
| Pre-commit crash | Kill JVM mid-chunk | Zero partial chunks when transactional |
| Post-target-commit crash | Block repository update/kill | Safe replay / idempotency |
| Partition skew | One slice holds far more rows | Tail partition duration |
| Lost remote worker reply | Worker commits then drops reply | Attempts, replies, and unique committed rows separated |
| Deployment rollback | Run previous binary | Metadata schema and reader compatibility |
| Mutated input snapshot | Edit source mid-run | Blocks unsafe resume or enforces policy |
| External side effect | Ambiguous mock API ACK | Idempotency / outbox / reconciliation |
| Co-located workloads | Competing apps hitting DB | Fair-share throughput and latency |

**The goal of fault injection is never merely `Step COMPLETED`.** Measure post-recovery data accuracy and retry/replay cost.

## 38. Runbook: Adding Workers Fails to Boost Database Throughput

1. **Name the throughput metric:** input/s, writer attempts/s, DB transactions/s, or unique committed business rows/s?
2. **Verify business outcomes:** are filters, skips, or UPSERT conflicts skewing numbers? Is the input snapshot immutable?
3. **Lock measurement windows:** warm-up, steady state, exact duration, counter resets/lag?
4. **Inspect `StepExecution` metrics:** read/write/commit/rollback/skip; separate restarted `JobExecution`s.
5. **Inspect DB-wide stats:** `pg_stat_database` commits/rollbacks, row ops, blocks/temp/deadlocks without misattributing shared load.
6. **Inspect SQL:** `pg_stat_statements` top `total_exec_time`/calls/rows/buffers, plans, and indexes.
7. **Inspect pools and waits:** Hikari active/pending/max, `pg_stat_activity` `wait_event_type`, lock waits.
8. **Inspect I/O and WAL:** disk latency, WAL/replication/checkpoints, CPU/GC.
9. **Inspect the pipeline:** readers, processors, broker queues, in-flight windows, partition skew, metadata DB.
10. **Adjust one variable:** chunk size, worker count, pool size, indexes/queries, batching, or throttling.
11. **Re-benchmark on an equivalent snapshot**, comparing committed goodput and p95/p99 latencies.
12. **Verify rollbacks, restarts, and idempotency**—never ship fast yet corrupt configs.
13. **Set post-tuning alerts** to detect bottleneck shifts as data grows.

### When Should You Lower Concurrency?

If adding workers raises **transaction latency, lock waits, and rollbacks** while committed business rows/s stagnates, reduce concurrency or tune the DB first. Benchmarks typically reveal a **knee** beyond which extra workers mostly add latency.

### When Should You Increase Concurrency?

If DB CPU/I/O/pools still have headroom, writer latency is steady, worker queues build up, and chunks are independent, try modest concurrency bumps—while preserving reader thread safety, `StepExecutionContext`, and partition restart invariants.

## 39. Production Checklist: Measuring Database Throughput Accurately

- [ ] Primary KPI has an explicit name/unit representing **committed business outcomes**.
- [ ] Separated `readCount`, `writeCount`, item attempts, and DB rows/s.
- [ ] Never equated `StepExecution.commitCount` with database `xact_commit`.
- [ ] Baseline throughput, latency, rollbacks, and skips measured on the same input snapshot.
- [ ] Benchmark data matches production scale, indexes, conflicts, and skew.
- [ ] Defined observation windows, warm-up rules, and monotonic duration timers.
- [ ] Cumulative DB counters compute deltas cleanly and detect stats resets.
- [ ] PostgreSQL `pg_stat_database` understood as **database-wide**, not per-job.
- [ ] Verified `pg_stat_statements` availability, permissions, and version specifics.
- [ ] Hot SQL queries profiled with safe `EXPLAIN` plans.
- [ ] Hikari active/idle/pending/max monitored per **pool and cluster-wide**.
- [ ] Tracking DB CPU, I/O, WAL, lock waits/deadlocks, and commit latency.
- [ ] Chunk size and JDBC batching benchmarked independently of concurrency.
- [ ] Inserted vs. updated vs. unchanged counts tracked when writers UPSERT.
- [ ] SLAs target both throughput and p95/p99 tail latency, not averages alone.
- [ ] Partition skew and per-worker `StepExecution` telemetry tracked.
- [ ] Multi-threaded steps audited for reader/writer thread safety.
- [ ] Checkpoints remain intact across out-of-order commits or safe partitioning.
- [ ] Remote chunking separates published, processed, replied, and committed outcomes.
- [ ] Retries, rollbacks, and redeliveries excluded from newly committed unique rows.
- [ ] `JobRepository` overhead measured separately wherever feasible.
- [ ] Metric tags stay low-cardinality and free of secrets/PII.
- [ ] Avoided continuous `COUNT(*)` full-table polling in production metrics.
- [ ] Fault-injection tests cover DB deadlocks, pool saturation, and crash/restart.
- [ ] Writer and external side effects carry explicit transaction/idempotency contracts.
- [ ] SQL reconciliation verifies missing/extra keys and business totals.
- [ ] Post-optimization outputs publish only after passing correctness gates.

## 40. Exercises and Self-Evaluation Questions

1. Distinguish **input items/s**, **writer invocation items/s**, and **unique committed rows/s**.
2. A writer receives 20,000 items/s while 5,000 items/s hit `ON CONFLICT DO NOTHING`. What is the net new insert throughput?
3. Does `StepExecution.getCommitCount()` equal PostgreSQL's `xact_commit` delta over the same window? Why or why not?
4. Measuring 120,000 rows over 40 seconds yields what average throughput in rows/s?
5. In Little's Law, should you use average or p95 latency to estimate average in-flight items?
6. If database-wide TPS climbs while business goodput stagnates, what causes could explain it?
7. Does `pg_stat_statements.calls` equal the number of Java items passed to the writer?
8. How many network round trips/SQL calls can one 200-item JDBC batch generate, and what governs it?
9. Why does `COUNT(*)` before/after a batch fit auditing yet make a poor high-frequency real-time metric?
10. If an UPSERT hits the same key 3 times, how do unique output count and DB update work diverge?
11. Name three signs the database has saturated as worker count rises.
12. Why doesn't raising Hikari `maximumPoolSize` from 8 to 64 guarantee higher throughput?
13. With 4 pods each configured with pool max 20, how many potential connections can this app open?
14. Under what scenarios can `readCount` exceed `writeCount`?
15. Why is timing the writer callback insufficient for measuring transaction commit latency?
16. If `ItemWriteListener.afterWrite` or a writer wrapper executes, can you guarantee items committed?
17. Why isn't an `afterChunk` counter an authoritative source of exactly-once business commits?
18. One partition takes 5x longer than peers; what do you measure to distinguish data skew from DB contention?
19. When a `JobInstance` restarts, how do you avoid double-counting old and new `StepExecution`s?
20. In remote chunking, how does request publish rate differ from worker committed DB rows/s?
21. When a worker commits before losing the reply, how do DB throughput and manager completion metrics diverge?
22. Describe how to design a business ledger to audit commits without relying on exporter metrics.
23. Why isn't PostgreSQL `CURRENT_TIMESTAMP` automatically the transaction commit timestamp?
24. Build a benchmark matrix for 1, 4, 8, and 16 workers and chunk sizes 100/500 on fixed data; define KPIs and stop conditions.
25. Design a fault-injection test triggering a DB deadlock, rollback/retry, and restart; prove output accuracy.
26. When higher concurrency plateaus throughput and spikes p99 latency, which levers do you tune first?
27. Why can measurements from a read replica mislead you about primary committed throughput?
28. If `pg_stat_database.tup_inserted` rises by 1 million, can you conclude the job committed 1 million new unique orders?
29. When source SQL pages without a unique sort order, what silent bug can high throughput hide?
30. What metadata must every benchmark report record so future runs are meaningfully comparable?

## Conclusion

**Measuring database throughput in Spring Batch is never as simple as reading one rows/s chart.** Distinguish **input items**, **writer attempts**, **SQL/transaction activity**, and **committed unique business outcomes**. `StepExecution` tracks framework progress; PostgreSQL statistics and HikariCP reveal infrastructure load; ledgers, quarantines, and SQL reconciliation prove outputs are complete, accurate, and duplicate-free.

When scaling via multi-threaded steps, parallel steps, partitioning, or remote chunking, benchmark against **identical input snapshots**, measure latency, locks, pools, and I/O alongside throughput, govern retries/rollbacks, and enforce thread safety and restart invariants. A configuration truly improves the system only when **committed goodput rises within resource, latency, and correctness bounds**—not merely when it fires more SQL attempts.
