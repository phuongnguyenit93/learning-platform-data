# Roles of Apache Arrow, DataFusion, Parquet, and Object Storage

> **Chapter:** InfluxDB 3 Engine  
> **Scope:** Understand the four foundational components of InfluxDB 3: Arrow as the in-memory columnar format and interchange protocol; DataFusion for query execution; Parquet as the on-disk columnar storage format in the Parquet storage engine; and object storage for durable data persistence and capacity scaling. This lesson also distinguishes the Parquet engine in InfluxDB 3 Core/older Enterprise from Enterprise's upgraded storage engine introduced in 3.11+.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of Apache Arrow, Apache DataFusion, Apache Parquet, and object storage.
2. Explain why Arrow is well suited for intermediate in-memory data and transferring results across processes/languages.
3. Describe DataFusion as a query engine built on Arrow that executes SQL/InfluxQL through planning, optimization, and execution.
4. Understand how Parquet organizes data into row groups, column chunks, and pages, and why this format suits analytical storage.
5. Explain that object storage holds data files and the necessary metadata/objects, while the catalog manages schemas and partition locations.
6. Trace the write path, WAL, query availability, persistence, compaction, and cache in InfluxDB 3 Core.
7. Trace the read path from the catalog/object storage through DataFusion to Arrow results.
8. Distinguish InfluxDB 3 Core, which always uses Parquet, from InfluxDB 3 Enterprise, which has an upgraded storage engine from 3.11+.
9. Recognize object store consistency requirements and common operational pitfalls.

## 2. Big Picture: Four Components, Four Roles

InfluxDB 3 is built in Rust on top of Apache Arrow and Apache DataFusion. In the Parquet storage engine architecture, data is stored as Parquet files in object storage; at query time, DataFusion uses Arrow to process columnar data batches.

| Component | Primary role | Question it answers |
|---|---|---|
| **Apache Arrow** | Standard for in-memory columnar data representation and data exchange | How are columns/records represented so multiple libraries can process them efficiently? |
| **Apache DataFusion** | Query planning, optimization, and execution engine | How is a SQL/InfluxQL query turned into read, filter, join, and aggregate operations? |
| **Apache Parquet** | Columnar data file format with encoding and compression | How is historical data organized on disk/object storage for selective reads? |
| **Object storage** | Durable, scalable object storage infrastructure | Where are data files and objects supporting the catalog/WAL kept? |

These components complement one another without replacing one another:

- Arrow is not a query engine and is not by default InfluxDB's historical file format.
- DataFusion is not a long-term data store; it executes queries over data sources.
- Parquet is not a query language and does not process SQL on its own.
- Object storage does not understand measurements, fields, or SQL; InfluxDB manages schemas, partitions, and how objects are read/written.

### 2.1. Conceptual Architecture Diagram

~~~mermaid
flowchart TB
    W["Telegraf / SDK / Producer"] --> L["Line protocol / Write API"]
    L --> V["Validate + write buffer"]
    V --> WAL["WAL on object storage"]
    WAL --> R["Queryable buffer / recent data"]
    R --> P["Persistence + compaction"]
    P --> PQ["Parquet files"]
    PQ --> OBJ["Object storage"]
    OBJ --> CAT["Catalog: schema + partition locations"]
    Q["SQL / InfluxQL query"] --> DF["DataFusion: plan + optimize + execute"]
    CAT --> DF
    R --> DF
    OBJ --> DF
    DF --> AR["Arrow RecordBatches"]
    AR --> OUT["Arrow Flight / client / query result"]
~~~

This is a conceptual diagram of the data path in the Parquet storage engine. Concrete implementation components and catalog placement differ among Core, Enterprise, and Clustered/Cloud services; later sections distinguish these differences.

## 3. Apache Arrow: In-Memory Columnar Format

Apache Arrow is a language-independent, in-memory columnar data standard. It defines schemas, data types, array layouts, and how data is exchanged using Arrow IPC. Libraries in Rust, Python, Java, C++, and many other languages can operate on the same data representation.

