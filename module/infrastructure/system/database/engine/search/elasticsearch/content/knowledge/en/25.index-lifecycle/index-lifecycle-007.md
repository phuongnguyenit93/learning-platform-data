# Force Merge on Rarely Modified Indices and Risks of Running at the Wrong Time

## 1. What problem does force merge solve?

Elasticsearch stores each shard's data as a Lucene index. A Lucene index is divided into multiple **segments**. Segments are immutable data units: when documents are indexed, Lucene writes new segments; when documents are updated or deleted, the system writes new versions or marks old documents as deleted. Old segments are never modified in place.

Over time, a shard can accumulate many small segments. Elasticsearch automatically runs background merges to combine segments, reduce search overhead, and purge deleted data. This is normal Lucene operation and generally requires no manual intervention.

**Force merge** is an API allowing you to explicitly instruct Elasticsearch to merge segments of one or more index shards. The operation can:

- Reduce the number of segments per shard.
- Combine small segments into larger ones.
- Expunge deleted document data during the merge process.
- Produce a more compact segment layout for indices that no longer receive writes.
- Support the warm/archive stage of indices over time.

Force merge is most useful on indices that have rolled over and no longer accept writes, such as old data stream backing indices or completed daily log indices.

Elasticsearch recommends force merging only read-only indices. If updates/deletes continue after a force merge, very large segments may retain soft-deleted documents longer, increasing disk usage and degrading search performance. Force merge also requires extra temporary disk space and substantial CPU/I/O resources.

This lesson belongs to the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects Lucene segments, background merging, the Force Merge API, read-only indices, data streams, rollover, ILM, disk capacity, task monitoring, snapshot costs, vector graphs, and safe operations.

After this lesson, you will be able to:

1. Explain segments and background merging in Lucene.
2. Distinguish force merge from flush, refresh, shrink, and delete.
3. Select suitable rarely modified indices for force merge.
4. Use `max_num_segments` and `only_expunge_deletes` for the right goals.
5. Block writes after rollover before running force merge.
6. Estimate disk space and resource budgets for merging.
7. Monitor segment counts, deleted docs, and force merge tasks.
8. Run the API synchronously or asynchronously and understand cancellation limits.
9. Integrate force merge into the ILM warm phase.
10. Recognize risks when writes continue after large segments are created.
11. Assess impacts on snapshots, merge backlogs, and vector graphs.
12. Establish canary, verification, and operational rollback procedures.

**Core principle:** let Elasticsearch handle merging automatically while an index still receives writes; consider force merge only after ingestion completes and the index is switched to read-only.

## 2. Segments and background merge

### 2.1. What is a segment?

A shard is a Lucene index. A Lucene index consists of multiple segments. Each segment contains indexed structures such as:

- Inverted index for full-text search.
- Doc values for sorting and aggregations.
- Stored fields and metadata.
- Norms and structures supporting relevance scoring.
- Vector data/graphs if the index has indexed `dense_vector` fields.

Segments are immutable once written. Lucene does not edit a segment in place to update a document. Modifications write new data and mark older versions as deleted/soft-deleted via the corresponding mechanism.

~~~mermaid
flowchart TD
    A["Documents indexed"] --> B["New segments"]
    C["Documents updated/deleted"] --> D["New segments or tombstones"]
    B --> E["Many segments on shard"]
    D --> E
    E --> F["Background merge"]
    F --> G["Larger, fewer segments"]
    G --> H["Search and storage"]
~~~

### 2.2. Background merge

Elasticsearch automatically merges small segments into larger ones. A merge scheduler coordinates the work using node resources. Elasticsearch applies throttling to balance merging with search and indexing.

Background merge helps:

- Reduce the number of segments opened and scanned during search.
- Consolidate data structures.
- Clean up deleted documents when segments are rewritten.
- Pace merge rates to avoid saturating disk I/O.

Merging is not an abnormal event. An index having multiple segments does not indicate an error; segment count depends on shard size, refresh interval, ingest rate, and update/delete history.

### 2.3. Why should you avoid frequent manual intervention?

Background merging is designed to run continuously while an index accepts writes. Force merge attempts to compact a shard down to a lower requested segment count, potentially rewriting huge amounts of data in one pass.

If force merge is run too frequently:

- It consumes CPU and disk I/O.
- It increases temporary disk requirements.
- It can compete for resources with search and indexing.
- It creates very large segments.
- It makes snapshots take longer and consume more storage when segments are rewritten.
- It causes merge backlogs when multiple indices run concurrently.

Treat force merge as a lifecycle maintenance step, not a routine optimization button for every index.

## 3. How does force merge differ from other index operations?

