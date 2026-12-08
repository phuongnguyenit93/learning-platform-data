# Shrink, Split, Clone, and Execution Prerequisites

The number of primary shards for an Elasticsearch index is set at index creation time. Once an index holds data, you cannot directly change its primary shard count by updating settings. When you need to reduce shards to save resources, increase shards to distribute load, or create an independent copy of the same data, Elasticsearch provides three operations: **shrink**, **split**, and **clone**.

All three operations create a new target index from a source index. They preserve the source's documents and mappings and can inherit most index settings. The difference lies in the target index's primary shard count and shard allocation constraints. Therefore, before running any of them, clarify the objective, verify routing and allocation, block writes on the source, and verify the target index before cutting applications over.

## 1. Distinguishing the three operations

| Operation | Primary shard change | Common purpose | Key specific prerequisites |
|---|---|---|---|
| Shrink | Decreases shard count | Consolidate old indices with many small shards into fewer shards | Source primary shards must reside on the same node; target shard count must be a factor of source shard count |
| Split | Increases shard count | Create an index with more shards to spread data and load | Target shard count must align with `index.number_of_routing_shards` and be a multiple of source shard count |
| Clone | Keeps shard count unchanged | Create an independent index with the same shard layout, e.g., to change certain settings or serve another purpose | Primary shard count stays identical; source must still be read-only and healthy |

For example, an index with 12 primary shards can shrink to 6, 4, 3, 2, or 1 shard. An index with 2 primary shards and `number_of_routing_shards` equal to 8 can split to 4 or 8 shards. Cloning that index retains 2 primary shards.

These operations do not replace Reindex. Shrink, Split, and Clone copy existing data with the existing mapping structure; if you need to change field types, analyzers, document structure, or filter/transform documents, create a new index and use Reindex or an appropriate ingest pipeline.

## 2. General prerequisites before execution

Before running shrink, split, or clone, verify the following conditions:

1. **Source index no longer accepts writes.** Set `index.blocks.write` to `true` to prevent new writes while creating the target index. For indices receiving continuous writes, roll over or switch writers to another index before locking the source.
2. **Cluster and shards are stable.** Check cluster health, confirm primary shards are active, and ensure no unexpected recoveries or relocations are occurring. These operations typically require `green` health on the source; resolve `unassigned` shards before proceeding.
3. **Target index does not already exist.** The target name must be a valid, unused index name.
4. **Sufficient disk space and processing capacity.** Elasticsearch can hard-link existing segments if filesystem conditions allow. If hard links cannot be used, data must be copied, increasing required disk space and I/O.
5. **Check allocation and routing.** Shrink requires co-locating source primary shards on a single node. Split is constrained by the routing shards defined when the source was created. Clone preserves the primary shard count.
6. **Plan alias cutover and recovery.** Keep the source index for verification or rollback until the target index and application behavior are confirmed.

You can start with these inspection APIs:

```http
GET _cluster/health/orders-logs-000001?wait_for_status=green&timeout=5m
GET _cat/indices/orders-logs-000001?v
GET _cat/shards/orders-logs-000001?v
GET orders-logs-000001/_settings?flat_settings=true&include_defaults=true
```

In the output, examine primary shard count, replicas, individual shard states, `index.number_of_routing_shards`, allocation settings, and active write blocks. Do not proceed solely because the creation API returned `acknowledged: true`; wait for target shards to initialize and check their status.

## 3. Shrink: reducing primary shard count

Shrink creates a new index with fewer primary shards than the source index. It suits stabilized data with few or no writes, such as last week's logs or rolled-over historical data. Reducing shards lowers shard management overhead, though each target shard will hold more data.

### Shrink-specific prerequisites

- The source index must be read-only.
- Source index health must be `green` at execution time.
- All primary shards of the source must be allocated on the **same node**. Replicas cannot reside on the same node as their corresponding primaries; you can temporarily reduce replicas to 0 during preparation and reconfigure replicas on the target index afterward.
- The target primary shard count must be smaller than the source count and must evenly divide the source shard count. For instance, 12 can shrink to 6, 4, 3, 2, or 1; 12 cannot shrink directly to 5.
- The node hosting the primary shards must have sufficient disk space and resources to build the target index.

### Execution procedure

Suppose `orders-logs-000001` has 12 primary shards and we want to shrink it to 2 primary shards. First block writes and reduce replicas so primary shards can be consolidated onto one node:

```http
PUT orders-logs-000001/_settings
{
  "index.blocks.write": true,
  "index.number_of_replicas": 0,
  "index.routing.allocation.require._name": "es-data-02"
}
```

`es-data-02` is an example node name; replace it with an actual node having sufficient capacity. The allocation setting forces source shards onto the chosen node. Monitor until all primary shards reside on that node and the index returns to `green`:

```http
GET _cat/shards/orders-logs-000001?v
GET _cluster/health/orders-logs-000001?wait_for_status=green&timeout=10m
```

Once conditions are satisfied, call the Shrink API:

```http
POST orders-logs-000001/_shrink/orders-logs-000001-shrunk
{
  "settings": {
    "index.number_of_shards": 2,
    "index.number_of_replicas": 0,
    "index.codec": "best_compression"
  }
}
```

The target index is created on the node hosting the source primary shards. After completion, clear the allocation constraint on the target index and restore the desired replica count:

```http
PUT orders-logs-000001-shrunk/_settings
{
  "index.routing.allocation.require._name": null,
  "index.number_of_replicas": 1
}
```

Wait for replicas to allocate and verify `green` health on the target index. If you intend to resume writing to the target index, check its `index.blocks.write` setting and remove the write block once ready to switch writers. Keep the source read-only for cross-checking during acceptance validation.

In multi-node environments, check disk capacity, disk watermarks, and allocation constraints beforehand. If the target node lacks space or shards cannot move to the chosen node, Shrink will wait or fail. Reducing replicas is purely preparatory; restore appropriate replica levels once the target index allocates normally.

## 4. Split: increasing primary shard count

Split creates a target index with more primary shards than the source index. This helps when an index starts with few shards and query traffic or data volume later grows. Split cannot increase shards arbitrarily: split capacity is bounded by `index.number_of_routing_shards` on the source index.

### Planning routing shards

`index.number_of_routing_shards` defines the routing space the index can use for future splits. This setting must be defined at index creation; it cannot be increased arbitrarily after the index exists.

Example creating an index with 2 primary shards and 8 routing shards:

```http
PUT orders-events-000001
{
  "settings": {
    "index.number_of_shards": 2,
    "index.number_of_routing_shards": 8,
    "index.number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" }
    }
  }
}
```

With this configuration, the index can split from 2 up to 4 or 8 primary shards. The target shard count must be a multiple of the source primary shard count and a valid factor of `number_of_routing_shards`. If sufficient routing shards were not planned up front, the index may not be able to split to the desired shard count; in that case, consider Reindex into a new index created with suitable routing.

### Executing Split

Ensure the source index receives no writes and the cluster is stable:

```http
PUT orders-events-000001/_settings
{
  "index.blocks.write": true
}

GET _cluster/health/orders-events-000001?wait_for_status=green&timeout=5m
```

Then split into 4 primary shards:

```http
POST orders-events-000001/_split/orders-events-000001-split
{
  "settings": {
    "index.number_of_shards": 4,
    "index.number_of_replicas": 1
  }
}
```

Wait for target shards to initialize, then verify cluster health, mappings, settings, and document count. If the target index inherits a write block, clear it only after confirming the split completed and preparing the writer cutover.

Split improves shard distribution and parallelizes certain operations, though it does not guarantee faster performance for every query. Too many shards increase heap, metadata, and cluster management overhead. Size shard counts based on data volume, shard size, throughput, node count, and query patterns.

## 5. Clone: creating an index copy with the same shard count

Clone creates a new index with the same primary shard count and data as the source. Use it when you need an independent index without changing shard count—for example, testing different index settings, changing codec on older data, or producing a copy for testing without mutating the active index.

Key prerequisites:

- The source index must be read-only and the cluster healthy.
- Source primary shards must be active for cloning to proceed.
- The target index name must not exist.
- The target index retains the source's primary shard count; permitted settings such as replica count or codec can be overridden.

Example cloning an index:

```http
PUT orders-events-000001/_settings
{
  "index.blocks.write": true
}

POST orders-events-000001/_clone/orders-events-000001-copy
{
  "settings": {
    "index.number_of_replicas": 0,
    "index.codec": "best_compression"
  }
}
```

After cloning, verify shard status and target index settings. If bringing the target index into query service, configure replicas and aliases appropriately. Clone creates an independent index within the same cluster; it is not a snapshot backup and does not protect data against whole-cluster or storage failure. Use Snapshot and Restore for backups and recovery.

## 6. Choosing the right operation

| Need | Choice | Example |
|---|---|---|
| Historical index has 12 shards that are each too small, want to reduce overhead | Shrink | 12 primary shards down to 2 or 1 |
| Index has 2 shards with 8 routing shards reserved, need wider distribution | Split | 2 primary shards up to 4 or 8 |
| Need an independent index with the same shard count and documents | Clone | 4 primary shards copied to a new index still having 4 shards |
| Need to change mappings, analyzers, or transform documents | Reindex | Create a new index with new mappings/pipeline and transfer data |
| Need a recoverable backup if the cluster fails | Snapshot and Restore | Take a snapshot to a repository external to the cluster |

Shrink, Split, and Clone all require creating a new target index. They do not change the source index's shard count in place. When switching applications to the target index, aliases help minimize disruption.

