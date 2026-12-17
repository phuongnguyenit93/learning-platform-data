# Evaluating Resources, Capacity Growth, and InfluxDB Deployment Architecture

> **Chapter:** Deployment and Scaling  
> **Scope:** Capacity planning for InfluxDB based on write throughput, cardinality, queries, retention, and availability requirements; selecting the appropriate architecture among InfluxDB OSS 1.x/2.x, InfluxDB Enterprise 1.x, InfluxDB 3 Core, and InfluxDB 3 Enterprise.  
>
> **Target outcomes:** Estimate ingest rate and storage capacity; determine required CPU, RAM, IOPS, network, and object storage; know when to scale up, scale out, or isolate workloads; distinguish single-node from HA clusters; and roll out in phases with benchmarking, monitoring, and rollback.

## 1. Start from the Workload, Not from Machine Specs

There is no single fixed CPU/RAM configuration suitable for every InfluxDB deployment. Two systems both receiving 10,000 points/second can still require vastly different resources if:
- One system has few measurements and stable tag values; the other has millions of series.
- One system is write-only; the other runs continuous dashboards and many historical queries.
- One system retains data for 7 days; the other retains data for multiple years.
- One system sends large batches; the other sends individual points over thousands of small connections.
- One system uses local SSDs; the other depends on object storage over the network.

Therefore, sizing must characterize the workload first before choosing machines and topology.

### 1.1. Gather the Required Inputs

| Category | Information to Record | Why It Matters |
| --- | --- | --- |
| Ingest | Devices/agents, points per submission, send interval, concurrent peak | Determines write throughput and request rate |
| Schema | Measurements/tables, tag keys, cardinality per tag, fields per point | Affects index, memory, and series count |
| Query | QPS, concurrency, time range, aggregation, group-by, dashboard refresh | Determines CPU, RAM, and read I/O |
| Retention | Raw data retention duration, downsampling/rollup, deletion policy | Determines long-term storage capacity |
| Availability | RPO, RTO, maintenance window, node/AZ fault tolerance requirements | Determines single-node vs. HA |
| Growth | Growth in devices, frequency, fields, users, and dashboards | Determines when scaling is needed |
| Platform | VM/bare metal/container/Kubernetes, cloud, storage class, network | Actual resource boundaries |
| Operations | Backup, restore drill, upgrade window, monitoring, on-call | Ensures the system is operable |

Do not use average values if peak load can be many times higher. Collect at least one cycle covering peak hours, batch bursts, and maintenance/rollup activity.

### 1.2. Distinguish points/second, fields/second, and requests/second

These metrics are not synonymous:

- **Points/second:** number of points sent per second.
- **Fields/second:** number of field values written per second.
- **Requests/second:** number of HTTP write requests per second.

For example, one point has 5 fields. Writing 2,000 points/second corresponds to roughly 10,000 field values/second. If clients send batches of 500 points/request, the request rate is approximately 4 requests/second, excluding retries and multiple clients.

Estimation formulas:

~~~text
points_per_second =
  device_count × points_per_device_per_interval
  / interval_seconds

fields_per_second =
  points_per_second × average_fields_per_point

write_requests_per_second =
  points_per_second / average_points_per_batch
~~~

Example:
- 20,000 devices.
- Each device sends 1 point every 10 seconds.
- Each point has 4 fields.

~~~text
points_per_second = 20,000 / 10 = 2,000
fields_per_second = 2,000 × 4 = 8,000
~~~

With an average batch of 400 points, the system handles about 5 write requests/second. In real deployments, you must also factor in retries, bursts, uneven batch sizes, and other ingestion sources.

### 1.3. Cardinality Is a Workload Property

In TSM (InfluxDB 1.x/2.x), a series is identified by a measurement and a set of tag key/value pairs. The number of distinct tag combinations determines series cardinality.

Example:
- 1,000 hosts.
- 20 interfaces per host.
- 5 service states.

If these dimensions combine independently, the number of series can approach 1,000 × 20 × 5 = 100,000. High cardinality increases index memory usage and series management overhead.

Avoid placing nearly unique per-event values into tags—such as request ID, trace ID, or UUID—unless there is a clear reason and it has been benchmarked. For InfluxDB 3, the architecture and indexing differ from TSM; do not directly apply TSM cardinality thresholds to size v3.

---

## 2. Estimating Storage Capacity

Provisioned storage is not simply the number of points multiplied by a guessed size. Measure bytes/point after the engine has persisted/compacted a representative workload.

### 2.1. Basic Capacity Formulas

~~~text
points_per_day =
  points_per_second × 86,400

base_storage_bytes =
  points_per_day
  × measured_persisted_bytes_per_point
  × retention_days

provisioned_capacity =
  base_storage_bytes
  × replica_factor
  × growth_and_operations_headroom
~~~

