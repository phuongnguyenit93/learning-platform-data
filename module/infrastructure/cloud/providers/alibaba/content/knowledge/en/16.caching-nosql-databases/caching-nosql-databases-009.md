# Lindorm and Multi-Model Data Storage on Alibaba Cloud

## 1. Context, Objectives, and Problem to Solve

An e-commerce platform deployed on **Alibaba Cloud** handles diverse data shapes: RDS holds orders and payments, Redis caches sessions, warehouse sensors emit temperature readings every few seconds, the app logs clickstreams, users search catalogs by keyword, and teams run analytical reports. Stuffing everything into one relational database causes event tables to bloat, indexes to drag, and OLTP to compete with analytics. Running half a dozen separate stores forces the ops team to build sync pipelines, manage scattered security policies, and optimize bills across every system.

**Alibaba Cloud Lindorm** is a cloud-native **multi-model** database offering specialized engines to store and query multiple data models on a shared architecture: **wide table, time series, full-text/search, spatial, object/file, streaming, vector, and columnar**, depending on product series and enabled features. Lindorm fits systems with **massive volumes, high ingest rates, multi-dimensional queries, or long histories**, though it does not replace every RDS, Redis, OSS, or dedicated data warehouse service.

The **"Lindorm and Multi-Model Data Storage"** lesson belongs to the **Caching and NoSQL Databases** chapter of **CLOUD_PROVIDERS_ALIBABA**, tying together RAM, VPC, ECS/ACK, OSS, relational databases, containers, serverless, and FinOps. Emphasis lies on **selecting the right data models and coordinating engines**, rather than merely clicking through instance creation.

**After this lesson, you can:**

1. Explain **LindormDFS, decoupled compute/storage engines, Lindorm Tunnel Service (LTS)**, and multi-model benefits and constraints.
2. Distinguish **LindormTable (wide table)**, **LindormTSDB**, **LindormSearch**, **LDPS/compute**, **Lindorm Stream**, **vector/columnar/AI engines**, and compatible interfaces.
3. Choose between Lindorm and **ApsaraDB RDS, Tair/Redis, OSS, MongoDB**, or dedicated search/warehouse engines for specific workloads.
4. Design **primary/shard keys, time-series tags/fields/time, TTLs, hot–cold tiering, and search indexes** around query patterns.
5. Write SQL **`CREATE TABLE`/`UPSERT`/`SELECT`** for wide tables and time series, accounting for version constraints and consistency.
6. Integrate Java/Spring Boot or ACK apps via **JDBC, HBase API, OpenTSDB, Solr/Elasticsearch, Kafka, or Spark** where available.
7. Build ingest/sync flows via **LTS**, handling **eventual consistency, backfills, retries, and idempotency**.
8. Compile checklists for **VPC/whitelists, accounts, encryption, backup/DR, monitoring, quotas, and billing**.
9. Design safe labs using synthetic data, explicit pass/fail criteria, and cleanups avoiding production impact.

## 2. What Multi-Model Means—and What It Does Not

**Multi-model** means storing and querying multiple data structures via purpose-built engines/APIs inside one unified ecosystem. Consider a **delivery tracker device**:

- Low-churn metadata: **device_id, sensor_type, owner, region** → wide table.
- 5-second telemetry: **temperature, humidity, battery, time** → time series.
- Alert logs: **message, severity, labels** → full-text/search.
- GPS coordinates: **latitude, longitude, timestamp** → spatial/trajectory.
- Event description embeddings: **float vectors** → vector search if engine/version supports it.
- 90-day aggregate reports: **OLAP/Spark/columnar compute** as needed.
- Streaming events: **Kafka-compatible stream** and LTS per instance type.

Lindorm manages these pieces under one umbrella so teams avoid self-hosting separate open-source databases. However, **each engine keeps its own data model, compute resources, indexes, protocols, and limits**. Co-locating data in one Lindorm instance does not grant **cross-engine ACID transactions** or guarantee distributed cross-engine JOINs run as fast as single-instance RDS JOINs.

### 2.1. Multi-Model vs. Multi-Tenant

- **Multi-model:** supports multiple structures/queries like wide rows, time series, search indexes, and vectors.
- **Multi-tenant:** isolates customer groups via databases, namespaces, permissions, and quotas.
- **Multi-region:** cross-region deployment/replication; requires explicit DR/replication configuration.
- **Multi-master:** multi-writer topologies; never assumed merely from multi-model support.

Multi-tenant apps must still include **`tenant_id`** in keys and enforce per-tenant authorization. Enabling a search engine does not automatically segregate queries by tenant.

## 3. Lindorm Overall Architecture

~~~mermaid
flowchart TB
    subgraph APPS["Applications and pipelines"]
        ECS["Spring Boot on ECS/ACK"]
        IOT["IoT gateways / Log collectors"]
        JOB["Spark / Flink / Data pipelines"]
    end
    ECS --> API["SQL / HBase / CQL / JDBC"]
    IOT --> TS["OpenTSDB / TSDB SQL"]
    IOT --> STREAM["Kafka-compatible stream"]
    JOB --> COMP["Compute: LDPS / Spark"]
    subgraph ENGINES["Lindorm engines - enabled per instance/series"]
        API --> WT["Wide table: LindormTable"]
        TS --> TSE["Time series: LindormTSDB"]
        STREAM --> SE["Streaming Engine"]
        WT --> SEARCH["SearchIndex / LindormSearch"]
        TSE --> SEARCH
        COMP --> WT
        COMP --> TSE
        WT --> VEC["Vector/Columnar if available"]
    end
    ENGINES --> DFS["LindormDFS: shared distributed storage"]
    LTS["Lindorm Tunnel Service: migration,\nCDC/index sync/backup"] -.-> WT
    LTS -.-> SEARCH
    LTS -.-> DFS
    DFS --> HOT["Hot storage"]
    DFS --> COLD["Capacity / cold storage"]
~~~

**LindormDFS** forms the shared distributed storage layer; engines above it carry **independent compute resources**, allowing you to scale the bottlenecked engine without scaling everything proportionally. **LTS** drives data movement/replication, backfills, change subscriptions, and certain backup/restore workflows.

### 3.1. Layer Responsibilities

| Layer | Purpose | Operational Questions |
|---|---|---|
| **LindormTable** | Point lookups, wide rows, semi-structured metadata, PK scans | Any hotspots or queries missing primary-key filters? |
| **LindormTSDB** | Time-ordered measurements, tags, rollups/aggregations | What are series cardinality and retention? |
| **LindormSearch** | Full-text, multi-dimensional filters, aggregations, inverted indexes | Index lag, shard counts, search heap/memory? |
| **Vector engine** | Embedding nearest-neighbor retrieval | Do version, dimensions, and recall meet needs? |
| **Columnar engine** | OLAP/columnar analytics where supported | Aggregation speed, scan throughput, freshness? |
| **Compute/LDPS** | SQL/Spark jobs, ETL, analytical compute | Resource groups, concurrency, autoscale spend? |
| **Streaming** | Event ingestion and lightweight Kafka-compatible streaming | Lag, ordering, duplicates, throughput? |
| **LindormDFS** | Shared storage, tiering, and compression | Storage types, backups, free capacity? |
| **LTS** | Migrations, full+incremental sync, search index pipelines | Backfill status, retries, sync lag? |

Unified **cross-model SQL querying** depends on engine/version/plan; never assume all engines share one identical SQL dialect or can low-latency JOIN across distributed models.

### 3.2. Decoupled Engines Still Affect Each Other

Adding CPU to LindormSearch speeds up searches, yet if SearchIndex ingests rapid mutations from the wide table, **LTS lag, storage I/O, and source write rates** can still bottleneck. Calling a search API won't auto-create an unprovisioned index—you must enable the engine, allocate capacity, create the index, and wait for backfill/sync.

## 4. Lindorm Engines and Product Series Differences

Alibaba Cloud docs (September 2026) list many **engines**, while the **Series** page (updated April 2026) differentiates deployment lines—**never assume every feature exists on every instance**.

| Engine/Feature | Data Model | Common APIs/Operations | Use Cases |
|---|---|---|---|
| **LindormTable** | Wide table / sparse columns | Lindorm SQL/JDBC, HBase API, CQL, S3-compatible per feature | User metadata, feeds, log indexes, device registries |
| **LindormTSDB** | Time-stamped measurements | SQL/JDBC, OpenTSDB, HTTP TSDB API, PromQL per version | IoT telemetry, monitoring metrics |
| **LindormSearch** | Text/search indexes | SQL, Solr API, Elasticsearch-compatible on certain paths | Full-text logs/docs, multi-dimensional filters |
| **LDPS Compute** | Distributed compute/OLAP/ETL | Spark API, Spark SQL, OLAP SQL resource groups | Analytics, ETL, feature engineering |
| **Streaming Engine** | Append-oriented event streams | SQL, Kafka API per feature | Event ingestion, stream processing |
| **Vector Engine** | Numeric embeddings + ANN search | Vector indexes and SQL distance functions | RAG, recommendations, semantic search |
| **Columnar Engine (L-Column)** | Column-oriented OLAP | Column store/compute engine interfaces | Statistical dashboards, wide-column aggregations |
| **AI Engine** | In-database model inference | Model management/inference SQL per feature | AI enrichment/ranking inside Lindorm |
| **LindormDFS/File interface** | Underlying file/object layer | HDFS, FUSE, file ops; specific S3 interfaces | Big-data file access, object-like workloads |
| **LTS** | Data movement and replication | UI/tasks, schema mapping/CDC | HBase migrations, search index sync, backups |

### 4.1. Product Series / Editions

| Product Line | Characteristics | Notes |
|---|---|---|
| **Lindorm V1 / legacy** | Older generation labeled in Console | Do not assume New Edition features exist |
| **Lindorm (standard)** | Larger clusters, dedicated per-engine nodes, multiple storage tiers | Mid-to-large production workloads |
| **Lindorm New Edition** | Flexible specs with **Production** and **Test** types | Test has no SLA; Production enforces minimum node counts |
| **Lindorm AIGC Trial Edition** | AI evaluation tier per features | Not a production DB substitute |
| **Lindorm Tunnel Service** | Migration/sync data service | Not a standalone multi-model database |

