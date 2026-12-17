# Distinguishing the Storage Engine of Core and Enterprise Options

## Objective: Understanding Storage Formats, Topologies, and Feature Scope

InfluxDB 3 has two self-managed products frequently compared side by side: **InfluxDB 3 Core** and **InfluxDB 3 Enterprise**. Both belong to the InfluxDB 3 generation and share the v3 data model and query APIs, yet differ in deployment style, multi-node operation, historical querying, and storage engine choices.

A common point of confusion is calling Core "Parquet" and Enterprise "Pacha Tree" as if product names alone dictate a single data format. In practice, two layers must be separated:

1. **Edition/product:** Core vs. Enterprise determines licensing, topology, and available feature set.
2. **Active storage engine:** Parquet vs. Enterprise's upgraded storage engine (`.pt`, often referred to as Pacha Tree) determines how data is organized, written, compacted, and read on disk/object store.

Per current InfluxDB 3 documentation aligned with the 3.12 line:

- InfluxDB 3 Core **always uses the Parquet storage engine**.
- InfluxDB 3 Enterprise supports the upgraded storage engine alongside Parquet.
- New Enterprise clusters default to the upgraded storage engine.
- Enterprise clusters initialized on 3.10 or earlier may still run Parquet until explicitly upgraded.

Therefore, when investigating an Enterprise system, you must identify both the version and the active engine. Looking only at the binary name or license is not enough.

After this lesson, you will be able to:

- Distinguish Core, Enterprise, Cloud, and related deployment options.
- Describe the write flow and persistence of the Parquet engine.
- Explain `.pt` files, column families, and compaction in the upgraded storage engine.
- Understand cases where Enterprise still uses Parquet.
- Interpret hybrid queries during migration accurately.
- Evaluate the impact of HA, read replicas, object stores, and node modes.
- Select a product/engine based on ingest load, query patterns, retention duration, and availability requirements.

## 1. Two Layers to Separate: Product and Storage Engine

### 1.1. Core and Enterprise Are Editions

InfluxDB 3 Core is the free, open-source, single-node edition. It fits edge deployments, development, testing, and workloads where one node meets throughput and availability targets.

InfluxDB 3 Enterprise builds on Core and adds production capabilities, including:

- High availability and multi-node deployments.
- Read replicas.
- Historical query capability and single-series indexing.
- Enterprise operations, support, and certification options.
- An upgraded storage engine optimized for selective series queries, wide schemas, and compaction.

Some features on product overview pages may carry "coming soon" labels or vary by version/license. Do not assume every advertised feature exists in every Enterprise release; check release notes and the feature matrix for your exact version.

Two Enterprise capabilities should also be understood distinctly from file formats:

- **Historical query capability:** extends querying over long-term historical data; Core is optimized for recent and real-time data.
- **Single-series indexing:** adds indexing tailored to selective single-series queries. This is an indexing/query capability, not the name of a storage engine and not synonymous with column families.

### 1.2. Parquet and `.pt` Are Two Storage Engines

| Product / deployment state | Storage engine | Meaning |
|---|---|---|
| InfluxDB 3 Core | Parquet | Core always writes and stores data using Parquet |
| New Enterprise cluster under current defaults | Upgraded storage engine, `.pt` files | Organizes data by column family and series key; improved compaction |
| Enterprise cluster initialized on 3.10 or older, un-migrated | Parquet | Continues running the legacy engine until upgraded |
| Enterprise cluster mid-migration | Parquet + `.pt` | Hybrid queries read both storage layers |
| Enterprise cluster after upgrade completes | `.pt` | Data moved to the upgraded engine; old Parquet engine options no longer apply |

Key point to remember: **Enterprise does not mean every cluster is running `.pt`**. An older Enterprise cluster may still run Parquet. Conversely, Core has no option to enable the `.pt` storage engine.

## 2. Parquet Architecture of InfluxDB 3 Core

### 2.1. Role of Parquet

Apache Parquet is a columnar storage format. Data is organized into columns and row groups, supporting type-specific compression and reading only columns needed by a query. This suits analytical queries, aggregations, and reading multiple series over a time range.

In Core:

- Parquet is the long-term persistence format.
- Data can reside on object storage or local file storage.
- Core is single-node; using object storage does not turn Core into a multi-node cluster.
- Core is optimized for real-time/recent data ingest and queries. For long-term historical querying and data organization suited to production analytics workloads, InfluxData documentation steers toward Enterprise.

