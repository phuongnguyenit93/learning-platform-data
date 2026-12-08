# Evolving Document Models While Preserving Searchability

## 1. Context and Objectives

An application using Elasticsearch might start with simple product-name search, then later need Vietnamese accent-insensitive search, category filtering, price sorting, exact color/size variant matching, or tenant-scoped visibility. Every such change can touch **document shape**, **mappings**, **analyzers**, **ingestion pipelines**, and **Query DSL**.

The challenge is not merely crafting a new schema: while an index is serving live queries, records are continuously inserted, updated, and deleted. Switching indices without a disciplined process can leave users seeing empty results, missing recently updated items, exposed hidden items, or broken aggregations.

This lesson belongs to the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module introduces indexing and full-text search through mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search, alongside shard management, performance, security, backups, and Java/Spring Data Elasticsearch integration. Here we focus on **evolving data models while keeping search uninterrupted and accurate**.

After this lesson, you will be able to:

1. Classify additive vs. breaking changes across documents and mappings.
2. Choose among in-place mapping updates, re-indexing existing documents, or creating a new versioned index.
3. Design read/write aliases alongside backfill and catch-up synchronization plans.
4. Explain why a single `_reindex` or alias swap is insufficient when writes continue concurrently.
5. Validate searchability before and after cutover across document IDs, queries, facets, sorting, relevance, and latency.
6. Run a controlled REST API lab and design a production cutover and rollback plan.

> Commands in this lesson target a **practice cluster**. For production, add data-integrity guarantees, pipeline monitoring, authorization, backups, and writer coordination. An HTTP 200 response alone never proves a migration succeeded.

## 2. Document Models Span Multiple Layers

An Elasticsearch document may originate from relational source tables, yet it is typically **denormalized** for fast reading and search. Each layer evolves on its own lifecycle:

| Layer | Example Change | Observable Impact |
|---|---|---|
| **Authoritative source** | Product adds variants or changes visibility status | Logic building search documents must adapt |
| **JSON document** | Adds `brand`, changes `price` units, adds `variants[]` | Backend and ingestion pipelines must support it |
| **Mapping** | `category` changes from `text` to `keyword` | Changes filter, sort, and aggregation behavior |
| **Analyzer** | Lowercasing, accent folding, Vietnamese tokenization, synonyms | Indexed terms and relevance rankings change |
| **Document granularity** | One doc per product becomes one doc per variant | Grouping, pagination, and hit counts change |
| **Routing/shards** | Routing switches from document ID to tenant | Write, GET, update, delete, and search paths must align |
| **Search API** | Uses new fields, adds facets or semantic search | Query and response contracts must evolve |
| **Security** | Tenant or ACL visibility rules | Search must never leak old or new restricted records |

Evaluate three independent dimensions of compatibility:

- **Data compatibility:** Can legacy source records convert cleanly to the new schema without losing meaning? Converting floats to longs or changing currency units requires deterministic rules.
- **API/query compatibility:** Do existing clients still rely on old field names, types, Query DSL clauses, and response shapes?
- **Search quality compatibility:** Do hit sets, rankings, Vietnamese handling, facets, sorting, and p95 latency still meet product expectations?

A migration can return zero 4xx/5xx errors and still fail if queries that previously found the right product now rank it wrong or miss it altogether.

### 2.1. Choose Document Boundaries Upfront

Example product search document:

~~~json
{
  "product_id": "P-101",
  "name": "Mini Coffee Grinder",
  "brand": "Demo Coffee",
  "category": "coffee-maker",
  "price_vnd": 950000,
  "is_active": true,
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

This might be a read projection sourced from separate product, brand, category, inventory, and variant tables. When a brand renames, a denormalized attribute can force updating many documents. When a price changes, the search index may briefly lag behind the transactional database. Always define the **system of record**, where new schemas originate, and how indices are rebuilt.

If Elasticsearch is solely a search read model, maintain reliable source data and change events to reconstruct documents. If Elasticsearch serves as the primary store, design backup, restore, concurrency, and versioning far beyond basic search needs.

### 2.2. Switching Object Arrays to `nested` Changes Semantics

Suppose a document contains:

~~~json
{
  "product_id": "P-102",
  "variants": [
    { "color": "red", "size": "S" },
    { "color": "blue", "size": "L" }
  ]
}
~~~

With `variants` mapped as a regular `object` array, multi-field queries can match **across two elements**: `color=red` from the first and `size=L` from the second. If the business requires both conditions on **the same variant**, evaluate `nested`:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" }
        }
      }
    }
  }
}
~~~

Query:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "L" } }
          ]
        }
      }
    }
  }
}
~~~

