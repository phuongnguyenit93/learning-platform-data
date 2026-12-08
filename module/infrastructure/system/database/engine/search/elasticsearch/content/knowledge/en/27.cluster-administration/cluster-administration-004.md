# Shard Allocation, Relocation, and Rebalancing in Elasticsearch

When a node leaves the cluster, a new node is added, or disk usage across nodes becomes unbalanced, Elasticsearch must decide which shard goes where. The process of choosing a node for a shard is called **allocation**; moving an active shard to another node is called **relocation**; redistributing shards across nodes to better balance the cluster is called **rebalancing**.

These three activities directly affect availability, capacity, recovery speed, and search performance. Elasticsearch performs most of this automatically, but operators need to understand allocation deciders, node attributes, tier preferences, disk watermarks, and diagnostic APIs to explain why a shard is placed on or rejected from a node.

This lesson belongs to the **Cluster Administration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with practical shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The content focuses on how Elasticsearch allocates shards, when relocation/rebalance happens, how to investigate unassigned shards, and how to make controlled changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of primary shards and replica shards in allocation.
2. Distinguish allocation, relocation, rebalance, and recovery.
3. Read shard states and cluster health.
4. Explain common allocation deciders.
5. Use the Allocation Explain API to find why a shard is unassigned or not moving.
6. Configure allocation filters, awareness, and tier preferences.
7. Use the Cluster Reroute API with `dry_run` and `explain`.
8. Understand settings that control allocation, rebalance, and recovery concurrency.
9. Handle a node leaving the cluster, delayed allocation, and disk watermarks.
10. Build a safe operational procedure with pre- and post-change verification.

## 2. What Is Shard Allocation?

Elasticsearch divides an index into primary shards. Each primary shard can have one or more replica shards. A shard is the unit of data and processing that the cluster distributes across data nodes.

**Allocation** is the decision of which node to place a shard copy on. This happens when:

- A new index is created.
- The replica count changes.
- A new node joins the cluster.
- A node leaves the cluster or loses connectivity.
- Allocation settings or node attributes change.
- A shard needs to recover after a failure.
- ILM or tier preference changes the desired storage location.

Elasticsearch uses cluster state and allocation deciders to evaluate whether a node is eligible. A node with sufficient disk space can still be rejected if it violates awareness, allocation filters, tier preferences, or the rule against placing two copies of the same shard on one node.

### 2.1. Primary and Replica

- **Primary shard** receives write operations first and coordinates replication.
- **Replica shard** is a copy providing fault tolerance and capable of serving searches.
- A single shard copy is placed on only one node.
- Primary and replica of the same shard are not placed on the same node.

Example of an index with 3 primaries and 1 replica:

| Component | Count |
|---|---:|
| Primary shards | 3 |
| Replicas per primary | 1 |
| Total shard copies | 6 |

The cluster needs enough eligible nodes to distribute copies under allocation constraints. If there is only one data node, primaries can be allocated, but replicas cannot be placed on the same node; cluster health will typically be yellow.

### 2.2. Cluster Health and Allocation

| Health | Shard-related meaning |
|---|---|
| Green | All primary and replica shards are allocated |
| Yellow | All primaries are allocated, at least one replica is not allocated |
| Red | At least one primary shard is not allocated |

Yellow does not necessarily mean primary data is lost, but redundancy is reduced. Red means part of the data/index is not ready to serve fully.

Quick check:

~~~http
GET /_cluster/health
GET /_cat/health?v
GET /_cat/shards?v
~~~

## 3. Allocation, Relocation, Rebalance, and Recovery

Related concepts that are not synonymous:

| Activity | Meaning | Example |
|---|---|---|
| Allocation | Choosing a node for a shard that has no node | Creating a new index |
| Relocation | Moving an active shard from one node to another | Moving shards off a node scheduled for maintenance |
| Rebalancing | Relocation aimed at distributing shards more evenly | A new node joins the cluster |
| Recovery | Restoring a shard copy by fetching data from an eligible source | Rebuilding a replica from its primary |