### 2.2. Write Flow and Persistence

Core's Parquet write path can be visualized as:

```mermaid
flowchart TD
    A["Client sends line protocol"] --> B["Validate schema and data"]
    B --> C["Write buffer in RAM"]
    C --> D["WAL flushed"]
    D --> E["Data enters queryable buffer"]
    E --> F["Query reads recent data"]
    E --> G["Persistence to Parquet"]
    G --> H["Object store or local file"]
    H --> I["In-memory file cache"]
    I --> J["Query reads persisted data"]
```

Steps:

1. **Validation and write buffer:** the server validates line protocol, data types, and schema before accepting data.
2. **WAL persistence:** the write buffer is flushed to the Write-Ahead Log so data can be recovered. By documented defaults, WAL flush runs every second.
3. **Queryable buffer:** once WAL persistence completes, data enters the queryable buffer so queries can read it.
4. **Parquet persistence:** older data in the queryable buffer is written as Parquet to the object store. Currently documented defaults are roughly every 10 minutes; the newest slice (default roughly 5 minutes) stays in memory.
5. **In-memory file cache:** new Parquet files are cached in RAM so recent queries reduce object storage reads.

The 1-second, 10-minute, 5-minute intervals and WAL buffer limits are **default values**, not fixed timing commitments. They can vary with configuration, version, and system load.

### 2.3. WAL, Queryable Buffer, and Parquet Are Not the Same Thing

| Component | Function | Role for queries |
|---|---|---|
| Write buffer | Buffers incoming data in RAM | Not yet long-term persistence |
| WAL | Durably records writes prior to Parquet conversion | Flushed WAL entries are reflected in the queryable buffer |
| Queryable buffer | Holds recent data for querying | Serves real-time/recent queries |
| Parquet file | Long-term data storage on object store/local file | Serves queries after persistence |
| In-memory file cache | Caches recently persisted files | Reduces object-store I/O |

The WAL is not a long-term analytical data format. Nor does Parquet replace the WAL in ensuring write durability. The queryable buffer makes new data readable before it is organized into Parquet files.

### 2.4. Object Storage and Local File

Core supports object store options such as Amazon S3, Google Cloud Storage, Azure Blob Storage, and S3-compatible systems like MinIO. Core can also use local `file` storage for single-node deployments without external object storage dependencies.

When using object storage, verify the semantics required by the catalog:

- Strong read-after-write: a read immediately after PUT sees the new object.
- Strong list-after-write: a LIST immediately after PUT includes the newly created key.
- Conditional PUT/PUT-if-not-exists: two concurrent creations of the same key are serialized so only one succeeds.

Backends that fail these semantics can cause catalog split-brain, stale reads on startup, or node status warnings. Not every "S3-compatible" service satisfies all of these requirements out of the box.

## 3. Enterprise's Upgraded Storage Engine: `.pt` and Column Families

### 3.1. Why Did Enterprise Add a New Engine?

The Parquet engine suits analytical workloads. However, workloads with high cardinality, wide tables, sparse schemas, and highly selective single-series queries can benefit from:

- Faster single-series queries.
- Less I/O when reading only a small field subset from a very wide table.
- Better control over CPU/RAM used by persistence and compaction.
- Dynamic column additions without rewriting whole tables.
- More efficient compaction during continuous ingest or multi-range backfills.

Enterprise's upgraded storage engine addresses these goals with the `.pt` file format, column families, and a new compaction model.

### 3.2. How Are `.pt` Files Ordered?

Data in `.pt` files is sorted by:

1. Column family key.
2. Series key.
3. Timestamp.

This ordering supports filtering by family/series/time and organizing compaction. The format uses type-specific compression, for example:

- Timestamp: delta-delta RLE.
- Float: Gorilla encoding.
- Low-cardinality strings: dictionary encoding.
- Other types: encoders matched to data characteristics.

This remains a columnar format tailored to time-series, yet it is not a Parquet file. `.pt` files have their own structure and compaction path; do not attempt to read them as Parquet with external tools.

### 3.3. Column Families Group Related Fields

Column families group related fields so queries only read the needed data regions. When writing line protocol to Enterprise running the upgraded engine, the `::` delimiter can be used in field keys:

```text
metrics,host=server-a cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=server-a mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=server-a disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
```

Resulting organization:

