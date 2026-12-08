# Disk Watermarks, Flood-Stage Blocks, and Capacity Management

## 1. Why Does Elasticsearch Need Disk Watermarks?

Elasticsearch stores shards on data nodes. Each node uses the filesystem to hold Lucene segments, translog, metadata, and other operational files. When a filesystem nears capacity, the node may fail to write new segments, fail to finish merges, fail to recover shards, and even disrupt other services sharing the same disk.

Elasticsearch has **disk-based shard allocation** to track free space and coordinate shards. This mechanism uses three primary thresholds:

- **Low watermark:** restricts allocating new shards to a node with high disk usage.
- **High watermark:** requests relocating shards off a node with high disk usage.
- **Flood-stage watermark:** the last line of defense; places an index block to prevent writes to indices that have a shard on a node running out of space.

The default percentage thresholds are typically 85%, 90%, and 95% disk used. These are default thresholds, not disk utilization targets to aim for. Maintain sufficient headroom for ingest, translog, merges, recovery, and background operations.

When a node hits flood stage, Elasticsearch automatically sets a block named **index.blocks.read_only_allow_delete** on every index that has at least one shard on the affected node. Searches can still work, while write/update operations are rejected. The block is automatically cleared when the node's disk usage drops below the high watermark.

This lesson belongs to the **Cluster Administration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects disk allocation deciders, shard relocation, data tiers, index blocks, filesystem capacity, monitoring, capacity planning, ILM, snapshots, and incident resolution procedures.

After this lesson, you will be able to:

1. Explain low, high, and flood-stage watermarks.
2. Distinguish percentage-based thresholds from byte-based thresholds.
3. Understand the role of `max_headroom` and its default values.
4. Identify the node, filesystem, and shards causing disk pressure.
5. Explain why shards cannot relocate even when a node exceeds the high watermark.
6. Understand the `read_only_allow_delete` block and its limitations.
7. Restore write capability by freeing or adding disk capacity.
8. Monitor disk, shard relocation, recovery, and allocation decisions.
9. Build a capacity plan by data tier, replica count, and retention.
10. Avoid actions that worsen disk pressure.
11. Integrate alerts and error handling in Java/Spring applications.
12. Practice checking watermarks using the REST API on a lab cluster.

**Operational principle:** maintain disk headroom before hitting thresholds; when flood stage occurs, free or add disk space so the node drops below the high watermark. Do not disable disk allocation protection merely to bypass write errors.

## 2. The Three Disk Watermark Levels

### 2.1. Default Behavior Table

| Threshold | Default | Elasticsearch behavior | Operational meaning |
|---|---:|---|---|
| Low | 85% used | Does not allocate additional shards to a node above the threshold, except primary shards of new indices | Limits putting more data onto the node |
| High | 90% used | Attempts to relocate shards away from a node above the threshold | Reduces disk usage on the node |
| Flood stage | 95% used | Sets `index.blocks.read_only_allow_delete` on indices with shards on the affected node | Blocks writes to prevent the filesystem from filling up |

The values above are common defaults in current Elasticsearch. A cluster may be configured differently, so read effective settings before analyzing an alert.

### 2.2. Low Watermark

When a node exceeds the low watermark, the disk allocation decider prevents allocating new shards to that node. This prevents the node from continuing to receive shards when disk is nearing the high threshold.

There is an important exception: the low watermark does not prevent a primary shard of a newly created index from being allocated on the node, though replicas of that index may still be blocked from allocation. Thus, a new index may have its primary while replicas stay unassigned due to disk thresholds.

The low watermark does not move existing shards off the node. It primarily stops receiving more shards. Moving shards is triggered by the high watermark.

### 2.3. High Watermark

When disk usage exceeds the high watermark, Elasticsearch attempts to relocate shards off the node. The objective is to bring disk usage below the high watermark.

Movement does not happen instantaneously. Elasticsearch needs to:

- Find an eligible target node in the same data tier.
- Check allocation filtering, awareness, and replica placement.
- Verify the target node has remaining disk headroom.
- Perform shard recovery and transfer data.
- Wait for shards to transition states per the allocation workflow.

Therefore, a node may temporarily remain above the high watermark while relocation is underway.

### 2.4. Flood-Stage Watermark

Flood stage is the final safeguard. When a node crosses this threshold, Elasticsearch sets the `index.blocks.read_only_allow_delete` block on any index with at least one shard on that node.

An index might have its primary shard on a healthy node and a replica shard on a flood-stage node. The entire index is still write-blocked because it has a shard on the node above the threshold.

This block prevents writes from continuing to fill the filesystem. It does not fix the root cause of running out of space. Operators must still free disk space or increase capacity.

### 2.5. Disk Check Timing

Elasticsearch periodically checks disk usage according to `cluster.info.update.interval`, which defaults to 30 seconds. Therefore, alerts and watermark behaviors may appear with a delay relative to when the filesystem crossed the threshold.

Ingest can continue increasing disk usage during this interval. Design headroom and early alerts rather than relying on flood stage as a normal control mechanism.

## 3. Understanding Percent Used vs. Bytes Free

### 3.1. Percentage-Based Watermarks

Percentage values describe the portion of disk already used:

- 85% means 85% used, with roughly 15% free before considering `max_headroom`.
- 90% means 90% used, with roughly 10% free.
- 95% means 95% used, with roughly 5% free.

Example for a 1 TB filesystem:

| Used | Approximate free | Watermark |
|---:|---:|---|
| 80% | 200 GB | Below low |
| 86% | 140 GB | Above low |
| 91% | 90 GB | Above high |
| 96% | 40 GB | Above flood stage |

This table illustrates percentage calculation without `max_headroom`. On large filesystems, `max_headroom` can make the effective threshold differ from a simple percentage calculation.

