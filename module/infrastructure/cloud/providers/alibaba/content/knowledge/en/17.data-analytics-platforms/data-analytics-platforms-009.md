# Partitioning, File Formats, and Big Data Query Optimization

A sales analytics warehouse stores **8 TiB of orders and clickstream data** on Alibaba Cloud. Every morning, leadership only needs regional revenue for the **last seven days**, yet the job scans years of data, runs for dozens of minutes, and burns compute. On another system, data is already partitioned by day and stored as **Parquet**, yet each day contains hundreds of thousands of kilobyte-sized files, forcing Spark/MaxCompute to spend ages listing objects, opening files, and scheduling tiny tasks. Both cases illustrate one truth: **having partitions** and **picking a columnar format** are not enough to guarantee fast queries.

Three core levers drive big-data performance:

1. **Partitioning:** organizing data into slices that queries can **skip completely**.
2. **File/storage formats:** structuring files so engines **read only needed columns, blocks, and row groups** using compression, statistics, and predicate pushdown.
3. **Query/physical layout optimization:** tuning SQL, JOINs, distribution, sorting, file sizing, compaction, caching, concurrency, and statistics to **minimize I/O, shuffles, and tail latency** within budget.

This lesson belongs to the **Data and Analytics Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module teaches building and operating Alibaba Cloud applications from accounts, RAM/VPC, and ECS/OSS/RDS to containers, serverless, and event/data integration, emphasizing secure, scalable, monitored, and cost-controlled architectures. The running example is the pipeline **RDS/MySQL + OSS event logs → DataWorks/EMR Spark → OSS data lake / MaxCompute warehouse → BI dashboards**, using `fact_orders` and `fact_events`.

> **Scope (29/11/2026):** covers **MaxCompute**, **E-MapReduce (EMR)**, **Object Storage Service (OSS)**, **Data Lake Formation (DLF 2.0)**, and formats **Parquet/ORC/Iceberg/Paimon**. Syntax and guarantees vary by engine, version, edition, region, and table type. Never equate OSS data files with MaxCompute internal storage, and never apply MaxCompute-specific limits to Spark/OSS generally. Buckets, projects, datasets, prices, and benchmarks are illustrative; run table creation/modification commands **strictly in approved lab environments**, never in production.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain partition pruning, column pruning, predicate pushdown, row-group/stripe skipping, and bytes scanned.
2. Compare daily/hourly/monthly, regional/tenant, and multi-level partitioning across workloads.
3. Evaluate cardinality, partition skew, small partitions, metadata pressure, and **MaxCompute 2026** limits.
4. Distinguish **CSV/JSON/Avro, Parquet, ORC**, and **Iceberg/Paimon** table formats.
5. Choose **Snappy, ZSTD, or GZIP** compression based on CPU, scan bytes, compatibility, and real configuration.
6. Recognize the **small-file problem**, oversized files, compaction, and snapshot/manifest metadata tuning.
7. Design **MaxCompute partitioned tables** and **OSS Hive-style layouts** without mixing SQL dialects.
8. Use `EXPLAIN`, Logview/engine UIs, and statistics to verify pruning, join plans, and shuffles/skew.
9. Optimize JOINs, GROUP BYs, filter pushdown, projections, table statistics, and data skew.
10. Calculate **scan reduction, file counts, job latency, and TCO** while preserving security, governance, and data correctness.
11. Complete labs using synthetic datasets with documented before/after baselines without altering production resources.

## 2. Alibaba Cloud Ecosystem Overview

~~~mermaid
flowchart LR
  SRC["RDS / OSS logs / MQ"] --> ING["DataWorks / DTS / Flink / EMR ETL"]
  ING --> RAW["OSS: Bronze raw CSV/JSON/Avro"]
  RAW --> CLEAN["EMR Spark / Flink transform"]
  CLEAN --> LAKE["OSS: Silver Parquet/ORC + Iceberg/Paimon"]
  CLEAN --> WH["MaxCompute: Internal partitioned tables"]
  LAKE --> DLF["DLF: Catalog, policies, metadata"]
  DLF --> EMR["EMR Spark SQL / engines"]
  DLF --> MC["MaxCompute external tables (when supported)"]
  WH --> BI["BI / Ad-hoc / Reports"]
  EMR --> BI
  MC --> BI
  LAKE --> MON["OSS + DLF maintenance metrics"]
  WH --> MON
  EMR --> MON
~~~

### 2.1. Storage Layer vs. Compute Layer

| Component | Primary Role | Optimization Touchpoints |
|---|---|---|
| **OSS** | Object storage holding raw/curated files and snapshots | Prefix layouts, file/object counts, API requests, lifecycles |
| **MaxCompute internal tables** | Distributed warehouse with managed SQL/optimizer/storage | Partition pruning, column pruning, SQL rewrites, statistics, quotas |
| **MaxCompute external tables** | Metadata mapping OSS/external files | Format + schema + partition paths, OSS scan overhead |
| **EMR Spark/Hive/Trino** | Compute querying OSS/OSS-HDFS and lake formats | Pushdown, shuffles, broadcast joins, executors, compaction |
| **DLF 2.0** | Catalog, lakehouse format governance, lake optimization | Iceberg/Paimon catalogs, compaction, snapshot expiry, permissions |
| **DataWorks** | Orchestration, quality checks, lineage, pipeline dev | Date parameters, schedules, partition readiness, SLAs |
| **Hologres/SelectDB** | Serving/ad-hoc analytics and low-latency workloads | Indexes, distribution, partition pruning, real-time materialization |

**There is no single SQL syntax across all services.** MaxCompute SQL, Hive SQL, Spark SQL, Iceberg SQL, and Hologres PostgreSQL-compatible SQL differ in DDL, types, partition transforms, optimizer hints, and maintenance commands. Examples here always state the **target engine**.

### 2.2. MaxCompute Internals vs. Data Lakes on OSS

**MaxCompute internal tables** store and organize data internally under MaxCompute management. Users operate via SQL tables/partitions—**never manage raw Parquet files on OSS directly** for internal tables merely because they are partitioned.

**OSS external tables** let MaxCompute read CSV, Parquet, ORC, JSON, or Avro when formats, SerDes, schemas, regions, and permissions match. External table docs updated October 2026 note a **2 GB max external file limit** under documented integration modes, require the **OSS bucket and MaxCompute project in the same Region**, and use OSS **internal endpoints**/RAM roles. That 2 GB limit is **not a general Parquet or OSS limit across other engines**.

**Iceberg/Paimon** are **table formats** carrying metadata, snapshots, manifests, logs, and compaction alongside data files. Never equate "a directory full of Parquet files" with "an Iceberg table": without metadata and commit protocols, you lack snapshot isolation and schema evolution.

## 3. Distinguishing Three Types of Data Skipping

~~~mermaid
flowchart TD
  Q["SELECT amount WHERE ds='20261129' AND amount>100"]
  Q --> P["Partition pruning: only ds=20261129"]
  P --> COL["Column pruning: only amount and needed columns"]
  COL --> RG["Row-group/stripe/page skipping: via statistics"]
  RG --> SCAN["Read remaining blocks; decompress and filter"]
  SCAN --> AGG["Aggregate / output"]
~~~

| Term | Unit Skipped | Condition |
|---|---|---|
| **Partition pruning** | Partitions or partition directories | Predicate narrows partition key values/ranges |
| **Column pruning / projection** | Unused columns | SQL selects only required columns on columnar format/engine |
| **Predicate pushdown** | Pushes filters down to source/reader | Supported expressions, optimizer, and connector |
| **Row-group/stripe skipping** | Data blocks/row groups/stripes failing predicate bounds | Min/max statistics, bloom filters/indexes, compatible sort layout |
| **Table-format manifest/index pruning** | Irrelevant manifests/data files | Iceberg/Paimon metadata and partition transforms |
| **Runtime/dynamic pruning** | Partitions/rows pruned mid-JOIN | Supported optimizer feature and runtime filters |

**Pruning partitions alone does not reduce bytes read inside a partition.** If one day holds 200 GiB, querying one customer still scans many files unless **sorting/clustering, indexes, or statistics** skip blocks inside files. Conversely, a table not partitioned by customer can still answer customer lookups fast with good clustering/indexes.

## 4. Partitioning: Design Around Query Paths, Not Every Column

### 4.1. Hive-Style Layout on OSS

A daily/regional revenue lake might look like:

~~~text
oss://commerce-lake-curated/orders/
  ds=20261127/region=VN/part-00001.parquet
  ds=20261127/region=SG/part-00001.parquet
  ds=20261128/region=VN/part-00001.parquet
  ds=20261128/region=SG/part-00001.parquet
  ds=20261129/region=VN/part-00001.parquet
  ds=20261129/region=SG/part-00001.parquet
~~~

This is an **illustrative path layout**, not a real bucket. Partition values live in prefix names while data files keep their own schema. A catalog (DLF/Hive Metastore) or external table mapping tells the optimizer which prefixes map to `ds` and `region`. Naming directories alone without registering/syncing metadata **does not guarantee engines prune partitions**.

**Pros:** single-day queries read a tiny file subset and lifecycle expiration is simple. **Cons:** 100,000 tenant IDs × 365 days as separate partitions produces **36.5 million** partitions, crippling metadata, listing, and task scheduling.

### 4.2. Picking the Right Granularity

