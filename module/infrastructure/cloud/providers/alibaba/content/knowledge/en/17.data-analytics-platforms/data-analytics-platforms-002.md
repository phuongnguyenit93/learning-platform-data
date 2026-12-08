# Data Lake Formation and Data Lake Metadata Management on Alibaba Cloud

> **Chapter:** Data and Analytics Platforms  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud; business data originates in RDS, OSS, ECS, ACK, or SAE and feeds into an analytics platform. This lesson focuses on **Alibaba Cloud Data Lake Formation (DLF)** to organize catalogs, describe data across the data lake, manage metadata lifecycles, coordinate queries across analytics engines, and design secure access permissions.

## 1. The Problem: Terabytes on OSS Without Knowing What Data Is What

An online store uses Spring Boot and Alibaba Cloud RDS for MySQL to record orders. The system pushes events, logs, and analytics data to Object Storage Service (OSS). After one year, the bucket holds a mix of files:

```text
oss://company-data-lake/
  orders/2026/11/29/a001.json
  orders/2026/11/29/a002.json
  export/order_20261129.csv
  events/date=2026-11-29/hour=10/part-01.parquet
  events/date=2026-11-29/hour=11/part-02.parquet
  sandbox/orders-backup-final-v2.csv
  unknown/5f2d8c.bin
```

The analytics team asks: which file holds completed transactions? What columns are in the schema? Is `paid_at` in UTC or Vietnam time? Which datasets may the marketing team read? When a new partition is uploaded, how can Spark query it immediately? If the application changes the type of `order_total`, who detects which analytical tables break?

OSS **stores objects**, but file and bucket names alone do not explain relationships among **datasets, tables, schemas, partitions, owners, formats, quality, and access policies**.

**Alibaba Cloud Data Lake Formation (DLF)** helps solve data lake metadata organization and governance through catalog and data management capabilities provided by the specific product and version. DLF is not "a container holding every physical file": physical data usually resides in OSS or other storage systems; DLF manages **descriptive information** so authorized tools can discover and use it.

### 1.1. What Will You Learn?

1. Distinguish **data lake**, **object storage**, **data catalog/metastore**, **query engine**, **ETL/ELT**, and **data warehouse**.
2. Understand metadata objects such as catalog, database, table, column, partition, location, owner, and properties; avoid confusing metadata with physical files.
3. Design `raw/bronze`, `clean/silver`, and `serving/gold` zones on OSS with naming and ownership standards.
4. Create or register tables in DLF in ways supported by your edition/engine; verify that Spark/SQL engines see the same schema.
5. Manage partition metadata, schema evolution, file formats, snapshots, and updates when data changes.
6. Analyze permissions across **two distinct layers**: DLF/catalog and **OSS/RAM/data engines**, avoiding the misconception that metadata permissions block raw file access.
7. Combine RDS CDC/batch, Spark on EMR, Spring Boot, DataWorks, or suitable tools into a testable pipeline.
8. Monitor metadata freshness, lineage, data quality, performance, security, cost, and incident recovery.

**Scope and Reliability:** Alibaba Cloud DLF capabilities vary by version/edition, Region, management console UI, and integrations with EMR, Spark, DataWorks, MaxCompute, Hologres, or other engines. The SQL examples below belong to **engines that read/write data**, not a claim that the DLF Console itself is a SQL engine. Console field names, metadata APIs, crawlers/discovery, permission governance, lakehouse table formats, and lineage features must be **verified on the actual DLF and engine version in use**. Do not treat illustrative pseudo-schemas as official APIs.

## 2. Placing DLF in the Alibaba Cloud Architecture

| Component | Primary Responsibility | Does Not Automatically Do |
|---|---|---|
| **OSS** | Store objects, Parquet/JSON/CSV files, lifecycle/retention | Understand each file's schema and business relationships |
| **DLF / Data Catalog** | Manage supported metadata: table structures, partitions, data sources, catalog governance | Run SQL queries, fix bad files, guarantee every engine enforces permissions |
| **EMR/Spark/analytics engines** | Read files, execute SQL/jobs, process and compute | Auto-sync DLF metadata without integration configured |
| **RDS** | OLTP transactions, source of truth for orders | Act as a data lake optimized for scanning billions of logs |
| **DataWorks/ETL/CDC** | Orchestrate, sync, process pipelines per product features | Automatically guarantee exactly-once or valid schemas at every step |
| **MaxCompute/Hologres/warehouse** | Analytics/storage/serving services per product | Share a single namespace or DLF permissions without integration |
| **RAM/OSS policy/KMS** | Identity and cloud resource/object access | Classify business data or enforce SQL row-level rules |
| **Quick BI/BI tools** | Visualization and analysis | Automatically produce clean source data |

### 2.1. Metadata Is Not Data

```mermaid
flowchart LR
    App["Spring Boot / RDS / Events"] --> Ingest["CDC / ETL jobs"]
    Ingest --> OSS["OSS data lake\nraw / curated / serving"]
    Catalog["Alibaba Cloud DLF\ncatalog / schema / partition"] -. "Metadata" .-> OSS
    Catalog --> Engine["EMR Spark / integrated\nquery engine"]
    OSS --> Engine
    Engine --> BI["Dashboards / Analytics"]
    Engine --> DS["Machine learning / reports"]
    RAM["RAM / OSS / engine policies"] -. "Access enforcement" .-> OSS
    RAM -. "Engine-specific permissions" .-> Engine
    Ops["Monitoring / audit / quality"] -. "Observe" .-> Ingest
    Ops -. "Observe" .-> Catalog
```

An engine that knows the path to an OSS file may not need DLF to read directly by path. Conversely, a table registered in DLF metadata **is not guaranteed to have existing files** at that location, nor is the engine guaranteed permission to read them.

### 2.2. Why Do We Need a Shared Catalog?

If every Spark job hardcodes a path and defines its own schema:

- Column names and types diverge across teams.
- Path changes break multiple applications.
- No one knows which tables are official versus experimental.
- Auditing access permissions becomes difficult.
- New partitions are not discovered consistently.
- Tracing report origins and schema history becomes complex.

A governed catalog lets you **publish datasets with names, schemas, descriptions, owners, and access rules**. Still, a catalog is only useful when kept synchronized with the real data lifecycle and properly consumed by query tools.

## 3. Foundational Terminology

| Term | Meaning | Example |
|---|---|---|
| **Data lake** | Architecture storing multi-format data, typically on object storage | OSS holding JSON/Parquet |
| **Metastore/Catalog** | Repository of descriptive information for datasets/tables | DLF managing metadata |
| **Namespace/Database** | Logical grouping of tables/objects per catalog mechanism | `commerce_analytics` |
| **Table** | Named dataset with a schema used for querying | `orders_curated` |
| **Schema** | List of columns, types, structure, and related rules | `order_id STRING`, `total DECIMAL` |
| **Partition** | Data division for management and selective querying | `dt=2026-11-29` |
| **Location** | Physical path/identifier of data | Prefix `oss://.../orders/` |
| **Format** | How files/tables are encoded | Parquet, ORC, CSV, JSON, Iceberg when supported |
| **Lineage** | Sources and transformations that produced a dataset/table | RDS `orders` → curated `orders` |
| **Schema evolution** | Changes to schema over time | Adding a `currency` column |
| **Metadata freshness** | How closely metadata reflects current data | Is the new partition registered? |
| **Data quality** | Accuracy, completeness, validity, uniqueness, timeliness | `order_id` is not NULL |
| **Governance** | Ownership, classification, permissions, retention, audit | PII readable only by authorized groups |

**Metadata must share a code-like lifecycle:** review, version, owner, test, deploy, and rollback. Never treat a catalog as an auto-generated list that is always accurate.

## 4. Metadata Layers: Technical, Business, and Operational

A table can carry multiple categories of metadata:

**Technical metadata:** catalog name, database, table, columns, data types, serialization, file format, OSS location, partition columns, and engine table properties.

**Business metadata:** definition of "revenue," owner name, authoritative source, data classification, timezone, grain, refresh level, and rules for excluding canceled orders.

**Operational metadata:** pipeline ID, job run ID, ingestion timestamp, checksum/count, last successful refresh, DQ test status, lineage, retention deadline, SLA, and alerts.

### 4.1. Dataset Description Template for Engineering Teams

