# Estimating Index, Replica, Snapshot Storage, and Growth

This lesson belongs to the **Indexing and Storage Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

When designing an Elasticsearch cluster, the required disk space does not equal the total size of input JSON payloads. Lucene builds inverted indexes, doc values, stored fields, and auxiliary structures; replicas store additional shard copies; segment merges and recovery need temporary free space; snapshots have their own storage behavior in a repository. Simply multiplying raw source data size by the number of replicas makes it easy to under-provision storage or allocate space in the wrong place.

This lesson builds a practical method for measuring actual storage usage, forecasting growth across retention, sizing replica storage, planning snapshots, and verifying allocation feasibility on each node.

## Objectives

After this lesson, you will be able to:

- Distinguish source data size, primary index size, total shard copy footprint, and snapshot repository usage.
- Measure an index's storage expansion ratio using representative sample data.
- Estimate primary, replica, and total cluster storage across a retention window.
- Calculate shard counts and average size per shard for allocation planning.
- Forecast snapshot repository size based on incremental behavior and retention.
- Monitor growth rates, recognize disk pressure, and adjust retention or capacity.

## 1. Distinguishing Storage Types

Before calculating, identify what each measured figure represents.

| Component | Meaning | Used in Planning |
|---|---|---|
| Source data | JSON or payload size before Elasticsearch indexes it | Estimating incoming data volume |
| Primary store | Size of primary shards after Lucene stores the data | Estimating the logical footprint of the index |
| Replica store | Size of replica shards | Calculating extra capacity for high availability |
| Live index store | Total size of allocated primaries and replicas | Calculating disk demand for actively served data |
| Snapshot repository | Segments and metadata referenced by snapshots in backup storage | Sizing backup capacity and retention |
| Node disk usage | Indexes, translogs, metadata, logs, temporary files, and other filesystem data | Checking real operational viability |

### 1.1. Why is an index often larger or smaller than input JSON?

Primary index size depends on mappings and query requirements:

- **Inverted index:** stores term-to-document mappings for text search. Analyzers, token counts, token lengths, and word repetition affect footprint.
- **Doc values:** columnar structures for sorting, aggregations, and efficient field access. The number of fields with doc values and their cardinality affect size.
- **Stored fields and `_source`:** hold content needed to return or reconstruct documents. `_source` is typically stored compressed; compressed size does not equal raw JSON size.
- **Norms, term vectors, and auxiliary structures:** can increase footprint if enabled in mappings.
- **Vector fields:** vector embeddings can consume substantial storage; dimensionality, data type, and vector search structures strongly affect footprint.
- **Nested documents:** a single source document can generate multiple internal Lucene documents, inflating the indexed document count.

Consequently, there is no universal multiplier for every index. An index with long text, many doc-value fields, nested objects, or vectors will have a very different ratio from an index storing a few simple attributes.

Furthermore, updates and deletes create new documents or mark old documents as deleted within segments. Disk usage does not necessarily drop immediately on deletion; old data is reclaimed during subsequent merges.

### 1.2. Primary store vs. total store

For an index with fully allocated replicas:

- `pri.store.size` represents the size of primary shards.
- `store.size` represents the total size of shard copies, including both primaries and replicas.

For instance, an index with a 100 GB primary store and one replica per primary has a total store of roughly 200 GB once replicas are allocated. If replicas are unassigned, the actual total store may be lower than projected.

Do not multiply by replicas a second time if the figure in use is already `store.size`. Always verify whether a metric reports primary store or total store before applying a replica factor.

## 2. Measuring the Storage Expansion Ratio with Sample Data

The most reliable method is creating a test index with production-like mappings, analyzers, pipelines, and settings, then loading a representative sample dataset.

Measure the source payload size before sending and the primary store after the index settles. You can define an expansion ratio:

```text
index_amplification =
    primary_store_bytes / source_payload_bytes
```

For example, if 10 GB of source JSON yields 14 GB of primary store, the measured ratio is 1.4. For data with the same distribution, this ratio can produce a preliminary forecast.

To make the measurement meaningful:

1. Choose a sample whose field ratios, text lengths, cardinality, nested objects, and vectors match production data.
2. Use the exact planned mappings, analyzers, ingest pipelines, codecs, and storage options.
3. Ingest enough data so document varieties and shards exhibit representative distribution.
4. Measure primary store after indexing and merges have relatively stabilized.
5. Repeat measurements whenever schemas, pipelines, embedding models, or text analysis change.

