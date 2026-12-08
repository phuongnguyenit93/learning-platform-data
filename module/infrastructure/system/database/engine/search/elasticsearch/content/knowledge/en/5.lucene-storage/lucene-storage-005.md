# Segment Merge, Deleted Documents, and Disk Usage in Elasticsearch

## 1. Why Is Disk Space Not Freed After Deleting Documents?

In the **Lucene and Storage** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we explore the mechanisms beneath indexing, full-text search, and document storage management. Elasticsearch uses **Apache Lucene** as its indexing and search engine. Each Elasticsearch shard corresponds to a Lucene index; inside a shard, data is organized into multiple **segments**.

Imagine a product search system with one million documents. Users edit descriptions for thousands of products, delete discontinued items, and add new products every day. The application may no longer find deleted documents, yet the number of bytes Elasticsearch occupies on disk may stay unchanged. Moments later, disk usage may even climb while background work runs.

This behavior stems from three characteristics:

1. **Lucene segments are immutable** once written. Updating or deleting a document does not directly modify data already written in old segments.
2. A document can be **marked as no longer live** and excluded from search results before its old bytes are reclaimed.
3. **Segment merge** creates new segments from still-valid data and only removes old segments when safe; during that process, both old and new files can occupy disk space simultaneously.

This lesson provides the foundation to understand disk storage, write speed, search latency, shard administration, and Elasticsearch optimization. These concepts also connect to mappings, analyzers, relevance scoring, aggregations, vector search, and querying from Java or Spring Data Elasticsearch.

After this lesson, you will be able to explain the segment lifecycle, distinguish refresh/flush/merge, interpret `docs.deleted`, assess merge cost, use observation APIs, and decide when to intervene in disk reclamation.

## 2. From Elasticsearch Index to Lucene Segment

An **Elasticsearch index** is a logical dataset split into primary shards, optionally with replica shards. **Each shard copy** actually maintains its own Lucene data and structures. The Lucene index inside a shard consists of segments; each segment stores structures needed for search such as the inverted index, stored fields, doc values, point structures, and—depending on mapping—vector data.

```mermaid
flowchart TD
    I["Elasticsearch index: products"] --> P0["Primary shard 0"]
    I --> P1["Primary shard 1"]
    P0 --> S00["Segment _a"]
    P0 --> S01["Segment _b"]
    P0 --> S02["Segment _c"]
    P1 --> S10["Segment _d"]
    P1 --> S11["Segment _e"]
    P0 -. "Optional" .-> R0["Replica of shard 0"]
    R0 --> RS0["Independent segments on replica"]
```

Key distinctions:

| Object | Scale and Meaning |
|---|---|
| Document | Logical data unit written, modified, deleted, and searched via Elasticsearch APIs. |
| Segment | Set of written Lucene files providing readable data and index structures; **not equivalent** to a document. |
| Shard | A Lucene index containing multiple segments; the unit Elasticsearch allocates across nodes. |
| Replica shard | Logical copy of the same data partition as the primary, consuming disk space on another node; physical segment layouts need not match the primary at every moment. |
| Node/cluster | Where shard copies reside and queries are coordinated; disk management occurs on the nodes hosting shards. |

A segment is an internal storage unit, **not a business object** for applications to select when searching. Applications send Query DSL to an index/shard and Lucene queries the relevant segments. Users do not need to specify segment names.

### 2.1. Why Does Lucene Not Modify Already-Written Segments?

Immutable design allows Lucene to build compressed, search-optimized index structures. When a document changes, the engine can append a new representation instead of patching multiple locations across old inverted index or doc values files. This approach favors concurrent reads and Lucene reader snapshot semantics, but requires a **merge** process to bound segment counts and reclaim obsolete data.

Do not infer that immutable segments mean an index cannot receive new writes: new segments are continuously created, while older segments are replaced by merged segments.

## 3. Write Lifecycle: Indexing Buffer, Refresh, Flush, and Merge

When an application calls the Index API or Bulk API:

1. Elasticsearch accepts the operation and applies the corresponding analysis/indexing steps on the shard.
2. New data is buffered in memory and operations are written to the **transaction log (translog)** according to the configured durability mechanism.
3. **Refresh** exposes newly indexed changes to search, typically through new segments and a new searcher.
4. **Flush** performs a Lucene commit and rotates/cleans up the translog as appropriate, reducing replay work during recovery; flush differs from refresh.
5. **Merge** runs automatically in the background, combining selected segments and reclaiming deleted documents when conditions allow.

```mermaid
flowchart LR
    A["Index / Update / Delete API"] --> B["Indexing buffer + translog"]
    B --> C["Refresh"]
    C --> D["New searchable segments"]
    D --> E["Many segments in shard"]
    E --> F["Background segment merge"]
    F --> G["Fewer segments; may reclaim deletes"]
    B -. "Flush / commit" .-> H["Lucene commit + translog management"]
```

Three easily confused operations:

| Activity | Primary Goal | Automatically Guarantees Reducing Deleted Doc Disk Space? |
|---|---|---|
| **Refresh** | Bring recent changes into search visibility. | **No.** Can create new segments; does not mean cleaning old data. |
| **Flush** | Create a durable Lucene commit point and manage translog lifecycle. | **No.** Mainly serves durability/recovery, not segment consolidation. |
| **Merge** | Combine/rewrite segments, optimize segment count, and drop invalid documents when possible. | **Can.** But reclamation happens only after the merge finishes and old files are no longer referenced. |

**Near real-time search:** a newly indexed document can be read directly by ID before appearing in search results. If you need to wait until changes are searchable, you can use `refresh=wait_for` on write requests or trigger refresh manually in lab environments. Avoid calling `_refresh` after every document in high-load applications, as it creates many small segments and increases merge work.

**Translog is not a segment:** the translog supports recovering operations not yet covered by the latest Lucene commit. Document search visibility, write durability, and disk space reclamation are three distinct milestones.

## 4. Documents Marked Deleted: Logical vs. Physical Differences

Suppose `p001` resides in segment `S1` and appears in search results. An application calls:

```http
DELETE /products/_doc/p001
```

Once the deletion is processed and changes are refreshed, the document no longer appears in search results. However, the immutable files of segment `S1` can still contain the old document's data. Lucene tracks which documents are no longer valid and readers do not treat them as live hits.

In an approximate model:

```text
Before deletion:
Segment S1: [p001 live] [p002 live] [p003 live]

After deleting p002 (and refreshing so search reflects the change):
Segment S1: [p001 live] [p002 deleted] [p003 live]
                                  ^
                     not returned in search results

After a suitable merge:
Segment S2: [p001 live] [p003 live]
            (old S1 removed only when safe)
```

This is a conceptual diagram; Lucene does not store every segment as a list of document names as illustrated.

### 4.1. Updates Can Also Leave Old Documents Behind

When a document is reindexed under the same ID:

```http
PUT /products/_doc/p001
{
  "title": "Tai nghe Bluetooth phiên bản mới",
  "price_vnd": 1399000
}
```

Lucene generally does not update the old document's entire inverted index in place. Elasticsearch/Lucene writes a new representation and marks the old representation invalid. Thus, **even without calling the DELETE API**, a series of updates alone can increase `docs.deleted` and make disk usage temporarily exceed live data size.

Certain features or field types have specialized internal update paths; the model above explains **standard document-level reindex/update behavior**. Distinguish Elasticsearch IDs from internal document IDs within each Lucene segment: internal IDs can change after a merge.

### 4.2. Soft Deletes and Operation History

Elasticsearch also uses **soft deletes** to retain operation history on a shard for synchronization, recovery, and replication. When history must be preserved due to **retention leases** or similar constraints, some operation traces may be kept during merges instead of being purged immediately.

Do not lump everything under the label “soft delete”:

- **Business-level deleted document:** no longer returned as a valid document once search sees the deletion.
- **Old document/version marked deleted in Lucene:** may still exist on disk until cleaned up in a merge.
- **Soft-delete history for synchronization:** may need retention under recovery/replication policies and conditions before merges can discard it.
- **Deleting an index:** removes the entire index and its data via a separate API; completely different from deleting individual documents.

