# Measuring Sustained Write Speed After the Initial Burst Phase

## Learning Objectives

After this lesson, you will be able to:

- Distinguish initial burst write speed from sustained write throughput once buffers and caches can no longer absorb the entire load.
- Describe the database write path, from transaction logs/WAL through data page writes and checkpoints.
- Explain why numbers from the first few seconds can be substantially higher than long-term sustainable throughput.
- Design extended write benchmarks using representative data, transactions, concurrency, and durability configurations.
- Monitor commit latency, log flushes, checkpoints, dirty pages, storage I/O, queues, and replication lag to find bottlenecks.
- Compare batching, commit frequency, index, and storage options without unintentionally trading away durability.

## 1. Why Must You Measure Sustained Write Speed?

A short write test can post impressive numbers because multiple layers in the system temporarily absorb incoming writes. The application sends commands quickly, the database buffers logs, the OS and storage hardware have write caches, and modified data pages can be flushed to data files later.

While buffers have headroom, the system accepts writes faster than storage can sustain over the long term. Soon, logs must flush, dirty pages must be written, checkpoints must advance, and device write caches can fill up. Throughput then drops to whatever rate the entire write pipeline can continuously sustain.

Measuring sustained write throughput answers a critical question: at what rate can the system accept, commit, and persist writes over extended periods with acceptable latency and error rates?

In the `DATABASE_PERFORMANCE` module, measurements must capture SQL workload, indexes, transactions, logging mechanics, checkpoints, I/O, and durability settings. A rows/second figure from the first few seconds cannot predict continuous production write capacity.

## 2. Burst vs. Steady State

**Burst** is the initial phase when the system leverages empty buffers, available write cache capacity, shallow queues, and background tasks that have not yet accumulated heavy backlogs.

**Steady state** is the relatively stable operating regime where the rate of incoming writes and the rate of processing/flushing data through storage layers reach equilibrium. In this state, throughput and latency fluctuate within a band rather than trending steadily up or down.

```text
Throughput
   ^
   |  high burst
   |  ********
   |           \
   |            \____
   |                 \________________ steady state
   |
   +----------------------------------------------> time
       warm-up       cache/buffer       long-term sustained
```

This diagram merely illustrates a typical curve shape. A well-configured system may reach a steady state close to its burst; a cache- or checkpoint-constrained system may drop sharply after the opening phase.

No single fixed benchmark duration suits every system. Runtime must span multiple checkpoint/flush cycles and run long enough for caches, queues, device thermals, and background tasks to reach representative equilibrium.

## 3. Write Path of a Transaction

The general write path can be outlined as follows:

```text
Application / driver
       | SQL and parameters
       v
Database execution engine
       | modify buffer page
       +------------------------------+
       |                              |
       v                              v
Transaction log / WAL / redo       Dirty data page
       |                              |
       v                              v
Log buffer and log writer          Background writer / checkpoint
       |                              |
       v                              v
Durable log flush                  Data file / storage
       |
       v
COMMIT acknowledged
```

Implementation details vary across PostgreSQL, SQL Server, MySQL/InnoDB, and other engines, yet a common principle is write-ahead logging: recovery records for a change must be durably written before the corresponding data page is written to its final location.

Thus, a transaction can acknowledge commit once its log is durable, while modified data pages stay in the buffer pool and are written to data files later. This prevents commits from waiting on random writes of every touched data page.

### Log Flushes and Data Page Flushes Are Distinct Operations

- **Log flush:** writing WAL/redo/transaction logs up to the required boundary to satisfy durability settings.
- **Data page flush:** writing modified data pages from the buffer pool out to data files.
- **Checkpoint:** recording a recovery point and ensuring required pages/logs prior to that point are processed per engine rules.

In a write workload, logs exhibit sequential or near-sequential write patterns, whereas data pages may flush to scattered locations. Storage hardware can handle these two I/O streams with vastly different performance.

## 4. Why Can Initial Speed Be High?

Several mechanisms fuel burst results:

1. **Plenty of clean pages in the buffer pool:** the DBMS modifies pages in RAM and defers writing pages to data files.
2. **Headroom in the log buffer:** many changes accumulate before the log writer must flush.
3. **Group commit:** concurrent commits share a single log flush, amortizing per-commit flush cost.
4. **Empty storage write caches:** SSDs use fast write caches, including dynamic SLC cache, before falling back to slower TLC/QLC NAND writes.
5. **Shallow I/O queues:** during the first few seconds, queued request counts remain low.
6. **Hot data and indexes already in RAM:** read-modify-write steps avoid physical reads.
7. **No major checkpoints or maintenance yet:** background write pressure arrives later once dirty pages accumulate.

These behaviors are not bugs—buffering and group commit are valid optimizations. The pitfall is stopping benchmarks too early before measuring how the system sustains work once initial absorption layers fill.

## 5. Durability Defines What Commit Numbers Mean

Before measuring, define precisely when the application may consider a transaction successful.

- With **durable commit**, the DBMS acknowledges commit only after required logs are flushed per product and configuration guarantees.
- With **relaxed/asynchronous durability**, the DBMS may acknowledge earlier before logs are durably persisted on storage. This can raise throughput while exposing recently acknowledged transactions to loss on crashes.

Never compare two benchmarks running different durability modes and declare one system faster. Document commit configuration, log flushing, replication acknowledgements, and storage cache behavior explicitly.

### Examples of Configurations to Recognize

| DBMS | Related Configuration or Mechanism | What to Verify |
|---|---|---|
| PostgreSQL | `synchronous_commit`, `fsync`, `full_page_writes` | When commits wait on WAL flushes and recovery protections |
| MySQL InnoDB | `innodb_flush_log_at_trx_commit`, `sync_binlog` | Redo log and binary log flush cadence per config |
| SQL Server | Delayed durability and commit modes | Whether transactions wait for log flushes before reporting commit |

Never disable `fsync`, log flushing, or durability just to make benchmark charts look better if production demands data safety. If testing relaxed durability for insight, isolate it as a separate scenario with its risk profile clearly labeled.

## 6. Checkpoints and Data Write Pressure

In WAL/redo systems, data changes write logs first and data pages to storage later. If dirty-page creation outpaces background writers/checkpoints over a sustained interval, dirty pages and unrecyclable logs pile up.

Checkpoints limit the log window needed for recovery. As a checkpoint triggers or the system must flush many dirty pages, write activity can surge sharply and elevate latency for new transactions.

Signals to monitor:

- Continuously rising dirty page count or ratio.
- Frequent, prolonged checkpoints or bursts writing many pages in short windows.
- Rapid WAL/redo log growth without expected log recycling.
- Rising data-file write latency or queue depth after an initial run period.
- p95/p99 commit latency spikes coinciding with checkpoints or log flushes.
- Throughput dropping after initial buffers fill.

Checkpoints are not defects and should not be disabled to hide latency. Configure them so background writes spread evenly rather than creating I/O bursts that overwhelm storage.

## 7. Storage Caches and Long-Term Write Limits

SSDs can sustain high burst speeds via internal caching. Many consumer SSDs run part of their NAND in SLC mode to accelerate writes; once that cache fills, the drive must write directly to TLC/QLC or migrate data in the background, dropping throughput.

Enterprise hardware features different caches, firmware, and power-loss protection. RAID controllers, SANs, cloud volumes, and hypervisors also introduce caching and queueing layers.

Factors to inspect:

- Sequential and random write throughput after write caches are exhausted.
- p50/p95/p99 latency for flush and synchronous write commands.
- IOPS, bandwidth, queue depth, and wait times.
- SSD garbage collection, wear leveling, and thermal throttling.
- Power-loss protection (PLP) for device/controller write caches.
- Contention among WAL, data files, temp files, backups, and replication.

Never extrapolate long-term write capacity from advertised burst specs or short sequential tests. Use the same device class, firmware, filesystem, mount options, and cache settings as the target environment.

## 8. Defining a Representative Write Workload

Throughput numbers only make sense when you know what the system is writing. A benchmark inserting small sequential rows diverges wildly from a production workload with multiple indexes, foreign keys, triggers, random `UPDATE`s, and multi-statement transactions.

Before running, specify:

- Mix of `INSERT`, `UPDATE`, `DELETE`, and `UPSERT`.
- Average row width and distribution of wide vs. narrow rows.
- Index count, index types, foreign keys, triggers, and constraints.
- Key patterns: sequential, random, hot keys, or distributed.
- Auxiliary writes to logs, audit tables, outboxes, or history tables.
- Rows per transaction and commits per second.
- Co-located read ratio and validation queries.
- Concurrency level and connection pool behavior.
- Replication, synchronous standby, and durability requirements.