Relocation typically involves data recovery on the target node. During the transfer, the shard may show `RELOCATING` on the source node and `INITIALIZING` on the target node. Once finished, the shard becomes active on the target node.

### 3.1. Shard State Lifecycle

Common states:

- `UNASSIGNED`: the shard is not placed on any node.
- `INITIALIZING`: the shard is initializing or recovering.
- `STARTED`: the shard is active.
- `RELOCATING`: the shard is being moved to another node.

Overview diagram:

~~~mermaid
stateDiagram-v2
    [*] --> UNASSIGNED
    UNASSIGNED --> INITIALIZING: Allocation / recovery
    INITIALIZING --> STARTED: Recovery complete
    STARTED --> RELOCATING: Move / rebalance / node change
    RELOCATING --> STARTED: Target copy becomes active
    STARTED --> UNASSIGNED: Node loss / shard failure
    RELOCATING --> UNASSIGNED: Relocation cancelled or failed
~~~

The diagram illustrates the common flow; a shard may go through other state transitions depending on failure causes and recovery types.

### 3.2. What Is the Recovery Source?

A replica is typically rebuilt by recovering from the primary. When a primary is lost, Elasticsearch can promote an active replica to become the new primary. For scenarios requiring recovery from a snapshot or old shard data, the procedure differs.

Do not confuse shard recovery with snapshot restore: recovery is an internal mechanism to produce an active shard copy; restore is an operation to recover an index from a snapshot repository.

## 4. How Does Elasticsearch Decide the Target Node?

Elasticsearch does not simply pick the node with the most free space. Allocation deciders evaluate conditions and answer whether allocation is permitted, denied, or needs to wait.

Common condition groups:

- **Disk threshold**: whether the node exceeds storage thresholds.
- **Filter**: whether the node satisfies `include`, `require`, or `exclude`.
- **Data tier**: whether the node belongs to the tier the index prefers.
- **Awareness**: whether the shard copy would violate zone/rack distribution.
- **Same shard**: whether the node already holds another copy of the same shard.
- **Enablement**: whether allocation/rebalance is disabled or restricted.
- **Throttling**: whether the node/cluster has reached concurrent recovery limits.
- **Shard limits**: whether the node or cluster has hit shard limits.

A shard is placed on a node only when all mandatory conditions allow it. Changing one setting does not guarantee a shard will move if another decider still rejects it.

## 5. Allocation Explain API

When a shard is unassigned or fails to move to the desired node, use Allocation Explain before changing settings.

### 5.1. Explaining an Unassigned Shard

~~~http
GET /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

The request specifies the index, shard number, and whether it is primary or replica. The response typically shows:

- `current_state`: current state.
- `unassigned_info`: reason the shard became unassigned.
- `can_allocate`: overall decision.
- `allocate_explanation`: description of the decision.
- `node_allocation_decisions`: per-node decisions.
- `deciders`: conditions allowing or rejecting.

Some field names and structures may vary by Elasticsearch version. Read the actual response from your cluster.

### 5.2. Explaining an Active Shard

You can call the API with index, shard, and primary to see allocation decisions for an already allocated shard. This helps when you want to know why Elasticsearch did not pick a specific node or why a shard has not rebalanced.

~~~http
GET /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": true,
  "current_node": "es-data-01"
}
~~~

Not all responses contain the exact same fields; for an active shard, the explanation focuses on allocation/rebalance decisions and candidate nodes.

### 5.3. Reading Deciders

An abbreviated response might show a node rejected by `disk_threshold` or `filter`. Read each decider:

- `YES`: this condition allows it.
- `NO`: this condition rejects it.
- `THROTTLE`: this condition currently requires waiting.

A node with many `YES` decisions but just one mandatory `NO` is still not an eligible node. A `THROTTLE` usually means the operation can proceed once resources/concurrency permit.