### 3.1. Why Is an In-Memory Columnar Format Needed?

Suppose a query returns 1 million measurement points with these columns:

| time | device_id | temperature_c | humidity_pct |
|---|---|---:|---:|
| 10:00:00 | s17 | 28.6 | 61.5 |
| 10:00:01 | s17 | 28.7 | 61.4 |
| 10:00:02 | s17 | 28.8 | 61.2 |

If represented row-by-row, computing the average temperature must iterate through each record and access its temperature field. With columnar representation, the values of **temperature_c** reside in a contiguous array by column. The engine can process a batch of same-typed values using vectorized operations.

Arrow provides:

- **Columnar arrays:** data for a single column is represented as a typed array.
- **Schema:** column names, data types, nullability, and metadata.
- **RecordBatch:** a slice of data consisting of multiple arrays with the same row count.
- **RecordBatchReader/stream:** a way to read or transfer batches sequentially rather than forcing the entire result to be loaded at once.
- **Arrow IPC:** a protocol for serializing schemas and record batches to transfer across processes or over a network.

### 3.2. RecordBatch Is a Key Interchange Unit

A RecordBatch has a shared schema and columns with the same number of elements:

~~~text
Schema:
  time: timestamp[ns]
  device_id: utf8
  temperature_c: float64
  humidity_pct: float64

RecordBatch:
  time            [10:00:00, 10:00:01, 10:00:02]
  device_id       [s17, s17, s17]
  temperature_c   [28.6, 28.7, 28.8]
  humidity_pct    [61.5, 61.4, 61.2]
~~~

A RecordBatch is a finite chunk of data. A large result can be emitted as multiple RecordBatches. This enables streaming processing pipelines, reduces the need to hold the entire result in RAM, and supports parallelization.

### 3.3. Arrow Helps Reduce Data Conversion Overhead

When the query engine, client library, and analytics tools all support Arrow, data can be handed off using standard schemas and buffers instead of each component converting through its own tabular structure. Arrow IPC/Flight supports batch data transfer; in-process memory-sharing APIs can reduce copying when the implementation supports it.

"Zero-copy" should not be understood to mean every data path performs no copying at all. Reading Parquet still requires reading, decoding, and converting the needed columns into a processable representation; filtering, casting, sorting, or aggregating can also allocate new buffers/results.

### 3.4. Arrow in the InfluxDB 3 Result Path

InfluxDB 3 Core supports client libraries and Flight clients using the Flight+gRPC protocol to run SQL or InfluxQL and receive results in the Arrow in-memory format. With certain v1-compatible HTTP APIs, InfluxQL can return JSON instead of Arrow.

Example result flow:

1. The client sends a SQL query via a Flight request.
2. InfluxDB executes the query.
3. The server sends the schema that applies to the stream.
4. The server sends RecordBatches containing the results.
5. The client reads batches sequentially and can convert them into a pyarrow.Table, a DataFrame, or process chunk-by-chunk depending on the library.

This is useful for analytics pipelines and applications that need to process large datasets in Python/Rust/Java without parsing a huge JSON payload into individual objects.

## 4. Apache DataFusion: Query Engine

Apache DataFusion is a query engine written in Rust that uses Arrow as its in-memory data format. DataFusion provides SQL, a DataFrame API, an optimizer, and a vectorized, multithreaded, streaming execution engine; it supports reading Parquet along with other data sources.

In InfluxDB 3, the Querier uses DataFusion to execute SQL and InfluxQL. InfluxData extends DataFusion with capabilities specific to time-series data.

### 4.1. What Does DataFusion Do?

A query such as:

~~~sql
SELECT
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY device_id;
~~~

is processed through conceptual stages:

1. **Parse:** parses SQL syntax into a query structure.
2. **Logical planning:** resolves tables, columns, expressions, filters, groupings, and aggregates.
3. **Optimization:** simplifies expressions, pushes filters/projections closer to the source, and chooses suitable distribution and execution strategies.
4. **Physical planning:** creates concrete execution nodes such as scan, filter, aggregate, and repartition.
5. **Execution:** reads batches, applies expressions, aggregates, and emits results.

### 4.2. Logical Plan and Physical Plan

The logical plan describes the meaning of the query:

~~~text
Projection: device_id, AVG(temperature_c)
  Aggregate: groupBy=[device_id]
    Filter: time >= ... AND site = 'hcm'
      TableScan: factory_metrics
~~~

The physical plan describes the steps the engine intends to run:

~~~text
ProjectionExec
  AggregateExec: Final
    RepartitionExec: Hash(device_id)
      AggregateExec: Partial
        ParquetExec: projection=[time, site, device_id, temperature_c]
~~~

This is an illustrative example, not fixed output across every release. The actual plan depends on the product, data, partitions, optimizer, and ingest state.

### 4.3. Why Is DataFusion Suitable for Time-Series Workloads?

- **Column projection:** reads only the columns the query needs.
- **Predicate pushdown:** pushes filter conditions down to the scan when the source supports it.
- **Vectorized execution:** evaluates expressions over arrays/batches rather than row-by-row in an application loop.
- **Parallel execution:** splits scans/aggregates across partitions when appropriate.
- **Streaming:** passes batches between operators to avoid holding the entire input in memory.
- **Query optimizer:** orders and transforms plans to reduce intermediate data and processing cost.

These capabilities do not guarantee every query will be fast. An overly wide time range, unselective filters, high-cardinality joins, or sorting a large dataset can still consume significant I/O, CPU, and memory.

### 4.4. DataFusion Is Not a Storage Engine

DataFusion knows how to plan and execute queries over table providers/data sources. In InfluxDB 3, the InfluxDB-specific storage and catalog layer determines which partitions/objects hold data, how newly ingested batches are read, and how persisted data is handled.

Therefore:

- DataFusion does not decide a bucket's retention policy on its own.
- DataFusion is not where Parquet files are stored long-term.
- DataFusion does not replace the catalog or compactor.
- DataFusion is not an independent database installed alongside InfluxDB; it is an integrated query engine component inside InfluxDB 3.

## 5. Apache Parquet: Columnar File Format for Storage

Parquet is a columnar data file format optimized for storage and analytical reads. In InfluxDB 3's Parquet storage engine, data points are persisted as Parquet files in object storage.

Parquet and Arrow both use a columnar model but serve different stages:

| Characteristic | Arrow | Parquet |
|---|---|---|
| Primary purpose | In-memory data processing and exchange | Data storage on disk/object storage |
| Representation | Arrays and RecordBatches | Files, row groups, column chunks, pages |
| Compression/encoding | Optimized for in-memory operations; can use dictionary/run-end encoding | Many encodings and compressions to reduce storage size |
| Access | Read/write arrays and batches in applications | Read metadata then read only needed column chunks/pages |
| Lifecycle | Query execution, intermediate results, client transport | Persistence, compaction, long-term storage, interchange |

Arrow and Parquet complement each other: Parquet files are read/decoded into arrays/RecordBatches for the engine to process in memory.

### 5.1. Parquet File Structure

A Parquet file has a hierarchical structure:

~~~text
Parquet file
├── File metadata / schema
├── Row group 0
│   ├── Column chunk: time
│   │   ├── Page 0
│   │   └── Page 1
│   ├── Column chunk: device_id
│   └── Column chunk: temperature_c
├── Row group 1
│   ├── Column chunk: time
│   ├── Column chunk: device_id
│   └── Column chunk: temperature_c
└── Footer metadata
~~~

- **Row group:** a horizontal grouping of rows. Each row group has one column chunk per column.
- **Column chunk:** the data region for a single column within a row group; chunks of a column are stored contiguously in the file.
- **Page:** a smaller unit of data inside a column chunk that can be encoded and compressed.
- **File metadata/footer:** contains the schema and offsets of column chunks/row groups so the reader can locate the parts to read.

