# Reindexing into a New Index with New Mappings or Analyzers in Elasticsearch

## 1. Lesson Objectives and Context

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch supports indexing, full-text search, Query DSL, relevance scoring, aggregations, and vector search. Over a system's lifecycle, initial mappings or analyzers may no longer meet requirements: you may need to change field types, add multi-fields, improve Vietnamese search, swap tokenizers, adjust synonyms, drop legacy fields, or re-shard primary shards.

Such changes generally require a **new index**. You create a destination index with the new mappings/settings, **reindex** documents from the old index into the new one, validate the results, and switch the application to the target via aliases.

After this lesson, you will be able to:

- Explain when reindexing is required and distinguish reindex from update-by-query, snapshot/restore, and split/shrink.
- Design mappings, analyzers, settings, and aliases for the destination index before loading data.
- Use the `_reindex` REST API to copy documents, filter data, transform fields, and preserve routing.
- Run reindex asynchronously, monitor tasks, throttle speed, and handle errors/conflicts.
- Understand why a single reindex run does not automatically sync creates/updates/deletes occurring after start time.
- Design migrations with short or near-zero downtime using write fences, outbox/CDC, and catch-up.
- Reconcile data, mappings, analyzers, queries, aggregations, performance, and recoverability before cutover.
- Perform controlled read/write alias cutover and prepare practical rollback plans.
- Structure migrations in Java/Spring Boot applications without coupling business logic to physical index names.

> **Core principle:** Reindex is the process of **reading documents from a source and re-indexing them into a destination**. It does not automatically copy mappings, analyzers, index settings, aliases, templates, or new changes arriving after the task starts. Prepare the destination index and data-sync plan before running.

## 2. Why Do You Need a New Index?

Elasticsearch builds inverted indices and search data structures based on the mappings, analyzers, and settings active when documents are indexed. Once those structures exist on disk, not all components can be modified dynamically.

Common scenarios:

| Requirement | Why a new index is needed | Example |
|---|---|---|
| Change field type | Data types dictate how index structures and doc values are built | `price` from `double` to `long` in minor currency units |
| Change index-time analyzer | Terms in the old inverted index are not automatically regenerated | `standard + lowercase` to an analyzer with `asciifolding` or a different tokenizer |
| Add fields/multi-fields for existing data | Old documents lack indexed values for the new field | Adding `name.folded` or `title.autocomplete` |
| Change normalizer | Old keyword values are not normalized under new rules | Normalizing codes or category names |
| Change object/nested mapping | Existing index structure cannot be converted arbitrarily | Object array needing element correlation converted to `nested` |
| Change primary shard count | `number_of_shards` is a static index setting | Moving from 2 primary shards to 6 primary shards |
| Remove a field from schema | Removing keys from documents does not delete the field definition from the mapping | Dropping `legacy_label` from the new mapping |
| Change vector strategy | Vector fields, dimensions, or index types may require redesign | Changing embedding dimensions or vector config |

### 2.1. What Can Be Changed Directly?

Some index settings like `number_of_replicas` or `refresh_interval` can be updated dynamically. Some mappings can accept newly added fields. However, **adding a mapping** does not retroactively generate indexed values for existing documents.

For example, adding a `name.folded` multi-field to a mapping can succeed, yet older documents will not be re-indexed for that new field automatically. Queries targeting `name.folded` will not return older documents just because the mapping now exists.

### 2.2. How Reindex Differs from Other APIs

| API / mechanism | Purpose | Applies new mapping/analyzer to destination data? |
|---|---|---|
| `_reindex` | Copies documents from source index to destination index | **Yes**, provided destination already has the new mapping/analyzer before writing |
| `_update_by_query` | Updates existing documents in-place by query/script | Does not alter existing indexed field structure; suited for content transforms in the same index |
| `_bulk` | Sends multiple index/create/update/delete operations | Writes according to the receiving index's current mapping |
| `_split` / `_shrink` | Increases/decreases primary shard count under technical constraints | Not a general-purpose tool for changing analyzers or field types |
| Snapshot/restore | Backs up and restores indices/clusters | Restores the snapshotted structure; does not migrate schemas to a new mapping |

**Reindex is not snapshot/restore.** It reads accessible document contents from the source and re-indexes them into the destination, allowing changes to mappings, analyzers, shard counts, replicas, and target layout. Conversely, if `_source` is disabled or lacks needed fields, reindex cannot reconstruct lost content.

## 3. Versioned-Index Migration Architecture

Suppose the application currently uses `catalog-products-v1`. We want to change the analyzer on `name` and add new fields. Instead of mutating the old index in place, we create `catalog-products-v2`.

```mermaid
flowchart LR
    APP["Java / Spring Boot"] --> READ["Alias catalog-products-read"]
    READ --> V1["catalog-products-v1"]
    SRC["Current index"] --> RI["Reindex"]
    RI --> V2["catalog-products-v2"]
    APP --> WRITE["Alias catalog-products-write"]
    WRITE --> V1
    V1 -. "After validation: switch alias" .-> V2
```

Initially, the application continues reading from and writing to v1. Reindex creates the initial copy in v2. Afterward, the system catches up on newly arrived changes, validates the data, and finally switches the aliases.

**An alias does not copy documents.** It is a logical pointer to an index; switching the alias only changes where requests are routed after cutover.

## 4. Planning Before Reindexing

Before creating the destination index, clearly define what data and behavior must be preserved.

### 4.1. Identify the Authoritative Data Source

Answer these questions:

- Is the source index the primary store, or just a read model synced from PostgreSQL or an event stream?
- Can documents be rebuilt from `_source`, or must they be re-read from a database/object store?
- Are any fields being removed, renamed, or unit-converted?
- Do documents use custom routing, parent-child relationships, or tenant-scoped unique IDs?
- Has any data been deleted at the source yet still remains in the old index?
- Are snapshots/backups and a recovery plan in place if something goes wrong?

