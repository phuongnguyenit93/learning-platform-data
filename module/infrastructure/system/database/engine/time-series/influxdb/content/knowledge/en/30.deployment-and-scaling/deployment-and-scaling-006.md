# Distinguishing HA, Replication, and Backup

> **Chapter:** Deployment and Scaling. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson distinguishes three protection layers often lumped together as "redundancy": High Availability (HA) keeps the service running when a component fails; replication maintains copies of data on another node or instance; and backups create recoverable copies anchored to a chosen point in time. These three mechanisms solve different failure modes and must be designed together.

## 1. Objectives and Version Scope

A multi-node InfluxDB cluster does not automatically guarantee safe backups. Likewise, having a data copy on another node does not guarantee applications stay reachable when an endpoint, network, or control plane fails. Conversely, a solid backup set can recover data after accidental deletion, but normally takes time to restore service.

After this lesson, learners will be able to:

1. Distinguish HA, replication, backup, and disaster recovery (DR).
2. Define Recovery Point Objective (RPO) and Recovery Time Objective (RTO) targets.
3. Evaluate which failure types each mechanism addresses or fails to address.
4. Distinguish HA/replication/backup capabilities across InfluxDB OSS 1.x, Enterprise 1.x, OSS 2.x, InfluxDB 3 Core, and InfluxDB 3 Enterprise.
5. Understand replication factor, write consistency, and hinted handoff in InfluxDB Enterprise 1.x.
6. Distinguish InfluxDB 2.x replication streams from synchronous HA.
7. Understand read replicas, WAL replication, and shared object storage in InfluxDB 3 Enterprise.
8. Select the right backup/restore tools by InfluxDB generation.
9. Design independent backup workflows, restore verification, and DR drills.

**Version scope:** the capabilities below reference InfluxDB OSS 1.x (current docs 1.13), InfluxDB Enterprise 1.x, InfluxDB OSS 2.x (including 2.10 replication APIs and token hashing from 2.9), InfluxDB 3 Core, and InfluxDB 3 Enterprise. HA and backup features in InfluxDB Cloud are managed services; verify SLAs, backup/restore policies, and data export rights for your exact product/plan.

## 2. Three Concepts Solving Three Different Problems

### 2.1. High Availability (HA)

HA is the ability to keep a service usable when one or more components fail within design bounds. HA typically includes:

- Multiple nodes capable of serving the same workload.
- Health checks to remove failed nodes from traffic.
- Load balancers or failover mechanisms to shift requests to healthy nodes.
- Data and metadata available on replacement nodes.
- Quorum or coordination mechanisms to prevent two sides from invalidly accepting writes simultaneously.
- Capacity headroom so surviving nodes absorb load after losing a node.

HA focuses on **service continuity**. HA reduces interruption when a server crashes, but does not inherently protect against an accidental `DELETE`, buggy application writes, schema mistakes, ransomware, or administrative actions destroying all replicas.

### 2.2. Replication

Replication is the process of copying data from one location to another. Copies can reside:

- Across multiple data nodes within the same cluster.
- On query nodes/read replicas for serving reads.
- On another InfluxDB instance in a different site or region.
- In a downstream system for analytics or recovery if the source site fails.

Replication has two traits you must specify:

1. **Synchronous vs. asynchronous:** whether writes are acknowledged only after replicas finish writing, or acknowledged first and copied in the background.
2. **Operation scope:** new writes only, or also deletes, restores, metadata, and administrative changes.

Replication increases fault tolerance and/or distributes load, yet faulty changes can replicate to every replica. An online replica is not an independent backup.

### 2.3. Backup

A backup is a point-in-time copy of data and metadata stored separately from the running system that can be used to recover from data loss or corruption.

A reliable backup strategy requires:

- Including both the data and metadata needed to restart the system.
- Scheduled execution, retention, and integrity verification.
- Storage in a different failure domain from the source cluster.
- Separate access controls, encryption, and protection against accidental modification/deletion.
- A tested restore procedure.

Backups focus on **returning to a pre-incident state**. Backups do not automatically shift traffic to another node or keep the service online during a restore.

### 2.4. Comparison Table

| Criterion | HA | Replication | Backup |
| --- | --- | --- | --- |
| Goal | Keep serving requests | Maintain data copies | Recover to a safe point in time |
| Data currency | Typically current data | Near real-time or lagged | Backup timestamp or backup chain |
| On node failure | Fails over to healthy node | Can read/write from copy if architecture supports it | Restore if no usable copy remains |
| On accidental delete | Usually does not help | Deletes may propagate to replicas | Restore from before the deletion |
| On full-site loss | Requires another standby site/cluster | Cross-site replication can help | Off-site backup enables rebuilding |
| RTO | Often low if failover is automated | Depends on promotion and routing | Depends on volume size and restore speed |
| RPO | Can be very low, depending on write consistency | Depends on replication lag and durability guarantees | Depends on interval between backups |