| Grain | When Suitable | Risk |
|---|---|---|
| **Year** | Infrequently queried archives | Single-day queries still scan massive data |
| **Month** | Monthly reports; modest monthly volume | Daily dashboards over-scan |
| **Day** | Daily/weekly reports, daily CDC batches | Too many tiny files at low daily volume |
| **Hour** | Massive log/IoT ingestion, near-real-time reports | 24× partition count per day, metadata overhead |
| **Minute** | Only extreme-scale specialized streams | Partition explosion, tiny files |
| **Region + Day** | Reads almost always filter both region and day | Multiplies partition count; regional skew |
| **Tenant + Day** | Very few balanced tenants requiring isolation | Hot/long-tail tenants, millions of partitions |

**Heuristic:** choose partition keys appearing routinely in `WHERE` filters with **coarse enough granularity that every partition holds meaningful volume**. Never partition by ultra-high-cardinality `order_id` or `user_id` just for point lookups—use Hologres, RDS, Tablestore, or serving indexes instead of billions of partitions.

### 4.3. Event Time vs. Ingestion Time

Distinguish two timestamps:

- **Event time:** when the transaction/click actually happened (can arrive late).
- **Ingestion time:** when data entered the lake/warehouse.

Partitioning `ds` by event time aligns cleanly with business reporting, yet requires **backfilling/reprocessing older partitions** when late data arrives. Partitioning by ingestion time simplifies append-only pipelines, yet monthly order queries must map back to event time and scan multiple ingestion partitions.

**Practical rule:** store **`event_timestamp_utc`**, **`ingest_timestamp_utc`**, and **`business_date`** (business timezone) and document what `ds` means. Never use worker-local `CURRENT_DATE` to assign dates across multi-timezone logs.

### 4.4. Partition Skew and Cardinality

If `region=VN` generates 90% of revenue and `region=SG` generates 2%, partitioning by region splits data unevenly. Size partition grain by real distributions, not distinct counts alone. Across 5,000 merchants, long-tail merchants may hold under 100 rows/partition, making metadata larger than the data.

### 4.5. MaxCompute 2026 Limits (Internal Partitioned Tables Only)

Per **MaxCompute Overview of partitioned tables**, updated March 26, 2026:

| MaxCompute Limit / Guidance | Published Value |
|---|---:|
| Partition levels per table | **Max 6** |
| Partitions per table | **Max 60,000** |
| Partitions scanned per query | **Max 10,000** |
| Rows per partition | **Recommended at least 10,000** (soft guidance) |
| Partition key types | Varies by V1/V2; **`STRING`** minimizes ambiguity |
| Direct `DATE`/`TIMESTAMP` partition key | **Unsupported** on standard partition definitions; auto-partitioning uses time transforms |

These limits apply specifically to **MaxCompute**, not OSS, Spark, Hologres, or Iceberg globally. MaxCompute V2 allows certain integer-like partition column types yet **stores them internally as STRING** per published semantics; implicit casts can break pruning or mis-order comparisons. For clarity, standardize on `ds STRING` formatted consistently as `yyyyMMdd` or `yyyy-MM-dd`.

**Limit math:** `ds` (365 days) × `region` (100 regions) = **36,500 partitions**—below 60,000, yet hefty. Adding a 5-value `channel` column expands combinations to **182,500 partitions**, breaching the limit if all combinations populate. Count **actual populated partitions**, not just partition levels.

## 5. MaxCompute SQL: When Does Partition Pruning Work?

### 5.1. Creating an Illustrative Table in a Lab Project

~~~sql
-- MaxCompute SQL: Run ONLY in an authorized LAB project.
-- Partitioned by ds and region; avoids partitioning by order_id.
CREATE TABLE IF NOT EXISTS fact_orders_lab
(
  order_id       BIGINT,
  customer_id    BIGINT,
  amount         DECIMAL(18,2),
  status         STRING,
  event_time_utc DATETIME
)
PARTITIONED BY
(
  ds     STRING,
  region STRING
);
~~~

This DDL **creates resources**; when studying without a lab project, read only. On real tables, evaluate ingestion, retention, and schema evolution—never casually run `DROP PARTITION` or `INSERT OVERWRITE`.

### 5.2. Filtering Directly on Partition Columns

~~~sql
-- MaxCompute SQL: read-only example using LAB table names.
EXPLAIN
SELECT region, SUM(amount) AS revenue
FROM fact_orders_lab
WHERE ds BETWEEN '20261123' AND '20261129'
  AND region IN ('VN','SG')
  AND status = 'PAID'
GROUP BY region;
~~~

In `EXPLAIN`/Logview, verify **Data source / partition predicates and partitions read**. Across 365 days × 20 regions (7,300 partitions), querying 7 days × 2 regions should touch at most **14 partitions**, never all 7,300.

### 5.3. Anti-Patterns That Break Pruning

~~~sql
-- BAD: wraps partition column in a function; optimizer may fail to infer range.
SELECT order_id
FROM fact_orders_lab
WHERE SUBSTR(ds,1,6) = '202611';

-- BETTER: filter directly against normalized yyyyMMdd ds strings.
SELECT order_id
FROM fact_orders_lab
WHERE ds BETWEEN '20261101' AND '20261130';

-- BAD: implicit numeric conversion can break pruning or semantics.
SELECT order_id
FROM fact_orders_lab
WHERE ds = 20261129;

-- BETTER: match STRING datatype.
SELECT order_id
FROM fact_orders_lab
WHERE ds = '20261129';
~~~

**Do not claim every built-in function always breaks pruning**: 2026 MaxCompute supports certain deterministic UDFs and dynamic pruning; always **verify with `EXPLAIN`** instead of guessing. In `JOIN ON` clauses, outer joins may prune one side while failing to prune the other; `Evaluate partition pruning effectiveness` details `LEFT`/`RIGHT`/`FULL OUTER JOIN` behavior.

### 5.4. Watch Filters Inside JOINs

~~~sql
-- MaxCompute: filter both inputs explicitly before joining.
WITH orders_7d AS (
  SELECT order_id, customer_id, amount
  FROM fact_orders_lab
  WHERE ds BETWEEN '20261123' AND '20261129'
),
customers_vn AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
)
SELECT c.segment, SUM(o.amount)
FROM orders_7d o
JOIN customers_vn c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

Query engines frequently **inline** CTEs rather than materializing them; writing a CTE does not guarantee scan reduction by itself. What matters is pushing predicates down to sources/partitions. Beware with **`LEFT JOIN`**: moving a right-table filter from `ON` to `WHERE` silently **converts `LEFT JOIN` into `INNER JOIN`**—keep row counts semantically identical when rewriting.

### 5.5. Dynamic Partition Pruning

In Spark and MaxCompute, **dynamic partition pruning (DPP)** uses keys filtered from a small dimension to skip fact partitions at runtime. Support and effectiveness vary across engines, versions, and plans. With subqueries, nondeterministic UDFs, or complex expressions, compare physical plans and actual input splits before and after.

**MaxCompute full-scan safeguard:** `odps.sql.allow.fullscan` controls full-table scans per docs, yet never toggle project-wide settings casually without accounting for legitimate full-scan ETLs. In labs, rely on **query filters + `EXPLAIN` + read-only permissions** rather than tweaking project flags.

## 6. Spark SQL and OSS Lakes: Path Pruning

In Spark on **EMR** with a properly configured OSS connector, Hive-style directories let Spark read only target days:

~~~python
# PySpark on EMR LAB: illustrative path; DO NOT run without permissions/budget.
# Endpoint, connector, credentials, and OSS region must be configured properly.
base = "oss://commerce-lake-curated/orders"
df = spark.read.parquet(base)

one_week = (
    df.where("ds >= '20261123' AND ds <= '20261129'")
      .where("region IN ('VN', 'SG')")
      .select("order_id", "region", "amount")
)
one_week.explain(mode="formatted")
~~~

**Verify in the physical plan:** PartitionFilters, PushedFilters, and ReadSchema listing only needed columns. If Spark fails to detect partition keys due to non-Hive paths or missing metadata, it still lists/scans excessive prefixes. For Iceberg/Paimon, always read **via the catalog table API** rather than targeting raw data file paths directly and bypassing snapshots/metadata.

### 6.1. When Partition Keys Sit in Paths Yet Predicates Miss Them

Reading `oss://.../ds=20261129/region=VN` directly instead of the parent path omits `ds` and `region` from the DataFrame schema unless `basePath` is specified. Check DataFrame schemas, partition filters, and Spark-version-appropriate path settings.

### 6.2. CSV/JSON Inputs and Schema Inference

JSON/CSV streams often suffer schema drift and tiny files. Calling `spark.read.json(...)` without a schema can trigger **reading part or all of the files just to infer types**, creating massive overhead. Production ETL should **enforce explicit schemas, validate/quarantine bad rows**, and convert to curated Parquet/ORC only after quality passes.

## 7. Row-Oriented vs. Columnar Formats: Why Parquet/ORC Are Favored

### 7.1. Row Layout vs. Column Layout

~~~mermaid
flowchart TB
  IN["3 rows: id, region, amount, comment"]
  IN --> ROW["Row-oriented: each row stores all fields together"]
  IN --> COL["Columnar: id[] / region[] / amount[] / comment[]"]
  ROW --> R["Convenient for reading a full single row"]
  COL --> Q["SELECT SUM(amount) WHERE region='VN'"]
  Q --> OUT["Fewer columns + tighter compressed blocks"]
~~~