| Operation | Goal | Changes segments? | Primary impact |
|---|---|---|---|
| Refresh | Make new documents searchable | May create new segments upon refresh | Improves search visibility |
| Flush | Commit translog and create a commit point | Not a segment compaction tool | Durability/recovery |
| Background merge | Automatically merge segments via scheduler | Yes | Routine segment management |
| Force merge | Explicitly request segment compaction | Yes | CPU, disk I/O, and temporary disk |
| Shrink | Reduce primary shards via a new index | Can rebuild layout | Changes shard topology |
| Delete index | Delete the entire index | Deletes data | Reclaims storage after deletion |

Force merge does not replace shrink. If an index has 12 primary shards and needs to drop to 3 primary shards, consider shrink. Force merge only adjusts the segment count inside each shard.

Force merge is also not the mechanism to make newly written documents visible to search. That is handled by refresh.

## 4. When should you force merge?

### 4.1. Suitable scenarios

Force merge can be helpful when:

- An index has rolled over and is no longer the write index.
- A data stream backing index has completed ingestion.
- An archive index is retained for read queries.
- An index rarely changes or is practically read-only.
- Segment counts are high and benchmarks show reducing segments helps.
- Sufficient disk headroom, CPU, and I/O budget exist for maintenance.

For example, a log data stream has backing indices over time:

~~~text
logs-app-000001  -> rolled over, read-only
logs-app-000002  -> rolled over, read-only
logs-app-000003  -> currently receiving writes
~~~

The two older backing indices can be evaluated for force merging. The index actively receiving writes should continue relying on background merging.

### 4.2. Unsuitable scenarios

Do not force merge merely because:

- An index was just created.
- CAT APIs show many segments without any measured issue.
- Search latency is high due to query design, mappings, or shard topology.
- The index still receives regular updates/deletes.
- Disk is near watermarks.
- Nodes are overloaded or have large merge backlogs.
- There is no maintenance window or monitoring capacity.
- You want to delete a few specific documents.

If search is slow, inspect query profiles, shard counts, caches, mappings, segment stats, and workloads before deciding to force merge.

### 4.3. Post-rollover lifecycle target

For time-based indices, a common lifecycle is:

1. Hot index receives writes.
2. Index reaches age/size thresholds and rolls over.
3. Old index becomes read-only.
4. Old index is force merged on the warm tier.
5. Index migrates to hardware suited to read workloads.
6. Index is deleted when retention expires.

Rollover creates a new index as the write target; it does not automatically force merge the old index unless the lifecycle policy defines that action.

### 4.4. Force merge does not guarantee faster searches

Lowering segment count can reduce certain overhead and help Lucene use structures more efficiently. However, outcomes also depend on:

- Query patterns.
- Shard and segment counts before and after.
- Individual segment sizes.
- Cache warmth.
- Filesystem/page cache.
- Disk type and I/O throughput.
- Document counts and deleted docs.
- Vector fields and graph structures.
- Search concurrency.

Measure latency before and after using the same query set. Do not assume one segment per shard is always faster than every multi-segment layout.

## 5. Force Merge API parameters

Endpoint:

~~~http
POST /<index>/_forcemerge
~~~

You can target one index, multiple indices, an alias, or a data stream. With a data stream, the operation applies to the targeted backing indices. Verify exactly which indices still receive writes before sending the request.

### 5.1. max_num_segments

`max_num_segments` sets the maximum number of segments each shard is requested to merge down to.

Example:

~~~http
POST logs-archive-000123/_forcemerge?max_num_segments=1
~~~

Meaning:

- `1`: requests each shard to merge down to a single segment.
- `2` or higher: allows retaining more segments.
- Omitted: Elasticsearch chooses the merge level dynamically.

`max_num_segments=1` is the heaviest option in typical scenarios because it may rewrite nearly all shard data into one segment. Use it when the index is truly read-only and an adequate resource budget is available.

Force merge is best-effort at the shard level. For example, a relocating shard may not be merged during that call. Inspect the response and check segment stats after the task finishes.

### 5.2. only_expunge_deletes

`only_expunge_deletes=true` requests merging only segments that contain deleted documents in order to reclaim that space.

~~~http
POST logs-archive-000123/_forcemerge?only_expunge_deletes=true
~~~

It fits when the goal is expunging deleted documents in segments with deletions. It does not mean merging the entire shard down to one segment.

Distinguish:

| Parameter | Goal |
|---|---|
| `max_num_segments=1` | Reduce segment count to at most one segment per shard |
| `only_expunge_deletes=true` | Focus only on merging segments containing deleted documents |

Do not treat the two parameters as synonymous. Choose based on the maintenance goal.

### 5.3. flush