If Elasticsearch is a read model, the authoritative source is usually a database or event log. In that case, new changes occurring during migration must be synchronized; reindexing solely from the old index may fall short if source data follows updated projection rules.

### 4.2. Verify Reindex Prerequisites

Standard reindexing reads data from `_source`. Before starting, verify:

- `_source` is enabled and contains all required fields.
- The source index exists, aliases resolve to the right physical index, and read privileges are granted.
- Current mappings and analyzers have been captured.
- Any analyzer plugins needed at the destination are installed at the right version on relevant nodes.
- Documents using custom routing or parent-child relationships are handled properly.
- Cluster capacity accommodates both v1 and v2 simultaneously during transition.
- Destination shard count, replicas, refresh interval, and data tiers are properly sized.
- Observability is ready for tasks, failures, disk watermarks, heap, CPU, I/O, and latency.

If `_source` is disabled or lacks fields needed for reconstruction, re-ingest from the authoritative source. Never assume Elasticsearch can reconstruct complete JSON solely from inverted indices.

### 4.3. Lock Down the v2 Schema Contract

Before running reindex, finalize:

| Component | Questions |
|---|---|
| Field name/type | Which fields stay unchanged, are added, renamed, re-typed, or dropped? |
| Analyzer/normalizer | Are index-time and search-time analyzers compatible? |
| Shards/replicas | Do primary count, replicas, and allocation have sufficient capacity? |
| Refresh | Does search freshness after ingest meet the SLO? |
| Routing | Keep legacy routing or migrate to a new routing scheme? |
| ID | Preserve `_id` or generate new IDs? |
| Data transform | Are scripts or ingest pipelines needed to reshape documents? |
| Alias | Which logical names do applications use for reading and writing? |
| Validation | Which gates permit cutover, and which triggers mandate rollback? |

Avoid changing analyzers, currency types, routing, shard counts, and business logic all in one migration unless necessary. Changing fewer variables at once makes diagnosing data discrepancies much easier.

## 5. Creating the Destination Index with New Mappings or Analyzers

### 5.1. Example: New Analyzer and New Fields

Suppose v1 uses a basic analyzer for product names. V2 introduces a `catalog_vi` analyzer with `lowercase` and `asciifolding`, alongside new fields `brand` and `price_minor`.

Create the destination index first:

```http
PUT /catalog-products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "5s",
    "analysis": {
      "analyzer": {
        "catalog_vi": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_vi",
        "search_analyzer": "catalog_vi",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "display_name": {
        "type": "text",
        "analyzer": "catalog_vi",
        "search_analyzer": "catalog_vi"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_vi"
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price_minor": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Explanation:

- `number_of_shards` sets the primary shard count of v2 at index creation.
- `number_of_replicas` specifies replicas per primary; enough nodes and capacity must exist for allocation.
- `refresh_interval` controls periodic refresh scheduling; it is not a strict guarantee that data always appears after that exact interval.
- `catalog_vi` is a custom analyzer defined in settings and attached to text fields.
- `name.raw` retains a `keyword` representation for sorting, aggregations, or exact matches.
- `price_minor` uses `long` for currency in its smallest unit as defined in the data contract.
- `dynamic: strict` rejects fields absent from the mapping; ensure source documents conform or are transformed.

**Vietnamese language note:** `standard + lowercase + asciifolding` is a basic normalization example, not a full Vietnamese tokenizer. Stripping diacritics can boost recall, but it also introduces false positives across distinct words that differ only by tone/diacritics. Test against a gold set before choosing an analyzer for production.

In a single-node lab, you can set `number_of_replicas: 0` on v2 to avoid unassigned replicas. Production must size replicas for fault tolerance and verify node capacity before cutover.

### 5.2. Test the Target Analyzer Before Loading Data

```http
POST /catalog-products-v2/_analyze
{
  "field": "name",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

Inspect `tokens`, `position`, and `offsets` in the response. Test additional queries with and without diacritics, proper nouns, and words whose meanings diverge when diacritics are stripped. `_analyze` verifies how strings are currently tokenized; it does not prove older documents have already been re-indexed.

### 5.3. Read Back Mappings and Settings

```http
GET /catalog-products-v2/_mapping
```

```http
GET /catalog-products-v2/_settings?flat_settings=true
```

If using index templates, simulate templates for future index names and inspect the effective configuration. Create v2 with explicit mappings before reindexing so dynamic mapping does not infer field types from the first document.

## 6. Preparing the Source Index and Lab Data

In production, `catalog-products-v1` already exists. This section shows the source structure so learners can run the full workflow on a test cluster.

### 6.1. Create the Sample Source Index

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_old": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "catalog_old"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_old"
      },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "legacy_label": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

```http
PUT /catalog-products-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Điện thoại thông minh",
  "description": "Thiết bị di động màn hình cảm ứng",
  "category": "electronics",
  "price_minor": 15900000,
  "legacy_label": "old-catalog",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /catalog-products-v1/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth",
  "description": "Tai nghe không dây chống ồn",
  "category": "audio",
  "price_minor": 1590000,
  "legacy_label": "old-catalog",
  "updated_at": "2026-11-29T09:05:00Z"
}
```

The lab uses `number_of_replicas=0` to run cleanly on a single data node. This is for learning only, not a production recommendation. Source prices are illustrative; if converting into `price_minor`, define exact units and conversion rules from the authoritative source—never convert currency carelessly via floating-point math.

### 6.2. Record Source State Before Reindexing

```http
GET /catalog-products-v1/_count
```

```http
GET /catalog-products-v1/_mapping
```

```http
GET /catalog-products-v1/_settings?flat_settings=true
```

```http
GET /_cat/indices/catalog-products-v1?v&h=index,health,status,pri,rep,docs.count,store.size,pri.store.size
```

Verify sample documents by ID:

```http
GET /catalog-products-v1/_doc/P001
```

Before reindexing, you can refresh the source so acknowledged writes intended for the search snapshot become visible to search:

```http
POST /catalog-products-v1/_refresh
```