**2026 documentation note:** Lindorm New Edition supports **vector and columnar** engines alongside wide table/time-series/search when provisioned, whereas standard Lindorm has a different support matrix. Overview pages may mention **file/streaming/AI engines** that aren't yet available in every region, series, or account.

For production projects, inspect **Lindorm Console → Commodity Type/Instance Type/Engines/Region** and version support tables before architecting; Test tiers carry zero production SLA.

## 5. When to Use Lindorm vs. RDS, Tair/Redis, OSS, or MongoDB?

Lindorm is a multi-model NoSQL database, **not another name for a Redis cache**. Match tools to workload:

| Data Shape | Typical Best Fit | When Lindorm Warrants Consideration |
|---|---|---|
| Orders, payments, FK/ACID multi-table transactions | **ApsaraDB RDS/PolarDB** | Supplementing read models/large history; never replace core transactions lacking semantics |
| Sessions, short-TTL tokens, hot counters | **Tair/Redis** | Rarely first choice for sub-millisecond in-memory caching |
| Multi-billion-row device/activity profiles | **LindormTable** | Large primary-key lookups, wide/sparse rows, TTL, versioning |
| High-frequency temp/CPU/network metrics | **LindormTSDB** | High ingest, tag/time filtering, rollups |
| Full-text content/logs with metadata | **LindormSearch** or OpenSearch | Already using LindormTable/TSDB and wanting integrated indexing |
| Large objects/images/videos | **OSS** | Lindorm file/object suits niche workloads; benchmark carefully |
| MongoDB-style JSON documents, nested updates | **MongoDB** | Only if access patterns cleanly map to wide-table/multi-model |
| RAG/embedding semantic search | **Lindorm Vector** or dedicated vector DB | Pairing Lindorm records directly with vector retrieval |
| Business event streams / message queues | **Managed RocketMQ/Kafka** | Only if streaming engine fits retention/API; doesn't automatically replicate all managed RocketMQ semantics |
| Heavy BI/analytics | **MaxCompute, Hologres, AnalyticDB** | LDPS/columnar when running compute close to Lindorm data |

### 5.1. Combining Multiple Services Safely

For instance, keep **RDS as the canonical order store**; emit change events into Lindorm for fast history/metadata lookups; use **Tair/Redis** for product/session caches; store images in **OSS**. Always clarify which system is the **source of truth**, which are **materialized read models**, and how backfills/retries handle sync lag.

Never design around the belief that "putting everything in one Lindorm instance removes the need for transactions, queues, backups, or synchronization."

## 6. LindormTable: Primary Key Design, Wide Rows, and Point Lookups

**LindormTable** excels at large row counts, flexible columns, and key/secondary-index queries. Design **from the questions your API must answer**, rather than porting a normalized relational schema expecting identical JOINs and transactions.

### 6.1. Device Profile Table Example

Suppose the system looks up a device by **`tenant_id + device_id`**, retrieves region/firmware/status, updates latest status, and searches `OFFLINE` devices via an index when needed.

~~~sql
-- Run via LindormTable SQL (lindorm-cli/JDBC).
CREATE TABLE IF NOT EXISTS device_profile (
  tenant_id   VARCHAR NOT NULL,
  device_id   VARCHAR NOT NULL,
  region      VARCHAR,
  firmware    VARCHAR,
  status      VARCHAR,
  updated_at  TIMESTAMP,
  PRIMARY KEY (tenant_id, device_id)
) WITH (COMPRESSION='ZSTD');

UPSERT INTO device_profile
  (tenant_id, device_id, region, firmware, status, updated_at)
VALUES
  ('shop-lab','dev-001','ap-southeast','2.3.1','ONLINE',
   '2026-11-29 09:00:00'),
  ('shop-lab','dev-002','ap-southeast','2.3.1','OFFLINE',
   '2026-11-29 09:00:05');

SELECT tenant_id, device_id, firmware, status
FROM device_profile
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

- **`PRIMARY KEY (tenant_id, device_id)`** uniquely identifies each row. Queries supplying full keys optimize cleanly compared to multi-partition scans.
- **`UPSERT`** inserts new rows or overwrites existing ones. Useful for idempotent ingestion, though late-arriving events overwrite newer state unless the app guards with versions/timestamps.
- **`COMPRESSION='ZSTD'`** is a version-supported LindormTable property; benchmark actual CPU/I/O and storage savings.
- Similar SQL syntax does not mean LindormSQL mirrors MySQL semantics (multi-table transactions, JOINs, constraints, isolation levels).

### 6.2. Choosing Partition/Primary Keys by Access Pattern

| Design | Advantage | Risk |
| --- | --- | --- |
| `tenant_id + device_id` | Clear tenant boundary lookups | Mega-tenants can create hotspots without finer partitioning |
| Global `device_id` | Direct ID lookups | Must enforce tenant authorization outside the key |
| `region + device_id` | Fast regional queries | Moving regions forces rewriting row identity |
| Increasing `event_time` | Easy chronological range scans | Monotonic key creates tail hotspots; per-device lookups struggle |
| `hash(device_id) + time` | Spreads write load evenly | Tenant-scoped filters/ranges become unnatural |

**Keys are more than column order in `CREATE TABLE`.** Verify engine partitioning/sharding, shard counts, request skew, and data growth. Never test 10 lab records and assume 100,000 records/sec will spread evenly.

### 6.3. `UPSERT` on Key Collisions

Per 2026 LindormSQL docs:

- **LindormTable**: can retain multiple cell/row versions per versioning settings; `SELECT` reads the latest version by default.
- **LindormTSDB**: rewriting the same primary key/timestamp overwrites old values and **does not retain historical versions** like wide tables.
- **`ON DUPLICATE KEY IGNORE/UPDATE/ERROR`** requires **`CONSISTENCY=strong`** and version support; `ERROR` requires a documented minimum version.
- Never copy MySQL unique/ON DUPLICATE assumptions into Lindorm without verifying exact docs.

To stop a stale 09:00 event from overwriting a 09:05 status, use **conditional updates** where engine/consistency supports them, or order ingestion upstream. If an immutable event log is needed, key rows by **`device_id + event_time + event_id`** and keep current status in a separate read-model table.

### 6.4. Sparse/Dynamic Columns, Versions, and Secondary Indexes

LindormTable supports **dynamic columns** (when configured), **TTLs, and multiple versions**. However:

- Never generate unbounded dynamic columns per request or per user.
- **`VERSIONS`** is not an immutable audit log; check TTL, backup, and delete semantics.
- **Secondary indexes** accelerate non-key filters at the cost of extra storage and write amplification.
- **SearchIndex** runs complex full-text and multi-dimensional filters in a separate engine with potential lag.
- Full table scans on online APIs rarely maintain stable p95 latency.

## 7. LindormTSDB: Time Series, Tags, Fields, and Timestamps

Time series fits continuous time-stamped streams: warehouse temperatures, vehicle power, CPU metrics, network stats, and sensor readings. Instead of indexing billions of rows in an RDBMS, use **LindormTSDB** for optimized ingestion, compression, time partitioning, and aggregations.

### 7.1. Measurement Model

| Column Role | Example | Purpose |
| --- | --- | --- |
| **Tag** | `region`, `device_id`, `sensor_type` | Identifies/groups series; indexed for filtering |
| **Timestamp** | `time` | Observation timestamp; drives time-partition pruning |
| **Field** | `temperature`, `humidity`, `voltage` | Measured values; typically not inverted-indexed like tags |

**Cardinality** is a major risk: putting a fresh UUID into a tag on every datapoint explodes the tag index. Tags should represent stable series dimensions (location, device ID). At tens of millions of devices, benchmark PK distribution, tag cardinality, and inverted-index memory.

### 7.2. Creating a Database with TTL and Hot/Cold Boundaries

~~~sql
-- LindormTSDB: ttl/cold_boundary/partition_interval are specified in DAYS.
CREATE DATABASE sensor_lab
WITH (ttl=60, cold_boundary=30, partition_interval=7);

-- Select database sensor_lab in client/session, then:
CREATE TABLE sensor (
  device_id VARCHAR TAG,
  region VARCHAR TAG,
  time TIMESTAMP,
  temperature DOUBLE,
  humidity DOUBLE,
  PRIMARY KEY(device_id)
);

UPSERT INTO sensor
  (device_id, region, time, temperature, humidity)
VALUES
  ('dev-001','ap-southeast','2026-11-29 09:00:00',27.1,61.0),
  ('dev-001','ap-southeast','2026-11-29 09:00:05',27.4,60.7),
  ('dev-002','ap-southeast','2026-11-29 09:00:00',29.1,55.2);

SELECT device_id, region, time, temperature
FROM sensor
WHERE device_id='dev-001'
  AND time >= '2026-11-29 09:00:00'
  AND time <  '2026-11-29 09:01:00';
~~~

**Preconditions:** Standard SQL `CREATE TABLE` in LindormTSDB requires supported versions (docs cite **3.4.32+**); some single-node/test instances restrict primary keys. Verify engine version, database context, time encoding, and client type first.

**Unit differences across engines:** TSDB database properties **`ttl`/`cold_boundary`** are in **days**; wide-table **`TTL='2592000'`** in docs is in **seconds**. Confusing units either deletes data way too early or prevents expiration altogether.

### 7.3. Partitioning and Query Patterns

TSDB docs list a default partition interval of **30 days**, often tuned down to **7 days** for heavy volumes. Time-bounded queries prune irrelevant partitions:

- Last-5-minute dashboard → tight tag/time filters return fast.
- 2-year raw 5-second query → huge scan cost; **downsample/rollup** instead.
- 100,000 new series/day → index memory climbs; lower tag cardinality.
- Changing `partition_interval` → generally affects **new partitions only**, without reorganizing old ones.
- Late-arriving old events → define late-arrival windows, deduplication, and active partition retention.

### 7.4. Timestamps and Timezones

