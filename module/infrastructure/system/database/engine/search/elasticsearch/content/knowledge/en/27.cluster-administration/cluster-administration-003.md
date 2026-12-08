# Cluster Health Green, Yellow, Red and Practical Meaning

Cluster health is a high-level signal that tells administrators whether Elasticsearch shards have been fully allocated. The three common statuses are **green**, **yellow**, and **red**. They reflect the availability of primary shards and replica shards, indicating whether data is fully servable and whether the desired level of fault tolerance is intact.

You should not look at the health color alone and conclude the entire system is healthy or broken. Green does not prove applications have no write errors, queries are not slow, or data is backed up. Yellow usually still allows reads and writes via primary shards but with reduced redundancy. Red means at least one primary shard is unassigned, so part of the data may be inaccessible. You must inspect health at the cluster, index, and shard levels, then identify the specific allocation cause.

## 1. Meaning of the Three Statuses

Elasticsearch classifies health based on shard allocation status:

| Status | Condition | Operational meaning |
|---|---|---|
| **Green** | All primary shards and replica shards are allocated | The index has all shard copies per current configuration; shard redundancy is satisfied |
| **Yellow** | All primary shards are allocated, but at least one replica shard is not allocated | Primary data can still be served; some shards lack backup copies so fault tolerance is reduced |
| **Red** | At least one primary shard is not allocated | Part of the index data has no active primary shard; queries or writes to that portion of data may fail |

For example, an index with 3 primary shards and 1 replica each requires 6 shard copies in total. If all 6 shard copies are active, the index is green. If all 3 primaries are active but only 2 replicas are active, the index is yellow. If one primary is not active, the index is red even if the remaining primaries and their replicas are working.

```mermaid
flowchart TD
    A[Check shard status] --> B{All primaries active?}
    B -->|No| R[RED: missing at least one primary]
    B -->|Yes| C{All configured replicas active?}
    C -->|No| Y[YELLOW: missing replica]
    C -->|Yes| G[GREEN: both primaries and replicas active]
```

Cluster-level health is an aggregate of the indices in the cluster and reflects the worst status. Even a single red index can turn the entire cluster red, although most other indices remain green. Therefore, you need to find the specific index and shard pulling down the overall status.

## 2. Green Does Not Mean Everything Is Healthy

Green indicates that the primary and replica shards of the indices included in health are currently allocated. It does not directly measure:

- Whether applications can connect to the Elasticsearch endpoint.
- Whether ingest requests are being rejected due to mapping, pipeline, authentication, or resource limits.
- Whether queries are meeting latency and throughput SLAs.
- Whether the master node is under heavy load or experiencing JVM, disk, CPU, or network warnings.
- Whether data has a restorable backup.

For example, a cluster can be green while applications still hit `429` due to write thread pool overload, slow queries from an oversized shard, or an API key lacking permissions. Replica shards do not replace snapshots: if an accidental deletion is replicated to all replicas, the copies are deleted too.

Therefore, health must be evaluated alongside node stats, indexing/search stats, thread pools, logs, alerts, and business checks. Green is a good indicator of shard allocation, not a certification that the entire service has no issues.

## 3. Yellow: Primaries Active but Missing Replicas

Yellow is usually a degraded-redundancy state. Primary shards remain active, so most read and write operations on the index can continue. However, if the node holding a primary fails before the replica is restored, that shard may lose availability until an eligible copy can be promoted or recovered.

### Common Causes

**Insufficient data nodes.** A primary and replica of the same shard cannot be placed on the same node. If an index has one replica but the cluster only has one eligible data node, the replica cannot be allocated. With one replica, each shard requires at least two eligible data nodes; with two replicas, at least three eligible nodes are needed, depending on allocation constraints.

**A node recently left the cluster or is restarting.** A replica may be waiting for the node to return or being allocated to another node. With delayed allocation, Elasticsearch may wait for a period before creating a new replica to avoid unnecessary data copying when the old node is about to return.

**Restricted allocation.** The index or cluster may have `require`, `include`, `exclude`, awareness attributes, or filters leaving the replica with no eligible node to place on.

**Insufficient space or exceeded disk watermark.** A node may be rejected from receiving new shards when disk watermark conditions are not met. Check filesystem space and related allocation decisions.

**Allocation disabled or restricted.** The `cluster.routing.allocation.enable` setting may be `none`, `primaries`, or `new_primaries` from a previous maintenance operation. This setting can leave replicas unallocated.

### Example: Single Data Node Cluster with a Replica

A test cluster has only one data node, yet an index is created with one replica:

```http
PUT products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1
  }
}
```

The primary shard can be placed on the sole node, but the replica cannot reside on the same node. The index will be yellow. In a single-node development environment, you can set replicas to 0 to turn health green:

```http
PUT products/_settings
{
  "number_of_replicas": 0
}
```

This is an appropriate adjustment for a single-node test environment. In production, do not reduce replicas merely to change the health color; add eligible data nodes or fix the allocation cause to restore redundancy.

## 4. Red: Missing Active Primary Shard

