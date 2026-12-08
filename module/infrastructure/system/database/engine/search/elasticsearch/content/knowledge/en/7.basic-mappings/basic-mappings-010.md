# Mapping Change Limits and When a New Index Must Be Created

## 1. Mapping Is the Data Contract of an Index

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, learners use Elasticsearch to index documents, run full-text searches with analyzers and Query DSL, rank results by relevance, perform aggregations, run vector searches, and integrate Java or Spring Data Elasticsearch. Mapping governs how fields are interpreted and organized in Lucene: which fields are `text` for linguistic analysis, which are `keyword` for exact filtering, numeric/date/geo types, sortability or aggregatability, and many other attributes.

Mapping acts as part of the **contract between write data and read queries**. A seemingly small mistake can have major consequences: an application storing `price` as `keyword` prevents price-range filters and numeric calculations from working as they would on `long`; a `customer` field typed as `text` cannot be used directly like `keyword` for exact grouping; certain analyzer or `object`/`nested` changes alter how data is indexed.

**Core question:** To what extent does Elasticsearch allow updating a mapping, and when is creating another index mandatory?

After this lesson, learners can:

1. Distinguish **adding fields**, **adding multi-fields**, and **modifying supported parameters** from **changing an existing field's type**.
2. Understand why mapping changes do not automatically rewrite already-indexed data.
3. Choose among `PUT /{index}/_mapping`, `_update_by_query`, field aliases, runtime fields, and **creating a new index + `_reindex`**.
4. Design a verified migration, controlled alias switch, and rollback plan.
5. Identify risks involving large datasets, concurrent writes, index templates, data streams, and permissions.

> The lab uses dedicated indices `lab_mapping_v1_010` and `lab_mapping_v2_010` alongside alias `lab_mapping_read_010`. Any examples that modify or delete data are strictly for lab environments. Requests use **Kibana Dev Tools Console** syntax: `METHOD /path` lines followed by a JSON body, not Bash command syntax.

## 2. Why Can't Many Mapping Properties Be Changed in Place?

When a document is indexed, Elasticsearch/Lucene builds data structures matching the mapping at that time: inverted indices for terms, doc values for many sortable/aggregatable types, token position data for full-text search, point structures for numbers or coordinates, and other specialized structures.

If a field was written as `keyword`, changing its mapping label to `long` does not turn already-indexed terms into numeric point structures. Likewise, changing `text` to `keyword` or altering an analyzer can require **re-analyzing and reindexing all historical values**. Switching `object` to `nested` even changes how child documents are represented inside Lucene.

```mermaid
flowchart TD
    A["Want to change mapping"] --> B{"What kind of change?"}
    B -->|"Add field / multi-field / allowed parameter"| C["PUT /{index}/_mapping"]
    C --> D{"Need old data in new index structure?"}
    D -->|"Yes"| E["Reprocess old docs: _update_by_query or reindex"]
    D -->|"No"| F["Only new data has values indexed from now on"]
    B -->|"Change type, index-time analyzer, incompatible structure"| G["Create v2 index with right mapping"]
    G --> H["Reindex/transform data, verify"]
    H --> I["Switch alias and handle concurrent writes"]
    B -->|"Only want a new query name"| J["Consider field alias"]
    B -->|"Test search-time computed field logic"| K["Consider runtime field"]
```

Elasticsearch does not have a universal SQL-like `ALTER COLUMN TYPE` command to convert all already-indexed documents. The mapping update API remains useful, yet supports only **a specific set of changes**. Which parameters can be updated must be checked against the documentation for **each mapping parameter** on your running Elasticsearch version.

## 3. Decision Matrix: Update Directly or Create a New Index?