```yaml
# ILLUSTRATIVE METADATA CONTRACT, NOT A DLF API SCHEMA.
dataset_id: commerce.orders_curated
owner: data-platform
business_owner: commerce-analytics
purpose: Completed and paid orders for daily reporting
source_of_truth: rds-commerce.orders
storage:
  provider: alibaba-oss
  region: <actual-region>
  location: oss://<approved-bucket>/silver/orders/
  format: parquet
schema:
  - {name: order_id, type: string, nullable: false}
  - {name: tenant_id, type: string, nullable: false}
  - {name: paid_at_utc, type: timestamp, nullable: true}
  - {name: total_amount, type: "decimal(18,2)", nullable: false}
  - {name: currency, type: string, nullable: false}
partitions: [dt]
time_policy: event instants are UTC; dt represents UTC processing date
pii: restricted
expected_refresh: hourly
retention: per-approved-data-policy
quality_checks:
  - order_id_not_null
  - order_id_unique_per_business_key
  - nonnegative_total_for_applicable_status
```

Never put plaintext secrets, AccessKeys, passwords, customer emails, or raw PII into descriptions/tags. Metadata is typically discoverable by multiple teams; metadata itself can leak system details if access is uncontrolled.

### 4.2. Defining a Table Schema Alone Is Insufficient

For instance, `total_amount DECIMAL(18,2)` does not clarify whether it is net of refunds, includes taxes, uses VND or USD, or whether an order can have multiple payments. BI tables must carry **business semantics**; otherwise, the same column can yield two different "revenue" reports even though both SQL queries succeed.

## 5. Understanding Catalog → Database → Table → Partition Objects

A generalized model common in metastore systems:

```text
Catalog (per DLF/engine scope support)
└── Database: commerce_analytics
    ├── Table: orders_raw
    │   └── Partitions: dt=2026-11-29, dt=2026-11-30
    ├── Table: orders_curated
    │   ├── Columns: order_id, tenant_id, paid_at_utc, total_amount, currency
    │   ├── Partitions: dt=...
    │   └── Location: oss://bucket/silver/orders/
    └── Table: daily_revenue
        ├── Columns: dt, currency, revenue
        └── Location: oss://bucket/gold/daily-revenue/
```

**Version note:** not every DLF edition represents hierarchies/catalogs or per-level permissions with identical screen/API names. Subsequent sections use **standard metastore concepts**; mapping into real DLF must follow documentation for your actual engine and connector.

### 5.1. Table Name Differs from Object Prefix

You might have:

```text
Logical table: commerce_analytics.orders_curated
Physical prefix: oss://company-data-lake/silver/orders/
```

Renaming a table/alias in the metastore does not automatically move thousands of objects on OSS. Renaming an OSS prefix without updating the table location can cause queries to return empty results or fail with file-not-found errors.

### 5.2. Catalog Metadata vs. Table Format Metadata

For a simple Parquet table, the catalog stores schema, partitions, and location. For transactional table formats like **Apache Iceberg** when supported by the stack, there are also **table metadata/snapshots/manifests** managing data file lists and versions. Do not confuse DLF-level metadata with all internal Iceberg metadata.

## 6. Designing Storage Zones on OSS

A well-governed data lake separates zones by processing stage and access permissions.

| Zone | Contents | Source | Characteristics |
|---|---|---|---|
| **Raw/Bronze** | Near-original ingested data for audit/replay | RDS CDC, events, logs | Subject to schema drift; restricted readers |
| **Clean/Silver** | Standardized, deduplicated, typed data | ETL/Spark | Validated by quality checks |
| **Serving/Gold** | KPIs/aggregated tables for BI/ML | From Silver | Clear business definitions and SLAs |
| **Quarantine** | Invalid records awaiting triage | Validation/ETL | Restricted access, separate retention |
| **Sandbox** | Experiments with TTL/owner | Analytics teams | Must not be treated as authoritative |

### 6.1. OSS Prefix Example

```text
oss://acme-data-lake/
  raw/
    commerce/orders/
      ingest_dt=2026-11-29/hour=10/part-0001.json.gz
  silver/
    commerce/orders/
      dt=2026-11-29/part-00001.parquet
  gold/
    commerce/daily_revenue/
      dt=2026-11-29/part-00001.parquet
  quarantine/
    commerce/orders/
      ingest_dt=2026-11-29/rejected-0001.json
  _control/
    manifests/
    pipeline-audit/
```

The bucket name is illustrative and carries no default read/write permissions. `oss://` is conceptual syntax; the actual **scheme and OSS filesystem connector** in Spark/EMR depend on version, plugins, and configuration. Do not copy a path assuming every engine interprets it identically.

### 6.2. Permissions by Zone

- Raw typically contains original data/PII and requires stricter limits than Gold.
- Gold intended for PII-free reporting can be granted to broader groups.
- Quarantine may hold failed records rich in sensitive data; do not open it to all analysts.
- OSS buckets and KMS keys should be scoped by service identity/role; never use public-read.
- Lifecycle/retention varies by zone and business constraints.

### 6.3. Object Names Do Not Certify Clean Data

A file located under `silver/` does not prove it passed quality checks. To publish as curated, the pipeline must produce manifests/quality signals, validate schemas, and commit/expose data via a designed protocol. Never move a bad file's prefix to `silver` to pretend it is "clean."

## 7. From RDS and Spring Boot Applications to the Data Lake

A typical flow:

```mermaid
flowchart LR
    App["Spring Boot order-service"] --> RDS[("RDS MySQL\nOLTP")]
    App --> Outbox["Transactional outbox\nwhen events needed"]
    RDS --> CDC["DTS / DataWorks / ETL\nchosen by support"]
    Outbox --> MQ["Durable message bus\nwhen used"]
    MQ --> Ingest["Stream/batch ingestion"]
    CDC --> Raw["OSS Raw\nappend/CDC events"]
    Ingest --> Raw
    Raw --> Transform["EMR Spark / ETL"]
    Transform --> Clean["OSS Silver\nParquet"]
    Clean --> Quality["DQ + publish"]
    Quality --> Catalog["DLF metadata"]
    Catalog --> BI["Approved query engine / BI"]
```

**This is a buildable architecture**, not a guarantee that every DTS/Message Queue/DataWorks connector works directly with every DLF mode. Verify product, Region, data, and permission support.

### 7.1. Snapshots and CDC Can Cause Duplicates

When ingesting from RDS:

- An initial full snapshot contains existing rows.
- Subsequent CDC emits updates/deletes or duplicate events across the handoff window.
- "Append every event to Parquet and COUNT" does not equal current order count.
- You need business keys, LSN/binlog position ordering, schema versions, and dedup/merge logic.
- Store ingestion metadata: source, timestamp, batch ID, and watermark.

### 7.2. Raw Should Retain Enough Detail for Replay

An illustrative CDC record:

```json
{
  "source": "rds-commerce",
  "table": "orders",
  "operation": "UPDATE",
  "primary_key": {"order_id": "o-001"},
  "event_time_utc": "2026-11-29T02:00:00Z",
  "ingested_at_utc": "2026-11-29T02:00:05Z",
  "schema_version": 3,
  "payload": {
    "status": "PAID",
    "total_amount": "125000.00",
    "currency": "VND"
  }
}
```

This is an **illustrative logical schema**, not the actual Alibaba Cloud DTS/CDC event format. If PII is present, apply masking/restricted permissions even in raw storage and ETL logs.

### 7.3. Metadata Catalogs Cannot Recover Lost Events

DLF records that `orders_raw` has an `operation` column and location `raw/orders`, but it does not replace outbox tables, CDC offset checkpoints, or RDS backups. If a pipeline drops a binlog window, editing table metadata cannot reconstruct lost transactions.

## 8. Choosing File and Table Formats for the Data Lake

| Format | Advantages | Considerations |
|---|---|---|
| JSON Lines | Easy event ingestion, flexible schema, easy to inspect | Expensive scans, inconsistent types |
| CSV | Broad compatibility, simple | Escaping/quoting/null/encoding issues, not self-describing |
| Parquet | Columnar, compressed, engine predicate pushdown | Needs schema, file compaction, and partition management |
| ORC | Columnar, fits Hive-ecosystem/compatible engines | Engine-dependent compatibility/analytics |
| Apache Iceberg | Table metadata, snapshots, and mutations per engine features | Needs compatible catalog/connector/versions, maintenance |
| Apache Hudi/Delta Lake | Upserts/transactions per technology | DLF/EMR integration varies by version |