| Format | Category | Advantages | Limitations / Notes |
|---|---|---|---|
| **CSV/TSV** | Text rows | Easy exchange, human-readable, broad support | No native types, quoting/escaping pitfalls, heavy text scans |
| **JSON/JSONL** | Text rows/objects | Nested fields, flexible event logging | Bloated size, CPU-heavy parsing, schema drift |
| **Avro** | Row-oriented binary with schema | Streaming/exchange, schema evolution | Analytical queries reading few columns over-read |
| **Parquet** | Columnar, row groups/pages | Column projection, encoding, compression, min/max stats | Poor fit for single-row in-place updates |
| **ORC** | Columnar, stripes/indexes | Hive-oriented workloads, compression, predicate pushdown | Cross-engine compatibility must be tested |
| **Iceberg** | **Table format** governing files + snapshots | Schema/partition evolution, atomic commits, snapshot reads | Metadata/manifest upkeep, catalog support |
| **Paimon** | **Table format** for streaming/upserts | Streaming changelogs, primary-key tables, compaction | Bucket/merge/compaction tuning, engine compatibility |

**Parquet/ORC are file formats**, whereas **Iceberg/Paimon** manage table state atop Parquet/ORC/Avro files. Never frame "Parquet vs. Iceberg?" as mutually exclusive peers: you choose **an Iceberg table backed by Parquet data files**.

### 7.2. Column Pruning Reduces Bytes Read

In a **40-column** Parquet file, a query referencing only `region`, `amount`, and `ds` skips the remaining 37 columns, drastically cutting bytes scanned compared to `SELECT *`. Savings are not strictly `3/40` because column widths, compression ratios, footers, indexes, and partition metadata vary.

### 7.3. Row Groups/Stripes and Statistics

Parquet groups data into **row groups** containing column chunks and page metadata; ORC uses **stripes** with indexes/stats. When files are **sorted/clustered by `amount` or `customer_id`**, row-group min/max bounds let readers skip irrelevant blocks for selective predicates.

~~~text
Parquet file (illustrative)
  Footer + row group metadata
  Row group 1: customer_id [1..1000], amount [...]
  Row group 2: customer_id [1001..2000], amount [...]
  Row group 3: customer_id [2001..3000], amount [...]

WHERE customer_id BETWEEN 1001 AND 1300
  -> if stats are reliable & predicate pushes down:
     skip groups 1 and 3; read only group 2.
~~~

Min/max skipping barely helps if every row group spans the entire domain of `customer_id`s. **Sorting/clustering enables data skipping** at the cost of shuffle/sort compute during writes. Bloom filters and dictionaries can improve pruning in supporting readers; check format/engine/version matrices.

### 7.4. Compression Codecs: Speed vs. Size

| Codec | Typical Speed/Ratio | Guidance |
|---|---|---|
| **Snappy** | Fast encode/decode, moderate ratio | Interactive scans, common Spark/Parquet default |
| **ZSTD** | Better compression on many datasets, tunable CPU | Storage/scan-constrained workloads; benchmark decode CPU |
| **GZIP** | Tight compression; splittability depends on container/engine | Raw logs, interchange; rarely optimal for distributed scans |
| **ZLIB** | Common in ORC configs | Pick when engine supports and CPU allows |
| **Uncompressed** | Zero decode CPU, huge storage/network | Debugging/testing; rarely optimal for production TCO |

**Never compare compressed file sizes alone.** Optimize total **compress/decompress CPU + network/storage I/O + scan time + money**. ZSTD Parquet shrinks disk size yet can run slower than Snappy if queries become CPU-bound on decompression.

### 7.5. File Formats Alone Do Not Prune Partitions

An **unpartitioned** Parquet directory must still open/inspect row-group footers across files. Partitioned CSV still skips unrelated days despite slower text parsing inside matched partitions. **Partition pruning** and **columnar pruning** work as complementary layers.

## 8. OSS External Tables in MaxCompute: Same Region, Permissions, and Formats

**MaxCompute OSS external table** docs updated October 29, 2026 cover **CSV/TSV, Parquet, ORC, JSON, and Avro**, noting Parquet support for **ZSTD, SNAPPY, and GZIP** in documented integrations. The OSS bucket and MaxCompute project must sit in the **same Region**, using OSS internal endpoints and scoped RAM roles.

### 8.1. External Parquet DDL Example (Lab Environment)

~~~sql
-- MaxCompute SQL. Run DDL ONLY in an authorized LAB.
-- Format/location must follow docs and configured RAM roles.
CREATE EXTERNAL TABLE IF NOT EXISTS ext_orders_parquet_lab
(
  order_id BIGINT,
  amount   DECIMAL(18,2),
  status   STRING
)
PARTITIONED BY (ds STRING, region STRING)
STORED AS PARQUET
LOCATION 'oss://oss-ap-southeast-1-internal.aliyuncs.com/commerce-lake-lab/orders/';
~~~

**Bucket and endpoint names here are unverified placeholders** illustrating syntax, not guaranteed resources in your account. Production external tables configure **RAM roles/STS** scoped to exact prefixes per current docs—never embed **AccessKey IDs/Secrets** in `LOCATION` strings as legacy samples did.

**External tables store mapping metadata only.** Dropping an external table **does not delete OSS data files** per documentation. Conversely, deleting OSS objects breaks queries against the still-present metadata.

### 8.2. External vs. Internal: When to Import into MaxCompute

| Option | Benefits | Costs / Risks |
|---|---|---|
| Query OSS in place via external table | Zero data duplication, shared data lake | Read/list requests, connector overhead, slower than internal on some workloads |
| Import into MaxCompute internal table | Leverages internal storage/optimizer for recurring SQL | Dual storage costs, ETL/refresh pipelines, lifecycle |
| DLF Iceberg/Paimon managed lake | Snapshots/metadata/open-table interoperability | Compaction/snapshot/manifest upkeep, support matrix |
| Hologres/SelectDB serving layer | Low-latency repeated queries via indexes/projections | Data sync, serving storage, and compute fees |

If one dashboard scans a 50 GiB dataset **20 times daily**, importing into an internal warehouse/mart typically cuts latency vs. re-reading external OSS—verify by measuring. If data is queried once a quarter, **compute in place** beats duplicating and maintaining a second copy.

## 9. The Small-File Problem: Too Many Tiny Files Slow Down Queries

### 9.1. Where Do Small Files Come From?

- Micro-batch ingestion writing files every minute per partition.
- Kafka/Flink sinks flushing files at short checkpoint intervals.
- Spark writing with too many output tasks/partitions.
- Over-granular `ds × region × tenant` combinations with only a few rows each.
- Frequent CDC upserts generating fragmented files/metadata.
- Every job run writing fresh files without compaction.

**Illustrative math:** storing 1 TiB of Parquet across **1,048,576 × ~1 MiB files** instead of **4,096 × ~256 MiB files** keeps byte volume identical while exploding object listings, file opens, footer reads, metadata parsing, task scheduling, and API request counts.

### 9.2. Calculating Target File Counts

\[
N_{\mathrm{files}}\approx \left\lceil \frac{S_{\mathrm{partition}}}{F_{\mathrm{target}}}\right\rceil
\]

For a 100 GiB partition targeting 256 MiB per file:

\[
N\approx \frac{100\times1024}{256}=400\ \text{files}
\]

**256 MiB is a benchmarking starting point, not a universal Alibaba Cloud rule.** Spark/Parquet/OSS workloads often target **128–512 MiB/file** depending on engine and concurrency; a tiny <128 MiB table may belong in 1 file. **OSS Tables (Iceberg)** in 2026 default auto-compaction targets to **512 MB** per OSS Tables docs—do not assume that default applies to every Spark or MaxCompute internal table.

### 9.3. Oversized Files Also Hurt

A single giant file can:

- Starve parallelism if engines cannot split it effectively.
- Create straggler tasks under data skew.
- Hit **MaxCompute's per-file external table limit**.
- Increase write retry penalties on failures.
- Imbalance task distribution across partitions/row groups.

Balance **file size against partition size, row-group/stripe size, and engine split granularity**. Never merge everything into one monolithic file.

### 9.4. Target File Size vs. Row-Group Size

- **Target file size:** size of one compacted OSS object/data file.
- **Row-group/stripe size:** internal block unit inside Parquet/ORC governing parallelism and statistics.
- **Spark shuffle partitions:** logical shuffle tasks—does not automatically equal final output file count across all write layouts.
- **Iceberg/Paimon buckets:** table-format data distribution units impacting writers and compaction.

Tuning one knob alone fails if **data skew** or overly fine partitioning persists.

## 10. Compaction, Sorting, Z-Order, and Table Format Maintenance

### 10.1. Compaction Is More Than Concatenating Bytes

Compaction **reads small data files → rewrites larger files → commits a new metadata snapshot**. For Iceberg/Paimon, always use **transactional maintenance APIs**. Downloading files manually, deleting OSS objects, and re-uploading under the same prefix **corrupts snapshots, manifests, CDC, and active readers**.

~~~mermaid
flowchart LR
  BEFORE["1 partition: 2000 files × 1 MiB"] --> COMPACT["Maintenance job: rewrite + commit"]
  COMPACT --> AFTER["Example: 8 files × 250 MiB"]
  AFTER --> PRUNE["Fewer file opens/tasks, faster reads possible"]
  COMPACT --> SNAP["Snapshot/manifest history"]
  SNAP --> CLEAN["Expire snapshots / orphan cleanup (per retention)"]
~~~

