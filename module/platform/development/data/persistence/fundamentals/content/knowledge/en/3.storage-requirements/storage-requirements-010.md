# Assessing Storage, Access, and Operational Costs

A system can store data on very cheap disks yet prove expensive due to queries, data transfers, backups, always-on servers, and incident response effort. Conversely, an option with higher unit storage prices can lower total cost through less manual operations, steadier performance, or faster recovery. Therefore, when evaluating persistence technologies, **you cannot judge purely by price per GB**.

This lesson belongs to the **Storage Requirements** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The goal is to quantify **storage, access, and operational costs** across the entire data lifecycle, enabling Java persistence boundary designs aligned with data models, queries, indexes, transactions, concurrency control, schema evolution, backups, security, and performance targets.

After this lesson, learners should be able to:

1. Identify all cost-generating components and their billing units.
2. Build monthly/annual cost estimates from measured workloads or explicit assumptions.
3. Compare storage options by **Total Cost of Ownership (TCO)**, including operational risk.
4. Connect a change in Java queries or schemas to I/O, CPU, memory, storage, and operational effort.
5. Set unit-cost metrics, budgets, alert thresholds, and post-deployment verification workflows.

## 1. Costs Span Multiple Layers, Not Just Where Data Rests

Consider an application accepting orders, writing PostgreSQL, storing product images in object storage, and emitting events to update reports.

```mermaid
flowchart LR
    A["Java application<br/>API / worker"] -->|"SQL, transactions"| B[("Database primary")]
    B -->|"Replication"| C[("Standby / replica")]
    A -->|"PUT / GET"| D[("Object storage")]
    B -->|"Backup / WAL archive"| E[("Backup storage")]
    B -->|"CDC / events"| F["Worker / reporting"]
    F --> G[("Projection / search")]
    A -->|"Logs, metrics"| H[("Observability")]
```

Every arrow—not just every storage cylinder—can incur cost:

| Cost category | Common billing units | Examples |
| --- | --- | --- |
| **Storage space** | GB-month, GiB-month, provisioned or used GB | Tables, indexes, files, projections, backups |
| **Compute** | Instance-hours, vCPU-hours, memory-hours, node-months | Database, app servers, workers, search clusters |
| **Access / I/O** | Requests, read/write operations, provisioned IOPS, MB/s | Queries, object reads, imports, index rebuilds |
| **Data transfer** | GB to Internet, cross-AZ, cross-region | API file downloads, cross-region replication, exports |
| **Availability & recovery** | Replica count, backup volume, retained logs, drills | Standbys, point-in-time recovery, restores |
| **Observability & security** | GB ingested/stored logs, audit events, KMS usage | Monitoring, log search, encryption/KMS |
| **Operational labor** | Staff hours, personnel/vendor fees | On-call, incidents, upgrades, tuning, restores |
| **Change & risk** | Migration hours, downtime duration, incident impact | Backfills, region moves, outages |

**Direct costs** appear as explicit line items on invoices. **Indirect costs** include engineering/ops hours, performance degradation, data-loss exposure, recovery labor, and missed business opportunities. A TCO comparison should reflect both, converting risk into currency only with stated assumptions and calculation methods.

## 2. Clarify the Billing Model Before Multiplying Quantities

There is no single pricing sheet across PostgreSQL, object storage, and cloud databases. Providers meter differently: **provisioned** storage, **actually used** storage, provisioned IOPS/throughput, actual I/O operations, hourly nodes, or bundled packages.

| Billing model | Variable to measure | Common pitfall |
| --- | --- | --- |
| `price_per_GiB_month` | Average billable capacity during the month | Do not use month-end size as an accurate average during rapid growth |
| `price_per_provisioned_GiB_month` | Allocated capacity whether full or empty | Unused free space is still billed |
| `price_per_1000_requests` | PUT/GETs, queries, or I/O **defined as billable by the provider** | Never assume one SQL query equals one billed I/O |
| `price_per_IOPS_month` | Pre-provisioned IOPS or throughput | Charges apply even during idle periods |
| `price_per_instance_hour` | Running hours per node and instance class | Standbys, read replicas, and non-prod environments may bill separately |
| `price_per_GB_egress` | Data crossing billable network boundaries | Separate Internet, intra-AZ, cross-region, and CDN traffic |
| `price_per_backup_GB_month` | Backup storage exceeding free/included tier, if any | Incremental snapshots, compression, and block sharing differ from full copies |
| `price_per_log_GB` | Logs ingested/stored/queried | Logging verbose SQL/PII both wastes money and raises security risk |

### GB vs. GiB, Duration, and Rounding Rules