| Need | Possible on Existing Index? | Approach / Condition |
| --- | --- | --- |
| Add `status` field as `keyword` | **Yes** | `PUT /{index}/_mapping`; old documents lack values unless old `_source` contained that field. |
| Add a field to `properties` of an existing `object` | **Yes** | Add child property; check for name and structure conflicts. |
| Add `customer.raw` as `keyword` to existing `customer` `text` field | **Yes**, as a multi-field | Old data has no values in the newly added subfield; needs `_update_by_query` or reindex to populate. |
| Change `ignore_above` on a `keyword` field | **Yes**, as this parameter supports updates | Does not automatically restore previously skipped values in old data; reindexing is needed to recover them. |
| Change `price` from `keyword` to `long` | **No** | Create a new index with `long` field and reindex/transform source data. |
| Change `text` to `keyword` or vice versa on the same field | **No** | Create a new index; consider a multi-field if you only want to **add** a second way to search. |
| Change index-time analyzer on an existing `text` field | **Usually no** | Create a new index and reindex; certain search-time parameters have separate rules. |
| Change an `object` field to `nested` | **No** | Create a new index and reindex; update Query DSL accordingly. |
| Change dimensions or encoding of already-indexed vectors | **Do not assume supported** | Check `dense_vector` constraints and your version; typically needs a new index and regenerating embeddings/vector index. |
| Provide another name to **query** the same field | **Possible** | Add a `field alias`; does not change `_source` and cannot write via the alias name. |
| Test a field computed at search time | **Possible** | Use `runtime_mappings` or runtime fields; accept extra query cost and use-case limits. |
| Change primary shard count of an existing index | **Not via mapping** | This is an **index setting**, with separate processes such as new index/reindex or split/shrink when eligible. |

Every "yes" in the table assumes proper permissions, checking existing values, and field compatibility. Never infer that a parameter is updatable merely because Elasticsearch accepted `PUT /_mapping` for a different field.

## 4. When Adding a Field, What Changes for Old Documents?

Suppose an index initially has mappings for:

```json
{
  "properties": {
    "customer": { "type": "text" },
    "price": { "type": "keyword" }
  }
}
```

When adding (illustrative example; send only after `lab_mapping_v1_010` exists—Section 6 creates it):

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "status": { "type": "keyword" }
  }
}
```

the mapping lets documents **from this point forward** include `status` as `keyword`. However, adding the property **does not** automatically insert `status` into `_source` of stored documents or generate default values. An `exists` query on `status` will return no documents until documents containing that value are written or updated.

For a field that already holds data, updating a supported mapping parameter also **does not** force Lucene to reindex all old documents. For instance, increasing `ignore_above` on `keyword` allows longer strings to be indexed on subsequent writes; older values that were skipped must be updated or reindexed to appear in searches/aggregations.

### 4.1. Adding a Multi-Field for Historical Data

A `text` field can gain a `keyword` subfield to serve both needs:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "customer": {
      "type": "text",
      "fields": {
        "raw": { "type": "keyword" }
      }
    }
  }
}
```

After updating, `customer` still supports full-text search, while `customer.raw` suits `term` queries, sorting, and `terms` aggregations. **Note:** documents indexed before `raw` was added **do not yet have indexed values for `customer.raw`**. Subsequent writes/updates populate the subfield. To backfill old data, one option is:

```http
POST /lab_mapping_v1_010/_update_by_query?refresh=true
{
  "query": {
    "match_all": {}
  }
}
```

`_update_by_query` reprocesses documents and indexes them according to the updated mapping, even when `_source` contents have not changed. This task incurs read/write cost and can encounter version conflicts if the application is updating concurrently. On large indices, throttle speed, monitor tasks, scope the query, and control system impact.

## 5. Distinguishing Commonly Confused Workarounds

**Field alias (`type: alias`)** provides a **search-time** alternative name for a real field. It adds nothing to `_source`, does not change the target field's type, does not rename the physical field, and does not allow writing documents under the alias name. The alias target must be a concrete existing field, not another field alias or an `object`. This differs from an **index alias**, which points to indices or data streams.