The Force Merge API has a `flush` parameter, defaulting to `true`, which flushes the index once the merge completes. This is an accompanying API behavior; do not use force merge as a substitute for a standalone flush operation.

### 5.4. wait_for_completion

By default, `wait_for_completion=true`. The request waits until merging finishes before returning a response.

When using `wait_for_completion=false`:

- Elasticsearch runs preflight checks.
- The task starts in the background.
- The response returns a task ID.
- You can track the task via the Tasks API.
- Force merge tasks cannot be canceled.
- Elasticsearch creates a task record at `_tasks/<task_id>`; once completed and no longer needed for lookup, you can delete the task record to reclaim metadata storage.

Example:

~~~http
POST logs-archive-000123/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Illustrative response:

~~~json
{
  "task": "node-1:123456"
}
~~~

Monitoring:

~~~http
GET _tasks/node-1:123456
~~~

The Tasks API returns completed/running status and result details when available. Force merge tasks are non-cancellable; do not send `_tasks/_cancel` expecting to stop a merge. After the task finishes and results are recorded:

~~~http
DELETE _tasks/node-1:123456
~~~

Delete the task record only after checking status and saving any information required for auditing.

## 6. Greatest risk: force merging an index that still receives writes

### 6.1. Very large segments

Force merge can create very large segments, potentially exceeding 5 GB. Segments above this limit are ineligible for regular background merging in the same manner as smaller segments.

When documents in a large segment are updated or deleted:

- Old versions are marked soft-deleted/tombstoned.
- For updates, new versions are written into different segments.
- The large old segment is not handled by regular merges to expunge soft deletes normally.
- Deleted documents can accumulate.
- Disk usage can rise.
- Search performance can degrade.

This is why Elasticsearch recommends force merging only on read-only indices.

### 6.2. Snapshots can become costlier

Elasticsearch snapshots reuse unchanged segment files across snapshots. Force merge rewrites segments into new files; those new files must be uploaded to the snapshot repository.

If you force merge an index that keeps changing, subsequent merges keep generating new segment files, forcing snapshots to transfer extra data and consume more storage. Avoid repeated force merges on indices with write workloads.

### 6.3. Temporary disk usage can spike dramatically

When force merging down to one segment, Elasticsearch may require temporary free disk space up to roughly three times the size of the shard being merged to write the new segment while the old segments still exist.

Example:

| Shard size | Illustrative temporary free disk to reserve |
|---:|---:|
| 20 GB | Potentially up to ~60 GB |
| 100 GB | Potentially up to ~300 GB |
| 500 GB | Potentially up to ~1.5 TB |

These are rough reserves aligned with API warnings, not exact predictive formulas for every shard. Actual requirements depend on segment layout, deletes, merge plans, and concurrent activities.

Do not start a force merge if the node hosting the shard lacks sufficient headroom. An already-running merge may continue even if disk watermarks are crossed during execution.

### 6.4. CPU and disk I/O

Force merge reads old segments, writes new segments, and updates index structures. It can compete with:

- Search requests.
- Bulk indexing.
- Other background merges.
- Snapshots/restores.
- Recovery and shard relocation.
- Vector graph construction/rewriting.

Force merge uses a dedicated thread pool; parallelism is bounded by node configuration and version. Do not increase thread pool size just to finish maintenance faster without benchmarking, as doing so can trigger cascading resource pressure.

### 6.5. Vector graphs also carry a cost

If an index contains `dense_vector` fields indexed with HNSW, segment merges may need to rebuild vector graph structures for the new segment. With high vector dimensions and large corpora, merging can consume substantial CPU and memory.

Monitor heap, native/off-heap usage, page cache, and disk throughput. Do not evaluate force merge solely by segment count when an index contains vector fields.

## 7. Preparing a read-only index before merging

### 7.1. Roll over first

If the index is the write index of an alias or data stream, roll over to switch the write target to a new index. Verify the alias/data stream write index switched properly before locking the old index.

Example with a write alias:

~~~http
POST orders-write/_rollover
Content-Type: application/json

{
  "conditions": {
    "max_age": "7d",
    "max_primary_shard_size": "50gb"
  }
}
~~~

After rollover, identify the old and new indices via the alias/rollover response or resolve index API. Do not guess backing index names.

### 7.2. Block writes

Elasticsearch provides index blocks to prevent writes. You can use the Add Index Block API:

~~~http
PUT orders-2026.11.01/_block/write
~~~

A write block blocks only data write operations; metadata can still be updated. This API waits for shards to acknowledge the block, ensuring in-flight writes finish before the block reports success.