Where:
- `measured_persisted_bytes_per_point` comes from benchmarks or production data after compression/compaction.
- `retention_days` is the number of days raw data is retained.
- `replica_factor` is the number of physical data copies if the architecture creates replicas; do not multiply if the underlying backend already manages redundancy and your capacity figure reflects that.
- `growth_and_operations_headroom` is buffer space for growth, temporary compaction, WAL, index, backup staging, and volume expansion lead time.

Do not take a generic bytes/point figure from a blog or another example and treat it as a constant. Schema, field types, string values, tag cardinality, compression, and file layout all alter the result.

### 2.2. Sample Calculation

Suppose a benchmark on realistic data measures an average of 20 bytes/point after persistence. This is a hypothetical number for illustration, not a compression guarantee from InfluxDB.

- 5,000 points/second.
- 30-day retention.
- 20 bytes/point per benchmark.

~~~text
points_per_day = 5,000 × 86,400
               = 432,000,000

base_storage = 432,000,000 × 20 × 30
             = 259,200,000,000 bytes
             ≈ 259.2 GB
~~~

If 30% headroom is required for growth and operational overhead, preliminary capacity is roughly 337 GB before factoring in replicas or backup staging. When running a replicated cluster, calculate capacity according to the product's replication policy; do not assume a load balancer creates data copies.

### 2.3. Separating Storage Layers

| Component | What to Provision | How to Measure |
| --- | --- | --- |
| Persisted data | TSM files or Parquet/object files | Disk usage after compaction/persistence |
| WAL | New data not yet fully persisted | WAL size and growth rate |
| Index/metadata | Series index, catalog, file metadata | Monitor actual engine memory/disk usage |
| Compaction workspace | New files created while old files are not yet deleted | Peak disk usage during compaction |
| Backup staging | Backups being created/copied | Actual backup size |
| Logs/config | Logs, manifests, configs, and audit data | Based on log retention and deployment |
| Object storage | Data files, catalog, and metadata per engine | Bucket metrics, object count, and growth |

With TSM, WAL and data directories can reside on two separate volumes. With InfluxDB 3, data can reside in an object store while nodes still need local disk for cache, WAL, or operational data depending on configuration. Do not double-count or omit layers.

### 2.4. Growth Forecasting

If ingest grows at a monthly rate:

~~~text
future_rate =
  current_rate × (1 + monthly_growth_rate) ^ months

future_storage =
  current_storage × (1 + monthly_growth_rate) ^ months
~~~

For example, if ingest grows 8% per month, after 12 months it does not merely increase by 96%; it compounds. Use the forecast to determine when to scale before volumes or object-store budgets hit limits.

Cross-check the forecast against:
- Planned device and sensor expansion.
- Sampling interval changes.
- Added tags/fields.
- Longer retention periods.
- Number of dashboards and historical queries.
- Replicas/replication.
- Backups and compliance requirements.

---

## 3. Sizing CPU, RAM, Storage, and Network

### 3.1. CPU

CPU is used for:
- Parsing Line Protocol and validating schema.
- Index/tag lookups in TSM.
- Compression, snapshots, and compaction.
- Query planning, filtering, aggregation, and transformation.
- TLS, authentication, and request handling.

Ingest-heavy workloads are typically sensitive to CPU parsing and storage write latency. Query-heavy workloads require CPU for parallel scans and aggregations. Mixed workloads must be checked for contention between queries and ingest.

Do not choose CPUs based solely on total vCPU count. Benchmark single-thread latency, sustained utilization, and the actual cores allocated to the process/container.

### 3.1.1. Reference Sizing Guidelines Specific to InfluxDB OSS v1

The InfluxDB OSS v1 hardware sizing guide provides the following estimated ranges for moderate workloads. These are starting points for a PoC, not hard limits or performance guarantees:

| CPU/vCPU | RAM | Reference IOPS | Writes/second | Moderate queries/second | Unique series |
| --- | --- | --- | --- | --- | --- |
| 2–4 cores | 2–4 GB | ~500 | under 5,000 | under 5 | under 100,000 |
| 4–6 cores | 8–32 GB | 500–1,000 | under 250,000 | under 25 | under 1,000,000 |
| 8+ cores | 32+ GB | 1,000+ | over 250,000 | over 25 | over 1,000,000 |

The v1 guide also notes that if you need to exceed roughly 750,000 field writes/second, 100 moderate queries/second, or 10 million series cardinality, you should evaluate InfluxDB Enterprise rather than assuming a single OSS node will suffice. These figures were published for InfluxDB OSS v1 under the documentation's workload definitions and measurements; do not carry them directly over to InfluxDB 2.x or InfluxDB 3.

For queries, the guide classifies a simple query as short, time-bounded, and using few functions; a moderate query may include multiple functions, regex, GROUP BY, or multi-week time ranges; a complex query has many aggregations/transformations or time ranges spanning months/years. Because one complex query can consume more resources than many simple queries, benchmark by query mix rather than just counting QPS.