**Compaction consumes I/O, compute, PUT/DELETE requests, and induces write amplification.** Trigger it based on **file count/size thresholds, cost estimates, engine support, backup/retention, and concurrency checks**. For Paimon on DLF, July 2026 docs describe **adaptive compaction**, snapshot expiration, partition lifecycles, and orphan file cleanup—configure retention carefully around streaming readers and time travel.

### 10.2. Iceberg, Paimon, and Keeping Maintenance Commands Distinct

| Table Format | Governance | Operational Concerns |
|---|---|---|
| **Iceberg** | Snapshots, manifests, partition specs, schema evolution, file rewrites | Protect snapshots/branches, concurrent readers, and orphan cleanup |
| **Paimon** | Changelogs, primary-key buckets, compaction, snapshots | Bucket sizing, compaction backlog, snapshot retention |
| **Hive external Parquet** | Directory/partition metadata maintained by operator/engine | No native snapshot transactions from Parquet files alone |
| **MaxCompute internal** | Managed internal storage layout | Never manually compact OSS objects like external lake tables |

**OSS Tables Iceberg** supports auto-compaction with **binpack/sort/Z-order** strategies; never assume DLF Paimon shares Iceberg's `rewrite_data_files` procedures verbatim. Match your exact table format, version, API, and catalog.

### 10.3. Sorting / Clustering / Z-Order

- **Sort by `customer_id`:** tightens row-group min/max ranges for point/range lookups, adding write-time shuffle/sort cost.
- **Cluster data:** groups related rows to cut file scans for common predicates.
- **Z-order:** interleaves multi-dimensional sorting where supported to improve multi-column skipping, depending on distributions and filters.
- **Bucket/hash distribution:** mitigates skew and supports co-located joins when planners match; distinct from directory partitioning.

Never apply Z-order across an entire lake blindly. Full-month dashboards without customer/region filters pay write-sort costs for negligible pruning gains.

## 11. Spark Write Tuning: What Controls Output File Count?

When writing a DataFrame, output file counts depend on Spark task/output partition counts, distinct partition keys, partitioners, format writers, and `maxRecordsPerFile`. There is no law saying "100 DataFrame partitions = 100 output files" if every task writes across multiple partition paths or handles tiny data.

### 11.1. Spark Partitioning Example on EMR

~~~python
# PySpark on EMR LAB; never run against production buckets.
# Assumes spark, cleaned_df, OSS connector, and IAM permissions exist.
# Enforce schema/quality validation prior to writing in pipelines.
from pyspark.sql import functions as F

curated = (
    cleaned_df
    .select("order_id", "amount", "status", "event_time_utc", "ds", "region")
    .filter(F.col("ds").between("20261123", "20261129"))
    .filter(F.col("region").isin("VN", "SG"))
)

# Repartition distributes by partition keys, though skew can still occur.
# 24 is a benchmark starting point, not a universal optimum.
balanced = curated.repartition(24, "ds", "region")

# Write only to a fresh, authorized LAB path.
# errorifexists prevents overwriting existing data.
(
    balanced.write
    .mode("errorifexists")
    .option("compression", "snappy")
    .partitionBy("ds", "region")
    .parquet("oss://commerce-lake-lab/output/orders/")
)
~~~

**Critical warning:** `repartition(24, "ds", "region")` hashes by **the `(ds, region)` pair**, so a **hot day/region routes entirely to one task**, creating oversized files and stragglers. Production writes often add salting/random distribution within partitions, inspect output histograms, and avoid `coalesce(1)` (which bottlenecks everything onto one executor).

### 11.2. `maxRecordsPerFile` Is Not Size in MiB

Spark limits **records per file**, yet record widths and compression ratios vary widely—1 million fat JSON payloads differ vastly from 1 million 3-column integer rows. To keep files around **128–512 MiB** where appropriate:

- Measure compressed **bytes per row** for each dataset.
- Monitor post-write file size histograms.
- Benchmark task and shuffle partition counts.
- Run snapshot-safe compaction where supported by the table format.
- Recognize partitions holding only 10 KiB: **no tuning can pack 10 KiB into a 256 MiB file** without coarsening grain or batching across periods.

### 11.3. Adaptive Query Execution (AQE)

Spark AQE dynamically coalesces small shuffle partitions, handles skew joins, and switches join strategies using runtime stats in supported versions. It does not magically optimize all output file counts or eliminate small files completely. Inspect **AQE settings, final physical plans, and Spark UI**; AQE-enabled jobs can still emit thousands of files via partition fan-out.

## 12. SQL Rewrites: Filter Early, Project Needed Columns, Reduce Shuffles

### 12.1. Avoid `SELECT *`

~~~sql
-- BAD: reads entire wide payload in the fact table.
SELECT *
FROM fact_events_lab
WHERE ds = '20261129';

-- BETTER: project only reporting columns.
SELECT event_type, COUNT(*) AS total
FROM fact_events_lab
WHERE ds = '20261129'
  AND region = 'VN'
GROUP BY event_type;
~~~

**Column pruning** shines on MaxCompute internal storage and Parquet/ORC readers. On large raw JSON strings, parsers still scan full records to extract fields, making conversion to curated columnar formats high-leverage.

### 12.2. Filter Before JOIN and Pre-Aggregate When Valid

~~~sql
-- Reporting query: paid orders for the day joined with active customers.
WITH paid_orders AS (
  SELECT customer_id, amount
  FROM fact_orders_lab
  WHERE ds = '20261129'
    AND region = 'VN'
    AND status = 'PAID'
),
active_customers AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
    AND is_active = TRUE
)
SELECT c.segment,
       SUM(o.amount) AS revenue
FROM paid_orders o
JOIN active_customers c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

This SQL illustrates optimization structure for engines supporting booleans and these schemas; adjust literals to your engine/MaxCompute type system. Verify in `EXPLAIN`: only target partitions scanned, minimal columns projected, and low row counts entering the `JOIN`.

**Pre-aggregation** shrinks shuffle bytes when business rules permit. However, aggregating orders by customer before joining a dimension containing **1:n rows per customer** still multiplies `SUM`! Never let an "optimization" corrupt revenue.

### 12.3. Functions/Casts on Partition Filters

Given `ds STRING` formatted as `yyyyMMdd`:

~~~sql
-- Likely inhibits effective partition pruning by the optimizer:
SELECT SUM(amount)
FROM fact_orders_lab
WHERE TO_DATE(ds, 'yyyymmdd') >= DATE '2026-11-23';

-- Prefer direct predicates on normalized ds values:
SELECT SUM(amount)
FROM fact_orders_lab
WHERE ds >= '20261123' AND ds <= '20261129';
~~~

The `TO_DATE`/`DATE` snippet illustrates the pruning pitfall rather than portable syntax across every MaxCompute/EMR release. **The core rule:** keep partition predicates simple and deterministic, and verify with `EXPLAIN`.

### 12.4. JOIN Strategies and Broadcasts

In Spark SQL:

- **Broadcast hash join** avoids shuffling the large fact table when dimensions are small.
- **Sort-merge join** suits two large tables or dimensions exceeding broadcast memory.
- Dynamic filters/bloom filters prune rows entering joins in supporting engines.
- Too few shuffle partitions overload tasks; too many inflate scheduler overhead.

**Never force broadcast hints on multi-tens-of-GiB dimensions** without verifying memory budgets, or executors OOM. Avoid assuming one hardcoded broadcast threshold fits all EMR/Spark versions.

### 12.5. GROUP BY, DISTINCT, and Window Functions

- `COUNT(DISTINCT user_id)` across billions of rows triggers massive shuffles; consider daily/regional pre-aggregates or approximate distinct **only if business accepts bounded error**.
- Global `ORDER BY` forces a single-partition/global sort, spiking shuffle and latency.
- `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY event_time)` skews badly if one customer generates millions of events.
- Missing `JOIN` predicates trigger Cartesian products and huge bills.

**Performance tuning must never silently alter business metrics.** Switching exact `COUNT DISTINCT` to an approximation requires publishing **error bounds/algorithms and stakeholder approval**.

## 13. Skew: Data Distribution Matters as Much as File Format

### 13.1. Example of a Hot Key

A `GROUP BY merchant_id` report spans 500 million events; Merchant A generates 45% of rows while 10,000 other merchants split 55%. Across 200 Spark tasks, Merchant A stalls **one straggler reducer** long after the other 199 finish.

~~~mermaid
flowchart TB
  SRC["500M rows"] --> SH["Shuffle by merchant_id"]
  SH --> A["Reducer A: 225M rows"]
  SH --> O["Other reducers: split 275M rows"]
  A --> WAIT["Job waits on straggler"]
  O --> WAIT
  WAIT --> SOL["Pre-aggregate, salting/2-stage aggregation, AQE skew"]
~~~

**Partitioning storage by `merchant_id`** only causes partition explosion. When hot merchants cause **shuffle skew**, solve it at the distribution/execution layer.

### 13.2. Skew Mitigations

1. Inspect **per-task input bytes, duration, spills, and max/min row counts** in Spark UI or Logview.
2. Switch associative aggregations (`SUM`/`COUNT`) to **two-stage aggregation**, salting hot keys when safe.
3. `broadcast` small dimension tables to eliminate fact shuffles.
4. Enable and verify **AQE skew join** per engine version.
5. Split hot keys into **buckets** before final aggregation, ensuring zero duplicate multiplication.
6. Evaluate **distribution/clustering** in Hologres/SelectDB if serving hot-key queries directly.

**Never apply salting blindly to `COUNT DISTINCT` or transactional ordering** without preserving mathematical equivalence across the merge stage.

