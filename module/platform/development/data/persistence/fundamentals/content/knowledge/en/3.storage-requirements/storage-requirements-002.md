# Assessing Total Capacity and Growth Rate

When designing durable storage, asking "how many GB does the database need?" is only the starting point. The system also needs to know **how fast storage will grow**, how many replicas, indexes, and intermediate datasets exist, how much space must be reserved to sustain transactions, and when to scale before hitting limits. Under-forecasting causes write failures, slow queries, and prolonged recovery; over-forecasting inflates cost without solving performance bottlenecks.

This lesson belongs to the **Storage Requirements** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. While designing persistence boundaries for Java applications, learners will model capacity from schemas and traffic, measure actual usage with database tools, forecast growth, budget headroom for indexes, transactions, backups, and replicas, and translate those numbers into monitoring thresholds and scaling plans. The approach applies to relational DBMSs while also highlighting what must be budgeted separately for object storage, caches, and event systems.

## 1. Clarify What "Total Capacity" Sums Over

A system may store the same data in multiple places. Summing only the sizes of core business tables usually yields a figure far below the capacity required in operation.

| Component | Typical contents | Where to account for it? |
| --- | --- | --- |
| Primary business data | Customer, order, line item, and status history tables | Primary database storage |
| Indexes and supporting structures | B-trees, in-DB search indexes, query-serving structures | Same database, occupying separate space |
| Derived tables | Read models, summary tables, materialized views, denormalized tables | Database or dedicated system |
| Internal overhead and generated free space | Page headers, row metadata, free space, old row versions, TOAST, bloat | Engine physical footprint |
| Transaction logs | WAL/redo/binlog, recovery and replication logs | Disk/storage tier per engine configuration |
| Temporary disk data | Sort/hash spills, temp tables, staging files, index builds/rebuilds | Operational headroom |
| Replicas | Hot standbys, read replicas, failover systems | Budget per node/storage tier |
| Backups | Full backups, incrementals, snapshots, offsite storage, archive logs | Separate backup storage |
| Out-of-database data | Attachments, images, application logs, old object versions | Object storage, file storage, or corresponding service |

Agree on **measurement boundaries** before calculating:

- **Logical payload:** the amount of business data represented, e.g., record count times expected payload size; does not reflect full engine overhead.
- **Database footprint:** tables, indexes, TOAST, metadata, and internal free space inside the database. In PostgreSQL, many size APIs already include several of these components.
- **Allocated/used storage:** actual space allocated on the volume or storage service, which may also contain WAL, temporary files, and preallocated space.
- **Provisioned capacity:** total space purchased/allocated per node, including required free headroom.
- **Fleet/estate capacity:** total capacity across primary, standbys, replicas, backups, and other data stores. Always specify whether this is total allocated space or total physical space including provider replication factors.

> **Do not double count:** If using PostgreSQL `pg_total_relation_size` to measure a table, that number already includes the table and its indexes; do not add `pg_indexes_size` a second time. If a cloud provider reports capacity already accounting for storage-layer replication, do not multiply by a replica factor again.

## 2. Unit Conversion to Avoid Large Errors

Two unit systems are frequently mixed up:

| Unit | Definition | Notes |
| --- | ---: | --- |
| B | 1 byte | Actual encoded length (UTF-8 has multi-byte characters) |
| kB, MB, GB, TB | Powers of 1,000 | Common in disk specs and service bills |
| KiB, MiB, GiB, TiB | Powers of 1,024 | Common in OS tools and engineering calculations |
| 1 GiB | 1,073,741,824 B | Not equal to 1 GB |
| 1 TiB | 1,024 GiB | Used consistently in forecast tables in this lesson |

For example, decimal **100 GB** is only about **93.13 GiB**. When comparing forecasts against a provider dashboard, normalize to a single unit before concluding how much space remains.

Disk usage also does not equal the size of JSON strings sent over an API: page structures, column types, indexes, MVCC, compression, and replicas can make actual disk consumption very different.