You can set `index.blocks.write=true`, though the Add Index Block API provides clearer synchronous semantics for maintenance. Apply it only to indices verified to no longer be write targets.

### 7.3. Verify the write block

Inspect settings:

~~~http
GET orders-2026.11.01/_settings?filter_path=*.settings.index.blocks
~~~

Inspect the alias/data stream:

~~~http
GET _cat/aliases/orders-write?v
~~~

For a data stream:

~~~http
GET _data_stream/orders-events
~~~

Confirm the old index is no longer written to directly by applications and is no longer the write index.

### 7.4. Re-open writes if needed

If maintenance must be rolled back and the index needs to accept writes again, remove the write block:

~~~http
PUT orders-2026.11.01/_settings
Content-Type: application/json

{
  "index": {
    "blocks": {
      "write": false
    }
  }
}
~~~

Remove the block only after verifying the index is permitted to accept writes and alias/write routing is correct. For old backing indices of a data stream, you generally should not restore them as the write index; use the current rollover/write index.

## 8. Inspecting segments before and after force merge

### 8.1. CAT segments

For quick checks in Kibana Console or terminal:

~~~http
GET _cat/segments/orders-2026.11.01?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size
~~~

Key columns:

- `index`: index name.
- `shard`: shard ID.
- `prirep`: primary or replica.
- `segment`: segment name.
- `docs.count`: live documents reported by Lucene, excluding deleted docs.
- `docs.deleted`: deleted docs recorded.
- `size`: segment size.

CAT APIs are meant for human operators reading terminal/Kibana output, not as stable application contracts.

### 8.2. Index Segments API

Use the JSON API for automation:

~~~http
GET orders-2026.11.01/_segments
~~~

The response lists committed/search segment counts per shard and metadata for each segment such as `size_in_bytes`, `num_docs`, `deleted_docs`, `generation`, `committed`, and `search`.

Use `_segments` to:

- Compare segment counts before and after.
- Identify shards still holding many segments.
- Check `deleted_docs`.
- Spot relocating shards.
- Confirm force merge took effect.

### 8.3. Index Stats

You can inspect segment and store statistics:

~~~http
GET orders-2026.11.01/_stats?level=shards&filter_path=indices.*.primaries.segments,indices.*.total.segments,indices.*.primaries.store,indices.*.total.store
~~~

Distinguish primary stats from total stats:

- `primaries`: counts primary shards only.
- `total`: sums primary and replica shards.

When comparing disk usage, know whether you are reading `primaries` or `total` to avoid double-counting replicas.

### 8.4. Before/after comparison

Record the same metrics before and after:

| Metric | Before merge | After merge |
|---|---:|---:|
| Segment count per shard | Record | Record |
| Deleted docs | Record | Record |
| Store size | Record | Record |
| Search p50/p95/p99 | Measure | Measure |
| CPU and disk I/O | Measure | Measure |
| Snapshot duration/bytes | Record | Record |
| Vector search recall/latency if applicable | Measure | Measure |

Do not look solely at segment count. Force merge can reduce segment count without improving query latency if the bottleneck lies in query design, shard fan-out, or disk.

## 9. Running the Force Merge API

### 9.1. Merge to one segment

~~~http
POST orders-2026.11.01/_forcemerge?max_num_segments=1
~~~

The API waits until completion unless `wait_for_completion=false` is passed. The response reports shard success/failure counts. Inspect the response and verify succeeded and failed shard counts.

### 9.2. Asynchronous merge

~~~http
POST orders-2026.11.01/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Track the task ID from the response:

~~~http
GET _tasks/<node_id>:<task_number>
~~~

Force merge tasks cannot be canceled. If the client request times out or disconnects, the task may still continue running in the background. Do not send duplicate force merge requests to "retry" without checking running tasks first.

After the task finishes, delete the task record if no longer needed:

~~~http
DELETE _tasks/<node_id>:<task_number>
~~~

### 9.3. Expunge deleted documents only

~~~http
POST orders-2026.11.01/_forcemerge?only_expunge_deletes=true
~~~

Use when the goal is processing segments with deleted documents. Check `deleted_docs` before and after to verify results. Do not expect this API to compact every shard down to one segment.

### 9.4. Targeting multiple indices

The API accepts multiple indices:

~~~http
POST orders-2026.10.01,orders-2026.10.02,orders-2026.10.03/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Each shard is processed individually. Running many indices together increases concurrent merges and disk pressure on nodes hosting those shards. For many large indices, batch by size and node placement, observing tasks and resources before continuing.

Avoid broad wildcards like `_all` or `*` unless the exact scope is verified. Cluster-wide force merges can generate massive workloads.

## 10. ILM: automatic force merge after rollover

### 10.1. ILM lifecycle

