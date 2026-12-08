# Data Denormalization and Read-vs-Update Trade-offs

## 1. The Problem: A Relational Model Optimized for Updates Is Not Always Optimized for Search

In a relational database, information is usually **normalized** to reduce duplication and update each entity in a single place. For example, a `sellers` table stores seller names, and a `products` table stores products with a `seller_id` foreign key. To display a product list alongside seller names, the application runs a `JOIN`.

In **Elasticsearch**, each search hit is typically a self-contained **document** shaped around read needs. If almost every query needs the title, price, availability, seller name, and category, we can **denormalize**: place copies of related attributes directly inside the product document. This reduces the need to join data at search time, yet whenever a seller's name changes, very many product documents may have to be updated.

This lesson belongs to the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. This knowledge helps you design indices, mappings, analyzers, Query DSL, relevance scoring, and aggregations suited to read-heavy applications; it also relates to shard tuning, refresh behavior, error handling, security, backups, and Java or Spring Data Elasticsearch integration.

**Learning objectives:**

- Distinguish **normalization**, **denormalization**, **embedded objects**, **nested arrays**, **Elasticsearch joins**, and **application-layer hydration**.
- Roughly quantify the read savings against the update cost of duplicated data.
- Identify which fields should be duplicated into search documents and which should remain in the authoritative source.
- Design a product search read model with REST APIs for index creation, querying, and bulk updates.
- Build an event-synchronization strategy, control consistency, and measure performance under realistic workloads.

> This lesson focuses on **data modeling for search**. Elasticsearch is commonly used as a read index rebuildable from source systems; using Elasticsearch as a primary system of record requires dedicated design for durability, recovery, and transactional guarantees.

## 2. Two Data Schemas for the Same Business Domain

Suppose an e-commerce marketplace stores sellers, products, and categories.

### 2.1. Normalized Data in the Source System

