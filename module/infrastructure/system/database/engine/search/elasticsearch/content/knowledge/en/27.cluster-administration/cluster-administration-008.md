# Adding Nodes, Removing Nodes, and Maintenance Planning

Elasticsearch allows scaling a cluster by adding nodes, assigning specialized roles, and automatically balancing shards across eligible nodes. When maintaining or removing nodes, administrators must control shard relocation, master election quorum, and remaining capacity so the cluster continues serving safely.

This lesson belongs to the **Cluster Administration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish node roles and select an appropriate topology.
2. Add nodes to a formed cluster using enrollment or discovery.
3. Verify a new node joined the right cluster and received the right roles.
4. Evaluate capacity before scaling out or removing nodes.
5. Drain shards off a data node using allocation filters.
6. Remove a master-eligible node while preserving voting quorum.
7. Perform controlled rolling restarts, role changes, and full-cluster restarts.
8. Monitor recovery, allocation, health, and handle common maintenance scenarios.

> Configuration examples in this lesson are for self-managed Elasticsearch 8.x/9.x. Elastic Cloud Hosted, ECE, and ECK have their own topology management mechanisms; modify capacity via deployment/operator controls rather than manually editing nodes on servers.

## 1. Nodes and Cluster Topology

An Elasticsearch node is a running process. Multiple nodes sharing the same `cluster.name` and connecting to each other form a cluster. Each node can hold one or more roles; even without a specialized role, every node can receive client requests and coordinate requests to nodes holding shards.

Adding nodes typically serves one or more goals:

- Increase CPU, RAM, disk, or I/O for overloaded workloads.
- Increase fault tolerance by spreading shards and replicas.
- Separate workloads for indexing, ingest, search coordination, or machine learning.
- Tier data by data tier and lifecycle.
- Replace aging hardware, upgrade OS, or maintain servers.
- Increase network throughput and reduce resource contention across workloads.

Elasticsearch automatically updates cluster state, allocates replicas, and balances shards when nodes join or leave the cluster. A node appearing in `_cat/nodes` does not mean the cluster has finished recovery; monitor shard allocation and health until stable.

### 1.1. Example Topology

A production cluster can separate roles as follows:

```mermaid
flowchart TB
    C["Applications / Kibana / API clients"] --> LB["Load balancer"]
    LB --> CO["Coordinating nodes"]
    CO --> D["Data tiers"]
    I["Ingest nodes"] --> D
    ML["ML / Transform nodes"] --> D
    M1["Master-eligible A"] <--> M2["Master-eligible B"]
    M2 <--> M3["Master-eligible C"]
    M3 <--> M1
    D --> H["Hot / Content"]
    D --> W["Warm"]
    D --> CL["Cold"]
    D --> F["Frozen"]
```

The diagram shows logical role groups; not every cluster needs every separate node group. Small clusters can combine multiple roles on the same node. As workload grows, separating roles limits CPU, heap, disk, and network contention.

### 1.2. Scaling Principles

- Add nodes with roles matching the bottleneck. Adding data nodes will not fix bottlenecks in ingest or coordinating.
- Check whether shards can move onto the new nodes. Allocation filters, tier preferences, awareness, and disk watermarks can block allocation.
- Leave headroom for node failures and recovery; do not size capacity strictly for steady-state conditions.
- Add nodes in observable batches. Let the cluster finish relocation before adding more nodes or starting subsequent maintenance.
- Do not arbitrarily increase master-eligible nodes just to add data capacity.

## 2. Node Roles to Know

Roles are declared via `node.roles` in `elasticsearch.yml`. When this list is set, the node takes only the roles listed. If omitted, Elasticsearch assigns a broad set of default roles such as `master`, `data`, the data tiers, `ingest`, `ml`, `remote_cluster_client`, and `transform`.

A cluster needs at least one node with `master`, and needs `data_content` together with `data_hot`, or the general `data` role. Some features require additional corresponding roles.

| Role | Responsibility | When to dedicate |
|---|---|---|
| `master` | Manages cluster state, node membership, index metadata, and shard allocation | Multi-node clusters or clusters with heavy workloads |
| `voting_only` | Participates in master election quorum without becoming elected master; always paired with `master` | Need a tie-breaker node |
| `data` | Holds shards and serves CRUD, search, and aggregations across all tiers | Simple clusters not using specialized tiers |
| `data_content` | Stores content data that does not age-tier | Catalogs, articles, profiles |
| `data_hot` | Stores new time-series data with frequent ingest and queries | Recent logs and metrics |
| `data_warm` | Stores older, less frequently updated data | Time series queried with few updates |
| `data_cold` | Stores infrequently accessed data; can use regular indices or fully mounted searchable snapshots | Archives needing local data |
| `data_frozen` | Serves partially mounted searchable snapshots via shared cache | Very large archives queried rarely |
| `ingest` | Runs ingest pipelines prior to indexing | Heavy parse/enrich workloads |
| `remote_cluster_client` | Connects to remote clusters | Cross-cluster search/replication |
| `ml` | Runs machine learning features | Anomaly detection and ML jobs |
| `transform` | Runs transform tasks | Continuous/batch transforms |
| `node.roles: []` | Coordinating-only node, solely receives and coordinates requests | Large clusters needing coordination offload |