### 3.2. Byte-Based Watermarks

You can configure thresholds by remaining free space. When using bytes, the comparison direction reverses compared to percentages:

- Low `100gb`: prevents shard allocation when free disk is less than 100 GB.
- High `50gb`: relocates shards when free disk is less than 50 GB.
- Flood stage `20gb`: blocks indices when free disk is less than 20 GB.

With byte thresholds, low must require more free space than high, and high must require more than flood stage.

Example:

~~~json
{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": "100gb",
    "cluster.routing.allocation.disk.watermark.high": "50gb",
    "cluster.routing.allocation.disk.watermark.flood_stage": "20gb"
  }
}
~~~

This is only an example of byte threshold ordering, not a default or universal recommendation.

### 3.3. Do Not Mix Percentages and Bytes

All three settings—low, high, and flood stage—must use the same type:

- All percentage/ratio; or
- All absolute byte values.

Do not configure low as `85%`, high as `50gb`, and flood stage as `95%`. Elasticsearch needs comparable values to validate threshold ordering.

### 3.4. Ratio Values

Percentages can be expressed as ratios:

~~~yaml
cluster.routing.allocation.disk.watermark.low: 0.85
cluster.routing.allocation.disk.watermark.high: 0.90
cluster.routing.allocation.disk.watermark.flood_stage: 0.95
~~~

A ratio of `0.85` equals `85%`. Use a consistent convention in configurations so operators can read them easily.

## 4. max_headroom

### 4.1. Purpose

On very large disks, percentage watermarks can demand excessive free space. For instance, 5% of a 100 TB drive is 5 TB. `max_headroom` caps the maximum free space required under percentage/ratio watermarks.

Example flood stage 95% with `max_headroom` 100 GB:

- 100 GB disk: 95% corresponds to 5 GB free, which is smaller than the 100 GB cap, so it triggers at about 5 GB free.
- 100 TB disk: 95% corresponds to 5 TB free, but `max_headroom` caps the required free space at 100 GB.

`max_headroom` applies only when watermarks use percentages or ratios. It does not apply to absolute byte thresholds.

### 4.2. Default Values

When the corresponding watermark is not explicitly configured, default `max_headroom` values are typically:

| Setting | Default watermark | Default max_headroom |
|---|---:|---:|
| low | 85% | 200 GB |
| high | 90% | 150 GB |
| flood_stage | 95% | 100 GB |
| flood_stage.frozen | 95% | 20 GB |

The frozen flood-stage value applies only to dedicated frozen nodes.

An easily overlooked detail: if you explicitly set a watermark, the corresponding default `max_headroom` no longer applies automatically. If you want a headroom cap, configure it explicitly and calculate it against actual disk size.

### 4.3. Example Reading Effective Settings

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=defaults.cluster.routing.allocation.disk.watermark*,persistent.cluster.routing.allocation.disk.watermark*,transient.cluster.routing.allocation.disk.watermark*
~~~

The response shows values in `defaults`, `persistent`, and `transient`. `persistent`/`transient` override defaults. When debugging, do not just read defaults and assume the cluster is using those thresholds.

### 4.4. Frozen Tier

Dedicated frozen nodes have separate flood-stage settings:

- `cluster.routing.allocation.disk.watermark.flood_stage.frozen`
- `cluster.routing.allocation.disk.watermark.flood_stage.frozen.max_headroom`

The frozen tier has different storage and caching characteristics from normal data tiers. Do not extrapolate frozen thresholds from hot/warm node thresholds. Read effective settings and deployment documentation.

## 5. Disk Allocation Works Alongside Shard Allocation

### 5.1. Low and High Do Not Operate in Isolation

The disk allocation decider is part of shard allocation. A shard moves only if all allocation rules are satisfied.

Other conditions can prevent relocation:

- Target node belongs to the wrong data tier.
- Allocation filtering excludes the target node.
- Forced awareness requires keeping shards across different failure domains.
- Primary and replica of the same shard cannot be placed on the same node.
- Target node lacks disk space.
- Shard recovery is throttled or nodes are overloaded.
- Shard count on the node has reached configured limits.

Therefore, crossing the high watermark does not guarantee shards will immediately leave the node. It asks the allocator to look for valid placements.

### 5.2. Nodes Below the Low Watermark Are Required

If all nodes in the same data tier are above the low watermark, no eligible target node remains to receive new shards. Elasticsearch cannot move shards off a high-disk node by placing them onto a node already above low.

This is why capacity planning must evaluate total capacity per tier and headroom distribution across nodes. Looking solely at cluster-wide total free disk can mask a single tier running out of space.

### 5.3. Data Tiers

With data tiers, Elasticsearch applies allocation filtering to keep shards in the appropriate tier. The disk allocator operates independently within each tier.

Example:

- Hot tier exceeds the high watermark.
- Warm tier still has ample free disk.
- The index has an allocation preference pointing only to the hot tier.

Shards will not automatically move directly to the warm tier if lifecycle/allocation rules do not allow it. Check tier preferences, ILM phases, and node roles.

### 5.4. Do Not Force Equal Disk Percentages at All Costs

Nodes can have different disk usage percentages while the cluster remains balanced in terms of shard size, write load, shard count, and allocation rules. The goal is stable capacity and performance, not making every node have the exact same disk-used percentage.

## 6. Flood-Stage Block and read_only_allow_delete

### 6.1. Automatically Applied Block

When flood stage is exceeded, Elasticsearch automatically sets:

~~~json
{
  "index.blocks.read_only_allow_delete": true
}
~~~

The block applies to indices with shards on the affected node. It can cause indexing, updates, and ingest pipeline document writes to fail.