## 3. Gathering Inputs Before Modeling

At a minimum, investigate four groups of inputs.

### 3.1. Schema and Data Usage

For each entity group or object type, record:

- Current record count and average physical size; note distributions, large records, and optional fields.
- Creation, update, deletion, and archival rates; distinguish inserting new records from mutating existing ones.
- 1–N relationships: how many line items, status transitions, and audit events does one order produce?
- Indexes, foreign keys, summary tables, and data versions retained by the engine.
- TTL, retention policies, partitions, regulatory retention periods, and actual physical deletion timing.
- Attachments, object versions, exports, staging, and off-DB storage.

One business record can generate multiple child rows. For example, each order might contain on average four `order_lines`, two `status_events`, and one outbox message. Estimating from the `orders` table alone omits a significant share.

### 3.2. Write Load and Variation Over Time

Do not rely only on monthly averages. Collect daily/weekly/quarterly figures, including:

- New objects per day and peak seasons.
- Update rates and data generated by updates: old row versions, WAL, audit records, and CDC.
- Growth in users, tenants, products, regions, or data sources.
- Import/backfill waves, migrations, or new service launches causing sudden spikes.
- Volume of data actually expiring or leaving the fast storage tier.

**Write rate** and **net data growth** are different quantities. A row updated 1,000 times may remain a single business row in current state, yet still generate substantial WAL and intermediate versions requiring cleanup.

### 3.3. Operations and Required Service Levels

Identify topology, availability targets, and limits:

- How many primaries, standbys, and read replicas exist; is data replicated cross-region?
- Full/incremental backup policies, backup retention, archived WAL, and RPO/RTO.
- Maximum volume size, alert thresholds, and lead time to procure/provision more storage.
- Execution windows for VACUUM, index creation, migrations, backups, restores, and heavy queries.
- Limits on IOPS, throughput, CPU, memory, network, capacity, and budget; never assume free disk space guarantees fast performance.

### 3.4. Measurement Data Quality

Attach **timestamp, source, unit, and confidence level** to every number. Row size measured from 100 test rows differs from size measured across millions of rows with TOAST and indexes. A sound model clearly marks what is measured, what is assumed, and the uncertainty range requiring verification.

## 4. Formulating Source Data Capacity

For a group of records `i`:

- `N_i(t)`: number of records retained at time `t`.
- `s_i(t)`: average physical bytes for the base data of each record, under the chosen measurement method.
- `A_i(t)`: records added during the measurement interval.
- `R_i(t)`: records actually leaving the storage tier during the interval via deletion/retention/archival.
- `E_i(t)`: adjustments due to changes in record size, schema, or compression.

Record-level model:

```text
N_i(t + Δt) = N_i(t) + A_i(t) - R_i(t)

D_base(t) ≈ Σ [N_i(t) × s_i(t)] + D_other_base(t)
```

Here `D_other_base` can capture data not well represented by fixed-shape records, such as blobs, files, or exception tables. If one business object spawns multiple related records, estimate per table or define an **average size per business object** that includes all child records, avoiding double counting.

Net data growth in a period must also include size changes:

```text
ΔD_base ≈ D_inserted - D_removed + ΔD_existing_rows + ΔD_schema
```

This formula supports forecast reasoning. In a DB with MVCC, free space, and page management, actual physical bytes on disk do not necessarily shrink immediately when rows are deleted, because pages may be reused rather than returned to the OS.

### Sizing per Order

Suppose initial measurements/assumptions for one complete order are:

| Data part | Avg count / order | Estimated size | Contribution |
| --- | ---: | ---: | ---: |
| Order record and attribute snapshot | 1 | 1.0 KiB | 1.0 KiB |
| Order lines | 4 | 0.4 KiB/line | 1.6 KiB |
| Status history kept in this tier | 2 | 0.2 KiB/event | 0.4 KiB |
| **Total base data / order** | | | **3.0 KiB** |

