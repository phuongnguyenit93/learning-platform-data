# Handling Read-Only Indices, Disk Watermarks, and Unassigned Shards

This lesson belongs to the **Observability and Troubleshooting** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches using Elasticsearch to index, run full-text search, and analyze document data—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers shard administration, query optimization, security, backups, and connecting Java or Spring Data Elasticsearch.

When Elasticsearch runs short on disk space, the system progressively stops allocating new shards, relocates shards off full nodes, and blocks writes to indices to protect data. Operators typically observe indices switching to read-only, `yellow` or `red` cluster health, unassigned replicas, prolonged recovery, and rejected indexing requests. These symptoms are interrelated yet require diagnosing their exact root causes.

This lesson explains disk watermarks, flood-stage blocking, how to identify why shards are unassigned, and the procedure to restore write capability while preserving data integrity.

## Objectives

After this lesson, you will be able to:

- Explain the low, high, and flood-stage disk watermarks.
- Distinguish percentage-of-used-space thresholds from free-space thresholds in bytes.
- Distinguish flood-stage `index.blocks.read_only_allow_delete` blocks from manually applied read-only blocks.
- Inspect capacity across nodes, data paths, shards, and data tiers.
- Use Allocation Explain to pinpoint the decider preventing shard assignment.
- Handle unassigned primaries and replicas based on risk level.
- Restore write capability after resolving disk pressure.
- Build alerts and prevention workflows for recurring disk watermark incidents.

## 1. Understanding Disk Watermarks

Elasticsearch monitors filesystem space on data nodes to decide whether shards can be allocated onto a node. These thresholds are called disk watermarks.

There are three main levels:

| Watermark | Role | Typical Behavior |
|---|---|---|
| Low | Reserves headroom when allocating shards | Restricts assigning additional shards to nodes exceeding the threshold |
| High | Reduces load on nearly full nodes | Attempts to relocate shards off nodes exceeding the threshold |
| Flood stage | Protects nodes from running completely out of space | Applies `read_only_allow_delete` block to indices with shards on the breaching node |

Watermarks are evaluated per node and per filesystem holding shard data. Cluster-wide total free space does not prove the cluster can still allocate shards. One node can be full while peer nodes still have plenty of space.

### 1.1. Percentage Used vs. Free Bytes

Watermarks can be configured as percentages or byte sizes. These two representations mean opposite things:

- Percentage values represent **used** disk space. For example, `85%` means 85% of the filesystem is used and roughly 15% remains free.
- Byte values represent **free** remaining space. For example, `50gb` means 50 GB must stay free; when available space drops below this value, the watermark is breached.

Do not misread `50gb` as 50 GB used. With percentages, higher numbers mean fuller nodes. With free bytes, higher numbers enforce stricter headroom requirements.

All watermarks within a configuration must use a consistent unit type: either percentage or byte. Never mix percentages and bytes across low, high, and flood-stage settings. With percentage thresholds, `max_headroom` can cap the maximum free space required on very large filesystems. This mechanism does not apply in the same way to byte thresholds.

### 1.2. Default Values and Versions

Common defaults across many Elasticsearch versions are low 85%, high 90%, and flood stage 95%, though effective values depend on version, data tier, and operator overrides. Some versions also apply default `max_headroom` caps to percentage thresholds.

Do not rely on defaults remembered from a different version. Read the effective configuration on your cluster:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Inspect these settings:

- `cluster.routing.allocation.disk.threshold_enabled`
- `cluster.routing.allocation.disk.watermark.low`
- `cluster.routing.allocation.disk.watermark.high`
- `cluster.routing.allocation.disk.watermark.flood_stage`
- Corresponding `max_headroom` settings if supported by your version.

If a setting appears in `persistent` or `transient`, it is an override. The `defaults` section shows the running version's built-in defaults.

### 1.3. Low Watermark Mechanism

The low watermark prevents Elasticsearch from allocating more shards onto nodes that already use too much space. The goal is preserving headroom for indexing, merges, and recovery.

Once a node crosses the low watermark, new shards are generally not allocated to it. Exceptions exist for certain newly created primary shards; therefore, do not assume the low watermark blocks every single allocation type.

If remaining nodes lack sufficient space or fail allocation eligibility, shards may remain `unassigned` even while the cluster has aggregate free space.

### 1.4. High Watermark Mechanism

