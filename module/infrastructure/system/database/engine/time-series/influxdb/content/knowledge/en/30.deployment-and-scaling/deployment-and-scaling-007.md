# Node Roles, Read Replicas, and Compaction in InfluxDB 3 Enterprise

## Objectives and Scope

InfluxDB 3 Enterprise lets you separate a cluster into specialized nodes to increase write throughput, scale queries, and isolate compaction tasks. Each node runs one or more modes; nodes within the same cluster access a shared object store while taking on distinct responsibilities.

This lesson focuses on three concepts:

- **Node roles/modes:** `ingest`, `query`, `compact`, and `process` determine which subprocesses a node runs.
- **Read replicas:** query nodes receive WAL data from ingest nodes to serve queries without accepting direct writes.
- **Compaction:** background processing that organizes persisted data into file layouts suited for long-term queries.

Examples target InfluxDB 3 Enterprise 3.11+ and 3.12 as the baseline for the upgraded storage engine. Older clusters may still run the Parquet engine; upgrading the binary does not automatically switch storage engines. Compaction limits and several options differ between the two engines, so verify your storage mode before deploying.

After this lesson, you will be able to choose node modes, design clusters with ingest nodes, read replicas, and compactors, understand how query nodes catch up with WALs, scale for specific workloads, and monitor replica lag and compaction backlogs.

## 1. Multi-Node Cluster Architecture

### 1.1. Shared Object Store Is the Common Foundation

InfluxDB 3 Enterprise uses a diskless architecture: durable data lives in shared object storage. All nodes belonging to the same cluster must point to the same object store, same bucket/container, and same `cluster-id`. Each node has a unique `node-id` to distinguish state and data paths.

Commonly used object stores:

- Amazon S3 or S3-compatible storage such as MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

The `file` object store supports single-node deployments only. Never share the same `--data-dir` across multiple nodes, even over a network filesystem. When scaling to a cluster, use a supported object store configured consistently across every node.

### 1.2. Each Node Is a Set of Capabilities

The `influxdb3 serve --mode` option determines which subprocesses a node runs:

| Standalone Mode | Responsibility | Accepts Writes? | Runs Data Queries? |
|---|---|---:|---:|
| `ingest` | Accepts write requests, parses Line Protocol, writes WAL | Yes | No |
| `query` | Executes SQL/InfluxQL and returns data | No | Yes |
| `compact` | Runs compactor, organizes data in object storage | No | No |
| `process` | Runs Processing Engine plugins on triggers | No | No |
| `all` | Runs all capabilities | Yes | Yes |

A node can combine multiple modes, such as `ingest,query` or `query,compact`; when combined, the node gains the union of those modes' capabilities. `all` is the default for single-node Enterprise. In multi-node clusters, specify explicit modes; replication and catalog refresh are not designed for `all`-mode nodes.

`process` is an optional role. Run the Processing Engine on a dedicated process node so plugins do not compete for CPU and RAM with ingest, queries, or compaction. Nodes running `process` must specify `--plugin-dir`; omit plugin directories on nodes not permitted to execute plugins.

### 1.3. Node Mode Does Not Equal Physical Host

A mode is a capability of an InfluxDB process, not a hardware label. A powerful server may run `ingest,query`; another machine may run only `compact`. As workloads grow, you can split modes onto dedicated nodes without altering the application's data model.

In a multi-node cluster:

- `cluster-id` is identical across every node.
- `node-id` is unique per node.
- Every node connects to the same object store and bucket/container.
- Use stable internal endpoints when features require internode communication.
- Never route requests to a node lacking the mode required to handle them.

## 2. Role of Ingest Nodes

Ingest nodes handle the write path. They accept Line Protocol or write APIs, authenticate and parse data, and write batches into the WAL per the cluster's durability configuration.

Isolating ingest helps distribute many writers/Telegraf agents, separates parsing and WAL flush CPU/IO from analytical queries, scales the write path by adding nodes, and enables independent write-path monitoring.

