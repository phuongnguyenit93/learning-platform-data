# Single-Node Limits of OSS or Core and Options When HA Is Needed

> **Chapter: Deployment and Scaling.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. It clarifies the architectural limits of InfluxDB OSS 1.x/2.x and InfluxDB 3 Core in single-node deployments, distinguishes resource scaling from high availability (HA), and guides choosing the right architecture when a single server is no longer sufficient. The focus is on real HA options in InfluxDB Enterprise v1 and InfluxDB 3 Enterprise, alongside managed and Kubernetes options.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish single-node, scale-up, scale-out, HA, and disaster recovery (DR).
2. Explain why InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core do not form an HA cluster on their own.
3. Identify single-node bottlenecks in CPU, RAM, disk I/O, network, ingest, and query concurrency.
4. Distinguish object storage from replication and failover.
5. Evaluate why a standalone load balancer does not turn two OSS/Core instances into a database cluster.
6. Describe the meta nodes/data nodes architecture of InfluxDB Enterprise v1.
7. Choose an appropriate replication factor (RF) and write consistency level in Enterprise v1.
8. Explain Raft quorum, hinted handoff, and how a cluster reacts when a node disconnects.
9. Describe the minimum two-node HA configuration for InfluxDB 3 Enterprise.
10. Identify requirements for shared object store, cluster ID, node ID, and server modes.
11. Distinguish ingest nodes, query nodes, and compactor nodes.
12. Choose among self-managed Enterprise, InfluxDB Clustered on Kubernetes, and managed services.
13. Build a roadmap from single-node to HA without confusing backups with replication.
14. Design failover tests, RPO/RTO targets, and operational runbooks.

## 2. Concepts That Must Be Kept Distinct

The terms below are often used interchangeably, yet they describe distinct capabilities.

| Concept | Meaning | Example |
|---|---|---|
| Single-node | One process/instance serving data on one machine | InfluxDB OSS 2.x or InfluxDB 3 Core |
| Scale-up (vertical scaling) | Increasing resources on the same node | Adding CPU, RAM, NVMe, IOPS |
| Scale-out (horizontal scaling) | Adding nodes to split load or distribute data | Adding data nodes or query nodes |
| Replication | Maintaining multiple copies of data across nodes | RF=2 in InfluxDB Enterprise v1 |
| High availability (HA) | Service continues operating when a component/node fails within design bounds | Two InfluxDB 3 Enterprise nodes sharing an object store |
| Disaster recovery (DR) | Recovering after a major outage or loss of data/infrastructure | Restoring a backup to a new host |
| Load balancing | Distributing requests across endpoints | Load balancer in front of two query nodes |
| Backup | A copy for restoring to a specific point in time | Portable backup or object-store backup |

### 2.1. HA Is Not the Same as Backup

Backups recover data after accidental deletion, corruption, or host loss. They do not automatically take over live requests when the primary node fails.

HA requires another node ready to accept traffic with access to the necessary data. A system with hourly backups but only one server still suffers substantial downtime when that server goes down. Conversely, an HA cluster still needs independent backups to handle accidental deletes, logic bugs, catalog corruption, or shared-storage outages.

### 2.2. A Load Balancer Does Not Create Replication

Suppose you have two independent OSS instances:

- A client sends a write to node A.
- The load balancer sends the next query to node B.
- If A and B do not hold the same data, the client may read missing data or see a different state.

A load balancer only distributes network requests. It does not synchronize shards, metadata, users, retention policies, or WALs across instances. Health checks also only prove an endpoint responds; they do not prove a standby node holds complete data.

To run two OSS/Core instances as active-passive, you must build your own data replication pipeline, authoritative-node selection, split-brain prevention, traffic cutover, and data reconciliation. That is an application/operations-owned solution, not a native OSS/Core clustering feature.

## 3. Single-Node Limits by Generation

| Product | Self-Managed Model | Native Clustering / Replication | Key Takeaway |
|---|---|---|---|
| InfluxDB OSS 1.x | Single-node | No | OSS 1.13 does not support clustering; replication factor in retention policies creates no replicas |
| InfluxDB OSS 2.x | Single-node | No | TSM, buckets, and Flux do not make OSS a cluster |
| InfluxDB 3 Core | Single-node | No | Can store Parquet on local disk or object storage, but Core remains a single node |
| InfluxDB Enterprise v1 | Cluster or single-node | Yes | Meta nodes, data nodes, RF, and consistency |
| InfluxDB 3 Enterprise | Single-node or multi-node | Yes | Shared object store, read replicas, ingest/query/compact modes |
| InfluxDB Clustered | Kubernetes cluster | Yes | Commercial product deployed and managed on Kubernetes |
| InfluxDB Cloud Dedicated | Managed cluster | Yes | InfluxData operates a single-tenant cluster |

Official documentation defines InfluxDB OSS 1.13 as single-node with no clustering support. InfluxDB OSS v2 is likewise a self-managed single-node model. InfluxDB 3 Core is the open-source single-node edition of the v3 engine.

### 3.1. Replication Factor in OSS 1.x Provides No HA

In InfluxDB OSS 1.x, the retention policy creation statement accepts a REPLICATION clause because InfluxQL shares syntax with Enterprise. However, OSS 1.13 has only one node; the replication factor creates no extra copies. InfluxData documentation directs setting REPLICATION 1 or omitting the clause in OSS.

