# Bulk Inserts, Data Ingestion Tools, and Batch Processing

In the **Write Path** chapter of the **DATABASE_PERFORMANCE** module, bulk inserts/bulk loads and batch processing bring large sets of records into the database with fewer network round trips, lower statement preparation cost, and better transaction control. These techniques are commonly used for file imports, system synchronization, historical data loading, event ingestion, or preparing analytical datasets. Write-path optimization relies on workload measurement, execution plans, I/O statistics, and storage mechanics; speeding up ingestion is never just about putting more rows into a single `INSERT`.

A solid ingestion pipeline balances throughput, latency, correctness, recoverability, and impact on active workloads. Batches that are too small trigger excessive round trips and commits; batches that are too large hold locks long, bloat logs, strain memory, and prolong rollbacks. Disabling constraints or indexes can speed up certain scenarios, yet removes data safeguards or incurs heavy rebuild costs. Choose tools suited to the DBMS, design safely repeatable batches, and measure both the load phase and the validation/publish phase.

## 1. Why Is Bulk Insertion Needed?

Suppose an application imports one million rows from a CSV file. Sending one `INSERT` statement per row forces the application to repeatedly send requests, parse SQL, bind parameters, execute, and receive responses. When every request incurs network latency, round-trip overhead can exceed actual write execution time.

Batch insertion lets you group many rows into one transmission or a dedicated operation. Bulk load tools typically read data sequentially, convert formats efficiently, and feed records into the storage engine with far less overhead than individual statements.

### 1.1. Common Benefits

- Fewer network round trips between the application and database.
- Lower repeated parse/prepare cost when using prepared statements or multi-row inserts.
- Higher throughput from sequential file reading and specialized ingestion paths.
- Per-batch transaction control to bound lock hold duration and rollback work.
- Opportunity to validate, deduplicate, and normalize data in staging before publishing.
- Checkpointing and resuming from completed batches instead of reloading the entire file.

### 1.2. Remaining Costs

Bulk loads do not eliminate core database work. The engine may still write transaction logs/WAL/redo, update indexes, check constraints, fire triggers, allocate pages, maintain replication, and enforce durability. When run concurrently with an OLTP workload, bulk loads also compete for CPU, memory, I/O, log bandwidth, and locks.

A tool may reach very high speeds when loading an empty table, yet run dramatically slower when the table has multiple indexes, triggers, foreign keys, or active replication. Benchmark with a structure and configuration close to production.

## 2. Choosing the Right Write Method

Not every scenario calls for a bulk load utility. Pick an approach based on batch size, frequency, data source, atomicity requirements, and write complexity.

| Method | Characteristics | Best-Fit Scenarios |
|---|---|---|
| Row-by-row `INSERT` | One statement per row | Low volume, per-record business logic |
| Batched prepared statement | Reuses statement, binds multiple parameter sets | Frequent application writes, moderate batches |
| Multi-row `INSERT` | Single statement containing multiple value tuples | Moderate batches, fewer round trips, engine-supported syntax |
| Dedicated bulk copy/load | Streams or reads files via optimized protocol | Large file imports, ETL, historical loads |
| Staging then merge/upsert | Loads raw data first, validates and merges afterward | External data requiring validation and deduplication |
| Partition exchange/switch | Prepares separate partition then attaches to target table | Periodic loads needing fast publishing and compatible layout |

### 2.1. Batched Prepared Statements

Prepared statements reduce repeated parsing/compilation and allow sending multiple parameter sets in a batch. This integrates easily with application-level transactions and validation.

Java JDBC example:

```java
String sql = "INSERT INTO measurements (device_id, measured_at, value) "
           + "VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    connection.setAutoCommit(false);

    int pending = 0;
    for (Measurement row : rows) {
        ps.setLong(1, row.deviceId());
        ps.setTimestamp(2, Timestamp.from(row.measuredAt()));
        ps.setBigDecimal(3, row.value());
        ps.addBatch();
        pending++;

        if (pending == 1000) {
            ps.executeBatch();
            connection.commit();
            pending = 0;
        }
    }

    if (pending > 0) {
        ps.executeBatch();
        connection.commit();
    }
}
```

This is an illustrative pattern; exception handling must roll back open transactions and restore connection state before returning connections to the pool. Drivers may natively batch or emulate batches via multiple statements; check driver documentation and batch-rewrite settings. A batch size of 1,000 is merely a starting point for benchmarking, not an optimal value for every workload.