The high watermark triggers relocating shards away from nodes whose used disk exceeds the threshold. Elasticsearch searches for target nodes satisfying allocation, data tier, awareness, and disk watermark conditions.

If no eligible destination node exists, shards may remain on the node breaching the high watermark. Adding nodes helps only when the new nodes hold the right data roles, have enough disk space, and pass all allocation rules.

### 1.5. Flood-Stage Mechanism

When a node's filesystem exceeds the flood-stage watermark, Elasticsearch applies `index.blocks.read_only_allow_delete` to indices with at least one shard allocated on that node. This prevents write operations from exhausting the filesystem completely.

This block permits deleting indices or documents to help reclaim space, while normal write operations are rejected. Applications may receive errors during index, update, or bulk write calls.

Once disk usage drops below the high watermark, Elasticsearch can automatically clear blocks applied by the flood stage. If usage remains above thresholds, blocks may be reapplied. Removing the block before freeing space usually causes the error to return immediately.

## 2. Recognizing a Read-Only Index

### 2.1. Common Symptoms

An index blocked by flood stage can manifest through:

- Index or bulk requests returning write-blocked errors.
- Responses stating the index is read-only or `read-only-allow-delete`.
- Index settings showing `blocks.read_only_allow_delete: true`.
- One or more data nodes exceeding the flood-stage watermark.
- Shard allocation or recovery struggling due to low disk space.
- Cluster health shifting to `yellow` or `red` if shards cannot be allocated.

Not every read-only index is caused by disk watermarks. Blocks can be applied manually, by automation, during maintenance procedures, or by another policy. Inspect index settings and disk state before clearing blocks.

### 2.2. Checking Blocks on an Index

Read index settings:

```http
GET /orders-*/_settings?filter_path=*.settings.index.blocks.*
```

Or inspect a specific index:

```http
GET /orders-2026.11.29/_settings
```

Blocks to distinguish:

| Setting | Meaning |
|---|---|
| `index.blocks.write` | Blocks write operations |
| `index.blocks.read_only` | Puts the index into read-only mode |
| `index.blocks.read_only_allow_delete` | Blocks normal writes while allowing deletes to aid low-disk recovery |
| `index.blocks.metadata` | Blocks index metadata changes |

If `read_only_allow_delete` is enabled, verify disk watermarks and operational history before removing it. If `read_only` or `write` was set by an administrator or automation, identify who placed the block and confirm its purpose.

### 2.3. Distinguishing Automatic vs. Manual Blocks

A block appearing alongside a node breaching flood stage usually stems from the disk threshold monitor. However, seeing `true` alone does not prove who applied it.

Diagnostic procedure:

1. Check block settings on the index.
2. Check disk space across every data node and data path.
3. Inspect Elasticsearch logs around the time the block appeared.
4. Read cluster settings and configuration change history if available.
5. Check automation, ILM, or administrative actions that may have applied a block.
6. Remove the block only after identifying the cause and resolving the triggering condition.

## 3. Measuring Storage by Node and Shard

### 3.1. Viewing Space Allocation per Node

CAT Allocation provides an overview of shard counts and disk usage per node:

```http
GET /_cat/allocation?v
```

View specific node disk fields:

```http
GET /_cat/nodes?v&h=name,roles,disk.total,disk.used,disk.avail,disk.used_percent
```

If one node has a much higher utilization ratio than peers, inspect the shards consuming space and check allocation rules. A cluster with abundant free space on the cold tier can still hit flood stage on the hot tier if data cannot transition between tiers under current configuration.

### 3.2. Checking Filesystem Statistics

Nodes Stats reports filesystem capacity as observed by Elasticsearch:

```http
GET /_nodes/stats/fs
```

To include index and shard activity:

```http
GET /_nodes/stats/fs,indices
```

Cross-check these metrics against OS or infrastructure monitoring tools. Discrepancies can come from shared filesystems, multiple data paths, log files, or non-Elasticsearch data stored on the same volume.

Never look only at total server disk space. Identify the exact filesystem backing the Elasticsearch data path and which nodes share that filesystem.

### 3.3. Finding Large or Skewed Shards

List shards for an index:

```http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,docs,store,node,unassigned.reason
```

List the largest shards cluster-wide:

```http
GET /_cat/shards?v&s=store:desc&h=index,shard,prirep,state,store,node
```

If an index has an abnormally large shard, check routing, document sizes, retention, and how the primary shard count was chosen. One oversized shard can push its host node past watermarks even while other nodes remain spacious.