## 6. Allocation Filters by Node Attributes

Nodes can declare attributes describing zone, rack, storage class, or workload group.

Example node configuration:

~~~yaml
node.attr.zone: zone-a
node.attr.storage_class: fast
~~~

Another node:

~~~yaml
node.attr.zone: zone-b
node.attr.storage_class: capacity
~~~

An index can use filters to restrict nodes:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.require.storage_class": "fast"
}
~~~

Filter groups:

| Setting | Meaning |
|---|---|
| `index.routing.allocation.require.<attr>` | Only nodes with matching attribute can be selected |
| `index.routing.allocation.include.<attr>` | Nodes with matching value may be selected |
| `index.routing.allocation.exclude.<attr>` | Exclude nodes with matching value |

Example excluding a specific node:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.exclude._name": "es-data-03"
}
~~~

After applying a filter, shards may relocate to satisfy the new condition. If the filter leaves no eligible nodes, shards can become unassigned. Always run Allocation Explain after changes.

### 6.1. Clearing Filters

You can set filter values to `null` to clear the corresponding condition:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.require.storage_class": null,
  "index.routing.allocation.exclude._name": null
}
~~~

Only remove filters managed by your own process. Another filter may be serving a topology or compliance constraint.

## 7. Allocation Awareness and Forced Awareness

Awareness helps Elasticsearch spread shard copies across failure domains such as availability zones or racks. The goal is to prevent primary and replica from depending on the same infrastructure zone.

### 7.1. Enabling Zone Awareness

Node declaration:

~~~yaml
node.attr.zone: zone-a
~~~

Node in another zone:

~~~yaml
node.attr.zone: zone-b
~~~

Cluster setting:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Elasticsearch uses the `zone` value to distribute shard copies. When enough zones and nodes exist, primaries/replicas are placed apart according to awareness.

### 7.2. Forced Awareness

Forced awareness declares the expected topology values:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
~~~

If one zone is lost, forced awareness can leave replicas unassigned rather than placing extra shard copies in the surviving zone. This preserves zone fault-tolerance goals, but leaves the cluster yellow until the zone returns or configuration changes.

Choose between continuing to serve with multiple copies in one zone and enforcing that copies never share a failure domain. This is an availability and resilience decision, not merely balance optimization.

## 8. Data Tiers and Tier Preferences in Allocation

Elasticsearch has standard data tiers such as hot, warm, cold, frozen, and content. Nodes join tiers through corresponding roles, such as `data_hot`, `data_warm`, or `data_content`.

Index setting:

**index.routing.allocation.include._tier_preference**

Example:

~~~http
PUT /logs-000123/_settings
{
  "index.routing.allocation.include._tier_preference": "data_warm,data_hot"
}
~~~

Shards prefer the warm tier and can fall back to hot per the list. However, tier preference does not override disk thresholds, awareness, or other allocation filters.

For ILM-managed indices, ILM can automatically update tier preference per phase. Avoid manually editing this setting if a lifecycle policy is the primary controller.

## 9. Manual Relocation with Cluster Reroute API

The Cluster Reroute API allows requesting shard moves or allocation adjustments. This is an operational tool with direct impact; test with `dry_run` and `explain` before applying.

### 9.1. Previewing a Move

Suppose you want to move shard 0 of index `orders` from node `es-data-01` to node `es-data-02`:

~~~http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "move": {
        "index": "orders",
        "shard": 0,
        "from_node": "es-data-01",
        "to_node": "es-data-02"
      }
    }
  ]
}
~~~

`dry_run=true` asks Elasticsearch to simulate the change and return an explanation without applying the routing change. Read the response to confirm the target node is accepted.

### 9.2. Executing Relocation

After checking the dry run and confirming the target node is valid, send the same command without `dry_run=true`:

~~~http
POST /_cluster/reroute?explain=true
{
  "commands": [
    {
      "move": {
        "index": "orders",
        "shard": 0,
        "from_node": "es-data-01",
        "to_node": "es-data-02"
      }
    }
  ]
}
~~~