### 2.2. Multi-Row INSERT

A single statement containing multiple value rows cuts round trips:

```sql
INSERT INTO measurements (device_id, measured_at, value)
VALUES
    (101, TIMESTAMP '2026-11-19 08:00:00', 12.5),
    (102, TIMESTAMP '2026-11-19 08:00:01', 13.1),
    (103, TIMESTAMP '2026-11-19 08:00:02', 11.9);
```

Maximum rows per statement depend on packet/request limits, parameter caps, SQL length, memory, and driver/database limits. Overly huge statements can breach packet limits or incur high parse and memory costs. Split into measurable groups.

Never concatenate input strings directly into SQL to build multi-row statements. Use bound parameters or driver bulk APIs to avoid SQL injection, escaping bugs, and length limits.

## 3. Preparing Data Before Ingestion

Input data quality dictates error rates during writes and cleanup costs afterward. Before loading, establish target schema, encoding, date/time formats, `NULL` rules, decimal formatting, identifier keys, and duplicate handling.

### 3.1. Inspecting Source Structure

- Verify column count, column order, and header names.
- Check delimiters, quotes, escapes, and embedded newlines inside text fields.
- Determine character encoding, such as UTF-8, and how invalid bytes are handled.
- Normalize timestamps to an agreed timezone.
- Identify decimal separators, thousands grouping characters, and rounding rules.
- Distinguish missing fields, empty strings, and `NULL` values.
- Validate string lengths, numeric precision/scale, and value domains.
- Identify the natural key or source key used to uniquely identify records.

CSVs are not always simple comma-separated values. Text fields can contain commas, quotes, or newlines; parsers must strictly follow quoting/escaping rules. Never use naive comma string-splitting on general CSV files.

### 3.2. Validation Outside the Database and in Staging

Preliminary validation in the application can reject malformed files early. However, the database still needs final constraints and validation because data can change between validation and write time, or other writers may update the table concurrently.

Staging tables are helpful when data arrives from external systems. A staging table stores raw imported rows alongside batch metadata, source row numbers, and validation status. Only after validation does data move into production business tables.

Example structure:

```sql
CREATE TABLE import_stage (
    batch_id       uuid NOT NULL,
    source_row_no  bigint NOT NULL,
    external_id    text,
    measured_at    timestamptz,
    reading_value  numeric(18, 4),
    validation_error text,
    loaded_at      timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_id, source_row_no)
);
```

The `(batch_id, source_row_no)` key identifies every row within a single import run and prevents duplicate loading of the same source row when a batch is replayed. You can add `source_file_id`, checksum, schema version, or `source_system` for auditing needs.

## 4. Loading Into Staging Then Merging

For large files or data requiring verification, split the pipeline into two phases:

1. Load raw data into staging using a bulk load tool.
2. Validate data types, keys, relationships, duplicates, and business rules.
3. Record valid rows and rejected rows.
4. Merge valid data into the target table via `INSERT`, `MERGE`, or appropriate upsert.
5. Reconcile row counts and publish the batch.

### 4.1. PostgreSQL Example: COPY and Upsert

PostgreSQL supports `COPY` for high-efficiency streaming ingestion. Example:

```sql
COPY import_stage (
    batch_id,
    source_row_no,
    external_id,
    measured_at,
    reading_value
)
FROM STDIN
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
```

`COPY FROM STDIN` streams data from the client over the connection; `COPY FROM '/path/file.csv'` reads files directly on the database server and requires appropriate file-access privileges. For applications, PostgreSQL drivers typically offer Copy APIs to stream rows directly without generating row-by-row `INSERT` statements.

After validation, upsert into the target table:

```sql
INSERT INTO measurements (
    external_id, measured_at, reading_value, source_batch_id
)
SELECT external_id,
       measured_at,
       reading_value,
       batch_id
FROM import_stage
WHERE batch_id = :batch_id
  AND validation_error IS NULL
ON CONFLICT (external_id, measured_at)
DO UPDATE SET
    reading_value = EXCLUDED.reading_value,
    source_batch_id = EXCLUDED.source_batch_id;
```

