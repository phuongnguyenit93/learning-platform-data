# Allocation Explain API and Diagnosing Unassigned Shards

## 1. Why Can a Shard Be in the UNASSIGNED State?

Elasticsearch divides an index into primary shards and replica shards. Every shard copy must be placed on an eligible node, obeying allocation rules, disk space, data tiers, awareness, and resource limits.

A shard in the **UNASSIGNED** state exists in cluster metadata but has not yet been allocated to any node. If it is a replica, the corresponding primary can still serve data, though redundancy is reduced. If the primary itself is UNASSIGNED, that shard's data is unavailable for search and indexing.

This state directly impacts cluster health:

- **Yellow**: at least one replica shard has not been allocated. Primary shards remain active so existing data can still be served, but fault tolerance is reduced.
- **Red**: at least one primary shard has not been allocated. Part of the data is unavailable and affected indices cannot operate fully.
- **Green**: all primary and replica shards have been allocated.

Not every unassigned shard means data is lost. A replica may be waiting for a node to return, target nodes may be out of disk, or allocation rules may restrict valid locations. For a primary shard with no valid copy remaining, a separate data recovery procedure is required.

The **Allocation Explain API** answers the most important question: which decision, on which node, and due to which allocation decider is Elasticsearch rejecting or delaying shard placement?

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish an unassigned primary from an unassigned replica.
2. Read `unassigned_info` and understand why a shard transitioned to UNASSIGNED.
3. Call `GET/POST _cluster/allocation/explain`.
4. Interpret `can_allocate`, `node_allocation_decisions`, and `deciders`.
5. Distinguish `YES`, `NO`, `THROTTLE`, and overall allocation status.
6. Diagnose disk watermarks, allocation filters, data tiers, and awareness.
7. Recognize delayed allocation, recovery throttling, and `max_retry`.
8. Investigate `no_valid_shard_copy` without accidentally losing data.
9. Use the Cluster Reroute API after the root cause has been addressed.
10. Build a safe shard inspection and recovery procedure.

## 2. Shard Allocation Lifecycle

When an index is created, Elasticsearch creates primary shards and may create corresponding replicas. The cluster allocation service chooses suitable nodes for each shard copy based on cluster state and allocation deciders.

A shard can transition through these main states:

- `UNASSIGNED`: no node currently holds the shard.
- `INITIALIZING`: recovering data or creating the shard on the target node.
- `STARTED`: the shard is active.
- `RELOCATING`: the shard is being moved from one node to another.

Simple diagram:

```mermaid
stateDiagram-v2
    [*] --> UNASSIGNED
    UNASSIGNED --> INITIALIZING: Allocation accepted
    INITIALIZING --> STARTED: Recovery complete
    STARTED --> RELOCATING: Rebalance or relocate
    RELOCATING --> STARTED: Target copy ready
    STARTED --> UNASSIGNED: Node leaves cluster or shard failure
    RELOCATING --> UNASSIGNED: Recovery/relocation failed
```

### 2.1. Primary and Replica Have Different Roles

A primary shard is the main copy receiving write operations coordinated for that shard. A replica is an additional copy providing fault tolerance and read capacity.

If a primary is `STARTED` while a replica is `UNASSIGNED`, the index is typically yellow. If a primary is `UNASSIGNED`, the index is impacted and cluster health can turn red.

### 2.2. Unassigned Reason Is Not Necessarily the Current Cause

`unassigned_info.reason` records the event that made the shard unassigned, such as `NODE_LEFT` or `INDEX_CREATED`. The reason the shard remains unallocated right now may lie in an allocation decider such as `disk_threshold`, `filter`, `same_shard`, or `max_retry`.

Read the reason, allocation status, and node decisions together. Looking only at the reason is usually insufficient to decide the fix.

## 3. Starting with Cluster Health and Cat Shards

Before calling Allocation Explain, identify cluster health and which shards are having issues.

Check health:

```http
GET /_cluster/health
```

View health per index:

```http
GET /_cluster/health?level=indices
```

List unallocated shards:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

You can retrieve JSON for scripting:

```http
GET /_cat/shards?format=json&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

Important columns:

| Column | Meaning |
| --- | --- |
| `index` | Index name |
| `shard` | Shard sequence number |
| `prirep` | `p` is primary, `r` is replica |
| `state` | Shard state |
| `node` | Node holding the shard; usually empty when UNASSIGNED |
| `unassigned.reason` | Event that transitioned the shard to UNASSIGNED |

### 3.1. Prioritize Primary Shards When the Cluster Is Red

When the cluster is red, identify `UNASSIGNED` primary shards first because data in those shards is unavailable. `UNASSIGNED` replicas also need attention, but generally do not prevent reading data while the corresponding primary remains active.

### 3.2. Record the Impact Scope

Note the index, shard ID, primary/replica, transition timestamp, and involved nodes. If many shards become `UNASSIGNED` after one event, look for a common cause such as a node leaving the cluster, disk watermarks, or allocation settings.

## 4. Calling the Allocation Explain API

The Allocation Explain API supports both GET and POST:

```http
GET /_cluster/allocation/explain
```

When called without parameters, Elasticsearch picks an arbitrary unassigned shard to explain; primary shards are prioritized first. If the cluster has no unassigned shards, the API returns an error because there is no eligible shard to explain.

In operations, explicitly specify the index, shard, and copy type:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

The request above explains replica shard 0 of index `orders-v1`.

Parameters can be passed via query string or request body. Do not pass the same parameter—such as `index`, `shard`, `primary`, or `current_node`—in both places simultaneously.

### 4.1. Including Disk Information

Add `include_disk_info=true` to receive disk space and shard size details:

```http
POST /_cluster/allocation/explain?include_disk_info=true
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

`include_yes_decisions=true` includes `YES` decisions in the response. This option is helpful when you need to review the full reasons a node was accepted.

### 4.2. Permissions

The API requires appropriate cluster privileges, typically `monitor` and `manage` per Elasticsearch API authorization. Grant privileges following least privilege and only to operator accounts performing diagnostics.

### 4.3. Explaining an Already Allocated Shard