~~~mermaid
erDiagram
    SELLERS ||--o{ PRODUCTS : owns
    CATEGORIES ||--o{ PRODUCTS : categorizes
    SELLERS {
      string seller_id PK
      string seller_name
      string city
      boolean verified
    }
    PRODUCTS {
      string product_id PK
      string seller_id FK
      string category_id FK
      string title
      long price_minor
      boolean available
    }
    CATEGORIES {
      string category_id PK
      string category_name
    }
~~~

Sample data:

~~~text
SELLERS
  s-17 | Anh Duong Store  | Hanoi   | true
  s-28 | Song Xanh Seller | Da Nang | false

PRODUCTS
  p-101 | s-17 | c-audio | Bluetooth Headphones | 1290000 | true
  p-102 | s-17 | c-audio | Mini Bluetooth Speaker |  890000 | true
  p-103 | s-28 | c-home  | Smart Desk Lamp        |  450000 | true
~~~

When renaming `s-17`, the source system updates a single `SELLERS` row. If the UI displays the store name next to every product, a relational query performs a `JOIN` or fetches the related seller records.

### 2.2. Denormalized Document for Search

~~~json
{
  "product_id": "p-101",
  "title": "Bluetooth Headphones",
  "price_minor": 1290000,
  "available": true,
  "category": {
    "id": "c-audio",
    "name": "Audio"
  },
  "seller": {
    "id": "s-17",
    "name": "Anh Duong Store",
    "city": "Hanoi",
    "verified": true
  }
}
~~~

Document `p-102` also carries a copy of `s-17`'s `seller.name`, `seller.city`, and `seller.verified`. When searching products, Elasticsearch can return **every field needed for the result card** in a single hit without calling the seller database for each product.

~~~mermaid
flowchart LR
    A["Source System: Sellers, Products, Categories"] --> B["Outbox / CDC / event sync"]
    B --> C["Projector builds product documents"]
    C --> D["Elasticsearch: products_search"]
    E["Search API"] --> D
    D --> F["Hits with title + price + seller + category"]
    F --> G["UI"]
~~~

**Key point:** a search document is designed around **read query patterns**, whereas the source model is designed around business constraints and accurate updates.

## 3. What Is Denormalization and How Does It Differ from Object Embedding?

**Denormalization** is intentionally duplicating or pre-aggregating data to serve queries. **Object embedding** is a JSON representation choice. Not every nested JSON object contains duplicated data, and not all denormalized data requires nested objects.

For example:

~~~json
{
  "product_id": "p-101",
  "title": "Bluetooth Headphones",
  "seller_name": "Anh Duong Store",
  "seller_city": "Hanoi"
}
~~~

This is **denormalization with flat fields**.

~~~json
{
  "product_id": "p-101",
  "title": "Bluetooth Headphones",
  "seller": {
    "id": "s-17",
    "name": "Anh Duong Store",
    "city": "Hanoi"
  }
}
~~~

This is **denormalization with an embedded object**. Both duplicate seller attributes across many product documents; the difference is primarily field layout and query paths.

A single object like `seller` can usually use the default `object` mapping. When a field holds an **array of multiple objects** and queries must ensure conditions match **the same element**, evaluate `nested` (section 7).

## 4. Where Reads Get Faster and Where Updates Get More Expensive

### 4.1. Read-Side Benefits

When a document holds all fields needed for display, the application can:

1. Search products by `title` with `match` and compute relevance scores.
2. Filter by `seller.id`, `seller.city`, and `available` using `term` or `bool.filter`.
3. Compute `terms` aggregations by `category.id` or `seller.id`.
4. Return product and seller info directly from `_source`.

This eliminates **N+1 queries** (issuing an extra lookup per hit) and reduces per-request assembly overhead. However, actual gains depend on how well the application layer already optimizes source lookups: with effective batch GETs or caching, the margin may be smaller than expected.

**Another benefit:** you can filter and rank by copied fields directly inside Elasticsearch. If you only hydrate seller data in the application **after** retrieving the top 20 hits, the app cannot accurately filter the entire index by seller attributes missing from the search index.

### 4.2. Write-Side Costs

If one seller has 50,000 products and `seller.name` is duplicated onto each document:

~~~text
One seller rename (1 source record)
         |
         +--> identify 50,000 affected product documents
         +--> update/reindex many Elasticsearch documents
         +--> triggers indexing, refresh, Lucene segments, and merges
         +--> sync completes only when every copy is updated
~~~

In Elasticsearch, the **Update API** is convenient at the REST layer, but Lucene does not edit a single field inside an immutable segment in place. For standard `_source` updates, Elasticsearch retrieves the document, modifies it, and **re-indexes a new document version** on the target shard. Thus, changing one small field still incurs document re-indexing cost.

**A rough load estimation formula:**

~~~text
Documents affected by a change event
    ≈ number of entities carrying a copy of that attribute

Document updates per day
    ≈ sum over events of (documents holding the changed data)

Logical duplicated data volume
    ≈ number of documents × size of embedded summary
~~~

This is only a **logical load estimate**, not an exact Lucene disk usage formula. Compression, inverted indices, doc values, `_source`, mappings, deleted docs, and merges make actual storage diverge from simple linear math.

**Hypothetical example:** a marketplace has 2,000 sellers averaging 50 products per seller, with 500 daily updates to embedded seller attributes. If each event affects 50 products on average, that yields **roughly 25,000 document updates/day** just to sync seller details. If one mega-seller owns 50,000 products and updates frequently, a single event can trigger a sharp write spike. These numbers are illustrative; measure actual product counts and change rates in your system.

### 4.3. Multi-Document Updates Are Not a Transaction

An `_update_by_query` job can modify thousands of documents, yet it carries no **ACID transaction across the entire document set**. While running, some documents reflect the new state while others still hold stale data. The task can hit version conflicts, timeouts, or partial failures.

If the business requires **immediate global consistency**—such as financial limits or sensitive access rights—do not rely on duplicated values in the search index as the final source of decision. Consult the authoritative source system or a dedicated consistency check.

## 5. Which Fields Should Be Duplicated?

There is no rule to "embed everything." Ask four questions:

1. **Does it frequently appear in results and filters?** If yes, duplication may pay off.
2. **Does it change frequently?** If yes, fan-out update costs rise.
3. **How many documents share the same value?** High fan-out can cause heavy write loads or hot shards.
4. **How much staleness is acceptable?** Display hints may tolerate seconds of lag; balances and business limits usually do not.

| Field | Read Frequency | Change Frequency | Typical Strategy |
|---|---|---|---|
| `product.title` | Very high | Low/medium | Store directly in the product document |
| `category.name` | High | Low | Can duplicate if needed for display/filtering/aggregations |
| `seller.name` | High | Low | Can duplicate; prepare a bulk update mechanism |
| `seller.verified` | Medium/high | Medium | Duplicate if freshness SLA and sync monitoring exist |
| `seller.balance` | Rare in search | Very high/sensitive | Do not duplicate into a public search index |
| `inventory.available` | Very high | High | Dedicated strategy: index per SLA, re-verify source at purchase |
| `price_minor` | Very high | Potentially high | Index for filtering/sorting; verify final price at source |
| `seller.internal_notes` | Not needed in search | Any | Exclude from product index `_source` |
| `product.embedding` | Used for vector search | Content-dependent | Generate only from relevant content; account for rebuild cost on source change |

**Critical decision data**—checkout prices, sellable inventory, credit limits, or permissions—must be validated against the authoritative system. The search index provides fast, reasonably fresh data for discovery and navigation, not automatic transactional guarantees.

## 6. Hands-On Lab: Building a Denormalized Product Read Model

Use a lab index to clearly observe read convenience alongside the update cost when a seller changes.

### 6.1. Preparation

Examples use **Bash + curl**. You need an HTTPS Elasticsearch endpoint, a properly scoped API key, and an environment supporting index creation, writes, search, and Update By Query. If using a managed service with API/setting restrictions, check what your tier supports.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_products_denorm_005"
~~~

These values are placeholders. Never use production credentials or log real API keys into logs or repositories.

### 6.2. Create an Index with an Explicit Mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword", "ignore_above": 256 }
          }
        },
        "description": { "type": "text" },
        "price_minor": { "type": "long" },
        "available": { "type": "boolean" },
        "category": {
          "properties": {
            "id":   { "type": "keyword" },
            "name": { "type": "keyword" }
          }
        },
        "seller": {
          "properties": {
            "id":       { "type": "keyword" },
            "name": {
              "type": "text",
              "fields": {
                "raw": { "type": "keyword", "ignore_above": 256 }
              }
            },
            "city":     { "type": "keyword" },
            "verified": { "type": "boolean" }
          }
        },
        "attributes": {
          "type": "nested",
          "properties": {
            "key":   { "type": "keyword" },
            "value": { "type": "keyword" }
          }
        },
        "source_version": { "type": "long" },
        "updated_at": { "type": "date" }
      }
    }
  }'