- **GB** equals 1,000,000,000 bytes; **GiB** equals 1,073,741,824 bytes.
- **GB-month** or **GiB-month** measures *capacity × time*, not simply GB at month-end close.
- 100 GiB existing for half a month bills near 50 GiB-months if prorated continuously without minimum charges or rounding tiers.
- 28-, 30-, or 31-day months and exact instance runtime hours affect totals; follow provider billing rules.

When comparing two vendors, **normalize units and scope**. A bundle "including backups and standby" is not directly comparable to bare primary disk pricing.

> All prices in the examples below are **hypothetical placeholders for practicing calculations**, not current market quotes from any vendor.

## 3. Separating Storage Cost Layers

### 3.1. Business Data, Derived Data, and Indexes

Suppose business operations store `orders`, `order_lines`, and `payments`. Beyond raw rows, the system may maintain:

- B-trees for primary/foreign keys and frequent queries.
- Summary tables or materialized views.
- Status history, audit trails, and outbox rows with separate retention.
- TOAST/LOBs, metadata, row versions, and update free space.
- Search engine indexes and in-memory caches.

Derived data can be rebuilt, yet rebuilding consumes **compute, I/O, and time**. Hence "reconstructible" does not mean "free to store".

Engines measure these sizes differently. In PostgreSQL, `pg_total_relation_size` for a relation already includes the table, TOAST, and associated indexes; **do not add `pg_indexes_size` again** on top of it.

### 3.2. One Logical Copy Can Be Billed Multiple Times

A system may require:

- Primary for writes.
- Standby for failover.
- Read replicas to spread read load.
- Backups, snapshots, and WAL/binlog archives.
- Read copies in a search cluster or data warehouse.

Verify whether the vendor charges per replica node/volume or bundles storage replication under another model. **Do not blindly multiply primary size by node count** if replication is already bundled; conversely, never assume standbys are free.

Example formula where *each node holds and is billed separately for a full copy*:

```text
Billed_DB_GiB_month =
    average_primary_GiB
  + average_standby_GiB
  + Σ average_read_replica_GiB

Storage_cost = Billed_DB_GiB_month × price_per_GiB_month
```

Backups, object storage, and archived WAL must still be added separately if hosted elsewhere; if included by policy or bundle, record 0 in the surcharge column to prevent double counting.

### 3.3. Reserving for WAL, Temp Storage, and Migrations

Net table growth does not capture peak disk demand. Retained replication slots or broken backups can accumulate WAL; sorts and hashes spill to disk; index rebuilds or backfills create temporary copies. Two billing patterns apply:

1. **Billed on provisioned capacity:** you must provision enough headroom for temporary peaks, even if idle most of the time.
2. **Billed on actual usage:** account for retained temporary data and peak I/O activity.

Never use table growth rate as a proxy for **WAL write rate**. Updating one row 1,000 times adds zero business rows yet generates heavy I/O, WAL, and version cleanup work.

## 4. How Data Access Generates Costs

Access cost shows up across **CPU, memory, I/O, IOPS/throughput, requests, network transfer, and latency**, each metered differently.

### 4.1. One Query Can Trigger Massive Underlying Work

Consider an unindexed query:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
ORDER BY created_at DESC
LIMIT 50;
```

An index on `(tenant_id, created_at DESC)` reduces pages read and sort work. Yet indexes also:

- Consume disk space.
- Raise write cost since INSERT/UPDATE/DELETE maintain index entries.
- Inflate backup, replication, and some migration sizes.
- Offer little value if the query is rare or non-selective.

Choose indexes from **query plans** and measured telemetry rather than fixed rules of thumb like "N indexes per table". In PostgreSQL, use `EXPLAIN (ANALYZE, BUFFERS)` in controlled conditions: `ANALYZE` executes the statement and imposes real load, especially for writes.

### 4.2. Redundant Queries in Java/JPA

A classic culprit is the **N+1 query**:

```java
List<Order> orders = orderRepository.findRecentOrders(customerId);