### 5.2. Why Does Columnar Storage Reduce I/O?

Suppose a table has 80 fields, but a dashboard only needs `time`, `device_id`, and `temperature_c`. The reader can inspect metadata to locate the corresponding column chunks, then skip unneeded columns.

If the query also has time/tag predicates, min/max statistics or row group/page metadata can allow the reader to skip regions that cannot contain matching results. Actual pruning depends on file layout, statistics, predicates, engine, and version.

Parquet also supports type-specific encoding/compression. This reduces stored bytes and I/O; in exchange, when a query reads data, the required pages still must be decompressed/decoded before processing in Arrow.

### 5.3. Role of Compaction

A partition can accumulate many small Parquet files during ingest. The compactor merges and optimizes files/partitions, compresses data, reorganizes the layout, and updates file locations in the catalog.

Compaction helps:

- Reduce the number of small files that must be opened during queries.
- Produce data layouts favorable for scanning and compression.
- Remove expired or deleted data according to product mechanisms.
- Improve storage layout consistency.

Compaction is background work that incurs CPU, memory, and I/O costs. If the compactor cannot keep up with ingest, file counts and overlapping regions can grow, forcing queries to spend extra work opening, merging, or deduplicating files.

## 6. Object Storage: Durable Data Store

Object storage stores data as objects identified by keys in a bucket/container. InfluxDB 3 can use:

- Amazon S3.
- Google Cloud Storage.
- Azure Blob Storage.
- MinIO via S3-compatible API.
- Local filesystem/file object store in certain deployment configurations.

Object storage decouples data capacity from the local disk of query/ingest nodes. It supports capacity scaling, sharing data across nodes, and using cloud storage tiers suited to operations.

### 6.1. What Does Object Storage Contain?

In the Parquet storage engine, object storage can contain:

- Parquet files holding persisted time-series data.
- WAL objects or objects related to durability of recent data.
- Catalog metadata/log objects depending on the product.
- Objects supporting compaction and storage state.

Not every object is Parquet. WAL and catalog metadata serve different roles from analytical data files.

### 6.2. Object Store and Catalog Are Two Different Concepts

The **object store** holds the bytes of objects. The **catalog** holds metadata so InfluxDB knows:

- Which databases/tables exist.
- Schemas and columns/data types.
- Which partitions contain data by time.
- Which files/objects belong to a partition and need to be read in a query.
- Data locations after compaction or migration.

The catalog does not replace data in object storage; nor does object storage understand schemas/measurements without InfluxDB's metadata and logic.

The specific catalog architecture depends on the product. For example, Clustered documentation describes a Catalog store as a PostgreSQL-compatible relational database paired with a Catalog service to cache/manage access. InfluxDB 3 Core has its own object store requirements, where the object store is the source of truth for catalog state. Do not apply Clustered's catalog model to every Core or Enterprise deployment.

### 6.3. Object Store Consistency Requirements in InfluxDB 3 Core

Core documentation specifies that the object store must provide at least these semantics:

1. **Strong read-after-write:** a GET immediately following a successful PUT must see the newly written object.
2. **Strong list-after-write:** a LIST immediately following a successful PUT must include the newly created key.
3. **Conditional PUT / PUT-if-not-exists:** concurrent creations of the same key must be serialized; one succeeds while the other receives AlreadyExists.

These semantics are especially important for catalog log writes. An eventual-consistent object store that does not meet them can cause catalog split-brain, stale reads on node startup, or unexpected node status warnings.

Do not choose an object storage backend merely because it supports an S3 API. Verify the backend's actual semantics, consistency configuration, versioning/retention, and backup procedures against the product's documentation.

## 7. Write Path in InfluxDB 3 Core: From Write Request to Parquet