Every node has coordinating capability. Coordinating-only is configured with an empty list, not a role named `coordinating`. Adding too many coordinating-only nodes can increase cluster state overhead because the elected master awaits acknowledgments from every node.

### 2.1. Dedicated Master-Eligible Nodes

Master nodes handle lightweight but critical management tasks. When a master is overloaded by indexing/search or other workloads, the cluster may respond slowly to cluster state changes, index creation, rollover, and shard allocation.

In large clusters, separate three dedicated master-eligible nodes:

```yaml
node.name: master-01
node.roles: [ master ]
```

These nodes can still receive and coordinate requests, but should not be used as primary search/indexing endpoints. Reserve steady CPU, RAM, heap, and storage for cluster metadata.

### 2.2. Voting-Only Nodes

A voting-only node participates in elections and cluster state commits, but cannot become the elected master. You can configure a dedicated tie-breaker node:

```yaml
node.name: master-voter-03
node.roles: [ master, voting_only ]
```

High availability requires at least three master-eligible nodes, of which at least two are not `voting_only`. This allows the cluster to keep electing a master if one node fails. Never stop half or more of the nodes in the voting configuration simultaneously.

### 2.3. Data Tiers and the General Data Role

A node can belong to multiple tiers. Example:

```yaml
node.name: data-hot-01
node.roles: [ data_content, data_hot ]
```

To provide content and hot data tiers, ensure the cluster has the required roles on nodes. For dedicated nodes, assign `data_content` to the content group and `data_hot` to the hot group.

Do not combine the general `data` role with specialized tier roles on the same node if your goal is pinning the node to a specific tier. The `data` role encompasses specialized tiers and can cause the node to receive shards from more tiers than intended.

### 2.4. Ingest, ML, and Coordinating-Only

Dedicated ingest node:

```yaml
node.name: ingest-01
node.roles: [ ingest ]
```

Dedicated ML node:

```yaml
node.name: ml-01
node.roles: [ ml ]
```

Coordinating-only node:

```yaml
node.name: coord-01
node.roles: [ ]
```

Cross-cluster search/replication may require `remote_cluster_client`. When explicitly declaring roles, add any needed roles to the list rather than assuming they remain enabled by default.

## 3. Capacity Planning Before Adding Nodes

Adding a node does not guarantee shards will move to the new node. Elasticsearch must honor allocation constraints and evaluate remaining resources.

Before scaling, measure:

- Disk usage and data growth rate per tier.
- Heap, memory pressure, CPU, and load average.
- Indexing throughput and search latency p95/p99.
- Shard counts and shard sizes per node.
- Recovery bandwidth and network throughput.
- Replica counts, allocation awareness, and allocation filters.
- Remaining capacity if a node or an availability zone is lost.

### 3.1. Choosing Nodes by Bottleneck

| Symptom | Node/capacity to consider | What to inspect |
|---|---|---|
| Hot tier disk growing fast | Add `data_hot` or tune retention/rollover | Disk watermarks, shard size, ingest rate |
| High search/aggregation CPU | Add data nodes in matching tier or coordinating capacity | CPU, heap, query concurrency, shard fan-out |
| Ingest pipeline backlog | Add `ingest` nodes | Ingest processor time/failures, network, bulk size |
| Slow master publish/churn | Inspect dedicated master nodes | Heap, CPU, cluster state size, network |
| ML jobs competing with search CPU | Add `ml` nodes | Model memory, job allocation, native memory |
| Transform backlog | Add `transform` capacity | Task concurrency, checkpoint time, search/index load |
| Client coordination overloaded | Consider coordinating-only nodes | Search reduce, response size, bulk coordination |

### 3.2. Shard Allocation and Headroom

Elasticsearch never places primary and replica of the same shard on one node. A shard copy (primary or replica) is allocated only if the new node satisfies tier, awareness, allocation filter, disk watermark, and other constraints. If a cluster has only one node or no other eligible node, replicas may stay unassigned.

Do not check only total free disk. Inspect space on each node and tier, because shard relocation can be blocked by disk watermarks or awareness. You need enough capacity to drain shards off a node scheduled for maintenance without pushing target nodes past the high watermark.

### 3.3. Availability Zone and Rack Awareness

Place master-eligible nodes and data nodes across independent failure domains when infrastructure allows. Use node attributes and shard allocation awareness to spread shard copies by zone/rack.

Example node attribute:

```yaml
node.attr.zone: az-a
```

Cluster-level awareness:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