Allocation Explain is not limited to `UNASSIGNED` shards. For an already allocated shard, you can specify `current_node` to understand why the shard remains on that node or why it cannot rebalance yet:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-v1",
  "shard": 0,
  "primary": true,
  "current_node": "data-node-1"
}
```

In that case, the response may contain `can_remain_on_current_node`, `can_move_to_other_node`, and `rebalance_explanation`.

## 5. Reading the Response Structure

The response has several sections. Read in order from shard status down to per-node decisions.

Abbreviated example for a replica delayed after a node left the cluster:

```json
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false,
  "current_state": "unassigned",
  "unassigned_info": {
    "reason": "NODE_LEFT",
    "at": "2026-11-29T10:00:00Z",
    "details": "node_left[data-node-2]",
    "delayed": true,
    "allocation_status": "no_attempt"
  },
  "can_allocate": "allocation_delayed",
  "configured_delay": "1m",
  "remaining_delay": "35s",
  "allocate_explanation": "Waiting for the node that previously held the replica to return."
}
```

The values above illustrate structure only; actual responses depend on cluster version and state.

### 5.1. Shard-Level Fields

| Field | Meaning |
| --- | --- |
| `index` | Index containing the shard |
| `shard` | Shard ID |
| `primary` | Whether it is a primary |
| `current_state` | Current state |
| `unassigned_info` | Reason and metadata when shard became unassigned |
| `can_allocate` | Shard-level allocation conclusion |
| `allocate_explanation` | Elasticsearch's overall explanation |
| `node_allocation_decisions` | Decisions for each candidate node |

### 5.2. Fields Inside unassigned_info

| Field | Meaning |
| --- | --- |
| `reason` | Event that transitioned the shard to UNASSIGNED |
| `at` | Timestamp when the event occurred |
| `details` | Additional details |
| `failed_allocation_attempts` | Count of failed allocation attempts |
| `delayed` | Whether the shard is waiting on delayed allocation |
| `allocation_status` | Allocation attempt status |
| `last_allocation_status` | Most recent allocation result if returned |

Common `reason` values:

- `INDEX_CREATED`: a new index was created.
- `NODE_LEFT`: the node holding the shard left the cluster.
- `ALLOCATION_FAILED`: allocation or recovery failed.
- `PRIMARY_FAILED`: the primary shard encountered an error.
- `REPLICA_ADDED`: a new replica was added.
- `CLUSTER_RECOVERED`: the cluster is recovering state.
- `NEW_INDEX_RESTORED` or `EXISTING_INDEX_RESTORED`: shard involved in a restore operation.
- `REROUTE_CANCELLED` or `MANUAL_ALLOCATION`: a manual reroute changed the state.

The list of reasons may expand by version. Always read the actual response.

### 5.3. Reading Node Decisions When a Filter Blocks Allocation

Abbreviated response example when an index requires a non-existent node name:

```json
{
  "can_allocate": "no",
  "allocate_explanation": "No node is permitted to receive this shard.",
  "node_allocation_decisions": [
    {
      "node_name": "data-node-1",
      "node_decision": "no",
      "deciders": [
        {
          "decider": "filter",
          "decision": "NO",
          "explanation": "Node does not match the index allocation require filter."
        }
      ]
    }
  ]
}
```

Here, `can_allocate: no` is the shard-level conclusion; `node_decision: no` is the conclusion for that specific node; `decider: filter` identifies the blocking rule. The `explanation` string typically points to the setting to inspect.

## 6. Understanding can_allocate and Node Decisions

`can_allocate` is the shard-level conclusion. Common values:

| Value | Practical meaning |
| --- | --- |
| `yes` | Can be allocated |
| `no` | No node is currently eligible |
| `throttled` | Can be allocated, but currently limited by recovery speed |
| `allocation_delayed` | Waiting for delay timeout to expire |
| `no_valid_shard_copy` | No valid shard copy found |
| `awaiting_info` | Waiting for required information |
| `no_attempt` | No suitable allocation attempt has occurred yet |
| `worse_balance` | Moving the shard would not improve cluster balance |

Exact values can differ by scenario and version.

### 6.1. node_allocation_decisions

Each candidate node may return:

- `node_name`, `node_id`, roles, and attributes.
- `node_decision`: overall decision for that node.
- `deciders`: allocation deciders that participated.
- `weight_ranking`: priority ranking if provided.
- `store`: info about a shard copy on the node if present.

Do not look only at the node with the highest `weight_ranking`. Find nodes with a `no` decision and read their deciders and explanations to understand why.

### 6.2. Individual Decider Decisions

| Decision | Meaning |
| --- | --- |
| `YES` | Decider permits |
| `NO` | Decider rejects the node |
| `THROTTLE` | Decider temporarily limits due to resources or load |
| `ALWAYS` | Decision always permits in that context |

A node can receive a shard only if all mandatory rules permit. A `NO` decision from a relevant decider can suffice to disqualify that node.

### 6.3. Focusing on Actionable Causes

If multiple nodes are rejected, group explanations by decider. For instance, every node showing `filter: NO` typically indicates an unmatched allocation filter. If some nodes show `disk_threshold: NO` and others show `same_shard: NO`, the cluster may lack enough eligible target nodes.

## 7. Common Allocation Deciders

Allocation deciders are the components deciding which nodes can host a shard.

| Decider | Common scenario | What to inspect |
| --- | --- | --- |
| `filter` | Node does not match include/require/exclude | Index settings and cluster allocation filters |
| `disk_threshold` | Disk watermarks disallow allocation | Disk usage, watermarks, and shard size |
| `same_shard` | Node already holds a copy of the same shard | Data node count and replica count |
| `awareness` | Awareness/forced awareness requires distribution by zone/rack | Node attributes and awareness values |
| `throttling` | Too many concurrent shard recoveries | Incoming/outgoing recovery limits |
| `max_retry` | Shard exceeded allocation retry attempts | Fix root cause, then `retry_failed` |
| `shards_limit` | Hit shard limit per node/index/cluster | Shard count and `cluster.routing.allocation.total_shards_per_node` |
| `data_tier` or tier-related filter | No node belongs to matching tier | Node roles and `index.routing.allocation.include._tier_preference` |
| `enable` | Allocation disabled at cluster or index level | `cluster.routing.allocation.enable` and index settings |

Decider names and wording can vary across versions. Use the `explanation` string in the response as primary evidence.

### 7.1. Total Shards Per Node Limit

The `cluster.routing.allocation.total_shards_per_node` setting limits the total primary and replica shards allocated on a single node. The default is typically `-1`, meaning no limit from this setting. If the `shards_limit` decider returns `NO`, check cluster-level settings and any index-level limits before adding nodes or modifying limits.

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
GET /_cat/shards?v
```

## 8. Diagnosing Disk Watermarks

The disk allocation decider prevents Elasticsearch from placing shards on nodes without safe disk margin.

In common default configurations, percentage milestones are typically:

| Watermark | Common default | Behavior |
| --- | ---: | --- |
| `low` | 85% used | Stops allocating new shards to nodes above the threshold, with some exceptions like new primaries |
| `high` | 90% used | Attempts to move shards off nodes above the threshold |
| `flood_stage` | 95% used | Places write block `read_only_allow_delete` on indices with shards on the node |

Actual thresholds may be configured by percentage or free bytes, along with `max_headroom`. Read cluster settings and version documentation rather than assuming defaults are always active.

### 8.1. Checking Disk Per Node

```http
GET /_cat/allocation?v
```

Check filesystems and node stats:

```http
GET /_nodes/stats/fs
```

View disk information directly inside Allocation Explain:

```http
POST /_cluster/allocation/explain?include_disk_info=true
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

### 8.2. How to Handle Disk Watermarks

- Identify nodes and data paths exceeding thresholds.
- Check which indices/shards consume space.
- Delete expired data past retention or transition data to appropriate tiers per lifecycle.
- Expand disk capacity or add eligible data nodes.
- Monitor shard allocation and recovery once headroom is available.

Do not simply raise watermarks to force shards onto nearly full nodes. Doing so can exhaust node disk, write-block indices, or destabilize the cluster.

### 8.3. Flood Stage and Write Blocks

When a node crosses flood stage, Elasticsearch blocks writes on indices with shards on that node. The block is typically cleared automatically once disk usage drops below the high watermark. If write errors persist, inspect index settings and disk allocation before manually altering blocks.

## 9. Diagnosing Allocation Filters and Data Tiers

Allocation filters restrict an index's shards to a subset of nodes based on node attributes or built-in attributes.

For example, an index allowed only on nodes with `box_type=hot`:

```http
PUT /logs-2026/_settings
{
  "index.routing.allocation.require.box_type": "hot"
}
```

If no node has that matching attribute, the shard can become `UNASSIGNED`.

### 9.1. Reading Index Settings

```http
GET /logs-2026/_settings?flat_settings=true&include_defaults=true
```

Focus on:

- `index.routing.allocation.include.*`
- `index.routing.allocation.require.*`
- `index.routing.allocation.exclude.*`
- `index.routing.allocation.enable`
- `index.routing.allocation.include._tier_preference`

### 9.2. Reading Cluster Settings

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Check:

- `cluster.routing.allocation.include.*`
- `cluster.routing.allocation.require.*`
- `cluster.routing.allocation.exclude.*`
- `cluster.routing.allocation.enable`
- `cluster.routing.allocation.awareness.attributes`
- `cluster.routing.allocation.awareness.force.*`

Cluster-level filters and index-level filters apply together. A mismatched filter at either level can disqualify a node.

### 9.3. Data Tiers

An index may require tiers such as `data_hot`, `data_warm`, `data_cold`, or another tier preference. If the cluster has no node in the required tier, or tier preference is misconfigured, shards may fail to allocate.

Check node roles:

```http
GET /_cat/nodes?v&h=name,ip,node.role,attr.*
```

Do not fix filters by arbitrarily deleting all rules. Identify which tier the index belongs in and ensure the cluster has matching nodes.

## 10. Diagnosing Allocation Awareness

Allocation awareness spreads primaries and replicas across different racks, zones, or failure domains.

For example, a node has the attribute:

```yaml
node.attr.zone: zone-a
```

Cluster uses the awareness attribute:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

If nodes remain in only one zone, replicas may remain `UNASSIGNED` when forced awareness requires keeping copies across declared zones. This may be intentional availability-protection behavior rather than a configuration bug.

### 10.1. Forced Awareness

Forced awareness declares expected zone values:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

If one zone is lost, Elasticsearch can keep some replicas `UNASSIGNED` instead of placing multiple copies of the same shard into one surviving failure domain. This protects fault-tolerance goals when the zone recovers.

### 10.2. Do Not Confuse Unassigned Replicas with Data Loss

With forced awareness, a replica may remain unallocated because no matching zone remains. If the primary is still `STARTED`, data can still be served, though redundancy is reduced. Restore the zone or capacity per design.

## 11. Diagnosing same_shard and Node Count

Elasticsearch never puts primary and replica of the same shard on the same node. The `same_shard` decider returns `NO` when a node already holds a copy of that shard.

Example:

- Cluster has only one data node.
- Index has one primary and one replica.
- Primary is allocated to the sole node.
- Replica cannot sit on the same node and stays `UNASSIGNED`.

This is a configuration with insufficient nodes to satisfy desired redundancy.

### 11.1. Resolution

- Add an eligible data node to host the replica.
- Verify node roles and tiers.
- If in a single-node lab environment, you can set `number_of_replicas: 0` for test indices.
- In production, do not lower replicas just to turn the cluster green if doing so violates fault-tolerance requirements.

Check nodes and shards:

```http
GET /_cat/nodes?v
GET /_cat/shards/my-index?v
```

## 12. Delayed Allocation When a Node Leaves the Cluster

When a node leaves the cluster, Elasticsearch usually delays creating replacement replicas for a period. The goal is to wait for the old node to return, avoiding transferring entire shards over the network only to move them back to the old node.

Controlling setting:

`index.unassigned.node_left.delayed_timeout`

The default value is typically `1m`, though you should check index configuration and version.

Allocation Explain may return:

- `can_allocate: allocation_delayed`
- `configured_delay`
- `remaining_delay`
- `unassigned_info.delayed: true`

### 12.1. When the Node May Return

If a node is restarting or temporarily disconnected, it is usually best to wait for the delay to expire or the node to return. Do not force immediate allocation, as that can cause unnecessary recovery traffic.

### 12.2. When the Node Is Permanently Removed

If you confirm the node will not return, you can adjust the delayed timeout so allocation begins sooner:

```http
PUT /my-index/_settings
{
  "index.unassigned.node_left.delayed_timeout": "0"
}
```

This is a runtime change; apply it only to confirmed indices and situations. If applying across multiple indices, control scope with wildcards or `_all` per operational procedure.

## 13. Recovery Throttling

Elasticsearch caps the number of concurrent shard recoveries to protect disk, network, and CPU. When limits are hit, Allocation Explain may return `can_allocate: throttled` and the `throttling` decider with `THROTTLE`.

For example, the explanation may state current incoming shard recoveries and the corresponding limit setting.

Check recovery:

```http
GET /_cat/recovery?v&active_only=true
```

Check cluster health:

```http
GET /_cluster/health
```

### 13.1. THROTTLE Does Not Mean Permanent Error

If recovery is making progress, it is usually best to monitor and wait. Increasing concurrent recoveries can speed things up in some cases, but also increases contention on disk I/O, network, and CPU.

### 13.2. Measure Before Increasing Concurrency

Monitor incoming/outgoing recoveries, recovery bytes, disk utilization, network throughput, and latency of running workloads. Adjust recovery settings only with metrics and adequate capacity.

## 14. Allocation Disabled

Allocation may be restricted at the cluster or index level, commonly during rolling restarts or maintenance.

Cluster settings:

```http
GET /_cluster/settings?flat_settings=true
```

Common `cluster.routing.allocation.enable` values include:

| Value | Meaning |
| --- | --- |
| `all` | Allow allocation of all shard types |
| `primaries` | Allow primary allocation only |
| `new_primaries` | Allow primaries of new indices only |
| `none` | Disallow shard allocation |

Index-level setting `index.routing.allocation.enable` can also restrict an index's allocation.

### 14.1. Restoring After Maintenance

After confirming maintenance has finished, check and restore the setting to `all` if that is the expected configuration:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Do not overwrite the current setting without knowing why it was set. A rolling restart procedure might be underway.

### 14.2. This Setting Affects Future Allocations

`cluster.routing.allocation.enable` controls future allocations; it does not unassign active shards. After re-enabling allocation, monitor shard recovery and cluster health.

## 15. max_retry and Failed Allocation

Elasticsearch limits consecutive allocation attempts for a shard. The default is typically 5 via `index.allocation.max_retries`.

If a shard repeatedly fails due to recovery or structural errors, Elasticsearch stops retrying to avoid infinite loops and extra load.

Allocation Explain may display:

- `reason: ALLOCATION_FAILED`
- `failed_allocation_attempts`
- Decider `max_retry` with `NO`

### 15.1. Fix the Root Cause First

For example, an error might stem from an analyzer referencing a stopword file missing on one node, shard corruption, disk errors, or recovery failure. Read `details`, node logs, and recovery failures to find the root cause.

### 15.2. Retry After Fixing

After addressing the cause, you can request a retry:

```http
POST /_cluster/reroute?retry_failed=true
```

This request instructs Elasticsearch to retry shards blocked by consecutive allocation failures. It does not fix the root cause and should only be run after the cause is resolved.

### 15.3. Do Not Loop retry_failed Continuously

If recovery still fails, calling it again just triggers another round of attempts and logs. Read the new error, check the node, and address the cause before the next retry.

## 16. no_valid_shard_copy: The Case Requiring Most Caution

`no_valid_shard_copy` means Elasticsearch cannot find a valid shard copy in the cluster to allocate the primary.

Investigation steps:

1. Identify which nodes previously held the primary or replica.
2. Check whether nodes are offline or excluded from the cluster.
3. Verify whether all nodes holding in-sync shard copies can return.
4. Check the most recent snapshot and restore feasibility.
5. Check original data sources for reindexing possibility.

### 16.1. Prioritize Recovering Valid Copies

If a node with an in-sync copy is merely disconnected, restore the node or network so Elasticsearch rediscovers the good copy. Do not force-allocate a stale copy when a newer copy may return.

### 16.2. Restore from Snapshot or Original Data Source

If all in-sync copies are lost, restoring the index/shard from a snapshot or re-ingesting from the original data source is safer if data remains available.

### 16.3. Force-Allocating a Primary Can Lose Data

The Cluster Reroute API provides `allocate_stale_primary` and `allocate_empty_primary`. They require `accept_data_loss: true` because they can lose data:

- `allocate_stale_primary` promotes an older copy; operations present on newer copies may be lost.
- `allocate_empty_primary` creates an empty primary and loses all prior shard data.

Consider these only after confirming good copies cannot be recovered, obtaining data-recovery approval, and understanding the scope of data loss. Do not use them routinely just to turn the cluster green.

## 17. Using the Cluster Reroute API Safely

The Cluster Reroute API permits manual allocation operations, though allocation deciders still apply where relevant.

### 17.1. Dry Run and Explain

You can simulate a command before executing:

```http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders-v1",
        "shard": 0,
        "node": "data-node-2"
      }
    }
  ]
}
```

`dry_run=true` computes the hypothetical result without making changes. `explain=true` requests an explanation of why the command was accepted or rejected.

### 17.2. Allocate Replica

If a replica is `UNASSIGNED` and an eligible target node has been identified, you can try `allocate_replica`. This command still obeys allocation deciders:

```http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders-v1",
        "shard": 0,
        "node": "data-node-2"
      }
    }
  ]
}
```

Remove `dry_run=true` only after verifying the target node, shard copy, disk, tier, and other rules.

### 17.3. Reroute Does Not Replace the Allocation Service

After processing a command, Elasticsearch continues normal rebalancing under active settings. A shard may still move later if the balancing algorithm deems it necessary.

## 18. Cause and Action Matrix

| Signal in Explain | Common cause | Next action |
| --- | --- | --- |
| `disk_threshold: NO` | Node lacks disk per watermark | Free/add disk, check watermarks and allocation |
| `filter: NO` | Node does not match allocation filter | Fix filter or add nodes with matching attributes |
| `same_shard: NO` | Node already holds primary/replica of same shard | Add eligible node or adjust replicas per design |
| `awareness: NO` | No eligible failure domain | Restore zone/rack or review forced awareness |
| `throttling: THROTTLE` | Recovery exceeds concurrency limit | Monitor recovery, evaluate capacity before raising limits |
| `allocation_delayed` | Waiting for old node to return | Wait out delay or confirm permanent node loss |
| `max_retry: NO` | Exceeded allocation failure limit | Fix cause, then run `retry_failed` |
| `no_valid_shard_copy` | No valid copy available | Restore node, snapshot, or original source |
| `enable: NO` | Allocation disabled | Check maintenance and restore proper setting |
| Tier/filter mismatch | No node in matching tier | Restore node/tier or adjust preference safely |
| `shards_limit: NO` | Reached shard limit | Add nodes/capacity or reduce shards appropriately |

## 19. Runbook Procedure for Unassigned Shards

Follow this sequence in production:

### Step 1 — Determine Impact Severity

- Check cluster health.
- List `UNASSIGNED` shards.
- Distinguish primary vs. replica.
- Prioritize primaries if the cluster is red.

### Step 2 — Call Allocation Explain

- Specify index, shard, and primary.
- Add `include_disk_info=true` if disk is suspected.
- Read `unassigned_info`, `can_allocate`, `allocate_explanation`.
- Inspect node decisions and deciders.

### Step 3 — Inspect Cluster State

- `_cat/nodes` to inspect node roles and attributes.
- `_cat/allocation` to inspect disk.
- `_cat/recovery` to inspect recovery.
- `_cluster/settings` to inspect cluster allocation.
- `index/_settings` to inspect index allocation.

### Step 4 — Fix the Root Cause

For example: restore a node, add data nodes, fix filters, add disk, restore tier, or fix shard recovery errors.

### Step 5 — Wait for Automatic Allocation

Once conditions are satisfied, the allocation service usually retries automatically. Monitor initializing/relocating states and recovery progress.

### Step 6 — Controlled Retry If max_retry

If a shard stopped retrying and the root cause is fixed, run `_cluster/reroute?retry_failed=true` once and monitor.

### Step 7 — Verify the Outcome

- Cluster health transitions to the desired status.
- Shard state becomes `STARTED`.
- Replica count and redundancy are restored.
- No new allocation failures occur.
- Search and indexing work normally.

## 20. Post-Remediation Monitoring

Check cluster health:

```http
GET /_cluster/health?level=indices
```

Check shards:

```http
GET /_cat/shards?v
```

Check recovery:

```http
GET /_cat/recovery?v&active_only=true
```

Check node allocation:

```http
GET /_cat/allocation?v
```

A shard in `INITIALIZING` or `RELOCATING` can take time to recover. Do not judge an operation failed just because health has not turned green immediately after fixing configuration.

### 20.1. Monitor Logs and Metrics

Watch for recovery errors, node disconnects, disk thresholds, failed allocations, and JVM pressure. Record the time from when a shard becomes unassigned to `STARTED` to build recovery SLOs.

### 20.2. Document Operational Changes

Each cluster fix should record:

- Affected shards and indices.
- Allocation Explain output before fixing.
- Original decider and explanation.
- Changed settings or nodes.
- Outcome after the change.
- Operator and timestamp.

This helps distinguish recurring causes and prevents overlapping configuration changes.

## 21. Lab: Creating and Fixing an Allocation Filter Error

This lab intentionally creates an index requiring a non-existent node to observe Allocation Explain in action. Run only on a lab cluster.

### Part A — Create an Index with an Unmatched Filter

```http
PUT /allocation-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "index.routing.allocation.require._name": "node-that-does-not-exist"
  },
  "mappings": {
    "properties": {
      "message": {
        "type": "text"
      }
    }
  }
}
```

The index is created, but the primary shard cannot be placed on any node if no node bears that name.

### Part B — Observe the Unassigned Shard

```http
GET /_cat/shards/allocation-lab?v
```

Record the state and `unassigned.reason`.

### Part C — Call Allocation Explain

```http
POST /_cluster/allocation/explain
{
  "index": "allocation-lab",
  "shard": 0,
  "primary": true
}
```

Locate the `filter` decider, `NO` decision, and explanation citing `index.routing.allocation.require`.

### Part D — Check Settings

```http
GET /allocation-lab/_settings?flat_settings=true&include_defaults=true
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Confirm whether the filter applies at the index or cluster level.