InfluxDB 3 Core durability documentation describes the following write stages. The intervals below are **current defaults in Core documentation** and may change by configuration and release:

### 7.1. Validation and Write Buffer

1. A producer sends points via the write API/line protocol.
2. InfluxDB validates syntax, schema, and data types.
3. Valid data is placed into the in-memory write buffer.
4. Invalid or schema-incompatible points are rejected according to the write API response.

If configured with **no_sync=true**, the server can return write acknowledgement before data is persisted to the WAL; this is a latency vs. durability trade-off. With the default **no_sync=false**, the response waits for WAL persistence per Core guidance.

### 7.2. WAL Persistence

By Core documentation defaults, the write buffer is flushed to the Write-Ahead Log (WAL) roughly every second. The WAL is persisted in object storage to protect data during service interruptions.

The WAL is a durable log of recent writes, not yet compacted Parquet files for long-term analytical storage.

### 7.3. Query Availability

After WAL persistence completes, data is placed into the queryable buffer so queries can read it. By Core documentation defaults, the server keeps up to roughly 900 WAL files (roughly equivalent to 15 minutes of data) in the buffer.

This explains why queries can see newly ingested data before it is written out as Parquet files.

### 7.4. Persistence to Parquet

By current defaults, roughly every 10 minutes, InfluxDB 3 Core persists older data from the queryable buffer into Parquet files in object storage; the most recent data (default roughly 5 minutes) remains in memory.

Converting data to Parquet uses the memory pool configured for encoding/persistence. Write-heavy workloads need sufficient memory for ingest, queries, and persistence.

### 7.5. Parquet Cache

Newly persisted Parquet files can be cached in memory. Queries reading recent data again can be served from cache, reducing object storage accesses.

Simplified diagram:

~~~mermaid
flowchart LR
    A["Write request"] --> B["Validate + memory buffer"]
    B --> C["WAL flush (default ~1s)"]
    C --> D["Queryable buffer"]
    D --> E["Queries can read recent data"]
    D --> F["Parquet persistence (default ~10m)"]
    F --> G["Object storage"]
    G --> H["Parquet cache"]
    H --> I["Repeated queries read faster"]
~~~

Do not treat the 1-second/10-minute/5-minute intervals as SLA commitments or fixed constants. They are defaults in Core documentation and must be verified against actual configuration and version.

## 8. Read Path: From SQL/InfluxQL to Arrow RecordBatches

In the Parquet storage engine architecture, a query typically flows through these steps:

1. The client sends SQL or InfluxQL to the query endpoint/Flight service.
2. The Querier uses DataFusion to parse and build a logical/physical plan.
3. The catalog supplies schemas and partition locations matching the table/time range.
4. The query reads recent data from the ingester/queryable buffer so unpersisted data is not missed.
5. The query reads Parquet files from object storage or cache.
6. DataFusion executes scan, projection, filter, aggregate, join, sort, and other operators.
7. InfluxDB merges the required data sources and handles deduplication on overlaps according to engine semantics.
8. Results are streamed as Arrow RecordBatches for Flight clients; other HTTP interfaces may return other formats such as JSON.

### 8.1. Projection and Predicates Avoid Unnecessary Reads

Example:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm';
~~~

The query requests only three columns and a specific time range/tag. DataFusion and the Parquet reader can leverage projection/filter pushdown together with file metadata to reduce the number of columns, row groups, or pages read if the plan and file layout support it.

Conversely, **SELECT \*** on a wide table can force the reader to fetch many unneeded column chunks. An overly broad time range increases the number of partitions/files potentially inspected.

### 8.2. Why Must Queries Inspect Both Recent Data and Persisted Data?

If only Parquet were read, newly ingested points might not appear yet because they still reside in the WAL/queryable buffer. If only the buffer were read, persisted history would be missing.

The Querier must coordinate recent data and persisted files to return consistent results. When sources have overlapping time ranges, the engine may need to merge/deduplicate by series key and timestamp rules.

