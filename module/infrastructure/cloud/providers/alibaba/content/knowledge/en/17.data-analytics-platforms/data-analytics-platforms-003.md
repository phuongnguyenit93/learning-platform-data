# MaxCompute for Data Warehousing and Batch Processing on Alibaba Cloud

## 1. Real-World Problem: From Daily Transactions to T+1 Reporting

The Orders platform stores transaction records in ApsaraDB RDS/PolarDB, payment events from ACK applications, and log files in Object Storage Service (OSS), while business requires daily revenue reports broken down by merchant, product, and sales channel. Operations expects **T+1** reports by 07:00 AM: day T's business data must be ingested, cleansed, deduplicated, and aggregated before dashboards open. Analytical queries scanning hundreds of millions of rows must not choke the primary database handling checkout traffic.

**Alibaba Cloud MaxCompute (ODPS)** is a managed, distributed data processing platform suited for building **data warehouses**, running **batch analytical SQL**, processing large-scale datasets, and storing tabular data. Rather than operating Hadoop/Spark clusters for every job, data teams create **projects**, **tables/partitions**, and submit **SQL jobs** to MaxCompute. Data can arrive from RDS/MySQL, OSS, logs, DataWorks Data Integration, and other sources; schedules, dependencies, and alerts are orchestrated via DataWorks or another suitable orchestrator.

Within the **Data and Analytics Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson connects MaxCompute with building and operating Alibaba Cloud applications: VPC, RAM, OSS, ECS/ACK, RDS/PolarDB, DataWorks, Hologres, security, monitoring, scaling, and cost control.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Explain MaxCompute's place in warehouse/lakehouse architectures and distinguish it from RDS, Hologres, EMR, Flink, and OSS.
2. Understand **projects**, internal/external tables, partitions, lifecycle, distributed SQL jobs, and compute quotas.
3. Design **ODS → DWD → DWS → ADS** layered models with canonical sources, grain, keys, and time contracts.
4. Ingest batch data using **DataWorks Data Integration**, **Tunnel**, or appropriate OSS external tables.
5. Write MaxCompute SQL for partitioned tables, `INSERT INTO`, `INSERT OVERWRITE`, `ROW_NUMBER`, `GROUP BY`, and reconciliation checks.
6. Schedule **T+1** workflows using `bizdate`, DAG dependency models, late-event handling, and idempotent backfills.
7. Optimize via partition pruning, proper join strategies, data distribution, and compute resources while avoiding full-table scans.
8. Design RAM/MaxCompute/DataWorks permissions, PII protection, lifecycle, backup, and lineage traceability.
9. Monitor batch job failures, data SLAs, compute/storage/download billing, and execute an end-to-end lab.

**Key takeaway:** MaxCompute is an **analytical processing engine**; a succeeding `SELECT` does not automatically make a report right. Data quality, grain, workflow ordering, deduplication rules, change history, and revenue definitions are the engineering team's design responsibility.

## 2. When to Choose MaxCompute: Data Warehouse vs. OLTP Systems

| Service | Primary Role | Strengths | Do Not Use Instead Of |
|---|---|---|---|
| **MaxCompute** | Warehouse/lakehouse compute; large-scale batch SQL | Managed distributed SQL, partitions, separated storage/compute | Sub-few-millisecond per-request transactions like checkout |
| **RDS/PolarDB** | Relational transactional database (OLTP) | ACID, indexes/transactions, single-row updates | Scanning huge history with heavy reporting queries on primary |
| **OSS** | Object storage, data lake/raw files | Durable files/logs/Parquet/images, storage classes | Executing business JOIN/GROUP BY directly |
| **DataWorks** | Data integration, development, scheduling, governance | DAG dependencies, sync jobs, schedule parameters, operations | Replacing the MaxCompute SQL engine with the scheduler itself |
| **Hologres** | Real-time/interactive analytics, serving | Low-latency interactive queries, serves BI/dashboards | Running all T+1 ETL solely for ultra-low latency |
| **EMR** | Managed big-data ecosystem | Flexible Spark/Hive/OSS/compute | Default choice when MaxCompute batch SQL suffices |
| **Realtime Compute for Apache Flink** | Streaming/real-time transformations | Event-time/windowing and continuous updates | Simple T+1 batch warehousing when real-time isn't needed |

**Practical combination:** transactions are **written to RDS/PolarDB**, changes are synced to **MaxCompute**, `dws_sales_day` is computed via batch SQL, and results are pushed to **Hologres/BI** if dashboards demand interactive queries. Analytics reads from the warehouse rather than directly hitting the OLTP primary.

### 2.1. How Does T+1 Differ from Real-Time?

Suppose at 02:00 on **November 29, 2026**, a workflow aggregates data for **November 28, 2026**:

```text
Business date (T):        2026-11-28
Scheduler run time (T+1): 2026-11-29 02:00
Target partition:         ds='20261128'
Expected dashboard ready: 2026-11-29 07:00
```

T+1 describes daily scheduled **data freshness**, not a guarantee that running a job in the morning automatically targets the right date via `CURRENT_DATE`. Schedulers can be delayed, rerun, or backfilled; **business date must be an explicit parameter**, independent of the execution node's clock.

### 2.2. Data Accuracy Goals and SLAs

A `Succeeded` job only confirms the engine hit no errors; it can still emit missing records, duplicated revenue, or timezone-shifted dates. Also define:

- **Freshness:** partition `ds=20261128` populated before 07:00 AM.
- **Completeness:** payment event/order counts match source counts within tolerance.
- **Uniqueness:** each `payment_id` contributes valid revenue only once.
- **Validity:** `paid_amount >= 0`, valid status and currency.
- **Lineage:** traceable from `ads` back through `dws → dwd → ods → source`.
- **Recovery:** runbooks for partition reruns and post-incident reconciliation.

## 3. MaxCompute Architecture: Projects, SQL Engine, Storage, and Quotas

```mermaid
flowchart TB
    SRC["RDS/PolarDB, OSS, events, logs"] --> INTEG["DataWorks Data Integration / Tunnel / external tables"]
    INTEG --> ODS["MaxCompute project: ODS partitions"]
    ODS --> SQL["MaxCompute distributed SQL jobs"]
    SQL --> DWD["DWD cleansed facts"]
    DWD --> DWS["DWS aggregates"]
    DWS --> ADS["ADS reporting data"]
    ADS --> OUT["BI / Hologres / controlled export"]
    WORK["DataWorks scheduler and dependency DAG"] -. "orchestrates" .-> INTEG
    WORK -. "orchestrates" .-> SQL
    POLICY["RAM + project ACL/policy + LabelSecurity + audit"] -. "controls" .-> ODS
```

### 3.1. What Is a MaxCompute Project?

A **project** is the fundamental logical boundary for managing tables, data, users/roles, jobs, configuration, compute/storage, and billing. A project is not the same as a **DataWorks workspace**: a DataWorks workspace handles development, orchestration, and scheduling, whereas a MaxCompute project is the actual engine environment and data asset store.

Logical naming example:

```text
Project:     orders_warehouse_dev
Workspace:   orders_analytics_dev (DataWorks, bound to project)
Tables:      ods_payment_events, dwd_paid_payment_day,
             dws_merchant_sales_day, ads_revenue_dashboard
Partitions:  ds='20261128', ds='20261129', ...
```

Names are illustrative; real projects/regions must be provisioned by your organization. In production, isolate dev/test/prod via separate environments; never allow developers to run `DROP TABLE` on a prod project merely because they have permissions in DataWorks dev.

### 3.2. Compute–Storage Separation

MaxCompute stores tabular data optimized for analytics with platform-managed columnar/compressed distributed storage. Compute executes jobs separately using **quotas/resource groups** billed per purchase model. Storage documentation from September 2026 describes internal data as maintaining **three replicas by default** with a reference compression ratio around **6.5x**; real compression ratios depend on actual data and must not be used as exact billing commitments.

**There are no user-accessible ECS nodes to SSH into or attach disks per table.** Nevertheless, you must plan quotas, concurrency, storage retention, and scan limits because a single SQL query can still consume heavy resources and drive significant charges.

### 3.3. Conceptual Units

| Component | Meaning | Design Questions |
|---|---|---|
| **Project** | Engine workspace for data assets/permissions | Who owns it? Dev or prod? |
| **Internal table** | Data stored inside MaxCompute | Do you need speed/optimization for frequent SQL? |
| **External table** | Metadata mapping external data, e.g., OSS | Are OSS/Region permissions, formats, and schemas valid? |
| **Partition** | Logical division by `ds`, `hour`, `region`, etc. | Do queries filter on it to prune? |
| **Instance/job** | Single execution of SQL/MapReduce/Spark/etc. | Did it succeed? Duration? Data quality? |
| **Quota** | Allocated compute/concurrency resources | Are batch SLAs and budget met? |
| **Lifecycle** | Automatic table/partition reclamation by last-modified time | Does it conflict with retention or investigations? |
| **DataWorks task** | Scheduled integration/SQL node with dependencies | Which day does it run, and are upstreams done? |

## 4. Building a Layered Data Warehouse: ODS, DWD, DWS, and ADS