~~~

Key design choices:

- `title` and `description` are `text` for lexical/term search.
- `seller.id`, `seller.city`, and `category.id` are `keyword` for filtering and aggregations.
- `seller.name` has `text` for name search and `seller.name.raw` for exact match/grouping/sorting.
- `attributes` uses **`nested`** because an array of `key/value` pairs must match per pair. We verify this in section 7.
- `price_minor` stores integer minor currency units per system convention, avoiding floating-point issues with money.
- `source_version` aids sync observability from the source system, and **does not automatically enforce** stale-write rejection without extra logic.

### 6.3. Index Three Documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "title": "Noise-Cancelling Bluetooth Headphones",
    "description": "Wireless headphones with active noise cancellation",
    "price_minor": 1290000,
    "available": true,
    "category": { "id": "c-audio", "name": "Audio" },
    "seller": {
      "id": "s-17",
      "name": "Anh Duong Store",
      "city": "Hanoi",
      "verified": true
    },
    "attributes": [
      { "key": "color", "value": "black" },
      { "key": "size", "value": "M" }
    ],
    "source_version": 10,
    "updated_at": "2026-11-29T08:00:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "title": "Mini Bluetooth Speaker",
    "description": "Compact speaker supporting Bluetooth",
    "price_minor": 890000,
    "available": true,
    "category": { "id": "c-audio", "name": "Audio" },
    "seller": {
      "id": "s-17",
      "name": "Anh Duong Store",
      "city": "Hanoi",
      "verified": true
    },
    "attributes": [
      { "key": "color", "value": "blue" },
      { "key": "size", "value": "S" }
    ],
    "source_version": 11,
    "updated_at": "2026-11-29T08:05:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "title": "Smart Desk Lamp",
    "description": "Reading lamp with adjustable brightness levels",
    "price_minor": 450000,
    "available": true,
    "category": { "id": "c-home", "name": "Home" },
    "seller": {
      "id": "s-28",
      "name": "Song Xanh Seller",
      "city": "Da Nang",
      "verified": false
    },
    "attributes": [
      { "key": "color", "value": "white" },
      { "key": "size", "value": "M" }
    ],
    "source_version": 7,
    "updated_at": "2026-11-29T09:00:00Z"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Using `refresh=false` avoids forcing a refresh on every PUT. After an explicit refresh, if all three writes succeeded, `_count` should equal 3. Near real-time behavior means a newly written document may not appear in search until refreshed.

### 6.4. Search: Fetch Complete Product Card Data in One Query

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "Bluetooth" } }
        ],
        "filter": [
          { "term": { "seller.id": "s-17" } },
          { "term": { "available": true } }
        ]
      }
    },
    "_source": [
      "product_id", "title", "price_minor",
      "category.name", "seller.name", "seller.city"
    ],
    "size": 10,
    "aggs": {
      "by_category": {
        "terms": { "field": "category.id", "size": 10 }
      }
    }
  }'
~~~

Expect **two products: `p-101` and `p-102`**. Each hit provides the title, price, category, and seller name needed by the UI. `match` uses analyzers and relevance scoring, while `term` on `seller.id` and `available` acts as an exact filter. The aggregation counts products per category across the matched set.