Example error:

~~~json
{
  "type": "cluster_block_exception",
  "reason": "index [orders-2026.11] blocked by: [TOO_MANY_REQUESTS/12/disk usage exceeded flood-stage watermark, index has read-only-allow-delete block];"
}
~~~

Applications usually receive HTTP 429 for this error. Do not treat it like a normal transient error and retry continuously; retrying only adds pressure while space has not been freed.

### 6.2. What Does the Block Allow?

`read_only_allow_delete` is similar to a write block, except it still permits deleting an entire index to free space.

When this block is enabled:

- Search/reads continue to work.
- Indexing and updates are blocked.
- Deleting individual documents is not allowed because that operation can temporarily grow the index.
- Deleting an entire index is allowed because it frees storage without creating per-document tombstones.

Do not confuse it with `index.blocks.write`, `index.blocks.read_only`, or `index.blocks.read`.

### 6.3. Automatic Block Removal

When disk usage on the affected node drops below the high watermark, Elasticsearch automatically removes the flood-stage block.

If an index has shards across multiple nodes, inspect all relevant nodes. Another node still above the high watermark can keep the index blocked.

Do not manually set or clear this block to bypass the disk allocation decider. Resolve disk pressure first and let Elasticsearch manage the block.

### 6.4. Why Deleting Documents Is Not a Fix at Flood Stage

Deleting documents writes changes to the Lucene index and can temporarily increase disk usage due to tombstones/merges. When `read_only_allow_delete` is active, document delete operations are rejected.

If space must be freed immediately, consider deleting old indices that are no longer needed after verifying retention/snapshots, or adding capacity. Do not send bulk delete-by-query requests hoping to bypass the block.

## 7. Monitoring Disk Usage

### 7.1. CAT Allocation

Common API to check per-node disk usage:

~~~http
GET _cat/allocation?v=true&h=node,shards,disk.percent,disk.used,disk.avail,disk.total,disk.indices
~~~

Columns:

| Column | Meaning |
|---|---|
| `node` | Node name |
| `shards` | Count of primary and replica shards on the node |
| `disk.percent` | Percentage of disk used |
| `disk.used` | Total space reported as used by the OS |
| `disk.avail` | Remaining space usable by Elasticsearch |
| `disk.total` | Total filesystem size |
| `disk.indices` | Size of shard data on the node |

Disk allocation uses available disk reported by the OS. Pay attention to `disk.avail` and `disk.percent`, not just `disk.indices`.

### 7.2. disk.indices Differs from disk.used

`disk.indices` measures only Elasticsearch shard size, excluding translog, unassigned shards, OS files, and other application files. This value can also double-count hard-linked files during certain index operations.

`disk.used` comes from the OS and includes Elasticsearch, translog, unassigned shard data, OS, and other files on the node. `disk.avail` is the free disk usable by Elasticsearch.

Consequently, a node can report high `disk.used` even when total `disk.indices` is much lower. Inspect the filesystem and OS logs when Elasticsearch metrics do not explain consumed space.

### 7.3. CAT Nodes

~~~http
GET _cat/nodes?v=true&h=name,ip,node.role,disk.used_percent,disk.avail,disk.total,cpu,heap.percent
~~~

CAT APIs are suited for operators reading in Kibana Console/terminal. For applications requiring structured data, use the Nodes Info/Stats APIs rather than depending on CAT formatting.

### 7.4. Nodes Stats Filesystem

~~~http
GET _nodes/stats/fs
~~~

This API provides filesystem details by node and data path, including total/free/available space. Use it when a node has multiple data paths or you need to identify which specific filesystem is running low.

### 7.5. Monitoring Shard Relocation

Cluster health:

~~~http
GET _cluster/health
~~~

Watch:

- `relocating_shards`: number of moving shards.
- `initializing_shards`: shards recovering/initializing.
- `unassigned_shards`: unallocated shards.
- `status`: green/yellow/red.

CAT recovery:

~~~http
GET _cat/recovery?v=true&expand_wildcards=all&active_only=true&h=time,tb,bp,top,ty,st,snode,tnode,idx,sh&s=time:desc
~~~

Track bytes recovered, percentage progress, and source/target nodes. Recovery generates network/disk I/O and can impact search and indexing.

### 7.6. Checking Shards on a Node

~~~http
GET _cat/shards?v=true&h=index,shard,prirep,state,store,node
~~~

Use this to identify which shards consume disk on a node exceeding thresholds. Then pick a suitable shard to explain the allocation decision.

### 7.7. Allocation Explain

~~~http
POST _cluster/allocation/explain?include_disk_info=true
Content-Type: application/json