```text
Source RDS/PolarDB payment table       Source OSS payment events
                 \                      /
                  --> ODS (raw/near-raw) 
                           |
                           | cleanse + parse + deduplicate
                           v
                       DWD (atomic fact, stable grain)
                           |
                           | GROUP BY merchant/day
                           v
                       DWS (summary metrics)
                           |
                           | business semantics/report view
                           v
                       ADS (consumption-ready mart)
```

| Layer | Purpose | Example Table | Key Contract |
|---|---|---|---|
| **ODS** | Receives near-original source data with batch/event metadata | `ods_payment_events` | Source IDs, ingestion timestamp, schema version |
| **DWD** | Standardizes, cleanses, deduplicates at a defined grain | `dwd_paid_payment_day` | One row per confirmed payment per business day |
| **DWS** | Shared subject-oriented summaries | `dws_merchant_sales_day` | Grain `merchant_id, ds`; clear GMV definition |
| **ADS** | Serves specific dashboards/reports/BI | `ads_revenue_dashboard` | Dataset contract, access permissions, and SLA |

### 4.1. Grain First, SQL Second

**Grain** defines what **one row** represents. If DWD chooses one successfully paid `payment_id` as its grain, duplicate event deliveries will not inflate revenue. If DWS uses `merchant_id × business_date`, each merchant must have at most one row per day.

**Sample GMV definition:** total of `PAID` payments by payment date, excluding refunds in this metric. Refunds should have their own fact table, and net revenue should be defined separately. Never take current order status from a snapshot table and sum `amount` by update date, because orders transition through multiple states and get double-counted.

### 4.2. Event Time and Partition Date

Three timestamps:

- **Event time:** `paid_at` / when the transaction actually occurred.
- **Ingestion time:** when the system received the event or loaded it into the warehouse.
- **Processing/schedule time:** when the MaxCompute job executed.

T+1 models should set `ds` to the **timezone-normalized business date**. In Vietnam, `Asia/Ho_Chi_Minh` can be the standard, while multi-Region platforms must specify UTC conversions and any source daylight saving/timezone rules; never implicitly use `substr(timestamp_utc,1,8)` to compute local dates.

### 4.3. Source Mutation Semantics

A payment can transition `CREATED → AUTHORIZED → PAID → REFUNDED`. If ODS receives multiple events, DWD must distinguish:

- **Successful payment fact:** contributes to GMV once when PAID (deduped by payment ID and normalized business date).
- **Refund fact:** records separate refund ID/event rather than overwriting the PAID fact and erasing provenance.
- **Current payment status snapshot:** reflects only the latest state; never use as a substitute for a historical ledger.

Before writing SQL, lock the producer data contract: is payment ID globally unique; how many days late can events arrive; can `PAID` be canceled/reversed; what currency; does `amount` include tax/fees?

## 5. Loading Batch Data into MaxCompute

### 5.1. DataWorks Data Integration for MySQL/RDS/OSS

**DataWorks Data Integration** is the standard path for ingesting from diverse sources. For **batch synchronization**, configure source readers/destination writers, columns, filters, target partitions, DataWorks resource groups, and schedules. Documentation from August 2026 describes **batch, real-time, and synchronization solutions**; this lesson focuses on **T+1 batch**.

Example:

```text
RDS payment table / event outbox
    -> Data Integration batch reader (select changed rows by watermark)
    -> DataWorks resource group with source network access
    -> MaxCompute writer to ods_payment_events / ds='20261128'
    -> SQL DWD/DWS/ADS jobs on MaxCompute
```

**Do not treat batch `SELECT ... WHERE updated_at BETWEEN ...` as complete CDC.** It can miss hard deletes, updates sharing the same timestamp, late commits, open transactions, or key changes. For exact history, use a binlog/CDC solution or source outbox recording **source offset/LSN/event ID**. For batch extracts, use **high-water marks with overlap + dedup**, reconcile counts, and log committed watermarks.

### 5.2. Tunnel for Batch Upload/Download

MaxCompute provides **Tunnel** for import/export. Use **standard Tunnel** for batch file/CLI loads (e.g., `odpscmd`), while **Stream Tunnel** suits continuous/microbatch writes. Loaded data must match table/partition schemas and encodings; transport completion still requires verifying row counts and data quality.

**Do not use Tunnel as a SQL query engine**: Tunnel only moves data, while `GROUP BY` queries run in MaxCompute SQL. Large-scale exports also incur download costs/quotas and PII leakage risks.

### 5.3. OSS External Tables and Import-Then-Query

CSV/Parquet/ORC files in **same-Region OSS** can be mapped via external tables or imported into internal tables for repeated queries. External tables read directly from OSS; internal tables benefit from MaxCompute's storage/scan optimizations. OSS external table docs updated **October 29, 2026** recommend **importing into internal tables** for multi-query performance; OSS external tables carry a **2 GB per-file limit** under the documented modes.

```text
OSS/raw/payments/ds=20261128/part-0001.parquet
  -> OSS external table (metadata/schema)
  -> SELECT ... -> INSERT OVERWRITE TABLE ods_payment_events
  -> internal table for batch SQL
```

You must create a RAM Role allowing MaxCompute to access OSS, configure the role ARN/endpoint per documentation, and check data formats, `ds=...` paths, and bucket permissions. **Dropping an external table does not delete OSS objects**; however, deleting buckets/objects directly in OSS is destructive.

### 5.4. Choosing an Ingestion Path by Source

| Source | Ingestion Method | Pros | Pitfalls |
|---|---|---|---|
| RDS/PolarDB transactional tables | Data Integration batch/CDC | Clean SQL source integration, watermarks | Commit delays, hard deletes, network permissions, DB load |
| OSS CSV/Parquet/ORC | Data Integration/OSS external table/LOAD | Cheap for raw files and batch | Schema drift, encoding, small files, cross-region |
| SLS/logs | Connector-based data integration/batch export | Captures logs/events | PII and event-time boundaries |
| Queue/EventBridge | Integration via connector/landing path | Event-driven, CDC-capable | Duplicates/out-of-order and delivery semantics |
| Local lab file | `odpscmd` Tunnel | Easy for experimentation | Never use manual files as production pipelines |

## 6. Environment Setup: Project, Permissions, Network, and Compute Quota

### 6.1. Setup Checklist

1. Select a **Region** supporting MaxCompute, DataWorks, and your data sources; for OSS external tables, keep them in the **same Region**.
2. Create a **dev/lab** project in the MaxCompute Console if authorized. Carefully check project deletion impacts: deletion can be **irreversible**.
3. Configure appropriate compute quotas/billing and concurrency/cost budgets; never run uncontrolled labs on Production quotas.
4. Create a DataWorks workspace, bind the project, and choose a Data Integration resource group with network connectivity to RDS/OSS/MaxCompute.
5. Grant RAM permissions for console/API access and **MaxCompute project roles/ACLs** to create/read/write tables; the two layers **do not substitute for each other**.
6. Prepare a MaxCompute SQL editor (DataWorks ODPS SQL, SQL Analysis, MaxCompute client/Cloud Shell) and configure `CreateTable`, `Select`, and `Update/Alter` permissions properly.
7. Set up SLS/CloudMonitor/DataWorks Operation Center alerts, pipeline owner, SLA, and retention.

### 6.2. Network Resource Groups Are Not MaxCompute SQL Database Connections

DataWorks synchronization typically runs inside a **resource group** requiring connectivity to a MySQL source in a VPC. Once ODS is populated, a MaxCompute SQL job **does not necessarily** open direct network connections to the source. Separate troubleshooting accordingly:

- Source extractor fails due to IP whitelist/route/port 3306.
- MaxCompute SQL fails due to missing project/table/partition permissions.
- OSS external table fails due to role ARN/bucket policy/endpoint.

**Never open a public RDS endpoint or whitelist the entire Internet** just to fix a resource group connection error. Use private network paths, security groups, and approved IP ranges.

## 7. Partitioned Table Design for the Orders Example

MaxCompute supports creating **internal tables** with `PARTITIONED BY`. Partition keys **should not** repeat in the regular column list. Example using `ds=YYYYMMDD` at the end:

```sql
-- Run in the proper lab project context; never run in Production.
CREATE TABLE IF NOT EXISTS ods_payment_events (
  payment_id       STRING,
  event_id         STRING,
  order_id         STRING,
  merchant_id      STRING,
  amount           DECIMAL(18,2),
  currency         STRING,
  payment_status   STRING,
  event_ts         STRING,
  ingested_at      STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 30;

CREATE TABLE IF NOT EXISTS dwd_paid_payment_day (
  payment_id       STRING,
  order_id         STRING,
  merchant_id      STRING,
  paid_amount      DECIMAL(18,2),
  currency         STRING,
  paid_at          STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 365;

CREATE TABLE IF NOT EXISTS dws_merchant_sales_day (
  merchant_id      STRING,
  currency         STRING,
  paid_count       BIGINT,
  gross_amount     DECIMAL(28,2)
)
PARTITIONED BY (ds STRING)
LIFECYCLE 365;

CREATE TABLE IF NOT EXISTS ads_revenue_dashboard (
  merchant_id      STRING,
  currency         STRING,
  paid_count       BIGINT,
  gross_amount     DECIMAL(28,2)
)
PARTITIONED BY (ds STRING)
LIFECYCLE 90;
```

