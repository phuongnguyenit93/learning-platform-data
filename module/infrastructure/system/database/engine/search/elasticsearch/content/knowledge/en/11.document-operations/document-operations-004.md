# Whole-Document Replacement and Handling Removed Fields in Elasticsearch

## 1. Lesson Objectives and Scope

This lesson belongs to the **Document Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. In product search, log, document, or analytics systems, Java/Spring Boot applications typically sync records from an authoritative data source into Elasticsearch to support mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search. When the source schema or content changes, a common requirement is **removing a field from a document**, such as stopping storing `legacy_price`, `old_category`, or unnecessary personal attributes.

A common mistake: **omitting a field from a request is not enough to conclude that the field will be removed**. The outcome depends on whether you call the **Index API** to replace the document or the **Update API** for a partial merge, as well as refresh policies, mappings, scripts, data sources, and concurrency handling.

After this lesson, you will be able to:

- Clearly distinguish **whole-document replacement** from **partial updates**, scripted updates, and document deletion.
- Predict the state of `_source`, indexed fields, and searchability when **omitting**, **setting `null`**, or **removing** a field.
- Use `PUT /{index}/_doc/{id}` to replace the entire document content by ID.
- Use `POST /{index}/_update/{id}` with `doc` or a Painless `script`, knowing when old fields persist.
- Analyze impacts on nested objects, `nested`, arrays, mappings, search, aggregations, and vector fields.
- Use optimistic concurrency control (`_seq_no`, `_primary_term`) to prevent **lost updates** when multiple sources write to the same document.
- Design synchronization from PostgreSQL or event sources to Elasticsearch, apply schema changes, and verify results via the REST API.
- Integrate with the Elasticsearch Java API Client/Spring Data Elasticsearch and test missing-field scenarios, race conditions, retries, and the Bulk API.

> **Core rule:** The Index API with the same `_id` indexes **the entire new content**, replacing the previous document version. The Update API with `doc` performs a **partial merge**; old fields omitted from `doc` are **normally preserved**. To remove a field via the Update API, an explicit deletion operation—typically a Painless script—is required.

In this lesson, a **document** is a logical entity in Elasticsearch with an `_id` and `_source` content (if enabled/stored). A **field** is an attribute within a document. "Removed field" here primarily means **the field is no longer present in the logical content of the new document**, not that the field definition is deleted from the mapping or that every physical byte in Lucene segments is immediately erased.

## 2. Four Easily Confused Operations

| Need | Typical REST API | Effect on Omitted Fields | Notes |
|---|---|---|---|
| Create or replace the entire document by ID | `PUT /products-v1/_doc/P001` | **Removed from the new document** | Body represents the entire desired document |
| Update selected fields | `POST /products-v1/_update/P001` with `doc` | **Preserved** unless modified by update logic | Can merge objects; arrays require separate checks |
| Remove one or more fields | `POST /products-v1/_update/P001` with `script` | Target field is removed by the script | Guard against missing fields, permissions, and concurrency |
| Delete the entire document | `DELETE /products-v1/_doc/P001` | Logical document is deleted | Different from removing just one field |

Another case is `_update_by_query`: updating multiple documents matched by Query DSL, usually via a script. It is not equivalent to sending a full body to batch-replace documents, and requires controlling document counts, conflicts, resources, retries, and throughput.

### 2.1. Modeling Before and After States

Suppose the initial document is:

```json
{
  "product_id": "P001",
  "name": "Bluetooth Headphones",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "black",
    "warranty_months": 12
  }
}
```

The application wants the new state:

```json
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  }
}
```

That means updating the name, price, and warranty while **completely removing** `legacy_label` and `details.color`. There are two technical approaches:

1. **Replace the entire document** with the target body, ensuring every field to keep is present.
2. **Scripted update** to modify fields and remove obsolete ones.

If you only send `{"doc":{"name":"Bluetooth Headphones Pro","details":{"warranty_months":24}}}`, you **cannot assume the result matches the target body**: fields omitted from the partial `doc` can remain in the document; specifically, `legacy_label` and `details.color` will not disappear on their own.

## 3. Preparing the Practice Index and Data

Examples in this lesson use **Kibana Dev Tools Console** syntax. With cURL or a Java HTTP client, supply the JSON body, appropriate headers, and actual URL. Only run create/delete/modify requests on a learning cluster or test index, never directly on production data.

### 3.1. Create an Index with an Explicit Mapping

```http
PUT /products-replacement-lab-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_minor": { "type": "long" },
      "stock": { "type": "integer" },
      "legacy_label": { "type": "keyword" },
      "details": {
        "properties": {
          "color": { "type": "keyword" },
          "warranty_months": { "type": "integer" }
        }
      },
      "updated_at": { "type": "date" }
    }
  }
}
```

Setting `number_of_replicas=0` lets the example run on a single data node and is not a production recommendation. For production, replicas, refresh, index lifecycle, security, and snapshots must be designed for fault tolerance and resources. `dynamic: "strict"` catches fields outside the schema; **it does not require every declared field to appear in every document**.