**Do not assume DLF natively supports reading, writing, time travel, and optimizing every format listed above.** Capabilities depend on DLF edition, EMR/Spark, connectors, and engines. For a new data lake, pick formats based on update patterns, latency, concurrency, and tools genuinely supported by your organization.

### 8.1. When Does Parquet Make Sense?

Curated order analytics frequently scan a subset of columns across millions of orders, filtering by date and summing revenue by currency. Parquet reduces bytes read compared to JSON/CSV via columnar storage, compression, and predicate pushdown when supported by the engine.

However, millions of Parquet files a few kilobytes each cause excessive file listing/opening overhead. **The small-file problem** is why batch sizing, compaction, and partitioning must be designed carefully.

## 9. Standardizing the Table Contract Before Registering in DLF

Example `orders_curated` table:

| Column | Logical Type | Nullable? | Description |
|---|---|---|---|
| `order_id` | STRING | No | Opaque order ID; do not use as PII |
| `tenant_id` | STRING | No | Authenticated tenant from source |
| `paid_at_utc` | TIMESTAMP | Yes | Payment instant per UTC contract |
| `total_amount` | DECIMAL(18,2) | No | Monetary amount in currency units, never FLOAT |
| `currency` | STRING | No | Validated currency code |
| `status` | STRING | No | Versioned enum of order status |
| `updated_at_utc` | TIMESTAMP | No | Event/projection update instant |
| `dt` | STRING/DATE per engine | No | UTC date partition per contract |

### 9.1. Why Are Both Schema and Business Definitions Needed?

`total_amount` in a "paid orders" report may differ from gross pre-discount and post-refund totals. Knowing `DECIMAL(18,2)` alone does not tell you whether the currency is VND or USD, whether tax is included, or whether a row represents a transaction or snapshot. The catalog should carry descriptions and owners so readers know the **semantics**.

### 9.2. Do Not Use FLOAT for Money

When moving data from RDS `DECIMAL` into Spark/Parquet, pick appropriate decimal precision and scale. Float/double cannot represent all decimal fractions exactly; revenue sums can drift. Schema evolution must also guard against precision overflow, especially as transaction volumes grow or currencies change.

### 9.3. Time Zone Is Business Metadata

`paid_at_utc` needs a clear contract: absolute UTC instant, precision, and serialization format. `dt` may represent the **UTC processing date**, which differs from the **local market payment date**. If a dashboard needs daily revenue in Vietnam, convert the time range to `Asia/Ho_Chi_Minh` before aggregating. Never assume partition `dt=2026-11-29` automatically equals the customer's local date.

## 10. Workflow to Create a Data Catalog/Database/Table in DLF

**Mandatory preflight:** verify the DLF product edition/Region, operator permissions, VPC/OSS access, integrated engines, metastore capabilities, and catalog APIs. Button names, console fields, and engine binding flows can differ.

### 10.1. Step A — Create and Authorize the Catalog

1. Select the approved Alibaba Cloud account, Region, and workspace/data lake.
2. Activate or access DLF according to your licensed edition.
3. Confirm the default catalog or create a catalog if the product supports that hierarchy.
4. Plan database namespaces, owners, and naming rules.
5. Configure principals/roles with catalog metadata permissions according to the actual DLF model.
6. Separate roles for **platform administrator**, **pipeline writer**, and **analyst reader**.
7. Record audit trails for metadata and IAM/OSS changes.

### 10.2. Step B — Create a Logical Database

Example:

```text
Catalog: approved-default-or-named-catalog
Database: commerce_analytics
Owner: data-platform
Purpose: Analytics for paid orders
Location: oss://approved-bucket/silver/commerce/
```

This is a planning table, **not a JSON request you can send straight to the DLF OpenAPI**. Do not hardcode production buckets in public repositories.

### 10.3. Step C — Register the Table

Confirm at minimum:

- Table name and owner.
- Storage location exists.
- Matching file format and serialization.
- Column names/types/nullability aligned with engine/catalog.
- Partition columns and partition types.
- Description and classification/tags if applicable.
- Data refresh policy and lineage reference.
- Who is allowed to alter schema/location or drop the table.
- Which engines need visibility and which connector provides it.

### 10.4. Step D — Verify with a Query Engine

Successfully registering metadata in DLF **is not enough**. Using an integrated engine:

1. List databases/tables.
2. Describe schema.
3. Read a small partition.
4. Reconcile row counts and samples with the manifest/source.
5. Test an authorized reader.
6. Test an unauthorized reader.
7. Test behavior when objects/files are missing or metadata is stale.

If an engine cannot see the table, investigate **DLF metastore/catalog integration** and engine permissions rather than creating a duplicate table in another metastore just to make a query run.

## 11. Example SQL: Registering an External Parquet Table

The following example uses **Spark SQL/Hive-style syntax** on an engine configured with the appropriate DLF catalog/metastore; **it is not SQL run inside the DLF Console**. Support for `USING PARQUET`, `LOCATION`, `CREATE EXTERNAL TABLE`, and partition discovery depends on the catalog adapter and Spark/Hive version.

```sql
-- LAB SPARK SQL TEMPLATE: adjust for your actual catalog/engine.
CREATE DATABASE IF NOT EXISTS commerce_analytics;

CREATE TABLE IF NOT EXISTS commerce_analytics.orders_curated (
    order_id STRING,
    tenant_id STRING,
    paid_at_utc TIMESTAMP,
    total_amount DECIMAL(18,2),
    currency STRING,
    status STRING,
    updated_at_utc TIMESTAMP,
    dt STRING
)
USING PARQUET
PARTITIONED BY (dt)
LOCATION 'oss://<approved-bucket>/silver/commerce/orders/';
```

**Important note:** different engines handle **partition columns in DDL differently**. In some Spark data source tables, partition columns are declared inside `CREATE TABLE` as shown above; in Hive SerDe external tables, they are separated into `PARTITIONED BY (dt STRING)` with `STORED AS PARQUET`. Do not mix both dialects expecting queries to work across all versions.

### 11.1. Another Hive-Style Example

```sql
-- HIVE-SERDE EXTERNAL TABLE TEMPLATE: verify engine compatibility.
CREATE EXTERNAL TABLE commerce_analytics.orders_hive_lab (
    order_id STRING,
    tenant_id STRING,
    total_amount DECIMAL(18,2),
    currency STRING
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'oss://<approved-bucket>/silver/commerce/orders_hive_lab/';
```

These two table styles may differ in semantics, engines, and metadata format. **Choose one supported registration path** rather than creating parallel objects with duplicate names or paths in production.

### 11.2. Creating a Table Does Not Populate Data

If the OSS prefix is empty, `SELECT COUNT(*)` can return 0. If files exist but partition metadata is unregistered, the engine may fail to read everything. If files are not actually Parquet despite a `.parquet` suffix, queries will fail or return corrupt data.

## 12. Partitions Are Critical Metadata

Suppose you have 3 years of transactions, but a query only needs November 29, 2026:

```sql
SELECT currency, SUM(total_amount) AS revenue
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
  AND status = 'PAID'
GROUP BY currency;
```

If `dt` is a partition column, the engine can perform **partition pruning** and inspect only that day's prefix instead of listing and reading the entire lake.

### 12.1. Partition Layout on OSS

```text
silver/commerce/orders/
  dt=2026-11-28/part-00001.parquet
  dt=2026-11-29/part-00001.parquet
  dt=2026-11-29/part-00002.parquet
  dt=2026-11-30/part-00001.parquet
```

Do not assume a folder named `dt=...` **auto-syncs** to DLF metadata the moment a file is uploaded. Depending on the engine/catalog, you may need explicit partition additions, discovery/refresh, repair commands, or transactional table metadata commits.

### 12.2. Example Partition Inspection

```sql
-- Hive-compatible engine template when supported:
SHOW PARTITIONS commerce_analytics.orders_curated;

-- Supported in some deployments:
MSCK REPAIR TABLE commerce_analytics.orders_curated;
```

**Warning:** `MSCK REPAIR TABLE` is not supported everywhere or behaves differently across table formats/catalogs; it can take a long time and list massive numbers of OSS objects. Do not run it across large production prefixes just to "make partitions appear" without estimating listing API/compute costs and confirming engine behavior.