**Data is synthetic.** `amount` uses **DECIMAL**, never `DOUBLE`, when summing money. `currency` is included in the aggregation grain to avoid adding VND and USD together. `event_ts`/`ingested_at` use **lexicographically sortable ISO UTC strings** in the lab; Production should standardize on supported timestamp types with explicit timezone handling. `ds` represents the validated payment date, never derived implicitly from job execution time.

### 7.1. About `LIFECYCLE`

`LIFECYCLE n` manages data expiration: per September 2026 docs, reclamation uses the **LastModifiedTime** of a table/partition in **days**, scanned periodically by the system. In partitioned tables, partitions expire independently; a backfilled/overwritten partition updates its modified time so **its retention window shifts**. Do not interpret `LIFECYCLE 30` as "always keep exactly 30 business dates."

Set lifecycle strictly according to approved retention policies and legal holds. Production might require 90 days for ODS, multiple years for DWD, or OSS archival depending on industry/regulations. Lifecycle expiration is not a backup, and reclaimed data must not be assumed restorable on demand.

### 7.2. Partition Limits

2026 CREATE TABLE documentation states that MaxCompute supports up to **six partition levels** and a default limit of **60,000 partitions per table**, configurable per project. This is a technical limit, **not a recommendation to create 60,000 partitions**. Tiny partitions increase metadata overhead and job planning latency.

## 8. Partition Pruning and Defining `ds`

**Partition pruning** occurs when SQL includes `WHERE` predicates on partition keys, allowing the engine to skip irrelevant partitions. Good examples:

```sql
-- Good: direct predicate on the partition column.
SELECT merchant_id, COUNT(*) AS n
FROM ods_payment_events
WHERE ds = '20261128'
GROUP BY merchant_id;

-- Good: reading two consecutive days for reconciliation.
SELECT payment_id, payment_status
FROM ods_payment_events
WHERE ds BETWEEN '20261127' AND '20261128';
```

Examples to avoid by default:

```sql
-- Likely degrades pruning or gets blocked by full-scan policies.
SELECT COUNT(*) FROM ods_payment_events;

-- Filters on a data column without ds, potentially scanning many partitions.
SELECT COUNT(*) FROM ods_payment_events WHERE merchant_id='m001';
```

**Do not broadly enable `set odps.sql.allow.fullscan=true`** just to bypass full-table scan blocks. With 3 years of data, filtering accurately on `ds` dramatically lowers bytes scanned, runtime, and billing charges.

### 8.1. How to Choose Partition Keys

| Choice | Best For | Risk |
|---|---|---|
| `ds=YYYYMMDD` | T+1 daily warehouses, daily data | Very large single days need file/clustering tuning |
| `ds, hh` | Hourly windows, hourly backfill needs | 24× daily partitions; more metadata |
| `ds, region` | Region-driven processing/data sovereignty | Partition explosion if regions/tenants fragment |
| `merchant_id` as partition | **Usually unsuitable** with millions of merchants | Partition explosion and metadata overhead |
| Unpartitioned | Small dimension tables, low volume | Large fact tables suffer full scans |

**Do not partition by ultra-high-cardinality `order_id` or `user_id`** just to speed up point lookups; MaxCompute is not an OLTP indexed database. If instant point lookups are needed, use Hologres, RDS, or Redis depending on query characteristics.

## 9. Sample ODS Data and INSERT INTO vs. INSERT OVERWRITE

### 9.1. Creating a Partition and Inserting Sample Events

Run the following SQL in your authorized **MaxCompute lab project**, not in RDS/MySQL. Ensure the tables from Section 7 exist first:

```sql
ALTER TABLE ods_payment_events
ADD IF NOT EXISTS PARTITION (ds='20261128');

-- VALUES is for small demo datasets, never for uploading millions of rows.
INSERT INTO TABLE ods_payment_events PARTITION (ds='20261128')
VALUES
 ('p100','e100a','o100','m01',150000.00,'VND','PAID',
  '2026-11-28 09:10:00','2026-11-28 09:10:01'),
 ('p100','e100b','o100','m01',150000.00,'VND','PAID',
  '2026-11-28 09:10:00','2026-11-28 09:11:00'),
 ('p101','e101a','o101','m01',250000.00,'VND','PAID',
  '2026-11-28 12:00:00','2026-11-28 12:00:01'),
 ('p102','e102a','o102','m02', 90000.00,'VND','CREATED',
  '2026-11-28 13:00:00','2026-11-28 13:00:01');

SELECT payment_id, event_id, merchant_id,
       amount, payment_status, ds
FROM ods_payment_events
WHERE ds='20261128'
ORDER BY payment_id, event_id;
```

**Expected data:** four event rows in ODS, but **only two distinct PAID payments**: `p100` and `p101`. `p100` appears twice to test deduplication; `p102` is only `CREATED` so it does not count toward revenue.

`INSERT INTO` **appends** data. Rerunning the demo insert against the same partition without cleanup produces **eight rows** instead of blocking duplicates automatically. That is why you should not blindly use `INSERT INTO` for batch jobs requiring idempotent reruns. Real data needs event identities, watermarks, and pipeline-enforced unique business keys.

### 9.2. Difference Between `INSERT INTO` and `INSERT OVERWRITE`

| Statement | Effect | Common Use Case | Risk |
|---|---|---|---|
| `INSERT INTO TABLE ... PARTITION (...)` | Appends to partition | Appending raw logs/events by batch with downstream dedup | Replaying the same batch inflates rows |
| `INSERT OVERWRITE TABLE ... PARTITION (...)` | **Replaces the entire target partition contents** with the new SELECT | Rebuilding DWD/DWS/ADS for a specific business date | Can wipe out old partition data if input is missing or SELECT is wrong |
| `INSERT OVERWRITE TABLE ...` (unpartitioned) | Replaces entire unpartitioned table | Small approved snapshots | Can wipe the whole dataset |
| `LOAD INTO/OVERWRITE` | Loads external data per LOAD rules | Importing OSS/external data into MaxCompute | Command semantics and data impact differ from SQL INSERT |

MaxCompute documentation updated **September 30, 2026** confirms `INSERT OVERWRITE` replaces target table/partition data while `INSERT INTO` appends. Daily batch **idempotency** holds only when **inputs are stable**, the target partition is exact, and downstream layers are consistently recomputed or replaced. Running `OVERWRITE` with an empty source is a report-loss incident, not a "safe rerun."

### 9.3. Guarding Before OVERWRITE

In Production, before overwriting:

1. Verify the source partition has arrived completely and meets checksum/count thresholds.
2. Confirm the business date via scheduling/DataWorks parameter tests.
3. If input might be empty due to an upstream incident, **fail the upstream quality gate** instead of outputting an empty table.
4. Maintain a snapshot/recovery strategy (e.g., staging tables and platform-supported data versioning/backups).
5. Record before/after metrics and audit who executed the job/backfill.

## 10. DWD: Cleansing, Deduplicating, and Building Payment Facts

### 10.1. Example Business Rules

One DWD row = **one successfully paid `payment_id`** on the business date, with `amount >= 0` and valid currency. Duplicate PAID events contribute only one row via `ROW_NUMBER`. Refunds/chargebacks are modeled separately rather than silently subtracted inside the paid fact.

```sql
-- Recomputes specifically the 2026-11-28 partition; use bizdate in DataWorks.
INSERT OVERWRITE TABLE dwd_paid_payment_day
PARTITION (ds='20261128')
SELECT payment_id,
       order_id,
       merchant_id,
       amount AS paid_amount,
       currency,
       event_ts AS paid_at
FROM (
    SELECT payment_id, event_id, order_id, merchant_id,
           amount, currency, event_ts, ingested_at,
           ROW_NUMBER() OVER (
               PARTITION BY payment_id
               ORDER BY event_ts DESC, ingested_at DESC, event_id DESC
           ) AS rn
    FROM ods_payment_events
    WHERE ds='20261128'
      AND payment_status='PAID'
      AND payment_id IS NOT NULL
      AND merchant_id IS NOT NULL
      AND currency IN ('VND', 'USD')
      AND amount >= 0
) t
WHERE rn=1;

SELECT payment_id, paid_amount, currency
FROM dwd_paid_payment_day
WHERE ds='20261128'
ORDER BY payment_id;
```

**Expected result:** `p100` = 150,000 VND, `p101` = 250,000 VND, total 400,000 VND; `p102` excluded. **This SQL is a lab example** and does not yet handle payments updated to PAID across multiple business days, amount corrections, multi-currency FX conversion, refunds, chargebacks, or GDPR deletions.

### 10.2. Two Easily Overlooked Issues

**Source duplicates:** `p100` had two event rows on the same day. `ROW_NUMBER` with a deterministic `ORDER BY` picks one row. However, if two PAID events have different `amount` values, never blindly pick "latest" and move on: perform **business validation** and reconciliation against the authoritative payment ledger.