| Column family | Fields |
|---|---|
| `cpu` | `usage_user`, `usage_sys`, `usage_idle` |
| `mem` | `free`, `used`, `cached` |
| `disk` | `read_bytes`, `write_bytes` |

If a query reads only `mem::free`, the storage layer can read the `mem` family block and skip `cpu` and `disk` data. Benefits are most pronounced on very wide tables with many fields where each query uses only a small group.

Delimiter rules:

- The part before `::` is the family name.
- The part after `::` is the field name.
- Only the first `::` acts as delimiter; e.g., `a::b::c` creates family `a`, field `b::c`.
- Fields written without `::` are placed into auto-generated families such as `__0`, `__1`; each auto-generated family holds up to 100 fields per current docs.

**Important scope note:** column-family syntax is a feature of Enterprise's upgraded storage engine. Do not treat `cpu::usage_user` as a mandatory convention for InfluxDB 3 Core or Enterprise running Parquet. If an application writes this schema to a target not running an engine with column-family support, do not assume the same storage savings apply.

### 3.4. Wide and Sparse Schemas

A telemetry table may contain hundreds or thousands of distinct fields:

- Server A sends CPU, memory, and disk.
- Server B sends CPU and network.
- Device C sends temperature, humidity, and relay state.

As schemas vary across devices/software, many columns may lack values in individual rows. The upgraded engine targets wide-and-sparse schemas, supporting schema evolution and very high column counts without full-table rewrites on every field addition.

Column families reduce read costs when related fields are intentionally grouped. Still, family partitioning should follow real query patterns; creating too many tiny families or lumping unrelated fields into one family can erode benefits.

## 4. WAL, Snapshots, Gen0, and Compaction in the Enterprise Upgraded Engine

### 4.1. Write Flow Differs from Parquet Persistence

In the upgraded engine, the write path can be depicted as:

```mermaid
flowchart TD
    A["Write validation"] --> B["Memory write buffer"]
    B --> C["WAL on object store"]
    C --> D["Snapshot"]
    D --> E["Gen0 files"]
    E --> F["Compaction"]
    F --> G["Organized .pt files"]
    G --> H["Queries and file cache"]
```

Stages:

1. Writes are validated and placed into the memory buffer.
2. WAL is flushed to the object store for durability.
3. WALs are bundled into snapshots.
4. Snapshots are merged into Gen0 files.
5. The compactor sorts, merges, and promotes data through run sets/levels.
6. Compacted `.pt` files are queried directly; file cache reduces object storage accesses.

Key distinction: in the Parquet engine, the queryable buffer is periodically persisted to Parquet; in the upgraded engine, snapshots and Gen0 are key steps before compaction builds `.pt` files.

### 4.2. Compaction Is Part of Read Design

Compaction merges small files/run sets, re-sorts by family/series/time, reduces fragmentation, and controls read costs. The upgraded engine uses a time-based compaction model with levels/run sets.

Current documentation describes:

- New upgraded storage engines use time-disjoint two-level compaction by default.
- L1 run sets in the newest data region can temporarily overlap in time range under high ingest; the compactor reconciles them back to disjoint state in background work.
- Older clusters initialized on 3.10 or below and un-upgraded retain the older four-level L1–L4 compaction model.
- Existing checkpoints retain their recorded layout until explicitly upgraded.

Do not see L1–L4 names in a tuning table and conclude every Enterprise cluster uses the same compaction algorithm. Layout depends on engine, version, and whether checkpoints have been upgraded.

### 4.3. Why Does Compaction Affect Both Ingest and Queries?

If compaction falls behind ingest:

- Many snapshots/Gen0 or run sets queue up waiting to merge.
- File counts inspected during queries can grow.
- Queries must coordinate more sources.
- Backfills or writes concentrated in one time range can keep the compactor busy for long stretches.
- CPU, memory, and I/O contend with ingest/queries unless resources are allocated properly.

The upgraded engine targets bounded CPU/memory for persistence and compaction alongside running multiple jobs at the leading edge. Enterprise also provides parameters controlling WAL, snapshots, file cache, and compactor; tune them only after measuring backlogs and bottlenecks.

## 5. Enterprise May Still Be Using Parquet

### 5.1. New Clusters vs. Older Clusters

Per current Enterprise documentation:

| Cluster state | Default engine |
|---|---|
| New Enterprise cluster under current defaults | Upgraded engine `.pt` |
| Cluster initialized on 3.10 or older, un-migrated | Parquet |
| Older cluster after completing migration | `.pt` once complete |