OSS-only example:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT
```

This statement configures retention duration and shard duration. It creates no standby node. Never set REPLICATION 2 in OSS and assume your data has two copies.

### 3.2. Object Storage Alone Does Not Turn Core into a Cluster

InfluxDB 3 Core can store Parquet data on a local filesystem or supported object stores such as S3, Azure Blob Storage, and Google Cloud Storage. That is a choice of storage location.

Core remains single-node. A shared object store does not give Core:

- Multiple servers coordinating ingest and queries together.
- Read replicas.
- Failover between servers.
- Cluster state synchronization.
- Workload distribution across ingest nodes and query nodes.

Multi-node and HA capabilities belong to InfluxDB 3 Enterprise or InfluxDB Clustered. Never run multiple Core processes pointing to the same data directory or treat S3 usage as replication.

## 4. Where Does a Single Node Hit Limits?

A single node can serve small and medium workloads well if resources are sized properly. Limits appear when multiple workload types compete on one machine.

### 4.1. CPU

CPU handles:

- Line Protocol parsing and ingest.
- Tag/field processing, indexing, and metadata.
- Query execution, filtering, aggregation, and serialization.
- Compaction and background maintenance.
- TLS, authentication, and request handling.

When both ingest and queries grow, CPU spent on queries can raise write latency, or ingest can starve dashboards of CPU. Adding cores extends vertical scale-up, but cannot remove the ceiling of a single machine.

### 4.2. RAM

RAM is used for caches, metadata/indexes, query execution, and buffers. TSM/TSI in InfluxDB 1.x/2.x carries series/index management overhead; rising cardinality increases memory pressure. InfluxDB 3 uses a different storage architecture, yet a single node still has bounded memory pools, caches, and query concurrency.

A query grouping across many tags or scanning a large time range can consume substantial memory. If several heavy queries run concurrently, a single node can suffer resource contention or OOM.

### 4.3. Disk and I/O

A single node must simultaneously serve:

- WAL and the write path.
- TSM/Parquet files.
- Compaction and file maintenance.
- Read amplification from queries.
- Backups, restores, and filesystem operations.

Full disks or low IOPS degrade both writes and queries. With InfluxDB 3 Core, using an object store separates long-term storage from local disk, but does not eliminate network, CPU, and resource constraints on the sole server.

### 4.4. Network and Failure Domains

A single node presents a single endpoint to applications. Losing a network interface, VM, host, rack, or infrastructure zone makes the entire endpoint unreachable.

Running two containers on the same host does not create host-level HA. Running two VMs on the same physical host does not protect against physical server failure. HA must spread nodes across independent failure domains matching your protection goals.

### 4.5. Limits Depend on the Whole Workload, Not Just Write Rate

Evaluate capacity across multiple dimensions:

| Dimension | Question to Answer |
|---|---|
| Field writes/second | What are the average and peak ingest rates? |
| Query requests/second | How many concurrent dashboards/API/batch queries run? |
| p95/p99 latency | Do queries and writes meet SLA? |
| Series cardinality (TSM) | What is the series count and series growth rate? |
| Storage growth | How many GB/day does compressed data grow? |
| CPU/RAM | Is there headroom when compaction and queries run together? |
| Disk IOPS/latency | Are writes and reads bottlenecked by storage? |
| Network | Is there enough bandwidth to clients, backups, and object storage? |

InfluxDB OSS 1 sizing docs cite reference points such as exceeding 750,000 field writes/second, more than 100 moderate queries/second, or cardinality above 10 million series as indicators that a workload may outgrow a single node. These are reference markers from the OSS 1 sizing guide, not hard limits or guarantees across all hardware, versions, or workloads. Do not apply these numbers directly to InfluxDB 2.x or Core.

## 5. When Is Single-Node Still the Right Choice?

A single node is often appropriate when:

- Data supports development, test, or lab environments.
- An edge gateway collects data at a single plant/site and can buffer during disconnects.
- Workloads have moderate ingest/query rates and have been load-tested.
- Downtime during maintenance or machine replacement is acceptable.
- Independent backups and rehearsed restore procedures exist.
- Budget or operational complexity makes a cluster impractical.

You do not need a cluster simply because a system has many measurements or dashboards. You need a cluster when availability, throughput, storage, workload isolation, or maintenance window requirements exceed what one node can deliver.

### 5.1. Scale Up Before Scaling Out

Before changing architecture, check:

1. Do queries have appropriate time ranges and filters?
2. Does the schema cause excessive cardinality or group counts?
3. Are ingest clients batching properly?
4. Are dashboards refreshing too aggressively?
5. Are retention and downsampling policies appropriate?
6. Does disk storage provide enough IOPS and capacity?
7. Do RAM and CPU have headroom for peak hours?

If the bottleneck comes from inefficient queries, adding nodes may raise costs without fixing the root cause. If the workload is already optimized yet still hits hardware limits, upgrading machine specs may be the next step before moving to a cluster.

## 6. HA Options When OSS/Core Are Not Enough

| Option | When Appropriate | Main Limitations |
|---|---|---|
| Cold standby + backup/restore | RTO/RPO measured in recovery duration is acceptable | No instant failover; data since last backup can be lost |
| Application-managed active-passive | Team can manage replication and failover logic | Must handle lag, split-brain, promotion, and reconciliation manually |
| Dual-write to two OSS/Core nodes | Workload tolerates partial success and has reconciliation | No distributed transaction; data can diverge |
| InfluxDB Enterprise v1 | Must retain InfluxQL/Kapacitor ecosystem and need v1 clustering | Commercial; requires operating meta/data nodes |
| InfluxDB 3 Enterprise | Need v3 HA, read replicas, SQL/InfluxQL, and scale-out | Commercial; requires shared object store with proper semantics |
| InfluxDB Clustered | Want v3 clustering on Kubernetes | Commercial; requires Kubernetes expertise and cluster operations |
| InfluxDB Cloud Dedicated | Want a provider-managed single-tenant cluster | Managed service with contract-based pricing |

### 6.1. Cold Standby

Cold standby maintains a spare host that does not serve live traffic. When the primary host is lost:

1. Identify the latest usable backup.
2. Restore onto the standby host.
3. Verify databases, schema, and queries.
4. Repoint DNS/load balancer/client endpoints.
5. Confirm ingest resumes.

This is DR, not instant HA. RPO depends on backup frequency, and RTO depends on restore, verification, and traffic cutover duration.

### 6.2. Application-Managed Active-Passive

You can run a primary node and a standby node and use external tooling to synchronize data. However, you must design:

- The replication mechanism and acceptable replication lag.
- Which node is authoritative for accepting writes.
- How to prevent both nodes from becoming primary simultaneously.
- How to handle writes succeeding on one node and failing on the other.
- How to sync metadata, tokens, retention policies, tasks, and configs.
- Promotion/failback and data reconciliation procedures.

Never use file sync or copying a live data directory as a replication protocol. Never mount the same data directory into two InfluxDB processes.

### 6.3. Dual-Write Is Not a Distributed Transaction

Applications can write the same point to two independent OSS/Core nodes. This can help in some fault-tolerant pipelines, but introduces scenarios such as:

- Node A writes successfully while node B times out.
- Client retries produce inconsistent results.
- One node stays disconnected for an extended period.
- The two nodes diverge in retention or schema configuration.
- Applications read from both nodes and receive different results.

If using dual-write, you need idempotent writes, bounded retries, durable queues, lag monitoring, and a reconciliation process. Do not represent it as native InfluxDB OSS/Core HA.

## 7. HA with InfluxDB Enterprise v1: Meta Nodes and Data Nodes

InfluxDB Enterprise v1 extends OSS v1 with a cluster composed of two process groups:

- **Meta nodes:** hold shared cluster metadata.
- **Data nodes:** store time-series data, replicate shards, and serve queries.

The two groups have distinct roles. Meta nodes use Raft for metadata consensus; data nodes exchange and replicate data over an internal protocol.

### 7.1. Meta Nodes and Quorum

Meta nodes store information about:

- Cluster nodes and roles.
- Databases and retention policies.
- Shards/shard groups and replica locations.
- Users, permissions, and continuous queries.

Raft requires quorum, so the meta node count should be odd. InfluxData documentation recommends three meta nodes for most HA deployments:

- Three meta nodes maintain quorum if one node fails.
- Losing two of three meta nodes breaks quorum for metadata operations.
- When quorum is lost, the cluster may still handle some basic reads/writes, but cannot perform metadata changes such as creating databases, users, or new shards until quorum is restored.

The three meta nodes must reside on independent servers/failure domains. Running three processes on the same host does not protect against host failure.

### 7.2. Data Nodes and Replication Factor

Data nodes store time-series data. A retention policy's replication factor determines how many copies of each shard exist across data nodes.

Examples:

- Two data nodes, RF=2: each shard has two copies across the two nodes.
- Four data nodes, RF=2: shards are distributed across the cluster, with two copies per shard.
- RF=1: no second copy; the cluster cannot protect a shard if the node holding its sole copy is lost.

For a shard's data to remain accessible, the replication factor must exceed the number of unavailable data nodes holding that shard. RF=2 maintains one accessible copy if one of the two data nodes holding a shard goes down.

Creating a retention policy with RF=2:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 2
SHARD DURATION 1d
DEFAULT
```