Do not extrapolate from a handful of tiny documents to a massive dataset. A sample missing vectors or high-cardinality fields can severely underpredict real-world storage.

### APIs for measuring index size

View primary and total shard copy sizes:

```http
GET /_cat/indices/catalog?v&h=index,docs.count,pri.store.size,store.size
```

View detailed store statistics:

```http
GET /catalog/_stats/store,docs
```

In the Index Stats API response, note:

- `primaries.store.size_in_bytes`: size of primary shards.
- `total.store.size_in_bytes`: size of primary and replica shards.
- `primaries.docs.count`: document count on primary shards.
- `primaries.docs.deleted`: documents marked deleted that may not yet have been reclaimed by merges.

When computing the storage expansion ratio, use the primary store to avoid double-counting replicas.

## 3. Formulas for Estimating Live Index Storage

Define variables:

- `N_d`: new documents per day.
- `B_s`: average payload size of one source document.
- `A`: measured storage expansion ratio from primary store.
- `T`: retention days.
- `R`: replicas per primary.

Daily source payload volume:

```text
D_source/day = N_d * B_s
```

Daily primary index growth:

```text
D_primary/day = N_d * B_s * A
```

If data is retained for `T` days and the ingest rate is relatively steady:

```text
D_primary ~= D_primary/day * T
```

Total shard copy footprint required for live indexes:

```text
D_live ~= D_primary * (1 + R)
```

The `(1+R)` factor applies only to live index data once shard copies are allocated. It does not represent snapshot repository size.

If ingest rates vary by day, sum daily volumes instead of relying on a single average:

```text
D_primary ~= sum(D_primary/day[d]) for d = 1..T
```

For existing indexes, add the current footprint to projected growth over the planning horizon. When retention expires older data, the model must reflect both retained data and data removed via lifecycle policies.

### 3.1. From live index footprint to provisioned disk capacity

Never provision disk space strictly equal to `D_live`. Nodes also require room for:

- Translogs and metadata files.
- Segment merges, where new segment data may be written before old segments are reclaimed.
- Shard recovery and relocation during node restarts or cluster rebalancing.
- Logs, OS files, and other workloads sharing the filesystem.
- Sudden growth spikes and sample measurement error.

You can use a target disk utilization `U` for preliminary capacity planning:

```text
D_provisioned >= D_live / U
```

`U` is a target disk utilization ratio chosen by operations—kept below thresholds that trigger shard allocation pressure while leaving headroom for merges and recovery. This is a planning assumption, not an Elasticsearch default constant.

Disk watermarks are evaluated per node. A cluster with plenty of aggregate free space can still run into trouble if one node or data tier fills up. Therefore, after cluster-wide calculations, check shard distribution and available space per node.

## 4. Worked Calculation Example

Suppose a catalog system has these metrics:

| Parameter | Assumed Value |
|---|---:|
| New documents per day | 2,000,000 |
| Average payload | 1.5 KB |
| Measured primary store per day | 4.2 GB |
| Expansion ratio (A) | 1.4 |
| Retention | 30 days |
| Replicas (R) | 1 |
| Target disk utilization (U) | 70% |

Daily source payload is approximately:

```text
2,000,000 * 1.5 KB ~= 3 GB
```

Primary store grows by 4.2 GB/day based on sample measurement. Over 30 days:

```text
D_primary = 4.2 * 30 = 126 GB
```

With one replica:

```text
D_live = 126 * (1 + 1) = 252 GB
```

At a 70% target disk utilization assumption:

```text
D_provisioned >= 252 / 0.70 = 360 GB
```

The 360 GB figure is an illustrative total data-node capacity assuming even distribution. In real deployments, add or isolate OS, log, and other workload footprints, and verify each node has enough space for allocated shards and recovery.

If replicas increase to 2, projected live index store becomes:

```text
126 * (1 + 2) = 378 GB
```

If replicas are temporarily set to 0, primary store stays around 126 GB, though the index lacks redundant copies during that window. Reducing replicas does not shrink primary size and does not eliminate the disk space needed when restoring replicas later.

These numbers are illustrative examples. Replace the 1.4 ratio and 70% target with actual measurements and capacity policies.

## 5. Estimating Shard Count and Size per Shard

Once you have a primary store forecast, divide by the primary shard count to estimate average shard size:

```text
D_primary_shard ~= D_primary / P
```