Some LindormTSDB docs note **`TIMESTAMP`** defaults to **China Standard Time (UTC+8)** in certain string-parsing paths. Systems in Vietnam (UTC+7) easily drift by 1 hour when passing timezone-less timestamp strings. Safe practices:

1. Normalize event times at the source to **UTC** or explicit epoch milliseconds per API unit docs.
2. Set explicit timezones in JDBC/clients and queries.
3. Separate **`event_time`** (sensor measurement) from **`ingest_time`** (server receipt).
4. Test across day boundaries and out-of-order arrivals.
5. Define collision rules for identical `(device, timestamp)` points: overwrite or differentiate?

### 7.5. Downsampling and Retention

Example: keep **5-second** raw points for 14 days, **1-minute** rollups for 180 days, and daily aggregates for 3 years. Use **continuous queries/downsampling or ETL** per engine support and policy. Never treat raw time-series tables as eternal dumps just because disk looks cheap—every retention tier needs an owner.

## 8. LindormSearch and SearchIndex: Multi-Dimensional Queries

LindormSearch uses **inverted indexes** optimized for text and multi-field search. **SearchIndex** indexes wide-table rows so queries filter non-PK columns without scanning the whole table.

### 8.1. Synchronization Flow

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant WT as LindormTable
    participant WAL as Change WAL
    participant LTS as LTS
    participant IDX as LindormSearch
    participant USER as Search client
    APP->>WT: UPSERT row
    WT-->>APP: Ack
    WT->>WAL: Record mutation
    WAL-->>LTS: Incremental changes
    LTS->>IDX: Update search index
    USER->>IDX: Search by field/text
    IDX-->>USER: Documents (index freshness applies)
~~~

Under **eventual consistency**, search queries may miss **just-acknowledged writes**. Docs also mention certain **strong-consistency index** options performing synchronous writes when enabled; check version support and write-latency impacts carefully. Never assume search index freshness matches primary-key read-after-write.

### 8.2. Steps to Use SearchIndex

1. Enable **LindormTable**, **LindormSearch**, and **LTS** on a supported version/series.
2. Design the base table's primary key and searchable columns.
3. Explicitly map keywords, text analyzers, numerics, and dates—do not index every column by default.
4. Create the SearchIndex via LindormSQL/Shell or Console per version docs.
5. **Backfill:** for pre-existing table rows, run a full index build; incremental sync does not backfill old rows.
6. Monitor LTS task status, lag, retries/errors, and indexed document counts.
7. Test queries against expected results and cross-check with LindormTable.
8. Alert when index freshness breaches SLO.

Example query (valid only when optimizer/index supports it):

~~~sql
SELECT device_id, region, status
FROM device_profile
WHERE tenant_id='shop-lab'
  AND region='ap-southeast'
  AND status='OFFLINE'
LIMIT 100;
~~~

**Do not assume a query used SearchIndex just because the SQL succeeded.** Inspect execution plans/hints and index mappings; queries omitting primary-key filters fall back to expensive scans if the index isn't chosen.

### 8.3. Why Not Index Every Column?

Every indexed field adds storage, shards, compaction, and sync traffic. Rapidly mutating columns drive severe write amplification. Text fields require testing **analyzers, synonyms, Vietnamese handling, punctuation, case folding, pagination, and timeouts** for recall/relevance. Any PII placed in SearchIndex becomes a **separate sensitive data copy** needing matching access controls.

## 9. Vector, Columnar, Spatial, Streaming, and Compute in Lindorm

Extended engines combine storage with search/analytics, yet you must distinguish **engine capabilities** from **instance entitlements**.

### 9.1. Vector Retrieval

A support portal stores product guides and matches natural-language questions to relevant passages. A pipeline generates **embeddings**; Lindorm's vector engine stores, indexes, and runs approximate nearest-neighbor searches.

2026 vector docs cite typical prerequisites: **LindormTable 2.7.0+**, **LindormSearch 3.9.22.3+**, enabled **vector engine and SearchIndex**, and whitelisted client IPs. Supported indexes include **HNSW, FLAT, and IVFPQ** with **L2/IP/COSINE** distance depending on version.

~~~sql
-- Illustrative query ONLY after a matching vector index exists.
-- vector_column in knowledge_chunks must have an index with dims=4.
SELECT chunk_id, title
FROM knowledge_chunks
ORDER BY vector_distance(vector_column, '[0.1,0.2,0.3,0.4]')
LIMIT 5;
~~~

**Do not run without matching schema/indexes.** Vector dimensions must match your embedding model and index (e.g., 768, 1024, or 1536); quality depends on distance metrics, `recall@k`, index algorithm, chunking, filters, latency, and RAM. Semantic similarity does not guarantee factual accuracy or security—RAG still needs source verification and tenant isolation.

### 9.2. Columnar / OLAP

**Columnar engines** excel at wide aggregations scanning millions of rows across a few columns (e.g., regional/hourly revenue dashboards). Compare:

- **Wide table**: key lookups and metadata ingestion.
- **Time series**: timestamped points, tags/fields, windowed aggregations.
- **Columnar**: column-oriented scans/aggregates, partition pruning.
- **Compute/LDPS**: ETL, batch SQL/Spark, or OLAP resource groups.

Adding an engine does not magically turn unindexed `SELECT`s on a wide table into fast OLAP; data must be modeled/partitioned properly and compute nodes sized accordingly.

### 9.3. Spatial and Trajectories

**GanosBase** inside LindormTable handles spatio-temporal queries such as vehicles inside polygons, location histories, or geofence crossings. Standardize:

1. Coordinate reference systems, latitude/longitude, and axis order.
2. GPS jitter, out-of-order events, and timestamps/timezones.
3. Spatial/spatio-temporal indexes and bounded query windows.
4. Access control, retention, and PII masking on location histories.
5. Late geofence triggers and alert deduplication/idempotency.

Never store coordinates in plain text columns and run `LIKE` queries at scale instead of spatial indexes.

### 9.4. Streaming Engine and Message Brokers

**Lindorm Stream** exposes SQL or Kafka-compatible APIs per series/version. **LTS** handles migration/CDC/index sync. **Managed RocketMQ/Kafka** are dedicated messaging brokers. When workloads require **DLQs, consumer groups, strict ordering, exactly-once semantics, or long retention**, verify exact support—never assume "Kafka-compatible" implies 100% Kafka parity.

### 9.5. Lindorm Compute (LDPS)

**LDPS** runs Spark APIs and resource groups (e.g., MySQL-compatible OLAP SQL, Spark SQL ETL) per current editions. Use cases:

- Aggregating billions of rows into summary tables.
- Generating ML/AI features from time series and metadata.
- Moving/transforming data across engines or into data warehouses.
- Interactive analytics when columns, partitions, and compute are properly sized.

Elastic compute resource groups **incur separate hourly compute charges**. Cap concurrency, max resources, job timeouts, scan sizes, and benchmark cost per completed query.

## 10. Spring Boot, ECS/ACK Integration, and Connection Protocols

Lindorm exposes multiple protocols across **separate endpoints**. Hostnames, ports, and credentials differ between wide table, time series, search, compute, and file APIs. **Copy exact endpoints from the Console**—never guess hostnames or assume MySQL port 3306 works everywhere.

### 10.1. Protocol Matrix

| Service | Connection Method | Prerequisites |
|---|---|---|
| LindormTable | Lindorm SQL via JDBC / Go `database/sql` / Python DB-API | Matching driver and SQL endpoint |
| LindormTable | HBase API or HBase Shell | Version-matched HBase compatibility |
| LindormTable | Cassandra CQL / CQL Driver | CQL engine/interface enabled |
| LindormTable object-like | S3-compatible API | Lindorm's S3 interface—not an OSS bucket automatically |
| LindormTSDB | JDBC / `lindorm-cli` | Supported port, driver, and schema |
| LindormTSDB | HTTP POST SQL API | TSDB SQL endpoint, auth, TLS policy |
| LindormTSDB | OpenTSDB-compatible API | Metric/tag structure, retention |
| LindormSearch | SQL / Solr / Elasticsearch-compatible paths | Search engine and indexes enabled |
| LDPS | Spark SQL, JDBC/compute resource groups | Resource group and compute billing |
| LindormDFS | HDFS clients/FUSE | File engine enabled, permissions, endpoint |
| Stream engine | Kafka-compatible client or SQL | Stream engine activated and API limits checked |

### 10.2. Java/JDBC Example Connecting to LindormTSDB

Example using Java JDBC; add the Maven artifact/version specified by Lindorm docs:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class SensorReader {
    public static void main(String[] args) throws Exception {
        // Never hardcode real endpoints or passwords in source code.
        String url = System.getenv("LINDORM_TSDB_JDBC_URL");
        String user = System.getenv("LINDORM_USER");
        String password = System.getenv("LINDORM_PASSWORD");

        if (url == null || user == null || password == null) {
            throw new IllegalStateException("Missing Lindorm connection config");
        }
        String sql =
            "SELECT device_id, time, temperature FROM sensor " +
            "WHERE device_id = ? AND time >= ? AND time < ?";

        try (Connection conn = DriverManager.getConnection(url, user, password);
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, "dev-001");
            stmt.setString(2, "2026-11-29 09:00:00");
            stmt.setString(3, "2026-11-29 09:05:00");

            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    System.out.println(
                        rs.getString("device_id") + " " +
                        rs.getString("time") + " " +
                        rs.getDouble("temperature"));
                }
            }
        }
    }
}
~~~

**Conceptual example only:** omits connection pooling, retries, mTLS, timeouts, trace propagation, and driver-specific timezone mapping. In Spring Boot, use a supported DataSource/pool with **max connections, connect/query timeouts, and backoffs**. Never point Spring Data JPA/Hibernate at Lindorm assuming MySQL entity mappings and JOINs run identically.

### 10.3. HTTP SQL API for TSDB

Per 2026 docs, the **LindormTSDB HTTP SQL API** accepts **`POST` to `/api/v2/sql`**, e.g. on port **8242** per assigned endpoint. Body holds SQL and returns JSON; Basic Auth may be required. Placeholder example:

~~~bash
# Use only Console-provided endpoints over authorized networks.
# Set URL to https://... when the instance/proxy supports TLS.
# Never embed passwords in commands or logs.
curl --fail-with-body --connect-timeout 5 --max-time 20 \
  -X POST "$LINDORM_TSDB_HTTP_URL/api/v2/sql?database=sensor_lab" \
  -H "Content-Type: text/plain" \
  --data-binary "SELECT device_id, time, temperature FROM sensor LIMIT 5"
~~~

When auth is enabled, supply credentials via platform-approved mechanisms. **Avoid unencrypted public HTTP endpoints** for real accounts or data. Note docs state **single-node Lindorm instances do not support the HTTP SQL API**; use JDBC/CLI where appropriate.

### 10.4. Connecting from ECS/ACK Differs from a Laptop

- ECS/ACK clients in the **same VPC/region** on the whitelist use **private endpoints**, avoiding public exposure.
- External laptops require approved VPN/CEN/network gateways or ACL+TLS-secured public endpoints—never widen whitelists recklessly.
- Kubernetes Pod IPs, ENIs, and SNAT egress IPs can differ from node IPs; verify **actual egress source IPs** for your network plugin.
- RDS/OSS/MSE/ACR use **separate endpoints and permissions**; connecting to Lindorm proves nothing about access to peer services.
- Size connection pools carefully: HPA scaling 10→500 Pods at 100 connections each can overwhelm engines/proxies.

## 11. Multi-Model Ingestion and Sync with LTS

**Lindorm Tunnel Service (LTS)** handles **full migration, incremental sync, CDC, data-lake archiving, cross-cluster replication, and backup/restore** per version capabilities.

### 11.1. Reference Data Flow

~~~mermaid
flowchart LR
    RDS["RDS/MySQL\nsource of truth"] --> OUT["Outbox / CDC / event bus"]
    OUT --> ING["Ingestion workers\nvalidate, dedupe"]
    ING --> WT["LindormTable\nentity metadata"]
    ING --> TS["LindormTSDB\ntelemetry"]
    WT -->|"WAL + LTS"| IDX["LindormSearch\nsearch index"]
    WT -->|"LTS/compute"| OLAP["LDPS/columnar\nanalytics"]
    TS -->|"downsample/ETL"| OLAP
    WT --> BAK["Backup / external storage"]
    OBS["Lag, DLQ, validation metrics"] -.-> ING
    OBS -.-> IDX
~~~

**Do not force LTS onto every arrow.** RDS→Lindorm requires supported pipelines/connectors or ingestion services; LindormTable→LindormSearch relies on LTS/SearchIndex; time-series ingest can use JDBC/TSDB SDKs. Define clear data contracts per path.

### 11.2. Full Sync + Incremental Sync

When migrating from HBase or external sources:

1. Validate source/destination and network paths.
2. Check schema compatibility, character encodings, primary keys, and version semantics.
3. Run **full backfill** of historical data.
4. Stream **incremental CDC** for changes occurring during backfill.
5. Monitor **watermarks/lag**, idempotency, row counts, and sampled checksums.
6. Close discrepancies and run read-only verification queries on the target.
7. Cut over partial traffic while preserving a rollback window.
8. Shut down legacy sources/jobs only after stability is confirmed and approved.

**Important:** a job reporting `Completed` does not prove completeness if late events, skipped rows, or mapper bugs occurred. Run **data validation** on business keys, time windows, and aggregations—not just total GB.

### 11.3. Exactly-Once Doesn't Appear Automatically

RDS→outbox→queue→Lindorm paths typically deliver **at least once**; retries duplicate events unless guarded. Design:

- Events carrying **`event_id`, `source_version`, `tenant_id`, `occurred_at`**.
- Idempotent writes keyed deterministically.
- Per-entity/partition-key ordering where required.
- Deduplication/idempotency windows wide enough for retries and backfills.
- **Dead-letter/quarantine** queues for malformed schemas, bad timestamps, or security violations.
- Alerts on **lag, failed events, retry counts, and target row mismatches**.

If a record mutates multiple times within one second, order by monotonic event versions/sequences rather than second-resolution timestamps alone.

## 12. Hot–Cold Separation, TTL, and Data Lifecycle Policies

A major Lindorm advantage is separating **hot** data (frequently read/written) from **cold** data (rarely accessed history) with engine-level compression. However, **tiering does not delete data**, and TTL does not archive data to cold storage.

| Mechanism | Effect | When to Use |
|---|---|---|
| **TTL** | Expired data stops being served and is purged per policy | Only need 30/90-day retention |
| **Hot–cold boundary** | Aging data moves to cheaper storage tier yet remains queryable | Keep 2 years while only last 30 days need low latency |
| **COMPRESSION** | Compresses stored blocks to cut storage and disk I/O | Large datasets with good compression ratios |
| **Partition interval** | Splits time ranges into discrete partitions for pruning/lifecycle | Continuous time-series writes |
| **VERSIONS** | Retains multiple revisions per cell/row per wide-table rules | Need limited metadata revision history |
| **Downsampling** | Summarizes granular points into coarse aggregates | Long-term metrics not needing raw resolution |
| **Backup/Archive** | Recoverable copy against accidental deletion or disasters | Disaster recovery and compliance |

### 12.1. Hot/Cold Separation in LindormTable

Per LindormTable SQL docs, tables can set **`CHS`** (boundary in **seconds**) and **`CHS_L2`** targeting `COLD`:

~~~sql
-- Run only when cold/capacity storage is enabled on the instance.
CREATE TABLE telemetry_archive (
  tenant_id VARCHAR NOT NULL,
  event_id VARCHAR NOT NULL,
  created_at TIMESTAMP,
  payload VARCHAR,
  PRIMARY KEY (tenant_id, event_id)
) WITH (
  COMPRESSION='ZSTD',
  CHS='2592000',
  CHS_L2='storagetype=COLD'
);
~~~

This sets a 30-day boundary (2,592,000 seconds). By default, **row write timestamp** governs tiering; to tier by **`business event_time`**, use **`CHS_COLUMN`** on supported versions (column must be non-leading PK column of type BIGINT or TIMESTAMP).

**Version context:** timestamp-based and custom-column hot/cold tiering depend on version and storage type; SQL custom-time tiering requires **LindormTable 2.4.3+** per docs.

### 12.2. Tier Migration Is Not Instant at the Boundary

New rows land in the hot tier first; **compaction** moves aged rows to cold storage **asynchronously**. After changing boundaries, wait for compaction before expecting storage metrics to shift. Manual major compactions spike I/O and hurt latency—**never trigger them wholesale in production just to see immediate cost drops**.

**LindormTSDB** also offers database-level cold archiving; docs warn that data archived to cold storage in TSDB **cannot automatically move back to hot** the same way. Conversely, some LindormTable workflows allow cold→hot via policy changes and compaction. **Never assume identical behavior across both engines.**

### 12.3. Cold Storage Is Not Unlimited-Performance Storage

Cold/capacity storage lowers bills at the cost of noticeably slower **random reads and range scans** compared to hot tiers. When users pull a 2-year raw dashboard:

- Cold-heavy queries suffer higher p95 latency.
- Unbounded time ranges force heavy index/compute scans.
- Backfilling old timestamps triggers storage movement and compaction I/O contention.
- Updating a cold row can place a newer version back in hot storage.
- **TTL expiration still deletes data** rather than archiving it; backups are a separate layer.

**Example design:** keep raw sensor points 14 days hot, 180 days cold, and 1-minute aggregates for 2 years; decide **which engine holds aggregates**, configure downsampling, and verify compliance retention.

## 13. Multi-Model Consistency and Transaction Limits

In RDS/MySQL, apps rely on transactions to keep orders, payments, and inventory atomic. In Lindorm, **never assume distributed ACID transactions span LindormTable, TSDB, SearchIndex, and Vector engines** simply because they reside in one instance.

### 13.1. Boundaries to Verify

| Boundary | Issue | Application Mitigation |
|---|---|---|
| App → LindormTable | `UPSERT` times out yet write succeeded | Idempotent retries, post-timeout verification |
| LindormTable → SearchIndex | Index lag / eventual consistency | Read-after-write via primary key or verified consistency options |
| RDS → event → Lindorm | At-least-once delivery with delay | Outbox/CDC, deduplication, watermarks |
| TSDB → rollup | Downsample lags live points | Display `as-of` timestamp/freshness on dashboards |
| Lindorm → OSS backup | Backup point/sync lag | Measure RPO/RTO via restore drills |
| Multi-zone/cross-region | Failover/replication lag | Verify data consistency contracts |

**Never declare an ACKed `UPSERT` synced everywhere**: indexes and materialized views can still lag behind. Define per-endpoint contracts:

- **Strong read of current profile** → direct primary-key lookup.
- **Exploratory search** → tolerate index lag within an explicit SLO.
- **Dashboard reports** → surface snapshot timestamps and freshness.
- **Order transactions** → commit in RDS/PolarDB first, update read models asynchronously.

### 13.2. Data Consistency Flow

~~~mermaid
flowchart TB
    TX["RDS order transaction\ncommit"] --> OUT["Outbox event"]
    OUT --> QUEUE["Event bus / queue"]
    QUEUE --> PROJ["Projector: idempotent"]
    PROJ --> WT["LindormTable read model"]
    WT --> LTS["LTS incremental indexing"]
    LTS --> IDX["LindormSearch"]
    API["Customer API"] -->|"Order confirmed"| TX
    QUERY["History/search API"] -->|"Eventually consistent"| IDX
    QUERY -->|"Specific ID read"| WT
~~~

Handle failures between RDS commit and event publishing using outboxes, retries, or CDC. When read models lag, display a pending/syncing state—never let a user place a duplicate purchase just because the search index hasn't caught up.

## 14. Instance Creation: Region, Network, Engines, Storage, and Permissions

### 14.1. Pre-Creation Checklist