### 12.3. Over-Granular Partitions Backfire

Partitioning by `user_id` across millions of users creates excessive partitions, heavy metadata overhead, and slow query planning. Consider:

- Day (`dt`) or hour (`hour`) when scan ratio and volume fit.
- Tenant only if tenant count/usage is manageable and the access model demands it, avoiding very high cardinality.
- Common filter columns and data distribution.
- File sizes, partitions per day, and query workload.

Partition cardinality is a combined **storage + metadata + compute** design choice, not merely adding a column in SQL.

## 13. Metadata Freshness: What Syncs and When?

There are at least four freshness axes:

1. **Has the data arrived in OSS?**
2. **Has table/partition metadata been updated?**
3. **Has the engine refreshed/updated its catalog cache/snapshot?**
4. **Has the data passed quality checks and been published to users?**

A job that writes `dt=2026-11-29` successfully but fails to register the partition causes "files exist, yet BI reports zero revenue." A job that updates metadata before uploads finish can expose partial data to readers.

### 13.1. Sample Publish Protocol

```mermaid
flowchart TD
    Extract["Extract CDC/batch"] --> Stage["Write temporary/staging objects"]
    Stage --> Validate["Schema + row counts + DQ checks"]
    Validate --> Pass{"Valid?"}
    Pass -->|No| Quarantine["Quarantine + incident"]
    Pass -->|Yes| Commit["Publish data / table snapshot\naccording to format"]
    Commit --> Register["Update metadata/partition"]
    Register --> Verify["Read via integrated query engine"]
    Verify --> Mark["Publish ready marker / freshness"]
    Mark --> Consumers["BI / downstream"]
```

**OSS object prefixes do not provide atomic rename like traditional filesystems across all connectors.** Do not treat "move staging directory to final" as an atomic transaction if the tool performs copy/delete. For transactional lake table formats, use the engine/catalog's **snapshot commit** mechanism; for plain Parquet, design manifest/publish gating and appropriate read consistency.

### 13.2. Watermarks and Late-Arriving Data

If `dt` is the UTC event date, late-arriving data may backfill an already published day. Pipelines need a **lookback/reprocess policy** and a way to flag partitions requiring updates. Never rely on a simple `last_ingest_date` to assert that all events for a past day are complete.

## 14. Schema Evolution: Adding, Changing Types, and Dropping Columns

A schema changes over time:

```text
Version 1:
  order_id STRING
  total_amount DECIMAL(18,2)
  dt STRING

Version 2:
  order_id STRING
  total_amount DECIMAL(18,2)
  currency STRING          # added
  dt STRING

Version 3:
  order_id STRING
  total_amount DECIMAL(20,4)  # change precision/scale
  currency STRING
  dt STRING
```

Not every engine handles schema merging, column defaults, renames, and type widening the same way. Adding nullable columns is usually safer than changing types or dropping columns depended upon downstream.

### 14.1. Change Matrix

| Change | Risk | Testing |
|---|---|---|
| Add nullable column | Older files may return NULL | Query across both old and new partitions |
| Add NOT NULL column | Older files lack values | Backfill/default/compatibility |
| Change INT → BIGINT | Engine-dependent type promotion | Parquet/JDBC schema reads |
| DECIMAL precision/scale | Rounding/overflow | Aggregations and financial invariants |
| Rename column | Downstream SQL can fail | Contract/consumer inventory |
| Drop column | Data loss or broken queries | Lineage and deprecation window |
| Change partition spec | Old/new layout and pruning | Table format migration |
| Change timezone semantics | Historical reporting errors | Compare instants and local dates |

### 14.2. Safe Evolution Process

1. Draft a proposal with schema diff and business reason.
2. Check table format and engine support.
3. Identify dependent consumers via lineage, logs, and job definitions when available.
4. Use an **expand-contract** strategy: add the new field, update jobs, backfill/read compatibly, and only then drop the old field.
5. Test across multiple partitions, especially files using the old schema.
6. Verify counts/checksums, monetary sums, and null distributions.
7. Version the metadata contract and log approver audits.
8. Prepare a metadata and data rollback plan; rolling back catalog schema alone may not fix physical Parquet files already written.

## 15. Schema-on-Read Does Not Mean Arbitrary Schema

Data lakes are often described as **schema-on-read** because files can be read and interpreted against a schema at query time. However:

- Parquet files embed physical schema; engines also apply logical table schema/column mapping.
- JSON permits arbitrary shapes, yet query engines may turn malformed records into NULL or reject them depending on mode.
- Collation, timezones, DECIMAL, nested structs, and arrays carry engine-dependent semantics.
- Uncontrolled schema drift makes dashboards "run successfully while displaying wrong numbers."

Categorize errors clearly:

```text
Invalid JSON line
Missing required field
Unexpected new field
Type mismatch (number -> string)
Decimal overflow
Timezone without offset
Duplicate business key
Late/duplicate CDC event
Unrecognized enum value
```

Errors must go to quarantine with reason codes and source references; never silently drop records and report data as "complete."

## 16. Query Engines and DLF Metastore Integration

A Spark/EMR application can only see the DLF catalog when **integration is properly configured**. Key questions:

- Which engine/cluster/workspace supports your DLF catalog or metastore version?
- Do the DLF account and Region match your OSS and data engine resources?
- Is the engine service identity allowed to **list/read metadata**?
- Does the engine runtime identity have permission to **read OSS objects** over the right VPC/endpoint?
- Are there catalog caches, TTLs, refreshes, or metadata propagation delays?
- Are the table format/connector and filesystem implementation compatible?
- Do DLF catalog quotas/API rate limits accommodate query concurrency?

### 16.1. Verification Sequence

```sql
-- Run on a SQL engine connected to DLF supporting the appropriate dialect:
SHOW DATABASES;

SHOW TABLES IN commerce_analytics;

DESCRIBE TABLE commerce_analytics.orders_curated;

SELECT COUNT(*)
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

`SHOW`/`DESCRIBE` syntax varies across Spark, Hive, Trino, and Alibaba Cloud SQL engines. What matters is verifying **both catalog view and actual data read** within the same session/identity.

### 16.2. If the Engine Cannot See the Table

Check in order:

1. Are you using the right engine catalog/database?
2. Is DLF integration enabled and version-compatible?
3. Are the identity's metadata access permissions correct?
4. Was the table created in DLF or in an engine-local metastore?
5. Is there a cache/delay needing a supported refresh?
6. If the table appears but querying fails: check OSS permissions, region/connector, file format, location, and partition metadata.

Never escalate to administrator privileges or grant OSS `*` just to make a missing metadata error go away.

## 17. Example: Spark Reading Data with DLF Metadata

Python example for a Spark environment **already configured with DLF metastore and OSS connector**:

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# SparkSession deployed in an approved environment.
spark = SparkSession.builder.appName("orders-revenue-check").getOrCreate()

orders = (
    spark.table("commerce_analytics.orders_curated")
    .where(F.col("dt") == "2026-11-29")
    .where(F.col("status") == "PAID")
)

result = (
    orders.groupBy("currency")
    .agg(F.sum("total_amount").alias("revenue"))
)

result.show(truncate=False)
```

**There is no direct DLF SDK call in this snippet:** `spark.table` simply queries whichever metastore the Spark environment is wired to. If the Spark session is not pointed at DLF, it may report table-not-found or read an identically named table from another metastore. Do not use `show()` to dump sensitive data into production logs.

### 17.1. Java/Spark for Java Engineering Teams

```java
import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

public class OrdersRevenueJob {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
                .appName("orders-revenue-check")
                .getOrCreate();
        try {
            Dataset<Row> orders = spark.table(
                    "commerce_analytics.orders_curated");

            Dataset<Row> paid = orders
                    .filter(col("dt").equalTo("2026-11-29"))
                    .filter(col("status").equalTo("PAID"));

            Dataset<Row> revenue = paid
                    .groupBy(col("currency"))
                    .agg(sum(col("total_amount")).alias("revenue"));

            revenue.show(false);
        } finally {
            spark.stop();
        }
    }
}
```

This Java snippet is the **core job**; compiling and running it requires compatible build dependencies, Spark runtime, driver/executor credentials, classpath, and DLF/OSS configuration supplied by the platform team. In production, avoid printing PII rows via `show()` into logs; write outputs to a properly permissioned serving table or sink.