This example assumes a unique constraint/index already exists on `(external_id, measured_at)` in the target table. Define a policy when two rows in the same batch conflict on the same key; PostgreSQL does not allow a single `INSERT ... ON CONFLICT DO UPDATE` statement to affect the same target row multiple times within one command. Deduplicate or aggregate duplicates in staging prior to upserting.

### 4.2. MySQL Example: LOAD DATA INFILE

MySQL provides `LOAD DATA` to load delimited files into tables:

```sql
LOAD DATA LOCAL INFILE '/client/path/measurements.csv'
INTO TABLE import_stage
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(@batch_id, @row_no, @external_id, @measured_at, @value)
SET batch_id = @batch_id,
    source_row_no = @row_no,
    external_id = NULLIF(@external_id, ''),
    measured_at = STR_TO_DATE(@measured_at, '%Y-%m-%d %H:%i:%s'),
    reading_value = NULLIF(@value, '');
```

This illustrates a UTF-8 file with a header and known timestamp format. `LOCAL` reads the file from the client host; without `LOCAL`, the file is read on the server host and governed by permissions/variables such as `secure_file_priv`. `LOCAL` capability can be disabled on either server or client; enable it only when applications and connections are secured.

`FIELDS`, `LINES`, quoting, and escaping options must match the actual file format. If the file uses CRLF line endings, you may need `LINES TERMINATED BY '\r\n'`. Never pass mismatched format strings to `STR_TO_DATE`, as that can silently produce `NULL` values or warnings. Inspect warnings, loaded row counts, and converted values.

### 4.3. SQL Server Example: BULK INSERT

SQL Server supports `BULK INSERT` to read files from a path accessible to the SQL Server service:

```sql
BULK INSERT dbo.ImportStage
FROM 'D:\\Import\\measurements.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    CODEPAGE = '65001',
    TABLOCK,
    BATCHSIZE = 50000,
    ERRORFILE = 'D:\\Import\\measurements_errors'
);
```

This example requires a SQL Server version supporting the corresponding CSV options. The file path resolves on the database server, not the application host; the SQL Server service account must have read permissions on the input file and write permissions for error files. `TABLOCK` can optimize bulk loads under certain conditions, though it impacts concurrency. `BATCHSIZE` sets rows per batch; measure locks, log usage, and commit time.

You can use `bcp` or `SqlBulkCopy` from .NET applications to stream data from the client. `SqlBulkCopy` supports batch sizes, transactions, and column mappings; options such as `TableLock` or `KeepIdentity` should align with data requirements.

### 4.4. Oracle SQL*Loader

Oracle SQL*Loader loads data from flat files. A simple control file might declare:

```text
LOAD DATA
INFILE 'measurements.csv'
INTO TABLE IMPORT_STAGE
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  BATCH_ID,
  SOURCE_ROW_NO INTEGER EXTERNAL,
  EXTERNAL_ID,
  MEASURED_AT TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
  READING_VALUE DECIMAL EXTERNAL
)
```

This control file illustrates column mapping; timestamp formats, decimals, delimiters, and header skipping must match the real file. SQL*Loader offers conventional path and direct path modes. Direct path can bypass certain overhead and load faster under eligible conditions, but imposes restrictions on triggers, constraints, indexes, concurrency, and table structures. Check version-specific Oracle docs, inspect log/bad/discard files, and reconcile row counts.

## 5. Choosing Batch and Transaction Sizes

Batch size is one of the strongest levers affecting throughput and stability. No single number suits every system.

### 5.1. Batches That Are Too Small

- Excessive round trips and parse/execute cycles.
- Overly frequent commits raise log flush and storage sync overhead.
- Application coordination overhead can consume most of total runtime.
- Low throughput even when the database still has spare resources.

### 5.2. Batches That Are Too Large

- Transactions hold locks and snapshots for long periods.
- Log/WAL/undo can surge and consume large disk space.
- Rollbacks after errors can drag on and create heavy load.
- Buffers, memory, and packet/request sizes can exceed limits.
- A single failed batch forces many rows to be reprocessed.
- Replication or downstream consumers can build up large backlogs.

### 5.3. Finding Batch Size Through Benchmarking

Test incrementally larger sizes, such as 500, 2,000, 10,000, and 50,000 rows, depending on record width and engine. At each size, record:

- Rows/second and bytes/second.
- Parse, data transfer, execute, and commit times.
- CPU, memory, I/O latency, and log bytes.
- Lock waits, deadlocks, timeouts, and replication lag.
- Rollback or retry duration when deliberately injecting test errors.