### 3.2. Ingest the Initial Document

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Bluetooth Headphones",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "black",
    "warranty_months": 12
  },
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Verify:

```http
GET /products-replacement-lab-v1/_doc/P001
```

Abbreviated illustrative response:

```json
{
  "_index": "products-replacement-lab-v1",
  "_id": "P001",
  "_version": 1,
  "found": true,
  "_source": {
    "product_id": "P001",
    "name": "Bluetooth Headphones",
    "price_minor": 1590000,
    "stock": 10,
    "legacy_label": "old",
    "details": {
      "color": "black",
      "warranty_months": 12
    },
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

Actual `_version`, `_seq_no`, and `_primary_term` values depend on index state. Status `201 Created` typically appears when a new document is created; writing again to the same ID can return `200 OK` with `result: "updated"`.

## 4. **Whole-Document** Replacement via the Index API

### 4.1. Index API with an Existing ID Is a Replace

Send the full desired content, intentionally **omitting** `legacy_label` and `details.color`:

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

This performs a **full re-index of the complete content under the same ID**. Elasticsearch creates a new logical version of the document per the request, replacing the old content. Fields absent from the new body will **no longer exist in the new `_source`**, provided no ingest pipeline or other transformation explicitly adds them.

Read back:

```http
GET /products-replacement-lab-v1/_doc/P001
```

Expected `_source` result:

```json
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro",
  "price_minor": 1690000,
  "stock": 10,
  "details": {
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

**Critical requirement:** every field you want to retain—such as `stock`, `product_id`, and `price_minor`—must be included in the new body. If the application sends only two fields, the Index API **does not preserve the rest for you**.

### 4.2. Why Can This Approach Cause Data Loss?

Suppose an application manages product descriptions but does not own inventory. An erroneous request:

```http
PUT /products-replacement-lab-v1/_doc/P001
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro"
}
```

Without pipeline enrichment, the new document contains only `product_id` and `name`. `stock`, `price_minor`, `details`, and `updated_at` are stripped from the logical content. From the read model's perspective, this is unintended data loss.

**Lesson:** Only use whole-document replacement when the caller possesses an **authoritative, complete snapshot** of the document and knows exactly which fields must exist. For data assembled from multiple sources, identify field ownership and use a centralized projection or an appropriate update strategy rather than letting individual services replace the whole document.

### 4.3. Is the Index API a Field-by-Field Update?

No. A `PUT /{index}/_doc/{id}` command does not perform a "partial merge" across fields merely because the ID already exists. Even if the document contains many text, nested, keyword, or vector fields, **the new body is the sole source for rebuilding the indexed representation** of the document.

Therefore, when submitting a new document:

- Tokens in `name`'s inverted index are regenerated from the analyzer and the new content.
- New numeric values are used for `range`, `sort`, and aggregations after an appropriate refresh.
- Fields dropped from the new body no longer have indexed values for the new document version.
- Vector fields omitted from the payload no longer have embeddings in the new document; vector queries requiring that field may skip or process the document differently.
- `nested` data and arrays are rebuilt from the new body, not "carried over" from the previous version.

These are **document replacement semantics**, not direct edits to a slot inside a Lucene segment. Elasticsearch/Lucene may mark old versions as deleted and reclaim physical bytes later via merges. Temporary persistence of old segments **does not mean the old document remains valid in search results after refresh**.

## 5. Update API with `doc`: **Partial Merge, Does Not Remove Omitted Fields**

Suppose we restore the initial state using the Index API:

```http
PUT /products-replacement-lab-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Bluetooth Headphones",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "black",
    "warranty_months": 12
  },
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Perform a partial update:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "doc": {
    "name": "Bluetooth Headphones Pro",
    "details": {
      "warranty_months": 24
    },
    "updated_at": "2026-11-29T10:00:00Z"
  }
}
```

The Update API reads the current document content, merges `doc`, and reindexes the updated version. **Unmentioned fields are not automatically deleted.**

Expected logical result:

```json
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro",
  "price_minor": 1590000,
  "stock": 10,
  "legacy_label": "old",
  "details": {
    "color": "black",
    "warranty_months": 24
  },
  "updated_at": "2026-11-29T10:00:00Z"
}
```

In this example, `details` is a **regular JSON object**; partial merging into an object preserves untouched keys. However, **do not generalize from this that arrays or nested arrays merge element by element**.

### 5.1. Clear Comparison of Results

| Field | Initial Document | Replace Sending Only New Fields | Update `doc` Omitting Fields |
|---|---|---|---|
| `name` | "Bluetooth Headphones" | New value if sent | New value if sent |
| `price_minor` | 1,590,000 | **Lost** if not sent | Preserved if not sent |
| `stock` | 10 | **Lost** if not sent | Preserved if not sent |
| `legacy_label` | "old" | **Lost** if not sent | **Still "old"** |
| `details.color` | "black" | Lost if omitted in new object | **Usually preserved** when merging another key |
| `details.warranty_months` | 12 | New value if sent | New value if sent |

If a system has migrated to a schema without `legacy_label`, partial updates can allow the old field to linger across many updates. Over time this impacts data security, queries/aggregations, and index overhead.

### 5.2. `doc_as_upsert` Does Not Change Field-Deletion Semantics

When using:

```http
POST /products-replacement-lab-v1/_update/P002
{
  "doc": {
    "product_id": "P002",
    "name": "Wireless Mouse",
    "price_minor": 490000,
    "stock": 20
  },
  "doc_as_upsert": true
}
```

If `P002` **does not exist yet**, `doc` can be used to create a new document. If it already exists, `doc` is used for a partial update. **`doc_as_upsert` does not turn a partial update into a full replace** for an existing document.

Validate required fields on creation: a partial `doc` missing `price_minor` could create a document without a price via upsert unless upstream validation prevents it.

### 5.3. `detect_noop`

The Update API can recognize certain cases where a partial document makes no content change and return `result: "noop"` instead of reindexing. This avoids unnecessary work, but does not solve field deletion: **a field absent from `doc` is not treated as a delete command**.

## 6. Three Distinct States: Omitted, `null`, and Explicitly Removed

In JSON, a field can be:

1. **Absent**: no key exists in the object.
2. **Present with `null`**: key exists with a JSON `null` value.
3. **Present with a value**: such as `0`, `""`, `[]`, or `false`.

These cases can carry very different semantics for document updates.

### 6.1. In the Index API (Full Replace)

```http
PUT /products-replacement-lab-v1/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Mechanical Keyboard",
  "price_minor": 1290000,
  "stock": 0,
  "legacy_label": null
}
```

In the new document:

- `legacy_label` **has a key in `_source`** with value `null`.
- With a standard `keyword` mapping and no `null_value` configured, a null field typically **produces no indexed value** for `term`/`exists` to match.
- `stock: 0` is an actual integer; it is not equivalent to null or a missing field.
- Omitted fields, such as `details`, **have no key in the new `_source`**.

### 6.2. In the Update API (Partial Merge)

```http
POST /products-replacement-lab-v1/_update/P003?refresh=wait_for
{
  "doc": {
    "legacy_label": null
  }
}
```

This request sets the `legacy_label` key to `null` in `_source` via merge semantics—**it does not delete the key**. If business requirements forbid the payload or `_source` from containing that field at all, sending null is insufficient.

### 6.3. `exists` Queries Check Indexed Values, Not Mere JSON Keys

Try it:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "exists": {
      "field": "legacy_label"
    }
  }
}
```

The result of `exists` can differ from seeing a key in `_source`. Elasticsearch treats `null` or empty arrays as having **no indexed value** in many standard mappings; an empty string `""` may still be indexed as a value. Settings such as `null_value`, `ignore_above`, `ignore_malformed`, `index`, and `doc_values` also affect behavior.

Therefore, to verify **a field was truly removed from JSON content**, inspect the document's `_source` by ID. To verify **it no longer participates in filters/aggregations**, inspect queries and corresponding indexed values after a refresh.

### 6.4. Recommended API Contract

If an application needs to distinguish "unchanged", "set to null", and "remove field", design **three explicit actions** rather than letting a single generic DTO guess.

Example business request:

```json
{
  "set": {
    "name": "Bluetooth Headphones Pro"
  },
  "remove": [
    "legacy_label",
    "details.color"
  ]
}
```

This is an **application-level API contract**, not a built-in body format understood directly by Elasticsearch's Update API. The backend must validate allowed editable/removable fields, translate into the right operation, and prevent callers from deleting mandatory or sensitive fields.

## 7. Removing Fields Precisely with a Painless Script

When you need to preserve most of an old document while **explicitly removing** one or more fields, use the Update API with `script`. Elasticsearch runs the script in the document update context and reindexes the resulting content.

### 7.1. Removing a Top-Level Field

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove(params.field)",
    "params": {
      "field": "legacy_label"
    }
  }
}
```