### 17.2. Do Not Process Billion-Row Scans Inside a Spring Boot Request Thread

A Spring Boot REST controller should never launch a Spark job scanning the entire lake and block an HTTP request for minutes. Use orchestration/batch/async jobs, materialize aggregates into a serving layer, return a job ID or ready report, and enforce access control. Spring Boot works well as an **API managing jobs and serving aggregated results**, not as a replacement for a distributed analytics compute engine.

## 18. Metadata Governance and Multi-Layer Authorization

A major risk is assuming "blocking table read permission in DLF" automatically blocks reading raw bytes on OSS. In reality, you must distinguish:

```mermaid
flowchart TB
    Analyst["Analyst / BI identity"] --> Engine["Approved query engine"]
    Engine --> DLF["DLF metadata/catalog"]
    Engine --> OSS["OSS object storage"]
    IAM["RAM / OSS policy / KMS"] -. "AuthZ/AuthN" .-> OSS
    Gov["DLF/engine authorization\nwhen supported"] -. "Catalog/table permission" .-> Engine
    Admin["Platform admin"] --> Gov
    Threat["Principal with raw OSS access"] -. "May bypass engine/table policy" .-> OSS
```

### 18.1. Control Layers That Must Work Together

| Layer | Security Question | Control |
|---|---|---|
| RAM | Which principal may call DLF/OSS/engine APIs? | RAM roles/policies |
| DLF catalog | Who may view/edit metadata, catalogs, or tables? | Feature-supported DLF permissions/governance |
| SQL engine | Who may SELECT/WRITE/DDL? Are masking/row filters applied? | Engine-specific access controls |
| OSS | Who may GET/LIST/PUT/DELETE object prefixes? | Bucket policies/RAM/KMS/VPC |
| Data processing | Which job may read raw PII and write Silver? | Job identities and secrets |
| Application | Which tenant may view which tenant's data? | Spring Security/service authorization |
| Audit | Who accessed or changed metadata? | Service-appropriate audit logs |

**Rule:** hiding `orders_curated` from an analyst does not guarantee they cannot read `oss://.../silver/orders/` via SDK if RAM/OSS still grants access. Block **direct raw file access** or architect reads exclusively through engines enforcing authorization.

### 18.2. Example Roles

- **Data platform admin:** manages catalogs, pipelines, permissions, and governance; never uses the root account for daily operations.
- **ETL writer:** reads approved raw prefixes, writes Silver, creates/updates partition metadata within owned scope.
- **Analyst reader:** only SELECTs approved Gold tables; no direct raw OSS read if policy forbids it.
- **Data steward:** manages descriptions, classifications, and data quality definitions within granted scope.
- **Auditor:** inspects policies, audits, and data status as permitted; cannot delete logs.
- **Spring Boot runtime:** reads only needed serving results/metadata, never granted DLF admin or wildcard OSS bucket access.

Exact permissions depend on the IAM/DLF/engine mechanisms of your edition; role names here represent an organizational model.

## 19. PII, Retention, Encryption, and Data Classification

Order data may contain emails, phone numbers, addresses, buyer names, and purchase histories. Registering a table in DLF does not mean the data is safe for every analyst.

### 19.1. Column Classification

| Column | Illustrative Classification | Action |
|---|---|---|
| `order_id` | Internal | Can expose as opaque ID |
| `tenant_id` | Internal/restricted | Enforce tenant boundary |
| `buyer_email` | PII | Mask/hash or exclude from serving |
| `delivery_address` | Sensitive PII | Restrict to necessary operational roles |
| `total_amount` | Business confidential | Restrict outside approved groups |
| `currency` | Low sensitivity | Allowed in aggregates |
| `paid_at_utc` | Internal | Caution when combined with personal identifiers |
| `dt` | Low sensitivity | Usable for partitioning/filtering |

### 19.2. Security Controls

- Supported OSS server-side encryption (SSE/KMS) with key rotation and access governance.
- TLS for data in transit across apps, ETL, query engines, and services.
- RAM roles/temporary credentials; never embed AccessKeys in Spark configs or public notebooks.
- OSS bucket policies, private VPC endpoints, and restricted direct access.
- Query-engine masking/row filters **only when genuinely supported by the engine**, verified with negative tests.
- BI outputs aggregated/masked, free of arbitrary raw PII.
- Lifecycle/retention and erasure requests applied across **objects, snapshots, partitions, backups, and derived tables**, not just metadata entries.
- Assess data residency when replicating across Regions or granting cross-account access.

### 19.3. Deleting Metadata Does Not Delete Data

`DROP TABLE` or deleting a metadata entry may **leave OSS objects intact**; conversely, deleting an OSS prefix leaves a table entry pointing at missing data. Semantics depend on external vs. managed table formats and engines. Before deleting, verify backups, dependencies, legal holds, KMS keys, lifecycle/snapshots, and actual permissions. Never run `DROP TABLE` in production merely to tidy up a catalog.

## 20. Lineage: Source → Transformation → Target Table

Example:

```text
RDS commerce.orders
  → DTS/CDC extraction
  → OSS raw/commerce/orders
  → EMR Spark normalize/deduplicate
  → OSS silver/commerce/orders
  → DLF table commerce_analytics.orders_curated
  → SQL daily revenue aggregation
  → Gold daily_revenue
  → Quick BI dashboard
```

Useful lineage includes:

- Source datasets/tables/event streams.
- Job/pipeline versions and execution IDs.
- Input/output partitions and timestamps.
- Transformation business logic.
- Schema contract version.
- Owner and approval history.
- Quality and publication status.

**Do not assume DLF automatically collects lineage for every Spark SQL job, DataWorks job, and BI dashboard.** Automatic lineage, interoperability, and column-level granularity depend on integrations. Where missing, record lineage in pipeline manifests, data contracts, and organization-approved governance tooling.

### 20.1. Why Lineage Is Needed Before Schema Changes

When changing `total_amount` to `decimal(20,4)`, you must know which tables, reports, and ML models depend on that column. Without lineage, teams often discover breakages only after BI reports wrong figures. Lineage paired with consumer contract tests catches impact before deployment.

## 21. Data Quality and Metadata Quality

**Valid metadata types do not guarantee valid business data.** Check at two levels:

### 21.1. Metadata Checks

- Table exists in the right catalog/DB.
- Schema matches the approved data contract.
- OSS location points to the right environment's bucket/prefix.
- New partitions are published/discovered properly.
- Owner, classification, retention, and lineage have valid values.
- No orphaned metadata objects remain after cleanup.
- No overly broad grants outside policy.

### 21.2. Data Checks

- `order_id`/`tenant_id` are non-NULL.
- Duplicate business keys are resolved.
- Amount/currency conform to contract without overflow.
- CDC deletes/updates are handled consistently.
- Counts reconcile against RDS per defined snapshot/watermark.
- Late-record rate stays under the SLO threshold.
- No cross-tenant data leakage in aggregates.
- Reporting aligns accurately with UTC/local business timezones.

### 21.3. Example DQ Query

```sql
SELECT
  COUNT(*) AS row_count,
  COUNT_IF(order_id IS NULL) AS null_order_ids
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

`COUNT_IF` is not available in all SQL engines/dialects. A more portable expression is:

```sql
SELECT
  COUNT(*) AS row_count,
  SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END)
    AS null_order_ids
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

Similarly, a row-count mismatch does not prove data loss if the two sides use **different snapshot, late-arrival, or deleted-row definitions**. DQ baselines must establish semantics first.

## 22. Stale Metadata, Orphan Files, and Common Incidents

| Symptom | Possible Cause | Check |
|---|---|---|
| Table does not appear | Wrong catalog/metastore, missing permission | Engine integration, DLF scope |
| Table appears but returns 0 rows | Empty location or unregistered partition | OSS objects, partitions |
| New partition unqueryable | Catalog freshness/registration | Publish job, refresh/discovery |
| Query `file not found` | Files deleted/moved with stale metadata | Object listing, location |
| Type mismatch | Incompatible schema evolution | Physical Parquet schema, catalog schema |
| Revenue doubled | CDC snapshot + events double-counted | Dedup keys, watermarks |
| Query very slow | Small files, too many partitions, broad scan | File sizes, pruning, EXPLAIN |
| Analyst denied | DLF/engine or OSS permission | Principal/role at every layer |
| Analyst reads raw unauthorized | Overly broad OSS direct grants | Bucket/RAM policies |
| Data persists after delete | Orphan files/snapshots/backups | Retention, table format cleanup |
| Missing lineage | Unsupported/unconfigured integration | Job manifests, connectors |
| BI shows stale numbers | Serving layer unrefreshed | Gold job version, watermark |
| Spark reads wrong columns | Schema/catalog/format drift | DDL, Parquet metadata, schema tests |
| Cost spikes | OSS requests + compute + logs | Query scans, small files, retention |