An Enterprise license does not automatically convert old Parquet files into `.pt`. Verify whether the cluster has run the upgrade.

### 5.2. Enabling Migration from Parquet

For older Enterprise clusters running Parquet, current docs instruct restarting the cluster with the flag:

```bash
influxdb3 serve \
  --node-id host01 \
  --cluster-id cluster01 \
  --object-store s3 \
  --bucket influxdb-storage \
  --upgrade-pacha-tree
```

This is an abbreviated syntax example. In real deployments, keep all existing cluster parameters, credentials, node modes, and configuration intact. This flag initiates a storage engine migration, not a query-level toggle that can be flipped per request.

### 5.3. Hybrid Queries During Transition

Migration flow:

1. The cluster detects Parquet data and enters hybrid mode.
2. Ingest nodes process legacy WALs and send Parquet files through the conversion pipeline.
3. Converted data is integrated into the upgraded engine via compaction.
4. Once all required data finishes converting, the cluster transitions automatically to the upgraded engine state.

In hybrid mode, queries read results from both Parquet and `.pt`. If the same series key and timestamp conflict, data in the upgraded storage layer takes precedence.

Hybrid queries keep the system queryable during transition. That does not mean migration is finished, nor that checking each ingest node's progress can be skipped.

### 5.4. Resources and Pre-Migration Checks

Migration must read Parquet, convert it, write new files, and run compaction; hence it consumes extra CPU, RAM, and object-storage I/O. Before running in production:

- Test the procedure in staging with a representative data copy.
- Confirm every ingest node in the upgrade roster can finish migration.
- Remove retired nodes from the roster once the compactor has absorbed their Parquet files.
- Check object storage free space and read/write permissions.
- Monitor upgrade status and hybrid queries via system data/logs.
- Inspect legacy Parquet engine thread settings; some thread overrides may not suit the upgraded engine.

Current docs recommend using the latest 3.11.x or 3.12.x release for upgrade procedures. Fixes in 3.11.8 and 3.12.2 improve handling of ingest nodes already removed from the roster.

### 5.5. Downgrade Is Not a Lossless Data Rollback

Enterprise provides a command to downgrade back to Parquet, but that operation deletes `.pt` files from object storage. Data written after upgrading that exists only in `.pt` can be lost; only original pre-upgrade Parquet data is preserved. All nodes must be stopped, schema representability in Parquet must be verified, and a dry-run must be executed beforehand.

Do not use downgrade as a "try out the new engine and switch back" workflow in production. Maintain backups, a recovery plan, and clarity on which dataset remains after downgrading.

## 6. Enterprise Topology: Shared Object Store, HA, and Read Replicas

### 6.1. Storage Engine and Topology Are Two Separate Decisions

Parquet vs. `.pt` governs file format and data layout. Single-node vs. multi-node governs how nodes collaborate on ingest, queries, processing, and compaction. The two decisions interact without being identical:

- Core is single-node, even though it can store data in object storage.
- Enterprise can run single-node or multi-node.
- Multi-node Enterprise requires a shared object store so nodes access the same data.
- The `file` object store suits single-node only; never share a single `data-dir` across multiple nodes, even over a network filesystem.

### 6.2. Node Modes

Enterprise lets you choose which subprocesses a node runs:

| Mode | Responsibility |
|---|---|
| `all` | Runs required subprocesses; the default mode |
| `ingest` | Receives and processes writes |
| `query` | Processes queries |
| `process` | Runs the Processing Engine and plugins |
| `compact` | Runs the compactor to optimize data in the object store |

One node can run multiple modes. For instance, a node handling both ingest and queries can pass `--mode ingest,query`. In workload-isolated architectures, dedicate ingest nodes to writes, query nodes to reads, and compact nodes to compaction.

### 6.3. Shared Object Store Is the Foundation of Multi-Node

In an Enterprise cluster, nodes connect to one shared object store. Documented options include:

- Amazon S3 or S3-compatible stores like MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Never deploy multi-node by pointing multiple servers at a single local `data-dir`. The object store must satisfy the consistency semantics required by the catalog and storage path. Object storage infrastructure is an integral part of the database architecture, not an interchangeable scratch folder.

### 6.4. HA and Read Replicas

A basic HA setup requires at least two nodes. Nodes access the shared object store and serve writes/queries per configured topology. Read replicas let query nodes receive replicated recent data from ingest nodes while scaling query capacity and isolating workloads.

