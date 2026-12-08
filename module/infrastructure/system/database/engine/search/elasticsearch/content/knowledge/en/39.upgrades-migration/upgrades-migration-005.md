# Reindexing Data Incompatible with the Target Version

When upgrading Elasticsearch or migrating data to a new cluster, existing indices may no longer be compatible with the target version. Common causes include indices created by too old a major version, mappings with field types that are no longer suitable, changed analyzers or plugins, or applications needing a document schema transformation. In these cases, the safe approach is usually to create a new index with the target version's mappings and settings, then read documents from the source and reindex them using the Reindex API.

Reindexing rebuilds the inverted index and search structures from the `_source` content of the source index. This ensures data is indexed using the new mappings, analyzers, and configuration. Reindexing is not an in-place version upgrade operation and does not automatically copy all index settings. You must explicitly design the source, destination, data transformations, catch-up for new writes, verification, and cutover.

## 1. When Is Reindexing Needed?

Consider reindexing when you need to change the structure or the way Elasticsearch indexes data in ways that cannot be applied safely to the existing index.

| Cause | Example | Remediation |
|---|---|---|
| Index created by an old version | Index from a major version no longer supported for direct opening by target | Follow a supported upgrade path or reindex from a compatible source cluster |
| Mapping changes | Changing `text` to `keyword`, changing numeric types, adding `nested`, or adjusting `date` format | Create a new index with the right mapping, then reindex |
| Analyzer changes | Need new tokenizers, filters, synonyms, or normalizers | Create a new index with new analysis settings and reindex |
| Document model changes | Splitting fields, renaming fields, normalizing data, or merging fields | Use a script or ingest pipeline during reindex |
| Plugin or feature changes | Old plugin incompatible with target version or changing vector storage layout | Prepare compatible plugin/feature and migrate to a new index |
| Cluster or hardware migration | Moving to a new cluster, another region, or a new topology | Controlled remote reindex or ETL pipeline |

Not every Elasticsearch upgrade requires reindexing. If the target version supports reading existing indices along the published upgrade path, you can upgrade the cluster using standard procedures and keep existing indices intact. Reindexing is typically needed when the index format is incompatible, when mapping/analyzer changes cannot be applied in place, or when you intentionally rebuild data.

Distinguish two concerns:

- **Cluster upgrade:** upgrading binaries, nodes, cluster metadata, and operational components along a supported upgrade path.
- **Data reindex:** creating a new index and reindexing documents according to target mappings/settings.

Reindexing does not replace a cluster upgrade procedure. An index that is too old may fail to open on the target cluster, preventing local `_reindex` from reading the source. In that scenario, upgrade the source cluster through supported intermediate versions or use remote reindex from a compatible source cluster according to the Elasticsearch version matrix.

## 2. Identifying the Exact Incompatibility

Before creating a new index, pinpoint whether the incompatibility lies in the index format, mappings, analyzers, plugins, documents, or application APIs. Inspect the source cluster and index:

```http
GET /
GET /_cat/nodes?v
GET /_cat/indices?v
GET /products-v1/_settings?include_defaults=true
GET /products-v1/_mapping
GET /products-v1/_alias
GET /_cluster/health?pretty
```

Record at a minimum:

- Source and target Elasticsearch versions, plus the source index creation version if determinable.
- Primary shard count, replica count, shard health, and data size.
- Mappings, dynamic templates, analyzers, normalizers, synonyms, and related custom plugins.
- Aliases, write index, routing, ingest pipelines, index templates, and lifecycle policies.
- Fields with heterogeneous data or data incompatible with target mappings.
- New write rate, retention of event logs/CDC, and how long migration can remain open.

The Field Capabilities API checks whether a field has different types across multiple indices:

```http
GET /products-v1/_field_caps?fields=product_id,price,created_at,status
```

If multiple source indices share a field name with differing types, normalize them before merging into one target index. For example, if `price` is `long` in one index and `keyword` in another, direct reindexing can fail or produce bad data unless explicitly converted.

### Checking `_source`

Reindexing reads document content from `_source`. If the source index disables `_source`, or `_source` lacks needed fields due to source filtering or prior ingest pipelines, full documents cannot be reconstructed from the inverted index alone. Locate an authoritative copy in a database, data lake, suitable snapshot, or event source to rebuild.

Do not assume snapshots convert old index formats into new formats. Snapshots are a backup/restore mechanism subject to version compatibility rules; they do not turn a wrong mapping or unsupported index into a new structure. Check the snapshot compatibility matrix and run a test restore before relying on snapshots in a migration plan.

