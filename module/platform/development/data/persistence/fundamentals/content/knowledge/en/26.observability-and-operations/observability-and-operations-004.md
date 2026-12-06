# Tracking Storage Capacity, Growth Rate, and Remaining Headroom

In the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a Java system must not only write data accurately inside each transaction—it must also **sustain the ability to write, read, recover, and scale over time**. A database can run smoothly with low latency today and stop accepting writes next week because disk space, WAL, temporary files, or connection capacity ran out. Such failures go unnoticed if dashboards monitor only CPU and SQL duration.

The topic **"Tracking storage capacity, growth rate, and remaining headroom"** answers three groups of questions: **how much is currently used**, **by what mechanism is it growing or shrinking**, and **how much time or margin remains before a limit becomes an outage risk**. Answering these requires combining metrics from the Java application, DBMS, operating system, storage layer, backup system, and distributed components.

The most important distinction: **logical data size, database file size, and free device space are not the same quantity**. Likewise, "30% disk free" does not guarantee enough headroom for an index build, failover, restore, or marketing campaign causing order spikes. This lesson builds meaningful measurements, forecasts with explicit assumptions, time-to-threshold alerts, and runbooks that never compromise data durability.

## 1. Start from Operational Questions, Not a Random Chart

Suppose a Java order service uses PostgreSQL. Today the API has good p95 latency and all SQL queries run cleanly. However:

- An events table grows rapidly because each order emits many records.
- A newly added index for search increases storage footprint.
- WAL archiving lags whenever object storage flickers.
- A replication slot stops being consumed, retaining WAL.
- Large amounts of logically deleted data have not reduced file sizes on disk.
- Connection pools across multiple pods simultaneously approach PostgreSQL's `max_connections` limit.

A "database CPU 25%" dashboard detects none of these risks. Define **capacity signals** around concrete operational questions:

| Operator question | Metrics / evidence to check | Consequence if ignored |
| --- | --- | --- |
| How much room remains to write data? | Real available space on each filesystem/volume, quotas, and autoscaling ceiling. | Write failures, WAL/checkpoint errors, downtime. |
| How fast is business data growing? | DB/table/index sizes over time, row counts, and write throughput. | Mispredicting the date limits are hit. |
| Is WAL accumulating abnormally? | WAL size/age, archive backlog, replication slots, replica lag. | Disk fills even while table sizes barely grow. |
| Is there enough RAM/CPU/I/O for future load? | CPU, RSS, buffer hits, IOPS/throughput/latency, queues/waits. | p95/p99 spikes before disk fills up. |
| How many connections remain? | DB active/idle, pool pending, DB limit, and total app replicas. | Connection storms, rejected connections. |
| Are backups and restores within infrastructure capacity? | Backup size, backup/restore duration, WAL retention, measured RPO/RTO. | Backups exist but cannot be restored in time. |
| Did charts shift from workload or an incident? | Deployments, migrations, bulk jobs, vacuum, index builds, failovers, traffic spikes. | Fixing the wrong cause and increasing risk. |

Never pick a single "% disk used" figure and treat it as the entire capacity problem.

## 2. Storage Layers That Must Be Distinguished

A typical write path:

```text
HTTP / Message
      |
      v
Java Service --Connection pool---> PostgreSQL
      |                               |
      |                               +-- Table heap / TOAST
      |                               +-- Index / materialized view
      |                               +-- WAL / checkpoints
      |                               +-- Temp files / sort / hash
      |                               +-- Catalog / metadata
      |                               |
      |                               v
      |                       Filesystem / Volume / Quota
      |
      +-- Cache (JVM/Redis)   +-- WAL archive / backup storage
      +-- Logs/traces         +-- Replica / DR region
```

Each layer has distinct units, retention policies, and limits:

| Layer | Space accounted for | Typical growth sources |
| --- | --- | --- |
| **Tables and TOAST** | Data stored in PostgreSQL relations. | New rows, updates creating row versions, large values. |
| **Indexes** | Search structures on tables and auxiliary indexes. | New records, new indexes, fragmentation. |
| **WAL on primary** | Recovery/replication logs in `pg_wal`. | Write volume, checkpoints, archiving/slots retaining WAL. |
| **Temporary files** | Sorts, hashes, SQL operations spilling to disk. | Large queries, insufficient `work_mem`/poor plans. |
| **Backups and WAL archive** | Copies and recovery logs in external store. | Backup frequency, retention, data churn rate. |
| **Caches** | RAM/disk of Redis, JVM, or DB buffers. | Hot key sets, TTLs, session counts, mapped data. |
| **Application logs** | Logs/traces, audits, diagnostic files. | Traffic growth, repeated errors, verbose SQL logging enabled. |
| **Memory/CPU/connections** | Processing resources, not data-file size. | Request growth, heavy queries, scaling pods/pools. |

In systems using multiple tablespaces or volumes, tables/indexes may sit on one device while WAL, logs, or backups sit on another. **Whichever disk fills first triggers the outage**; you cannot add free space across separate devices and treat them as a shared pool.

## 3. Logical Size and Physical Size Do Not Grow Identically

A 100-million-row table does not necessarily occupy the same file size at two points in time or on two clusters. Size depends on:

1. Row width, column widths, `NULL` values, and TOAST usage.
2. Number/types of indexes and key sizes.
3. Update/delete churn and old row versions retained under MVCC.
4. Vacuum effectiveness, page reuse, free space, and fragmentation.
5. Fillfactor, insert/update patterns, partitioning, and engine version.
6. Compression, filesystem/volume layout, snapshots, and infrastructure provisioning.

For instance, if one million `UPDATE`s hit existing rows daily, **live row counts** barely change while the database still creates new row/index versions depending on the update pattern. Autovacuum reclaims space for **reuse inside the relation**, usually without shrinking the file on the filesystem immediately. A "0% row growth" chart does not prove physical storage is flat.