### 3.4. Checking Recovery and Pending Tasks

```http
GET /_cat/recovery?v
GET /_cluster/pending_tasks
GET /_cluster/health?level=shards
```

Recovery can consume substantial disk I/O and network bandwidth. During troubleshooting, monitor active recoveries, which shards are moving, and whether destination nodes have enough space to finish.

## 4. Handling Read-Only Indices Caused by Flood Stage

The safe workflow consists of freeing or expanding disk space, waiting for watermarks to be satisfied, and then verifying and clearing any leftover blocks.

### Step 1: Identify the Breaching Node

Use CAT Allocation, CAT Nodes, and Node Stats to locate the full node or filesystem. Identify which shards on that node belong to blocked indices.

Do not rely on aggregate cluster free space. Pinpoint the exact node and data path triggering flood stage.

### Step 2: Prevent Disk Usage from Growing Further

Depending on workload, temporarily:

- Slow down bulk indexing or pause non-essential batch jobs.
- Pause ingest sources generating abnormal data spikes.
- Reduce concurrency of reindex or update-by-query jobs.
- Pause tasks creating high-growth indices.
- Check for abnormally growing logs, translogs, or OS files.

The goal is stopping nodes from sinking deeper into exhaustion while preparing capacity.

### Step 3: Free or Add Disk Capacity

Common options:

- Expand the volume or filesystem on data nodes.
- Add data nodes with matching roles and tier attributes.
- Delete indices past retention after confirming they are no longer needed and backups exist if required.
- Adjust ILM to roll over and delete data per policy.
- Move workloads or shards to a tier with space and matching allocation rules.

Deleting individual documents does not immediately return filesystem space. Lucene marks documents as deleted and space is reclaimed only after appropriate merges. Running force merge on an index short on disk requires temporary extra space and can make the situation worse.

Closing an index is also not a reliable way to free disk space: shard data stays on the filesystem. Delete indices only after confirming the data scope is cleared for removal.

### Step 4: Wait for Disk Usage to Drop Below High Watermark

After expanding or freeing space, recheck:

```http
GET /_cat/allocation?v
GET /_cat/nodes?v&h=name,disk.used_percent,disk.avail,disk.total
GET /_cluster/health
```

Wait for the disk threshold monitor to refresh metrics and for Elasticsearch to finish necessary relocations. Do not immediately clear blocks while nodes remain above the high watermark.

### Step 5: Verify and Clear Any Remaining Blocks

If disk usage is below the high watermark yet an index remains blocked, check settings and confirm the remaining block is indeed a flood-stage block.

Reset the block on a specific index or verified index scope:

```http
PUT /orders-2026.11.29/_settings
{
  "index.blocks.read_only_allow_delete": null
}
```

If many inventoried indices must be unblocked together, use narrow patterns and confirm the index list before sending the request. Avoid overly broad wildcards when you do not know which indices were blocked for other reasons.

Do not blindly set all blocks to `false`. Doing so could lift an intentional write restriction.

### Step 6: Verify Writes and Monitor

Inspect settings:

```http
GET /orders-2026.11.29/_settings?filter_path=*.settings.index.blocks.*
```

Run a controlled write check on a test index or through the appropriate business flow. Monitor bulk rejections, disk usage, allocation, and cluster health after resuming ingest.

If the block reappears, a node is still above flood stage or another node holding that index has disk pressure. Return to identifying breaching nodes and fixing capacity rather than repeatedly resetting the setting.

## 5. Unassigned Shards

A shard is `unassigned` when Elasticsearch cannot place a shard copy onto an eligible node. Unassigned shards are not always critical errors, though an unassigned primary can make that index's data unavailable.

### 5.1. Distinguishing Primary and Replica

- **Unassigned primary:** the main shard is unallocated. The index can turn `red` if no valid copy remains to recover from.
- **Unassigned replica:** the primary remains active, yet one or more copies are unallocated. Cluster health is usually `yellow`.
- **Replicas cannot share a node with their primary:** if the cluster lacks enough eligible nodes, replicas stay unassigned. This commonly happens in single-data-node test clusters.

Check status:

```http
GET /_cat/shards?v&h=index,shard,prirep,state,unassigned.reason,node
GET /_cluster/health?level=shards
```

The `unassigned.reason` column categorizes the event leading to unassigned state—such as a node leaving the cluster, new index creation, replica addition, or cancelled allocation.