## 3. Planning Source, Destination, and Cutover Timing

A migration needs a starting point, checkpoints, and completion criteria. Clearly specify the source index, target index, selected data, how documents changing during reindex are handled, and how new writes shift to the target.

Example plan:

| Component | Illustrative Value |
|---|---|
| Source index | `products-v1` |
| Target index | `products-v2` |
| Read alias | `products-read` |
| Write alias | `products-write` |
| Migration start | Checkpoint `T0` or CDC offset `L0` |
| Reindex strategy | Background reindex, then replay changes from `L0` |
| Cutover | Brief writer pause, catch up CDC, verify, then swap aliases |
| Rollback window | Retain old index and record post-cutover changes |

Plan disk capacity for the target index, segment merges, translog, replicas, snapshots, and operational headroom. During reindex, source and target coexist; disk usage and I/O typically increase substantially. Size the target shard count for expected data volume and load rather than blindly copying the old shard count.

Before migration, take a verified snapshot of the source and check the repository. Snapshots protect fallback to original data; the reindex target should be deletable and recreatable in testing without impacting the source.

## 4. Creating the Target Index with New Mappings and Settings

Reindexing does not automatically copy mappings, analysis settings, shard counts, replicas, index templates, aliases, or lifecycle policies from the source. Create the target index beforehand with all required configuration.

Example creating a new product catalog index:

```http
PUT /products-v2
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword", "normalizer": "folded_keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "created_at": { "type": "date", "format": "strict_date_optional_time||epoch_millis" },
      "source_version": { "type": "long" }
    }
  }
}
```

This example normalizes `name` for accent- and case-insensitive exact queries while using `scaled_float` for price. Determine exact currency units, precision, and rounding rules before converting. If the source stores prices in the smallest currency unit such as VND or cents, you can keep `long` to avoid floating-point precision issues.

Verify the target index before reindexing:

```http
GET /products-v2/_settings
GET /products-v2/_mapping
GET /_cat/shards/products-v2?v
```

If using custom analyzers, synonym files, plugins, or ingest pipelines, verify all target nodes have compatible configurations and plugins. Do not allow some nodes to run differing analyzer/plugin versions, as shard allocation or reindexing can fail when shards move across nodes.

## 5. Choosing Local Reindex vs. Remote Reindex

Elasticsearch supports two common ways to read source data:

| Approach | Description | Best When |
|---|---|---|
| Local reindex | Source and destination reside in the same cluster | Source index opens on the cluster and only structural conversion is needed |
| Remote reindex | Target cluster reads documents from another source cluster | Moving across clusters where source and target versions have supported compatibility |

### Local Reindex

Local reindex applies when the source index opens on the cluster. The target index must exist before calling the API. Example:

```http
POST /_reindex?wait_for_completion=true
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

The source document's `_id` is preserved. `routing: keep` preserves source routing; if the system does not use custom routing, omit this field. Keeping routing is valid only when the old routing remains suitable for the target index's query patterns and shard distribution. If changing the routing strategy, choose and test the new routing assignment rather than copying it blindly.

`op_type: create` inserts only documents that do not already exist. This prevents overwriting existing target documents, though conflicts must be handled explicitly. If re-running a migration, define how to distinguish documents already copied in an earlier pass from documents holding newer data.

### Remote Reindex

Remote reindex lets the target cluster read documents from the source cluster over HTTP. Illustrative example:

```http
POST /_reindex?wait_for_completion=false
Content-Type: application/json