## 3. RPO and RTO: Turning Business Requirements into Design

### 3.1. Recovery Point Objective (RPO)

RPO is the maximum amount of data an organization can afford to lose, typically expressed in time.

Examples:

- RPO = 0: zero loss of acknowledged writes; requires appropriate synchronous/commit mechanisms and knowing exactly when a write is considered durable.
- RPO = 30 seconds: tolerates losing up to roughly 30 seconds of data in a defined DR scenario.
- RPO = 24 hours: acceptable to recover from the latest daily backup.

Asynchronous replication ties RPO to replication lag and queue retention. Scheduled backups tie RPO to the last verified successful backup plus subsequent writes.

### 3.2. Recovery Time Objective (RTO)

RTO is the maximum allowable time from service disruption until the workload returns to acceptable service levels.

RTO is more than InfluxDB startup time. It can include:

1. Detecting and confirming the incident.
2. Deciding to fail over or invoke DR.
3. Provisioning infrastructure and storage.
4. Restoring metadata and data.
5. Resynchronizing replicas or replaying missing data.
6. Updating endpoints, DNS, or load balancers.
7. Verifying queries, writes, dashboards, and alerts before opening traffic.

### 3.3. RPO/RTO Illustration

Consider a system generating continuous metrics:

| Mechanism | Data Point on Failure | Time to Resume Service |
| --- | --- | --- |
| In-cluster HA with caught-up replicas | Near current data; depends on write consistency and replica lag | May only require health checks and traffic shift |
| Asynchronous replication to another site | Up to the last write received at destination | Must check lag, promote target, and switch endpoints |
| Backups every 6 hours | Last successful backup; data written afterward may be lost | Must provision target, restore, and verify |

Never assign a fixed RPO/RTO based solely on a feature name. Measure them through drills at production scale, throughput, and infrastructure.

## 4. Which Incident Calls for Which Mechanism?

| Incident | HA | Replication | Backup / DR |
| --- | --- | --- | --- |
| Single InfluxDB process crash | Shifts to another node if HA exists | Replicas may still hold data | Not the first response |
| Single server or disk failure | Continues if replicas/nodes stay healthy | Provides another copy | Restores if all active copies are lost |
| Availability zone outage | Requires nodes and storage in another zone | Requires cross-zone/site replica placement | Off-site backup can rebuild |
| Full region loss | Intra-region HA is insufficient | Cross-region replication can aid DR | Cross-region backup supports recovery |
| Operator accidentally DROPs database/bucket | Usually unprotected | Delete may propagate to replicas | Restore from snapshot prior to action |
| App writes bad values for hours | Does not prevent | Replicates bad data too | Restore or selectively recover from backup |
| Ransomware wipes data and online backups | Insufficient | Online replicas may be wiped too | Requires immutable/offline backups and separate credentials |
| Config/upgrade error prevents cluster boot | HA may not help if shared error | Replicas may share broken version/config | Restore or roll back per runbook |

**Principle:** HA handles component failures; replication handles copy loss or data distribution; backups handle logical loss and historical recovery. A sound DR design usually requires all three.

## 5. Capabilities by InfluxDB Generation

| Product | Built-in HA / Clustering | Replication | Backup / Restore |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | Clustering unsupported; single-node deployment | No cluster-native replication factor | influxd backup and influxd restore; portable format from 1.5 |
| InfluxDB Enterprise 1.x | Meta node + data node cluster | Per-shard replication factor; write consistency and hinted handoff | influxd-ctl backup/restore supporting full/incremental/metadata |
| InfluxDB OSS 2.x | Single-node; no cluster-native HA | Asynchronous replication streams/EDR to remote bucket | influx backup and influx restore |
| InfluxDB Cloud (TSM) | Infrastructure managed by InfluxData | Per service/plan | OSS CLI backup/restore does not apply to Cloud; verify service export/DR mechanisms |
| InfluxDB 3 Core | Single-node | No built-in HA cluster replicas | No built-in backup/restore commands; manual object-storage backup |
| InfluxDB 3 Enterprise | Multi-node HA and read replicas | Intra-cluster WAL replication; inter-instance EDR is a separate mechanism | Backup/restore API on upgraded storage engine; Core-style object-storage procedure does not replace Enterprise API where supported |
| InfluxDB 3 Cloud | Managed service | Provider-operated infrastructure | Per service policies and SLAs |

Never infer product capabilities from API compatibility syntax. For instance, InfluxDB 3 accepts some v1/v2 write/query APIs, which does not mean it uses the clustering, storage engine, or backup mechanics of InfluxDB 1.x/2.x.

## 6. InfluxDB OSS 1.x and Enterprise 1.x

