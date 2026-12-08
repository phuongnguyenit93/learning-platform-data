# Reindexing with Aliases and Handling Changes During Cutover

When changing mappings, analyzers, primary shard counts, or document structures, Elasticsearch usually requires creating a new index and migrating data from the old index to the new one. The `_reindex` API copies documents, while aliases allow applications to keep targeting a stable logical name across physical index swaps.

The hardest part is handling changes occurring while reindexing is underway. `_reindex` reads source data from a search context; it does not automatically capture subsequent inserts, updates, or deletes happening after reading begins. If applications continue writing to the old index, the new index can miss new documents or hold stale values. Therefore, reindexing must be coordinated with a maintenance window, CDC/outbox, or a version-ordered sync mechanism before switching aliases.

## 1. Physical Index and Alias Model

Applications should access indexes through stable aliases rather than hardcoding physical index names:

| Component | Example | Role |
|---|---|---|
| Old index | `products-v1` | Serving live traffic prior to migration |
| New index | `products-v2` | Receiving reindexed data with updated mappings/settings |
| Read alias | `products-read` | Logical name applications query |
| Write alias | `products-write` | Logical name applications write documents to |

With a single index, one alias can serve both reads and writes if `is_write_index` is configured appropriately. Separating read and write aliases offers clearer control, particularly across multiple indexes or data streams.

```mermaid
flowchart LR
    APP[Application] --> RA[products-read]
    APP --> WA[products-write]
    RA --> OLD[products-v1]
    WA --> OLD
    OLD -->|_reindex| NEW[products-v2]
    CDC[CDC / outbox] --> NEW
    NEW -->|atomic alias switch| RA2[products-read]
    NEW --> WA2[products-write]
```

Before cutover, both aliases may point to `products-v1`. After cutover, aliases switch to `products-v2` within a single `_aliases` request. Applications continue calling the exact same alias names without updating index names across services.

An alias is not a data copy and does not automatically synchronize two indexes. Aliases merely route requests to whichever index is configured at request execution time.

## 2. When Is Reindexing Necessary?

Typical scenarios requiring a new index:

- Changing field types, such as `text` to `keyword`, `integer` to `long`, or `object` to `nested`.
- Changing analyzers or normalizers that alter indexed tokens.
- Modifying document structures or field names via ingest pipelines/scripts.
- Changing primary shard counts or index topology per capacity plans.
- Normalizing legacy data, adding computed fields, or dropping obsolete fields.
- Creating an index for a new schema version to roll out application changes safely.

Some settings changes can be applied dynamically to an existing index; not every change requires reindexing. Before creating a new index, verify whether the change is truly incompatible and check mapping/setting update rules for your Elasticsearch version.

## 3. Preparing the Destination Index Before Running `_reindex`

`_reindex` copies documents from source to destination; it does not automatically copy source settings, mappings, aliases, lifecycle policies, or templates. Create the destination index beforehand with the desired configuration.

Example creating a new index with standardized mappings:

```http
PUT products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" },
      "source_version": { "type": "long" }
    }
  }
}
```

The shard, replica, and refresh interval settings are examples; pick values based on data size, throughput, fault tolerance, and search visibility needs. If custom analyzers are required, declare them under `settings.analysis` before defining field mappings referencing them.

Verify mappings and settings after creation:

```http
GET products-v2/_mapping
GET products-v2/_settings
```

Never start reindexing before confirming the destination index has the exact intended field types, analyzers, dynamic mapping policy, and alias/write configuration. If source documents contain fields incompatible with destination mappings, bulk reindexing can suffer widespread item failures.

## 4. Capturing Initial Alias State

Before migrating, record current aliases and physical indexes:

```http
GET _alias/products-read
GET _alias/products-write
GET _cat/indices/products-*?v
```

If aliases do not exist yet, create them pointing to the old index:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

If aliases already exist and serve active traffic, do not recreate them casually. Inspect all target indexes behind the aliases, the current write index, and every application referencing those alias names.

When an alias spans multiple indexes, designate the write index explicitly. Writing to a multi-index alias without an active write index will be rejected.

## 5. Running Reindex Synchronously or Asynchronously

### Simple Reindex

For small datasets with brief execution times, wait for the API to finish:

```http
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Responses report metrics such as `total`, `created`, `updated`, `deleted`, `batches`, `version_conflicts`, `noops`, `failures`, and `took`. Always inspect `failures` and `version_conflicts`, not just `created`.

### Running Reindex as an Async Task

For large datasets, run asynchronously to obtain a task ID and track progress:

```http
POST _reindex?wait_for_completion=false&slices=auto&requests_per_second=1500
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

`wait_for_completion=false` returns a task ID for monitoring. `slices=auto` lets Elasticsearch parallelize across shards; actual speedup depends on shard count, document size, CPU, disk, and current workload. `requests_per_second` throttles reindexing to limit cluster impact.