| Component | Decision | If Wrong |
|---|---|---|
| Account/billing | Pay-as-you-go or subscription; budget owner | Immediate billing post-creation |
| Region/zone | Near ECS/ACK and RDS/OSS | High RTT, cross-region fees, missing engines |
| Product series | Lindorm, Lindorm New Edition, trial/legacy | Missing desired engines or SLAs |
| Type | **Production** vs. **Test** | Test carries zero SLA |
| Engines | Table, TSDB, Search, LTS, Compute, Vector | Missing capabilities or paying for idle engines |
| Nodes/specs | CPU/RAM per engine, node counts, quotas | High p99, OOM/throttling, or bloated costs |
| Storage | Standard/Performance/Capacity/ESSD per series | Mismatched price/latency |
| VPC/vSwitch | Same region/network as ECS/ACK with free IPs | App unreachable over private endpoint |
| Whitelist | Strict client CIDRs/IPs only | Timeouts/403 or excessive exposure |
| TLS/TDE | Supported in-transit/at-rest encryption | Data exposure risk |
| Identity | RAM role for cloud control; DB/engine user for app | Over-privileged apps or login failures |
| Observability | Metrics/logs/alerts, backup policies | Blind to lag, disk, or capacity |
| DR | Multi-zone, backup/restore, cross-region if needed | Data loss during outages |
| Cleanup | Who owns teardown of lab resources | Abandoned instances keep billing |

### 14.2. High-Level Console Steps

1. Open **Alibaba Cloud Lindorm Console → Instances → Create**.
2. Choose **region/zone, product series/instance type, billing**, reviewing supported capabilities.
3. Choose **VPC and vSwitch**; co-locate with ECS/ACK privately to minimize public exposure.
4. Select only needed **engines**, node counts, and initial capacity sizing.
5. Select storage type and capacity; never assume non-disruptive storage-type switches later.
6. Review pricing/limits and confirm budget ownership before provisioning.
7. Wait for Running state; copy exact SQL/TSDB/Search endpoints from **Cluster Management/Endpoints**.
8. Configure accounts/whitelists, verify networking, and connect via appropriate clients.
9. Create demo tables, ingest synthetic data, verify metrics and permissions.
10. Set up backups/DR/alerts before production; monitor bills and utilization.

**Never treat tutorial sample hostnames as real endpoints.** Endpoints vary by engine, plan, region, and private/public proxy setup.

### 14.3. Whitelists and VPC

Lindorm 2026 docs state instances block external traffic by default and require **client IP whitelists**. For ECS in the same VPC, whitelist private IPs; for ACK with ENI/Pod networking, verify actual egress IPs. Never set **`0.0.0.0/0`** to fix connectivity errors—if public access is active, that opens the instance to the entire Internet.

Verify layer by layer:

- **VPC/routing:** client routes cleanly to the Lindorm endpoint.
- **Whitelist:** actual egress source IP/CIDR is permitted.
- **Security Groups/ACLs:** outbound/inbound rules align.
- **Engine endpoint/port:** matches LindormTable SQL vs. TSDB HTTP/SQL.
- **Authentication:** valid username/password and DB/table permissions.
- **TLS/CA:** client truststore, hostname verification, policy compliance.
- **Latency/timeouts:** NAT/VPN/CEN hops, DNS, and pool timeouts.

## 15. Security and Identity Management

### 15.1. Three Independent Permission Layers

1. **RAM/IAM cloud administration:** create/edit/release Lindorm instances, buy storage/nodes, manage whitelists/billing.
2. **Database/engine permissions:** execute SQL, read/write scoped tables/indexes/namespaces (`READ`/`WRITE`/`ADMIN`/`TRASH` in LindormSQL).
3. **Workload identity and secret management:** Spring Boot/ACK or ETL jobs fetch DB credentials via secret manager/STS—never inherit cloud admin rights just to query a table.

A RAM role that can view Lindorm instances **is not automatically a SQL user** with table access. Conversely, a DB user with `SELECT` cannot release cloud instances.

### 15.2. Networking and Encryption

- Enable **SSL/TLS** where supported by engine/proxy; install CAs and verify hostnames.
- Lindorm offers **TDE** (certain capabilities marked beta in docs); verify engine/edition support, KMS key lifecycles, and fees.
- When backing up to **OSS**, keep buckets private with encryption, retention, and audits—never grant public-read.
- Keep AccessKeys, passwords, DB tokens, and sensitive vector data out of source code, Dockerfiles, image layers, and logs.
- Search indexes, vector indexes, and backups **are all data copies**: apply matching deletion, retention, and privacy policies.
- Enable logs/audits/ActionTrail where available; assign owners and credential rotation schedules.

### 15.3. Tenant Isolation and Sensitive Data

Multi-tenant APIs must inject **`tenant_id`** into every query and permission boundary. Never concatenate raw user input into SQL or search expressions. In Spring Boot:

- Extract tenant identity from verified auth context—never trust unvalidated request body fields.
- Use prepared statements or safe parameterized query builders.
- Bound page sizes, time windows, query complexity, and regex/full-text wildcards.
- Enforce per-tenant rate limits, quotas, and audit logs.
- Never leak stack traces, DB endpoints, or internal tenant keys to clients.

**Vector search is no exception:** if Tenants A and B share an index, similarity queries must apply **tenant filters** properly per index strategy, or semantic search can return another tenant's chunks.

## 16. Backups, HA, Multi-Zone, and DR

Lindorm runs on shared distributed storage and supports **multi-zone** deployments under product terms. Yet HA (surviving node/zone loss) never replaces backups (recovering from accidental `DELETE`s, destructive ops, or logical corruption).

### 16.1. Risks to Protect Against

| Risk | Mechanism to Evaluate | Verification |
|---|---|---|
| Single node failure | Engine replication/HA | Recovery speed and p95 latency |
| Zone outage | Multi-zone deployment if available | Replica placement, failover switches |
| Accidental table drop | Backup/restore | Verified restore point prior to `DELETE` |
| App bug corrupts rows | Point-in-time or selective recovery per support | Events/audits identify clean target |
| Search index corruption | Rebuild/backfill from primary data | LTS lag, index completeness |
| Cross-engine skew | Per-pipeline consistent snapshots/watermarks | Verify business invariants |
| Region outage | Cross-region replication/backups & app DR | RPO/RTO drills |
| Compromised credentials | Least privilege, audits, isolated backups | Restrict delete rights and verify recoverability |

### 16.2. LTS Backups and Restores via OSS

Lindorm docs cover backup/restore for **LindormTable**, storing periodic full backups plus incremental syncs into **Alibaba Cloud OSS** via data ecosystem/LTS tools. However:

- Enabling backups on **LindormTable** does **not automatically back up TSDB, Search, Vector, Stream, and LDPS**; verify per-engine/task scope.
- A completed backup job does not prove restore works without drills.
- Actual retention and RPO depend on sync frequency/lag and healthy storage.
- Secure OSS buckets/keys/permissions/regions properly.
- Rebuildable indexes should not act as primary backups.
- For cross-region recovery, confirm supported restore targets and components needing rebuild.

### 16.3. Multi-Engine DR Model

~~~mermaid
flowchart LR
    APP["ACK/ECS application Region A"] --> WT["LindormTable primary"]
    APP --> TS["LindormTSDB primary"]
    WT --> LTS["LTS backup/sync"]
    TS --> POLICY["Per-engine backup/replication policy"]
    LTS --> OSS["OSS/private backup storage"]
    POLICY --> OSS
    OSS --> REC["Conditional Region B restore"]
    REC --> VERIFY["Business validation"]
    VERIFY --> CUT["Controlled app cutover"]
~~~

**Never assume wide-table and TSDB snapshots capture the exact same instant.** Workflows may need **event watermarks or source transaction IDs** to resynchronize post-DR; read models can rebuild once canonical sources survive.

### 16.4. Safe Restore Runbook

1. Classify incident (lost index, dropped table, lost instance, region outage).
2. Select the backup set/replication point covering affected engines.
3. Spin up an **isolated restore environment** with explicit budget and permissions.
4. Validate schemas, row counts, sampled checksums, time-series windows, and tenant boundaries.
5. Rebuild indexes/compute outputs as needed.
6. Reconcile mutations occurring after the restore timestamp before pointing live traffic.
7. Measure RTO/RPO from the drill and verify app SLOs and dependencies.
8. Cut over endpoints/traffic only post-approval; retain rollback targets and clean up carefully.

## 17. Lindorm Billing: Nodes, Storage, Compute, and Add-On Services

Lindorm **does not cost zero when engines sit idle**. Depending on series/edition and billing mode, charges cover **fixed fees, node types, node memory, storage, compute resource groups, LTS, backups, and data transfer**. Check **Lindorm Console/Billing Management** for your active region/account.

### 17.1. Billable Items per 2026 Billing Docs

| Item | Billing Basis / Questions to Ask | Cost Control |
|---|---|---|
| **Fixed fee** | Master/control node management | Check per series |
| **Node type fee** | Engine instance specs and node counts | Right-size, isolate workloads, benchmark |
| **Node memory fee** | GiB RAM per node/engine type | Track cache, GC, memory utilization |
| **Storage fee** | Storage tier and provisioned or used GB per model | Align hot/cold/TTL/compression to needs |
| **Compute engine elasticity** | Actual LDPS/OLAP/ETL usage, often hourly | Resource group quotas, job timeouts/caps |
| **LTS** | Enabled node specs/engines and sync tasks | Enable only needed pipelines |
| **LTS backup storage** | Backup volume by series | Retention/backup lifecycles |
| **Capacity/cold storage** | Cheaper tier than hot, trading off latency | Tune boundary to actual queries |
| **Public/network egress** | Cross-region/VPC access and data transfer | Co-locate with apps on private networks |
| **Monitoring/SLS/OSS** | External observability/log/backup services | Sampling, retention, quotas |
| **Dependent resources** | ACK/ECS/ALB/NAT/OSS/queues driving ingest/reads | Separate cost centers |

**Pay-as-you-go** fits labs or variable loads, whereas **subscription** fits steady production clusters with commitment discounts. Stopping ECS/ACK apps does not stop Lindorm billing; Lindorm nodes/storage keep accruing fees.

### 17.2. Reference Cost Model