Where `P` is the number of primary shards.

For example, a 126 GB primary store across 6 primary shards yields an average of about 21 GB per shard. This is only an average; routing skew or uneven document sizes can make one shard considerably larger.

When selecting the primary shard count, weigh:

- Size per shard and post-failure recovery duration.
- Number of nodes available to hold primaries and replicas.
- Indexing and search parallelism.
- Total shard count the cluster must manage.
- Future growth and topology changes.

Too many small shards inflate metadata, heap, and cluster management overhead. Too few large shards can throttle parallelism or drag out recovery. There is no single optimal shard size for every workload; benchmark with real hardware, queries, and recovery targets.

Primary shard count is usually fixed at index creation. For continuously growing indexes, configure rollover to create a new backing index when an age or primary shard size threshold is reached. With data streams, rollover and ILM bound backing index sizes and manage data lifecycles.

Example creating an index with six primary shards and one replica:

```http
PUT /catalog-000001
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "price": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

For existing indexes, replica count can be changed dynamically:

```http
PUT /catalog-000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Changing replicas can trigger shard allocation and recovery, so account for the resulting time and I/O overhead.

## 6. Estimating Snapshot Storage

A snapshot is an Elasticsearch-level backup stored in a registered snapshot repository. A snapshot is not a direct file copy of a node's data directory.

Elasticsearch uses a segment-level incremental mechanism:

- The first snapshot writes the segments needed for the captured index state.
- Subsequent snapshots can reference segments already present in the repository.
- Only new segments or segments absent from the repository need to be uploaded.
- Old segments are freed from the repository only when no remaining snapshots reference them and metadata cleanup completes.

Therefore, total repository usage depends on newly created segments, merges, data churn, retained snapshot counts, and retention duration. Do not multiply live index size by snapshot count to forecast backups. Nor should you assume each snapshot stores only that day's new documents: merges can produce new segments containing substantial existing data.

Snapshots store the index data needed to restore; they do not add replica shards inside the running cluster. On restore, Elasticsearch allocates primaries and replicas according to the restored index's settings and current cluster topology.

### 6.1. Repository forecasting model

An approximate planning model:

```text
D_repo ~= D_initial_snapshot
       + sum(D_new_segments_retained)
       + D_metadata
```

Where:

- `D_initial_snapshot` is the actual size of the first snapshot.
- `D_new_segments_retained` is the size of new segments referenced by snapshots still within retention.
- `D_metadata` is repository metadata and overhead.

This is a forecasting model, not an exact guaranteed formula. Measure actual usage on the repository across representative snapshot and merge cycles.

For example, suppose a repository uses 90 GB after the first snapshot. During an observation period, subsequent snapshots grow the repository by an average of 1.8 GB per day. If keeping roughly 30 daily snapshots, a rough estimate is:

```text
90 + 1.8 * 29 = 142.2 GB
```

This figure merely illustrates extrapolating from measured repository growth. When segment merges rewrite large amounts of data or retention changes, daily growth can differ. Add headroom and monitor the backup store's actual capacity.

### 6.2. Creating and inspecting snapshots

Assume the `production_repo` repository is registered and verified. Take a snapshot of catalog indexes:

```http
PUT /_snapshot/production_repo/catalog-20261129?wait_for_completion=true
{
  "indices": "catalog-*",
  "include_global_state": false
}
```

List snapshots:

```http
GET /_snapshot/production_repo/_all
```

View details of a specific snapshot:

```http
GET /_snapshot/production_repo/catalog-20261129
```

The Snapshot API returns status, timestamps, captured indexes, and shard details. To track actual byte usage, monitor bucket or repository filesystem size via storage system metrics and compare growth across snapshot cycles.

You can test restoring to a new index name to validate a snapshot while keeping live indexes untouched:

```http
POST /_snapshot/production_repo/catalog-20261129/_restore
{
  "indices": "catalog-*",
  "include_global_state": false,
  "rename_pattern": "catalog-(.+)",
  "rename_replacement": "restore-catalog-$1"
}
```

After restoring, check document counts, mappings, aliases, and representative queries. Restoring requires free disk space for the new shards and can trigger replica recovery; include both factors in RTO testing.

### 6.3. Scheduling and retention with SLM

Snapshot Lifecycle Management (SLM) lets you schedule snapshots and delete expired snapshots by policy.

Example daily snapshot policy at 01:30, retaining at most 45 snapshots and at least 7 snapshots:

```http
PUT /_slm/policy/catalog-daily
{
  "schedule": "0 30 1 * * ?",
  "name": "<catalog-daily-{now/d}>",
  "repository": "production_repo",
  "config": {
    "indices": ["catalog-*"],
    "include_global_state": false
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Retention policies must align with recovery objectives, storage duration, and repository capacity. Retained snapshot count depends not only on retention days; `min_count` and `max_count` also shape the outcome.

The snapshot repository should sit in an appropriate failure domain. For filesystem repositories, the filesystem must be shared and properly mounted across all eligible nodes, with `path.repo` configured. In production, repository plugins for object storage suited to your infrastructure are often used. Never manually modify, rename, or delete files inside a repository using standard filesystem tools.

### 6.4. Replicas and snapshots protect against different risks

| Mechanism | Purpose | Limitations |
|---|---|---|
| Replica shard | Maintains shard copies to keep serving if a node holding a copy fails; helps read load | Does not protect well against accidental deletion or bad data already replicated |
| Snapshot | Restores data to a captured point in time, enabling recovery after accidental deletion or major outages | Lags behind live data; requires an independent repository and restore procedure |
| Original data source | Can rebuild indexes or reconcile business state | May lack full state transformed inside Elasticsearch |

Replicas are not backups. Snapshots do not replace replicas for continuous query serving. A reliable design generally requires shard replicas, snapshots with appropriate retention, and periodic restore drills.

## 7. Managing Growth Over Time

Storage growth must be tracked as a trend, not a one-time measurement.

### 7.1. Calculating actual growth rate

Measure primary store at two points in time after the same index set has stabilized:

```text
G_primary/day = (D_primary(t2) - D_primary(t1)) / (t2 - t1)
```

With `t2 - t1` measured in days. If weekly patterns, business campaigns, or seasonality exist, use moving averages and high-growth scenarios for capacity planning.

When measuring, keep index scope constant and exclude major changes like reindexing, mapping updates, adding vector fields, or changing analyzers if your goal is measuring normal ingest growth. Record such changes as separate capacity-step scenarios.

### 7.2. Retention and ILM

If data only needs to be retained for a fixed window, retention is the most direct way to bound live index storage. Index Lifecycle Management (ILM) can roll over indexes by size, age, or document count, transition them across phases, and delete them upon expiration.

For example, a policy might:

1. Roll over a backing index when it hits a primary shard size or maximum age threshold.
2. Keep fresh data on the hot tier to optimize indexing and frequent queries.
3. Move less-accessed data to warm or cold tiers if architecture permits.
4. Delete indexes after the agreed retention period.

The example policy below illustrates setting rollover and retention thresholds; adjust phases and thresholds for your data tiers, version, and workload:

```http
PUT /_ilm/policy/catalog-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "1d"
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

Attach the policy to an index template or data stream configuration so new indexes inherit it. Do not blindly apply a 40 GB threshold to every system; this is merely an illustrative value demonstrating rollover by primary shard size.

### 7.3. Updates, deletes, and merges

Deleting documents does not immediately free equivalent disk space. Lucene marks documents as deleted; segment merges remove that data when building new segments. Consequently:

- Disk usage may keep climbing for a while even if live document counts barely grow.
- Heavy updates generate many older deleted documents and increase merge work.
- Merges require I/O and can temporarily consume extra space while writing new segments.
- Avoid forcing merges frequently on indexes still receiving writes.

For high-churn workloads, put deleted document counts, segment counts, merge times, and disk usage on your dashboard. When comparing growth rates, observe intervals both before and after merges to avoid skewed conclusions.

## 8. Monitoring Cluster and Repository Storage

These APIs help collect metrics to reconcile against forecasting models.

View shard allocation and per-node disk space:

```http
GET /_cat/allocation?v
```

View shards and shard sizes:

```http
GET /_cat/shards/catalog?v
```

View filesystem and index stats across nodes:

```http
GET /_nodes/stats/fs,indices
```

View cluster statistics:

```http
GET /_cluster/stats
```

A capacity dashboard should monitor at least:

| Group | Metrics |
|---|---|
| Index | Primary store, total store, document count, deleted docs |
| Shard | Per-shard size, unassigned shards, recovery, and relocation |
| Node | Disk total, used, available, and utilization percentage per data node |
| Ingest | Documents/day, bytes/day, bulk rejections, update/delete rates |
| Merge | Segment count, merge time, merge throttling, and I/O |
| Snapshot | Snapshot success/failure, duration, repository bytes, daily growth |
| Lifecycle | Index count per phase, index age, retention, and rollover |