Preconditions: `P001` exists, `_source` is available, and scripting is permitted by cluster configuration. The `legacy_label` field is removed from the logical content after the update. If the field does not exist, `remove` does not create a new field; you can optimize to avoid unnecessary reindexing.

### 7.2. Guarding When the Field Does Not Exist

The following example uses `containsKey` to skip unnecessary reindexing when the field is absent. The script string is on one line so the request is valid JSON and can be pasted directly into Dev Tools:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey(params.field)) { ctx._source.remove(params.field); } else { ctx.op = 'noop'; }",
    "params": { "field": "legacy_label" }
  }
}
```

The first example is readable for illustration; the second is valid JSON and should be preferred when copying into Dev Tools.

### 7.3. Removing a Key Inside a Nested Object

Assuming `details` is a standard JSON object:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.containsKey('details') && ctx._source.details != null) { ctx._source.details.remove('color'); } else { ctx.op = 'noop'; }"
  }
}
```

If you need to remove the entire `details` object:

```http
POST /products-replacement-lab-v1/_update/P001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('details')"
  }
}
```

**Note:** This modifies `_source`, not the **index mapping** for `details.color`. The mapping still describes the field that once existed; whether any documents still use that field is separate.

### 7.4. Never Let Clients Submit Arbitrary Scripts