\[
C_{\mathrm{total}} =
C_{\mathrm{fixed}} +
C_{\mathrm{nodes}} +
C_{\mathrm{storage}} +
C_{\mathrm{compute}} +
C_{\mathrm{LTS/backup}} +
C_{\mathrm{network/observability}}
\]

**Not an official unit-price formula**: multiply each term by actual rates for your region, series, storage class, billing cycle, and entitlements.

To compare **RDS + Redis + Elasticsearch + TSDB** against **Lindorm**, build a TCO table covering **cloud bills**, **sync pipeline spend**, **ops staffing**, **incident impact**, and **latency/correctness fit**. Multi-model only pays off when net value outweighs added coupling and lock-in.

### 17.3. Hypothetical Quantitative Example

Suppose 10 TB/year of telemetry splits into 10% hot (1 TB) and 90% cold (9 TB), ignoring compression and index overhead:

- Hypothetical hot rate: **$0.10 USD/GB-month**.
- Hypothetical cold rate: **$0.025 USD/GB-month**.
- Using 1 TB = 1,000 GB for illustration.

| Approach | Illustrative Storage Fee |
|---|---|
| All hot: 10,000 × $0.10 | **$1,000 USD/month** |
| Tiered: 1,000 × $0.10 + 9,000 × $0.025 | **$325 USD/month** |
| Theoretical savings | **$675 USD/month** |

This is a **hypothetical exercise**, not a Lindorm quote. Real bills add node fees, index/WAL overhead, replication, compression, backups, cold-read compute, and retention. If dashboards constantly scan all 9 TB of cold data, compute and latency penalties can wipe out storage savings.

### 17.4. Set Guardrails

- Budget alerts across **engine nodes, compute groups, LTS tasks, storage, and OSS backups**.
- Job concurrency, runtime, and scan-byte quotas for ETL.
- Storage forecasts from daily ingest, compression, TTL, and growth.
- Enforce `LIMIT` and time bounds on API query templates to prevent unbounded scans.
- Separate testing from production by series and budget owner.
- Post-lab, **release pay-as-you-go lab instances** when authorized and check lingering OSS/LTS/backup fees.

## 18. Capacity Planning and Multi-Engine Benchmarking

### 18.1. Minimum Metrics Set

| Engine | Metrics to Measure | Common Risks |
|---|---|---|
| LindormTable | p50/p95/p99 read/write latency, QPS, scanned bytes, hotspots, shard sizes | Key skew, scans, compaction |
| LindormTSDB | Samples/sec, active series, tag cardinality, query ranges, compression | Index bloat, unbounded time scans |
| LindormSearch | Search p95, index QPS, shard counts, heap, index lag | Overloaded search or stale reads |
| LTS | Backfill progress, incremental lag, retries/errors, sync throughput | Lagging backfills, duplicates |
| Vector | `recall@k`, topK, QPS, index memory/build, update freshness | Poor recall or oversized index |
| Columnar/LDPS | Resource group CPU/memory, scanned bytes, query duration, failed tasks | ETL resource contention, high bills |
| LindormDFS | Hot/cold bytes, disk usage, IOPS, tier moves, compaction | Slow cold reads, full disks |
| Network | TCP connect RTT, retransmits, DNS, whitelists | Timeouts despite healthy app |
| Business | Success rates, dashboard freshness, orders/telemetry parity | Cross-source data drift |

Never run one 10-row `SELECT` to size production. Use a workload generator mirroring **realistic scale and skew** (hot keys, fan-outs, event timestamps, tag counts), measuring before and after tuning.

### 18.2. Benchmarks Must Separate Ingest and Read Workloads

Phased benchmark plan:

1. **Baseline:** write 100,000 synthetic rows across 1,000 devices; measure write p95 and engine utilization.
2. **Key lookup:** read 10,000 realistic IDs; track p99 and cache hits.
3. **Time-range query:** filter 5 min / 1 hr / 7 days; compare CPU/I/O.
4. **Concurrent search:** run text/filter searches while LTS ingests to measure index lag.
5. **Backfill:** load 1 million older records; measure query latency impact.
6. **Compaction/tiering:** monitor impact while aging rows transition from hot to cold.
7. **Single-engine scale:** add nodes only to the bottlenecked engine (if budgeted) and compare.
8. **Sandbox failure test:** pause/timeout an ingest worker; verify retries and reconciliation.

Run only quota-safe tests in **sandbox**—never stress-test production deliberately.

### 18.3. Size by Queries, Not Just Bytes

Two 10 TB datasets have vastly different footprints:

- 10 TB key lookups, 90% cold, clear retention → fits tiering cleanly.
- 10 TB with 1 million full-history searches/minute → needs heavy search/compute/index capacity.
- 10 TB with 100 million unique tags → TSDB inverted index bottlenecks.
- 10 TB of large binary blobs → move blobs to OSS instead of cramming rows.

Start sizing from **queries, throughput, latency, cardinality, retention, freshness, and DR**, then pick engine specs.

## 19. Observability, Alerting, and Troubleshooting

### 19.1. Operations Dashboard

Monitor both Lindorm engines and **consuming applications**:

- **Service health:** Running status, healthy engine nodes, error/restart rates.
- **Latency:** p50/p95/p99 for SQL GET/UPSERT, TSDB queries, and search.
- **Storage:** hot/cold bytes, growth rate, compaction queues, quotas.
- **Data movement:** LTS lag, full-sync failures, indexed doc counts.
- **Availability:** connect errors, whitelist/SSL failures, DNS, VPC.
- **Business integrity:** valid event counts, latest timestamps, RDS mismatch rate, tenant isolation.
- **Cost:** node/compute/backup bills, spotting idle instances still accruing fees.

### 19.2. Common Error Matrix

| Symptom | Likely Cause | Diagnostic Check |
|---|---|---|
| Cannot connect to engine | Client IP missing from whitelist / wrong VPC | Check VPC routes, egress IP, whitelist |
| Connection refused/timeout | Wrong endpoint/port, SG/network block, engine disabled | Verify Console endpoints and engine status |
| Authentication failed | Bad username/password or missing DB permissions | Verify user roles, secret rotation |
| SQL syntax error | Unsupported MySQL syntax or older engine version | Check Lindorm SQL/TSDB syntax + version |
| TSDB `CREATE TABLE` primary key error | Single-node instance limit | Check instance type/version and schema |
| Rows overwritten unexpectedly | `UPSERT` key collision, late-arriving events | Enforce keys, version policies, idempotency |
| Search misses freshly written row | LTS index lag / eventual consistency | Inspect LTS metrics; fall back to primary-key read |
| Search missing historical data | Full backfill never ran or bad mapper | Check index build tasks, counts/checksums |
| Query RPS plunges | Unfiltered scan, hotspot, compaction | Inspect execution plans, shard distribution |
| TSDB memory climbs | Excessive tag cardinality | Audit series cardinality and tag design |
| Data vanishes after days | Wrong TTL unit configured | Verify DB/row TTL units and retention |
| Cold queries run very slowly | Over-broad time range, cold tier I/O | Tighten query windows, partitions, compute |
| Poor vector search quality | Mismatched dimensions/index/metric or bad embeddings | Verify index schema and `recall@k` |
| Java app queries slow | Exhausted pools, missing timeouts, retry storms | Inspect connections, saturation, traces |
| Billed despite zero queries | Nodes/storage remain provisioned | Audit billing and active instance inventory |
| Index rebuild fails | LTS disabled/under-provisioned or bad mapping | Check task logs and engine capacity |
| DR restore misses data | Backup excluded some engines | Check backup scope, watermarks, RPO |

### 19.3. Effective Investigation Order

1. Confirm **instance ID, region, series, engine, version, and endpoint**.
2. Check engine/node health, VPC/DNS/whitelists/auth.
3. Inspect **query pattern, key, filters/time range**, execution plan, and results.
4. If search is stale, check the wide table source first, then LTS lag/backfills.
5. If TSDB timestamps look off, check **timezone, timestamp units, partitions, and TTL**.
6. If latency climbs, inspect engine CPU/memory, cache, compaction, storage tiers, and concurrency.
7. If bills climb, break down **nodes/storage/LTS/compute/backups** to isolate drivers.
8. Fix one layer at a time, re-benchmark, and log the change record.

**Never respond to timeouts by opening the whole whitelist, disabling TLS, dropping indexes, or blindly adding nodes everywhere.** That risks breaches or runaway spend without curing root causes.

## 20. Migration, Source Backups, and Rollback Plans

### 20.1. Source Systems and Approaches

| Source | Migration Path | Risks to Evaluate |
|---|---|---|
| Self-managed HBase cluster | LTS full + incremental migration to LindormTable | Versions/column families, timestamp/version semantics |
| OpenTSDB/TSDB metrics | API/batch ingestion into LindormTSDB | Tag cardinality, timezones, downsampling |
| RDS/MySQL | CDC/event projection or ETL to Lindorm | Transactional truth vs. read model; no cross-DB atomicity |
| Elasticsearch/Solr indexes | Reindex from canonical data source | Different analyzers/schemas/scoring |
| HDFS/large files | Supported HDFS-compatible interfaces/LTS/compute | File semantics, permissions, consistency |
| Kafka time-series | Streaming ingestion/consumer code | Duplicates, ordering, late events |
| Embeddings/vector stores | Re-embed/reindex or migrate vectors per format | Model versions/dimensions, recall, index builds |

### 20.2. Cutover Runbook

~~~mermaid
flowchart TD
    INV["Inventory schema, queries, IAM,\nRPO/RTO & source of truth"] --> DESIGN["Design keys, TTL,\nindexes and engine specs"]
    DESIGN --> BACK["Full migration / backfill"]
    BACK --> INC["Incremental sync\nwith lag monitoring"]
    INC --> VALID{"Counts, checksums,\nqueries, SLOs met?"}
    VALID -->|No| FIX["Repair mapping / retry\nno production cutover"]
    FIX --> INC
    VALID -->|Yes| CAN["Canary read traffic"]
    CAN --> CHK{"Errors, latency,\nfreshness met?"}
    CHK -->|No| BACKOUT["Rollback client reads\nto existing source"]
    CHK -->|Yes| MOVE["Progressive cutover"]
    MOVE --> AUD["Monitor and retain rollback window"]