Index Lifecycle Management (ILM) manages indices through phases such as hot, warm, cold, frozen, and delete. The force merge action is supported in the hot and warm phases; force merging in the hot phase requires the policy to include a rollover action.

The warm phase is typically better suited for force merge because the index has stopped receiving writes and can transition to a tier matched to read workloads.

### 10.2. Example ILM policy

~~~http
PUT _ilm/policy/logs-archive-force-merge-v1
Content-Type: application/json

{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "7d"
          }
        }
      },
      "warm": {
        "min_age": "0ms",
        "actions": {
          "readonly": {},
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
~~~

Illustrative policy flow:

1. Hot index receives writes.
2. When rollover conditions are met, a new index is created as the write target.
3. The old index enters the warm phase.
4. ILM sets it read-only.
5. ILM force merges shards down to at most one segment.
6. Upon retention expiry, the index is deleted.

Configure the corresponding index template/rollover alias or data stream so the policy attaches to the right indices. Verify the policy via the Explain API and monitor ILM execution.

### 10.3. Force merge in ILM is best effort

Force merge in ILM does not guarantee every shard is merged if a shard is relocating or hits allocation issues. Monitor ILM explain output and shard state to verify whether the action completed.

Do not alter `min_age` broadly in ways that make many indices immediately eligible for force merge simultaneously. If too many indices start merging together, the cluster can become overloaded.

### 10.4. Choosing hot or warm tier

- Hot tier: faster hardware so merges may finish sooner, but competes with ingestion.
- Warm tier: data changes rarely so merges have less impact on ingestion; hardware may be slower.
- Searchable snapshot: ILM may need to force merge in an earlier phase before mounting snapshots to achieve suitable performance.

Choose the tier based on search SLAs, disk capacity, and operational cost.

### 10.5. index_codec best_compression

The ILM force merge action offers an `index_codec=best_compression` option. This codec achieves higher compression ratios, though stored fields retrieval can be slower. ILM closes and reopens the index before force merging with this codec, making the index temporarily unavailable for reads and writes.

Use it only when storage savings outweigh availability and fetch latency trade-offs. Check maintenance windows and query workloads before enabling.

## 11. Force merge with data streams and time-based indices

### 11.1. Data stream backing indices

A data stream has one current write index and older backing indices after rollover. Force merge fits older backing indices that have stopped receiving writes.

Example listing backing indices:

~~~http
GET _data_stream/logs-app
~~~

After identifying an old backing index, target that specific index:

~~~http
POST .ds-logs-app-prod-2026.11.01-000001/_forcemerge?max_num_segments=1
~~~

Example names are illustrative. Always retrieve real backing index names from `_data_stream` or the corresponding API.

### 11.2. Do not merge an active write index

A data stream name represents the entire stream. Sending a force merge request to the data stream name can target multiple backing indices, including the active index depending on resolution. Determine exact scope before calling.

ILM is the appropriate way to select backing indices automatically by lifecycle. When running manually, target specific old backing indices by name.

### 11.3. Time-based indices

Log, metric, and event indices are often split by day/week/month. After rollover, old indices receive few or no writes and suit force merging.

Do not force merge every index right after rollover if:

- The index is small with few segments.
- Search workloads are unaffected.
- Disk headroom is tight.
- Merge backlog is already high.
- The index is near retention expiry and will be deleted soon.

Weigh maintenance cost against how long the index will be retained.

## 12. Force merge and snapshot lifecycle

### 12.1. Snapshot before maintenance

Before major maintenance operations, verify snapshot policies and restore readiness. Force merge does not logically delete documents, yet it rewrites segment layouts and stresses storage.

For critical data, ensure recent snapshots exist per current backup procedures. Do not treat snapshots as compensation for running force merge on the wrong scope or with insufficient disk.

### 12.2. Impact on incremental snapshots

Snapshots reuse segment files already present in the repository if unchanged. Force merge creates new segment files; the next snapshot must upload those new files.

Repeatedly force merging an index receiving writes can undermine incremental snapshot efficiency and consume extra time and storage. This is another reason to force merge only read-only indices.

### 12.3. Verifying snapshots after merge

Monitor:

- Snapshot duration.
- Bytes uploaded.
- Count of new files.
- Snapshot failures.
- Repository capacity.
- Restore time if testable.

Do not watch total index store size alone. Snapshot repositories and node disks follow separate lifecycles.

## 13. Performance planning and resource limits

### 13.1. Disk headroom

Before force merging, estimate:

- Store size per primary shard.
- Free disk on nodes hosting the shards.
- Other running merges.
- Recoveries/relocations that may move shards during the merge.
- Cluster disk watermarks.
- Snapshot repository capacity if snapshotting concurrently.

With `max_num_segments=1`, reserve worst-case temporary storage up to roughly three times shard size. Do not start if free disk barely equals the current index size.

### 13.2. CPU and I/O

Force merge reads and writes large data volumes. Monitor:

- CPU usage.
- Disk read/write throughput.
- I/O latency.
- Search latency.
- Indexing latency on other indices.
- Merge/`force_merge` task backlogs.
- Thread pool rejections if any.

### 13.3. Avoid bulk wildcard runs

Do not issue a broad wildcard request across hundreds of indices just to save typing. That can queue numerous shard merge tasks on the same nodes.

Instead:

1. Group indices by size.
2. Group by tier/node placement.
3. Run a small batch.
4. Monitor resources.
5. Expand only while the cluster stays healthy.

### 13.4. Force merge thread pool

Force merge uses a dedicated thread pool. Concurrency is capped to prevent all shards from saturating resources at once. Defaults and behavior can vary by Elasticsearch version.

Do not tune the thread pool as a first step. If queue backlogs persist, inspect disk/CPU bottlenecks and task counts first; raising concurrency can exhaust node disk or memory faster.

### 13.5. Segment merge and HNSW memory

Indices with vector fields may need to rebuild vector graphs during segment merges. Monitor memory usage and disk I/O when merging vector-heavy indices. If nodes previously hit memory pressure merging HNSW graphs, consider lowering concurrency or tuning per version-specific merge resource settings.

## 14. REST lab: force merge on an archive index

This lab creates an isolated index, writes sample data, inspects segments, blocks writes, runs force merge, and clears the write block. Use a test cluster or new lab index; never run on business indices.

### 14.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_force_merge_007"
~~~

These values are placeholders. Never commit API keys or expose secrets in URLs or logs. If an index with the same name exists, pick a different lab name.

### 14.2. Create the lab index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "1s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" },
        "category": { "type": "keyword" },
        "message": { "type": "text" },
        "event_time": { "type": "date" },
        "sequence": { "type": "long" }
      }
    }
  }'