### Part E — Remove the Lab Filter

```http
PUT /allocation-lab/_settings
{
  "index.routing.allocation.require._name": null
}
```

This change is for the lab index just created. For production indices, modify filters only after confirming the proper target node set.

### Part F — Verify Allocation

```http
GET /_cluster/health/allocation-lab
GET /_cat/shards/allocation-lab?v
```

The primary shard will be allocated if an eligible node exists and no other decider blocks it.

### Part G — Record Results

| Item | Observed value |
| --- | --- |
| Initial status | … |
| unassigned reason | … |
| can_allocate | … |
| Rejecting decider | … |
| Explanation | … |
| Causing setting | … |
| Status after fix | … |
| Allocation time | … |

Record actual responses from the cluster; do not fill in predicted values.

## 22. Common Diagnostic Mistakes

| Mistake | Why it is ineffective | Right approach |
| --- | --- | --- |
| Looking only at cluster health | Does not tell which shard or node is affected | Combine Cat Shards and Allocation Explain |
| Looking only at unassigned reason | Reason logs the trigger event, not necessarily the current blocker | Read deciders and explanations |
| Picking wrong primary/replica in request | Analyzes the wrong shard copy | Check `prirep` before calling the API |
| Looking only at total cluster disk | An individual node may exceed watermarks | Check disk per node and `include_disk_info` |
| Removing all allocation filters | May place data in wrong tier or failure domain | Fix the specific mismatched rule |
| Disabling disk threshold to force allocation | Can fill node disk | Create headroom or add capacity |
| Immediately raising recovery concurrency | Can overload disk/network | Measure recovery and resources first |
| Calling `retry_failed` repeatedly | Does not fix the root cause | Fix the error before retrying |
| Force-allocating stale/empty primary | Can cause data loss | Prioritize node recovery or snapshot |
| Reducing replicas just to go green | Reduces redundancy and can mask capacity issues | Restore nodes/capacity properly |
| Changing settings during rolling restart | May disrupt maintenance procedure | Confirm operational state first |
| Not verifying after fixing | Unknown whether shard reached `STARTED` or still errors | Monitor health, shards, and recovery |