### 2.1. Configuring an Ingest Node

Example of an ingest node on S3:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --aws-access-key-id AWS_ACCESS_KEY_ID \
  --aws-secret-access-key AWS_SECRET_ACCESS_KEY \
  --http-bind 0.0.0.0:8181
```

Credential strings above are placeholders. In production, inject secrets via a secret manager or deployment platform environment mechanism; never commit access keys into repositories or shared configuration files.

Each ingest node requires a distinct `node-id`. Never launch two nodes with the same `node-id` to mimic replicas; every node must have its own identity.

### 2.2. Distributing Write Traffic

Place ingest nodes behind a write load balancer. Clients send writes to the ingest group endpoint; never send writes to query-only or compact-only nodes.

Traffic can be distributed via round-robin or an algorithm suited to your infrastructure. Configure health checks so the load balancer removes unready nodes and returns them once recovered.

Reasonable batching reduces per-HTTP-request overhead. Under high writer concurrency, monitor IO thread utilization, write latency, WAL flushes, and 429/5xx errors before adding more nodes.

## 3. Role of Query Nodes and Read Replicas

Query nodes execute queries and return results. In workload-isolated architectures, query nodes typically run `--mode=query`, accepting query traffic from a read load balancer and receiving WAL replication from ingest nodes.

A read replica:

- Reads persisted data in the shared object store.
- Watches for new WAL files from ingest nodes and loads replicated data so queries see recent writes.
- Serves queries without accepting direct application writes.
- Scales horizontally as query count or analytical complexity increases.

A read replica is not an independent physical copy of the entire bucket. Nodes share object storage; replica state and WAL buffers keep query nodes caught up on recent writes. Because replication operates on intervals and queues, query nodes can briefly lag behind ingest nodes.

### 3.1. Data Path to Read Replicas

```mermaid
flowchart LR
    W["Applications / Telegraf"] --> LBW["Write load balancer"]
    LBW --> I1["Ingest node 1"]
    LBW --> I2["Ingest node 2"]
    I1 --> O["Shared object store"]
    I2 --> O
    O --> R1["Query node 1"]
    O --> R2["Query node 2"]
    O --> C["Compactor"]
    Q["Applications / Dashboards"] --> LBR["Read load balancer"]
    LBR --> R1
    LBR --> R2
    C --> O
```

Ingest nodes write WALs and required metadata to the object store. Query nodes check for new WALs, fetch them, and merge replicated data into local buffers. Compactors organize persisted data into files optimized for the storage engine. Query nodes read both object-store files and replicated WAL data.

### 3.2. Targeting a Query Endpoint

Example querying a specific query node:

```bash
influxdb3 query \
  --host http://query-01.example.internal:8181 \
  --token QUERY_DATABASE_TOKEN \
  --database telemetry \
  "SELECT time, temperature FROM sensor_readings ORDER BY time DESC LIMIT 20"