A simple representative workload might model inventory updates alongside ledger inserts in one transaction:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1;

INSERT INTO inventory_ledger
    (product_id, change_quantity, reason, created_at)
VALUES
    (501, -1, 'ORDER', CURRENT_TIMESTAMP);

COMMIT;
```

This single transaction updates inventory balances and appends a ledger entry. Benchmarks must inspect how many rows the `UPDATE` actually affected; if stock is insufficient, do not write the ledger entry as if the update succeeded. Datasets and validation rules should reflect real business logic.

## 9. Test Data Must Represent Long-Term State

Benchmarking an empty table or tiny dataset misses costs that emerge as tables grow.

Prepare test datasets with:

- Row counts and table sizes matching target projections.
- Index counts and sizes matching production.
- Realistic key distributions and skew.
- Update mixes touching both recent rows and older rows.
- Realistic ratios of deletes, repeated updates, and late-arriving data.
- Operational vacuum, purge, archiving, or cleanup processes running.

If a benchmark updates the same few hundred rows repeatedly, those pages stay hot in cache and create artificial behavior unlike workloads spanning millions of keys. Conversely, purely uniform random generation can yield worse cache locality than production.

Clarify your objective: measuring a brand-new table, an already-large table, or steady operation after hours/days of writes. Each goal requires tailored datasets and runtimes.

## 10. Designing Benchmark Duration

A long-running test should organize clear phases:

1. **Preparation:** verify schema, indexes, storage, durability, replication, and baseline data.
2. **Warm-up:** bring application, connection pools, and database to representative operating state; exclude this phase from steady-state results.
3. **Burst observation:** record initial throughput separately to understand short-term absorption capacity.
4. **Sustained load:** maintain load long enough to span multiple log flush cycles, checkpoints, and relevant cache/storage cycles.
5. **Drain:** stop load generation and observe backlogs, dirty pages, logs, and queues draining to baseline.
6. **Validation:** verify data correctness, committed transaction counts, error counts, and configured durability.

There is no universal duration threshold. Run long enough that throughput, commit latency, dirty pages, logs, and storage graphs stop showing continuous accumulation trends. For storage with large write caches, total data written may need to exceed cache capacity; know device characteristics or run long enough to saturate them.

### Windowed Sampling Over Time

Do not record only a single aggregate total after the benchmark finishes. Sample metrics over fixed intervals, such as every 10 or 30 seconds:

- Committed transactions and affected rows.
- Commit latency p50/p95/p99.
- Log bytes generated and log flush latency.
- Data write bytes, IOPS, and storage latency.
- Dirty pages, checkpoint progress, and backlogs.
- CPU, memory, queue depth, and replication lag.

Time-series charts expose throughput drops after cache exhaustion, checkpoint spikes, or queue buildup. Whole-run averages conceal all of those phases.

## 11. Open-Loop vs. Closed-Loop Load Generation

**Closed-loop load** sends a new request only after the previous request completes. When the system slows down, the generator automatically throttles itself. This masks the load level where the system fails to keep up and introduces coordinated omission into latency measurements unless stalled wait time is tracked.

**Open-loop load** dispatches requests at a target arrival rate largely independent of response times. When the system falls behind, queues grow and latency faithfully reflects overload. Bound queues and record rejected or dropped requests.

To find capacity limits, sweep increasing offered load levels and identify where completed throughput stops scaling proportionally while queues and p95/p99 climb steeply.

Never raise concurrency blindly. Too many clients can make the benchmark measure load-generator or connection-pool overhead instead of database limits. Monitor CPU, network, and queues on both load generators and database hosts.

## 12. Core Sustained Write Metrics

| Category | Metrics | Meaning |
|---|---|---|
| Throughput | Transactions committed/s, rows committed/s, bytes/s | Completed work, not merely submitted requests |
| Latency | Commit p50/p95/p99, transaction duration | User wait time and stability |
| Log | WAL/redo/log bytes/s, log flushes/s, flush latency | Log write capacity and commit confirmation |
| Data I/O | Data pages written/s, bytes written, write IOPS | Ability to flush dirty pages to data files |
| Buffer | Dirty pages, buffer pool pressure, page evictions | Accumulation of unwritten modifications |
| Checkpoint | Count, duration, pages/bytes flushed, checkpoint age | Background write pressure and log retention |
| Storage | Write latency, queue depth, throughput, utilization | Device or volume limits |
| Concurrency | Active sessions, lock waits, deadlocks, connection waits | Contention and saturation levels |
| Replication | Send/redo/apply lag, log backlog | Replica ability to keep pace with writes |
| Correctness | Commit count, rollbacks, duplicates, constraint errors | Validity of benchmark output |

Calculate throughput from transactions durably committed per durability policy. Never treat submitted requests or queued statements as completed writes.

## 13. Interpreting Burst-Then-Drop Signals

### Throughput Drops While CPU Stays Low

Log or data storage may be saturated, the device may have exhausted its write cache, or transactions are waiting on synchronous flushes. Check log flush latency, storage queues, and write latency.

### Commit Latency Climbs Alongside Log Flush Latency

The log path may be the bottleneck. Inspect log placement, log device, flush latency, group commit, durability configuration, and contention with other workloads.

### Dirty Pages Climb Steadily Followed by a Checkpoint Spike

Data page writers/checkpoints may be unable to keep up with dirty page creation. Check checkpoint settings, pages written, write bandwidth, and checkpoint duration.

### Throughput Drops at Higher Concurrency While I/O Is Not Saturated

Lock contention, latch contention, index/page hotspots, CPU saturation, or connection scheduling may be occurring. Inspect wait events, deadlocks, lock duration, index design, and key distribution.

### Replication Lag Grows Steadily

The primary may be writing faster than replicas can receive or apply logs. When synchronous confirmation is required, replica lag or network latency directly slows commits. Measure both primary and replicas, not primary throughput alone.

## 14. Benchmarking Transaction Size and Batch Size

Batch size and commit frequency strongly shape the write path.

- Very small transactions trigger excessive commits and log flushes; group commit helps, yet overhead remains.
- Larger transactions amortize commit overhead over more rows, but hold locks longer, expand per-transaction logs, and make rollbacks expensive.
- Huge batches can spike memory usage, lock duration, transaction log growth, and replication lag.
- Overly tiny batches increase network round trips and parse/execute overhead.

Test a reasoned range of batch sizes tailored to row width and workload—such as 100, 500, 1,000, or 5,000 rows—and measure. These numbers are starting points, not blanket recommendations.

Hold total row count, schema, indexes, durability, and concurrency constant across comparisons. Measure throughput, commit latency, lock waits, log bytes, storage queues, and drain time after load stops.

## 15. Indexes and Write Amplification

Every `INSERT` generally adds entries to associated indexes. `UPDATE` modifies indexes when key columns change or indexed columns update. `DELETE` marks or removes index entries per engine mechanics. Consequently, heavy indexing increases bytes written relative to business payload.

**Write amplification** is the ratio of physical data written to logical data requested by the application. A 200-byte row can trigger multiple log records, updates to multiple index pages, page splits, checkpoint writes, and replication bytes.

When measuring sustained writes, record:

- Index count and sizes.
- Ratio of log bytes to logical data bytes.
- Page splits or index maintenance metrics if exposed by the DBMS.
- Update frequency on indexed columns.
- Impact of fill factor, clustered keys, and random keys.

Never drop needed indexes just to win a benchmark. Production requires both read and write performance; keep indexes supporting real workloads and balance total cost.

## 16. Where to Observe the Write Path by DBMS

### PostgreSQL

Common observation sources:

- `pg_stat_wal` for WAL generation volume and version-specific WAL counters.
- `pg_stat_bgwriter` and version-appropriate checkpoint views to track background writer/checkpoint activity.
- `pg_stat_io` on supported versions to break down I/O by backend/object/context.
- `pg_stat_database` and `pg_stat_statements` to correlate activity by database/query.
- Checkpoint logs and `EXPLAIN (ANALYZE, BUFFERS)` for representative queries.

Example querying WAL stats on versions with `pg_stat_wal`:

```sql
SELECT
    wal_records,
    wal_fpi,
    wal_bytes,
    wal_buffers_full,
    stats_reset