In production APIs, do not allow end users to provide arbitrary Painless script bodies directly. The backend should:

- Define an **allowlist** of fields permitted to be edited or removed.
- Derive user/tenant authorization from authenticated identity, not arbitrary route keys.
- Encapsulate scripts into structured operations, passing values via `params`.
- Test missing fields, null objects, mismatched types, and deleted documents.
- Log only necessary metadata; never log full `_source` payloads containing sensitive data.

## 8. Handling Arrays and `nested`: Do Not Assume Sub-Key Deletion

Arrays are a frequent source of bugs because applications tend to treat an array of objects like a child table that merges automatically. In Elasticsearch, `_source` is still JSON; the Update API with `doc` does not execute business logic like "match elements by `id` and merge each item" unless you build that logic yourself.

Example document:

```json
{
  "product_id": "P010",
  "name": "Smartphone",
  "tags": ["new", "sale"],
  "variants": [
    { "sku": "A", "stock": 5 },
    { "sku": "B", "stock": 9 }
  ]
}
```

Send a partial update:

```http
POST /products-variants-lab/_update/P010
{
  "doc": {
    "tags": ["new"],
    "variants": [
      { "sku": "A", "stock": 6 }
    ]
  }
}
```

**Assumption:** index `products-variants-lab` already exists and holds document `P010` with an appropriate mapping. The example shows that sending a **new array** replaces the array content for that field rather than keeping `sku=B`. This differs from merging regular objects by key.

### 8.1. `nested` Is Not an Automatic Relational Table

If the mapping declares `variants` as type `nested`, each element can be indexed as an internal Lucene document linked to the parent document to preserve per-element field correlation. **That does not provide update-by-element-ID by default.** Whenever the root document is indexed/updated, the related search structures are rebuilt.

Replacing the entire document while omitting a variant from the array removes that variant from the new version. In a partial update supplying an array with only variant A, variant B's content is not preserved simply because B existed previously.

### 8.2. If You Only Want to Remove One Element by SKU

There are two common approaches:

1. **Read the full document**, modify the array in application code, and replace the document via whole-document Index API with concurrency control.
2. Use a **Painless script** on `ctx._source.variants`, find the element by `sku` and remove/update it with existence checks, then verify the result.

Business pseudocode:

```text
read current variants
validate caller owns product
filter variants where sku != "B"
write updated full document with optimistic concurrency
```

If individual variants change at high frequency with many concurrent writers, consider **modeling variants as separate documents**, though you must evaluate queries, aggregations, product/variant consistency, and shard distribution costs.

## 9. Index Mappings Differ from Current Document Data

A common misconception: "Once a field is removed from every document, `GET /_mapping` won't show it anymore either."

**Incorrect.** A mapping describes how fields are indexed when present. When whole-document replacement removes `legacy_label` from document `P001`:

- `GET /products-replacement-lab-v1/_doc/P001` will no longer have the `legacy_label` key.
- An `exists` query on the updated document will no longer find an indexed value after an appropriate refresh.
- `GET /products-replacement-lab-v1/_mapping` **can still contain** the `keyword` definition of `legacy_label`.
- Other un-updated documents may still contain `legacy_label` and remain searchable on that field.
- The cluster does not automatically strip a field from the mapping just because no recent documents use it.

If you want to **remove the field definition from the index mapping**, the standard approach is to **create a new index with the updated mapping**, then reindex/reload documents with the field removed. You cannot arbitrarily delete an existing field from an active index's mapping with a delete-field operation.

### 9.1. Inspecting Across Three Layers

| Layer to Inspect | How to Observe | What It Proves |
|---|---|---|
| Document `_source` | `GET /{index}/_doc/{id}` | Logical content of the current document |
| Indexed value | `exists`, `term`/`range` queries, sort, aggregation, `fields` | Whether it still participates in search/analytics |
| Mapping | `GET /{index}/_mapping` | Whether the index schema still declares the field |

Do not rely on a single check to infer all three. Moreover, `_source` **source filtering** on GET/search can hide a field in responses **without removing it from the document at all**. For example, `_source_excludes=legacy_label` only trims the returned response; it is not a mutation.

### 9.2. When the Removed Field Contains Sensitive Data

Whole-document replacement or script removal removes the field from the new logical document, but does not guarantee **immediate erasure of all physical copies** or every place the data ever appeared. Data may still linger in unmerged segments, in-flight replicas, old snapshots, backups, logs, caches, sync sources, or downstream systems.

For legal/privacy data erasure requirements, establish an end-to-end **data deletion process** covering related systems, retention, snapshots, logs, and actual infrastructure guarantees. Never claim that `ctx._source.remove` equals immediate verifiable physical erasure everywhere.

## 10. Search Visibility: Refresh and Consistency

Elasticsearch is a **near real-time** search system. After a successful Index/Update API write, a GET by ID (real-time by default in normal situations) can see the new version, while `_search` does not reflect the change until a refresh.