The sample document has no "red, L" variant, so the nested query does not match. Converting `object` to `nested` requires **a new mapping and reindex**, plus Query DSL changes. Because `nested` adds storage/query overhead and object limits, another option is indexing one search document per variant; pick based on real read patterns.

## 3. Classifying Mapping Changes

### 3.1. Additive Changes Often Work on Existing Indices

Suppose the initial mapping has `product_id`, `name`, and `price_vnd`, and you want to add a `keyword` field `brand_id`:

~~~http
PUT /products_v1/_mapping
{
  "properties": {
    "brand_id": { "type": "keyword" }
  }
}
~~~

From that point onward, new or updated documents can include `brand_id`. However, updating the mapping **does not automatically backfill data** for existing documents. If older records lacked `brand_id`, you must still backfill them. If `_source` already holds the values unindexed under the new field, re-indexing documents creates the index structures; `_update_by_query` is one option when the mapping allows it and no base field type changes are needed.

Likewise, adding a `name.raw` multi-field onto an existing `name` field may be permitted in place, yet existing documents must be re-indexed before that `keyword` subfield is populated for sorting or aggregations.

### 3.2. Breaking Changes Usually Require a New Index

Examples:

- Changing `category` from `text` to `keyword`.
- Changing string `price_text` to an integer with fixed units.
- Changing an **index-time** analyzer for Vietnamese diacritics or synonyms.
- Changing `variants` from `object` to `nested`.
- Changing the routing key from document ID to tenant, or altering primary shard layout.
- Shifting granularity from "one document per product" to "one document per variant."
- Adding vector/chunk indices backed by a new embedding and retrieval pipeline.

Most of these changes **cannot be applied by mutating an already-indexed field's type in place**. Even for settings that can change, old documents are not automatically re-analyzed or re-indexed; verify exact behavior for your Elasticsearch version.

| Change | Initial Approach | What to Verify |
|---|---|---|
| Add `brand_id` field | Put Mapping + backfill as needed | Old documents missing field, API responses |
| Add `name.raw` | Add multi-field + re-index existing docs | Sort/aggregations see only updated docs until complete |
| `category: text` → `keyword` | Create v2 + reindex | `term` queries, facets, old vs. new mappings |
| Change index-time analyzer | Create v2 + reindex | Tokens, relevance, indexing cost |
| `object` → `nested` | Design v2 + reindex | Nested queries, grouping, nested limits |
| Change routing / shard layout | New index with new rules | Consistent routing on GET/update/delete/search |
| Source business-field change | Transform schema + transition data | Legacy clients, null/missing/default handling, versions |

**Never use dynamic mapping as a migration tool:** inferring types from the first arriving document leads to mapping conflicts and field explosion. For critical data, declare explicit mappings or controlled dynamic templates and test on real payloads.

### 3.3. Temporary Compatibility Mechanisms

When backends and clients cannot upgrade simultaneously:

- **API versioning or feature flags:** query builders target v1 or v2 fields and response shapes cleanly.
- **Dual-reading old and new field names:** during transition, with explicitly defined precedence semantics.
- **Field aliases in mappings:** map alternate query field names onto existing fields, subject to limitations and without creating data or renaming on writes.
- **Runtime fields:** compute fields at query time for temporary compatibility, accepting performance overhead and limitations.
- **Controlled dual-schema fields:** keep only while genuinely required, with a firm sunset date.

Do not let compatibility layers accumulate endless exceptions. The goal is a clean new schema and a scheduled retirement of legacy paths once verified.

## 4. Evolution Architecture: Authoritative Source, Versioned Indices, and Aliases

### 4.1. Decoupling Logical Names from Physical Indices

Instead of having clients hardcode `products_v1` everywhere, create two logical aliases:

~~~text
products_read   -> products_v1
products_write  -> products_v1
~~~

Once v2 is ready, switch them to:

~~~text
products_read   -> products_v2
products_write  -> products_v2
~~~

Separate read and write aliases clarify read sources and write targets. When a **write alias** spans multiple indices, designate one write target using `is_write_index`. Having a read alias point to two versions simultaneously risks duplicate hits and field-type conflicts; do so only intentionally and after verification.

**Aliases only swap target names; they do not move data.** Pointing an alias at an empty v2 returns empty results even though `POST /_aliases` succeeds. An alias update request swaps metadata atomically, yet creates no transaction across data streams, workers, and in-flight requests.

### 4.2. Data Flow When Running Two Versions Side by Side