With the default analyzer, Vietnamese matching quality may not be optimal. When an application requires real Vietnamese search, tune analyzers and evaluate relevance on sample data; denormalized design does not substitute for analyzer design.

### 6.5. Comparing One Product Price Update vs. Renaming a Seller

**Updating one product's price**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update/p-101?refresh=wait_for" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "doc": {
      "price_minor": 1190000,
      "updated_at": "2026-11-29T10:00:00Z"
    }
  }'
~~~

On the surface this edits only `p-101`'s `price_minor`, though the Update API still incurs Lucene document re-indexing cost. It does not touch `p-102`.

**Renaming seller `s-17`** is a different story: both `p-101` and `p-102` hold copies of the old name. We can illustrate with Update By Query:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update_by_query?wait_for_completion=true&conflicts=proceed&refresh=true&requests_per_second=50" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": { "seller.id": "s-17" }
    },
    "script": {
      "lang": "painless",
      "source": "ctx._source.seller.name = params.new_name",
      "params": {
        "new_name": "Anh Duong Store Plus"
      }
    }
  }'
~~~

Without concurrent writes in the lab, **expected `updated` is 2**. `refresh=true` on Update By Query refreshes affected shards upon successful completion. `requests_per_second` throttles subrequest execution rate and **should not be interpreted simply as 50 documents/second**.

**Read the full response**: inspect `updated`, `version_conflicts`, `failures`, `timed_out`, and task status fields. `conflicts=proceed` continues past conflicts rather than **resolving conflicting documents automatically**. In production, build retry/reconciliation workflows, progress monitoring, batching, and rate limits; do not copy a lab command verbatim onto a large live index.

### 6.6. Verify Duplicated Seller Copies Are Synced

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": { "seller.id": "s-17" }
    },
    "_source": ["product_id", "seller.id", "seller.name"],
    "size": 10
  }'
~~~

If Update By Query finished with zero errors, both `p-101` and `p-102` have `seller.name="Anh Duong Store Plus"`. If an old name remains, check for failures/version conflicts, documents written after the task's search snapshot, or event races.

**Observation:** two documents were updated even though the business event was "rename one seller." As a seller's product count grows to tens of thousands, total updated documents and sync duration scale accordingly.

### 6.7. Clean Up Lab Data