### 3.2. RAM

RAM is used for:
- TSM series index/cache (v1/v2).
- Write buffers and query caches.
- Query execution and intermediate aggregations.
- InfluxDB 3 DataFusion memory pool.
- File cache, metadata cache, and OS page cache.
- Runtime, network buffers, and background tasks.

Large cardinality in TSM can cause the series index to consume substantial RAM even when TSM disk usage is still small. In InfluxDB 3, query execution, Parquet persistence, and file cache share the memory budget; increasing cache without leaving room for execution memory can slow down queries or writes.

Monitor RSS, working set, memory pressure, swap/page faults, and OOM events. Do not treat a container's memory limit as fully available RAM if the process competes with sidecars or other pods.

### 3.3. Storage Latency and IOPS

TSM v1/v2 is sensitive to random I/O for WAL/index and sequential I/O for compaction. InfluxData recommends local SSDs; the v1 hardware sizing guide cites a minimum baseline of roughly 1,000 IOPS and recommends 2,000 IOPS for faster cluster data node recovery. These are reference figures from the v1 documentation, not guaranteed benchmarks for every version or workload.

In TSM production deployments, separating WAL and data onto distinct devices/volumes can reduce contention under heavily fluctuating write loads. Do not apply this mechanically if the storage backend already provides separate isolation/IOPS guarantees.

For InfluxDB 3 using object storage, additionally measure:
- GET/PUT/LIST latency.
- Request throttling and retries.
- Network throughput between nodes and the object store.
- Number of files/objects a query must access.
- Cache hit/miss ratios.
- Object store connection limits.

An object store with large capacity but unsuitable latency or consistency can still cause queries, catalog operations, or persistence to fail.

### 3.4. Network

Calculate network bandwidth across both ingest and query paths:
- Ingest bandwidth = points/s × average bytes per point on the wire.
- Query bandwidth = number of clients × average result size per query × query rate.
- Replication/cluster traffic if used by the product.
- Object-store traffic for Parquet, WAL, and compaction.
- Backup/restore transfers.

Leave headroom for bursts, TLS overhead, retries, and cross-availability-zone traffic. When using a load balancer, ensure health checks and timeouts are sufficient for real queries; do not set proxy timeouts shorter than legitimate query durations.

---

## 4. Choosing Architecture by InfluxDB Generation

Different InfluxDB generations have different scaling and HA models. This is an architectural decision made prior to sizing individual nodes.

| Product | Storage / Architecture | Scaling and HA |
| --- | --- | --- |
| InfluxDB OSS 1.x | TSM, local data/WAL, single node | Scale-up; OSS 1.13 does not support clustering |
| InfluxDB Enterprise 1.x | TSM, meta nodes and data nodes | Clustering, replication, and HA |
| InfluxDB OSS 2.x | TSM, single node | Scale-up; no built-in multi-node HA |
| InfluxDB 3 Core | Parquet, local filesystem or object storage | Open-source single-node; no Enterprise HA/read replicas |
| InfluxDB 3 Enterprise | Shared object store, cluster node roles | Multi-node, HA, read replicas, and workload isolation |

### 4.1. InfluxDB OSS 1.x

InfluxDB OSS 1.x runs on a single node. When that node stops, no other OSS node automatically takes over writes and queries. You can scale up CPU/RAM/SSD and optimize schema/queries, but placing a load balancer in front of two independent OSS nodes does not create a synchronized cluster.

Choose OSS 1.x single-node when:
- The workload fits within a benchmarked single machine.
- Downtime during node or volume failures is acceptable.
- Backups and recovery times align with your RTO.
- Replication/HA at the InfluxDB layer is not required.

If HA or horizontal scaling beyond single-node capacity is required, evaluate Enterprise 1.x or plan a migration to an appropriate generation.

### 4.2. InfluxDB Enterprise 1.x

Enterprise 1.x adds clustering on top of TSM. The architecture consists of:
- **Meta nodes:** manage metadata and consensus.
- **Data nodes:** accept writes, store shards, and serve queries.

Deployment documentation recommends three meta nodes for HA quorum. Nodes must resolve each other's hostnames/IPs and communicate on configured cluster ports; synchronize clocks with NTP; use block storage/SSD with stable IOPS; and avoid NFS/NFS-based storage per product requirements.

The replication factor determines how many shard copies are stored in the cluster. Increasing replication improves fault tolerance but increases storage usage and write/network overhead. Choose replication based on data node count, failure domains, and SLA; do not set a replication factor higher than the topology can support.

Do not deploy a single Enterprise node and call it HA. A single node has no redundancy.

### 4.3. InfluxDB OSS 2.x

InfluxDB OSS 2.x uses TSM and remains a single-node model. You can increase CPU/RAM, move to faster SSDs, and optimize write batching, retention, and query concurrency. However, a load balancer or multiple application replicas do not turn the database into a multi-node cluster.