**Cross-day late events:** an event with `paid_at=2026-11-28 23:59` may be ingested on **November 29**. If ODS partition `ds` is the **ingest date**, querying `ds=20261128` misses it. This example **defines ODS `ds` as the business date**, assuming the ingestion pipeline routes late events back into the historical partition. If your system partitions ODS by `ingest_date`, you must map event dates and recompute DWD across an adequate late-arrival lookback window.

### 10.3. Deduplication Is Not a Uniqueness Constraint

Standard MaxCompute internal tables are analytical storage; do not assume they have an **enforced unique PRIMARY KEY** like RDS InnoDB. `ROW_NUMBER` is pipeline logic. If you need **row-level UPDATE/DELETE/MERGE** with ACID/upserts, investigate **Delta/transactional tables** per current engine features rather than applying MySQL SQL habits to ordinary tables.

### 10.4. DWD Quality Checks

```sql
-- Verify data grain: no payment_id has more than one row.
SELECT payment_id, COUNT(*) AS dup_count
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY payment_id
HAVING COUNT(*) > 1;

-- Must return 0:
SELECT COUNT(*) AS invalid_count
FROM dwd_paid_payment_day
WHERE ds='20261128'
  AND (payment_id IS NULL OR merchant_id IS NULL
       OR paid_amount < 0 OR currency IS NULL);

-- Observe record count and sample revenue total:
SELECT COUNT(*) AS paid_count,
       SUM(paid_amount) AS gross_paid
FROM dwd_paid_payment_day
WHERE ds='20261128';
```

Passing `dup_count=0` and `invalid_count=0` is not enough if **records are missing**. Reconcile counts and amounts against the source payment ledger by business date, checking filtered rows, late events, and schema versions. Across multiple currencies, never sum `SUM(amount)` across currencies to report "total revenue."

## 11. DWS/ADS: Aggregating Revenue with Clear Grain

### 11.1. DWS by Merchant and Currency

```sql
INSERT OVERWRITE TABLE dws_merchant_sales_day
PARTITION (ds='20261128')
SELECT merchant_id,
       currency,
       COUNT(*) AS paid_count,
       CAST(SUM(paid_amount) AS DECIMAL(28,2)) AS gross_amount
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY merchant_id, currency;

SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128'
ORDER BY merchant_id;
```

Expect one row: `m01, VND, 2, 400000.00`. Each DWS row has grain **merchant_id × currency × ds**; if a future change adds a `channel` dimension, update the data contract rather than silently altering grain and causing dashboards to double-count.

### 11.2. ADS for Dashboards

```sql
-- Lab illustration: ADS holds a daily snapshot; Production may add
-- conversion rates, refunds, orders, and comparison dimensions.
INSERT OVERWRITE TABLE ads_revenue_dashboard
PARTITION (ds='20261128')
SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128';

SELECT merchant_id, currency,
       paid_count, gross_amount
FROM ads_revenue_dashboard
WHERE ds='20261128';
```

**ADS in MaxCompute is not a direct transactional endpoint** for individual HTTP requests. If BI needs interactive queries in hundreds of milliseconds, consider exporting/syncing ADS to **Hologres** or a data serving system meeting that SLA instead of routing high-QPS frontend queries directly to MaxCompute.

### 11.3. Safe Publishing Workflow

```text
ODS source landing complete
  -> Validate ODS row count/schema/source watermark
  -> Build DWD for ds
  -> Validate DWD uniqueness/amount/required fields
  -> Build DWS for ds
  -> Reconcile DWD ↔ DWS amounts per currency
  -> Build ADS for ds
  -> Publish data-ready marker/metadata
  -> Dashboard reads only completed ds
```

If DWD fails its quality gate, **block ADS publication**. `INSERT OVERWRITE` succeeding alone does not prove valid data. You may keep staging/versioned tables before swapping serving partitions, per platform features and team standards.

## 12. DataWorks Workflows: T+1, bizdate, Upstream Dependencies, and SLAs

**DataWorks** manages schedules and dependencies while MaxCompute executes SQL. Per DataWorks documentation from **September–October 2026**, workflows arrange nodes in a **DAG**; a job instance only runs once its scheduled time arrives **and its upstream dependencies** are satisfied. Illustration:

```mermaid
flowchart TD
    SYNC["01 sync_rds_payments_to_ods\nData Integration, ds=bizdate"] --> Q1["02 validate_ods\ncount, watermark, invalid rows"]
    Q1 --> DWD["03 build_dwd_paid_payment_day\nMaxCompute SQL"]
    DWD --> Q2["04 validate_dwd\nunique payment + source recon"]
    Q2 --> DWS["05 build_dws_merchant_sales_day"]
    DWS --> Q3["06 reconcile_dws"]
    Q3 --> ADS["07 build_ads_revenue_dashboard"]
    ADS --> PUB["08 publish_ready_marker + alert"]
```

### 12.1. Business Date Differs from Scheduled Date

DataWorks distinguishes two time bases:

- `$bizdate` or `${yyyymmdd}`: **business date**, which in a daily T+1 schedule is typically **the day before the scheduled date**.
- `$cyctime` or `$[yyyymmddhh24miss]`: **scheduled instance time**, not when execution actually starts.

For example, if a node is scheduled for 02:00 on November 29, 2026, yet resource queuing delays execution until 03:30, **bizdate remains 20261128**. Never replace the source partition with `CURRENT_DATE` and risk shifting dates when jobs run late.

### 12.2. Declaring Parameters in DataWorks ODPS SQL

Inside node code:

```sql
-- Code for use in DataWorks; placeholders must be resolved by DataWorks.
INSERT OVERWRITE TABLE dws_merchant_sales_day
PARTITION (ds='${bizdate}')
SELECT merchant_id, currency,
       COUNT(*) AS paid_count,
       CAST(SUM(paid_amount) AS DECIMAL(28,2)) AS gross_amount
FROM dwd_paid_payment_day
WHERE ds='${bizdate}'
GROUP BY merchant_id, currency;
```

Under **Scheduling Settings → Scheduling Parameters**, map **`bizdate = $bizdate`** (or an appropriate custom expression) so scheduled runs substitute `${bizdate}` with `20261128`. When running **directly in the MaxCompute SQL editor/odpscmd** without DataWorks parameter substitution, **replace placeholders with literal dates or your tool's parameter mechanism**; submitting unresolved placeholders to the engine will fail.

### 12.3. Pre-Publish Schedule Checks

1. Configure explicit dependencies between nodes rather than relying solely on staggered clock times (01:00, 02:00, 03:00).
2. Test a **fixed business date** in dev to confirm templates resolve accurately.
3. Set timeouts, retry policies, owners, and priority/quotas per SLA; enable retries only for known idempotent jobs.
4. Deploy from DataWorks Data Studio to Operation Center following approval workflows.
5. Inspect **generated scheduling instances**, dependency wait times, data quality outputs, and delay alerts.
6. In production, never disable upstream checks to "force the DAG through" when data is incomplete.

### 12.4. Limitations of `$bizdate`

If ingesting by local calendar day while source timestamps are UTC, do not grab `$bizdate` assuming every event belongs to that partition. `$bizdate` only passes the **target processing date**; mapping source timezones to business dates must live in the data contract and extractor logic.

## 13. Incremental Loads, Watermarks, Late Arrivals, and Backfills

### 13.1. Full Snapshots vs. Incremental Loads

| Load Type | Mechanism | Best For | Risks |
|---|---|---|---|
| **Daily full snapshot** | Copies entire source table daily | Small dimensions, low data volume | High source load/cost as data grows |
| **Incremental by `updated_at`** | Fetches changes after watermark | Large OLTP tables with reliable update timestamps | Hard deletes, late commits, identical timestamps |
| **CDC/binlog** | Captures insert/update/delete events from transaction logs | High-accuracy change capture | Offsets, transaction ordering, schema evolution |
| **Append-only event stream** | Appends immutable events with IDs | Orders/payments/event sourcing | Duplicates/out-of-order requiring dedup |
| **OSS partitioned files** | Loads files by date prefix/batch manifest | Batch uploads, logs | Missing files, partial uploads, schema drift |

### 13.2. Never Commit a Watermark Before the Data

```text
Extract source up to watermark W2
   -> Write ODS partition (landing/staging)
   -> Validate source count/checksum / quality
   -> Commit batch metadata: last_successful_watermark = W2

If failure occurs before quality gate:
   -> DO NOT advance last_successful_watermark
   -> rerun W1..W2 with overlap + dedup/overwrite
```

Where event sources expose official commit timestamps/offsets, prefer the **authoritative log offset**. If only `updated_at` is available, add an overlap window sized to SLA and deduplicate by source ID/version. **Never use `MAX(updated_at)` from the ingested batch as a safe watermark** if the source can have late-committing transactions or clock skew.

### 13.3. Late Arrivals and Data Correction Windows

Suppose November 28 closes at 04:00 on November 29, yet a payment event timestamped November 28 arrives at 06:00. Three strategies exist:

1. **Hard cutoff:** send late events to an exception queue for separate adjustment; the business understands T+1 numbers are provisional.
2. **Sliding reprocess window:** recompute the last 3–7 business dates nightly via `INSERT OVERWRITE` per partition, provided ODS retains late events.
3. **Correction ledger:** maintain versioned, audited adjustments supporting "as of" reporting and replay.

Do not assume every organization permits yesterday's published figures to change silently on rerun. For closed financial periods, corrections may need to be recorded as **audited adjustments** rather than silently overwriting history.

### 13.4. Safe Backfills

Backfilling differs from rerunning a single failed job: it can touch hundreds of partitions and spike compute/storage. Runbook:

1. List the exact **business dates and tables** requiring rebuild.
2. Lock the code version, schema, payment/refund classification rules, and batch watermarks.
3. Verify raw/ODS retention still holds the data; if lifecycle expired a partition, restore from source first.
4. Test on a **dev/staging sample** with quality gates and daily reconciliation.
5. Split backfills into **small batches** with capped quotas/concurrency so they do not starve T+1 SLA jobs.
6. `OVERWRITE` exact partitions, propagating DWD → DWS → ADS in dependency order.
7. Publish data-ready markers/corrected report versions and notify stakeholders of metric revisions.
8. Audit approvers, query/job IDs, before/after counts/amounts, and costs.

**Never** use `INSERT INTO` to backfill aggregates if it can double-count, and never run `INSERT OVERWRITE` onto Production partitions while upstream quality is failing.

## 14. External OSS Tables, LOAD, and Lakehouse Data

### 14.1. Internal vs. External Tables

| Factor | Internal Table | OSS External Table |
|---|---|---|
| Where data lives | MaxCompute managed storage | Mapped OSS path |
| Repeated-query optimization | Often better via internal format/engine | Depends on file format, directory layout, and OSS I/O |
| Dropping table metadata | Affects MaxCompute data per command/lifecycle | Dropping metadata does not delete OSS objects |
| Read permissions | Project ACL/policy/labels | Project permissions **and** RAM Role/OSS policy |
| Partition pruning | Uses internal partition metadata | Requires properly mapped OSS partition paths |
| Use case | Frequently queried DWD/DWS/ADS | Raw files/data lake, occasional query/import |

### 14.2. Example External Table SQL (Replace Placeholders)

```sql
-- Syntax template; MUST replace OSS endpoint/bucket/role and actual format.
-- For open-source formats like PARQUET, check session settings:
SET odps.sql.hive.compatible=true;

CREATE EXTERNAL TABLE IF NOT EXISTS ext_orders_parquet (
    payment_id STRING,
    order_id STRING,
    merchant_id STRING,
    amount DECIMAL(18,2),
    currency STRING,
    payment_status STRING
)
PARTITIONED BY (ds STRING)
STORED AS PARQUET
LOCATION 'oss://OSS_CLASSIC_ENDPOINT/BUCKET/raw/orders/';

-- Once partitions are created/registered per format and layout:
SELECT payment_id, order_id
FROM ext_orders_parquet
WHERE ds='20261128';
```

**Do not run verbatim:** location and OSS Role/ARN are placeholders. Per documentation, OSS external tables require the **same Region** as the MaxCompute project, compatible file formats/schemas, the **classic network endpoint** where specified, appropriate file sizes, and an authorized role. For multi-level paths, partitions must be created/registered via supported modes; **merely declaring `PARTITIONED BY` does not guarantee queries scan the whole prefix correctly**.

### 14.3. When Should You LOAD into an Internal Table?

If the same OSS dataset is analyzed dozens of times, importing it into an internal table reduces round trips and leverages internal storage optimizations. MaxCompute supports `LOAD INTO` (append) and `LOAD OVERWRITE` (replace) under source/target constraints; understand their effects on partitions and permissions. Whether using `LOAD` or `INSERT`, quality gates still apply.

### 14.4. Why Small Files and Schema Drift Are Dangerous

- Tens of thousands of tiny Parquet/JSON files create heavy listing/open overhead and numerous small tasks.
- A column changing from DECIMAL to STRING in newer files can break queries or cause silent parse errors.
- Spaces/special characters in OSS paths, un-restored Archive objects, or cross-region buckets can break external reads.
- Schema changes require **contract versioning and migration/compatibility plans** rather than implicit risky casts.

For multi-engine lakehouse needs, evaluate **Data Lake Formation/Open Lake** per version and catalog governance; do not assume every OSS file type or Hudi/Iceberg/Delta feature behaves identically across all MaxCompute releases.

## 15. MaxCompute SQL: Data Types, Window Functions, and OLTP Pitfalls

MaxCompute supports analytical SQL with `JOIN`, `GROUP BY`, aggregates, window functions, SQL UDFs, and extensions. Although familiar, **not every MySQL statement runs as-is**. Pick the right data type version/SQL dialect and consult engine documentation.

### 15.1. Picking the Right Types from the Source

| Data Category | Recommendation | Pitfall to Avoid |
|---|---|---|
| Business IDs | `STRING` if prefixed, leading zeros, or UUID | Casting `"000123"` to integer and losing zeros |
| Counts | `BIGINT` | `INT` overflowing at high event volumes |
| Currency | `DECIMAL(p,s)` sized for range and scale | `DOUBLE` causing accumulation rounding drift |
| Time | `DATE`, `DATETIME`, `TIMESTAMP` per dialect | Timezone/precision confusion, unchecked casts |
| Text/JSON | `STRING`, struct/map per type version | Parsing JSON manually via substrings |
| Status | `STRING` with controlled vocabulary | Treating `paid`, `PAID `, and `Success` as three statuses |
| Boolean flags | `BOOLEAN` or explicit type | Storing `'false'` as string and mis-evaluating truthiness |

ODS can keep raw values alongside `source_schema_version`, `source_offset`, and `ingested_at`; DWD casts **explicitly** and logs conversion failure counts. Never silently drop unparseable rows while marking quality gates successful.

### 15.2. Deduplicating with ROW_NUMBER

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` assigns ranks to rows sharing a key. The `ORDER BY` clause must break ties deterministically when timestamps match; otherwise results fluctuate across runs.

```sql
-- Inspect duplicate keys in ODS for a single day.
SELECT payment_id, COUNT(*) AS copies
FROM ods_payment_events
WHERE ds='20261128'
GROUP BY payment_id
HAVING COUNT(*) > 1;
```

With CDC sources, order by `source_commit_version`, `binlog_position`, or a meaningful event sequence rather than `ingested_at` alone. If a payment undergoes multiple valid adjustments, keeping only the "latest" row can erase history; decide between **event facts** and **latest snapshots** before picking a window function.

### 15.3. Joins and Duplicate Dimensions

If dimension `dim_merchant` has two rows for the same `merchant_id`, a `JOIN` can **double revenue** while SQL finishes without error. Before joining, enforce key uniqueness/version validity (SCD Type 2) and join on effective time when needed:

```text
Fact payment p100 -> merchant m01
Dimension merchant m01 has two active rows
JOIN output -> two rows for p100, amount duplicated!
```

Every dimension used in calculations must publish its **grain, uniqueness, and effective_from/effective_to**—for example, one active row per merchant or version-bounded historical records.

### 15.4. Batch SQL Differs from OLTP

- Never treat MaxCompute as a per-request user lookup engine (`SELECT ... WHERE order_id=?`) unless using a dedicated serving design.
- Do not assume primary keys, foreign keys, and `UPDATE ... WHERE id=?` behave like RDS on **ordinary tables**.
- `INSERT OVERWRITE` rewrites a partition; it is not an in-place single-row update.
- `LIMIT 100` without a partition filter **does not guarantee only 100 rows are scanned** for billing purposes.
- Avoid writing Python/Java UDFs for `CAST`, `CASE WHEN`, or built-in aggregates; UDFs add overhead and require package/security/version management.
- For CTAS/LIKE SQL, check lifecycle and partition properties: **CTAS does not automatically copy partition definitions from the source table** per 2026 docs.

## 16. Performance: Reduce Data Scanned Before Adding Compute

### 16.1. Optimize in Order of Impact

1. **Partition pruning:** always filter `WHERE ds=...` or explicit ranges on fact tables.
2. **Column pruning:** `SELECT` only needed columns; avoid `SELECT *` on wide tables.
3. **Filter early:** filter status/currency/date before joins/aggregations when semantics allow.
4. **Avoid wasted shuffles:** `GROUP BY` at the right grain; balance join keys and deduplicate upstream.
5. **Mitigate data skew:** null join keys or hot merchants can stall single reducers/stages.
6. **Shrink dimensions/broadcast:** try engine-supported broadcast/MapJoin for small tables; check plans and avoid forcing it on large tables.
7. **Manage file sizes/partition counts:** avoid excessive partitions or tiny OSS files.
8. **Resources/quotas:** only after SQL is sound, increase quotas/concurrency or adjust batch windows.

### 16.2. Partition Pruning vs. Full Scan

Suppose a fact table has 365 daily partitions of 100 GiB each. A query needing only yesterday should reference `ds` directly. If missing filters force reading everything, scanned volume grows massively. Actual bytes and cost depend on compression, columns read, optimizer behavior, and billing mode; never estimate exact cost solely from partition count.

```sql
-- Avoid for daily dashboards:
SELECT merchant_id, COUNT(*)
FROM dwd_paid_payment_day
GROUP BY merchant_id;