## 7. Switching over via alias after verification

Suppose the application reads and writes through the alias `orders-logs-current` pointing to the source index. Once the target index has its shards, mappings, and data verified, switch the alias in a single `_aliases` request:

```http
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-logs-000001",
        "alias": "orders-logs-current"
      }
    },
    {
      "add": {
        "index": "orders-logs-000001-shrunk",
        "alias": "orders-logs-current",
        "is_write_index": true
      }
    }
  ]
}
```

Alias updates are applied atomically by Elasticsearch: clients never observe an intermediate state where the alias was removed but not yet re-added. Before switching, verify existing aliases, especially if the alias targets multiple indices or handles both reads and writes.

After switching the alias:

1. Confirm the alias points to the target index and `is_write_index` matches the write model.
2. Check the target index's write block; remove the block if it needs to accept writes.
3. Run representative queries and compare document counts, mappings, search results, and latency.
4. Monitor write errors, bulk rejections, shard allocation, and node disk usage.
5. Retain the source index for the agreed rollback window. If the target index has accepted new writes, account for syncing those changes before reverting the alias.

Do not delete the source index immediately after alias cutover. Delete it only after confirming data, applications, and retention policies are satisfied.

## 8. Combining Shrink with Index Lifecycle Management

Shrink is commonly useful in the warm phase of an index lifecycle: data has rolled over, writes are minimal, and the high shard count from the hot phase is no longer needed. Index Lifecycle Management (ILM) can automate shrink once an index meets phase criteria. For example, a policy that enters warm 7 days after rollover, shrinks to one primary shard, and deletes after 30 days:

```http
PUT _ilm/policy/orders-logs-lifecycle
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

This policy is illustrative; attach it to the corresponding index template or data stream template and tune thresholds for ingest rate, shard size, node resources, and retention needs. Warm phase `min_age` is measured from rollover time under ILM mechanics. ILM coordinates the steps required for shrink, but eligible nodes, sufficient disk, and valid allocation conditions are still required.

For data streams, rollover creates a new backing index for ongoing writes. Older backing indices can move through the warm phase and be shrunk by policy. This keeps the active write index's shard count tuned to ingest throughput while optimizing historical indices for storage and queries.

## 9. Common errors and troubleshooting

| Symptom | Common cause | Diagnostic steps |
|---|---|---|
| Shrink does not start or waits on allocation | Source primary shards are not on the same node | Check `_cat/shards`, `index.routing.allocation.require._name`, and chosen node |
| Shrink reports invalid target shard count | Source shard count is not divisible by target or target is not smaller | Recalculate valid factor before calling the API |
| Split fails due to shard count | Target is not a multiple of source or violates `number_of_routing_shards` | Read source settings and compute valid target count; if routing shards are insufficient, consider Reindex |
| API rejects operation because index is writable | Write block not enabled or active writers still writing | Stop/switch writers, then set `index.blocks.write: true` |
| Target index is not `green` | Replicas unallocated, allocation constrained, or insufficient resources | Check `_cluster/health`, `_cat/shards`, and allocation explain API |
| Creating target index runs out of disk or is slow | Hard links unavailable, segments must be copied, or node lacks I/O/disk | Check filesystem, disk watermarks, free space, and node load |
| Application sees no data after cutover | Alias points to wrong index, wrong write index, or querying old index name | Check `_cat/aliases`, mappings, timestamps, and query via alias |

When diagnosing why a shard fails to allocate, use Allocation Explain:

```http
POST _cluster/allocation/explain
{
  "index": "orders-logs-000001-shrunk",
  "shard": 0,
  "primary": true
}
```

This API returns why the shard cannot be allocated and the related allocation decisions. Combine the result with cluster health, disk watermarks, and node configuration to determine the next corrective step.

## 10. Pre-production checklist

- [ ] Clearly defined objective: reduce shards, increase shards, or copy with identical shard count.
- [ ] Checked source primary shard count, replicas, and `number_of_routing_shards`.
- [ ] Confirmed valid target shard count rules for Shrink or Split.
- [ ] Rolled over or switched writers, then enabled write block on source.
- [ ] Cluster health and primary shards meet prerequisites; for Shrink, primary shards are co-located on one node.
- [ ] Nodes have sufficient disk, I/O, and resources; no unexpected allocation constraints.
- [ ] Waited for target index recovery to finish; verified mappings, settings, document count, and representative queries.
- [ ] Prepared alias cutover, write index, and rollback plan.
- [ ] Retained source index until acceptance verification and rollback window complete.

Choosing the right operation upfront prevents creating an unsuitable target index. Shrink optimizes older data, Split handles planned shard expansion via routing shards, and Clone produces an independent copy with the same shard count. In all cases, treat allocation conditions, write blocks, and target index verification as mandatory parts of the operational procedure.