## 9. Why Do Arrow, DataFusion, Parquet, and Object Storage Work Well Together?

| Problem | Component solving it | Mechanism |
|---|---|---|
| Processing many values of the same type efficiently | Arrow | Columnar Arrays/RecordBatches conducive to vectorized processing |
| Executing SQL/InfluxQL | DataFusion | Parses, optimizes, plans, and runs operators |
| Storing history space-efficiently | Parquet | Column chunks, encoding, compression, and metadata |
| Scaling capacity and sharing data | Object storage | Stores objects independently of a query node's local disk |
| Locating relevant files/partitions | Catalog | Schema, partitions, and object locations |
| Optimizing files post-ingest | Compactor | Merges/encodes/compresses and updates the catalog |

A query may need only a single column from a few partitions. DataFusion builds the plan; the catalog identifies the partitions; the Parquet reader fetches the needed column chunks from object storage; data is decoded into Arrow batches; DataFusion runs aggregates/filters; and the client receives results over Arrow Flight or the appropriate API.

## 10. Product and Version Boundaries: Parquet Is No Longer the Only Format in Every InfluxDB 3 Edition

This point must be verified before reading logs, inspecting object storage, or planning a migration.

### 10.1. InfluxDB 3 Core

Per current documentation, InfluxDB 3 Core **always writes and stores data using the Parquet storage engine**. Core does not include Enterprise's upgraded storage engine.

Therefore, with Core:

- Arrow is the in-memory/transport data representation.
- DataFusion is the query engine.
- Parquet is the storage file format.
- Object storage or local file object store holds objects per configuration.

### 10.2. InfluxDB 3 Enterprise from 3.11+

Per current release notes and storage engine guide:

- New Enterprise clusters from 3.11+ use the upgraded storage engine by default.
- Clusters started on 3.10 or earlier remain on the Parquet engine until an explicit storage engine upgrade is run.
- The upgrade flag is **--upgrade-pacha-tree**; the corresponding environment variable is **INFLUXDB3_UPGRADE_PACHA_TREE**.
- The older **--use-pacha-tree** flag is deprecated.

The upgraded storage engine uses a new columnar file format **.pt**, sorted by column-family key, series key, and timestamp. It includes column families to group related fields; a query needing only one family can avoid reading other families.

Example line protocol assigning fields to families:

~~~text
metrics,host=sA cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=sA mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
~~~

In this example, **cpu** and **mem** are column family names; the part after **::** is the field name. When a query reads only fields in the **mem** family, the storage engine can read only the corresponding family block.

### 10.3. Upgrading from Parquet to the Upgraded Engine

For an older Enterprise cluster, when running the upgrade:

1. The cluster detects existing Parquet data and enters hybrid mode.
2. Parquet data is read through a conversion pipeline and converted to .pt.
3. The compactor integrates converted data into the new storage.
4. Queries during hybrid mode perform merged reads across both Parquet and .pt.
5. Once migration finishes, the cluster transitions to the upgraded storage engine.

During hybrid mode, if the same series key and timestamp conflict, data from the upgraded storage layer takes precedence per Enterprise documentation.

Upgrading requires additional CPU and memory during conversion. Test in staging and back up the catalog before upgrading production. Do not run the upgrade command ad hoc during a lesson or on a live cluster without a migration and rollback plan.

### 10.4. Quick Distinction Table

| Component | Core | New Enterprise cluster 3.11+ | Older Enterprise 3.10 or lower |
|---|---|---|---|
| Query engine | DataFusion | DataFusion | DataFusion |
| In-memory/transport | Arrow | Arrow | Arrow |
| Storage engine | Parquet | Upgraded storage engine | Parquet until upgraded |
| Primary data files | .parquet | .pt | .parquet |
| Column families | Not part of Core's Parquet engine | Yes | Not part of the legacy Parquet engine |
| Object storage | Configurable per Core | Yes | Yes |