Red is more severe than yellow. At least one primary shard is not allocated, so the data belonging to that shard has no active primary to serve it. Other shards may continue working normally, so red does not automatically mean all data in the cluster is lost.

Common causes:

- The node holding the primary shard was lost, and no replica is available to promote.
- Remaining replicas are also unavailable or have not finished recovery.
- The shard cannot be allocated due to disk watermarks, allocation filters, awareness, or disabled allocation.
- Shard recovery failed due to filesystem errors, corruption, hardware failure, or an issue during recovery.
- The cluster lacks nodes or resources to recover the shard under the current configuration.

When a primary node is lost while an active replica remains, Elasticsearch can usually promote the replica to primary. If no valid shard copy can become primary, the shard remains unassigned and the index becomes red.

### Impact on Queries and Writes

Queries against a red index may still return results from active shards. Under default settings, search can return partial results when some shards are unavailable; the response may have `timed_out` or `_shards.failed` greater than 0. Applications should inspect `_shards` and consider `allow_partial_search_results=false` if business requirements prohibit partial-shard results.

Example search request that succeeds only when all required shards respond:

```http
GET products/_search?allow_partial_search_results=false
{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
```

If a primary shard is inactive, write requests routed to that shard may fail. Other shards can continue processing. Inspect the specific request errors rather than inferring from overall health that every API fails.

## 5. Reading Cluster Health via API

The `_cluster/health` API is the starting point for viewing overall status:

```http
GET _cluster/health?pretty
```

The response usually contains key fields:

| Field | Meaning |
|---|---|
| `cluster_name` | Cluster name |
| `status` | `green`, `yellow`, or `red` |
| `number_of_nodes` | Total number of nodes participating in the cluster |
| `number_of_data_nodes` | Number of nodes with a data role |
| `active_primary_shards` | Number of active primary shards |
| `active_shards` | Total number of active primary and replica shards |
| `relocating_shards` | Number of shards currently moving between nodes |
| `initializing_shards` | Number of shards initializing or recovering |
| `unassigned_shards` | Number of unallocated shards |
| `delayed_unassigned_shards` | Number of unassigned shards currently in delayed allocation |
| `number_of_pending_tasks` | Number of pending cluster state tasks |
| `task_max_waiting_in_queue_millis` | Longest wait time for a task in the queue |
| `active_shards_percent_as_number` | Percentage of active shards per configuration |
| `timed_out` | Indicates whether the health request timed out |

Read health at different levels:

```http
# Cluster-wide health
GET _cluster/health

# Health per index
GET _cluster/health?level=indices

# Detailed health down to each shard
GET _cluster/health?level=shards

# Health of a specific index
GET _cluster/health/products?pretty
```

The Health API supports waiting for a condition to be met. For example, waiting for the cluster to become green with no relocating shards:

```http
GET _cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=2m
```

If the wait times out, the response includes `timed_out: true`; that does not by itself alter the cluster state. Inspect the current health fields to see which condition was not met.

## 6. Finding the Index and Shard Causing Bad Status

Cluster-wide health only gives an aggregate view. Use CAT APIs to locate the specific index and shard:

```http
# List indices with red health
GET _cat/indices?v&health=red

# List indices with yellow health
GET _cat/indices?v&health=yellow

# View status of each shard
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason
```

In `_cat/shards` output:

- `p` is a primary shard; `r` is a replica shard.
- `STARTED` indicates the shard is active.
- `UNASSIGNED` indicates the shard has not been allocated.
- `INITIALIZING` indicates the shard is initializing or recovering.
- `RELOCATING` indicates the shard is moving.

If you see an `UNASSIGNED` replica while all primaries are `STARTED`, that is usually the cause of yellow. If a primary is `UNASSIGNED`, the corresponding index is red. Check `unassigned.reason` to see whether the shard became unassigned due to a node leaving, index creation, allocation failure, or another cause.

## 7. Using Allocation Explain to Find the Cause

The Allocation Explain API explains why a shard has not been allocated or why Elasticsearch did not choose a specific node. This is an essential tool before modifying allocation settings or issuing reroute commands.

Example inspecting an unassigned replica shard:

```http
POST _cluster/allocation/explain?include_yes_decisions=true&include_disk_info=true
{
  "index": "products",
  "shard": 0,
  "primary": false
}
```

If you need to inspect a primary shard:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 2,
  "primary": true
}
```

The response provides the shard state, `unassigned_info`, considered nodes, and allocation decider decisions. Common decisions:

| Decision | Meaning | Next step |
|---|---|---|
| `YES` | Node satisfies the allocation condition under evaluation | May be an eligible candidate node |
| `NO` | Node cannot receive the shard due to a specific condition | Read `decider` and `explanation`, fix the cause if appropriate |
| `THROTTLE` | Allocation is temporarily limited or throttled | Wait for recovery or adjust load/limits after evaluation |

Deciders may point to disk thresholds, allocation filtering, awareness, shard limits, same-node restrictions, or disabled allocation. Avoid changing multiple settings at once; fix the exact cause and observe allocation proceeding.

## 8. Yellow Remediation Workflow

When the cluster is yellow, the goal is to restore replicas to return to the desired redundancy level:

1. Check index-level health to identify yellow indices.
2. Use `_cat/shards` to find `UNASSIGNED` replicas and read `unassigned.reason`.
3. Run Allocation Explain with `primary: false` on a representative shard.
4. Check data node count, roles, disk watermarks, allocation filters, awareness, and allocation enable settings.
5. Fix the root cause: restore the node, add data nodes, free disk space, or adjust filters/awareness to match topology.
6. Monitor initializing/relocating shards until replicas are allocated and health reaches green.

Check allocation settings:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
```