{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

The API explains why a shard is unallocated or why it remains on its current node instead of moving. Inspect deciders such as `disk_threshold`, `filter`, `awareness`, `same_shard`, and node constraints.

### 7.8. Reading Effective Watermark Settings

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true
~~~

To quickly inspect the disk watermark group:

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=*.cluster.routing.allocation.disk.watermark*
~~~

Inspect `defaults`, `persistent`, and `transient` to know actual values. A persistent override can mean the cluster is not using the defaults operators assume.

## 8. Troubleshooting by Priority Order

### 8.1. Step 1: Identify Affected Nodes and Filesystems

Retrieve:

~~~http
GET _cat/allocation?v=true&h=node,disk.percent,disk.used,disk.avail,disk.total,disk.indices,shards
~~~

~~~http
GET _nodes/stats/fs
~~~

Identify which nodes exceed low/high/flood and which data paths have low free space. If a node has multiple data paths, inspect each filesystem.

### 8.2. Step 2: Reduce Space Consumption Rate

If ingest is growing rapidly:

- Lower bulk concurrency in applications.
- Pause non-urgent batch backfills or reindexing.
- Slow ingest via backpressure.
- Pause workloads generating extra data if business allows.
- Check retry loops resending the same payloads repeatedly.

Do not reflexively stop the whole cluster. Throttle the writers creating pressure and keep critical services running.

### 8.3. Step 3: Find the Source of Disk Usage

Examine:

- Old indices past retention that have not been deleted.
- High replica counts multiplying storage.
- Oversized shards or skewed allocation.
- Sudden bulk ingest spikes.
- Translog or merge backlogs.
- Temporary snapshot/restore staging on the filesystem.
- Logs, dumps, or non-Elasticsearch files on the same volume.
- Indices with larger-than-expected stored fields, doc values, or `_source`.
- Concurrent reindex/force merge jobs.

Use index stats and `_cat/indices` to rank indices by size:

~~~http
GET _cat/indices?v=true&s=store.size:desc&h=health,status,index,pri,rep,docs.count,store.size
~~~

Combine with the allocation API to determine which indices reside on affected nodes.

### 8.4. Step 4: Free or Add Capacity

Longer-term options:

1. **Increase node disk:** expand the volume or move to larger disks.
2. **Add data nodes in the same tier:** add capacity so the allocator has relocation targets.
3. **Delete unneeded indices:** verify retention and snapshots before deleting.
4. **Adjust ILM:** roll over earlier, move data to cheaper tiers, or delete on schedule.
5. **Intentionally reduce replicas:** only when availability reduction is understood and a plan exists to restore replicas.
6. **Optimize index footprint:** mappings, `_source`, shard sizes, and duplicate data.

When adding nodes, ensure nodes have matching roles/tiers. Adding a node outside the index's tier will not help that shard relocate.

### 8.5. Step 5: Wait for the Allocator to Move Shards

Monitor:

~~~http
GET _cluster/health
~~~

~~~http
GET _cat/recovery?v=true&active_only=true
~~~

~~~http
GET _cat/allocation?v=true&h=node,shards,disk.percent,disk.avail,disk.total
~~~

If shards do not move, call Allocation Explain. Do not use manual reroute before knowing which allocation decider is rejecting.

### 8.6. Step 6: Verify Flood-Stage Block Removal

Once all relevant nodes drop below the high watermark, Elasticsearch automatically removes `read_only_allow_delete`.

Inspect a specific index:

~~~http
GET orders-2026.11/_settings?filter_path=*.settings.index.blocks.*
~~~

If the block still appears:

- Confirm disk usage across all nodes holding shards of the index.
- Read effective high watermark and `max_headroom`.
- Wait for the disk stats update cycle.
- Check whether nodes are still relocating or another data path exceeds the threshold.
- Read logs and cluster state to confirm whether the block is from flood stage or another operator setting.

Do not manually clear the block while disk still exceeds thresholds. If the block persists after conditions recover, follow the Elastic-supported recovery procedure for your cluster version.

### 8.7. Step 7: Gradually Resume Ingest

Once writes work again:

- Start with small bulk requests.
- Increase concurrency incrementally.
- Monitor disk percent/available.
- Monitor indexing latency and rejected requests.
- Monitor shard relocation/recovery.
- Configure alerts earlier than the low watermark.
- Check growth rate to prevent repeating flood stage.

Do not replay the entire backlog immediately if disk headroom remains tight.

## 9. Actions to Avoid When Fixing Flood Stage

### 9.1. Do Not Disable the Disk Threshold Decider

The setting:

~~~yaml
cluster.routing.allocation.disk.threshold_enabled: false
~~~

disables the disk-based allocation decider. Per current Elasticsearch documentation, doing this also removes existing `read_only_allow_delete` blocks. That does not add disk space to the filesystem; it merely removes protection and allows the cluster to keep writing on an exhausting disk.

Do not use this setting as a quick fix for flood-stage errors.

### 9.2. Do Not Raise Watermarks to Hide Alerts

Raising low/high/flood-stage thresholds forces Elasticsearch to wait until higher disk usage before acting. This can cause a node to run out of disk before shards finish relocating or blocks take effect.

Elastic recommends keeping defaults in most cases. Change them only with a capacity plan, benchmarks, and clear knowledge of remaining free space for merges, recovery, and ingest.

### 9.3. Do Not Bulk-Delete Documents While read_only_allow_delete Is Active

The block allows deleting indices, not individual documents. Delete-by-query is not a path to freeing disk in this state.

If space must be freed immediately, identify unneeded indices and delete whole indices per retention/snapshot policy, or add capacity.

### 9.4. Do Not Force Merge When Disk Is Nearly Full

Force merge can require temporary disk space to write new segments while old segments still exist. Running force merge on a node near flood stage can worsen disk exhaustion.

Force merge is appropriate only for read-only indices and when sufficient disk headroom exists relative to shard size. It is not an emergency tool for a full disk.

### 9.5. Do Not Delete Files Directly Inside the Data Path

Do not use shell commands to delete Lucene segments, translogs, or shard files from the data directory. This corrupts metadata and can make shards unrecoverable.

Use Elasticsearch APIs to manage indices/shards and perform filesystem operations only per official Elastic instructions.

## 10. Capacity Planning

### 10.1. Estimating Data Retention Storage

Calculate per data tier:

- Ingest bytes/day.
- Retention days.
- Growth rate.
- Primary shard storage.
- Replica multiplier.
- Translog and merge overhead.
- Temporary space for recovery/force merge.
- System indices and operational data.
- Headroom before low/high/flood watermarks.

Rough formula:

\[
Storage_{primary} \approx ingest_{daily} \times retention_{days} \times compression\_factor
\]

\[
Storage_{cluster} \approx Storage_{primary} \times (1 + replicas)
\]

This is an estimation model, not a replacement for measuring actual data. The compression factor should be measured from a sample index after ingest and merging.

### 10.2. Calculating Usable Capacity

Suppose a node has a 2 TB disk and an 85% low watermark; utilization must stay below that threshold before factoring `max_headroom`. With default `max_headroom`, the free-space requirement may be capped on large disks.

Do not treat the entire 2 TB as usable index capacity. Reserve space for:

- OS and logs.
- Translog.
- Segment merges.
- Shard recovery.
- Snapshot/restore staging if sharing the filesystem.
- Sudden traffic spikes.
- Headroom required by watermarks.

### 10.3. Replica Multiplier

One primary shard with one replica requires storing two shard copies across two different nodes. Replicas improve fault tolerance and search serving, but consume roughly the same space as the primary.

Do not reduce replicas merely to make disk graphs look better. First evaluate availability requirements, node loss tolerance, and recovery time.

### 10.4. Shard Size and Relocation

Oversized shards make recovery slow and difficult to move when a node exceeds the high watermark. If a node only has 20 GB free but the smallest shard to move is 150 GB, the allocator cannot create enough headroom by moving that shard to a target node lacking space.

Choose shard sizes based on workload, retention, and recovery objectives. Avoid too many tiny shards and avoid oversized shards.

### 10.5. Growth Rate and Time-to-Flood

Do not alert solely on disk percentage. Estimate remaining time before hitting thresholds:

\[
TimeToThreshold \approx \frac{FreeSpace - RequiredHeadroom}{NetGrowthRate}
\]

Where:

- `FreeSpace`: current available space.
- `RequiredHeadroom`: space required by watermark/headroom.
- `NetGrowthRate`: net disk growth rate after accounting for deletes/merges/relocation.

For example, a node has 300 GB free, needs at least 100 GB headroom, and grows at a net rate of 20 GB/hour. Estimated time to threshold is 10 hours. This is a linear forecast; ingest bursts and merges can shift results rapidly.

### 10.6. Autoscaling and Data Lifecycle

Preventive measures:

- Enable autoscaling if the deployment supports it.
- Expand disks before workloads hit thresholds.
- Add nodes in the right data tier.
- Roll over indices by age/size.
- Use ILM to move data off the hot tier.
- Delete expired data past retention.
- Use searchable snapshots or snapshot repositories where appropriate.
- Keep shard sizes and replica counts appropriate.
- Review ingest and storage forecasts periodically.

## 11. Data Tiers, ILM, and Retention

### 11.1. Hot Tier

The hot tier receives writes and typically has a high disk growth rate. Monitor ingest rate, rollover, primary shard size, and replica count. If the hot tier exceeds the high watermark, warm/cold capacity will not automatically receive shards unless index lifecycle transitions the tier.

### 11.2. Warm/Cold Tiers

Less-frequently modified indices can move to warm/cold tiers via ILM. This relieves pressure on the hot tier, while ensuring target tiers still have disk capacity and meet search latency needs.

### 11.3. ILM Delete Phase

Retention policies must delete old indices on schedule. A cluster with retention longer than business requirements accumulates unnecessary data and hits watermarks even at a steady ingest rate.

Check ILM explain and policies to see which phase an index is in. Do not manually delete indices if dependencies exist for snapshots, compliance, or aliases.

### 11.4. Snapshot and Delete Indices

If data must be kept while freeing cluster disk, you can snapshot indices to an appropriate repository and then delete local indices per retention/restore plans.

The snapshot repository must have its own capacity and retention. Deleting an index after snapshotting should only happen after the snapshot succeeds and restore has been verified per policy.

## 12. Watermark Configuration and Settings Management

### 12.1. Read Before Modifying

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=*.cluster.routing.allocation.disk.*
~~~

Inspect:

- `disk.threshold_enabled`.
- `watermark.low`/`high`/`flood_stage`.
- Corresponding `max_headroom`.
- `cluster.info.update.interval`.

### 12.2. Watermark Settings Are Dynamic

Core watermark settings are dynamic cluster settings and can be updated via the Cluster Update Settings API. Illustrative example explicitly setting percentage values:

~~~http
PUT _cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": "85%",
    "cluster.routing.allocation.disk.watermark.low.max_headroom": "200GB",
    "cluster.routing.allocation.disk.watermark.high": "90%",
    "cluster.routing.allocation.disk.watermark.high.max_headroom": "150GB",
    "cluster.routing.allocation.disk.watermark.flood_stage": "95%",
    "cluster.routing.allocation.disk.watermark.flood_stage.max_headroom": "100GB"
  }
}
~~~