-- Better when dashboard only needs a specific day:
SELECT merchant_id, COUNT(*)
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY merchant_id;
```

In some projects, full scans on partitioned tables are blocked unless explicitly enabled. **Do not disable safeguards as a performance fix**; fix filter predicates and data models.

### 16.3. Join Skew from Hot Keys

Suppose 80% of rows belong to merchant `m01`; a `JOIN/GROUP BY merchant_id` funnels most data to a small set of shuffle tasks. Even with large compute quotas, one stage drags on.

| Symptom | Diagnosis | Remediation |
|---|---|---|
| A few tasks lag severely | Skewed hot key or oversized partition | Inspect key distribution; repartition/salt where math allows |
| Unusually large scan bytes | Missing `ds`, `SELECT *`, bad input | Push filters/projections, fix data contract |
| DWS rows double-counted | Duplicate dimensions or many-to-many join | Uniqueness checks, join grain, effective timestamps |
| Small input yet slow startup | Excessive partition metadata, quota queueing | Coalesce data/partitions, inspect job scheduling |
| Slow external OSS queries | Tiny files, OSS rate/bandwidth, SerDe | Import internal or compact files appropriately |

When using **salting** to resolve aggregation skew, you must re-aggregate across salt buckets afterward to preserve exact business results. Never apply salting to `COUNT(DISTINCT)` or transaction semantics without proving equivalence.

### 16.4. Execution Plans and Measurement

When permissions/engine support allow, inspect **EXPLAIN/plan diagnostics**, job logs, task/stage metrics, and scanned bytes/CPU/IO in the MaxCompute Console/DataWorks Operation Center. Track:

- Runtime and quota queue wait time.
- Data scanned/read/written and partitions touched.
- Shuffle bytes, stage skew, and rejected records.
- Source ingestion delay and data-ready publication time.
- Quality gate results and reconciliation totals.

A job dropping from 15 to 10 minutes is not necessarily cheaper if it consumes four times the compute quota. Evaluate **compute cost, duration, freshness, and correctness** together.

## 17. Security: RAM, MaxCompute Roles, DataWorks, and Sensitive Data

### 17.1. Three Independent Permission Layers

| Layer | Where Managed | Controls What? |
|---|---|---|
| **RAM / Cloud API** | Alibaba Cloud RAM | Who can create projects, call Console/OpenAPI, access OSS/RDS per policy |
| **MaxCompute project** | MaxCompute users/roles, ACL/policy/labels | Who can SELECT/UPDATE/CREATE/ALTER/DOWNLOAD on tables/data |
| **DataWorks workspace** | DataWorks roles and dev/prod environments | Who can author, review, deploy, and schedule tasks |

Holding **DataWorks workspace editor** does not automatically grant `SELECT` on Production MaxCompute tables. Holding RAM permission to create projects does not automatically grant table read access inside every project. Apply least privilege per service account, data engineer, analyst, and BI role, and never share primary-account AccessKeys.

### 17.2. Example Role Design

| Principal | Appropriate Permissions | Unnecessary Permissions |
|---|---|---|
| Data Integration executor | Read required sources, write `ods_payment_events` in target project/partition | DROP entire project |
| DWD transformer | SELECT ODS, write DWD | Unnecessary raw PII outside input contract |
| DWS/ADS transformer | SELECT DWD, write DWS/ADS | Create projects/buckets/networks |
| Analyst | SELECT vetted ADS | SELECT raw payment PII / download entire sources |
| Auditor/SRE | Read logs/lineage/jobs/metrics per role | Overwrite historical revenue |
| Security owner | Approve labels/masking/download policies | Run manual SQL under operational accounts |

### 17.3. Label-Based Access Control

MaxCompute supports **LabelSecurity** to classify table/column sensitivity levels and user/role clearance levels, configurable by project owners per procedure. Documentation from **May 2026** notes this feature is **disabled by default**; when enabled, users need both **SELECT permission** and sufficient sensitivity label clearance.

For example, `customer_phone`, `identity_number`, and `payment_token` require higher protection than `merchant_id` or aggregated metrics. Never grant analysts "access to everything" just to count revenue; **mask/tokenize** prior to DWD/ADS as needed. Never store raw card PANs or secrets in ordinary warehouse columns.

### 17.4. OSS External Tables and Service Roles

When MaxCompute reads OSS external tables, configure a RAM Role with `GetObject/ListBucket` scoped to the exact bucket/prefix per mode and attach the role ARN per docs; avoid account-wide `oss:*`. For RDS sources, ensure the DataWorks resource group has a network path and a DB user restricted to `SELECT` on synchronized tables; never use the root DBA password.

### 17.5. Encryption, Auditing, and Recoverability

- MaxCompute provides platform-managed storage; verify KMS/encryption-at-rest settings, network controls, and Region/edition support.
- Control exports/downloads: manage download permissions, request audits, and restrictions on exporting data out of the Region.
- Never store AccessKeys, passwords, or signed OSS URLs in SQL sources, SLS logs, or submission CSVs.
- Track source-to-target lineage and overwrite/backfill timestamps for metric traceability.
- Coordinate lifecycle, backup retention, project deletion, and data governance; **three storage replicas do not replace backups/restores** against bad writes or logical deletions.

## 18. Batch Operations: Metrics, Alerts, Failures, and Outputs

### 18.1. Two Independent Observability Streams

**Execution infrastructure:** sync duration, queue wait times, MaxCompute instance success/failure, quota usage, SQL errors, retry counts, data scanned, OSS/RDS connectivity.

**Data quality:** on-time partition arrival, count/amount reconciliation, duplicate payment IDs, nulls in critical fields, valid currencies, latest source event timestamp, late arrivals, and DWS/ADS consistency.

Never equate `Succeeded` job status with meeting data SLAs. A batch writing 0 rows because a source job targeted the wrong `ds` can still report engine success.

### 18.2. Monitoring and Response Table

| Metric | Example Alert | Response |
|---|---|---|
| `ods_ready` | Not complete by 03:00 | Check source/Data Integration, quota/network |
| `dwd_uniqueness` | Duplicate `payment_id` in DWD | Block DWS, inspect dedup logic |
| `row_count_delta` | Drops past threshold vs. source | Block publish, check filters/lateness |
| `amount_reconciliation` | Variance by currency > threshold | Inspect source ledger, refunds, rounding |
| `job_duration` | DWS runs 2× baseline | EXPLAIN, skew, quota wait |
| `data_freshness` | Dashboard lacks day T's `ds` at 07:00 | Data incident; keep prior version and show stale banner |
| `storage_lifecycle` | ODS partition nearing expiration before backfill | Archive or extend retention with approval |
| `cost_spike` | Sharp rise in scan/compute/storage | SQL regression/full scan, small files, retries |
| `security_change` | Role/LabelSecurity/download policy changed | Audit and security review |

### 18.3. Technical Retries vs. Business Reruns

- **Transient infrastructure failures:** MaxCompute jobs can be retried up to a cap if statements are idempotent and inputs are complete.
- **Data-quality failures:** do not retry identical SQL infinitely; fix source/rules or quarantine bad records.
- **Backfills/corrections:** explicitly document partition lists, data owners, versions, and publish changelogs.
- **Systemic incidents:** if RDS, OSS, or quotas fail globally, pause downstream DAGs and protect sources instead of launching hundreds of concurrent retries.

## 19. MaxCompute, DataWorks, and OSS Costs: Optimizing the Right Items

Per MaxCompute docs updated **October 10, 2026**, billable items can include **storage, compute, and downloads**, with pay-as-you-go or subscription resource plans. Additional charges cover DataWorks resource groups/scheduling/features, OSS storage/requests/traffic, DTS/networking, and BI/serving systems as used.

| Item | Cost Driver | Optimization |
|---|---|---|
| **MaxCompute storage** | Internal tables, compressed size, retention duration | Appropriate lifecycle retention, drop unneeded intermediates |
| **Backup storage** | Usage beyond free retention per policy | Lock retention and restore requirements |
| **SQL compute** | Job scan/CPU/compute resources per billing model | Partition pruning, query plan optimization, cut full scans |
| **Subscription quota** | Reserved capacity and utilization | Right-size for peak batch windows and concurrency |
| **Downloads/exports** | Data exports per rules/volume | Avoid repeatedly exporting raw tables locally |
| **DataWorks** | Data Integration resource groups/edition/scheduler | Stagger schedules, cut redundant syncs |
| **OSS** | Files, storage classes, requests, egress | Same-Region internal endpoints, columnar formats |
| **Monitoring/audit/BI** | SLS/CloudMonitor/Hologres/BI when used | Sampling, retention, lean data marts |
| **Source OLTP** | RDS CPU/IO/network during extraction | Avoid heavy full copies during checkout peaks |

**Do not publish fixed USD rate tables** because Regions, editions, subscriptions, quotas, and policies change. Check the **Pricing Calculator**, MaxCompute billing reports, and project/resource-tagged invoices prior to approval.

### 19.1. Conceptual Cost Formula

```text
Monthly_total_cost ≈
  MaxCompute_compute_jobs_or_quota
  + MaxCompute_storage_GB_hours
  + backup_storage_beyond_free_retention
  + data_download_charges
  + DataWorks_integration_resource_groups
  + OSS_storage_requests_transfer
  + source_RDS_read_load
  + downstream_Hologres_BI_and_monitoring