Elasticsearch begins relocation if the command is valid and allocation deciders allow it. Command acceptance does not mean relocation is finished; monitor shard state and recovery until the shard is `STARTED` on the target node.

### 9.3. Cancelling Replica Relocation

If a replica shard is relocating and needs to be cancelled, you can use the `cancel` command for the shard on the source node. For example, set `allow_primary=false` to ensure the command does not cancel a primary:

~~~http
POST /_cluster/reroute
{
  "commands": [
    {
      "cancel": {
        "index": "orders",
        "shard": 0,
        "node": "es-data-01",
        "allow_primary": false
      }
    }
  ]
}
~~~

Confirm the shard is relocating and the specified node is accurate. Do not cancel recovery simply because `INITIALIZING` appears briefly.

### 9.4. Manual Reroute Does Not Replace Allocation Policy

Manual reroute is useful for intentional operations, but if allocation filters or tier preferences still require the old location, the shard may be moved back or the command may be rejected. Fix the root cause in policy/settings before making long-term moves.

## 10. Allocate Replica and Special Recovery Commands

The Cluster Reroute API provides commands for unassigned shard situations. Use them only when you understand the source data and risks.

### 10.1. Allocate Replica

If a replica is unassigned and you need to specify a target node:

~~~http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders",
        "shard": 0,
        "node": "es-data-02"
      }
    }
  ]
}
~~~

The command succeeds only if the node satisfies allocation deciders and can build the replica from a valid primary. In day-to-day operations, letting Elasticsearch allocate automatically is usually safer and simpler.

### 10.2. Stale Primary and Empty Primary

The `allocate_stale_primary` and `allocate_empty_primary` commands can cause data loss if the wrong source is chosen or an empty primary is accepted. They generally appear only in special incident recovery workflows when no eligible primary/replica remains.

Do not use these commands as a quick fix for a red status. First check snapshots, remaining shard copies, node data paths, and recovery options. The `accept_data_loss` parameter is an acknowledgment of data loss risk, not a technical safety check.

## 11. Automatic Rebalancing

Once allocations are valid, Elasticsearch can rebalance shards to distribute load across nodes. Rebalancing is not based solely on shard count; the balancing algorithm considers multiple factors such as indices, shard counts, nodes, and allocation constraints.

Situations that commonly trigger rebalancing:

- Adding a new data node.
- Removing or stopping a node.
- Changing replica count.
- Changing allocation filters/tier preferences.
- Post-recovery shard allocation creating an imbalanced distribution.

### 11.1. Rebalance Does Not Necessarily Equalize Shard Counts Exactly

Shards have different sizes and indices have different replica counts. Two nodes each holding 10 shards can have very different disk usage and load. Elasticsearch optimizes based on its algorithm and active settings, rather than guaranteeing every node has the exact same shard count or byte size.

If a workload has abnormally hot shards, check indexing/search load, shard sizes, and query distribution. Counting shards alone is not enough to conclude a cluster is balanced.

### 11.2. New Node Joining

When a node is added, Elasticsearch may move shards to the new node to improve distribution. This requires network and disk I/O, so it can take time depending on shard size and recovery throughput.

Do not manually move all shards immediately after adding a node. Check automatic allocation/rebalance first and intervene only for specific operational reasons.

## 12. Settings Controlling Allocation and Rebalance

Common cluster settings:

| Setting | Role |
|---|---|
| `cluster.routing.allocation.enable` | Enable/disable allocation by shard type |
| `cluster.routing.rebalance.enable` | Enable/disable rebalance |
| `cluster.routing.allocation.allow_rebalance` | Condition for when the cluster is allowed to rebalance |
| `cluster.routing.allocation.cluster_concurrent_rebalance` | Limit on cluster-wide concurrent rebalances |
| `cluster.routing.allocation.node_concurrent_incoming_recoveries` | Limit on incoming recoveries per node |
| `cluster.routing.allocation.node_concurrent_outgoing_recoveries` | Limit on outgoing recoveries per node |
| `cluster.routing.allocation.node_concurrent_recoveries` | Limit on concurrent recoveries on a node per corresponding setting |
| `cluster.routing.allocation.disk.threshold_enabled` | Enable/disable the disk allocation decider |