If a zone is lost, forced awareness can keep replicas unassigned rather than placing both primary and replica in the surviving zone. This can make the cluster yellow, but preserves failure-domain distribution goals. Evaluate the trade-off between availability and data-copy isolation before using forced awareness.

## 4. Preflight Before Adding a Node

For self-managed clusters, before starting a new node:

1. Identify the bottleneck and required roles.
2. Verify Elasticsearch version and plugin compatibility with the current cluster.
3. Choose a unique `node.name`; verify the exact `cluster.name`.
4. Prepare a dedicated, empty data path with proper permissions.
5. Check DNS/IP and transport connectivity between the new node and master-eligible nodes.
6. Check firewalls for the transport port, typically `9300`; HTTP API typically uses `9200`.
7. Prepare certificates/CA or an enrollment token if security auto-configuration is enabled.
8. Confirm `cluster.initial_master_nodes` is absent on a node joining an existing cluster.
9. Verify the role list includes all roles needed for cluster features.
10. Record `_cat/nodes`, `_cluster/health`, `_cat/shards`, and voting configuration before making changes.

If the cluster is managed by ECK, Elastic Cloud Hosted, or ECE, change node counts/instance types/tiers via the operator or deployment configuration. Do not run manual enrollment outside orchestration mechanisms, because controllers may overwrite or fail to manage the added node.

## 5. Adding a Node to an Existing Cluster with an Enrollment Token

This is the convenient method for self-managed clusters with security auto-configuration enabled.

### 5.1. Check the Current Cluster

From a running node, inspect the cluster:

```http
GET /
GET _cat/nodes?v
GET _cluster/health
```

Record `cluster_name`, node names, and cluster UUID. The new node must join the exact cluster UUID; independently formed clusters cannot be merged by changing `cluster.name`.

### 5.2. Create an Enrollment Token

On a node already in the cluster, generate a token for the new node:

```bash
bin/elasticsearch-create-enrollment-token -s node
```

On Windows, the tool lives in the `bin` directory of the installation; use the platform's corresponding executable.

Enrollment tokens are short-lived (default 30 minutes). Generate a separate token for each node and protect tokens as secrets. Do not paste tokens into tickets, shared shell history, or logs.

### 5.3. Start the New Node

Set the cluster name and desired roles in `elasticsearch.yml` before starting. Example of a hot data node:

```yaml
cluster.name: prod-search
node.name: data-hot-04
node.roles: [ data_hot ]
```

Start Elasticsearch with the enrollment token:

```bash
bin/elasticsearch --enrollment-token <enrollment-token>
```

The enrollment process configures the information needed for the node to connect securely to the cluster. If installed via RPM/DEB, the `elasticsearch-reconfigure-node` tool can assist with enrollment configuration.

Do not configure `cluster.initial_master_nodes` on this node. That setting is only for bootstrapping a brand-new cluster, not for joining an already formed cluster.

### 5.4. Verify the Node Joined

From the existing cluster:

```http
GET _cat/nodes?v
GET _cat/nodes?h=name,ip,roles,master
GET _cluster/health
GET _cat/recovery?v&active_only=true
```

Verify:

- The new node appears with the correct name/IP.
- Roles match the target.
- The cluster UUID has not changed.
- The node did not form an independent cluster.
- Shards are allocated according to expected tiers/awareness.
- Recovery completes and the cluster returns to the expected state.

## 6. Adding a Node Using Discovery Settings

In environments using self-managed certificates and transport security, discovery can be configured manually. Example:

```yaml
cluster.name: prod-search
node.name: data-warm-04
node.roles: [ data_warm ]

discovery.seed_hosts:
  - master-01.internal:9300
  - master-02.internal:9300
  - master-03.internal:9300
```

`discovery.seed_hosts` lists addresses of master-eligible nodes so the new node can find the cluster. It is not a list of all data nodes. DNS can resolve a single hostname to multiple addresses.

Ensure transport TLS trust and certificates match the cluster; do not disable certificate verification to "quick-fix" join errors. The node must use the same `cluster.name` and reach the transport endpoints of master-eligible nodes.

### 6.1. Do Not Accidentally Bootstrap a New Cluster

`cluster.initial_master_nodes` is used only during the initial bootstrap of a new cluster. Once the cluster has formed, remove this setting from configurations and never re-set it for joining or restarting nodes.

If a node accidentally bootstraps itself into an independent cluster, Elasticsearch cannot merge that cluster UUID into the existing cluster. Stop the node, verify it holds no unique data that must be kept, then follow the procedure to rebuild the node with a clean data path and proper discovery configuration. Do not delete the data path before verifying data provenance and value.

### 6.2. Discovery Configuration on Existing Nodes

After adding nodes to a self-managed cluster, update `discovery.seed_hosts` on nodes so they can locate master-eligible nodes on restart. Keep the list stable and use hostnames/IPs resolvable from every node.