Sample initial response:

```json
{
  "task": "node-01:123456"
}
```

Monitor the task:

```http
GET _tasks/node-01:123456
```

Or list active reindex tasks:

```http
GET _tasks?detailed=true&actions=*reindex
```

To slow down or speed up a running task, use the rethrottle API with its task ID:

```http
POST _reindex/node-01:123456/_rethrottle?requests_per_second=500
```

`-1` removes throttling on supported versions. Verify the API reference for your running Elasticsearch version before applying.

### Cancelling a Task

If a task causes excessive load or runs with wrong parameters:

```http
POST _tasks/node-01:123456/_cancel
```

Cancellation executes asynchronously. Confirm the task has stopped and inspect the destination index before restarting. A cancelled reindex leaves partial data behind; drop/recreate the destination index or use an explicit resume strategy. Never treat a cancelled task's destination index as clean.

## 6. Filtering and Transforming Data During Reindex

Limit source documents using a query:

```http
POST _reindex
{
  "source": {
    "index": "products-v1",
    "query": {
      "term": {
        "status": "ACTIVE"
      }
    }
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Rename fields, add fields, or normalize data using a script:

```http
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.product_id = ctx._id; ctx._source.remove('legacy_name');"
  }
}
```

Scripts execute per document and can add significant CPU cost. Test on a small subset, validate field types, and inspect `failures` before running across an entire index.

Do not use reindex scripts to replace complex transformation pipelines without evaluating retryability, determinism, and rerunnability. Scripts should yield identical outputs for identical inputs so migrations remain verifiable.

## 7. `_reindex` Does Not Automatically Sync Subsequent Changes

This is the most critical aspect of live-write migrations. Reindex reads documents from the source via a search/scroll context. It does not subscribe to subsequent changes and will not copy new updates or deletes to the destination.

Example race condition:

1. Reindex reads document `p-100` with `price=100` from source.
2. Application updates source to `price=120`.
3. CDC writes `price=120` into the destination index.
4. Reindex delivers its earlier read `price=100` to the destination after CDC.
5. Destination reverts to the stale value `price=100`.

Deletes face a similar hazard: if CDC deletes a document from the destination before reindex delivers the older snapshot copy, reindex can resurrect the deleted document. Never assume running reindex and CDC concurrently is safe without explicit ordering/version guards or a replay plan.

## 8. Strategies for Handling Changes During Reindex

### Strategy A: Pause Writes During a Maintenance Window

This is the simplest option if write downtime is acceptable:

1. Announce maintenance and stop accepting new writes at the application layer.
2. Wait for in-flight write requests to complete.
3. Block writes on the old index if extra protection at the Elasticsearch layer is desired.
4. Run reindex from the old index to the new index.
5. Validate counts, mappings, sample records, and queries.
6. Switch read/write aliases to the new index in a single atomic request.
7. Verify application reads and writes succeed, then reopen write traffic.

You can set a write block on the old index as an extra safeguard:

```http
PUT products-v1/_settings
{
  "index.blocks.write": true
}
```

A write block rejects direct writes to the old index, including writes routed via aliases pointing to it. It does not automatically stop database producers or queues; coordinate application and consumer layers before enabling the block.

To re-enable writes to the old index during a rollback, clear the block per plan:

```http
PUT products-v1/_settings
{
  "index.blocks.write": null
}
```

The advantage is straightforward ordering. The drawback is that write downtime scales with reindex and validation duration.

### Strategy B: Buffer CDC/Outbox and Replay After Reindex

This fits systems that must continue accepting writes:

1. Establish watermark `T0` using the source's consistent snapshot/CDC mechanism.
2. Start capturing inserts, updates, and deletes from `T0` in a durable log or outbox stream.
3. Run reindex from the old index to the new index.
4. While reindex runs, buffer CDC without applying it to the new index to avoid racing against snapshot copies.
5. Once reindex completes, replay CDC starting from `T0` in per-document order.
6. Continue consuming until caught up to the log tail.
7. Establish barrier `T1`; if strict consistency is required, briefly pause writes and wait for all events up to `T1` to apply.
8. Switch aliases and continue CDC writes to the new index.

A mandatory prerequisite is that the log/queue retains all events throughout reindex and replay. If retention expires before consumers catch up, a fresh snapshot/recovery process is required.

### Strategy C: Concurrent Writes with a Source Version Guard

CDC and reindex can apply concurrently if every write carries a monotonically ordered per-document source version. Elasticsearch external versioning rejects operations carrying versions older than the stored document.

Example bulk index action:

```http
POST _bulk
{"index":{"_index":"products-v2","_id":"p-100","version":43,"version_type":"external_gte"}}
{"product_id":"p-100","price":120,"source_version":43}
```

If CDC already wrote version 43, a reindex copy at version 42 arriving later is rejected. If version 42 arrives first, version 43 overwrites it cleanly with newer state. `external_gte` allows equal versions; choose `external` with appropriate retry handling if duplicate versions must also be rejected.

Not every reindex workflow carries source versions natively. Default `_reindex` has no awareness of business revisions inside `_source`; if relying on version guards, verify source documents carry reliable versions and configure API versioning/destination parameters properly. Never use the source index's `_seq_no` as a business version on the destination index.

In particular, external version guards on deletes require tombstones. If a delete event physically deletes a document before reindex copies an older version, the destination no longer has a current version to compare against. Retain versioned tombstone documents or buffer/replay deletes after reindex. Adopt concurrent apply only after testing inserts, updates, deletes, and out-of-order arrivals.

## 9. Controlling Conflicts and Existing Data at the Destination

If the destination already holds documents with matching `_id`, reindex overwrites or skips depending on `version_type` and `op_type`. Choose behavior explicitly:

| Option | Behavior | When Appropriate |
|---|---|---|
| Default (`internal`) | Uses Elasticsearch internal versioning; destination documents may be overwritten | Fresh destination with no concurrent writes |
| `op_type: create` | Creates only if ID does not exist; conflicts if present | Prevent reindex from overwriting documents already written by CDC, noting delete/tombstone caveats |
| `version_type: external` | Accepts only versions strictly greater than current | Ordered source versions passed accurately |
| `version_type: external_gte` | Accepts versions greater than or equal to current | Idempotent same-version replays where payloads are immutable |

Example using `op_type: create`:

```http
POST _reindex
{
  "source": { "index": "products-v1" },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  },
  "conflicts": "proceed"
}
```

`conflicts: proceed` allows reindex to continue on version conflicts, though the response must still be inspected. Never treat all conflicts as unconditional successes: a conflict may reflect a document already updated by CDC, or it could indicate duplicate data or unexpected state. `op_type: create` does not by itself guard against deletes that occurred before reindex creates the document.

## 10. Atomic Alias Cutover

Once the new index is verified and change streams have caught up, switch aliases in a single `_aliases` request. All remove/add actions in one request execute atomically at the cluster-state level.

Example switching both read and write aliases:

```http
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