~~~mermaid
flowchart LR
    SRC[("Authoritative Source<br/>PostgreSQL, event log...")] -->|"Backfill"| V2[("products_v2")]
    SRC -->|"Outbox/CDC"| W2["Transform consumer v2"]
    W2 --> V2
    SRC -->|"Current pipeline"| W1["Transform consumer v1"]
    W1 --> V1[("products_v1")]
    API["Search API"] --> A["Alias products_read"]
    A -->|"Before cutover"| V1
    A -.->|"After cutover"| V2
    TEST["Reconciliation + golden queries"] --> V1
    TEST --> V2
~~~

In this architecture, the database or event log is the authoritative source, while Elasticsearch is a rebuildable **search read model**. You can use outbox, CDC, or another reliable change mechanism. Every committed source change must reach v2 with recovery when workers fail.

If Elasticsearch itself is the system of record, you cannot assume another source exists to reindex from; design snapshots, restores, change logs, and recovery independently.

### 4.3. Why Running `_reindex` Once Is Not Enough

Consider this timeline:

~~~text
10:00  Start copying v1 -> v2
10:01  Source writes new price for P-101; pipeline updates v1
10:02  Stale backfill batch from v1 writes pre-update P-101 price into v2
10:03  products_read switches to v2
~~~

Without a **catch-up** phase, users see stale prices. Worse, if a newer event already reached v2 and an older backfill batch arrives later, the document **regresses to an older version**.

Essential safeguards:

1. **Stable document IDs** tied to business keys to avoid duplicates on retries.
2. **Monotonically increasing source versions** so stale writes are rejected by explicit version checks.
3. **Delete/tombstone handling** so an old UPSERT never resurrects a deleted document.
4. **Checkpoints/watermarks** marking where backfill ended and ensuring all subsequent events are consumed.
5. **Idempotency and retries** because messages/events may arrive multiple times or out of order.
6. **Reconciliation** comparing counts, IDs, critical fields, and versions—never trusting HTTP 200 alone.

`_seq_no` and `_primary_term` provide optimistic concurrency within a single Elasticsearch index; they do not act as stable cross-index business versions. If using external versioning or version-checking scripts, test UPSERT, retry, and DELETE paths thoroughly.

### 4.4. Must Routing and Shard Rules Migrate Alongside the Schema?

Yes. If v1 routes by `_id` while v2 uses custom routing by `tenant_id`, documents must be indexed onto shards following v2's rule. You cannot merely attach `search_routing` to an alias and expect existing documents to relocate shards.

Update all of:

- Write/backfill pipelines to supply proper routing.
- ID-based GET, update, and delete calls to pass matching routing.
- Alias searches with/without routing per query needs.
- Tenant permissions and reliable tenant field enforcement.

Routing picks shards, **not document access permissions**; multiple tenants can share shards via hashing. Changing shard layouts or routing requires benchmarking fan-out, hot shards, load balance, and recovery speed.

## 5. Protecting Search Contracts

### 5.1. Different Mappings Mean Query DSL May Need to Change

Suppose v1 has `category: text`, where the analyzer splits `"coffee-maker"` into tokens `coffee` and `maker`. In v2, `category: keyword` stores the exact value `"coffee-maker"`.

**v1 query** might have used:

~~~json
{
  "query": {
    "match": {
      "category": "coffee-maker"
    }
  }
}
~~~

**v2 query** for exact category filtering:

~~~json
{
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

If an API client hardcoded `category.keyword` on v1 while v2 uses `category` as `keyword` directly, swapping the alias does not fix the field name. Aggregations or sorts can error out, drop buckets, or return wrong results.

Therefore, keeping schema and search API contracts aligned must be part of the release. Centralize query builders in a backend/Java service and toggle v2 queries via configuration or feature flags so behavior can roll back cleanly if needed.

### 5.2. Searching Across Both v1 and v2 Can Break Queries

When a read alias points to two indices simultaneously:

- A product present in both v1 and v2 produces **two hits**, because identical `_id`s in two indices are still two separate documents.
- `category` having conflicting types (`text` vs. `keyword`) causes errors or inconsistent sort/aggregation semantics.
- `name.raw` existing only in v2 omits v1 documents from expected sorts/facets.
- Relevance scoring varies with per-index/shard term statistics and analyzers.
- Alias filters or tenant permissions must be configured identically across all index associations.

Inspect type compatibility via the Field Capabilities API:

~~~http
GET /products_v1,products_v2/_field_caps?fields=category,name.raw
~~~

This reveals field types across indices, though it does not prove full query compatibility. For **schema migrations covering the same product catalog**, it is usually safer for the read alias to point to **a single fully populated version** at a time unless explicit deduplication and unified schemas are in place.

### 5.3. Evaluate Analyzers and Relevance as Product Changes

Changing Vietnamese analyzers, normalization, synonyms, n-grams, or adding vector search alters result ordering, hit counts, and resource usage. Maintain a representative evaluation suite:

| Query Group | What to Verify |
|---|---|
| With and without diacritics | `cà phê` / `ca phe` |
| Multi-word titles | `máy xay cà phê`, phrase/proximity |
| Identifiers | SKU/ID must match exactly |
| Brands and synonyms | Avoid unintended false positives |
| Filters with full-text | Category, price, active status, tenant |
| Facets/sorting | Buckets and ordering match business rules |
| Relevance | Precision@k, NDCG/MRR on labeled queries where available |
| Latency | p50/p95/p99 under representative data and traffic |

Returning more hits from a new query does not automatically mean better quality. Migrations must protect **search quality**, not merely HTTP 200 availability.

## 6. REST Lab: Evolving from v1 to v2

This lab builds a new index with sample data, pauses writes during reindex, and cuts over to illustrate the core mechanics. For continuous live writes in production, see sections 7–8.

Commands use **Kibana Dev Tools Console** syntax and require index/alias management, write, and search permissions. Run only in a lab environment using unused index and alias names.

### 6.1. Create Index v1

In v1, both `name` and `category` are `text`, and `name` lacks a subfield for sorting. Set `dynamic: strict` so stray fields fail loudly:

~~~http
PUT /products_v1
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "text" },
      "price_vnd": { "type": "long" },
      "is_active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

### 6.2. Create Read/Write Aliases Before Ingesting

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products_v1",
        "alias": "products_read",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "products_v1",
        "alias": "products_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

`is_write_index` is set explicitly. When an alias points to a single index, Elasticsearch applies defaults, yet explicit read/write designation improves maintainability. This flag **does not replace security permissions**.

### 6.3. Index Three Documents via the Write Alias

~~~http
PUT /products_write/_doc/P-101?refresh=wait_for
{
  "product_id": "P-101",
  "name": "Máy xay cà phê mini",
  "category": "coffee-maker",
  "price_vnd": 950000,
  "is_active": true,
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

~~~http
PUT /products_write/_doc/P-102?refresh=wait_for
{
  "product_id": "P-102",
  "name": "Cà phê rang mộc",
  "category": "coffee-beans",
  "price_vnd": 180000,
  "is_active": true,
  "updated_at": "2026-11-29T08:10:00Z"
}
~~~

~~~http
PUT /products_write/_doc/P-103?refresh=wait_for
{
  "product_id": "P-103",
  "name": "Máy pha cà phê tự động",
  "category": "coffee-maker",
  "price_vnd": 2450000,
  "is_active": false,
  "updated_at": "2026-11-29T08:20:00Z"
}
~~~

`refresh=wait_for` makes documents searchable right after each request for the lab. Production pipelines must balance throughput, batching, and refresh intervals.

### 6.4. Record the v1 Baseline

~~~http
GET /products_read/_search
{
  "_source": ["product_id", "name", "category", "price_vnd"],
  "query": {
    "match": {
      "name": "cà phê"
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
~~~

~~~http
GET /products_v1/_count
~~~

With the lab data above, count is `3`. Record hit IDs, returned fields, filter queries, and ordering as your baseline. Do not attempt to sort/facet on v1's `text` `category` field as if it were a `keyword` with `doc_values`.

### 6.5. Create Index v2 with Improved Search Mappings

Goals for v2:

- Change `category` to `keyword` for exact filtering and aggregations.
- Keep `name` as `text` with an illustrative analyzer applying lowercasing and accent folding.
- Add `name.raw` as `keyword` for exact matches/sorting within `ignore_above`.
- Keep `product_id`, `price_vnd`, `is_active`, and `updated_at` so the lab focuses on mapping evolution.

~~~http
PUT /products_v2
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "is_active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

`standard + lowercase + asciifolding` is an **illustrative baseline** for accented/unaccented matching; it **does not replace a dedicated Vietnamese tokenizer**, nor guarantee all compound words or synonyms behave ideally. Always test analyzers on real queries before production use.

### 6.6. Reindex While Writes Are Paused in the Lab

~~~http
POST /_reindex?refresh=true
{
  "source": { "index": "products_v1" },
  "dest": { "index": "products_v2" }
}
~~~

`_reindex` reads documents from the source and indexes them into the destination using the new mappings and analyzers. It **does not copy mappings/settings/aliases** automatically; we created v2 beforehand.

Inspect `total`, `created`, `updated`, `version_conflicts`, and `failures` in the response. Never suppress conflicts with `conflicts=proceed` without tracking and resolving them. For large datasets, use batching/slices and monitor task progress and resource pressure.

~~~http
GET /products_v2/_count
~~~

Expected count is `3`. However, **matching counts alone are weak proof of correctness**: compare IDs, fields, versions, deletions, and critical queries.

### 6.7. Verify Query Semantics on v2

**Exact category filter:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name", "category"],
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

Expect `P-101` and `P-103`. Running `term` for `"coffee-maker"` on v1—where `category` was `text` with the standard analyzer—fails to match as expected because `"coffee-maker"` gets tokenized into `coffee` and `maker`. This difference stems from mappings/analyzers, not lost source data.

**Category aggregation:**

~~~http
GET /products_v2/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
~~~

Expect bucket `coffee-maker` with 2 docs and `coffee-beans` with 1. On large distributed datasets, account for `terms` aggregation limits and shard-level accuracy; this small dataset illustrates mapping behavior.

**Exact name sorting:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "name.raw": "asc" }
  ]
}
~~~

`name.raw` sorts in keyword byte order, **not necessarily** according to Vietnamese locale collation rules. If locale-aware sorting is required, evaluate an appropriate sort key or normalizer.

**Unaccented search:**

~~~http
GET /products_v2/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match": {
      "name": "ca phe"
    }
  }
}
~~~