~~~

Setting replicas to 0 is only to simplify a single-node lab. Production requires replicas according to availability needs.

### 14.3. Write multiple small batches

~~~bash
for batch in 1 2 3 4 5
do
  curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary @- <<NDJSON
{"index":{"_id":"event-$batch-1"}}
{"event_id":"event-$batch-1","category":"application","message":"service started batch $batch","event_time":"2026-11-01T10:00:00Z","sequence":$batch}
{"index":{"_id":"event-$batch-2"}}
{"event_id":"event-$batch-2","category":"security","message":"authentication event batch $batch","event_time":"2026-11-01T10:01:00Z","sequence":$((batch+10))}
NDJSON
done
~~~

Multiple small refreshes provide an opportunity to generate multiple segments in the lab. Actual segment counts depend on refresh/merge timing, so do not assume exact counts before inspecting.

### 14.4. Inspect segments before merge

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/segments/$INDEX?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Inspect JSON details:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Note `num_search_segments`, `num_committed_segments`, segment sizes, and `deleted_docs`.

### 14.5. Create deleted documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX/_doc/event-1-1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

You can update a document to create a new version:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/event-2-1?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "event_id": "event-2-1",
    "category": "application",
    "message": "service restarted",
    "event_time": "2026-11-01T11:00:00Z",
    "sequence": 200
  }'
~~~

Inspect `docs.deleted` before force merging. Lucene may report a different deleted doc count than the number of delete/update calls sent due to refresh and merge timing.

### 14.6. Block writes

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_block/write" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Wait for `acknowledged` and `shards_acknowledged` in the response. Once the write block is acknowledged, in-flight writes have completed per API semantics.

Check settings:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?filter_path=*.settings.index.blocks" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

### 14.7. Run asynchronous force merge

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_forcemerge?max_num_segments=1&wait_for_completion=false" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Save the task ID from the response. Monitor:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_tasks/YOUR_NODE_ID:YOUR_TASK_NUMBER" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Replace placeholders with the actual task ID. Force merge tasks cannot be canceled. Wait for the task to finish before continuing.

### 14.8. Inspect segments after merge

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

On a non-relocating lab shard with a successful merge, expect the segment count to drop significantly, potentially down to one segment. Check shard failures and task responses rather than relying on segment count alone.

### 14.9. Delete task record after completion

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_tasks/YOUR_NODE_ID:YOUR_TASK_NUMBER" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Run only after the task completes and needed output details are saved.

### 14.10. Remove write block

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "blocks": {
        "write": false
      }
    }
  }'
~~~