If an alias currently spans multiple indexes, enumerate all actions and the intended write index explicitly. Avoid removing an alias from the wrong index or adding the new index while forgetting to unset the old write index.

Verify after cutover:

```http
GET _alias/products-read
GET _alias/products-write
GET _cat/indices/products-*?v
```

Run read and write smoke tests through the aliases, verifying document IDs, mappings, and search results. An alias swap does not automatically ensure in-flight requests started prior to the swap have finished; drain in-flight writes or handle retries per application design.

## 11. Pre- and Post-Cutover Validation

Never rely solely on the `created` count in the reindex response. Validate across multiple layers:

| Check | Purpose |
|---|---|
| Document counts | Catch overall volume discrepancies |
| ID/key sampling | Catch missing, duplicate, or mis-keyed documents |
| Field checksums/hashes | Compare key content between source and destination |
| Source versions | Confirm destination did not regress to older state |
| Deletes/tombstones | Confirm deleted documents were not resurrected |
| Mappings/settings | Confirm destination has expected schemas and analyzers |
| Query regressions | Confirm searches, sorts, aggregations, and filters behave accurately |
| CDC lag/failures | Confirm all events through cutover watermark applied cleanly |
| Cluster health | Confirm shards are active with zero critical errors |

Preliminary document counts:

```http
GET products-v1/_count
GET products-v2/_count
```

If the destination uses soft deletes, filtering, or transformations, compare counts over the exact same logical set. Equal counts do not guarantee matching document contents.

Sample specific documents by ID:

```http
GET products-v1/_doc/p-100
GET products-v2/_doc/p-100
```

Compare business fields, source versions, statuses, and transformed fields. For large datasets, partition/hash for systematic reconciliation instead of checking only a handful of random documents.

## 12. Rolling Back After Alias Cutover

Retain the old index for an observation window. If mapping or query bugs surface after cutover, aliases can swap back to the old index via an identical atomic request.

However, rolling back aliases does not restore new data written into `v2` after cutover. Before rolling back, verify:

- Did applications keep writing to `products-v2` after cutover?
- Are those mutations still available in CDC/outbox to replay into `products-v1`?
- Is there a validated dual-write or reverse-sync mechanism?
- Is any loss of recent writes acceptable during a recovery window?

Keeping the old index synced in parallel during the rollback window makes rollbacks easier, at the cost of extra write load and complexity. Without parallel sync, replay new mutations into the old index before or immediately after swapping aliases back. Never delete `v1` until the rollback window closes and data is confirmed.