### 5.2. Common Causes

| Cause | Symptom | Remedy |
|---|---|---|
| Disk watermark | Target nodes lack free space | Resolve disk pressure or add nodes |
| Insufficient data nodes | Replica cannot sit on same node as primary | Add suitable nodes or adjust replica count per SLA |
| Allocation filter | Nodes fail `include`/`exclude`/`require` | Check index and cluster allocation filters |
| Mismatched data tier | Nodes lack required role/tier | Add nodes in right tier or adjust tier preference |
| Shard awareness | Zone/rack awareness unsatisfied | Restore topology or review awareness policy |
| Allocation disabled | Cluster setting restricts allocation | Restore setting per runbook |
| Shard limit exceeded | Node cannot accept more shards | Adjust shard count or capacity within limits |
| Allocation failure | Shard repeatedly errors during initialization | Read failure details and fix cause before retrying |
| Node recently left cluster | Replica allocation delayed | Wait for delayed allocation or confirm permanent node loss |

### 5.3. Using Allocation Explain

Allocation Explain is the primary tool for learning why a shard cannot be assigned. Example checking replica shard 0 of `orders`:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

For a primary shard:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": true
}
```

Read:

- `can_allocate`: whether allocation can proceed.
- `allocate_explanation`: high-level explanation.
- `node_allocation_decisions`: decisions for each candidate node.
- `deciders`: individual checks allowing or denying allocation.

Deciders may cite disk thresholds, same shard, filters, awareness, data tiers, shard limits, or allocation settings. Address the rejected condition instead of guessing and running repeated reroutes.

### 5.4. Checking Allocation Settings

Read cluster settings:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Inspect relevant settings:

- `cluster.routing.allocation.enable`
- `cluster.routing.rebalance.enable`
- `cluster.routing.allocation.include.*`
- `cluster.routing.allocation.exclude.*`
- `cluster.routing.allocation.require.*`
- `cluster.routing.allocation.disk.*`
- `cluster.max_shards_per_node` if present in your version and configuration.

Also inspect index-level allocation settings:

```http
GET /orders/_settings?filter_path=*.settings.index.routing.*
```

An allocation filter set at the index level can prevent shards from landing on a node even when that node has ample disk space. Check both persistent/transient cluster settings and index settings.

## 6. Resolving Unassigned Shards by Root Cause

### 6.1. Unassigned Due to Disk Watermark

If Allocation Explain shows the disk threshold decider rejecting nodes, address disk space first. Expand volumes, add data nodes in the right tier, or remove indices past retention. Then monitor relocations and rerun Allocation Explain.

Do not lower watermarks just to force shard allocation. That can drive nodes to disk exhaustion and cause a cluster-wide outage.

### 6.2. Unassigned Replica Due to Insufficient Nodes

A primary shard and its replica cannot reside on the same node. If a cluster has only one data node, replicas stay unassigned regardless of free disk space.

If production requires node fault tolerance, add data nodes and ensure replicas can land in distinct failure domains. Lower replica counts only if the SLA permits and equivalent data protection exists.

### 6.3. Unassigned Due to Allocation Filter or Data Tier

Check:

- Does the index have `index.routing.allocation.require.*` or `include`/`exclude` settings?
- Does the cluster have `cluster.routing.allocation.require/include/exclude` settings?
- Does the index's `index.routing.allocation.include._tier_preference` match available nodes?
- Do nodes hold the data role needed for that tier?
- Do awareness attributes such as `zone` or `rack` have enough distinct values in current topology?

If a filter requires a zone with no remaining nodes, shards cannot allocate. Adjust filters only after confirming availability requirements and failure-domain policies.

### 6.4. Unassigned Because Allocation Is Disabled

`cluster.routing.allocation.enable` accepts values such as:

- `all`: permits all shard allocations.
- `primaries`: permits primary shards only.
- `new_primaries`: permits newly created primary shards only.
- `none`: disables allocation.

Rolling restart or maintenance procedures may temporarily alter this setting. If maintenance finished without restoring the setting, shards remain unassigned.

Restore the value matching cluster policy, for example:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Execute this only after confirming disabled allocation is the root cause and no active maintenance requires holding that setting.

### 6.5. Unassigned After Allocation Failure

If a shard fails repeatedly, read failure details using Allocation Explain. Fix filesystem, corruption, plugin, mapping, or resource errors before requesting retries.

Once the underlying issue is fixed, ask Elasticsearch to retry failed shard allocations:

```http
POST /_cluster/reroute?retry_failed=true
```

This request does not fix root causes. If the error persists, the shard will fail again.

### 6.6. Primary Without a Valid Shard Copy

This situation carries high data-loss risk. If no valid in-sync shard copy exists, Elasticsearch cannot automatically recover the primary from a missing or invalid replica.

Before considering manual recovery actions:

1. Check whether the former node can return and supply its shard copy.
2. Check the latest snapshot and restore feasibility.
3. Check upstream data sources or cross-cluster copies if available.
4. Clearly define acceptable data loss with the system owner.
5. Choose a controlled recovery path and document the decision.

Commands allocating a stale primary or empty primary can lose data. An empty primary creates a blank shard and discards old data; a stale primary can pick an older copy and lose newer writes. Never use them as quick fixes for a `red` cluster.

## 7. End-to-End Incident Workflow

When a cluster faces disk watermarks and unassigned shards simultaneously, proceed in this order:

1. **Assess severity:** check cluster health, affected indices, unassigned primaries/replicas, and application write errors.
2. **Locate full nodes:** use CAT Allocation, CAT Nodes, and Node Stats to find filesystems breaching watermarks.
3. **Locate involved shards:** list shards on full nodes, shard sizes, and blocked indices.
4. **Read Allocation Explain:** confirm whether disk thresholds or another decider blocks allocation.
5. **Halt abnormal growth:** throttle ingest, bulk, reindex, or jobs rapidly filling disk.
6. **Restore capacity:** expand volumes, add data nodes in the right tier, or delete verified expired indices.
7. **Monitor relocation and recovery:** wait for disk usage to drop and shards to allocate.
8. **Clear remaining read-only blocks:** only after nodes drop below the high watermark and blocks are confirmed to be flood-stage.
9. **Verify primaries/replicas:** check cluster health, shard states, replica counts, and write capability.
10. **Reopen traffic gradually:** ramp ingest while watching disk usage and write errors.
11. **Record post-incident notes:** root cause, growth driver, recovery time, any at-risk data, and preventive actions.

Decision flowchart:

```mermaid
flowchart TD
    A["Index writes blocked or shard unassigned"] --> B["Check disk usage on every data node"]
    B --> C{"Node exceeds flood stage?"}
    C -->|Yes| D["Flood-stage read_only_allow_delete"]
    D --> E["Throttle ingest and add / free disk space"]
    E --> F["Disk usage drops below high watermark"]
    F --> G["Verify and clear remaining blocks"]
    C -->|No| H["Allocation Explain"]
    H --> I{"Which decider rejects?"}
    I -->|Disk threshold| E
    I -->|Filter / tier / awareness| J["Fix topology or allocation rules"]
    I -->|Replica lacks nodes| K["Add suitable nodes or review replicas"]
    I -->|Allocation failure| L["Fix root cause then retry"]
    I -->|Primary has no valid copy| M["Recover from shard copy or snapshot"]
    G --> N["Verify shards and test writes"]
    J --> N
    K --> N
    L --> N
    M --> N