This is an example of explicit settings matching common defaults, not a requirement to override defaults. When setting watermarks explicitly, explicitly set `max_headroom` if you want to keep corresponding headroom caps.

### 12.3. Reverting to Defaults

If a cluster has unnecessary persistent overrides, reset each setting to default by setting `null`:

~~~http
PUT _cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": null,
    "cluster.routing.allocation.disk.watermark.low.max_headroom": null,
    "cluster.routing.allocation.disk.watermark.high": null,
    "cluster.routing.allocation.disk.watermark.high.max_headroom": null,
    "cluster.routing.allocation.disk.watermark.flood_stage": null,
    "cluster.routing.allocation.disk.watermark.flood_stage.max_headroom": null
  }
}
~~~

If frozen flood-stage settings were customized, reset them separately per actual config. After resetting, re-read settings with `include_defaults` to confirm.

### 12.4. Avoid Hard-to-Track Transient Overrides

Transient settings exist only in the current cluster state and may disappear after a restart. Persistent settings survive restarts until changed.

For long-term capacity settings, manage them via persistent settings and version control/change management. Avoid leaving transient overrides without an owner or expiration.

## 13. REST Lab: Reading and Interpreting Disk Watermarks

This lab only reads cluster stats and optionally creates a small index. Do not intentionally fill disks or alter real watermarks to trigger a flood-stage event.