{
  "source": {
    "remote": {
      "host": "https://legacy-es.example:9200",
      "username": "reindex_reader",
      "password": "REPLACE_WITH_SECRET"
    },
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

Credentials in the example illustrate request structure only. Never store real passwords in source code, shell history, or documentation; use a secret manager or organization-approved security mechanism. The target cluster must allowlist connections to the source host according to the running version's allowlist settings. Setting names and remote reindex limits can vary across versions, so check documentation for your exact target version.

Remote reindex requires network reachability to the source cluster, appropriate read permissions for the user, and `_source` present on source documents. Check TLS, certificates, DNS, firewalls, timeouts, response size limits, and source cluster load capacity. Remote reindex does not bypass every compatibility boundary; confirm the source version is within the range the target supports reading.

If an old index cannot open on any compatible cluster, you may need to upgrade the source cluster through one or more supported intermediate versions before remote reindexing. Another option is extracting from the canonical source of truth and ingesting into the target index via the Bulk API.

## 6. Transforming Documents During Reindex

Reindexing can filter documents with a query, rename or derive fields with a script, and apply an ingest pipeline at the destination. Transformations should be deterministic, repeatable, and tested on a representative sample.

### Filtering Data with a Query

Example transferring only active products:

```http
POST /_reindex
Content-Type: application/json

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

Before filtering, confirm whether excluded documents must be archived, routed to another index, or deleted per business policy. Count matching documents on the source and compare with the target result.

### Renaming and Normalizing Fields with a Script

Example renaming legacy `product_name` to `name` and normalizing price:

```http
POST /_reindex
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.name = ctx._source.remove('product_name'); if (ctx._source.price_cents != null) { ctx._source.price = ctx._source.remove('price_cents') / 100.0; }"
  }
}
```

This is a simple example. For monetary values or high-precision conversions, use proper integer/decimal rules and check rounding errors. Scripts must handle missing fields, nulls, inconsistent types, and outliers. Test on a small document subset before running at full scale.

### Using an Ingest Pipeline

If normalization logic is shared between live writes and reindexing, place the logic in an ingest pipeline:

```http
PUT /_ingest/pipeline/products-v2-normalize
Content-Type: application/json

{
  "processors": [
    {
      "rename": {
        "field": "product_name",
        "target_field": "name",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "field": "schema_version",
        "value": 2
      }
    }
  ]
}
```

Attach the pipeline to the reindex destination:

```json
{
  "dest": {
    "index": "products-v2",
    "pipeline": "products-v2-normalize"
  }
}
```

Pipelines must be deterministic and compatible with every node that can execute ingest. When modifying a pipeline mid-migration, record the transformation version to track which documents were processed under which logic. If re-runs are needed, verify whether applying the pipeline multiple times is safe without producing incorrect fields or duplicating values.

## 7. Preserving Document ID, Routing, and Version

Stable identifiers ensure one document continues representing the same entity after migration. However, check `_id`, routing, and version, as they affect overwrites, queries, and ongoing sync.

### Document ID

By default, the Reindex API preserves the source document's `_id`. If a script changes `_id`, ensure the new key is unique and applied consistently by live writers as well. Never generate random UUIDs during migration, as the same entity would become a different document on every run.

### Routing

If the source uses custom routing, verify whether the target continues using the same routing strategy. The same `_id` with different routing routes operations to different shards. When changing routing, update all writers, readers, gets, updates, and deletes at cutover.

### Version

Reindex provides a `version_type` option at the destination. The default is `internal`, meaning Elasticsearch manages versions in the target index. If copying source `_version` is needed, you can evaluate `external`; understand version conflicts and test beforehand. `_seq_no` and `_primary_term` are shard-level concurrency metadata and are not preserved as a portable transaction history across indices.

If the source has a business-managed `source_version` field, keep it inside `_source` and use it for CDC or post-migration replay. Do not confuse Elasticsearch's internal `_version` with business revisions; they serve different scopes and purposes.

## 8. Throttling and Monitoring Reindex Tasks

Reindexing consumes CPU, heap, I/O, network, and merge resources. Running too fast can degrade active queries and writes. Start with small batches, monitor load, and scale up gradually.

Control batch size with `source.size`, parallelism with `slices`, and rate with `requests_per_second`:

```http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=500
Content-Type: application/json