### 22.1. Orphan Objects and Orphan Metadata

- **Orphan data files:** OSS objects that exist on storage but no longer belong to any current table/snapshot.
- **Orphan metadata:** catalog tables/partitions whose underlying data prefix was deleted or invalidated.

Cleaning orphan files saves cost but is risky for transactional table snapshots, time travel, and active readers. Only delete using **official table format retention/vacuum/expire-snapshot mechanisms** after analyzing dependencies and business retention.

## 23. Performance: Partition Pruning and the Small-File Problem

Suppose a lake holds 365 days of data at 10 GB/day (~3.65 TB). Querying a single day should read roughly that day's partition rather than scanning everything. Still, this gain depends on the engine recognizing partitions and pruning accurately.

```sql
-- Query capable of leveraging partition pruning
SELECT status, COUNT(*)
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
GROUP BY status;
```

Avoid wrapping partition columns in unnecessary expressions in filters:

```sql
-- May inhibit partition pruning depending on engine:
WHERE substr(dt, 1, 7) = '2026-11'
```

Query partition ranges directly matching your chosen datatype and convention.

### 23.1. File Compaction

A day containing 100,000 Parquet files of 20 KB each causes excessive file-open/listing requests and task scheduling overhead. Compaction merges them into larger files **sized to actual throughput and engine optimums** to improve performance.

However, compaction must account for:

- Concurrent readers using older files.
- Atomic publishing/snapshot commits if supported by the table format.
- Managing old objects and snapshot retention.
- OSS PUT/LIST/GET quotas/costs and compute usage.
- Metadata/file manifest updates.
- Reconciliation if a compaction job crashes.

Do not aim for "one giant file" for every dataset; parallel execution and partition pruning still need an appropriate file count.

### 23.2. Cost-Based Optimization

Some engines leverage column statistics, file statistics, and metadata to optimize queries. DLF does not automatically guarantee every engine sees fresh statistics or supports identical optimizations. If a query plan is poor, inspect **EXPLAIN**, partition stats, file layouts, and engine catalog caches before buying more compute.

## 24. Metadata Lifecycle: Create, Update, Deprecate, Delete

A clear governance workflow:

```mermaid
flowchart LR
    Propose["Dataset proposal"] --> Approve["Owner/security review"]
    Approve --> Create["Register metadata"]
    Create --> Validate["Validate schema + access"]
    Validate --> Publish["Publish data contract"]
    Publish --> Monitor["Monitor freshness/quality"]
    Monitor --> Change["Schema/partition update"]
    Change --> Validate
    Monitor --> Deprecate["Deprecate + notify consumers"]
    Deprecate --> Retain["Retention / archival"]
    Retain --> Delete["Controlled delete\nmetadata + data when authorized"]
```

### 24.1. Recommended Rules

- Every table has an **owner** and schema change approvers.
- Name datasets after business concepts, not creators.
- Table descriptions record grain, timezone, data quality, and classification.
- Metadata updates must not get ahead of physical data publishing state.
- Enforce a deprecation notice period before dropping columns or changing locations.
- Metadata/ACL changes require audit trails and rollback references.
- Never delete physical data simply because a table was renamed.

## 25. Reliability, Backup, and Disaster Recovery for Data Lakes

Do not back up OSS data while forgetting the catalog, nor export only the catalog while forgetting data objects.

### 25.1. Components Requiring Recovery

| Component | Copy/Recoverability | Verification |
|---|---|---|
| OSS objects | Policy-based versioning/backup/replication | Restore a prefix and verify hashes |
| Table definitions | IaC/manifests/metadata exports where supported | Re-register table in a new lab |
| Partition entries | Reconstruct/discover or export metadata | Query a historical date |
| Lake table snapshots | Format-specific backup/retention | Read a valid snapshot after restore |
| Pipeline code | Git/artifact registry and CI definitions | Rerun job from checkpoint |
| Job state/watermarks | Durable state/checkpoints | Verify no double counting on resume |
| IAM/permissions | Versioned policies and audits | Positive/negative authorization tests |
| KMS keys | Key lifecycle/availability | Decrypt objects after restore |
| BI/serving layer | Dashboard/query definitions | Outputs match expected totals |

### 25.2. RPO/RTO Must Be Defined per Dataset

- Raw CDC: how far back can you replay from source and how long are offsets retained?
- Silver: can it be rebuilt from Raw, and how many hours does that take?
- Gold: can it be recomputed from Silver, and how much dashboard delay is acceptable?
- Catalog: if the metadata service is briefly unavailable, do engines cache metadata or fail?
- DR Region: are data, metadata, IAM, encryption, engines, and DNS sufficiently synchronized?

**A data lake with OSS cross-region replication is not automatically ready in Region B** if catalogs, permissions/KMS, or engines are absent or incompatible. DR design covers both the control plane and the data plane.

## 26. Monitoring, Auditing, and Troubleshooting

### 26.1. Signals to Measure

| Group | Metric/Event | Question |
|---|---|---|
| Ingestion | Rows/files/bytes per batch, lag | Is data arriving on time? |
| Catalog | Table changes, metadata API errors, partition count | Is metadata current? |
| Query | Success/error, duration, bytes scanned | Can users query successfully? |
| Data quality | Null/duplicate/schema rejects | Is the data trustworthy? |
| Security | Failed access, unexpected grants, OSS public flags | Are there unauthorized access attempts? |
| Infrastructure | OSS operations, EMR compute/engine health | Are I/O or compute bottlenecked? |
| Lineage | Missing job/version/owner | Can report numbers be traced to sources? |
| Cost | OSS storage/requests, ETL compute, catalog/API fees if applicable | Are we within budget? |
| DR | Backup age, restore tests, watermark gaps | Can we recover? |

Telemetry can come from Alibaba Cloud CloudMonitor, SLS, ActionTrail, job logs, DataWorks/EMR monitoring, and billing data depending on product features. **Do not assume ActionTrail logs every DLF SQL statement or every object read unless you have verified service and audit configuration.**

### 26.2. Runbook: Table Has Metadata but Queries Fail

1. Identify account, Region, DLF catalog, database, table, engine, and user principal.
2. Record release, pipeline, job run, and UTC timestamp.
3. Inspect table schema, location, and partition metadata.
4. Check whether OSS objects exist and match the expected format.
5. Check both metadata permissions and OSS permissions (do not assume they share the same role).
6. Check the engine's OSS connector, VPC endpoint, and KMS decrypt rights.
7. Query a small partition using EXPLAIN/logs where appropriate.
8. Evaluate schema evolution and file compatibility.
9. Restore catalog entries or data from backups/manifests if needed.
10. Document root cause, dashboard impact, and corrective actions.

### 26.3. Runbook: Dashboard Missing a Day of Data

1. Verify whether the ingestion pipeline completed through the business watermark.
2. Check raw files for that date.
3. Check Silver/Gold publication and DQ gates.
4. Check partition registration and catalog freshness.
5. Check query filter timezones and date semantics.
6. Check late-arriving events and reprocessing policies.
7. Reprocess or register metadata through approved procedures.
8. Verify metrics/totals before announcing the issue is resolved.

Never "quick-fix" by creating a duplicate table just to display numbers if it fragments the catalog and breaks lineage.

## 27. Metadata Management and Data Lake Costs

Data lake costs go beyond OSS gigabytes stored.

```text
Total analytical platform cost (conceptual) =
    OSS stored bytes + requests + transfers + lifecycle
  + ETL/CDC ingestion and job compute
  + EMR/Spark/SQL analytical compute and scan
  + DLF/catalog API/metadata charges if applicable
  + monitoring/log storage and query costs
  + cross-Zone/Region replication and egress
  + security/KMS and governance tooling
  + backup, DR, test environments
```