```

The token must have query permissions on the target database. In production, use HTTPS/TLS and secured internal endpoints.

If a query hits a node not running `query` mode, the node rejects data queries (HTTP 405). System-table queries may still work depending on storage engine/version, but never use that as a reason to route application workloads to the wrong node role.

### 3.3. Read-After-Write and Replica Lag

Query nodes need time to discover new WALs, fetch files, and merge replica buffers. Consequently, a query sent immediately after a write may reach a query node before its replica catches up. Do not assume read replicas are instantaneously synchronous.

If an application requires immediate read-after-write:

- Route read-after-write queries to an ingest node that also runs `query` mode, if configured with `ingest,query`.
- Or wait until the query node catches up with replication state via your deployment's observability checks.
- Do not assume round-robin across multiple query nodes always returns identical state at every instant.

For dashboards and analytics tolerant of slight delay, dedicated query nodes isolate workloads cleanly. For flows needing immediate reads of newly written data, design explicit routing and benchmark replica lag under real load.

## 4. Configuring Query Node Replication and Catch-Up

Query nodes poll for new WAL files from ingest nodes via object storage. Replication settings govern catch-up speed, network load, and RAM reserved for replica buffers.

Options in the upgraded storage engine:

| Option | Default | Effect |
|---|---:|---|
| `--replication-interval` | `250ms` | Poll interval to check for new WAL files |
| `--wal-replica-recovery-concurrency` | `8` | Parallel WAL file fetches during replica startup or catch-up |
| `--wal-replica-steady-concurrency` | `8` | Parallel WAL file fetches during steady-state replication |
| `--wal-replica-queue-length` | `100` | Queue between WAL fetching and merging into replica buffer |
| `--wal-replica-recovery-tail-skip-limit` | `128` | Maximum consecutive missing WAL files before halting recovery |
| `--replica-gen0-load-concurrency` | `16` | Parallel Gen0 file loads on replica startup |
| `--replica-max-buffer-size` | 50% available RAM, max 16 GB | Buffer limit holding WAL replicas on a query node |

Example increasing concurrency when a query node catches up slowly:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replication-interval 100ms \
  --wal-replica-recovery-concurrency 16 \
  --wal-replica-steady-concurrency 8 \
  --wal-replica-queue-length 200 \
  --replica-max-buffer-size 8GB
```

These values are tuning examples, not universal cluster defaults. Higher concurrency boosts parallel fetching but also increases CPU, network, object-store requests, and RAM demand. Measure lag and resource usage before and after changes.

### 4.1. Recovery Concurrency vs. Steady-State Concurrency

The two phases behave differently:

- **Recovery/catch-up:** a restarting, reconnecting, or lagging query node must fetch many WAL files to catch up. Raising recovery concurrency shortens catch-up time but can burst load on object storage.
- **Steady state:** the query node fetches new WALs at the ingest cadence. Tune steady concurrency and queue length for smooth processing without unbounded queue growth.

If queues saturate or replica buffers hit limits, scale out query nodes or raise buffer limits only after verifying sufficient RAM remains for query execution and file caching.

### 4.2. Option Names by Storage Engine Generation

InfluxDB 3 Enterprise 3.11+ uses the upgraded storage engine by default for new clusters. Clusters initialized on 3.10 or earlier remain on the Parquet engine until a storage engine upgrade is run.

Some options in earlier upgraded-engine releases carried a `--pt-` prefix. The table below maps legacy settings to current names. Starting in 3.11, the `--pt-` prefix was removed from these options; legacy `--pt-*` flags cause startup errors on current upgraded engines, and corresponding legacy environment variables are ignored.

| Legacy Name | Current Name |
|---|---|
| `--pt-wal-replication-interval` | `--replication-interval` |
| `--pt-wal-replica-queue-size` | `--wal-replica-queue-length` |
| `--pt-wal-replica-recovery-concurrency` | `--wal-replica-recovery-concurrency` |
| `--pt-wal-replica-steady-concurrency` | `--wal-replica-steady-concurrency` |
| `--pt-replica-max-buffer-size` | `--replica-max-buffer-size` |

On upgraded storage engines in 3.11+, use only the current names in the right column. On legacy Parquet-engine clusters, use options supported by the running binary; never infer valid flags solely from a migration table. Check your exact version and `influxdb3 serve --help-all` before editing service units or Helm values.

## 5. What Does Compaction Do?

Ingest produces WALs and new data; compaction organizes persisted data into file layouts optimized for long-term queries. Too many small files force the query engine to open and scan more metadata and file fragments. Compaction merges and sorts data into more stable layouts, and cleans up superseded files per engine checkpoints and retention.

Compaction is a background workload, yet it can consume heavy CPU, RAM, I/O, and object-store bandwidth. Co-locating it with ingest or query nodes can create contention affecting write and query latencies. A dedicated compactor isolates this overhead.

### 5.1. Compactor on the Parquet Engine

For clusters still running the Parquet engine:

- Only one node in the cluster may run a compaction-enabled mode (`compact` or `all`).
- The compactor writes compacted data to shared locations; multiple compactors writing concurrently can corrupt data.
- Isolate compaction onto a dedicated node if ingest/query loads are heavy.
- Never enable `compact` on multiple nodes to chase throughput while still on the Parquet engine.

Clustering docs describe Parquet compaction as single-writer, multiple-reader. You can scale query nodes, but never replicate compactor writers on the Parquet engine.

### 5.2. Compactor on the Upgraded Storage Engine

With the upgraded storage engine:

- At any moment, only one compact node holds the compactor lease and acts as primary.
- The primary plans compaction, dispatches jobs, and publishes compactor checkpoints.
- Other compact nodes can wait as standbys; if the primary loses its lease, another node takes over and resumes from the checkpoint.
- Distributed compaction in Enterprise 3.12 lets the primary dispatch jobs to compact workers.

At the default `--compactor-dispatch-target=local`, the lease holder executes jobs itself—matching 3.11 and prior release behavior. Distributed compaction does not activate automatically just by upgrading to 3.12.

## 6. Distributed Compaction in InfluxDB 3 Enterprise 3.12

Distributed compaction is a beta feature of the upgraded storage engine in Enterprise 3.12. Clusters still on the Parquet engine do not support it.

`--compactor-dispatch-target` chooses where compaction jobs run:

| Value | Behavior |
|---|---|
| `local` (default) | Only the primary/lease holder runs compaction |
| `remote` | Only other compact workers run jobs; if no workers are available, jobs wait |
| `all` | Both primary and compact workers can run jobs |

### 6.1. Primary and Worker Model

The primary retains responsibility for planning and publishing checkpoints. Workers only execute dispatched jobs; workers never take over planning or replace primary scheduling state.

To configure a compact node as a worker:

- Run the node with `--mode=compact`.
- Configure `--internode-bind-addr` so the primary can connect.
- If binding to a wildcard address, set `--conn-info` to advertise an address peers can actually reach.
- Use the same `--compactor-dispatch-target` across all compact nodes so behavior stays consistent across lease failovers.
- Provision compact nodes with uniform sizing, input budgets, and concurrent merge limits.

Example compact worker:

```bash
influxdb3 serve \
  --node-id compact-02 \
  --cluster-id prod-cluster \
  --mode compact \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --compactor-dispatch-target all \
  --compactor-input-size-budget 12GB \
  --compactor-max-concurrent-merges 8 \
  --internode-bind-addr 0.0.0.0:8083 \
  --conn-info COMPACT_02_REACHABLE_ADDRESS
```

This is a configuration example; internode addresses and connectivity must fit your cluster network. Without a reachable internode address, a node may be discovered yet fail to receive jobs.

### 6.2. Uniform Worker Capacity

The primary plans against the smallest capacity in the fleet. If compact nodes have differing `--compactor-input-size-budget` or `--compactor-max-concurrent-merges`, the scheduler plans using the lowest value. The cluster continues operating, but throughput is capped by the weakest worker.

When using `remote` or `all`, standardize CPU/RAM, input budgets, concurrent merges, network throughput, and internode connectivity.

### 6.3. Failure Handling

- If a worker dies or becomes unresponsive, the primary detects heartbeat/dispatch acknowledgement timeouts and redispatches the job to another eligible worker.
- If the primary dies or loses its lease, a standby compact node acquires the lease, loads the checkpoint, and reschedules uncommitted work.
- If a worker is saturated or draining, it can reject dispatches; the primary returns the job to the queue.

With `remote`, compaction pauses if no workers are connected. Choose `remote` when isolating execution from the primary so heavy compaction or OOM jobs do not take down the primary scheduler. Choose `all` to utilize both primary and workers while carefully measuring resource impact.

## 7. Reference Deployment Architectures

### 7.1. Small Cluster: Two-Node HA

Two nodes can both run `ingest,query` and write to a shared object store; each node also acts as a read replica reading from the peer's object-store directories. One of the two also runs `compact` when using the Parquet engine. Both share the same object store and cluster ID.