Topology example:

```mermaid
flowchart TB
    W["Telegraf / Applications"] --> I1["Ingest node 1"]
    W --> I2["Ingest node 2"]
    I1 --> O["Shared object store"]
    I2 --> O
    I1 -. "WAL replication" .-> Q1["Query replica 1"]
    I2 -. "WAL replication" .-> Q1
    I1 -. "WAL replication" .-> Q2["Query replica 2"]
    I2 -. "WAL replication" .-> Q2
    Q1 --> O
    Q2 --> O
    C["Compactor"] --> O
    Q1 --> R["SQL / InfluxQL clients"]
    Q2 --> R
```

This is a logical diagram; routing, node modes, replication, and failover must be configured per the version's cluster guide. Read replicas do not replace backups. Object-store durability, catalog backups, WAL recovery, and restore procedures still require separate design.

### 6.5. Separating Workloads Under Rising Load

A cluster can isolate roles:

- Ingest nodes absorb write bursts and maintain the WAL.
- Query nodes serve dashboards, SQL/InfluxQL, and historical queries.
- Process nodes run plugins/triggers to avoid contending with ingest/queries.
- The compactor handles background file organization and compaction.

Splitting nodes does not automatically speed up queries if the object store, network, catalog, file cache, or compactor remains the bottleneck. Measure write latency, query latency, WAL replication lag, file cache hits, compaction backlog, and object-store I/O.

## 7. Enterprise Options in the InfluxDB 3 Ecosystem

| Option | Deployment model | When suitable |
|---|---|---|
| Enterprise self-managed, single-node | Self-operated on VM/hardware; can use local file or object store | Need Enterprise features without multi-node yet |
| Enterprise self-managed, multi-node | Multiple nodes sharing an object store; can split ingest/query/process/compact | Need HA, read replicas, workload isolation, and scale |
| InfluxDB 3 Cloud | Enterprise operated by InfluxData as a single-tenant managed service | Need Enterprise features without managing infrastructure |
| InfluxDB Clustered | Kubernetes deployment option for InfluxDB 3 clusters | Environments standardized on Kubernetes operating databases there |
| InfluxDB Cloud Serverless | Multi-tenant, self-service, usage-based service on v3 engine | Smaller workloads wanting a multi-tenant managed service |

Cloud Serverless is not the same as Cloud Enterprise:

- Cloud Serverless is multi-tenant and usage-billed.
- It uses v1/v2-compatible write endpoints; it does not expose the native v3 write API.
- It lacks Enterprise's Processing Engine.
- SQL and InfluxQL are supported; Flux is not officially supported in InfluxDB 3.

InfluxDB 3 Cloud is a single-tenant managed service based on Enterprise with native v3 write/query APIs. If the full Enterprise API surface, Processing Engine, and single-tenant isolation are required, do not confuse Cloud Serverless with Cloud.

Parquet vs. `.pt` does not change InfluxDB 3's query languages: Core and Enterprise both support SQL and InfluxQL. Flux is not officially supported across InfluxDB 3 products; if a system depends on Flux, budget the effort to rewrite queries into SQL/InfluxQL when assessing migration.

## 8. Comparison Table: Core, Enterprise Parquet, and Enterprise `.pt`

| Criterion | Core — Parquet | Enterprise — legacy Parquet | Enterprise — upgraded engine |
|---|---|---|---|
| Edition | Open source | Enterprise | Enterprise |
| Persistence format | Parquet | Parquet | `.pt` |
| Storage engine | Parquet | Parquet | Pacha Tree / upgraded engine |
| Deployment | Single-node | Single-node or multi-node | Single-node or multi-node |
| Object storage | Optional; local file supported | Multi-node needs shared object store | Multi-node needs shared object store |
| HA/read replicas | No cluster HA | Yes per Enterprise topology | Yes per Enterprise topology |
| Historical query capability | Focused on recent data | Enterprise feature | Enterprise feature |
| Single-series indexing | Not part of Core feature set | Enterprise feature | Enterprise feature |
| Column families via `::` | No | Not part of Parquet engine | Yes |
| Compaction | Parquet persistence/compaction | Parquet compaction | Snapshots, Gen0, and upgraded engine compaction |
| Wide/sparse schemas | Per Core/Parquet limits | Per Parquet engine limits | Improved wide schema and evolution handling |
| Upgrade path | No `.pt` | Migration to `.pt` | Already upgraded |