**Do not assume DLF is free or carries identical fees across all editions.** Check current pricing tables, quotas, feature matrices, and your Region.

### 27.1. Four Often-Forgotten Cost Drivers

1. **Listing/file-open overhead:** too many small files or partitions.
2. **ETL reruns:** late data or schema drift triggering repeated backfills.
3. **Duplicate copies:** raw, silver, gold, staging, backups, and orphan files.
4. **Cross-Region data access:** analytics engine and OSS in different Regions, causing latency, transfer fees, and compliance exposure.

### 27.2. Reducing Cost Without Breaking Governance

- Use columnar formats and appropriate compression.
- Partition along common filters, avoiding excessive cardinality.
- Schedule controlled compaction and keep snapshots per retention policy.
- Monitor full-table scans and query bytes scanned.
- Configure OSS lifecycle policies for raw, staging, quarantine, and backups per policy without deleting audit-required data.
- Use serverless/batch compute where appropriate after measuring CPU time and throughput.
- Limit repeated catalog discovery/crawling/listing if it consumes API calls/quotas.
- Clean up orphaned tables/sandboxes **only after** verifying physical data and deletion authorization.

## 28. Lab 1: Creating a Metadata Catalog for Parquet Data

**Prerequisites:** an Alibaba Cloud lab account, authorized DLF edition/Region, a private test OSS bucket, and a query engine (e.g., EMR Spark) integrated with DLF per official docs. Never run in production or use real customer data.

### 28.1. Sample Dataset

Generate synthetic, PII-free records:

```json
{"order_id":"o-001","tenant_id":"tenant-demo","paid_at_utc":"2026-11-29T02:00:00Z","total_amount":"125000.00","currency":"VND","status":"PAID"}
{"order_id":"o-002","tenant_id":"tenant-demo","paid_at_utc":"2026-11-29T03:00:00Z","total_amount":"250000.00","currency":"VND","status":"PAID"}
```

This is **JSON Lines**, not a single JSON array document; converting to Parquet requires Spark/ETL/an appropriate engine. Never rename `.jsonl` to `.parquet` expecting engines to read it.

### 28.2. Writing Parquet in a Spark Lab Environment

PySpark example—run only when Spark has OSS write permissions via a configured connector:

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

spark = SparkSession.builder.appName("lake-metadata-lab").getOrCreate()

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("tenant_id", T.StringType(), False),
    T.StructField("paid_at_utc", T.StringType(), True),
    T.StructField("total_amount", T.StringType(), False),
    T.StructField("currency", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
])

data = [
    ("o-001", "tenant-demo", "2026-11-29T02:00:00Z",
     "125000.00", "VND", "PAID"),
    ("o-002", "tenant-demo", "2026-11-29T03:00:00Z",
     "250000.00", "VND", "PAID"),
]

df = spark.createDataFrame(data, schema)
df = (
    df.withColumn("total_amount", F.col("total_amount").cast("decimal(18,2)"))
      .withColumn("paid_at_utc", F.to_timestamp("paid_at_utc"))
      .withColumn("dt", F.lit("2026-11-29"))
)