## 13. Monitoring and Throttling Reindex

Reindex competes for CPU, disk I/O, heap, network, and search/indexing thread pools against production traffic. Monitor:

- Task progress: `total`, `created`, `updated`, `batches`, `version_conflicts`, `failures`.
- Elapsed runtime and documents-per-second throughput.
- CPU, heap, GC pauses, and disk latency.
- Search/write thread pool queues and rejections.
- CDC lag, queue depth, and DLQ counts.
- Live application search latency and error rates.

Adjust throttling dynamically:

```http
POST _reindex/node-01:123456/_rethrottle?requests_per_second=300
```

Lower `requests_per_second` when production latency or rejections climb. Increase speed only when cluster capacity has headroom and CDC consumers keep up. `slices=auto` is not always faster; too many slices increase overhead and resource contention.

If reindex impacts users, prioritize lowering throttle/concurrency or pausing per runbook rather than scaling cluster hardware mid-incident. Never restart a node running reindex arbitrarily to "reset" a task.

## 14. Complete Migration Workflow

A controlled migration can be structured in phases:

1. **Assessment:** Identify source index, aliases, current mappings, size, write rate, and downtime constraints.
2. **Destination design:** Author mappings, settings, and index templates for the new index version.
3. **Consistency strategy:** Pick maintenance window, CDC buffer/replay, or concurrent version guards.
4. **Capture setup:** If using CDC, establish watermark `T0`, durable retention, and delete handling.
5. **Execute reindex:** Set slices, throttling, and filters/scripts as needed; record task ID.
6. **Monitor:** Watch task progress, failures, conflicts, and cluster load.
7. **Catch-up:** Replay CDC or sync deltas through watermark `T1`; resolve DLQ items per policy.
8. **Validation:** Reconcile counts, IDs, content, source versions, deletes, mappings, and queries.
9. **Cutover:** Drain in-flight writes if needed, atomically swap read/write aliases, and run smoke tests.
10. **Observe:** Monitor latency, error rates, CDC lag, and data post-cutover.
11. **Rollback window:** Retain old index and reverse-sync path if rollback is needed.
12. **Cleanup:** Delete the old index only after the rollback window closes with data owner sign-off.

## 15. Common Incidents

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New index misses newly created documents | Reindex ignores inserts occurring after start | Replay CDC/outbox or run delta catch-up |
| Fresh documents overwritten by older data | Reindex and CDC wrote same ID without version guard | Buffer/replay after reindex or enforce ordered source versions |
| Deleted documents reappear | Reindex sent stale snapshot after delete | Replay deletes after reindex; enforce tombstones/version guards |
| Reindex returns many `failures` | Mapping mismatch, script error, or resource rejection | Classify failing items, fix mapping/script, and re-run safely |
| Rising `version_conflicts` | Destination holds matching ID/version or CDC wrote first | Inspect source versions and content; never ignore blindly |
| Reindex task is slow | Low throttle, many shards, busy disk/CPU | Measure capacity, tune throttle/slices |
| Cancelled task left partial data in destination | Cancellation does not roll back committed batches | Drop/recreate destination or follow verified resume plan |
| Alias points to wrong write index | Missing or multi-index `is_write_index` config | Inspect `_alias`, fix in one atomic `_aliases` request |
| Post-rollback write loss | Old index missed mutations occurring after cutover | Replay CDC/reverse-sync before serving traffic |

## 16. Pre-Cutover Checklist

- [ ] Current source index and aliases are documented.
- [ ] Destination index is created with verified mappings/settings.
- [ ] Strategy for handling concurrent writes during reindex is selected and tested.
- [ ] CDC/outbox watermarks and retention are confirmed if used.
- [ ] Reindex task completed and all `failures` are resolved.
- [ ] Version conflicts are explained, never ignored arbitrarily.
- [ ] Updates and deletes occurring during migration are caught up.
- [ ] Destination is reconciled for counts, keys, content, and source versions.
- [ ] Queries, sorts, aggregations, and analyzers pass regression tests.
- [ ] CDC lag meets cutover threshold; DLQ items are dispositioned.
- [ ] In-flight writes are drained or safely handled.
- [ ] Read/write aliases swap in a single atomic `_aliases` request.
- [ ] Read/write smoke tests pass via new aliases.
- [ ] Old index is retained alongside a rollback/catch-up plan.
- [ ] Old index cleanup occurs only after the rollback window ends.

Reindexing migrates documents onto updated schemas, while aliases keep access names stable for applications. To migrate without losing or regressing data, handle changes occurring after reindex starts explicitly—by pausing writes, buffering and replaying CDC, or enforcing verified source version guards across updates and deletes. Once validation passes, switch aliases atomically, monitor post-cutover health, and keep a rollback path open before deleting the old index.