These are **illustrative figures** for learning the math, excluding indexes, WAL, replicas, backups, and operational headroom. Actual sizes must be measured against the schema, data, and engine of the system being designed.

Do not add status or audit tables again if the 3.0 KiB above already includes them.

## 5. From Base Data to Provisioned Capacity

A simple per-**database-node** model:

```text
D_live       = D_base + D_indexes + D_projections

D_db         ≈ D_live × (1 + b)
               (b = projected overhead/bloat ratio not already counted in D_live)

D_peak       = D_db + D_WAL_reserve + D_temp_reserve + D_maintenance

C_required   = D_peak / (1 - h)
               (h = minimum FREE space ratio to maintain)
```

For example, to preserve **at least 30% free space**, use `h = 0.30` and divide by `0.70`. Multiplying by `1.30` only yields about 23.1% free space relative to provisioned capacity. Plan from the **maximum utilization threshold**, rather than confusing it with a markup percentage on used space.

This model is an **estimation method**, not a rigid formula for every DBMS. Some measurements already include bloat/metadata; some providers allocate WAL or temp separately. Remove or adjust terms already captured by your input metrics.

### Commonly Overlooked Components

**Indexes.** Indexes can occupy a substantial share relative to table data; size depends on keys, row count, selectivity, index type, and query strategy. Measure `pg_indexes_size` or equivalent before assuming a ratio.

**Bloat and internal DB free space.** In MVCC engines, UPDATE/DELETE can retain old row versions until reclaimed. Routine VACUUM frees space for reuse without always shrinking file sizes. Measure under realistic workload and autovacuum behavior rather than assuming every deleted byte vanishes.

**WAL and replication lag.** WAL can spike during batch writes, imports, or index creation; slow replicas or retained replication slots can fill disks even when tables grow slowly. Budget WAL from **peak generation rate, processing speed, and retention duration**.

**Sort/hash spills and maintenance operations.** Queries, index rebuilds, or schema changes may require extra temporary space. A "create new table and swap" workflow can temporarily demand nearly another full copy of the table involved.

**Derived data.** Materialized views and summary tables increase footprint if stored in the DB. If they live in a data warehouse or search engine, plan them in that tier rather than adding them to the primary database.

**Replicas.** If a primary and standby each hold a full copy, total provisioned storage across two nodes is roughly double the per-node estimate, yet each node still needs its own headroom. A replica's actual size can differ from the primary due to timing, engine behavior, and configuration.

**Backups.** Do not add backup size onto the primary filesystem if backups live in separate object storage. Account for full/incremental backups, WAL archives, retention, compression, object versioning, and regional copies; block-sharing snapshots have a different cost curve than multiplying full backup size by days retained.

## 6. Full Example: 12-Month Forecast

Suppose a Java/PostgreSQL ordering system has the following assumptions:

| Parameter | Assumed value |
| --- | ---: |
| Current orders in the storage tier under review | 2,000,000 orders |
| Average new orders | 100,000 orders/day |
| Base data/order, including lines and retained history | 3.0 KiB/order |
| Model during forecast year | Retain existing and new orders; no archival or deletion yet |
| Forecast horizon | 365 days |
| Additional index overhead relative to base data | 40% |
| Estimated bloat/overhead after adding indexes | 20% |
| WAL and temp reserve | Budgeted separately from actual workload |
| Target free space | 30% |
| Topology | 1 primary and 1 full standby |

### Step 1 — Forecast Order Count

```text
N(365) = 2,000,000 + (100,000 × 365)
       = 38,500,000 orders
```

### Step 2 — Forecast Base Data

```text
D_base = 38,500,000 × 3.0 KiB
       = 115,500,000 KiB
       ≈ 110.15 GiB
```

For comparison, current base data is roughly **5.72 GiB**; each day adds roughly **0.286 GiB** of base data if the rate of 100,000 orders/day remains constant.

### Step 3 — Add Indexes and Bloat