### 13.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_disk_watermark_006"
~~~

These values are placeholders. Do not commit API keys or put secrets into URLs/logs. Use an authorized lab cluster.

### 13.2. Read Effective Watermark Settings

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/settings?include_defaults=true&flat_settings=true&filter_path=defaults.cluster.routing.allocation.disk.watermark*,persistent.cluster.routing.allocation.disk.watermark*,transient.cluster.routing.allocation.disk.watermark*" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Record low/high/flood stage and `max_headroom`. If `persistent` or `transient` has values, they may override defaults.

### 13.3. Read Per-Node Space

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/allocation?v=true&h=node,shards,disk.percent,disk.used,disk.avail,disk.total,disk.indices" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Sort nodes by `disk.avail` to find nodes with low remaining space. Compare `disk.used` and `disk.indices` to spot non-shard disk usage.

### 13.4. Read Filesystems by Data Path

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/fs?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If a node has multiple data paths, identify which filesystem is nearing thresholds. Do not combine free space across volumes if Elasticsearch checks them separately.

### 13.5. Check Relocation

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/health?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/recovery?v=true&active_only=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Record `relocating_shards`, `initializing_shards`, and recovery progress. If no relocation happens even though a node exceeds the high watermark, move to Allocation Explain.

### 13.6. Explain a Specific Shard

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_cluster/allocation/explain?include_disk_info=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": "orders-2026.11",
    "shard": 0,
    "primary": false
  }'
~~~

Replace index/shard with actual values from `_cat/shards`. Read decisions and node-level disk information. This API may require appropriate cluster privileges.

### 13.7. Create a Small Lab Index (Optional)

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" },
        "message": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  }'
~~~

Setting replicas to 0 is only for a single-node lab. Production requires replicas per availability requirements.

### 13.8. Write and Inspect the Lab Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_doc?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "event_id": "evt-001",
    "message": "disk watermark lab event",
    "created_at": "2026-11-29T10:00:00Z"
  }'
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/indices/$INDEX?v=true&h=health,status,index,pri,rep,docs.count,store.size" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This lab verifies access, mappings, and how to read disk usage. It does not trigger a flood-stage event and does not alter cluster watermarks.

### 13.9. View Index Blocks

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?filter_path=*.settings.index.blocks.*" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If the index has no blocks, the response may omit `blocks` fields. Do not manually set `read_only_allow_delete` to simulate flood stage on a shared cluster.

### 13.10. Clean Up the Lab Index

Delete only the index you created and no longer need:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire lab index. Do not run it on business or shared indices.

## 14. Java and Spring Data Elasticsearch Integration

### 14.1. Applications Must Classify Flood-Stage Errors

When Elasticsearch rejects writes due to a flood-stage block, the response may be HTTP 429 with `cluster_block_exception`. Applications should distinguish this error from 429 due to thread pool rejection or rate limiting at another layer.

Handling steps in a service:

1. Log index, operation, HTTP status, and Elasticsearch error type.
2. Classify `cluster_block_exception` with reason containing flood-stage/`read-only-allow-delete`.
3. Stop immediate retries for the same request.
4. Route events to a retry queue with backoff or dead-letter flow per business requirements.
5. Alert operations with the index and timestamp.
6. Retry only after the cluster has restored write capability.

Do not automatically alter index settings or clear index blocks from a business service.

### 14.2. Java API Client

Illustrative example catching the error from the Java API Client:

~~~java
try {
    client.index(request);
} catch (ElasticsearchException ex) {
    String errorType = ex.response().error().type();
    String reason = ex.response().error().reason();

    if ("cluster_block_exception".equals(errorType)
            && reason != null
            && reason.contains("read-only-allow-delete")) {
        // Stop tight retries; alert and route into a controlled retry flow.
        throw new StorageCapacityBlockedException(reason, ex);
    }

    throw ex;
}
~~~

This is illustrative code. Exception/response structure may differ by client version; verify against your API and preserve the root cause.

### 14.3. Spring Data Elasticsearch

With Spring Data Elasticsearch:

- Repository/`ElasticsearchOperations` may throw exceptions wrapped from the Elasticsearch Java API Client.
- Inspect root cause and structured error type rather than only matching message strings.
- Separate retry policies for transient errors and capacity/flood-stage errors.
- Do not retry synchronously in a tight loop on request threads.
- Monitor bulk item errors individually because a bulk request can have both succeeded and failed items.

### 14.4. Backpressure and Retry Queues

When a flood-stage block occurs, producers should apply backpressure:

- Slow down event intake if possible.
- Pause consumers or lower concurrency.
- Store payloads in a durable queue.
- Apply exponential backoff with jitter.
- Cap retry duration and alert as backlog grows.
- Replay in small batches after the cluster recovers.

Do not replay the entire backlog as soon as the block is cleared. Disk headroom may still be tight and quickly hit high/flood stage again.

### 14.5. Authorization

Business services should only have write privileges on required indices. Privileges for cluster settings, allocation, and index deletion belong to a separate operational role.

Separating privileges prevents applications from arbitrarily:

- Raising watermarks.
- Disabling disk thresholds.
- Clearing blocks.
- Deleting indices.
- Changing replica counts.

## 15. Dashboards and Alerting

### 15.1. Metrics to Monitor

