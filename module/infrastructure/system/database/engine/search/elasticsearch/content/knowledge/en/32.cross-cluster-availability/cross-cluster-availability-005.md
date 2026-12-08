# Differences Between Replication and Backup

This lesson belongs to the **Cross-Cluster Availability** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. The content also covers hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

An Elasticsearch system needs to maintain availability when a node or an entire cluster fails, while also being able to recover data after accidental deletions, application bugs, or infrastructure failures. Both replication and backups provide recoverability, but they address different types of risk.

Replication maintains a copy of data close to the current state so service can continue or fail over to a standby cluster. Backups store a point-in-time dataset that can be restored later. With replication alone, logical errors can propagate to the replica. With backups alone, recovery time can be long and data generated since the last backup may be lost. Critical systems typically need both.

## Objectives

After this lesson, you will be able to:

- Distinguish between intra-cluster replica shards, cross-cluster replication (CCR), and snapshot backups.
- Explain replication lag, RPO, and RTO in a redundancy architecture.
- Identify which incident types replication handles and which require backups.
- Configure a basic follower index using CCR and monitor synchronization progress.
- Plan snapshots, retention, and restore testing.
- Design failover, failback, and recovery procedures without creating two simultaneous write sources.
- Combine replication with independent backups to reduce downtime and data loss risk.

## 1. What problems do replication and backup solve?

### 1.1. Replication

Replication is the process of maintaining one or more copies of data from a source. In Elasticsearch, two concepts must be distinguished:

- **Intra-cluster replica shards:** each primary shard can have one or more replica shards. Replicas are typically placed on different nodes to increase node fault tolerance and support read load.
- **Cross-cluster replication (CCR):** a follower index on a target cluster continuously pulls indexed operations from a leader index on a source cluster. CCR is commonly used for standby redundancy in another cluster or region, serving local reads, or preparing for failover.

Intra-cluster replica shards help a cluster survive certain node failures. They do not protect against failures that take out the entire cluster, deployment region, or cluster administrative credentials.

CCR extends copies to a more independent cluster. When the leader cluster becomes unavailable, the follower can be converted into a writable index and used to continue service after completing the failover procedure. While still following the leader, the follower index is managed in read-only mode and is not meant for direct application writes.

Replication is typically asynchronous. The follower may lag behind the leader by some interval due to network latency, indexing load, shard processing throughput, or connectivity errors. This gap is called replication lag.

### 1.2. Backup

A backup is a point-in-time copy of data stored in a repository so it can be restored when needed. In Elasticsearch, the standard backup mechanism is snapshots.

Snapshots store index data and metadata needed for recovery. Depending on snapshot configuration, they can also include global cluster state and feature states. Snapshot repositories typically reside on a shared filesystem or object storage, independent of Elasticsearch node data directories.

Snapshots can be retained across multiple points in time. When data is accidentally deleted or corrupted, operators can select a snapshot from before the error occurred to restore. This is a crucial difference from replication, which continuously forwards new changes to the replica.

Backups also have limitations. The latest snapshot may lag behind the outage timestamp by some interval; restoring requires resources, storage capacity, and time. An untested snapshot does not prove an organization can recover within its committed RTO.

### 1.3. Comparison table

| Criterion | Replica shard | CCR | Snapshot backup |
|---|---|---|---|
| Scope | Nodes within the same cluster | Two independent clusters | Backup repository |
| Primary purpose | Node fault tolerance, scale read capacity | Cluster standby, reduce failover time | Restore to a point in time |
| Update mechanism | Synchronized via intra-cluster shard operations | Continuously replicates operations from leader to follower | Captured on schedule or on demand |
| Data latency | Follows intra-cluster replication mechanics | Has replication lag | Depends on snapshot schedule |
| Accidental deletion or bad writes | Can appear on every shard copy | Typically forwarded to follower | Can restore a pre-incident snapshot |
| Recovery | Cluster reallocates shard copies automatically | Requires converting follower to standalone index on failover | Requires restoring indices or feature states |
| Retaining multiple historical points | No | Not its primary goal | Policy-based retention |
| Infrastructure dependencies | Cluster nodes and disks | Network, two clusters, and remote configuration | Repository, credentials, and restore procedures |