Setting names, defaults, and scope can vary by version. Check cluster settings and documentation for your running version before adjusting.

### 12.1. Allocation Enable

Common values for `cluster.routing.allocation.enable`:

- `all`: allow allocation for all shards.
- `primaries`: allow only primary allocation.
- `new_primaries`: allow only newly created primary shards.
- `none`: disable allocation.

Example:

~~~http
PUT /_cluster/settings
{
  "transient": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
~~~

This setting has major impact. Do not leave `none` or `primaries` set beyond a maintenance window, as replicas may fail to recover and the cluster loses self-balancing capability.

### 12.2. Rebalance Enable

~~~http
PUT /_cluster/settings
{
  "transient": {
    "cluster.routing.rebalance.enable": "all"
  }
}
~~~

Allowed values restrict rebalancing to all shards, primaries, or replicas, or disable rebalancing. Change only with a clear objective; allocation and recovery may still be governed by other settings.

### 12.3. Allow Rebalance

`cluster.routing.allocation.allow_rebalance` specifies when the cluster is eligible to begin rebalancing, such as always allowing or waiting for primaries/all shards to be active. This setting helps prevent rebalancing while the cluster is still recovering.

### 12.4. Recovery Concurrency

Increasing concurrent recoveries can shorten transfer times for some workloads, but also increases pressure on disk, network, and CPU. Lowering concurrency can slow relocation while preserving resources for ingest/search.

Measure recovery throughput, search latency, and node resources before changing. Do not raise all limits at once.

## 13. Disk Thresholds and Watermarks

The disk threshold decider prevents allocation to nodes that are nearly full or have exceeded storage thresholds. Elasticsearch has watermark levels such as low, high, and flood stage; each level affects allocation and index writes differently.

Overview:

- Low watermark: restricts placing new shards onto nodes with high disk usage.
- High watermark: can trigger shard relocation off the node.
- Flood-stage watermark: can apply a read-only block to indices with shards on nodes exceeding the threshold to protect the node from running out of disk.

Default values and calculations depend on version/configuration, including percentage of space or byte thresholds. Do not assume specific numbers without reading cluster settings.

Check:

~~~http
GET /_cat/allocation?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

If a node exceeds a watermark:

1. Identify indices/shards consuming space.
2. Check whether nodes in the same tier have sufficient headroom.
3. Check allocation explain and the disk decider.
4. Expand storage/nodes or adjust retention.
5. Remove read-only blocks only after disk usage returns to safe levels and the root cause is resolved.

Do not lower watermarks to mask out-of-space conditions. If disk is full, relocation may require additional temporary space and network bandwidth.

## 14. Delayed Allocation When a Node Leaves the Cluster

When a node leaves the cluster, replica shards on that node may become unassigned. Elasticsearch can delay rebuilding replicas for a period of time to give the node a chance to return.

This avoids large unnecessary recoveries if the node only suffered a brief disconnect. If the node returns within the delay window, its shards can be reused instead of recopied from the primary.

Index setting:

~~~http
PUT /logs-000123/_settings
{
  "index.unassigned.node_left.delayed_timeout": "5m"
}
~~~

This setting applies when shards become unassigned due to a node leaving the cluster. Too long a wait prolongs the time replicas remain unbuilt; too short can trigger unnecessary recovery on flapping nodes.

Delayed allocation does not delay all types of unassigned shards. Read `unassigned_info.reason` and Allocation Explain to determine whether it applies.

## 15. Procedure for Handling a Node Leaving the Cluster

When a node loses connectivity:

1. Check cluster health and node list.
2. Determine whether the node loss is permanent or temporary.
3. Check shards on the affected node.
4. Read unassigned reason and delayed allocation status.
5. Confirm remaining primaries/replicas hold valid data copies.
6. Wait for the node to return if it is a brief network issue and the delay is appropriate.
7. If the node cannot return, allow Elasticsearch to recover shards from valid copies.
8. Monitor recovery and disk/network on source/target nodes.
9. Confirm cluster health returns to the desired state.

Do not delete the disconnected node's data path or force-allocate an empty primary before determining data status and snapshots. The node may still hold the latest shard copy.

## 16. Monitoring Relocation and Recovery

Useful APIs:

~~~http
GET /_cat/recovery?v
GET /_cat/shards?v
GET /_cat/nodes?v
GET /_cluster/health
~~~

`_cat/recovery` shows active recoveries, source/target, and progress. `_cat/shards` shows which node each shard is on and its current state.

You can view recovery details for an index:

~~~http
GET /orders/_recovery?human=true&detailed=true
~~~

Monitor:

- Recovery stage.
- Bytes/files recovered and remaining.
- Recovery duration.
- Source/target nodes.
- Disk I/O, network, and search/index latency during the transfer.

An accepted relocation does not mean the shard is ready on the new node. Confirm completion only when shard state and node placement reflect the new state.

## 17. Node Maintenance Procedure

When needing to maintain a data node, you can exclude the node from allocation so shards move away before stopping the node.

Example excluding a node from allocation via cluster exclusion:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": "es-data-03"
  }
}
~~~