This statement is for InfluxDB Enterprise v1 clusters. In OSS v1, REPLICATION creates no extra copies because there is only one node.

### 7.3. Write Consistency

InfluxDB Enterprise v1 supports consistency levels on HTTP write requests. The consistency level determines when the server returns success to the client:

| Consistency | Success Condition | Trade-off |
|---|---|---|
| any | A replica writes successfully or the receiving node queues the write in hinted handoff | Prioritizes write availability; may return success before all replicas receive the data |
| one | At least one replica actually writes successfully | Rejects queuing to hinted handoff alone |
| quorum | A majority of replicas write successfully | Useful when RF is greater than 2 |
| all | All replicas write successfully | Stricter durability, but fails writes if any replica is unavailable |

With RF=2, quorum equals all because a majority of two replicas is both. With RF=3, quorum requires at least two replicas.

Consistency level does not replace replication factor. RF sets the number of copies; consistency sets the condition for acknowledging a write. Choose the level matching your durability needs and tolerance for write failures.

### 7.4. Hinted Handoff

When a data node is temporarily unreachable, a receiving node can store writes in an on-disk hinted handoff queue. Once the target node recovers, the queue replays to synchronize replicas.

Metrics to monitor:

- Size and age of the hinted handoff queue.
- Queue growth rate and drain rate.
- Write latency during node recovery.
- Disk headroom on healthy nodes.

