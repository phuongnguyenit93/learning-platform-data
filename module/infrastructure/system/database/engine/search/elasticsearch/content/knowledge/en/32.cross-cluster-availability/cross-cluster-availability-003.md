# Cross-Cluster Replication, Leader, and Follower

Cross-cluster replication (CCR) allows an Elasticsearch cluster to replicate data from indices on another cluster. The cluster holding the source data acts as the **leader**; the cluster receiving copies holds the **follower index**. The follower asynchronously updates according to changes on the leader and can serve search queries in another location, supporting local reads close to users or preparing data for disaster recovery scenarios.

CCR is a unidirectional replication mechanism at the index level. It does not automatically create a multi-master system, does not resolve conflicts when two clusters write simultaneously, and does not automatically switch applications to a standby cluster. To use CCR for cross-cluster availability, you must design connections, access permissions, replication lag monitoring, and the procedure for promoting a follower into a writable index.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search, alongside hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Cross-Cluster Availability** chapter, this lesson focuses on the leader/follower model, configuring remote clusters, creating follower indices, monitoring replication lag, and handling failover.

## 1. Leader and follower model

A basic CCR topology involves two clusters:

- **Leader cluster:** receives application write operations and stores authoritative data in the leader index.
- **Follower cluster:** connects to the leader cluster, reads operations written on the leader, and applies them to the follower index.
- **Remote cluster alias:** connection name used by the follower cluster to reference the leader cluster.
- **Follower index:** index receiving replicated data. While following, this index is managed by Elasticsearch and rejects direct document write operations from applications.

Data flow:

~~~mermaid
flowchart LR
    APP[Write application] --> LI[Leader index]
    LI -->|Operation history and checkpoints| CCR[CCR on follower cluster]
    CCR --> FI[Follower index]
    QUERY[Read application in Region B] --> FI
    QUERY2[Read application in Region A] --> LI
~~~

The leader continues accepting writes while the follower reads new changes and updates incrementally. Because replication is asynchronous, the follower can lag behind the leader by some duration. That delay depends on write rate, networking, CPU/disk load, shard count, and the follower cluster's processing capacity.

A single leader index can be followed by multiple follower indices on different clusters. Each follower index has one source leader index at a time. If you need to reverse replication direction, you must execute a controlled unfollow and reconfiguration procedure.

### What CCR solves and does not solve

CCR replicates index data and the operation history required for the follower to catch up with the leader. Mapping updates are synchronized by CCR; index settings and cluster-level resources must be verified and managed separately per version.

CCR does not automatically replicate the entire cluster configuration. The following components require separate deployment plans:

- Index templates and component templates.
- Ingest pipelines and dependent scripts.
- ILM/SLM policies, lifecycle, and retention.
- Users, roles, API keys, certificates, and security settings.
- Cluster settings, node roles, allocation awareness, and repositories.
- Application configurations, alias routing, and secrets.

Therefore, a follower index with complete data may still not be ready to serve applications if templates, pipelines, access permissions, or dependent query configurations have not been prepared.

## 2. Prerequisites before enabling CCR

Before creating a follower index, check the conditions on both clusters.

**Version and subscription.** Confirm that the leader and follower versions fall within the CCR compatibility matrix for your Elasticsearch version. CCR is a subscription/license-dependent feature; verify entitlement across all involved environments before production deployment.

**Active leader index.** The source index must exist and be readable. Confirm the index is not closed, not deleted, and has normally functioning primary shards.

**Soft deletes.** CCR relies on operation history retained in Lucene soft deletes so the follower can read changes since the prior checkpoint. Indices created on modern Elasticsearch versions typically enable soft deletes by default. Inspect the source index:

~~~http
GET orders/_settings?filter_path=*.settings.index.soft_deletes.enabled,*.settings.index.soft_deletes.retention_lease.period
~~~

If an older index does not meet soft deletes requirements, evaluate creating a new index and reindexing data before using CCR. Do not modify a foundational setting on a live index without verifying version-specific conditions and impacts.

**History retention and retention leases.** The follower uses retention leases to ask the leader to keep the operation history needed for synchronization. If the follower disconnects longer than the recoverable history window, it may not be able to resume incremental replication normally and will require recovery or re-initialization. Set history retention appropriately for expected outages and monitor leases.