### 4.3. Why Is `docs.deleted` Not the Number of DELETE Commands?

The `docs.deleted` metric reported by Lucene can be higher **or lower** than the number of DELETE operations you sent. Causes include updates superseding documents, internal Elasticsearch documents, operations not yet flushed into segments, ongoing merges, and data representations like nested documents.

Therefore:

```text
docs.deleted ≠ number of DELETE API calls
docs.deleted ≠ number of documents users just deleted
docs.deleted / docs.count ≠ exact percentage of reclaimable disk space
```

An increase in `docs.deleted` is an **observation signal**, not direct proof of a bug or an exact measure of reclaimable bytes.

## 5. How Does Segment Merge Work?

During continuous indexing, refreshes and flushes create new segments. If segment counts grew without bound, searches would have to open and coordinate many internal structures, increasing metadata management, file handles, memory, and read steps.

Lucene's **merge policy** decides which segments should merge and when, based on factors such as size and deleted-document ratio. Elasticsearch uses a **merge scheduler** to execute selected work, throttle resources, and potentially rate-limit writes if merging falls too far behind indexing.

Simplified process:

1. The merge policy selects an eligible group of segments, e.g., `S1`, `S2`, `S3`.
2. The system creates a **new target segment**, copying/rebuilding retained data and dropping deleted documents that do not need retention.
3. Meanwhile, source segments remain on disk; existing readers can continue using them.
4. Once the merge finishes, new readers switch to the new segment set via the appropriate commit/refresh mechanism.
5. Old segment files are deleted once no longer referenced, freeing disk space.

```text
Before merge
  S1: 100 MB (including 20 MB of deleted data)
  S2:  80 MB (including 10 MB of deleted data)
  S3:  20 MB (no deleted data)
  Total source files: ~200 MB

During merge
  S1 + S2 + S3 may still occupy ~200 MB
  New S4 being written (e.g., ~160 MB)
  Temporary peak usage can reach ~360 MB

After merge, once source file references are released
  S4 is the new segment, ~160 MB
```

These numbers are **purely illustrative**, not a real prediction formula. Post-merge size depends on codec/compression, data structures, retained history, doc values, stored fields, vectors, deletion ratio, and other factors. Peak disk usage also depends on other concurrent merges, replicas, translog, and node/OS-managed files.

### 5.1. Merging Usually Runs Automatically in the Background

Typically, **you do not need to schedule manual merges**. Elasticsearch prioritizes sensible merges, throttles disk I/O, and uses dedicated merge thread pools. Recklessly changing merge limits can hurt write throughput or cause resource contention with queries.

A shard with many pending merges can start throttling indexing speed so merging can catch up. Hence, **throughput drops can sometimes be caused by a merge backlog**, not JVM heap or Query DSL; monitor `merges` and disk I/O health before drawing conclusions.

### 5.2. Merging Can Affect Search and Vector Search

Some data structures must be rebuilt during merges, including full-text index structures, doc values, and—depending on version/data type—vector search structures such as HNSW. Merging large vector datasets can consume more CPU, I/O, memory, and temporary space than expected from document count alone.

This does not mean fewer segments always make every query faster. Measure latency, throughput, footprint, and merge cost on your actual workload, especially for indices experiencing concurrent writes and searches.

## 6. Disk Usage: Looking at All Components

Elasticsearch disk usage exceeds raw source JSON size because search storage requires multiple structures:

| Component | Why Does It Consume Disk Space? |
|---|---|
| Inverted index | Stores terms/postings for `text`, `keyword` queries, and relevance scoring. |
| Stored fields and `_source` | Stores data needed to retrieve documents; usually compressed. |
| Doc values | Column-oriented storage, typically used for sorting, aggregations, and scripting. |
| BKD/point or vector index | Serves numeric/date/geo and vector search depending on mapping. |
| Old documents marked deleted | Bytes can remain in segments until an eligible merge runs. |
| New segments being merged | Requires space for output while source files still exist. |
| Translog and other metadata | Serves durability, recovery, and shard operations. |
| Replica shards | Corresponding logical data copies on other nodes, multiplying total cluster disk usage. |
| Snapshots, caches, and non-segment files | Depending on environment, may reside on separate stores/drives or contribute to observed disk usage. |