Do not edit `cluster.initial_master_nodes` to "add" nodes. Updating the voting configuration is coordinated by Elasticsearch when a master-eligible node joins successfully.

## 7. Monitoring Shard Relocation After Scaling Out

When a new node joins, the master may allocate replicas and rebalance shards. This process uses disk I/O, network, CPU, and recovery threads; search/index latency may rise during relocation.

Useful APIs:

```http
GET _cluster/health
GET _cat/nodes?v
GET _cat/allocation?v
GET _cat/shards?v
GET _cat/recovery?v&active_only=true
```

If shards are not allocated, use Allocation Explain:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

The response explains why a shard cannot be allocated to a specific node, such as disk watermarks, tier mismatch, awareness, allocation filters, or shard limits.

Do not arbitrarily raise `node_concurrent_recoveries` to speed up scale-out. Defaults are usually appropriate; raising concurrency can cause recovery to contend with indexing/search without significantly shortening total duration. Monitor actual recovery and workload before making changes.

## 8. Safely Removing a Data Node

When removing a live data node, relocate all shards off the node before stopping the process. Stopping the node immediately can force primaries/replicas to recover over the network, increasing load and prolonging the time the cluster operates with reduced redundancy.

### 8.1. Inspect the Node to Remove

List nodes and shards:

```http
GET _cat/nodes?v
GET _cat/shards?v
GET _cluster/health
```

Identify the exact `node.name`, roles, shard count, and used space. If the node holds only `master`, `ingest`, `ml`, or coordinating-only roles and stores no data shards, you can skip draining shards; you must still handle quorum if the node has the `master` role.

### 8.2. Exclude the Node from Shard Allocation

If indexing can be paused briefly, flush first to make recovery easier:

```http
POST /_flush
```

Then set an allocation filter so Elasticsearch stops placing new shards on the target node and begins moving existing shards to other nodes:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": "data-hot-04"
  }
}
```

Replace `data-hot-04` with the actual node name. If an allocation exclusion already exists for another node, preserve existing values and append the node being removed; do not accidentally overwrite an active operational policy.

`cluster.routing.allocation.exclude._name` is a string-based filter. If multiple nodes must be removed, keep all excluded node names in the same comma-separated value, for example `data-hot-03,data-hot-04`.

Monitor relocation:

```http
GET _cat/shards?v
GET _cat/recovery?v&active_only=true
GET _cat/allocation?v
```

Stop the node only after zero shards remain allocated on that node and the cluster still has sufficient capacity. If shards fail to move, use `_cluster/allocation/explain` to find why; there may be insufficient disk, tier targets, replica targets, or awareness constraints.

### 8.3. Stop the Node and Clear the Allocation Filter

Once the node is empty of shards, stop Elasticsearch using the OS-appropriate service/process mechanism:

```bash
sudo systemctl stop elasticsearch
```

Verify cluster health and node count:

```http
GET _cat/nodes?v
GET _cluster/health
GET _cat/shards?v
```

After the node has left the cluster, clear the allocation exclusion so other nodes can receive shards in the future:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": null
  }
}
```

Set the value to `null` only if this filter served solely the completed decommission. If multiple nodes were previously excluded, restore the remaining active exclusion list instead of wiping a filter serving another plan.

Do not delete the removed node's data path until retention/backup procedures and server reuse decisions are approved. If the node will be repurposed with new roles, read the repurpose section before changing roles.

## 9. Master-Eligible Nodes and Voting Quorum

Master-eligible nodes participate in the voting configuration. A cluster decision requires a majority of votes—strictly more than half of the nodes in the voting configuration. Without quorum, the cluster cannot elect a new master or commit cluster state updates.

### 9.1. Inspecting the Voting Configuration

View the committed voting configuration:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination.last_committed_config

GET _cluster/state?filter_path=metadata.cluster_coordination.voting_config_exclusions