Example adding `customer_name` pointing to `customer`:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "customer_name": {
      "type": "alias",
      "path": "customer"
    }
  }
}
```

Afterward, a `match` query on `customer_name` uses `customer`'s indexed data. However, write payloads must still use `customer`, and `_source.customer_name` will not appear just from adding the alias.

**Runtime fields** compute values at search time or through specific query mechanisms. They are useful for testing new representations, working around mapping mistakes on the read side, and avoiding immediate reindexing. Trade-offs include script/evaluation CPU overhead at query time and limits across certain APIs and data types. Runtime fields do not convert previously built Lucene structures into new index-time mappings.

**Index aliases** create logical names so applications read/write the intended index and can be switched between v1/v2 indices via `POST /_aliases`. Switching an alias **does not migrate data**, does not pause concurrent writes, and does not ensure the application uses the new mapping correctly. It is a cutover mechanism, not a substitute for migration steps.

**Index templates** govern mappings and settings for **future indices/backing indices**. Editing a template does not change existing indices' field types. When creating target index v2, inspect matching templates and the effective mapping before reindexing to avoid accidentally inheriting an unwanted mapping.

## 6. Lab: From `price: keyword` to `price: long`

This example simulates an order-storage application. Version v1 stores price as a `keyword` string; the team wants range queries and numeric aggregations on price, so they decide to use `long` in v2. Every operation uses explicit paths to avoid colliding with indices from other lessons.

### 6.1. Prerequisites

- Running Elasticsearch instance and Dev Tools Console (or a REST client sending proper methods, URLs, and JSON).
- Account with permissions to create indices, read/update mappings, read/write data, invoke `_reindex`, and update aliases **only in a lab environment**.
- Indices `lab_mapping_v1_010`, `lab_mapping_v2_010`, and alias `lab_mapping_read_010` must not already exist. If they exist with other data, **do not overwrite/delete**; switch to distinct lab names and update all requests consistently.
- In this lab, only we are writing to the index, so we can reindex everything and switch the alias after verification. Systems receiving continuous writes need the extra workflow in Section 7.

Check names before creating:

```http
GET /_resolve/index/lab_mapping_v1_010,lab_mapping_v2_010,lab_mapping_read_010
```

A `404` or empty resource response is normal if they do not exist yet. On shared systems, verify existing indices/aliases and ownership before proceeding.

### 6.2. Create Index v1 With an Intentionally Unsuitable Mapping

```http
PUT /lab_mapping_v1_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": { "type": "text" },
      "price": { "type": "keyword" },
      "notes": { "type": "text" }
    }
  },
  "aliases": {
    "lab_mapping_read_010": {}
  }
}
```

`dynamic: strict` catches documents containing fields missing from the mapping. Price is a string to illustrate a design mistake; real applications should pick proper types (e.g., integer smallest currency unit to avoid monetary representation error). Alias `lab_mapping_read_010` initially points to v1.

Write two documents with fixed IDs:

```http
PUT /lab_mapping_v1_010/_doc/order-1?refresh=wait_for
{
  "order_id": "order-1",
  "customer": "Mai Lan",
  "price": "150000",
  "notes": "Don hang uu tien"
}

PUT /lab_mapping_v1_010/_doc/order-2?refresh=wait_for
{
  "order_id": "order-2",
  "customer": "Vu Minh",
  "price": "90000",
  "notes": "Giao thuong"
}
```

Verify:

```http
GET /lab_mapping_v1_010/_mapping
GET /lab_mapping_v1_010/_count
GET /lab_mapping_read_010/_search
{
  "query": { "match_all": {} },
  "sort": [
    { "order_id": "asc" }
  ]
}
```

Expect `_count.count = 2`, mapping `price.type = keyword`, and the alias returning both documents. Technically `keyword` can filter strings exactly, but it lacks numeric semantics for the price range/aggregation queries we want.

### 6.3. Try Valid Changes on v1

Add `status` and subfield `customer.raw` in a single request:

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "status": { "type": "keyword" },
    "customer": {
      "type": "text",
      "fields": {
        "raw": { "type": "keyword" }
      }
    }
  }
}
```

Inspect the updated mapping:

```http
GET /lab_mapping_v1_010/_mapping
```

`status` is now declared, yet the two existing documents do not automatically show `status` in `_source`. Intentionally update one document:

```http
POST /lab_mapping_v1_010/_update/order-1?refresh=wait_for
{
  "doc": {
    "status": "paid"
  }
}
```

To reindex `order-2` under the new multi-field as well:

```http
POST /lab_mapping_v1_010/_update_by_query?refresh=true
{
  "query": { "match_all": {} }
}
```

Check `terms` aggregation results on `customer.raw`:

```http
GET /lab_mapping_v1_010/_search
{
  "size": 0,
  "aggs": {
    "customers": {
      "terms": {
        "field": "customer.raw",
        "size": 10
      }
    }
  }
}
```

Expect two customer name buckets, each with `doc_count = 1`. In practice, `_update_by_query` can encounter version conflicts or failures; check `failures`, `version_conflicts`, `updated`, and post-operation state instead of relying only on HTTP 200.