FROM pg_stat_wal;
```

These are cumulative counters; compute deltas over time windows and check column names for your version. For per-query I/O, `EXPLAIN (ANALYZE, BUFFERS)` is helpful, though it does not replace OS-level storage I/O observation.

### MySQL InnoDB

Common observation sources:

- `SHOW ENGINE INNODB STATUS` for log sequences, checkpoints, buffer pool, and transaction states.
- Performance Schema and version-appropriate `INNODB_METRICS` tables for redo, buffer pool, flushes, and I/O.
- `SHOW GLOBAL STATUS` for status counters; compute deltas over time.
- Performance Schema file I/O statistics to compare redo logs, data files, and binary logs.

Example retrieving InnoDB status:

```sql
SHOW ENGINE INNODB STATUS\G
```

Inspect the `LOG`, `BUFFER POOL AND MEMORY`, `FILE I/O`, and `TRANSACTIONS` sections. Metric names and granularity vary by MySQL version.

### SQL Server

Common observation sources:

- `sys.dm_io_virtual_file_stats` for per-file read/write bytes, I/O counts, and stalls.
- `sys.dm_os_wait_stats` for waits related to log flushes, data I/O, and latches.
- Performance counters such as `Log Bytes Flushed/sec`, `Log Flushes/sec`, `Log Flush Wait Time`, and `Checkpoint pages/sec`.
- `sys.dm_db_log_stats` and log DMVs to inspect transaction log status by version.
- Query Store and actual execution plans to identify statements generating heavy logs or row writes.

Example reading file I/O stats:

```sql
SELECT
    DB_NAME(vfs.database_id) AS database_name,
    mf.type_desc,
    mf.name AS logical_file_name,
    vfs.num_of_writes,
    vfs.num_of_bytes_written,
    vfs.io_stall_write_ms