for (Order order : orders) {
    // If order.getLines() is lazy-loaded and unfetched,
    // each iteration can trigger an extra query.
    System.out.println(order.getLines().size());
}
```

With 50 orders, the app may emit **1 + 50 queries**, depending on mappings and caches. Fixing via DTO projections, `JOIN FETCH`, or batch fetching cuts round trips and processing overhead. Beware that joining too many 1–N relations in one query multiplies intermediate rows; measure transfer size, latency, memory, and query plans before and after.

Key metrics to track:

| Metric | Question to answer |
| --- | --- |
| Queries/request | How many SQL statements does one feature execute? |
| CPU time & DB time | Is DB CPU burned returning duplicate data? |
| Logical/physical blocks read | How many pages are hit in cache vs. read from disk? |
| p95/p99 latency | Do SLOs hold as data and user counts grow? |
| Rows scanned vs. returned | Are filters applied late or missing indexes? |
| Bytes transferred | Are full entities loaded when only three columns are needed? |
| Connection pool wait | Are connections scarce, held across long transactions, or wasted on retries? |

**Fewer queries do not automatically shrink this month's bill:** on fixed hourly DB nodes, optimization improves speed and defers node upgrades rather than cutting immediate invoice charges. Separate **immediate savings** from **deferred/avoided future upgrades**.

### 4.3. Reads, Writes, Retries, and Transactions

These behaviors inflate access cost:

- Continuous tiny writes instead of sensible batching.
- Tight retry loops during DB overload, amplifying traffic.
- Long transactions holding locks and connections, hurting throughput.
- Tight polling on empty outbox or queue tables.
- Fetching huge result sets and filtering in Java instead of in SQL.
- Reading entire large objects just to inspect a few metadata bytes.
- Recomputing static derived results repeatedly without caching/TTLs.

Balance performance against consistency: oversized batches spike locks, WAL, and memory; caching lowers reads while introducing RAM costs, invalidation complexity, and staleness risks. Never gate payment or inventory writes on an unconstrained cache.

## 5. Data Transfer and Data Locality

Network charges arise from Internet downloads, cross-AZ or cross-region syncs, analytics exports, and metered managed services.

Questions to clarify:

1. Does traffic stay **intra-AZ**, cross **AZs**, cross **regions**, traverse the **Internet**, or pass through a **CDN**?
2. Is billing one-way or two-way; are there free tiers or minimum blocks?
3. Do cross-AZ/cross-region read replicas and backups incur billable transfer?
4. Is compressed data billed before or after compression at the metering boundary?
5. Are there charges for PUT/GET calls, failed requests, cold restores, or early deletion minimums?
6. Are there **data egress/exit fees** when exporting or migrating to another platform?

For instance, moving product images from SQL to object storage slims the DB, yet introduces object storage, GET, egress, and CDN bills. Putting a data warehouse in another region can trigger recurring daily transfer fees for large exports.

**Data locality** affects latency, data residency compliance, and access controls—not just bandwidth bills.

## 6. Operations Are Part of TCO

TCO can be evaluated over an `H`-month horizon:

```text
TCO(H) =
    Σ (infrastructure_cost_month
       + managed_service_cost_month
       + access_and_transfer_cost_month
       + backup_and_security_cost_month
       + operations_labor_month)
  + one_time_migration_and_setup_cost
  + expected_incident_impact_if_quantified
```

Avoid double-counting full managed-service fees alongside a "full-time DBA headcount" simply because a database exists. Count **only the responsibilities your team still performs**: tuning, schema migrations, capacity planning, incident triage, data recovery, security reviews, and query optimization.

### Managed Service vs. Self-Hosted

| Criterion | Self-hosted database | Managed database |
| --- | --- | --- |
| Compute/storage | Choose hosts, disks, settings, and spare headroom | Billed per node/tier or metered consumption |
| Patching & upgrades | Team schedules, tests, and applies | Provider assists partially; app still needs testing |
| HA, failover, backups | Built and verified by your team | Often built-in; verify exact coverage and surcharges |
| Monitoring/tuning | Mostly or wholly team-owned | Still must understand workloads, indexes, queries, and parameters |
| Control | Broad technical tuning options | Version, extension, flag, and quota limits |
| Risk cost | Depends on staff skill and on-call coverage | Depends on SLA, architecture, region, and shared responsibility |

Neither "managed is always cheaper" nor "self-hosted is always cheaper" holds universally. Compare under identical RPO/RTO, SLAs, traffic, staffing, and recovery scenarios.

### Commonly Forgotten Operational Items

- Backup/restore drills and investigating corrupted backups.
- Handling replication lag, disk exhaustion, network blips, and connection caps.
- Managing secrets, encryption, key rotation, audits, and privacy requests.
- Building indexes, running backfills, managing partitions, and DB major upgrades.
- Fixing bad data, duplicate imports, retries, and reconciliations.
- Non-production environments (dev, staging, CI) with their own DBs, logs, and snapshots.
- Out-of-hours incident response, runbooks, and training.

Costs vary quarter to quarter. Keep one-time migration costs explicit or amortized transparently over the comparison horizon rather than hiding them inside "price per GB".

## 7. Practical Formula: One-Month Budget Estimate

A clean model groups expenses by billing unit:

```text
C_month =
    C_storage + C_compute + C_IO + C_requests
  + C_network + C_backup + C_logs_security
  + C_operations + C_other