~~~

**Sequences to avoid:** deleting the source simply because LTS shows `Completed` without data validation, or routing live production to an unbackfilled index. When switching write ownership, formalize **write authority, dual-write conflicts, reconciliation**, and sync deprecation timing.

### 20.3. Lock-In and API Compatibility

Lindorm supports compatible HBase, CQL, S3, OpenTSDB, Solr, Kafka, and Spark interfaces. **Compatible never means 100% binary/behavioral parity**: version-specific functions, search analyzers, streaming semantics, error codes, isolation, and performance still differ. Run integration/contract tests on critical queries prior to migrating.

To keep future switching costs lower:

- Wrap storage/engines behind application adapters.
- Keep business data contracts separate from Lindorm-specific SQL hints.
- Store schemas, event formats, and index definitions in version control.
- Maintain independent exports/backups per requirements.
- Track engine/SDK versions and test upgrades.
- Document exit/rollback strategies in Architecture Decision Records.

## 21. Hands-On Lab: LindormTable + LindormTSDB for Warehouse Sensors

**Goal:** Use synthetic data to build a wide-table metadata table and TSDB measurements, compare queries, test key-collision upserts, and explain when SearchIndex is needed. Enabling Search/Vector/Compute is optional since those engines add separate fees.

### 21.1. Safety Rules and Scope

- Use **only an Alibaba Cloud sandbox** authorized for Lindorm or an assigned **Test** instance—never touch production.
- Check **product series, region, version, VPC, nodes/storage, and budget**. **Test** tiers carry zero production SLA.
- Ensure **ECS/ACK/laptop** has authorized network paths, whitelisted client IP, and a scoped SQL account.
- Use dummy IDs **`shop-lab`/`dev-001`/`dev-002`** only; never send customer data or real GPS coordinates.
- Use a compatible **`lindorm-cli`/JDBC client**. Without resource permissions, complete the lab on paper with expected results.
- Never open **public endpoints / `0.0.0.0/0`** to finish the lab.
- Never enable extra Vector/Search/LTS/Compute engines for mandatory steps; optional parts require separate approval and budgeting.

### Part A — Design

1. Sketch **Spring Boot on ACK → LindormTable/TSDB**; if RDS is present, keep RDS as the transactional source of truth.
2. List query patterns: lookup one device, read 60-second series, find all `OFFLINE` devices.
3. Propose wide-table primary keys and TSDB tags/fields; explain required indexes.
4. Define 60-day telemetry TTL and 30-day cold boundary in **days**, plus production raw/rollup policy.
5. Define completion checks: 2 devices in wide table, 3 points in TSDB, accurate lookup and time range, zero leaked credentials.
6. Document resources and budget: Table/TSDB node counts, types, storage, backups, monitoring.

**Deliverable:** dataflow diagram, schema table, query-to-index map, and cost checklist.

### Part B — Create Wide Table in Lab Database

Once verified on the right LindormTable endpoint/engine/version/permissions:

~~~sql
-- Execute ONLY inside an approved lab schema/namespace.
CREATE TABLE IF NOT EXISTS device_profile_lab (
  tenant_id VARCHAR NOT NULL,
  device_id VARCHAR NOT NULL,
  region VARCHAR,
  firmware VARCHAR,
  status VARCHAR,
  PRIMARY KEY(tenant_id, device_id)
);

UPSERT INTO device_profile_lab
  (tenant_id, device_id, region, firmware, status)
VALUES
  ('shop-lab', 'dev-001', 'ap-southeast', '2.3.1', 'ONLINE'),
  ('shop-lab', 'dev-002', 'ap-southeast', '2.3.1', 'OFFLINE');

SELECT tenant_id, device_id, status
FROM device_profile_lab
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

**Expected:** one row for `dev-001`, status `ONLINE`. If `CREATE TABLE` syntax varies by engine version, check your instance's **`CREATE TABLE` reference** rather than guessing DDLs on shared databases.

### Part C — Test Upsert Key Collision

~~~sql
-- Update only one lab row.
UPSERT INTO device_profile_lab
  (tenant_id, device_id, region, firmware, status)
VALUES
  ('shop-lab', 'dev-001', 'ap-southeast', '2.3.2', 'MAINTENANCE');

SELECT device_id, firmware, status
FROM device_profile_lab
WHERE tenant_id='shop-lab' AND device_id='dev-001';
~~~

**Expected:** reading the latest version shows firmware `2.3.2` and `MAINTENANCE`. Discuss why late-arriving old events can overwrite newer ones and why real systems need **`source_version`** and conditional updates. Do not assume the older version vanished completely if wide-table `VERSIONS` retention is active.

### Part D — Create Time-Series Database and Table

Run inside the LindormTSDB context only:

~~~sql
-- TTL=60 days, cold_boundary=30 days, partition_interval=7 days.
CREATE DATABASE sensor_lab_009
WITH (ttl=60, cold_boundary=30, partition_interval=7);

-- Select sensor_lab_009 in client, then:
CREATE TABLE sensor_009 (
  device_id VARCHAR TAG,
  region VARCHAR TAG,
  time TIMESTAMP,
  temperature DOUBLE,
  humidity DOUBLE,
  PRIMARY KEY(device_id)
);

INSERT INTO sensor_009
  (device_id, region, time, temperature, humidity)
VALUES
  ('dev-001','ap-southeast','2026-11-29 09:00:00',27.1,61.0),
  ('dev-001','ap-southeast','2026-11-29 09:00:05',27.4,60.7),
  ('dev-002','ap-southeast','2026-11-29 09:00:00',29.1,55.2);

SELECT device_id, time, temperature
FROM sensor_009
WHERE device_id='dev-001'
  AND time >= '2026-11-29 09:00:00'
  AND time <  '2026-11-29 09:01:00';
~~~

**Expected:** two datapoints for `dev-001`. Cross-check returned timestamps against your driver's timezone handling. If a single-node test engine restricts `PRIMARY KEY` or the HTTP SQL API, adapt to the instance's supported path or complete on paper—never upgrade a lab to a paid production tier solely for one feature.

### Part E — Multi-Dimensional Search Test (Optional)

Only if your sandbox already includes **LindormSearch + LTS + SearchIndex**:

1. Inspect existing index mappings and verify no sensitive data exists.
2. Index **`region`/`status`** on the lab table per version docs.
3. For pre-populated tables, run a **full index build** first and watch LTS task/lag.
4. Query `OFFLINE` devices and compare against LindormTable.
5. `UPSERT` `dev-002` to `ONLINE` and observe **the delay before disappearing from search results** under eventual consistency.
6. Record expected/observed freshness and design an app key-read fallback.

Without SearchIndex enabled, **never run huge full-table scans as a substitute**: analyze the query plan on lab data and explain the needed index instead.

### Part F — Safe Negative Testing

| Simulated Scenario | Takeaway | Safe Action |
|---|---|---|
| Client IP omitted from whitelist | Connection timeout/refused | Inspect config, whitelist minimal IP with approval |
| Wrong TSDB endpoint | Protocol/port error | Copy from Console—never guess hostnames |
| TSDB query without time range | Risk of multi-partition scan | Enforce time windows and `LIMIT` |
| Random trace ID placed in a tag | Tag cardinality explodes | Move to field or event index |
| Old event overwrites same key | Latest value regresses | Add version/ordering controls |
| Search queried right after `UPSERT` | Eventual consistency misses row | Measure LTS lag, use primary-key fallback |
| Using `TTL 60` thinking it means 60 seconds | Data purged on wrong schedule | Check exact unit before applying |
| Cold boundary shorter than hot query window | Slow dashboards | Align time ranges with storage tiers |
| Vector query with mismatched dimensions | Query/index rejected or wrong results | Match embedding model and index dimensions |

Never deliberately **delete shared data, stop nodes, or alter production policies** during labs.

### Part G — Cleanup and Cost Reconciliation

1. Save query results, p95 metrics, and schemas with accounts/endpoints/passwords redacted.
2. Stop ingest/test clients and confirm no other users rely on the lab resources.
3. Drop **only your authorized lab tables/databases** post-audit (note `DELETE`/`DROP` destroys data).
4. If lab-specific SearchIndex/LTS jobs were created, stop jobs and remove indexes cleanly without touching shared tasks.
5. If a **dedicated pay-as-you-go Lindorm instance** was created, verify owner/quotas and release per permissions.
6. Check for lingering charges: OSS backups, LTS, public networking, metrics/logs, unattached assets.
7. Compare actual billing against initial estimates.

**Passing criteria:** 2 device profiles read cleanly, 3 sensor points written and queried by time window, `UPSERT`/idempotency explained, proper index selection explained, VPC/permissions verified, and clean teardown with zero impact on peers.

## 22. Real-World Architectural Scenarios

### 22.1. Cold-Chain and Delivery IoT

**Context:** 100,000 sensors send temperature/humidity every 10 seconds; dashboards inspect the last hour while QA audits temperature breaches over 18 months.

- LindormTSDB stores raw points and aggregates; carefully govern series/tags/cardinality.
- LindormTable holds **device metadata, firmware, owners, and threshold configs**.
- Search/Indexes locate **devices by region/status** for multi-dimensional queries.
- LDPS/analytics generates historical reports; cold tier retains raw readings per policy.
- RDS remains authoritative for **orders, contracts, and payments**.
- Alert events dispatch via queues/Function Compute/workers with idempotency to stop duplicate alerts.

**Risks:** clock/GPS skew, tag cardinality, write bursts, accidental sensor deletion, and alert SLA breaches during queue lag.

### 22.2. Product Catalog and Full-Text Search

**Context:** E-commerce manages 200 million product/event metadata records needing key lookups, tag/region search, and semantic embedding search.

- LindormTable holds key-based product metadata/read models.
- LindormSearch serves filters/full-text, indexing only needed fields.
- Vector engine (edition-dependent) runs embedding retrieval when provisioned.
- Canonical product/price data remains in RDS or a designated master catalog.
- Price updates tolerate/monitor search lag; checkout verifies canonical prices rather than charging from an unsynced index.