### 6.4. Try an Invalid Change: Changing `price` Type in Place

```http
PUT /lab_mapping_v1_010/_mapping
{
  "properties": {
    "price": { "type": "long" }
  }
}
```

**Expected:** Elasticsearch rejects the request with HTTP 400 (exact error type/reason depends on version) because `price` is already defined as `keyword`. Both documents in v1 remain intact and the old mapping stays unchanged.

**Do not** solve this by deleting and recreating **the same index name** when data exists, nor by trying to delete a mapping and recreate it: there is no way to drop just the old mapping to switch types while keeping an indexed corpus. Instead, create v2.

### 6.5. Create Index v2 With the Correct Mapping

```http
PUT /lab_mapping_v2_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "price": { "type": "long" },
      "notes": { "type": "text" },
      "status": { "type": "keyword" }
    }
  }
}
```

V2 has its mapping before receiving data; `_reindex` **does not automatically copy** settings, mappings, or aliases from source to destination. That is why the new index must be created with the desired configuration upfront. Index v2 also **does not yet** carry the read alias, letting us verify data before cutover.

### 6.6. Copy and Transform Data Using `_reindex`

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "lab_mapping_v1_010"
  },
  "dest": {
    "index": "lab_mapping_v2_010"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.price != null) { ctx._source.price = Long.parseLong(ctx._source.price.toString()); }"
  }
}
```

The script converts `price` from a decimal string to a 64-bit integer before writing to the new index. Our example has only two valid values. With real data, define rules for `null`, empty strings, separators, invalid numbers, `long` overflow, currency units, and sanitization; a single document causing a script/mapping error can fail the task.

Read the response and verify key fields:

```json
{
  "timed_out": false,
  "created": 2,
  "updated": 0,
  "version_conflicts": 0,
  "failures": []
}
```

These are **illustrative fields**; the actual response includes many more fields and may differ if re-run or under concurrent writes. Do not treat HTTP 200 as sufficient: verify `failures` is empty, `version_conflicts = 0`, and document counts match expectations.

Important requirement: `_reindex` requires `_source` on source documents; it takes a logical snapshot of the documents to transfer and rewrites them to the destination index. It does not automatically copy mappings, index settings, templates, or aliases. Never reindex with source and destination pointing to **the same index**.

### 6.7. Compare Data Before Switching the Alias

```http
GET /lab_mapping_v1_010/_count
GET /lab_mapping_v2_010/_count

GET /lab_mapping_v2_010/_mapping/field/price

GET /lab_mapping_v2_010/_search
{
  "query": {
    "range": {
      "price": { "gte": 100000 }
    }
  },
  "sort": [
    { "order_id": "asc" }
  ]
}

GET /lab_mapping_v2_010/_search
{
  "size": 0,
  "aggs": {
    "total_price": {
      "sum": { "field": "price" }
    }
  }
}
```

**Expected in lab:** both v1 and v2 have 2 documents; v2 mapping has `price: long`; range query `price >= 100000` returns one order `order-1`; `sum(price)` aggregation equals `240000`. On v2, `customer.raw` is populated for both documents because they were indexed directly under the new mapping.

When verifying a real migration, **equal counts are necessary but insufficient**: check a sample of IDs, transformed `_source` values, business query results, aggregations, sorting, permissions, and latency. Data can be duplicated, skipped, or mistyped even when total document counts match.

### 6.8. Switch the Index Alias in a Controlled Manner

Before switching:

```http
GET /_alias/lab_mapping_read_010
```

If the alias currently points **only** to `lab_mapping_v1_010`, send one request with two actions:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "lab_mapping_v1_010",
        "alias": "lab_mapping_read_010"
      }
    },
    {
      "add": {
        "index": "lab_mapping_v2_010",
        "alias": "lab_mapping_read_010"
      }
    }
  ]
}
```

Valid action batches are applied by Elasticsearch via cluster-state alias updates. **Verify** `acknowledged`, `errors`, and `action_results` if present: some action errors may yield partial outcomes depending on parameters/version. Never declare cutover successful on HTTP 200 alone.

Verify:

```http
GET /_alias/lab_mapping_read_010

GET /lab_mapping_read_010/_search
{
  "query": {
    "range": {
      "price": { "gte": 100000 }
    }
  }
}
```

Applications reading via `lab_mapping_read_010` should now see v2 data. Index v1 remains available for comparison and, if appropriate, rolling back the alias. Do not delete v1 immediately after switching the alias.

## 7. What If Applications Are Writing Concurrently?

This step is frequently skipped in brief reindex examples. A single `_reindex` run **does not** automatically track changes happening after it starts reading the source. If the application keeps writing to v1 during reindex/cutover, new inserts, updates, or deletes may **fail to reach v2**.

```mermaid
sequenceDiagram
    participant App as Application
    participant V1 as Index v1
    participant V2 as Index v2
    App->>V1: Write document A
    Note over V1,V2: Reindex reads source snapshot
    V1->>V2: Copy A and existing data
    App->>V1: Update or write B
    Note over V2: B / update to A may be missing in v2
    App->>V2: Cutover once delta is synced and verified
```

Common strategies:

1. **Maintenance window / quiesce writes:** stop or pause writes to v1, wait for in-flight requests to finish, reindex, verify, switch read/write aliases, then resume writes. Easiest to control if downtime is acceptable.
2. **Controlled dual-write:** application writes with stable IDs to both indices during transition, handling retries, single-side failures, and update ordering. More complex; requires reconciliation if data mutates heavily.
3. **Backfill + delta sync:** copy initial data, continuously capture post-snapshot changes via logs/CDC or a reliable application mechanism, sync creates/updates/deletes, then briefly pause writes to finalize reconciliation and cutover.

For **write aliases**, if an alias points to multiple indices, set `is_write_index` properly; do not assume Elasticsearch guesses where to write. Switching an alias only reroutes API calls after the switch and does not guarantee data parity between the two indices.

Rollbacks also need a data plan: after cutover, if only v2 receives new writes, pointing the alias back to v1 can **hide new data**. Plan reverse sync or safe dual read/write paths before rolling back, rather than treating an alias swap as a complete recovery plan.

## 8. Pre-Migration Configuration and Operational Risk Checks

| Question | Action Required |
| --- | --- |
| Can the data be reindexed? | Verify `_source` is enabled and complete, `read` permission on source, `write` on destination, and healthy shard state. |
| Is the new mapping right? | Confirm data types, analyzers, normalizers, doc values, `object`/`nested`, vector dimensions, dynamic mapping, and index templates affecting v2. |
| Are field values convertible? | Check missing/malformed values, numeric overflow, timezones, number separators, language; test on a sample first. |
| Does the cluster have enough resources? | Check spare disk for both indices, heap, CPU, I/O, replicas, refresh/merge, and query load; use throttling/slicing as appropriate. |
| What if reindex fails midway? | Inspect `failures`, `version_conflicts`, and task ID if async; decide how to retry or safely recreate the target index. |
| Are there concurrent writes? | Choose write pause, dual-write, or delta sync; verify creates, updates, and deletes. |
| How does the app cut over via alias? | Check which index the alias points to, manage permissions, write index, rollback, and logging. |
| How to recover if migration breaks? | Keep v1 until verification finishes, use snapshot/restore for off-cluster recovery, and test rollback. |

For very large indices, run `POST /_reindex?wait_for_completion=false` to get a task ID and monitor via `GET /_tasks/{task_id}`. Options like `requests_per_second`, `slices`, and `conflicts` must be weighed for performance and consistency; `conflicts=proceed` does not fix mapping or script errors. **Never** enable infinite retries without knowing which documents were skipped.

Notable limits:

- Changing `dynamic` or adding new templates/fields does not fix bad mappings inside existing segments.
- Changing an index-time analyzer can alter tokens and relevance. Compare search results before and after, not just document counts.
- Switching `object` to `nested` changes how object-group queries work; update Java/Spring Data queries accordingly.
- For `dense_vector` or vector search, changing dimensions/encoding/indexing strategy usually requires designing a new index and possibly **recomputing embeddings**.
- Data streams use dedicated backing indices and templates; changing mappings on backing indices follows data-stream procedures rather than plain index alias swaps.
- Some index settings are dynamic; some are static. **Mapping changes** and **index setting changes** are two separate API categories with different constraints.