| Node | Mode | Role |
|---|---|---|
| `node-01` | `ingest,query,compact` | Accepts writes, queries, and compaction |
| `node-02` | `ingest,query` | Accepts writes and queries; cluster read replica |

Querying either node returns cluster-wide data once replicas catch up. Node 01 handles compaction. When workloads grow or contention appears, move compaction to a dedicated compactor.

### 7.2. Medium Cluster: Separating Ingest, Query, and Compactor

| Node | Suggested Count | Mode | Traffic |
|---|---:|---|---|
| Ingest | 2 | `ingest` | Writes |
| Query | 2 | `query` | Reads |
| Compactor | 1 | `compact` | Background only |
| Process (optional) | 1 | `process` | Plugins/triggers |

This layout isolates write and query paths while keeping compaction on its own node. Both query nodes catch up WALs from ingest nodes and sit behind a read load balancer.

### 7.3. Large Cluster: Scaling by Bottleneck

| Bottleneck | Scaling Action | What to Inspect |
|---|---|---|
| High write latency, saturated ingest CPU | Add ingest nodes or increase IO capacity | Batch size, writer concurrency, WAL flush, object-store latency |
| Long query queues, high DataFusion CPU | Add query nodes | Replica lag, query concurrency, cache hit rate, memory |
| Growing compaction backlog | Increase compactor resources; on upgraded engine 3.12 beta, add compact workers | Input budget, worker availability, compaction levels/backlog |
| Processing Engine resource contention | Isolate process node | Plugin CPU/RAM, trigger queues, internode connectivity |
| Object storage bottleneck | Increase capacity/throughput or review provider config | GET/PUT/LIST latency, throttling, and network |

Do not scale every node tier uniformly at a fixed ratio. Isolating workloads clarifies bottlenecks so you scale only the constrained node type.

## 8. Workload Isolation Deployment Example

The example below configures two ingest nodes, one compactor, and two query nodes. All nodes share the same `cluster-id`, object store, and bucket, while each keeps a unique `node-id`.

### 8.1. Two Ingest Nodes

```bash
# Ingest node 1
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181

# Ingest node 2
influxdb3 serve \
  --node-id ingest-02 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181
```

Place both ingest endpoints behind a write load balancer. Supply object-store credentials via provider secrets/environment; never share a node ID.

### 8.2. Dedicated Compactor

```bash
influxdb3 serve \
  --node-id compact-01 \
  --cluster-id prod-cluster \
  --mode compact \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181
```

On the Parquet engine, only this node runs compaction. On the upgraded engine, this node holds the lease and runs compaction locally by default (`local`); compact workers can be added if enabling distributed compaction beta on 3.12.

### 8.3. Two Query Nodes

```bash
# Query node 1
influxdb3 serve \
  --node-id query-01 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replica-max-buffer-size 8GB \
  --http-bind 0.0.0.0:8181

# Query node 2
influxdb3 serve \
  --node-id query-02 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replica-max-buffer-size 8GB \
  --http-bind 0.0.0.0:8181
```

Place both query endpoints behind a read load balancer. `--replica-max-buffer-size` is an example for the upgraded storage engine; balance RAM budgets alongside the execution memory pool and file cache. For the Parquet engine, verify the exact replication options supported by your running release.

## 9. Allocating CPU, RAM, and Cache by Role

Node roles isolate workloads effectively only when resources match each role's demands.

### 9.1. Ingest Nodes

Ingest nodes need I/O capacity for HTTP requests and Line Protocol parsing. If concurrent writers saturate IO threads, increase IO threads or add ingest nodes. On dedicated ingest nodes, disable the data file cache if they serve no queries to reserve RAM for the write path.

### 9.2. Query Nodes

Query nodes need DataFusion CPU, execution memory, and file cache for analytical workloads. Never allocate all RAM to file caching: query execution and replica buffers also need memory budget.

On the upgraded engine, `--replica-max-buffer-size` defaults to 50% of available RAM, capped at 16 GB. If increasing `--file-cache-size`, re-verify the execution memory pool and replica buffer so total usage stays within host memory.