A returning node must handle both live traffic and backlogged hinted writes. Without sufficient resource headroom, replica recovery can lag for a long time.

### 7.5. Adding Data Nodes Does Not Rebalance Existing Shards

In Enterprise v1, shard group placement and replication are decided when the shard group is created. Adding a data node does not automatically relocate existing shard groups.

New shard groups will use the updated cluster/retention policy configuration. If you need to change currently open shard groups, Enterprise provides administrative tools such as `influxd-ctl truncate-shards` to close active shard groups and open new ones under the new topology. This is a planned operational procedure requiring version-specific documentation review; never run it casually in production.

### 7.6. Queries in a v1 Cluster

The data node receiving a query coordinates reading shards from nodes holding replicas. Query fragments can execute in parallel on shard-owning nodes, and the coordinator merges the results.

Consequently, a cluster can scale query capacity when data is distributed across multiple data nodes. However, query fan-out incurs network cost and the coordinator still merges results. Not every query speeds up automatically when adding nodes; benchmark your actual workload.

### 7.7. Reference Enterprise v1 Topology

```mermaid
flowchart TB
    C[Clients / Telegraf / Dashboards] --> LB[Load balancer]
    LB --> D1[Data node 1]
    LB --> D2[Data node 2]
    D1 <--> D2
    D1 --> M1[Meta node 1]
    D1 --> M2[Meta node 2]
    D1 --> M3[Meta node 3]
    D2 --> M1
    D2 --> M2
    D2 --> M3
    M1 <--> M2
    M2 <--> M3
    M1 <--> M3
```

A baseline HA v1 topology typically consists of three meta nodes and at least two data nodes. Meta nodes and data nodes must run on independent hosts. The load balancer routes requests to data nodes; nodes coordinate among themselves via metadata and replication configuration.

## 8. HA with InfluxDB 3 Enterprise

InfluxDB 3 Core is single-node. InfluxDB 3 Enterprise adds HA, read replicas, and multi-node deployments.

A key difference from Enterprise v1 is that the v3 data architecture uses object storage as shared storage. In a multi-node deployment, nodes connect to the same object store and share the same cluster ID. Never share a local data directory across multiple processes.

### 8.1. Basic HA Requires at Least Two Nodes

InfluxDB 3 Enterprise documentation describes a basic HA setup with at least two nodes:

- Both nodes accept writes and serve queries.
- Both connect to the same shared object store.
- Nodes act as read replicas, able to read data from the shared object store.
- One node is designated to run compaction in the basic topology.

If one node stops, the surviving node can continue serving traffic as long as the object store and shared infrastructure remain available.

Two processes on the same host do not provide host-level HA. Place nodes on independent hosts/zones to protect against the corresponding failure domains.

### 8.2. Shared Object Store Is Mandatory

Multi-node InfluxDB 3 Enterprise requires a shared object store, such as:

- Amazon S3 or S3-compatible storage like MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

The `file` object store supports single-node only. Never share `--data-dir` across multiple nodes, even via NFS or a network filesystem.

Every node in the cluster needs:

- The same `--cluster-id`.
- A distinct, unique `--node-id`.
- Identical object store/bucket/container settings.
- Credentials with appropriate permissions on the object store.
- Stable network connectivity to the object store and peer nodes.

Two-node example sharing an S3 bucket:

```bash
# Node 1: ingest, query, and compaction
influxdb3 serve \
  --node-id node-01 \
  --cluster-id telemetry-prod \
  --mode ingest,query,compact \
  --object-store s3 \
  --bucket influxdb-prod

# Node 2: ingest and query
influxdb3 serve \
  --node-id node-02 \
  --cluster-id telemetry-prod \
  --mode ingest,query \
  --object-store s3 \
  --bucket influxdb-prod
```

This example illustrates topology structure. Supply S3 credentials via environment variables or a secret manager per your environment standards; never hard-code access keys in scripts or repositories. The two nodes must run on separate hosts accessing the same bucket. Node IDs must not collide.

### 8.3. The Object Store Is a Critical HA Component

In InfluxDB 3 Enterprise, the object store is the source of truth for catalog state. The cluster relies on strict object-store consistency semantics:

- Strong read-after-write: GET after a successful PUT must see the new object.
- Strong list-after-write: LIST after a successful PUT must see the new key.
- Conditional PUT: concurrent creates on the same key must serialize so only one succeeds.

If an object store fails these semantics, the cluster can suffer stale catalogs, node startup warnings, or catalog split-brain. Therefore, never select an object store solely because it exposes an S3-compatible API.

Starting in InfluxDB 3 Enterprise 3.10, a validation command is available:

```bash
influxdb3 debug object-store-check \
  --object-store s3 \
  --bucket influxdb-prod \
  --check-prefix ha-validation
```

This check creates and deletes synthetic test objects under the specified prefix. Credentials require read, write, list, and delete permissions on that prefix. Run it under approved change/test procedures using a dedicated test prefix; never target a prefix holding business data.