### 6.1. OSS 1.x: Single Node, No HA Cluster

InfluxDB OSS 1.x is a single-node deployment. If the server goes down, writes and queries to that server stop. Putting a load balancer in front of one node does not create HA; a load balancer only routes requests and creates no additional data store.

To mitigate risk on OSS 1.x:

- Use durable storage and monitor disk/SMART/filesystem health.
- Back up databases and metadata periodically.
- Store backups off-host or off-site.
- Maintain a standby machine and test restores.
- If continuous replicas or automated failover are needed, evaluate InfluxDB Enterprise 1.x or an application-managed standby pipeline.

### 6.2. Enterprise 1.x: Meta Nodes and Data Nodes

InfluxDB Enterprise 1.x uses two node groups:

- **Meta nodes:** store cluster metadata such as databases, retention policies, shard placement, users, permissions, and continuous queries. Meta nodes use Raft for consensus.
- **Data nodes:** store raw time-series data, measurements, tags, and field values. Data nodes exchange data and distribute queries.

An HA cluster requires an odd number of meta nodes for quorum. Three meta nodes are common; the cluster continues operating if one meta node fails while the remaining two hold quorum. Losing quorum can block metadata operations such as creating databases, retention policies, or users.

Data nodes scale according to storage, write, and query demands. One data node still forms a valid cluster, but provides no data redundancy.

### 6.3. Replication Factor (RF)

Configured on a retention policy, the replication factor determines how many copies of each shard exist across data nodes:

- RF = 1: single copy; losing the node holding that shard makes its data inaccessible.
- RF = 2: two copies on two distinct data nodes; tolerates one replica loss if topology and the surviving node permit.
- RF = 3: three copies; raises fault tolerance at the expense of storage, network, and write work.

RF is not the cluster node count. With N data nodes and RF = X, the cluster places shards per shard group across eligible nodes. An existing shard group's RF does not automatically increase when adding data nodes later; topology changes must be planned for new shard groups.

### 6.4. Write Consistency in Enterprise 1.x

The HTTP write API supports a consistency parameter:

| Level | Success Condition | Trade-off |
|---|---|---|
| any | At least one node writes or queues the write into hinted handoff | Maximizes write availability during replica outages; success may sit only in hinted handoff queue |
| one | At least one replica writes successfully | Lower latency; remaining replicas catch up asynchronously |
| quorum | A majority of replicas write successfully | Balances writability and acknowledgement; with RF = 2, quorum equals all |
| all | All replicas write successfully | Stricter confirmation, but one failed replica fails the write |

quorum differs from all only when RF is greater than 2. A failed write may still eventually persist if it entered hinted handoff and drained successfully. Conversely, a write acknowledged under any may not yet reside on every replica.

### 6.5. Hinted Handoff Is Not a Backup

Hinted handoff is a durable on-disk queue holding writes destined for an offline or unreachable data node. Once that node returns, queued writes replay to catch up.

Hinted handoff helps a cluster recover missed writes during temporary outages. It is not an independent backup:

- The queue has size and age limits.
- If the node/host holding the queue fails alongside its data, the queue may also be lost.
- It does not keep historical versions to undo accidental deletes.
- When a node returns, hinted handoff creates write bursts; the cluster needs headroom to serve live traffic while draining queues.

### 6.6. Enterprise 1.x Backups

Enterprise 1.x provides influxd-ctl backup and influxd-ctl restore. Backups can be:

- Full backup: metastore and shard data.
- Incremental backup: metastore and shard data changed since the prior backup.
- Metadata-only backup: metastore only.

Incremental is the default Enterprise tool strategy when the backup directory already holds prior backups; otherwise, the first run creates a full backup. Keep full, incremental, and metadata-only backups in separate directories/workflows to avoid confusion during restore.

Metastore backups can contain usernames and passwords. Protect backups with encryption, strict access controls, and isolated storage. Backup/restore traffic flows through the meta node running the command; meta node network I/O can bound backup/restore speed.

## 7. InfluxDB OSS 1.x Backups

### 7.1. Portable Backups

For InfluxDB OSS 1.5 and newer, portable format is standard unless backward compatibility with 1.4 or earlier is needed.

Database backup example:

~~~bash
influxd backup -portable -db metrics /backups/metrics
~~~

Full backup of all databases:

~~~bash
influxd backup -portable /backups/influxdb-full
~~~

Portable format includes metadata, shard archives, and manifests. The backup utility requires a running influxd service, except for certain offline legacy restore procedures.

### 7.2. Limitations to Understand