**Network and security.** The follower cluster must be able to reach the leader's remote cluster interface. Configure TLS, trust chains, certificates, or authentication mechanisms supported by the version. Use least-privilege permissions for replication and do not share cluster admin accounts with applications.

**Resources.** Provision CPU, heap, disk I/O, and network for both leader and follower. CCR adds work to read operation history on the leader and write data on the follower. Many followers or many followed indices can significantly increase load.

## 3. Setting up the remote cluster from the follower

The remote cluster connection is configured on the cluster acting as the follower, because the follower actively connects to the leader to pull changes.

First, choose a recognizable alias, such as **leader-prod**. This alias is merely a reference name in configuration; it does not have to match the cluster name.

Elasticsearch supports remote cluster connection modes depending on version and topology. In sniff mode, the follower uses one or more seed addresses to discover nodes capable of serving remote cluster connections. Addresses and ports must point to the remote cluster interface configured on the leader.

Example seed configuration in the follower cluster:

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster": {
      "remote": {
        "leader-prod": {
          "seeds": [
            "leader-remote-1.example.net:9443",
            "leader-remote-2.example.net:9443"
          ],
          "skip_unavailable": false
        }
      }
    }
  }
}
~~~

The addresses and ports above are examples only. The remote cluster interface port depends on configuration and version; do not default to the HTTP REST port 9200. Some older deployments use the transport port, whereas newer versions use a dedicated remote cluster interface.

In networks allowing connections only through a proxy, you can use proxy mode if supported by the version:

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.leader-prod.mode": "proxy",
    "cluster.remote.leader-prod.proxy_address": "leader-proxy.example.net:9443",
    "cluster.remote.leader-prod.skip_unavailable": false
  }
}
~~~

Configure only one mode matching your actual topology. With sniff mode, discovered nodes must have addresses reachable by the follower. With proxy mode, the proxy must properly forward the remote cluster protocol and port advertised by the leader.

After updating settings, verify the connection:

~~~http
GET _remote/info
~~~

The response indicates the alias, connection status, and remote cluster details provided by the current version. If the alias does not appear or connection status is unstable, check DNS, firewalls, ports, TLS certificates, authentication, and logs on both clusters.

### Securing cross-cluster connections

Do not expose the remote cluster interface to the public Internet without proper protection. Prefer private networks, firewall allowlists, TLS, and mutual authentication as supported by the version.

If the version supports remote cluster API keys, create a key with minimal cross-cluster replication permissions and configure credentials using secure settings. Never place secrets in persistent cluster settings, Markdown files, shell history, or snapshot metadata. With certificate-based mechanisms, ensure the follower trusts the CA and verifies the remote endpoint's identity properly.

Segregate privileges by role:

- On the leader: grant only the read and remote replication privileges required by the follower.
- On the follower: grant CCR and follower index management privileges only to operators or required automation.
- For read applications: grant search permissions on follower indices; do not grant replication management permissions.
- For write applications: write to the leader index per the chosen architecture; never write directly to an active follower index.

## 4. Creating a follower index

Once the remote cluster connection is active, create the follower index on the follower cluster using the Follow Index API. The follower index is normally created automatically by the API; the follower name must not already exist or conflict with existing indices or aliases.

For example, the follower cluster creates index **orders-replica** following index **orders** on remote cluster alias **leader-prod**:

~~~json
PUT orders-replica/_ccr/follow
{
  "remote_cluster": "leader-prod",
  "leader_index": "orders",
  "settings": {
    "index.number_of_replicas": 1
  }
}
~~~

In this example:

- **remote_cluster** is the alias configured on the follower cluster.
- **leader_index** is the source index name on the leader cluster.
- **settings** are settings for the follower index upon creation; choose a replica count appropriate for the follower cluster's topology.

When the API accepts the request, Elasticsearch begins creating and synchronizing the follower index. A successful initiation request does not mean all data has finished copying. Monitor CCR stats and wait for the follower to reach the desired checkpoint before serving production traffic.

An active follower index is managed by CCR and is read-only for normal document writes. If applications need to write data, you must promote it via the unfollow procedure first.

### Creating followers for multiple indices