Refreshing does not lock writes or create an immutable snapshot for the entire migration lifecycle. Changes occurring after the snapshot read still need to be captured via a separate synchronization mechanism.

## 7. Running the Basic Reindex API

### 7.1. Copying All Documents

Once the destination index is created with the new mappings/analyzers, run:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacy_label');"
  }
}
```

The script in this basic request removes `legacy_label` before writing to v2 because the destination uses `dynamic: strict` and omits that legacy field. All remaining fields from source documents already have matching mappings in v2.

Meanings:

- `source.index` is the physical source index being read.
- `dest.index` is the physical destination index being written.
- Document `_id` values are preserved by default.
- `routing: "keep"` preserves source document routing if present; essential for documents indexed with custom routing or parent-child relationships.
- Destination mappings and analyzers apply when documents are re-indexed.
- Documents are read from the source and sent to the destination in internal batches; this is not an index-wide transaction.

If the source does not use custom routing, you can omit the routing configuration. If you want to **change the routing policy**, design the destination and new routing calculation explicitly; do not assume reindex automatically derives routing from `tenant_id` inside `_source`.

### 7.2. Reading the Synchronous Response

Abbreviated illustrative response:

```json
{
  "took": 1250,
  "timed_out": false,
  "total": 2,
  "updated": 0,
  "created": 2,
  "deleted": 0,
  "batches": 1,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "throttled_millis": 0,
  "failures": []
}
```

Fields to inspect:

| Field | Meaning |
|---|---|
| `total` | Number of documents processed per the response |
| `created` / `updated` | Number of documents created or updated at the destination |
| `deleted` | Number of delete operations if triggered by script/pipeline or applicable operation type |
| `batches` | Number of batches processed |
| `version_conflicts` | Number of version conflicts |
| `noops` | Number of documents skipped without modification by processing logic |
| `retries` | Number of retries due to search/bulk rejections where supported |
| `throttled_millis` | Time the task spent throttled |
| `failures` | Details of document/shard processing errors, if any |
| `timed_out` | Whether the task timed out |

These example numbers are not live cluster output. A successful HTTP status is not enough to declare a migration complete; always check `failures`, `version_conflicts`, `timed_out`, and destination data validation.

### 7.3. Filtering Documents to Reindex

You can use Query DSL in `source.query` if you only want to copy a subset of documents:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1",
    "query": {
      "term": {
        "category": "audio"
      }
    }
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

When filtering, explicitly document that the migration carries over only **a subset of data**. Do not compare total source index count against destination count as if they should match. If the goal is migrating the entire index, omit the query filter and verify counts against the full ID set.

### 7.4. Limiting Batch Size and Payload

`_reindex` supports a `size` parameter in `source` to control how many documents are fetched per search batch. For example:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

Larger batches can increase memory usage and Bulk request sizes; smaller batches increase overhead and total runtime. Choose based on document size, mapping complexity, cluster capacity, and actual metrics. Never raise batch size arbitrarily to "speed up" an already saturated cluster.

## 8. Transforming Documents During Reindex

Reindex can combine scripts or ingest pipelines to reshape content before indexing at the destination.

### 8.1. Removing Legacy Fields and Renaming Fields

Suppose v2 no longer uses `legacy_label` and renames `name` to `display_name`. The destination mapping already defines `display_name`; if you use this variant, application queries must switch to the new field after cutover:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey('name')) { ctx._source.display_name = ctx._source.remove('name'); } ctx._source.remove('legacy_label');"
  }
}
```

Precondition: the v2 mapping must declare `display_name`. This script is a **transform variant** of the migration, replacing the simple `legacy_label`-removal script in Section 7.1; do not run those two reindex requests back-to-back on the same destination as if they were sequential incremental steps.

The script runs on the document copy being reindexed without altering the source document. Even so, test it against missing fields, nulls, nested objects, unexpected types, and documents with historical schema variations.

### 8.2. Transforming Nested Object Structures

Scripts can rename or drop fields inside nested objects, provided nulls and types are checked safely:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.details instanceof Map) { ctx._source.details.remove('legacy_color'); }"
  }
}
```

This is an example transformation. If the schema contains arrays of objects, `nested` fields, or varied legacy shapes, write dedicated logic and test against representative data. Never assume every document has the exact same shape just because a mapping allows a field.

### 8.3. Using an Ingest Pipeline

An ingest pipeline can normalize data prior to indexing:

```http
PUT /_ingest/pipeline/catalog-v2-normalize
{
  "description": "Chuẩn hóa document cho catalog v2",
  "processors": [
    {
      "remove": {
        "field": "legacy_label",
        "ignore_missing": true
      }
    },
    {
      "rename": {
        "field": "name",
        "target_field": "display_name",
        "ignore_missing": true
      }
    }
  ]
}
```

Then invoke reindex:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "pipeline": "catalog-v2-normalize",
    "routing": "keep"
  }
}
```

Pipelines are managed independently of index mappings. Verify that the pipeline exists, execution permissions are granted, and no invalid data is produced. When changing a pipeline, version the transform logic so migration results remain reproducible.

### 8.4. Be Careful with Currency and Floating-Point Conversions

Do not write scripts like `Math.round(ctx._source.price * 100)` and treat that as an exact currency conversion if the source `price` is floating point. Binary representation errors or unclear rounding rules can corrupt values.

For money, convert from the authoritative source using decimal/`BigDecimal` under well-defined currency rules, then write the smallest-unit integer into a `long` field. Reindex scripts fit simple structural transforms; financial conversions belong in dedicated, verified logic.

## 9. Preserving IDs, Routing, and Document Relationships

### 9.1. Document IDs

By default, `_reindex` preserves the source document's `_id`. If the destination already contains a document with the same ID and routing, the default write operation can overwrite it. Therefore, when re-running a task after an error, evaluate whether the source might overwrite newer documents already updated at the destination.

You can set `dest.op_type: "create"` to create only documents that do not exist yet:

```http
POST /_reindex?conflicts=proceed
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

If a destination document already exists, `create` triggers a version conflict. `conflicts=proceed` allows the task to continue rather than aborting on conflict, but **it does not prove the conflicting document is the right or latest version**. Read `version_conflicts` and apply a reconciliation rule.

Never blindly re-run a full reindex into a destination serving live data without understanding overwrite/create semantics. In most cases, creating a clean new destination index is much easier to reason about.

### 9.2. Custom Routing

If the source index uses custom routing, routing determines which logical shard holds each document. When copying to the destination, preserve or recompute routing intentionally. For example:

```http
POST /_reindex
{
  "source": {
    "index": "tenant-events-v1"
  },
  "dest": {
    "index": "tenant-events-v2",
    "routing": "keep"
  }
}
```

`routing: "keep"` preserves source routing metadata when present. If the destination requires routing and a source document lacks it, the operation can fail. If you want to migrate to `routing=tenant_id`, verify how new routing is assigned per document and test GET/UPDATE/DELETE/Search on the destination—do not merely tweak a query parameter.

### 9.3. Parent-Child and Join Fields

Parent-child models rely on routing so parents and children co-locate on the same shard. When reindexing such data:

- Preserve routing or reconstruct valid routing rules.
- Ensure parents are written properly and children retain their join links.
- Verify the `join` mapping at the destination and related `has_child`/`has_parent` queries.
- Reconcile relationships after reindexing, not just document counts.

A new index with altered mappings or partitioned routing can be incompatible with the legacy relationship layout. Test on a small subset before migrating everything.

## 10. Asynchronous Reindex, Slicing, and Throttling

For large indices, synchronous requests can run too long and hold connections open. Reindex supports asynchronous execution via `wait_for_completion=false`.

### 10.1. Starting a Background Task

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

The initial response returns a `task` ID. For example:

```json
{
  "task": "node-id:123456"
}
```

`node-id:123456` is only illustrative. Extract the real ID from the response to track progress.

### 10.2. Monitoring the Task

```http
GET /_tasks/node-id:123456
```

Once the task completes, check fields such as `completed`, `response`, or `error` depending on status. Key metrics to inspect:

- `created`, `updated`, and `total`.
- `version_conflicts` and `failures`.
- `timed_out` and `retries`.
- `throttled_millis` and request rate.
- Whether the task is still running or finished.

Never switch aliases while the task has merely been submitted or is still running. If the task fails, identify which documents or shards failed and why before proceeding.

### 10.3. Throttling Speed with `requests_per_second`

To limit cluster pressure, throttle the execution rate:

```http
POST /_reindex?wait_for_completion=false&requests_per_second=200
{
  "source": {
    "index": "catalog-products-v1",
    "size": 500
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

The value `200` is illustrative. This throttles according to the API's batch/request pacing semantics; do not interpret it as a strict guarantee of 200 documents per second across every document size and cluster condition.

You can dynamically adjust the rate of a running task using the rethrottle API:

```http
POST /_reindex/node-id:123456/_rethrottle?requests_per_second=100
```

If the cluster is under load, reduce the rate; if spare capacity exists, increase gradually while monitoring. Do not watch CPU alone: disk I/O, merges, search latency, heap, thread-pool rejections, recovery, and network also matter.

### 10.4. Slicing for Parallel Execution

Reindex supports slicing to split source reading into multiple parallel slices:

```http
POST /_reindex?slices=auto&wait_for_completion=false
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "routing": "keep"
  }
}
```

`slices=auto` lets Elasticsearch pick the degree of parallelism based on source shards according to the version's rules. Slicing can increase throughput, but it also increases search/bulk load and active task counts. Not every workload speeds up as slices increase.

When monitoring a sliced task, there may be a parent task and child tasks; inspect the full task hierarchy rather than checking one ID and assuming everything finished.

### 10.5. Canceling a Task When Necessary

If a migration causes severe impact and needs to stop:

```http
POST /_tasks/node-id:123456/_cancel
```

Canceling a task does not roll back documents already written to the destination. The destination index may be left in a **partial** state. Before re-running, decide whether to resume/reconcile or delete and recreate the destination index. Never point an alias at a partially populated destination.

## 11. Reindex Does Not Sync Newly Arriving Changes

This is the single most critical issue in online migrations.

`_reindex` reads a set of documents from the source using a task-scoped search context/scroll. It **does not subscribe** to ongoing creates, updates, or deletes arriving after the task starts.

Example:

```text
T0: reindex v1 -> v2 starts
T1: reindex reads document P001 (price = 100)
T2: application updates P001 in v1 (price = 120)
T3: reindex finishes; v2 may still hold price = 100
T4: alias switches to v2
Result: application reads stale price
```

The same issue occurs with new creates and deletes. Therefore, choose a synchronization strategy.

### 11.1. Strategy A: Pause Writes During a Maintenance Window

Suitable when the system can accept short write downtime or has low write traffic:

1. Stop all writers or put them into maintenance mode.
2. Wait for in-flight requests to finish and confirm no writes remain in flight.
3. Refresh the source so all acknowledged writes are visible to search.
4. Run reindex from v1 to v2 and wait for completion.
5. Reconcile documents, mappings, queries, analyzers, shard health, and counts.
6. Switch read/write aliases to v2.
7. Confirm the application reads/writes via the right aliases, then re-enable writers.

The advantage is simple data flow with minimal write races. The downside is requiring a write freeze during backfill unless an initial copy is prepared beforehand.

A lower-downtime variation performs the bulk backfill before maintenance, then briefly freezes writes, syncs the final delta, and cuts over.

### 11.2. Strategy B: Outbox/CDC and Catch-Up

For continuously changing systems, use an ordered event stream or CDC/outbox mechanism.

```mermaid
flowchart TD
    DB[("PostgreSQL: source of truth")] --> OUT["Transactional outbox / CDC"]
    OUT --> LOG["Event log + sequence"]
    DB --> SNAP["Backfill snapshot at watermark W0"]
    SNAP --> V2["Index v2: bulk reindex"]
    LOG --> CATCH["Catch-up consumer after backfill"]
    CATCH --> V2
    V2 --> VALIDATE["Reconciliation and validation"]
    VALIDATE --> FENCE["Write fence / watermark W1"]
    FENCE --> DRAIN["Drain events up to W1"]
    DRAIN --> CUT["Switch alias"]
    CUT --> RESUME["Resume writes"]
```

Conceptual workflow:

1. Establish a watermark/offset `W0` in the event log or outbox, ensuring all subsequent changes are captured.
2. Create v2 with the new mapping/analyzer.
3. Backfill historical data from a consistent snapshot boundary, or from the source at a deterministic checkpoint.
4. **Wait for backfill to finish before replaying events that could overwrite the same documents**, unless external versioning/sequence checks protect ordering.
5. Replay events after `W0` in business order into v2, handling creates, updates, deletes, and idempotency.
6. Once the consumer catches up, apply a brief write fence or finalize watermark `W1`; wait for in-flight requests and drain all events up to `W1`.
7. Validate v2, switch aliases, and point writers to the new target.
8. Continue running the consumer from the new position while monitoring backlog and drift.

**Why wait for backfill before replaying?** If a newer update is replayed first and the older backfill later writes a stale snapshot to the same ID, the newer data gets overwritten. Properly designed external versioning/sequence checks can guard against this, though without them running backfill before catch-up is easier to control.

Outbox/CDC must capture **delete events** too. Replaying only inserts and updates while skipping tombstones/deletes leaves deleted source records resurrecting in v2.

### 11.3. Strategy C: Direct Dual-Write

The application can write simultaneously to both v1 and v2 during transition. This sounds simple, but creates edge cases:

- Write to v1 succeeds; write to v2 fails.
- Write to v2 succeeds; write to v1 fails.
- Retries produce inconsistent data or out-of-order writes.
- A request timeout leaves it unclear which index applied the operation.
- During cutover, stale writers may keep writing to v1.

If using dual-write, you need an outbox/retry mechanism, idempotency, version ordering, reconciliation metrics, and repair paths. **Never treat two independent write requests as a distributed transaction.** In many systems, outbox/CDC with a single ordered event stream provides cleaner control.

### 11.4. What Must an Event Contain for Safe Catch-Up?

An event used for migration should carry enough context to replay the operation:

| Field | Purpose |
|---|---|
| Entity ID / Elasticsearch ID | Identify which document to upsert or delete |
| Tenant/routing | Route to the correct shard in the destination index |
| Event type | Distinguish create/update/delete |
| Entity version or sequence | Detect stale events and handle out-of-order delivery |
| Payload or ability to read source snapshot | Build a projection matching the v2 schema |
| Event ID | Deduplicate on retries |
| Timestamp / commit position | Track watermarks and lag |

Do not rely on application wall-clock timestamps for strict ordering when multiple producers can have clock skew. Prefer sequences or commit positions issued by the authoritative data source.

## 12. Choosing a Strategy When Reindex Encounters Errors

### 12.1. Version Conflicts

If the destination already contains documents with the same ID and reindex uses an overwrite-capable write mode, the outcome depends on `version`/`op_type` settings and destination state. You can use:

```http
POST /_reindex?conflicts=proceed
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2",
    "op_type": "create"
  }
}
```

`conflicts=proceed` instructs reindex to continue when encountering a version conflict instead of stopping at the first conflict. It does not skip mapping errors or other operational failures, nor does it guarantee destination data is correct. Inspect `version_conflicts` and `failures`, and reconcile affected IDs.

### 12.2. Mapping/Parsing Failures

For instance, the source has an invalid string in `price`, while the destination mapping requires a numeric type. Reindex may write all other documents successfully while placing failed documents in `failures`.

How to handle:

1. Identify the field and document ID from the error details.
2. Inspect source data and destination mapping.
3. Decide whether to fix data at the source, transform via script/pipeline, or quarantine the document.
4. Re-run in a controlled manner for the failed document subset.
5. Never switch aliases until errors affecting critical data are resolved or explicitly accepted.

### 12.3. Disk Watermarks and Shard Allocation

Reindex increases destination storage, segment merges, and replica recovery traffic. As disk approaches watermarks, Elasticsearch can stop allocating shards or reject writes. Monitor:

- Source and destination sizes, plus free disk per node.
- `_cat/allocation` and `_cat/shards`.
- Indexing pressure, thread pools, merges/refreshes, heap, CPU, and I/O.
- Unassigned replicas, relocations, and recovery progress.
- Search P95/P99 of the live production index.

If the destination is `yellow` due to unassigned replicas, do not treat it as fault-tolerant simply because primaries hold the data.

### 12.4. Retrying Is Not Always Safe

If the task times out on the client, the server may still be running; check existing tasks before launching another run. If reindex was canceled, the destination may hold partial data.

When retrying, make an explicit choice:

- Resume via an ID inspection/reconciliation strategy.
- Use `op_type=create` to avoid overwriting existing destination documents, then resolve conflicts.
- Or delete the unused destination index and recreate it cleanly if operational rules allow.

Never blindly repeat the full request while the destination is receiving live writes.

## 13. Throttling Load and Optimizing Reindex Duration

Reindex combines search workload on the source with bulk indexing workload on the destination. It can compete for CPU, disk I/O, heap, network, caches, and thread pools with user-facing traffic.

### 13.1. Tuning Destination Settings During Bulk Load

For a migration that can be rebuilt from source, you can sometimes temporarily:

- Reduce replicas or set `number_of_replicas=0` during bulk load to cut replication overhead.
- Set `refresh_interval=-1` to pause periodic refreshes while search on the destination isn't needed yet.
- Use moderate `requests_per_second` and `slices`.
- After bulk load completes, restore replicas and `refresh_interval` to production targets, wait for allocation/recovery, and refresh before validation.

Example temporarily disabling periodic refresh:

```http
PUT /catalog-products-v2/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

After loading finishes:

```http
PUT /catalog-products-v2/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

If replicas were reduced, always restore the full count before cutover and wait for shard allocation to meet SLOs. Reducing replicas removes fault-tolerance redundancy during that window; do so only when risks are understood, data is rebuildable, and monitoring is active. Never alter settings on a live production source index just to speed up reindex without evaluating impact on active queries.

### 13.2. Optimizing by Metrics

| Symptom | Where to check |
|---|---|
| Slow reindex, low CPU | May be limited by I/O, network, throttling, or tiny batches |
| High CPU/heap, slow production search | Reduce slices/rate, shift run window, review scripts and mappings |
| Rising bulk retries | Nodes rejecting writes or under indexing pressure; throttle down |
| Rapid disk growth | Check copy footprint, replicas, segment merges, and headroom |
| Many small shards | Review primary shard count and index count; avoid oversharding destination |
| Search on v2 missing documents | Check refresh, task completion, query, mapping, and analyzer |
| One node filling disk faster than others | Inspect shard skew, tiers, allocation awareness, and shard sizes |

### 13.3. Never Benchmark Solely by Task Duration

A short reindex time does not guarantee the new index is good. Also measure:

- Search quality and top-k ranking.
- Search P50/P95/P99 latency under production-like load.
- Indexing throughput and catch-up lag.
- Shard count, shard size, and disk footprint.
- Replica health and recovery time.
- Data completeness across update/delete events.
- Operational cost while running both indices side-by-side.

## 14. Validating Data and Behavior Before Cutover

### 14.1. Verify Task Completion and Errors

Confirm the task completed with `timed_out=false`, `failures=[]`, or all errors classified and resolved. For async runs, check the final task response rather than the initial submission response.

### 14.2. Reconcile Document Counts

```http
GET /catalog-products-v1/_count
```

```http
GET /catalog-products-v2/_count
```

For a full migration without filtering, exclusions, or document-dropping transforms, counts should generally match. However, **equal counts do not prove identical ID sets or identical contents**. When filters, dropping scripts, or live source changes exist, compute the expected count according to the migration rules.

### 14.3. Verify Sample IDs and Contents

Read matching IDs across both indices:

```http
GET /catalog-products-v1/_doc/P001
```

```http
GET /catalog-products-v2/_doc/P001
```

Compare:

- Preserved, renamed, dropped, and transformed fields.
- Null values, missing fields, and empty fields.
- IDs, routing, parent-child links, and document relationships.
- Business timestamps/versions and deletion status.
- Numeric fields for correct units, precision, and bounds.

For large datasets, build stratified ID samples (by tenant, category, old/new data, rare fields, large documents) or run a controlled checksum/comparison job. Do not pick only a few easy-to-read documents.

### 14.4. Verify Mappings and Field Capabilities

```http
GET /catalog-products-v2/_mapping
```

When comparing across multiple indices or aliases:

```http
GET /catalog-products-v*/_field_caps?fields=name,brand,category,price_minor,updated_at
```

Field capabilities detect incompatible types for the same field name across indices. This is vital if an alias might point to multiple indices during transition.

### 14.5. Test Analyzers and Real Queries

```http
POST /catalog-products-v2/_analyze
{
  "field": "name",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

Run your gold-set query suite against both v1 and v2:

- Queries with and without diacritics.
- Rare keywords, brand names, and product SKUs.
- `match_phrase`, synonyms, typo tolerance, or autocomplete if used.
- Filters by price, category, and status.
- Sorting, aggregations, and pagination.
- Hybrid text + vector queries if the index holds vector fields.

Evaluate precision/recall, MRR/nDCG, or product-defined relevance criteria. A new analyzer can raise hit counts while hurting precision.

### 14.6. Inspect Search API Responses and Cluster Health

Do not check HTTP 200 alone. For searches, inspect `timed_out` and `_shards.failed`; for index health, inspect primary and replica allocation.

```http
GET /_cluster/health/catalog-products-v2?level=shards
```

```http
GET /_cat/shards/catalog-products-v2?v&h=index,shard,prirep,state,docs,store,node
```

```http
GET /_cat/indices/catalog-products-v1,catalog-products-v2?v&h=index,health,status,pri,rep,docs.count,store.size,pri.store.size
```

Switch aliases only once the destination index satisfies data, quality, performance, security, and availability gates.

## 15. Alias Switching and Cutover

### 15.1. Why Should Applications Use Aliases?

Instead of hardcoding `catalog-products-v1` across repositories, services use:

```text
catalog-products-read  -> catalog-products-v1
catalog-products-write -> catalog-products-v1
```

When v2 is ready, the aliases move to the new physical index. Applications keep using the same logical names when clients/repositories are configured with aliases.

If the lab does not have aliases yet, create them on v1 before practicing cutover:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

### 15.2. Switch Aliases in a Single Operation

Suppose both aliases currently point to v1. Once catch-up is complete and the write fence is engaged, switch both read and write aliases:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Alias actions inside a single request execute as an atomic cluster-state metadata update. This prevents a gap where an alias is removed from the old index before being attached to the new one, as would happen with separate requests. However, it **does not turn v1/v2 data synchronization, in-flight requests, or PostgreSQL transactions into a distributed transaction**.

If an alias does not exist yet, send only the corresponding `add` actions; do not send a `remove` action for an unassigned alias. Before cutover, read actual alias state to build the exact request.

### 15.3. Verify After Cutover

```http
GET /_alias/catalog-products-read
```

```http
GET /_alias/catalog-products-write
```

```http
GET /catalog-products-read/_search
{
  "query": {
    "match": {
      "name": "dien thoai"
    }
  }
}
```

Also verify writes to the write alias using a test document or controlled canary workflow. Monitor traffic, mapping errors, search P95/P99, Bulk rejections, consumer lag, and document drift.

### 15.4. Reading an Alias Pointing to Multiple Indices

In some systems, a read alias temporarily points to both v1 and v2 for comparison or staged rollout. Note the pitfalls:

- The same `_id` appearing in both indices can return as **two separate hits** in search.
- `_score` across two indices may not be directly comparable due to differing analyzers, term statistics, and shard counts.
- Aggregations and counts can double-count.
- Conflicting field mappings can break sorting/aggregations or cause inconsistent behavior.
- A write alias pointing to multiple indices requires one unambiguous write index.

To evaluate v2, it is usually safer to run **shadow queries directly against the destination index** or in a separate comparison setup while keeping the read alias pointed at one validated index.

## 16. Rollback Must Account for Post-Cutover Writes

Rollback is not as simple as flipping the alias back to v1. Once the application writes to v2 after cutover, v1 lacks those new changes. Flipping the alias back to v1 immediately can hide or lose updates received on v2.

A rollback plan must define:

1. Which thresholds trigger rollback (mapping errors, search failures, latency, missing data, business errors).
2. How long writers can pause to sync changes back or rebuild v1.
3. Whether the event log/outbox can replay post-cutover changes into v1.
4. Whether versions/sequences exist to prevent stale data from overwriting newer updates.
5. At what catch-up checkpoint on v1 the alias can switch back.
6. How long v2 and migration logs are retained for investigation.

If v2 is initially read-only during a canary phase while all writes still flow from the source into both indices via a controlled pipeline, rollback is simpler. If v2 has already become the sole write target, you must **reverse-sync or rebuild v1** before switching back.

Do not delete v1 immediately after switching aliases. Retain the old index for a verification window aligned with retention and capacity, while restricting write permissions so applications do not accidentally keep updating the old physical index.

## 17. Integration with Java and Spring Boot

### 17.1. Separate Migration from Business Requests

Reindexing is an administrative/deployment operation, normally executed via a migration pipeline or a dedicated worker with scoped privileges. Never let user-facing requests inspect mappings and create indices on the fly.

A clean architecture:

```mermaid
flowchart TD
    DEPLOY["Deployment / Migration Job"] --> CREATE["Create index v2 + mapping"]
    CREATE --> REINDEX["Start reindex task"]
    REINDEX --> VERIFY["Validate data and search"]
    VERIFY --> FENCE["Catch-up + write fence"]
    FENCE --> ALIAS["Atomic alias switch"]
    ALIAS --> APP["Spring Boot reads/writes aliases"]
    DB[("PostgreSQL / Outbox")] --> CATCH["CDC catch-up worker"]
    CATCH --> VERIFY
```

The application only needs stable alias names and the active document schema. The migration job manages index versions, tasks, checkpoints, validation, and cutover.

### 17.2. Java API Client Example Starting Reindex

Builder-style example using the **Elasticsearch Java API Client**. Verify exact method names and overloads against your project's client version:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ReindexResponse;

import java.io.IOException;

public class CatalogReindexJob {
    private final ElasticsearchClient client;

    public CatalogReindexJob(ElasticsearchClient client) {
        this.client = client;
    }

    public ReindexResponse reindexCatalog() throws IOException {
        return client.reindex(r -> r
            .source(s -> s
                .index("catalog-products-v1")
                .size(500)
            )
            .dest(d -> d
                .index("catalog-products-v2")
                .routing("keep")
            )
        );
    }
}
```

This is an illustrative synchronous call. For large indices, prefer asynchronous task APIs/REST orchestration so application threads and HTTP connections are not blocked for long periods. Classify exceptions, monitor tasks, handle timeouts, enforce permissions, and handle partial failures.

### 17.3. Using Aliases in Repositories and Services

Repositories or gateways should reference alias names:

```java
public final class CatalogIndexNames {
    public static final String READ = "catalog-products-read";
    public static final String WRITE = "catalog-products-write";

    private CatalogIndexNames() {}
}
```

Physical index names v1/v2 live in migration configuration rather than scattered through business code. If Spring Data Elasticsearch uses fixed annotation index names, check dynamic naming options or use `ElasticsearchOperations`/Java API Client with aliases per your project design.

### 17.4. Document Model Compatibility

If v2 changes `price` to `price_minor` or `name` to `display_name`, the application must:

- Update DTOs and serializers for the new schema.
- Update query builders to target the new fields.
- Update sorting, aggregations, highlighting, and source filtering.
- Update indexers/CDC projections so new documents match the v2 structure.
- Maintain version/schema compatibility if services roll out asynchronously.

Never flip an alias in Elasticsearch and assume every service automatically supports renamed or re-typed fields.

## 18. Pre-Cutover Operational Checklist

### Source and Destination

- [ ] Verified exact physical source index; no confusion with multi-index aliases.
- [ ] `_source` contains all fields needed to construct destination documents.
- [ ] Destination index explicitly created with proper mappings, analyzers, shards, replicas, and settings.
- [ ] Required analyzer plugins installed on relevant nodes.
- [ ] Routing, `_id`, join/nested structures, and document relationships intentionally preserved or converted.
- [ ] Sufficient disk/headroom for both indices plus merges and recovery.

### Reindex Task

- [ ] Task completed—not merely submitted successfully.
- [ ] `timed_out=false` or explicitly investigated.
- [ ] `failures` empty or every failure addressed/explicitly accepted.
- [ ] `version_conflicts` resolved; `conflicts=proceed` not used to hide errors.
- [ ] Verified whether reindex used filters, scripts, or pipelines.
- [ ] Monitored rate, throttling, retries, and cluster resources.

### Data Synchronization

- [ ] Watermark/sequence established for changes after backfill.
- [ ] Create, update, **and delete** events all captured.
- [ ] Catch-up applied in order or protected via versioning/idempotency.
- [ ] Final write fence/checkpoint engaged and in-flight requests drained.
- [ ] No legacy writers still writing to v1 unsynced after alias switch.

### Validation and Cutover

- [ ] Reconciled counts, IDs, and contents across representative datasets.
- [ ] Analyzers and gold queries meet precision/recall/relevance bars.
- [ ] Queries, aggregations, sorting, pagination, and vector searches tested.
- [ ] No unexpected shard failures or timeouts.
- [ ] P95/P99 latency, throughput, and cluster health meet SLOs.
- [ ] Read/write aliases verified before and after cutover.
- [ ] Rollback plan accounts for post-cutover writes.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Running reindex before creating destination mapping | Dynamic mapping infers wrong types or new fields aren't indexed properly | Create and verify destination mapping/settings first |
| Assuming reindex copies analyzers/settings/aliases | Destination lacks configs or uses defaults | Define settings, mappings, and aliases explicitly |
| Treating reindex as continuous sync | Misses creates/updates/deletes after snapshot | Use outbox/CDC, catch-up, and write fence |
| Checking only HTTP 200 | Misses failures, version conflicts, or timeouts | Read full task/response payloads |
| Switching alias as soon as task starts | Application reads an incomplete destination index | Wait for task completion and validation gates |
| Failing to keep custom routing | GET/update/search or parent-child fails to locate documents | Use `routing: keep` or a verified new routing strategy |
| Re-running reindex into a live destination carelessly | Overwrites newer data with an older snapshot | Use a clean destination or explicit `op_type`/version policy |
| Ignoring delete events | Deleted documents reappear in destination | Ensure catch-up propagates tombstones/deletes |
| Converting currency with float math in scripts | Silent rounding/precision bugs | Convert with Decimal/`BigDecimal` in minor units |
| Using `conflicts=proceed` and ignoring conflict count | Destination has missing or stale documents | Reconcile IDs and resolve conflicts |
| Lowering replicas/refresh and forgetting to restore | Destination lacks redundancy or freshness after cutover | Record initial settings and verify after bulk load |
| Pointing read alias to two indices without deduplication | Duplicate hits and inflated aggregations | Use shadow queries or explicit dedup/versioning |
| Rolling back alias without reverse sync | Loses updates written to v2 | Replay events or rebuild v1 up to checkpoint |
| Deleting v1 immediately after cutover | Destroys rollback path and forensic evidence | Retain old index per verification/retention window |
| Failing to update app for new mappings | Broken queries, sorts, or DTOs post-cutover | Run client integration tests against v2 schema |

## 20. Practice Exercises

### Exercise 1 — Create v2 Index with a New Analyzer

Create `catalog-lab-v1` with only `standard + lowercase`. Create `catalog-lab-v2` with an analyzer adding `asciifolding` and a keyword multi-field. Ingest the same dataset, run `_analyze` on diacritic and non-diacritic queries, then reindex v1 into v2.

Record mappings/settings and explain why defining the new analyzer on v2 does not alter documents in v1.

### Exercise 2 — Reindex with Transformation

Source has `legacy_label` and `name`; destination only has `display_name`. Write a Painless script inside reindex to rename the field and drop the old field. Test documents missing `name`, with `name=null`, and with nested objects.

### Exercise 3 — Asynchronous Reindex

Create a sufficiently large test index and run `_reindex?wait_for_completion=false&slices=auto`. Monitor the task, inspect `created`, `failures`, and `version_conflicts`, and practice adjusting speed with `_rethrottle`. Explain when to throttle down and when it is safe to increase.

### Exercise 4 — Design Catch-Up for Active Writes

Suppose reindex takes 45 minutes while the application creates 5,000 documents, updates 20,000 documents, and deletes 500 documents. Design an outbox/CDC pipeline with watermarks W0/W1, replay ordering, idempotency, write fence, and alias cutover criteria.

### Exercise 5 — Preserving Routing

Source uses `_routing=tenant_id` and destination sets `_routing.required=true`. Run reindex with `routing: "keep"`. Test a source document missing routing and observe the failure. Propose how to migrate to a `tenant_id + project_id` routing policy.

### Exercise 6 — Pre-Cutover Quality Check

Build a 30-query gold set covering diacritic/non-diacritic keywords, phrases, brands, categories, price ranges, and sorts. Run on v1 and v2, comparing top-10, Precision@10, zero-result rate, and P95. Define acceptance thresholds and rollback triggers.

### Exercise 7 — Reindex Failure Analysis

Simulate: mapping conflict, disk watermark, version conflict, canceled task, client timeout, and missing source index. For each scenario, identify the response/task fields to inspect, destination state, and safe retry plan.

### Exercise 8 — Spring Boot Migration

Design a migration job that creates v2, runs reindex, catches up events, validates, and switches aliases. Explain how to decouple index names from repositories, update DTOs/query builders, and ensure legacy instances stop writing to v1.

### Exercise 9 — Rollback Plan

After cutover, v2 receives 10,000 new updates, but the new analyzer degrades Precision@10 on critical queries. Build a rollback plan: stop/fence writes, reverse-sync or rebuild v1 from source, verify checkpoints, switch aliases, and verify zero lost updates.

## 21. Key Takeaways

Reindexing into a new index is a **data and search-behavior migration workflow**, not just a document-copy API call:

1. **Create the destination index first:** mappings, analyzers, settings, shards/replicas, templates, and aliases must be explicitly designed.
2. **Backfill with `_reindex`:** understand query filters, scripts, pipelines, routing, batching, slicing, throttling, and task results.
3. **Sync ongoing changes:** reindex does not tail creates/updates/deletes; use a write fence or outbox/CDC catch-up with watermarks and event ordering.
4. **Validate across layers:** task failures, counts, IDs, sources, mappings, analyzers, relevance, aggregations, latency, and shard health.
5. **Cut over via aliases:** alias swaps are atomic at the metadata level, but they do not replace data synchronization or draining in-flight requests.
6. **Data-aware rollback:** if v2 has accepted new writes, reverse-sync or rebuild v1 before switching the alias back.

In Java/Spring Boot applications, keep alias names stable in the data access layer, manage schema versions via migration jobs, and treat the source of truth/CDC as the foundation for consistency. Following these steps lets teams evolve mappings or analyzers, improve search quality, and scale indices while keeping operational risks under control.