If HA is needed, explicitly identify which layer provides HA:
- Database engine.
- Storage volume.
- VM/host failover.
- Backup/restore.
- Application retry/failover.

Volume snapshots or filesystem copies do not replace supported InfluxDB backup/restore mechanisms and require consistency if the database is running.

### 4.4. InfluxDB 3 Core

InfluxDB 3 Core is the open-source edition of InfluxDB 3, using a Parquet storage engine. Core runs single-node and can store data on a local filesystem or compatible object storage such as S3, GCS, Azure Blob, or MinIO.

Object storage decouples long-term data from local disk, but it does not automatically turn Core into an HA cluster. If multi-node high availability and read replicas are needed, evaluate InfluxDB 3 Enterprise.

Core still requires local CPU/RAM for ingest, query, WAL processing, Parquet persistence, and caching. When using object storage, capacity planning must also account for request latency, throughput, consistency semantics, and network costs.

### 4.5. InfluxDB 3 Enterprise

Enterprise supports multi-node clusters sharing an object store. Nodes can be assigned specialized roles:
- `ingest`: accepts writes and parses Line Protocol.
- `query`: executes queries.
- `compact`: runs compaction.
- `process`: runs Processing Engine plugins.
- `all`: all modes for single-node deployments; do not use as the default configuration in a multi-node cluster.

A cluster can separate ingest nodes and query nodes so analytics queries do not exhaust write-path resources. Query nodes can scale horizontally because they share access to the object store. Ingest nodes can sit behind a load balancer to distribute writer load.

**Compactor configuration must match the engine/version.** For the Parquet engine, clustering documentation requires designating exactly one node to run compaction in the cluster to avoid multiple writers compacting the same data. The upgraded storage engine has different lease and distributed compaction behavior; verify the documentation for your version/engine rather than copying the Parquet engine compactor count.

The object store is a foundational cluster component, not just a place to dump files. It must satisfy the strong read-after-write, strong list-after-write, and conditional PUT semantics required by the catalog. Incompatible backends can cause stale reads or catalog split-brain.

---

## 5. Designing Deployment Topologies

### 5.1. Single-Node for Development, Edge, or Small Workloads

~~~text
Telegraf / Applications
          |
          v
   InfluxDB single node
    - ingest
    - storage
    - query
          |
          v
   Local SSD / configured storage
~~~

Pros:
- Simple, few moving parts.
- Easy to deploy and upgrade.
- Low operational overhead.
- Suitable for edge/small sites or benchmarked workloads.

Limitations:
- The database is a single point of failure.
- CPU/RAM/I/O are shared across writes, queries, and compaction.
- Scaling is primarily vertical.
- Requires a clear backup and restore plan.

### 5.2. TSM Enterprise Cluster

~~~text
                 Applications
                      |
                Load balancer
                      |
          +-----------+-----------+
          |                       |
      Data node 1             Data node N
          |                       |
          +-----------+-----------+
                      |
              Replicated shards
                      |
             Meta node quorum
             (3 meta nodes)
~~~

Conceptual diagram: data nodes store shard replicas; meta nodes maintain metadata and cluster coordination. The exact topology must follow Enterprise version guidelines and failure domains. Do not place all meta/data nodes on a single host or single storage failure domain and treat it as HA.

### 5.3. InfluxDB 3 Enterprise Cluster

~~~text
                    Writers
                       |
                 Writer endpoint
                       |
              +--------+--------+
              |                 |
           Ingest 1          Ingest 2
              |                 |
              +--------+--------+
                       |
                Shared object store
                       |
              +--------+--------+
              |        |        |
           Query 1  Query 2  Query N
              |
          Reader endpoint

             Compactor node
             Process node(s)
~~~

This is a logical model. An InfluxDB Enterprise cluster can configure two nodes that handle both ingest and query for basic HA, or separate node roles by load. The shared object store must satisfy the consistency contract; nodes must share the same cluster identity and appropriate configuration.

### 5.4. Load Balancer and Client Design

A load balancer must only route requests to nodes capable of handling them. Ensure:
- The writer endpoint targets ingest-capable nodes.
- The reader endpoint targets query-capable nodes.
- Health checks verify more than open TCP sockets; they must reflect whether the node can accept requests.
- Client retries use backoff and jitter.
- Write retries account for idempotency and timestamp/series identity to avoid unintended duplicate data.
- Query timeouts match the query profile.
- Connection pools and concurrency limits align with backend capacity.

Do not route queries to ingest-only nodes or writes to query-only nodes if the node mode does not support that operation.

---

## 6. Calculating Resources by Workload Type

### 6.1. Ingest-Heavy Workloads

Indicators:
- Many concurrent writers.
- High points/second.
- Write latency rises during peaks.
- Elevated WAL/object-store writes and persistence.
- Few queries, or queries run on a separate system.