In the lab, remove the block so you can keep testing writes. In production, re-open writes only if the index is supposed to accept writes and routing/aliases are confirmed.

### 14.11. Test only_expunge_deletes

On another lab index with deleted documents, you can test:

~~~http
POST lab_force_merge_deletes_007/_forcemerge?only_expunge_deletes=true
~~~

Compare `docs.deleted` and segment counts before and after. Do not expect the segment count to drop to one.

### 14.12. Clean up the lab index

Delete only indices you created and no longer need:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire lab index. Never run it on business or shared indices.

## 15. Java and Spring Data Elasticsearch integration

### 15.1. Elasticsearch Java API Client

Force merge has a corresponding client API. Synchronous example:

~~~java
ForceMergeResponse response = client.indices().forcemerge(f -> f
    .index("orders-2026.11.01")
    .maxNumSegments(1)
    .waitForCompletion(true)
);
~~~

Asynchronous example:

~~~java
ForceMergeResponse response = client.indices().forcemerge(f -> f
    .index("orders-2026.11.01")
    .maxNumSegments(1)
    .waitForCompletion(false)
);

String taskId = response.task();
~~~

Builder names and response types depend on the Java API Client version. Check the generated client in use. Do not treat a request returning a task ID as a completed merge.

### 15.2. Coordinating maintenance in an application

A maintenance service can:

1. Verify the index is no longer the write index.
2. Verify the index write block is enabled.
3. Check disk headroom and cluster health.
4. Read segment stats before merging.
5. Submit an async force merge.
6. Poll task status at a bounded interval.
7. Read segment stats after merging.
8. Audit-log results and errors.
9. Remove the write block only when policy allows.

Never expose a public API allowing arbitrary force merges on arbitrary indices. This is a maintenance operation requiring dedicated roles and safeguards.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories and `ElasticsearchOperations` for document operations. Force merge is an Index Management API; depending on the Spring Data version, use the Elasticsearch Java API Client configured alongside the application.

If existing abstractions do not expose force merge, call the dedicated client from a maintenance service. Avoid running force merge inside end-user request paths.

### 15.4. Error handling

Applications should distinguish:

- Index does not exist or is closed.
- Insufficient maintenance privileges.
- Index unexpectedly blocked/read-only.
- Shard unavailable or relocating.
- Disk watermark/resource pressure.
- Force merge task already running.
- Task completed with shard failures.
- Client timeout while the task continues running.

If a client times out, inspect task status before resubmitting. Force merge tasks cannot be canceled; blind retries can make maintenance hard to control.

## 16. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Force merge slows indexing | Index still accepts writes or merge competes for CPU/I/O | Roll over, set read-only, and move maintenance to warm tier |
| Disk spikes sharply during merge | New segment written while old segments remain | Reserve temporary disk, monitor watermarks |
| Search worsens after force merge | Oversized segment, accumulating soft deletes, or cache shift | Check post-merge writes, `deleted_docs`, and query latency |
| Deleted docs grow after force merge | Index still updated/deleted and large segments skip regular merges | Stop writes to old index; roll over to new index |
| Snapshots grow in size | Force merge rewrites segment files | Avoid repeated merges on writable indices |
| Task never seems to finish | Checking wrong task ID or long-running task | `GET` the exact `_tasks/<task_id>` |
| Cannot cancel a running merge | Force merge tasks are non-cancellable | Evaluate before running; let the task finish |
| Segment count does not reach 1 | Relocating shard, shard failure, or best-effort behavior | Check task response and shard state |
| `only_expunge_deletes` barely shrinks segment count | Only merges segments containing deleted docs | Use `max_num_segments` if reducing total shard segments |
| Data stream force merge hits write index | Target too broad | Target specific old backing indices or use ILM |
| ILM force merge backlog | Many indices enter phase together or thread pool/resources limited | Stagger rollout/phase timing and monitor queues |
| High memory merging vector indices | HNSW graphs must be rebuilt | Reduce concurrency, monitor merge memory and page cache |
| Synchronous merge request hangs | Client waiting on merge completion | Use `wait_for_completion=false` and monitor task |
| Write block fails to enable | Index state/permissions or shard acknowledgement issue | Check response, cluster health, and privileges |
| Index still accepts writes after maintenance | Wrong index blocked or alias points elsewhere | Check alias/data stream write target and index settings |

### 16.1. Diagnostic sequence

1. Identify the exact index and shards to merge.
2. Verify the index is no longer a write target.
3. Verify the write block and alias/data stream routing.
4. Read segment stats, deleted docs, and store size.
5. Check free disk and disk watermarks on nodes hosting shards.
6. Check running merge/`force_merge` tasks.
7. Run async force merge on a small scope.
8. Inspect task results and shard failures.
9. Re-read `_segments` to confirm.
10. Measure search latency and snapshot cost post-maintenance.
11. If writes occurred post-merge, check for soft-delete accumulation.
12. Never retry a force merge while the previous task is still running.