You can create follower indices individually via the Follow Index API or use auto-follow to automatically follow new leader indices matching a pattern. Auto-follow is useful for logs or indices rolled over periodically by day.

Example creating an auto-follow pattern:

~~~json
PUT _ccr/auto_follow/logs-from-leader
{
  "remote_cluster": "leader-prod",
  "leader_index_patterns": [
    "logs-app-*",
    "logs-api-*"
  ],
  "follow_index_pattern": "replica-{{leader_index}}"
}
~~~

With this configuration, new leader indices matching the pattern are automatically followed by the follower cluster, creating follower indices using the target name pattern. The follower name in this example gets the **replica-** prefix.

List auto-follow patterns:

~~~http
GET _ccr/auto_follow
~~~

Inspect a specific pattern:

~~~http
GET _ccr/auto_follow/logs-from-leader
~~~

Delete a pattern when you no longer want to automatically follow new indices:

~~~http
DELETE _ccr/auto_follow/logs-from-leader
~~~

Deleting an auto-follow pattern does not delete follower indices created previously. Manage the lifecycle of existing follower indices through a separate process.

## 5. Monitoring status and replication lag

After creating a follower index, inspect status using CCR stats:

~~~http
GET orders-replica/_ccr/stats
~~~

You can view statistics for follower indices across the cluster:

~~~http
GET _ccr/stats
~~~

Commonly inspected diagnostic fields include:

- **leader_global_checkpoint:** highest checkpoint confirmed by the leader for the shard.
- **follower_global_checkpoint:** checkpoint applied by the follower.
- **last_requested_seq_no:** most recent sequence number requested by the follower from the leader.
- **operations_read / operations_written:** count of operations read or written within the statistics scope provided by the API.
- **read_exceptions / write_exceptions:** errors encountered while reading from the leader or writing to the follower.
- **fatal_exception:** severe error preventing the follower shard from continuing normal following.
- **time_since_last_read_millis:** time since the last read, if present in the running version.

Field names and structures can vary by Elasticsearch version. Inspect the full API response of your deployed version and build dashboards around the actual fields.

### Interpreting checkpoints properly

The difference between the leader global checkpoint and follower global checkpoint helps estimate the number of operations the follower still needs to apply. This is a sequence-number lag, not an exact number of seconds behind. Write rates on the leader can fluctuate dramatically, so combine checkpoint lag with time since last read, timestamps of the newest documents, and network metrics.

Illustrative example:

| Metric | Leader | Follower |
|---|---:|---:|
| Global checkpoint | 125000 | 124700 |
| Difference |  | 300 operations |

In this example, the follower trails the leader by roughly 300 operations on the measured shard. If the leader writes 10 operations/second, this lag clears quickly; if the leader writes 10,000 operations/second, 300 is negligible relative to the current write rate. Always track lag trends across multiple observations.

### Distinguishing replication lag from search freshness

A follower index may receive operations while applications do not see documents immediately due to refresh intervals and refresh behavior. Therefore:

- Replication lag reflects how far behind the follower is in applying write history from the leader.
- Search freshness reflects when new data becomes visible via search.
- End-to-end freshness also depends on ingest pipelines, processing time on the leader, and networking.

If follower checkpoints have caught up but queries still miss new documents, check refreshes and how applications read. If checkpoint lag grows continuously, investigate connectivity, follower processing throughput, and leader load.

## 6. Operating follower indices

CCR provides control operations to pause, resume, or terminate following.

### Pausing replication

Use the Pause Follow API when maintenance is needed or when preparing a controlled change:

~~~http
POST orders-replica/_ccr/pause_follow
~~~

Pause follow prevents the follower from pulling new operations while paused. The follower retains already-received data and can continue serving queries per application policy. During a pause, lag increases if the leader continues accepting writes.

### Resuming replication

After resolving the cause of the pause, resume:

~~~http
POST orders-replica/_ccr/resume_follow
~~~

After resuming, inspect CCR stats to confirm the follower resumes reading operations and lag decreases. If the required history is no longer available on the leader or a fatal exception occurred, resuming may be insufficient; investigate the cause and evaluate recovery.

### Terminating follow to convert into a standalone index