C_storage = Σ (average_billed_GiB_month × rate_GiB_month)
C_compute = Σ (instance_hours × rate_hour)
C_IO      = Σ (billed_IO_units × rate_IO_unit)
C_network = Σ (billed_GB_by_route × rate_GB_by_route)
C_backup  = billed_backup_GB_month × rate_backup_GB_month
C_ops     = staff_hours × loaded_hourly_cost
```

**`average_billed_GiB_month` must match the rate's billing definition.** If billed by provisioned storage, integrate provisioned capacity over time; if billed by used storage, integrate billable used capacity over time.

To prevent double counting, give every line item: **product, scope, unit, usage quantity, unit rate, data source, billing rule, and owner**.

## 8. Worked Numerical Example: Java Ordering System

Assume a system with a primary, a standby, and one read replica. Each node holds an average footprint of **500 GiB** over the month. The provider in this exercise **bills storage per node separately**. The system also requires backups, logs, I/O, transfers, and ops labor.

### 8.1. Hypothetical Inputs

| Line item | Monthly billable quantity | Hypothetical unit rate | Subtotal |
| --- | ---: | ---: | ---: |
| DB storage: 3 nodes × 500 GiB | 1,500 GiB-months | $0.12/GiB-month | **$180.00** |
| Compute: primary, standby, replica | 3 node-months | $120/node-month | **$360.00** |
| Separate backups | 800 GiB-months | $0.03/GiB-month | **$24.00** |
| Separate WAL archives | 150 GiB-months | $0.03/GiB-month | **$4.50** |
| Billable I/O operations | 80,000,000 ops | $0.0002/1,000 ops | **$16.00** |
| Internet egress | 200 GiB | $0.08/GiB | **$16.00** |
| Cross-region transfer | 50 GiB | $0.04/GiB | **$2.00** |
| Extra logs/monitoring/security | 1 package/month | $40.00 | **$40.00** |
| Operational labor | 20 hours | $35/hour | **$700.00** |
| Amortized restore drills | 1 allocation/month | $60.00 | **$60.00** |
| **Total** | | | **$1,402.50/month** |

**Scope limits of this example:** all prices are lesson assumptions, not market quotes; taxes, discounts, committed-spend plans, other environments, one-time setup fees, and unquantified incident losses are excluded. Lines above are defined **mutually exclusively** so summing them is valid.

### 8.2. Verifying the Arithmetic

```text
DB storage        = 3 × 500 × 0.12              = $180.00
Compute           = 3 × 120                     = $360.00
Backup            = 800 × 0.03                  =  $24.00
WAL archive       = 150 × 0.03                  =   $4.50
I/O               = (80,000,000 / 1,000)×0.0002 =  $16.00
Internet egress   = 200 × 0.08                  =  $16.00
Cross-region      = 50 × 0.04                   =   $2.00
Monitoring        =                                $40.00
Ops labor         = 20 × 35                     = $700.00
Restore drill     =                                $60.00
----------------------------------------------------------
Total                                           $1,402.50
```

Notice that a 10% jump in DB storage matters less here than reducing incident-handling hours. Under these assumptions, ops labor alone is **700/1,402.5 ≈ 49.9%** of the monthly estimate. That conclusion reflects **this assumption set**, not a universal rule for all production systems.

### 8.3. Measuring Efficiency via Unit Cost per Business Action

Suppose the system processes **2,000,000 orders in that month**:

```text
Monthly cost per processed order = 1,402.50 / 2,000,000
                                 = $0.00070125/order

Cost per 1,000 processed orders  = $0.70125
```

Define the denominator unambiguously. "Orders processed" may count monthly transactions, unlike cumulative stored orders. Measuring per **successfully delivered order** rather than accepted order shrinks the denominator and raises unit cost. Never compare two teams using mismatched denominators.

Unit-cost metrics become insightful when tracked across months:

- `USD / 1,000 processed orders` for operational efficiency.
- `USD / million SLO-compliant reads` for query efficiency.
- `USD / TiB-month of useful retained data` for storage efficiency.
- `USD / tenant-month` using transparent compute/storage allocation rules.
- `USD / GB successfully restored` or restore time when evaluating DR tooling.

No single metric captures overall system quality alone.

## 9. Sensitivity and Growth Analysis

A single-point estimate is inadequate for budgeting. Vary **one parameter at a time** to spot the strongest cost drivers.

Holding the other assumptions above constant:

| Single varied input | Quantity change | Cost increase | New monthly total |
| --- | --- | ---: | ---: |
| DB storage capacity | 1,500 → 1,950 GiB-months (+30%) | +$54.00 | $1,456.50 |
| Billable I/O | 80 → 120 million ops (+50%) | +$8.00 | $1,410.50 |
| Internet egress | 200 → 400 GiB (+100%) | +$16.00 | $1,418.50 |
| Operational labor | 20 → 30 hours/month | +$350.00 | $1,752.50 |

This is **one-variable-at-a-time sensitivity analysis**. In reality, storage growth also drives backups, indexes, I/O, restore durations, and potentially compute upgrades. Multi-year forecasts must model coupled drivers rather than mechanically adding percentages.

### 9.1. Modeling Cost Growth

Suppose billable storage grows net `g` GiB/month at constant unit price:

```text
Billed_storage(m) = Billed_storage(0) + g × m