Monitor `_cat/shards`, `_cat/recovery`, and Allocation Explain until shards needing relocation have left the node. Then perform maintenance following infrastructure procedures.

When the node returns and is ready to receive shards, clear the exclusion:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": null
  }
}
~~~

If node attributes or other index-level filters still exclude the node, clearing the cluster exclusion is not enough for shards to return. Check all allocation constraints before concluding.

## 18. Configuration Checks and Overall Diagnostics

An operational check cycle can use:

~~~http
GET /_cluster/health
GET /_cat/nodes?v&h=name,node.role,heap.percent,disk.used_percent
GET /_cat/allocation?v
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

When an abnormal shard exists:

1. Identify the index, shard number, and primary/replica.
2. View shard status and unassigned reason.
3. Call Allocation Explain.
4. Cross-check node roles, attributes, and tier preferences.
5. Check disk watermarks and shard limits.
6. Check awareness/filters and allocation enablement.
7. Choose the smallest change to address the cause.
8. Dry-run reroute if a manual move is needed.
9. Monitor recovery and health after the change.

## 19. Java API Client and Spring Data Elasticsearch Integration

Business applications generally should not orchestrate shards themselves. Allocation, relocation, and rebalancing are responsibilities of the Elasticsearch cluster and operational tooling. Applications should write/search via indices, aliases, or data streams; the cluster manages shard placement based on policy.

The Java API Client can read cluster health for health checks or operational dashboards:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.cluster.HealthResponse;
import java.io.IOException;

public class ClusterHealthService {
    private final ElasticsearchClient client;

    public ClusterHealthService(ElasticsearchClient client) {
        this.client = client;
    }

    public HealthResponse health() throws IOException {
        return client.cluster().health();
    }
}
~~~

To invoke Allocation Explain or Cluster Reroute APIs, use the corresponding API in your Java API Client version or send REST requests through an appropriate transport. Do not construct reroute requests from unverified client input.

With Spring Data Elasticsearch, repositories and `ElasticsearchOperations` serve CRUD/search; cluster administration is usually separated into an operational service with distinct privileges. Do not grant reroute or cluster settings permissions to application accounts meant only for normal search/write operations.

## 20. Safe Operational Principles