## 14. Query Optimizers and Statistics: Why Identical SQL Produces Different Plans

MaxCompute uses a **cost-based optimizer (CBO)** relying on **metadata**—row counts, column stats, cardinalities, and string lengths—to pick join orders, distributions, and resources. August 2026 docs describe **Analyze asynchronous collection** and **Freeride/synchronous statistics collection** per engine config.

| Metadata | Effect |
|---|---|
| Row count/table size | Estimates scans and chooses join strategies |
| NDV (number of distinct values) | Estimates filter selectivity and join cardinality |
| Min/max/histograms | Enables data skipping/selectivity when supported |
| Column length/null fraction | Estimates memory and shuffle sizes |
| Partition/file stats | Plans partition and file reads |
| Runtime feedback | AQE/dynamic filters adapt plans mid-flight |

### 14.1. What to Check After Backfills or Compaction

If a partition grows from 2 GiB to 200 GiB while stats remain stale, the optimizer may pick an unsafe broadcast or wrong parallelism. Steps:

- Check statistics freshness.
- Refresh stats using **official engine mechanisms** within authorized quotas/budgets.
- Compare `EXPLAIN` before and after.
- Benchmark inside approved maintenance windows.
- Monitor metadata collection lag and compute cost.

**Do not run `ANALYZE TABLE` or stats-collection jobs on production just for classroom exploration.** Read-only `EXPLAIN` is safe; statistics collection scans large datasets, consumes compute, and shifts optimizer behavior.

### 14.2. Monitoring Plan Regressions

Record identical metrics before and after every optimization:

~~~text
Query fingerprint:
Engine/version:
Catalog + table format:
Snapshot/partition count:
Input rows and bytes scanned:
Number of files opened:
Partitions pruned / total:
Join strategy:
Shuffle read/write + spill:
Skew: max/median task runtime:
Wall time p50/p95:
Resources and billed consumption:
Date/owner/change ticket:
~~~

Fewer files can sometimes *increase* query latency if huge files curb parallelism or a heavier codec bottlenecks CPU. **Measure multiple dimensions** rather than optimizing a single number.

## 15. Indexes, Partitions, and Materialized Views Do Not Replace Each Other

| Mechanism | Strong For | Cannot Do by Default |
|---|---|---|
| Daily partitioning | Date-bounded queries | Point lookup by `order_id` inside a billion-row day |
| Sort/clustering by customer | Row-group skipping, locality | Fast lookups on arbitrary unsorted columns |
| Secondary/serving indexes | Repeated lookups on specific dimensions | Remain cheap when dozens of indexes exist |
| Materialized aggregates | Instant dashboard `SUM`/`COUNT` by day/region | Return individual raw events if only aggregates exist |
| Query result caches | Repeated identical queries on unchanged data | Solve cache invalidation/freshness alone |
| Parquet/ORC columnar | Column projection, compression | Automatically prune time partitions without layout/metadata |
| Iceberg/Paimon metadata | Snapshots, schema/partition evolution | Compact for free or make all schema changes effortless |

**Reduce bytes read via partitioning and projection first**, before scaling compute. Scaling from 16 to 64 workers simply pays 64 workers to scan the same unnecessary bytes.

## 16. Table Formats: Iceberg, Paimon, and Schema Evolution

### 16.1. Iceberg Metadata vs. Hive Paths

**Apache Iceberg** tracks snapshots, manifests, data files, and partition specs inside metadata. Partitioning can use **hidden transforms** like `day(timestamp)`, `bucket(id)`, or `truncate(string)` depending on engine support—allowing pruning via metadata even when directory paths lack Hive-style `ds=...` folders.

**Never manually modify or delete files under an Iceberg table's OSS path.** Active snapshots may reference older files for time travel or concurrent readers; out-of-band deletions break queries and lose data.

### 16.2. Paimon for Streaming and Upserts

**Apache Paimon** suits streaming/batch workflows, primary-key tables, changelogs, and compaction with compatible engines/versions. Bucket counts drive write parallelism: too many buckets for small data create **small files** and resource bloat, while too few create hotspots.

In 2026, DLF 2.0 provides **automatic storage optimization** for Paimon covering compaction, snapshot expiration, partition lifecycles, and orphan cleanup. DLF docs warn that **over-granular partitioning** balloons active partition counts and maintenance CU-hours.

### 16.3. Schema Evolution Is a Contract, Not Just Altering Columns

| Change | Compatibility | Checks |
|---|---|---|
| Add nullable column | Usually easiest | Older readers, default/null semantics |
| Rename column | Depends on table-format field IDs/catalog | Older readers and batch jobs |
| Widen `INT` → `BIGINT` | Often supported | Casts, schema registry, decimal precision |
| `STRING` → `INT` | Can fail on dirty values | Quarantine/backfill |
| Drop column | Risky for consumers and audits | Lineage, retention, rollback |
| Partition spec evolution | Supported in Iceberg via APIs | Query pruning, backfills, metadata |
| Change timezone type | Very sensitive | UTC/offsets, week/day boundaries |

**Parquet file metadata alone does not protect older apps from new columns.** Enforce data contracts and versioning, testing batches and reports prior to production rollout.

### 16.4. Snapshot Retention and GDPR

Snapshot retention balances competing needs:

- **Keep longer** for time travel, replay, and rollbacks after pipeline bugs.
- **Expire older snapshots** to stop unbounded storage and metadata growth.
- **PII erasure** must purge data inside historical snapshots, backups, and object versions—not just the latest table view.
- **Streaming readers** require snapshots/checkpoints to stay alive until consumed; premature expiration breaks recovery.

Never trigger orphan file cleanup without verifying **minimum age thresholds, concurrent writers, active readers, backups/restores, and retention policies**—wrong thresholds destroy live data.

## 17. Ingestion, Late Data, and Backfill Strategies

### 17.1. Layer Design

| Layer | Goal | Example Format |
|---|---|---|
| **Bronze/raw** | Retain original events for replay and audit | Append-only JSON/Avro on OSS |
| **Silver/clean** | Clean schemas, UTC timestamps, deduplication | Parquet/ORC or Paimon/Iceberg tables |
| **Gold/serving** | Metrics/aggregates for BI/APIs | MaxCompute marts, Hologres/SelectDB |

`fact_orders` may **partition by `business_date`** in Silver/Gold while Bronze partitions by **`ingestion_date`** to audit arrivals. When late events arrive, pipelines must know which historical partitions to recompute and when dashboards mark a partition "final."

### 17.2. Conditional Backfills

Suppose 2026-11-28 missed 10% of events due to late source deliveries:

1. Bound the **scope** using watermarks and source offsets.
2. Rebuild only `ds=20261128` and dependent aggregates.
3. Deduplicate by **`event_id`/`order_id` and version** to avoid double counting.
4. Compare before/after row counts, business totals, and hashes in staging.
5. Commit atomic snapshots or supported single-partition overwrites—never `INSERT OVERWRITE` an entire unpartitioned table.
6. Emit a "partition ready" signal to downstream DataWorks/job dependencies.
7. Record audit manifests, rollback plans, and intermediate cleanup rules.

**Warning:** on Hive-style lakes lacking transaction managers, direct overwrites expose partial files to concurrent readers. On Iceberg/Paimon, use **transactional table writes** and snapshot commits—recognizing they still do not wrap external BI caches in global ACID.

### 17.3. DataWorks Scheduling and Partition Readiness

A job scheduled at 00:05 does not prove yesterday's partition is complete. Require **upstream success markers, watermarks, quality gates, and backfill orchestration**. Downstream jobs checking only `MAX(ds)` can mistake a newly created, half-ingested partition for finished data.

**Partition availability is a data contract:** it carries version, row count, freshness timestamp, quality status, and SLA—never just "an OSS prefix exists."

### 17.4. RPO/RTO for Analytical Pipelines

**RPO (Recovery Point Objective)** is the maximum acceptable data loss or replay gap when jobs/storage/metadata fail; **RTO (Recovery Time Objective)** is the maximum time to restore queryable reporting tables. With raw events on OSS and intact Kafka/SMQ offsets, corrupted Silver tables can rebuild—yet **reprocessing 8 TiB** on a tiny compute pool can breach RTO. Keep **source manifests, CDC offsets, table snapshots, and versioned pipeline code** within approved retention, and verify restores/replays in a lab. Storage replication does not substitute for backups or guarantee consistent snapshots; during incidents, prefer **table-format snapshot rollbacks** over manually deleting OSS objects.

## 18. Data Quality: Fast Wrong Answers Are Still Failures

Validate results before and after CSV→Parquet conversions, repartitioning, compaction, and SQL rewrites:

| Check | Example |
|---|---|
| **Row count** | Counts per `ds, region` remain identical |
| **PK uniqueness** | `COUNT(*)` and `COUNT(DISTINCT order_id)` match semantics |
| **Financial totals** | Monetary `SUM` reconciled by currency, tax, and refund state |
| **Null/default handling** | Missing JSON fields do not silently turn into `0` |
| **Timestamp boundaries** | UTC midnight vs. business timezone cutoffs |
| **Decimal precision** | `DECIMAL(18,2)` never degraded to float |
| **Encoding** | Unicode/Vietnamese diacritics and special characters intact |
| **Duplicates** | CDC retries do not double-count orders |
| **Schema evolution** | New nullable columns read cleanly alongside old files |
| **Cross-engine semantics** | Check null/rounding behavior across MaxCompute/Spark/Hologres |
| **Partition completeness** | No dropped late events or boundary gaps |
| **Security** | PII masked; table/column/row policies verified |