Storage_cost(m) = Billed_storage(m) × rate_per_GiB_month
```

If a new replica is added in month 6, **replica count becomes a time-varying variable**. If a cheaper archive tier is introduced, moving cold data lowers hot-tier storage charges while adding archive, retrieval, transfer, and access-latency costs.

### 9.2. Fixed, Variable, and Step Costs

- **Fixed over a range:** node-month compute, licenses, or support contracts.
- **Variable with traffic:** requests, metered I/O ops, egress, and portions of backup.
- **Step functions:** adding replicas, upgrading instance sizes, changing storage tiers, sharding, or switching pricing plans.

Explicitly modeling step costs exposes **inflection points**. When p95 query latency breaches SLO, adding a read node can spike monthly spend even after minor GB growth. Spend curves are rarely smooth linear functions of GB.

### 9.3. Comparing Options Over the Same Horizon

To compare Option A and Option B fairly, fix:

- Read/write volumes, peak load, and latency targets.
- Initial dataset size and growth rate.
- Retention, replica count, RPO/RTO, backups, and security rules.
- Operational staffing, rollout duration, and migration effort.
- Evaluation horizon (12, 24, or 36 months), discount assumptions, and taxes if relevant.

Model **baseline**, **growth**, and **stress** scenarios; if cost differences fall within measurement uncertainty, avoid switching platforms solely over tiny price-sheet margins.

## 10. Cost vs. Latency, Availability, and Durability

These goals frequently pull costs in opposing directions:

| Choice | Likely increases cost of | Benefit or condition gained |
| --- | --- | --- |
| Add read replica | Node/storage, replication, monitoring | Scales reads, shields primary from reports; reads may lag |
| Add standby / multi-AZ | Compute, storage, network transfer | Improves fault tolerance when failover is designed and drilled |
| Add indexes | Storage, writes, WAL, backups | Speeds up queries benefiting from the index |
| Add caching | RAM/service, invalidation, operations | Reduces DB reads and latency; trades consistency complexity |
| Tier cold data to archive | Archive/retrieval fees, pipelines, slow lookups | Cuts hot storage spend for rarely accessed data |
| Shorten retention | Can cut storage/backups; needs cleanup work | Viable only if business and compliance rules permit |
| Extend log/backup retention | Extra storage, search/scan work | Supports audits/recovery; needs access control and encryption |
| Offload blobs to object storage | GET/PUT/egress, reference and delete workflows | Relieves relational DB footprint in blob-heavy workloads |

### RPO/RTO Belong in the Same Comparison

- **RPO**: max acceptable data loss on recovery.
- **RTO**: max acceptable time until service resumes.
- **SLO/SLI**: quality metrics such as p95 query latency and availability.

An Option A that costs 20% less yet fails RTO is not equivalent to Option B. Measure restore time at projected scale, not on a tiny multi-GB dev sample.

To quantify incident risk, you can estimate:

```text
Expected annual incident impact =
    Σ (probability_of_scenario_per_year × estimated_loss_per_scenario)