```text
D_indexes  ≈ 110.15 × 0.40 = 44.06 GiB
D_live     ≈ 110.15 + 44.06 = 154.21 GiB

D_db       ≈ 154.21 × 1.20 = 185.05 GiB
```

`185.05 GiB` is the **estimated database footprint** within the listed scope after adding assumed indexes and overhead/bloat. It does **not** yet include WAL/temp/maintenance reserves if those reside outside the measurement.

### Step 4 — Reserve 30% Free Space

Considering only the DB footprint before adding operational reserves:

```text
C_base_node ≈ 185.05 / (1 - 0.30)
            ≈ 264.36 GiB / node
```

With both primary and standby requiring similar footprints, total provisioned capacity across **two nodes** is at least roughly **528.72 GiB** before adding per-node WAL/temp reserves and other requirements. Do **not** treat 528.72 GiB as a single volume, and do **not** treat it as total system-wide capacity when backups, attachments, logs, and search indexes also exist.

For operations, measure `D_WAL_reserve`, `D_temp_reserve`, and `D_maintenance` at peak load, then recompute:

```text
C_required_node =
    (185.05 GiB + WAL_reserve + temp_reserve + maintenance) / 0.70
```

If those areas sit on separate volumes, budget them independently using their own utilization thresholds.

### Step 5 — Use Three Scenarios Instead of One Number

| Scenario | Assumptions to examine | Impact on forecast |
| --- | --- | --- |
| Baseline | 100,000 new orders/day, 3 KiB/order | ~110.15 GiB base data after 365 days |
| High growth | Customers/new orders grow monthly, more child rows or attachments | Data can grow nonlinearly over time |
| Constrained/retention | Archive old orders, time-partition, delete on schedule | Fast storage tier may grow more slowly or plateau |

The 40% index and 20% bloat figures are **inputs to illustrate the calculation**, not industry constants. Replace them with measurements from your real workload and schema.

## 7. Forecasting Growth Rates: Linear, Compounding, and Retention

### 7.1. Net Growth Rate Differs from Ingestion Rate

For a data store:

```text
Net growth/day ≈ bytes inserted/day
               + bytes added by schema/row-size changes
               - bytes actually released/archived per day
               + net change in indexes/metadata
```

Distinguish **logically deleted** from **physically reclaimed**. In an MVCC DB, logically deleting 100 GiB does not guarantee the OS immediately sees 100 GiB of free disk. Test partition drops, vacuum, rebuilds, or data migration on the actual engine.

### 7.2. Linear Growth

When average net additions are steady:

```text
D(t) ≈ D_0 + g × t

D_0 = footprint at start time
g   = net GiB growth/day or GiB/month
t   = days or months in the same unit as g
```

Measure `g` by taking the **size delta between timestamps**, adjusted for discrete events: index builds, compression changes, partition drops, re-imports, adding replicas, or moving data across storage tiers.

Forecasting from ingestion rate is useful before large data accumulates; measuring actual size deltas reveals how the engine behaves in practice. Compare both methods to catch faulty assumptions.

### 7.3. Proportional Traffic Growth

If monthly new records grow by rate `r` over the previous month, additions in month `k` (0-indexed) are:

```text
A_k = A_0 × (1 + r)^k

Total additions over m months:
A_total = A_0 × Σ(k=0..m-1) (1 + r)^k
        = A_0 × ((1 + r)^m - 1) / r, if r ≠ 0
```

With 100,000 orders/day, a **30-day/month convention**, and 5% monthly growth in new order volume:

```text
A_0 = 100,000 × 30 = 3,000,000 orders in month 0
m   = 12
r   = 0.05

A_total ≈ 3,000,000 × ((1.05^12 - 1) / 0.05)
        ≈ 47.75 million new orders in 12 months
```

Compared to 36 million orders assuming **12 months of 30 days** with flat traffic, 5%/month growth generates roughly **11.75 million additional orders**. At 3 KiB/order, that is over **33 GiB more base data**, before indexes and overhead. Do not compare 12 months × 30 days in this scenario directly with the 365-day scenario above without adjusting day counts.