Priorities:
- Sufficient CPU for parsing/validation.
- Sufficient RAM for buffers and persistence.
- Stable SSD/IOPS for TSM.
- Network throughput and object-store request capacity for v3.
- Reasonable batch sizes to reduce HTTP overhead.
- InfluxDB 3 Enterprise ingest nodes if horizontal write scaling is needed.

Measure both average and peak writer concurrency. For InfluxDB 3 Enterprise, clustering documentation notes each concurrent writer can utilize roughly one IO thread for parsing; this is a tuning guideline for the Parquet engine and must be verified against your engine/version before applying.

### 6.2. Query-Heavy Workloads

Indicators:
- Continuous dashboard refreshes.
- Many long time-range queries.
- Group-by / high-cardinality filters.
- Complex aggregations and transformations.
- High query concurrency.

Priorities:
- CPU / DataFusion threads.
- Execution memory and query concurrency limits.
- File cache / OS page cache.
- Object-store latency and file layout for v3.
- Separating query nodes from ingest nodes when using Enterprise 3.
- Downsampling/rollups to reduce raw data scans.

Do not merely add RAM if queries are reading hundreds of millions of rows due to missing time predicates or non-selective tag filters. Optimizing queries and schema is usually cheaper than upgrading hardware.

### 6.3. Mixed Workloads

If writes and queries peak simultaneously:
- Benchmark write latency during dashboard refreshes.
- Benchmark query p95/p99 during ingest bursts.
- Check whether compaction contends for I/O with writes/queries.
- Limit query concurrency if needed to protect ingest.
- Separate node roles if Enterprise supports it and load warrants it.

### 6.4. Long-Term Retention Workloads

If raw data is retained for a long time:
- Estimate daily and total retention storage.
- Evaluate downsampling/rollups.
- Determine how frequently historical queries run.
- Use appropriate object storage for InfluxDB 3 if architecture permits.
- Provision for backup/restore transfers and storage costs.
- Configure lifecycle/retention according to database semantics; do not manually delete objects still referenced by the engine.

---

## 7. Scale-Up, Scale-Out, and Workload Isolation

### 7.1. When to Scale Up

Scale-up increases resources on an existing node:
- More CPU cores when CPU saturates.
- More RAM when index/cache/query memory causes pressure.
- Faster SSDs or higher IOPS/throughput when disk latency is the bottleneck.
- Better networking when object store or replication is constrained.

Scale-up involves minimal topology change, but is bounded by instance types, licensing, single-node availability, and resize downtime.

### 7.2. When to Scale Out

Scale-out adds nodes to distribute load. Only do this when the product and edition support clustering for that workload.

| Need | Scaling Direction |
| --- | --- |
| TSM OSS v1/v2 single-node hits limits | Scale up or evaluate an appropriate clustered product |
| InfluxDB Enterprise 1.x write/query scale and HA | Add data nodes following shard/replication architecture |
| InfluxDB 3 Core hits single-node limits | Scale up or evaluate Enterprise cluster |
| InfluxDB 3 Enterprise write saturation | Add ingest nodes and distribute writers |
| InfluxDB 3 Enterprise query saturation | Add query nodes |
| Compaction backlog | Adjust compactor resources/engine config; do not arbitrarily add compactors |
| Plugin processing saturation | Isolate or add process capacity per cluster/version limits |

Adding nodes does not always yield linear throughput gains. The shared object store, network, metadata/catalog, hot partitions, compaction, and query concurrency can still become shared bottlenecks.

### 7.3. Scale-Out Does Not Replace Schema Design

Before adding nodes:
- Measure series cardinality and tag value growth.
- Identify tags with nearly unique values.
- Check write batch sizes and concurrent writers.
- Optimize time ranges and projections.
- Downsample historical data when queries repeatedly scan raw data.
- Check retention/shard duration (TSM) and file layout (Parquet).

If the bottleneck stems from schema or full-scan queries, adding nodes may only increase cost and complexity.

---

## 8. Establishing Baselines and Benchmarking Before Production

### 8.1. Build a Representative Workload

A useful benchmark must represent:
- Real schema: measurements/tables, tag keys, fields, and cardinality.
- Real ingest: points/second, fields/point, batch size, writer count.
- Real queries: dashboard queries, ad hoc queries, time ranges, aggregations.
- Real retention: data lifetime and expiration/deletion.
- Real peaks: ingest bursts, dashboard refreshes, and compaction occurring together.

Do not benchmark with a single measurement, a single tag value, and `SELECT *` over a few minutes and extrapolate production capacity from that.

### 8.2. Benchmarking Steps

1. Record version, edition, storage engine, OS, CPU/RAM/storage/network.
2. Load a dataset with production-like cardinality and distribution.
3. Warm up the system before taking measurements.
4. Run ingest at average and peak levels.
5. Run representative query concurrency alongside ingest.
6. Measure p50/p95/p99 write and query latencies.
7. Measure CPU, RSS, IOPS, disk latency, network, and object-store requests.
8. Inspect WAL/cache/compaction backlog or Parquet persistence.
9. Run at least one representative retention/compaction cycle if possible.
10. Step up load incrementally to locate the saturation point.