Cloud/Clustered products have their own deployment architectures and documentation. Do not infer the storage engine solely from the name "InfluxDB 3"; verify the exact product, server version, and upgrade state.

## 11. Object Storage: Operational Advantages and Trade-Offs

### 11.1. Advantages

- **Decouples capacity from compute:** query nodes do not need to hold full history on local disk.
- **Capacity scaling:** S3/GCS/Azure Blob can scale storage without replacing node drives.
- **Sharing across nodes:** multiple queriers/ingesters can access the object store depending on product architecture.
- **Analytics integration:** Parquet is an open format readable by many analytics tools outside InfluxDB when schema/metadata are interpreted properly.
- **Cost optimization:** historical data can reside on appropriate object storage tiers while cache retains frequently accessed data.

### 11.2. Trade-Offs

- Object open/read latency can be higher than local memory/disk cache.
- Large numbers of small files increase file-open and metadata overhead.
- Compaction consumes CPU, memory, and I/O.
- Object storage must satisfy consistency semantics required by the product.
- Misconfigured credentials, buckets, regions, or endpoints cause writes/reads to fail.
- Request, bandwidth, and egress costs can rise if queries scan many objects or cache hit rate is low.

### 11.3. Can Local Filesystem Replace Object Storage?

Some InfluxDB 3 Core/Enterprise builds allow using the **file** object store on a local filesystem. This configuration is convenient for development, labs, or single-node deployments. It does not by itself provide sharing, multi-zone durability, or HA like an object storage service; those properties depend on underlying infrastructure.

Do not treat a local **file** object store and S3/GCS/Azure as equivalent in availability. Design backups, replication, and disaster recovery according to the environment.

## 12. Common Misconceptions

| Misconception | Reality |
|---|---|
| Arrow is InfluxDB's historical storage file format | Arrow is primarily an in-memory/IPC format; Parquet or .pt is the storage format depending on the engine |
| DataFusion is a database or storage engine | DataFusion is a query engine; InfluxDB's catalog and storage layer supply data to it |
| Parquet understands SQL by itself | Parquet only defines columnar file organization; DataFusion/InfluxDB reads and executes queries |
| Object storage manages schemas on its own | The catalog and InfluxDB manage schemas, partitions, and object locations |
| Every InfluxDB 3 edition stores Parquet | Core always uses Parquet; new Enterprise 3.11+ clusters default to the upgraded .pt engine |
| Queries only read Parquet so new points aren't visible | Recent data may be in the WAL/queryable buffer before persistence |
| The WAL is long-term historical storage | The WAL is a short-term write-ahead log for durability; data is later persisted/compacted |
| Compaction only compresses files | Compaction also reorganizes partitions/files, optimizes reads, and updates the catalog |
| Arrow Flight is a query language | Arrow Flight is an RPC/streaming protocol for exchanging Arrow results |
| Any S3-API-compatible object store suffices | Core requires specific read-after-write, list-after-write, and conditional PUT semantics |

## 13. Hands-On Exercise: Observing the Query Flow and Arrow Results

### Step 1 — Write Sample Data

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
factory_sensor,site=hcm,device=s17 temperature_c=28.7,humidity_pct=61.4 1735689660000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.1,humidity_pct=58.2 1735689600000000000
~~~

Write these lines into a test database using a write API/CLI compatible with the InfluxDB 3 version in use. Timestamp units in this example are nanoseconds.

### Step 2 — Query via CLI

~~~bash
influxdb3 query \
  --database sensor_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time"
~~~

The CLI command uses SQL by default in InfluxDB 3 Core. Substitute your actual test database and table.

### Step 3 — Observe Arrow Results

With a Flight client / InfluxDB 3 Python client, queries can return a **pyarrow.Table** or read chunk-by-chunk/RecordBatch depending on client mode. Observe:

- Schema containing `time`, `site`, `device`, and `temperature_c`.
- Data types of timestamp and fields.
- Row count in each RecordBatch.
- Total row count once the entire stream is read.