User growth does not always scale record count proportionally: changing user behavior, business limits, lifecycles, or cancellation rates can cause the two curves to diverge.

### 7.4. Retention Changes the Shape of the Growth Curve

If the system keeps data online for only `R` days, traffic is steady at `a` records/day, and expired data is physically removed from the measured tier, then at steady state:

```text
N_online ≈ a × R
D_online ≈ a × R × s
```

For example, 100,000 orders/day kept online for 365 days at 3 KiB base data/order yields roughly **104.43 GiB** of base data at steady state, **before** indexes, bloat, and historical storage outside the online tier.

However, merely setting `deleted = true` may keep the data on disk. Archiving orders to object storage frees primary space only after physical cleanup completes, and archive capacity must still be budgeted at the destination store.

Never apply retention deletion to business records with long-term recordkeeping obligations without verifying legal and privacy policies. Retention must be determined **per data type**, not as a single database-wide number.

## 8. Measuring Actual Capacity in PostgreSQL

This section uses PostgreSQL as a concrete example. For MySQL, SQL Server, or cloud databases, find equivalent metrics and verify exactly which components they include.

### 8.1. Total Database Size

```sql
SELECT
    current_database() AS database_name,
    pg_database_size(current_database()) AS database_bytes,
    pg_size_pretty(pg_database_size(current_database())) AS readable_size;
```

`pg_database_size` reports database size as measured by PostgreSQL, including database objects such as tables and indexes. It **does not represent the entire host volume**, and should not be treated as a measure of WAL, backups, or replicas. Check disk dashboards or managed service metrics to see remaining free volume space.

### 8.2. Largest Tables

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    pg_size_pretty(pg_table_size(c.oid)) AS table_and_toast,
    pg_size_pretty(pg_indexes_size(c.oid)) AS index_size,
    pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relkind = 'r'
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY pg_total_relation_size(c.oid) DESC
LIMIT 20;
```

Notes:

- `pg_table_size` includes the table heap along with structures like TOAST, not just visible column data.
- `pg_indexes_size` gives the total size of indexes on that relation.
- `pg_total_relation_size` already includes table and indexes; do not sum columns again when aggregating.
- For partitioned tables, the query above lists only **physical relations** (`relkind = 'r'`), typically individual partitions. The partitioned parent holds no data directly; to sum by logical table, group partitions across the partition tree.
- Observed sizes may include free space/bloat; if used as input for `D_db`, do not multiply another bloat factor onto space **already captured in the measurement**, unless projecting future growth.

### 8.3. Estimating Live and Dead Rows

```sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    last_analyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

`n_live_tup` and `n_dead_tup` are **statistical estimates**, useful for spotting trends but not a substitute for exact `COUNT(*)` when exact row counts are required. Small sample counts or heavy out-of-line storage (TOAST) make dividing total size by row count noisy; measure on real data and compare across record-size cohorts.

### 8.4. Measuring WAL and Growth Rate Over Time

In PostgreSQL versions with `pg_stat_wal`, cumulative WAL statistics can be observed:

```sql
SELECT
    wal_bytes,
    stats_reset
FROM pg_stat_wal;
```

`wal_bytes` is a cumulative counter, **not the WAL size currently sitting on disk**. Take the delta between two timestamps without a counter reset and divide by elapsed seconds/minutes/days to obtain the WAL generation rate. Actual `pg_wal` disk usage can also depend on replication slots, archiving, and consumer/standby speed.

Example operational metric collection schedule:

```text
Every 1 hour:
  - database_bytes
  - used_bytes / free_bytes of DB and WAL volumes
  - size by key table/index
  - cumulative wal_bytes + stats_reset
  - inserted/deleted rows, retries, imports, replication backlog

Every day:
  - compute delta GiB/day, 7-day and 30-day trends
  - detect spikes from migrations, batches, or index builds
  - update projected date to reach thresholds
```