- influxd backup skips WAL files and data residing only in the in-memory cache.
- Backups filtered by -start/-end select shards whose time spans intersect the range; it does not slice individual points within a shard. Restores may include data outside the requested window.
- InfluxDB OSS 1.13 does not support incremental backups in the Enterprise sense.
- Portable backups should be restored to the same version or minor versions permitted by the documented compatibility matrix; do not assume cross-major-version restores work.
- Restoring into an existing database has constraints and may require restoring into a temporary database and copying data via queries.

### 7.3. Restore Example

Restore a database onto a target where it does not yet exist:

~~~bash
influxd restore -portable -db metrics /backups/metrics
~~~

If the target database already exists, consult exact -newdb/-newrp guidance for portable restore or restore into a temporary database first. Offline legacy restores can overwrite target data; never run them in production without verifying the backup, target, and rollback plan.

## 8. InfluxDB OSS 2.x: Single-Node, Replication Streams, and Backups

### 8.1. OSS 2.x Has No Native Cluster HA

InfluxDB OSS 2.x is single-node. Running two OSS 2.x processes behind a load balancer does not create a cluster with shared metadata, shard placement, or safe failover.

If you need a copy on another instance, InfluxDB OSS 2.10+ provides replication streams (InfluxDB Edge Data Replication) to forward writes from a selected bucket to a remote bucket. This is asynchronous replication, not a synchronous two-node commit mechanism.

### 8.2. Characteristics of v2 Replication Streams

- Configure a remote connection and replication stream for source/target buckets.
- The stream forwards write operations from the selected local bucket.
- Provides queue size, max age, and response status tracking.
- Large write requests may be split into batches up to 500 kB when sent to remote; some batches may succeed while others fail.
- Only writes are replicated. Deletes and restores are not replicated.

Because only writes replicate, a replication stream is not a complete mirror of administrative actions. If an operator deletes data at the source, the remote does not receive that delete; if the source is restored, the restore does not run on the target. This can cause divergence between the two instances and must be explicitly managed.

### 8.3. Monitoring Replication Streams

Use the CLI influx replication list or API GET /api/v2/replications to inspect:

- Current queue size relative to its limit.
- Latest status code of remote writes.
- Latest error message.
- Bytes awaiting synchronization.
- Queued point counts in service metrics.

Continuous queue growth shows the remote cannot keep up, the network is failing, or writes are being rejected. Once the queue hits its size limit or data exceeds max age, RPO widens and data may be dropped depending on configuration. Never consider a remote DR-ready without verifying replication lag and queryability of recent data at the target.

### 8.4. OSS 2.x Backup and Restore

Back up data and metadata via CLI:

~~~bash
influx backup /backups/influxdb-2026-12-07 -t "$INFLUX_ROOT_TOKEN"
~~~

Restore all data and key-value metadata:

~~~bash
influx restore --full /backups/influxdb-2026-12-07
~~~

The --full flag replaces data and metadata on the target server. Do not use it to "merge" a backup into a server holding data you want to keep. You can restore a single bucket to a new bucket with --new-bucket, verify data, and then switch endpoints or delete the old bucket.

Version notes:

- OSS 2.x influx backup is incompatible with InfluxDB 1.x.
- The influx backup CLI does not back up InfluxDB Cloud (TSM) data; docs also state restore is unsupported in InfluxDB Cloud.
- Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. Backups do not contain plaintext operator tokens; full restores require passing a token via --operator-token on supported CLIs (2.8.0+). Record needed tokens before upgrading because hashed tokens cannot be recovered in plaintext.

## 9. InfluxDB 3 Core and Enterprise

### 9.1. InfluxDB 3 Core

InfluxDB 3 Core is the open-source single-node edition. Core does not provide multi-node HA clusters or read replicas like Enterprise. Use Core when a single node satisfies availability needs; if the node fails, rebuild the instance from storage/backups or rely on an external standby architecture.

Core writes data and metadata to object storage. Supported backends include local filesystem/directory, AWS S3 or S3-compatible storage, Azure Blob Storage, and Google Cloud Storage. The memory object store is excluded from backup/restore workflows.

### 9.2. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise supports multi-node HA and read replicas. A multi-node cluster shares an object store such as S3, Azure Blob Storage, or GCS. The file object store supports single-node only; never share --data-dir across multiple nodes over a network filesystem to simulate clustering.

Nodes can run dedicated modes:

- ingest: accepts writes and processes line protocol.
- query: executes queries and returns results.
- compact: runs compaction and data optimization.
- process: runs Processing Engine plugins.

In multi-node clusters, specify explicit modes; all is meant for single-node Enterprise deployments. Topologies can use at least two ingest/query nodes sharing an object store, query nodes acting as read replicas, and a compactor node. For heavy workloads, isolate ingest, query, and compaction to separate load.

### 9.3. WAL Replication Between Ingest and Query Nodes

In multi-node setups, query nodes watch ingest-node WALs and load replicated data to serve queries. The --replication-interval defaults to 250 ms in current storage engine docs; recovery concurrency, steady-state concurrency, queue length, and replica buffers can be tuned per workload.