Verify the matching "cà phê" products, test longer/shorter queries, and inspect tokens with `_analyze`. Never assume higher hit counts automatically mean better quality: false positives can creep in.

**Check field capabilities across v1/v2:**

~~~http
GET /products_v1,products_v2/_field_caps?fields=category,name.raw
~~~

In v1 `category` is `text`, in v2 it is `keyword`; `name.raw` exists only in v2. This check demonstrates why v1 and v2 must not casually share an alias under combined aggregations/sorts.

### 6.8. Swap Both Read and Write Aliases in One Request

**Lab preconditions:** all writes paused before reindex, v2 contains complete data, and no worker is still writing to v1. Under those preconditions, swap both aliases:

~~~http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "products_v1", "alias": "products_read" } },
    {
      "add": {
        "index": "products_v2",
        "alias": "products_read",
        "is_write_index": false
      }
    },
    { "remove": { "index": "products_v1", "alias": "products_write" } },
    {
      "add": {
        "index": "products_v2",
        "alias": "products_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Elasticsearch applies alias metadata changes in this request atomically once accepted. Even so, **no global transaction** guarantees in-flight jobs, queues, or requests have switched to the new schema.

Verify:

~~~http
GET /_alias/products_read
~~~

~~~http
GET /_alias/products_write
~~~

~~~http
GET /products_read/_search
{
  "query": {
    "term": {
      "category": "coffee-maker"
    }
  }
}
~~~

Expect `P-101` and `P-103`. Inspect `_aliases` response status, individual action errors if any, and actual alias targets before declaring migration complete.

### 6.9. Write New Data After Cutover

~~~http
PUT /products_write/_doc/P-104?refresh=wait_for
{
  "product_id": "P-104",
  "name": "Bình giữ nhiệt cà phê",
  "category": "accessory",
  "price_vnd": 230000,
  "is_active": true,
  "updated_at": "2026-11-29T09:00:00Z"
}
~~~

~~~http
GET /products_read/_search
{
  "query": {
    "term": {
      "product_id": "P-104"
    }
  }
}
~~~

Expect `P-104` from v2. Because v1 writes stopped in the lab, v1 does not receive `P-104`. **If you flip the alias back to v1 now, `P-104` disappears from search results** until synced or recovered.

### 6.10. When Is the Lab Complete?

When you have verified:

- In v1, `category` was full-text analyzed; in v2, it supports exact filters and facets.
- `name.raw` only works on v2 because v2 re-indexed the documents.
- Both aliases point to v2 after cutover while application-facing URLs stay unchanged.
- `P-104` is written and queried through the new alias targets.
- v1 remains intact in the lab as reference/rollback point, not yet deleted.

In production, add source catch-up, authorization, snapshots, and rollback steps before meeting these criteria.

## 7. Production: Migrating While Data Continuously Changes

### 7.1. Reference Backfill + CDC/Outbox Workflow

When an authoritative database backs the search index:

1. **Prepare v2 schema:** versioned mappings, analyzers, routing, index settings, templates, and transform pipelines.
2. **Establish a source checkpoint:** tie the initial snapshot cleanly to the continuous event stream so no gap exists.
3. **Backfill v2:** read source records in checkpointed batches using stable IDs; track per-record failures.
4. **Consume live changes:** outbox/CDC applies UPSERT/DELETE events under schema v2 with proper retries, idempotency, and ordering.
5. **Prevent version regression:** backfill and live consumers use source versions or re-read current state; handle deletes and delayed retries.
6. **Reconcile up to a watermark:** verify every committed change prior to the checkpoint landed in v2.
7. **Shadow search:** mirror a portion of queries to v2 alongside v1 without exposing v2 to users; check hits, relevance, facets, sorts, permissions, and latency.
8. **Switch reads and writes:** coordinate cutover and all workers per plan; if needed, use a brief write pause or fencing to eliminate stray in-flight writes.
9. **Monitor post-cutover:** track lag, query errors, indexing errors, zero-hit queries, authorization errors, resources, and rollback readiness.
10. **Retire v1 safely:** only after the rollback window, reconciliation, and retention policies allow.

`_reindex` reads from an existing Elasticsearch index, so if that index already lags behind the source database, a `_reindex` pass alone will not recover missing source state. Clarify which system holds the final truth.

### 7.2. Idempotency, Versioning, and Deletes

Consider this scenario:

~~~text
P-101:
  version 104 -> price_vnd=950000
  version 105 -> price_vnd=920000

Live consumer already wrote version 105 to v2.
Backfill batch carrying version 104 arrives later.
~~~

If the backfill overwrites unconditionally, v2 regresses the price back to 950000. Design pipelines to reject stale versions or re-fetch latest state from the source. Options include disciplined external versioning, scripts checking `source_version`, per-entity serialization/checkpoints, or re-reading the source. Explicitly test **DELETE** behavior so a deleted record is never resurrected by a stale UPSERT lacking a tombstone or version check.

Using a stable `_id` prevents duplicate documents for one entity, yet **does not enforce event ordering**. Likewise, `_seq_no` and `_primary_term` provide per-index optimistic concurrency—they do not automatically act as a shared business version across two index versions.

### 7.3. Direct Dual-Write Is Not an Atomic Transaction

If an application writes sequentially:

~~~text
Write products_v1 -> OK
Write products_v2 -> timeout
~~~

the two indices diverge even though the source commit succeeded. Swapping the write order does not fix the fundamental flaw. If using dual-write, implement bounded retries, idempotency, versioning, dead-letter queues, and reconciliation; a transactional outbox written in the source transaction or CDC usually delivers far more reliable recovery.

Never keep two write pipelines running indefinitely. The longer dual-writing lasts, the more storage, pipelines, replicas, CPU, monitoring, and misdirected-write risk you carry.

### 7.4. Cutover Requires Explicit Criteria

Before swapping aliases, confirm precisely:

- Up to **which checkpoint** has v2 indexed source data?
- Where will all changes after that checkpoint be routed?
- Who owns the write alias and when do legacy workers stop writing?
- When do in-flight requests resolve the alias name?
- Are all clients compatible with v2 fields and mappings?
- Should the read alias switch before or after the write path per plan?
- If rolling back after v2 received new writes, how will v1 catch up?

Under heavy load, you may need **fencing tokens**, consumer checkpoints, handshake protocols, or a brief write pause to establish a clean consistency boundary. Updating an alias only flips metadata.

## 8. Testing Searchability During Evolution

### 8.1. Data Verification

| Item | Examples to Verify |
|---|---|
| Document IDs | Active ID set and counts of missing/duplicate records |
| Core fields | IDs, prices, statuses, owners, timestamps, versions |
| Deletes | Deleted documents stay deleted after retries/backfill |
| Null/missing | New fields have clear semantics when absent |
| Mapping | Types, analyzers, `nested`, `doc_values`, `ignore_above` |
| Routing | GET/search/update/delete supply matching routing |
| Security | Restricted tenants and hidden items never leak |
| Event lag | Metric tracking time from source commit to search visibility |

**Equal counts are a very weak necessary condition.** v2 could miss one ID while holding an extra one elsewhere. For exact reconciliation, compare key sets or meaningful checksums, logging mismatches for repair and replay.

### 8.2. Golden Queries Suite

Build a quality suite reflecting real product goals:

~~~text
Q1: "ca phe"                  -> finds relevant accented products
Q2: "máy xay cà phê"          -> target product appears in top-k
Q3: category=coffee-maker     -> exact category filtering works
Q4: is_active=true            -> inactive products never returned
Q5: sort=price_vnd asc        -> proper numeric ordering
Q6: aggregation by category   -> buckets match valid records
Q7: tenant=other              -> zero cross-tenant leakage
Q8: variant=red+L             -> no cross-object matches if nested
~~~

Measure recall, precision@k, and NDCG@k/MRR on labeled queries, plus zero-result rates, search errors, facet counts, and latency. v2 does not have to preserve v1's exact ranking order when an analyzer change aims to improve relevance, but every significant shift should be explained and approved against product goals.

### 8.3. Shadow Search

Prior to cutover, the backend can mirror a sample of queries to v2 and compare against v1 without returning v2 results to users:

~~~mermaid
flowchart LR
    USER["User query"] --> API["Search API"]
    API --> V1["v1: returns results to user"]
    API -.-> V2["v2: shadow query"]
    V1 --> CMP["Compare hits, rank, facets, latency"]
    V2 --> CMP
    CMP --> R["Difference report"]
~~~

Cap shadow traffic load, scrub sensitive logs, adapt queries to v2's schema, and note that raw `_score` differences alone are not always bugs. Shadow search catches authorization gaps, mapping mismatches, missing documents, and latency regressions before full traffic switches over.

### 8.4. Post-Cutover SLOs and Alerts

Key metric groups:

- **Indexing lag / drift:** time and state divergence between source and index.
- **Search errors:** timeouts, shard failures, mapping conflicts, or malformed queries.
- **p95/p99 latency:** broken down by query type under representative load.
- **Zero-result rate:** sudden spikes often signal analyzer or field bugs.
- **Relevance:** offline evaluation and product signals via appropriate metrics.
- **Correctness:** tenant isolation, active flags, prices, and deletes reflected accurately.
- **Operations:** segment merges, CPU, heap, disk, shard recovery, and snapshot overhead.

Set thresholds from real service requirements rather than copying generic numbers across clusters.

## 9. Security, Backups, and Rollback

### 9.1. Multiple Data Copies Exist During Migration

While v1 and v2 coexist, data resides across indices, snapshots, event queues, error logs, and test datasets. Enforce access controls, retention, deletion, and sensitive-data hygiene everywhere.

Filtered aliases or `_source` filtering do not replace authorization. A filtered alias does not protect every ID-based Get API call; if a client credential can address the underlying index, it can bypass the alias filter. Both application checks and Elasticsearch roles must enforce tenant/ACL rules.

### 9.2. Snapshots Do Not Prove Source Synchronization

Snapshots preserve index state for disaster recovery; they **do not** prove v2 is caught up with the transactional database, nor convert old mappings into new schemas. For major migrations, take scheduled snapshots and rehearse restores while maintaining the ability to rebuild from the authoritative source.

If Elasticsearch is the primary store, explicitly design acceptable RPO/RTO, recovery, concurrency control, and versioning outside basic search scope.

### 9.3. Rollback After v2 Receives New Writes

Suppose cutover occurs at 10:00, v2 indexes `P-104` at 10:01, and v1 never receives that event. Switching `products_read` back to v1 at 10:05 makes `P-104` vanish.

Rollback planning must answer:

1. Up to what checkpoint can v1 be resynced from the **authoritative source**?
2. If new data exists only in v2, how can it be replayed or reverse-synced?
3. Are legacy query builders still compatible with current data and permissions?
4. Where are active writers pointing, and how are they paused or fenced?
5. When is it safe to delete v2 or v1 after rollback?

**Rollback is a data and operational plan**, not just flipping an alias backward. Lossy schema changes require bidirectional compatibility or explicit limits on reversibility.

## 10. Common Mistakes

**"Adding a mapping automatically gives old documents the new subfield."**  
False. Mappings govern how fields are indexed when documents are written; existing documents must be updated/re-indexed to populate new subfields.

**"Field types and analyzers on a live index can be changed arbitrarily."**  
Most indexing properties cannot change in place on existing fields or apply retroactively; creating a new index and reindexing is generally required and safer.

**"One successful `_reindex` means production is caught up."**  
False while v1 or the source continues receiving updates. You need checkpoints, stream catch-up, versioning, and reconciliation.

**"Identical document counts mean identical data."**  
No. IDs, field values, versions, routing, permissions, or relevance can still differ.

**"An alias swap guarantees cluster-wide zero-downtime migration."**  
It only swaps alias metadata atomically; it does not coordinate writers, event streams, in-flight requests, or mapping compatibility.

**"Putting both v1 and v2 behind the read alias is always safer."**  
It can duplicate hits, trigger field-type conflicts, skew aggregations, or distort rankings.

**"Writing sequentially to two indices is an atomic dual-write."**  
There is no atomic transaction across two independent writes; you need retries, idempotency, and reconciliation.

**"More hits from analyzer v2 means better search."**  
It may simply add false positives. Validate with labeled query sets, relevance metrics, and product evaluation.

**"Flipping the alias back to v1 completes rollback."**  
False if v2 already accepted new writes or the schema change is not trivially reversible.

**"Since we use aliases, we can delete v1 immediately."**  
Verify data parity, permissions, snapshots, rollback windows, and retention policies before deleting legacy indices.

## 11. Self-Check Exercises

### Exercise 1 — Classifying Migrations

For a live user-facing index, classify each change:

1. Add `brand_id` of type `keyword`.
2. Change `category` from `text` to `keyword`.
3. Add `name.raw` across 2 million already-indexed documents.
4. Change `variants` from `object` array to `nested`.
5. Change the Vietnamese text analyzer.
6. Switch routing from document ID to tenant ID.

**Hint:** (1) put mapping and backfill as needed; (2), (4), (5), (6) typically require a new index and reindex; (3) can add a multi-field in place, yet existing documents must be re-indexed to populate the subfield. For routing, audit all ID-based read and write paths.

### Exercise 2 — Why Are Facets Empty After Cutover?

v1 had `category: text` and old code aggregated on `category.keyword`. v2 switched to `category: keyword` with no `category.keyword` subfield. The query builder did not change.

**Answer:** The query's field name is no longer compatible. The backend must switch aggregations to `category` or maintain a verified compatibility field. Aliases preserve logical index names, not Query DSL field paths.

### Exercise 3 — Data Version Regression

The live consumer already wrote `P-101` version 105 to v2, and a backfill batch carrying version 104 arrives afterward. Choose a rule to prevent regression.

**Suggested answer:** never let older updates overwrite newer versions; use `source_version` validation, ordering rules, or re-read current authoritative state. Test both retries and deletes.

### Exercise 4 — Designing a Live Cutover

Outline each stage: create v2 → backfill → process CDC/outbox → catch up to checkpoint → shadow queries → swap write/read aliases → monitor → rollback → retire v1. At each stage, specify which index receives writes, data source, permission state, sync point, and handling of in-flight requests.

**Success criteria:** zero lost updates, no resurrected deletes, no tenant data leaks, and a working recovery path if v2 already received writes.

### Exercise 5 — Choosing Document Granularity

A product has multiple color/size variants; users filter "red, size L, in stock." Compare:

- One product document with `variants` as `nested`.
- One document per variant, grouping search hits by product.

**Hint:** `nested` keeps conditions bound within one document at the cost of nested/update overhead; variant-level documents make per-variant filtering trivial while complicating grouping and deduplication. Neither fits every product uniformly.

## 12. Pre-Completion Checklist

| Question | Passing Criterion |
|---|---|
| Is the authoritative source and v2 rebuildability confirmed? | Can recover data and reindex cleanly |
| Are v2 mappings, analyzers, and routing tested? | No critical conflicts |
| Did backfill complete up to a verified checkpoint? | Metrics and failed-item logs resolved |
| Are ongoing UPSERT/DELETE events caught up? | Lag, retries, idempotency, and versioning verified |
| Are document IDs and source versions stable? | No duplicates or uncontrolled version regressions |
| Is the query builder compatible with v2? | Regression suite and golden queries pass |
| Do relevance, facets, sorting/filtering, and Vietnamese search pass? | Measured on representative data |
| Are tenant/document permissions enforced? | No access path leaks restricted data |
| Do read/write aliases point to the right targets? | Verified via `_alias` and live read/write tests |
| Are in-flight writers coordinated? | Clear pause/fencing/checkpoint protocol |
| Is there a rollback plan after new writes hit v2? | Sync source and verification steps ready |
| Is v1 retired only after preconditions pass? | Snapshots, retention, and safety window verified |

## 13. Conclusion

Evolving documents in Elasticsearch combines changes across **data modeling**, **mappings/analyzers**, **ingestion pipelines**, and **search contracts**. Adding a field can be simple, whereas changing field types, `nested`, analyzers, or routing typically requires a new index and reindex. Without verifying both data and queries, a "successful" deployment can silently prevent users from finding what they need.

**Versioned indices + aliases** keep endpoints stable; **backfill + catch-up + versioning** prevent lost or regressed writes; **reconciliation + golden queries + shadow search** safeguard search quality; and **snapshots + writer-coordinated rollback** protect recoverability. Together, these form the foundation for evolving document models while preserving searchability.

## References

- [Elastic — Explicit mapping and updating mappings](https://www.elastic.co/docs/manage-data/data-store/mapping/explicit-mapping).
- [Elastic — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex).
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases).
- [Elastic — Update by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query).
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze).
- [Elastic — Field capabilities API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-field-caps).