Beyond semantics, the object store must have suitable durability, redundancy, lifecycle policies, and network availability. If the object store goes down, all InfluxDB nodes lose access to their shared data simultaneously; adding query nodes will not fix a shared-storage outage.

### 8.4. Server Modes: ingest, query, compact, and process

InfluxDB 3 Enterprise allows separating node roles via `--mode`:

| Mode | Role |
|---|---|
| ingest | Accepts writes and parses line protocol |
| query | Executes queries and returns results |
| compact | Runs compaction and optimizes stored data |
| process | Executes Processing Engine plugins |
| all | Runs all functions; intended for single-node Enterprise, do not use as the default per-node mode in a cluster |

One node can run multiple modes. Single-node Enterprise typically uses `--mode all`; in a cluster, explicitly list each node's modes instead of `all`. As clusters grow, separating ingest and query allows each tier to size resources for its workload.

### 8.5. Two Read-Write Nodes for Basic HA

Simple topology:

```mermaid
flowchart TB
    Clients[Telegraf / Applications / Dashboards] --> LB[Load balancer]
    LB --> N1[Enterprise node 1: ingest + query + compact]
    LB --> N2[Enterprise node 2: ingest + query]
    N1 --> S3[(Shared S3 / Azure / GCS)]
    N2 --> S3
```

Both nodes write to and read from the object store. One node runs compaction. If the compacting node fails, ingest/query on the surviving node can continue serving per topology; however, compaction may pause until that role is restored or shifted per version guidance.

### 8.6. Isolating the Compactor to Reduce Resource Contention

Compaction can consume significant CPU, memory, and I/O. For larger workloads, add a dedicated compactor node:

- Two read-write nodes serve ingest/query.
- One compactor-only node runs `--mode compact`.
- All share the same cluster ID and object store.

In the standard Parquet topology described in clustering documentation, only one node may run compaction in the cluster. The upgraded storage engine has its own distributed compaction mechanisms depending on the release; never enable multiple compactors based on another engine's examples.

### 8.7. Scaling Ingest and Query Independently

In a specialized cluster:

- Route writes to ingest nodes.
- Route queries to query nodes.
- Place a load balancer or service discovery in front of each endpoint group.
- Scale ingest nodes based on writer concurrency and line protocol parsing throughput.
- Scale query nodes based on query concurrency, DataFusion threads, and memory pools.

Example configuring two ingest nodes:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id telemetry-prod \
  --mode ingest \
  --object-store s3 \
  --bucket influxdb-prod

influxdb3 serve \
  --node-id ingest-02 \
  --cluster-id telemetry-prod \
  --mode ingest \
  --object-store s3 \
  --bucket influxdb-prod
```

Example configuring two query nodes:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id telemetry-prod \
  --mode query \
  --object-store s3 \
  --bucket influxdb-prod

influxdb3 serve \
  --node-id query-02 \
  --cluster-id telemetry-prod \
  --mode query \
  --object-store s3 \
  --bucket influxdb-prod
```

These commands illustrate mode and cluster identity. Production also requires credential setup, bind addresses, internode connectivity, memory/thread tuning, TLS, and service management matching the exact release.

### 8.8. Workload Isolation Topology

```mermaid
flowchart TB
    Writers[Telegraf / Write clients] --> WLB[Write load balancer]
    WLB --> I1[Ingest node 1]
    WLB --> I2[Ingest node 2]
    I1 --> OS[(Shared object store)]
    I2 --> OS
    OS --> Q1[Query node 1]
    OS --> Q2[Query node 2]
    OS --> CP[Compactor node]
    Readers[Dashboards / SQL clients] --> QLB[Query load balancer]
    QLB --> Q1
    QLB --> Q2
```

This topology isolates write and query workloads. Query nodes can scale as dashboards/reports grow, while ingest nodes can scale as writers or ingest rates grow. Because the object store remains a shared dependency, it must be monitored and engineered for high availability independently.

## 9. How Enterprise v1 and Enterprise v3 Differ

| Topic | InfluxDB Enterprise v1 | InfluxDB 3 Enterprise |
|---|---|---|
| Storage engine | TSM/TSI | Parquet/object storage and DataFusion |
| Metadata/control | Meta nodes, Raft quorum | Catalog in object store and cluster synchronization |
| Data placement | Shard groups distributed across data nodes | Nodes access a shared object store |
| Replication/HA | RF on retention policies, data replicas | Read replicas and multi-node shared object store |
| Query scaling | Data nodes distribute queries by shard/replica | Add query nodes reading shared object store |
| Ingest scaling | Add data nodes, RF, and shard placement | Add ingest nodes behind load balancer |
| Compaction | TSM compaction per data node/shard | Compactor mode, depending on storage engine/release |
| Metadata quorum | Typically three meta nodes to survive one node loss | Does not use v1's three-meta-node Raft model |
| Minimum HA | Typically 3 meta + 2 data nodes | Minimum 2 nodes for basic HA |

Do not apply Enterprise v1's replication factor model to Enterprise v3. The two generations have distinct storage architectures and HA mechanisms.

## 10. Single-Node Enterprise Is Still Not HA

Installing InfluxDB Enterprise on a single server unlocks Enterprise software features, yet a single server remains a single point of failure.

In Enterprise v1, one meta node and one data node do not utilize cluster HA. In Enterprise v3, one node running `--mode all` is a single-node Enterprise deployment. Achieving HA requires multiple nodes meeting the corresponding topology and object-store requirements.