Conversely, deleting millions of rows does not guarantee the filesystem immediately gains gigabytes of free space. Track **both file sizes and storage-layer capacity**, not just row counts.

## 4. PostgreSQL: Measuring Database and Large Table Sizes

PostgreSQL provides byte-level sizing functions. Example:

```sql
-- Total size of the current database.
SELECT current_database() AS database_name,
       pg_database_size(current_database()) AS size_bytes,
       pg_size_pretty(pg_database_size(current_database())) AS size_display;
```

Largest tables by footprint:

```sql
SELECT
    schemaname,
    relname AS table_name,
    pg_relation_size(relid) AS table_main_bytes,
    pg_table_size(relid) AS table_with_toast_bytes,
    pg_indexes_size(relid) AS indexes_bytes,
    pg_total_relation_size(relid) AS total_bytes,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_display
FROM pg_stat_user_tables
ORDER BY total_bytes DESC
LIMIT 30;
```

Here:

- `pg_relation_size` by default reports the **main fork** of the relation, not heap + indexes + TOAST combined.
- `pg_table_size` measures the table plus associated parts per PostgreSQL's definition, including TOAST (if present) while **excluding regular indexes on the table**.
- `pg_indexes_size` reflects the size of associated indexes.
- `pg_total_relation_size` combines table, indexes, and associated components per PostgreSQL's definition.
- `pg_stat_user_tables` primarily lists user relations; for partitioned tables, inspect **physical leaf partitions**. A parent partitioned table's size does not automatically equal the sum of all child partitions.

**Caution:** these sizing functions reflect files PostgreSQL accounts for at object/database scope. They **do not return real filesystem free space**, and omit external WAL/archives, OS logs, backups, or volume blocks pinned by snapshots.

### Reading Sizes Over Time

To measure growth, sample periodically and persist time series outside a single point-in-time query:

```text
2026-11-20 00:00Z: orders total = 210 GiB
2026-11-21 00:00Z: orders total = 219 GiB
2026-11-22 00:00Z: orders total = 228 GiB

Observed average growth: ~9 GiB/day over 2 days.
```

These numbers are **illustrative**. Two days of data cannot prove 9 GiB/day holds for 6 months. Account for weekend cycles, month-end batches, index builds, backfills, and retention changes.

## 5. Free Space Must Come from the Filesystem, Volume, or Provider Layer

A dangerous mistake is computing:

```text
free_space = provisioned_volume_size - pg_database_size(...)
```

That formula is routinely **wrong** because the filesystem also holds WAL, logs, other databases, temp files, metadata, and files outside `pg_database_size`. Furthermore, tablespaces may live on separate volumes, and filesystems have reserved blocks, quotas, or thin-provisioning semantics.

Free space metrics must come from:

- OS/host metrics: `node_filesystem_avail_bytes`, `node_filesystem_size_bytes`, or equivalent.
- Volume/bucket metrics from your cloud provider or managed DB, including quotas and autoscaling ceilings.
- Filesystem and mountpoint metrics for actual mounts hosting `PGDATA`, `pg_wal`, tablespaces, temp, and logs.
- For containers/Kubernetes: PersistentVolume/StorageClass limits and policies—never confuse the container's root filesystem with the data PV.

On an authorized Linux host, illustrative checks:

```bash
# Use only on systems you are authorized to operate.
df -h /var/lib/postgresql/data
df -i /var/lib/postgresql/data
```

`df -h` reports block usage per filesystem; `df -i` checks inodes (which can exhaust even with GiB free, depending on filesystem). If `pg_wal` or a tablespace uses a separate mount, check that specific mount. On managed DBs without shell access, use provider metrics.

**Distinction:** available bytes, free bytes, usable quota, and remaining autoscale headroom can differ; alert on whichever metric determines whether the database process can **still write files**.

## 6. Monitoring WAL, Checkpoints, and Log-Retention Incidents

PostgreSQL uses **write-ahead logs (WAL)** for durability, recovery, and replication. WAL grows from writes and maintenance; WAL generation rate **does not equal table size growth rate**.

Situations causing WAL accumulation:

- A replication slot is unconsumed, forcing WAL retention.
- WAL archiving fails or runs slowly, leaving ready WAL segments unarchived/unreleased per policy.
- Replica lag or heavy write bursts create a backlog.
- Checkpoints, full-page writes, and bulk operations increase WAL generation.
- Retention settings, slot/archiving misconfigurations, network outages, or slow storage.

Checking archiver status:

```sql
SELECT archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time,
       stats_reset
FROM pg_stat_archiver;
```

Checking replication slots and **estimating WAL generated since each slot's restart position**:

```sql
SELECT
    slot_name,
    slot_type,
    active,
    database,
    restart_lsn,
    pg_size_pretty(
        GREATEST(
            pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn),
            0
        )::bigint
    ) AS wal_since_restart_lsn
FROM pg_replication_slots
WHERE restart_lsn IS NOT NULL
ORDER BY pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) DESC;
```

**Do not interpret the last column as the exact physical bytes of WAL on disk caused solely by that slot.** It is an estimated LSN distance that may not reflect segmentation, retention shared across multiple slots, archiving, slot size limits, or total physical files in `pg_wal`. To assess disk-full risk, measure **actual WAL mount capacity**.

### Never Intervene by Manually Deleting WAL

**Never delete files in `pg_wal` to free disk space.** Doing so can break crash recovery, replicas, or PITR. Remediation depends on root cause: inspect the archive destination, repair the consumer, restore replication, or adjust retention/slots per runbook with impact assessment. Dropping a replication slot can also force replicas/consumers to resync from scratch; require approval and a resync plan.