## 23. Operational Checklist

- [ ] Identify cluster health and affected indices.
- [ ] List all `UNASSIGNED` shards.
- [ ] Distinguish primaries and replicas.
- [ ] Call Allocation Explain for the right shard.
- [ ] Inspect `unassigned_info.reason` and `allocation_status`.
- [ ] Read `can_allocate` and `allocate_explanation`.
- [ ] Inspect each node decision and decider.
- [ ] Check disk watermarks and free disk on each node.
- [ ] Check allocation filters and data tier preferences.
- [ ] Check awareness attributes and forced awareness.
- [ ] Check `same_shard` and data node count.
- [ ] Check allocation enablement at cluster and index levels.
- [ ] Check delayed allocation after node leaves.
- [ ] Check recovery throttling and failed attempts.
- [ ] Run `retry_failed` only after fixing the error.
- [ ] Prioritize recovering in-sync shard copies or restoring snapshots.
- [ ] Do not force-allocate stale/empty primary unless data loss is accepted.
- [ ] Monitor health, recovery, and shard state after remediation.
- [ ] Document cause, changes, and results.

## 24. Self-Check Questions

1. What is an unassigned shard?
2. How does an `UNASSIGNED` replica affect cluster health?
3. How does an `UNASSIGNED` primary affect cluster health?
4. Which HTTP methods does the Allocation Explain API support?
5. Can the API explain a shard that is already `STARTED`?
6. What are `include_disk_info` and `include_yes_decisions` used for?
7. How does `unassigned_info.reason` differ from `allocate_explanation`?
8. What are common values of `can_allocate`?
9. What does a `NO` decider mean?
10. Why should `node_allocation_decisions` be read?
11. When does `disk_threshold` typically appear?
12. How do low, high, and flood-stage watermarks have different impacts?
13. How can an allocation filter leave a shard `UNASSIGNED`?
14. What does `same_shard` prevent?
15. How can allocation awareness make a replica wait for a node in another zone?
16. What problem does delayed allocation solve after a node leaves the cluster?
17. How does `throttling` differ from `max_retry`?
18. When should `POST /_cluster/reroute?retry_failed=true` be used?
19. How should `no_valid_shard_copy` be handled?
20. Why can `allocate_stale_primary` and `allocate_empty_primary` cause data loss?
21. What is the purpose of Cluster Reroute API `dry_run`?
22. Which APIs should be checked after remediation?
23. Why should disk thresholds not be disabled to force shard allocation?
24. What details should a good runbook record?

**Remember:** Allocation Explain reveals why a shard is not allocated and which decider rejected each node. Identify primary vs. replica, read `unassigned_info`, `can_allocate`, and node decisions, then inspect disk, filters, tiers, awareness, delayed allocation, and recovery. Fix the root cause before retrying. With `no_valid_shard_copy`, prioritize node recovery or snapshots; force-allocating a stale or empty primary is only a last resort because it can cause data loss.

## References

- [Explain the shard allocations — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain)
- [Diagnose unassigned shards — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Using the cluster allocation API for troubleshooting — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples)
- [Watermark errors — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors)
- [Cluster-level shard allocation and routing settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings)
- [Shard allocation awareness — Elastic Docs](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness)
- [Reroute the cluster — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-reroute)
- [Delaying allocation when a node leaves — Elasticsearch Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/delayed-allocation.html)

Field names, allocation deciders, and default settings may change by version or deployment type. Always verify against actual responses and documentation for the running cluster before modifying configuration.