An Enterprise license does not automatically create redundancy. HA comes from node count, replication/read replicas, reliable shared storage, proper routing, and tested failover.

## 11. Selecting a Product Based on Requirements

| Requirement | Suitable Option | Rationale |
|---|---|---|
| Lab, development, small edge | InfluxDB OSS or Core | Simple single-node without HA requirements |
| Existing OSS 1.x, no HA needed yet | Stay on OSS 1.x | No architectural change needed if workload and RPO/RTO fit |
| OSS 1.x needing cluster while keeping InfluxQL/Kapacitor | InfluxDB Enterprise v1 | v1 clustering, meta/data nodes, and RF |
| OSS 2.x needing Flux with moderate load | Stay on OSS 2.x single-node or choose suitable managed service | No native cluster HA in OSS v2 |
| Core features suffice but v3 HA is needed | Upgrade to InfluxDB 3 Enterprise | Adds multi-node, read replicas, and HA |
| Self-managed v3 without Kubernetes | InfluxDB 3 Enterprise | Multi-node on VMs/hardware with shared object store |
| Organization already operates Kubernetes | InfluxDB Clustered | v3 cluster deployed and managed on Kubernetes |
| Want a managed single-tenant cluster | InfluxDB Cloud Dedicated | Provider-operated cluster |
| Small multi-tenant self-service workload | InfluxDB Cloud Serverless | Multi-tenant managed v3; verify SLA and feature fit |

Current product selection guidance recommends InfluxDB 3 Enterprise for new production workloads needing v3 capabilities; Core is intended for free/open-source single-node, edge, or non-critical workloads. For a single-tenant managed service, evaluate Cloud Dedicated. Do not confuse multi-tenant Cloud Serverless with single-tenant Cloud Dedicated clusters.

## 12. Path from Core to Enterprise

InfluxDB 3 Core has an upgrade path to Enterprise. Current documentation notes data and plugins are compatible without data migration when following the proper upgrade procedure. However:

- You must back up the data directory before upgrading.
- Record all startup options and plugin configurations.
- Enterprise requires a cluster ID.
- After upgrading, downgrading back to Core is unsupported; returning to Core requires restoring a pre-upgrade backup.
- Upgrading the binary to single-node Enterprise does not automatically create an HA topology.
- Moving to multi-node requires planning shared object storage, node identities, networking, load balancing, and mode assignments.

Product upgrades and topology expansion are two separate steps requiring separate planning. Never add nodes to production merely by copying a Core data directory to another host.

## 13. Decision Workflow for Leaving Single-Node

### Step 1 — Define Availability Requirements

Answer:

- How much monthly downtime can the service tolerate?
- Is downtime during upgrades or maintenance acceptable?
- Can ingest stop if a single host fails?
- Must dashboards/queries keep serving during a node outage?
- What are the target RPO and RTO?

If the application tolerates recovering from backup in a few hours, single-node with solid DR may suffice. If writes/queries must continue when a node fails, choose an HA architecture.

### Step 2 — Identify Why Limits Were Reached

Distinguish among:

- CPU saturation from ingest.
- Heavy query concurrency or expensive query plans.
- RAM/index/cardinality pressure.
- Disk IOPS or capacity.
- Network or object-store latency.
- Downtime because one node is a single failure domain.

If only queries are bottlenecked, InfluxDB 3 Enterprise can scale query nodes independently. If ingest is bottlenecked, add ingest nodes or optimize batching/IO threads. If the goal is surviving host failures, you need an HA topology, not just more CPU.

### Step 3 — Choose Data Model and Product

- Stable v1 InfluxQL/Kapacitor workloads: evaluate Enterprise v1 clusters.
- New workloads or needing SQL/object storage: evaluate InfluxDB 3 Enterprise.
- Core currently meets single-node needs but needs HA: evaluate upgrading to Enterprise.
- Prefer operating on Kubernetes: evaluate InfluxDB Clustered.
- Prefer zero server management: evaluate Cloud Dedicated.

### Step 4 — Design Failure Domains

- Place nodes on independent hosts/VMs.
- To survive zone outages, distribute nodes across zones.
- Do not let all nodes and object storage share a single rack or single network path.
- Define how clients discover healthy endpoints after failover.
- Define behavior when a load balancer or DNS fails.

### Step 5 — Load Test and Failover Test

Do not size node counts from average write rates alone. Test with production-like workloads covering peak hours, heavy queries, backups, and compaction. Then simulate losing a node to verify SLAs.

## 14. Testing HA and DR

A cluster is only validated after testing failure scenarios.

### 14.1. Testing Enterprise v1

In a staging environment:

1. Confirm three meta nodes and healthy quorum.
2. Confirm data node count and RF per retention policy.
3. Write data into RF=2 shards.
4. Stop one data node.
5. Verify queries against shards with surviving replicas.
6. Send writes using the chosen consistency level.
7. Monitor the hinted handoff queue.
8. Restart the node and confirm the queue drains.
9. Verify metadata operations and quorum once the node returns.
10. Record any downtime, write errors, query latency spikes, and missing data.

Never intentionally stop two meta nodes in production to test quorum. Run failover drills in a planned, isolated environment.

### 14.2. Testing Enterprise v3

In a staging environment:

1. Verify two nodes share the same cluster ID and have unique node IDs.
2. Confirm both access the same object store.
3. Run the object-store semantic check if supported by your version.
4. Send writes and queries through the load balancer.
5. Stop one node.
6. Confirm clients route to the surviving node.
7. Verify queries read both recent and historical data per version features.
8. Confirm compaction and catalog operations continue per topology.
9. Restart the node and verify synchronization state.
10. Test object-store availability separately.

If the object store fails, both InfluxDB nodes can lose access simultaneously. Test shared storage/network failure scenarios as well, not just killing one database process.

### 14.3. Measuring RPO and RTO

| Metric | How to Measure |
|---|---|
| Actual RPO | Gap between the last verifiable data timestamp and the failure timestamp |
| Actual RTO | Elapsed time from failure onset until applications successfully read and write again |
| Write availability | Percentage of write requests succeeding during the failover window |
| Query availability | Query success rate and p95/p99 latency during failover |
| Recovery lag | Time for replication/hinted handoff/object-store state to return to normal |

Compare results against the agreed SLA. If RPO/RTO miss targets, adjust replication, consistency, storage, routing, or DR procedures and retest.

## 15. Common Design Mistakes

| Symptom / Design | Why It Is Wrong | Remediation |
|---|---|---|
| Two OSS nodes behind a load balancer | No replication or shared metadata | Use an Enterprise cluster or build reconciled replication/failover |
| Two Core nodes sharing an S3 bucket assumed to be HA | Core is single-node; object storage does not coordinate nodes | Use InfluxDB 3 Enterprise multi-node |
| Three containers on one physical host | One host outage takes down all three | Spread nodes across independent hosts/failure domains |
| Enterprise v1 with only one data node | No data replicas to survive node loss | Run at least two data nodes with appropriate RF |
| Enterprise v1 with only one meta node | No HA quorum | Run three independent meta nodes |
| RF=2 with consistency=all | One replica failure rejects writes | Choose consistency aligned with durability and availability goals |
| Increasing RF without adding data nodes | Insufficient nodes to place independent replicas | Ensure data node count supports RF |
| Sharing local data-dir across Core/Enterprise processes | Not a supported multi-node cluster protocol | Use a supported shared object store; separate data-dirs per node |
| Using NFS as a shared data-dir | Not a supported multi-node deployment | Use S3/Azure/GCS per Enterprise requirements |
| Object store lacks strong consistency | Catalog can go stale or split-brain | Verify semantics and run object-store-check |
| Two compactors writing to a shared object store | Causes conflicts/corruption in single-compactor topologies | Assign compactors strictly per storage engine/version |
| Backups stored on the same volume as database | Host/volume loss destroys both | Maintain offsite/immutable copies and run restore tests |
| Never testing failover | Unknown load balancer, client, and storage failure behavior | Rehearse regularly and record RPO/RTO |

## 16. Practical Exercise: Choosing HA for a Metrics Platform

A monitoring platform collects metrics from 2,000 servers and sensors. Operations dashboards require continuous reads; the system ingests data 24/7. The operations team sets a target: any single database node can fail while writes and queries continue.

### 16.1. Requirements Analysis

- Availability: must keep serving when one database node fails.
- Ingest: continuous writers requiring routing to healthy nodes.
- Query: heavy dashboard and investigative queries.
- Storage: long-term retention with independent backups.
- Operations: monitoring across nodes, object storage, queues, and failover.

Single-node OSS/Core cannot meet this native HA requirement. Adding CPU/RAM improves capacity only and does not eliminate the single point of failure.

### 16.2. Option for Existing v1 Workloads

If applications depend on InfluxQL and Kapacitor:

- Use an InfluxDB Enterprise v1 cluster.
- Deploy three meta nodes.
- Deploy at least two data nodes.
- Set RF=2 on retention policies needing redundancy.
- Choose write consistency matching application requirements.
- Monitor hinted handoff and shard availability.
- Place a load balancer in front of data nodes.

### 16.3. Option for New v3 Workloads

If workloads fit SQL/InfluxQL and the v3 architecture:

- Use InfluxDB 3 Enterprise multi-node.
- Use a shared object store with supported consistency semantics.
- Deploy at least two read-write nodes for basic HA.
- Configure unique node IDs and a shared cluster ID.
- Add query nodes if dashboards/queries need independent scaling.
- Isolate the compactor if compaction contends for resources.
- Route writes/queries by mode behind a load balancer.
- Back up the catalog and data under a separate procedure.

### 16.4. Verification Matrix

| Test | Expected Outcome |
|---|---|
| Stop one node | Surviving node still accepts writes/queries |
| Object store operational | Catalog and data remain accessible |
| Load balancer | Stops routing requests to unhealthy node |
| Write test | No data loss exceeding RPO |
| Query test | Dashboard queries succeed within SLA |
| Node recovery | Node rejoins and reads accurate cluster state |
| Compaction | No unauthorized concurrent compactors writing |
| Backup/restore | Recovers independently of the HA cluster |

## 17. Pre-Production Checklist

### Architecture

- [ ] Clearly identified OSS 1.x, OSS 2.x, Core, Enterprise v1, or Enterprise v3.
- [ ] Separated HA requirements from DR requirements.
- [ ] Defined RPO, RTO, and acceptable maintenance downtime.
- [ ] Do not treat a load balancer as replication.
- [ ] Do not treat standalone object storage as HA for Core.
- [ ] Nodes placed across appropriate failure domains.