### 9.3. Compactor Nodes

Compactors need RAM and I/O to read multiple files, sort/merge, and write output files. `--compactor-input-size-budget` caps total input bytes across active jobs; this is scheduler admission control, not total cluster dataset size.

If compaction lags, inspect input budget, concurrency, object-store latency, and cache capacity before blindly adding CPU. If Gen0 files climb steadily on the upgraded engine, compaction is falling behind write velocity or snapshots are generating data faster than merge capacity.

### 9.4. Thread Pool Differences Between the Two Storage Engines

Thread allocation guidance on the clustering documentation page applies to the Parquet engine:

- IO threads handle HTTP requests and parse Line Protocol.
- DataFusion threads execute queries, snapshot WALs to Parquet, and run compaction.

On the upgraded storage engine for new 3.11+ clusters, ingest and compaction use the IO runtime; IO and DataFusion runtimes each default to the licensed core count. Never copy Parquet thread-tuning settings verbatim to the upgraded engine. Consult the storage engine configuration reference for your exact release.

## 10. Compaction Levels and Output Layout

### 10.1. Parquet Engine

The Parquet engine uses Parquet-era data generations and compaction schedules. The compactor merges persisted files into suitably sized/timed groups and manages cleanup according to checkpoints and retention. Legacy options such as `--compaction-gen2-duration` or `--compaction-multipliers` should only be used when a cluster is still actually on the Parquet engine.

Never use Parquet-era options to tune the upgraded engine if those options have been replaced or no longer apply.

### 10.2. Upgraded Storage Engine

The upgraded engine organizes data across compaction levels L1 through L4 within 24-hour UTC windows. The compactor processes run sets, promotes data through levels, and produces layouts optimized for queries.

Key parameters:

| Option | Meaning | Default / Availability |
|---|---|---|
| `--shard-count` | Target shard count per compaction window | `1` |
| `--compactor-input-size-budget` | Max total input bytes for active jobs | 50% of system memory at startup |
| `--final-compaction-age` | Age of L1–L3 data before final merge into L4 | 4h for time-disjoint layout; 72h for legacy layout |
| `--compactor-cleanup-cooldown` | Wait time after checkpoint publish before cleaning up superseded files | 10m |

Do not increase shard count or compaction concurrency solely because spare CPU exists. Evaluate file sizes, query patterns, object-store request rates, and compaction backlogs before tuning.

## 11. Load Balancing and Routing

Maintain at least two logical service endpoints:

| Service | Backend Pool | Requests |
|---|---|---|
| `influxdb-write` | Ingest nodes | Write API, Line Protocol |
| `influxdb-query` | Query nodes | SQL/InfluxQL, Flight/gRPC if exposed |

A separate service for health/metrics allows monitoring to reach individual nodes without passing through the load balancer. Never route all requests through a single pool if that pool contains nodes lacking the required mode.

### 11.1. Health Checks

- Ingest pool: confirm nodes accept valid write requests per your endpoint/health contract.
- Query pool: confirm nodes answer lightweight test queries and are ready.
- Compact nodes: monitor primary lease, worker connectivity, and compaction progress; HTTP health alone does not prove compaction is keeping up.

Avoid running heavy queries as health probes every few seconds; health checks must never become a significant load source.

### 11.2. Read-After-Write Routing

If an application flow writes and reads immediately afterward, route that read to an ingest node that also has `query` mode or wait for replica catch-up. Never write to an ingest node and immediately query a random query node without accounting for replication lag.

### 11.3. Networking and Internode Communication

Nodes require access to object storage and internode communication where replication, process nodes, or distributed compaction demand it. Restrict network policies to actual subnets and ports; never expose internode ports publicly.

When using distributed compaction, configure `--internode-bind-addr` and `--conn-info` if the bind address is not reachable by peers.

## 12. Monitoring Replicas, Compaction, and Node Roles