**Never compare row counts alone**: identical counts can hide corrupted amounts, statuses, `customer_id`s, or currencies. On massive datasets, use **per-partition aggregates, checksums, sampling, and invariants** within budgeted scan limits.

## 19. Sizing: Calculating Scan Reduction and File Counts

### 19.1. The 8 TiB Problem

Assume **8 TiB** distributed **uniformly** across **365 days** and **4 regions** (synthetic). A dashboard reads **7 days in 1 region**. Under ideal partition pruning:

\[
f_{\mathrm{partitions}}=
\frac{7}{365}\times\frac{1}{4}
\approx0.004795
\]

Logical data inside the selected partitions out of 8 TiB:

\[
S_{\mathrm{partitioned}}\approx 8\times0.004795
=0.03836\ \mathrm{TiB}
\approx39.3\ \mathrm{GiB}
\]

**Do not claim "query billing drops exactly 99.52%"**: that is a logical partition ratio assuming **uniform distribution**; engines still incur metadata reads, shuffles, joins, caching, and plan-specific billing meters. If `region=VN` holds 70% of rows, the one-quarter assumption breaks.

### 19.2. File Size Planning

For 39.3 GiB of selected data targeting **256 MiB compressed/file**:

\[
N_{\mathrm{files}}\approx\frac{39.3\times1024}{256}\approx157
\]

At ~16 MiB/file, you would get ~**2,515 files**. In Parquet, queries reading **only required columns** and skipping row groups read fewer bytes than total file size. Never infer latency solely from file count.

### 19.3. Usage-Based Cost Estimation

For scan-based or compute-based systems:

\[
C_{\mathrm{job}}\approx
C_{\mathrm{compute}}+
C_{\mathrm{storage\ I/O}}+
C_{\mathrm{OSS\ requests}}+
C_{\mathrm{network}}+
C_{\mathrm{maintenance}}
\]

When paying for **reserved CU-hours** or slot-hours, reducing scanned bytes improves speed and concurrency yet may not cut fixed monthly bills linearly. When metered per bytes processed, pruning cuts bills directly—**always read the exact billing rules for MaxCompute, EMR, OSS, and DLF** instead of reducing everything to one `$/TiB` rule.

## 20. Real Costs Across Options

| Cost Item | Climbs When | Control |
|---|---|---|
| **MaxCompute SQL compute** | Full scans, large JOIN shuffles, query retries | Partition/column pruning, CBO stats, query plans, quotas |
| **EMR compute** | Long-running executors, shuffle spills, idle large clusters | Bounded auto scaling, AQE, timeouts, right-sizing |
| **OSS storage** | Duplicate raw+curated copies, stale snapshots | Lifecycles, compression, clear retention |
| **OSS API requests** | Millions of tiny files, repeated HEAD/GET/LIST | Compaction, target file sizes, caching |
| **OSS traffic** | Cross-region / Internet data transfer | Same-Region architecture, internal endpoints |
| **DLF metadata/maintenance** | Excessive tables/partitions, compaction CU-hours | Adaptive policies, compaction thresholds, lifecycles |
| **Indexes/materialized outputs** | GSI/search/index files, duplicate copies | Selective indexing and cost attribution |
| **DataWorks tasks** | Excessive schedules, retries, backfills | Workflow dependencies, SLAs, retry budgets |
| **SLS/ARMS/CloudMonitor** | Bloated log volumes/retention | Sampling, structured logs, index/retention caps |
| **Ops & incidents** | Failed jobs, late partitions, corrupt data | Quality gates, lineage, automated rollbacks |

### 20.1. FinOps Guardrails

- Apply resource tags: `owner`, `project`, `environment`, `cost-center`, `data-classification`.
- Log **billed resource time/bytes scanned/job ID** alongside business metrics (date, order count).
- Define **max daily job cost, max concurrent backfills, and allowed windows**.
- Alert on partition scan counts, unexpected full scans, runtimes, retries, and billing spikes.
- Never leave EMR test clusters or DLF compaction loops running unbounded.
- Clean up test objects, snapshots/backups, and metadata **via approved workflows**—never bulk-delete prefixes blindly.
- Track costs by account/Region, auditing OSS API fees and cross-region transfers separately.

## 21. Security and Data Governance

### 21.1. Multi-Layer Access Controls

| Layer | What Is Controlled |
|---|---|
| **RAM/STS** | Who/what can invoke MaxCompute/OSS/DLF/EMR APIs |
| **MaxCompute project/table permissions** | Query/read/write/DDL on specific tables and partitions |
| **OSS bucket & prefix policies** | Prefix-scoped `GetObject`/`PutObject`, encryption/KMS |
| **DLF catalog governance** | Metadata/lineage/table policies per edition support |
| **EMR runtime roles** | Cluster/node/job credentials without hardcoded AccessKeys |
| **Data masking / column access** | Masking/denying PII by business role |
| **Networking** | VPC, internal OSS endpoints, cross-region egress rules |
| **Auditing** | ActionTrail control-plane logs and service data-access logs |
| **Retention** | Lifecycles, snapshots, backups, privacy erasure |

**A path like `oss://.../orders` is not an access boundary by itself.** IAM must lock down exact principals, prefixes, and actions. Never put long-lived AccessKeys/Secrets into **SQL `LOCATION`, Spark configs, Git, or notebook logs**—use RAM roles + STS, KMS, and network isolation.

### 21.2. Partitioning Does Not Replace Row-Level Security

Partitioning paths by `tenant_id` lets anyone with bucket-wide `List`/`Get` read other tenants even if SQL filters one tenant. **Partition pruning is a performance optimization, not an authorization control.** Enforce table/column/row policies where supported alongside IAM prefix isolation.

### 21.3. Deleting Partitions and Sensitive Data

Dropping `ds=20260101` from catalog metadata does not always purge underlying OSS objects, snapshots, object versions, replicas, or backups. Verify privacy erasures across **every copy**: raw, curated, snapshots, exports, BI caches, and SLS logs. Never drop production tables or partitions in a lab even to tidy up old data—require owner sign-off, retention policies, and restore plans.

## 22. Observability and Slow-Query Diagnostics

### 22.1. Recommended Dashboard Metrics

| Metric | Why It Matters |
|---|---|
| **Selected partitions / total** | Spots broken partition pruning |
| **Input scan bytes / rows** | Proves I/O savings |
| **Projected column set** | Spots `SELECT *` or unused payload reads |
| **File count / avg / p95 file size** | Spots small-file or oversized-file skew |
| **Object GET/HEAD/LIST counts** | Measures OSS request overhead |
| **Task count / queue wait / max task time** | Reveals parallelism and stragglers |
| **Shuffle bytes / spill** | Pinpoints heavy JOIN/GROUP BY memory/network usage |
| **CPU/Memory/GC/IO** | Spots decompression bottlenecks, OOMs, node saturation |
| **Partition freshness/lag** | Tracks late data and job dependencies |
| **DLF compaction backlog / snapshot count** | Measures maintenance debt |
| **Job p50/p95 duration and failures** | Tracks pipeline SLAs |
| **Compute CU-hours / billed scan bytes** | Tracks FinOps and cost regressions |

### 22.2. Alibaba Cloud Tooling

- **MaxCompute Logview / Explain:** inspects stages, datasources, partitions, resource usage, and slow operators.
- **DataWorks task logs/schedules:** identifies blocking dependencies and partition readiness.
- **EMR Spark UI / History Server:** inspects executor/task skew, shuffle spills, and SQL physical plans.
- **OSS monitoring / request logs:** tracks GET/LIST/HEAD counts, 4xx/5xx, bandwidth, and request spikes.
- **DLF Catalog/Storage Optimization:** tracks compaction, snapshot lifecycles, and CU-hours.
- **CloudMonitor/SLS/ARMS** (per integrations): infrastructure metrics, logs, traces, and alerts.

### 22.3. Investigation Flow

~~~mermaid
flowchart TD
  S["Query slow or expensive"] --> A{"Reasonable selected partitions?"}
  A -->|"No"| P["Fix WHERE / partition design"]
  A -->|"Yes"| B{"Too many files or input bytes?"}
  B -->|"Yes"| F["Column pruning / format / compaction"]
  B -->|"No"| C{"High shuffle/spill/skew?"}
  C -->|"Yes"| J["Rewrite JOIN/GROUP BY / AQE / stats"]
  C -->|"No"| D{"High CPU/network/queueing?"}
  D -->|"Yes"| R["Right-size resources / check OSS endpoints"]
  D -->|"No"| Q["Trace data quality / caches / external dependencies"]
  P --> V["EXPLAIN + load-test + correctness verify"]
  F --> V
  J --> V
  R --> V
  Q --> V
~~~

**One slow query run does not prove the file format is wrong.** Compare against identical data snapshots, partition counts, query parameters, cluster sizes, concurrency, cache warm state, and network paths.

## 23. Lab 1 — Calculating Pruning and Picking Partition Keys

**Objective:** complete the design calculation without provisioning cloud resources.

### 23.1. Scenario

An e-commerce platform holds **8 TiB** of events across 365 days of retention across four roughly balanced business regions. Dashboards routinely filter:

- `ds`: last 7 days.
- `region`: one of the four regions.
- `event_type`: 10% of rows, uniform selectivity across regions.
- Grouped by `product_category`.