If a previous maintenance operation set allocation to `none`, after maintenance finishes you can restore it to `all`:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Do this only after confirming it is the cause and no maintenance workflow still needs allocation disabled. Do not blindly set allocation to `all` if the cluster has other allocation policies that must be preserved.

For single-node learning environments, you can set `number_of_replicas: 0`. For production, restore replicas according to fault-tolerance requirements and place nodes in appropriate fault domains.

## 9. Red Remediation Workflow

Red requires priority because an active primary shard is missing. The first objective is to determine whether a valid replica exists to promote or whether the node holding the primary can be restored.

1. **Determine scope:** check index-level health, find `UNASSIGNED` primaries, and identify affected data/applications.
2. **Check nodes:** confirm whether the node holding the shard was stopped, lost network connectivity, suffered disk failure, or was removed from the cluster.
3. **Check replicas:** if an active replica exists, Elasticsearch can promote it to primary. Monitor recovery and health.
4. **Run Allocation Explain:** determine why the primary has not been allocated and which nodes can receive the shard.
5. **Fix the root cause:** resolve connectivity, disk space, allocation filters, node roles, or hardware errors; then let Elasticsearch allocate/recover the shard.
6. **Verify data:** once the primary is active, verify document counts, business queries, and ingest pipelines affected during the incident window.

If no valid shard copy remains and the original node or storage cannot be recovered, evaluate snapshots or disaster recovery plans. Do not rush to use `allocate_empty_primary` or `allocate_stale_primary` just to turn health green. These commands can accept data loss; use them only after assessing recoverable shard copies, accepting the risk, and following a controlled recovery procedure.

`allocate_stale_primary` can promote an outdated shard copy to primary and discard newer operations absent from that copy. `allocate_empty_primary` creates an empty primary, meaning previous shard data is lost. Both require acknowledging data loss in the reroute API. They are not routine repair operations.

## 10. Continuous Health Monitoring and Alerting

Do not wait for user bug reports to check health. Monitor periodically and alert by impact severity:

- **Yellow alerts:** cluster or index stays yellow longer than expected; unassigned replicas; reduced data node count; prolonged shard recovery.
- **Red alerts:** any critical index turns red or cluster health turns red. This alert requires priority handling.
- **Trend alerts:** abnormal increases in `unassigned_shards`, `initializing_shards`, `relocating_shards`, pending tasks, or disk usage.
- **Application alerts:** searches returning `_shards.failed > 0`, request timeouts, write rejections, bulk item errors, or latency exceeding SLAs even while health remains green.

You can use the Health API in monitoring scripts or Elastic Stack alerting integrations. When configuring conditions, monitor both cluster-level health and critical indices so a less critical index does not mask core service issues, or vice versa.

## 11. Common Misconceptions

| Misconception | Reality |
|---|---|
| Yellow means data is lost | Primaries remain active; the issue is missing replicas and reduced fault tolerance |
| Red means the entire cluster is inaccessible | Only shards missing primaries cannot serve fully; other shards may still operate |
| Green guarantees applications have no errors | Health only reflects shard allocation, not full API, latency, ingest, or security health |
| Adding any node fixes yellow | An eligible data node matching allocation filters/awareness is required |
| Reducing replicas to 0 fixes production yellow | It only changes the redundancy requirement; it does not restore safety copies |
| Rerouting an empty primary to clear red is harmless | It can cause shard data loss; disaster recovery procedures are required |
| Only cluster-level health needs to be checked | You must drill down to indices, shards, and allocation deciders |

## 12. Checklist When Cluster Health Changes

- [ ] Record the health status, start time, and affected indices.
- [ ] Check `number_of_nodes`, `number_of_data_nodes`, active primaries, active shards, and unassigned shards.
- [ ] Inspect index-level health and CAT shards to determine whether a primary or replica is unassigned.
- [ ] Run Allocation Explain before changing allocation settings or rerouting.
- [ ] Check nodes, disk watermarks, network, allocation filters, awareness, and allocation enable settings.
- [ ] Prioritize recovering valid shard copies; do not create an empty primary unless data loss is accepted.
- [ ] After health recovers, verify data, queries, ingest, and replicas against business requirements.
- [ ] Document the root cause and update alerts/runbooks for earlier detection next time.

Green, yellow, and red are signals about Elasticsearch shard allocation and redundancy. Use health to gauge impact severity, CAT APIs to pinpoint the shard, and Allocation Explain to uncover the specific reason. The right fix is to restore allocation conditions and valid shard copies, then verify data and application behavior rather than merely chasing a green health indicator.