Choose the region where additional throughput gains become marginal relative to lock, log, and latency costs. Never pick the fastest raw batch size if it pushes OLTP p95 past SLOs.

### 5.4. Committing Per Batch

Committing each batch establishes a clear recovery boundary. If batch 8 fails, batches 1–7 are already committed and retained; the pipeline only needs to reprocess the incomplete batch. However, if users must see the entire file appear atomically at once, per-batch commits expose partial data. In that case, load into staging first and publish via an atomic step or status flag.

Never run a single transaction for billions of rows just to achieve "all-or-nothing" when duration, log volume, and rollback cannot be controlled. Use staging, batch IDs, and publish flags to achieve business semantics without holding one gigantic transaction.

## 6. Transaction Logs, WAL, and Bulk Load Modes

Databases need logs for crash recovery and durability. Bulk loads still incur log costs, though some engines provide specialized ingestion paths or minimal-logging modes under strict conditions.

### 6.1. PostgreSQL

`COPY` still writes WAL for normal logged tables. Loading into unlogged tables can skip full WAL logging in some scenarios, yet unlogged tables lack crash-safe WAL protection and are not replicated normally. Use unlogged tables only for reconstructible data where those durability/replication semantics are acceptable.

Options such as raising `maintenance_work_mem` for index builds, tuning checkpoints, or temporarily adjusting WAL settings must be tested in controlled environments. Never turn off `fsync` or durability protections on systems requiring data safety solely to speed up a load.

### 6.2. MySQL/InnoDB

`LOAD DATA` can outperform many individual `INSERT` statements, though InnoDB still maintains redo/undo, indexes, and constraints per transaction semantics. Some loads benefit from ingesting in primary-key order to curb page splits and poor locality. Disabling `unique_checks` or `foreign_key_checks` alters data protection and is not generally safe; consider it only in verified workflows with pre-validated, fully reconciled data.

### 6.3. SQL Server

SQL Server can apply minimal logging to certain bulk operations when recovery model, table/index structure, locking, and load conditions satisfy prerequisites. Minimal logging does not mean zero logging, and eligibility depends on recovery model, version, target table, indexes, and `TABLOCK`. Check version-specific docs and actual transaction log usage before designing around it.

### 6.4. Oracle

SQL*Loader direct path and certain direct-path inserts can reduce redo under matching logging modes. `NOLOGGING` is not an absolute guarantee of zero redo and can impair media recovery/standbys if data is not protected via backups or procedures. Review database force logging, Data Guard, backups, and recovery policies before using it.

**Rule:** never change logging/durability modes based solely on speed benchmarks. Crash correctness, recoverability, replication, and backups are integral parts of overall operational performance.

## 7. Indexes, Constraints, and Triggers During Ingestion

Every inserted row may have to update multiple indexes and validate several constraints. When loading large volumes into heavily indexed tables, index maintenance can dominate total cost.

### 7.1. Loading Into an Empty Table

When creating a new table or partition, it is sometimes faster to load data first and build indexes afterward. Building an index once over a large dataset can outperform maintaining it row by row. Still, check:

- Whether unique constraints are needed to catch duplicates during ingestion.
- Whether foreign keys or triggers must fire immediately.
- Index build time, temporary disk space, and post-load I/O.
- Whether the window without indexes affects live queries.
- Whether the new table/partition can be published atomically.

### 7.2. Tables Serving Live OLTP Traffic

Never casually drop indexes or disable constraints on a table serving live transactions. Doing so can suddenly cripple concurrent queries, introduce duplicate or orphan rows, and require lengthy rebuilds. For large loads, use staging or separate partitions and promote data in controlled steps.

### 7.3. Triggers and Computed Values

Triggers can perform auditing, update counters, populate derived data, or enforce business rules. Bulk load tools may enable or bypass triggers depending on the utility and options; behavior varies by engine. If triggers are bypassed, identify exactly what logic was skipped and how to regenerate those outcomes after loading. Never assume a bulk tool always runs or always skips triggers.

### 7.4. Data Ordering and Index Locality

Loading data roughly in clustered-index/B-tree key order can reduce page splits and random I/O in some workloads. Conversely, random key inserts scatter writes across many pages. Measure fragmentation/page splits, log bytes, and load speed; sorting inputs also consumes CPU, disk, and memory, so pre-sorting is not always a net win.