**Requirements:** under 50 GiB logical bytes after partition pruning (ignoring compression/stats), under MaxCompute's 60,000-partition limit, and manageable metadata overhead.

### 23.2. Designs A/B/C

| Option | Partition Keys | Assumed Partitions | Evaluation |
|---|---|---:|---|
| **A** | `ds` | 365 | Few partitions, yet scans all 4 regions unnecessarily |
| **B** | `ds,region` | 365 × 4 = 1,460 | Well suited when queries consistently filter both |
| **C** | `ds,region,user_id` | 365 × 4 × 500,000 | Severely exceeds partition limits |

Option B yields ~39.3 GiB logical scan under uniform distribution, meeting the target. Option A scans 7 days across all 4 regions (~**157 GiB**), missing the cap. Even though `event_type` selects 10%, predicate pushdown and row-group skipping can filter it without adding another partition level.

### 23.3. Read-Only EXPLAIN Practice (When Lab Access Is Granted)

~~~sql
-- Run ONLY in an authorized MaxCompute project.
EXPLAIN
SELECT region, product_category, COUNT(*) AS events
FROM fact_events_lab
WHERE ds BETWEEN '20261123' AND '20261129'
  AND region = 'VN'
  AND event_type = 'view'
GROUP BY region, product_category;
~~~

Record **selected partitions**, operators, and estimated bytes scanned. If `EXPLAIN` shows a full scan, check schemas, literal types, filter pushdown, and data catalogs. Never alter project settings, DDL, or run out-of-budget full scans.

## 24. Lab 2 — Selecting CSV, Parquet, ORC, and File Sizing

### 24.1. Synthetic Dataset

A clickstream source emits **400 GiB/day** of raw CSV across **32 columns**. Reporting queries read **5 columns**: `ds`, `region`, `event_type`, `product_id`, and `amount`. After converting to Snappy Parquet, curated volume is assumed to be **120 GiB/day** (educational figure, not a promised compression ratio).

| Option | Volume/Day | Files/Day | Assumption |
|---|---:|---:|---|
| Raw CSV | 400 GiB | 409,600 | ~1 MiB per file |
| Parquet Snappy, uncompacted | 120 GiB | 122,880 | ~1 MiB per file |
| Parquet Snappy, 256 MiB compacted | 120 GiB | ~480 | Target 256 MiB per file |
| ORC ZLIB, compacted | Unmeasured | Unmeasured | Never fabricate compression ratios |

**Tasks:** compute file counts, explain OSS GET/LIST and file-open impacts, explain how Parquet cuts scan bytes when projecting 5 columns, and specify when to benchmark ORC/ZSTD.

### 24.2. Expected Insights

- Columnar Parquet + compression shrinks storage and column I/O, while **decode CPU** requires measurement.
- Compaction drops file counts from hundreds of thousands to hundreds, incurring **compute and snapshot costs**.
- Never assume reading 5/32 columns scans exactly 15.625% of bytes—column widths vary.
- If queries use UDFs parsing full JSON blobs, column projection yields little benefit.
- With continuous writes, schedule **automatic compaction with watermarks** rather than compacting files mid-commit without a protocol.

## 25. Lab 3 — Optimizing a Revenue Query

### 25.1. Problematic Baseline Query

~~~sql
-- Illustrative SQL; read-only against LAB tables.
SELECT *
FROM fact_orders_lab o
JOIN dim_customers_lab c
ON o.customer_id = c.customer_id
WHERE o.ds = '20261129';
~~~

Issues:

- `SELECT *` reads unnecessary columns/payloads.
- Fails to prune dimension partition `ds` when dimension tables carry daily snapshots.
- Join can multiply rows if dimension isn't unique on `customer_id`.
- Returns raw unaggregated rows across the network instead of dashboard aggregates.

### 25.2. Controlled Optimized Version

~~~sql
-- Educational SQL; assumes dim_customers_lab has exactly 1 row/customer in ds='20261129'.
WITH today_orders AS (
  SELECT customer_id, amount
  FROM fact_orders_lab
  WHERE ds = '20261129'
    AND region = 'VN'
    AND status = 'PAID'
),
today_customers AS (
  SELECT customer_id, segment
  FROM dim_customers_lab
  WHERE ds = '20261129'
)
SELECT c.segment, SUM(o.amount) AS revenue
FROM today_orders o
JOIN today_customers c
  ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

### 25.3. Verification Checklist

| Verification Item | Evidence to Submit |
|---|---|
| Both tables pruned | `EXPLAIN` / Logview sources |
| Only needed columns read | Projection/read schema |
| Dimension join key unique | COUNT/NDV/uniqueness invariant |
| Row counts and revenue accurate | Aggregates match semantically equivalent baseline |
| Less scan/shuffle | Input bytes and shuffle metrics |
| Lower p95 runtime | Multiple runs under identical setup |
| Tuning did not inflate bills | Cost-per-run / resource usage |
| Refunds/duplicates handled properly | Business logic review |

**Note:** the two SQL queries above are **not semantically equivalent** (the first returns raw rows, the second aggregates). To benchmark *before vs. after optimization* fairly, measure two queries with **identical `SELECT`/`GROUP BY`/business filters**, altering only physical layout or execution; the pair above illustrates design refactoring, not a valid apples-to-apples runtime comparison.

## 26. Lab 4 — Tabletop Incident: Late Data and Backfills

### 26.1. Scenario

A DataWorks pipeline runs at 00:05 for November 28's `fact_orders`, yet source CDC delivers **late events until 00:40**. Dashboards finish at 00:20 missing 3% of revenue. An operator proposes running `INSERT OVERWRITE` across the entire fact table and deleting old OSS folders.

**Task:** explain why that proposal is dangerous, and design a workflow with watermarks, scoped partition overwrites, data verification, and snapshot-safe commits.

### 26.2. Recommended Runbook

1. Identify source offsets, affected events/orders, UTC bounds, and impacted partitions.
2. Flag downstream datasets **`STALE`** and notify BI owners.
3. Quarantine invalid rows and deduplicate by business keys.
4. Execute incremental rebuilds/partition overwrites **in a lab or via change approval**.
5. On Iceberg/Paimon, commit atomically and keep snapshots for rollback.
6. Verify order counts, revenue, currency, and refund totals per partition.
7. Wait for source stability/watermarks before marking `READY`.
8. Recompute affected Gold aggregates and refresh materialized views/caches.
9. Log lineage, job versions, input manifests, and QA results.
10. Clean up snapshots/orphan files **only after retention windows**, never early.

### 26.3. Lesson Learned

Partitioning does more than speed up scans—it **isolates blast radius for data repairs**. Even so, overwrites interact with transactions, snapshots, and readers; **data accuracy** always takes precedence over raw speed.

## 27. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Priority Check |
|---|---|---|
| `EXPLAIN` still scans whole MaxCompute table | Filter lacks partition key, implicit cast, nondeterministic UDF | Query predicates, types, Logview |
| Query filters `ds` yet scans many partitions | Outer JOIN/`OR`, bad metadata, unpushed predicate | `EXPLAIN` per source |
| OSS external table reads very slowly | Tiny files, network/endpoint, schema parsing | OSS object counts, paths, connectors |
| Parquet query reads few columns yet scans huge bytes | `SELECT *`, UDFs, unpushed filters, nested structs | Physical plan / read schema |
| ORC reports incompatible encoding | Engine/SerDe/codec mismatch | Format/version matrix |
| Readers fail right after compaction | Deleted files pre-commit or short snapshot retention | DLF snapshot/manifest history |
| Iceberg snapshots pile up | Missing expiration policy, stuck streaming readers | Snapshot ages, active readers, retention |
| Paimon compaction CU-hours spike | Too many active partitions/buckets | DLF resource overview, table properties |
| Thousands of short Spark tasks, slow job | Small files, excessive partitions/splits | Spark UI task durations, file counts |
| Single Spark task hangs abnormally | Hot key/skew, oversized file | Shuffle metrics, data distribution |
| `JOIN` OOM | Broadcasted large table, stale stats | Query plan, memory, stats |
| `GROUP BY` revenue spikes unexpectedly | Multiplied JOIN rows, bad dedup/keys | Uniqueness constraints, aggregates |
| Dashboard missing latest day | Late events, partition not-ready | Watermarks, DataWorks dependencies |
| Yesterday double-counted after backfill | Retry / non-idempotent append | Event IDs, partition versions |
| Faster queries yet bill didn't drop | Reserved CU billing, idle clusters, extra compaction | Billing SKU / resource usage |
| Millions of OSS GET/HEAD calls | Small files or repeated reads | OSS access logs, compaction |
| User sees path yet table read denied | RAM/MaxCompute/DLF permission mismatch | Role policies, table ACLs |
| Partition dropped yet OSS stays full | External metadata vs. physical objects | OSS lifecycles, snapshots, backups |
| Privacy erasure incomplete | Old snapshots/versions/raw exports remain | Retention manifests, compliance audit |
| Cross-region query slow/expensive | Wrong endpoint, public egress, routing | VPC, OSS Region, network charges |

**General investigation flow:** (1) confirm identical data snapshot and query semantics → (2) inspect partition pruning → (3) inspect formats/schemas/columns/files → (4) inspect shuffles/skew/stats → (5) inspect runtime/networking → (6) verify business totals → (7) compare billed costs. Never start by blindly adding workers or deleting files.