### 8.3. Acceptance Criteria

| Metric | Target Criteria |
| --- | --- |
| Write latency | p95/p99 within SLA under peak load |
| Write errors | Do not increase under valid load |
| Query latency | p95/p99 meet targets per query class |
| CPU | Headroom remains for bursts and background jobs |
| RAM | No swapping/OOM; cache and execution pools do not thrash |
| Storage | Stable IOPS/latency; compaction/persistence keeps up |
| Network | No congestion node-to-node or to object store |
| Backlog | WAL, compaction, or persistence does not grow unbounded |
| Capacity | Meets retention and growth forecast with headroom |
| Recovery | Restore drill meets RTO and RPO |

Do not look at average latency alone. A system with a 10 ms average but a multi-second p99 can still cause dashboards and applications to time out.

### 8.4. Testing at 1.5x Expected Peak

One practical target is to benchmark at expected peak load and scale up to roughly 1.5x peak to observe headroom. This is an internal testing methodology, not a sizing factor guaranteed by InfluxData. If testing 1.5x peak is not possible, document the test boundary and residual risk.

---

## 9. Deployment Configuration and Infrastructure Operations

### 9.1. Bare Metal or VM

- Use reserved CPU/RAM sufficient for the database.
- Use SSD/block storage with committed IOPS/throughput.
- Monitor free disk space, inodes, latency, and queue depth.
- Separate WAL/data if the TSM architecture and workload benefit from it.
- Synchronize NTP.
- Restrict filesystem permissions to the service account.
- Isolate backup volumes from data volumes and failure domains.

Do not use NFS or shared filesystems for TSM clusters unless explicitly supported by product documentation.

### 9.2. Containers and Kubernetes

When running InfluxDB in containers:
- Use persistent volumes for data that must survive restarts.
- Do not store database data on the ephemeral container filesystem.
- Set CPU/memory requests and limits based on benchmarks.
- Verify the storage class provides adequate latency/IOPS.
- Use anti-affinity/topology spread for cluster nodes to avoid sharing a host/AZ if HA requires it.
- Configure appropriate readiness/liveness probes; avoid overly aggressive probes that cause restart loops during long queries.
- Manage secrets via Kubernetes Secrets or a secret manager; never bake tokens into images.
- Configure disruption budgets and rolling update strategies according to cluster design.
- Test upgrades and rollbacks in staging.

For TSM, ensure volumes cannot be detached or mounted read-write by multiple server processes simultaneously. For InfluxDB 3 Enterprise, nodes need the same shared object store and proper cluster config; persistent local paths may still serve engine/version-specific roles.

### 9.3. Multi-Zone and Failure Domains

HA must protect against independent failures:
- Host failure.
- Storage volume failure.
- Rack/zone outage.
- Network partition.
- Credential/object-store outage.

Place replicas/nodes in distinct failure domains where supported by the product. If all nodes and the object store endpoint depend on the same zone or credential, the topology still has a single point of failure.

Do not assume multi-zone automatically equals HA unless quorum, replication factor, object store consistency, and routing are properly designed.

---

## 10. Phased Rollout Plan

### Phase 1 — Discovery

- Measure average and peak ingest rates.
- Inventory cardinality and schema.
- Classify query workloads.
- Finalize retention, RPO, RTO, and availability targets.
- Select version/edition based on requirements.

### Phase 2 — Capacity Model

- Benchmark bytes/point.
- Calculate daily/monthly storage.
- Calculate WAL/index/cache/compaction headroom.
- Forecast 6–12 months ahead.
- Account for replica factor and backup storage separately.
- Select CPU/RAM/IOPS/network/object-store budgets.

### Phase 3 — Proof of Concept

- Stand up a small topology.
- Replay representative workloads.
- Verify write/query SLAs.
- Test node restarts and storage interruptions.
- Test backup/restore.
- Verify monitoring and alerting.

### Phase 4 — Production Rollout

- Provision persistent storage and object storage.
- Deploy nodes/cluster with proper roles.
- Configure secrets, TLS, firewalls, and load balancers.
- Set up monitoring.
- Run smoke tests.
- Shift a portion of ingest traffic.
- Monitor errors, latency, and backlog before ramping up traffic.

### Phase 5 — Growth Review

Monthly, or aligned with growth velocity:
- Compare actual growth against the forecast.
- Check p95/p99 latencies and resource headroom.
- Review series cardinality and query patterns.
- Check disk/object storage runway.
- Verify backup age and restore drills.
- Scale before hitting saturation.

---

## 11. Example Architectures by Scale

The following examples are conceptual topology patterns, not production configurations to copy verbatim.

### 11.1. Edge or Lab