This is an intra-cluster replication mechanism powering read replicas and workload isolation. It introduces slight delay: lagging query nodes can return slightly older data if WAL replication falls behind. Monitor replica lag and route queries to nodes with appropriate state.

The shared object store is a critical dependency. Multiple InfluxDB nodes cannot keep the service online if the object store, credentials, DNS, or network path to the object store suffers a broad outage. HA design must cover failure domains for both database nodes and the storage provider.

### 9.4. InfluxDB 3 Edge Data Replication (EDR)

EDR differs from intra-cluster read replicas. EDR forwards data from one InfluxDB 3 Enterprise instance to another, or to a supported target service, across intermittent or low-bandwidth links.

EDR characteristics:

- At-least-once delivery guarantee.
- Push direction from upstream to downstream.
- Preserves WAL file ordering per ingest node.
- Can recover history from compacted files once data ages past WAL retention.
- Supports multi-tier topologies such as edge → regional → central.

EDR is not synchronous replication, a conflict-resolution engine, or a backup tool. At-least-once also means downstreams must tolerate replayed data; multi-ingest designs must adhere to EDR's idempotent-write requirements.

## 10. InfluxDB 3 Core Backups

### 10.1. No Built-in Backup/Restore Commands

InfluxDB 3 Core currently has no built-in backup/restore commands. Documentation prescribes manually backing up object-storage files in a defined order for consistency.

Core components under the node ID:

| Path | Contents |
| --- | --- |
| catalog/ | Catalog log tracking metadata changes |
| _catalog_checkpoint | Catalog checkpoint |
| wal/ | Write-ahead log holding written data |
| dbs/ | Parquet files organized by database, table, and time |
| snapshots/ | Snapshot files summarizing persisted Parquet files |
| table-snapshots/ | Table snapshots regenerable on restart; optional in backups |

### 10.2. Backup Order

Core documentation recommends copying in this order:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Perform this during downtime or minimal load to reduce the chance of an inconsistent backup. When using S3/GCS/Azure, store backups in a separate bucket/prefix with isolated permissions. Never enable bucket versioning alone and assume it equals a verified backup procedure.

### 10.3. Restore Order

Core restore overwrites target data. Documentation recommends:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Stop InfluxDB before restoring, restore the exact node ID and file layout, fix ownership/permissions, and then start. Never delete data directories or run an overwriting restore in production without verifying the backup and target; test on an isolated instance first.

## 11. InfluxDB 3 Enterprise Backups

InfluxDB 3 Enterprise provides a Backup and Restore API for the upgraded storage engine. These endpoints require:

- The upgraded storage engine, enabled via --use-pacha-tree.
- A compactor node running the backup/restore engine.
- An admin/operator token or admin user.

Backups and restores execute asynchronously. Initial requests return a handle/status of in_progress; operators poll the status endpoint until the job completes or fails.

Example starting a full backup:

~~~bash
curl --request POST "https://influxdb3.example:8181/api/v3/enterprise/backup" \
  --header "Authorization: Bearer INFLUX_ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"name":"nightly-backup","type":"full","force":false}'
~~~

Example starting a restore from backup:

~~~bash
curl --request POST "https://influxdb3.example:8181/api/v3/enterprise/restore" \
  --header "Authorization: Bearer INFLUX_ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"backup_name":"nightly-backup"}'
~~~

Restore returns a restore_id for tracking. Only one restore can run cluster-wide at a time. If the upgraded storage engine or compactor backup/restore engine is missing on the targeted node, the API may return 503 Service Unavailable.

Do not assume this API exists in every 3 Enterprise version or every storage engine. Check exact version, engine state, node mode, and release docs before putting commands into runbooks.

## 12. Why Replication Does Not Replace Backup

Replication generally optimizes for current data and availability. Backups preserve independent historical recovery points.

Examples:

1. An application writes wrong temperature values for 8 hours. HA and replication continue serving smoothly while copying bad data everywhere; a pre-incident backup enables recovery.
2. An operator accidentally deletes a bucket. Synchronous replicas may suffer the same deletion; v2 replication streams skip deletes, leaving source and target out of sync. Both cases require restore/reconciliation procedures.
3. Ransomware compromises cluster credentials and deletes object storage. If backups share credentials or delete permissions, backups can be wiped too.
4. One node dies while object storage and replicas survive. HA/read replicas keep the service running; there is no need to restore the entire database for a single-node failure.

Backups require independent failure domains and credentials. If a backup is just a copy on the same filesystem, cloud account, and admin permission scope as production, it can be destroyed in the same incident.

## 13. Why Backup Does Not Replace HA

Backups protect historical data, not continuous service endpoints:

- Restores can take minutes or hours depending on size.
- Replacement infrastructure, DNS, load balancers, and credentials must be provisioned.
- Data written after the backup timestamp may need replay from Telegraf, Kafka, or upstream sources.
- Post-restore verification of schema, retention, tasks, dashboards, alerts, and permissions is required.

If applications require uninterrupted writes when a node fails, backup-only approaches cannot meet tight RTO targets. You need HA or an automated, rehearsed failover mechanism.

## 14. Designing a 3-2-1 Strategy and Independent Backups

A common baseline strategy keeps at least:

- 3 copies of protected data.
- 2 distinct media types or failure domains.
- 1 copy stored off-site or out-of-region.

For time-series databases, also ensure:

1. **Immutable or offline copies:** prevent production accounts from deleting or altering backups.
2. **Encryption:** encrypt in transit and at rest; store encryption keys separately from backup storage.
3. **Separated credentials:** backup jobs use least-privilege read/copy permissions; restore credentials reside in a separate secret store.
4. **Metadata:** securely store databases/buckets, retention policies, organizations, users/tokens, tasks, dashboards, alerts, and related configs.
5. **Catalog/manifest:** save manifests, timestamps, versions, backup types, and checksums to know exactly what a backup contains.
6. **Retention:** retain daily, weekly, and monthly restore points matching RPO/compliance rules.
7. **Off-site:** backups do not share servers, disk arrays, zones, or cloud accounts with the source.
8. **Restore tests:** test periodically on isolated targets, rather than merely checking that backup files exist.

In Enterprise 1.x, metastore backups can contain credentials; in OSS 2.x, token hashing affects backup contents and full restore steps. Protect backups with the same rigor as production data.

## 15. Deriving Backup Schedules from RPO

Backup frequency is a primary factor in RPO. For example, if maximum RPO is 4 hours, backups must complete more frequently than every 4 hours, accounting for job runtime, retries, storage hiccups, and verification.

Illustrative schedule:

| Target | Reference Implementation |
| --- | --- |
| 24-hour RPO | Daily full backup, off-site copy, and job verification |
| 4-hour RPO | Backups at intervals shorter than 4 hours, completion-time monitoring, and retries |
| 15-minute RPO | Requires log/replication mechanisms or backups matching that cadence; daily backups will not meet it |
| Near-zero RPO | Requires verified synchronous durability/replication; periodic backups still needed for logical errors |

Never use the backup start time as the RPO anchor. Use the verified completion time. If a backup job takes 90 minutes, data arriving during that window affects the recovery point depending on the product's snapshot semantics.

## 16. Failover and Disaster Recovery Runbooks

### 16.1. Single-Node Failure Failover

1. Check health endpoints, node status, and storage/network errors.
2. Identify the failed node role: meta, data, ingest, query, or compactor.
3. Check quorum, shard replicas, or read replica lag.
4. Remove the failed node from the load balancer via health checks.
5. Verify writes/queries succeed on surviving nodes.
6. Monitor hinted handoff or WAL replica catch-up.
7. Replace the failed node, sync data, and return it once healthy.
8. Document interruption duration and any delayed data.

Never run a full-cluster backup restore just because one node failed if the cluster retains valid replicas and consistent metadata. Overly broad restores can overwrite newer data.

### 16.2. Cluster or Site Loss DR

1. Declare the incident and establish the cutoff timeline.
2. Choose the recovery site/region and identify the data source: replica, EDR remote, or backup.
3. Check replication lag or backup manifest/completion timestamps.
4. Provision storage and compatible InfluxDB versions.
5. Restore metadata, shard/bucket/table data, and configurations per version procedure.
6. If using asynchronous replication, reconcile queues and missing intervals.
7. Cut over Telegraf/application writes and query endpoints to the target.
8. Verify queries across old/new time ranges, sample counts, retention, and dashboards.
9. Open full traffic only after confirming permissions, TLS, alerts, and capacity.
10. Keep the old source isolated until reverse-sync or rebuild plans are finalized.

### 16.3. Preventing Split-Brain

Never let two independent clusters accept writes for the same logical dataset simultaneously without explicit writer selection, routing, and conflict policies. When the primary site recovers, both sides may hold different points or identical timestamps with conflicting field values.

Before failing back:

- Designate one authoritative source.
- Stop or block writes to the non-authoritative side.
- Identify the reconciliation time window.
- Check for duplicate points and conflicting values.
- Re-enable writes only after synchronization completes and routing is unambiguous.

## 17. Restore Testing and HA Drills

Backups are only valuable once proven restorable. A minimum drill should:

1. Generate a backup on the production schedule.
2. Copy the backup to an independent storage location or account.
3. Spin up an isolated InfluxDB target running a compatible version.
4. Restore metadata and data.
5. Verify databases/buckets, measurements/tables, retention, users/permissions, and tasks.
6. Run representative queries across multiple time ranges.
7. Compare series/point counts or validation aggregates against the source.
8. Measure elapsed time from restore start until queries/writes work.
9. Record any data gap relative to the final source timestamp.
10. Update actual RPO/RTO metrics and refine runbooks if targets are missed.

### 17.1. Recommended Drills

| Drill | What to Verify |
| --- | --- |
| Stop one Enterprise 1.x data node | Query routing, write consistency, hinted handoff |
| Lose one meta node | Raft quorum remains functional |
| Lose an InfluxDB 3 Enterprise query node | Load balancer drops node, surviving query replica serves |
| Increasing replica lag | Alerts, queues/buffers, and catch-up duration |
| Remote site disconnect | EDR queue, retention, and replay capability |
| Accidental bucket/database delete in lab | Recovery from backup taken prior to deletion |
| Full restore to new target | Metadata, tokens, dashboards, and queries work |
| Object storage access outage | Cluster error handling and recovery once storage returns |

Never run destructive drills against live production serving users. Use a lab environment or dedicated recovery target with approved change scheduling.

## 18. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Two InfluxDB nodes equal HA | Requires clustering semantics, shared/replicated data, health checks, routing, and failover |
| RF = 2 means we have a backup | Two online replicas can both receive deletes or bad data |
| Replication is always synchronous | InfluxDB v2 EDR and v3 EDR are asynchronous; InfluxDB Enterprise 1.x uses explicit write consistency levels |
| A successful backup job guarantees restore works | Must test restores on compatible versions and environments |
| Object storage versioning equals backups | Still requires snapshot/manifest consistency, retention, access isolation, and restore procedures |
| HA protects against accidental deletes | HA keeps bad actions online; backups provide prior restore points |
| v2 replication streams copy everything | Writes only; deletes and restores are not replicated |
| Load balancers give OSS single-node HA | When the lone node fails, no data-bearing standby exists |
| One backup file is enough | Need multiple restore points, off-site/immutable copies, and integrity checks |
| Both sites can be failed back simultaneously | Need one authoritative writer and reconciliation to prevent split-brain |

## 19. Lab: Designing Data Protection for a Metrics System

### Step 1. Write Objectives

Assume a simulated workload:

- 20,000 points/second.
- Dashboards query continuously during business hours.
- Maximum tolerable data loss on site outage: 5 minutes.
- Service must return within 30 minutes on single-node failure.
- Data retention: 30 days.

A 5-minute RPO and 30-minute RTO are lab targets, not default guarantees from InfluxDB.

### Step 2. Choose Topology

Compare:

- OSS single-node + backups: simple, but misses the 30-minute RTO if restores take longer.
- Enterprise 1.x cluster with suitable RF: survives node failures; still needs off-site backups for logical/site failures.
- OSS 2.x + EDR: provides asynchronous remote copy; must monitor lag/queues and maintain a promotion runbook.
- InfluxDB 3 Enterprise multi-node: shared object storage, ingest/query replicas, and compactor; still needs backup/DR.

### Step 3. Define Replication Policy

For Enterprise 1.x, choose RF and consistency based on node failure budget, write latency, and durability needs. Document why you chose one, quorum, or all.

For OSS 2.x, configure a replication stream in the lab; monitor queue size, latest status, and write errors. Disconnect the remote to observe queuing, then restore connectivity and measure catch-up time.

For InfluxDB 3 Enterprise, define ingest/query nodes, shared object store, and compactor; measure query replica lag as write throughput rises.

### Step 4. Build Backup Schedule

Select a backup schedule meeting the 5-minute RPO or document why backups alone cannot achieve it. When RPO is tighter than backup intervals, combine replication/streaming with independent backups.

### Step 5. Execute Restore Drill

Restore into a new target. Never restore over a running database. Verify:

- Databases/buckets/tables and retention policies.
- Data at the start, middle, and end of the retention window.
- Representative measurements/series.
- Dashboards/queries and access controls.
- Actual restore duration.

### Step 6. Write the Runbook

Document who decides failover, which endpoints change, which node is promoted, how replicas are verified, which backup is chosen, and how failback runs.

### Completion Criteria

- Can explain HA, replication, backups, and RPO/RTO.
- Can identify OSS/Enterprise differences across each InfluxDB generation.
- Does not confuse replication streams with backups or synchronous HA.
- Selects the correct backup/restore command or procedure for the version.
- Executed a real restore test in a lab environment.
- Produced failover and DR runbooks with data verification checkpoints.

## 20. Pre-Production Checklist