If a counter resets, do not treat a negative delta as negative growth. On managed databases, cross-check provider metrics because some services separate WAL storage, meter I/O independently, or provide autoscaling storage tiers.

## 9. Bringing Metrics into Java Code Without Guessing

A forecaster can take measured inputs and output a GiB projection. The following pure Java snippet computes **base data** before adding operational components:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class BaseStorageForecast {
    private static final BigDecimal BYTES_PER_GIB =
            BigDecimal.valueOf(1024L * 1024 * 1024);

    private BaseStorageForecast() {}

    public static BigDecimal projectedBaseGiB(
            long existingRecords,
            long newRecordsPerDay,
            int days,
            long averageBytesPerRecord) {

        if (existingRecords < 0 || newRecordsPerDay < 0 ||
                days < 0 || averageBytesPerRecord < 0) {
            throw new IllegalArgumentException("Inputs must be nonnegative");
        }

        BigDecimal totalRecords = BigDecimal.valueOf(existingRecords)
                .add(BigDecimal.valueOf(newRecordsPerDay)
                        .multiply(BigDecimal.valueOf(days)));

        return totalRecords
                .multiply(BigDecimal.valueOf(averageBytesPerRecord))
                .divide(BYTES_PER_GIB, 2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        // One order, with child tables already included in the 3 KiB average.
        BigDecimal gib = projectedBaseGiB(
                2_000_000, 100_000, 365, 3L * 1024
        );
        System.out.println(gib); // 110.15 GiB base data
    }
}
```

Using `BigDecimal` avoids premature rounding and overflow in intermediate multiplications; however, **arithmetic precision does not guarantee assumption accuracy**. The `averageBytesPerRecord` value must accurately reflect all included child records, units, and chosen scope.

To operationalize this model, track inputs with structured fields:

| Field | Meaning |
| --- | --- |
| `measuredAt` | Timestamp when sampled |
| `source` | DB SQL measurement, storage dashboard, object storage metrics, or estimate |
| `environment` | Production/staging, region, tenant, or shard |
| `recordType` | Entity/table or business unit |
| `existingCount`, `avgBytes` | Starting record count and measured size |
| `dailyInsert`, `dailyDelete` | Inflow/outflow rates under the same measurement scope |
| `indexRatio`, `bloatAssumption` | Applied only to components not already included in source size |
| `retentionDays`, `forecastDate` | Retention policy and forecast horizon |
| `confidence` | Confidence level / uncertainty range tied to the measurement |

Never let a production application run `COUNT(*)` across large tables on every request just to feed a forecasting dashboard. Collect metrics on a schedule and use existing statistics when accurate enough for planning.

## 10. From Storage Growth to Performance Requirements

Two systems both occupying 500 GiB may need completely different configurations:

- System A holds mostly read-only historical data with light queries and few updates.
- System B handles thousands of updates/second, many indexes, random lookups, and heavy WAL.

Capacity is therefore only **one axis** of design. Estimate these concurrently:

| Axis | Metrics to observe | Design consequence |
| --- | --- | --- |
| Space | GiB used, GiB free, net GiB/day | Volume sizing, retention, archival, partitioning |
| Operation volume | Inserts/updates/deletes/s, TPS, retries, batch size | WAL, autovacuum, contention, throughput |
| Queries | p95/p99 latency, rows scanned, cache hit, index usage | Schema/index/partition design, query optimization |
| I/O | IOPS, MB/s, read/write latency, fsync | Storage tier selection and concurrency limits |
| Recovery | Backup/restore duration, WAL replay, replication lag | RPO/RTO, topology, drill procedures |
| Cost | Storage, I/O, backup, cross-region traffic cost | Hot/cold tiering, compression, lifecycle policies |

Data growth also makes **schema evolution** harder. Concurrent index builds or backfills on multi-hundred-GiB tables require extra I/O, CPU, WAL, temporary space, and time. Never assume "enough free GB" means "the migration will finish within the maintenance window".

In Java, design keyset/cursor pagination, bounded batch sizes, timeouts, and controlled retries. If ingestion grows rapidly, measure commit duration, connection pool usage, and backlog to pinpoint whether the bottleneck is in the database or application tier.

## 11. Alert Thresholds and When to Scale

If planning only starts when a volume hits 95%, the system may run out of space for WAL, index rebuilds, or traffic surges. Practical planning sets **action thresholds** ahead of danger thresholds.

A formula for projected time to threshold:

```text
time_to_threshold =
    (capacity × max_used_ratio - used_now) / net_growth_per_time

Condition: net_growth_per_time > 0
```

Suppose a volume is **250 GiB**, currently using **120 GiB**, growing net **8 GiB/month**, and the organization sets a planning threshold at **70%** capacity:

```text
70% threshold       = 250 × 0.70 = 175 GiB
Remaining headroom  = 175 - 120 = 55 GiB
Projected time      = 55 / 8 ≈ 6.9 months
```

If expansion takes two months for procurement plus one month buffer for rollout/testing, the expansion plan must be triggered **at least three months before reaching the threshold**, and updated whenever actual growth changes.

The 70% threshold here is an illustrative contextual choice; there is no universal number for every engine, cloud provider, or workload. Some systems support volume autoscaling yet still suffer operational disruption at scaling limits; others need extra room for rebuild operations.

A useful dashboard displays:

- Used / provisioned space **per volume, per node, and per tier**.
- 7-, 30-, and 90-day net growth; projected threshold breach dates.
- WAL generation and retained WAL; replication lag, archive failures.
- Top 10–20 fastest-growing tables/indexes, object counts, and average sizes.
- Data age relative to retention, deletion/archival backlog, and cold storage usage.
- Projected monthly cost and variance across baseline/high/low scenarios.

If net growth is zero or negative, the time-to-threshold formula above does not apply; still monitor **peak temporary usage** and spike events.

## 12. Backups, Replicas, and Recovery Planning

Capacity for **backups** and **replication** is a separate requirement:

1. **Primary/standby:** calculate projected footprint per node; add dedicated reserves for WAL, temp, index maintenance, and failover windows.
2. **Backups:** specify full + incremental/differential + WAL archive strategy, frequency, retention, and compression/dedup behavior. Forecast from actual backup measurements.
3. **Restore:** verify the recovery target has enough capacity and time; restoring a 1 TiB DB may require room for both the restored dataset and WAL replay plus verification.
4. **Data location:** cross-region/cross-account backups serve disaster recovery; do not confuse spare capacity with data protection policies.
5. **Security and privacy:** encryption, access control, retention, deletion requests, and sensitive data copies must be accounted for in backups, staging, and cold storage.

Do not infer from "DB currently uses 200 GiB" that "keeping 30 backups needs exactly 6,000 GiB". Block-level snapshots, compression, incrementals, and data churn rate determine actual size; conversely, retaining many object versions and WAL segments can inflate costs unexpectedly.

Target metrics should be clearly defined:

- **RPO:** maximum acceptable data loss after an incident.
- **RTO:** maximum acceptable downtime before the service operates again.
- **Backup/restore verification:** periodic restore drills verifying integrity and access permissions on restored data.

Large capacity directly impacts RTO: more data typically requires more time to copy, verify, and replay logs. Capacity planning must therefore go hand in hand with recovery planning.

## 13. Reducing Growth While Preserving Business Semantics

When forecasts exceed thresholds, adding capacity is not the only option. Consider:

| Approach | When appropriate | Risks / trade-offs |
| --- | --- | --- |
| TTL cleanup of temp and staging data | Import files, intermediate jobs, expired cache | Must not delete in-flight work; control sensitive data |
| Time-based partitioning | Large datasets queried and retained by period | Keys, partition pruning, partition count, and operational complexity |
| Cold data archival | Infrequently accessed history with retention obligations | Slower lookups; requires retrieval/restore workflow |
| Drop unused or inefficient indexes | Write-heavy workloads with underused indexes | May slow down critical queries; measure thoroughly |
| Compression | Large payloads or repetitive data | CPU overhead, changes read cost and partial-access patterns |
| Offload large files from transactional tables | Blobs/images/videos rapidly bloating the DB | Adds reference management, access control, and object lifecycle |
| Improve schema and data types | Redundant fields, duplicated payloads, poorly modeled history | Migrations need care without losing needed history |
| Scale storage / sharding | When node limits or workload bottlenecks are confirmed | Operational cost and complexity across distributed transactions/queries |

An index speeds up queries yet increases storage and update cost. Adding indexes simply because "plenty of disk is free" can degrade write speed, WAL volume, and backup size. Evaluate indexes against workload, data shape, and operational limits.

Never delete legally required business records merely to relieve disk pressure. Retention design must identify appropriate storage tiers and long-term retrieval responsibilities.

## 14. Sample Pre-Production Assessment Workflow

A seven-step workflow can be used:

1. **Define scope:** list databases, tables, indexes, projections, files/objects, queues, replicas, and backups to forecast; specify units.
2. **Measure baseline:** gather record counts, physical sizes, 30–90 day history, WAL, bloat, attachments, and backup cycles. Record sources and timestamps.
3. **Forecast business data:** model record counts from ingestion, updates, 1–N relationships, retention, and schema changes.
4. **Add operational overhead:** indexes, projections, expected bloat, WAL, temp, migrations, replicas, and backups; verify no double counting.
5. **Run scenarios:** baseline, peak, and archival scenarios; set 3-, 6-, 12-, and 24-month horizons as needed.
6. **Set thresholds and actions:** define headroom, required capacity per node, procurement/scaling lead times, budget, and decision owners.
7. **Reconcile periodically:** compare forecasts with actuals, explain variances, adjust assumptions, test backup/restore plans, and update after major migrations.

The output can be a concise table covering the full scope:

| Item | Current | 12-month forecast | Data source | Action |
| --- | --- | --- | --- | --- |
| Base data | Measured/estimated size | By ingest and retention | Tables and actual throughput | Reconcile monthly |
| Indexes, projections, bloat | Currently measured size | Verified growth ratios | DB statistics | Optimize when workload shifts |
| WAL/temp/maintenance | Component peaks | Peaks under load and batches | Monitoring system | Maintain workload-based headroom |
| Primary and replicas | Provisioned per node | Per-node `C_required` | Infrastructure | Scale before threshold |
| Backups and archives | Policy-based size | Full/incremental/retention | Backup service | Run restore drills, track cost |

**Self-check questions**

1. Why can you not multiply one JSON payload size by request count to forecast full DB capacity?
2. When using `pg_total_relation_size`, why should you not add `pg_indexes_size`?
3. Why can updating the same row 1,000 times generate substantial WAL without increasing the business row count by 1,000?
4. If you need 30% free space, why divide projected usage by `0.70`?
5. With a 365-day retention policy, what condition must hold for the online tier size to stabilize?
6. Two systems both hold 500 GiB of data, one write-heavy and one read-mostly: beyond GB, what must be measured?
7. How should projected threshold dates be combined with infrastructure provisioning lead times?
8. Why does having backups not automatically prove RTO/RPO will be met?
9. How do you distinguish logically deleted data from physically reclaimed disk space?
10. When a database already has measured physical disk usage, what distortion can adding another bloat multiplier cause?

Assessing total capacity and growth rate is an **ongoing process of measuring and updating assumptions**, not a one-time calculation when creating the schema. By defining clear boundaries, using consistent units, modeling generation and retention rates, separating data from operational overhead, and reconciling periodically against reality, Java engineering teams can make data-model, query, index, transaction, backup, and scaling decisions grounded in evidence rather than guesswork.