- One InfluxDB OSS 2.x or InfluxDB 3 Core node.
- Persistent SSD/local disk.
- Telegraf sending batches.
- Periodic backups to another device/remote storage.
- Simple dashboards and alerts.

Only appropriate when node downtime fits within RTO and recovery from backup is acceptable.

### 11.2. Large TSM Workload Requiring HA

- InfluxDB Enterprise 1.x.
- Three meta nodes.
- Multiple data nodes sized for ingest, queries, shard distribution, and replication factor.
- SSD/block storage with stable IOPS.
- Load balancer / client retries.
- Independent monitoring and backup/restore drills.

Do not replace three meta nodes with two if quorum/HA is required per product guidance.

### 11.3. InfluxDB 3 Enterprise Separating Ingest and Query

Example cluster:
- Two ingest nodes handling writer traffic.
- Two query nodes serving dashboards and analytics.
- One compactor node per Parquet engine requirements.
- Shared object store satisfying consistency requirements.
- Separate load balancers for writes and queries.

If using the upgraded storage engine, verify compaction lease/distributed compaction behavior and version-specific settings before determining the number of compact nodes.

### 11.4. Scaling from One Enterprise Node to a Cluster

When transitioning from single-node `all` mode to multi-node:
- Plan node shutdown/transition per the migration guide.
- Replace the `all` node with dedicated-mode nodes.
- Manage node IDs/cluster ID per the version's transition procedure.
- Do not let two Parquet compactors write to the same cluster simultaneously.
- Verify catalog and object-store state before opening traffic.
- Test writes, reads, and HA after transition.

Do not simply launch a second `all`-mode node and point both at shared storage.

---

## 12. Common Capacity Issues

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Write latency spikes at peak | CPU parsing, WAL/storage latency, or batches too small | Measure writer concurrency, IOPS, batch size, and CPU |
| RAM grows with series count | High TSM index/cardinality | Audit tag cardinality and schema |
| High query p99 with low CPU | Storage/network/object-store latency or queries waiting on I/O | Measure disk/object-store latency and query plans |
| Query node CPU saturated | Excessive query concurrency/aggregations | Limit concurrency, optimize queries, add query nodes if Enterprise supports it |
| WAL backlog grows | Slow persist/snapshot or full/slow storage | Check WAL, cache, free disk space, and I/O |
| TSM compaction backlog | Compaction cannot keep up with ingest | Measure IOPS, compaction throughput, and concurrency |
| Slow Parquet persistence | Memory pool, DataFusion, or object store constrained | Measure memory, persistence latency, and object-store metrics |
| Object-store requests throttled | Connection/request rate exceeds quota | Check quotas, retries, connection limits, and provider metrics |
| New nodes do not improve throughput | Shared bottleneck in storage, network, or schema | Measure shared bottlenecks before adding nodes |
| Disk full despite retention set | Compaction temp space, WAL, backups, or retention not yet freed | Analyze each directory/volume and engine cleanup |
| Failover does not work | OSS single-node mistaken for HA cluster | Choose an HA-capable product/topology and test failures |
| Restore takes too long | Large backup, slow network, or target lacks I/O | Benchmark restore, increase bandwidth/IOPS, and practice DR |

---

## 13. Practical Exercise: Sizing for a Sensor System

Assumptions:
- 20,000 sensors.
- Each sensor sends 1 point every 10 seconds.
- Each point has 4 fields.
- Raw data retention is 30 days.
- Dashboards view 15-minute and 24-hour windows.
- Sensor count is expected to grow 8% per month.

### Step 1 — Calculate Ingest

~~~text
points_per_second = 20,000 / 10 = 2,000
fields_per_second = 2,000 × 4 = 8,000
points_per_day = 2,000 × 86,400 = 172,800,000
~~~

With 500-point batches, the average write request rate is roughly 4 requests/second.

### Step 2 — Measure bytes/point

Create a dataset with production-like schema and tag distribution. Write enough data for TSM compaction or Parquet persistence to occur, then measure storage growth.

Suppose the benchmark measures 18 bytes/point after persistence:

~~~text
daily_storage = 172,800,000 × 18
              = 3,110,400,000 bytes
              ≈ 3.11 GB/day

30_day_base = 3.11 × 30
            ≈ 93.3 GB
~~~

This is the baseline data volume under benchmark assumptions. Add headroom for WAL, index, compaction, growth, and backups according to the actual architecture.

### Step 3 — Estimate 12-Month Growth

At 8% monthly compounded growth, year-end ingest increases by a factor of `(1.08)^12`, approximately 2.52x the current rate. Capacity must be provisioned for end-of-period peak and retention, not just day-one ingest.

### Step 4 — Choose Architecture

If the system can tolerate downtime within RTO:
- Start with a benchmarked OSS 2.x or InfluxDB 3 Core node.
- Use persistent SSD or suitable object storage.
- Maintain off-host backups and restore drills.