Monitoring must distinguish node failures from role failures. A cluster can keep answering queries while query nodes serve stale data; or ingest can appear healthy while compactor backlogs steadily grow.

### 12.1. Ingest Metrics

- Write request rate, write errors, and response latency.
- IO thread utilization.
- WAL size, WAL flush duration, and write buffer pressure.
- Object-store latency/throttling.

### 12.2. Query Replica Metrics

- Elapsed time from new WAL creation until query nodes finish fetching/merging.
- Replica recovery/catch-up concurrency and queue length.
- Replica buffer utilization.
- Pending WAL file count and post-restart catch-up status.
- Query node lag/staleness under live write load.

If query nodes return stale data, check object-store latency and replication before adding query CPU. Increasing `--wal-replica-steady-concurrency`, lowering `--replication-interval`, or raising queue length can speed catch-up, while watching RAM/network and object-store capacity.

### 12.3. Compactor Metrics

With distributed compaction, each compact node exposes Prometheus metrics prefixed with `influxdb3_compactor_` on `/metrics`.

| Metric | Meaning |
|---|---|
| `influxdb3_compactor_is_primary` | `1` on the node holding the compactor lease |
| `influxdb3_compactor_lease_version` | Current lease term |
| `influxdb3_compactor_fleet_workers` | Number of workers the primary counts in planning |
| `influxdb3_compactor_worker_discovered` | Workers discovered in the catalog |
| `influxdb3_compactor_worker_connected` | Workers with valid claims/heartbeats |
| `influxdb3_compactor_worker_failures` | Unexpected worker death count |
| `influxdb3_compactor_dispatches_total` | Total jobs dispatched to workers |
| `influxdb3_compactor_unassigned_output_groups` | Jobs waiting because no worker is available or has capacity |

Alert if no node reports `is_primary=1`, or if more than one primary persists longer than one lease term. If `remote` is enabled while `fleet_workers=0`, compaction stalls waiting for workers. If `worker_discovered=1` but `worker_connected=0`, check internode addresses, firewalls, TLS, and heartbeats.

## 13. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Writes sent to query node return 405/4xx | Node runs only `query` mode | Route writes to the ingest pool |
| Queries sent to ingest-only node return 405 | Node lacks query capability | Route reads to the query pool |
| Query node returns stale data | Slow WAL replication or object store throttled | Check replication interval, concurrency, queue, and object-store latency |
| Query node takes long to catch up after restart | Large recovery queue, WAL backlog, or low recovery concurrency | Tune recovery concurrency and check WAL retention |
| Query node OOM during catch-up | Replica buffer, file cache, and execution memory exceed RAM | Adjust replica buffer/cache and scale query nodes |
| Parquet engine has two compactors | Multiple nodes running `compact`/`all` | Stop compaction on extra nodes; keep one compactor writer |
| Upgraded engine does not dispatch to workers | Missing internode address or `dispatch-target=local` | Configure `--internode-bind-addr`, `--conn-info`, and target |
| `remote` compaction stalled | No connected workers | Recover workers or adjust dispatch policy safely |
| Compaction backlog growing | Low input budget, weak workers, or ingest outpaces merges | Increase budget/resources or add compact workers on upgraded engine |
| New node misses catalog/data | Mismatched cluster ID, bucket, or object-store credentials | Reconcile cluster config and object-store permissions |
| Running an `all` node in cluster causes weird replication/catalog refresh | `all` mode unsuitable for multi-node | Switch to explicit role-based modes |
| Query node returns 405 after mode change | `query` mode removed or service routing wrong | Verify `--mode` and read load balancer |

## 14. Practical Exercises

### Exercise A — Selecting Nodes for a Workload

A system has 4,000 writers and dashboards running heavy analytical queries. Propose node roles.

**Suggested Answer:** Start with two ingest nodes, two query nodes, and one dedicated compactor sharing an object store and cluster ID. Put write traffic behind an ingest load balancer and query traffic behind a query load balancer. Scale ingest or query independently based on observed bottlenecks.