### Enterprise v1

- [ ] Three independent meta nodes for quorum.
- [ ] At least two data nodes where redundancy is required.
- [ ] Retention policy RF aligns with data node count.
- [ ] Write consistency selected according to business semantics.
- [ ] Hinted handoff monitored with sufficient disk headroom.
- [ ] Understood that existing shard groups do not automatically scale out when adding nodes.

### Enterprise v3

- [ ] At least two nodes for basic HA.
- [ ] Each node has a unique node ID and shared cluster ID.
- [ ] Nodes use a supported shared object store.
- [ ] File object store is not used for multi-node.
- [ ] Data directories are not shared across nodes.
- [ ] Object store satisfies GET/LIST read-after-write and conditional PUT.
- [ ] Executed object-store-check if supported by version.
- [ ] Ingest/query routing matches server modes.
- [ ] Compactor configured per storage engine/version.
- [ ] Independent catalog and data backups exist.

### Operations

- [ ] Health checks and load balancer failover configured.
- [ ] Dashboards monitor nodes, ingest, queries, storage, and object-store latency.
- [ ] Alerts configured for replication lag/hinted handoff and node state.
- [ ] Version-appropriate rolling upgrade procedure documented.
- [ ] Tested single-node loss in staging.
- [ ] Tested controlled object-store outage or network partition.
- [ ] Measured actual RPO/RTO.
- [ ] Off-cluster backups and periodic restore tests in place.

## 18. Version Scope and Compatibility Notes

| Product / Version | Deployment Notes |
|---|---|
| InfluxDB OSS 1.13 | Single-node; does not support clustering |
| InfluxDB OSS 2.x | Self-managed single-node; no native cluster HA |
| InfluxDB 3 Core | Open-source single-node; local or object storage does not turn it into a cluster |
| InfluxDB Enterprise v1 | Meta/data node cluster; RF and consistency per retention policy |
| InfluxDB 3 Enterprise | Single-node or multi-node; HA/read replicas via shared object store |
| InfluxDB 3 Enterprise 3.10+ | Provides object-store-check to verify object store semantics |
| InfluxDB 3 Enterprise 3.11+ | Default storage engine for new clusters differs from legacy Parquet engine; check docs for exact engine config |
| InfluxDB Clustered | Commercial v3 cluster deployed and managed via Kubernetes |
| InfluxDB Cloud Dedicated | Managed single-tenant cluster service |

Mode options, compaction, storage engines, and upgrade sequencing vary across releases. When upgrading a cluster, read the release notes and upgrade guide for your exact version; never mix legacy Parquet storage engine settings with the upgraded storage engine.

## 19. Conclusion

InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core are well suited to single-node deployments when workloads and availability requirements allow. A single node can scale up with more CPU, RAM, and faster storage, yet remains a single point of failure. Backups and load balancers do not create replication or failover on their own.

When native HA is needed, select a cluster-capable architecture: Enterprise v1 uses three meta nodes, data nodes, and replication factors; InfluxDB 3 Enterprise uses at least two nodes, a shared object store, and read replicas, and can separate ingest/query/compaction to scale by workload. Because the object store is a critical dependency in v3 clusters, it must satisfy consistency semantics and be operated as a production tier.

Final decisions must weigh SLA, RPO/RTO, workload, version, and operational capability. Promote an architecture to production only after testing node loss, storage/network failures, failover routing, and independent restores.

## Official InfluxData References

1. InfluxDB OSS 1 — High availability and clustering limitation: https://docs.influxdata.com/influxdb/v1/high_availability/
2. InfluxDB OSS 1 — Hardware sizing guidelines, single-node vs cluster: https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/
3. InfluxDB OSS 1 — Replication factor behavior in OSS: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
4. InfluxDB Enterprise v1 — Clustering architecture, meta nodes and data nodes: https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/
5. InfluxDB Enterprise v1 — Features, replication and availability: https://docs.influxdata.com/enterprise_influxdb/v1/features/
6. InfluxDB Enterprise v1 — Meta node installation and HA requirements: https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/meta_node_installation/
7. InfluxDB 3 — Which InfluxDB 3 should I use?: https://docs.influxdata.com/influxdb3/which-influxdb-3/
8. InfluxDB 3 Core — Install and single-node deployment: https://docs.influxdata.com/influxdb3/core/install/
9. InfluxDB 3 Enterprise — Create a multi-node cluster: https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/
10. InfluxDB 3 Enterprise — Configure specialized cluster nodes and scale ingest/query: https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/
11. InfluxDB 3 Enterprise — Object storage consistency requirements: https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/
12. InfluxDB 3 Enterprise — Upgrade from Core: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/
13. InfluxDB Clustered — Kubernetes-based HA deployment: https://docs.influxdata.com/influxdb3/clustered/
14. InfluxDB Cloud Dedicated — Managed InfluxDB 3 cluster: https://docs.influxdata.com/influxdb3/cloud-dedicated/
15. InfluxDB Enterprise v1 — Single-server Enterprise is not HA: https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/single-server/
16. InfluxData platform — Product deployment models, including OSS v2 single-node: https://docs.influxdata.com/platform/introduction/