Never rely on a single column to evaluate data protection. A design may need replicas for node fault tolerance, CCR for cluster failover, and snapshots for historical data recovery.

## 2. Failure types and appropriate mechanisms

| Failure | Replica shard | CCR | Snapshot backup |
|---|---|---|---|
| One data node stops | Can keep serving if shard copies remain active | Does not directly replace node recovery in source cluster | Can recover if data must be rebuilt |
| Entire source cluster lost | Insufficient if all nodes share a failure domain | Follower can be promoted if data is caught up | Build new cluster and restore |
| Entire deployment region lost | Insufficient if replicas are in the same region | Can continue in another region if follower is independent | Can restore in another region if repository remains accessible |
| User accidentally deletes index or documents | Deletions can propagate to replicas | Deletions can be replicated | Restore from pre-deletion snapshot |
| Application writes corrupted data | Bad data can be replicated | Bad data can be replicated | Can revert to snapshot before bad data was written |
| Credentials or roles misconfigured | Not a configuration history mechanism | Does not automatically replace configuration backup | Can recover feature states or config if snapshots saved them |
| Backup repository deleted | Not directly affected | Not directly affected | Backups may become unavailable |

Replication protects availability while copies remain functional. Backups protect the ability to revert to an earlier state. Place replicas and backups in separate failure domains so a single incident cannot destroy everything.

## 3. Replication in Elasticsearch

### 3.1. Intra-cluster replica shards

An index has primary shards and a replica count controlled by `index.number_of_replicas`.

Example creating an index with three primary shards and one replica:

```http
PUT /orders
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Each replica shard is a copy of its corresponding primary shard. Elasticsearch never places a primary and replica of the same shard on the same node. When a node hosting a primary fails, an eligible replica can be promoted to primary.

Inspect shard allocation:

```http
GET /_cat/shards/orders?v
GET /_cluster/health/orders
```

If a cluster has only one node and an index requests one replica, the replica cannot be allocated onto the same node as the primary. The index can stay yellow even while the primary continues serving. To achieve node fault tolerance, the topology needs enough nodes and appropriate allocation rules.

Replica shards are not an independent backup. If an application accidentally deletes a document, the deletion is processed as a data mutation and shard copies converge to the new state. Replicas do not provide history to roll back prior to the deletion.

### 3.2. Cross-cluster replication (CCR)

CCR establishes a unidirectional relationship from a leader index on the source cluster to a follower index on the target cluster.

```mermaid
flowchart LR
    A["Leader cluster / orders"] -->|"operations over remote connection"| B["Follower cluster / orders-follower"]
    B --> C["Read traffic / standby"]
    B --> D["Promote during failover"]
    E["Snapshot repository"] -.->|"independent backup"| F["Restore when needed"]
```

The leader continues accepting writes. The follower reads operations from the leader and applies them in the required order. Applications can query the follower for read workloads, but cannot write directly to the follower while it remains in the following state.

CCR is useful in scenarios such as:

- Maintaining a copy in another region in preparation for disaster recovery.
- Serving queries in a region closer to users.
- Offloading reporting read traffic from the leader cluster.
- Preparing cluster switches during maintenance or outages.

CCR does not automatically synchronize all cluster-level components. Templates, ingest pipelines, ILM policies, users, roles, cluster settings, plugins, certificates, and application configurations must be managed or deployed separately. Maintain a dependency checklist so the follower can serve immediately once promoted.

### 3.3. Preparing the remote cluster connection

The follower cluster must declare the leader cluster as a remote cluster. The example below uses seed mode with transport addresses of eligible nodes:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.remote.production.seeds": [
      "leader-es-01.example.net:9300",
      "leader-es-02.example.net:9300"
    ]
  }
}
```

`production` is the remote cluster alias used in CCR APIs. Addresses and ports must be reachable from follower nodes according to the system's network topology, TLS, and security policies.

Verify the remote cluster:

```http
GET /_remote/info
```

Verify that the connection is established, check connection status, and confirm remote cluster details before creating followers. If the connection is unstable, the follower may fall behind or retry continuously.

### 3.4. Creating a follower index

The follower index needs configuration compatible with the leader, including matching primary shard count and appropriate mappings. Suppose the leader has an `orders` index with three primary shards. Create the corresponding follower index:

```http
PUT /orders-follower
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Then start following:

```http
PUT /orders-follower/_ccr/follow
{
  "remote_cluster": "production",
  "leader_index": "orders"
}
```

The follower index must be created and configured according to CCR requirements in your Elasticsearch version. Never write documents directly to the follower while it is following the leader.

Inspect status and statistics:

```http
GET /orders-follower/_ccr/stats
GET /_remote/info
GET /_cluster/health/orders-follower
```

Monitor metrics related to leader and follower checkpoints, pending operations, read/write errors, and processing times. A follower with a green index status can still lag behind the leader; inspect replication lag instead of relying solely on cluster health.

### 3.5. Auto-following new indices

When the leader continuously creates new indices via rollover, you can use an auto-follow pattern so the follower automatically tracks matching indices. This is typically helpful for daily indices or data streams with continuously changing backing indices.

Example:

```http
PUT /_ccr/auto_follow/orders-pattern
{
  "remote_cluster": "production",
  "leader_index_patterns": ["orders-*"]
}
```

Auto-follow avoids manually issuing follow requests for each new index. However, validate patterns so you do not accidentally replicate indices outside the application's scope. Mappings, templates, aliases, and lifecycle settings on the follower cluster still require proper design.

## 4. Replication lag and data loss risk

### 4.1. Why does a follower lag behind?

A follower can fall behind the leader due to:

- Bandwidth or latency between the two clusters.
- Leader write rates exceeding follower processing capacity.
- Saturated CPU, disk I/O, or heap on the follower.
- Ongoing shard allocation or recovery.
- Remote cluster disconnects or authentication failures.
- Replication batching and polling schedules unable to keep pace with workload.

When replication lag grows, the follower can still return valid search results, but those results will omit the latest operations from the leader.

### 4.2. Measuring lag and alerting

Monitor CCR stats regularly:

```http
GET /orders-follower/_ccr/stats
```

Watch leader and follower checkpoints, time since last read, follow task errors, retry counts, and resource utilization on both clusters. Exact field names can vary by version, so cross-check responses against your deployed version's documentation.

A simple interpretation:

```text
checkpoint_gap = leader_global_checkpoint - follower_global_checkpoint
```

A persistently large checkpoint gap signals the follower is failing to keep up with the leader. This metric counts operations rather than direct time. Combine timestamps, write rates, and sync durations to estimate lag in seconds or minutes.

Set alerts for:

- Replication lag exceeding RPO thresholds.
- Persistent follow task errors.
- Remote cluster disconnection.
- Follower disk or CPU nearing capacity limits.
- Follower unable to allocate shards.
- Continuously growing checkpoint gap rather than converging to a steady level.

### 4.3. CCR RPO

RPO (Recovery Point Objective) is the maximum amount of data an organization is willing to lose during an outage.

With asynchronous CCR, actual RPO depends on replication lag at the moment the leader stops operating. If the follower had caught up with the leader prior to failover, unreplicated data is minimal. If the follower lagged by 90 seconds, operations from that window may be absent on the follower.

Do not claim a zero RPO for CCR without a mechanism confirming the follower has received and applied all required operations before acknowledging transactions to users. Measure lag under heavy load and set operational thresholds based on real metrics.

## 5. Backups with snapshots

### 5.1. Snapshot repository

Elasticsearch uses snapshot repositories to store snapshots. A repository can sit on a shared filesystem or object storage through an appropriate repository plugin.

Registering a filesystem repository is a simple example:

```http
PUT /_snapshot/dr_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots"
  }
}
```

The path must be declared in `path.repo` on nodes requiring access, and the filesystem must be properly mounted. For object storage, use plugins, permissions, and credentials suited to your environment.

If multiple clusters access the same repository, only one cluster may write to the repository at a time. Other clusters should register the repository in read-only mode. Never manually copy, rename, or delete internal repository files.

### 5.2. Creating snapshots

Example snapshot of order data, excluding global cluster state and feature states:

```http
PUT /_snapshot/dr_repo/orders-20261129
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"]
}
```

Inspect snapshots:

```http
GET /_snapshot/dr_repo/orders-20261129
GET /_snapshot/dr_repo/_all
```

Snapshots are stored incrementally at the segment level. Subsequent snapshots reuse segments already present in the repository; new storage consumption primarily comes from new segments or segments rewritten via merges. Thus, do not estimate repository size by multiplying index size by snapshot count.

### 5.3. Scheduling snapshots and retention

Snapshot Lifecycle Management (SLM) automates snapshot creation and expired snapshot deletion per policy.

Example daily snapshot with time-based retention:

```http
PUT /_slm/policy/orders-daily
{
  "schedule": "0 0 2 * * ?",
  "name": "<orders-daily-{now/d}>",
  "repository": "dr_repo",
  "config": {
    "indices": ["orders-*"],
    "include_global_state": false,
    "feature_states": ["none"]
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Retention must reflect recovery requirements, archive duration, and data loss tolerance. If snapshots run daily, snapshot-based RPO can be nearly a day—or longer if scheduled runs fail. For critical indices, schedule snapshots more frequently or combine with CCR.

The backup repository needs its own failure domain. If snapshots and the production cluster share the same storage system or delete-capable credentials, a single failure or malicious act can wipe out both live data and backups. Consider separate write permissions, restricted credentials, versioning, or object storage immutability per organizational policy.

### 5.4. Testing restores

A snapshot showing a successful status still requires restore verification. You can restore indices under a different name to validate data without replacing live indices:

```http
POST /_snapshot/dr_repo/orders-20261129/_restore
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"],
  "rename_pattern": "orders-(.+)",
  "rename_replacement": "restore-orders-$1"
}
```

After restoring, inspect:

```http
GET /_cat/indices/restore-orders-*?v
GET /restore-orders-000001/_count
GET /restore-orders-000001/_mapping
GET /_cluster/health
```

Run representative business queries, compare document counts, and verify aliases, templates, pipelines, or dependent configurations. Measure restore duration and replica recovery time to calculate realistic RTO.

## 6. Failover from leader to follower

Failover is the process of shifting service from the leader cluster to the follower when the leader can no longer serve or during a planned region switch.

### 6.1. Pre-incident preparation

A follower cluster is only useful if it can operate independently. Prepare:

- CCR running with lag within RPO limits.
- Sufficient storage, nodes, and replicas in the follower cluster.
- Templates, pipelines, ILM policies, aliases, and cluster configurations already deployed.
- Required accounts, roles, API keys, certificates, and secrets.
- DNS, load balancers, or service discovery able to shift traffic.
- Procedures to prevent applications from continuing to write to the old leader.
- Executed drills for follower promotion and failback.

Do not wait until the leader fails to inspect the follower. An unmonitored follower or one missing dependent configs may be unfit to take over.

### 6.2. Planned failover

For a planned region switch, execute in order:

1. Announce the cutover window and throttle or pause writes to the leader.
2. Confirm the follower has caught up to the required checkpoint.
3. Block remaining writers to avoid generating new data on the leader.
4. Pause follow on the follower.
5. Close the follower index and call unfollow per the CCR procedure.
6. Reopen the index as a standalone index.
7. Switch applications to the new cluster and verify reads/writes.
8. Monitor errors, latency, indexing, and cluster health after cutover.

Example APIs to convert a follower into a standalone index:

```http
POST /orders-follower/_ccr/pause_follow
POST /orders-follower/_close
POST /orders-follower/_ccr/unfollow
POST /orders-follower/_open
```

Steps must run sequentially. Unfollow requires the follower index to be closed. Verify each operation's response and index state before switching traffic. Do not run these requests concurrently.

### 6.3. Emergency failover

When the leader has lost connectivity, you may no longer be able to verify whether the follower received all final operations. Operations teams should:

1. Confirm the leader truly cannot continue accepting writes or isolate it from applications.
2. Inspect the last checkpoint and replication lag recorded by the follower.
3. Clearly communicate the timestamp of the last replicated data and estimated RPO.
4. Pause follow, close, unfollow, and open the follower sequentially.
5. Switch traffic to the follower after verifying permissions, indices, and dependencies.
6. Log potentially missing transactions for reconciliation against business data sources.

If the leader merely suffered a network partition and still receives writes, promoting the follower can create two clusters accepting writes simultaneously. This is application-level split brain. Ensure fencing mechanisms or a clear single-writer decision before opening write traffic.

### 6.4. Failback to the old cluster

Failback is returning to the original cluster after the outage is resolved. Never re-enable the old relationship and allow both sides to write.

General procedure:

1. Designate the currently active cluster as the primary data source.
2. Reconcile data written while running on the follower.
3. Rebuild or clean up the old cluster per plan.
4. Establish a new replication direction from the active cluster to the old cluster, or use snapshot/restore to re-bootstrap.
5. Wait for the new follower to catch up and verify lag.
6. Execute a planned cutover similar to failover.
7. Enable writes on the target cluster only after isolating writers on the source cluster.

Post-failover replication direction must be explicitly redesigned. Never assume the old follower can automatically become a leader and reverse-sync without proper recovery operations.

## 7. RPO, RTO, and choosing a strategy

### 7.1. Distinguishing RPO and RTO

- **RPO:** maximum acceptable data loss, typically expressed as time.
- **RTO:** maximum time to restore service to an acceptable state.

Replication lag affects CCR's RPO. Snapshot intervals and successful snapshot timestamps affect backup RPO. Failing over to a follower is generally faster than restoring a large cluster, but only when the follower is sufficiently fresh and has all dependent configurations ready.

Snapshot RTO depends on data volume, repository bandwidth, disk speed, shard count, restore parallelism, and application validation time. RTO cannot be inferred solely from the restore API returning.

### 7.2. Strategy selection examples

| Requirement | Appropriate strategy |
|---|---|
| Only need single-node fault tolerance | Replica shards on different nodes |
| Need fast region failover when a cluster fails | CCR to an independent cluster, with rehearsed failover |
| Need to revert prior to accidental deletion | Snapshots with retention |
| Need recovery from ransomware or repository deletion | Snapshots in a separate failure domain, controlled delete permissions, and immutable backups if appropriate |
| Need both low downtime and data history | Combine replicas, CCR, and snapshots |

For example, a system targeting a 1-minute RPO and 15-minute RTO might use continuously monitored CCR with followers alongside hourly snapshots or long-term archive schedules. However, real load testing is required to prove lag stays under 1 minute and promotion/traffic cutover finishes within 15 minutes. SLA numbers are not met automatically simply by turning on CCR.

### 7.3. Decision matrix

When selecting a solution, evaluate simultaneously:

- Acceptable data loss level.
- Service recovery time target.
- Expected frequency and type of failures.
- Cost of standby clusters and repositories.
- Cross-region replication bandwidth.
- Operational, monitoring, and drill capabilities.
- Historical retention or auditing requirements.
- Backup access controls and independence.

If only node fault tolerance is needed, replica shards may suffice. If cluster failover is required, CCR is more appropriate. If reverting before logic errors or keeping history is necessary, snapshots are mandatory.

## 8. Monitoring and operations

### 8.1. Replication metrics

Monitor on both leader and follower:

| Group | Metrics |
|---|---|
| Connectivity | Remote cluster connected, reconnect count, TLS or authentication errors |
| Synchronization | Leader/follower checkpoints, checkpoint gap, time since last read |
| Load | Operations read/write, batch size, queues, and retries |
| Resources | CPU, heap, disk I/O, disk free, network throughput |
| Shards | Follower shard health, unassigned shards, recovery, and allocation |
| Application | Search latency, error rate, read/write traffic, and region-switch capability |

Alerts should reflect both lag magnitude and lag duration. A brief spike may recover on its own; continuously growing lag indicates the follower cannot keep up with ingest rates.

### 8.2. Backup metrics

Monitor:

- Snapshot success/failure.
- Snapshot completion duration.
- Timestamp of the most recent successful snapshot.
- Repository size and daily growth rate.
- Retention and number of retained snapshots.
- Repository, credential, quota, or network errors.
- Restore test results and measured recovery times.

Do not alert only when snapshots fail. Also alert when snapshots miss schedules, repositories near capacity, or snapshot durations exceed allowed windows.

### 8.3. Common diagnostic APIs

CCR:

```http
GET /_remote/info
GET /_ccr/stats
GET /orders-follower/_ccr/stats
GET /_cat/indices?v
GET /_cluster/health
```

Snapshots:

```http
GET /_snapshot/dr_repo/_all
GET /_snapshot/dr_repo/orders-20261129
GET /_slm/status
GET /_slm/policy
```

These APIs provide data for dashboards or automation collectors. Define appropriate permission policies so monitoring accounts hold read-only access.

## 9. Common design mistakes

- **Treating replica shards as backups:** accidental deletions or corrupted data appear across all shard copies.
- **Treating CCR as backups:** CCR continuously forwards new operations, including updates and deletes. It provides no independent history to roll back to a pre-incident state.
- **Failing to measure replication lag:** a follower can lag by many minutes while dashboards only show green cluster health.
- **Checking only remote connectivity:** a connected remote cluster does not mean every follower shard is keeping up.
- **Failing to prepare an independent follower cluster:** missing roles, templates, pipelines, aliases, certificates, or secrets prevent the follower from taking over applications.
- **Allowing both clusters to write:** after failover, an old leader still accepting writes creates diverged data.
- **Having no snapshots outside the failure domain:** infrastructure outages or admin privilege compromises can wipe out both cluster and backups.
- **Never testing restores:** snapshots may exist yet fail to restore due to versions, plugins, repositories, or insufficient disk space.
- **Never rehearsing failover:** pause, close, unfollow, open, and traffic cutover can exceed RTO.
- **Never rehearsing failback:** data written to the follower post-failover may be absent on the old cluster.

## 10. Hands-on exercise

Suppose an e-commerce system has an `orders` index on a production cluster. Operational requirements demand continuing reads/writes if the primary region cluster is lost and being able to restore data to a state before a user's accidental deletion.

Execute in a testing environment:

1. Create leader index `orders` with mappings and three primary shards.
2. Build a follower cluster in an independent environment and configure the remote cluster.
3. Create `orders-follower` and start following the leader.
4. Ingest documents into the leader and verify the follower receives them.
5. Monitor CCR stats while increasing indexing load and observe the checkpoint gap.
6. Temporarily disconnect the remote link in the lab, measure lag and catch-up time after reconnecting.
7. Take a snapshot of `orders` into an independent repository and verify snapshot success.
8. Delete a document on the leader and observe the change reflected on the follower.
9. Restore the pre-deletion snapshot into a newly named index and verify the document reappears in the restored copy.
10. Perform a planned failover: stop writes to leader, confirm follower catches up, pause/close/unfollow/open the follower.
11. Point the lab application to the follower and test reads/writes.
12. Record RPO, RTO, peak replication lag, restore duration, and missing dependencies.

Discussion questions:

- Why can a follower serve queries yet lack the very latest operations?
- When a document is deleted on the leader, what happens on the follower? How does a pre-deletion snapshot help?
- Why does CCR not replace snapshot backups?
- When are intra-cluster replica shards sufficient?
- Before promoting a follower, how do you ensure the old leader stops accepting writes?
- Which configurations must be deployed separately on the follower cluster?
- If snapshots succeed but restoring takes 2 hours against a 30-minute RTO, what must be improved?
- How do you prove backups are recoverable rather than merely present in a repository?

## 11. Replication and backup design checklist

- [ ] Defined RPO and RTO for every workload.
- [ ] Distinguished replica shards, CCR, and snapshot backups.
- [ ] Distributed replica shards across different nodes.
- [ ] Placed the follower cluster in an appropriate failure domain.
- [ ] Verified remote connections, TLS, and CCR privileges.
- [ ] Monitored replication lag and checkpoint gaps.
- [ ] Prepared templates, pipelines, ILM, aliases, roles, and secrets for the follower.
- [ ] Implemented mechanisms preventing two clusters from accepting writes post-failover.
- [ ] Stored snapshots in a repository independent of the production cluster.
- [ ] Configured appropriate retention and repository access controls.
- [ ] Monitored snapshot success and timestamp of the latest snapshot.
- [ ] Rehearsed restores into test indices or clusters.
- [ ] Rehearsed failover and failback.
- [ ] Measured actual RPO/RTO and updated runbooks after every drill.

Replication and backups are two complementary layers of protection. Replica shards help clusters survive node failures; CCR maintains copies on another cluster to support rapid cutover; snapshots preserve independent points in time for recovering from logical errors or widespread disasters. Design all three around RPO, RTO, failure domains, and real operational capacity, then drill regularly to verify the system recovers as expected.