Do not treat this table as a contractual feature matrix across every minor release. Column limits, security, UI, deletes, retention, compaction, and APIs can vary by version/license; verify official docs before finalizing designs.

## 9. Selection and Deployment Examples

### 9.1. Edge Gateway Needing Only One Node

A factory gateway collects temperature, vibration, and machine status. Network outages must not interrupt local writes; queries mostly serve near-real-time dashboards.

Core can be a good fit:

```bash
influxdb3 serve \
  --node-id edge-01 \
  --object-store file \
  --data-dir ./influxdb3-data
```

Advantages:

- No cluster control plane needed.
- Can run local storage on the gateway.
- No shared object store to operate.

Limitations:

- One node is a single point of failure.
- No HA/read replicas.
- Core uses Parquet; `.pt` column families are unavailable.
- If long-term historical queries are required, evaluate Enterprise or an appropriate external analytics system.

### 9.2. Production Platform Needing HA and Isolated Queries

An APM platform receives millions of metrics from many apps, serves high dashboard concurrency, and needs write/read isolation. Multi-node Enterprise can use a shared S3/MinIO/Azure/GCS object store, isolating ingest/query/compact nodes and read replicas.

Skeleton command example for an ingest node:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id metrics-prod \
  --mode ingest \
  --object-store s3 \
  --bucket metrics-prod-data
```

Skeleton example for a query node:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id metrics-prod \
  --mode query \
  --object-store s3 \
  --bucket metrics-prod-data
```

These are structural examples, not complete production configs. Add credentials, network/internode connectivity, licensing, catalog, and security settings per environment. Nodes in the same cluster must share the exact cluster ID and shared object store.

### 9.3. Very Wide Tables Where Queries Typically Read Only a Few Fields

A host monitoring system records hundreds of fields across CPU, memory, disk, network, and processes. A CPU dashboard reads only the CPU group; a memory dashboard reads only the memory group.

With Enterprise's upgraded engine, field families can be designed:

```text
host_metrics,host=server-a cpu::user=42.1,cpu::system=8.2,mem::free=4096i,mem::used=8192i,disk::read_bytes=90000i 1796631000000000000
```

When queries reference only fields in the `cpu` family, the engine can skip `mem` and `disk` families during storage reads. This design fits when:

- The schema has many fields.
- Queries commonly select only a few field groups.
- Fields within a family share similar query patterns.

If most queries always read every field at once, family pruning offers less benefit. Do not create families merely to make schemas look tidy.

## 10. How to Identify the Active Engine

Before optimizing or migrating, gather evidence:

1. Identify whether the binary/product is Core or Enterprise.
2. Determine the exact version from release/CLI/startup logs.
3. For Enterprise, check whether `--upgrade-pacha-tree` has been run.
4. Inspect startup logs and system data to confirm engine, migration/hybrid state, and compaction state.
5. Inspect file formats in the object store using supported admin tools; do not edit or delete files manually to test identification.
6. Check which engine options are active. Some older Parquet options remain accepted while a cluster still runs Parquet, but are ignored after migration.

Never conclude the active engine solely from seeing Parquet files in the object store. During hybrid migration or after an export, Parquet files can still exist even while the cluster is transitioning or already running the upgraded engine.

## 11. Common Misconceptions

| Misconception | Reality | How to handle |
|---|---|---|
| Enterprise always runs `.pt` | Older Enterprise clusters may still run Parquet | Check version and migration state |
| Core can enable Pacha Tree | Core always uses Parquet | `.pt` requires Enterprise |
| Object storage implies multi-node | Single-node Core can also use object storage | Separate persistence backend from topology |
| Local `file` works for any cluster | `file` object store supports single-node only | Multi-node requires shared S3/GCS/Azure/MinIO |
| WAL is the long-term data file | WAL is the durability/recovery layer before persistence | Monitor WAL and Parquet/`.pt` separately |
| Hybrid queries mean migration finished | Hybrid reads both engines during transition | Monitor upgrade state until completion |
| `.pt` is Parquet with a renamed extension | `.pt` has its own file format and layout | Use supported tools/export paths |
| Column families are a Core default | `::` families belong to Enterprise's upgraded engine | Confirm engine before changing line protocol |
| Read replicas are backups | Replicas serve reads/HA; they do not replace backups | Maintain object store and catalog backup/restore procedures |
| Downgrade just flips an engine flag | Downgrade deletes `.pt` files, risking loss of post-upgrade writes | Back up, dry-run, and confirm datasets first |
| All Enterprise clusters use the same compaction | Layout depends on engine, version, and checkpoint | Read storage engine/compaction docs for your exact version |
| Cloud Serverless is Cloud Enterprise | Serverless is multi-tenant with a different API surface | Choose product by API, tenancy, and Processing Engine |