For example, remove `legacy_label` via replacement or script, then query immediately:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "term": {
      "legacy_label": "old"
    }
  }
}
```

If a refresh has not happened yet, search results can temporarily reflect the **old version** of the document. Once an appropriate refresh completes, the new version becomes visible to search.

Common parameters supported on write APIs:

| Parameter | Meaning | Cost |
|---|---|---|
| Default | Returns after the write per endpoint contract | Does not force opening a new search reader immediately |
| `refresh=true` | Triggers an immediate refresh on affected shards | Can increase small segments, overhead, and latency |
| `refresh=wait_for` | Waits for a refresh so the change is visible to search | Can increase wait time; depends on refresh schedule |
| `POST /{index}/_refresh` | Explicitly requests refreshing the index | Avoid calling after every document in high-throughput ingestion |

In real environments, prefer designing a **search freshness SLO** instead of adding `refresh=true` to every request. `refresh=wait_for` is helpful in tests or explicit "save then search" workflows, but **does not create a transaction between Elasticsearch and PostgreSQL**.

### 10.1. Field Removal and Search API vs. Delete API

If the document still exists without `legacy_label`, running:

```http
GET /products-replacement-lab-v1/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "product_id": "P001" } },
        { "exists": { "field": "legacy_label" } }
      ]
    }
  }
}
```

will return no hit for `P001` after refresh. That **does not mean document `P001` was deleted**. GET by ID will still return `found: true`. Deleting the entire document via `DELETE /_doc/P001` is a completely different operation.

## 11. Optimistic Concurrency Control: Preventing Lost Updates

### 11.1. Overwrite Scenario When Two Applications Edit Concurrently

Suppose two services read the same document version:

```text
T0: Search Service reads P001 (stock=10, name="Headphones")
T1: Inventory Service updates stock=9
T2: Search Service sends the whole body read at T0 with new name and stock=10
T3: Resulting document may have stock=10 -> inventory update lost
```

This bug is called a **lost update**. Whole-document replacement easily introduces it if a caller does not own every field or uses a stale snapshot.

### 11.2. Using `_seq_no` and `_primary_term`

Read the document with metadata:

```http
GET /products-replacement-lab-v1/_doc/P001
```

The response may contain:

```json
{
  "_index": "products-replacement-lab-v1",
  "_id": "P001",
  "_seq_no": 8,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "product_id": "P001",
    "name": "Bluetooth Headphones",
    "price_minor": 1590000,
    "stock": 10
  }
}
```

The numbers `8` and `1` are illustrative only. When performing a conditional replace, use the **actual values read**:

```http
PUT /products-replacement-lab-v1/_doc/P001?if_seq_no=8&if_primary_term=1
{
  "product_id": "P001",
  "name": "Bluetooth Headphones Pro",
  "price_minor": 1690000,
  "stock": 10
}
```

If the document was updated after the read, Elasticsearch returns **HTTP 409 Conflict**, typically with `version_conflict_engine_exception`. The caller must re-read the new state and reconcile changes before writing again, rather than blindly retrying the stale body.

**Do not copy `8`/`1` from the example into production.** `_seq_no` and `_primary_term` belong to the live state of the document and primary shard at read time.

### 11.3. Does the Partial Update API Prevent All Conflicts?

The Update API internally executes a **get → script/merge → index** sequence on Elasticsearch with conflict detection. This reduces the need for clients to manually GET then PUT for small changes, yet **does not provide multi-document ACID transactions** or resolve every concurrent business rule.

- If you overwrite `stock` with a value computed from an old snapshot, even using the Update API, that value can still be wrong.
- For relative increment/decrement logic, use a script operating on current state and validate business constraints.
- `retry_on_conflict` can help for certain Update API calls, but should not be blindly enabled when scripts have side effects or event order matters.
- When receiving `409`, decide whether to retry, compensate, or error per business requirements.

Example adjusting inventory based on current state (the lab mapped `stock: integer`):

```http
POST /products-replacement-lab-v1/_update/P001?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.stock += params.delta",
    "params": {
      "delta": -1
    }
  }
}
```

**This is only a syntax example** on the existing `stock` field. Real e-commerce systems must enforce non-negative inventory, update authorization, event ordering, and overselling prevention before mutating state. Moreover, retrying after an **ambiguous network timeout** can decrement stock twice; relative adjustments are not inherently idempotent.

### 11.4. Using Stable IDs and Event Ordering During Sync

In a pipeline from PostgreSQL to Elasticsearch:

```mermaid
flowchart LR
    API["Spring Boot App"] --> DB[("PostgreSQL: source of truth")]
    DB --> OUT["Transactional outbox / CDC"]
    OUT --> WORK["Indexer: projection + version"]
    WORK --> ES[("Elasticsearch search index")]
    API -->|Query DSL| ES
