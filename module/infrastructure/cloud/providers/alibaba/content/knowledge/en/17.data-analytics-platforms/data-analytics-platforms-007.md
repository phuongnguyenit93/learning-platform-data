# AnalyticDB and Choosing an Analytical Query System on Alibaba Cloud

> **Chapter:** Data and Analytics Platforms
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Learn how to build and operate applications on Alibaba Cloud—from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Learners practice designing secure, scalable, monitored, and cost-controlled infrastructure.

An online learning platform runs Spring Boot on ECS or ACK, persists orders and enrollments in ApsaraDB RDS, stores media on OSS, and captures clickstream events in Simple Log Service (SLS) or Kafka. Leadership wants hourly revenue, cohort course-completion rates, regional learner distributions, and multi-month behavior analytics. Running all heavy `JOIN`, `COUNT(DISTINCT)`, and `GROUP BY` queries directly against the transactional RDS can slow down the OLTP application during peak traffic.

A standard solution is **separating transactional storage (OLTP) from analytical processing (OLAP)**: keep RDS as the *source of truth*, and replicate or query data through an appropriate engine such as **AnalyticDB for MySQL**, **AnalyticDB for PostgreSQL**, **Hologres**, **MaxCompute**, or **ApsaraDB for ClickHouse**. No single system optimizes every query shape, freshness target, and budget.

This lesson covers **AnalyticDB and choosing an analytical query system**, spanning MPP architecture, data warehousing/lakehouses, ingestion via DTS/DataWorks/Flink, table design, SQL, mutation capabilities, isolation, security, operations, and TCO. Products, Editions, Regions, quotas, and billing policies evolve over time; QPS figures, sizes, and costs in this lesson are **lab assumptions**, not Alibaba Cloud benchmarks or quotes.

**Update Note (29/11/2026):** AnalyticDB for MySQL offers newer **Enterprise Edition** and **Basic Edition**. Legacy docs still describe Data Warehouse Edition (reserved/elastic) and Data Lakehouse Edition; official 2026 guidance states that **Data Lakehouse Edition is no longer open for new purchases**. Always distinguish existing cluster capabilities from Editions available to new buyers in the console.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **OLTP**, **OLAP**, **HTAP**, batch, near-real-time, and interactive serving workloads.
2. Explain why **MPP**, columnar storage, vectorized execution, distribution keys, and partition pruning suit large-scale analytics.
3. Differentiate **AnalyticDB for MySQL** and **AnalyticDB for PostgreSQL** across engines/protocols, SQL compatibility, architectures, editions, and use cases.
4. Describe the distinct roles of **MaxCompute, Hologres, ApsaraDB for ClickHouse, OSS data lakes**, and ETL/CDC tools when replacing or pairing with AnalyticDB.
5. Define KPIs—**data freshness, p95/p99 query latency, concurrency, bytes scanned, dataset size, update/delete semantics, cost per successful query**—to build a shortlist.
6. Design RDS → DTS/DataWorks → AnalyticDB flows and OSS/SLS/Kafka → lakehouse/analytics pipelines, recognizing CDC limits, schema drift, and duplicate events.
7. Build **fact/dimension** models, specify grain, and select distribution/partition keys to minimize skew, data shuffles, full scans, and costs.
8. Execute aggregation, cohort/funnel, and reconciliation SQL on a lab dataset, distinguishing portable SQL logic from engine-specific DDL.
9. Connect applications/BI to private analytics endpoints via the proper JDBC driver, separate database and RAM permissions, and protect PII.
10. Plan benchmarks, HA/DR, monitoring, query isolation, budgets, and runbooks for slow queries or stale reports.

## 2. Starting with the Workload: How OLTP Differs from OLAP

| Aspect | OLTP: Serving Operations | OLAP: Serving Analytics |
|---|---|---|
| Example | `POST /enrollments`, recording payments | Weekly revenue, cohort retention, funnel analysis |
| Typical queries | PK lookups, updating a few rows, short transactions | Scanning many rows, aggregations, joins, window functions |
| Core requirement | Transaction integrity, unique constraints, low latency | Scan/aggregate throughput, analytical latency, query concurrency |
| Storage model | B-tree/row-oriented suited for point lookups | Columnar/MPP suited for reading few columns across vast rows |
| Data freshness | Immediate read-after-write per transaction semantics | Varies: milliseconds/seconds to hours/days |
| Schema style | Normalized for CRUD correctness | Denormalized, partitioned, aggregates/materialized views |
| Consumers | Web/mobile APIs, internal services | Analysts, BI, dashboards, ML feature pipelines |
| Product examples | RDS, PolarDB (depending on mode) | AnalyticDB, Hologres, MaxCompute, ClickHouse |

**A `SELECT` query is not automatically OLAP.** Fetching one course row by primary key is OLTP even though it uses `SELECT`; scanning billions of enrollment events for cohort retention is OLAP even though it also uses `SELECT`. Classify by **data access pattern, scan volume, and latency/concurrency profile**, not SQL keywords.

### 2.1. Why Should Reports Not Consume RDS Resources?

Suppose RDS serves student traffic and a report runs:

```sql
-- Illustrative SQL for the analytics layer; do not run unbounded on prod RDS
SELECT course_id, COUNT(*) AS enrollments
FROM enrollments
WHERE created_at >= '2026-11-01'
GROUP BY course_id
ORDER BY enrollments DESC
LIMIT 20;
```

With tens of thousands of rows and good indexes, RDS handles this easily. Yet once rows reach hundreds of millions with multi-table joins and concurrent BI users, full scans, sorts, and temp spills saturate RDS CPU/RAM/IOPS and degrade checkout writes. Adding a read replica helps partially, but a replica does not turn a row store into an MPP engine optimized for massive scans.

### 2.2. Data Freshness and Query Latency Are Two Different SLOs

- **Data freshness / freshness lag:** elapsed time from transaction commit at the source until reports observe it.
- **Query latency:** SQL execution time once data already sits in the analytical engine.
- **End-to-end dashboard latency:** ingestion lag + scheduling/refresh + query execution + network/rendering.
- **Read-after-write correctness:** when a dashboard displays "paid," define which source is treated as authoritative.

An engine returning SQL in 100 ms does not mean the dashboard shows events from 100 ms ago. If DTS lags by 8 minutes, fast queries still serve stale data.

## 3. Technical Mechanisms of Analytical Query Systems

### 3.1. MPP — Massively Parallel Processing

In MPP, data is distributed across multiple workers/segments; a coordinator plans the query and dispatches parallel scan, filter, join, and aggregate tasks across workers.

```mermaid
flowchart LR
    BI["BI / Spring Boot reporting API"] --> CO["Query coordinator / optimizer"]
    CO --> W1["Worker / Segment 1\nScan + partial aggregation"]
    CO --> W2["Worker / Segment 2\nScan + partial aggregation"]
    CO --> W3["Worker / Segment 3\nScan + partial aggregation"]
    W1 --> R["Shuffle/merge + final aggregate"]
    W2 --> R
    W3 --> R
    R --> BI
```

MPP boosts throughput on large datasets, yet it is no silver bullet: if one worker holds 90% of the data (**data skew**) or every `JOIN` shuffles massive volumes across the network, bottlenecks persist. Benchmarks must track **skew, network shuffles, spills, memory, and bytes scanned**, not core counts alone.

### 3.2. Columnar Storage and Vectorized Execution

Row stores keep all attributes of one row adjacent; column stores group values of the same column together, benefiting queries when:

- A query reads 3 columns out of an 80-column table.
- Uniform column types compress tightly, cutting network and disk I/O.
- CPUs process column batches together (vectorized execution), slashing per-row overhead.
- Aggregating `SUM`, `COUNT`, `GROUP BY`, and filters over millions or billions of rows.

**Column stores do not beat row stores everywhere:** frequent single-row updates, point lookups, and short transactions favor row stores and proper indexes. AnalyticDB for PostgreSQL supports row/column/hybrid layouts depending on version/mode; Hologres also offers multiple storage layouts. Pick based on workload.

### 3.3. Distribution Keys, Partition Keys, and Materialized Views

| Concept | Effect | Consequence of Poor Choice |
|---|---|---|
| **Distribution/sharding key** | Spreads rows evenly across workers; co-locates JOIN keys | Skew, hot worker, heavy network shuffles |
| **Partition key** | Groups data by time/category to skip irrelevant partitions | Full scans, excessive partitions, painful retention |
| **Clustering/sort/index** | Improves filter pruning and cuts random I/O | Bloated index memory, write overhead |
| **Materialized view/aggregate table** | Stores precomputed summaries for fast reads | Refresh lag, consistency complexity, extra storage/compute |
| **Resource group/compute isolation** | Separates compute pools for ETL, BI, and serving | Batch queries starve interactive APIs |
| **Workload management** | Timeouts, memory/concurrency quotas, priorities | One runaway user query stalls the cluster |

Example: an `enrollments` table with hundreds of millions of rows might distribute cleanly by high-cardinality `student_id` if most joins use `student_id`, whereas if primary queries join on `course_id`, test alternatives via EXPLAIN/benchmarks. Using a date as the distribution key often creates hot workers on busy days; dates belong in **partition/pruning keys**.

## 4. AnalyticDB for MySQL: MySQL-Compatible MPP Data Warehouse

**AnalyticDB for MySQL** is a managed OLAP system supporting SQL and the MySQL protocol, ingesting from RDS, PolarDB, OSS, Kafka, SLS, and other sources. Clients query via BI tools or MySQL JDBC or run SQL in the console, combining the **XIHE analytical engine** with Spark/lakehouse capabilities depending on Edition.

### 4.1. Editions and Product Lifecycle in 2026

| Edition/Mode | Mechanism / Direction | Best Suited For | Warning |
|---|---|---|---|
| **Enterprise Edition** (new) | Combines reserved + elastic compute, multi-replica storage, HA | Production workloads, high concurrency, tiered storage | Verify Region, capacity, HA topology, cluster billing |
| **Basic Edition** (new) | Single-replica storage, similar SQL features, **no HA** | Labs/dev/test, non-critical analytics | Do not use for critical production solely due to price |
| **Data Warehouse Edition reserved mode** (legacy) | Coupled compute/storage, shared-nothing | Steady workloads, reserved throughput | Scaling may require data movement; lacks newer edition features |
| **Data Warehouse Edition elastic mode** (legacy) | Decoupled compute/storage, resource groups | Scheduled peak workloads, isolation | Dependent on existing config/version |
| **Data Lakehouse Edition (V3)** (legacy) | Serverless/lakehouse, XIHE + Spark, external data | Lakehouse/ETL, data lake queries | **No longer open for new purchases** per 2026 official docs |