## 17. Pre-force-merge checklist

- [ ] Identified the exact target index.
- [ ] Index has rolled over if it was previously a write index.
- [ ] Alias/data stream write target moved to a new index.
- [ ] Old index no longer receives writes.
- [ ] Write block enabled and confirmed acknowledged.
- [ ] Recorded segment count and `deleted_docs` before merging.
- [ ] Checked primary shard size and replica placement.
- [ ] Hosting nodes have sufficient disk headroom.
- [ ] Reserved temporary disk up to roughly 3x shard size when merging to 1 segment.
- [ ] CPU, disk I/O, and search SLOs have maintenance budget.
- [ ] Snapshot policy and restore capability checked.
- [ ] Selected `max_num_segments` or `only_expunge_deletes` matching the goal.
- [ ] Not accidentally targeting broad wildcards or the data stream write index.
- [ ] Selected appropriate `wait_for_completion` setting.
- [ ] Aware that force merge tasks cannot be canceled.
- [ ] Have task ID and monitoring procedure ready.
- [ ] Checked shard failures after task completion.
- [ ] Compared segment stats before and after.
- [ ] Measured search latency post-merge.
- [ ] Index will not be reopened to writes unintentionally.
- [ ] ILM policy does not trigger many concurrent force merges.
- [ ] For `dense_vector`/HNSW, accounted for memory and graph rebuild costs.
- [ ] Not running periodic force merges on indices receiving updates/deletes.

## 18. Self-check questions

1. What is a Lucene segment, and why are segments immutable?
2. How does background merge differ from force merge?
3. How does force merge differ in purpose from refresh, flush, and shrink?
4. Why is force merge well suited to indices after rollover?
5. What does `max_num_segments=1` request?
6. How does `only_expunge_deletes` differ from `max_num_segments`?
7. Why does Elasticsearch recommend force merging only on read-only indices?
8. What risk do segments larger than 5 GB pose regarding soft deletes?
9. Why can continued updates/deletes raise disk usage after force merge?
10. Why can snapshots become costlier after segments are rewritten?
11. Why reserve temporary disk up to roughly three times shard size?
12. What does `wait_for_completion=false` return?
13. Can a force merge task be canceled?
14. Why should you avoid retrying while an earlier task is still running?
15. How do you use a write block to prevent writes during maintenance?
16. How do CAT segments and the `_segments` API differ in intended use?
17. Does force merge guarantee every shard shrinks to one segment?
18. How can the ILM warm phase automate force merging?
19. Why should you avoid bulk force merges using wildcards?
20. How can vector HNSW graphs increase merge memory consumption?
21. Design a rollout for a data stream with older backing indices.
22. Design a dashboard tracking force merge tasks, segment counts, and disk headroom.
23. When should you pick `only_expunge_deletes` over `max_num_segments=1`?
24. Design a rollback if a write block is enabled on the wrong index.

## 19. Official references

- [Elasticsearch — Force merge API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): `max_num_segments`, `only_expunge_deletes`, `flush`, `wait_for_completion`, tasks, and resource limits.
- [Elasticsearch — Force merge ILM action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-forcemerge): force merge in hot/warm phases, `max_num_segments`, and performance considerations.
- [Elasticsearch — Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management): rollover, read-only, warm phase, force merge, and delete lifecycle.
- [Elasticsearch — Index blocks](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-block): write block and read-only settings.
- [Elasticsearch — Add index block API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-add-block): blocking writes and waiting for shard acknowledgement.
- [Elasticsearch — Get index segments API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-segments): segment count, size, deleted docs, and shard state.
- [Elasticsearch — CAT segments API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): inspecting segments in terminal/Kibana.
- [Elasticsearch — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): background merge, scheduler, and segment behavior.
- [Elasticsearch — Merge resource limits](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/merge-settings): disk watermarks, merge thread pool, and memory limits.
- [Elasticsearch — Index operations reference](https://www.elastic.co/docs/manage-data/data-store/index-operations-reference): overview of force merge, refresh, flush, and index operations.

**Key takeaway:** Background merge is the automatic mechanism maintaining segments while an index is active. Force merge is heavy maintenance that should only run after rollover on read-only indices. `max_num_segments` controls target segment count; `only_expunge_deletes` focuses on segments containing deleted docs. Block writes, verify disk headroom, monitor tasks and segment stats, and re-measure search/snapshot behavior upon completion.