### Step 4 — Compare a Projected Query vs. SELECT *

~~~sql
SELECT time, device, temperature_c
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

~~~sql
SELECT *
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

Use EXPLAIN/EXPLAIN ANALYZE where supported to compare projection, scanned bytes, and duration. Do not assume SELECT * always reads every byte; plans and storage engines can optimize, but explicit column selection still limits required data and stabilizes output schemas.

### Step 5 — Identify the Active Storage Engine

On a real instance, record:

- Product: Core, Enterprise, Cloud, Cloud Serverless, Cloud Dedicated, or Clustered.
- Server version.
- Whether an Enterprise cluster is fresh or upgraded from an older release.
- Active storage engine: Parquet or upgraded .pt.
- Object store provider/endpoint.
- Persistence/compaction and cache status.

Do not rely solely on file extensions observed in the bucket to conclude the state of the entire cluster when in hybrid migration mode.

## 14. Design and Operations Checklist

- [ ] Distinguished Arrow in-memory format from Parquet/.pt storage formats.
- [ ] Understood that DataFusion is responsible for parsing, planning, optimizing, and executing queries.
- [ ] Verified the exact storage engine by product/version.
- [ ] Understood that recent data can reside in the WAL/queryable buffer before becoming data files.
- [ ] Checked the object store provider and consistency semantics.
- [ ] Separated metadata/catalog from data files.
- [ ] Configured credentials, bucket, region, and endpoint securely.
- [ ] Monitored file counts, compaction, cache, and object-store latency.
- [ ] Queries use appropriate time ranges and projections.
- [ ] Clients use Arrow Flight/Arrow IPC when columnar data transfer is needed; HTTP JSON is chosen where appropriate.
- [ ] Enterprise upgrades from Parquet to .pt have plans for backups, staging, resources, and migration monitoring.
- [ ] Do not apply Core guidance to Enterprise/Cloud/Clustered without cross-checking the right product's documentation.

## 15. Official References

1. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
2. [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
3. [InfluxDB Clustered — Storage engine architecture](https://docs.influxdata.com/influxdb3/clustered/reference/internals/storage-engine/).
4. [InfluxDB 3 Core — Configure object storage and consistency requirements](https://docs.influxdata.com/influxdb3/core/object-storage/).
5. [InfluxDB 3 Core — Execute queries and retrieve Arrow results](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/).
6. [InfluxDB 3 Enterprise — Storage engine and upgraded .pt format](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/).
7. [InfluxDB 3 Enterprise — Release notes and storage engine defaults from 3.11+](https://docs.influxdata.com/influxdb3/enterprise/release-notes/).
8. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
9. [InfluxDB 3 Core — Python client and Arrow Table results](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/).
10. [Apache Arrow — Frequently asked questions](https://arrow.apache.org/faq/).
11. [Apache Arrow — Columnar format and RecordBatch](https://arrow.apache.org/docs/format/Columnar.html).
12. [Apache DataFusion — Introduction and query engine features](https://datafusion.apache.org/user-guide/introduction.html).
13. [Apache DataFusion — Arrow RecordBatch introduction](https://datafusion.apache.org/user-guide/arrow-introduction.html).
14. [Apache Parquet — File format](https://parquet.apache.org/docs/file-format/).
15. [Apache Parquet — Concepts: row groups, column chunks and pages](https://parquet.apache.org/docs/concepts/).

**Key takeaway:** Arrow is the in-memory columnar data representation and transport; DataFusion plans and executes SQL/InfluxQL over those batches; Parquet is the columnar storage format of the Parquet engine; object storage holds durable objects while the catalog tracks schemas and partition locations. In InfluxDB 3 Core, the Parquet engine is always used. In Enterprise, new clusters from 3.11+ default to the upgraded .pt storage engine; older clusters only switch when a migration is executed. Therefore, confirm the product, version, and storage engine before interpreting files, logs, or operational settings.