## 9. Lab Cleanup and Practicing Rollback

To demonstrate rollback in the lab while keeping v1 and v2, send:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "lab_mapping_v2_010",
        "alias": "lab_mapping_read_010"
      }
    },
    {
      "add": {
        "index": "lab_mapping_v1_010",
        "alias": "lab_mapping_read_010"
      }
    }
  ]
}
```

After rolling back the alias, queries on `price` once again run against v1's `keyword` mapping. This proves that an alias only changes **routing targets**, without altering schemas or data.

**Clean up resources when finished:** confirm both indices are the lab ones, no application is using them, and no concurrent writes remain before deleting:

```http
GET /_alias/lab_mapping_read_010
GET /lab_mapping_v1_010/_count
GET /lab_mapping_v2_010/_count

DELETE /lab_mapping_v2_010
DELETE /lab_mapping_v1_010
```

The `lab_mapping_read_010` alias disappears once no index carries it. `DELETE /{index}` wipes every document and mapping in that index; use it only for **these exact two lab names**. Never use wildcards, never delete data directories/Docker volumes to clean up a lab, and never delete a production v1 index post-cutover without an approved retention/backup policy.

## 10. Common Misunderstandings

**“`PUT /_mapping` returned success, so all old documents have the new structure.”** False. Mapping only controls how values are indexed; historical values must be reprocessed when a change requires new Lucene structures.

**“Adding `customer.raw` makes `terms` aggregations on all old documents work immediately.”** False. New multi-fields are not automatically added to already-indexed documents; run controlled `_update_by_query` or reindex.

**“Changing a field's type by overwriting `type` in the JSON mapping is enough.”** False. An already-indexed field's type usually cannot be changed directly; create a destination index with the right mapping and reindex.

**“`_reindex` automatically copies mappings, settings, templates, and aliases.”** False. Configure the destination index first, verify data, and route aliases separately.

**“A field alias renames a field across every API.”** False. Field aliases serve specific read/query contexts, do not alter `_source`, cannot accept writes under the alias name, and are not index aliases.

**“Atomic alias switching means zero lost writes.”** False. Alias switch atomicity does not handle writes arriving while data is being copied.

**“Once document counts match, the old index can be deleted.”** Not enough. Verify data contents/types, business queries, concurrent writes, performance, permissions, and recovery plans.

## 11. Reinforcement Exercises

1. **Classify changes:** given requests to add `status`, convert `price: keyword → long`, add `customer.raw`, change `customer: text → keyword`, and create `customer_name`, decide whether to use `_mapping`, a field alias, or a new index.
2. **Reindex a multi-field:** before and after `_update_by_query`, run a `terms` aggregation on `customer.raw` to observe the difference. Explain why the mapping showed `raw` while old documents initially had no values.
3. **Handle invalid data:** add `"price": "khong-biet"` to v1 in a separate lab; observe the conversion failure during `_reindex`, and design validation/filtering or sanitization rules before migration.
4. **Compare queries:** run `range` and `sum` on v2 `price`; explain why `long` fits integer prices better than `keyword`.
5. **Migration with concurrent writes:** assume 100 new orders arrive per second. Design a sequence of steps ensuring no writes to v2 are missed during reindexing and when switching read/write aliases.
6. **Rollback:** keeping both indices, switch the alias v1→v2→v1 and describe when a rollback risks missing recent writes.
7. **Align with Java code:** if a Spring Data Elasticsearch DTO changes `price` from `String` to `Long`, what changes are required in mappings, conversion, index names/aliases, and integration tests?

**Completion criteria:** learners know when mappings can be updated in place, understand why mapping changes may require reprocessing old data, can build v2 + reindex + verify + cut over aliases, and can explain migration risks on write-active systems.

## 12. Official Documentation

- [Elastic — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elastic — Update mapping API examples](https://www.elastic.co/docs/manage-data/data-store/mapping/update-mappings-examples)
- [Elastic — Update field mappings API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-mapping)
- [Elastic — Reindex documents API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic — Index aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Field alias](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/field-alias)
- [Elastic — Modify a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/modify-data-stream)

Update capabilities and parameter names depend on Elasticsearch version; always consult the documentation for your **actual cluster**, especially before changes involving analyzers, vector fields, dynamic templates, or data streams.