## 8. Error Handling, Rejected Rows, and Idempotency

Large loads frequently encounter formatting errors, type mismatches, unique/foreign key violations, missing fields, or dropped connections. A solid pipeline clearly tracks accepted rows, rejected rows, and safe batch replay behavior.

### 8.1. Per-Row Error Logging

Store at minimum:

- Batch/file ID and source checksum.
- Source row number or source key.
- Error code and concise description.
- Load timestamp and schema/parser version.
- Status (loaded, rejected, or pending retry).

Do not log only generic errors like "import failed." You need exact counts of rows read, written, rejected, and rejection reasons for reconciliation.

### 8.2. Idempotency and Duplicate Prevention

A process can lose its connection after the database commits but before the application receives acknowledgement. Uncertain whether the batch committed, the application may retry. Without deduplication keys, data gets duplicated.

Common safeguards:

- Assign a deterministic `batch_id` to each logical import run.
- Assign a unique source key per row, such as `(source_system, external_id)`.
- Store source checksums or versions to detect modified input files.
- Enforce unique constraints and upsert with explicit conflict rules.
- Record checkpoints in the same transaction as the batch's data writes.
- Never mark a batch completed before data is committed and reconciled.

Example batch tracking table:

```sql
CREATE TABLE import_batches (
    batch_id        uuid PRIMARY KEY,
    source_name     text NOT NULL,
    source_checksum text NOT NULL,
    expected_rows   bigint,
    loaded_rows     bigint NOT NULL DEFAULT 0,
    rejected_rows   bigint NOT NULL DEFAULT 0,
    status          text NOT NULL,
    started_at      timestamptz NOT NULL,
    completed_at    timestamptz
);
```

When receiving the same `batch_id` again, the pipeline must inspect prior state and resume or verify existing results rather than blindly re-running in a way that duplicates rows.

### 8.3. Retries and Checkpoints

Retries are safe only when operations are idempotent or the batch has not committed. If a batch committed but the response was lost, unique keys or a batch ledger table must detect that state. For very large files, checkpoints can record byte offsets, row numbers, partitions, or processed source sequences.

Byte-offset checkpointing is safe only if the parser can resume cleanly on record boundaries; CSVs with newlines inside quoted fields break simple physical line-offset tracking. Prefer splitting files into independent segments with explicit checksums and row ranges, or using formats with clear record boundaries.

## 9. Validating and Publishing Data

Finishing the load does not mean data is ready for users. Verify counts, quality, and relationships before publishing.

### 9.1. Row Count Reconciliation

Compare:

- Expected row count in the manifest or source file.
- Rows read by the parser.
- Rows loaded into staging.
- Valid rows.
- Rejected rows.
- Rows inserted/updated/deleted in the target table.

Each count must have a clear definition. For instance, a staging row might update an existing target row rather than insert a new one, so `loaded_rows` will not always equal inserted row count.

### 9.2. Quality Checks

Check for nulls in required fields, duplicate keys, out-of-range values, dangling references, monetary totals, checksums, or grouped control sums. For numerical datasets, compare sums and counts per partition or time window to catch missing rows.

Never rely solely on a grand file total: one missing row and one duplicated row can cancel each other out in total counts. Reconcile by business keys or meaningful groupings.

### 9.3. Atomic Publishing

If users must never see half-loaded data, keep records in staging until verification finishes. Use a `batch_status = 'PUBLISHED'` flag, views filtering on published batches, partition swapping, or a data-transfer transaction. Exact mechanics depend on engine and data size.

For huge tables, one giant publish transaction can itself generate heavy locks and log volume. Partition switching/exchanging or metadata swaps can publish rapidly when schemas, indexes, constraints, and partition boundaries match. Test on a realistic schema clone and verify engine semantics.

## 10. Parallel Processing and Backpressure Control

Running multiple parallel loaders can boost throughput when data slices are independent and storage has headroom. Yet multiple workers writing to one table can contend on index pages, locks, log flushes, the buffer pool, and I/O.

### 10.1. Partitioning Work Into Independent Slices

You can shard by:

- Primary key ranges or hash buckets.
- Tenant or customer groups.
- Date/month partitions.
- File segments or batch IDs.