- Diagnose with Allocation Explain before changing settings.
- Use `dry_run=true` for Cluster Reroute whenever possible.
- Make one small change at a time and record the reason.
- Do not leave allocation/rebalance disabled for extended periods.
- Do not reduce replicas without evaluating fault tolerance.
- Do not use `allocate_stale_primary`/`allocate_empty_primary` as a quick fix.
- Monitor disk watermarks, recovery, and cluster health after changes.
- Coordinate tier preferences with ILM; do not make conflicting manual edits.
- Use separate administrative privileges for cluster operations.
- Save before/after configurations to support rollback.

## 21. Hands-On Exercises

### Exercise 1 — Observing Allocation

Create an index with 2 primaries and 1 replica in a lab cluster with multiple data nodes. Use `_cat/shards` to observe where primaries/replicas are placed.

**Expected result:** understand how Elasticsearch distributes shard copies.

### Exercise 2 — Allocation Explain

In the lab, create an allocation filter that matches no nodes, then call Allocation Explain.

**Expected result:** identify the rejecting decider and why the shard is unassigned.

### Exercise 3 — Relocation Dry Run

Choose a valid shard and target node. Send Cluster Reroute with `dry_run=true&explain=true`, read the response, and only then execute the move in the lab.

**Expected result:** distinguish simulation from an actual change.

### Exercise 4 — Awareness

Configure node attributes for two zones, enable awareness, and observe primary/replica placement.

**Expected result:** understand shard copy distribution across failure domains.

### Exercise 5 — Rebalancing After Adding a Node

Add a data node to the lab cluster, monitor `_cat/recovery` and shard distribution.

**Expected result:** observe automatic rebalancing.

### Exercise 6 — Disk Threshold

In a test environment where storage can be controlled, observe allocation decisions when a node approaches watermarks. Do not fill production disks.

**Expected result:** understand how the disk decider affects allocation/relocation.

### Exercise 7 — Delayed Allocation

Simulate a node leaving the cluster, set a delayed timeout on an index, and observe unassigned replicas. Restore the node or wait out the timeout in the lab.

**Expected result:** understand why Elasticsearch delays replica recovery.

### Exercise 8 — Node Maintenance

Set a cluster allocation exclusion for a node, watch shards leave the node, then remove the exclusion.

**Expected result:** perform a controlled node drain.

## 22. Self-Check Questions

1. What is shard allocation?
2. How do primary and replica shards differ?
3. How do allocation, relocation, and rebalance differ?
4. What are the common shard states?
5. What do yellow and red cluster health indicate?
6. What are allocation deciders used to decide?
7. What operational question does the Allocation Explain API answer?
8. How do `YES`, `NO`, and `THROTTLE` differ?
9. How can a `require` allocation filter leave a shard unassigned?
10. What type of failure does awareness help protect against?
11. How does forced awareness react when a zone is lost?
12. How does tier preference affect allocation?
13. Does Cluster Reroute `dry_run` change actual routing?
14. What details must a `move` command specify?
15. Why should `allocate_empty_primary` not be used arbitrarily?
16. Does rebalancing guarantee every node has the exact same number of shards?
17. How do disk watermarks affect allocation?
18. What overhead does delayed allocation help avoid?
19. Which APIs should be monitored while relocation is running?
20. Why should business applications not orchestrate shards themselves?

## 23. Takeaways

Allocation selects a node for a shard; relocation moves an active shard; rebalancing redistributes shards to improve balance. Elasticsearch uses allocation deciders to evaluate disk, filters, tiers, awareness, shard limits, and recovery concurrency. When a shard is unassigned or not moving, start with Allocation Explain and cross-check node roles, tier preferences, allocation filters, disk watermarks, and cluster settings.

Use Cluster Reroute for intentional changes, testing with `dry_run` and `explain` before execution. Monitor shard state, recovery, and cluster health after every change. Keep allocation/rebalance operating normally and avoid forcing an empty or stale primary unless you have a recovery procedure and explicitly accept the risk of data loss.