| Group | Metric | Purpose |
|---|---|---|
| Disk | `disk.percent` | Alert on usage percentage |
| Disk | `disk.avail` | Actual headroom |
| Disk | `disk.total` | Node capacity |
| Shard | shards per node | Spot skewed distribution |
| Allocation | `relocating_shards` | Track shard movement |
| Recovery | bytes recovered / percent | Track recovery progress |
| Index | store size by index | Identify fast-growing indices |
| Cluster | `unassigned_shards` | Detect allocation problems |
| Application | 429 `cluster_block_exception` | Detect flood-stage write blocks |
| Ingest | indexing rate | Estimate disk growth rate |

### 15.2. Multi-Tier Alerting

Do not wait for flood stage to trigger alerts:

- Warning before low watermark to inspect growth rate.
- Critical when a node crosses low or time-to-high is low.
- Page/on-call when a node exceeds high and relocation is not progressing.
- Emergency when flood stage or write blocks appear.

Internal alert thresholds can be placed earlier than Elasticsearch watermarks, such as 70%, 80%, and 85%, depending on workload and growth rate. These are organization-chosen alert thresholds, not Elasticsearch's default watermarks.

### 15.3. Trend Tracking

A single snapshot of disk percentage does not tell how soon a node will fill up. Store time series to compute:

- Hourly/daily disk growth rate.
- Ingest rate.
- Shard relocation speed.
- Average recovery duration.
- Time remaining until low/high/flood.
- Replica ratio and retention.

Alerting on time-to-flood gives operations time to add capacity before writes are blocked.

### 15.4. Stack Monitoring and AutoOps

Depending on deployment type, use Stack Monitoring, a metrics pipeline, or AutoOps. For self-managed clusters, enable monitoring metrics/logs to track disk and allocation. For Elastic Cloud, use built-in dashboards/alerts where available.

Ensure alerts still work if Kibana or system indices are impacted by a flood-stage block. For severe incidents, maintain an alerting path external to the cluster.

## 16. Real-World Scenarios

### 16.1. One Hot Node Exceeds the High Watermark

Scenario:

- Hot node A is at 92% used.
- Hot node B is at 65% used.
- Both belong to the same tier and can receive shards.
- Allocation rules do not forbid relocation.

Resolution:

1. Check shards on node A.
2. Monitor `relocating_shards` and recovery.
3. Read Allocation Explain if shards do not move.
4. Evaluate recovery throughput and node B's disk headroom.
5. Watch node A drop below the high watermark.

No watermark changes are needed if the allocator can move shards automatically.

### 16.2. All Hot Nodes Exceed the Low Watermark

Scenario:

- Hot A is at 88%.
- Hot B is at 87%.
- Hot C is at 89%.
- Warm tier has free space, but indices require the hot tier.

No hot node is eligible to receive new shards under the low watermark. The allocator cannot reduce disk usage by relocating within this tier.

Resolution:

- Expand hot tier disks or add hot nodes.
- Tune ILM so older data transitions tiers on schedule.
- Delete indices past retention.
- Temporarily throttle ingest/backfills.
- Check whether allocation filtering is overly restrictive.

### 16.3. Flood Stage on a Node Holding a Replica

Scenario:

- Primary shard sits on node A.
- Replica shard sits on node B.
- Node B exceeds flood stage.

The index is write-blocked even though the primary sits on healthy node A, because the index has a shard on node B. Free disk space or move shards so node B drops below the high watermark; the block will then clear automatically.

### 16.4. OS Disk Full While disk.indices Is Small

Scenario:

- `disk.indices` reports 300 GB.
- `disk.used` reports 900 GB on a 1 TB volume.
- `disk.percent` is 90%.

Possible causes include logs, translogs, snapshot staging, non-Elasticsearch files, or other data on the same filesystem. Inspect the filesystem/OS and data paths. Do not assume Elasticsearch shard data is the sole consumer.

### 16.5. Adding a Node Does Not Trigger Shard Movement

Possible causes:

- The new node belongs to a different tier.
- Allocation filters prevent indices from reaching the new node.
- Awareness requires a different failure domain.
- The new node lacks sufficient disk space.
- Replica/primary placement is invalid.
- Recovery is throttled.
- Indices have custom routing/allocation settings.

Use Allocation Explain and check node roles/tiers before increasing recovery concurrency.

### 16.6. Flood Stage Repeats After Block Removal

Common causes:

- Ingest continues outpacing capacity.
- Backlog is replayed too quickly.
- ILM retention fails to delete/move data.
- Replica count is too high.
- Shard placement is skewed.
- Disk volumes are too small.
- Alerting only triggers at flood stage.

Address growth rate and capacity, not just clearing the block.

## 17. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Replica not allocated | Node exceeds low watermark | Check `disk.avail` and tier capacity |
| Primary of new index still allocated | Low watermark has an exception for new primaries | Check replica allocation and high watermark |
| Shards do not leave node above high | No eligible target node or allocation rules block | Run Allocation Explain |
| Node remains above high during recovery | Relocation not yet finished | Monitor CAT recovery and free space |
| Index becomes read-only | Flood-stage watermark exceeded on a node holding a shard | Free/add disk and wait for automatic unblock |
| Document deletion rejected | `read_only_allow_delete` forbids document deletion | Delete unneeded indices or add capacity |
| Deleting index does not free disk as fast as expected | Filesystem still holds other shard copies/segment refs or OS not updated yet | Check disk stats, nodes, and other indices |
| `disk.indices` low while `disk.used` high | OS/translog/logs/other files consuming space | Check filesystem and data paths |
| `max_headroom` not behaving as expected | Watermark overridden, so default headroom no longer applies | Configure `max_headroom` explicitly |
| Watermark setting rejected | Mixing percentages with bytes or invalid ordering | Use uniform unit type and check order |
| Adding node does not help relocation | Node in wrong tier or blocked by allocation filter | Check roles, tiers, and Allocation Explain |
| Block does not clear automatically | Another involved node remains above high or effective settings differ from expectations | Check all nodes holding shards of the index |
| Repeated HTTP 429 on retries | Application uncontrollably retrying flood-stage block | Stop tight retries, apply backpressure and queue |
| Force merge makes disk fuller | Merge requires temporary space | Do not force merge when headroom is low |
| Disabling disk threshold puts cluster at risk | Removes protection without adding disk | Restore protection and add capacity |