Each worker should own non-overlapping data ranges to minimize duplicates and lock contention. If multiple workers update the same key, apply proper locking/serialization or pre-aggregate deltas before writing.

### 10.2. Scaling Workers Carefully

Increase worker count stepwise and monitor overall throughput. If throughput stops rising while CPU, I/O waits, lock waits, or log latency climb, the system has hit a resource ceiling. Adding workers when the bottleneck sits on the log disk or a hot index page usually makes things worse.

### 10.3. Backpressure

Pipelines must throttle or pause when the database falls behind. Warning signals include:

- Rising commit latency.
- Transaction log/WAL nearing capacity limits or elevated flush rates.
- Growing replication lag or downstream queues.
- Increasing lock waits, deadlocks, and timeouts.
- CPU/I/O exceeding operational thresholds.

Backpressure prevents pushing data into the database faster than it can digest it. Design durable queues, bound in-flight batches, and ensure clean resume from checkpoints.

## 11. Optimizing for Storage and Workload Characteristics

### 11.1. Append-Only and Monotonic Keys

If data is append-only, monotonic keys can improve B-tree or clustered index locality because inserts target the trailing edge. However, a single trailing insertion point can turn into a hot page under very high concurrency. Some engines offer contention-reduction mechanisms or alternative index designs; measure page latches/waits rather than assuming monotonic keys are always better.

### 11.2. Partition-Ordered Writes

On time-partitioned tables, loading partition by partition limits how many partitions are touched and simplifies publishing and retention. Ensure incoming data lands in the right partition and that indexes/constraints align with the partition key.

### 11.3. Trimming Unnecessary Indexes

Indexes unused by queries still cost maintenance on every insert/update/delete. Before loading large historical datasets, evaluate which indexes are needed during the load and which can be built afterward. Factor in rebuild time, temp space, query availability, and uniqueness constraints.

### 11.4. Isolating OLTP and ETL Workloads

If bulk loads contend with online transactions, load into a dedicated database, replica, or staging instance and move data via partitions or pipelines. Do not offload heavy reads to replicas if induced replication lag violates user freshness requirements.

## 12. Monitoring and Benchmarking the Write Path

To assess performance accurately, measure the entire pipeline from source read through publishing, not just the bulk load command duration.

| Measurement Group | Metrics |
|---|---|
| Throughput | Rows/second, MB/second, batch completion rate |
| Latency | Parse, transfer, execute, commit, validation, and publish times |
| Database | CPU, memory, logical/physical reads, writes, IOPS, page/latch waits |
| Logging | WAL/redo/binlog/transaction log bytes, flush latency, log growth |
| Transactions | Batch duration, lock waits, deadlocks, rollback time |
| Data Quality | Expected/loaded/rejected/inserted/updated rows, duplicates, validation errors |
| Downstream | Replication lag, CDC lag, queue backlog, consumer throughput |
| Application | Network bytes, retries, timeouts, connection pool waits |

### 12.1. Controlled Benchmarks

Compare relevant options: row-by-row inserts, batched prepared statements, multi-row inserts, and dedicated bulk loaders. Use identical data, schemas, indexes, constraints, durability settings, and concurrency. Warm caches or document cache state; repeat runs to avoid drawing conclusions from a single trial.

Benchmark both empty tables and tables containing existing data and indexes. If production includes triggers, foreign keys, replication, and backups, benchmarks should represent those key factors.

### 12.2. Testing Mixed Workloads

Run the bulk load alongside a representative read/write workload and monitor OLTP p95/p99 latency. An ingestion method hitting 100,000 rows/second that causes live user transactions to time out fails system objectives.

### 12.3. Identifying Bottlenecks

- High CPU, low I/O: examine parsing, data conversion, triggers, constraints, and index maintenance.
- High write I/O or slow log flushes: examine log devices, commit frequency, durability settings, and batch size.
- High lock waits/deadlocks: examine transaction scope, key overlap, indexes, and write ordering.
- High network traffic: examine round trips, packet sizes, compression, and loader placement.
- Throughput stalls when adding workers: identify saturated resource and apply backpressure.
- Fast load but slow publish: examine validation, merge/upsert queries, index builds, and publish transactions.

## 13. Reference Batch Ingestion Workflow

A pipeline can follow these steps:

1. **Register batch:** generate batch ID, record source, checksum, schema version, and expected row count.
2. **Validate file:** verify encoding, headers, delimiters, data types, and file size.
3. **Partition input:** create segments with clean record boundaries and deterministic source keys.
4. **Load staging:** use `COPY`, `LOAD DATA`, `BULK INSERT`, SQL*Loader, or appropriate driver batching.
5. **Log errors:** persist invalid rows with error codes and source positions.
6. **Validate:** verify uniqueness, foreign keys, value domains, row counts, and control totals.
7. **Merge:** insert/upsert into target tables using clear keys and update rules.
8. **Reconcile:** compare expected, loaded, rejected, inserted, updated, and grouped results.
9. **Publish:** transition the batch to ready state via an appropriate transaction or partition operation.
10. **Checkpoint:** record completed segments and support safe resumption.
11. **Monitor:** track throughput, logs, I/O, locks, replication lag, and post-publish errors.

### 13.1. Batch States

A simple state machine might look like:

```text
REGISTERED -> LOADING -> LOADED -> VALIDATING -> VALIDATED -> PUBLISHING -> PUBLISHED
                    \-> FAILED
                                      \-> REJECTED
```

`FAILED` indicates a technical failure that can be retried after identifying the cause. `REJECTED` indicates data failed business rules. Do not collapse both states into a single generic error because recovery handling differs.

### 13.2. Resuming After Failure

When a loader stops, determine how far commits progressed. If each segment runs in its own transaction, record the checkpoint within that segment's commit. On restart, skip completed segments and verify checksums. If a commit response was lost, query the batch ledger or unique keys to verify state rather than blindly reloading.

## 14. Common Mistakes

- **Inserting one row per request:** causes excessive round trips and overhead.
- **Building overly huge SQL statements:** breaches packet/parameter limits or inflates parse and memory costs.
- **Using a fixed batch size without benchmarking:** optimal batch size depends on row width, indexes, logs, and concurrency.
- **Wrapping an entire file in one transaction:** rollbacks and logs become huge and hard to recover.
- **Committing too frequently:** elevates log flush cost and cuts throughput.
- **Disabling constraints/indexes on production tables:** risks corrupt data or breaks live queries.
- **Bypassing triggers during bulk loads:** business side effects may silently fail to run.
- **Failing to handle duplicates:** timeout retries can inject duplicate rows.
- **Decoupling checkpoints from commits:** risks dropping or duplicating data on restart.
- **Skipping encoding and NULL checks:** values can be silently corrupted during conversion.
- **Measuring only load duration:** ignores validation, merges, index builds, publishing, and replication lag.
- **Adding workers without bounds:** intensifies log, I/O, index page, and lock contention.
- **Reducing logging without checking recovery:** can compromise backups, restores, and replication.

## 15. Bulk Load and Batch Processing Design Checklist

- [ ] Defined throughput targets, latency bounds, and maximum allowable OLTP impact.
- [ ] Selected batched prepared statements, multi-row inserts, bulk loads, or staging based on data scale.
- [ ] Verified encoding, delimiters, quotes, newlines, `NULL` rules, timezones, and precision.
- [ ] Established batch IDs, source keys, checksums, and schema versions.
- [ ] Selected batch size using controlled benchmarks.
- [ ] Defined transaction boundaries and error semantics when a batch fails.
- [ ] Designed checkpoints and safe resumption after timeouts or process crashes.
- [ ] Added unique constraints/idempotency to prevent duplicate ingestion.
- [ ] Checked index, foreign key, trigger, and logging behavior of the chosen bulk tool.
- [ ] Implemented staging, validation, and rejected-row tracking where needed.
- [ ] Reconciled expected, loaded, rejected, inserted, and updated rows.
- [ ] Added a publish step so readers never see partial data when atomicity is required.
- [ ] Measured CPU, I/O, log bytes, commit latency, lock waits, and replication lag.
- [ ] Tested retries, duplicates, mid-batch failures, and crash recovery.
- [ ] Verified backups, recovery, and replication still meet requirements after ingestion.

Bulk insertion and batch processing reduce write-path overhead at scale, though real speed depends on transactions, indexes, constraints, logging, storage, and concurrency. A resilient pipeline combines staging when appropriate, recoverable batch boundaries, deduplication keys, validation, reconciliation, and controlled publishing. Measure end-to-end and test impact against active workloads to achieve ingestion that is both fast and operationally safe.