```

For example, adding `WHERE ds=...` on a 365-partition table can sharply lower scanned bytes, yet actual savings depend on your specific **compute** billing model. Never assume costs scale strictly linearly with compressed GiB; inspect billable metering and job statistics.

### 19.2. Lifecycle and Unintended Retention Costs

In an ODS table with a 30-day lifecycle, partitions expire 30 days after **LastModifiedTime**; backfilling an older partition resets its timer. A daily pipeline rewriting **all 365 partitions** can accidentally retain data far longer than intended. Periodically audit partition counts, modification ages, table bytes, and legal policies; never use lifecycle as a substitute for data ownership.

## 20. Troubleshooting: Slow Batches, Wrong Figures, or Stalled Jobs

### 20.1. Ordered Diagnostic Flow

```text
Dashboard missing day T metrics?
  |
  +-- Did DataWorks generate the instance with right schedule/bizdate?
  |       |
  |       +-- Is an upstream dependency Waiting/Failed?
  |
  +-- Did Data Integration load ODS for day T's ds?
  |       |
  |       +-- RDS network/DB user/filter/watermark?
  |       +-- OSS endpoint/role/file/schema/partition registration?
  |
  +-- Did ODS quality gate count/amount/schema PASS?
  |
  +-- Did MaxCompute DWD SQL succeed?
  |       |
  |       +-- Missing table/partition/permissions, data types?
  |       +-- Full scan, skew, quota wait, resource timeout?
  |
  +-- Did DWS/ADS overwrite the exact ds=T partition?
  |
  +-- Did Source vs. DWD vs. DWS reconciliation pass?
  |
  +-- Is the Dashboard/BI reading the right project/endpoint/partition?
```

### 20.2. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Table not found` | Wrong project/schema/table name or undeployed DDL | Verify environment project context and table existence |
| `Partition not found` / 0 rows | Wrong `ds`, partition uncreated/unloaded, wrong schedule date | Check `SHOW PARTITIONS`/metadata and bizdate |
| `Permission denied` on SELECT | Missing `Select` grant or blocked by LabelSecurity | Check RAM, project ACL/labels; never grant Admin blindly |
| DataWorks sync fails to reach MySQL | VPC/resource group route, whitelist, RDS credentials | Check network connectivity and source privileges |
| OSS external table unreadable | Region mismatch, role ARN, SerDe, path/format, archived objects | Verify classic endpoint, OSS Role, partition mappings |
| DWD rows grow on rerun | `INSERT INTO` append or upstream duplicates | Switch to idempotent staging/partition overwrite and dedup |
| DWS GMV doubled | Duplicate `payment_id`, many-to-many dimension join | Verify grain, uniqueness tests, source reconciliation |
| DWS returns 0 rows despite SQL success | Empty ODS partition, wrong `ds`, overly strict filter | Block publish, inspect counts and data contract |
| Job slows down after data growth | Multi-partition scan, large join, skew/small files | Filter `ds`, inspect plan/metrics, split workloads |
| Job `Waiting` too long | Upstream incomplete or quota/concurrency exhausted | Check Operation Center dependencies and compute quotas |
| Old date backfill lacks input | ODS lifecycle expired data or raw source gone | Restore source/OSS archive before reprocessing |
| Schema change breaks SQL | Source changed type/column, SerDe/DDL outdated | Version schemas, cast safely, test in Staging |
| Report off by one day | Timezone conversion or `bizdate` mapping error | Check event/business date vs. schedule time |
| Sudden bill spike | Full scans, failed retries, storage lifecycle, exports | Review job stats/billing and recent queries |
| External data incomplete | Partial upload, manifest not ready | Read only published/committed batch files |

### 20.3. Read-Only Diagnostic SQL

```sql
-- Is there input for day T?
SELECT COUNT(*) AS ods_rows,
       COUNT(DISTINCT payment_id) AS ods_payment_ids
FROM ods_payment_events
WHERE ds='20261128';

-- Count DWD by currency; never combine VND and USD into one sum.
SELECT currency, COUNT(*) AS payments, SUM(paid_amount) AS amount
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY currency;

-- Verify DWS aggregation completed.
SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128'
ORDER BY merchant_id;
```

Run these queries using an authorized user. Avoid **exporting sensitive raw ODS data** just to attach to support tickets; prefer aggregate metrics, anonymized IDs, and job instance logs.

### 20.4. Runbook When Numbers Are Wrong

1. Flag the dashboard as **data delayed/provisional** instead of silently serving bad metrics.
2. Pause **ADS publication** for the affected partition to avoid overwriting verified data.
3. Capture job instance IDs, code versions, bizdate, source watermarks, row counts, and SQL plans/billing.
4. Isolate along the DAG: source → ODS → DWD → DWS → ADS; find the first diverging step.
5. Fix source/transform/quality gate and rehearse in Staging with the exact business date.
6. Execute a **targeted backfill with an explicit partition list**, quality gates, and reconciliation—never run arbitrary full scans.
7. Republish only after data/business owner sign-off; record correction timestamp and report impact.
8. Add automated tests/monitoring so the same failure is caught next time.

## 21. Lab: Building a T+1 Payment Warehouse from ODS to ADS

### 21.1. Scope and Safety Requirements

Execute in an authorized **MaxCompute lab project** with table creation permissions and approved quotas/budget. A lab DataWorks workspace can configure scheduling; if DataWorks is unavailable, learners can execute SQL manually in sequence while **explicitly noting that real scheduling was not tested**. All sample data is synthetic.

Required deliverables: ODS/DWD/DWS/ADS schemas, SQL code, pipeline DAG, data quality results, watermark/bizdate/late-event documentation, itemized cost estimates, and a cleanup runbook.

### 21.2. Setup

1. Verify current MaxCompute project/Region, SQL dialect/data type settings, and available quotas.
2. Create the four tables from **Section 7**, setting lifecycle solely for the lab project.
3. Insert the four events into `ods_payment_events ds='20261128'` as in **Section 9**. Do not rerun `INSERT INTO` multiple times without controlled partition cleanup/reset.
4. Capture `SELECT COUNT(*)` and `COUNT(DISTINCT payment_id)` on ODS; expected: 4 events, 3 distinct payment IDs, two of which are PAID.
5. Run the `INSERT OVERWRITE` transforms from **Sections 10–11**; verify DWD holds `p100`/`p101` and DWS `m01` totals 400,000 VND.

### 21.3. Testing Idempotency

1. Record current row counts and amounts for DWD/DWS/ADS partition `20261128`.
2. Rerun **only** the DWD, DWS, and ADS `INSERT OVERWRITE` queries against unchanged ODS—do not rerun the ODS `INSERT INTO`.
3. Confirm row counts/amounts **remain unchanged** and inspect job logs showing which partitions were overwritten.
4. In the lab, insert an extra duplicate PAID event for `payment_id=p101` into ODS, rerun the transforms, and verify there are still exactly two paid payments.
5. State the **limitation**: deduplication holds within that day, without proving multi-day transitions or refunds; full production requires source contracts and advanced reconciliation.

### 21.4. Testing Pre-Publish Quality Gates

1. Intentionally insert an event with an invalid currency into lab ODS.
2. Under a **strict quality gate**, the validation node must fail/quarantine and **prevent ADS publication**.
3. If DWD SQL simply filters out bad currencies and proceeds, explain why missing data might falsely appear as success, and adjust the workflow to surface rejected record counts explicitly.
4. For an empty ODS partition or wrong `ds`, design a gate preventing `INSERT OVERWRITE` from wiping out valid DWS data.

### 21.5. Testing DataWorks Scheduling

1. Build a workflow with nodes: sync/prepare ODS → validate → DWD → validate → DWS → reconcile → ADS → publish.
2. Configure `bizdate=$bizdate` and test that a scheduled run on November 29, 2026 resolves to `20261128`.
3. In SQL nodes, replace literal `'20261128'` with the DataWorks parameter placeholder and test **parameter expansion** before deployment.
4. Bind downstream dependencies to upstream success **and** quality status.
5. Set up failed/timeout alerts, freshness SLAs, and retries restricted to idempotent tasks.
6. If not deploying to a live environment, submit the DAG diagram and expected values without claiming a live production scheduler was tested.

### 21.6. Testing Late Events and Backfills