```

## 8. Actions That Make Incidents Worse

- **Only clearing the read-only block:** if disk stays above flood stage, the block is reapplied and writes continue failing.
- **Disabling disk threshold allocation:** Elasticsearch can keep assigning shards to nearly full nodes, risking complete filesystem exhaustion.
- **Lowering watermarks excessively:** nodes may accept shards without enough headroom for merges and recovery.
- **Deleting documents expecting instant disk relief:** Lucene generally reclaims disk space only after merges.
- **Force merging on a full node:** merging requires temporary disk and I/O, worsening severe space shortages.
- **Closing indices to free space:** shard data remains on disk.
- **Deleting indices without checking retention or snapshots:** can destroy required data.
- **Repeatedly retrying allocation:** as long as deciders reject, retries solve nothing.
- **Arbitrarily allocating an empty primary:** wipes older shard data.
- **Looking only at total cluster free space:** individual nodes or tiers can still breach watermarks.

## 9. Preventing Recurring Disk Watermarks

### 9.1. Monitoring by Node and Data Tier

Dashboards should include:

| Group | Metrics |
|---|---|
| Disk | Total, used, available, and used percent per node/data path |
| Shard | Shard size, shards per node, unassigned, and relocations |
| Cluster | Health, pending tasks, allocation decisions |
| Index | Primary store, total store, document count, deleted docs |
| Ingest | Documents/bytes per minute, bulk rejections, index growth rate |
| Recovery | Recovery duration, bytes recovered, network and disk speed |
| Lifecycle | Index age, rollover, retention, index count per tier |

Set alerts ahead of the low watermark to leave time for action. Alerts should factor in growth rate, not just current thresholds.

### 9.2. Forecasting Time Remaining

Estimate time to capacity threshold:

```text
time_to_threshold =
    (available_bytes - reserved_headroom_bytes)
    / disk_growth_bytes_per_second