- [ ] Exact product and version identified: OSS 1.x, Enterprise 1.x, OSS 2.x, 3 Core, 3 Enterprise, or Cloud.
- [ ] RPO and RTO defined for each failure scenario.
- [ ] Target node, zone, and site failure tolerances defined.
- [ ] HA includes health checks, load balancing/routing, and capacity headroom.
- [ ] Replicas placed across appropriate failure domains.
- [ ] InfluxDB Enterprise 1.x has explicit meta-node quorum and RF.
- [ ] Write consistency and hinted handoff selected/monitored for the workload.
- [ ] OSS 2.x replication streams understood as asynchronous write replication, not synchronous HA.
- [ ] InfluxDB 3 Enterprise uses a supported shared object store and proper node modes.
- [ ] Replica lag, replication queues, WAL backlogs, and storage errors monitored.
- [ ] Backups include both required data and metadata.
- [ ] Backups stored off-site or in a separate failure domain.
- [ ] Backups have encryption, access isolation, and immutable/offline protection.
- [ ] Backup schedule meets RPO even after factoring in job completion duration.
- [ ] Verified version compatibility and credentials/tokens needed for restore.
- [ ] Periodic restore tests run against isolated targets.
- [ ] Measured real RTO from incident start to application recovery.
- [ ] Procedures documented for accidental deletion, corrupt writes, and ransomware.
- [ ] Failover, failback, and anti-split-brain runbooks documented.
- [ ] Cloud-managed services have documented SLAs, backup/restore ownership, and export paths.

## 21. Self-Check Questions

1. **What does HA solve?** Keeping the service running when nodes/components fail within architectural bounds.
2. **What does replication solve?** Maintaining data copies on other nodes or instances.
3. **What does backup solve?** Restoring data and metadata to a point prior to an incident.
4. **Why does replication not replace backups?** Bad data or delete commands can propagate to replicas.
5. **What is RPO?** Maximum acceptable data loss, usually measured in time.
6. **What is RTO?** Maximum acceptable duration to restore service operations.
7. **Does InfluxDB OSS 1.x have native clustering?** No; HA clustering is an Enterprise 1.x feature.
8. **What do three meta nodes in Enterprise 1.x provide?** Raft quorum and tolerance for one meta node failure.
9. **Does RF = 1 provide data redundancy?** No.
10. **How do quorum and all differ?** Quorum requires a majority of replicas; all requires every replica to acknowledge writes.
11. **Is hinted handoff a backup?** No; it is a durable queue to replay writes to temporarily offline nodes.
12. **Do InfluxDB OSS 2.x replication streams replicate DELETEs?** No; only write operations replicate.
13. **Does InfluxDB OSS 2.x have a native HA cluster?** No; OSS 2.x is single-node.
14. **Does InfluxDB 3 Core have built-in backup commands?** No; it uses manual object-storage backup procedures.
15. **What does InfluxDB 3 Enterprise HA rely on?** Multi-node architecture, shared object store, ingest/query modes, and read replicas.
16. **Is InfluxDB 3 EDR synchronous replication?** No; EDR is at-least-once asynchronous replication between instances.
17. **Why test restores?** Backup files may miss metadata, mismatch versions, or fail to recover as expected.
18. **Why maintain immutable/off-site backups?** To reduce the risk of backups being deleted or encrypted alongside production.

## 22. Official References

- [InfluxDB 1 OSS — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/clusters/): confirms OSS 1.x does not support clustering.
- [InfluxDB Enterprise 1.x — Clustering](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/): meta/data nodes, Raft quorum, replication factor, consistency, and hinted handoff.
- [InfluxDB Enterprise 1.x — Backup and restore](https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/): full, incremental, and metadata-only backups.
- [InfluxDB OSS 1.x — Backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable format, restore constraints, and WAL/cache limitations.
- [InfluxDB OSS 2.x — Replicate data](https://docs.influxdata.com/influxdb/v2/write-data/replication/replicate-data/): replication streams, queues, max age, and non-replicated operations.
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): influx backup, token requirements, and Cloud limitations.
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): influx restore, full restore, and token hashing.
- [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-storage backup/restore and copy order.
- [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/): HA, shared object store, read replicas, and node modes.
- [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): WAL replication, recovery concurrency, and replica buffers.
- [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): prerequisites, async APIs, and restore handles.
- [InfluxDB 3 Enterprise — Edge Data Replication](https://docs.influxdata.com/influxdb3/enterprise/edr/): at-least-once inter-instance replication and limitations.
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): distinguishing single-node Core from multi-node HA Enterprise.

**Key takeaway:** HA keeps services running; replication maintains data copies; backups keep independent recovery points. InfluxDB implements different mechanisms per generation and edition: OSS 1.x/2.x and 3 Core are single-node, Enterprise 1.x uses shard replication and quorum, and 3 Enterprise uses multi-node HA with shared object storage and read replicas. Define RPO/RTO, monitor lag/queues, store backups outside production failure domains, and rehearse restores before assuming a system is recoverable.