GET _cat/nodes?v
```

The voting configuration is not necessarily identical to all online master-eligible nodes. After a node joins or leaves, Elasticsearch needs time and a voting round to adjust the configuration. Wait for adjustment to finish before removing another master-eligible node.

By default, `cluster.auto_shrink_voting_configuration` is `true`; Elasticsearch automatically shrinks the voting configuration under eligible conditions when the cluster has at least three master-eligible nodes. If this setting is disabled, administrators must explicitly handle departed nodes using the voting exclusions API.

### 9.2. Principles for Removing Master Nodes

- Keep at least three master-eligible nodes for HA, with at least two not being `voting_only`.
- Never stop half or more of the voting configuration simultaneously.
- Remove master-eligible nodes one at a time if possible; wait for the voting configuration to stabilize between removals.
- Keep the master-eligible node count small and stable; scale data capacity primarily with master-ineligible nodes.
- If only two master-eligible nodes remain, both are needed to maintain cluster state progress. To remove one, you must use a voting exclusion first.

Removing one of two nodes leaves a cluster with only one master-eligible node, with zero master fault tolerance. Perform this only if it is an intentional topology change with a plan to restore master-eligible nodes.

### 9.3. When Is a Voting Configuration Exclusion Needed?

A voting exclusion is needed only when removing at least half of the master-eligible nodes within a short period. It is not needed for master-ineligible nodes or when removing fewer than half of the master-eligible nodes.

Example adding a node to the exclusion list:

```http
POST _cluster/voting_config_exclusions?node_names=master-03&timeout=1m
```

The API returns success only after Elasticsearch confirms the node has been removed from the voting configuration. If the API times out or errors, do not assume the node was removed; inspect the voting configuration and retry based on actual state.

A node on the exclusion list continues operating normally until stopped. If that node is currently the elected master, it abdicates to another master-eligible node still in the voting configuration when possible.

After the node stops and leaves the cluster, clear the exclusion:

```http
DELETE _cluster/voting_config_exclusions
```

The exclusion list persists in cluster state and has a size limit. Healthy clusters should not retain obsolete exclusions. If the exclusion was used only temporarily and the node is not being permanently removed, you can clear it with `wait_for_removal=false` after confirming the node still needs to participate in the voting configuration later.

Command to clear a temporary exclusion:

```http
DELETE _cluster/voting_config_exclusions?wait_for_removal=false
```

## 10. Rolling Restart for Per-Node Maintenance

A rolling restart stops and starts nodes one by one while remaining nodes keep serving the cluster. This is the standard method for OS updates, node configuration changes, or per-host hardware maintenance.

### 10.1. Preflight Before Each Node

- Cluster is not red; all pre-existing unassigned shards are understood.
- Voting quorum remains intact after stopping the planned node.
- Remaining data nodes have sufficient capacity and active replicas.
- Disk usage is below the low watermark; nodes above low may restart slowly.
- No abnormal shard relocation/recovery or heavy snapshot load is running.
- Node version, plugins, certificates, and post-maintenance config are verified.
- Monitoring and access are ready to verify the node returns.

Do not maintain multiple nodes simultaneously simply because they share a rack or role group. In particular, never stop half or more of the voting configuration at once.

### 10.2. Pause Replica Allocation

When restarting a data node, you can temporarily permit only primary shard allocation to prevent Elasticsearch from creating replacement replicas while the node is about to return:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

This setting affects only new allocations. It does not cancel allocating shards or block local primary shard recovery when the node restarts. Do not use `none` without a very specific reason; it blocks all new allocations.

Record the allocation value before changing it. If the cluster already had an override from another maintenance activity, coordinate with that change owner and restore the original value rather than blindly clearing the override.

If workload permits, pause non-essential indexing and flush:

```http
POST /_flush
```

### 10.3. Restart a Single Node

Stop exactly one node:

```bash
sudo systemctl stop elasticsearch.service
```

Perform maintenance, then start the node:

```bash
sudo systemctl start elasticsearch.service
```

Verify the node joined the cluster:

```http
GET _cat/nodes?v
GET _cluster/health
GET _cat/recovery?v&active_only=true
```

Do not move to the next node until the current node has joined the cluster and recovery has reached the expected state.

### 10.4. Re-Enable Allocation and Wait for Cluster Stability

After the node joins and local primary recovery completes, remove the allocation override to restore default behavior:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Wait for replica allocation to finish. Monitor:

```http
GET _cluster/health
GET _cat/recovery?v&active_only=true
GET _cat/shards?v
```

Proceed to maintain the next node only when the cluster is stable against SLOs and desired redundancy. If the cluster has replicas, typically wait for green before continuing. Once complete, verify the allocation setting was cleared and indexing/search workloads run normally.

### 10.5. Rolling Restart of Master Nodes

When restarting master-eligible nodes, prioritize maintaining quorum. With three master-eligible nodes, stop only one node at a time and wait for it to return and the voting configuration to stabilize before continuing.

Dedicated master nodes should be restarted in a separate sequence from data nodes. Never restart multiple master-eligible nodes simultaneously if doing so costs the cluster its vote majority.

## 11. Full-Cluster Restart

A full-cluster restart is used only when all nodes must stop, such as shared infrastructure maintenance or changes that cannot be rolled out. The cluster will not serve requests while all nodes are offline.

General sequence:

1. Schedule a change window and announce downtime.
2. Stop indexing and write workloads; run a flush.
3. Pause replica allocation via `cluster.routing.allocation.enable: primaries`.
4. Stop all nodes per plan.
5. Start dedicated master-eligible nodes first.
6. Wait for quorum, elected master, and cluster formation.
7. Start data nodes and remaining nodes.
8. Wait for local primary shard recovery; the cluster usually transitions from red to yellow.
9. Restore default allocation by clearing `cluster.routing.allocation.enable`.
10. Wait for replica recovery and green status before restoring full indexing/search traffic.

Inspect the cluster during startup:

```http
GET _cat/nodes?v
GET _cat/health?v
GET _cat/recovery?v
GET _cluster/health
```

Do not re-add `cluster.initial_master_nodes` during a full-cluster restart. An already bootstrapped cluster must continue using its existing cluster metadata and voting configuration. The bootstrap setting is strictly for creating a new cluster.

If the cluster has ML jobs/datafeeds, decide whether to pause them, use upgrade mode, or let them recover automatically depending on workload and subscription. Do not overlook these tasks if they consume large resources or have specific continuity needs.

## 12. Changing Roles and Repurposing Nodes

`node.roles` is a static setting; changing roles requires restarting the node. However, changing roles is not just editing YAML.

Data nodes store shard data on `path.data`. Master-eligible nodes store index metadata and cluster metadata. When a node starts with roles that no longer match the data residing on its data path, Elasticsearch may refuse to start to prevent data misinterpretation.

### 12.1. From Data Node to Non-Data Node

First, use an allocation filter to relocate all shards off the node. Only after the node holds zero shards should you edit roles and restart.

Example converting a data node to ingest-only:

```yaml
node.name: ingest-04
node.roles: [ ingest ]
```

If shard data remains on the data path, the node may fail to start with the new roles. For complex transitions, the safe approach is usually provisioning a new node with an empty data path and desired roles, then draining and removing the old node.

### 12.2. From Master Role to Non-Master Role

Master-eligible nodes hold index metadata and cluster-wide metadata on their data paths. When removing both `master` and `data`, the node may refuse to start if index metadata remains. Do not arbitrarily reuse old data paths.

If repurposing is necessary, follow official procedures and use `elasticsearch-node repurpose` only when you understand the exact data the tool will delete. The simpler alternative is adding a new node with required roles and an empty data path, then retiring the old node.

### 12.3. Replacing a Node with a New Node

Scenario for replacing a data node:

1. Add a new node with the same tier/roles and sufficient capacity.
2. Verify the new node joined the right cluster.
3. Wait for Elasticsearch to allocate/rebalance shards onto the new node.
4. Exclude the old node from allocation.
5. Wait for all shards to leave the old node.
6. Stop the old node and verify cluster health.
7. Clear the allocation exclusion once the old node has left the cluster.

Scenario for replacing a master node:

1. Add a new master-eligible node and wait for the voting configuration to update.
2. Check vote count and quorum after adding.
3. If removing the old node requires a voting exclusion, apply it and wait for API confirmation.
4. Stop the old node.
5. Check voting configuration, cluster state, and master election.
6. Clear the voting exclusion once the old node has left the cluster.

Do not copy `path.data` directly from an old node to a new node to "replace" a node. The cluster manages node identities, shard allocation, and metadata; let Elasticsearch recover/relocate shards through supported mechanisms.

## 13. Maintenance Planning by Change Window

A solid maintenance plan defines entry conditions, execution order, stop criteria, and exit criteria. Do not list only restart commands; define which node losses the cluster can tolerate, which shards must move, and who signs off on system recovery.

### 13.1. Before the Change Window

- Lock in the objective: add node, remove node, change role, restart, or swap hardware.
- Identify exact node names, persistent node IDs, roles, tiers, zones, and hosted shards.
- Record baseline: cluster health, node count, master, voting config, shard count, disk, heap, and recovery.
- Verify replica coverage, allocation awareness, and fault tolerance during maintenance.
- Verify recent snapshots/backups and restore capability against RPO/RTO.
- Verify repositories, network, certificates, plugins, and versions.
- Check disk watermarks, shard relocation, pending tasks, and running jobs.
- Prepare rollback commands, on-call staff, and abort criteria.

### 13.2. During the Change Window

1. Make only one observable topology change at a time.
2. When removing a data node, drain shards via allocation filter before stopping.
3. When restarting a data node, pause replica allocation per the rolling restart runbook.
4. When replacing a master-eligible node, ensure quorum and voting configuration before stopping.
5. Perform hardware/config changes and start the node.
6. Verify the node joined the right cluster, with the right roles and zone.
7. Restore modified allocation settings.
8. Wait for shard recovery and health to stabilize before the next step.

### 13.3. After the Change Window

- Confirm node count, node roles, elected master, and voting configuration.
- Confirm no shards remain unassigned beyond accepted exceptions.
- Confirm allocation filters, `cluster.routing.allocation.enable`, and voting exclusions have been properly cleaned up.
- Verify indexing/search throughput, latency, and error rates.
- Check disk usage, heap, CPU, network, and recovery activity.
- Update inventory/topology/runbooks to reflect added or removed nodes.
- Document incidents, recovery duration, and capacity adjustments if needed.

## 14. Cluster Observation and Diagnostic APIs

The following APIs are helpful during scaling and maintenance.

| Objective | API |
|---|---|
| Node list and roles | `GET _cat/nodes?v` |
| Cluster health | `GET _cluster/health` |
| Current master | `GET _cat/master?v` |
| Shards by node/index | `GET _cat/shards?v` |
| Disk and shard allocation | `GET _cat/allocation?v` |
| Active recoveries | `GET _cat/recovery?v&active_only=true` |
| Allocation explain | `POST _cluster/allocation/explain` |
| Node stats | `GET _nodes/stats` |
| Pending cluster tasks | `GET _cluster/pending_tasks` |
| Voting configuration | `GET _cluster/state?filter_path=metadata.cluster_coordination.last_committed_config` |
| Voting exclusions | `GET _cluster/state?filter_path=metadata.cluster_coordination.voting_config_exclusions` |

### 14.1. Checking Nodes and Master

```http
GET _cat/nodes?v
GET _cat/master?v
GET _cluster/health?pretty
```

Cross-check node names, IPs, roles, heap, RAM, and CPU. If a new node is present but cluster state is unstable, inspect the elected master and discovery logs on that node.

### 14.2. Checking Disk and Shard Distribution

```http
GET _cat/allocation?v
GET _cat/shards?v
GET _cluster/stats
```

Do not look solely at shard count. Compare disk bytes, shard sizes, tiers, primary/replica placement, and node load. Equal shard counts do not mean equal load if shards vary in size or indexing volume.

### 14.3. Allocation Explain

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

Allocation Explain returns why a shard cannot be allocated or chosen for a node. Use this API before modifying allocation settings; do not remove awareness/filters just to force a shard to move without understanding that constraint's purpose.

### 14.4. Pending Tasks and Node Stats

```http
GET _cluster/pending_tasks
GET _nodes/stats/jvm,os,process,fs,thread_pool,transport,indices
```

Sustained growth in pending tasks can indicate an overloaded elected master or slow cluster state updates. Node stats help pinpoint bottlenecks in CPU, heap, filesystem, transport, and thread pools.

## 15. Common Issues When Adding, Removing, and Maintaining Nodes

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Node cannot find master | Wrong seed hosts, DNS, transport firewall, or TLS | Check `discovery.seed_hosts`, port 9300, certificates, and discovery logs |
| Join rejected due to cluster name | Mismatched `cluster.name` | Read node configuration and current cluster |
| Node accidentally forms separate cluster | Misused `cluster.initial_master_nodes` or `discovery.type: single-node` | Compare cluster UUIDs; stop node and follow safe rebuild procedure |
| Node joins but receives no shards | Role/tier mismatch, allocation filter, or disk watermark | Check `node.roles`, `_cat/allocation`, and Allocation Explain |
| Shards do not leave node being removed | Insufficient capacity, awareness, or replica target | Read Allocation Explain; add capacity or resolve constraint first |
| Cluster loses master during maintenance | Stopped too many master-eligible nodes | Restore enough nodes for quorum; halt further changes |
| Voting exclusion API times out | Cluster cannot commit voting config or node misidentified | Check committed voting config and master status |
| Node fails to start after role change | Data path still holds shard/index metadata incompatible with new roles | Use a new node with an empty data path or official repurpose procedure |
| Cluster yellow after rolling restart | Replica allocation still paused or recovery unfinished | Clear allocation override once node joins and monitor recovery |
| Cluster red after restart | Primary shard not allocated or primary-holding node has not returned | Check recovery, Allocation Explain, and logs |
| Target node disk exceeds watermark | Shard relocation crowded onto node lacking space | Add capacity, reduce data/retention, or adjust drain plan |
| Search latency spikes during scale-out | Recovery/rebalance competing for CPU, disk, and network | Slow down rate of change, monitor recovery and workload |

### 15.1. Distinguishing Node Failure from Planned Removal

When a node crashes unexpectedly, the master detects the departure and handles shards per replica/recovery policy. During planned removal, administrators proactively drain shards before stopping the process to reduce risk and recovery load.

Do not use the same runbook for both scenarios. For a completely lost node, you cannot wait to drain shards from it; inspect remaining primaries/replicas and Allocation Explain to recover.

### 15.2. If the Cluster Loses Quorum

Without a majority of votes, remaining nodes cannot independently commit cluster state. Restore enough master-eligible nodes from the voting configuration or follow official cluster recovery procedures. Do not create a new cluster using the same data path to "get back" data, and do not re-bootstrap using `cluster.initial_master_nodes` on an already formed cluster.

## 16. Safe Operational Principles

- Keep master-eligible nodes small in number, fixed, and distributed across failure domains.
- Scale data capacity with master-ineligible nodes unless there is a reason to change quorum.
- Declare `node.roles` explicitly; check required roles when using an explicit role list.
- Never re-bootstrap an already formed cluster.
- Never copy one node's data path to another node.
- Drain shards before removing a live data node.
- Preserve quorum when restarting or removing master-eligible nodes.
- Use voting exclusions when removing at least half of master-eligible nodes in a short span.
- Wait for recovery and voting configuration to stabilize before moving to the next node.
- Remove temporary persistent cluster settings after maintenance.
- Do not raise recovery concurrency or broadly disable allocation just to shorten a change window.
- Rely on snapshots/restores and tested runbooks; never treat replicas as backups.
- With ECK/ECE/ECH, modify topology via the respective orchestration tooling.

## 17. Self-Check Questions

**Question 1.** What is an Elasticsearch node?  
*Answer:* An Elasticsearch process participating in a cluster and performing one or more roles.

**Question 2.** What does `node.roles` do?  
*Answer:* Explicitly specifies the roles a node can perform; if declared, unlisted roles are not assigned.

**Question 3.** Which minimum data roles does a cluster need?  
*Answer:* It needs `master` and `data_content` together with `data_hot`, or the general `data` role.

**Question 4.** How is a coordinating-only node configured?  
*Answer:* Set `node.roles: []`; every node inherently has coordinating capability.

**Question 5.** How many master-eligible nodes does an HA cluster need at minimum?  
*Answer:* At least three, with at least two not being `voting_only`.

**Question 6.** Why should master-eligible nodes not be increased every time data capacity increases?  
*Answer:* Master nodes participate in quorum and cluster state publication; unnecessary masters make topology and quorum more complex.

**Question 7.** What is `discovery.seed_hosts` used for?  
*Answer:* Provides addresses of master-eligible nodes so a node can discover the cluster.

**Question 8.** Is `cluster.initial_master_nodes` used for a node joining an existing cluster?  
*Answer:* No. This setting is only for bootstrapping a new cluster and must be removed after the cluster forms.

**Question 9.** Why can two independently bootstrapped clusters not be merged by changing `cluster.name`?  
*Answer:* Clusters have distinct cluster UUIDs and metadata; Elasticsearch does not support merging formed clusters.

**Question 10.** Why is an allocation exclude needed before removing a live data node?  
*Answer:* So Elasticsearch moves shards to other nodes before the process stops, reducing data-loss risk and unnecessary recovery.

**Question 11.** When is a voting configuration exclusion needed?  
*Answer:* When removing at least half of the master-eligible nodes within a short period.

**Question 12.** Why must you wait for the voting configuration to update after removing a master node?  
*Answer:* Elasticsearch must complete voting to maintain quorum and the ability to commit cluster state for subsequent steps.

**Question 13.** What does `cluster.routing.allocation.enable: primaries` do during a rolling restart?  
*Answer:* Temporarily prevents new replica allocations while still permitting primary allocations and local primary recovery.

**Question 14.** When can you proceed to restart the next node?  
*Answer:* Once the previous node has rejoined, shard recovery reached the expected state, allocation is re-enabled, and the cluster is stable.

**Question 15.** Why does changing a data node's role require preparing the data path?  
*Answer:* Shard/index metadata remaining on the data path can cause the node to refuse startup when new roles are incompatible.

**Question 16.** Should `path.data` be copied from an old node to a new node to replace it?  
*Answer:* No. Let Elasticsearch manage shard relocation/recovery and node identity via cluster mechanisms.

**Question 17.** When a cluster loses quorum, can remaining nodes bootstrap a new cluster to resume writes?  
*Answer:* No. Restore enough voting nodes or follow official cluster recovery procedures.

## 18. Official References

1. [Add and remove Elasticsearch nodes — enrollment, shard evacuation, and voting considerations](https://www.elastic.co/docs/deploy-manage/maintenance/add-and-remove-elasticsearch-nodes).
2. [Node roles — master, data tiers, ingest, ML, transform, and coordinating-only](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
3. [Discovery and cluster formation settings — seed hosts and initial master nodes](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings).
4. [Voting configurations — quorum, HA, and voting exclusions](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting).
5. [Voting configuration exclusions API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-post-voting-config-exclusions).
6. [Rolling restart procedures — replica allocation, restart order, and recovery](https://www.elastic.co/docs/deploy-manage/maintenance/start-stop-services/full-cluster-restart-rolling-restart-procedures).
7. [Cluster-level shard allocation and routing settings — allocation, recovery, and rebalancing](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings).
8. [Important self-managed settings — cluster bootstrap and production configuration](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration).
9. [Install a self-managed Elastic Stack — enroll additional nodes](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/tutorial-self-managed-install).

Cross-check documentation for your Elasticsearch version and deployment type. Self-managed configurations must not be applied verbatim to ECK, ECE, or Elastic Cloud Hosted.

## 19. Operational Conclusion

Adding nodes is a capacity expansion operation; removing nodes and performing maintenance alter failure domains, shard placement, and sometimes voting quorum. Always verify roles, inspect capacity, watch recovery, and wait for cluster stability before moving to the next step.