```

This is a **decision-support estimate**, not a substitute for durability commitments or backups. Probabilities and impact are hard to pin down; state sources and uncertainty bounds to avoid false precision.

## 11. Selecting Storage by Access Profile

Systems commonly combine **multiple storage tiers** because datasets behave differently.

| Data type | Access profile | TCO factors to watch | Typical candidates |
| --- | --- | --- | --- |
| Orders, payments | Transactions, constraints, consistent updates | DB compute, indexes, WAL, HA, backups, ops | Relational DB |
| Images, documents | Object reads/writes, long retention, large volume | GiB-month, PUT/GET, egress, versioning, retrieval | Object storage |
| Sessions/caches | High-rate reads, TTL, reconstructible | RAM, nodes, eviction, invalidation | In-memory cache or key-value store |
| Audit/event streams | Continuous appends, explicit retention, replayable | Storage, partitioning, replication, historical scans | Log/event platform or dedicated tables |
| Large reports | Periodic scans/aggregations, ETL | Compute per query/job, scanned bytes, storage, egress | Warehouse / analytics engine |
| Full-text search | Keyword queries and ranking | Large indexes, shards, replicas, reindexing | Search engine |

These are **evaluation guidelines**, not mandatory splits. A relational DB can handle JSON or moderate full-text search at suitable scale; conversely, search engines get misused for transactional state they were never built to protect.

### Product Images Case Study

Consider 1 million product images averaging 3 MiB each, viewed 10 times/month on average. Raw storage alone is roughly **2.86 TiB** before compression, versioning, and metadata. Monthly reads hit **10 million GETs**, transferring nearly **28.6 TiB** if every view downloads the full 3 MiB original. CDNs, caching, resized variants, and egress fees can dominate total spend.

This is an illustrative scenario: not every page view pulls raw originals, caches shield origin requests, and some downloads abort. Measure **actual bytes crossing billable boundaries** for accurate forecasts.

## 12. Tracking Costs with Telemetry and Tooling

### 12.1. Database Metrics

Useful PostgreSQL checks:

```sql
-- Size of objects inside the current database;
-- does not represent WAL, replicas, or backups.
SELECT pg_database_size(current_database()) AS database_bytes;

-- Total footprint per table (including associated indexes).
SELECT
    schemaname,
    relname,
    pg_total_relation_size(relid) AS total_relation_bytes
FROM pg_stat_user_tables
ORDER BY total_relation_bytes DESC
LIMIT 20;
```

When profiling access load:

- `pg_stat_statements` (if enabled) tracks call counts, execution times, and I/O counters per query; statistics reset and depend on config.
- `pg_stat_database` provides aggregate block read/cache hit counters; not directly equal to vendor-billed I/O.
- `pg_stat_wal` (on supported versions) reports cumulative WAL generated via counters, not WAL bytes currently sitting on disk.
- Volume/cloud provider monitors report used/provisioned capacity, IOPS, throughput, replication lag, and actual billed usage.

**All cumulative counters require time deltas**, noting collection timestamps and handling counter resets. A single snapshot of `pg_stat_statements` cannot summarize a whole month.

### 12.2. Reconciling Invoices with Telemetry

Practical workflow:

1. Pull detailed invoices or cost exports grouped by service, account, region, workload, environment, and owner tags.
2. Collect telemetry on size, query load, requests, egress, backups, node hours, and ops labor.
3. Map each invoice line item to metrics sharing matching scope and units; investigate untagged/unmapped charges.
4. Compute unit costs per request, order, tenant, or useful dataset size.
5. Compare against forecasts; document variance drivers such as unexpected batches, added replicas, or stalled retention jobs.
6. Set cost alerts and budgets with defined remediation actions when trends breach limits.

Never expect `pg_database_size` to translate directly into invoice bytes. Billing may reflect **provisioned capacity**, replicas, node hours, logs, or metered I/O under vendor-specific rules.

### 12.3. Allocating Shared Costs Across Tenants

In a multi-tenant DB, storage can be split by footprint, while compute/I/O should also reflect query intensity and write load.

Example allocation:

```text
tenant_cost =
    tenant_direct_usage_cost
  + shared_cost × allocation_weight