When you want the follower to become an independent writable index, complete the unfollow procedure. First pause replication, then close the follower index and call the Unfollow API:

~~~http
POST orders-replica/_ccr/pause_follow
~~~

~~~http
POST orders-replica/_close
~~~

~~~http
POST orders-replica/_ccr/unfollow
~~~

Unfollow turns the follower index into a regular index and terminates the replication relationship. This operation must be executed in the exact sequence and preconditions required by your Elasticsearch version. Afterward, check index status and reopen it if required by your version's procedure before applications start writing.

Never write documents to a follower index while it is still following. Never call unfollow without pausing and closing first as required by the API. This is an architectural change that affects replication continuity, so plan promotion, traffic switching, and rollback paths carefully.

## 7. Promoting a follower during a leader outage

CCR can provide a copy of data in another cluster, but it does not automatically decide which cluster is permitted to accept writes. Follower promotion is an operational procedure that must avoid split brain.

A disaster recovery scenario may include:

1. **Confirm leader outage:** determine that the leader is genuinely unable to serve and distinguish a transient network issue from cluster loss.
2. **Fence the leader:** ensure the old leader stops accepting writes from applications during promotion. This may require blocking traffic, revoking routes, or using infrastructure orchestration.
3. **Assess replication lag:** inspect the follower's last checkpoint and determine potential data loss relative to the leader.
4. **Pause follow:** pause the replication relationship to freeze the follower state.
5. **Close and unfollow:** convert the follower index into an independent index following the CCR procedure.
6. **Verify the index:** confirm the index is open, and check mappings, document counts, aliases, permissions, and required queries.
7. **Switch traffic:** update aliases, service discovery, or application configurations to read/write against the promoted cluster.
8. **Monitor post-cutover:** monitor write errors, search latency, cluster health, and disk capacity.
9. **Plan replication re-establishment:** when the old leader recovers, never allow both sides to write simultaneously. Choose one authoritative data source and design the new replication direction or resynchronize via a controlled procedure.

The critical step is fencing. If both the old leader and the promoted follower accept writes, the two datasets will diverge. CCR does not automatically merge changes or resolve conflicts between two clusters.

### Estimating RPO and RTO

- **RPO** depends on the timestamp of the last operation applied by the follower before the leader failed. Checkpoint lag and data timestamps help estimate potential data loss.
- **RTO** depends on incident detection time, fencing, pause/unfollow, index verification, traffic switching, and application validation.

Practice failover regularly in a testing environment. A healthy follower index does not prove that promotion and traffic switching can complete within the required RTO.

## 8. Common CCR errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Remote alias fails to connect | Misconfigured DNS, firewall, port, or TLS | Remote info, node logs, certificates, and remote interface |
| Follow API rejected | Insufficient privileges, wrong alias, or leader index unavailable | Security privileges, index name, and cluster health |
| Follower cannot keep up | Slow network, high leader write rate, or under-provisioned follower | CCR stats, CPU, disk I/O, and network |
| Lag increases continuously | Follower throughput is lower than leader write rate | Compare operation rates, shard distribution, and node capacity |
| Fatal exception present | Non-retryable error in current state | Read detailed exception and logs from both clusters |
| Resume fails to continue | Operation history expired or configuration error persists | Retention leases, soft deletes, and CCR stats |
| Applications miss new data | Refresh delay or replication lag | Checkpoints, refresh, and document timestamps |
| Cannot write to follower | Index is still following | Pause, close, unfollow per promotion procedure |

Specific root causes include:

- The leader index lacks soft deletes enabled or history retention is too short for the outage duration.
- Remote cluster connectivity was lost due to expired certificates or network changes.
- The follower cluster ran out of disk space, has unassigned shards, or has overloaded nodes.
- The leader index was deleted, closed, or altered out of band.
- Applications attempted to write directly to the follower index.
- Subscription or cross-cluster replication privileges became invalid.
- Versions of the two clusters are not in the compatibility matrix.

When investigating, collect CCR stats, cluster health, remote info, and logs from relevant nodes. Never hastily delete the follower index or recreate the follow relationship before determining what data has been replicated and whether sufficient operation history remains to continue.

## 9. Topology and capacity design

CCR increases load on both the leader and follower. Provision capacity for the following components:

**Leader cluster:**

- Disk reads to serve operation history alongside active search traffic.
- CPU and heap for replication requests, indexing, and search.
- Outbound network traffic to followers.
- Retention leases and historical data retained during follower outages.

**Follower cluster:**

- Inbound network traffic from the leader.
- CPU, heap, disk writes, and segment merges to apply operations.
- Storage capacity for follower primaries and replicas.
- Search workload from read applications in the follower's region.
- Headroom for recovery and backlog catch-up.

One leader serving multiple followers can generate substantial read and network load. Measure throughput, lag, and resource utilization as follower counts increase rather than extrapolating capacity from a small test.

### Partitioning by workload

Not every index needs to be replicated. Select indices based on requirements:

- Data needed for low-latency reads close to users in another region.
- Data requiring copies on a DR cluster.
- Indices needing search load offloaded from the write cluster.
- Data needed for reporting or analytics in a separate environment.

Do not arbitrarily replicate system indices or internal Elasticsearch data. Use feature-state backup/restore mechanisms or deploy appropriate configurations per feature.

## 10. End-to-end deployment example

Suppose a system has two clusters:

- **cluster-a:** handles order writes and holds the `orders` index.
- **cluster-b:** serves queries in another region and acts as standby when cluster-a fails.
- **leader-prod:** remote cluster alias configured on cluster-b.
- **orders-replica:** follower index on cluster-b.

Implementation steps:

**Step 1 — Verify the leader index on cluster-a**

~~~http
GET _cluster/health/orders
~~~

~~~http
GET orders/_settings?filter_path=*.settings.index.soft_deletes.enabled,*.settings.index.soft_deletes.retention_lease.period
~~~

**Step 2 — Configure the remote cluster on cluster-b**

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.leader-prod.seeds": [
      "leader-remote.example.net:9443"
    ],
    "cluster.remote.leader-prod.skip_unavailable": false
  }
}
~~~

**Step 3 — Verify connection on cluster-b**

~~~http
GET _remote/info
~~~

**Step 4 — Create the follower index on cluster-b**

~~~json
PUT orders-replica/_ccr/follow
{
  "remote_cluster": "leader-prod",
  "leader_index": "orders",
  "settings": {
    "index.number_of_replicas": 1
  }
}
~~~

**Step 5 — Monitor replication**

~~~http
GET orders-replica/_ccr/stats
~~~

**Step 6 — Verify read queries on the follower**

~~~json
GET orders-replica/_search
{
  "size": 10,
  "sort": [
    {
      "createdAt": "desc"
    }
  ],
  "query": {
    "term": {
      "status": "PAID"
    }
  }
}
~~~

Once the follower catches up, read applications can be configured to query cluster-b. Write applications continue writing to leader cluster-a. Upon failover, perform fencing and promotion per tested procedures before shifting write traffic to cluster-b.

## 11. CCR operational checklist

- [ ] Version and subscription support for CCR confirmed.
- [ ] Leader index satisfies soft deletes and retention lease requirements.
- [ ] Remote cluster alias configured on the follower cluster.
- [ ] Network, remote cluster interface, TLS, and authentication verified.
- [ ] Replication and follower management permissions follow least privilege.
- [ ] Follower index created via the Follow Index API.
- [ ] Applications never write directly to an active follower index.
- [ ] CCR stats collected with alerts for lag, exceptions, and fatal exceptions.
- [ ] Replication lag evaluated alongside write rate and search freshness.
- [ ] Storage and throughput capacity verified on both leader and follower.
- [ ] Separate synchronization plans exist for index templates, pipelines, lifecycle policies, and security configurations.
- [ ] Auto-follow patterns restricted to strict naming conventions.
- [ ] Pause, close, and unfollow procedures tested.
- [ ] Fencing, promotion, and traffic switch scenarios rehearsed.
- [ ] Plan ready to re-establish replication once the old leader recovers.

CCR brings data to another cluster and reduces preparation time when shifting services. Effectiveness depends on stable connections, sufficiently retained operation history, follower capacity to keep up, and rehearsed promotion workflows. Treat the leader as the authoritative write source in normal operations, monitor lag continuously, and shift write authority only after isolating the old source.