{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

When `wait_for_completion=false`, the API returns a task ID. Track progress:

```http
GET /_tasks/<task_id>
```

Task output reports processed document counts, error counts, elapsed time, throttling status, and per-batch failures. To stop a task:

```http
POST /_tasks/<task_id>/_cancel
```

As load changes, you can adjust task speed using the rethrottle API appropriate for your running Elasticsearch version. Never assume a task finished simply because the client stopped waiting; check the task state and final summary.

Metrics to monitor while running:

- CPU, heap pressure, garbage collection, and thread pool rejections.
- Disk I/O, free space, translog, and segment merges.
- Network throughput between source and target.
- Production search latency and write latency.
- Bulk/reindex failures, version conflicts, processed document count, and task duration.
- Cluster health, unassigned shards, and active recoveries.

If the target experiences write rejections or search latency exceeds thresholds, lower `requests_per_second`, reduce concurrency, or pause the task. Do not increase slices blindly just to finish faster; excessive slices add overhead and resource contention.

## 9. Handling Errors, Conflicts, and Re-running Migrations

Reindex can complete partially and then encounter errors. Responses typically include counters such as `total`, `created`, `updated`, `deleted`, `batches`, `version_conflicts`, `noops`, and `failures`. Save the response and task output to determine the scope needing retry.

### Mapping or Parsing Errors

If a document fails target mapping, identify the offending field and payload. Either fix the mapping by recreating the target index if the field type cannot change in place, or update the script/pipeline to normalize the data. Never ignore bulk mapping errors just to make the task report completion.

### Version Conflicts

With `op_type: create`, documents already present in the target produce conflicts. This happens when re-running a partially completed migration. `conflicts: proceed` continues past version conflicts, but should only be used once you have verified existing documents are accurate copies or governed by separate update rules. It does not reconcile differing payloads and does not resolve mapping or script errors.

Example of an intentional re-run:

```http
POST /_reindex?wait_for_completion=true
Content-Type: application/json

{
  "conflicts": "proceed",
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

Before running, confirm the target contains only documents from this migration and conflicts are expected. If target documents might be updated by new writers, `create` avoids overwriting them; however, source documents created or modified during migration must still be brought over via CDC or a versioned catch-up pass.

### Transient Errors and Stopped Tasks

If a task is canceled or a node crashes, inspect task status and the target index. Reindex is not an atomic index-wide transaction; a subset of documents may already have been written. You can rerun using stable IDs, `op_type: create`, and an appropriate conflict policy, or delete a lab target and restart from scratch if no live data needs preserving.

Never delete a production target without verifying which writers have written to it. In migrations with concurrent writes, keep checkpoints and use `source_version` to determine which version is newer.

## 10. Syncing Changes Occurring During Reindex

Reindex reads source data over an extended duration. If applications keep updating the source index, documents modified after the scroll passes them will not reflect their latest state in the target. Documents deleted during reindex must also be reflected at the destination. Thus, a single reindex pass is insufficient to keep up with a continuously written source.

Three common strategies apply.

### Pausing Writes During Migration

Fits small datasets or planned maintenance windows. Pause writers, wait for in-flight requests to finish, run the full reindex, reconcile, and swap aliases. Simple, though it incurs write downtime for the duration of migration.

### Controlled Dual-Write

Applications write to both source and target within the same flow. This reduces post-backfill catch-up but introduces partial failures: a write may succeed on source and fail on target, or vice versa. Use an outbox, retries, event IDs, `source_version`, and reconciliation to detect drift. Do not treat two separate writes as one atomic transaction.

### Backfill Combined with CDC or Outbox

Usually the best fit for low-downtime migrations:

1. Establish source checkpoint `L0` and begin capturing all changes after `L0` via CDC or a transactional outbox.
2. Reindex the existing data snapshot into the target.
3. Replay changes after `L0` in source order, preserving event IDs and `source_version`.
4. Keep consuming CDC until the target catches up with the live stream.
5. Briefly pause writers, drain remaining events, and record the final checkpoint.
6. Reconcile data and swap aliases.
7. Enable writers on the target and monitor during stabilization.

The snapshot/CDC boundary must be consistent. Without a shared checkpoint, events can be missed between snapshot capture and change capture start. For delta events, preserve ordering; for full-state events, `source_version` allows ignoring older events.

## 11. Verifying Results After Reindex

A task reporting success only means reindex operations finished under API rules. Verify data and search behavior before cutover.

### Comparing Counts and Key Sets

Count documents across both indices:

```http
GET /products-v1/_count
GET /products-v2/_count
```

If using filters, routing, or scoped queries, apply the same logical scope on both sides. Matching counts do not prove identical documents; one missing and one extra document still yield the same count.

Reconcile business key sets per tenant or hash bucket. For large indices, split into small partitions to isolate mismatches and re-run only failed partitions. Do not use `_id` as the sole comparison key if ID rules changed during migration.

### Comparing Versions and Checksums

If the source has `source_version`, compare versions per entity. For key fields, compute checksums from a canonical representation of business data—such as tenant, product ID, name, price, and status. Use the exact same canonicalization rules on both source and target.

Do not hash raw JSON serializations carelessly, as field ordering, date formatting, decimal formatting, and Unicode normalization may differ. Normalize nulls, timezones, numbers, and field order before hashing.

### Comparing Mappings and Query Behavior

Check target mappings and `_field_caps`. Run a representative query suite covering exact matches, full-text search, sorting, ranges, aggregations, nested queries, and tenant filters. If analyzers changed, compare tokens or query outputs on a golden dataset to confirm relevance changes are intentional.

Reindexing rebuilds the inverted index using the target analyzer, but does not guarantee identical search results. Changes in tokenizers, synonyms, normalizers, similarity, field types, or default settings can alter hit counts and relevance ordering. Document expected changes and set acceptance thresholds.

### Refresh and Search Visibility

Successfully written documents may not appear immediately in search due to the refresh interval. Before comparing search results, wait for refresh or use `refresh=wait_for` in test environments. Avoid forcing frequent refreshes during large migrations, as this degrades indexing performance.

## 12. Cutover via Aliases and Rollback Planning

Applications should access indices via aliases so migrations can switch targets without renaming indices in every service. Example read and write aliases:

```http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

Alias actions within one request are applied as a single cluster state update. This example assumes old aliases point to `products-v1` and no writer writes directly to physical index names. Before cutover, confirm every application, job, ingest pipeline, and connector uses the appropriate aliases.

A safe cutover sequence:

1. Complete backfill and CDC catch-up.
2. Pause writers or enter a brief maintenance window.
3. Wait for in-flight requests to finish and record the final checkpoint.
4. Reconcile counts, business keys, `source_version`, checksums, and representative queries.
5. Switch read/write aliases to the target.
6. Send canary requests verifying reads and writes through aliases.
7. Resume writers and monitor errors, latency, indexing rate, and query behavior.
8. Retain the source index for the policy rollback window.

Rollback is not merely flipping aliases back to the source. If the target accepted updates after cutover, the source will be stale. Decide how to sync changes back, keep short-lived dual-write, or accept a write pause for reconciliation and backfill. Do not delete the source until the rollback window closes and target data is verified.

## 13. Reindexing into a Data Stream

If the target is a data stream, create the data stream and index template beforehand. Reindexing into a data stream requires create operations (`create`) because data streams are designed for append-only data. Do not treat reindexing into a data stream like updating existing documents.

For historical data, verify timestamps and data stream backing index lifecycles so documents land in appropriate backing indices. If historical data needs updates or deletes, verify supported policies and target the specific backing index per your running version's documentation. Do not assume regular aliases and data streams share identical write semantics.

## 14. Pre-Migration Checklist

1. Have you identified whether the incompatibility is index format, mapping, analyzer, plugin, or document schema?
2. Are source and target versions on a supported compatibility path for local/remote reindex?
3. Is `_source` enabled and does it contain all data needed to build new documents?
4. Has the source been snapshotted and restore verified?
5. Does the target index have the right mappings, analysis settings, templates, pipelines, aliases, and replicas?
6. Do transformation rules handle nulls, missing fields, bad types, and numeric precision?
7. Are `_id`, routing, `source_version`, and event IDs intentionally preserved or transformed?
8. Has reindex been tested on a small dataset and checked for task failures?
9. Are throttling, task monitoring, cluster load checks, and cancel mechanisms ready?
10. Is there a checkpoint/CDC stream or maintenance window so no new writes or deletes are missed?
11. Have counts, keys, versions, checksums, mappings, and query behaviors been reconciled?
12. Do cutover/rollback have an owner, timeline, and procedure for active writers?

## 15. Common Mistakes

- **Treating reindex as a cluster upgrade:** reindex only copies documents; it does not upgrade nodes, plugins, or cluster metadata.
- **Assuming target inherits source mappings:** the target index must be created first with accurate mappings and settings.
- **Skipping `_source` checks:** without `_source`, reindex cannot reconstruct complete documents.
- **Running reindex from an unopenable index:** local reindex cannot read a source index rejected by the target version; use intermediate upgrades or compatible remote reindex.
- **Ignoring task errors:** tasks can complete partially. Inspect `failures`, conflicts, and task status.
- **Overloading the cluster:** reindex can spike latency and write rejections. Throttle and monitor closely.
- **Missing changes occurring during reindex:** new updates/deletes may not reach the target. Use a maintenance window or CDC/outbox.
- **Comparing only counts:** equal counts do not prove identical documents. Reconcile keys, versions, and checksums.
- **Switching aliases too early:** the target may still lag behind the source or have mapping errors. Complete verification before cutover.
- **Rolling back without reverse sync:** the source may miss post-cutover writes. Plan the rollback data path before opening traffic.

Reindexing incompatible data is a controlled migration workflow: understand version limits, build the target index, transform documents deterministically, monitor tasks, catch up source changes, and verify before swapping aliases. By preserving IDs, routing, and `source_version` alongside a reliable checkpoint, the system can evolve storage layout and indexing behavior while maintaining business data consistency.