## 7. Tracking Tablespaces, Indexes, TOAST, and Partitions

Database size can grow in objects rarely visible at the API layer:

- New indexes or index bloat from updates.
- Tables with large JSONB/text columns spilling data into TOAST.
- Old partitions not yet dropped per retention schedule.
- Refreshed or growing materialized views.
- Ever-growing audit, inbox, outbox, and event tables.
- Temporary relations and concurrent index builds during migrations.

Checking tablespace sizes:

```sql
SELECT spcname,
       pg_tablespace_size(oid) AS size_bytes,
       pg_size_pretty(pg_tablespace_size(oid)) AS size_display
FROM pg_tablespace
ORDER BY size_bytes DESC;
```

This reports tablespace content size as PostgreSQL accounts for it, **not the capacity or available bytes of the underlying volume**. When comparing against filesystem metrics, map each tablespace to its exact mountpoint.

To inspect large partitions, query the partition tree metadata and measure actual **leaf relations**. Never blindly sum parent tables alongside leaves (especially since partitioned parent tables normally hold no heap data) or mix differing inclusion rules for TOAST and indexes.

### Index Space Is Not "Wasted Data"

A 100 GiB index may be essential for low query p99; dropping it carelessly spikes CPU/I/O, latency, or lock contention. Before removing indexes, review query plans, read/write workloads, index usage stats, unique constraints, and maintenance costs.

Adding indexes isn't free either: besides steady-state space, index creation requires **peak temporary space**, WAL, and I/O bandwidth. Every large migration must verify headroom beforehand.

## 8. MVCC, Dead Tuples, and Bloat: Why Deleting Rows Does Not Free Disk Immediately

PostgreSQL uses MVCC. On `UPDATE` or `DELETE`, old row versions do not vanish from data files immediately; vacuum handles reclaiming reusable space under MVCC visibility rules.

Useful statistics:

```sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 30;
```

**`n_live_tup` and `n_dead_tup` are statistical estimates**, not an exact byte measurement of bloat. Interpret high `n_dead_tup` alongside update/delete rates, vacuum timestamps, long transactions, replication/retention settings, and relation page counts.

Key points:

1. Regular `VACUUM` generally enables **space reuse inside the relation** rather than returning gigabytes to the OS.
2. Long-running transactions or old horizon holders can block MVCC cleanup.
3. `VACUUM FULL` or table-rewriting operations can shrink physical files, but incur heavy locks, I/O, WAL, and **require free disk space to build the new copy**.
4. `REINDEX` can also demand extra space, making it unsuitable when disk is near 100%.
5. Deleting data outside approved retention rules can violate legal or audit compliance.

**Common mistake:** "Disk is nearly full—run `VACUUM FULL` across the whole DB immediately." That can worsen the outage. First determine which object grew and whether sufficient maintenance headroom exists.

## 9. Do Not Overlook Temporary Files and Burst Workloads

An analytical query or large sort can spill temporary files to disk. Temp usage can spike abruptly and disappear once the query finishes, meaning daily sampling misses it completely.

In PostgreSQL, inspect database-level cumulative temp counters:

```sql
SELECT
    datname,
    temp_files,
    temp_bytes,
    pg_size_pretty(temp_bytes) AS temp_bytes_display,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`temp_bytes` is a **cumulative counter of temporary file bytes written**, not the bytes currently occupying disk at this instant. To catch peaks, monitor filesystem/temp-directory metrics at fine intervals, enable temp-file logging per policy, and analyze query plans.

Common causes:

- Large sorts or hash aggregates exceeding available memory.
- Joins missing indexes or skewed data causing disk spills.
- Too many concurrent reporting queries.
- Migrations, index builds, or batches consuming temp space.

Raising `work_mem` globally is not a free fix: it applies **per query operation across multiple concurrent sessions**, so peak RAM consumption can multiply rapidly. Measure workloads, bound concurrency, and change settings methodically.

## 10. Growth Rate: Measure Deltas Over Windows

A single capacity snapshot cannot tell you when you need to scale. Persist time series:

```text
time                 used_bytes   available_bytes   wal_used_bytes
2026-11-19 00:00Z     600 GiB        400 GiB          15 GiB
2026-11-20 00:00Z     611 GiB        389 GiB          16 GiB
2026-11-21 00:00Z     622 GiB        378 GiB          16 GiB
2026-11-22 00:00Z     634 GiB        366 GiB          35 GiB
```

These hypothetical numbers reveal:

- Data is growing ~11–12 GiB/day over the short window.
- WAL jumped 19 GiB in one day; investigate archiving/replication and write bursts.
- Differences between used and available bytes also reflect logs, filesystem overhead, volume quotas, and other files.

Given a series `S(t)` measured in **bytes over the same scope**, average growth over window \(\Delta t\) is:

\[
g_{\text{bytes/day}} = \frac{S(t_2)-S(t_1)}{(t_2-t_1)\ \text{in days}}
\]

When retention or cleanup removes data, `g` may turn negative; verify whether that is expected maintenance or unintended deletion. For capacity forecasting, use **actual volume consumption trends**, not just table growth rates. Logical DB size growing steadily while available bytes drop faster can indicate WAL or backups sharing the same disk.

### Choosing Measurement Windows

- **5–15 minutes:** catch sudden bursts, rapid disk drops, and WAL spikes.
- **24 hours:** capture daily cycles and nightly batches.
- **7–30 days:** assess weekly patterns and sustained growth trends.
- **Quarterly/yearly:** plan budgets, retention policies, and infrastructure expansion.

These intervals are **workload-based guidelines**, not rigid rules. Large catalog queries can run less frequently to save overhead; filesystem free space and alerts must sample fast enough relative to how quickly the disk could fill.

## 11. Forecasting Time-to-Threshold and Reserving Safety Margin

A simple linear forecast when growth is roughly steady:

\[
\text{days to threshold} = \frac{\text{available space}-\text{safety reserve}}{\text{growth rate in GiB/day}}
\]

Use this formula only when growth rate is positive and **units, filesystem scope, and thresholds** are aligned.

Illustrative example:

**A volume has 1,000 GiB usable capacity**, with 620 GiB used and 380 GiB available. The team reserves a **100 GiB safety buffer** for peak WAL, maintenance, and operations. Usage is growing at **12 GiB/day**.

```text
Managed capacity:             1,000 GiB
Used:                           620 GiB
Available:                      380 GiB
Safety reserve:                 100 GiB
Consumable headroom:            280 GiB
Expected growth:                 12 GiB/day