## 12. Practice Exercises and Answers

### Exercise A — Identifying the Engine from a Scenario

A system runs InfluxDB 3 Enterprise, initialized on 3.10 and never migrated. Which engine is active?

**Answer:** Parquet. An Enterprise license does not automatically convert older clusters to `.pt`.

### Exercise B — Choosing Core vs. Enterprise

An edge gateway needs a single node, local storage, and queries recent data. An APM platform needs HA, read replicas, and long-term historical queries.

**Answer:**

- Edge gateway: Core can fit if single-node operation and historical query limits are acceptable.
- APM platform: Enterprise fits better thanks to HA, read replicas, historical queries, and multi-node capability.

### Exercise C — Choosing Parquet vs. `.pt`

A table has 700 fields. Query A reads only CPU fields; query B reads only memory fields; query C reads all fields.

**Answer:** Column families in `.pt` benefit queries A and B because storage can read only needed families. Query C reads every family so it gains less from family pruning.

### Exercise D — Understanding Hybrid Queries

During migration, Parquet and `.pt` both hold a point for the same series key/timestamp with different values. Which value does a query return?

**Answer:** Under current Enterprise documentation for hybrid mode, data from the upgraded storage engine takes precedence when the same series key and timestamp conflict.

### Exercise E — Choosing an Object Store

A cluster has two ingest nodes, two query nodes, and one compactor. Can they share a single local `data-dir` over NFS?

**Answer:** No. Multi-node requires a supported shared object store such as S3, S3-compatible MinIO, Azure Blob Storage, or Google Cloud Storage. Do not share a `data-dir` across multiple nodes.

## 13. Design and Operations Checklist

- [ ] Identified Core vs. Enterprise.
- [ ] Recorded exact version and build.
- [ ] For Enterprise, verified whether active engine is Parquet or `.pt`.
- [ ] Distinguished new clusters from legacy clusters initialized on 3.10 or earlier.
- [ ] Selected local `file` vs. object storage according to topology.
- [ ] Multi-node deployments use a shared object store with proper consistency semantics.
- [ ] Defined requirements for HA, read replicas, historical queries, and workload isolation.
- [ ] Decided whether column families are needed for wide schemas.
- [ ] If using `::`, confirmed all write targets run the upgraded Enterprise engine.
- [ ] Checked WAL, queryable buffer, Parquet persistence, or snapshot/Gen0 appropriate to the engine.
- [ ] Monitored compaction backlog, file cache, object-store latency, and query latency.
- [ ] Tested Parquet-to-`.pt` migration in staging with a recovery plan.
- [ ] Understood hybrid queries and conflict precedence.
- [ ] Backed up catalog/data per product procedures.
- [ ] Do not treat downgrade as a lossless rollback.
- [ ] Distinguished Cloud Enterprise, Cloud Serverless, and Clustered.

## 14. Official Reference Documentation

1. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/) — Core always uses the Parquet storage engine.
2. [InfluxDB 3 Core — Data durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL, queryable buffer, Parquet persistence, and in-memory cache.
3. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — object store providers and consistency requirements.
4. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — upgraded engine, `.pt`, column families, migration, hybrid queries, and downgrade.
5. [InfluxDB 3 Enterprise — Data durability and compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — WAL, snapshots, Gen0, and compaction.
6. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — WAL, snapshot, Gen0, file cache, replication, and compactor options.
7. [InfluxDB 3 Enterprise — Create a multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — shared object store, node modes, HA, and read replicas.
8. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — Core, Enterprise, Cloud, Cloud Serverless, and Clustered.

**Remember:** Core always uses Parquet and is single-node; Enterprise adds HA, read replicas, historical queries, single-series indexing, and the upgraded `.pt` engine. New Enterprise clusters default to `.pt`, while older clusters may stay on Parquet until migrated. Parquet and `.pt` differ in file layout, column families, and compaction; multi-node topology is a separate choice requiring a shared object store. Before tuning, upgrading, or downgrading, confirm the exact version, active engine, and data state across storage layers.