Σ allocation_weight = 1 across allocated tenants
```

Consider weighting across storage bytes, write volume, query time, or request share; document the formula transparently. Never charge all DB costs to the tenant with the most stored bytes when another tenant runs CPU-heavy analytical queries.

## 13. Java Example: Estimating Monthly Spend from Rates and Usage

An internal tool can track usage, unit prices, and timestamps. The Java 17 snippet below computes basic line items using `BigDecimal` to avoid binary floating-point rounding errors:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MonthlyStorageCost {
    private static final BigDecimal THOUSAND = new BigDecimal("1000");

    private MonthlyStorageCost() {}

    public record Usage(
            long dbGiBMonths,
            long backupGiBMonths,
            long walArchiveGiBMonths,
            long billedIoRequests,
            long internetEgressGiB,
            long crossRegionGiB,
            int nodeMonths,
            int operationsHours) {

        public Usage {
            if (dbGiBMonths < 0 || backupGiBMonths < 0 ||
                    walArchiveGiBMonths < 0 || billedIoRequests < 0 ||
                    internetEgressGiB < 0 || crossRegionGiB < 0 ||
                    nodeMonths < 0 || operationsHours < 0) {
                throw new IllegalArgumentException("Usage cannot be negative");
            }
        }
    }

    private static BigDecimal money(long quantity, String unitRate) {
        return BigDecimal.valueOf(quantity).multiply(new BigDecimal(unitRate));
    }

    public static BigDecimal estimate(Usage u) {
        BigDecimal storage = money(u.dbGiBMonths(), "0.12");
        BigDecimal compute = money(u.nodeMonths(), "120");
        BigDecimal backup = money(u.backupGiBMonths(), "0.03");
        BigDecimal wal = money(u.walArchiveGiBMonths(), "0.03");
        BigDecimal io = BigDecimal.valueOf(u.billedIoRequests())
                .divide(THOUSAND, 8, RoundingMode.HALF_UP)
                .multiply(new BigDecimal("0.0002"));
        BigDecimal egress = money(u.internetEgressGiB(), "0.08");
        BigDecimal crossRegion = money(u.crossRegionGiB(), "0.04");
        BigDecimal monitoring = new BigDecimal("40");
        BigDecimal operations = money(u.operationsHours(), "35");
        BigDecimal restoreDrill = new BigDecimal("60");

        return storage.add(compute).add(backup).add(wal).add(io)
                .add(egress).add(crossRegion).add(monitoring)
                .add(operations).add(restoreDrill)
                .setScale(2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        Usage u = new Usage(
                1500, 800, 150, 80_000_000L,
                200, 50, 3, 20);
        System.out.println(estimate(u)); // 1402.50 (hypothetical USD)
    }
}
```

Limitations of this sample:

- Hypothetical rates are **hardcoded for illustration**, not real market prices; production calculators should load active rate cards and reconcile invoices.
- GiB-month inputs already follow the example's billing semantics rather than raw period-end sizes.
- I/O inputs represent **billable I/O operations**, not raw PostgreSQL block reads.
- For fractional quantities, tiered rates, runtime hours, or free tiers, use `BigDecimal`/`Duration` structures instead of forcing integer quantities.
- Discounts, minimum charges, tiered pricing, taxes, and multiple currencies should be modeled as explicit steps rather than opaque magic constants.

## 14. Reducing Costs Safely

A cost optimization succeeds only if business rules, latency, correctness, security, and recoverability remain intact.

| Action | Costs potentially reduced | What must be verified |
| --- | --- | --- |
| Fix N+1 and project minimal DTO columns | CPU/IO, query count, network | Returned fields and access checks remain unchanged |
| Add selective indexes | Query time/IO; may defer node upgrades | Indexes add storage and write amplification |
| Drop unused indexes | Storage, WAL, write duration | Confirm no rare yet critical query depends on them |
| Moderate batching | Round trips and commit overhead | Lock duration, WAL spikes, retries, memory |
| Cache with TTL/invalidation | DB reads and latency | Stale reads, RAM cost, consistency guarantees |
| Tier hot/cold data | Storage tier pricing | Retrieval speed, retrieval fees, retention |
| Archive/delete on schedule | Primary and backup sizes | Compliance, restores, tombstones, replica cleanup |
| Compress / change formats | Stored and transferred GB | CPU cost, compatibility, latency, queryability |
| Rightsize compute/replicas | Node-months or provisioned resources | Peak traffic, failover capacity, RTO/RTO |
| Trim debug logging | Log ingestion and retention | Preserve audit/incident investigation trails |
| Optimize ETL/report schedules | Compute, I/O, egress | Projection freshness and processing windows |

### Workflow for Selecting an Optimization

1. **Pick a target:** cut DB spend 15% this quarter or keep cost/1,000 orders flat as volume grows.
2. **Find the biggest driver:** use invoices and telemetry rather than guessing.
3. **Form a hypothesis:** e.g., "DTO projections and batch fetching will cut SQL queries/request from 51 to under 5".
4. **Measure baseline:** cost line items, query durations, p95 latency, I/O, lock waits, error rates, rollback rates.
5. **Test under realistic load:** verify load behavior, query/transaction correctness, and SLO/RPO/RTO compliance.
6. **Roll out and monitor:** track over a full billing cycle and adjust faulty projections.
7. **Document the decision:** option chosen, trade-offs, evidence, and review trigger.

Never migrate a stable database purely over cheaper per-GB disk pricing without accounting for migration effort, downtime, testing, vendor lock-in, backups, and historical data access.

## 15. Common Mistakes

**1. Deciding from GiB-month rates alone.** Queries, nodes, I/O, egress, replicas, backups, and labor often dominate bills.

**2. Double-counting space.** Adding `pg_indexes_size` onto `pg_total_relation_size`, or multiplying replication fees already bundled in service rates.