Days to safety threshold = 280 / 12 ≈ 23.3 days
```

This **does not mean the disk will fill in exactly 23.3 days**. It estimates time to the safety buffer assuming constant growth. If traffic doubles, WAL backs up, or maintenance creates temp files, time shrinks.

Conversely, if a volume has 380 GiB free but autoscaling storage has a hard ceiling or takes days to expand, track the **decision lead time** well before the threshold date.

### Multi-Scenario Forecasting

| Scenario | Assumed growth rate | Days to 100 GiB reserve in example |
| --- | ---: | ---: |
| Low | 8 GiB/day | 35 days |
| Baseline | 12 GiB/day | 23.3 days |
| High | 20 GiB/day | 14 days |
| Step spike | +80 GiB today, then 12 GiB/day | ~16.7 days |

These day counts are **hypothetical calculations**, not measurements of a real production cluster. Using multiple scenarios helps teams act before running out of lead time to provision storage, raise quotas, or migrate data.

## 12. Do Not Ignore Seasonality and Architectural Changes

A straight-line trend fails when:

- Weekend, month-end, or quarter-end traffic differs from weekdays.
- Sales campaigns cause order and log spikes.
- Backfill migrations add 40% more data or build large indexes.
- Weekly retention jobs drop space in steps.
- Sharding or partitioning moves data to new volumes.
- Compression, schema changes, or TOAST alter bytes per record.
- WAL archiving or replication changes increase log retention.

A good forecast annotates **change milestones**: version deploys, new indexes, cleanup schedules, and expected customer growth. After major architectural changes, **re-baseline** rather than treating historical growth rates as permanent truth.

You can use percentiles of daily growth, multi-window linear regression, or seasonal models. Even sophisticated models still require clean input data and **explicitly stated limits**.

Forecast charts should display **uncertainty bands**, not a single exact date. Distinguish "reaching 80% used", "reaching safety reserve", "reaching hard quota", and "reaching autoscaling ceiling".

## 13. Headroom Is More Than Free Disk Space

A database can lose capacity before disk fills up:

| Resource | Units / metrics | Limit that can be hit | Typical impact |
| --- | --- | --- | --- |
| Disk / data volume | available bytes, inodes, quota. | Quota / volume / filesystem limit. | Cannot extend files or write new rows. |
| WAL volume / archive | WAL bytes, archive rate, retention. | Disk, archive quota, lag. | Commits or replication endangered. |
| CPU | utilization, run queue, CPU throttling. | CPU cores / throttling. | Query and commit latency spike. |
| RAM | RSS, available memory, cache, swap. | RAM / cgroup limit. | OOM kills, swapping, severe slowdowns. |
| Storage I/O | IOPS, throughput, latency, queue depth. | Volume / device limits. | Slow queries, WAL `fsync`, and checkpoints. |
| DB connections | session count, active/idle, waiting. | `max_connections` and reserved slots. | New connections rejected. |
| Connection pool | active, idle, pending, acquire latency. | Pool size and instance count. | Requests queue or time out. |
| Transaction ID / maintenance | `age(datfrozenxid)`, vacuum progress. | Wraparound protection limit. | Risk of write refusal if maintenance falls behind. |
| Replication lag | lag bytes/time, slot lag. | Max lag per product/retention. | Stale reads or WAL retention buildup. |
| Backup / restore | backup time, size, restore speed. | RTO, bandwidth, DR capacity. | Unable to recover within objective. |

**Capacity means sustaining SLOs and data guarantees under load**, not just disk utilization. Adding disk space will not fix saturated CPU; enlarging connection pools will not fix lock contention.

## 14. Connections: Account for Multiple Pods and Rollout Surges

In Java, each instance typically runs a connection pool such as HikariCP. With `N` pods each allowing up to `P` connections, theoretical demand reaches:

\[
\text{application connection budget} = N \times P
\]

For example, 12 pods with max 20 connections each can demand **240 connections**, before counting workers, reports, migrations, admin tasks, and reserved slots. During rolling deployments, old and new pods **overlap simultaneously**, creating temporary connection surges.

Checking PostgreSQL side:

```sql
SHOW max_connections;

SELECT
    state,
    COUNT(*) AS sessions
FROM pg_stat_activity
GROUP BY state
ORDER BY sessions DESC;

SELECT application_name,
       usename,
       COUNT(*) AS sessions