Therefore, there is no universal rule like `1 GB JSON = 1 GB on disk`. For example, a ~100 GB primary shard with one replica generally requires **roughly two shard copies of storage** across nodes, plus auxiliary overhead and headroom for merges/recovery. Primary and replica sizes can diverge temporarily due to merge progress and background activity.

**Notes on disk measurement APIs:**

- `store.size` and `pri.store.size` in CAT indices reflect total shard storage and primary storage; understand how replicas are counted before summing.
- `_stats/store` and `_stats/segments` report per-index/shard figures but do not replace checking actual **filesystem** disk usage.
- Total node disk usage also includes the translog, temporary files, the OS, and co-located services. Avoid using `docs.count` alone to estimate free disk space.

### 6.1. Why Has Disk Usage Not Dropped After Deleting Many Documents?

Common reasons:

1. Documents were just marked deleted; an eligible merge has not run yet.
2. A merge is currently writing new segments, causing usage to **rise before falling**.
3. Some historical data must still be retained, or old files cannot yet be released because readers/snapshots hold references.
4. New data is being indexed concurrently, or replicas/recovery are using additional space.
5. The metric being viewed covers a different scope: a primary, including replicas, one index, or the whole node.
6. Low disk space is causing the system to defer starting new merges, keeping deleted documents around longer.

What matters is observing the **trend** over a sufficiently long operating window, rather than drawing conclusions from two disk snapshots seconds apart.

## 7. Disk Watermarks and the Risk of Running Out of Merge Space

Elasticsearch uses **disk-based shard allocation watermarks** to prevent data nodes from filling their disks completely. Under typical defaults seen in current self-managed releases:

| Threshold | Example Disk Usage | Typical Consequence |
|---|---:|---|
| `low` | 85% | Restricts allocating additional shards onto the node, with exceptions for primaries of new indices. |
| `high` | 90% | Elasticsearch attempts to relocate shards off the node if suitable destinations exist. |
| `flood_stage` | 95% | Blocks writes on affected indices via a `read_only_allow_delete` block. |

These thresholds **are not fixed constants across all deployments**: they can be configured differently, and percentage-based thresholds also use a **max headroom** mechanism to cap required free bytes on very large drives. Inspect actual cluster settings before diagnosing.

**Merging needs temporary space**, creating a paradox when disks approach capacity: deleting documents to free space may not reclaim bytes immediately, while merges need free space to complete. Elasticsearch also has merge-specific resource limits, such as `indices.merge.disk.watermark.high`, to avoid starting merges when disk is critically low; this condition is distinct in purpose from shard allocation watermarks even though its default relates to flood stage.

When an index is blocked by flood stage, **deleting individual documents via the Delete API is not a reliable way to free space**; requests may be blocked, and even when processed they do not immediately reclaim segment files. Address the root cause of low disk: add capacity, reduce replica count if design permits, move shards to suitable nodes, apply retention/index lifecycle policies, or delete **entire unnecessary indices** after verifying scope and backups.

Do not resolve disk emergencies by repeatedly raising watermarks or disabling allocation checks. Doing so can push a node to 100% disk, causing merges and other operations to fail.

## 8. Practice Observing Segments and Deleted Documents

The examples below run in **Kibana Dev Tools Console** using a dedicated index `lab-lucene-merge-005`. You need a running cluster and permissions to create indices, write/delete documents, and read stats APIs. Use **one primary, zero replicas** for easy observation in a single-data-node lab; this configuration is not recommended for production.

### Step 1: Create a Dedicated Lab Index

```http
PUT /lab-lucene-merge-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

Run only if no index with the same name exists. If the name already exists, pick a different lab name instead of deleting unintended data.

### Step 2: Index Data and Create an Observation Point

```http
PUT /lab-lucene-merge-005/_doc/p001
{
  "title": "Tai nghe Bluetooth không dây",
  "category": "audio",
  "price_vnd": 1200000
}

PUT /lab-lucene-merge-005/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "category": "audio",
  "price_vnd": 750000
}