If HA and horizontal scaling are needed:
- Evaluate the appropriate Enterprise edition for your InfluxDB generation.
- For InfluxDB 3 Enterprise, separate ingest/query roles when benchmarks show contention.
- Configure the shared object store and failure domains per requirements.

### Step 5 — Validate

- Run 2,000 points/second.
- Ramp up to expected peak and roughly 1.5x peak during testing.
- Run concurrent dashboard queries simultaneously.
- Measure p95/p99 write/query latencies.
- Monitor CPU/RAM/IOPS/network/object-store latency.
- Verify retention enforcement and disk/object growth.
- Run a restore drill.

### Completion Criteria

- [ ] Calculated points/second, fields/second, and requests/second.
- [ ] Measured cardinality and query concurrency.
- [ ] Measured bytes/point after persistence/compaction.
- [ ] Estimated storage across retention and growth.
- [ ] Accounted for WAL/index/cache/compaction/backup headroom.
- [ ] Distinguished scale-up from scale-out.
- [ ] Distinguished OSS single-node from Enterprise HA clusters.
- [ ] Understood InfluxDB 3 Enterprise node roles.
- [ ] Verified object store consistency if using a v3 cluster.
- [ ] Benchmarked with a representative workload.
- [ ] Established baseline p95/p99, error rates, and resource headroom.
- [ ] Documented monitoring, backup, restore, and rollback plans.

---

## 14. Production Checklist

### Workload and Capacity

- [ ] Average and peak ingest rates measured.
- [ ] Points/s, fields/s, and requests/s distinguished.
- [ ] Cardinality and tag growth inventoried.
- [ ] Query types, concurrency, and time ranges classified.
- [ ] Retention and downsampling defined.
- [ ] Bytes/point measured on representative data.
- [ ] 6–12 month growth forecast includes headroom.

### Infrastructure

- [ ] Sufficient CPU for concurrent ingest/query/compaction.
- [ ] Sufficient RAM for index, buffers, query execution, and cache.
- [ ] SSD/IOPS or object-store throughput meets benchmark targets.
- [ ] Network sufficient for ingest, queries, replication, and backups.
- [ ] Data/WAL/object storage have independent capacity and monitoring.
- [ ] Persistent volumes and failure domains properly designed.
- [ ] NTP, DNS, TLS, firewalls, and secret management ready.

### Architecture and HA

- [ ] Confirmed exact version/edition/storage engine.
- [ ] OSS single-node is not treated as an HA cluster.
- [ ] TSM Enterprise has proper meta/data topology and replication.
- [ ] InfluxDB 3 Enterprise has a shared object store with required semantics.
- [ ] Ingest/query/compact/process modes match version.
- [ ] Compactor topology matches engine.
- [ ] Load balancer routes to nodes with appropriate modes.
- [ ] Node/zone failures and client retries tested.

### Operations

- [ ] Benchmarked at peak and burst loads.
- [ ] Write/query p95/p99 tracked.
- [ ] CPU/RAM/IOPS/network and object-store metrics monitored.
- [ ] WAL/compaction/persistence backlogs monitored.
- [ ] Capacity runway and alerts configured.
- [ ] Off-host backups and restore drills in place.
- [ ] Upgrade/rollback plans documented.
- [ ] Runbooks and on-call owners assigned.

**Key takeaway:** Good sizing starts from measured workloads, not from a template machine configuration. InfluxDB OSS 1.x/2.x are single-node; InfluxDB Enterprise 1.x and InfluxDB 3 Enterprise provide clustering via distinct mechanisms; InfluxDB 3 Core remains a single-node option. Only scale horizontally when the edition and storage architecture support it, and always benchmark ingest, queries, persistence/compaction, and recovery together.

## Official References

1. [InfluxDB OSS v1 — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/) — CPU, RAM, IOPS, writes, queries, cardinality, and storage estimates.
2. [InfluxDB OSS v1 — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/clusters/) — OSS 1.x clustering limitations and Enterprise options.
3. [InfluxDB Enterprise v1 — Installation requirements](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation_requirements/) — meta nodes, connectivity, NTP, SSD/IOPS, and storage constraints.
4. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — write path, WAL, cache, and TSM.
5. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — CPU threads, execution memory, file cache, and workload examples.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — query concurrency and version-specific resource limits.
7. [InfluxDB 3 Core — Object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — S3/GCS/Azure/MinIO and consistency requirements.
8. [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — HA, shared object store, node roles, and cluster patterns.
9. [InfluxDB 3 Enterprise — Cluster node configuration](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — ingest/query/compact/process modes, thread allocation, and scale-out.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — node modes and configuration reference.
11. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — WAL, queryable buffer, Parquet persistence, and cache.
12. [InfluxDB 3 Enterprise — Product capabilities](https://docs.influxdata.com/influxdb3/enterprise/) — HA, read replicas, and differences from Core.