FROM pg_stat_activity
GROUP BY application_name, usename
ORDER BY sessions DESC
LIMIT 30;
```

Interpret session groups carefully: `idle` sessions still occupy a connection slot, `idle in transaction` sessions may also pin transactions/snapshots/locks, and `active` sessions might be waiting on I/O or locks rather than burning CPU.

Never subtract current sessions from `max_connections` and assume all remaining slots are available to application roles. PostgreSQL reserves connections for superusers/privileged roles depending on version and config, and connection poolers like PgBouncer decouple client sessions from backend connections.

### When Pools Near Saturation

Before raising `maximumPoolSize`, ask: do requests have N+1 queries? Do transactions hold connections during HTTP calls? Are there lock waits? Is DB CPU/I/O already saturated? Overly large pools often just move the **queue inside the database** instead of increasing throughput.

## 15. CPU, RAM, and I/O: Knowing Which Resource Is Scarce

### CPU

High CPU can stem from poor query plans, sorts/hashes, excessive tiny SQL calls, JSON processing, autovacuum, or replication. Measure:

- Process and host/cgroup CPU usage.
- SQL duration, execution counts, and query plans.
- Container CPU throttling.
- Queue depth and p95/p99 as load increases.

### RAM

RAM serves shared buffers, OS page cache, backend memory, sorts/hashes, connections, and other processes. **Do not add memory settings as if every component always consumes a fixed peak simultaneously**, yet never ignore peak memory when many sessions allocate temporary work memory concurrently.

For example, PostgreSQL `shared_buffers` and `work_mem` work differently: one is a shared memory pool, while the other applies per query operator across concurrent sessions. Raising `work_mem` without bounding concurrency can push peak RSS past physical RAM.

### I/O

I/O is frequently the decisive persistence bottleneck. Distinguish:

- **IOPS:** I/O operations per second.
- **Throughput:** bytes per second.
- **Latency:** time to complete each I/O operation.
- **Queue depth / wait:** requests queued at the device.
- **WAL `fsync` / checkpoints:** durable writes tied to commits and recovery.

A device with 30% free space can still stall transactions if IOPS are maxed out. Similarly, a high buffer hit ratio does not eliminate WAL `fsync` or query CPU costs.

## 16. Monitoring Transaction ID Age and Autovacuum Health

In PostgreSQL, capacity tracking **cannot be separated from housekeeping health**. If vacuum falls behind or long transactions linger, dead tuples accumulate and relation files bloat, alongside transaction ID wraparound risks.

Observational queries:

```sql
SELECT
    datname,
    age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;

SELECT pid,
       usename,
       state,
       xact_start,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 20;
```

`age(datfrozenxid)` is **one signal**; risk assessment depends on configured thresholds, PostgreSQL version, multixact age, and vacuum progress. Never apply one rigid cutoff across every cluster without checking `autovacuum_freeze_max_age` and related settings.

If you spot an extremely old transaction, do not blindly kill it. Determine whether it is a backup, migration, batch job, or user transaction; terminating a session can trigger an expensive rollback or disrupt critical work.

## 17. Java: Sampling DB Size Without Turning Monitoring into Heavy Load

Java applications can expose supplemental persistence boundary metrics. For instance, with Spring JDBC and Micrometer, sample `pg_database_size` on a schedule into a gauge rather than executing SQL on **every Prometheus scrape**:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class DatabaseSizeSampler {
    private final JdbcTemplate jdbc;
    private final AtomicLong lastSizeBytes = new AtomicLong(-1);
    private final AtomicLong lastSuccessEpochSeconds =
            new AtomicLong(0);

    public DatabaseSizeSampler(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        Gauge.builder("persistence.database.size.bytes",
                      lastSizeBytes, AtomicLong::get)
             .register(registry);
        Gauge.builder("persistence.database.size.sample_epoch_seconds",
                      lastSuccessEpochSeconds, AtomicLong::get)
             .register(registry);
    }

    @Scheduled(fixedDelayString = "${monitoring.db-size-delay-ms:300000}")
    public void sample() {
        Long bytes = jdbc.queryForObject(
            "SELECT pg_database_size(current_database())",
            Long.class
        );
        if (bytes == null || bytes < 0) {
            throw new IllegalStateException("Invalid DB size sample");
        }
        lastSizeBytes.set(bytes);
        lastSuccessEpochSeconds.set(
            java.time.Instant.now().getEpochSecond()
        );
    }
}
```

This illustrative code assumes Spring Scheduling is enabled (e.g., `@EnableScheduling`), with Micrometer and a PostgreSQL datasource configured. The initial value `-1` marks an **unsampled state**; dashboards must treat it as unknown rather than "negative capacity". When the query fails, monitoring must track failures and sample staleness—a stale metric **does not mean the DB is healthy**. In multi-pod deployments, having every pod query DB size every 5 minutes causes duplicate queries; prefer a centralized collector or coordinated polling.

**What Java cannot infer from `pg_database_size`:** available bytes on the underlying volume, WAL size on another mount, real quotas, and cloud autoscale limits. Those must come from OS, provider, or storage monitoring.

### What Should Be Instrumented in the Application?

- HikariCP: active/idle/pending, connection borrow times, timeouts.
- JDBC/ORM: SQL duration, SQL calls/request, retries, commits/rollbacks/errors.
- Application: requests/s, read/write ratio, batch sizes, pending events/outbox depth.
- Business: orders, rows written, average payload sizes, or attachment counts.
- Deployment/migration annotations to explain inflection points in growth curves.

Never put `customerId`, `requestId`, or verbatim SQL into metric labels, as cardinality will explode and data can leak. Use stable metrics with controlled labels like environment, service, cluster, and database.

## 18. Prometheus/Grafana: Combining App, DB, and Filesystem Metrics

In Prometheus-based stacks, inspect filesystem capacity via node exporter or equivalent metrics. Illustrative query for the target mount:

```promql
node_filesystem_avail_bytes{
  instance="db-node-1",
  mountpoint="/var/lib/postgresql/data"
}
```

Percentage of available capacity remaining:

```promql
100 *
node_filesystem_avail_bytes{
  instance="db-node-1", mountpoint="/var/lib/postgresql/data"
}
/
node_filesystem_size_bytes{
  instance="db-node-1", mountpoint="/var/lib/postgresql/data"
}
```