# Placeholder: replace with an approved lab OSS prefix.
target = "oss://<approved-bucket>/silver/commerce/orders_lab/"
df.write.mode("append").partitionBy("dt").parquet(target)
```

**Technical notes:** `F.to_timestamp` parsing, Spark session timezone, and the OSS connector depend on configuration. Before adopting UTC in production, explicitly configure and verify Spark session timezone and run round-trip tests. `append` can duplicate records on rerun; this lab demonstrates writes, **not an exactly-once pipeline**. Production requires run IDs, manifests, and idempotent publish/snapshot commits.

### 28.3. DLF Registration and Verification

1. Create/register the `commerce_analytics` database via a DLF/engine-supported method.
2. Register the external `orders_lab` table pointing to the lab OSS prefix.
3. Confirm schema, `dt` partition, Parquet format, and owner.
4. Verify the engine can run `DESCRIBE` and `SELECT`.
5. Test querying `WHERE dt='2026-11-29'`.
6. Record bucket/prefix, catalog, engine version, and query count.
7. Use a second unauthorized identity to verify access denial.
8. Clean up lab data and tables upon completion per procedure.

**Expected takeaway:** learners should articulate that **table metadata and physical files are two separate entities**; if either is missing, queries can fail.

## 29. Lab 2: New Partitions, Schema Drift, and Metadata Freshness

### 29.1. Scenario

- Day one already has `dt=2026-11-29`.
- The pipeline writes `dt=2026-11-30`.
- A new schema version adds a nullable `discount_amount` column.
- The engine queries using the older table metadata.

### 29.2. Test Steps

1. Write a new partition to the lab OSS path using synthetic data.
2. Before updating metadata, query the new date.
3. Observe: the engine may not see the partition yet or behave differently depending on table format.
4. Register/refresh the partition using a **DLF/engine-supported mechanism**.
5. Re-query and record metadata refresh lag.
6. Add the nullable column via a versioned schema process.
7. Read both old and new partitions, checking that the new column returns valid `NULL`/defaults.
8. Run DQ checks: non-null order IDs, accurate totals.
9. Observe lineage/consumer impact and metadata audit logs.
10. Document a rollback plan in case the new schema breaks downstream consumers.

### 29.3. Results Matrix

| Test | Expected Outcome |
|---|---|
| File uploaded, metadata unsynced | Understand why partitions or columns may appear missing |
| Partition refreshed/registered | Queries see new data per engine semantics |
| New nullable column | Older files remain readable when engine supports evolution |
| Incompatible column type change | Caught by pre-production tests |
| Valid file at wrong location | Query fails or returns empty; diagnosable |
| Quality check fails | Data blocked from publishing as curated |
| Unauthorized analyst | Denied per real engine/OSS policies |
| Metadata update audit | Evidence capturing who/when/what |
| Cleanup | No accidental deletion of source/production objects |

## 30. Lab 3: Non-Bypassable DLF/Engine and OSS Authorization

**Goal:** demonstrate authorization separation between catalog and storage.

### 30.1. Two Principals

- `etl-writer-lab`: allowed to write to the lab OSS prefix and manage team-owned table metadata.
- `analyst-reader-lab`: allowed to SELECT the `daily_revenue_lab` aggregate table via an approved engine; **has no direct read access to raw OSS** per policy.

### 30.2. Positive/Negative Tests

1. Writer registers lab table metadata successfully.
2. Reader queries the Gold table per granted permissions successfully.
3. Reader attempts to query the raw PII table and is denied.
4. Reader attempts direct OSS GET on the raw prefix and is denied.
5. Writer attempts to alter an unowned catalog/DB and is denied.
6. Never grant wildcard RAM permissions to "work around" test errors.
7. Audit events verify principal/action/resource per service capabilities.
8. Manage secrets/credentials properly, keeping access tokens out of notebook outputs.
9. Re-run negative tests after every DLF/OSS/RAM policy change.

**Limitation:** if your current edition of DLF/engine does not support an expected permission or masking layer, document the gap and implement guardrails using approved engine/OSS architecture. Never claim DLF enforces all permissions merely because a metadata operation succeeded.

## 31. Lab 4: Recovering Metadata After Table Loss

**Perform only on test resources**—never drop production tables.

1. Save the table contract manifest, location, and partition details beforehand.
2. Register the lab table and query a partition successfully.
3. In an isolated environment, simulate metadata loss using an approved method without deleting OSS data.
4. Verify Parquet files still reside on OSS.
5. Restore table metadata via manifest/IaC or DLF-supported import/registration.
6. Register/refresh partitions per engine.
7. Re-query counts/sums and compare against the baseline.
8. Verify ACLs and OSS permissions were not inadvertently altered.
9. Record recovery elapsed time, scope, and audit logs.
10. Clean up test resources as approved.

**Significance:** an OSS backup alone cannot restore a catalog definition without a contract/metadata export; conversely, a catalog table definition is useless if the underlying objects were deleted.

## 32. Data System Acceptance Matrix

| Criterion | Required Evidence |
|---|---|
| Data arrived | OSS object counts/sizes, ingestion manifest |
| Metadata current | DLF table/schema/partitions readable |
| Queries accurate | Engine query results and reconciled totals |
| Schema stable | Schema versions, compatibility tests |
| Data quality | Passing DQ tests and quarantine reports |
| Ownership | Technical/business owners, documentation |
| Metadata permissions | Catalog/table access scoped by role |
| Storage permissions | OSS GET/LIST/PUT negative tests |
| PII protected | Masked serving data, no public raw buckets |
| Metadata freshness | Watermarks and partition update timestamps |
| Lineage | Sources, job versions, sinks, downstream |
| Recoverability | Tested restore of metadata + data |
| Performance | Partition pruning, file size metrics |
| Cost | OSS storage/requests + compute + catalog if applicable |
| Audit | Change logs for schemas, permissions, and publishes |
| Cleanup | Lab objects deleted cleanly without touching production |

## 33. Production Checklist

- [ ] Verified exact Alibaba Cloud DLF edition/Region, engine integrations, and support limits.
- [ ] Every dataset has an owner, business meaning, classification, freshness SLA, and retention.
- [ ] OSS raw/silver/gold/quarantine zones have clear prefixes and policies.
- [ ] No secrets, AccessKeys, or raw PII placed in catalog properties.
- [ ] Table schemas, physical Parquet schemas, and app data contracts are compatible.
- [ ] Rules defined for nullability, decimals, timezones, enums, normalization, and primary keys.
- [ ] Partition strategy sized by filter patterns and cardinality without over-partitioning.
- [ ] Publish jobs expose data only after schema/quality verification.
- [ ] Partition metadata is updated/refreshed cleanly per engine timing.
- [ ] CDC snapshots/updates/deletes/dedup/watermarks handled systematically.
- [ ] Schema changes go through diffs, owner approvals, consumer tests, and rollback plans.
- [ ] Iceberg/Hudi/Delta used only after verifying all engine/catalog support.
- [ ] Metadata objects and physical OSS files have independent yet coordinated lifecycles.
- [ ] RAM/DLF/query engine/OSS/KMS permissions verified with positive and negative tests.
- [ ] Analysts blocked from direct raw OSS reads outside approved scopes.
- [ ] Alerts active for DQ metrics, metadata freshness, orphan objects, and lag.
- [ ] Lineage documented from RDS/events through Raw/Silver/Gold to dashboards.
- [ ] Compaction, retention, and snapshot cleanup do not disrupt active readers.
- [ ] Compute/scan sizing and billing estimated across OSS/EMR/ETL/catalog/logs.
- [ ] Backup/restore tested for data objects, metadata, policies, and pipeline state.
- [ ] Runbooks ready for missing tables, stale partitions, schema mismatches, and denied queries.
- [ ] Test accounts and synthetic data deleted on schedule after labs.

## 34. Review Questions

1. How does DLF differ from OSS? Why should they not be treated as one service?
2. Does a table appearing in a catalog guarantee that OSS files already exist?
3. Why can a Spark job read files by path even before registering a DLF table?
4. How do catalog, database, table, and partition differ?
5. How does technical metadata differ from business and operational metadata?
6. Why is `DECIMAL(18,2)` alone insufficient to define "revenue"?
7. What are the responsibilities of Raw/Bronze, Clean/Silver, and Serving/Gold?
8. Why does naming a file "curated" not prove the data has been cleaned?
9. How can RDS CDC snapshots and updates generate duplicate rows?
10. Why are outboxes or checkpoints needed for critical business events?
11. What advantage does `WHERE dt='2026-11-29'` provide?
12. When does partitioning by tenant create metadata problems?
13. Why might a query engine fail to see a newly uploaded `dt=2026-11-30` partition?
14. How does metadata freshness differ from data freshness?
15. How do the risks of adding a nullable column differ from changing DECIMAL scale during schema evolution?
16. Why do plain Parquet and Iceberg use different commit and cleanup mechanisms?
17. Is DLF a SQL engine by default?
18. Why might `spark.table` succeed in cluster A yet fail to see the table in cluster B?
19. Do Data Catalog permissions automatically block direct OSS SDK GET requests?
20. How does an ETL writer's RAM role differ from an analyst reader's role?
21. Why does deleting table metadata not equal deleting user data?
22. How does lineage help before renaming a column?
23. Why must DQ tests examine unique business keys and watermarks?
24. How does the small-file problem drive up costs or latency?
25. What must be recovered if both OSS data and the DLF catalog are lost?
26. Why is OSS replication to Region B insufficient on its own for analytics DR?
27. How do catalog, listing, compute, and object storage costs interact?
28. When a query engine reports "permission denied," which layers should you investigate?
29. Why can a Vietnam daily report not rely solely on a UTC date partition?
30. What constitutes proof that a dataset is ready to publish to BI?

## 35. Capstone Project: Metadata Management for an E-Commerce Platform

**Context:** Spring Boot `order-service` runs on ACK/SAE with transaction data in RDS MySQL and invoice objects in OSS. Analytics needs revenue dashboards for Vietnam and several international markets. The pipeline must handle CDC, late events, data quality, catalog governance, and access control.

**Deliverables:**

1. Design OSS raw/silver/gold with prefixes, formats, partition strategies, and retention.
2. Diagram the RDS/DTS or CDC → Raw → EMR Spark → Silver/Gold → DLF catalog → query/BI flow.
3. Define metadata contracts for `orders_curated` and `daily_revenue`: columns/types, timezone, owner, business semantics, classification.
4. Design the partition strategy: clarify whether `dt` is UTC event date or UTC ingestion date and its impact on late-arriving data and BI queries.
5. Document how tables and partitions are registered/updated in DLF per integrated engine.
6. Write SQL checking revenue, nulls/duplicates, row counts, and partition pruning.
7. Propose schema evolution steps to add `discount_amount` and change decimal types.
8. Model RAM/OSS/DLF/engine permissions for ETL writers, BI readers, and auditors.
9. Create at least one test **denying direct OSS reads** for an unauthorized analyst.
10. Design lineage, ownership, and quality gates prior to publication.
11. Estimate object counts, listing/compute costs, storage growth, compaction, and backups.
12. Write runbooks for when today's partition fails to appear or DLF schema diverges from Parquet.
13. Design DR: recovering metadata, objects, IAM/KMS, and pipelines in another Region.
14. Explain why aggregated datasets cannot replace the RDS transactional source of truth.

**Acceptance Criteria:** schema/ownership manifests exist, tables and partitions are queryable through an integrated engine, data quality is trustworthy, multi-layer authorization is **proven with allow/deny tests**, lifecycle/lineage/freshness/restore plans exist, and cost impacts are calculated.

## 36. Official References for Production Deployment

To avoid discrepancies across editions, verify documentation **for your exact timeframe and Region** before production rollout:

- **Alibaba Cloud Data Lake Formation:** product overview, Data Catalog/metadata support, permission/governance features, versions, quotas, and pricing.
- **Alibaba Cloud DLF metadata/catalog management:** database/table/partition operations, metadata import/discovery where available, engine integrations, and API references.
- **Alibaba Cloud EMR/Spark:** DLF metastore/catalog connectors, OSS filesystem, Spark SQL dialect, and supported table formats.
- **Alibaba Cloud OSS:** buckets/prefixes, access policies, lifecycle, encryption, replication, consistency, and OSS request costs.
- **Alibaba Cloud DataWorks/DTS:** data integration, CDC, orchestration, source/sink mappings, and monitoring.
- **Alibaba Cloud RAM/KMS/ActionTrail/CloudMonitor/SLS:** identity, encryption, auditing, alarms, and operational logs.
- **Apache Spark SQL:** data source tables, schema evolution, partitions, and query optimization.
- **Apache Hive Metastore:** external table definitions, SerDe, partition registration, and metadata semantics.
- **Apache Iceberg/Hudi/Delta Lake:** table format metadata, snapshots, schema evolution, compaction, and deletion if supported by the stack.
- **Spring Boot/RDS/JDBC:** source-of-truth transactions, UTC timestamps, decimal precision, outbox, idempotency, and data contracts.

**Final Principle:** **OSS stores bytes; DLF/catalogs describe datasets and metadata permissions per supported features; query engines read and process data; and pipelines plus application teams own correctness, freshness, security, and data lifecycles.** A trustworthy data lake is not merely a pile of files—it has owned metadata, verifiable schemas, up-to-date partitions, clear lineage, unbypassable access controls, recoverability, and explainable costs.