### Exercise B — Read Replica Lagging Behind

An application writes a point to an ingest node and immediately queries a query node. Some queries miss the point just written. Does this necessarily mean data loss?

**Suggested Answer:** Not necessarily. The query node may not have fetched/merged the new WAL yet. Check replication lag and catch-up. If immediate read-after-write is required, route those queries to a node running both ingest and query modes or wait for replica catch-up in application logic.

### Exercise C — Running Two Compactors on the Parquet Engine?

A Parquet-engine cluster has 5 nodes. Operations wants to enable `compact` on two nodes to speed up compaction.

**Suggested Answer:** No. The Parquet engine allows only one compactor writer. Multiple nodes writing compacted data to the same location can cause corruption. Scale up the compactor node's resources or upgrade the storage engine per procedure before considering distributed compaction.

### Exercise D — Choosing a Dispatch Target

An Enterprise 3.12 cluster on the upgraded storage engine has one primary and two identically sized compact workers. You want compaction jobs to run on both the primary and workers. What do you set?

**Suggested Answer:** `--compactor-dispatch-target all` on all compact nodes, along with reachable internode addresses. Because this is a beta feature, test before production and keep compact node capacities uniform.

### Exercise E — Worker Discovered but Not Connected

`influxdb3_compactor_worker_discovered=1` yet `influxdb3_compactor_worker_connected=0`. What should you check?

**Suggested Answer:** Check `--internode-bind-addr`, `--conn-info`, firewall/network routes, TLS, and heartbeat/dispatch logs. The node may be registered in the catalog while the primary cannot reach the worker's advertised address.

## 15. Production Deployment Checklist

- [ ] Identified storage engine: Parquet vs. upgraded.
- [ ] All nodes share the same `cluster-id`, same object store/bucket, and unique `node-id`s.
- [ ] `--data-dir` is not shared across multiple nodes.
- [ ] Multi-node cluster uses explicit modes, never `all`.
- [ ] Write load balancer targets ingest-capable nodes only.
- [ ] Read load balancer targets query-capable nodes only.
- [ ] Tested read-after-write behavior and measured replica lag.
- [ ] Configured appropriate replication interval, concurrency, queue, and replica buffer.
- [ ] Parquet engine has strictly one compact-capable node.
- [ ] Upgraded engine has primary lease and standby takeover procedures verified.
- [ ] Distributed compaction enabled only on upgraded engine Enterprise 3.12+ after beta validation.
- [ ] Compact workers have reachable internode addresses and uniform capacity.
- [ ] Allocated CPU/RAM/cache per workload and storage engine.
- [ ] Monitored ingest, queries, replica lag, compaction backlog, and object-store latency.
- [ ] Configured alerts for missing compactor primary, worker disconnects, and query replica lag.
- [ ] Tested node restarts, catch-up, failover, and load balancer health checks.

## 16. Official Documentation for Cross-Reference

1. [InfluxDB 3 Enterprise — Create a multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — shared object store, node modes, read replicas, and workload isolation.
2. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — ingest/query/compact/process roles, thread allocation, and cluster scaling.
3. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — query node replication options, replica buffers, and compactor settings.
4. [InfluxDB 3 Enterprise — Distributed compaction](https://docs.influxdata.com/influxdb3/enterprise/admin/distributed-compaction/) — primary/worker model, dispatch targets, failure handling, and metrics.
5. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — upgraded storage engine default from 3.11 and distributed compaction beta from 3.12.
6. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — query node lag, caches, WAL replication, and compaction backlogs.

**Remember:** Ingest nodes accept writes; query nodes act as read replicas catching up on WALs from ingest nodes; the compactor organizes persisted data. A shared object store lets nodes see shared data, yet replicas still require catch-up time. The Parquet engine permits only one compactor writer; the upgraded storage engine uses a lease holder and supports distributed compaction beta starting in Enterprise 3.12. Always route requests to the proper role, monitor replica lag and compaction backlogs, and select flags matching your actual storage engine and version.