This example assumes both series share **matching label sets** and the exact mountpoint. In environments with multiple labels, virtual filesystems, or bind mounts, filter/join carefully so duplicate mounts are not double-counted as separate volumes. On managed DBs, use provider metrics instead of assuming node exporter exists.

### Looking at Time Trends

An expression like:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    instance="db-node-1",
    mountpoint="/var/lib/postgresql/data"
  }[7d],
  24 * 3600
)
```

estimates available bytes **24 hours ahead** using linear regression over seven days of history. It **cannot anticipate** scheduled `VACUUM FULL` runs, huge rollbacks, disk expansions, or daily retention drops—treat it as a forecasting signal, not certainty.

To alert against a safety reserve, compare the prediction against a byte threshold calibrated to that volume. Also alert on **rapid drop rates** even when total free space seems high, to catch runaway WAL or temp files early.

### Multi-Layer Dashboard Example

| Panel | Scope | Question answered |
| --- | --- | --- |
| Available GiB / % per mount | Filesystem/volume. | Which volume is at risk of filling first? |
| DB size, top 20 tables/indexes | PostgreSQL. | Which objects drive long-term growth? |
| WAL generation/retention/archiver failures | PostgreSQL + storage. | Is log retention piling up abnormally? |
| Temp bytes delta, temp file spikes | PostgreSQL + filesystem. | Which queries are spilling to disk? |
| Connection pool + DB sessions | Java + PostgreSQL. | Is connection headroom sufficient? |
| IOPS, latency, CPU, memory | Host/provider. | Will processing resources run out before disk? |
| Backup size/duration and DR restore time | Backup platform. | Can RPO/RTO still be met as data grows? |
| Forecast / days-to-safety-threshold | Time-series data. | When must we act? |

**Never combine metrics of mismatched scope in one arithmetic expression without explanation.** For example, a single database's size cannot be subtracted from a shared multi-database cluster disk to represent "database free space".

## 19. Designing Actionable Time-Remaining Alerts

Good alerts specify **who must act and how much time remains before impact**, rather than just firing on a raw high percentage.

Illustrative policy:

| Condition | Response level | Action |
| --- | --- | --- |
| Forecast hits safety reserve within 30 days | Planning / ticket. | Review growth trend, capacity budget, retention, and roadmap. |
| Forecast hits reserve within 14 days | Proactive alert. | Prepare storage expansion plan and change approvals. |
| Forecast hits reserve within 7 days | High-priority operational alert. | Schedule expansion, re-measure, and prepare contingencies. |
| Available space drops sharply within 15 minutes | Incident alert. | Check WAL, temp files, backups/logs, migrations, and runaway processes. |
| Continuous archive failures or rising slot lag | Data-recoverability alert. | Investigate archiver/consumer; monitor WAL disk and RPO. |
| Rising pool pending and query latency | Capacity/performance alert. | Check N+1 queries, locks, pools, and server CPU/I/O. |
| Size/telemetry sampling stops reporting | Observability-loss alert. | Inspect exporter/credentials; never assume healthy. |

These 30/14/7-day marks are **examples**, not universal rules. One platform may resize volumes in minutes; another may need two weeks for procurement, replica sync, or change windows. Alert lead times must cover **execution time + testing time + safety margin**.

### Reducing False Alarms

- Use windows long enough to avoid single-sample spikes.
- Separate sudden growth-rate alerts from long-term forecasts.
- Account for time-series resets, missing metrics, and recently expanded volumes.
- Attach clear owner and runbook links instead of generic `DiskUsageHigh` titles.
- Avoid duplicate alerts for one root cause (e.g., table, DB, and WAL all paging during one known migration).

**Never silence long-term growth alerts just because disk is 25% free today.** Under high write growth, 25% may not cover a single major event.

## 20. Data Retention, Archival, and Partitioning: Controlled Growth Reduction

Sustainable scaling relies on data lifecycle management:

- Retain core transactional data per business and legal policies.
- Move aging audit/log/event records to cold storage where permitted.
- Partition large tables by time or suitable keys to enable partition drops/archival.
- Apply retention to inbox/outbox, events, and job histories **only after confirming they are no longer needed for retries or reconciliation**.
- Bound payload sizes; avoid storing unnecessary JSON/blobs in hot tables.
- Audit redundant or unused indexes before proposing removals.

### Caution with Outbox and Idempotency Tables

Purging idempotency records too early can allow a replayed old request to **execute its business effect a second time**. Similarly, deleting unpublished outbox rows, unprocessed inbox rows, or unacknowledged events breaks recoverability.

Retention cannot rely solely on "is this table 60 days old?"—it must also reflect:

1. Retry windows and maximum late-message arrival bounds.
2. Audit, billing, legal, and customer support requirements.
3. Reconciliation needs after commit ACK losses.
4. Backup/PITR and data destruction policies.
5. Consumer, replication, and downstream progress.

**Reclaiming storage by destroying transaction outcome evidence is not a safe optimization.**

## 21. Planning for Migrations, Maintenance, and Peak Footprints

Never size capacity solely for steady-state usage. Maintenance operations often require **concurrent extra space**:

| Operation | Peak spike risk | What to verify |
| --- | --- | --- |
| `CREATE INDEX` or reindex | New index, WAL, sort temp files, I/O contention. | Headroom, locks, version/options, duration. |
| Adding column with large backfill | Row versions, WAL, bloat, and replication lag. | Batching, throttling, rollback, and slot lag. |
| `VACUUM FULL` or table rewrite | New copy exists alongside old file during rewrite. | Free space, locks, outage budget. |
| Column type change requiring rewrite | New files/indexes and WAL. | Rolling deployment compatibility and rollback path. |
| Restoring a large database | Data + indexes/temp/WAL and system files. | DR volume size, RTO, and network bandwidth. |
| Adding a replica | Full base data copy plus WAL catch-up. | Storage, bandwidth, slots, and failover readiness. |
| Running large reports | Temporary files and memory. | Query plans, concurrency, and quotas. |

**Capacity plans must include peak headroom**, not just steady daily growth. On autoscaling storage, verify expansion speed and confirm you are nowhere near the **configured ceiling**; never assume infinite automatic scaling.

## 22. Runbook When a Volume Approaches Full

When space nears critical thresholds, prioritize **preserving data integrity and recoverability**.

**Step 1 — Confirm the signal:** which metric rose? Which mount is filling? Check for metric bugs or mislabeled mounts. Separate data volumes, WAL, temp, backups, and OS logs.

**Step 2 — Measure rate and time remaining:** available bytes, drop rate over the last 5–15 minutes, safety reserve, and estimated time until writes fail.

**Step 3 — Find the immediate cause:** recent deploy, index build, batch, query temp spill, replication slot, failing archive, long transaction, or misdirected backup/job output.

**Step 4 — Take safe mitigations:** expand the volume via approved procedures, pause non-essential write jobs if approved, fix archivers/consumers, or clean logs/files **verified safe to delete**.

**Step 5 — Protect recovery:** never manually delete WAL, never drop slots without knowing consumer/replica needs, never delete backups needed for retention, and never purge uncertain idempotency/outbox records.

**Step 6 — Monitor aftermath:** connections, locks, WAL archive, replica lag, p95/p99, backup status, consistency, and recovery capability.

**Step 7 — Document outcome:** root cause, before/after measurements, retention/capacity updates, and scheduled restore drills.

### Actions You Must Not Use as Blind "Firefighting"

- Manually deleting files inside PostgreSQL's data directory or `pg_wal`.
- Running database-wide `VACUUM FULL` when disk is tight or locks haven't been assessed.
- Dropping replication slots solely because `restart_lsn` looks old.
- Running `TRUNCATE` on audit, outbox, ledger, or idempotency tables just to free space.
- Increasing pools/concurrency to "push work through faster" while the DB is bottlenecked.
- Deleting backups or decryption keys without verifying retention and RPO.

High-privilege actions must follow tested runbooks with state verification and proper approval. A capacity incident can rapidly turn into a **data loss** incident if mishandled.

## 23. Capacity Sizing for Backups and Disaster Recovery

Primary data doubling from 1 TiB to 2 TiB affects more than primary disk:

- Longer backup upload times to object storage.
- Larger retained backup storage footprint across retention windows.
- Longer restore, index rebuild, and WAL replay times.
- DR regions potentially running out of space or IOPS.
- Higher WAL archive volume and cross-region transfer costs.
- Previously achieved RTO targets becoming unreachable.

Accordingly, capacity dashboards should track:

| Metric | Why it is needed |
| --- | --- |
| Latest backup size and trend | Budget backup repository, retention, and cost. |
| Backup duration | Detect lengthening backup windows. |
| WAL archive backlog and freshness | Assess risk of missing RPO. |
| Restore drill duration and throughput | Measure realistic RTO. |
| DR storage headroom | Ensure enough capacity if primary region fails. |
| Age of last restore drill | Know how fresh recovery evidence is. |
| KMS/key accessibility in DR | Avoid having intact backups that cannot be decrypted. |

**A backup with matching checksums does not prove a 60-minute restore.** Capacity planning must include real restore drills covering provisioning, download, replay, validation, and cutover against RTO commitments.

## 24. Capacity by Tenant, Service, and Cost Attribution

In shared databases, growth is rarely uniform:

- One tenant stores massive files/blobs.
- One API adds an index or JSON column.
- One reporting job generates heavy temporary results.
- One service keeps events longer than others.

Systems need **attribution** without exposing sensitive data:

- Assign ownership at database, schema, partition, or object level.
- In multi-tenant datasets, measure estimated rows/bytes per tenant **at authorized aggregate levels**, never adding raw tenant IDs to public high-cardinality metric labels.
- Enforce business quotas or admission controls where appropriate.
- Separate **storage costs for primary data, indexes, WAL, backups, replicas, and network**.
- Design chargeback/showback around clear measurement rules; shared index/heap overhead cannot always be apportioned cleanly per tenant.

A business-driven forecast model:

```text
new orders/day
  × average storage bytes per order (data + index + audit)
  × retention / update-churn multiplier
  + query-serving overhead and safety buffer