**Risks:** sync errors leaving stale results, mismatched embedding models, missing vector tenant filters, and rising index spend with SKU growth.

### 22.3. Long-Term Security Logs

**Context:** Billions of app/security events rarely queried old, yet needed for forensics months later.

- LindormTable or Search engine stores/indexes per use case with explicit TTLs/compliance.
- Keep 7–30 days hot for active triage and move older logs to cold tiers per policy.
- Use LTS/LDPS for ETL/archival; strictly audit data-view permissions.
- Forensic evidence needs **tamper-proof/compliant storage**—never treat Lindorm TTLs/indexes as automatic WORM archiving.

**Risks:** plaintext credentials in logs, PII inside search indexes, and costly full cold-tier scans.

### 22.4. When Should You Avoid Lindorm?

A startup with a few thousand users, well-served OLTP on RDS MySQL, high Redis hit rates, and minimal time-series/search volume **usually does not need** a Lindorm cluster. Adding a multi-model cluster increases spend and operational load. Shortlist Lindorm only when **clear query, throughput, or retention bottlenecks** exceed existing tools, then benchmark on representative data.

## 23. Self-Assessment Questions

1. Is Lindorm an in-memory Redis equivalent or a multi-model NoSQL database?
2. Why doesn't multi-model automatically create distributed ACID transactions across RDS, LindormTable, and SearchIndex?
3. What role does LindormDFS play in the architecture?
4. How do Lindorm Tunnel Service and Streaming Engine differ in purpose?
5. When should you pick LindormTable over LindormTSDB?
6. Why does primary key design strongly govern query latency and hotspots?
7. What does `UPSERT` on LindormTable do when the primary key already exists?
8. Does wide-table versioning equal an immutable audit log?
9. Per 2026 docs, what are the prerequisites for `ON DUPLICATE KEY` in LindormTable?
10. How do tags and fields differ for indexing in LindormTSDB?
11. Why shouldn't a fresh UUID per measurement be stored as a tag?
12. Do TSDB database TTLs and wide-table TTL attributes share the same time unit?
13. How does `cold_boundary` differ from TTL?
14. Why doesn't aged data immediately move to cold storage the second it crosses the boundary?
15. Is cold storage well suited for frequent low-p99 scan queries?
16. Why might SearchIndex miss a row immediately after `UPSERT`?
17. What extra step indexes rows written before the SearchIndex was created?
18. If `SELECT ... WHERE region/status` executes cleanly, does that prove it used SearchIndex?
19. When is Vector Engine appropriate, and why must dimensions match the embedding model?
20. Why are some engines available only on Lindorm New Edition or specific versions?
21. What role should RDS retain when an app has both order transactions and sensor histories?
22. Why must Spring Boot on ACK verify VPC, whitelists, and separate credentials?
23. How must backup/DR scopes be differentiated across LindormTable vs. TSDB/Search?
24. Does LTS reporting `Completed` prove all data migrated completely?
25. Which fees continue accruing when a Lindorm instance stays Running at zero traffic?
26. Why doesn't adopting multi-model automatically cut total architecture cost?
27. Which metrics measure search index consistency/freshness?
28. Should a `Test` tier instance (lacking production SLA) run production checkout?
29. If an 09:00 event arrives after an 09:05 event, how should the app handle it?
30. What checks are required before releasing a lab Lindorm instance?

**Answer guide:** (1) multi-model NoSQL database; (2) each engine has separate consistency/pipelines; (3) shared distributed storage layer; (4) LTS handles migration/CDC/sync while Stream processes event streams; (5) metadata/wide rows vs. timestamped measurements; (6) sharding/routing/hotspots; (7) inserts or updates cell versions per semantics; (8) no; (9) strong consistency and supported version; (10) tags are indexed, fields normally aren't; (11) index cardinality explosion; (12) no—days vs. seconds; (13) tier movement vs. expiration/deletion; (14) async compaction; (15) must benchmark, usually slower than hot; (16) LTS lag/eventual consistency; (17) full backfill/index build; (18) not without inspecting execution plan; (19) similarity/RAG, dims must align; (20) series/entitlement/compatibility; (21) OLTP source of truth; (22) independent network and DB/engine auth layers; (23) never assume one engine's backup covers all engines; (24) requires validation/watermarks; (25) node/storage/fixed/LTS/backup fees; (26) indexes/compute/ops still bill; (27) lag, indexed counts, mismatches; (28) no; (29) version checks/conditional updates/idempotency; (30) ownership, backup/retention, active jobs, spend, and consumers.

## 24. Official Alibaba Cloud Documentation

Sources below support the examples and feature checks, reflecting **2026** product docs; **APIs, pricing, regions, engine versions, product series, and Console UIs may evolve**, so verify in your environment before production rollout.

### 24.1. Overview and Series

- [What is Lindorm?](https://www.alibabacloud.com/help/en/lindorm/product-overview/product-introduction-overview) — multi-model definition, LindormDFS, engines, and architecture.
- [Choose Lindorm engines](https://www.alibabacloud.com/help/en/lindorm/product-overview/select-data-engines) — wide table, time series, search, compute, and streaming.
- [Lindorm product series](https://www.alibabacloud.com/help/en/lindorm/product-overview/series) — Lindorm standard, New Edition Production/Test, supported engines.
- [Connect to Lindorm instance](https://www.alibabacloud.com/help/en/lindorm/getting-started/connect-to-an-instance) — protocols, clients, and per-engine endpoints.
- [Create a Lindorm instance](https://www.alibabacloud.com/help/en/lindorm/getting-started/create-an-instance) — region, engines, VPC, storage, and accounts.

### 24.2. Wide Table and TSDB

- [Lindorm CREATE TABLE](https://www.alibabacloud.com/help/en/lindorm/developer-reference/the-create-table) — schemas, PKs, TTLs, compression, and version requirements.
- [Lindorm UPSERT](https://www.alibabacloud.com/help/en/lindorm/developer-reference/upsert) — key collisions, overwrites, and versioning.
- [LindormTable SQL drivers](https://www.alibabacloud.com/help/en/lindorm/user-guide/introduction-to-supported-sdks-in-sql) — Java JDBC, Go, and Python DB-API.
- [LindormTSDB data modeling](https://www.alibabacloud.com/help/en/lindorm/user-guide/data-modeling) — tags, fields, time partitions, TTL, cold boundaries.
- [LindormTSDB time-series modeling](https://www.alibabacloud.com/help/en/lindorm/user-guide/time-series-data-modeling) — key/tag cardinality, SQL examples.
- [LindormTSDB JDBC](https://www.alibabacloud.com/help/en/lindorm/user-guide/use-the-jdbc-driver-for-lindorm-to-connect-to-and-use-lindormtsdb) — Java driver and connectivity.
- [TSDB HTTP SQL API](https://www.alibabacloud.com/help/en/lindorm/user-guide/http-sql-api-user-guide) — POST SQL endpoint/port and instance limits.

### 24.3. Search, Vector, Tiering, and LTS

- [Enable SearchIndex](https://www.alibabacloud.com/help/en/lindorm/user-guide/enable-the-search-index-feature) — LindormSearch and LTS prerequisites.
- [SearchIndex properties and consistency](https://www.alibabacloud.com/help/en/lindorm/user-guide/deep-parsing-lindorm-search-index-searchindex-properties) — WAL, index sync, and consistency.
- [Build full data indexes](https://www.alibabacloud.com/help/en/lindorm/user-guide/build-indexes-to-complete-full-data-synchronization) — backfilling historical rows.
- [Vector retrieval](https://www.alibabacloud.com/help/en/lindorm/user-guide/vector-search) — engine prerequisites, HNSW/IVFPQ, `vector_distance`.
- [Hot/cold data separation](https://www.alibabacloud.com/help/en/lindorm/user-guide/set-hot-and-cold-separation) — supported engines and tiering mechanisms.
- [LindormTable timestamp-based tiering](https://www.alibabacloud.com/help/en/lindorm/user-guide/timestamp-cold-separation) — `CHS`, `CHS_L2`, compaction, and latency.
- [Custom-time-column tiering](https://www.alibabacloud.com/help/en/lindorm/user-guide/use-self-defined-time-column-to-separate-data) — `CHS_COLUMN` and version requirements.
- [Hot/cold separation FAQ](https://www.alibabacloud.com/help/en/lindorm/user-guide/common-issues) — compaction timing and tier transitions.
- [Lindorm Tunnel Service overview](https://www.alibabacloud.com/help/en/lindorm/user-guide/bds-introduction) — full/incremental migration, CDC, backup/restore.

### 24.4. Security, Pricing, and Data Lifecycle

- [Lindorm whitelist](https://www.alibabacloud.com/help/en/lindorm/user-guide/set-up-a-whitelist) — client IPs, VPC, and default-deny posture.
- [Lindorm data security](https://www.alibabacloud.com/help/en/lindorm/security-and-compliance/data-security-of-lindorm) — SSL, TDE, backup/restore, and multi-zone.
- [Lindorm billing overview](https://www.alibabacloud.com/help/en/lindorm/product-overview/billing-information) — fixed/node/storage/compute/LTS fees.
- [Lindorm create/release](https://www.alibabacloud.com/help/en/lindorm/user-guide/create-and-release-instances) — IAM, VPC, and releasing instances.
- [Lindorm capacity storage](https://www.alibabacloud.com/help/en/lindorm/user-guide/introduction-to-capacity-cloud-storage) — cold tiers and performance trade-offs.

**Conclusion:** Lindorm fits organizations with **diverse data models, massive scale, or specialized queries** wanting wide-table, time-series, search, and vector/compute engines in one ecosystem. Success never comes from turning on every engine possible, but from **picking engines per query pattern, designing primary keys/tags cleanly, enforcing index-freshness SLOs, setting clear tiering/TTLs, securing VPC/RAM, drilling backups, and governing total cost**. For financial transactions or orders needing strict relational integrity, RDS typically stays the canonical source while Lindorm serves specialized read, historical, and analytical models alongside it.