### 17.1. Short Diagnostic Procedure

1. Read effective watermarks and `max_headroom`.
2. Identify nodes/filesystems exceeding thresholds.
3. Check `disk.avail`, `disk.used`, and `disk.indices`.
4. Identify shards/indices on the node.
5. Check relocating/recovery status.
6. Run Allocation Explain if shards are not moving.
7. Throttle ingest/backfills if disk is growing fast.
8. Delete expired indices or add capacity.
9. Wait for disk to fall below high watermark.
10. Verify automatic block removal.
11. Resume ingest in small batches.
12. Adjust alerts/capacity to prevent recurrence.

## 18. Disk Watermark Management Checklist

- [ ] Read effective low/high/flood-stage settings.
- [ ] Understood that percentage watermarks measure disk used.
- [ ] Understood that byte thresholds measure disk free.
- [ ] Did not mix percentage and byte values.
- [ ] Checked `max_headroom` when using percentages/ratios.
- [ ] Checked frozen flood-stage settings if a frozen tier exists.
- [ ] Confirmed nodes below low watermark exist in each tier receiving shards.
- [ ] Checked `disk.avail` and `disk.used` per node.
- [ ] Distinguished `disk.indices` from `disk.used`.
- [ ] Checked multiple filesystems/data paths if nodes have multiple volumes.
- [ ] Configured alerts ahead of low/high/flood stage.
- [ ] Tracked time-to-flood based on growth rate.
- [ ] Monitored `relocating_shards` and recovery progress.
- [ ] Used Allocation Explain when shards do not move.
- [ ] Configured and monitored ILM/retention.
- [ ] Sized replica counts to match availability requirements.
- [ ] Built a capacity plan accounting for ingest bursts, merges, and recovery.
- [ ] Implemented application backpressure and retry policies.
- [ ] Avoided tight retries on flood-stage blocks.
- [ ] Avoided bulk document deletes while `read_only_allow_delete` is active.
- [ ] Avoided disabling the disk threshold decider to clear blocks.
- [ ] Avoided raising watermarks without capacity calculations.
- [ ] Avoided force merging when disk is nearly full.
- [ ] Avoided deleting files directly inside Elasticsearch data paths.
- [ ] Waited for Elasticsearch to automatically clear blocks once below high watermark.
- [ ] Validated the write path with small batches before resuming full ingest speed.

## 19. Self-Check Questions

1. What operational problem do disk watermarks solve?
2. What action does the low watermark prevent?
3. Why can a primary shard of a new index still be allocated when a node exceeds low?
4. What action does the high watermark trigger?
5. How does flood stage differ from the high watermark?
6. Why can an index be blocked even if only a replica shard sits on a flood-stage node?
7. Which operations does `read_only_allow_delete` allow?
8. Why are document deletes rejected when this block is active?
9. When does Elasticsearch automatically remove the block?
10. What quantities do percentage watermarks and byte watermarks measure?
11. Why can percentage and byte values not be mixed?
12. What does `max_headroom` cap?
13. Why does default `max_headroom` no longer apply when the corresponding watermark is overridden?
14. Why can every node in a tier exceeding low stall relocation?
15. How can allocation filtering and forced awareness block shard movement?
16. How does `disk.indices` differ from `disk.used`?
17. When should the Nodes Stats FS API be used?
18. How do you use Allocation Explain to diagnose shard relocation?
19. Why does adding a data node in the wrong tier not resolve disk pressure?
20. Design a flood-stage block handling flow without tight retries.
21. Calculate time-to-flood from free space and net growth rate.
22. Design alert tiers ahead of low/high/flood.
23. Why can force merge worsen disk pressure?
24. Build a capacity plan factoring in replicas, retention, merges, and recovery.
25. When can an index be deleted to free disk, and what must be verified beforehand?

## 20. Official References

- [Elasticsearch — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): disk-based allocation, low/high/flood-stage, `max_headroom`, byte thresholds, and allocation rules.
- [Elasticsearch — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): default behavior, flood-stage block, monitoring, relocation, and remediation.
- [Elasticsearch — Index blocks](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-block): `read_only_allow_delete`, read-only/write blocks, and permitted operations.
- [Elasticsearch — CAT allocation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-allocation): `disk.percent`, `disk.used`, `disk.avail`, `disk.total`, and `disk.indices`.
- [Elasticsearch — Nodes Stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): filesystem stats by node/data path.
- [Elasticsearch — Cluster allocation explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): explaining shard allocation decisions.
- [Elasticsearch — CAT recovery API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-recovery): tracking shard recovery and relocation.
- [Elasticsearch — Increase capacity of data nodes](https://www.elastic.co/docs/troubleshoot/elasticsearch/increase-capacity-data-node): estimating and adding data tier capacity.
- [Elasticsearch — Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage): optimizing index footprint and storage usage.

**Remember:** Low prevents receiving new shards, high triggers relocation, and flood stage sets `read_only_allow_delete` to block writes. With percentage watermarks, `max_headroom` caps the free-space requirement; with byte watermarks, values specify free disk space. Check `disk.avail`, node/tier placement, and allocation decisions, free or add capacity, and let Elasticsearch automatically clear the block once below the high watermark.