**Do not describe Enterprise and Basic as mere renames of reserved/elastic:** this is a consolidated generation with distinct billing and HA models. Legacy Data Warehouse reserved/elastic docs remain relevant for **existing clusters** or architectural study, while new purchases must check **editions available in the console**.

References: [Editions (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/editions) and [Getting started Enterprise/Basic (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/getting-started/getting-started-with-analyticdb-for-mysql).

### 4.2. Why Choose AnalyticDB for MySQL?

- Existing applications/reporting already live in the MySQL ecosystem with familiar drivers/BI tools.
- Interactive analytics on frequently ingested data, offloading analytical SQL CPU from RDS.
- Multi-dimensional filtering, heavy aggregations, behavioral analytics, and wide tables.
- Clean ingestion from RDS MySQL via DTS (full + incremental), OSS/DataWorks, or other pipelines.
- Unified warehouse querying plus—on supported Editions—data lake connectivity with Spark/XIHE.
- Workload elasticity via reserved + elastic compute and resource isolation.

**MySQL-compatible SQL does not mean AnalyticDB mirrors every RDS MySQL 8.0 transaction, constraint, or optimizer detail.** Verify DDL, types, indexes, `UPDATE/DELETE` semantics, transactions, stored procedures, SQL modes, and JDBC behavior for your exact engine version.

### 4.3. A Common Design Mistake

Never use AnalyticDB as your primary transactional checkout database simply because it supports `INSERT`/`UPDATE`. RDS must protect payment invariants, unique constraints, point reads/writes, and transaction isolation; AnalyticDB serves **reporting and analytical aggregates**. Even where HTAP features exist, validate correctness and performance rather than blindly replacing OLTP with OLAP.

## 5. AnalyticDB for PostgreSQL: PostgreSQL/Greenplum-Compatible MPP

**AnalyticDB for PostgreSQL** is an MPP analytical warehouse built around coordinator and compute segments, offering SQL/JDBC/ODBC compatibility with the PostgreSQL and Greenplum ecosystems plus levels of Oracle compatibility depending on version. It supports large-scale analytics, PostGIS/geospatial, JSON/JSONB, and selected ML/vector capabilities per version/edition.

### 5.1. Two Deployment Modes to Distinguish

| Mode | Architecture | When to Consider |
|---|---|---|
| **Elastic storage mode** | Shared-nothing MPP on ECS + ESSD, scaled per edition's compute/storage model | Relatively steady workloads, many SQL analysts |
| **Serverless mode** | Shared-storage, compute/storage decoupled, local cache + OSS | Variable query demand without holding fixed capacity like legacy mode |

In 2026 documentation, AnalyticDB for PostgreSQL spans versions 4.3, 6.0, and 7.0; **storage models, partitioning, replicated tables, and Beam hybrid storage** vary across versions. Never copy `DISTRIBUTED REPLICATED` onto V4.3 (unsupported per docs) or Beam hybrid onto V6.0 (supported only in V7.0 per guidance).

### 5.2. When Does It Fit Better Than AnalyticDB for MySQL?

- Data teams rely on PostgreSQL/Greenplum SQL, complex analytics, PostGIS spatial features, or PG/JDBC tooling.
- Workloads leverage MPP table distribution and co-located JOINs tuned by distribution keys.
- Queries rely on CTEs, window functions, JSONB, or extensions **verified as supported** in your edition.
- Running large BI/ETL datasets needing specific HA or compute elasticity modes.
- Leveraging built-in vector/AI/RAG capabilities **where supported by version and Region**.

**Do not choose solely for PostgreSQL wire compatibility.** RDS for PostgreSQL is managed OLTP; AnalyticDB for PostgreSQL is MPP analytics. Migrating an OLTP app directly will hit differences in stored procedures, constraints, concurrency, and transaction semantics.

Sources: [ADB PostgreSQL overview (06/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/overview-product-overview), [Architecture and terms](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/terms-product-introduction).

## 6. Alternative or Complementary Systems: Choosing by Latency and Platform

### 6.1. Hologres — Near-Real-Time Data and Online Serving

**Hologres** is a PostgreSQL-compatible real-time data warehouse integrated with Flink, MaxCompute, and DataWorks. Its strengths lie in high-speed ingestion/updates, low-latency interactive SQL, and high-concurrency online serving (dimension lookups, dashboards, audience segmentation) when properly configured.

Choose Hologres if:
- Flink/Kafka data must become visible rapidly (seconds-level or faster depending on pipeline and workload).
- APIs/BI require low-p95 multi-dimensional queries over continuously updated data.
- One platform needs to serve both interactive reporting and point lookups via appropriate storage layouts.
- You already run MaxCompute offline tables and want to accelerate querying hot subsets.

Never claim "Hologres is always faster than AnalyticDB": performance, concurrency, ingestion, cost, and features depend on schemas, Editions/Regions, and query plans—always POC.

Sources: [Hologres product overview (09/2026)](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres), [Hologres real-time use cases](https://www.alibabacloud.com/help/en/hologres/product-overview/scenarios).

### 6.2. MaxCompute — Large-Scale, Batch, and Near-Real-Time Warehousing

**MaxCompute**, formerly ODPS, is a managed/serverless data warehouse for SQL/ETL, batch processing, data science, and massive datasets. **Do not characterize MaxCompute in 2026 as "strictly overnight batch":** current releases support Delta tables, incremental processing, **MCQA 2.0** short-query acceleration, and near-real-time capabilities per feature/Edition. Still, concurrent dashboard latency targets must be measured; Hologres is commonly paired as the interactive serving tier over MaxCompute.

Choose MaxCompute if:
- Datasets are massive with many scheduled ETL/data science jobs.
- You prioritize pay-as-you-go compute, partition retention, governance, and a central historical store.
- You integrate with DataWorks, PAI, Hologres, and an OSS lake.
- Dashboards accept batch or near-real-time freshness per business SLOs.

Source: [MaxCompute product overview (10/2026)](https://www.alibabacloud.com/help/en/maxcompute/user-guide/what-is-maxcompute).

### 6.3. ApsaraDB for ClickHouse — Columnar OLAP and SQL Analytics

**ApsaraDB for ClickHouse** offers managed ClickHouse with columnar storage, vectorized execution, and compression for fast scans/aggregations. Consider it for telemetry/event analytics, user profiling, wide-table aggregations, and interactive reports when ClickHouse SQL suits your team.

- Offers **Enterprise Edition** and **Community-compatible Edition** per 2026 docs; compare capabilities and pricing.
- Ingestion, updates/deletes, MergeTree merges, sampling, materialized views, and partitioning have semantics distinct from MySQL/PostgreSQL.
- Never treat ClickHouse like OLTP RDS if your workload needs frequent single-row ACID updates/transactions.
- Managing MergeTree sort keys/partitions and batching inserts is crucial for latency and TCO.

Source: [ApsaraDB for ClickHouse overview](https://www.alibabacloud.com/help/en/clickhouse/product-overview/what-is-apsaradb-for-clickhouse).

### 6.4. OSS Data Lakes, EMR/Spark/Trino, and DataWorks

**OSS** is object/file storage, not an RDBMS; it holds Parquet, ORC, CSV, JSON, and Apache Iceberg/Paimon/Hudi tables when managed by supporting engines/pipelines. **DataWorks** is an orchestration/integration/development/governance service—**not a database analytical query engine itself**. **EMR/Spark/Trino/Hive** query OSS data, requiring cluster/engine provisioning and catalog metadata.

Choose lakehouse/OSS-first if:
- You want long-term raw data retention shared across multiple engines and ML tools.
- Diverse unstructured and structured events need schema-on-read/ELT.
- Queries do not uniformly require 100 ms p95 and can run batch/ad-hoc against elastic compute.
- Your team accepts managing file sizing, partitions, table formats, catalogs, compaction, and lake permissions.

Never assume "querying OSS is free": object API requests, bytes scanned, compute, metadata, egress, and tiny files all generate costs and latency.

## 7. Analytical System Comparison Matrix

| System | Typical Sweet Spot | Query/SQL Ecosystem | Freshness/Serving | Must Verify |
|---|---|---|---|---|
| **RDS read replica** | Small/medium reports needing minimal changes | MySQL/PG/SQL Server | Depends on replica lag and query size | Does BI impact OLTP/replicas? |
| **AnalyticDB for MySQL** | High-concurrency OLAP SQL/BI over MySQL and multi-source data | MySQL protocol, XIHE/Spark per Edition | Batch or near-real-time via ingestion pipelines | Enterprise vs. Basic, data distribution, query concurrency |
| **AnalyticDB for PostgreSQL** | MPP SQL, PG/Greenplum ecosystem, spatial/complex joins | PostgreSQL/Greenplum/JDBC/ODBC | Depends on ingestion and instance mode | Version, distribution, storage mode, extensions |
| **Hologres** | Real-time dashboards, online analytical serving | PostgreSQL-compatible | Often chosen for real-time/high concurrency; measure E2E | Flink integration, storage layout, update consistency |
| **MaxCompute** | Massive warehouse, offline/near-real-time ETL/data science | MaxCompute SQL + MCQA/Delta per version | Scheduled or near-real-time features | Job runtime, acceleration, scan/cost, serving needs |
| **ApsaraDB ClickHouse** | Columnar ad-hoc/time-series/event aggregates | ClickHouse SQL | Depends on ingestion/merge/query profile | UPDATE/DELETE model, sort keys, batch ingest, concurrency |
| **OSS + lake query** | Multi-format data lake, open formats | Spark/Trino/XIHE/... | Depends on engine/cache/table format | Catalog, small files, compute/scan/metadata costs |

This table is a **directional guide**, not an SLA or claim that System A is always faster or cheaper than B. Architectures often combine MaxCompute for historical storage/cleansing with Hologres or AnalyticDB for BI/API serving.

### 7.1. Mandatory Questions for Shortlisting

1. How many GiB/TiB/PiB exist today and how fast does data grow monthly?
2. How many BI/API users query concurrently at peak?
3. What p50/p95/p99 query latencies are needed, and for which SQL patterns?
4. Is the **data freshness SLO** 1 second, 1 minute, 15 minutes, or next morning?
5. Does the workload require frequent `UPDATE`/`DELETE`/GDPR erasures, and do CDC connectors support them?
6. Must existing MySQL/PG/ClickHouse SQL dialects, JDBC drivers, or BI tools stay unchanged?
7. What are the top SQL patterns: filters, joins, time windows, group-bys, window functions, vectors, geospatial?
8. What storage tiers, partitions, retention windows, and lifecycles apply?
9. What PII isolation, region residency, KMS, auditing, and cross-account rules apply?
10. What are the always-on cluster, scan/compute, DTS/DataWorks/BI/OSS, and operations costs?
11. How critical are query-serving RPO/RTO; can reporting degrade gracefully during pipeline outages?
12. Which engines can the team operate, migrate, roll back, and support during incidents?

## 8. Decision Tree: From Requirements to POC Candidates

```mermaid
flowchart TD
    A["Data analytics requirements"] --> B{"Small reports, low concurrency,\nserved by RDS replica?"}
    B -->|"Yes"| R["Try SQL tuning + RDS read replica\n(protect writer)"]
    B -->|"No"| C{"Data freshness requirement?"}
    C -->|"Offline/batch, massive data"| M["Shortlist MaxCompute\nand OSS lake query"]
    C -->|"Seconds-level + online serving"| H["Shortlist Hologres\nand matching AnalyticDB Edition"]
    C -->|"Minutes-level interactive"| D{"Existing SQL ecosystem?"}
    D -->|"MySQL"| MY["AnalyticDB for MySQL\nEnterprise/Basic per HA"]
    D -->|"PostgreSQL/Greenplum"| PG["AnalyticDB for PostgreSQL"]
    D -->|"ClickHouse SQL/wide-column events"| CH["ApsaraDB for ClickHouse"]
    R --> P["POC with same dataset,\nquery mix, concurrency, freshness, TCO"]
    M --> P
    H --> P
    MY --> P
    PG --> P
    CH --> P
    P --> Q{"Passes correctness + SLO + budget?"}
    Q -->|"No"| T["Tune schema/pipeline or pick another architecture"]
    Q -->|"Yes"| U["Select product/Edition + DR + governance"]
```

If BI runs only a few queries over 200,000 rows/day, a dedicated OLAP cluster may be unnecessary; SQL/index tuning and a read replica are pragmatic. Once workloads reach tens of billions of events and 5,000 concurrent dashboard viewers, run a POC on an interactive engine with concurrency caps and TCO modeling rather than endlessly scaling RDS.

## 9. Reference Architecture: OLTP → Dashboard-Serving Analytics

```mermaid
flowchart TB
    Web["Learner Web/Mobile"] --> ALB["ALB / API Gateway"]
    ALB --> App["Spring Boot on ACK/ECS"]
    App --> RDS[("RDS MySQL/PG\nAuthoritative transactions")]
    App --> OSS[("OSS/CDN\nvideo, files")]
    App --> MQ["Kafka/SLS events\nlearner behavior"]
    RDS --> DTS["DTS full + incremental CDC\nor DataWorks batch"]
    MQ --> Flink["Flink/DataWorks transform\nschema, dedup, events"]
    OSS --> Lake["OSS Parquet/Iceberg\nraw/bronze/silver"]
    DTS --> OLAP[("AnalyticDB MySQL/PG\ncurated analytical tables")]
    Flink --> OLAP
    Lake --> OLAP
    Lake --> MX[("MaxCompute / lake query")]
    Flink --> Holo[("Hologres real-time serving")]
    MX --> Holo
    OLAP --> BI["Quick BI / BI tool\ninternal dashboard"]
    Holo --> BI
    OLAP --> API["Spring Boot Reporting API\nJWT/RBAC & query controls"]
    API --> ALB
```

This is a **menu of options**, not a mandate to buy and run every product simultaneously. An MVP of RDS → DTS → AnalyticDB → BI is completely sensible. Add Flink/Hologres when real-time event analytics arise, or OSS/MaxCompute when long-term history and open table formats are needed.

### 9.1. Security and Pipeline Failure Points

- RDS remains the **source of truth** for enrollments and payments; AnalyticDB holds replicated or aggregated copies.
- DTS tasks need accounts scoped to log/replication/schema reads per docs; **never** grant database root to every pipeline.
- Full syncs place read load on RDS that can affect OLTP; run off-peak or throttle.
- Incremental CDC can lag, emit duplicates/out-of-order events, or omit DDL/foreign-key semantics.
- Kafka/SLS streams need idempotency, partition ordering, and dead-letter queues for unparseable records.
- Reporting APIs must prevent SQL injection and enforce tenant filters; a read-only DB account does not enforce business authorization.
- Governance must track PII end-to-end across destinations, OSS, and BI exports—never treat an "analytics copy" as public data.
- OSS media binaries and analytical metadata need distinct lifecycles; never dump video binaries into analytical tables.

## 10. Ingestion: DTS, DataWorks, Flink, and OSS Are Not Interchangeable

| Tool | Primary Function | Preferred Use Case |
|---|---|---|
| **DTS** | Migrates/syncs database schemas, full snapshots, and incremental CDC per source/target matrix | RDS MySQL → AnalyticDB MySQL near-real-time sync |
| **DataWorks Data Integration** | Task-based ETL/ELT, batch or connector syncs | Loading OSS/CSV/DBs, orchestration, quality rules |
| **Realtime Compute for Apache Flink** | Stateful stream processing, event-time/windows, continuous SQL | Kafka/SLS events → Hologres/AnalyticDB per connector |
| **OSS raw lake** | Durable object/file storage; does not execute SQL directly | Log history, snapshots, exports, Parquet/Iceberg/Paimon |
| **MaxCompute** | Large-scale scheduled/incremental SQL computation | Massive transformations and curated tables |
| **Application outbox/CDC** | Emits controlled events tied to source transactions | Higher fidelity for analytical and auditable events |

### 10.1. DTS RDS MySQL → AnalyticDB for MySQL: Practical Limits

DTS docs updated **October 8, 2026** confirm the RDS MySQL → AnalyticDB MySQL pipeline. When designing:

1. **Verify source tables have primary keys** or unique constraints per task specification. Never assume CDC preserves correctness on keyless tables.
2. Enable proper binlog settings; docs specify `binlog_row_image=FULL` in V3 flows to avoid missing column data on certain DDL/UPDATE cases.
3. Source **foreign keys** are not synced to the target schema in V3 per docs; do not rely on target constraints to mimic OLTP.
4. Cascade updates/deletes can cause **data inconsistency** during full/incremental sync; inspect business operations and reconcile.
5. DTS full loads consume source and target resources; set QPS/CPU alerts and schedule off-peak.
6. Monitor incremental lag, task errors, skipped DDL, and **data validation**—not just "Running" status.
7. Never treat one-way sync as a backup/PITR or OLTP failback mechanism.
8. Grant least-privilege DB/source IAM and network whitelists to DTS; verify resource group/Region permissions.

Sources: [DTS RDS MySQL → ADB MySQL (10/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-instance-to-an-analyticdb-for-mysql-cluster), [DTS RDS MySQL → ADB MySQL V3](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-analyticdb-for-mysql-v3-0-cluster).

### 10.2. DataWorks and OSS

DataWorks configures RDS/OSS sources targeting ADB MySQL with column mappings, sync tasks, and resource groups. However, **having a DataWorks job does not mean data streams continuously**; check scheduling intervals, incremental connectors, and visibility lag.

Docs for [DataWorks import RDS MySQL → ADB (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-4) cover simplified small imports, while [OSS → ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-5) covers file sources. As datasets grow, use scalable batching and columnar file formats rather than row-by-row loads.

### 10.3. Freshness Budget for a Dashboard

Suppose product requires "enrollments updated within 60 seconds":

```text
Freshness budget = CDC capture lag
                 + transport/queue lag
                 + transformation/window latency
                 + warehouse commit/visibility lag
                 + BI refresh/cache lag

Illustrative targets:
Source COMMIT → DTS 15 s → transform 10 s → write 5 s
             → BI refresh 20 s = 50 s total (measured at P95)
```

This is a **hypothetical breakdown**, not a latency SLA for DTS, Flink, ADB, or Hologres. If any hop slips, end-to-end SLOs fail no matter how fast SQL executes. Track event timestamps and display **`last updated / data as of`** on dashboards so viewers know data currency.

## 11. Analytical Data Modeling: Grain, Facts, Dimensions, SCD

### 11.1. From Normalized OLTP to Star Schema

In RDS, `students`, `courses`, `enrollments`, and `payments` are normalized for transactional integrity. In OLAP, a **star schema** separates large fact tables from dimension tables for fast multi-dimensional slicing.

```mermaid
flowchart TB
    FE["fact_enrollment_event\none row / event_id"] --> DC["dim_course\ncourse_id, category, instructor"]
    FE --> DS["dim_student\nstudent_id, region, cohort"]
    FE --> DT["dim_date\ncalendar_date, month, quarter"]
    FE --> DN["dim_tenant\ntenant_id, business unit"]
    FP["fact_payment\none row / payment transaction"] --> DC
    FP --> DS
    FP --> DT
    FP --> DN
```

- **Fact table:** enrollment counts, monetary amounts, learning events, timestamps.
- **Dimension:** courses, categories, Regions, calendar, business units.
- **Grain:** what one row represents—e.g., **one enrollment event**, not "one student."
- **Surrogate/business keys:** stable identifiers for deduplication, joins, and change tracking.
- **Slowly Changing Dimension (SCD):** attributes that evolve over time. Type 1 overwrites current state; Type 2 tracks `effective_from`/`effective_to` so historical reports preserve attributes as of transaction time.

**Never join two fact tables at different grains and `SUM` directly:** if one enrollment has 3 payment attempts and 5 activity events, joining both yields 15 rows and multiplies revenue. Pre-aggregate each fact to a common grain before joining.

### 11.2. Sample Tables

| Table | Grain | Business Key | Analytical Columns |
|---|---|---|---|
| `fact_enrollment` | One course enrollment | `enrollment_id` | `tenant_id, course_id, student_id, enrolled_at, status` |
| `fact_payment` | One payment transaction | `payment_id` | `tenant_id, enrollment_id, amount, currency, paid_at` |
| `fact_learning_event` | One idempotent learning event | `event_id` | `student_id, course_id, event_type, duration_ms, occurred_at` |
| `dim_course` | One course per SCD policy | `course_id` | `title, category, instructor, effective_from/to` |
| `dim_student` | One student/snapshot | `student_id` | `region, cohort, joined_at` |
| `dim_date` | One calendar day | `calendar_date` | `day, month, quarter, year` |

**Privacy-by-design:** exclude emails, phone numbers, and sensitive payment details from analytical marts when anonymized IDs, cohorts, and amounts suffice. Enforce retention, erasure/correction propagation, masking, and export controls.

### 11.3. Event Semantics Directly Impact COUNT/SUM

- Kafka/SLS delivery is often **at-least-once**: retries duplicate `event_id`; deduplicate!
- `PAID`, `REFUNDED`, and `CANCELLED` carry different meanings; true revenue cannot `SUM` every row blindly.
- Never sum VND and USD without consistent FX conversion and rate dates.
- Store UTC timestamps and derive business calendar dates in the reporting timezone.
- Late-arriving events and updates/deletes require watermarks, upserts/retractions, or controlled aggregate rebuilds.
- Reconcile business invariants with RDS: paid order counts, total amounts, and enrollments per tenant.

## 12. AnalyticDB for MySQL: Distribution and Partition Design

### 12.1. Distributing by a High-Cardinality Hash Key

In AnalyticDB for MySQL, `DISTRIBUTED BY HASH(event_id)` uses hash distribution. Per Alibaba docs, pick a high-cardinality, evenly distributed key that aligns with common joins/filters. Never pick `event_day` as the distribution key simply because reports filter by date: rows from a single day concentrate onto a subset of workers and cause skew.

**Partition keys** organize data by time/group for pruning and retention. In V3 SQL, `PARTITION BY VALUE (...)` and `LIFECYCLE` apply to compatible table formats, yet retention/lifecycle behavior varies across table types and Editions; never copy a placeholder number expecting identical "keep N days" behavior everywhere.

### 12.2. AnalyticDB for MySQL V3 Lab DDL

**Run only in an authorized lab database on an Edition/version supporting this SQL.** This sample omits auto-delete retention to avoid accidental data loss:

```sql
CREATE DATABASE IF NOT EXISTS lms_analytics;

CREATE TABLE IF NOT EXISTS lms_analytics.enrollment_events (
    event_id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    event_day DATE NOT NULL,
    amount DECIMAL(12,2),
    PRIMARY KEY (event_id)
)
DISTRIBUTED BY HASH (event_id);

INSERT INTO lms_analytics.enrollment_events
    (event_id, tenant_id, student_id, course_id, event_type, event_day, amount)
VALUES
    (1, 't-13', 1001, 42, 'ENROLLED', '2026-11-27', 0),
    (2, 't-13', 1001, 42, 'PAID', '2026-11-27', 199000),
    (3, 't-13', 1002, 42, 'ENROLLED', '2026-11-28', 0),
    (4, 't-13', 1002, 42, 'PAID', '2026-11-28', 199000),
    (5, 't-28', 3001, 43, 'ENROLLED', '2026-11-28', 0);

SELECT tenant_id, event_day,
       COUNT(*) AS total_events,
       SUM(CASE WHEN event_type='PAID' THEN amount ELSE 0 END) AS paid_amount
FROM lms_analytics.enrollment_events
GROUP BY tenant_id, event_day
ORDER BY tenant_id, event_day;
```

**Explanation:** `event_id` acts as a lab unique key without claiming completeness for real business logic; `tenant_id` must be enforced by the Reporting API and DB privileges; `event_day` uses `DATE` to simplify timezones. Production requires UTC timestamps, currencies, dedup/refund models, explicit fact grain, and CDC.

### 12.3. When to Add Partitions

Clause illustration only—verify against your Edition's `CREATE TABLE` docs:

```sql
-- Illustrative only; verify data type and retention rules before using:
-- PARTITION BY VALUE (event_day)
-- LIFECYCLE <APPROVED_RETENTION_SETTING>
```

If queries scan only the past 7 days across 24 months of history, partition pruning skips most partitions. Still, too many tiny partitions or misconfigured retention can inflate metadata overhead or delete legally required data.

### 12.4. Hash Key `event_id` May Not Optimize Joins

Queries joining predominantly on `course_id` with `dim_course` will shuffle rows if the fact table distributes by `event_id`. In a POC, compare `DISTRIBUTED BY HASH(course_id)` or `student_id` on a representative dataset, measuring:

- Network shuffle bytes, worker skew, and p95 latency.
- Insert/update throughput and memory/spill.
- Partition pruning and scanned bytes.
- Data redistribution cost when changing keys.

Never alter distribution keys in-place on billion-row production tables. Build a new table, backfill + stream incremental updates, validate checksums, cut over views/consumers, and keep a rollback plan.

Sources: [ADB MySQL schema design](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/use-cases/schema-design), [ADB MySQL table optimization FAQ](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/support/databases-and-tables).

## 13. AnalyticDB for PostgreSQL: Row/Column Storage and MPP Distribution

### 13.1. Row-Oriented Analytical Table Sample

```sql
-- SQL for AnalyticDB for PostgreSQL, NOT RDS MySQL.
CREATE TABLE lms_enrollment_events (
    event_id BIGINT,
    tenant_id TEXT,
    student_id BIGINT,
    course_id BIGINT,
    event_type TEXT,
    event_day DATE,
    amount NUMERIC(12,2)
)
DISTRIBUTED BY (event_id);

INSERT INTO lms_enrollment_events
    (event_id, tenant_id, student_id, course_id, event_type, event_day, amount)
VALUES
    (1, 't-13', 1001, 42, 'ENROLLED', '2026-11-27', 0),
    (2, 't-13', 1001, 42, 'PAID', '2026-11-27', 199000),
    (3, 't-13', 1002, 42, 'ENROLLED', '2026-11-28', 0),
    (4, 't-13', 1002, 42, 'PAID', '2026-11-28', 199000);

SELECT tenant_id, event_day,
       SUM(CASE WHEN event_type='PAID' THEN amount ELSE 0 END) AS revenue
FROM lms_enrollment_events
GROUP BY tenant_id, event_day
ORDER BY tenant_id, event_day;
```

This creates a default row-oriented table per compatible deployment modes. An append-heavy column-oriented table applies **only on supporting engines/versions**:

```sql
-- ONLY use if your ADB PG edition/version supports append-only column storage.
-- Serverless mode restricts certain WITH storage_parameters per 2026 docs.
CREATE TABLE lms_events_columnar (
    event_id BIGINT,
    tenant_id TEXT,
    event_day DATE,
    amount NUMERIC(12,2)
)
WITH (appendonly=true, orientation=column)
DISTRIBUTED BY (event_id);
```

**Warning:** Serverless mode does not support certain `WITH storage_parameter` clauses; Beam hybrid row-column storage exists only in V7.0; `DISTRIBUTED REPLICATED` is supported from V6.0 onward, not V4.3. Check version/Region docs before copying SQL.

### 13.2. Distribution Strategies in ADB PostgreSQL

- **Hash distribution:** `DISTRIBUTED BY(student_id)` when joins frequently use `student_id` and values distribute evenly.
- **Random distribution:** `DISTRIBUTED RANDOMLY` when no clear key fits; joins typically require shuffles.
- **Replicated dimension:** `DISTRIBUTED REPLICATED` for small dimensions on **supporting versions**; avoid duplicating huge tables.
- **Columnar storage:** suits append/batch loads + narrow-column scans; row-oriented suits point updates; hybrid depends on version/Edition.

`EXPLAIN` shows the plan only; `EXPLAIN ANALYZE` **executes the query** and can consume significant compute. Test carefully within lab limits.

Sources: [ADB PostgreSQL Manage tables](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/manage-tables), [Table distribution](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/define-table-distribution), [Storage models](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/user-guide/storage-models).

## 14. Reporting SQL: Revenue, Cohorts, and Funnels

These SQL examples illustrate analytical logic. Date functions, JSON syntax, identifier quoting, and optimizer hints differ across MySQL, PG, ClickHouse, and MaxCompute; adapt to your dialect and Edition.

### 14.1. Revenue by Course

```sql
SELECT tenant_id, course_id,
       COUNT(*) AS paid_events,
       SUM(amount) AS total_revenue
FROM lms_analytics.enrollment_events
WHERE event_type = 'PAID'
  AND event_day >= '2026-11-01'
  AND event_day < '2026-12-01'
GROUP BY tenant_id, course_id
ORDER BY total_revenue DESC
LIMIT 20;
```

Production must deduplicate `payment_id`, deduct refunds/chargebacks, enforce currency/timezones, and verify authoritative transaction states. If a payment emits multiple retried events, `COUNT(*)` overstates real payments.

### 14.2. Monthly Cohort Retention

Logic: each student's first enrollment month → each month they remain active → retained student count.

```sql
-- Conceptual SQL; requires ETL to populate the monthly tables below.
WITH first_enrollment AS (
    SELECT tenant_id, student_id, MIN(enrolled_month) AS cohort_month
    FROM analytics_enrollment_monthly
    GROUP BY tenant_id, student_id
),
monthly_active AS (
    SELECT DISTINCT tenant_id, student_id, active_month
    FROM analytics_activity_monthly
)
SELECT f.tenant_id, f.cohort_month, a.active_month,
       COUNT(DISTINCT f.student_id) AS retained_students
FROM first_enrollment f
JOIN monthly_active a
  ON a.tenant_id = f.tenant_id
 AND a.student_id = f.student_id
WHERE a.active_month >= f.cohort_month
GROUP BY f.tenant_id, f.cohort_month, a.active_month
ORDER BY f.tenant_id, f.cohort_month, a.active_month;
```

**These two monthly tables are not created by Section 12's DDL**; populate them via DataWorks/ETL. Computing retention percentages also requires cohort denominators, active-user rules, handling incomplete current months, and late events.

### 14.3. Funnel: VIEW → ENROLL → PAID

```sql
SELECT tenant_id, course_id,
       COUNT(DISTINCT CASE WHEN event_type='VIEWED' THEN student_id END) AS viewers,
       COUNT(DISTINCT CASE WHEN event_type='ENROLLED' THEN student_id END) AS enrollers,
       COUNT(DISTINCT CASE WHEN event_type='PAID' THEN student_id END) AS payers
FROM lms_analytics.enrollment_events
GROUP BY tenant_id, course_id;
```

This query merely counts users appearing at each stage **without enforcing chronological event-time step order**. True funnels must verify step ordering, session/attribution windows, bot filtering, deduplication, and timestamps.

## 15. SQL Optimization: EXPLAIN Before Adding Resources

### 15.1. Slow-Query Analysis Process

1. Capture query fingerprint, sample parameters, dataset size, runtime, and concurrency.
2. Check partition key filters: is pruning working or scanning months of data?
3. Check data distribution/skew: is one worker handling almost all rows?
4. Inspect JOIN plans: broadcast vs. repartition shuffle vs. large fact-to-fact joins.
5. Check table statistics/cardinality; refresh stats where supported.
6. Check sort/group-by operations: disk spills, memory quotas, distinct counts.
7. Check projected columns: avoid `SELECT *` on wide tables.
8. Check network/cluster resources and workload management/group throttling.
9. Test SQL rewrites, pre-aggregations/materialized views, or distribution/partition tweaks in POC.
10. Re-benchmark using **identical datasets, concurrency, cache warm-up state, and SLOs**.

### 15.2. Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| `SELECT *` on an 80-column fact | Excessive bytes scanned | Select only needed columns |
| Wrapping partition key in functions in `WHERE` | Breaks partition pruning | Filter typed ranges directly |
| Joining two massive facts before aggregating | Heavy shuffles/memory spills | Pre-aggregate to common grain first |
| Distributing by date or hot course | Worker skew | High-cardinality balanced key |
| Many BI users firing long SQL concurrently | Long query queues | Resource groups, query caps, materialized views |
| Unstandardized local event datetimes | Missing/shifted days across timezones | Store UTC + business date conversion |
| Counting raw clickstream directly | Duplicates distort metrics | Deduplicate `event_id` and handle retractions |
| Reports scanning 24 months of raw page views | High cost and latency | Partitioning, summary marts, cached dashboards |
| Partitioning per student | Extreme metadata overhead | Partition by time; hash-distribute by ID |
| Infinite retries on query timeouts | Retry storms and runaway bills | Deadlines, retry budgets, cancellation |
| Upgrading Edition to "fix" unfiltered SQL | Higher cost without guaranteed speedup | Inspect EXPLAIN and optimize queries first |

### 15.3. Materialized Views and Freshness

Materialized views and aggregate tables speed up reads at the cost of **refresh/maintenance compute** and potential staleness. ADB for PostgreSQL and Hologres support incremental/real-time materialized views depending on version and query shapes. Measure **both p95 query speed and result freshness**—never call a view "real-time" if upstream pipelines or refreshes lag.

## 16. Security: RAM, VPC, Database SQL Grants, and BI Authorization

### 16.1. Four Security Boundaries

| Layer | Controls What? | Common Mistake |
|---|---|---|
| **Alibaba Cloud RAM** | Who creates/deletes/modifies clusters, KMS, DTS, DataWorks/billing | Granting cloud FullAccess to Reporting API |
| **VPC/private endpoint/allowlist** | Which processes can open TCP connections to DB | Opening public endpoints / `0.0.0.0/0` to "fix" timeouts |
| **Database accounts/`GRANT`** | Who can `SELECT`, `CREATE DDL`, `UPDATE/DELETE` | Sharing privileged DB accounts with BI tools |
| **Application/BI auth** | Which tenant/course a user owns and which reports they see | Trusting client-sent `tenantId` without validation |

Network reachability or RAM roles **do not grant SQL privileges**. Kubernetes Pod RBAC likewise does not grant SQL permissions inside AnalyticDB.

### 16.2. Private Connectivity and TLS

- Provision clusters/reporting endpoints in the right Region using internal endpoints where supported.
- Configure IP/CIDR allowlists or security groups accurately: verify real ACK egress source IPs and DataWorks resource group networks.
- Enable TLS where supported, verifying certificates/hostnames and managing CAs/truststores—never disable validation in production.
- Never embed DB passwords in container images, committed `application.yml`, bash history, or BI links; use Secrets Manager/RAM/RRSA.
- For on-premises BI, prefer VPNs, private connectivity, or controlled bastions over wide public database access.
- Verify data residency, cross-region, and cross-account rules across warehouses, OSS lakes, and external connectors.

### 16.3. Governance for Analytical Data

- Classify data as `public/internal/confidential/restricted`; replicate only approved columns.
- Apply masking/pseudonymization, row/column access controls, or authorized views—never assume analytical copies are public.
- Audit SQL queries, CSV/Excel exports, OSS downloads, and policy changes.
- Enforce retention/lifecycle, data erasure, and OLTP correction propagation.
- Avoid high-cardinality metric labels carrying user IDs or PII; log only redacted SQL fingerprints.
- Enforce independent access controls on database backups, DR copies, and event logs.

### 16.4. Financial Data Integrity

AnalyticDB stores aggregated revenues, yet **should never serve as the sole authoritative source for payment/settlement decisions**. Refunds, duplicate events, multi-currency FX conversions, and late arrivals must reconcile against the authoritative RDS ledger; privacy and financial compliance apply equally to analytical copies.

## 17. Spring Boot Reporting API: Separating OLTP and OLAP Connections

### 17.1. One Application, Two DataSources, Two Purposes

- **OLTP datasource (RDS):** handles enrollments, payments, and profile/course updates requiring ACID consistency.
- **Analytics datasource (AnalyticDB/Hologres):** read-only access to curated reporting tables with independent concurrency and query timeouts.
- Never point `@Transactional` JPA repositories at AnalyticDB simply by swapping the JDBC URL.
- If the analytics engine goes down, transactional checkout APIs keep running; the reporting API can return `503` or valid cached results labeled with `data_as_of`.
- BI callers may only query their authenticated tenant, allowed time windows, and approved reports.

Spring Boot 3.x skeleton separating the default OLTP datasource from a custom reporting datasource:

```yaml
spring:
  datasource:
    url: ${OLTP_JDBC_URL}
    username: ${OLTP_DB_USER}
    password: ${OLTP_DB_PASSWORD}

app:
  reporting:
    datasource:
      jdbc-url: ${ANALYTICS_JDBC_URL}
      username: ${ANALYTICS_DB_USER}
      password: ${ANALYTICS_DB_PASSWORD}
      maximum-pool-size: 4
      connection-timeout: 2000
    query-timeout-seconds: 15
    max-report-days: 90
    max-concurrent-queries: 8
```

**Note:** `app.reporting.datasource` is not auto-configured into a `DataSource` by Spring Boot. You must bind `@ConfigurationProperties` + `@Bean` for the `HikariDataSource`/`JdbcTemplate` with qualifiers, mark the OLTP datasource `@Primary`, and manage transaction managers separately. Depending on Hikari versions, direct binding uses `jdbc-url` rather than Spring Boot's auto-config `url`. Numeric defaults above are **lab settings** to tune against query latency, DB concurrency, and Pod replicas.

### 17.2. JDBC Connection Strings

| Engine | URL Structure Example | Required Driver |
|---|---|---|
| ADB for MySQL | `jdbc:mysql://<ADB_MYSQL_PRIVATE_ENDPOINT>:3306/lms_analytics` | MySQL JDBC with TLS |
| ADB for PostgreSQL | `jdbc:postgresql://<ADB_PG_PRIVATE_ENDPOINT>:5432/lms_analytics` | PostgreSQL JDBC with TLS |
| Hologres | PostgreSQL-protocol JDBC with real instance endpoint/port | PostgreSQL JDBC |
| ClickHouse | ClickHouse JDBC URL per provided edition/driver/endpoint | ClickHouse JDBC |
| MaxCompute | MaxCompute JDBC/SDK/SQL gateway per product docs | MaxCompute driver/SDK |

Ports shown are **common defaults**, not guaranteed across all editions/Regions. Retrieve real endpoints from the console, configure trusted CAs, and use least-privilege SQL accounts. Per [ADB MySQL JDBC docs (07/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/java), use the MySQL driver with default port 3306 when endpoints match.

### 17.3. Parameterized SQL and Row-Level Authorization

Java **skeleton** using an injected reporting `JdbcTemplate`:

```java
public List<CourseRevenueRow> reportRevenue(
        AuthenticatedPrincipal principal,
        LocalDate fromInclusive,
        LocalDate toExclusive) {
    String tenant = principal.authorizedTenantId(); // server-verified
    long days = ChronoUnit.DAYS.between(fromInclusive, toExclusive);

    if (days < 1 || days > 90) {
        throw new IllegalArgumentException("Report date range is not allowed");
    }

    String sql = """
        SELECT course_id, SUM(amount) AS revenue
          FROM lms_analytics.enrollment_events
         WHERE tenant_id = ?
           AND event_type = 'PAID'
           AND event_day >= ?
           AND event_day < ?
         GROUP BY course_id
         ORDER BY revenue DESC
         LIMIT 20
        """;

    return analyticsJdbc.query(sql,
        (rs, n) -> new CourseRevenueRow(
            rs.getLong("course_id"), rs.getBigDecimal("revenue")),
        tenant, Date.valueOf(fromInclusive), Date.valueOf(toExclusive));
}
```

This structural snippet **is not a complete Java class** (omits imports, DI, records, error handling, and bean wiring). Text blocks require a compatible Java version. Never pass arbitrary client SQL into JDBC. If clients choose sort/group columns, enforce a strict allowlist/enum with parameterized values and bind `tenant` from the authenticated principal rather than trusting `?tenantId=...`.

### 17.4. Shielding the Database from BI Traffic

- Rate-limit report requests per user/tenant and cap global SQL concurrency.
- Enforce statement timeouts, memory caps, and result-size limits.
- Caching results for 15–60 seconds lowers load, provided freshness matches requirements and PII is never shared across caches.
- During an RDS OLTP outage, never substitute warehouse data to authorize live payments.
- Source `data_as_of` from pipeline watermarks rather than `SELECT NOW()` at query time.
- Monitor `query_timeout`, `db_pool_pending`, p95 API latency, and bytes scanned per request.

## 18. Lab A — AnalyticDB for MySQL Revenue Dashboard

**Objective:** provision a lab cluster, load synthetic data, run basic SQL aggregates, measure timings, and design an RDS → AnalyticDB CDC pipeline.

### 18.1. Prerequisites and Safety

- Authorized Alibaba Cloud lab account/Region with budget, owner, and cleanup schedule.
- **Basic Edition** for non-HA labs; choose Enterprise Edition to test production HA. Do not provision legacy Data Lakehouse Edition.
- Private endpoint/whitelists matching ECS/ACK/BI sources; separate DDL accounts from reporting read accounts.
- Run via SQL console or MySQL JDBC; skip creating a live RDS if outside budget.
- Use strictly synthetic rows with zero student PII.
- Cap concurrency and query runtime; never stress shared clusters/tenants.

### 18.2. Procedure

1. In the **AnalyticDB for MySQL console**, pick Region/Edition/SKU and record cluster ID, vSwitch, VPC, compute nodes, and storage.
2. Create a schema-owner account for data setup and a separate read-only account for BI.
3. Configure internal endpoints, whitelists, and TLS; verify connectivity via console or MySQL JDBC.
4. Execute `CREATE DATABASE`/`CREATE TABLE`/`INSERT` from Section 12 and confirm 5 rows.
5. Run revenue-by-tenant/day and top-course SQL, reconciling manually:
   - Tenant `t-13` has two payment events × 199,000 = 398,000 (lab units).
   - Tenant `t-28` has no `PAID` rows in sample → `paid_amount = 0`.
6. Run `EXPLAIN` to inspect filters, aggregations, and data distribution.
7. If using a safe workload generator, load a small synthetic batch and capture p50/p95, query memory, and bytes scanned.
8. Verify the BI account succeeds on `SELECT` and is denied on `DROP`/`DELETE`, **strictly inside the lab schema**.
9. If a lab RDS MySQL is available: configure DTS full + incremental per prerequisites; measure full-load impact, CDC lag, reconciliation, and duplicate/cascade edge cases.
10. Record daily costs and delete lab cluster/ingestion resources afterward to stop charges.

**Never conclude "ADB serves a billion rows sub-second" from a 5-row lab table.** Small lab runs prove syntax and workflows; performance claims require a representative POC dataset.

### 18.3. Failure Modes to Verify

- BI query missing tenant filter → **fails security check**.
- Source RDS executes UPDATE/DELETE unsupported by a DTS task mode → target diverges, requiring reconciliation.
- DTS lags 8 minutes while BI displays "real-time" → **fails freshness check**.
- Basic Edition suffers an instance failure → lacks HA; unsuitable for critical production reporting.
- Credentials/metadata leaked in CI logs → fails governance; halt and execute incident response.

## 19. Lab B — AnalyticDB for PostgreSQL: Distribution and Column Store

**Objective:** understand MPP distribution plans, use PostgreSQL-compatible SQL, and test row vs. column storage **strictly within supported versions**.

1. Provision an authorized lab AnalyticDB for PostgreSQL instance in the target VPC/Region.
2. Record exact version (V4.3/V6.0/V7.0) and mode (**elastic storage or serverless**).
3. Create the row-oriented table from Section 13 and run aggregate queries.
4. Inspect `EXPLAIN` for worker distribution and data motion.
5. If your mode supports `WITH (appendonly=true, orientation=column)`, create a columnar table with synthetic data; skip if serverless mode restricts `WITH`.
6. Load matching data/queries and compare read/aggregation latency, insert throughput, and memory/disk footprint.
7. Test `DISTRIBUTED BY (student_id)` on a cloned lab table to observe JOIN co-location.
8. Test `DISTRIBUTED REPLICATED` only on small dimensions in **V6.0+**, never on huge tables.
9. Connect via read-only PostgreSQL JDBC over TLS and test timeout/failure handling.
10. Document query plans, measurements, costs, and tear down resources cleanly.

When comparing row vs. column stores, control for warmed caches, dataset size, concurrency, and multiple iterations—a single query timing is inconclusive. Never assume native RDS PG compatibility for functions or transaction semantics without testing on AnalyticDB PG.

## 20. Lab C — POC Selecting Among MaxCompute, Hologres, and ClickHouse

This lab **does not require provisioning three separate live clusters**. Complete a fair POC comparison matrix and run live tests only on services covered by your budget.

### 20.1. Three Hypothetical Workload Profiles

| Profile | Workload | Shortlist |
|---|---|---|
| **A — Nightly financial reports** | 8 TiB logs, 2 hours/day batch SQL, 24h lag acceptable | MaxCompute + OSS data lake, or ADB Enterprise lakehouse |
| **B — Campaign dashboard** | 200 GiB/day Kafka events, <15 s freshness, 500 concurrent viewers | Hologres + Flink vs. ADB real-time ingest |
| **C — Ad-hoc events** | 10 billion multi-dimensional rows, wide-table analytics | ApsaraDB ClickHouse vs. AnalyticDB per actual query mix |

These figures are **not proven sizing/throughput limits**. Validate every choice with a POC using exact SKUs and measurements.

### 20.2. How to Compare Fairly

- Identical dataset, schema semantics, timezones, data quality rules, and masking.
- Identical query suite (revenue, cohort, funnel, multi-dimensional filters).
- Identical baseline/peak concurrency, warm-up, and query budgets.
- Identical ingestion patterns: batch, streaming, duplicates, upserts, late events, deletes.
- Identical freshness definition measured **source-to-query visibility**, not query runtime alone.
- Compare p50/p95/p99 query latency, throughput, queue times, scanned bytes, and cost/query.
- Evaluate driver/BI compatibility, export governance, DR/recovery, and Region availability.
- Measure full TCO: compute/storage, DTS/DataWorks/Flink ingestion, OSS/networking, logs, and ops effort.

**PASS criterion:** satisfies data correctness, freshness, interactive SLAs, and budget simultaneously—not merely the fastest p50 query.

## 21. Operating HA, Backups, and Recovery for Analytics

### 21.1. HA Differs from Data Recovery

- **HA:** multi-replica/multi-AZ failover handles node crashes per SKU/Edition, though applications may experience connection resets.
- **Backup/PITR:** restores accidental deletions, bad schema migrations, or corrupt pipeline writes. Replicating corrupt data across HA replicas does not protect against logical errors.
- **RPO:** maximum acceptable data loss; warehouses **rebuilt from upstream sources** can define RPO differently from OLTP, provided source/binlog retention suffices.
- **RTO:** total time until reports recover, covering restore, CDC replay, cache warm-up, validation, and BI reconnection.
- **Region DR:** cross-region copies, network/IAM, KMS, endpoint failover, DataWorks/DTS tasks, and audit logs must all be planned.

### 21.2. Edition Drives HA Capabilities

- ADB MySQL **Enterprise Edition** provides multi-replica storage suited for production HA per contract/config; **Basic Edition** is single-replica without HA.
- ADB PostgreSQL availability depends on instance mode, topology, and Region; never assume "serverless = zero downtime ever."
- Hologres, MaxCompute, and ClickHouse carry distinct SLAs/backup/failover mechanics per edition and Region.
- Configure bounded JDBC connection retries; avoid infinite retries of heavy queries during failovers.

### 21.3. Recovery When a Pipeline Corrupts Data

Scenario: a Flink job processes duplicate events and doubles total revenue.

1. **Preserve evidence:** source offsets/CDC positions, job versions, query snapshots, audit logs.
2. Stop or isolate the faulty writer without deleting source data.
3. Scope the corruption by tenant, time range, and partitions.
4. Fix transform/dedup logic in staging and validate event replay.
5. Rebuild affected partitions/tables from the **authoritative source** or validated data lake snapshot.
6. Run reconciliation: row counts, distinct event IDs, monetary sums, and business invariants.
7. Cut BI reports back to the verified curated table and publish updated `data_as_of`.
8. Record actual RTO, monitor for recurrence, and close the incident.

**Never wipe the entire analytical warehouse as an automatic "rollback"** without verifying source logs/retention can rebuild everything, and never roll back production RDS because an analytical replica is wrong.

## 22. Monitoring: Query Latency and Freshness Together on One Dashboard

| Metric | Source | Meaning |
|---|---|---|
| Query p50/p95/p99 | AnalyticDB/Hologres/ClickHouse metrics, APM | User-facing report latency |
| Query queue wait | Workload/resource group metrics | Concurrency vs. capacity |
| Scanned bytes/rows | Query profile / EXPLAIN | Pruning vs. full scan |
| CPU/memory/spill | Worker/segment/resource group metrics | Skew and memory pressure |
| Worker skew | Per-worker/task stats | Imbalanced distribution key |
| Query timeouts/cancellations | Engine/BI API logs | Retry storms and UX errors |
| DTS/CDC lag | DTS task/offsets, DataWorks schedules | Data freshness degradation |
| End-to-end event age | Event timestamp → warehouse visibility | Real freshness SLO |
| Reconciliation diff | SQL data quality jobs | Business correctness |
| Hot/cold/cache storage | Engine billing/metrics | Storage cost and pruning |
| OSS scan/read requests | OSS logs/compute metrics | Lake query expenses |
| BI export/access audit | Quick BI/SQL audit/ActionTrail | Data leaks / unauthorized reports |
| Dashboard 4xx/5xx | ALB/API metrics | Auth and availability |
| Compute/billing spikes | Cost Management, Budgets | Runaway SQL or scheduled jobs |

### 22.1. Defining a Measurable SLO

Hypothetical training dashboard targets:

```text
Dashboard query latency p95:       < 800 ms
Dashboard data freshness p95:      < 60 s
Data correctness reconciliation:   >= 99.99% accepted records
Dashboard monthly availability:    99.9% target
Reporting API max concurrency:     40 queries per app group
Query timeout:                     15 s
Worst-case source log replay:      24 h after pipeline outage
```

Illustrative only—**not product SLAs**. If 50 app Pods each maintain an analytics pool of 10 JDBC connections, that creates 500 connections before counting BI tools; size engine concurrency, queues, and memory accordingly. For p95 freshness, rely on synchronized clocks and true event/commit times—never mistake `MAX(row_timestamp)` for full dataset freshness.

### 22.2. Alert on Symptoms, Not CPU Alone

- **Freshness lag** > SLO for 5 min → pipeline/DTS/DataWorks incident.
- **p95 query latency** rises while ingestion is normal → scan/skew/concurrency/plan regression.
- **Row count/checksum divergence** in payment facts → data quality incident.
- **Bytes scanned per dashboard view** jumps → query missing partition filters.
- **Storage API/OSS errors** → external table/catalog/connectivity issue.
- **Quota exceeded** → query rejections/queueing, budget/resource group cap.
- **Unauthorized export** → security incident even when queries succeed.

## 23. Total Cost of Ownership: Look Beyond Cluster Fees

### 23.1. TCO Model

```text
Monthly analytics TCO =
    OLAP compute (reserved + elastic/serverless/query units)
  + hot/cold/cache/table storage
  + backups/replicas and disaster recovery
  + DTS/DataWorks/Flink/SLS/Kafka ingestion and transformation
  + OSS scans, storage APIs, network / cross-region egress
  + BI licensing, query APIs, and result/export storage
  + KMS, audit logs, monitoring, and retention
  + data quality/reconciliation jobs
  + DBA/platform/SRE operations and incident recovery
```

**AnalyticDB MySQL Enterprise/Basic** bills compute, storage, API requests, and backups (legacy modes use reserved/elastic resource groups). **AnalyticDB PostgreSQL** bills compute/storage per mode/Edition. **MaxCompute** bills storage and compute/tasks; **Hologres** bills compute + storage; **ClickHouse** bills cluster/storage per Edition. Always check the pricing calculator and real invoices for your Region/SKU.

### 23.2. Purely Hypothetical TCO Comparison

| Item | Option A (Hypothetical USD/mo) | Option B (Hypothetical USD/mo) |
|---|---:|---:|
| Analytical compute | 650 | 390 |
| Storage + backups | 210 | 330 |
| DTS/DataWorks/Flink | 180 | 260 |
| OSS/network | 65 | 95 |
| BI/monitoring/audit | 120 | 145 |
| **Total** | **1,225** | **1,220** |

Illustrative math only, **not 2026 Alibaba Cloud prices**. Option B looks \$5/month cheaper yet fails p95 latency SLOs, making Option A the viable business choice. Conversely, for a batch workload running 2 hours/day, serverless/auto-suspend engines can beat always-on clusters even with lower peak speeds.

### 23.3. Easily Overlooked Costs

- DataWorks exclusive resource groups, DTS full-load + incremental tasks, and logs.
- A BI dashboard auto-refreshing every 5 seconds for 500 viewers generates heavy query volume; caching and scheduled refreshes cut waste.
- Small OSS files drive metadata requests and scan overhead; compaction and partition tuning consume compute.
- Query spills, failed queries, and automatic retries consume billable resources.
- Daily full-dataset DQ jobs can cost more than dashboards.
- Cross-region copies, KMS encryption, and log retention.
- Exporting PII datasets to OSS or BI desktops introduces security and data-lifecycle liabilities.
- Forgotten POC/lab resources left running continuously accrue charges.

## 24. Migration and Cutover Workflow for a Reporting Workload

### 24.1. OLTP-to-OLAP Replication Is Not "Database Replacement"

The goal is usually **adding an analytical tier** while keeping RDS authoritative. Cutover redirects **report reads**, never transactional writes. Key risks are mismatched BI results, missed latency SLOs, or stale data.

```mermaid
flowchart TD
    A["Inventory reports + SQL + SLO"] --> B["Choose analytics engine/edition"]
    B --> C["Schema mapping, grain, CDC + security"]
    C --> D["Create lab, load full source snapshot"]
    D --> E["Incremental CDC / event ingest"]
    E --> F["Parallel BI queries + reconciliation"]
    F --> G{"Freshness, correctness,\nlatency and TCO PASS?"}
    G -->|"No"| H["Tune schema/pipeline, retest"]
    H --> F
    G -->|"Yes"| I["Canary 5% reporting users"]
    I --> J{"SLO stable?"}
    J -->|"No"| K["Route reports back to prior source\nand reconcile gaps"]
    J -->|"Yes"| L["Progressive rollout + audit"]
    L --> M["Retire old report path after retention"]
```

### 24.2. Pre-Canary Checklist

1. Baseline reports captured from RDS/read replica with expected aggregations.
2. Consistent snapshot timestamp and CDC binlog/offset position established.
3. Row counts, distinct key counts, and monetary sums validated per tenant/date.
4. Record age/lag caps verified; BI displays `data_as_of`.
5. SQL auth, tenant scoping, and export governance verified.
6. Query p95/p99, concurrency queues, and cost measured under load.
7. Traffic rollback routing tested without impacting OLTP data.
8. Alerts and runbooks active for pipeline errors and DDL drift.
9. Source log retention sufficient for replay within RTO.
10. Release/BI owners, dashboards, and migration tickets logged.

### 24.3. Rolling Back Reports Safely

- Route BI/API reads back to the prior source only if query semantics match and without overloading the RDS writer with full scans.
- If falling back to an RDS read replica, check replica lag/capacity and enforce rate limits to protect OLTP.
- If bad reports were exported, identify recipients and issue corrections—do not just patch the SQL.
- Preserve analytical tables/logs for post-incident investigation rather than deleting evidence.
- Never reverse-sync all analytical data back into RDS; the OLAP target is not authoritative.

## 25. Troubleshooting by Fault Layer

| Symptom | Likely Fault Layer | Investigation |
|---|---|---|
| JDBC to ADB MySQL times out | VPC/whitelist/endpoint/TLS | Check internal endpoint, source IP, routes, port, CA |
| RAM role has FullAccess yet `SELECT` denied | Cloud IAM ≠ SQL grants | Check database accounts/schemas/roles |
| Reporting API reads another tenant | App auth / key / data policy | Bind tenant from authenticated principal; use authorized views |
| DTS task Running yet ADB empty | Mapping/full sync/schema permissions | Check task logs, table selection, failed DDL |
| DTS lags 8 min while BI says "real-time" | CDC/backlog/BI cache | Check watermarks, event age, refresh intervals |
| RDS foreign keys missing in ADB | DTS schema sync limitations | Implement DQ rules and reconciliation |
| Revenue doubled | Duplicate events / JOIN grain | Deduplicate `payment_id` and pre-aggregate |
| ADB MySQL rejects SQL syntax despite MySQL driver | Dialect/Edition support | Check DDL/UPDATE/INDEX engine docs |
| ADB PG V4.3 rejects `DISTRIBUTED REPLICATED` | Version limitation | Use hash/random or plan version upgrade |
| ADB PG serverless rejects `WITH appendonly` | Storage mode limitation | Use mode-supported syntax |
| Query p50 fast yet p99 bad at peak | Queue/resource group, spills, skew | Query profiles, concurrency limits, memory |
| One worker at 100% CPU | Hash distribution skew | Check key cardinality and hot partitions |
| Fact-to-fact JOIN very slow | Network shuffle / grain | Co-location, pre-aggregation, EXPLAIN |
| 7-day query scans 24 months | Missing pruning | Typed time predicates, partition design |
| `COUNT(DISTINCT)` OOM | High-cardinality aggregation | Pre-aggregate or approximate where permitted |
| SQL reports wrong calendar date | Timezone / late events | UTC, business timezone, watermarks |
| ADB MySQL Basic outage | Lacks HA | Plan Enterprise Edition or recovery strategy |
| OSS lake scan very slow | Small files, partitions/catalogs | Compaction, columnar formats, pruning |
| DTS full load slows RDS writer | Source read load | Throttle, move off-peak, monitor metrics |
| Hologres dashboard updates slowly | Flink sink/offset/visibility | Job health, source timestamps, watermarks |
| MaxCompute job succeeds yet BI shows stale figures | Downstream refresh/cache | Latest materialization, Hologres/BI sync |
| ClickHouse reports inaccurate updates/deletes | MergeTree/mutation semantics | Data model, dedup, reconciliation |
| BI connections break after failover | Stale JDBC sockets | Bounded retries, pool validation, DNS |
| TCO climbs while traffic stays flat | Full scans, BI refreshes, storage growth | Billing breakdown / query scans |
| Data Lakehouse Edition unavailable for new purchase | Product lifecycle | Choose supported Enterprise/Basic Edition |

### 25.1. 10-Step Runbook

1. Confirm actual **cluster/Edition/Region, query/report, tenant, and SLO**.
2. Verify auth: RAM principal, DB account, BI roles, and tenant filters.
3. Verify private networking, whitelists, TLS, and JDBC connection pools.
4. Break down **source → pipeline → query → BI render** latency using timestamps.
5. Inspect DTS/Flink/DataWorks logs, source offsets, lag, and schema drift.
6. Inspect `EXPLAIN`/profiles, bytes scanned, workers, skew, spills, and queues.
7. Check correctness: duplicates/late events, missing deletes, currency/timezone, joins.
8. Check quotas, cost/resource groups, and concurrent BI sessions.
9. Fix at the right layer in a lab, capturing before/after queries and cost evidence.
10. Canary/roll back reporting routes with rate limits protecting RDS, and write an incident review.

**Never fix every slow query by adding compute**, and never "fix" broken BI metrics by deleting RDS source rows or granting SQL admin to everyone.

## 26. 40-Scenario Verification Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| T1 | RDS serves checkout while BI scans multi-table joins | Assess OLTP impact; avoid unbounded BI on writer |
| T2 | Small BI workload on RDS read replica | Dedicated warehouse may not be needed yet |
| T3 | 10B events needing multi-dimensional aggregates | Run MPP/columnar POC and cost model |
| T4 | ADB MySQL Enterprise Edition | Multi-replica; verify HA/SLA per SKU |
| T5 | ADB MySQL Basic Edition | Single replica; no HA |
| T6 | Data Lakehouse Edition in 2026 purchase menu | Not open for new purchases by default |
| T7 | Legacy DDL mode applied to Enterprise | Verify syntax/Edition compatibility |
| T8 | ADB PG V4.3 `DISTRIBUTED REPLICATED` | Unsupported |
| T9 | ADB PG V7.0 Beam hybrid | Verify mode/version and DDL |
| T10 | ADB PG serverless with `WITH appendonly` | Storage parameters may be unsupported |
| T11 | Calling MaxCompute "strictly overnight batch" | Misses near-real-time / MCQA 2.0 features |
| T12 | Fast Hologres queries with lagging Flink | Freshness SLO fails |
| T13 | ClickHouse under continuous single-row `UPDATE`s | Test mutation semantics; do not treat as OLTP |
| T14 | Hash distribution on low-cardinality date | Skew and hot worker |
| T15 | Daily partitions with 7-day filter | Pruning cuts bytes scanned when valid |
| T16 | Joining payment and event facts at different grains | `SUM` inflated; pre-aggregate first |
| T17 | Retried event duplicates `payment_id` | Deduplicate and reconcile revenue |
| T18 | Summing VND and USD revenue together | Enforce currency grouping / FX policy |
| T19 | Reporting API trusts client-supplied `tenantId` | Fails authorization |
| T20 | Read-only account attempts `DELETE` in lab | Denied by SQL grants |
| T21 | Private endpoint missing source IP allowlist | Connection fails; never open `0.0.0.0/0` |
| T22 | TLS hostname mismatch | Reject connection; never disable verification |
| T23 | MySQL JDBC URL pointed at Hologres | Wrong wire protocol/driver |
| T24 | DTS source RDS table lacks PK requirement | Task/consistency risk |
| T25 | DTS schema sync omits foreign keys | Do not rely on target FKs for OLTP invariants |
| T26 | DTS full load runs at peak hours | RDS load spikes; throttle / reschedule |
| T27 | DTS Running with large incremental lag | Trigger freshness alert and update `data_as_of` |
| T28 | Hourly DataWorks job vs. 15-second freshness SLO | Fails freshness architecture |
| T29 | Out-of-order / duplicate Kafka events | Watermarks, dedup, idempotent sink |
| T30 | OSS holds millions of small files | Compaction, partition, and catalog tuning |
| T31 | Large fact query missing time filter | Full scan; enforce query guardrails |
| T32 | 500 concurrent dashboard viewers | Measure queue/concurrency/cached results |
| T33 | 16 MPP workers, one at 90% load | Skew / distribution key issue |
| T34 | Analytics outage while RDS healthy | Reporting degrades; checkout stays up |
| T35 | 100 ms SQL with 10-minute CDC lag | Cannot claim real-time metrics |
| T36 | Source GDPR/erasure missing from target | Privacy data-quality failure |
| T37 | Warehouse restored without replaying CDC | Stale data; RPO unmet |
| T38 | BI canary target `SUM` diverges from source | Block cutover; reconcile |
| T39 | 30 Pods × max pool 4 analytics connections | 120 max JDBC connections before BI tools |
| T40 | Cheaper engine fails query SLO/freshness | Rejected despite lower price/core |

**Failover, deletion, high-load, and SQL privilege tests must run strictly in authorized labs**, never against production data or shared clusters.

## 27. Analytics Platform Selection Case Study

An edtech company has 1.5 million learners, 80 million enrollments, and 2 billion learning events. RDS MySQL stores 1.2 TiB of transactions; OSS holds logs. Dashboards serve 120 analysts/viewers needing <1 s p95 query latency and <60 s data freshness; annual finance reports accept 1–2 hour batch runs.

| Option | Architecture | Advantages | Risks to Verify |
|---|---|---|---|
| A | RDS read replica + BI SQL | Fewer services, easy ops | Heavy scans/concurrency overload replica, lag |
| B | RDS → DTS → ADB MySQL Enterprise → BI | MySQL SQL, MPP/HA, close to source | CDC, partitioning, freshness, TCO |
| C | RDS/Kafka → Flink → Hologres and MaxCompute | Real-time serving + historical warehouse | More components, schemas, ops overhead |
| D | OSS + MaxCompute → ClickHouse serving | Open lake + columnar OLAP | Dual storage, ingestion/cost, dialect |

### 27.1. Learner Deliverables

1. Classify which reports are OLTP vs. OLAP and identify the source of truth.
2. Specify p95/p99 query latency, freshness, concurrency, dataset size, availability, and retention.
3. Shortlist two architectures and justify rejecting the others.
4. Select AnalyticDB MySQL **Enterprise vs. Basic** matching HA goals and 2026 purchase availability.
5. Design RDS → DTS full/incremental sync, accounting for full-load impact and binlog/FK caveats.
6. For clickstream, design Kafka/SLS → Flink/DataWorks → OLAP with dedup/late-event rules.
7. Design fact/dimension schemas, grain, SCDs, distribution, and partitions.
8. Write revenue/cohort/funnel SQL separating executable lab SQL from conceptual SQL.
9. Document hop-by-hop freshness budgets and `data_as_of` timestamps.
10. Design VPC/TLS, read-only SQL grants, BI tenant isolation, and privacy controls.
11. Benchmark on equal datasets/query mixes/concurrency and compute cost per query.
12. Evaluate RPO/RTO, backups, CDC replay, and DR Region plans.
13. Design BI canary/rollback routing without moving OLTP writes.
14. Build reconciliation alerts for paid amounts and unique users.
15. Design operational dashboards and budget guardrails.

### 27.2. Architecture Decision Record Template

```text
Decision ID / Review date:
Source-of-truth database and engine versions:
Analytics product shortlist + editions:
Source rows, data size, growth rate:
BI report classes and SQL fingerprints:
p50/p95/p99 query SLO:
End-to-end freshness SLO and watermark:
Concurrent users/queries and max queue:
Distribution/partition design and retention:
Full/incremental load tool and limits:
Duplicate/late event policy:
Reconciliation checks and allowed divergence:
RAM / VPC / SQL grants / BI tenant policy:
HA/backup/RPO/RTO/replay plan:
Compute/storage/ingest/network/BI/log TCO:
POC results / blockers / scorecard:
Canary routing and rollback:
Owner and re-evaluation date:
```

## 28. Self-Check Questions

1. **Is every `SELECT` query OLAP?** No—point lookups by PK are typically OLTP.
2. **What is MPP?** Distributing data and compute across multiple workers while a coordinator merges results.
3. **When does columnar storage fit?** Scanning millions/billions of rows while reading only a few columns.
4. **Is a distribution key the same as a partition key?** No—one distributes rows across workers, the other prunes data and manages lifecycles.
5. **Does 100 ms p95 SQL guarantee 100 ms data freshness?** No.
6. **What are the newer 2026 ADB MySQL Editions?** Enterprise (multi-replica) and Basic (single-replica).
7. **Is Data Lakehouse Edition still open for new purchases?** No, per official Getting Started guidance.
8. **Does ADB PostgreSQL V4.3 support replicated tables?** No—that feature starts in V6.0.
9. **Does serverless ADB PG support every `WITH` storage model?** No.
10. **Is ADB PostgreSQL identical to RDS PostgreSQL?** No; one is MPP OLAP, the other is OLTP.
11. **What is Hologres used for?** Real-time analytics and interactive online serving.
12. **Does MaxCompute in 2026 run strictly offline?** No; it supports near-real-time features and MCQA acceleration.
13. **Is ClickHouse suited by default for OLTP row updates?** No; mutation semantics must be tested.
14. **Is DataWorks a database query engine?** No; it primarily handles integration and orchestration.
15. **Does DTS automatically sync all foreign keys and DDL?** No; limits depend on source/target pairs.
16. **Why do CDC pipelines require keys?** To identify rows, deduplicate, and apply updates accurately.
17. **What goes wrong when joining fact tables at different grains?** Row multiplication inflates `COUNT`/`SUM`.
18. **What denominator does cohort retention require?** The initial cohort size.
19. **Does funnel `COUNT(DISTINCT)` verify event order?** No; event-time sequence must be enforced.
20. **Does RAM FullAccess grant SQL `SELECT` automatically?** No.
21. **Is `tenantId` from a query parameter sufficient authorization?** No.
22. **If DTS is Running with 8-minute lag, is the dashboard real-time?** No.
23. **Does Basic Edition suit HA production?** No, if HA is required.
24. **Can ADB analytics replace RDS for payment transactions?** Not by default.
25. **What must a POC measure?** Correctness, freshness, p95/p99, concurrency, and TCO.
26. **Should you add nodes to fix a query lacking partition filters?** Not before inspecting `EXPLAIN`.
27. **Can BI exports leak PII?** Yes; enforce masking, permissions, and auditing.
28. **Does rolling back a report switch database writes?** No.
29. **Once a warehouse backup finishes restoring, is RTO complete?** No—you still need CDC replay, validation, and BI reconnection.
30. **Does one engine win every analytics workload?** No.

## 29. Common Pitfalls and Prevention

- Using an analytical warehouse as the payment source of truth merely because SQL aggregates run fast.
- Labeling a dashboard "real-time" without measuring commit-to-query visibility and watermarks.
- Applying legacy AnalyticDB pricing/modes to new 2026 instances.
- Comparing marketing QPS across different datasets, concurrencies, and SKUs.
- Skipping dedup/idempotency, inflating reported revenue.
- Omitting tenant filters because the warehouse "runs inside a VPC."
- Connecting BI/dashboards with privileged database accounts.
- Letting analysts run unbounded full scans and budget-free retries.
- Changing production distribution/partition keys without backfill, validation, and rollback plans.
- Running DTS full loads during peak hours, degrading or breaking OLTP.
- Treating HA replicas as backups against logical deletions.
- Pricing by cost/core while ignoring scanned bytes, BI refreshes, DataWorks, Flink, and SLS.
- Skipping source-to-target reconciliation after failed DDL or cascade events.
- Purging RDS/source logs right after canary cutover while replay might still be needed.
- Lacking runbooks separating query latency from data freshness.

## 30. Official References (Checked Through 29/11/2026)

1. [AnalyticDB for MySQL — Product overview](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/what-is-analyticdb-for-mysql): MPP, MySQL protocol, data sources.
2. [AnalyticDB MySQL — Editions (09/2026)](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/editions): Enterprise/Basic and legacy editions.
3. [AnalyticDB MySQL — Getting Started Enterprise/Basic](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/getting-started/getting-started-with-analyticdb-for-mysql): Data Lakehouse Edition unavailable for new purchases.
4. [AnalyticDB MySQL — Compute layer](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/compute-layer): reserved/elastic/serverless models.
5. [AnalyticDB MySQL — Supported data sources](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/supported-data-sources): RDS/OSS/Kafka/SLS ingestion.
6. [AnalyticDB MySQL — Schema design](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/use-cases/schema-design): distribution and partitioning.
7. [AnalyticDB MySQL — JDBC](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/java): MySQL JDBC client and default port.
8. [AnalyticDB MySQL — Billing](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/product-overview/billable-items-of-enterprise-edition): compute/storage/API items.
9. [AnalyticDB for PostgreSQL — Overview](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/overview-product-overview): MPP/Serverless, SQL.
10. [ADB PostgreSQL — Execution engine](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/product-overview/execution-engine): vectorized/JIT execution.
11. [ADB PostgreSQL — Manage tables](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/manage-tables): `CREATE TABLE`.
12. [ADB PostgreSQL — Table distribution](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/developer-reference/define-table-distribution): hash/random/replicated.
13. [ADB PostgreSQL — Storage models](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-postgresql/user-guide/storage-models): row/column/hybrid.
14. [DTS RDS MySQL → ADB MySQL (10/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-instance-to-an-analyticdb-for-mysql-cluster): full/incremental.
15. [DTS RDS MySQL → ADB MySQL V3](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-analyticdb-for-mysql-v3-0-cluster): binlog/foreign-key/cascade constraints.
16. [DTS supported databases](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): support matrix.
17. [DataWorks — Import RDS to ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-4): sync job.
18. [DataWorks — Import OSS to ADB](https://www.alibabacloud.com/help/en/analyticdb/analyticdb-for-mysql/user-guide/use-dataworks-to-import-data-5): data lake source.
19. [Hologres — What is Hologres?](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres): real-time OLAP.
20. [Hologres — Scenarios](https://www.alibabacloud.com/help/en/hologres/product-overview/scenarios): dashboards/Flink/online serving.
21. [MaxCompute — Overview (10/2026)](https://www.alibabacloud.com/help/en/maxcompute/user-guide/what-is-maxcompute): serverless, near-real-time, MCQA.
22. [MaxCompute — Storage overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/storage-overview): tiers/columnar/data lifecycle.
23. [ApsaraDB for ClickHouse — Product overview](https://www.alibabacloud.com/help/en/clickhouse/product-overview/what-is-apsaradb-for-clickhouse): managed ClickHouse/editions.
24. [ClickHouse — Typical scenarios](https://www.alibabacloud.com/help/en/clickhouse/product-overview/typical-scenarios): wide-table BI/events.
25. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): check rates by Region/SKU; never substitute for real billing measurements.

**Remember:** **AnalyticDB for MySQL** suits MySQL-compatible OLAP SQL and multi-source ingestion; **AnalyticDB for PostgreSQL** brings MPP to the PG/Greenplum ecosystem; **Hologres** excels at real-time interactive/online serving; **MaxCompute** anchors large-scale warehousing alongside newer incremental/near-real-time features; and **ClickHouse** targets columnar event analytics. Choose based on **correctness, data freshness, query latency/concurrency, security, operational fit, and measured TCO**—never on product hype or marketing QPS alone.