```

Standardize:

1. Stable `_id` based on the business key.
2. Events carrying a version or sequence to handle **out-of-order delivery**.
3. Updates designed to be **idempotent** on retry.
4. Field names and schema versions managed from a single source.
5. When the source drops a field from its data, the indexer explicitly **removes the field from the search document**, rather than merely omitting it from a partial update.

For frequently updated entities, sending the **entire latest projection** can be simpler and safer than stitching together dozens of partial updates, provided stale writes are blocked and authoritative data is complete.

## 12. Bulk API: `index` vs. `update`

The Bulk API executes multiple actions in one NDJSON request. Different actions carry different semantics:

| Bulk Action | Effect |
|---|---|
| `index` | Indexes a new document or replaces the entire content of a document with the same ID |
| `create` | Creates only if a document with that identifier does not yet exist |
| `update` | Partial update or script/upsert depending on the body |
| `delete` | Deletes the entire document |

Example batch combining replace and partial update:

```http
POST /_bulk
{ "index": { "_index": "products-replacement-lab-v1", "_id": "P004" } }
{ "product_id": "P004", "name": "Bluetooth Speaker", "price_minor": 590000, "stock": 2 }
{ "update": { "_index": "products-replacement-lab-v1", "_id": "P001" } }
{ "doc": { "stock": 7 } }
```

- The `index` action replaces `P004`'s old content if it existed; omitted old fields are dropped.
- The `update` action on `P001` updates only `stock` via partial merge, preserving other fields.
- Bulk can return **HTTP 200 with `errors:true`** if some items hit mapping errors, version conflicts, or cluster backpressure; inspect every `items[].status`/`error`.
- Actual payloads must be **NDJSON** ending with a trailing newline. Never treat Bulk as an atomic transaction across all items.

Example using a field-removal script in Bulk:

```http
POST /_bulk
{ "update": { "_index": "products-replacement-lab-v1", "_id": "P001" } }
{ "script": { "source": "ctx._source.remove('legacy_label')" } }
```

Actions must check `_id`, routing if custom routing is enabled, and the target schema. If IDs can collide across routing keys, omitting routing in Bulk can hit the wrong shard or create skewed data.

## 13. Removing a Field Across Many Documents with `_update_by_query`

Suppose an index has millions of documents containing `legacy_label` and the business decides to retire the field. You can consider the Update By Query API with a removal script:

```http
POST /products-replacement-lab-v1/_update_by_query?conflicts=proceed&refresh=true
{
  "query": {
    "exists": {
      "field": "legacy_label"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacy_label')"
  }
}
```

**This is a wide-impact operation; never run it in production without proper approval and planning.**

Key facts to understand:

- `_update_by_query` uses a snapshot of the index at start time and updates matching documents; **version conflicts** can occur if documents are modified concurrently.
- `conflicts=proceed` lets the job continue past conflicts, but **does not fix conflicted documents**. Inspect `version_conflicts` and plan follow-up handling for the remainder.
- The request above specifies `refresh=true`, which adds refresh overhead; for large datasets, consider another refresh strategy and run during low-traffic windows.
- Depending on version capabilities, the API supports `slices`, `requests_per_second`, and async execution to throttle load; always inspect the actual task result.
- If new documents containing `legacy_label` are still being ingested during execution, a single update-by-query pass will not clean up newly arriving documents.
- Removing the field from documents **does not delete the mapping** from the index.

### 13.1. Safer Approach for a Migration Rollout

1. Stop **producing the old field** from all writers by updating indexers/applications.
2. Test the script in staging and on a small representative set of documents.
3. Take a snapshot or ensure the index can be rebuilt before making changes.
4. Run update-by-query with controlled throughput, concurrency, and scheduling.
5. Check task/status, partial failures, conflict counts, and cluster metrics.
6. Run `exists` queries, sample `_source`, and check logs/metrics for stragglers.
7. If the field must also be removed from the mapping, plan a new index version, reindex, and alias cutover.

For systems with strict retention or data erasure mandates, account for what remains in snapshots and logs rather than checking only the Search API.

## 14. Java and Spring Data Elasticsearch Architecture

### 14.1. Full Replacement via the Elasticsearch Java API Client

Java example constructing the new document with a `Map`. Omitting `legacy_label` from the map means it is **not sent in the whole-document Index API call**:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

public class ProductIndexGateway {
    private final ElasticsearchClient client;

    public ProductIndexGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse replaceProduct() throws IOException {
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("product_id", "P001");
        source.put("name", "Bluetooth Headphones Pro");
        source.put("price_minor", 1690000L);
        source.put("stock", 10);
        source.put("details", Map.of("warranty_months", 24));
        source.put("updated_at", "2026-11-29T10:00:00Z");

        // Do not include legacy_label in source.
        // If P001 exists, the Index API replaces the entire logical document.
        return client.index(i -> i
            .index("products-replacement-lab-v1")
            .id("P001")
            .document(source)
        );
    }
}
```

This illustrates the **Elasticsearch Java API Client**; exact method signatures may vary across client versions. Using a `Map` avoids Jackson camelCase/snake_case ambiguity here. In real applications, validate projections/schemas before sending and use an appropriate alias rather than hardcoding a physical index name.

### 14.2. Partial Updates Do Not Remove Fields by Default

When calling the Update API in the Java client or Spring Data Elasticsearch, sending `doc` containing only `{"name":"..."}` **must not be assumed to delete other fields**. Verify whether the client invokes the **Index API**, **Update API**, or a **script**. Repository method names such as `save` or `update` vary by library and are insufficient to determine the underlying REST call without checking the implementation and version.

Service design should clearly separate business methods:

```java
public interface ProductSearchGateway {
    void replaceCompleteProjection(String productId, Map<String, Object> source);

    void patchAllowedFields(String productId, Map<String, Object> changes);

    void removeLegacyFields(String productId);

    void deleteDocument(String productId);
}
```

**Intent:** callers explicitly choose an operation, avoiding an ambiguous `updateProduct` method that accepts a partial DTO while callers expect omitted fields to be deleted.

### 14.3. Java and DTOs with `null` Fields

With Jackson or other serializers, configurations that **skip null fields** during serialization can omit keys from the request. This produces two completely different effects:

- Calling the **Index API**: the omitted field is absent from the new full body → absent from the new document.
- Calling the **Update API** with `doc`: the omitted field → Elasticsearch is **not instructed to change that field**.

Consequently, a single JSON serialization rule can break a "clear value" endpoint if the backend blurs PATCH and PUT. Consider DTOs that explicitly distinguish **field absent / present with null / remove operation** instead of applying one serialization setting across all use cases.

### 14.4. Sync Contract with PostgreSQL

When PostgreSQL holds a `products` table, the Elasticsearch read model is typically a projection assembled from products, inventory, categories, or review data. When a column/field is dropped from the source schema:

- Never assume subsequent update events will automatically delete the field in Elasticsearch.
- Decide **which fields belong to the projection**; if a field is retired, drop it from **all new documents** and run a migration script.
- Use outbox/CDC with versioning/ordering and stale-event detection.
- Monitor failed document counts, schema compatibility, retries/backoff, dead-letter queues, and per-ID reconciliation.
- When mapping changes are needed, use **new index + reindex + alias cutover** with catch-up for changes occurring during the switch.

Removing sensitive fields requires coordination across the data source, Elasticsearch, snapshots, logs, downstream consumers, and retention policies; fixing a single worker alone does not guarantee old data is gone everywhere.

## 15. Correctness Testing and Error Handling

### 15.1. Verification After Replace or Remove

An automated checklist:

1. **Readback:** GET by ID; verify `found:true` and inspect keys in `_source`.
2. **Search:** run `exists`/`term` queries after an appropriate refresh to ensure the old field no longer matches.
3. **Retained fields:** confirm fields to keep—such as `stock`, `price_minor`, `details.warranty_months`—were not accidentally dropped.
4. **Mapping:** note that the old field remains in `_mapping`; if it must be removed from the schema, schedule a reindex task.
5. **Concurrency:** simulate two writers updating the same ID with differing versions/seq_nos; at least one must trigger conflict handling per policy.
6. **Null/empty/missing:** test all three states; do not use `exists` as a substitute for verifying keys in `_source`.
7. **Bulk/async:** inspect `errors`, `items`, task `failures`, and conflict counts; never equate HTTP 200 with total success.
8. **Sync source:** verify that old events cannot resurrect a removed field after migration.

### 15.2. Common Errors Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Omitted field from `doc` still appears in GET | Partial update merges rather than deleting | Use a `remove` script or authoritative full replacement |
| Field gone in GET, still found briefly in search | Refresh has not occurred yet | Wait for refresh; use `refresh=wait_for` when strictly needed |
| `exists` has no hits, yet `_source` still has `null` | Null is not indexed as a regular value | Inspect `_source`; use a remove script if the key must be deleted |
| `GET /_mapping` still shows old field | Mapping does not auto-delete after document edits | Create a new index if it must leave the schema |
| Replace wiped out inventory | Caller sent incomplete projection or stale snapshot | Only full replace from authoritative source with concurrency control |
| Remove script runtime error | Nested object is null/wrong type or bad path | Check existence and types; write unit/integration tests for scripts |
| `409 version_conflict_engine_exception` | Another writer updated first or seq_no/primary_term is stale | Re-read, reconcile, and retry under control |
| Update By Query modified only part of documents | Conflicts, timeouts, partial failures, or newly ingested data | Inspect response/task and handle remainder |
| Bulk HTTP 200 yet some documents stayed old | `errors:true` or item-level failure | Inspect every item; retry appropriately ensuring idempotency |
| Deleted field reappeared an hour later | Stale worker/event or old projection rewrote the field | Fix all write paths and version/catch-up handling |
| `term` on text field didn't match as expected | Analyzer/Query DSL mismatch with raw text | Use `match` or the appropriate `keyword` subfield |
| Vector query misses document after replace | New payload omitted vector field or mapping mismatch | Ensure projection/vector pipeline integrity and test embeddings |
| Field removal succeeded, yet data remains in snapshots | Snapshots/logs retain older versions | Enforce retention and deletion policies across all copies |

## 16. Practice Exercises

### Exercise 1 — Distinguish Replace vs. Patch

Document:

```json
{
  "product_id": "A01",
  "name": "Phone Charger",
  "price_minor": 300000,
  "stock": 8,
  "legacy_label": "sale-old"
}
```

Predict `_source` after two independent requests:

1. `PUT /_doc/A01` with a body containing only `product_id`, `name`, and `price_minor`.
2. `POST /_update/A01` with `doc` containing only `name` and `price_minor`.

Explain what happens to `stock` and `legacy_label` in each case.

### Exercise 2 — Deleting a Field Yet Still Seeing `null`

A partial update sends `{"doc":{"legacy_label":null}}`. A subsequent GET returns `"legacy_label":null`, while an `exists` query finds no document.

1. Which result reflects `_source` semantics?
2. Why does `exists` not prove the key was deleted?
3. Write an Update API request with a Painless script to delete the key completely and verify.

### Exercise 3 — Preserving Nested Objects

A document has `details.color` and `details.warranty_months`. You need to remove `color`, raise warranty from 12 to 24 months, and preserve stock/price.

Design two approaches:

- Full replacement with a complete snapshot and `if_seq_no`/`if_primary_term`.
- Scripted update removing the nested field and updating the value, handling missing `details`.

Compare pros and cons of each.

### Exercise 4 — Variant Arrays

A document contains a `variants` array with SKUs A, B, and C. A partial update sends an array containing only SKUs A and C.

1. Is SKU B automatically preserved?
2. What must be done if you only want to update A's stock while preserving B and C?
3. When should you consider modeling variants as separate documents?

### Exercise 5 — Lost Update

Two services read the same `_seq_no=10`, `_primary_term=2`. Service A updates `stock` from 10 to 9 and writes successfully. Service B holds the old snapshot, edits the name, and sends a full replacement with `if_seq_no=10&if_primary_term=2`.

Predict Service B's response, explain why the conflict is a safety signal, and describe how to reconcile both the new name and the new stock.

### Exercise 6 — Retiring an Old Field

Two million documents contain `old_category`. The new application uses only `category` and has stopped emitting `old_category`.

Plan a migration using `_update_by_query` or new index + reindex: cover backups, version conflict counts, data consistency, search/aggregation impacts, node resources, preventing stale events from rewriting the field, and rollback procedures.

### Exercise 7 — Mixed Bulk Request

Write a Bulk NDJSON payload containing:
- `index` to completely replace document A.
- `update` to change stock on document B.
- `update` with a script to remove `legacy_label` on document C.
- `delete` for all of document D.

Explain why you cannot conclude the whole batch succeeded solely from HTTP 200, and point out where to read each action's outcome.

### Exercise 8 — Java/Spring Boot Gateway Design

Design a `SearchDocumentGateway` covering use cases: `replaceCompleteProjection`, `patchAllowedFields`, `removeFields`, and `deleteDocument`. Propose DTO types and validation to distinguish absent/null/remove, an optimistic concurrency strategy, and automated tests when deploying a new mapping.

### Exercise 9 — Security and Privacy

A `customer_phone` field must be removed from searchable documents. Why is deleting the field via script in the current index insufficient to claim the information is erased system-wide? List the places that must be evaluated: source of truth, indices/replicas, old segments, snapshots/backups, logs, caches, search responses, and downstream systems.

## 17. Key Takeaways and Decision Rules

```mermaid
flowchart TD
    START["Need to modify document"] --> Q{"Have latest authoritative full projection?"}
    Q -->|Yes| FULL["Index API: whole replace, OCC if contended"]
    Q -->|No| P{"Only updating existing fields?"}
    P -->|Yes| PATCH["Update API + doc, verify merge behavior"]
    P -->|Need to remove field| REM["Update API + Painless remove"]
    P -->|Delete entire doc| DEL["Delete API"]
    FULL --> VERIFY["GET _source + search check after refresh"]
    PATCH --> VERIFY
    REM --> VERIFY
    DEL --> VERIFY
    VERIFY --> M{"Need field removed from mapping or all snapshots?"}
    M -->|Mapping| REINDEX["New index + reindex + alias migration"]
    M -->|Sensitive data| ERASE["Cross-system retention/deletion process"]
    M -->|No| END["Monitor, test concurrency and sync"]
```

Summary of behaviors **you cannot infer solely from an API name**:

- **Index API by ID:** the new body is the complete document; omitted fields are absent from the new document.
- **Update API with `doc`:** partial merge; omitted fields are normally preserved.
- **Update API with script:** can delete fields via `ctx._source.remove(...)` or remove keys in nested objects.
- **`null` differs from absent:** a key existing in `_source` does not mean it has an indexed value.
- **Fields in mapping vs. fields in documents:** removing a field from a document does not remove its mapping definition.
- **GET vs. Search immediately after write:** refresh and NRT semantics can temporarily yield different results.
- **Concurrent writes need control:** `_seq_no`/`_primary_term`, event versions, and idempotency help prevent lost updates.
- **Bulk and Update By Query can fail partially:** inspect per-item results, conflicts, and task status.
- **Removing sensitive data requires a system-wide process:** never assume an index update erased every copy across snapshots, logs, and other stores.

When Elasticsearch serves as a read model in Java/Spring Data Elasticsearch applications, choosing between **replace, patch, and remove** must reflect **data ownership, business semantics, and consistency requirements**, rather than picking whichever API requires less code.