**3. Treating month-end size as monthly billable average.** Providers typically integrate over time or provisioned blocks with distinct rounding rules.

**4. Assuming every SQL statement equals one billable I/O.** DB caches, query plans, and provider metering differ; use actual billed units.

**5. Sizing from average traffic.** Peaks, batches, migrations, and failovers demand far more resources.

**6. Budgeting only production.** Staging, preview, CI environments, logs, snapshots, and backups also cost money.

**7. Deleting/moving data without checking retention.** Saving disk space by breaking audit trails or failing RPO/RTO is costly.

**8. Dropping indexes or replicas based on short-window stats.** Rare month-end queries or failovers can still be business-critical.

**9. Confusing resource savings with instant invoice savings.** Cutting CPU 30% on fixed nodes lowers bills only when downsizing or avoiding scale-ups, though it can improve SLOs immediately.

**10. Ignoring exit/migration costs.** Bulk data exports, driver/protocol rewrites, schema conversions, and cutover downtime can alter TCO conclusions.

## 16. Case Study: Architectural Cost Trade-Offs

An e-commerce product must retain years of order history, serve order history pages within SLO, generate hourly revenue reports, and preserve data for payment reconciliation.

Three proposals:

- **A:** Store all orders, reports, and files inside the relational DB, adding indexes for every screen.
- **B:** Store orders and transaction state in the relational DB; images/files in object storage; reports as scheduled rebuildable projections.
- **C:** Move everything to cheaper object storage with no transactional database.

Do not choose from storage unit prices alone. Evaluate:

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Order transactions & constraints | Supported by DB | Supported for core transactional data | Requires custom mechanisms; object storage does not replace SQL transactions |
| DB footprint & I/O | Can grow heavy with blobs and projections | Leaner DB in exchange for two-tier sync | Eliminates DB reliance at high engineering cost |
| Image/file serving | Proxied via DB | Direct GET/CDN from object storage | Direct GET/CDN from object storage |
| Reporting & search | Direct queries or materialized views | Lag-tolerant projections with rebuilds | Requires additional processing engine |
| Backup/restore | Heavy due to combined datasets | Separate policies for DB and objects | Must recover metadata, indexes, and operational state |
| Risks & staffing | DBA/tuning, index/blob cost | Sync, permissions, lifecycle | High build and consistency maintenance effort |

Option **B merits testing** for these requirements, though final choice depends on file sizes, query profiles, consistency rules, SLAs, staffing, and actual vendor pricing. Run a representative PoC measuring cost and latency before committing.

### Pre-Approval Design Checklist

- [ ] Cost scope, forecast horizon, and currency are explicit.
- [ ] Distinguished actual used, provisioned, and separately billed replica copies.
- [ ] Forecasted data growth, queries, transactions, and retention periods.
- [ ] Separately estimated compute, I/O, requests, egress, indexes, backups, logs, security, and ops labor.
- [ ] Reconciled rate cards against invoices/meters with zero double counting.
- [ ] Evaluated against peak workloads, SLOs, RPO, and RTO.
- [ ] Included growth scenarios and step-cost inflection points.
- [ ] Assigned owners for cost dashboards, budgets, alerts, and re-measurement cadences.
- [ ] Accounted for exit plans, data migration, and recovery costs on platform changes.

### Self-Check Questions

1. Why can a service with cheaper per-GB storage still incur a higher TCO?
2. When should provisioned GB-months be used instead of month-end GB for cost estimates?
3. Which cost lines and SLOs suffer when a Java/JPA loop issues 51 SQL queries instead of 1–5?
4. Why can adding an index simultaneously reduce read costs and raise write costs?
5. Under fixed node pricing, when does cutting query CPU by 30% immediately reduce cash spend?
6. When adding a standby node, what costs besides storage must enter the model?
7. Why must `pg_indexes_size` never be added to `pg_total_relation_size` for the same table?
8. Why must RPO/RTO and restore times be compared alongside backup costs?
9. Moving files from DB to object storage introduces which new cost drivers?
10. How can cost per 1,000 orders mislead if one team counts fulfilled orders while another counts all requests?
11. Which workload changes create step-function cost jumps despite linear data growth?
12. How do you prove a storage optimization cut bills without degrading service quality?

Assessing persistence cost means balancing **data, access patterns, reliability, and operations together**. A rigorous estimate states units, scope, assumptions, and formulas; a sound decision compares alternatives against shared functional, performance, consistency, and recovery requirements. With this discipline, Java teams choose schemas, indexes, storage models, and deployments grounded in real TCO and verify them continuously as traffic and data scale.