PUT /lab-lucene-merge-005/_doc/p003
{
  "title": "Bàn làm việc",
  "category": "furniture",
  "price_vnd": 2500000
}

POST /lab-lucene-merge-005/_refresh
```

Inspect contents and segments:

```http
GET /lab-lucene-merge-005/_count
GET /_cat/segments/lab-lucene-merge-005?v&h=index,shard,prirep,segment,docs.count,docs.deleted,size,committed,searchable
GET /lab-lucene-merge-005/_stats/docs,store,segments,merges?human=true
```

At this point there are **3 live business documents** if you just created those three documents. The exact segment count is not guaranteed: auto-refresh and merging may run before or while you observe.

### Step 3: Update One Document and Delete One Document

```http
PUT /lab-lucene-merge-005/_doc/p001
{
  "title": "Tai nghe Bluetooth chống ồn bản mới",
  "category": "audio",
  "price_vnd": 1350000
}

DELETE /lab-lucene-merge-005/_doc/p002

POST /lab-lucene-merge-005/_refresh
```

Cross-check:

```http
GET /lab-lucene-merge-005/_doc/p001
GET /lab-lucene-merge-005/_doc/p002
GET /lab-lucene-merge-005/_count
GET /_cat/segments/lab-lucene-merge-005?v&h=index,shard,prirep,segment,docs.count,docs.deleted,size
GET /lab-lucene-merge-005/_stats/docs,store,segments,merges?human=true
```

Expected business outcome: `p001` contains the updated content, `p002` is not found, and the index has **2 live documents** (`p001`, `p003`). Depending on timing, you **may** see `docs.deleted > 0`; if background merge ran very quickly, deleted data may already have been reclaimed and the metric may be back to 0. That is normal, not a lab bug.

### Step 4: Reading the Columns in CAT Segments

| Column | How to Interpret |
|---|---|
| `index`, `shard`, `prirep` | The index, shard number, and whether the copy is primary (`p`) or replica (`r`). |
| `segment`, `generation` | Segment name and generation as managed by Lucene. |
| `docs.count` | Number of documents not marked deleted in the segment as reported by Lucene; may include internal documents, so it does not always equal business entity count. |
| `docs.deleted` | Number of documents marked deleted reported by Lucene in the segment at measurement time. |
| `size` | File size of the segment. |
| `committed` | Whether the segment is covered by a durable commit. |
| `searchable` | Whether the segment can already be used by searchers. |

`docs.deleted` **does not convert directly into bytes** because documents vary in size, use different field types, and share index structures. Do not conclude a segment is “corrupt” simply because it has deleted docs.

### Step 5: Observe Merge Throughput and Node Disk Usage

```http
GET /_nodes/stats/indices/merges?filter_path=nodes.*.name,nodes.*.indices.merges
GET /_cat/allocation?v&h=node,disk.total,disk.used,disk.avail,disk.percent
GET /_cluster/health?pretty
```

Fields under `indices.merges` show active merges, total merges, time, and documents/bytes processed (depending on API version). CAT allocation reports disk capacity per **node**, useful for spotting a node nearing full capacity. Cluster health helps detect allocation impacts, though **green/yellow/red color does not directly measure merge health**.

When investigating a large index, you can inspect per-field disk breakdown:

```http
# Expensive: use intentionally and only with proper permissions.
POST /lab-lucene-merge-005/_disk_usage?run_expensive_tasks=true
```

The `_disk_usage` API can consume significant resources, especially on large indices; do not poll it continuously in monitoring.

## 9. Force Merge: When to Use It and Why to Be Careful

**Force merge** asks Elasticsearch to merge toward a specified target rather than letting automatic policies decide everything. For example:

```http
POST /lab-lucene-merge-005/_forcemerge?max_num_segments=1
```

However, **do not run this request casually on actively written or production indices**. The command above is shown to explain the API. Elastic recommends force merging only indices that have **stopped receiving writes**, such as old backing indices after rollover or historical archival indices. Before force merging, check free disk space, shard size, background load, and snapshot policies.

### 9.1. Why Can Force Merging an Actively Written Index Backfire?

Force merging down to `max_num_segments=1` can produce an extremely large segment. Segments larger than roughly **5 GB** may no longer be considered eligible for normal automatic merging. If the index subsequently receives updates/deletes, deleted documents can accumulate inside the huge segment, increasing disk usage and hurting search efficiency; repeatedly running force merge also causes high write I/O.

Additionally, a large merge can require **temporary disk space up to roughly three times the shard size** when using `max_num_segments=1`, depending on conditions. Snapshots are incremental at the segment-file level; a force merge creating brand-new large segment files can cause the next snapshot to upload significantly more data.

### 9.2. A Procedure Strictly for Write-Closed Indices

Once certain an index will no longer receive writes, an administrator can apply a write block per system procedure:

```http
# Illustrative example: prevent writes to a lab index that is no longer updated.
PUT /lab-lucene-merge-005/_block/write
```

Only when sufficient headroom exists and runtime is acceptable should you consider:

```http
# Run intentionally on a read-only index, not as a default periodic job.
POST /lab-lucene-merge-005/_forcemerge?max_num_segments=1
```

Another option targeting deleted documents is:

```http
POST /lab-lucene-merge-005/_forcemerge?only_expunge_deletes=true
```

These are **two different objectives**; do not combine `only_expunge_deletes` and `max_num_segments` in the same request. Specifying `only_expunge_deletes` also does not guarantee reclaiming all retained history, does not eliminate disk capacity evaluation, and still runs an expensive merge job.

Normally a force merge request **waits until completion**. With `wait_for_completion=false`, Elasticsearch returns a trackable task, yet force merge tasks **cannot be cancelled via the Task Cancel API**. Never try force merge just to make `docs.deleted` hit 0. If an index is still accepting writes, let automatic merging handle it and investigate the root cause first.

### 9.3. Comparing Administrative Decisions

| Need | Usually Sound Approach | Why |
|---|---|---|
| Index still receives continuous updates/deletes | Leave background merge automatic; monitor merges and disk. | Avoids creating huge segments and spiking unnecessary I/O. |
| Historical index that stopped receiving writes | Consider force merge during an appropriate maintenance window. | Can permanently reduce segment count when no more updates arrive. |
| Need immediate disk relief when nearly full | Add capacity, relocate shards, or delete expired indices after verification. | Deleting individual docs and force merging need extra resources and do not guarantee immediate relief. |
| `docs.deleted` is high but system is healthy | Watch trends and merge stats; no immediate change needed. | Deleted docs are a normal artifact of the segment model. |
| Merge backlog and indexing slowed down | Inspect I/O, shard sizing, index/update rate, merge policies. | Blindly tweaking scheduler settings can worsen resource contention. |

## 10. System Design to Minimize Storage and Merge Overhead

### 10.1. Avoid Creating Too Many Small Segments

Indexing one document at a time and forcing a refresh after each request increases small segment counts and causes repeated merges. For high-ingest systems, use the **Bulk API** and a refresh strategy aligned with near real-time read requirements. Raising the refresh interval during dedicated bulk-load phases can reduce pressure, trading off search visibility latency.

### 10.2. Reduce Data Size and Reindex Frequency

Control mappings and indexed fields: `text`, `keyword`, doc values, stored fields, vectors, and multi-fields each carry storage and merge costs. Avoid overwriting an entire document just to change one frequently updated attribute if a cleaner data model is feasible. Although the Update API simplifies application edits, it can still trigger full document reindexing at the Lucene level.

Do not disable `_source` or doc values across the board purely to save disk space: doing so can break retrieval, reindex, updates, aggregations, or sorting. Check workload and data formats before deciding.

### 10.3. Manage Time-Based Data

For logs, events, and time-series indices, consider **data streams**, rollover, and lifecycle policies. When old data expires, deleting **entire indices/backing indices under valid policies** is far easier to control than deleting individual documents from a huge index and waiting for merges to reclaim space.

Force merging can be useful for immutable data after rollover, provided I/O cost, temporary disk space, and snapshot impact are planned for.

### 10.4. Plan Capacity for Shards, Replicas, and Recovery

Capacity planning must include:

- Primary shard size based on real mappings and data.
- Replica factor and shard copies placed across separate nodes.
- Data retained for updates/deletes and replication history.
- Temporary headroom for merges, translog, shard relocation, and recovery.
- Disk watermarks and actual headroom limits on each data tier.

An index with 100 GB of live data does not imply a node with 101 GB free can always merge or recover that index. Headroom must be evaluated for peak usage, shard size, concurrent operations, and the specific environment.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Once a document delete succeeds, disk space frees immediately.” | Search may stop seeing the document before merges actually reclaim old files. |
| “Refresh erases bytes marked deleted.” | Refresh changes search visibility; merging is the step that typically reclaims old document space. |
| “Flush, refresh, and merge are the same operation.” | They serve commit/translog, search visibility, and segment optimization/reclamation respectively. |
| “`docs.deleted = 1000` means exactly 1000 DELETE commands were sent.” | Updates, internal documents, and merge timing make the number differ from API call counts. |
| “Merging reduces disk usage right from the start.” | Merging writes a new segment while source files still exist; peak disk usage can rise. |
| “Many deleted docs always require force merge.” | Automatic merging handles most cases; misguided intervention wastes disk and I/O. |
| “Force merging an actively written index always speeds up search.” | Overly large segments may stop qualifying for automatic merges, letting deleted docs accumulate. |
| “A replica does not affect total disk usage.” | Replicas store an additional copy of data, increasing cluster storage requirements. |
| “Watermarks only affect adding new shards.” | At flood stage, affected indices are also write-blocked to protect disks. |

## 12. Review Questions and Exercises

1. **Why does a recently deleted document disappear from search while disk usage barely changes?** Because Lucene marks the old document invalid in an immutable segment; segment merging and deleting old files are what reclaim disk space.
2. **What is the difference between refresh and flush?** Refresh makes changes visible to search; flush creates a Lucene commit and manages the translog; neither is synonymous with merging.
3. **Can updating the same `_id` many times raise `docs.deleted` without any DELETE calls?** Yes; the old document representation is marked invalid when the new version is written.
4. **A node is at 94% disk with many deleted docs. Should you immediately force merge to save disk?** Not by default; merging requires new space before reclaiming old files. First inspect watermarks, disk availability, shard layout, and options to add storage or drop expired indices.
5. **Can you use `docs.deleted / docs.count` to predict exact GB reclaimed after force merge?** No; documents vary in size, metadata/history retention exists, and compression differs, so empirical measurement is required.
6. **When is force merge more reasonable?** When an index has stopped receiving writes, has sufficient disk headroom, and follows a clear operational plan—typically after rollover or in lifecycle management.
7. **Why can adding a replica nearly double the disk footprint?** A replica stores a corresponding logical shard copy with its own segments; temporary differences can arise from merge/recovery, but additional storage is required overall.

**Extended Practice:** Run the commands in Section 8 and record `_count`, `docs.deleted`, segment count, and `store.size` at three points: after initial indexing, after update/delete, and after allowing background merges to run over an active window. Explain why two runs can yield different segment counts or deleted-doc counts even though the final business documents are identical.

## 13. References

- [Elastic — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): immutable segments, automatic merging, scheduling, I/O throttling.
- [Elastic — Merge resource limits settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/merge-settings): merge resource limits and conditions for starting merges under low disk.
- [Elastic API — Get segment information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): meaning of `docs.count`, `docs.deleted`, `committed`, `searchable`.
- [Elastic API — Force a merge](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): parameters, large-segment risks, disk cost, and tasks.
- [Elastic — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): low/high/flood-stage thresholds and observation.
- [Elastic — Analyze index disk usage](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/index-disk-usage): inspect disk usage by structure/field group.
- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): refresh interval, soft-delete retention leases, and index settings.

Remember the operational chain: **Index/Update/Delete → logical document change → refresh makes changes searchable → old segments may retain data marked deleted → merge builds new segments → old files are freed when safe**. Because merging needs temporary disk space and consumes I/O, storage optimization must balance free capacity, write throughput, search latency, and shard availability.