Run only after confirming `INDEX` is strictly your lab index and contains no data you need to keep:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` deletes **the entire index and all documents inside it**. Never run it against shared or production indices.

## 7. Object Arrays vs. Nested: Both Embedded, Different Semantics

Choosing between `object` and `nested` is especially important when a field is an **array of objects**.

### 7.1. The Trap of Losing Correlation Between Attributes

Document:

~~~json
{
  "attributes": [
    { "key": "color", "value": "black" },
    { "key": "size",  "value": "M" }
  ]
}
~~~

If `attributes` is a regular `object`, Elasticsearch **flattens** the object array into per-field value lists when indexing:

~~~text
attributes.key   -> ["color", "size"]
attributes.value -> ["black", "M"]
~~~

A query requiring `attributes.key=color` **and** `attributes.value=M` would falsely match this document even though **no single element** holds `color=M`. That is **cross-object matching**.

### 7.2. `nested` Preserves Each Object's Boundaries

In our lab mapping, `attributes` is declared `nested`. Accurate query:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "nested": {
        "path": "attributes",
        "query": {
          "bool": {
            "filter": [
              { "term": { "attributes.key": "color" } },
              { "term": { "attributes.value": "black" } }
            ]
          }
        }
      }
    }
  }'
~~~

Expected match: `p-101`, because it contains `{"key":"color","value":"black"}`.

Try replacing `"black"` with `"M"` in the same nested query: **it will not match `p-101`** just because `size=M` appears in another element. In the lab, no product has `color=M`, so that query returns 0 hits.

**Trade-off:** nested objects are represented by Lucene as hidden documents linked to the root document. Large nested object counts increase index size, query cost, and update cost. When modifying a nested object inside the parent's `_source`, Elasticsearch typically **re-indexes the root document and its related nested objects**—there is no API to update one nested object independently as a standalone entity.

### 7.3. When to Use `object`, `nested`, or Separate Documents?

| Requirement | Recommendation | Trade-off |
|---|---|---|
| One seller object per product | `object` | Simple; seller changes require updating many products |
| Attribute pair array needing same-element binding | `nested` | Avoids false positives; increases Lucene doc count and update cost |
| Simple tag list | `keyword` array | No `nested` needed |
| Each child updates independently and very frequently | Separate documents or another model | Extra reads / application joins / coordination |
| Specialized parent-child queries needed | `join` in same index if truly justified | Query overhead, routing rules, and model constraints |

**`nested` does not equal denormalization.** It solves preserving element correlation in an object array, and can be used inside a denormalized read model.

## 8. Alternatives to Full Denormalization

A system can combine multiple models tailored to different requirements.

### 8.1. Reference Documents + Application-Layer Hydration

The product index stores only:

~~~json
{
  "product_id": "p-101",
  "title": "Bluetooth Headphones",
  "seller_id": "s-17"
}
~~~

The Search API returns 20 products; the application extracts the **distinct seller IDs** from those 20 hits, executes a single batch lookup against a service/cache/seller index, and hydrates the response.

Pros: renaming a seller updates only the seller entity, eliminating fan-out writes. Cons: adds an application round-trip and assembly logic; requires caching, batching, timeouts, fallbacks, and handling missing seller data. If you need to **filter the entire search index by seller name** before pagination, hydrating after taking the top 20 hits **will not return the right result set**.

A practical hybrid is duplicating a few seller fields needed for filtering/search in the product index while batch-fetching display-only fields from the seller service.

### 8.2. Parent-Child `join` in the Same Elasticsearch Index

Elasticsearch provides a **`join` field type** enabling parent-child models within **the same index**. For example, seller as parent and product as child; children must route to **the same shard as their parent**, typically via `routing=parent_id`. Queries use `has_parent` or `has_child`.

Conceptual schema:

~~~json
{
  "mappings": {
    "properties": {
      "seller_product": {
        "type": "join",
        "relations": {
          "seller": "product"
        }
      }
    }
  }
}
~~~

When creating a child product, specify the parent relationship and matching routing, e.g., `{"name":"product","parent":"s-17"}`. Parent-child **is not an arbitrary SQL JOIN across two indices**. It adds overhead for queries, memory, and global ordinals, plus routing/shard constraints and relationship limits. Elastic advises against multi-level joins or overusing `join` when direct document modeling works.

**When to consider:** child count per parent is very large, parent updates are frequent, and avoiding fan-out writes outweighs query cost. Always benchmark first.

### 8.3. Separate Search Indices or Use-Case-Specific Read Models

One index does not have to serve every screen:

- `products_search`: title, price, a few filterable seller fields, focused on product search.
- `sellers_search`: seller profiles, catalogs, and aggregated seller metrics.
- `orders_search`: order history read model, optimized for customer and time filtering.

Each index is tailored to its query patterns and SLAs. In exchange, sync pipelines, schema rollouts, freshness monitoring, and operational complexity grow. Avoid creating excessive tiny indices/shards just to mimic relational tables: every shard carries fixed resource overhead.

### 8.4. Decision Matrix

| Model | Read Advantage | Write Advantage | Notable Constraints |
|---|---|---|---|
| Denormalize seller into product | Single search returns full card and filters by seller fields | Fan-out updates when seller changes | Duplicated data, eventual consistency, many reindexed docs |
| Store `seller_id` only, hydrate in app | Simple search read; adds batch lookup for seller info | Seller updates in one place | Hard to filter/sort whole dataset by unindexed seller fields |
| `nested` inside product | Accurate per-element queries on object arrays | No independent per-item updates | More Lucene docs and higher root index/update cost |
| Parent-child `join` | Relational queries within one index | Parent updates without reindexing every child | Query/memory overhead, mandatory routing and same-shard |
| Multiple read models/indices per use case | Specialized queries/SLOs | Updates only affected views | More complex pipelines and operations |

## 9. Syncing Source Data to Elasticsearch

Denormalization is only trustworthy with a reliable synchronization path from the authoritative system.

### 9.1. Recommended Event Flow

~~~mermaid
sequenceDiagram
    participant DB as Source Database
    participant O as Outbox / CDC
    participant P as Projector / Indexer
    participant ES as Elasticsearch
    participant Q as Search API

    DB->>DB: Commit product/seller change
    DB->>O: Emit event in transaction or via CDC
    O->>P: Deliver event (may redeliver)
    P->>P: Read source state and build search document
    P->>ES: Index / Update using stable _id
    ES-->>P: Ack or error
    P->>P: Record checkpoint after success
    Q->>ES: Search
    ES-->>Q: Documents from current searchable snapshot
~~~

Common mechanisms:

- **Transactional outbox**: write business changes and an outbox event in the same database transaction; a worker publishes events after commit.
- **CDC (Change Data Capture)**: tail committed changes from the database transaction log and emit events.
- **Periodic polling**: scan by `updated_at` or change version; easy to build, but requires handling lag and race conditions.
- **Periodic rebuild/reindex**: reconstruct the index for major schema changes or drift; requires alias cutover and reconciliation.

If the source database commits successfully while Elasticsearch temporarily fails, search data becomes stale. Designs need **retries**, dead-letter queues (where appropriate), lag monitoring, and reconciliation jobs so changes are never silently lost.

### 9.2. Duplicate, Out-of-Order Events, and Concurrent Updates

An event may be delivered twice; `seller_name_changed(v12)` may arrive after `seller_name_changed(v13)`. Without safeguards, the index document can regress to an older version.

Safeguards:

1. Use **stable document IDs** like `p-101`; re-indexing the same ID avoids creating duplicates on redelivery.
2. Give each entity a **monotonically increasing version** or source sequence; ensure the projector never applies an older event over newer state.
3. If using the Index API with external versioning, understand cluster/API version semantics; do not confuse them with `source_version` stored merely as a field in `_source`.
4. For multi-product updates triggered by a seller change, consider **re-projecting each product from current source state** rather than blindly applying an old event payload to all documents.
5. Checkpoint only after successful processing per your delivery policy; apply bounded retries, backoff, and stuck-consumer alerts.
6. Run periodic **reconciliation**: compare counts, key field hashes/samples, and freshness against the source.

**`retry_on_conflict` handles only a narrow class of update conflicts**—it does not resolve business-level out-of-order events. **`conflicts=proceed` does not mean every document was updated**.

### 9.3. Refresh and Visibility Latency

Even after Elasticsearch acknowledges a write, `_search` may not see the change until refresh occurs. Therefore **visibility latency** includes at least:

~~~text
DB commit
   → event emission / capture
   → queue + projector
   → Elasticsearch index/update
   → refresh
   → visible to search
~~~

Do not force `refresh=true` on every production event just to lower read lag. Measure and choose `refresh_interval`, `refresh=wait_for`, or read strategies suited to your SLO. Bulk seller updates combined with per-document forced refreshes cause unnecessary write and segment-merge overhead.

### 9.4. When a Seller Is Disabled or Deleted

If a seller is suspended or deleted, product documents may still carry old `seller.verified` and `seller.name` values until synced. If those fields govern **visibility or selling eligibility**, the application must support fast product hiding/updates, API-layer checks, or authoritative source re-verification. Never treat a lagging read model as the final authorization gate.

## 10. Measuring Trade-offs with Representative Workloads

Compare at least **two models** on equivalent datasets and queries:

- **A — Denormalized:** products embed seller summaries; one search returns complete data.
- **B — Reference + batch hydration:** products hold only seller IDs; search then batch-fetch sellers from a DB, cache, or separate index.

Hypotheses to measure:

| Metric | Denormalized | Application-Layer Hydration |
|---|---|---|
| Search API p50/p95/p99 | Potentially fewer round-trips | Adds lookup and cache dependencies |
| Total backend calls | Usually lower per product card | Extra batch lookup; avoids N+1 |
| Whole-index filtering by seller city/name | Easy if fields are indexed | Needs duplicated fields, alternate queries, or accepts limits |
| Indexing throughput | Affected by document size and mapping | Smaller product documents |
| Document updates on seller change | Scales with affected product count | Usually updates seller in one place |
| Index storage size | Larger due to copied seller summaries | Potentially smaller product index |
| Seller sync lag | Can depend on fan-out task duration | Depends on lookup/source sync |
| Application complexity | Simpler read path, complex write/projector | More complex read path |
| Concurrent updates | Multiple copies can briefly diverge in version | Needs cache invalidation and consistency rules |
| Queries/aggregations by seller fields | Handled directly by Elasticsearch | Cannot run accurately after top-N pagination |

### 10.1. A Repeatable Benchmark

1. Generate 100,000 products, 2,000 sellers, and realistic product-per-seller ratios; include a few large sellers to test skew.
2. Run searches on `title`, filters on `seller.city`, category, and price, plus aggregations; measure **p95 latency**, throughput, cache hit rate, CPU, heap, disk, and service call counts.
3. Modify 100 sellers; measure documents reindexed, time until every hit reflects the rename, conflicts, retries, queue lag, and segment/merge growth.
4. Simulate slow or transiently failing Elasticsearch while the DB continues writing; inspect backlog, app behavior, and recovery.
5. Re-run with a skewed seller owning 20–40% of products, since real distributions are rarely uniform.
6. Compare total cost: Elasticsearch resources, storage, network, cache/DB load, operational effort, and stale-data risk.

Do not treat synthetic numbers as production guarantees. Good benchmarks replicate your actual **query shapes, document sizes, update rates, large-tenant skew, and freshness targets**.

### 10.2. A Qualitative Evaluation Model

If `R` is reads/sec, `W` is shared-attribute update events/sec, and `F` is the average number of documents affected per event:

~~~text
Denormalized:
  Read path: 1 search (with indexed fields)
  Update work from shared fields: roughly W × F document updates/sec

Reference + hydration:
  Read path: 1 search + batch seller lookup
  Update work from seller fields: roughly W seller updates/sec
~~~

This is not a latency prediction formula; individual document updates vary widely by size, analyzers, nested fields, vectors, shards, refresh, and cache state. It highlights **the fan-out factor `F`** as a decisive variable in denormalization choices.

## 11. Connections to Shards, Nested, Vectors, and Relevance

### 11.1. Shards and Routing Do Not Eliminate Duplication Cost

Custom `_routing` by seller can narrow shard fan-out when querying a single seller. However, if a mega-seller has 50,000 products all routed to one primary shard, that seller creates a **hot shard** during bulk updates. Measure data distribution, write throughput, replicas, and query fan-out before choosing custom routing.

Adding replicas improves read capacity and availability, but does not split a write-heavy primary shard into multiple primaries. Changing routing or shard counts requires a separate reindex/migration plan.

### 11.2. `nested` Can Increase Update Costs Further

A product document with hundreds of nested reviews or frequently updated attributes becomes expensive on root updates. `nested` excels at **preserving object boundaries in queries**, yet does not make per-element updates cheap like standalone documents. For children with independent lifecycles, consider splitting indices/documents or redesigning queries.

### 11.3. Relevance and Filtering

If `seller.name` is embedded in the product document, you can combine `match title` and `match seller.name` in Query DSL, but tune **boosts** so seller names do not accidentally outrank product titles. Duplicated fields simplify querying while expanding the surface area requiring relevance tuning.

Fields used strictly as boolean conditions—like `seller.verified=true`—belong in `bool.filter`; search relevance should be driven by relevant text or vector fields.

### 11.4. Vector Search Is Not Free on Reindex

If embeddings are generated from `title` and `description`, renaming a seller **does not necessarily** require regenerating vectors as long as seller name is excluded from embedding input. Conversely, if embeddings are computed from a composite string including seller name, one seller rename can trigger **thousands of expensive embedding generations** on top of document updates.

Separate clearly:

- Which fields feed into vector embeddings.
- Which fields are metadata filters only.
- Which fields are display-only.
- Policy when metadata changes: recompute vectors or update metadata fields only?

Re-measure indexing and merges under real vector configs, as costs differ substantially from text/keyword-only indices.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Product card shows old seller name | Event not processed yet, queue backlog, or refresh hasn't run | Check consumer lag, task status, query by seller ID |
| `_update_by_query` returns HTTP 200 but misses documents | Version conflicts or item failures | Read `version_conflicts`, `failures`, reconcile document counts |
| One large seller overloads the cluster | Huge fan-out updates; seller/routing skew | Measure per-seller throughput, shard metrics, throttle tasks |
| Query for attribute `color=M` falsely matches | Regular `object` array flattened and lost correlation | Switch to `nested` and `nested` query if needed |
| Converting `object` to `nested` on existing field fails | Cannot arbitrarily change indexed field types in place | Create a new index with proper mapping, reindex, cut over |
| Two sellers with identical names merge incorrectly | Using name as identifier | Filter/aggregate by `seller.id` rather than name |
| Bulk indexing returns 200 yet products are missing | Individual items in Bulk failed | Inspect `errors` and `items[*].error` |
| Search slows down after embedding many fields | Large documents, heavy nested arrays, heavy mappings/aggregations | Inspect `_source`, profile/query metrics, shards, and caches |
| Committed price change still shows old price in search | Pipeline + refresh lag or out-of-order events | Measure source-to-search lag, version rules/reconciliation |
| Order confirmation fails due to stale search price/stock | Read model lags behind source | Fetch final price and stock from authoritative transactional system |
| Need to sort by seller name but field is `text` | Missing `keyword` subfield | Add new mapping/reindex and sort on `seller.name.raw` |
| Java app sends right JSON but mapping is wrong | Template/dynamic mapping differed from expectation | Inspect `GET /{index}/_mapping`, client version, and deployment |

## 13. Implementation Guidance in Java / Spring Data Elasticsearch

A clean way to preserve separation of concerns is keeping **business entities** distinct from **search documents** and using a dedicated **projector** to build the read model.

~~~java
// Illustrative data model. Elasticsearch annotations/mappings
// must be implemented and verified per your Spring Data version.
public record SellerSummary(
    String id,
    String name,
    String city,
    boolean verified
) {}

public record ProductSearchDocument(
    String productId,
    String title,
    long priceMinor,
    boolean available,
    String categoryId,
    SellerSummary seller,
    long sourceVersion
) {}

public interface ProductSearchProjector {
    ProductSearchDocument project(String productId);
    void index(ProductSearchDocument document);
    void remove(String productId);
}
~~~

A typical pipeline:

1. Business service updates the source DB inside a transaction.
2. Outbox or CDC emits `ProductChanged` / `SellerChanged`.
3. Projector reads committed source state and builds the document matching the mapping contract.
4. Elasticsearch Java API Client or Spring Data Elasticsearch writes using a **stable ID**, applying version/ordering checks where required.
5. Worker records checkpoints, measures latency, and alerts on sync failures.

**On `SellerChanged`:** you do not necessarily push the entire seller payload via a script across thousands of documents; the projector can fetch affected product IDs and **re-project complete documents**. This keeps schemas with derived fields more consistent, though DB read load and request volume must be controlled. For simple field changes, Update By Query can be used once concurrency and partial failures are accounted for.

**When Search API returns hits:** DTOs should not blindly trust every `_source` field for security or transactional decisions. Controllers authenticate callers, enforce tenant authorization, bound query size/aggregations, and return permitted fields.

## 14. Practice Exercises

1. A seller has 10 products and changes its name twice a week. If `seller.name` is duplicated into every product document, estimate weekly document sync volume. How does that change if the seller has 100,000 products?
2. Why does duplicating seller name eliminate N+1 queries, yet still require comparing against caching/batch hydration before claiming superior performance?
3. Given `attributes=[{"key":"color","value":"black"},{"key":"size","value":"M"}]`, what goes wrong with `key=color` and `value=M` under an `object` mapping? Write the correct `nested` query.
4. When `seller.name` changes, why does Update By Query not give you a single ACID transaction across all products?
5. Why does `refresh=true` not guarantee every matching product was updated if the task hit version conflicts or failures?
6. For `seller.id=s-17`, write Query DSL finding in-stock products with `Bluetooth` in the title and an aggregation by category. Why must IDs use `keyword`?
7. How does an Elasticsearch `join` field differ from a SQL JOIN between `sellers` and `products`? What routing constraint applies to parent-child?
8. With outbox/CDC, what should you implement to prevent event v12 from overwriting newer state v13?
9. `seller.balance` updates frequently and governs financial permissions. Why should duplicated values in Elasticsearch never drive transactional decisions?
10. If product embeddings are built from title + seller name, how does renaming a seller affect indexing cost? What design reduces fan-out?
11. Compare denormalized vs. reference + batch hydration on the same 100,000-document dataset. Which metrics would you collect to decide?
12. Outline a zero-downtime migration plan to change `attributes` from `object` to `nested`: new index, reindex, validation, alias cutover, and rollback.

## 15. Pre-Decision Document Modeling Checklist

- [ ] Documented **common queries** and exact fields needed for hits, filters, sorting, and aggregations.
- [ ] Identified **authoritative source entities**; search documents are rebuildable.
- [ ] Estimated **copy count**, update frequency, and fan-out per embedded field.
- [ ] Defined freshness SLAs, including event lag and refresh intervals.
- [ ] Chosen `object` vs. `nested` based on object-array query semantics.
- [ ] Adopted `join` only where data and benchmarks prove its benefit.
- [ ] Planned application-side batch lookup for fields that change too frequently.
- [ ] Defined explicit mappings distinguishing `text`, `keyword`, numbers, dates, and vectors.
- [ ] Established stable IDs, version/ordering rules, retry/backoff, idempotency, and reconciliation.
- [ ] Handled partial Bulk/Update By Query responses and failure recovery.
- [ ] Measured read latency, write throughput, storage, merges, queue lag, and hot shards.
- [ ] Enforced tenant/access permissions in a trusted security layer, not solely via filters.
- [ ] Prepared reindexing, alias/cutover, backup, and recovery procedures for schema changes.
- [ ] Tested with Java/Spring Data Elasticsearch against the target API version and real mappings.

## 16. References

- [Elasticsearch — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): designing fields and data types.
- [Elasticsearch — Object field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/object): object and object-array behavior.
- [Elasticsearch — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): preserving element correlation and nested costs.
- [Elasticsearch — Join field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/parent-join): parent-child, routing, and join limitations.
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update): updating documents via `doc` and scripts.
- [Elasticsearch — Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): multi-document updates, version conflicts, throttling, and tasks.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): rebuilding data when changing indices/mappings.

**Takeaway:** Denormalization copies read-needed attributes into search documents for faster searching and filtering, but creates **replicas** that must stay synced when the source changes. The more documents share a frequently updated attribute, the higher the write cost and staleness risk. Sound decisions weigh read/write workloads, freshness SLAs, accurate mappings, sync strategies, and benchmarks rather than forcing a single pattern onto every case.