Track trends by data tier. A cluster whose hot nodes are full while cold nodes have plenty of free space can still suffer ingest disruption. Total cluster free space cannot substitute for verifying shard allocation capacity on individual nodes.

## 9. Capacity Planning Workflow

A practical workflow for new indexes or major growth phases:

1. **Gather inputs:** daily document count, average payload, retention, replicas, data tiers, restore targets, and expected growth.
2. **Build a representative sample:** use production-like mappings and pipelines; measure primary store and total store after data stabilizes.
3. **Compute index ratio:** divide primary store by source payload; record assumptions and sample scope.
4. **Forecast primary storage:** multiply daily primary store by retention or sum period-by-period growth.
5. **Compute replicas:** multiply primary footprint by `(1+R)` and confirm replicas can be allocated given cluster topology.
6. **Add headroom:** choose a target disk utilization below operational thresholds; reserve space for merges, recovery, relocation, and spikes.
7. **Forecast snapshots separately:** measure repository size after the first snapshot and subsequent cycles; account for retention and retained segment references.
8. **Check per-node distribution:** verify per-node capacity, shard sizes, awareness, tiers, and fault tolerance when losing a node.
9. **Set alerts:** alert on growth rate and remaining runway before hitting capacity thresholds.
10. **Test restores:** restore a snapshot to a test index, time it, and validate data before signing off on the backup plan.

For capacity alerts, you can estimate remaining runway:

```text
T_remaining = (D_available - D_reserved) / G_disk/day
```

Where `D_available` is usable free space, `D_reserved` is space held back as headroom, and `G_disk/day` is the observed daily disk growth rate. This is a linear estimate; adjust for seasonal ingest, rollovers, retention expirations, or large merges.

## 10. Hands-On Exercise

Suppose the operations team needs to store 45 days of event data. Each day brings 5 million documents averaging 900 bytes per payload. A test ingest using production mappings and pipelines shows primary store is 1.6× source payload size. The index requires one replica.

Perform these steps:

1. Calculate daily source payload and daily primary store growth.
2. Estimate primary store for 45 days.
3. Calculate total live index store with one replica.
4. Pick a hypothetical disk utilization target, such as 70%, and compute cluster-wide provisioned data-node capacity.
5. Choose an initial primary shard count and calculate average shard size. Explain why actual distribution must still be checked.
6. Take the first snapshot and record repository usage; observe growth over subsequent snapshots.
7. Configure snapshot and index retention; verify backup retention satisfies recovery requirements.
8. Test restoring into a different index name, confirming document counts and sample queries.
9. Record restore duration, replica recovery, and temporary disk space consumed during restoration.

Discussion questions:

- Why cannot raw source JSON size be used as primary index size?
- When should `pri.store.size` be used versus `store.size`?
- How do replicas and snapshots differ in their data protection goals?
- Why can a repository grow after a merge even when new document volume is modest?
- If cluster-wide free space is ample yet one hot node approaches a watermark, what can happen?
- Why is testing a restore necessary instead of just checking that a snapshot status reports success?

## 11. Pre-Production Capacity Plan Checklist

- [ ] Measured primary store on representative sample data.
- [ ] Documented the expansion ratio and assumptions around mappings, analyzers, pipelines, and vectors.
- [ ] Distinguished primary store from total store including replicas.
- [ ] Accounted for retention and daily growth rates.
- [ ] Calculated replica storage and shard allocatability under cluster topology.
- [ ] Reserved headroom for merges, translogs, recovery, and relocation.
- [ ] Checked disk usage across every individual node and data tier.
- [ ] Measured actual snapshot repository growth across multiple cycles.
- [ ] Configured index and snapshot retention matching business requirements.
- [ ] Tested a restore and measured recovery time.
- [ ] Set up dashboards, growth alerts, and capacity thresholds.
- [ ] Assigned ownership for action when remaining capacity runway drops low.

Elasticsearch capacity estimation combines empirical measurements, retention, replicas, snapshots, and per-node allocatability. Use representative samples to measure the index ratio, track growth rates in operation, and run periodic restore tests. A solid capacity plan ensures indexes keep taking writes, shards can recover, and snapshots restore within required time limits.