```

This is a linear estimate. Adjust for peak days, merges, reindexing, recoveries, and retention changes. When growth fluctuates heavily, use rolling averages and peak-load scenarios.

### 9.3. Managing Index Lifecycles

Use ILM or data stream lifecycles to:

- Roll over indices by age or primary shard size.
- Transition indices to tiers suited to access frequency.
- Delete data past retention per business requirements.
- Retain snapshots under an independent backup policy.

Retention is the long-term control for growth. Never wait until flood stage to decide which data can be deleted.

### 9.4. Capacity and Shard Planning

When planning:

- Calculate primary and replica storage sizes across the retention period.
- Reserve headroom for segment merges, translogs, recovery, and relocation.
- Choose primary shard counts to avoid oversized or overly tiny shards.
- Distribute shards across nodes, zones, and data tiers.
- Ensure destination nodes have enough disk to accept shards if a peer breaches the high watermark.
- Monitor volume growth and OS alerts.

Adding nodes without matching data roles or allocation filters will not help shards leave full nodes. Capacity plans must verify destination node eligibility.

## 10. Hands-On Exercise

Create a test cluster with at least two data nodes. Ingest data into an index with primaries and replicas to observe allocation.

1. Check effective watermarks using the Cluster Settings API.
2. Read per-node disk usage with CAT Allocation and Node Stats.
3. Inspect shard allocation and identify primaries/replicas on each node.
4. In a controlled lab environment, generate disk pressure to observe low, high, and flood-stage behavior. Never fill production disks.
5. Observe the index block applied once a node crosses flood stage.
6. Free or expand capacity and observe the block clear automatically after disk drops below the high watermark.
7. Create an unassigned replica scenario by using a single-data-node cluster or a test topology configuration.
8. Run Allocation Explain to identify the rejecting decider.
9. Restore the node/topology or settings and monitor shard recovery.
10. Record the time from disk remediation until the index accepts writes and the cluster reaches its target state.

Discussion questions:

- Why does hitting the low watermark not immediately turn an index read-only?
- When using byte watermarks, do numbers represent used space or free space?
- Why does clearing `index.blocks.read_only_allow_delete` before freeing disk fail to resolve the incident?
- Why can a shard remain unassigned even when the cluster has plenty of total free space?
- Is an unassigned replica in a single-node cluster always a data corruption error?
- How does Allocation Explain distinguish disk pressure from allocation filters?
- Why can force merging worsen a disk watermark incident?
- When should you restore from a snapshot instead of allocating a stale or empty primary?

## 11. Checklist for Read-Only Indices and Unassigned Shards

- [ ] Confirmed whether the index block came from flood stage or another source.
- [ ] Checked disk usage across every node and data path.
- [ ] Read effective watermarks and verified percentage vs. byte units.
- [ ] Identified nodes breaching low, high, or flood-stage watermarks.
- [ ] Checked large shards and shards residing on full nodes.
- [ ] Ran Allocation Explain for unassigned shards.
- [ ] Checked allocation filters, data tiers, awareness, and shard limits.
- [ ] Verified cluster allocation is not unexpectedly disabled.
- [ ] Throttled workloads causing abnormal disk growth.
- [ ] Expanded or freed disk per retention and backup policies.
- [ ] Waited for disk usage to drop below the high watermark.
- [ ] Verified and cleared leftover blocks within the exact target scope.
- [ ] Confirmed primary/replica allocation and tested writes.
- [ ] Monitored disk, recovery, and alerts after resuming ingest.

Read-only indices and unassigned shards typically signal that Elasticsearch is protecting the cluster or cannot find nodes satisfying allocation rules. Measure space at the node level, read allocation decisions, and resolve root causes before altering settings. When capacity, topology, and lifecycle are managed properly, clusters recover write capability and shard allocation without risking uncontrolled data loss.