## 28. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Adding a `ds` partition makes every query fast automatically." | Queries must filter `ds` cleanly and planners must prune it. |
| "Partitioning by `user_id` speeds up all queries." | High cardinality explodes into millions of tiny partitions. |
| "More partition levels are always better." | Cartesian partition counts, metadata overhead, and small files multiply. |
| "MaxCompute's 60,000-partition limit means OSS only allows 60,000 prefixes." | That is a MaxCompute table limit, not a general OSS limit. |
| "Parquet automatically prunes partition paths." | Directory/catalog registration and predicates govern partition pruning. |
| "Parquet compresses well so column pruning isn't needed." | `SELECT *` still reads all column chunks. |
| "ORC is always faster than Parquet." | Depends on engine, codec, dataset, predicates, and row groups. |
| "ZSTD is always better than Snappy." | Storage savings can trade off decode CPU and latency. |
| "Every Parquet file must be exactly 256 MiB." | Just a benchmark heuristic; varies by size, parallelism, and engine limits. |
| "`coalesce(1)` is the best fix for small files." | Creates single-executor bottlenecks and oversized files. |
| "Iceberg is a file format like Parquet." | Iceberg is a table format with snapshots/metadata, commonly backed by Parquet files. |
| "Deleting old OSS data files won't hurt Iceberg/Paimon." | Can break snapshot/reader consistency. |
| "Compaction is free and always improves performance." | Compaction consumes resources and oversized files can curb parallelism. |
| "Enabling Spark AQE eliminates all skew." | Still inspect query plans, hot keys, and task distributions. |
| "Stats gathered at table creation stay valid forever." | Backfills and late data make planner estimates stale. |
| "Valid JOIN syntax guarantees accurate revenue." | N:1 vs. N:N joins can multiply metrics. |
| "`EXPLAIN` confirms data correctness." | `EXPLAIN` shows execution plans, not business correctness. |
| "Cutting scan bytes by 90% cuts bills by 90%." | Bills also cover reserved compute, scheduling, networking, and maintenance. |
| "An OSS path existing means the partition is READY." | Sources may still have pending late events or incomplete watermarks. |
| "Dropping an external table deletes OSS files." | Metadata and physical object lifecycles are separate layers. |
| "Partition keys provide tenant access security." | Enforce IAM/table/column/row policies, not `WHERE` filters alone. |
| "Expiring snapshots after one hour is always safe." | Streaming readers, rollbacks, and compliance may require longer windows. |
| "Query optimization only needs one fast run." | Measure p95, business accuracy, cost, and stability under load. |

## 29. Self-Assessment Questions

1. How does partition pruning differ from column pruning and predicate pushdown?
2. When do row-group/stripe statistics allow skipping blocks?
3. Why can `SUBSTR(ds,1,6)` or implicit type casts cause MaxCompute to over-scan?
4. How do you confirm MaxCompute partition pruning actually kicked in?
5. What are MaxCompute's 2026 limits on partition levels/table, total partitions/table, and partitions/query?
6. Why is partitioning by `user_id` typically an anti-pattern in log warehouses?
7. How do event time and ingestion time behave differently for late events?
8. How do MaxCompute internal tables and external OSS tables differ?
9. Why do Parquet/ORC excel on analytical scans reading a subset of columns?
10. How do CSV/JSON/Avro compare with Parquet/ORC across schemas, compression, and read patterns?
11. Distinguish a Parquet file, an Iceberg table, and a Paimon table.
12. Why can a Parquet file sorted by `customer_id` skip more row groups than an unsorted one?
13. How do Snappy and ZSTD trade off CPU vs. disk I/O?
14. For a 100 GiB partition targeting 256 MiB/file, roughly how many files are produced?
15. Why is 1 TiB split into one million 1 MiB files slow despite equal byte volume?
16. Why doesn't `maxRecordsPerFile` guarantee an exact MiB file size?
17. What are the effects and risks of `repartition` vs. `coalesce(1)` on Spark writes?
18. Why does `SELECT *` waste I/O on Parquet?
19. How do CBO statistics influence join order and resource allocation?
20. Why do `COUNT DISTINCT` and global `ORDER BY` trigger heavy shuffles?
21. When one merchant produces 45% of events, why doesn't doubling cluster size eliminate the straggler?
22. Which metrics verify AQE and skew-join effectiveness?
23. Why must Iceberg snapshots/manifests never be deleted like temporary files?
24. What costs and retention risks accompany DLF Paimon auto-compaction?
25. Why must snapshot retention consider streaming readers and privacy erasures?
26. In the 8 TiB / 365 days / 4 regions model, how many logical GiB sit in 7 days for 1 region?
27. If a query projects 5 of 32 columns, can you assume it scans exactly 15.625% of bytes?
28. Why must MaxCompute external tables check same-Region alignment and OSS internal endpoints?
29. When should you import data into internal MaxCompute tables rather than querying OSS in place?
30. Partition `ds=20261128` exists while CDC lags behind—can dashboards trust the numbers?
31. How do you backfill a partition without breaking readers or double-counting revenue?
32. How can a query optimization produce wrong numbers if a joined dimension lacks uniqueness?
33. Is a fast query that leaks another tenant's rows considered successful?
34. List at least six auxiliary cost components beyond bytes scanned.
35. What evidence belongs in a before/after optimization report?

## 30. Official Alibaba Cloud Documentation

References checked through **late November 2026**. Before deployment, check current **versions, Regions, editions, engines**, and account billing/quota formulas. Links focus on platform mechanics; Parquet, ORC, Iceberg, and Paimon internals also require consulting their respective format/engine release notes.

1. [MaxCompute — Partition](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition): partition pruning and multi-level structures; updated 09/2026.
2. [MaxCompute — Overview of partitioned tables](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition-table-overview): 6 levels, 60,000 partitions/table, 10,000/query, grain guidance; 03/2026.
3. [MaxCompute — Evaluate partition pruning effectiveness](https://www.alibabacloud.com/help/en/maxcompute/user-guide/check-whether-partition-pruning-is-effective): `EXPLAIN`, UDFs, JOIN/outer JOINs; updated 08/2026.
4. [MaxCompute — Optimize computing costs](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-computing-costs): column/partition pruning, avoiding full scans, SQL costs.
5. [MaxCompute — Optimize SQL statements](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-sql-statements): joins, sorting, mapper splits, skew; 2026.
6. [MaxCompute — Collect optimizer metadata](https://www.alibabacloud.com/help/en/maxcompute/collect-information-for-the-optimizer-of-maxcompute/): Analyze/Freeride and column statistics; 08/2026.
7. [MaxCompute — Dynamic filters and partition pruning](https://www.alibabacloud.com/help/en/maxcompute/dynamic-filtering-1): DPP and runtime Bloom filters.
8. [MaxCompute — Partition lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/optimize-storage-costs): partition retention and storage governance.
9. [MaxCompute — Automatic time partitions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/automatic-partition-table-based-on-time-computing-function): auto partitioning with time transforms.
10. [MaxCompute — Ingestion-time partitions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/automatic-partition-table-based-on-data-writing-time): `_partitiontime`, ingestion-time pruning.
11. [MaxCompute — OSS external tables](https://www.alibabacloud.com/help/en/maxcompute/access-external-tables/): Parquet/ORC/CSV/Avro, IAM, partition paths, same Region, 2 GB file limit; 10/2026.
12. [MaxCompute — External tables overview](https://www.alibabacloud.com/help/en/maxcompute/overview-11): compute in place vs. importing internal tables; 09/2026.
13. [MaxCompute — UNLOAD to OSS](https://www.alibabacloud.com/help/en/maxcompute/unload-export): exporting ORC/Parquet via connectors.
14. [MaxCompute — LOAD from external storage](https://www.alibabacloud.com/help/en/maxcompute/load-1): importing data and external file formats.
15. [OSS — Table bucket data maintenance](https://www.alibabacloud.com/help/en/oss/user-guide/data-maintenance): Iceberg auto-compaction, 512 MB default, binpack/sort/Z-order; 2026.
16. [DLF 2.0 — Paimon automatic storage optimization](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/storage-optimization-usage-guide): compaction, snapshots, orphan cleanup, active partitions, CU-hours; 07/2026.
17. [DLF 2.0 — Manage Iceberg tables](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/manage-iceberg-tables): Iceberg REST Catalog and table metadata; 08/2026.
18. [MaxCompute — Project-space operations](https://www.alibabacloud.com/help/en/maxcompute/project-space-operations): project settings and external native reader flags; 2026.
19. [ApsaraDB for SelectDB — Partition pruning](https://www.alibabacloud.com/help/en/selectdb/partition-pruning): range predicates, `EXPLAIN`, anti-patterns; 07/2026.
20. [MaxCompute — Why 60,000 partition limit](https://www.alibabacloud.com/help/en/maxcompute/user-guide/reasons-for-and-usage-of-the-60-000-partition-limit-per-maxcompute-table): metadata overhead, skew, solutions; 06/2026.

**Conclusion:** big-data optimization is not merely **"adding CPUs"** or **"converting CSV to Parquet."** Start from **real query patterns and data contracts**, design appropriate partition keys and granularity, choose **engine-supported columnar formats and codecs**, compact files via transactional table maintenance, inspect `EXPLAIN`/physical plans to confirm pruning, resolve **JOINs/shuffles/skew/statistics**, and re-measure **bytes/files/tasks/p95/business totals and costs**. On Alibaba Cloud, distinguish **MaxCompute internal SQL**, **OSS external data**, **EMR Spark**, and **DLF Iceberg/Paimon** clearly—promoting changes to production only after verifying data accuracy, IAM, retention, recovery, and budgets.