1. Insert lab payment `p103` with **event time Nov 28** and **`ingested_at` Nov 29**, routing it to the **Nov 28 business-date** partition.
2. Rerun DWD/DWS/ADS for that partition; `paid_count` increases from 2 to 3 and amount increases accurately by `p103`.
3. Document the correction report noting how ADS changed after the earlier publication.
4. Explain how SQL reading and backfill logic would change if ODS were partitioned by ingestion date instead of business date.
5. Explain why a 30-day backfill requires quota, concurrency, and cost guardrails.

### 21.7. Acceptance Matrix

| ID | Test | Expected / Evidence |
|---|---|---|
| T01 | Project and Region | Non-Production; owner/quota/budget assigned |
| T02 | Schema creation | ODS/DWD/DWS/ADS, `ds`, proper lifecycle |
| T03 | ODS load | 4 source events, 3 unique payment IDs |
| T04 | Deduplication | DWD holds only 2 paid payments, excludes `p102` |
| T05 | GMV | DWS merchant `m01`/VND = 400,000, count = 2 |
| T06 | ADS | Partition `ds=20261128` holds accurate snapshot |
| T07 | Rerun | Unchanged source; rerunning DWD/DWS/ADS does not inflate numbers |
| T08 | Duplicate event | Extra ODS duplicate does not double-count DWD |
| T09 | Invalid currency | Quality gate detects and blocks/quarantines |
| T10 | Empty ODS | Pipeline refuses to overwrite valid reports |
| T11 | Partition pruning | Query uses `WHERE ds=...`; plan/cost compared against anti-pattern |
| T12 | DataWorks DAG | Dependencies and prior-day `bizdate` explained |
| T13 | Late event | Correct business-date partition backfilled with correction audit |
| T14 | External OSS design | Permissions/Region/path/format specified; external vs. internal distinguished |
| T15 | Least privilege | RAM, MaxCompute ACL, and DataWorks workspace permissions separated |
| T16 | Lifecycle | LastModifiedTime behavior and retention policy understood |
| T17 | FinOps | Storage, compute, download, DataWorks, and OSS distinguished |
| T18 | Incident runbook | Covers troubleshooting, pause/publish decisions, and recovery |
| T19 | Cleanup | No billable lab resources left active past approved retention |

### 21.8. Result Report Template

```text
Project / Region / DataWorks workspace:
Business date / schedule time:
ODS rows / distinct payment IDs / invalid rows:
DWD rows / duplicate IDs / amount by currency:
DWS and ADS rows / reconciliation result:
Late-event scenario and corrected amount:
MaxCompute job IDs / duration / scanned bytes:
Partition pruning evidence:
Roles / source network / OSS access:
Lifecycle / backup / data retention:
Costs by compute, storage, downloads, DataWorks and OSS:
Incidents or blockers / go-no-go for Production:
```

Never submit raw payment/customer PII, AccessKeys, database passwords, or signed OSS URLs. Redact identifying data from all screenshots. Clean up tables/partitions only after the data owner confirms no dependent reports or retained data remain.

## 22. Production Checklist: Operable Batch Warehouse

- [ ] Clearly justified **MaxCompute**, avoiding pushing OLTP queries to the warehouse or vice versa.
- [ ] Documented RDS/PolarDB and OSS sources along with format, time, and retention contracts.
- [ ] Defined owners and **ODS → DWD → DWS → ADS** lineage diagram.
- [ ] Every table specifies grain, logical unique keys, business metric definitions, and currency rules.
- [ ] Separated event time, ingest time, and processing time with normalized timezones/business dates.
- [ ] Rational `ds` partitioning without tiny per-order/per-tenant partitions.
- [ ] Fact queries include partition predicates; frequent full scans prevented.
- [ ] ODS preserves event IDs/source offsets, replay/CDC/late-event policies, and schema versions.
- [ ] `INSERT INTO` append and `INSERT OVERWRITE` applied appropriately with pre-overwrite gates.
- [ ] DWD enforces deduplication and required-field validation.
- [ ] DWS/ADS reconciliation and checks block publication on failure.
- [ ] DataWorks workflows rely on **upstream dependencies** and exact **bizdate**, not clock offsets alone.
- [ ] Reruns, backfills, and corrections carry versioning, approvals, cost caps, and Staging validation.
- [ ] Compute quotas/resources meet daily SLAs with alerts on queue waits and job duration.
- [ ] DataWorks resource groups reach sources over least-privilege network paths.
- [ ] OSS external tables match Region, role ARN, and format/path; hot datasets imported to internal tables.
- [ ] MaxCompute RAM, project roles, and DataWorks workspace permissions separated.
- [ ] LabelSecurity/masking/download controls active for sensitive fields.
- [ ] Lifecycle, backup/restore strategy, legal holds, and auditing operational.
- [ ] Freshness/completeness/validity/uniqueness metrics and source reconciliation reports active.
- [ ] Appropriate BI/dashboard serving layer in place; MaxCompute batch not hit directly per OLTP request.
- [ ] Compute/storage/download/DataWorks/OSS billing tracked with owner attribution and alerts.
- [ ] Runbooks ready for missing sources, empty partitions, bad SQL, late events, schema drift, and SLA misses.

## 23. Official Alibaba Cloud Reference Documentation

References checked against **2026** product docs; always verify version, Region, table type, quotas, and permissions before deployment:

- [MaxCompute — Overview of external tables](https://www.alibabacloud.com/help/en/maxcompute/overview-11) — internal/external compute, data warehouse and lakehouse.
- [MaxCompute — Storage overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/storage-overview) — managed columnar storage, storage/compute separation (09/2026).
- [MaxCompute — Create and manage projects](https://www.alibabacloud.com/help/en/maxcompute/user-guide/manage-projects-in-the-new-maxcompute-console) — project setup, permissions, and data safety (10/2026).
- [MaxCompute — CREATE TABLE](https://www.alibabacloud.com/help/en/maxcompute/create-table) — partitioned tables, clustering, CTAS, and limits (08/2026).
- [MaxCompute — Partition](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition) — partition pruning, multi-level partitions (09/2026).
- [MaxCompute — INSERT INTO/INSERT OVERWRITE](https://www.alibabacloud.com/help/en/maxcompute/insert-or-update-data-into-a-table-or-a-static-partition) — append vs. overwrite (09/2026).
- [MaxCompute — Dynamic partitions](https://www.alibabacloud.com/help/en/maxcompute/insert-or-overwrite-data-into-dynamic-partitions) — partitions resolved from SELECT (10/2026).
- [MaxCompute — VALUES](https://www.alibabacloud.com/help/en/maxcompute/values) — small lab SQL data inserts (08/2026).
- [MaxCompute — Window functions / ROW_NUMBER](https://www.alibabacloud.com/help/en/maxcompute/row-number) — deduplication by partition key/order (06/2026).
- [MaxCompute — Lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/lifecycle) — retention by LastModifiedTime (09/2026).
- [MaxCompute — Manage lifecycle](https://www.alibabacloud.com/help/en/maxcompute/lifecycle-management-operations) — effects when partitions/tables expire (09/2026).
- [MaxCompute — Data transfer using DataWorks](https://www.alibabacloud.com/help/en/maxcompute/use-dataworks-data-integration-to-run-data-synchronization-jobs) — batch/real-time integration (08/2026).
- [MaxCompute — Data tunneling overview](https://www.alibabacloud.com/help/en/maxcompute/overview-of-dts) — standard Tunnel and Stream Tunnel (07/2026).
- [MaxCompute — OSS external tables](https://www.alibabacloud.com/help/en/maxcompute/access-external-tables/) — SerDe/formats, OSS Role, Region, and 2 GB file limit (10/2026).
- [MaxCompute — LOAD](https://www.alibabacloud.com/help/en/maxcompute/load-2) — LOAD INTO/OVERWRITE from external data (09/2026).
- [DataWorks — Scheduled workflow orchestration](https://www.alibabacloud.com/help/en/dataworks/user-guide/workflow) — DAG dependencies and T+1 schedules (09/2026).
- [DataWorks — Scheduling parameter formats](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-formats-for-scheduling-parameters) — business date, scheduled time, syntax (10/2026).
- [DataWorks — Configure scheduling parameters](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-and-use-scheduling-parameters) — placeholder mapping and validation (08/2026).
- [MaxCompute — Permissions overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permissions) — RAM users/roles, project ACL/policy, and Download controls (07/2026).
- [MaxCompute — LabelSecurity](https://www.alibabacloud.com/help/en/maxcompute/user-guide/label-based-access-control) — sensitive data and level-based access (05/2026).
- [MaxCompute — Billing methods](https://www.alibabacloud.com/help/en/maxcompute/overview-price) — compute/storage/download and backup retention (10/2026).
- [DataWorks — Batch synchronization concepts](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-data-source-types-and-read-and-write-operations) — source types, periodic/incremental batch, CDC (10/2026).

**Conclusion:** MaxCompute serves effectively as a **batch analytical processing** and large-scale data warehousing platform on Alibaba Cloud, while DataWorks orchestrates ingestion and DAGs, and OLTP/serving systems retain their specialized responsibilities. A sound design pairs **partition pruning, grain-accurate SQL, idempotent reruns, data quality gates, security, and FinOps**. Never run overwrite or drop statements in Production without verified complete inputs, passing quality checks, and formal change approval.