FROM sys.dm_io_virtual_file_stats(NULL, NULL) AS vfs
JOIN sys.master_files AS mf
  ON mf.database_id = vfs.database_id
 AND mf.file_id = vfs.file_id;
```

DMV counters are typically cumulative since startup or last reset. Take snapshots at two timestamps to calculate rates and average latencies; never treat a single snapshot as instantaneous throughput.

## 17. Verifying Durability and Benchmark Correctness

Write benchmarks must verify data integrity, not merely hit a throughput number.

Verify:

- Submitted, committed, rolled-back, and timed-out transaction counts.
- Actual rows inserted/updated/deleted.
- Unique keys, foreign keys, check constraints, and triggers enforced identically to production.
- Zero lost records or duplicate records caused by retries.
- Committed data survives controlled restart tests when verifying durability.
- Replicas applied up to the corresponding log position if the workload uses replication.
- No large lingering backlog remains after load stops.

Never intentionally disable durability and cite those numbers to forecast a durable production system. If testing relaxed durability to understand boundaries, report that configuration separately and never mix it with durable-commit results.

## 18. Sustained Write Benchmarking Process

1. **Lock down goals.** Define whether you are measuring transactions/s, rows/s, or bytes/s, alongside target durability and latency.
2. **Record configuration.** Document database version, schema, indexes, isolation, commit mode, checkpoints, log paths, storage, and replication.
3. **Generate representative data.** Match row counts, key distributions, row widths, and indexes to expected workloads.
4. **Validate the load generator.** Ensure clients, network, connection pools, and generator CPU are not bottlenecks.
5. **Select load model.** Choose open-loop or closed-loop deliberately; record both offered load and completed throughput.
6. **Controlled warm-up.** Separate warm-up data from steady-state measurements.
7. **Run long enough.** Span multiple checkpoint/flush cycles and enough time for caches/storage to settle into representative behavior.
8. **Sample metrics in windows.** Record throughput, commit latency, WAL/redo, dirty pages, checkpoints, storage queues, CPU, and replication lag.
9. **Drain and validate.** Stop load, watch backlogs drain, and verify transaction counts and data correctness.
10. **Repeat under control.** Re-run to measure variance, avoiding comparisons distorted by differing background tasks.
11. **Compare configurations.** Change one factor at a time—batch size, indexes, storage, or commit mode—to isolate cause and effect.
12. **Report boundaries.** State workload, duration, durability settings, burst vs. steady-state metrics, p95/p99 latency, and observed bottlenecks.

## 19. Example: Reading a Benchmark Result

Suppose a write test yields minute-by-minute results:

| Phase | Transactions committed/s | Commit p95 | WAL/log write | Storage write latency |
|---|---:|---:|---:|---:|
| Minute 1 | 18,000 | 8 ms | 140 MB/s | 1.2 ms |
| Minute 2 | 15,000 | 11 ms | 125 MB/s | 1.8 ms |
| Minute 5 | 9,500 | 35 ms | 105 MB/s | 7 ms |
| Minute 10 | 8,800 | 42 ms | 98 MB/s | 8 ms |
| Minute 20 | 8,900 | 40 ms | 100 MB/s | 8 ms |

These figures are illustrative. First-minute throughput starts high and drops steadily; from minutes 10 to 20, throughput and latency nearly stabilize. Roughly 8,800–8,900 transactions/s represents the steady state for that configuration, whereas 18,000/s was merely burst.

To pinpoint the cause, check:

- Did storage write latency climb right when throughput dropped?
- Did log flush latency or data-file write latency rise?
- Did dirty pages or checkpoint backlogs accumulate prior to minute 5?
- Did SSD write caches exhaust or devices hit thermal throttling?
- Did CPU have spare headroom or saturate?
- Did lock waits, latch waits, or connection queues grow?
- Did replication lag climb alongside log generation?

Do not blame storage from a single latency column alone. Separate log files from data files, inspect I/O types, queue depths, and database wait events.

## 20. Common Mistakes

- **Running overly short benchmarks:** results mostly reflect initial buffers/caches and miss checkpoints or cache exhaustion.
- **Counting submitted requests instead of committed transactions:** requests may still sit queued, fail, or lack durable acknowledgement.
- **Comparing mismatched durability configs:** higher throughput may come solely from weakening data safety guarantees.
- **Measuring only small-row INSERTs:** misses random `UPDATE`s, index maintenance, FKs, triggers, and realistic transactions.
- **Using tiny datasets:** warm caches and small indexes yield unrealistic locality compared to mature systems.
- **Ignoring checkpoints and dirty pages:** fast log flushes do not guarantee data page writers keep up.
- **Reporting only mean throughput:** high initial bursts mask rising p95/p99 and falling sustained throughput.
- **Ignoring replication:** primary writes may run fast while replicas fall continuously behind.
- **Increasing batch sizes without limit:** huge transactions inflate lock duration, log bursts, and rollback costs.
- **Blaming SSDs without checking waits:** CPU, locks, latches, connection pools, or log settings may be the true bottleneck.
- **Running multiple benchmarks concurrently:** tests contend for the same storage and invalidate comparisons.
- **Skipping post-test data verification:** high throughput is meaningless if row counts or business state are wrong.

## 21. Pre-Publication Write Capacity Checklist

- [ ] Workload matches production `INSERT`/`UPDATE`/`DELETE` mix, row width, and indexes.
- [ ] Durability and commit acknowledgement match target configuration.
- [ ] Benchmark runs long enough to observe multiple flush/checkpoint cycles.
- [ ] Separated warm-up, burst, sustained load, and drain phases.
- [ ] Throughput calculated strictly from successfully committed transactions/rows.
- [ ] Measured commit p50/p95/p99 and transaction duration.
- [ ] Tracked WAL/redo/log generation and flush latency.
- [ ] Tracked dirty pages, checkpoints, and data-file writes.
- [ ] Tracked storage latency, queue depth, IOPS, and throughput.
- [ ] Checked CPU, memory, lock/latch contention, and connection pools.
- [ ] Checked replication lag and backlog after stopping load.
- [ ] Verified data, transaction counts, and constraints post-benchmark.
- [ ] Repeated runs and documented variance across trials.
- [ ] Report clearly separates burst throughput from sustained throughput.

## Conclusion

Write speeds during the first few seconds can be propped up by the buffer pool, log buffer, group commit, and storage write caches. Once dirty pages, checkpoints, log flushes, and hardware limits take over, throughput settles down to its long-term sustainable rate. Measure on representative workloads and datasets, keep durability requirements intact, run long enough to span background write cycles, sample metrics over time, and compute throughput from committed transactions. Analyzing commit latency, WAL/redo, checkpoints, data I/O, queues, contention, and replication together reveals true sustained write capacity and real bottlenecks.