```

This is an estimation model and must be calibrated against **measured relation/volume sizes**, because MVCC, indexes, fillfactor, compression, and WAL do not scale linearly with order count alone.

## 25. Testing Alerts and Growth Scenarios

Monitoring must be tested, not merely configured:

| Isolated test scenario | Expected outcome |
| --- | --- |
| Generate data at a controlled rate | Metrics rise; forecast updates; alert fires at threshold. |
| Spike WAL while table size stays flat | WAL/storage alert triggers before disk fills. |
| Temporarily break archiving | Error/backlog metrics rise with runbook link; no manual WAL deletion. |
| Stop consuming a replication slot | LSN lag/retention and associated volume alerts fire. |
| Run query causing large temp spill | Short-term capacity alert and temp metrics record spike. |
| Disconnect collector | System flags telemetry stale/missing instead of showing false green. |
| Expand volume | Forecast resets baseline and detects new capacity. |
| Run retention cleanup job | Valid space drop distinguished from abnormal deletion. |
| Double pod count during rolling deploy | Connection budget remains within DB limits under real load. |
| Simulate restore of doubled DB size | Verify DR storage and RTO still meet objectives. |

Generate synthetic load/faults only in **authorized test environments**, never deliberately filling production volumes. To test alert rules, inject synthetic time series or replay metrics instead of inducing live outages.

### Capacity Exercise Example

Suppose you observe (hypothetical):

```text
Primary usable data volume: 2 TiB
Available today:            480 GiB
Safety reserve:             160 GiB
7-day growth:               14 GiB/day
Peak growth:                28 GiB/day
Next week's migration:      may need 100 GiB temporary space
Expansion lead time:        10 days including review and rollout
```

Analysis:

1. Headroom above safety reserve: `480 - 160 = 320 GiB`.
2. At 14 GiB/day: `320 / 14 ≈ 22.9 days`.
3. At 28 GiB/day: `320 / 28 ≈ 11.4 days`.
4. If the migration consumes 100 GiB temporarily, usable headroom drops while running, even if reclaimed afterward.
5. With a 10-day expansion lead time, peak growth plus the migration could **exhaust margin**; initiate expansion or reschedule the migration before hitting the limit.

Never treat 22.9 days as a guarantee. Verify per-mount consumption rates, forecast confidence, restore/rollout times, and quota expansion constraints.

## 26. Pre-Release Capacity Checklist

1. **Real space:** Are available bytes/quotas measured on every critical volume/mount, not just `pg_database_size`?
2. **Data growth:** Are time series tracked for DB size, top tables/indexes, partitions, and retention?
3. **WAL:** Could archiving, slots, or replica lag retain WAL longer than expected?
4. **Temp files:** Can queries, batches, or migrations cause temp spills or transient spikes?
5. **MVCC/vacuum:** Are bloat, long transactions, and transaction ID age monitored?
6. **CPU/RAM/I/O:** Is there sufficient headroom at p95/p99 and peak periods?
7. **Connections:** Does total pool capacity across all instances, jobs, and rollout surges fit DB limits?
8. **Forecasts:** Are 7/30-day growth rates, peak scenarios, and uncertainty ranges tracked?
9. **Lead time:** Is storage expansion lead time shorter than time-to-safety-reserve under reasonable worst-case growth?
10. **Migration headroom:** Is there enough room for index builds, table rewrites, WAL, temp files, and rollbacks?
11. **Backup/DR:** Do backup retention, archiving, restore time, and DR storage meet RPO/RTO?
12. **Observability:** Are metrics fresh, properly scoped, and covered by missing-telemetry alerts?
13. **Runbooks:** Are owners, safe/prohibited actions, and escalation criteria documented?
14. **Data safety:** Are retention/deletions approved and safe for idempotency, ledgers, and audit trails?

## 27. Self-Check Questions

**Question 1.** PostgreSQL reports `pg_database_size('shopdb') = 600 GiB` on a 1 TiB volume. Does the database definitely have 424 GiB left for writes?

**No.** The volume may also hold WAL, logs, temp files, other databases, filesystem metadata, quotas, or separate tablespace mounts. Measure real available space on the target mount.

**Question 2.** Tables grow only 1 GiB/day, yet `pg_wal` grew 30 GiB this morning. What should you inspect?

Inspect archiving, replication slots, replica lag, WAL generation rate, and write/migration workloads. Never manually delete WAL files to free space.

**Question 3.** After deleting 10 million rows, `df -h` barely changed. Is the database definitely broken?

**No.** MVCC/vacuum typically frees space for reuse inside the relation without shrinking filesystem files. Check retention, vacuum progress, relation sizes, and bloat.

**Question 4.** A volume has 500 GiB available, grows at 10 GiB/day, and keeps a 200 GiB safety buffer. How many days until reaching the buffer under a linear model?

\((500 - 200) / 10 = 30\) days, **assuming** growth rate and scope stay unchanged. This is not a guaranteed date the disk hits 100%.

**Question 5.** A pool has 20 connections/pod across 15 pods. Why shouldn't you simply compare 300 against `max_connections`?

You must also account for workers, reports, admin connections, role-reserved slots, surge pods during rollouts, proxies, and how much concurrency the DB's CPU, RAM, and lock behavior can actually sustain.

**Question 6.** Does `temp_bytes` in `pg_stat_database` show how much disk temp files currently occupy?

**No.** It is a cumulative counter; measure live filesystem/temp-directory usage to observe current spikes.

**Question 7.** Why can deleting outbox or idempotency records to free disk cause business correctness bugs?

It can erase unpublished events, duplicate-detection markers, or reconciliation evidence needed after timeouts/uncertain commits. Retention must align with retry windows and audit requirements.

**Question 8.** If the buffer hit ratio is 99%, can we conclude the database has plenty of capacity?

**No.** CPU, WAL `fsync`, write I/O, lock waits, connections, and disk space can still bottleneck the system.

**Question 9.** The database doubled in size since a restore drill a year ago that took 40 minutes. Can we still report a 40-minute RTO?

**No.** Re-run restore drills with current backup sizes and data volume, measuring file transfer, WAL replay, verification, and cutover.

**Question 10.** Why alert on "days to safety reserve" alongside "disk > 80% used"?

Fast-growing systems can exceed scaling lead time well before 80%, while slow-growing systems may not need urgent action at 80%. Time-to-threshold pairs growth velocity with operational lead time for proactive decisions.

## Conclusion

**Tracking storage capacity, growth rate, and remaining headroom** means monitoring the ongoing operability of the entire persistence path—from PostgreSQL relations and indexes to WAL, filesystems, connection pools, CPU/RAM/I/O, backups, and DR sites. Point-in-time sizes must be paired with multi-window growth rates, peak/maintenance reserves, and expansion lead times.

In Java applications, combine app/JDBC/pool instrumentation with DBMS and real storage metrics, keep each metric's scope distinct, build forecasts with explicit assumptions, write actionable alerts, and rehearse runbooks. **Good capacity planning prevents more than full disks—it preserves transaction correctness, durability, recoverability, and user experience as data and load continue to grow.**
